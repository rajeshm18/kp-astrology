"""kp_rules on the built-in example birth (1957-04-09 08:45, 25.45 N 81.8333333 E, UTC+5.5):
promise, timing invariants, node agency, special checks, rendering."""
import copy
import json
from datetime import date, timedelta

import pytest

from kp import compute_chart
from kp.dasha import expand
from kp.timeutil import datetime_from_jd
from kp_rules import EVENTS, analyze_event, general_reading, render_text
from kp_rules.common import chart_tz, local_midnight_jd, node_resolution
from kp_rules.promise import decide

ANCHORS = [date(1975, 3, 1), date(1990, 7, 15), date(2005, 1, 1), date(2026, 11, 11)]


@pytest.fixture(scope="module")
def chart():
    return compute_chart("Example Chart (Allahabad 1957)", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5)


@pytest.fixture(scope="module")
def all_analyses(chart):
    out = []
    for anchor in ANCHORS:
        for e in EVENTS:
            out.append(analyze_event(chart, e.id, anchor=anchor, gender="Male"))
    return out


# ------------------------------------------------------------------ promise
def test_marriage_chain_and_verdict(chart):
    a = analyze_event(chart, "marriage", anchor=date(2026, 11, 11))
    ch = a["chain"]
    assert ch["cusp"] == 7 and ch["csl"] == chart["cusps"][6]["sub_lord"] == "Mercury"
    lv = {x["level"]: x for x in ch["levels"]}
    assert lv["STAR-LORD"]["planet"] == "Venus" and lv["SUB-LORD"]["planet"] == "Venus"
    sig = {r["planet"]: r["all_houses"] for r in chart["significators"]["planets"]}
    assert lv["PLANET"]["houses"] == sig["Mercury"] and lv["STAR-LORD"]["houses"] == sig["Venus"]
    w = a["verdict"]["weighting"]
    assert w["net"] == -5 and w["lines"][-2] == "VERDICT: CONDITIONAL leaning NO"
    assert a["verdict"]["code"] == "CONDITIONAL_LEAN_NO"
    assert a["timing"]["status"] == "not_applicable" and a["timing"]["periods"] == []
    pun = next(c for c in a["checks"] if c["id"] == "punarphoo")
    assert pun["flag"] and "Moon is in Saturn's star" in pun["result"]       # Moon's star lord is Saturn
    json.dumps(a)                                                             # JSON-serialisable


def test_yes_promise_foreign_travel(chart):
    a = analyze_event(chart, "foreign_travel", anchor=date(2026, 11, 11))
    assert a["verdict"]["code"] == "YES" and a["verdict"]["timing_allowed"]
    assert a["timing"]["status"] == "computed" and a["timing"]["primary"]["label"] == "PRIMARY WINDOW"


def test_no_promise_yields_no_timing(chart):
    # 7th CSL Mercury -> star lord Venus signifies 1,2,5,6,11,12: all Team B here -> NO
    a = analyze_event(chart, custom={"label": "Synthetic NO", "cusp": 7, "favorable": [3, 4],
                                      "unfavorable": [1, 2, 5, 6, 11, 12]}, anchor=date(2026, 11, 11))
    assert a["verdict"]["code"] == "NO"
    tm = a["timing"]
    assert tm["status"] == "not_applicable" and tm["message"] == "Timing not applicable — event not promised."
    assert tm["periods"] == [] and tm["primary"] is None and tm["sookshma"] is None
    assert "Timing not applicable — event not promised." in render_text(a)


def _lv(level, houses, fav, unfav):
    f = [h for h in houses if h in fav]
    u = [h for h in houses if h in unfav]
    st = "favorable-only" if f and not u else "unfavorable-only" if u and not f else "mixed" if f else "neutral"
    return {"level": level, "houses": houses, "favorable": f, "unfavorable": u, "state": st}


def _decide(planet, star, sub, fav=(2, 7, 11), unfav=(1, 6, 10, 12)):
    ch = {"levels": [_lv("PLANET", planet, fav, unfav), _lv("STAR-LORD", star, fav, unfav),
                     _lv("SUB-LORD", sub, fav, unfav)]}
    return decide(list(fav), list(unfav), ch)


