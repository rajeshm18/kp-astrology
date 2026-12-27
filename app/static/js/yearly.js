// Yearly forecast booklet (batch 2): printed to PDF by headless Edge from a server job (?job=TOKEN), or opened
// as a printable page (?print=1). Plain white A4, the PDF report's margins (css/report.css), booklet styles
// in css/batch2.css. All data comes from kp_rules/yearly.py; nothing is decided here.
import { clear, fmtIso, h, notice } from "./util.js";
import { GRAHAS } from "./navagraha.js";
import { answerArea, itemText, loc, setAnswerSetting, t, translateTree } from "./i18n.js";

let LANG = "en";                     // the booklet's client-answer language (set in main)
const MONTHS_SHORT = { hi: ["जन॰", "फ़र॰", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अग॰", "सित॰", "अक्टू॰", "नव॰", "दिस॰"],
  kn: ["ಜನ", "ಫೆಬ್ರ", "ಮಾರ್ಚ್", "ಏಪ್ರಿ", "ಮೇ", "ಜೂನ್", "ಜುಲೈ", "ಆಗ", "ಸೆಪ್ಟೆಂ", "ಅಕ್ಟೋ", "ನವೆಂ", "ಡಿಸೆಂ"] };
/** A planet name and a date in the booklet language (Western digits). */
const pn = (x) => (LANG === "en" ? x : t(x, null, LANG));
function dl(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
  return m && MONTHS_SHORT[LANG] ? `${+m[3]} ${MONTHS_SHORT[LANG][+m[2] - 1]} ${m[1]}` : fmtIso(iso);
}

/** The booklet's data in the client-answer language chosen when it was made (batch 3b). */
function localized(y, lang) {
  if (!lang || lang === "en") return y;
  const L = (o) => loc(o, lang);
  return { ...L(y),
    events: y.events.map(L),
    antaras: y.antaras.map(L),
    months: y.months.map((m) => {
      const lm = L(m);
      const lw = (m.i18n && m.i18n[lang] && m.i18n[lang].windows) || [];
      return { ...lm, windows: (m.windows || []).map((w, i) => ({ ...w, ...(lw[i] || {}) })) };
    }),
    questions: y.questions.map((q) => ({ ...q, text: itemText(q, { hi: "hindi", kn: "kannada" }[lang]) })) };
}

const root = document.getElementById("report");
const params = new URLSearchParams(location.search);
const STRENGTH = { STRONG: "strong period", MODERATE: "reasonably supportive period" };
const th = (...xs) => h("tr", null, xs.map((x) => h("th", { scope: "col" }, x)));

function ink(hex) {
  const n = parseInt(hex.slice(1), 16);
  const lin = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const L = 0.2126 * lin(n >> 16) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255);
  return (L + 0.05) / 0.05 > 1.05 / (L + 0.05) ? "#111111" : "#ffffff";
}
const seg = (lord, left, width) => {
  const pc = (GRAHAS[lord] || {}).pc || "#888888";
  return `left:${left}%;width:${width}%;background:${pc};color:${ink(pc)}`;
};

