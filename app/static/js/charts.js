// Hand-written SVG chart drawings: North Indian (diamond) and South Indian (4x4 grid),
// each as a Rasi (sign) chart or a KP Bhava (Placidus cusp) chart.
//
// NORTH INDIAN: houses are fixed in position. House 1 is the top-centre diamond and the
// houses run COUNTER-CLOCKWISE: 2 top-left triangle, 3 upper-left triangle, 4 left diamond,
// 5 lower-left, 6 bottom-left, 7 bottom diamond, 8 bottom-right, 9 lower-right,
// 10 right diamond, 11 upper-right, 12 top-right. The sign number (1 = Aries ... 12 = Pisces)
// occupying each house is written in it.
//
// SOUTH INDIAN: signs are fixed. Pisces is top-left, then Aries, Taurus, Gemini along the top
// row, continuing CLOCKWISE: Cancer, Leo down the right side, Virgo bottom-right, Libra,
// Scorpio, Sagittarius (bottom-left) along the bottom, Capricorn, Aquarius up the left side.
// The lagna sign is marked with a diagonal stroke and an "As" entry.

import { s, ab, degMin, signOf, SIGNS, SIGN_ABBR, ROMAN } from "./util.js";

const S = 400;                 // viewBox size (square)
const NODES = new Set(["Rahu", "Ketu"]);

// ------------------------------------------------------------------ geometry
const P = {
  TL: [0, 0], T: [S / 2, 0], TR: [S, 0], R: [S, S / 2], BR: [S, S], B: [S / 2, S], BL: [0, S], L: [0, S / 2],
  C: [S / 2, S / 2],
  ITL: [S / 4, S / 4], ITR: [3 * S / 4, S / 4], IBR: [3 * S / 4, 3 * S / 4], IBL: [S / 4, 3 * S / 4],
};

/** North Indian house polygons, index 1..12, plus the vertex the sign number sits next to. */
export const NORTH_HOUSES = {
  1: { poly: [P.T, P.ITL, P.C, P.ITR], num: P.C, dir: [0, -1] },
  2: { poly: [P.TL, P.T, P.ITL], num: P.ITL, dir: [0, -1] },
  3: { poly: [P.TL, P.ITL, P.L], num: P.ITL, dir: [-1, 0] },
  4: { poly: [P.L, P.ITL, P.C, P.IBL], num: P.C, dir: [-1, 0] },
  5: { poly: [P.L, P.IBL, P.BL], num: P.IBL, dir: [-1, 0] },
  6: { poly: [P.BL, P.IBL, P.B], num: P.IBL, dir: [0, 1] },
  7: { poly: [P.B, P.IBL, P.C, P.IBR], num: P.C, dir: [0, 1] },
  8: { poly: [P.B, P.IBR, P.BR], num: P.IBR, dir: [0, 1] },
  9: { poly: [P.BR, P.IBR, P.R], num: P.IBR, dir: [1, 0] },
  10: { poly: [P.R, P.IBR, P.C, P.ITR], num: P.C, dir: [1, 0] },
  11: { poly: [P.R, P.ITR, P.TR], num: P.ITR, dir: [1, 0] },
  12: { poly: [P.TR, P.ITR, P.T], num: P.ITR, dir: [0, -1] },
};

/** South Indian cell (row, col) for each sign index 0=Aries..11=Pisces (clockwise from Pisces top-left). */
export const SOUTH_CELLS = [
  [0, 1], [0, 2], [0, 3], [1, 3], [2, 3], [3, 3], [3, 2], [3, 1], [3, 0], [2, 0], [1, 0], [0, 0],
];

// ------------------------------------------------------------------ text fitting
const area2 = (poly) => poly.reduce((a, p, i) => {
  const q = poly[(i + 1) % poly.length];
  return a + p[0] * q[1] - q[0] * p[1];
}, 0);

