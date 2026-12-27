"""Yearly forecast booklet (batch 2): twelve months of one client's chart, deterministic, no LLM.

Everything is a rendering of what the engine already computes (RULES.md "Batch 2", B2-Y1 .. B2-Y9):
  * the dasha-bhukti-antara periods crossing the 12 months, clipped to each month (engine dates);
  * per month, the life areas in focus = the natal houses signified by the running antara and sookshma
    lords, weighted by the part of the month each period covers (antara weight + sookshma weight);
  * per core event, the rule engine's own PRIMARY / SECONDARY timing windows for the 12-month range
    (``analyze_event`` with anchor = the first day, range = 1 year), placed in every month they overlap;
  * paragraphs from fixed templates in the style of plain.py (warm, no jargon, no guarantees, no
    relative-time words) and "Questions worth asking this year" from followups.py.
"""
from __future__ import annotations

from datetime import date
from typing import Callable, Optional

from kp.dasha import expand

from . import followups as FU
from .common import chart_tz, houses_for, local_midnight_jd
from .daily import CARE, CARE_PHRASE, CHIP
from .events import EVENTS_BY_ID
from .plain import EVENT_NOUN, HOUSE_GENERIC, MONTHS, TIPS, VERDICTS, nat_range
from .reading import DISCLAIMER, analyze_event
from .timing import _antaras

# event id, ticked by default (B2-Y4). Marriage and education depend on the person, so they are opt-in.
CORE_EVENTS = [("job_change", True), ("promotion", True), ("marriage", False), ("property_purchase", True),
               ("wealth", True), ("disease", True), ("foreign_travel", True), ("education", False)]
CORE_IDS = [e for e, _ in CORE_EVENTS]
DEFAULT_EVENTS = [e for e, on in CORE_EVENTS if on]
HEALTH_CAUTION = {"disease"}                      # adverse: its windows are worded as "take more care of health"
HOUSE_CTX = {1: "health", 2: "money", 3: "career", 4: "property", 5: None, 6: "career", 7: "relationship",
             8: "health", 9: "spiritual", 10: "career", 11: "money", 12: "money"}
EVENT_TITLE = {"job_change": "Change of job", "promotion": "Promotion", "marriage": "Marriage",
               "property_purchase": "Buying property", "wealth": "Growth in wealth", "disease": "Health caution",
               "foreign_travel": "Travel abroad", "education": "Studies"}
FOCUS_MIN = 1.0                                   # weight needed for "in focus" (B2-Y2)
STRENGTH = {"STRONG": "a strong period", "MODERATE": "a reasonably supportive period"}
_RANK = {"STRONG": 2, "MODERATE": 1}

# one line per verdict class for the year overview (B2-Y5)
YEAR_LINE = {
    "with_window": "{phrase} — the most supportive time this year is {when}.",
    "no_window": "{phrase}, though no strong period for it falls within these twelve months.",
    "CONDITIONAL_BALANCED": "Could go either way — the signs for and against are nearly equal, so no timing is given for this year.",
    "CONDITIONAL_LEAN_NO": "Unlikely at present, so no timing is given for this year.",
    "CONDITIONAL_NEGATIVE": "Very unlikely, so it is wiser not to plan around it this year.",
    "NO": "Not indicated, so no timing is given for this year.",
}
HEALTH_LINE = {
    "with_window": "Some care is wise: the time to look after your health more closely is {when}.",
    "no_window": "No particular period of health concern stands out in these twelve months.",
    "CONDITIONAL_BALANCED": "The signs for and against are nearly equal; sensible routines and regular check-ups serve best.",
    "CONDITIONAL_LEAN_NO": "Reassuringly, no period of special health concern is shown this year.",
    "CONDITIONAL_NEGATIVE": "Reassuringly, no period of special health concern is shown this year.",
    "NO": "Reassuringly, no period of special health concern is shown this year.",
}
NO_WINDOW_MONTH = ("No special timing window for the main topics falls in this month, which makes it a month for "
                   "steady, everyday progress.")
QUIET_MONTH = "In {m}, no single area of life stands out strongly."


def month_starts(start: date) -> list:
    """The 13 month boundaries [first day of month 1, ..., first day after month 12]."""
    out, y, m = [], start.year, start.month
    for _ in range(13):
        out.append(date(y, m, 1))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _mname(d: date) -> str:
    return f"{MONTHS[d.month - 1]} {d.year}"


def _join(xs: list) -> str:
    xs = [x for x in xs if x]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""


