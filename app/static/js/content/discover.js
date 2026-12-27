// Discover tab content. Plain data — the owner may edit any text here (keep the structure).
// Each item: id, q (question), a (short answer, about three lines), detail: { title, lead, sections:
// [{ h, p } or { h, list: [...] }], ill (illustration key in ILLUSTRATIONS below, optional),
// try: { tab, label } (tab id: charts, tables, details, sig, dasha, timeline, rp, birthtime, today, predict, ask, journal, family, matching, horary, transits, muhurat, offer),
// ask: [ready-made questions that open the Ask tab pre-filled] }.
// "{DASHA_NOW}" in item 8 is replaced with this client's running periods from the loaded chart.
// Tone: warm and curious, but truthful — guidance, not certainty; nothing about remedies.
import { guest } from "../site.js";

export const DISCOVER_TITLE = "Discover what your horoscope can tell you";
export const DISCOVER_INTRO = "Thirteen questions people often ask. Open one to read a short answer, then “Know more” for the full picture.";

export const DISCOVER = [
  {
    id: "what",
    q: "What can this app do for me?",
    a: "It reads your birth chart with KP (Krishnamurti Paddhati) rules and answers real-life questions — home, marriage, career, health, travel, studies — in plain words, with the time window when the chart supports them most.",
    detail: {
      title: "What this app can do for you",
      lead: "Think of it as a careful reader of your birth chart that always shows its working. You ask about something that matters to you; it checks what your chart promises and, if the promise is there, when.",
      ill: "flow",
      sections: [
        { h: "Ask about the things that matter", list: [
          "Career: a new job, a promotion, a salary rise, a government job, starting a business.",
          "Relationships: marriage, a love relationship, and when the timing is supportive.",
          "Money and property: wealth, buying or selling property, a vehicle, a loan.",
          "Health: overall health, recovery, and periods that need extra care.",
          "Travel and studies: going abroad, settling abroad, education and exams, children.",
        ] },
        { h: "How an answer is built", p: "First the rule engine checks whether your chart promises the event, using the cuspal sub-lord method of KP. Only if it does, it looks through your planetary periods (Vimshottari dasha) for the stretch when the event is best supported, and gives it to you in ordinary dates — for example “between mid-December 2029 and early May 2030”." },
        { h: "Two kinds of explanation", p: "Every answer has “What this means for you” — the answer in everyday words — and “Astrological basis”, the same answer in KP terms for anyone who wants to see the reasoning. The full technical working is always one click away." },
        { h: "What it does not do", p: "It does not promise outcomes, and it does not suggest remedies. Treat it as guidance to plan with, alongside your own judgement and professional advice." },
        { h: "Ask in your own words", p: "Type a question the way you would say it — “When will I get a new job?”, “ghar kab lenge?” or “How will my son’s studies go?”. The app shows how it understood the question, so you can correct it with one click before relying on the answer. After every answer you get six “Ask next” questions on related topics, so one question can lead naturally to the next." },
        { h: "For the astrologer too", p: "Everything the client sees is backed by the full working: the sub-lord chain, the weighing of supporting and opposing houses, special checks, the complete timing table and a self-check footer. A PDF report of the visit can be made on this computer." },
      ],
      try: { tab: "predict", label: "Open Predictions" },
      ask: ["When will I get married?", "Will I get a promotion in the next 2 years?", "When could I buy a home?"],
    },
  },
  {
    id: "kp",
    q: "Why is KP astrology known for precise timing?",
    a: "KP divides each of the 27 stars into nine unequal “sub” portions — 249 in all around the zodiac. That fine division lets two charts born minutes apart give different answers, and lets timing narrow to months rather than years.",
    detail: {
      title: "Why KP is known for precise timing",
      lead: "KP — Krishnamurti Paddhati — was developed in the twentieth century to make predictions more specific. Its key idea is the “sub”.",
      ill: "subs",
      sections: [
        { h: "From signs to stars to subs", p: "The zodiac has 12 signs and 27 stars (nakshatras). KP splits every star into nine parts in the same proportions as the Vimshottari dasha years, so each part is unequal. Counting the places where a sub crosses a sign boundary, this gives 249 subs — the same 249 used for horary numbers." },
        { h: "The cuspal sub-lord decides", p: "Every house in your chart begins at a cusp. The planet ruling the sub where that cusp falls — the cuspal sub-lord — decides whether the matter of that house is promised. Its star lord shows the houses that decide the result, and its own sub lord shows how things unfold." },
        { h: "Timing from your periods", p: "Once a promise is found, the dasha, bhukti and antara periods whose lords signify the right houses mark when the event is supported. The app also looks at the finer sookshma periods inside the best window, and at transits, to point to the most focused stretch." },
        { h: "Why birth time matters", p: "Because a cusp can move into the next sub within a few minutes, KP needs an accurate birth time. That is why the app shows coordinates to the arc-minute and offers postdiction — a way to check the chart against events that have already happened." },
        { h: "Supporting and opposing houses", p: "For every event the app uses a fixed list of houses that support it and houses that work against it — for marriage, for example, 2, 7 and 11 support while 1, 6, 10 and 12 oppose. The verdict comes from how the sub-lord chain connects to these two groups, weighed at three levels." },
        { h: "Cross-checks", p: "Other cusps linked to the matter are examined as cross-checks. They can agree or disagree, but they never overturn the main verdict — a rule that keeps answers consistent." },
      ],
      try: { tab: "tables", label: "See your cusps and sub-lords" },
      ask: ["When is the right time for a job change?", "When could I travel abroad?"],
    },
  },
  {
    id: "when",
    q: "Can it tell me WHEN, not just IF?",
    a: "Yes. It first checks whether your chart promises the event at all. If it does, it searches your planetary periods for the stretch when the event is best supported and gives it in ordinary dates, with a short “most focused” stretch inside it where possible.",
    detail: {
      title: "From “if” to “when”",
      lead: "A clear answer to “when” only makes sense after “if”. The app keeps those two steps separate, in that order.",
      ill: "timeline",
      sections: [
        { h: "Step 1 — is it promised?", p: "The cuspal sub-lord of the house that governs your question is examined. The answer comes in everyday words such as “Clearly indicated”, “Likely, with some conditions”, “Uncertain — evenly balanced” or “Unlikely at present”. If the promise is not there, the app says so honestly and does not invent a date." },
        { h: "Step 2 — when is it supported?", p: "For a promised event, every dasha–bhukti–antara period in the range you choose (five years by default) is checked. Exactly one becomes the primary window — the most supportive time. Other good stretches are listed as secondary windows." },
        { h: "Step 3 — narrowing it down", p: "Inside the primary window the app looks at the sookshma (fourth-level) periods and keeps the ones that carry the supporting houses most sharply. Transits of the Sun and Moon over the window are listed for the astrologer." },
        { h: "Dates you can read", p: "All dates are shown in ordinary words, like “between mid-April and early June 2027”. The technical table with every period is under “Technical working” for anyone who wants it." },
        { h: "What the window means", p: "A window is a stretch when the chart supports the event — not a guarantee that it happens on a particular day. Effort, opportunity and circumstances still play their part. Many people find it useful to prepare before a window and act within it." },
        { h: "Looking further ahead", p: "The default is five years from today. Under Options in Predictions you can choose another start date and a range of up to thirty years, or ask in words: “Will I go abroad in 2028?”" },
      ],
      try: { tab: "predict", label: "Try a timing question" },
      ask: ["When will I get a new job?", "When is the best time to buy property?", "When will I get married?"],
    },
  },
  {
    id: "future",
    q: "How does my horoscope show my future?",
    a: "Your birth chart is a map of the sky at the moment you were born. Each of its twelve houses stands for an area of life, and the planets connected to those houses — together with the order of your planetary periods — show which areas come alive, and when.",
    detail: {
      title: "How a birth chart describes life ahead",
      lead: "A horoscope is not a prediction by itself. It is a map, and KP gives a method for reading it.",
      ill: "houses",
      sections: [
        { h: "Twelve houses, twelve areas of life", p: "The first house is you; the second, money and family; the fourth, home and property; the seventh, partnership and marriage; the tenth, career; the eleventh, gains and wishes fulfilled; and so on. Each event looks at a group of houses that support it and a group that works against it." },
        { h: "Planets as messengers", p: "In KP, what a planet brings depends mainly on the houses it signifies in your chart — through the star it sits in, the house it occupies and the houses it owns. The app shows these significators house by house and planet by planet." },
        { h: "Periods decide the timing", p: "The Vimshottari dasha runs through the nine planets in a fixed order over 120 years, starting from the Moon’s star at birth. Whatever a period’s lords signify is what that period tends to bring forward." },
        { h: "A reading, not a verdict on your life", p: "The chart shows tendencies and supportive times. Your choices, effort and circumstances still matter — the app is meant to help you plan with a clearer head." },
        { h: "From the general to the particular", p: "A general life reading sweeps nine key cusps and describes each life area as supportive, mixed or difficult, and shows which areas the running and next periods bring into focus. A specific question then looks at one area in depth, with its own timing." },
        { h: "Start with what matters to you", p: "Most people begin with the question on their mind today. The “Ask next” suggestions after each answer help you explore the areas around it." },
      ],
      try: { tab: "charts", label: "Look at your charts" },
      ask: ["What does my chart say about my life as a whole?", "How does my career look?"],
    },
  },
  {
    id: "horary",
    q: "What is a horary question, and when should I use it?",
    a: "Horary (prashna) answers one sincere question from a number you choose between 1 and 249, cast for the moment and place the question is judged. It needs no birth time, so it helps when the birth time is unknown or when one matter is pressing.",
    detail: {
      title: "Horary — asking by number",
      lead: "KP horary turns a single sincere question into its own chart. Your number picks the rising degree; the planets are taken for the moment of judgement.",
      ill: "number",
      sections: [
        { h: "How it works", list: [
          "Think of one clear question and pick a number from 1 to 249 without calculating.",
          "The app casts a chart for the moment and place of judgement, with the ascendant at the start of sub number N.",
          "The same rules then judge the question; the dasha runs from the Moon at that moment.",
        ] },
        { h: "When it helps most", p: "When the birth time is unknown or doubtful; when a question is urgent and specific (“Will this deal go through?”); or as a second opinion beside the birth chart." },
        { h: "Special checks in horary", p: "If the deciding star lord is retrograde at the moment of judgement, the matter is shown as “On hold for now” until it turns direct. The ruling planets of the moment are used to confirm the timing, and the Moon is checked to see whether the question is well placed." },
        { h: "One question, one chart", p: "Ask each separate matter with its own number. Horary records can be saved under the client so you can come back to them." },
        { h: "Choosing the number", p: "Let the number come naturally — the first one that comes to mind when you think of the question. Do not pick a “lucky” number or try again until you like the answer; the first sincere number is the one that counts." },
        { h: "Timing in horary", p: "If the question is promised, timing comes from the dasha periods counted from the Moon at the moment of judgement, starting from the judgement date. The answer shows these dates in plain words, just like a birth-chart answer." },
      ],
      try: { tab: "horary", label: "Open Horary" },
    },
  },
  {
    id: "birthtime",
    q: "What if I don't know my exact birth time?",
    a: "KP is sensitive to birth time, because cusps move into the next sub within minutes. If your time is uncertain, a horary question needs no birth time at all, postdiction lets you test a birth time against events you already know, and the Birth time tab lists candidate times around the recorded one for the astrologer to choose from.",
    detail: {
      title: "When the birth time is uncertain",
      lead: "An approximate birth time does not make the chart useless, but it does change how much weight a fine answer can carry.",
      ill: "clock",
      sections: [
        { h: "Why minutes matter", p: "The ascendant moves through roughly one degree every four minutes, and the cusps move with it. A cusp’s sub-lord can change with a difference of a few minutes — or even one arc-minute of the birth place’s coordinates." },
        { h: "Option 1 — horary", p: "A horary chart is cast from a number you choose and the moment of judgement. It needs no birth data, so it can answer a specific question cleanly." },
        { h: "Option 2 — test the time with past events", p: "Postdiction checks whether the chart reflects events that have already happened, such as a marriage or a job change on a known date. The app analyses blind and then shows “Confirmed”, “Partly confirmed” or “Not confirmed by the chart”. Several confirmations give more confidence in the recorded time." },
        { h: "Option 3 — the Birth time helper", p: "The Birth time tab (Chart row) looks from two minutes to two hours either side of the recorded time. It lists the short stretches in which the rising degree keeps the same sign, star, sub and sub-sub lords, and checks each against the ruling planets of the moment and against two to six past events you enter. It only narrows the time: the astrologer decides, and nothing changes until a corrected time is saved in the client’s details." },
        { h: "Good habits", list: [
          "Use the time from a birth certificate or hospital record where possible.",
          "Enter the birth place carefully; the coordinates matter.",
          "Treat answers from an uncertain time as tentative.",
        ] },
        { h: "What the app shows you", p: "The chart header and the PDF show the coordinates in degrees and minutes, and the Planets & cusps tab shows each cusp’s sub and sub-sub lord with how far the cusp has moved through its sub. A cusp very close to the edge of a sub is a sign that a small change in birth time could matter." },
        { h: "If the time is approximate", p: "Use the readings as a broad guide, check two or three past events, and prefer horary for any single urgent question." },
      ],
      try: { tab: "birthtime", label: "Open the Birth time helper" },
      ask: ["I got married on 12 May 2001 — does my chart show it?"],
    },
  },
  {
    id: "family",
    q: "Can I ask about my spouse, children or parents?",
    a: "Yes. KP judges a relative from your own chart by turning it so that their house becomes the first: the 7th for a spouse, the 5th for the first child, the 4th for mother, the 9th for father. Timing still follows your own periods.",
    detail: {
      title: "Questions about the people you love",
      lead: "You can ask about family members without their birth details. KP reads them from your chart by rotating it.",
      ill: "rotate",
      sections: [
        { h: "How rotation works", p: "Each relative has a house in your chart. That house is taken as their first house, and every other house is counted from there. A question about your child’s studies, for example, is judged from the 5th house treated as the child’s 1st." },
        { h: "Who can be asked about", list: [
          "Spouse (7th), mother (4th), father (9th).",
          "First child (5th), second child (7th), third child (9th), grandchild (9th).",
          "Elder sibling (11th), younger sibling (3rd), friend (11th).",
          "Father-in-law (3rd), mother-in-law (10th), business partner (7th), boss (10th).",
        ] },
        { h: "Just ask naturally", p: "In the Ask tab you can type “my son’s education” or “will my wife get a promotion”. The app recognises the relation and rotates the chart itself. In Predictions, choose the person under “Question is about”." },
        { h: "Good to know", p: "The timing uses your own dasha periods. If the relative’s own birth details are known, adding them as a separate client gives a fuller reading." },
        { h: "The Family tab", p: "Relatives can be linked in the Family tab — another saved client, or someone without birth details. Each card shows the relative’s lagna, Moon star and running period from their own chart. For a relative with a chart, the same question can be checked from their chart and from yours, side by side; the two answers are never merged into one." },
        { h: "Examples", p: "“When will my daughter marry?” is judged from the 5th house as her 1st, so her 7th is your 11th. “Will my father recover?” is judged from the 9th house as his 1st. “Will my elder brother go abroad?” is judged from the 11th. You do not need to count any of this — the app does it and says so in the astrological basis." },
        { h: "Childbirth for a relative", p: "Childbirth depends on the gender of the chart judged, so for a relative the app needs that gender to be given. For your own chart it uses the client’s gender if it is recorded." },
      ],
      try: { tab: "ask", label: "Ask about a relative" },
      ask: ["How will my son's studies go?", "Will my wife get a promotion?", "How will my mother's health be?"],
    },
  },
  {
    id: "dasha",
    q: "What are dasha periods, and which one am I in now?",
    a: "Dashas are the planetary periods of the Vimshottari system — nine planets ruling in turn over 120 years, each divided into smaller periods. {DASHA_NOW}",
    detail: {
      title: "Dasha periods — the clock of your chart",
      lead: "{DASHA_NOW}",
      ill: "dasha",
      sections: [
        { h: "The 120-year cycle", p: "Vimshottari dasha gives each planet a fixed span: Ketu 7 years, Venus 20, Sun 6, Moon 10, Mars 7, Rahu 18, Jupiter 16, Saturn 19 and Mercury 17. Your sequence starts from the star the Moon occupied at birth, part-way through its period." },
        { h: "Periods within periods", p: "Each mahadasha divides into nine bhuktis in the same proportions, each bhukti into antaras, then sookshmas and pranas. The app shows all five levels in the Dasha tab — click a period to open the next level." },
        { h: "How periods bring events", p: "A period brings forward what its lords signify. When the mahadasha, bhukti and antara lords all connect to the houses that support an event, that stretch becomes a strong window for it." },
        { h: "Reading your own periods", p: "The Dasha tab opens at the period running now, and the Timeline tab draws your whole life as one coloured ribbon of periods with a “You are here” marker. Predictions and Ask then tell you which of these periods support the question you care about." },
        { h: "Balance at birth", p: "Nobody starts a dasha at its beginning. The Moon’s position inside its star at birth decides how much of the first period is left — the “balance at birth” shown at the top of the Dasha tab. From there the periods follow one another in the fixed order." },
        { h: "A quick example", p: "If your Moon was in a star ruled by Venus, your life begins in the Venus mahadasha; after it come the Sun, Moon, Mars, Rahu, Jupiter, Saturn, Mercury and Ketu periods, and the cycle repeats." },
        { h: "Why the current period matters", p: "The running mahadasha sets the broad theme of several years, while the bhukti and antara set the tone of months. That is why the same promise can feel quiet for a long time and then come alive in a particular stretch." },
      ],
      try: { tab: "timeline", label: "See your life timeline" },
      ask: ["What does my chart say about my life as a whole?"],
    },
  },
  {
    id: "planets",
    q: "What do the nine planets mean in my life?",
    a: "Tradition links each of the nine planets with themes — the Sun with authority, the Moon with the mind, Venus with comforts and so on. In KP, though, what a planet does for you depends mainly on the houses it signifies in your chart.",
    detail: {
      title: "The nine planets, and how KP reads them",
      lead: "The nine grahas are the Sun, Moon, Mars, Mercury, Jupiter, Venus, Saturn and the two nodes, Rahu and Ketu.",
      ill: "planets",
      sections: [
        { h: "Traditional themes", list: [
          "Sun — vitality, father, authority.  Moon — mind, mother, feelings.",
          "Mars — energy, courage, land.  Mercury — speech, trade, learning.",
          "Jupiter — wisdom, guidance, growth.  Venus — love, comforts, vehicles.",
          "Saturn — work, discipline, patience.  Rahu and Ketu — the nodes, which act for the planets they are linked with.",
        ] },
        { h: "What matters most in KP", p: "KP looks less at a planet’s general nature and more at its significations: the houses it signifies through the star it sits in, the house it occupies and the houses it owns. A planet in the star of a 10th-house significator, for example, can bring career matters forward in its period." },
        { h: "Rahu and Ketu", p: "The nodes give the results of the planets they are conjoined with or aspected by, of their sign lord and of their star lord. The app lists these “agents” separately so you can see what each node represents in your chart." },
        { h: "Where to see it", p: "The Significators tab shows, house by house and planet by planet, which planets signify what in your own chart." },
        { h: "An example from a chart", p: "Suppose Venus sits in the star of a planet that signifies the 2nd, 7th and 11th houses. Whatever Venus’s traditional themes, in KP it now carries family, partnership and fulfilment of wishes — so its periods can support marriage in that chart. In another chart the same Venus might carry the 6th, 8th and 12th instead." },
        { h: "Retrograde planets", p: "A retrograde star lord in the sub-lord chain is read as delay, not denial: things may take longer or need a second attempt. In horary, it puts the matter on hold until the planet turns direct." },
      ],
      try: { tab: "sig", label: "See your significators" },
    },
  },
  {
    id: "postdiction",
    q: "How do I check whether a past event matches my chart?",
    a: "Use postdiction: tell the app an event that already happened and its date — “I changed jobs in June 2015”. It analyses the chart blind, then shows whether the periods running on that date support such an event.",
    detail: {
      title: "Checking your chart against the past",
      lead: "Before trusting a chart about the future, it is reassuring to see it describe the past. Postdiction does exactly that.",
      ill: "check",
      sections: [
        { h: "How to do it", list: [
          "In Predictions, pick the event and fill in “Postdiction: event happened on”.",
          "Or simply type it in Ask: “I got married on 12 May 2001 — does my chart show it?”",
          "A month or a year is accepted too; the middle of that month or year is then checked.",
        ] },
        { h: "What you get", p: "The analysis is made blind first, and only then compared with the date. The result is “Confirmed by the chart”, “Partly confirmed by the chart” or “Not confirmed by the chart”, with the periods that were running and the reasons." },
        { h: "Reading a “not confirmed”", p: "A mismatch can mean the recorded birth time is slightly off, that the event belongs to a different area of life in the chart, or simply that the rules do not capture every case. No rule is changed to force a match." },
        { h: "Why it is worth doing", p: "Two or three confirmations from well-dated events give more confidence in the birth time — and so in every future reading made from it." },
        { h: "Which events to use", p: "Choose events with clear, well-known dates: a wedding, the start of a new job, the birth of a child, moving abroad, buying a home. Events with a vague date, or things that happened gradually, are harder to test." },
        { h: "Good practice", p: "Check events from different areas of life — one career event, one family event, one move. If they agree, the birth time is probably right; if several disagree, it is worth looking at the recorded time again." },
      ],
      try: { tab: "predict", label: "Open Predictions" },
      ask: ["I changed my job in June 2015 — is it visible in my chart?", "I bought a house in 2010 — does my chart show it?"],
    },
  },
  {
    id: "styles",
    q: "What is the difference between North and South Indian charts?",
    a: "They are two ways of drawing the same chart. The North Indian style fixes the houses (the first house is always at the top centre); the South Indian style fixes the signs. The planets and the reading are identical.",
    detail: {
      title: "North and South Indian charts",
      lead: "Same sky, two drawings. Choose whichever you are used to — the app can show both.",
      ill: "styles",
      sections: [
        { h: "North Indian style", p: "A square divided into diamonds and triangles. The houses stay in fixed places — the 1st house is the top-centre diamond, and the houses run anticlockwise. The sign number is written in each house." },
        { h: "South Indian style", p: "A square of twelve boxes around the edge. The signs stay in fixed places — Pisces top left, Aries next to it, running clockwise. The ascendant is marked in whichever box it falls." },
        { h: "Three drawings in the app", list: [
          "Rasi chart — planets by sign.",
          "KP Bhava chart — planets by Placidus house, with each cusp’s sign and degree.",
          "Navamsa (D9) — planets by navamsa sign.",
        ] },
        { h: "Switching", p: "Use the North Indian / South Indian buttons in the Charts tab. Your choice is remembered, and you can set the default in Settings. Whichever style is on screen, the planets, houses, dashas and every answer stay exactly the same, because they are calculated from the same positions." },
        { h: "Which one should I use?", p: "Whichever is familiar. Families in the north of India usually read the diamond-shaped chart; in the south, the square chart with fixed signs is more common. An astrologer can read both equally well." },
        { h: "Why KP adds the Bhava chart", p: "KP uses Placidus house cusps, so a planet can fall in a different house than the sign alone suggests. The KP Bhava chart shows where each planet actually falls by house, which is what the rules use." },
        { h: "Printing", p: "The PDF report draws the charts in the style you choose, so the client takes home the drawing they recognise." },
      ],
      try: { tab: "charts", label: "Open your charts" },
    },
  },
  {
    id: "days",
    q: "Can the chart help me with a day, a good moment or the year ahead?",
    a: "Yes, in three modest ways: a short note on which areas of life today brings into focus for your chart, a search for good moments to begin an event such as a marriage or a move, and a twelve-month booklet of the periods and windows ahead.",
    detail: {
      title: "Days, moments and the year ahead",
      lead: "The same KP rules that answer “if” and “when” can also describe a single day, judge the moment to begin something, and lay out a whole year.",
      ill: "timeline",
      sections: [
        { h: "Today for you", p: "Each day the Moon moves into a new part of the sky while your own dasha periods run on. Where the houses the Moon’s lords signify in your chart agree with those of your running periods, those areas of life are in focus. The note says what the day is good for and what to go gently with — tendencies of the day, never fixed events, and no lucky numbers or colours." },
        { h: "A good moment to begin", p: "For a marriage, a house-warming, a new job, a business, a vehicle, a journey abroad or a planned medical procedure, the Muhurat finder looks at every few minutes of a range you choose. The rising degree of the moment must connect to the houses that support the event and to none that oppose it, and your own running period and the Moon are weighed too. Your birth chart’s promise for the event is checked first: a good moment supports a beginning, it cannot create what the chart does not promise." },
        { h: "The year ahead", p: "The yearly forecast booklet shows the dasha periods crossing the next twelve months, the life areas each month brings into focus, and the months that fall in the timing windows for career, property, money, health and travel — in plain words, ready to print." },
        { h: "How to read them", p: "All three come from fixed rules, the same for every chart, with the working shown for the astrologer. They are guidance to plan with, alongside your own judgement and professional advice." },
      ],
      try: { tab: "today", label: "Open Today" },
      ask: ["What does my chart say about my life as a whole?"],
    },
  },
  {
    id: "privacy",
    q: "How private is my data?",
    a: "Everything stays on this computer. Charts are calculated locally, client records are kept in one file on this PC, and even the AI that words answers runs on this machine. Nothing is sent over the internet.",
    detail: {
      title: "Your data stays on this PC",
      lead: "The app was built to work fully offline, so private details never need to leave the room.",
      ill: "lock",
      sections: [
        { h: "Where things are kept", list: [
          "Client and horary records, the question journal and family links: one file on this computer (data\\clients.sqlite).",
          "Settings: one small file next to it.",
          "Place names and coordinates: an offline place list, also on this computer.",
        ] },
        { h: "Calculations", p: "Planet positions are computed with the Swiss Ephemeris on this PC. No online service is used for charts, dashas or predictions." },
        { h: "The local AI", p: "Typed questions are understood and answers are worded by a language model running in LM Studio on this same computer, reached only through a local address. It receives the question and the rule engine’s findings — never the client’s name or birth details." },
        { h: "Questions and reports", p: "Answered questions are saved in the client’s Journal, in the same file on this PC (this can be switched off in Settings); the Ask conversation itself is kept only on the open page. PDF reports and share-card pictures are made on this PC and saved where you choose — nothing is uploaded. If a PDF cannot be made, a printable page opens instead — still on this computer." },
        { h: "Who can see it", p: "Only someone using this computer can open the app — it accepts connections from this PC alone. There are no user accounts, no cloud copy and no sharing unless you choose to give someone a PDF." },
        { h: "Backing up", p: "Because everything is in one file, backing up is simple: copy data\\clients.sqlite to a safe place, such as a USB drive, and copy it back to restore. Keep backups as private as the computer itself." },
        { h: "Deleting a record", p: "A client or a saved horary record can be deleted from inside the app; the app asks before deleting, because it cannot be undone." },
      ],
      try: { tab: "offer", label: "See what we offer" },
    },
  },
];

