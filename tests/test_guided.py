"""Guided reading (five parts), teasers, tracker - all languages."""
import copy
import re
import string
from datetime import date

import pytest

from kp import compute_chart
from kp_llm.compose import CERTAINTY, JARGON_B, RELATIVE_TIME, _rx
from kp_rules import analyze_event
from kp_rules import guided as G
from kp_rules.events import EVENTS
from kp_rules.i18n import hi, kn

ANCHOR = date(2026, 11, 13)
CODES = ["YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_BALANCED", "CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE", "NO"]
CH = compute_chart("Example Chart", "1957-04-09", "08:45", 25.44478, 81.84322, 5.5)


def _fields(s):
    return sorted({f for _, f, _, _ in string.Formatter().parse(s) if f})


def _walk(a, b, path=""):
    if isinstance(a, dict):
        assert isinstance(b, dict) and set(a) == set(b), (path, set(a) ^ set(b))
        for k in a:
            _walk(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, (list, tuple)):
        assert isinstance(b, (list, tuple)) and len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            _walk(x, y, f"{path}[{i}]")
    elif isinstance(a, str):
        assert isinstance(b, str) and b.strip(), path
        assert _fields(a) == _fields(b), (path, a, b)


@pytest.mark.parametrize("lang", ["hinglish", "hi", "kn"])
def test_guided_tables_have_the_same_keys_and_placeholders(lang):
    E, L = G.table("en"), G.table(lang)
    for name in ("TITLES", "SHORT", "SHORT_UNWANTED", "LINE", "WHEN", "TENSION", "DO", "MORE", "AREA", "TRACK"):
        _walk(getattr(E, name), getattr(L, name), name)
    assert set(E.THEME) == set(L.THEME) and set(E.THEME_CTX) == set(L.THEME_CTX)
    for k in E.THEME_CTX:
        assert set(E.THEME_CTX[k]) == set(L.THEME_CTX[k]), k
    for code in CODES:
        assert len(E.SHORT[code]) >= 3 and len(E.SHORT_UNWANTED[code]) >= 3


def _variants(base):
    """Every verdict class x wanted / unwanted, with and without a primary window."""
    for code in CODES:
        for unwanted in (False, True):
            a = copy.deepcopy(base)
            a["verdict"]["code"] = code
            a["event"]["adverse"] = unwanted
            if code not in ("YES", "CONDITIONAL_LEAN_YES"):
                a["timing"]["status"] = "not_applicable"
            yield code, unwanted, a


BASE = analyze_event(CH, "property_purchase", anchor=ANCHOR, range_years=5)


@pytest.mark.parametrize("lang", G.GLANGS)
def test_every_class_produces_five_parts(lang):
    for code, unwanted, a in _variants(BASE):
        g = G.build(a, lang, "Asha", 7)
        assert [p["key"] for p in g["parts"]] == ["short", "when", "tension", "do", "more"]
        assert g["parts"][0]["sentences"] and g["parts"][0]["line"]
        assert g["parts"][1]["sentences"] and g["parts"][2]["sentences"] and len(g["parts"][3]["steps"]) == 2
        text = " ".join(g["parts"][0]["sentences"])
        assert text.count("Asha") == 1, text                          # name once, in part 1
        rest = " ".join(s for p in g["parts"][1:] for s in p.get("sentences", []) + p.get("steps", []))
        assert "Asha" not in rest and "{" not in text + rest
        whole = text + " " + rest + " " + g["parts"][0]["line"]
        if lang in ("en", "hinglish"):
            assert not JARGON_B.search(whole) or lang == "hinglish", JARGON_B.search(whole)
            assert not RELATIVE_TIME.search(whole) and not CERTAINTY.search(whole), whole
        else:
            T = hi if lang == "hi" else kn
            assert not _rx(T.JARGON_B, lang).search(whole), _rx(T.JARGON_B, lang).search(whole)
            assert not re.search(T.RELATIVE_TIME, whole) and not _rx(T.CERTAINTY, lang).search(whole), whole
            assert not re.search(r"[A-Za-z]{3}", whole.replace("Asha", "")), whole


def test_unwanted_no_is_reassuring_and_wanted_no_is_honest():
    for code, unwanted, a in _variants(BASE):
        if code != "NO":
            continue
        g = G.build(a, "en", "Asha", 1)
        line = g["parts"][0]["line"]
        assert ("Reassuring" in line) if unwanted else ("Not this door" in line)


