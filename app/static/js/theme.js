// Visual themes: registry, hero illustrations (original inline SVG), apply / persist.
// The chosen theme is stored in data/settings.json (key "theme") and mirrored in localStorage
// ("kp.uiTheme") so js/theme-init.js can apply it before first paint. Classic Slate keeps the
// light/dark toggle ("kp.theme"); every other theme has one fixed scheme.
import { api } from "./api.js";
import { storageGet, storageSet } from "./util.js";

export const THEMES = [
  { id: "classic", name: "Classic Slate", aud: "The everyday look · plain and calm", sw: ["#f6f5f2", "#34588a", "#1e2328"] },
  { id: "temple", name: "Navagraha Temple", aud: "Traditional families · warm and festive", sw: ["#f8b24a", "#b5340e", "#c8901a"] },
  { id: "cosmic", name: "Cosmic Night", aud: "Young adults · dreamy, glowing night sky", sw: ["#1b1250", "#7b5cff", "#f2c14e"] },
  { id: "royal", name: "Royal Heritage", aud: "Mature, traditional clients · manuscript", sw: ["#efe3c8", "#6e1423", "#a8802a"] },
  { id: "rose", name: "Rose Dawn", aud: "Women clients · soft and reassuring", sw: ["#f6cdd6", "#b76e79", "#8e3b62"] },
  { id: "stars", name: "Little Stars", aud: "Children and parents · playful and friendly", sw: ["#8fd0ff", "#ffd23f", "#d63d4a"] },
  { id: "sandal", name: "Sandal & Jade", aud: "Wellness-minded clients · calm and natural", sw: ["#e9dcc4", "#1d6b58", "#b8973f"] },
];
export const THEME_IDS = THEMES.map((t) => t.id);
export const themeInfo = (id) => THEMES.find((t) => t.id === id) || THEMES[0];

let current = "classic";
export const currentTheme = () => current;

/** Apply a theme to <html data-theme> (no saving). Fires "kp:themechange" on document. */
export function applyTheme(id) {
  current = THEME_IDS.includes(id) ? id : "classic";
  const root = document.documentElement;
  const dark = storageGet("kp.theme", "light") === "dark";
  root.dataset.theme = current === "classic" ? (dark ? "dark" : "light") : current;
  storageSet("kp.uiTheme", current);
  const btn = document.getElementById("theme-toggle");
  if (btn) {
    btn.hidden = current !== "classic";             // other themes have one fixed scheme
    btn.setAttribute("aria-pressed", String(current === "classic" && dark));
    btn.textContent = current === "classic" && dark ? "Light mode" : "Dark mode";
  }
  document.dispatchEvent(new CustomEvent("kp:themechange", { detail: { theme: current } }));
}

/** Classic Slate only: flip light/dark. */
export function toggleDark() {
  if (current !== "classic") return;
  storageSet("kp.theme", storageGet("kp.theme", "light") === "dark" ? "light" : "dark");
  applyTheme("classic");
}

/** Apply now and save to settings.json (key "theme"); resolves to true when saved. */
export async function setTheme(id) {
  applyTheme(id);
  try {
    const { settings } = await api.settings();
    if (settings.theme === current) return true;
    await api.saveSettings({ ...settings, theme: current });
    return true;
  } catch (e) {
    return false;
  }
}

/** Start-up: the localStorage mirror was applied before paint; settings.json is the source of truth. */
export async function initTheme() {
  applyTheme(storageGet("kp.uiTheme", "classic"));
  try {
    const { settings } = await api.settings();
    if (settings.theme && settings.theme !== current) applyTheme(settings.theme);
  } catch { /* server unreachable: keep the local choice */ }
}

// ------------------------------------------------------------------ pickers
function paintSwatch(box, id) {
  if (!box) return;
  const sw = themeInfo(id).sw;
  [...box.children].forEach((i, k) => { i.style.background = sw[k] || "transparent"; });
}

/** Top-bar dropdown (name + small swatch next to it). */
export function initThemePicker(select) {
  if (!select) return;
  for (const t of THEMES) {
    const o = document.createElement("option");
    o.value = t.id; o.textContent = t.name;
    select.append(o);
  }
  const swatch = select.parentElement && select.parentElement.querySelector(".theme-swatch");
  const sync = () => { select.value = current; paintSwatch(swatch, current); };
  select.addEventListener("change", () => setTheme(select.value));
  document.addEventListener("kp:themechange", sync);
  sync();
}

/** Visual picker for Settings -> Display: a radio group of cards (swatch, thumbnail, name, for whom).
 *  Choosing a card applies the theme at once and saves it. `onSaved(ok)` reports the save. */
