"""Gap-fill G23: a D-B-A period is a window only if >= 7 days of it lie in the requested range
(or the whole period is shorter than 7 days and lies fully inside the range)."""
from datetime import date

import pytest

from kp import compute_chart
from kp_rules import analyze_event, render_text
from kp_rules.common import chart_tz
from kp_rules.timing import MIN_WINDOW_DAYS, assess

FAV, UNFAV = [3, 9, 12], []


@pytest.fixture(scope="module")
def chart():
    return compute_chart("Example Chart (Allahabad 1957)", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5)


def test_sliver_at_range_start_is_not_primary(chart):
    """Reported bug: Foreign Travel, range = 2027 -> '2027-01-01 to 2027-01-01' ranked PRIMARY."""
    a = analyze_event(chart, "foreign_travel", anchor=date(2027, 1, 1), range_years=1)
    tm = a["timing"]
    first = tm["periods"][0]
    assert first["lords"] == ["Mars", "Mercury", "Mars"] and first["clipped"]
    assert first["in_range_days"] < 1 and first["eligible"] is False and first["label"] is None
    assert first["dba"]["code"] == "STRONG"                      # would have qualified on strength alone
    p = tm["primary"]
    assert p is not None and p["window_end_jd"] - p["window_start_jd"] >= MIN_WINDOW_DAYS
    assert p["window_start"][:10] != p["window_end"][:10]
    assert [x["dba"] for x in tm["excluded_short"]] == ["Mars-Mercury-Mars"]
    assert all(r["in_range_days"] >= MIN_WINDOW_DAYS for r in tm["ranking"])
    txt = render_text(a)
    assert "not a window: < 7 days in range" in txt and "full Antara 2026-12-11 to 2027-01-01" in txt


def test_every_window_reports_in_range_and_full_period(chart):
    a = analyze_event(chart, "foreign_travel", anchor=date(2027, 1, 1), range_years=1)
    for p in a["timing"]["periods"]:
        for k in ("window_start", "window_end", "start", "end", "in_range_days", "full_days", "eligible"):
            assert k in p
        assert p["start_jd"] <= p["window_start_jd"] <= p["window_end_jd"] <= p["end_jd"]
    for r in a["timing"]["ranking"]:
        assert {"start", "end", "full_start", "full_end"} <= set(r)


def test_eligibility_rule_boundaries(chart):
    tz = chart_tz(chart)
    lords = ["Mars", "Mercury", "Mars"]
    s = 2461000.0
    # 10-day period, 7 days inside -> eligible; 6.9 days inside -> not
    assert assess(chart, lords, s, s + 10, FAV, UNFAV, 12, tz, clip=(s + 3, s + 100))["eligible"]
    assert not assess(chart, lords, s, s + 10, FAV, UNFAV, 12, tz, clip=(s + 3.1, s + 100))["eligible"]
    # 5-day period fully inside the range -> eligible; same period clipped -> not
    assert assess(chart, lords, s, s + 5, FAV, UNFAV, 12, tz, clip=(s - 1, s + 100))["eligible"]
    assert not assess(chart, lords, s, s + 5, FAV, UNFAV, 12, tz, clip=(s + 1, s + 100))["eligible"]
    # no clip (outside-range candidates) -> whole period counts
    assert assess(chart, lords, s, s + 30, FAV, UNFAV, 12, tz)["eligible"]


def test_short_range_still_gets_whole_short_periods(chart):
    """A 0.1-year range (36 days): only periods with >= 7 days inside qualify; primary obeys the rule."""
    for anchor in (date(2027, 1, 1), date(2030, 6, 1), date(2041, 3, 15)):
        a = analyze_event(chart, "foreign_travel", anchor=anchor, range_years=0.1)
        tm = a["timing"]
        if tm.get("primary"):
            assert tm["primary"]["eligible"]
        for p in tm["periods"]:
            if p["label"]:
                assert p["eligible"]
