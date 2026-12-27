"""Analysis object -> client-facing wording in two labelled paragraphs, checked by a deterministic guard.

Every answer has two paragraphs (see kp_rules/plain.py for the template versions):
  * "Astrological basis:"  - how KP reaches the answer, in readable astrological prose; no rule numbers,
    scores, team letters or capitalised verdict codes.
  * "What this means for you:" - the answer to the question in everyday words, with no astrological
    terms at all, honest likelihood wording that fits the engine's verdict class, natural dates, and
    the closing guidance sentence.

The model receives a de-identified FACTS object built here from the rule engine's analysis and its
plain-language layer (never the client's name or birth data) and decides nothing: the everyday verdict
phrase and every date come from the engine. After generation, ``guard`` checks dates, the verdict
phrase and likelihood wording (phrase families per verdict class, below), jargon in paragraph B, rule
codes in paragraph A, planets / houses, forbidden topics and certainty language. On failure the model
gets one retry with the list of problems; if that fails too, the template paragraphs are shown.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Iterator, Optional

from kp_rules import plain as P

from .client import LLMError, strip_think

GUIDANCE = P.GUIDANCE
LABEL_A, LABEL_B = "Astrological basis", "What this means for you"
PLANETS = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]
HINDI_PLANETS = {"Surya": "Sun", "Chandra": "Moon", "Mangal": "Mars", "Budh": "Mercury", "Budha": "Mercury",
                 "Guru": "Jupiter", "Brihaspati": "Jupiter", "Shukra": "Venus", "Shani": "Saturn"}
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
_MON = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\.?"
ORDINAL_WORDS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
                 "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12}
FORBIDDEN = re.compile(r"\b(karakas?|yogas?|remed(?:y|ies|ial)|gem ?stones?|mantras?|pujas?|poojas?|upaa?ya?s?|"
                       r"totkas?|donat(?:e|ion|ions)|fasting|vrat)\b", re.I)
CERTAINTY = re.compile(r"\b(definitely|certainly|guarantee[sd]?|surely|for sure|no doubt|without (?:a )?doubt|"
                       r"inevitabl[ey]|bound to|pakka|zaroor (?:hoga|hogi|hoge|milega|milegi|milenge)|nishchit|confirmed to)\b|100\s?%",
                       re.I)                     # "zaroor lein" (do take advice) is not a prediction

# ---- paragraph B: no astrological jargon at all (English, Hinglish, planet names, house numbers)
JARGON_B = re.compile(
    r"\b(cusps?|cuspal|sub[\s-]?lords?|star[\s-]?lords?|sign[\s-]?lords?|lords?\b(?= of)|dashas?|mahadashas?|"
    r"bhuktis?|antaras?|antardashas?|pratyantars?|sookshmas?|significators?|signif(?:y|ies|ied|ication|ications)|"
    r"CSL|D-?B-?A|nakshatras?|lagna|ascendant|retrograde|punarphoo|badhaka|ruling planets?|agency|krishnamurti|"
    r"KP|bhavas?|grahas?|transit(?:s|ing)?|team [AB]|net score|horary|prashna|"
    r"houses?\s+(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)|"
    r"\d{1,2}(?:st|nd|rd|th)\s+(?:house|bhava)|(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|"
    r"eleventh|twelfth)\s+house)\b", re.I)
# ---- both paragraphs: no rule numbers, scores, team letters or capitalised verdict codes
RULE_CODES = re.compile(r"§|\b\d{1,2}\.\d{1,2}[A-E]\b|\b(?:[3-9]|1[01])[A-E]\b|\bG\d{1,2}\b|\brule\s+\d|"
                        r"\bgap[\s-]?fill|\bnet\s+score|\bweighted\s+score|\bscore\s+of\b|\bteam\s+[AB]\b|"
                        r"\bconditional\s*\(|\bleaning\s+(?:yes|no)\b|\bprotocol\b", re.I)
LOOSE_VERBS_A = re.compile(r"\b(?:rules?|governs?|covers?|owns?|signs?|controls?)\s+(?:over\s+)?(?:the\s+)?"
                           r"(?:same\s+)?(?:set\s+of\s+)?houses?\b|"
                           r"\b(?:ruled|governed|controlled)\s+by\b",
                           re.I)                 # houses are SIGNIFIED; the cusp's sub lord is not its ruler
HINGLISH_WORDS = re.compile(r"\b(?:hai|hain|ka|ki|ke|mein|nahi|nahin|aap|aapke|aapki|aapko|se|ko|bhi|yeh|abhi|"
                            r"kuch|hoga|hogi|lekin|aur|par|liye|sakta|sakti|samay|thoda|zyada|kam|isliye|kyunki|agar|"
                            r"wali|wale|baat|baatein|sanket|sawaal|jawab|paksh|khilaaf|achha|achhi|raha|rahe|rahi|jaise|"
                            r"apni|apne|tak|baad|pehle|saath|hona|karna|karein|lein|mil|milega|milegi|dhairya)\b", re.I)
CAPS_CODES = re.compile(r"\b(YES|NO|CONDITIONAL|STRONG|MODERATE|WEAK|BLOCKED|PRIMARY WINDOW|SECONDARY WINDOW|"
                        r"PREPARATORY|MATCH|MISMATCH|PARTIAL MATCH|HIGH|LOW|CSL|DBA|D-B-A)\b")

# ---- paragraph B likelihood families (English, then Hinglish); see RULES.md "Guard families"
FAMILIES = {
    "strong-positive": r"\b(?:very|highly|extremely) likely\b|\bstrong (?:chance|likelihood|possibility|indication|"
                       r"promise)|\bclearly (?:indicated|supported|promised|shown)\b|\bexcellent (?:chance|prospects)"
                       r"|\bhigh (?:chance|probability|likelihood)\b|\bin all likelihood\b",
    "positive": r"\blikely\b|\bgood (?:chance|prospects|possibility)\b|\bfair chance\b|\bpromising\b|\bprobabl[ey]\b"
                r"|\bbright prospects\b",
    "balanced": r"\buncertain\b|\bevenly (?:balanced|matched)\b|\bopen question\b|\b50\s*[-/–]\s*50\b|"
                r"\bfifty[-\s]fifty\b|\beither way\b|\bno clear answer\b|\btoss-?up\b",
    "negative": r"\bunlikely\b|\bdoubtful\b|\bslim\b|\blow chance|\bsmall chance|\bfaint\b|\bremote\b|\bimprobable\b",
    "denial": r"\bnot (?:indicated|promised|supported|shown)\b|\bdoes not (?:support|promise|show|indicate)\b|"
              r"\b(?:will|would) not happen\b|\bwon'?t happen\b|\bno (?:chance|possibility|prospect)s?\b|\bdenied\b|"
              r"\bruled out\b|\bimpossible\b|\bnever happen",
    "absolute": r"\bno (?:chance|possibility)\b|\bimpossible\b|\bruled out\b|\bnever (?:happen|be)\b|"
                r"\b(?:will|would) not happen\b|\bwon'?t happen\b",
    "hopeful": r"\b(?:still|quite|very|definitely|certainly) possible\b|\bcould (?:still )?happen\b|"
               r"\bthere is (?:a|some|every) (?:chance|possibility|hope)\b|\bhopeful\b|\bdon'?t lose hope\b|"
               r"\bstill (?:a )?chance\b",
    "faint-chance": r"\bfaint (?:possibility|chance|hope)\b|\bslim (?:possibility|chance)\b|\bsmall chance\b|"
                    r"\bsome chance\b",
    "hi-positive": r"\b(?:achhi|acchi|achchhi|zyada) (?:sambhavna|chance|chances)\b|\bsambhavna (?:achhi|acchi|zyada)\b",
    "hi-negative": r"\bsambhavna kam\b|\bkam sambhavna\b|\bmushkil\b",
    "hi-denial": r"\bnahi(?:n)? (?:hoga|hogi|honge)\b|\bnahi(?:n)? dikhta\b|\bsupport nahi\b",
    "hi-hopeful": r"\bho (?:sakta|sakti) hai\b|\bu(?:m|mm)eed\b",
    "hi-balanced": r"\btay nahi\b|\bbarabar\b",
}
FORBIDDEN_FAMILIES = {
    "YES": ["balanced", "negative", "denial", "hi-negative", "hi-denial", "hi-balanced"],
    "CONDITIONAL_LEAN_YES": ["strong-positive", "balanced", "negative", "denial", "hi-negative", "hi-denial",
                             "hi-balanced"],
    "CONDITIONAL_BALANCED": ["strong-positive", "positive", "negative", "denial", "hi-positive", "hi-negative",
                             "hi-denial"],
    "CONDITIONAL_LEAN_NO": ["strong-positive", "positive", "balanced", "denial", "hopeful", "hi-positive",
                            "hi-denial", "hi-hopeful", "hi-balanced"],
    "CONDITIONAL_NEGATIVE": ["strong-positive", "positive", "balanced", "absolute", "hopeful", "hi-positive",
                             "hi-hopeful", "hi-balanced"],
    "NO": ["strong-positive", "positive", "balanced", "hopeful", "faint-chance", "negative", "hi-positive",
           "hi-hopeful", "hi-balanced", "hi-negative"],
}
# the everyday verdict phrase that paragraph B must contain (English, or its Hinglish form)
ANCHORS = {
    "YES": (r"clearly indicated", r"saaf (?:taur|roop) (?:par|se)"),
    "CONDITIONAL_LEAN_YES": (r"likely,?\s+(?:but\s+)?with some conditions", r"sambhavna (?:achhi|acchi)"),
    "CONDITIONAL_BALANCED": (r"uncertain\s*[—–,:-]?\s*evenly balanced|could go either way", r"tay nahi"),
    "CONDITIONAL_LEAN_NO": (r"unlikely at present", r"sambhavna kam"),
    "CONDITIONAL_NEGATIVE": (r"very unlikely", r"bahut kam sambhavna|sambhavna bahut kam"),
    "NO": (r"not indicated", r"nahi(?:n)? dikhta"),
}
_NEGATORS = re.compile(r"(?:\bnot|n't|\bnor|\bneither|\bnever|\bless|\bhardly|\bno longer|\bisn't|\bwasn't)\s+"
                       r"(?:\w+\s+){0,2}$", re.I)


# ------------------------------------------------------------------ facts
def _d(iso: Optional[str]) -> Optional[str]:
    return iso[:10] if iso else None


def _plain(a: dict) -> dict:
    if a.get("plain"):
        return a["plain"]
    return P.explain_reading(a) if a.get("kind") == "general_reading" else P.explain_event(a)


def _win(p: dict, label: str = "") -> dict:
    out = {"from": _d(p["window_start"]), "to": _d(p["window_end"]),
           "in_words": P.nat_range(p["window_start"], p["window_end"]),
           "strength_in_words": P.TIMING_STRENGTH.get(p["dba"]["code"], ""),
           "dasha_lords": {"mahadasha": p["lords"][0], "bhukti": p["lords"][1], "antara": p["lords"][2]},
           "length_days": round(p["window_end_jd"] - p["window_start_jd"], 1)}
    if p.get("clipped"):
        out["whole_antara"] = {"from": _d(p["start"]), "to": _d(p["end"]),
                               "note": "only the part inside the requested period counts"}
    return out


def _level(x: dict, ctx) -> dict:
    return {"planet": x["planet"], "houses": x["houses"],
            "supporting": [{"house": h, "meaning": P.meaning(h, ctx)} for h in x["favorable"]],
            "opposing": [{"house": h, "meaning": P.meaning(h, ctx)} for h in x["unfavorable"]]}


def event_facts(a: dict, language: str = "english") -> dict:
    """Everything the model may use about one event analysis - nothing about the person."""
    e, v, tm, ch = a["event"], a["verdict"], a["timing"], a["chain"]
    pl = _plain(a)
    ctx = pl.get("context")
    lv = {x["level"]: x for x in ch["levels"]}
    f = {
        "kind": "event",
        "topic": pl["noun"], "definition": e.get("definition"), "not_the_event": e.get("not_event"),
        "everyday_answer_phrase": pl["phrase"],
        "answer_sentence_to_use": pl["paragraph_b"].split(". ")[0].rstrip(".") + ".",
        "likelihood_in_words": pl["likelihood"],
        **({"everyday_answer_phrase_hinglish": pl["phrase_hinglish"],
            "answer_sentence_to_use": pl["paragraph_b_hinglish"].split(". ")[0].rstrip(".") + "."}
           if language == "hinglish" and pl.get("paragraph_b_hinglish") else {}),
        "adverse_event": ("This is an unwanted event: a positive answer means the unwanted event is indicated."
                          if e.get("adverse") else None),
        "for_paragraph_A": {
            "house_cusp": P.ordinal(e["cusp"]), "cusp_sign": ch["cusp_sign"],
            "cusp_sub_lord": _level(lv["PLANET"], ctx),
            "star_lord_of_the_cusp_sub_lord (decides)": _level(lv["STAR-LORD"], ctx),
            "sub_lord_of_the_cusp_sub_lord (how it unfolds)": _level(lv["SUB-LORD"], ctx),
            "supporting_houses_for_this_matter": [{"house": h, "meaning": P.meaning(h, ctx)} for h in e["favorable"]],
            "opposing_houses_for_this_matter": [{"house": h, "meaning": P.meaning(h, ctx)} for h in e["unfavorable"]],
            "node_agents": [f"{n['node']} acts for {n['deciding']} (by {n['deciding_via']})" for n in ch["nodes"]],
            "delay_or_obstacle_signs": pl["difficulties_astro"],
            "reference_wording": pl["paragraph_a"],
        },
        "for_paragraph_B": {
            "timing_sentences": (pl.get("timing_sentences_hinglish") if language == "hinglish"
                                 and pl.get("timing_sentences_hinglish") is not None else pl["timing_sentences"]),
            "what_to_watch (only these)": {"life_themes_against": pl["opposing"],
                                           "difficulties_to_expect": pl["difficulties"]},
            "what_helps (only these)": pl["helping"],
            "sensible_thing_to_do_meanwhile": (pl.get("practical_tip_hinglish") if language == "hinglish"
                                               else pl.get("practical_tip")),
            "how_firm_the_reading_is": pl["confidence"],
            "closing_question_to_use": (pl.get("closing_question_hinglish") if language == "hinglish"
                                        else pl.get("closing_question")),
            "ask_next_topics_for_the_closing_question": (pl.get("ask_next_closing_hinglish") if language == "hinglish"
                                                         else pl.get("ask_next_closing")),
            "reference_wording": (pl.get("paragraph_b_hinglish") if language == "hinglish" and
                                  pl.get("paragraph_b_hinglish") else pl["paragraph_b"]),
        },
        "requested_period": {"from": tm["range_start"], "to": tm["range_end"],
                             "in_words": f"{P.nat_date(tm['range_start'])} to {P.nat_date(tm['range_end'])}"},
    }
    if tm.get("primary"):
        f["primary_window"] = _win(tm["primary"])
        ref = (tm.get("sookshma") or {}).get("refined") or []
        if ref:
            f["most_focused_stretches_inside_primary"] = [
                {"from": _d(x0), "to": _d(x1), "in_words": P.nat_range(x0, x1)} for x0, x1 in P.merged_refined(ref)[:4]]
        sec = sorted([p for p in tm["periods"] if p["label"] == "SECONDARY WINDOW"], key=lambda p: p["window_start"])
        f["other_supportive_windows"] = [_win(p) for p in sec[:2]]
    elif tm.get("outside_range"):
        o = tm["outside_range"]
        f["nearest_window_after_requested_period"] = {"from": _d(o["start"]), "to": _d(o["end"]),
                                                      "in_words": P.nat_range(o["start"], o["end"])}
    if pl.get("blocked"):
        f["on_hold"] = {"until": _d(pl["blocked"].get("until")),
                        "in_words": P.nat_date(pl["blocked"]["until"]) if pl["blocked"].get("until") else None}
    pd = a.get("postdiction")
    if pd:
        f["postdiction"] = {
            "mode": "checking an event the client says already happened (not a prediction)",
            "event_date": pd["event_date"], "event_date_in_words": P.nat_date(pd["event_date"]),
            "date_precision": pd["precision"], "result": pd["result"],
            "result_phrase_to_use": pl["postdiction"]["phrase"],
            "dasha_on_event_date": {"lords": pd["dba"]["lords"],
                                    "antara_from": _d(pd["dba"]["start"]), "antara_to": _d(pd["dba"]["end"])}
            if pd.get("dba") else None}
        for k in ("primary_window", "other_supportive_windows", "most_focused_stretches_inside_primary",
                  "nearest_window_after_requested_period", "requested_period", "answer_sentence_to_use",
                  "likelihood_in_words", "on_hold"):
            f.pop(k, None)                         # a verification answer is about the event date only
        f["for_paragraph_B"] = {"reference_wording": pl["paragraph_b"],
                                "closing_question_to_use": pl.get("closing_question")}
    f["disclaimer"] = a["disclaimer"]
    f.update(_about(a.get("input_lock", {}).get("rotation_detail")))
    return _prune(f)


def _prune(x):
    if isinstance(x, dict):
        return {k: _prune(v) for k, v in x.items() if v not in (None, [], "", {})}
    if isinstance(x, list):
        return [_prune(v) for v in x]
    return x


def _about(rot: Optional[dict]) -> dict:
    """Third-party question (chart rotation): who the answer is about. Never the person's name."""
    if not rot:
        return {}
    who = rot["label"].split(" (")[0].lower()
    return {"question_is_about": f"the client's {who}", "address_the_person_as": P.who_of(rot),
            "rotation_note": f"The chart was rotated: house {rot['house']} of the client's chart is treated as the "
                             f"{who}'s 1st house; every house number in these FACTS is counted from the {who}."}


