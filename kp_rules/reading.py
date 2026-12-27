"""analyze_event / general_reading / render_text - the protocol's output, as data and as text."""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from kp.dasha import expand, period_at

from . import events as ev
from .common import (NODES, chart_tz, houses_for, iso_date, local_midnight_jd, node_resolution, ordinal,
                     today_in)
from .promise import chain, confidence, decide, promise, simple_word
from .postdiction import postdict, render_postdiction
from . import plain as plain_words
from .rotation import rotate_chart
from .transit import refine as transit_refine
from .rp import confirm, ruling_for_horary
from .timing import TRANSIT_SKIP, timing as run_timing
from .verdict import dba, weigh

PROTOCOL = "Master Protocol v4.0 (KP)"
DISCLAIMER = ("Rule-based interpretive guidance from the KP protocol — not a certainty, and never a substitute "
              "for the person's own judgment or for professional advice on health, financial, legal or major "
              "life decisions.")
CLOSE = "Would you like to check another period or event?"
SIG_NOTE = ("Significator strength ranking: pre-computed lists used as provided (engine 'all houses' = star "
            "lord's occupancy, own occupancy, star lord's ownership, own ownership; Rahu/Ketu also their sign "
            "lord's houses).")


def _rng(p) -> str:
    s = f"{iso_date(p['window_start'])} to {iso_date(p['window_end'])}"
    if p.get("clipped"):
        s += f" (in range; full Antara {iso_date(p['start'])} to {iso_date(p['end'])})"
    return s


