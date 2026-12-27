"""Typed question -> structured intents (JSON-schema-constrained model output, validated in code).

The model only (1) picks the closest defined event for each thing asked about, (2) copies the
time words and (3) restates the question. Dates are resolved in code (dates.resolve_time), the
8A grouping / cusp comes from kp_rules.resolve, and nothing about the client except the question
text is sent (no name, no birth data, no notes).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

import kp_rules as rules
from kp_rules.common import ordinal

from .client import ChatResult, LLMError
from .dates import TimeRange, default_range, parse_event_date, resolve_time

GENERAL = "general_reading"
EXPLAIN = "explain_previous"
UNSUPPORTED = "unsupported"
SPECIAL = (GENERAL, EXPLAIN, UNSUPPORTED)
MAX_INTENTS = 4
INTERPRET_EFFORT = "low"          # reasoning effort for routing (see README: measured low vs medium)
CUSTOM_HINT = ("This question is outside the app's defined event list (protocol table 8A), so the rules "
               "cannot judge it and no grouping will be invented. If you want to examine it anyway, use the "
               "Predictions tab → Category \"Custom event\" to choose a cusp and Team A / Team B houses "
               "yourself, or pick one of the defined topics.")
THIRD_PARTY_HINT = ("This question is about another person whose relation is not in the app's fixed list, so the "
                    "chart cannot be rotated automatically. Use Predictions → \"Question is about\" → Custom house, "
                    "or add that person as a client (with their own birth data) and ask there.")
SELF = "self"
OTHER = "other_unlisted"
RELATION_HINTS = ("spouse = wife / husband / pati / patni; child = son / daughter / beta / beti / first child; "
                  "second_child / third_child only when the person says second / third child; mother = maa / mummy; "
                  "father = papa / pita; elder_sibling = elder brother or sister / bhaiya / didi; younger_sibling = "
                  "younger brother or sister / chhota bhai / chhoti behen; boss = boss / manager / employer; "
                  "opponent = rival / competitor / the other party in a dispute; business_partner; friend; "
                  "father_in_law = sasur; mother_in_law = saas; grandchild = pota / poti / nati / natin")


def relation_ids() -> list[str]:
    return list(rules.RELATIONS)


def relation_label(rel: Optional[str]) -> str:
    if not rel or rel == SELF:
        return ""
    return rules.RELATIONS[rel][1] if rel in rules.RELATIONS else rel
HINGLISH_GLOSSARY = ("shaadi / vivah / byah = marriage; naukri = job; tarakki / promotion = promotion; "
                     "tankhwah / salary badhna = salary increase; videsh / bahar jaana = foreign travel; "
                     "videsh mein basna / PR / settle abroad = foreign settlement; ghar / makaan / flat / zameen "
                     "kharidna = property purchase; gaadi = vehicle; bachcha / santan / baby = childbirth; "
                     "sehat / tabiyat = health; bimari = illness; operation = surgery; karz / loan = loan; "
                     "case / mukadma / court = legal; padhai / exam = education / exam; dhan / paisa = wealth; "
                     "talak = divorce; pyaar / love = love relationship; kaam / career = career; "
                     "business / vyapar shuru = business start; kab = when; kya = whether.")


class InterpretError(LLMError):
    pass


@dataclass
class Intent:
    topic: str                       # event id | general_reading | explain_previous | unsupported
    mapping_note: str = ""
    subject_phrase: str = ""
    time_phrase: str = ""
    cusp_override: Optional[int] = None
    cusp_option: Optional[int] = None
    gender: Optional[str] = None
    about_other_person: bool = False
    relation: Optional[str] = None   # key of kp_rules.RELATIONS (house decided in code), None = the native
    rotation_house: Optional[int] = None   # only for a user-chosen custom house (never from the model)
    happened_on: str = ""            # postdiction: the date words copied by the model
    event_date: Optional[date] = None      # ... parsed in code
    event_date_precision: str = "day"
    time: Optional[TimeRange] = None
    time_note: str = ""
    message: str = ""                # for unsupported / problems
    label: str = ""

    def as_dict(self) -> dict:
        rel_house = rules.RELATIONS[self.relation][0] if self.relation in rules.RELATIONS else self.rotation_house
        return {"topic": self.topic, "label": self.label, "mapping_note": self.mapping_note,
                "subject_phrase": self.subject_phrase, "time_phrase": self.time_phrase,
                "cusp_override": self.cusp_override, "cusp_option": self.cusp_option, "gender": self.gender,
                "about_other_person": self.about_other_person, "relation": self.relation,
                "relation_label": relation_label(self.relation) if self.relation != "custom" else
                (f"Person judged from house {self.rotation_house}" if self.rotation_house else ""),
                "rotation_house": rel_house, "happened_on": self.happened_on,
                "event_date": self.event_date.isoformat() if self.event_date else None,
                "event_date_precision": self.event_date_precision if self.event_date else None,
                "time": self.time.as_dict() if self.time else None, "time_note": self.time_note,
                "message": self.message}


@dataclass
class Interpretation:
    status: str                      # "ok" | "needs_topic"
    intents: list = field(default_factory=list)
    understood_as: str = ""
    language: str = "english"
    attempts: int = 0
    problems: list = field(default_factory=list)
    seconds: float = 0.0
    message: str = ""

    def as_dict(self) -> dict:
        return {"status": self.status, "intents": [i.as_dict() for i in self.intents],
                "understood_as": self.understood_as, "language": self.language, "attempts": self.attempts,
                "problems": self.problems, "seconds": round(self.seconds, 2), "message": self.message}


# ------------------------------------------------------------------ prompt + schema
def event_ids(allow_sensitive: bool = False) -> list[str]:
    return [e.id for e in rules.EVENTS if allow_sensitive or not e.sensitive]


def schema(allow_sensitive: bool = False) -> dict:
    topics = event_ids(allow_sensitive) + list(SPECIAL)
    intent = {"type": "object", "additionalProperties": False,
              "required": ["topic", "subject_phrase", "mapping_note", "time_phrase", "cusp_override",
                           "cusp_option", "gender_hint", "about_other_person", "relation", "happened_on"],
              "properties": {
                  "topic": {"type": "string", "enum": topics},
                  "subject_phrase": {"type": "string"},
                  "mapping_note": {"type": "string"},
                  "time_phrase": {"type": "string"},
                  "cusp_override": {"type": "integer", "minimum": 0, "maximum": 12},
                  "cusp_option": {"type": "integer", "minimum": 0, "maximum": 12},
                  "gender_hint": {"type": "string", "enum": ["female", "male", "unknown"]},
                  "about_other_person": {"type": "boolean"},
                  "relation": {"type": "string", "enum": [SELF] + relation_ids() + [OTHER]},
                  "happened_on": {"type": "string"}}}
    return {"type": "object", "additionalProperties": False,
            "required": ["intents", "understood_as", "language"],
            "properties": {"intents": {"type": "array", "minItems": 1, "maxItems": MAX_INTENTS, "items": intent},
                           "understood_as": {"type": "string"},
                           "language": {"type": "string", "enum": ["english", "hinglish", "hindi", "kannada", "other"]}}}


def event_lines(allow_sensitive: bool = False) -> str:
    out = []
    for e in rules.EVENTS:
        if e.sensitive and not allow_sensitive:
            continue
        row = rules.ROWS[e.rows[0]]
        opts = row.cusp_options
        s = f"- {e.id}: {e.label}"
        if e.definition:
            s += f" — IS: {e.definition}; NOT: {e.not_event}"
        if len(opts) > 1:
            s += " — cusp_option: " + " or ".join(f"{c}" + (f" ({n})" if n else "") for c, n in opts)
        out.append(s)
    return "\n".join(out)


def system_prompt(allow_sensitive: bool = False) -> str:
    return f"""You route a client's question in a KP astrology app to topics. You never predict or judge anything.

