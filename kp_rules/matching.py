"""Marriage matching of two saved charts (batch 3) - KP only, deterministic, no LLM.

The owner's skill has no matching procedure. Every rule below is standard KP practice, chosen conservatively
and logged in RULES.md ("Batch 3", B3-M1 .. B3-M10). Nothing here is Ashtakoota / guna milan, Manglik dosha
or any other non-KP method. Each part is computed and shown separately:

  a. each chart's own promise: the existing Marriage event and the Divorce / Separation event (analyze_event);
  b. Punarphoo (rule 9.1C) for each chart - taken from the Marriage analysis's own check;
  c. mutual links: the 7th-cusp sub lord of each chart judged as a significator in the OTHER chart, and each
     person's running dasha and bhukti lords judged in the other chart, against the Marriage grouping
     (2, 7, 11 supporting; 1, 6, 10, 12 opposing; node agency applied in the chart where it is judged);
  d. timing overlap: both charts' qualifying Marriage windows (existing timing engine; only for a chart whose
     promise allows timing) and where they overlap;
  e. children: each chart's own Childbirth verdict when the gender is recorded (pointer only).

The summary band comes from parts a-c by the fixed rule in ``band()``. The band never advises for or against
a marriage.
"""
from __future__ import annotations

from datetime import date, datetime, time
from typing import Optional

from kp.dasha import period_at
from kp.timeutil import jd_from_datetime

from . import batch3_text as T
from . import batch3_text as _T
from . import events as ev
from .common import chart_tz, direction, houses_for, planets
from .plain import FILL_EN, fit, nat_range
from .reading import DISCLAIMER, analyze_event
from .verdict import classify

FAV = tuple(ev.ROWS["marriage"].favorable)          # 2, 7, 11
UNFAV = tuple(ev.ROWS["marriage"].unfavorable)      # 1, 6, 10, 12
PROMISE_OK = ("YES", "CONDITIONAL_LEAN_YES")
PROMISE_WEAK = ("CONDITIONAL_BALANCED",)
PROMISE_NO = ("CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE", "NO")
SEP_INDICATED = ("YES", "CONDITIONAL_LEAN_YES")      # Divorce / Separation event: Team A = houses that CAUSE it
SEP_UNCERTAIN = ("CONDITIONAL_BALANCED",)
STATE_OF_DIRECTION = {"favorable": "supports", "unfavorable": "against", "mixed": "mixed", "neutral": "none"}
WINDOW_LABELS = ("PRIMARY WINDOW", "SECONDARY WINDOW")


class MatchingError(ValueError):
    pass


def first_name(name: str) -> str:
    return (str(name or "").strip().split() or ["—"])[0]


# ------------------------------------------------------------------ part c: links
def link(chart_to: dict, planet: str) -> dict:
    """How `planet` (a lord taken from one chart) signifies the Marriage grouping in `chart_to` (B3-M3)."""
    hs, node = houses_for(chart_to, planet, FAV, UNFAV)
    f, u, _ = classify(hs, FAV, UNFAV)
    state = STATE_OF_DIRECTION[direction(hs, FAV, UNFAV)]
    return {"planet": planet, "houses": list(hs), "favorable": f, "unfavorable": u, "state": state,
            "state_words": T.LINK_STATE[state], "node": node["text"] if node else None}


def combine(states: list) -> str:
    """Person-level state of the running dasha + bhukti links (B3-M4): supports minus against."""
    s = sum(1 for x in states if x == "supports") - sum(1 for x in states if x == "against")
    if s > 0:
        return "supports"
    if s < 0:
        return "against"
    return "none" if all(x == "none" for x in states) else "mixed"


def running(chart: dict, on: date) -> list:
    """The dasha (D), bhukti (B) and antara (A) lords running at local noon of `on`."""
    tz = chart_tz(chart)
    jd = jd_from_datetime(datetime.combine(on, time(12, 0)).replace(tzinfo=tz))
    run = period_at(chart["dasha"], jd, 3, tz)
    return [{"level": lvl, "lord": p["lords"][-1], "start": p["start"], "end": p["end"]} for lvl, p in zip("DBA", run)]


