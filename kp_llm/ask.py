"""One "Ask" turn: question -> intents -> rule-engine analyses -> worded answers, as a stream of events.

Web-free: the caller supplies ``analyze(intent) -> (analysis, text)`` (the rule engine on the
client's chart). Event types, in order:
  {"type": "stage", "stage": "interpreting" | "analysing" | "wording"}
  {"type": "understood", ...}                 intents + analyses + "ask_next" follow-ups per analysed item
  {"type": "delta", "index", "text"}          model wording as it streams (provisional until "answer")
  {"type": "retry", "index", "problems"}      guard rejected attempt 1; UI clears the provisional text
  {"type": "answer", "index", ...}            final text (model or template), guard result, latency
  {"type": "needs_topic", "message"}          the question could not be interpreted -> topic picker
  {"type": "done", "seconds"}
"""
from __future__ import annotations

import time
from datetime import date
from typing import Callable, Iterator, Optional

import kp_rules as rules
from kp_rules.followups import ask_next_for

from .compose import compose_stream
from kp_rules.i18n import script_of

from .client import LLMError
from .compose import lang_code, template_answer
from .interpret import EXPLAIN, GENERAL, UNSUPPORTED, Intent, interpret, manual_intents, topic_key
from .keywords import keyword_intents, keyword_topics

MAX_FOLLOWUP = 4


def _item(index: int, it: Intent, kind: str, analysis=None, text=None, message="", followup=False) -> dict:
    return {"index": index, "kind": kind, "intent": it.as_dict(), "analysis": analysis, "text": text,
            "message": message, "followup": followup}


def ask_events(llm, question: str, *, today: date, analyze: Callable[[Intent], tuple],
               previous: Optional[list[dict]] = None, override: Optional[list[dict]] = None,
               language: str = "english", allow_sensitive: bool = False,
               gender_known: bool = False, indic_wording: bool = False) -> Iterator[dict]:
    t0 = time.monotonic()
    previous = previous or []
    prev_topics = [topic_key(p.get("topic"), p.get("relation")) for p in previous if p.get("topic")]
    yield {"type": "stage", "stage": "interpreting"}
    if override:
        intents = manual_intents(override, today)
        understood, interp_info, lang = "Topic(s) chosen by you.", {"status": "manual", "seconds": 0}, "english"
    else:
        try:
            res = interpret(llm, question, today=today, previous_topics=prev_topics, allow_sensitive=allow_sensitive)
        except LLMError:
            if not (script_of(question) and keyword_topics(question)):
                raise
            res = None
        mapped_nothing = res is not None and res.status == "ok" and res.intents and \
            all(it.topic == UNSUPPORTED for it in res.intents)
        if mapped_nothing and script_of(question) and keyword_intents(question, today, allow_sensitive):
            res = None                                 # the model found no topic in a Hindi / Kannada question:
        if res is None or res.status != "ok":          # the topic words decide instead

            kw = keyword_intents(question, today, allow_sensitive) if script_of(question) else []
            if not kw:
                if res is None:                        # the model failed and no allowed topic matched a keyword
                    raise LLMError("the local AI did not answer and no topic word was recognised")
                yield {"type": "needs_topic", "message": res.message, "interpretation": res.as_dict()}
                yield {"type": "done", "seconds": round(time.monotonic() - t0, 2)}
                return
            info = res.as_dict() if res else {"status": "no_topic_from_model" if mapped_nothing else "model_error"}
            info["fallback"] = "keywords"
            intents, interp_info = kw, info
            understood = "Matched by keywords: " + ", ".join(it.label for it in kw)
            lang = {"hi": "hindi", "kn": "kannada"}[script_of(question)]
        else:
            intents, understood, interp_info, lang = res.intents, res.understood_as, res.as_dict(), res.language
    if language == "auto":
        language = lang if not override else ({"hi": "hindi", "kn": "kannada"}.get(script_of(question) or "", "english"))

    def follow(a):
        return ask_next_for(a, allow_sensitive=allow_sensitive, gender_known=gender_known)

    yield {"type": "stage", "stage": "analysing"}
    items = []
    for it in intents:
        if it.topic == UNSUPPORTED:
            items.append(_item(len(items), it, "unsupported", message=it.message))
        elif it.topic == EXPLAIN:
            prev_int = manual_intents([p for p in previous if p.get("topic") in rules.EVENTS_BY_ID
                                       or p.get("topic") == GENERAL][:MAX_FOLLOWUP], today)
            if not prev_int:
                items.append(_item(len(items), it, "unsupported",
                                   message="There is no analysis on screen to explain yet — ask about an event first."))
            for p in prev_int:
                try:
                    a, txt = analyze(p)
                except rules.EventError as e:
                    items.append(_item(len(items), p, "error", message=str(e), followup=True))
                    continue
                p.mapping_note = f"follow-up on: {p.label}"
                p.time.description = "same range as the analysis on screen"
                items.append(_item(len(items), p, "reading" if p.topic == GENERAL else "event", a, txt,
                                   followup=True))
                items[-1]["ask_next"] = follow(a)
        else:
            try:
                a, txt = analyze(it)
            except rules.EventError as e:
                items.append(_item(len(items), it, "error", message=str(e)))
                continue
            items.append(_item(len(items), it, "reading" if it.topic == GENERAL else "event", a, txt))
            items[-1]["ask_next"] = follow(a)
    lc = lang_code(language)
    yield {"type": "understood", "understood_as": understood, "interpretation": interp_info, "language": language,
           "lang": lc, "items": items}

    yield {"type": "stage", "stage": "wording"}
    for item in items:
        if not item["analysis"]:
            continue
        topic = item["intent"]["label"] if sum(1 for x in items if x["analysis"]) > 1 else ""
        if lc != "en" and not indic_wording:          # Hindi / Kannada: the app's own templates (default)
            yield {"type": "answer", "index": item["index"], "lang": lc,
                   **template_answer(item["analysis"], language).as_dict()}
            continue
        for ev in compose_stream(llm, item["analysis"], question, language=language, followup=item["followup"],
                                 topic=topic):
            if ev["type"] == "final":
                yield {"type": "answer", "index": item["index"], "lang": lc, **ev["composed"].as_dict()}
            else:
                yield {**ev, "index": item["index"]}
    yield {"type": "done", "seconds": round(time.monotonic() - t0, 2)}


def ask_collect(llm, question: str, **kw) -> dict:
    """Non-streaming form: the same events folded into one JSON result."""
    out = {"status": "ok", "understood_as": "", "items": [], "seconds": None}
    for ev in ask_events(llm, question, **kw):
        t = ev["type"]
        if t == "needs_topic":
            out.update(status="needs_topic", message=ev["message"], interpretation=ev["interpretation"])
        elif t == "understood":
            out.update(understood_as=ev["understood_as"], interpretation=ev["interpretation"],
                       language=ev["language"], items=ev["items"])
        elif t == "answer":
            out["items"][ev["index"]]["answer"] = {k: v for k, v in ev.items() if k not in ("type", "index")}
        elif t == "done":
            out["seconds"] = ev["seconds"]
    return out