def reading_facts(r: dict) -> dict:
    pl = _plain(r)

    def blk(d):
        if not d:
            return None
        return {"from": _d(d["start"]), "to": _d(d["end"]), "until_in_words": P.nat_date(d["end"]),
                "dasha_lords": d["lords"], "houses_of_the_lords": d["houses"],
                "areas_activated": list(dict.fromkeys(x["area"] for x in d["activated"]))}
    return _prune({"kind": "general_reading",
                   "life_areas": [{"cusp": P.ordinal(c["cusp"]), "area": c["area"], "csl": c["csl"],
                                   "star_lord": c["star_lord"], "sub_lord": c["sub_lord"],
                                   "in_plain_words": x["sentence"]}
                                  for c, x in zip(r["cusps"], pl["areas"])],
                   "current_period": blk(r["current_dba"]), "next_period": blk(r["next_dba"]),
                   "anchor_date": r["anchor"],
                   "for_paragraph_A": {"reference_wording": pl["paragraph_a"]},
                   "for_paragraph_B": {"reference_wording": pl["paragraph_b"],
                                       "closing_question_to_use": pl.get("closing_question")},
                   "disclaimer": r["disclaimer"], **_about(r.get("rotation_detail"))})


INDIC = {"hindi": "hi", "kannada": "kn"}
LANG_NAME = {"hi": "Hindi (Devanagari script)", "kn": "Kannada (Kannada script)"}


