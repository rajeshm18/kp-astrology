"""Phase 4 (local AI) tests - a fake LLM client and httpx MockTransport; no LM Studio, no network."""
import json
from datetime import date
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

import kp_rules as rules
from app.server import clean, create_app
from kp import compute_chart
from kp_llm import (GUIDANCE, ChatResult, LLMClient, LLMResponseError, LLMUnavailable, URLNotAllowed, ask_collect,
                    compose, guard, interpret, resolve_time, template_text, validate_base_url)
from kp_llm.compose import extract_dates, facts_for
from kp_llm.interpret import CUSTOM_HINT, EXPLAIN, GENERAL, THIRD_PARTY_HINT, UNSUPPORTED

TODAY = date(2026, 11, 11)
EXAMPLE = {"name": "Example Chart (Allahabad 1957)", "birth_date": "1957-04-09", "birth_time": "08:45",
           "place": "Allahabad", "lat": 25.45, "lon": 81.8333333, "tz": "Asia/Kolkata", "utc_offset": "5.5"}


# ------------------------------------------------------------------ fakes / helpers
def intent(topic, time_phrase="", **kw):
    d = {"topic": topic, "subject_phrase": "", "mapping_note": f"-> {topic}", "time_phrase": time_phrase,
         "cusp_override": 0, "cusp_option": 0, "gender_hint": "unknown", "about_other_person": False,
         "relation": "self", "happened_on": ""}
    d.update(kw)
    return d


def reply(*intents, understood="Restated question.", language="english"):
    return json.dumps({"intents": list(intents), "understood_as": understood, "language": language})


# neutral padding that reaches the 100-200 word range of paragraph B and ends with one inviting question
PAD = ("Take the next steps calmly and plan them with practical advice from people you trust. Keep your paperwork, "
       "savings and daily routines in good order, because a clear head makes every decision easier. Talk things "
       "through with your family, give important choices the time they need, and look after your health and rest "
       "while you wait. Small, steady efforts add up, and they keep you ready for whatever the coming months bring. "
       "Notice what is working in your life and build on it, one sensible step at a time, without pushing harder "
       "than the situation allows.")
CLOSE_Q = "Would you like to look at another part of the chart next?"


def pad(b: str, close: str = CLOSE_Q) -> str:
    """A short test paragraph B made to satisfy the length and closing-question rules."""
    return f"{b} {PAD} {close}"


def good_answer(messages):
    """A rule-abiding two-paragraph answer built only from the FACTS in the prompt (what a well-behaved
    model does)."""
    facts = json.loads(messages[1]["content"].split("FACTS:\n", 1)[1])
    if facts["kind"] == "event":
        a = (f"KP reads {facts['topic']} from the {facts['for_paragraph_A']['house_cusp']} house cusp, whose sub lord "
             f"and its star lord decide the matter for this chart.")
        if facts.get("postdiction"):
            b = f"{facts['postdiction']['result_phrase_to_use']}: that is what the chart shows for the date you gave."
        else:
            b = facts["answer_sentence_to_use"]
            if "primary_window" in facts:
                b += f" The most supportive time is {facts['primary_window']['in_words']}."
    else:
        a = "KP reads each life area from the sub lord of its house cusp and that planet's star lord."
        b = "Your life shows some supportive and several mixed areas; each needs patience and planning."
    close = facts.get("for_paragraph_B", {}).get("closing_question_to_use") or CLOSE_Q
    return f"Astrological basis: {a}\n\nWhat this means for you: {pad(b, close)}"


def two(a: str, b: str) -> str:
    """Two labelled paragraphs; B is padded to a valid length with a closing question unless it has one."""
    return f"Astrological basis: {a}\n\nWhat this means for you: {b if b.rstrip().endswith('?') else pad(b)}"


class FakeLLM:
    """Queues: intent outputs (chat with response_format) and answer outputs (stream_chat / chat)."""

    def __init__(self, intents=(), answers=(), reachable=True, loaded=True):
        self.intents, self.answers = list(intents), list(answers)
        self.calls, self.reachable, self.loaded = [], reachable, loaded

    def _next(self, q, messages):
        out = q.pop(0)
        if callable(out):
            out = out(messages)
        if isinstance(out, Exception):
            raise out
        return out

    def chat(self, messages, **kw):
        self.calls.append(messages)
        q = self.intents if kw.get("response_format") else self.answers
        return ChatResult(content=self._next(q, messages), seconds=0.01)

    def stream_chat(self, messages, **kw):
        self.calls.append(messages)
        out = self._next(self.answers, messages)
        for i in range(0, len(out), 25):
            yield "reasoning", "thinking..."
            yield "content", out[i:i + 25]

    def health(self, timeout=3.0):
        return {"reachable": self.reachable, "models": [{"id": "openai/gpt-oss-20b", "type": "llm", "state": "loaded"}],
                "model": "openai/gpt-oss-20b", "model_available": True, "model_loaded": self.loaded,
                "error": None if self.reachable else "down"}

    def warmup(self):
        return ChatResult("OK")


