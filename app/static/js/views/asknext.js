// "Ask next": six follow-up chips after every Predictions / Ask answer (from the API's ask_next list,
// built by kp_rules/followups.py), plus a free-text box. A chip carries a ready engine request, so the
// Ask tab runs it directly without the local AI re-interpreting the question. Never printed.
import { api } from "../api.js";
import { h } from "../util.js";
import { answerArea, answerLang, answerSettingValue, itemText } from "../i18n.js";
import { guidedOf } from "./predict.js";

/** Small line icons (24×24, stroke = currentColor). Original artwork. */
export const ICONS = {
  briefcase: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5.5A1.5 1.5 0 0 1 10.5 4h3A1.5 1.5 0 0 1 15 5.5V7M3 12h18"/>',
  up: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
  coins: '<ellipse cx="9" cy="7" rx="6" ry="2.5"/><path d="M3 7v4c0 1.4 2.7 2.5 6 2.5s6-1.1 6-2.5V7"/><path d="M9 16.5c0 1.4 2.7 2.5 6 2.5s6-1.1 6-2.5v-4c0-1.4-2.7-2.5-6-2.5"/>',
  shield: '<path d="M12 3l8 3v6c0 4.5-3.4 7.8-8 9-4.6-1.2-8-4.5-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
  building: '<path d="M3 21h18M5 21V10l7-5 7 5v11"/><path d="M9 21v-5h6v5M9 11h.01M15 11h.01"/>',
  shop: '<path d="M4 10h16l-1.5-5h-13z"/><path d="M5 10v10h14V10M10 20v-5h4v5"/>',
  rings: '<circle cx="9" cy="14" r="5"/><circle cx="15" cy="14" r="5"/><path d="M10.5 5.5L12 3l1.5 2.5L12 7z"/>',
  heart: '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
  pulse: '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/><path d="M6 12h3l1.5-3 2 6 1.5-3h4"/>',
  plus: '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M12 8v8M8 12h8"/>',
  leaf: '<path d="M5 19c0-9 6-14 15-14 0 9-5 15-14 15"/><path d="M5 19l8-8"/>',
  home: '<path d="M3 11l9-7 9 7"/><path d="M6 10v10h12V10"/><path d="M10 20v-5h4v5"/>',
  tag: '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
  bank: '<path d="M3 10l9-6 9 6z"/><path d="M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 20h18"/>',
  car: '<path d="M5 16l1.5-5.5Q7 9 8.5 9h7q1.5 0 2 1.5L19 16"/><rect x="3" y="15" width="18" height="4" rx="1.5"/><circle cx="7.5" cy="19.5" r="1.5"/><circle cx="16.5" cy="19.5" r="1.5"/>',
  plane: '<path d="M2 13l20-8-6 15-3.5-5.5z"/><path d="M12.5 14.5L22 5"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18"/>',
  book: '<path d="M12 6c-2-1.5-5-2-8-1.5v14c3-.5 6 0 8 1.5 2-1.5 5-2 8-1.5v-14c-3-.5-6 0-8 1.5z"/><path d="M12 6v14"/>',
  cap: '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 2 9 2 12 0v-5M22 9v6"/>',
  baby: '<circle cx="12" cy="9" r="5"/><path d="M10 9h.01M14 9h.01M10.5 11.5q1.5 1 3 0M7 20c1-3 3-4.5 5-4.5s4 1.5 5 4.5"/>',
  scales: '<path d="M12 4v16M7 20h10M5 7h14"/><path d="M5 7l-3 6a3 3 0 0 0 6 0zM19 7l-3 6a3 3 0 0 0 6 0z"/>',
  lotus: '<path d="M12 18c-2-2-3-5-3-8 1 0 2.5 1 3 2.5.5-1.5 2-2.5 3-2.5 0 3-1 6-3 8z"/><path d="M12 18c-3 0-6-1.5-8-4 2 0 4 .5 5.5 1.5M12 18c3 0 6-1.5 8-4-2 0-4 .5-5.5 1.5M4 20h16"/>',
  chart: '<rect x="4" y="4" width="16" height="16"/><path d="M4 4l16 16M20 4L4 20M12 4l8 8-8 8-8-8z"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/><circle cx="15.5" cy="15.5" r="1.6"/>',
};