# ------------------------------------------------------------------ the summary band (B3-M6)
def promise_class(code: str) -> str:
    return "ok" if code in PROMISE_OK else "weak" if code in PROMISE_WEAK else "no"


def band(inp: dict) -> dict:
    """inp = {"promise": [codeA, codeB], "separation": [codeA, codeB], "punarphoo": [boolA, boolB],
    "csl_links": [stateA->B, stateB->A], "dasha_links": [stateA->B, stateB->A]}. Pure function."""
    pc = [promise_class(c) for c in inp["promise"]]
    sep = inp["separation"]
    csl = inp["csl_links"]
    dl = inp["dasha_links"]
    reasons = []
    if "no" in pc:
        reasons.append("a chart does not promise marriage (leaning NO, negative or NO)")
        key = "not"
    elif all(s in ("against", "none") for s in csl):
        reasons.append("neither 7th-cusp sub lord supports the marriage grouping in the other chart")
        key = "not"
    elif (pc == ["ok", "ok"] and not any(s in SEP_INDICATED + SEP_UNCERTAIN for s in sep)
          and csl == ["supports", "supports"] and "against" not in dl and not any(inp["punarphoo"])):
        reasons.append("both promise marriage, both 7th-cusp sub lords support the other chart, no separation, "
                       "no Punarphoo, no running period against")
        key = "well"
    elif (pc == ["ok", "ok"] and not any(s in SEP_INDICATED for s in sep)
          and "supports" in csl and "against" not in csl):
        reasons.append("both promise marriage, at least one 7th-cusp sub lord supports the other chart and none "
                       "works against it, no separation indicated")
        key = "conditions"
    else:
        if "weak" in pc:
            reasons.append("a marriage promise is only balanced")
        if any(s in SEP_INDICATED for s in sep):
            reasons.append("separation is indicated in a chart")
        if "against" in csl:
            reasons.append("a 7th-cusp sub lord leans against the other chart")
        if "supports" not in csl:
            reasons.append("no 7th-cusp sub lord clearly supports the other chart")
        key = "mixed"
    return {"key": key, "phrase": T.BAND[key], "note": T.BAND_NOTE[key], "reasons": reasons}


# ------------------------------------------------------------------ part d: timing overlap
def windows(a: dict) -> list:
    tm = a["timing"]
    if tm.get("status") != "computed":
        return []
    return [{"start": p["window_start"][:10], "end": p["window_end"][:10], "label": p["label"],
             "strength": p["dba"]["code"], "lords": p["lords"]}
            for p in tm["periods"] if p.get("label") in WINDOW_LABELS]


def overlaps(wa: list, wb: list) -> list:
    """Date intersections of two window lists (both ends inclusive, at least one day), merged and sorted."""
    out = []
    for x in wa:
        for y in wb:
            s, e = max(x["start"], y["start"]), min(x["end"], y["end"])
            if s < e:
                out.append([s, e])
    out.sort()
    merged = []
    for s, e in out:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [{"start": s, "end": e, "in_words": nat_range(s, e)} for s, e in merged]


