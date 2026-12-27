"""Exact port of the protocol's ``scripts/kp_verdict.py`` (Master Protocol v4.0).

``weigh`` = the 9.1B mixed-signification weighting formula, ``dba`` = the 9.4B D-B-A
alignment checklist. Same weights, thresholds, status words and verdict words as the
original; both return structured data plus ``lines`` - the exact text the original
script prints (tests/test_rules_parity.py compares them with recorded script output).
"""
from __future__ import annotations

from typing import Iterable, Optional, Sequence

WEIGHTS = (("PLANET", 1), ("STAR-LORD", 3), ("SUB-LORD", 1))

V_YES = "YES (star-lord level purely favorable — promise confirmed)"
V_NO = "NO (star-lord level purely unfavorable — promise denied)"
V_LEAN_YES = "CONDITIONAL leaning YES"
V_LEAN_NO = "CONDITIONAL leaning NO"
V_BALANCED = "CONDITIONAL (balanced) — possible with significant qualifications"

DBA_STRENGTH = {"STRONG": 3, "MODERATE": 2, "WEAK": 1, "BLOCKED": 0}


def classify(houses: Sequence[int], fav: Iterable[int], unfav: Iterable[int]):
    fav, unfav = set(fav), set(unfav)
    f = [h for h in houses if h in fav]
    u = [h for h in houses if h in unfav]
    n = [h for h in houses if h not in fav and h not in unfav]
    return f, u, n


def weigh(favorable: Sequence[int], unfavorable: Sequence[int], planet_houses: Sequence[int],
          star_houses: Sequence[int], sub_houses: Sequence[int]) -> dict:
    fav, unfav = set(favorable), set(unfavorable)
    lines = ["=== MIXED-SIGNIFICATION WEIGHTING (kp_verdict.py, V4.0 9.1B) ===",
             f"Favorable: {sorted(fav)} | Unfavorable: {sorted(unfav)}"]
    levels, total, star_f, star_u = [], 0, 0, 0
    for (name, w), houses in zip(WEIGHTS, (list(planet_houses), list(star_houses), list(sub_houses))):
        f, u, n = classify(houses, fav, unfav)
        score = w * len(f) - w * len(u)
        total += score
        if name == "STAR-LORD":
            star_f, star_u = len(f), len(u)
        line = (f"{name:<10} houses {houses}: fav {f} (+{w}×{len(f)}), "
                f"unfav {u} (−{w}×{len(u)}), neutral {n} (0) → {score:+d}")
        lines.append(line)
        levels.append({"level": name, "weight": w, "houses": houses, "favorable": f, "unfavorable": u,
                       "neutral": n, "score": score, "line": line})
    lines.append(f"NET SCORE: {total:+d}")
    if star_u == 0 and star_f > 0:
        verdict, code = V_YES, "YES"
    elif star_f == 0 and star_u > 0:
        verdict, code = V_NO, "NO"
    elif total >= 4:
        verdict, code = V_LEAN_YES, "LEAN_YES"
    elif total <= -4:
        verdict, code = V_LEAN_NO, "LEAN_NO"
    else:
        verdict, code = V_BALANCED, "BALANCED"
    lines.append(f"VERDICT: {verdict}")
    lines.append("=================================================================")
    return {"favorable": sorted(fav), "unfavorable": sorted(unfav), "levels": levels, "net": total,
            "verdict": verdict, "code": code, "lines": lines}


def lean_from_net(net: int) -> str:
    """9.1B thresholds alone: >= +4 leaning YES, <= -4 leaning NO, else balanced."""
    return "LEAN_YES" if net >= 4 else "LEAN_NO" if net <= -4 else "BALANCED"


def _status(f, u) -> str:
    if not f and not u:
        return "NEUTRAL"
    if len(u) > len(f):
        return "UNFAVORABLE-DOMINANT"
    if len(f) > len(u):
        return "FAVORABLE"
    return "PARTIAL"


def dba(favorable: Sequence[int], unfavorable: Sequence[int], d: tuple, b: tuple, a: tuple,
        primary_house: Optional[int] = None) -> dict:
    """d, b, a = (planet name, [houses]). Planet names are printed as given."""
    fav, unfav = set(favorable), set(unfavorable)
    lines = ["=== D-B-A ALIGNMENT CHECKLIST (kp_verdict.py, V4.0 9.4B) ===",
             f"Favorable: {sorted(fav)} | Unfavorable: {sorted(unfav)}"
             + (f" | Primary cusp house: {primary_house}" if primary_house else "")]
    status, rows = {}, []
    covered, activated_unfav = set(), set()
    for lvl, (name, houses) in zip("DBA", (d, b, a)):
        houses = list(houses)
        f, u, n = classify(houses, fav, unfav)
        covered |= set(f)
        activated_unfav |= set(u)
        st = _status(f, u)
        status[lvl] = (st, f, u)
        line = f"{lvl} = {name:<8} houses {houses}: fav {f}, unfav {u}, neutral {n} -> {st}"
        lines.append(line)
        rows.append({"level": lvl, "planet": name, "houses": houses, "favorable": f, "unfavorable": u,
                     "neutral": n, "status": st, "line": line})
    missing = sorted(fav - covered)
    lines.append(f"Combined favorable coverage: {sorted(covered)}")
    lines.append(f"Missing favorable: {missing if missing else 'none'}")
    lines.append(f"Unfavorable activated: {sorted(activated_unfav) if activated_unfav else 'none'}")

    a_st, a_f, _ = status["A"]
    d_st, b_st = status["D"][0], status["B"][0]
    ok = ("FAVORABLE", "PARTIAL")
    if a_st in ("UNFAVORABLE-DOMINANT", "NEUTRAL") or not a_f:
        verdict = "BLOCKED"
    elif (d_st in ok and b_st in ok and a_st in ok
          and (primary_house is None or primary_house in covered)
          and len(covered) * 2 >= len(fav)):
        verdict = "STRONG"
        if primary_house is None:
            verdict += " (primary-house check skipped: --primary-house not given)"
    elif a_st in ok and (d_st in ok or b_st in ok):
        verdict = "MODERATE"
    else:
        verdict = "WEAK"
    lines.append(f"VERDICT: {verdict}")
    lines.append("=============================================================")
    return {"favorable": sorted(fav), "unfavorable": sorted(unfav), "primary_house": primary_house,
            "rows": rows, "coverage": sorted(covered), "missing": missing,
            "unfavorable_activated": sorted(activated_unfav), "verdict": verdict,
            "code": verdict.split(" ")[0], "lines": lines}