def lang_code(language: str) -> str:
    return INDIC.get(language or "", "en")


def facts_for(analysis: dict, language: str = "english") -> dict:
    lc = lang_code(language)
    if lc == "en":
        return reading_facts(analysis) if analysis.get("kind") == "general_reading" else event_facts(analysis, language)
    f = reading_facts(analysis) if analysis.get("kind") == "general_reading" else event_facts(analysis, "english")
    loc = (_plain(analysis).get("i18n") or {}).get(lc) or {}
    f["answer_language"] = LANG_NAME[lc]
    if loc.get("phrase"):
        f["everyday_answer_phrase"] = loc["phrase"]
        f.pop("answer_sentence_to_use", None)
    b = f.setdefault("for_paragraph_B", {})
    for k_src, k_dst in (("paragraph_b", "reference_wording"), ("closing_question", "closing_question_to_use"),
                         ("timing_sentences", "timing_sentences"), ("practical_tip", "sensible_thing_to_do_meanwhile"),
                         ("ask_next_closing", "ask_next_topics_for_the_closing_question")):
        if loc.get(k_src):
            b[k_dst] = loc[k_src]
    if loc.get("paragraph_a"):
        f.setdefault("for_paragraph_A", {})["reference_wording"] = loc["paragraph_a"]
    if (loc.get("postdiction") or {}).get("phrase") and f.get("postdiction"):
        f["postdiction"]["result_phrase_to_use"] = loc["postdiction"]["phrase"]
    return f


