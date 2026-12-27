"""Swiss Ephemeris wrapper: ayanamsa, sidereal planets, Placidus cusps."""
from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import swisseph as swe

from .settings import Settings
from .subdivision import describe, norm360

PLANETS = [("Sun", swe.SUN), ("Moon", swe.MOON), ("Mars", swe.MARS), ("Mercury", swe.MERCURY),
           ("Jupiter", swe.JUPITER), ("Venus", swe.VENUS), ("Saturn", swe.SATURN)]
PLANET_ORDER = [p for p, _ in PLANETS] + ["Rahu", "Ketu"]

_SWE_MODES = {"kp_old": swe.SIDM_KRISHNAMURTI, "kp_vp291": swe.SIDM_KRISHNAMURTI_VP291,
              "lahiri": swe.SIDM_LAHIRI}

# New KP Ayanamsa (K. Balachandran, KP & Astrology Year Book 2003), as quoted at
# http://tech-hermit.blogspot.com/2011/02/new-kp-ayanamsa-formula.html :
#   NKPA = B + (T*P + T*T*A) / 3600   [degrees]
#   B = 22deg22'30" on 15 Apr 1900 (5:30 IST = 00:00 UT), T = years since then,
#   P = 50.2388475"/yr (Newcomb), A = 0.000111"/yr^2.
# The source defines T = Y - 1900 for whole years; we use a continuous T measured in
# tropical years (365.242199 d) from 1900-04-15 00:00 UT. This is a mean ayanamsa.
NKPA_EPOCH_JD = swe.julday(1900, 4, 15, 0.0)   # 1900-04-15 00:00 UT
NKPA_B = 22 + 1350 / 3600
NKPA_P = 50.2388475
NKPA_A = 0.000111
TROPICAL_YEAR = 365.242199


class PlacidusError(ValueError):
    """Placidus cusps are undefined (polar latitudes)."""


def ephe_flag(settings: Settings) -> int:
    """Use Swiss Ephemeris .se1 files if present in settings.ephe_path, else built-in Moshier."""
    p = Path(settings.ephe_path)
    if p.is_dir() and any(p.glob("*.se1")):
        swe.set_ephe_path(str(p))
        return swe.FLG_SWIEPH
    return swe.FLG_MOSEPH


def kp_new_ayanamsa(jd_ut: float) -> float:
    t = (jd_ut - NKPA_EPOCH_JD) / TROPICAL_YEAR
    return NKPA_B + (t * NKPA_P + t * t * NKPA_A) / 3600


def ayanamsa(jd_ut: float, settings: Settings, flag: int) -> float:
    """Value (degrees) to subtract from true-equinox tropical longitudes."""
    nut_lon = swe.calc_ut(jd_ut, swe.ECL_NUT, flag)[0][2]
    a = settings.ayanamsa
    if a == "kp_new":
        mean = kp_new_ayanamsa(jd_ut)
    elif a == "custom" and settings.custom_value is not None:
        mean = settings.custom_value
    else:
        if a == "custom":
            swe.set_sid_mode(swe.SIDM_USER, settings.custom_t0_jd, settings.custom_ayan_t0)
        else:
            swe.set_sid_mode(_SWE_MODES[a])
        mean = swe.get_ayanamsa_ex_ut(jd_ut, flag | swe.FLG_NONUT)[1]
    return mean + (nut_lon if settings.ayanamsa_nutation else 0.0)


def true_obliquity(jd_ut: float, flag: int) -> float:
    return swe.calc_ut(jd_ut, swe.ECL_NUT, flag)[0][0]


def planets(jd_ut: float, settings: Settings, flag: int, ayan: float) -> dict[str, dict]:
    out = {}
    for name, pid in PLANETS + [("Rahu", swe.MEAN_NODE if settings.node == "mean" else swe.TRUE_NODE)]:
        xx = swe.calc_ut(jd_ut, pid, flag | swe.FLG_SPEED)[0]
        out[name] = _planet(name, norm360(xx[0] - ayan), xx[3])
    r = out["Rahu"]
    out["Ketu"] = _planet("Ketu", norm360(r["longitude"] + 180.0), r["speed"])
    return out


def _planet(name: str, lon: float, speed: float) -> dict:
    d = {"planet": name, **describe(lon), "speed": speed, "retrograde": speed < 0}
    d["longitude"] = lon      # keep the full-precision float
    return d


def _cusps_list(c) -> list[float]:
    # this build returns 13 values with a leading 0.0 (1-indexed); standard pyswisseph returns 12
    c = list(c)
    if len(c) == 13:
        c = c[1:]
    if len(c) != 12:
        raise RuntimeError(f"unexpected cusp tuple length {len(c)}")
    return c


def placidus_tropical(jd_ut: float, lat: float, lon: float, flag: int) -> tuple[list[float], float]:
    """Tropical Placidus cusps 1..12 and ARMC."""
    try:
        c, ascmc = swe.houses_ex(jd_ut, lat, lon, b"P", flag & (swe.FLG_SWIEPH | swe.FLG_MOSEPH))
    except swe.Error as e:
        raise PlacidusError(f"Placidus houses cannot be computed at latitude {lat:.4f}: {e}") from e
    return _cusps_list(c), ascmc[2]


def placidus_from_armc(armc: float, lat: float, eps: float) -> list[float]:
    try:
        c, _ = swe.houses_armc(armc, lat, eps, b"P")
    except swe.Error as e:
        raise PlacidusError(f"Placidus houses cannot be computed at latitude {lat:.4f}: {e}") from e
    return _cusps_list(c)


def cusp_records(sidereal_cusps: list) -> list[dict]:
    out = []
    for i, c in enumerate(sidereal_cusps, start=1):
        d = {"house": i, **describe(c)}
        if not isinstance(c, Fraction):
            d["longitude"] = c
        out.append(d)
    return out


def house_of(lon, cusps: list) -> int:
    """KP house (1..12): house h runs from cusp h (inclusive) to cusp h+1 (exclusive).
    Done in exact arithmetic so every longitude lands in exactly one house."""
    x = Fraction(lon) % 360
    cs = [Fraction(c) % 360 for c in cusps]
    for h in range(12):
        a, b = cs[h], cs[(h + 1) % 12]
        if (x - a) % 360 < (b - a) % 360:
            return h + 1
    raise RuntimeError("longitude not in any house (degenerate cusps)")
