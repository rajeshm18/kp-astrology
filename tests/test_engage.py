"""Client engagement: the 'What this means for you' arc, 'Ask next' follow-ups and the basis-paragraph guard."""
import copy
import json
from datetime import date

import pytest

import kp_rules as rules
from app.server import clean
from kp import compute_chart
from kp_llm.compose import JARGON_B, engine_houses, guard, likelihood_problems, shape_problems, template_text
from kp_rules import followups as FU
from kp_rules import plain as P
from tests.test_llm import A_OK, EXAMPLE, FakeLLM, good_answer, intent, pad, reply, two

TODAY = date(2026, 11, 12)
CODES = ["YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_BALANCED", "CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE", "NO"]
TOPICS = [e.id for e in rules.EVENTS] + [FU.GENERAL, "custom"]


@pytest.fixture(scope="module")
def chart():
    return clean(compute_chart(EXAMPLE["name"], "1957-04-09", "08:45", 25.45, 81.8333333, 5.5))


# ------------------------------------------------------------------ follow-up bank
def _check_six(out, topic, allow_sensitive):
    assert len(out) == 6, (topic, len(out))
    ids = [x["id"] for x in out]
    assert len(set(ids)) == 6, ids
    for x in out:
        t = x["request"]["topic"]
        assert t == FU.GENERAL or t in rules.EVENTS_BY_ID, t
        assert t != topic                                        # never the event just asked
        assert x["request"]["relation"] in (None, *rules.RELATIONS)
        assert x["text"] and x["text_hinglish"] and x["closing"] and "{" not in x["text"] + x["text_hinglish"]
        assert x["text"].endswith("?") and x["text_hinglish"].endswith("?")
        if not allow_sensitive:
            assert not (t in rules.EVENTS_BY_ID and rules.EVENTS_BY_ID[t].sensitive), (topic, t)


@pytest.mark.parametrize("kind", ["event", "horary", "postdiction", "reading"])
def test_six_followups_for_every_topic_kind_verdict_and_setting(kind):
    for topic in TOPICS:
        for code in CODES + [None]:
            for rel in (None, "child", "spouse", "mother", "boss", "custom"):
                for sens in (False, True):
                    for gk in (False, True):
                        out = FU.ask_next(topic, code, relation=rel, kind=kind, allow_sensitive=sens, gender_known=gk)
                        _check_six(out, topic, sens)
                        base = FU.ask_next(topic, code, relation=rel, kind=kind)
                        assert [x["id"] for x in out[:4]] == [x["id"] for x in base[:4]]   # settings: last places only


def test_followups_resolve_in_the_engine(chart):
    """Every follow-up request is something the engine can actually answer."""
    seen = set()
    for topic in TOPICS:
        for rel in (None, "child"):
            for x in FU.ask_next(topic, "YES", relation=rel, allow_sensitive=True, gender_known=True) + \
                     FU.ask_next(topic, "NO", relation=rel, allow_sensitive=True, gender_known=True):
                key = (x["request"]["topic"], x["request"]["relation"])
                if key in seen:
                    continue
                seen.add(key)
                rot = rules.resolve_rotation(key[1]) if key[1] else None
                if key[0] == FU.GENERAL:
                    assert rules.general_reading(chart, TODAY, rotation=rot)["plain"]
                else:
                    a = rules.analyze_event(chart, key[0], gender="female", anchor=TODAY, rotation=rot,
                                            allow_sensitive=True)
                    assert a["verdict"]["code"] in CODES
    assert len(seen) > 40


def test_sensitive_only_when_enabled_and_negative_leads_with_alternatives():
    off = FU.ask_next("health_good", "YES")
    on = FU.ask_next("health_good", "YES", allow_sensitive=True)
    assert "longevity_threat" not in [x["request"]["topic"] for x in off]
    assert on[-1]["request"]["topic"] == "longevity_threat"
    assert "childbirth" not in [x["request"]["topic"] for x in FU.ask_next("marriage", "YES")]
    assert "childbirth" in [x["request"]["topic"] for x in FU.ask_next("marriage", "YES", gender_known=True)]
    assert FU.ask_next("job_change", "NO")[0]["request"]["topic"] == "promotion"            # alternatives first
    assert FU.ask_next("job_change", "YES")[0]["request"]["topic"] == "salary_increase"     # related first
    kid = FU.ask_next("education", "YES", relation="child")
    assert kid[0]["request"] == {"topic": "exam_pass", "relation": "child", "range_years": 5.0}
    assert kid[0]["text"] == "Will my child clear the next big exam?"
    assert "mere bachche ko" in kid[0]["text_hinglish"]
    assert all(x["request"]["relation"] is None for x in FU.ask_next("career", "YES", relation="boss"))


# ------------------------------------------------------------------ paragraph B arc, every verdict class
def _forced(chart, eid, code, **kw):
    """The plain layer re-run with a forced verdict class (to reach classes this chart does not produce)."""
    a = clean(rules.analyze_event(chart, eid, gender="female", anchor=TODAY, **kw))
    a = copy.deepcopy(a)
    a["verdict"]["code"] = code
    if code in ("NO",):
        a["timing"] = {**a["timing"], "status": "not_applicable", "primary": None}
    a["plain"] = P.explain_event(a)
    return a


