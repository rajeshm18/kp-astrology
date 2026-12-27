"""D-B-A timing (protocol §9.4, 9.4A, 9.4B, 9.4C).

Protocol levels -> engine levels: D = Mahadasha (1), B = Bhukti (engine "Antardasha", 2),
A = Antara (engine "Pratyantar", 3, the minimum execution level), S = Sookshma (4),
P = Pratyantar (engine "Prana", 5).
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from kp.dasha import expand
from kp.timeutil import datetime_from_jd

from .common import add_years, chart_tz, houses_for, iso_date, local_midnight_jd, today_in
from .verdict import DBA_STRENGTH, classify, dba

TRANSIT_SKIP = ("Transit refinement: skipped — transit data not provided. DBA-level window stands as final.")
PRATYANTAR_LINE = "Pratyantar (P) refinement: not requested — day-level precision is outside this phase."
QUALIFYING = ("STRONG", "MODERATE")
MIN_WINDOW_DAYS = 7.0          # gap-fill G23: minimum in-range length for a period to count as a window


def _overlaps(p, a, b) -> bool:
    return p["start_jd"] < b and p["end_jd"] > a


def _iso(jd, tz) -> str:
    return datetime_from_jd(jd, tz).isoformat()


def _antaras(chart: dict, start_jd: float, end_jd: float, tz):
    for md in chart["dasha"]["mahadashas"]:
        if not _overlaps(md, start_jd, end_jd):
            continue
        for bh in md["antardashas"]:
            if not _overlaps(bh, start_jd, end_jd):
                continue
            for an in expand(bh, tz):
                if _overlaps(an, start_jd, end_jd):
                    yield md, bh, an


def assess(chart: dict, lords: list, start_jd: float, end_jd: float, fav, unfav, primary_house: int,
           tz, clip=None) -> dict:
    """9.4B checklist for one D-B-A period."""
    hs, nodes = [], []
    for p in lords:
        h, node = houses_for(chart, p, fav, unfav)
        hs.append(h)
        if node:
            nodes.append(node)
    res = dba(fav, unfav, (lords[0], hs[0]), (lords[1], hs[1]), (lords[2], hs[2]), primary_house)
    a, b = clip if clip else (start_jd, end_jd)
    ws, we = max(start_jd, a), min(end_jd, b)
    clipped = start_jd < a or end_jd > b
    in_days, full_days = we - ws, end_jd - start_jd
    # G23: a period is a window only if >= 7 days of it lie in the range, or the whole period is
    # shorter than 7 days and lies fully inside the range.
    eligible = in_days >= MIN_WINDOW_DAYS - 1e-9 or (full_days < MIN_WINDOW_DAYS and not clipped)
    return {"lords": lords, "d": lords[0], "b": lords[1], "a": lords[2],
            "start_jd": start_jd, "end_jd": end_jd, "start": _iso(start_jd, tz), "end": _iso(end_jd, tz),
            "window_start_jd": ws, "window_end_jd": we,
            "window_start": _iso(ws, tz), "window_end": _iso(we, tz),
            "clipped": clipped, "in_range_days": round(in_days, 3), "full_days": round(full_days, 3),
            "eligible": eligible,
            "ineligible_reason": None if eligible else
            (f"only {in_days:.1f} day(s) of this {full_days:.0f}-day Antara lie inside the requested range "
             f"(minimum {MIN_WINDOW_DAYS:g} days, gap-fill G23)"),
            "dba": res, "nodes": nodes, "label": None, "rank": None,
            "rank_key": {"strength": DBA_STRENGTH[res["code"]],
                         "a_fav": len(res["rows"][2]["favorable"]), "b_fav": len(res["rows"][1]["favorable"]),
                         "d_fav": len(res["rows"][0]["favorable"]),
                         "unfav_activated": len(res["unfavorable_activated"])}}


def _sort_key(p):
    k = p["rank_key"]
    return (-k["strength"], -k["a_fav"], -k["b_fav"], -k["d_fav"], k["unfav_activated"], p["start_jd"])


def sookshma(chart: dict, primary: dict, fav, unfav, tz) -> dict:
    """9.4C: Sookshma lords inside the fixed primary window signifying >= 1 favorable house."""
    an = {"level": 3, "lords": primary["lords"], "start_jd": primary["start_jd"], "end_jd": primary["end_jd"]}
    rows = []
    for s in expand(an, tz):
        lord = s["lords"][-1]
        h, node = houses_for(chart, lord, fav, unfav)
        f, u, _ = classify(h, fav, unfav)
        a = max(s["start_jd"], primary["window_start_jd"])
        b = min(s["end_jd"], primary["window_end_jd"])
        inside = a < b
        assert primary["start_jd"] - 1e-9 <= s["start_jd"] and s["end_jd"] <= primary["end_jd"] + 1e-9
        rows.append({"lord": lord, "lords": s["lords"], "houses": h, "favorable": f, "unfavorable": u,
                     "start": s["start"], "end": s["end"], "start_jd": s["start_jd"], "end_jd": s["end_jd"],
                     "in_window": inside,
                     "window_start": _iso(a, tz) if inside else None, "window_end": _iso(b, tz) if inside else None,
                     "window_start_jd": a if inside else None, "window_end_jd": b if inside else None,
                     "kept": inside and bool(f), "node_agency": node})
    kept = [r for r in rows if r["kept"]]
    return {"antara": primary["lords"], "rows": rows, "refined": kept,
            "statement": (f"Refined timing inside the primary window: "
                          + "; ".join(f"{r['lord']} Sookshma {iso_date(r['window_start'])} → "
                                      f"{iso_date(r['window_end'])} (favorable {r['favorable']})" for r in kept)
                          if kept else "No Sookshma lord inside the primary window signifies a favorable house — "
                                       "the Antara-level window stands unrefined."),
            "note": "S lords only narrow the Antara window; they never extend beyond it or revive a blocked Antara."}


def timing(chart: dict, resolved: dict, promise_verdict: dict, anchor: Optional[date] = None,
           range_years: float = 5.0, tz=None, blocked_until: Optional[dict] = None) -> dict:
    """blocked_until = {"jd": ..., "reason": ...}: horary 9.1A - nothing may be a window before jd."""
    tz = tz or chart_tz(chart)
    anchor_source = "caller-supplied" if anchor else "system date"
    anchor = anchor or today_in(tz)
    end_date = add_years(anchor, range_years)
    a_jd, b_jd = local_midnight_jd(anchor, tz), local_midnight_jd(end_date, tz)
    mds = chart["dasha"]["mahadashas"]
    cov = (mds[0]["start_jd"], mds[-1]["end_jd"])
    base = {"anchor": anchor.isoformat(), "anchor_source": anchor_source,
            "anchor_line": f"Anchor Date = {anchor.isoformat()} ({anchor_source})",
            "range_years": range_years, "range_start": anchor.isoformat(), "range_end": end_date.isoformat(),
            "coverage": {"start": iso_date(mds[0]["start"]), "end": iso_date(mds[-1]["end"]),
                         "text": f"{iso_date(mds[0]['start'])} to {iso_date(mds[-1]['end'])} (engine-computed "
                                 f"Vimshottari cycle, full 120 years, all levels to Prana)"},
            "transit": TRANSIT_SKIP, "pratyantar": PRATYANTAR_LINE,
            "periods": [], "primary": None, "ranking": [], "sookshma": None, "outside_range": None,
            "levels": "D = Mahadasha, B = Bhukti, A = Antara (execution level), S = Sookshma (refinement)"}
    if not promise_verdict["timing_allowed"]:
        msg = ("Timing not applicable — event not promised." if promise_verdict["code"] == "NO" else
               f"Timing not applicable — promise is {promise_verdict['label']}; D-B-A timing runs only for YES, "
               f"CONDITIONAL leaning YES or CONDITIONAL balanced.")
        return {**base, "status": "not_applicable", "message": msg}
    if a_jd < cov[0] or b_jd > cov[1]:
        return {**base, "status": "coverage_failure",
                "message": f"The queried period {anchor.isoformat()} to {end_date.isoformat()} is outside the "
                           f"Dasha coverage {base['coverage']['start']} to {base['coverage']['end']}."}

    fav, unfav, ph = resolved["favorable"], resolved["unfavorable"], resolved["cusp"]
    periods = [assess(chart, an["lords"], an["start_jd"], an["end_jd"], fav, unfav, ph, tz, clip=(a_jd, b_jd))
               for _, _, an in _antaras(chart, a_jd, b_jd, tz)]
    if blocked_until:
        bj = blocked_until["jd"]
        for p in periods:
            if p["window_end_jd"] <= bj:
                p["eligible"] = False
                p["ineligible_reason"] = blocked_until["reason"]
            elif p["window_start_jd"] < bj:          # straddles the station: only the part after it counts
                p.update(window_start_jd=bj, window_start=_iso(bj, tz), clipped=True,
                         in_range_days=round(p["window_end_jd"] - bj, 3))
                p["eligible"] = p["in_range_days"] >= MIN_WINDOW_DAYS - 1e-9
                if not p["eligible"]:
                    p["ineligible_reason"] = blocked_until["reason"] + " (< 7 days remain after it)"
    cands = sorted([p for p in periods if p["dba"]["code"] in QUALIFYING and p["eligible"]], key=_sort_key)
    for i, p in enumerate(cands, 1):
        p["rank"] = i
    primary = cands[0] if cands else None
    ranking = [{"rank": p["rank"], "dba": "-".join(p["lords"]), "start": iso_date(p["window_start"]),
                "end": iso_date(p["window_end"]), "full_start": iso_date(p["start"]), "full_end": iso_date(p["end"]),
                "in_range_days": p["in_range_days"], "verdict": p["dba"]["code"], **p["rank_key"]} for p in cands]
    for p in periods:
        code = p["dba"]["code"]
        if not p["eligible"]:
            continue
        if p is primary:
            p["label"] = "PRIMARY WINDOW"
        elif code in QUALIFYING:
            p["label"] = "SECONDARY WINDOW"
        elif code == "WEAK" and primary and p["start_jd"] < primary["start_jd"]:
            p["label"] = "PREPARATORY PHASE"
    excluded = [p for p in periods if not p["eligible"] and p["dba"]["code"] in QUALIFYING]
    out = {**base, "status": "computed", "periods": periods, "primary": primary, "ranking": ranking,
           "blocked_until": blocked_until,
           "min_window_days": MIN_WINDOW_DAYS,
           "min_window_rule": (f"A D-B-A period qualifies as a window only if at least {MIN_WINDOW_DAYS:g} days of it "
                               f"lie inside the requested range (or the whole period is shorter than "
                               f"{MIN_WINDOW_DAYS:g} days and lies fully inside it) — gap-fill G23."),
           "excluded_short": [{"dba": "-".join(p["lords"]), "start": iso_date(p["window_start"]),
                               "end": iso_date(p["window_end"]), "full_start": iso_date(p["start"]),
                               "full_end": iso_date(p["end"]), "verdict": p["dba"]["code"],
                               "reason": p["ineligible_reason"]} for p in excluded],
           "ranking_rule": "rank by DBA verdict (STRONG > MODERATE), then favorable houses covered by A, "
                           "then by B, then by D, then fewest unfavorable houses activated; final tie → earlier "
                           "start (gap-fill G12); periods with < 7 days in range are not windows (G23)"}
    if primary:
        out["sookshma"] = sookshma(chart, primary, fav, unfav, tz)
        out["message"] = (f"PRIMARY WINDOW: {iso_date(primary['window_start'])} to {iso_date(primary['window_end'])}"
                          f" — D-B-A = {' – '.join(primary['lords'])} ({primary['dba']['code']})"
                          + (f"; full Antara {iso_date(primary['start'])} to {iso_date(primary['end'])}"
                             if primary["clipped"] else ""))
    else:
        nxt = None
        s_jd = max(b_jd, blocked_until["jd"]) if blocked_until else b_jd
        for _, _, an in _antaras(chart, s_jd, cov[1], tz):
            if an["start_jd"] < s_jd:
                continue
            p = assess(chart, an["lords"], an["start_jd"], an["end_jd"], fav, unfav, ph, tz)
            if p["dba"]["code"] in QUALIFYING:
                p["label"] = "OUTSIDE REQUESTED RANGE"
                nxt = p
                break
        out["outside_range"] = nxt
        out["message"] = ("No qualifying D-B-A window (STRONG or MODERATE) in the requested range "
                          f"{anchor.isoformat()} to {end_date.isoformat()}."
                          + (f" Nearest qualifying window: {iso_date(nxt['start'])} to {iso_date(nxt['end'])} — "
                             f"D-B-A = {' – '.join(nxt['lords'])} ({nxt['dba']['code']}) — OUTSIDE REQUESTED RANGE."
                             if nxt else " No qualifying window later in the dasha coverage either."))
    return out
