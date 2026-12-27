// Languages (batch 3b). Two independent choices, both stored in data/settings.json:
//   * menus language  (ui_language: en | hi | kn)  - every piece of interface chrome;
//   * client answers  (llm_language: english | hinglish | hindi | kannada | auto) - what the client reads.
// The interface strings stay written in English in the view code; the English text is the KEY of the
// dictionaries in js/i18n/hi.js and js/i18n/kn.js (js/i18n/en.js lists every key). A MutationObserver translates
// text nodes, placeholders, titles and aria-labels as they are added to the page, so no view needs a rebuild
// when the language changes. Patterns with {1}, {2} … match text that carries data ("Asked again on {1}").
// A missing key shows the English text - never a blank or a raw key. Areas marked data-i18n="off" (client
// answers, which follow the answer language; the technical working; data tables; charts) are not touched.
import EN from "./i18n/en.js";
import HI from "./i18n/hi.js";
import KN from "./i18n/kn.js";

export const DICTS = { en: EN, hi: HI, kn: KN };
export const UI_LANGS = [["en", "English"], ["hi", "हिन्दी"], ["kn", "ಕನ್ನಡ"]];
export const ANSWER_LANGS = [["english", "English"], ["hinglish", "Hinglish"], ["hindi", "हिन्दी (Hindi)"],
  ["kannada", "ಕನ್ನಡ (Kannada)"], ["auto", "Follow the question's language"]];
const SETTING_TO_CODE = { english: "en", hinglish: "en", hindi: "hi", kannada: "kn", auto: "en" };

let ui = "en";
let answerSetting = "english";
const norm = (s) => String(s).replace(/\s+/g, " ").trim();

// ------------------------------------------------------------------ dictionaries -> exact keys + patterns
const compiled = {};
function compile(lang) {
  if (compiled[lang]) return compiled[lang];
  const exact = new Map(), patterns = [];
  for (const [k, v] of Object.entries(DICTS[lang] || {})) {
    if (!v) continue;
    const key = norm(k);
    if (/\{\d\}/.test(key)) {
      const rx = new RegExp("^" + key.replace(/[.*+?^$()|[\]\\]/g, "\\$&").replace(/\\?\{(\d)\\?\}/g, "(?<p$1>.+?)") + "$", "s");
      patterns.push([rx, v]);
    } else exact.set(key, v);
  }
  // longer (more specific) patterns first
  patterns.sort((a, b) => b[0].source.length - a[0].source.length);
  return (compiled[lang] = { exact, patterns });
}

/** Translate one English UI string into `lang` (undefined when there is no entry). */
export function lookup(text, lang = ui) {
  if (lang === "en") return undefined;
  const key = norm(text);
  if (!key) return undefined;
  const c = compile(lang);
  if (c.exact.has(key)) return c.exact.get(key);
  for (const [rx, v] of c.patterns) {
    const m = rx.exec(key);
    if (m) {
      return v.replace(/\{(\d)\}/g, (_, n) => {
        const val = m.groups[`p${n}`] ?? "";
        return lookup(val, lang) ?? val;                      // a nested label ("Follow-up: Marriage") too
      });
    }
  }
  return undefined;
}

/** t("English text", {1: …}) in the menus language; t.answer for the client-answer language. */
export function t(text, params = null, lang = ui) {
  let out = lookup(text, lang) ?? text;
  if (params) out = out.replace(/\{(\w+)\}/g, (m, k) => (params[k] ?? m));
  return out;
}
export const ta = (text, params = null) => t(text, params, answerLang());

export const uiLang = () => ui;
export const answerSettingValue = () => answerSetting;
/** 'en' | 'hi' | 'kn' - the language the client text is shown in (auto = English outside Ask). */
export const answerLang = () => SETTING_TO_CODE[answerSetting] || "en";

/** An object with its obj.i18n[lang] merged over it (server-side Hindi / Kannada client text). */
export function loc(obj, lang = answerLang()) {
  if (!obj || lang === "en") return obj || {};
  const l = obj.i18n && obj.i18n[lang];
  return l && !l.error ? { ...obj, ...l } : obj;
}
/** An "Ask next" item's text in the answer language. */
export function itemText(it, setting = answerSetting) {
  const code = SETTING_TO_CODE[setting] || "en";
  if (code !== "en" && it.i18n && it.i18n[code]) return it.i18n[code].text;
  return setting === "hinglish" && it.text_hinglish ? it.text_hinglish : it.text;
}

// ------------------------------------------------------------------ DOM translation
const SKIP = "[data-i18n=off],script,style,svg,pre,code,textarea,.tech-body,table.data:not([data-i18n=answer]),.chart,.no-i18n";
const ATTRS = ["placeholder", "title", "aria-label", "alt"];
const origText = new WeakMap();       // text node -> English
const origKids = new WeakMap();       // element (whole-sentence translation) -> original child nodes
const INLINE = new Set(["B", "STRONG", "EM", "I", "SPAN", "SMALL", "BR"]);
const BLOCKS = "p,li,dd,dt,label,small,summary,h1,h2,h3,h4,legend,figcaption,button,th,td,div,span,a,strong";

function skipped(node) {
  const el = node.nodeType === 1 ? node : node.parentElement;
  return !el || !!el.closest(SKIP);
}