@pytest.fixture(scope="module")
def chart():
    return clean(compute_chart(EXAMPLE["name"], "1957-04-09", "08:45", 25.45, 81.8333333, 5.5))


@pytest.fixture(scope="module")
def marriage(chart):          # CONDITIONAL (leaning NO), no timing
    return clean(rules.analyze_event(chart, "marriage", anchor=TODAY))


@pytest.fixture(scope="module")
def travel(chart):            # YES with a primary window
    return clean(rules.analyze_event(chart, "foreign_travel", anchor=date(2027, 1, 1), range_years=1))


@pytest.fixture(scope="module")
def house(chart):             # CONDITIONAL (leaning YES) with a primary window
    return clean(rules.analyze_event(chart, "property_purchase", anchor=TODAY))


# ------------------------------------------------------------------ loopback-only URL
@pytest.mark.parametrize("url,expected", [
    ("http://127.0.0.1:1234/v1", "http://127.0.0.1:1234/v1"),
    ("http://localhost:1234", "http://localhost:1234/v1"),
    ("http://[::1]:1234/v1/", "http://[::1]:1234/v1"),
    ("https://LOCALHOST:8443/v1", "https://localhost:8443/v1"),
])
def test_loopback_urls_accepted(url, expected):
    assert validate_base_url(url) == expected


@pytest.mark.parametrize("url", [
    "http://192.168.1.5:1234/v1", "http://example.com/v1", "http://127.0.0.1.evil.com/v1", "ftp://127.0.0.1/v1",
    "http://user:pw@127.0.0.1:1234/v1", "http://0.0.0.0:1234/v1", "http://10.0.0.1/v1", "", "127.0.0.1:1234",
    "http://127.0.0.1:1234/v1?x=1", "http://[2001:db8::1]:1234/v1", "http://localhost.:1234@evil.com/v1",
])
def test_non_loopback_urls_refused(url):
    with pytest.raises(URLNotAllowed):
        validate_base_url(url)
    with pytest.raises(URLNotAllowed):
        LLMClient(url)


# ------------------------------------------------------------------ http client (MockTransport)
def _client(handler):
    return LLMClient("http://127.0.0.1:1234/v1", "m", transport=httpx.MockTransport(handler))


def test_client_chat_separates_reasoning_and_strips_think():
    def h(req):
        body = json.loads(req.content)
        assert body["reasoning_effort"] == "low" and body["model"] == "m"
        return httpx.Response(200, json={"model": "m", "choices": [{"finish_reason": "stop", "message": {
            "content": "<think>secret</think>Hello", "reasoning": "chain of thought"}}]})
    r = _client(h).chat([{"role": "user", "content": "hi"}])
    assert r.content == "Hello" and r.reasoning == "chain of thought"


def test_client_stream_and_errors():
    sse = ('data: {"choices":[{"delta":{"reasoning":"hmm"}}]}\n\n'
           'data: {"choices":[{"delta":{"content":"Hel"}}]}\n\n'
           'data: {"choices":[{"delta":{"content":"lo"}}]}\n\ndata: [DONE]\n\n')
    c = _client(lambda req: httpx.Response(200, text=sse, headers={"content-type": "text/event-stream"}))
    assert list(c.stream_chat([])) == [("reasoning", "hmm"), ("content", "Hel"), ("content", "lo")]

    def down(req):
        raise httpx.ConnectError("refused")
    with pytest.raises(LLMUnavailable):
        _client(down).chat([])
    assert _client(down).health()["reachable"] is False
    with pytest.raises(LLMResponseError):        # redirects are never followed (could leave the machine)
        _client(lambda req: httpx.Response(302, headers={"location": "http://example.com/"})).chat([])
    with pytest.raises(LLMResponseError):
        _client(lambda req: httpx.Response(200, json={"nope": 1})).chat([])


