// Client list and the add / edit birth-data form.
import { api } from "../api.js";
import { placeInput } from "../placeinput.js";
import { clear, coordsText, debounce, fmtDate, formatDMS, h, notice, parseCoord, spinner } from "../util.js";
import { takePrefill } from "./birthtime.js";
import { BT, fmt } from "../content/batch3_strings.js";

// ------------------------------------------------------------------ confirm dialog
export function confirmDialog(title, message, okText = "Delete") {
  return new Promise((resolve) => {
    const dlg = h("dialog", { class: "dialog", "aria-labelledby": "dlg-title" },
      h("h2", { id: "dlg-title" }, title),
      h("p", null, message),
      h("div", { class: "actions" },
        h("button", { type: "button", class: "btn", onClick: () => dlg.close("cancel") }, "Cancel"),
        h("button", { type: "button", class: "btn btn-danger", onClick: () => dlg.close("ok") }, okText)));
    dlg.addEventListener("close", () => { resolve(dlg.returnValue === "ok"); dlg.remove(); });
    document.body.append(dlg);
    dlg.showModal();
    dlg.querySelector(".btn").focus();       // default focus on Cancel
  });
}

// ------------------------------------------------------------------ list
export async function clientList() {
  const tbody = h("tbody");
  const count = h("p", { class: "muted small", "aria-live": "polite" });
  const search = h("input", { type: "search", id: "client-search", placeholder: "Search by name, place or notes",
                              autocomplete: "off" });
  const area = h("div", { class: "list-area" });

  async function load() {
    let data;
    try { data = await api.clients(search.value); } catch (e) {
      clear(area).append(notice("error", e.message)); return;
    }
    const rows = data.clients;
    if (!rows.length) {
      clear(area).append(search.value
        ? notice("info", "No clients match this search.")
        : h("div", { class: "empty" },
            h("p", { class: "empty-title" }, "No clients yet"),
            h("p", { class: "muted" }, "Add a client’s birth details to cast a KP chart."),
            h("a", { class: "btn btn-primary", href: "#/clients/new" }, "Add the first client")));
      count.textContent = "";
      return;
    }
    count.textContent = `${rows.length} client${rows.length === 1 ? "" : "s"}`;
    clear(tbody);
    for (const c of rows) {
      tbody.append(h("tr", null,
        h("td", null, h("a", { href: `#/clients/${c.id}`, class: "strong" }, c.name)),
        h("td", null, fmtDate(c.birth_date)),
        h("td", { class: "mono" }, c.birth_time),
        h("td", null, c.place || coordsText(c.lat, c.lon)),
        h("td", { class: "row-actions" },
          h("a", { class: "btn btn-small", href: `#/clients/${c.id}` }, "Chart"),
          h("a", { class: "btn btn-small", href: `#/clients/${c.id}/edit` }, "Edit"),
          h("button", { type: "button", class: "btn btn-small btn-danger-quiet",
            "aria-label": `Delete ${c.name}`,
            onClick: async () => {
              if (!(await confirmDialog("Delete client?", `“${c.name}” and their birth details will be removed permanently. This cannot be undone.`))) return;
              try { await api.deleteClient(c.id); load(); } catch (e) { area.prepend(notice("error", e.message)); }
            } }, "Delete"))));
    }
    clear(area).append(h("div", { class: "table-wrap" }, h("table", { class: "table clients" },
      h("thead", null, h("tr", null, h("th", null, "Name"), h("th", null, "Birth date"), h("th", null, "Time"),
        h("th", null, "Place"), h("th", null, h("span", { class: "sr-only" }, "Actions")))), tbody)));
  }

  search.addEventListener("input", debounce(load, 150));
  area.append(spinner());
  load();
  return h("section", { class: "page" },
    h("div", { class: "page-head" },
      h("h1", null, "Clients"),
      h("a", { class: "btn btn-primary", href: "#/clients/new" }, "+ New client")),
    h("div", { class: "toolbar" },
      h("label", { for: "client-search", class: "sr-only" }, "Search clients"), search, count),
    area);
}

// ------------------------------------------------------------------ form
function field(id, label, input, hint) {
  return h("div", { class: "field" },
    h("label", { for: id }, label), input,
    hint ? h("small", { class: "hint", id: `${id}-hint` }, hint) : null);
}

