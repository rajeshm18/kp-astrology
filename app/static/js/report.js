// Print-optimised client report. Rendered from a server-side report job (?job=TOKEN), reusing the
// on-screen chart drawings and tables, then printed to PDF by headless Edge (or window.print() with
// ?print=1 when Edge is unavailable). Everything is local; nothing is fetched from the internet.
import { ab, clear, coordsText, fmtDate, fmtIso, h, notice, prettyDms } from "./util.js";
import { chartFigures, cuspsTable, fortunaCard, fourStepTables, panchangCard, planetsTable, representsBlock,
         significatorsPanel } from "./views/chart.js";
import { friendlyBlock, postdictionBox, readingFriendly, renderReading, timingBlock, verdictBox } from "./views/predict.js";
import { matchingBlock } from "./views/matching.js";
import { setAnswerSetting, translateTree } from "./i18n.js";

const root = document.getElementById("report");
const params = new URLSearchParams(location.search);
const ord = (n) => `${n}${n % 100 >= 11 && n % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th")}`;
const th = (...xs) => h("tr", null, xs.map((x) => h("th", { scope: "col" }, x)));

function sec(title, ...kids) {
  return h("section", { class: "rp-sec" }, h("h2", null, title), ...kids);
}

function secNew(title, ...kids) {           // starts on a new page
  return h("section", { class: "rp-sec rp-newpage" }, h("h2", null, title), ...kids);
}

