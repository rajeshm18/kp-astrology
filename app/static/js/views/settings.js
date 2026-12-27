// Settings page: calculation defaults, default chart style, ruling-planet place.
import { api } from "../api.js";
import { setAnswerSetting, setUiLang } from "../i18n.js";
import { guest } from "../site.js";
import { placeInput } from "../placeinput.js";
import { clear, coordsText, h, notice, storageSet } from "../util.js";
import { currentTheme, themeCards } from "../theme.js";

const AYAN_LABEL = {
  kp_new: "KP New (Balachandran)", kp_old: "KP Old (Swiss Ephemeris Krishnamurti)",
  kp_vp291: "KP VP291 (Swiss Ephemeris)", lahiri: "Lahiri", custom: "Custom (fixed value)",
};

export async function settingsView() {
  const { settings: s, options } = await api.settings();
  const sel = (id, opts, value, labels = {}) => h("select", { id }, opts.map((o) =>
    h("option", { value: String(o), selected: String(o) === String(value) }, labels[o] || String(o))));

  const ayan = sel("s-ayan", options.ayanamsa, s.ayanamsa, AYAN_LABEL);
  const custom = h("input", { id: "s-custom", type: "number", step: "any", min: 0, max: 40,
                              value: s.custom_value ?? "", inputmode: "decimal" });
  const customField = h("div", { class: "field" }, h("label", { for: "s-custom" }, "Custom ayanamsa (degrees)"), custom);
  const node = sel("s-node", options.node, s.node, { mean: "Mean node", true: "True node" });
  const nut = h("input", { id: "s-nut", type: "checkbox", checked: !!s.ayanamsa_nutation });
  const sens = h("input", { id: "s-sens", type: "checkbox", checked: !!s.show_sensitive_events });
  const jAuto = h("input", { id: "s-jauto", type: "checkbox", checked: s.journal_autosave !== false });
  const year = sel("s-year", options.year_days, s.year_days,
    { 365.2425: "365.2425 days (tropical)", 365.25: "365.25 days (Julian)", 360: "360 days (savana)" });
  const style = sel("s-style", options.chart_style, s.chart_style, { north: "North Indian", south: "South Indian" });
  let rpPlace = { ...s.rp_place };
  const rpInfo = h("p", { class: "muted small" });
  const showRp = () => { rpInfo.textContent = `${coordsText(rpPlace.lat, rpPlace.lon)} · ${rpPlace.tz}`; };
  showRp();
  const place = placeInput({ label: "Place for ruling planets", value: rpPlace.label, id: "s-rp",
    onPick: (p) => { rpPlace = { label: p.label, lat: p.lat, lon: p.lon, tz: p.tz }; showRp(); } });

  // Local AI (LM Studio) - wording / question understanding only
  const llmOn = h("input", { id: "s-llm-on", type: "checkbox", checked: s.llm_enabled !== false });
  const llmUrl = h("input", { id: "s-llm-url", type: "url", value: s.llm_base_url || "", maxlength: "200", spellcheck: "false" });
  // model: a drop-down of what LM Studio has right now (filled below); until then only the saved model is listed
  const llmModel = h("select", { id: "s-llm-model" }, h("option", { value: s.llm_model || "" }, s.llm_model || "(none)"));
  const llmModelNote = h("small", { class: "hint", "aria-live": "polite" });
  const modelNotes = {};
  const showModelNote = () => { llmModelNote.textContent = modelNotes[llmModel.value] || ""; };
  llmModel.addEventListener("change", showModelNote);
  const llmLang = sel("s-llm-lang", options.llm_language || ["english", "hinglish", "auto"], s.llm_language || "english",
    { english: "English", hinglish: "Hinglish advice paragraph", hindi: "हिन्दी (Hindi)", kannada: "ಕನ್ನಡ (Kannada)",
      auto: "Follow the question's language" });
  const uiLangSel = sel("s-ui-lang", options.ui_language || ["en", "hi", "kn"], s.ui_language || "en",
    { en: "English", hi: "हिन्दी (Hindi)", kn: "ಕನ್ನಡ (Kannada)" });
  const indicAi = h("input", { id: "s-indic-ai", type: "checkbox", checked: !!s.llm_indic_wording });
  const repAstro = h("input", { id: "s-rep-astro", type: "text", maxlength: "200", value: s.report_astrologer || "" });
  const repBiz = h("input", { id: "s-rep-biz", type: "text", maxlength: "200", value: s.report_business || "" });
  const repContact = h("input", { id: "s-rep-contact", type: "text", maxlength: "300", value: s.report_contact || "" });
  const llmInfo = h("p", { class: "muted small" }, "Checking LM Studio…");
  api.llmStatus().then((st) => {
    if (st.reachable && st.models.length) {
      const rank = (m) => (m.tested ? 0 : m.recommended ? 1 : 2);
      const list = st.models.slice().sort((a, b) => rank(a) - rank(b) || a.id.localeCompare(b.id));
      llmModel.replaceChildren(...list.map((m) => {
        modelNotes[m.id] = `${m.id}: ${m.note || ""}${m.state === "loaded" ? " · loaded in LM Studio now" : ""}.`;
        return h("option", { value: m.id }, `${m.id}${m.recommended ? " (recommended)" : ""}${m.state === "loaded" ? " — loaded now" : ""}`);
      }));
      llmModel.value = st.model;                 // the saved model, or the one used in its place if it was deleted
      showModelNote();
    }
    llmInfo.textContent = st.reachable
      ? `LM Studio reachable · ${st.models.length} model(s) to choose from.${st.fallback_from ? ` The saved model “${st.fallback_from}” is no longer in LM Studio, so “${st.model}” is being used — press Save settings to keep it.` : ""}`
      : `LM Studio not reachable at ${st.base_url}, so the list cannot be shown. ${st.hint || ""}`;
  }).catch(() => { llmInfo.textContent = "Could not check LM Studio."; });

  const syncCustom = () => { customField.hidden = ayan.value !== "custom"; };
  ayan.addEventListener("change", syncCustom);
  syncCustom();

  const themeMsg = h("div", { class: "small", role: "status", "aria-live": "polite" });
  const themeGrid = themeCards((ok, t) => {
    themeMsg.textContent = ok ? `${t.name} saved.` : `${t.name} applied, but it could not be saved.`;
  });
  themeGrid.setAttribute("aria-labelledby", "s-theme-label");
  themeGrid.removeAttribute("aria-label");

  const msg = h("div", { class: "form-msg", "aria-live": "polite" });
  const field = (id, label, input, hint) => h("div", { class: "field" }, h("label", { for: id }, label), input,
    hint ? h("small", { class: "hint" }, hint) : null);

  const form = h("form", { class: "card form", novalidate: true },
    h("fieldset", null, h("legend", null, "Calculation"),
      h("div", { class: "grid-2" },
        field("s-ayan", "Ayanamsa", ayan), customField,
        field("s-node", "Rahu / Ketu", node),
        field("s-year", "Dasha year length", year)),
      h("div", { class: "field check" }, nut, h("label", { for: "s-nut" }, "Include nutation in the ayanamsa"),
        h("small", { class: "hint" }, "On: sidereal = true longitude − (mean ayanamsa + nutation), as Swiss Ephemeris does. The difference is at most about 17″."))),
    h("fieldset", null, h("legend", null, "Display"),
      h("div", { class: "field" }, h("span", { class: "label", id: "s-theme-label" }, "Theme"),
        themeGrid,
        h("small", { class: "hint" }, "Applies at once and is saved straight away. Screen only: printing and the PDF report always stay plain black on white. The Dark mode button is available with Classic Slate."),
        themeMsg),
      field("s-style", "Default chart style", style, "The North/South toggle on a chart also remembers your last choice on this computer.")),
    h("fieldset", { hidden: true, style: "display:none" }, h("legend", null, "Languages"),   // English-only: switches hidden
      h("div", { class: "grid-2" },
        field("s-ui-lang", "Menus language", uiLangSel),
        field("s-llm-lang", "Client answers language", llmLang)),
      h("small", { class: "hint" }, "Menus: buttons, tabs, headings and help texts. Client answers: everything the client reads — answers, dates, Today, Muhurat reasons, booklet, matching, share card, PDF. The technical working and data tables always stay in English."),
      h("div", { class: "field check" }, indicAi, h("label", { for: "s-indic-ai" }, "Let the local AI word Hindi/Kannada answers"),
        h("small", { class: "hint" }, "Off by default: Hindi and Kannada answers use the app's own checked wording. When on, the local AI writes them and every draft is checked; the app's own wording is shown if a draft fails."))),
    h("fieldset", null, h("legend", null, "Ruling planets"), place.root, rpInfo),
    h("fieldset", null, h("legend", null, "Predictions"),
      h("div", { class: "field check" }, sens, h("label", { for: "s-sens" }, "Offer sensitive events (Longevity Threat)"),
        h("small", { class: "hint" }, "Off by default. When off, these events are not listed and the API refuses them."))),
    h("fieldset", null, h("legend", null, "Journal"),
      h("div", { class: "field check" }, jAuto, h("label", { for: "s-jauto" }, "Save every answered question to the client's Journal automatically"),
        h("small", { class: "hint" }, "On by default. When off, each answer shows a “Save to journal” button instead." + (guest ? " Kept only for your guest session." : " Saved in data\\clients.sqlite on this computer.")))),
    h("fieldset", { hidden: !!guest, style: guest ? "display:none" : null }, h("legend", null, "Local AI (Ask tab)"),
      h("div", { class: "field check" }, llmOn, h("label", { for: "s-llm-on" }, "Use the local AI for typed questions"),
        h("small", { class: "hint" }, "The AI only understands the question and words the answer; verdicts and dates always come from the rules. Everything stays on this computer.")),
      h("div", { class: "grid-2" },
        field("s-llm-url", "LM Studio server URL", llmUrl, "Must be this computer: 127.0.0.1, localhost or ::1."),
        field("s-llm-model", "Model", h("div", null, llmModel, llmModelNote), "The list shows every chat model in your LM Studio right now. “(recommended)” = tested with this app, or its name states 12B parameters or more. If the chosen model is later deleted, the app switches to the best one still there.")),
      llmInfo),
    h("fieldset", null, h("legend", null, "PDF report header"),
      h("div", { class: "grid-2" },
        field("s-rep-astro", "Astrologer name", repAstro),
        field("s-rep-biz", "Business / practice name", repBiz),
        field("s-rep-contact", "Contact line", repContact, "Printed at the top of every PDF report (address, phone, e-mail)."))),
    msg,
    h("div", { class: "actions" }, h("button", { type: "submit", class: "btn btn-primary" }, "Save settings")));

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    clear(msg);
    const body = {
      ayanamsa: ayan.value, custom_value: ayan.value === "custom" && custom.value !== "" ? Number(custom.value) : null,
      node: node.value, ayanamsa_nutation: nut.checked, year_days: Number(year.value), chart_style: style.value,
      rp_place: rpPlace, show_sensitive_events: sens.checked,
      llm_enabled: llmOn.checked, llm_base_url: llmUrl.value.trim(), llm_model: llmModel.value.trim(),
      llm_language: llmLang.value, ui_language: uiLangSel.value, llm_indic_wording: indicAi.checked,
      report_astrologer: repAstro.value.trim(), report_business: repBiz.value.trim(), report_contact: repContact.value.trim(),
      theme: currentTheme(),
      journal_autosave: jAuto.checked,
    };
    if (!body.llm_model) { msg.append(notice("error", "Enter a model name for the local AI.")); llmModel.focus(); return; }
    if (body.ayanamsa === "custom" && body.custom_value === null) {
      msg.append(notice("error", "Enter the custom ayanamsa value in degrees.")); custom.focus(); return;
    }
    try {
      await api.saveSettings(body);
      storageSet("kp.chartStyle", body.chart_style);
      setAnswerSetting(body.llm_language);
      setUiLang(body.ui_language);
      msg.append(notice("ok", "Settings saved. Charts opened from now on use them."));
    } catch (e) {
      msg.append(notice("error", e.message));
    }
  });

  // My places: coordinates the astrologer saved for a place (from the client form)
  const mine = h("div", { class: "card my-places" }, h("h2", null, "My places"),
    h("p", { class: "muted small" }, "Your own coordinates for a place, saved from the client form (“Remember these coordinates for this place”). The place search offers them first, marked “My place”."));
  const mineList = h("div");
  mine.append(mineList);
  async function loadMine() {
    let r;
    try { r = await api.myPlaces(); } catch (e) { clear(mineList).append(notice("error", e.message)); return; }
    clear(mineList);
    if (!r.places.length) { mineList.append(h("p", { class: "small" }, "No saved places yet.")); return; }
    mineList.append(h("div", { class: "table-wrap" }, h("table", { class: "table compact" },
      h("thead", null, h("tr", null, ["Place", "Coordinates", "Time zone", ""].map((x) => h("th", { scope: "col" }, x)))),
      h("tbody", null, r.places.map((p) => h("tr", null, h("td", null, p.label), h("td", { class: "nw" }, coordsText(p.lat, p.lon)),
        h("td", null, p.tz || "–"),
        h("td", null, h("button", { type: "button", class: "btn btn-small btn-danger-quiet", "aria-label": `Remove ${p.label}`,
          onClick: async () => {
            if (!confirm(`Remove the saved coordinates for “${p.label}”? Clients already saved keep their coordinates.`)) return;
            try { await api.deleteMyPlace(p.my_place_id); } catch (e) { alert(e.message); }
            loadMine();
          } }, "Remove"))))))));
  }
  loadMine();
  return h("section", { class: "page narrow" }, h("div", { class: "page-head" }, h("h1", null, "Settings")), form,
    h("div", { class: "section-title" }, mine));
}
