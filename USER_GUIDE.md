# KP Astrology — User Guide

Everything runs on this computer. No internet is needed and no client data leaves the PC.

## Starting and stopping

1. Double-click **`start.bat`** in the app folder.
2. A small black window opens and your browser shows the app at `http://127.0.0.1:8765`.
3. To stop the app, close the black window.

The launcher also starts LM Studio's local server for the Ask tab. If LM Studio is missing or fails to start, everything except the Ask tab still works.

## Adding a client

1. **Clients → New client.**
2. Enter name, birth date and birth time (with seconds if known).
3. Type the birth place and pick it from the list. Latitude, longitude and time zone fill in automatically and can be edited.
   - Coordinates can be typed in **degrees and minutes** (for example `13°00' N`, `13 00 N` or `13N00`; `77°35' E`, `77E35`) or as decimals (`12.9719`). The two boxes stay in step. South and West are `S` / `W` (or a minus sign).
   - A cusp's sub-sub lord can change with a difference of **one arc-minute**. When you compare with another KP program, type exactly the coordinates its atlas uses.
   - **My places:** tick *Remember these coordinates for this place* before saving. Next time you type that place, your coordinates appear first in the list, marked **My place**. Saved places are listed (and can be removed) in **Settings → My places**.
   - The chart header and the PDF show the coordinates in degrees and minutes.
4. **Override UTC offset** only when the standard zone is wrong for that birth, for example births in India before about 1955 that used Bombay time (+4:51), Calcutta time (+5:53:20) or war time (+6:30).

## The chart tabs

The tabs are shown in two labelled rows: **Chart** (the chart itself) and **Guidance** (questions, timing and client pages). Above the tabs, the **Today for you** card gives the day in two or three sentences (click its title to fold it away; the app remembers). The buttons at the top of the client page include **Yearly forecast**.

| Tab | What it shows |
|---|---|
| Charts | Rasi, KP Bhava (cusp) and Navamsha charts, North or South Indian style |
| Planets & cusps | Longitudes with sign, star, sub and sub-sub lords, houses |
| Panchang & 4-step | Sunrise, sunset, tithi, yoga, karana, Fortuna, four-step tables, what Rahu/Ketu represent |
| Significators | House-wise (A/B/C/D) and planet-wise significators |
| Dasha | Vimshottari periods; click a period to open the next level, down to prana |
| Timeline *(new)* | The whole life as one coloured ribbon of mahadashas, with "You are here", the bhuktis of a chosen period and the current period in plain words |
| Ruling planets | Ruling planets for this moment at the place set in Settings |
| Birth time *(new)* | Birth-time helper: candidate stretches of time around the recorded birth time, checked against the ruling planets and past events (suggests only; last tab of the Chart row) |
| Today | Which life areas a day brings into focus for this client, the week ahead and the working (Guidance row, first) |
| Predictions | Rule-based verdict and timing for a chosen event |
| Ask | Type a question in English or Hinglish |
| Journal *(new)* | Every question answered for this client, saved, with outcomes you record |
| Family | Relatives linked to this client, with their lagna, Moon star and running dasha |
| Matching *(new)* | Marriage matching of this client with another saved client, by KP rules only |
| Horary | Prashna chart from a number 1–249 |
| Transits | Planet positions for any date against the birth chart |
| Muhurat | Good moments to begin an event (marriage, house-warming, new job, business, vehicle, journey abroad, planned medical procedure) within a range of up to 90 days |
| Discover *(new)* | Thirteen common client questions about astrology and this app, each with a short answer and a fuller page |
| What we offer *(new)* | Illustrated tiles for each service, with what it covers, sample questions and a “Try it now” button |

## Predictions

1. Pick a **category** and an **event**. The definition and "not the event" text show exactly what is being judged.
2. Optional: set the anchor date and range (default: 5 years from today), choose who the question is about (self or a relative), or override the cusp.
3. Press **Analyse**.