TOPICS (event id: label — what IS the event; what is NOT the event):
{event_lines(allow_sensitive)}
- {GENERAL}: an overview of life in general / "tell me about my chart / my future" with no specific event.
- {EXPLAIN}: a follow-up about the analysis already on screen that names no new event ("why?", "explain that", "what about the timing?", "how sure is this?", "kyun?", "kab tak?"). When previous topics are listed and the question is such a follow-up, use {EXPLAIN} — never repeat the previous topic id. Without previous topics, never use it.
- {UNSUPPORTED}: anything that has no reasonably close topic above.

RULES
1. One intent per distinct event asked about ("court case and loan" = two intents). At most {MAX_INTENTS}.
2. Map each to the CLOSEST defined topic and say so in mapping_note, e.g. "'shaadi' -> Marriage (legal/ceremonial union)". If the question is advisory ("should I buy a house") map to the event itself (Property Purchase) and note that the app judges whether/when the event is indicated, not what the person should do.
3. Never invent a topic. Lottery, gambling, betting, speculation, share trading, lost objects, pets, politics, weather etc. are {UNSUPPORTED}. Wealth Gain is measurable net-worth increase, not lottery or speculation.
4. "How is my health" = health_good. Illness/disease questions = disease. Job/career in general = career.
5. Whose event is it? about_other_person = true when the event happens to someone else ("my son's government job", "my wife's health", "will my father recover"); then set relation to that person's relation from this list: {', '.join(relation_ids())}; if the relation is not in the list, relation = "{OTHER}". The topic is still the event itself (my son's government job -> topic government_job, relation child). Questions about one's own marriage or one's own children being born are about the person asking: about_other_person = false, relation = "{SELF}". Never give a house number for a relation — the app counts houses itself.
   Relation words: {RELATION_HINTS}.
