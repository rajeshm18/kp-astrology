"""Top-level API: compute_chart, ruling_planets, horary_chart."""
from __future__ import annotations

from datetime import date, datetime, time
from fractions import Fraction
from typing import Optional, Union

import swisseph as swe

from . import dasha as _dasha
from .ephemeris import (PlacidusError, ayanamsa, cusp_records, ephe_flag, house_of, placidus_from_armc,
                        placidus_tropical, planets as _planets, true_obliquity)
from .settings import Settings
from .significators import house_significators, node_agency, planet_significators
from .subdivision import dms, horary_ascendant, norm360
from .timeutil import TzSpec, local_to_aware, make_moment, parse_tz

WEEKDAY_LORDS = ["Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Sun"]  # Mon..Sun
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _aware(when: datetime, tz_or_offset: Optional[TzSpec]) -> datetime:
    if tz_or_offset is not None:          # an explicit tz / manual offset overrides
        return when.replace(tzinfo=parse_tz(tz_or_offset))
    if when.tzinfo is None:
        raise ValueError("naive datetime: pass tz_or_offset")
    return when


def _assemble(kind, name, moment, lat, lon, settings, flag, ayan, pl, cusps_sid, extra=None) -> dict:
    cusps = cusp_records(cusps_sid)
    for p in pl.values():
        p["house"] = house_of(p["longitude"], cusps_sid)
    return {
        "kind": kind,
        "name": name,
        "moment": moment.to_dict(),
        "location": {"latitude": lat, "longitude": lon},
        "settings": settings.to_dict(),
        "ephemeris": "Swiss Ephemeris files" if flag & swe.FLG_SWIEPH else "Moshier (built-in)",
        "ayanamsa": {"name": settings.ayanamsa, "value": ayan, "dms": dms(ayan)},
        **(extra or {}),
        "planets": list(pl.values()),
        "cusps": cusps,
    }


def _add_analysis(chart: dict) -> dict:
    pl = {p["planet"]: p for p in chart["planets"]}
    chart["significators"] = {"houses": house_significators(pl, chart["cusps"]),
                              "planets": planet_significators(pl, chart["cusps"])}
    chart["node_agency"] = node_agency(pl, chart["cusps"])
    return chart


def compute_chart(name: str, date_: Union[str, date], time_: Union[str, time], lat: float, lon: float,
                  tz_or_offset: TzSpec, settings: Optional[Settings] = None) -> dict:
    """Natal KP chart. tz_or_offset: IANA name or a UTC offset in hours (manual offsets are
    used verbatim, e.g. 5.5 for IST, 5.8833 for Bombay time, or an LMT value)."""
    settings = settings or Settings()
    moment = make_moment(local_to_aware(date_, time_, tz_or_offset))
    flag = ephe_flag(settings)
    ayan = ayanamsa(moment.jd_ut, settings, flag)
    pl = _planets(moment.jd_ut, settings, flag, ayan)
    trop, _ = placidus_tropical(moment.jd_ut, lat, lon, flag)
    chart = _assemble("natal", name, moment, lat, lon, settings, flag, ayan, pl,
                      [norm360(c - ayan) for c in trop])
    _add_analysis(chart)
    chart["ruling_planets"] = _ruling(moment, lat, lon, chart, flag)
    chart["dasha"] = _dasha.vimshottari(pl["Moon"]["longitude"], moment.jd_ut, settings.year_days,
                                        moment.local.tzinfo)
    chart["dasha"]["current"] = _dasha.period_at(chart["dasha"], moment.jd_ut, 3, moment.local.tzinfo)
    return chart


# ---------------------------------------------------------------- ruling planets
def _sunrise(local_date: date, tz, lat, lon, flag) -> Optional[float]:
    midnight = make_moment(datetime.combine(local_date, time(0, 0)).replace(tzinfo=tz)).jd_ut
    res, tret = swe.rise_trans(midnight, swe.SUN, swe.CALC_RISE, (lon, lat, 0.0), 0.0, 0.0, flag)
    return tret[0] if res == 0 else None


def _day_lord(moment, lat, lon, flag) -> dict:
    """Hindu weekday runs sunrise to sunrise: before local sunrise the previous weekday rules.
    Sunrise = upper limb with standard refraction (Swiss Ephemeris default)."""
    d = moment.local.date()
    sr = _sunrise(d, moment.local.tzinfo, lat, lon, flag)
    wd = moment.local.weekday()
    before = sr is not None and moment.jd_ut < sr
    if before:
        wd = (wd - 1) % 7
    return {"weekday": WEEKDAY_NAMES[wd], "lord": WEEKDAY_LORDS[wd],
            "sunrise_jd_ut": sr, "before_sunrise": before,
            "note": None if sr is not None else "no sunrise (polar day/night): civil weekday used"}