# ------------------------------------------------------------------ analysis
def analyze_event(chart: dict, event_id: Optional[str] = None, *, custom: Optional[dict] = None,
                  cusp_override: Optional[int] = None, cusp_option: Optional[int] = None,
                  gender: Optional[str] = None, anchor: Optional[date] = None, range_years: float = 5.0,
                  rp: Optional[dict] = None, allow_sensitive: bool = True, subject: str = "",
                  rotation: Optional[dict] = None, event_date: Optional[date] = None,
                  event_date_precision: str = "day", age: Optional[float] = None) -> dict:
    """One complete, JSON-serialisable event analysis. ``rp`` = rp.ruling_at(...) output (optional).
    ``rotation`` = rotation.resolve_rotation(...) output: judge a relative from their house as 1st.
    ``event_date`` = postdiction mode: the event is known to have happened on that date; the analysis
    runs blind (anchor = that date unless given) and then MATCH / PARTIAL MATCH / MISMATCH is added."""
    if rotation and not chart.get("rotation"):
        chart = rotate_chart(chart, rotation)
    if event_date is not None and anchor is None:
        anchor = event_date
    resolved = ev.resolve(event_id, custom=custom, cusp_override=cusp_override, cusp_option=cusp_option,
                          gender=gender, allow_sensitive=allow_sensitive)
    horary = chart.get("kind") == "horary"
    tz = chart_tz(chart)
    horary_anchor = False
    if horary and anchor is None:                  # H2: horary timing runs from the judgement date
        anchor, horary_anchor = date.fromisoformat(chart["moment"]["local"][:10]), True
    pr = promise(chart, resolved)
    v = pr["verdict"]
    blocked = None
    if horary:
        rc = next(c for c in pr["checks"] if c["id"] == "retrograde")
        if rc["details"].get("blocked"):
            d = rc["details"]
            jd = d.get("direct_jd") or chart["dasha"]["mahadashas"][-1]["end_jd"]
            blocked = {"jd": jd, "planet": d["planet"], "direct_on": d.get("direct_on"),
                       "reason": f"horary 9.1A: CSL star lord {d['planet']} retrograde — BLOCKED until it turns "
                                 f"direct" + (f" ({d['direct_on'][:10]})" if d.get("direct_on") else "")}
    tm = run_timing(chart, resolved, v, anchor, range_years, tz, blocked_until=blocked)
    if horary_anchor:
        tm["anchor_source"] = "horary judgement date"
        tm["anchor_line"] = f"Anchor Date = {tm['anchor']} (horary judgement date)"
    conf = confidence(pr, tm)
    ch = pr["chain"]
    chain_planets = [x["planet"] for x in ch["levels"]]
    if horary and rp is None:                      # §9.7: RP of the judgement moment confirm horary answers
        rp = ruling_for_horary(chart)
    rp_res = confirm(rp, chain_planets, tm.get("primary")) if rp else None
    # §9.5 transit refinement: only after promise + a confirmed PRIMARY D-B-A window
    if tm.get("primary"):
        tr = transit_refine(chart, tm["primary"], chain_planets, resolved["favorable"], tz)
        transit_text = tr["summary"]
    else:
        tr = None
        transit_text = ("Transit refinement: not applicable — "
                        + ("event not promised / timing not computed." if tm["status"] != "computed" else
                           "no PRIMARY D-B-A window in the requested range."))
    tm["transit"] = transit_text

    # D-B-A shown in the input lock: the primary window, else the running D-B-A at the anchor
    anchor_d = date.fromisoformat(tm["anchor"])
    if tm.get("primary"):
        dp = tm["primary"]
        lock_dba = {"source": "primary window", "rows": dp["dba"]["rows"], "start": dp["start"], "end": dp["end"]}
    else:
        run = period_at(chart["dasha"], local_midnight_jd(anchor_d, tz), 3, tz)
        rows = []
        for lvl, per in zip("DBA", run):
            p = per["lords"][-1]
            h, _ = houses_for(chart, p, resolved["favorable"], resolved["unfavorable"])
            rows.append({"level": lvl, "planet": p, "houses": h})
        lock_dba = {"source": "running at anchor date", "rows": rows,
                    "start": run[-1]["start"] if run else None, "end": run[-1]["end"] if run else None}

    lock = {
        "subject": subject or chart.get("name") or "",
        "event": resolved["label"], "row": resolved["row_label"], "category": resolved["category"],
        "primary_cusp": resolved["cusp"], "cusp_source": resolved["cusp_source"],
        "supporting_cusps": [(ordinal(s["cusp"]) if s["cusp"] != "badhaka" else "Badhaka house")
                             + (f" ({s['note']})" if s["note"] else "") for s in resolved["supporting"]],
        "rotation": chart["rotation"]["text"] if chart.get("rotation") else "None",
        "rotation_detail": chart.get("rotation"),
        "csl": ch["csl"],
        "chain": [{"level": x["level"], "planet": x["planet"], "houses": x["houses"]} for x in ch["levels"]],
        "dba": lock_dba,
        "date_format": "YYYY-MM-DD (ISO; engine-generated dates, no ambiguity)",
        "coverage": tm["coverage"]["text"], "anchor": tm["anchor_line"],
        "range": f"{tm['range_start']} to {tm['range_end']} ({tm['range_years']:g} years)",
        "chart_type": (f"Horary (Number: {chart['horary']['number']}) — judged {chart['moment']['local'][:19]} "
                       f"({chart['moment']['timezone']}) at {chart['location']['latitude']:.4f}, "
                       f"{chart['location']['longitude']:.4f}; dasha from the Moon at judgement"
                       if horary else "Natal"),
        "settings": {k: chart["settings"].get(k) for k in ("ayanamsa", "node", "year_days", "ayanamsa_nutation")},
        "notes": resolved["notes"],
    }
    analysis = {
        "kind": "event_analysis", "protocol": PROTOCOL, "generated_for": lock["subject"],
        "event": resolved, "input_lock": lock, "chain": ch, "verdict": v,
        "supporting": pr["supporting"], "checks": pr["checks"], "delay_flags": pr["delay_flags"],
        "confidence": conf, "timing": tm, "transit": transit_text, "transit_detail": tr, "ruling_planets": rp_res,
    }
    analysis["final_advice"] = final_advice(analysis)
    analysis["footer"] = footer(chart, analysis)
    analysis["postdiction"] = None
    if event_date is not None:                     # compared only after the blind analysis is complete
        analysis["postdiction"] = postdict(chart, analysis, event_date, event_date_precision)
        lock["mode"] = (f"Postdiction (verification): event reported on {event_date.isoformat()}"
                        + (f" ({event_date_precision} precision)" if event_date_precision != "day" else "")
                        + " — analysed blind, then compared")
    analysis["disclaimer"] = DISCLAIMER
    analysis["close"] = CLOSE
    # batch 2 (B2-A2): the client's age at the anchor, for choosing follow-up questions only (never a verdict)
    analysis["age_for_followups"] = None if chart.get("rotation") else age
    analysis["plain"] = plain_words.explain_event(analysis)      # client-friendly wording (no new decisions)
    return analysis


