"""Plain-language layer (deterministic, no LLM): what an analysis means, in words a client understands.

Two paragraphs for every answer:
  * Paragraph A - "Astrological basis": how KP reaches the answer for this chart, in readable
    astrological prose (cusp, sub lord, star lord, houses with their meanings, dasha periods), with no
    rule numbers, scores or verdict codes.
  * Paragraph B - "What this means for you": the answer to the question in everyday words, with no
    astrological terms at all: how likely, when (natural dates), what kind of difficulty, which life
    themes help or work against it, how firm the reading is, and the closing guidance sentence.

Everything here is a fixed rendering of fields the rule engine already computed; nothing is
re-decided. The tables (verdict phrases, house meanings, flag / confidence / timing wordings) are
logged in RULES.md ("Plain-language layer").
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from . import followups as FU
from .common import ordinal

GUIDANCE = ("This is astrological guidance, not a certainty — please use it alongside your own judgment and "
            "professional advice.")

# ------------------------------------------------------------------ verdict classes
# code -> (everyday phrase shown large, technical label shown small, sentence ending used in paragraph B)
VERDICTS = {
    "YES": ("Clearly indicated", "YES", "is clearly indicated"),
    "CONDITIONAL_LEAN_YES": ("Likely, with some conditions", "CONDITIONAL — leaning YES",
                             "looks likely, with some conditions"),
    "CONDITIONAL_BALANCED": ("Could go either way", "CONDITIONAL — balanced",
                             "could go either way — the signs for and against are nearly equal"),
    "CONDITIONAL_LEAN_NO": ("Unlikely at present", "CONDITIONAL — leaning NO", "looks unlikely at present"),
    "CONDITIONAL_NEGATIVE": ("Very unlikely", "CONDITIONAL — negative (faint possibility)", "looks very unlikely"),
    "NO": ("Not indicated", "NO", "is not indicated"),
}
# the same classes in Hinglish (only the local-AI wording uses these; the screen always shows English)
VERDICTS_HINGLISH = {
    "YES": "saaf taur par dikhta hai",
    "CONDITIONAL_LEAN_YES": "sambhavna achhi hai, kuch shartein ke saath",
    "CONDITIONAL_BALANCED": "abhi kuch tay nahi, barabar ka mamla",
    "CONDITIONAL_LEAN_NO": "abhi sambhavna kam hai",
    "CONDITIONAL_NEGATIVE": "bahut kam sambhavna",
    "NO": "chart mein yeh nahi dikhta",
}
LIKELIHOOD = {
    "YES": "The signs in the chart point clearly in its favour.",
    "CONDITIONAL_LEAN_YES": ("The supporting signs are stronger than the opposing ones, so it is more likely than not, "
                             "though it may need patience or come with conditions."),
    "CONDITIONAL_BALANCED": ("The factors for and against are evenly matched, so the chart gives no clear answer "
                             "either way at present."),
    "CONDITIONAL_LEAN_NO": ("The factors against it are stronger than those in its favour, so it is not likely in "
                            "the present circumstances."),
    "CONDITIONAL_NEGATIVE": ("The chart points against it and leaves only a faint possibility, so it is wiser not "
                             "to plan around it."),
    "NO": "The chart does not support it, so it is best not to plan around it.",
}
LIKELIHOOD_HI = {
    "YES": "Chart ke sanket saaf taur par iske paksh mein hain.",
    "CONDITIONAL_LEAN_YES": ("Paksh ke sanket virodh se zyada mazboot hain, isliye iski sambhavna achhi hai, lekin "
                             "thoda dhairya ya kuch shartein lag sakti hain."),
    "CONDITIONAL_BALANCED": "Paksh aur virodh ke sanket barabar hain, isliye abhi chart koi saaf jawab nahi deta.",
    "CONDITIONAL_LEAN_NO": "Virodh ke sanket paksh se zyada mazboot hain, isliye abhi ki paristhiti mein sambhavna kam hai.",
    "CONDITIONAL_NEGATIVE": ("Chart iske khilaaf hai aur bahut kam sambhavna chhodta hai, isliye iske bharose plan na "
                             "karna behtar hai."),
    "NO": "Chart isko support nahi karta, isliye iske bharose plan na karna hi theek hai.",
}
TIMING_STRENGTH_HI = {"STRONG": "iske liye mazboot samay", "MODERATE": "kaafi sahayak samay",
                      "WEAK": "kamzor, taiyaari ka samay", "BLOCKED": "khilaaf jaane wala samay"}
QUALITY_HI = {"smooth": "Ek baar baat aage badhe to kaam aasani se hona chahiye.",
              "obstructed": "Nateeje aadhe, der se ya rukawaton ke baad aa sakte hain.",
              "mixed": "Raste mein kuch deri ya aadhe nateeje mil sakte hain.", "neutral": ""}
QUALITY_IF_HI = {"smooth": "Agar yeh hota hai, to kaam aasani se hona chahiye.",
                 "obstructed": "Agar yeh hota hai, to nateeje aadhe, der se ya rukawaton ke baad aa sakte hain.",
                 "mixed": "Agar yeh hota hai, to raste mein kuch deri ya aadhe nateeje mil sakte hain.", "neutral": ""}
FLAGS_HI = {
    "retrograde": "Kaam mein andaaze se zyada samay lag sakta hai ya doosri koshish karni pad sakti hai.",
    "retrograde_horary": "Yeh maamla lagbhag {d} tak ruka hua hai; usse pehle koi bada faisla expect na karein.",
    "punarphoo": "Baat final hone se pehle baar-baar taalna ya baat banna-bigadna dekhne ko mil sakta hai.",
    "barren": "Is maamle mein kuch kathinai ya deri aa sakti hai, lekin yeh inkaar nahi hai.",
    "badhaka": "Achanak aayi rukawaton mein dhairya rakhna padega.",
    "node_agency": "Kuch mile-jule, anpredictable prabhav bhi kaam kar rahe hain.",
    "moon_connect": "Shayad yeh sawaal abhi aapke mann ka sabse zaroori sawaal nahi hai, isliye jawab ko dhyan se lein.",
}
CONFIDENCE_HI = {"HIGH": "Sanket saaf aur ek jaise hain.",
                 "MODERATE": "Sanket kaafi saaf hain, par kuch shartein ke saath.",
                 "LOW": "Sanket mile-jule hain, isliye ise ek andaaza maaniye."}
WHO_HI = {
    "spouse": "aapke jeevansathi", "mother": "aapki maa", "father": "aapke pita", "child": "aapke bachche",
    "elder_sibling": "aapke bade bhai ya behen", "younger_sibling": "aapke chhote bhai ya behen", "boss": "aapke boss",
    "opponent": "aapke virodhi", "second_child": "aapke doosre bachche", "third_child": "aapke teesre bachche",
    "business_partner": "aapke business partner", "friend": "aapke dost", "father_in_law": "aapke sasur",
    "mother_in_law": "aapki saas", "grandchild": "aapke pote ya poti",
    "custom": "jis vyakti ke baare mein sawaal hai",
}
# horary 9.1A block (timing held up) and postdiction results
BLOCKED_PHRASE = "On hold for now"
POSTDICTION = {
    "MATCH": ("Confirmed by the chart",
              "the periods running at that time strongly support this kind of event, so the chart and the event "
              "agree."),
    "PARTIAL MATCH": ("Partly confirmed by the chart",
                      "some of the right signs were active at that time, but not all of them, so the agreement is "
                      "only partial."),
    "MISMATCH": ("Not confirmed by the chart",
                 "the periods running at that time do not support this kind of event. This can happen when the "
                 "recorded birth time is slightly off, when the event belongs to a different area of life in the "
                 "chart, or simply because the rules do not capture every case."),
}
CONFIDENCE = {
    "HIGH": "The indications are clear and consistent.",
    "MODERATE": "The indications are fairly clear, but not without qualification.",
    "LOW": "The indications are mixed, so treat this reading as tentative.",
}
TIMING_STRENGTH = {
    "STRONG": "a strong period for it",
    "MODERATE": "a reasonably supportive period",
    "WEAK": "a weak, preparatory period",
    "BLOCKED": "a period that works against it",
}
TIMING_STRENGTH_ASTRO = {
    "STRONG": ("all three lords connect to the supporting houses, including the house of the matter itself, which "
               "makes this a strong period"),
    "MODERATE": ("the antara lord and at least one of the higher lords connect to the supporting houses, which makes "
                 "this a reasonably supportive period"),
    "WEAK": "the connection to the supporting houses is weak",
    "BLOCKED": "the antara lord leans to the opposing houses",
}
# sub-lord quality (promise.decide "quality") -> (paragraph B, paragraph A)
QUALITY = {
    "smooth": ("Once things begin to move, they should go fairly smoothly.",
               "so the result should come smoothly"),
    "obstructed": ("Expect results to come partly, late or only after some obstacles.",
                   "so the result tends to come late, partly or after obstacles"),
    "mixed": ("There may be some delays or partial results along the way.",
              "so some delay or a partial result is to be expected"),
    "neutral": ("", "so it does not change the quality of the result much"),
}
QUALITY_IF = {
    "smooth": "If it does come about, it should go fairly smoothly.",
    "obstructed": "If it does come about, expect it to come partly, late or only after some obstacles.",
    "mixed": "If it does come about, there may be some delays or partial results.",
    "neutral": "",
}
# special checks (flag raised) -> (paragraph B, paragraph A); {p} = planet, {d} = date
FLAGS = {
    "retrograde": ("Things may take longer than expected or need a second attempt.",
                   "The star lord {p} is retrograde, which brings delay (but not denial)."),
    "retrograde_horary": ("The matter is on hold until about {d}; nothing decisive should be expected before then.",
                          "Because the star lord {p} is retrograde at the moment of the question, the matter is held "
                          "up until it turns direct around {d}; no period before that is counted."),
    "punarphoo": ("Expect repeated postponements or on-off talks before things finally settle.",
                  "Saturn and the Moon are linked here (Punarphoo), the classic sign of on-off delays before a "
                  "matter is finalised."),
    "barren": ("There may be some difficulty or delay here, though this is not a refusal in itself.",
               "{p} occupies a barren sign, which points to difficulty rather than denial."),
    "badhaka": ("Unexpected obstacles may need patience.",
                "{p} also signifies the badhaka (obstruction) house, the {h}, which adds obstacles."),
    "node_agency": ("Some mixed, hard-to-predict influences are also at work.",
                    "The node's agents pull in different directions, which adds some unpredictability."),
    "moon_connect": ("The question may not be the most pressing matter on your mind right now, so treat the answer "
                     "with care.",
                     "The Moon at the moment of the question does not connect to the houses of the matter, so the "
                     "query itself is weakly placed."),
}

# ------------------------------------------------------------------ house meanings (event context)
HOUSE_GENERIC = {
    1: "yourself and your own efforts", 2: "money and family", 3: "initiative, communication and short journeys",
    4: "home, property and peace of mind", 5: "romance, children and creativity", 6: "work, service and competition",
    7: "partners and dealings with others", 8: "obstacles and sudden changes", 9: "good fortune and long journeys",
    10: "career and status", 11: "gains and the fulfilment of wishes", 12: "expenses, losses and distant places",
}
HOUSE_CONTEXT = {
    "career": {1: "your own independent streak", 2: "income",
               3: "change and new agreements", 4: "a pause in position", 5: "a break from employment",
               6: "employment and success over competitors", 7: "business dealings and partnerships",
               8: "obstacles and setbacks at work", 9: "luck and support from seniors",
               10: "status and professional recognition", 11: "gains and fulfilment of ambitions",
               12: "losses or leaving a post"},
    "relationship": {1: "independence and self-focus", 2: "family and its growth", 4: "home life", 5: "romance",
                     6: "disagreements and distance from a partner", 7: "the partner and the partnership",
                     8: "obstacles and upheavals", 9: "blessings and good fortune",
                     10: "duties that pull away from the wish", 11: "fulfilment of desire and friendship",
                     12: "withdrawal and loss"},
    "health": {1: "the body's own vitality", 2: "family support", 5: "relief from illness", 6: "illness",
               8: "chronic or serious trouble", 9: "protection and good fortune", 11: "cure and relief",
               12: "hospital stays and confinement"},
    "longevity": {1: "the body's vitality", 2: "a critical period for health", 3: "the strength of life",
                  7: "a critical period for health", 8: "length of life", 12: "the end of a cycle"},
    "money": {1: "your own efforts", 2: "savings and money in hand", 5: "speculative losses",
              6: "earnings from service", 8: "sudden loss or debt", 10: "earnings from work", 11: "gains",
              12: "expenses"},
    "property": {3: "transfer or sale", 4: "property, home and vehicles", 5: "loss of ownership",
                 10: "pressures that pull away from home", 11: "fulfilment of the wish", 12: "investment and outlay"},
    "travel": {1: "staying in your own place", 3: "journeys and movement", 4: "home and roots",
               9: "long-distance journeys", 11: "ties and gains at home", 12: "foreign lands"},
    "education": {3: "a break in studies", 4: "study and basic education", 8: "obstacles in studies",
                  9: "higher learning", 11: "success", 12: "interruption and wasted effort"},
    "children": {2: "family growth", 4: "obstacles to the wish", 5: "children", 8: "complications",
                 10: "obstacles to the wish", 11: "fulfilment of desire", 12: "loss and confinement"},
    "legal": {1: "your own strength", 2: "financial resources", 3: "effort and documents",
              6: "victory over opponents", 7: "the opponent", 8: "trouble and loss", 10: "the favour of authority",
              11: "success", 12: "loss"},
    "loan": {2: "finances", 5: "cancellation", 6: "borrowing", 8: "hurdles", 11: "fulfilment of the need",
             12: "loss"},
    "spiritual": {5: "devotion", 9: "spiritual guidance", 12: "liberation and retreat"},
}
EVENT_CONTEXT = {
    "career": "career", "job_change": "career", "promotion": "career", "government_job": "career",
    "job_loss": "career", "business_start": "career", "salary_increase": "money", "wealth": "money",
    "marriage": "relationship", "divorce": "relationship", "love_relationship": "relationship",
    "second_marriage": "relationship", "health_good": "health", "disease": "health", "surgery": "health",
    "recovery": "health", "longevity_threat": "longevity", "property_purchase": "property",
    "property_sale": "property", "vehicle_purchase": "property", "foreign_travel": "travel",
    "foreign_settlement": "travel", "education": "education", "exam_pass": "education",
    "childbirth": "children", "childbirth_female": "children", "childbirth_male": "children",
    "legal_victory": "legal", "legal_defeat": "legal", "loan_approval": "loan", "spiritual_progress": "spiritual",
}
EVENT_NOUN = {
    "career": "career progress", "job_change": "a change of job", "promotion": "a promotion",
    "salary_increase": "a salary rise", "job_loss": "losing the job", "government_job": "a government job",
    "business_start": "starting a business", "marriage": "marriage", "divorce": "a divorce or separation",
    "love_relationship": "a love relationship", "second_marriage": "a second marriage",
    "health_good": "good health", "disease": "an illness", "surgery": "surgery", "recovery": "recovery",
    "longevity_threat": "a serious threat to life", "wealth": "a gain in wealth",
    "property_purchase": "buying property", "property_sale": "selling property",
    "loan_approval": "getting a loan approved", "foreign_travel": "travel abroad",
    "foreign_settlement": "settling abroad", "education": "success in studies", "exam_pass": "passing the exam",
    "childbirth": "the birth of a child", "childbirth_female": "children", "childbirth_male": "children",
    "legal_victory": "winning the legal case", "legal_defeat": "losing the legal case",
    "vehicle_purchase": "buying a vehicle", "spiritual_progress": "spiritual progress",
}
WHO = {
    "spouse": "your spouse", "mother": "your mother", "father": "your father", "child": "your child",
    "elder_sibling": "your elder brother or sister", "younger_sibling": "your younger brother or sister",
    "boss": "your boss", "opponent": "your opponent", "second_child": "your second child",
    "third_child": "your third child", "business_partner": "your business partner", "friend": "your friend",
    "father_in_law": "your father-in-law", "mother_in_law": "your mother-in-law", "grandchild": "your grandchild",
    "custom": "the person this question is about",
}
AREA_WORDS = {"Favorable": "supportive", "Mixed": "mixed", "Unfavorable": "difficult"}
READING_NOUN = {"health_good": "health", "wealth": "money and income", "education": "studies",
                "property_purchase": "property", "childbirth_female": "children", "marriage": "marriage",
                "foreign_travel": "travel abroad", "career": "career", "foreign_settlement": "settling abroad"}

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


# ------------------------------------------------------------------ small helpers
def _date(iso: str) -> date:
    return date.fromisoformat(str(iso)[:10])


def nat_date(iso: str) -> str:
    """'2027-04-13...' -> '13 April 2027'."""
    d = _date(iso)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def _part(d: date) -> str:
    m = MONTHS[d.month - 1]
    return f"early {m}" if d.day <= 10 else f"mid-{m}" if d.day <= 20 else f"late {m}"


def nat_range(a_iso: str, b_iso: str) -> str:
    """A window in natural words: exact dates for short windows, early/mid/late month for longer ones,
    e.g. 'between mid-April and early June 2027' or 'from 13 May to 30 May 2029'."""
    a, b = _date(a_iso), _date(b_iso)
    if (b - a).days <= 45:
        if a.year == b.year:
            if a == b:
                return f"on {a.day} {MONTHS[a.month - 1]} {a.year}"
            return f"from {a.day} {MONTHS[a.month - 1]} to {b.day} {MONTHS[b.month - 1]} {b.year}"
        return f"from {nat_date(a_iso)} to {nat_date(b_iso)}"
    if a.year == b.year:
        if a.month == b.month:
            return f"during {MONTHS[a.month - 1]} {a.year}"
        return f"between {_part(a)} and {_part(b)} {b.year}"
    return f"between {_part(a)} {a.year} and {_part(b)} {b.year}"


def nat_range_hi(a_iso: str, b_iso: str) -> str:
    """nat_range in Hinglish word order: 'mid-December 2029 se early May 2030 ke beech'."""
    w = nat_range(a_iso, b_iso)
    if w.startswith("between "):
        x, y = w[8:].split(" and ", 1)
        return f"{x} se {y} ke beech"
    if w.startswith("from "):
        x, y = w[5:].split(" to ", 1)
        return f"{x} se {y} tak"
    if w.startswith("during "):
        return f"{w[7:]} mein"
    return f"{w[3:]} ko" if w.startswith("on ") else w


def _join(xs: list) -> str:
    xs = [x for x in xs if x]
    if not xs:
        return ""
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def meaning(house: int, ctx: Optional[str]) -> str:
    """Everyday meaning of a house in an event context. ctx 'career|3p' = a question about someone else
    (chart rotation): 'your own ...' becomes 'their own ...'."""
    base, _, third = (ctx or "").partition("|")
    m = HOUSE_CONTEXT.get(base, {}).get(house) or HOUSE_GENERIC[house]
    if third:
        m = m.replace("your own", "their own").replace("yourself", "themselves")
    return m


def houses_words(hs, ctx, numbers: bool = True) -> str:
    """'houses 2 (family and its growth), 7 (the partner) and 11 (...)' or, without numbers, the themes."""
    hs = list(dict.fromkeys(hs))
    if not hs:
        return ""
    if not numbers:
        return _join(list(dict.fromkeys(meaning(h, ctx) for h in hs)))
    parts = [f"{h} ({meaning(h, ctx)})" for h in hs]
    return ("house " if len(hs) == 1 else "houses ") + _join(parts)


def quality_key(q: str) -> str:
    q = q or ""
    if q.startswith("smooth"):
        return "smooth"
    if q.startswith("delayed"):
        return "obstructed"
    if q.startswith("mixed"):
        return "mixed"
    return "neutral"


def context_of(event: dict) -> Optional[str]:
    return EVENT_CONTEXT.get(event.get("event_id") or "") or EVENT_CONTEXT.get(event.get("row_id") or "")


def noun_of(event: dict) -> str:
    if event.get("custom"):
        return (event.get("label") or "this event").strip()
    return EVENT_NOUN.get(event.get("event_id") or "", (event.get("label") or "this event").lower())


def who_of(rotation: Optional[dict]) -> Optional[str]:
    if not rotation:
        return None
    return WHO.get(rotation.get("relation") or "", "the person this question is about")


def _nums(hs) -> str:
    hs = list(dict.fromkeys(hs))
    return ("house " if len(hs) == 1 else "houses ") + _join([str(h) for h in hs])


def _themed(hs, ctx) -> str:
    """'11 (fulfilment of the wish) and 12 (investment and outlay)'"""
    return _join([f"{h} ({meaning(h, ctx)})" for h in dict.fromkeys(hs)])


def _verb(hs, one: str, many: str) -> str:
    return one if len(list(dict.fromkeys(hs))) == 1 else many


def _effect(level: dict, ctx) -> str:
    """'houses 1, 2, 5 and 12; of these, 12 (foreign lands) supports the matter and none works against it'
    (paragraph A). Only the houses that bear on the matter are explained."""
    f, u, hs = level["favorable"], level["unfavorable"], level["houses"]
    if not hs:
        return "no houses at all"
    base = _nums(hs)
    fw = f"{_themed(f, ctx)} {_verb(f, 'supports', 'support')} the matter" if f else ""
    uw = f"{_themed(u, ctx)} {_verb(u, 'works', 'work')} against it" if u else ""
    if f and u:
        return f"{base}; of these, {fw}, while {uw}"
    if f:
        if len(set(f)) == len(set(hs)):
            return f"{base} — {_themed(f, ctx)}, all of which support the matter"
        return f"{base}; of these, {fw} and none works against it"
    if u:
        if len(set(u)) == len(set(hs)):
            return f"{base} — {_themed(u, ctx)}, all of which work against it"
        return f"{base}; of these, {uw} and none supports it"
    return f"{base}, none of which bears directly on this matter"


def _lords_words(rows, fav, unfav, ctx) -> str:
    """D-B-A lords with the supporting / opposing houses each signifies; repeated lords are named once."""
    names = {"D": "mahadasha", "B": "bhukti", "A": "antara"}
    groups = {}
    for r in rows:
        groups.setdefault(r["planet"], {"levels": [], "houses": r["houses"]})["levels"].append(names[r["level"]])
    parts = []
    for p, g in groups.items():
        fh = [h for h in g["houses"] if h in fav]
        uh = [h for h in g["houses"] if h in unfav]
        who = p if len(g["levels"]) == 1 else (f"{p} (lord of all three levels)" if len(g["levels"]) == 3
                                               else f"{p} (lord of the {_join(g['levels'])})")
        s_ = f"{who} signifies " + (_themed(fh, ctx) if fh else "none of the supporting houses")
        if uh:
            s_ += f" but also {_themed(uh, ctx)} against it"
        parts.append(s_)
    return "; ".join(parts)


def _themes_sentence(words: list) -> tuple:
    w = list(dict.fromkeys(words))
    return _join(w), len(w)


def _how_it_adds_up(v: dict, levels: dict) -> str:
    code, star = v["code"], levels["STAR-LORD"]["state"]
    if code == "YES":
        return "Because the star lord connects only to supporting houses, KP reads this as a clear promise."
    if code == "NO":
        return "Because the star lord connects only to opposing houses, KP reads the matter as not promised."
    if code == "CONDITIONAL_NEGATIVE":
        return ("The star lord connects only to opposing houses, which goes against the matter; only the fully "
                "supportive sub lord leaves a faint opening.")
    side = {"CONDITIONAL_LEAN_YES": "the supporting houses clearly outweigh the opposing ones, so the promise is "
                                    "there but conditional",
            "CONDITIONAL_BALANCED": "support and opposition come out about even, so the promise is uncertain",
            "CONDITIONAL_LEAN_NO": "the opposing houses clearly outweigh the supporting ones, so the promise is "
                                   "weak"}[code]
    if v.get("sub_adjusted"):
        return ("The star lord supports the matter, but the sub lord connects only to opposing houses; weighing all "
                f"three levels, {side}.")
    if v.get("contradiction_5a4"):
        return ("The star lord and the cusp's sub lord itself pull in opposite directions; weighing all three "
                f"levels, {side}.")
    if star == "neutral":
        return ("The star lord does not connect to the houses that decide this matter, so the other two levels "
                f"decide it: {side}.")
    return f"The star lord's houses are mixed; weighing all three levels, {side}."


def merged_refined(ref: list) -> list:
    """Kept Sookshma stretches inside the primary window, with back-to-back ones joined: [(start, end)]."""
    out = []
    for r in ref:
        if out and out[-1][1][:10] == r["window_start"][:10]:
            out[-1] = (out[-1][0], r["window_end"])
        else:
            out.append((r["window_start"], r["window_end"]))
    return out


def _primary_lords(p: dict) -> str:
    d, b, a = p["lords"]
    return f"{d} mahadasha, {b} bhukti and {a} antara"


# ------------------------------------------------------------------ paragraph B: the client-facing arc
# (1) the answer in warm words, (2) when, (3) what to watch (engine's unfavourable factors only),
# (4) what to do meanwhile (sensible, from the supportive themes), (5) one inviting question that points at
# the first "Ask next" follow-ups. 120-180 words. See RULES.md "PL8-PL12".
B_MIN, B_MAX = 120, 180
RELATIVE_TIME = re.compile(r"\b(soon|sooner|shortly|any day now|in the near future|before long|imminent(?:ly)?|"
                           r"right away|jaldi|turant|bahut jald)\b", re.I)
CTX_INDEX = {"career": 0, "relationship": 1, "health": 2, "longevity": 2, "money": 1, "property": 0, "travel": 2,
             "education": 1, "children": 0, "legal": 2, "loan": 1, "spiritual": 0}
# context -> (meanwhile tip, caution when something works against it) in English and Hinglish
TIPS = {
    "career": ("keep sharpening your skills and stay in touch with people who know your work",
               "so weigh any offer carefully before you commit",
               "apni skills nikhaarte rahiye aur apne kaam ko jaanne walon se sampark banaye rakhiye",
               "isliye koi bhi offer sweekar karne se pehle achhi tarah sochiye"),
    "relationship": ("stay open to introductions through family and friends, and give conversations time",
                     "so give important conversations time instead of forcing a decision",
                     "parivaar aur doston ke zariye aane wale rishton ke liye khule rahiye aur baatcheet ko samay dijiye",
                     "isliye zaroori baaton mein jaldbaazi mein faisla na kijiye"),
    "health": ("keep regular check-ups, rest well and follow your doctor's advice",
               "so do not ignore small warning signs",
               "niyamit check-up karwaiye, aaram kijiye aur doctor ki salah maaniye",
               "isliye chhote sanketon ko bhi nazarandaaz na kijiye"),
    "money": ("keep your savings, accounts and paperwork in good order",
              "so avoid risky commitments",
              "apni bachat, hisaab aur kaagzaat theek rakhiye",
              "isliye jokhim bhare vaadon se bachiye"),
    "property": ("get the money side and the paperwork ready",
                 "so do not rush the first offer you see",
                 "paison ka intezaam aur kaagzaat pehle se taiyaar rakhiye",
                 "isliye pehle hi offer par jaldbaazi na kijiye"),
    "travel": ("keep your passport and documents in order and plan the costs",
               "so keep your plans flexible",
               "passport aur kaagzaat taiyaar rakhiye aur kharche ki yojana banaiye",
               "isliye apni yojana lachili rakhiye"),
    "education": ("keep a steady study routine and ask teachers for guidance early",
                  "so guard against distractions",
                  "padhai ki niyamit routine rakhiye aur teachers se samay par salah lijiye",
                  "isliye dhyan bhatakne se bachiye"),
    "children": ("look after your health and follow medical advice",
                 "so be patient with the process",
                 "apni sehat ka dhyan rakhiye aur doctor ki salah maaniye",
                 "isliye is prakriya mein dhairya rakhiye"),
    "legal": ("keep your documents together and follow your lawyer's advice closely",
              "so avoid needless confrontation",
              "kaagzaat sambhaal kar rakhiye aur vakil ki salah dhyan se maaniye",
              "isliye bekaar ke takraav se bachiye"),
    "loan": ("keep your income records and documents ready",
             "so read every condition before signing",
             "aamdani ke records aur kaagzaat taiyaar rakhiye",
             "isliye sign karne se pehle har shart padhiye"),
    "spiritual": ("keep some quiet, regular time for reflection",
                  "so keep your routine simple",
                  "roz thoda shaant samay chintan ke liye rakhiye",
                  "isliye apni dincharya saral rakhiye"),
}
TIPS["longevity"] = TIPS["health"]
TIPS[None] = ("keep your plans practical and flexible", "so move one careful step at a time",
              "apni yojanaon ko vyavaharik aur lachila rakhiye", "isliye ek-ek kadam soch samajh kar uthaiye")
# events where the client hopes for YES although the engine marks Team A as the cause (selling is wanted)
WANTED_ADVERSE = {"property_sale"}

# openings: code -> three variants; {chart} / {Chart} = whose chart, {noun} = the matter (with "for <who>")
OPEN = {
    "YES": ["{Chart} speaks warmly about {noun}: it is clearly indicated, with the main signs lined up behind it.",
            "Here is the encouraging part first — {noun} is clearly indicated in {chart}.",
            "On {noun}, the answer is a heartening one: it is clearly indicated, and the signs point firmly in its "
            "favour."],
    "CONDITIONAL_LEAN_YES": [
        "{Chart} says yes to {noun} — it looks likely, with some conditions, and it asks for a little patience.",
        "There is real support for {noun} in {chart}: it looks likely, with some conditions, rather than "
        "straightforward.",
        "On {noun}, {chart} leans towards yes — likely, with some conditions — and it rewards steady effort more "
        "than haste."],
    "CONDITIONAL_BALANCED": [
        "On {noun}, {chart} is honestly in two minds: it could go either way, with nearly equal weight on what helps "
        "and what holds it back.",
        "{Chart} does not give a firm yes or a firm no on {noun} yet; it could go either way.",
        "The honest picture is that {noun} could go either way, with help and hindrance in nearly equal measure."],
    "CONDITIONAL_LEAN_NO": [
        "Honestly, {noun} looks unlikely at present: the factors against it outweigh those in its favour.",
        "{Chart} is cautious about {noun} — it looks unlikely at present, because what holds it back is stronger "
        "than what helps.",
        "On {noun}, the kind but honest answer is that it looks unlikely at present."],
    "CONDITIONAL_NEGATIVE": [
        "Honestly, {noun} looks very unlikely, and it is wiser not to build plans around it.",
        "{Chart} points away from {noun}: it looks very unlikely, with only a faint opening.",
        "On {noun}, the honest answer is that it looks very unlikely, so it is wiser not to plan around it."],
    "NO": ["The honest answer on {noun} is that it is not indicated in {chart}, so it is best not to build plans "
           "around it.",
           "{Chart} does not point towards {noun} — it is not indicated, and you deserve a straight answer.",
           "On {noun}, {chart} gives a clear answer: it is not indicated, so it is best not to plan around it."],
}
OPEN_ADVERSE = {
    "YES": "This needs calm handling: {noun} is clearly indicated in {chart}, so it is wise to prepare rather than "
           "worry.",
    "CONDITIONAL_LEAN_YES": "{Chart} shows {noun} as likely, with some conditions — a reason to prepare calmly, not "
                            "to worry.",
    "CONDITIONAL_LEAN_NO": "There is reassurance here: {noun} looks unlikely at present.",
    "CONDITIONAL_NEGATIVE": "Reassuringly, {noun} looks very unlikely in {chart}.",
    "NO": "Reassuringly, {noun} is not indicated in {chart}.",
}
OPEN_HI = {
    "YES": ["{noun} ke baare mein {chart_hi} saaf taur par haan kehti hai — iske sanket mazboot hain.",
            "Achhi khabar pehle: {noun} {chart_hi} mein saaf taur par dikhta hai."],
    "CONDITIONAL_LEAN_YES": ["{noun} ke liye {chart_hi} haan kehti hai — sambhavna achhi hai, kuch shartein ke saath, "
                             "aur thoda dhairya chahiye.",
                             "{chart_Hi} mein {noun} ka saath dene wale sanket hain: sambhavna achhi hai, lekin kuch "
                             "shartein ke saath."],
    "CONDITIONAL_BALANCED": ["{noun} ke maamle mein abhi kuch tay nahi hai — paksh aur virodh ke sanket barabar hain.",
                             "Sach kahein to {noun} par {chart_hi} abhi kisi taraf nahi jhukti; baat abhi tay nahi "
                             "hai."],
    "CONDITIONAL_LEAN_NO": ["Sach kahein to {noun} ki abhi sambhavna kam hai — virodh ke sanket zyada mazboot hain.",
                            "{chart_Hi} {noun} ko lekar saavdhaan hai: abhi sambhavna kam hai."],
    "CONDITIONAL_NEGATIVE": ["Sach kahein to {noun} ki bahut kam sambhavna hai, isliye iske bharose plan na banana "
                             "behtar hai.",
                             "{chart_Hi} {noun} se door le jaati hai: iski bahut kam sambhavna hai."],
    "NO": ["Seedhi baat yeh hai ki {noun} {chart_hi} mein nahi dikhta, isliye iske bharose plan na banana hi theek "
           "hai.",
           "{noun} ke baare mein {chart_hi} saaf jawab deti hai: yeh chart mein nahi dikhta."],
}
OPEN_HI_ADVERSE = {
    "YES": "Is baat ko shaanti se lena hoga: {noun} {chart_hi} mein saaf taur par dikhta hai, isliye chinta ki "
           "jagah taiyaari kijiye.",
    "CONDITIONAL_LEAN_YES": "{chart_Hi} mein {noun} ki sambhavna achhi hai, kuch shartein ke saath — yeh taiyaari "
                            "ka sanket hai, ghabrane ka nahi.",
    "CONDITIONAL_LEAN_NO": "Tasalli ki baat hai: {noun} ki abhi sambhavna kam hai.",
    "CONDITIONAL_NEGATIVE": "Tasalli ki baat hai: {noun} ki bahut kam sambhavna hai.",
    "NO": "Tasalli ki baat hai: {noun} {chart_hi} mein nahi dikhta.",
}
CLOSE_EN = {"pos": ["Would you like to know {a}, or {b}?", "Shall we check {a}, or {b}?",
                    "Would it help to see {a}, or {b}?"],
            "neg": ["Would you like to see what the chart does favour — for example {a}, or {b}?",
                    "Shall we turn to what is more open for you, such as {a}, or {b}?"]}
CLOSE_HI = {"pos": ["Kya aap jaanna chahenge ki {a}, ya {b}?", "Kya hum aage dekhein ki {a}, ya {b}?"],
            "neg": ["Kya aap dekhna chahenge ki chart kin baaton ka saath deta hai — jaise {a}, ya {b}?"]}
FILL_EN = ["Every chart has its own rhythm, and this reading is meant to help you plan with a clear head rather "
           "than to decide for you.",
           "Take what fits your situation and weigh it alongside practical advice from people you trust."]
NEG_FILL_EN = ["A clear answer like this can still be useful, because it lets you plan on firm ground instead of "
               "waiting on a single outcome."]
NEG_FILL_HI = ["Aisa saaf jawab bhi kaam ka hai, kyunki isse aap intezaar ki jagah thos zameen par yojana bana sakte "
               "hain."]
FILL_HI = ["Har kundali ki apni lay hoti hai; yeh jawab aapko saaf mann se yojana banane mein madad ke liye hai, "
           "aapke liye faisla karne ke liye nahi.",
           "Jo baat aapki paristhiti par theek baithe use apnaiye, aur bharosemand logon ki vyavaharik salah bhi "
           "zaroor lijiye."]


def _words(s: str) -> int:
    return len(s.split())


def fit(parts: list, lo: int = B_MIN, hi: int = B_MAX, fillers: Optional[list] = None) -> str:
    """parts = [(text, priority)] in reading order; priority 0 = required. Optional parts (higher number =
    dropped first) are removed until the paragraph is at most `hi` words; fillers are added before the
    last part (the closing question) until it is at least `lo` words."""
    parts = [(t, p) for t, p in parts if t]
    def text(ps):
        return " ".join(t for t, _ in ps)
    while _words(text(parts)) > hi:
        opt = [i for i, (_, p) in enumerate(parts) if p > 0]
        if not opt:
            break
        drop = max(opt, key=lambda i: (parts[i][1], i))
        parts.pop(drop)
    for f in fillers or []:
        if _words(text(parts)) >= lo:
            break
        if _words(text(parts)) + _words(f) <= hi:
            parts.insert(len(parts) - 1, (f, 0))
    return text(parts)


def _closing(code: Optional[str], follow: list, who: Optional[str], who_hi: Optional[str], variant: int,
             relation: Optional[str]) -> tuple:
    """The inviting question (English, Hinglish) that points at the first two follow-ups."""
    neg = code in ("CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE", "NO")
    a, b = follow[0], follow[1]
    a_en, b_en, a_hi, b_hi = a["closing"], b["closing"], a["closing_hinglish"], b["closing_hinglish"]
    rel_a = (a["request"].get("relation") or None) == relation and relation is not None
    rel_b = (b["request"].get("relation") or None) == relation and relation is not None
    if who and rel_a:
        a_en, a_hi = f"{a_en} for {who}", f"{who_hi} ke liye {a_hi}"
    if who and rel_b:
        b_en, b_hi = f"{b_en} for {who}", f"{who_hi} ke liye {b_hi}"
    fe = CLOSE_EN["neg" if neg else "pos"]
    fh = CLOSE_HI["neg" if neg else "pos"]
    return fe[variant % len(fe)].format(a=a_en, b=b_en), fh[variant % len(fh)].format(a=a_hi, b=b_hi)


# ------------------------------------------------------------------ event analyses
def explain_event(a: dict) -> dict:
    """The plain-language layer for one analyze_event() result."""
    e, v, tm, ch = a["event"], a["verdict"], a["timing"], a["chain"]
    code = v["code"]
    ctx = context_of(e)
    noun = noun_of(e)
    rot = (a.get("input_lock") or {}).get("rotation_detail")
    who = who_of(rot)
    if who:
        ctx = f"{ctx or ''}|3p"
    phrase, technical, ending = VERDICTS[code]
    lv = {x["level"]: x for x in ch["levels"]}
    csl, star, sub = lv["PLANET"], lv["STAR-LORD"], lv["SUB-LORD"]
    checks = {c["id"]: c for c in a["checks"]}
    qk = quality_key(v.get("quality"))
    horary = (a.get("input_lock") or {}).get("chart_type", "").startswith("Horary")
    blocked = tm.get("blocked_until") if tm.get("status") == "computed" else None
    if blocked is None and horary:
        rc = checks.get("retrograde")
        if rc and rc["details"].get("blocked"):
            blocked = {"planet": rc["details"]["planet"], "direct_on": rc["details"].get("direct_on")}

    # ---------------- paragraph A (astrological basis)
    A = []
    if rot:
        A.append(f"Because the question is about {who}, the chart is turned so that the {ordinal(rot['house'])} "
                 f"house is read as their 1st; every house below is counted from there.")
    if horary:
        A.append("This is a horary (prashna) chart, cast from the number given at the moment of the question.")
    if e.get("adverse"):
        A.append("For this question the 'supporting' houses are the ones that bring the unwanted event about.")
    A.append(f"KP judges {noun} from the {ordinal(e['cusp'])} house cusp, which falls in {ch['cusp_sign']}; "
             f"its sub lord is {csl['planet']}.")
    if star["planet"] == csl["planet"]:
        A.append(f"{csl['planet']} is placed in its own star, so it is also the star lord that has the deciding "
                 f"say: it signifies {_effect(star, ctx)}.")
    else:
        A.append(f"{csl['planet']} is placed in the star of {star['planet']}, and this star lord has the deciding "
                 f"say: {star['planet']} signifies {_effect(star, ctx)}.")
        same = sorted(csl["houses"]) == sorted(star["houses"])
        A.append(f"{csl['planet']} itself signifies " + (f"the same houses as {star['planet']}, which reinforces it."
                                                          if same else f"{_effect(csl, ctx)}."))
    prev = next((x["planet"] for x in (star, csl) if sorted(x["houses"]) == sorted(sub["houses"])), None)
    A.append(f"The sub lord of {csl['planet']}, {sub['planet']}, shows how the matter unfolds: it signifies "
             + (f"the same houses as {prev}" if prev and sub["planet"] != prev else _effect(sub, ctx))
             + f", {QUALITY[qk][1]}.")
    for n in ch.get("nodes") or []:
        A.append(f"{n['node']} works here as an agent of {n['deciding']} (by {n['deciding_via']}), so it carries "
                 f"{n['deciding']}'s houses as well.")
    A.append(_how_it_adds_up(v, lv))
    groups = {}
    for sp in a.get("supporting") or []:
        groups.setdefault(sp["corroboration"], []).append(
            f"the {ordinal(sp['cusp'])} cusp" + (f" ({sp['note']})" if sp.get("note") else ""))
    for corr, cs in groups.items():
        one = len(cs) == 1
        word = {"corroborates": "agrees with this" if one else "agree with this",
                "does not corroborate": "does not back it up" if one else "do not back it up"}.get(
            corr, "gives a mixed picture" if one else "give a mixed picture")
        A.append(("As a cross-check, " if one else "As cross-checks, ") + _join(cs) + f" {word}.")

    # flags
    flagsB, flagsA, flag_keys = [], [], []
    for cid, c in checks.items():
        if not c.get("flag"):
            continue
        d = c.get("details") or {}
        if cid == "retrograde":
            if d.get("blocked"):
                when = nat_date(d["direct_on"]) if d.get("direct_on") else "a date beyond the next 400 days"
                flag_keys.append(("retrograde_horary", when))
                b, aa = FLAGS["retrograde_horary"]
                flagsB.append(b.format(d=when))
                flagsA.append(aa.format(p=d.get("planet"), d=when))
            else:
                flag_keys.append(("retrograde", None))
                b, aa = FLAGS["retrograde"]
                flagsB.append(b)
                flagsA.append(aa.format(p=d.get("planet")))
        elif cid == "barren":
            flag_keys.append(("barren", None))
            b, aa = FLAGS["barren"]
            hits = d.get("hits") or []
            flagsB.append(b)
            flagsA.append(aa.format(p=_join([x.split(" (")[0] for x in hits]) or "A chain planet"))
        elif cid == "badhaka":
            flag_keys.append(("badhaka", None))
            b, aa = FLAGS["badhaka"]
            ps = d.get("chain_planets") or []
            flagsB.append(b)
            flagsA.append(aa.format(p=_join(ps) or "A chain planet", h=ordinal(d.get("house") or 0)))
        elif cid in FLAGS:
            flag_keys.append((cid, None))
            b, aa = FLAGS[cid]
            flagsB.append(b)
            flagsA.append(aa)
    A += flagsA

    # timing
    prim = tm.get("primary") if tm.get("status") == "computed" else None
    fav, unfav = set(e["favorable"]), set(e["unfavorable"])
    timing_words = None
    if tm.get("status") == "not_applicable":
        A.append("Because the promise is " + ("denied" if code == "NO" else "not clear")
                 + ", KP does not look for a timing window in the dasha periods.")
    elif tm.get("status") == "coverage_failure":
        A.append("The period asked about lies outside the dasha cycle of this chart, so no timing can be read.")
    elif prim:
        rows = prim["dba"]["rows"]
        rng = nat_range(prim["window_start"], prim["window_end"])
        txt = (f"For timing, KP looks for dasha periods whose lords signify the supporting houses. The strongest is "
               f"the {_primary_lords(prim)}, {rng}: " + _lords_words(rows, fav, unfav, ctx) + f". Here "
               f"{TIMING_STRENGTH_ASTRO.get(prim['dba']['code'], '')}.")
        if prim.get("clipped"):
            txt += (f" (The antara itself runs from {nat_date(prim['start'])} to {nat_date(prim['end'])}; only the "
                    f"part inside the period asked about is counted.)")
        ua = prim["dba"].get("unfavorable_activated") or []
        if ua:
            txt += " The opposing houses they touch can bring some friction."
        A.append(txt)
        ref = (tm.get("sookshma") or {}).get("refined") or []
        if ref:
            A.append("Within it, the sookshma periods of " + _join([r["lord"] for r in ref[:3]])
                     + " carry the supporting houses most sharply.")
        rp = a.get("ruling_planets")
        if rp and rp.get("status") == "CONFIRMS":
            A.append("The ruling planets of the moment of judgement include a lord of this period, which "
                     "confirms the timing.")
        elif rp and rp.get("status") == "CAUTION":
            A.append("None of the ruling planets of the moment of judgement is a lord of this period, so the "
                     "timing is taken with some caution.")
        timing_words = rng
    else:
        o = tm.get("outside_range")
        if o:
            A.append(f"No dasha–bhukti–antara combination inside the period asked about connects strongly enough to "
                     f"the supporting houses; the nearest is the {_primary_lords(o)}, "
                     f"{nat_range(o['start'], o['end'])}, after that period.")
        else:
            A.append("No dasha–bhukti–antara combination inside the period asked about, or later in the dasha "
                     "cycle, connects strongly enough to the supporting houses.")

    # ---------------- paragraph B (what it means for you): answer, when, watch, meanwhile, question
    base_ctx = (ctx or "").split("|")[0] or None
    rel = (rot or {}).get("relation") or None
    who_hi = WHO_HI.get(rel or "", "jis vyakti ke baare mein sawaal hai") if rot else None
    variant = (CTX_INDEX.get(base_ctx, 1) + len(e.get("event_id") or "")) % 3
    adverse = bool(e.get("adverse")) and (e.get("event_id") not in WANTED_ADVERSE)
    pos = code in ("YES", "CONDITIONAL_LEAN_YES")
    neg = code in ("CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE", "NO")
    chart_en = "the chart cast for your question" if horary else ("the chart" if who else "your chart")
    chart_hi = "aapke sawaal ke liye bani kundali" if horary else ("kundali" if who else "aapki kundali")
    noun_w = f"{noun} for {who}" if who else noun
    bare = re.sub(r"^(?:a|an|the) ", "", noun)
    noun_hi = f"{who_hi} ke liye {bare}" if who_hi else bare
    fmt = {"chart": chart_en, "Chart": _cap(chart_en), "noun": noun_w}
    fmt_hi = {"chart_hi": chart_hi, "chart_Hi": _cap(chart_hi), "noun": noun_hi}
    if adverse and code in OPEN_ADVERSE:
        opening, opening_hi = OPEN_ADVERSE[code].format(**fmt), OPEN_HI_ADVERSE[code].format(**fmt_hi)
    else:
        opening = OPEN[code][variant].format(**fmt)
        opening_hi = OPEN_HI[code][variant % 2].format(**fmt_hi)
    opening, opening_hi = _cap(opening), _cap(opening_hi)

    helping = [h for x in (star, csl, sub) for h in x["favorable"]]
    opposing = [h for x in (star, csl, sub) for h in x["unfavorable"]]
    hw, hn = _themes_sentence([meaning(h, ctx) for h in helping])
    ow, on = _themes_sentence([meaning(h, ctx) for h in opposing])
    qb = QUALITY[qk][0] if code != "CONDITIONAL_BALANCED" else QUALITY_IF[qk]
    tip, caution, tip_hi, caution_hi = TIPS.get(base_ctx, TIPS[None])

    # (2) when - only what the engine computed
    timingB, timingH = [], []                 # [(sentence, priority)]
    if tm.get("status") == "not_applicable":
        if code != "NO":
            timingB.append(("Because the chart gives no clear promise, no particular dates can be pointed out.", 0))
            timingH.append(("Kyunki chart iska saaf vaada nahi karta, koi khaas samay nahi bataya ja sakta.", 0))
    elif tm.get("status") == "coverage_failure":
        timingB.append(("The period you asked about is too far away for the chart's time cycles, so no dates can "
                        "be suggested.", 0))
        timingH.append(("Aapka poochha gaya samay chart ke samay-chakra se bahar hai, isliye samay nahi bataya ja "
                        "sakta.", 0))
    elif prim:
        rng = nat_range(prim["window_start"], prim["window_end"])
        dfav = [h for r in prim["dba"]["rows"] for h in r["houses"] if h in fav]
        tw, _ = _themes_sentence([meaning(h, ctx) for h in dfav])
        strength = {"STRONG": "a strong window", "MODERATE": "a reasonably supportive window",
                    "WEAK": "the best on offer, though only a modest one"}.get(prim["dba"]["code"], "a supportive window")
        lead = "If it does come about, the most supportive time falls" if code == "CONDITIONAL_BALANCED" else "The most supportive time falls"
        timingB.append((f"{lead} {rng} — {strength}"
                        + (f", when {tw} line up together." if tw else "."), 0))
        timingH.append((f"Sabse achha samay {nat_range_hi(prim['window_start'], prim['window_end'])} hai — {TIMING_STRENGTH_HI.get(prim['dba']['code'], 'sahayak samay')}"
                        + (f"; tab {tw} ek saath saath dete hain." if tw else "."), 0))
        ref = (tm.get("sookshma") or {}).get("refined") or []
        if ref:
            r0 = merged_refined(ref)[0]
            timingB.append((f"Inside it, the stretch {nat_range(*r0)} stands out most.", 3))
            timingH.append((f"Usmein bhi {nat_range_hi(*r0)} ka samay sabse khaas hai.", 3))
        sec = sorted([p for p in tm.get("periods") or [] if p.get("label") == "SECONDARY WINDOW"],
                     key=lambda p: p["window_start"])[:1]
        if sec:
            sw = nat_range(sec[0]["window_start"], sec[0]["window_end"])
            timingB.append((f"Another supportive stretch comes {sw}.", 5))
            timingH.append((f"Iske alawa {nat_range_hi(sec[0]['window_start'], sec[0]['window_end'])} bhi sahayak "
                            f"samay hai.", 5))
        rp = a.get("ruling_planets")
        if rp and rp.get("status") == "CAUTION":
            timingB.append(("Treat these dates with a little caution.", 0))
            timingH.append(("In tareekhon ko thodi saavdhaani se lijiye.", 0))
    elif code != "NO":
        o = tm.get("outside_range")
        timingB.append(("Within the period you asked about there is no clearly supportive time"
                        + (f"; the nearest comes {nat_range(o['start'], o['end'])}, after that period." if o else
                           ", and none follows later either."), 0))
        timingH.append(("Aapke poochhe gaye samay mein koi saaf sahayak samay nahi hai"
                        + (f"; sabse nazdeek samay {nat_range_hi(o['start'], o['end'])} hai, us avadhi ke baad." if o
                           else "."), 0))

    # (3) what to watch - only the engine's unfavourable factors (opposing themes, quality, flags)
    watchB, watchH = [], []
    if blocked:
        for fb, (k, v) in zip(flagsB, flag_keys):
            if k == "retrograde_horary":
                watchB.append((fb, 0))
                watchH.append((FLAGS_HI[k].format(d=v), 0))
    if adverse:
        if hw:
            watchB.append((f"What pushes towards it is {hw}, so it helps to {tip}." if pos else
                           f"Some pressure still comes from {hw}, so ordinary care remains sensible.", 0))
            watchH.append((f"Iski taraf le jaane wali baatein hain {hw}, isliye {tip_hi}." if pos else
                           f"Kuch dabaav {hw} se aata hai, isliye saamanya savdhaani rakhiye.", 0))
        if ow:
            watchB.append((f"What holds it back is {ow}.", 2))
            watchH.append((f"Ise rokne wali baatein hain {ow}.", 2))
    elif neg:
        if ow:
            watchB.append((f"What weighs against it is {ow}.", 0))
            watchH.append((f"Iske khilaaf jaane wali baatein hain {ow}.", 0))
    else:
        if ow:
            watchB.append((f"What to watch: {ow} can pull the other way, {caution}.", 0))
            watchH.append((f"Dhyan rakhiye: {ow} ulta asar daal sakte hain, {caution_hi}.", 0))
        if qb:
            watchB.append((qb, 2))
            qh = (QUALITY_IF_HI if code == "CONDITIONAL_BALANCED" else QUALITY_HI).get(qk, "")
            if qh:
                watchH.append((qh, 2))
        for i, (fb, (k, v)) in enumerate(zip(flagsB, flag_keys)):
            if k == "retrograde_horary":
                continue
            watchB.append((fb, 4 + i))
            if k in FLAGS_HI:
                watchH.append((FLAGS_HI[k].format(d=v), 4 + i))
        if not ow and not qb and not flagsB:
            watchB.append(("Nothing in the chart works strongly against it, so steady, sensible effort is the main "
                           "thing it asks of you.", 2))
            watchH.append(("Chart mein koi badi rukawat nahi dikhti, isliye bas lagaataar samajhdaari se koshish "
                           "kijiye.", 2))

    # (4) what to do meanwhile - sensible, from the supportive themes
    if adverse:
        meanB = [(f"In the meantime, it helps to {tip}." if not pos else
                  "Take it as a signal to prepare and take sensible precautions, not as a cause for alarm.", 0)]
        meanH = [(f"Is beech {tip_hi}." if not pos else
                  "Ise savdhaani aur taiyaari ka sanket samjhiye, ghabrane ki baat nahi.", 0)]
    elif code == "NO":
        meanB = [("It is wiser to put your energy where the chart is more open.", 0)]
        meanH = [("Behtar hoga ki aap apni oorja un baaton mein lagayein jahan chart zyada saath deta hai.", 0)]
    elif neg:
        meanB = [("Meanwhile, keep other options open and put your energy where the chart is more open"
                  + (f"; what support there is comes from {hw}." if hw else "."), 0)]
        meanH = [("Is beech doosre raaste bhi khule rakhiye aur apni oorja wahan lagaiye jahan chart zyada saath "
                  "deta hai.", 0)]
    else:
        lead, lead_hi = ("Before that window, ", "Us samay se pehle ") if prim else ("Meanwhile, ", "Is beech ")
        meanB = [(f"{lead}it helps to {tip}" + (f" — the chart's support comes from {hw}." if hw else "."), 0)]
        meanH = [(f"{lead_hi}{tip_hi}" + (f"; saath dene wali baatein hain {hw}." if hw else "."), 0)]

    # (5) one inviting question pointing at the first two follow-ups
    kind = "postdiction" if a.get("postdiction") else ("horary" if horary else "event")
    follow = FU.ask_next(e.get("event_id") or "custom", code, relation=rel, kind=kind, age=a.get("age_for_followups"))
    close_en, close_hi = _closing(None if adverse else code, follow, who, who_hi, variant,
                                  rel if rel in FU.FAMILY else None)

    conf_en, conf_hi = CONFIDENCE.get(a["confidence"]["level"], ""), CONFIDENCE_HI.get(a["confidence"]["level"], "")
    negf = neg and not adverse
    B = fit([(opening, 0)] + timingB + watchB + meanB + [(conf_en, 7), (close_en, 0)],
            fillers=(NEG_FILL_EN if negf else []) + FILL_EN)
    H = fit([(opening_hi, 0)] + timingH + watchH + meanH + [(conf_hi, 7), (close_hi, 0)],
            fillers=(NEG_FILL_HI if negf else []) + FILL_HI)
    timingB = [t for t, _ in timingB]
    timingH = [t for t, _ in timingH]

    out = {"class": code, "phrase": phrase, "technical": technical, "phrase_hinglish": VERDICTS_HINGLISH[code],
           "likelihood": LIKELIHOOD[code], "noun": noun, "who": who, "context": ctx,
           "timing_words": timing_words, "timing_sentences": timingB,
           "primary": ({"from": prim["window_start"][:10], "to": prim["window_end"][:10],
                        "in_words": nat_range(prim["window_start"], prim["window_end"]),
                        "strength": TIMING_STRENGTH.get(prim["dba"]["code"], "")} if prim else None),
           "difficulties": (([qb] if qb else []) + flagsB
                            if code in ("YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_BALANCED") else []),
           "difficulties_astro": flagsA, "helping": hw, "opposing": ow,
           "confidence": CONFIDENCE.get(a["confidence"]["level"], ""),
           "blocked": ({"phrase": BLOCKED_PHRASE, "until": blocked.get("direct_on")} if blocked else None),
           "postdiction": None,
           "paragraph_a": " ".join(x for x in A if x),
           "paragraph_b": B, "paragraph_b_hinglish": H,
           "closing_question": close_en, "closing_question_hinglish": close_hi,
           "practical_tip": tip, "ask_next_closing": [f["closing"] for f in follow[:2]],
           "timing_sentences_hinglish": timingH, "practical_tip_hinglish": tip_hi,
           "ask_next_closing_hinglish": [f["closing_hinglish"] for f in follow[:2]]}

    pd = a.get("postdiction")
    if pd:
        pphrase, pwhy = POSTDICTION[pd["result"]]
        when = nat_date(pd["event_date"])
        prec = {"month": " (you gave the month, so the middle of that month was checked)",
                "year": " (you gave the year, so the middle of that year was checked)"}.get(pd.get("precision"), "")
        pcode = pd["result"]
        strength_then = TIMING_STRENGTH.get((pd.get("dba") or {}).get("code"), "")
        PB = [(f"You asked whether the chart reflects {noun}{(' for ' + who) if who else ''} on {when}{prec}.", 0),
              (f"{pphrase}: {pwhy}", 0),
              (f"The stretch of time running on that date was {strength_then}." if strength_then else "", 3),
              ({"MATCH": "An agreement like this gives some extra confidence in the recorded birth time, which "
                         "helps every other reading made from it.",
                "PARTIAL MATCH": "A partial match is common; checking one or two more past events with exact dates "
                                 "gives a fuller picture of how well the birth time fits.",
                "MISMATCH": "It is worth checking one or two other past events with exact dates before drawing "
                            "any conclusion about the birth time."}[pcode], 0),
              (f"In general terms, the chart describes {noun} as {phrase.lower()}.", 2),
              ("Checking the past this way is a good habit before relying on the future dates.", 4),
              (CLOSE_EN["pos"][variant % 3].format(a=follow[0]["closing"], b=follow[1]["closing"]), 0)]
        PB = [fit(PB, fillers=FILL_EN)]
        out["closing_question"] = PB[0].rsplit(". ", 1)[-1]
        PA = [x for x in A if not x.startswith(("For timing", "Within it", "No dasha", "Because the promise",
                                                "The ruling planets", "None of the ruling"))]
        if pd.get("dba"):
            d, b, aa = pd["dba"]["lords"]
            PA.append(f"On {when} the {d} mahadasha, {b} bhukti and {aa} antara were running: "
                      + _lords_words(pd["dba"]["rows"], fav, unfav, ctx)
                      + f" — {TIMING_STRENGTH.get(pd['dba']['code'], '')}.")
        if pd.get("sookshma"):
            s = pd["sookshma"]
            PA.append(f"The sookshma lord on that date, {s['lord']}, "
                      + (f"signifies {_themed(s['favorable'], ctx)}." if s["favorable"] else
                         "signifies none of the supporting houses."))
        out["postdiction"] = {"result": pd["result"], "phrase": pphrase, "date_words": when}
        out["paragraph_a"] = " ".join(PA)
        out["paragraph_b"] = " ".join(PB)
        out["paragraph_b_hinglish"] = None

    # Hindi / Kannada (batch 3b): the same facts, rendered from kp_rules/i18n/hi.py and kn.py
    flags = []
    for cid, c in checks.items():
        if not c.get("flag"):
            continue
        d = c.get("details") or {}
        if cid == "retrograde":
            flags.append({"key": "retrograde_horary" if d.get("blocked") else "retrograde", "planet": d.get("planet"),
                          "date": d.get("direct_on") if d.get("blocked") else None})
        elif cid == "barren":
            flags.append({"key": "barren", "planets": [x.split(" (")[0] for x in d.get("hits") or []]})
        elif cid == "badhaka":
            flags.append({"key": "badhaka", "planets": d.get("chain_planets") or [], "house": d.get("house")})
        elif cid in FLAGS:
            flags.append({"key": cid})
    ref = (tm.get("sookshma") or {}).get("refined") or []
    sec = sorted([p for p in tm.get("periods") or [] if p.get("label") == "SECONDARY WINDOW"],
                 key=lambda p: p["window_start"])[:1]
    o = tm.get("outside_range") if not prim else None
    lvl = lambda x: {k: x[k] for k in ("planet", "houses", "favorable", "unfavorable")}
    facts = {
        "code": code, "event_id": e.get("event_id"), "custom_label": noun if e.get("custom") else None,
        "ctx": ctx, "rel": rel, "rot_house": (rot or {}).get("house"), "horary": horary,
        "adverse_event": bool(e.get("adverse")), "adverse": adverse, "cusp": e["cusp"], "cusp_sign": ch["cusp_sign"],
        "csl": lvl(csl), "star": lvl(star), "sub": lvl(sub), "prev": prev, "qk": qk,
        "nodes": [{"node": n["node"], "deciding": n["deciding"], "via": n["deciding_via"]} for n in ch.get("nodes") or []],
        "verdict": {"sub_adjusted": bool(a["verdict"].get("sub_adjusted")),
                    "contradiction": bool(a["verdict"].get("contradiction_5a4")),
                    "star_state": star["state"]},
        "supporting": [{"cusp": sp["cusp"], "corroboration": sp["corroboration"]} for sp in a.get("supporting") or []],
        "flags": flags, "blocked": (blocked or {}).get("direct_on") if blocked else None,
        "fav": sorted(fav), "unfav": sorted(unfav), "helping": helping, "opposing": opposing,
        "variant": variant, "confidence": a["confidence"]["level"],
        "follow": follow[:2], "rel_family": rel if rel in FU.FAMILY else None,
        "timing": {"status": tm.get("status"),
                   "prim": ({"start": prim["window_start"], "end": prim["window_end"], "lords": prim["lords"],
                             "rows": prim["dba"]["rows"], "code": prim["dba"]["code"], "clipped": prim.get("clipped"),
                             "a_start": prim["start"], "a_end": prim["end"],
                             "ua": bool(prim["dba"].get("unfavorable_activated")),
                             "dfav": [h for r in prim["dba"]["rows"] for h in r["houses"] if h in fav]} if prim else None),
                   "ref_lords": [r["lord"] for r in ref], "r0": merged_refined(ref)[0] if ref else None,
                   "sec": (sec[0]["window_start"], sec[0]["window_end"]) if sec else None,
                   "rp": (a.get("ruling_planets") or {}).get("status"),
                   "outside": {"lords": o["lords"], "start": o["start"], "end": o["end"]} if o else None},
        "postdiction": ({"result": pd["result"], "date": pd["event_date"], "precision": pd.get("precision"),
                         "dba_code": (pd.get("dba") or {}).get("code"),
                         "dba_lords": (pd.get("dba") or {}).get("lords"), "dba_rows": (pd.get("dba") or {}).get("rows"),
                         "sk_lord": (pd.get("sookshma") or {}).get("lord"),
                         "sk_fav": (pd.get("sookshma") or {}).get("favorable")} if pd else None),
    }
    out["i18n"] = _localized(facts, "event")
    return out


def _localized(facts: dict, kind: str) -> dict:
    """Hindi / Kannada versions (never allowed to break the English answer)."""
    try:
        from .i18n import render
        return render.event_all(facts) if kind == "event" else render.reading_all(facts)
    except Exception as e:                                # pragma: no cover - reported, English unaffected
        return {"error": f"{type(e).__name__}: {e}"}


# ------------------------------------------------------------------ general reading
PLURAL = {"studies", "money and income", "children", "gains and wishes"}


def _reading_noun(row_id: str, cusp: int, grouping: str) -> str:
    if row_id == "wealth" and cusp == 11:
        return "gains and wishes"
    if row_id == "education" and cusp == 9:
        return "higher studies"
    return READING_NOUN.get(row_id, grouping.lower())


def _looks(noun: str) -> str:
    return "look" if noun in PLURAL or noun == "higher studies" else "looks"


def explain_reading(r: dict) -> dict:
    """Plain-language layer for general_reading(): one sentence per life area, plus paragraphs A and B."""
    rot = r.get("rotation_detail")
    who = who_of(rot)
    areas, A = [], []
    if rot:
        A.append(f"Because the reading is about {who}, the chart is turned so that the {ordinal(rot['house'])} "
                 f"house is read as their 1st.")
    A.append("KP reads each life area from the sub lord of its house cusp and, above all, from that planet's star "
             "lord, whose houses decide whether the area is supported.")
    row_of = {}
    by_word = {"Favorable": [], "Mixed": [], "Unfavorable": []}
    for c in r["cusps"]:
        ev0 = c["evaluations"][0]
        st = next(x for x in ev0["levels"] if x["level"] == "STAR-LORD")
        verdicts = []
        bits = []
        for e in c["evaluations"]:
            row_of[(c["cusp"], e["grouping"])] = e["row_id"]
            ctx_e = EVENT_CONTEXT.get(e["row_id"]) + ("|3p" if who else "")
            noun = _reading_noun(e["row_id"], c["cusp"], e["grouping"])
            by_word[e["verdict"]].append(noun)
            helping = [h for x in e["levels"] for h in x["favorable"]]
            opposing = [h for x in e["levels"] for h in x["unfavorable"]]
            hw, hn = _themes_sentence([meaning(h, ctx_e) for h in helping])
            ow, on = _themes_sentence([meaning(h, ctx_e) for h in opposing])
            word = AREA_WORDS[e["verdict"]]
            s_ = f"{noun} {_looks(noun)} {word}"
            if e["verdict"] == "Favorable" and hw:
                s_ += f", helped by {hw}"
            elif e["verdict"] == "Unfavorable" and ow:
                s_ += f", held back by {ow}"
            elif hw and ow:
                s_ += f": {hw} {'helps' if hn == 1 else 'help'}, while {ow} {'works' if on == 1 else 'work'} against it"
            bits.append(s_)
            verdicts.append(f"{word} for {noun}")
        A.append(f"The {ordinal(c['cusp'])} cusp has sub lord {c['csl']} in the star of {c['star_lord']}, which "
                 f"signifies {_nums(st['houses']) if st['houses'] else 'no houses'} — " + _join(verdicts) + ".")
        areas.append({"cusp": c["cusp"], "area": c["area"],
                      "words": [AREA_WORDS[e["verdict"]] for e in c["evaluations"]],
                      "sentence": _cap("; ".join(bits)) + "."})
    cur, nxt = r.get("current_dba"), r.get("next_dba")

    def act(d):
        return _join(list(dict.fromkeys(_reading_noun(row_of.get((x["cusp"], x["grouping"]), ""), x["cusp"],
                                                      x["grouping"]) for x in d["activated"])))
    if cur:
        A.append(f"The running {_primary_lords(cur)} last until {nat_date(cur['end'])}; their lords signify "
                 + "; ".join(f"{p} {_nums(hs) if hs else 'no houses'}" for p, hs in cur["houses"].items())
                 + ", which brings " + (act(cur) or "no particular area") + " into focus.")
    lead = (f"For {who}, looking" if who else "Looking") + " at life as a whole: "
    parts = []
    for key, verb in (("Favorable", "supportive"), ("Mixed", "mixed"), ("Unfavorable", "difficult")):
        ns = list(dict.fromkeys(by_word[key]))
        if ns:
            v = "look" if len(ns) > 1 or ns[0] in PLURAL or ns[0] == "higher studies" else "looks"
            parts.append(f"{_join(ns)} {v} {verb}")
    B = [(lead + "; ".join(parts) + ".", 0)]
    if cur:
        aw = act(cur)
        B.append((f"Until {nat_date(cur['end'])}, " + (f"the strongest focus is on {aw}." if aw else
                                                       "no single area is strongly emphasised."), 0))
    if nxt:
        aw = act(nxt)
        if aw:
            B.append((f"After that, until {nat_date(nxt['end'])}, the focus moves to {aw}.", 2))
    diff = list(dict.fromkeys(by_word["Unfavorable"]))
    good = list(dict.fromkeys(by_word["Favorable"]))
    B.append((f"The areas that ask for more care are {_join(diff)}, so plan those with extra patience and "
              f"practical advice." if diff else
              "No area stands out as difficult, which gives a steady base to build on.", 0))
    B.append((f"Meanwhile, lean on {_join(good)} — that is where steady effort tends to pay off best." if good else
              "Meanwhile, steady effort and sensible planning matter more than any single date.", 0))
    B.append(("A specific question about any one area is best checked on its own, which also gives its timing.", 3))
    rel = (rot or {}).get("relation")
    follow = FU.ask_next(FU.GENERAL, None, relation=rel, kind="reading", age=r.get("age_for_followups"))
    rel_ok = rel if rel in FU.FAMILY else None
    close = _closing(None, follow, who, WHO_HI.get(rel or "", ""), 0, rel_ok)[0]
    B.append((close, 0))
    facts = {"rel": rel, "rot_house": (rot or {}).get("house"), "rel_family": rel_ok, "follow": follow[:2],
             "contexts": EVENT_CONTEXT,
             "cusps": [{"cusp": c["cusp"], "area": c["area"], "csl": c["csl"], "star_lord": c["star_lord"],
                        "star_houses": next(x for x in c["evaluations"][0]["levels"] if x["level"] == "STAR-LORD")["houses"],
                        "evaluations": [{k: e[k] for k in ("row_id", "grouping", "verdict", "levels")}
                                        for e in c["evaluations"]]} for c in r["cusps"]],
             "cur": {k: cur[k] for k in ("lords", "end", "houses", "activated")} if cur else None,
             "nxt": {k: nxt[k] for k in ("lords", "end", "houses", "activated")} if nxt else None}
    return {"areas": areas, "paragraph_a": " ".join(A), "paragraph_b": fit(B, fillers=FILL_EN), "who": who,
            "phrase": "General life reading", "technical": "nine-cusp sweep", "closing_question": close,
            "i18n": _localized(facts, "reading")}
