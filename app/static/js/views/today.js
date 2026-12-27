// "Today for you" (batch 2): the day's life areas for this client, from kp_rules/daily.py. A collapsible
// card above the tabs and a fuller Today tab (prev / next day, week ahead, three questions, the technical
// basis). Everything shown comes from the API; nothing is decided here.
import { api } from "../api.js";
import { clear, fmtIso, h, notice, spinner, storageGet, storageSet } from "../util.js";
import { askNextBlock } from "./asknext.js";
import { answerArea, loc } from "../i18n.js";
import { trackerBlock } from "./explore.js";

const ICON = {      // small original line icons (24x24)
  good: '<circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
  care: '<path d="M12 3l8 3v6c0 4.5-3.4 7.8-8 9-4.6-1.2-8-4.5-8-9V6z"/><path d="M12 8v5M12 16h.01"/>',
  sun: '<path d="M3 17h18"/><path d="M7 17a5 5 0 0 1 10 0"/><path d="M12 6v2M5.6 9.6l1.4 1.4M18.4 9.6 17 11"/>',
};
function svgIcon(key, cls = "b2-ic") {
  const s = h("span", { class: cls, "aria-hidden": "true" });
  s.innerHTML = `<svg viewBox="0 0 24 24" focusable="false">${ICON[key]}</svg>`;     // app-owned markup
  return s;
}

const addDays = (iso, n) => {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};

/** The three chips ("Good for …" / "Take care with …"). */
export function todayChips(r) {
  if (!r.chips.length) return h("p", { class: "small muted" }, "No area stands out strongly today.");
  return h("ul", { class: "b2-chips", "aria-label": "Today in short" }, r.chips.map((c) =>
    h("li", { class: `b2-chip b2-${c.kind}` }, svgIcon(c.kind),
      h("span", null, h("span", { class: "b2-chip-k" }, c.kind === "good" ? "Good for" : "Take care with"), " ", c.label))));
}

function technicalBasis(r) {
  const th = (...xs) => h("tr", null, xs.map((x) => h("th", { scope: "col" }, x)));
  const rp = r.ruling_planets;
  const m = r.moon;
  return h("details", { class: "tech-work b2-tech" }, h("summary", null, "Technical basis (for the astrologer)"),
    h("div", { class: "tech-body stack" },
      h("p", { class: "small" }, `Moment: ${fmtIso(r.moment, { time: true })} at ${r.place.label || "the chosen place"}`
        + ` · day lord ${r.day_lord} (${r.weekday}${r.before_sunrise ? ", before sunrise" : ""}).`),
      h("div", { class: "table-wrap" }, h("table", { class: "table data compact" },
        h("caption", null, "Running periods (engine)"),
        h("thead", null, th("Level", "Lord", "From", "To")),
        h("tbody", null, r.periods.map((p) => h("tr", null, h("th", { scope: "row" }, p.name), h("td", null, p.lord),
          h("td", { class: "nw" }, fmtIso(p.start, { time: p.level >= 3 })), h("td", { class: "nw" }, fmtIso(p.end, { time: p.level >= 3 }))))))),
      h("p", { class: "small" }, `Moon in transit: ${m.sign} (sign lord ${m.sign_lord}), ${m.nakshatra} pada ${m.pada}, star lord ${m.star_lord}, sub lord ${m.sub_lord}; natal house ${m.natal_house}.`),
      h("div", { class: "table-wrap" }, h("table", { class: "table data compact" },
        h("caption", null, "Houses signified in this birth chart"),
        h("thead", null, th("Source", "Planet", "Houses")),
        h("tbody", null, r.sources.map((s) => h("tr", null, h("th", { scope: "row" }, s.name), h("td", null, s.planet || "–"),
          h("td", null, s.houses.join(", ") || "–")))))),
      h("p", { class: "small" }, `Agreement (Moon's lords ∩ period lords): ${r.agree.join(", ") || "none"}`
        + (r.basis !== "agreement" ? ` — ${r.basis}` : "")
        + ` · in focus ${r.focus.join(", ") || "–"} · take care ${r.care.join(", ") || "–"} (houses 8 and 12 are read as care areas).`),
      h("p", { class: "small" }, `Ruling planets (LSRD): L ${rp.L}, S ${rp.S}, R ${rp.R}, D ${rp.D}`
        + (rp.substitutions.length ? ` · ${rp.substitutions.join("; ")}` : "")
        + (rp.retrograde.length ? ` · retrograde (not used for timing): ${rp.retrograde.join(", ")}` : "")),
      h("p", { class: "small" }, h("strong", null, `${rp.status}: `), rp.line,
        rp.matches.length ? ` Matches: ${rp.matches.map((x) => `${x.lord} (${x.level})`).join(", ")}.` : ""),
      h("p", { class: "small muted" }, "Rules: RULES.md, Batch 2, B2-T1 to B2-T8.")));
}