def test_client_health_uses_native_model_state():
    def h(req):
        if req.url.path == "/api/v0/models":
            return httpx.Response(200, json={"data": [{"id": "m", "type": "llm", "state": "not-loaded"},
                                                      {"id": "emb", "type": "embeddings", "state": "not-loaded"}]})
        return httpx.Response(404)
    hl = _client(h).health()
    assert hl["reachable"] and hl["model_available"] and not hl["model_loaded"]
    assert [m["id"] for m in hl["models"]] == ["m"]


# ------------------------------------------------------------------ date ranges (in code)
@pytest.mark.parametrize("phrase,anchor,end", [
    ("in the next 2 years", "2026-11-11", "2028-11-11"),
    ("agle 3 saal", "2026-11-11", "2029-11-11"),
    ("do saal mein", "2026-11-11", "2028-11-11"),
    ("within a year", "2026-11-11", "2027-11-11"),
    ("next 6 months", "2026-11-11", "2027-05-11"),
    ("in 2027", "2027-01-01", "2028-01-01"),
    ("next year", "2027-01-01", "2028-01-01"),
    ("agle saal", "2027-01-01", "2028-01-01"),
    ("this year", "2026-11-11", "2027-01-01"),
    ("by March", "2026-11-11", "2027-04-01"),
    ("before March 2027", "2026-11-11", "2027-03-01"),
    ("March 2027 tak", "2026-11-11", "2027-04-01"),
    ("by 2028", "2026-11-11", "2029-01-01"),
    ("before 2028", "2026-11-11", "2028-01-01"),
    ("between 2027 and 2029", "2027-01-01", "2030-01-01"),
    ("in March 2027", "2027-03-01", "2027-04-01"),
    ("after 2028", "2029-01-01", "2034-01-01"),
    ("in 2026", "2026-11-11", "2027-01-01"),
])
def test_resolve_time(phrase, anchor, end):
    from kp_rules.common import add_years
    r = resolve_time(phrase, TODAY)
    assert (r.anchor.isoformat(), r.end.isoformat()) == (anchor, end)
    assert add_years(r.anchor, r.range_years) == r.end          # what the rule engine will compute


@pytest.mark.parametrize("phrase", ["", "soon", "in 2020", "last 2 years ago", "in 40 years"])
def test_resolve_time_unrecognised_or_past(phrase):
    assert resolve_time(phrase, TODAY) is None


# ------------------------------------------------------------------ interpretation
def test_interpret_single_with_time_and_no_name():
    llm = FakeLLM(intents=[reply(intent("promotion", "next 2 years"))])
    res = interpret(llm, "will I get a promotion in the next 2 years", today=TODAY)
    assert res.status == "ok" and res.attempts == 1
    (it,) = res.intents
    assert it.topic == "promotion" and it.label == "Promotion"
    assert it.time.anchor == TODAY and it.time.range_years == 2.0
    sent = json.dumps(llm.calls)
    assert "promotion in the next 2 years" in sent and "Example Chart" not in sent and "1957" not in sent
    assert "Exit current employer + join new employer" in sent        # definitions / not-the-event given


def test_interpret_multi_event_question():
    llm = FakeLLM(intents=[reply(intent("legal_victory"), intent("loan_approval"))])
    res = interpret(llm, "will I win the court case and get the loan", today=TODAY)
    assert [i.topic for i in res.intents] == ["legal_victory", "loan_approval"]
    assert all(i.time.range_years == 5.0 for i in res.intents)


def test_interpret_unsupported_and_third_party():
    llm = FakeLLM(intents=[reply(intent(UNSUPPORTED)), reply(intent("government_job", about_other_person=True))])
    res = interpret(llm, "will I win the lottery", today=TODAY)
    assert res.intents[0].topic == UNSUPPORTED and res.intents[0].message == CUSTOM_HINT
    assert "custom event" in CUSTOM_HINT.lower()
    res = interpret(llm, "will my son get a government job", today=TODAY)
    assert res.intents[0].topic == UNSUPPORTED and res.intents[0].message == THIRD_PARTY_HINT


def test_interpret_retry_then_success_and_then_fallback():
    bad_topic = reply(intent("lottery_win"))
    llm = FakeLLM(intents=["not json", reply(intent("marriage"))])
    res = interpret(llm, "shaadi kab hogi", today=TODAY)
    assert res.status == "ok" and res.attempts == 2 and "not valid JSON" in res.problems[0]
    assert llm.calls[1][-1]["role"] == "user" and "invalid" in llm.calls[1][-1]["content"]

    llm = FakeLLM(intents=[bad_topic, json.dumps({"intents": [], "understood_as": "", "language": "english"})])
    res = interpret(llm, "?", today=TODAY)
    assert res.status == "needs_topic" and res.intents == [] and len(res.problems) == 2
    assert "pick the topic" in res.message


