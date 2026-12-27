"""Transit positions and planetary stations (additive; used by horary 9.1A and transit refinement 9.5)."""
from __future__ import annotations

from typing import Optional

import swisseph as swe

from .ephemeris import PLANETS, ayanamsa, ephe_flag, house_of, planets as _planets
from .settings import Settings
from .subdivision import describe

_IDS = dict(PLANETS)


def positions(jd_ut: float, settings: Optional[Settings] = None, natal_cusps: Optional[list] = None) -> list[dict]:
    """Sidereal positions of the nine planets at jd_ut with sign/star/sub lords; with natal cusp
    longitudes, also the natal (Placidus) house each falls in."""
    settings = settings or Settings()
    flag = ephe_flag(settings)
    ayan = ayanamsa(jd_ut, settings, flag)
    pl = _planets(jd_ut, settings, flag, ayan)
    out = []
    for p in pl.values():
        row = dict(p)
        if natal_cusps:
            row["natal_house"] = house_of(p["longitude"], natal_cusps)
        out.append(row)
    return out


def sidereal_longitude(planet: str, jd_ut: float, settings: Settings, flag: int) -> float:
    ayan = ayanamsa(jd_ut, settings, flag)
    if planet in ("Rahu", "Ketu"):
        pid = swe.MEAN_NODE if settings.node == "mean" else swe.TRUE_NODE
        lon = swe.calc_ut(jd_ut, pid, flag)[0][0] - ayan
        return (lon + (180.0 if planet == "Ketu" else 0.0)) % 360
    return (swe.calc_ut(jd_ut, _IDS[planet], flag)[0][0] - ayan) % 360


def _speed(planet: str, jd: float, flag: int) -> float:
    return swe.calc_ut(jd, _IDS[planet], flag | swe.FLG_SPEED)[0][3]


def station_direct(planet: str, jd_ut: float, settings: Optional[Settings] = None,
                   max_days: float = 400.0) -> Optional[float]:
    """JD (UT) at which a retrograde planet turns direct (speed crosses zero upwards) after jd_ut.
    None if it is not retrograde at jd_ut, is a node or the Sun/Moon, or no station within max_days."""
    if planet not in _IDS or planet in ("Sun", "Moon"):
        return None
    settings = settings or Settings()
    flag = ephe_flag(settings)
    if _speed(planet, jd_ut, flag) >= 0:
        return None
    a = jd_ut
    step = 1.0
    t = a
    while t - jd_ut < max_days:
        t2 = t + step
        if _speed(planet, t2, flag) >= 0:
            lo, hi = t, t2
            for _ in range(40):
                mid = (lo + hi) / 2
                if _speed(planet, mid, flag) >= 0:
                    hi = mid
                else:
                    lo = mid
            return hi
        t = t2
    return None


def segments(planet: str, start_jd: float, end_jd: float, settings: Optional[Settings] = None,
             level: str = "sub", step: Optional[float] = None) -> list[dict]:
    """Consecutive spans in [start_jd, end_jd) during which a fast, direct-moving body (Sun or Moon)
    stays in one nakshatra (level='star') or one KP sub (level='sub'). Each span:
    {start_jd, end_jd, nakshatra, star_lord, sub_lord}."""
    from .subdivision import NAK_SPAN, SUB_TABLE_249, lord_chain, NAKSHATRAS
    settings = settings or Settings()
    if level == "star":
        bounds = [k * NAK_SPAN / 3600 for k in range(27)]
    else:
        bounds = sorted({float(r["start_arcsec"]) / 3600 for r in SUB_TABLE_249})
    if step is None:
        step = {"Sun": 0.5, "Moon": 0.04 if level == "sub" else 0.25}.get(planet, 0.5)
    times = [start_jd] + [t for t, _ in ingress_times(planet, start_jd, end_jd, bounds, settings, step)] + [end_jd]
    flag = ephe_flag(settings)
    out = []
    for a, b in zip(times, times[1:]):
        if b - a <= 1e-9:
            continue
        lon = sidereal_longitude(planet, (a + b) / 2, settings, flag)
        sl, sub = lord_chain(lon, 2)
        nak = NAKSHATRAS[int(lon * 3600 // NAK_SPAN)]
        if out and (out[-1]["nakshatra"], out[-1]["star_lord"], out[-1]["sub_lord"]) == (nak, sl, sub) \
                and abs(out[-1]["end_jd"] - a) < 1e-12:            # a sub split only by a sign boundary
            out[-1]["end_jd"] = b
            continue
        out.append({"start_jd": a, "end_jd": b, "nakshatra": nak, "star_lord": sl, "sub_lord": sub})
    return out


def ingress_times(planet: str, start_jd: float, end_jd: float, boundaries_deg: list, settings: Settings,
                  step: float) -> list[tuple]:
    """Times in [start_jd, end_jd) at which `planet`'s sidereal longitude crosses any of the
    boundaries (degrees, sorted), for fast direct-moving bodies (Sun, Moon). Returns
    [(jd, boundary_index)]. Found by sampling every `step` days and bisecting each crossing."""
    flag = ephe_flag(settings)
    import bisect
    bs = sorted(b % 360 for b in boundaries_deg)

    def seg(lon):
        return bisect.bisect_right(bs, lon) % len(bs)

    out = []
    t = start_jd
    lon0 = sidereal_longitude(planet, t, settings, flag)
    s0 = seg(lon0)
    while t < end_jd:
        t2 = min(t + step, end_jd)
        s2 = seg(sidereal_longitude(planet, t2, settings, flag))
        if s2 != s0:
            lo, hi = t, t2
            for _ in range(30):
                mid = (lo + hi) / 2
                if seg(sidereal_longitude(planet, mid, settings, flag)) == s0:
                    lo = mid
                else:
                    hi = mid
            out.append((hi, s2))
            s0 = s2
        t = t2
    return out