/** Distance of point inside a convex polygon to its nearest edge (negative = outside). */
function inset(poly, x, y) {
  const sign = area2(poly) > 0 ? 1 : -1;
  let best = Infinity;
  for (let i = 0; i < poly.length; i++) {
    const [ax, ay] = poly[i], [bx, by] = poly[(i + 1) % poly.length];
    const len = Math.hypot(bx - ax, by - ay);
    const d = sign * ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / len;
    best = Math.min(best, d);
  }
  return best;
}

const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

const textWidth = (str, fs) => [...str].length * fs * 0.6;

/**
 * Find the largest font size / fewest columns at which all items fit inside `poly`
 * without touching `avoid` boxes. Items: [{text, extra?}] where extra is appended width text.
 */
function fitBlock(poly, items, avoid, anchor) {
  const xs = poly.map((p) => p[0]), ys = poly.map((p) => p[1]);
  const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
  const n = items.length;
  for (let fs = 13; fs >= 6.5; fs -= 0.5) {
    const lh = fs * 1.22;
    const maxW = Math.max(...items.map((it) => textWidth(it.text + (it.suffix || ""), fs)));
    const gap = fs * 0.7;
    for (let cols = 1; cols <= 3 && cols <= n; cols++) {
      const rows = Math.ceil(n / cols);
      const w = cols * maxW + (cols - 1) * gap, hgt = rows * lh;
      let best = null;
      for (let cy = minY + hgt / 2; cy <= maxY - hgt / 2; cy += 2) {
        for (let cx = minX + w / 2; cx <= maxX - w / 2; cx += 2) {
          const box = { x: cx - w / 2, y: cy - hgt / 2, w, h: hgt };
          const pad = 3;
          if (inset(poly, box.x, box.y) < pad || inset(poly, box.x + w, box.y) < pad ||
              inset(poly, box.x, box.y + hgt) < pad || inset(poly, box.x + w, box.y + hgt) < pad) continue;
          if (avoid.some((a) => overlaps(a, box))) continue;
          const dist = Math.hypot(cx - anchor[0], cy - anchor[1]);
          if (!best || dist < best.dist) best = { dist, box };
        }
      }
      if (best) return { fs, lh, cols, rows, colW: maxW, gap, box: best.box };
    }
  }
  return null;
}

/** Horizontal extent [x0, x1] of a convex polygon at height y (null if outside). */
function spanAt(poly, y) {
  const xs = [];
  for (let i = 0; i < poly.length; i++) {
    const [ax, ay] = poly[i], [bx, by] = poly[(i + 1) % poly.length];
    if ((y - ay) * (y - by) <= 0 && ay !== by) xs.push(ax + (bx - ax) * (y - ay) / (by - ay));
  }
  return xs.length >= 2 ? [Math.min(...xs), Math.max(...xs)] : null;
}

/**
 * Row-wise layout for triangles whose long edge is horizontal (North chart top/bottom houses):
 * rows start at the wide edge and hold as many items as the triangle is wide at that depth.
 */
function fitRows(poly, items, avoid) {
  const ys = poly.map((p) => p[1]);
  const minY = Math.min(...ys), maxY = Math.max(...ys);
  const top = spanAt(poly, minY + 0.01), bot = spanAt(poly, maxY - 0.01);
  const wTop = top ? top[1] - top[0] : 0, wBot = bot ? bot[1] - bot[0] : 0;
  if (Math.abs(wTop - wBot) < 20) return null;                // not a wedge: use the block layout
  const down = wTop > wBot;                                    // start at the wide edge
  for (let fs = 13; fs >= 6.5; fs -= 0.5) {
    const lh = fs * 1.22, gap = fs * 0.7, pad = 4;
    const colW = Math.max(...items.map((it) => textWidth(it.text + (it.suffix || ""), fs)));
    const rows = [];
    let i = 0, y = down ? minY + pad : maxY - pad;
    while (i < items.length) {
      const yA = down ? y : y - lh, yB = yA + lh;
      if (yA < minY || yB > maxY) break;
      const a = spanAt(poly, yA + 0.01), b = spanAt(poly, yB - 0.01);
      if (!a || !b) break;
      // inset by `pad` measured perpendicular to the slanted edges (approx. pad * sqrt(5) for 1:2 slopes)
      const x0 = Math.max(a[0], b[0]) + pad * 2.3, x1 = Math.min(a[1], b[1]) - pad * 2.3;
      const k = Math.min(items.length - i, Math.floor((x1 - x0 + gap) / (colW + gap)));
      if (k < 1) break;
      const w = k * colW + (k - 1) * gap, box = { x: (x0 + x1) / 2 - w / 2, y: yA, w, h: lh };
      if (avoid.some((r) => overlaps(r, box))) break;
      rows.push({ box, n: k, start: i });
      i += k;
      y = down ? y + lh : y - lh;
    }
    if (i >= items.length) return { fs, lh, gap, colW, rows: down ? rows : rows.reverse() };
  }
  return null;
}

