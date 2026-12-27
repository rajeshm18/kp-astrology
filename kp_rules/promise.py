"""Event Promise Test (protocol §9.1 with Verdict Level Rule 5A, 8B, 9.1B) + special checks."""
from __future__ import annotations

from typing import Optional

from . import events as ev
from .common import (BARREN_SIGNS, NODES, badhaka_house, cusp, houses_for, ordinal, planets,
                     sig_houses)
from .verdict import classify, lean_from_net, weigh

VERDICT_LABELS = {
    "YES": "YES",
    "NO": "NO",
    "CONDITIONAL_LEAN_YES": "CONDITIONAL (leaning YES)",
    "CONDITIONAL_BALANCED": "CONDITIONAL (balanced)",
    "CONDITIONAL_LEAN_NO": "CONDITIONAL (leaning NO)",
    "CONDITIONAL_NEGATIVE": "CONDITIONAL-negative (denied with faint possibility)",
}
# W4 (owner decision): balanced answers also get their most supportive period, always worded with a caution
TIMING_ALLOWED = ("YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_BALANCED")
_LEAN = {"LEAN_YES": "CONDITIONAL_LEAN_YES", "LEAN_NO": "CONDITIONAL_LEAN_NO", "BALANCED": "CONDITIONAL_BALANCED"}


def _state(f, u) -> str:
    if f and not u:
        return "favorable-only"
    if u and not f:
        return "unfavorable-only"
    if f and u:
        return "mixed"
    return "neutral"


def chain(chart: dict, cusp_no: int, fav, unfav) -> dict:
    """CSL of a cusp -> CSL-as-planet, its star lord (PRIMARY DECIDER), its sub lord (QUALITY MODIFIER)."""
    pl = planets(chart)
    c = cusp(chart, cusp_no)
    csl = c["sub_lord"]
    names = {"PLANET": csl, "STAR-LORD": pl[csl]["star_lord"], "SUB-LORD": pl[csl]["sub_lord"]}
    roles = {"PLANET": "CSL as planet — secondary (corroborates / moderates)",
             "STAR-LORD": "Star-lord of CSL — PRIMARY DECIDER",
             "SUB-LORD": "Sub-lord of CSL — QUALITY MODIFIER"}
    levels, nodes = [], []
    for lvl, p in names.items():
        houses, node = houses_for(chart, p, fav, unfav)
        f, u, n = classify(houses, fav, unfav)
        levels.append({"level": lvl, "role": roles[lvl], "planet": p, "houses": houses,
                       "favorable": f, "unfavorable": u, "neutral": n, "state": _state(f, u),
                       "sign": pl[p]["sign"], "retrograde": bool(pl[p]["retrograde"]),
                       "node_agency": node})
        if node:
            nodes.append(node)
    return {"cusp": cusp_no, "cusp_sign": c["sign"], "cusp_star_lord": c["star_lord"], "csl": csl,
            "levels": levels, "nodes": nodes}