export function themeCards(onSaved) {
  const group = document.createElement("div");
  group.className = "theme-cards";
  group.setAttribute("role", "radiogroup");
  group.setAttribute("aria-label", "Theme");
  const cards = THEMES.map((t) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "theme-card";
    b.dataset.tid = t.id;
    b.setAttribute("role", "radio");
    b.innerHTML = `<span class="tc-thumb tc-${t.id}" aria-hidden="true">${heroArtSvg(t.id, `tc-${t.id}`)}</span>`
      + `<span class="tc-body"><span class="tc-sw" aria-hidden="true">${t.sw.map((c) => `<i style="background:${c}"></i>`).join("")}</span>`
      + `<span class="tc-name"></span><span class="tc-aud"></span></span>`;
    b.querySelector(".tc-name").textContent = t.name;
    b.querySelector(".tc-aud").textContent = t.aud;
    b.addEventListener("click", async () => { const ok = await setTheme(t.id); if (onSaved) onSaved(ok, t); });
    b.addEventListener("keydown", (ev) => {
      const i = THEME_IDS.indexOf(t.id);
      let j = null;
      if (ev.key === "ArrowRight" || ev.key === "ArrowDown") j = (i + 1) % THEMES.length;
      else if (ev.key === "ArrowLeft" || ev.key === "ArrowUp") j = (i - 1 + THEMES.length) % THEMES.length;
      if (j !== null) { ev.preventDefault(); cards[j].click(); cards[j].focus(); }
    });
    group.append(b);
    return b;
  });
  const sync = () => cards.forEach((b) => {
    const on = b.dataset.tid === current;
    b.setAttribute("aria-checked", String(on));
    b.tabIndex = on ? 0 : -1;
  });
  const onChange = () => { if (!group.isConnected && group.dataset.mounted) { document.removeEventListener("kp:themechange", onChange); return; } group.dataset.mounted = "1"; sync(); };
  document.addEventListener("kp:themechange", onChange);
  sync();
  return group;
}

// ------------------------------------------------------------------ hero illustrations
const V = 'viewBox="0 0 400 180" preserveAspectRatio="xMaxYMid slice" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false"';
const range = (n) => Array.from({ length: n }, (_, i) => i);