function runningHeader(name) {
  const safe = String(name || "").replace(/[\\"]/g, "").replace(/[\r\n]+/g, " ").slice(0, 80);
  const st = document.createElement("style");
  st.textContent = `@page { @top-left { content: "Yearly forecast — ${safe}"; } }`;
  document.head.append(st);
}

function motif() {
  const f = h("div", { class: "b2-cover-art", "aria-hidden": "true" });
  // original drawing: a North Indian chart square inside a ring of twelve month marks
  const marks = Array.from({ length: 12 }, (_, i) => {
    const a = (i * Math.PI) / 6, x1 = 60 + 50 * Math.sin(a), y1 = 60 - 50 * Math.cos(a), x2 = 60 + 56 * Math.sin(a), y2 = 60 - 56 * Math.cos(a);
    return `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}"/>`;
  }).join("");
  f.innerHTML = `<svg viewBox="0 0 120 120" focusable="false"><g fill="none" stroke="#444" stroke-width="1.4"><circle cx="60" cy="60" r="46"/>${marks}<rect x="33" y="33" width="54" height="54"/><path d="M33 33L87 87M87 33L33 87M60 33L87 60L60 87L33 60Z"/></g></svg>`;
  return f;
}

function cover(d) {
  const y = d.yearly, hd = d.header || {}, c = d.client;
  return h("section", { class: "b2-cover" },
    h("div", { class: "b2-cover-brand" },
      hd.report_business ? h("div", { class: "b2-cover-business" }, hd.report_business) : null,
      hd.report_astrologer ? h("div", null, hd.report_astrologer) : null,
      hd.report_contact ? h("div", { class: "small muted" }, hd.report_contact) : null),
    motif(),
    h("p", { class: "b2-cover-kicker" }, "Yearly forecast"),
    h("h1", { class: "b2-cover-name" }, c.name),
    h("p", { class: "b2-cover-period" }, y.period_words),
    h("p", { class: "b2-cover-birth small" }, `Birth: ${fmtIso(c.birth_date)}, ${c.birth_time} · ${c.place || ""}`),
    h("p", { class: "b2-cover-note small muted" }, "Prepared with KP (Krishnamurti Paddhati) rules from this birth chart. Guidance to plan with — not a certainty."),
    h("p", { class: "small muted" }, `Made on ${fmtIso(d.generated)}`));
}

function strip(y) {
  const [a, b] = y.range_jd, W = b - a;
  const pct = (jd) => Math.max(0, Math.min(100, ((jd - a) / W) * 100));
  const ants = y.antaras;
  const bh = [];
  for (const x of ants) {
    const k = x.lords.slice(0, 2).join("-");
    const last = bh[bh.length - 1];
    if (last && last.k === k) last.e = x.clip_end_jd; else bh.push({ k, lord: x.lords[1], md: x.lords[0], s: x.clip_start_jd, e: x.clip_end_jd });
  }
  let cum = 0;
  const total = y.months.reduce((t, m) => t + m.days, 0);
  const ticks = y.months.map((m) => { const l = (cum / total) * 100; cum += m.days; return h("span", { class: "b2-tick", style: `left:${l}%` }, m.name.slice(0, 3)); });
  return h("div", { class: "b2-strip", role: "img", "aria-label": "Dasha periods across the year" },
    h("div", { class: "b2-strip-label small" }, "Bhukti"),
    h("div", { class: "b2-bar" }, bh.map((x) => h("span", { class: "b2-seg", style: seg(x.lord, pct(x.s), pct(x.e) - pct(x.s)) }, `${x.md}–${x.lord}`))),
    h("div", { class: "b2-strip-label small" }, "Antara"),
    h("div", { class: "b2-bar" }, ants.map((x) => h("span", { class: "b2-seg", style: seg(x.lord, pct(x.clip_start_jd), pct(x.clip_end_jd) - pct(x.clip_start_jd)),
      title: `${x.lords.join("–")}` }, x.lord))),
    h("div", { class: "b2-ticks" }, ticks));
}

function overview(d) {
  const y = d.yearly;
  return h("section", { class: "rp-sec rp-newpage b2-overview" }, h("h2", null, "The year at a glance"),
    h("p", null, `${y.period_words}. The coloured bands show the dasha periods of this chart that run through the year (engine dates); each month's page below follows them.`),
    strip(y),
    h("table", { class: "table data compact" },
      h("caption", null, "Periods of the year and the life areas each brings into focus"),
      h("thead", null, th("Period (dasha – bhukti – antara)", "Runs", "Brings into focus")),
      h("tbody", null, y.antaras.map((x) => h("tr", null, h("th", { scope: "row" }, x.lords.join(" – ")),
        h("td", { class: "nw" }, `${fmtIso(x.start)} – ${fmtIso(x.end)}`), h("td", null, x.areas.join(" · ")))))),
    h("table", { class: "table data compact", "data-i18n": "answer" },
      h("caption", null, "The main topics this year"), h("thead", null, th("Topic", "In everyday words", "This year")),
      h("tbody", null, y.events.map((e) => h("tr", null, h("th", { scope: "row" }, e.title), h("td", null, e.phrase), h("td", null, e.text))))));
}

function monthBlock(m) {
  const wins = m.windows || [];
  return h("article", { class: "b2-month" },
    h("h3", null, m.name),
    h("div", { class: "b2-month-grid" },
      h("div", null, h("h4", null, "Periods running"),
        h("ul", { class: "b2-plist small" }, m.antaras.map((p) => h("li", null, `${p.lords.map(pn).join(" – ")}`,
          h("span", { class: "muted" }, ` (${dl(p.start)} – ${dl(p.end)})`)))),
        h("p", { class: "small muted" }, `Sookshma lords this month: ${[...new Set(m.sookshmas.map((s) => pn(s.lords[3])))].join(", ")}`)),
      h("div", null, h("h4", null, "In focus"),
        h("p", { class: "b2-tags" }, m.focus_chips.map((t) => h("span", { class: "b2-tag" }, t)),
          m.care_chips.map((t) => h("span", { class: "b2-tag b2-tag-care" }, `Take care: ${t}`))),
        h("h4", null, "Timing windows this month"),
        wins.length ? h("ul", { class: "b2-plist small" }, wins.map((w) => h("li", null, h("strong", null, w.title), ": ",
          w.health ? `a time to look after health more closely (${w.in_words})` : `${STRENGTH[w.code] || "supportive period"} (${w.in_words})`,
          h("span", { class: "muted" }, w.label === "PRIMARY WINDOW" ? " · main window" : "")))) : h("p", { class: "small muted" }, "None for the chosen topics."))),
    h("p", { class: "b2-month-text" }, m.paragraph),
    m.paragraph_source === "model" ? h("p", { class: "small muted" }, "Wording polished by the local AI and checked against the facts above.") : null);
}

function questions(y) {
  return h("section", { class: "rp-sec b2-questions" }, h("h2", null, "Questions worth asking this year"),
    h("ol", null, y.questions.map((q) => h("li", null, q.text))),
    h("p", { class: "small muted" }, "Any of these can be answered in full at your next consultation."));
}

function main() {
  let d = window.__KP_REPORT || null;
  if (!d || d.kind !== "yearly") { clear(root).append(notice("error", "This booklet is no longer available — make it again from the client page.")); return; }
  document.title = `Yearly forecast — ${d.client.name}`;
  runningHeader(d.client.name);
  const lang = d.lang || "en";
  LANG = lang;
  setAnswerSetting({ hi: "hindi", kn: "kannada" }[lang] || "english");
  const y = localized(d.yearly, lang);
  d = { ...d, yearly: y };
  if (lang !== "en") answerArea(root, lang);
  clear(root).append(cover(d), overview(d),
    h("section", { class: "rp-sec rp-newpage b2-months" }, h("h2", null, "Month by month"),
      h("p", { class: "small muted" }, y.method), y.months.map(monthBlock)),
    questions(y),
    h("footer", { class: "rp-foot small muted" }, y.disclaimer, y.wording_note ? ` ${y.wording_note}` : ""));
  translateTree(root);
  document.body.dataset.ready = "1";
  if (params.get("print") === "1") setTimeout(() => window.print(), 300);
}
main();
