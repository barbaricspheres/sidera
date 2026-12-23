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

/* --- v1.1 TABLE FORENSICS RESIDUAL & SECOND-DIFFERENCE SVG PLOT --- */
const RESID_STANDALONE_CSS =
  ".r-frame{fill:none;stroke:#bbb;stroke-width:.8}.r-zero{fill:none;stroke:#444;stroke-width:1}" +
  ".r-thresh{fill:none;stroke:#999;stroke-width:.7;stroke-dasharray:3 3}" +
  ".r-stem{fill:none;stroke:#555;stroke-width:1.4}.r-stem-out{fill:none;stroke:#8b1e1e;stroke-width:2}" +
  ".r-dot{fill:#1d242b;stroke:none}.r-out-dot{fill:#8b1e1e;stroke:none}" +
  ".r-out-ring{fill:none;stroke:#8b1e1e;stroke-width:1.6}" +
  ".r-d2-line{fill:none;stroke:#555;stroke-width:1.1;stroke-dasharray:3 2}" +
  "text{fill:#1d242b;font-family:monospace}.r-title{font-family:Georgia,serif;font-size:11.5px;font-weight:600}" +
  ".r-meta{font-size:10px;fill:#555}.r-tick{font-size:9.5px;fill:#555}" +
  ".r-out-lbl{font-size:9.5px;font-weight:700;fill:#8b1e1e}";

function _residFmtTick(v) {
  const a = Math.abs(v);
  if (a < 1e-9) return "0′";
  const d = a >= 10 ? 0 : 1;
  return `${v > 0 ? "+" : "−"}${a.toFixed(d)}′`;
}

