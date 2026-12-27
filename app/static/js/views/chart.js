// Chart view for one client: drawings, tables, significators, dasha, ruling planets.
import { api } from "../api.js";
import { drawChart } from "../charts.js";
import { predictionsPanel } from "./predict.js";
import { askPanel } from "./ask.js";
import { horaryPanel } from "./horary.js";
import { transitsPanel } from "./transits.js";
import { reportPanel } from "./reportdialog.js";
import { discoverPanel, offerPanel } from "./engage.js";
import { timelinePanel } from "./timeline.js";
import { journalPanel } from "./journal.js";
import { familyPanel } from "./family.js";
import { todayCard, todayPanel } from "./today.js";
import { muhuratPanel } from "./muhurat.js";
import { yearlyPanel } from "./yearlydialog.js";
import { matchingPanel } from "./matching.js";
import { birthTimePanel } from "./birthtime.js";
import { TABS as B3TABS } from "../content/batch3_strings.js";
import { navagrahaStrip } from "../navagraha.js";
import { heroArtAll } from "../theme.js";
import { ab, abList, clear, coordsText, fmtDate, fmtIso, h, isNow, notice, prettyDms, spinner, storageGet,
         storageSet } from "../util.js";

const LEVEL_LABEL = { 1: "Mahadasha", 2: "Bhukti", 3: "Antara", 4: "Sookshma", 5: "Prana" };

async function chartStyle() {
  const saved = storageGet("kp.chartStyle");
  if (saved === "north" || saved === "south") return saved;
  try { return (await api.settings()).settings.chart_style; } catch { return "north"; }
}