The result opens with the **answer for the client**: the verdict in everyday words in large type (for example *Likely, with some conditions*), with the technical label beside it in small type for you (*CONDITIONAL — leaning YES*). Below it:

- **What this means for you** — a warm paragraph of about 120–180 words for the client, with no astrology terms. It gives the answer, then when (in ordinary dates such as "between mid-December 2029 and early May 2030", only when the rules give a time), what to watch out for, what is sensible to do meanwhile, and ends with one question inviting the next step.
- **Astrological basis** — the same answer in KP terms: the cusp, its sub lord, the star lord and the houses they signify, and the dasha periods that carry the timing.
- **Most promising time** in plain dates.

Everything else — the cuspal sub-lord chain, the weighting arithmetic, special checks such as Punarphoo, the timing table with one primary window and the self-check footer — is under **Technical working (for the astrologer)**; click it to open. **General life reading** runs a nine-cusp sweep; it also gives a sentence or two in plain words for each life area. For something not in the list, use a custom event (cusp plus favourable and unfavourable houses). For a past event, use the postdiction option to see MATCH, PARTIAL MATCH or MISMATCH.

The rules come from Master Protocol v4.0. Every place where the protocol had to be interpreted is listed in `RULES.md`.

## Ask (typed questions)

Type a question such as "when will I get married" or "naukri kab change hogi". The app shows how it understood the question; correct it with one click if it is wrong.

Each answer has the same layout as Predictions: the verdict in everyday words, **What this means for you** and **Astrological basis**, then the technical working (collapsed). The verdict and dates come from the rule engine; the local AI only words the two paragraphs, and the app checks that wording (for example, an "unlikely" answer is never allowed to sound hopeful, and the client paragraph may not contain astrology terms). If the wording fails the check, the app's own plain-language paragraphs are shown. With **Hinglish** chosen in Settings, the client paragraph is written in Hinglish. The first question after starting takes about 15 seconds longer while the model loads.

If the status line says the local AI is not running, open LM Studio, start its server (Developer tab), and press **Check again**.

### Ask next

After every answer — in Ask and in Predictions — six suggested questions appear under **Ask next**, chosen for the topic (after a "no", they lead with alternatives that may be more open). Click one and it is answered straight away in the Ask tab, shown as if you had typed it; the rules run it directly, so the local AI does not have to re-read the question. You can also type your own question in the box below them. Questions about a relative stay about that relative where it makes sense. Sensitive topics appear only when switched on in Settings. These suggestions are not printed in the PDF.

## Timeline

The **Timeline** tab draws the client's life from birth to the end of the 120-year dasha cycle as one ribbon: one coloured block per mahadasha (planet, years, ages), age marks every 10 years and a **You are here** marker. Below it, a second ribbon shows the bhuktis of the running mahadasha, with the running bhukti outlined and a thin band for the running antara; click any mahadasha to show its bhuktis instead. The card underneath says in plain words which period is running and until when, with the traditional themes of the two planets. Small flags on the ribbon mark the best windows of questions saved in the Journal (hover, focus or tap a flag to read it). **Show as table** gives the same dates as a table (this table is what prints). On a phone the ribbons scroll sideways inside their own box. All dates are the dasha's own; nothing new is predicted here.

## Journal

Every question answered for a client — in Predictions, Ask, Ask next and the client's Horary section — is saved automatically in that client's **Journal** (in `data\clients.sqlite`). To save only some answers, switch off **Settings → Journal → Save every answered question automatically**; each answer then shows a **Save to journal** button. Quick horary without a client is not saved.

The Journal lists the questions newest first; filter by topic, verdict and outcome, or search. Click an entry to see the answer exactly as it was given (verdict, both paragraphs, timing, disclaimer), the settings it was made with, and:

- **Ask again now** — runs the same question again from today's date and saves it as a new entry.
- **Share card** — see below.
- **Delete** — removes the entry (asks first; it cannot be undone).
- **Did it happen?** — record *Happened* (with the date), *Did not happen* or *Too early to say*, and a note. For *Happened*, the app says whether the date fell inside the predicted primary window, a secondary window, or outside them — a plain date comparison.

