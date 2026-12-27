// Predictions tab: deterministic KP event analysis (kp_rules, Master Protocol v4.0) and the
// compressed 9-cusp general reading. Everything shown comes from the API; nothing is decided here.
import { api } from "../api.js";
import { clear, fmtIso, h, notice, spinner, storageGet, storageSet } from "../util.js";
import { recordAnalysis } from "../session.js";
import { askNextBlock } from "./asknext.js";
import { answerTools } from "./journal.js";
import { answerArea, answerLang, answerSettingValue, loc } from "../i18n.js";

/** The guided reading of an analysis in the language shown ('en' | 'hinglish' | 'hi' | 'kn'), or null. */
export function guidedOf(a, L = answerLang()) {
  const g = a && a.guided;
  if (!g || g.error || a.postdiction) return null;
  const key = L === "en" ? (answerSettingValue() === "hinglish" ? "hinglish" : "en") : L;
  return g[key] || g.en || null;
}

/** Parts 1-4 of the guided reading (part 5 is the "Ask next" card). `upTo` = 2 for the PDF / share card. */
export function guidedParts(g, upTo = 4) {
  const out = [];
  for (const p of g.parts.slice(0, upTo)) {
    if (p.key === "more") continue;
    const kids = [h("h4", { class: "fr-label gr-title" }, p.title)];
    for (const s of p.sentences || []) kids.push(h("p", { class: "gr-p" }, s));
    if (p.line) kids.push(h("blockquote", { class: "gr-line" }, p.line));
    if (p.steps) kids.push(h("ul", { class: "gr-steps" }, p.steps.map((s) => h("li", null, s))));
    out.push(h("section", { class: `gr-part gr-${p.key}` }, kids));
  }
  return h("div", { class: "guided" }, out);
}

const VERDICT_CLASS = {
  YES: "v-yes", NO: "v-no", CONDITIONAL_LEAN_YES: "v-cond-yes", CONDITIONAL_BALANCED: "v-cond",
  CONDITIONAL_LEAN_NO: "v-cond-no", CONDITIONAL_NEGATIVE: "v-cond-no",
};
const DBA_CLASS = { STRONG: "dba-strong", MODERATE: "dba-moderate", WEAK: "dba-weak", BLOCKED: "dba-blocked" };
const th = (...xs) => h("tr", null, xs.map((x) => h("th", { scope: "col" }, x)));
const d10 = (iso) => fmtIso(iso).replace(/ /g, "\u00a0");          // a date never breaks inside itself
const ord = (n) => `${n}${n % 100 >= 11 && n % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th")}`;

/** House chips marked Team A / Team B / neutral for the event's grouping. */
function chips(houses, fav, unfav) {
  const F = new Set(fav || []), U = new Set(unfav || []);
  if (!houses || !houses.length) return h("span", { class: "muted" }, "none");
  return h("span", { class: "chips" }, houses.map((x) => {
    const t = F.has(x) ? "a" : U.has(x) ? "b" : "n";
    const title = t === "a" ? "Team A (favorable)" : t === "b" ? "Team B (unfavorable)" : "neutral";
    return h("span", { class: `hc hc-${t}`, title }, String(x),
      t !== "n" ? h("span", { class: "hc-tag", "aria-label": title }, t.toUpperCase()) : null);
  }));
}

function legend() {
  return h("p", { class: "legend small muted" }, "Houses: ",
    h("span", { class: "hc hc-a" }, "n", h("span", { class: "hc-tag" }, "A")), " Team A (favorable) ",
    h("span", { class: "hc hc-b" }, "n", h("span", { class: "hc-tag" }, "B")), " Team B (unfavorable) ",
    h("span", { class: "hc hc-n" }, "n"), " neutral (scores 0)");
}

function section(title, ...kids) {
  return h("section", { class: "pr-section" }, h("h3", { class: "pr-title" }, title), ...kids);
}

function plainText(text) {
  return h("details", { class: "pr-plain no-print" }, h("summary", null, "Plain-text report"),
    h("div", { class: "actions" }, h("button", { type: "button", class: "btn btn-small",
      onClick: async (ev) => {
        try { await navigator.clipboard.writeText(text); ev.target.textContent = "Copied"; }
        catch { ev.target.textContent = "Copy failed"; }
      } }, "Copy")),
    h("pre", { class: "pr-pre" }, text));
}

// ------------------------------------------------------------------ client-friendly block
const PD_FR = { MATCH: "v-yes", "PARTIAL MATCH": "v-cond", MISMATCH: "v-no" };

/** The client-facing answer: everyday verdict phrase (large) with the technical label (small), then
 *  "What this means for you" (paragraph B), "Astrological basis" (paragraph A) and the timing in plain
 *  dates. Paragraphs come from the rule engine's plain-language layer (a.plain) unless `paragraphs`
 *  ({meaning, basis}, e.g. checked local-AI wording) is given. el.setParagraphs(p) / el.setProvisional(t)
 *  let the Ask panel fill it while the model writes. */
