"""Muhurat finder (batch 2): ranked date-time windows for starting an event, for one client.

Deterministic, no LLM. Every rule is logged in RULES.md ("Batch 2", B2-M1 .. B2-M12). In short:

* event types map onto 8A rows (house groupings from the owner's protocol, ``events.ROWS``);
* natal promise first: the client's own chart is judged for the event (``analyze_event``); a NO /
  CONDITIONAL-negative verdict stops the search unless the caller explicitly proceeds (caution shown);
* the muhurat chart is the chart of the moment at the chosen place (planets, Placidus cusps and the
  significators of THAT moment, node agency applied as everywhere else);
* GATE: the lagna (1st cusp) sub lord of the moment signifies >= 1 favourable house and no unfavourable
  house of the event's grouping - checked at the window's start, middle and 30 s before its end;
* SCORE (0-12): lagna sub lord (2-3), event cusp sub lord (0-2), Moon's star lord (0-2) and sub lord (0-1)
  in the moment chart, the client's running dasha-bhukti-antara judged by the 9.4B checklist on the natal
  significators (STRONG 3, MODERATE 2, WEAK 0, BLOCKED -2), and one point when a ruling planet of the
  moment (LSRD, node substitution, retrograde excluded) is a running D/B/A lord (§9.7);
* the scan steps from one lagna sub boundary to the next (the 249-sub table), found by sampling the
  ascendant every 30 s and refining each crossing; candidates are re-checked and re-scored with the
  engine's own ``compute_chart`` before they are returned.
"""
from __future__ import annotations

import bisect
import math
import time as _time
from datetime import date, datetime, time, timedelta
from typing import Callable, Optional

import swisseph as swe

from kp import Settings, compute_chart
from kp.chart import WEEKDAY_LORDS, _sunrise
from kp.dasha import period_at
from kp.ephemeris import PLANETS as _SWE_PLANETS, PLANET_ORDER, ayanamsa, ephe_flag
from kp.extras import _rise_set, fortuna as _fortuna
from kp.subdivision import (DASHA_SEQUENCE, DASHA_YEARS, NAK_SPAN, SIGN_LORDS, SIGNS, SUB_TABLE_249, TOTAL_YEARS)
from kp.timeutil import datetime_from_jd, jd_from_datetime

from . import events as ev
from .common import NODES, chart_tz, houses_for
from .plain import MONTHS, meaning
from .verdict import classify, dba
from . import i18n as _L

# ------------------------------------------------------------------ event types (B2-M1)
TYPES = {
    "marriage": {"label": "Marriage ceremony", "row": "marriage", "natal": "marriage", "cusp": 7,
                 "ctx": "relationship", "noun": "the marriage"},
    "property": {"label": "House-warming or property registration", "row": "property_purchase",
                 "natal": "property_purchase", "cusp": 4, "ctx": "property", "noun": "the property matter"},
    "business": {"label": "Starting a business", "row": "business_start", "natal": "business_start", "cusp": 7,
                 "ctx": "career", "noun": "the new business"},
    "job": {"label": "Joining a new job", "row": "job_change", "natal": "job_change", "cusp": 10,
            "ctx": "career", "noun": "the new job"},
    "vehicle": {"label": "Taking delivery of a vehicle", "row": "vehicle_purchase", "natal": "vehicle_purchase",
                "cusp": 4, "ctx": "property", "noun": "the vehicle"},
    "travel": {"label": "Starting a journey abroad", "row": "foreign_travel", "natal": "foreign_travel", "cusp": 12,
               "ctx": "travel", "noun": "the journey"},
    "medical": {"label": "Planned medical procedure (judged for recovery)", "row": "recovery", "natal": None,
                "cusp": 11, "ctx": "health", "noun": "recovery",
                "note": "Judged with the Recovery grouping of 8A (1, 5, 9, 11 against 6, 8, 12) and the 11th cusp "
                        "(cure). Medical timing is the doctors' decision; emergencies never wait for a muhurat."},
}
MAX_DAYS = 90
MAX_SCORE = 12
STEP_DAYS = 30 / 86400.0                     # ascendant sampling step (30 s)
NOT_PROMISED = ("NO", "CONDITIONAL_NEGATIVE")
DBA_POINTS = {"STRONG": 3, "MODERATE": 2, "WEAK": 0, "BLOCKED": -2}
PER_DAY = 2                                  # at most two windows per calendar day in the list (B2-M9)
MIN_MINUTES = 3
LABEL_WORDS = {"Strong": "a strong window", "Good": "a good window", "Fair": "a fair window"}
SUB_STARTS = [float(r["start_arcsec"]) / 3600 for r in SUB_TABLE_249]


class MuhuratError(ValueError):
    pass


def types_catalog() -> list:
    out = []
    for k, t in TYPES.items():
        r = ev.ROWS[t["row"]]
        out.append({"id": k, "label": t["label"], "row": r.label, "cusp": t["cusp"], "favorable": list(r.favorable),
                    "unfavorable": list(r.unfavorable), "natal_event": t["natal"], "note": t.get("note", ""),
                    "i18n": _type_local(k, t)})
    return out


