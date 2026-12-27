"""'Today for you' (batch 2): which life areas a given day brings into focus for one client.

Deterministic, no LLM. Inputs are the engine's own numbers: the natal significators of THIS client
(``houses_for``, node agency applied), the running dasha-bhukti-antara-sookshma at the moment, the Moon's
transit star lord and sub lord at the moment, and the ruling planets of the moment at the chosen place.

Rule (RULES.md "Batch 2", B2-T1 .. B2-T8):
  * four sources: the Moon's transit star lord and sub lord (the day), the running antara and sookshma
    lords (the person's period); each source contributes the natal houses it signifies;
  * a house is "active" when a Moon source AND a period source both signify it (agreement);
  * active houses 8 and 12 are the "take care with" areas, the rest the "good for" areas, ranked by how
    many of the four sources signify them, then by house number;
  * ruling planets of the moment (LSRD, node substitution, retrograde RP not used for timing, §9.7) that
    are running D / B / A lords confirm the period (CONFIRMS / CAUTION, as gap-fill G19); a sookshma match
    is listed too.
The wording uses only the everyday 12-house glossary (plain.HOUSE_GENERIC) and fixed phrases derived from
it. Nothing here predicts an event; the note speaks of the day's tendencies.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Optional

from kp import Settings
from kp.dasha import period_at
from kp.timeutil import jd_from_datetime
from kp.transit import positions as transit_positions

from . import followups as FU
from .common import chart_tz, houses_for
from .plain import HOUSE_GENERIC, MONTHS
from .rp import confirm as rp_confirm, ruling_at

CARE = (8, 12)                    # active houses read as "take care with" (B2-T3)
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SOURCES = (("moon_star", "Moon's star lord"), ("moon_sub", "Moon's sub lord"),
           ("antara", "Antara lord"), ("sookshma", "Sookshma lord"))

# short chip labels and everyday phrases, all restating plain.HOUSE_GENERIC (owner may edit the words)
CHIP = {1: "Own efforts", 2: "Money & family", 3: "Communication & short trips", 4: "Home & peace of mind",
        5: "Creativity & children", 6: "Work & service", 7: "Partners & dealings", 8: "Sudden changes",
        9: "Good fortune & long journeys", 10: "Career & status", 11: "Gains & wishes", 12: "Expenses & distant places"}
GOOD_FOR = {1: "taking your own initiative", 2: "money matters and family time", 3: "calls, messages and short trips",
            4: "home matters and quiet time", 5: "creative work and children", 6: "steady work and service",
            7: "meetings and partnerships", 9: "learning and long-range plans", 10: "work that shows and responsibility",
            11: "pursuing a wish and seeing friends"}
CARE_PHRASE = {8: "sudden changes — leave some slack in your plans",
               12: "spending — keep an eye on expenses and on tiring commitments"}
# a follow-up question per house (an event id of followups.Q); 8 and 1 both lead to the health question
TOPIC_FOR_HOUSE = {1: "health_good", 2: "wealth", 3: "job_change", 4: "property_purchase", 5: "love_relationship",
                   6: "career", 7: "marriage", 8: "health_good", 9: "foreign_travel", 10: "promotion",
                   11: "salary_increase", 12: "foreign_travel"}
QUESTION_FILL = ["general_reading", "career", "wealth"]

RP_LINE = ("The planets ruling this moment echo your running period, so these tendencies are a little more "
           "marked today.")
MODEST_LINE = "Treat these as the day's tendencies rather than fixed events."
QUIET_1 = "Today no single area of life stands out strongly."
QUIET_2 = "It is a day for ordinary routines at your own pace."


def _date_words(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]} {d.year}"


def _join(xs: list) -> str:
    xs = [x for x in xs if x]
    if len(xs) <= 1:
        return "".join(xs)
    return ", ".join(xs[:-1]) + " and " + xs[-1]


def _moon(jd: float, settings: Settings, natal_cusps: list) -> dict:
    row = next(p for p in transit_positions(jd, settings, natal_cusps) if p["planet"] == "Moon")
    return {k: row.get(k) for k in ("longitude", "longitude_dms", "sign", "sign_lord", "nakshatra", "pada",
                                    "star_lord", "sub_lord", "natal_house")}


def focus_of(chart: dict, lords: dict) -> dict:
    """lords = {moon_star, moon_sub, antara, sookshma} -> houses per source, counts, active / focus / care."""
    hs = {k: (houses_for(chart, p)[0] if p else []) for k, p in lords.items()}
    count = {h: sum(1 for k in hs if h in hs[k]) for h in range(1, 13)}
    moon = set(hs["moon_star"]) | set(hs["moon_sub"])
    period = set(hs["antara"]) | set(hs["sookshma"])
    agree = moon & period
    basis = "agreement"
    active = set(agree)
    if not active:                                   # B2-T2: no agreement -> the most-signified houses, if >= 2
        top = max(count.values())
        if top >= 2:
            active, basis = {h for h, c in count.items() if c == top}, "no agreement; most-signified houses"
        else:
            basis = "no agreement"
    # rank: number of sources, then the finer levels first (Moon sub lord, sookshma, Moon star lord), then house
    rank = lambda xs: sorted(xs, key=lambda h: (-count[h], h not in hs["moon_sub"], h not in hs["sookshma"],
                                                 h not in hs["moon_star"], h))
    return {"houses": hs, "count": count, "moon_houses": sorted(moon), "period_houses": sorted(period),
            "agree": sorted(agree), "active": rank(active), "basis": basis,
            "focus": rank(active - set(CARE)), "care": rank(active & set(CARE)),
            # B2-T5: chip fill - houses signified by two or more of the four sources, outside the active set
            "extra": rank({h for h, c in count.items() if c >= 2} - active - set(CARE))}


def chips_of(f: dict) -> list:
    """Three small chips: up to three 'good for' areas, one of them replaced by a 'take care with' area."""
    care = f["care"][:1]
    good = (f["focus"] + f.get("extra", []))[:3 - len(care)]
    return ([{"kind": "good", "house": h, "label": CHIP[h], "text": f"Good for: {CHIP[h].lower()}"} for h in good]
            + [{"kind": "care", "house": h, "label": CHIP[h], "text": f"Take care with: {CHIP[h].lower()}"}
               for h in care])


def note_of(f: dict, rp_confirms: bool) -> list:
    """The 2-3 sentence note (B2-T4)."""
    focus, care = f["focus"], f["care"]
    if not focus and not care:
        return [QUIET_1, QUIET_2, RP_LINE if rp_confirms else MODEST_LINE]
    out = []
    if focus:
        out.append(f"Today the focus falls on {HOUSE_GENERIC[focus[0]]}." if len(focus) == 1 else
                   f"Today the focus falls on {HOUSE_GENERIC[focus[0]]}, and on {HOUSE_GENERIC[focus[1]]}.")
        good = GOOD_FOR[focus[0]] + (f", and for {GOOD_FOR[focus[1]]}" if len(focus) > 1 else "")
        out.append(f"A good day for {good}; go gently with {CARE_PHRASE[care[0]]}." if care else
                   f"A good day for {good}, with nothing in particular calling for extra caution.")
    else:
        out.append(f"Today asks for a little care with {HOUSE_GENERIC[care[0]]}.")
        out.append(f"Go gently with {CARE_PHRASE[care[0]]}.")
    out.append(RP_LINE if rp_confirms else MODEST_LINE)
    return out


def local_day(f: dict, rp_confirms: bool, d: date, lang: str) -> dict:
    """Hindi / Kannada note, chips and date (batch 3b; tables in kp_rules/i18n/hi.py, kn.py)."""
    from . import i18n as L
    T = L.table(lang)
    hg = lambda h: T.HOUSE_GENERIC[h]
    focus, care = f["focus"], f["care"]
    last = L.tr(lang, "dy.rp" if rp_confirms else "dy.modest")
    if not focus and not care:
        note = [L.tr(lang, "dy.quiet1"), L.tr(lang, "dy.quiet2"), last]
    else:
        note = []
        if focus:
            note.append(L.tr(lang, "dy.focus1", a=hg(focus[0])) if len(focus) == 1 else
                        L.tr(lang, "dy.focus2", a=hg(focus[0]), b=hg(focus[1])))
            good = (L.tr(lang, "dy.good_two", a=T.GOOD_FOR[focus[0]], b=T.GOOD_FOR[focus[1]]) if len(focus) > 1
                    else L.tr(lang, "dy.good_one", a=T.GOOD_FOR[focus[0]]))
            note.append(L.tr(lang, "dy.good_care", good=good, care=T.CARE_PHRASE[care[0]]) if care else
                        L.tr(lang, "dy.good_only", good=good))
        else:
            note.append(L.tr(lang, "dy.care_only1", a=hg(care[0])))
            note.append(L.tr(lang, "dy.care_only2", care=T.CARE_PHRASE[care[0]]))
        note.append(last)
    chips = []
    for c in chips_of(f):
        lab = T.CHIP[c["house"]]
        chips.append({**c, "label": lab, "text": L.tr(lang, "dy.chip_good" if c["kind"] == "good" else "dy.chip_care",
                                                       c=lab)})
    return {"note": " ".join(note), "note_sentences": note, "chips": chips, "date_words": L.date_words(d, lang),
            "focus_words": [hg(h) for h in focus], "care_words": [hg(h) for h in care],
            "disclaimer": L.tr(lang, "dy.disclaimer")}


def questions_of(f: dict, age: Optional[float] = None) -> list:
    """Three questions from the active areas, filtered for the client's life stage (B2-A3)."""
    topics = []
    for h in f["focus"] + f["care"]:
        t = TOPIC_FOR_HOUSE[h]
        if t not in topics:
            topics.append(t)
    topics = FU.age_filter(topics + [t for t in QUESTION_FILL if t not in topics], age)
    return [FU.entry(t) for t in topics[:3]]