// ------------------------------------------------------------------ tabs
function tabs(defs, initial) {
  const grouped = defs.some((d) => d.group);
  const list = h("div", { class: `tabs${grouped ? " b2-grouped" : ""}`, role: "tablist", "aria-label": "Chart sections" });
  // The full menu never changes size or position. Once it has scrolled out of view, a separate slim two-line bar
  // (fixed to the top, outside the page flow, so it can never shift the page) offers the same buttons.
  let pinned = storageGet("kp.menuPinned", "1") !== "0", pinBtn = null, mini = null, miniBtns = [];
  if (grouped) {
    pinBtn = h("button", { type: "button", class: "tabs-pin" });
    list.append(h("span", { class: "tabs-title" }, h("span", { class: "tabs-title-name", "aria-hidden": "true" }, "☰ Menu"),
      h("small", { "aria-hidden": "true" }, "choose what to open — it appears just below"), pinBtn));
  }
  const panels = [];
  let lastGroup = null;
  const buttons = defs.map((d, i) => {
    const b = h("button", { type: "button", role: "tab", id: `tab-${d.id}`, "aria-controls": `panel-${d.id}`,
                            "aria-selected": "false", tabindex: "-1", class: "tab" }, d.label,
                            d.badge ? h("span", { class: "tab-new" }, d.badge) : null);
    const p = h("section", { role: "tabpanel", id: `panel-${d.id}`, "aria-labelledby": `tab-${d.id}`,
                             class: "panel", hidden: true, tabindex: "0" },
      h("h2", { class: "print-only" }, d.label), d.content);
    panels.push(p);
    b.addEventListener("click", () => select(i));
    if (grouped && d.group !== lastGroup) {      // batch 2: a small label starts each row of tabs
      if (lastGroup !== null) list.append(h("span", { class: "b2-tab-break", "aria-hidden": "true" }));
      list.append(h("span", { class: "b2-tab-group", "aria-hidden": "true" }, d.group));
      lastGroup = d.group;
    }
    b.addEventListener("keydown", (ev) => {
      let j = null;
      if (ev.key === "ArrowRight") j = (i + 1) % defs.length;
      else if (ev.key === "ArrowLeft") j = (i - 1 + defs.length) % defs.length;
      else if (ev.key === "Home") j = 0;
      else if (ev.key === "End") j = defs.length - 1;
      if (j !== null) { ev.preventDefault(); select(j); buttons[j].focus(); }
    });
    list.append(b);
    return b;
  });
  function select(i) {
    buttons.forEach((b, k) => { b.setAttribute("aria-selected", String(k === i)); b.tabIndex = k === i ? 0 : -1; });
    panels.forEach((p, k) => { p.hidden = k !== i; });
    storageSet("kp.chartTab", defs[i].id);
    miniBtns.forEach((b, k) => b.classList.toggle("on", k === i));
    defs[i].onShow && defs[i].onShow();
  }
  const el = h("div", { class: "tabset" }, list, panels);
  if (grouped) {
    mini = h("nav", { class: "tabs-mini no-print", "aria-label": "Menu (compact)", hidden: true });
    let row = null, g = null;
    const hide = h("button", { type: "button", class: "tabs-mini-hide", title: "Remove this bar; the menu stays in its place on the page" }, "✕ Move back to position");
    defs.forEach((d, i) => {
      if (d.group !== g) { g = d.group; row = h("div", { class: "tabs-mini-row" }, h("span", { class: "tabs-mini-group" }, d.group)); mini.append(row); }
      const mb = h("button", { type: "button", class: "tabs-mini-btn" }, d.label);
      mb.addEventListener("click", () => {
        select(i);
        const y = panels[i].getBoundingClientRect().top + window.scrollY - mini.offsetHeight - 8;
        window.scrollTo(0, Math.max(0, y));
      });
      miniBtns.push(mb); row.append(mb);
    });
    mini.firstChild.append(hide);
    let seen = false, miniH = 70;
    const place = () => {
      if (!el.isConnected) {                   // not on the page yet -> wait; left the page -> tidy up
        if (seen) { mini.remove(); window.removeEventListener("scroll", place); window.removeEventListener("resize", place); }
        return;
      }
      seen = true;
      miniH = mini.offsetHeight || miniH;        // the bar takes over as soon as it would cover what is left of the full menu
      const show = pinned && list.getBoundingClientRect().bottom < miniH;
      if (show) { const r = el.getBoundingClientRect(); mini.style.left = `${r.left}px`; mini.style.width = `${r.width}px`; }
      if (mini.hidden === show) mini.hidden = !show;
    };
    const setPinned = (on) => {
      pinned = on; storageSet("kp.menuPinned", on ? "1" : "0");
      pinBtn.textContent = on ? "Slim menu on top while scrolling: ON" : "Slim menu on top while scrolling: OFF";
      pinBtn.title = "Switch the slim two-line menu at the top of the screen on or off";
      place();
    };
    pinBtn.addEventListener("click", () => setPinned(!pinned));
    hide.addEventListener("click", () => setPinned(false));
    document.querySelectorAll("body > .tabs-mini").forEach((x) => x.remove());      // one bar at a time
    document.body.append(mini);
    window.addEventListener("scroll", place, { passive: true });
    window.addEventListener("resize", place);
    setPinned(pinned);
  }
  const start = Math.max(0, defs.findIndex((d) => d.id === initial));
  select(start);
  el.selectTab = (id) => { const i = defs.findIndex((d) => d.id === id); if (i >= 0) { select(i); buttons[i].focus(); } };
  return el;
}

// ------------------------------------------------------------------ chart drawings
/** Rasi, KP Bhava and Navamsa (D9) drawings with Fortuna ("Fo"), shared with the PDF report page. */
export function chartFigures(data, style) {
  const { chart, input, extras } = data;
  const centre = [chart.name || (input && input.name) || "",
                  input ? `${fmtDate(input.birth_date)} ${input.birth_time}` : fmtIso(chart.moment.local, { time: true }),
                  ((input && input.place) || "").split(",")[0]];
  const fo = extras && extras.fortuna ? [extras.fortuna] : [];
  const rasi = drawChart(chart, { kind: "rasi", style, centre, extras: fo });
  const bhava = drawChart(chart, { kind: "bhava", style, centre, extras: fo });
  const figs = [
    h("figure", { class: "chart-fig" }, rasi,
      h("figcaption", null, h("strong", null, "Rasi chart"), " — planets by sign; lagna sign as house 1; Fo = Fortuna.")),
    h("figure", { class: "chart-fig" }, bhava,
      h("figcaption", null, h("strong", null, "KP Bhava chart"), style === "north"
        ? " — planets by Placidus house; each house shows its cusp sign and degree."
        : " — Placidus cusps (Roman numerals) and planets in zodiacal order within each sign; a planet belongs to the house of the nearest cusp before it.")),
  ];
  if (extras && extras.navamsa) {
    const n = extras.navamsa;
    const pseudo = { cusps: [{ longitude: n.ascendant.longitude }],
                     planets: n.planets.map((p) => ({ planet: p.planet, longitude: p.longitude, retrograde: p.retrograde })) };
    const nfo = n.fortuna ? [{ planet: "Fortuna", longitude: n.fortuna.longitude }] : [];
    figs.push(h("figure", { class: "chart-fig" },
      drawChart(pseudo, { kind: "navamsa", style, centre, extras: nfo, degrees: false }),
      h("figcaption", null, h("strong", null, "Navamsa (D9)"), " — planets by navamsa sign (3°20′ divisions); Fo = navamsa of the Fortuna longitude.")));
  }
  return figs;
}