6. time_phrase: copy the exact time words from the question ("next 2 years", "in 2027", "by March", "agle saal"), else "". Do not convert or calculate dates.
7. cusp_override: a house/cusp number only if the person explicitly names one ("judge from the 11th cusp"), else 0. cusp_option: only for rows that list options (e.g. higher education = 9), else 0.
8. gender_hint: only if the person states their own gender; else "unknown".
9. understood_as: one short sentence restating the question in plain English, without names.
10. language: "hinglish" if the question is Hindi/Hinglish in Roman script, "hindi" if it is written in Devanagari, "kannada" if it is written in Kannada script, "english" if English. Questions in Devanagari or Kannada script are mapped exactly like English ones (Hindi: शादी/विवाह = marriage, नौकरी = job, घर/मकान = property, संतान = childbirth, विदेश = foreign travel, स्वास्थ्य/सेहत = health, पढ़ाई = education, धन/पैसा = wealth; Kannada: ಮದುವೆ = marriage, ಕೆಲಸ/ಉದ್ಯೋಗ = job, ಮನೆ/ಆಸ್ತಿ = property, ಮಕ್ಕಳು/ಸಂತಾನ = childbirth, ಆರೋಗ್ಯ = health, ವಿದೇಶ = foreign travel, ವಿದ್ಯಾಭ್ಯಾಸ = education, ಹಣ = wealth; ಯಾವಾಗ / कब = when). understood_as is always in English.
11. happened_on: only when the person says the event ALREADY happened and asks whether the chart shows / confirms it ("I got married on 12 May 2001 — does my chart show it?", "my father had surgery in March 2015, is it visible in the chart?"), copy the date words exactly ("12 May 2001", "March 2015", "2010"); the topic is the event that happened. Otherwise "". Never calculate or reformat the date.
Hinglish words: {HINGLISH_GLOSSARY}"""


def user_prompt(question: str, today: date, previous_topics: list[str]) -> str:
    prev = ", ".join(_label(t) for t in previous_topics) if previous_topics else "none"
    return (f"Question: {question.strip()}\n\n"
            f"Context only — topics of the analysis currently on screen: {prev}. Use {EXPLAIN} only if the "
            f"question is a follow-up naming no event; if it names any event, map that event even when it "
            f"differs from the screen.\nToday is {today.isoformat()}.")


# ------------------------------------------------------------------ validation
def parse_and_validate(text: str, allow_sensitive: bool = False) -> dict:
    """Strict check of the model's JSON; raises InterpretError with a reason."""
    try:
        d = json.loads(text)
    except (ValueError, TypeError):
        raise InterpretError("output is not valid JSON")
    if not isinstance(d, dict):
        raise InterpretError("top level is not an object")
    req = {"intents", "understood_as", "language"}
    if set(d) != req:
        raise InterpretError(f"top-level keys must be exactly {sorted(req)}")
    if not isinstance(d["understood_as"], str) or d["language"] not in ("english", "hinglish", "hindi", "kannada",
                                                                        "other"):
        raise InterpretError("understood_as / language invalid")
    ints = d["intents"]
    if not isinstance(ints, list) or not 1 <= len(ints) <= MAX_INTENTS:
        raise InterpretError(f"intents must be a list of 1-{MAX_INTENTS}")
    topics = set(event_ids(allow_sensitive)) | set(SPECIAL)
    keys = {"topic", "subject_phrase", "mapping_note", "time_phrase", "cusp_override", "cusp_option",
            "gender_hint", "about_other_person", "relation", "happened_on"}
    rels = {SELF, OTHER} | set(relation_ids())
    for i, x in enumerate(ints):
        if not isinstance(x, dict) or set(x) != keys:
            raise InterpretError(f"intent {i}: keys must be exactly {sorted(keys)}")
        if x["topic"] not in topics:
            raise InterpretError(f"intent {i}: unknown topic {x['topic']!r}")
        for k in ("subject_phrase", "mapping_note", "time_phrase", "happened_on"):
            if not isinstance(x[k], str) or len(x[k]) > 400:
                raise InterpretError(f"intent {i}: {k} must be a short string")
        for k in ("cusp_override", "cusp_option"):
            if isinstance(x[k], bool) or not isinstance(x[k], int) or not 0 <= x[k] <= 12:
                raise InterpretError(f"intent {i}: {k} must be an integer 0-12")
        if x["gender_hint"] not in ("female", "male", "unknown"):
            raise InterpretError(f"intent {i}: gender_hint invalid")
        if not isinstance(x["about_other_person"], bool):
            raise InterpretError(f"intent {i}: about_other_person must be boolean")
        if x["relation"] not in rels:
            raise InterpretError(f"intent {i}: relation must be one of the listed relations")
    return d