/** <svg> element for an icon key (markup is fixed, app-owned data — never user input). */
export function icon(key, cls = "eg-ic") {
  const span = h("span", { class: cls, "aria-hidden": "true" });
  span.innerHTML = `<svg viewBox="0 0 24 24" focusable="false">${ICONS[key] || ICONS.chart}</svg>`;
  return span;
}

let langPromise = null;
/** "english" | "hinglish" — the answer language from Settings (cached for the page). */
export function answerLanguage() {
  if (!langPromise) langPromise = api.settings().then((s) => s.settings.llm_language || "english").catch(() => "english");
  return langPromise;
}

/** The single closing question of the answer, in the language shown. */
function closingOf(a, key) {
  const pl = (a && a.plain) || {};
  if (key === "hinglish") return pl.closing_question_hinglish || pl.closing_question || "";
  if (key === "hi" || key === "kn") return ((pl.i18n || {})[key] || {}).closing_question || pl.closing_question || "";
  return pl.closing_question || "";
}

/** The "Ask next" card. items = API ask_next; onPick(item, text) runs it; onOwn(text) asks a typed question. */
export function askNextBlock(items, { onPick, onOwn, lang = null, guided = null } = {}) {
  if (!items || !items.length) return null;
  const grid = h("div", { class: "eg-chips" });
  const SET = { hi: "hindi", kn: "kannada", en: "english" };
  const render = (setting) => {
    if (lang && lang !== "en") setting = SET[lang];
    grid.replaceChildren(...items.map((it) => {
      const text = itemText(it, setting);
      return h("button", { type: "button", class: "eg-chip", onClick: () => onPick && onPick(it, text) },
        icon(it.icon), h("span", null, text));
    }));
  };
  render(answerSettingValue());
  answerArea(grid, lang || answerLang());
  const own = h("input", { type: "text", maxlength: "1000", placeholder: "Or type your own question…", "aria-label": "Your own question" });
  const form = onOwn ? h("form", { class: "eg-own", novalidate: true },
    own, h("button", { type: "submit", class: "btn" }, "Ask")) : null;
  if (form) form.addEventListener("submit", (ev) => { ev.preventDefault(); const t = own.value.trim(); if (t) { own.value = ""; onOwn(t); } });
  // guided reading, part 5 "There is more here": a lead-in and truthful teaser tags, computed lazily
  const L = lang || answerLang();
  const g = guided ? guidedOf(guided.analysis, L) : null;
  const more = g ? g.parts.find((p) => p.key === "more") : null;
  const lead = more ? answerArea(h("p", { class: "gr-lead" }, more.lead), L) : null;
  if (g && guided.cid != null) {
    const key = g.lang;
    api.teasers(guided.cid, { items: items.map((it) => ({ id: it.id, request: it.request })), area: g.area,
                               seed: (guided.analysis.guided || {}).seed || 0 })
      .then((r) => {
        if (r.lead && r.lead[key]) lead.textContent = r.lead[key];
        const tags = (r.tags || {})[key] || {};
        r.items.forEach((x, i) => {
          const chip = grid.children[i];
          const txt = chip && ([...chip.children].find((c) => c.tagName === "SPAN" && !c.classList.contains("eg-ic")) || chip);
          if (chip && x.tag && tags[x.tag]) txt.append(h("span", { class: `eg-tag eg-tag-${x.tag}` }, tags[x.tag]));
        });
      }).catch(() => { /* chips work without tags */ });
  }
  return h("section", { class: "card eg-asknext no-print", "aria-label": "Ask next" },
    more ? answerArea(h("h3", { class: "eg-h" }, more.title), L) : h("h3", { class: "eg-h" }, "Ask next"), lead, grid,
    g ? answerArea(h("p", { class: "gr-close" }, closingOf(guided.analysis, g.lang)), L) : null, form);
}
