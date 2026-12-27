// Transits: sidereal positions of the nine planets at a chosen moment, with sign / star / sub lords
// and (for a client) the natal Placidus house each transiting planet falls in.
import { api } from "../api.js";
import { placeInput } from "../placeinput.js";
import { ab, clear, fmtIso, h, notice, prettyDms, spinner } from "../util.js";

let seq = 0;
const th = (...xs) => h("tr", null, xs.map((x) => h("th", { scope: "col" }, x)));

export function transitsPanel(client) {
  const uid = ++seq;
  let place = null;
  let clientId = client ? client.id : null;
  const when = h("input", { id: `tr-when${uid}`, type: "datetime-local", step: "1" });
  const pi = placeInput({ label: "Place (for the local time)", id: `tr-place${uid}`,
    onPick: (p) => { place = { label: p.label, lat: p.lat, lon: p.lon, tz: p.tz }; } });
  const clientSel = client ? null : h("select", { id: `tr-client${uid}` }, h("option", { value: "" }, "— none (no natal houses) —"));
  const out = h("div", { class: "transit-out", "aria-live": "polite" });
  const go = h("button", { type: "submit", class: "btn btn-primary" }, "Show positions");

  async function run() {
    const body = {};
    if (when.value) body.datetime = when.value.length === 16 ? `${when.value}:00` : when.value;
    if (place) Object.assign(body, { lat: place.lat, lon: place.lon, tz: place.tz, label: place.label });
    const id = client ? client.id : (clientSel.value ? Number(clientSel.value) : null);
    if (id != null) body.client_id = id;
    clear(out).append(spinner("Computing positions…"));
    let r;
    try { r = await api.transits(body); } catch (e) { clear(out).append(notice("error", e.message)); return; }
    clear(out).append(
      h("p", { class: "muted small" }, `${fmtIso(r.moment, { time: true, seconds: true })} at ${r.place.label} · ${r.ayanamsa}, ${r.node} node`
        + (r.client ? ` · natal houses of ${r.client.name}` : "")),
      h("div", { class: "table-wrap" }, h("table", { class: "table data" },
        h("caption", null, "Transit positions (sidereal)"),
        h("thead", null, th("Planet", "Longitude", "Sign", "Degree", "Nakshatra", "Pada", "Sign L", "Star L", "Sub L", "Natal house", "Retro")),
        h("tbody", null, r.positions.map((p) => h("tr", null,
          h("th", { scope: "row" }, p.planet), h("td", { class: "mono" }, prettyDms(p.longitude_dms)), h("td", null, p.sign),
          h("td", { class: "mono" }, prettyDms(p.degree_in_sign_dms)), h("td", null, p.nakshatra), h("td", { class: "num" }, p.pada),
          h("td", null, ab(p.sign_lord)), h("td", null, ab(p.star_lord)), h("td", { class: "strong" }, ab(p.sub_lord)),
          h("td", { class: "num strong" }, p.natal_house != null ? String(p.natal_house) : "–"),
          h("td", { class: p.retrograde && p.planet !== "Rahu" && p.planet !== "Ketu" ? "retro" : "muted" },
            p.retrograde && p.planet !== "Rahu" && p.planet !== "Ketu" ? "R" : "–")))))));
  }

  const form = h("form", { class: "card form no-print", novalidate: true },
    h("div", { class: "grid-3" },
      h("div", { class: "field" }, h("label", { for: `tr-when${uid}` }, "Date and time (local at the place)"), when,
        h("small", { class: "hint" }, "Empty = now.")),
      pi.root,
      clientSel ? h("div", { class: "field" }, h("label", { for: `tr-client${uid}` }, "Natal houses of"), clientSel) : null),
    h("div", { class: "actions" }, go));
  form.addEventListener("submit", (ev) => { ev.preventDefault(); run(); });

  let loaded = false;
  async function load() {
    if (loaded) return;
    loaded = true;
    try { const s = (await api.settings()).settings; place = { ...s.rp_place }; pi.input.value = place.label; } catch { /* default */ }
    if (clientSel) {
      try { (await api.clients()).clients.forEach((c) => clientSel.append(h("option", { value: String(c.id) }, c.name))); } catch { /* none */ }
    }
    run();
  }
  return { root: h("div", { class: "transits" },
    h("p", { class: "muted small" }, "Engine-computed positions (Swiss Ephemeris, the same ayanamsa and node settings as the charts). In Predictions, the Sun/Moon transit refinement (§9.5) is applied automatically inside the PRIMARY window."),
    form, out), load };
}

export async function transitsView() {
  const p = transitsPanel(null);
  p.load();
  return h("section", { class: "page" }, h("div", { class: "page-head" }, h("div", null, h("h1", null, "Transits"),
    h("p", { class: "muted" }, "Sidereal positions of the nine planets for any moment; choose a client to see the natal house of each."))), p.root);
}
