"""Event definitions (protocol §7) and the master house-grouping table 8A, as data.

Every grouping row of 8A is in ``ROWS`` exactly as written (tests/test_rules_events.py
re-reads the protocol's own table and compares). ``EVENTS`` is what a caller picks from:
one entry per row, except Childbirth, whose two rows (female / male chart) are one
event resolved by the chart's gender. Multi-cusp rows ("4th (basic), 9th (higher)",
"4th or 9th", "9th or 12th") carry ``cusp_options``; the first option is the default.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

CATEGORIES = ["Career", "Relationships", "Health", "Financial", "Other"]

# Special-check flags
PUNARPHOO = "punarphoo"          # 9.1C marriage-family queries
BARREN = "barren_signs"          # §13 childbirth
BADHAKA = "badhaka"              # 9.8 health / longevity / obstacle queries only


@dataclass(frozen=True)
class Row:
    """One row of table 8A."""
    id: str
    label: str                    # the row label as printed in 8A
    primary: str                  # primary-cusp cell as printed
    cusp_options: tuple           # ((cusp, note), ...) - first = default
    favorable: tuple
    unfavorable: tuple
    favorable_note: str = ""      # e.g. "CAUSE loss"
    unfavorable_note: str = ""
    supporting: tuple = ()        # ((cusp or "badhaka", note), ...)


@dataclass(frozen=True)
class Event:
    id: str
    category: str
    label: str
    rows: tuple                   # row ids; >1 only for Childbirth (female, male)
    definition: Optional[str] = None
    not_event: Optional[str] = None
    flags: tuple = ()
    sensitive: bool = False
    note: str = ""


R = Row
ROWS: dict[str, Row] = {r.id: r for r in [
    R("career", "Career / Job Prospects", "10th", ((10, ""),), (2, 6, 10, 11), (1, 5, 8, 12)),
    R("job_change", "Job Change", "10th", ((10, ""),), (2, 3, 6, 10, 11), (1, 5, 8, 12),
      supporting=((6, "new service"), (3, "change"))),
    R("promotion", "Promotion", "10th", ((10, ""),), (2, 6, 10, 11), (1, 5, 8, 12),
      supporting=((11, "desire fulfillment"),)),
    R("salary_increase", "Salary Increase", "2nd", ((2, ""),), (2, 6, 10, 11), (1, 5, 8, 12),
      supporting=((11, "gains"),)),
    R("government_job", "Government Job", "10th", ((10, ""),), (2, 6, 10, 11), (1, 5, 8, 12),
      supporting=((6, "service"), (9, "government/authority"))),
    R("job_loss", "Job Loss", "10th", ((10, ""),), (1, 5, 8, 12), (2, 6, 10, 11),
      "CAUSE loss", "PREVENT loss"),
    R("business_start", "Business Start", "7th", ((7, ""),), (2, 7, 10, 11), (1, 5, 8, 12),
      supporting=((10, "profession"),)),
    R("marriage", "Marriage", "7th", ((7, ""),), (2, 7, 11), (1, 6, 10, 12),
      supporting=((2, "family"), (11, "desire"))),
    R("divorce", "Divorce / Separation", "7th", ((7, ""),), (1, 6, 10, 12), (2, 7, 11),
      "CAUSE separation", "PREVENT"),
    R("love_relationship", "Love Relationship", "5th", ((5, ""),), (5, 7, 11), (1, 6, 12),
      supporting=((7, "partnership"),)),
    R("second_marriage", "Second Marriage", "9th (2nd from 8th)", ((9, "2nd from 8th"),), (2, 7, 9, 11),
      (1, 6, 10, 12), supporting=((7, ""), (11, ""))),
    R("health_good", "Health (Good)", "1st", ((1, ""),), (1, 5, 9, 11), (6, 8, 12)),
    R("disease", "Disease / Illness", "1st", ((1, ""),), (6, 8, 12), (1, 5, 9, 11),
      "CAUSE illness", "PREVENT", supporting=((6, "disease house"),)),
    R("surgery", "Surgery", "1st", ((1, ""),), (6, 8, 12), (1, 5, 9, 11),
      supporting=((8, "surgery specific"),)),
    R("recovery", "Recovery from Illness", "1st", ((1, ""),), (1, 5, 9, 11), (6, 8, 12),
      supporting=((11, "cure"),)),
    R("longevity_threat", "Longevity Threat", "1st", ((1, ""),), (2, 7, 12), (1, 3, 8),
      "Maraka + Moksha", "longevity", supporting=(("badhaka", "Badhaka house"),)),
    R("wealth", "Wealth / Income", "2nd", ((2, ""),), (2, 6, 10, 11), (5, 8, 12),
      supporting=((11, "gains"),)),
    R("property_purchase", "Property Purchase", "4th", ((4, ""),), (4, 11, 12), (3, 5, 10),
      supporting=((11, "fulfillment"), (12, "investment"))),
    R("property_sale", "Property Sale", "4th", ((4, ""),), (3, 5, 10), (4, 11),
      "negation of 4th", supporting=((10, "public dealing"),)),
    R("vehicle_purchase", "Vehicle Purchase", "4th", ((4, ""),), (4, 11), (3, 5, 10)),
    R("foreign_travel", "Foreign Travel", "12th", ((12, ""),), (3, 9, 12), (),
      supporting=((9, "long journey"),)),
    R("foreign_settlement", "Foreign Settlement", "12th", ((12, ""),), (3, 9, 12), (1, 4, 11),
      "", "homeland attachment", supporting=((4, "negation check"),)),
    R("education", "Education Success", "4th (basic), 9th (higher)", ((4, "basic"), (9, "higher")),
      (4, 9, 11), (3, 8, 12), supporting=((11, "success"),)),
    R("exam_pass", "Exam Pass", "4th or 9th", ((4, ""), (9, "")), (4, 9, 11), (8, 12)),
    R("childbirth_female", "Childbirth (Female chart)", "5th", ((5, ""),), (2, 5, 11), (4, 8, 10, 12),
      supporting=((11, "fulfillment"),)),
    R("childbirth_male", "Childbirth (Male chart)", "11th", ((11, ""),), (2, 5, 11), (4, 8, 10, 12),
      supporting=((5, "children"),)),
    R("legal_victory", "Legal Victory", "6th", ((6, ""),), (1, 2, 3, 6, 10, 11), (7, 8, 12)),
    R("legal_defeat", "Legal Defeat", "6th", ((6, ""),), (7, 8, 12), (1, 6, 11), "opponent wins"),
    R("loan_approval", "Loan Approval", "6th", ((6, ""),), (2, 6, 11), (5, 8, 12)),
    R("spiritual_progress", "Spiritual Progress", "9th or 12th", ((9, ""), (12, "")), (5, 9, 12), ()),
]}

E = Event
EVENTS: list[Event] = [
    # Career
    E("career", "Career", "Career / Job Prospects", ("career",)),
    E("job_change", "Career", "Job Change", ("job_change",),
      "Exit current employer + join new employer", "Verbal assurance, internal team change"),
    E("promotion", "Career", "Promotion", ("promotion",),
      "Official grade/designation change", "Workload increase, role expansion"),
    E("salary_increase", "Career", "Salary Increase", ("salary_increase",),
      "Fixed CTC/base pay rise", "Performance bonus, one-time reward"),
    E("job_loss", "Career", "Job Loss / Termination", ("job_loss",),
      "Involuntary exit", "Voluntary resignation"),
    E("government_job", "Career", "Government Job", ("government_job",),
      "Selection + appointment", "Application submission only"),
    E("business_start", "Career", "Business Start", ("business_start",),
      "Registration + active operations", "Idea stage, planning"),
    # Relationships
    E("marriage", "Relationships", "Marriage", ("marriage",),
      "Legal/ceremonial union", "Engagement, verbal commitment", (PUNARPHOO,)),
    E("divorce", "Relationships", "Divorce / Separation", ("divorce",),
      "Legal dissolution or permanent physical separation", "Temporary fight, silent treatment"),
    E("love_relationship", "Relationships", "Love Relationship", ("love_relationship",),
      "Mutual romantic involvement begins", "One-sided attraction", (PUNARPHOO,)),
    E("second_marriage", "Relationships", "Second Marriage", ("second_marriage",),
      "New union after first ends", "Extramarital affair", (PUNARPHOO,)),
    # Health
    E("health_good", "Health", "Health (Good)", ("health_good",), flags=(BADHAKA,)),
    E("disease", "Health", "Illness / Disease", ("disease",),
      "Diagnosed condition affecting normal life", "Mild cold, one-day fatigue", (BADHAKA,)),
    E("surgery", "Health", "Surgery", ("surgery",),
      "Planned or emergency surgical procedure", "Diagnostic tests, scans", (BADHAKA,)),
    E("recovery", "Health", "Recovery", ("recovery",),
      "Doctor-confirmed restoration to normal health", "Temporary symptom relief", (BADHAKA,)),
    E("longevity_threat", "Health", "Longevity Threat", ("longevity_threat",), flags=(BADHAKA,),
      sensitive=True),
    # Financial
    E("wealth", "Financial", "Wealth Gain", ("wealth",),
      "Measurable net-worth increase (income, inheritance, windfall)", "Paper gains in stock market"),
    E("property_purchase", "Financial", "Property Purchase", ("property_purchase",),
      "Legal acquisition of immovable property", "Search, negotiation"),
    E("property_sale", "Financial", "Property Sale", ("property_sale",),
      "Legal transfer of owned property", "Listing, receiving offers"),
    E("loan_approval", "Financial", "Loan Approval", ("loan_approval",),
      "Sanctioned credit from institution", "Loan application"),
    # Other
    E("foreign_travel", "Other", "Foreign Travel", ("foreign_travel",),
      "Travel outside country of residence", "Domestic travel"),
    E("foreign_settlement", "Other", "Foreign Settlement", ("foreign_settlement",),
      "Permanent/semi-permanent relocation abroad", "Short trip or tourist visa"),
    E("education", "Other", "Education Success", ("education",),
      "Passing exam / degree / admission", "Attending coaching"),
    E("exam_pass", "Other", "Exam Pass", ("exam_pass",)),
    E("childbirth", "Other", "Childbirth", ("childbirth_female", "childbirth_male"),
      "Live birth of a child", "Conception, pregnancy", (BARREN,),
      note="Primary cusp by chart gender: 5th for a female chart, 11th for a male chart."),
    E("legal_victory", "Other", "Legal Victory", ("legal_victory",),
      "Court judgment in favor", "Filing a case"),
    E("legal_defeat", "Other", "Legal Defeat", ("legal_defeat",)),
    E("vehicle_purchase", "Other", "Vehicle Purchase", ("vehicle_purchase",),
      "Taking delivery of a vehicle", "Booking, loan approval"),
    E("spiritual_progress", "Other", "Spiritual Progress", ("spiritual_progress",)),
]
EVENTS_BY_ID = {e.id: e for e in EVENTS}

# Events whose Team A are the houses that CAUSE an adverse outcome (8A marks them so).
ADVERSE = {"job_loss", "divorce", "disease", "surgery", "longevity_threat", "property_sale", "legal_defeat"}


class EventError(ValueError):
    pass


def _houses(xs, what) -> tuple:
    try:
        out = sorted({int(x) for x in xs})
    except (TypeError, ValueError):
        raise EventError(f"{what}: house numbers must be integers 1-12")
    if any(not 1 <= h <= 12 for h in out):
        raise EventError(f"{what}: house numbers must be 1-12")
    return tuple(out)


def _norm_gender(g: Optional[str]) -> Optional[str]:
    g = (g or "").strip().lower()
    return {"female": "female", "f": "female", "male": "male", "m": "male"}.get(g)


def resolve(event_id: Optional[str] = None, *, custom: Optional[dict] = None,
            cusp_override: Optional[int] = None, cusp_option: Optional[int] = None,
            gender: Optional[str] = None, allow_sensitive: bool = True) -> dict:
    """The locked grouping for one analysis: event + 8A row + primary cusp (+ how it was chosen).

    custom = {"label", "cusp", "favorable": [...], "unfavorable": [...]} for a fully custom event.
    cusp_option picks among a multi-cusp row's listed cusps; cusp_override (8C) replaces the
    primary cusp with any cusp 1-12 while keeping the row's grouping."""
    if custom is not None:
        cusp = int(custom.get("cusp") or 0)
        if not 1 <= cusp <= 12:
            raise EventError("custom event: cusp must be 1-12")
        fav = _houses(custom.get("favorable") or [], "favorable houses")
        unfav = _houses(custom.get("unfavorable") or [], "unfavorable houses")
        if not fav:
            raise EventError("custom event: at least one favorable house is required")
        if set(fav) & set(unfav):
            raise EventError("custom event: a house cannot be both favorable and unfavorable")
        label = (str(custom.get("label") or "").strip() or "Custom event")[:120]
        return {"event_id": "custom", "row_id": None, "category": "Custom", "label": label,
                "row_label": "Custom grouping (caller-specified)", "definition": None, "not_event": None,
                "primary_cell": f"{cusp}", "cusp": cusp, "cusp_source": "user-specified (custom event)",
                "cusp_options": [cusp], "favorable": list(fav), "unfavorable": list(unfav),
                "favorable_note": "", "unfavorable_note": "", "supporting": [], "flags": [],
                "sensitive": False, "adverse": False, "custom": True, "notes": []}

    ev = EVENTS_BY_ID.get(event_id or "")
    if ev is None:
        raise EventError(f"unknown event: {event_id!r}")
    if ev.sensitive and not allow_sensitive:
        raise EventError(f"'{ev.label}' is a sensitive event and is disabled in settings")
    notes = []
    if len(ev.rows) == 1:
        row = ROWS[ev.rows[0]]
    else:                                   # Childbirth: by chart gender
        g = _norm_gender(gender)
        if g is None:
            raise EventError("Childbirth needs the chart gender (Female -> 5th cusp, Male -> 11th cusp); "
                             "set the client's gender or pass gender")
        row = ROWS["childbirth_female" if g == "female" else "childbirth_male"]
        notes.append(f"8A row chosen by chart gender: {row.label}")
    options = [c for c, _ in row.cusp_options]
    if cusp_option is not None and cusp_option not in options:
        raise EventError(f"cusp option {cusp_option} is not listed for {row.label} (options: {options})")
    cusp = cusp_option if cusp_option is not None else options[0]
    if len(options) > 1:
        src = ("auto-selected: row option chosen by caller" if cusp_option is not None
               else "auto-selected: first option listed in 8A")
        notes.append(f"8A lists {row.primary} for this row; {cusp}th used")
    else:
        src = "auto-selected from 8A"
    if cusp_override is not None:
        if not 1 <= int(cusp_override) <= 12:
            raise EventError("cusp override must be 1-12")
        if int(cusp_override) != cusp:
            notes.append(f"Primary cusp overridden by user: {cusp_override} instead of {cusp} (8C); "
                         f"the 8A grouping is unchanged")
            cusp, src = int(cusp_override), "user-specified (8C override)"
    return {"event_id": ev.id, "row_id": row.id, "category": ev.category, "label": ev.label,
            "row_label": row.label, "definition": ev.definition, "not_event": ev.not_event,
            "primary_cell": row.primary, "cusp": cusp, "cusp_source": src,
            "cusp_options": [{"cusp": c, "note": n} for c, n in row.cusp_options],
            "favorable": list(row.favorable), "unfavorable": list(row.unfavorable),
            "favorable_note": row.favorable_note, "unfavorable_note": row.unfavorable_note,
            "supporting": [{"cusp": c, "note": n} for c, n in row.supporting],
            "flags": list(ev.flags), "sensitive": ev.sensitive, "adverse": ev.id in ADVERSE,
            "custom": False, "notes": notes}


def catalog(include_sensitive: bool = False) -> list[dict]:
    """Events grouped by category (for GET /api/events)."""
    out = []
    for cat in CATEGORIES:
        evs = []
        for ev in EVENTS:
            if ev.category != cat or (ev.sensitive and not include_sensitive):
                continue
            rows = [ROWS[r] for r in ev.rows]
            evs.append({
                "id": ev.id, "label": ev.label, "definition": ev.definition, "not_event": ev.not_event,
                "sensitive": ev.sensitive, "flags": list(ev.flags), "note": ev.note,
                "adverse": ev.id in ADVERSE,
                "rows": [{"id": r.id, "label": r.label, "primary": r.primary,
                          "cusp_options": [{"cusp": c, "note": n} for c, n in r.cusp_options],
                          "favorable": list(r.favorable), "unfavorable": list(r.unfavorable),
                          "favorable_note": r.favorable_note, "unfavorable_note": r.unfavorable_note,
                          "supporting": [{"cusp": c, "note": n} for c, n in r.supporting]}
                         for r in rows],
                "needs_gender": len(ev.rows) > 1,
            })
        out.append({"category": cat, "events": evs})
    return out
