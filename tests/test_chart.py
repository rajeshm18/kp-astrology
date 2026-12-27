import random
from datetime import datetime, timedelta, timezone

import pytest
import swisseph as swe

from kp import PlacidusError, Settings, compute_chart, expand_dasha, horary_chart, ruling_planets
from kp.ephemeris import NKPA_B, NKPA_EPOCH_JD, ayanamsa, house_of, kp_new_ayanamsa
from kp.subdivision import SUB_TABLE_249, lord_chain

CHENNAI = (13.0827, 80.2707)


@pytest.fixture(scope="module")
def chart():
    return compute_chart("Sample", "1985-06-15", "14:30", *CHENNAI, "Asia/Kolkata")


def test_ketu_opposite_rahu(chart):
    pl = {p["planet"]: p for p in chart["planets"]}
    assert (pl["Ketu"]["longitude"] - pl["Rahu"]["longitude"]) % 360 == pytest.approx(180.0, abs=1e-9)


def test_planet_lords_consistent(chart):
    for p in chart["planets"] + chart["cusps"]:
        assert 0 <= p["longitude"] < 360
        assert lord_chain(p["longitude"], 3) == [p["star_lord"], p["sub_lord"], p["sub_sub_lord"]]


def test_kp_old_matches_swiss_sidereal_mode():
    """Our 'subtract ayanamsa' pipeline must reproduce swe's own FLG_SIDEREAL output."""
    s = Settings(ayanamsa="kp_old", ayanamsa_nutation=True)
    c = compute_chart("x", "1985-06-15", "14:30", *CHENNAI, 5.5, s)
    jd = c["moment"]["jd_ut"]
    swe.set_sid_mode(swe.SIDM_KRISHNAMURTI)
    f = swe.FLG_MOSEPH | swe.FLG_SIDEREAL
    pl = {p["planet"]: p for p in c["planets"]}
    for name, pid in (("Sun", swe.SUN), ("Moon", swe.MOON), ("Saturn", swe.SATURN), ("Rahu", swe.MEAN_NODE)):
        assert pl[name]["longitude"] == pytest.approx(swe.calc_ut(jd, pid, f)[0][0], abs=1e-7)
    cusps = swe.houses_ex(jd, *CHENNAI, b"P", f)[0]
    cusps = cusps[1:] if len(cusps) == 13 else cusps
    for mine, ref in zip(c["cusps"], cusps):
        assert mine["longitude"] == pytest.approx(ref, abs=1e-7)


def test_kp_new_formula_epoch_and_rate():
    assert kp_new_ayanamsa(NKPA_EPOCH_JD) == pytest.approx(22 + 22 / 60 + 30 / 3600, abs=1e-12)
    assert NKPA_B == pytest.approx(22.375)
    one_year = kp_new_ayanamsa(NKPA_EPOCH_JD + 365.242199) - kp_new_ayanamsa(NKPA_EPOCH_JD)
    assert one_year * 3600 == pytest.approx(50.2388475 + 0.000111, abs=1e-9)
    # nutation switch only changes the result by the nutation in longitude (< 20")
    jd = 2446231.875
    d = ayanamsa(jd, Settings(ayanamsa_nutation=True), swe.FLG_MOSEPH) - ayanamsa(jd, Settings(ayanamsa_nutation=False), swe.FLG_MOSEPH)
    assert abs(d) < 20 / 3600


def test_custom_fixed_ayanamsa():
    c = compute_chart("x", "1985-06-15", "14:30", *CHENNAI, 5.5,
                      Settings(ayanamsa="custom", custom_value=23.5, ayanamsa_nutation=False))
    assert c["ayanamsa"]["value"] == 23.5
    with pytest.raises(ValueError):
        Settings(ayanamsa="custom")


def test_true_node_differs_from_mean():
    a = compute_chart("x", "1985-06-15", "14:30", *CHENNAI, 5.5, Settings(node="mean"))
    b = compute_chart("x", "1985-06-15", "14:30", *CHENNAI, 5.5, Settings(node="true"))
    ra, rb = a["planets"][7]["longitude"], b["planets"][7]["longitude"]
    assert 0 < abs(ra - rb) < 2.0


