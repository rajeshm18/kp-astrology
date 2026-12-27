"""Batch 3b - Hindi and Kannada: table parity, English unchanged, template paragraphs meet the guard, dates,
Ask next, keyword fallback, settings."""
import hashlib
import json
import re
import string
from datetime import date

import pytest

from kp import compute_chart
from kp_llm.compose import guard_local, local_likelihood, local_shape, script_share
from kp_llm.keywords import keyword_topics
from kp_rules import analyze_event, general_reading
from kp_rules.events import EVENTS
from kp_rules.followups import ask_next
from kp_rules.i18n import en, hi, kn, nat_range, parse_dates, script_of, table

ANCHOR = date(2026, 11, 13)
CHARTS = [("1957-04-09", "08:45", 25.45, 81.8333333, 5.5), ("1990-01-15", "06:10", 12.97, 77.59, 5.5),
          ("1985-06-15", "14:30", 13.0827, 80.2707, 5.5), ("2001-09-30", "22:40", 28.61, 77.21, 5.5),
          ("1972-12-03", "11:05", 19.07, 72.88, 5.5)]


def _fields(s):
    # {chart} / {chart_in} ("your chart" / "in your chart") are interchangeable between languages
    return sorted({("chart" if f == "chart_in" else f[:-4] if f.endswith("_gen") else f)
                   for _, f, _, _ in string.Formatter().parse(s) if f})


def _flat(v):
    return v if isinstance(v, (list, tuple)) else [v]


@pytest.mark.parametrize("L", [hi, kn])
def test_string_keys_and_placeholders_match_english(L):
    assert set(L.STRINGS) == set(en.STRINGS)
    for k, v in en.STRINGS.items():
        lv = _flat(L.STRINGS[k])
        assert len(lv) == len(_flat(v)), k
        for a, b in zip(_flat(v), lv):
            assert _fields(a) == _fields(b), k
            assert b.strip(), k


TABLES = ["VERDICTS", "LIKELIHOOD", "POSTDICTION", "CONFIDENCE", "TIMING_STRENGTH", "WINDOW_STRENGTH",
          "TIMING_STRENGTH_ASTRO", "QUALITY", "QUALITY_IF", "FLAGS", "HOUSE_GENERIC", "EVENT_NOUN", "WHO", "CHART",
          "TIPS", "AREA_WORDS", "READING_NOUN", "LEVEL_NAMES", "NODE_VIA", "Q", "CHIP", "GOOD_FOR", "CARE_PHRASE",
          "CARE_AREA", "MUHURAT_TYPES", "MUHURAT_LABEL", "MUHURAT_LABEL_WORDS", "EVENT_TITLE", "HOUSE_TIP",
          "AREA_NAMES"]


@pytest.mark.parametrize("L", [hi, kn])
def test_structured_tables_have_every_key(L):
    for name in TABLES:
        assert set(getattr(L, name)) == set(getattr(en, name)), name
    for ctx, d in en.HOUSE_CONTEXT.items():
        assert set(L.HOUSE_CONTEXT[ctx]) == set(d), ctx
    for k, d in en.MATCH.items():
        if isinstance(d, dict):
            assert set(L.MATCH[k]) == set(d), k
            for kk, v in d.items():
                assert _fields(v) == _fields(L.MATCH[k][kk]), (k, kk)
        else:
            assert _fields(d) == _fields(L.MATCH[k]), k
    for topic, (q, c) in en.Q.items():
        assert L.Q[topic][1]
    assert len(L.MONTHS) == 12 and len(L.WEEKDAYS) == 7 and len(L.NAKSHATRAS) == 27 and len(L.SIGNS) == 12