def final_advice(a: dict) -> list:
    e, v, tm = a["event"], a["verdict"], a["timing"]
    name = e["label"]
    out = []
    if e.get("adverse"):
        out.append(f"For this event Team A are the houses that CAUSE it ({e['favorable_note'] or 'adverse outcome'}); "
                   f"a YES means the adverse outcome is indicated — use it for precaution and planning.")
    code = v["code"]
    if code == "YES":
        out.append(f"The {ordinal(e['cusp'])} cusp CSL supports {name} as defined; quality: {v['quality']}.")
    elif code == "CONDITIONAL_LEAN_YES":
        out.append(f"{name} is possible with delays or conditions (leaning YES); quality: {v['quality']}.")
    elif code == "CONDITIONAL_BALANCED":
        out.append(f"{name} is possible only with significant qualifications; the chain is balanced, so no timing "
                   f"window is fixed.")
    elif code == "CONDITIONAL_LEAN_NO":
        out.append(f"{name} leans towards denial; the rules do not support planning around a timing window.")
    elif code == "CONDITIONAL_NEGATIVE":
        out.append(f"{name} is denied with a faint possibility; do not plan on it from this chart alone.")
    else:
        out.append(f"The {ordinal(e['cusp'])} cusp CSL does not promise {name} as defined; no timing is given.")
    if tm.get("primary"):
        p = tm["primary"]
        out.append(f"Strongest D-B-A window: {_rng(p)} ({' – '.join(p['lords'])}); plan the decisive steps "
                   f"inside it.")
        if tm.get("sookshma") and tm["sookshma"]["refined"]:
            r = tm["sookshma"]["refined"]
            out.append("Within it, the Sookshma periods of " + ", ".join(x["lord"] for x in r)
                       + " carry the favorable houses.")
    elif tm.get("outside_range"):
        o = tm["outside_range"]
        out.append(f"No qualifying window inside the requested range; the nearest is {iso_date(o['start'])} to "
                   f"{iso_date(o['end'])} (outside the requested range).")
    for c in a["checks"]:
        if c["flag"]:
            out.append(f"Note — {c['name']}: {c['result']}")
    out.append("Treat this as KP-rule interpretation for planning purposes, alongside professional advice and "
               "your own judgment.")
    return out