# ------------------------------------------------------------------ prompts
def system_prompt(language: str = "english") -> str:
    hing = language == "hinglish"
    lc = lang_code(language)
    lang = (f"LANGUAGE: write BOTH paragraphs ENTIRELY in natural, respectful, everyday {LANG_NAME[lc]} as a native "
            f"astrologer speaks to a client (address the client as {'आप' if lc == 'hi' else 'ನೀವು'}), never transliterated "
            "English. Keep the two labels exactly in English ('Astrological basis:' and 'What this means for you:'). Use "
            "Western digits. Use everyday_answer_phrase exactly once in paragraph B. In paragraph A you may add a KP "
            "term in English in brackets once. Base the wording on the reference_wording texts (already in the right "
            "language) and copy their dates exactly." if lc != "en" else
            "Write both paragraphs in plain English." if not hing else
            "LANGUAGE: Astrological basis in English. What this means for you ENTIRELY in natural, warm Hinglish (Hindi "
            "in Roman script mixed with simple English words, as people speak in India), from its first word to its "
            "closing question; use everyday_answer_phrase_hinglish (or the English phrase) in its first sentence.")
    b_lang = " Written in Hinglish." if hing else ""
    return f"""You write the answers of a KP astrology consultation app. A deterministic rule engine has ALREADY decided everything; you only explain its FACTS. You decide nothing.

Write EXACTLY two paragraphs, each starting with its label, in this order and with nothing before, between or after them:
{LABEL_A}: <paragraph A>
{LABEL_B}: <paragraph B>

PARAGRAPH A ({LABEL_A}) - for the astrologer and an interested client. 90-170 words of readable prose in proper KP language: which house cusp governs the matter, its sub lord, that planet's star lord (the decider) and what houses they signify, which of those support the matter and which oppose it, the sub lord of the sub lord (how it unfolds), any delay or obstacle signs, and which dasha, bhukti and antara lords carry the timing and why. Use ONLY the planets, house numbers and house meanings written in FACTS: every house you mention must appear in FACTS, and give a house the meaning FACTS gives it - never a general textbook meaning of your own. Houses are SIGNIFIED: write "signifies houses ...", never "rules", "governs", "owns" or "covers" houses, and never call the cusp's sub lord its ruler. Never write rule or section numbers, scores or points, "Team A"/"Team B", or verdict codes in capitals (YES, NO, CONDITIONAL, STRONG, MODERATE, WEAK, BLOCKED, MATCH) - say it in words.

PARAGRAPH B ({LABEL_B}) - for the person who asked, a layperson.{b_lang} 120-180 words, warm, human, calm, spoken directly to them as "you" (or about the relative named in FACTS address_the_person_as). Follow this arc:
 1. Speak to their situation and give the answer in warm words: open with a full sentence about what they asked (never a bare phrase), which contains the everyday answer phrase from FACTS exactly once (everyday_answer_phrase, e.g. "unlikely at present") - never repeat it. Example of the tone: "Your chart says yes to a home of your own - it looks likely, with some conditions, and it asks for patience."
 2. WHEN, in ordinary dates - only the natural-language dates given in FACTS, copied exactly (never invent, shift or round a date). If FACTS has no timing, do not suggest any time.
 3. What to watch out for - only what_to_watch in FACTS (the themes working against it and the difficulties listed), retold in natural everyday words rather than copied as a list.
 4. What to do meanwhile - sensible, practical, non-superstitious, built on what_helps and sensible_thing_to_do_meanwhile.
 5. End with ONE inviting question, the only question mark in the paragraph, pointing to one or two of ask_next_topics_for_the_closing_question (you may use closing_question_to_use as it is). After a negative answer, invite them to look at what IS favoured.
Vary how sentences begin; do not start two sentences the same way. Never use relative time words (soon, shortly, in the near future, before long, jaldi). ZERO astrology words in paragraph B: no cusp, house numbers, sub lord, star lord, lord, dasha, bhukti, antara, sookshma, signify, significator, planet names, nakshatra, retrograde, transit, KP, Punarphoo, badhaka, horary.

STYLE: do not copy the reference_wording sentence by sentence - it is a correct but plain draft. Keep its facts, but write as an experienced, kind consultant would speak, and fit the opening of paragraph B to the exact question (if they asked "when", lead with whether and then when; if they asked "should I", say what the chart indicates, not what they should do). Mention at most two date ranges in paragraph B besides the main one.

HONESTY: never make the answer sound better or worse than FACTS. If the answer is negative or unlikely, say so plainly and kindly; do not add hope, a "still possible", or dates. No guarantees, no fear and no certainty words (definitely, surely, guaranteed, for sure, 100%). No remedies, gemstones, mantras, pujas, donations, fasting, yogas or karakas. No fatalism. No markdown, headings, bullet points or tables. Do not add a disclaimer sentence: the app shows one separately.

{lang}"""


def user_prompt(facts: dict, question: str, followup: bool = False, topic: str = "", language: str = "english") -> str:
    q = question.strip()
    if followup:
        ask = (f"The person asks a follow-up about this analysis: \"{q}\". Answer that follow-up within the two "
               f"paragraphs, only from the FACTS.")
    elif facts.get("postdiction"):
        ask = (f"The person asked: \"{q}\". This checks a past event, not a prediction: paragraph B must contain the "
               f"phrase \"{facts['postdiction']['result_phrase_to_use']}\" and explain it simply; paragraph A explains "
               f"which dasha periods ran on the event date. Give no future timing.")
    else:
        ask = (f"The person asked: \"{q}\". Write the two paragraphs; '{LABEL_B}' must be 120-180 words (about as long "
               f"as its reference_wording) and end with one inviting question. The reference_wording texts in FACTS are a "
               f"correct but stiff template: keep every fact and the answer phrase, but write more naturally and "
               f"tailor paragraph B to the exact question.")
    if language == "hinglish":
        ask += (f" Write the WHOLE of '{LABEL_B}' in Hinglish (Roman-script Hindi mixed with simple English), from "
                f"its first sentence, e.g. 'Aapki naukri badalne ka sawaal abhi kuch tay nahi hai ...' - this is "
                f"required, including the closing question. Keep '{LABEL_A}' in English.")
    if topic:
        ask += (f" This answer covers ONLY: {topic}. If the question also mentions other topics, do not "
                f"mention them — they are answered separately.")
    return f"{ask}\n\nFACTS:\n{json.dumps(facts, ensure_ascii=False, indent=1)}"


# ------------------------------------------------------------------ guard
@dataclass
class GuardResult:
    ok: bool
    problems: list = field(default_factory=list)
    text: str = ""
    paragraphs: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"passed": self.ok, "problems": self.problems}


def _month_span(a: str, b: str) -> set:
    da, db = date.fromisoformat(a), date.fromisoformat(b)
    out, y, m = set(), da.year, da.month
    while (y, m) <= (db.year, db.month) and len(out) < 40:
        out.add(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _windows(x, skip=("requested_period", "requested_range")):
    """(from, to) ISO pairs of every timing window in FACTS (not the requested period itself)."""
    if isinstance(x, dict):
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x.get("from", ""))) and \
                re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x.get("to", ""))):
            yield x["from"], x["to"]
        for k, v in x.items():
            if k not in skip:
                yield from _windows(v, skip)
    elif isinstance(x, list):
        for v in x:
            yield from _windows(v, skip)


def _allowed_dates(facts: dict) -> set[str]:
    return set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", json.dumps(facts)))


DASHES = re.compile(r"[‐‑‒–—―−]")