def _label(topic: str) -> str:
    if "@" in topic:
        t, rel = topic.split("@", 1)
        return f"{_label(t)} ({relation_label(rel) or rel})"
    if topic == GENERAL:
        return "General life reading"
    if topic == EXPLAIN:
        return "Follow-up on the analysis on screen"
    if topic == UNSUPPORTED:
        return "Not a defined event"
    e = rules.EVENTS_BY_ID.get(topic)
    return e.label if e else topic


def build_intents(d: dict, question: str, today: date, previous_topics: list[str]) -> list[Intent]:
    out, seen = [], set()
    single = len(d["intents"]) == 1
    for x in d["intents"]:
        it = Intent(topic=x["topic"], mapping_note=x["mapping_note"].strip(), subject_phrase=x["subject_phrase"].strip(),
                    time_phrase=x["time_phrase"].strip(), cusp_override=x["cusp_override"] or None,
                    cusp_option=x["cusp_option"] or None,
                    gender=None if x["gender_hint"] == "unknown" else x["gender_hint"],
                    about_other_person=x["about_other_person"])
        rel = x["relation"]
        if it.topic == EXPLAIN and not previous_topics:
            it.topic, it.message = UNSUPPORTED, "There is no analysis on screen to explain yet — ask about an event first."
        if it.topic not in (UNSUPPORTED, EXPLAIN):
            if rel in rules.RELATIONS:
                # third-party question: rotate the chart; the house comes from the code table (R1/L13)
                it.relation, it.about_other_person = rel, True
                it.mapping_note = (it.mapping_note + f"; about the {relation_label(rel).lower()} → chart rotated "
                                   f"({ordinal(rules.RELATIONS[rel][0])} house as 1st)").lstrip("; ")
            elif it.about_other_person or rel == OTHER:
                it.message, it.topic = THIRD_PARTY_HINT, UNSUPPORTED
        if it.topic == UNSUPPORTED and not it.message:
            it.message = CUSTOM_HINT
        if it.topic in rules.EVENTS_BY_ID:
            row = rules.ROWS[rules.EVENTS_BY_ID[it.topic].rows[0]]
            opts = [c for c, _ in row.cusp_options]
            if it.cusp_option is not None and (len(opts) < 2 or it.cusp_option not in opts):
                it.cusp_option = None                       # not a listed option -> 8A default
        else:
            it.cusp_override = it.cusp_option = None
        # postdiction: the event date is parsed in code; the analysis runs blind from that date
        it.happened_on = x["happened_on"].strip()
        if it.happened_on and it.topic in rules.EVENTS_BY_ID:
            ed = parse_event_date(it.happened_on, today)
            if ed is None:
                it.topic, it.message = UNSUPPORTED, (
                    f"This looks like a verification of a past event, but the date '{it.happened_on}' could not be "
                    f"read as a past date. Give it like '12 May 2001', 'May 2001' or '2001' (dd/mm/yyyy is "
                    f"ambiguous), or use Predictions → Postdiction.")
            else:
                it.event_date, it.event_date_precision = ed
                from kp_rules.common import add_years
                it.time = TimeRange(ed[0], 1.0, add_years(ed[0], 1.0), "postdiction: analysed from the event date",
                                    it.happened_on)
                it.mapping_note = (it.mapping_note + f"; verification of a past event on {ed[0].isoformat()}"
                                   + (f" ({ed[1]} precision)" if ed[1] != "day" else "")).lstrip("; ")
                it.label = _label(topic_key(it.topic, it.relation)) + " — postdiction"
                key = (it.topic, it.relation, "post", ed[0])
                if key not in seen:
                    seen.add(key)
                    out.append(it)
                continue
        # time: resolve in code from the copied phrase; backstop = the whole question (single intent only)
        tr = None
        for cand in (it.time_phrase, it.subject_phrase, question if single else ""):
            tr = resolve_time(cand, today) if cand else None
            if tr is not None:
                break
        if tr is None:
            if it.time_phrase:
                it.time_note = f"Could not turn '{it.time_phrase}' into dates (or it is in the past); default used."
            elif topic_key(it.topic, it.relation) in previous_topics:
                # same event as on screen and no new time words -> a follow-up on that analysis
                it.topic, it.mapping_note = EXPLAIN, f"follow-up on the {_label(it.topic)} analysis on screen"
            tr = default_range(today)
        it.time = tr
        it.label = _label(topic_key(it.topic, it.relation))
        key = (it.topic, it.relation, it.cusp_override, it.cusp_option, tr.anchor, tr.range_years)
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


