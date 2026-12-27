"""Hindi / Kannada rendering of the plain-language layer (deterministic, no LLM).

``plain.explain_event`` / ``explain_reading`` collect the facts they already used for the English text (verdict
class, houses, windows, flags, follow-ups ...) and call ``event_all`` / ``reading_all``; the result is stored as
``plain["i18n"] = {"hi": {...}, "kn": {...}}`` with the same keys as the English plain fields. The arc and the
selection logic are exactly those of the English text (RULES.md PL8-PL13); only the sentences come from the
language tables (whole sentences per language, never English word order).
"""
from __future__ import annotations

import re
from typing import Optional

from . import INDIC, cap, get, join, nat_date, nat_range, pick, planet, sign, table, tr

NEG = ("CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE", "NO")
POS = ("YES", "CONDITIONAL_LEAN_YES")


# ------------------------------------------------------------------ small helpers
def pgen(lang: str, p: str) -> str:
    return (getattr(table(lang), "PLANET_GEN", None) or {}).get(p) or planet(lang, p)


def meaning(h: int, ctx: Optional[str], lang: str) -> str:
    base, _, third = (ctx or "").partition("|")
    m = (get(lang, "HOUSE_CONTEXT", base) or {}).get(h) or get(lang, "HOUSE_GENERIC", h)
    if third:
        for a, b in table(lang).THIRD:
            m = m.replace(a, b)
    return m


def _uniq(xs):
    return list(dict.fromkeys(xs))


def themes(hs, ctx, lang) -> str:
    return join(lang, _uniq(meaning(h, ctx, lang) for h in hs))


def nums(hs, lang, form="gen") -> str:
    hs = _uniq(hs)
    return tr(lang, f"houses.{form}_{'one' if len(hs) == 1 else 'many'}", x=join(lang, [str(h) for h in hs]))


def themed(hs, ctx, lang, form="gen") -> str:
    hs = _uniq(hs)
    items = [tr(lang, "houses.item", h=h, m=meaning(h, ctx, lang)) for h in hs]
    return tr(lang, f"themed.{form}_{'one' if len(hs) == 1 else 'many'}", x=join(lang, items))


def effect(level: dict, ctx, lang, p: str) -> str:
    f, u, hs = level["favorable"], level["unfavorable"], level["houses"]
    if not hs:
        return tr(lang, "eff.no_houses", p=p)
    base = nums(hs, lang)
    one = lambda xs: len(_uniq(xs)) == 1
    fw = tr(lang, "eff.fav_one" if one(f) else "eff.fav_many", t=themed(f, ctx, lang, "nom")) if f else ""
    uw = tr(lang, "eff.unf_one" if one(u) else "eff.unf_many", t=themed(u, ctx, lang, "nom")) if u else ""
    if f and u:
        return tr(lang, "eff.both", p=p, base=base, fw=fw, uw=uw)
    if f:
        if set(f) == set(hs):
            return tr(lang, "eff.fav_all", p=p, base=base, t=themed(f, ctx, lang, "nom"))
        return tr(lang, "eff.fav", p=p, base=base, fw=fw)
    if u:
        if set(u) == set(hs):
            return tr(lang, "eff.unf_all", p=p, base=base, t=themed(u, ctx, lang, "nom"))
        return tr(lang, "eff.unf", p=p, base=base, uw=uw)
    return tr(lang, "eff.none", p=p, base=base)


def lords_words(rows, fav, unfav, ctx, lang) -> str:
    groups = {}
    for r in rows:
        groups.setdefault(r["planet"], {"levels": [], "houses": r["houses"]})["levels"].append(
            get(lang, "LEVEL_NAMES", r["level"]))
    parts = []
    for p, g in groups.items():
        fh = [h for h in g["houses"] if h in fav]
        uh = [h for h in g["houses"] if h in unfav]
        n = len(g["levels"])
        who = planet(lang, p) if n == 1 else (tr(lang, "lw.all3", p=planet(lang, p)) if n == 3 else
                                              tr(lang, "lw.two", p=planet(lang, p), levels=join(lang, g["levels"])))
        s = tr(lang, "lw.fav", who=who, t=themed(fh, ctx, lang)) if fh else tr(lang, "lw.none", who=who)
        if uh:
            s += tr(lang, "lw.also", t=themed(uh, ctx, lang))
        parts.append(s)
    return tr(lang, "lw.sep").join(parts)