def extract_dates(text: str) -> dict:
    """{'full': {YYYY-MM-DD}, 'month': {YYYY-MM}, 'day': {MM-DD} (no year given), 'year': {YYYY},
    'ambiguous': [...]}. Unicode dashes count as '-'."""
    t = DASHES.sub("-", text)
    full, month, day, year, amb = set(), set(), set(), set(), []

    def mon(s):
        s = s.lower().rstrip(".")
        return next(i for i, m in enumerate(MONTHS, 1) if m.startswith(s[:3]))

    def take(pattern, fn):
        nonlocal t
        for m in re.finditer(pattern, t, re.I):
            fn(m)
        t = re.sub(pattern, " ", t, flags=re.I)

    take(r"\b(\d{4})-(\d{2})-(\d{2})\b", lambda m: full.add(m.group(0)))
    take(r"\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b", lambda m: amb.append(m.group(0)))
    take(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON + r",?\s+(\d{4})\b",
         lambda m: full.add(f"{int(m.group(3)):04d}-{mon(m.group(2)):02d}-{int(m.group(1)):02d}"))
    take(r"\b" + _MON + r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b",
         lambda m: full.add(f"{int(m.group(3)):04d}-{mon(m.group(1)):02d}-{int(m.group(2)):02d}"))
    take(r"\b" + _MON + r",?\s+(?:of\s+)?(\d{4})\b",
         lambda m: month.add(f"{int(m.group(2)):04d}-{mon(m.group(1)):02d}"))

    def days(m):                                   # "1-9 Jan", "9 Jan", "Jan 9" without a year
        g = [x for x in m.groups() if x]
        mo = mon(next(x for x in g if not x.isdigit()))
        for x in g:
            if x.isdigit() and 1 <= int(x) <= 31:
                day.add(f"{mo:02d}-{int(x):02d}")
    take(r"\b(\d{1,2})(?:st|nd|rd|th)?(?:\s*(?:-|to)\s*(\d{1,2})(?:st|nd|rd|th)?)?\s+(?:of\s+)?" + _MON + r"(?![a-z])", days)
    take(r"\b" + _MON + r"\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s*(?:-|to)\s*(\d{1,2})(?:st|nd|rd|th)?)?\b(?!\s*(?:years?|days?|months?|%))", days)
    take(r"\b(1[89]\d{2}|2\d{3})\b", lambda m: year.add(m.group(1)))
    return {"full": full, "month": month, "day": day, "year": year, "ambiguous": amb}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("–", "-").replace("—", "-")).strip().lower()


def _sentence(text: str, pos: int) -> str:
    a = max(text.rfind(".", 0, pos), text.rfind("\n", 0, pos)) + 1
    b = min([x for x in (text.find(".", pos), text.find("\n", pos)) if x != -1] or [len(text)])
    return " ".join(text[a:b + 1].split())[:200]


def mentioned_houses(text: str) -> set[int]:
    out = set()
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)\s+(?:house|cusp|bhava)", text, re.I):
        out.add(int(m.group(1)))
    for m in re.finditer(r"\b(" + "|".join(ORDINAL_WORDS) + r")\s+(?:house|cusp|bhava)", text, re.I):
        out.add(ORDINAL_WORDS[m.group(1).lower()])
    for m in re.finditer(r"\b(?:houses?|cusps?)\s+((?:\d{1,2}(?:st|nd|rd|th)?(?:\s*(?:,|and|&|or)\s*)?)+)", text, re.I):
        out.update(int(x) for x in re.findall(r"\d{1,2}", m.group(1)))
    return out


def mentioned_planets(text: str) -> set[str]:
    out = {p for p in PLANETS if re.search(rf"\b{p}\b", text)}
    out |= {v for k, v in HINDI_PLANETS.items() if re.search(rf"\b{k}\b", text)}
    return out


_LABEL_RE = re.compile(r"(?im)^[\s*_#>\-]*(" + LABEL_A + "|" + LABEL_B + r")[\s*_]*:[\s*_]*")


def split_paragraphs(text: str) -> Optional[dict]:
    """{'basis': A, 'meaning': B} from '<label>: ...' blocks, or None if a label is missing."""
    body = re.sub(r"\*\*|__", "", text or "")
    ms = list(_LABEL_RE.finditer(body))
    found = {}
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(body)
        key = "basis" if m.group(1).lower() == LABEL_A.lower() else "meaning"
        found.setdefault(key, " ".join(body[m.end():end].split()))
    if "basis" not in found or "meaning" not in found:
        return None
    return found


def _family_hits(text: str, fam: str) -> list:
    out = []
    for m in re.finditer(FAMILIES[fam], text, re.I):
        before = text[max(0, m.start() - 30):m.start()]
        if fam not in ("absolute",) and _NEGATORS.search(before):
            continue                                # "not likely", "not ruled out", "isn't impossible"
        out.append(m)
    return out


def likelihood_problems(meaning: str, code: str) -> list[str]:
    """Paragraph B must contain the everyday verdict phrase (or its Hinglish form) and no wording from a
    phrase family that contradicts the verdict class."""
    probs = []
    en, hi = ANCHORS[code]
    anchor = re.search(en, meaning, re.I) or re.search(hi, meaning, re.I)
    phrase = P.VERDICTS[code][0]
    if not anchor:
        probs.append(f"the everyday answer phrase \"{phrase}\" is missing from '{LABEL_B}'")
    rest = meaning[:anchor.start()] + " " + meaning[anchor.end():] if anchor else meaning
    if anchor and len(re.findall(en, meaning, re.I)) + len(re.findall(hi, meaning, re.I)) > 1:
        probs.append(f"the answer phrase \"{phrase}\" is repeated in '{LABEL_B}' - say it once")
    for fam in FORBIDDEN_FAMILIES[code]:
        for m in _family_hits(rest, fam):
            probs.append(f"'{m.group(0)}' ({fam} wording) contradicts \"{phrase}\" in: \"{_sentence(rest, m.start())}\"")
            break
    return probs


POST_PHRASES = [P.POSTDICTION[k][0] for k in ("PARTIAL MATCH", "MISMATCH", "MATCH")]   # longest first


def postdiction_problems(meaning: str, result: str) -> list[str]:
    """The result's everyday phrase must appear in paragraph B; no other result phrase may."""
    want = P.POSTDICTION[result][0]
    rest, probs, have = meaning, [], False
    for ph in POST_PHRASES:                         # "Partly confirmed" / "Not confirmed" before "Confirmed"
        pat = re.compile(re.escape(ph), re.I)
        if pat.search(rest):
            if ph == want:
                have = True
            else:
                probs.append(f"wording '{ph}' contradicts the postdiction result \"{want}\"")
            rest = pat.sub(" ", rest)
    if not have:
        probs.append(f"the postdiction phrase \"{want}\" is missing from '{LABEL_B}'")
    return probs


_HS = r"(\s+(?:over\s+)?(?:the\s+)?(?:same\s+)?(?:set\s+of\s+)?houses?)\b"
_VERB_FIX = re.compile(r"\b(rules|governs|covers|owns|controls|signs)" + _HS, re.I)
_VERB_FIX_PL = re.compile(r"\b(rule|govern|cover|own|control)" + _HS, re.I)


