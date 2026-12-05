/* Sidera web workbench — sidera-svg.js
 * Monochrome inline SVG charts: Classical circular wheel and Renaissance square Figura Coeli,
 * with angular anti-collision label fan-out, tick leader lines, and optional Ptolemaic aspect chords.
 * Depends on sidera-math.js. No DOM access, no network.
 */
/* --- INLINE MONOCHROME SVG CHARTS: CLASSICAL WHEEL & RENAISSANCE SQUARE (Figura Coeli) --- */
const SVG_SIGN_GLYPHS = ["♈","♉","♊","♋","♌","♍","♎","♏","♐","♑","♒","♓"];
const SVG_PLANET_GLYPHS = { Sun: "☉", Moon: "☽", Mercury: "☿", Venus: "♀", Mars: "♂", Jupiter: "♃", Saturn: "♄" };
const SVG_TEXT_VS = "\uFE0E";
const SVG_SQUARE_REGIONS = {
  1: [[0,2],[1,1],[2,2],[1,3]], 4: [[2,4],[1,3],[2,2],[3,3]], 7: [[4,2],[3,3],[2,2],[3,1]], 10: [[2,0],[3,1],[2,2],[1,1]],
  2: [[0,2],[0,4],[1,3]], 3: [[0,4],[2,4],[1,3]], 5: [[2,4],[4,4],[3,3]], 6: [[4,4],[4,2],[3,3]],
  8: [[4,2],[4,0],[3,1]], 9: [[4,0],[2,0],[3,1]], 11: [[2,0],[0,0],[1,1]], 12: [[0,0],[0,2],[1,1]],
};
const CHART_STANDALONE_CSS =
  ".c-ring,.c-fine,.c-cusp,.c-axis,.c-horizon,.c-meridian{fill:none;stroke:#111}.c-fine{stroke:#bbb;stroke-width:.7}" +
  ".c-ring{stroke-width:1.2}.c-cusp{stroke:#666;stroke-width:.9}.c-axis{stroke-width:1.8}.c-horizon{stroke-width:1.5}" +
  ".c-meridian{stroke-width:1.1;stroke-dasharray:5 4}.c-mark{fill:#111;stroke:none}text{fill:#111;font-family:Georgia,serif}" +
  ".t-sign{font-size:15px;fill:#555}.t-house,.t-cusp,.t-deg{font-family:monospace;fill:#555}.t-house{font-size:10px}" +
  ".t-cusp{font-size:9px}.t-deg{font-size:8.5px}.t-planet{font-size:15px}.t-axis{font-family:monospace;font-size:10px;font-weight:600}" +
  ".t-title{font-size:13px;font-style:italic}.t-planet-sm{font-size:12px}.c-lead{fill:none;stroke:#555;stroke-width:.6}" +
  ".c-asp-trine,.c-asp-sextile,.c-asp-square,.c-asp-opposition{fill:none;stroke:#333;stroke-width:.8}" +
  ".c-asp-sextile{stroke-dasharray:1.5 2.5}.c-asp-square{stroke-dasharray:5 3}.c-asp-opposition{stroke-width:1.4}";

function svgNum(x) { return Number.isFinite(x) ? String(Math.round(x * 100) / 100) : "0"; }
function svgPolar(cx, cy, r, angDeg) { return [cx + r * Math.cos(rad(angDeg)), cy - r * Math.sin(rad(angDeg))]; }
function svgLine(x1, y1, x2, y2, cls) {
  return `<line class="${cls}" x1="${svgNum(x1)}" y1="${svgNum(y1)}" x2="${svgNum(x2)}" y2="${svgNum(y2)}" stroke="currentColor"/>`;
}
function svgText(x, y, cls, text, anchor = "middle") {
  return `<text class="${cls}" x="${svgNum(x)}" y="${svgNum(y)}" text-anchor="${anchor}" dominant-baseline="central">${escHtml(text)}</text>`;
}