function drawItems(g, poly, items, avoid, anchor) {
  if (!items.length) return;
  const rowFit = fitRows(poly, items, avoid);
  let fit = fitBlock(poly, items, avoid, anchor);
  if (rowFit && (!fit || rowFit.fs > fit.fs)) {
    // keep zodiacal order reading top-to-bottom, left-to-right
    const ordered = rowFit.rows.slice().sort((a, b) => a.box.y - b.box.y);
    let idx = 0;
    for (const r of ordered) {
      for (let c = 0; c < r.n; c++, idx++) {
        const it = items[idx];
        const x = r.box.x + c * (rowFit.colW + rowFit.gap) + rowFit.colW / 2;
        const t = s("text", { x: x.toFixed(1), y: (r.box.y + rowFit.lh * 0.78).toFixed(1), "font-size": rowFit.fs,
                              "text-anchor": "middle", class: `ct ${it.cls || ""}` }, it.text);
        if (it.suffix) t.append(s("tspan", { class: "ct-retro" }, it.suffix));
        if (it.title) t.prepend(s("title", null, it.title));
        g.append(t);
      }
    }
    return;
  }
  if (!fit) fit = fitBlock(poly, items, [], anchor);           // last resort: ignore reserved boxes
  if (!fit) {                                                  // should not happen for <= 12 items
    const fs = 6, lh = 7.5;
    fit = { fs, lh, cols: 1, rows: items.length, colW: 0, gap: 0,
            box: { x: anchor[0], y: anchor[1] - (items.length * lh) / 2, w: 0, h: items.length * lh } };
  }
  const { fs, lh, cols, rows, colW, gap, box } = fit;
  items.forEach((it, i) => {
    const col = Math.floor(i / rows), row = i % rows;
    // centre the last column if it is shorter
    const inCol = col === cols - 1 ? items.length - col * rows : rows;
    const yOff = (rows - inCol) * lh / 2;
    const x = box.x + col * (colW + gap) + colW / 2;
    const y = box.y + yOff + row * lh + lh * 0.78;
    const t = s("text", { x: x.toFixed(1), y: y.toFixed(1), "font-size": fs, "text-anchor": "middle",
                          class: `ct ${it.cls || ""}` }, it.text);
    if (it.suffix) t.append(s("tspan", { class: "ct-retro" }, it.suffix));
    if (it.title) t.prepend(s("title", null, it.title));
    g.append(t);
  });
}

// ------------------------------------------------------------------ items
function planetItem(p, degrees = true) {
  const retro = p.retrograde && !NODES.has(p.planet);   // nodes are (almost) always retrograde: not marked
  const fo = p.planet === "Fortuna";
  return {
    text: degrees ? `${ab(p.planet)} ${degMin(p.longitude)}` : ab(p.planet), suffix: retro ? " R" : "",
    cls: fo ? "ct-fortuna" : "ct-planet",
    title: degrees
      ? `${p.planet} ${p.sign} ${p.degree_in_sign_dms || degMin(p.longitude)}${p.retrograde ? " (retrograde)" : ""}${p.house ? `, house ${p.house}` : ""}`
      : `${p.planet} in ${SIGNS[signOf(p.longitude)]}`,
    lon: p.longitude,
  };
}