@pytest.mark.parametrize("payload", [
    {"intents": [intent("marriage")], "understood_as": "x"},                                      # missing key
    {"intents": [intent("marriage")], "understood_as": "x", "language": "english", "extra": 1},  # extra key
    {"intents": [intent("marriage", cusp_override=13)], "understood_as": "x", "language": "english"},
    {"intents": [intent("marriage", cusp_override=True)], "understood_as": "x", "language": "english"},
    {"intents": [intent("marriage", gender_hint="other")], "understood_as": "x", "language": "english"},
    {"intents": [intent("longevity_threat")], "understood_as": "x", "language": "english"},     # sensitive, off
    {"intents": [intent("marriage")] * 5, "understood_as": "x", "language": "english"},
])
def test_interpret_validation_is_strict(payload):
    from kp_llm.interpret import InterpretError, parse_and_validate
    with pytest.raises(InterpretError):
        parse_and_validate(json.dumps(payload))


def test_interpret_followups_and_options():
    llm = FakeLLM(intents=[reply(intent(EXPLAIN)), reply(intent("marriage")), reply(intent("marriage", "in 2030")),
                           reply(intent("education", cusp_option=7)), reply(intent("education", cusp_option=9))])
    # follow-up with nothing on screen -> unsupported, with a clear message
    it = interpret(llm, "why?", today=TODAY).intents[0]
    assert it.topic == UNSUPPORTED and "no analysis on screen" in it.message
    # same event as on screen, no time words -> follow-up on that analysis
    it = interpret(llm, "shaadi?", today=TODAY, previous_topics=["marriage"]).intents[0]
    assert it.topic == EXPLAIN
    # same event with a new time range -> a new analysis
    it = interpret(llm, "marriage in 2030?", today=TODAY, previous_topics=["marriage"]).intents[0]
    assert it.topic == "marriage" and it.time.anchor == date(2030, 1, 1)
    # cusp option not listed for the row is dropped; a listed one is kept
    assert interpret(llm, "x", today=TODAY).intents[0].cusp_option is None
    assert interpret(llm, "x", today=TODAY).intents[0].cusp_option == 9


def test_interpret_time_backstop_from_question():
    llm = FakeLLM(intents=[reply(intent("job_change", "kuch time"))])
    it = interpret(llm, "naukri change hogi kya agle saal?", today=TODAY).intents[0]
    assert it.time.anchor == date(2027, 1, 1)


# ------------------------------------------------------------------ composition guard
A_OK = "KP judges this from the house cusp; its sub lord and that planet's star lord decide the matter here."


def test_guard_accepts_faithful_text(marriage, travel, house):
    for a in (marriage, travel, house):
        msgs = [{}, {"content": "FACTS:\n" + json.dumps(facts_for(a))}]
        g = guard(good_answer(msgs), a)
        assert g.ok, g.problems
        assert set(g.paragraphs) == {"meaning", "basis"} and g.paragraphs["meaning"].endswith("?")


def test_template_paragraphs_pass_their_own_guard(chart):
    """The no-model wording must satisfy every guard rule for every event (and the reading)."""
    for e in rules.EVENTS:
        a = clean(rules.analyze_event(chart, e.id, gender="male", anchor=TODAY))
        g = guard(template_text(a), a)
        assert g.ok, (e.id, g.problems)
    nope = clean(rules.analyze_event(chart, custom={"label": "Synthetic NO", "cusp": 7, "favorable": [3, 4],
                                                     "unfavorable": [1, 2, 5, 6, 11, 12]}, anchor=TODAY))
    assert nope["verdict"]["code"] == "NO" and guard(template_text(nope), nope).ok
    r = clean(rules.general_reading(chart, TODAY))
    assert guard(template_text(r), r).ok


def test_guard_requires_both_labelled_paragraphs(marriage):
    g = guard("Marriage looks unlikely at present. " + GUIDANCE, marriage)
    assert not g.ok and "labelled paragraphs" in g.problems[0]


