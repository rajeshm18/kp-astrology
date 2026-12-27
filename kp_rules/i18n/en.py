"""English reference for the Hindi / Kannada tables (keys, placeholders, fallback text).

The English answers themselves are NOT produced from this file - they come, unchanged, from plain.py,
followups.py, daily.py, muhurat.py, yearly.py and batch3_text.py. This file only (1) defines which keys the
hi.py / kn.py tables must have (tests check key and placeholder parity) and (2) gives the English sentence a
Hindi or Kannada answer falls back to if a key is ever missing there.
"""

LANG = "en"
NAME = "English"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
MONTH_PATTERNS = [[m] for m in MONTHS]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
PLANETS = {p: p for p in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu", "Fortuna")}
PLANET_GEN = {p: f"{p}'s" for p in PLANETS}
SIGNS = {s: s for s in ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius",
                        "Capricorn", "Aquarius", "Pisces")}
NAKSHATRAS = {n: n for n in ("Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra", "Punarvasu",
                             "Pushya", "Ashlesha", "Magha", "Purva Phalguni", "Uttara Phalguni", "Hasta", "Chitra",
                             "Swati", "Vishakha", "Anuradha", "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha",
                             "Shravana", "Dhanishta", "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada",
                             "Revati")}
LIST_SEP = ", "
AND = " and "
AND_ALT = " and "
OR = " or "
TEXT_FIXES = []
DATEFMT = {
    "date": "{d} {m} {y}", "month_year": "{m} {y}", "weekday_date": "{w} {date}",
    "on": "on {a}", "short": "from {a} to {b}", "short_same_year": "from {d1} {m1} to {d2} {m2} {y}",
    "during": "during {m} {y}", "long": "between {a} and {b}", "until": "until {a}",
    "from_early": "early {m}", "from_mid": "mid-{m}", "from_late": "late {m}",
    "from_early_y": "early {m} {y}", "from_mid_y": "mid-{m} {y}", "from_late_y": "late {m} {y}",
    "to_early_y": "early {m} {y}", "to_mid_y": "mid-{m} {y}", "to_late_y": "late {m} {y}",
}
B_RANGE = (120, 180)


