"""'Ask next': six follow-up questions after every answer (deterministic, no LLM).

Each follow-up is a display text (English and Hinglish, in the client's own voice) plus a concrete
engine request that the Ask tab runs directly (no re-interpretation by the local AI):

    {"id": "loan_approval", "text": "...", "text_hinglish": "...", "icon": "bank",
     "request": {"topic": "loan_approval", "relation": None, "range_years": 5.0},
     "closing": "...", "closing_hinglish": "..."}

``request["topic"]`` is always an event id from ``events.EVENTS`` or ``general_reading``;
``request["relation"]`` is a key of ``rotation.RELATIONS`` or None (the native). ``closing`` is the
same question in neutral indirect form ("how smoothly a loan could come through"), used by the
plain-language layer to end paragraph B with an inviting question that points at the first chips.

Selection (``ask_next``): the asked event's own list - related questions first after a positive
answer, alternatives first after a negative one - with the asked event removed, sensitive events
(Longevity Threat) only when the sensitive setting is on and Childbirth only when the chart gender
is known. Those two can only take the last places, so the first two (used in the closing question)
never depend on the settings. Questions about a relative stay about that relative when the event
makes sense for them, otherwise they fall back to the native. See RULES.md ("Ask next").
"""
from __future__ import annotations

from typing import Optional

from .events import EVENTS, EVENTS_BY_ID

GENERAL = "general_reading"
COUNT = 6
POSITIVE = ("YES", "CONDITIONAL_LEAN_YES")
NEGATIVE = ("CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE", "NO")

