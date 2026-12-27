// Accessible place autocomplete (ARIA combobox) backed by the offline /api/places search.
import { api } from "./api.js";
import { clear, coordsText, debounce, h } from "./util.js";

let uid = 0;

/**
 * placeInput({ label, value, onPick(place) }) -> { root, input }
 * onPick receives {label, lat, lon, tz, ...} when the user selects a suggestion.
 */
export function placeInput({ label = "Place", value = "", onPick, id, required = false, hint }) {
  const n = ++uid;
  const inputId = id || `place-${n}`;
  const listId = `place-list-${n}`;
  const hintId = `place-hint-${n}`;
  let results = [], active = -1, lastQuery = "";

  const input = h("input", {
    id: inputId, type: "text", autocomplete: "off", spellcheck: "false", value,
    role: "combobox", "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": listId,
    "aria-describedby": hintId, required, placeholder: "Type a town or city, e.g. Chennai or Madras",
  });
  const list = h("ul", { id: listId, role: "listbox", class: "ac-list", hidden: true });
  const status = h("span", { class: "sr-only", "aria-live": "polite" });
  const root = h("div", { class: "field ac" },
    h("label", { for: inputId }, label),
    input, list, status,
    h("small", { id: hintId, class: "hint" }, hint || "Offline search (GeoNames). Use ↑ ↓ and Enter to pick. Add “, state” to narrow."));

  const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); active = -1;
                        input.removeAttribute("aria-activedescendant"); };
  const highlight = (i) => {
    active = i;
    [...list.children].forEach((li, k) => li.setAttribute("aria-selected", String(k === i)));
    if (i >= 0 && list.children[i]) {
      input.setAttribute("aria-activedescendant", list.children[i].id);
      list.children[i].scrollIntoView({ block: "nearest" });
    }
  };
  const pick = (i) => {
    const p = results[i];
    if (!p) return;
    input.value = p.label;
    close();
    onPick && onPick(p);
  };

  const search = debounce(async (text) => {
    if (text.trim().length < 2) { close(); return; }
    lastQuery = text;
    let data;
    try { data = await api.places(text); } catch (e) {
      clear(list).append(h("li", { class: "ac-empty" }, e.message));
      list.hidden = false; return;
    }
    if (text !== lastQuery) return;
    results = data.results;
    clear(list);
    if (!results.length) {
      list.append(h("li", { class: "ac-empty" }, "No matching place. You can still type latitude, longitude and time zone below."));
    }
    results.forEach((p, i) => {
      list.append(h("li", {
        id: `${listId}-${i}`, role: "option", "aria-selected": "false", class: "ac-item",
        onMousedown: (ev) => { ev.preventDefault(); pick(i); },
      }, p.saved ? h("span", { class: "ac-saved", title: "Saved in My places (your own coordinates)" }, "My place") : null,
         h("span", { class: "ac-label" }, p.label),
         p.matched ? h("span", { class: "ac-alt" }, ` (${p.matched})`) : null,
         h("span", { class: "ac-meta" }, `${coordsText(p.lat, p.lon)} · ${p.tz}`)));
    });
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
    status.textContent = `${results.length} places found`;
    highlight(results.length ? 0 : -1);
  }, 140);

  input.addEventListener("input", () => search(input.value));
  input.addEventListener("keydown", (ev) => {
    if (list.hidden) { if (ev.key === "ArrowDown") search(input.value); return; }
    if (ev.key === "ArrowDown") { ev.preventDefault(); highlight(Math.min(active + 1, results.length - 1)); }
    else if (ev.key === "ArrowUp") { ev.preventDefault(); highlight(Math.max(active - 1, 0)); }
    else if (ev.key === "Enter") { if (active >= 0) { ev.preventDefault(); pick(active); } }
    else if (ev.key === "Escape") { ev.preventDefault(); close(); }
  });
  input.addEventListener("blur", () => setTimeout(close, 120));
  return { root, input };
}