def _piece(p: dict, a: float, b: float) -> dict:
    s, e = max(p["start_jd"], a), min(p["end_jd"], b)
    return {"lords": p["lords"], "lord": p["lords"][-1], "start": p["start"], "end": p["end"],
            "start_jd": p["start_jd"], "end_jd": p["end_jd"], "clip_start_jd": s, "clip_end_jd": e,
            "days": round(e - s, 6)}


def segment(chart: dict, start: date) -> dict:
    """Antara (and sookshma) periods crossing the 12 months, clipped to the whole range and to each month."""
    tz = chart_tz(chart)
    bounds = month_starts(start)
    jds = [local_midnight_jd(d, tz) for d in bounds]
    a_jd, b_jd = jds[0], jds[-1]
    antaras = [an for _, _, an in _antaras(chart, a_jd, b_jd, tz)]
    sook = []
    for an in antaras:
        sook += [s for s in expand(an, tz) if s["start_jd"] < b_jd and s["end_jd"] > a_jd]
    months = []
    for i in range(12):
        m0, m1 = jds[i], jds[i + 1]
        months.append({"index": i, "first": bounds[i].isoformat(), "next": bounds[i + 1].isoformat(),
                       "name": _mname(bounds[i]), "start_jd": m0, "end_jd": m1, "days": round(m1 - m0, 6),
                       "antaras": [_piece(p, m0, m1) for p in antaras if p["start_jd"] < m1 and p["end_jd"] > m0],
                       "sookshmas": [_piece(p, m0, m1) for p in sook if p["start_jd"] < m1 and p["end_jd"] > m0]})
    return {"start_jd": a_jd, "end_jd": b_jd, "bounds": [d.isoformat() for d in bounds],
            "antaras": [_piece(p, a_jd, b_jd) for p in antaras], "months": months}


def month_focus(chart: dict, m: dict) -> dict:
    """B2-Y2: weight(h) = sum over the antara and sookshma pieces of (part of the month) x [h signified]."""
    w = {h: 0.0 for h in range(1, 13)}
    for key in ("antaras", "sookshmas"):
        for p in m[key]:
            for h in houses_for(chart, p["lord"])[0]:
                w[h] += p["days"] / m["days"]
    rank = sorted(range(1, 13), key=lambda h: (-round(w[h], 6), h))
    strong = [h for h in rank if w[h] >= FOCUS_MIN - 1e-9]
    focus = [h for h in strong if h not in CARE][:3] or [h for h in rank if w[h] > 0 and h not in CARE][:2]
    care = [h for h in strong if h in CARE]
    return {"weights": {h: round(w[h], 3) for h in range(1, 13)}, "focus": focus, "care": care}


def _window_rows(a: dict) -> list:
    tm = a["timing"]
    if tm.get("status") != "computed":
        return []
    return [{"label": p["label"], "code": p["dba"]["code"], "start": p["window_start"][:10], "end": p["window_end"][:10],
             "start_jd": p["window_start_jd"], "end_jd": p["window_end_jd"], "lords": p["lords"],
             "in_words": nat_range(p["window_start"], p["window_end"])}
            for p in tm["periods"] if p.get("label") in ("PRIMARY WINDOW", "SECONDARY WINDOW")]


def event_summary(eid: str, a: dict) -> dict:
    code = a["verdict"]["code"]
    wins = _window_rows(a)
    lines = HEALTH_LINE if eid in HEALTH_CAUTION else YEAR_LINE
    phrase = VERDICTS[code][0]
    if code in ("YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_BALANCED"):
        prim = next((w for w in wins if w["label"] == "PRIMARY WINDOW"), None)
        text = (lines["with_window"].format(phrase=phrase, when=prim["in_words"]) if prim
                else lines["no_window"].format(phrase=phrase))
        cls = "with_window" if prim else "no_window"
    else:
        text, cls = lines[code], code
    return {"event_id": eid, "title": EVENT_TITLE.get(eid, a["event"]["label"]), "noun": EVENT_NOUN.get(eid, eid),
            "code": code, "phrase": phrase, "technical": a["verdict"]["label"], "class": cls, "text": text,
            "windows": wins, "health": eid in HEALTH_CAUTION}


def merged(wins: list) -> list:
    """Windows of the same event that follow each other are told as one stretch, with the weaker strength of
    the two (B2-Y6); order = first appearance."""
    out = []
    for w in sorted(wins, key=lambda x: (CORE_IDS.index(x["event_id"]) if x["event_id"] in CORE_IDS else 99,
                                          x["start_jd"])):
        last = out[-1] if out and out[-1]["event_id"] == w["event_id"] else None
        if last and abs(w["start_jd"] - last["end_jd"]) < 1e-3:
            last.update(end=w["end"], end_jd=w["end_jd"],
                        code=min(last["code"], w["code"], key=lambda c: _RANK.get(c, 0)),
                        in_words=nat_range(last["start"], w["end"]))
        else:
            out.append(dict(w))
    return out


