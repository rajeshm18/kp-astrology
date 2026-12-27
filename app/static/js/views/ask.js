// Ask tab: a typed question answered through the LOCAL language model (LM Studio).
// The model only maps the question to defined events and words the answer; every verdict box,
// date and timing table below comes from the rule engine's analysis (same components as Predictions).
// Conversation history lives in memory only (this page); each answered question is saved to the client's
// question journal by the server (Settings → Journal; see views/journal.js).
import { api } from "../api.js";
import { guest, here } from "../site.js";
import { clear, fmtIso, h, notice, spinner } from "../util.js";
import { friendlyBlock, postdictionBox, readingFriendly, renderAnalysis, renderReading, technical, timingBlock,
         verdictBox } from "./predict.js";
import { attachAnswer, recordAnalysis } from "../session.js";
import { askNextBlock } from "./asknext.js";
import { journalNote } from "./journal.js";
import { shareButton } from "./sharecard.js";
import { answerLang, loc } from "../i18n.js";
import { openerBlock, trackerBlock } from "./explore.js";

const STATE_TEXT = {
  ready: ["ok", "Local AI ready"], idle: ["warn", "Local AI starting"], starting: ["warn", "Local AI starting — loading the model…"],
  not_running: ["bad", "Local AI not running"], model_missing: ["bad", "Model not found"], disabled: ["off", "Local AI switched off"],
  unknown: ["off", "Checking local AI…"],
};
if (guest) for (const s of Object.values(STATE_TEXT)) s[1] = s[1].replace("Local AI", "AI").replace("local AI", "AI");
const STAGE_TEXT = { interpreting: "Understanding the question…", analysing: "Applying the KP rules…", wording: "Wording the answer…" };
const ord = (n) => `${n}${n % 100 >= 11 && n % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th")}`;

let askSeq = 0;