def _periods(chart: dict, jd: float) -> list:
    tz = chart_tz(chart)
    return [{"level": p["level"], "name": ("Mahadasha", "Bhukti", "Antara", "Sookshma")[p["level"] - 1],
             "lord": p["lords"][-1], "lords": p["lords"], "start": p["start"], "end": p["end"]}
            for p in period_at(chart["dasha"], jd, 4, tz)]


def _lords_at(chart: dict, jd: float, settings: Settings) -> tuple:
    per = _periods(chart, jd)
    moon = _moon(jd, settings, [c["longitude"] for c in chart["cusps"]])
    an = per[2]["lord"] if len(per) > 2 else None
    sk = per[3]["lord"] if len(per) > 3 else None
    return per, moon, {"moon_star": moon["star_lord"], "moon_sub": moon["sub_lord"], "antara": an, "sookshma": sk}


def day_focus(chart: dict, when: datetime, settings: Settings) -> dict:
    """Light version for the week strip: the top area of the day (no ruling planets)."""
    jd = jd_from_datetime(when)
    per, moon, lords = _lords_at(chart, jd, settings)
    f = focus_of(chart, lords)
    top = f["focus"][0] if f["focus"] else (f["care"][0] if f["care"] else None)
    d = when.date()
    return {"date": d.isoformat(), "weekday": WEEKDAYS[d.weekday()][:3], "date_words": _date_words(d),
            "top_house": top, "top_label": CHIP[top] if top else "Quiet day",
            "top_kind": None if top is None else ("care" if top in CARE else "good"),
            "care": bool(f["care"]), "moon_star": moon["star_lord"], "moon_sub": moon["sub_lord"],
            "antara": lords["antara"], "sookshma": lords["sookshma"], "active": f["active"],
            "i18n": {lang: _week_local(d, top, lang) for lang in ("hi", "kn")}}


