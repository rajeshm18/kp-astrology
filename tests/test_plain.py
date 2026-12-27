"""Plain-language layer (kp_rules/plain.py): fixed everyday wording built from the engine's analysis."""
import json
import re
from datetime import date

import pytest

import kp_rules as rules
from app.server import clean
from kp import compute_chart
from kp_llm.compose import (CAPS_CODES, JARGON_B, RULE_CODES, guard, join_paragraphs, repair_verbs,
                            template_paragraphs)
from kp_rules import plain as P

TODAY = date(2026, 11, 12)


@pytest.fixture(scope="module")
def chart():
    return clean(compute_chart("Example Chart (Allahabad 1957)", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5))


def test_natural_dates():
    assert P.nat_date("2027-04-13T10:00:00+05:30") == "13 April 2027"
    assert P.nat_range("2027-04-13", "2027-06-02") == "between mid-April and early June 2027"
    assert P.nat_range("2029-12-12", "2030-05-09") == "between mid-December 2029 and early May 2030"
    assert P.nat_range("2029-05-13", "2029-05-30") == "from 13 May to 30 May 2029"
    assert P.nat_range("2026-12-28", "2027-01-10") == "from 28 December 2026 to 10 January 2027"
    assert P.nat_range("2027-03-02", "2027-03-29") == "from 2 March to 29 March 2027"


def test_verdict_phrase_table_is_complete_and_distinct():
    codes = ["YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_BALANCED", "CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE", "NO"]
    assert set(P.VERDICTS) == set(codes) == set(P.LIKELIHOOD) == set(P.VERDICTS_HINGLISH)
    assert len({v[0] for v in P.VERDICTS.values()}) == 6
    assert set(P.POSTDICTION) == {"MATCH", "PARTIAL MATCH", "MISMATCH"}
    for h in range(1, 13):                                     # every house has an everyday meaning
        assert P.HOUSE_GENERIC[h] and not JARGON_B.search(P.HOUSE_GENERIC[h])
    for ctx in P.HOUSE_CONTEXT.values():
        assert all(not JARGON_B.search(m) for m in ctx.values())


def test_every_event_has_two_clean_paragraphs(chart):
    for e in rules.EVENTS:
        a = clean(rules.analyze_event(chart, e.id, gender="female", anchor=TODAY))
        pl = a["plain"]
        assert pl["phrase"] == P.VERDICTS[a["verdict"]["code"]][0]
        A, B = pl["paragraph_a"], pl["paragraph_b"]
        assert B.endswith("?") and B.count("?") == 1 and pl["phrase"].lower() in B.lower()
        assert P.B_MIN <= len(B.split()) <= P.B_MAX, (e.id, len(B.split()))
        assert not JARGON_B.search(B), (e.id, JARGON_B.search(B))
        assert not RULE_CODES.search(A) and not CAPS_CODES.search(A), (e.id, A)
        assert "net score" not in (A + B).lower() and "team a" not in (A + B).lower()
        assert f"{rules.EVENTS_BY_ID[e.id].rows and a['event']['cusp']}" in A        # the cusp is named in A
        if a["timing"].get("primary"):
            assert pl["primary"]["in_words"] in B                                   # natural-language timing


def test_flags_in_everyday_words(chart):
    a = clean(rules.analyze_event(chart, "marriage", anchor=TODAY))            # Punarphoo flagged, leaning NO
    assert "Punarphoo" in a["plain"]["paragraph_a"]
    lean_yes = clean(rules.analyze_event(chart, "health_good", anchor=TODAY))  # badhaka flagged, leaning YES
    assert "Unexpected obstacles may need patience." in lean_yes["plain"]["paragraph_b"]
    assert "badhaka" in lean_yes["plain"]["paragraph_a"]


def test_rotation_speaks_about_the_relative(chart):
    rot = rules.resolve_rotation("child")
    a = clean(rules.analyze_event(chart, "government_job", rotation=rot, anchor=TODAY))
    B = a["plain"]["paragraph_b"]
    assert "a government job for your child" in B and "your own" not in B
    assert "for your child?" in B and B.endswith("?")                  # the closing question stays with the child
    assert "your chart" not in B                                        # the chart is the client's, rotated


def test_reading_has_area_sentences(chart):
    r = clean(rules.general_reading(chart, TODAY))
    pl = r["plain"]
    assert [x["cusp"] for x in pl["areas"]] == [1, 2, 4, 5, 7, 9, 10, 11, 12]
    assert all(x["sentence"].endswith(".") and not JARGON_B.search(x["sentence"]) for x in pl["areas"])
    assert not JARGON_B.search(pl["paragraph_b"]) and pl["paragraph_b"].endswith("?")
    assert P.B_MIN <= len(pl["paragraph_b"].split()) <= P.B_MAX
    assert "IN PLAIN WORDS" in rules.render_text(r)


def test_postdiction_plain(chart):
    a = clean(rules.analyze_event(chart, "job_change", event_date=date(1990, 6, 15)))
    pd = a["plain"]["postdiction"]
    assert pd["phrase"] == P.POSTDICTION[a["postdiction"]["result"]][0]
    assert a["plain"]["paragraph_b"].startswith("You asked whether the chart reflects a change of job on 15 June 1990")


def test_hinglish_template_passes_guard(chart):
    for eid in ("foreign_travel", "property_purchase", "promotion", "marriage", "health_good"):
        a = clean(rules.analyze_event(chart, eid, anchor=TODAY))
        g = guard(join_paragraphs(template_paragraphs(a, "hinglish")), a, language="hinglish")
        assert g.ok, (eid, g.problems)
        assert a["plain"]["paragraph_b_hinglish"].endswith("?")


def test_repair_verbs_only_changes_the_verb():
    assert repair_verbs("Venus governs houses 1, 2 and 11.") == "Venus signifies houses 1, 2 and 11."
    assert repair_verbs("Saturn rules house 7; they rule houses 2 and 3.") == \
        "Saturn signifies house 7; they signify houses 2 and 3."
    assert repair_verbs("The cusp is ruled by Mars.") == "The cusp is ruled by Mars."      # still refused by the guard


def test_api_predict_and_reading_carry_plain(tmp_path):
    from fastapi.testclient import TestClient
    from app.server import create_app
    from tests.test_llm import EXAMPLE
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json")
    c = TestClient(app)
    cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
    a = c.post(f"/api/clients/{cid}/predict", json={"event_id": "foreign_travel", "anchor_date": "2026-11-12"}).json()
    assert a["analysis"]["plain"]["phrase"] == "Clearly indicated" and "IN PLAIN WORDS" in a["text"]
    r = c.post(f"/api/clients/{cid}/reading", json={"anchor_date": "2026-11-12"}).json()
    assert len(r["reading"]["plain"]["areas"]) == 9
    json.dumps(a)
    app.state.clients.close()