# B2-Y6 (rewritten): openings rotate through the twelve months; windows are told in one sentence; the closing
# advice follows the areas actually in focus; no filler.
OPEN_TWO = ["In {m}, the periods running in your chart bring two areas into focus: {a}, and {b}.",
            "{m} puts the spotlight on {a}, with {b} close behind.",
            "During {m}, two areas come forward: {a}, and {b}.",
            "The main themes of {m} are {a}, alongside {b}.",
            "{m} turns your attention towards {a}, as well as {b}.",
            "In {m}, life tends to centre on {a}, with {b} not far behind."]
OPEN_ONE = ["In {m}, the periods running in your chart bring {a} into focus.",
            "{m} puts the spotlight on {a}.",
            "During {m}, {a} is the area that comes forward.",
            "The main theme of {m} is {a}.",
            "{m} turns your attention towards {a}.",
            "In {m}, life tends to centre on {a}."]
QUIET = ["In {m}, no single area of life stands out strongly.",
         "{m} is an even month, with no single area of life standing out."]
WIN_LEAD = ["This month lies within", "The month sits inside", "It falls within"]
NO_WIN = ["No special timing window for the chosen topics touches this month, so it suits steady, everyday progress.",
          "None of the chosen topics has a timing window in this month; it is a month for steady, ordinary work.",
          "This month carries no timing window for the chosen topics, which makes it a good stretch for routine and "
          "preparation."]
# closing advice per area in focus (B2-Y6): the first focus area with an entry
HOUSE_TIP = {1: "give your own plans steady attention and pace your energy",
             2: "keep savings and accounts in good order and make time for family",
             3: "keep paperwork and messages clear and follow up on small tasks",
             4: "attend to home matters and give yourself some quiet time",
             5: "make room for creative work and for the children in the family",
             6: "keep a steady routine at work and finish what is pending",
             7: "give partners and important conversations the time they need",
             9: "make time for learning and for the advice of elders",
             10: "keep your work visible and your commitments realistic",
             11: "let friends and well-wishers know what you hope for"}
HEALTH_TIP = "keep regular check-ups and follow your doctor's advice"
MIN_OVERLAP_DAYS = 3.0          # B2-Y10: a window is listed under a month only if >= 3 days of it fall in that month


def _windows_sentence(pos: list, k: int) -> str:
    """One sentence for all supportive windows of the month, strong ones first; topics sharing a stretch are
    named together."""
    groups: dict = {}
    for w in pos:
        groups.setdefault((w["code"], w["in_words"]), []).append(w["noun"])
    parts = []
    for (code, words), nouns in sorted(groups.items(), key=lambda x: -_RANK.get(x[0][0], 0)):
        parts.append(f"{STRENGTH[code]} for {_join(list(dict.fromkeys(nouns)))} ({words})")
    return f"{WIN_LEAD[k % len(WIN_LEAD)]} {_join(parts)}."


def month_paragraph(m: dict, focus: dict, wins: list) -> str:
    """B2-Y6: the month's plain-language paragraph (template)."""
    name, k = m["name"], int(m.get("index", 0))
    fx = focus["focus"]
    if len(fx) >= 2:
        s = [OPEN_TWO[k % len(OPEN_TWO)].format(m=name, a=HOUSE_GENERIC[fx[0]], b=HOUSE_GENERIC[fx[1]])]
    elif fx:
        s = [OPEN_ONE[k % len(OPEN_ONE)].format(m=name, a=HOUSE_GENERIC[fx[0]])]
    else:
        s = [QUIET[k % len(QUIET)].format(m=name)]
    s[0] = s[0][0].upper() + s[0][1:]
    pos = merged([w for w in wins if not w["health"]])
    hl = merged([w for w in wins if w["health"]])
    if pos:
        s.append(_windows_sentence(pos, k))
    if hl:
        s.append(f"It is also a month to look after your health with a little extra care ({hl[0]['in_words']}).")
    if not wins:
        s.append(NO_WIN[k % len(NO_WIN)])
    for h in focus["care"][:1]:
        s.append(f"Leave a little extra room for {CARE_PHRASE[h]}.")
    tip = HEALTH_TIP if hl else next((HOUSE_TIP[h] for h in fx if h in HOUSE_TIP), None)
    if tip:
        s.append(f"Meanwhile, {tip}.")
    return " ".join(s)


