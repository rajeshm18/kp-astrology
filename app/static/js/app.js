// Hash router + app shell.
import { clear, h, notice, storageGet, storageSet } from "./util.js";
import { clientList, clientForm } from "./views/clients.js";
import { chartView } from "./views/chart.js";
import { settingsView } from "./views/settings.js";
import { quickHoraryView } from "./views/horary.js";
import { transitsView } from "./views/transits.js";
import { aboutView } from "./views/about.js";
import { initTheme, initThemePicker, toggleDark } from "./theme.js";
import { api } from "./api.js";
import { guest } from "./site.js";
import { ANSWER_LANGS, UI_LANGS, initI18n, setAnswerSetting, setUiLang, uiLang, answerSettingValue } from "./i18n.js";

const main = document.getElementById("view");

const routes = [
  [/^#?\/?$/, () => clientList()],
  [/^#\/clients\/?$/, () => clientList()],
  [/^#\/clients\/new$/, () => clientForm(null)],
  [/^#\/clients\/(\d+)\/edit$/, (m) => clientForm(Number(m[1]))],
  [/^#\/clients\/(\d+)$/, (m) => chartView(Number(m[1]))],
  [/^#\/horary$/, () => quickHoraryView()],
  [/^#\/transits$/, () => transitsView()],
  [/^#\/settings$/, () => settingsView()],
  [/^#\/about$/, () => aboutView()],
];

let renderToken = 0;

/** Running header of the browser's Print (inside the top page margin): the client's name on a chart page. */
export function setPrintHeader(text) {
  let st = document.getElementById("print-header");
  if (!st) { st = document.createElement("style"); st.id = "print-header"; document.head.append(st); }
  const safe = String(text || "").replace(/[\\"]/g, "").replace(/[\r\n]+/g, " ").slice(0, 80);
  st.textContent = safe ? `@page { @top-left { content: "KP Astrology \u2014 ${safe}"; } }` : "";
}
window.kpSetPrintHeader = setPrintHeader;

async function render() {
  const hash = location.hash || "#/";
  setPrintHeader("");
  const token = ++renderToken;
  for (const a of document.querySelectorAll(".nav a")) {
    const target = a.getAttribute("href");
    const active = target === "#/" ? /^#\/(clients.*)?$/.test(hash) || hash === "#/" : hash.startsWith(target);
    a.classList.toggle("active", active);
    if (active) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  for (const [re, view] of routes) {
    const m = re.exec(hash);
    if (!m) continue;
    try {
      const node = await view(m);
      if (token !== renderToken) return;           // a newer navigation happened meanwhile
      clear(main).append(node);
    } catch (e) {
      if (token !== renderToken) return;
      clear(main).append(notice("error", e.message || String(e)));
    }
    main.focus({ preventScroll: true });
    window.scrollTo(0, 0);
    return;
  }
  clear(main).append(notice("info", "Page not found. ", h("a", { href: "#/" }, "Back to clients")));
}

// ------------------------------------------------------------------ languages (batch 3b, see js/i18n.js)
let langSave = Promise.resolve();
function saveLang(patch) {        // one save at a time, so two quick changes cannot overwrite each other
  langSave = langSave.then(async () => {
    try { const { settings } = await api.settings(); await api.saveSettings({ ...settings, ...patch }); } catch { /* kept on screen */ }
  });
  return langSave;
}
function langPickers() {
  const ui = document.getElementById("ui-lang"), ans = document.getElementById("answer-lang");
  if (!ui || !ans) return;
  ui.replaceChildren(...UI_LANGS.map(([v, n]) => Object.assign(document.createElement("option"), { value: v, textContent: n })));
  ans.replaceChildren(...ANSWER_LANGS.map(([v, n]) => Object.assign(document.createElement("option"), { value: v, textContent: n })));
  const sync = () => { ui.value = uiLang(); ans.value = answerSettingValue(); };
  ui.addEventListener("change", () => { setUiLang(ui.value); saveLang({ ui_language: ui.value }); });
  ans.addEventListener("change", () => { setAnswerSetting(ans.value); saveLang({ llm_language: ans.value }); render(); });
  document.addEventListener("kp:langchange", sync);
  sync();
}

// ------------------------------------------------------------------ theme (see js/theme.js)
document.getElementById("theme-toggle").addEventListener("click", toggleDark);
initThemePicker(document.getElementById("theme-select"));
initTheme();

if (guest) {
  main.before(h("p", { class: "guest-note no-print", role: "note" },
    `Guest version: no sign-up. What you enter is kept on this website’s server and deleted after ${guest.hours} hours without use. ` +
    "Typed questions are sent to a cloud AI service, so leave names and private details out of them."));
  document.querySelector(".footer").textContent = "KP Astrology · Place data © GeoNames (www.geonames.org), CC BY 4.0 · Swiss Ephemeris · ";
  document.querySelector(".footer").append(h("a", { href: "https://github.com/rajeshm18/kp-astrology", rel: "noopener noreferrer" }, "Source code (AGPL)"));
}

window.addEventListener("hashchange", render);
initI18n(api).then(() => { langPickers(); render(); });
langPickers();
render();
