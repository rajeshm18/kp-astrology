"""Life timeline (batch 1): the client's Vimshottari mahadashas and bhuktis laid out by age.

Pure function over the engine's dasha (kp.dasha.vimshottari output); no new astrology. Ages are calendar
years since birth (365.2425 days); period boundaries are the engine's own.
"""
from __future__ import annotations

from typing import Optional

YEAR = 365.2425


def _age(jd: float, birth_jd: float) -> float:
    return round((jd - birth_jd) / YEAR, 3)


def timeline_data(chart: dict, now_jd: float, flags: Optional[list[dict]] = None) -> dict:
    d = chart["dasha"]
    birth_jd = chart["moment"]["jd_ut"]
    mds = d["mahadashas"]
    end_jd = mds[-1]["end_jd"]
    out_mds = []
    for md in mds:
        if md["end_jd"] <= birth_jd:
            continue
        s = max(md["start_jd"], birth_jd)
        bh = []
        for b in md.get("antardashas") or []:
            if b["end_jd"] <= birth_jd:
                continue
            bs = max(b["start_jd"], birth_jd)
            bh.append({"lord": b["lords"][1], "lords": b["lords"], "start": b["start"], "end": b["end"],
                       "start_jd": b["start_jd"], "end_jd": b["end_jd"], "before_birth": b["start_jd"] < birth_jd,
                       "start_age": _age(bs, birth_jd), "end_age": _age(b["end_jd"], birth_jd),
                       "current": b["start_jd"] <= now_jd < b["end_jd"]})
        out_mds.append({"lord": md["lords"][0], "start": md["start"], "end": md["end"],
                        "start_jd": md["start_jd"], "end_jd": md["end_jd"],
                        "before_birth": md["start_jd"] < birth_jd,
                        "start_age": _age(s, birth_jd), "end_age": _age(md["end_jd"], birth_jd),
                        "years_in_life": round((md["end_jd"] - s) / d["year_days"], 3),
                        "full_years": round((md["end_jd"] - md["start_jd"]) / d["year_days"], 3),
                        "current": md["start_jd"] <= now_jd < md["end_jd"], "bhuktis": bh})
    return {"birth": chart["moment"]["local"], "birth_jd": birth_jd, "end_jd": end_jd,
            "end": mds[-1]["end"], "end_age": _age(end_jd, birth_jd), "now_jd": now_jd,
            "now_age": _age(now_jd, birth_jd) if birth_jd <= now_jd < end_jd else None,
            "balance": d["balance"], "year_days": d["year_days"], "mahadashas": out_mds,
            "flags": flags or []}