/** Running header inside the top page margin: client name (left), page x of y (right, from report.css). */
function runningHeader(name) {
  const safe = String(name || "").replace(/[\\"]/g, "").replace(/[\r\n]+/g, " ").slice(0, 80);
  const st = document.createElement("style");
  st.textContent = `@page { @top-left { content: "KP Astrology report \u2014 ${safe}"; } }`;
  document.head.append(st);
}

function headerBlock(d) {
  const hd = d.header || {}, c = d.client, ch = d.chart, m = ch.moment;
  return h("header", { class: "rp-head" },
    h("div", { class: "rp-brand" },
      hd.report_business ? h("div", { class: "rp-business" }, hd.report_business) : null,
      hd.report_astrologer ? h("div", null, hd.report_astrologer) : null,
      hd.report_contact ? h("div", { class: "small muted" }, hd.report_contact) : null),
    h("h1", null, `KP Astrology Report — ${c.name}`),
    h("div", { class: "card" }, h("dl", { class: "kv inline" },
      h("dt", null, "Birth"), h("dd", null, `${fmtDate(c.birth_date)}, ${c.birth_time} (${m.timezone})`),
      h("dt", null, "Place"), h("dd", null, `${c.place || ""} (${coordsText(c.lat, c.lon)})`),
      c.gender ? [h("dt", null, "Gender"), h("dd", null, c.gender)] : null,
      h("dt", null, "Ayanamsa"), h("dd", null, `${ch.ayanamsa.name} ${prettyDms(ch.ayanamsa.dms)} · ${ch.settings.node} node · Placidus`),
      h("dt", null, "Lagna"), h("dd", null, `${ch.cusps[0].sign} ${prettyDms(ch.cusps[0].degree_in_sign_dms)}`),
      h("dt", null, "Generated"), h("dd", null, fmtIso(d.generated, { time: true })))));
}

function dashaBlock(d) {
  const ch = d.chart, ds = ch.dasha, b = ds.balance;
  const now = d.dasha_now || [];
  const LV = ["Mahadasha", "Bhukti", "Antara", "Sookshma", "Prana"];
  const chain = h("div", { class: "card" }, h("h3", null, "Running now"),
    now.length ? h("table", { class: "table compact" }, h("thead", null, th("Level", "Lord", "From", "To")),
      h("tbody", null, now.map((p, i) => h("tr", null, h("th", { scope: "row" }, LV[i]), h("td", null, p.lords[p.lords.length - 1]),
        h("td", { class: "mono" }, fmtIso(p.start, { time: i >= 3 })), h("td", { class: "mono" }, fmtIso(p.end, { time: i >= 3 }))))))
      : h("p", null, "Outside the 120-year cycle."),
    h("p", { class: "small muted" }, `Balance at birth: ${b.lord} ${b.years} y ${b.months} m ${Math.floor(b.days)} d · dasha year ${ds.year_days} days`));
  const birthJd = ch.moment.jd_ut;
  const mds = ds.mahadashas.filter((md) => md.end_jd > birthJd);
  const list = h("div", { class: "rp-dasha-grid" }, mds.map((md) => h("table", { class: "table compact rp-md" },
    h("caption", null, `${md.lords[0]} Mahadasha · ${fmtIso(md.start)} → ${fmtIso(md.end)}`),
    h("tbody", null, md.antardashas.map((bh) => h("tr", { class: now[1] && now[1].lords.join() === bh.lords.join() ? "rp-now" : null },
      h("td", null, `${ab(bh.lords[0])}–${ab(bh.lords[1])}`), h("td", { class: "mono" }, `${fmtIso(bh.start)} → ${fmtIso(bh.end)}`)))))));
  return h("div", null, chain, h("h3", null, "Mahadasha / Bhukti periods"), list);
}

function chainTable(a) {
  const fav = new Set(a.event.favorable), unfav = new Set(a.event.unfavorable);
  const mark = (hs) => hs.map((x) => (fav.has(x) ? `${x}A` : unfav.has(x) ? `${x}B` : String(x))).join(", ") || "none";
  const w = a.verdict.weighting;
  return h("div", null,
    h("table", { class: "table data compact" },
      h("caption", null, `${ord(a.chain.cusp)} cusp (${a.chain.cusp_sign}) — CSL ${a.chain.csl}; Team A ${a.event.favorable.join(", ")} · Team B ${a.event.unfavorable.join(", ") || "none"}`),
      h("thead", null, th("Level", "Planet", "Houses (A = Team A, B = Team B)", "Reading")),
      h("tbody", null, a.chain.levels.map((x) => h("tr", null, h("th", { scope: "row" }, x.level), h("td", null, x.planet),
        h("td", null, mark(x.houses)), h("td", null, x.state))))),
    h("p", { class: "small" }, `9.1B net score ${w.net >= 0 ? "+" : ""}${w.net}. ${a.verdict.driver}. Rotation: ${a.input_lock.rotation}. Chart: ${a.input_lock.chart_type}.`),
    a.chain.nodes.map((n) => h("p", { class: "small" }, n.text)));
}

function analysisBlock(item, parts) {
  const a = item.analysis;
  if (item.kind === "matching" || a.kind === "matching") {        // batch 3: marriage matching (both charts)
    const m = parts.technical ? a : { ...a, analyses: [] };
    return h("article", { class: "rp-analysis" }, h("h3", null, item.title || "Marriage matching"), matchingBlock(m));
  }
  const ans = item.answer && item.answer.paragraphs && item.answer.paragraphs.meaning ? item.answer.paragraphs : null;
  const reading = item.kind === "reading" || a.kind === "general_reading";
  const kids = [h("h3", null, item.title || (a.event ? a.event.label : "General life reading"))];
  // the client-friendly block: everyday verdict, both paragraphs, timing in plain dates, disclaimer
  kids.push(h("div", { class: "rp-keep" }, reading ? readingFriendly(a, ans) : friendlyBlock(a, ans, null, { upTo: 2 })));
  kids.push(h("p", { class: "disclaimer" }, a.disclaimer));
  if (parts.technical) {
    const tw = [h("h4", { class: "rp-tech-title" }, "Technical working (for the astrologer)")];
    if (reading) tw.push(renderReading(a, "", { withFriendly: false }));
    else {
      if (a.postdiction) tw.push(postdictionBox(a.postdiction));
      tw.push(verdictBox(a), h("h4", null, "CSL chain"), chainTable(a), h("h4", null, "D-B-A timing"), timingBlock(a));
      if (a.transit_detail && a.transit_detail.lines && a.transit_detail.lines.length) {
        tw.push(h("h4", null, "Transit refinement"), h("ul", { class: "small" }, a.transit_detail.lines.map((x) => h("li", null, x))));
      }
    }
    kids.push(h("div", { class: "rp-tech" }, tw));
  }
  return h("article", { class: "rp-analysis" }, kids);
}

async function main() {
  const job = params.get("job");
  if (!job) { clear(root).append(notice("error", "No report job given.")); return; }
  // The server normally delivers the job with the page (a classic script before this module sets
  // window.__KP_REPORT), so the report is fully built before the page's load event - headless Edge prints
  // only after that. The fetch is a fallback for a page opened without it.
  let d = window.__KP_REPORT || null;
  if (!d) {
    try {
      const r = await fetch(`/api/report/jobs/${encodeURIComponent(job)}`, { headers: { Accept: "application/json" } });
      d = await r.json();
      if (!r.ok) throw new Error(d.detail || r.statusText);
    } catch (e) { clear(root).append(notice("error", `Could not load the report: ${e.message}`)); return; }
  }
  document.title = `KP report — ${d.client.name}`;
  setAnswerSetting({ hi: "hindi", kn: "kannada" }[d.lang] || "english");          // batch 3b: client text language
  runningHeader(d.client.name);
  const x = d.extras || {};
  const style = d.style === "south" ? "south" : "north";
  const analyses = d.analyses.length ? h("section", { class: `rp-sec rp-analyses${d.parts.technical ? " with-tech" : ""}` },
    h("h2", { "data-i18n": "answer" }, "Analyses"), ...d.analyses.map((it) => analysisBlock(it, d.parts))) : null;
  clear(root).append(...[
    headerBlock(d),
    sec("Charts", h("div", { class: "charts rp-charts" }, chartFigures(d, style),
      x.node_represents ? representsBlock(x.node_represents) : null)),
    h("div", { class: "rp-two" }, panchangCard(x.panchang, d.chart), fortunaCard(x.fortuna)),
    sec("Planets and cusps", planetsTable(d.chart), cuspsTable(d.chart, x)),
    sec("Significators", significatorsPanel(d.chart)),
    sec("KP four-step tables", x.four_step ? fourStepTables(x.four_step) : null),
    sec("Vimshottari dasha", dashaBlock(d)),
    analyses,
    h("footer", { class: "rp-foot small muted" },
      "Rule-based KP interpretive guidance (Master Protocol v4.0) — not a certainty, and never a substitute for the person's own judgment or for professional advice on health, financial, legal or major life decisions.")].filter(Boolean));
  translateTree(root);                                                      // client text in the answer language
  root.querySelectorAll("details").forEach((d) => { d.open = true; });     // print everything that is included
  document.body.dataset.ready = "1";
  if (params.get("print") === "1") setTimeout(() => window.print(), 300);
}
main();
