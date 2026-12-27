// Share card: a 1080×1350 PNG of one answer, drawn on a <canvas> in this browser (no library, no
// upload). Colours are read from the active theme's CSS tokens, fonts from --font / --font-heading
// (system fonts). Content: the astrologer's header (Settings → PDF report header), the client's first
// name (optional), the question, the everyday verdict, the most promising time, a short extract of
// "What this means for you", a small theme motif, the date of reading and the disclaimer.
import { api } from "../api.js";
import { currentTheme } from "../theme.js";
import { clear, fmtIso, h, notice } from "../util.js";
import { answerLang, loc, t as tr } from "../i18n.js";

const MONTHS_L = { hi: ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
  kn: ["ಜನವರಿ", "ಫೆಬ್ರವರಿ", "ಮಾರ್ಚ್", "ಏಪ್ರಿಲ್", "ಮೇ", "ಜೂನ್", "ಜುಲೈ", "ಆಗಸ್ಟ್", "ಸೆಪ್ಟೆಂಬರ್", "ಅಕ್ಟೋಬರ್", "ನವೆಂಬರ್", "ಡಿಸೆಂಬರ್"] };
const dateL = (iso, lang) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
  return m && MONTHS_L[lang] ? `${+m[3]} ${MONTHS_L[lang][+m[2] - 1]} ${m[1]}` : fmtIso(iso);
};

/** Words for canvas wrapping: Intl.Segmenter keeps Devanagari / Kannada grapheme clusters whole. */
function words(text) {
  return String(text || "").split(/\s+/).filter(Boolean);
}
function graphemes(word) {
  if (typeof Intl !== "undefined" && Intl.Segmenter) return [...new Intl.Segmenter(undefined, { granularity: "grapheme" }).segment(word)].map((s) => s.segment);
  return Array.from(word);
}

const W = 1080, H = 1350;
const VERDICT_TOKEN = { YES: "--ok", CONDITIONAL_LEAN_YES: "--ok", CONDITIONAL_BALANCED: "--cond",
  CONDITIONAL_LEAN_NO: "--danger", CONDITIONAL_NEGATIVE: "--danger", NO: "--danger" };
const PD_TOKEN = { MATCH: "--ok", "PARTIAL MATCH": "--cond", MISMATCH: "--danger" };
const FALLBACK = { "--bg": "#f6f5f2", "--surface": "#ffffff", "--surface-2": "#f0eee9", "--text": "#1e2328",
  "--muted": "#5d6670", "--border": "#dcd9d2", "--accent": "#34588a", "--accent-ink": "#ffffff",
  "--accent-soft": "#e6edf6", "--ok": "#2f6b45", "--danger": "#a33a2b", "--cond": "#34588a" };