At the top, **Track record** counts answers and recorded outcomes for this client. A percentage appears only once at least five outcomes (happened / did not happen) are recorded, and it is only a count of your own records.

Journal entries can be ticked in the **PDF report** panel, alongside this session's analyses (up to 20 in one report).

## Family

In the **Family** tab press **+ Add a relative**, choose the relation (spouse, father, mother, son, daughter, brother, sister, or other with a label) and either a **saved client** or **No chart (name only)**. Choose how they are read from this client's chart: for a son or daughter the order of birth (first child = 5th house, second = 7th, third = 9th); for a brother or sister elder (11th) or younger (3rd). A link shows on both clients' Family tabs, turned round (a son's page shows his father or mother).

Each card shows the relative's lagna, Moon star and running dasha from their own chart.

- **Open chart** opens their chart. **Ask about them** opens their own Ask tab.
- **Check from <client>'s chart too** asks the same question of the relative's own chart and of this client's chart turned to the relative's house, and shows the two answers side by side. They are never merged into one verdict.
- For a relative **without a chart**, **Ask about them** reads them from this client's chart only. A brother or sister needs *elder* or *younger* chosen first (Edit).

## Share card

Under every answer (Predictions, Ask, Journal, Family) **Share card** makes a portrait picture (1080 × 1350, good for WhatsApp) with your header from Settings, the client's first name (untick to hide it), the question, the verdict in large type, the most promising time, the first two or three sentences of "What this means for you", the date and the disclaimer, in the colours of the current theme. **Download image** saves a PNG; **Copy image** puts it on the clipboard to paste into WhatsApp or e-mail (if the browser refuses, download it instead). The picture is made on this computer and nothing is uploaded.

## Discover and What we offer

Two tabs for showing clients what the app can do. **Discover** lists thirteen common questions ("Can it tell me WHEN, not just IF?", "How private is my data?" and so on); click a question to open its short answer (one at a time), then **Know more →** for a fuller page with a small illustration, a **Try it now** button that opens the right tab, and ready-made questions that open the Ask tab with the question filled in. The dasha question shows this client's running periods. **What we offer** shows a tile per service; **Explain more →** opens what it covers, the kinds of questions it answers, how to use it, **Try it now** and sample questions. The texts are in `app\static\js\content\discover.js` and `offer.js` and can be edited in any text editor (keep the quotes and commas).

## Today for you

The card above the tabs and the **Today** tab describe one day for this client. The app takes the Moon's position at that moment (its star lord and sub lord) and the client's running antara and sookshma periods, and looks up which houses each of them signifies **in this birth chart**. Where the Moon's lords and the period lords agree, those areas of life are in focus. The note says, in two or three sentences, where the focus falls, what the day is good for and what to go gently with (expenses and sudden changes are the only "take care" areas), plus three small chips. When the ruling planets of the moment include a lord of the running period, the note says the tendencies are a little more marked. It never predicts events and gives no lucky numbers or colours.

In the tab: **← Previous day / Next day →**, a date and an optional time (empty = now for today, 12:00 for another day; the place is the ruling-planet place in Settings), the **week ahead** (each day's leading area at the same clock time; click a day to open it), three questions that run in the Ask tab like *Ask next*, and **Technical basis (for the astrologer)** with the periods, the Moon, the houses per source, the agreement and the ruling planets. Works without the local AI.

## Muhurat

1. Open the **Muhurat** tab, choose the **event**, the **From / To** dates (at most 90 days) and the **place of the event** (default: the ruling-planet place in Settings).
2. Keep **Daytime only (sunrise to sunset)** ticked or untick it to include the night; untick weekdays that cannot be used.
3. Press **Find windows**. A progress bar shows the scan (a 90-day range takes a few seconds).

The client's **birth chart is checked first** for the event. If it does not promise it (*Not indicated* / *Very unlikely*), the app says so and searches only if you press **Search anyway, with this caution**. A weak promise is shown as a caution above the results.

A muhurat is the moment to **begin**: do the first act (signing, stepping in, starting the engine, the first step of the ceremony) inside the window — what follows may continue after it. Each window reads "**Begin between 10:10 and 10:17**", with the date, a strength label (**Strong / Good / Fair**), a score out of 12, a strength tier (the same tier number means *equally strong*; equal windows are listed by date), a reason in plain words and the technical basis. Consecutive rising subs that each pass are joined into one longer window and checked at every joint; a joined window is as strong as its weakest part. Choose the list: **Best window per day** (default, date order, grouped by strength), **Best first** or **By date**. The main test: at the start, middle and end of the window the sub lord of the rising degree must connect to the event's supporting houses and to none of the opposing ones. The score adds the event's own cusp, the Moon, the client's running dasha period and the ruling planets of the moment (details in `RULES.md`, Batch 2). Windows are often only a few minutes long, because the rising sub changes every few minutes. **Save to journal** keeps a window in the client's Journal (it is not re-run and has no outcome check; it shows as a flag on the Timeline); **Share card** makes a picture of it. A planned medical procedure is judged for recovery — the doctors decide the timing.

## Matching (marriage matching)

1. Open the **Matching** tab of one client. Choose the **partner** — another saved client with their own birth details (a spouse linked in Family is listed first). A relative saved in Family without birth details cannot be matched and is listed as "not offered". A client cannot be matched with themselves.
2. Optionally change **From** (default today) and **Years to check** (default 5), then press **Match the two charts**.

The result opens with a **summary band** — *Well supported by both charts*, *Supported, with conditions*, *Mixed — needs care* or *Not supported by the charts* — chosen by a fixed rule (open **How the band is chosen**), then **What this means for the two of you** (warm, plain words, no astrology terms, ending with one question) and the **Astrological basis**. Below, every part is shown on its own and never merged into a single number:

- **a. Each chart's own promise** — Marriage and Separation or divorce, in everyday words.
- **b. Punarphoo** — repeated postponements before settling, for each chart.
- **c. Links between the two charts** — each person's 7th-cusp sub lord read in the other person's chart, and each person's running dasha and bhukti lords read in the other chart (supports / mixed / leans against / no link).
- **d. Timing in both charts** — a small two-row timeline of each chart's marriage windows and, in green, where they overlap (only for a chart whose own promise allows timing).
- **e. Children** — each chart's own Childbirth answer, when the gender is recorded.

The app does **not** use Ashtakoota (guna milan), Manglik dosha or any other non-KP matching. The result is guidance for you to discuss with the families; it never advises for or against a marriage. **Save to both journals** keeps it in both clients' Journals (marked "Matching"; it has no outcome check and is not counted in the track record). **Share card** makes a picture; the matching can also be ticked in the **PDF report** panel.

## Birth time (birth-time helper)

The **Birth time** tab (last in the Chart row) helps narrow an uncertain birth time. It only suggests — it never changes the saved birth time.

1. Choose how far to look either side of the recorded time (± 2 minutes to ± 2 hours; default ± 15 minutes).
2. Optionally add **two to six past events** with their dates (marriage, first child, job change, property, travel abroad …; a parent's passing only when Settings → Sensitive events is on).
3. Press **Find candidate times**. A progress bar runs (± 2 hours takes a few seconds).

The app cuts the span into short **stretches** in which the rising degree keeps the same sign, star, sub and sub-sub lords (and, with events, the same sub lord on each event's cusp). For each stretch it shows how many of the lagna's sign, star and sub lords are **ruling planets** of this moment (taken now at the place in Settings), the **postdiction** result of each event (MATCH / PARTIAL MATCH / MISMATCH, as in Predictions), and whether the lagna sub lord is the Moon's sign or star lord (information only). **Best candidates** lists the top fifteen and the stretch with the recorded time (highlighted); **All stretches in the span** lists every one. Ranking: events first, then ruling-planet agreement, then nearness to the recorded time (details in `RULES.md`, Batch 3).

- **View chart at this time** shows the 12 cusps at that time beside the recorded ones (changed sub lords highlighted), planets that change house, the Moon and the dasha balance, and the charts — nothing is saved.
- **Use this time** opens the client's **Edit** form with the time filled in and a note. Nothing changes until you press **Save changes**. Journal entries keep the birth time they were made with ("birth time used").

You decide: the helper narrows the time; it does not prove it.

## Yearly forecast

Press **Yearly forecast** at the top of the client page, choose the **first month** (next month by default) and the **topics** (change of job, promotion, buying property, wealth, health caution and travel abroad are ticked; tick marriage or studies when they apply). Optionally tick **Polish the monthly paragraphs with the local AI** (only when LM Studio is running; every polished paragraph is checked and the app's own text is kept if it fails). Press **Make the PDF booklet**: a progress bar runs and the PDF downloads (made by Edge on this computer, like the PDF report; if Edge cannot print, the printable page opens for **Save as PDF**). **Open printable page** opens the booklet in the browser.

The booklet: a cover with your header from Settings, **The year at a glance** (the dasha periods crossing the year as coloured bands, each period with the life areas it brings into focus, and each topic's answer for the year), **Month by month** (periods running, areas in focus, the timing windows of the chosen topics that touch the month, and a short paragraph), **Questions worth asking this year** and the disclaimer. Everything comes from the same rules as Predictions.

## Horary

Enter the number given by the querent (1–249), the moment of judgement (default: now), the place and the question. Horary records are saved under the client. **Quick horary** in the top menu does the same without a client.

## PDF report

Open a client and press **PDF report**, tick the analyses from this session or saved Journal entries you want, and download. Each analysis prints the client-friendly answer (verdict in everyday words, both paragraphs, timing in plain dates, disclaimer). Tick **Include technical working** only if you want the verdict box, CSL chain and D-B-A timing table as well. Set your name or business header once in **Settings**. If the PDF cannot be created, the app opens a printable page instead; use the browser's Print → Save as PDF.

### Printing

The PDF and the **Print** button both use A4 with small margins (about 10 mm top and bottom, 8 mm at the sides), so the content uses the whole page: two charts side by side, full-width tables, a small header with the client's name and "Page x of y". Tables are never cut off and table headings repeat on each page. In the browser's Print dialog keep *Margins: Default* and *Scale: 100* (do not choose "Fit to page"), and you can switch off *Headers and footers*.

## Settings

- **Calculation:** ayanamsa (default KP New, as in Nakshatra Gold), node type, dasha year length. Leave these alone unless you mean to depart from Nakshatra Gold.
- **Display:** North or South Indian chart style, light or dark theme.
- **Ruling planets place:** your consulting location.
- **Languages:** menus language and client answers language (see *Languages* below).
- **Local AI:** on/off, model.
- **Sensitive events:** off by default; turning it on offers Longevity Threat in Predictions.
- **Journal:** save every answered question automatically (on by default).
- **My places:** places whose coordinates you saved from the client form; remove any you no longer want.

## Backup

All client and horary records, the question journal and family links are in one file: `data\clients.sqlite`. Copy that file to back up; copy it back to restore. `data\settings.json` holds your settings.

## Accuracy and limits

- Calculations were checked against six Nakshatra Gold reports: all planet and cusp lords and houses are identical, and longitudes agree within about one arc-second. Sunrise and sunset can differ from Nakshatra Gold by up to about 20 seconds.
- Placidus houses cannot be computed for places near the poles; the app says so.
- Predictions are rule-based interpretive guidance, not certainties, and not a substitute for professional advice on health, legal or financial matters.

## Themes

Pick a look from the **Theme** menu in the top bar, or from the picture cards in **Settings → Display**. The change applies at once and is remembered (saved in `data\settings.json`).

- **Classic Slate** (default, with the Dark mode button) · **Navagraha Temple** (traditional families) · **Cosmic Night** (young adults, dark) · **Royal Heritage** (mature, traditional clients) · **Rose Dawn** (women clients) · **Little Stars** (children and parents) · **Sandal & Jade** (wellness-minded clients).
- The Dark mode button is only shown with Classic Slate; every other theme has its own fixed colours.
- A client's page opens with a themed banner (name, birth details, lagna, Moon's star, running dasha) and **The nine planets** strip: each planet's sign, KP house and star lord for that client, with **R** when retrograde. Click the strip's title to fold it away; the app remembers this.
- Themes are for the screen only: **Print** and the **PDF report** always come out plain black on white, whatever theme is chosen.


## Languages (Hindi and Kannada) — switched off

**The app is English-only.** The Hindi and Kannada switches are hidden in the top bar and in Settings. The
translation files are still on disk but unused. To bring the switches back, remove `hidden style="display:none"`
from the two `lang-pick` labels in `app/static/index.html` and from the Languages fieldset in
`app/static/js/views/settings.js`. The rest of this section describes how they worked.

Two menus in the top bar, also in **Settings → Languages**:

- **Menus** — the language of buttons, tabs, headings and help text: English, हिन्दी or ಕನ್ನಡ.
- **Answers** — the language the client reads: English, Hinglish, हिन्दी, ಕನ್ನಡ, or *Follow the question's language* (a question typed in Hindi or Kannada script is answered in that language).

The technical working, the data tables and the charts always stay in English. Hindi and Kannada answers use the app's own checked sentences. The local AI writes them only if you tick **Let the local AI word Hindi/Kannada answers** (off by default); every draft is then checked and the app's own sentences are used whenever a draft fails.

The PDF report, the yearly booklet and the share card are made in the answer language chosen when you make them.

### Correcting the Hindi or Kannada wording

All wording lives in plain text files that you can edit in Notepad (save as UTF-8):

| What | File |
|---|---|
| Menus, buttons, help text | `app\static\js\i18n\hi.js`, `app\static\js\i18n\kn.js` |
| Answers ("What this means for you", dates, Today, Muhurat, booklet, matching) | `kp_rules\i18n\hi.py`, `kp_rules\i18n\kn.py` |
| The guided reading (the five parts, teaser tags, "Your reading so far") | `kp_rules\i18n\guided_hi.py`, `guided_kn.py` (and `guided_en.py`, `guided_hinglish.py`) |
| Words that map a typed Hindi / Kannada question to a topic | `kp_llm\keywords.py` |

Rules for editing:

1. Change only the text inside the quotes on the right-hand side. Keep the quotes, commas and brackets.
2. Keep every `{placeholder}` exactly as it is (`{name}`, `{when}`, `{1}` …): the app puts names, dates and numbers there.
3. In the `.js` menu files the left-hand side is the English text the app shows — do not change it. Deleting a line simply shows English again.
4. Restart the app (close the window and start it again) after editing a `.py` file; refresh the browser page after editing a `.js` file.
5. Run `.venv\Scripts\python -m pytest` in the app folder afterwards: the tests check that every language still has the same entries and placeholders.

## The guided reading

Every answer now reads in five short titled parts: **The short answer** (with the client's first name and one line to remember), **When**, **What your chart is really saying**, **What you can do** and **There is more here** — six related questions, each with an honest tag ("This one comes with dates", "Finely balanced — see why" …) found by running the engine on it first. The wording varies between clients but stays the same each time for the same client and question.

On the **Ask** tab, the client first sees "What is on your mind today?" with eight topic tiles (each opens six ready questions) and **Your reading so far**, which shows which of ten life areas have been explored (from the Journal) and suggests the next one. The Today card shows the same tracker in one line.
