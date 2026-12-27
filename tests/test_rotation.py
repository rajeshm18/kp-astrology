"""Phase 5 Part 4 - chart rotation for third-party questions (rules, API, local-AI interpretation)."""
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import kp_rules as rules
from app.server import create_app
from kp import compute_chart
from kp_llm import ask_collect
from kp_llm.compose import facts_for
from kp_llm.interpret import (OTHER, THIRD_PARTY_HINT, UNSUPPORTED, InterpretError, build_intents, interpret,
                              manual_intents, parse_and_validate, schema, system_prompt)
from tests.test_llm import EXAMPLE, FakeLLM, good_answer, intent, reply

TODAY = date(2026, 11, 11)


@pytest.fixture(scope="module")
def chart():
    return compute_chart("Example Chart (Allahabad 1957)", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5)


def test_resolve_rotation_table_and_errors():
    assert rules.resolve_rotation(None) is None and rules.resolve_rotation("self") is None
    r = rules.resolve_rotation("spouse")
    assert r["house"] == 7 and r["text"] == "Rotated chart: Spouse → house 7 treated as 1st (protocol)"
    protocol = {"spouse": 7, "mother": 4, "father": 9, "child": 5, "elder_sibling": 11, "younger_sibling": 3,
                "boss": 10, "opponent": 6}
    for rel, hs in protocol.items():
        assert rules.RELATIONS[rel][0] == hs and rules.RELATIONS[rel][2].startswith("protocol")
    assert rules.resolve_rotation("custom", 8)["house"] == 8
    assert rules.resolve_rotation(None, 1) is None                       # 1st house = the native
    for bad in (("cousin", None), ("custom", None), ("custom", 13), ("spouse", 5)):
        with pytest.raises(rules.RotationError):
            rules.resolve_rotation(*bad)


def test_rotate_chart_renumbers_everything(chart):
    rot = rules.resolve_rotation("spouse")
    r = rules.rotate_chart(chart, rot)
    assert chart.get("rotation") is None and r["rotation"]["house"] == 7       # original untouched
    for n in range(1, 13):
        nat = chart["cusps"][(7 - 1 + n - 1) % 12]
        assert r["cusps"][n - 1]["house"] == n and r["cusps"][n - 1]["longitude"] == nat["longitude"]
    ren = lambda h: (h - 7) % 12 + 1
    for p, q in zip(chart["planets"], r["planets"]):
        assert q["house"] == ren(p["house"]) and q["longitude"] == p["longitude"]
    nat_sig = {x["planet"]: x["all_houses"] for x in chart["significators"]["planets"]}
    for x in r["significators"]["planets"]:
        assert x["all_houses"] == sorted(ren(h) for h in nat_sig[x["planet"]]), x["planet"]
    assert r["dasha"] == chart["dasha"]                                         # the native's dasha


def test_spouse_career_is_native_4th_cusp(chart):
    a = rules.analyze_event(chart, "career", anchor=TODAY, rotation=rules.resolve_rotation("spouse"))
    assert a["chain"]["cusp"] == 10 and a["chain"]["csl"] == chart["cusps"][3]["sub_lord"]   # 10th from 7th = 4th
    assert a["input_lock"]["rotation"] == "Rotated chart: Spouse → house 7 treated as 1st (protocol)"
    assert "CHART ROTATION: Rotated chart: Spouse" in rules.render_text(a)
    natal = rules.analyze_event(chart, "career", anchor=TODAY)
    assert natal["input_lock"]["rotation"] == "None"
    g = rules.general_reading(chart, TODAY, rotation=rules.resolve_rotation("child"))
    assert g["rotation"].startswith("Rotated chart: Child") and g["cusps"][0]["csl"] == chart["cusps"][4]["sub_lord"]


# ------------------------------------------------------------------ API
@pytest.fixture()
def api(tmp_path: Path):
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json")
    with TestClient(app) as c:
        cid = c.post("/api/clients", json={**EXAMPLE, "gender": "Male"}).json()["id"]
        yield c, cid
    app.state.clients.close()


