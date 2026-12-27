// Timeline tab: the whole life as one ribbon of Vimshottari mahadashas (the engine's dates), a "You are
// here" marker, a zoomed ribbon of the chosen mahadasha's bhuktis, a plain-language card for the running
// period and, as flags, the primary windows of questions saved in this client's Journal. Nothing here is
// predicted: every date is the dasha the engine computed.
import { api } from "../api.js";
import { GRAHAS } from "../navagraha.js";
import { PLANET_THEMES } from "../content/discover.js";
import { clear, fmtIso, h, notice, spinner, storageGet, storageSet } from "../util.js";

const yrs = (x) => (x >= 10 ? x.toFixed(0) : x.toFixed(1)).replace(/\.0$/, "");
const age = (x) => String(Math.floor(x + 1e-6));
const ms = (iso) => Date.parse(iso);

/** Dark or light text for a planet colour (WCAG relative luminance). */
function inkFor(hex) {
  const n = parseInt(hex.slice(1), 16);
  const lin = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const L = 0.2126 * lin(n >> 16) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255);
  return (L + 0.05) / 0.05 > 1.05 / (L + 0.05) ? "#111111" : "#ffffff";
}
const segStyle = (lord, left, width) => {
  const pc = (GRAHAS[lord] || {}).pc || "#888888";
  return `left:${left}%;width:${width}%;--pc:${pc};--pc-ink:${inkFor(pc)}`;
};

