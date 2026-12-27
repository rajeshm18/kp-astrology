from fractions import Fraction

import pytest

from kp.subdivision import (CIRCLE, DASHA_SEQUENCE, DASHA_YEARS, NAK_SPAN, SIGN_SPAN, SUB_TABLE_249,
                            describe, dms, horary_ascendant, lord_chain, norm360, to_arcsec)


def test_249_subs_tile_circle_exactly():
    t = SUB_TABLE_249
    assert len(t) == 249
    assert t[0]["start_arcsec"] == 0 and t[-1]["end_arcsec"] == CIRCLE
    for a, b in zip(t, t[1:]):
        assert a["end_arcsec"] == b["start_arcsec"]
    assert sum(r["end_arcsec"] - r["start_arcsec"] for r in t) == CIRCLE


def test_no_sub_crosses_a_sign_boundary():
    for r in SUB_TABLE_249:
        assert r["start_arcsec"] // SIGN_SPAN == (r["end_arcsec"] - Fraction(1, 10**9)) // SIGN_SPAN


def test_subs_in_each_star_start_with_star_lord_and_follow_sequence():
    for nak in range(27):
        rows = [r for r in SUB_TABLE_249 if nak * NAK_SPAN <= r["start_arcsec"] < (nak + 1) * NAK_SPAN]
        lords = [r["sub_lord"] for i, r in enumerate(rows) if i == 0 or r["sub_lord"] != rows[i - 1]["sub_lord"]]
        star = DASHA_SEQUENCE[nak % 9]
        assert lords[0] == star
        i0 = DASHA_SEQUENCE.index(star)
        assert lords == [DASHA_SEQUENCE[(i0 + k) % 9] for k in range(9)]
        assert all(r["star_lord"] == star for r in rows)


def test_sub_lengths_are_vimshottari_proportional():
    # an unsplit sub has length 400" * dasha years
    for r in SUB_TABLE_249:
        length = r["end_arcsec"] - r["start_arcsec"]
        assert length <= 400 * DASHA_YEARS[r["sub_lord"]]


def test_lord_chain_matches_table_at_exact_boundaries():
    for r in SUB_TABLE_249:
        start = r["start_arcsec"] / 3600
        assert lord_chain(start, 2) == [r["star_lord"], r["sub_lord"]]
        just_before = r["end_arcsec"] / 3600 - Fraction(1, 10**12)
        assert lord_chain(just_before, 2) == [r["star_lord"], r["sub_lord"]]


def test_each_level_starts_with_parent_lord():
    # at the exact start of every (unsplit) sub, all deeper lords equal the sub lord
    for nak in range(27):
        pos = Fraction(nak * NAK_SPAN)
        i0 = nak % 9
        for k in range(9):
            lord = DASHA_SEQUENCE[(i0 + k) % 9]
            chain = lord_chain(pos / 3600, 5)
            assert chain[1:] == [lord] * 4
            pos += 400 * DASHA_YEARS[lord]


def test_horary_numbers():
    assert horary_ascendant(1) == 0
    assert dms(horary_ascendant(2)) == "0:46:40"         # Ketu 7y -> 2800" = 0d46'40"
    assert dms(horary_ascendant(249)) == "357:53:20"     # last sub of Revati is Saturn (19y)
    with pytest.raises(ValueError):
        horary_ascendant(250)
    for n in (1, 50, 123, 249):
        r = SUB_TABLE_249[n - 1]
        assert lord_chain(horary_ascendant(n), 2) == [r["star_lord"], r["sub_lord"]]


def test_normalisation_and_describe():
    assert norm360(-1e-17) == 0.0
    assert norm360(360.0) == 0.0
    assert to_arcsec(-30.0) == 330 * 3600
    d = describe(0.0)
    assert (d["sign"], d["nakshatra"], d["pada"], d["star_lord"], d["sub_lord"]) == ("Aries", "Ashwini", 1, "Ketu", "Ketu")
    d = describe(359.9999999)
    assert (d["sign"], d["nakshatra"], d["pada"], d["sub_lord"]) == ("Pisces", "Revati", 4, "Saturn")
    assert describe(30.0)["sign"] == "Taurus" and describe(30.0)["sign_lord"] == "Venus"
    assert dms(29.99999999) == "29:59:59"                 # truncates, never shows 30:00:00