def decide(fav, unfav, ch: dict) -> dict:
    """Verdict Level Rule 5A + 8B + 9.1B. The 9.1B arithmetic is always recorded."""
    lv = {x["level"]: x for x in ch["levels"]}
    w = weigh(fav, unfav, lv["PLANET"]["houses"], lv["STAR-LORD"]["houses"], lv["SUB-LORD"]["houses"])
    net = w["net"]
    star, plan, sub = lv["STAR-LORD"]["state"], lv["PLANET"]["state"], lv["SUB-LORD"]["state"]
    steps = []
    if star == "favorable-only":
        code, driver = "YES", "STAR-LORD level (primary decider) signifies only Team A houses (8B rule 1)"
    elif star == "unfavorable-only":
        code, driver = "NO", "STAR-LORD level (primary decider) signifies only Team B houses (8B rule 1)"
    elif star == "mixed":
        code = _LEAN[lean_from_net(net)]
        driver = f"STAR-LORD level mixed → CONDITIONAL; lean from 9.1B net score {net:+d}"
    else:
        code = _LEAN[lean_from_net(net)]
        driver = (f"STAR-LORD level signifies no Team A or Team B house → CONDITIONAL; lean from 9.1B net "
                  f"score {net:+d} (gap-fill G3)")
    steps.append(f"Star-lord level: {star} → {VERDICT_LABELS[code]}")

    # 5A.4: direct contradiction between star-lord and planet levels
    contradiction = {star, plan} == {"favorable-only", "unfavorable-only"}
    if contradiction:
        code = _LEAN[lean_from_net(net)]
        driver = (f"5A rule 4: STAR-LORD level ({star}) and PLANET level ({plan}) directly contradict → "
                  f"CONDITIONAL; lean from 9.1B net score {net:+d}")
        steps.append(f"5A.4 contradiction (star {star} vs planet {plan}) → {VERDICT_LABELS[code]}")
    else:
        if plan == star or plan == "neutral" or star in ("mixed", "neutral"):
            steps.append(f"Planet level ({plan}): corroborates/moderates only — no change (5A rule 2)")
        else:
            steps.append(f"Planet level ({plan}) moderates the star-lord verdict — no change (5A rule 2)")

    # 5A.3: sub-lord adjusts quality; never flips YES <-> NO alone
    sf, su = len(lv["SUB-LORD"]["favorable"]), len(lv["SUB-LORD"]["unfavorable"])
    strongly_unfav = sf == 0 and su >= 2
    adjusted = None
    if code == "YES" and strongly_unfav:
        code = "CONDITIONAL_LEAN_YES" if net >= 4 else "CONDITIONAL_BALANCED"
        adjusted = (f"5A rule 3: SUB-LORD strongly unfavorable (only Team B houses, {su} of them) → YES "
                    f"downgraded to {VERDICT_LABELS[code]} (gap-fill G4)")
    elif code == "NO" and sub == "favorable-only" and net > -4:
        code = "CONDITIONAL_NEGATIVE"
        adjusted = (f"5A rule 3: borderline NO (net {net:+d} > −4) with a favorable SUB-LORD → softened to "
                    f"{VERDICT_LABELS[code]} (gap-fill G4)")
    if adjusted:
        steps.append(adjusted)
        driver += "; adjusted by SUB-LORD level"
    else:
        steps.append("Sub-lord level: quality only — verdict unchanged (5A rule 3)")

    if sub == "favorable-only":
        quality = "smooth (sub-lord favorable)"
    elif sub == "unfavorable-only" or su > sf:
        quality = "delayed / obstructed / partial (sub-lord unfavorable)"
    elif sub == "mixed":
        quality = "mixed — some delays or partial results (sub-lord mixed)"
    else:
        quality = "no quality modification (sub-lord neutral)"
    deciding_level = ("STAR-LORD" if not contradiction and star in ("favorable-only", "unfavorable-only")
                      else "STAR-LORD + PLANET via 9.1B" if contradiction else "9.1B net score (star-lord level not pure)")
    return {"code": code, "label": VERDICT_LABELS[code], "driver": driver, "deciding_level": deciding_level,
            "steps": steps, "weighting": w, "script_verdict": w["verdict"], "quality": quality,
            "contradiction_5a4": contradiction, "sub_adjusted": bool(adjusted),
            "timing_allowed": code in TIMING_ALLOWED,
            "mixed": star not in ("favorable-only", "unfavorable-only") or contradiction}


def simple_word(code: str) -> str:
    return {"YES": "Favorable", "NO": "Unfavorable"}.get(code, "Mixed")


# ------------------------------------------------------------------ special checks
def _check(cid, name, status, result, flag=False, delay=False, details=None):
    return {"id": cid, "name": name, "status": status, "result": result, "flag": flag,
            "delay_flag": delay, "details": details or {}}


def retrograde_check(chart: dict, ch: dict) -> dict:
    star = next(x for x in ch["levels"] if x["level"] == "STAR-LORD")
    p, horary = star["planet"], chart.get("kind") == "horary"
    if p in NODES:
        return _check("retrograde", "Retrograde (9.1A)", "applied",
                      f"Star-lord of CSL is {p}; the nodes always move retrograde, so the 9.1A filter is not "
                      f"applied to them (gap-fill G6) — no delay flag.", details={"planet": p, "retrograde": None})
    if not star["retrograde"]:
        return _check("retrograde", "Retrograde (9.1A)", "applied",
                      f"Star-lord of CSL ({p}) is direct — no retrograde flag.",
                      details={"planet": p, "retrograde": False})
    if horary:
        direct_jd = _station(chart, p)
        when = ""
        if direct_jd is not None:
            from kp.timeutil import datetime_from_jd
            from .common import chart_tz
            when = datetime_from_jd(direct_jd, chart_tz(chart)).isoformat()
        return _check("retrograde", "Retrograde (9.1A)", "applied",
                      f"HORARY: star-lord of CSL ({p}) is retrograde — matter BLOCKED until it turns direct"
                      + (f" (station direct {when[:10]}); no window before that date." if when else
                         " (no direct station found within 400 days)."),
                      flag=True, delay=True,
                      details={"planet": p, "retrograde": True, "blocked": True, "direct_jd": direct_jd,
                               "direct_on": when or None})
    return _check("retrograde", "Retrograde (9.1A)", "applied",
                  f"Delay indicated — CSL's star-lord ({p}) retrograde (natal: delay flag only, never denial).",
                  flag=True, delay=True, details={"planet": p, "retrograde": True})


