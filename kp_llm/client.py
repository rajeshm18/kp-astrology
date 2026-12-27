"""Minimal OpenAI-compatible chat client (LM Studio) over httpx - loopback only.

The base URL is validated so that nothing can leave the machine: only http(s) to 127.0.0.1,
localhost or ::1 is accepted, redirects are never followed and proxy environment variables
are ignored (``trust_env=False``).
"""
from __future__ import annotations

import ipaddress
import json
import re
import time
from dataclasses import dataclass, field
from typing import Iterator, Optional
from urllib.parse import urlsplit, urlunsplit

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:1234/v1"
DEFAULT_MODEL = "openai/gpt-oss-20b"
LOOPBACK_NAMES = {"localhost", "127.0.0.1", "::1"}
_THINK_RE = re.compile(r"<think>.*?</think>\s*", re.S | re.I)


class LLMError(Exception):
    """Base class for every local-model failure."""


class URLNotAllowed(LLMError, ValueError):
    """The configured base URL is not a loopback address."""


class LLMUnavailable(LLMError):
    """Server not reachable (not running, refused, timed out)."""


class LLMResponseError(LLMError):
    """Server answered, but with an HTTP error or an unusable body."""


def validate_base_url(url: str) -> str:
    """Return the normalised base URL, or raise URLNotAllowed unless it is http(s) on loopback."""
    raw = (url or "").strip()
    if not raw:
        raise URLNotAllowed("LM Studio URL is empty")
    try:
        parts = urlsplit(raw)
        host = parts.hostname
        port = parts.port
    except ValueError as e:
        raise URLNotAllowed(f"invalid URL: {e}")
    if parts.scheme not in ("http", "https"):
        raise URLNotAllowed("LM Studio URL must start with http:// or https://")
    if parts.username or parts.password:
        raise URLNotAllowed("LM Studio URL must not contain credentials")
    if parts.query or parts.fragment:
        raise URLNotAllowed("LM Studio URL must not contain a query or fragment")
    host = (host or "").lower()
    ok = host in LOOPBACK_NAMES
    if not ok:
        try:
            ok = ipaddress.ip_address(host) in (ipaddress.ip_address("127.0.0.1"), ipaddress.ip_address("::1"))
        except ValueError:
            ok = False
    if not ok:
        raise URLNotAllowed("LM Studio URL must point to this computer (127.0.0.1, localhost or ::1); "
                            f"'{host or raw}' is not allowed")
    path = parts.path.rstrip("/") or "/v1"
    netloc = (f"[{host}]" if ":" in host else host) + (f":{port}" if port else "")
    return urlunsplit((parts.scheme, netloc, path, "", ""))


@dataclass
class ChatResult:
    content: str
    reasoning: str = ""
    model: str = ""
    finish_reason: str = ""
    seconds: float = 0.0
    first_token_seconds: Optional[float] = None
    usage: dict = field(default_factory=dict)


def strip_think(text: str) -> str:
    """Remove an inline <think>...</think> block some models put in the content channel."""
    text = _THINK_RE.sub("", text or "")
    if "<think>" in text.lower() and "</think>" not in text.lower():   # unterminated: all reasoning
        return ""
    return text.strip()


