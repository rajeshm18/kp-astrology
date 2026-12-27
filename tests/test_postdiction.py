"""Phase 5 Part 6 - postdiction / verification mode (output-format §4, 11A)."""
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.server import create_app
from kp import compute_chart
from kp.dasha import period_at
from kp_llm import ask_collect, guard
from kp_llm.compose import facts_for
from kp_llm.dates import parse_event_date
from kp_llm.interpret import UNSUPPORTED, build_intents
from kp_rules import analyze_event, render_text
from kp_rules.common import chart_tz
from tests.test_llm import EXAMPLE, FakeLLM, good_answer, intent, pad, reply

TODAY = date(2026, 11, 11)


@pytest.fixture(scope="module")
def chart():
    return compute_chart("Example", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5)


def test_results_follow_the_rules(chart):
    m = analyze_event(chart, "foreign_travel", event_date=date(2027, 4, 20))["postdiction"]
    assert m["result"] == "MATCH" and m["dba"]["code"] in ("STRONG", "MODERATE") and m["sookshma"]["favorable"]
    assert m["dba"]["lords"] == ["Mars", "Mercury", "Saturn"] and not m["causes"]
    x = analyze_event(chart, "foreign_travel", event_date=date(2027, 3, 1))["postdiction"]
    assert x["result"] == "MISMATCH" and x["dba"]["code"] == "BLOCKED" and len(x["causes"]) == 3
    p = analyze_event(chart, "foreign_travel", event_date=date(2027, 1, 15))["postdiction"]
    assert p["result"] == "PARTIAL MATCH" and not p["sookshma"]["favorable"]
    # NO promise -> MISMATCH whatever the dasha
    n = analyze_event(chart, custom={"label": "syn", "cusp": 7, "favorable": [3, 4], "unfavorable": [1, 2, 5, 6, 11, 12]},
                      event_date=date(2000, 1, 1))["postdiction"]
    assert n["result"] == "MISMATCH" and n["promise_code"] == "NO"


def test_blind_dasha_on_date_matches_engine(chart):
    d = date(1990, 6, 15)
    a = analyze_event(chart, "job_change", event_date=d)
    pd = a["postdiction"]
    from datetime import datetime, time
    from kp.timeutil import jd_from_datetime
    tz = chart_tz(chart)
    run = period_at(chart["dasha"], jd_from_datetime(datetime.combine(d, time(12)).replace(tzinfo=tz)), 4, tz)
    assert pd["dba"]["lords"] == run[2]["lords"] and pd["sookshma"]["lord"] == run[3]["lords"][-1]
    # the promise part is identical to a normal analysis (blind: the outcome changes nothing)
    plain = analyze_event(chart, "job_change", anchor=d)
    assert a["verdict"] == plain["verdict"] and a["chain"] == plain["chain"]
    assert a["timing"]["anchor"] == d.isoformat() and a["input_lock"]["mode"].startswith("Postdiction")
    txt = render_text(a)
    assert "POSTDICTION / VERIFICATION (11A)" in txt and f"POSTDICTION: {pd['result']}" in txt


def test_parse_event_date():
    assert parse_event_date("12 May 2001", TODAY) == (date(2001, 5, 12), "day")
    assert parse_event_date("on 2001-05-12", TODAY) == (date(2001, 5, 12), "day")
    assert parse_event_date("May 12th, 2001", TODAY) == (date(2001, 5, 12), "day")
    assert parse_event_date("March 2015", TODAY) == (date(2015, 3, 15), "month")
    assert parse_event_date("in 2010", TODAY) == (date(2010, 7, 1), "year")
    for bad in ("12/05/2001", "next year", "12 May 2030", ""):
        assert parse_event_date(bad, TODAY) is None, bad


def test_interpreter_postdiction_intent():
    d = json.loads(reply(intent("marriage", happened_on="12 May 1985")))
    (it,) = build_intents(d, "I got married on 12 May 1985, does my chart show it?", TODAY, [])
    assert it.event_date == date(1985, 5, 12) and it.time.anchor == date(1985, 5, 12)
    assert it.as_dict()["event_date"] == "1985-05-12" and "postdiction" in it.label
    d = json.loads(reply(intent("marriage", happened_on="sometime back")))
    (it,) = build_intents(d, "I married sometime back, does the chart show it", TODAY, [])
    assert it.topic == UNSUPPORTED and "could not be read" in it.message


def test_ask_postdiction_and_guard(chart):
    def analyze(it):
        a = analyze_event(chart, it.topic, anchor=it.time.anchor, range_years=it.time.range_years,
                          event_date=it.event_date, event_date_precision=it.event_date_precision)
        return a, render_text(a)

    def answer(messages):
        f = json.loads(messages[1]["content"].split("FACTS:\n", 1)[1])
        assert "primary_window" not in f and f["postdiction"]["event_date"] == "2027-04-20"
        return (f"Astrological basis: KP reads {f['topic']} from the {f['for_paragraph_A']['house_cusp']} cusp and "
                f"checks the dasha periods running on the event date.\n\nWhat this means for you: "
                + pad(f"{f['postdiction']['result_phrase_to_use']}: the chart agrees with the date you gave."))
    llm = FakeLLM(intents=[reply(intent("foreign_travel", happened_on="20 April 2027"))], answers=[answer])
    out = ask_collect(llm, "I travelled abroad on 20 April 2027 — does the chart show it?", today=date(2027, 6, 1),
                      analyze=analyze)
    (item,) = out["items"]
    assert item["analysis"]["postdiction"]["result"] == "MATCH"
    assert item["answer"]["source"] == "model", item["answer"]
    a = item["analysis"]
    A = "Astrological basis: KP reads this from the house cusp and the dasha periods on the event date.\n\n"
    ok = A + "What this means for you: " + pad("Confirmed by the chart: the periods then support this event well.")
    assert guard(ok, a).ok, guard(ok, a).problems
    bad = guard(A + "What this means for you: Not confirmed by the chart: the periods then do not support it.", a)
    assert any("contradicts the postdiction result" in p for p in bad.problems)
    miss = guard(A + "What this means for you: The chart says something about this event, more or less.", a)
    assert any("postdiction phrase \"Confirmed by the chart\" is missing" in p for p in miss.problems)
    assert "MATCH" in facts_for(a)["postdiction"]["result"]
    assert a["plain"]["postdiction"]["phrase"] == "Confirmed by the chart"


def test_api_postdiction(tmp_path: Path):
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json")
    c = TestClient(app)
    cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
    r = c.post(f"/api/clients/{cid}/predict", json={"event_id": "job_change", "event_date": "1990-06-15"})
    assert r.status_code == 200, r.text
    pd = r.json()["analysis"]["postdiction"]
    assert pd["result"] in ("MATCH", "PARTIAL MATCH", "MISMATCH") and "POSTDICTION:" in r.json()["text"]
    assert c.post(f"/api/clients/{cid}/predict", json={"event_id": "job_change", "event_date": "2999-01-01"}).status_code == 422
    r = c.post(f"/api/clients/{cid}/predict", json={"event_id": "marriage", "event_date": "1985-02-10",
                                                    "rotation": {"relation": "spouse"}})
    assert r.status_code == 200 and r.json()["analysis"]["postdiction"]
    assert c.post(f"/api/clients/{cid}/predict", json={"event_id": "marriage"}).json()["analysis"]["postdiction"] is None
    app.state.clients.close()
