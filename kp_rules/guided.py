"""The guided reading (owner's redesign): an answer as five short titled parts the client actually reads.

  1. The short answer (+ a "line to remember" pull-quote)  2. When (a three-beat road)
  3. What your chart is really saying (the tension)       4. What you can do (two steps)
  5. There is more here (teasers for the six "Ask next" questions, computed separately by ``teasers``)

Deterministic: every fact comes from the engine's analysis (verdict class, windows, supporting / opposing houses);
only the sentences are chosen, from kp_rules/i18n/guided_<lang>.py, with a stable variant per (client, event,
anchor date). Languages: en, hinglish, hi, kn. See RULES.md "Guided reading".
"""
from __future__ import annotations

import hashlib
import re
from datetime import date
from typing import Optional

from . import followups as FU
from .plain import EVENT_CONTEXT, EVENT_NOUN, WANTED_ADVERSE, WHO, merged_refined, nat_range, nat_range_hi, WHO_HI

GLANGS = ("en", "hinglish", "hi", "kn")
NEG = ("CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE", "NO")

# every event belongs to one life area (tracker, Ask opener); questions about a relative count as "family"
EVENT_AREA = {
    "health_good": "health", "disease": "health", "surgery": "health", "recovery": "health",
    "longevity_threat": "health", "salary_increase": "money", "loan_approval": "money", "wealth": "gains",
    "legal_victory": "gains", "legal_defeat": "gains", "property_purchase": "home", "property_sale": "home",
    "vehicle_purchase": "home", "childbirth": "children", "childbirth_female": "children",
    "childbirth_male": "children", "education": "children", "exam_pass": "children", "marriage": "marriage",
    "divorce": "marriage", "love_relationship": "marriage", "second_marriage": "marriage", "career": "career",
    "job_change": "career", "promotion": "career", "job_loss": "career", "government_job": "career",
    "business_start": "career", "foreign_travel": "travel", "foreign_settlement": "travel",
    "spiritual_progress": "spirit",
}
AREAS = ["health", "money", "home", "children", "marriage", "career", "gains", "travel", "family", "spirit"]
OPENER_AREAS = ["career", "marriage", "home", "money", "health", "children", "travel", "gains"]
# starter topics per area (first = the "Next" question of the tracker)
AREA_TOPICS = {
    "health": ["health_good", "recovery", "disease", "surgery", "spiritual_progress", "general_reading"],
    "money": ["salary_increase", "wealth", "loan_approval", "promotion", "property_purchase", "business_start"],
    "home": ["property_purchase", "vehicle_purchase", "property_sale", "loan_approval", "wealth", "foreign_settlement"],
    "children": ["education", "exam_pass", "childbirth", "health_good", "foreign_travel", "general_reading"],
    "marriage": ["marriage", "love_relationship", "childbirth", "divorce", "second_marriage", "property_purchase"],
    "career": ["career", "job_change", "promotion", "salary_increase", "government_job", "business_start"],
    "gains": ["wealth", "legal_victory", "salary_increase", "property_purchase", "loan_approval", "business_start"],
    "travel": ["foreign_travel", "foreign_settlement", "job_change", "education", "career", "wealth"],
    "family": ["general_reading", "marriage", "childbirth", "health_good", "property_purchase", "wealth"],
    "spirit": ["spiritual_progress", "health_good", "general_reading", "foreign_travel", "education", "career"],
}


def table(lang: str):
    from .i18n import guided_en, guided_hi, guided_hinglish, guided_kn
    return {"en": guided_en, "hinglish": guided_hinglish, "hi": guided_hi, "kn": guided_kn}[lang]


def seed_of(*parts) -> int:
    return int(hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:8], 16)


def _pick(xs, seed: int, salt: int = 0):
    if not isinstance(xs, (list, tuple)):
        return xs
    return xs[(seed + salt * 7919) % len(xs)]


