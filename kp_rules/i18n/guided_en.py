"""The guided reading (five short parts) - ENGLISH sentences. EDIT FREELY (keep the {placeholders}).

Variants: every list is a set of alternatives for the same sentence; the app picks one deterministically from
the client, the event and the anchor date, so the same question reads the same when asked again.
{name} = the client's first name (removed gracefully when there is none); {matter} = the matter asked about.
"""

TITLES = {"short": "The short answer", "when": "When", "tension": "What your chart is really saying",
          "do": "What you can do", "more": "There is more here"}

# ---- part 1: the short answer, wanted events
SHORT = {
    "YES": ["{name}, this is one of the clearer answers in your chart: {matter} is firmly promised. The question is "
            "not whether, but when — and your chart is specific about that.",
            "Good news first, {name}. Your chart does not hesitate on this: {matter} is written in clearly.",
            "{name}, some questions get a maybe. This one gets a yes — {matter} is well supported in your chart."],
    "CONDITIONAL_LEAN_YES": [
        "{name}, your chart says yes to {matter} — but it is a yes that asks something of you. The promise is there; "
        "it comes with conditions, and knowing them is half the work.",
        "The door is open for {matter}, {name}, though not all the way. More in your chart pushes for it than "
        "against it.",
        "{name}, think of this as a green light with a speed limit: {matter} is likely, as long as it is not rushed."],
    "CONDITIONAL_BALANCED": [
        "{name}, {matter} could go either way in your chart. What stands for it and what stands against it are "
        "almost equal — which means what you do matters more than usual here.",
        "Your chart does not give a firm yes or a firm no on {matter}, {name}. That is not a refusal; the two sides "
        "are simply very close.",
        "{name}, on {matter} your chart is close to the middle. Because the two sides are so near each other, your "
        "own steps carry real weight."],
    "CONDITIONAL_LEAN_NO": [
        "Let us be straight about this one, {name}: at present your chart holds back on {matter}. More stands "
        "against it than for it.",
        "This may not be the answer you hoped for, {name}. As things stand, {matter} is unlikely — and it helps to "
        "know why.",
        "{name}, your chart is cautious about {matter}. Right now the weight is on the other side."],
    "CONDITIONAL_NEGATIVE": [
        "{name}, your chart is honest about this one: {matter} is not what it promises. That is hard to hear, but "
        "it also shows where not to spend your hope and energy — and where to spend it instead.",
        "Some doors a chart leaves closed, {name}, and {matter} is one of them. What matters now is which doors it "
        "leaves open.",
        "{name}, the plain answer is that your chart points away from {matter}. Better to know it clearly than to "
        "wait on it."],
    "NO": [
        "{name}, your chart is honest about this one: {matter} is not what it promises. That is hard to hear, but "
        "it also shows where not to spend your hope and energy — and where to spend it instead.",
        "Some doors a chart leaves closed, {name}, and {matter} is one of them. What matters now is which doors it "
        "leaves open.",
        "{name}, the plain answer is that your chart does not show {matter}. Better to know it clearly than to "
        "wait on it."],
}
# ---- part 1, unwanted events (illness, job loss, separation ...): a NO is the reassuring answer
SHORT_UNWANTED = {
    "YES": ["{name}, this needs a calm head: your chart clearly shows {matter}. Knowing it early is an advantage — "
            "it gives you time to prepare.",
            "{name}, I will not soften this: {matter} is clearly shown in your chart. Seen in advance, it is something "
            "you can meet prepared.",
            "Your chart is clear on this, {name}: {matter} is indicated. The useful part is that you can prepare "
            "rather than be surprised."],
    "CONDITIONAL_LEAN_YES": [
        "{name}, your chart leans towards {matter} — not certain, but likely enough to prepare for calmly.",
        "Your chart tilts towards {matter}, {name}. Not a verdict to fear, but a reason to take sensible care.",
        "{name}, there is a lean in your chart towards {matter}. Treat it as a nudge to prepare, not as cause for "
        "alarm."],
    "CONDITIONAL_BALANCED": [
        "{name}, {matter} could go either way in your chart. Care and good habits can tip it your way.",
        "Your chart has not decided on {matter}, {name}. What you do in the meantime counts.",
        "{name}, this one is very close. The two sides are near each other, so sensible care carries weight."],
    "CONDITIONAL_LEAN_NO": [
        "Some reassurance, {name}: as things stand, {matter} is unlikely in your chart.",
        "{name}, your chart leans away from {matter}. That is the reassuring side of the scale.",
        "Good news on this one, {name}: {matter} is not what your chart leans towards."],
    "CONDITIONAL_NEGATIVE": [
        "{name}, here is a reassuring answer: your chart points away from {matter}.",
        "Rest easier on this one, {name}. Your chart does not lean towards {matter}.",
        "{name}, the reassuring news is that {matter} is very unlikely in your chart."],
    "NO": [
        "{name}, here is a reassuring answer: your chart does not show {matter}.",
        "Rest easier on this one, {name}. Your chart shows no sign of {matter}.",
        "{name}, the reassuring news is that your chart gives no sign of {matter}."],
}
# the line to remember (pull-quote)
LINE = {
    "YES_dated": "Not whether — when: {when}.",
    "YES": "A clear yes — now it is about readiness.",
    "CONDITIONAL_LEAN_YES_dated": "Likely, if not rushed — your best stretch: {when}.",
    "CONDITIONAL_LEAN_YES": "Likely, if not rushed.",
    "CONDITIONAL_BALANCED": "Still being weighed — and your choices count.",
    "CONDITIONAL_LEAN_NO": "Not the moment for this — know why, and plan around it.",
    "CONDITIONAL_NEGATIVE": "Not this door — but others are open.",
    "NO": "Not this door — but others are open.",
    "U_YES": "Be prepared, not afraid.",
    "U_CONDITIONAL_LEAN_YES": "Prepare calmly — care makes the difference.",
    "U_CONDITIONAL_BALANCED": "Undecided — good care tips the balance.",
    "U_CONDITIONAL_LEAN_NO": "Reassuring: unlikely as things stand.",
    "U_CONDITIONAL_NEGATIVE": "Reassuring: your chart points away from it.",
    "U_NO": "Reassuring: your chart does not show it.",
}
# balanced answers: which way the scale tips by a small margin (from the engine's net score) - sentence, line, tension close
TILT = {
    "plus": ("By a small margin, more in your chart speaks for it than against it.",
             "Could go either way — slightly in your favour.", "The first side is ahead, but only just."),
    "minus": ("By a small margin, more in your chart speaks against it than for it.",
              "Could go either way — slightly against, for now.", "The second side is ahead, but only just."),
    "zero": ("The two sides are exactly level.", "Could go either way — your choices decide it.",
             "The two are exactly level."),
    "u_plus": ("By a small margin the chart tips towards it, so sensible care is worth it.",
               "Could go either way — take sensible care.", "The second side is ahead, but only just."),
    "u_minus": ("By a small margin the chart tips away from it, which is the reassuring side.",
                "Could go either way — slightly on the reassuring side.", "The first side is ahead, but only just."),
    "u_zero": ("The two sides are exactly level.", "Could go either way — good care tips the balance.",
               "The two are exactly level."),
}
# balanced answers that have a supportive period: cautious lead-in for the road, and the line to remember
BAL_WHEN = {"road": "No promise here, so read these dates as your best chance, not as a certainty.",
            "line": "{tilt} If it happens, watch {when}.",
            "u_line": "{tilt} Take most care {when}."}
