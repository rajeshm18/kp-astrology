"""Transit refinement inside the PRIMARY window (protocol §9.5, KP Reader 5).

Runs only after (1) promise allows timing and (2) a PRIMARY D-B-A window exists (9.4B STRONG or
MODERATE). In this app the engine supplies the Sun/Moon star-sub positions, so the protocol's
"user supplied transit data" gate becomes "apply" (RULES.md T1-T5).
"""
from __future__ import annotations

from typing import Optional

from kp import Settings
from kp.timeutil import datetime_from_jd
from kp.transit import segments

from .common import houses_for, planets

SUN_ONLY_ABOVE_DAYS = 60.0
MAX_SUN_LINES = 15
MAX_MOON_LINES = 30


def _star_lord_links(chart: dict, members: list) -> set:
    """A planet is linked to a set if it is a member or the star lord of a member."""
    pl = planets(chart)
    return set(members) | {pl[m]["star_lord"] for m in members}


def common_significators(chart: dict, chain_planets: list, dba_lords: list, fav) -> list[dict]:
    chain_l, dba_l = _star_lord_links(chart, chain_planets), _star_lord_links(chart, dba_lords)
    out = []
    for p in [x for x in planets(chart) if x in chain_l & dba_l]:
        hs, _ = houses_for(chart, p, fav, [])
        f = [h for h in hs if h in fav]
        if f:
            out.append({"planet": p, "favorable": f,
                        "in_chain": p in chain_planets, "in_dba": p in dba_lords,
                        "via": ", ".join(x for x, ok in (("CSL chain", p in chain_planets),
                                                           ("star lord of a CSL-chain planet", p not in chain_planets),
                                                           ("D-B-A lord", p in dba_lords),
                                                           ("star lord of a D-B-A lord", p not in dba_lords)) if ok)})
    return out


def _d(jd, tz) -> str:
    return datetime_from_jd(jd, tz).date().isoformat()


def _hs(xs) -> str:
    return ("house " if len(xs) == 1 else "houses ") + ", ".join(str(x) for x in xs)