function renderTableResidualsSvg(report, opts = {}) {
  const rows = (report && Array.isArray(report.rows)) ? report.rows : [];
  if (!rows.length) throw new Error("Cannot render residual plot for an empty table.");
  const W = 640, H = 286, padL = 56, padR = 24, plotW = W - padL - padR;
  const n = rows.length;
  const xOf = i => (n === 1 ? padL + plotW * 0.5 : padL + (i / (n - 1)) * plotW);

  // Panel 1: Model residuals (arcmin)
  const yTop1 = 28, yBot1 = 148, yZero1 = 88, halfH1 = 48;
  const thresh = Number.isFinite(report.outlierThresholdArcmin) ? report.outlierThresholdArcmin : 2.0;
  const maxAbsRes = Math.max(thresh * 1.25, 1.0, ...rows.map(r => Math.abs(Number(r.residualArcmin) || 0)));
  const scaleR = maxAbsRes * 1.15;
  const yRes = v => yZero1 - (v / scaleR) * halfH1;

  // Panel 2: Centered second differences Δ² (arcmin)
  const yTop2 = 178, yBot2 = 248, yZero2 = 213, halfH2 = 28;
  const d2Vals = rows.map(r => (r.d2Arcmin === null || r.d2Arcmin === undefined) ? null : Number(r.d2Arcmin));
  const maxAbsD2 = Math.max(1.0, ...d2Vals.filter(v => v !== null).map(Math.abs));
  const scaleD2 = maxAbsD2 * 1.15;
  const yD2 = v => yZero2 - (v / scaleD2) * halfH2;

  const s = [];
  // Panel 1 header & frame
  const title1 = opts.title || `Model Residuals (′) — † scribal outlier (> ${fnum(thresh, 1)}′)`;
  const meta1 = `${n} rows · ${report.outlierCount || 0} outlier${report.outlierCount === 1 ? "" : "s"} · RMS ${fnum(report.rmsArcmin, 2)}′`;
  s.push(svgText(padL, 14, "r-title", title1, "start"));
  s.push(svgText(W - padR, 14, "r-meta", meta1, "end"));
  s.push(`<rect class="r-frame" x="${padL}" y="${yTop1}" width="${plotW}" height="${yBot1 - yTop1}"/>`);
  s.push(svgLine(padL, yZero1, W - padR, yZero1, "r-zero"));
  if (thresh < scaleR) {
    const ytPos = yRes(thresh), ytNeg = yRes(-thresh);
    s.push(svgLine(padL, ytPos, W - padR, ytPos, "r-thresh"));
    s.push(svgLine(padL, ytNeg, W - padR, ytNeg, "r-thresh"));
  }
  [[yZero1 - halfH1, _residFmtTick(scaleR)], [yZero1, "0′"], [yZero1 + halfH1, _residFmtTick(-scaleR)]].forEach(([yy, lbl]) => {
    s.push(svgText(padL - 7, yy, "r-tick", lbl, "end"));
  });

  // Panel 1 lollipop stems, points, and non-overlapping rubric outlier callouts
  const placedLabels = [];
  rows.forEach((r, i) => {
    const x = xOf(i), rv = Number(r.residualArcmin) || 0, y = yRes(rv);
    const tip = `arg ${Number.isInteger(r.argument) ? r.argument : fnum(r.argument, 2)}: MS ${formatSexagJS(r.text, 2)}, model ${formatSexagJS(r.model, 2)}, residual ${fsgn(rv, 2)}′`;
    s.push(svgLine(x, yZero1, x, y, r.isOutlier ? "r-stem-out" : "r-stem"));
    if (r.isOutlier) {
      s.push(`<g><title>${escHtml(tip)}</title><circle class="r-out-ring" cx="${svgNum(x)}" cy="${svgNum(y)}" r="7.2"/><circle class="r-out-dot" cx="${svgNum(x)}" cy="${svgNum(y)}" r="3.6"/></g>`);
      let lx = Math.max(padL + 28, Math.min(W - padR - 28, x));
      let ly = rv >= 0 ? Math.max(yTop1 + 9, y - 13) : Math.min(yBot1 - 8, y + 14);
      for (const prev of placedLabels) {
        if (Math.abs(lx - prev[0]) < 58 && Math.abs(ly - prev[1]) < 13) {
          ly = rv >= 0 ? Math.min(yZero1 - 12, ly + 13) : Math.max(yZero1 + 12, ly - 13);
        }
      }
      placedLabels.push([lx, ly]);
      s.push(svgText(lx, ly, "r-out-lbl", `† ${fsgn(rv, 1)}′`));
    } else {
      s.push(`<g><title>${escHtml(tip)}</title><circle class="r-dot" cx="${svgNum(x)}" cy="${svgNum(y)}" r="3.1"/></g>`);
    }
  });

  // Panel 2: Second Finite Differences Δ²
  s.push(svgText(padL, 165, "r-title", "Second Finite Difference Δ² (′)", "start"));
  s.push(`<rect class="r-frame" x="${padL}" y="${yTop2}" width="${plotW}" height="${yBot2 - yTop2}"/>`);
  s.push(svgLine(padL, yZero2, W - padR, yZero2, "r-zero"));
  [[yZero2 - halfH2, _residFmtTick(scaleD2)], [yZero2, "0′"], [yZero2 + halfH2, _residFmtTick(-scaleD2)]].forEach(([yy, lbl]) => {
    s.push(svgText(padL - 7, yy, "r-tick", lbl, "end"));
  });
  const d2Pts = [];
  rows.forEach((r, i) => {
    const v = d2Vals[i];
    if (v === null) return;
    const x = xOf(i), y = yD2(v);
    d2Pts.push(`${svgNum(x)},${svgNum(y)}`);
  });
  if (d2Pts.length >= 2) s.push(`<polyline class="r-d2-line" points="${d2Pts.join(" ")}"/>`);
  rows.forEach((r, i) => {
    const v = d2Vals[i];
    if (v === null) return;
    const x = xOf(i), y = yD2(v);
    const spike = r.isOutlier || r.d2Spike;
    const tip = `arg ${Number.isInteger(r.argument) ? r.argument : fnum(r.argument, 2)}: Δ² = ${fsgn(v, 2)}′`;
    s.push(svgLine(x, yZero2, x, y, spike ? "r-stem-out" : "r-stem"));
    if (spike) {
      s.push(`<g><title>${escHtml(tip)}</title><circle class="r-out-ring" cx="${svgNum(x)}" cy="${svgNum(y)}" r="5.6"/><circle class="r-out-dot" cx="${svgNum(x)}" cy="${svgNum(y)}" r="2.8"/></g>`);
    } else {
      s.push(`<g><title>${escHtml(tip)}</title><circle class="r-dot" cx="${svgNum(x)}" cy="${svgNum(y)}" r="2.4"/></g>`);
    }
  });

  // Non-overlapping X-axis argument ticks
  const stride = Math.max(1, Math.ceil(n / 9));
  let lastTickX = -1e9;
  for (let i = 0; i < n; i += stride) {
    const x = xOf(i);
    if (x - lastTickX < 42) continue;
    const a = rows[i].argument;
    const lbl = Math.abs(a - Math.round(a)) < 1e-6 ? String(Math.round(a)) : fnum(a, 1);
    s.push(svgLine(x, yBot2, x, yBot2 + 4, "r-frame"));
    s.push(svgText(x, yBot2 + 14, "r-tick", lbl));
    lastTickX = x;
  }
  if (n > 1) {
    const xLast = xOf(n - 1);
    if (xLast - lastTickX >= 44) {
      const a = rows[n - 1].argument;
      const lbl = Math.abs(a - Math.round(a)) < 1e-6 ? String(Math.round(a)) : fnum(a, 1);
      s.push(svgLine(xLast, yBot2, xLast, yBot2 + 4, "r-frame"));
      s.push(svgText(xLast, yBot2 + 14, "r-tick", lbl));
    }
  }
  s.push(svgText(padL + plotW * 0.5, 278, "r-meta", "Table Argument"));

  const aria = `Residual and second-difference plot for ${report.title || report.modelLabel}: ${n} rows, ${report.outlierCount || 0} flagged outliers`;
  return `<svg class="sidera-resid" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escHtml(aria)}"><title>${escHtml(aria)}</title>${s.join("")}</svg>`;
}