def test_verdict_level_rule_5a():
    assert _decide([2], [2, 7], [11])["code"] == "YES"
    assert _decide([1], [1, 6], [12])["code"] == "NO"
    # 5A.4: star purely favorable vs planet purely unfavorable -> CONDITIONAL with 9.1B lean
    d = _decide([1, 6, 10, 12], [2], [3])
    assert d["contradiction_5a4"] and d["code"] == "CONDITIONAL_BALANCED"     # -4 + 3 = -1
    # 5A.3: strongly unfavorable sub downgrades YES (never to NO)
    d = _decide([3], [2, 7], [1, 6])
    assert d["code"] == "CONDITIONAL_LEAN_YES" and d["sub_adjusted"]          # 6 - 2 = +4
    assert _decide([3], [2], [1, 6, 10])["code"] == "CONDITIONAL_BALANCED"    # 3 - 3 = 0
    # 5A.3: borderline NO + favorable sub -> CONDITIONAL-negative
    d = _decide([2, 1], [1], [11])
    assert d["code"] == "CONDITIONAL_NEGATIVE"                                # 0 - 3 + 1 = -2
    assert _decide([3], [1, 6], [11])["code"] == "NO"                         # -6 + 1 = -5: not borderline
    # mixed star level -> CONDITIONAL from net score; neutral star level likewise
    assert _decide([2, 7], [2, 7, 1], [11])["code"] == "CONDITIONAL_LEAN_YES"
    assert _decide([2], [3, 4], [5])["code"] == "CONDITIONAL_BALANCED"
    # the 9.1B arithmetic is always present
    assert _decide([2], [2, 7], [11])["weighting"]["lines"][0].startswith("=== MIXED")


# ------------------------------------------------------------------ timing invariants
def test_exactly_one_primary_and_windows_in_range(chart, all_analyses):
    tz = chart_tz(chart)
    computed = 0
    for a in all_analyses:
        tm = a["timing"]
        if tm["status"] != "computed":
            assert tm["periods"] == [] and tm["primary"] is None
            continue
        computed += 1
        labels = [p["label"] for p in tm["periods"]]
        assert labels.count("PRIMARY WINDOW") == (1 if tm["primary"] else 0)
        assert labels.count("PRIMARY WINDOW") <= 1
        lo = local_midnight_jd(date.fromisoformat(tm["range_start"]), tz)
        hi = local_midnight_jd(date.fromisoformat(tm["range_end"]), tz)
        for p in tm["periods"]:
            assert lo - 1e-9 <= p["window_start_jd"] < p["window_end_jd"] <= hi + 1e-9
            assert p["start_jd"] < hi and p["end_jd"] > lo
            if p["label"] == "PREPARATORY PHASE":
                assert p["dba"]["code"] == "WEAK" and p["start_jd"] < tm["primary"]["start_jd"]
            if p["label"] == "SECONDARY WINDOW":
                assert p["dba"]["code"] in ("STRONG", "MODERATE")
        # consecutive Antaras tile the range without gaps
        for x, y in zip(tm["periods"], tm["periods"][1:]):
            assert abs(x["end_jd"] - y["start_jd"]) < 1e-9
        assert tm["periods"][0]["start_jd"] <= lo and tm["periods"][-1]["end_jd"] >= hi
        if tm["primary"]:
            # ranking: primary is rank 1 and the ranking is ordered by the protocol key
            assert tm["ranking"][0]["rank"] == 1
            keys = [(-r["strength"], -r["a_fav"], -r["b_fav"], -r["d_fav"], r["unfav_activated"]) for r in tm["ranking"]]
            assert keys == sorted(keys)
    assert computed >= 20


def test_sookshma_stays_inside_antara(all_analyses):
    seen = 0
    for a in all_analyses:
        s = a["timing"].get("sookshma")
        if not s:
            continue
        p = a["timing"]["primary"]
        seen += 1
        assert len(s["rows"]) == 9 and s["antara"] == p["lords"]
        for r in s["rows"]:
            assert p["start_jd"] - 1e-9 <= r["start_jd"] < r["end_jd"] <= p["end_jd"] + 1e-9
            if r["kept"]:
                assert r["favorable"] and r["in_window"]
                assert p["window_start_jd"] - 1e-9 <= r["window_start_jd"] < r["window_end_jd"] <= p["window_end_jd"] + 1e-9
        assert abs(s["rows"][0]["start_jd"] - p["start_jd"]) < 1e-9 and abs(s["rows"][-1]["end_jd"] - p["end_jd"]) < 1e-9
    assert seen >= 10


def test_dba_rows_match_engine_dasha(chart):
    a = analyze_event(chart, "foreign_travel", anchor=date(2026, 11, 11))
    tz = chart_tz(chart)
    for p in a["timing"]["periods"][:10]:
        mid = (p["start_jd"] + p["end_jd"]) / 2
        md = next(m for m in chart["dasha"]["mahadashas"] if m["start_jd"] <= mid < m["end_jd"])
        bh = next(b for b in md["antardashas"] if b["start_jd"] <= mid < b["end_jd"])
        an = next(x for x in expand(bh, tz) if x["start_jd"] <= mid < x["end_jd"])
        assert an["lords"] == p["lords"]
        assert datetime_from_jd(p["start_jd"], tz).isoformat() == p["start"]


