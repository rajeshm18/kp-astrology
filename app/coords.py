"""Latitude / longitude in degrees-minutes(-seconds) with N/S, E/W, as well as decimal degrees.

A cusp's sub-sub lord can change with one arc-minute of latitude or longitude, so the astrologer must
be able to type the benchmark program's atlas values (e.g. 13°00'N 77°35'E) exactly. The same rules
are mirrored in static/js/util.js (parseCoord / formatDMS) for the form; keep the two in step.

Accepted input (case-insensitive, any of ° ' ′ " ″ : or spaces as separators):
  13.0833   -13.0833   13.0833N   S 13.0833
  13°05'N   13 05 N   13:05:30 N   N13°05'30"   13N05   77E35   77°35′00″ E   -77 35 (= 77°35' W)
"""
from __future__ import annotations

import math
import re
from typing import Optional

HEMI = {"lat": ("N", "S"), "lon": ("E", "W")}
LIMIT = {"lat": 90.0, "lon": 180.0}


class CoordError(ValueError):
    pass


def parse_coord(text, kind: str) -> float:
    """Decimal degrees from decimal or D-M(-S) text; negative = S / W. Raises CoordError."""
    if kind not in HEMI:
        raise ValueError("kind must be 'lat' or 'lon'")
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        v = float(text)
        if not math.isfinite(v) or abs(v) > LIMIT[kind]:
            raise CoordError(f"{'latitude' if kind == 'lat' else 'longitude'} out of range")
        return v
    s = str(text or "").strip().upper()
    if not s:
        raise CoordError("empty coordinate")
    letters = re.findall(r"[A-Z]", s)
    hemis = [c for c in letters if c in "NSEW"]
    if [c for c in letters if c not in "NSEW"] or len(hemis) > 1:
        raise CoordError(f"cannot read {text!r}: use e.g. 13°05' N, 13 05 30 N or 13.0833")
    hemi = hemis[0] if hemis else None
    pos, neg = HEMI[kind]
    if hemi and hemi not in (pos, neg):
        raise CoordError(f"{hemi} is not a {'latitude' if kind == 'lat' else 'longitude'} direction "
                         f"(use {pos}/{neg})")
    neg_sign = s.lstrip().startswith("-")
    if neg_sign and hemi:
        raise CoordError("give either a minus sign or a direction letter, not both")
    body = re.sub(r"[NSEW°º'′’\"″”:]", " ", s).replace("-", " ").replace("+", " ")
    parts = body.split()
    if not 1 <= len(parts) <= 3 or not all(re.fullmatch(r"\d+(\.\d+)?", p) for p in parts):
        raise CoordError(f"cannot read {text!r}: use e.g. 13°05' N, 13 05 30 N or 13.0833")
    nums = [float(p) for p in parts]
    if len(nums) > 1 and not nums[0].is_integer():
        raise CoordError("degrees must be whole when minutes are given")
    if len(nums) > 2 and not nums[1].is_integer():
        raise CoordError("minutes must be whole when seconds are given")
    d = nums[0]
    m = nums[1] if len(nums) > 1 else 0.0
    sec = nums[2] if len(nums) > 2 else 0.0
    if m >= 60 or sec >= 60:
        raise CoordError("minutes and seconds must be below 60")
    v = d + m / 60 + sec / 3600
    if v > LIMIT[kind]:
        raise CoordError(f"{'latitude' if kind == 'lat' else 'longitude'} out of range")
    if neg_sign or hemi == neg:
        v = -v
    return v


def format_dms(value: float, kind: str, seconds: Optional[bool] = None) -> str:
    """'13°05′30″ N'. seconds=None: shown only when not zero; False: rounded to the arc-minute.
    Rounding is done on whole seconds (or minutes) first, so 59.9995″ carries into the next minute."""
    pos, neg = HEMI[kind]
    hemi = neg if value < 0 else pos
    a = abs(float(value))
    if seconds is False:
        total = round(a * 60)
        d, m = divmod(total, 60)
        return f"{d}°{m:02d}′ {hemi}"
    total = round(a * 3600)
    d, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if seconds is None and s == 0:
        return f"{d}°{m:02d}′ {hemi}"
    return f"{d}°{m:02d}′{s:02d}″ {hemi}"
