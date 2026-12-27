// "Yearly forecast" panel (batch 2): choose the first month and the topics, then a 12-month PDF booklet is
// made on this computer (headless Edge, as the PDF report; fallback: the printable page and the browser's
// Print dialog). The booklet is built by kp_rules/yearly.py on the server, as a background job.
import { guest } from "../site.js";
import { api } from "../api.js";
import { clear, h, notice, spinner } from "../util.js";

// the booklet's topics (server: kp_rules/yearly.py CORE_EVENTS); marriage and studies are opt-in
const TOPICS = [["job_change", "Change of job", true], ["promotion", "Promotion", true], ["marriage", "Marriage", false],
  ["property_purchase", "Buying property", true], ["wealth", "Growth in wealth", true], ["disease", "Health caution", true],
  ["foreign_travel", "Travel abroad", true], ["education", "Studies", false]];

function nextMonth() {
  const d = new Date();
  const y = d.getFullYear() + (d.getMonth() === 11 ? 1 : 0), m = (d.getMonth() + 1) % 12 + 1;
  return `${y}-${String(m).padStart(2, "0")}`;
}

export function yearlyPanel(client) {
  const box = h("div", { class: "card report-panel b2-yearly no-print", hidden: true });
  let built = false;

  function build() {
    const month = h("input", { type: "month", id: `b2-ym-${client.id}`, value: nextMonth(), required: true });
    const checks = TOPICS.map(([id, label, on]) => ({ id, cb: h("input", { type: "checkbox", id: `b2-yt-${client.id}-${id}`, checked: on }), label }));
    const polish = h("input", { type: "checkbox", id: `b2-yp-${client.id}`, disabled: true });
    const polishNote = h("small", { class: "hint" }, "Checking the local AI…");
    const msg = h("div", { class: "form-msg", "aria-live": "polite" });
    const go = h("button", { type: "button", class: "btn btn-primary" }, "Make the PDF booklet");
    const printBtn = h("button", { type: "button", class: "btn" }, "Open printable page");
    clear(box).append(
      h("h3", null, "Yearly forecast booklet"),
      h("p", { class: "small muted" }, "Twelve months from the month you choose: a cover with your header, a one-page year overview (the dasha periods crossing the year and the life areas each brings into focus), then one page per month — the periods running, the areas in focus, any timing windows for the chosen topics, and a short paragraph in plain words. It ends with questions worth asking this year and the disclaimer."),
      h("div", { class: "grid-2" },
        h("div", { class: "field" }, h("label", { for: month.id }, "First month"), month, h("small", { class: "hint" }, "Default: next month.")),
        h("div", { class: "field", hidden: !!guest }, h("span", { class: "label" }, "Wording"),
          h("div", { class: "field check" }, polish, h("label", { for: polish.id }, "Polish the monthly paragraphs with the local AI (checked; the app's own text is used if a draft fails)")),
          polishNote)),
      h("fieldset", null, h("legend", null, "Topics for the timing windows"),
        h("div", { class: "inline-row wrap" }, checks.map(({ cb, label }) => h("span", { class: "field check" }, cb, h("label", { for: cb.id }, label)))),
        h("small", { class: "hint" }, "Marriage and studies are off by default — tick them when they apply to this client. Sensitive topics are never included.")),
      msg, h("div", { class: "actions" }, printBtn, guest ? null : go));
    api.llmStatus().then((s) => {
      const ok = s.state === "ready" || s.state === "idle";
      polish.disabled = !ok;
      polishNote.textContent = ok ? "Local AI available. Off by default — the app's own paragraphs are used." : "Local AI not running — the app's own paragraphs are used.";
    }).catch(() => { polishNote.textContent = "Local AI not running — the app's own paragraphs are used."; });

    async function run(mode) {
      if (!/^\d{4}-\d{2}$/.test(month.value)) { clear(msg).append(notice("error", "Choose the first month.")); return; }
      const events = checks.filter((c) => c.cb.checked).map((c) => c.id);
      go.disabled = printBtn.disabled = true;
      const bar = h("progress", { max: "100", value: "0", class: "b2-progress", "aria-label": "Booklet progress" });
      const ptext = h("span", { class: "small muted" }, "Starting…");
      clear(msg).append(h("div", { class: "b2-m-prog" }, bar, ptext));
      try {
        const j = await api.yearly(client.id, { start_month: month.value, events, polish: polish.checked, mode });
        const r = await api.pollJob(j.job, (f, t) => { bar.value = Math.round(f * 100); ptext.textContent = t; }, { interval: 500 });
        if (r.status === "pdf") {
          const res = await fetch(`/api/jobs/${encodeURIComponent(j.job)}/pdf`);
          if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
          const blob = await res.blob();
          const url = URL.createObjectURL(blob);
          const a = h("a", { href: url, download: r.filename });
          document.body.append(a); a.click(); a.remove();
          setTimeout(() => URL.revokeObjectURL(url), 60000);
          clear(msg).append(notice("ok", `Booklet downloaded: ${r.filename} (${Math.round(blob.size / 1024)} KB).${r.note ? " " + r.note : ""}`));
        } else if (r.status === "fallback") {
          clear(msg).append(notice("info", `Edge could not make the PDF (${r.reason}). Opening the printable page — choose “Save as PDF” in the Print dialog.`));
          window.open(r.url, "_blank");
        } else {
          clear(msg).append(notice("ok", "Printable page opened."));
          window.open(`${r.url}&print=1`, "_blank");
        }
      } catch (e) { clear(msg).append(notice("error", e.message)); }
      finally { go.disabled = printBtn.disabled = false; }
    }
    go.addEventListener("click", () => run("pdf"));
    printBtn.addEventListener("click", () => run("print"));
  }

  function open() {
    box.hidden = !box.hidden;
    if (!box.hidden && !built) { built = true; build(); }
    if (!box.hidden) box.scrollIntoView({ block: "nearest" });
  }
  clear(box).append(spinner());
  return { root: box, open };
}
