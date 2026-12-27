"""Ruling-planet confirmation (protocol §9.7): confirms or cautions, never overrides."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from kp import Settings, compute_chart

from .common import NODES


def ruling_at(when: datetime, lat: float, lon: float, tz_spec, settings: Optional[Settings] = None,
              label: str = "") -> dict:
    """Engine ruling planets (LSRD) for a moment/place, plus the node signs needed for node
    substitution and the retrograde state of each planet at that moment."""
    c = compute_chart("RP", when.date().isoformat(), when.time().replace(microsecond=0).isoformat(),
                      lat, lon, tz_spec, settings)
    rp = c["ruling_planets"]
    pls = {p["planet"]: p for p in c["planets"]}
    return {"moment": rp["moment"], "place": {"label": label, "lat": lat, "lon": lon},
            "L": rp["lagna_sign_lord"], "S": rp["moon_star_lord"], "R": rp["moon_sign_lord"], "D": rp["day_lord"],
            "day": rp["day"],
            "node_sign_lords": {n: pls[n]["sign_lord"] for n in NODES},
            "node_signs": {n: pls[n]["sign"] for n in NODES},
            "retrograde": sorted(p for p, x in pls.items() if x["retrograde"] and p not in NODES)}


def ruling_for_horary(chart: dict) -> dict:
    """RP of the horary judgement moment at the judgement place (gap-fill H3: L = the ascendant
    actually rising then, not the number-derived horary ascendant)."""
    from kp.timeutil import fixed_offset
    m = chart["moment"]
    when = datetime.fromisoformat(m["local"])
    settings = Settings(**{k: v for k, v in chart["settings"].items() if k in Settings.__dataclass_fields__})
    loc = chart["location"]
    r = ruling_at(when, loc["latitude"], loc["longitude"], fixed_offset(m["utc_offset_hours"]), settings,
                  label="horary judgement place")
    r["source"] = "moment of judgement (horary)"
    return r


def confirm(rp: dict, chain_planets: list, primary: Optional[dict]) -> dict:
    base = [("L", "Lagna lord", rp["L"]), ("S", "Moon's star lord", rp["S"]),
            ("R", "Moon's rashi lord", rp["R"]), ("D", "Day lord", rp["D"])]
    final, subs = [], []
    for key, name, p in base:
        node = next((n for n in NODES if rp["node_sign_lords"][n] == p), None)
        if node:
            subs.append(f"{node} occupies {rp['node_signs'][node]} (sign of {p}) → {node} replaces {p} as {key}")
            final.append({"key": key, "name": name, "planet": node, "replaces": p})
        else:
            final.append({"key": key, "name": name, "planet": p, "replaces": None})
    rp_set = []
    for x in final:
        if x["planet"] not in rp_set:
            rp_set.append(x["planet"])
    retro = [p for p in rp_set if p in rp["retrograde"]]
    timing_set = [p for p in rp_set if p not in retro]
    chain_match = [p for p in rp_set if p in chain_planets]
    dba_planets = list(dict.fromkeys(primary["lords"])) if primary else []
    dba_match = [p for p in timing_set if p in dba_planets]
    if not primary:
        timing_res = "No primary window — timing confirmation not applicable."
        status = "N/A"
    elif dba_match:
        status = "CONFIRMS"
        timing_res = (f"RP {', '.join(dba_match)} match the primary window's D-B-A planets "
                      f"{dba_planets} → timing confirmed (RP confirms, never decides).")
    else:
        status = "CAUTION"
        timing_res = (f"No RP matches the primary window's D-B-A planets {dba_planets} → caution flag; "
                      f"the D-B-A verdict stands (RP never overrides).")
    return {"rp": final, "rp_set": rp_set, "substitutions": subs, "retrograde_rp": retro,
            "retrograde_note": (f"Retrograde RP {', '.join(retro)}: used for promise confirmation only, not for "
                                f"timing (class-notes convention)." if retro else ""),
            "chain_match": chain_match,
            "promise_line": (f"RP {', '.join(chain_match)} appear in the CSL chain → promise confirmation."
                             if chain_match else "No RP appears in the CSL chain → caution flag (no override)."),
            "status": status, "timing_line": timing_res,
            "moment": rp["moment"], "place": rp["place"], "day": rp["day"], "source": rp.get("source", "")}
