"""Exact KP zodiac subdivision (sign / nakshatra / star / sub / sub-sub ...).

All boundary arithmetic is done in arc-seconds using ``fractions.Fraction``.
A float longitude is converted to an exact Fraction (``Fraction(float)`` is
exact), so the only imprecision is the input value itself; boundaries never
drift. A nakshatra is 13deg20' = 48000"; a Vimshottari-proportional sub of a
lord with ``y`` dasha years is 48000 * y / 120 = 400*y arc-seconds (integer),
and deeper levels are exact rationals.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Union

Number = Union[float, int, Fraction]

DASHA_SEQUENCE = ["Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury"]
DASHA_YEARS = {"Ketu": 7, "Venus": 20, "Sun": 6, "Moon": 10, "Mars": 7,
               "Rahu": 18, "Jupiter": 16, "Saturn": 19, "Mercury": 17}
TOTAL_YEARS = 120

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
         "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
SIGN_LORDS = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
              "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"]
NAKSHATRAS = ["Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
              "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
              "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha",
              "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana",
              "Dhanishta", "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada", "Revati"]
ABBR = {"Sun": "Su", "Moon": "Mo", "Mars": "Ma", "Mercury": "Me", "Jupiter": "Ju",
        "Venus": "Ve", "Saturn": "Sa", "Rahu": "Ra", "Ketu": "Ke"}

CIRCLE = 1296000          # arc-seconds in 360deg
SIGN_SPAN = 108000        # 30deg
NAK_SPAN = 48000          # 13deg20'
PADA_SPAN = 12000         # 3deg20'


def to_arcsec(lon: Number) -> Fraction:
    """Exact longitude in arc-seconds, normalised to [0, 1296000)."""
    x = lon if isinstance(lon, Fraction) else Fraction(lon)
    return (x * 3600) % CIRCLE


def norm360(x: float) -> float:
    """Normalise degrees to [0, 360). Guards the float case where -tiny % 360 == 360.0."""
    r = x % 360.0
    return 0.0 if r >= 360.0 else r


def lord_chain(lon: Number, depth: int = 5) -> list[str]:
    """[star lord, sub lord, sub-sub lord, ...] (``depth`` entries) for a sidereal longitude."""
    x = to_arcsec(lon)
    nak = int(x // NAK_SPAN)
    idx = nak % 9
    pos = x - nak * NAK_SPAN
    span = Fraction(NAK_SPAN)
    chain = [DASHA_SEQUENCE[idx]]
    for _ in range(depth - 1):
        for k in range(9):
            j = (idx + k) % 9
            length = span * DASHA_YEARS[DASHA_SEQUENCE[j]] / TOTAL_YEARS
            if pos < length:
                break
            pos -= length
        chain.append(DASHA_SEQUENCE[j])
        idx, span = j, length
    return chain


def dms(deg: Number) -> str:
    """Format degrees as DDD:MM:SS, rounded to the nearest second (as Nakshatra Gold
    prints). A value that would round up onto a sign boundary is truncated instead,
    so 29:59:59.9 never prints as 30:00:00. Lords are always derived from the exact
    longitude, never from this display string."""
    exact = Fraction(deg) * 3600
    s = int(exact + Fraction(1, 2))
    if s % (30 * 3600) == 0 and s > exact:
        s = int(exact)
    return f"{s // 3600:d}:{(s // 60) % 60:02d}:{s % 60:02d}"


def describe(lon: Number) -> dict:
    """Full KP description of a sidereal longitude (JSON-serialisable)."""
    x = to_arcsec(lon)
    sign = int(x // SIGN_SPAN)
    nak = int(x // NAK_SPAN)
    pada = int((x - nak * NAK_SPAN) // PADA_SPAN) + 1
    chain = lord_chain(lon, 5)
    deg = float(x / 3600)
    return {
        "longitude": deg,
        "longitude_dms": dms(x / 3600),
        "sign": SIGNS[sign],
        "degree_in_sign": float((x - sign * SIGN_SPAN) / 3600),
        "degree_in_sign_dms": dms((x - sign * SIGN_SPAN) / 3600),
        "nakshatra": NAKSHATRAS[nak],
        "pada": pada,
        "sign_lord": SIGN_LORDS[sign],
        "star_lord": chain[0],
        "sub_lord": chain[1],
        "sub_sub_lord": chain[2],
        "sub_sub_sub_lord": chain[3],
    }


def _build_249() -> list[dict]:
    table = []
    for nak in range(27):
        start = Fraction(nak * NAK_SPAN)
        idx0 = nak % 9
        for k in range(9):
            lord = DASHA_SEQUENCE[(idx0 + k) % 9]
            end = start + NAK_SPAN * DASHA_YEARS[lord] // TOTAL_YEARS
            pieces = [(start, end)]
            boundary = (start // SIGN_SPAN + 1) * SIGN_SPAN
            if start < boundary < end:            # sub straddles a sign cusp -> split
                pieces = [(start, Fraction(boundary)), (Fraction(boundary), end)]
            for a, b in pieces:
                sign = int(a // SIGN_SPAN)
                table.append({
                    "number": len(table) + 1,
                    "sign": SIGNS[sign],
                    "sign_lord": SIGN_LORDS[sign],
                    "star_lord": DASHA_SEQUENCE[idx0],
                    "sub_lord": lord,
                    "start_arcsec": a,
                    "end_arcsec": b,
                    "start": float(a / 3600),
                    "end": float(b / 3600),
                    "start_dms": dms(a / 3600),
                    "end_dms": dms(b / 3600),
                })
            start = end
    return table


SUB_TABLE_249 = _build_249()


def horary_ascendant(number: int) -> Fraction:
    """KP horary number (1..249) -> exact sidereal starting longitude of that sub, in degrees."""
    if not 1 <= number <= len(SUB_TABLE_249):
        raise ValueError(f"horary number must be 1..{len(SUB_TABLE_249)}, got {number}")
    return SUB_TABLE_249[number - 1]["start_arcsec"] / 3600


def sub_table_249(json_safe: bool = True) -> list[dict]:
    """The 249-sub table; with json_safe the exact Fraction fields are dropped."""
    if not json_safe:
        return [dict(r) for r in SUB_TABLE_249]
    return [{k: v for k, v in r.items() if not k.endswith("_arcsec")} for r in SUB_TABLE_249]