# ------------------------------------------------------------------ entry point
def interpret(llm, question: str, *, today: date, previous_topics: Optional[list[str]] = None,
              allow_sensitive: bool = False) -> Interpretation:
    """Ask the model, validate strictly; on invalid output retry once, then 'needs_topic'.
    LLMUnavailable / LLMResponseError from the client propagate to the caller."""
    previous_topics = previous_topics or []
    msgs = [{"role": "system", "content": system_prompt(allow_sensitive)},
            {"role": "user", "content": user_prompt(question, today, previous_topics)}]
    fmt = {"type": "json_schema", "json_schema": {"name": "kp_question_intents", "strict": True,
                                                  "schema": schema(allow_sensitive)}}
    problems, seconds = [], 0.0
    for attempt in (1, 2):
        res: ChatResult = llm.chat(msgs, max_tokens=3000, temperature=0, response_format=fmt,
                                   reasoning_effort=INTERPRET_EFFORT)
        seconds += res.seconds
        try:
            d = parse_and_validate(res.content, allow_sensitive)
        except InterpretError as e:
            problems.append(f"attempt {attempt}: {e}")
            msgs = msgs[:2] + [{"role": "assistant", "content": (res.content or "")[:2000]},
                               {"role": "user", "content": f"That output was invalid ({e}). Reply again with only "
                                                           f"the JSON object matching the schema."}]
            continue
        intents = build_intents(d, question, today, previous_topics)
        lang = d["language"] if d["language"] in ("english", "hinglish", "hindi", "kannada") else "english"
        from kp_rules.i18n import script_of
        sc = script_of(question)                    # the script typed decides between Hindi and Kannada
        if sc:
            lang = {"hi": "hindi", "kn": "kannada"}[sc]
        elif lang in ("hindi", "kannada"):
            lang = "english"
        return Interpretation("ok", intents, d["understood_as"].strip(), lang, attempt, problems, seconds)
    return Interpretation("needs_topic", [], "", "english", 2, problems, seconds,
                          "The local AI could not understand this question reliably. Please pick the topic "
                          "yourself (below or in the Predictions tab).")


