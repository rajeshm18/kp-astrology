"""Batch 3: marriage matching and the birth-time helper (temporary databases and fictional partners only)."""
import time
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

import importlib
from app.server import create_app
from kp import Settings, compute_chart
from kp_rules import analyze_event
from kp_rules import matching as MT, rectify as RT
from kp_rules.common import houses_for, sig_houses
from kp_rules.rp import confirm as rp_confirm, ruling_at
from kp_rules.verdict import classify
from tests.test_llm import EXAMPLE

C = importlib.import_module("kp_llm.compose")
TZ = ZoneInfo("Asia/Kolkata")
S = Settings(ayanamsa="kp_new", node="mean", ayanamsa_nutation=False)
A = compute_chart("Example Chart", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5, S)
# fictional partners (not real people)
B = compute_chart("Meera Fictional", "1960-02-20", "06:10", 25.3176, 82.9739, 5.5, S)
P1 = compute_chart("Arjun Test", "1996-03-13", "05:20", 12.9716, 77.5946, 5.5, S)
P2 = compute_chart("Kavya Test", "1998-08-04", "13:40", 13.0827, 80.2707, 5.5, S)
ANCHOR = date(2026, 11, 13)
JUDGE = ruling_at(datetime(2026, 11, 13, 10, 0), 13.08784, 80.27847, TZ, S, "Chennai")
BIRTH = {"birth_date": "1957-04-09", "birth_time": "08:45:00", "lat": 25.45, "lon": 81.8333333, "tz_spec": 5.5}
EVENTS = [{"event_id": "marriage", "date": "1984-02-12"}, {"event_id": "job_change", "date": "1980-06-01"},
          {"event_id": "property_purchase", "date": "1992-09-15"}, {"event_id": "foreign_travel", "date": "1988-03-10"},
          {"event_id": "education", "date": "1978-05-20"}, {"event_id": "vehicle_purchase", "date": "1995-01-10"}]


# ------------------------------------------------------------------ matching: summary band rule
def _inp(**k):
    base = {"promise": ["YES", "YES"], "separation": ["NO", "NO"], "punarphoo": [False, False],
            "csl_links": ["supports", "supports"], "dasha_links": ["supports", "mixed"]}
    base.update(k)
    return base


@pytest.mark.parametrize("inp,key", [
    (_inp(), "well"),
    (_inp(promise=["CONDITIONAL_LEAN_YES", "YES"]), "well"),
    (_inp(punarphoo=[True, False]), "conditions"),
    (_inp(separation=["CONDITIONAL_BALANCED", "NO"]), "conditions"),
    (_inp(csl_links=["supports", "mixed"]), "conditions"),
    (_inp(dasha_links=["against", "supports"]), "conditions"),
    (_inp(csl_links=["supports", "none"]), "conditions"),
    (_inp(separation=["YES", "NO"]), "mixed"),
    (_inp(promise=["CONDITIONAL_BALANCED", "YES"]), "mixed"),
    (_inp(csl_links=["supports", "against"]), "mixed"),
    (_inp(csl_links=["mixed", "mixed"]), "mixed"),
    (_inp(promise=["CONDITIONAL_LEAN_NO", "YES"]), "not"),
    (_inp(promise=["YES", "NO"]), "not"),
    (_inp(promise=["CONDITIONAL_NEGATIVE", "YES"]), "not"),
    (_inp(csl_links=["against", "none"]), "not"),
    (_inp(csl_links=["none", "none"]), "not"),
])
def test_band_rule(inp, key):
    b = MT.band(inp)
    assert b["key"] == key and b["phrase"] == MT.T.BAND[key] and b["reasons"]


def test_combine_dasha_states():
    assert MT.combine(["supports", "mixed"]) == "supports"
    assert MT.combine(["supports", "against"]) == "mixed"
    assert MT.combine(["against", "none"]) == "against"
    assert MT.combine(["none", "none"]) == "none"


