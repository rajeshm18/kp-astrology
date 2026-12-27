"""Batch 2: Today for you, Muhurat finder, Yearly forecast booklet (temporary databases only)."""
import itertools
import re
import socket
import threading
import time
from datetime import date, datetime, time as dtime, timedelta
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi.testclient import TestClient

import kp_rules.reading as reading_mod
from app import pdfreport
from app.server import create_app
from kp import Settings, compute_chart
from kp.extras import _rise_set
from kp.ephemeris import ephe_flag
import importlib
C = importlib.import_module("kp_llm.compose")          # the module (kp_llm.compose is also a function name)
from kp_llm.yearly import check as polish_check, polish_month
from kp_rules import daily as D, muhurat as M, yearly as Y
from kp_rules.common import houses_for
from kp_rules.plain import RELATIVE_TIME
from kp_rules.rp import confirm as rp_confirm, ruling_at
from kp_rules.verdict import classify
from tests.test_llm import EXAMPLE

TZ = ZoneInfo("Asia/Kolkata")
S = Settings(ayanamsa="kp_new", node="mean", ayanamsa_nutation=False)
CHART = compute_chart("Example", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5, S)
CHENNAI = (13.08784, 80.27847)
BANNED = re.compile(r"\b(lucky|luck number|colou?rs?|numbers?|danger\w*|death|die|accident\w*|disaster\w*|fear\w*|"
                    r"doom\w*|curse\w*|bad omen|inauspicious)\b", re.I)


def clean_text_problems(t: str) -> list:
    out = []
    for rx in (C.JARGON_B, C.FORBIDDEN, RELATIVE_TIME, BANNED):
        out += [m.group(0) for m in rx.finditer(t)]
    out += [m.group(0) for m in C.CERTAINTY.finditer(t)]
    out += sorted(C.mentioned_planets(t))
    return out


# ------------------------------------------------------------------ Today
def test_today_deterministic_for_example_chart():
    when = datetime(2026, 11, 13, 10, 0, tzinfo=TZ)
    a = D.today_reading(CHART, when, *CHENNAI, S, "Chennai")
    b = D.today_reading(CHART, when, *CHENNAI, S, "Chennai")
    assert a == b
    assert [p["lord"] for p in a["periods"]] == ["Mars", "Mercury", "Moon", "Mars"]
    assert (a["moon"]["star_lord"], a["moon"]["sub_lord"], a["moon"]["sign"]) == ("Ketu", "Saturn", "Sagittarius")
    assert a["day_lord"] == "Venus" and a["weekday"] == "Friday"
    # every source's houses are this chart's own significators (node agency applied)
    for s in a["sources"]:
        assert s["houses"] == houses_for(CHART, s["planet"])[0]
    moon = set(a["sources"][0]["houses"]) | set(a["sources"][1]["houses"])
    period = set(a["sources"][2]["houses"]) | set(a["sources"][3]["houses"])
    assert set(a["agree"]) == moon & period == {1, 7, 9, 10, 12}
    assert set(a["care"]) == {12} and set(a["focus"]) == {1, 7, 9, 10}
    assert a["note"].startswith("Today the focus falls on ")
    assert 2 <= len(a["note_sentences"]) <= 3 and len(a["chips"]) == 3 and len(a["questions"]) == 3
    assert [c["kind"] for c in a["chips"]] == ["good", "good", "care"]
    wk = D.week(CHART, when, S)
    assert [w["date"] for w in wk] == [(date(2026, 11, 13) + timedelta(days=i)).isoformat() for i in range(7)]
    assert wk[0]["active"] == a["active"]