def footer(chart: dict, a: dict) -> list:
    e, v, ch, tm = a["event"], a["verdict"], a["chain"], a["timing"]
    chk = {c["id"]: c for c in a["checks"]}
    items = []

    def add(item, status, evidence):
        items.append({"item": item, "status": status, "evidence": evidence})

    add("Cuspal Sub-Lord authority enforced", "checked",
        f"Verdict taken only from the {ordinal(e['cusp'])} CSL ({ch['csl']}) chain; D-B-A used only for timing.")
    add("Verdict Level Rule (5A) applied — deciding level stated", "checked", v["driver"])
    add("House grouping applied (exact event row named)", "checked",
        f"8A row '{e['row_label']}': Team A {e['favorable']}, Team B {e['unfavorable'] or 'none'}")
    add("Mixed-verdict arithmetic (9.1B) shown", "checked",
        f"NET SCORE {v['weighting']['net']:+d} (always shown; script verdict: {v['script_verdict']})")
    add("Significator hierarchy (9.2) followed / pre-computed lists noted", "checked", SIG_NOTE)
    if tm["status"] == "computed":
        add("D–B–A alignment checklist (9.4B) completed for every window", "checked",
            f"{len(tm['periods'])} Antara periods in range, each with a 9.4B checklist"
            + (f"; 1 outside-range candidate" if tm.get("outside_range") else ""))
    else:
        add("D–B–A alignment checklist (9.4B) completed for every window", "n/a", tm["message"])
    add("Dasha coverage validated (4C) — coverage window stated", "checked", tm["coverage"]["text"])
    add("Date format locked (3D)", "checked", "YYYY-MM-DD (ISO); dates are engine-generated, so no ambiguity")
    add("Time anchor stated", "checked", f"{tm['anchor_line']}; range {tm['range_start']} to {tm['range_end']}")
    contra = ""
    if v["timing_allowed"] and tm["status"] == "computed" and tm["periods"] and \
            all(p["dba"]["code"] == "BLOCKED" for p in tm["periods"]):
        contra = " CSL promises the event but every Antara in range is BLOCKED — flagged, verdict not changed."
    add("Contradiction check — no silent verdict changes", "checked",
        "Deterministic rules: identical locked inputs always reproduce this verdict." + contra)
    add("No Vedic yogas or non-KP logic used", "checked",
        "Only the CSL chain, 8A grouping, significator lists, D-B-A, node agency"
        + (", ruling planets" if a.get("ruling_planets") else "") + " were used; no karakas or yogas.")
    add("Retrograde status", "checked", "Provided by the engine → applied (natal: delay flag only; horary: block). "
        + chk["retrograde"]["result"])
    dba_nodes = sorted({n["node"] for p in tm.get("periods", []) for n in p["nodes"]})
    add("Node agency", "checked" if ch["nodes"] or dba_nodes else "n/a",
        (chk["node_agency"]["result"] if ch["nodes"] else "No node in the CSL chain.")
        + (f" Nodes as D-B-A lords ({', '.join(dba_nodes)}) resolved per 9.3/9.3A in each checklist." if dba_nodes else ""))
    add("Punarphoo", "checked" if chk["punarphoo"]["status"] == "applied" else "n/a", chk["punarphoo"]["result"])
    trd = a.get("transit_detail")
    if trd and trd.get("applied"):
        add("Transit", "checked", "Applied with engine-computed Sun/Moon positions (data gate → apply): "
            + (f"{len(trd['lines'])} activation line(s)" if trd["lines"] else trd["summary"]))
    else:
        add("Transit", "n/a", a["transit"])

    # ADVERSARIAL PASS: name the most likely failure point of THIS analysis and re-verify it
    if ch["nodes"]:
        n = ch["nodes"][0]
        again = node_resolution(chart, n["node"], e["favorable"], e["unfavorable"])
        ok = again["effective_houses"] == n["effective_houses"]
        point = f"node agency for {n['node']} (deciding agent {n['deciding']})"
        detail = f"re-derived houses {again['effective_houses']}"
    elif v["mixed"]:
        lv = {x["level"]: x["houses"] for x in ch["levels"]}
        again = weigh(e["favorable"], e["unfavorable"], lv["PLANET"], lv["STAR-LORD"], lv["SUB-LORD"])
        ok = again["net"] == v["weighting"]["net"]
        point = "the 9.1B weighting arithmetic"
        detail = f"recomputed NET SCORE {again['net']:+d}"
    elif tm.get("primary"):
        p = tm["primary"]
        mid = (p["window_start_jd"] + p["window_end_jd"]) / 2
        run = period_at(chart["dasha"], mid, 3, chart_tz(chart))
        ok = [x["lords"][-1] for x in run] == p["lords"]
        point = "the Dasha row of the primary window"
        detail = f"engine lookup at the window midpoint gives {'-'.join(x['lords'][-1] for x in run)}"
    else:
        c = chart["cusps"][e["cusp"] - 1]
        ok = c["sub_lord"] == ch["csl"]
        point = f"the {ordinal(e['cusp'])} cusp sub-lord reading"
        detail = f"cusp table gives {c['sub_lord']}"
    add("ADVERSARIAL PASS", "checked" if ok else "FAILED",
        f"If this verdict were wrong, the most likely error would be {point} → re-checked ({detail}) → "
        f"{'confirmed' if ok else 'MISMATCH — do not rely on this analysis'}")
    add("KB reference", "n/a", "Not consulted — the KP Reader / class-notes files are not part of this app; rules "
        "applied from the protocol reference files.")
    return items


# ------------------------------------------------------------------ general reading (9-cusp sweep)
AREAS = [
    (1, "Health & personality", [("health_good", None)]),
    (2, "Wealth & family", [("wealth", None)]),
    (4, "Education & property", [("education", None), ("property_purchase", None)]),
    (5, "Children & creativity", [("childbirth_female", "Childbirth grouping")]),
    (7, "Marriage & partnerships", [("marriage", None)]),
    (9, "Higher education & foreign travel", [("education", "Education Success (higher)"), ("foreign_travel", None)]),
    (10, "Career", [("career", None)]),
    (11, "Gains & desire fulfillment", [("wealth", "Wealth / Income (gains)")]),
    (12, "Losses & foreign settlement", [("foreign_settlement", None)]),
]


