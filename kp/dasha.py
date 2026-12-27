"""Vimshottari dasha from the Moon's sidereal longitude.

Levels: 1 Mahadasha, 2 Antardasha (bhukti), 3 Pratyantar, 4 Sookshma, 5 Prana.
Every period is subdivided in Vimshottari proportion starting with its own lord.
Child boundaries are computed as parent_start + parent_length * (cumulative years / 120),
so children tile the parent exactly (the last child ends at the parent's end).
"""
from __future__ import annotations

from datetime import timezone, tzinfo
from fractions import Fraction

from .subdivision import DASHA_SEQUENCE, DASHA_YEARS, NAK_SPAN, TOTAL_YEARS, to_arcsec
from .timeutil import datetime_from_jd

LEVEL_NAMES = {1: "Mahadasha", 2: "Antardasha", 3: "Pratyantar", 4: "Sookshma", 5: "Prana"}


def _period(lords: list[str], start: float, end: float, tz: tzinfo) -> dict:
    return {"level": len(lords), "level_name": LEVEL_NAMES[len(lords)], "lords": lords,
            "start_jd": start, "end_jd": end,
            "start": datetime_from_jd(start, tz).isoformat(),
            "end": datetime_from_jd(end, tz).isoformat()}


def expand(period: dict, tz: tzinfo = timezone.utc) -> list[dict]:
    """Sub-periods of a period dict (as returned by vimshottari / expand)."""
    if period["level"] >= 5:
        raise ValueError("Prana (level 5) is the deepest level")
    start, length = period["start_jd"], period["end_jd"] - period["start_jd"]
    i0 = DASHA_SEQUENCE.index(period["lords"][-1])
    out, cum = [], 0
    for k in range(9):
        lord = DASHA_SEQUENCE[(i0 + k) % 9]
        a = start + length * cum / TOTAL_YEARS
        cum += DASHA_YEARS[lord]
        b = period["end_jd"] if k == 8 else start + length * cum / TOTAL_YEARS
        out.append(_period(period["lords"] + [lord], a, b, tz))
    return out


def vimshottari(moon_lon, birth_jd: float, year_days: float, tz: tzinfo = timezone.utc) -> dict:
    x = to_arcsec(moon_lon)
    nak = int(x // NAK_SPAN)
    i0 = nak % 9
    lord = DASHA_SEQUENCE[i0]
    elapsed_frac = (x - nak * NAK_SPAN) / NAK_SPAN                    # exact Fraction
    balance_years = (1 - elapsed_frac) * DASHA_YEARS[lord]
    start = birth_jd - float(elapsed_frac * DASHA_YEARS[lord]) * year_days

    mds, t = [], start
    for k in range(9):
        lk = DASHA_SEQUENCE[(i0 + k) % 9]
        end = t + DASHA_YEARS[lk] * year_days
        md = _period([lk], t, end, tz)
        md["antardashas"] = expand(md, tz)
        mds.append(md)
        t = end
    return {
        "year_days": year_days,
        "birth_star_lord": lord,
        "balance": {"lord": lord, "years_decimal": float(balance_years), **_ymd(balance_years, year_days)},
        "mahadashas": mds,
    }


def _ymd(years: Fraction, year_days: float) -> dict:
    """Balance as years / months / days, using 12 equal months of year_days/12."""
    y = int(years)
    rem_m = (years - y) * 12
    m = int(rem_m)
    d = float((rem_m - m) * Fraction(year_days) / 12)
    return {"years": y, "months": m, "days": round(d, 2)}


def period_at(dasha: dict, jd: float, depth: int = 3, tz: tzinfo = timezone.utc) -> list[dict]:
    """Running periods at ``jd`` from level 1 down to ``depth`` (expanding lazily)."""
    chain, periods = [], dasha["mahadashas"]
    for level in range(1, depth + 1):
        cur = next((p for p in periods if p["start_jd"] <= jd < p["end_jd"]), None)
        if cur is None:
            break
        chain.append({k: v for k, v in cur.items() if k != "antardashas"})
        if level < depth:
            periods = cur.get("antardashas") or expand(cur, tz)
    return chain
