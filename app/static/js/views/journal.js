// Journal tab: every answered question for this client, saved in data/clients.sqlite (automatically, or
// with "Save to journal" when autosave is off in Settings). Entries show the answer exactly as it was
// given; outcomes are recorded by the astrologer and compared with the engine's windows by date only.
import { api } from "../api.js";
import { clear, fmtIso, h, notice, spinner } from "../util.js";
import { friendlyBlock, readingFriendly } from "./predict.js";
import { shareButton } from "./sharecard.js";
import { matchingBlock, matchingCard } from "./matching.js";

const SOURCE_LABEL = { ask: "Ask", predictions: "Predictions", horary: "Horary", "ask-next": "Ask next", muhurat: "Muhurat", matching: "Matching" };
const OUTCOME_LABEL = { happened: "Happened", not_happened: "Did not happen", too_early: "Too early to say", "": "Not recorded" };
const GROUP = { YES: "yes", CONDITIONAL_LEAN_YES: "yes", CONDITIONAL_BALANCED: "uncertain", CONDITIONAL_LEAN_NO: "no",
                CONDITIONAL_NEGATIVE: "no", NO: "no", READING: "reading", MUHURAT: "muhurat", MATCHING: "matching" };
const GROUP_LABEL = { yes: "Leaning yes", uncertain: "Uncertain", no: "Leaning no", postdiction: "Postdiction (past event)", reading: "General reading", muhurat: "Muhurat window", matching: "Marriage matching" };
const PILL = { yes: "v-yes", uncertain: "v-cond", no: "v-no", postdiction: "v-cond", reading: "v-cond", muhurat: "v-cond", matching: "v-cond" };
const groupOf = (e) => (String(e.verdict_code || "").startsWith("POSTDICTION") ? "postdiction" : GROUP[e.verdict_code] || "uncertain");
const range = (s, e) => `${fmtIso(s)} – ${fmtIso(e)}`;
const today = () => new Date().toISOString().slice(0, 10);

/** Where the recorded date fell, in words. */
export function windowWords(e) {
  switch (e.window_check) {
    case "primary": return `Inside the predicted primary window (${range(e.primary_start, e.primary_end)}).`;
    case "secondary": return "Inside a secondary window given at the time.";
    case "outside": return e.primary_start ? `Outside the windows given (primary window was ${range(e.primary_start, e.primary_end)}).` : "Outside the windows given.";
    case "no_window": return "No timing window was given with this answer, so there is nothing to compare the date with.";
    default: return "";
  }
}

/** The small note under an answer: "Saved to the Journal" or a "Save to journal" button (autosave off). */
export function journalNote(j, cid, onSaved) {
  if (!j || cid == null) return null;
  const box = h("span", { class: "b1-jnote small", role: "status", "aria-live": "polite" });
  if (j.error) { box.append(h("span", { class: "muted" }, j.error)); return box; }
  if (j.saved) { box.append(h("span", { class: "muted" }, "✓ Saved to this client's Journal")); return box; }
  const btn = h("button", { type: "button", class: "btn btn-small" }, "Save to journal");
  btn.addEventListener("click", async () => {
    btn.disabled = true;
    try {
      const r = await api.journalSave(cid, j.draft);
      clear(box).append(h("span", { class: "muted" }, "✓ Saved to this client's Journal"));
      if (onSaved) onSaved(r);
    } catch (e) { btn.disabled = false; clear(box).append(btn, " ", h("span", { class: "muted" }, e.message)); }
  });
  box.append(btn);
  return box;
}

/** Journal note + Share card button, shown under every answer. */
export function answerTools({ journal, cid, analysis, paragraphs, question, client }) {
  return h("div", { class: "b1-tools no-print" }, journalNote(journal, cid),
    analysis ? shareButton(() => ({ analysis, paragraphs: typeof paragraphs === "function" ? paragraphs() : paragraphs, question, client })) : null);
}

