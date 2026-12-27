"""Batch 1: question journal, family links, life timeline, start-up migration (temporary databases only)."""
import json
import shutil
import sqlite3
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import family as fam
from app import journal as jr
from app.clients import ClientStore
from app.server import clean, create_app
from app.timeline import timeline_data
from kp import compute_chart
from kp_rules.rotation import RELATIONS
from tests.test_llm import EXAMPLE, FakeLLM, good_answer, intent, reply

ANCHOR = "2027-01-01"


def mk(tmp_path, **kw):
    app = create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json", **kw)
    return app, TestClient(app)


def person(name, gender=None, **kw):
    return {**EXAMPLE, "name": name, "gender": gender, **kw}


@pytest.fixture()
def api(tmp_path):
    app, c = mk(tmp_path)
    yield c
    app.state.clients.close()


# ------------------------------------------------------------------ journal
def test_predict_autosaves_and_journal_crud(api):
    cid = api.post("/api/clients", json=EXAMPLE).json()["id"]
    r = api.post(f"/api/clients/{cid}/predict", json={"event_id": "foreign_travel", "anchor_date": ANCHOR,
                                                      "range_years": 1}).json()
    assert r["journal"]["saved"] is True
    jid = r["journal"]["id"]
    lst = api.get(f"/api/clients/{cid}/journal").json()
    (e,) = lst["entries"]
    assert e["id"] == jid and e["source"] == "predictions" and e["kind"] == "event"
    assert e["event_id"] == "foreign_travel" and e["category"] and e["anchor_date"] == ANCHOR
    a = r["analysis"]
    assert e["verdict_phrase"] == a["plain"]["phrase"] and e["verdict_code"] == a["verdict"]["code"]
    assert e["primary_start"] == a["timing"]["primary"]["window_start"][:10]
    assert e["primary_end"] == a["timing"]["primary"]["window_end"][:10]
    assert e["meaning"] == a["plain"]["paragraph_b"] and e["basis"] == a["plain"]["paragraph_a"]
    assert e["settings"]["ayanamsa"] == "kp_new" and "analysis" not in e
    assert lst["summary"]["answered"] == 1 and lst["summary"]["window_rate"] is None
    full = api.get(f"/api/clients/{cid}/journal/{jid}").json()
    assert full["analysis"]["verdict"] == a["verdict"]          # the answer exactly as given
    # reading + horary are journaled with their source
    rd = api.post(f"/api/clients/{cid}/reading", json={"anchor_date": ANCHOR}).json()
    assert rd["journal"]["saved"]
    hp = api.post(f"/api/clients/{cid}/predict", json={"event_id": "job_change", "horary": {"number": 108,
                  "datetime": "2026-11-12T10:00", "lat": 13.08, "lon": 80.27, "tz": "Asia/Kolkata"}}).json()
    he = api.get(f"/api/clients/{cid}/journal/{hp['journal']['id']}").json()
    assert he["source"] == "horary" and he["request"]["horary"]["datetime"] == "2026-11-12T10:00:00"
    srcs = [x["source"] for x in api.get(f"/api/clients/{cid}/journal").json()["entries"]]
    assert srcs == ["horary", "predictions", "predictions"]                        # newest first
    # ask again now: same request, today's start date, saved as a new entry
    ag = api.post(f"/api/clients/{cid}/journal/{jid}/again", json={}).json()
    assert ag["kind"] == "event" and ag["analysis"]["event"]["event_id"] == "foreign_travel"
    assert ag["analysis"]["timing"]["anchor"] != ANCHOR
    new = api.get(f"/api/clients/{cid}/journal/{ag['journal']['id']}").json()
    assert new["options"]["rerun_of"] == jid
    # delete
    assert api.delete(f"/api/clients/{cid}/journal/{jid}").status_code == 200
    assert api.get(f"/api/clients/{cid}/journal/{jid}").status_code == 404
    assert api.delete(f"/api/clients/{cid}/journal/{jid}").status_code == 404


