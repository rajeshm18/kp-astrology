// "Your reading so far" (life-areas tracker) and the Ask opener ("What is on your mind today?"). Data and wording
// from GET /api/clients/{id}/explore (kp_rules/guided.py, tables kp_rules/i18n/guided_*.py), in the answer language.
import { api } from "../api.js";
import { h } from "../util.js";
import { answerArea, answerLang, answerSettingValue, itemText } from "../i18n.js";
import { icon } from "./asknext.js";

const AREA_ICON = { health: "pulse", money: "coins", home: "home", children: "book", marriage: "rings", career: "briefcase",
                    gains: "up", travel: "plane", family: "heart", spirit: "lotus" };
const key = () => { const l = answerLang(); return l === "en" ? (answerSettingValue() === "hinglish" ? "hinglish" : "en") : l; };

/** Tracker card. onAsk(text, request) runs a starter question. compact = one line (Today card). */
export function trackerBlock(cid, onAsk, { compact = false } = {}) {
  const box = answerArea(h("section", { class: `card gr-track${compact ? " compact" : ""} no-print` }));
  api.explore(cid).then((d) => {
    const t = d.i18n[key()] || d.i18n.en;
    const tiles = h("ol", { class: "gr-areas", "aria-label": t.title }, d.areas.map((a) =>
      h("li", { class: `gr-area${a.explored ? " done" : ""}`, title: t.names[a.id] }, icon(AREA_ICON[a.id] || "chart"),
        compact ? null : h("span", null, t.names[a.id]))));
    const nxt = d.areas.find((a) => a.id === d.next);
    const go = nxt ? h("button", { type: "button", class: "btn btn-small", onClick: () => {
      const s = nxt.starters[0]; onAsk(itemText(s), s.request); } }, t.start) : null;
    box.replaceChildren(h("h3", { class: "eg-h" }, t.title), tiles,
      h("p", { class: "small" }, t.count, " ", h("span", { class: "gr-next" }, t.next), " ", go));
  }).catch(() => box.remove());
  return box;
}

/** Ask opener: a greeting and eight topic tiles; a tile opens six ready starter questions. */
export function openerBlock(cid, onAsk) {
  const box = answerArea(h("section", { class: "card gr-opener no-print" }));
  api.explore(cid).then((d) => {
    const t = d.i18n[key()] || d.i18n.en;
    const starters = h("div", { class: "eg-chips gr-starters" });
    const tiles = h("div", { class: "gr-tiles" }, d.opener.map((id) => {
      const area = d.areas.find((a) => a.id === id);
      return h("button", { type: "button", class: "gr-tile", onClick: () => {
        starters.replaceChildren(...area.starters.map((s) => h("button", { type: "button", class: "eg-chip",
          onClick: () => onAsk(itemText(s), s.request) }, icon(s.icon), h("span", null, itemText(s)))));
      } }, icon(AREA_ICON[id] || "chart"), h("span", null, t.names[id]));
    }));
    box.replaceChildren(h("h3", { class: "eg-h gr-hello" }, t.opener), tiles, starters);
  }).catch(() => box.remove());
  return box;
}