def general_reading(chart: dict, anchor: Optional[date] = None, subject: str = "",
                    rotation: Optional[dict] = None, age: Optional[float] = None) -> dict:
    if rotation and not chart.get("rotation"):
        chart = rotate_chart(chart, rotation)
    tz = chart_tz(chart)
    anchor_source = "caller-supplied" if anchor else "system date"
    if anchor is None and chart.get("kind") == "horary":
        anchor, anchor_source = date.fromisoformat(chart["moment"]["local"][:10]), "horary judgement date"
    anchor = anchor or today_in(tz)
    jd = local_midnight_jd(anchor, tz)
    cusps = []
    for cno, area, rows in AREAS:
        evals = []
        for rid, label in rows:
            row = ev.ROWS[rid]
            fav, unfav = list(row.favorable), list(row.unfavorable)
            chn = chain(chart, cno, fav, unfav)
            d = decide(fav, unfav, chn)
            evals.append({"row_id": rid, "grouping": label or row.label, "favorable": fav, "unfavorable": unfav,
                          "verdict": simple_word(d["code"]), "verdict_detail": d["label"],
                          "net": d["weighting"]["net"], "driver": d["driver"], "quality": d["quality"],
                          "levels": [{"level": x["level"], "planet": x["planet"], "houses": x["houses"],
                                      "favorable": x["favorable"], "unfavorable": x["unfavorable"]}
                                     for x in chn["levels"]]})
        first = chain(chart, cno, [], [])
        cusps.append({"cusp": cno, "area": area, "csl": first["csl"],
                      "star_lord": first["levels"][1]["planet"], "sub_lord": first["levels"][2]["planet"],
                      "nodes": [n["text"] for n in first["nodes"]], "evaluations": evals})

    run = period_at(chart["dasha"], jd, 3, tz)

    def dba_block(lords, start, end):
        acts = []
        for cno, area, rows in AREAS:
            for rid, label in rows:
                row = ev.ROWS[rid]
                hs = [houses_for(chart, p, row.favorable, row.unfavorable)[0] for p in lords]
                r = dba(row.favorable, row.unfavorable, (lords[0], hs[0]), (lords[1], hs[1]), (lords[2], hs[2]), cno)
                if r["code"] in ("STRONG", "MODERATE"):
                    acts.append({"cusp": cno, "area": area, "grouping": label or row.label, "dba": r["code"]})
        return {"lords": lords, "start": start, "end": end,
                "houses": {p: houses_for(chart, p)[0] for p in lords}, "activated": acts}

    current = nxt = None
    if len(run) == 3:
        current = dba_block([x["lords"][-1] for x in run], run[-1]["start"], run[-1]["end"])
        nrun = period_at(chart["dasha"], run[-1]["end_jd"] + 1e-6, 3, tz)
        if len(nrun) == 3:
            nxt = dba_block([x["lords"][-1] for x in nrun], nrun[-1]["start"], nrun[-1]["end"])
    summary = {w: [f"{c['cusp']} {c['area']}" + (f" ({e['grouping']})" if len(c["evaluations"]) > 1 else "")
                   for c in cusps for e in c["evaluations"] if e["verdict"] == w]
               for w in ("Favorable", "Mixed", "Unfavorable")}
    out = {"kind": "general_reading", "protocol": PROTOCOL, "generated_for": subject or chart.get("name") or "",
            "anchor": anchor.isoformat(), "anchor_line": f"Anchor Date = {anchor.isoformat()} ({anchor_source})",
            "cusps": cusps, "current_dba": current, "next_dba": nxt, "summary": summary,
            "note": "Compressed sweep: per cusp CSL → star lord → sub lord and a Favorable / Unfavorable / Mixed "
                    "verdict per the Verdict Level Rule. Drill into a specific event for the full analysis with "
                    "9.4B checklists.",
            "significators_note": SIG_NOTE, "disclaimer": DISCLAIMER,
            "rotation": chart["rotation"]["text"] if chart.get("rotation") else "None",
            "rotation_detail": chart.get("rotation")}
    out["age_for_followups"] = None if chart.get("rotation") else age
    out["plain"] = plain_words.explain_reading(out)
    return out


# ------------------------------------------------------------------ text rendering
BAR = "=" * 64


def _h(title):
    return [BAR, title, BAR]