def _ruling(moment, lat, lon, chart, flag) -> dict:
    moon = next(p for p in chart["planets"] if p["planet"] == "Moon")
    asc = chart["cusps"][0]
    day = _day_lord(moment, lat, lon, flag)
    return {
        "moment": moment.to_dict(),
        "day": day,
        "day_lord": day["lord"],
        "moon_sign_lord": moon["sign_lord"], "moon_star_lord": moon["star_lord"],
        "moon_sub_lord": moon["sub_lord"],
        "lagna_sign_lord": asc["sign_lord"], "lagna_star_lord": asc["star_lord"],
        "lagna_sub_lord": asc["sub_lord"],
    }


def ruling_planets(when: datetime, lat: float, lon: float, settings: Optional[Settings] = None,
                   tz_or_offset: Optional[TzSpec] = None) -> dict:
    settings = settings or Settings()
    moment = make_moment(_aware(when, tz_or_offset))
    flag = ephe_flag(settings)
    ayan = ayanamsa(moment.jd_ut, settings, flag)
    pl = _planets(moment.jd_ut, settings, flag, ayan)
    trop, _ = placidus_tropical(moment.jd_ut, lat, lon, flag)
    chart = _assemble("rp", "", moment, lat, lon, settings, flag, ayan, pl, [norm360(c - ayan) for c in trop])
    return _ruling(moment, lat, lon, chart, flag)


# ---------------------------------------------------------------- horary
def _solve_armc(target_trop_asc: float, lat: float, eps: float) -> float:
    """ARMC at which the tropical Placidus ascendant equals target (unique: the
    ascendant increases monotonically with ARMC). Grid bracket + bisection."""
    def f(armc):
        return (placidus_from_armc(armc, lat, eps)[0] - target_trop_asc + 180.0) % 360.0 - 180.0
    prev = f(0.0)
    for k in range(1, 361):
        cur = f(float(k))
        if prev <= 0.0 < cur and cur - prev < 90.0:
            lo, hi = float(k - 1), float(k)
            for _ in range(60):
                mid = (lo + hi) / 2
                if f(mid) <= 0.0:
                    lo = mid
                else:
                    hi = mid
            return norm360((lo + hi) / 2)
        prev = cur
    raise PlacidusError("could not find an ARMC producing the horary ascendant")


def horary_chart(number: int, when: datetime, lat: float, lon: float,
                 settings: Optional[Settings] = None, tz_or_offset: Optional[TzSpec] = None,
                 name: str = "Horary") -> dict:
    """KP horary (1-249). Ascendant = exact start of sub `number`. Remaining cusps: the
    Placidus cusps for the sidereal time (ARMC) at which that ascendant degree rises at
    the place (obliquity and ayanamsa of the judgement moment); planets are cast for
    the moment of judgement."""
    settings = settings or Settings()
    moment = make_moment(_aware(when, tz_or_offset))
    flag = ephe_flag(settings)
    ayan = ayanamsa(moment.jd_ut, settings, flag)
    asc_sid: Fraction = horary_ascendant(number)
    armc = _solve_armc(norm360(float(asc_sid) + ayan), lat, true_obliquity(moment.jd_ut, flag))
    trop = placidus_from_armc(armc, lat, true_obliquity(moment.jd_ut, flag))
    cusps_sid: list = [norm360(c - ayan) for c in trop]
    assert abs(((cusps_sid[0] - float(asc_sid)) + 180) % 360 - 180) < 1e-6
    cusps_sid[0] = asc_sid                 # exact: guarantees cusp 1 falls in sub `number`
    pl = _planets(moment.jd_ut, settings, flag, ayan)
    chart = _assemble("horary", name, moment, lat, lon, settings, flag, ayan, pl, cusps_sid,
                      {"horary": {"number": number, "ascendant": float(asc_sid),
                                  "ascendant_dms": dms(asc_sid), "armc": armc}})
    _add_analysis(chart)
    chart["ruling_planets"] = _ruling(moment, lat, lon, chart, flag)
    # Vimshottari dasha from the Moon's position at the moment of judgement (standard KP horary)
    chart["dasha"] = _dasha.vimshottari(pl["Moon"]["longitude"], moment.jd_ut, settings.year_days,
                                        moment.local.tzinfo)
    chart["dasha"]["current"] = _dasha.period_at(chart["dasha"], moment.jd_ut, 3, moment.local.tzinfo)
    chart["dasha"]["basis"] = "Moon at the moment of judgement"
    return chart
