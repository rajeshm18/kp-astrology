"""Phase 5 Part 7 - PDF client report: job store, header settings, Edge renderer (faked) and fallback.
The real headless-Edge path is exercised manually against a running server (see README)."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import pdfreport
from app.server import create_app

EXAMPLE = {"name": "Example Chart (Allahabad 1957)", "birth_date": "1957-04-09", "birth_time": "08:45",
           "place": "Allahabad", "lat": 25.45, "lon": 81.8333333, "tz": "Asia/Kolkata", "utc_offset": "5.5"}


@pytest.fixture()
def make(tmp_path: Path):
    apps = []

    def mk(renderer):
        app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json", pdf_renderer=renderer)
        apps.append(app)
        c = TestClient(app)
        return c, c.post("/api/clients", json=EXAMPLE).json()["id"]
    yield mk
    for a in apps:
        a.state.clients.close()


def test_report_pdf_and_job_payload(make):
    seen = []

    def fake(url):
        seen.append(url)
        return b"%PDF-1.7 fake" + b"x" * 2000
    c, cid = make(fake)
    s = c.get("/api/settings").json()["settings"]
    assert s["report_business"] == ""
    assert c.put("/api/settings", json={**s, "report_business": "Example KP Practice",
                                        "report_astrologer": "A. Astrologer"}).status_code == 200
    # an older client omitting the report fields keeps them
    old = {k: v for k, v in s.items() if not k.startswith("report_")}
    assert c.put("/api/settings", json=old).json()["settings"]["report_business"] == "Example KP Practice"
    a = c.post(f"/api/clients/{cid}/predict", json={"event_id": "foreign_travel", "anchor_date": "2026-11-11"}).json()
    r = c.post(f"/api/clients/{cid}/report", json={"style": "south", "analyses": [
        {"title": "Foreign Travel", "kind": "event", "analysis": a["analysis"], "text": a["text"],
         "answer": {"text": "worded", "source": "model"}}], "parts": {"answer": False}})
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF") and 'filename="KP_report_Example_Chart_Allahabad_1957.pdf"' in r.headers["content-disposition"]
    (url,) = seen
    assert url.startswith("http://testserver/report.html?job=")
    job = c.get("/api/report/jobs/" + url.split("job=")[1]).json()
    assert job["client"]["name"] == EXAMPLE["name"] and job["style"] == "south"
    assert job["header"]["report_business"] == "Example KP Practice" and job["parts"]["answer"] is False
    assert job["chart"]["kind"] == "natal" and "navamsa" in job["extras"] and job["dasha_now"]
    assert job["analyses"][0]["analysis"]["event"]["label"] == "Foreign Travel"
    assert c.get("/api/report/jobs/nope").status_code == 404
    assert c.post(f"/api/clients/{cid}/report", json={"style": "east"}).status_code == 422
    assert c.post("/api/clients/9999/report", json={}).status_code == 404


def test_report_fallback_and_print_mode(make):
    def broken(url):
        raise pdfreport.PDFError("Microsoft Edge was not found")
    c, cid = make(broken)
    r = c.post(f"/api/clients/{cid}/report", json={})
    assert r.status_code == 200 and r.json()["status"] == "fallback"
    assert r.json()["url"].startswith("/report.html?job=") and r.json()["url"].endswith("&print=1")
    assert "Edge" in r.json()["reason"]
    p = c.post(f"/api/clients/{cid}/report", json={"mode": "print"}).json()
    assert p["status"] == "print" and c.get("/api/report/jobs/" + p["url"].split("job=")[1]).status_code == 200
    assert c.get("/report.html").status_code == 200 and c.get("/js/report.js").status_code == 200


def test_job_store_expiry(monkeypatch):
    t = pdfreport.put_job({"x": 1})
    assert pdfreport.get_job(t) == {"x": 1}
    monkeypatch.setattr(pdfreport, "JOB_TTL", -1)
    assert pdfreport.get_job(t) is None


def test_render_pdf_without_edge(monkeypatch):
    monkeypatch.setattr(pdfreport, "find_edge", lambda: None)
    with pytest.raises(pdfreport.PDFError):
        pdfreport.render_pdf("http://127.0.0.1:1/x")