def render_text(a: dict) -> str:
    if a.get("kind") == "general_reading":
        return render_reading_text(a)
    L, e, v, lock, tm = [], a["event"], a["verdict"], a["input_lock"], a["timing"]
    L += _h("INPUT SUMMARY (LOCKED)")
    L.append(f"EVENT TYPE: {lock['event']}  [8A row: {lock['row']}]")
    if e.get("definition"):
        L.append(f"DEFINITION: {e['definition']}   NOT THE EVENT: {e['not_event']}")
    L.append(f"PRIMARY CUSP: {ordinal(lock['primary_cusp'])} ({lock['cusp_source']})")
    L.append(f"SUPPORTING CUSPS: {', '.join(lock['supporting_cusps']) or 'none'}")
    L.append(f"CHART ROTATION: {lock['rotation']}")
    L.append(f"GROUPING: Team A (favorable) {e['favorable']}"
             + (f" [{e['favorable_note']}]" if e["favorable_note"] else "")
             + f" | Team B (unfavorable) {e['unfavorable'] or 'none'}"
             + (f" [{e['unfavorable_note']}]" if e["unfavorable_note"] else ""))
    L.append(f"Cuspal Sub-Lord (CSL) = {lock['csl']}")
    tags = {"PLANET": "", "STAR-LORD": "   <- PRIMARY DECIDER", "SUB-LORD": "   <- QUALITY MODIFIER"}
    names = {"PLANET": "CSL's Planet Lord", "STAR-LORD": "CSL's Star Lord", "SUB-LORD": "CSL's Sub Lord"}
    for x in lock["chain"]:
        L.append(f"   - {names[x['level']]} = {x['planet']} -> KP Houses: {x['houses']}{tags[x['level']]}")
    d = lock["dba"]
    L.append(f"DASHA PERIOD UNDER ANALYSIS ({d['source']}):")
    for r in d["rows"]:
        L.append(f"   {r['level']} = {r['planet']} -> KP Houses: {r['houses']}")
    if d.get("start"):
        L.append(f"   (Dates: {iso_date(d['start'])} to {iso_date(d['end'])})")
    L.append(f"DATE FORMAT LOCKED: {lock['date_format']}")
    L.append(f"DASHA TABLE COVERAGE: {lock['coverage']}")
    L.append(f"ANCHOR DATE: {lock['anchor']}; requested range {lock['range']}")
    L.append(f"CHART TYPE: {lock['chart_type']}")
    if lock.get("mode"):
        L.append(f"MODE: {lock['mode']}")
    for n in lock["notes"]:
        L.append(f"NOTE: {n}")
    L.append("These inputs are LOCKED and FINAL.")
    L.append("")

    L += _h("KP ANALYSIS")
    L.append("STEP 1 — EVENT PROMISE TEST (CSL analysis per Verdict Level Rule 5A)")
    ch = a["chain"]
    L.append(f"{ordinal(ch['cusp'])} cusp ({ch['cusp_sign']}) CSL = {ch['csl']}")
    for x in ch["levels"]:
        L.append(f"  {x['level']:<10} {x['planet']:<8} houses {x['houses']}: Team A {x['favorable']}, "
                 f"Team B {x['unfavorable']}, neutral {x['neutral']} -> {x['state']}   ({x['role']})")
    for n in ch["nodes"]:
        L.append(f"  Node agency: {n['text']} [{n['basis']}]")
        for f in n["flags"]:
            L.append(f"  FLAG: {f}")
    L.append("  9.1B weighting (always shown):")
    L += ["    " + s for s in v["weighting"]["lines"]]
    for s in v["steps"]:
        L.append(f"  - {s}")
    L.append(f"  Verdict driven by: {v['driver']}")
    L.append(f"  Quality (sub-lord): {v['quality']}")
    L.append("")
    L.append("STEP 2 — SUPPORTING CUSP CHECK (cannot override the primary verdict)")
    if not a["supporting"]:
        L.append("  No supporting cusps listed for this row.")
    for s in a["supporting"]:
        lv = {x["level"]: x for x in s["chain"]["levels"]}
        L.append(f"  {ordinal(s['cusp'])} cusp ({s['note'] or 'supporting'}): CSL {s['chain']['csl']}, star lord "
                 f"{lv['STAR-LORD']['planet']} {lv['STAR-LORD']['houses']}, sub lord {lv['SUB-LORD']['planet']} "
                 f"{lv['SUB-LORD']['houses']} -> {s['verdict']} (net {s['net']:+d}) -> {s['corroboration']}")
    L.append("")
    L.append("SPECIAL CHECKS")
    for c in a["checks"]:
        L.append(f"  [{'applied' if c['status'] == 'applied' else 'n/a'}] {c['name']}: {c['result']}")
    L.append("")
    L.append("STEP 3 — DBA ALIGNMENT (timing)")
    L.append(f"  {tm['anchor_line']}; range {tm['range_start']} to {tm['range_end']}; coverage {tm['coverage']['text']}")
    L.append(f"  Levels: {tm['levels']}")
    if tm["status"] != "computed":
        L.append(f"  {tm['message']}")
    else:
        L.append(f"  {tm.get('min_window_rule', '')}")
        for p in tm["periods"]:
            lab = f"  <== {p['label']}" if p["label"] else ""
            short = "  (not a window: < 7 days in range, G23)" if not p.get("eligible", True) else ""
            L.append(f"  {iso_date(p['window_start'])} to {iso_date(p['window_end'])}"
                     f" (full Antara {iso_date(p['start'])} to {iso_date(p['end'])})"
                     + f": {' – '.join(p['lords'])} -> {p['dba']['code']}{lab}{short}")
        if tm["ranking"]:
            L.append(f"  Ranking ({tm['ranking_rule']}):")
            for r in tm["ranking"]:
                L.append(f"    #{r['rank']} {r['dba']} {r['start']} to {r['end']}: {r['verdict']}, A-fav {r['a_fav']}, "
                         f"B-fav {r['b_fav']}, D-fav {r['d_fav']}, unfavorable activated {r['unfav_activated']}")
        p = tm.get("primary") or tm.get("outside_range")
        if p:
            L.append(f"  9.4B checklist ({p['label'].lower()}):")
            for r in p["dba"]["rows"]:
                yn = "Y" if r["status"] == "FAVORABLE" else "Partial" if r["status"] == "PARTIAL" else "N"
                L.append(f"    {r['level']} = {r['planet']} -> houses {r['houses']} -> Favorable? {yn}")
            L.append(f"    Combined favorable coverage: {p['dba']['coverage']}")
            L.append(f"    Missing favorable houses: {p['dba']['missing'] or 'none'}")
            L.append(f"    Unfavorable houses activated: {p['dba']['unfavorable_activated'] or 'none'}")
            L.append(f"    DBA ALIGNMENT VERDICT: {p['dba']['verdict']}")
            for n in p["nodes"]:
                L.append(f"    Node agency: {n['text']}")
        if tm.get("sookshma"):
            s = tm["sookshma"]
            L.append("  Sookshma refinement (9.4C) inside the primary window:")
            for r in s["rows"]:
                if not r["in_window"]:
                    continue
                L.append(f"    {r['lord']:<8} {iso_date(r['window_start'])} to {iso_date(r['window_end'])} houses "
                         f"{r['houses']} Team A {r['favorable']} -> {'KEPT' if r['kept'] else 'dropped'}")
            L.append(f"    {s['statement']}")
        L.append(f"  {tm['pratyantar']}")
    L.append("")
    L.append("STEP 4 — TRANSIT ACTIVATION")
    L.append(f"  {a['transit']}")
    trd = a.get("transit_detail")
    if trd and trd.get("lines"):
        L.append(f"  Window {trd['window']['from']} to {trd['window']['to']}; Moon searched {trd['moon_scope']}.")
        L += [f"    {x}" for x in trd["lines"]]
        if trd.get("truncated"):
            L.append("    (list capped: first 15 Sun and 30 Moon lines)")
    if a.get("ruling_planets"):
        r = a["ruling_planets"]
        L.append("")
        L.append("RULING PLANETS CONFIRMATION (confirms, never overrides)")
        L.append(f"  Moment {r['moment']['local']} at {r['place'].get('label') or ''}: "
                 + ", ".join(f"{x['key']} = {x['planet']}" + (f" (for {x['replaces']})" if x["replaces"] else "")
                             for x in r["rp"]))
        for s in r["substitutions"]:
            L.append(f"  {s}")
        if r["retrograde_note"]:
            L.append(f"  {r['retrograde_note']}")
        L.append(f"  {r['promise_line']}")
        L.append(f"  {r['timing_line']}")
    L.append("")

    L += _h("KP VERDICT")
    L.append(f"{v['label']} — {v['driver']}.")
    c = a["confidence"]
    L.append(f"Confidence: {c['level']} ({'; '.join(c['reasons'])})")
    L.append("")
    L += _h("TIMING")
    if tm["status"] == "computed" and tm.get("primary"):
        p = tm["primary"]
        L.append(f"PRIMARY WINDOW: {_rng(p)} — D-B-A = {' – '.join(p['lords'])} ({p['dba']['code']})")
        if tm.get("sookshma") and tm["sookshma"]["refined"]:
            L.append("  Refined (Sookshma): " + "; ".join(
                f"{r['lord']} {iso_date(r['window_start'])} to {iso_date(r['window_end'])}" for r in tm["sookshma"]["refined"]))
        for lab in ("SECONDARY WINDOW", "PREPARATORY PHASE"):
            for q in [q for q in tm["periods"] if q["label"] == lab]:
                L.append(f"{lab}: {_rng(q)} — D-B-A = {' – '.join(q['lords'])} ({q['dba']['code']})")
    else:
        L.append(tm["message"])
    L.append("")
    if a.get("postdiction"):
        L += render_postdiction(a["postdiction"])
        L.append("")
    pl = a.get("plain")
    if pl:
        L += _h("IN PLAIN WORDS")
        L.append(f"{pl['phrase']}  [{pl['technical']}]")
        L.append("")
        L.append("What this means for you: " + pl["paragraph_b"])
        L.append("")
        L.append("Astrological basis: " + pl["paragraph_a"])
        L.append("")
    L += _h("FINAL ADVICE")
    L += a["final_advice"]
    L.append("")
    L += _h("KP CHECK FOOTER (SELF-VERIFICATION)")
    for f in a["footer"]:
        box = "[x]" if f["status"] == "checked" else "[n/a]" if f["status"] == "n/a" else "[!]"
        L.append(f"{box} {f['item']}: {f['evidence']}")
    L.append(BAR)
    L.append(a["disclaimer"])
    L.append(a["close"])
    return "\n".join(L)


