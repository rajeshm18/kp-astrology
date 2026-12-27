"""Question journal (batch 1): what is stored for an answered question, and the outcome bookkeeping.

Nothing here judges a chart. An entry records the rule engine's answer exactly as it was shown; the
outcome check is a pure date comparison against the windows the engine gave at the time.
"""
from __future__ import annotations

import secrets
import threading
import time
from collections import OrderedDict
from datetime import date
from typing import Optional

SOURCES = ("ask", "predictions", "horary", "ask-next", "muhurat", "matching")
NOT_PREDICTIONS = ("muhurat", "matching")     # kinds kept out of the track record (not dated predictions)
OUTCOMES = ("", "happened", "not_happened", "too_early")
SETTINGS_KEYS = ("ayanamsa", "custom_value", "node", "ayanamsa_nutation", "year_days")
VERDICT_GROUP = {"YES": "yes", "CONDITIONAL_LEAN_YES": "yes", "CONDITIONAL_BALANCED": "uncertain",
                 "CONDITIONAL_LEAN_NO": "no", "CONDITIONAL_NEGATIVE": "no", "NO": "no"}
MIN_OUTCOMES_FOR_RATE = 5


def fingerprint(settings: dict, client: Optional[dict] = None) -> dict:
    """The calculation settings an answer was made with (so a later re-run can be compared). Batch 3: with the
    client, the birth date / time / UTC offset used are recorded too (a later birth-time correction keeps old
    entries recognisable)."""
    out = {k: settings.get(k) for k in SETTINGS_KEYS}
    if client:
        out.update(birth_date=client.get("birth_date"), birth_time=client.get("birth_time"),
                   utc_offset=client.get("utc_offset"))
    return out


def _d(iso: Optional[str]) -> Optional[str]:
    return iso[:10] if iso else None


# labels of the stored timing line in the client-answer language (batch 3b)
TIMING_LABELS = {"en": ("Date checked: ", "Most promising time: ", "Timing: "),
                 "hi": ("जाँची गई तारीख़: ", "सबसे अनुकूल समय: ", "समय: "),
                 "kn": ("ಪರಿಶೀಲಿಸಿದ ದಿನಾಂಕ: ", "ಅತ್ಯಂತ ಅನುಕೂಲ ಸಮಯ: ", "ಸಮಯ: ")}


def _loc(pl: dict, lang: str) -> dict:
    from kp_rules.i18n import localize
    return localize(pl, lang)


def event_entry(a: dict, *, source: str, question: str, request: dict, settings: dict,
                paragraphs: Optional[dict] = None, answer_source: str = "engine", lang: str = "en") -> dict:
    """Journal entry for an event analysis (rules.analyze_event output, already JSON-clean). lang: language of the
    client text stored ('en' | 'hi' | 'kn'; batch 3b)."""
    pl = _loc(a.get("plain") or {}, lang)
    LB = TIMING_LABELS.get(lang, TIMING_LABELS["en"])
    pd = a.get("postdiction")
    tm = a.get("timing") or {}
    prim = tm.get("primary") if tm.get("status") == "computed" else None
    secondary = [[_d(p["window_start"]), _d(p["window_end"])] for p in tm.get("periods") or []
                 if p.get("label") == "SECONDARY WINDOW"]
    if pd and pl.get("postdiction"):
        phrase = pl["postdiction"]["phrase"]
        tech = f"Postdiction: {pd['result']} · promise {pl.get('technical') or a['verdict']['label']}"
        timing = f"{LB[0]}{pl['postdiction']['date_words']}"
    else:
        phrase = pl.get("phrase") or a["verdict"]["label"]
        tech = f"{pl.get('technical') or a['verdict']['label']} · confidence {a['confidence']['level']}"
        if pl.get("primary"):
            timing = f"{LB[1]}{pl['primary']['in_words']} — {pl['primary']['strength']}"
        elif pl.get("timing_sentences"):
            timing = f"{LB[2]}{pl['timing_sentences'][0]}"
        else:
            timing = ""
    p = paragraphs if paragraphs and paragraphs.get("meaning") else None
    e = a.get("event") or {}
    lock = a.get("input_lock") or {}
    rd = lock.get("rotation_detail")
    options = {k: request.get(k) for k in ("cusp_override", "cusp_option", "gender", "custom", "event_date")
               if request.get(k) not in (None, "", [])}
    if request.get("rotation"):
        options["rotation"] = request["rotation"]
    if rd:
        options["rotation_label"] = rd.get("label")
    if request.get("horary"):
        options["horary"] = request["horary"]
    return {
        "source": source if source in SOURCES else "predictions", "kind": "event",
        "question": question or e.get("label") or "", "event_id": e.get("event_id"),
        "event_label": e.get("label") or "", "category": e.get("category") or "", "options": options,
        "anchor_date": tm.get("anchor"), "range_years": tm.get("range_years"),
        "range_start": tm.get("range_start"), "range_end": tm.get("range_end"),
        "verdict_phrase": phrase, "verdict_technical": tech,
        "verdict_code": ("POSTDICTION_" + pd["result"].replace(" ", "_")) if pd else a["verdict"]["code"],
        "primary_start": _d(prim["window_start"]) if prim else None,
        "primary_end": _d(prim["window_end"]) if prim else None,
        "secondary": secondary,
        "meaning": (p or {}).get("meaning") or pl.get("paragraph_b") or "",
        "basis": (p or {}).get("basis") if p else (pl.get("paragraph_a") or ""),
        "timing_text": timing, "answer_source": answer_source if p else "engine",
        "settings": settings, "request": request, "analysis": a, **({"lang": lang} if lang != "en" else {}),
    }