function tableResidualsBoxHtml(report, opts = {}) {
  const svg = renderTableResidualsSvg(report, opts);
  const cap = opts.caption ? `<p class="chart-caption">${escHtml(opts.caption)}</p>` : "";
  return `<div class="chart-box" data-chart-box data-svg-kind="residuals">` +
    `<div class="chart-toolbar"><span class="presets-label">Forensic Plot:</span>` +
    `<button type="button" class="btn ghost" data-download-svg>Download SVG</button></div>` +
    `<div class="chart-view" data-style="residuals">${svg}</div>${cap}</div>`;
}

/* --- v1.2 STEREOGRAPHIC PLANISPHERIC ASTROLABE PLATE & ECLIPTIC RETE SVG --- */
const ASTROLABE_STANDALONE_CSS =
  ".a-limb{fill:none;stroke:#111;stroke-width:1.4}.a-rim{fill:none;stroke:#bbb;stroke-width:.7}" +
  ".a-tropic{fill:none;stroke:#666;stroke-width:.8;stroke-dasharray:4 3}.a-equator{fill:none;stroke:#111;stroke-width:.95}" +
  ".a-horizon{fill:none;stroke:#7f2b2b;stroke-width:1.45}.a-alm{fill:none;stroke:#666;stroke-width:.65}" +
  ".a-az{fill:none;stroke:#bbb;stroke-width:.65}.a-hour{fill:none;stroke:#777;stroke-width:.7;stroke-dasharray:2 2}" +
  ".a-ecliptic{fill:none;stroke:#7f2b2b;stroke-width:1.5;stroke-dasharray:6 2.5}.a-axis{fill:none;stroke:#bbb;stroke-width:.75}" +
  ".a-pole{fill:#111;stroke:none}.a-zenith{fill:#7f2b2b;stroke:none}" +
  "text{fill:#111;font-family:monospace}.a-card{font-size:9px;font-weight:600}.a-lbl{font-size:7.5px;fill:#555}" +
  ".a-title{font-family:Georgia,serif;font-size:9.5px;font-style:italic}";