def test_autosave_off_gives_a_draft_to_save(api):
    cid = api.post("/api/clients", json=EXAMPLE).json()["id"]
    s = api.get("/api/settings").json()["settings"]
    assert s["journal_autosave"] is True
    assert api.put("/api/settings", json={**s, "journal_autosave": False}).json()["settings"]["journal_autosave"] is False
    s2 = {k: v for k, v in s.items() if k != "journal_autosave"}            # older clients keep the stored value
    assert api.put("/api/settings", json=s2).json()["settings"]["journal_autosave"] is False
    r = api.post(f"/api/clients/{cid}/predict", json={"event_id": "marriage", "anchor_date": ANCHOR}).json()
    assert r["journal"]["saved"] is False and r["journal"]["draft"]
    assert api.get(f"/api/clients/{cid}/journal").json()["entries"] == []
    other = api.post("/api/clients", json=person("Other")).json()["id"]
    assert api.post(f"/api/clients/{other}/journal", json={"draft": r["journal"]["draft"]}).status_code == 404
    ok = api.post(f"/api/clients/{cid}/journal", json={"draft": r["journal"]["draft"]})
    assert ok.status_code == 201
    assert len(api.get(f"/api/clients/{cid}/journal").json()["entries"]) == 1
    assert api.post(f"/api/clients/{cid}/journal", json={"draft": r["journal"]["draft"]}).status_code == 404


def test_outcome_window_classification_and_track_record(api):
    cid = api.post("/api/clients", json=EXAMPLE).json()["id"]
    r = api.post(f"/api/clients/{cid}/predict", json={"event_id": "foreign_travel", "anchor_date": "2022-01-01",
                                                      "range_years": 3}).json()
    jid = r["journal"]["id"]
    e = api.get(f"/api/clients/{cid}/journal/{jid}").json()
    assert e["primary_start"] and e["primary_end"] < "2025-01-02" and e["window_check"] is None
    url = f"/api/clients/{cid}/journal/{jid}/outcome"
    assert api.put(url, json={"outcome": "happened"}).status_code == 422             # needs a date
    assert api.put(url, json={"outcome": "maybe"}).status_code == 422
    assert api.put(url, json={"outcome": "happened", "date": "2999-01-01"}).status_code == 422   # not in the future
    out = api.put(url, json={"outcome": "happened", "date": e["primary_start"], "note": "Visa came"}).json()
    assert out["window_check"] == "primary" and out["outcome_note"] == "Visa came"
    if e["secondary"]:
        s0 = e["secondary"][0][0]
        assert api.put(url, json={"outcome": "happened", "date": s0}).json()["window_check"] in ("secondary", "primary")
    assert api.put(url, json={"outcome": "happened", "date": "1990-01-01"}).json()["window_check"] == "outside"
    nd = api.put(url, json={"outcome": "not_happened", "date": "2027-05-05"}).json()
    assert nd["outcome_date"] is None and nd["window_check"] is None
    assert api.put(url, json={"outcome": "too_early"}).json()["outcome"] == "too_early"
    summ = api.get(f"/api/clients/{cid}/journal").json()["summary"]
    assert summ["too_early"] == 1 and summ["outcomes_recorded"] == 0


