// Navagraha strip: the nine planet medallions (original inline SVG) with this chart's sign, KP house
// and star lord under each planet (R = retrograde; never marked on the nodes). Reusable:
//   navagrahaStrip(chart)  -> <section class="navagraha">   (chart = kp.compute_chart payload)
// Collapsible; the collapsed state is remembered in localStorage ("kp.navagrahaCollapsed").
import { h, storageGet, storageSet } from "./util.js";

const KEY = "kp.navagrahaCollapsed";

// face for the Little Stars theme (hidden by CSS elsewhere)
const face = (x, y, c = "#1d3557") => `<g class="face"><circle cx="${x - 3.6}" cy="${y - 1.5}" r="1.7" fill="${c}"/><circle cx="${x + 3.6}" cy="${y - 1.5}" r="1.7" fill="${c}"/><path d="M${x - 4} ${y + 2.5} Q${x} ${y + 6.5} ${x + 4} ${y + 2.5}" stroke="${c}" stroke-width="1.5" fill="none" stroke-linecap="round"/></g>`;
const rays = [0, 45, 90, 135, 180, 225, 270, 315];

/** name -> Sanskrit name, medallion colour, symbol markup, face position (all static constants). */
export const GRAHAS = {
  Sun: { sk: "Surya", pc: "#e8590c", f: [32, 33],
    s: `<g stroke="#c2410c" stroke-width="2.4" stroke-linecap="round">${rays.map((a) => `<line x1="32" y1="14" x2="32" y2="19" transform="rotate(${a} 32 32)"/>`).join("")}</g><circle cx="32" cy="32" r="10" fill="#f97316" stroke="#c2410c" stroke-width="1.5"/><circle class="k" cx="32" cy="32" r="4" fill="#b91c1c" opacity=".55"/>` },
  Moon: { sk: "Chandra", pc: "#b9b19c", f: [24, 32],
    s: `<path d="M38 16 A16 16 0 1 0 38 48 A12.5 12.5 0 1 1 38 16Z" fill="#f6f3ea" stroke="#9c9481" stroke-width="1.5"/><circle class="k" cx="23" cy="24" r="1.5" fill="#cfc8b4"/><circle class="k" cx="21" cy="38" r="2" fill="#cfc8b4"/>` },
  Mars: { sk: "Mangal", pc: "#dc2626", f: [32, 32],
    s: `<path d="M32 13 L45 41 L19 41Z" fill="#dc2626" stroke="#991b1b" stroke-width="1.5" stroke-linejoin="round"/><line class="k" x1="32" y1="41" x2="32" y2="51" stroke="#991b1b" stroke-width="2.5" stroke-linecap="round"/>` },
  Mercury: { sk: "Budh", pc: "#16a34a", f: [32, 37],
    s: `<path d="M32 13 C46 22 46 40 32 51 C18 40 18 22 32 13Z" fill="#22c55e" stroke="#15803d" stroke-width="1.5"/><path class="k" d="M32 18 V47 M32 27 L38 23 M32 35 L26 31" stroke="#15803d" stroke-width="1.3" fill="none" stroke-linecap="round"/>` },
  Jupiter: { sk: "Guru", pc: "#eab308", f: [32, 37],
    s: `<path d="M32 22 C26 18 18 18 14 20 V44 C18 42 26 42 32 46Z" fill="#facc15" stroke="#a16207" stroke-width="1.5" stroke-linejoin="round"/><path d="M32 22 C38 18 46 18 50 20 V44 C46 42 38 42 32 46Z" fill="#fde047" stroke="#a16207" stroke-width="1.5" stroke-linejoin="round"/><path class="k" d="M18 27 H28 M18 32 H27 M36 27 H46 M37 32 H46" stroke="#a16207" stroke-width="1"/>` },
  Venus: { sk: "Shukra", pc: "#ec4899", f: [32, 37],
    s: `<path d="M22 22 L42 22 L49 30 L32 50 L15 30Z" fill="#fdf2f8" stroke="#be185d" stroke-width="1.5" stroke-linejoin="round"/><path class="k" d="M15 30 H49 M22 22 L27 30 L32 50 L37 30 L42 22 M27 30 L32 22 L37 30" fill="none" stroke="#db2777" stroke-width="1"/>` },
  Saturn: { sk: "Shani", pc: "#1e3a8a", f: [32, 32], fc: "#fff",
    s: `<circle cx="32" cy="32" r="11" fill="#1e3a8a" stroke="#172554" stroke-width="1.5"/><ellipse class="k" cx="32" cy="33" rx="21" ry="6" fill="none" stroke="#60a5fa" stroke-width="2.2" transform="rotate(-18 32 33)"/>` },
  Rahu: { sk: "Rahu", pc: "#6b7280", f: [27, 32],
    s: `<circle cx="32" cy="32" r="13" fill="#9ca3af" stroke="#4b5563" stroke-width="1.5"/><path d="M32 19 A13 13 0 0 1 32 45 A9 13 0 0 0 32 19Z" fill="#374151"/><path class="k" d="M15 48 q5 -5 10 0 q5 5 10 0" fill="none" stroke="#4b5563" stroke-width="2" stroke-linecap="round"/>` },
  Ketu: { sk: "Ketu", pc: "#92400e", f: [22, 33],
    s: `<path class="k" d="M24 28 L50 16 M24 32 L52 26 M24 36 L50 38" stroke-width="3" stroke-linecap="round" fill="none" stroke="#b45309"/><path class="k" d="M24 32 L52 26" stroke="#16a34a" stroke-width="2" stroke-linecap="round"/><path class="k" d="M24 36 L50 38" stroke="#7c3aed" stroke-width="2" stroke-linecap="round"/><circle cx="22" cy="32" r="9" fill="#a16207" stroke="#78350f" stroke-width="1.5"/>` },
};
const ORDER = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"];
const NODES = new Set(["Rahu", "Ketu"]);