def repair_verbs(a: str) -> str:
    """Deterministic wording repair in paragraph A: '<planet> governs/rules/covers houses' -> 'signifies houses'
    (KP houses are signified). Only the verb changes; 'ruled by' / 'governed by' are still refused."""
    a = _VERB_FIX.sub(lambda m: "signifies" + m.group(2).replace(" over", ""), a)
    return _VERB_FIX_PL.sub(lambda m: "signify" + m.group(2).replace(" over", ""), a)


def guard(text: str, analysis: dict, facts: Optional[dict] = None, language: str = "english") -> GuardResult:
    facts = facts or facts_for(analysis)
    probs = []
    body = re.sub(r"^#+\s*", "", (text or ""), flags=re.M).strip()
    if len(body) < 40:
        return GuardResult(False, ["answer is empty or too short"], body)
    paras = split_paragraphs(body)
    if paras is None:
        return GuardResult(False, [f"the two labelled paragraphs '{LABEL_A}:' and '{LABEL_B}:' are missing"], body)
    paras["basis"] = repair_verbs(paras["basis"])
    paras["meaning"] = strip_guidance(paras["meaning"])
    A, B = DASHES.sub("-", paras["basis"]), DASHES.sub("-", paras["meaning"])
    if len(A) < 40:
        probs.append(f"'{LABEL_A}' is empty or too short")
    if len(B) < 20:
        probs.append(f"'{LABEL_B}' is empty or too short")
    whole = A + "\n" + B

    # dates (both paragraphs): exact days must be in FACTS; months / years may be any month inside a window
    allowed = _allowed_dates(facts)
    months = {d[:7] for d in allowed}
    for a0, b0 in _windows(facts):
        months |= _month_span(a0, b0)
    found = extract_dates(whole)
    for d in sorted(found["full"] - allowed):
        probs.append(f"date {d} is not in the analysis")
    for m in sorted(found["month"] - months):
        probs.append(f"month {m} is not in the analysis")
    for md in sorted(found["day"] - {d[5:] for d in allowed}):
        probs.append(f"date {md} (month-day) is not in the analysis")
    for y in sorted(found["year"] - {m[:4] for m in months}):
        probs.append(f"year {y} is not in the analysis")
    for a in found["ambiguous"]:
        probs.append(f"ambiguous date format {a}")

    # rule codes / scores / capitalised verdict codes (both paragraphs); a custom event's own label is exempt
    lab = (analysis.get("event") or {}).get("label") or ""
    for label, para in ((LABEL_A, A), (LABEL_B, B)):
        if lab:
            para = re.sub(re.escape(lab), " ", para, flags=re.I)
        for m in RULE_CODES.finditer(para):
            probs.append(f"rule-book wording '{m.group(0)}' in '{label}': \"{_sentence(para, m.start())}\"")
        for m in CAPS_CODES.finditer(para):
            probs.append(f"verdict code '{m.group(0)}' in '{label}' — say it in words: \"{_sentence(para, m.start())}\"")

    for m in LOOSE_VERBS_A.finditer(A):
        probs.append(f"'{m.group(0)}' in '{LABEL_A}': houses are signified (use 'signifies'); the cusp's sub lord is "
                     f"not its ruler: \"{_sentence(A, m.start())}\"")
    if language == "hinglish":
        first = re.split(r"(?<=[.!?])\s", B.strip(), maxsplit=1)[0]
        sents = [x for x in re.split(r"(?<=[.!?])\s+", B.strip()) if len(x.split()) >= 5]
        english = [x for x in sents if not HINGLISH_WORDS.search(x)]
        if len(HINGLISH_WORDS.findall(B)) < 6 or len(HINGLISH_WORDS.findall(first)) < 2 or \
                len(HINGLISH_WORDS.findall(B)) < 0.15 * len(B.split()) or len(english) > 1:
            probs.append(f"'{LABEL_B}' must be written in Hinglish (Hindi in Roman script mixed with English) from its "
                         f"first sentence to the end")

    # paragraph B: no jargon at all, honest likelihood wording
    for m in JARGON_B.finditer(B):
        probs.append(f"astrology word '{m.group(0)}' in '{LABEL_B}': \"{_sentence(B, m.start())}\"")
    for m in ADVICE_B.finditer(B):
        probs.append(f"'{m.group(0)}' in '{LABEL_B}' is advice - say what the chart indicates, not what they should "
                     f"do: \"{_sentence(B, m.start())}\"")
    for p in sorted(mentioned_planets(B)):
        probs.append(f"planet name '{p}' in '{LABEL_B}'")
    if facts.get("postdiction"):
        probs += postdiction_problems(B, facts["postdiction"]["result"])
    elif facts.get("kind") == "event":
        probs += likelihood_problems(B, analysis["verdict"]["code"])
    probs += shape_problems(B)

    # paragraph A: planets and houses only from FACTS
    blob = json.dumps(facts)
    allowed_pl = {p for p in PLANETS if p in blob}
    for p in sorted(mentioned_planets(A) - allowed_pl):
        probs.append(f"planet {p} is not in the analysis")
    allowed_h = engine_houses(analysis)
    for hh in sorted(mentioned_houses(A) - allowed_h):
        probs.append(f"house {hh} is not in the engine's data for this answer (use only the houses in FACTS)")

    # forbidden content (both)
    for m in FORBIDDEN.finditer(whole):
        probs.append(f"forbidden topic: '{m.group(0)}' in: \"{_sentence(whole, m.start())}\"")
    for m in CERTAINTY.finditer(whole):
        before = whole[max(0, m.start() - 14):m.start()].lower()
        if re.search(r"\b(not|no|never|isn't|aren't|cannot|can't|nor|neither)\s+(?:be\s+|a\s+)?$", before):
            continue                                   # "not guaranteed", "no guarantee" are hedges
        probs.append(f"certainty language: '{m.group(0)}' in: \"{_sentence(whole, m.start())}\"")

    paras = {"meaning": paras["meaning"], "basis": paras["basis"]}
    return GuardResult(not probs, list(dict.fromkeys(probs)), join_paragraphs(paras), paras)


HOUSE_KEYS = {"houses", "favorable", "unfavorable", "cusp", "house", "coverage", "missing", "unfavorable_activated"}


def engine_houses(analysis: dict) -> set:
    """The house numbers the engine produced for this answer and that paragraph A may discuss: the event cusp
    and grouping, the sub-lord chain (with node agents), cross-check cusps and their chains, special-check
    houses (badhaka), the primary window's dasha lords and Sookshma rows, the nearest outside window, the
    postdiction periods and the rotation base. (A reading: its cusps and the running / next period lords.)"""
    out = set()

    def add(v):
        if isinstance(v, bool):
            return
        if isinstance(v, int) and 1 <= v <= 12:
            out.add(v)
        elif isinstance(v, list):
            for x in v:
                add(x)
        elif isinstance(v, dict):
            for x in v.values():
                add(x)

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in HOUSE_KEYS:
                    add(v)
                if k not in ("settings",):
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    if analysis.get("kind") == "general_reading":
        walk({k: v for k, v in analysis.items() if k not in ("plain",)})
        return out
    tm = analysis.get("timing") or {}
    walk({"event": analysis.get("event"), "chain": analysis.get("chain"), "supporting": analysis.get("supporting"),
          "checks": analysis.get("checks"), "primary": tm.get("primary"), "sookshma": tm.get("sookshma"),
          "outside_range": tm.get("outside_range"), "postdiction": analysis.get("postdiction"),
          "rotation": (analysis.get("input_lock") or {}).get("rotation_detail")})
    return out


