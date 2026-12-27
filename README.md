# KP Astrology

**Ask your birth chart a question in everyday words, and get a plain answer with dates.**
Free, open source, and private: it runs entirely on your own computer.

[**See it in action**](#see-it-in-action) · [**Install**](#quick-start-windows) · [**How it works**](#how-it-works)

<img src="docs/screenshots/theme-cosmic.png" alt="A client's page in the Cosmic Night theme" width="100%">

- **Real questions, plain answers**: career, marriage, property and more, in English or Hinglish
- **Says when, not just whether**: dated windows worked out from your dasha periods
- **The AI cannot invent a verdict**: written rules decide; the local model only reads the question and words replies
- **Your data stays with you**: no account, no subscription, no cloud
- **A full KP workbench**: charts, sub lords, significators, horary, matching, muhurat and PDF reports

## See it in action

All screens below use made-up sample people.

### Ask a question
"When will I get married?"

<img src="docs/screenshots/answer-yes.png" alt="Answer: marriage clearly indicated, with a date window" width="100%">

It does not always say yes:

<table><tr>
<td width="50%" valign="top"><img src="docs/screenshots/answer-maybe.png" alt="Will I get a promotion in the next 2 years?" width="100%"><br><b>Will I get a promotion in the next 2 years?</b><br>Could go either way, with the dates to watch.</td>
<td width="50%" valign="top"><img src="docs/screenshots/answer-hinglish.png" alt="kya main apna ghar khareed paunga?" width="100%"><br><b>kya main apna ghar khareed paunga?</b><br>A Hinglish question, answered honestly: unlikely at present.</td>
</tr></table>

### Every day, and for big decisions
<table><tr>
<td width="50%" valign="top"><img src="docs/screenshots/today.png" alt="Today for you" width="100%"><br><b>Today for you</b><br>The nine planets and what today favours.</td>
<td width="50%" valign="top"><img src="docs/screenshots/muhurat.png" alt="Muhurat finder" width="100%"><br><b>Muhurat finder</b><br>Good moments to begin a ceremony or a venture.</td>
</tr></table>

<table><tr>
<td width="50%" valign="top"><img src="docs/screenshots/matching.png" alt="Marriage matching" width="100%"><br><b>Marriage matching</b><br>Two charts compared, with shared timing.</td>
<td width="50%" valign="top"><img src="docs/screenshots/journal.png" alt="Question journal" width="100%"><br><b>Question journal</b><br>Every answer saved, so you can record what really happened.</td>
</tr></table>

### For students and practitioners of KP
<table><tr>
<td width="50%" valign="top"><img src="docs/screenshots/charts.png" alt="Charts" width="100%"><br><b>Charts</b><br>Rasi, KP Bhava and Navamsa, North or South Indian style.</td>
<td width="50%" valign="top"><img src="docs/screenshots/significators.png" alt="Significators" width="100%"><br><b>Significators</b><br>House-wise and planet-wise, at a glance.</td>
</tr></table>

<table><tr>
<td width="50%" valign="top"><img src="docs/screenshots/timeline.png" alt="Life timeline" width="100%"><br><b>Life timeline</b><br>Your dasha periods, with a You are here marker.</td>
<td width="50%" valign="top"><img src="docs/screenshots/dasha.png" alt="Dasha tree" width="100%"><br><b>Dasha tree</b><br>Open any period down to the fifth level.</td>
</tr></table>

### Made to be welcoming
<table><tr>
<td width="50%" valign="top"><img src="docs/screenshots/discover.png" alt="Discover" width="100%"><br><b>Discover</b><br>Common questions about KP, answered for newcomers.</td>
<td width="50%" valign="top"><img src="docs/screenshots/theme-temple.png" alt="Seven themes" width="100%"><br><b>Seven themes</b><br>Navagraha Temple shown here.</td>
</tr></table>

Also included: horary (1 to 249), transits, family charts, a birth-time helper, a yearly forecast booklet and PDF reports.

**Want others to use it from a browser?** See [DEPLOY.md](DEPLOY.md) for the public guest version.

## How it works

1. You type a question.
2. A model in [LM Studio](https://lmstudio.ai) on your computer works out which life event you mean.
3. Written KP rules (see [RULES.md](RULES.md)) decide the verdict and the dates.
4. The answer comes back in plain words, with the full technical working available.

Everything except the **Ask** tab works without LM Studio. If the app is useful to you, a star helps others find it.

## For developers

Offline Krishnamurti Paddhati workbench: a calculation engine (`kp/`, Phase 1) and a local
web app (`app/`, Phase 2). Nothing is fetched from the internet at runtime.

## Quick start (Windows)

Needs Python 3.12. LM Studio is optional (only the Ask tab uses it).

```powershell
git clone https://github.com/rajeshm18/kp-astrology.git
cd kp-astrology
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\start.bat
```

The first run builds the offline place database and adds one made-up "Sample Client". Your own client
records stay in `data\clients.sqlite` on your computer and are excluded from git.

## License

[GNU AGPL v3](LICENSE). The app uses the Swiss Ephemeris (`pysweph`), which is AGPL or commercially licensed.
Place data: GeoNames, CC BY 4.0. For study and guidance only; not professional advice.

## Web app (Phase 2)

Double-click **`start.bat`** — it starts the server with the venv Python on
<http://127.0.0.1:8765> (bound to 127.0.0.1 only) and opens the default browser.
Manual start: `.\.venv\Scripts\python.exe -m app [--port 8765] [--data-dir DIR]`. `--data-dir` (or the
`KP_DATA_DIR` environment variable) runs the app on another folder's `clients.sqlite` and `settings.json`
— use it to test on a copy without touching `data\`.

Batch 1 added the Timeline, Journal and Family tabs and the Share card (see `USER_GUIDE.md`, `RULES.md`
"Batch 1"). Their data lives in two new tables of `data\clients.sqlite` (`journal`, `family_links`), created
at start-up with `CREATE TABLE IF NOT EXISTS`; existing tables are never altered.

Batch 2 added **Today for you** (card above the tabs + Today tab), the **Muhurat** tab and the **Yearly forecast** PDF booklet (see `USER_GUIDE.md`, `RULES.md` "Batch 2"; modules `kp_rules/daily.py`, `muhurat.py`, `yearly.py`, `kp_llm/yearly.py`). No new tables: a saved muhurat is a Journal entry (kind `muhurat`). API: `POST /api/clients/{id}/today` `{date?, time?, lat?, lon?, tz?, label?, days?}`; `GET /api/muhurat/types`; `POST /api/clients/{id}/muhurat` `{type, date_from, date_to, exclude_night?, weekdays?, proceed?, limit?, place…}` → `{job}`; `POST /api/clients/{id}/muhurat/journal` `{search, window}`; `POST /api/clients/{id}/yearly` `{start_month?, events?, polish?, mode: pdf|print}` → `{job}`; `GET /api/jobs/{job}` (progress / result), `GET /api/jobs/{job}/pdf`; `GET /yearly.html?job=`.

Batch 3 added the **Matching** tab (marriage matching of two saved charts, KP only — no guna milan / Manglik) and the **Birth time** tab (birth-time helper that suggests candidate stretches; it never writes). See `USER_GUIDE.md`, `RULES.md` "Batch 3" (B3-M1…M10, B3-R1…R11); modules `kp_rules/matching.py`, `kp_rules/rectify.py`, user-facing text in `kp_rules/batch3_text.py` and `app/static/js/content/batch3_strings.js`, styles `app/static/css/batch3.css`. No new tables: a saved matching is a Journal entry (kind `matching`, excluded from the track record); the journal settings fingerprint now also records the birth date / time / UTC offset used. API: `GET /api/clients/{id}/matching/partners`; `POST /api/clients/{id}/matching` `{partner_id, anchor_date?, range_years?}` (same id → 422); `POST /api/clients/{id}/matching/journal` (same body; saves in both journals); `POST /api/clients/{id}/birthtime` `{span_minutes (2–120), events: [{event_id, date}] (0 or 2–6; father_passing / mother_passing need sensitive events), judgement?: {datetime?, lat?, lon?, tz?, label?}}` → `{job}`; `POST /api/clients/{id}/birthtime/compare` `{time}` → what-if chart and differences (not saved).

One-off setup (start.bat does the second step automatically if needed):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.build_places      # data/geonames/*.txt -> data/places.sqlite (~35 MB, ~2 s)
```

Features: client list (search / add / edit / delete), birth-data form with offline place
autocomplete (GeoNames; historical names such as Madras, Bombay, Calcutta also match) and a
manual UTC-offset override; chart view with North / South Indian Rasi and KP Bhava charts
(hand-written SVG), planets and cusps tables, house- and planet-wise significators,
Rahu/Ketu agency, Vimshottari dasha tree (Mahadasha → Bhukti → Antara → Sookshma → Prana,
lazy-loaded, current periods highlighted), ruling planets "now"; settings page; light/dark
theme; A4 print stylesheet.

Data files (all in `data/`): `places.sqlite` (read-only, rebuildable), `clients.sqlite`
(client profiles — back this up), `settings.json` (app defaults).

### API (JSON, same origin)

| method | path | |
|---|---|---|
| GET | `/api/places?q=chenn&limit=15` | prefix match on name / ASCII name / alternate names, then substring; ranked by population. `q="chennai, tamil"` narrows by state/country |
| GET / POST | `/api/clients[?q=]` | list (search name, place, notes) / create |
| GET / PUT / DELETE | `/api/clients/{id}` | read / replace / delete |
| GET | `/api/clients/{id}/chart[?ayanamsa=&node=&nutation=&year_days=&custom_value=]` | `{chart, input, now_jd, dasha_now, client}`; `chart` is exactly `kp.compute_chart(...)` |
| POST | `/api/chart` | raw birth data (+ optional `settings`) → same payload |
| POST | `/api/dasha/expand` | `{lords, start_jd, end_jd, tz}` → the 9 sub-periods |
| GET | `/api/ruling-planets[?lat=&lon=&tz=&label=]` | ruling planets now (default place from settings) |
| GET / PUT | `/api/settings` | ayanamsa, custom value, node, nutation, dasha year, default chart style, ruling-planet place |
| GET | `/api/about` | |

A manual UTC offset (`"+05:53:20"`, `"5.5"`) overrides the IANA zone. Placidus failures
(polar latitudes) return HTTP 422 with `kind: "placidus"` and the engine's message.
The server sends a strict Content-Security-Policy (`default-src 'self'`), refuses
non-local Host headers and cross-origin requests, and requires JSON for writes.

### Chart conventions
* North Indian: houses fixed, house 1 = top-centre diamond, counter-clockwise (2 top-left,
  4 left diamond, 7 bottom, 10 right); the sign number (1 = Aries) is written in each house.
* South Indian: signs fixed, Pisces top-left, Aries next, clockwise; lagna sign marked with a
  diagonal stroke and an "As" entry.
* Rasi chart: planets by sign, lagna sign as house 1. KP Bhava chart: North style places
  planets by Placidus house and shows each cusp's sign and degree; South style lists cusps
  (Roman numerals) and planets in zodiacal order inside each sign.
* Degrees shown are within the sign, truncated. R = retrograde (not marked on the nodes).

Place data: GeoNames (www.geonames.org), CC BY 4.0.

## Predictions (Phase 3)

Deterministic rule engine `kp_rules/` (pure Python, no web dependency, no LLM) encoding the
owner's KP **Master Protocol v4.0**, plus a **Predictions** tab in the chart view.
Every interpretation / gap-fill of the protocol is listed in **`RULES.md`**.

* `events.py` — protocol §7 definitions and table 8A as data (30 rows; Childbirth by chart gender,
  multi-cusp rows selectable, 8C cusp override, fully custom events; Longevity Threat is
  `sensitive` and only offered when Settings → Predictions enables it).
* `verdict.py` — exact port of `kp_verdict.py` `weigh` (9.1B) and `dba` (9.4B), returning data and
  the script's own text lines.
* `promise.py` — CSL chain (CSL-as-planet, star lord = primary decider, sub lord = quality),
  Verdict Level Rule 5A, supporting cusps, retrograde / Punarphoo / barren-sign / Badhaka /
  node-agency checks, confidence.
* `timing.py` — every D-B-A (Antara) period in [anchor, anchor + range) with the 9.4B checklist,
  exactly one PRIMARY WINDOW (ranking shown), SECONDARY / PREPARATORY labels, Sookshma refinement,
  nearest qualifying window OUTSIDE REQUESTED RANGE when none qualifies; only for YES or
  CONDITIONAL leaning YES.
* `rp.py` — optional ruling-planet confirmation (§9.7; confirms or cautions, never overrides).
* `reading.py` — `analyze_event(chart, event_id, ...)` (one JSON-serialisable analysis object),
  `general_reading(chart)` (9-cusp sweep) and `render_text(...)` (the protocol's response layout).

```python
from kp import compute_chart
from kp_rules import analyze_event, general_reading, render_text
chart = compute_chart("Ex", "1957-04-09", "08:45", 25.45, 81.8333333, 5.5)
a = analyze_event(chart, "marriage")            # anchor = today, range = 5 years
print(render_text(a))
```

API additions:

| method | path | |
|---|---|---|
| GET | `/api/events` | events grouped by category (sensitive ones only if enabled in settings) |
| POST | `/api/clients/{id}/predict` | `{event_id \| custom:{label,cusp,favorable,unfavorable}, cusp_option?, cusp_override?, gender?, anchor_date?, range_years? (default 5), ruling_planets?:{datetime?,lat?,lon?,tz?,label?}}` → `{analysis, text}` |
| POST | `/api/clients/{id}/reading` | `{anchor_date?}` → `{reading, text}` (general life reading) |

Settings gain `show_sensitive_events` (default `false`). Transit refinement (§9.5), chart rotation,
horary UI and PDF export were added in Phase 5 (below).

## Ask — typed questions through a local language model (Phase 4)

An **Ask** tab in the chart view takes a free-text question ("when will I get married",
"shaadi kab hogi", "will I win the court case and get the loan") and answers it through a model
running in **LM Studio on this computer**. The model has exactly two jobs:

1. **Understand the question** (`kp_llm/interpret.py`): map it to one or more events from the
   `kp_rules` event list (or *general reading*, *follow-up on the analysis on screen*, or
   *unsupported*), copy the time words, restate the question. Output is JSON-schema-constrained
   and validated strictly in code (retry once, then the user picks the topic).
2. **Word the answer** (`kp_llm/compose.py`) from the analysis the rule engine already produced.

It never decides astrology. Verdict, confidence, cusp, houses, planets and dates come from
`kp_rules` and are shown by the app itself — the same verdict box and D-B-A timing table as the
Predictions tab — above the worded answer, with the full rule trail collapsible.

**What it can do:** map English / Hinglish / casual questions to the defined events (closest
defined event, mapping stated), split multi-event questions into independent analyses, resolve
"next 2 years", "in 2027", "by March", "agle saal" **in code** against today's date, answer
"why?" / "what about the timing?" from the analysis on screen, word answers in plain English or
with a Hinglish advice paragraph.

**What it cannot do:** invent an event grouping (lottery, pets, other people's charts → "not a
defined event", with a pointer to Predictions → Custom event), change a verdict, add dates,
planets, houses, yogas, karakas or remedies, or pick a house for a relative (Phase 5: it returns a relation
from a fixed list and code counts the house; relations outside the list are refused). Every answer passes a deterministic **guard**: each date (ISO, "14 March 2027",
"March 2027", "3 Feb", bare years) must be in the analysis; the exact verdict phrase must be present
and no contradicting YES / NO / leaning / conditional wording may appear; planets and houses must
be in the analysis; remedies / yogas / karakas and certainty words ("definitely", "pakka",
"zaroor hoga") are refused. A failing draft is regenerated once with the problems quoted; if it
fails again the rule engine's own template text is shown, marked "AI wording unavailable".
Rejected drafts are kept (collapsed) for audit.

**Privacy:** the base URL must be loopback (`127.0.0.1`, `localhost`, `::1`) — anything else is
refused in Settings and in the client; redirects are not followed and proxy variables are ignored,
so nothing leaves the machine. The client's name, birth data and notes are never sent to the
model (only the question and the de-identified analysis facts). Conversation history is kept in
the page's memory only; no question text is written to disk.

**Without LM Studio** the Ask tab shows "Local AI not running" with a one-line hint and points to
the Predictions tab; the rest of the app is unchanged.

### Setup and model choice
* `start.bat` runs `lms server start --bind 127.0.0.1` if LM Studio is installed (harmless if it is
  already running; silently skipped if LM Studio is absent).
* **Just-in-time loading, no pre-load.** LM Studio lists every downloaded model at
  `/v1/models` and loads one on its first request (measured: ~16 s cold for gpt-oss-20b on the
  RTX 5080 laptop GPU; LM Studio unloads idle JIT models after its TTL, 60 min by default).
  Pre-loading in `start.bat` would block start-up and hold ~12 GB of GPU memory even in sessions
  that never use Ask. Instead, opening the Ask tab sends a 1-token warm-up request, so the model
  is usually loaded by the time the first question is typed (status shows "starting").
* Settings → *Local AI*: on/off, server URL (loopback only), model (suggestions from LM Studio),
  answer language (English, Hinglish advice paragraph, or follow the question).
* **Choosing the model:** Settings → Local AI → Model is a drop-down of every chat model LM Studio has at that
  moment. "(recommended)" marks models tested with this app (`TESTED_MODELS` in `kp_llm/client.py`) or whose name
  states 12B parameters or more. If the saved model is later deleted from LM Studio, the app uses the best one
  still installed (tested → recommended → loaded → largest) and says so in Settings and on the Ask tab.
* **Recommended model: `openai/gpt-oss-20b`** (default). With reasoning effort *low* it routed
  14/14 test questions correctly (English, Hinglish, multi-event, unsupported, third-party,
  follow-ups); interpretation ~2.5–4.5 s, first answer words ~3–6 s after asking, answer
  complete in ~6–12 s. Its reasoning goes to a separate channel (`reasoning`), which the client
  discards. Larger models (Qwen3.8-27B, Qwen3.6-35B-A3B, GLM-4.7-Flash, Gemma-4-26B-A4B, Nemotron)
  can be selected in Settings; any model that supports `response_format: json_schema` works, but
  they were not benchmarked here.

API additions:

| method | path | |
|---|---|---|
| GET | `/api/llm/status` | `{enabled, base_url, model, reachable, models, model_available, model_loaded, state: ready \| idle \| not_running \| model_missing \| disabled, hint}` |
| POST | `/api/llm/warmup` | asks LM Studio to load the model (JIT) |
| POST | `/api/clients/{id}/ask` | `{question, previous?: [topic…], override?: [{topic, cusp_override?, cusp_option?, gender?, anchor_date?, range_years?}], stream?}` → JSON `{status, understood_as, items:[{intent, kind, analysis, text, answer}]}`, or with `stream:true` server-sent events `stage / understood / delta / retry / answer / needs_topic / done`. LM Studio down or switched off → `{status: "unavailable", message}` |

Settings gain `llm_enabled`, `llm_base_url`, `llm_model`, `llm_language` (a PUT that omits them
keeps the stored values).

## Astrologer features (Phase 5)

Every interpretation is logged in `RULES.md` (Phase 5 table: G23, E1–E5, H1–H5, R1–R3, L13, T1–T4, P1–P3).

* **Timing fix** — a D-B-A period is a window only if ≥ 7 days of it lie in the requested range (or the whole
  period is shorter and fully inside); every period shows its in-range part and its full Antara (G23).
* **Nakshatra Gold extras** (`kp/extras.py`, shown in *Charts* and *Panchang & 4-step*): Fortuna (day/night
  formula, with lords and KP house; "Fo" in the Rasi and Bhava charts), Navamsa (D9) chart in North/South style,
  panchang header (weekday, sunrise/sunset, tithi, nakshatra/pada, yoga, karana, sidereal time), SL % and
  "SL in St" in the cusp table, cuspal and planet four-step tables, "Rahu/Ketu Represents" lists, node sign/star
  lords in the Ruling planets tab. Validated against the six reference reports:

  | item | matched | convention |
  |---|---|---|
  | Fortuna sign (Rasi) / house (Bhav Chalit) | 6/6 / 6/6 | day birth Asc + Moon − Sun, night birth Asc + Sun − Moon |
  | Fortuna in Navamsha | 1/6 | Nakshatra Gold always draws Fo in Aries; not reproduced (E2) |
  | Navamsha lagna + 9 planets | 6/6 | sign = floor(lon × 3 / 10) mod 12 |
  | Weekday | 6/6 | civil weekday as printed (app also shows the sunrise-based weekday) |
  | Sunrise / sunset | 12/12 within 22 s (10/12 same minute) | Sun's centre at −0°50′ geometric |
  | Sidereal time | 6/6 | local apparent sidereal time, rounded to the second |
  | Tithi, nakshatra + pada, yoga, karana | 6/6 each | at the birth moment |
  | SL % / SL in St (12 cusps) | 6/6 (± 0.01) / 6/6 | part of the sub traversed; star lord of the sub lord |
  | Cuspal + planet 4-step tables | 4/4 reports with the page | node "owns" = houses of its sign lord (E4) |
  | Rahu/Ketu Represents | 7/8 lists | conj./aspecting planets + sign lord; Saturn's 10th aspect omitted by NG once |
  | RP-moment node sign/star lords | 6/6 | — |
* **Horary (prashna)** — *Horary* tab per client (saved records: number, moment, place, question in
  `clients.sqlite`, deleted with the client) and the standalone **Quick horary** page. Dasha from the Moon at
  judgement; rules: CSL star lord retrograde → no window before its direct station (§9.1A), RP of the judgement
  moment confirm (§9.7), Moon connectivity flag. Predictions and Ask take the horary chart as subject.
* **Chart rotation** — Predictions → *Question is about* (self / relative list / custom house); Ask maps
  "my son's government job" to relation *child* and code turns it into the 5th house as 1st. The Input Lock
  states the rotation; timing uses the native's dasha.
* **Transits** — *Transits* tab / page: positions with sign/star/sub lords and natal house. Inside a PRIMARY
  window the Sun/Moon transit refinement (§9.5) is applied: "Sun transiting Revati (star of Mercury) activates
  house 12 from … to …" (Moon only inside Sun-qualified spans for windows > 60 days).
* **Postdiction** — Predictions → *Postdiction: event happened on*, or ask "I changed my job on 15 June 1990 —
  does my chart show it?": blind analysis, then MATCH / PARTIAL MATCH / MISMATCH from the D-B-A(-S) on that date.
* **PDF report** — chart page → *PDF report*: tick analyses from the session (verdict, chain, timing, worded
  answer, disclaimer) and download. The server renders `report.html` with headless Microsoft Edge
  (`msedge --headless --print-to-pdf`, pointed at 127.0.0.1) — fully offline; header text from Settings → *PDF
  report header*. If Edge cannot be started the printable page opens and the browser's Print dialog is used
  ("Save as PDF"). `KP_EDGE_PATH` overrides the Edge location. (Observed: Edge printing works when the server is
  started normally / by `start.bat`; it failed only inside an IDE preview sandbox, where the fallback is used.)

API additions:

| method | path | |
|---|---|---|
| POST | `/api/horary/chart` | `{number, datetime?, lat?, lon?, tz?, label?, question?}` → chart payload (+ `horary`) |
| POST | `/api/horary/{predict,reading,ask}` | as the client endpoints, with `horary` required |
| GET / POST | `/api/clients/{id}/horary` | saved horary records; `DELETE /api/clients/{id}/horary/{hid}` |
| POST | `/api/transits` | `{datetime?, lat?, lon?, tz?, label?, client_id?}` → nine positions (+ natal house) |
| POST | `/api/clients/{id}/report` | `{style, analyses[], parts, mode: pdf\|print}` → `application/pdf`, or `{status: fallback\|print, url}` |
| GET | `/api/report/jobs/{token}` | report data for `report.html` (in memory, 15 min) |

Request additions: `predict` / `reading` / `ask` accept `horary` and `rotation: {relation \| relation:"custom", house}`;
`predict` accepts `event_date` (postdiction); Ask topics carry `relation`, `event_date`. The chart payload gains
`extras` (fortuna, navamsa, panchang, four_step, node_represents, cusp_sub); `/api/events` lists `relations`.
Settings gain `report_astrologer`, `report_business`, `report_contact`.

## Plain-language answers, print layout, coordinates (Phase 6)

Every interpretation is logged in `RULES.md` (Phase 6: PL1–PL7 with the house glossary, L14–L20, P4–P7, C1–C2).

* **Two paragraphs for every answer** — `kp_rules/plain.py` (deterministic, no LLM) adds `analysis["plain"]`
  (and `reading["plain"]`): the everyday verdict phrase (*Clearly indicated*, *Likely, with some conditions*,
  *Uncertain — evenly balanced*, *Unlikely at present*, *Very unlikely*, *Not indicated*; postdiction *Confirmed /
  Partly confirmed / Not confirmed by the chart*), **Paragraph B "What this means for you"** (no astrology words,
  natural dates such as "between mid-December 2029 and early May 2030") and **Paragraph A "Astrological basis"**
  (cusp, sub lord, star lord, houses with meanings, dasha lords; no rule numbers or scores). The general reading
  gets one sentence per life area. `render_text` adds an "IN PLAIN WORDS" section.
* **Screens** (Predictions, Ask, Horary, general reading): verdict phrase large with the technical label small,
  then B, A and the timing in plain dates; the full working (chain table, arithmetic, checklists, footer) is in a
  collapsed "Technical working (for the astrologer)" disclosure.
* **Local AI** (`kp_llm/compose.py`) writes the same two labelled paragraphs from FACTS built on the plain layer;
  the guard checks dates, the verdict phrase and likelihood phrase families per verdict class, jargon in B,
  rule codes in A and B, planets / houses; one retry, then the plain layer's paragraphs. Hinglish applies to B.
* **Tables** wrap (house chips wrap inside fixed columns); the nine-cusp sweep and the D-B-A table stack into
  labelled rows on screens ≤ 860 px. Checked at 700 / 1000 / 1300 / 1600 px: no table or card wider than its container.
* **Print / PDF**: A4, 10 mm top/bottom and 8 mm side margins, full-width content, two charts per row, running
  header (client, page x of y), rows / charts / verdict blocks never split, table headers repeated. The PDF report
  shows the client-friendly block for each ticked analysis; the technical working only if "Include technical
  working" is ticked. `tests/test_pdf_layout.py` measures real Edge output with pymupdf (skipped without Edge).
* **Coordinates**: decimal or degrees-minutes(-seconds) with N/S, E/W (`app/coords.py`, mirrored in `util.js`);
  D°M′ shown in the chart header and PDF. **My places**: tick "Remember these coordinates for this place" in the
  client form; saved in `clients.sqlite` (`my_places`, created on first use) and returned first by the place search.

API additions: `GET /api/places/mine`, `POST /api/places/mine` `{label, lat, lon, tz}` (lat/lon decimal or D-M-S
text), `DELETE /api/places/mine/{id}`; `/api/places` lists saved places first (`saved: true`); client `lat`/`lon`
accept D-M-S text; `POST /api/clients/{id}/report` takes `parts: {technical}`; Ask answers carry
`paragraphs: {meaning, basis}`.

---

# Calculation engine (Phase 1)

Pure-Python library (`kp/`) that computes a Krishnamurti Paddhati chart: sidereal
planets and Placidus cusps with sign / star / sub / sub-sub / sub-sub-sub lords,
house placement, significators, Rahu/Ketu agency, ruling planets, Vimshottari dasha
and KP horary (1–249). All results are plain JSON-serialisable dicts.

## Run

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m kp.cli --name "Sample" --date 1985-06-15 --time 14:30 --lat 13.0827 --lon 80.2707 --tz Asia/Kolkata
.\.venv\Scripts\python.exe -m kp.cli ... --offset 5.5            # manual UTC offset (overrides --tz; use for LMT/Bombay/Calcutta time)
.\.venv\Scripts\python.exe -m kp.cli ... --ayanamsa kp_old --node true --year-days 365.25 --json
.\.venv\Scripts\python.exe -m kp.cli --date 2026-11-11 --time 10:00 --lat 13.0827 --lon 80.2707 --offset 5.5 --horary 123
.\.venv\Scripts\python.exe -m pytest
```

Without `--tz`/`--offset` the zone is looked up from lat/lon (timezonefinder, offline).
Longitudes are printed DDD:MM:SS **truncated** (not rounded), so a printed value never
crosses into the next sub; the JSON carries full precision.

## Library API

```python
from kp import Settings, compute_chart, ruling_planets, horary_chart, expand_dasha
chart = compute_chart("Name", "1985-06-15", "14:30", 13.0827, 80.2707, "Asia/Kolkata", Settings())
rp    = ruling_planets(aware_datetime, lat, lon)            # or naive datetime + tz_or_offset=5.5
hor   = horary_chart(123, aware_datetime, lat, lon)
kids  = expand_dasha(chart["dasha"]["mahadashas"][0]["antardashas"][2])   # pratyantars, then sookshma, prana
```

## Settings (`kp/settings.py`)

| field | default | meaning |
|---|---|---|
| `ayanamsa` | `kp_new` | `kp_new`, `kp_old` (swe SIDM_KRISHNAMURTI), `kp_vp291` (SIDM_KRISHNAMURTI_VP291), `lahiri`, `custom`. Default is the one line `DEFAULT_AYANAMSA` in settings.py. |
| `custom_value` / `custom_t0_jd` + `custom_ayan_t0` | – | `custom`: a fixed value in degrees, or a value at an epoch (swe SIDM_USER precession). |
| `ayanamsa_nutation` | `True` | Sidereal = true tropical − (mean ayanamsa + nutation in longitude). This is exactly what Swiss Ephemeris `FLG_SIDEREAL` does. `False` subtracts the mean ayanamsa only (some programs do this; ≤ ~17" difference). |
| `node` | `mean` | Mean or true Rahu. Mean is the usual KP convention (KSK-era tables, KP forums); switchable because programs differ. |
| `year_days` | `365.2425` | Dasha year: 365.2425, 365.25 or 360. |
| `ephe_path` | `data/ephe` | If any `*.se1` files are there, Swiss Ephemeris files are used; otherwise built-in Moshier. |
| houses | Placidus | Fixed. Polar latitudes raise `PlacidusError`. |

### KP New ayanamsa
K. Balachandran (KP & Astrology Year Book 2003), as quoted at
<http://tech-hermit.blogspot.com/2011/02/new-kp-ayanamsa-formula.html>:
`NKPA = B + (T·P + T²·A)/3600`, B = 22°22'30" at 15 Apr 1900 05:30 IST, P = 50.2388475"/yr,
A = 0.000111"/yr². The source defines T = Y − 1900 in whole years; this code uses a
continuous T in tropical years from 1900-04-15 00:00 UT. Other write-ups quote
A = 0.00011125 or a base of 22°22'15.7" at 1 Jan 1900 — confidence is moderate; check
against the benchmark program and adjust the constants in `kp/ephemeris.py`.

## Conventions
* House occupancy: a house runs from its cusp (inclusive) to the next cusp (exclusive), computed exactly.
* House owner = sign lord of the cusp's sign; a planet owns every house whose cusp is in its sign. Nodes own nothing.
* Significators: house-wise A (in star of occupants), B (occupants), C (in star of owner), D (owner);
  planet-wise 1 star lord's occupancy, 2 own occupancy, 3 star lord's ownership, 4 own ownership.
* Rahu/Ketu agency (separate, `node_agency`): planets in the same sign, planets aspecting the node's sign
  (Parashari sign aspects: all 7th; Mars 4/8, Jupiter 5/9, Saturn 3/10), sign lord, star lord.
* Ruling planets: the day lord follows the sunrise-to-sunrise weekday (Swiss Ephemeris sunrise, upper limb with refraction).
* Horary: ascendant = exact start of sub N in the 249 table; other cusps are the Placidus cusps for the
  ARMC at which that ascendant rises at the place (KSK's method of using the sidereal time at which the
  horary degree rises); planets are for the moment of judgement.
* Dasha: balance from the Moon's exact position in its nakshatra; child periods tile the parent exactly.
  Horary charts carry the same dasha, computed from the Moon at the moment of judgement (Phase 5).


## Hindi, Kannada and the guided reading (Batch 3b)

- Two settings: `ui_language` (menus, `en`/`hi`/`kn`) and `llm_language` (client answers, `english`/`hinglish`/`hindi`/`kannada`/`auto`). Defaults leave the app in English exactly as before.
- Answer text: `kp_rules/i18n/` (`__init__.py` — dates, names, `localize`; `hi.py`, `kn.py`, `en.py` — tables; `render.py` — the localized "What this means for you"). Engine results carry `i18n.{hi,kn}` beside the English fields; the browser picks with `loc()`.
- Menus: `app/static/js/i18n.js` plus dictionaries `app/static/js/i18n/{en,hi,kn}.js` (English text = key), applied by a MutationObserver; `[data-i18n=answer]` areas follow the answer language.
- Local AI: `kp_llm/compose.py` `guard_local` (script share, verdict family, dates, length, one question, banned words) — used only when `llm_indic_wording` is on; otherwise `template_answer`. `kp_llm/keywords.py` is the keyword fallback for Devanagari / Kannada questions.
- Guided reading: `kp_rules/guided.py` (+ `kp_rules/i18n/guided_*.py`); `analysis.guided = {en, hinglish, hi, kn}`. Endpoints `POST /api/clients/{id}/teasers` (tags for the six related questions) and `GET /api/clients/{id}/explore` ("Your reading so far" and the Ask opener).
- Tests: `tests/test_batch3b.py`, `tests/test_guided.py`. Rules: RULES.md, "Batch 3b".
