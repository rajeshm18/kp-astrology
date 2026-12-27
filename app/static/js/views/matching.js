// Matching tab (batch 3): two saved charts judged by KP rules part by part (kp_rules/matching.py). Every part is
// shown separately; the summary band follows the fixed rule in RULES.md (Batch 3, B3-M6). Nothing is decided here.
import { api } from "../api.js";
import { recordAnalysis } from "../session.js";
import { clear, fmtIso, h, notice, s, spinner } from "../util.js";
import { MATCH as M, fmt } from "../content/batch3_strings.js";
import { technical, timingBlock, verdictBox } from "./predict.js";
import { shareButton } from "./sharecard.js";
import { answerArea, answerLang, loc } from "../i18n.js";

const BAND_CLASS = { well: "v-yes", conditions: "v-cond-yes", mixed: "v-cond", not: "v-no" };
const BAND_CODE = { well: "YES", conditions: "CONDITIONAL_LEAN_YES", mixed: "CONDITIONAL_BALANCED", not: "NO" };
const STATE_CLASS = { supports: "b3-ok", mixed: "b3-mid", against: "b3-bad", none: "b3-none" };
const VCLASS = { YES: "v-yes", CONDITIONAL_LEAN_YES: "v-cond-yes", CONDITIONAL_BALANCED: "v-cond",
                 CONDITIONAL_LEAN_NO: "v-cond-no", CONDITIONAL_NEGATIVE: "v-cond-no", NO: "v-no" };
let seq = 0;
const iso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const day = (x) => Date.parse(`${String(x).slice(0, 10)}T00:00:00Z`);

/** The share-card shape (sharecard.cardContent) of a matching. */
export function matchingCard(m) {
  return { kind: "matching", event: { label: "Marriage matching" }, verdict: { code: BAND_CODE[m.band.key] },
           plain: { phrase: m.band.phrase, primary: m.plain.primary, paragraph_b: m.plain.paragraph_b }, disclaimer: m.disclaimer };
}

/** Two-row timeline of both charts' marriage windows and their overlap (original inline SVG). */
export function overlapTimeline(m) {
  const t = m.timing, W = 720, L = 96, R = 8, rowH = 26, top = 8;
  const a = day(t.range_start), b = day(t.range_end), span = Math.max(1, b - a);
  const x = (d) => L + ((Math.min(Math.max(day(d), a), b) - a) / span) * (W - L - R);
  const rows = [...t.rows.map((r) => ({ name: r.name, wins: r.windows, off: !r.allowed })), { name: M.overlapShort, wins: t.overlaps, ov: true }];
  const H = top + rows.length * (rowH + 8) + 22;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, class: "b3-tl", role: "img",
    "aria-label": `${M.partD}: ${t.overlaps.length ? t.overlaps.map((o) => o.in_words).join("; ") : M.noOverlap}` });
  rows.forEach((r, i) => {
    const y = top + i * (rowH + 8);
    svg.append(s("text", { x: 4, y: y + rowH * 0.68, class: "b3-tl-name" }, r.name));
    svg.append(s("rect", { x: L, y, width: W - L - R, height: rowH, rx: 4, class: `b3-tl-track${r.off ? " b3-tl-off" : ""}` }));
    for (const w of r.wins || []) {
      const x0 = x(w.start), x1 = Math.max(x(w.end), x0 + 2);
      svg.append(s("rect", { x: x0, y: y + 3, width: x1 - x0, height: rowH - 6, rx: 3,
        class: r.ov ? "b3-tl-ov" : w.label === "PRIMARY WINDOW" ? "b3-tl-pri" : "b3-tl-sec" },
        s("title", null, `${r.name}: ${fmtIso(w.start)} – ${fmtIso(w.end)}${w.strength ? ` (${w.strength})` : ""}`)));
    }
  });
  const y = top + rows.length * (rowH + 8) + 12;
  const y0 = new Date(a).getUTCFullYear(), y1 = new Date(b).getUTCFullYear();
  for (let yr = y0; yr <= y1; yr++) {
    const d = `${yr}-01-01`;
    if (day(d) < a) continue;
    const xx = x(d);
    svg.append(s("line", { x1: xx, x2: xx, y1: top, y2: y - 8, class: "b3-tl-tick" }), s("text", { x: xx + 2, y, class: "b3-tl-year" }, String(yr)));
  }
  return h("figure", { class: "b3-tl-fig" }, svg, h("figcaption", { class: "small muted" },
    fmt(M.rangeNote, { from: fmtIso(t.range_start), to: fmtIso(t.range_end) }),
    t.rows.some((r) => !r.allowed) ? ` ${M.timingOff}` : "", !t.overlaps.length ? ` ${M.noOverlap}` : ""));
}