def test_today_rp_match_flag():
    for hour in (6, 10, 15, 21):
        when = datetime(2026, 11, 13, hour, 30, tzinfo=TZ)
        r = D.today_reading(CHART, when, *CHENNAI, S)
        rp = ruling_at(when.replace(tzinfo=None), *CHENNAI, TZ, S)
        dba = [p["lord"] for p in r["periods"][:3]]
        conf = rp_confirm(rp, [], {"lords": dba})
        timing = [p for p in conf["rp_set"] if p not in conf["retrograde_rp"]]
        assert r["rp_confirms"] == bool(set(timing) & set(dba))
        assert (D.RP_LINE in r["note"]) == r["rp_confirms"]
        assert {m["lord"] for m in r["ruling_planets"]["matches"]} <= set(timing)


def test_today_templates_have_no_banned_words():
    texts = [D.QUIET_1, D.QUIET_2, D.RP_LINE, D.MODEST_LINE, *D.GOOD_FOR.values(), *D.CARE_PHRASE.values(), *D.CHIP.values()]
    houses = [h for h in range(1, 13) if h not in D.CARE]
    for a, b in itertools.permutations(houses, 2):
        for care in ([], [8], [12]):
            for rpc in (True, False):
                texts += D.note_of({"focus": [a, b], "care": care}, rpc)
    for care in ([8], [12]):
        texts += D.note_of({"focus": [], "care": care}, False)
    texts += D.note_of({"focus": [], "care": []}, True)
    for t in texts:
        assert not clean_text_problems(t), (t, clean_text_problems(t))


def test_today_api(tmp_path):
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json")
    c = TestClient(app)
    cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
    r = c.post(f"/api/clients/{cid}/today", json={"date": "2026-11-13", "time": "10:00"}).json()
    assert r["reading"]["moment"].startswith("2026-11-13T10:00:00") and len(r["week"]) == 7
    assert c.post(f"/api/clients/{cid}/today", json={"date": "2026-11-13", "time": "25:00"}).status_code == 422
    noon = c.post(f"/api/clients/{cid}/today", json={"date": "2027-01-05"}).json()
    assert noon["reading"]["moment"].startswith("2027-01-05T12:00:00")           # another day -> 12:00
    app.state.clients.close()


# ------------------------------------------------------------------ Muhurat
def _check_any(dt: datetime, csls, grp, lat, lon):
    c = compute_chart("x", dt.date().isoformat(), dt.time().isoformat(), lat, lon, dt.tzinfo, S)
    csl = c["cusps"][0]["sub_lord"]
    assert csl in csls, (dt, csl, csls)
    f, u, _ = classify(houses_for(c, csl, *grp)[0], *grp)
    assert f and not u, (dt, f, u)


def _check_moment(dt: datetime, csl: str, grp, lat, lon):
    c = compute_chart("x", dt.date().isoformat(), dt.time().isoformat(), lat, lon, dt.tzinfo, S)
    assert c["cusps"][0]["sub_lord"] == csl, dt
    f, u, _ = classify(houses_for(c, csl, *grp)[0], *grp)
    assert f and not u, (dt, f, u)


@pytest.fixture(scope="module")
def property_scan():
    return M.find(CHART, "property", date(2026, 12, 20), date(2027, 1, 10), 25.45, 81.8333333, TZ, S)