def test_outside_range_window_when_none_in_range(chart):
    """Synthetic significations: only Venus, Jupiter, Mercury signify the favorable house, so a short range
    inside a bhukti whose D and B lords are neither has no STRONG/MODERATE period."""
    c = copy.deepcopy(chart)
    for r in c["significators"]["planets"]:
        r["all_houses"] = [7] if r["planet"] in ("Venus", "Jupiter", "Mercury") else [3]
    tz = chart_tz(c)
    target = next(b for md in c["dasha"]["mahadashas"] for b in md["antardashas"]
                  if not set(b["lords"]) & {"Venus", "Jupiter", "Mercury", "Rahu", "Ketu"}
                  and b["end_jd"] - b["start_jd"] > 200 and b["start"][:4] > "1960")
    anchor = date.fromisoformat(target["start"][:10]) + timedelta(days=2)
    a = analyze_event(c, custom={"label": "synthetic", "cusp": 7, "favorable": [7], "unfavorable": [3]},
                      anchor=anchor, range_years=0.25)
    tm = a["timing"]
    assert a["verdict"]["code"] == "YES"          # 7th CSL Mercury in Venus's star -> [7]
    assert tm["status"] == "computed" and tm["primary"] is None
    assert all(p["dba"]["code"] in ("WEAK", "BLOCKED") for p in tm["periods"])
    o = tm["outside_range"]
    assert o and o["label"] == "OUTSIDE REQUESTED RANGE" and o["dba"]["code"] in ("STRONG", "MODERATE")
    assert o["start_jd"] >= local_midnight_jd(date.fromisoformat(tm["range_end"]), tz) - 1e-9
    assert "OUTSIDE REQUESTED RANGE" in tm["message"]
    assert not any(p["label"] for p in tm["periods"])


# ------------------------------------------------------------------ node agency
def test_node_agency_priority_on_example(chart):
    k = node_resolution(chart, "Ketu", [2, 7, 11], [1, 6, 10, 12])
    assert chart["node_agency"]["Ketu"]["conjunct_same_sign"][0]["planet"] == "Mercury"
    assert k["deciding"] == "Mercury" and k["deciding_via"] == "conjunction"
    sig = {r["planet"]: r["all_houses"] for r in chart["significators"]["planets"]}
    assert k["effective_houses"] == sorted(set(sig["Ketu"]) | set(sig["Mercury"]))
    assert [a["via"] for a in k["agents"]] == ["conjunction", "star lord", "sign lord"]
    r = node_resolution(chart, "Rahu")
    assert r["deciding"] == "Mercury" and r["deciding_via"] == "aspect"


def test_node_agency_priority_order_and_conflict(chart):
    c = copy.deepcopy(chart)
    na = c["node_agency"]["Rahu"]
    sig = {r["planet"]: r for r in c["significators"]["planets"]}
    sig["Moon"]["all_houses"], sig["Sun"]["all_houses"] = [2, 7, 11], [1, 6, 12]
    sig["Rahu"]["all_houses"] = [3]
    na.update(conjunct_same_sign=[{"planet": "Moon", "separation_deg": 3.0}], aspected_by=["Sun"],
              star_lord="Saturn", sign_lord="Venus")
    r = node_resolution(c, "Rahu", [2, 7, 11], [1, 6, 10, 12])
    assert r["deciding"] == "Moon" and r["effective_houses"] == [2, 3, 7, 11]
    assert [a["planet"] for a in r["agents"]] == ["Moon", "Sun", "Saturn", "Venus"]
    assert r["agents"][1]["role"].startswith("conflicting") and len(r["flags"]) >= 1
    na.update(conjunct_same_sign=[])
    r = node_resolution(c, "Rahu", [2, 7, 11], [1, 6, 10, 12])
    assert r["deciding"] == "Sun" and r["deciding_via"] == "aspect"
    na.update(aspected_by=[])
    r = node_resolution(c, "Rahu", [2, 7, 11], [1, 6, 10, 12])
    assert r["deciding"] == "Saturn" and r["deciding_via"] == "star lord" and "star-lord agency" in r["basis"]