def test_window_check_pure():
    base = {"outcome": "happened", "primary_start": "2027-04-13", "primary_end": "2027-06-10",
            "secondary": [["2028-01-01", "2028-02-01"]]}
    assert jr.window_check({**base, "outcome_date": "2027-04-13"}) == "primary"       # inclusive ends
    assert jr.window_check({**base, "outcome_date": "2027-06-10"}) == "primary"
    assert jr.window_check({**base, "outcome_date": "2028-01-15"}) == "secondary"
    assert jr.window_check({**base, "outcome_date": "2027-06-11"}) == "outside"
    assert jr.window_check({"outcome": "happened", "outcome_date": "2027-01-01", "secondary": []}) == "no_window"
    assert jr.window_check({**base, "outcome": "not_happened", "outcome_date": None}) is None
    es = [{**base, "outcome_date": "2027-05-01"}, {**base, "outcome_date": "2028-01-10"},
          {**base, "outcome_date": "2030-01-01"}, {**base, "outcome": "not_happened"}, {"outcome": ""}]
    t = jr.track_record(es)
    assert (t["answered"], t["outcomes_recorded"], t["happened_in_primary"], t["happened_in_secondary"],
            t["happened_outside"], t["did_not_happen"], t["window_rate"]) == (5, 4, 1, 1, 1, 1, None)
    t = jr.track_record(es + [{**base, "outcome_date": "2027-05-02"}])
    assert t["outcomes_recorded"] == 5 and t["window_rate"] == 60                     # 3 of 5 inside a window


def test_ask_autosaves_with_source_and_rerunnable_request(tmp_path):
    fake = FakeLLM(intents=[reply(intent("foreign_travel")), reply(intent("marriage", relation="child"))],
                   answers=[good_answer] * 4)
    app, c = mk(tmp_path, llm_factory=lambda s: fake)
    cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
    out = c.post(f"/api/clients/{cid}/ask", json={"question": "Will I go abroad?"}).json()
    (item,) = out["items"]
    assert item["journal"]["saved"]
    e = c.get(f"/api/clients/{cid}/journal/{item['journal']['id']}").json()
    assert e["source"] == "ask" and e["question"] == "Will I go abroad?" and e["answer_source"] == "model"
    assert e["meaning"] == item["answer"]["paragraphs"]["meaning"]
    assert e["request"]["event_id"] == "foreign_travel"
    # a follow-up chip -> source ask-next; a relative -> the rotation is kept for "Ask again now"
    fu = item["ask_next"][0]
    out2 = c.post(f"/api/clients/{cid}/ask", json={"question": fu["text"], "override": [fu["request"]],
                                                   "origin": "ask-next"}).json()
    e2 = c.get(f"/api/clients/{cid}/journal/{out2['items'][0]['journal']['id']}").json()
    assert e2["source"] == "ask-next"
    out3 = c.post(f"/api/clients/{cid}/ask", json={"question": "my son's marriage"}).json()
    e3 = c.get(f"/api/clients/{cid}/journal/{out3['items'][0]['journal']['id']}").json()
    assert e3["request"]["rotation"] == {"relation": "child"} and e3["options"]["rotation_label"]
    ag = c.post(f"/api/clients/{cid}/journal/{e3['id']}/again", json={}).json()
    assert ag["analysis"]["input_lock"]["rotation_detail"]["relation"] == "child"
    app.state.clients.close()


def test_ask_stream_emits_journal_event(tmp_path):
    fake = FakeLLM(intents=[reply(intent("foreign_travel"))], answers=[good_answer])
    app, c = mk(tmp_path, llm_factory=lambda s: fake)
    cid = c.post("/api/clients", json=EXAMPLE).json()["id"]
    with c.stream("POST", f"/api/clients/{cid}/ask", json={"question": "abroad?", "stream": True}) as r:
        body = "".join(r.iter_text())
    evs = [json.loads(l[6:]) for l in body.splitlines() if l.startswith("data: ")]
    js = [e for e in evs if e["type"] == "journal"]
    assert len(js) == 1 and js[0]["saved"] and js[0]["index"] == 0
    assert [e["type"] for e in evs].index("journal") > [e["type"] for e in evs].index("answer")
    app.state.clients.close()


