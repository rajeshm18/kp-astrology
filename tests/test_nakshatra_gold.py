"""Regression against Nakshatra Gold, the benchmark program for this engine.

Reference values are copied from the Nakshatra Gold printout
of a sample chart (not included, page 2): 09/04/1957 08:45:00, Allahabad
81E50 25N27, zone +5:30, mean node, Placidus, KP ayanamsa 23-10-13.
Default Settings() must reproduce it: every lord and house exactly, every
longitude within 1.5 arc-seconds.
"""
import pytest

from kp import compute_chart

SIGNS = ["Ari", "Tau", "Gem", "Can", "Leo", "Vir", "Lib", "Sco", "Sag", "Cap", "Aqu", "Pis"]
AB = {"Sun": "Su", "Moon": "Mo", "Mars": "Ma", "Mercury": "Me", "Jupiter": "Ju",
      "Venus": "Ve", "Saturn": "Sa", "Rahu": "Ra", "Ketu": "Ke"}

# planet: (sign, d-m-s, sign/star/sub/sub-sub lords, house, houses signified)
PLANETS = {
    "Sun":     ("Pis", "25-50-32", "Ju Me Ra Mo", 11, [2, 4, 5, 11, 12]),
    "Moon":    ("Can", "12-40-56", "Mo Sa Ma Ve", 3,  [3, 7, 9, 10]),
    "Mars":    ("Tau", "20-48-26", "Ve Mo Ve Ve", 1,  [1, 3, 7, 12]),
    "Mercury": ("Ari", "13-43-02", "Ma Ve Ve Su", 12, [1, 2, 5, 6, 11, 12]),
    "Jupiter": ("Vir", "00-58-24", "Me Su Ra Mo", 4,  [4, 8, 11]),
    "Venus":   ("Pis", "24-26-23", "Ju Me Ra Ju", 11, [1, 2, 5, 6, 11, 12]),
    "Saturn":  ("Sco", "20-55-25", "Ma Me Ve Sa", 7,  [2, 5, 7, 9, 10, 12]),
    "Rahu":    ("Lib", "28-20-49", "Ve Ju Ve Me", 6,  [1, 4, 6, 8, 11]),
    "Ketu":    ("Ari", "28-20-49", "Ma Su Mo Ve", 12, [1, 4, 7, 11, 12]),
}
# cusp: (sign, d-m-s, sign/star/sub/sub-sub lords)
CUSPS = {
    1: ("Tau", "17-13-25", "Ve Mo Sa Ra"),  2: ("Gem", "11-57-43", "Me Ra Sa Ra"),
    3: ("Can", "05-46-31", "Mo Sa Me Ke"),  4: ("Leo", "02-15-00", "Su Ke Ve Sa"),
    5: ("Vir", "04-07-33", "Me Su Sa Su"),  6: ("Lib", "10-56-30", "Ve Ra Sa Me"),
    7: ("Sco", "17-13-25", "Ma Me Me Ve"),  8: ("Sag", "11-57-43", "Ju Ke Me Ve"),
    9: ("Cap", "05-46-31", "Sa Su Me Ve"),  10: ("Aqu", "02-15-00", "Sa Ma Ke Ra"),
    11: ("Pis", "04-07-33", "Ju Sa Sa Ve"), 12: ("Ari", "10-56-30", "Ma Ke Sa Ra"),
}


def _lon(sign, dms):
    d, m, s = (int(x) for x in dms.split("-"))
    return SIGNS.index(sign) * 30 + d + m / 60 + s / 3600


def _lords(o):
    return " ".join(AB[o[k]] for k in ("sign_lord", "star_lord", "sub_lord", "sub_sub_lord"))


@pytest.fixture(scope="module")
def chart():
    return compute_chart("Example", "1957-04-09", "08:45:00", 25 + 27 / 60, 81 + 50 / 60, 5.5)


def test_ayanamsa(chart):
    assert chart["ayanamsa"]["dms"] == "23:10:13"


def test_planets(chart):
    for p in chart["planets"]:
        sign, dms, lords, house, _ = PLANETS[p["planet"]]
        assert abs(p["longitude"] - _lon(sign, dms)) * 3600 < 1.5, p["planet"]
        assert _lords(p) == lords, p["planet"]
        assert p["house"] == house, p["planet"]
    retro = {p["planet"] for p in chart["planets"] if p["retrograde"]} - {"Rahu", "Ketu"}
    assert retro == {"Jupiter", "Saturn"}


def test_cusps(chart):
    for c in chart["cusps"]:
        sign, dms, lords = CUSPS[c["house"]]
        assert abs(c["longitude"] - _lon(sign, dms)) * 3600 < 1.5, c["house"]
        assert _lords(c) == lords, c["house"]


def test_planet_significators_including_node_sign_lord_rule(chart):
    for row in chart["significators"]["planets"]:
        assert row["all_houses"] == PLANETS[row["planet"]][4], row["planet"]


def test_dasha_balance(chart):
    b = chart["dasha"]["balance"]
    assert (b["lord"], b["years"], b["months"], round(b["days"])) == ("Saturn", 5, 8, 4)