# ------------------------------------------------------------------ question texts
# English: {S} subject ("I" / "my child"), {P} possessive ("my" / "my child's"), {O} object ("me" / "my child").
# Hinglish: {K} dative ("mujhe" / "mere bachche ko"), {F} / {M} feminine / masculine possessive
# ("meri" / "mere bachche ki", "mera" / "mere bachche ka").
# closing: neutral indirect question (no person), English and Hinglish.
Q = {
    "career": ("How bright does {P} career look over the next five years?",
               "{M} career agle paanch saal mein kaisa rahega?",
               "how the career looks over the next five years", "career agle paanch saal mein kaisa rahega", "briefcase"),
    "job_change": ("When is the right time for {O} to change jobs?",
                   "{K} naukri badalne ka sahi samay kab hai?",
                   "when the right time to change jobs comes", "naukri badalne ka sahi samay kab hai", "briefcase"),
    "promotion": ("Is a promotion on the way for {O}?",
                  "Kya {K} promotion milega?",
                  "whether a promotion is on the way", "promotion milega ya nahi", "up"),
    "salary_increase": ("Will {P} salary go up in the next few years?",
                        "Kya {F} salary agle kuch saalon mein badhegi?",
                        "whether the salary goes up in the next few years", "salary badhegi ya nahi", "coins"),
    "job_loss": ("Is {P} job safe in the years ahead?",
                 "Kya {F} naukri aane wale saalon mein surakshit hai?",
                 "how safe the present job is", "naukri kitni surakshit hai", "shield"),
    "government_job": ("Do the stars favour a government job for {O}?",
                       "Kya {K} sarkari naukri milegi?",
                       "whether a government job is favoured", "sarkari naukri milegi ya nahi", "building"),
    "business_start": ("When could {S} start a business?",
                       "{K} apna business shuru karne ka samay kab hai?",
                       "when a business of one's own could start", "apna business kab shuru karna theek rahega", "shop"),
    "marriage": ("When are wedding bells likely for {O}?",
                 "{F} shaadi kab hogi?",
                 "when the wedding is best supported", "shaadi kab hogi", "rings"),
    "divorce": ("Is there a risk of separation in {P} marriage?",
                "Kya {F} shaadi mein alag hone ka khatra hai?",
                "whether there is any risk of separation", "alag hone ka khatra hai ya nahi", "heart"),
    "love_relationship": ("Is love on the horizon for {O}?",
                          "Kya {F} zindagi mein pyaar aane wala hai?",
                          "whether love is on the horizon", "zindagi mein pyaar aayega ya nahi", "heart"),
    "second_marriage": ("Does the chart show a second marriage for {O}?",
                        "Kya {F} doosri shaadi hogi?",
                        "whether a second marriage is shown", "doosri shaadi hogi ya nahi", "rings"),
    "health_good": ("How will {P} health hold up in the years ahead?",
                    "Aane wale saalon mein {F} sehat kaisi rahegi?",
                    "how health holds up in the years ahead", "sehat aage kaisi rahegi", "pulse"),
    "disease": ("Is there a period when {P} health needs extra care?",
                "Kya kisi samay {F} sehat ka khaas dhyan rakhna padega?",
                "when health may need extra care", "sehat ka khaas dhyan kab rakhna hai", "pulse"),
    "surgery": ("Does the chart show an operation for {O}?",
                "Kya {K} operation karwana padega?",
                "whether an operation is shown", "operation dikhta hai ya nahi", "plus"),
    "recovery": ("When could {S} recover fully?",
                 "{K} poori tarah aaram kab milega?",
                 "when a full recovery is best supported", "poori tarah aaram kab milega", "leaf"),
    "longevity_threat": ("Is there a critical health period to watch for {O}?",
                         "Kya {K} sehat ke kisi nazuk samay se savdhaan rehna chahiye?",
                         "whether a critical health period needs watching", "sehat ka koi nazuk samay hai ya nahi",
                         "shield"),
    "wealth": ("Will {P} wealth grow over the next five years?",
               "Kya agle paanch saal mein {M} dhan badhega?",
               "how wealth grows over the next five years", "dhan kitna badhega", "coins"),
    "property_purchase": ("When could {S} buy a home or property?",
                          "{K} ghar ya property kharidne ka samay kab hai?",
                          "when buying a home or property is best supported", "ghar ya property kab kharid sakte hain",
                          "home"),
    "property_sale": ("Will a property sale go through smoothly for {O}?",
                      "Kya {F} property aasani se bik jayegi?",
                      "whether a property sale would go through", "property bechne ka kaam hoga ya nahi", "tag"),
    "loan_approval": ("Will a loan come through easily for {O}?",
                      "Kya {K} loan aasani se milega?",
                      "whether a loan would come through easily", "loan aasani se milega ya nahi", "bank"),
    "vehicle_purchase": ("When could a new vehicle come {P} way?",
                         "{K} nayi gaadi kab milegi?",
                         "when a new vehicle is best supported", "nayi gaadi kab aayegi", "car"),
    "foreign_travel": ("Is a trip abroad on the cards for {O}?",
                       "Kya {F} videsh yatra hogi?",
                       "whether a trip abroad is on the cards", "videsh yatra hogi ya nahi", "plane"),
    "foreign_settlement": ("Could {S} settle abroad?",
                           "Kya {K} videsh mein basne ka mauka milega?",
                           "whether settling abroad is shown", "videsh mein basna dikhta hai ya nahi", "globe"),
    "education": ("How will {P} studies go?",
                  "{F} padhai kaisi rahegi?",
                  "how studies could go", "padhai kaisi rahegi", "book"),
    "exam_pass": ("Will {S} clear the next big exam?",
                  "Kya {K} agli badi pariksha mein safalta milegi?",
                  "whether the next big exam goes well", "agli pariksha mein safalta milegi ya nahi", "cap"),
    "childbirth": ("When could {S} be blessed with a child?",
                   "{K} santan sukh kab milega?",
                   "when the birth of a child is best supported", "santan sukh kab milega", "baby"),
    "legal_victory": ("Will {S} win the court case?",
                      "Kya {K} court case mein jeet milegi?",
                      "whether the court case can be won", "court case mein jeet milegi ya nahi", "scales"),
    "legal_defeat": ("Is there a risk of {O} losing a court case?",
                     "Kya court case mein {K} haar ka khatra hai?",
                     "whether there is a risk of losing the case", "case haarne ka khatra hai ya nahi", "scales"),
    "spiritual_progress": ("Is this a period of inner growth for {O}?",
                           "Kya yeh {K} aadhyatmik unnati ka samay hai?",
                           "whether this is a period of inner growth", "aadhyatmik unnati ka samay hai ya nahi", "lotus"),
    GENERAL: ("What does the chart show for {P} life as a whole?",
              "{F} zindagi ke baare mein chart kya kehta hai?",
              "what the chart shows for life as a whole", "zindagi ke baare mein chart kya kehta hai", "chart"),
}