# ------------------------------------------------------------------ the whole matching
def _person(chart: dict, name: str, gender: Optional[str], anchor: date, range_years: float) -> dict:
    m = analyze_event(chart, "marriage", anchor=anchor, range_years=range_years, subject=name)
    d = analyze_event(chart, "divorce", anchor=anchor, range_years=range_years, subject=name)
    pun = next(c for c in m["checks"] if c["id"] == "punarphoo")
    star = next(x for x in m["chain"]["levels"] if x["level"] == "STAR-LORD")["planet"]
    g = ev._norm_gender(gender)
    child = None
    if g:
        c = analyze_event(chart, "childbirth", gender=g, anchor=anchor, range_years=range_years, subject=name)
        child = {"code": c["verdict"]["code"], "phrase": c["plain"]["phrase"], "technical": c["plain"]["technical"],
                 "cusp": c["event"]["cusp"], "primary": c["plain"].get("primary")}
    return {"name": name, "first": first_name(name), "gender": g,
            "marriage": {"code": m["verdict"]["code"], "label": m["verdict"]["label"], "phrase": m["plain"]["phrase"],
                         "technical": m["plain"]["technical"], "csl": m["chain"]["csl"], "star": star,
                         "timing_allowed": m["verdict"]["timing_allowed"], "primary": m["plain"].get("primary")},
            "separation": {"code": d["verdict"]["code"], "label": d["verdict"]["label"], "phrase": d["plain"]["phrase"],
                           "technical": d["plain"]["technical"], "harmony": T.HARMONY[d["verdict"]["code"]]},
            "punarphoo": {"flag": bool(pun["flag"]), "links": pun["details"].get("links", []), "text": pun["result"]},
            "children": child, "_analyses": {"marriage": m, "divorce": d}}


def match(chart_a: dict, chart_b: dict, *, name_a: str, name_b: str, gender_a: Optional[str] = None,
          gender_b: Optional[str] = None, anchor: Optional[date] = None, range_years: float = 5.0) -> dict:
    if chart_a is chart_b:                          # the server refuses the same client id before this
        raise MatchingError(T.SELF_REFUSED)
    anchor = anchor or date.today()
    A = _person(chart_a, name_a, gender_a, anchor, range_years)
    B = _person(chart_b, name_b, gender_b, anchor, range_years)
    people = [A, B]
    charts = [chart_a, chart_b]

    # c. mutual links
    csl_links, dasha_links = [], []
    for i, j in ((0, 1), (1, 0)):
        p = people[i]["marriage"]["csl"]
        L = link(charts[j], p)
        csl_links.append({"from": people[i]["first"], "to": people[j]["first"], **L})
        run = running(charts[i], anchor)
        lords = [link(charts[j], r["lord"]) | {"level": r["level"]} for r in run[:2]]
        ant = link(charts[j], run[2]["lord"]) | {"level": "A"} if len(run) > 2 else None
        dasha_links.append({"from": people[i]["first"], "to": people[j]["first"], "lords": lords, "antara": ant,
                            "state": combine([x["state"] for x in lords]),
                            "state_words": T.LINK_STATE[combine([x["state"] for x in lords])],
                            "running": run})

    # d. timing
    rows = []
    for p in people:
        a = p["_analyses"]["marriage"]
        rows.append({"name": p["first"], "allowed": p["marriage"]["timing_allowed"], "phrase": p["marriage"]["phrase"],
                     "code": p["marriage"]["code"], "windows": windows(a) if p["marriage"]["timing_allowed"] else []})
    tm0 = A["_analyses"]["marriage"]["timing"]
    ov = overlaps(rows[0]["windows"], rows[1]["windows"]) if all(r["allowed"] for r in rows) else []
    timing = {"range_start": tm0["range_start"], "range_end": tm0["range_end"], "range_years": range_years,
              "rows": rows, "overlaps": ov}

    b = band({"promise": [p["marriage"]["code"] for p in people],
              "separation": [p["separation"]["code"] for p in people],
              "punarphoo": [p["punarphoo"]["flag"] for p in people],
              "csl_links": [x["state"] for x in csl_links], "dasha_links": [x["state"] for x in dasha_links]})
    out = {"kind": "matching", "anchor": anchor.isoformat(), "people": people,
           "links": {"csl": csl_links, "dasha": dasha_links}, "timing": timing, "band": b,
           "not_used": T.NOT_USED, "advice_note": T.ADVICE_NOTE, "children_note": T.CHILDREN_NOTE,
           "disclaimer": DISCLAIMER}
    out["plain"] = explain(out)
    # the full rule-engine analyses behind parts a, b and d (technical working); kept out of `people`
    out["analyses"] = [{"name": p["first"], **p.pop("_analyses")} for p in people]
    return out


# ------------------------------------------------------------------ plain language (arc as in plain.py)
class _Tab:
    def __init__(self, d):
        self.__dict__.update(d)