def test_muhurat_windows_really_pass_the_gate(property_scan):
    r = property_scan
    assert r["status"] == "ok" and r["windows"]
    row = M.ev.ROWS["property_purchase"]
    grp = (list(row.favorable), list(row.unfavorable))
    keys = [M._strength_key(w) for w in r["windows"]]
    assert keys == sorted(keys)                                    # best first by the full strength key
    for a, b in zip(r["windows"], r["windows"][1:]):
        if M._strength_key(a) == M._strength_key(b):
            assert a["tier"] == b["tier"] and a["start"] <= b["start"]      # equal strength -> date order
        else:
            assert a["tier"] < b["tier"]
    assert [w["date"] for w in r["per_day"]] == sorted({w["date"] for w in r["per_day"]})
    for w in r["windows"]:
        assert w["in_words"].endswith(f"begin between {w['start_hm']} and {w['end_hm']}")
        assert w["equal_count"] >= 1 and isinstance(w["tiebreak"]["event_steady_clean"], bool)
    for w in r["windows"] + r["per_day"]:
        st, en = datetime.fromisoformat(w["start"]), datetime.fromisoformat(w["end"])
        t = st                                             # the gate holds throughout: every 30 s, independently
        while t < en:
            _check_any(t, w["csls"], grp, 25.45, 81.8333333)
            t += timedelta(seconds=30)
        _check_any(en - timedelta(seconds=30), w["csls"], grp, 25.45, 81.8333333)
        names = [x["point"] for x in w["checked_at"]]
        assert "start" in names and "end" in names and "middle" in names
        assert (w["subs"] > 1) == any(n.startswith("boundary") for n in names)     # every joint is checked
        assert w["label"] == M.label_of(w["score"], w["checks"]["weakest"]["dba"]["code"])
        assert w["score"] == min(w["sub_scores"])
        assert w["score"] == sum(p for _, p in w["breakdown"]) and -2 <= w["score"] <= M.MAX_SCORE
        assert not clean_text_problems(w["reason"]) or set(clean_text_problems(w["reason"])) <= {"Moon"}


def test_muhurat_filters(property_scan):
    r = property_scan
    flag = ephe_flag(S)
    days = {}
    for w in r["windows"]:
        st, en = datetime.fromisoformat(w["start"]), datetime.fromisoformat(w["end"])
        assert date(2026, 12, 20) <= st.date() <= en.date() <= date(2027, 1, 10)
        sr, ss = _rise_set(st.date(), TZ, 25.45, 81.8333333, flag)
        from kp.timeutil import jd_from_datetime
        assert sr <= jd_from_datetime(st) and jd_from_datetime(en) <= ss + 1e-9     # daytime only (default)
        days[w["date"]] = days.get(w["date"], 0) + 1
    assert max(days.values()) <= M.PER_DAY
    wk = M.find(CHART, "travel", date(2026, 12, 1), date(2026, 12, 21), 25.45, 81.8333333, TZ, S,
                weekdays=[5, 6], exclude_night=False, limit=6)
    assert wk["windows"] and all(date.fromisoformat(w["date"]).weekday() in (5, 6) for w in wk["windows"])
    with pytest.raises(M.MuhuratError):
        M.find(CHART, "travel", date(2026, 1, 1), date(2026, 4, 1), 25.45, 81.83, TZ, S)       # > 90 days
    with pytest.raises(M.MuhuratError):
        M.find(CHART, "travel", date(2026, 1, 1), date(2026, 1, 2), 25.45, 81.83, TZ, S, weekdays=[])


def test_muhurat_natal_no_caution(monkeypatch):
    real = reading_mod.analyze_event

    def no(*a, **k):
        x = real(*a, **k)
        x["verdict"] = {**x["verdict"], "code": "NO", "label": "NO"}
        return x
    monkeypatch.setattr(reading_mod, "analyze_event", no)
    r = M.find(CHART, "marriage", date(2026, 12, 1), date(2026, 12, 3), 25.45, 81.8333333, TZ, S)
    assert r["status"] == "natal_no" and not r["windows"] and "Search anyway" in r["message"]
    r2 = M.find(CHART, "marriage", date(2026, 12, 1), date(2026, 12, 3), 25.45, 81.8333333, TZ, S, proceed=True)
    assert r2["status"] == "ok" and r2["proceeded"] and r2["natal"]["not_promised"]
    assert "cannot create it" in r2["natal"]["caution"]


def test_muhurat_performance_90_days():
    t = time.monotonic()
    r = M.find(CHART, "marriage", date(2026, 12, 1), date(2027, 2, 28), 25.45, 81.8333333, TZ, S,
               exclude_night=False, proceed=True)
    assert time.monotonic() - t < 15 and r["segments"] > 20000 and r["windows"]