export function friendlyBlock(a, paragraphs = null, lang = null, { upTo = 4 } = {}) {
  const L = lang || answerLang();
  const pl = loc(a.plain || {}, L);
  const pd = a.postdiction;
  const reading = a.kind === "general_reading";
  const cls = reading ? "v-cond" : pd ? PD_FR[pd.result] : VERDICT_CLASS[a.verdict.code];
  const phrase = pd && pl.postdiction ? pl.postdiction.phrase : (pl.phrase || (reading ? "General life reading" : a.verdict.label));
  const tech = reading ? "nine-cusp sweep"
    : pd ? `Postdiction: ${pd.result} · promise ${pl.technical || a.verdict.label}`
    : `${pl.technical || a.verdict.label} · confidence ${a.confidence.level}`;
  const meaning = h("p", { class: "fr-meaning" });
  const basis = h("p", { class: "fr-basis" });
  const put = (p) => { meaning.textContent = p.meaning || ""; basis.textContent = p.basis || ""; };
  put(paragraphs || { meaning: pl.paragraph_b, basis: pl.paragraph_a });
  let timing = null;
  if (!reading) {
    if (pd && pl.postdiction) timing = h("p", { class: "fr-timing" }, h("strong", null, "Date checked: "), pl.postdiction.date_words);
    else if (pl.primary) timing = h("p", { class: "fr-timing" }, h("strong", null, "Most promising time: "),
      `${pl.primary.in_words} — ${pl.primary.strength}`);
    else if (pl.timing_sentences && pl.timing_sentences.length) timing = h("p", { class: "fr-timing" }, h("strong", null, "Timing: "), pl.timing_sentences[0]);
  }
  const topic = reading ? null : h("span", { class: "fr-topic" }, (a.event && a.event.label) || "");
  const g = guidedOf(a, L);
  const el = h("div", { class: `friendly ${cls || ""}${g ? " with-guided" : ""}`, role: "status" },
    h("div", { class: "fr-head" },
      h("span", { class: "fr-phrase" }, phrase),
      pl.blocked ? h("span", { class: "fr-hold" }, pl.blocked.phrase) : null,
      h("span", { class: "fr-tech", "data-i18n": "off", lang: "en" }, tech), topic),
    g ? guidedParts(g, upTo) : null,
    g ? null : h("h4", { class: "fr-label" }, "What this means for you"), g ? null : meaning,
    // with the guided reading the basis folds away, so the "There is more here" questions stay close to the answer
    g ? h("details", { class: "gr-basis" }, h("summary", null, h("span", { class: "fr-label" }, "Astrological basis")), basis)
      : h("h4", { class: "fr-label" }, "Astrological basis"), g ? null : basis,
    g ? null : timing);
  const fold = el.querySelector("details.gr-basis");
  if (fold && /report|yearly/.test(location.pathname)) fold.open = true;   // the PDF always prints the basis
  answerArea(el, L);
  el.setParagraphs = (p) => { meaning.classList.remove("provisional"); put(p); };
  el.setProvisional = (t) => { meaning.classList.add("provisional"); meaning.textContent = t; basis.textContent = ""; };
  return el;
}

/** Collapsed "Technical working (for the astrologer)" disclosure. */
export function technical(...kids) {
  return h("details", { class: "tech-work" }, h("summary", null, "Technical working (for the astrologer)"),
    h("div", { class: "tech-body" }, ...kids));
}

// ------------------------------------------------------------------ event analysis
/** The deterministic verdict box (also used by the Ask panel). */
export function verdictBox(a) {
  const e = a.event, v = a.verdict, tm = a.timing;
  return h("div", { class: `verdict-box ${VERDICT_CLASS[v.code] || ""}`, role: "status" },
    h("div", { class: "verdict-head" },
      h("span", { class: "verdict-event" }, `${e.label} · ${ord(e.cusp)} cusp`),
      h("span", { class: `conf conf-${a.confidence.level.toLowerCase()}` }, `Confidence: ${a.confidence.level}`)),
    h("div", { class: "verdict-word" }, v.label),
    h("p", { class: "verdict-why" }, v.driver),
    h("p", { class: "small" }, h("strong", null, "Quality (sub-lord): "), v.quality),
    h("p", { class: "small muted" }, a.confidence.reasons.join(" · ")),
    e.adverse ? h("p", { class: "small" }, h("strong", null, "Note: "),
      `for this event Team A are the houses that CAUSE it (${e.favorable_note || "adverse outcome"}); YES means the adverse outcome is indicated.`) : null,
    tm.status === "computed" && tm.primary
      ? h("p", { class: "verdict-window" }, h("strong", null, "Primary window: "),
          `${d10(tm.primary.window_start)} → ${d10(tm.primary.window_end)} · ${tm.primary.lords.join(" – ")} (${tm.primary.dba.code})`,
          tm.primary.clipped ? h("span", { class: "small muted" }, ` · full Antara ${d10(tm.primary.start)} → ${d10(tm.primary.end)}`) : null)
      : h("p", { class: "verdict-window" }, tm.message));
}

const PD_CLASS = { MATCH: "v-yes", "PARTIAL MATCH": "v-cond", MISMATCH: "v-no" };

/** Postdiction (verification) result box. */
export function postdictionBox(pd) {
  if (!pd) return null;
  return h("div", { class: `verdict-box ${PD_CLASS[pd.result] || ""}`, role: "status" },
    h("div", { class: "verdict-head" }, h("span", { class: "verdict-event" }, `Postdiction · ${pd.event} on ${pd.event_date}`
      + (pd.precision !== "day" ? ` (${pd.precision} precision)` : ""))),
    h("div", { class: "verdict-word" }, pd.result),
    h("ul", { class: "small" }, pd.reasons.map((r) => h("li", null, r))),
    pd.nearest ? h("p", { class: "small muted" }, `Nearest qualifying D-B-A (information only): ${pd.nearest.lords.join(" – ")} ${pd.nearest.start} → ${pd.nearest.end} (${pd.nearest.dba}, ${pd.nearest.days_away} days from the event date).`) : null,
    pd.causes.length ? h("div", { class: "small" }, h("strong", null, "Possible causes (no rule is changed to force a match):"),
      h("ul", null, pd.causes.map((c) => h("li", null, c)))) : null,
    h("p", { class: "small muted" }, pd.note));
}