let tzOptions = null;
function tzDatalist() {
  if (!tzOptions) {
    let zones = [];
    try { zones = Intl.supportedValuesOf("timeZone"); } catch { /* old browser */ }
    tzOptions = h("datalist", { id: "tz-list" }, zones.map((z) => h("option", { value: z })));
  }
  return tzOptions.cloneNode(true);
}

export async function clientForm(id) {
  let c = { name: "", gender: "", birth_date: "", birth_time: "", place: "", lat: "", lon: "", tz: "",
            utc_offset: "", notes: "" };
  if (id !== null) c = await api.client(id);
  // batch 3: a time handed over by the Birth time tab ("Use this time") - shown filled in, saved only by Save
  const pre = id !== null ? takePrefill(id) : null;
  if (pre) c = { ...c, birth_time: pre.time };

  const inp = (name, attrs = {}) => h("input", { id: `f-${name}`, name, value: c[name] ?? "", ...attrs });
  const name = inp("name", { type: "text", required: true, maxlength: 200, autocomplete: "off" });
  const gender = h("select", { id: "f-gender", name: "gender" },
    ["", "Male", "Female", "Other"].map((g) => h("option", { value: g, selected: (c.gender || "") === g }, g || "—")));
  const date = inp("birth_date", { type: "date", required: true, min: "1800-01-01", max: "2200-12-31" });
  const time = inp("birth_time", { type: "time", required: true, step: 1, "aria-describedby": "f-birth_time-hint" });
  const lat = inp("lat", { type: "number", required: true, step: "any", min: -90, max: 90, inputmode: "decimal" });
  const lon = inp("lon", { type: "number", required: true, step: "any", min: -180, max: 180, inputmode: "decimal" });
  // the same coordinates in degrees-minutes(-seconds) with N/S, E/W; both forms are kept in sync
  const latDms = h("input", { id: "f-lat-dms", type: "text", autocomplete: "off", spellcheck: "false", placeholder: "e.g. 13°00′ N" });
  const lonDms = h("input", { id: "f-lon-dms", type: "text", autocomplete: "off", spellcheck: "false", placeholder: "e.g. 77°35′ E" });
  const syncDms = (dec, dms, kind) => {
    dms.setCustomValidity("");
    dms.value = dec.value !== "" && Number.isFinite(Number(dec.value)) ? formatDMS(Number(dec.value), kind) : "";
  };
  const syncDec = (dec, dms, kind) => {
    if (!dms.value.trim()) return;
    try {
      const v = parseCoord(dms.value, kind);
      dec.value = String(Math.round(v * 1e7) / 1e7);
      dms.setCustomValidity("");
      dms.value = formatDMS(v, kind);
    } catch (e) { dms.setCustomValidity(e.message); dms.reportValidity(); }
  };
  lat.addEventListener("input", () => syncDms(lat, latDms, "lat"));
  lon.addEventListener("input", () => syncDms(lon, lonDms, "lon"));
  latDms.addEventListener("change", () => syncDec(lat, latDms, "lat"));
  lonDms.addEventListener("change", () => syncDec(lon, lonDms, "lon"));
  syncDms(lat, latDms, "lat");
  syncDms(lon, lonDms, "lon");
  const remember = h("input", { id: "f-remember", type: "checkbox" });
  const tz = inp("tz", { type: "text", list: "tz-list", autocomplete: "off", spellcheck: "false",
                         placeholder: "e.g. Asia/Kolkata" });
  const offset = inp("utc_offset", { type: "text", placeholder: "e.g. +5:53:20", autocomplete: "off",
                                     "aria-describedby": "f-utc_offset-hint" });
  const notes = h("textarea", { id: "f-notes", name: "notes", rows: 3, maxlength: 10000 }, c.notes || "");
  const place = placeInput({ label: "Birth place", value: c.place || "", id: "f-place",
    onPick: (p) => { lat.value = p.lat; lon.value = p.lon; tz.value = p.tz; syncDms(lat, latDms, "lat"); syncDms(lon, lonDms, "lon");
      remember.checked = false; } });
  const msg = h("div", { class: "form-msg" });
  const save = h("button", { type: "submit", class: "btn btn-primary" }, id === null ? "Save and open chart" : "Save changes");

  const form = h("form", { class: "card form", novalidate: true },
    pre ? notice("info", fmt(BT.prefillNotice, { t: pre.time, r: pre.recorded })) : null,
    h("fieldset", null, h("legend", null, "Person"),
      h("div", { class: "grid-2" },
        field("f-name", "Name", name),
        field("f-gender", "Gender (optional)", gender))),
    h("fieldset", null, h("legend", null, "Birth moment (local civil time)"),
      h("div", { class: "grid-2" },
        field("f-birth_date", "Date", date),
        field("f-birth_time", "Time (24-hour, with seconds)", time, "As recorded locally, e.g. 14:30:00."))),
    h("fieldset", null, h("legend", null, "Birth place"),
      place.root,
      h("div", { class: "grid-2" },
        field("f-lat-dms", "Latitude (degrees minutes seconds, N/S)", latDms, "Type e.g. 13°00′ N, 13 00 N or 13N00."),
        field("f-lat", "Latitude (decimal, N +, S −)", lat),
        field("f-lon-dms", "Longitude (degrees minutes seconds, E/W)", lonDms, "Type e.g. 77°35′ E, 77 35 E or 77E35."),
        field("f-lon", "Longitude (decimal, E +, W −)", lon)),
      h("p", { class: "hint coord-hint" }, "A cusp's sub-sub lord can change with a difference of one arc-minute in latitude or longitude — when comparing with another KP program, use exactly the coordinates its atlas uses."),
      h("div", { class: "field check" }, remember, h("label", { for: "f-remember" }, "Remember these coordinates for this place (My places)"),
        h("small", { class: "hint" }, "Saved in this app's client database. The place search then offers them first, marked “My place”, for future clients.")),
      field("f-tz", "Time zone (IANA)", tz),
      tzDatalist(),
      field("f-utc_offset", "Override UTC offset (optional)", offset,
        "Leave empty to use the time zone’s historical rules. For births in India before ~1955 the recorded " +
        "time may be local mean or city time — e.g. Bombay time +4:51, Calcutta time +5:53:20 — and during " +
        "1942–45 war time +6:30 was used in places. Enter the offset that applied to the recorded time; it " +
        "overrides the time zone.")),
    h("fieldset", null, h("legend", null, "Notes"), field("f-notes", "Notes (optional)", notes)),
    msg,
    h("div", { class: "actions" },
      h("a", { class: "btn", href: id === null ? "#/" : `#/clients/${id}` }, "Cancel"), save));

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    clear(msg);
    if (!form.checkValidity()) {
      const bad = form.querySelector(":invalid");
      msg.append(notice("error", `Please check “${bad.labels?.[0]?.textContent || bad.name}”.`));
      bad.focus();
      return;
    }
    for (const [dec, dms, kind] of [[lat, latDms, "lat"], [lon, lonDms, "lon"]]) {
      if (dms.value.trim()) {
        try { dec.value = String(Math.round(parseCoord(dms.value, kind) * 1e7) / 1e7); } catch (e2) {
          msg.append(notice("error", e2.message)); dms.focus(); return;
        }
      }
    }
    if (!tz.value.trim() && !offset.value.trim()) {
      msg.append(notice("error", "Enter a time zone or a manual UTC offset."));
      tz.focus();
      return;
    }
    const t = time.value.length === 5 ? `${time.value}:00` : time.value;
    const body = {
      name: name.value, gender: gender.value || null, birth_date: date.value, birth_time: t,
      place: place.input.value.trim(), lat: Number(lat.value), lon: Number(lon.value), tz: tz.value.trim(),
      utc_offset: offset.value.trim() || null, notes: notes.value,
    };
    save.disabled = true;
    try {
      if (remember.checked && body.place) {
        await api.saveMyPlace({ label: body.place, lat: body.lat, lon: body.lon, tz: body.tz });
      }
      const out = id === null ? await api.createClient(body) : await api.updateClient(id, body);
      location.hash = `#/clients/${out.id}`;
    } catch (e) {
      msg.append(notice("error", e.message));
      save.disabled = false;
    }
  });

  setTimeout(() => name.focus(), 0);
  return h("section", { class: "page narrow" },
    h("div", { class: "page-head" }, h("h1", null, id === null ? "New client" : `Edit — ${c.name}`)),
    form);
}