def test_guard_catches_invented_dates(house):
    p = house["timing"]["primary"]
    base = "Buying property looks likely, with some conditions. "
    assert guard(two(A_OK, base + f"The best time is {house['plain']['primary']['in_words']}."), house).ok
    assert guard(two(A_OK, base + f"Window {p['window_start'][:10]}."), house).ok
    for bad in ("It may happen on 2031-02-03.", "Expect it around 14 March 2031.", "Try March 2, 2031.",
                "Most likely in June 2035.", "Maybe in 2040.", "Around 3 Feb.", "Dates 03/04/2030.",
                "On 2031‑02‑03."):
        g = guard(two(A_OK, base + bad), house)
        assert not g.ok and any("not in the analysis" in x or "ambiguous" in x for x in g.problems), bad


def test_guard_months_inside_a_window_are_allowed(house):
    base = "Buying property looks likely, with some conditions. "         # primary 2029-12-12 .. 2030-05-09
    assert guard(two(A_OK, base + "February 2030 is inside the best period."), house).ok
    assert not guard(two(A_OK, base + "August 2030 is good."), house).ok


@pytest.mark.parametrize("code,ok,bad", [
    ("YES", "Travel abroad is clearly indicated; it looks very likely.",
     ["Travel abroad is clearly indicated, though it is uncertain.", "Travel abroad is clearly indicated but unlikely.",
      "Travel abroad is clearly indicated; it will not happen soon."]),
    ("CONDITIONAL_LEAN_YES", "Buying property looks likely, with some conditions; it is more likely than not.",
     ["Buying property looks likely, with some conditions; it is very likely.",
      "Buying property looks likely, with some conditions, but it is evenly balanced.",
      "Buying property looks likely, with some conditions, though doubtful."]),
    ("CONDITIONAL_BALANCED", "A promotion could go either way; the chart gives no clear answer yet.",
     ["A promotion could go either way, but likely.", "A promotion could go either way; "
      "a good chance exists.", "A promotion could go either way, though unlikely."]),
    ("CONDITIONAL_LEAN_NO", "Marriage looks unlikely at present; it is not likely in the present circumstances.",
     ["Marriage looks unlikely at present, but it is still possible.", "Marriage looks unlikely at present; "
      "there is a good chance later.", "Marriage looks unlikely at present and is ruled out.",
      "Marriage looks unlikely at present, an open question."]),
    ("CONDITIONAL_NEGATIVE", "This looks very unlikely, with only a faint possibility.",
     ["This looks very unlikely, but there is a chance it could still happen.", "This looks very unlikely; it is "
      "impossible.", "This looks very unlikely, though promising."]),
    ("NO", "This is not indicated; the chart does not support it.",
     ["This is not indicated, but there is some chance.", "This is not indicated, though it is still possible.",
      "This is not indicated but quite likely later.", "This is not indicated; it is unlikely."]),
])
def test_likelihood_families_per_verdict_class(code, ok, bad):
    from kp_llm.compose import likelihood_problems
    assert likelihood_problems(ok, code) == [], likelihood_problems(ok, code)
    for b in bad:
        assert likelihood_problems(b, code), (code, b)
    # the everyday phrase (or its Hinglish form) is required
    assert any("missing" in p for p in likelihood_problems("Nothing to say here really.", code))
    hinglish = {"YES": "Videsh yatra saaf taur par dikhti hai.", "CONDITIONAL_LEAN_YES": "Ghar lene ki sambhavna achhi hai.",
                "CONDITIONAL_BALANCED": "Promotion abhi kuch tay nahi hai.",
                "CONDITIONAL_LEAN_NO": "Shaadi ki abhi sambhavna kam hai.",
                "CONDITIONAL_NEGATIVE": "Iski bahut kam sambhavna hai.", "NO": "Yeh chart mein nahi dikhta."}[code]
    assert likelihood_problems(hinglish, code) == [], likelihood_problems(hinglish, code)


def test_guard_no_jargon_in_meaning_and_no_codes_in_basis(marriage):
    b_ok = "Marriage looks unlikely at present. Expect repeated postponements before things settle."
    assert guard(two(A_OK, b_ok), marriage).ok
    for jb in ("The 7th house sub lord is weak.", "The dasha does not help.", "Venus is weak.",
               "Houses 2 and 11 help.", "The star lord decides.", "Its significators are mixed.", "KP says so."):
        g = guard(two(A_OK, b_ok + " " + jb), marriage)
        assert not g.ok and any("astrology word" in p or "planet name" in p for p in g.problems), jb
    for ja in ("The 9.1B arithmetic gives a net score of -5.", "Team A houses are few.", "The verdict is CONDITIONAL.",
               "Per rule 5A the sub lord adjusts it.", "It is leaning no.", "It is CONDITIONAL (leaning NO)."):
        g = guard(two(A_OK + " " + ja, b_ok), marriage)
        assert not g.ok and any("rule-book" in p or "verdict code" in p for p in g.problems), ja


