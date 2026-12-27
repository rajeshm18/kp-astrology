// Family tab: relatives linked to this client — other saved clients (with their own chart) or people
// without birth details ("no chart"). A link made from one client shows on the other client's Family tab
// too, with the relation turned round. "Ask about them" uses the relative's own chart when there is one;
// "Check from <client>'s chart too" reads them from THIS chart with the existing KP rotation for the
// relation. The two verdicts are shown side by side, labelled by chart, and never combined.
import { api } from "../api.js";
import { clear, fmtIso, h, notice, spinner, storageSet } from "../util.js";
import { friendlyBlock, readingFriendly } from "./predict.js";
import { answerTools } from "./journal.js";

const ord = (n) => `${n}${n % 100 >= 11 && n % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th")}`;
const G = (g) => (/^m/i.test(g || "") ? "Male" : /^f/i.test(g || "") ? "Female" : "");

export function familyPanel(client) {
  const root = h("div", { class: "b1-family no-print" });
  const formSlot = h("div");
  const cards = h("div", { class: "b1-fgrid" });
  let data = null, catalog = null, others = null;

  async function events() { if (!catalog) catalog = await api.events(); return catalog; }

  function rotationText(r) {
    if (!r.rotation) {
      return r.has_chart
        ? `No KP rotation is defined for this link${r.relation === "brother" || r.relation === "sister" ? " until elder or younger is chosen" : ""} — only ${r.name}'s own chart can be used.`
        : `No KP rotation is defined for this link${r.relation === "brother" || r.relation === "sister" ? " until elder or younger is chosen" : ""}, so ${r.name} cannot be asked about yet — edit the link.`;
    }
    return `From ${client.name}'s chart: ${ord(r.rotation.house)} house taken as their 1st (${r.rotation.label}).`;
  }

  // ---------------------------------------------------------------- compare / ask panel
  async function askBox(r, slot, withOwn) {
    const cat = await events();
    const card = slot.closest(".b1-fcard");
    if (card) card.classList.add("is-wide");             // the answers need the full row
    const sel = h("select", { "aria-label": "Question topic" },
      cat.categories.filter((c) => c.events.length).map((c) => h("optgroup", { label: c.category },
        c.events.map((e) => h("option", { value: e.id }, e.label)))),
      h("optgroup", { label: "Overview" }, h("option", { value: "general_reading" }, "General life reading")));
    const go = h("button", { type: "button", class: "btn btn-primary btn-small" }, "Analyse");
    const out = h("div", { class: "b1-compare", "aria-live": "polite" });
    const evOf = (id) => cat.categories.flatMap((c) => c.events).find((e) => e.id === id);
    go.addEventListener("click", async () => {
      const id = sel.value, ev = evOf(id), label = ev ? ev.label : "General life reading";
      const cols = [];
      if (withOwn && r.has_chart) cols.push({ title: `From ${r.name}'s own chart`, cid: r.relative_id, who: { id: r.relative_id, name: r.name },
        body: { question: `${label} (asked about ${r.name} from ${client.name}'s Family tab)` } });
      if (r.rotation) {
        const body = { rotation: { relation: r.rotation.id }, question: `About ${r.name} (${r.relation_label}): ${label}` };
        if (ev && ev.needs_gender && G(r.gender)) body.gender = G(r.gender);
        cols.push({ title: `From ${client.name}'s chart — rotated (${ord(r.rotation.house)} house as 1st)`, cid: client.id, who: client, body });
      }
      if (!cols.length) { clear(out).append(notice("info", rotationText(r))); return; }
      go.disabled = true;
      clear(out).append(spinner("Applying the rules…"));
      const blocks = await Promise.all(cols.map(async (c) => {
        try {
          const reading = id === "general_reading";
          const res = reading ? await api.reading(c.cid, c.body) : await api.predict(c.cid, { ...c.body, event_id: id });
          const a = reading ? res.reading : res.analysis;
          return h("section", { class: "b1-col" }, h("h3", { class: "section-title" }, c.title),
            reading ? readingFriendly(a) : friendlyBlock(a), h("p", { class: "disclaimer" }, a.disclaimer),
            answerTools({ journal: res.journal, cid: c.cid, analysis: a, question: c.body.question, client: c.who }));
        } catch (e) {
          return h("section", { class: "b1-col" }, h("h3", { class: "section-title" }, c.title), notice("error", e.message));
        }
      }));
      go.disabled = false;
      clear(out).append(h("div", { class: blocks.length > 1 ? "b1-cols" : "" }, blocks),
        blocks.length > 1 ? h("p", { class: "small muted" }, "Two separate readings from two charts. They are shown side by side and are not combined into one verdict.") : null,
        h("p", { class: "small muted" }, "Each answer is saved in the Journal of the chart it comes from."));
    });
    clear(slot).append(h("div", { class: "card b1-askbox" },
      h("div", { class: "inline-row wrap" }, h("label", { class: "small" }, "Question about ", h("strong", null, r.name), ": "), sel, go),
      r.rotation && !withOwn ? h("p", { class: "small muted" }, rotationText(r)) : null, out));
    sel.focus();
  }

  // ---------------------------------------------------------------- card
  function card(r) {
    const slot = h("div");
    const f = r.facts || {};
    const facts = r.has_chart ? (f.error ? h("p", { class: "small muted" }, `Chart: ${f.error}`) : h("dl", { class: "kv b1-facts" },
      h("dt", null, "Lagna"), h("dd", null, f.lagna || "–"),
      h("dt", null, "Moon star"), h("dd", null, f.moon_star || "–"),
      h("dt", null, "Dasha now"), h("dd", null, (f.dasha || []).length
        ? `${f.dasha.slice(0, 2).map((p) => p.lord).join(" – ")} (until ${fmtIso(f.dasha[Math.min(1, f.dasha.length - 1)].end)})` : "outside the cycle")))
      : h("p", { class: "small" }, h("span", { class: "pill" }, "no chart"), " Birth details not saved", r.gender ? ` · ${G(r.gender) || r.gender}` : "");
    const btns = [];
    if (r.has_chart) {
      btns.push(h("a", { class: "btn btn-small", href: `#/clients/${r.relative_id}`, onClick: () => storageSet("kp.chartTab", "charts") }, "Open chart"));
      btns.push(h("a", { class: "btn btn-small btn-primary", href: `#/clients/${r.relative_id}`, onClick: () => storageSet("kp.chartTab", "ask"),
        title: `Opens ${r.name}'s Ask tab` }, "Ask about them"));
      if (r.rotation) btns.push(h("button", { type: "button", class: "btn btn-small", onClick: () => askBox(r, slot, true) },
        `Check from ${client.name.split(/\s+/)[0]}'s chart too`));
    } else {
      btns.push(h("button", { type: "button", class: "btn btn-small btn-primary", disabled: !r.rotation, onClick: () => askBox(r, slot, false) }, "Ask about them"));
    }
    if (r.direction === "own") btns.push(h("button", { type: "button", class: "btn btn-small", onClick: () => openForm(r) }, "Edit"));
    btns.push(h("button", { type: "button", class: "btn btn-small btn-danger-quiet", onClick: async () => {
      if (!confirm(`Remove the family link between ${client.name} and ${r.name}?${r.has_chart ? " Both client records stay." : ""}`)) return;
      try { await api.familyDelete(client.id, r.link_id); load(); } catch (e) { alert(e.message); }
    } }, "Remove link"));
    return h("article", { class: "card b1-fcard" },
      h("div", { class: "b1-fhead" }, h("h4", null, r.name), h("span", { class: "pill v-cond" }, r.relation_label)),
      facts,
      h("p", { class: "small muted" }, rotationText(r)),
      r.direction === "reverse" ? h("p", { class: "small muted" }, `Linked from ${r.name}'s Family tab.`) : null,
      r.notes ? h("p", { class: "small" }, r.notes) : null,
      h("div", { class: "actions b1-left" }, btns), slot);
  }

  // ---------------------------------------------------------------- add / edit form
  async function openForm(edit = null) {
    if (!others) {
      try { others = (await api.clients()).clients.filter((c) => c.id !== client.id); } catch { others = []; }
    }
    const uid = `b1f${Date.now()}`;
    const rel = h("select", { id: `${uid}-r` }, data.relations.map((x) => h("option", { value: x.id }, x.label)));
    const label = h("input", { id: `${uid}-l`, type: "text", maxlength: "60", placeholder: "e.g. cousin, uncle" });
    const labelField = h("div", { class: "field" }, h("label", { for: `${uid}-l` }, "Label for “other”"), label);
    const kindSaved = h("input", { type: "radio", name: `${uid}-k`, id: `${uid}-ks`, value: "saved", checked: true });
    const kindNone = h("input", { type: "radio", name: `${uid}-k`, id: `${uid}-kn`, value: "none" });
    const who = h("select", { id: `${uid}-w` }, others.length ? others.map((c) => h("option", { value: String(c.id) }, `${c.name} · ${fmtIso(c.birth_date)}`))
      : h("option", { value: "" }, "— no other saved clients —"));
    const name = h("input", { id: `${uid}-n`, type: "text", maxlength: "200" });
    const gender = h("select", { id: `${uid}-g` }, h("option", { value: "" }, "not known"), h("option", { value: "Female" }, "Female"), h("option", { value: "Male" }, "Male"));
    const rot = h("select", { id: `${uid}-ro` });
    const notes = h("input", { id: `${uid}-no`, type: "text", maxlength: "1000" });
    const savedBox = h("div", { class: "field" }, h("label", { for: `${uid}-w` }, "Saved client"), who,
      h("small", { class: "hint" }, "Their lagna, Moon star and dasha come from their own chart."));
    const noneBox = h("div", { class: "grid-2" },
      h("div", { class: "field" }, h("label", { for: `${uid}-n` }, "Name"), name),
      h("div", { class: "field" }, h("label", { for: `${uid}-g` }, "Gender (for childbirth questions)"), gender));
    const msg = h("div", { class: "form-msg", "aria-live": "polite" });
    const syncRot = (keep) => {
      const def = data.relations.find((x) => x.id === rel.value);
      clear(rot).append(def.rotations.map((x) => h("option", { value: x.id }, `${x.label} — ${ord(x.house)} house as 1st`)),
        h("option", { value: "" }, "None — use their own chart only"));
      rot.value = keep !== undefined ? keep : (def.default_rotation || "");
      labelField.hidden = rel.value !== "other";
    };
    const syncKind = () => { savedBox.hidden = !kindSaved.checked; noneBox.hidden = kindSaved.checked; };
    rel.addEventListener("change", () => syncRot());
    kindSaved.addEventListener("change", syncKind); kindNone.addEventListener("change", syncKind);
    if (edit) {
      rel.value = edit.relation; label.value = edit.label || "";
      if (edit.has_chart) who.value = String(edit.relative_id); else { kindNone.checked = true; name.value = edit.name; gender.value = G(edit.gender); }
      notes.value = edit.notes || "";
      syncRot(edit.stored_rotation || "");
    } else syncRot();
    syncKind();
    const save = h("button", { type: "submit", class: "btn btn-primary" }, edit ? "Save link" : "Add relative");
    const cancel = h("button", { type: "button", class: "btn", onClick: () => clear(formSlot) }, "Cancel");
    const form = h("form", { class: "card form b1-fform", novalidate: true },
      h("h3", { class: "section-title" }, edit ? `Edit link — ${edit.name}` : "Add a relative"),
      h("div", { class: "grid-2" },
        h("div", { class: "field" }, h("label", { for: `${uid}-r` }, `Relation to ${client.name}`), rel), labelField),
      h("fieldset", null, h("legend", null, "Who"),
        h("div", { class: "inline-row wrap" },
          h("span", { class: "field check" }, kindSaved, h("label", { for: kindSaved.id }, "A saved client (has a chart)")),
          h("span", { class: "field check" }, kindNone, h("label", { for: kindNone.id }, "No chart (name only)")))),
      savedBox, noneBox,
      h("div", { class: "field" }, h("label", { for: `${uid}-ro` }, `Reading them from ${client.name}'s chart`), rot,
        h("small", { class: "hint" }, "Uses the app's existing KP rotation for the relation. For a brother or sister choose elder or younger; for a son or daughter, the order of birth.")),
      h("div", { class: "field" }, h("label", { for: `${uid}-no` }, "Note (optional)"), notes),
      msg, h("div", { class: "actions" }, cancel, save));
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      clear(msg);
      const body = { relation: rel.value, rotation: rot.value, label: label.value.trim(), notes: notes.value.trim() };
      if (kindSaved.checked) {
        if (!who.value) { msg.append(notice("error", "There is no other saved client to link — choose “No chart”.")); return; }
        body.relative_id = Number(who.value);
      } else {
        if (!name.value.trim()) { msg.append(notice("error", "Type the relative's name.")); name.focus(); return; }
        body.name = name.value.trim(); body.gender = gender.value || null;
      }
      try {
        if (edit) await api.familyUpdate(client.id, edit.link_id, body); else await api.familyAdd(client.id, body);
        clear(formSlot); load();
      } catch (e) { msg.append(notice("error", e.message)); }
    });
    clear(formSlot).append(form);
    rel.focus();
  }

  async function load() {
    clear(cards).append(spinner());
    try { data = await api.family(client.id); } catch (e) { clear(cards).append(notice("error", e.message)); return; }
    others = null;
    clear(cards);
    if (!data.relatives.length) {
      cards.append(h("div", { class: "empty" }, h("p", { class: "empty-title" }, "No relatives linked yet"),
        h("p", { class: "muted small" }, "Link a spouse, parent, child or sibling — a saved client, or someone without birth details.")));
    } else cards.append(...data.relatives.map(card));
  }

  root.append(h("h3", { class: "section-title" }, `Family of ${client.name}`),
    h("p", { class: "small muted" }, "Relatives with their own saved chart are judged from that chart. Anyone can also be read from this client's chart by the KP rotation for the relation (spouse 7th, mother 4th, father 9th, first child 5th, …). Timing then follows this client's dasha."),
    h("div", { class: "actions b1-left" }, h("button", { type: "button", class: "btn", onClick: () => openForm() }, "+ Add a relative")),
    formSlot, cards);
  return { root, load };
}
