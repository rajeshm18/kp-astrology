// Discover and What we offer tabs: client-facing explanations (content in ../content/*.js, editable by the
// owner) with a detail sub-view each, "Try it now" jumps to the right tab and ready-made questions that
// open the Ask tab pre-filled. ctx = { selectTab(id), prefillAsk(text), openReport(), openYearly(), dashaNow }.
import { clear, fmtIso, h } from "../util.js";
import { DISCOVER, DISCOVER_INTRO, DISCOVER_TITLE, ILLUSTRATIONS } from "../content/discover.js";
import { here } from "../site.js";
import { OFFER, OFFER_INTRO, OFFER_TITLE } from "../content/offer.js";
import { icon } from "./asknext.js";

let seq = 0;

function dashaSentence(chain) {
  if (!chain || chain.length < 2) return "Open the Dasha tab to see which period is running now.";
  const lord = (p) => p.lords[p.lords.length - 1];
  const [md, bh, an] = chain;
  let s = `Right now this chart is running the ${lord(md)} mahadasha (until ${fmtIso(md.end)}) and, within it, the ${lord(bh)} bhukti (until ${fmtIso(bh.end)})`;
  if (an) s += `, with the ${lord(an)} antara until ${fmtIso(an.end)}`;
  return s + ".";
}

function illustration(key) {
  const art = ILLUSTRATIONS[key];
  if (!art) return null;
  const fig = h("figure", { class: "eg-ill", "aria-hidden": "true" });
  fig.innerHTML = `<svg viewBox="0 0 240 120" focusable="false">${art}</svg>`;     // app-owned markup
  return fig;
}

function tryRow(ctx, t, questions) {
  const btn = t ? h("button", { type: "button", class: "btn btn-primary eg-try",
    onClick: () => (t.action === "report" ? ctx.openReport && ctx.openReport()
      : t.action === "yearly" ? ctx.openYearly && ctx.openYearly() : ctx.selectTab(t.tab)) },
    `Try it now — ${t.label}`) : null;
  const qs = (questions || []).length ? h("div", { class: "eg-ready" },
    h("p", { class: "eg-ready-h" }, "Or start with a ready-made question:"),
    h("div", { class: "eg-ready-list" }, questions.map((q) => h("button", { type: "button", class: "eg-chip eg-chip-sm",
      onClick: () => ctx.prefillAsk(q) }, icon("calendar"), h("span", null, q))))) : null;
  return h("div", { class: "eg-try-row" }, btn, qs);
}

function sectionsOf(sections) {
  return sections.map((s) => h("section", { class: "eg-sec" }, h("h4", null, s.h),
    s.p ? h("p", null, s.p) : null, s.list ? h("ul", null, s.list.map((x) => h("li", null, x))) : null));
}