function renderAstrolabePlateSvg(latDeg, obliquityDeg = 23.5, opts = {}) {
  const lat = Number(latDeg), eps = Number(obliquityDeg);
  if (!Number.isFinite(lat) || lat <= 0 || lat >= 90 - eps) {
    throw new Error(`Astrolabe tympan requires 0° < φ < ${fnum(90 - eps, 1)}° N (got ${latDeg}).`);
  }
  if (!Number.isFinite(eps) || eps <= 0 || eps >= 45) {
    throw new Error(`Obliquity ε must lie in (0°, 45°), got ${obliquityDeg}.`);
  }
  const W = 320, H = 320, cx = 160, cy = 160;
  const rCapTarget = 114.0, rRim = 122.0;
  const rEq = rCapTarget / Math.tan(rad(90.0 + eps) / 2.0);
  const par = astrolabeParallelRadiiJS(rEq, eps);
  const ecl = astrolabeEclipticCircleJS(rEq, eps);
  const hor = astrolabeAlmucantarCircleJS(0.0, lat, rEq);
  const yZenith = rEq * Math.tan(rad(90.0 - lat) / 2.0);
  const toSvg = (x, y) => [cx + x, cy - y];
  const uid = String(opts.idPrefix || `ast-${Math.round(lat * 100)}-${Math.round(eps * 100)}`).replace(/[^a-zA-Z0-9_-]/g, "");
  const clipPlate = `${uid}-plate`, clipSky = `${uid}-sky`;

  const s = [];
  const defs = [`<clipPath id="${clipPlate}"><circle cx="${cx}" cy="${cy}" r="${svgNum(par.r_capricorn)}"/></clipPath>`];
  if (!hor.is_line && Number.isFinite(hor.radius)) {
    defs.push(`<clipPath id="${clipSky}"><circle cx="${svgNum(cx)}" cy="${svgNum(cy - hor.center_y)}" r="${svgNum(hor.radius)}"/></clipPath>`);
  }
  s.push(`<defs>${defs.join("")}</defs>`);

  // Outer degree rim & 24 hourly ticks (15° spacing)
  s.push(`<circle class="a-rim" cx="${cx}" cy="${cy}" r="${svgNum(rRim)}"/>`);
  for (let k = 0; k < 24; k++) {
    const a = k * 15;
    const [x1, y1] = svgPolar(cx, cy, par.r_capricorn, a);
    const [x2, y2] = svgPolar(cx, cy, rRim, a);
    s.push(svgLine(x1, y1, x2, y2, "a-rim"));
  }

  // Meridian & East-West axes
  s.push(svgLine(cx, cy - par.r_capricorn, cx, cy + par.r_capricorn, "a-axis"));
  s.push(svgLine(cx - par.r_capricorn, cy, cx + par.r_capricorn, cy, "a-axis"));

  // Clipped interior tympan geometry
  const inner = [];
  // Azimuths every 30° above the horizon (passing through zenith)
  if (!hor.is_line) {
    const azGroup = [];
    for (const azDeg of [30, 60, 90, 120, 150]) {
      const az = astrolabeAzimuthCircleJS(azDeg, lat, rEq);
      if (!az.is_line && Number.isFinite(az.radius) && az.radius < 20000) {
        const [ax, ay] = toSvg(az.center_x, az.center_y);
        azGroup.push(`<circle class="a-az" cx="${svgNum(ax)}" cy="${svgNum(ay)}" r="${svgNum(az.radius)}"/>`);
      }
    }
    inner.push(`<g clip-path="url(#${clipSky})">${azGroup.join("")}</g>`);
  }

  // Almucantars every 10° (10°..80°)
  for (let alt = 10; alt <= 80; alt += 10) {
    const alm = astrolabeAlmucantarCircleJS(alt, lat, rEq);
    if (!alm.is_line && Number.isFinite(alm.radius)) {
      const [mx, my] = toSvg(0, alm.center_y);
      inner.push(`<circle class="a-alm" cx="${svgNum(mx)}" cy="${svgNum(my)}" r="${svgNum(alm.radius)}"/>`);
    }
  }

  // Horizon (alt = 0°)
  if (!hor.is_line && Number.isFinite(hor.radius)) {
    const [hx, hy] = toSvg(0, hor.center_y);
    inner.push(`<circle class="a-horizon" cx="${svgNum(hx)}" cy="${svgNum(hy)}" r="${svgNum(hor.radius)}"/>`);
  }

  // 12 nocturnal Unequal (Seasonal) Hour curves below the horizon (hour 1..11 from Cancer to Capricorn)
  for (let h = 1; h <= 11; h++) {
    const u = astrolabeUnequalHourCircleJS(h, lat, rEq, eps);
    const [xCap, yCap] = toSvg(u.p_capricorn[0], u.p_capricorn[1]);
    const [xEq, yEq] = toSvg(u.p_equator[0], u.p_equator[1]);
    const [xCan, yCan] = toSvg(u.p_cancer[0], u.p_cancer[1]);
    if (u.is_line || !Number.isFinite(u.radius) || u.radius > 15000) {
      inner.push(svgLine(xCap, yCap, xCan, yCan, "a-hour"));
    } else {
      // Orientation of triangle (Cap -> Eq -> Can) in SVG coords determines SVG arc sweep flag (0 or 1)
      const cross = (xEq - xCap) * (yCan - yCap) - (yEq - yCap) * (xCan - xCap);
      const sweep = cross < 0 ? 1 : 0;
      inner.push(`<path class="a-hour" d="M ${svgNum(xCap)} ${svgNum(yCap)} A ${svgNum(u.radius)} ${svgNum(u.radius)} 0 0 ${sweep} ${svgNum(xCan)} ${svgNum(yCan)}"/>`);
    }
  }

  s.push(`<g clip-path="url(#${clipPlate})">${inner.join("")}</g>`);

  // Parallels: Tropic of Capricorn limb, Equator, Tropic of Cancer
  s.push(`<circle class="a-limb" cx="${cx}" cy="${cy}" r="${svgNum(par.r_capricorn)}"/>`);
  s.push(`<circle class="a-equator" cx="${cx}" cy="${cy}" r="${svgNum(par.r_equator)}"/>`);
  s.push(`<circle class="a-tropic" cx="${cx}" cy="${cy}" r="${svgNum(par.r_cancer)}"/>`);

  // Eccentric Ecliptic Rete circle (with 12 sign ticks)
  const [ex, ey] = toSvg(0, ecl.center_y);
  s.push(`<circle class="a-ecliptic" cx="${svgNum(ex)}" cy="${svgNum(ey)}" r="${svgNum(ecl.radius)}"/>`);
  for (let k = 0; k < 12; k++) {
    const lon = k * 30.0;
    const dec = deg(Math.asin(Math.sin(rad(eps)) * Math.sin(rad(lon))));
    const ra = deg(Math.atan2(Math.cos(rad(eps)) * Math.sin(rad(lon)), Math.cos(rad(lon))));
    const r = rEq * Math.tan(rad(90.0 - dec) / 2.0);
    // Planisphaerium §1 orientation (lst=270°): 0° Aries at East (-x), 90° Cancer at North (-y), 270° Capricorn at South (+y)
    const [tx, ty] = toSvg(-r * Math.cos(rad(ra)), -r * Math.sin(rad(ra)));
    const vx = tx - ex, vy = ty - ey, vl = Math.hypot(vx, vy) || 1;
    s.push(svgLine(tx - 2.5 * vx / vl, ty - 2.5 * vy / vl, tx + 2.5 * vx / vl, ty + 2.5 * vy / vl, "a-ecliptic"));
  }

  // Pole & Zenith dots
  const [zx, zy] = toSvg(0, yZenith);
  s.push(`<circle class="a-pole" cx="${cx}" cy="${cy}" r="2.1"/>`);
  s.push(`<circle class="a-zenith" cx="${svgNum(zx)}" cy="${svgNum(zy)}" r="2.4"/>`);

  // Non-overlapping text labels (hard spatial collision guard)
  const placed = [];
  const addText = (x, y, cls, txt, anchor = "middle", minDx = 26, minDy = 12) => {
    for (const [px, py] of placed) {
      if (Math.abs(x - px) < minDx && Math.abs(y - py) < minDy) return false;
    }
    placed.push([x, y]);
    s.push(svgText(x, y, cls, txt, anchor));
    return true;
  };
  const title = opts.title || `Planispheric Tympan · φ = ${fnum(lat, 2)}° N · ε = ${fnum(eps, 2)}°`;
  addText(cx, 11, "a-title", title, "middle", 0, 0);
  addText(cx, 26, "a-card", "S (MC)", "middle", 0, 0);
  addText(cx, 294, "a-card", "N (IC)", "middle", 0, 0);
  addText(22, cy, "a-card", "E", "middle", 0, 0);
  addText(298, cy, "a-card", "W", "middle", 0, 0);
  addText(cx, 310, "a-lbl", "Capricorn · Equator · Cancer · Almucantars 10° · Nocturnal Hours", "middle", 0, 0);

  // Interior zenith, altitude and nocturnal hour labels (guarded against collisions)
  addText(zx + 10, zy, "a-lbl", "Z", "start", 22, 12);
  const alm30 = astrolabeAlmucantarCircleJS(30, lat, rEq);
  if (!alm30.is_line) {
    const [, y30s] = toSvg(0, alm30.center_y + alm30.radius);
    if (y30s > 40 && y30s < cy + par.r_capricorn - 14) addText(cx + 12, y30s, "a-lbl", "30°", "start", 24, 12);
  }
  const alm60 = astrolabeAlmucantarCircleJS(60, lat, rEq);
  if (!alm60.is_line) {
    const [, y60s] = toSvg(0, alm60.center_y + alm60.radius);
    if (y60s > 40 && y60s < cy + par.r_capricorn - 14) addText(cx + 12, y60s, "a-lbl", "60°", "start", 24, 12);
  }
  const h6 = astrolabeUnequalHourCircleJS(6, lat, rEq, eps);
  const [h6x, h6y] = toSvg(0, 0.5 * (h6.p_equator[1] + h6.p_capricorn[1]));
  addText(h6x + 12, h6y, "a-lbl", "VI", "start", 24, 12);

  const aria = `Stereographic planispheric astrolabe plate for latitude ${fnum(lat, 2)}° N, obliquity ${fnum(eps, 2)}°`;
  return `<svg class="sidera-astrolabe" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escHtml(aria)}"><title>${escHtml(aria)}</title>${s.join("")}</svg>`;
}