def test_guard_planets_houses_forbidden_and_certainty(marriage):
    b = "Marriage looks unlikely at present."
    allowed_planet = marriage["chain"]["levels"][0]["planet"]
    assert guard(two(A_OK + f" {allowed_planet} is the cusp's sub lord.", b), marriage).ok
    missing = next(p for p in ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]
                   if p not in json.dumps(facts_for(marriage)))
    assert not guard(two(A_OK + f" {missing} also matters.", b), marriage).ok
    assert guard(two(A_OK + " The 7th house is the main one.", b), marriage).ok
    for bad in ("Wear a blue sapphire gemstone.", "A simple remedy helps.", "This yoga is strong.",
                "It will definitely happen.", "Marriage is guaranteed.", "Pakka hoga.", "Shaadi zaroor hogi."):
        assert not guard(two(A_OK, b + " " + bad), marriage).ok, bad
    assert guard(two(A_OK, b + " Professional advice zaroor lein."), marriage).ok
    assert guard(two(A_OK, b + " It is not guaranteed."), marriage).ok


def test_guard_strips_disclaimer_and_markdown(marriage):
    g = guard("**Astrological basis:** " + A_OK + "\n\n**What this means for you:** **Marriage** looks unlikely at "
              "present, sadly. " + PAD + " " + CLOSE_Q + " " + GUIDANCE, marriage)
    assert g.ok, g.problems
    assert g.paragraphs["meaning"].endswith(CLOSE_Q) and GUIDANCE not in g.text and "**" not in g.text
    assert g.text.startswith("What this means for you:")                  # client-facing paragraph first


def test_extract_dates_forms():
    d = extract_dates("From 1 January 2027 to Feb 24, 2027; refined 1–9 Jan and in March 2028, by 2029.")
    assert d["full"] == {"2027-01-01", "2027-02-24"} and d["month"] == {"2028-03"}
    assert d["day"] == {"01-01", "01-09"} and d["year"] == {"2029"}
    d = extract_dates("between mid-December 2029 and early May 2030")
    assert d["month"] == {"2029-12", "2030-05"}


# ------------------------------------------------------------------ composition: retry then fallback
def test_compose_retry_then_pass(house):
    bad = two(A_OK, "Buying property looks likely, with some conditions, on 2040-01-01.")
    llm = FakeLLM(answers=[bad, good_answer])
    c = compose(llm, house, "should I buy a house")
    assert c.source == "model" and c.attempts == 2 and c.guard["passed"]
    assert "2040-01-01" in c.guard["earlier_problems"][0] and c.rejected and c.paragraphs["meaning"].endswith("?")
    assert "2040-01-01" in llm.calls[1][-1]["content"]          # the model is told what it broke
    assert c.paragraphs["meaning"].startswith(house["plain"]["paragraph_b"].split(". ")[0])


def test_compose_fails_twice_falls_back_to_template(marriage):
    flipped = two(A_OK, "Marriage: very soon, definitely in 2027, it looks very likely.")
    c = compose(FakeLLM(answers=[flipped, flipped]), marriage, "when will I marry")
    assert c.source == "template" and not c.guard["passed"] and c.attempts == 2
    assert c.text == template_text(marriage) and "unavailable" in c.note
    assert "looks unlikely at present" in c.paragraphs["meaning"] and c.paragraphs["basis"].startswith("KP judges")


def test_compose_model_error_falls_back(marriage):
    c = compose(FakeLLM(answers=[LLMUnavailable("down")]), marriage, "q")
    assert c.source == "template" and "model error" in c.guard["problems"][0] and c.paragraphs["meaning"]


def test_compose_hinglish_prompt_and_reading(chart):
    r = clean(rules.general_reading(chart, TODAY))
    hing = two("KP reads each life area from the sub lord of its house cusp and that planet's star lord.",
               ("Aapki life mein kuch areas achhe hain aur kuch mixed hain; abhi thoda dhairya rakhna hoga, aur har "
                "sawaal ko alag se dekhna behtar hai kyunki yeh sab ek saath tay nahi hota hai. ") * 4
               + "Kya aap career ke baare mein aage jaanna chahenge?")
    llm = FakeLLM(answers=[good_answer, hing])
    c = compose(llm, r, "life kaisi rahegi", language="hinglish")
    assert c.source == "model" and c.attempts == 2 and "Hinglish" in llm.calls[0][0]["content"]
    assert any("Hinglish" in p for p in c.guard["earlier_problems"])            # English B refused in Hinglish mode
    assert "Example Chart" not in json.dumps(llm.calls)
    assert template_text(r).startswith("What this means for you: Looking at life as a whole")