def refine(chart: dict, primary: Optional[dict], chain_planets: list, fav, tz,
           settings: Optional[Settings] = None) -> dict:
    if not primary:
        return {"status": "not_applicable", "applied": False, "lines": [],
                "summary": "Transit refinement: not applicable — no PRIMARY D-B-A window to refine."}
    settings = settings or Settings(**{k: v for k, v in chart["settings"].items()
                                       if k in Settings.__dataclass_fields__})
    lords = list(dict.fromkeys(primary["lords"]))
    common = common_significators(chart, chain_planets, lords, fav)
    a, b = primary["window_start_jd"], primary["window_end_jd"]
    base = {"applied": True, "window": {"from": _d(a, tz), "to": _d(b, tz), "days": round(b - a, 1)},
            "common": common, "dba_lords": lords, "chain_planets": chain_planets,
            "rule": ("Common significators = planets linked (as a member or as its star lord) to both the CSL chain "
                     "and the D-B-A lords that signify ≥1 favorable house (gap-fill T1). Sun and Moon must transit the "
                     "star (or sub) of such a planet; the houses activated are that planet's favorable houses (T2).")}
    if not common:
        return {**base, "status": "no_common", "lines": [], "sun": [], "moon": [], "sun_lines": [], "moon_lines": [],
                "moon_scope": "", "truncated": False,
                "summary": "Transit refinement: no common significator of the CSL chain and the D-B-A lords signifies "
                           "a favorable house — the D-B-A window stands unrefined."}
    cmap = {c["planet"]: c["favorable"] for c in common}

    # ---- Sun: star spans (with sub matches) inside the window
    sun = []
    for s in segments("Sun", a, b, settings, "sub"):
        if s["star_lord"] in cmap or s["sub_lord"] in cmap:
            if sun and sun[-1]["nakshatra"] == s["nakshatra"] and abs(sun[-1]["end_jd"] - s["start_jd"]) < 1e-6:
                sun[-1]["end_jd"] = s["end_jd"]
                sun[-1]["subs"].append(s)
            else:
                sun.append({"nakshatra": s["nakshatra"], "star_lord": s["star_lord"], "start_jd": s["start_jd"],
                            "end_jd": s["end_jd"], "subs": [s]})
    sun_rows = []
    for sp in sun:
        star_ok = sp["star_lord"] in cmap
        sub_hits = [x for x in sp["subs"] if x["sub_lord"] in cmap]
        row = {"from": _d(sp["start_jd"], tz), "to": _d(sp["end_jd"], tz), "start_jd": sp["start_jd"],
               "end_jd": sp["end_jd"], "nakshatra": sp["nakshatra"], "star_lord": sp["star_lord"],
               "star_match": star_ok, "houses": cmap.get(sp["star_lord"], []),
               "sub_matches": [{"sub_lord": x["sub_lord"], "from": _d(x["start_jd"], tz), "to": _d(x["end_jd"], tz),
                                "houses": cmap[x["sub_lord"]]} for x in sub_hits]}
        sun_rows.append(row)

    # ---- Moon: whole window if short, else only inside the Sun star-qualified spans
    if b - a <= SUN_ONLY_ABOVE_DAYS:
        spans, moon_scope = [(a, b)], "whole primary window (≤ 60 days)"
    else:
        spans = [(r["start_jd"], r["end_jd"]) for r in sun_rows if r["star_match"]]
        moon_scope = "only inside the Sun-qualified spans (window > 60 days)"
    moon = []
    for x0, x1 in spans:
        for s in segments("Moon", x0, x1, settings, "star"):
            if s["star_lord"] in cmap:
                moon.append({"from": _d(s["start_jd"], tz), "to": _d(s["end_jd"], tz), "start_jd": s["start_jd"],
                             "end_jd": s["end_jd"], "nakshatra": s["nakshatra"], "star_lord": s["star_lord"],
                             "houses": cmap[s["star_lord"]]})

    lines = []
    for r in sun_rows:
        if r["star_match"]:
            lines.append(f"Sun transiting {r['nakshatra']} (star of {r['star_lord']}) activates {_hs(r['houses'])} "
                         f"from {r['from']} to {r['to']}")
        for m in r["sub_matches"]:
            lines.append(f"Sun transiting the sub of {m['sub_lord']} in {r['nakshatra']} activates {_hs(m['houses'])} "
                         f"from {m['from']} to {m['to']}")
    sun_lines = lines[:MAX_SUN_LINES]
    moon_lines = [f"Moon transiting {m['nakshatra']} (star of {m['star_lord']}) activates {_hs(m['houses'])} "
                  + (f"on {m['from']}" if m["to"] == m["from"] else f"from {m['from']} to {m['to']}") for m in moon]
    truncated = len(lines) > MAX_SUN_LINES or len(moon_lines) > MAX_MOON_LINES
    moon_lines = moon_lines[:MAX_MOON_LINES]
    all_lines = sun_lines + moon_lines
    summary = ("Transit refinement (engine-computed Sun/Moon positions, §9.5): "
               + (f"{len(sun_lines)} Sun and {len(moon_lines)} Moon activation(s) inside the primary window"
                  if all_lines else "no Sun/Moon transit through a common significator's star or sub inside the "
                                    "primary window — the D-B-A window stands unrefined")
               + ". Common significators: " + ", ".join(f"{c['planet']} ({_hs(c['favorable'])})" for c in common) + ".")
    return {**base, "status": "applied" if all_lines else "no_activation", "sun": sun_rows, "moon": moon,
            "moon_scope": moon_scope, "lines": all_lines, "sun_lines": sun_lines, "moon_lines": moon_lines,
            "truncated": truncated, "summary": summary}