def test_muhurat_api_job_and_journal(tmp_path):
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json")
    c = TestClient(app)
    cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
    assert len(c.get("/api/muhurat/types").json()["types"]) == len(M.TYPES)
    j = c.post(f"/api/clients/{cid}/muhurat", json={"type": "vehicle", "date_from": "2026-12-01",
                                                   "date_to": "2026-12-05"}).json()
    for _ in range(200):
        v = c.get(f"/api/jobs/{j['job']}").json()
        if v["status"] != "running":
            break
        time.sleep(0.05)
    assert v["status"] == "done" and v["result"]["windows"]
    res = v["result"]
    s = c.post(f"/api/clients/{cid}/muhurat/journal",
               json={"search": {k: x for k, x in res.items() if k != "windows"}, "window": res["windows"][0]})
    assert s.status_code == 201
    lst = c.get(f"/api/clients/{cid}/journal").json()
    (e,) = lst["entries"]
    assert e["kind"] == "muhurat" and e["source"] == "muhurat" and lst["summary"]["answered"] == 0
    assert c.post(f"/api/clients/{cid}/journal/{e['id']}/again", json={}).status_code == 422
    assert c.post(f"/api/clients/{cid}/muhurat", json={"type": "x", "date_from": "2026-12-01",
                                                       "date_to": "2026-12-05"}).status_code == 422
    assert c.post(f"/api/clients/{cid}/muhurat", json={"type": "vehicle", "date_from": "2026-12-01",
                                                       "date_to": "2027-04-05"}).status_code == 422
    app.state.clients.close()


# ------------------------------------------------------------------ Yearly
@pytest.fixture(scope="module")
def year():
    return Y.yearly(CHART, date(2026, 12, 1), Y.CORE_IDS)


def test_yearly_month_segmentation_sums_to_range(year):
    seg = Y.segment(CHART, date(2026, 12, 1))
    total = seg["end_jd"] - seg["start_jd"]
    assert abs(sum(m["days"] for m in seg["months"]) - total) < 1e-6
    assert abs(sum(p["days"] for m in seg["months"] for p in m["antaras"]) - total) < 1e-5
    assert abs(sum(p["days"] for m in seg["months"] for p in m["sookshmas"]) - total) < 1e-5
    assert abs(sum(p["days"] for p in seg["antaras"]) - total) < 1e-5
    assert [m["name"] for m in year["months"]][:2] == ["December 2026", "January 2027"] and len(year["months"]) == 12


def test_yearly_windows_in_the_right_months(year):
    seg = Y.segment(CHART, date(2026, 12, 1))
    for e in year["events"]:
        for w in e["windows"]:
            want = {m["index"] for m in seg["months"] if Y.in_month(w, m)}
            for m in seg["months"]:                                   # B2-Y10: >= 3 days, or wholly inside
                ov = min(w["end_jd"], m["end_jd"]) - max(w["start_jd"], m["start_jd"])
                if m["index"] in want:
                    assert ov >= 3 - 1e-9 or (w["start_jd"] >= m["start_jd"] and w["end_jd"] <= m["end_jd"])
                else:
                    assert ov < 3
            got = {m["index"] for m in year["months"] for x in m["windows"]
                   if x["event_id"] == e["event_id"] and x["start_jd"] == w["start_jd"]}
            assert want == got
        if e["code"] not in ("YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_BALANCED"):
            assert not e["windows"]
    for m in year["months"]:
        assert not clean_text_problems(m["paragraph"]), clean_text_problems(m["paragraph"])
        assert m["name"] in m["paragraph"] and not polish_check(m["paragraph"], m)     # template passes its own guard