def _loc_event(x: dict, lang: str) -> dict:
    """Hindi / Kannada overview line and window words of one topic (batch 3b)."""
    from . import i18n as L
    T = L.table(lang)
    phrase = T.VERDICTS[x["code"]]
    pre = "yr.h." if x["health"] else "yr."
    prim = next((w for w in x["windows"] if w["label"] == "PRIMARY WINDOW"), None)
    if x["class"] == "with_window" and prim:
        text = L.tr(lang, pre + "with_window", phrase=phrase, when=L.nat_range(prim["start"], prim["end"], lang))
    elif x["class"] == "no_window":
        text = L.tr(lang, pre + "no_window", phrase=phrase)
    else:
        text = L.tr(lang, pre + x["class"])
    return {"title": T.EVENT_TITLE.get(x["event_id"], x["title"]), "phrase": phrase, "text": text,
            "noun": _noun_form(T.EVENT_NOUN.get(x["event_id"], x["noun"])),
            "windows": [{"in_words": L.nat_range(w["start"], w["end"], lang)} for w in x["windows"]]}


def _noun_form(v):
    return v[0] if isinstance(v, tuple) else v


def month_paragraph_local(m: dict, focus: dict, wins: list, lang: str) -> str:
    from . import i18n as L
    T = L.table(lang)
    name, k = L.month_year(m["first"], lang), int(m.get("index", 0))
    fx = focus["focus"]
    hg = T.HOUSE_GENERIC
    if len(fx) >= 2:
        s = [L.pick(lang, "yr.open_two", k, m=name, a=hg[fx[0]], b=hg[fx[1]])]
    elif fx:
        s = [L.pick(lang, "yr.open_one", k, m=name, a=hg[fx[0]])]
    else:
        s = [L.pick(lang, "yr.quiet", k, m=name)]
    loc = lambda w: {**w, "in_words": L.nat_range(w["start"], w["end"], lang),
                     "noun": _noun_form(T.EVENT_NOUN.get(w["event_id"], w["noun"]))}
    pos = merged([loc(w) for w in wins if not w["health"]])
    for w in pos:
        w["in_words"] = L.nat_range(w["start"], w["end"], lang)
    hl = merged([loc(w) for w in wins if w["health"]])
    if pos:
        groups: dict = {}
        for w in pos:
            groups.setdefault((w["code"], w["in_words"]), []).append(w["noun"])
        parts = [L.tr(lang, "yr.win_part", strength=L.tr(lang, f"yr.strength.{code}"),
                      nouns=L.join(lang, list(dict.fromkeys(ns))), words=words)
                 for (code, words), ns in sorted(groups.items(), key=lambda x: -_RANK.get(x[0][0], 0))]
        s.append(L.pick(lang, "yr.win_lead", k, x=L.join(lang, parts)))
    if hl:
        s.append(L.tr(lang, "yr.health", when=L.nat_range(hl[0]["start"], hl[0]["end"], lang)))
    if not wins:
        s.append(L.pick(lang, "yr.no_win", k))
    for h in focus["care"][:1]:
        s.append(L.tr(lang, "yr.care", care=T.CARE_PHRASE[h]))
    tip = T.HEALTH_TIP if hl else next((T.HOUSE_TIP[h] for h in fx if h in T.HOUSE_TIP), None)
    if tip:
        s.append(L.tr(lang, "yr.tip", tip=tip))
    return " ".join(s)


def _month_local(m: dict, f: dict, wins: list, lang: str) -> dict:
    from . import i18n as L
    T = L.table(lang)
    return {"name": L.month_year(m["first"], lang), "paragraph": month_paragraph_local(m, f, wins, lang),
            "focus_words": [T.HOUSE_GENERIC[h] for h in f["focus"]], "focus_chips": [T.CHIP[h] for h in f["focus"]],
            "care_chips": [T.CHIP[h] for h in f["care"]],
            "windows": [{"in_words": L.nat_range(w["start"], w["end"], lang),
                         "title": T.EVENT_TITLE.get(w["event_id"], w["title"])} for w in wins]}


def in_month(w: dict, m: dict) -> bool:
    """B2-Y10: listed under a month when >= MIN_OVERLAP_DAYS of the window fall in it, or the window lies wholly
    inside the month (short windows)."""
    a, b = max(w["start_jd"], m["start_jd"]), min(w["end_jd"], m["end_jd"])
    if b <= a:
        return False
    return b - a >= MIN_OVERLAP_DAYS - 1e-9 or (w["start_jd"] >= m["start_jd"] and w["end_jd"] <= m["end_jd"])


