"""Public guest version, switched on by KP_PUBLIC_HOST (see DEPLOY.md). Without it the app is unchanged.

Each visitor gets a cookie and a temporary folder of their own (clients.sqlite + settings.json), deleted
after KP_GUEST_HOURS without use. Typed questions go to a cloud AI with a key that stays on the server.
"""
from __future__ import annotations

import contextvars
import logging
import os
import re
import secrets
import shutil
import tempfile
import threading
import time
from pathlib import Path

from kp_llm import LLMClient, LLMError
from kp_llm.client import LLMUnavailable

from .appsettings import SettingsStore
from .clients import ClientStore

COOKIE = "kp_guest"
_SID = re.compile(r"[A-Za-z0-9_-]{32}")
SAMPLE_DB = Path(__file__).resolve().parent.parent / "sample" / "clients.sqlite"
MAX_BODY = 2_000_000
MAX_CLIENTS = 20
current: contextvars.ContextVar = contextvars.ContextVar("kp_guest")
log = logging.getLogger("kp.public")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


class Limiter:
    """Counts per key in a fixed window.
    shortcut: in memory, so a restart resets it and it only works with one server process."""

    def __init__(self):
        self._d: dict = {}
        self._lock = threading.Lock()

    def take(self, key: str, limit: int, window: int) -> bool:
        slot = int(time.time() // window)
        with self._lock:
            if len(self._d) > 10_000:
                now = time.time()
                self._d = {k: v for k, v in self._d.items() if (v[0] + 1) * k[1] > now}
            old, n = self._d.get((key, window), (slot, 0))
            n = n if old == slot else 0
            if n >= limit:
                return False
            self._d[(key, window)] = (slot, n + 1)
            return True


class CloudLLM(LLMClient):
    """The cloud model: every call counts against the site's daily budget, and the provider's error text
    (which can name the account) is logged instead of shown to guests."""

    def __init__(self, cfg: "Config", limits: Limiter):
        super().__init__(cfg.llm_url, cfg.llm_model, api_key=cfg.llm_key, reasoning_effort=cfg.reasoning)
        self._budget = lambda: limits.take("ai-total", cfg.ai_total, 86400)

    def _spend(self):
        if not self._budget():
            raise LLMUnavailable("today's free AI limit for this site is used up - try again tomorrow")

    def chat(self, messages, **kw):
        self._spend()
        try:
            return super().chat(messages, **kw)
        except LLMError as e:
            log.warning("AI call failed: %s", e)
            raise type(e)("the AI service is busy or unavailable - please try again later") from None

    def stream_chat(self, messages, **kw):
        self._spend()
        try:
            yield from super().stream_chat(messages, **kw)
        except LLMError as e:
            log.warning("AI call failed: %s", e)
            raise type(e)("the AI service is busy or unavailable - please try again later") from None


class Config:
    def __init__(self, env=os.environ):
        self.host = env.get("KP_PUBLIC_HOST", "").strip().lower()
        self.guest_dir = Path(env.get("KP_GUEST_DIR") or Path(tempfile.gettempdir()) / "kp-guests")
        self.hours = float(env.get("KP_GUEST_HOURS") or 24)
        self.max_guests = int(env.get("KP_MAX_GUESTS") or 500)
        self.ai_per_ip = int(env.get("KP_AI_PER_IP") or 20)         # questions per visitor per day
        self.ai_total = int(env.get("KP_AI_TOTAL") or 90)           # model calls per day, all visitors
        self.llm_url = env.get("KP_LLM_URL") or "https://api.groq.com/openai/v1"
        self.llm_key = env.get("KP_LLM_KEY", "").strip()
        self.llm_model = env.get("KP_LLM_MODEL") or "openai/gpt-oss-20b"
        self.reasoning = env.get("KP_LLM_REASONING", "low")


class Guests:
    """Visitor id -> that visitor's own ClientStore and SettingsStore."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.limits = Limiter()
        self._open: dict = {}
        self._lock = threading.Lock()
        self._swept = 0.0
        cfg.guest_dir.mkdir(parents=True, exist_ok=True)

    def _sweep(self):
        now = time.time()
        if now - self._swept < 60:
            return
        self._swept = now
        for d in self.cfg.guest_dir.iterdir():
            # the folder's mtime is the visitor's last use
            if _SID.fullmatch(d.name) and now - d.stat().st_mtime > self.cfg.hours * 3600:
                got = self._open.pop(d.name, None)
                if got:
                    got[0].close()
                shutil.rmtree(d, ignore_errors=True)

    def stores(self, sid: str, ip: str):
        with self._lock:
            self._sweep()
            d = self.cfg.guest_dir / sid
            got = self._open.get(sid)
            if got is None:
                if not d.exists():
                    if not self.limits.take(f"new:{ip}", 20, 3600):
                        raise Refused(429, "too many new sessions from your network - try again in an hour")
                    if sum(1 for _ in self.cfg.guest_dir.iterdir()) >= self.cfg.max_guests:
                        raise Refused(503, "the site is full right now - please try again later")
                    d.mkdir()
                    if SAMPLE_DB.exists():
                        shutil.copyfile(SAMPLE_DB, d / "clients.sqlite")
                got = self._open[sid] = (ClientStore(d / "clients.sqlite"), SettingsStore(d / "settings.json"))
            os.utime(d)
            return got

    def check(self, ip: str, method: str, path: str):
        """Per-visitor limits; raises Refused."""
        if not self.limits.take(f"req:{ip}", 240, 60):
            raise Refused(429, "too many requests - wait a minute")
        if method != "POST":
            return
        if path.endswith(("/muhurat", "/yearly", "/birthtime", "/report", "/matching")):
            if not self.limits.take(f"heavy:{ip}", 6, 60):          # slow calculations
                raise Refused(429, "too many long calculations - wait a minute")
        if path.endswith("/ask") and not self.limits.take(f"ai:{ip}", self.cfg.ai_per_ip, 86400):
            raise Refused(429, f"you have used today's {self.cfg.ai_per_ip} typed questions - "
                               "the Predictions tab still works")
        if path == "/api/clients" and len(current.get()[0].list()) >= MAX_CLIENTS:
            raise Refused(422, f"a guest session holds at most {MAX_CLIENTS} people - delete one first")


class Proxy:
    """Stands where create_app keeps its one store, and forwards to the current visitor's."""

    def __init__(self, index: int):
        self._index = index

    def __getattr__(self, name):
        return getattr(current.get()[self._index], name)


def client_ip(request) -> str:
    # behind the host's proxy the last X-Forwarded-For entry is the one the proxy added itself
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "?")


def session_id(request) -> str:
    """The visitor's cookie, or a new id when there is none (or it is not one of ours)."""
    sid = request.cookies.get(COOKIE, "")
    return sid if _SID.fullmatch(sid) else secrets.token_urlsafe(24)