def test_variant_choice_is_stable_and_varies():
    s1 = G.seed_for(2, BASE)
    assert G.build(BASE, "en", "A", s1) == G.build(BASE, "en", "A", s1)
    firsts = {G.build(BASE, "en", "A", s)["parts"][0]["sentences"][0] for s in range(12)}
    assert len(firsts) == 3


def test_no_name_reads_gracefully():
    for code, unwanted, a in _variants(BASE):
        for lang in G.GLANGS:
            s = G.build(a, lang, None, 3)["parts"][0]["sentences"][0]
            assert "{name}" not in s and not s.startswith((",", " ")) and ", ," not in s and " ," not in s, s


def test_when_part_uses_engine_dates():
    g = G.build(BASE, "en", "A", 0)
    when = " ".join(g["parts"][1]["sentences"])
    assert "December 2029" in when and "May 2030" in when


def test_tracker_covers_every_event():
    assert {e.id for e in EVENTS} <= set(G.EVENT_AREA)
    assert set(G.EVENT_AREA.values()) <= set(G.AREAS) and len(G.AREAS) == 10


def test_teaser_tags_are_truthful():
    from kp_rules.followups import ask_next
    items = ask_next("property_purchase", "CONDITIONAL_LEAN_YES")
    seen = {}

    def analyze(topic, relation):
        a = analyze_event(CH, topic, anchor=ANCHOR, range_years=5)
        seen[topic] = a
        return a
    r = G.teasers(CH, items, analyze, "home")
    assert len(r["items"]) == 6
    n_clear = n_dated = 0
    for it, x in zip(items, r["items"]):
        a = seen.get(it["request"]["topic"])
        if a is None:
            assert x["tag"] in ("overview", None)
            continue
        code = a["verdict"]["code"]
        dated = bool(a["timing"].get("status") == "computed" and a["timing"].get("primary"))
        want = "dated" if dated else {"YES": "clear", "NO": "clear", "CONDITIONAL_BALANCED": "balanced",
                                      "CONDITIONAL_LEAN_NO": "caution", "CONDITIONAL_NEGATIVE": "caution"}.get(code, "story")
        n_clear += want == "clear"
        n_dated += want == "dated"
        assert x["tag"] == want, (it["request"]["topic"], code, x["tag"])
    assert r["n_clear"] == n_clear and r["n_dated"] == n_dated
    for lang in G.GLANGS:
        if n_clear:
            assert str(n_clear) in r["lead"][lang]
        if n_dated:
            assert str(n_dated) in r["lead"][lang]
        tags = r["tags"][lang]
        assert set(tags) == {"clear", "dated", "balanced", "caution", "story", "overview"}


def test_explore_counts_journal_areas_and_age_filter():
    entries = [{"event_id": "marriage", "options": {}}, {"event_id": "career", "options": {"rotation": {"relation": "child"}}}]
    d = G.explore(entries, 40.0, "Asha")
    assert set(d["explored"]) == {"marriage", "career", "family"} and d["total"] == 10
    assert d["next"] == "health"
    assert "3 of 10" in d["i18n"]["en"]["count"] and "Asha" in d["i18n"]["en"]["opener"]
    kid = G.explore([], 8.0, "Ravi")
    for a in kid["areas"]:
        assert "marriage" not in a["topics"] and "job_change" not in a["topics"]


def test_api_returns_guided_teasers_and_explore(tmp_path):
    from fastapi.testclient import TestClient
    from app.server import create_app
    c = TestClient(create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json"))
    cid = c.post("/api/clients", json={"name": "Example Chart", "birth_date": "1957-04-09", "birth_time": "08:45:00",
                                       "place": "Allahabad", "lat": 25.44478, "lon": 81.84322, "tz": "Asia/Kolkata",
                                       "gender": "male"}).json()["id"]
    r = c.post(f"/api/clients/{cid}/predict", json={"event_id": "property_purchase", "anchor_date": "2026-11-13"}).json()
    g = r["analysis"]["guided"]
    assert set(g) == set(G.GLANGS) and g["en"]["parts"][0]["sentences"][0].count("Example") == 1
    t = c.post(f"/api/clients/{cid}/teasers", json={"items": r["ask_next"], "area": "home"}).json()
    assert len(t["items"]) == 6 and t["lead"]["kn"]
    e = c.get(f"/api/clients/{cid}/explore").json()
    assert "home" in e["explored"] and e["i18n"]["hi"]["opener"].endswith("?")