/** Medallion <svg> element for one planet (markup built only from the constants above). */
export function medallion(name) {
  const g = GRAHAS[name];
  const wrap = document.createElement("span");
  wrap.className = "ng-icon";
  wrap.setAttribute("aria-hidden", "true");
  wrap.innerHTML = `<svg viewBox="0 0 64 64" focusable="false"><circle class="ring2" cx="32" cy="32" r="31"/><circle class="ring" cx="32" cy="32" r="27"/><g class="sym">${g.s}</g>${face(g.f[0], g.f[1], g.fc)}</svg>`;
  return wrap;
}

function collapsed() { return storageGet(KEY, "0") === "1"; }

/** The strip for one chart. Planets missing from the chart are skipped. */
export function navagrahaStrip(chart) {
  const byName = Object.fromEntries((chart.planets || []).map((p) => [p.planet, p]));
  const gridId = `ng-grid-${Math.random().toString(36).slice(2, 8)}`;
  const items = ORDER.filter((n) => byName[n]).map((n) => {
    const p = byName[n];
    const retro = p.retrograde && !NODES.has(n);
    return h("li", { class: "ng-med", style: `--pc:${GRAHAS[n].pc}`,
                     title: `${n}: ${p.sign}, KP house ${p.house}, ${p.nakshatra} pada ${p.pada}; star lord ${p.star_lord}, sub lord ${p.sub_lord}${retro ? "; retrograde" : ""}` },
      medallion(n),
      h("span", { class: "ng-nm" }, n, retro ? h("abbr", { class: "ng-r", title: "Retrograde" }, "R") : null),
      h("span", { class: "ng-sk" }, GRAHAS[n].sk),
      h("span", { class: "ng-data" },
        h("span", { class: "ng-sign" }, p.sign),
        h("span", { class: "ng-house" }, `House ${p.house}`),
        h("span", { class: "ng-star" }, `Star: ${p.star_lord}`)));
  });
  const grid = h("ul", { class: "ng-grid", id: gridId }, items);
  const caret = h("span", { class: "ng-caret", "aria-hidden": "true" });
  const btn = h("button", { type: "button", class: "ng-toggle", "aria-controls": gridId },
    caret, h("span", { class: "ng-title" }, "The nine planets"),
    h("span", { class: "ng-sub" }, "Navagraha · sign, house, star lord"));
  const root = h("section", { class: "navagraha no-print", "aria-label": "Navagraha: the nine planets in this chart" },
    h("h2", { class: "ng-head" }, btn), grid);
  function set(c) {
    grid.hidden = c;
    root.classList.toggle("is-collapsed", c);
    btn.setAttribute("aria-expanded", String(!c));
    caret.textContent = c ? "▸" : "▾";
  }
  btn.addEventListener("click", () => { const c = !grid.hidden; set(c); storageSet(KEY, c ? "1" : "0"); });
  set(collapsed());
  return root;
}