/** Card above the tabs (collapsible; the open / closed state is remembered on this computer). */
export function todayCard(client, ctx = {}) {
  const key = "kp.todayCard";
  let open = storageGet(key, "1") !== "0";
  const body = h("div", { class: "b2-card-body", id: `b2-tc-${client.id}` }, spinner("Reading today…"));
  const title = h("span", { class: "b2-card-title" }, "Today for you");
  const when = h("span", { class: "small muted b2-card-when" });
  const toggle = h("button", { type: "button", class: "b2-card-head", "aria-expanded": String(open), "aria-controls": body.id },
    svgIcon("sun", "b2-ic b2-ic-lg"), h("span", { class: "b2-card-titles" }, title, when),
    h("span", { class: "b2-caret", "aria-hidden": "true" }, open ? "▾" : "▸"));
  const card = h("section", { class: "card b2-today-card no-print", "aria-label": "Today for you" }, toggle, body);
  body.hidden = !open;
  toggle.addEventListener("click", () => {
    open = !open; storageSet(key, open ? "1" : "0");
    toggle.setAttribute("aria-expanded", String(open)); body.hidden = !open;
    toggle.querySelector(".b2-caret").textContent = open ? "▾" : "▸";
  });
  (async () => {
    let d;
    try { d = await api.today(client.id, { days: 1 }); } catch (e) { clear(body).append(notice("error", e.message)); return; }
    const r = loc(d.reading);
    when.textContent = ` · ${r.date_words}`;
    clear(body).append(answerArea(h("p", { class: "b2-note" }, r.note)), todayChips(r),
      h("div", { class: "b2-card-actions" },
        ctx.openTab ? h("button", { type: "button", class: "btn btn-small", onClick: ctx.openTab }, "Open the Today tab — week ahead and details") : null,
        h("span", { class: "small muted" }, "Tendencies of the day, not events.")),
      ctx.onAskNext ? trackerBlock(client.id, (text, request) => ctx.onAskNext(text, request), { compact: true }) : null);
  })();
  return card;
}

/** The Today tab. ctx.onAskNext(text, request) runs a question in the Ask tab. */
export function todayPanel(client, ctx = {}) {
  const root = h("div", { class: "b2-today" });
  const dateIn = h("input", { type: "date", id: `b2-td-${client.id}`, "aria-label": "Date" });
  const timeIn = h("input", { type: "time", id: `b2-tt-${client.id}`, "aria-label": "Time (local at the place)" });
  const out = h("div", { "aria-live": "polite" });
  let cur = null, busy = false;

  async function load(date = null, time = null) {
    if (busy) return;
    busy = true;
    clear(out).append(spinner("Reading the day…"));
    const body = { days: 7 };
    if (date) body.date = date;
    if (time) body.time = time;
    try {
      const d = await api.today(client.id, body);
      cur = d.reading;
      dateIn.value = cur.date;
      render(d);
    } catch (e) { clear(out).append(notice("error", e.message)); }
    finally { busy = false; }
  }

  function render(d) {
    const r = loc(d.reading);
    const head = h("div", { class: "card b2-today-main" },
      h("div", { class: "b2-main-head" }, svgIcon("sun", "b2-ic b2-ic-lg"),
        h("div", null, answerArea(h("h3", { class: "b2-day" }, r.date_words)),
          h("p", { class: "small muted" }, `${fmtIso(r.moment, { time: true })} at ${r.place.label || "the Settings place"}`))),
      answerArea(h("p", { class: "b2-note b2-note-lg" }, r.note)), todayChips(r),
      r.rp_confirms ? h("p", { class: "small" }, h("span", { class: "pill v-yes" }, "Ruling planets agree"), " The planets ruling this moment include a lord of the running period.") : null,
      h("p", { class: "small muted" }, r.disclaimer));
    const strip = h("ol", { class: "b2-week", "aria-label": "Week ahead" }, d.week.map((w0) => {
      const w = loc(w0);
      const sel = w.date === r.date;
      return h("li", null, h("button", { type: "button", class: `b2-wday${sel ? " is-sel" : ""}${w.top_kind ? ` b2-${w.top_kind}` : ""}`,
        "aria-pressed": String(sel), "aria-label": `${w.date_words}: ${w.top_label}${w.care ? " (with a care area)" : ""}`,
        onClick: () => load(w.date, timeIn.value || null) },
        h("span", { class: "b2-wd" }, w.weekday), h("span", { class: "b2-wdate" }, fmtIso(w.date).replace(/ \d{4}$/, "")),
        h("span", { class: "b2-wtop" }, w.top_label), w.care ? h("span", { class: "b2-wcare", title: "a care area too" }, "•") : null));
    }));
    clear(out).append(head,
      h("h3", { class: "section-title" }, "Week ahead"),
      h("p", { class: "small muted" }, `Each day's leading area, at the same clock time (${fmtIso(r.moment, { time: true }).split(" ").pop()}). Click a day to open it.`),
      h("div", { class: "b2-week-wrap" }, strip),
      ctx.onAskNext ? askNextBlock(r.questions, { onPick: (x, text) => ctx.onAskNext(text, x.request) }) : null,
      technicalBasis(r));
  }

  const nav = h("form", { class: "card form b2-nav no-print", novalidate: true },
    h("div", { class: "b2-nav-row" },
      h("button", { type: "button", class: "btn", onClick: () => cur && load(addDays(cur.date, -1), timeIn.value || null) }, "← Previous day"),
      h("div", { class: "field" }, h("label", { for: dateIn.id }, "Date"), dateIn),
      h("div", { class: "field" }, h("label", { for: timeIn.id }, "Time (optional)"), timeIn),
      h("button", { type: "submit", class: "btn btn-primary" }, "Show"),
      h("button", { type: "button", class: "btn", onClick: () => { timeIn.value = ""; load(); } }, "Today, now"),
      h("button", { type: "button", class: "btn", onClick: () => cur && load(addDays(cur.date, 1), timeIn.value || null) }, "Next day →")),
    h("p", { class: "small muted" }, "Empty time = now for today, 12:00 for another day. Place: the ruling-planet place in Settings."));
  nav.addEventListener("submit", (ev) => { ev.preventDefault(); load(dateIn.value || null, timeIn.value || null); });
  root.append(h("h3", { class: "section-title" }, `Today for ${client.name}`),
    h("p", { class: "small muted" }, "Which life areas the day brings into focus for this chart: the Moon's position today and the running dasha periods, read through this birth chart's own houses. Tendencies of the day, not predictions of events."),
    nav, out);
  let loaded = false;
  return { root, load: () => { if (!loaded) { loaded = true; load(); } } };
}
