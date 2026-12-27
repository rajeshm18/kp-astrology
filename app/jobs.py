"""Background jobs with progress (batch 2: Muhurat scan, yearly booklet). In memory, local only.

A job runs fn(progress) in a thread; progress(fraction, text) updates what GET /api/jobs/{id} shows. Results
stay fetchable for JOB_TTL seconds. Nothing is written to disk.
"""
from __future__ import annotations

import contextvars
import secrets
import threading
import time
from typing import Any, Callable, Optional

JOB_TTL = 30 * 60


class Jobs:
    def __init__(self):
        self._d: dict[str, dict] = {}
        self._lock = threading.Lock()

    def _gc(self):
        now = time.time()
        for k in [k for k, v in self._d.items() if now - v["created"] > JOB_TTL]:
            del self._d[k]

    def start(self, kind: str, fn: Callable[[Callable[[float, str], None]], Any], *, wait: bool = False) -> str:
        jid = secrets.token_urlsafe(12)
        job = {"id": jid, "kind": kind, "status": "running", "progress": 0.0, "message": "Starting…",
               "result": None, "error": None, "created": time.time(), "blob": None}
        with self._lock:
            self._gc()
            self._d[jid] = job

        def progress(frac: float, text: str = ""):
            job["progress"] = max(0.0, min(1.0, float(frac)))
            if text:
                job["message"] = text
        progress.job = job                             # lets fn attach a file (job["blob"]) to the job

        def run():
            try:
                job["result"] = fn(progress)
                job["status"] = "done"
                job["progress"] = 1.0
            except Exception as e:                    # reported to the page; the server keeps running
                job["status"], job["error"] = "error", str(getattr(e, "detail", None) or e)

        if wait:
            run()
        else:
            # the thread keeps the request's context (which guest's data it may read)
            threading.Thread(target=contextvars.copy_context().run, args=(run,), daemon=True).start()
        return jid

    def get(self, jid: str) -> Optional[dict]:
        with self._lock:
            return self._d.get(jid)

    def view(self, jid: str) -> Optional[dict]:
        j = self.get(jid)
        if j is None:
            return None
        out = {k: j[k] for k in ("id", "kind", "status", "progress", "message", "error")}
        if j["status"] == "done":
            out["result"] = j["result"]
        return out