def __getattr__(name):
    """The structured English tables are the originals in the rule modules (loaded on first use)."""
    from .. import batch3_text as T, daily as D, followups as FU, muhurat as M, plain as P, reading as R, yearly as Y
    tables = {
        "AREA_NAMES": {c: a for c, a, _ in R.AREAS},
        "VERDICTS": {k: v[0] for k, v in P.VERDICTS.items()}, "LIKELIHOOD": P.LIKELIHOOD,
        "BLOCKED_PHRASE": P.BLOCKED_PHRASE, "POSTDICTION": P.POSTDICTION, "CONFIDENCE": P.CONFIDENCE,
        "TIMING_STRENGTH": P.TIMING_STRENGTH,
        "WINDOW_STRENGTH": {"STRONG": "a strong window", "MODERATE": "a reasonably supportive window",
                            "WEAK": "the best on offer, though only a modest one", "OTHER": "a supportive window"},
        "TIMING_STRENGTH_ASTRO": P.TIMING_STRENGTH_ASTRO, "QUALITY": P.QUALITY, "QUALITY_IF": P.QUALITY_IF,
        "FLAGS": P.FLAGS, "HOUSE_GENERIC": P.HOUSE_GENERIC, "HOUSE_CONTEXT": P.HOUSE_CONTEXT,
        "THIRD": [("your own", "their own"), ("yourself", "themselves")],
        "EVENT_NOUN": P.EVENT_NOUN, "WHO": P.WHO,
        "CHART": {"self": ("your chart", "your chart"), "rel": ("the chart", "the chart"),
                  "horary": ("the chart cast for your question", "the chart cast for your question")},
        "TIPS": {k: v[:2] for k, v in P.TIPS.items()}, "AREA_WORDS": P.AREA_WORDS,
        "READING_NOUN": {**P.READING_NOUN, "gains": "gains and wishes", "higher_studies": "higher studies"},
        "LEVEL_NAMES": {"D": "mahadasha", "B": "bhukti", "A": "antara"},
        "NODE_VIA": {k: k for k in ("conjunction", "aspect", "star lord", "sign lord")},
        "Q": {k: (v[0], v[2]) for k, v in FU.Q.items()},
        "CHIP": D.CHIP, "GOOD_FOR": D.GOOD_FOR, "CARE_PHRASE": D.CARE_PHRASE,
        "CARE_AREA": {8: "sudden changes", 12: "spending"},
        "MUHURAT_TYPES": {k: (v["label"], v["noun"]) for k, v in M.TYPES.items()},
        "MUHURAT_LABEL": {k: k for k in M.LABEL_WORDS}, "MUHURAT_LABEL_WORDS": M.LABEL_WORDS,
        "EVENT_TITLE": Y.EVENT_TITLE, "HOUSE_TIP": Y.HOUSE_TIP, "HEALTH_TIP": Y.HEALTH_TIP,
        "MATCH": {"BAND": T.BAND, "BAND_NOTE": T.BAND_NOTE, "HARMONY": T.HARMONY, "LINK_STATE": T.LINK_STATE,
                  "LINK_VERB": T.LINK_VERB, "PART_TITLE": T.PART_TITLE, "OPEN": T.OPEN, "NOT_KIND": T.NOT_KIND,
                  "WHEN_OVERLAP": T.WHEN_OVERLAP, "WHEN_OVERLAP_MORE": T.WHEN_OVERLAP_MORE,
                  "WHEN_SEPARATE": T.WHEN_SEPARATE, "WHEN_ONE": T.WHEN_ONE, "WHEN_NONE": T.WHEN_NONE,
                  "WATCH": T.WATCH, "HELP": T.HELP, "CLOSE": T.CLOSE, "WHO_ONE": T.WHO_ONE, "WHO_BOTH": T.WHO_BOTH,
                  "BASIS": {**T.BASIS, "who_item": "{name}'s promise ({phrase})"}},
    }
    if name in tables:
        return tables[name]
    raise AttributeError(name)