def test_api_rotation(api):
    c, cid = api
    rels = c.get("/api/events").json()["relations"]
    assert {"id": "spouse", "house": 7, "label": "Spouse", "source": "protocol"} in rels
    r = c.post(f"/api/clients/{cid}/predict", json={"event_id": "government_job", "rotation": {"relation": "child"},
                                                    "anchor_date": "2026-11-11"})
    assert r.status_code == 200, r.text
    a = r.json()["analysis"]
    assert a["input_lock"]["rotation"].startswith("Rotated chart: Child (first child) → house 5")
    assert "Child (first child)" in a["input_lock"]["subject"]
    r = c.post(f"/api/clients/{cid}/predict", json={"event_id": "marriage", "rotation": {"relation": "custom", "house": 3}})
    assert r.status_code == 200 and "house 3 treated as 1st" in r.json()["analysis"]["input_lock"]["rotation"]
    # a relative's childbirth needs the relative's gender: the client's stored gender is not used
    assert c.post(f"/api/clients/{cid}/predict", json={"event_id": "childbirth", "rotation": {"relation": "child"}}).status_code == 422
    assert c.post(f"/api/clients/{cid}/predict", json={"event_id": "childbirth"}).status_code == 200
    r = c.post(f"/api/clients/{cid}/predict", json={"event_id": "childbirth", "gender": "Female",
                                                    "rotation": {"relation": "child"}})
    assert r.status_code == 200 and r.json()["analysis"]["event"]["cusp"] == 5
    r = c.post(f"/api/clients/{cid}/reading", json={"rotation": {"relation": "mother"}})
    assert r.status_code == 200 and "CHART ROTATION" in r.json()["text"]
    for bad in ({"relation": "cousin"}, {"relation": "custom"}, {"relation": "spouse", "house": 4}, {"house": 13}):
        assert c.post(f"/api/clients/{cid}/predict", json={"event_id": "marriage", "rotation": bad}).status_code == 422


# ------------------------------------------------------------------ local AI
def test_interpreter_schema_and_prompt_offer_relations():
    s = schema()
    rel = s["properties"]["intents"]["items"]["properties"]["relation"]
    assert rel["enum"][0] == "self" and "spouse" in rel["enum"] and rel["enum"][-1] == OTHER
    assert "relation" in s["properties"]["intents"]["items"]["required"]
    p = system_prompt()
    assert "Never give a house number" in p and "child = son / daughter" in p
    bad = json.loads(reply(intent("career")))
    bad["intents"][0]["relation"] = "7"
    with pytest.raises(InterpretError):
        parse_and_validate(json.dumps(bad))


def test_relation_maps_in_code_not_by_model():
    d = json.loads(reply(intent("government_job", about_other_person=True, relation="child"),
                         intent("marriage", about_other_person=True, relation=OTHER),
                         intent("marriage")))
    its = build_intents(d, "my son's government job, my neighbour's marriage and my marriage", TODAY, [])
    son, other, own = its
    assert son.topic == "government_job" and son.relation == "child" and son.as_dict()["rotation_house"] == 5
    assert "chart rotated (5th house as 1st)" in son.mapping_note and "(Child (first child))" in son.label
    assert other.topic == UNSUPPORTED and other.message == THIRD_PARTY_HINT
    assert own.topic == "marriage" and own.relation is None
    # about_other_person without a listed relation is still refused
    d = json.loads(reply(intent("career", about_other_person=True)))
    assert build_intents(d, "my cousin's job", TODAY, [])[0].topic == UNSUPPORTED
    # manual intents (topic picker / follow-ups) carry the relation
    (m,) = manual_intents([{"topic": "career", "relation": "spouse"}], TODAY)
    assert m.relation == "spouse" and m.about_other_person
    with pytest.raises(InterpretError):
        manual_intents([{"topic": "career", "relation": "cousin"}], TODAY)


def _analyze_with(chart):
    def analyze(it):
        rot = rules.resolve_rotation(it.relation, it.rotation_house)
        a = rules.analyze_event(chart, it.topic, anchor=it.time.anchor, range_years=it.time.range_years,
                                rotation=rot, subject="Example")
        return a, rules.render_text(a)
    return analyze


def test_ask_relative_question_and_follow_up(chart):
    llm = FakeLLM(intents=[reply(intent("government_job", "next 3 years", about_other_person=True, relation="child")),
                           reply(intent("explain_previous"))],
                  answers=[good_answer, good_answer])
    out = ask_collect(llm, "will my son get a government job in the next 3 years", today=TODAY,
                      analyze=_analyze_with(chart))
    (item,) = out["items"]
    a = item["analysis"]
    assert a["input_lock"]["rotation"].startswith("Rotated chart: Child (first child) → house 5")
    f = facts_for(a)
    assert f["question_is_about"] == "the client's child" and "Example" not in json.dumps(f)
    assert "question_is_about" in llm.calls[1][1]["content"]
    prev = [{"topic": "government_job", "relation": "child", "anchor_date": "2026-11-11", "range_years": 3}]
    out = ask_collect(llm, "why?", today=TODAY, analyze=_analyze_with(chart), previous=prev)
    (fu,) = out["items"]
    assert fu["followup"] and fu["analysis"]["input_lock"]["rotation"].startswith("Rotated chart: Child")


def test_api_ask_relative(tmp_path):
    fake = FakeLLM(intents=[reply(intent("career", about_other_person=True, relation="spouse"))], answers=[good_answer])
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json", llm_factory=lambda s: fake)
    c = TestClient(app)
    cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
    r = c.post(f"/api/clients/{cid}/ask", json={"question": "how will my wife's career go"})
    assert r.status_code == 200, r.text
    (item,) = r.json()["items"]
    assert item["intent"]["relation"] == "spouse" and item["intent"]["rotation_house"] == 7
    assert item["analysis"]["input_lock"]["rotation"].startswith("Rotated chart: Spouse")
    app.state.clients.close()