const hs = (xs) => (xs && xs.length ? xs.join(", ") : M.noHouses);

function linkRow(title, l) {
  return h("li", { class: `b3-link ${STATE_CLASS[l.state]}` }, h("span", { class: "b3-link-t" }, title),
    h("span", { class: "b3-link-h small" }, `${M.houses} ${hs(l.houses)}`),
    h("span", { class: "pill b3-pill" }, l.state_words), l.node ? h("span", { class: "small muted b3-node" }, l.node) : null);
}

/** The whole matching result (screen, journal, PDF). opts.technical: show the per-chart working when present. */
export function matchingBlock(m, { tools = null } = {}) {
  const [A, B] = m.people;
  const band = answerArea(h("div", { class: `friendly b3-band ${BAND_CLASS[m.band.key]}`, role: "status" },
    h("div", { class: "fr-head" }, h("span", { class: "fr-phrase" }, m.band.phrase),
      h("span", { class: "fr-tech" }, m.band.note), h("span", { class: "fr-topic" }, `${A.name} · ${B.name}`)),
    h("h4", { class: "fr-label" }, M.meaning), h("p", { class: "fr-meaning" }, m.plain.paragraph_b),
    h("h4", { class: "fr-label" }, M.basis), h("p", { class: "fr-basis" }, m.plain.paragraph_a)));
  const person = (p) => h("div", { class: "card b3-person" }, h("h4", null, p.name),
    h("dl", { class: "kv" },
      h("dt", null, M.marriage), h("dd", null, h("span", { class: `pill ${VCLASS[p.marriage.code]}` }, p.marriage.phrase), " ", h("span", { class: "small muted" }, p.marriage.technical)),
      h("dt", null, M.separation), h("dd", null, h("span", { class: "pill" }, p.separation.phrase), " ", h("span", { class: "small muted" }, fmt(M.harmony, { h: p.separation.harmony })))));
  const pun = (p) => h("li", null, h("strong", null, `${p.first}: `), p.punarphoo.flag ? fmt(M.punYes, { links: p.punarphoo.links.join("; ") }) : M.punNo);
  const links = h("ul", { class: "b3-links" },
    m.links.csl.map((l) => linkRow(fmt(M.cslLink, { a: l.from, p: l.planet, b: l.to }), l)),
    m.links.dasha.map((d) => h("li", { class: `b3-link ${STATE_CLASS[d.state]}` },
      h("span", { class: "b3-link-t" }, fmt(M.dashaLink, { a: d.from, b: d.to })),
      h("span", { class: "b3-link-h small" }, d.lords.map((l) => `${l.level} ${l.planet}: ${hs(l.houses)} (${l.state_words})`).join(" · ")),
      h("span", { class: "pill b3-pill" }, d.state_words),
      d.antara ? h("span", { class: "small muted b3-node" }, fmt(M.antara, { p: d.antara.planet, s: d.antara.state_words })) : null)));
  const kids = m.people.filter((p) => p.children);
  const children = kids.length ? h("ul", { class: "plain" }, m.people.map((p) => h("li", null, h("strong", null, `${p.first}: `),
    p.children ? [h("span", { class: `pill ${VCLASS[p.children.code]}` }, p.children.phrase), " ", h("span", { class: "small muted" }, `${p.children.technical} · ${p.children.cusp}th cusp`)]
      : fmt(M.childUnknown, { name: p.first })))) : h("p", { class: "small muted" }, M.childNone);
  const tech = [];
  for (const a of m.analyses || []) {
    tech.push(h("h4", null, a.name), verdictBox(a.marriage), timingBlock(a.marriage), verdictBox(a.divorce));
  }
  return h("div", { class: "b3-match" }, band,
    h("section", null, h("h3", { class: "section-title" }, M.partA), h("div", { class: "b3-grid2" }, person(A), person(B))),
    h("section", null, h("h3", { class: "section-title" }, M.partB), h("ul", { class: "plain" }, pun(A), pun(B))),
    h("section", null, h("h3", { class: "section-title" }, M.partC), links, h("p", { class: "small muted" }, M.linkRule)),
    h("section", { class: "rp-keep" }, h("h3", { class: "section-title" }, M.partD), overlapTimeline(m)),
    h("section", null, h("h3", { class: "section-title" }, M.partE), children, h("p", { class: "small muted" }, m.children_note)),
    h("details", { class: "tech-work" }, h("summary", null, M.bandRule),
      h("div", { class: "tech-body" }, h("ul", { class: "small" }, M.bandRules.map((x) => h("li", null, x))),
        h("p", { class: "small" }, m.band.reasons.join("; ")))),
    tech.length ? technical(...tech) : null,
    h("p", { class: "small muted" }, m.not_used), h("p", { class: "small muted" }, m.advice_note),
    h("p", { class: "disclaimer" }, m.disclaimer), tools);
}

