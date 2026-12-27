"""Nakshatra Gold-style extras computed from an existing chart (additive; nothing in the chart changes).

* fortuna     - Part of Fortune, day/night formula (validated against Nakshatra Gold, see README)
* navamsa     - D9 positions (sign = floor(longitude * 3 / 10) mod 12; degree = longitude * 9 mod 30)
* panchang    - weekday, sunrise, sunset, tithi, nakshatra/pada, yoga, karana, sidereal time
* four_step   - cuspal and planet 4-step tables (RL/STL/SL/SubStl with houses occupied and owned)
* node_represents - "Rahu Represents - ..." lists (conjoined/aspecting planets + sign lord)
* sub_progress - "SL %" (part of the sub already traversed) and "SL in St" (star lord of the sub lord)
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from fractions import Fraction

import swisseph as swe

from .ephemeris import PLANET_ORDER, house_of
from .subdivision import (DASHA_SEQUENCE, DASHA_YEARS, NAK_SPAN, NAKSHATRAS, SIGNS, TOTAL_YEARS, describe,
                          to_arcsec)
from .timeutil import datetime_from_jd, make_moment, parse_tz

NODES = ("Rahu", "Ketu")
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
TITHIS = ["Pratipada", "Dwitiya", "Triteeya", "Chaturthi", "Panchami", "Shasti", "Saptami", "Ashtami", "Navami",
          "Dashami", "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdasi"]
YOGAS = ["Vishkambha", "Priti", "Ayushman", "Saubhagya", "Shobhana", "Atiganda", "Sukarma", "Dhriti", "Shula",
         "Ganda", "Vriddhi", "Dhruva", "Vyaghata", "Harshana", "Vajra", "Siddhi", "Vyatipata", "Variyan", "Parigha",
         "Shiva", "Siddha", "Sadhya", "Shubha", "Shukla", "Brahma", "Indra", "Vaidhriti"]
MOVABLE_KARANAS = ["Bava", "Balava", "Kaulava", "Taitila", "Garaja", "Vanija", "Vishti"]
SUNRISE_CONVENTION = ("Sun's centre at a geometric altitude of −0°50′ (34′ refraction + 16′ semi-diameter, no "
                      "atmospheric model), for the civil date of the chart at its place")


def _pl(chart: dict) -> dict:
    return {p["planet"]: p for p in chart["planets"]}


def _tz(chart: dict):
    return parse_tz(chart["moment"]["utc_offset_hours"])


# ------------------------------------------------------------------ Fortuna
def fortuna(chart: dict) -> dict:
    """Part of Fortune. Day birth (Sun above the horizon = Sun in KP houses 7-12):
    Asc + Moon - Sun; night birth: Asc + Sun - Moon. This reproduces Nakshatra Gold's
    Fortuna sign (Rasi chart) and house (Bhav Chalit) in all six reference charts; the
    day-only formula (protocol kb-map, Class 13) does not for night births."""
    pl = _pl(chart)
    asc, sun, moon = chart["cusps"][0]["longitude"], pl["Sun"]["longitude"], pl["Moon"]["longitude"]
    day = pl["Sun"]["house"] >= 7
    lon = (asc + moon - sun) % 360 if day else (asc + sun - moon) % 360
    d = describe(lon)
    d["longitude"] = lon
    cusps = [c["longitude"] for c in chart["cusps"]]
    return {"planet": "Fortuna", **d, "house": house_of(lon, cusps), "day_birth": day,
            "formula": ("day birth (Sun above the horizon): Ascendant + Moon − Sun" if day else
                        "night birth (Sun below the horizon): Ascendant + Sun − Moon"),
            "day_formula_longitude": (asc + moon - sun) % 360}


# ------------------------------------------------------------------ Navamsa (D9)
def d9_longitude(lon: float) -> float:
    return (lon * 9) % 360


def navamsa(chart: dict, include_fortuna: bool = True) -> dict:
    asc = chart["cusps"][0]["longitude"]
    rows = []
    for p in chart["planets"]:
        L = d9_longitude(p["longitude"])
        rows.append({"planet": p["planet"], "longitude": L, "sign": SIGNS[int(L // 30)],
                     "retrograde": p["retrograde"], "natal_sign": p["sign"]})
    out = {"ascendant": {"longitude": d9_longitude(asc), "sign": SIGNS[int(d9_longitude(asc) // 30)]},
           "planets": rows, "rule": "D9 sign = floor(longitude × 3 / 10) mod 12 (each 3°20′ navamsa; movable signs "
                                    "start from the sign itself, fixed from the 9th, dual from the 5th)"}
    if include_fortuna:
        f = fortuna(chart)
        L = d9_longitude(f["longitude"])
        out["fortuna"] = {"longitude": L, "sign": SIGNS[int(L // 30)]}
    return out


# ------------------------------------------------------------------ panchang
def _rise_set(local_date: date, tz, lat: float, lon: float, flag: int) -> tuple:
    mid = make_moment(datetime.combine(local_date, time(0, 0)).replace(tzinfo=tz)).jd_ut
    fl = swe.BIT_DISC_CENTER | swe.BIT_NO_REFRACTION
    out = []
    for ev in (swe.CALC_RISE, swe.CALC_SET):
        res, tret = swe.rise_trans_true_hor(mid, swe.SUN, ev | fl, (lon, lat, 0.0), 0.0, 0.0, -50 / 60, flag)
        out.append(tret[0] if res == 0 else None)
    return tuple(out)


def _hms(seconds: float) -> str:
    s = int(round(seconds)) % 86400
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


def panchang(chart: dict) -> dict:
    from .ephemeris import ephe_flag
    from .settings import Settings
    st = chart.get("settings") or {}
    flag = ephe_flag(Settings(**{k: v for k, v in st.items() if k in Settings.__dataclass_fields__}))
    pl = _pl(chart)
    tz = _tz(chart)
    jd = chart["moment"]["jd_ut"]
    lat, lon = chart["location"]["latitude"], chart["location"]["longitude"]
    local = datetime.fromisoformat(chart["moment"]["local"])
    rise, sset = _rise_set(local.date(), tz, lat, lon, flag)
    civil_wd = local.weekday()
    hindu_wd = civil_wd if rise is None or jd >= rise else (civil_wd - 1) % 7
    sun, moon = pl["Sun"]["longitude"], pl["Moon"]["longitude"]
    el = (moon - sun) % 360
    t = int(el // 12)                                    # 0..29
    if t == 14:
        tname, paksha = "Purnima", "Shukla Paksha"
    elif t == 29:
        tname, paksha = "Amavasya", "Krishna Paksha"
    else:
        tname, paksha = TITHIS[t % 15], "Shukla Paksha" if t < 15 else "Krishna Paksha"
    y = int(((sun + moon) % 360) // (360 / 27))
    k = int(el // 6)                                     # 0..59 half-tithis
    if k == 0:
        karana = "Kimstughna"
    elif k >= 57:
        karana = ["Shakuni", "Chatushpada", "Naga"][k - 57]
    else:
        karana = MOVABLE_KARANAS[(k - 1) % 7]
    lst_h = (swe.sidtime(jd) + lon / 15) % 24
    mo = pl["Moon"]

    def fmt(j):
        return datetime_from_jd(j, tz).isoformat() if j is not None else None
    return {
        "weekday": WEEKDAYS[hindu_wd], "civil_weekday": WEEKDAYS[civil_wd],
        "weekday_note": ("born before sunrise: the Hindu weekday is the previous day" if hindu_wd != civil_wd else ""),
        "sunrise": fmt(rise), "sunset": fmt(sset), "sunrise_convention": SUNRISE_CONVENTION,
        "tithi": {"number": t + 1, "paksha": paksha, "name": tname, "text": f"{paksha} - {tname}",
                  "elapsed_percent": round((el % 12) / 12 * 100, 2)},
        "nakshatra": {"name": mo["nakshatra"], "pada": mo["pada"], "lord": mo["star_lord"],
                      "text": f"{mo['nakshatra']} - pada {mo['pada']}"},
        "yoga": {"number": y + 1, "name": YOGAS[y]},
        "karana": {"number": k + 1, "name": karana},
        "sidereal_time": _hms(lst_h * 3600),
        "sidereal_time_note": "local apparent sidereal time at the chart moment (Greenwich apparent + longitude), "
                              "rounded to the second",
    }


# ------------------------------------------------------------------ four-step tables
def _owned(chart: dict) -> dict:
    owned = {p: [] for p in PLANET_ORDER}
    for c in chart["cusps"]:
        owned[c["sign_lord"]].append(c["house"])
    return owned


def _step(chart, owned, p) -> dict:
    pl = _pl(chart)
    own = owned[pl[p]["sign_lord"]] if p in NODES else owned[p]
    return {"planet": p, "in": pl[p]["house"], "owns": list(own)}


def four_step(chart: dict) -> dict:
    """Nakshatra Gold 'KP Four Step Tables'. Cusp row: RL (sign lord), STL (star lord), SL (sub lord),
    SubStl (star lord of the sub lord). Planet row: the planet, its STL, its SL, and its SL's STL.
    Each with the house it occupies (In) and the houses it owns; for Rahu/Ketu 'owns' = the houses
    owned by the node's sign lord (as Nakshatra Gold prints them)."""
    pl = _pl(chart)
    owned = _owned(chart)
    cusps = []
    for c in chart["cusps"]:
        sub = c["sub_lord"]
        cusps.append({"cusp": c["house"], "RL": _step(chart, owned, c["sign_lord"]),
                      "STL": _step(chart, owned, c["star_lord"]), "SL": _step(chart, owned, sub),
                      "SubStl": _step(chart, owned, pl[sub]["star_lord"])})
    planets = []
    for p in PLANET_ORDER:
        sub = pl[p]["sub_lord"]
        planets.append({"planet": p, "Pla": _step(chart, owned, p), "STL": _step(chart, owned, pl[p]["star_lord"]),
                        "SL": _step(chart, owned, sub), "SubStl": _step(chart, owned, pl[sub]["star_lord"])})
    return {"cusps": cusps, "planets": planets,
            "note": "In = KP (Placidus) house occupied; Owns = houses whose cusp falls in the planet's signs; "
                    "Rahu/Ketu: houses owned by their sign lord."}