function astrolabeBoxHtml(latDeg, obliquityDeg = 23.5, opts = {}) {
  const svg = renderAstrolabePlateSvg(latDeg, obliquityDeg, opts);
  const cap = opts.caption ? `<p class="chart-caption">${escHtml(opts.caption)}</p>` : "";
  return `<div class="chart-box" data-chart-box data-svg-kind="astrolabe">` +
    `<div class="chart-toolbar"><span class="presets-label">Astrolabe Plate (<em>Tympan &amp; Rete</em>):</span>` +
    `<button type="button" class="btn ghost" data-download-svg>Download SVG</button></div>` +
    `<div class="chart-view" data-style="astrolabe">${svg}</div>${cap}</div>`;
}

/* --- v1.3 GALILEO 1610 SIDEREUS NUNCIUS WOODCUT SVG (MEDICEAN STARS) --- */
const MEDICEAN_STANDALONE_CSS =
  ".m-frame{fill:none;stroke:#111;stroke-width:1.1}.m-rule{fill:none;stroke:#bbb;stroke-width:.75}" +
  ".m-axis{fill:none;stroke:#ccc;stroke-width:.7;stroke-dasharray:2 3}.m-jup{fill:#fff;stroke:#111;stroke-width:1.6}" +
  ".m-jup-band{fill:none;stroke:#666;stroke-width:.6}.m-star{fill:none;stroke:#111;stroke-width:1.15;stroke-linecap:round}" +
  ".m-star-core{fill:#111;stroke:none}.m-transit{fill:#fff;stroke:#8b1e1e;stroke-width:1.25}" +
  ".m-occ{fill:none;stroke:#777;stroke-width:1;stroke-dasharray:2 1.5}.m-lead{fill:none;stroke:#777;stroke-width:.55}" +
  ".m-scale{fill:none;stroke:#444;stroke-width:.9}text{fill:#111;font-family:Georgia,serif}" +
  ".m-title{font-size:12px;font-weight:600;font-style:italic}.m-hdr{font-size:9px;font-family:monospace;fill:#555}" +
  ".m-card{font-size:9.5px;font-style:italic;fill:#111}.m-date{font-size:9px;font-family:monospace;fill:#111}" +
  ".m-meta{font-size:8px;font-family:monospace;fill:#555}.m-lbl{font-size:8.5px;font-family:monospace;font-weight:600;fill:#111}" +
  ".m-lbl-ev{font-size:8.5px;font-family:monospace;font-weight:600;fill:#8b1e1e}";

