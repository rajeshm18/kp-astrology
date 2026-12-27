"""Offline PDF client report: a print-optimised page (static/report.html) rendered by headless
Microsoft Edge (`msedge --headless --print-to-pdf`) pointed at this local server, so the charts in
the PDF are the same SVG drawings as on screen. If Edge cannot be found or fails, the caller
falls back to the browser's own Print dialog on the same page."""
from __future__ import annotations

import os
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

JOB_TTL = 15 * 60            # seconds a report job stays fetchable
EDGE_TIMEOUT = 90            # seconds
_jobs: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


def put_job(payload: dict) -> str:
    token = secrets.token_urlsafe(24)
    now = time.time()
    with _lock:
        for k in [k for k, (t, _) in _jobs.items() if now - t > JOB_TTL]:
            del _jobs[k]
        _jobs[token] = (now, payload)
    return token


def get_job(token: str) -> Optional[dict]:
    with _lock:
        v = _jobs.get(token)
    if not v or time.time() - v[0] > JOB_TTL:
        return None
    return v[1]


def find_edge() -> Optional[str]:
    env = os.environ.get("KP_EDGE_PATH")
    cands = [env] if env else []
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            cands.append(str(Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"))
    cands.append(shutil.which("msedge") or "")
    return next((c for c in cands if c and Path(c).is_file()), None)


class PDFError(RuntimeError):
    pass


def render_pdf(url: str, edge: Optional[str] = None) -> bytes:
    """Print `url` (a page on this local server) to PDF with headless Edge; raises PDFError."""
    edge = edge or find_edge()
    if not edge:
        raise PDFError("Microsoft Edge was not found")
    work = Path(tempfile.mkdtemp(prefix="kp-report-"))
    out = work / "report.pdf"
    args = [edge, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            "--disable-extensions", "--disable-sync", "--hide-scrollbars",
            # Edge's own date/URL/page header and footer off (both spellings); no scaling flags: page size and
            # margins come from the page's CSS @page rule (A4, 10 mm / 8 mm)
            "--no-pdf-header-footer", "--print-to-pdf-no-header",
            f"--user-data-dir={work / 'profile'}", "--virtual-time-budget=20000", "--run-all-compositor-stages-before-draw",
            f"--print-to-pdf={out}", url]
    t0 = time.time()
    try:
        proc = subprocess.run(args, capture_output=True, timeout=EDGE_TIMEOUT,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        # Newer Edge builds return from the launcher at once and write the PDF from a child process a moment
        # later, so wait for the file to appear and stop growing instead of checking it the instant Edge exits.
        deadline, last = min(t0 + EDGE_TIMEOUT, time.time() + 45), -1
        while time.time() < deadline:
            size = out.stat().st_size if out.is_file() else 0
            if size >= 1000 and size == last:
                break
            last = size
            time.sleep(0.4)
        if not out.is_file() or out.stat().st_size < 1000:
            raise PDFError(f"Edge did not produce a PDF (exit {proc.returncode}): "
                           f"{(proc.stderr or b'').decode(errors='replace')[-300:]}")
        return out.read_bytes()
    except subprocess.TimeoutExpired:
        raise PDFError("Edge timed out while printing the report")
    except OSError as e:
        raise PDFError(f"Edge could not be started: {e}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