def test_client_delete_cascades_journal_and_family(tmp_path):
    app, c = mk(tmp_path)
    a = c.post("/api/clients", json=person("A", "Male")).json()["id"]
    b = c.post("/api/clients", json=person("B")).json()["id"]
    c.post(f"/api/clients/{a}/predict", json={"event_id": "marriage", "anchor_date": ANCHOR})
    c.post(f"/api/clients/{b}/predict", json={"event_id": "marriage", "anchor_date": ANCHOR})
    assert c.post(f"/api/clients/{a}/family", json={"relation": "son", "relative_id": b}).status_code == 201
    assert c.post(f"/api/clients/{b}/family", json={"relation": "spouse", "name": "No-chart spouse"}).status_code == 201
    assert c.delete(f"/api/clients/{a}").status_code == 200
    con = sqlite3.connect(tmp_path / "c.sqlite")
    assert con.execute("SELECT COUNT(*) FROM journal WHERE client_id = ?", (a,)).fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM journal WHERE client_id = ?", (b,)).fetchone()[0] == 1
    assert con.execute("SELECT COUNT(*) FROM family_links WHERE client_id = ? OR relative_id = ?", (a, a)).fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM family_links").fetchone()[0] == 1          # B's own no-chart link stays
    con.close()
    app.state.clients.close()


# ------------------------------------------------------------------ family
def test_family_crud_bidirectional_and_rotation(tmp_path):
    app, c = mk(tmp_path)
    dad = c.post("/api/clients", json=person("Dad", "Male")).json()["id"]
    kid = c.post("/api/clients", json=person("Kid", "Female")).json()["id"]
    sib = c.post("/api/clients", json=person("Sib")).json()["id"]
    r = c.post(f"/api/clients/{dad}/family", json={"relation": "daughter", "relative_id": kid})
    assert r.status_code == 201 and r.json()["rotation"] == "child"                     # default: first child (5th)
    lid = r.json()["id"]
    assert c.post(f"/api/clients/{kid}/family", json={"relation": "father", "relative_id": dad}).status_code == 409
    assert c.post(f"/api/clients/{dad}/family", json={"relation": "son", "relative_id": dad}).status_code == 422
    assert c.post(f"/api/clients/{dad}/family", json={"relation": "uncle", "name": "X"}).status_code == 422
    assert c.post(f"/api/clients/{dad}/family", json={"relation": "son", "name": "X", "rotation": "spouse"}).status_code == 422
    assert c.post(f"/api/clients/{dad}/family", json={"relation": "other", "name": "X"}).status_code == 422   # needs label
    # dad's view
    fd = c.get(f"/api/clients/{dad}/family").json()
    (k,) = fd["relatives"]
    assert (k["relation"], k["name"], k["direction"], k["has_chart"]) == ("daughter", "Kid", "own", True)
    assert k["rotation"]["house"] == 5 and k["facts"]["lagna"] and k["facts"]["moon_star"] and k["facts"]["dasha"]
    # kid's view: dad is Male -> father, read from the 9th
    (d,) = c.get(f"/api/clients/{kid}/family").json()["relatives"]
    assert (d["relation"], d["name"], d["direction"]) == ("father", "Dad", "reverse") and d["rotation"]["house"] == 9
    # second child -> 7th; reverse still father
    assert c.put(f"/api/clients/{dad}/family/{lid}", json={"relation": "daughter", "relative_id": kid,
                                                           "rotation": "second_child"}).json()["rotation"] == "second_child"
    assert c.put(f"/api/clients/{kid}/family/{lid}", json={"relation": "father", "relative_id": dad}).status_code == 409
    # unknown gender of the lister -> "parent", no rotation (own chart only)
    c.post(f"/api/clients/{sib}/family", json={"relation": "son", "relative_id": kid})
    rel = {x["name"]: x for x in c.get(f"/api/clients/{kid}/family").json()["relatives"]}
    assert rel["Sib"]["relation"] == "parent" and rel["Sib"]["rotation"] is None
    # siblings: elder <-> younger swap in the reverse view; no default rotation
    r2 = c.post(f"/api/clients/{dad}/family", json={"relation": "brother", "relative_id": sib}).json()
    assert r2["rotation"] is None
    c.put(f"/api/clients/{dad}/family/{r2['id']}", json={"relation": "brother", "relative_id": sib,
                                                         "rotation": "elder_sibling"})
    rel = {x["name"]: x for x in c.get(f"/api/clients/{sib}/family").json()["relatives"]}
    assert rel["Dad"]["relation"] == "brother" and rel["Dad"]["rotation"]["id"] == "younger_sibling"
    # a relative without a chart
    nc = c.post(f"/api/clients/{dad}/family", json={"relation": "spouse", "name": "Wife (no chart)",
                                                    "gender": "Female"}).json()
    rel = {x["name"]: x for x in c.get(f"/api/clients/{dad}/family").json()["relatives"]}
    assert rel["Wife (no chart)"]["has_chart"] is False and rel["Wife (no chart)"]["rotation"]["house"] == 7
    assert rel["Wife (no chart)"]["facts"] is None
    # deleting from either side
    assert c.delete(f"/api/clients/{kid}/family/{lid}").status_code == 200
    assert c.delete(f"/api/clients/{kid}/family/{nc['id']}").status_code == 404             # not kid's link
    assert c.delete(f"/api/clients/{dad}/family/{nc['id']}").status_code == 200
    app.state.clients.close()