class LLMClient:
    def __init__(self, base_url: str = DEFAULT_BASE_URL, model: str = DEFAULT_MODEL, *,
                 timeout: float = 180.0, connect_timeout: float = 3.0, reasoning_effort: str = "low",
                 ttl_seconds: Optional[int] = 1800, transport: Optional[httpx.BaseTransport] = None,
                 api_key: Optional[str] = None):
        # api_key is passed only by the public guest version (app/public.py, from the server's environment);
        # the URL a user types in Settings never gets one, so it stays loopback only
        self.api_key = api_key
        if api_key:
            if urlsplit(base_url).scheme != "https":
                raise URLNotAllowed("a cloud AI URL must start with https://")
            self.base_url, ttl_seconds = base_url.rstrip("/"), None
        else:
            self.base_url = validate_base_url(base_url)
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.ttl_seconds = ttl_seconds
        self.timeout = httpx.Timeout(timeout, connect=connect_timeout)
        self._transport = transport

    # ---------------------------------------------------------------- plumbing
    def _http(self, timeout=None) -> httpx.Client:
        return httpx.Client(timeout=timeout or self.timeout, follow_redirects=False, trust_env=False,
                            transport=self._transport,
                            headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else None)

    def _root(self) -> str:
        """Server root (base URL without the trailing /v1) for LM Studio's native REST API."""
        return re.sub(r"/v1$", "", self.base_url)

    def _get(self, url: str, timeout: float) -> dict:
        try:
            with self._http(httpx.Timeout(timeout, connect=min(timeout, 3.0))) as c:
                r = c.get(url)
        except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as e:
            raise LLMUnavailable(f"local model server not reachable at {self.base_url} ({type(e).__name__})")
        if r.status_code != 200:
            raise LLMResponseError(f"{url} -> HTTP {r.status_code}")
        try:
            return r.json()
        except ValueError:
            raise LLMResponseError(f"{url} -> not JSON")

    def _body(self, messages, *, max_tokens, temperature, response_format, stream, reasoning_effort=None) -> dict:
        body = {"model": self.model, "messages": messages, "max_tokens": max_tokens,
                "temperature": temperature, "stream": stream}
        effort = reasoning_effort or self.reasoning_effort
        if effort:
            body["reasoning_effort"] = effort
        if self.ttl_seconds:
            body["ttl"] = self.ttl_seconds              # LM Studio: idle unload for JIT-loaded models
        if response_format:
            body["response_format"] = response_format
        return body

    # ---------------------------------------------------------------- model choice
    def ensure_model(self, timeout: float = 3.0) -> Optional[str]:
        """If the saved model is no longer in LM Studio, switch to the best one that is (see pick_fallback).
        Returns the saved model's name when a switch happened. Never raises; the list is cached for 30 s."""
        now = time.monotonic()
        hit = _MODEL_CACHE.get(self.base_url)
        if hit and now - hit[0] < 30:
            models = hit[1]
        else:
            try:
                models = self.list_models(timeout)
            except LLMError:
                return None
            _MODEL_CACHE[self.base_url] = (now, models)
        if any(m["id"] == self.model for m in models):
            return None
        best = pick_fallback(models)
        if not best:
            return None
        self.fallback_from, self.model = self.model, best
        return self.fallback_from

    # ---------------------------------------------------------------- API
    def list_models(self, timeout: float = 3.0) -> list[dict]:
        """[{id, type, state}] - LM Studio's native list when available (has load state), else /v1/models."""
        try:
            data = self._get(self._root() + "/api/v0/models", timeout)
            return [{"id": m.get("id"), "type": m.get("type") or "llm", "state": m.get("state") or "unknown"}
                    for m in data.get("data", []) if m.get("id")]
        except LLMResponseError:
            pass
        data = self._get(self.base_url + "/models", timeout)
        return [{"id": m.get("id"), "type": "embeddings" if "embed" in (m.get("id") or "") else "llm",
                 "state": "unknown"} for m in data.get("data", []) if m.get("id")]

    def health(self, timeout: float = 3.0) -> dict:
        """Never raises: {reachable, models, model, model_available, model_loaded, error}."""
        out = {"reachable": False, "models": [], "model": self.model, "model_available": False,
               "model_loaded": False, "error": None}
        try:
            models = self.list_models(timeout)
        except LLMError as e:
            out["error"] = str(e)
            return out
        out["reachable"] = True
        out["models"] = annotate(models)
        if not any(m["id"] == self.model for m in models):          # saved model deleted -> best available one
            best = pick_fallback(models)
            if best:
                self.fallback_from, self.model = self.model, best
        out["model"], out["fallback_from"] = self.model, getattr(self, "fallback_from", None)
        me = next((m for m in models if m["id"] == self.model), None)
        out["model_available"] = me is not None
        out["model_loaded"] = bool(me and me["state"] == "loaded")
        return out

    def chat(self, messages: list[dict], *, max_tokens: int = 1500, temperature: float = 0.2,
             response_format: Optional[dict] = None, reasoning_effort: Optional[str] = None) -> ChatResult:
        t0 = time.monotonic()
        body = self._body(messages, max_tokens=max_tokens, temperature=temperature,
                          response_format=response_format, stream=False, reasoning_effort=reasoning_effort)
        try:
            with self._http() as c:
                r = c.post(self.base_url + "/chat/completions", json=body)
        except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as e:
            raise LLMUnavailable(f"local model server not reachable or timed out ({type(e).__name__})")
        if r.status_code != 200:
            raise LLMResponseError(f"model server returned HTTP {r.status_code}: {r.text[:300]}")
        try:
            d = r.json()
            ch = d["choices"][0]
            msg = ch["message"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise LLMResponseError("model server returned an unexpected response body")
        reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
        return ChatResult(content=strip_think(msg.get("content") or ""), reasoning=reasoning,
                          model=d.get("model", self.model), finish_reason=ch.get("finish_reason") or "",
                          seconds=time.monotonic() - t0, usage=d.get("usage") or {})

    def stream_chat(self, messages: list[dict], *, max_tokens: int = 1500, temperature: float = 0.2
                    ) -> Iterator[tuple[str, str]]:
        """Yields ("reasoning" | "content", text) pieces as they arrive (SSE from the server)."""
        body = self._body(messages, max_tokens=max_tokens, temperature=temperature, response_format=None,
                          stream=True)
        try:
            with self._http() as c, c.stream("POST", self.base_url + "/chat/completions", json=body) as r:
                if r.status_code != 200:
                    r.read()
                    raise LLMResponseError(f"model server returned HTTP {r.status_code}: {r.text[:300]}")
                for line in r.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        delta = json.loads(data)["choices"][0].get("delta") or {}
                    except (ValueError, KeyError, IndexError, TypeError):
                        continue
                    rs = delta.get("reasoning_content") or delta.get("reasoning")
                    if rs:
                        yield "reasoning", rs
                    if delta.get("content"):
                        yield "content", delta["content"]
        except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as e:
            raise LLMUnavailable(f"local model server not reachable or timed out ({type(e).__name__})")

    def warmup(self) -> ChatResult:
        """Tiny request that makes LM Studio just-in-time load the model."""
        return self.chat([{"role": "user", "content": "Reply with OK."}], max_tokens=16, temperature=0)


# ------------------------------------------------------------------ which installed models suit this app
_MODEL_CACHE: dict = {}
TESTED_MODELS = ("openai/gpt-oss-20b",)       # run through this app's answer checks
MIN_RECOMMENDED_B = 12.0                      # billions of parameters, read from the model's name


def model_size_b(model_id: str) -> Optional[float]:
    """Parameter count in billions when the name states it ("...-27b", "35b-a3b"), else None."""
    import re
    sizes = [float(x) for x in re.findall(r"(?<![a-z0-9.])(\d+(?:\.\d+)?)b(?![a-z0-9])", (model_id or "").lower())]
    return max(sizes) if sizes else None


def annotate(models: list[dict]) -> list[dict]:
    """Chat-capable models only, each with recommended / tested / size_b / note. A model is recommended when it
    was tested with this app, or its name states at least MIN_RECOMMENDED_B billion parameters."""
    out = []
    for m in models:
        if m.get("type") in ("embeddings", "embedding") or "embed" in (m.get("id") or "").lower():
            continue
        size = model_size_b(m["id"])
        tested = m["id"] in TESTED_MODELS
        rec = tested or (size is not None and size >= MIN_RECOMMENDED_B)
        note = ("tested with this app" if tested else f"{size:g}B model, large enough for clear answers" if rec
                else f"{size:g}B model, may be too small for reliable wording" if size is not None
                else "size not stated in its name and not tested with this app")
        out.append({**m, "recommended": rec, "tested": tested, "size_b": size, "note": note})
    return out


def pick_fallback(models: list[dict]) -> Optional[str]:
    """Best installed chat model: tested first, then recommended, then already loaded, then the largest."""
    ms = annotate(models)
    if not ms:
        return None
    ms.sort(key=lambda m: (not m["tested"], not m["recommended"], m.get("state") != "loaded", -(m["size_b"] or 0), m["id"]))
    return ms[0]["id"]