// ------------------------------------------------------------------ Discover
export function discoverPanel(ctx) {
  const uid = ++seq;
  const root = h("div", { class: "eg-page eg-discover" });
  let lastOpener = null, openId = DISCOVER[0].id;

  function fill(text) { return text.replace("{DASHA_NOW}", dashaSentence(ctx.dashaNow)); }

  function list() {
    const items = [], heads = [];
    const acc = h("div", { class: "eg-acc" });
    DISCOVER.forEach((d, i) => {
      const qid = `eg-q${uid}-${i}`, aid = `eg-a${uid}-${i}`;
      const open = d.id === openId;
      const head = h("button", { type: "button", class: "eg-acc-q", id: qid, "aria-expanded": String(open), "aria-controls": aid },
        h("span", { class: "eg-acc-n", "aria-hidden": "true" }, String(i + 1)), h("span", { class: "eg-acc-t" }, d.q),
        h("span", { class: "eg-pm", "aria-hidden": "true" }, "+"));
      const more = h("a", { href: "#", class: "eg-more", onClick: (ev) => { ev.preventDefault(); lastOpener = d.id; detail(d); } }, "Know more →");
      const body = h("div", { class: "eg-acc-a", id: aid, role: "region", "aria-labelledby": qid, hidden: !open },
        h("p", null, fill(d.a), " ", more));
      head.addEventListener("click", () => {
        const was = head.getAttribute("aria-expanded") === "true";
        heads.forEach((b, k) => { b.setAttribute("aria-expanded", "false"); items[k].hidden = true; });
        if (!was) { head.setAttribute("aria-expanded", "true"); body.hidden = false; openId = d.id; } else openId = null;
      });
      head.addEventListener("keydown", (ev) => {
        let j = null;
        if (ev.key === "ArrowDown") j = (i + 1) % DISCOVER.length;
        else if (ev.key === "ArrowUp") j = (i - 1 + DISCOVER.length) % DISCOVER.length;
        else if (ev.key === "Home") j = 0;
        else if (ev.key === "End") j = DISCOVER.length - 1;
        if (j !== null) { ev.preventDefault(); heads[j].focus(); }
      });
      heads.push(head); items.push(body);
      acc.append(h("div", { class: "eg-acc-item" }, h("h3", { class: "eg-acc-h" }, head), body));
    });
    clear(root).append(h("div", { class: "eg-head" }, h("h2", { class: "eg-title" }, DISCOVER_TITLE),
      h("p", { class: "eg-intro" }, DISCOVER_INTRO)), acc);
    if (lastOpener) {
      const i = DISCOVER.findIndex((x) => x.id === lastOpener);
      if (i >= 0) heads[i].focus();
    }
  }

  function detail(d) {
    const x = d.detail;
    const back = h("a", { href: "#", class: "eg-back", onClick: (ev) => { ev.preventDefault(); list(); } }, "← Back to all questions");
    const title = h("h2", { class: "eg-title", tabindex: "-1" }, x.title);
    clear(root).append(h("article", { class: "eg-detail" }, back,
      h("div", { class: "eg-detail-head" }, h("div", null, h("p", { class: "eg-kicker" }, d.q), title,
        h("p", { class: "eg-lead" }, fill(x.lead))), illustration(x.ill)),
      h("div", { class: "eg-secs" }, sectionsOf(x.sections)),
      tryRow(ctx, x.try, x.ask)));
    title.focus();
    root.scrollIntoView({ block: "start" });
  }

  list();
  return { root };
}

// ------------------------------------------------------------------ What we offer
export function offerPanel(ctx) {
  const root = h("div", { class: "eg-page eg-offer" });
  let lastOpener = null;

  function grid() {
    const links = {};
    clear(root).append(h("div", { class: "eg-head" }, h("h2", { class: "eg-title" }, OFFER_TITLE),
      h("p", { class: "eg-intro" }, here(OFFER_INTRO))),
      h("div", { class: "eg-tiles" }, OFFER.map((o) => {
        const more = h("a", { href: "#", class: "eg-more", onClick: (ev) => { ev.preventDefault(); lastOpener = o.id; detail(o); } },
          "Explain more →", h("span", { class: "sr-only" }, ` about ${o.title}`));
        links[o.id] = more;
        return h("div", { class: "eg-tile" }, icon(o.icon, "eg-tile-ic"),
          h("div", null, h("h3", null, o.title), h("p", null, o.promise), more));
      })));
    if (lastOpener && links[lastOpener]) links[lastOpener].focus();
  }

  function detail(o) {
    const x = o.detail;
    const back = h("a", { href: "#", class: "eg-back", onClick: (ev) => { ev.preventDefault(); grid(); } }, "← Back to all services");
    const title = h("h2", { class: "eg-title", tabindex: "-1" }, o.title);
    clear(root).append(h("article", { class: "eg-detail" }, back,
      h("div", { class: "eg-detail-head" }, h("div", null, title, h("p", { class: "eg-lead" }, o.promise)),
        icon(o.icon, "eg-tile-ic eg-big")),
      h("div", { class: "eg-secs" },
        h("section", { class: "eg-sec" }, h("h4", null, "What it covers"), h("p", null, here(x.covers))),
        h("section", { class: "eg-sec" }, h("h4", null, "Questions it answers"), h("ul", null, x.events.map((e) => h("li", null, e)))),
        h("section", { class: "eg-sec" }, h("h4", null, "How to use it"), h("ol", null, x.how.map((e) => h("li", null, e))))),
      tryRow(ctx, x.try, x.ask)));
    title.focus();
    root.scrollIntoView({ block: "start" });
  }

  grid();
  return { root };
}