def render_reading_text(r: dict) -> str:
    L = _h("GENERAL LIFE READING (compressed 9-cusp sweep)")
    L.append(f"{r['generated_for']} — {r['anchor_line']}")
    if r.get("rotation") and r["rotation"] != "None":
        L.append(f"CHART ROTATION: {r['rotation']}")
    L.append(r["note"])
    L.append("")
    for c in r["cusps"]:
        L.append(f"{ordinal(c['cusp'])} cusp — {c['area']}: CSL {c['csl']} -> star lord {c['star_lord']} -> sub lord "
                 f"{c['sub_lord']}")
        for e in c["evaluations"]:
            lv = {x["level"]: x for x in e["levels"]}
            L.append(f"   [{e['grouping']}] CSL {lv['PLANET']['houses']} | star {lv['STAR-LORD']['houses']} | sub "
                     f"{lv['SUB-LORD']['houses']} -> {e['verdict']} ({e['verdict_detail']}, net {e['net']:+d})")
        for n in c["nodes"]:
            L.append(f"   Node agency: {n}")
    L.append("")
    for key, title in (("current_dba", "CURRENT D-B-A"), ("next_dba", "NEXT D-B-A")):
        d = r[key]
        if not d:
            continue
        L.append(f"{title}: {' – '.join(d['lords'])} ({iso_date(d['start'])} to {iso_date(d['end'])})")
        for p, h in d["houses"].items():
            L.append(f"   {p}: houses {h}")
        L.append("   Areas most likely activated (9.4B STRONG/MODERATE): "
                 + (", ".join(f"{x['area']} [{x['grouping']}, {x['dba']}]" for x in d["activated"]) or "none"))
    L.append("")
    L += _h("CONSOLIDATED SUMMARY")
    for w, xs in r["summary"].items():
        L.append(f"{w}: {', '.join(xs) or 'none'}")
    pl = r.get("plain")
    if pl:
        L.append("")
        L += _h("IN PLAIN WORDS")
        for x in pl["areas"]:
            L.append(f"{ordinal(x['cusp'])} — {x['area']}: {x['sentence']}")
        L.append("")
        L.append("What this means for you: " + pl["paragraph_b"])
        L.append("")
        L.append("Astrological basis: " + pl["paragraph_a"])
    L.append(r["significators_note"])
    L.append(BAR)
    L.append(r["disclaimer"])
    return "\n".join(L)