def noun_of(eid: Optional[str], custom_label: Optional[str], rel: Optional[str], lang: str) -> str:
    T = table(lang)
    if custom_label is not None:
        v = getattr(T, "CUSTOM_NOUN", "{label}")
        v = (v[0].format(label=custom_label), v[1]) if isinstance(v, tuple) else v.format(label=custom_label)
    else:
        v = get(lang, "EVENT_NOUN", eid or "", eid or "")
    form, g = (v if isinstance(v, tuple) else (v, None))
    if rel:
        w = get(lang, "WHO", rel) or get(lang, "WHO", "custom")
        if lang == "en":
            return f"{form} for {w}"
        mark = (getattr(T, "GEN_MARK", None) or {}).get(g, "")
        return " ".join(x for x in (w, mark, form) if x)
    return form


def fit_lang(parts: list, lang: str, fillers: list) -> str:
    from ..plain import fit
    lo, hi = table(lang).B_RANGE
    return fit(parts, lo, hi, fillers=fillers)


def closing_text(follow: list, rel_family: Optional[str], variant: int, neg: bool, lang: str) -> tuple:
    """(closing question, [first two closing phrases]) in the language."""
    out = []
    for f in follow[:2]:
        q = get(lang, "Q", f["request"]["topic"])
        x = q[1] if q else f.get("closing", "")
        r = f["request"].get("relation")
        if rel_family and r == rel_family:
            x = tr(lang, "close.for_who", who=get(lang, "WHO", rel_family), x=x)
        out.append(x)
    q = pick(lang, "close.neg" if neg else "close.pos", variant, a=out[0], b=out[1])
    return cap(q), [x for x in out]


def _rng(a, b, lang):
    return nat_range(a, b, lang)