B_WORDS = (100, 200)
ADVICE_B = re.compile(r"\b(?:is|would be|seems|sounds) (?:a )?(?:good|great|wise|bad|smart|positive|right) (?:idea|decision|move|choice|step)\b|"
                      r"\byou should (?:definitely |not )?(?:buy|sell|marry|go|take|accept|quit|invest)\b", re.I)                # guard tolerance around the 120-180 target
RELATIVE_TIME = P.RELATIVE_TIME


def strip_guidance(b: str) -> str:
    """The disclaimer is shown separately: a copied closing guidance sentence is removed (deterministic)."""
    g = _norm(DASHES.sub("-", GUIDANCE))
    t = b.rstrip()
    if _norm(DASHES.sub("-", t)).endswith(g):
        t = t[:len(t) - len(GUIDANCE)].rstrip() if t.endswith(GUIDANCE) else re.sub(
            r"\s*This is astrological guidance.*$", "", t, flags=re.S).rstrip()
    return t


def shape_problems(b: str) -> list[str]:
    """Paragraph B: 100-200 words, ends with ONE inviting question, no relative time words, the answer
    phrase not repeated."""
    probs = []
    n = len(b.split())
    if not B_WORDS[0] <= n <= B_WORDS[1]:
        probs.append(f"'{LABEL_B}' has {n} words; write {B_WORDS[0] + 20}-{B_WORDS[1] - 20} words")
    first = re.split(r"(?<=[.!?])\s+", b.strip(), maxsplit=1)[0]
    if len(re.findall(r"\w+", first)) < 5:
        probs.append(f"the first sentence of '{LABEL_B}' (\"{first}\") is too bare - open with a full, warm sentence "
                     f"about their situation that contains the answer phrase")
    if not b.rstrip().endswith("?"):
        probs.append(f"'{LABEL_B}' must end with one inviting question (a follow-up from FACTS)")
    elif b.count("?") > 1:
        probs.append(f"'{LABEL_B}' must contain only ONE question, at the end")
    for m in RELATIVE_TIME.finditer(b):
        probs.append(f"relative time word '{m.group(0)}' in '{LABEL_B}' - give dates from FACTS or none: "
                     f"\"{_sentence(b, m.start())}\"")
    return probs


def join_paragraphs(p: dict) -> str:
    return f"{LABEL_B}: {p['meaning']}\n\n{LABEL_A}: {p['basis']}"


# ------------------------------------------------------------------ template fallback
def template_paragraphs(analysis: dict, language: str = "english") -> dict:
    pl = _plain(analysis)
    lc = lang_code(language)
    loc = (pl.get("i18n") or {}).get(lc) if lc != "en" else None
    if loc and loc.get("paragraph_b"):
        return {"meaning": loc["paragraph_b"], "basis": loc["paragraph_a"]}
    b = pl.get("paragraph_b_hinglish") if language == "hinglish" and pl.get("paragraph_b_hinglish") else pl["paragraph_b"]
    return {"meaning": b, "basis": pl["paragraph_a"]}


def template_text(analysis: dict) -> str:
    """The plain-language layer's own two paragraphs (no model) - shown when the model's wording fails."""
    return join_paragraphs(template_paragraphs(analysis))


# ------------------------------------------------------------------ entry points
@dataclass
class Composed:
    text: str
    source: str                         # "model" | "template"
    guard: dict
    attempts: int
    first_token_seconds: Optional[float]
    seconds: float
    note: str = ""
    rejected: list = field(default_factory=list)     # drafts the guard refused (shown collapsed, for audit)
    paragraphs: dict = field(default_factory=dict)   # {"meaning": B, "basis": A}

    def as_dict(self) -> dict:
        return {"text": self.text, "source": self.source, "guard": self.guard, "attempts": self.attempts,
                "rejected": self.rejected, "paragraphs": self.paragraphs,
                "first_token_seconds": None if self.first_token_seconds is None else round(self.first_token_seconds, 2),
                "seconds": round(self.seconds, 2), "note": self.note}


def compose_stream(llm, analysis: dict, question: str, *, language: str = "english", followup: bool = False,
                   topic: str = "") -> Iterator[dict]:
    """Yields {"type": "delta", "text"} while the model writes, {"type": "retry", "problems"} before the
    second attempt, and finally {"type": "final", "composed": Composed}. Model errors -> template text."""
    facts = facts_for(analysis, language)
    msgs = [{"role": "system", "content": system_prompt(language)},
            {"role": "user", "content": user_prompt(facts, question, followup, topic, language)}]
    t0 = time.monotonic()
    first = None
    all_problems, rejected = [], []
    tpl = template_paragraphs(analysis, language)
    for attempt in (1, 2):
        parts = []
        try:
            for kind, piece in _chunks(llm, msgs, 0.3 if attempt == 1 else 0.6):
                if kind != "content":
                    continue
                if first is None:
                    first = time.monotonic() - t0
                parts.append(piece)
                yield {"type": "delta", "text": piece}
        except LLMError as e:
            yield {"type": "final", "composed": Composed(
                join_paragraphs(tpl), "template", {"passed": False, "problems": [f"model error: {e}"]},
                attempt, first, time.monotonic() - t0, "Wording by the local AI was unavailable — showing the "
                                                       "app's own plain-language text.", paragraphs=tpl)}
            return
        g = (guard(strip_think("".join(parts)), analysis, facts, language) if lang_code(language) == "en" else
             guard_local(strip_think("".join(parts)), analysis, facts, lang_code(language)))
        if g.ok:
            yield {"type": "final", "composed": Composed(g.text, "model", {**g.as_dict(), "earlier_problems": all_problems},
                                                         attempt, first, time.monotonic() - t0, rejected=rejected,
                                                         paragraphs=g.paragraphs)}
            return
        all_problems += [f"attempt {attempt}: {p}" for p in g.problems]
        rejected.append(g.text)
        if attempt == 1:
            yield {"type": "retry", "problems": g.problems}
            msgs = msgs[:2] + [{"role": "assistant", "content": "".join(parts)},
                               {"role": "user", "content": "Your answer broke these rules: " + "; ".join(g.problems)
                                + f". Rewrite BOTH paragraphs, with the labels '{LABEL_A}:' and '{LABEL_B}:', following "
                                  "every rule and using only the FACTS. Change or remove every quoted sentence; keep "
                                  f"the everyday answer phrase in '{LABEL_B}', no astrology words there, no codes in "
                                  "capitals, and only dates that appear in FACTS."}]
    yield {"type": "final", "composed": Composed(
        join_paragraphs(tpl), "template", {"passed": False, "problems": all_problems}, 2, first,
        time.monotonic() - t0, "Wording by the local AI was unavailable (it did not pass the consistency check) — "
                               "showing the app's own plain-language text.", rejected=rejected, paragraphs=tpl)}


