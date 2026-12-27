// "PDF report" panel for a client: pick analyses from this browser session and the parts to include,
// then download a PDF made offline by headless Edge (fallback: the browser's Print dialog).
import { guest } from "../site.js";
import { api } from "../api.js";
import { clear, fmtIso, h, notice, spinner, storageGet } from "../util.js";
import { sessionAnalyses } from "../session.js";

const PARTS = [["technical", "Include technical working (verdict box, CSL chain, D-B-A timing table) — for the astrologer"]];

export function reportPanel(client) {
  const box = h("div", { class: "card report-panel no-print", hidden: true });
  const msg = h("div", { class: "form-msg", "aria-live": "polite" });

  async function open() {
    box.hidden = !box.hidden;
    if (box.hidden) return;
    const items = sessionAnalyses(client.id);
    const checks = items.map((it) => ({ it, cb: h("input", { type: "checkbox", id: `rp-a${it.id}` }) }));
    // saved question-journal entries (fetched in full only when ticked)
    let saved = [];
    try { saved = (await api.journal(client.id)).entries.filter((e) => e.kind !== "muhurat"); } catch { saved = []; }
    const jchecks = saved.slice(0, 40).map((e) => ({ e, cb: h("input", { type: "checkbox", id: `rp-j${e.id}` }) }));
    const parts = PARTS.map(([k, label]) => ({ k, cb: h("input", { type: "checkbox", id: `rp-p-${k}`, checked: false }), label }));
    const go = h("button", { type: "button", class: "btn btn-primary" }, "Download PDF report");
    const printBtn = h("button", { type: "button", class: "btn" }, "Open printable page");
    clear(box).append(
      h("h3", null, "PDF report"),
      h("p", { class: "small muted" }, "Always included: birth details and panchang, Rasi / KP Bhava / Navamsa charts (your chosen style), planet and cusp tables, significators, four-step tables and the dasha. Tick analyses from this session or from the Journal to add them (up to 20): each shows the plain-language answer (verdict in everyday words, what it means for the client, the astrological basis, timing in plain dates, disclaimer)."),
      items.length ? h("fieldset", null, h("legend", null, "Analyses from this session"),
        checks.map(({ it, cb }) => h("div", { class: "field check" }, cb, h("label", { for: cb.id }, it.title + (it.answer ? " (with worded answer)" : "")))))
        : h("p", { class: "small" }, "No analyses yet in this session — run Predictions or Ask first if you want them in the report."),
      jchecks.length ? h("fieldset", null, h("legend", null, "Saved in the Journal"),
        jchecks.map(({ e, cb }) => h("div", { class: "field check" }, cb, h("label", { for: cb.id },
          `${fmtIso(e.created_at)} — ${e.question || e.event_label}: ${e.verdict_phrase}`)))) : null,
      h("fieldset", null, h("legend", null, "Each ticked analysis"),
        h("div", { class: "inline-row wrap" }, parts.map(({ cb, label }) => h("span", { class: "field check" }, cb, h("label", { for: cb.id }, label))))),
      msg, h("div", { class: "actions" }, printBtn, guest ? null : go));

    async function journalItems() {
      const out = [];
      for (const { e } of jchecks.filter(({ cb }) => cb.checked)) {
        const f = await api.journalEntry(client.id, e.id);
        if (!f.analysis) continue;
        out.push({ title: `${f.question || f.event_label} (journal, ${fmtIso(f.created_at)})`, kind: f.kind, analysis: f.analysis, text: "",
          answer: { text: "", source: f.answer_source, paragraphs: { meaning: f.meaning, basis: f.basis } } });
      }
      return out;
    }
    const body = async (mode) => ({
      mode, style: storageGet("kp.chartStyle", "") === "south" ? "south" : (storageGet("kp.chartStyle", "") === "north" ? "north" : (client._style || "north")),
      parts: Object.fromEntries(parts.map(({ k, cb }) => [k, cb.checked])),
      analyses: [...checks.filter(({ cb }) => cb.checked).map(({ it }) => ({ title: it.title, kind: it.kind, analysis: it.analysis, text: it.text || "",
        answer: it.answer ? { text: it.answer.text, source: it.answer.source, paragraphs: it.answer.paragraphs || null } : null })),
        ...(await journalItems())],
    });

    async function post(mode) {
      const b = await body(mode);
      if (b.analyses.length > 20) throw new Error("A report can hold at most 20 analyses — untick some.");
      const res = await fetch(`/api/clients/${encodeURIComponent(client.id)}/report`, {
        method: "POST", headers: { "Content-Type": "application/json", Accept: "application/pdf, application/json" },
        body: JSON.stringify(b) });
      return res;
    }
    go.addEventListener("click", async () => {
      clear(msg).append(spinner("Making the PDF with Microsoft Edge (offline)…"));
      go.disabled = printBtn.disabled = true;
      try {
        const res = await post("pdf");
        const type = res.headers.get("content-type") || "";
        if (res.ok && type.startsWith("application/pdf")) {
          const blob = await res.blob();
          const url = URL.createObjectURL(blob);
          const name = (/filename="([^"]+)"/.exec(res.headers.get("content-disposition") || "") || [])[1] || "KP_report.pdf";
          const a = h("a", { href: url, download: name });
          document.body.append(a); a.click(); a.remove();
          setTimeout(() => URL.revokeObjectURL(url), 60000);
          clear(msg).append(notice("ok", `PDF downloaded: ${name} (${Math.round(blob.size / 1024)} KB).`));
        } else {
          const d = await res.json().catch(() => ({}));
          if (d.status === "fallback") {
            clear(msg).append(notice("info", `Edge could not make the PDF (${d.reason}). Opening the printable page — choose “Save as PDF” in the Print dialog.`));
            window.open(d.url, "_blank");
          } else {
            clear(msg).append(notice("error", d.detail ? (typeof d.detail === "string" ? d.detail : JSON.stringify(d.detail)) : `${res.status} ${res.statusText}`));
          }
        }
      } catch (e) {
        clear(msg).append(notice("error", e.message));
      } finally { go.disabled = printBtn.disabled = false; }
    });
    printBtn.addEventListener("click", async () => {
      try {
        const d = await (await post("print")).json();
        if (d.url) window.open(d.url + "&print=1", "_blank");
      } catch (e) { clear(msg).append(notice("error", e.message)); }
    });
  }
  return { root: box, open };
}