function chartPlanets(planets) {
  const list = Array.isArray(planets) ? planets : Object.entries(planets || {}).map(([name, lon]) => ({ name, lon }));
  return list
    .filter(p => p && p.lon !== null && p.lon !== undefined && Number.isFinite(Number(p.lon)))
    .map(p => ({ name: String(p.name ?? "?"), lon: norm360(Number(p.lon)) }));
}
function chartGlyph(name) {
  const g = SVG_PLANET_GLYPHS[name];
  return g ? g + SVG_TEXT_VS : String(name).slice(0, 3);
}
function chartSignGlyph(lon) { return SVG_SIGN_GLYPHS[Math.floor(norm360(lon) / 30) % 12] + SVG_TEXT_VS; }
function chartDegSign(lon) {
  const x = norm360(lon);
  const idx = Math.floor(x / 30);
  const d = Math.floor(x - 30 * idx + 1e-9);
  return `${d}°${SVG_SIGN_GLYPHS[idx % 12]}${SVG_TEXT_VS}`;
}
function chartCusps(o) {
  const c = o && o.cusps;
  if (Array.isArray(c) && c.length === 12 && c.every(Number.isFinite)) return c.map(norm360);
  if (o && Number.isFinite(o.asc)) {
    const s0 = Math.floor(norm360(o.asc) / 30) * 30;
    return Array.from({ length: 12 }, (_, i) => norm360(s0 + 30 * i));
  }
  return null;
}
function houseOfLonJS(lon, cusps) {
  for (let i = 0; i < 12; i++) {
    const span = norm360(cusps[(i + 1) % 12] - cusps[i]);
    if (norm360(lon - cusps[i]) < (span === 0 ? 360 : span)) return i + 1;
  }
  return 1;
}
/* Angular anti-collision fan-out.
 * Given true ecliptic longitudes, return display angles (same order as input) such that every pair of
 * circular neighbours is at least `minSepDeg` apart, the zodiacal order is preserved, and each cluster is
 * centred on the mean of its members' true longitudes (least-squares displacement). The circle is cut at the
 * widest empty gap so clusters straddling 0°/360° Aries are handled like any other. If the circle is too
 * crowded (n * minSep > 360) the separation shrinks to 360 / n.
 */
function chartFanOutAngles(lons, minSepDeg = 8) {
  const n = lons.length;
  if (n === 0) return [];
  if (n === 1) return [norm360(lons[0])];
  const sep = Math.min(minSepDeg, 360 / n);
  const order = lons.map((lon, i) => ({ i, lon: norm360(lon) })).sort((a, b) => a.lon - b.lon || a.i - b.i);
  let cut = 0, widest = -1;
  for (let k = 0; k < n; k++) {
    const gap = k === 0 ? order[0].lon + 360 - order[n - 1].lon : order[k].lon - order[k - 1].lon;
    if (gap > widest) { widest = gap; cut = k; }
  }
  const seq = order.slice(cut).concat(order.slice(0, cut));
  const base = seq[0].lon;
  const x = seq.map(o => norm360(o.lon - base));  // unwrapped, ascending from 0
  // Pool-adjacent-violators style cluster merge on the line.
  let clusters = x.map((v, k) => ({ start: k, len: 1, sum: v }));
  const pos = c => c.sum / c.len - (sep * (c.len - 1)) / 2;  // first slot of a cluster centred on its mean
  let merged = true;
  while (merged) {
    merged = false;
    for (let k = 0; k + 1 < clusters.length; k++) {
      const a = clusters[k], b = clusters[k + 1];
      if (pos(a) + sep * a.len > pos(b) + 1e-9) {
        clusters.splice(k, 2, { start: a.start, len: a.len + b.len, sum: a.sum + b.sum });
        merged = true;
        break;
      }
    }
  }
  const disp = new Array(n);
  clusters.forEach(c => { for (let j = 0; j < c.len; j++) disp[c.start + j] = pos(c) + sep * j; });
  // Wrap-around check across the cut: if the ends collide, space everything evenly from the cluster mean.
  if (disp[n - 1] - disp[0] > 360 - sep + 1e-9) {
    const mean = disp.reduce((a, v) => a + v, 0) / n;
    const even = 360 / n;
    for (let k = 0; k < n; k++) disp[k] = mean + even * (k - (n - 1) / 2);
  }
  const out = new Array(n);
  seq.forEach((o, k) => { out[o.i] = norm360(base + disp[k]); });
  return out;
}