export function journalPanel(client) {
  const cid = client.id;
  const summary = h("div", { class: "b1-track" });
  const q = h("input", { type: "search", placeholder: "Search questions…", "aria-label": "Search the journal" });
  const fTopic = h("select", { "aria-label": "Topic" });
  const fVerdict = h("select", { "aria-label": "Verdict" }, h("option", { value: "" }, "Any verdict"),
    Object.entries(GROUP_LABEL).map(([k, v]) => h("option", { value: k }, v)));
  const fOutcome = h("select", { "aria-label": "Outcome" }, h("option", { value: "*" }, "Any outcome"),
    Object.entries(OUTCOME_LABEL).map(([k, v]) => h("option", { value: k }, v)));
  const filters = h("div", { class: "b1-filters" }, q, fTopic, fVerdict, fOutcome);
  const auto = h("p", { class: "small muted" });
  const list = h("div", { class: "b1-jlist" });
  const root = h("div", { class: "b1-journal no-print" },
    h("h3", { class: "section-title" }, `Question journal — ${client.name}`),
    auto, summary, filters, list);
  let entries = [], loaded = false;
  const full = new Map();

  function renderSummary(s) {
    const n = (x) => h("strong", null, String(x));
    const rate = s.window_rate != null
      ? h("p", { class: "small" }, "Happened inside a predicted window: ", n(s.happened_in_primary + s.happened_in_secondary),
          ` of ${s.outcomes_recorded} recorded outcomes (${s.window_rate}%). Counted only from the outcomes you record; it is not a measure of the method.`)
      : h("p", { class: "small muted" }, `No percentage is shown until at least ${s.min_outcomes_for_rate} outcomes (happened / did not happen) are recorded.`);
    clear(summary).append(h("div", { class: "card b1-track-card" },
      h("h4", { class: "fr-label" }, "Track record for this client"),
      h("ul", { class: "b1-counts" },
        h("li", null, n(s.answered), " answered"),
        h("li", null, n(s.outcomes_recorded), " outcomes recorded"),
        h("li", null, n(s.happened_in_primary), " happened in the primary window"),
        h("li", null, n(s.happened_in_secondary), " in a secondary window"),
        h("li", null, n(s.happened_outside + s.happened_no_window), " happened outside a window"),
        h("li", null, n(s.did_not_happen), " did not happen"),
        s.too_early ? h("li", null, n(s.too_early), " too early to say") : null),
      rate));
  }

  function fillTopics() {
    const cur = fTopic.value;
    const cats = [...new Set(entries.map((e) => e.category || "Other"))].sort();
    clear(fTopic).append(h("option", { value: "" }, "Any topic"), cats.map((c) => h("option", { value: c }, c)));
    if (cats.includes(cur)) fTopic.value = cur;
  }

  function visible() {
    const t = q.value.trim().toLowerCase();
    return entries.filter((e) => (!t || `${e.question} ${e.event_label} ${e.verdict_phrase} ${e.outcome_note}`.toLowerCase().includes(t))
      && (!fTopic.value || (e.category || "Other") === fTopic.value)
      && (!fVerdict.value || groupOf(e) === fVerdict.value)
      && (fOutcome.value === "*" || (e.outcome || "") === fOutcome.value));
  }

  function renderList() {
    const xs = visible();
    clear(list);
    if (!entries.length) {
      list.append(h("div", { class: "empty" }, h("p", { class: "empty-title" }, "No saved questions yet"),
        h("p", { class: "muted small" }, "Answers from Predictions, Ask and Horary for this client appear here.")));
      return;
    }
    if (!xs.length) { list.append(notice("info", "No entries match these filters.")); return; }
    list.append(h("p", { class: "small muted" }, `${xs.length} of ${entries.length} entries, newest first.`),
      h("ul", { class: "b1-entries" }, xs.map(entryRow)));
  }

  function entryRow(e) {
    const g = groupOf(e);
    const bodyId = `b1-j${e.id}`;
    const body = h("div", { class: "b1-jbody", id: bodyId, hidden: true });
    const head = h("button", { type: "button", class: "b1-jhead", "aria-expanded": "false", "aria-controls": bodyId },
      h("span", { class: "b1-jdate small muted" }, fmtIso(e.created_at, { time: true })),
      h("span", { class: "b1-jq" }, e.question || e.event_label),
      h("span", { class: "b1-jmeta" },
        h("span", { class: `pill ${PILL[g]}` }, e.verdict_phrase),
        h("span", { class: "pill" }, SOURCE_LABEL[e.source] || e.source),
        e.primary_start ? h("span", { class: "small muted b1-nw" }, range(e.primary_start, e.primary_end)) : null,
        e.outcome ? h("span", { class: `pill ${e.outcome === "happened" ? "v-yes" : e.outcome === "not_happened" ? "v-no" : ""}` },
          OUTCOME_LABEL[e.outcome]) : null));
    head.addEventListener("click", async () => {
      const open = head.getAttribute("aria-expanded") === "true";
      head.setAttribute("aria-expanded", String(!open));
      body.hidden = open;
      if (!open && !body.dataset.loaded) { body.dataset.loaded = "1"; await fillBody(e, body); }
    });
    return h("li", { class: "card b1-entry" }, head, body);
  }

  async function fillBody(e, body) {
    clear(body).append(spinner());
    let f = full.get(e.id);
    if (!f) {
      try { f = await api.journalEntry(cid, e.id); full.set(e.id, f); } catch (err) { clear(body).append(notice("error", err.message)); return; }
    }
    if (f.kind === "muhurat") { fillMuhurat(f, body); return; }
    if (f.kind === "matching") { fillMatching(f, body); return; }
    const a = f.analysis;
    const paras = { meaning: f.meaning, basis: f.basis };
    const answer = a ? (f.kind === "reading" ? readingFriendly(a, paras) : friendlyBlock(a, paras)) : notice("info", f.meaning);
    const st = f.settings || {};
    const opt = f.options || {};
    const meta = h("p", { class: "small muted" },
      `Asked ${fmtIso(f.created_at, { time: true })} in ${SOURCE_LABEL[f.source] || f.source}`,
      f.answer_source === "model" ? " · local-AI wording (checked)" : " · app's own wording",
      opt.rotation_label ? ` · about: ${opt.rotation_label}` : "",
      f.range_start ? ` · range ${fmtIso(f.range_start)} → ${fmtIso(f.range_end)}` : f.anchor_date ? ` · from ${fmtIso(f.anchor_date)}` : "",
      opt.horary ? ` · horary #${opt.horary.number}` : "",
      opt.rerun_of ? ` · asked again from entry #${opt.rerun_of}` : "",
      ` · settings: ${st.ayanamsa || "?"}, ${st.node || "?"} node, ${st.year_days || "?"}-day year`,
      st.birth_time ? ` · birth time used ${st.birth_time}` : "");
    const again = h("div", { class: "b1-again" });
    const btnAgain = h("button", { type: "button", class: "btn btn-small" }, "Ask again now");
    btnAgain.addEventListener("click", async () => {
      btnAgain.disabled = true;
      clear(again).append(spinner("Running the same question with today's date…"));
      try {
        const r = await api.journalAgain(cid, e.id);
        const na = r.kind === "reading" ? r.reading : r.analysis;
        clear(again).append(h("h4", { class: "fr-label" }, `Asked again on ${fmtIso(today())}`),
          r.kind === "reading" ? readingFriendly(na) : friendlyBlock(na),
          h("div", { class: "b1-tools" }, journalNote(r.journal, cid),
            shareButton({ analysis: na, question: f.question, client }),
            r.journal && r.journal.saved ? h("button", { type: "button", class: "btn btn-small", onClick: load }, "Refresh the list") : null));
      } catch (err) { clear(again).append(notice("error", err.message)); }
      finally { btnAgain.disabled = false; }
    });
    const btnDel = h("button", { type: "button", class: "btn btn-small btn-danger-quiet" }, "Delete");
    btnDel.addEventListener("click", async () => {
      if (!confirm(`Delete this journal entry?\n\n“${f.question}”\n\nThis cannot be undone.`)) return;
      try { await api.journalDelete(cid, e.id); full.delete(e.id); await load(); } catch (err) { alert(err.message); }
    });
    clear(body).append(meta, answer, a && a.disclaimer ? h("p", { class: "disclaimer" }, a.disclaimer) : null,
      h("div", { class: "actions b1-jactions" }, btnDel,
        a ? shareButton({ analysis: a, paragraphs: paras, question: f.question, client, when: f.created_at.slice(0, 10) }) : null,
        btnAgain),
      outcomeBox(f), again);
  }

  /** A saved Muhurat window (batch 2): shown as saved; it is not re-run and has no outcome check. */
  function fillMuhurat(f, body) {
    const btnDel = h("button", { type: "button", class: "btn btn-small btn-danger-quiet" }, "Delete");
    btnDel.addEventListener("click", async () => {
      if (!confirm(`Delete this journal entry?\n\n“${f.question}”\n\nThis cannot be undone.`)) return;
      try { await api.journalDelete(cid, f.id); full.delete(f.id); await load(); } catch (err) { alert(err.message); }
    });
    clear(body).append(h("p", { class: "small muted" }, `Saved ${fmtIso(f.created_at, { time: true })} from the Muhurat tab · ${f.verdict_technical}`),
      h("p", null, h("strong", null, "Window: "), f.timing_text),
      h("p", null, f.meaning),
      h("details", { class: "tech-work" }, h("summary", null, "Technical basis (for the astrologer)"),
        h("div", { class: "tech-body" }, h("ul", { class: "small" }, String(f.basis || "").split("\n").filter(Boolean).map((x) => h("li", null, x))))),
      h("div", { class: "actions b1-jactions" }, btnDel));
  }

  /** A saved marriage matching (batch 3): shown as saved; not re-run, no outcome check, not in the track record. */
  function fillMatching(f, body) {
    const btnDel = h("button", { type: "button", class: "btn btn-small btn-danger-quiet" }, "Delete");
    btnDel.addEventListener("click", async () => {
      if (!confirm(`Delete this journal entry?\n\n“${f.question}”\n\nThis cannot be undone.`)) return;
      try { await api.journalDelete(cid, f.id); full.delete(f.id); await load(); } catch (err) { alert(err.message); }
    });
    const st = f.settings || {};
    clear(body).append(h("p", { class: "small muted" }, `Saved ${fmtIso(f.created_at, { time: true })} from the Matching tab`,
      st.birth_time ? ` · birth time used ${st.birth_time}` : ""),
      f.analysis && f.analysis.band ? matchingBlock(f.analysis) : h("p", null, f.meaning),
      h("div", { class: "actions b1-jactions" }, btnDel,
        f.analysis && f.analysis.band ? shareButton({ analysis: matchingCard(f.analysis), question: f.question, client, when: f.created_at.slice(0, 10) }) : null));
  }

  function outcomeBox(f) {
    const uid = `b1-o${f.id}`;
    const radios = ["happened", "not_happened", "too_early"].map((v) => h("span", { class: "field check" },
      h("input", { type: "radio", name: uid, id: `${uid}-${v}`, value: v, checked: f.outcome === v }),
      h("label", { for: `${uid}-${v}` }, OUTCOME_LABEL[v])));
    const dt = h("input", { type: "date", id: `${uid}-d`, value: f.outcome_date || "", max: today() });
    const dateField = h("div", { class: "field" }, h("label", { for: `${uid}-d` }, "When did it happen?"), dt);
    const note = h("textarea", { id: `${uid}-n`, rows: "2", maxlength: "2000" }, f.outcome_note || "");
    const msg = h("div", { class: "form-msg", role: "status", "aria-live": "polite" });
    const res = h("p", { class: "b1-wcheck" }, f.outcome === "happened" ? windowWords(f) : "");
    const save = h("button", { type: "button", class: "btn btn-small btn-primary" }, "Save outcome");
    const clearBtn = h("button", { type: "button", class: "btn btn-small" }, "Clear outcome");
    const sync = () => { dateField.hidden = !radios[0].querySelector("input").checked; };
    radios.forEach((r) => r.querySelector("input").addEventListener("change", sync));
    sync();
    async function send(body) {
      clear(msg);
      try {
        const out = await api.journalOutcome(cid, f.id, body);
        Object.assign(f, out);
        const e = entries.find((x) => x.id === f.id);
        if (e) Object.assign(e, out);
        res.textContent = out.outcome === "happened" ? windowWords(out) : "";
        msg.append(notice("ok", body.outcome ? "Outcome saved." : "Outcome cleared."));
        refreshSummary();
      } catch (err) { msg.append(notice("error", err.message)); }
    }
    save.addEventListener("click", () => {
      const pick = radios.map((r) => r.querySelector("input")).find((i) => i.checked);
      if (!pick) { clear(msg).append(notice("error", "Choose Happened, Did not happen or Too early to say.")); return; }
      if (pick.value === "happened" && !dt.value) { clear(msg).append(notice("error", "Give the date it happened.")); dt.focus(); return; }
      send({ outcome: pick.value, date: pick.value === "happened" ? dt.value : null, note: note.value.trim() });
    });
    clearBtn.addEventListener("click", () => { radios.forEach((r) => { r.querySelector("input").checked = false; }); sync(); send({ outcome: "", note: note.value.trim() }); });
    return h("fieldset", { class: "b1-outcome" }, h("legend", null, "Did it happen?"),
      h("div", { class: "inline-row wrap" }, radios), dateField,
      h("div", { class: "field" }, h("label", { for: `${uid}-n` }, "Note (optional)"), note),
      h("div", { class: "actions" }, clearBtn, save), msg, res,
      h("p", { class: "small muted" }, "The check is a plain date comparison with the windows given at the time; nothing is recalculated."));
  }

  async function refreshSummary() {
    try { const r = await api.journal(cid); renderSummary(r.summary); } catch { /* keep the old counts */ }
  }

  async function load() {
    clear(list).append(spinner());
    let r;
    try { r = await api.journal(cid); } catch (e) { clear(list).append(notice("error", e.message)); return; }
    entries = r.entries;
    auto.textContent = r.autosave
      ? "Every answered question for this client is saved here automatically (switch this off in Settings → Journal)."
      : "Automatic saving is off (Settings → Journal): use “Save to journal” under an answer to keep it.";
    renderSummary(r.summary);
    fillTopics();
    renderList();
  }
  for (const el of [q, fTopic, fVerdict, fOutcome]) el.addEventListener(el === q ? "input" : "change", renderList);
  return { root, load: () => { loaded = true; return load(); }, isLoaded: () => loaded };
}
