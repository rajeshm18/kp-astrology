"""Client-answer languages (batch 3b): English, Hindi (Devanagari) and Kannada (Kannada script).

English stays exactly as it was: the English sentences live where they always lived (plain.py, followups.py,
daily.py, muhurat.py, yearly.py, batch3_text.py) and are produced by the same code. Hindi and Kannada are
produced from the editable tables in ``hi.py`` and ``kn.py`` (whole sentences per language, with named
placeholders) and attached to the English result as ``obj["i18n"]["hi" | "kn"]`` - a dict with the same keys
as the English fields it replaces. ``localize(obj, lang)`` merges it over the English object; any key missing
in a language falls back to English (never a blank, never a raw key).

Helpers here: the answer-language setting -> language code, month / weekday / planet / sign / nakshatra
names, natural dates and date ranges per language, list joining, localized-date parsing (for the guard).
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from . import en, hi, kn

LANGS = ("en", "hi", "kn")
INDIC = ("hi", "kn")
TABLES = {"en": en, "hi": hi, "kn": kn}
# answer-language setting (llm_language) -> language of the client text
SETTING_LANG = {"english": "en", "hinglish": "en", "hindi": "hi", "kannada": "kn", "auto": "en"}
UI_LANGS = ("en", "hi", "kn")


def answer_lang(setting: Optional[str], question: str = "") -> str:
    """'en' | 'hi' | 'kn' for the answer-language setting; 'auto' follows the script of the question."""
    if setting == "auto" and question:
        return script_of(question) or "en"
    return SETTING_LANG.get(setting or "english", "en")


DEVANAGARI = re.compile(r"[ऀ-ॿ]")
KANNADA = re.compile(r"[ಀ-೿]")


def script_of(text: str) -> Optional[str]:
    """'hi' when the text is mostly Devanagari, 'kn' when mostly Kannada script, else None."""
    t = text or ""
    d, k = len(DEVANAGARI.findall(t)), len(KANNADA.findall(t))
    if max(d, k) < 2:
        return None
    return "hi" if d >= k else "kn"


def table(lang: str):
    return TABLES.get(lang, en)


def S(lang: str, key: str):
    """A string (or list of variants) from the language's STRINGS, English fallback."""
    t = table(lang).STRINGS
    if key in t:
        return t[key]
    return en.STRINGS[key]


def tr(lang: str, key: str, **kw) -> str:
    v = S(lang, key)
    if isinstance(v, (list, tuple)):
        v = v[0]
    return fix(lang, v.format(**kw) if kw else v)


def pick(lang: str, key: str, i: int, **kw) -> str:
    v = S(lang, key)
    if not isinstance(v, (list, tuple)):
        v = [v]
    s = v[i % len(v)]
    return fix(lang, s.format(**kw) if kw else s)


def get(lang: str, name: str, key, default=None):
    """An entry of a named table (e.g. 'HOUSE_GENERIC', 7) with English-table fallback."""
    t = getattr(table(lang), name, None) or {}
    if key in t:
        return t[key]
    e = getattr(en, name, None) or {}
    return e.get(key, default)


# ------------------------------------------------------------------ names
def month(lang: str, m: int) -> str:
    return table(lang).MONTHS[m - 1]


def weekday(lang: str, i: int) -> str:
    """i = date.weekday() (Monday = 0)."""
    return table(lang).WEEKDAYS[i]


def planet(lang: str, p: str) -> str:
    return table(lang).PLANETS.get(p, p)


def planets(lang: str, ps) -> list:
    return [planet(lang, p) for p in ps]


def sign(lang: str, s: str) -> str:
    return table(lang).SIGNS.get(s, s)


def nakshatra(lang: str, n: str) -> str:
    return table(lang).NAKSHATRAS.get(n, n)


def join(lang: str, xs) -> str:
    """'a, b and c' - with the alternative 'and' word when the items themselves contain 'and'."""
    xs = [x for x in xs if x]
    if not xs:
        return ""
    if len(xs) == 1:
        return xs[0]
    T = table(lang)
    word = T.AND_ALT if any(T.AND in f" {x} " for x in xs) else T.AND
    return T.LIST_SEP.join(xs[:-1]) + word + xs[-1]


def fix(lang: str, text: str) -> str:
    for rx, rep in getattr(table(lang), "TEXT_FIXES", None) or []:
        text = re.sub(rx, rep, text)
    return text


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


# ------------------------------------------------------------------ dates
def _d(iso) -> date:
    return iso if isinstance(iso, date) else date.fromisoformat(str(iso)[:10])