function chartsPanel(data, style) {
  const wrap = h("div");
  const toggle = h("div", { class: "seg", role: "group", "aria-label": "Chart style" });
  let current = style;

  function render() {
    clear(toggle);
    for (const [val, label] of [["north", "North Indian"], ["south", "South Indian"]]) {
      toggle.append(h("button", { type: "button", class: "seg-btn", "aria-pressed": String(current === val),
        onClick: () => { current = val; storageSet("kp.chartStyle", val); render(); } }, label));
    }
    clear(wrap).append(
      h("div", { class: "panel-head no-print" }, toggle,
        h("span", { class: "muted small" }, "Degrees are within the sign (truncated). R = retrograde. Fo = Fortuna.")),
      h("div", { class: "charts charts-3" }, chartFigures(data, current)));
  }
  render();
  return wrap;
}

// ------------------------------------------------------------------ KP details (panchang, Fortuna, 4-step)
const stepCell = (s) => [h("td", null, ab(s.planet)), h("td", { class: "num" }, String(s.in)),
                         h("td", null, s.owns.length ? s.owns.join(" ") : "–")];

export function panchangCard(pc, chart) {
  if (!pc || pc.error) return notice("info", `Panchang unavailable${pc && pc.error ? `: ${pc.error}` : ""}.`);
  const kv = (k, v) => [h("dt", null, k), h("dd", null, v)];
  return h("div", { class: "card" }, h("h3", null, "Panchang"),
    h("dl", { class: "kv inline" },
      kv("Weekday", pc.weekday + (pc.weekday !== pc.civil_weekday ? ` (civil date: ${pc.civil_weekday}; ${pc.weekday_note})` : "")),
      kv("Sunrise", pc.sunrise ? fmtIso(pc.sunrise, { time: true, seconds: true }).split(" ").pop() : "–"),
      kv("Sunset", pc.sunset ? fmtIso(pc.sunset, { time: true, seconds: true }).split(" ").pop() : "–"),
      kv("Tithi", `${pc.tithi.text} (${pc.tithi.number})`),
      kv("Nakshatra", `${pc.nakshatra.name}, pada ${pc.nakshatra.pada} (lord ${pc.nakshatra.lord})`),
      kv("Yoga", pc.yoga.name), kv("Karana", pc.karana.name),
      kv("Sidereal time", pc.sidereal_time)),
    h("p", { class: "muted small" }, `Sunrise/sunset: ${pc.sunrise_convention}. Sidereal time: ${pc.sidereal_time_note}.`));
}

export function fortunaCard(f) {
  if (!f) return null;
  return h("div", { class: "card" }, h("h3", null, "Fortuna (Part of Fortune)"),
    h("dl", { class: "kv inline" },
      h("dt", null, "Position"), h("dd", null, `${f.sign} ${prettyDms(f.degree_in_sign_dms)} (${prettyDms(f.longitude_dms)})`),
      h("dt", null, "Nakshatra"), h("dd", null, `${f.nakshatra} pada ${f.pada}`),
      h("dt", null, "Sign / star / sub / sub-sub"), h("dd", null, [f.sign_lord, f.star_lord, f.sub_lord, f.sub_sub_lord].map(ab).join(" / ")),
      h("dt", null, "KP house"), h("dd", null, String(f.house))),
    h("p", { class: "muted small" }, `Formula: ${f.formula}.`));
}