export function timelinePanel(client) {
  const root = h("div", { class: "b1-timeline" });
  let data = null, zoom = null, showTable = storageGet("kp.tlTable") === "1";

  function scale(t0, t1) { return (t) => Math.max(0, Math.min(100, ((t - t0) / (t1 - t0)) * 100)); }

  function lifeRibbon() {
    const t0 = ms(data.birth), t1 = ms(data.end);
    const x = scale(t0, t1);
    const segs = data.mahadashas.map((m) => {
      const s = Math.max(ms(m.start), t0), l = x(s), w = x(ms(m.end)) - l;
      const label = `${m.lord} mahadasha, ${yrs(m.years_in_life)} years${m.before_birth ? " (balance at birth)" : ""}, age ${age(m.start_age)} to ${age(m.end_age)}: ${fmtIso(m.before_birth ? data.birth : m.start)} to ${fmtIso(m.end)}`;
      return h("button", { type: "button", class: `b1-seg${m.current ? " is-now" : ""}${zoom === m ? " is-zoom" : ""}`,
        style: segStyle(m.lord, l, w), title: label, "aria-label": `${label}. Show its bhuktis below.`,
        "aria-pressed": String(zoom === m), onClick: () => { zoom = m; render(); } },
        h("span", { class: "b1-seg-name" }, m.lord),
        h("span", { class: "b1-seg-sub" }, `${yrs(m.years_in_life)} y`),
        h("span", { class: "b1-seg-sub" }, `age ${age(m.start_age)}–${age(m.end_age)}`));
    });
    const ticks = [];
    for (let a = 0; a <= data.end_age + 1e-9; a += 10) {
      ticks.push(h("span", { class: "b1-tick", style: `left:${(a / data.end_age) * 100}%` }, h("span", null, String(a))));
    }
    const now = data.now_age != null ? h("div", { class: "b1-now", style: `left:${x(Date.now())}%` },
      h("span", { class: "b1-now-label" }, `You are here · age ${age(data.now_age)}`)) : null;
    const flags = (data.flags || []).filter((f) => ms(f.start) < t1 && ms(f.end) > t0).map((f) => {
      const tip = `${f.label}: ${f.phrase} — ${fmtIso(f.start)} to ${fmtIso(f.end)}`;
      return h("button", { type: "button", class: "b1-flag", style: `left:${x(ms(f.start))}%`, "aria-label": `Journal: ${tip}`,
        "data-tip": tip }, h("span", { class: "b1-flag-tip", role: "tooltip" }, tip));
    });
    return h("div", { class: "b1-scroll", tabindex: "0", role: "group", "aria-label": "Life ribbon from birth to the end of the dasha cycle (scrolls sideways on small screens)" },
      h("div", { class: "b1-track b1-life" },
        h("div", { class: "b1-flags" }, flags),
        h("div", { class: "b1-bar" }, segs, now),
        h("div", { class: "b1-ticks", "aria-hidden": "true" }, ticks)));
  }

  function zoomRibbon(m) {
    const t0 = ms(m.start), t1 = ms(m.end);
    const x = scale(t0, t1);
    const cur = data.current || [];
    const antara = cur[2] && cur[0] && cur[0].lord === m.lord ? cur[2] : null;
    const segs = m.bhuktis.map((b) => {
      const l = x(ms(b.start)), w = x(ms(b.end)) - l;
      const label = `${m.lord}–${b.lord} bhukti, ${fmtIso(b.start)} to ${fmtIso(b.end)}, age ${age(b.start_age)} to ${age(b.end_age)}${b.before_birth ? " (began before birth)" : ""}`;
      return h("div", { class: `b1-seg b1-bseg${b.current ? " is-now" : ""}${b.before_birth ? " is-before" : ""}`, style: segStyle(b.lord, l, w),
        title: label, role: "img", "aria-label": label + (b.current ? " — running now" : "") },
        h("span", { class: "b1-seg-name" }, b.lord), h("span", { class: "b1-seg-sub" }, fmtIso(b.start).replace(/^\d+ /, "")));
    });
    const an = antara ? h("div", { class: "b1-antara", style: `left:${x(ms(antara.start))}%;width:${Math.max(0.6, x(ms(antara.end)) - x(ms(antara.start)))}%`,
      title: `${antara.lord} antara until ${fmtIso(antara.end)}` }) : null;
    const now = m.current ? h("div", { class: "b1-now", style: `left:${x(Date.now())}%` }, h("span", { class: "b1-now-label" }, "Now")) : null;
    return h("div", { class: "b1-scroll", tabindex: "0", role: "group", "aria-label": `Bhuktis of the ${m.lord} mahadasha` },
      h("div", { class: "b1-track b1-zoom" }, h("div", { class: "b1-bar" }, segs, an, now)));
  }

  function nowCard() {
    const cur = data.current || [];
    if (!cur.length) return notice("info", "Today is outside this chart's 120-year dasha cycle.");
    const [md, bh, an] = cur;
    const theme = (p) => (PLANET_THEMES[p] ? h("li", null, h("strong", null, p), ` — ${PLANET_THEMES[p]}.`) : null);
    return h("div", { class: "card b1-nowcard" },
      h("h4", { class: "fr-label" }, "Your current period, in plain words"),
      h("p", { class: "b1-nowtext" },
        `You are in the ${md.lord} period until ${fmtIso(md.end)}`,
        bh ? `, and within it the ${bh.lord} sub-period until ${fmtIso(bh.end)}` : "",
        an ? ` (with the ${an.lord} antara until ${fmtIso(an.end)})` : "", "."),
      h("p", { class: "small muted" }, "What these planets traditionally stand for:"),
      h("ul", { class: "b1-themes small" }, theme(md.lord), bh && bh.lord !== md.lord ? theme(bh.lord) : null),
      h("p", { class: "small muted" }, "In KP, what a period actually brings depends on the houses its lords signify in this chart — ask about a specific matter in Predictions or Ask for that."));
  }

  function table() {
    const m = zoom;
    const th = (...xs) => h("tr", null, xs.map((x) => h("th", { scope: "col" }, x)));
    return h("div", { class: "stack b1-table" },
      h("div", { class: "table-wrap" }, h("table", { class: "table data compact" },
        h("caption", null, "Mahadashas from birth"),
        h("thead", null, th("Mahadasha", "From", "To", "Years", "Age")),
        h("tbody", null, data.mahadashas.map((x) => h("tr", { class: x.current ? "b1-row-now" : null },
          h("th", { scope: "row" }, x.lord, x.current ? h("span", { class: "sr-only" }, " (running now)") : null),
          h("td", { class: "nw" }, x.before_birth ? `${fmtIso(data.birth)} (birth)` : fmtIso(x.start)),
          h("td", { class: "nw" }, fmtIso(x.end)), h("td", { class: "num" }, yrs(x.years_in_life)),
          h("td", { class: "nw" }, `${age(x.start_age)}–${age(x.end_age)}`)))))),
      m ? h("div", { class: "table-wrap" }, h("table", { class: "table data compact" },
        h("caption", null, `Bhuktis of the ${m.lord} mahadasha`),
        h("thead", null, th("Bhukti", "From", "To", "Age")),
        h("tbody", null, m.bhuktis.map((b) => h("tr", { class: b.current ? "b1-row-now" : null },
          h("th", { scope: "row" }, `${m.lord}–${b.lord}`, b.current ? h("span", { class: "sr-only" }, " (running now)") : null),
          h("td", { class: "nw" }, fmtIso(b.start)), h("td", { class: "nw" }, fmtIso(b.end)),
          h("td", { class: "nw" }, `${age(b.start_age)}–${age(b.end_age)}`)))))) : null,
      (data.flags || []).length ? h("div", { class: "table-wrap" }, h("table", { class: "table data compact" },
        h("caption", null, "Journal windows on the ribbon"),
        h("thead", null, th("Question", "Answer", "Primary window")),
        h("tbody", null, data.flags.map((f) => h("tr", null, h("td", null, f.question || f.label), h("td", null, f.phrase),
          h("td", { class: "nw" }, `${fmtIso(f.start)} – ${fmtIso(f.end)}`)))))) : null);
  }

  function render() {
    const tbl = table();
    tbl.classList.toggle("b1-print-show", true);
    tbl.hidden = !showTable;
    const toggle = h("button", { type: "button", class: "btn btn-small no-print", "aria-expanded": String(showTable),
      onClick: () => { showTable = !showTable; storageSet("kp.tlTable", showTable ? "1" : "0"); render(); } },
      showTable ? "Hide table" : "Show as table");
    const b = data.balance;
    clear(root).append(...[   // native append prints null as text
      h("h3", { class: "section-title" }, "Life timeline"),
      h("p", { class: "small muted" }, `Vimshottari mahadashas from birth (${fmtIso(data.birth)}) to the end of the 120-year cycle (${fmtIso(data.end)}, age ${age(data.end_age)}). The first period is the balance at birth: ${b.lord} ${b.years} y ${b.months} m ${Math.round(b.days)} d. Click a period to see its bhuktis.`),
      h("div", { class: "no-print" }, lifeRibbon()),
      (data.flags || []).length ? h("p", { class: "small muted no-print" }, "▲ Flags mark the primary windows of questions saved in the Journal — hover, focus or tap one for the question.") : null,
      h("h3", { class: "section-title" }, zoom ? `${zoom.lord} mahadasha — bhuktis` : "Bhuktis"),
      zoom ? h("p", { class: "small muted" }, `${fmtIso(zoom.start)} to ${fmtIso(zoom.end)}${zoom.current ? " · the running bhukti is outlined; the thin band marks the running antara" : ""}`) : null,
      zoom ? h("div", { class: "no-print" }, zoomRibbon(zoom)) : null,
      nowCard(),
      h("div", { class: "actions b1-left" }, toggle), tbl].filter(Boolean));
    // phones: bring "You are here" into view inside the scrolling ribbon
    for (const sc of root.querySelectorAll(".b1-scroll")) {
      const nowEl = sc.querySelector(".b1-now");
      if (nowEl) requestAnimationFrame(() => { if (sc.scrollWidth > sc.clientWidth) sc.scrollLeft = Math.max(0, nowEl.offsetLeft - sc.clientWidth / 2); });
    }
  }

  async function load() {
    if (!data) clear(root).append(spinner("Laying out the periods…"));
    try { data = await api.timeline(client.id); } catch (e) { clear(root).append(notice("error", e.message)); return; }
    zoom = data.mahadashas.find((m) => m.current) || data.mahadashas[0];
    render();
  }
  return { root, load };
}