def _station(chart: dict, planet: str):
    from kp import Settings
    from kp.transit import station_direct
    s = Settings(**{k: v for k, v in chart["settings"].items() if k in Settings.__dataclass_fields__})
    return station_direct(planet, chart["moment"]["jd_ut"], s)


def moon_check(chart: dict, resolved: dict) -> dict:
    """Horary Moon connectivity (input-parsing §3): flag only."""
    if chart.get("kind") != "horary":
        return _check("moon_connect", "Horary Moon connectivity", "not_applicable", "Not applicable — natal chart.")
    pl = planets(chart)
    mo = pl["Moon"]
    houses = sorted(set(houses_for(chart, "Moon")[0]) | set(houses_for(chart, mo["star_lord"])[0])
                    | set(houses_for(chart, mo["sub_lord"])[0]))
    target = sorted(set(resolved["favorable"]) | {resolved["cusp"]})
    hit = sorted(set(houses) & set(target))
    if hit:
        return _check("moon_connect", "Horary Moon connectivity", "applied",
                      f"Moon (star lord {mo['star_lord']}, sub lord {mo['sub_lord']}) signifies houses {houses}; "
                      f"connects to the queried houses {hit} — query genuine (gap-fill H4).",
                      details={"houses": houses, "connects": hit})
    return _check("moon_connect", "Horary Moon connectivity", "applied",
                  f"Moon does not connect to the queried houses — query genuineness is weak. (Moon, its star lord "
                  f"{mo['star_lord']} and sub lord {mo['sub_lord']} signify {houses}; queried {target}; flag only.)",
                  flag=True, details={"houses": houses, "connects": []})


def punarphoo_check(chart: dict, resolved: dict) -> dict:
    if ev.PUNARPHOO not in resolved["flags"]:
        return _check("punarphoo", "Punarphoo (9.1C)", "not_applicable",
                      "Not applicable — not a marriage-family event.")
    pl = planets(chart)
    sa, mo = pl["Saturn"], pl["Moon"]
    c7 = cusp(chart, 7)
    csl7 = c7["sub_lord"]
    chain7 = [csl7, pl[csl7]["star_lord"], pl[csl7]["sub_lord"]]
    links = []
    if sa["star_lord"] == "Moon":
        links.append("Saturn is in Moon's star")
    if mo["star_lord"] == "Saturn":
        links.append("Moon is in Saturn's star")
    if mo["sub_lord"] == "Saturn":
        links.append("Moon is in Saturn's sub")
    if "Saturn" in chain7 and "Moon" in chain7:
        links.append(f"Saturn and Moon both in the 7th-cusp CSL chain {chain7}")
    if links:
        return _check("punarphoo", "Punarphoo (9.1C)", "applied",
                      "Punarphoo flagged: " + "; ".join(links) + " — repeated delays / broken negotiations "
                      "before finalization (delay/quality flag only; cannot overturn a YES; timing confidence "
                      "down one level).", flag=True, delay=True, details={"links": links, "chain7": chain7})
    return _check("punarphoo", "Punarphoo (9.1C)", "applied",
                  f"No Saturn–Moon connection (Saturn star {sa['star_lord']}, Moon star {mo['star_lord']}, "
                  f"Moon sub {mo['sub_lord']}, 7th CSL chain {chain7}) — no Punarphoo.",
                  details={"links": [], "chain7": chain7})


def barren_check(chart: dict, resolved: dict, ch: dict) -> dict:
    if ev.BARREN not in resolved["flags"]:
        return _check("barren", "Barren signs (§13)", "not_applicable", "Not applicable — not a childbirth event.")
    pl = planets(chart)
    hits = []
    for x in ch["levels"]:
        s = pl[x["planet"]]["sign"]
        if s in BARREN_SIGNS:
            hits.append(f"{x['planet']} ({x['level'].lower()}) in {s}")
    if hits:
        return _check("barren", "Barren signs (§13)", "applied",
                      "Barren-sign flag: " + "; ".join(hits) + " — suggests difficulty, NOT denial.",
                      flag=True, details={"hits": hits})
    return _check("barren", "Barren signs (§13)", "applied",
                  "No CSL-chain planet occupies a barren sign (Aries, Gemini, Leo, Virgo).", details={"hits": []})