/* Ptolemaic aspect chords between plotted bodies (sextile, square, trine, opposition; conjunctions are not drawn). */
const CHART_ASPECTS = [
  { ang: 60, name: "sextile", cls: "c-asp-sextile" },
  { ang: 90, name: "square", cls: "c-asp-square" },
  { ang: 120, name: "trine", cls: "c-asp-trine" },
  { ang: 180, name: "opposition", cls: "c-asp-opposition" },
];
function chartAspectPairs(planets, orbDeg = 6) {
  const out = [];
  for (let i = 0; i < planets.length; i++) {
    for (let j = i + 1; j < planets.length; j++) {
      const d = Math.abs(signedDiff(planets[i].lon, planets[j].lon));
      for (const a of CHART_ASPECTS) {
        if (Math.abs(d - a.ang) <= orbDeg) out.push({ a: planets[i], b: planets[j], aspect: a.name, cls: a.cls, orb: Math.abs(d - a.ang) });
      }
    }
  }
  return out;
}

/* Wheel planet layout: display angle, glyph and degree-label anchor points (exposed for tests). */
const CHART_WHEEL_GEOM = { cx: 240, cy: 240, R0: 188, R1: 158, R2: 66, rGlyph: 136, rDeg: 113, tick: 6, minSep: 8 };
function chartWheelLayout(o, planets) {
  const g = CHART_WHEEL_GEOM;
  const orient = Number.isFinite(o.asc) ? o.asc : 0;
  const ang = lon => 180 + (norm360(lon) - orient);
  const disp = chartFanOutAngles(planets.map(p => p.lon), Number.isFinite(o.minSepDeg) ? o.minSepDeg : g.minSep);
  return planets.map((p, k) => {
    const a = ang(p.lon), d = ang(disp[k]);
    return {
      name: p.name, lon: p.lon, dispLon: disp[k], shifted: Math.abs(signedDiff(disp[k], p.lon)) > 0.05,
      ring: svgPolar(g.cx, g.cy, g.R1, a), tickEnd: svgPolar(g.cx, g.cy, g.R1 - g.tick, a),
      leadEnd: svgPolar(g.cx, g.cy, g.rGlyph + 10, d),
      glyph: svgPolar(g.cx, g.cy, g.rGlyph, d), deg: svgPolar(g.cx, g.cy, g.rDeg, d), degAngle: d,
      chord: svgPolar(g.cx, g.cy, g.R2, a),
    };
  });
}
function chartAriaLabel(o, kind) {
  const bits = [`${kind} chart`];
  if (Number.isFinite(o.asc)) bits.push(`Ascendant ${fmtLon(o.asc)}`);
  if (Number.isFinite(o.mc)) bits.push(`Midheaven ${fmtLon(o.mc)}`);
  return bits.join(", ");
}