/** A CSS token as a colour the canvas accepts (falls back to Classic Slate if the value is not a plain colour). */
function tokenColour(ctx, name) {
  const raw = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const probe = (v) => { ctx.fillStyle = "#010203"; ctx.fillStyle = v; return ctx.fillStyle; };
  if (raw && raw.indexOf("var(") < 0) {
    const got = probe(raw);
    if (got !== "#010203" || /^#010203$/i.test(raw)) return got;
  }
  return FALLBACK[name] || "#000000";
}

function fontStack(name, fallback) {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return `${v && v.indexOf("var(") < 0 ? v : fallback}, "Nirmala UI", "Segoe UI", sans-serif`;
}

/** First sentences of a paragraph, up to about `max` characters, ending at a sentence end. */
export function extract(text, max = 320, maxSentences = 3) {
  const t = String(text || "").replace(/\s+/g, " ").trim();
  if (!t) return "";
  const sents = t.match(/[^.!?।]+[.!?।]+["”’)]*\s*|[^.!?।]+$/g) || [t];
  let out = "";
  for (const s of sents.slice(0, maxSentences)) {
    if ((out + s).trim().length > max && out) break;
    out += s;
  }
  out = out.trim();
  if (out.length > max + 60) {                                     // one very long first sentence: cut at a word
    out = out.slice(0, max).replace(/\s+\S*$/, "") + "…";
  }
  return out;
}

/** Word-wrap `text` to `width`; words longer than a line are broken. Returns the lines. */
function wrap(ctx, text, width) {
  const lines = [];
  for (const para of String(text || "").split(/\n/)) {
    let line = "";
    for (let word of words(para)) {
      while (ctx.measureText(word).width > width) {                 // break an over-long word between graphemes
        const g = graphemes(word);
        let k = g.length - 1;
        while (k > 1 && ctx.measureText(g.slice(0, k).join("") + "-").width > width) k--;
        if (line) { lines.push(line); line = ""; }
        lines.push(g.slice(0, k).join("") + "-");
        word = g.slice(k).join("");
      }
      const test = line ? `${line} ${word}` : word;
      if (ctx.measureText(test).width > width && line) { lines.push(line); line = word; } else line = test;
    }
    lines.push(line);
  }
  return lines;
}

function clampLines(ctx, lines, max, width) {
  if (lines.length <= max) return lines;
  const out = lines.slice(0, max);
  let last = out[max - 1];
  while (last && ctx.measureText(last + "…").width > width) last = last.replace(/\s*\S+$/, "");
  out[max - 1] = (last || out[max - 1].slice(0, 10)) + "…";
  return out;
}

function roundRect(ctx, x, y, w, hh, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + hh, r); ctx.arcTo(x + w, y + hh, x, y + hh, r);
  ctx.arcTo(x, y + hh, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}

/** Small decorative motif in the theme's palette (original drawing; one per theme family). */
function motif(ctx, theme, cx, cy, ink, soft) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.strokeStyle = ink; ctx.fillStyle = ink; ctx.lineWidth = 3; ctx.globalAlpha = 0.9;
  const star = (x, y, r) => {
    ctx.beginPath();
    for (let i = 0; i < 10; i++) {
      const a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r * 0.45 : r;
      ctx.lineTo(x + rr * Math.cos(a), y + rr * Math.sin(a));
    }
    ctx.closePath(); ctx.fill();
  };
  if (theme === "cosmic" || theme === "stars") {                  // crescent and stars
    ctx.beginPath(); ctx.arc(0, 0, 46, 0, Math.PI * 2); ctx.fill();
    ctx.globalAlpha = 1; ctx.fillStyle = soft;
    ctx.beginPath(); ctx.arc(18, -12, 40, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = ink; ctx.globalAlpha = 0.9;
    star(-78, -30, 14); star(-60, 34, 9); star(60, 46, 11);
  } else if (theme === "rose" || theme === "sandal") {            // lotus / mandala petals
    for (let i = 0; i < 12; i++) {
      ctx.save(); ctx.rotate((i * Math.PI) / 6);
      ctx.beginPath(); ctx.moveTo(0, -14);
      ctx.bezierCurveTo(16, -30, 12, -56, 0, -66); ctx.bezierCurveTo(-12, -56, -16, -30, 0, -14);
      ctx.stroke(); ctx.restore();
    }
    ctx.beginPath(); ctx.arc(0, 0, 10, 0, Math.PI * 2); ctx.fill();
  } else if (theme === "temple" || theme === "royal") {           // sun seal with rays
    for (let i = 0; i < 16; i++) {
      ctx.save(); ctx.rotate((i * Math.PI) / 8);
      ctx.beginPath(); ctx.moveTo(0, -40); ctx.lineTo(0, -62); ctx.stroke(); ctx.restore();
    }
    ctx.beginPath(); ctx.arc(0, 0, 32, 0, Math.PI * 2); ctx.stroke();
    ctx.beginPath(); ctx.arc(0, 0, 18, 0, Math.PI * 2); ctx.fill();
  } else {                                                        // classic: the North Indian chart square
    ctx.strokeRect(-56, -56, 112, 112);
    ctx.beginPath(); ctx.moveTo(-56, -56); ctx.lineTo(56, 56); ctx.moveTo(56, -56); ctx.lineTo(-56, 56);
    ctx.moveTo(0, -56); ctx.lineTo(56, 0); ctx.lineTo(0, 56); ctx.lineTo(-56, 0); ctx.closePath(); ctx.stroke();
  }
  ctx.restore();
}

/** The card's content from an answer. `a` = engine analysis (event or reading); `paragraphs` = {meaning}
 *  as shown (checked local-AI wording) or null for the engine's own paragraph. */
export function cardContent({ analysis: a, paragraphs, question, client, header, when, lang = null }) {
  const L = lang || answerLang();
  const pl = loc((a && a.plain) || {}, L);
  const reading = a && a.kind === "general_reading";
  const pd = a && a.postdiction;
  let phrase = pl.phrase || (reading ? "General life reading" : (a && a.verdict ? a.verdict.label : ""));
  let colour = reading ? "--cond" : VERDICT_TOKEN[a && a.verdict && a.verdict.code] || "--accent";
  let timeLabel = null, timeText = null;
  if (pd && pl.postdiction) {
    phrase = pl.postdiction.phrase; colour = PD_TOKEN[pd.result] || "--accent";
    timeLabel = tr("Date checked", null, L); timeText = pl.postdiction.date_words;
  } else if (pl.primary) {
    timeLabel = tr("Most promising time", null, L); timeText = pl.primary.in_words;
  }
  const gk = L === "en" ? "en" : L;
  const g = a && a.guided && !a.guided.error && !pd ? a.guided[gk] : null;
  const gshort = g ? g.parts.find((p) => p.key === "short") : null;
  const meaning = gshort ? `${gshort.sentences.join(" ")} ${gshort.line || ""}`.trim()
    : ((paragraphs && paragraphs.meaning) || pl.paragraph_b || "");
  const first = String((client && client.name) || "").trim().split(/\s+/)[0] || "";
  const topic = a && a.event ? tr(a.event.label, null, L) : "";        // event name in the card's language
  return { header: header || {}, firstName: first, question: (question && tr(question, null, L)) || topic || "",
           phrase, colour, timeLabel, timeText, extract: extract(meaning), topic,
           disclaimer: tr((a && a.disclaimer) || "Rule-based interpretive guidance from the KP protocol — not a certainty.", null, L),
           when: when || new Date().toISOString().slice(0, 10), lang: L,
           labels: { forName: tr("For {name}", null, L), readingOf: tr("Reading of {date}", null, L),
                     meaning: tr("WHAT THIS MEANS FOR YOU", null, L), fallback: tr("KP Astrology reading", null, L) } };
}

/** Draw the card onto a 1080×1350 canvas and return it. */
export function drawCard(c, { showName = true, theme = currentTheme() } = {}) {
  const cv = document.createElement("canvas");
  if (c.lang && c.lang !== "en") cv.setAttribute("lang", c.lang);
  cv.width = W; cv.height = H;
  const ctx = cv.getContext("2d");
  const T = (n) => tokenColour(ctx, n);
  const col = { bg: T("--bg"), surface: T("--surface"), s2: T("--surface-2"), text: T("--text"), muted: T("--muted"),
                border: T("--border"), accent: T("--accent"), ink: T("--accent-ink"), soft: T("--accent-soft"),
                verdict: T(c.colour) };
  const indic = c.lang === "hi" || c.lang === "kn";
  const body = indic ? '"Nirmala UI", "Mangal", "Tunga", sans-serif' : fontStack("--font", "system-ui");
  const head = indic ? body : fontStack("--font-heading", body);
  const M = 48, X = M + 56, IW = W - 2 * X;
  // page and card
  ctx.fillStyle = col.bg; ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = col.surface; roundRect(ctx, M, M, W - 2 * M, H - 2 * M, 36); ctx.fill();
  ctx.strokeStyle = col.border; ctx.lineWidth = 2; ctx.stroke();
  // header band
  ctx.save(); roundRect(ctx, M, M, W - 2 * M, H - 2 * M, 36); ctx.clip();
  ctx.fillStyle = col.accent; ctx.fillRect(M, M, W - 2 * M, 200);
  ctx.restore();
  motif(ctx, theme, W - M - 120, M + 100, col.ink, col.accent);
  const hd = c.header || {};
  const lines = [hd.report_business, hd.report_astrologer, hd.report_contact].filter((x) => x && String(x).trim());
  ctx.fillStyle = col.ink; ctx.textBaseline = "alphabetic";
  const hw = IW - 200;
  if (!lines.length) lines.push((c.labels && c.labels.fallback) || "KP Astrology reading");
  let y = M + 78;
  lines.slice(0, 3).forEach((t, i) => {
    ctx.font = i === 0 ? `700 44px ${head}` : `400 ${i === 1 ? 30 : 26}px ${body}`;
    const ln = clampLines(ctx, wrap(ctx, t, hw), 1, hw);
    ctx.fillText(ln[0], X, y);
    y += i === 0 ? 50 : 38;
  });
  // name and date
  y = M + 200 + 70;
  ctx.font = `400 30px ${body}`; ctx.fillStyle = col.muted;
  const lb = c.labels || { forName: "For {name}", readingOf: "Reading of {date}", meaning: "WHAT THIS MEANS FOR YOU" };
  if (showName && c.firstName) ctx.fillText(lb.forName.replace("{name}", c.firstName), X, y);
  const dateTxt = lb.readingOf.replace("{date}", dateL(c.when, c.lang));
  ctx.textAlign = "right"; ctx.fillText(dateTxt, W - X, y); ctx.textAlign = "left";
  // long texts get smaller type, so the extract keeps room for at least three lines
  ctx.font = `600 40px ${body}`;
  const longQ = wrap(ctx, `“${c.question}”`, IW).length > 2;
  ctx.font = `700 76px ${head}`;
  const longP = wrap(ctx, c.phrase, IW).length > 2;
  const qSize = longQ ? 34 : 40, pSize = longP ? 58 : 76;
  // question
  y += 70;
  ctx.font = `600 ${qSize}px ${body}`; ctx.fillStyle = col.text;
  for (const ln of clampLines(ctx, wrap(ctx, `“${c.question}”`, IW), 3, IW)) { ctx.fillText(ln, X, y); y += qSize * 1.3; }
  // verdict
  y += pSize * 0.6;
  ctx.font = `700 ${pSize}px ${head}`; ctx.fillStyle = col.verdict;
  for (const ln of clampLines(ctx, wrap(ctx, c.phrase, IW), 3, IW)) { ctx.fillText(ln, X, y); y += pSize * 1.15; }
  if (c.topic) { ctx.font = `400 28px ${body}`; ctx.fillStyle = col.muted; ctx.fillText(c.topic, X, y - pSize * 0.4); y += 18; }
  // timing (up to two lines)
  if (c.timeText) {
    y += 14;
    ctx.font = `600 36px ${body}`;
    const tl = clampLines(ctx, wrap(ctx, c.timeText, IW), 2, IW);
    const boxH = 74 + 46 * tl.length;
    ctx.fillStyle = col.soft; roundRect(ctx, X - 24, y - 40, IW + 48, boxH, 20); ctx.fill();
    ctx.font = `700 24px ${body}`; ctx.fillStyle = col.muted; ctx.fillText(/[A-Za-z]/.test(c.timeLabel) ? c.timeLabel.toUpperCase() : c.timeLabel, X, y);
    ctx.font = `600 36px ${body}`; ctx.fillStyle = col.text;
    tl.forEach((ln, i) => ctx.fillText(ln, X, y + 50 + i * 46));
    y += boxH + 10;
  }
  // extract of "What this means for you"
  const foot = H - M - 150;
  if (c.extract) {
    y += 20;
    ctx.font = `700 24px ${body}`; ctx.fillStyle = col.muted; ctx.fillText(lb.meaning, X, y);
    y += 46;
    let fs = 33;
    ctx.font = `400 ${fs}px ${body}`;
    if (Math.floor((foot - y - 10) / (fs * 1.42)) + 1 < Math.min(wrap(ctx, c.extract, IW).length, 4)) fs = 28;
    const lh = fs * 1.42;
    ctx.font = `400 ${fs}px ${body}`; ctx.fillStyle = col.text;
    const room = Math.max(1, Math.floor((foot - y - 10) / lh) + 1);
    for (const ln of clampLines(ctx, wrap(ctx, c.extract, IW), room, IW)) { ctx.fillText(ln, X, y); y += lh; }
  }
  // footer: rule + disclaimer
  ctx.strokeStyle = col.border; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(X, foot); ctx.lineTo(W - X, foot); ctx.stroke();
  ctx.font = `400 22px ${body}`; ctx.fillStyle = col.muted;
  let fy = foot + 40;
  for (const ln of clampLines(ctx, wrap(ctx, c.disclaimer, IW), 3, IW)) { ctx.fillText(ln, X, fy); fy += 30; }
  return cv;
}

function toBlob(cv) {
  return new Promise((res, rej) => cv.toBlob((b) => (b ? res(b) : rej(new Error("could not make the image"))), "image/png"));
}

let headerCache = null;
async function astrologerHeader() {
  if (!headerCache) {
    headerCache = api.settings().then((r) => ({ report_astrologer: r.settings.report_astrologer,
      report_business: r.settings.report_business, report_contact: r.settings.report_contact }))
      .catch(() => ({}));
  }
  return headerCache;
}

/** Open the preview dialog for one answer. opts: { analysis, paragraphs, question, client, when }. */
export async function openShareCard(opts) {
  headerCache = null;                                   // pick up a header just changed in Settings
  const content = cardContent({ ...opts, header: await astrologerHeader() });
  const showName = h("input", { type: "checkbox", id: `sc-name-${Date.now()}`, checked: true });
  const preview = h("div", { class: "b1-sc-preview" });
  const msg = h("div", { class: "form-msg", role: "status", "aria-live": "polite" });
  const dl = h("button", { type: "button", class: "btn btn-primary" }, "Download image");
  const cp = h("button", { type: "button", class: "btn" }, "Copy image");
  const close = h("button", { type: "button", class: "btn" }, "Close");
  const dlg = h("dialog", { class: "dialog b1-sc-dialog", "aria-labelledby": "b1-sc-title" },
    h("h2", { id: "b1-sc-title", class: "section-title" }, "Share card"),
    h("p", { class: "small muted" }, "A picture of this answer for WhatsApp or e-mail, made on this computer. Nothing is uploaded."),
    content.firstName ? h("div", { class: "field check" }, showName, h("label", { for: showName.id }, `Show the client's first name (${content.firstName})`)) : null,
    preview, msg, h("div", { class: "actions" }, close, cp, dl));
  let canvas = null;
  const render = () => {
    canvas = drawCard(content, { showName: showName.checked });
    const img = h("img", { src: canvas.toDataURL("image/png"), alt: `Share card: ${content.phrase} — ${content.question}`, width: "360", height: "450" });
    clear(preview).append(img);
  };
  showName.addEventListener("change", render);
  render();
  const fileName = () => `KP_answer_${(showName.checked && content.firstName) || "reading"}_${content.when}.png`.replace(/[^A-Za-z0-9._-]+/g, "_");
  dl.addEventListener("click", async () => {
    try {
      const blob = await toBlob(canvas);
      const url = URL.createObjectURL(blob);
      const a = h("a", { href: url, download: fileName() });
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
      clear(msg).append(notice("ok", `Image saved: ${fileName()} (${Math.round(blob.size / 1024)} KB).`));
    } catch (e) { clear(msg).append(notice("error", e.message)); }
  });
  cp.addEventListener("click", async () => {
    try {
      if (!navigator.clipboard || typeof window.ClipboardItem === "undefined") throw new Error("unsupported");
      const blob = await toBlob(canvas);
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      clear(msg).append(notice("ok", "Copied. Paste it into WhatsApp or an e-mail (Ctrl+V)."));
    } catch {
      clear(msg).append(notice("info", "This browser would not copy the image. Use “Download image” and attach the file instead."));
    }
  });
  close.addEventListener("click", () => dlg.close());
  dlg.addEventListener("close", () => dlg.remove());
  document.body.append(dlg);
  dlg.showModal();
  return dlg;
}

/** A "Share card" button for an answer (opts as for openShareCard). */
export function shareButton(opts) {
  return h("button", { type: "button", class: "btn btn-small no-print", onClick: () => openShareCard(typeof opts === "function" ? opts() : opts) },
    "Share card");
}