export function fourStepTables(fs) {
  const head = (first) => h("thead", null, th(...(first === "Cusp" ? ["Cusp", "RL"] : ["Planet"]), "In", "Owns",
    "STL", "In", "Owns", "SL", "In", "Owns", "SubStl", "In", "Owns"));
  const cusps = h("div", { class: "table-wrap" }, h("table", { class: "table data compact four-step" },
    h("caption", null, "Cuspal 4-step table"), head("Cusp"),
    h("tbody", null, fs.cusps.map((r) => h("tr", null, h("th", { scope: "row" }, String(r.cusp)),
      stepCell(r.RL), stepCell(r.STL), stepCell(r.SL), stepCell(r.SubStl))))));
  const planets = h("div", { class: "table-wrap" }, h("table", { class: "table data compact four-step" },
    h("caption", null, "Planet 4-step table"), head("Planet"),
    h("tbody", null, fs.planets.map((r) => h("tr", null, h("th", { scope: "row" }, ab(r.planet)),
      stepCell(r.Pla).slice(1), stepCell(r.STL), stepCell(r.SL), stepCell(r.SubStl))))));
  return h("div", { class: "stack" }, cusps, planets, h("p", { class: "muted small" }, fs.note));
}

export function representsBlock(nr) {
  return h("div", { class: "card" }, h("h3", null, "Rahu / Ketu represent"),
    h("ul", { class: "plain" }, ["Rahu", "Ketu"].map((n) => h("li", null, nr[n].text))),
    h("p", { class: "muted small" }, "Planets conjoined with (same sign) or aspecting (sign aspects) the node, then the node's sign lord — Nakshatra Gold wording."));
}

function detailsPanel(data) {
  const x = data.extras || {};
  return h("div", { class: "stack" },
    h("div", { class: "grid-2" }, panchangCard(x.panchang, data.chart), fortunaCard(x.fortuna)),
    x.node_represents ? representsBlock(x.node_represents) : null,
    x.four_step ? fourStepTables(x.four_step) : null);
}

// ------------------------------------------------------------------ tables
const th = (...xs) => h("tr", null, xs.map((x) => h("th", { scope: "col" }, x)));

export function planetsTable(chart) {
  return h("div", { class: "table-wrap" }, h("table", { class: "table data" },
    h("caption", null, "Planets"),
    h("thead", null, th("Planet", "Longitude", "Sign", "Degree", "Nakshatra", "Pada", "Sign L", "Star L",
                       "Sub L", "Sub-sub L", "House", "Retro")),
    h("tbody", null, chart.planets.map((p) => h("tr", null,
      h("th", { scope: "row" }, p.planet),
      h("td", { class: "mono" }, prettyDms(p.longitude_dms)),
      h("td", null, p.sign),
      h("td", { class: "mono" }, prettyDms(p.degree_in_sign_dms)),
      h("td", null, p.nakshatra),
      h("td", { class: "num" }, p.pada),
      h("td", null, ab(p.sign_lord)), h("td", null, ab(p.star_lord)), h("td", { class: "strong" }, ab(p.sub_lord)),
      h("td", null, ab(p.sub_sub_lord)),
      h("td", { class: "num" }, p.house),
      h("td", { class: p.retrograde ? "retro" : "muted" }, p.retrograde ? "R" : "–"))))));
}

export function cuspsTable(chart, extras) {
  const sub = (extras && extras.cusp_sub) || [];
  return h("div", { class: "table-wrap" }, h("table", { class: "table data" },
    h("caption", null, "Cusps (Placidus)"),
    h("thead", null, th("Cusp", "Longitude", "Sign", "Degree", "Nakshatra", "Pada", "Sign L", "Star L",
                       "Sub L", "Sub-sub L", "SL %", "SL in St")),
    h("tbody", null, chart.cusps.map((c, i) => h("tr", null,
      h("th", { scope: "row" }, String(c.house)),
      h("td", { class: "mono" }, prettyDms(c.longitude_dms)),
      h("td", null, c.sign),
      h("td", { class: "mono" }, prettyDms(c.degree_in_sign_dms)),
      h("td", null, c.nakshatra),
      h("td", { class: "num" }, c.pada),
      h("td", null, ab(c.sign_lord)), h("td", null, ab(c.star_lord)), h("td", { class: "strong" }, ab(c.sub_lord)),
      h("td", null, ab(c.sub_sub_lord)),
      h("td", { class: "num" }, sub[i] ? sub[i].sl_percent.toFixed(2) : "–"),
      h("td", null, sub[i] ? ab(sub[i].sl_in_star) : "–"))))),
    h("p", { class: "muted small" }, "SL % = part of the sub already traversed by the cusp; SL in St = star lord of the cusp's sub lord."));
}