def test_yearly_templates_for_all_verdict_classes(year):
    base = reading_mod.analyze_event(CHART, "foreign_travel", anchor=date(2026, 12, 1), range_years=1.0)
    seen = set()
    for eid in ("foreign_travel", "disease"):
        for code in ("YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_BALANCED", "CONDITIONAL_LEAN_NO",
                     "CONDITIONAL_NEGATIVE", "NO"):
            a = {**base, "verdict": {**base["verdict"], "code": code}}
            if code not in ("YES", "CONDITIONAL_LEAN_YES"):
                a = {**a, "timing": {**base["timing"], "status": "not_applicable", "periods": []}}
            x = Y.event_summary(eid, a)
            seen.add((eid, x["class"]))
            assert x["text"] and not clean_text_problems(x["text"]) and "{" not in x["text"]
        a = {**base, "timing": {**base["timing"], "periods": []}}
        x = Y.event_summary(eid, a)
        assert x["class"] == "no_window" and not clean_text_problems(x["text"])
        seen.add((eid, x["class"]))
    assert len(seen) == 10             # with_window, no_window (balanced included, W4), leaning NO, negative, NO - both kinds
    m = {"name": "March 2027", "first": "2027-03-01"}
    for fx, care, wins in (([], [], []), ([2], [8], []), ([2, 10], [12], year["months"][1]["windows"])):
        p = Y.month_paragraph(m, {"focus": fx, "care": care}, wins)
        assert p.startswith("In March 2027") and not clean_text_problems(p)


class _LLM:
    def __init__(self, answers):
        self.answers = list(answers)

    def chat(self, messages, **kw):
        from kp_llm.client import ChatResult
        return ChatResult(content=self.answers.pop(0))


def test_yearly_polish_guard(year):
    m = dict(year["months"][3])
    good = ("March 2027 brings " + m["paragraph"].split(" bring ", 1)[1]) if " bring " in m["paragraph"] else m["paragraph"]
    r = polish_month(_LLM([good]), m)
    assert r["source"] == "model" and r["text"] == good
    bad = "In March 2027 you will definitely buy a house soon, as Jupiter blesses your 4th house on 3 March 2031."
    r = polish_month(_LLM([bad, bad]), m)
    assert r["source"] == "template" and r["text"] == m["paragraph"] and len(r["problems"]) >= 4


def test_yearly_api_job_with_fake_pdf(tmp_path):
    seen = []
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json",
                     pdf_renderer=lambda u: seen.append(u) or b"%PDF-1.7 " + b"x" * 2000)
    c = TestClient(app)
    cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
    v = c.post(f"/api/clients/{cid}/yearly", json={"start_month": "2026-12", "wait": True}).json()
    assert v["status"] == "done" and v["result"]["status"] == "pdf"
    assert seen[0].startswith("http://testserver/yearly.html?job=")
    job = c.get("/api/report/jobs/" + seen[0].split("job=")[1]).json()
    assert job["kind"] == "yearly" and job["yearly"]["start"] == "2026-12-01"
    assert [e["event_id"] for e in job["yearly"]["events"]] == Y.DEFAULT_EVENTS
    p = c.get(f"/api/jobs/{v['id']}/pdf")
    assert p.status_code == 200 and p.content.startswith(b"%PDF")
    assert c.post(f"/api/clients/{cid}/yearly", json={"start_month": "2026-13"}).status_code == 422
    assert c.post(f"/api/clients/{cid}/yearly", json={"events": ["longevity_threat"]}).status_code == 422
    pr = c.post(f"/api/clients/{cid}/yearly", json={"mode": "print", "wait": True}).json()
    assert pr["result"]["status"] == "print" and c.get(pr["result"]["url"]).status_code == 200
    app.state.clients.close()