# who the question is about: English subject / possessive / object, Hinglish dative / fem / masc possessive
SELF_WORDS = {"S": "I", "P": "my", "O": "me", "K": "mujhe", "F": "meri", "M": "mera"}
REL_EN = {"spouse": "my spouse", "mother": "my mother", "father": "my father", "child": "my child",
          "elder_sibling": "my elder brother or sister", "younger_sibling": "my younger brother or sister",
          "second_child": "my second child", "third_child": "my third child", "friend": "my friend",
          "father_in_law": "my father-in-law", "mother_in_law": "my mother-in-law", "grandchild": "my grandchild"}
REL_HI = {"spouse": "mere jeevansathi", "mother": "meri maa", "father": "mere pita", "child": "mere bachche",
          "elder_sibling": "mere bade bhai ya behen", "younger_sibling": "mere chhote bhai ya behen",
          "second_child": "mere doosre bachche", "third_child": "mere teesre bachche", "friend": "mere dost",
          "father_in_law": "mere sasur", "mother_in_law": "meri saas", "grandchild": "mere pote ya poti"}
# relations whose own life areas are asked about; boss / opponent / partner / custom fall back to the native
FAMILY = set(REL_EN)
RELATIONSHIP_EVENTS = {"marriage", "divorce", "love_relationship", "second_marriage"}
NO_RELATIONSHIP_FOR = {"spouse", "mother", "father", "father_in_law", "mother_in_law"}