/** Language for a node: inside data-i18n="answer" (client text, disclaimers) the answer language, else menus. */
function langFor(node, fallback) {
  const el = node.nodeType === 1 ? node : node.parentElement;
  const a = el && el.closest("[data-i18n=answer],.disclaimer");
  if (!a) return fallback;
  return a.getAttribute("lang") && DICTS[a.getAttribute("lang")] ? a.getAttribute("lang") : answerLang();
}

function setText(node, english, lang) {
  if (!origText.has(node)) origText.set(node, english);
  const tr = lang === "en" ? undefined : lookup(english, lang);
  const raw = node.nodeValue;
  const lead = raw.match(/^\s*/)[0], trail = raw.match(/\s*$/)[0];
  const want = tr === undefined ? english : `${lead}${tr}${trail}`;
  if (tr === undefined) { if (raw !== english) node.nodeValue = english; return; }
  if (raw !== want) node.nodeValue = want;
}

function renderMarked(el, text) {            // "**bold**" in a translation -> <strong>
  el.replaceChildren(...String(text).split(/\*\*/).map((part, i) => {
    if (i % 2) { const b = document.createElement("strong"); b.textContent = part; return b; }
    return document.createTextNode(part);
  }));
}

function wholeElement(el, lang) {
  // a sentence split by inline tags ("Press <b>Analyse</b> to …") is translated as one sentence
  if (origKids.has(el)) {                        // restore before re-translating
    el.replaceChildren(...origKids.get(el));
    origKids.delete(el);
  }
  if (lang === "en" || el.childNodes.length < 2) return false;
  if (![...el.childNodes].every((n) => n.nodeType === 3 || (n.nodeType === 1 && INLINE.has(n.tagName) && !n.children.length))) return false;
  const tr = lookup(el.textContent, lang);
  if (tr === undefined) return false;
  origKids.set(el, [...el.childNodes]);
  renderMarked(el, tr);
  return true;
}

export function translateTree(root, lang = ui) {
  if (!root || skipped(root)) return;
  if (root.nodeType === 3) { setText(root, origText.get(root) ?? root.nodeValue, langFor(root, lang)); return; }
  if (root.nodeType !== 1) return;
  const els = [root, ...root.querySelectorAll("*")];
  for (const el of els) {
    if (skipped(el)) continue;
    for (const a of ATTRS) {
      if (!el.hasAttribute(a) && !el.hasAttribute(`data-i18n-${a}`)) continue;
      const orig = el.getAttribute(`data-i18n-${a}`) ?? el.getAttribute(a);
      if (!el.hasAttribute(`data-i18n-${a}`)) el.setAttribute(`data-i18n-${a}`, orig);
      const tr = lookup(orig, langFor(el, lang));
      el.setAttribute(a, tr ?? orig);
    }
    if (el.matches(BLOCKS) && wholeElement(el, langFor(el, lang))) continue;
  }
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (!/[A-Za-z]/.test(origText.get(n) ?? n.nodeValue) || skipped(n)) continue;
    if (n.parentElement && origKids.has(n.parentElement)) continue;
    setText(n, origText.get(n) ?? n.nodeValue, langFor(n, lang));
  }
}

let observer = null;
function observe() {
  if (observer) return;
  observer = new MutationObserver((muts) => {
    if (ui === "en" && answerLang() === "en" && !document.querySelector("[data-i18n=answer][lang=hi],[data-i18n=answer][lang=kn]")) return;
    for (const m of muts) for (const n of m.addedNodes) translateTree(n);
  });
  observer.observe(document.body, { childList: true, subtree: true });
}

// dialogs built by the browser
const _confirm = window.confirm.bind(window), _alert = window.alert.bind(window);
window.confirm = (msg) => _confirm(lookup(msg) ?? msg);
window.alert = (msg) => _alert(lookup(String(msg)) ?? msg);

/** Switch the menus language now (and translate everything already on screen). */
export function setUiLang(lang) {
  ui = DICTS[lang] ? lang : "en";
  document.documentElement.lang = ui;
  try { localStorage.setItem("kp.uiLang", ui); } catch { /* private mode */ }
  translateTree(document.body, ui);
  document.dispatchEvent(new CustomEvent("kp:langchange", { detail: { ui, answer: answerSetting } }));
}
export function setAnswerSetting(v) {
  answerSetting = v || "english";
  translateTree(document.body, ui);
  document.dispatchEvent(new CustomEvent("kp:langchange", { detail: { ui, answer: answerSetting } }));
}

/** Mark an element as client-answer text in the answer language (fonts follow its lang; menus translation skips it). */
export function answerArea(el, lang = answerLang()) {
  el.setAttribute("data-i18n", "answer");
  el.setAttribute("lang", lang);
  return el;
}

/** Start-up: the cached choice first (no flash of English), then settings.json. */
export async function initI18n(api) {
  let cached = "en";
  try { cached = localStorage.getItem("kp.uiLang") || "en"; } catch { /* ignore */ }
  ui = DICTS[cached] ? cached : "en";
  document.documentElement.lang = ui;
  observe();
  if (ui !== "en") translateTree(document.body, ui);
  try {
    const { settings } = await api.settings();
    answerSetting = settings.llm_language || "english";
    translateTree(document.body, ui);
    if ((settings.ui_language || "en") !== ui) setUiLang(settings.ui_language || "en");
  } catch { /* server unreachable: keep the cached choice */ }
}
