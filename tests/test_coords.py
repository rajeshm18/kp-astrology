"""Coordinates in degrees-minutes(-seconds) and the "My places" override (Fix 4)."""
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.coords import CoordError, format_dms, parse_coord
from app.server import create_app

EXAMPLE = {"name": "Example Chart (Allahabad 1957)", "birth_date": "1957-04-09", "birth_time": "08:45",
           "place": "Allahabad", "lat": 25.45, "lon": 81.8333333, "tz": "Asia/Kolkata", "utc_offset": "5.5"}


@pytest.mark.parametrize("text,kind,value", [
    ("13°00'N", "lat", 13.0), ("13°00′ N", "lat", 13.0), ("13 00 N", "lat", 13.0), ('N13°05\'30"', "lat", 13 + 5 / 60 + 30 / 3600),
    ("13:05:30 S", "lat", -(13 + 5 / 60 + 30 / 3600)), ("13N05", "lat", 13 + 5 / 60), ("77E35", "lon", 77 + 35 / 60),
    ("77°35'E", "lon", 77 + 35 / 60), ("77 35 W", "lon", -(77 + 35 / 60)), ("-77 35", "lon", -(77 + 35 / 60)),
    ("12.9719", "lat", 12.9719), ("-0.5", "lat", -0.5), ("12.9719 S", "lat", -12.9719), ("w 0 30", "lon", -0.5),
    ("180", "lon", 180.0), ("90 S", "lat", -90.0), (25.45, "lat", 25.45),
])
def test_parse_coord(text, kind, value):
    assert parse_coord(text, kind) == pytest.approx(value, abs=1e-12)


@pytest.mark.parametrize("text,kind", [
    ("", "lat"), ("13 60 N", "lat"), ("13 05 60 N", "lat"), ("91 N", "lat"), ("181 E", "lon"), ("13 05 E", "lat"),
    ("77 35 N", "lon"), ("-13 N", "lat"), ("13 N 5 S", "lat"), ("13.5 30", "lat"), ("abc", "lat"), ("1 2 3 4", "lat"),
])
def test_parse_coord_rejects(text, kind):
    with pytest.raises(CoordError):
        parse_coord(text, kind)


def test_format_dms_and_rounding():
    assert format_dms(13.0, "lat") == "13°00′ N"
    assert format_dms(77 + 35 / 60, "lon") == "77°35′ E"
    assert format_dms(-(13 + 5 / 60 + 30 / 3600), "lat") == "13°05′30″ S"
    assert format_dms(-77.5937, "lon") == "77°35′37″ W"
    # 59.9995″ rounds to the next whole minute (and 59′59.9995″ to the next degree)
    assert format_dms(13 + 4 / 60 + 59.9995 / 3600, "lat") == "13°05′ N"
    assert format_dms(13 + 59 / 60 + 59.9995 / 3600, "lat", seconds=True) == "14°00′00″ N"
    assert format_dms(12.9719, "lat", seconds=False) == "12°58′ N"          # arc-minute form
    assert format_dms(12.9719, "lat") == "12°58′19″ N"
    assert format_dms(-0.0001, "lon") == "0°00′ W"
    for v in (12.9719, -77.5937, 25.45, 81.8333333, -33.8688):            # round trip at 1″ precision
        kind = "lat" if abs(v) <= 90 else "lon"
        assert parse_coord(format_dms(v, kind, seconds=True), kind) == pytest.approx(v, abs=1 / 3600)


@pytest.fixture()
def app_client(tmp_path: Path):
    app = create_app(clients_db=tmp_path / "clients.sqlite", settings_path=tmp_path / "settings.json")
    yield TestClient(app), tmp_path / "clients.sqlite"
    app.state.clients.close()


def test_client_accepts_dms_coordinates(app_client):
    c, _ = app_client
    r = c.post("/api/clients", json={**EXAMPLE, "lat": "25°27' N", "lon": "81°50′ E"})
    assert r.status_code == 201, r.text
    assert r.json()["lat"] == pytest.approx(25.45) and r.json()["lon"] == pytest.approx(81 + 50 / 60)
    assert c.post("/api/clients", json={**EXAMPLE, "lat": "25 27 E"}).status_code == 422


def test_my_place_takes_priority_in_search(app_client):
    c, db = app_client
    tables = lambda: {r[0] for r in sqlite3.connect(db).execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "my_places" not in tables()                    # nothing is added until a place is saved
    assert c.get("/api/places/mine").json() == {"places": []}
    base = c.get("/api/places", params={"q": "allahabad"}).json()["results"]
    r = c.post("/api/places/mine", json={"label": "Allahabad, Uttar Pradesh, India", "lat": "25°27' N",
                                         "lon": "81°50' E", "tz": "Asia/Kolkata"})
    assert r.status_code == 201 and r.json()["saved"] and r.json()["lat_dms"] == "25°27′ N"
    assert "my_places" in tables()
    res = c.get("/api/places", params={"q": "allahabad"}).json()["results"]
    assert res[0]["saved"] is True and res[0]["lat"] == pytest.approx(25.45) and res[0]["lon"] == pytest.approx(81 + 50 / 60)
    assert res[0]["label"] == "Allahabad, Uttar Pradesh, India"
    if base:                                              # the GeoNames entries follow the saved one
        assert [x["id"] for x in res[1:len(base) + 1]] == [x["id"] for x in base[:len(res) - 1]]
    # saving the same place again (any case) updates it instead of adding a second entry
    c.post("/api/places/mine", json={"label": "allahabad, uttar pradesh, india", "lat": 25.5, "lon": 81.85,
                                     "tz": "Asia/Kolkata"})
    mine = c.get("/api/places/mine").json()["places"]
    assert len(mine) == 1 and mine[0]["lat"] == 25.5
    assert c.get("/api/places", params={"q": "uttar"}).json()["results"][0]["saved"]       # substring match too
    assert c.delete(f"/api/places/mine/{mine[0]['my_place_id']}").status_code == 200
    assert not c.get("/api/places", params={"q": "allahabad"}).json()["results"][:1] or \
        not c.get("/api/places", params={"q": "allahabad"}).json()["results"][0].get("saved")
    assert c.post("/api/places/mine", json={"label": " ", "lat": 1, "lon": 1}).status_code == 422
    assert c.post("/api/places/mine", json={"label": "X", "lat": "100 N", "lon": 1}).status_code == 422