# ------------------------------------------------------------------ event analyses
def event_local(f: dict, lang: str) -> dict:
    code = f["code"]
    ctx = f["ctx"]                       # 'career' or 'career|3p'
    rel = f["rel"]
    who = get(lang, "WHO", rel) if rel else None
    noun = noun_of(f["event_id"], f["custom_label"], rel, lang)
    noun_self = noun_of(f["event_id"], f["custom_label"], None, lang)
    kind = "horary" if f["horary"] else ("rel" if rel else "self")
    chart, chart_in = get(lang, "CHART", kind)
    fmt = {"chart": chart, "chart_in": chart_in, "noun": noun}
    variant, adverse, pos, neg = f["variant"], f["adverse"], code in POS, code in NEG

    # ---------------- paragraph A
    A = []
    if f.get("rot_house"):
        A.append(tr(lang, "a.rotation", who=who, n=f["rot_house"]))
    if f["horary"]:
        A.append(tr(lang, "a.horary"))
    if f["adverse_event"]:
        A.append(tr(lang, "a.adverse"))
    csl, star, sub = f["csl"], f["star"], f["sub"]
    P = lambda p: planet(lang, p)
    A.append(tr(lang, "a.cusp", noun=noun_self if lang != "en" else noun, n=f["cusp"], sign=sign(lang, f["cusp_sign"]),
                csl=P(csl["planet"])))
    if star["planet"] == csl["planet"]:
        A.append(tr(lang, "a.own_star", csl=P(csl["planet"]), effect=effect(star, ctx, lang, tr(lang, "a.it"))))
    else:
        A.append(tr(lang, "a.in_star", csl=P(csl["planet"]), star_gen=pgen(lang, star["planet"]),
                    effect=effect(star, ctx, lang, P(star["planet"]))))
        if sorted(csl["houses"]) == sorted(star["houses"]):
            A.append(tr(lang, "a.csl_same", csl=P(csl["planet"]), star=P(star["planet"]),
                        star_gen=pgen(lang, star["planet"])))
        else:
            A.append(cap(tr(lang, "a.csl_effect", effect=effect(csl, ctx, lang,
                                                                tr(lang, "a.csl_self", csl=P(csl["planet"]))))))
    prev = f["prev"]
    sub_eff = (tr(lang, "a.sub_same", prev=P(prev), prev_gen=pgen(lang, prev)) if prev and sub["planet"] != prev
               else effect(sub, ctx, lang, tr(lang, "a.it")))
    A.append(tr(lang, "a.sub", csl_gen=pgen(lang, csl["planet"]), sub=P(sub["planet"]), effect=sub_eff,
                qual=get(lang, "QUALITY", f["qk"])[1]))
    for n in f["nodes"]:
        A.append(tr(lang, "a.node", node=P(n["node"]), deciding_gen=pgen(lang, n["deciding"]),
                    via=get(lang, "NODE_VIA", n["via"], n["via"])))
    v = f["verdict"]
    if code in ("YES", "NO", "CONDITIONAL_NEGATIVE"):
        A.append(tr(lang, f"a.add.{code}"))
    else:
        side = tr(lang, f"a.side.{code}")
        frame = ("sub_adjusted" if v["sub_adjusted"] else "contradiction" if v["contradiction"] else
                 "neutral" if v["star_state"] == "neutral" else "mixed")
        A.append(tr(lang, f"a.frame.{frame}", side=side))
    groups = {}
    for sp in f["supporting"]:
        groups.setdefault(sp["corroboration"], []).append(tr(lang, "a.cross_item", n=sp["cusp"]))
    for corr, cs in groups.items():
        key = f"a.cross.{corr}" if corr in ("corroborates", "does not corroborate") else "a.cross.mixed"
        A.append(pick(lang, key, 0 if len(cs) == 1 else 1, cs=join(lang, cs)))

    # flags
    flagsB, flagsA, keys = [], [], []
    for fl in f["flags"]:
        k = fl["key"]
        bt, at = get(lang, "FLAGS", k)
        if k == "retrograde_horary":
            d_until = (table(lang).DATEFMT["until"].format(a=nat_date(fl["date"], lang)) if fl.get("date")
                       else tr(lang, "until_far"))
            d_plain = nat_date(fl["date"], lang) if fl.get("date") else tr(lang, "until_far")
            flagsB.append(bt.format(d=d_until))
            flagsA.append(at.format(p=P(fl.get("planet") or ""), d=d_plain))
        elif k in ("barren", "badhaka"):
            ps = join(lang, [P(x) for x in fl.get("planets") or []]) or tr(lang, "a.chain_planet")
            flagsB.append(bt)
            flagsA.append(at.format(p=ps, h=tr(lang, "a.badhaka_house", n=fl.get("house") or 0)))
        else:
            flagsB.append(bt)
            flagsA.append(at.format(p=P(fl.get("planet") or "")))
        keys.append(k)
    A += flagsA

    # timing (A)
    t_index = len(A)
    tm = f["timing"]
    prim = tm.get("prim")
    if tm["status"] == "not_applicable":
        A.append(tr(lang, "a.t.na_no" if code == "NO" else "a.t.na"))
    elif tm["status"] == "coverage_failure":
        A.append(tr(lang, "a.t.coverage"))
    elif prim:
        d, b, a = [P(x) for x in prim["lords"]]
        txt = tr(lang, "a.t.primary", D=d, B=b, A=a, rng=_rng(prim["start"], prim["end"], lang),
                 lw=lords_words(prim["rows"], f["fav"], f["unfav"], ctx, lang),
                 sa=get(lang, "TIMING_STRENGTH_ASTRO", prim["code"], ""))
        if prim.get("clipped"):
            txt += tr(lang, "a.t.clipped", a=nat_date(prim["a_start"], lang), b=nat_date(prim["a_end"], lang))
        if prim.get("ua"):
            txt += tr(lang, "a.t.friction")
        A.append(txt)
        if tm.get("ref_lords"):
            A.append(tr(lang, "a.t.sookshma", lords=join(lang, [pgen(lang, x) for x in tm["ref_lords"][:3]])))
        if tm.get("rp") == "CONFIRMS":
            A.append(tr(lang, "a.t.rp_confirms"))
        elif tm.get("rp") == "CAUTION":
            A.append(tr(lang, "a.t.rp_caution"))
    else:
        o = tm.get("outside")
        if o:
            d, b, a = [P(x) for x in o["lords"]]
            A.append(tr(lang, "a.t.outside", D=d, B=b, A=a, rng=_rng(o["start"], o["end"], lang)))
        else:
            A.append(tr(lang, "a.t.none"))

    # ---------------- paragraph B
    if adverse and code in ("YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_LEAN_NO", "CONDITIONAL_NEGATIVE", "NO"):
        opening = tr(lang, f"open_adverse.{code}", **fmt)
    else:
        opening = pick(lang, f"open.{code}", variant, **fmt)
    opening = cap(opening)
    hw = themes(f["helping"], ctx, lang)
    ow = themes(f["opposing"], ctx, lang)
    qk = f["qk"]
    qb = get(lang, "QUALITY", qk)[0] if code != "CONDITIONAL_BALANCED" else get(lang, "QUALITY_IF", qk)
    base_ctx = (ctx or "").split("|")[0] or None
    tips = get(lang, "TIPS", base_ctx) or get(lang, "TIPS", None)
    tip, caution = tips[0], tips[1]

    timingB = []
    if tm["status"] == "not_applicable":
        if code != "NO":
            timingB.append((tr(lang, "b.no_promise"), 0))
    elif tm["status"] == "coverage_failure":
        timingB.append((tr(lang, "b.coverage"), 0))
    elif prim:
        rng = _rng(prim["start"], prim["end"], lang)
        tw = themes(prim["dfav"], ctx, lang)
        strength = get(lang, "WINDOW_STRENGTH", prim["code"]) or get(lang, "WINDOW_STRENGTH", "OTHER")
        timingB.append((tr(lang, "b.primary_themes" if tw else "b.primary", rng=rng, strength=strength, tw=tw), 0))
        if tm.get("r0"):
            timingB.append((tr(lang, "b.sookshma", rng=_rng(*tm["r0"], lang)), 3))
        if tm.get("sec"):
            timingB.append((tr(lang, "b.secondary", rng=_rng(*tm["sec"], lang)), 5))
        if tm.get("rp") == "CAUTION":
            timingB.append((tr(lang, "b.rp_caution"), 0))
    elif code != "NO":
        o = tm.get("outside")
        timingB.append((tr(lang, "b.none_outside", rng=_rng(o["start"], o["end"], lang)) if o
                        else tr(lang, "b.none_ever"), 0))

    watchB = []
    if f["blocked"]:
        for fb, k in zip(flagsB, keys):
            if k == "retrograde_horary":
                watchB.append((fb, 0))
    if adverse:
        if hw:
            watchB.append((tr(lang, "b.adv_push", hw=hw, tip=tip) if pos else tr(lang, "b.adv_pressure", hw=hw), 0))
        if ow:
            watchB.append((tr(lang, "b.adv_hold", ow=ow), 2))
    elif neg:
        if ow:
            watchB.append((tr(lang, "b.neg_against", ow=ow), 0))
    else:
        if ow:
            watchB.append((tr(lang, "b.watch", ow=ow, caution=caution), 0))
        if qb:
            watchB.append((qb, 2))
        for i, (fb, k) in enumerate(zip(flagsB, keys)):
            if k == "retrograde_horary":
                continue
            watchB.append((fb, 4 + i))
        if not ow and not qb and not flagsB:
            watchB.append((tr(lang, "b.nothing_against"), 2))

    if adverse:
        meanB = [(tr(lang, "b.adv_meanwhile", tip=tip) if not pos else tr(lang, "b.adv_prepare"), 0)]
    elif code == "NO":
        meanB = [(tr(lang, "b.no_meanwhile"), 0)]
    elif neg:
        meanB = [(tr(lang, "b.neg_meanwhile_hw", hw=hw) if hw else tr(lang, "b.neg_meanwhile"), 0)]
    else:
        lead = tr(lang, "b.lead_window" if prim else "b.lead_meanwhile")
        meanB = [(cap(tr(lang, "b.meanwhile_hw" if hw else "b.meanwhile", lead=lead, tip=tip, hw=hw)), 0)]

    close, closings = closing_text(f["follow"], f["rel_family"], variant, neg and not adverse, lang)
    conf = get(lang, "CONFIDENCE", f["confidence"], "")
    negf = neg and not adverse
    fillers = (list(pick_all(lang, "fill_neg")) if negf else []) + list(pick_all(lang, "fill"))
    B = fit_lang([(opening, 0)] + timingB + watchB + meanB + [(conf, 7), (close, 0)], lang, fillers)

    phrase = get(lang, "VERDICTS", code)
    out = {"phrase": phrase, "likelihood": get(lang, "LIKELIHOOD", code), "noun": noun,
           "timing_words": _rng(prim["start"], prim["end"], lang) if prim else None,
           "timing_sentences": [t for t, _ in timingB],
           "primary": ({"in_words": _rng(prim["start"], prim["end"], lang),
                        "strength": get(lang, "TIMING_STRENGTH", prim["code"], "")} if prim else None),
           "difficulties": (([qb] if qb else []) + flagsB
                            if code in ("YES", "CONDITIONAL_LEAN_YES", "CONDITIONAL_BALANCED") else []),
           "difficulties_astro": flagsA, "helping": hw, "opposing": ow, "confidence": conf,
           "blocked": ({"phrase": get(lang, "BLOCKED_PHRASE", None) or table(lang).BLOCKED_PHRASE,
                        "until": f["blocked"]} if f["blocked"] else None),
           "paragraph_a": " ".join(x for x in A if x), "paragraph_b": B, "closing_question": close,
           "practical_tip": tip, "ask_next_closing": closings, "lang": lang}

    pd = f.get("postdiction")
    if pd:
        pphrase, pwhy = get(lang, "POSTDICTION", pd["result"])
        when = nat_date(pd["date"], lang)
        prec = tr(lang, f"pd.prec.{pd['precision']}") if pd.get("precision") in ("month", "year") else ""
        strength_then = get(lang, "TIMING_STRENGTH", pd.get("dba_code"), "") if pd.get("dba_code") else ""
        PB = [(tr(lang, "pd.asked", noun=noun, when=when, prec=prec), 0),
              (tr(lang, "pd.result", phrase=pphrase, why=pwhy), 0),
              (tr(lang, "pd.strength", strength=strength_then) if strength_then else "", 3),
              (tr(lang, f"pd.advice.{pd['result']}"), 0),
              (tr(lang, "pd.general", noun=noun, phrase=phrase), 2),
              (tr(lang, "pd.habit"), 4),
              (closing_text(f["follow"], None, variant, False, lang)[0], 0)]
        b_text = fit_lang(PB, lang, list(pick_all(lang, "fill")))
        PA = A[:t_index]
        if pd.get("dba_lords"):
            d, b, a = [P(x) for x in pd["dba_lords"]]
            PA.append(tr(lang, "pd.a.dba", when=when, D=d, B=b, A=a,
                         lw=lords_words(pd["dba_rows"], f["fav"], f["unfav"], ctx, lang), strength=strength_then))
        if pd.get("sk_lord"):
            PA.append(tr(lang, "pd.a.sookshma", p=P(pd["sk_lord"]), t=themed(pd["sk_fav"], ctx, lang))
                      if pd.get("sk_fav") else tr(lang, "pd.a.sookshma_none", p=P(pd["sk_lord"])))
        out.update({"postdiction": {"result": pd["result"], "phrase": pphrase, "date_words": when},
                    "paragraph_a": " ".join(PA), "paragraph_b": b_text,
                    "closing_question": re.split(r"(?<=[.।])\s+", b_text)[-1]})
    return out