export function matchingPanel(client) {
  const uid = ++seq;
  const root = h("div", { class: "b3-matching" });
  const out = h("div", { "aria-live": "polite" });
  const sel = h("select", { id: `b3-mp${uid}` });
  const from = h("input", { type: "date", id: `b3-mf${uid}`, value: iso(new Date()) });
  const yrs = h("input", { type: "number", id: `b3-my${uid}`, min: "1", max: "15", step: "1", value: "5" });
  const go = h("button", { type: "submit", class: "btn btn-primary" }, M.go);
  const msg = h("div", { class: "form-msg", role: "status", "aria-live": "polite" });

  async function run() {
    clear(msg);
    const body = { partner_id: Number(sel.value), anchor_date: from.value || null, range_years: Number(yrs.value) || 5 };
    if (!body.partner_id) return;
    go.disabled = true;
    clear(out).append(spinner(M.working));
    try {
      const r = await api.matching(client.id, body);
      const m = r.matching;
      const lp = loc(m.plain);
      if (lp !== m.plain) { m.plain = { ...lp }; m.band = { ...m.band, phrase: lp.phrase, note: lp.band_note || m.band.note }; }
      const title = fmt(M.question, { a: r.client.name, b: r.partner.name });
      recordAnalysis(client.id, { kind: "matching", title, analysis: m, text: "" });
      const note = h("span", { class: "small b1-jnote", role: "status", "aria-live": "polite" });
      const save = h("button", { type: "button", class: "btn btn-small" }, M.save);
      save.addEventListener("click", async () => {
        save.disabled = true;
        try { await api.matchingSave(client.id, body); clear(note).append(h("span", { class: "muted" }, M.saved)); }
        catch (e) { save.disabled = false; clear(note).append(h("span", { class: "muted" }, e.message)); }
      });
      const tools = h("div", { class: "b1-tools no-print" }, save, shareButton(() => ({ analysis: matchingCard(m), question: title, client })),
        h("span", { class: "small muted" }, M.addReport), note);
      clear(out).append(matchingBlock(m, { tools }));
    } catch (e) { clear(out).append(notice("error", e.message)); }
    finally { go.disabled = false; }
  }

  const form = h("form", { class: "card form no-print", novalidate: true },
    h("div", { class: "grid-3" },
      h("div", { class: "field" }, h("label", { for: sel.id }, M.partner), sel),
      h("div", { class: "field" }, h("label", { for: from.id }, M.from), from),
      h("div", { class: "field" }, h("label", { for: yrs.id }, M.years), yrs)),
    msg, h("div", { class: "actions" }, go));
  form.addEventListener("submit", (ev) => { ev.preventDefault(); run(); });

  let loaded = false;
  async function load() {
    if (loaded) return;
    loaded = true;
    clear(root).append(spinner());
    let p;
    try { p = await api.matchingPartners(client.id); } catch (e) { clear(root).append(notice("error", e.message)); loaded = false; return; }
    p.partners.forEach((x) => sel.append(h("option", { value: String(x.id) }, `${x.name} · ${fmtIso(x.birth_date)}${x.spouse_linked ? M.spouseTag : ""}`)));
    clear(root).append(h("h3", { class: "section-title" }, fmt(M.title, { name: client.name })),
      h("p", { class: "small muted" }, M.intro),
      p.partners.length ? form : notice("info", M.noPartners),
      ...(p.no_chart.length ? [h("p", { class: "small muted" }, fmt(M.noChart, { list: p.no_chart.map((x) => `${x.name} (${x.relation})`).join(", ") }))] : []),
      out);
  }
  return { root, load };
}