def test_yearly_real_pdf_with_edge(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    if not pdfreport.find_edge():
        pytest.skip("Microsoft Edge not found")
    import uvicorn
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                httpx.get(base + "/api/about", timeout=1)
                break
            except httpx.HTTPError:
                time.sleep(0.1)
        c = httpx.Client(base_url=base, timeout=180)
        cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
        v = c.post(f"/api/clients/{cid}/yearly", json={"start_month": "2026-12", "wait": True}).json()
        if v["result"]["status"] != "pdf":
            pytest.skip(f"Edge could not print here: {v['result']}")
        pdf = c.get(f"/api/jobs/{v['id']}/pdf").content
        (tmp_path / "y.pdf").write_bytes(pdf)
        doc = pymupdf.open(tmp_path / "y.pdf")
        text = "\n".join(p.get_text() for p in doc)
        assert len(doc) >= 5 and "Yearly forecast" in text and "December 2026" in text and "November 2027" in text
        assert "Questions worth asking this year" in text and "Preparing the booklet" not in text
    finally:
        srv.should_exit = True
        th.join(timeout=10)
        app.state.clients.close()


# ------------------------------------------------------------------ batch 2 fixes: life stage, booklet wording
from kp_rules import followups as FU
from kp_rules.events import EVENTS


@pytest.mark.parametrize("age", [10, 25, 45, 69])
def test_follow_ups_fit_the_life_stage(age):
    band = FU.band_of(age)
    for topic in [e.id for e in EVENTS] + [FU.GENERAL, "custom"]:
        for code in (None, "YES", "CONDITIONAL_BALANCED", "NO"):
            for kind in ("event", "reading", "postdiction"):
                out = FU.ask_next(topic, code, kind=kind, age=age, allow_sensitive=True, gender_known=True)
                ts = [x["request"]["topic"] for x in out]
                assert len(out) == 6 and len(set(x["id"] for x in out)) == 6, (age, topic, ts)
                assert topic not in ts and not set(ts) & band[2], (age, topic, ts)
                # about a relative: the client's age is never applied
                rel = FU.ask_next(topic, code, kind=kind, relation="child", age=age)
                assert rel == FU.ask_next(topic, code, kind=kind, relation="child")
    if age == 69:
        ts = [x["request"]["topic"] for x in FU.ask_next("wealth", "YES", age=69)]
        assert "marriage" not in ts and "education" not in ts and "promotion" not in ts
    if age == 10:
        ts = [x["request"]["topic"] for x in FU.ask_next("health_good", "YES", age=10)]
        assert not {"marriage", "job_change", "wealth", "career"} & set(ts) and "education" in ts


def test_age_never_changes_a_verdict():
    for ev_id in ("marriage", "education", "job_change", "health_good"):
        a = reading_mod.analyze_event(CHART, ev_id, anchor=date(2026, 12, 1))
        b = reading_mod.analyze_event(CHART, ev_id, anchor=date(2026, 12, 1), age=69.6)
        for k in ("verdict", "timing", "chain", "confidence"):
            assert a[k] == b[k]
        assert b["age_for_followups"] == 69.6 and a["age_for_followups"] is None
        nb = b["plain"]["paragraph_b"]
        assert "wedding" not in nb.lower() and "studies go" not in nb
    rot = reading_mod.analyze_event(CHART, "education", anchor=date(2026, 12, 1), age=69.6,
                                    rotation={"relation": "child", "house": 5, "label": "Child", "text": "x"})
    assert rot["age_for_followups"] is None


def test_today_and_booklet_questions_are_age_aware():
    when = datetime(2026, 11, 13, 10, 0, tzinfo=TZ)
    old = D.today_reading(CHART, when, *CHENNAI, S, age=69.6)
    ts = [q["request"]["topic"] for q in old["questions"]]
    assert len(ts) == 3 and "marriage" not in ts and "education" not in ts
    y = Y.yearly(CHART, date(2026, 12, 1), Y.CORE_IDS, age=69.6)
    ts = [q["request"]["topic"] for q in y["questions"]]
    assert len(ts) == 6 and not set(ts) & FU.band_of(69.6)[2]


def test_booklet_paragraphs_are_varied_and_tied_to_the_month(year):
    paras = [m["paragraph"] for m in year["months"]]
    assert len({p.split(",")[0].split()[0] for p in paras}) >= 4          # varied openings
    for m in year["months"]:
        p = m["paragraph"]
        assert p.count("falls within") + p.count("lies within") + p.count("sits inside") <= 1
        assert "listed with this month" not in p and "listed below" not in p
        health = any(w["health"] for w in m["windows"])
        assert ("doctor" in p) == health, p                            # health advice only with a health window
        assert not clean_text_problems(p)