# ------------------------------------------------------------------ matching: mutual links, hand-derived
def test_mutual_links_example_and_fictional_partner():
    m = MT.match(A, B, name_a="Example Chart", name_b="Meera Fictional", gender_a="male", gender_b="female",
                 anchor=ANCHOR)
    # 7th-cusp sub lords straight from the cusp tables
    assert A["cusps"][6]["sub_lord"] == "Mercury" and B["cusps"][6]["sub_lord"] == "Saturn"
    a2b, b2a = m["links"]["csl"]
    # hand-derived: Mercury (not a node) in Meera's chart = her planet-wise "all houses" significators
    assert a2b["planet"] == "Mercury" and a2b["houses"] == sig_houses(B)["Mercury"] == [1, 2, 5, 6, 8, 11, 12]
    f, u, _ = classify(a2b["houses"], (2, 7, 11), (1, 6, 10, 12))
    assert (f, u) == ([2, 11], [1, 6, 12]) and a2b["state"] == "against"
    assert b2a["planet"] == "Saturn" and b2a["houses"] == sig_houses(A)["Saturn"] == [2, 5, 7, 9, 10, 12]
    assert b2a["state"] == "mixed"                       # 2, 7 for vs 10, 12 against: equal counts
    # running dasha / bhukti of each person, judged in the other chart (node agency as everywhere else)
    for d, own, other in ((m["links"]["dasha"][0], A, B), (m["links"]["dasha"][1], B, A)):
        run = MT.running(own, ANCHOR)
        assert [l["planet"] for l in d["lords"]] == [r["lord"] for r in run[:2]]
        for l in d["lords"]:
            assert l["houses"] == houses_for(other, l["planet"], (2, 7, 11), (1, 6, 10, 12))[0]
    assert [p["marriage"]["code"] for p in m["people"]] == ["CONDITIONAL_LEAN_NO", "NO"]
    assert m["band"]["key"] == "not"
    # timing is not combined without a promise in both charts
    assert m["timing"]["overlaps"] == [] and not any(r["allowed"] for r in m["timing"]["rows"])


def test_positive_pair_overlap_and_plain_paragraph():
    m = MT.match(P1, P2, name_a="Arjun Test", name_b="Kavya Test", gender_a="male", gender_b="female", anchor=ANCHOR)
    assert m["band"]["key"] == "well"
    wa, wb = (r["windows"] for r in m["timing"]["rows"])
    for o in m["timing"]["overlaps"]:                    # every overlap lies inside a window of each chart
        for d in (o["start"], o["end"]):                 # (adjacent windows are merged into one stretch)
            assert any(w["start"] <= d <= w["end"] for w in wa) and any(w["start"] <= d <= w["end"] for w in wb)
    b = m["plain"]["paragraph_b"]
    assert b.startswith(MT.T.OPEN["well"]) and b.endswith("?") and b.count("?") == 1
    assert 100 <= len(b.split()) <= 200
    for rx in (C.JARGON_B, C.FORBIDDEN, C.CERTAINTY, C.RULE_CODES):
        assert not rx.search(b), rx.search(b)
    assert not C.mentioned_planets(b)
    assert "should marry" not in b.lower() and "guna" not in b.lower()
    assert [p["children"]["cusp"] for p in m["people"]] == [11, 5]


# ------------------------------------------------------------------ matching: API, self-match, journal marking
@pytest.fixture()
def api(tmp_path):
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json")
    c = TestClient(app)
    a = c.post("/api/clients", json={**EXAMPLE, "gender": "Male"}).json()["id"]
    b = c.post("/api/clients", json={**EXAMPLE, "name": "Meera Fictional", "birth_date": "1960-02-20",
                                     "birth_time": "06:10", "lat": 25.3176, "lon": 82.9739, "gender": "Female"}).json()["id"]
    yield c, a, b
    app.state.clients.close()