# ---- part 2: when
WHEN = {
    "road": ["Here is how the road looks.", "Picture the road ahead in three steps.", "Here is the shape of the road."],
    "ready": ["From now until {start}, things are getting ready rather than happening.",
              "Until {start}, this is a time of preparation rather than results.",
              "Between now and {start}, the ground is being prepared."],
    "running": ["Your strongest stretch is already under way: {when}.",
                "You are already inside your best stretch for this: {when}.",
                "The supportive stretch has begun: {when}."],
    "main": ["Then comes your strongest stretch: {when}.", "Then the strongest stretch opens: {when}.",
             "After that comes the period that matters most: {when}."],
    "circle": ["If one period deserves a circle on the calendar, it is {when}.",
               "If you circle one stretch on the calendar, make it {when}.",
               "The most focused part of it falls {when}."],
    "secondary": ["There is also a smaller opening {when} — worth using, but not the main one.",
                  "A smaller opening comes {when} — useful, though not the main one.",
                  "A lesser but real opening also comes {when}."],
    "care_main": ["If there is a stretch to be careful in, it is {when}.",
                  "The period that asks for most care is {when}.",
                  "Be most watchful {when}."],
    "none_weighed": ["No date can honestly be circled on this one. In KP, dates are given only when the promise is "
                     "clear, and here it is still being weighed.",
                     "There is no date to circle yet. Dates come only with a clear promise, and this one is still in "
                     "the balance.",
                     "No honest date can be given here: the promise is still being weighed."],
    "none_no": ["No date can honestly be circled on this one. In KP, dates are given only when the promise is clear, "
                "and here the promise is not there.",
                "There is no date to circle. Dates come only with a clear promise, and here there is none.",
                "No honest date can be given here, because the promise itself is not there."],
    "outside": ["Within the years you asked about, no stretch stands out; the nearest comes {when}.",
                "No strong stretch falls in the years you asked about; the nearest one is {when}.",
                "The years you asked about hold no strong stretch; look to {when}."],
    "none_later": ["No stretch in the years ahead stands out for this.",
                   "No particular stretch stands out for this in the years ahead.",
                   "The years ahead show no stand-out stretch for this."],
    "coverage": ["The period you asked about lies beyond your chart's cycle of periods, so no date can be given.",
                 "That period lies outside your chart's cycle, so it cannot be dated.",
                 "No date can be given: the period asked about is beyond your chart's cycle."],
}
# ---- part 3: the tension
TENSION = {
    "for": ["Two forces are at work here. Pulling for you: {a}.", "Two things are in play. On your side: {a}.",
            "Think of a tug of war. Pulling for you: {a}."],
    "for_unwanted": ["Two forces are at work here. Pushing towards it: {a}.",
                     "Two things are in play. Pushing towards it: {a}.",
                     "Think of a tug of war. Pushing towards it: {a}."],
    "against": ["Pulling the other way: {b}.", "On the other side: {b}.", "Pulling against it: {b}."],
    "against_unwanted": ["Holding it back: {b}.", "Working against it: {b}.", "On the other side: {b}."],
    "nothing_against": ["Nothing in your chart pulls against it.", "Nothing pulls the other way.",
                        "No force in your chart pulls against it."],
    "nothing_for": ["Little in your chart pulls for it.", "Not much pulls in its favour.",
                    "Very little pulls for it."],
    "bal.YES": ["The first is far the stronger.", "The first wins clearly.", "The first is by far the stronger side."],
    "bal.CONDITIONAL_LEAN_YES": ["The first has the edge, but the second explains the delays you may meet.",
                                 "The first is ahead, and the second explains any slowness on the way.",
                                 "The first has the upper hand; the second is why patience helps."],
    "bal.CONDITIONAL_BALANCED": ["Neither has won yet.", "The two are level for now.", "Neither side is ahead yet."],
    "bal.CONDITIONAL_LEAN_NO": ["For now the second is stronger.", "At present the second side is heavier.",
                                "The second has the upper hand for now."],
    "bal.CONDITIONAL_NEGATIVE": ["For now the second is far stronger.", "The second side clearly outweighs the first.",
                                 "The second is much the heavier side."],
    "bal.NO": ["The second is clearly the stronger.", "The second side decides it.", "The second outweighs the first."],
}
# plain human phrases for the life themes of each house (at most two are used per side)
THEME = {1: "your own drive", 2: "your savings", 3: "your own initiative", 4: "peace at home", 5: "creativity", 6: "steady effort", 7: "other people", 8: "sudden changes", 9: "good fortune", 10: "your standing", 11: "wishes coming true", 12: "expenses"}
THEME_CTX = {
    "loan": {2: "your finances", 5: "a chance of cancellation", 6: "the borrowing itself", 8: "hurdles", 11: "your need being met", 12: "losses"},
    "legal": {1: "your own strength", 2: "your resources", 3: "your efforts", 6: "winning over opponents", 7: "the other side", 8: "trouble", 10: "the favour of authority", 11: "success", 12: "losses"},
    "spiritual": {5: "devotion", 9: "guidance", 12: "quiet retreat"},
    "longevity": {1: "your vitality", 2: "a sensitive time for health", 3: "your inner strength", 7: "a sensitive time for health", 8: "length of life", 12: "the close of a cycle"},
    "career": {1: "your independent streak", 3: "the urge for change", 4: "a pause in your position",
               5: "a break from work", 6: "your hard work", 8: "setbacks at work", 9: "support from seniors",
               10: "recognition at work", 11: "rewards for your effort", 12: "the pull to move on"},
    "relationship": {1: "your independence", 2: "family blessings", 6: "differences of opinion",
                     7: "the partnership itself", 10: "duties that pull you away", 11: "your heart's wish",
                     12: "a pull towards distance"},
    "money": {2: "your savings", 5: "risky bets", 6: "earnings from work", 8: "sudden losses", 11: "steady gains",
              12: "expenses"},
    "property": {3: "selling and transfers", 4: "a home of your own", 5: "losing hold of property",
                 10: "duties elsewhere", 11: "your wish coming true", 12: "the money it takes"},
    "travel": {1: "staying where you are", 3: "movement and journeys", 4: "your roots at home", 9: "long journeys",
               11: "ties at home", 12: "lands far away"},
    "health": {1: "your body's own strength", 5: "relief", 6: "illness", 8: "lingering trouble", 11: "healing",
               12: "hospital stays"},
    "education": {3: "breaks in study", 4: "steady study", 8: "obstacles in study", 9: "higher learning",
                  11: "success", 12: "wasted effort"},
    "children": {2: "a growing family", 5: "children", 8: "complications", 11: "your wish fulfilled",
                 12: "delays and strain"},
}
# ---- part 4: what you can do (two steps)
DO = {
    "career": ["Update your skills and make one new contact in your field this month.",
               "Keep a short list of the roles you really want, so you can act quickly when an opening comes."],
    "relationship": ["Let family and friends know you are open to the right introduction.",
                     "Give important conversations time instead of forcing a decision."],
    "health": ["Book a routine check-up and keep to it.", "Protect your sleep and rest — they carry more weight here."],
    "money": ["Put your savings and papers in order.", "Avoid risky commitments until the picture is clearer."],
    "property": ["Get the money side ready — savings, loan papers, a budget.",
                 "Do not rush the first offer you see; compare at least two."],
    "travel": ["Keep your passport and documents up to date.", "Plan the costs before you commit to dates."],
    "education": ["Set a steady study routine and keep to it.", "Ask a teacher or mentor for guidance early."],
    "children": ["Look after your health and follow your doctor's advice.", "Give the process patience."],
    "legal": ["Keep every document together in one file.", "Follow your lawyer's advice closely."],
    "loan": ["Keep income records and documents ready.", "Read every condition before you sign."],
    "spiritual": ["Keep a little quiet time each day.", "Choose one simple practice and stay with it."],
    "longevity": ["Keep regular check-ups.", "Follow your doctor's advice closely."],
    None: ["Keep your plans practical and flexible.", "Take one careful step at a time."],
    "NEG": ["Put your energy where your chart is more open — the questions below show where.",
            "Keep {matter} as something to revisit later, not as a plan to build on now."],
    "UNWANTED_POS": ["Prepare sensibly: keep your papers, savings and support in order.",
                     "Take it as a reason for calm care, not worry."],
}
# ---- part 5: teasers
MORE = {
    "lead": ["Your chart has more to say about {category}. Of six related questions, {n_clear} have a clear answer "
             "waiting and {n_dated} come with dates. Pick one.",
             "There is more in your chart on {category}. Of the six questions below, {n_clear} have a clear answer "
             "waiting and {n_dated} come with dates. Pick one.",
             "Your chart goes further on {category}. Of six related questions, {n_clear} have a clear answer and "
             "{n_dated} come with dates. Pick one."],
    "lead_dated": "Your chart has more to say about {category}. Of six related questions, {n_dated} come with dates. Pick one.",
    "lead_clear": "Your chart has more to say about {category}. Of six related questions, {n_clear} have a clear answer waiting. Pick one.",
    "lead_plain": "Your chart has more to say about {category}. Pick one of the questions below.",
    "tag.clear": "A clear answer is waiting", "tag.dated": "This one comes with dates",
    "tag.balanced": "Finely balanced — see why", "tag.caution": "An honest caution",
    "tag.story": "There is a story here", "tag.overview": "The whole picture",
}
# ---- life areas (tracker, Ask opener)
AREA = {
    "health": ("Self & health", "your health and well-being", "what does the chart say about your health?"),
    "money": ("Money", "money and income", "what does the chart say about your income?"),
    "home": ("Home & property", "your home and property", "what does the chart say about a home of your own?"),
    "children": ("Children & education", "children and education", "what does the chart say about studies and children?"),
    "marriage": ("Marriage & relationships", "marriage and relationships", "what does the chart say about marriage?"),
    "career": ("Career", "your career", "what does the chart say about your work?"),
    "gains": ("Gains & wishes", "gains and your wishes", "what does the chart say about your gains?"),
    "travel": ("Travel & abroad", "travel and life abroad", "what does the chart say about going abroad?"),
    "family": ("Family", "your family", "what does the chart say about your loved ones?"),
    "spirit": ("Spirituality", "your inner life", "what does the chart say about your inner growth?"),
}
TRACK = {
    "count": "You have explored {n} of {total} areas of your life.",
    "next": "Next: {area} — {invite}",
    "all": "You have looked at every area. Any of them can be asked again from today.",
    "title": "Your reading so far",
    "opener": "What is on your mind today, {name}?",
    "opener_noname": "What is on your mind today?",
    "start": "Ask this",
}

AND = " and "