def test_family_rotation_mapping_uses_existing_rotations_only():
    for rel, rots in fam.ALLOWED_ROTATIONS.items():
        assert all(r in RELATIONS for r in rots), rel
        assert fam.DEFAULT_ROTATION[rel] in (None, *rots)
    houses = {r: fam.rotation_info(fam.DEFAULT_ROTATION[r])["house"] for r in ("spouse", "father", "mother", "son", "daughter")}
    assert houses == {"spouse": 7, "father": 9, "mother": 4, "son": 5, "daughter": 5}
    assert fam.DEFAULT_ROTATION["brother"] is None and fam.DEFAULT_ROTATION["sister"] is None
    lister_f = {"gender": "Female"}
    assert fam.reverse({"relation": "son"}, lister_f) == ("mother", "Mother", "mother")
    assert fam.reverse({"relation": "mother"}, {"gender": "Male"})[:2] == ("son", "Son")
    assert fam.reverse({"relation": "spouse"}, {})[2] == "spouse"
    assert fam.reverse({"relation": "other", "label": "cousin"}, {})[2] is None


def test_rotated_question_about_a_relative(api):
    """'Ask about them' from this client's chart uses the stored rotation through the normal predict route."""
    cid = api.post("/api/clients", json=EXAMPLE).json()["id"]
    r = api.post(f"/api/clients/{cid}/predict", json={"event_id": "education", "anchor_date": ANCHOR,
                                                      "rotation": {"relation": "child"},
                                                      "question": "About Son (no chart): Higher education"}).json()
    assert r["analysis"]["input_lock"]["rotation_detail"]["house"] == 5
    e = api.get(f"/api/clients/{cid}/journal/{r['journal']['id']}").json()
    assert e["question"].startswith("About Son") and e["options"]["rotation"] == {"relation": "child"}


# ------------------------------------------------------------------ timeline
def test_timeline_matches_example_dasha(api):
    cid = api.post("/api/clients", json=EXAMPLE).json()["id"]
    t = api.get(f"/api/clients/{cid}/timeline").json()
    b = t["balance"]
    assert (b["lord"], b["years"], b["months"], round(b["days"])) == ("Saturn", 5, 8, 4)
    mds = t["mahadashas"]
    assert [m["lord"] for m in mds] == ["Saturn", "Mercury", "Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter"]
    assert mds[0]["before_birth"] and mds[0]["start_age"] == 0
    assert abs(mds[0]["years_in_life"] - b["years_decimal"]) < 1e-3
    assert abs(mds[0]["end_age"] - b["years_decimal"]) < 0.01                       # 365.2425-day years
    for x, y in zip(mds, mds[1:]):
        assert x["end"] == y["start"] and len(y["bhuktis"]) == 9
    assert abs(mds[-1]["end_age"] - t["end_age"]) < 1e-9 and t["end_age"] < 120
    cur = [m for m in mds if m["current"]]
    assert len(cur) == 1 and sum(b["current"] for b in cur[0]["bhuktis"]) == 1
    assert 69 < t["now_age"] < 71 and t["flags"] == []
    api.post(f"/api/clients/{cid}/predict", json={"event_id": "foreign_travel", "anchor_date": ANCHOR, "range_years": 1})
    (f,) = api.get(f"/api/clients/{cid}/timeline").json()["flags"]
    assert f["start"] and f["end"] and f["label"] == "Foreign travel" or f["label"]


