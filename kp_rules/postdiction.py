"""Postdiction / verification mode (protocol output-format §4, "11A").

"X happened on [date] - does the chart show it?" The standard procedure runs blind (promise test
from the CSL chain; the D-B-A running on that date with the 9.4B checklist; Sookshma on that date);
only then is the known outcome compared: MATCH / PARTIAL MATCH / MISMATCH. On MISMATCH the possible
causes are listed and nothing is retro-fitted. Postdiction never modifies any rule.
"""
from __future__ import annotations

from datetime import date, datetime, time
from typing import Optional

from kp.dasha import expand, period_at
from kp.timeutil import jd_from_datetime

from .common import chart_tz, houses_for, iso_date, ordinal
from .timing import QUALIFYING, assess
from .verdict import classify

RESULTS = ("MATCH", "PARTIAL MATCH", "MISMATCH")


def postdict(chart: dict, analysis: dict, event_date: date, precision: str = "day") -> dict:
    """`analysis` = analyze_event(...) for the same chart / event (its promise part is used; it was
    computed without reference to the outcome). event_date = the date the event happened."""
    tz = chart_tz(chart)
    jd = jd_from_datetime(datetime.combine(event_date, time(12, 0)).replace(tzinfo=tz))   # local noon
    mds = chart["dasha"]["mahadashas"]
    e, v = analysis["event"], analysis["verdict"]
    fav, unfav = e["favorable"], e["unfavorable"]
    base = {"event_date": event_date.isoformat(), "precision": precision, "event": e["label"],
            "checked_at": "local noon of the event date", "promise": v["label"], "promise_code": v["code"]}
    if not (mds[0]["start_jd"] <= jd < mds[-1]["end_jd"]):
        return {**base, "result": "MISMATCH", "dba": None, "sookshma": None,
                "reasons": ["The event date is outside the dasha coverage."], "causes": [], "nearest": None}
    run = period_at(chart["dasha"], jd, 4, tz)
    an = run[2]
    p = assess(chart, an["lords"], an["start_jd"], an["end_jd"], fav, unfav, e["cusp"], tz)
    s = run[3]
    s_lord = s["lords"][-1]
    s_houses, _ = houses_for(chart, s_lord, fav, unfav)
    s_fav, s_unfav, _ = classify(s_houses, fav, unfav)
    dba_code = p["dba"]["code"]
    timing_ok = v["timing_allowed"]
    dba_ok = dba_code in QUALIFYING
    reasons = [f"Promise (CSL {analysis['chain']['csl']}, {ordinal(e['cusp'])} cusp): {v['label']}.",
               f"D-B-A on {event_date.isoformat()}: {' – '.join(p['lords'])} → 9.4B {dba_code} "
               f"(Antara {iso_date(p['start'])} to {iso_date(p['end'])}).",
               f"Sookshma on that date: {s_lord} → houses {s_houses}; Team A {s_fav or 'none'}"
               + (f", Team B {s_unfav}" if s_unfav else "") + "."]
    if timing_ok and dba_ok and s_fav:
        result = "MATCH"
        reasons.append("Promise allows the event and the D-B-A running on the date qualifies (STRONG/MODERATE) "
                       "with a favorable Sookshma lord.")
    elif v["code"] in ("NO", "CONDITIONAL_NEGATIVE") or dba_code == "BLOCKED":
        result = "MISMATCH"
        reasons.append("The CSL denies the event" if v["code"] in ("NO", "CONDITIONAL_NEGATIVE") else
                       "The Antara lord running on the date signifies primarily unfavorable houses (BLOCKED).")
    elif dba_ok or (timing_ok and dba_code == "WEAK"):
        result = "PARTIAL MATCH"
        why = []
        if not timing_ok:
            why.append(f"the promise is only {v['label']}")
        if not dba_ok:
            why.append("the D-B-A on the date is only WEAK")
        if dba_ok and not s_fav:
            why.append(f"the Sookshma lord {s_lord} signifies no Team A house")
        reasons.append("Partial: " + "; ".join(why) + ".")
    else:
        result = "MISMATCH"
        reasons.append(f"The promise ({v['label']}) does not allow timing and the D-B-A on the date is {dba_code}.")
    causes = []
    if result != "MATCH":
        causes = ["Data error — birth time / place (a few minutes move the cusp sub lords) or the event date itself.",
                  f"Cusp selection — the event may belong to a supporting cusp or another 8A row "
                  f"(primary cusp used: {ordinal(e['cusp'])}, {e['cusp_source']}).",
                  "Rule limitation — the protocol's grouping / 9.4B thresholds may not capture this case."]
    # nearest qualifying Antara to the date (information only; never changes the result)
    nearest = None
    for md in mds:
        if md["end_jd"] < jd - 3 * 365 or md["start_jd"] > jd + 3 * 365:
            continue
        for bh in md["antardashas"]:
            if bh["end_jd"] < jd - 3 * 365 or bh["start_jd"] > jd + 3 * 365:
                continue
            for x in expand(bh, tz):
                q = assess(chart, x["lords"], x["start_jd"], x["end_jd"], fav, unfav, e["cusp"], tz)
                if q["dba"]["code"] in QUALIFYING:
                    dist = 0 if x["start_jd"] <= jd < x["end_jd"] else min(abs(x["start_jd"] - jd), abs(x["end_jd"] - jd))
                    if nearest is None or dist < nearest["days_away"]:
                        nearest = {"lords": x["lords"], "start": iso_date(x["start"]), "end": iso_date(x["end"]),
                                   "dba": q["dba"]["code"], "days_away": round(dist)}
    line = f"POSTDICTION: {result} — {e['label']} on {event_date.isoformat()}"
    return {**base, "result": result, "line": line,
            "dba": {"lords": p["lords"], "start": p["start"], "end": p["end"], "code": dba_code,
                    "rows": p["dba"]["rows"], "coverage": p["dba"]["coverage"], "missing": p["dba"]["missing"],
                    "unfavorable_activated": p["dba"]["unfavorable_activated"], "nodes": p["nodes"]},
            "sookshma": {"lord": s_lord, "start": s["start"], "end": s["end"], "houses": s_houses,
                         "favorable": s_fav, "unfavorable": s_unfav},
            "reasons": reasons, "causes": causes, "nearest": nearest,
            "note": "Computed blind: promise and D-B-A were evaluated by the standard rules before comparing with "
                    "the known outcome; postdiction never modifies the rules."}


def render_postdiction(pd: dict) -> list[str]:
    L = ["=" * 64, "POSTDICTION / VERIFICATION (11A)", "=" * 64, pd.get("line") or f"POSTDICTION: {pd['result']}"]
    if pd.get("precision") and pd["precision"] != "day":
        L.append(f"(date given to the {pd['precision']}; checked on {pd['event_date']})")
    L += [f"  {x}" for x in pd["reasons"]]
    if pd.get("dba"):
        for r in pd["dba"]["rows"]:
            L.append(f"    {r['level']} = {r['planet']} -> houses {r['houses']} -> {r['status']}")
    if pd.get("nearest"):
        n = pd["nearest"]
        L.append(f"  Nearest qualifying D-B-A (information only): {' – '.join(n['lords'])} {n['start']} to {n['end']} "
                 f"({n['dba']}, {n['days_away']} days from the event date)")
    if pd["causes"]:
        L.append("  Possible causes (no rule is changed to force a match):")
        L += [f"   - {c}" for c in pd["causes"]]
    L.append(f"  {pd.get('note', '')}")
    return L
