"""Real PDF output: page margins and content width, measured with pymupdf on a report printed by headless
Microsoft Edge. Skipped when Edge or pymupdf is not available."""
import socket
import threading
import time
from pathlib import Path

import httpx
import pytest

from app import pdfreport

pymupdf = pytest.importorskip("pymupdf")
if not pdfreport.find_edge():
    pytest.skip("Microsoft Edge not found", allow_module_level=True)

MM = 72 / 25.4
EXAMPLE = {"name": "Example Chart (Allahabad 1957)", "birth_date": "1957-04-09", "birth_time": "08:45",
           "place": "Allahabad", "lat": 25.45, "lon": 81.8333333, "tz": "Asia/Kolkata", "utc_offset": "5.5"}


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    import uvicorn
    from app.server import create_app
    tmp = tmp_path_factory.mktemp("pdf")
    app = create_app(clients_db=tmp / "clients.sqlite", settings_path=tmp / "settings.json")
    port = _free_port()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            httpx.get(base + "/api/about", timeout=1)
            break
        except httpx.HTTPError:
            time.sleep(0.1)
    yield base
    srv.should_exit = True
    th.join(timeout=10)
    app.state.clients.close()


def _content_box(page):
    rects = []
    for b in page.get_text("dict")["blocks"]:
        if b.get("type") == 0:
            rects += [pymupdf.Rect(s["bbox"]) for l in b["lines"] for s in l["spans"] if s["text"].strip()]
        else:
            rects.append(pymupdf.Rect(b["bbox"]))
    for d in page.get_drawings():
        if d.get("fill") and all(c > 0.98 for c in d["fill"]) and not d.get("color"):
            continue                                     # white background fills
        if d["rect"].width > 0.5 or d["rect"].height > 0.5:
            rects.append(d["rect"])
    if not rects:
        return None
    u = rects[0]
    for r in rects[1:]:
        u |= r
    return u & page.rect


def _report(server, analyses, technical=False) -> bytes:
    c = httpx.Client(base_url=server, timeout=180)
    r = c.post("/api/clients/1/report", json={"style": "north", "analyses": analyses, "parts": {"technical": technical}})
    if not r.headers.get("content-type", "").startswith("application/pdf"):
        pytest.skip(f"Edge could not print here: {r.text[:200]}")
    return r.content


@pytest.mark.parametrize("with_analyses", [False, True])
def test_pdf_margins_and_width(server, with_analyses, tmp_path):
    c = httpx.Client(base_url=server, timeout=120)
    if c.get("/api/clients").json()["clients"] == []:
        assert c.post("/api/clients", json=EXAMPLE).status_code == 201
    analyses = []
    if with_analyses:
        for ev in ("property_purchase", "marriage"):
            a = c.post("/api/clients/1/predict", json={"event_id": ev, "anchor_date": "2026-11-12"}).json()
            analyses.append({"title": a["analysis"]["event"]["label"], "kind": "event", "analysis": a["analysis"],
                             "text": a["text"]})
        rd = c.post("/api/clients/1/reading", json={"anchor_date": "2026-11-12"}).json()
        analyses.append({"title": "General life reading", "kind": "reading", "analysis": rd["reading"], "text": rd["text"]})
    pdf = _report(server, analyses)
    path = tmp_path / "r.pdf"
    path.write_bytes(pdf)
    doc = pymupdf.open(path)
    assert len(doc) >= 4
    texts = "\n".join(p.get_text() for p in doc)
    assert "Page 1 of" in texts and "Example Chart (Allahabad 1957)" in texts       # running header
    assert "Preparing the report" not in texts                                      # printed after it was built
    if with_analyses:
        assert "What this means for you".upper() in texts.upper() and "Unlikely at present" in texts
        assert "Every D-B-A" not in texts                                           # technical working not ticked
    for i, page in enumerate(doc, 1):
        W, H = page.rect.width, page.rect.height
        assert abs(W / MM - 210) < 1 and abs(H / MM - 297) < 1, "A4"
        box = _content_box(page)
        assert box is not None, f"page {i} is empty"
        left, right, top = box.x0 / MM, (W - box.x1) / MM, box.y0 / MM
        assert left < 12.7 and right < 12.7 and top < 12.7, (i, left, right, top)
        assert box.width / W >= 0.92, (i, round(100 * box.width / W, 1))