def nat_date(iso, lang: str) -> str:
    d = _d(iso)
    return table(lang).DATEFMT["date"].format(d=d.day, m=month(lang, d.month), y=d.year)


def month_year(iso, lang: str) -> str:
    d = _d(iso)
    return table(lang).DATEFMT["month_year"].format(m=month(lang, d.month), y=d.year)


def date_words(iso, lang: str) -> str:
    """'Monday 12 December 2029' in the language (weekday + date)."""
    d = _d(iso)
    return table(lang).DATEFMT["weekday_date"].format(w=weekday(lang, d.weekday()), date=nat_date(d, lang))


def _part(d: date, side: str, with_year: bool, lang: str) -> str:
    kind = "early" if d.day <= 10 else "mid" if d.day <= 20 else "late"
    key = f"{side}_{kind}" + ("_y" if with_year else "")
    return table(lang).DATEFMT[key].format(m=month(lang, d.month), y=d.year)


def nat_range(a_iso, b_iso, lang: str) -> str:
    """plain.nat_range in the language: exact dates for windows of at most 45 days, early / mid / late month
    otherwise (same rules as English)."""
    if lang == "en":
        from ..plain import nat_range as en_range
        return en_range(str(a_iso), str(b_iso))
    F = table(lang).DATEFMT
    a, b = _d(a_iso), _d(b_iso)
    if (b - a).days <= 45:
        if a == b:
            return F["on"].format(a=nat_date(a, lang))
        if a.year == b.year:
            return F["short_same_year"].format(d1=a.day, m1=month(lang, a.month), d2=b.day,
                                               m2=month(lang, b.month), y=b.year,
                                               a=nat_date(a, lang), b=nat_date(b, lang))
        return F["short"].format(a=nat_date(a, lang), b=nat_date(b, lang))
    if a.year == b.year and a.month == b.month:
        return F["during"].format(m=month(lang, a.month), y=a.year)
    same = a.year == b.year
    return F["long"].format(a=_part(a, "from", not same, lang), b=_part(b, "to", True, lang))


def parse_dates(text: str, lang: str) -> dict:
    """Dates written in Hindi / Kannada (Western digits): {'full', 'month', 'day', 'year', 'ambiguous'} like
    kp_llm.compose.extract_dates. A month written without a year takes the year of the next year number in the
    same date expression (e.g. 'मध्य अप्रैल से जून 2027' -> 2027-04 and 2027-06)."""
    T = table(lang)
    names = []
    for i, alts in enumerate(T.MONTH_PATTERNS, 1):
        for a in alts:
            names.append((a, i))
    names.sort(key=lambda x: -len(x[0]))
    mon_rx = ("(?<![\u0900-\u097F\u0C80-\u0CFF])(" + "|".join(re.escape(a) for a, _ in names)
              + ")(?![\u0900-\u097F\u0C80-\u0CFF])")
    num = {a: i for a, i in names}
    t = re.sub(r"[‐‑‒–—―−]", "-", text or "")
    full, mon, day, year, amb = set(), set(), set(), set(), []
    for m in re.finditer(r"\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b", t):
        amb.append(m.group(0))
    t = re.sub(r"\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b", " ", t)
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", t):
        full.add(m.group(0))
    t = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", " ", t)
    # tokens in order: (pos, kind, value)
    toks = []
    for m in re.finditer(r"(?:(\d{1,2})\s+)?" + mon_rx + r"(?:\s*,?\s*(\d{4}))?", t):
        toks.append((m.start(), m.group(1), num[m.group(2)], m.group(3)))
    pending = []
    for pos, d, mo, y in toks:
        if y:
            for (dd, mm) in pending + [(d, mo)]:
                if dd:
                    full.add(f"{int(y):04d}-{mm:02d}-{int(dd):02d}")
                mon.add(f"{int(y):04d}-{mm:02d}")
            pending = []
        else:
            pending.append((d, mo))
    for dd, mm in pending:
        if dd:
            day.add(f"{mm:02d}-{int(dd):02d}")
    for m in re.finditer(r"(?<!\d)(1[89]\d{2}|2\d{3})(?!\d)", t):
        year.add(m.group(1))
    return {"full": full, "month": mon, "day": day, "year": year, "ambiguous": amb}


# ------------------------------------------------------------------ localized objects
def localize(obj, lang: str):
    """obj with obj['i18n'][lang] merged over it (shallow); English objects are returned unchanged."""
    if lang == "en" or not isinstance(obj, dict):
        return obj
    loc = (obj.get("i18n") or {}).get(lang)
    if not loc:
        return obj
    return {**obj, **loc}


def word_count(text: str) -> int:
    return len((text or "").split())