def manual_intents(items: list[dict], today: date) -> list[Intent]:
    """Intents chosen by the user (correction / topic picker) - no model involved."""
    from kp_rules.common import add_years
    out = []
    for x in items[:MAX_INTENTS]:
        topic = x.get("topic")
        if topic not in rules.EVENTS_BY_ID and topic not in (GENERAL, EXPLAIN):
            raise InterpretError(f"unknown topic {topic!r}")
        anchor = date.fromisoformat(x["anchor_date"]) if x.get("anchor_date") else today
        years = float(x.get("range_years") or 5.0)
        if not 0 < years <= 30:
            raise InterpretError("range must be between 0 and 30 years")
        tr = TimeRange(anchor, years, add_years(anchor, years), "chosen by you", "")
        rel, house = x.get("relation") or None, x.get("rotation_house") or None
        if rel in (SELF, ""):
            rel = None
        if rel is not None and rel not in rules.RELATIONS and rel != "custom":
            raise InterpretError(f"unknown relation {rel!r}")
        if rel == "custom" and not (house and 1 <= int(house) <= 12):
            raise InterpretError("a custom relation needs a house 1-12")
        ed = date.fromisoformat(x["event_date"]) if x.get("event_date") else None
        if ed is not None:
            tr = TimeRange(ed, 1.0, add_years(ed, 1.0), "postdiction: analysed from the event date", "")
        out.append(Intent(topic=topic, mapping_note="chosen by you", cusp_override=x.get("cusp_override") or None,
                          event_date=ed, event_date_precision=x.get("event_date_precision") or "day",
                          cusp_option=x.get("cusp_option") or None, gender=x.get("gender") or None, time=tr,
                          label=_label(topic) + (f" ({relation_label(rel)})" if rel in rules.RELATIONS else
                                                 f" (person judged from house {house})" if rel == "custom" else ""),
                          relation=rel, about_other_person=rel is not None,
                          rotation_house=int(house) if rel == "custom" else None))
    return out


def topic_key(topic: str, relation: Optional[str] = None) -> str:
    """'marriage' for the native, 'marriage@spouse' for a rotated question (follow-up matching)."""
    return f"{topic}@{relation}" if relation else topic