def reading_entry(r: dict, *, source: str, question: str, request: dict, settings: dict,
                  paragraphs: Optional[dict] = None, answer_source: str = "engine", lang: str = "en") -> dict:
    """Journal entry for a general life reading (no verdict, no window)."""
    pl = _loc(r.get("plain") or {}, lang)
    p = paragraphs if paragraphs and paragraphs.get("meaning") else None
    options = {}
    if request.get("rotation"):
        options["rotation"] = request["rotation"]
    if r.get("rotation_detail"):
        options["rotation_label"] = r["rotation_detail"].get("label")
    if request.get("horary"):
        options["horary"] = request["horary"]
    return {
        "source": source if source in SOURCES else "predictions", "kind": "reading",
        "question": question or "General life reading", "event_id": "general_reading",
        "event_label": "General life reading", "category": "Overview", "options": options,
        "anchor_date": r.get("anchor"), "range_years": None, "range_start": None, "range_end": None,
        "verdict_phrase": pl.get("phrase") or "General life reading",
        "verdict_technical": pl.get("technical") or "nine-cusp sweep", "verdict_code": "READING",
        "primary_start": None, "primary_end": None, "secondary": [],
        "meaning": (p or {}).get("meaning") or pl.get("paragraph_b") or "",
        "basis": (p or {}).get("basis") if p else (pl.get("paragraph_a") or ""),
        "timing_text": "", "answer_source": answer_source if p else "engine",
        "settings": settings, "request": request, "analysis": r,
    }


def muhurat_entry(search: dict, w: dict, *, settings: dict) -> dict:
    """Journal entry for one chosen Muhurat window (batch 2). Stored as shown; never re-run automatically."""
    t = search["type"]
    rng = search["range"]
    question = f"Muhurat: {t['label']} ({rng['from']} to {rng['to']}, {search['place']['label']})"
    tech = f"Muhurat window, score {int(w['score'])} of {int(search.get('max_score') or 12)} · lagna sub lord {w['csl']}"
    return {
        "source": "muhurat", "kind": "muhurat", "question": question, "event_id": t["id"],
        "event_label": f"Muhurat — {t['label']}", "category": "Muhurat",
        "options": {"place": search["place"], "filters": search.get("filters") or {},
                    "natal": (search.get("natal") or {}).get("phrase")},
        "anchor_date": rng["from"], "range_years": None, "range_start": rng["from"], "range_end": rng["to"],
        "verdict_phrase": f"{w['label']} window", "verdict_technical": tech, "verdict_code": "MUHURAT",
        "primary_start": str(w["date"])[:10], "primary_end": str(w["date"])[:10], "secondary": [],
        "meaning": str(w.get("reason") or ""), "basis": "\n".join(str(x) for x in w.get("technical") or []),
        "timing_text": f"{w['in_words']} ({search['place']['tz']})", "answer_source": "engine",
        "settings": settings, "request": {"muhurat": {k: search.get(k) for k in ("type", "range", "place", "filters")}},
        "analysis": {"kind": "muhurat", "window": w, "search": {k: v for k, v in search.items() if k != "windows"}},
    }


def matching_entry(m: dict, *, partner: str, partner_id: int, request: dict, settings: dict) -> dict:
    """Journal entry for a marriage matching (batch 3). Stored as shown; no outcome check, not in the track record."""
    tm = m["timing"]
    ov = tm.get("overlaps") or []
    return {
        "source": "matching", "kind": "matching", "question": f"Marriage matching with {partner}",
        "event_id": "matching", "event_label": "Marriage matching", "category": "Matching",
        "options": {"partner": partner, "partner_id": partner_id},
        "anchor_date": m["anchor"], "range_years": tm.get("range_years"),
        "range_start": tm.get("range_start"), "range_end": tm.get("range_end"),
        "verdict_phrase": m["band"]["phrase"],
        "verdict_technical": "Matching band: " + "; ".join(m["band"]["reasons"]), "verdict_code": "MATCHING",
        "primary_start": None, "primary_end": None, "secondary": [],
        "meaning": m["plain"]["paragraph_b"], "basis": m["plain"]["paragraph_a"],
        "timing_text": ("Both charts supportive: " + "; ".join(o["in_words"] for o in ov)) if ov else "",
        "answer_source": "engine", "settings": settings, "request": {"matching": request},
        # the full per-chart rule analyses are left out (re-run Matching to see them); parts a-e are all kept
        "analysis": {k: v for k, v in m.items() if k != "analyses"},
    }


