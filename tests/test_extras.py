"""Nakshatra Gold extras (kp/extras.py) against a Nakshatra Gold sample printout (not included)
(09/04/1957 08:45 IST, Allahabad 81E50 25N27): Fortuna, Navamsa, panchang header, SL % / SL in St,
4-step tables and Rahu/Ketu sign/star lords at the report's ruling-planet moment."""
import pytest

from kp import compute_chart
from kp.extras import chart_extras, four_step, fortuna, navamsa, node_represents, panchang

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn",
         "Aquarius", "Pisces"]


@pytest.fixture(scope="module")
def chart():
    return compute_chart("Example", "1957-04-09", "08:45:00", 25 + 27 / 60, 81 + 50 / 60, 5.5)


def _sec(hms):
    h, m, s = (int(x) for x in hms.replace("-", ":").split(":"))
    return h * 3600 + m * 60 + s


def test_fortuna_rasi_and_bhav_chalit(chart):
    f = fortuna(chart)
    assert f["day_birth"] and f["sign"] == "Virgo"          # Rasi chart: Fo with Ju(R) in Virgo
    assert f["house"] == 4                                    # Bhav Chalit: "Ju Fo" in the 4th
    assert f["sign_lord"] == "Mercury" and f["star_lord"] == "Sun"


def test_fortuna_night_formula():
    """Night birth: Asc + Sun - Moon (day formula differs)."""
    c = compute_chart("n", "1957-04-09", "22:30:00", 25.45, 81.8333333, 5.5)
    f = fortuna(c)
    pl = {p["planet"]: p["longitude"] for p in c["planets"]}
    asc = c["cusps"][0]["longitude"]
    assert not f["day_birth"]
    assert abs(f["longitude"] - (asc + pl["Sun"] - pl["Moon"]) % 360) < 1e-9


def test_navamsa_matches_reference(chart):
    n = navamsa(chart)
    assert n["ascendant"]["sign"] == "Gemini"
    expected = {"Sun": "Aquarius", "Moon": "Libra", "Mars": "Cancer", "Mercury": "Leo", "Jupiter": "Capricorn",
                "Venus": "Aquarius", "Saturn": "Capricorn", "Rahu": "Gemini", "Ketu": "Sagittarius"}
    assert {p["planet"]: p["sign"] for p in n["planets"]} == expected


def test_panchang_header(chart):
    pc = panchang(chart)
    assert pc["weekday"] == pc["civil_weekday"] == "Tuesday"
    assert abs(_sec(pc["sunrise"][11:19]) - _sec("05-46-17")) <= 30
    assert abs(_sec(pc["sunset"][11:19]) - _sec("18-22-43")) <= 30
    assert pc["sidereal_time"] == "21:50:46"
    assert pc["tithi"]["text"] == "Shukla Paksha - Navami" and pc["tithi"]["number"] == 9
    assert (pc["nakshatra"]["name"], pc["nakshatra"]["pada"]) == ("Pushya", 3)
    assert pc["yoga"]["name"] == "Dhriti" and pc["karana"]["name"] == "Kaulava"


def test_cusp_sl_percent_and_sl_in_star(chart):
    ref = {1: (73.76, "Mercury"), 2: (71.88, "Mercury"), 3: (17.52, "Venus"), 4: (66.25, "Mercury"),
           5: (53.33, "Mercury"), 6: (23.55, "Mercury"), 7: (29.49, "Venus"), 8: (27.39, "Venus"),
           9: (35.17, "Venus"), 10: (46.44, "Sun"), 11: (37.54, "Mercury"), 12: (76.19, "Mercury")}
    for r in chart_extras(chart)["cusp_sub"]:
        pct, st = ref[r["cusp"]]
        assert abs(r["sl_percent"] - pct) <= 0.0101, r
        assert r["sl_in_star"] == st, r


def test_four_step_tables_consistent(chart):
    fs = four_step(chart)
    pl = {p["planet"]: p for p in chart["planets"]}
    assert len(fs["cusps"]) == 12 and len(fs["planets"]) == 9
    c1 = fs["cusps"][0]                                    # Tau 17-13-25: Ve / Mo / Sa, Sa in Me's star
    assert [c1[k]["planet"] for k in ("RL", "STL", "SL", "SubStl")] == ["Venus", "Moon", "Saturn", "Mercury"]
    assert c1["RL"]["in"] == 11 and c1["RL"]["owns"] == [1, 6]
    sun = fs["planets"][0]                                 # Sun: Ju Me Ra -> Rahu in Jupiter's star
    assert [sun[k]["planet"] for k in ("Pla", "STL", "SL", "SubStl")] == ["Sun", "Mercury", "Rahu", "Jupiter"]
    rahu = next(r for r in fs["planets"] if r["planet"] == "Rahu")
    assert rahu["Pla"]["in"] == pl["Rahu"]["house"] == 6
    assert rahu["Pla"]["owns"] == [1, 6]                  # node: houses owned by its sign lord Venus


def test_node_represents_text(chart):
    nr = node_represents(chart)
    for n in ("Rahu", "Ketu"):
        r = nr[n]
        assert r["text"].startswith(f"{n} Represents - ") and r["text"].endswith(r["sign_lord"])
    assert nr["Rahu"]["sign_lord"] == "Venus" and nr["Ketu"]["sign_lord"] == "Mars"


def test_rp_moment_nodes_match_report():
    """Page 2: 'RP Time : At 17:24:53 Hrs. On 11/11/2026 ... Rahu : Sa / Ma, Ketu : Su / Ke'."""
    rp = compute_chart("rp", "2026-11-11", "17:24:53", 25.45, 81.8333333, 5.5)
    nr = node_represents(rp)
    assert nr["Rahu"]["short"] == "Rahu : Sa / Ma" and nr["Ketu"]["short"] == "Ketu : Su / Ke"


def test_extras_do_not_change_chart(chart):
    import copy
    import json
    before = json.dumps(chart, sort_keys=True, default=str)
    chart_extras(copy.deepcopy(chart))
    chart_extras(chart)
    assert json.dumps(chart, sort_keys=True, default=str) == before
