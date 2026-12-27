// Birth time tab (batch 3): a helper that SUGGESTS birth-time stretches (kp_rules/rectify.py). It never changes
// the saved birth time: "Use this time" only opens the client edit form with the time filled in.
import { api } from "../api.js";
import { ab, clear, h, notice, spinner, storageSet } from "../util.js";
import { BT, fmt } from "../content/batch3_strings.js";
import { chartFigures } from "./chart.js";

let seq = 0;
const PREFILL_KEY = "kp.prefillBirthTime";

/** Read (and consume) a birth time handed over by "Use this time" for client `id` (sessionStorage only). */
export function takePrefill(id) {
  try {
    const raw = sessionStorage.getItem(PREFILL_KEY);
    if (!raw) return null;
    const p = JSON.parse(raw);
    sessionStorage.removeItem(PREFILL_KEY);
    return p && p.id === id ? p : null;
  } catch { return null; }
}

export function birthTimePanel(client) {
  const uid = ++seq;
  const root = h("div", { class: "b3-bt" });
  const out = h("div", { "aria-live": "polite" });
  const span = h("select", { id: `b3-bs${uid}` }, [2, 5, 10, 15, 30, 45, 60, 90, 120].map((n) =>
    h("option", { value: String(n), selected: n === 15 }, fmt(BT.minutes, { n: `± ${n}` }))));
  const evBox = h("div", { class: "b3-evlist" });
  const addBtn = h("button", { type: "button", class: "btn btn-small" }, BT.addEvent);
  const go = h("button", { type: "submit", class: "btn btn-primary" }, BT.go);
  const msg = h("div", { class: "form-msg", role: "status", "aria-live": "polite" });
  let catalog = null, sensitive = false;

  function eventRow() {
    const n = ++seq;
    const sel = h("select", { id: `b3-be${n}`, "aria-label": BT.eventLabel },
      catalog.categories.filter((c) => c.events.length).map((c) => h("optgroup", { label: c.category },
        c.events.filter((e) => !e.sensitive).map((e) => h("option", { value: e.id }, e.label)))),
      sensitive ? h("optgroup", { label: BT.sensitive },
        h("option", { value: "father_passing" }, BT.father), h("option", { value: "mother_passing" }, BT.mother)) : null);
    const dt = h("input", { type: "date", id: `b3-bd${n}`, "aria-label": BT.dateLabel, max: new Date().toISOString().slice(0, 10) });
    const row = h("div", { class: "b3-evrow" }, sel, dt,
      h("button", { type: "button", class: "btn btn-small btn-danger-quiet", onClick: () => { row.remove(); sync(); } }, BT.remove));
    row._get = () => ({ event_id: sel.value, date: dt.value });
    return row;
  }
  const sync = () => { addBtn.disabled = evBox.children.length >= 6; };
  addBtn.addEventListener("click", () => { evBox.append(eventRow()); sync(); });

  async function run() {
    clear(msg);
    const events = [...evBox.children].map((r) => r._get());
    if (events.some((e) => !e.date)) { msg.append(notice("error", BT.needDate)); return; }
    if (events.length === 1) { msg.append(notice("error", BT.twoEvents)); return; }
    go.disabled = true;
    const bar = h("progress", { max: "100", value: "0", class: "b2-progress", "aria-label": "Progress" });
    const ptext = h("span", { class: "small muted" }, "…");
    clear(out).append(h("div", { class: "card b2-m-prog" }, h("p", { class: "small" }, fmt(BT.working, { n: span.value })), bar, ptext));
    try {
      const j = await api.birthTime(client.id, { span_minutes: Number(span.value), events });
      const r = await api.pollJob(j.job, (f, t) => { bar.value = Math.round(f * 100); ptext.textContent = t; });
      render(r);
    } catch (e) { clear(out).append(notice("error", e.message)); }
    finally { go.disabled = false; }
  }

  function lordsCell(sg) {
    const L = sg.lords;
    return h("td", null, h("span", { class: "b3-lords" }, `${sg.lagna_sign} · ${ab(L.star)} · `, h("strong", null, ab(L.sub)), ` · ${ab(L.subsub)}`),
      Object.keys(sg.cusp_subs || {}).length ? h("span", { class: "small muted b3-cs" }, " " + Object.entries(sg.cusp_subs).map(([c, p]) => `${c}:${ab(p)}`).join(" ")) : null);
  }

  function row(r, sg, compareSlot) {
    const view = h("button", { type: "button", class: "btn btn-small" }, BT.view);
    view.addEventListener("click", () => compare(sg.suggest, compareSlot));
    const use = h("button", { type: "button", class: "btn btn-small btn-primary" }, BT.use);
    use.addEventListener("click", () => {
      try { sessionStorage.setItem(PREFILL_KEY, JSON.stringify({ id: client.id, time: sg.suggest, recorded: r.recorded.time, from: sg.start, to: sg.last })); } catch { /* private mode */ }
      storageSet("kp.chartTab", "birthtime");
      location.hash = `#/clients/${client.id}/edit`;
    });
    const ev = sg.events.length ? h("td", null, fmt(BT.eventsCell, { m: sg.counts.MATCH, p: sg.counts["PARTIAL MATCH"], x: sg.counts.MISMATCH }),
      sg.events.some((x) => x.varies) ? h("span", { class: "small b3-varies" }, ` (${BT.varies})`) : null,
      h("span", { class: "small muted b3-evdetail" }, sg.events.map((x) => `${x.label}: ${x.result}${x.dba ? ` — ${x.dba}, S ${x.sookshma}` : ""}${x.varies ? ` (${BT.varies})` : ""}`).join(" · ")))
      : h("td", { class: "muted" }, "–");
    return h("tr", { class: sg.recorded ? "b3-rec" : null },
      h("td", { class: "num" }, String(sg.rank), sg.recorded ? h("span", { class: "pill b3-rectag" }, BT.recordedTag) : null),
      h("td", { class: "mono" }, sg.start), h("td", { class: "mono" }, sg.last), lordsCell(sg),
      h("td", null, fmt(BT.agree, { n: sg.rp_match.length }), sg.subsub_rp ? BT.subsubAgree : "",
        sg.rp_match.length ? h("span", { class: "small muted" }, ` (${sg.rp_match.join(", ")})`) : null),
      ev, h("td", { class: "small" }, sg.moon.link.length ? fmt(BT.moonYes, { w: sg.moon.link.join(" and ") }) : BT.moonNo),
      h("td", { class: "b3-acts no-print" }, view, use));
  }

  function table(r, list, slot) {
    return h("div", { class: "table-wrap" }, h("table", { class: "table data compact b3-segs" },
      h("thead", null, h("tr", null, BT.cols.map((c) => h("th", { scope: "col" }, c)))),
      h("tbody", null, list.map((sg) => {
        const tr = row(r, sg, slot);
        [...tr.children].forEach((td, i) => { if (BT.cols[i]) td.setAttribute("data-label", BT.cols[i]); });   // phone layout
        return tr;
      }))));
  }

  async function compare(t, slot) {
    clear(slot).append(spinner());
    try {
      const c = await api.birthTimeCompare(client.id, t);
      const fmtL = (x) => `${x[0]} · ${ab(x[1])} · ${ab(x[2])} · ${ab(x[3])}`;
      const close = h("button", { type: "button", class: "btn btn-small", onClick: () => clear(slot) }, BT.close);
      clear(slot).append(h("div", { class: "card b3-compare" },
        h("h4", { class: "section-title" }, fmt(BT.compareTitle, { t, r: c.recorded_time })),
        h("div", { class: "table-wrap" }, h("table", { class: "table data compact" },
          h("thead", null, h("tr", null, BT.cuspCol.map((x) => h("th", { scope: "col" }, fmt(x, { t }))))),
          h("tbody", null, c.cusps.map((x) => h("tr", { class: x.sub_changed ? "b3-chg" : null },
            h("th", { scope: "row" }, String(x.cusp)), h("td", null, fmtL(x.recorded)), h("td", { class: x.changed ? "strong" : null }, fmtL(x.candidate))))))),
        h("p", { class: "small" }, c.planets_moved.length ? fmt(BT.moved, { list: c.planets_moved.map((p) => `${p.planet} ${p.recorded_house}→${p.candidate_house}`).join(", ") }) : BT.noneMoved),
        h("p", { class: "small" }, fmt(BT.moon, { r: c.moon.recorded.map(ab).join(" · "), c: c.moon.candidate.map(ab).join(" · ") })),
        h("p", { class: "small" }, fmt(BT.balance, { r: `${c.balance.recorded.lord} ${c.balance.recorded.years}y ${c.balance.recorded.months}m`, c: `${c.balance.candidate.lord} ${c.balance.candidate.years}y ${c.balance.candidate.months}m` })),
        h("details", { class: "tech-work" }, h("summary", null, fmt(BT.drawn, { t })),
          h("div", { class: "charts" }, chartFigures({ chart: c.chart, input: c.input, extras: c.extras }, client._style || "north"))),
        h("div", { class: "actions b1-left" }, close)));
    } catch (e) { clear(slot).append(notice("error", e.message)); }
  }

  function render(r) {
    const slot = h("div");
    const ranked = [...r.segments].sort((a, b) => a.rank - b.rank);
    const top = ranked.slice(0, 15);
    const rec = r.segments.find((x) => x.recorded);
    if (rec && !top.includes(rec)) top.push(rec);
    const rp = r.rp;
    clear(out).append(h("p", { class: "small b3-intro" }, r.intro),
      h("div", { class: "notice b2-m-begin" }, r.plain.join(" ")),
      h("div", { class: "card b3-rp" }, h("h4", null, BT.rpTitle),
        h("p", { class: "small" }, rp.rp.map((x) => `${x.key} ${x.planet}${x.replaces ? ` (${fmt(BT.forPlanet, { p: x.replaces })})` : ""}`).join(" · "),
          rp.retrograde.length ? h("span", { class: "muted" }, ` · ${fmt(BT.retro, { list: rp.retrograde.join(", ") })}`) : null),
        h("p", { class: "small muted" }, `${BT.rpNote} ${fmt(BT.segmentsFound, { n: r.segments.length, s: r.seconds, m: `${String(rp.moment.local).slice(0, 16).replace("T", " ")}, ${rp.place.label}` })}`)),
      h("h3", { class: "section-title" }, BT.ranked), table(r, top, slot), slot,
      h("details", { class: "tech-work" }, h("summary", null, fmt(BT.all, { n: r.segments.length })),
        h("div", { class: "tech-body" }, table(r, r.segments, slot))),
      h("details", { class: "tech-work" }, h("summary", null, BT.method),
        h("div", { class: "tech-body" }, h("ul", { class: "small" }, BT.methodItems.map((x) => h("li", null, x))))),
      h("p", { class: "small muted" }, fmt(BT.useNote, { t: (ranked[0] || {}).suggest || "" })));
  }

  const form = h("form", { class: "card form no-print", novalidate: true },
    h("div", { class: "field" }, h("label", { for: span.id }, BT.span), span, h("small", { class: "hint" }, BT.spanHint)),
    h("fieldset", null, h("legend", null, BT.events), h("p", { class: "small muted" }, BT.eventsHint), evBox,
      h("div", { class: "actions b1-left" }, addBtn)),
    msg, h("div", { class: "actions" }, go));
  form.addEventListener("submit", (ev) => { ev.preventDefault(); run(); });

  let loaded = false;
  async function load() {
    if (loaded) return;
    loaded = true;
    clear(root).append(spinner());
    try {
      catalog = await api.events();
      sensitive = !!catalog.sensitive_enabled;
    } catch (e) { clear(root).append(notice("error", e.message)); loaded = false; return; }
    clear(root).append(h("h3", { class: "section-title" }, fmt(BT.title, { name: client.name })),
      h("p", { class: "small muted" }, fmt(BT.recorded, { d: client.birth_date, t: client.birth_time })),
      form, out);
  }
  return { root, load };
}