def test_facts_carry_no_rulebook_codes(marriage, house):
    for a in (marriage, house):
        blob = json.dumps(facts_for(a))
        for code in ("9.1B", "net_score", "Team A", "8B rule", "gap-fill", "CONDITIONAL"):
            assert code not in blob, code


# ------------------------------------------------------------------ orchestration
def test_ask_collect_multi_event_and_unsupported(chart):
    def analyze(it):
        a = clean(rules.analyze_event(chart, it.topic, anchor=it.time.anchor, range_years=it.time.range_years))
        return a, rules.render_text(a)
    llm = FakeLLM(intents=[reply(intent("legal_victory"), intent("loan_approval"), intent(UNSUPPORTED))],
                  answers=[good_answer, good_answer])
    out = ask_collect(llm, "court case, loan and lottery?", today=TODAY, analyze=analyze)
    kinds = [i["kind"] for i in out["items"]]
    assert kinds == ["event", "event", "unsupported"]
    assert all(i["answer"]["source"] == "model" for i in out["items"][:2]) and "answer" not in out["items"][2]
    v = [i["analysis"]["plain"]["phrase"].lower() for i in out["items"][:2]]
    assert all(ph in i["answer"]["text"].lower() for ph, i in zip(v, out["items"]))
    assert "covers ONLY: Legal Victory" in llm.calls[1][1]["content"]


# ------------------------------------------------------------------ API
@pytest.fixture()
def make_app(tmp_path: Path):
    apps = []

    def make(fake=None, **kw):
        app = create_app(clients_db=tmp_path / "clients.sqlite", settings_path=tmp_path / "settings.json",
                         llm_factory=(lambda s: fake) if fake is not None else None, **kw)
        apps.append(app)
        c = TestClient(app)
        cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
        return c, cid
    yield make
    for a in apps:
        a.state.clients.close()


def test_api_llm_down_returns_unavailable(make_app):
    c, cid = make_app()
    s = c.get("/api/settings").json()["settings"]
    assert c.put("/api/settings", json={**s, "llm_base_url": "http://127.0.0.1:9/v1"}).status_code == 200
    st = c.get("/api/llm/status").json()
    assert st["state"] == "not_running" and st["reachable"] is False and "lms server start" in st["hint"]
    r = c.post(f"/api/clients/{cid}/ask", json={"question": "when will I get married"})
    assert r.status_code == 200 and r.json()["status"] == "unavailable"
    assert "Predictions" in r.json()["message"]
    # the rest of the app works exactly as before
    assert c.post(f"/api/clients/{cid}/predict", json={"event_id": "marriage"}).status_code == 200


def test_api_llm_disabled_and_settings_validation(make_app):
    c, cid = make_app(FakeLLM())
    s = c.get("/api/settings").json()["settings"]
    assert s["llm_base_url"] == "http://127.0.0.1:1234/v1" and s["llm_language"] == "english"
    assert c.put("/api/settings", json={**s, "llm_base_url": "http://192.168.1.10:1234/v1"}).status_code == 422
    assert c.put("/api/settings", json={**s, "llm_language": "french"}).status_code == 422
    assert c.put("/api/settings", json={**s, "llm_enabled": False}).status_code == 200
    # an older client that omits the llm fields keeps the stored values
    old = {k: v for k, v in s.items() if not k.startswith("llm_")}
    assert c.put("/api/settings", json=old).json()["settings"]["llm_enabled"] is False
    assert c.get("/api/llm/status").json()["state"] == "disabled"
    assert c.post(f"/api/clients/{cid}/ask", json={"question": "x"}).json()["status"] == "unavailable"


