"""kp_rules.verdict must reproduce the owner's kp_verdict.py exactly.

tests/data/kp_verdict_recorded.json holds the REAL stdout of the original script for 10
weigh and 10 dba inputs (recorded by running the script, not written by hand)."""
import json
from pathlib import Path

import pytest

from kp_rules.verdict import dba, weigh

REC = json.loads((Path(__file__).parent / "data" / "kp_verdict_recorded.json").read_text(encoding="utf-8"))


def _h(s):
    return [int(x) for x in s.split(",") if x.strip()] if s else []


def _p(spec):
    name, _, houses = spec.partition(":")
    return name.strip(), _h(houses)


@pytest.mark.parametrize("case", REC["weigh"], ids=lambda c: c["input"]["star_houses"] or "empty")
def test_weigh_matches_original_script(case):
    i = case["input"]
    out = weigh(_h(i["favorable"]), _h(i["unfavorable"]), _h(i["planet_houses"]), _h(i["star_houses"]),
                _h(i["sub_houses"]))
    assert "\n".join(out["lines"]) + "\n" == case["stdout"]
    assert out["verdict"] == case["stdout"].split("VERDICT: ")[1].split("\n")[0]
    assert f"NET SCORE: {out['net']:+d}" in case["stdout"]


@pytest.mark.parametrize("case", REC["dba"], ids=lambda c: c["input"]["a"])
def test_dba_matches_original_script(case):
    i = case["input"]
    out = dba(_h(i["favorable"]), _h(i["unfavorable"]), _p(i["d"]), _p(i["b"]), _p(i["a"]),
              i.get("primary_house"))
    assert "\n".join(out["lines"]) + "\n" == case["stdout"]
    assert out["verdict"] == case["stdout"].split("VERDICT: ")[1].split("\n")[0]


def test_recorded_cases_cover_every_outcome():
    first_word = lambda c: c["stdout"].split("VERDICT: ")[1].split("\n")[0].split(" ")[0]  # noqa: E731
    weigh_verdicts = {first_word(c) for c in REC["weigh"]}
    dba_verdicts = {first_word(c) for c in REC["dba"]}
    assert {"YES", "NO", "CONDITIONAL"} <= weigh_verdicts
    assert {"STRONG", "MODERATE", "WEAK", "BLOCKED"} <= dba_verdicts
    assert len(REC["weigh"]) >= 8 and len(REC["dba"]) >= 8