export function renderAnalysis(a, text, { withVerdict = true } = {}) {
  const e = a.event, lock = a.input_lock, v = a.verdict;
  const fav = e.favorable, unfav = e.unfavorable;

  const kv = (k, val) => [h("dt", null, k), h("dd", null, val)];
  const lockCard = h("div", { class: "card" }, h("dl", { class: "kv" },
    kv("Event", `${lock.event} (8A row: ${lock.row})`),
    e.definition ? kv("Definition", `${e.definition} — not the event: ${e.not_event}`) : null,
    kv("Primary cusp", `${ord(lock.primary_cusp)} — ${lock.cusp_source}`),
    kv("Supporting cusps", lock.supporting_cusps.join(", ") || "none"),
    kv("Grouping", h("span", null, "Team A ", chips(fav, fav, unfav),
      e.favorable_note ? ` (${e.favorable_note})` : "", " · Team B ", chips(unfav, fav, unfav),
      e.unfavorable_note ? ` (${e.unfavorable_note})` : "")),
    kv("Chart rotation", lock.rotation),
    lock.mode ? kv("Mode", lock.mode) : null,
    kv("Anchor / range", `${lock.anchor}; ${lock.range}`),
    kv("Dasha coverage", lock.coverage),
    kv("Date format", lock.date_format),
    kv("Chart type", `${lock.chart_type} · ${lock.settings.ayanamsa}, ${lock.settings.node} node, ${lock.settings.year_days}-day year`),
    lock.notes.length ? kv("Notes", lock.notes.join(" · ")) : null));

  const chainTable = h("div", { class: "table-wrap" }, h("table", { class: "table data pr-table" },
    h("caption", null, `${ord(a.chain.cusp)} cusp (${a.chain.cusp_sign}) — CSL ${a.chain.csl}`),
    h("thead", null, th("Level", "Role", "Planet", "Houses", "Team A", "Team B", "Reading")),
    h("tbody", null, a.chain.levels.map((x) => h("tr", { class: x.level === "STAR-LORD" ? "decider" : null },
      h("th", { scope: "row" }, x.level),
      h("td", { class: "wrap small" }, x.role),
      h("td", null, x.planet, x.retrograde && x.planet !== "Rahu" && x.planet !== "Ketu" ? h("span", { class: "retro" }, " R") : null),
      h("td", null, chips(x.houses, fav, unfav)),
      h("td", { class: "num" }, String(x.favorable.length)),
      h("td", { class: "num" }, String(x.unfavorable.length)),
      h("td", null, x.state))))));

  const nodeBlocks = a.chain.nodes.map((n) => nodeCard(n));

  const w = v.weighting;
  const weighTable = h("div", { class: "table-wrap" }, h("table", { class: "table data pr-table" },
    h("caption", null, "Mixed-signification weighting (9.1B) — always shown"),
    h("thead", null, th("Level", "Weight", "Team A", "Team B", "Neutral", "Score")),
    h("tbody", null, w.levels.map((l) => h("tr", null,
      h("th", { scope: "row" }, l.level), h("td", { class: "num" }, `±${l.weight}`),
      h("td", null, `${JSON.stringify(l.favorable)} → +${l.weight}×${l.favorable.length}`),
      h("td", null, `${JSON.stringify(l.unfavorable)} → −${l.weight}×${l.unfavorable.length}`),
      h("td", null, JSON.stringify(l.neutral)),
      h("td", { class: "num strong" }, (l.score >= 0 ? "+" : "") + l.score))),
      h("tr", { class: "total" }, h("th", { scope: "row", colspan: "5" }, "NET SCORE"),
        h("td", { class: "num strong" }, (w.net >= 0 ? "+" : "") + w.net)))));
  const steps = h("ol", { class: "steps small" }, v.steps.map((s) => h("li", null, s)),
    h("li", null, h("strong", null, "Script verdict (9.1B alone): "), v.script_verdict));

  const supTable = a.supporting.length ? h("div", { class: "table-wrap" }, h("table", { class: "table data pr-table" },
    h("caption", null, "Supporting cusps (corroboration only — cannot override)"),
    h("thead", null, th("Cusp", "Note", "CSL", "Star lord houses", "Sub lord houses", "Reading", "Corroboration")),
    h("tbody", null, a.supporting.map((s) => {
      const lv = Object.fromEntries(s.chain.levels.map((x) => [x.level, x]));
      return h("tr", null, h("th", { scope: "row" }, ord(s.cusp)), h("td", null, s.note || "–"),
        h("td", null, s.chain.csl),
        h("td", null, `${lv["STAR-LORD"].planet} `, chips(lv["STAR-LORD"].houses, fav, unfav)),
        h("td", null, `${lv["SUB-LORD"].planet} `, chips(lv["SUB-LORD"].houses, fav, unfav)),
        h("td", null, `${s.verdict} (net ${s.net >= 0 ? "+" : ""}${s.net})`), h("td", null, s.corroboration));
    })))) : h("p", { class: "muted" }, "No supporting cusps listed for this 8A row.");

  const checks = h("div", { class: "table-wrap" }, h("table", { class: "table data pr-table" },
    h("caption", null, "Special checks"),
    h("thead", null, th("Check", "Status", "Result")),
    h("tbody", null, a.checks.map((c) => h("tr", { class: c.flag ? "flagged" : null },
      h("th", { scope: "row" }, c.name),
      h("td", null, c.status === "applied" ? (c.flag ? "applied — FLAG" : "applied") : "not applicable"),
      h("td", { class: "wrap" }, c.result))))));

  const work = [
    withVerdict ? postdictionBox(a.postdiction) : null,
    withVerdict ? verdictBox(a) : null,
    section("Input lock", lockCard),
    section("Step 1 — Event promise test (CSL chain, Verdict Level Rule 5A)", legend(), chainTable, ...nodeBlocks,
      weighTable, steps),
    section("Step 2 — Supporting cusp check", supTable),
    section("Special checks", checks),
    section("Step 3 — D-B-A timing", timingBlock(a, fav, unfav)),
    section("Step 4 — Transit (§9.5)", transitBlock(a)),
    a.ruling_planets ? section("Ruling planets confirmation (confirms, never overrides)", rpBlock(a.ruling_planets)) : null,
    section("Final advice", h("ul", { class: "advice" }, a.final_advice.map((x) => h("li", null, x)))),
    section("KP check footer (self-verification)", h("ul", { class: "footer-checks" }, a.footer.map((f) =>
      h("li", { class: `fc fc-${f.status === "checked" ? "ok" : f.status === "n/a" ? "na" : "bad"}` },
        h("span", { class: "fc-box", "aria-hidden": "true" }, f.status === "checked" ? "✓" : f.status === "n/a" ? "–" : "!"),
        h("span", null, h("strong", null, f.item), h("span", { class: "sr-only" }, ` (${f.status})`), ": ", f.evidence))))),
    plainText(text)];
  return h("div", { class: "pr-result" },
    withVerdict ? friendlyBlock(a) : null,
    withVerdict ? h("p", { class: "disclaimer" }, a.disclaimer) : null,
    withVerdict ? technical(...work) : h("div", null, ...work));
}