# ------------------------------------------------------------------ per-event lists: (related, alternatives)
B = {
    "career": (["promotion", "salary_increase", "job_change", "wealth", "business_start", "government_job"],
               ["business_start", "education", "foreign_travel", "wealth", "health_good", "property_purchase"]),
    "job_change": (["salary_increase", "promotion", "career", "foreign_travel", "wealth", "loan_approval"],
                   ["promotion", "salary_increase", "career", "business_start", "education", "health_good"]),
    "promotion": (["salary_increase", "wealth", "job_change", "career", "property_purchase", "vehicle_purchase"],
                  ["job_change", "salary_increase", "career", "business_start", "education", "health_good"]),
    "salary_increase": (["promotion", "wealth", "property_purchase", "vehicle_purchase", "job_change", "loan_approval"],
                        ["job_change", "promotion", "business_start", "wealth", "career", "education"]),
    "job_loss": (["job_change", "career", "salary_increase", "health_good", "wealth", "promotion"],
                 ["promotion", "salary_increase", "career", "wealth", "health_good", "property_purchase"]),
    "government_job": (["exam_pass", "promotion", "salary_increase", "career", "education", "foreign_travel"],
                       ["career", "job_change", "business_start", "exam_pass", "education", "wealth"]),
    "business_start": (["wealth", "loan_approval", "property_purchase", "foreign_travel", "career", "vehicle_purchase"],
                       ["job_change", "promotion", "salary_increase", "career", "wealth", "education"]),
    "marriage": (["childbirth", "property_purchase", "foreign_travel", "wealth", "career", "health_good"],
                 ["love_relationship", "career", "wealth", "foreign_travel", "health_good", "property_purchase"]),
    "divorce": (["health_good", "career", "wealth", "property_purchase", "legal_victory", "foreign_travel"],
                ["career", "health_good", "wealth", "property_purchase", "foreign_travel", "spiritual_progress"]),
    "love_relationship": (["marriage", "career", "foreign_travel", "wealth", "health_good", "property_purchase"],
                          ["career", "education", "foreign_travel", "wealth", "health_good", "marriage"]),
    "second_marriage": (["property_purchase", "health_good", "wealth", "career", "foreign_travel", "childbirth"],
                        ["career", "health_good", "wealth", "property_purchase", "spiritual_progress",
                         "foreign_travel"]),
    "health_good": (["recovery", "career", "wealth", "property_purchase", "foreign_travel", "disease",
                     "longevity_threat"],
                    ["recovery", "disease", "career", "wealth", "spiritual_progress", "foreign_travel",
                     "longevity_threat"]),
    "disease": (["recovery", "surgery", "health_good", "career", "wealth", "spiritual_progress", "longevity_threat"],
                ["health_good", "career", "wealth", "property_purchase", "foreign_travel", "spiritual_progress",
                 "longevity_threat"]),
    "surgery": (["recovery", "health_good", "disease", "career", "wealth", "spiritual_progress", "longevity_threat"],
                ["health_good", "recovery", "career", "wealth", "property_purchase", "foreign_travel",
                 "longevity_threat"]),
    "recovery": (["health_good", "career", "wealth", "foreign_travel", "property_purchase", "spiritual_progress",
                  "longevity_threat"],
                 ["health_good", "disease", "surgery", "spiritual_progress", "career", "wealth", "longevity_threat"]),
    "longevity_threat": (["health_good", "recovery", "disease", "surgery", "spiritual_progress", "wealth"],
                         ["health_good", "recovery", "career", "wealth", "spiritual_progress", "property_purchase"]),
    "wealth": (["property_purchase", "salary_increase", "vehicle_purchase", "business_start", "promotion",
                "loan_approval"],
               ["salary_increase", "job_change", "business_start", "career", "property_purchase", "loan_approval"]),
    "property_purchase": (["loan_approval", "vehicle_purchase", "wealth", "salary_increase", "property_sale",
                           "foreign_settlement"],
                          ["loan_approval", "wealth", "salary_increase", "vehicle_purchase", "career",
                           "property_sale"]),
    "property_sale": (["property_purchase", "wealth", "legal_victory", "loan_approval", "vehicle_purchase",
                       "foreign_settlement"],
                      ["wealth", "property_purchase", "salary_increase", "loan_approval", "career",
                       "vehicle_purchase"]),
    "loan_approval": (["property_purchase", "vehicle_purchase", "business_start", "wealth", "salary_increase",
                       "education"],
                      ["wealth", "salary_increase", "promotion", "business_start", "property_purchase", "career"]),
    "vehicle_purchase": (["loan_approval", "property_purchase", "wealth", "salary_increase", "foreign_travel",
                          "promotion"],
                         ["loan_approval", "wealth", "salary_increase", "property_purchase", "career", "promotion"]),
    "foreign_travel": (["foreign_settlement", "job_change", "education", "career", "wealth", "property_purchase"],
                       ["job_change", "education", "career", "spiritual_progress", "wealth", "foreign_settlement"]),
    "foreign_settlement": (["job_change", "property_purchase", "career", "education", "wealth", "marriage"],
                           ["foreign_travel", "job_change", "career", "property_purchase", "education", "wealth"]),
    "education": (["exam_pass", "career", "foreign_travel", "government_job", "job_change", "foreign_settlement"],
                  ["exam_pass", "career", "government_job", "business_start", "foreign_travel", "health_good"]),
    "exam_pass": (["education", "government_job", "career", "foreign_travel", "job_change", "foreign_settlement"],
                  ["education", "career", "government_job", "business_start", "foreign_travel", "health_good"]),
    "childbirth": (["health_good", "property_purchase", "wealth", "education", "career", "marriage"],
                   ["health_good", "spiritual_progress", "property_purchase", "career", "wealth", "foreign_travel"]),
    "legal_victory": (["property_purchase", "wealth", "loan_approval", "legal_defeat", "career", "health_good"],
                      ["wealth", "career", "health_good", "property_sale", "loan_approval", "spiritual_progress"]),
    "legal_defeat": (["legal_victory", "wealth", "career", "health_good", "property_purchase", "loan_approval"],
                     ["legal_victory", "wealth", "career", "health_good", "property_purchase", "spiritual_progress"]),
    "spiritual_progress": (["health_good", "foreign_travel", "education", "career", "wealth", "property_purchase"],
                           ["health_good", "career", "education", "foreign_travel", "wealth", "property_purchase"]),
    GENERAL: (["career", "marriage", "wealth", "health_good", "property_purchase", "foreign_travel", "childbirth"],
              ["career", "marriage", "wealth", "health_good", "property_purchase", "foreign_travel", "childbirth"]),
}
# after a horary answer or a postdiction: the event's own list, related first, with this extra lead
FILLER = ["career", "wealth", "health_good", "property_purchase", "foreign_travel", "education", "promotion",
          "vehicle_purchase", "spiritual_progress", GENERAL]