// ------------------------------------------------------------------ significators
export function significatorsPanel(chart) {
  const sig = chart.significators;
  const houses = h("div", { class: "table-wrap" }, h("table", { class: "table data sig" },
    h("caption", null, "House-wise significators"),
    h("thead", null, th("House", "A · in star of occupants", "B · occupants", "C · in star of owner", "D · owner")),
    h("tbody", null, sig.houses.map((r) => h("tr", null,
      h("th", { scope: "row" }, String(r.house)),
      h("td", null, abList(r.A_in_star_of_occupants)), h("td", null, abList(r.B_occupants)),
      h("td", null, abList(r.C_in_star_of_owner)), h("td", null, abList(r.D_owner)))))));
  const j = (xs) => (xs && xs.length ? xs.join(", ") : "–");
  const planets = h("div", { class: "table-wrap" }, h("table", { class: "table data sig" },
    h("caption", null, "Planet-wise significators"),
    h("thead", null, th("Planet", "Star lord", "1 · star lord occupies", "2 · occupies", "3 · star lord owns",
                       "4 · owns", "All houses")),
    h("tbody", null, sig.planets.map((r) => h("tr", null,
      h("th", { scope: "row" }, r.planet), h("td", null, ab(r.star_lord)),
      h("td", null, j(r.L1_star_lord_occupies)), h("td", null, j(r.L2_occupies)),
      h("td", null, j(r.L3_star_lord_owns)), h("td", null, j(r.L4_owns)),
      h("td", { class: "strong" }, j(r.all_houses)))))));

  const nodes = Object.entries(chart.node_agency || {}).map(([node, a]) => h("div", { class: "card node" },
    h("h3", null, `${node} agency`),
    h("dl", { class: "kv" },
      h("dt", null, "Conjunct (same sign)"),
      h("dd", null, a.conjunct_same_sign.length
        ? a.conjunct_same_sign.map((x) => `${x.planet} (${x.separation_deg.toFixed(1)}°)`).join(", ") : "–"),
      h("dt", null, "Aspected by"), h("dd", null, a.aspected_by.length ? a.aspected_by.join(", ") : "–"),
      h("dt", null, "Sign lord"), h("dd", null, a.sign_lord),
      h("dt", null, "Star lord"), h("dd", null, a.star_lord)),
    h("table", { class: "table compact" },
      h("thead", null, th("Agent", "Occupies", "Owns")),
      h("tbody", null, Object.entries(a.agent_houses || {}).map(([pl, x]) => h("tr", null,
        h("th", { scope: "row" }, pl), h("td", { class: "num" }, x.occupies ?? "–"),
        h("td", null, j(x.owns))))))));
  return h("div", null,
    h("div", { class: "grid-sig" }, houses, planets),
    h("h3", { class: "section-title" }, "Rahu / Ketu agency"),
    h("p", { class: "muted small" }, "Planets conjunct or aspecting the node’s sign, its sign lord and star lord (Parashari sign aspects). Shown separately from the tables above."),
    h("div", { class: "grid-2" }, nodes));
}