function nodeCard(n) {
  return h("div", { class: "card node-res small" },
    h("strong", null, `${n.node} agency (9.3/9.3A): `), n.text, h("br"), h("span", { class: "muted" }, n.basis),
    h("table", { class: "table compact" }, h("thead", null, th("Agent", "Via", "Houses", "Role")),
      h("tbody", null, n.agents.map((x) => h("tr", null, h("th", { scope: "row" }, x.planet),
        h("td", null, x.via + (x.separation_deg != null ? ` (${x.separation_deg.toFixed(1)}°)` : "")),
        h("td", null, x.houses.join(", ")), h("td", { class: "wrap" }, x.role))))),
    n.flags.length ? h("ul", null, n.flags.map((f) => h("li", null, f))) : null);
}

function checklist(p, fav, unfav) {
  const yn = (s) => (s === "FAVORABLE" ? "Y" : s === "PARTIAL" ? "Partial" : "N");
  return h("div", { class: "card checklist" },
    h("p", null, h("strong", null, `${p.label} — 9.4B checklist`), ` · ${d10(p.start)} → ${d10(p.end)}`),
    h("table", { class: "table compact" }, h("thead", null, th("Level", "Planet", "Houses", "Favorable?", "Status")),
      h("tbody", null, p.dba.rows.map((r) => h("tr", null, h("th", { scope: "row" }, r.level),
        h("td", null, r.planet), h("td", null, chips(r.houses, fav, unfav)), h("td", null, yn(r.status)),
        h("td", null, r.status))))),
    h("dl", { class: "kv small" },
      h("dt", null, "Combined favorable coverage"), h("dd", null, p.dba.coverage.join(", ") || "none"),
      h("dt", null, "Missing favorable houses"), h("dd", null, p.dba.missing.join(", ") || "none"),
      h("dt", null, "Unfavorable houses activated"), h("dd", null, p.dba.unfavorable_activated.join(", ") || "none"),
      h("dt", null, "DBA alignment verdict"), h("dd", null, h("strong", null, p.dba.verdict))),
    p.nodes.map((n) => nodeCard(n)));
}

let timingSeq = 0;

/** Timing table + ranking + checklist (also used by the Ask panel). */
export function timingBlock(a, fav = a.event.favorable, unfav = a.event.unfavorable) {
  const tm = a.timing;
  const head = h("p", { class: "small muted" }, `${tm.anchor_line} · range ${tm.range_start} → ${tm.range_end} · ${tm.levels}`);
  if (tm.status !== "computed") return h("div", null, head, notice("info", tm.message));
  const hbId = `pr-hide-blocked-${++timingSeq}`;
  const hideBlocked = h("input", { type: "checkbox", id: hbId, checked: storageGet("kp.hideBlocked") === "1" });
  const rows = tm.periods.map((p) => h("tr", {
    class: [p.label === "PRIMARY WINDOW" ? "primary" : "", DBA_CLASS[p.dba.code]].join(" ").trim() },
    h("td", { class: "dates", "data-label": "In range" }, `${d10(p.window_start)} → ${d10(p.window_end)}`, p.clipped ? h("span", { class: "muted" }, " *") : null),
    h("td", { class: "dates small", "data-label": "Full Antara" }, `${d10(p.start)} → ${d10(p.end)}`),
    h("td", { "data-label": "D" }, p.d), h("td", { "data-label": "B" }, p.b), h("td", { "data-label": "A" }, p.a),
    h("td", { "data-label": "A houses" }, chips(p.dba.rows[2].houses, fav, unfav)),
    h("td", { "data-label": "9.4B" }, h("span", { class: `dba-tag ${DBA_CLASS[p.dba.code]}` }, p.dba.code)),
    h("td", { "data-label": "Label" }, p.label ? h("strong", null, p.label)
      : (p.eligible === false ? h("span", { class: "muted small", title: p.ineligible_reason || "" }, "< 7 days in range") : ""))));
  const tbody = h("tbody", null, rows);
  const sync = () => {
    storageSet("kp.hideBlocked", hideBlocked.checked ? "1" : "0");
    tm.periods.forEach((p, i) => { rows[i].hidden = hideBlocked.checked && p.dba.code === "BLOCKED"; });
  };
  hideBlocked.addEventListener("change", sync);
  sync();
  const table = h("div", { class: "table-wrap" }, h("table", { class: "table data pr-table timing stack-sm" },
    h("caption", null, `Every D-B-A (Antara) period in the range — ${tm.periods.length} periods`),
    h("thead", null, th("In range", "Full Antara", "D", "B", "A", "A houses", "9.4B", "Label")), tbody));
  const ranking = tm.ranking.length ? h("div", { class: "table-wrap" }, h("table", { class: "table data pr-table compact" },
    h("caption", null, "Primary-window ranking"),
    h("thead", null, th("#", "D-B-A", "Window", "9.4B", "A fav", "B fav", "D fav", "Unfav. activated")),
    h("tbody", null, tm.ranking.map((r) => h("tr", { class: r.rank === 1 ? "primary" : null },
      h("td", { class: "num" }, String(r.rank)), h("td", null, r.dba), h("td", { class: "dates" }, `${d10(r.start)} → ${d10(r.end)}`),
      h("td", null, r.verdict), h("td", { class: "num" }, String(r.a_fav)), h("td", { class: "num" }, String(r.b_fav)),
      h("td", { class: "num" }, String(r.d_fav)), h("td", { class: "num" }, String(r.unfav_activated))))))) : null;
  const s = tm.sookshma;
  const sook = s ? h("div", { class: "table-wrap" }, h("table", { class: "table data pr-table compact" },
    h("caption", null, "Sookshma refinement inside the primary window (9.4C)"),
    h("thead", null, th("Sookshma", "Within window", "Houses", "Team A", "Kept")),
    h("tbody", null, s.rows.filter((r) => r.in_window).map((r) => h("tr", { class: r.kept ? "kept" : "muted" },
      h("th", { scope: "row" }, r.lord), h("td", { class: "mono" }, `${fmtIso(r.window_start, { time: true })} → ${fmtIso(r.window_end, { time: true })}`),
      h("td", null, chips(r.houses, fav, unfav)), h("td", null, r.favorable.join(", ") || "–"),
      h("td", null, r.kept ? "kept" : "dropped")))))) : null;
  return h("div", null, head,
    tm.primary ? null : notice("info", tm.message),
    h("div", { class: "field check no-print" }, hideBlocked, h("label", { for: hbId }, "Hide BLOCKED periods")),
    table,
    h("p", { class: "small muted" }, "* window clipped to the requested range (the full Antara is shown next to it). Labels: exactly one PRIMARY WINDOW; other STRONG/MODERATE periods are SECONDARY; WEAK periods before the primary are PREPARATORY. ", tm.min_window_rule || ""),
    ranking, tm.ranking.length ? h("p", { class: "small muted" }, tm.ranking_rule) : null,
    tm.primary ? checklist(tm.primary, fav, unfav) : null,
    tm.outside_range ? checklist(tm.outside_range, fav, unfav) : null,
    sook, s ? h("p", { class: "small" }, s.statement) : null,
    h("p", { class: "small muted" }, tm.pratyantar));
}