def with_name(text: str, name: Optional[str]) -> str:
    """Fill {name}; without a name the vocative is removed and the sentence still reads."""
    if name:
        return text.replace("{name}", name)
    t = re.sub(r",?\s*\{name\}\s*,?", " ", text)
    t = re.sub(r"\s+([.,:;?!—])", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    t = re.sub(r"^(\s*)([a-z])", lambda m: m.group(1) + m.group(2).upper(), t)
    return t.replace(" .", ".")


def _rng(a, b, lang):
    if lang == "en":
        return nat_range(a, b)
    if lang == "hinglish":
        return nat_range_hi(a, b)
    from .i18n import nat_range as lnr
    return lnr(a, b, lang)


def _date(iso, lang):
    from .i18n import nat_date
    from .plain import nat_date as end
    return end(iso) if lang in ("en", "hinglish") else nat_date(iso, lang)


def matter_of(a: dict, lang: str) -> str:
    e = a.get("event") or {}
    eid = e.get("event_id")
    rot = (a.get("input_lock") or {}).get("rotation_detail") or {}
    rel = rot.get("relation")
    custom = (e.get("label") or "this event").strip() if e.get("custom") else None
    if lang == "en":
        n = custom or EVENT_NOUN.get(eid or "", (e.get("label") or "this event").lower())
        return f"{n} for {WHO.get(rel, 'the person this question is about')}" if rel else n
    if lang == "hinglish":
        n = custom or re.sub(r"^(?:a|an|the) ", "", EVENT_NOUN.get(eid or "", "this event"))
        n = table("hinglish").NOUN.get(eid, n) if not custom else n
        return f"{WHO_HI.get(rel, 'jis vyakti ke baare mein sawaal hai')} ke liye {n}" if rel else n
    from .i18n.render import noun_of
    return noun_of(eid, custom, rel, lang)


def _themes(hs, ctx, T, n=2) -> list:
    """The two most frequent houses of a side, as plain human phrases."""
    counts = {}
    for h in hs:
        counts[h] = counts.get(h, 0) + 1
    order = sorted(counts, key=lambda h: (-counts[h], h))
    out = []
    for h in order:
        p = (T.THEME_CTX.get(ctx or "", {}) or {}).get(h) or T.THEME[h]
        if p not in out:
            out.append(p)
        if len(out) == n:
            break
    return out


def _and(xs, T) -> str:
    return xs[0] if len(xs) == 1 else f"{xs[0]}{T.AND}{xs[1]}"


def build(a: dict, lang: str, name: Optional[str] = None, seed: int = 0) -> Optional[dict]:
    """The guided reading of one event analysis in one language, or None for a general reading."""
    if a.get("kind") == "general_reading" or not a.get("verdict"):
        return None
    T = table(lang)
    e, tm = a["event"], a.get("timing") or {}
    code = a["verdict"]["code"]
    unwanted = bool(e.get("adverse")) and e.get("event_id") not in WANTED_ADVERSE
    matter = matter_of(a, lang)
    ctx = EVENT_CONTEXT.get(e.get("event_id") or "") or EVENT_CONTEXT.get(e.get("row_id") or "")
    prim = tm.get("primary") if tm.get("status") == "computed" else None
    when = _rng(prim["window_start"], prim["window_end"], lang) if prim else None
    def fill(s):
        t = with_name(s.replace("{matter_cap}", matter[:1].upper() + matter[1:]).replace("{matter}", matter), name)
        return t[:1].upper() + t[1:]

    # 1. short answer + line to remember
    bank = T.SHORT_UNWANTED if unwanted else T.SHORT
    short = fill(_pick(bank[code], seed, 1))
    if unwanted:
        line = T.LINE[f"U_{code}"]
    elif code in ("YES", "CONDITIONAL_LEAN_YES") and when:
        line = T.LINE[f"{code}_dated"].replace("{when}", when)
    else:
        line = T.LINE[code]

    tilt = None                                             # balanced: say which way the scale tips (English table only)
    if code == "CONDITIONAL_BALANCED" and hasattr(T, "TILT"):
        net = ((a["verdict"].get("weighting") or {}).get("net")) or 0
        tilt = T.TILT[("u_" if unwanted else "") + ("plus" if net > 0 else "minus" if net < 0 else "zero")]
        line = tilt[1]
        if when and hasattr(T, "BAL_WHEN"):
            line = T.BAL_WHEN["u_line" if unwanted else "line"].replace("{tilt}", tilt[1]).replace("{when}", when)

    # 2. when
    W = T.WHEN
    road = []
    if prim:
        anchor = str(tm.get("range_start") or tm.get("anchor") or "")[:10]
        start = prim["window_start"][:10]
        running = bool(anchor) and start <= anchor
        if unwanted:
            road.append(_pick(W["care_main"], seed, 2).replace("{when}", when))
        else:
            road.append(T.BAL_WHEN["road"] if tilt and hasattr(T, "BAL_WHEN") else _pick(W["road"], seed, 3))
            if running:
                road.append(_pick(W["running"], seed, 4).replace("{when}", when))
            else:
                road.append(_pick(W["ready"], seed, 5).replace("{start}", _date(start, lang)))
                road.append(_pick(W["main"], seed, 6).replace("{when}", when))
        ref = (tm.get("sookshma") or {}).get("refined") or []
        if ref and not unwanted:
            r0 = merged_refined(ref)[0]
            if _rng(r0[0], r0[1], lang) != when:                # the focus adds nothing when it is the whole window
                road.append(_pick(W["circle"], seed, 7).replace("{when}", _rng(r0[0], r0[1], lang)))
        sec = sorted([p for p in tm.get("periods") or [] if p.get("label") == "SECONDARY WINDOW"],
                     key=lambda p: p["window_start"])[:1]
        if sec and not unwanted:
            road.append(_pick(W["secondary"], seed, 8).replace("{when}", _rng(sec[0]["window_start"],
                                                                                 sec[0]["window_end"], lang)))
    elif tm.get("status") == "coverage_failure":
        road.append(_pick(W["coverage"], seed, 9))
    elif tm.get("status") == "computed" and tm.get("outside_range") and code not in NEG:
        o = tm["outside_range"]
        road.append(_pick(W["outside"], seed, 9).replace("{when}", _rng(o["start"], o["end"], lang)))
    elif tm.get("status") == "computed" and code not in NEG:
        road.append(_pick(W["none_later"], seed, 9))
    else:
        road.append(_pick(W["none_no" if code in ("NO", "CONDITIONAL_NEGATIVE") else "none_weighed"], seed, 9))

    # 3. tension
    levels = (a.get("chain") or {}).get("levels") or []
    helping = [h for x in levels for h in x.get("favorable", [])]
    opposing = [h for x in levels for h in x.get("unfavorable", [])]
    fa, fb = _themes(helping, ctx, T), _themes(opposing, ctx, T)
    tension = []
    if fa:
        tension.append(_pick(T.TENSION["for_unwanted" if unwanted else "for"], seed, 10).replace("{a}", _and(fa, T)))
    else:
        tension.append(_pick(T.TENSION["nothing_for"], seed, 10))
    if fb:
        tension.append(_pick(T.TENSION["against_unwanted" if unwanted else "against"], seed, 11).replace("{b}", _and(fb, T)))
        if fa:
            tension.append(tilt[2] if tilt else _pick(T.TENSION[f"bal.{code}"], seed, 12))
    else:
        tension.append(_pick(T.TENSION["nothing_against"], seed, 11))

    # 4. what you can do
    if unwanted and code in ("YES", "CONDITIONAL_LEAN_YES"):
        steps = list(T.DO["UNWANTED_POS"])
    elif code in NEG and not unwanted:
        steps = [s.replace("{matter}", matter) for s in T.DO["NEG"]]
    else:
        steps = list(T.DO.get(ctx) or T.DO[None])

    parts = [{"key": "short", "title": T.TITLES["short"], "sentences": [short] + ([tilt[0]] if tilt else []), "line": line},
             {"key": "when", "title": T.TITLES["when"], "sentences": road},
             {"key": "tension", "title": T.TITLES["tension"], "sentences": tension},
             {"key": "do", "title": T.TITLES["do"], "steps": steps},
             {"key": "more", "title": T.TITLES["more"],
              "lead": T.MORE["lead_plain"].replace("{category}", T.AREA[EVENT_AREA.get(e.get("event_id"), "family")][1])}]
    return {"lang": lang, "class": code, "unwanted": unwanted, "area": EVENT_AREA.get(e.get("event_id"), "family"),
            "parts": parts, "text": " ".join([short] + ([tilt[0]] if tilt else []) + road + tension)}


def build_all(a: dict, name: Optional[str] = None, seed: int = 0) -> Optional[dict]:
    if a.get("kind") == "general_reading" or not a.get("verdict"):
        return None
    return {lang: build(a, lang, name, seed) for lang in GLANGS}


def seed_for(client_id, a: dict) -> int:
    tm = a.get("timing") or {}
    return seed_of(client_id or 0, (a.get("event") or {}).get("event_id") or "custom", tm.get("anchor") or "")


# ------------------------------------------------------------------ part 5: teasers
def tag_of(code: Optional[str], dated: bool, topic: str) -> str:
    """A truthful intrigue tag that never reveals the answer."""
    if topic == FU.GENERAL:
        return "overview"
    if dated:
        return "dated"
    if code in ("YES", "NO"):
        return "clear"
    if code == "CONDITIONAL_BALANCED":
        return "balanced"
    if code in ("CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE"):
        return "caution"
    return "story"


def teasers(chart: dict, items: list, analyze, area: str, seed: int = 0) -> dict:
    """items = ask_next entries; analyze(topic, relation) -> analysis. Tags and the lead-in in every language."""
    out, n_clear, n_dated = [], 0, 0
    for it in items:
        rq = it.get("request") or {}
        topic = rq.get("topic")
        if topic == FU.GENERAL:
            out.append({"id": it["id"], "tag": "overview"})
            continue
        try:
            an = analyze(topic, rq.get("relation"))
        except Exception:                                 # e.g. a childbirth question without a gender
            out.append({"id": it["id"], "tag": None})
            continue
        code = an["verdict"]["code"]
        tm = an.get("timing") or {}
        dated = bool(tm.get("status") == "computed" and tm.get("primary"))
        tag = tag_of(code, dated, topic)
        n_clear += tag == "clear"                          # each question is counted once, under the tag it shows
        n_dated += tag == "dated"
        out.append({"id": it["id"], "tag": tag})
    lead, tags = {}, {}
    for lang in GLANGS:
        T = table(lang)
        tpl = (_pick(T.MORE["lead"], seed, 13) if n_clear and n_dated else T.MORE["lead_dated"] if n_dated
               else T.MORE["lead_clear"] if n_clear else T.MORE["lead_plain"])
        lead[lang] = tpl.replace("{category}", T.AREA[area][1]).replace("{n_clear}", str(n_clear)) \
            .replace("{n_dated}", str(n_dated))
        if lang == "en":                                   # singular agreement: "1 has", "1 comes"
            lead[lang] = lead[lang].replace(" 1 have ", " 1 has ").replace(" 1 come ", " 1 comes ")
        tags[lang] = {k[4:]: v for k, v in T.MORE.items() if k.startswith("tag.")}
    return {"items": out, "lead": lead, "tags": tags, "n_clear": n_clear, "n_dated": n_dated}


# ------------------------------------------------------------------ "Your reading so far" + Ask opener
def explore(entries: list, age: Optional[float], name: Optional[str]) -> dict:
    """Areas explored (from journal entries), the next invitation and the opener tiles, in every language."""
    done = set()
    for e in entries:
        opts = e.get("options") or {}
        if opts.get("rotation") or opts.get("rotation_label"):
            done.add("family")
        a = EVENT_AREA.get(e.get("event_id") or "")
        if a:
            done.add(a)
    areas = []
    for k in AREAS:
        topics = FU.age_filter(AREA_TOPICS[k], age) if age is not None else list(AREA_TOPICS[k])
        topics = [t for t in topics if t in AREA_TOPICS[k] or t == FU.GENERAL]
        if not topics:
            continue
        areas.append({"id": k, "explored": k in done, "topics": topics[:6],
                      "starters": [FU.entry(t) for t in topics[:6]]})
    nxt = next((x for x in areas if not x["explored"]), None)
    loc = {}
    for lang in GLANGS:
        T = table(lang)
        n = sum(1 for x in areas if x["explored"])
        loc[lang] = {"title": T.TRACK["title"], "count": T.TRACK["count"].replace("{n}", str(n)).replace("{total}", str(len(areas))),
                     "next": (T.TRACK["next"].replace("{area}", T.AREA[nxt["id"]][0]).replace("{invite}", T.AREA[nxt["id"]][2])
                              if nxt else T.TRACK["all"]),
                     "opener": with_name(T.TRACK["opener"], name) if name else T.TRACK["opener_noname"],
                     "start": T.TRACK["start"], "names": {k: T.AREA[k][0] for k in AREAS}}
    return {"areas": areas, "explored": [x["id"] for x in areas if x["explored"]], "total": len(areas),
            "next": nxt["id"] if nxt else None, "opener": [x["id"] for x in areas if x["id"] in OPENER_AREAS][:8],
            "i18n": loc}