# ------------------------------------------------------------------ life stage (batch 2, RULES.md B2-A1..A3)
# Presentation only: which suggestions fit the client's age at the anchor date. Never touches a verdict, and
# never applies to a question about a relative (their age is not known) or to the topic actually asked.
AGE_BANDS = [
    # (upper age, exclusive), name, dropped (clearly ill-fitting), moved to the end, added as fill (in order)
    (14, "child", {"marriage", "divorce", "love_relationship", "second_marriage", "childbirth", "job_change",
                   "promotion", "salary_increase", "job_loss", "government_job", "business_start", "property_purchase",
                   "property_sale", "loan_approval", "vehicle_purchase", "foreign_settlement", "wealth", "career",
                   "legal_victory", "legal_defeat", "longevity_threat"},
     set(), ["education", "exam_pass", "health_good", "recovery", "foreign_travel", "spiritual_progress", GENERAL]),
    (22, "young", {"divorce", "second_marriage", "childbirth", "job_loss", "property_sale", "loan_approval",
                   "longevity_threat"},
     set(), ["education", "exam_pass", "career", "government_job", "job_change", "foreign_travel", GENERAL]),
    (45, "adult", set(), {"spiritual_progress"}, [GENERAL]),
    (60, "middle", {"exam_pass", "childbirth"}, {"education", "love_relationship", "marriage"},
     ["health_good", "wealth", "property_purchase", GENERAL]),
    (999, "senior", {"marriage", "love_relationship", "childbirth", "education", "exam_pass", "government_job",
                     "promotion", "job_change", "salary_increase"},
     {"career", "business_start", "second_marriage"},
     ["health_good", "recovery", "wealth", "property_purchase", "spiritual_progress", "foreign_travel",
      "vehicle_purchase", GENERAL]),
]


def age_on(birth_iso: Optional[str], on) -> Optional[float]:
    """Age in calendar years (365.2425 days) on a date; None without a birth date."""
    from datetime import date as _date
    if not birth_iso:
        return None
    b = _date.fromisoformat(str(birth_iso)[:10])
    return round((on - b).days / 365.2425, 2)


def band_of(age: Optional[float]):
    if age is None or age < 0:
        return None
    return next(b for b in AGE_BANDS if age < b[0])


def age_filter(topics: list, age: Optional[float]) -> list:
    """Drop the band's ill-fitting topics, move its less relevant ones to the end and add its fill topics."""
    band = band_of(age)
    if band is None:
        return list(topics)
    _, _, drop, late, fill = band
    keep = [t for t in dict.fromkeys(list(topics) + fill) if t not in drop]
    return [t for t in keep if t not in late] + [t for t in keep if t in late]


def _fill(tpl: str, rel: Optional[str], hinglish: bool) -> str:
    if rel is None:
        w = SELF_WORDS
    else:
        en, hi = REL_EN[rel], REL_HI[rel]
        w = {"S": en, "P": f"{en}'s", "O": en, "K": f"{hi} ko", "F": f"{hi} ki", "M": f"{hi} ka"}
    out = tpl.format(**w)
    return out[:1].upper() + out[1:]


def local_text(topic: str, relation: Optional[str], lang: str) -> tuple:
    """(question, closing phrase) in Hindi / Kannada from kp_rules/i18n/hi.py, kn.py (batch 3b)."""
    from .i18n import table
    T = table(lang)
    q, closing = T.Q[topic]
    if relation is None:
        w = dict(T.SELF_WORDS)
    elif lang == "hi":
        w = {k: v.format(r=T.REL_STEM[relation]) for k, v in T.REL_WORDS.items()}
    else:
        g, d = T.REL_STEM[relation]
        w = {"G": g, "D": d}
    return q.format(**w), closing