// ------------------------------------------------------------------ dasha
function dashaPanel(data) {
  const { chart, input } = data;
  const d = chart.dasha;
  const tz = input.tz_spec;
  const showTime = (lvl) => lvl >= 4;
  const now = Date.now();

  function row(period, depth) {
    const current = isNow(period, now);
    const lords = period.lords;
    const canExpand = period.level < 5;
    const kids = h("ul", { class: "dasha-list", hidden: true });
    const label = period.level === 1 ? period.lords[0] : lords.map(ab).join(" – ");
    const btn = h(canExpand ? "button" : "div", {
      type: canExpand ? "button" : null, class: `dasha-row lvl-${period.level}${current ? " current" : ""}`,
      "aria-expanded": canExpand ? "false" : null,
    },
      h("span", { class: "dasha-caret", "aria-hidden": "true" }, canExpand ? "▸" : ""),
      h("span", { class: "dasha-lord" }, label),
      h("span", { class: "dasha-dates" },
        `${fmtIso(period.start, { time: showTime(period.level) })} → ${fmtIso(period.end, { time: showTime(period.level) })}`),
      current ? h("span", { class: "badge" }, "now") : null);
    const li = h("li", { class: "dasha-item" }, btn, kids);
    let loaded = false;

    async function open(auto = false) {
      if (!loaded) {
        let children = period.level === 1 ? period.antardashas : null;
        if (!children) {
          kids.hidden = false;
          clear(kids).append(h("li", null, spinner()));
          try { children = (await api.expandDasha(period, tz)).periods; } catch (e) {
            clear(kids).append(h("li", null, notice("error", e.message))); return;
          }
        }
        loaded = true;
        clear(kids).append(h("li", { class: "dasha-level-name muted small" }, LEVEL_LABEL[period.level + 1] + " periods"),
                           ...children.map((c) => row(c, depth + 1)));
      }
      kids.hidden = false;
      btn.setAttribute("aria-expanded", "true");
      btn.querySelector(".dasha-caret").textContent = "▾";
      if (auto) {
        const cur = [...kids.children].find((x) => x._current);
        if (cur && depth < 2) cur._open(true);
      }
    }
    function close() {
      kids.hidden = true;
      btn.setAttribute("aria-expanded", "false");
      btn.querySelector(".dasha-caret").textContent = "▸";
    }
    if (canExpand) btn.addEventListener("click", () => (kids.hidden ? open() : close()));
    li._current = current;
    li._open = open;
    return li;
  }

  const list = h("ul", { class: "dasha-list root" }, d.mahadashas.map((md) => row(md, 0)));
  const curMd = [...list.children].find((x) => x._current);
  if (curMd) curMd._open(true);     // expands the running mahadasha, bhukti and antara

  const chain = data.dasha_now || [];
  const b = d.balance;
  return h("div", null,
    h("div", { class: "card summary" },
      h("dl", { class: "kv" },
        h("dt", null, "Balance at birth"),
        h("dd", null, `${b.lord} ${b.years} y ${b.months} m ${Math.floor(b.days)} d`),
        h("dt", null, "Running now"),
        h("dd", null, chain.length
          ? h("span", null, h("strong", null, chain.map((p) => ab(p.lords[p.lords.length - 1])).join(" › ")),
              ` (prana ends ${fmtIso(chain[chain.length - 1].end, { time: true })})`)
          : "outside the 120-year cycle"),
        h("dt", null, "Dasha year"), h("dd", null, `${d.year_days} days`))),
    h("p", { class: "muted small no-print" }, "Click a period to open its sub-periods (Bhukti → Antara → Sookshma → Prana). Times are in the birth time zone."),
    list);
}

// ------------------------------------------------------------------ ruling planets
export function rulingPlanetsBox() {
  const body = h("div", null);
  let loaded = false;
  async function load() {
    clear(body).append(spinner("Calculating…"));
    let r;
    try { r = await api.rulingPlanets(); } catch (e) { clear(body).append(notice("error", e.message)); return; }
    loaded = true;
    const rp = r.rp;
    const cell = (k, v) => [h("dt", null, k), h("dd", null, v)];
    clear(body).append(
      h("p", { class: "muted" }, `${fmtIso(r.now, { time: true, seconds: true })} (${rp.moment.timezone}) at ${r.place.label}`),
      h("div", { class: "rp-grid" },
        h("div", { class: "card" }, h("h3", null, "Day"),
          h("dl", { class: "kv" }, cell("Day lord", `${rp.day_lord} (${rp.day.weekday}${rp.day.before_sunrise ? ", before sunrise" : ""})`))),
        h("div", { class: "card" }, h("h3", null, "Moon"),
          h("dl", { class: "kv" }, cell("Sign lord", rp.moon_sign_lord), cell("Star lord", rp.moon_star_lord),
            cell("Sub lord", rp.moon_sub_lord))),
        h("div", { class: "card" }, h("h3", null, "Lagna"),
          h("dl", { class: "kv" }, cell("Sign lord", rp.lagna_sign_lord), cell("Star lord", rp.lagna_star_lord),
            cell("Sub lord", rp.lagna_sub_lord))),
        r.nodes ? h("div", { class: "card" }, h("h3", null, "Nodes (sign lord / star lord)"),
          h("dl", { class: "kv" }, cell("Rahu", `${r.nodes.Rahu.sign_lord} / ${r.nodes.Rahu.star_lord}`),
            cell("Ketu", `${r.nodes.Ketu.sign_lord} / ${r.nodes.Ketu.star_lord}`))) : null),
      ...(rp.day.note ? [notice("info", rp.day.note)] : []));
  }
  const root = h("div", null,
    h("div", { class: "panel-head" },
      h("p", { class: "muted small" }, "Ruling planets for the current moment at the place set in Settings."),
      h("button", { type: "button", class: "btn no-print", onClick: load }, "↻ Refresh")),
    body);
  return { root, load: () => { if (!loaded) load(); } };
}