export function transitBlock(a) {
  const t = a.transit_detail;
  if (!t || !t.applied) return h("p", null, a.transit);
  return h("div", null,
    h("p", null, t.summary),
    t.common && t.common.length ? h("p", { class: "small muted" }, `Primary window ${t.window.from} → ${t.window.to} (${t.window.days} days). ${t.rule} Moon searched ${t.moon_scope || ""}.`) : null,
    t.lines && t.lines.length ? h("ul", { class: "transit-lines small" }, t.lines.map((x) => h("li", { class: "mono-ish" }, x))) : null,
    t.truncated ? h("p", { class: "small muted" }, "List capped at 15 Sun and 30 Moon lines.") : null);
}

function rpBlock(r) {
  return h("div", { class: "card small" },
    h("p", null, `${fmtIso(r.moment.local, { time: true })} at ${r.place.label || ""}: `,
      r.rp.map((x) => `${x.key} = ${x.planet}${x.replaces ? ` (for ${x.replaces})` : ""}`).join(", ")),
    r.substitutions.map((s) => h("p", null, s)),
    r.retrograde_note ? h("p", null, r.retrograde_note) : null,
    h("p", null, r.promise_line), h("p", null, h("strong", null, `${r.status}: `), r.timing_line));
}

// ------------------------------------------------------------------ general reading
export function renderReading(r, text, { withFriendly = true } = {}) {
  const word = { Favorable: "v-yes", Unfavorable: "v-no", Mixed: "v-cond" };
  const rows = [];
  for (const c of r.cusps) {
    c.evaluations.forEach((e, i) => {
      const lv = Object.fromEntries(e.levels.map((x) => [x.level, x]));
      rows.push(h("tr", { class: i === 0 ? "first" : "cont" },
        i === 0 ? h("th", { scope: "row", rowspan: String(c.evaluations.length), "data-label": "Cusp" }, `${ord(c.cusp)} — ${c.area}`) : null,
        i === 0 ? h("td", { rowspan: String(c.evaluations.length), "data-label": "CSL → Star → Sub" }, `${c.csl} → ${c.star_lord} → ${c.sub_lord}`) : null,
        h("td", { "data-label": "Grouping" }, e.grouping),
        h("td", { "data-label": "CSL houses" }, chips(lv["PLANET"].houses, e.favorable, e.unfavorable)),
        h("td", { "data-label": "Star-lord houses" }, chips(lv["STAR-LORD"].houses, e.favorable, e.unfavorable)),
        h("td", { "data-label": "Sub-lord houses" }, chips(lv["SUB-LORD"].houses, e.favorable, e.unfavorable)),
        h("td", { "data-label": "Verdict" }, h("span", { class: `pill ${word[e.verdict]}` }, e.verdict),
          h("span", { class: "small muted verdict-detail" }, ` ${e.verdict_detail}, net ${e.net >= 0 ? "+" : ""}${e.net}`))));
    });
  }
  const dbaCard = (title, d) => d ? h("div", { class: "card" }, h("h4", null, title),
    h("p", null, h("strong", null, d.lords.join(" – ")), ` · ${d10(d.start)} → ${d10(d.end)}`),
    h("dl", { class: "kv small" }, Object.entries(d.houses).map(([p, hs]) => [h("dt", null, p), h("dd", null, hs.join(", "))])),
    h("p", { class: "small" }, h("strong", null, "Areas most likely activated: "),
      d.activated.length ? d.activated.map((x) => `${x.area} [${x.grouping}, ${x.dba}]`).join("; ") : "none")) : null;
  return h("div", { class: "pr-result" },
    withFriendly ? readingFriendly(r) : null,
    withFriendly ? h("p", { class: "disclaimer" }, r.disclaimer) : null,
    legend(),
    sweepTable(rows),
    technical(
      h("div", { class: "verdict-box v-cond" }, h("div", { class: "verdict-word" }, "General life reading"),
        h("p", { class: "verdict-why" }, `${r.generated_for} · ${r.anchor_line}`), h("p", { class: "small" }, r.note)),
      h("div", { class: "grid-2 pr-dba" }, dbaCard("Current D-B-A", r.current_dba), dbaCard("Next D-B-A", r.next_dba)),
      section("Consolidated summary", h("dl", { class: "kv" }, Object.entries(r.summary).map(([k, xs]) =>
        [h("dt", null, k), h("dd", null, xs.join("; ") || "none")]))),
      h("p", { class: "small muted" }, r.significators_note),
      text ? plainText(text) : null));
}