def _week_local(d: date, top: Optional[int], lang: str) -> dict:
    from . import i18n as L
    return {"weekday": L.weekday(lang, d.weekday()), "date_words": L.date_words(d, lang),
            "top_label": L.table(lang).CHIP[top] if top else L.tr(lang, "dy.quiet_day")}


def today_reading(chart: dict, when: datetime, lat: float, lon: float, settings: Optional[Settings] = None,
                  label: str = "", age: Optional[float] = None) -> dict:
    """The full 'Today for you' reading for an aware local datetime at a place (lat, lon)."""
    settings = settings or Settings()
    jd = jd_from_datetime(when)
    per, moon, lords = _lords_at(chart, jd, settings)
    f = focus_of(chart, lords)
    rp = ruling_at(when.replace(tzinfo=None), lat, lon, when.tzinfo, settings, label)
    dba = [p["lord"] for p in per[:3]]
    conf = rp_confirm(rp, [], {"lords": dba} if len(dba) == 3 else None)
    timing_set = [p for p in conf["rp_set"] if p not in conf["retrograde_rp"]]
    matches = [{"level": p["name"], "lord": p["lord"]} for p in per if p["lord"] in timing_set]
    confirms = conf["status"] == "CONFIRMS"
    note = note_of(f, confirms)
    d = when.date()
    return {
        "kind": "today", "date": d.isoformat(), "date_words": _date_words(d), "moment": when.isoformat(),
        "place": {"label": label, "lat": lat, "lon": lon},
        "periods": per, "day_lord": rp["D"], "weekday": rp["day"]["weekday"],
        "before_sunrise": bool(rp["day"].get("before_sunrise")),
        "moon": moon, "lords": lords,
        "sources": [{"key": k, "name": n, "planet": lords[k], "houses": f["houses"][k]} for k, n in SOURCES],
        "count": f["count"], "agree": f["agree"], "active": f["active"], "basis": f["basis"],
        "focus": f["focus"], "care": f["care"],
        "focus_words": [HOUSE_GENERIC[h] for h in f["focus"]], "care_words": [HOUSE_GENERIC[h] for h in f["care"]],
        "ruling_planets": {"L": rp["L"], "S": rp["S"], "R": rp["R"], "D": rp["D"], "final": conf["rp"],
                           "rp_set": conf["rp_set"], "substitutions": conf["substitutions"],
                           "retrograde": conf["retrograde_rp"], "status": conf["status"],
                           "line": conf["timing_line"], "matches": matches},
        "rp_confirms": confirms,
        "note": " ".join(note), "note_sentences": note, "chips": chips_of(f), "questions": questions_of(f, age), "age": age,
        "disclaimer": ("The day's tendencies from the KP rules for this chart — not a forecast of events, and never "
                       "a substitute for your own judgment."),
        "i18n": {lang: local_day(f, confirms, d, lang) for lang in ("hi", "kn")},
    }


def week(chart: dict, start: datetime, settings: Optional[Settings] = None, days: int = 7) -> list:
    """The week strip: `days` days from `start`, each at the same local clock time (B2-T6)."""
    settings = settings or Settings()
    out = []
    for i in range(days):
        d = start.date() + timedelta(days=i)
        when = datetime.combine(d, start.timetz().replace(tzinfo=None)).replace(tzinfo=start.tzinfo)
        out.append(day_focus(chart, when, settings))
    return out


def default_moment(d: Optional[date], t: Optional[time], tz, now: Optional[datetime] = None) -> datetime:
    """B2-T6: the given date and time; no time -> now for today, else 12:00 local; no date -> now."""
    now = (now or datetime.now(tz)).astimezone(tz).replace(microsecond=0)
    if d is None:
        d = now.date()
    if t is None:
        return now if d == now.date() else datetime.combine(d, time(12, 0)).replace(tzinfo=tz)
    return datetime.combine(d, t).replace(tzinfo=tz)
