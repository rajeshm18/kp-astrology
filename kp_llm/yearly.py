"""Optional local-AI polishing of the yearly booklet's monthly paragraphs (batch 2).

The model may only re-word a template paragraph that kp_rules.yearly already produced. Each draft passes the
existing deterministic checks of compose.py (dates must be in the facts, no astrology words, no planet names or
house numbers, no remedies, no certainty words, no relative-time words, no rule codes); a failing draft gets
one retry with the problems quoted, then the template stays. Nothing about the person is sent - only the
month's template paragraph and its dates.
"""
from __future__ import annotations

import re
from typing import Optional

from kp_rules.plain import RELATIVE_TIME

from .client import LLMError, strip_think
from .compose import (CAPS_CODES, CERTAINTY, DASHES, FORBIDDEN, JARGON_B, RULE_CODES, _month_span, extract_dates,
                      mentioned_planets)

SYSTEM = ("You polish one paragraph of a client's yearly astrology booklet. Rewrite the paragraph in warm, plain, "
          "flowing English for the client, keeping every fact exactly: the month, the life areas, every date range "
          "and how supportive each period is. Do not add facts, predictions, promises, remedies, planets, house "
          "numbers or astrology words, and do not use words such as 'soon' or 'definitely'. Do not ask questions. "
          "Reply with the paragraph only, 40 to 140 words.")
WORDS = (35, 150)


def month_facts(m: dict) -> dict:
    dates = set()
    months = {m["first"][:7]}
    for w in m["windows"]:
        dates |= {w["start"], w["end"]}
        months |= _month_span(w["start"], w["end"])
    return {"month": m["first"][:7], "dates": sorted(dates), "months": sorted(months)}


def check(text: str, m: dict) -> list:
    """Problems with a polished paragraph (empty list = accepted)."""
    t = DASHES.sub("-", (text or "").strip())
    probs = []
    n = len(t.split())
    if not WORDS[0] <= n <= WORDS[1]:
        probs.append(f"the paragraph has {n} words; write {WORDS[0] + 5}-{WORDS[1] - 10}")
    f = month_facts(m)
    found = extract_dates(t)
    allowed_full = set(f["dates"])
    for d in sorted(found["full"] - allowed_full):
        probs.append(f"date {d} is not in the paragraph's facts")
    for mm in sorted(found["month"] - set(f["months"])):
        probs.append(f"month {mm} is not in the paragraph's facts")
    for md in sorted(found["day"] - {d[5:] for d in allowed_full}):
        probs.append(f"date {md} is not in the paragraph's facts")
    for y in sorted(found["year"] - {x[:4] for x in f["months"]}):
        probs.append(f"year {y} is not in the paragraph's facts")
    if found["ambiguous"]:
        probs.append("ambiguous date format")
    name = m["name"].split()[0]
    if name.lower() not in t.lower():
        probs.append(f"the month name '{name}' is missing")
    for rx, what in ((JARGON_B, "astrology word"), (RULE_CODES, "rule wording"), (CAPS_CODES, "code in capitals"),
                     (FORBIDDEN, "forbidden topic"), (RELATIVE_TIME, "relative time word")):
        for x in rx.finditer(t):
            probs.append(f"{what} '{x.group(0)}'")
    for x in CERTAINTY.finditer(t):
        before = t[max(0, x.start() - 14):x.start()].lower()
        if not re.search(r"\b(not|no|never|cannot|can't)\s+(?:be\s+|a\s+)?$", before):
            probs.append(f"certainty word '{x.group(0)}'")
    for p in sorted(mentioned_planets(t)):
        probs.append(f"planet name '{p}'")
    if "?" in t:
        probs.append("no questions in a monthly paragraph")
    return list(dict.fromkeys(probs))


def polish_month(llm, m: dict) -> dict:
    """{'text', 'source': 'model'|'template', 'problems'}; the template stays on any failure."""
    tpl = m["paragraph"]
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Paragraph for {m['name']}:\n{tpl}"}]
    problems_all = []
    for attempt in (1, 2):
        try:
            r = llm.chat(msgs, max_tokens=600, temperature=0.3 if attempt == 1 else 0.5)
        except LLMError as e:
            return {"text": tpl, "source": "template", "problems": [f"model error: {e}"]}
        text = re.sub(r"\*\*|__|^#+\s*", "", strip_think(r.content or "")).strip()
        probs = check(text, m)
        if not probs:
            return {"text": text, "source": "model", "problems": problems_all}
        problems_all += [f"attempt {attempt}: {p}" for p in probs]
        msgs = msgs[:2] + [{"role": "assistant", "content": text},
                           {"role": "user", "content": "That breaks these rules: " + "; ".join(probs)
                            + ". Rewrite it, keeping every fact and date exactly as in the original paragraph."}]
    return {"text": tpl, "source": "template", "problems": problems_all}


def polish(llm, data: dict, progress=None) -> dict:
    """Polish every month in place (paragraph_source = model | template)."""
    for i, m in enumerate(data["months"]):
        if progress:
            progress(i / 12, f"Local AI wording: {m['name']}")
        r = polish_month(llm, m)
        m["paragraph_template"] = m["paragraph"]
        m["paragraph"], m["paragraph_source"], m["paragraph_problems"] = r["text"], r["source"], r["problems"]
    return data
