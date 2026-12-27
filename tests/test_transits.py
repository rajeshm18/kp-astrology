"""Phase 5 Part 5 - transit positions and the §9.5 Sun/Moon refinement inside the PRIMARY window."""
import re
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.server import create_app
from kp import Settings, compute_chart
from kp.subdivision import lord_chain
from kp.transit import positions, segments, sidereal_longitude
from kp.ephemeris import ephe_flag
from kp_rules import analyze_event, render_text
from kp_rules.common import houses_for, planets
from kp_rules.transit import SUN_ONLY_ABOVE_DAYS

EXAMPLE = {"name": "Example Chart (Allahabad 1957)", "birth_date": "1957-04-09", "birth_time": "08:45",
           "place": "Allahabad", "lat": 25.45, "lon": 81.8333333, "tz": "Asia/Kolkata", "utc_offset": "5.5"}
LINE = re.compile(r"^(Sun|Moon) transiting (the sub of \w+ in )?[\w ]+( \(star of \w+\))? activates houses? [\d, ]+ "
                  r"(on \d{4}-\d\d-\d\d|from \d{4}-\d\d-\d\d to \d{4}-\d\d-\d\d)$")


@pytest.fixture(scope="module")
def chart():
    return compute_chart("Example", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5)


def test_positions_match_chart_engine():
    c = compute_chart("t", "2026-11-11", "10:00", 13.0827, 80.2707, 5.5)
    rows = positions(c["moment"]["jd_ut"], Settings(), [x["longitude"] for x in c["cusps"]])
    for r, p in zip(rows, c["planets"]):
        assert r["planet"] == p["planet"] and abs(r["longitude"] - p["longitude"]) < 1e-9
        assert r["natal_house"] == p["house"] and r["sub_lord"] == p["sub_lord"]


def test_segments_tile_and_carry_correct_lords():
    s, flag = Settings(), ephe_flag(Settings())
    a, b = 2461720.0, 2461780.0
    for planet, level in (("Sun", "sub"), ("Moon", "star")):
        segs = segments(planet, a, b, s, level)
        assert segs[0]["start_jd"] == a and segs[-1]["end_jd"] == b
        for x, y in zip(segs, segs[1:]):
            assert abs(x["end_jd"] - y["start_jd"]) < 1e-12
            assert (x["star_lord"], x["sub_lord"]) != (y["star_lord"], y["sub_lord"]) or level == "star"
        for x in segs:
            for t in (x["start_jd"] + 1e-4, (x["start_jd"] + x["end_jd"]) / 2, x["end_jd"] - 1e-4):
                sl, sub = lord_chain(sidereal_longitude(planet, t, s, flag), 2)
                assert sl == x["star_lord"] and (level == "star" or sub == x["sub_lord"])


def _all_with_primary(chart):
    out = []
    for ev in ("foreign_travel", "job_change", "education", "property_purchase", "legal_victory"):
        for anchor in (date(1975, 3, 1), date(1990, 7, 15), date(2005, 1, 1), date(2027, 1, 1)):
            a = analyze_event(chart, ev, anchor=anchor, range_years=3)
            if a["timing"].get("primary"):
                out.append(a)
    return out


def test_refinement_bounded_to_primary_window_and_protocol_form(chart):
    seen_long = seen_lines = 0
    for a in _all_with_primary(chart):
        t = a["transit_detail"]
        p = a["timing"]["primary"]
        assert t["applied"] and t["window"]["days"] == round(p["window_end_jd"] - p["window_start_jd"], 1)
        chain = [x["planet"] for x in a["chain"]["levels"]]
        pl = planets(a and compute_chart("Example", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5))
        for c in t["common"]:
            linked = lambda S: c["planet"] in S or any(pl[m]["star_lord"] == c["planet"] for m in S)
            assert linked(chain) and linked(p["lords"]) and c["favorable"]
        cm = {c["planet"] for c in t["common"]}
        for r in t["sun"]:
            assert p["window_start_jd"] - 1e-9 <= r["start_jd"] < r["end_jd"] <= p["window_end_jd"] + 1e-9
            assert r["star_lord"] in cm or r["sub_matches"]
        sun_spans = [(r["start_jd"], r["end_jd"]) for r in t["sun"] if r["star_match"]]
        for m in t["moon"]:
            assert m["star_lord"] in cm
            assert p["window_start_jd"] - 1e-9 <= m["start_jd"] < m["end_jd"] <= p["window_end_jd"] + 1e-9
            if t["window"]["days"] > SUN_ONLY_ABOVE_DAYS:
                assert any(x0 - 1e-9 <= m["start_jd"] and m["end_jd"] <= x1 + 1e-9 for x0, x1 in sun_spans)
        if t["window"]["days"] > SUN_ONLY_ABOVE_DAYS:
            seen_long += 1
        for line in t["lines"]:
            assert LINE.match(line), line
            seen_lines += 1
        assert len(t["sun_lines"]) <= 15 and len(t["moon_lines"]) <= 30
    assert seen_lines > 10 and seen_long >= 1


def test_transit_text_footer_and_skip(chart):
    a = analyze_event(chart, "foreign_travel", anchor=date(2027, 1, 1), range_years=1)
    assert a["transit"].startswith("Transit refinement (engine-computed")
    txt = render_text(a)
    assert "Sun transiting" in txt and "Transit refinement: skipped" not in txt
    assert next(f for f in a["footer"] if f["item"] == "Transit")["status"] == "checked"
    m = analyze_event(chart, "marriage", anchor=date(2026, 11, 11))       # not promised -> no transit
    assert m["transit_detail"] is None and m["transit"].startswith("Transit refinement: not applicable")


def test_api_transits(tmp_path: Path):
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json")
    c = TestClient(app)
    cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
    r = c.post("/api/transits", json={"datetime": "2026-11-11T10:00", "lat": 13.08, "lon": 80.27,
                                       "tz": "Asia/Kolkata", "label": "Chennai", "client_id": cid})
    assert r.status_code == 200, r.text
    d = r.json()
    assert len(d["positions"]) == 9 and all(1 <= p["natal_house"] <= 12 for p in d["positions"])
    assert {"sign_lord", "star_lord", "sub_lord", "nakshatra"} <= set(d["positions"][0])
    r = c.post("/api/transits", json={})
    assert r.status_code == 200 and "natal_house" not in r.json()["positions"][0]
    assert c.post("/api/transits", json={"client_id": 9999}).status_code == 404
    assert c.post("/api/transits", json={"datetime": "nonsense"}).status_code == 422
    app.state.clients.close()
