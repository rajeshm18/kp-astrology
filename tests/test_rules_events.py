"""Table 8A integrity: re-read the protocol's own house-grouping table and compare it with
kp_rules.events.ROWS (labels, primary cusps, Team A, Team B, notes, supporting cusps)."""
import os
import re
from pathlib import Path

import pytest

from kp_rules import events as ev

SKILL_FILE = Path(os.environ.get("KP_SKILL_FILE") or "no-skill-file")   # optional live protocol file
SNAPSHOT = Path(__file__).parent / "data" / "house-groupings.snapshot.md"


def source_text() -> str:
    """The live protocol file when present (read-only), else the snapshot copied from it."""
    return (SKILL_FILE if SKILL_FILE.is_file() else SNAPSHOT).read_text(encoding="utf-8")


def parse_8a(text: str) -> list[dict]:
    sec = text.split("## 2. Master house-grouping table (8A)")[1].split("## 3.")[0]
    rows = []
    for line in sec.splitlines():
        if not line.startswith("| **"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        assert len(cells) == 5, line
        label = cells[0].strip("*").strip()

        def houses(cell):
            if cell in ("—", "-", ""):
                return [], ""
            m = re.match(r"^([\d,\s]+)(?:\((.*)\))?$", cell)
            assert m, cell
            return [int(x) for x in re.findall(r"\d+", m.group(1))], (m.group(2) or "").strip()

        fav, fnote = houses(cells[2])
        unfav, unote = houses(cells[3])
        primary = [int(x) for x in re.findall(r"(\d+)(?:st|nd|rd|th)", re.sub(r"\([^)]*\)", "", cells[1]))]
        supporting = []
        if cells[4] not in ("—", "-", ""):
            for part in re.findall(r"[^,(]+(?:\([^)]*\))?", cells[4]):
                part = part.strip()
                if not part:
                    continue
                m = re.match(r"^(\d+)(?:st|nd|rd|th)\s*(?:\((.*)\))?$", part)
                if m:
                    supporting.append((int(m.group(1)), (m.group(2) or "").strip()))
                else:
                    assert part == "Badhaka house", part
                    supporting.append(("badhaka", part))
        rows.append({"label": label, "primary_cell": cells[1], "primary": primary, "favorable": fav,
                     "favorable_note": fnote, "unfavorable": unfav, "unfavorable_note": unote,
                     "supporting": supporting})
    return rows


SOURCE_ROWS = parse_8a(source_text())


def test_source_parsed():
    assert len(SOURCE_ROWS) >= 29


def test_every_8a_row_present_and_no_extra_rows():
    ours = {r.label for r in ev.ROWS.values()}
    theirs = [r["label"] for r in SOURCE_ROWS]
    assert len(theirs) == len(set(theirs))
    assert set(theirs) == ours
    assert len(ev.ROWS) == len(SOURCE_ROWS)


@pytest.mark.parametrize("src", SOURCE_ROWS, ids=lambda r: r["label"])
def test_row_identical(src):
    row = next(r for r in ev.ROWS.values() if r.label == src["label"])
    assert list(row.favorable) == sorted(src["favorable"]) == src["favorable"]
    assert list(row.unfavorable) == sorted(src["unfavorable"]) == src["unfavorable"]
    assert row.favorable_note == src["favorable_note"]
    assert row.unfavorable_note == src["unfavorable_note"]
    assert [c for c, _ in row.cusp_options] == src["primary"]
    assert row.primary == src["primary_cell"]
    assert list(row.supporting) == src["supporting"]


def test_snapshot_still_matches_live_protocol():
    if not SKILL_FILE.exists():
        pytest.skip("protocol skill folder not on this machine")
    assert parse_8a(SKILL_FILE.read_text(encoding="utf-8")) == parse_8a(SNAPSHOT.read_text(encoding="utf-8"))


def test_events_reference_rows_and_definitions():
    used = {r for e in ev.EVENTS for r in e.rows}
    assert used == set(ev.ROWS)                       # every row reachable from the picker
    assert ev.EVENTS_BY_ID["longevity_threat"].sensitive is True
    assert [e.id for e in ev.EVENTS if e.sensitive] == ["longevity_threat"]
    text = source_text()
    for e in ev.EVENTS:                               # definitions are copied verbatim from §7
        if e.definition:
            assert f"| {e.definition} | {e.not_event} |" in text, e.id


def test_resolve_multi_cusp_override_gender_custom():
    r = ev.resolve("education")
    assert r["cusp"] == 4 and "first option" in r["cusp_source"]
    assert ev.resolve("education", cusp_option=9)["cusp"] == 9
    with pytest.raises(ev.EventError):
        ev.resolve("education", cusp_option=10)
    assert ev.resolve("exam_pass", cusp_option=9)["cusp"] == 9
    assert ev.resolve("spiritual_progress")["cusp"] == 9
    assert ev.resolve("spiritual_progress", cusp_option=12)["cusp"] == 12
    assert ev.resolve("second_marriage")["cusp"] == 9
    o = ev.resolve("marriage", cusp_override=5)
    assert o["cusp"] == 5 and o["favorable"] == [2, 7, 11] and o["cusp_source"].startswith("user-specified")
    assert ev.resolve("childbirth", gender="Female")["cusp"] == 5
    assert ev.resolve("childbirth", gender="male")["cusp"] == 11
    with pytest.raises(ev.EventError):
        ev.resolve("childbirth", gender="Other")
    with pytest.raises(ev.EventError):
        ev.resolve("longevity_threat", allow_sensitive=False)
    c = ev.resolve(custom={"label": "Test", "cusp": 3, "favorable": [3, 9], "unfavorable": [8]})
    assert c["cusp"] == 3 and c["favorable"] == [3, 9] and c["unfavorable"] == [8] and c["custom"]
    with pytest.raises(ev.EventError):
        ev.resolve(custom={"cusp": 3, "favorable": [3], "unfavorable": [3]})
    with pytest.raises(ev.EventError):
        ev.resolve("nonsense")


def test_catalog_hides_sensitive():
    flat = [e["id"] for c in ev.catalog() for e in c["events"]]
    assert "longevity_threat" not in flat and "marriage" in flat
    assert "longevity_threat" in [e["id"] for c in ev.catalog(include_sensitive=True) for e in c["events"]]
