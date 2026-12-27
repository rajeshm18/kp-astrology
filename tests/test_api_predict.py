"""API tests for /api/events, /api/clients/{id}/predict and /api/clients/{id}/reading
(temporary DB + settings; the real data/ files are never touched)."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.server import create_app

EXAMPLE = {"name": "Example Chart (Allahabad 1957)", "birth_date": "1957-04-09", "birth_time": "08:45",
           "place": "Allahabad", "lat": 25.45, "lon": 81.8333333, "tz": "Asia/Kolkata", "utc_offset": "5.5"}


@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(clients_db=tmp_path / "clients.sqlite", settings_path=tmp_path / "settings.json")
    with TestClient(app) as c:
        yield c
    app.state.clients.close()


@pytest.fixture()
def cid(client):
    return client.post("/api/clients", json=EXAMPLE).json()["id"]


def _ids(payload):
    return [e["id"] for c in payload["categories"] for e in c["events"]]


def test_events_grouped_and_sensitive_toggle(client):
    r = client.get("/api/events")
    assert r.status_code == 200
    d = r.json()
    assert [c["category"] for c in d["categories"]] == ["Career", "Relationships", "Health", "Financial", "Other"]
    assert "marriage" in _ids(d) and "longevity_threat" not in _ids(d) and d["sensitive_enabled"] is False
    marriage = next(e for c in d["categories"] for e in c["events"] if e["id"] == "marriage")
    assert marriage["definition"] == "Legal/ceremonial union" and marriage["rows"][0]["favorable"] == [2, 7, 11]
    s = client.get("/api/settings").json()["settings"]
    assert s["show_sensitive_events"] is False
    assert client.put("/api/settings", json={**s, "show_sensitive_events": True}).status_code == 200
    assert "longevity_threat" in _ids(client.get("/api/events").json())


def test_predict_marriage_example(client, cid):
    r = client.post(f"/api/clients/{cid}/predict", json={"event_id": "marriage", "anchor_date": "2026-11-11"})
    assert r.status_code == 200, r.text
    d = r.json()
    a = d["analysis"]
    assert a["event"]["cusp"] == 7 and a["chain"]["csl"] == "Mercury"
    assert a["verdict"]["code"] == "CONDITIONAL_LEAN_NO" and a["verdict"]["weighting"]["net"] == -5
    assert a["timing"]["anchor"] == "2026-11-11" and a["timing"]["status"] == "not_applicable"
    assert d["text"].startswith("=" * 64 + "\nINPUT SUMMARY (LOCKED)")
    assert a["input_lock"]["subject"] == EXAMPLE["name"]


def test_predict_timing_options_and_rp(client, cid):
    r = client.post(f"/api/clients/{cid}/predict", json={
        "event_id": "foreign_travel", "anchor_date": "2026-11-11", "range_years": 2, "ruling_planets": {}})
    assert r.status_code == 200, r.text
    a = r.json()["analysis"]
    tm = a["timing"]
    assert tm["range_end"] == "2028-11-11" and tm["status"] == "computed"
    assert [p["label"] for p in tm["periods"]].count("PRIMARY WINDOW") == 1
    assert a["ruling_planets"]["status"] in ("CONFIRMS", "CAUTION")
    r = client.post(f"/api/clients/{cid}/predict", json={
        "event_id": "foreign_travel", "anchor_date": "2026-11-11",
        "ruling_planets": {"datetime": "2026-11-11T10:00", "lat": 51.5, "lon": -0.12, "tz": "Europe/London",
                           "label": "London"}})
    assert r.status_code == 200 and r.json()["analysis"]["ruling_planets"]["place"]["label"] == "London"


def test_predict_custom_override_gender_and_errors(client, cid):
    r = client.post(f"/api/clients/{cid}/predict", json={
        "custom": {"label": "Synthetic", "cusp": 7, "favorable": [3, 4], "unfavorable": [1, 2, 5, 6, 11, 12]},
        "anchor_date": "2026-11-11"})
    assert r.status_code == 200, r.text
    a = r.json()["analysis"]
    assert a["verdict"]["code"] == "NO" and a["timing"]["periods"] == []
    assert "Timing not applicable — event not promised." in r.json()["text"]

    r = client.post(f"/api/clients/{cid}/predict", json={"event_id": "marriage", "cusp_override": 5})
    assert r.status_code == 200 and r.json()["analysis"]["event"]["cusp"] == 5
    r = client.post(f"/api/clients/{cid}/predict", json={"event_id": "education", "cusp_option": 9})
    assert r.status_code == 200 and r.json()["analysis"]["event"]["cusp"] == 9

    # childbirth: the example client has no gender -> must be given
    assert client.post(f"/api/clients/{cid}/predict", json={"event_id": "childbirth"}).status_code == 422
    r = client.post(f"/api/clients/{cid}/predict", json={"event_id": "childbirth", "gender": "Male"})
    assert r.status_code == 200 and r.json()["analysis"]["event"]["cusp"] == 11

    bad = [{"event_id": "marriage", "custom": {"cusp": 7, "favorable": [7]}}, {}, {"event_id": "nope"},
           {"event_id": "marriage", "anchor_date": "2026-13-01"}, {"event_id": "marriage", "range_years": 0},
           {"event_id": "marriage", "cusp_override": 13}, {"event_id": "longevity_threat"},
           {"custom": {"cusp": 7, "favorable": [7], "unfavorable": [7]}}]
    for body in bad:
        assert client.post(f"/api/clients/{cid}/predict", json=body).status_code == 422, body
    assert client.post("/api/clients/9999/predict", json={"event_id": "marriage"}).status_code == 404


def test_sensitive_event_allowed_when_enabled(client, cid):
    s = client.get("/api/settings").json()["settings"]
    client.put("/api/settings", json={**s, "show_sensitive_events": True})
    r = client.post(f"/api/clients/{cid}/predict", json={"event_id": "longevity_threat"})
    assert r.status_code == 200 and r.json()["analysis"]["event"]["sensitive"] is True


def test_general_reading_endpoint(client, cid):
    r = client.post(f"/api/clients/{cid}/reading", json={"anchor_date": "2026-11-11"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert [c["cusp"] for c in d["reading"]["cusps"]] == [1, 2, 4, 5, 7, 9, 10, 11, 12]
    assert "GENERAL LIFE READING" in d["text"]
    assert client.post(f"/api/clients/{cid}/reading", json={}).status_code == 200
    assert client.post("/api/clients/9999/reading", json={}).status_code == 404