// ------------------------------------------------------------------ view
/** Short fact chips for the hero band: lagna, Moon's star, running dasha-bhukti. */
function heroFactList(data) {
  const { chart } = data;
  const mo = chart.planets.find((p) => p.planet === "Moon");
  const chain = data.dasha_now || [];
  const fact = (k, v) => h("span", { class: "hero-fact" }, h("b", null, k), " ", v);
  return [fact("Lagna", chart.cusps[0].sign), mo ? fact("Moon star", mo.nakshatra) : null,
          chain.length ? fact("Dasha", chain.slice(0, 2).map((p) => p.lords[p.lords.length - 1]).join(" – ")) : null];
}

export async function chartView(id) {
  const client = await api.client(id);
  if (window.kpSetPrintHeader) window.kpSetPrintHeader(client.name);
  const rep = reportPanel(client);
  const yr = yearlyPanel(client);
  const heroFacts = h("div", { class: "hero-facts no-print" });   // filled once the chart is cast
  const head = h("div", { class: "page-head client-hero" },     // themed hero band (css/themes.css)
    heroArtAll(),
    h("div", { class: "hero-text" }, h("div", { class: "hero-kicker no-print", "aria-hidden": "true" }),
      h("h1", null, client.name),
      h("p", { class: "muted" },
        `${fmtDate(client.birth_date)}, ${client.birth_time} · ${client.place || ""} (${coordsText(client.lat, client.lon)})`),
      heroFacts),
    h("div", { class: "actions no-print" },
      h("a", { class: "btn", href: `#/clients/${id}/edit` }, "Edit"),
      h("button", { type: "button", class: "btn", onClick: () => rep.open() }, "PDF report"),
      h("button", { type: "button", class: "btn", onClick: () => yr.open() }, "Yearly forecast"),
      h("button", { type: "button", class: "btn", onClick: () => window.print() }, "Print")));
  const body = h("div", null, spinner("Casting chart…"));
  const page = h("section", { class: "page chart-page" }, head, rep.root, yr.root, body);

  (async () => {
    let data;
    try { data = await api.clientChart(id); } catch (e) {
      const isPlacidus = e.body && e.body.kind === "placidus";
      clear(body).append(notice("error",
        h("strong", null, isPlacidus ? "Placidus houses cannot be calculated for this birth. " : "Could not cast the chart. "),
        e.message,
        isPlacidus ? h("p", null, "KP uses Placidus cusps, which are undefined near the poles. Check the latitude, or use a different birth place.") : null,
        h("p", null, h("a", { href: `#/clients/${id}/edit` }, "Edit birth details"))));
      return;
    }
    const style = await chartStyle();
    client._style = style;
    const { chart } = data;
    const m = chart.moment;
    const info = h("div", { class: "card meta" },
      h("dl", { class: "kv inline" },
        h("dt", null, "Local"), h("dd", null, `${fmtIso(m.local, { time: true, seconds: true })} (${m.timezone})`),
        h("dt", null, "UTC"), h("dd", null, fmtIso(m.utc, { time: true, seconds: true })),
        h("dt", null, "Ayanamsa"), h("dd", null, `${chart.ayanamsa.name} ${prettyDms(chart.ayanamsa.dms)}`),
        h("dt", null, "Houses"), h("dd", null, `Placidus · ${chart.settings.node} node · ${chart.ephemeris}`),
        h("dt", null, "Lagna"), h("dd", null, `${chart.cusps[0].sign} ${prettyDms(chart.cusps[0].degree_in_sign_dms)}`),
        h("dt", null, "Moon"), h("dd", null, (() => { const mo = chart.planets.find((p) => p.planet === "Moon");
          return `${mo.sign} ${prettyDms(mo.degree_in_sign_dms)}, ${mo.nakshatra} pada ${mo.pada}`; })())));
    const rp = rulingPlanetsBox();
    const toAsk = (fn) => { if (tabset) tabset.selectTab("ask"); fn(); };
    const pred = predictionsPanel(client, { onAskNext: (text, req) => toAsk(() => askP.ask(text, req)),
                                            onAskOwn: (text) => toAsk(() => askP.ask(text, null)) });
    let tabset = null;
    const askP = askPanel(client, { goPredictions: () => tabset && tabset.selectTab("predict") });
    const hor = horaryPanel(client);
    const trn = transitsPanel(client);
    heroFacts.append(...heroFactList(data));
    const tl = timelinePanel(client);
    const jn = journalPanel(client);
    const fm = familyPanel(client);
    const td = todayPanel(client, { onAskNext: (text, req) => toAsk(() => askP.ask(text, req)) });
    const mh = muhuratPanel(client);
    const mt = matchingPanel(client);          // batch 3
    const bt = birthTimePanel(client);
    const tcard = todayCard(client, { openTab: () => tabset && tabset.selectTab("today"), onAskNext: (text, req) => toAsk(() => askP.ask(text, req)) });
    // batch 2: the tabs in two labelled rows - "Chart" (the chart itself) and "Guidance" (questions, timing)
    const C = "Chart", G = "Guidance";
    clear(body).append(info, navagrahaStrip(chart), tcard, tabset = tabs([
      { id: "charts", group: C, label: "Charts", content: chartsPanel(data, style) },
      { id: "tables", group: C, label: "Planets & cusps", content: h("div", { class: "stack" }, planetsTable(chart), cuspsTable(chart, data.extras)) },
      { id: "details", group: C, label: "Panchang & 4-step", content: detailsPanel(data) },
      { id: "sig", group: C, label: "Significators", content: significatorsPanel(chart) },
      { id: "dasha", group: C, label: "Dasha", content: dashaPanel(data) },
      { id: "timeline", group: C, label: "Timeline", content: tl.root, onShow: tl.load },
      { id: "rp", group: C, label: "Ruling planets", content: rp.root, onShow: rp.load },
      { id: "birthtime", group: C, label: B3TABS.birthtime, badge: B3TABS.badge, content: bt.root, onShow: bt.load },
      { id: "today", group: G, label: "Today", content: td.root, onShow: td.load },
      { id: "predict", group: G, label: "Predictions", content: pred.root, onShow: pred.load },
      { id: "ask", group: G, label: "Ask", content: askP.root, onShow: askP.load },
      { id: "journal", group: G, label: "Journal", content: jn.root, onShow: jn.load },
      { id: "family", group: G, label: "Family", content: fm.root, onShow: fm.load },
      { id: "matching", group: G, label: B3TABS.matching, badge: B3TABS.badge, content: mt.root, onShow: mt.load },
      { id: "horary", group: G, label: "Horary", content: hor.root, onShow: hor.load },
      { id: "transits", group: G, label: "Transits", content: trn.root, onShow: trn.load },
      { id: "muhurat", group: G, label: "Muhurat", content: mh.root, onShow: mh.load },
      ...(() => {
        const ectx = { selectTab: (id) => tabset && tabset.selectTab(id), openReport: () => rep.open(),
                       prefillAsk: (text) => toAsk(() => askP.prefill(text)), dashaNow: data.dasha_now,
                       openYearly: () => yr.open() };
        return [{ id: "discover", group: G, label: "Discover", content: discoverPanel(ectx).root },
                { id: "offer", group: G, label: "What we offer", content: offerPanel(ectx).root }];
      })(),
    ], storageGet("kp.chartTab", "charts")));
  })();
  return page;
}