def _hs(hs, T=T, lang="en") -> str:
    hs = list(hs)
    if not hs:
        return T.BASIS["houses_none"]
    if lang != "en":
        from .i18n.render import nums
        return nums(hs, lang)
    return ("house " if len(hs) == 1 else "houses ") + (", ".join(map(str, hs[:-1])) + " and " + str(hs[-1])
                                                       if len(hs) > 1 else str(hs[0]))


def explain(m: dict, lang: str = "en") -> dict:
    """'What this means for the two of you' (no astrology words) and 'Astrological basis'. lang 'hi' / 'kn' uses
    the MATCH table of kp_rules/i18n/hi.py, kn.py (batch 3b); English is unchanged."""
    if lang == "en":
        T_, nr, P_, VP, fill, fitr, AND = _T, nat_range, (lambda p: p), None, FILL_EN, {}, " and "
    else:
        from . import i18n as L
        T_ = _Tab(L.table(lang).MATCH)
        nr = lambda a, b: L.nr(a, b, lang)
        P_ = lambda p: L.planet(lang, p)
        VP = L.table(lang).VERDICTS
        fill = list(L.S(lang, "fill"))
        lo, hi = L.table(lang).B_RANGE
        fitr = {"lo": lo, "hi": hi}
        AND = L.table(lang).AND
    T = T_
    ph = (lambda x: x["phrase"]) if VP is None else (lambda x: VP[x["code"]])
    A, B = m["people"]
    key = m["band"]["key"]
    names = [A["first"], B["first"]]
    parts = [(T.OPEN[key], 0)]
    if key == "not":
        parts.append((T.NOT_KIND, 0))
    # when
    tm = m["timing"]
    rows = tm["rows"]
    if key != "not":
        if tm["overlaps"]:
            o0 = tm["overlaps"][0]
            parts.append((T.WHEN_OVERLAP.format(when=o0["in_words"] if VP is None else nr(o0["start"], o0["end"])), 0))
            if len(tm["overlaps"]) > 1:
                o1 = tm["overlaps"][1]
                parts.append((T.WHEN_OVERLAP_MORE.format(when=o1["in_words"] if VP is None else nr(o1["start"], o1["end"])), 3))
        elif rows[0]["windows"] and rows[1]["windows"]:
            parts.append((T.WHEN_SEPARATE.format(a=names[0], b=names[1],
                                                 wa=nr(rows[0]["windows"][0]["start"], rows[0]["windows"][0]["end"]),
                                                 wb=nr(rows[1]["windows"][0]["start"], rows[1]["windows"][0]["end"])), 0))
        elif rows[0]["windows"] or rows[1]["windows"]:
            r = rows[0] if rows[0]["windows"] else rows[1]
            parts.append((T.WHEN_ONE.format(name=r["name"], when=nr(r["windows"][0]["start"], r["windows"][0]["end"])), 0))
        else:
            parts.append((T.WHEN_NONE, 0))
    # what to watch
    W = T.WATCH
    pc = [promise_class(p["marriage"]["code"]) for p in (A, B)]
    if key == "not":
        nos = [p["first"] for p, c in zip((A, B), pc) if c == "no"]
        if len(nos) == 2:
            parts.append((W["promise_no_both"], 0))
        elif nos:
            parts.append((W["promise_no_one"].format(name=nos[0]), 0))
        if all(x["state"] in ("against", "none") for x in m["links"]["csl"]):
            parts.append((W["no_links"], 0))
    else:
        for p, c in zip((A, B), pc):
            if c == "weak":
                parts.append((W["promise_weak"].format(name=p["first"]), 1))
        sep = [p["first"] for p in (A, B) if p["separation"]["code"] in SEP_INDICATED]
        unc = [p["first"] for p in (A, B) if p["separation"]["code"] in SEP_UNCERTAIN]
        if len(sep) == 2:
            parts.append((W["separation_both"], 0))
        elif sep:
            parts.append((W["separation_one"].format(name=sep[0]), 0))
        if unc:
            who = T.WHO_BOTH if len(unc) == 2 else T.WHO_ONE.format(name=unc[0])
            parts.append((W["harmony_uncertain"].format(who=who), 2))
        pun = [p["first"] for p in (A, B) if p["punarphoo"]["flag"]]
        if len(pun) == 2:
            parts.append((W["punarphoo_both"], 1))
        elif pun:
            parts.append((W["punarphoo_one"].format(name=pun[0]), 1))
        if any(x["state"] == "against" for x in m["links"]["csl"]):
            parts.append((W["link_against"], 1))
    # what helps
    if key == "not":
        parts.append((T.HELP["not"], 0))
    else:
        if any(x["state"] == "supports" for x in m["links"]["csl"]):
            parts.append((T.HELP["links"], 2))
        if any(x["state"] == "supports" for x in m["links"]["dasha"]):
            parts.append((T.HELP["periods"], 4))
        parts.append((T.HELP["tip"], 0))
    parts.append((T.CLOSE[key], 0))
    b_text = fit(parts, fillers=fill, **fitr)

    # paragraph A
    BA = [T.BASIS["grouping"]]
    for p in (A, B):
        pun = (T.BASIS["punarphoo_yes"].format(links="; ".join(p["punarphoo"]["links"]))
               if p["punarphoo"]["flag"] else T.BASIS["punarphoo_no"])
        BA.append(T.BASIS["person"].format(name=p["first"], csl=P_(p["marriage"]["csl"]), star=P_(p["marriage"]["star"]),
                                           phrase=ph(p["marriage"]).lower(), tech=p["marriage"]["technical"],
                                           sep_phrase=ph(p["separation"]).lower(),
                                           sep_tech=p["separation"]["technical"], punarphoo=pun))
    for x in m["links"]["csl"]:
        BA.append(T.BASIS["csl_link"].format(a=x["from"], p=P_(x["planet"]), houses=_hs(x["houses"], T, lang), b=x["to"],
                                             state=T.LINK_VERB[x["state"]]))
    for x in m["links"]["dasha"]:
        hs = sorted({h for l in x["lords"] for h in l["houses"]})
        BA.append(T.BASIS["dasha_link"].format(a=x["from"], lords=" – ".join(P_(l["planet"]) for l in x["lords"]),
                                               houses=_hs(hs, T, lang), b=x["to"], state=T.LINK_VERB[x["state"]]))
    if not all(r["allowed"] for r in rows):
        bad = [r for r in rows if not r["allowed"]]
        who = AND.join(f"{r['name']}'s promise ({r['phrase'].lower()})" if VP is None else
                       T.BASIS["who_item"].format(name=r["name"], phrase=VP[r["code"]]) for r in bad)
        BA.append(T.BASIS["no_timing_both" if len(bad) == 2 else "no_timing"].format(who=who))
    elif tm["overlaps"]:
        BA.append(T.BASIS["overlap"].format(when="; ".join(o["in_words"] if VP is None else nr(o["start"], o["end"])
                                                           for o in tm["overlaps"][:3])))
    else:
        BA.append(T.BASIS["no_overlap"])
    out = {"phrase": T.BAND[key], "paragraph_b": b_text, "paragraph_a": " ".join(BA),
           "closing_question": T.CLOSE[key],
           "primary": ({"in_words": tm["overlaps"][0]["in_words"] if VP is None else
                        nr(tm["overlaps"][0]["start"], tm["overlaps"][0]["end"])} if tm["overlaps"] and key != "not"
                       else None)}
    if lang == "en":
        out["phrase"] = m["band"]["phrase"]
        out["i18n"] = {}
        for lg in ("hi", "kn"):
            try:
                out["i18n"][lg] = {**explain(m, lg), "band_note": _Tab(__import__("kp_rules.i18n", fromlist=["table"]).table(lg).MATCH).BAND_NOTE[key]}
            except Exception as e:                       # pragma: no cover - English never affected
                out["i18n"]["error"] = f"{type(e).__name__}: {e}"
    return out
