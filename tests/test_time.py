from datetime import datetime, timezone

import pytest

from kp.timeutil import datetime_from_jd, jd_from_datetime, local_to_aware, make_moment, parse_tz, tz_from_latlon


def test_ist_to_ut_and_jd():
    m = make_moment(local_to_aware("1985-06-15", "14:30", "Asia/Kolkata"))
    assert m.utc == datetime(1985, 6, 15, 9, 0, tzinfo=timezone.utc)
    # JD of 1985-06-15 00:00 UT is 2446231.5 (standard JD tables)
    assert m.jd_ut == pytest.approx(2446231.875, abs=1e-9)


def test_manual_offset_numeric_and_hms():
    # Bombay Time was UTC+4:51
    a = local_to_aware("1940-03-01", "06:00", "+4:51")
    assert a.astimezone(timezone.utc) == datetime(1940, 3, 1, 1, 9, tzinfo=timezone.utc)
    b = local_to_aware("1940-03-01", "06:00", 5.5)
    assert b.astimezone(timezone.utc) == datetime(1940, 3, 1, 0, 30, tzinfo=timezone.utc)
    assert parse_tz("5.5").utcoffset(None).total_seconds() == 19800
    assert parse_tz("-3:30").utcoffset(None).total_seconds() == -12600


def test_manual_offset_overrides_zone_in_compute_chart():
    from kp import compute_chart
    a = compute_chart("x", "1942-01-01", "12:00", 19.07, 72.88, "Asia/Kolkata")
    b = compute_chart("x", "1942-01-01", "12:00", 19.07, 72.88, 4.85)
    assert a["moment"]["utc_offset_hours"] != b["moment"]["utc_offset_hours"]
    assert b["moment"]["utc"] == "1942-01-01T07:09:00+00:00"


def test_dst_zone():
    a = local_to_aware("2020-07-01", "12:00:30", "America/New_York")
    assert a.astimezone(timezone.utc) == datetime(2020, 7, 1, 16, 0, 30, tzinfo=timezone.utc)


def test_jd_roundtrip():
    dt = datetime(1985, 6, 15, 9, 0, 0, tzinfo=timezone.utc)
    assert datetime_from_jd(jd_from_datetime(dt)) == dt
    with pytest.raises(ValueError):
        jd_from_datetime(datetime(2000, 1, 1))


def test_tz_lookup():
    assert tz_from_latlon(13.0827, 80.2707) == "Asia/Kolkata"
    assert tz_from_latlon(51.5, -0.12) == "Europe/London"