STRINGS = {
    "open.YES": ["{chart} speaks warmly about {noun}: it is clearly indicated, with the main signs lined up behind it.",
                 "Here is the encouraging part first — {noun} is clearly indicated in {chart}.",
                 "On {noun}, the answer is a heartening one: it is clearly indicated, and the signs point firmly in "
                 "its favour."],
    "open.CONDITIONAL_LEAN_YES": [
        "{chart} says yes to {noun} — it looks likely, with some conditions, and it asks for a little patience.",
        "There is real support for {noun} in {chart}: it looks likely, with some conditions, rather than "
        "straightforward.",
        "On {noun}, {chart} leans towards yes — likely, with some conditions — and it rewards steady effort more "
        "than haste."],
    "open.CONDITIONAL_BALANCED": [
        "On {noun}, {chart} is honestly in two minds: the answer is uncertain — evenly balanced between what helps "
        "and what holds it back.",
        "{chart} does not lean either way on {noun} yet; the answer is uncertain — evenly balanced.",
        "The honest picture for {noun} is uncertain — evenly balanced, with help and hindrance in equal measure."],
    "open.CONDITIONAL_LEAN_NO": [
        "Honestly, {noun} looks unlikely at present: the factors against it outweigh those in its favour.",
        "{chart} is cautious about {noun} — it looks unlikely at present, because what holds it back is stronger "
        "than what helps.",
        "On {noun}, the kind but honest answer is that it looks unlikely at present."],
    "open.CONDITIONAL_NEGATIVE": [
        "Honestly, {noun} looks very unlikely, and it is wiser not to build plans around it.",
        "{chart} points away from {noun}: it looks very unlikely, with only a faint opening.",
        "On {noun}, the honest answer is that it looks very unlikely, so it is wiser not to plan around it."],
    "open.NO": ["The honest answer on {noun} is that it is not indicated in {chart}, so it is best not to build plans "
                "around it.",
                "{chart} does not point towards {noun} — it is not indicated, and you deserve a straight answer.",
                "On {noun}, {chart} gives a clear answer: it is not indicated, so it is best not to plan around it."],
    "open_adverse.YES": "This needs calm handling: {noun} is clearly indicated in {chart_in}, so it is wise to prepare "
                        "rather than worry.",
    "open_adverse.CONDITIONAL_LEAN_YES": "{chart_in} shows {noun} as likely, with some conditions — a reason to prepare "
                                         "calmly, not to worry.",
    "open_adverse.CONDITIONAL_LEAN_NO": "There is reassurance here: {noun} looks unlikely at present.",
    "open_adverse.CONDITIONAL_NEGATIVE": "Reassuringly, {noun} looks very unlikely in {chart_in}.",
    "open_adverse.NO": "Reassuringly, {noun} is not indicated in {chart_in}.",
    "b.no_promise": "Because the chart gives no clear promise, no particular dates can be pointed out.",
    "b.coverage": "The period you asked about is too far away for the chart's time cycles, so no dates can be "
                  "suggested.",
    "b.primary": "The most supportive time falls {rng} — {strength}.",
    "b.primary_themes": "The most supportive time falls {rng} — {strength}, when {tw} line up together.",
    "b.sookshma": "Inside it, the stretch {rng} stands out most.",
    "b.secondary": "Another supportive stretch comes {rng}.",
    "b.rp_caution": "Treat these dates with a little caution.",
    "b.none_outside": "Within the period you asked about there is no clearly supportive time; the nearest comes {rng}, "
                      "after that period.",
    "b.none_ever": "Within the period you asked about there is no clearly supportive time, and none follows later "
                   "either.",
    "b.adv_push": "What pushes towards it is {hw}, so it helps to {tip}.",
    "b.adv_pressure": "Some pressure still comes from {hw}, so ordinary care remains sensible.",
    "b.adv_hold": "What holds it back is {ow}.",
    "b.neg_against": "What weighs against it is {ow}.",
    "b.watch": "What to watch: {ow} can pull the other way, {caution}.",
    "b.nothing_against": "Nothing in the chart works strongly against it, so steady, sensible effort is the main thing "
                         "it asks of you.",
    "b.adv_meanwhile": "In the meantime, it helps to {tip}.",
    "b.adv_prepare": "Take it as a signal to prepare and take sensible precautions, not as a cause for alarm.",
    "b.no_meanwhile": "It is wiser to put your energy where the chart is more open.",
    "b.neg_meanwhile": "Meanwhile, keep other options open and put your energy where the chart is more open.",
    "b.neg_meanwhile_hw": "Meanwhile, keep other options open and put your energy where the chart is more open; what "
                          "support there is comes from {hw}.",
    "b.lead_window": "Before that window, ",
    "b.lead_meanwhile": "Meanwhile, ",
    "b.meanwhile": "{lead}it helps to {tip}.",
    "b.meanwhile_hw": "{lead}it helps to {tip} — the chart's support comes from {hw}.",
    "close.pos": ["Would you like to know {a}, or {b}?", "Shall we check {a}, or {b}?",
                  "Would it help to see {a}, or {b}?"],
    "close.neg": ["Would you like to see what the chart does favour — for example {a}, or {b}?",
                  "Shall we turn to what is more open for you, such as {a}, or {b}?"],
    "close.for_who": "{x} for {who}",
    "fill": ["Every chart has its own rhythm, and this reading is meant to help you plan with a clear head rather "
             "than to decide for you.",
             "Take what fits your situation and weigh it alongside practical advice from people you trust."],
    "fill_neg": ["A clear answer like this can still be useful, because it lets you plan on firm ground instead of "
                 "waiting on a single outcome."],
    "until_far": "until a date beyond the next 400 days",
    "a.rotation": "Because the question is about {who}, the chart is turned so that the {n}th house is read as their "
                  "1st; every house below is counted from there.",
    "a.horary": "This is a horary (prashna) chart, cast from the number given at the moment of the question.",
    "a.adverse": "For this question the 'supporting' houses are the ones that bring the unwanted event about.",
    "a.cusp": "KP judges {noun} from the {n}th house cusp, which falls in {sign}; its sub lord is {csl}.",
    "a.own_star": "{csl} is placed in its own star, so it is also the star lord that has the deciding say: {effect}.",
    "a.in_star": "{csl} is placed in the star of {star_gen}, and this star lord has the deciding say: {effect}.",
    "a.csl_same": "{csl} itself signifies the same houses as {star_gen}, which reinforces it.",
    "a.csl_effect": "{effect}.",
    "a.csl_self": "{csl} itself",
    "a.it": "it",
    "a.sub": "The sub lord of {csl_gen}, {sub}, shows how the matter unfolds: {effect}, {qual}.",
    "a.sub_same": "it signifies the same houses as {prev_gen}",
    "a.node": "{node} works here as an agent of {deciding_gen} (by {via}), so it carries {deciding_gen}'s houses as "
              "well.",
    "a.add.YES": "Because the star lord connects only to supporting houses, KP reads this as a clear promise.",
    "a.add.NO": "Because the star lord connects only to opposing houses, KP reads the matter as not promised.",
    "a.add.CONDITIONAL_NEGATIVE": "The star lord connects only to opposing houses, which goes against the matter; only "
                                  "the fully supportive sub lord leaves a faint opening.",
    "a.side.CONDITIONAL_LEAN_YES": "the supporting houses clearly outweigh the opposing ones, so the promise is there "
                                   "but conditional",
    "a.side.CONDITIONAL_BALANCED": "support and opposition come out about even, so the promise is uncertain",
    "a.side.CONDITIONAL_LEAN_NO": "the opposing houses clearly outweigh the supporting ones, so the promise is weak",
    "a.frame.sub_adjusted": "The star lord supports the matter, but the sub lord connects only to opposing houses; "
                            "weighing all three levels, {side}.",
    "a.frame.contradiction": "The star lord and the cusp's sub lord itself pull in opposite directions; weighing all "
                             "three levels, {side}.",
    "a.frame.neutral": "The star lord does not connect to the houses that decide this matter, so the other two levels "
                       "decide it: {side}.",
    "a.frame.mixed": "The star lord's houses are mixed; weighing all three levels, {side}.",
    "a.cross_item": "the {n}th cusp",
    "a.cross.corroborates": ["As a cross-check, {cs} agrees with this.", "As cross-checks, {cs} agree with this."],
    "a.cross.does not corroborate": ["As a cross-check, {cs} does not back it up.",
                                     "As cross-checks, {cs} do not back it up."],
    "a.cross.mixed": ["As a cross-check, {cs} gives a mixed picture.", "As cross-checks, {cs} give a mixed picture."],
    "a.badhaka_house": "the {n}th",
    "a.chain_planet": "A chain planet",
    "eff.both": "{p} signifies {base}; of these, {fw}, while {uw}",
    "eff.fav_all": "{p} signifies {base} — {t}, all of which support the matter",
    "eff.fav": "{p} signifies {base}; of these, {fw} and none works against it",
    "eff.unf_all": "{p} signifies {base} — {t}, all of which work against it",
    "eff.unf": "{p} signifies {base}; of these, {uw} and none supports it",
    "eff.none": "{p} signifies {base}, none of which bears directly on this matter",
    "eff.no_houses": "{p} signifies no houses at all",
    "eff.fav_one": "{t} supports the matter", "eff.fav_many": "{t} support the matter",
    "eff.unf_one": "{t} works against it", "eff.unf_many": "{t} work against it",
    "houses.nom_one": "house {x}", "houses.nom_many": "houses {x}", "houses.gen_one": "house {x}",
    "houses.gen_many": "houses {x}",
    "themed.nom_one": "house {x}", "themed.nom_many": "houses {x}", "themed.gen_one": "house {x}",
    "themed.gen_many": "houses {x}",
    "houses.item": "{h} ({m})",
    "a.t.na_no": "Because the promise is denied, KP does not look for a timing window in the dasha periods.",
    "a.t.na": "Because the promise is not clear, KP does not look for a timing window in the dasha periods.",
    "a.t.coverage": "The period asked about lies outside the dasha cycle of this chart, so no timing can be read.",
    "a.t.primary": "For timing, KP looks for dasha periods whose lords signify the supporting houses. The strongest is "
                   "the {D} mahadasha, {B} bhukti and {A} antara, {rng}: {lw}. Here {sa}.",
    "a.t.clipped": " (The antara itself runs from {a} to {b}; only the part inside the period asked about is counted.)",
    "a.t.friction": " The opposing houses they touch can bring some friction.",
    "a.t.sookshma": "Within it, the sookshma periods of {lords} carry the supporting houses most sharply.",
    "a.t.rp_confirms": "The ruling planets of the moment of judgement include a lord of this period, which confirms the "
                       "timing.",
    "a.t.rp_caution": "None of the ruling planets of the moment of judgement is a lord of this period, so the timing is "
                      "taken with some caution.",
    "a.t.outside": "No dasha–bhukti–antara combination inside the period asked about connects strongly enough to the "
                   "supporting houses; the nearest is the {D} mahadasha, {B} bhukti and {A} antara, {rng}, after that "
                   "period.",
    "a.t.none": "No dasha–bhukti–antara combination inside the period asked about, or later in the dasha cycle, "
                "connects strongly enough to the supporting houses.",
    "lw.fav": "{who} signifies {t}", "lw.none": "{who} signifies none of the supporting houses",
    "lw.also": " but also {t} against it", "lw.all3": "{p} (lord of all three levels)", "lw.two": "{p} (lord of the {levels})",
    "lw.sep": "; ",
    "pd.asked": "You asked whether the chart reflects {noun} on {when}{prec}.",
    "pd.prec.month": " (you gave the month, so the middle of that month was checked)",
    "pd.prec.year": " (you gave the year, so the middle of that year was checked)",
    "pd.result": "{phrase}: {why}",
    "pd.strength": "The stretch of time running on that date was {strength}.",
    "pd.advice.MATCH": "An agreement like this gives some extra confidence in the recorded birth time, which helps "
                       "every other reading made from it.",
    "pd.advice.PARTIAL MATCH": "A partial match is common; checking one or two more past events with exact dates gives "
                               "a fuller picture of how well the birth time fits.",
    "pd.advice.MISMATCH": "It is worth checking one or two other past events with exact dates before drawing any "
                          "conclusion about the birth time.",
    "pd.general": "In general terms, the chart describes {noun} as {phrase}.",
    "pd.habit": "Checking the past this way is a good habit before relying on the future dates.",
    "pd.a.dba": "On {when} the {D} mahadasha, {B} bhukti and {A} antara were running: {lw} — {strength}.",
    "pd.a.sookshma": "The sookshma lord on that date, {p}, signifies {t}.",
    "pd.a.sookshma_none": "The sookshma lord on that date, {p}, signifies none of the supporting houses.",
    "rd.phrase": "General life reading",
    "rd.a.rotation": "Because the reading is about {who}, the chart is turned so that the {n}th house is read as their "
                     "1st.",
    "rd.a.intro": "KP reads each life area from the sub lord of its house cusp and, above all, from that planet's star "
                  "lord, whose houses decide whether the area is supported.",
    "rd.a.cusp": "The {n}th cusp has sub lord {csl} in the star of {star_gen}, which signifies {nums} — {verdicts}.",
    "rd.a.cusp_none": "The {n}th cusp has sub lord {csl} in the star of {star_gen}, which signifies no houses — "
                      "{verdicts}.",
    "rd.a.verdict": "{word} for {noun}",
    "rd.a.current": "The running {D} mahadasha, {B} bhukti and {A} antara last until {end}; their lords signify "
                    "{list}, which brings {act} into focus.",
    "rd.a.current_none": "The running {D} mahadasha, {B} bhukti and {A} antara last until {end}; their lords signify "
                         "{list}, which brings no particular area into focus.",
    "rd.a.lord_item": "{p} {nums}",
    "rd.a.no_houses": "no houses",
    "rd.area.fav": "{noun}: {word}, helped by {hw}",
    "rd.area.unf": "{noun}: {word}, held back by {ow}",
    "rd.area.both": "{noun}: {word} — {hw} helps, while {ow} works against it",
    "rd.area.plain": "{noun}: {word}",
    "rd.lead": "Looking at life as a whole: ",
    "rd.lead_who": "For {who}, looking at life as a whole: ",
    "rd.part": "{list} — {word}",
    "rd.current": "Until {end}, the strongest focus is on {aw}.",
    "rd.current_none": "Until {end}, no single area is strongly emphasised.",
    "rd.next": "After that, until {end}, the focus moves to {aw}.",
    "rd.care": "The areas that ask for more care are {x}, so plan those with extra patience and practical advice.",
    "rd.care_none": "No area stands out as difficult, which gives a steady base to build on.",
    "rd.good": "Meanwhile, lean on {x} — that is where steady effort tends to pay off best.",
    "rd.good_none": "Meanwhile, steady effort and sensible planning matter more than any single date.",
    "rd.specific": "A specific question about any one area is best checked on its own, which also gives its timing.",
    "guidance": "This is astrological guidance, not a certainty — please use it alongside your own judgment and "
                "professional advice.",
    "disclaimer": "Rule-based interpretive guidance from the KP protocol — not a certainty, and never a substitute for "
                  "professional advice on health, legal or financial matters.",
    "dy.focus1": "Today the focus falls on {a}.",
    "dy.focus2": "Today the focus falls on {a}, and on {b}.",
    "dy.good_two": "{a}, and for {b}",
    "dy.good_one": "{a}",
    "dy.good_care": "A good day for {good}; go gently with {care}.",
    "dy.good_only": "A good day for {good}, with nothing in particular calling for extra caution.",
    "dy.care_only1": "Today asks for a little care with {a}.",
    "dy.care_only2": "Go gently with {care}.",
    "dy.rp": "The planets ruling this moment echo your running period, so these tendencies are a little more marked "
             "today.",
    "dy.modest": "Treat these as the day's tendencies rather than fixed events.",
    "dy.quiet1": "Today no single area of life stands out strongly.",
    "dy.quiet2": "It is a day for ordinary routines at your own pace.",
    "dy.chip_good": "Good for: {c}",
    "dy.chip_care": "Take care with: {c}",
    "dy.quiet_day": "Quiet day",
    "dy.disclaimer": "The day's tendencies from the KP rules for this chart — not a forecast of events, and never a "
                     "substitute for your own judgment.",
    "mu.rising": "At this time the rising degree connects to {themes}",
    "mu.rising_clean": "At this time the rising degree connects to {themes} — and to none of the factors that work "
                       "against {noun}.",
    "mu.rising_end": ".",
    "mu.moon.clean": "The Moon's position supports it.",
    "mu.moon.mixed": "The Moon's position gives partial support.",
    "mu.moon.none": "The Moon's position is neutral for it.",
    "mu.event.clean": "The house of the matter itself is well placed at this moment.",
    "mu.event.mixed": "The house of the matter itself is partly supportive at this moment.",
    "mu.dba.STRONG": "Your own running period is a strong one for it.",
    "mu.dba.MODERATE": "Your own running period is reasonably supportive.",
    "mu.dba.WEAK": "Your own running period gives it only weak support.",
    "mu.dba.BLOCKED": "Your own running period works against it, so this time is less reliable for you personally.",
    "mu.rp": "The planets ruling the moment also match your running period.",
    "mu.changes": " The house of the matter changes its quality during this window, so its first part and its last "
                  "part are not equally supported.",
    "mu.in_words": "{date}, begin between {start} and {end}",
    "mu.caution_no": "The birth chart does not promise this event, so a good moment cannot create it. The windows "
                     "below only describe the quality of the moment; please weigh them with that in mind.",
    "mu.caution_weak": "The birth chart's own promise for this event is weak, so treat the windows below with care.",
    "mu.natal_no": "The birth chart's verdict for this event is “{phrase}”. Search anyway only if you accept that "
                   "caution.",
    "mu.medical_note": "Judged with the Recovery grouping and the 11th cusp (cure). Medical timing is the doctors' "
                       "decision; emergencies never wait for a muhurat.",
    "yr.with_window": "{phrase} — the most supportive time this year is {when}.",
    "yr.no_window": "{phrase}, though no strong period for it falls within these twelve months.",
    "yr.CONDITIONAL_BALANCED": "Uncertain — evenly balanced, so no timing is given for this year.",
    "yr.CONDITIONAL_LEAN_NO": "Unlikely at present, so no timing is given for this year.",
    "yr.CONDITIONAL_NEGATIVE": "Very unlikely, so it is wiser not to plan around it this year.",
    "yr.NO": "Not indicated, so no timing is given for this year.",
    "yr.h.with_window": "Some care is wise: the time to look after your health more closely is {when}.",
    "yr.h.no_window": "No particular period of health concern stands out in these twelve months.",
    "yr.h.CONDITIONAL_BALANCED": "The picture is evenly balanced; sensible routines and regular check-ups serve best.",
    "yr.h.CONDITIONAL_LEAN_NO": "Reassuringly, no period of special health concern is shown this year.",
    "yr.h.CONDITIONAL_NEGATIVE": "Reassuringly, no period of special health concern is shown this year.",
    "yr.h.NO": "Reassuringly, no period of special health concern is shown this year.",
    "yr.open_two": ["In {m}, the periods running in your chart bring two areas into focus: {a}, and {b}.",
                    "{m} puts the spotlight on {a}, with {b} close behind.",
                    "During {m}, two areas come forward: {a}, and {b}.",
                    "The main themes of {m} are {a}, alongside {b}.",
                    "{m} turns your attention towards {a}, as well as {b}.",
                    "In {m}, life tends to centre on {a}, with {b} not far behind."],
    "yr.open_one": ["In {m}, the periods running in your chart bring {a} into focus.",
                    "{m} puts the spotlight on {a}.",
                    "During {m}, {a} is the area that comes forward.",
                    "The main theme of {m} is {a}.",
                    "{m} turns your attention towards {a}.",
                    "In {m}, life tends to centre on {a}."],
    "yr.quiet": ["In {m}, no single area of life stands out strongly.",
                 "{m} is an even month, with no single area of life standing out."],
    "yr.win_lead": ["This month lies within {x}.", "The month sits inside {x}.", "It falls within {x}."],
    "yr.win_part": "{strength} for {nouns} ({words})",
    "yr.strength.STRONG": "a strong period", "yr.strength.MODERATE": "a reasonably supportive period",
    "yr.no_win": ["No special timing window for the chosen topics touches this month, so it suits steady, everyday "
                  "progress.",
                  "None of the chosen topics has a timing window in this month; it is a month for steady, ordinary "
                  "work.",
                  "This month carries no timing window for the chosen topics, which makes it a good stretch for "
                  "routine and preparation."],
    "yr.health": "It is also a month to look after your health with a little extra care ({when}).",
    "yr.care": "Leave a little extra room for {care}.",
    "yr.tip": "Meanwhile, {tip}.",
    "yr.period": "{a} to {b}",
    "yr.method": "Months in focus: the life areas signified in the birth chart by the antara and sookshma lords "
                 "running in that month. Timing windows: the rule engine's own primary and secondary windows for each "
                 "topic over these twelve months. Nothing here is a certainty.",
}
