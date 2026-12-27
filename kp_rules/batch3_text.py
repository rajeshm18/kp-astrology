"""User-facing text for batch 3 (marriage matching, birth-time helper), kept in one table for translation.

Every sentence the matching and birth-time code puts on screen, in the journal or on a share card comes from
here. Placeholders are named ({a}, {name}, {when} ...) so a translated table can reorder them. Nothing in
this module decides anything: the deterministic rules live in matching.py and rectify.py (RULES.md, Batch 3).
"""
from __future__ import annotations

# ------------------------------------------------------------------ marriage matching: the summary band
BAND = {
    "well": "Well supported by both charts",
    "conditions": "Supported, with conditions",
    "mixed": "Mixed — needs care",
    "not": "Not supported by the charts",
}
BAND_NOTE = {
    "well": "Both charts promise marriage, both connect to each other in the supportive way, and neither shows "
            "separation.",
    "conditions": "Both charts promise marriage and at least one of them connects to the other in the supportive "
                  "way, with some points that need attention.",
    "mixed": "Some indications support the match and others work against it.",
    "not": "At least one chart does not promise marriage at present, or neither chart connects to the other in "
           "the supportive way.",
}
# the separation / divorce event in everyday words (the event's own verdict phrase is shown beside it)
HARMONY = {
    "YES": "separation is indicated — needs care",
    "CONDITIONAL_LEAN_YES": "some risk of separation",
    "CONDITIONAL_BALANCED": "harmony could go either way",
    "CONDITIONAL_LEAN_NO": "separation unlikely",
    "CONDITIONAL_NEGATIVE": "separation very unlikely",
    "NO": "separation not indicated",
}
LINK_STATE = {
    "supports": "supports the match",
    "mixed": "mixed",
    "against": "leans against the match",
    "none": "no link",
}
LINK_VERB = {                                    # "..., which {verb}." in the astrological basis
    "supports": "supports the match",
    "mixed": "is mixed",
    "against": "leans against the match",
    "none": "makes no link to it",
}
PART_TITLE = {
    "promise": "Each chart's own promise",
    "punarphoo": "Delays before settling (Punarphoo)",
    "links": "Links between the two charts",
    "timing": "Timing in both charts",
    "children": "Children (each chart's own promise)",
}
LABELS = {
    "marriage": "Marriage",
    "separation": "Separation or divorce",
    "punarphoo_yes": "Punarphoo flagged",
    "punarphoo_no": "No Punarphoo",
    "csl_link": "{a}'s 7th-cusp sub lord {p} in {b}'s chart",
    "dasha_link": "{a}'s running dasha – bhukti ({lords}) in {b}'s chart",
    "antara_info": "antara {p} (shown only)",
    "no_timing": "Timing is shown only for a chart whose own promise allows it ({name}: {phrase}).",
    "no_overlap": "No overlap of the two charts' supportive periods in the range checked.",
    "overlap": "Both charts supportive",
    "childbirth_unknown": "{name}: gender not recorded — the childbirth question needs it (5th cusp for a woman, "
                          "11th for a man).",
}
SELF_REFUSED = "A client cannot be matched with themselves — choose another saved client as the partner."
NOT_USED = ("This app does not use Ashtakoota (guna milan), Manglik dosha or any other non-KP matching method: the "
            "owner's KP rulebook forbids Vedic/Parashari logic, so only the KP cusp, significator and dasha rules "
            "are applied.")
ADVICE_NOTE = ("This is guidance for the astrologer to discuss with the families. It does not advise for or against a "
               "marriage, and it is never a substitute for the families' own judgment.")

# ------------------------------------------------------------------ "What this means for the two of you" (arc)
OPEN = {
    "well": "Looking at both charts together, this match is well supported by both charts: each of you shows a clear "
            "promise of marriage, and each chart reaches out to the other in a warm, supportive way.",
    "conditions": "Taken together, the two charts show a match that is supported, with conditions — the foundations "
                  "are there, and a few areas will ask for patience and understanding from both of you.",
    "mixed": "Taken together, the picture is mixed — needs care: some signs support a life together, while others "
             "point to areas that will need real attention and honest conversation.",
    "not": "Honestly, this match is not supported by the charts at present, and you deserve a clear and kind answer "
           "rather than a vague one.",
}
NOT_KIND = ("This is not a judgement on either of you as people; it describes what the charts emphasise, and every "
            "decision rests with the two of you and your families.")
WHEN_OVERLAP = "The time when both charts favour marriage together falls {when}, the most natural time for important steps."
WHEN_OVERLAP_MORE = "A second shared stretch falls {when}."
WHEN_SEPARATE = ("Each of you has your own supportive time — {a} {wa}, and {b} {wb} — but within the years checked "
                 "these do not overlap.")