def test_node_in_chain_is_resolved(chart):
    # 10th CSL is Ketu in the example chart
    a = analyze_event(chart, "career", anchor=date(2026, 11, 11))
    assert a["chain"]["csl"] == "Ketu"
    lv = a["chain"]["levels"][0]
    assert lv["node_agency"]["deciding"] == "Mercury" and lv["houses"] == lv["node_agency"]["effective_houses"]
    nc = next(c for c in a["checks"] if c["id"] == "node_agency")
    assert nc["status"] == "applied"
    assert next(f for f in a["footer"] if f["item"] == "ADVERSARIAL PASS")["evidence"].startswith(
        "If this verdict were wrong, the most likely error would be node agency")


# ------------------------------------------------------------------ special checks
def test_special_checks_scoping(chart):
    a = analyze_event(chart, "childbirth", gender="Female", anchor=date(2026, 11, 11))
    assert a["event"]["cusp"] == 5
    barren = next(c for c in a["checks"] if c["id"] == "barren")
    assert barren["status"] == "applied"
    bad = next(c for c in a["checks"] if c["id"] == "badhaka")
    assert bad["status"] == "not_applicable" and "9th" in bad["result"]      # Taurus lagna -> fixed -> 9th
    h = analyze_event(chart, "disease", anchor=date(2026, 11, 11))
    bad = next(c for c in h["checks"] if c["id"] == "badhaka")
    assert bad["status"] == "applied" and bad["details"]["house"] == 9
    assert next(c for c in h["checks"] if c["id"] == "punarphoo")["status"] == "not_applicable"
    lt = analyze_event(chart, "longevity_threat", anchor=date(2026, 11, 11))
    assert lt["supporting"][0]["cusp"] == 9 and "Badhaka" in lt["supporting"][0]["note"]


def test_retrograde_check(chart):
    c = copy.deepcopy(chart)
    a = analyze_event(c, "marriage", anchor=date(2026, 11, 11))     # star lord Venus, direct
    r = next(x for x in a["checks"] if x["id"] == "retrograde")
    assert not r["flag"] and "direct" in r["result"]
    next(p for p in c["planets"] if p["planet"] == "Venus")["retrograde"] = True
    a = analyze_event(c, "marriage", anchor=date(2026, 11, 11))
    r = next(x for x in a["checks"] if x["id"] == "retrograde")
    assert r["flag"] and r["delay_flag"] and "Delay indicated" in r["result"]
    assert "retrograde" in a["delay_flags"] and a["confidence"]["level"] == "LOW"   # + Punarphoo = 2 flags


def test_ruling_planet_confirmation(chart):
    from datetime import datetime, timezone
    from kp_rules import ruling_at
    rp = ruling_at(datetime(2026, 11, 11, 10, 0), 13.08, 80.27, 5.5, label="Chennai")
    a = analyze_event(chart, "foreign_travel", anchor=date(2026, 11, 11), rp=rp)
    r = a["ruling_planets"]
    assert r["status"] in ("CONFIRMS", "CAUTION") and len(r["rp"]) == 4
    assert a["verdict"]["code"] == "YES"                    # RP never changes the verdict
    b = analyze_event(chart, "foreign_travel", anchor=date(2026, 11, 11))
    assert b["timing"]["primary"]["lords"] == a["timing"]["primary"]["lords"]


# ------------------------------------------------------------------ output
def test_render_text_sections_in_order(chart):
    a = analyze_event(chart, "foreign_travel", anchor=date(2026, 11, 11))
    t = render_text(a)
    heads = ["INPUT SUMMARY (LOCKED)", "KP ANALYSIS", "STEP 1 — EVENT PROMISE TEST", "STEP 2 — SUPPORTING CUSP",
             "STEP 3 — DBA ALIGNMENT", "STEP 4 — TRANSIT", "KP VERDICT", "TIMING", "FINAL ADVICE",
             "KP CHECK FOOTER"]
    pos = [t.index(x) for x in heads]
    assert pos == sorted(pos)
    assert t.count("PRIMARY WINDOW:") == 1 and "Anchor Date = 2026-11-11" in t
    for word in (" soon", "shortly", "upcoming"):
        assert word not in t.lower()
    assert "not a certainty" in t
    assert all(f["status"] in ("checked", "n/a") for f in a["footer"])


def test_general_reading(chart):
    r = general_reading(chart, date(2026, 11, 11))
    assert [c["cusp"] for c in r["cusps"]] == [1, 2, 4, 5, 7, 9, 10, 11, 12]
    assert all(e["verdict"] in ("Favorable", "Unfavorable", "Mixed") for c in r["cusps"] for e in c["evaluations"])
    assert r["current_dba"]["lords"] and r["next_dba"]["lords"] and r["current_dba"]["end"] == r["next_dba"]["start"]
    t = render_text(r)
    assert "GENERAL LIFE READING" in t and "CONSOLIDATED SUMMARY" in t
    json.dumps(r)
