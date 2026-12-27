// Small DOM + formatting helpers. User data is always inserted as text nodes, never as HTML.

const SVG_NS = "http://www.w3.org/2000/svg";

function append(node, kids) {
  for (const k of kids.flat(Infinity)) {
    if (k === null || k === undefined || k === false) continue;
    node.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
  return node;
}

function setProps(node, props, svg) {
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === "class") node.setAttribute("class", v);
    else if (k === "dataset") Object.assign(node.dataset, v);
    else if (!svg && k in node && typeof v !== "string") node[k] = v;   // value, checked, disabled ...
    else node.setAttribute(k, v === true ? "" : String(v));
  }
}

/** HTML element: h("div", {class: "x", onClick: fn}, "text", child) */
export function h(tag, props, ...kids) {
  const node = document.createElement(tag);
  setProps(node, props, false);
  return append(node, kids);
}

/** SVG element */
export function s(tag, props, ...kids) {
  const node = document.createElementNS(SVG_NS, tag);
  setProps(node, props, true);
  return append(node, kids);
}

export function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); return node; }

export const PLANETS = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"];
export const ABBR = { Sun: "Su", Moon: "Mo", Mars: "Ma", Mercury: "Me", Jupiter: "Ju", Venus: "Ve",
                      Saturn: "Sa", Rahu: "Ra", Ketu: "Ke", Fortuna: "Fo" };
export const SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio",
                      "Sagittarius", "Capricorn", "Aquarius", "Pisces"];
export const SIGN_ABBR = ["Ar", "Ta", "Ge", "Cn", "Le", "Vi", "Li", "Sc", "Sg", "Cp", "Aq", "Pi"];
export const ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];

export const ab = (name) => ABBR[name] || name;
export const abList = (xs) => (xs && xs.length ? xs.map(ab).join(" ") : "–");

/** Sign index 0..11 of a sidereal longitude. */
export const signOf = (lon) => Math.floor((((lon % 360) + 360) % 360) / 30);

/** Degree within sign as  12°34′  (truncated, like the engine's printed values). */
export function degMin(lon) {
  const x = (((lon % 360) + 360) % 360) % 30;
  const d = Math.floor(x);
  const m = Math.floor((x - d) * 60 + 1e-9);
  return `${d}°${String(m).padStart(2, "0")}′`;
}

/** "184:45:08" -> "184°45′08″" */
export function prettyDms(str) {
  const p = String(str).split(":");
  return p.length === 3 ? `${p[0]}°${p[1]}′${p[2]}″` : String(str);
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** ISO string with offset -> "15 Jun 1985" (+ " 14:30" / ":05") in the ISO string's own zone. */
export function fmtIso(iso, { time = false, seconds = false } = {}) {
  const m = /^(-?\d{4,})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}):(\d{2}))?/.exec(String(iso || ""));
  if (!m) return String(iso || "");
  let out = `${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}`;
  if (time && m[4]) out += ` ${m[4]}:${m[5]}${seconds ? ":" + m[6] : ""}`;
  return out;
}

export function fmtDate(isoDate) { return fmtIso(isoDate); }

export function isNow(period, nowMs = Date.now()) {
  return Date.parse(period.start) <= nowMs && nowMs < Date.parse(period.end);
}

export function debounce(fn, ms) {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

export function storageGet(key, fallback = null) {
  try { const v = localStorage.getItem(key); return v === null ? fallback : v; } catch { return fallback; }
}
export function storageSet(key, value) {
  try { localStorage.setItem(key, value); } catch { /* private mode etc. */ }
}

// ------------------------------------------------------------------ coordinates (mirror of app/coords.py)
const HEMI = { lat: ["N", "S"], lon: ["E", "W"] };
const COORD_LIMIT = { lat: 90, lon: 180 };

/** Decimal degrees from "13.0833", "-13.0833", "13°05' N", "13 05 30 N", "13:05:30 S", "N13°05'30\"", "13N05",
 *  "77E35", "-77 35" (negative = S / W). Throws Error with a readable message. */
export function parseCoord(text, kind) {
  const what = kind === "lat" ? "latitude" : "longitude";
  const s = String(text ?? "").trim().toUpperCase();
  if (!s) throw new Error(`Enter the ${what}.`);
  const letters = s.match(/[A-Z]/g) || [];
  const hemis = letters.filter((c) => "NSEW".includes(c));
  const usage = `Cannot read the ${what} “${text}”: use e.g. 13°05′ N, 13 05 30 N or 13.0833.`;
  if (letters.some((c) => !"NSEW".includes(c)) || hemis.length > 1) throw new Error(usage);
  const hemi = hemis[0] || null;
  const [pos, neg] = HEMI[kind];
  if (hemi && hemi !== pos && hemi !== neg) throw new Error(`${hemi} is not a ${what} direction (use ${pos}/${neg}).`);
  const negSign = s.startsWith("-");
  if (negSign && hemi) throw new Error("Give either a minus sign or a direction letter, not both.");
  const parts = s.replace(/[NSEW°º'′’"″”:]/g, " ").replace(/[-+]/g, " ").split(/\s+/).filter(Boolean);
  if (parts.length < 1 || parts.length > 3 || !parts.every((p) => /^\d+(\.\d+)?$/.test(p))) throw new Error(usage);
  const n = parts.map(Number);
  if (n.length > 1 && !Number.isInteger(n[0])) throw new Error("Degrees must be whole when minutes are given.");
  if (n.length > 2 && !Number.isInteger(n[1])) throw new Error("Minutes must be whole when seconds are given.");
  const [d, m = 0, sec = 0] = n;
  if (m >= 60 || sec >= 60) throw new Error("Minutes and seconds must be below 60.");
  let v = d + m / 60 + sec / 3600;
  if (v > COORD_LIMIT[kind]) throw new Error(`The ${what} is out of range.`);
  if (negSign || hemi === neg) v = -v;
  return v;
}

/** "13°05′30″ N"; seconds: undefined = only when not zero, false = rounded to the arc-minute.
 *  Rounds whole seconds first, so 59.9995″ carries into the next minute. */
export function formatDMS(value, kind, { seconds } = {}) {
  const [pos, neg] = HEMI[kind];
  const hemi = value < 0 ? neg : pos;
  const a = Math.abs(Number(value));
  const two = (x) => String(x).padStart(2, "0");
  if (seconds === false) {
    const t = Math.round(a * 60);
    return `${Math.floor(t / 60)}°${two(t % 60)}′ ${hemi}`;
  }
  const t = Math.round(a * 3600);
  const d = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), s = t % 60;
  return (seconds === undefined && s === 0) ? `${d}°${two(m)}′ ${hemi}` : `${d}°${two(m)}′${two(s)}″ ${hemi}`;
}

/** "25°27′ N, 81°50′ E" */
export const coordsText = (lat, lon) => `${formatDMS(lat, "lat")}, ${formatDMS(lon, "lon")}`;

/** Status / error / empty message box. */
export function notice(kind, ...kids) {
  return h("div", { class: `notice notice-${kind}`, role: kind === "error" ? "alert" : "status" }, ...kids);
}

export function spinner(text = "Loading…") {
  return h("div", { class: "loading", role: "status" }, h("span", { class: "spin", "aria-hidden": "true" }), text);
}
