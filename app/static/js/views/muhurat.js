// Muhurat finder (batch 2): ranked date-time windows for starting an event, from kp_rules/muhurat.py.
// The scan runs as a background job on the server (progress shown here); every returned window has been
// re-checked with the engine's own chart at its start, middle and just before its end.
import { api } from "../api.js";
import { placeInput } from "../placeinput.js";
import { clear, h, notice, spinner } from "../util.js";
import { shareButton } from "./sharecard.js";
import { answerArea, loc, ta } from "../i18n.js";

const WD = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const PILL = { Strong: "v-yes", Good: "v-cond", Fair: "" };
const CODE = { Strong: "YES", Good: "CONDITIONAL_LEAN_YES", Fair: "CONDITIONAL_BALANCED" };
let seq = 0;

const iso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);

/** A pseudo-analysis in the shape the share card reads (sharecard.cardContent). */
function cardAnalysis(res, w0) {
  const w = loc(w0);
  return { kind: "muhurat", event: { label: `Muhurat — ${res.type.label}` }, verdict: { code: CODE[w.label] },
           plain: { phrase: `${w.label} window`, primary: { in_words: `${w.date_words}: begin between ${w.start_hm} and ${w.end_hm} (${res.place.tz})` }, paragraph_b: w.reason },
           disclaimer: "Rule-based KP guidance on the quality of a moment — not a certainty, and never a substitute for your own judgment or professional advice." };
}