function lagnaItem(cusp1, degrees = true) {
  return { text: degrees ? `As ${degMin(cusp1.longitude)}` : "As", cls: "ct-lagna",
           title: `Ascendant ${SIGNS[signOf(cusp1.longitude)]}${degrees ? " " + (cusp1.degree_in_sign_dms || degMin(cusp1.longitude)) : ""}`,
           lon: cusp1.longitude };
}

function cuspItem(c) {
  return { text: `${ROMAN[c.house - 1]} ${degMin(c.longitude)}`, cls: "ct-cusp",
           title: `Cusp ${c.house}: ${c.sign} ${c.degree_in_sign_dms}`, lon: c.longitude };
}

// ------------------------------------------------------------------ north
/**
 * cells[h] = { sign: 0..11, items: [...] }  for h = 1..12
 */
function drawNorth(cells, { ariaLabel }) {
  const svg = s("svg", { viewBox: `-2 -2 ${S + 4} ${S + 4}`, class: "chart chart-north", role: "img",
                         "aria-label": ariaLabel });
  svg.append(s("rect", { x: 0, y: 0, width: S, height: S, class: "ch-frame" }));
  svg.append(s("path", { class: "ch-line",
    d: `M0 0L${S} ${S}M${S} 0L0 ${S}M${S / 2} 0L${S} ${S / 2}L${S / 2} ${S}L0 ${S / 2}Z` }));
  for (let hno = 1; hno <= 12; hno++) {
    const geo = NORTH_HOUSES[hno], cell = cells[hno];
    const g = s("g", { class: "ch-house", "data-house": hno });
    // sign number, placed just inside the house next to its inner vertex
    const [vx, vy] = geo.num, [dx, dy] = geo.dir;
    const big = hno % 3 === 1;                       // diamonds: 1, 4, 7, 10
    const off = big ? 14 : 13;
    const nx = vx + dx * off, ny = vy + dy * off;
    g.append(s("text", { x: nx, y: ny + 4, "text-anchor": "middle", class: "ch-signnum", "font-size": 12 },
               String(cell.sign + 1), s("title", null, SIGNS[cell.sign])));
    const avoid = [{ x: nx - 9, y: ny - 9, w: 18, h: 18 }];
    const xs = geo.poly.map((p) => p[0]), ys = geo.poly.map((p) => p[1]);
    const centroid = [xs.reduce((a, b) => a + b) / xs.length, ys.reduce((a, b) => a + b) / ys.length];
    drawItems(g, geo.poly, cell.items, avoid, centroid);
    svg.append(g);
  }
  return svg;
}

// ------------------------------------------------------------------ south
function drawSouth(cells, { ariaLabel, lagnaSign, centre }) {
  const c = S / 4;
  const svg = s("svg", { viewBox: `-2 -2 ${S + 4} ${S + 4}`, class: "chart chart-south", role: "img",
                         "aria-label": ariaLabel });
  svg.append(s("rect", { x: 0, y: 0, width: S, height: S, class: "ch-frame" }));
  const lines = [`M${c} 0V${S}`, `M${3 * c} 0V${S}`, `M0 ${c}H${S}`, `M0 ${3 * c}H${S}`,
                 `M${2 * c} 0V${c}`, `M${2 * c} ${3 * c}V${S}`, `M0 ${2 * c}H${c}`, `M${3 * c} ${2 * c}H${S}`];
  svg.append(s("path", { class: "ch-line", d: lines.join("") }));
  for (let sign = 0; sign < 12; sign++) {
    const [row, col] = SOUTH_CELLS[sign];
    const x0 = col * c, y0 = row * c;
    const g = s("g", { class: "ch-sign", "data-sign": sign + 1 });
    if (sign === lagnaSign) {
      g.append(s("path", { class: "ch-lagna-mark", d: `M${x0} ${y0 + 22}L${x0 + 22} ${y0}M${x0} ${y0 + 28}L${x0 + 28} ${y0}` }));
    }
    g.append(s("text", { x: x0 + c - 5, y: y0 + c - 6, "text-anchor": "end", class: "ch-signname", "font-size": 10 },
               SIGN_ABBR[sign], s("title", null, SIGNS[sign])));
    const poly = [[x0, y0], [x0 + c, y0], [x0 + c, y0 + c], [x0, y0 + c]];
    const avoid = [{ x: x0 + c - 22, y: y0 + c - 17, w: 22, h: 17 }];
    if (sign === lagnaSign) avoid.push({ x: x0, y: y0, w: 16, h: 16 });
    drawItems(g, poly, cells[sign], avoid, [x0 + c / 2, y0 + c / 2 - 4]);
    svg.append(g);
  }
  // centre block
  const g = s("g", { class: "ch-centre" });
  const lines2 = centre.filter(Boolean);
  const lh = 17, y0 = S / 2 - ((lines2.length - 1) * lh) / 2;
  lines2.forEach((t, i) => {
    let fs = i === 0 ? 14 : 11.5;
    const maxW = 2 * c - 16;
    while (textWidth(t, fs) * 0.92 > maxW && fs > 7) fs -= 0.5;
    g.append(s("text", { x: S / 2, y: y0 + i * lh + 4, "text-anchor": "middle", "font-size": fs,
                         class: i === 0 ? "ch-centre-title" : "ch-centre-text" }, t));
  });
  svg.append(g);
  return svg;
}