/** Static SVG markup for a theme's hero art ("" for Classic). sfx keeps gradient ids unique. */
export function heroArtSvg(id, sfx = "h") {
  switch (id) {
    case "temple": {   // torana arch, bells, diya, kolam dots
      const dots = range(9).map((i) => `<circle cx="${200 + i * 22}" cy="168" r="2.4" fill="#8c2a0a" opacity=".7"/>`).join("");
      const bells = range(7).map((i) => { const x = 230 + i * 22;
        return `<line x1="${x}" y1="52" x2="${x}" y2="66" stroke="#7a2a06" stroke-width="1.2"/><path d="M${x - 5} 72 Q${x} 60 ${x + 5} 72Z" fill="#c8901a" stroke="#7a2a06" stroke-width=".8"/>`; }).join("");
      return `<svg ${V}><g fill="#9e2b0a" opacity=".92"><rect x="208" y="40" width="18" height="140" rx="2"/><rect x="374" y="40" width="18" height="140" rx="2"/>
        <rect x="202" y="168" width="30" height="12"/><rect x="368" y="168" width="30" height="12"/>
        <path d="M196 44 Q300 -14 404 44 L404 54 Q300 0 196 54Z"/><path d="M200 30 l6 -12 l6 12z M388 30 l6 -12 l6 12z"/></g>
        <path d="M226 52 Q300 6 374 52" fill="none" stroke="#c8901a" stroke-width="3"/>
        <path d="M226 52 q9 9 18 0 q9 9 18 0 q9 9 18 0 q9 9 18 0 q9 9 18 0 q9 9 18 0 q9 9 18 0 q9 9 18 0" fill="none" stroke="#c8901a" stroke-width="2"/>
        ${bells}<g transform="translate(300,140)"><path d="M-30 0 Q0 26 30 0 Z" fill="#8c2a0a"/><path d="M-30 0 Q0 8 30 0" fill="none" stroke="#c8901a" stroke-width="2"/>
        <path d="M0 -4 C-9 -16 -3 -30 0 -38 C3 -30 9 -16 0 -4Z" fill="#ffd23f" stroke="#e46a12" stroke-width="1.5"/>
        <path d="M0 -8 C-3 -14 -1 -21 0 -25 C1 -21 3 -14 0 -8Z" fill="#fff6c8"/></g>${dots}</svg>`;
    }
    case "cosmic": {   // planets, starfield, constellation, crescent
      const pts = [[230, 40], [262, 70], [300, 52], [338, 88], [372, 60], [352, 130], [300, 120]];
      const lines = pts.slice(1).map((p, i) => `<line x1="${pts[i][0]}" y1="${pts[i][1]}" x2="${p[0]}" y2="${p[1]}"/>`).join("");
      const st = pts.map((p) => `<circle cx="${p[0]}" cy="${p[1]}" r="2.6" fill="#fff"/>`).join("");
      const field = [[120, 30], [150, 80], [96, 140], [210, 160], [250, 20], [390, 100], [160, 20], [60, 60], [385, 160], [280, 160]]
        .map(([x, y], i) => `<circle cx="${x}" cy="${y}" r="${i % 3 ? 1 : 1.5}" fill="#fff" opacity=".8"/>`).join("");
      return `<svg ${V}><defs><radialGradient id="g3a${sfx}"><stop offset="0" stop-color="#ffe7a3"/><stop offset=".55" stop-color="#f2c14e" stop-opacity=".6"/><stop offset="1" stop-color="#f2c14e" stop-opacity="0"/></radialGradient>
        <radialGradient id="g3b${sfx}"><stop offset="0" stop-color="#c9b8ff"/><stop offset=".5" stop-color="#7b5cff" stop-opacity=".55"/><stop offset="1" stop-color="#7b5cff" stop-opacity="0"/></radialGradient></defs>
        ${field}<circle cx="190" cy="120" r="46" fill="url(#g3b${sfx})"/><circle cx="190" cy="120" r="14" fill="#9d86ff"/>
        <circle cx="335" cy="35" r="34" fill="url(#g3a${sfx})"/><circle cx="335" cy="35" r="10" fill="#ffe08a"/>
        <ellipse cx="190" cy="120" rx="30" ry="7" fill="none" stroke="#e2d9ff" stroke-width="1.2" opacity=".8"/>
        <g stroke="#d9d1ff" stroke-width="1" opacity=".7">${lines}</g>${st}
        <path d="M270 150 a14 14 0 1 0 12 -22 a11 11 0 1 1 -12 22z" fill="#f4f1e8" opacity=".9"/></svg>`;
    }
    case "royal": {    // palm-leaf manuscript + sun seal
      const leaves = range(3).map((i) => `<g transform="translate(${215 + i * 10},${30 + i * 46})"><rect width="170" height="30" rx="15" fill="#e9d29a" stroke="#a8802a"/><circle cx="40" cy="15" r="3" fill="#5a0f1c"/><circle cx="130" cy="15" r="3" fill="#5a0f1c"/><g stroke="#7a5418" stroke-width="1" opacity=".75"><line x1="52" y1="10" x2="118" y2="10"/><line x1="52" y1="15" x2="110" y2="15"/><line x1="52" y1="20" x2="114" y2="20"/></g></g>`).join("");
      const rays = range(16).map((i) => `<line x1="0" y1="-24" x2="0" y2="-32" transform="rotate(${i * 22.5})"/>`).join("");
      return `<svg ${V}>${leaves}<g transform="translate(212,92)"><circle r="38" fill="#5a0f1c" stroke="#c9a24f" stroke-width="2"/><circle r="33" fill="none" stroke="#c9a24f" stroke-width=".8"/><circle r="16" fill="#c9a24f"/><circle r="11" fill="none" stroke="#5a0f1c" stroke-width="1"/><g stroke="#c9a24f" stroke-width="2">${rays}</g></g></svg>`;
    }
    case "rose": {     // moon phases + lotus
      const ph = [0, .35, .7, 1, .7, .35, 0];
      const m = ph.map((p, i) => { const x = 200 + i * 30, y = 34;
        let out = `<circle cx="${x}" cy="${y}" r="10" fill="#fff" stroke="#b76e79" stroke-width="1.2"/>`;
        if (p < 1) out += p === 0 ? `<circle cx="${x}" cy="${y}" r="10" fill="#b76e79" opacity=".55"/>`
          : `<path d="M${x} ${y - 10} a10 10 0 0 ${i < 3 ? 0 : 1} 0 20 a${10 * (1 - p)} 10 0 0 ${i < 3 ? 1 : 0} 0 -20z" fill="#b76e79" opacity=".55"/>`;
        return out; }).join("");
      const petal = (r, c, s) => `<path d="M0 0 C-14 -20 -10 -46 0 -60 C10 -46 14 -20 0 0Z" transform="rotate(${r}) scale(${s})" fill="${c}" stroke="#8e3b62" stroke-width=".8"/>`;
      return `<svg ${V}>${m}<g transform="translate(290,165)">${petal(-60, "#f3c0cc", .8)}${petal(60, "#f3c0cc", .8)}${petal(-30, "#eea6b8", .95)}${petal(30, "#eea6b8", .95)}${petal(0, "#e48aa3", 1)}<path d="M-70 0 Q0 12 70 0" stroke="#b76e79" stroke-width="2" fill="none"/></g></svg>`;
    }
    case "stars":      // smiling sun, clouds, rocket
      return `<svg ${V}><g fill="#fff"><ellipse cx="230" cy="140" rx="34" ry="16"/><ellipse cx="255" cy="130" rx="24" ry="18"/><ellipse cx="370" cy="40" rx="30" ry="13"/><ellipse cx="350" cy="34" rx="18" ry="13"/></g>
        <g transform="translate(225,55)"><circle r="24" fill="#ffd23f" stroke="#f2a705" stroke-width="2"/><g stroke="#f2a705" stroke-width="3" stroke-linecap="round">${range(8).map((i) => `<line x1="0" y1="-30" x2="0" y2="-38" transform="rotate(${i * 45})"/>`).join("")}</g>
        <circle cx="-8" cy="-4" r="3" fill="#1d3557"/><circle cx="8" cy="-4" r="3" fill="#1d3557"/><path d="M-9 6 Q0 15 9 6" stroke="#1d3557" stroke-width="2.5" fill="none" stroke-linecap="round"/><circle cx="-14" cy="5" r="3.5" fill="#ff9aa2" opacity=".7"/><circle cx="14" cy="5" r="3.5" fill="#ff9aa2" opacity=".7"/></g>
        <g transform="translate(320,110) rotate(35)"><path d="M0 -50 C16 -32 16 10 12 22 L-12 22 C-16 10 -16 -32 0 -50Z" fill="#fff" stroke="#1d3557" stroke-width="2.5"/>
        <circle cy="-14" r="8" fill="#8fd0ff" stroke="#1d3557" stroke-width="2.5"/><path d="M-12 8 L-24 28 L-12 22Z M12 8 L24 28 L12 22Z" fill="#d63d4a" stroke="#1d3557" stroke-width="2"/>
        <path d="M-7 24 Q0 50 7 24Z" fill="#ffb627"/><path d="M-3 24 Q0 38 3 24Z" fill="#fff3a0"/></g>
        <g fill="#ffd23f"><path d="M380 120 l3 7 7 1 -5 5 1 7 -6 -3 -6 3 1 -7 -5 -5 7 -1z"/><path d="M280 30 l2 5 5 .5 -4 3.5 1 5 -4 -2.5 -4 2.5 1 -5 -4 -3.5 5 -.5z"/></g></svg>`;
    case "sandal": {   // mandala + leaves
      const petals = range(12).map((i) => `<path d="M0 -16 C8 -30 8 -44 0 -58 C-8 -44 -8 -30 0 -16Z" transform="rotate(${i * 30})"/>`).join("");
      const inner = range(8).map((i) => `<circle cx="0" cy="-22" r="5" transform="rotate(${i * 45})"/>`).join("");
      return `<svg ${V}><g transform="translate(305,92)" fill="none" stroke="#1d6b58" stroke-width="1.1" opacity=".55">${petals}<circle r="64"/><circle r="70" stroke-dasharray="2 4"/>${inner}<circle r="10"/></g>
        <g transform="translate(222,128) rotate(-25)"><path d="M0 0 C18 -30 52 -34 70 -20 C52 -6 18 -2 0 0Z" fill="#1d6b58" opacity=".85"/><path d="M0 0 C24 -14 46 -18 70 -20" stroke="#e3efe8" stroke-width="1" fill="none"/></g>
        <g transform="translate(236,150) rotate(-60)"><path d="M0 0 C14 -22 40 -26 54 -16 C40 -4 14 -2 0 0Z" fill="#b8973f" opacity=".75"/></g></svg>`;
    }
    case "classic":    // settings thumbnail only (the Classic hero has no illustration)
      return `<svg ${V}><g fill="none" stroke="#c9d3e0" stroke-width="1.2"><circle cx="300" cy="90" r="70"/><circle cx="300" cy="90" r="45"/><path d="M300 20 L370 90 L300 160 L230 90Z"/></g><circle cx="300" cy="90" r="6" fill="#34588a" opacity=".5"/></svg>`;
    default: return "";
  }
}

/** All hero illustrations in one element; CSS shows the one matching the active theme
 *  (so a theme switch needs no re-render). Markup is static, built only from constants above. */
export function heroArtAll() {
  const el = document.createElement("div");
  el.className = "hero-art no-print";
  el.setAttribute("aria-hidden", "true");
  el.innerHTML = THEMES.filter((t) => t.id !== "classic")
    .map((t) => `<div class="hero-art-${t.id}">${heroArtSvg(t.id, `hero-${t.id}`)}</div>`).join("");
  return el;
}