function _mediceanStarGlyph(cx, cy, r = 4.6, cls = "m-star") {
  const dx = r * Math.cos(Math.PI / 3), dy = r * Math.sin(Math.PI / 3);
  return `<line class="${cls}" x1="${svgNum(cx - r)}" y1="${svgNum(cy)}" x2="${svgNum(cx + r)}" y2="${svgNum(cy)}"/>` +
    `<line class="${cls}" x1="${svgNum(cx - dx)}" y1="${svgNum(cy - dy)}" x2="${svgNum(cx + dx)}" y2="${svgNum(cy + dy)}"/>` +
    `<line class="${cls}" x1="${svgNum(cx - dx)}" y1="${svgNum(cy + dy)}" x2="${svgNum(cx + dx)}" y2="${svgNum(cy - dy)}"/>` +
    `<circle class="m-star-core" cx="${svgNum(cx)}" cy="${svgNum(cy)}" r="1.15"/>`;
}

function _mediceanSpaceRowX(items, minGap, xMin, xMax) {
  if (!items.length) return [];
  const xs = items.map(it => Math.max(xMin, Math.min(xMax, it.x)));
  for (let pass = 0; pass < 6; pass++) {
    for (let i = 1; i < xs.length; i++) {
      if (xs[i] - xs[i - 1] < minGap) {
        const mid = 0.5 * (xs[i - 1] + xs[i]);
        xs[i - 1] = mid - 0.5 * minGap;
        xs[i] = mid + 0.5 * minGap;
      }
    }
    if (xs[0] < xMin) {
      const sh = xMin - xs[0];
      for (let i = 0; i < xs.length; i++) xs[i] += sh;
    }
    if (xs[xs.length - 1] > xMax) {
      const sh = xs[xs.length - 1] - xMax;
      for (let i = 0; i < xs.length; i++) xs[i] -= sh;
    }
    for (let i = xs.length - 2; i >= 0; i--) {
      if (xs[i + 1] - xs[i] < minGap) xs[i] = xs[i + 1] - minGap;
    }
  }
  return xs;
}