def test_timeline_pure_function():
    ch = clean(compute_chart("X", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5))
    t = timeline_data(ch, ch["moment"]["jd_ut"] + 10, [])
    assert t["mahadashas"][0]["current"] and t["now_age"] < 0.1
    assert t["mahadashas"][0]["bhuktis"][0]["before_birth"] or t["mahadashas"][0]["bhuktis"][0]["start_age"] == 0


# ------------------------------------------------------------------ migration
def test_migration_is_idempotent_and_keeps_existing_rows(tmp_path):
    db = tmp_path / "old.sqlite"
    con = sqlite3.connect(db)            # a database as the previous version created it
    from app.clients import SCHEMA
    con.executescript(SCHEMA)
    con.execute("INSERT INTO clients (name, birth_date, birth_time, lat, lon, created_at, updated_at) "
                "VALUES ('Old', '1990-01-01', '10:00:00', 1, 2, 'x', 'x')")
    con.execute("INSERT INTO horary (client_id, number, moment, tz, lat, lon, created_at) VALUES (1, 5, 'm', 'z', 1, 2, 'x')")
    con.commit()
    before = {r[0]: r[1] for r in con.execute("SELECT name, sql FROM sqlite_master")}
    rows_before = (con.execute("SELECT * FROM clients").fetchall(), con.execute("SELECT * FROM horary").fetchall())
    con.close()
    copy = tmp_path / "copy.sqlite"
    shutil.copy(db, copy)
    for _ in range(2):                    # twice: the second start-up changes nothing
        s = ClientStore(copy)
        s.close()
    con = sqlite3.connect(copy)
    after = {r[0]: r[1] for r in con.execute("SELECT name, sql FROM sqlite_master")}
    assert {k: v for k, v in after.items() if k in before} == before                 # old tables / indexes untouched
    assert set(after) - set(before) == {"journal", "journal_client", "family_links", "family_client", "family_relative"}
    assert (con.execute("SELECT * FROM clients").fetchall(), con.execute("SELECT * FROM horary").fetchall()) == rows_before
    assert con.execute("SELECT COUNT(*) FROM journal").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM family_links").fetchone()[0] == 0
    con.close()


def test_journal_entry_goes_into_the_report(api):
    """The PDF dialog sends a journal entry's stored analysis and paragraphs like a session analysis."""
    cid = api.post("/api/clients", json=EXAMPLE).json()["id"]
    r = api.post(f"/api/clients/{cid}/predict", json={"event_id": "marriage", "anchor_date": ANCHOR}).json()
    f = api.get(f"/api/clients/{cid}/journal/{r['journal']['id']}").json()
    body = {"mode": "print", "analyses": [{"title": f["question"], "kind": f["kind"], "analysis": f["analysis"],
            "answer": {"text": "", "source": f["answer_source"], "paragraphs": {"meaning": f["meaning"], "basis": f["basis"]}}}]}
    out = api.post(f"/api/clients/{cid}/report", json=body).json()
    assert out["status"] == "print"
    tok = out["url"].split("job=")[1]
    job = api.get(f"/api/report/jobs/{tok}").json()
    assert job["analyses"][0]["answer"]["paragraphs"]["meaning"] == f["meaning"]