@pytest.mark.parametrize("code", CODES)
def test_template_arc_every_verdict(chart, code):
    for eid in ("property_purchase", "marriage", "career", "disease", "foreign_travel", "education", "legal_defeat"):
        for rot in (None, rules.resolve_rotation("child")):
            a = _forced(chart, eid, code, rotation=rot)
            pl = a["plain"]
            for B, lang in ((pl["paragraph_b"], "english"), (pl["paragraph_b_hinglish"], "hinglish")):
                n = len(B.split())
                assert P.B_MIN <= n <= P.B_MAX, (eid, code, lang, n, B)
                assert B.endswith("?") and B.count("?") == 1, B
                assert not P.RELATIVE_TIME.search(B), B
                assert not JARGON_B.search(B), (eid, code, JARGON_B.search(B))
                assert likelihood_problems(B, code) == [], (eid, code, lang, likelihood_problems(B, code), B)
                assert shape_problems(B) == []
            g = guard(template_text(a), a)
            assert g.ok, (eid, code, g.problems)
            from kp_llm.compose import join_paragraphs, template_paragraphs
            gh = guard(join_paragraphs(template_paragraphs(a, "hinglish")), a, language="hinglish")
            assert gh.ok, (eid, code, gh.problems)


def test_closing_question_points_at_the_first_followups(chart):
    a = clean(rules.analyze_event(chart, "property_purchase", anchor=TODAY))
    follow = FU.ask_next_for(a)
    q = a["plain"]["closing_question"]
    assert follow[0]["closing"] in q and follow[1]["closing"] in q and a["plain"]["paragraph_b"].endswith(q)
    # different events open differently
    openings = {clean(rules.analyze_event(chart, e, anchor=TODAY))["plain"]["paragraph_b"].split(" ")[0]
                for e in ("property_purchase", "health_good", "wealth", "legal_victory", "recovery")}
    assert len(openings) >= 3


def test_horary_postdiction_and_reading_variants(chart):
    from kp import horary_chart
    from zoneinfo import ZoneInfo
    from datetime import datetime
    hc = clean(horary_chart(77, datetime(2026, 11, 12, 10, 0, tzinfo=ZoneInfo("Asia/Kolkata")), 25.45, 81.83))
    h = clean(rules.analyze_event(hc, "job_change"))
    B = h["plain"]["paragraph_b"]
    assert "the chart cast for your question" in B.lower() or "chart cast for your question" in B
    assert B.endswith("?") and guard(template_text(h), h).ok
    pdn = clean(rules.analyze_event(chart, "job_change", event_date=date(1990, 6, 15)))
    pb = pdn["plain"]["paragraph_b"]
    assert pb.startswith("You asked whether the chart reflects a change of job on 15 June 1990") and pb.endswith("?")
    assert P.B_MIN <= len(pb.split()) <= P.B_MAX and guard(template_text(pdn), pdn).ok
    r = clean(rules.general_reading(chart, TODAY))
    assert r["plain"]["paragraph_b"].endswith("?") and guard(template_text(r), r).ok


# ------------------------------------------------------------------ guard extensions
def test_guard_shape_rules(chart):
    m = clean(rules.analyze_event(chart, "marriage", anchor=TODAY))
    b = "Marriage looks unlikely at present."
    assert guard(two(A_OK, b), m).ok
    g = guard(f"Astrological basis: {A_OK}\n\nWhat this means for you: {b}", m)        # too short, no question
    assert any("words" in p for p in g.problems) and any("question" in p for p in g.problems)
    assert any("ONE question" in p for p in guard(two(A_OK, pad(b + " Why?")), m).problems)
    assert any("relative time" in p for p in guard(two(A_OK, b + " Things may move soon."), m).problems)
    assert any("repeated" in p for p in guard(two(A_OK, b + " Again, it looks unlikely at present."), m).problems)


def test_basis_house_guard(chart):
    m = clean(rules.analyze_event(chart, "marriage", anchor=TODAY))
    allowed = engine_houses(m)
    missing = sorted(set(range(1, 13)) - allowed)
    assert missing and m["event"]["cusp"] in allowed
    b = "Marriage looks unlikely at present."
    assert guard(two(A_OK + f" The {m['event']['cusp']}th house is the main one.", b), m).ok
    g = guard(two(A_OK + f" The sub lord also signifies house {missing[0]}.", b), m)
    assert any(f"house {missing[0]} is not in the engine's data" in p for p in g.problems)


# ------------------------------------------------------------------ API: ask_next in responses
def test_api_predict_reading_and_ask_carry_ask_next(tmp_path):
    from fastapi.testclient import TestClient
    from app.server import create_app
    fake = FakeLLM(intents=[reply(intent("foreign_travel"))], answers=[good_answer, good_answer])
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json", llm_factory=lambda s: fake)
    c = TestClient(app)
    cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
    r = c.post(f"/api/clients/{cid}/predict", json={"event_id": "health_good", "anchor_date": "2026-11-12"}).json()
    assert len(r["ask_next"]) == 6 and "longevity_threat" not in json.dumps(r["ask_next"])
    s = c.get("/api/settings").json()["settings"]
    assert c.put("/api/settings", json={**s, "show_sensitive_events": True}).status_code == 200
    r = c.post(f"/api/clients/{cid}/predict", json={"event_id": "health_good", "anchor_date": "2026-11-12"}).json()
    assert r["ask_next"][-1]["request"]["topic"] == "longevity_threat"
    rd = c.post(f"/api/clients/{cid}/reading", json={"anchor_date": "2026-11-12"}).json()
    assert len(rd["ask_next"]) == 6
    out = c.post(f"/api/clients/{cid}/ask", json={"question": "foreign trip?"}).json()
    (item,) = out["items"]
    assert len(item["ask_next"]) == 6 and item["answer"]["source"] == "model"
    # a follow-up click: the request runs as an override (no interpretation by the model)
    fu = item["ask_next"][0]
    out2 = c.post(f"/api/clients/{cid}/ask", json={"question": fu["text"], "override": [fu["request"]]}).json()
    assert out2["items"][0]["intent"]["topic"] == fu["request"]["topic"] and len(fake.intents) == 0
    app.state.clients.close()