/** Nine-cusp sweep table; house chips wrap, and at narrow widths the rows stack (see .sweep in app.css). */
export function sweepTable(rows) {
  return h("div", { class: "table-wrap" }, h("table", { class: "table data pr-table sweep stack-sm" },
    h("caption", null, "Nine-cusp sweep"),
    h("colgroup", null, ["c-cusp", "c-chain", "c-group", "c-h", "c-h", "c-h", "c-verdict"].map((c) => h("col", { class: c }))),
    h("thead", null, th("Cusp", "CSL → Star → Sub", "Grouping", "CSL houses", "Star-lord houses", "Sub-lord houses", "Verdict")),
    h("tbody", null, rows)));
}

/** General reading in plain words: B, A and one sentence per life area. */
export function readingFriendly(r, paragraphs = null, lang = null) {
  const L = lang || answerLang();
  const pl = loc(r.plain || {}, L);
  const el = friendlyBlock(r, paragraphs, L);
  const word = { supportive: "v-yes", difficult: "v-no", mixed: "v-cond", "अनुकूल": "v-yes", "कठिन": "v-no",
                 "मिश्रित": "v-cond", "ಅನುಕೂಲ": "v-yes", "ಕಷ್ಟಕರ": "v-no", "ಮಿಶ್ರ": "v-cond" };
  if (pl.areas) {
    el.append(h("h4", { class: "fr-label" }, "Life areas in plain words"),
      h("ul", { class: "fr-areas" }, pl.areas.map((x) => h("li", null,
        h("span", { class: "fr-area" }, x.area), " ",
        ...x.words.map((w) => [h("span", { class: `pill ${word[w] || ""}` }, w), " "]),
        h("span", null, x.sentence)))));
  }
  return el;
}

// ------------------------------------------------------------------ panel
let panelSeq = 0;
/** client: the client (or null for a standalone quick horary).
 *  opts.horary(): horary parameters when the subject is a horary chart (null = natal chart).
 *  opts.subjectLabel: shown above the form.
 *  opts.onAskNext(text, request) / opts.onAskOwn(text): where an "Ask next" chip / typed question runs (Ask tab). */
