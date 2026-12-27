"""API tests (FastAPI TestClient). Client profiles and settings use temporary files;
the real data/clients.sqlite is never touched."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.places import PLACES_DB
from app.server import create_app, normalize_offset
from kp import Settings, compute_chart, expand_dasha

SAMPLE = {"name": "Sample Person", "birth_date": "1985-06-15", "birth_time": "14:30", "place": "Chennai, Tamil Nadu, India",
          "lat": 13.0827, "lon": 80.2707, "tz": "Asia/Kolkata"}


@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(clients_db=tmp_path / "clients.sqlite", settings_path=tmp_path / "settings.json")
    with TestClient(app) as c:
        yield c
    app.state.clients.close()


def _roundtrip(x):
    return json.loads(json.dumps(x, default=float))


# ------------------------------------------------------------------ places
@pytest.mark.skipif(not PLACES_DB.exists(), reason="places.sqlite not built (python -m app.build_places)")
def test_place_search_chennai(client):
    r = client.get("/api/places", params={"q": "chenn"})
    assert r.status_code == 200
    res = r.json()["results"]
    assert res and res[0]["name"] == "Chennai"
    top = res[0]
    assert top["label"] == "Chennai, Tamil Nadu, India"
    assert top["tz"] == "Asia/Kolkata"
    assert abs(top["lat"] - 13.08) < 0.1 and abs(top["lon"] - 80.27) < 0.1
    assert len(res) <= 15


@pytest.mark.skipif(not PLACES_DB.exists(), reason="places.sqlite not built")
def test_place_search_alternate_name_and_case(client):
    assert client.get("/api/places", params={"q": "MADRAS"}).json()["results"][0]["name"] == "Chennai"
    assert client.get("/api/places", params={"q": "bombay"}).json()["results"][0]["name"] == "Mumbai"
    assert client.get("/api/places", params={"q": ""}).json()["results"] == []


# ------------------------------------------------------------------ clients
def test_client_crud_roundtrip(client, tmp_path):
    assert client.get("/api/clients").json()["clients"] == []
    r = client.post("/api/clients", json={**SAMPLE, "gender": "Female", "notes": "first visit",
                                          "utc_offset": "+5:30"})
    assert r.status_code == 201, r.text
    c = r.json()
    cid = c["id"]
    assert c["birth_time"] == "14:30:00"          # seconds added
    assert c["utc_offset"] == "+05:30:00"         # normalised
    assert c["created_at"] and c["updated_at"]
    assert client.get(f"/api/clients/{cid}").json()["name"] == "Sample Person"
    assert [x["id"] for x in client.get("/api/clients", params={"q": "sample"}).json()["clients"]] == [cid]
    assert client.get("/api/clients", params={"q": "nobody"}).json()["clients"] == []

    upd = {**SAMPLE, "name": "Sample Two", "birth_time": "14:30:15", "utc_offset": None}
    r = client.put(f"/api/clients/{cid}", json=upd)
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Sample Two" and r.json()["birth_time"] == "14:30:15"
    assert r.json()["utc_offset"] is None

    assert client.delete(f"/api/clients/{cid}").status_code == 200
    assert client.get(f"/api/clients/{cid}").status_code == 404
    assert client.delete(f"/api/clients/{cid}").status_code == 404
    assert (tmp_path / "clients.sqlite").exists()


def test_client_validation(client):
    bad = [{**SAMPLE, "birth_date": "1985-13-01"}, {**SAMPLE, "birth_time": "25:00"},
           {**SAMPLE, "lat": 95}, {**SAMPLE, "tz": "Mars/Olympus"}, {**SAMPLE, "tz": "", "utc_offset": None},
           {**SAMPLE, "utc_offset": "Asia/Kolkata"}, {**SAMPLE, "name": "  "}]
    for body in bad:
        assert client.post("/api/clients", json=body).status_code == 422, body


def test_offset_normalisation():
    assert normalize_offset("5.5") == "+05:30:00"
    assert normalize_offset("+5:53:20") == "+05:53:20"
    assert normalize_offset("-3:00") == "-03:00:00"
    assert normalize_offset("") is None


# ------------------------------------------------------------------ chart
def test_chart_matches_engine(client):
    cid = client.post("/api/clients", json=SAMPLE).json()["id"]
    r = client.get(f"/api/clients/{cid}/chart")
    assert r.status_code == 200, r.text
    data = r.json()
    expected = _roundtrip(compute_chart("Sample Person", "1985-06-15", "14:30", 13.0827, 80.2707,
                                        "Asia/Kolkata", Settings()))
    assert data["chart"] == expected
    assert data["input"]["tz_spec"] == "Asia/Kolkata"
    # running periods "now": five levels, each nested in its parent
    now = data["dasha_now"]
    assert [p["level"] for p in now] == [1, 2, 3, 4, 5]
    for parent, child in zip(now, now[1:]):
        assert parent["start_jd"] <= child["start_jd"] < child["end_jd"] <= parent["end_jd"] + 1e-9


def test_raw_chart_and_settings_override(client):
    r = client.post("/api/chart", json={**SAMPLE, "settings": {"ayanamsa": "lahiri", "node": "true"}})
    assert r.status_code == 200, r.text
    expected = _roundtrip(compute_chart("Sample Person", "1985-06-15", "14:30", 13.0827, 80.2707, "Asia/Kolkata",
                                        Settings(ayanamsa="lahiri", node="true")))
    assert r.json()["chart"] == expected


def test_manual_offset_used(client):
    r = client.post("/api/chart", json={**SAMPLE, "birth_date": "1940-03-01", "utc_offset": "+5:53:20"})
    assert r.status_code == 200
    m = r.json()["chart"]["moment"]
    assert m["utc"] == "1940-03-01T08:36:40+00:00"


def test_placidus_failure_reports_engine_message(client):
    r = client.post("/api/chart", json={**SAMPLE, "lat": 78.2, "lon": 15.6, "tz": "Arctic/Longyearbyen",
                                        "birth_date": "1985-12-15"})
    assert r.status_code == 422
    assert r.json()["kind"] == "placidus"
    assert "Placidus" in r.json()["detail"]


# ------------------------------------------------------------------ dasha
def test_dasha_expansion(client):
    cid = client.post("/api/clients", json=SAMPLE).json()["id"]
    data = client.get(f"/api/clients/{cid}/chart").json()
    ad = data["chart"]["dasha"]["mahadashas"][1]["antardashas"][3]
    r = client.post("/api/dasha/expand", json={"lords": ad["lords"], "start_jd": ad["start_jd"],
                                               "end_jd": ad["end_jd"], "tz": data["input"]["tz_spec"]})
    assert r.status_code == 200, r.text
    kids = r.json()["periods"]
    from zoneinfo import ZoneInfo
    assert kids == _roundtrip(expand_dasha(ad, ZoneInfo("Asia/Kolkata")))
    assert len(kids) == 9 and kids[0]["lords"] == ad["lords"] + [ad["lords"][-1]]
    assert kids[0]["start_jd"] == ad["start_jd"] and kids[-1]["end_jd"] == ad["end_jd"]
    # down to prana, then stop
    p = kids[0]
    for level in (4, 5):
        p = client.post("/api/dasha/expand", json={**{k: p[k] for k in ("lords", "start_jd", "end_jd")},
                                                   "tz": "+05:30"}).json()["periods"][0]
        assert p["level"] == level
    bad = client.post("/api/dasha/expand", json={**{k: p[k] for k in ("lords", "start_jd", "end_jd")}, "tz": "UTC"})
    assert bad.status_code == 422
    assert client.post("/api/dasha/expand", json={"lords": ["Pluto"], "start_jd": 1, "end_jd": 2}).status_code == 422


# ------------------------------------------------------------------ ruling planets, settings, static
def test_ruling_planets_now(client):
    r = client.get("/api/ruling-planets")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["place"]["tz"] == "Asia/Kolkata"
    rp = d["rp"]
    assert rp["day_lord"] in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
    when = datetime.fromisoformat(d["now"])
    assert abs((when - datetime.now(timezone.utc)).total_seconds()) < 120
    r2 = client.get("/api/ruling-planets", params={"lat": 51.5, "lon": -0.12, "tz": "Europe/London", "label": "London"})
    assert r2.json()["place"]["label"] == "London"


def test_settings_persist(client, tmp_path):
    s = client.get("/api/settings").json()["settings"]
    assert s["ayanamsa"] == Settings().ayanamsa and s["chart_style"] == "north"
    s.update(ayanamsa="kp_old", chart_style="south", year_days=365.25)
    r = client.put("/api/settings", json=s)
    assert r.status_code == 200, r.text
    assert json.loads((tmp_path / "settings.json").read_text())["ayanamsa"] == "kp_old"
    assert client.get("/api/settings").json()["settings"]["chart_style"] == "south"
    # charts now use the stored defaults
    cid = client.post("/api/clients", json=SAMPLE).json()["id"]
    assert client.get(f"/api/clients/{cid}/chart").json()["chart"]["settings"]["ayanamsa"] == "kp_old"
    assert client.put("/api/settings", json={**s, "ayanamsa": "custom", "custom_value": None}).status_code == 422
    assert client.put("/api/settings", json={**s, "chart_style": "east"}).status_code == 422


def test_static_and_security_headers(client):
    r = client.get("/")
    assert r.status_code == 200 and "<title>KP Astrology</title>" in r.text
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert "http" not in r.text.replace("http-equiv", "")      # no external URLs in the shell
    assert client.get("/js/charts.js").status_code == 200
    assert client.get("/css/app.css").status_code == 200
    assert client.get("/api/nope").status_code == 404
    assert client.get("/", headers={"host": "evil.example"}).status_code == 403
    assert client.post("/api/clients", content="{}", headers={"content-type": "text/plain"}).status_code == 415