# ------------------------------------------------------------------ Rahu / Ketu represent
def node_represents(chart: dict) -> dict:
    """Nakshatra Gold wording: 'Rahu Represents - Mars, Jupiter, Venus Sun' = planets conjoined
    with (same sign) or aspecting (Parashari sign aspects) the node, in planet order, then the
    node's sign lord. Uses the engine's node_agency data."""
    out = {}
    order = list(PLANET_ORDER)
    for n in NODES:
        a = chart["node_agency"][n]
        assoc = sorted({c["planet"] for c in a["conjunct_same_sign"]} | set(a["aspected_by"]), key=order.index)
        text = f"{n} Represents - " + (", ".join(assoc) + " " if assoc else " ") + a["sign_lord"]
        out[n] = {"conjoined_or_aspecting": assoc,
                  "conjoined": [c["planet"] for c in a["conjunct_same_sign"]], "aspecting": a["aspected_by"],
                  "sign_lord": a["sign_lord"], "star_lord": a["star_lord"], "text": text,
                  "short": f"{n} : {_ab(a['sign_lord'])} / {_ab(a['star_lord'])}"}
    return out


def _ab(p: str) -> str:
    return {"Sun": "Su", "Moon": "Mo", "Mars": "Ma", "Mercury": "Me", "Jupiter": "Ju", "Venus": "Ve",
            "Saturn": "Sa", "Rahu": "Ra", "Ketu": "Ke"}[p]


