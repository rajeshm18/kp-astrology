"""Phase 5 Part 3 - horary (prashna): dasha from the Moon at judgement, horary rules (9.1A block,
9.7 RP of the judgement moment, Moon connectivity), API endpoints and saved records."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.server import create_app
from kp import horary_chart
from kp.transit import station_direct
from kp_rules import analyze_event, general_reading, render_text

IST = timezone(timedelta(hours=5.5))
CHENNAI = (13.0827, 80.2707)
WHEN = datetime(2026, 11, 11, 10, 0, tzinfo=IST)
EXAMPLE = {"name": "Example Chart (Allahabad 1957)", "birth_date": "1957-04-09", "birth_time": "08:45",
           "place": "Allahabad", "lat": 25.45, "lon": 81.8333333, "tz": "Asia/Kolkata", "utc_offset": "5.5"}
HOR = {"number": 6, "datetime": "2026-11-11T10:00:00", "lat": CHENNAI[0], "lon": CHENNAI[1], "tz": "Asia/Kolkata",
       "label": "Chennai", "question": "Will I travel abroad?"}


def test_horary_dasha_from_moon_at_judgement():
    c = horary_chart(123, WHEN, *CHENNAI)
    moon = next(p for p in c["planets"] if p["planet"] == "Moon")
    d = c["dasha"]
    assert d["birth_star_lord"] == moon["star_lord"] == d["mahadashas"][0]["lords"][0]
    jd = c["moment"]["jd_ut"]
    assert d["mahadashas"][0]["start_jd"] <= jd < d["mahadashas"][0]["end_jd"]
    assert [len(x["lords"]) for x in d["current"]] == [1, 2, 3]
    assert abs((d["mahadashas"][-1]["end_jd"] - d["mahadashas"][0]["start_jd"]) / d["year_days"] - 120) < 1e-9
    assert d["basis"] == "Moon at the moment of judgement"


def test_horary_retrograde_star_lord_blocks_until_direct():
    c = horary_chart(6, WHEN, *CHENNAI)
    a = analyze_event(c, "foreign_travel", range_years=3)
    rc = next(x for x in a["checks"] if x["id"] == "retrograde")
    assert rc["flag"] and rc["details"]["blocked"] and rc["details"]["planet"] == "Saturn"
    direct = station_direct("Saturn", c["moment"]["jd_ut"])
    assert direct is not None and abs(direct - rc["details"]["direct_jd"]) < 1e-6
    tm = a["timing"]
    assert tm["blocked_until"]["jd"] == rc["details"]["direct_jd"]
    for p in tm["periods"]:
        if p["label"]:
            assert p["window_start_jd"] >= direct - 1e-9
        if p["window_end_jd"] <= direct:
            assert not p["eligible"] and "9.1A" in p["ineligible_reason"]
    assert tm["primary"] and tm["primary"]["window_start_jd"] >= direct
    assert "BLOCKED until it turns direct" in render_text(a)


def test_horary_rp_moon_check_anchor_and_lock():
    c = horary_chart(45, datetime(2026, 12, 20, 9, 0, tzinfo=IST), *CHENNAI)
    a = analyze_event(c, "foreign_travel", range_years=2)
    assert a["timing"]["anchor"] == "2026-12-20" and "horary judgement date" in a["timing"]["anchor_line"]
    rp = a["ruling_planets"]
    assert rp and rp["source"].startswith("moment of judgement") and rp["status"] in ("CONFIRMS", "CAUTION")
    assert rp["moment"]["local"].startswith("2026-12-20T09:00")
    assert any(x["id"] == "moon_connect" for x in a["checks"])
    assert a["input_lock"]["chart_type"].startswith("Horary (Number: 45)")
    r = general_reading(c)
    assert r["anchor"] == "2026-12-20"


def test_natal_has_no_moon_check_and_no_auto_rp():
    from kp import compute_chart
    c = compute_chart("x", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5)
    a = analyze_event(c, "foreign_travel")
    assert a["ruling_planets"] is None and not any(x["id"] == "moon_connect" for x in a["checks"])


# ------------------------------------------------------------------ API
@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(clients_db=tmp_path / "clients.sqlite", settings_path=tmp_path / "settings.json")
    with TestClient(app) as c:
        yield c
    app.state.clients.close()


def test_api_horary_chart_predict_reading(client):
    r = client.post("/api/horary/chart", json=HOR)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["chart"]["kind"] == "horary" and d["chart"]["horary"]["number"] == 6
    assert d["horary"]["datetime"] == "2026-11-11T10:00:00" and d["chart"]["dasha"]["mahadashas"]
    assert "panchang" in d["extras"]
    r = client.post("/api/horary/predict", json={"horary": HOR, "event_id": "foreign_travel", "range_years": 3})
    assert r.status_code == 200, r.text
    a = r.json()["analysis"]
    assert a["input_lock"]["chart_type"].startswith("Horary (Number: 6)") and a["ruling_planets"]
    assert r.json()["client"] is None
    assert client.post("/api/horary/reading", json={"horary": HOR}).status_code == 200
    # standalone endpoints need a horary chart
    assert client.post("/api/horary/predict", json={"event_id": "marriage"}).status_code == 422
    # default moment (now) and default place (Settings) are filled in
    r = client.post("/api/horary/chart", json={"number": 100})
    assert r.status_code == 200 and r.json()["horary"]["label"]
    for bad in ({"number": 0}, {"number": 250}, {"number": 5, "datetime": "2026-13-01T10:00"},
                {"number": 5, "lat": 13, "lon": 80, "tz": "Mars/Base"}):
        assert client.post("/api/horary/chart", json=bad).status_code == 422, bad


def test_api_client_horary_subject_and_records(client):
    cid = client.post("/api/clients", json=EXAMPLE).json()["id"]
    r = client.post(f"/api/clients/{cid}/predict", json={"horary": HOR, "event_id": "foreign_travel"})
    assert r.status_code == 200 and r.json()["analysis"]["input_lock"]["subject"].endswith("Horary #6")
    # natal unchanged without horary
    r = client.post(f"/api/clients/{cid}/predict", json={"event_id": "foreign_travel", "anchor_date": "2026-11-11"})
    assert r.json()["analysis"]["input_lock"]["chart_type"] == "Natal"
    assert client.get(f"/api/clients/{cid}/horary").json()["records"] == []
    rec = client.post(f"/api/clients/{cid}/horary", json=HOR)
    assert rec.status_code == 201, rec.text
    rec = rec.json()
    assert (rec["number"], rec["moment"], rec["question"]) == (6, "2026-11-11T10:00:00", "Will I travel abroad?")
    assert len(client.get(f"/api/clients/{cid}/horary").json()["records"]) == 1
    assert client.delete(f"/api/clients/{cid}/horary/{rec['id']}").status_code == 200
    assert client.delete(f"/api/clients/{cid}/horary/{rec['id']}").status_code == 404
    client.post(f"/api/clients/{cid}/horary", json=HOR)
    assert client.delete(f"/api/clients/{cid}").status_code == 200          # cascades to its records
    store = client.app.state.clients
    assert store.horary_list(cid) == []
    assert client.get("/api/clients/9999/horary").status_code == 404


def test_api_horary_ask_with_fake_llm(tmp_path):
    from tests.test_llm import FakeLLM, good_answer, intent, reply
    fake = FakeLLM(intents=[reply(intent("foreign_travel", "next 3 years"))], answers=[good_answer])
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json", llm_factory=lambda s: fake)
    c = TestClient(app)
    r = c.post("/api/horary/ask", json={"question": "will I travel abroad", "horary": HOR})
    assert r.status_code == 200, r.text
    (item,) = r.json()["items"]
    a = item["analysis"]
    assert a["input_lock"]["chart_type"].startswith("Horary") and a["timing"]["anchor"] == "2026-11-11"
    assert c.post("/api/horary/ask", json={"question": "x"}).status_code == 422
    app.state.clients.close()