function chartWheelSvg(o, cusps, planets) {
  const cx = 240, cy = 240, R0 = 188, R1 = 158, R2 = 66;
  const hasAsc = Number.isFinite(o.asc);
  const orient = hasAsc ? o.asc : 0;
  const P = (r, lon) => svgPolar(cx, cy, r, 180 + (norm360(lon) - orient));
  const s = [];
  s.push(`<circle class="c-ring" cx="${cx}" cy="${cy}" r="${R0}" stroke="currentColor" fill="none"/>`);
  s.push(`<circle class="c-ring" cx="${cx}" cy="${cy}" r="${R1}" stroke="currentColor" fill="none"/>`);
  s.push(`<circle class="c-fine" cx="${cx}" cy="${cy}" r="${R2}" stroke="currentColor" fill="none"/>`);
  for (let k = 0; k < 12; k++) {
    const [x1, y1] = P(R1, 30 * k), [x2, y2] = P(R0, 30 * k);
    s.push(svgLine(x1, y1, x2, y2, "c-ring"));
    const [gx, gy] = P((R0 + R1) / 2, 30 * k + 15);
    s.push(svgText(gx, gy, "t-sign", SVG_SIGN_GLYPHS[k] + SVG_TEXT_VS));
  }
  for (let d = 0; d < 360; d += 5) {
    if (d % 30 === 0) continue;
    const [x1, y1] = P(R1, d), [x2, y2] = P(R1 + (d % 10 === 0 ? 7 : 4), d);
    s.push(svgLine(x1, y1, x2, y2, "c-fine"));
  }
  if (cusps) {
    for (let i = 0; i < 12; i++) {
      const [x1, y1] = P(R2, cusps[i]), [x2, y2] = P(R1, cusps[i]);
      s.push(svgLine(x1, y1, x2, y2, i % 3 === 0 ? "c-axis" : "c-cusp"));
      const span = norm360(cusps[(i + 1) % 12] - cusps[i]);
      const [nx, ny] = P(R2 + 13, cusps[i] + (span === 0 ? 360 : span) / 2);
      s.push(svgText(nx, ny, "t-house", String(i + 1)));
      const [lx, ly] = P(R0 + 22, cusps[i]);
      s.push(svgText(lx, ly, "t-cusp", chartDegSign(cusps[i])));
    }
  }
  if (hasAsc) {
    const [ax, ay] = P(R0, o.asc), [dx, dy] = P(R0, o.asc + 180);
    s.push(svgLine(ax, ay, dx, dy, "c-horizon"));
    [["ASC", o.asc], ["DSC", o.asc + 180]].forEach(([lbl, lon]) => {
      const [tx, ty] = P(R2 - 17, lon);
      s.push(svgText(tx, ty, "t-axis", lbl));
    });
  }
  if (Number.isFinite(o.mc)) {
    const [mx, my] = P(R0, o.mc), [ix, iy] = P(R0, o.mc + 180);
    s.push(svgLine(mx, my, ix, iy, "c-meridian"));
    [["MC", o.mc], ["IC", o.mc + 180]].forEach(([lbl, lon]) => {
      const [tx, ty] = P(R2 - 17, lon);
      s.push(svgText(tx, ty, "t-axis", lbl));
    });
  }
  const layout = chartWheelLayout(o, planets);
  const pairs = chartAspectPairs(planets, Number.isFinite(o.aspectOrbDeg) ? o.aspectOrbDeg : 6);
  if (pairs.length) {
    const chordOf = p => layout[planets.indexOf(p)].chord;
    const chords = pairs.map(q => {
      const [x1, y1] = chordOf(q.a), [x2, y2] = chordOf(q.b);
      return `<g><title>${escHtml(q.a.name)} ${escHtml(q.aspect)} ${escHtml(q.b.name)} (orb ${q.orb.toFixed(1)}°)</title>${svgLine(x1, y1, x2, y2, q.cls)}</g>`;
    });
    s.push(`<g class="c-aspects"${o.aspects ? "" : ' display="none"'}>${chords.join("")}</g>`);
  }
  layout.forEach(L => {
    s.push(svgLine(L.ring[0], L.ring[1], L.tickEnd[0], L.tickEnd[1], "c-axis"));
    if (L.shifted) s.push(svgLine(L.tickEnd[0], L.tickEnd[1], L.leadEnd[0], L.leadEnd[1], "c-lead"));
    s.push(`<g><title>${escHtml(L.name)} ${escHtml(fmtLon(L.lon))}</title>${svgText(L.glyph[0], L.glyph[1], "t-planet", chartGlyph(L.name))}</g>`);
    // Degree label set radially (reads outward on the right half, inward on the left) so neighbours never overlap.
    const rot = norm360(L.degAngle);
    const turn = rot > 90 && rot < 270 ? 180 - rot : -rot;
    s.push(`<text class="t-deg" x="${svgNum(L.deg[0])}" y="${svgNum(L.deg[1])}" text-anchor="middle" dominant-baseline="central" transform="rotate(${svgNum(turn)} ${svgNum(L.deg[0])} ${svgNum(L.deg[1])})">${escHtml(chartDegSign(L.lon))}</text>`);
  });
  if (o.title) s.push(svgText(cx, 490, "t-title", String(o.title)));
  return `<svg class="sidera-chart" viewBox="0 0 480 500" role="img" aria-label="${escHtml(chartAriaLabel(o, "Circular wheel"))}"><title>${escHtml(chartAriaLabel(o, "Circular wheel"))}</title>${s.join("")}</svg>`;
}

