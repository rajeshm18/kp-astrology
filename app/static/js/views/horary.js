// Horary (prashna): number 1-249, moment of judgement, place, question. Used inside a client's chart
// view (with saved records) and as the standalone "Quick horary" page. The cast chart is judged with
// the same Predictions and Ask panels as a natal chart (subject = the horary chart).
import { api } from "../api.js";
import { placeInput } from "../placeinput.js";
import { ab, clear, coordsText, fmtIso, h, notice, prettyDms, spinner, storageGet } from "../util.js";
import { askPanel } from "./ask.js";
import { chartFigures, cuspsTable, planetsTable } from "./chart.js";
import { predictionsPanel } from "./predict.js";

let seq = 0;

function nowLocal(tz) {
  // current wall-clock time at the place, "YYYY-MM-DDTHH:MM"
  try {
    const parts = new Intl.DateTimeFormat("en-CA", { timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(new Date());
    const g = (t) => parts.find((p) => p.type === t).value;
    return `${g("year")}-${g("month")}-${g("day")}T${g("hour")}:${g("minute")}`;
  } catch { return ""; }
}

export function horaryPanel(client) {
  const uid = ++seq;
  const cid = client ? client.id : null;
  let place = null;           // {label, lat, lon, tz}
  let current = null;         // horary params of the chart on screen
  const num = h("input", { id: `hz-num${uid}`, type: "number", min: "1", max: "249", step: "1", inputmode: "numeric", required: true });
  const when = h("input", { id: `hz-when${uid}`, type: "datetime-local", step: "1" });
  const nowBtn = h("button", { type: "button", class: "btn btn-small" }, "Now");
  const question = h("textarea", { id: `hz-q${uid}`, rows: "2", maxlength: "1000", placeholder: "The question or event, in the querent's words (kept with the record)" });
  const placeInfo = h("p", { class: "muted small" });
  const pi = placeInput({ label: "Place of judgement", id: `hz-place${uid}`, onPick: (p) => { place = { label: p.label, lat: p.lat, lon: p.lon, tz: p.tz }; showPlace(); } });
  const showPlace = () => { placeInfo.textContent = place ? `${coordsText(place.lat, place.lon)} · ${place.tz}` : ""; };
  nowBtn.addEventListener("click", () => { when.value = place ? nowLocal(place.tz) : ""; });

  const msg = h("div", { class: "form-msg", "aria-live": "polite" });
  const cast = h("button", { type: "submit", class: "btn btn-primary" }, "Cast horary chart");
  const save = client ? h("button", { type: "button", class: "btn", disabled: true }, "Save to client") : null;
  const out = h("div", { class: "horary-out" });
  const records = h("div", { class: "horary-records" });

  const params = () => {
    const n = Number(num.value);
    if (!Number.isInteger(n) || n < 1 || n > 249) return null;
    const p = { number: n, question: question.value.trim() };
    if (when.value) p.datetime = when.value.length === 16 ? `${when.value}:00` : when.value;
    if (place) Object.assign(p, { lat: place.lat, lon: place.lon, tz: place.tz, label: place.label });
    return p;
  };

  async function castNow(p) {
    clear(msg);
    if (!p) { msg.append(notice("error", "Horary number must be a whole number from 1 to 249.")); return; }
    cast.disabled = true;
    clear(out).append(spinner("Casting the horary chart…"));
    let data;
    try { data = await api.horaryChart(p); } catch (e) { clear(out).append(notice("error", e.message)); cast.disabled = false; return; }
    cast.disabled = false;
    // lock the exact moment/place used, so Predictions / Ask / Save judge the same chart
    current = { ...p, datetime: data.horary.datetime, lat: data.horary.lat, lon: data.horary.lon, tz: data.horary.tz, label: data.horary.label };
    when.value = data.horary.datetime;
    if (save) save.disabled = false;
    render(data);
  }

  function render(data) {
    const c = data.chart, d = c.dasha;
    const style = storageGet("kp.chartStyle", "north") === "south" ? "south" : "north";
    const run = (data.dasha_now || []).slice(0, 3).map((x) => ab(x.lords[x.lords.length - 1])).join(" › ");
    const atJ = (d.current || []).map((x) => ab(x.lords[x.lords.length - 1])).join(" › ");
    const summary = h("div", { class: "card meta" }, h("dl", { class: "kv inline" },
      h("dt", null, "Horary number"), h("dd", null, `${c.horary.number} → ascendant ${c.cusps[0].sign} ${prettyDms(c.cusps[0].degree_in_sign_dms)} (${[c.cusps[0].sign_lord, c.cusps[0].star_lord, c.cusps[0].sub_lord].map(ab).join(" / ")})`),
      h("dt", null, "Judgement"), h("dd", null, `${fmtIso(c.moment.local, { time: true, seconds: true })} (${c.moment.timezone}) at ${data.horary.label}`),
      h("dt", null, "Dasha"), h("dd", null, `from the Moon at judgement (${d.balance.lord} balance ${d.balance.years} y ${d.balance.months} m ${Math.floor(d.balance.days)} d); at judgement ${atJ}; now ${run || "–"}`),
      data.horary.question ? [h("dt", null, "Question"), h("dd", null, data.horary.question)] : null));
    let askSec = null;
    const toAsk = (fn) => { if (askSec) { askSec.open = true; askSec.scrollIntoView({ block: "start" }); } fn(); };
    const pred = predictionsPanel(client, { horary: () => current,
      onAskNext: (text, req) => toAsk(() => ask.ask(text, req)), onAskOwn: (text) => toAsk(() => ask.ask(text, null)) });
    const ask = askPanel(client, { horary: () => current });
    const sec = (title, body, open = false, onOpen = null) => {
      const d2 = h("details", { class: "horary-sec", open }, h("summary", null, h("strong", null, title)), body);
      if (onOpen) d2.addEventListener("toggle", () => { if (d2.open) onOpen(); });
      if (open && onOpen) onOpen();
      return d2;
    };
    clear(out).append(summary,
      sec("Charts", h("div", { class: "charts charts-3" }, chartFigures(data, style)), true),
      sec("Planets & cusps", h("div", { class: "stack" }, planetsTable(c), cuspsTable(c, data.extras))),
      sec("Predictions (rules on the horary chart)", pred.root, true, pred.load),
      askSec = sec("Ask (local AI, horary chart as subject)", ask.root, false, ask.load));
  }

  async function loadRecords() {
    if (!client) return;
    let r;
    try { r = await api.horaryList(cid); } catch (e) { clear(records).append(notice("error", e.message)); return; }
    clear(records);
    if (!r.records.length) { records.append(h("p", { class: "muted small" }, "No saved horary records for this client.")); return; }
    records.append(h("div", { class: "table-wrap" }, h("table", { class: "table data compact" },
      h("caption", null, "Saved horary records"),
      h("thead", null, h("tr", null, ["#", "Moment", "Place", "Question", ""].map((x) => h("th", { scope: "col" }, x)))),
      h("tbody", null, r.records.map((x) => h("tr", null,
        h("td", { class: "num" }, String(x.number)), h("td", { class: "mono" }, fmtIso(x.moment, { time: true })),
        h("td", null, x.place), h("td", { class: "wrap" }, x.question || "–"),
        h("td", null,
          h("button", { type: "button", class: "btn btn-small", onClick: () => {
            num.value = String(x.number); question.value = x.question; when.value = x.moment;
            place = { label: x.place, lat: x.lat, lon: x.lon, tz: x.tz }; pi.input.value = x.place; showPlace();
            castNow(params());
          } }, "Open"), " ",
          h("button", { type: "button", class: "btn btn-small btn-danger", onClick: async () => {
            if (!confirm(`Delete the saved horary record #${x.number} (${x.moment})? This cannot be undone.`)) return;
            try { await api.horaryDelete(cid, x.id); } catch (e) { alert(e.message); }
            loadRecords();
          } }, "Delete"))))))));
  }

  if (save) save.addEventListener("click", async () => {
    clear(msg);
    if (!current) return;
    try {
      await api.horarySave(cid, { ...current, question: question.value.trim() });
      msg.append(notice("info", "Saved to this client's horary records."));
      loadRecords();
    } catch (e) { msg.append(notice("error", e.message)); }
  });

  const form = h("form", { class: "card form no-print", novalidate: true },
    h("div", { class: "grid-3" },
      h("div", { class: "field" }, h("label", { for: `hz-num${uid}` }, "Horary number (1–249)"), num),
      h("div", { class: "field" }, h("label", { for: `hz-when${uid}` }, "Moment of judgement (local time at the place)"),
        h("div", { class: "inline-row" }, when, nowBtn), h("small", { class: "hint" }, "Empty = now.")),
      h("div", null, pi.root, placeInfo)),
    h("div", { class: "field" }, h("label", { for: `hz-q${uid}` }, "Question / event"), question),
    msg, h("div", { class: "actions" }, save, cast));
  form.addEventListener("submit", (ev) => { ev.preventDefault(); castNow(params()); });

  let loaded = false;
  async function load() {
    if (loaded) return;
    loaded = true;
    try {
      const s = (await api.settings()).settings;
      place = { ...s.rp_place };
      pi.input.value = place.label; showPlace();
    } catch { /* keep empty: server default place is used */ }
    loadRecords();
  }
  const root = h("div", { class: "horary" },
    h("p", { class: "muted small" }, "KP horary: the ascendant is the start of sub N of the 249 table; planets are cast for the moment of judgement; the dasha runs from the Moon at that moment. Rules: CSL star lord retrograde = BLOCKED until it turns direct (§9.1A); ruling planets of the judgement moment confirm (§9.7); Moon connectivity is checked (flag only)."),
    form, records, out);
  return { root, load };
}

export async function quickHoraryView() {
  const p = horaryPanel(null);
  p.load();
  return h("section", { class: "page" },
    h("div", { class: "page-head" }, h("div", null, h("h1", null, "Quick horary"),
      h("p", { class: "muted" }, "A horary chart judged on its own (no client). Nothing here is saved — to keep a record, open a client's Horary tab."))),
    p.root);
}