def _type_local(k: str, t: dict) -> dict:
    from . import i18n as L
    return {lang: {"label": L.table(lang).MUHURAT_TYPES[k][0],
                   "note": L.tr(lang, "mu.medical_note") if t.get("note") else ""} for lang in ("hi", "kn")}


# ------------------------------------------------------------------ fast moment frame (scan only)
def _sub_lord(lon: float) -> str:
    x = (lon % 360) * 3600.0
    nak = int(x // NAK_SPAN)
    idx = nak % 9
    pos = x - nak * NAK_SPAN
    for k in range(9):
        j = (idx + k) % 9
        length = NAK_SPAN * DASHA_YEARS[DASHA_SEQUENCE[j]] / TOTAL_YEARS
        if pos < length:
            return DASHA_SEQUENCE[j]
        pos -= length
    return DASHA_SEQUENCE[(idx + 8) % 9]


def _star_lord(lon: float) -> str:
    return DASHA_SEQUENCE[int((lon % 360) * 3600.0 // NAK_SPAN) % 9]


def _house(x: float, cs: list) -> int:
    for h in range(12):
        a, b = cs[h], cs[(h + 1) % 12]
        if (x - a) % 360 < (b - a) % 360:
            return h + 1
    return 12


_SPECIAL = {"Mars": (4, 7, 8), "Jupiter": (5, 7, 9), "Saturn": (3, 7, 10)}


class _Frame:
    """Planets, cusps and significators of a moment, in floats (mirrors kp.significators exactly; used only
    to find candidates - every returned window is re-checked with compute_chart)."""

    def __init__(self, jd: float, lat: float, lon: float, settings: Settings, flag: int):
        ayan = ayanamsa(jd, settings, flag)
        c, _ = swe.houses_ex(jd, lat, lon, b"P", flag & (swe.FLG_SWIEPH | swe.FLG_MOSEPH))
        c = list(c)[-12:] if len(c) >= 12 else list(c)
        self.cusps = [(x - ayan) % 360 for x in c]
        self.lon, self.speed = {}, {}
        node_id = swe.MEAN_NODE if settings.node == "mean" else swe.TRUE_NODE
        for name, pid in _SWE_PLANETS + [("Rahu", node_id)]:
            xx = swe.calc_ut(jd, pid, flag | swe.FLG_SPEED)[0]
            self.lon[name], self.speed[name] = (xx[0] - ayan) % 360, xx[3]
        self.lon["Ketu"], self.speed["Ketu"] = (self.lon["Rahu"] + 180) % 360, self.speed["Rahu"]
        self.house = {p: _house(self.lon[p], self.cusps) for p in PLANET_ORDER}
        self.owned = {p: [] for p in PLANET_ORDER}
        for i, x in enumerate(self.cusps):
            self.owned[SIGN_LORDS[int(x // 30) % 12]].append(i + 1)
        self.star = {p: _star_lord(self.lon[p]) for p in PLANET_ORDER}
        self.sign = {p: int(self.lon[p] // 30) % 12 for p in PLANET_ORDER}
        self.sig = {}
        for p in PLANET_ORDER:
            sl = self.star[p]
            hs = {self.house[sl], self.house[p], *self.owned[sl], *self.owned[p]}
            if p in NODES:
                lord = SIGN_LORDS[self.sign[p]]
                hs |= {self.house[lord], *self.owned[lord]}
            self.sig[p] = sorted(hs)
        self._eff = {}

    def houses(self, p: str) -> list:
        if p not in NODES:
            return self.sig[p]
        if p not in self._eff:                      # node agency (common.node_resolution): deciding agent merged
            s = self.sign[p]
            others = [q for q in PLANET_ORDER if q not in NODES]
            conj = sorted((abs((self.lon[q] - self.lon[p] + 180) % 360 - 180), q) for q in others if self.sign[q] == s)
            asp = [q for q in others if s in {(self.sign[q] + n - 1) % 12 for n in _SPECIAL.get(q, (7,))}]
            deciding = conj[0][1] if conj else (asp[0] if asp else self.star[p])
            self._eff[p] = sorted(set(self.sig[p]) | set(self.sig[deciding]))
        return self._eff[p]


def _state(houses, fav, unfav) -> str:
    f, u, _ = classify(houses, fav, unfav)
    return "clean" if f and not u else "mixed" if f else "none"


def score_parts(lagna_fav: int, event_state: str, moon_star_state: str, moon_sub_state: str,
                dba_code: str, rp_match: bool) -> list:
    """The deterministic score (B2-M6) as [(item, points)]."""
    return [("Lagna sub lord", 3 if lagna_fav >= 2 else 2),
            ("Event cusp sub lord", {"clean": 2, "mixed": 1, "none": 0}[event_state]),
            ("Moon's star lord", {"clean": 2, "mixed": 1, "none": 0}[moon_star_state]),
            ("Moon's sub lord", 1 if moon_sub_state == "clean" else 0),
            ("Running D-B-A (9.4B)", DBA_POINTS[dba_code]),
            ("Ruling planet = running D/B/A lord", 1 if rp_match else 0)]


def label_of(score: int, dba_code: str) -> str:
    """B2-M7: Strong >= 9 with a STRONG/MODERATE running period; Good >= 6 and not BLOCKED; else Fair."""
    if score >= 9 and dba_code in ("STRONG", "MODERATE"):
        return "Strong"
    if score >= 6 and dba_code != "BLOCKED":
        return "Good"
    return "Fair"


def _rp(L, S, R, D, node_sign_lords: dict, retro: set) -> tuple:
    """Ruling planets with node substitution (as rp.confirm) -> (final list, timing set)."""
    final = []
    for key, p in (("L", L), ("S", S), ("R", R), ("D", D)):
        node = next((n for n in NODES if node_sign_lords[n] == p), None)
        final.append({"key": key, "planet": node or p, "replaces": p if node else None})
    rp_set = list(dict.fromkeys(x["planet"] for x in final))
    return final, [p for p in rp_set if p not in retro]


# ------------------------------------------------------------------ natal side (client's chart)
class _Natal:
    def __init__(self, chart: dict, fav, unfav, cusp: int):
        self.chart, self.fav, self.unfav, self.cusp = chart, fav, unfav, cusp
        self.tz = chart_tz(chart)
        self._span, self._cache = None, {}

    def dba(self, jd: float) -> dict:
        if not (self._span and self._span[0] <= jd < self._span[1]):
            run = period_at(self.chart["dasha"], jd, 3, self.tz)
            if len(run) < 3:
                raise MuhuratError("the date range is outside this chart's dasha cycle")
            self._span = (run[2]["start_jd"], run[2]["end_jd"], tuple(x["lords"][-1] for x in run),
                          run[2]["start"], run[2]["end"])
        lords = self._span[2]
        if lords not in self._cache:
            hs = [houses_for(self.chart, p, self.fav, self.unfav)[0] for p in lords]
            r = dba(self.fav, self.unfav, (lords[0], hs[0]), (lords[1], hs[1]), (lords[2], hs[2]), self.cusp)
            self._cache[lords] = r
        return {"lords": list(lords), "code": self._cache[lords]["code"], "check": self._cache[lords],
                "start": self._span[3], "end": self._span[4]}


# ------------------------------------------------------------------ the scan
def _asc(jd, lat, lon, settings, flag) -> float:
    c, _ = swe.houses_ex(jd, lat, lon, b"P", flag & (swe.FLG_SWIEPH | swe.FLG_MOSEPH))
    c = list(c)
    return (c[-12] - ayanamsa(jd, settings, flag)) % 360


def _sub_index(x: float) -> int:
    return bisect.bisect_right(SUB_STARTS, x % 360) - 1


def lagna_segments(a_jd: float, b_jd: float, lat: float, lon: float, settings: Settings, flag: int) -> list:
    """[(start_jd, end_jd, sub_index)] covering [a_jd, b_jd): one per lagna sub (249 table)."""
    out, t, x = [], a_jd, _asc(a_jd, lat, lon, settings, flag)
    cur, seg_start = _sub_index(x), a_jd
    while t < b_jd:
        t2 = min(t + STEP_DAYS, b_jd)
        x2 = _asc(t2, lat, lon, settings, flag)
        i2 = _sub_index(x2)
        while i2 != cur:                                   # one or more boundaries crossed in (t, t2]
            nxt = (cur + 1) % len(SUB_STARTS)
            B = SUB_STARTS[nxt]
            span = (x2 - x) % 360 or 1e-9
            tb = t + (t2 - t) * min(1.0, ((B - x) % 360) / span)
            for _ in range(3):                             # secant refinement on the real ascendant
                err = ((B - _asc(tb, lat, lon, settings, flag) + 180) % 360) - 180
                tb += err / (span / (t2 - t))
            tb = min(max(tb, t), t2)
            out.append((seg_start, tb, cur))
            seg_start, cur = tb, nxt
        t, x = t2, x2
    out.append((seg_start, b_jd, cur))
    return [s for s in out if s[1] - s[0] > 1e-7]


def _fast_eval(jd, typ, grp, lat, lon, settings, flag, natal: _Natal, day_lord: str) -> Optional[dict]:
    fav, unfav = grp
    fr = _Frame(jd, lat, lon, settings, flag)
    csl = _sub_lord(fr.cusps[0])
    lh = fr.houses(csl)
    f, u, _ = classify(lh, fav, unfav)
    if not f or u:
        return None
    e_state = _state(fr.houses(_sub_lord(fr.cusps[typ["cusp"] - 1])), fav, unfav)
    ms = _state(fr.houses(fr.star["Moon"]), fav, unfav)
    mb = _state(fr.houses(_sub_lord(fr.lon["Moon"])), fav, unfav)
    d = natal.dba(jd)
    L, S, R = SIGN_LORDS[int(fr.cusps[0] // 30) % 12], fr.star["Moon"], SIGN_LORDS[fr.sign["Moon"]]
    retro = {p for p in PLANET_ORDER if p not in NODES and fr.speed[p] < 0}
    _, timing = _rp(L, S, R, day_lord, {n: SIGN_LORDS[fr.sign[n]] for n in NODES}, retro)
    match = bool(set(timing) & set(d["lords"]))
    parts = score_parts(len(f), e_state, ms, mb, d["code"], match)
    return {"score": sum(p for _, p in parts), "csl": csl}


def _exact(when: datetime, typ, grp, lat, lon, settings, natal: _Natal) -> dict:
    """Engine check of one moment (compute_chart at the place, whole seconds)."""
    fav, unfav = grp
    c = compute_chart("Muhurat", when.date().isoformat(), when.time().replace(microsecond=0).isoformat(),
                      lat, lon, when.tzinfo, settings)
    csl = c["cusps"][0]["sub_lord"]
    lh, _ = houses_for(c, csl, fav, unfav)
    f, u, _n = classify(lh, fav, unfav)
    ecusp = c["cusps"][typ["cusp"] - 1]
    eh, _ = houses_for(c, ecusp["sub_lord"], fav, unfav)
    moon = next(p for p in c["planets"] if p["planet"] == "Moon")
    msh, _ = houses_for(c, moon["star_lord"], fav, unfav)
    mbh, _ = houses_for(c, moon["sub_lord"], fav, unfav)
    rp = c["ruling_planets"]
    pls = {p["planet"]: p for p in c["planets"]}
    retro = {p for p, x in pls.items() if x["retrograde"] and p not in NODES}
    final, timing = _rp(rp["lagna_sign_lord"], rp["moon_star_lord"], rp["moon_sign_lord"], rp["day_lord"],
                        {n: pls[n]["sign_lord"] for n in NODES}, retro)
    d = natal.dba(jd_from_datetime(when))
    match = [p for p in timing if p in d["lords"]]
    fo = _fortuna(c)
    foh, _ = houses_for(c, fo["star_lord"], fav, unfav)
    return {"moment": when.isoformat(), "ok": bool(f) and not u, "csl": csl, "csl_houses": lh,
            "csl_favorable": f, "csl_unfavorable": u, "lagna_sign": c["cusps"][0]["sign"],
            "lagna_star_lord": c["cusps"][0]["star_lord"],
            "lagna_dms": c["cusps"][0]["longitude_dms"],
            "event_cusp": typ["cusp"], "event_csl": ecusp["sub_lord"], "event_csl_houses": eh,
            "event_state": _state(eh, fav, unfav),
            "moon": {"sign": moon["sign"], "nakshatra": moon["nakshatra"], "star_lord": moon["star_lord"],
                     "sub_lord": moon["sub_lord"], "star_houses": msh, "sub_houses": mbh,
                     "star_state": _state(msh, fav, unfav), "sub_state": _state(mbh, fav, unfav)},
            "rp": {"final": final, "timing_set": timing, "retrograde": sorted(retro), "day_lord": rp["day_lord"],
                   "weekday": rp["day"]["weekday"], "match": match},
            "dba": {"lords": d["lords"], "code": d["code"], "start": d["start"], "end": d["end"],
                    "lines": d["check"]["lines"][2:-1]},
            "fortuna": {"sign": fo["sign"], "nakshatra": fo["nakshatra"], "star_lord": fo["star_lord"],
                        "houses": foh, "supports": _state(foh, fav, unfav) == "clean"}}


def _hm(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def _date_words(d: date) -> str:
    return f"{('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')[d.weekday()]} " \
           f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def _join(xs: list) -> str:
    xs = list(dict.fromkeys(x for x in xs if x))
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""


def reason_of(typ: dict, mid: dict, label: str) -> str:
    """B2-M10: the window's reason in plain words (no house numbers, no planet names)."""
    ctx, fav = typ["ctx"], mid["csl_favorable"]
    unfav = ev.ROWS[typ["row"]].unfavorable
    themes = list(dict.fromkeys(meaning(h, ctx) for h in fav))
    s = [f"At this time the rising degree connects to {'; '.join(themes)}"
         + (f" — and to none of the factors that work against {typ['noun']}." if unfav else ".")]
    s.append({"clean": "The Moon's position supports it.", "mixed": "The Moon's position gives partial support.",
              "none": "The Moon's position is neutral for it."}[mid["moon"]["star_state"]])
    if mid["event_state"] == "clean":
        s.append("The house of the matter itself is well placed at this moment.")
    elif mid["event_state"] == "mixed":
        s.append("The house of the matter itself is partly supportive at this moment.")
    s.append({"STRONG": "Your own running period is a strong one for it.",
              "MODERATE": "Your own running period is reasonably supportive.",
              "WEAK": "Your own running period gives it only weak support.",
              "BLOCKED": "Your own running period works against it, so this time is less reliable for you "
                         "personally."}[mid["dba"]["code"]])
    if mid["rp"]["match"]:
        s.append("The planets ruling the moment also match your running period.")
    return " ".join(s)


def local_window(typ_id: str, typ: dict, mid: dict, w: dict, changes: bool, lang: str) -> dict:
    """Hindi / Kannada reason, date and label of a window (batch 3b)."""
    from . import i18n as L
    from .i18n.render import meaning as lmeaning
    T = L.table(lang)
    unfav = ev.ROWS[typ["row"]].unfavorable
    themes = "; ".join(dict.fromkeys(lmeaning(h, typ["ctx"], lang) for h in mid["csl_favorable"]))
    noun = T.MUHURAT_TYPES[typ_id][1]
    s = [L.tr(lang, "mu.rising_clean", themes=themes, noun=noun) if unfav
         else L.tr(lang, "mu.rising", themes=themes) + L.tr(lang, "mu.rising_end")]
    s.append(L.tr(lang, f"mu.moon.{mid['moon']['star_state']}"))
    if mid["event_state"] in ("clean", "mixed"):
        s.append(L.tr(lang, f"mu.event.{mid['event_state']}"))
    s.append(L.tr(lang, f"mu.dba.{mid['dba']['code']}"))
    if mid["rp"]["match"]:
        s.append(L.tr(lang, "mu.rp"))
    reason = " ".join(s) + (L.tr(lang, "mu.changes") if changes else "")
    dw = L.date_words(w["date"], lang)
    return {"reason": reason, "date_words": dw, "weekday": L.weekday(lang, date.fromisoformat(w["date"]).weekday()),
            "label_text": T.MUHURAT_LABEL[w["label"]], "label_words": T.MUHURAT_LABEL_WORDS[w["label"]],
            "in_words": L.tr(lang, "mu.in_words", date=dw, start=w["start_hm"], end=w["end_hm"])}


def technical_of(w: dict) -> list:
    m, st, en = w["checks"]["middle"], w["checks"]["start"], w["checks"]["end"]
    t = w.get("tiebreak", {})
    lines = [f"Lagna sub lord(s) through the window: {w['csl']} ({w.get('subs', 1)} lagna sub(s) merged); every check "
             "passed (sub lord signifies a favourable house and no unfavourable one): "
             + "; ".join(f"{x['point']} {x['time'][11:19]} {x['csl']} {x['houses']}" for x in w.get("checked_at", [])) + ".",
             f"Middle: lagna {m['lagna_sign']} {m['lagna_dms']}, star lord {m['lagna_star_lord']}, sub lord {m['csl']} "
             f"favourable {m['csl_favorable']}, unfavourable {m['csl_unfavorable'] or 'none'}.",
             f"{m['event_cusp']}th cusp sub lord at the middle {m['event_csl']}: houses {m['event_csl_houses']} "
             f"({m['event_state']}); through the window: {' → '.join(t.get('event_cusp_lords') or [m['event_csl']])} "
             f"({', '.join(t.get('event_states') or [m['event_state']])})"
             + (" — steady and clean." if t.get("event_steady_clean") else " — changes or is not clean throughout."),
             f"Moon in {m['moon']['sign']}, {m['moon']['nakshatra']}: star lord {m['moon']['star_lord']} "
             f"{m['moon']['star_houses']} ({m['moon']['star_state']}), sub lord {m['moon']['sub_lord']} "
             f"{m['moon']['sub_houses']} ({m['moon']['sub_state']}).",
             f"Client's running D-B-A {' – '.join(m['dba']['lords'])} (natal significators, 9.4B): {m['dba']['code']}.",
             f"Ruling planets of the moment: " + ", ".join(f"{x['key']} {x['planet']}" + (f" (for {x['replaces']})" if x['replaces'] else "")
                                                         for x in m["rp"]["final"])
             + (f"; retrograde {', '.join(m['rp']['retrograde'])}" if m["rp"]["retrograde"] else "")
             + (f"; match with running D/B/A: {', '.join(m['rp']['match'])}" if m["rp"]["match"] else "; no match with the running D/B/A"),
             f"Fortuna in {m['fortuna']['sign']}, {m['fortuna']['nakshatra']} (star lord {m['fortuna']['star_lord']}, houses "
             f"{m['fortuna']['houses']}{' — supports' if m['fortuna']['supports'] else ''}; tie-break only).",
             "Score (the weakest lagna sub of the window, each sub scored at its middle"
             + (f"; sub scores {w['sub_scores']}" if w.get("sub_scores") else "") + "): "
             + ", ".join(f"{k} {v:+d}" for k, v in w["breakdown"]) + f" = {w['score']} of {MAX_SCORE}.",
             f"Tie-breaks: lagna sub lord's favourable houses (fewest in the window) {t.get('lagna_favourable', '–')}, "
             f"event cusp steady and clean {'yes' if t.get('event_steady_clean') else 'no'}, Moon's sub lord clean "
             f"throughout {'yes' if t.get('moon_sub_clean') else 'no'}, Fortuna's star lord supports "
             f"{'yes' if t.get('fortuna_supports') else 'no'}."]
    return lines


def natal_check(chart: dict, typ: dict, anchor: date, allow_sensitive: bool = True) -> Optional[dict]:
    from .reading import analyze_event
    if not typ["natal"]:
        return None
    a = analyze_event(chart, typ["natal"], anchor=anchor, range_years=1.0, allow_sensitive=allow_sensitive)
    code = a["verdict"]["code"]
    from . import i18n as L
    loc = {lang: {"phrase": a["plain"]["i18n"][lang]["phrase"],
                  "caution": (L.tr(lang, "mu.caution_no") if code in NOT_PROMISED else
                              L.tr(lang, "mu.caution_weak") if code in ("CONDITIONAL_LEAN_NO", "CONDITIONAL_BALANCED")
                              else "")} for lang in ("hi", "kn") if lang in a["plain"].get("i18n", {})}
    return {"i18n": loc, "event_id": typ["natal"], "event": a["event"]["label"], "code": code, "label": a["verdict"]["label"],
            "phrase": a["plain"]["phrase"], "not_promised": code in NOT_PROMISED,
            "caution": ("The birth chart does not promise this event, so a good moment cannot create it. The windows "
                        "below only describe the quality of the moment; please weigh them with that in mind."
                        if code in NOT_PROMISED else
                        "The birth chart's own promise for this event is weak, so treat the windows below with care."
                        if code in ("CONDITIONAL_LEAN_NO", "CONDITIONAL_BALANCED") else "")}


def find(chart: dict, type_id: str, date_from: date, date_to: date, lat: float, lon: float, tz,
         settings: Optional[Settings] = None, *, exclude_night: bool = True, weekdays: Optional[list] = None,
         proceed: bool = False, limit: int = 10, place_label: str = "",
         progress: Optional[Callable[[float, str], None]] = None) -> dict:
    """Ranked muhurat windows for one client. tz = tzinfo of the place (local times are given in it)."""
    t0 = _time.monotonic()
    settings = settings or Settings()
    if type_id not in TYPES:
        raise MuhuratError(f"unknown muhurat type: {type_id!r}")
    if date_to < date_from:
        raise MuhuratError("the end date is before the start date")
    if (date_to - date_from).days + 1 > MAX_DAYS:
        raise MuhuratError(f"the date range may be at most {MAX_DAYS} days")
    wd = sorted({int(x) for x in (weekdays if weekdays is not None else range(7)) if 0 <= int(x) <= 6})
    if not wd:
        raise MuhuratError("choose at least one weekday")
    typ = TYPES[type_id]
    row = ev.ROWS[typ["row"]]
    grp = (list(row.favorable), list(row.unfavorable))
    base = {"kind": "muhurat", "type": {"id": type_id, **{k: typ[k] for k in ("label", "cusp", "noun")},
                                         "note": typ.get("note", ""), "row": row.label,
                                         "favorable": grp[0], "unfavorable": grp[1]},
            "range": {"from": date_from.isoformat(), "to": date_to.isoformat()},
            "place": {"label": place_label, "lat": lat, "lon": lon, "tz": str(getattr(tz, "key", tz))},
            "filters": {"exclude_night": exclude_night, "weekdays": wd}, "max_score": MAX_SCORE,
            "windows": [], "proceeded": bool(proceed)}
    natal = natal_check(chart, typ, date_from)
    base["natal"] = natal
    if natal and natal["not_promised"] and not proceed:
        return {**base, "status": "natal_no",
                "message": f"The birth chart's verdict for {natal['event']} is “{natal['phrase']}” "
                           f"({natal['label']}). Search anyway only if you accept that caution.",
                "i18n": {lang: {"message": _L.tr(lang, "mu.natal_no", phrase=x["phrase"])}
                         for lang, x in (natal.get("i18n") or {}).items()}}
    flag = ephe_flag(settings)
    nat = _Natal(chart, grp[0], grp[1], row.cusp_options[0][0])
    days = [date_from + timedelta(days=i) for i in range((date_to - date_from).days + 1)]
    runs, scanned, passing = [], 0, 0
    for i, d in enumerate(days):
        if progress:
            progress(0.6 * i / len(days), f"Scanning {d.isoformat()}")
        if d.weekday() not in wd:
            continue
        a = datetime.combine(d, time(0, 0)).replace(tzinfo=tz)
        b = datetime.combine(d + timedelta(days=1), time(0, 0)).replace(tzinfo=tz)
        a_jd, b_jd = jd_from_datetime(a), jd_from_datetime(b)
        if exclude_night:
            sr, ss = _rise_set(d, tz, lat, lon, flag)
            if sr is None or ss is None or ss <= sr:
                continue
            a_jd, b_jd = max(a_jd, sr), min(b_jd, ss)
        sr_rp = _sunrise(d, tz, lat, lon, flag)            # day lord: sunrise-to-sunrise weekday (engine RP rule)
        cur = []
        for s_jd, e_jd, idx in lagna_segments(a_jd, b_jd, lat, lon, settings, flag):
            scanned += 1
            mid = (s_jd + e_jd) / 2
            wdx = d.weekday() if (sr_rp is None or mid >= sr_rp) else (d.weekday() - 1) % 7
            r = _fast_eval(mid, typ, grp, lat, lon, settings, flag, nat, WEEKDAY_LORDS[wdx])
            if r:                                          # B2-M13: consecutive passing lagna subs form one run
                passing += 1
                cur.append((s_jd, e_jd, r["score"], r["csl"]))
            elif cur:
                runs.append((d, cur))
                cur = []
        if cur:
            runs.append((d, cur))
    runs = [(d, segs) for d, segs in runs if (segs[-1][1] - segs[0][0]) * 1440 >= MIN_MINUTES + 0.5]
    if progress:
        progress(0.62, "Checking the windows with the full engine")
    by_day: dict = {}
    for d, segs in runs:
        by_day.setdefault(d, []).append(segs)
    verified, cache = [], {}
    for k, (d, lst) in enumerate(sorted(by_day.items())):
        if progress and k % 3 == 0:
            progress(0.62 + 0.36 * k / max(1, len(by_day)), f"Checking {d.isoformat()}")
        lst.sort(key=lambda s: (-min(x[2] for x in s), -(s[-1][1] - s[0][0]), s[0][0]))
        got = []
        for segs in lst[:4]:
            got += _verify_run(segs, typ, grp, lat, lon, tz, settings, nat, cache)
            if len(got) >= PER_DAY + 1:
                break
        verified += got
    verified.sort(key=lambda w: (_strength_key(w), w["start"]))
    keys = []
    for w in verified:
        if _strength_key(w) not in keys:
            keys.append(_strength_key(w))
        w["tier"] = keys.index(_strength_key(w)) + 1
    tier_n = {}
    for w in verified:
        tier_n[w["tier"]] = tier_n.get(w["tier"], 0) + 1
    final, per_day = [], {}
    for w in verified:                                     # best first, at most two per day
        if per_day.get(w["date"], 0) >= PER_DAY:
            continue
        per_day[w["date"]] = per_day.get(w["date"], 0) + 1
        final.append(w)
        if len(final) >= limit:
            break
    best_day = {}
    for w in verified:                                     # best window of each day (B2-M15)
        if w["date"] not in best_day:
            best_day[w["date"]] = w
    per_day_list = [best_day[k] for k in sorted(best_day)]
    for w in verified:
        w["equal_count"] = tier_n[w["tier"]]
    for i, w in enumerate(final, 1):
        w["rank"] = i
    mins = sorted(w["minutes"] for w in per_day_list) or [0]
    if progress:
        progress(1.0, "Done")
    return {**base, "status": "ok", "windows": final, "per_day": per_day_list, "candidates": passing,
            "runs": len(runs), "segments": scanned, "seconds": round(_time.monotonic() - t0, 2),
            "median_minutes": mins[len(mins) // 2],
            "message": (f"{len(final)} window(s) found." if final else
                        "No moment in this range passes the main test (the rising sub lord must connect to the "
                        "event's supporting houses and to none of the opposing ones). Try a longer range or "
                        "allow more weekdays.")}


def _strength_key(w: dict) -> tuple:
    """B2-M14: strength order (smaller = stronger). Windows with the same key are 'equally strong'; within them
    the list is in date order - length is shown but does not rank."""
    t = w["tiebreak"]
    return (-w["score"], -t["lagna_favourable"], not t["event_steady_clean"], not t["moon_sub_clean"],
            not t["fortuna_supports"])


def _dt(jd: float, tz) -> datetime:
    return datetime_from_jd(jd, tz).replace(microsecond=0)


def _verify_run(segs, typ, grp, lat, lon, tz, settings, nat, cache, depth: int = 0) -> list:
    """B2-M13: a run of consecutive passing lagna subs, rounded inwards to whole minutes, checked with
    compute_chart at its start, 30 s either side of every internal sub boundary, the middle of every sub, the
    middle of the window and 30 s before its end. A failing check inside the run drops that sub and the two
    sides are checked on their own; at the outer ends one minute is given back first."""
    if not segs or depth > 6:
        return []

    def ex(dt):
        if dt not in cache:
            cache[dt] = _exact(dt, typ, grp, lat, lon, settings, nat)
        return cache[dt]

    st = (_dt(segs[0][0], tz) + timedelta(seconds=59)).replace(second=0)
    en = _dt(segs[-1][1], tz).replace(second=0)
    if not ex(st)["ok"]:
        st += timedelta(minutes=1)
    if not ex(en - timedelta(seconds=30))["ok"]:
        en -= timedelta(minutes=1)
    if (en - st).total_seconds() < MIN_MINUTES * 60:
        return []
    pts = [("start", st, 0), ("end", en - timedelta(seconds=30), len(segs) - 1),
           ("middle", st + timedelta(seconds=int((en - st).total_seconds() // 2)), None)]
    for k in range(len(segs)):
        a, b = max(_dt(segs[k][0], tz), st), min(_dt(segs[k][1], tz), en)
        if b > a:
            pts.append((f"sub {k + 1} middle", a + (b - a) / 2, k))
        if k:
            bd = _dt(segs[k][0], tz)
            pts += [(f"boundary {k} −30 s", bd - timedelta(seconds=30), k - 1),
                    (f"boundary {k} +30 s", bd + timedelta(seconds=30), k)]
    pts = [(n, t.replace(microsecond=0), k) for n, t, k in pts if st <= t.replace(microsecond=0) < en]
    for name, t, k in pts:
        if not ex(t)["ok"]:
            if name == "start":
                return _verify_run(segs[1:], typ, grp, lat, lon, tz, settings, nat, cache, depth + 1)
            if name == "end":
                return _verify_run(segs[:-1], typ, grp, lat, lon, tz, settings, nat, cache, depth + 1)
            if k is None:                                  # the window's middle: find its sub
                tj = jd_from_datetime(t)
                k = next((i for i, s in enumerate(segs) if s[0] <= tj < s[1]), 0)
            return (_verify_run(segs[:k], typ, grp, lat, lon, tz, settings, nat, cache, depth + 1)
                    + _verify_run(segs[k + 1:], typ, grp, lat, lon, tz, settings, nat, cache, depth + 1))
    # score: each sub at its middle; the window is as strong as its weakest sub
    sub_scores = []
    for name, t, k in pts:
        if name.endswith("middle") and k is not None:
            m = ex(t)
            parts = score_parts(len(m["csl_favorable"]), m["event_state"], m["moon"]["star_state"],
                                m["moon"]["sub_state"], m["dba"]["code"], bool(m["rp"]["match"]))
            sub_scores.append((sum(p for _, p in parts), parts, m, t))
    if not sub_scores:
        return []
    score, parts, weakest, _ = min(sub_scores, key=lambda x: x[0])
    mid = ex([t for n, t, _ in pts if n == "middle"][0])
    allp = [ex(t) for _, t, _ in sorted(pts, key=lambda x: x[1])]
    ecsl = list(dict.fromkeys(p["event_csl"] for p in allp))
    estates = {p["event_state"] for p in allp}
    label = label_of(score, weakest["dba"]["code"])
    dd = st.date()
    csls = list(dict.fromkeys(p["csl"] for p in allp))
    w = {"date": dd.isoformat(), "date_words": _date_words(dd), "weekday": dd.strftime("%A"),
         "start": st.isoformat(), "end": en.isoformat(), "start_hm": _hm(st), "end_hm": _hm(en),
         "minutes": int((en - st).total_seconds() // 60), "subs": len(segs), "score": score, "label": label,
         "label_words": LABEL_WORDS[label], "breakdown": parts, "csl": " → ".join(csls), "csls": csls,
         "sub_scores": [s for s, *_ in sub_scores],
         "tiebreak": {"lagna_favourable": min(len(p["csl_favorable"]) for p in allp),
                      "event_steady_clean": len(ecsl) == 1 and estates == {"clean"},
                      "event_cusp_lords": ecsl, "event_states": sorted(estates),
                      "moon_sub_clean": all(p["moon"]["sub_state"] == "clean" for p in allp),
                      "fortuna_supports": bool(mid["fortuna"]["supports"])},
         "checks": {"start": allp[0], "middle": mid, "end": allp[-1], "weakest": weakest},
         "checked_at": [{"point": n, "time": t.isoformat(), "csl": ex(t)["csl"], "houses": ex(t)["csl_houses"]}
                        for n, t, _ in sorted(pts, key=lambda x: x[1])]}
    w["in_words"] = f"{w['date_words']}, begin between {w['start_hm']} and {w['end_hm']}"
    w["reason"] = reason_of(typ, weakest, label)
    changes = not w["tiebreak"]["event_steady_clean"] and (len(ecsl) > 1 or len(estates) > 1)
    if not w["tiebreak"]["event_steady_clean"]:
        w["reason"] += (" The house of the matter changes its quality during this window, so its first part and "
                        "its last part are not equally supported." if len(ecsl) > 1 or len(estates) > 1 else "")
    tid = next(k for k, t in TYPES.items() if t is typ)
    w["i18n"] = {lang: local_window(tid, typ, weakest, w, changes, lang) for lang in ("hi", "kn")}
    w["technical"] = technical_of(w)
    return [w]