def window_check(entry: dict) -> Optional[str]:
    """Where a recorded 'happened' date fell: 'primary', 'secondary', 'outside' or 'no_window'.
    None when no 'happened' outcome (with a date) is recorded. Pure date comparison, both ends inclusive."""
    if entry.get("outcome") != "happened" or not entry.get("outcome_date"):
        return None
    d = date.fromisoformat(entry["outcome_date"][:10])
    inside = lambda s, e: s and e and date.fromisoformat(s) <= d <= date.fromisoformat(e)
    if not entry.get("primary_start") and not entry.get("secondary"):
        return "no_window"
    if inside(entry.get("primary_start"), entry.get("primary_end")):
        return "primary"
    if any(inside(s, e) for s, e in entry.get("secondary") or []):
        return "secondary"
    return "outside"


def track_record(entries: list[dict]) -> dict:
    """Plain counts for one client. A rate is given only from MIN_OUTCOMES_FOR_RATE recorded outcomes."""
    out = {"answered": len(entries), "outcomes_recorded": 0, "too_early": 0, "happened": 0,
           "happened_in_primary": 0, "happened_in_secondary": 0, "happened_outside": 0,
           "happened_no_window": 0, "did_not_happen": 0, "window_rate": None,
           "min_outcomes_for_rate": MIN_OUTCOMES_FOR_RATE}
    entries = [e for e in entries if e.get("kind") not in NOT_PREDICTIONS]   # a muhurat / matching is not a prediction
    out["answered"] = len(entries)
    for e in entries:
        o = e.get("outcome") or ""
        if o == "too_early":
            out["too_early"] += 1
        elif o == "not_happened":
            out["outcomes_recorded"] += 1
            out["did_not_happen"] += 1
        elif o == "happened":
            out["outcomes_recorded"] += 1
            out["happened"] += 1
            w = window_check(e)
            key = {"primary": "happened_in_primary", "secondary": "happened_in_secondary",
                   "outside": "happened_outside"}.get(w, "happened_no_window")
            out[key] += 1
    if out["outcomes_recorded"] >= MIN_OUTCOMES_FOR_RATE:
        hits = out["happened_in_primary"] + out["happened_in_secondary"]
        out["window_rate"] = round(100 * hits / out["outcomes_recorded"])
    return out


def ask_request(intent: dict, horary: Optional[dict] = None) -> tuple[str, dict]:
    """The engine request behind an Ask item (so 'Ask again now' re-runs it without the local AI).
    Returns (kind, request) where kind is 'event' or 'reading'."""
    req: dict = {}
    rel = intent.get("relation")
    if rel and rel not in ("self",):
        req["rotation"] = ({"relation": "custom", "house": intent.get("rotation_house")} if rel == "custom"
                           else {"relation": rel})
    t = intent.get("time") or {}
    if t.get("anchor_date"):
        req["anchor_date"] = t["anchor_date"]
    if horary:
        req["horary"] = horary
    if intent.get("topic") == "general_reading":
        return "reading", req
    req["event_id"] = intent.get("topic")
    if t.get("range_years"):
        req["range_years"] = t["range_years"]
    for k in ("cusp_override", "cusp_option", "gender", "event_date"):
        if intent.get(k):
            req[k] = intent[k]
    return "event", req


class DraftCache:
    """Unsaved entries (journal autosave off) kept in memory until 'Save to journal' is pressed."""

    def __init__(self, limit: int = 200, ttl: float = 6 * 3600):
        self._d: OrderedDict = OrderedDict()
        self._lock = threading.Lock()
        self.limit, self.ttl = limit, ttl

    def put(self, cid: int, entry: dict) -> str:
        tok = secrets.token_urlsafe(12)
        with self._lock:
            self._d[tok] = (time.monotonic(), cid, entry)
            while len(self._d) > self.limit:
                self._d.popitem(last=False)
        return tok

    def pop(self, cid: int, tok: str) -> Optional[dict]:
        with self._lock:
            v = self._d.get(tok)
            if not v or v[1] != cid or time.monotonic() - v[0] > self.ttl:
                return None
            del self._d[tok]
            return v[2]
