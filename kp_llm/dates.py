"""Time phrases -> (anchor date, range in years), resolved in code against today's date.

The model only copies the time words out of the question; it never does date arithmetic.
Returns None when nothing is recognised (the caller then uses the default: today, 5 years).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Optional

DEFAULT_RANGE_YEARS = 5.0
MAX_RANGE_YEARS = 30.0

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
     "november", "december"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS["sept"] = 9
NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "ek": 1, "two": 2, "do": 2, "couple of": 2, "three": 3, "teen": 3,
                "four": 4, "char": 4, "chaar": 4, "five": 5, "paanch": 5, "panch": 5, "six": 6, "chhe": 6,
                "seven": 7, "saat": 7, "eight": 8, "aath": 8, "nine": 9, "nau": 9, "ten": 10, "das": 10,
                "few": 3, "several": 5}
_MON = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\.?"
_NUM = r"(\d+(?:\.\d+)?|" + "|".join(sorted((re.escape(k) for k in NUMBER_WORDS), key=len, reverse=True)) + r")"
_YEARS = r"(years?|yrs?|saal|sal|varsh|baras)"
_MONTHS_UNIT = r"(months?|mahine|mahina|mahino|mahinon)"


@dataclass
class TimeRange:
    anchor: date
    range_years: float
    end: date
    description: str
    phrase: str

    def as_dict(self) -> dict:
        return {"anchor_date": self.anchor.isoformat(), "range_years": self.range_years,
                "range_end": self.end.isoformat(), "description": self.description, "phrase": self.phrase}


def _num(s: str) -> float:
    s = s.strip().lower()
    return float(NUMBER_WORDS[s]) if s in NUMBER_WORDS else float(s)


def _span(anchor: date, end: date, phrase: str, desc: str) -> Optional[TimeRange]:
    """Range years such that kp_rules.common.add_years(anchor, years) == end exactly."""
    if end <= anchor:
        return None
    try:
        whole = end.year - anchor.year
        if whole > 0 and anchor.replace(year=end.year) == end:
            years = float(whole)
        else:
            years = (end - anchor).days / 365.2425
    except ValueError:                       # 29 Feb anchors
        years = (end - anchor).days / 365.2425
    if years > MAX_RANGE_YEARS:
        return None
    return TimeRange(anchor, years, end, desc, phrase)


def _first_of_next_month(y: int, m: int) -> date:
    return date(y + (m == 12), 1 if m == 12 else m + 1, 1)


def _add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    m += 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(y, m, day)
        except ValueError:
            continue
    raise ValueError("bad month arithmetic")


def resolve_time(phrase: str, today: date) -> Optional[TimeRange]:
    """Recognised forms (English and common Hinglish):
    next/within/in N years|months ("agle 2 saal"), this year, next year, in YYYY, in Month YYYY,
    by/before Month [YYYY], by/before/till YYYY, between/from YYYY to/and YYYY, after YYYY."""
    p = " ".join((phrase or "").lower().replace(",", " ").split())
    if not p:
        return None
    ny = today.year + 1

    # between / from YYYY to|and|- YYYY  (inclusive years)
    m = re.search(r"\b(?:between|from)?\s*((?:19|20)\d{2})\s*(?:to|and|until|till|-|–|se)\s*((?:19|20)\d{2})\b", p)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if a <= b:
            start = max(date(a, 1, 1), today)
            return _span(start, date(b + 1, 1, 1), phrase, f"{a} to {b} (whole years, from {start.isoformat()})")

    # next / within / in N years|months; "agle 2 saal"; "2 saal mein"
    m = re.search(r"\b(?:next|within|in|over|agle|agla|aane wale|aanewale|coming)?\s*(?:the\s+)?(?:next\s+)?"
                  + _NUM + r"\s+" + r"(?:" + _YEARS + "|" + _MONTHS_UNIT + r")\b", p)
    if m and not re.search(r"\b(ago|pehle|back)\b", p):
        n = _num(m.group(1))
        if m.group(2):                                       # years
            if 0 < n <= MAX_RANGE_YEARS:
                from kp_rules.common import add_years
                end = add_years(today, n)
                return _span(today, end, phrase, f"next {n:g} year{'s' if n != 1 else ''} from today")
        elif 0 < n <= MAX_RANGE_YEARS * 12 and float(n).is_integer():
            end = _add_months(today, int(n))
            return _span(today, end, phrase, f"next {int(n)} month{'s' if n != 1 else ''} from today")

    # this year / next year
    if re.search(r"\b(this year|is saal|iss saal|is sal|current year)\b", p):
        return _span(today, date(ny, 1, 1), phrase, f"rest of {today.year}")
    if re.search(r"\b(next year|agle saal|agle sal|agla saal|coming year)\b", p):
        return _span(date(ny, 1, 1), date(ny + 1, 1, 1), phrase, f"calendar year {ny}")

    # by / before / till Month [YYYY]
    m = re.search(r"\b(by|before|till|until|tak|se pehle|upto|up to)\s+(?:end of\s+|the end of\s+)?" + _MON
                  + r"(?:\s+((?:19|20)\d{2}))?\b", p) or \
        re.search(r"\b" + _MON + r"(?:\s+((?:19|20)\d{2}))?\s+(tak|se pehle)\b", p)
    if m:
        g = m.groups()
        if g[0] in MONTHS or (g[0] or "").rstrip(".") in MONTHS:        # Hinglish order: Month [YYYY] tak
            mon, yr, word = MONTHS[g[0].rstrip(".")], g[1], g[2]
        else:
            word, mon, yr = g[0], MONTHS[g[1].rstrip(".")], g[2]
        y = int(yr) if yr else (today.year if mon >= today.month else ny)
        inclusive = word not in ("before", "se pehle")
        end = _first_of_next_month(y, mon) if inclusive else date(y, mon, 1)
        return _span(today, end, phrase, f"from today until {'the end of' if inclusive else 'before'} "
                                         f"{date(y, mon, 1).strftime('%B %Y')}")

    # by / before / till YYYY
    m = re.search(r"\b(by|before|till|until|upto|up to)\s+(?:the end of\s+|end of\s+)?((?:19|20)\d{2})\b", p) or \
        re.search(r"\b((?:19|20)\d{2})\s+(tak|se pehle)\b", p)
    if m:
        a, b = m.groups()
        word, y = (a, int(b)) if not a[0].isdigit() else (b, int(a))
        inclusive = word not in ("before", "se pehle")
        end = date(y + 1, 1, 1) if inclusive else date(y, 1, 1)
        return _span(today, end, phrase, f"from today until {'the end of ' + str(y) if inclusive else 'before ' + str(y)}")

    # after YYYY -> default length from 1 Jan of the following year
    m = re.search(r"\b(after|ke baad|baad)\s+((?:19|20)\d{2})\b", p) or re.search(r"\b((?:19|20)\d{2})\s+(ke baad)\b", p)
    if m:
        y = int(m.group(2) if m.group(2).isdigit() else m.group(1))
        start = max(date(y + 1, 1, 1), today)
        from kp_rules.common import add_years
        return _span(start, add_years(start, DEFAULT_RANGE_YEARS), phrase,
                     f"{DEFAULT_RANGE_YEARS:g} years from {start.isoformat()}")

    # in Month YYYY
    m = re.search(r"\b" + _MON + r"\s+((?:19|20)\d{2})\b", p)
    if m:
        mon, y = MONTHS[m.group(1).rstrip(".")], int(m.group(2))
        start = max(date(y, mon, 1), today)
        return _span(start, _first_of_next_month(y, mon), phrase, f"{date(y, mon, 1).strftime('%B %Y')}")

    # in / during YYYY  (bare year)
    m = re.search(r"\b((?:19|20)\d{2})\b", p)
    if m:
        y = int(m.group(1))
        start = max(date(y, 1, 1), today)
        return _span(start, date(y + 1, 1, 1), phrase, f"calendar year {y}"
                     + (f" (from today, {today.isoformat()})" if start == today and y == today.year else ""))
    return None


def parse_event_date(phrase: str, today: date) -> Optional[tuple]:
    """Postdiction: the date a past event happened -> (date, precision 'day' | 'month' | 'year').
    Accepts 2001-05-12, 12 May 2001, 12th of May 2001, May 12 2001, May 2001 (-> 15 May, 'month'),
    2001 (-> 1 Jul, 'year'). dd/mm/yyyy is refused as ambiguous. Future dates -> None."""
    p = " ".join((phrase or "").lower().replace(",", " ").split())
    if not p or re.search(r"\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b", p):
        return None
    out = None
    m = re.search(r"\b((?:19|20)\d{2})-(\d{1,2})-(\d{1,2})\b", p)
    if m:
        out = (int(m.group(1)), int(m.group(2)), int(m.group(3)), "day")
    if not out:
        m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON + r"\s+((?:19|20)\d{2})\b", p)
        if m:
            out = (int(m.group(3)), MONTHS[m.group(2).rstrip(".")], int(m.group(1)), "day")
    if not out:
        m = re.search(r"\b" + _MON + r"\s+(\d{1,2})(?:st|nd|rd|th)?\s+((?:19|20)\d{2})\b", p)
        if m:
            out = (int(m.group(3)), MONTHS[m.group(1).rstrip(".")], int(m.group(2)), "day")
    if not out:
        m = re.search(r"\b" + _MON + r"\s+((?:19|20)\d{2})\b", p)
        if m:
            out = (int(m.group(2)), MONTHS[m.group(1).rstrip(".")], 15, "month")
    if not out:
        m = re.search(r"\b((?:19|20)\d{2})\b", p)
        if m:
            out = (int(m.group(1)), 7, 1, "year")
    if not out:
        return None
    try:
        d = date(out[0], out[1], out[2])
    except ValueError:
        return None
    return (d, out[3]) if d <= today else None


def default_range(today: date) -> TimeRange:
    from kp_rules.common import add_years
    return TimeRange(today, DEFAULT_RANGE_YEARS, add_years(today, DEFAULT_RANGE_YEARS),
                     f"default: next {DEFAULT_RANGE_YEARS:g} years from today", "")