def entry(topic: str, relation: Optional[str] = None) -> dict:
    en, hi, cl_en, cl_hi, icon = Q[topic]
    loc = {}
    for lang in ("hi", "kn"):
        try:
            t, c = local_text(topic, relation, lang)
            loc[lang] = {"text": t, "closing": c}
        except (KeyError, AttributeError):                # missing entry -> English is shown
            pass
    return {"id": topic + (f"@{relation}" if relation else ""), "text": _fill(en, relation, False),
            "text_hinglish": _fill(hi, relation, True), "icon": icon,
            "request": {"topic": topic, "relation": relation, "range_years": 5.0},
            "closing": cl_en, "closing_hinglish": cl_hi, "i18n": loc}


def _allowed(topic: str, relation: Optional[str], allow_sensitive: bool, gender_known: bool) -> bool:
    if topic == GENERAL:
        return True
    ev = EVENTS_BY_ID[topic]
    if ev.sensitive and not allow_sensitive:
        return False
    if topic == "childbirth" and (relation is not None or not gender_known):
        return False
    if relation in NO_RELATIONSHIP_FOR and topic in RELATIONSHIP_EVENTS:
        return False
    return True


def _late_only(topic: str) -> bool:
    """Entries that depend on settings / chart data may only fill the last places (never the first two)."""
    return topic == "childbirth" or (topic in EVENTS_BY_ID and EVENTS_BY_ID[topic].sensitive)


def ask_next(topic: str, code: Optional[str] = None, *, relation: Optional[str] = None, kind: str = "event",
             allow_sensitive: bool = False, gender_known: bool = False, age: Optional[float] = None) -> list[dict]:
    """Exactly six follow-ups for an answer about `topic` (event id, 'general_reading' or 'custom').
    kind: 'event' | 'horary' | 'postdiction' | 'reading'. code: the verdict class (None for a reading)."""
    rel = relation if relation in FAMILY else None
    related, alts = B.get(topic, (FILLER, FILLER))
    order = alts + related if code in NEGATIVE and kind == "event" else related + alts
    if kind == "postdiction":                     # a past event checked -> look ahead at related matters
        order = related + alts
    order = order + FILLER
    if age is not None and rel is None:            # life stage (B2-A2): the native only
        order = age_filter(order, age)
    # candidate (topic, relation) pairs: the relative first where it makes sense, then the native
    cands = []
    for t in order:
        if rel is not None:
            cands.append((t, rel))
        cands.append((t, None))
    if rel is not None:                          # about a relative: the relative's questions lead
        cands = [c for c in cands if c[1] == rel] + [c for c in cands if c[1] is None]
    out, seen = [], set()
    late = []
    for t, r in cands:
        if t == topic:
            continue                              # never the event just asked
        if not _allowed(t, r, allow_sensitive, gender_known) or (t, r) in seen:
            continue
        seen.add((t, r))
        (late if _late_only(t) else out).append((t, r))
    base = out[:COUNT]
    # settings-dependent entries replace the last places only (positions 5 and 6)
    for i, x in enumerate(late[:2]):
        base[COUNT - 1 - i] = x
    return [entry(t, r) for t, r in base]


def ask_next_for(analysis: dict, *, allow_sensitive: bool = False, gender_known: bool = False,
                 age: Optional[float] = None) -> list[dict]:
    """Follow-ups for one engine result (event analysis or general reading). age: the client's age at the anchor
    date (default: the analysis's own ``age_for_followups``)."""
    if age is None:
        age = analysis.get("age_for_followups")
    if analysis.get("kind") == "general_reading":
        rot = analysis.get("rotation_detail") or {}
        return ask_next(GENERAL, None, relation=rot.get("relation"), kind="reading",
                        allow_sensitive=allow_sensitive, gender_known=gender_known, age=age)
    e = analysis.get("event") or {}
    lock = analysis.get("input_lock") or {}
    rot = lock.get("rotation_detail") or {}
    kind = ("postdiction" if analysis.get("postdiction") else
            "horary" if str(lock.get("chart_type", "")).startswith("Horary") else "event")
    topic = e.get("event_id") or "custom"
    return ask_next(topic, (analysis.get("verdict") or {}).get("code"), relation=rot.get("relation"), kind=kind,
                    allow_sensitive=allow_sensitive, gender_known=gender_known, age=age)


def all_topics() -> list[str]:
    return [e.id for e in EVENTS] + [GENERAL, "custom"]