export function muhuratPanel(client) {
  const uid = ++seq;
  const root = h("div", { class: "b2-muhurat" });
  const out = h("div", { class: "b2-m-out", "aria-live": "polite" });
  const typeSel = h("select", { id: `b2-mt${uid}` });
  const typeInfo = h("p", { class: "small muted b2-m-info" });
  const today = new Date();
  const from = h("input", { type: "date", id: `b2-mf${uid}`, value: iso(today) });
  const to = h("input", { type: "date", id: `b2-mto${uid}`, value: iso(new Date(today.getTime() + 30 * 864e5)) });
  let place = null, types = [], maxDays = 90;
  const pi = placeInput({ label: "Place of the event", id: `b2-mp${uid}`, onPick: (p) => { place = { label: p.label, lat: p.lat, lon: p.lon, tz: p.tz }; },
                          hint: "Local times are given for this place. Default: the ruling-planet place in Settings." });
  const night = h("input", { type: "checkbox", id: `b2-mn${uid}`, checked: true });
  const days = WD.map((d, i) => ({ i, cb: h("input", { type: "checkbox", id: `b2-mw${uid}-${i}`, checked: true }), d }));
  const go = h("button", { type: "submit", class: "btn btn-primary" }, "Find windows");
  const msg = h("div", { class: "form-msg", role: "status", "aria-live": "polite" });

  function showType() {
    const t = types.find((x) => x.id === typeSel.value);
    typeInfo.textContent = t ? `8A grouping: ${t.row} — supporting houses ${t.favorable.join(", ")}, opposing ${t.unfavorable.join(", ") || "none listed"}; event cusp ${t.cusp}.${t.note ? " " + t.note : ""}` : "";
  }

  function body(proceed = false) {
    const b = { type: typeSel.value, date_from: from.value, date_to: to.value, exclude_night: night.checked,
                weekdays: days.filter((x) => x.cb.checked).map((x) => x.i), proceed };
    if (place) Object.assign(b, place);
    return b;
  }

  async function run(proceed = false) {
    clear(msg);
    const b = body(proceed);
    if (!b.date_from || !b.date_to) { msg.append(notice("error", "Choose both dates.")); return; }
    const span = (Date.parse(b.date_to) - Date.parse(b.date_from)) / 864e5 + 1;
    if (!(span >= 1 && span <= maxDays)) { msg.append(notice("error", `Choose a range of 1 to ${maxDays} days (the end date not before the start).`)); return; }
    if (!b.weekdays.length) { msg.append(notice("error", "Tick at least one weekday.")); return; }
    go.disabled = true;
    const bar = h("progress", { max: "100", value: "0", class: "b2-progress", "aria-label": "Search progress" });
    const ptext = h("span", { class: "small muted" }, "Starting…");
    clear(out).append(h("div", { class: "card b2-m-prog" }, h("p", { class: "small" }, `Scanning ${span} day(s), lagna sub by lagna sub…`), bar, ptext));
    try {
      const j = await api.muhurat(client.id, b);
      const res = await api.pollJob(j.job, (f, t) => { bar.value = Math.round(f * 100); ptext.textContent = t; });
      render(res);
    } catch (e) { clear(out).append(notice("error", e.message)); }
    finally { go.disabled = false; }
  }

  function natalBox(res0) {
    const res = { ...res0, natal: res0.natal && loc(res0.natal), ...(res0.i18n ? loc(res0) : {}) };
    const n = res.natal;
    if (!n) return res.type.note ? notice("info", res.type.note) : null;
    return h("div", { class: `notice ${n.not_promised ? "notice-error" : n.caution ? "" : "notice-ok"}` },
      h("strong", null, `Birth chart first — ${n.event}: ${n.phrase}`), ` (${n.label}).`,
      n.caution ? h("p", null, n.caution) : h("p", null, "The birth chart supports this event; the windows below describe good moments to begin it."));
  }

  function windowCard(res, w0) {
    const w = loc(w0);
    const saveBox = h("span", { class: "small b1-jnote", role: "status", "aria-live": "polite" });
    const save = h("button", { type: "button", class: "btn btn-small" }, "Save to journal");
    save.addEventListener("click", async () => {
      save.disabled = true;
      try {
        const { windows, ...search } = res;
        await api.muhuratSave(client.id, search, w);
        clear(saveBox).append(h("span", { class: "muted" }, "✓ Saved to this client's Journal"));
      } catch (e) { save.disabled = false; clear(saveBox).append(h("span", { class: "muted" }, e.message)); }
    });
    const t = w.tiebreak || {};
    return h("li", { class: "card b2-m-win" },
      h("div", { class: "b2-m-head" },
        h("span", { class: "b2-m-rank", title: `Strength tier ${w.tier}`, "aria-label": `Strength tier ${w.tier}` }, String(w.tier)),
        h("div", { class: "b2-m-when" }, h("strong", null, w.date_words),
          h("span", { class: "b2-m-time" }, `Begin between ${w.start_hm} and ${w.end_hm}`),
          h("span", { class: "small muted" }, ` ${w.minutes} min · ${res.place.tz}${w.subs > 1 ? ` · ${w.subs} rising subs joined, checked at every joint` : ""}`)),
        h("span", { class: "b2-m-score" }, h("span", { class: `pill ${PILL[w.label]}` }, `${w.label} window`),
          h("span", { class: "small muted" }, ` score ${w.score}/${res.max_score}`),
          w.equal_count > 1 ? h("span", { class: "b2-m-eq small" }, `equally strong with ${w.equal_count - 1} other window${w.equal_count > 2 ? "s" : ""}`) : null)),
      answerArea(h("p", { class: "b2-m-reason" }, w.reason)),
      t.event_steady_clean ? null : h("p", { class: "small b2-m-warn" }, `Note: the house of the matter is not steady and clean through the whole window (${(t.event_cusp_lords || []).join(" → ")}; ${(t.event_states || []).join(", ")}).`),
      h("details", { class: "tech-work" }, h("summary", null, "Technical basis (for the astrologer)"),
        h("div", { class: "tech-body" }, h("ul", { class: "small b2-m-tech" }, w.technical.map((x) => h("li", null, x))))),
      h("div", { class: "b1-tools no-print" }, save, saveBox,
        shareButton(() => ({ analysis: cardAnalysis(res, w), question: `Muhurat: ${res.type.label}`, client }))));
  }

  let view = "perday";
  function viewBlock(res) {
    const box = h("div");
    const seg = h("div", { class: "seg b2-m-views", role: "group", "aria-label": "How to list the windows" });
    const draw = () => {
      clear(seg);
      for (const [v, label] of [["perday", "Best window per day"], ["best", "Best first"], ["date", "By date"]]) {
        seg.append(h("button", { type: "button", class: "seg-btn", "aria-pressed": String(view === v), onClick: () => { view = v; draw(); } }, label));
      }
      let body;
      if (view === "perday") {
        body = ["Strong", "Good", "Fair"].map((lab) => {
          const xs = res.per_day.filter((w) => w.label === lab);
          return xs.length ? h("section", null, h("h4", { class: "b2-m-group" }, `${lab} days (${xs.length})`),
            h("ol", { class: "b2-m-list" }, xs.map((w) => windowCard(res, w)))) : null;
        });
        body.unshift(h("p", { class: "small muted" }, `The best window of each day that has one, in date order, grouped by strength (${res.per_day.length} days). The number in the circle is the strength tier: the same number means equally strong.`));
      } else {
        const xs = view === "date" ? [...res.windows].sort((a, b) => a.start.localeCompare(b.start)) : res.windows;
        body = [h("p", { class: "small muted" }, view === "best"
          ? "Strongest first (at most two per day). Windows with the same tier number are equally strong; among them the order is by date, not merit."
          : "The same strongest windows, in date order."), h("ol", { class: "b2-m-list" }, xs.map((w) => windowCard(res, w)))];
      }
      clear(box).append(seg, ...body.filter(Boolean));
    };
    draw();
    return box;
  }

  function render(res) {
    if (res.status === "natal_no") {
      const again = h("button", { type: "button", class: "btn", onClick: () => run(true) }, "Search anyway, with this caution");
      clear(out).append(natalBox(res), h("p", { class: "small" }, res.message), h("div", { class: "actions b1-left" }, again));
      return;
    }
    const f = res.filters;
    clear(out).append(natalBox(res),
      h("h3", { class: "section-title" }, `${res.type.label}: best windows`),
      h("p", { class: "small muted" }, `${res.range.from} to ${res.range.to} at ${res.place.label} (${res.place.tz})`
        + `${f.exclude_night ? " · daytime only (sunrise to sunset)" : " · day and night"}`
        + `${f.weekdays.length < 7 ? ` · ${f.weekdays.map((i) => WD[i]).join(", ")}` : ""}`
        + ` · ${res.segments} rising subs scanned in ${res.seconds} s, ${res.candidates} passed the main test.`),
      h("div", { class: "notice b2-m-begin" }, h("strong", null, "A muhurat is the moment to begin. "),
        "Do the first act — signing, stepping in, starting the engine, the first step of the ceremony — inside the window. What follows may go on after the window ends."),
      res.windows.length ? viewBlock(res) : notice("info", res.message),
      h("p", { class: "small muted" }, "How a window is chosen: the sub lord of the rising degree must connect to the event's supporting houses and to none of the opposing ones, from start to end. Consecutive rising subs that each pass are joined into one window and checked at every joint. The score adds the event's own cusp, the Moon, this client's running dasha period and the ruling planets of the moment; a joined window is as strong as its weakest part (RULES.md, Batch 2, B2-M1 to B2-M15). A good moment supports a beginning; it cannot create what the birth chart does not promise."));
  }

  const form = h("form", { class: "card form no-print", novalidate: true },
    h("div", { class: "grid-3" },
      h("div", { class: "field" }, h("label", { for: typeSel.id }, "Event"), typeSel),
      h("div", { class: "field" }, h("label", { for: from.id }, "From"), from),
      h("div", { class: "field" }, h("label", { for: to.id }, "To (at most 90 days)"), to)),
    typeInfo,
    h("div", { class: "grid-2" }, pi.root,
      h("div", { class: "field" }, h("span", { class: "label" }, "Days and hours"),
        h("div", { class: "field check" }, night, h("label", { for: night.id }, "Daytime only (sunrise to sunset)")),
        h("div", { class: "b2-wd-row", role: "group", "aria-label": "Weekdays" },
          days.map((x) => h("span", { class: "field check" }, x.cb, h("label", { for: x.cb.id }, x.d)))))),
    msg, h("div", { class: "actions" }, go));
  form.addEventListener("submit", (ev) => { ev.preventDefault(); run(false); });
  typeSel.addEventListener("change", showType);

  let loaded = false;
  async function load() {
    if (loaded) return;
    loaded = true;
    clear(root).append(spinner("Loading…"));
    try {
      const t = await api.muhuratTypes();
      types = t.types; maxDays = t.max_days;
      types.forEach((x) => typeSel.append(h("option", { value: x.id }, x.label)));
      showType();
    } catch (e) { clear(root).append(notice("error", e.message)); loaded = false; return; }
    try { const s = (await api.settings()).settings; place = { ...s.rp_place }; pi.input.value = place.label; } catch { /* default */ }
    clear(root).append(h("h3", { class: "section-title" }, `Muhurat finder — ${client.name}`),
      h("p", { class: "small muted" }, "Good moments to begin an event, judged by KP rules for this client: the chart of each moment, this client's birth chart and running dasha periods. The birth chart's promise is checked first."),
      form, out);
  }
  return { root, load };
}