def questions(summaries: list, allow_sensitive: bool = False, age: Optional[float] = None) -> list:
    topics = [x["event_id"] for x in summaries if x["class"] == "with_window" and not x["health"]][:3]
    topics.append(FU.GENERAL)
    for t in [x["event_id"] for x in summaries] + DEFAULT_EVENTS + ["career", "health_good", "recovery",
                                                                    "spiritual_progress", "foreign_travel"]:
        if t not in topics and (t == FU.GENERAL or not EVENTS_BY_ID[t].sensitive or allow_sensitive):
            topics.append(t)
    return [FU.entry(t) for t in FU.age_filter(topics, age)[:6]]

def yearly(chart: dict, start: date, events: Optional[list] = None, allow_sensitive: bool = False,
           progress: Optional[Callable[[float, str], None]] = None, age: Optional[float] = None) -> dict:
    """The booklet's data. start = any day of the first month (the 1st is used)."""
    start = date(start.year, start.month, 1)
    evs = [e for e in (events if events is not None else DEFAULT_EVENTS) if e in CORE_IDS]
    evs = [e for e in evs if allow_sensitive or not EVENTS_BY_ID[e].sensitive]
    seg = segment(chart, start)
    summaries = []
    for i, eid in enumerate(evs):
        if progress:
            progress(0.1 + 0.6 * i / max(1, len(evs)), f"Timing: {EVENT_TITLE.get(eid, eid)}")
        a = analyze_event(chart, eid, anchor=start, range_years=1.0, allow_sensitive=allow_sensitive)
        summaries.append(event_summary(eid, a))
    if progress:
        progress(0.75, "Writing the months")
    months = []
    for m in seg["months"]:
        f = month_focus(chart, m)
        wins = []
        for x in summaries:
            for w in x["windows"]:
                if in_month(w, m):
                    wins.append({**w, "event_id": x["event_id"], "title": x["title"], "noun": x["noun"],
                                 "health": x["health"]})
        months.append({**{k: m[k] for k in ("index", "first", "next", "name", "days")},
                       "antaras": [{k: p[k] for k in ("lords", "start", "end", "days")} for p in m["antaras"]],
                       "sookshmas": [{k: p[k] for k in ("lords", "start", "end", "days")} for p in m["sookshmas"]],
                       "focus": f["focus"], "care": f["care"], "weights": f["weights"],
                       "focus_words": [HOUSE_GENERIC[h] for h in f["focus"]],
                       "focus_chips": [CHIP[h] for h in f["focus"]], "care_chips": [CHIP[h] for h in f["care"]],
                       "windows": wins, "paragraph": month_paragraph(m, f, wins), "paragraph_source": "template",
                       "i18n": {lang: _month_local(m, f, wins, lang) for lang in ("hi", "kn")}})
    lords = []
    for p in seg["antaras"]:
        hs = houses_for(chart, p["lord"])[0]
        lords.append({"lords": p["lords"], "lord": p["lord"], "start": p["start"], "end": p["end"],
                      "clip_start_jd": p["clip_start_jd"], "clip_end_jd": p["clip_end_jd"],
                      "houses": hs, "areas": [CHIP[h] for h in hs]})
    for x in summaries:
        x["i18n"] = {lang: _loc_event(x, lang) for lang in ("hi", "kn")}
    b = date.fromisoformat(seg["bounds"][-1])
    last = date.fromisoformat(seg["bounds"][-2])
    from . import i18n as L
    loc = {lang: {"period_words": L.tr(lang, "yr.period", a=L.month_year(start, lang), b=L.month_year(last, lang)),
                  "disclaimer": L.tr(lang, "disclaimer"), "method": L.tr(lang, "yr.method")} for lang in ("hi", "kn")}
    for p in lords:
        p["i18n"] = {lang: {"areas": [L.table(lang).CHIP[h] for h in p["houses"]]} for lang in ("hi", "kn")}
    return {"i18n": loc, "kind": "yearly", "start": start.isoformat(), "end": b.isoformat(),
            "period_words": f"{_mname(start)} to {_mname(last)}",
            "range_jd": [seg["start_jd"], seg["end_jd"]], "antaras": lords, "events": summaries,
            "months": months, "questions": questions(summaries, allow_sensitive, age), "disclaimer": DISCLAIMER,
            "method": ("Months in focus: the life areas signified in the birth chart by the antara and sookshma "
                       "lords running in that month. Timing windows: the rule engine's own primary and secondary "
                       "windows for each topic over these twelve months. Nothing here is a certainty.")}