// ------------------------------------------------------------------ public API
const byLon = (a, b) => a.lon - b.lon;

/**
 * kind: "rasi" | "bhava";  style: "north" | "south"
 * centre: lines of text for the South Indian centre block.
 */
export function drawChart(chart, { kind, style, centre = [], extras = [], degrees = true, title: forcedTitle }) {
  const cusps = chart.cusps, planets = [...chart.planets, ...extras];
  const lagnaSign = signOf(cusps[0].longitude);
  const signChart = kind === "rasi" || kind === "navamsa";
  const title = forcedTitle || (kind === "rasi" ? "Rasi chart" : kind === "navamsa" ? "Navamsa (D9) chart" : "KP Bhava (cusp) chart");
  const ariaLabel = `${title}, ${style === "north" ? "North" : "South"} Indian style. Lagna ${SIGNS[lagnaSign]}.`;

  if (style === "north") {
    const cells = {};
    if (signChart) {
      for (let hno = 1; hno <= 12; hno++) cells[hno] = { sign: (lagnaSign + hno - 1) % 12, items: [] };
      cells[1].items.push(lagnaItem(cusps[0], degrees));
      for (const p of planets) {
        const hno = ((signOf(p.longitude) - lagnaSign + 12) % 12) + 1;
        cells[hno].items.push(planetItem(p, degrees));
      }
    } else {
      for (let hno = 1; hno <= 12; hno++) {
        const cu = cusps[hno - 1];
        cells[hno] = { sign: signOf(cu.longitude), items: [{ ...cuspItem(cu), text: `${SIGN_ABBR[signOf(cu.longitude)]} ${degMin(cu.longitude)}` }] };
      }
      for (const p of planets) cells[p.house].items.push(planetItem(p));
    }
    for (let hno = 1; hno <= 12; hno++) {
      const [head, ...rest] = cells[hno].items;
      // keep the lagna / cusp line first, planets after it in zodiacal order from the cusp
      if (kind === "bhava") {
        const c0 = cusps[hno - 1].longitude;
        rest.sort((a, b) => ((a.lon - c0 + 360) % 360) - ((b.lon - c0 + 360) % 360));
        cells[hno].items = [head, ...rest];
      } else if (hno === 1) {
        cells[hno].items = [head, ...rest.sort(byLon)];
      } else {
        cells[hno].items.sort(byLon);
      }
    }
    return drawNorth(cells, { ariaLabel });
  }

  const cells = Array.from({ length: 12 }, () => []);
  if (signChart) {
    cells[lagnaSign].push(lagnaItem(cusps[0], degrees));
  } else {
    for (const cu of cusps) cells[signOf(cu.longitude)].push(cuspItem(cu));
  }
  for (const p of planets) cells[signOf(p.longitude)].push(planetItem(p, degrees));
  cells.forEach((items) => items.sort(byLon));
  return drawSouth(cells, { ariaLabel, lagnaSign, centre: [title.replace(" chart", ""), ...centre] });
}