/** client: the client (null = standalone quick horary); horary(): horary parameters when the subject is a horary chart. */
export function askPanel(client, { goPredictions, horary = null } = {}) {
  const uid = ++askSeq;
  const cid = client ? client.id : null;
  const dot = h("span", { class: "ai-dot ai-off", "aria-hidden": "true" });
  const stText = h("strong", null, STATE_TEXT.unknown[1]);
  const stHint = h("span", { class: "small muted" });
  const recheck = h("button", { type: "button", class: "btn btn-small" }, "Check again");
  const status = h("div", { class: "ai-status card", role: "status", "aria-live": "polite" }, dot, stText, stHint, recheck);

  const q = h("textarea", { id: `ask-q${uid}`, rows: "2", maxlength: "1000", placeholder: "e.g. When will I get married?  ·  Will I get a promotion in the next 2 years?  ·  shaadi kab hogi" });
  const go = h("button", { type: "submit", class: "btn btn-primary" }, "Ask");
  const clearBtn = h("button", { type: "button", class: "btn" }, "Clear conversation");
  const form = h("form", { class: "card form ask-form no-print", novalidate: true },
    h("div", { class: "field" }, h("label", { for: `ask-q${uid}` }, "Your question"), q,
      h("small", { class: "hint" }, guest ? `Answered by a cloud AI from the rule engine's analysis, up to ${guest.ai_per_day} questions a day. The AI never decides the verdict or the dates. Ctrl+Enter to ask.`
        : "Answered by the local AI on this computer from the rule engine's analysis. The AI never decides the verdict or the dates. Ctrl+Enter to ask.")),
    h("div", { class: "actions" }, clearBtn, go));
  const turns = h("div", { class: "ask-turns", "aria-live": "polite" });

  let state = "unknown", previous = [], busy = false, catalog = null, loaded = false;

  function setStatus(st) {
    state = st.state;
    const [cls, txt] = STATE_TEXT[state] || STATE_TEXT.unknown;
    dot.className = `ai-dot ai-${cls}`;
    stText.textContent = txt + (st.model && state !== "disabled" ? ` · ${st.model}` : "");
    stHint.textContent = st.hint ? ` — ${st.hint}` : "";
  }

  async function refresh(warm = true) {
    let st;
    try { st = await api.llmStatus(); } catch (e) { setStatus({ state: "not_running", hint: e.message }); return; }
    setStatus(st);
    if (warm && st.state === "idle") {          // just-in-time load: ask LM Studio to load the model now
      setStatus({ ...st, state: "starting", hint: "first load takes about 15–30 s" });
      try { setStatus(await api.llmWarmup()); } catch (e) { setStatus({ state: "not_running", hint: e.message }); }
    }
  }
  recheck.addEventListener("click", () => refresh(true));

  async function events() {
    if (!catalog) catalog = await api.events();
    return catalog;
  }

  // ---------------------------------------------------------------- correction / topic picker
  async function topicPicker(question, items, note) {
    const cat = await events();
    const box = h("div", { class: "card ask-fix" });
    const rows = [];
    const mkRow = (it) => {
      const sel = h("select", { "aria-label": "Topic" },
        h("option", { value: "" }, "— choose a topic —"),
        cat.categories.filter((c) => c.events.length).map((c) => h("optgroup", { label: c.category },
          c.events.map((e) => h("option", { value: e.id }, e.label)))),
        h("optgroup", { label: "Overview" }, h("option", { value: "general_reading" }, "General life reading")));
      const cusp = h("select", { "aria-label": "Primary cusp" }, h("option", { value: "" }, "cusp: auto (8A)"),
        Array.from({ length: 12 }, (_, i) => h("option", { value: String(i + 1) }, `${ord(i + 1)} cusp (8C override)`)));
      const anchor = h("input", { type: "date", "aria-label": "From date" });
      const range = h("input", { type: "number", min: "0.25", max: "30", step: "0.25", value: "5", "aria-label": "Range in years" });
      const gender = h("select", { "aria-label": "Chart gender" }, h("option", { value: "" }, "gender: from client"),
        h("option", { value: "Female" }, "Female"), h("option", { value: "Male" }, "Male"));
      const about = h("select", { "aria-label": "Question is about" }, h("option", { value: "" }, "about: self"),
        (cat.relations || []).map((r) => h("option", { value: r.id }, `${r.label} (${ord(r.house)} as 1st)`)));
      if (it) {
        if (it.topic && it.topic !== "unsupported" && it.topic !== "explain_previous") sel.value = it.topic;
        if (it.cusp_override) cusp.value = String(it.cusp_override);
        if (it.time) { anchor.value = it.time.anchor_date; range.value = String(+it.time.range_years.toFixed(4)); }
        if (it.relation && it.relation !== "custom") about.value = it.relation;
      }
      const row = h("div", { class: "ask-fix-row" }, sel, about, cusp, anchor, range, gender);
      rows.push({ sel, cusp, anchor, range, gender, about });
      return row;
    };
    const list = h("div", null, (items.length ? items : [null]).map(mkRow));
    const add = h("button", { type: "button", class: "btn btn-small" }, "+ another topic");
    add.addEventListener("click", () => { if (rows.length < 4) list.append(mkRow(null)); });
    const msg = h("div", { class: "form-msg" });
    const rerun = h("button", { type: "button", class: "btn btn-primary btn-small" }, "Re-run with these topics");
    rerun.addEventListener("click", () => {
      const override = rows.filter((r) => r.sel.value).map((r) => {
        const o = { topic: r.sel.value, range_years: Number(r.range.value || 5) };
        if (r.cusp.value) o.cusp_override = Number(r.cusp.value);
        if (r.anchor.value) o.anchor_date = r.anchor.value;
        if (r.gender.value) o.gender = r.gender.value;
        if (r.about.value) o.relation = r.about.value;
        return o;
      });
      clear(msg);
      if (!override.length) { msg.append(notice("error", "Choose at least one topic.")); return; }
      if (override.some((o) => !(o.range_years > 0 && o.range_years <= 30))) { msg.append(notice("error", "Range must be between 0.25 and 30 years.")); return; }
      run(question, override);
    });
    box.append(h("p", { class: "small" }, note || "Choose the event(s) the question is about, then re-run. The rules use the 8A grouping for the event you choose."),
      h("div", { class: "small muted ask-fix-head" }, "Topic · about · primary cusp · from · years · gender"), list, msg,
      h("div", { class: "actions" }, add, rerun));
    return box;
  }

  // ---------------------------------------------------------------- one turn
  function understoodCard(ev, question) {
    const lines = ev.items.map((it) => {
      const t = it.intent, a = it.analysis;
      const bits = [h("strong", null, it.followup ? `Follow-up: ${t.label}` : t.label)];
      if (a && a.event) bits.push(` · ${ord(a.event.cusp)} cusp (${a.event.cusp_source})`);
      if (t.time && it.kind !== "unsupported") bits.push(` · ${fmtIso(t.time.anchor_date)} → ${fmtIso(t.time.range_end)} (${t.time.description})`);
      return h("li", null, ...bits,
        t.mapping_note && !it.followup ? h("div", { class: "small muted" }, t.mapping_note) : null,
        t.time_note ? h("div", { class: "small" }, t.time_note) : null);
    });
    const fixBtn = h("button", { type: "button", class: "btn btn-small no-print" }, "Correct the mapping");
    const slot = h("div");
    fixBtn.addEventListener("click", async () => {
      fixBtn.disabled = true;
      const its = ev.items.filter((x) => !x.followup).map((x) => x.intent);
      slot.append(await topicPicker(question, its.length ? its : ev.items.map((x) => x.intent)));
    });
    return h("div", { class: "card ask-understood" },
      h("p", null, h("span", { class: "muted" }, "Understood as: "), ev.understood_as || "—"),
      h("ul", { class: "ask-intents" }, lines),
      fixBtn, slot);
  }

  function itemBlock(it) {
    const head = h("h3", { class: "ask-item-title" }, it.followup ? `Follow-up — ${it.intent.label}` : it.intent.label);
    if (it.kind === "unsupported") return { el: h("div", { class: "ask-item" }, head, notice("info", it.message)) };
    if (it.kind === "error") return { el: h("div", { class: "ask-item" }, head, notice("error", it.message,
      /gender/i.test(it.message) ? h("p", null, "Use “Correct the mapping” above and choose the chart gender.") : null)) };
    const a = it.analysis;
    const meta = h("div", { class: "ask-meta small muted" }, spinner("Wording the answer…"));
    const fr = it.kind === "event" ? friendlyBlock(a, null, it.lang) : readingFriendly(a, null, it.lang);
    fr.setProvisional("Wording the answer…");
    const parts = [head, fr, h("p", { class: "disclaimer" }, a.disclaimer), meta];
    // the full technical working (verdict box, D-B-A timing table, rule trail), collapsed
    const trail = h("div");
    let built = false;
    const tech = it.kind === "event"
      ? technical(a.postdiction ? postdictionBox(a.postdiction) : null, verdictBox(a),
          h("details", { class: "ask-timing", open: a.timing.status === "computed" && !!a.timing.primary },
            h("summary", null, "Timing table (D-B-A)"), timingBlock(a)),
          h("details", { class: "ask-trail" }, h("summary", null, "Full rule trail"), trail))
      : technical(trail);
    const fill = () => { if (!built) { built = true; trail.append(it.kind === "event" ? renderAnalysis(a, it.text, { withVerdict: false }) : renderReading(a, it.text, { withFriendly: false })); } };
    tech.addEventListener("toggle", () => { if (tech.open && it.kind !== "event") fill(); });
    tech.querySelector(".ask-trail")?.addEventListener("toggle", (ev) => { if (ev.target.open) fill(); });
    parts.push(tech);
    let streamed = "";
    const jslot = h("span");
    const el = h("div", { class: "ask-item" }, parts);
    return {
      el,
      delta(t) { streamed += t; fr.setProvisional(streamed); },
      retry(problems) {
        streamed = "";
        fr.setProvisional("The first wording did not match the analysis — rewording…");
        meta.textContent = `Rejected: ${problems.join("; ")}`;
      },
      final(ev) {
        const lp = loc(a.plain || {}, it.lang || ev.lang || answerLang());
        fr.setParagraphs(ev.paragraphs && ev.paragraphs.meaning ? ev.paragraphs
          : { meaning: a.plain ? lp.paragraph_b : ev.text, basis: a.plain ? lp.paragraph_a : "" });
        clear(meta).append(h("span", null,
          ev.source === "model"
            ? h("span", { class: "pill v-yes" }, "local-AI wording · consistency check passed")
            : h("span", { class: "pill v-cond" }, "app's own wording (local AI unavailable or rejected)"),
          ev.note ? ` ${ev.note}` : "",
          ev.first_token_seconds == null && !ev.seconds ? "" : ` · first words ${ev.first_token_seconds ?? "–"} s · ${ev.seconds} s`,
          ev.attempts > 1 && ev.source === "model" ? " · reworded once" : "",
          ev.rejected && ev.rejected.length ? h("details", { class: "ask-rejected" }, h("summary", null, "Rejected draft(s) and why"),
            h("ul", null, (ev.guard.earlier_problems || ev.guard.problems || []).map((p) => h("li", null, p))),
            ev.rejected.map((r) => h("pre", { class: "pr-pre" }, r))) : null));
        const paragraphs = ev.paragraphs && ev.paragraphs.meaning ? ev.paragraphs : null;
        if (!el.querySelector(".b1-tools")) {
          el.append(h("div", { class: "b1-tools no-print" }, jslot,
            shareButton(() => ({ analysis: a, paragraphs, question: it.question || "", client, lang: it.lang || ev.lang }))));
        }
        const nxt = askNextBlock(it.ask_next, { lang: it.lang || ev.lang, guided: it.kind === "event" ? { cid, analysis: a } : null, onPick: (x, text) => run(text, [x.request], { typed: true }),
                                                onOwn: (text) => run(text) });
        if (nxt && !el.querySelector(".eg-asknext")) el.append(nxt);
      },
      journal(j) { clear(jslot); const n = journalNote(j, cid); if (n) jslot.append(n); },
    };
  }

  async function run(question, override = null, { typed = false } = {}) {
    if (busy) return;
    busy = true; go.disabled = true;
    const stage = h("div", { class: "ask-stage" }, spinner(STAGE_TEXT.interpreting));
    const body = h("div", { class: "ask-body" }, stage);
    const turn = h("article", { class: "ask-turn" },
      h("p", { class: "ask-q" }, h("span", { class: "muted small" }, override && !typed ? "Re-run: " : "Q: "), question), body);
    turns.prepend(turn);                                   // newest question on top, right under the question box
    turn.scrollIntoView({ block: "start", behavior: "smooth" });
    const blocks = {};
    const req = { question, previous };
    if (horary) {
      const hor = horary();
      if (!hor) { clear(stage); body.append(notice("error", "Cast the horary chart first (number 1–249).")); busy = false; go.disabled = false; return; }
      req.horary = hor;
    }
    if (override) req.override = override;
    if (override && typed) req.origin = "ask-next";        // a follow-up chip (question journal source)
    try {
      await api.askStream(cid, req, async (ev) => {
        if (ev.type === "stage") { clear(stage).append(spinner(STAGE_TEXT[ev.stage] || "Working…")); }
        else if (ev.type === "json" && ev.status === "unavailable") {
          setStatus(ev.llm || { state: ev.state });
          clear(body).append(notice("info", ev.message, goPredictions ? h("p", null,
            h("button", { type: "button", class: "btn btn-small", onClick: goPredictions }, "Open the Predictions tab")) : null));
        } else if (ev.type === "needs_topic") {
          clear(stage);
          body.append(notice("info", ev.message), await topicPicker(question, []));
        } else if (ev.type === "understood") {
          clear(stage);
          body.append(understoodCard(ev, question));
          for (const it of ev.items) {
            it.question = question;
            it.lang = ev.lang || null;
            const b = itemBlock(it); blocks[it.index] = b; body.append(b.el);
            if (it.analysis) b.entry = recordAnalysis(cid, { kind: it.kind === "event" ? "event" : "reading", title: `${it.intent.label}${req.horary ? ` (horary #${req.horary.number})` : ""} — asked: ${question}`, analysis: it.analysis, text: it.text });
          }
          const analysed = ev.items.filter((x) => x.analysis && !x.followup);
          if (analysed.length) {
            previous = analysed.map((x) => ({ topic: x.intent.topic, cusp_override: x.intent.cusp_override || null,
              cusp_option: x.intent.cusp_option || null, gender: x.intent.gender || null,
              anchor_date: x.intent.time.anchor_date, range_years: x.intent.time.range_years,
              relation: x.intent.relation || null,
              event_date: x.intent.event_date || null, event_date_precision: x.intent.event_date_precision || null,
              rotation_house: x.intent.relation === "custom" ? x.intent.rotation_house : null }));
          }
          if (ev.items.some((x) => x.kind === "unsupported" && !/no analysis on screen/.test(x.message))) {
            body.append(h("p", { class: "small" }, goPredictions ? h("button", { type: "button", class: "btn btn-small", onClick: goPredictions }, "Open Predictions → Custom event") : null));
          }
          body.append(stage);
        } else if (ev.type === "delta") { blocks[ev.index] && blocks[ev.index].delta(ev.text); }
        else if (ev.type === "retry") { blocks[ev.index] && blocks[ev.index].retry(ev.problems); }
        else if (ev.type === "answer") { if (blocks[ev.index]) { blocks[ev.index].final(ev); attachAnswer(blocks[ev.index].entry, ev); } }
        else if (ev.type === "journal") { blocks[ev.index] && blocks[ev.index].journal && blocks[ev.index].journal(ev); }
        else if (ev.type === "error") { clear(stage); body.append(notice("error", ev.message)); refresh(false); }
        else if (ev.type === "done") { clear(stage); }
      });
    } catch (e) {
      clear(stage); body.append(notice("error", e.message));
    } finally {
      busy = false; go.disabled = false;
      body.append(h("div", { class: "ask-again no-print" },
        h("span", { class: "ask-again-label" }, "Want to know more?"),
        h("button", { type: "button", class: "btn btn-primary", onClick: () => { form.scrollIntoView({ block: "center", behavior: "smooth" }); q.focus({ preventScroll: true }); } }, "✎ Ask another question"),
        opener ? h("button", { type: "button", class: "btn", onClick: () => opener.scrollIntoView({ block: "start", behavior: "smooth" }) }, "Choose a different topic") : null));
    }
  }

  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const text = q.value.trim();
    if (!text) { q.focus(); return; }
    q.value = "";
    run(text);
  });
  q.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); form.requestSubmit(); } });
  clearBtn.addEventListener("click", () => { clear(turns); previous = []; });

  const opener = cid != null ? openerBlock(cid, (text, request) => run(text, [request], { typed: true })) : null;
  const root = h("div", { class: "ask" },
    status,
    h("p", { class: "muted small" }, "Ask in English or Hinglish. The AI maps your question to the defined events and words the answer; the verdict, cusp, dates and timing are the rule engine's and are shown above each answer. ",
      cid != null
        ? here("Each answered question is saved in this client's Journal tab on this computer (automatic unless switched off in Settings → Journal); the conversation itself is kept only on this page.")
        : "Quick-horary questions without a client are kept only on this page — nothing is saved."),
    opener,
    cid != null ? trackerBlock(cid, (text, request) => run(text, [request], { typed: true })) : null,
    form, turns);
  const load = () => { if (!loaded) { loaded = true; refresh(true); } else refresh(false); };
  return {
    root, load,
    /** Run a follow-up (an "Ask next" chip): shown as if typed, answered from its engine request. */
    ask: (text, request) => { load(); run(text, request ? [request] : null, { typed: true }); },
    /** Put a ready-made question in the box (Discover / What we offer). */
    prefill: (text) => { q.value = text; q.focus(); q.scrollIntoView({ block: "center" }); },
  };
}