def test_self_match_refused_and_journal_marking(api):
    c, a, b = api
    r = c.post(f"/api/clients/{a}/matching", json={"partner_id": a})
    assert r.status_code == 422 and "themselves" in r.json()["detail"]
    assert c.post(f"/api/clients/{a}/matching", json={"partner_id": 999}).status_code == 404
    c.post(f"/api/clients/{a}/family", json={"relation": "spouse", "relative_id": b})
    c.post(f"/api/clients/{a}/family", json={"relation": "brother", "name": "No-chart Fictional"})
    p = c.get(f"/api/clients/{a}/matching/partners").json()
    assert p["partners"][0]["id"] == b and p["partners"][0]["spouse_linked"] and p["no_chart"][0]["name"] == "No-chart Fictional"
    m = c.post(f"/api/clients/{a}/matching", json={"partner_id": b, "anchor_date": "2026-11-13"}).json()["matching"]
    assert m["band"]["key"] == "not" and m["client_ids"] == [a, b]
    s = c.post(f"/api/clients/{a}/matching/journal", json={"partner_id": b, "anchor_date": "2026-11-13"}).json()
    assert s["saved"] and {e["client_id"] for e in s["entries"]} == {a, b}
    for cid, e in ((x["client_id"], x["id"]) for x in s["entries"]):
        j = c.get(f"/api/clients/{cid}/journal").json()
        assert j["summary"]["answered"] == 0                      # excluded from the track record
        full = c.get(f"/api/clients/{cid}/journal/{e}").json()
        assert full["kind"] == "matching" and full["source"] == "matching" and full["verdict_code"] == "MATCHING"
        assert full["verdict_phrase"] == m["band"]["phrase"] and full["meaning"] == m["plain"]["paragraph_b"]
        assert full["settings"]["birth_time"] in ("08:45:00", "06:10:00")
        assert c.post(f"/api/clients/{cid}/journal/{e}/again", json={}).status_code == 422


def test_fingerprint_records_birth_time(api):
    c, a, _ = api
    c.post(f"/api/clients/{a}/predict", json={"event_id": "marriage"})
    e = c.get(f"/api/clients/{a}/journal").json()["entries"][0]
    assert c.get(f"/api/clients/{a}/journal/{e['id']}").json()["settings"]["birth_time"] == "08:45:00"


# ------------------------------------------------------------------ birth-time helper
@pytest.fixture(scope="module")
def rect():
    return RT.rectify(BIRTH, S, JUDGE, span_minutes=20, events=EVENTS[:3], gender="male", today=ANCHOR)


def _wall(k):
    fr = RT.Frame(BIRTH["birth_date"], BIRTH["birth_time"], BIRTH["lat"], BIRTH["lon"], BIRTH["tz_spec"], S)
    return fr.wall(k)


def test_segments_tile_the_span_exactly(rect):
    segs = rect["segments"]
    assert segs[0]["start_s"] == -1200 and segs[-1]["end_s"] == 1200
    assert all(x["end_s"] == y["start_s"] and x["end_s"] > x["start_s"] for x, y in zip(segs, segs[1:]))
    assert sum(s["seconds"] for s in segs) == 2400
    assert sum(1 for s in segs if s["recorded"]) == 1
    rec = next(s for s in segs if s["recorded"])
    assert rec["start_s"] <= 0 < rec["end_s"] and rec["distance_s"] == 0 and rect["recorded_rank"] == rec["rank"]


def test_segment_lords_match_compute_chart(rect):
    cusps = rect["tracked_cusps"]
    assert cusps == [4, 7, 10]                                  # property 4th, marriage 7th, job change 10th (+ lagna)
    for s in rect["segments"][::3]:
        keys = set()
        for k in (s["start_s"], s["mid_s"], s["end_s"] - 1):
            w = _wall(k)
            ch = compute_chart("x", w.date().isoformat(), w.strftime("%H:%M:%S"), BIRTH["lat"], BIRTH["lon"], 5.5, S)
            a = ch["cusps"][0]
            assert (a["sign_lord"], a["star_lord"], a["sub_lord"], a["sub_sub_lord"]) == tuple(s["lords"].values())
            keys.add((a["sign"],) + tuple(ch["cusps"][n - 1]["sub_lord"] for n in cusps))
        assert len(keys) == 1
    # each cut really changes something: the second before a segment differs from its first second
    fr = RT.Frame(BIRTH["birth_date"], BIRTH["birth_time"], BIRTH["lat"], BIRTH["lon"], BIRTH["tz_spec"], S)
    for s in rect["segments"][1:]:
        assert fr.key(s["start_s"] - 1, tuple(cusps)) != fr.key(s["start_s"], tuple(cusps))