def test_api_ask_json_and_stream(make_app):
    fake = FakeLLM(intents=[reply(intent("foreign_travel", "in 2027")), reply(intent(EXPLAIN))],
                   answers=[good_answer, good_answer, good_answer])
    c, cid = make_app(fake)
    assert c.get("/api/llm/status").json()["state"] == "ready"
    r = c.post(f"/api/clients/{cid}/ask", json={"question": "is a foreign trip likely in 2027"})
    assert r.status_code == 200, r.text
    d = r.json()
    (item,) = d["items"]
    assert d["status"] == "ok" and item["kind"] == "event"
    assert item["intent"]["time"]["anchor_date"] == "2027-01-01" and item["intent"]["time"]["range_end"] == "2028-01-01"
    assert item["analysis"]["timing"]["range_end"] == "2028-01-01" and item["text"].startswith("=" * 64)
    assert item["answer"]["guard"]["passed"] and "clearly indicated" in item["answer"]["paragraphs"]["meaning"]
    assert EXAMPLE["name"] not in json.dumps(fake.calls)                  # the name never reaches the model

    prev = [{"topic": "foreign_travel", "anchor_date": "2027-01-01", "range_years": 1}]
    r = c.post(f"/api/clients/{cid}/ask", json={"question": "why?", "previous": prev, "stream": True})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = [json.loads(b.split("data: ", 1)[1]) for b in r.text.strip().split("\n\n")]
    types = [e["type"] for e in events]
    assert types[0] == "stage" and "understood" in types and "delta" in types and types[-1] == "done"
    und = next(e for e in events if e["type"] == "understood")
    assert und["items"][0]["followup"] is True and und["items"][0]["analysis"]["timing"]["anchor"] == "2027-01-01"
    ans = next(e for e in events if e["type"] == "answer")
    assert ans["source"] == "model" and "first_token_seconds" in ans


def test_api_ask_override_and_errors(make_app):
    fake = FakeLLM(answers=[good_answer])
    c, cid = make_app(fake)
    r = c.post(f"/api/clients/{cid}/ask", json={"question": "shaadi kab hogi", "override": [
        {"topic": "marriage", "cusp_override": 5, "anchor_date": "2026-11-11", "range_years": 3}]})
    d = r.json()
    assert d["status"] == "ok" and d["items"][0]["analysis"]["event"]["cusp"] == 5
    assert len(fake.calls) == 1                                         # wording only: no interpretation call
    # childbirth without gender: a clear per-item error, not a crash
    fake.answers = []
    d = c.post(f"/api/clients/{cid}/ask", json={"question": "baby?", "override": [{"topic": "childbirth"}]}).json()
    assert d["items"][0]["kind"] == "error" and "gender" in d["items"][0]["message"]
    for bad in ({"question": ""}, {"question": "x" * 1001}, {"question": "x", "override": [{"topic": "nope"}]},
                {"question": "x", "override": [{"topic": "marriage", "range_years": 0}]}):
        assert c.post(f"/api/clients/{cid}/ask", json=bad).status_code == 422, bad
    assert c.post("/api/clients/9999/ask", json={"question": "x"}).status_code == 404


def test_api_needs_topic(make_app):
    c, cid = make_app(FakeLLM(intents=["{}", "[]"]))
    d = c.post(f"/api/clients/{cid}/ask", json={"question": "hmm"}).json()
    assert d["status"] == "needs_topic" and "pick the topic" in d["message"]


def test_model_list_recommended_marks_and_fallback():
    from kp_llm.client import annotate, model_size_b, pick_fallback
    ms = [{"id": "text-embedding-nomic-embed-text-v1.5", "type": "embeddings", "state": "not-loaded"},
          {"id": "acme/small-4b", "type": "llm", "state": "loaded"},
          {"id": "acme/unsized-flash", "type": "llm", "state": "loaded"},
          {"id": "acme/big-27b-a3b", "type": "vlm", "state": "not-loaded"},
          {"id": "openai/gpt-oss-20b", "type": "llm", "state": "not-loaded"}]
    a = {m["id"]: m for m in annotate(ms)}
    assert "text-embedding-nomic-embed-text-v1.5" not in a and len(a) == 4          # embeddings are never offered
    assert a["openai/gpt-oss-20b"]["tested"] and a["openai/gpt-oss-20b"]["recommended"]
    assert a["acme/big-27b-a3b"]["recommended"] and not a["acme/small-4b"]["recommended"]
    assert not a["acme/unsized-flash"]["recommended"] and a["acme/unsized-flash"]["size_b"] is None
    assert model_size_b("qwen/qwen3.6-35b-a3b") == 35 and model_size_b("zai-org/glm-4.7-flash") is None
    assert pick_fallback(ms) == "openai/gpt-oss-20b"                       # tested first
    assert pick_fallback(ms[:4]) == "acme/big-27b-a3b"                      # then recommended
    assert pick_fallback(ms[:3]) == "acme/small-4b"                         # then a loaded one, largest first
    assert pick_fallback(ms[:1]) is None