# ---- English unchanged (pins recorded before batch 3b on the example chart)
def _en_digest():
    ch = compute_chart("Ex", *CHARTS[0])
    out = {}
    for eid in ("marriage", "property_purchase", "foreign_travel", "career", "disease"):
        pl = analyze_event(ch, eid, anchor=ANCHOR, range_years=5)["plain"]
        out[eid] = [pl["phrase"], pl["paragraph_b"], pl["paragraph_a"], pl["paragraph_b_hinglish"]]
    r = general_reading(ch, ANCHOR)["plain"]
    out["reading"] = [r["paragraph_b"], r["paragraph_a"]]
    return hashlib.sha256(json.dumps(out, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def test_english_output_unchanged():
    assert _en_digest() == EN_DIGEST


def test_english_marriage_wording_pinned():
    ch = compute_chart("Ex", *CHARTS[0])
    pl = analyze_event(ch, "marriage", anchor=ANCHOR, range_years=5)["plain"]
    assert pl["phrase"] == "Unlikely at present"
    assert pl["paragraph_b"].startswith("Honestly, marriage looks unlikely at present: the factors against it")


# ---- Hindi / Kannada templates meet the guard for every verdict class
def _analyses():
    seen = {}
    for c in CHARTS:
        ch = compute_chart("X", *c)
        for e in EVENTS:
            try:
                a = analyze_event(ch, e.id, anchor=ANCHOR, range_years=5, allow_sensitive=True, gender="female")
            except Exception:
                continue
            seen.setdefault(a["verdict"]["code"], []).append(a)
    return seen


SEEN = None


def analyses():
    global SEEN
    if SEEN is None:
        SEEN = _analyses()
    return SEEN


def test_every_verdict_class_seen():
    assert set(analyses()) >= {"YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_BALANCED", "CONDITIONAL_LEAN_NO", "NO"}


@pytest.mark.parametrize("lang", ["hi", "kn"])
def test_template_paragraphs_pass_the_local_guard(lang):
    n = 0
    for code, items in analyses().items():
        for a in items[:8]:
            loc = a["plain"]["i18n"][lang]
            B, A = loc["paragraph_b"], loc["paragraph_a"]
            text = f"Astrological basis: {A}\nWhat this means for you: {B}"
            g = guard_local(text, a, None, lang)
            assert g.ok, (a["event"]["event_id"], code, g.problems, B)
            assert script_share(B, lang) == 1.0
            assert not re.search(r"[A-Za-z]", B), B
            assert B.rstrip().endswith("?") and B.count("?") == 1
            n += 1
    assert n >= 30


@pytest.mark.parametrize("lang", ["hi", "kn"])
def test_reading_and_rotation_localized(lang):
    ch = compute_chart("Ex", *CHARTS[0])
    r = general_reading(ch, ANCHOR)["plain"]["i18n"][lang]
    assert script_of(r["paragraph_b"]) == lang and r["paragraph_b"].endswith("?")
    from kp_rules import resolve_rotation
    a = analyze_event(ch, "marriage", anchor=ANCHOR, range_years=5, rotation=resolve_rotation("child", None))
    b = a["plain"]["i18n"][lang]["paragraph_b"]
    assert (hi.WHO["child"] if lang == "hi" else kn.WHO["child"]) in b


@pytest.mark.parametrize("lang", ["hi", "kn"])
def test_postdiction_localized(lang):
    ch = compute_chart("Ex", *CHARTS[0])
    a = analyze_event(ch, "job_change", event_date=date(1990, 6, 15))
    loc = a["plain"]["i18n"][lang]
    assert loc["postdiction"]["phrase"] in loc["paragraph_b"]
    assert "1990" in loc["paragraph_b"]


@pytest.mark.parametrize("lang", ["hi", "kn"])
def test_dates_localized_and_parsed_back(lang):
    for a, b in [("2029-12-14", "2030-05-03"), ("2027-04-13", "2027-06-02"), ("2029-05-13", "2029-05-30"),
                 ("2030-01-02", "2030-01-02"), ("2028-12-20", "2029-01-15"), ("2027-03-01", "2027-03-31")]:
        w = nat_range(a, b, lang)
        assert not re.search(r"[A-Za-z]", w), w
        got = parse_dates(w, lang)
        assert a[:7] in got["month"] and b[:7] in got["month"], (w, got)
        if (date.fromisoformat(b) - date.fromisoformat(a)).days <= 45:
            assert a in got["full"] and b in got["full"], (w, got)
    assert nat_range("2029-12-14", "2030-05-03", "hi") == "मध्य दिसंबर 2029 से मई 2030 की शुरुआत तक"
    assert nat_range("2029-12-14", "2030-05-03", "kn") == "ಡಿಸೆಂಬರ್ 2029 ರ ಮಧ್ಯದಿಂದ ಮೇ 2030 ರ ಆರಂಭದವರೆಗೆ"


@pytest.mark.parametrize("lang", ["hi", "kn"])
def test_ask_next_six_per_event_in_each_language(lang):
    for e in EVENTS:
        for code in ("YES", "NO"):
            items = ask_next(e.id, code, allow_sensitive=True, gender_known=True)
            assert len(items) == 6
            for it in items:
                t = it["i18n"][lang]["text"]
                assert script_of(t) == lang and t.endswith("?") and "{" not in t, t
    rel = ask_next("career", "YES", relation="child")
    assert rel[0]["i18n"]["hi"]["text"].startswith(("मेरे बच्चे", "क्या मेरे बच्चे", "अगले"))


def test_relative_time_words_refused():
    assert local_shape("यह बात जल्द ही होगी, क्या आप जानना चाहेंगे?", "hi")
    assert any("relative" in p for p in local_shape("ಇದು ಶೀಘ್ರದಲ್ಲೇ ಆಗುತ್ತದೆ, ನೋಡೋಣವೇ?", "kn"))
    assert local_likelihood("विवाह की संभावना अच्छी है, कुछ शर्तों के साथ। बाक़ी असंभव है।", "CONDITIONAL_LEAN_YES", "hi")


@pytest.mark.parametrize("q,topic", [
    ("मेरी शादी कब होगी?", "marriage"), ("क्या मेरा विवाह होगा", "marriage"), ("नौकरी कब बदलेगी", "job_change"),
    ("घर कब खरीदूँगा", "property_purchase"), ("मकान कब बनेगा", "property_purchase"), ("संतान कब होगी", "childbirth"),
    ("क्या मैं विदेश जाऊँगा", "foreign_travel"), ("मेरा स्वास्थ्य कैसा रहेगा", "health_good"),
    ("पढ़ाई कैसी रहेगी", "education"), ("धन कब आएगा", "wealth"), ("सरकारी नौकरी मिलेगी?", "government_job"),
    ("ನನ್ನ ಮದುವೆ ಯಾವಾಗ?", "marriage"), ("ಕೆಲಸ ಯಾವಾಗ ಸಿಗುತ್ತದೆ", "career"), ("ಉದ್ಯೋಗ ಬದಲಾಗುತ್ತದೆಯೇ", "job_change"),
    ("ಹೊಸ ಮನೆ ಯಾವಾಗ", "property_purchase"), ("ಮಕ್ಕಳು ಯಾವಾಗ", None), ("ಸಂತಾನ ಭಾಗ್ಯ ಇದೆಯೇ", "childbirth"),
    ("ವಿದೇಶ ಪ್ರಯಾಣ ಸಾಧ್ಯವೇ", "foreign_travel"), ("ನನ್ನ ಆರೋಗ್ಯ ಹೇಗಿದೆ", "health_good"),
    ("ವಿದ್ಯಾಭ್ಯಾಸ ಹೇಗೆ ಸಾಗುತ್ತದೆ", "education"), ("ಹಣ ಬರುತ್ತದೆಯೇ", "wealth")])
def test_keyword_fallback(q, topic):
    got = [t for t, _ in keyword_topics(q)]
    if topic:
        assert got and got[0] == topic, (q, got)


def test_keywords_used_when_model_maps_nothing(monkeypatch):
    """Live run: the model answered 'unsupported' for a Hindi house question - the topic words decide."""
    import kp_llm.ask as A
    from kp_llm.interpret import UNSUPPORTED, Intent

    class Res:
        status, message, understood_as, language = "ok", "", "Will I buy a house?", "hindi"
        intents = [Intent(topic=UNSUPPORTED)]

        def as_dict(self):
            return {"status": "ok"}
    monkeypatch.setattr(A, "interpret", lambda *a, **k: Res())
    ch = compute_chart("Ex", *CHARTS[0])

    def analyze(it):
        a = analyze_event(ch, it.topic, anchor=date(2026, 11, 13), range_years=5)
        return a, ""
    out = A.ask_collect(None, "क्या मैं अगले कुछ वर्षों में घर खरीद पाऊँगा?", today=date(2026, 11, 13),
                        analyze=analyze, language="auto")
    assert out["interpretation"]["fallback"] == "keywords"
    assert out["items"][0]["intent"]["topic"] == "property_purchase" and out["language"] == "hindi"
    assert out["items"][0]["answer"]["source"] == "template"


def test_keyword_relation():
    assert keyword_topics("मेरे बेटे की नौकरी कब लगेगी") == [("career", "child")]
    assert keyword_topics("ನನ್ನ ಮಗಳ ಮದುವೆ ಯಾವಾಗ") == [("marriage", "child")]


def test_today_muhurat_yearly_matching_localized():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from kp_rules.daily import today_reading
    ch = compute_chart("Ex", *CHARTS[0])
    t = today_reading(ch, datetime(2026, 11, 13, 10, 0, tzinfo=ZoneInfo("Asia/Kolkata")), 13.08, 80.28)
    for lang in ("hi", "kn"):
        assert script_of(t["i18n"][lang]["note"]) == lang and len(t["i18n"][lang]["chips"]) == len(t["chips"])
    from kp_rules.yearly import yearly
    y = yearly(ch, date(2026, 12, 1))
    for lang in ("hi", "kn"):
        assert all(script_of(m["i18n"][lang]["paragraph"]) == lang for m in y["months"])
        assert not any(re.search(r"[A-Za-z]", m["i18n"][lang]["paragraph"]) for m in y["months"])


# ---- settings
def test_language_settings_defaults_and_validation(tmp_path):
    from fastapi.testclient import TestClient
    from app.server import create_app
    c = TestClient(create_app(clients_db=tmp_path / "c.sqlite", settings_path=tmp_path / "s.json"))
    s = c.get("/api/settings").json()["settings"]
    assert s["ui_language"] == "en" and s["llm_language"] == "english" and s["llm_indic_wording"] is False
    assert c.put("/api/settings", json={**s, "ui_language": "fr"}).status_code == 422
    for v in ("hindi", "kannada"):
        r = c.put("/api/settings", json={**s, "llm_language": v})
        assert r.status_code == 200 and r.json()["settings"]["llm_language"] == v
    r = c.put("/api/settings", json={**s, "ui_language": "kn"})
    assert r.json()["settings"]["ui_language"] == "kn"
    s2 = {k: v for k, v in r.json()["settings"].items() if k not in ("ui_language", "llm_indic_wording")}
    assert c.put("/api/settings", json=s2).json()["settings"]["ui_language"] == "kn"   # omitted -> kept


# ---- interface dictionaries (app/static/js/i18n/*.js)
def _js_pairs(name):
    src = (__import__("pathlib").Path(__file__).parent.parent / "app" / "static" / "js" / "i18n" / name).read_text("utf-8")
    return re.findall(r'"((?:[^"\\]|\\.)*)":\s*"((?:[^"\\]|\\.)*)"', src), src


def test_interface_dictionaries_have_the_same_keys_and_placeholders():
    hi_p, _ = _js_pairs("hi.js")
    kn_p, _ = _js_pairs("kn.js")
    _, en_src = _js_pairs("en.js")
    en_keys = re.findall(r'^\s*"((?:[^"\\]|\\.)*)",?$', en_src, re.M)
    assert len(en_keys) > 500 and len(set(en_keys)) == len(en_keys)
    for pairs in (hi_p, kn_p):
        keys = [k for k, _ in pairs]
        assert len(keys) == len(set(keys)), [k for k in keys if keys.count(k) > 1][:5]
        assert set(keys) == set(en_keys)
        for k, v in pairs:
            assert v.strip(), k
            assert sorted(re.findall(r"\{\w+\}", k)) == sorted(re.findall(r"\{\w+\}", v)), k
    hi_d, kn_d = dict(hi_p), dict(kn_p)
    assert script_of(hi_d["What this means for you"]) == "hi" and script_of(kn_d["What this means for you"]) == "kn"


EN_DIGEST = "fe45aa141e8a9e282cc03ad4f5a8a10d90320b4d22bfc3b61c02d124a1116b13"
