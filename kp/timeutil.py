"""Civil time -> UT Julian day, and back."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import Union
from zoneinfo import ZoneInfo

import swisseph as swe

TzSpec = Union[str, int, float, tzinfo]
_J2000 = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)
_J2000_JD = 2451545.0


def parse_tz(tz_or_offset: TzSpec) -> tzinfo:
    """IANA name ("Asia/Kolkata"), numeric UTC offset in hours (5.5, "+5.5", "5:30"), or a tzinfo."""
    if isinstance(tz_or_offset, tzinfo):
        return tz_or_offset
    if isinstance(tz_or_offset, (int, float)):
        return fixed_offset(float(tz_or_offset))
    s = str(tz_or_offset).strip()
    try:
        return fixed_offset(float(s))
    except ValueError:
        pass
    if ":" in s and s.lstrip("+-").replace(":", "").isdigit():
        sign = -1 if s.startswith("-") else 1
        h, m, *rest = (int(p) for p in s.lstrip("+-").split(":"))
        sec = rest[0] if rest else 0
        return fixed_offset(sign * (h + m / 60 + sec / 3600))
    return ZoneInfo(s)


def fixed_offset(hours: float) -> timezone:
    if not -14 <= hours <= 14:
        raise ValueError(f"UTC offset out of range: {hours}")
    # keep sub-minute precision (LMT offsets such as +5:21:10 are legitimate)
    return timezone(timedelta(seconds=round(hours * 3600)))


def tz_from_latlon(lat: float, lon: float) -> str | None:
    """IANA zone name for a location (timezonefinder, offline)."""
    from timezonefinder import TimezoneFinder
    return TimezoneFinder().timezone_at(lng=lon, lat=lat)


def _parse_date(d: Union[str, date]) -> date:
    return d if isinstance(d, date) else date.fromisoformat(str(d).strip())


def _parse_time(t: Union[str, time]) -> time:
    if isinstance(t, time):
        return t
    parts = [p for p in str(t).strip().split(":")]
    h, m = int(parts[0]), int(parts[1])
    sec = float(parts[2]) if len(parts) > 2 else 0.0
    return time(h, m, int(sec), int(round((sec - int(sec)) * 1e6)))


def local_to_aware(d: Union[str, date], t: Union[str, time], tz_or_offset: TzSpec) -> datetime:
    """Local civil date+time -> aware datetime. For IANA zones, ambiguous DST times use fold=0."""
    return datetime.combine(_parse_date(d), _parse_time(t)).replace(tzinfo=parse_tz(tz_or_offset))


def jd_from_datetime(dt: datetime) -> float:
    """Aware datetime -> Julian day (UT). Naive datetimes are rejected."""
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    u = dt.astimezone(timezone.utc)
    hours = u.hour + u.minute / 60 + (u.second + u.microsecond / 1e6) / 3600
    return swe.julday(u.year, u.month, u.day, hours, swe.GREG_CAL)


def datetime_from_jd(jd_ut: float, tz: tzinfo = timezone.utc) -> datetime:
    """Julian day (UT) -> aware datetime in ``tz`` (rounded to the second)."""
    dt = _J2000 + timedelta(days=jd_ut - _J2000_JD)
    dt = (dt + timedelta(microseconds=500_000)).replace(microsecond=0)
    return dt.astimezone(tz)


@dataclass
class Moment:
    local: datetime
    utc: datetime
    jd_ut: float
    tz_label: str
    utc_offset_hours: float

    def to_dict(self) -> dict:
        return {"local": self.local.isoformat(), "utc": self.utc.isoformat(),
                "jd_ut": self.jd_ut, "timezone": self.tz_label,
                "utc_offset_hours": self.utc_offset_hours}


def make_moment(dt: datetime) -> Moment:
    off = dt.utcoffset().total_seconds() / 3600
    key = getattr(dt.tzinfo, "key", None)
    label = f"{key}, UTC{off:+g}" if key else f"manual offset UTC{off:+g}"
    return Moment(dt, dt.astimezone(timezone.utc), jd_from_datetime(dt), label, off)
