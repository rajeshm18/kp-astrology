"""KP significators (house-wise, planet-wise) and Rahu/Ketu agency.

Conventions:
* House owner = sign lord of the sign in which the house cusp falls. A planet
  "owns" every house whose cusp falls in one of its signs. Rahu/Ketu own nothing.
* Occupancy = KP house (cusp to next cusp), see ephemeris.house_of.
"""
from __future__ import annotations

from .ephemeris import PLANET_ORDER
from .subdivision import SIGNS

NODES = ("Rahu", "Ketu")
# Parashari full aspects counted in signs (7th for all; specials for Mars/Jupiter/Saturn)
SPECIAL_ASPECTS = {"Mars": (4, 7, 8), "Jupiter": (5, 7, 9), "Saturn": (3, 7, 10)}


def _owned(cusps: list[dict]) -> dict[str, list[int]]:
    owned = {p: [] for p in PLANET_ORDER}
    for c in cusps:
        owned[c["sign_lord"]].append(c["house"])
    return owned


def house_significators(planets: dict[str, dict], cusps: list[dict]) -> list[dict]:
    """For each house: A planets in star of occupants, B occupants,
    C planets in star of owner, D owner."""
    out = []
    for c in cusps:
        h = c["house"]
        occ = [p for p in PLANET_ORDER if planets[p]["house"] == h]
        owner = c["sign_lord"]
        out.append({
            "house": h,
            "A_in_star_of_occupants": [p for p in PLANET_ORDER if planets[p]["star_lord"] in occ],
            "B_occupants": occ,
            "C_in_star_of_owner": [p for p in PLANET_ORDER if planets[p]["star_lord"] == owner],
            "D_owner": [owner],
        })
    return out


def planet_significators(planets: dict[str, dict], cusps: list[dict]) -> list[dict]:
    """For each planet: houses via (1) star lord's occupancy, (2) own occupancy,
    (3) star lord's ownership, (4) own ownership.

    Rahu/Ketu own no houses, so (as Nakshatra Gold does) they additionally signify the
    house their sign lord occupies and the houses it owns; these are listed separately
    in `node_sign_lord_houses` and included in `all_houses`. Agency through conjunction
    and aspect is NOT merged here (see node_agency)."""
    owned = _owned(cusps)
    out = []
    for p in PLANET_ORDER:
        sl = planets[p]["star_lord"]
        lv = [[planets[sl]["house"]], [planets[p]["house"]], owned[sl], owned[p]]
        row = {
            "planet": p, "star_lord": sl,
            "L1_star_lord_occupies": lv[0], "L2_occupies": lv[1],
            "L3_star_lord_owns": lv[2], "L4_owns": lv[3],
        }
        if p in NODES:
            lord = planets[p]["sign_lord"]
            extra = sorted({planets[lord]["house"], *owned[lord]})
            row["node_sign_lord"] = lord
            row["node_sign_lord_houses"] = extra
            lv.append(extra)
        row["all_houses"] = sorted({h for level in lv for h in level})
        out.append(row)
    return out


def _aspected_signs(planet: str, sign_idx: int) -> set[int]:
    return {(sign_idx + n - 1) % 12 for n in SPECIAL_ASPECTS.get(planet, (7,))}


def node_agency(planets: dict[str, dict], cusps: list[dict]) -> dict[str, dict]:
    """Rahu/Ketu as agents: planets conjunct (same sign), planets aspecting the node's
    sign (Parashari full sign aspects), the node's sign lord and star lord.
    Each agent is listed with the houses it occupies and owns."""
    owned = _owned(cusps)
    out = {}
    for n in NODES:
        s = SIGNS.index(planets[n]["sign"])
        others = [p for p in PLANET_ORDER if p not in NODES]
        conj = [{"planet": p,
                 "separation_deg": round(abs((planets[p]["longitude"] - planets[n]["longitude"] + 180) % 360 - 180), 4)}
                for p in others if planets[p]["sign"] == planets[n]["sign"]]
        asp = [p for p in others if s in _aspected_signs(p, SIGNS.index(planets[p]["sign"]))]
        agents = {"sign_lord": planets[n]["sign_lord"], "star_lord": planets[n]["star_lord"]}
        agent_names = {c["planet"] for c in conj} | set(asp) | set(agents.values())
        out[n] = {
            "conjunct_same_sign": conj,
            "aspected_by": asp,
            **agents,
            "agent_houses": {p: {"occupies": planets[p]["house"], "owns": owned[p]}
                             for p in PLANET_ORDER if p in agent_names},
        }
    return out
