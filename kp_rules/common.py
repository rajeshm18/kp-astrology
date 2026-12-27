"""Chart access helpers and Rahu/Ketu agency (protocol §9.3 / 9.3A)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import Optional, Sequence
from zoneinfo import ZoneInfo

from kp.timeutil import fixed_offset, jd_from_datetime

from .verdict import classify

NODES = ("Rahu", "Ketu")
TIER_NAMES = {1: "conjunction", 2: "aspect", 3: "star lord", 4: "sign lord"}

BARREN_SIGNS = ("Aries", "Gemini", "Leo", "Virgo")
MOVABLE = ("Aries", "Cancer", "Libra", "Capricorn")
FIXED = ("Taurus", "Leo", "Scorpio", "Aquarius")
DUAL = ("Gemini", "Virgo", "Sagittarius", "Pisces")


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def planets(chart: dict) -> dict:
    return {p["planet"]: p for p in chart["planets"]}


def sig_houses(chart: dict) -> dict:
    """planet -> all_houses (the benchmark software's 'House Significators' column)."""
    return {r["planet"]: list(r["all_houses"]) for r in chart["significators"]["planets"]}


def cusp(chart: dict, n: int) -> dict:
    return chart["cusps"][n - 1]


def chart_tz(chart: dict) -> tzinfo:
    label = chart["moment"]["timezone"]
    if label.startswith("manual offset"):
        return fixed_offset(chart["moment"]["utc_offset_hours"])
    try:
        return ZoneInfo(label.split(",")[0].strip())
    except Exception:
        return fixed_offset(chart["moment"]["utc_offset_hours"])


def local_midnight_jd(d: date, tz: tzinfo) -> float:
    return jd_from_datetime(datetime.combine(d, time(0, 0)).replace(tzinfo=tz))


def add_years(d: date, years: float) -> date:
    if float(years).is_integer():
        y = d.year + int(years)
        try:
            return d.replace(year=y)
        except ValueError:                   # 29 Feb -> 28 Feb
            return d.replace(year=y, day=28)
    return d + timedelta(days=round(float(years) * 365.2425))


def direction(houses: Sequence[int], fav, unfav) -> str:
    f, u, _ = classify(houses, fav, unfav)
    if len(f) > len(u):
        return "favorable"
    if len(u) > len(f):
        return "unfavorable"
    return "mixed" if f else "neutral"


def node_resolution(chart: dict, node: str, fav: Optional[Sequence[int]] = None,
                    unfav: Optional[Sequence[int]] = None) -> dict:
    """Which planets the node represents (priority conjunction -> aspect -> star lord -> sign lord)
    and the houses used for it: the node's own all_houses + the deciding (highest-priority)
    agent's all_houses. Lower-priority agents are listed; with a grouping given, an agent whose
    houses lean the opposite way to the deciding agent's is a conflict flag only (9.3A)."""
    na = chart["node_agency"][node]
    sig = sig_houses(chart)
    agents, seen = [], set()
    tiers = ([(1, c["planet"], c.get("separation_deg")) for c in sorted(na["conjunct_same_sign"],
                                                                         key=lambda c: c["separation_deg"])]
             + [(2, p, None) for p in na["aspected_by"]]
             + [(3, na["star_lord"], None), (4, na["sign_lord"], None)])
    for tier, p, sep in tiers:
        if p in seen:
            continue
        seen.add(p)
        agents.append({"planet": p, "tier": tier, "via": TIER_NAMES[tier], "separation_deg": sep,
                       "houses": list(sig[p])})
    deciding = agents[0]
    own = list(sig[node])
    effective = sorted(set(own) | set(deciding["houses"]))
    flags = []
    have_group = fav is not None and unfav is not None
    dec_dir = direction(deciding["houses"], fav, unfav) if have_group else None
    for i, a in enumerate(agents):
        a["direction"] = direction(a["houses"], fav, unfav) if have_group else None
        if i == 0:
            a["role"] = "deciding agent (houses merged)"
            continue
        if have_group and {a["direction"], dec_dir} == {"favorable", "unfavorable"}:
            a["role"] = "conflicting lower-priority agent (flag only)"
            flags.append(f"{node}: lower-priority agent {a['planet']} ({a['via']}) leans {a['direction']} "
                         f"(houses {a['houses']}) against the deciding agent {deciding['planet']} "
                         f"({deciding['via']}, {dec_dir}) — flag only")
        else:
            a["role"] = "lower-priority agent (listed, not merged)"
    text = (f"{node} represents {', '.join(a['planet'] + ' (' + a['via'] + ')' for a in agents)}; "
            f"deciding agent {deciding['planet']} by {deciding['via']}"
            + (f" ({deciding['separation_deg']:.1f}° apart)" if deciding.get("separation_deg") is not None else "")
            + f" → houses used = own {own} ∪ {deciding['planet']} {deciding['houses']} = {effective}")
    basis = ("conjunction/aspect agency applied (engine supplies same-sign conjunctions and sign aspects)"
             if deciding["tier"] <= 2 else
             "no conjunction/aspect agent → star-lord agency applied")
    return {"node": node, "own_houses": own, "agents": agents, "deciding": deciding["planet"],
            "deciding_via": deciding["via"], "effective_houses": effective, "flags": flags,
            "text": text, "basis": basis}


def houses_for(chart: dict, planet: str, fav=None, unfav=None) -> tuple[list, Optional[dict]]:
    """Houses signified by a planet; for Rahu/Ketu with 9.3 agency applied."""
    if planet in NODES:
        r = node_resolution(chart, planet, fav, unfav)
        return r["effective_houses"], r
    return sig_houses(chart)[planet], None


def badhaka_house(asc_sign: str) -> tuple[int, str]:
    if asc_sign in MOVABLE:
        return 11, "movable"
    if asc_sign in FIXED:
        return 9, "fixed"
    return 7, "dual"


def iso_date(iso: str) -> str:
    return iso[:10]


def today_in(tz: tzinfo) -> date:
    return datetime.now(timezone.utc).astimezone(tz).date()