// The public guest version stores data on a server and uses a cloud AI, so its privacy answer is different.
if (guest) {
  Object.assign(DISCOVER.find((d) => d.id === "privacy"), {
    a: `There is no sign-up. What you enter is kept on this website’s server for your visit and deleted after ${guest.hours} hours without use. Typed questions are sent to a cloud AI service.`,
    detail: {
      title: "What happens to your data",
      lead: "This is the public guest version. For complete privacy, install the free app on your own computer instead.",
      ill: "lock",
      sections: [
        { h: "Where things are kept", p: `Charts, records and the journal are kept on this website’s server, in a space tied to a cookie in your browser. They are deleted after ${guest.hours} hours without use, or when the site restarts on a new machine. The people who run the server can technically read them.` },
        { h: "The cloud AI", p: "A typed question and the rule engine’s findings are sent to a cloud AI service. The app does not send saved names, birth details or notes, but anything you type into a question goes with it, so leave private details out." },
        { h: "Who can see it", p: "Other visitors cannot see your records. Anyone who can use this browser can, until the session expires." },
        { h: "Deleting and keeping", p: "Delete a person from the Clients page to remove their records at once. Nothing is backed up: save reports as PDF if you want to keep them." },
      ],
      try: { tab: "offer", label: "See what we offer" },
    },
  });
}