function chartSquareSvg(o, cusps, planets) {
  const x0 = 34, y0 = 32, S = 360, u = S / 4;
  const X = i => x0 + i * u, Y = j => y0 + j * u;
  const s = [];
  s.push(`<rect class="c-ring" x="${x0}" y="${y0}" width="${S}" height="${S}" stroke="currentColor" fill="none"/>`);
  s.push(svgLine(X(2), Y(0), X(4), Y(2), "c-ring"), svgLine(X(4), Y(2), X(2), Y(4), "c-ring"));
  s.push(svgLine(X(2), Y(4), X(0), Y(2), "c-ring"), svgLine(X(0), Y(2), X(2), Y(0), "c-ring"));
  s.push(svgLine(X(0), Y(0), X(4), Y(4), "c-cusp"), svgLine(X(4), Y(0), X(0), Y(4), "c-cusp"));
  const byHouse = {};
  planets.forEach(p => { (byHouse[houseOfLonJS(p.lon, cusps)] = byHouse[houseOfLonJS(p.lon, cusps)] || []).push(p); });
  for (let h = 1; h <= 12; h++) {
    const poly = SVG_SQUARE_REGIONS[h];
    const mx = poly.reduce((a, v) => a + v[0], 0) / poly.length, my = poly.reduce((a, v) => a + v[1], 0) / poly.length;
    const here = (byHouse[h] || []).sort((a, b) => norm360(a.lon - cusps[h - 1]) - norm360(b.lon - cusps[h - 1]));
    // Stellium-safe stacking: crowded compartments switch to a smaller face, then to two columns, so no two
    // labels in a compartment share a line box (rows >= 13 px apart, columns 48 px apart).
    const crowded = here.length > 3;
    const cols = here.length > 5 ? 2 : 1;
    const rows = Math.ceil(here.length / cols);
    const lineH = crowded ? 13 : 17;
    const top = Y(my) - (rows * lineH) / 2;
    s.push(svgText(X(mx), top - 2, "t-house", `${h} · ${chartDegSign(cusps[h - 1])}`));
    here.forEach((p, i) => {
      const col = cols === 1 ? 0 : (i % 2 === 0 ? -1 : 1);
      const row = cols === 1 ? i : Math.floor(i / 2);
      s.push(`<g><title>${escHtml(p.name)} ${escHtml(fmtLon(p.lon))}</title>${svgText(X(mx) + col * 24, top + 12 + row * lineH, crowded ? "t-planet t-planet-sm" : "t-planet", chartGlyph(p.name) + " " + chartDegSign(p.lon))}</g>`);
    });
  }
  s.push(svgText(x0 - 4, Y(2), "t-axis", "ASC", "end"), svgText(X(4) + 4, Y(2), "t-axis", "DSC", "start"));
  s.push(svgText(X(2), y0 - 12, "t-axis", "MC"), svgText(X(2), Y(4) + 13, "t-axis", "IC"));
  const axes = [];
  if (Number.isFinite(o.asc)) axes.push(`ASC ${fmtLon(o.asc)}`);
  if (Number.isFinite(o.mc)) axes.push(`MC ${fmtLon(o.mc)}`);
  if (axes.length) s.push(svgText(X(2), Y(4) + 32, "t-cusp", axes.join("  ·  ")));
  if (o.title) s.push(svgText(X(2), Y(4) + 50, "t-title", String(o.title)));
  return `<svg class="sidera-chart" viewBox="0 0 428 460" role="img" aria-label="${escHtml(chartAriaLabel(o, "Square (Figura Coeli)"))}"><title>${escHtml(chartAriaLabel(o, "Square (Figura Coeli)"))}</title>${s.join("")}</svg>`;
}

function renderChartSvg(o = {}) {
  const cusps = chartCusps(o);
  const planets = chartPlanets(o.planets);
  const style = String(o.style || "wheel").toLowerCase();
  if (style === "square" && cusps) return chartSquareSvg(o, cusps, planets);
  return chartWheelSvg(o, cusps, planets);
}

function chartBoxHtml(o = {}) {
  const cusps = chartCusps(o);
  const wheel = renderChartSvg({ ...o, style: "wheel" });
  const cap = o.caption ? `<p class="chart-caption">${escHtml(o.caption)}</p>` : "";
  if (!cusps) return `<div class="chart-box"><div class="chart-view">${wheel}</div>${cap}</div>`;
  const square = renderChartSvg({ ...o, style: "square" });
  return `<div class="chart-box" data-chart-box>` +
    `<div class="chart-toolbar"><span class="presets-label">Diagram:</span>` +
    `<div class="chart-toggle" role="group" aria-label="Chart style">` +
    `<button type="button" class="active" data-chart-style="wheel" aria-pressed="true">Wheel</button>` +
    `<button type="button" data-chart-style="square" aria-pressed="false">Square</button></div>` +
    (chartAspectPairs(chartPlanets(o.planets)).length
      ? `<button type="button" class="btn ghost" data-chart-aspects aria-pressed="${o.aspects ? "true" : "false"}">Aspect chords</button>` : "") +
    `<button type="button" class="btn ghost" data-download-svg>Download SVG</button></div>` +
    `<div class="chart-view" data-style="wheel">${wheel}</div>` +
    `<div class="chart-view" data-style="square" hidden>${square}</div>${cap}</div>`;
}