export function predictionsPanel(client, opts = {}) {
  const horaryOf = () => (opts.horary ? opts.horary() : null);
  const uid = ++panelSeq;
  const cid = client ? client.id : null;
  const result = h("div", { class: "pr-out", "aria-live": "polite" });
  const controls = h("div", { class: "card form pr-controls no-print" }, spinner("Loading events…"));
  let loaded = false;

  async function load() {
    if (loaded) return;
    loaded = true;
    let cat;
    try { cat = await api.events(); } catch (e) { clear(controls).append(notice("error", e.message)); loaded = false; return; }
    build(cat);
  }

  function build(cat) {
    const cats = cat.categories.filter((c) => c.events.length);
    const catSel = h("select", { id: `pr-cat${uid}` }, cats.map((c) => h("option", { value: c.category }, c.category)),
      h("option", { value: "__custom" }, "Custom event"));
    const evSel = h("select", { id: `pr-ev${uid}` });
    const info = h("div", { class: "pr-def" });
    const optField = h("div", { class: "field" });
    const genderSel = h("select", { id: `pr-gender${uid}` }, ["Female", "Male"].map((g) => h("option", { value: g }, g)));
    const genderField = h("div", { class: "field" }, h("label", { for: `pr-gender${uid}` }, "Gender of the person judged (childbirth cusp)"), genderSel,
      h("small", { class: "hint" }, "Female chart → 5th cusp, male chart → 11th cusp (8A)."));
    if (client && /^(male|female)$/i.test(client.gender || "")) genderSel.value = client.gender[0].toUpperCase() + client.gender.slice(1).toLowerCase();
    const override = h("select", { id: `pr-override${uid}` }, h("option", { value: "" }, "Auto (from 8A)"),
      Array.from({ length: 12 }, (_, i) => h("option", { value: String(i + 1) }, `${ord(i + 1)} cusp`)));
    const anchor = h("input", { id: `pr-anchor${uid}`, type: "date" });
    const range = h("input", { id: `pr-range${uid}`, type: "number", min: "0.25", max: "30", step: "0.25", value: "5", inputmode: "decimal" });
    const useRp = h("input", { id: `pr-rp${uid}`, type: "checkbox" });

    // custom event editor: per house  –  / A / B
    const custState = {};
    const custLabel = h("input", { id: `pr-c-label${uid}`, type: "text", value: "Custom event", maxlength: "120" });
    const custCusp = h("select", { id: `pr-c-cusp${uid}` }, Array.from({ length: 12 }, (_, i) => h("option", { value: String(i + 1) }, `${ord(i + 1)} cusp`)));
    const houseGrid = h("div", { class: "house-grid", role: "group", "aria-label": "Custom grouping" },
      Array.from({ length: 12 }, (_, i) => {
        const n = i + 1;
        const b = h("button", { type: "button", class: "hg-btn", "aria-label": `House ${n}: neutral` }, String(n));
        custState[n] = "n";
        b.addEventListener("click", () => {
          custState[n] = { n: "a", a: "b", b: "n" }[custState[n]];
          b.className = `hg-btn hg-${custState[n]}`;
          b.setAttribute("aria-label", `House ${n}: ${{ n: "neutral", a: "Team A", b: "Team B" }[custState[n]]}`);
          b.textContent = custState[n] === "n" ? String(n) : `${n}${custState[n].toUpperCase()}`;
        });
        return b;
      }));
    const customBox = h("div", { class: "pr-custom" },
      h("div", { class: "grid-2" },
        h("div", { class: "field" }, h("label", { for: `pr-c-label${uid}` }, "Label"), custLabel),
        h("div", { class: "field" }, h("label", { for: `pr-c-cusp${uid}` }, "Primary cusp"), custCusp)),
      h("div", { class: "field" }, h("span", { class: "label" }, "Grouping — click a house: neutral → Team A → Team B"), houseGrid));

    const current = () => {
      const c = cats.find((x) => x.category === catSel.value);
      return c ? c.events.find((x) => x.id === evSel.value) : null;
    };
    function fillEvents() {
      clear(evSel);
      const c = cats.find((x) => x.category === catSel.value);
      if (c) c.events.forEach((e) => evSel.append(h("option", { value: e.id }, e.label + (e.sensitive ? " (sensitive)" : ""))));
      const saved = storageGet("kp.prEvent");
      if (saved && [...evSel.options].some((o) => o.value === saved)) evSel.value = saved;
      showInfo();
    }
    function showInfo() {
      const isCustom = catSel.value === "__custom";
      evField.hidden = isCustom;
      customBox.hidden = !isCustom;
      clear(info); clear(optField);
      genderField.hidden = true;
      if (isCustom) return;
      const e = current();
      if (!e) return;
      storageSet("kp.prEvent", e.id);
      const r = e.rows[0];
      info.append(h("dl", { class: "kv small" },
        h("dt", null, "Definition"), h("dd", null, e.definition || h("span", { class: "muted" }, "No locked definition in the protocol for this row.")),
        h("dt", null, "Not the event"), h("dd", null, e.not_event || "–"),
        ...e.rows.map((row) => [h("dt", null, e.rows.length > 1 ? row.label : "8A grouping"),
          h("dd", null, `Primary ${row.primary} · Team A `, chips(row.favorable, row.favorable, row.unfavorable),
            row.favorable_note ? ` (${row.favorable_note})` : "", " · Team B ",
            chips(row.unfavorable, row.favorable, row.unfavorable), row.unfavorable_note ? ` (${row.unfavorable_note})` : "",
            row.supporting.length ? ` · supporting ${row.supporting.map((s) => (s.cusp === "badhaka" ? "Badhaka house" : ord(s.cusp)) + (s.note ? ` (${s.note})` : "")).join(", ")}` : "")]),
        e.note ? [h("dt", null, "Note"), h("dd", null, e.note)] : null));
      if (r.cusp_options.length > 1 && e.rows.length === 1) {
        const sel = h("select", { id: `pr-opt${uid}` }, r.cusp_options.map((o) => h("option", { value: String(o.cusp) }, `${ord(o.cusp)}${o.note ? ` (${o.note})` : ""}`)));
        optField.append(h("label", { for: `pr-opt${uid}` }, `Primary cusp (8A lists "${r.primary}")`), sel);
      }
      genderField.hidden = !e.needs_gender;
    }
    const evField = h("div", { class: "field" }, h("label", { for: `pr-ev${uid}` }, "Event"), evSel);
    const savedCat = storageGet("kp.prCat");
    if (savedCat && [...catSel.options].some((o) => o.value === savedCat)) catSel.value = savedCat;
    catSel.addEventListener("change", () => { storageSet("kp.prCat", catSel.value); fillEvents(); });
    evSel.addEventListener("change", showInfo);
    fillEvents();

    const msg = h("div", { class: "form-msg", "aria-live": "polite" });
    // "Question is about": the native, a relative from the fixed list (house from the server's table), or a custom house
    const aboutSel = h("select", { id: `pr-about${uid}` }, h("option", { value: "self" }, "Self (the native)"),
      h("optgroup", { label: "Relative — chart rotated" }, (cat.relations || []).map((r) =>
        h("option", { value: r.id }, `${r.label} — ${ord(r.house)} house as 1st`))),
      h("option", { value: "custom" }, "Custom house…"));
    const aboutHouse = h("select", { id: `pr-about-h${uid}`, "aria-label": "House taken as the person's 1st" },
      Array.from({ length: 11 }, (_, i) => h("option", { value: String(i + 2) }, `${ord(i + 2)} house as 1st`)));
    const aboutHouseWrap = h("span", { hidden: true }, aboutHouse);
    aboutSel.addEventListener("change", () => { aboutHouseWrap.hidden = aboutSel.value !== "custom"; });
    const aboutField = h("div", { class: "field" }, h("label", { for: `pr-about${uid}` }, "Question is about"),
      h("div", { class: "inline-row" }, aboutSel, aboutHouseWrap),
      h("small", { class: "hint" }, "Relatives are judged from their house taken as the 1st (protocol §3E); timing uses the native's dasha."));
    const postDate = h("input", { id: `pr-post${uid}`, type: "date", max: new Date().toISOString().slice(0, 10) });
    const postField = h("div", { class: "field" }, h("label", { for: `pr-post${uid}` }, "Postdiction: event happened on"), postDate,
      h("small", { class: "hint" }, "Optional. Verifies a known past event: analysed blind, then MATCH / PARTIAL MATCH / MISMATCH from the D-B-A(-S) running on that date."));
    const extraBody = (kind) => {
      const out = {};
      if (aboutSel.value !== "self") {
        out.rotation = aboutSel.value === "custom" ? { relation: "custom", house: Number(aboutHouse.value) } : { relation: aboutSel.value };
      }
      if (kind === "event" && postDate.value) out.event_date = postDate.value;
      return out;
    };
    const go = h("button", { type: "submit", class: "btn btn-primary" }, "Analyse");
    const gen = h("button", { type: "button", class: "btn" }, "General life reading");

    async function run(kind) {
      clear(msg);
      const body = { range_years: Number(range.value || 5) };
      if (anchor.value) body.anchor_date = anchor.value;
      if (kind === "event") {
        if (!(body.range_years > 0 && body.range_years <= 30)) { msg.append(notice("error", "Range must be between 0.25 and 30 years.")); return; }
        if (catSel.value === "__custom") {
          const fav = Object.keys(custState).filter((k) => custState[k] === "a").map(Number);
          const unfav = Object.keys(custState).filter((k) => custState[k] === "b").map(Number);
          if (!fav.length) { msg.append(notice("error", "Mark at least one Team A house.")); return; }
          body.custom = { label: custLabel.value || "Custom event", cusp: Number(custCusp.value), favorable: fav, unfavorable: unfav };
        } else {
          const e = current();
          if (!e) return;
          body.event_id = e.id;
          const opt = optField.querySelector("select");
          if (opt) body.cusp_option = Number(opt.value);
          if (e.needs_gender) body.gender = genderSel.value;
        }
        if (override.value) body.cusp_override = Number(override.value);
        if (useRp.checked && !horaryOf()) body.ruling_planets = {};
      }
      const hor = horaryOf();
      if (opts.horary && !hor) { msg.append(notice("error", "Cast the horary chart first (number 1–249).")); return; }
      if (hor) body.horary = hor;
      if (extraBody) Object.assign(body, extraBody(kind));
      go.disabled = gen.disabled = true;
      clear(result).append(spinner(kind === "event" ? "Applying the rules…" : "Sweeping nine cusps…"));
      try {
        if (kind === "event") {
          const r = cid != null ? await api.predict(cid, body) : await api.horaryPredict(body);
          clear(result).append(renderAnalysis(r.analysis, r.text),
            answerTools({ journal: r.journal, cid, analysis: r.analysis, question: null, client }), nextBlock(r.ask_next, r.analysis));
          const rd = r.analysis.input_lock.rotation_detail;
          const pdn = r.analysis.postdiction;
          recordAnalysis(cid, { kind: "event", title: `${r.analysis.event.label}${rd ? ` — ${rd.label}` : ""}${hor ? ` (horary #${hor.number})` : ""}${pdn ? ` — postdiction ${pdn.event_date}: ${pdn.result}` : ""}`, analysis: r.analysis, text: r.text });
        } else {
          const rb = { ...(anchor.value ? { anchor_date: anchor.value } : {}), ...(hor ? { horary: hor } : {}) };
          if (extraBody) Object.assign(rb, extraBody(kind));
          const r = cid != null ? await api.reading(cid, rb) : await api.horaryReading(rb);
          clear(result).append(renderReading(r.reading, r.text),
            answerTools({ journal: r.journal, cid, analysis: r.reading, question: "General life reading", client }), nextBlock(r.ask_next));
          recordAnalysis(cid, { kind: "reading", title: `General life reading${hor ? ` (horary #${hor.number})` : ""}`, analysis: r.reading, text: r.text });
        }
      } catch (e) {
        clear(result).append(notice("error", e.message));
      } finally {
        go.disabled = gen.disabled = false;
      }
    }

    const form = h("form", { novalidate: true },
      h("div", { class: "grid-2" },
        h("div", { class: "field" }, h("label", { for: `pr-cat${uid}` }, "Category"), catSel), evField),
      info, customBox,
      h("div", { class: "grid-3" }, aboutField, postField, optField, genderField),
      h("details", { class: "pr-adv" }, h("summary", null, "Options"),
        h("div", { class: "grid-3" },
          h("div", { class: "field" }, h("label", { for: `pr-anchor${uid}` }, "Anchor date"), anchor,
            h("small", { class: "hint" }, "Empty = today (system date).")),
          h("div", { class: "field" }, h("label", { for: `pr-range${uid}` }, "Range (years)"), range),
          h("div", { class: "field" }, h("label", { for: `pr-override${uid}` }, "Primary cusp override (8C)"), override)),
        opts.horary
          ? h("p", { class: "small muted" }, "Horary: the ruling planets of the moment of judgement are applied automatically (§9.7); empty anchor date = the judgement date.")
          : h("div", { class: "field check" }, useRp, h("label", { for: `pr-rp${uid}` }, "Confirm with ruling planets now (place from Settings)"),
            h("small", { class: "hint" }, "Ruling planets confirm or caution; they never change the verdict or the window."))),
      msg,
      h("div", { class: "actions" }, gen, go));
    form.addEventListener("submit", (ev) => { ev.preventDefault(); run("event"); });
    gen.addEventListener("click", () => run("reading"));
    clear(controls).append(
      h("p", { class: "muted small" }, "Deterministic KP rules (Master Protocol v4.0): CSL chain → 8A grouping → 9.1B weighting → D-B-A timing. Results are rule-based interpretive guidance, not certainties."),
      cat.sensitive_enabled ? null : h("p", { class: "muted small" }, "Sensitive events are hidden (Settings → Predictions)."),
      form);
  }

  function nextBlock(items, analysis = null) {
    if (!opts.onAskNext) return null;
    return askNextBlock(items, { guided: analysis ? { cid, analysis } : null, onPick: (x, text) => opts.onAskNext(text, x.request),
                                 onOwn: opts.onAskOwn ? (text) => opts.onAskOwn(text) : null });
  }

  return { root: h("div", { class: "predictions" }, controls, result), load };
}