function renderMediceanMoonsSvg(jdOrRows, opts = {}) {
  let rawList;
  if (jdOrRows === "padua1610" || jdOrRows === null || jdOrRows === undefined) {
    rawList = SIDEREUS_NUNCIUS_1610_LOG_JS;
  } else if (typeof jdOrRows === "number") {
    rawList = [{ jd_ut: jdOrRows, label: opts.label || null, folio: opts.folio || "" }];
  } else if (Array.isArray(jdOrRows)) {
    rawList = jdOrRows;
  } else if (typeof jdOrRows === "object" && Array.isArray(jdOrRows.moons)) {
    rawList = [{ jd_ut: jdOrRows.jd_ut, config: jdOrRows, label: opts.label || null, folio: opts.folio || "" }];
  } else {
    throw new Error("renderMediceanMoonsSvg expects a JD number, configuration object, or array of rows.");
  }
  if (!rawList.length) throw new Error("Cannot render Medicean moons woodcut for an empty row list.");

  const rows = rawList.map(item => {
    if (typeof item === "number") {
      const cfg = mediceanMoonsElongationsJS(item);
      const cal = jdToCal(item, "gregorian");
      const hh = `${String(Math.floor(cal.hour)).padStart(2, "0")}h`;
      return { cfg, label: `${cal.year}-${String(cal.month).padStart(2, "0")}-${String(cal.day).padStart(2, "0")} ${hh}`, meta: `1 R_J = ${fnum(cfg.arcsec_per_rj, 1)}″` };
    }
    const cfg = (item && item.config && Array.isArray(item.config.moons))
      ? item.config
      : (item && Array.isArray(item.moons) ? item : mediceanMoonsElongationsJS(item.jd_ut ?? item.jd));
    let lbl = item.label || (item.date_iso ? String(item.date_iso).replace("T", " ").slice(0, 13) + "h" : null);
    if (!lbl) {
      const cal = jdToCal(cfg.jd_ut, "gregorian");
      lbl = `${cal.year}-${String(cal.month).padStart(2, "0")}-${String(cal.day).padStart(2, "0")} ${String(Math.floor(cal.hour)).padStart(2, "0")}h`;
    }
    const meta = item.folio
      ? `${item.folio}${item.galileo_east_count !== undefined ? ` · ${item.galileo_east_count}E ${item.galileo_west_count}W` : ""}`
      : (item.meta || `1 R_J = ${fnum(cfg.arcsec_per_rj, 1)}″`);
    return { cfg, label: String(lbl).slice(0, 18), meta: String(meta).slice(0, 22) };
  });

  const W = 640, headerH = 44, rowH = 54, footerH = 42;
  const H = headerH + rows.length * rowH + footerH;
  const xLeft = 176, xRight = 592, cxJup = 384, halfSpan = 208;
  const maxRJ = Math.max(27.5, Number(opts.maxRj) || 28.0);
  const pxPerRJ = halfSpan / maxRJ;
  const xOfRj = rj => cxJup + Math.max(-maxRJ, Math.min(maxRJ, rj)) * pxPerRJ;

  const s = [];
  const title = opts.title || (rows.length > 1
    ? "Sidereus Nuncius (Venice, 1610) — Medicean Stars Woodcut Stack"
    : `Medicean Stars of Jupiter — ${rows[0].label} UT`);
  s.push(svgText(W / 2, 15, "m-title", title, "middle"));
  s.push(svgText(20, 34, "m-hdr", "Date (UT) / Folio", "start"));
  s.push(svgText(xLeft + 10, 34, "m-hdr", "← Ori. (East)", "start"));
  s.push(svgText(cxJup, 34, "m-hdr", "O Jupiter", "middle"));
  s.push(svgText(xRight - 10, 34, "m-hdr", "Occ. (West) →", "end"));
  s.push(`<rect class="m-frame" x="12" y="${headerH}" width="${W - 24}" height="${rows.length * rowH}"/>`);
  s.push(svgLine(cxJup, headerH, cxJup, headerH + rows.length * rowH, "m-axis"));

  rows.forEach((row, idx) => {
    const yTop = headerH + idx * rowH;
    const yMid = yTop + rowH / 2;
    if (idx > 0) s.push(svgLine(12, yTop, W - 12, yTop, "m-rule"));
    s.push(svgLine(xLeft, yMid, xRight, yMid, "m-axis"));
    s.push(svgText(20, yMid - 7, "m-date", row.label, "start"));
    s.push(svgText(20, yMid + 8, "m-meta", row.meta, "start"));
    s.push(svgText(166, yMid, "m-card", "Ori.", "end"));
    s.push(svgText(602, yMid, "m-card", "Occ.", "start"));

    // Central Jupiter woodcut disk "O"
    s.push(`<g><title>Jupiter O (diam ${fnum(row.cfg.jupiter_apparent_diameter_arcsec, 1)}″, Δ ${fnum(row.cfg.jupiter_earth_distance_au, 3)} AU)</title>` +
      `<ellipse class="m-jup" cx="${cxJup}" cy="${svgNum(yMid)}" rx="6.2" ry="5.8"/>` +
      `<line class="m-jup-band" x1="${svgNum(cxJup - 5.2)}" y1="${svgNum(yMid - 1.8)}" x2="${svgNum(cxJup + 5.2)}" y2="${svgNum(yMid - 1.8)}"/>` +
      `<line class="m-jup-band" x1="${svgNum(cxJup - 5.2)}" y1="${svgNum(yMid + 1.8)}" x2="${svgNum(cxJup + 5.2)}" y2="${svgNum(yMid + 1.8)}"/></g>`);

    // Sort moons left-to-right; draw exact asterisk glyphs & split labels across top/bottom tiers for 0 overlap
    const sortedMoons = [...row.cfg.moons].sort((a, b) => a.x_rj - b.x_rj);
    const topTier = [], botTier = [];
    sortedMoons.forEach(m => {
      const mx = xOfRj(m.x_rj);
      const ev = m.in_transit ? " (transit)" : (m.in_occultation ? " (occulted)" : "");
      const tip = `${m.roman_numeral} ${m.name}: ${fsgn(m.x_rj, 2)} R_J (${fsgn(m.elongation_arcmin, 2)}′ ${m.side})${ev}`;
      if (m.in_transit) {
        s.push(`<g><title>${escHtml(tip)}</title><circle class="m-transit" cx="${svgNum(mx)}" cy="${svgNum(yMid)}" r="3.4"/></g>`);
      } else if (m.in_occultation) {
        s.push(`<g><title>${escHtml(tip)}</title><circle class="m-occ" cx="${svgNum(mx)}" cy="${svgNum(yMid)}" r="3.4"/></g>`);
      } else {
        s.push(`<g><title>${escHtml(tip)}</title>${_mediceanStarGlyph(mx, yMid, 4.6, "m-star")}</g>`);
      }
      const lbl = m.roman_numeral + (m.in_transit ? "t" : (m.in_occultation ? "o" : ""));
      const cls = (m.in_transit || m.in_occultation) ? "m-lbl-ev" : "m-lbl";
      const lastTop = topTier.length ? topTier[topTier.length - 1] : null;
      const lastBot = botTier.length ? botTier[botTier.length - 1] : null;
      const entry = { m, x: mx, lbl, cls };
      if (!lastTop || (mx - lastTop.x >= 26)) {
        topTier.push(entry);
      } else if (!lastBot || (mx - lastBot.x >= 26)) {
        botTier.push(entry);
      } else if (topTier.length <= botTier.length) {
        topTier.push(entry);
      } else {
        botTier.push(entry);
      }
    });

    const topXs = _mediceanSpaceRowX(topTier, 26, xLeft + 8, xRight - 8);
    const botXs = _mediceanSpaceRowX(botTier, 26, xLeft + 8, xRight - 8);
    topTier.forEach((it, k) => {
      const lx = topXs[k], ly = yMid - 14;
      if (Math.abs(lx - it.x) > 3.5) s.push(svgLine(it.x, yMid - 5.2, lx, ly + 4.5, "m-lead"));
      s.push(svgText(lx, ly, it.cls, it.lbl, "middle"));
    });
    botTier.forEach((it, k) => {
      const lx = botXs[k], ly = yMid + 14;
      if (Math.abs(lx - it.x) > 3.5) s.push(svgLine(it.x, yMid + 5.2, lx, ly - 4.5, "m-lead"));
      s.push(svgText(lx, ly, it.cls, it.lbl, "middle"));
    });
  });

  // Scale bar & arcminute legend
  const yScale = headerH + rows.length * rowH + 10;
  const refCfg = rows[0].cfg;
  s.push(svgLine(xOfRj(-20), yScale, xOfRj(20), yScale, "m-scale"));
  [-20, -10, 0, 10, 20].forEach(rj => {
    const tx = xOfRj(rj);
    s.push(svgLine(tx, yScale - 3, tx, yScale + 3, "m-scale"));
    const tLbl = rj === 0 ? "0" : `${rj > 0 ? "+" : "−"}${Math.abs(rj)} R_J`;
    s.push(svgText(tx, yScale + 12, "m-meta", tLbl, "middle"));
  });
  const footNote = `I Io · II Europa · III Ganymede · IV Callisto · Scale 1 R_J ≈ ${fnum(refCfg.arcsec_per_rj, 1)}″ (${fnum(refCfg.arcmin_per_rj, 2)}′) · Laplace λ₁−3λ₂+2λ₃ = ${fnum(refCfg.laplace_mean_angle_deg, 2)}°`;
  s.push(svgText(W / 2, yScale + 26, "m-meta", footNote, "middle"));

  const aria = `Galileo 1610 Sidereus Nuncius style Medicean stars woodcut diagram (${rows.length} observation${rows.length === 1 ? "" : "s"})`;
  return `<svg class="sidera-medicean" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escHtml(aria)}"><title>${escHtml(aria)}</title>${s.join("")}</svg>`;
}

function mediceanMoonsBoxHtml(jdOrRows, opts = {}) {
  const svg = renderMediceanMoonsSvg(jdOrRows, opts);
  const cap = opts.caption ? `<p class="chart-caption">${escHtml(opts.caption)}</p>` : "";
  return `<div class="chart-box" data-chart-box data-svg-kind="medicean">` +
    `<div class="chart-toolbar"><span class="presets-label"><em>Sidereus Nuncius</em> (1610) Woodcut:</span>` +
    `<button type="button" class="btn ghost" data-download-svg>Download SVG</button></div>` +
    `<div class="chart-view" data-style="medicean">${svg}</div>${cap}</div>`;
}