def pick_all(lang, key):
    from . import S
    v = S(lang, key)
    return v if isinstance(v, (list, tuple)) else [v]


def event_all(f: dict) -> dict:
    return {lang: event_local(f, lang) for lang in INDIC}


# ------------------------------------------------------------------ general reading
def reading_noun(row_id: str, cusp: int, grouping: str, lang: str) -> str:
    key = "gains" if (row_id == "wealth" and cusp == 11) else "higher_studies" if (row_id == "education" and cusp == 9) \
        else row_id
    return get(lang, "READING_NOUN", key) or grouping.lower()


def reading_local(f: dict, lang: str) -> dict:
    rel = f["rel"]
    who = get(lang, "WHO", rel) if rel else None
    P = lambda p: planet(lang, p)
    A, areas = [], []
    if f.get("rot_house"):
        A.append(tr(lang, "rd.a.rotation", who=who, n=f["rot_house"]))
    A.append(tr(lang, "rd.a.intro"))
    by_word = {"Favorable": [], "Mixed": [], "Unfavorable": []}
    row_of = {}
    for c in f["cusps"]:
        verdicts, bits = [], []
        for e in c["evaluations"]:
            row_of[(c["cusp"], e["grouping"])] = e["row_id"]
            ctx_e = (f["contexts"].get(e["row_id"]) or "") + ("|3p" if rel else "")
            noun = reading_noun(e["row_id"], c["cusp"], e["grouping"], lang)
            by_word[e["verdict"]].append(noun)
            helping = [h for x in e["levels"] for h in x["favorable"]]
            opposing = [h for x in e["levels"] for h in x["unfavorable"]]
            hw, ow = themes(helping, ctx_e, lang), themes(opposing, ctx_e, lang)
            word = get(lang, "AREA_WORDS", e["verdict"])
            if e["verdict"] == "Favorable" and hw:
                bits.append(tr(lang, "rd.area.fav", noun=noun, word=word, hw=hw))
            elif e["verdict"] == "Unfavorable" and ow:
                bits.append(tr(lang, "rd.area.unf", noun=noun, word=word, ow=ow))
            elif hw and ow:
                bits.append(tr(lang, "rd.area.both", noun=noun, word=word, hw=hw, ow=ow))
            else:
                bits.append(tr(lang, "rd.area.plain", noun=noun, word=word))
            verdicts.append(tr(lang, "rd.a.verdict", noun=noun, word=word))
        st = c["star_houses"]
        A.append(tr(lang, "rd.a.cusp" if st else "rd.a.cusp_none", n=c["cusp"], csl=P(c["csl"]), star=P(c["star_lord"]),
                    star_gen=pgen(lang, c["star_lord"]), nums=nums(st, lang) if st else "",
                    verdicts=join(lang, verdicts)))
        end = "।" if lang == "hi" else "."
        areas.append({"cusp": c["cusp"], "area": get(lang, "AREA_NAMES", c["cusp"]) or c["area"],
                      "words": [get(lang, "AREA_WORDS", e["verdict"]) for e in c["evaluations"]],
                      "sentence": cap("; ".join(bits)) + end})

    def act(d):
        return join(lang, _uniq(reading_noun(row_of.get((x["cusp"], x["grouping"]), ""), x["cusp"], x["grouping"], lang)
                                for x in d["activated"]))
    cur, nxt = f.get("cur"), f.get("nxt")
    if cur:
        d, b, a = [P(x) for x in cur["lords"]]
        items = [tr(lang, "rd.a.lord_item", p=P(p), nums=nums(hs, lang, "nom") if hs else tr(lang, "rd.a.no_houses"))
                 for p, hs in cur["houses"].items()]
        aw = act(cur)
        A.append(tr(lang, "rd.a.current" if aw else "rd.a.current_none", D=d, B=b, A=a, end=nat_date(cur["end"], lang),
                    list=tr(lang, "lw.sep").join(items), act=aw))
    lead = tr(lang, "rd.lead_who", who=who) if who else tr(lang, "rd.lead")
    parts = []
    for key in ("Favorable", "Mixed", "Unfavorable"):
        ns = _uniq(by_word[key])
        if ns:
            parts.append(tr(lang, "rd.part", list=join(lang, ns), word=get(lang, "AREA_WORDS", key)))
    end = "।" if lang == "hi" else "."
    B = [(cap(lead + "; ".join(parts)) + end, 0)]
    if cur:
        aw = act(cur)
        B.append((tr(lang, "rd.current" if aw else "rd.current_none", end=nat_date(cur["end"], lang), aw=aw), 0))
    if nxt:
        aw = act(nxt)
        if aw:
            B.append((tr(lang, "rd.next", end=nat_date(nxt["end"], lang), aw=aw), 2))
    diff, good = _uniq(by_word["Unfavorable"]), _uniq(by_word["Favorable"])
    B.append((tr(lang, "rd.care", x=join(lang, diff)) if diff else tr(lang, "rd.care_none"), 0))
    B.append((tr(lang, "rd.good", x=join(lang, good)) if good else tr(lang, "rd.good_none"), 0))
    B.append((tr(lang, "rd.specific"), 3))
    close, _ = closing_text(f["follow"], f["rel_family"], 0, False, lang)
    B.append((close, 0))
    return {"areas": areas, "paragraph_a": " ".join(A), "paragraph_b": fit_lang(B, lang, list(pick_all(lang, "fill"))),
            "phrase": tr(lang, "rd.phrase"), "closing_question": close, "lang": lang}


def reading_all(f: dict) -> dict:
    return {lang: reading_local(f, lang) for lang in INDIC}