def test_rp_agreement_rule(rect):
    conf = rp_confirm(JUDGE, [], None)
    timing = set(conf["rp_set"]) - set(conf["retrograde_rp"])
    assert set(rect["rp"]["timing_set"]) == timing
    for s in rect["segments"]:
        assert s["rp_match"] == [l for l in ("sign", "star", "sub") if s["lords"][l] in timing]
        assert s["subsub_rp"] == (s["lords"]["subsub"] in timing)
        mo = s["moon"]
        assert ("sign" in mo["link"]) == (mo["sign_lord"] == s["lords"]["sub"])


def test_event_scoring_uses_postdiction_unchanged(rect):
    for s in rect["segments"][::4]:
        w = _wall(s["mid_s"])
        ch = compute_chart("x", w.date().isoformat(), w.strftime("%H:%M:%S"), BIRTH["lat"], BIRTH["lon"], 5.5, S)
        for e, got in zip(EVENTS[:3], s["events"]):
            want = analyze_event(ch, e["event_id"], event_date=date.fromisoformat(e["date"]))["postdiction"]["result"]
            assert got["result"] == want
        assert s["event_points"] == sum(RT.POINTS[x["result"]] for x in s["events"])
    order = sorted(rect["segments"], key=lambda x: x["rank"])
    assert [RT.rank_key(x) for x in order] == sorted(RT.rank_key(x) for x in order)


def test_event_validation():
    with pytest.raises(RT.RectifyError):
        RT.resolve_events(EVENTS[:1], "male", False, "1957-04-09")
    with pytest.raises(RT.RectifyError):
        RT.resolve_events([{"event_id": "father_passing", "date": "1990-01-01"}] * 2, "male", False, "1957-04-09")
    ok = RT.resolve_events([{"event_id": "father_passing", "date": "1990-01-01"}, EVENTS[0]], "male", True, "1957-04-09")
    assert ok[0]["natal_cusp"] == 9 and ok[0]["rotation"]["relation"] == "father"
    with pytest.raises(RT.RectifyError):
        RT.resolve_events([{"event_id": "childbirth", "date": "1990-01-01"}, EVENTS[0]], None, False, "1957-04-09")


def test_use_this_time_never_writes(api, tmp_path):
    c, a, _ = api
    before = c.get(f"/api/clients/{a}").json()
    v = c.post(f"/api/clients/{a}/birthtime", json={"span_minutes": 5, "wait": True, "events": EVENTS[:2],
                                                    "judgement": {"datetime": "2026-11-13T10:00"}}).json()
    assert v["status"] == "done" and v["result"]["segments"]
    cmp = c.post(f"/api/clients/{a}/birthtime/compare", json={"time": "08:38:20"}).json()
    assert cmp["saved"] is False and cmp["cusps"][0]["candidate"][2] != cmp["cusps"][0]["recorded"][2]
    assert c.get(f"/api/clients/{a}").json() == before
    assert c.get(f"/api/clients/{a}/journal").json()["entries"] == []
    assert c.post(f"/api/clients/{a}/birthtime", json={"events": EVENTS[:1]}).status_code == 422
    assert c.post(f"/api/clients/{a}/birthtime", json={"span_minutes": 121}).status_code == 422


def test_performance_two_hours_six_events():
    t = time.perf_counter()
    r = RT.rectify(BIRTH, S, JUDGE, span_minutes=120, events=EVENTS, gender="male", today=ANCHOR)
    took = time.perf_counter() - t
    assert len(r["segments"]) > 300 and took < 10, took