def test_every_longitude_in_exactly_one_house(chart):
    cusps = [c["longitude"] for c in chart["cusps"]]
    rng = random.Random(1)
    samples = cusps + [rng.uniform(0, 360) for _ in range(2000)]
    for x in samples:
        hits = [h for h in range(12)
                if (x - cusps[h]) % 360 < (cusps[(h + 1) % 12] - cusps[h]) % 360]
        assert len(hits) == 1 and house_of(x, cusps) == hits[0] + 1
    for i, c in enumerate(cusps):
        assert house_of(c, cusps) == i + 1              # a cusp belongs to its own house


def test_significator_shapes(chart):
    hs = chart["significators"]["houses"]
    assert [h["house"] for h in hs] == list(range(1, 13))
    occupants = sorted(p for h in hs for p in h["B_occupants"])
    assert occupants == sorted(p["planet"] for p in chart["planets"])
    for p in chart["significators"]["planets"]:
        if p["planet"] in ("Rahu", "Ketu"):
            assert p["L4_owns"] == []
    assert set(chart["node_agency"]) == {"Rahu", "Ketu"}


def test_dasha_structure(chart):
    d = chart["dasha"]
    mds = d["mahadashas"]
    yd = d["year_days"]
    assert (mds[-1]["end_jd"] - mds[0]["start_jd"]) / yd == pytest.approx(120.0, abs=1e-9)
    assert mds[0]["start_jd"] <= chart["moment"]["jd_ut"] < mds[0]["end_jd"]
    assert mds[0]["lords"][0] == next(p for p in chart["planets"] if p["planet"] == "Moon")["star_lord"]
    for md in mds:
        ads = md["antardashas"]
        assert ads[0]["lords"] == [md["lords"][0]] * 2
        assert ads[0]["start_jd"] == md["start_jd"] and ads[-1]["end_jd"] == md["end_jd"]
        for a, b in zip(ads, ads[1:]):
            assert a["end_jd"] == b["start_jd"]
    # deeper levels via expand
    p = mds[3]["antardashas"][4]
    for level in (3, 4, 5):
        kids = expand_dasha(p)
        assert kids[0]["lords"][-1] == p["lords"][-1] and len(kids[0]["lords"]) == level
        assert sum(k["end_jd"] - k["start_jd"] for k in kids) == pytest.approx(p["end_jd"] - p["start_jd"], abs=1e-9)
        assert kids[-1]["end_jd"] == p["end_jd"]
        p = kids[2]
    with pytest.raises(ValueError):
        expand_dasha(p)


def test_dasha_year_length_setting():
    c = compute_chart("x", "1985-06-15", "14:30", *CHENNAI, 5.5, Settings(year_days=360))
    mds = c["dasha"]["mahadashas"]
    assert mds[-1]["end_jd"] - mds[0]["start_jd"] == pytest.approx(120 * 360)


def test_polar_latitude_raises_clear_error():
    with pytest.raises(PlacidusError):
        compute_chart("x", "2026-01-11", "10:00", 75.0, 20.0, 1.0)


@pytest.mark.parametrize("n", [1, 2, 9, 10, 100, 179, 248, 249])
def test_horary_ascendant_is_start_of_sub(n):
    when = datetime(2026, 11, 11, 10, 0, tzinfo=timezone(timedelta(hours=5.5)))
    c = horary_chart(n, when, *CHENNAI)
    asc = c["cusps"][0]
    row = SUB_TABLE_249[n - 1]
    assert asc["longitude"] == pytest.approx(row["start"], abs=1e-12)
    assert (asc["sign"], asc["star_lord"], asc["sub_lord"]) == (row["sign"], row["star_lord"], row["sub_lord"])
    # cusp 7 opposite cusp 1 (Placidus)
    assert (c["cusps"][6]["longitude"] - asc["longitude"]) % 360 == pytest.approx(180, abs=1e-6)


def test_ruling_planets_sunrise_convention():
    ist = timezone(timedelta(hours=5.5))
    # 2026-11-11 is a Wednesday. Before sunrise in Chennai (~06:00 IST) the day lord is Tuesday's (Mars).
    early = ruling_planets(datetime(2026, 11, 11, 4, 0, tzinfo=ist), *CHENNAI)
    late = ruling_planets(datetime(2026, 11, 11, 10, 0, tzinfo=ist), *CHENNAI)
    assert early["day"]["before_sunrise"] and early["day_lord"] == "Mars"
    assert not late["day"]["before_sunrise"] and late["day_lord"] == "Mercury"
    for k in ("moon_sign_lord", "moon_star_lord", "moon_sub_lord",
              "lagna_sign_lord", "lagna_star_lord", "lagna_sub_lord"):
        assert late[k]