def _chunks(llm, msgs, temperature=0.3):
    if hasattr(llm, "stream_chat"):
        yield from llm.stream_chat(msgs, max_tokens=2400, temperature=temperature)
    else:
        r = llm.chat(msgs, max_tokens=2400, temperature=temperature)
        yield "content", r.content


def compose(llm, analysis: dict, question: str, *, language: str = "english", followup: bool = False,
            topic: str = "") -> Composed:
    final = None
    for ev in compose_stream(llm, analysis, question, language=language, followup=followup, topic=topic):
        if ev["type"] == "final":
            final = ev["composed"]
    return final


# ------------------------------------------------------------------ Hindi / Kannada guard (batch 3b)
LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*")


def _rx(alts: str, lang: str) -> re.Pattern:
    """Alternatives that must start a word (Indic letters before them do not count as a match)."""
    script = r"\u0900-\u097F" if lang == "hi" else r"\u0C80-\u0CFF"
    return re.compile(rf"(?<![{script}])(?:{alts})")


def script_share(text: str, lang: str, allow=()) -> float:
    """Share of letters in the language's script (digits, punctuation and allowed Latin words ignored)."""
    from kp_rules.i18n import table
    t = LATIN_WORD.sub(lambda m: "" if m.group(0).lower() in {a.lower() for a in allow} else m.group(0), text)
    script = len(re.findall(table(lang).SCRIPT_RX, t))
    latin = len(re.findall(r"[A-Za-z]", t))
    return script / max(1, script + latin)


def local_shape(b: str, lang: str) -> list:
    from kp_rules.i18n import table
    T = table(lang)
    lo, hi = T.B_RANGE
    lo, hi = int(lo * 0.85), int(hi * 1.12)
    probs = []
    n = len(b.split())
    if not lo <= n <= hi:
        probs.append(f"'{LABEL_B}' has {n} words; write {T.B_RANGE[0]}-{T.B_RANGE[1]} words")
    if not b.rstrip().endswith("?"):
        probs.append(f"'{LABEL_B}' must end with one inviting question")
    elif b.count("?") > 1:
        probs.append(f"'{LABEL_B}' must contain only ONE question, at the end")
    for rx in (re.compile(T.RELATIVE_TIME),
               RELATIVE_TIME):
        for m in rx.finditer(b):
            probs.append(f"relative time word '{m.group(0)}' in '{LABEL_B}'")
    return probs


def local_likelihood(b: str, code: str, lang: str) -> list:
    from kp_rules.i18n import table
    T = table(lang)
    probs = []
    anchor = list(re.finditer(T.ANCHORS[code], b))
    if not anchor:
        probs.append(f"the everyday answer phrase \"{T.VERDICTS[code]}\" is missing from '{LABEL_B}'")
        rest = b
    else:
        if len(anchor) > 1:
            probs.append(f"the answer phrase \"{T.VERDICTS[code]}\" is repeated in '{LABEL_B}' - say it once")
        rest = re.sub(T.ANCHORS[code], " ", b)
    for fam in T.FORBIDDEN_FAMILIES[code]:
        m = _rx(T.FAMILIES[fam], lang).search(rest)
        if m:
            probs.append(f"'{m.group(0)}' ({fam} wording) contradicts \"{T.VERDICTS[code]}\"")
    return probs


def guard_local(text: str, analysis: dict, facts: Optional[dict], lang: str) -> GuardResult:
    """The guard for a Hindi / Kannada draft: script, verdict family, dates, length, one closing question,
    banned words; the same structure as ``guard`` (RULES.md "Batch 3b")."""
    from kp_rules.i18n import parse_dates, table
    T = table(lang)
    facts = facts or facts_for(analysis, {"hi": "hindi", "kn": "kannada"}[lang])
    body = re.sub(r"^#+\s*", "", (text or ""), flags=re.M).strip()
    paras = split_paragraphs(body)
    if paras is None:
        return GuardResult(False, [f"the two labelled paragraphs '{LABEL_A}:' and '{LABEL_B}:' are missing"], body)
    A, B = DASHES.sub("-", paras["basis"]), DASHES.sub("-", paras["meaning"])
    probs = []
    if len(A) < 40 or len(B) < 20:
        probs.append("a paragraph is empty or too short")
    if script_share(B, lang) < 0.97:
        probs.append(f"'{LABEL_B}' must be written in {LANG_NAME[lang]} only (no English words)")
    if script_share(A, lang, T.LATIN_ALLOW + PLANETS) < 0.9:
        probs.append(f"'{LABEL_A}' must be written in {LANG_NAME[lang]}")
    allowed = _allowed_dates(facts)
    months = {d[:7] for d in allowed}
    for a0, b0 in _windows(facts):
        months |= _month_span(a0, b0)
    for found in (parse_dates(A + "\n" + B, lang), extract_dates(A + "\n" + B)):
        for d in sorted(found["full"] - allowed):
            probs.append(f"date {d} is not in the analysis")
        for m in sorted(found["month"] - months):
            probs.append(f"month {m} is not in the analysis")
        for y in sorted(found["year"] - {m[:4] for m in months}):
            probs.append(f"year {y} is not in the analysis")
    for m in _rx(T.JARGON_B, lang).finditer(B):
        probs.append(f"astrology word '{m.group(0)}' in '{LABEL_B}'")
    for m in LATIN_WORD.finditer(B):
        probs.append(f"English word '{m.group(0)}' in '{LABEL_B}'")
    for rx in (_rx(T.FORBIDDEN, lang), FORBIDDEN):
        for m in rx.finditer(A + "\n" + B):
            probs.append(f"forbidden topic '{m.group(0)}'")
    for rx in (_rx(T.CERTAINTY, lang), CERTAINTY):
        for m in rx.finditer(A + "\n" + B):
            probs.append(f"certainty language '{m.group(0)}'")
    if facts.get("postdiction"):
        want = facts["postdiction"].get("result_phrase_to_use", "")
        if want and want not in B:
            probs.append(f"the postdiction phrase \"{want}\" is missing from '{LABEL_B}'")
    elif facts.get("kind") == "event":
        probs += local_likelihood(B, analysis["verdict"]["code"], lang)
    probs += local_shape(B, lang)
    paras = {"meaning": paras["meaning"], "basis": paras["basis"]}
    return GuardResult(not probs, list(dict.fromkeys(probs)), join_paragraphs(paras), paras)


def template_answer(analysis: dict, language: str) -> dict:
    """The app's own Hindi / Kannada wording as a final 'answer' (default for these languages: no model)."""
    tpl = template_paragraphs(analysis, language)
    c = Composed(join_paragraphs(tpl), "template", {"passed": True, "problems": []}, 0, None, 0.0,
                 "The app's own wording in this language (local-AI wording is switched off for Hindi / Kannada in "
                 "Settings).", paragraphs=tpl)
    return c