def badhaka_check(chart: dict, resolved: dict, ch: dict) -> dict:
    asc = cusp(chart, 1)["sign"]
    bh, kind = badhaka_house(asc)
    if ev.BADHAKA not in resolved["flags"]:
        return _check("badhaka", "Badhaka (9.8)", "not_applicable",
                      f"Not applicable — material event; Badhaka house ({ordinal(bh)}, {kind} lagna {asc}) keeps "
                      f"its role in the grouping, no weighting points subtracted (9.8).",
                      details={"house": bh, "lagna": asc})
    sig = sig_houses(chart)
    sigs = [p for p, hs in sig.items() if bh in hs]
    in_chain = [x["planet"] for x in ch["levels"] if bh in x["houses"]]
    res = (f"{kind.capitalize()} lagna ({asc}) → Badhaka house {ordinal(bh)}. Badhaka significators: "
           f"{', '.join(sigs) or 'none'}." + (f" CSL-chain planets signifying it: {', '.join(in_chain)} — "
                                             f"obstacle flag." if in_chain else " No CSL-chain planet signifies it."))
    return _check("badhaka", "Badhaka (9.8)", "applied", res, flag=bool(in_chain),
                  details={"house": bh, "lagna": asc, "significators": sigs, "chain_planets": in_chain})


def node_check(ch: dict) -> dict:
    if not ch["nodes"]:
        return _check("node_agency", "Node agency (9.3/9.3A)", "not_applicable",
                      "Not applicable — no Rahu/Ketu in the CSL chain.")
    flags = [f for n in ch["nodes"] for f in n["flags"]]
    return _check("node_agency", "Node agency (9.3/9.3A)", "applied",
                  " | ".join(n["text"] for n in ch["nodes"]) + (" | " + " | ".join(flags) if flags else ""),
                  flag=bool(flags), details={"nodes": ch["nodes"]})


# ------------------------------------------------------------------ promise
def promise(chart: dict, resolved: dict) -> dict:
    fav, unfav = resolved["favorable"], resolved["unfavorable"]
    ch = chain(chart, resolved["cusp"], fav, unfav)
    verdict = decide(fav, unfav, ch)

    supporting = []
    for s in resolved["supporting"]:
        c = s["cusp"]
        note = s["note"]
        if c == "badhaka":
            c, kind = badhaka_house(cusp(chart, 1)["sign"])
            note = f"Badhaka house ({kind} lagna)"
        sch = chain(chart, c, fav, unfav)
        sv = decide(fav, unfav, sch)
        corr = {"YES": "corroborates", "NO": "does not corroborate"}.get(sv["code"], "partial / mixed")
        supporting.append({"cusp": c, "note": note, "chain": sch, "verdict": sv["label"], "code": sv["code"],
                           "net": sv["weighting"]["net"], "corroboration": corr})

    checks = [retrograde_check(chart, ch), punarphoo_check(chart, resolved), barren_check(chart, resolved, ch),
              badhaka_check(chart, resolved, ch), node_check(ch)]
    if chart.get("kind") == "horary":
        checks.append(moon_check(chart, resolved))
    return {"chain": ch, "verdict": verdict, "supporting": supporting, "checks": checks,
            "delay_flags": [c["id"] for c in checks if c["delay_flag"]]}


def confidence(promise_result: dict, timing: Optional[dict]) -> dict:
    """output-format §3 confidence indicators, made deterministic (gap-fill G9)."""
    v = promise_result["verdict"]
    delays = promise_result["delay_flags"]
    reasons = []
    if len(delays) >= 2:
        reasons.append(f"{len(delays)} delay flags ({', '.join(delays)})")
    if v["code"] == "CONDITIONAL_BALANCED":
        reasons.append("ambiguous significations (CONDITIONAL balanced)")
    if v["contradiction_5a4"]:
        reasons.append("star-lord vs planet level contradiction (5A.4)")
    if reasons:
        return {"level": "LOW", "reasons": reasons}
    clear = v["code"] in ("YES", "NO") and not v["sub_adjusted"]
    prim = (timing or {}).get("primary")
    strong = v["code"] == "NO" or (prim is not None and prim["dba"]["code"] == "STRONG")
    if clear and not delays and strong:
        return {"level": "HIGH", "reasons": ["CSL clear at the deciding level",
                                             "no delay flags"] + (["primary window STRONG"] if prim else [])}
    why = []
    if not clear:
        why.append("CSL conditional/mixed")
    if delays:
        why.append(f"delay flag: {', '.join(delays)}")
    if v["timing_allowed"] and not strong:
        why.append("D-B-A partially aligned" if prim else "no qualifying D-B-A window in the requested range")
    return {"level": "MODERATE", "reasons": why}