# ------------------------------------------------------------------ SL % / SL in star
def sub_progress(lon) -> dict:
    """Percentage of the sub already traversed at `lon` and the sub lord's span (exact arithmetic)."""
    x = to_arcsec(lon)
    nak = int(x // NAK_SPAN)
    idx = nak % 9
    pos = x - nak * NAK_SPAN
    for k in range(9):
        j = (idx + k) % 9
        length = Fraction(NAK_SPAN) * DASHA_YEARS[DASHA_SEQUENCE[j]] / TOTAL_YEARS
        if pos < length:
            return {"sub_lord": DASHA_SEQUENCE[j], "percent": float(pos / length * 100)}
        pos -= length
    raise RuntimeError("unreachable")


def cusp_sub_details(chart: dict) -> list:
    pl = _pl(chart)
    out = []
    for c in chart["cusps"]:
        sp = sub_progress(c["longitude"])
        out.append({"cusp": c["house"], "sl_percent": round(sp["percent"], 2),
                    "sl_in_star": pl[c["sub_lord"]]["star_lord"]})
    return out


# ------------------------------------------------------------------ bundle
def chart_extras(chart: dict) -> dict:
    out = {"fortuna": fortuna(chart), "navamsa": navamsa(chart), "four_step": four_step(chart),
           "node_represents": node_represents(chart), "cusp_sub": cusp_sub_details(chart)}
    try:
        out["panchang"] = panchang(chart)
    except Exception as e:                      # polar day/night etc. never break the chart
        out["panchang"] = {"error": str(e)}
    return out