WHEN_ONE = "Only {name}'s chart shows a clearly supportive time in the years checked, {when}."
WHEN_NONE = "Neither chart shows a clearly supportive time for marriage within the years checked."
WATCH = {
    "punarphoo_one": "For {name}, expect possible postponements or on-off talks before things settle, so give the "
                     "process time.",
    "punarphoo_both": "For both of you, expect possible postponements or on-off talks before things settle, so give "
                      "the process time.",
    "separation_one": "{name}'s chart shows strain in married life that could pull the two of you apart if it is "
                      "left unattended, so open and patient communication matters a great deal.",
    "separation_both": "Both charts show strain in married life that needs attention, so open and patient "
                       "communication matters a great deal.",
    "harmony_uncertain": "Harmony in married life is not clearly settled in {who}, so it will need steady care.",
    "link_against": "In one direction the link between the charts leans towards distance and disagreement, which "
                    "calls for extra understanding.",
    "promise_weak": "For {name}, the chart is undecided about marriage itself at present.",
    "promise_no_one": "For {name}, the chart does not clearly promise marriage at present.",
    "promise_no_both": "For both of you, the charts do not clearly promise marriage at present.",
    "no_links": "The two charts do not reach out to each other in the ways that support a shared married life.",
}
HELP = {
    "links": "What helps is that the charts connect to each other through family, partnership and the fulfilment of "
             "wishes — the very themes that hold a marriage together.",
    "periods": "The periods each of you is running now also lean towards the other's chart in a supportive way.",
    "tip": "Meanwhile, keep conversations open and unhurried, involve both families early, and let trust build at "
           "its own pace.",
    "not": "This does not decide anything on its own; families weigh such guidance alongside everything else that "
           "matters to them, and a calm conversation with your astrologer can help you see the whole picture.",
}
CLOSE = {
    "well": "Would you like to look at the best timing for each of you in more detail, or at the family side of "
            "things?",
    "conditions": "Would you like to look at the best timing for each of you in more detail, or at the points that "
                  "need care?",
    "mixed": "Would you like to go through the areas that need care one by one, or look at each chart's own timing?",
    "not": "Would you like to see what each of your charts does favour, for example timing or family matters?",
}
WHO_ONE = "{name}'s chart"
WHO_BOTH = "both charts"
CHILDREN_NOTE = ("Children are judged in each chart on its own (Childbirth event); this does not change the matching "
                 "summary.")

# ------------------------------------------------------------------ "Astrological basis" (paragraph A)
BASIS = {
    "grouping": "Marriage is judged from the 7th cusp with houses 2, 7 and 11 supporting and 1, 6, 10 and 12 opposing.",
    "person": "{name}: 7th-cusp sub lord {csl}, whose star lord {star} decides — marriage {phrase} ({tech}); "
              "separation or divorce {sep_phrase} ({sep_tech}); {punarphoo}.",
    "punarphoo_yes": "Punarphoo flagged ({links})",
    "punarphoo_no": "no Punarphoo",
    "csl_link": "{a}'s 7th-cusp sub lord {p} signifies {houses} in {b}'s chart, which {state}.",
    "dasha_link": "{a}'s running dasha and bhukti lords {lords} signify {houses} in {b}'s chart, which {state}.",
    "overlap": "Both charts' qualifying dasha windows overlap {when}.",
    "no_overlap": "The two charts' qualifying dasha windows do not overlap in the range checked.",
    "no_timing": "Timing is not combined, because {who} does not allow timing.",
    "no_timing_both": "Timing is not combined, because {who} do not allow timing.",
    "houses_none": "no house of the marriage grouping",
}

# ------------------------------------------------------------------ birth-time helper
RECT = {
    "intro": ("This helper narrows the birth time; it does not decide it. It lists the short stretches of time around "
              "the recorded birth time in which the rising degree keeps the same sign, star, sub and sub-sub lords, "
              "and checks each stretch against the ruling planets of this moment and against the past events you "
              "enter. You, the astrologer, decide. Nothing is saved: “Use this time” only opens the edit form with "
              "the time filled in, and you still have to press Save."),
    "recorded": "Recorded birth time",
    "rp_line": "Ruling planets now ({moment}, {place}): {planets}.",
    "rp_retro": "Retrograde, not used to fix a time: {planets}.",
    "agree": "{n} of 3 lagna lords (sign, star, sub) are ruling planets",
    "moon_yes": "the lagna sub lord is the Moon's {which} lord",
    "moon_no": "the lagna sub lord is neither the Moon's sign lord nor its star lord",
    "events_none": "No past events entered — the ranking uses the ruling planets only.",
    "varies": "the result changes inside this stretch",
    "too_few_events": "Enter at least two past events, or none.",
    "too_many_events": "At most six past events can be checked.",
    "span_range": "The search span must be between 2 and 120 minutes either side.",
    "sensitive_off": "A parent's passing can be used only when Settings → Sensitive events is switched on.",
    "needs_gender": "The childbirth event needs the client's gender (5th cusp for a woman, 11th for a man).",
    "future_date": "An event date cannot be in the future.",
    "before_birth": "An event date cannot be before the birth date.",
    "unknown_event": "Not an event that can be checked: {event}.",
    "plain_top": ("The stretch that agrees best with the ruling planets{events} is {start} to {end}{where}."),
    "plain_events": " and with the past events",
    "plain_recorded_in": " — it contains the recorded time",
    "plain_recorded_out": " — {mins} from the recorded time",
    "plain_tie": "{n} stretches share the best result, so the ranking cannot separate them; the one nearest the "
                 "recorded time is listed first.",
}
RECT_EVENT_LABELS = {
    "father_passing": "Father's passing (Longevity Threat, father = 9th as 1st)",
    "mother_passing": "Mother's passing (Longevity Threat, mother = 4th as 1st)",
}