// One-line everyday themes of the nine planets (the same words as "Traditional themes" above). Used by
// the Timeline tab's "your current period" card. In KP what a period brings depends mainly on the houses
// its lord signifies in the chart — the Timeline card says so.
export const PLANET_THEMES = {
  Sun: "vitality, father, authority", Moon: "mind, mother, feelings", Mars: "energy, courage, land",
  Mercury: "speech, trade, learning", Jupiter: "wisdom, guidance, growth", Venus: "love, comforts, vehicles",
  Saturn: "work, discipline, patience", Rahu: "a node: it acts for the planets it is linked with",
  Ketu: "a node: it acts for the planets it is linked with",
};

// Small original illustrations (viewBox 0 0 240 120). Classes: f1 = soft accent fill, f2 = surface fill,
// ln = line, ac = accent fill, tx = text. Colours come from the theme (engage.css).
export const ILLUSTRATIONS = {
  flow: `<rect class="f1" x="6" y="38" width="62" height="44" rx="8"/><text class="tx" x="37" y="64" text-anchor="middle">Question</text>
    <path class="ln" d="M70 60h18m-6-5 6 5-6 5"/><rect class="f1" x="90" y="38" width="62" height="44" rx="8"/><text class="tx" x="121" y="57" text-anchor="middle">Promised?</text><text class="tx" x="121" y="71" text-anchor="middle">(sub-lord)</text>
    <path class="ln" d="M154 60h18m-6-5 6 5-6 5"/><rect class="ac" x="174" y="38" width="60" height="44" rx="8"/><text class="tx inv" x="204" y="57" text-anchor="middle">When</text><text class="tx inv" x="204" y="71" text-anchor="middle">(dasha)</text>`,
  subs: `<circle class="f2 ln" cx="70" cy="60" r="50"/>${Array.from({ length: 27 }, (_, i) => { const a = (i / 27) * Math.PI * 2; return `<line class="ln thin" x1="${70 + 30 * Math.cos(a)}" y1="${60 + 30 * Math.sin(a)}" x2="${70 + 50 * Math.cos(a)}" y2="${60 + 50 * Math.sin(a)}"/>`; }).join("")}<circle class="f1" cx="70" cy="60" r="28"/><text class="tx" x="70" y="64" text-anchor="middle">27 stars</text>
    <path class="ln" d="M126 60h14"/>${[0, 7, 20, 26, 36, 43, 61, 77, 96].map((x, i, arr) => `<rect class="${i % 2 ? "f1" : "ac"}" x="${144 + x}" y="44" width="${(arr[i + 1] ?? 105) - x}" height="32"/>`).join("")}<text class="tx" x="196" y="96" text-anchor="middle">one star = 9 unequal subs</text>`,
  timeline: `<line class="ln" x1="10" y1="62" x2="230" y2="62"/>${[10, 54, 98, 142, 186, 230].map((x) => `<line class="ln" x1="${x}" y1="56" x2="${x}" y2="68"/>`).join("")}<rect class="f1" x="120" y="48" width="70" height="28" rx="6"/><rect class="ac" x="138" y="54" width="22" height="16" rx="4"/><text class="tx" x="155" y="40" text-anchor="middle">best window</text><text class="tx" x="149" y="96" text-anchor="middle">most focused stretch</text><circle class="ac" cx="30" cy="62" r="5"/><text class="tx" x="30" y="86" text-anchor="middle">now</text>`,
  houses: `<rect class="f2 ln" x="60" y="4" width="112" height="112"/><path class="ln" d="M60 4l112 112M172 4L60 116M116 4l56 56-56 56-56-56z"/><text class="tx" x="116" y="40" text-anchor="middle">1 · you</text><text class="tx" x="88" y="64" text-anchor="middle">4</text><text class="tx" x="116" y="90" text-anchor="middle">7</text><text class="tx" x="144" y="64" text-anchor="middle">10</text><circle class="ac" cx="116" cy="26" r="4"/>`,
  number: `<rect class="f1" x="80" y="18" width="80" height="84" rx="12"/><text class="tx big" x="120" y="70" text-anchor="middle">108</text><text class="tx" x="120" y="114" text-anchor="middle">a number from 1 to 249</text><circle class="ac" cx="40" cy="60" r="16"/><text class="tx inv" x="40" y="65" text-anchor="middle">?</text><path class="ln" d="M58 60h18"/>`,
  clock: `<circle class="f2 ln" cx="70" cy="60" r="44"/><path class="ln" d="M70 60V30M70 60l20 12"/><circle class="ac" cx="70" cy="60" r="4"/><path class="ln" d="M130 40h90M130 60h70M130 80h80"/><text class="tx" x="175" y="104" text-anchor="middle">a few minutes can change a sub</text>`,
  rotate: `<circle class="f2 ln" cx="120" cy="60" r="48"/>${Array.from({ length: 12 }, (_, i) => { const a = (i / 12) * Math.PI * 2 - Math.PI / 2; return `<text class="tx" x="${120 + 38 * Math.cos(a)}" y="${64 + 38 * Math.sin(a)}" text-anchor="middle">${i + 1}</text>`; }).join("")}<path class="ln" d="M190 30a70 70 0 0 1 0 60m-8-4 8 4 4-8"/><text class="tx" x="214" y="64" text-anchor="middle">5th</text><text class="tx" x="214" y="78" text-anchor="middle">as 1st</text>`,
  dasha: `${[["Ke", 7], ["Ve", 20], ["Su", 6], ["Mo", 10], ["Ma", 7], ["Ra", 18], ["Ju", 16], ["Sa", 19], ["Me", 17]].reduce((acc, [p, y]) => { const x = acc.x; acc.s += `<rect class="${acc.i % 2 ? "f1" : "ac"}" x="${x}" y="44" width="${y * 1.9}" height="30"/><text class="tx${acc.i % 2 ? "" : " inv"}" x="${x + y * 0.95}" y="64" text-anchor="middle">${p}</text>`; acc.x += y * 1.9; acc.i += 1; return acc; }, { s: "", x: 6, i: 0 }).s}<text class="tx" x="120" y="96" text-anchor="middle">120 years, nine periods</text>`,
  planets: `${["Su", "Mo", "Ma", "Me", "Ju", "Ve", "Sa", "Ra", "Ke"].map((p, i) => `<circle class="${i % 2 ? "f1" : "ac"}" cx="${18 + i * 25.5}" cy="60" r="11"/><text class="tx${i % 2 ? "" : " inv"}" x="${18 + i * 25.5}" y="64" text-anchor="middle">${p}</text>`).join("")}`,
  check: `<rect class="f1" x="30" y="24" width="180" height="72" rx="10"/><path class="ln" d="M50 50h80M50 70h60"/><circle class="ac" cx="176" cy="60" r="20"/><path class="ln inv-ln" d="M166 60l7 7 13-14"/>`,
  styles: `<rect class="f2 ln" x="16" y="10" width="96" height="96"/><path class="ln" d="M16 10l96 96M112 10L16 106M64 10l48 48-48 48-48-48z"/><rect class="f2 ln" x="128" y="10" width="96" height="96"/><path class="ln" d="M128 34h96M128 82h96M152 10v96M200 10v96"/><rect class="f1" x="152" y="34" width="48" height="48"/><text class="tx" x="64" y="118" text-anchor="middle">North</text><text class="tx" x="176" y="118" text-anchor="middle">South</text>`,
  lock: `<rect class="f1" x="20" y="30" width="110" height="70" rx="8"/><rect class="f2 ln" x="34" y="42" width="82" height="44" rx="4"/><path class="ln" d="M60 100h30"/><rect class="ac" x="152" y="56" width="54" height="44" rx="6"/><path class="ln" d="M162 56V44a17 17 0 0 1 34 0v12"/><circle class="f2" cx="179" cy="76" r="5"/>`,
};
