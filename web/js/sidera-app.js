/* Sidera web workbench — sidera-app.js
 * Instrument handlers (DOM read/write through escHtml), URL query router, tradition lenses,
 * focused single-instrument mode, Copy Footnote / Copy LaTeX, chart view toggles.
 * Everything above the TAB SWITCHING marker is callable under a minimal DOM mock (tests);
 * everything below wires real DOM events and runs at load.
 */
function badgeClass(cls) { return cls === "rasm" ? "rasm" : cls === "cursive" ? "cursive" : "tens"; }

/* --- TAB 1 HANDLERS --- */
let LAST_CHAIN_MD = "";
function loadChainPreset(key) {
  const p = CHAIN_PRESETS[key];
  document.getElementById("chain-input").value = p.text;
  document.getElementById("chain-lat").value = p.lat;
  document.getElementById("chain-model").value = p.model;
  document.getElementById("chain-eps").value = p.eps;
  runChainAudit();
}

function runChainAudit() {
  const out = document.getElementById("chain-out");
  try {
    const lines = document.getElementById("chain-input").value.split(/\n+/).map(s=>s.trim()).filter(Boolean);
    const entries = lines.map(l => {
      const idx = l.indexOf("=");
      if (idx < 0) throw new Error(`Expected YEAR = Ascendant in "${l}"`);
      const yr = parseStrictInt(l.slice(0, idx), "Year");
      return [yr, parseLon(l.slice(idx+1).trim())];
    }).sort((a,b) => a[0]-b[0]);
    if (entries.length < 2) throw new Error("Enter at least 2 rows.");
    for (let i=0; i<entries.length-1; i++) {
      if (entries[i+1][0] <= entries[i][0]) throw new Error(`Years must be strictly increasing (duplicate year ${entries[i][0]}).`);
    }
    const lat = parseStrictFloat(document.getElementById("chain-lat").value, "Latitude φ", -90, 90, false, false);
    const yrLen = parseStrictFloat(document.getElementById("chain-model").value, "Year length", 360, 370);
    const eps = parseStrictFloat(document.getElementById("chain-eps").value, "Obliquity ε", 0, 90, false, false);
    const expEx = (yrLen - 365.0) * 360.0;
    const oas = entries.map(([,lon]) => oaOf(lon, lat, eps));

    let rowsHtml = "";
    const mdLines = [`| Span | Ascendants | Measured OA/yr | Expected | Residual |`, `|---|---|---:|---:|---:|`];
    const steps = [];
    for (let i=0; i<entries.length-1; i++) {
      const dt = entries[i+1][0] - entries[i][0];
      const raw = norm360(oas[i+1] - oas[i]);
      const turns = Math.round((dt*expEx - raw)/360);
      const unwrapped = raw + 360*turns;
      const perYr = unwrapped / dt;
      const res = perYr - expEx;
      steps.push({y0:entries[i][0], y1:entries[i+1][0], dt, perYr, res});
      const spanS = `${entries[i][0]} → ${entries[i+1][0]} (${dt}y)`;
      const ascS = `${fmtLon(entries[i][1])} → ${fmtLon(entries[i+1][1])}`;
      rowsHtml += `<tr><td class="mono">${spanS}</td><td class="mono">${ascS}</td><td class="mono">${perYr.toFixed(2)}°/yr</td><td class="mono">${expEx.toFixed(2)}°/yr</td><td class="mono">${res>=0?'+':''}${res.toFixed(2)}°</td></tr>`;
      mdLines.push(`| ${spanS} | ${ascS} | ${perYr.toFixed(2)}° | ${expEx.toFixed(2)}° | ${res>=0?'+':''}${res.toFixed(2)}° |`);
    }
    const totDt = entries[entries.length-1][0] - entries[0][0];
    const totRaw = norm360(oas[oas.length-1] - oas[0]);
    const totTurns = Math.round((totDt*expEx - totRaw)/360);
    const endPerYr = (totRaw + 360*totTurns) / totDt;
    const endRes = endPerYr - expEx;

    let projHtml = "";
    for (let i=1; i<entries.length; i++) {
      const n = entries[i][0] - entries[0][0];
      const predAsc = ascFromOa(norm360(oas[0] + n*expEx), lat, eps);
      const diff = signedDiff(predAsc, entries[i][1]);
      projHtml += `<tr><td class="mono">${entries[0][0]} → ${entries[i][0]} (n=${n})</td><td class="mono">${fmtLon(entries[i][1])}</td><td class="mono">${fmtLon(predAsc)}</td><td class="mono">${diff>=0?'+':''}${diff.toFixed(2)}°</td></tr>`;
    }

    const emends = [];
    for (let i=1; i<entries.length-1; i++) {
      if (Math.abs(steps[i-1].res) < 5 && Math.abs(steps[i].res) < 5) continue;
      const [ym, am] = entries[i];
      const base = Math.floor(am/30)*30, degIn = am - base, dInt = Math.floor(degIn), frac = degIn - dInt;
      for (const nb of abjadNeighbors(dInt, 29)) {
        const candAsc = norm360(base + nb.cand + frac);
        const candOa = oaOf(candAsc, lat, eps);
        const dtL = ym - entries[i-1][0], dtR = entries[i+1][0] - ym;
        const rL = norm360(candOa - oas[i-1]), pL = (rL + 360*Math.round((dtL*expEx-rL)/360))/dtL;
        const rR = norm360(oas[i+1] - candOa), pR = (rR + 360*Math.round((dtR*expEx-rR)/360))/dtR;
        const maxE = Math.max(Math.abs(pL-expEx), Math.abs(pR-expEx));
        const oldMax = Math.max(Math.abs(steps[i-1].res), Math.abs(steps[i].res));
        if (maxE < oldMax - 3 && maxE <= 8.5) emends.push({ym, am, candAsc, nb, old:[steps[i-1].perYr, steps[i].perYr], nw:[pL, pR], maxE});
      }
    }
    emends.sort((a,b)=>a.maxE-b.maxE);
    if (emends.length) {
      const e = emends[0];
      mdLines.push(`\n*Emendation (${e.ym}):* ${fmtLon(e.am)} (${e.nb.origAr}) → ${fmtLon(e.candAsc)} (${e.nb.candAr}) [${e.nb.cls}] yields ${e.nw[0].toFixed(2)}° / ${e.nw[1].toFixed(2)}° OA/yr.`);
    }
    LAST_CHAIN_MD = `**Excess-of-Revolution Chain at φ=${lat.toFixed(2)}°N (ε=${eps.toFixed(2)}°, End-to-end=${endPerYr.toFixed(2)}°/yr):**\n\n` + mdLines.join("\n");

    let emHtml = "";
    if (emends.length) {
      emHtml = `<h3>Detected Paleographic Emendations (Anti-Correlated Pairwise Anomaly)</h3>` +
        emends.slice(0,3).map(e => `<div class="callout ok"><strong>Year ${e.ym}:</strong> <code>${fmtLon(e.am)}</code> (<span class="ar">${escHtml(e.nb.origAr)}</span>) → <code>${fmtLon(e.candAsc)}</code> (<span class="ar">${escHtml(e.nb.candAr)}</span>) <span class="badge ${badgeClass(e.nb.cls)}">${escHtml(e.nb.cls)}</span><br>Pairwise OA jumps improve from <code>${e.old[0].toFixed(2)}° / ${e.old[1].toFixed(2)}°</code> to <strong><code>${e.nw[0].toFixed(2)}° / ${e.nw[1].toFixed(2)}°</code></strong> (vs. expected ${expEx.toFixed(2)}°/yr).<br><span class="note">${escHtml(e.nb.reason)}</span></div>`).join("");
    }

    const maxStepRes = Math.max(...steps.map(s => Math.abs(s.res)));
    const chainFootnote = `${FOOTNOTE_TAG}, annual-revolution chain: ${entries.length} Ascendants for ${entries[0][0]}–${entries[entries.length-1][0]} (${entries.map(e => `${e[0]} ${fmtLon(e[1])}`).join("; ")}) tested at φ = ${latLabel(lat)}, ε = ${fnum(eps, 2)}°, year length ${fnum(yrLen, 7)} d (expected ${fnum(expEx, 2)}° of oblique ascension per year); end-to-end mean ${fnum(endPerYr, 2)}°/yr, residual ${fsgn(endRes, 2)}°/yr; largest pairwise residual ${fnum(maxStepRes, 2)}°/yr${emends.length ? `; best single-numeral emendation at ${emends[0].ym}: ${fmtLon(emends[0].am)} → ${fmtLon(emends[0].candAsc)} (${emends[0].nb.cls}), pairwise rates ${fnum(emends[0].nw[0], 2)}° and ${fnum(emends[0].nw[1], 2)}°` : ""}.`;
    out.innerHTML = `
      <div class="callout ${Math.abs(endRes)<=3.5?'ok':''}">
        <strong>End-to-End Multi-Year Mean (${entries[0][0]} → ${entries[entries.length-1][0]}):</strong>
        <code>${endPerYr.toFixed(2)}°/yr</code> vs. expected <code>${expEx.toFixed(2)}°/yr</code> (residual <code>${endRes>=0?'+':''}${endRes.toFixed(2)}°/yr</code>).
      </div>
      <h3>Pairwise Consecutive Steps</h3>
      <div class="table-wrap"><table><thead><tr><th>Span</th><th>Ascendants</th><th>Measured OA/yr</th><th>Expected</th><th>Residual</th></tr></thead><tbody>${rowsHtml}</tbody></table></div>
      ${emHtml}
      <h3>Direct Forward Projections from Root (${entries[0][0]})</h3>
      <div class="table-wrap"><table><thead><tr><th>Span</th><th>Stated Ascendant</th><th>Predicted Ascendant</th><th>Pred − Stated</th></tr></thead><tbody>${projHtml}</tbody></table></div>${footnoteHtml(chainFootnote)}`;
  } catch (e) {
    LAST_CHAIN_MD = "";
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

/* --- TAB 2 HANDLERS --- */
function runGeomSolver() {
  const out = document.getElementById("geom-out");
  try {
    const asc = parseLon(document.getElementById("geom-asc").value);
    const mc = parseLon(document.getElementById("geom-mc").value);
    const eps = parseStrictFloat(document.getElementById("geom-eps").value, "Obliquity ε", 0, 90, false, false);
    const sol = solveLat(asc, mc, eps);
    let html = `<div class="callout ${sol.feasible?'ok':''}"><strong>ASC:</strong> <code>${fmtLon(asc)}</code> · <strong>MC:</strong> <code>${fmtLon(mc)}</code> · <strong>RAMC:</strong> <code>${sol.ramc.toFixed(2)}°</code><br>${escHtml(sol.note)}</div>`;
    if (sol.feasible && sol.lat !== null) {
      const near = CLIMES.map(([n,p])=>[n, p, Math.abs(p-sol.lat)]).sort((a,b)=>a[2]-b[2]).slice(0,5);
      html += `<h3>Nearest Ptolemaic Climes &amp; Historical Centers</h3><div class="table-wrap"><table><thead><tr><th>Place / Clime</th><th>Latitude</th><th>|Δφ|</th></tr></thead><tbody>` +
        near.map(([n,p,d])=>`<tr><td>${escHtml(n)}</td><td class="mono">${p.toFixed(2)}° N</td><td class="mono">${d.toFixed(2)}°</td></tr>`).join("") + `</tbody></table></div>`;
    }
    const unusual = !sol.feasible || (sol.lat !== null && (sol.lat < 15 || sol.lat > 52));
    if (unusual) {
      const base = Math.floor(asc/30)*30, degIn = asc-base, dInt = Math.floor(degIn), frac = degIn-dInt;
      const cands = [];
      for (const nb of abjadNeighbors(dInt, 29)) {
        const cAsc = norm360(base + nb.cand + frac);
        const cSol = solveLat(cAsc, mc, eps);
        if (cSol.feasible && cSol.lat !== null && cSol.lat >= 15 && cSol.lat <= 45) cands.push({nb, cAsc, cSol});
      }
      if (cands.length) {
        html += `<h3>Single-Step Paleographic ASC Candidates Yielding Classical Climes (15°–45° N)</h3><div class="table-wrap"><table><thead><tr><th>Emended ASC</th><th>Abjad</th><th>Class</th><th>Implied φ</th><th>Basis</th></tr></thead><tbody>` +
          cands.slice(0,6).map(c=>`<tr><td class="mono">${fmtLon(c.cAsc)}</td><td class="ar">${escHtml(c.nb.origAr)} → ${escHtml(c.nb.candAr)}</td><td><span class="badge ${badgeClass(c.nb.cls)}">${escHtml(c.nb.cls)}</span></td><td class="mono">${c.cSol.lat.toFixed(2)}° N</td><td>${escHtml(c.nb.reason)}</td></tr>`).join("") + `</tbody></table></div>`;
      }
    }
    if (sol.feasible && sol.lat !== null) {
      html += chartBoxHtml({
        asc, mc, planets: [],
        title: `φ ${latLabel(sol.lat)} · ε ${fnum(eps, 2)}°`,
        caption: "Whole-sign houses from the Ascendant; the Ascendant–Descendant axis is solid and the Meridian axis dashed, each at its computed longitude.",
      });
    }
    const nearest = sol.feasible && sol.lat !== null ? CLIMES.map(([n, p]) => [n, p, Math.abs(p - sol.lat)]).sort((a, b) => a[2] - b[2])[0] : null;
    let backErr = null;
    if (sol.feasible && sol.lat !== null) backErr = Math.abs(signedDiff(ascFromRamc(sol.ramc, sol.lat, eps), asc)) * 3600;
    html += footnoteHtml(`${FOOTNOTE_TAG}, latitude from Ascendant and Midheaven: ASC ${fmtLon(asc)}, MC ${fmtLon(mc)}, ε = ${fnum(eps, 2)}°, RAMC = ${fnum(sol.ramc, 2)}°; ` +
      (sol.feasible && sol.lat !== null
        ? `implied φ = ${latLabel(sol.lat)} from OA(ASC) = RAMC + 90°, back-substitution residual ${fnum(backErr, 3)}″ in ecliptic longitude; nearest listed clime or city ${nearest[0]} (${fnum(nearest[1], 2)}° N, difference ${fnum(nearest[2], 2)}°).`
        : `no admissible latitude: ${sol.note}`));
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function runHourCheck() {
  const out = document.getElementById("hr-out");
  try {
    const h = parseStrictFloat(document.getElementById("hr-val").value, "Hours from sunrise", -24, 48);
    const eps = parseStrictFloat(document.getElementById("hr-eps").value, "Obliquity ε", 0, 90, false, false);
    const ramc = norm360((h - 6) * 15);
    const mc = mcFromRamc(ramc, eps);
    const rows = [
      ["Equator (0.0°)", 0.0],
      ["Mecca (21.42° N)", 21.42],
      ["Ujjain (23.18° N)", 23.18],
      ["Baghdad (33.31° N)", 33.31],
      ["4th Clime (36.00° N)", 36.00]
    ].map(([n,p]) => `<tr><td>${escHtml(n)}</td><td class="mono">${fmtLon(ascFromRamc(ramc, p, eps))}</td><td class="mono">${fmtLon(mc)}</td></tr>`).join("");
    out.innerHTML = `<div class="table-wrap"><table><thead><tr><th>Latitude</th><th>Rising Degree (ASC)</th><th>Midheaven (MC)</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(`${FOOTNOTE_TAG}, stated equinox hour: ${fnum(h, 2)} equal hours from sunrise with the Sun at 0° Aries (RAMC = ${fnum(ramc, 2)}°, ε = ${fnum(eps, 2)}°) gives MC ${fmtLon(mc)} and Ascendants of ${[0.0, 21.42, 23.18, 33.31, 36.0].map(p => `${fmtLon(ascFromRamc(ramc, p, eps))} at ${fnum(p, 2)}° N`).join(", ")}.`);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

/* --- TAB 3 HANDLERS --- */
function runAbjad(overrideVal) {
  const out = document.getElementById("abjad-out");
  try {
    if (overrideVal !== undefined) document.getElementById("abjad-val").value = overrideVal;
    const maxVal = parseStrictInt(document.getElementById("abjad-max").value, "Range upper bound", 1, 59);
    const val = parseStrictInt(document.getElementById("abjad-val").value, "Abjad value", 0, maxVal);
    const [ar, tr] = toAbjad(val);
    const nbs = abjadNeighbors(val, maxVal);
    document.querySelectorAll(".abjad-cell").forEach(el => el.classList.toggle("selected", parseInt(el.dataset.v,10) === val));
    const rows = nbs.map(n => `<tr><td class="mono">${n.cand}</td><td class="ar">${escHtml(n.candAr)}</td><td><span class="badge ${badgeClass(n.cls)}">${escHtml(n.cls)}</span></td><td>${escHtml(n.reason)}</td></tr>`).join("");
    out.innerHTML = `
      <div class="callout ok"><strong>${val}</strong> = <span class="ar ar-lg">${escHtml(ar)}</span> <code>(${escHtml(tr)})</code> · ${nbs.length} attested single-step neighbor(s) in 0–${maxVal}.</div>
      <div class="table-wrap"><table><thead><tr><th>Candidate</th><th>Abjad</th><th>Class</th><th>Paleographic Basis</th></tr></thead><tbody>${rows || '<tr><td colspan="4">None in selected range.</td></tr>'}</tbody></table></div>` +
      footnoteHtml(`${FOOTNOTE_TAG}, Arabic abjad scribal-slip table: the numeral ${val} (${tr}) in a 0–${maxVal} field has ${nbs.length} attested single-step neighbour${nbs.length === 1 ? "" : "s"}${nbs.length ? ` (${nbs.slice(0, 6).map(n => `${n.cand} [${n.cls}]`).join(", ")}${nbs.length > 6 ? ", …" : ""})` : ""}; classes follow rasm (shared undotted skeleton), cursive table-hand and tens or verbal shifts.`);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function buildAbjadGrid() {
  const g = document.getElementById("abjad-grid");
  let html = "";
  for (let i=0; i<=59; i++) {
    const [ar] = toAbjad(i);
    html += `<div class="abjad-cell" data-v="${i}"><div class="ar">${ar}</div><div class="num">${i}</div></div>`;
  }
  g.innerHTML = html;
  g.querySelectorAll(".abjad-cell").forEach(el => el.addEventListener("click", () => runAbjad(parseInt(el.dataset.v, 10))));
}

function renderConjTable() {
  const mode = document.getElementById("conj-filter").value;
  const dis = CONJ_DATA.filter(r => !r.same);
  document.getElementById("conj-summary").innerHTML = `<div class="callout ok"><strong>122 rows verified:</strong> <code>${122-dis.length}/122</code> signs agree; all <code>${dis.length}</code> disagreements are triplicity shifts where the 1901 linear series lags Meeus Table 31.A by <code>−0.61° to −0.95°</code> (<code>−8.8 to −11.4 days</code>).</div>`;
  let rows = CONJ_DATA;
  if (mode === "disagree") rows = dis;
  else if (mode === "shifts") rows = CONJ_DATA.filter(r => r.isShiftM || !r.same);
  else if (mode === "modern") rows = CONJ_DATA.filter(r => r.calM.year >= 1780 && r.calM.year <= 2060);
  const tr = rows.map(r => `<tr${!r.same ? ' class="row-highlight"' : ''}>
    <td class="mono">#${r.k}</td>
    <td class="mono">${r.calLin.str}</td>
    <td class="mono">${fmtLon(r.lonLin)}</td>
    <td class="mono">${r.calM.str}</td>
    <td class="mono">${fmtLon(r.lonM)}</td>
    <td class="mono">${r.dDays.toFixed(1)} d</td>
    <td class="mono">${r.dDeg.toFixed(2)}°</td>
    <td>${!r.same ? '<span class="badge rasm">SHIFT DIFF</span>' : (r.isShiftM ? '<span class="badge ok">Shift ('+r.tripM+')</span>' : '—')}</td>
  </tr>`).join("");
  document.getElementById("conj-table-wrap").innerHTML = `<div class="table-wrap"><table><thead><tr><th>Row</th><th>Linear (App. A) Date</th><th>Linear Pos.</th><th>Meeus 31.A Date</th><th>Meeus Pos.</th><th>Δ Days</th><th>Δ Deg</th><th>Status</th></tr></thead><tbody>${tr}</tbody></table></div>` +
    footnoteHtml(`${FOOTNOTE_TAG}, Saturn–Jupiter conjunction table: 122 mean conjunctions compared row by row between the constant-rate linear series (7253.4511 d, 242.9754° per conjunction) and Meeus Table 31.A (mean equinox of date); ${122 - dis.length} of 122 signs agree and ${dis.length} differ at triplicity shifts (linear series lags by −0.61° to −0.95°, about −8.8 to −11.4 days); showing ${rows.length} row${rows.length === 1 ? "" : "s"} under the “${mode}” filter.`);
}

function exportConjCSV() {
  const header = "row,linear_jd,linear_date,linear_lon_deg,linear_sign,meeus_jd,meeus_date,meeus_lon_deg,meeus_sign,delta_days,delta_deg,sign_agrees\n";
  const body = CONJ_DATA.map(r => [r.k, r.jdLin.toFixed(3), r.calLin.str, r.lonLin.toFixed(4), SIGNS[r.sL], r.jdM.toFixed(3), r.calM.str, r.lonM.toFixed(4), SIGNS[r.sM], r.dDays.toFixed(2), r.dDeg.toFixed(4), r.same].join(",")).join("\n");
  const blob = new Blob([header+body], {type:"text/csv"});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "sidera_conjunctions_122_comparison.csv"; a.click();
}

function runProfCalc() {
  const out = document.getElementById("pr-out");
  try {
    const y0 = parseStrictInt(document.getElementById("pr-y0").value, "Base Year (Y₀)");
    const y1 = parseStrictInt(document.getElementById("pr-y1").value, "Target Year (Y)");
    const baseLon = parseLon(document.getElementById("pr-lon").value);
    const qRoot = parseLon(document.getElementById("pr-qisma").value);
    const dt = y1 - y0;
    const s0 = Math.floor(baseLon / 30);
    const signInc = SIGNS[((s0 + dt) % 12 + 12) % 12];
    const signExc = SIGNS[((s0 + dt - 1) % 12 + 12) % 12];
    const qInc = norm360(qRoot + dt), qExc = norm360(qRoot + dt - 1);
    out.innerHTML = `<div class="table-wrap"><table><thead><tr><th>Convention</th><th>Count</th><th>Profected Sign (from ${SIGNS[s0]})</th><th>1°/yr Qisma (from ${fmtLon(qRoot)})</th></tr></thead><tbody>
      <tr><td><strong>Y − Y₀</strong> (Mūsā / Dykes: root year = sign 1)</td><td class="mono">${dt}</td><td class="mono"><strong>${signInc}</strong></td><td class="mono">${fmtLon(qInc)} (start of ${ordinal(Math.floor(qInc%30)+1)} portion)</td></tr>
      <tr><td><strong>Y − Y₀ − 1</strong> (BRD VIII.2 truncated sign count)</td><td class="mono">${dt-1}</td><td class="mono"><strong>${signExc}</strong></td><td class="mono">${fmtLon(qExc)} (start of ${ordinal(Math.floor(qExc%30)+1)} portion)</td></tr>
    </tbody></table></div>` +
      footnoteHtml(`${FOOTNOTE_TAG}, profection and qisma counting: base year ${y0}, target year ${y1} (Δ = ${dt} years) from ${fmtLon(baseLon)}; counting the root year as sign 1 (Y − Y₀) gives ${signInc}, the truncated count (Y − Y₀ − 1) gives ${signExc}; the 1°/year qisma from ${fmtLon(qRoot)} reaches ${fmtLon(qInc)} or ${fmtLon(qExc)} respectively.`);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function readAlmagestDateJd() {
  const y = parseStrictInt(document.getElementById("alm-year").value, "Year");
  const m = parseStrictInt(document.getElementById("alm-month").value, "Month", 1, 12);
  const d = parseStrictInt(document.getElementById("alm-day").value, "Day", 1, 31);
  const rawH = String(document.getElementById("alm-hour").value ?? "").trim();
  const h = rawH === "" ? 0.0 : parseStrictFloat(rawH, "Hour UT", 0, 24, true, false);
  const cal = document.getElementById("alm-cal").value;
  validateCalendarDate(y, m, d, cal);
  return { y, m, d, h, cal, jd: eraToJd(cal, y, m, d, h) };
}

function runAlmagestCalc() {
  const out = document.getElementById("alm-out");
  try {
    const { jd } = readAlmagestDateJd();
    const alm = almagestAllPlanets(jd);
    const nab = jdToVagueEra(jd, JD_NABONASSAR_NOON - 0.5, "Nabonassar", EGYPTIAN_MONTHS);
    const phi = jdToVagueEra(jd, JD_PHILIP_NOON - 0.5, "Philip", EGYPTIAN_MONTHS);
    const alex = jdToAlexandrian(jd);
    const yz = jdToVagueEra(jd, JD_YAZDIJIRD_MIDNIGHT, "Yazdijird", PERSIAN_MONTHS);
    let html = `<div class="callout ok"><strong>JD UT:</strong> <code>${jd.toFixed(4)}</code> · <strong>${escHtml(nab)}</strong> · <strong>${escHtml(phi)}</strong> · <strong>${escHtml(alex)}</strong> · <strong>${escHtml(yz)}</strong></div>`;
    html += `<div class="table-wrap"><table><thead><tr><th>Body</th><th>Almagest True Lon.</th><th>Mean Lon.</th><th>Eq. Center</th><th>Eq. Anomaly</th><th>Egyptian Bound</th><th>Ptolemaic Bound</th><th>Chaldean Bound</th></tr></thead><tbody>`;
    for (const b of ["Sun","Moon","Mercury","Venus","Mars","Jupiter","Saturn"]) {
      const p = alm[b];
      html += `<tr><td><strong>${b}</strong></td><td class="mono"><strong>${fmtLon(p.lon)}</strong></td><td class="mono">${fmtLon(p.meanLon)}</td><td class="mono">${p.eqCtr>=0?"+":""}${p.eqCtr.toFixed(2)}°</td><td class="mono">${p.eqAnom>=0?"+":""}${p.eqAnom.toFixed(2)}°</td><td>${boundLordJS(p.lon,"egyptian")}</td><td>${boundLordJS(p.lon,"ptolemaic")}</td><td>${boundLordJS(p.lon,"chaldean")}</td></tr>`;
    }
    html += `</tbody></table></div>`;
    html += footnoteHtml(`${FOOTNOTE_TAG}, Almagest planetary positions at JD ${fnum(jd, 4)} UT (${nab}; ${phi}; ${alex}; ${yz}): ` +
      ["Sun","Moon","Mercury","Venus","Mars","Jupiter","Saturn"].map(b => `${b} ${fmtLon(alm[b].lon)}`).join(", ") +
      `, computed from the geometrical models of Almagest III–XI (Toomer 1984) with Ptolemy's epoch constants, mean motions and eccentricities; bounds after the Egyptian, Ptolemaic and Chaldean tables.`);
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function runHoroscopeAuditJS() {
  const out = document.getElementById("ha-out");
  const customWrap = document.getElementById("ha-custom-wrap");
  try {
    const key = document.getElementById("ha-preset").value;
    if (customWrap) customWrap.style.display = key === "custom" ? "block" : "none";
    if (key === "custom") {
      const { jd } = readAlmagestDateJd();
      const alm = almagestAllPlanets(jd);
      const script = document.getElementById("ha-custom-script").value || "greek";
      const lines = document.getElementById("ha-custom-input").value.split(/\n+/).map(s => s.trim()).filter(Boolean);
      if (!lines.length) throw new Error("Enter at least one Planet = Longitude row.");
      const canonMap = { sun:"Sun", moon:"Moon", mercury:"Mercury", venus:"Venus", mars:"Mars", jupiter:"Jupiter", saturn:"Saturn" };
      const parsed = lines.map(l => {
        const idx = l.indexOf("=");
        if (idx < 0) throw new Error(`Expected Planet = Longitude in "${l}"`);
        const rawName = l.slice(0, idx).trim();
        if (!rawName) throw new Error(`Missing planet name in "${l}"`);
        const lon = parseLon(l.slice(idx + 1).trim());
        const canon = canonMap[rawName.toLowerCase()] || null;
        return { rawName, canon, lon };
      });
      const matchedDiffs = parsed.filter(r => r.canon).map(r => signedDiff(r.lon, alm[r.canon].lon));
      const medShift = circularMedianDeg(matchedDiffs);
      const rmsAlm = matchedDiffs.length ? Math.sqrt(matchedDiffs.reduce((s, d) => s + d*d, 0) / matchedDiffs.length) : 0;
      let geomLine = "";
      const ascRaw = document.getElementById("ha-custom-asc").value.trim();
      const mcRaw = document.getElementById("ha-custom-mc").value.trim();
      if (ascRaw && mcRaw) {
        const sol = solveLat(parseLon(ascRaw), parseLon(mcRaw), 23.855556);
        if (sol.feasible && sol.lat !== null) {
          geomLine = ` · <strong>Implied φ:</strong> <code>${Math.abs(sol.lat).toFixed(2)}° ${sol.lat>=0?"N":"S"}</code> (RAMC ${sol.ramc.toFixed(1)}°)`;
        } else {
          geomLine = ` · <strong>Angles:</strong> ${escHtml(sol.note)}`;
        }
      }
      let html = `<div class="callout ok"><strong>Custom Manuscript Audit (Almagest Reference · JD ${jd.toFixed(4)})</strong><br>Median (Text − Almagest): <strong>${medShift>=0?"+":""}${medShift.toFixed(2)}°</strong> · RMS vs Almagest: <code>${rmsAlm.toFixed(2)}°</code>${geomLine}</div>`;
      html += `<div class="table-wrap"><table><thead><tr><th>Body</th><th>Manuscript</th><th>Almagest (AD 150)</th><th>Δ Almagest</th><th>Eg. Bound</th><th>Pt. Bound</th><th>Paleographic Check (${escHtml(script)})</th></tr></thead><tbody>`;
      for (const row of parsed) {
        let almStr = "—", dStr = "—", fixStr = "—";
        if (row.canon) {
          const refLon = alm[row.canon].lon;
          almStr = fmtLon(refLon);
          const dAlm = signedDiff(row.lon, refLon);
          const dSh = signedDiff(row.lon, norm360(refLon + medShift));
          dStr = `${dAlm>=0?"+":""}${dAlm.toFixed(2)}°`;
          if (Math.abs(dSh) >= 3.0) {
            const sIdx = Math.floor(row.lon / 30), degIn = Math.floor(row.lon - 30*sIdx), frac = (row.lon - 30*sIdx) - degIn;
            const hits = palNeighborsByScript(degIn, script, 29)
              .map(n => ({ n, nr: signedDiff(norm360(30*sIdx + n.cand + frac), norm360(refLon + medShift)) }))
              .filter(x => Math.abs(x.nr) < Math.min(Math.abs(dSh) - 1.5, 2.5))
              .sort((a,b) => Math.abs(a.nr) - Math.abs(b.nr));
            if (hits.length) {
              const h = hits[0];
              fixStr = `<span class="badge rasm">${escHtml(h.n.origG)} (${h.n.orig}°) → ${escHtml(h.n.candG)} (${h.n.cand}°)</span> <span class="mono">${h.nr>=0?"+":""}${h.nr.toFixed(1)}°</span>`;
            } else {
              fixStr = `<span class="badge cursive">outlier (${dSh>=0?"+":""}${dSh.toFixed(1)}°)</span>`;
            }
          }
        }
        html += `<tr><td><strong>${escHtml(row.rawName)}</strong></td><td class="mono">${fmtLon(row.lon)}</td><td class="mono">${almStr}</td><td class="mono">${dStr}</td><td>${boundLordJS(row.lon,"egyptian")}</td><td>${boundLordJS(row.lon,"ptolemaic")}</td><td>${fixStr}</td></tr>`;
      }
      html += `</tbody></table></div>`;
      const cAsc = ascRaw ? parseLon(ascRaw) : null;
      const cMc = mcRaw ? parseLon(mcRaw) : null;
      html += chartBoxHtml({
        asc: cAsc, mc: cMc, planets: parsed.map(r => ({ name: r.canon || r.rawName, lon: r.lon })),
        title: "Custom manuscript chart",
        caption: cAsc !== null ? "Manuscript longitudes on a whole-sign frame from the stated Ascendant." : "Manuscript longitudes; no Ascendant was given, so Aries 0° is placed at the left.",
      });
      html += footnoteHtml(`${FOOTNOTE_TAG}, custom manuscript horoscope audit at JD ${fnum(jd, 4)} UT against the Almagest models: ${parsed.length} longitude${parsed.length === 1 ? "" : "s"} (${parsed.map(r => `${r.rawName} ${fmtLon(r.lon)}`).join("; ")}); median text − Almagest ${fsgn(medShift, 2)}°, RMS ${fnum(rmsAlm, 2)}° over ${matchedDiffs.length} matched bod${matchedDiffs.length === 1 ? "y" : "ies"}${cAsc !== null ? `; Ascendant ${fmtLon(cAsc)}` : ""}${cMc !== null ? `; Midheaven ${fmtLon(cMc)}` : ""}; numeral script ${script}.`);
      out.innerHTML = html;
      return;
    }

    const p = HOROSCOPE_PRESETS[key];
    if (!p) throw new Error(`Unknown preset "${key}".`);
    const alm = almagestAllPlanets(p.jd);
    const bodies = ["Sun","Moon","Mercury","Venus","Mars","Jupiter","Saturn"];
    const diffs = bodies.map(b => signedDiff(p.text[b], p.sky[b]));
    const medShift = circularMedianDeg(diffs);
    const rmsSky = Math.sqrt(bodies.reduce((s,b) => s + Math.pow(signedDiff(p.text[b], p.sky[b]), 2), 0) / bodies.length);
    const rmsShift = Math.sqrt(bodies.reduce((s,b) => s + Math.pow(signedDiff(p.text[b], norm360(p.sky[b] + medShift)), 2), 0) / bodies.length);
    let geomLine = "";
    if (p.asc && p.mc) {
      const sol = solveLat(parseLon(p.asc), parseLon(p.mc), p.eps);
      if (sol.feasible && sol.lat !== null) {
        geomLine = ` · <strong>Implied φ:</strong> <code>${Math.abs(sol.lat).toFixed(2)}° ${sol.lat>=0?"N":"S"}</code> (RAMC ${sol.ramc.toFixed(1)}°)`;
      }
    }
    let html = `<div class="callout ok"><strong>${escHtml(p.label)}</strong><br>Median (Text − Modern Sky): <strong>${medShift>=0?"+":""}${medShift.toFixed(2)}°</strong> · RMS vs Sky: <code>${rmsSky.toFixed(2)}°</code> → After Sidereal Shift: <code>${rmsShift.toFixed(2)}°</code>${geomLine}</div>`;
    html += `<div class="table-wrap"><table><thead><tr><th>Body</th><th>Manuscript</th><th>Modern Sky</th><th>Almagest (AD 150)</th><th>Δ Sky</th><th>Δ After Shift</th><th>Eg. Bound</th><th>Paleographic Check (${escHtml(p.script)})</th></tr></thead><tbody>`;
    for (const b of bodies) {
      const dSky = signedDiff(p.text[b], p.sky[b]);
      const dSh = signedDiff(p.text[b], norm360(p.sky[b] + medShift));
      let fixStr = "—";
      if (Math.abs(dSh) >= 3.0) {
        const sIdx = Math.floor(p.text[b] / 30), degIn = Math.floor(p.text[b] - 30*sIdx), frac = (p.text[b] - 30*sIdx) - degIn;
        const nbs = palNeighborsByScript(degIn, p.script, 29);
        const hits = nbs.map(n => ({ n, nr: signedDiff(norm360(30*sIdx + n.cand + frac), norm360(p.sky[b] + medShift)) }))
          .filter(x => Math.abs(x.nr) < Math.min(Math.abs(dSh) - 1.5, 2.5))
          .sort((a,b) => Math.abs(a.nr) - Math.abs(b.nr));
        if (hits.length) {
          const h = hits[0];
          fixStr = `<span class="badge rasm">${escHtml(h.n.origG)} (${h.n.orig}°) → ${escHtml(h.n.candG)} (${h.n.cand}°)</span> <span class="mono">${h.nr>=0?"+":""}${h.nr.toFixed(1)}°</span>`;
        } else {
          fixStr = `<span class="badge cursive">outlier (${dSh>=0?"+":""}${dSh.toFixed(1)}°)</span>`;
        }
      }
      html += `<tr><td><strong>${b}</strong></td><td class="mono">${fmtLon(p.text[b])}</td><td class="mono">${fmtLon(p.sky[b])}</td><td class="mono">${fmtLon(alm[b].lon)}</td><td class="mono">${dSky>=0?"+":""}${dSky.toFixed(2)}°</td><td class="mono">${dSh>=0?"+":""}${dSh.toFixed(2)}°</td><td>${boundLordJS(p.text[b],"egyptian")}</td><td>${fixStr}</td></tr>`;
    }
    html += `</tbody></table></div>`;
    const pAsc = p.asc ? parseLon(p.asc) : null;
    const pMc = p.mc ? parseLon(p.mc) : null;
    html += chartBoxHtml({
      asc: pAsc, mc: pMc, planets: bodies.map(b => ({ name: b, lon: p.text[b] })),
      title: p.label,
      caption: pAsc !== null ? "Manuscript longitudes on a whole-sign frame from the stated Ascendant." : "Manuscript longitudes; the source states no Ascendant, so Aries 0° is placed at the left.",
    });
    html += footnoteHtml(`${FOOTNOTE_TAG}, horoscope audit of ${p.label} at JD ${fnum(p.jd, 4)} UT: median text − modern sky ${fsgn(medShift, 2)}°, RMS against the sky ${fnum(rmsSky, 2)}° falling to ${fnum(rmsShift, 2)}° after the median shift; numeral script ${p.script}${p.asc && p.mc ? `; stated Ascendant ${p.asc} and Midheaven ${p.mc}` + (geomLine ? `, implied latitude ${(() => { const s2 = solveLat(parseLon(p.asc), parseLon(p.mc), p.eps); return s2.feasible && s2.lat !== null ? latLabel(s2.lat) + ` at ε = ${fnum(p.eps, 4)}°` : "not determined"; })()}` : "") : ""}. Sky positions are precomputed modern ephemeris values; Almagest positions follow Toomer 1984.`);
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function runPalExplorer() {
  const out = document.getElementById("pal-out");
  try {
    const sc = document.getElementById("pal-script").value;
    const mx = parseStrictInt(document.getElementById("pal-max").value, "Range upper bound", 1, 59);
    const v = parseStrictInt(document.getElementById("pal-val").value, "Numeral value", 0, mx);
    const nbs = sc === "greek" ? greekNeighborsJS(v, mx) : latinNeighborsJS(v, mx);
    const g = sc === "greek" ? greekEncode(v) : romanEncode(v);
    let html = `<div class="callout ok"><strong>${v}</strong> (${escHtml(sc)}) = <strong class="pal-lg">${escHtml(g)}</strong> · ${nbs.length} attested scribal neighbors in 0–${mx}</div>`;
    html += `<div class="table-wrap"><table><thead><tr><th>Class</th><th>Candidate</th><th>Glyph</th><th>Mechanism</th></tr></thead><tbody>`;
    if (nbs.length) {
      for (const n of nbs) {
        const bcls = (n.cls === "majuscule_papyrus" || n.cls === "inversion") ? "rasm" : ((n.cls === "byzantine_minuscule" || n.cls === "minim_stroke") ? "cursive" : "tens");
        html += `<tr><td><span class="badge ${bcls}">${escHtml(n.cls)}</span></td><td class="mono">${n.cand}</td><td class="mono"><strong>${escHtml(n.candG)}</strong></td><td>${escHtml(n.mech)}</td></tr>`;
      }
    } else {
      html += `<tr><td colspan="4">None in selected range.</td></tr>`;
    }
    html += `</tbody></table></div>`;
    html += footnoteHtml(`${FOOTNOTE_TAG}, ${sc === "greek" ? "Greek Milesian" : "medieval Latin Roman"} numeral-slip table: the value ${v} (${g}) in a 0–${mx} field has ${nbs.length} attested scribal neighbour${nbs.length === 1 ? "" : "s"}${nbs.length ? ` (${nbs.slice(0, 6).map(n => `${n.cand} ${n.candG} [${n.cls}]`).join(", ")}${nbs.length > 6 ? ", …" : ""})` : ""}; classes follow attested papyrus, minuscule and minim confusions.`);
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function latLabel(lat) {
  return Number.isFinite(lat) ? `${Math.abs(lat).toFixed(2)}° ${lat >= 0 ? "N" : "S"}` : "n/a";
}

const FOOTNOTE_TAG = "Sidera v1.3.0 (offline browser workbench)";

function footnoteHtml(text, extraActions = "", latexAttr = "") {
  return `<div class="footnote-box"><div class="footnote-label">Scholarly footnote</div>` +
    `<div class="footnote-text">${escHtml(text)}</div>` +
    `<div class="footnote-actions"><button type="button" class="btn ghost" data-copy-footnote>Copy Footnote</button>` +
    `<button type="button" class="btn ghost" data-copy-latex${latexAttr} title="Copy the result tables as LaTeX (booktabs) together with the scholarly footnote">Copy LaTeX</button>` +
    `${extraActions}<span class="copy-feedback" role="status" aria-live="polite"></span></div></div>`;
}

function matchHousePreset(ramc, lat, eps, system) {
  for (const [key, p] of Object.entries(HOUSE_PRESETS_JS)) {
    if (p.system === system && Math.abs(parseSexagOrNum(p.ramc) - ramc) < 1e-9 && Math.abs(p.lat - lat) < 1e-9 && Math.abs(p.eps - eps) < 1e-9) return { key, preset: p };
  }
  return null;
}
function houseCuspsTableRows(hc, matched) {
  let rows = "";
  const printedParsed = matched && matched.preset.printed ? Object.fromEntries(Object.entries(matched.preset.printed).map(([h, v]) => [h, parseLon(v)])) : null;
  for (let h = 1; h <= 12; h++) {
    const pole = hc.poles[h];
    let printedCell = "", resCell = "";
    if (printedParsed) {
      if (printedParsed[h] !== undefined) {
        const r = signedDiff(printedParsed[h], hc.cusps[h - 1]) * 60;
        printedCell = `<td class="mono">${escHtml(fmtLon(printedParsed[h]))}</td>`;
        resCell = `<td class="mono">${fsgn(r, 1)}′</td>`;
      } else { printedCell = `<td class="mono">—</td>`; resCell = `<td class="mono">—</td>`; }
    }
    rows += `<tr><td class="mono">${h}</td><td class="mono"><strong>${escHtml(fmtLon(hc.cusps[h - 1]))}</strong></td><td class="mono">${fnum(hc.cusps[h - 1], 4)}°</td><td class="mono">${pole === undefined ? "—" : fnum(pole, 2) + "°"}</td>${printedCell}${resCell}</tr>`;
  }
  return { rows, hasPrinted: !!printedParsed };
}

function houseFootnoteText(hc, matched) {
  const bits = [];
  bits.push(`${FOOTNOTE_TAG}, houses: ${HOUSE_SYSTEM_LABELS_JS[hc.system]}; φ = ${latLabel(hc.lat)}, RAMC = ${fnum(hc.ramc, 4)}° (${formatSexagJS(hc.ramc, 1)}), ε = ${fnum(hc.eps, 4)}°`);
  bits.push(`ASC ${fmtLon(hc.asc)}, MC ${fmtLon(hc.mc)}`);
  bits.push(`cusps 1–12: ${hc.cusps.map(c => fmtLon(c)).join("; ")}`);
  const pk = Object.keys(hc.poles).map(Number).sort((a, b) => a - b).filter(k => [2, 3, 11, 12].includes(k));
  if (pk.length && hc.system !== "whole_sign" && hc.system !== "equal" && hc.system !== "porphyry" && hc.system !== "alcabitius") {
    bits.push(`house poles ${pk.map(k => `H${k} ${fnum(hc.poles[k], 2)}°`).join(", ")}`);
  }
  if (matched && matched.preset.printed) {
    const maxRes = Math.max(...Object.entries(matched.preset.printed).map(([h, v]) => Math.abs(signedDiff(parseLon(v), hc.cusps[Number(h) - 1]) * 60)));
    bits.push(`reproducing ${matched.preset.label}; maximum residual against the printed cusps ${fnum(maxRes, 1)}′`);
  } else if (matched) {
    bits.push(`reproducing ${matched.preset.label}`);
  }
  return bits.join("; ") + ". Spherical trigonometry in double precision; browser and Python results agree to better than 1e-7°.";
}

function runHousesCompute() {
  const out = document.getElementById("houses-out");
  try {
    const ramc = parseAngleLoose(document.getElementById("houses-ramc").value, "RAMC");
    const lat = parseStrictFloat(document.getElementById("houses-lat").value, "Latitude φ", -89.9, 89.9);
    const eps = parseStrictFloat(document.getElementById("houses-eps").value, "Obliquity ε", 0.1, 45.0);
    const system = document.getElementById("houses-system").value;
    const hc = computeHousesJS(ramc, lat, eps, system);
    const matched = matchHousePreset(norm360(ramc), lat, eps, system);
    const { rows, hasPrinted } = houseCuspsTableRows(hc, matched);
    let compareRows = "";
    for (const sys of HOUSE_SYSTEMS_JS) {
      try {
        const h2 = computeHousesJS(ramc, lat, eps, sys);
        compareRows += `<tr${sys === system ? ' class="row-highlight"' : ""}><td>${escHtml(HOUSE_SYSTEM_LABELS_JS[sys])}</td>${[10, 11, 12, 1, 2, 3].map(h => `<td class="mono">${escHtml(fmtLon(h2.cusps[h - 1]))}</td>`).join("")}</tr>`;
      } catch (e) {
        compareRows += `<tr><td>${escHtml(HOUSE_SYSTEM_LABELS_JS[sys])}</td><td colspan="6">Not defined at this latitude.</td></tr>`;
      }
    }
    const note = matched ? `<div class="callout ok"><strong>${escHtml(matched.preset.label)}</strong><br>${escHtml(matched.preset.note)}</div>` : "";
    const chart = chartBoxHtml({
      asc: hc.asc, mc: hc.mc, cusps: hc.cusps, planets: [],
      title: `${HOUSE_SYSTEM_LABELS_JS[system]} · φ ${latLabel(lat)}`,
      caption: `${HOUSE_SYSTEM_LABELS_JS[system]}; RAMC ${fnum(hc.ramc, 2)}°, ε ${fnum(eps, 2)}°.`,
    });
    out.innerHTML = `${note}<div class="callout ok"><strong>ASC:</strong> <code>${escHtml(fmtLon(hc.asc))}</code> · <strong>MC:</strong> <code>${escHtml(fmtLon(hc.mc))}</code> · <strong>RAMC:</strong> <code>${fnum(hc.ramc, 4)}°</code> · <strong>System:</strong> ${escHtml(HOUSE_SYSTEM_LABELS_JS[system])}</div>` +
      chart +
      `<div class="table-wrap"><table><thead><tr><th>House</th><th>Cusp</th><th>Decimal</th><th>Pole φₚ</th>${hasPrinted ? "<th>Printed</th><th>Printed − computed</th>" : ""}</tr></thead><tbody>${rows}</tbody></table></div>` +
      `<h3>All Eight Systems Compared (Cusps 10, 11, 12, 1, 2, 3)</h3><div class="table-wrap"><table><thead><tr><th>System</th><th>10</th><th>11</th><th>12</th><th>1</th><th>2</th><th>3</th></tr></thead><tbody>${compareRows}</tbody></table></div>` +
      footnoteHtml(houseFootnoteText(hc, matched));
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function loadHousePreset(key) {
  const p = HOUSE_PRESETS_JS[key];
  if (!p) return;
  document.getElementById("houses-ramc").value = p.ramc;
  document.getElementById("houses-lat").value = p.lat;
  document.getElementById("houses-eps").value = p.eps;
  document.getElementById("houses-system").value = p.system;
  runHousesCompute();
}

function runHouseInverter() {
  const out = document.getElementById("houses-inv-out");
  try {
    const lines = String(document.getElementById("houses-inv-input").value ?? "").split(/\n+/).map(s => s.trim()).filter(Boolean);
    if (!lines.length) throw new Error("Enter at least two House = Longitude rows.");
    const cusps = {};
    lines.forEach(l => {
      const i = l.indexOf("=");
      if (i < 0) throw new Error(`Expected House = Longitude in "${l}".`);
      const h = parseStrictInt(l.slice(0, i), "House number", 1, 12);
      if (h in cusps) throw new Error(`Duplicate house ${h}.`);
      cusps[h] = parseLon(l.slice(i + 1).trim());
    });
    const eps = parseStrictFloat(document.getElementById("houses-inv-eps").value, "Obliquity ε", 0.1, 45.0);
    const latRaw = String(document.getElementById("houses-inv-lat").value ?? "").trim();
    const lat = latRaw === "" ? null : parseStrictFloat(latRaw, "Latitude φ", -89.9, 89.9);
    const rep = identifyHouseSystemJS(cusps, eps, lat);
    const hs = Object.keys(rep.givenCusps).map(Number).sort((a, b) => a - b);
    const best = rep.rankings[0];
    const rows = rep.rankings.map((r, i) => {
      const resid = r.feasible ? hs.map(h => `${h}: ${fsgn(r.residuals[h] * 60, 1)}′`).join(" · ") : "—";
      return `<tr${i === 0 ? ' style="background:var(--accent-soft);"' : ""}><td class="mono">${i + 1}</td><td>${escHtml(r.label)}</td><td class="mono">${r.feasible ? latLabel(r.impliedLat) : "—"}</td><td class="mono">${r.feasible ? fnum(r.rms * 60, 2) + "′" : "—"}</td><td class="mono">${r.feasible ? fnum(r.maxAbs * 60, 2) + "′" : "—"}</td><td class="mono">${escHtml(resid)}</td></tr>`;
    }).join("");
    const ascMc = rep.ascMcLat !== null ? ` · <strong>(ASC, MC) latitude:</strong> <code>${latLabel(rep.ascMcLat)}</code>` : "";
    const fn = `${FOOTNOTE_TAG}, house-system identification (after J. D. North, Horoscopes and History, 1986): ${hs.length} manuscript cusps (${hs.map(h => `H${h} ${fmtLon(rep.givenCusps[h])}`).join("; ")}) tested against eight systems at ε = ${fnum(eps, 4)}°, RAMC ${fnum(rep.ramc, 4)}°; best fit ${best.label} at φ = ${latLabel(best.impliedLat)}, RMS residual ${fnum(best.rms * 60, 2)}′, maximum ${fnum(best.maxAbs * 60, 2)}′${rep.rankings[1] && rep.rankings[1].feasible ? `; runner-up ${rep.rankings[1].label}, RMS ${fnum(rep.rankings[1].rms * 60, 2)}′` : ""}. Systems are ranked from 0°00′ outward without statistical filtering.`;
    out.innerHTML = `<div class="callout ok"><strong>Best match:</strong> ${escHtml(best.label)} at <code>${latLabel(best.impliedLat)}</code>, RMS <code>${fnum(best.rms * 60, 2)}′</code>, maximum <code>${fnum(best.maxAbs * 60, 2)}′</code>${ascMc}<br><span class="note">RAMC read from the supplied cusps: ${fnum(rep.ramc, 4)}°.</span></div>` +
      `<div class="table-wrap"><table><thead><tr><th>Rank</th><th>System</th><th>Fitted latitude</th><th>RMS</th><th>Max</th><th>Residuals (text − computed)</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function zijEraLabel(y, m, d, h, cal) {
  const yl = y <= 0 ? `${1 - y} BC` : `AD ${y}`;
  return `${yl}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")} ${fnum(h, 2)} h UT (${cal})`;
}

function runZijCompare() {
  const out = document.getElementById("zij-out");
  try {
    const y = parseStrictInt(document.getElementById("zij-year").value, "Year");
    const m = parseStrictInt(document.getElementById("zij-month").value, "Month", 1, 12);
    const d = parseStrictInt(document.getElementById("zij-day").value, "Day", 1, 31);
    const rawH = String(document.getElementById("zij-hour").value ?? "").trim();
    const h = rawH === "" ? 0.0 : parseStrictFloat(rawH, "Hour UT", 0, 24, true, false);
    const cal = document.getElementById("zij-cal").value;
    validateCalendarDate(y, m, d, cal);
    const jd = eraToJd(cal, y, m, d, h);
    const refRaw = String(document.getElementById("zij-ref").value ?? "").trim();
    const ref = refRaw === "" ? null : parseLon(refRaw);
    const rows = compareZijSolarJS(jd, ref);
    const body = rows.map(r => {
      const mm = ZIJ_MODELS_JS[r.modelKey];
      return `<tr><td><strong>${escHtml(mm.name)}</strong><br><span class="note">${escHtml(mm.tradition)} · ε ${escHtml(mm.obliquitySexag)}</span></td>` +
        `<td class="mono"><strong>${escHtml(fmtLon(r.trueLon))}</strong></td><td class="mono">${escHtml(fmtLon(r.meanLon))}</td>` +
        `<td class="mono">${escHtml(formatSexagJS(r.equation, 2))}${r.displacedEquation !== null ? `<br>displaced ${escHtml(formatSexagJS(r.displacedEquation, 2))}` : ""}</td>` +
        `<td class="mono">${escHtml(formatSexagJS(r.declination, 2))} (${fsgn(r.declination, 3)}°)</td>` +
        `<td>${escHtml(r.frame)}</td>${ref !== null ? `<td class="mono">${fsgn(r.diffVsSky, 3)}°</td>` : ""}</tr>`;
    }).join("");
    const fn = `${FOOTNOTE_TAG}, zīj solar comparison at JD ${fnum(jd, 4)} (${zijEraLabel(y, m, d, h, cal)}): ` +
      rows.map(r => `${ZIJ_MODELS_JS[r.modelKey].name} λ = ${fmtLon(r.trueLon)}${ref !== null ? ` (${fsgn(r.diffVsSky, 3)}° from the reference ${fmtLon(ref)})` : ""}`).join("; ") +
      `. Parameters after Toomer 1984, van Dalen 2013 and 2018, Chabas and Goldstein 2003 and Bardi 2018; mean motion at each zīj's own meridian; the al-Khwārizmī set is sidereal, so differences from a tropical reference include its frame offset.`;
    out.innerHTML = `<div class="callout ok"><strong>JD UT:</strong> <code>${fnum(jd, 4)}</code> · ${escHtml(zijEraLabel(y, m, d, h, cal))}${ref !== null ? ` · <strong>Reference:</strong> <code>${escHtml(fmtLon(ref))}</code> (sorted by closeness)` : ""}</div>` +
      `<div class="table-wrap"><table><thead><tr><th>Zīj parameter set</th><th>True longitude</th><th>Mean longitude</th><th>Equation (sexagesimal)</th><th>Declination</th><th>Frame</th>${ref !== null ? "<th>Δ vs reference</th>" : ""}</tr></thead><tbody>${body}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function zijDemoDeclinationTable(eps, slipIndex, slipArcmin) {
  const lines = [];
  let idx = 0;
  for (let lam = 5; lam <= 90; lam += 5) {
    let arcmin = Math.round(zijDeclinationJS(lam, eps) * 60);
    if (idx === slipIndex) arcmin += slipArcmin;
    lines.push(`${lam} = ${formatSexagJS(arcmin / 60, 1)}`);
    idx += 1;
  }
  return lines.join("\n");
}
function zijDemoEquationTable(model, displaced) {
  const m = ZIJ_MODELS_JS[model];
  const lines = [];
  for (let k = 15; k <= 345; k += 15) {
    const v = zijSolarEquationJS(k, m) + (displaced ? m.displacement : 0.0);
    lines.push(`${k} = ${formatSexagJS(Math.round(v * 60) / 60, 1)}`);
  }
  return lines.join("\n");
}

function classBadgeHtml(cls) {
  const map = { exact: "ok", rounding: "tens", computational: "cursive", scribal: "rasm" };
  return `<span class="badge ${map[cls] || "tens"}">${escHtml(cls)}</span>`;
}
function countsLine(counts) {
  return ["exact", "rounding", "computational", "scribal"].map(k => `${counts[k]} ${k}`).join(", ");
}

function runZijCrack() {
  const out = document.getElementById("zij-dec-out");
  try {
    const entries = parseTablePairs(document.getElementById("zij-dec-input").value, "declination");
    const q = parseStrictFloat(document.getElementById("zij-dec-quantum").value, "Table quantum", 0, 60, false, true);
    const rep = fitObliquityFromDeclinationsJS(entries, q);
    const ranks = rep.nearest.map(r => `<tr><td>${escHtml(ZIJ_MODELS_JS[r.key].name)}</td><td class="mono">${escHtml(r.sexag)}</td><td class="mono">${fnum(r.diffArcmin, 2)}′</td><td class="mono">${r.exact} / ${rep.nEntries}</td></tr>`).join("");
    const rows = rep.rows.map(r => `<tr${r.cls === "scribal" ? ' style="background:var(--accent-soft);"' : ""}><td class="mono">${fnum(r.argument, 2)}°</td><td class="mono">${escHtml(formatSexagJS(r.text, 2))}</td><td class="mono">${escHtml(formatSexagJS(r.model, 2))}</td><td class="mono">${fsgn(r.residualArcmin, 2)}′</td><td>${classBadgeHtml(r.cls)}</td></tr>`).join("");
    const best = rep.nearest[0];
    const fn = `${FOOTNOTE_TAG}, declination-table analysis after B. van Dalen (LNEC, least number of errors criterion): ${rep.nEntries} entries at a ${fnum(q, 2)}′ quantum give ε = ${fnum(rep.lnecEps, 4)}° (${formatSexagJS(rep.lnecEps, 2)}) with ${rep.lnecExact} of ${rep.nEntries} entries reproduced, against ${fnum(rep.lsqEps, 4)}° (${formatSexagJS(rep.lsqEps, 2)}) by least squares; residual RMS ${fnum(rep.rmsArcmin, 2)}′; classes: ${countsLine(rep.counts)}; nearest historical obliquity ${best.sexag} (${ZIJ_MODELS_JS[best.key].name}), ${fnum(best.diffArcmin, 2)}′ away. Search grid 23°15′–24°03′ in 10″ steps.`;
    out.innerHTML = `<div class="callout ok"><strong>LNEC obliquity:</strong> <code>${formatSexagJS(rep.lnecEps, 2)}</code> (${fnum(rep.lnecEps, 4)}°) · <strong>Least squares:</strong> <code>${formatSexagJS(rep.lsqEps, 2)}</code> (${fnum(rep.lsqEps, 4)}°) · <strong>Reproduced:</strong> ${rep.lnecExact} of ${rep.nEntries} · <strong>RMS:</strong> ${fnum(rep.rmsArcmin, 2)}′<br>${escHtml(countsLine(rep.counts))}</div>` +
      `<h3>Nearest Historical Obliquities</h3><div class="table-wrap"><table><thead><tr><th>Zīj</th><th>ε</th><th>Distance from LNEC</th><th>Entries reproduced</th></tr></thead><tbody>${ranks}</tbody></table></div>` +
      `<h3>Entry-by-Entry Residuals</h3><div class="table-wrap"><table><thead><tr><th>Argument</th><th>Table</th><th>Model</th><th>Residual</th><th>Class</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function runZijEquationCrack() {
  const out = document.getElementById("zij-eq-out");
  try {
    const entries = parseTablePairs(document.getElementById("zij-eq-input").value, "equation");
    const rep = fitSolarEquationTableJS(entries, 1.0);
    const ranks = rep.nearest.slice(0, 3).map(r => `<tr><td>${escHtml(ZIJ_MODELS_JS[r.key].name)}</td><td class="mono">${escHtml(r.sexag)}</td><td class="mono">${fnum(r.diffArcmin, 2)}′</td></tr>`).join("");
    const rows = rep.rows.map(r => `<tr${r.cls === "scribal" ? ' style="background:var(--accent-soft);"' : ""}><td class="mono">${fnum(r.argument, 2)}°</td><td class="mono">${escHtml(formatSexagJS(r.text, 2))}</td><td class="mono">${escHtml(formatSexagJS(r.model, 2))}</td><td class="mono">${fsgn(r.residualArcmin, 2)}′</td><td>${classBadgeHtml(r.cls)}</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, solar-equation table analysis: ${rep.nEntries} entries fit the ${rep.method} equation with maximum ${formatSexagJS(rep.lnecMaxEq, 2)} (${fnum(rep.lnecMaxEq, 4)}°), ${rep.lnecExact} of ${rep.nEntries} reproduced at the 1′ quantum; detected displacement ${rep.displacement > 0 ? formatSexagJS(rep.displacement, 2) + " (" + fnum(rep.displacement, 4) + "°)" : "none"}; classes: ${countsLine(rep.counts)}; nearest historical maximum ${rep.nearest[0].sexag} (${ZIJ_MODELS_JS[rep.nearest[0].key].name}). Search from 1°30′ to 2°36′ in 10″ steps.`;
    out.innerHTML = `<div class="callout ok"><strong>Method:</strong> ${escHtml(rep.method)} · <strong>Maximum equation:</strong> <code>${formatSexagJS(rep.lnecMaxEq, 2)}</code> (${fnum(rep.lnecMaxEq, 4)}°) · <strong>Displacement:</strong> ${rep.displacement > 0 ? `<code>${formatSexagJS(rep.displacement, 2)}</code>` : "none"} · <strong>Reproduced:</strong> ${rep.lnecExact} of ${rep.nEntries}<br>${escHtml(countsLine(rep.counts))}</div>` +
      `<h3>Nearest Historical Maxima</h3><div class="table-wrap"><table><thead><tr><th>Zīj</th><th>Maximum</th><th>Distance</th></tr></thead><tbody>${ranks}</tbody></table></div>` +
      `<h3>Entry-by-Entry Residuals</h3><div class="table-wrap"><table><thead><tr><th>Anomaly</th><th>Table</th><th>Model</th><th>Residual</th><th>Class</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function runZijSexag() {
  const out = document.getElementById("zij-sexag-out");
  try {
    const raw = String(document.getElementById("zij-sexag-in").value ?? "").trim();
    const places = parseStrictInt(document.getElementById("zij-sexag-places").value, "Fractional places", 0, 8);
    const isSexag = raw.includes(";");
    const dec = isSexag ? parseSexagJS(raw) : parseStrictFloat(raw, "Value");
    const sx = formatSexagJS(dec, places);
    const fn = `${FOOTNOTE_TAG}, DISHAS sexagesimal conversion: ${isSexag ? raw : fnum(dec, 10)} = ${isSexag ? fnum(dec, 10) : sx} in ${isSexag ? "decimal" : "semicolon-comma sexagesimal"} notation; re-formatted at ${places} fractional place${places === 1 ? "" : "s"} as ${sx} (rounding error ${Math.abs(parseSexagJS(sx) - dec).toExponential(2)} of a unit).`;
    out.innerHTML = `<div class="callout ok"><strong>Decimal:</strong> <code>${fnum(dec, 10)}</code> · <strong>Sexagesimal (${places} places):</strong> <code>${escHtml(sx)}</code></div>` + footnoteHtml(fn);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function renderZijGlossary() {
  const el = document.getElementById("zij-glossary");
  if (!el) return;
  el.innerHTML = `<div class="table-wrap"><table><thead><tr><th>Byzantine Greek</th><th>Arabic / Persian</th><th>Meaning</th></tr></thead><tbody>` +
    BYZANTINE_PERSIAN_GLOSSARY_JS.map(g => `<tr><td>${escHtml(g.greek)}</td><td class="mono">${escHtml(g.arabic_persian)}</td><td>${escHtml(g.meaning)}</td></tr>`).join("") +
    `</tbody></table></div>`;
}

/* --- v1.1 MANUSCRIPT TABLE FORENSICS LAB HANDLERS --- */
let LAST_FORENSICS_REPORT = null;
let LAST_FORENSICS_LATEX = "";
let LAST_FORENSICS_DISHAS = "";
let ACTIVE_FORENSICS_PRESET = "almagest_declination";

function loadForensicsPreset(key) {
  const p = FORENSICS_PRESETS_JS[key];
  if (!p) return;
  ACTIVE_FORENSICS_PRESET = key;
  document.getElementById("zij-for-input").value = p.text;
  document.getElementById("zij-for-mode").value = p.mode;
  document.getElementById("zij-for-quantum").value = p.quantum;
  document.getElementById("zij-for-thresh").value = "2";
  runZijForensics();
}

function runZijForensics() {
  const out = document.getElementById("zij-for-out");
  try {
    const rawText = document.getElementById("zij-for-input").value;
    const entries = parseForensicsTableJS(rawText);
    const mode = document.getElementById("zij-for-mode").value || "auto";
    const quantum = parseStrictFloat(document.getElementById("zij-for-quantum").value, "Quantum", 0, 60, false, true);
    const thresh = parseStrictFloat(document.getElementById("zij-for-thresh").value, "Outlier cutoff", 0, 180, false, true);
    const preset = ACTIVE_FORENSICS_PRESET && FORENSICS_PRESETS_JS[ACTIVE_FORENSICS_PRESET] && FORENSICS_PRESETS_JS[ACTIVE_FORENSICS_PRESET].text.trim() === String(rawText ?? "").trim()
      ? FORENSICS_PRESETS_JS[ACTIVE_FORENSICS_PRESET] : null;
    const title = preset ? preset.label : "Manuscript Table Forensics";
    const rep = analyzeTableForensicsJS(entries, { mode, quantumArcmin: quantum, outlierThresholdArcmin: thresh, title });
    LAST_FORENSICS_REPORT = rep;
    LAST_FORENSICS_LATEX = forensicsLatexJS(rep, { title });
    LAST_FORENSICS_DISHAS = exportDishasTableJsonJS(rep, {
      title,
      argName: preset ? preset.argName : undefined,
      entryName: preset ? preset.entryName : undefined,
    });

    const plotHtml = tableResidualsBoxHtml(rep, {
      title: `${rep.modelLabel} — Residuals (′)`,
      caption: `Top: model residuals (dashed lines at ±${fnum(thresh, 1)}′; circled rubric points mark † scribal outliers). Bottom: centered second finite differences Δ² showing the (+e, −2e, +e) signature.`,
    });
    const rowsHtml = rep.rows.map(r => {
      const argStr = Math.abs(r.argument - Math.round(r.argument)) < 1e-9 ? String(Math.round(r.argument)) : fnum(r.argument, 2);
      const d1Str = r.d1 === null ? "—" : `${formatSexagJS(r.d1, 2)} (${fsgn(r.d1Arcmin, 1)}′)`;
      const d2Str = r.d2 === null ? "—" : `${formatSexagJS(r.d2, 2)} (${fsgn(r.d2Arcmin, 1)}′)`;
      const flagHtml = r.isOutlier ? `<span class="badge rasm">† outlier</span> ${classBadgeHtml(r.cls)}` : classBadgeHtml(r.cls);
      return `<tr${r.isOutlier ? ' class="row-outlier"' : ""}>` +
        `<td class="mono">${escHtml(argStr)}</td>` +
        `<td class="mono">${escHtml(formatSexagJS(r.text, 2))}${r.isOutlier ? " †" : ""}</td>` +
        `<td class="mono">${escHtml(formatSexagJS(r.model, 2))}</td>` +
        `<td class="mono">${fsgn(r.residualArcmin, 2)}′</td>` +
        `<td class="mono">${escHtml(d1Str)}</td>` +
        `<td class="mono">${escHtml(d2Str)}</td>` +
        `<td>${flagHtml}</td></tr>`;
    }).join("");
    const outSummary = rep.outlierCount
      ? `Flagged ${rep.outlierCount} scribal outlier${rep.outlierCount === 1 ? "" : "s"} (†): ${rep.outliers.map(o => `arg ${Math.abs(o.argument - Math.round(o.argument)) < 1e-9 ? Math.round(o.argument) : fnum(o.argument, 2)} (${fsgn(o.residualArcmin, 2)}′)`).join("; ")}.`
      : `No scribal outliers exceed ±${fnum(thresh, 1)}′.`;
    const fn = `${FOOTNOTE_TAG}, manuscript table forensics (${rep.modelLabel}): ${rep.nEntries} entries at ${fnum(quantum, 2)}′ quantum; ${rep.summaryLine}; ${rep.lnecExact} of ${rep.nEntries} reproduced, RMS ${fnum(rep.rmsArcmin, 2)}′; ${outSummary}`;
    const noteBanner = preset ? `<p class="note">${escHtml(preset.note)}</p>` : "";
    const dishasBtn = `<button type="button" class="btn ghost" data-copy-dishas title="Copy table and forensic metadata in DISHAS-style JSON (sidera-dishas-table v1.0)">Copy DISHAS JSON</button>`;
    out.innerHTML = `<div class="callout ok"><strong>${escHtml(rep.modelLabel)}:</strong> <code>${escHtml(rep.summaryLine)}</code><br>` +
      `<strong>Reproduced:</strong> ${rep.lnecExact}/${rep.nEntries} · <strong>RMS:</strong> <code>${fnum(rep.rmsArcmin, 2)}′</code> · <strong>Outliers (&gt; ${fnum(thresh, 1)}′):</strong> <code>${rep.outlierCount}</code> (${escHtml(countsLine(rep.counts))})</div>` +
      noteBanner + plotHtml +
      `<div class="table-wrap"><table><thead><tr><th>Arg.</th><th>Manuscript</th><th>Model</th><th>Residual</th><th>Δ¹ (first diff.)</th><th>Δ² (second diff.)</th><th>Status</th></tr></thead><tbody>${rowsHtml}</tbody></table></div>` +
      footnoteHtml(fn, dishasBtn, ' data-forensics-latex="1"');
  } catch (e) {
    LAST_FORENSICS_REPORT = null;
    LAST_FORENSICS_LATEX = "";
    LAST_FORENSICS_DISHAS = "";
    out.innerHTML = errorHtml(e);
  }
}

function parseSignedAngleOrDms(raw, label) {
  let s = String(raw ?? "").trim();
  if (!s) throw new Error(`${label} cannot be empty.`);
  let signMult = 1.0;
  if (/[sS]$/.test(s)) { signMult = -1.0; s = s.slice(0, -1).trim(); }
  else if (/[nN]$/.test(s)) { s = s.slice(0, -1).trim(); }
  return signMult * parseAngleLoose(s, label);
}

function parseDirBodies(text, ctx) {
  const lines = String(text ?? "").split(/\n+/).map(s => s.trim()).filter(Boolean);
  if (!lines.length) throw new Error("Enter at least one body in the chart body list.");
  const bodies = [];
  for (const line of lines) {
    const eq = line.indexOf("=");
    if (eq < 0) throw new Error(`Expected "Name = Position" in "${line}".`);
    const name = line.slice(0, eq).trim();
    const rhs = line.slice(eq + 1).trim();
    if (!name) throw new Error(`Missing body name in "${line}".`);
    if (!rhs) throw new Error(`Missing position for "${name}".`);
    const eqMatch = /^RA\s+([^\s]+)\s+Dec\s+([^\s]+)$/i.exec(rhs);
    if (eqMatch) {
      const raVal = norm360(parseAngleLoose(eqMatch[1], `${name} RA`));
      const decVal = parseSignedAngleOrDms(eqMatch[2], `${name} Dec`);
      if (decVal < -90 || decVal > 90) throw new Error(`Declination for ${name} must lie in [-90, 90], got ${decVal}.`);
      const [lonTrop, latEcl] = equatorialToEclipticJS(raVal, decVal, ctx.eps);
      bodies.push(makeBodyPosJS(name, norm360(lonTrop - ctx.ayanamsa), latEcl, raVal, decVal, false));
    } else {
      const latSplit = /\blat\s+([^\s]+(?:\s+[NSns])?)\s*$/i.exec(rhs);
      const lonPart = latSplit ? rhs.slice(0, latSplit.index).trim() : rhs;
      const beta = latSplit ? parseSignedAngleOrDms(latSplit[1], `${name} latitude β`) : 0.0;
      bodies.push(makeBodyPosJS(name, parseLon(lonPart), beta));
    }
  }
  return bodies;
}

function readDirBaseCtx() {
  const ramc = parseAngleLoose(document.getElementById("dir-ramc").value, "RAMC");
  const lat = parseStrictFloat(document.getElementById("dir-lat").value, "Latitude φ", -89.9, 89.9, false, false);
  const eps = parseAngleLoose(document.getElementById("dir-eps").value, "Obliquity ε");
  if (!(eps > 0 && eps < 45)) throw new Error(`Obliquity ε must lie in (0, 45), got ${eps}.`);
  const ayaRaw = String(document.getElementById("dir-aya").value ?? "").trim();
  const aya = ayaRaw === "" ? 0.0 : parseStrictFloat(ayaRaw, "Ayanamsa", -90, 90);
  return makeChartCtxJS({ ramc, lat, eps, ayanamsa: aya });
}

function readDirFrame() {
  const baseCtx = readDirBaseCtx();
  const bodies = parseDirBodies(document.getElementById("dir-bodies").value, baseCtx);
  const sun = bodies.find(b => b.name.toLowerCase() === "sun");
  const byRaw = String(document.getElementById("dir-by").value ?? "").trim();
  let jdUt = null, birthCal = "historical";
  if (byRaw !== "") {
    const by = parseStrictInt(byRaw, "Birth year");
    const bm = parseStrictInt(document.getElementById("dir-bm").value, "Birth month", 1, 12);
    const bd = parseStrictInt(document.getElementById("dir-bd").value, "Birth day", 1, 31);
    const bhRaw = String(document.getElementById("dir-bh").value ?? "").trim();
    const bh = bhRaw === "" ? 0.0 : parseStrictFloat(bhRaw, "Birth hour UT", 0, 24, true, false);
    birthCal = document.getElementById("dir-bcal").value || "historical";
    validateCalendarDate(by, bm, bd, birthCal);
    jdUt = eraToJd(birthCal, by, bm, bd, bh);
  }
  const ctx = makeChartCtxJS({ ramc: baseCtx.ramc, lat: baseCtx.lat, eps: baseCtx.eps, ayanamsa: baseCtx.ayanamsa, jdUt, sunLon: sun ? sun.lon : null });
  return { ctx, bodies, birthCal };
}

function resolveDirPoint(nameRaw, bodies, allowAngle = true) {
  const s = String(nameRaw ?? "").trim();
  if (!s) throw new Error("Enter a significator or promissor name.");
  const up = s.toUpperCase();
  if (allowAngle && up in ANGLE_OFFSETS_JS) return makeAngleBodyJS(up);
  const hit = bodies.find(b => b.name.toLowerCase() === s.toLowerCase());
  if (hit) return hit;
  throw new Error(`"${s}" is not in the body list${allowAngle ? " (and is not ASC, MC, DSC, or IC)" : ""}.`);
}

function readDirSpec() {
  const system = document.getElementById("dir-system").value;
  const motion = document.getElementById("dir-motion").value;
  const rayMode = document.getElementById("dir-ray").value;
  const oppMode = document.getElementById("dir-opp").value;
  const aspectDeg = parseStrictFloat(document.getElementById("dir-aspect").value, "Aspect", -180, 180);
  const key = document.getElementById("dir-key").value;
  const customRaw = String(document.getElementById("dir-custom").value ?? "").trim();
  const customDegPerYr = key === "custom" ? parseStrictFloat(customRaw, "Custom key (°/yr)", 0, 360, false, true) : null;
  return { system, motion, rayMode, oppMode, aspectDeg, key, customDegPerYr };
}

function dirHitDateStr(arcDeg, spec, ctx, cal) {
  if (ctx.jdUt === null) return "";
  try {
    const days = arcToDaysJS(arcDeg, spec.key, ctx, spec.customDegPerYr);
    return jdToCal(ctx.jdUt + days, cal).str;
  } catch (e) { return ""; }
}

function runDirPair() {
  const out = document.getElementById("dir-out");
  try {
    const { ctx, bodies, birthCal } = readDirFrame();
    const spec = readDirSpec();
    const sig = resolveDirPoint(document.getElementById("dir-sig").value, bodies, true);
    const prom = resolveDirPoint(document.getElementById("dir-prom").value, bodies, true);
    const hit = directPairJS(sig, prom, ctx, spec);
    const sens = birthTimeSensitivityJS(sig, prom, ctx, spec, 4.0);
    const hitDate = dirHitDateStr(hit.arcDeg, spec, ctx, birthCal);

    let sysRows = "";
    for (const sys of ["cardinal", "semi_arc", "regiomontanus"]) {
      let rowCell;
      try {
        const h2 = directPairJS(sig, prom, ctx, { ...spec, system: sys });
        const dStr = dirHitDateStr(h2.arcDeg, spec, ctx, birthCal);
        rowCell = `<td class="mono"><strong>${escHtml(fmtDmsJS(h2.arcDeg))}</strong> (${fnum(h2.arcDeg, 4)}°)</td>` +
          `<td class="mono">${h2.years !== null ? fnum(h2.years, 2) + " yr" : "—"}</td>` +
          `<td class="mono">${dStr ? escHtml(dStr) : "—"}</td>`;
      } catch (e) {
        rowCell = `<td colspan="3">${escHtml(e.message)}</td>`;
      }
      sysRows += `<tr${sys === spec.system ? ' style="background:var(--accent-soft);"' : ""}><td>${escHtml(POLE_SYSTEM_LABELS_JS[sys])}</td>${rowCell}</tr>`;
    }

    let motRows = "";
    for (const mot of ["direct", "converse_true", "converse_prenatal"]) {
      let cell;
      try {
        const hm = directPairJS(sig, prom, ctx, { ...spec, motion: mot });
        cell = `<td class="mono"><strong>${escHtml(fmtDmsJS(hm.arcDeg))}</strong> (${fnum(hm.arcDeg, 4)}°)</td>` +
          `<td class="mono">${hm.years !== null ? fnum(hm.years, 2) + " yr" : "—"}</td>`;
      } catch (e) {
        cell = `<td colspan="2">${escHtml(e.message)}</td>`;
      }
      motRows += `<tr${mot === spec.motion ? ' style="background:var(--accent-soft);"' : ""}><td>${escHtml(MOTION_LABELS_JS[mot])}</td>${cell}</tr>`;
    }

    const fn = `${FOOTNOTE_TAG}, primary direction: ${hit.significator} → ${hit.promissor} (${hit.note}, ray mode ${hit.rayMode}), ${POLE_SYSTEM_LABELS_JS[hit.system]}, ${MOTION_LABELS_JS[hit.motion]}; RAMC = ${fnum(ctx.ramc, 4)}° (${formatSexagJS(ctx.ramc, 1)}), φ = ${latLabel(ctx.lat)}, ε = ${fnum(ctx.eps, 4)}°${ctx.ayanamsa ? `, ayanamsa ${fnum(ctx.ayanamsa, 4)}°` : ""}; arc = ${fmtDmsJS(hit.arcDeg)} (${fnum(hit.arcDeg, 4)}°)${hit.years !== null ? `, ${fnum(hit.years, 2)} tropical years under ${TIME_KEY_LABELS_JS[hit.key] || hit.key}` : ""}${hitDate ? ` (${hitDate})` : ""}; ±4 min birth-time band ${fmtDmsJS(sens.arcEarlyDeg)} to ${fmtDmsJS(sens.arcLateDeg)} (slope ${fsgn(sens.dArcPerMin, 4)}°/min). True-solar RA/longitude keys use the Python CLI.`;

    out.innerHTML = `<div class="callout ok"><strong>${escHtml(hit.significator)} → ${escHtml(hit.promissor)}</strong> (${escHtml(POLE_SYSTEM_LABELS_JS[hit.system])}, ${escHtml(MOTION_LABELS_JS[hit.motion])}, ${escHtml(hit.note)})<br>` +
      `<strong>Arc:</strong> <code>${escHtml(fmtDmsJS(hit.arcDeg))}</code> (${fnum(hit.arcDeg, 4)}°)` +
      `${hit.years !== null ? ` · <strong>Time (${escHtml(TIME_KEY_LABELS_JS[hit.key] || hit.key)}):</strong> <code>${fnum(hit.years, 2)} yr</code>` : ""}` +
      `${hitDate ? ` · <strong>Date:</strong> <code>${escHtml(hitDate)}</code>` : ""}` +
      `<br><span class="note">±4 min birth-time sensitivity (ΔRAMC ±${fnum(sens.dramcDeg, 3)}°): ${escHtml(fmtDmsJS(sens.arcEarlyDeg))} to ${escHtml(fmtDmsJS(sens.arcLateDeg))} (${fsgn(sens.dArcPerMin, 4)}°/min). Ephemeris true-solar keys are available via the Python CLI.</span></div>` +
      `<h3>Pole-System Comparison</h3><div class="table-wrap"><table><thead><tr><th>System</th><th>Arc</th><th>Years</th><th>Date</th></tr></thead><tbody>${sysRows}</tbody></table></div>` +
      `<h3>Direct vs. True Converse vs. Naive Converse</h3><div class="table-wrap"><table><thead><tr><th>Motion</th><th>Arc</th><th>Years</th></tr></thead><tbody>${motRows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function runDirScan() {
  const out = document.getElementById("dir-scan-out");
  try {
    const { ctx, bodies, birthCal } = readDirFrame();
    const spec = readDirSpec();
    const sigTokens = String(document.getElementById("dir-scan-sigs").value ?? "").split(",").map(s => s.trim()).filter(Boolean);
    if (!sigTokens.length) throw new Error("List at least one significator to scan.");
    const sigs = sigTokens.map(t => resolveDirPoint(t, bodies, true));
    const maxArc = parseStrictFloat(document.getElementById("dir-scan-max").value, "Largest arc", 0, 360, false, true);
    const aspMode = document.getElementById("dir-scan-aspects").value;
    const aspects = aspMode === "conjunction" ? [0.0] : PTOLEMAIC_ASPECTS_JS;
    const hits = scanDirectionsJS(sigs, bodies, ctx, spec, aspects, maxArc);
    const shown = hits.slice(0, 60);
    const rows = shown.map((h, idx) => {
      const dStr = dirHitDateStr(h.arcDeg, spec, ctx, birthCal);
      return `<tr><td class="mono">${idx + 1}</td><td><strong>${escHtml(h.significator)}</strong></td><td>${escHtml(h.promissor)}</td><td class="mono"><strong>${escHtml(fmtDmsJS(h.arcDeg))}</strong> (${fnum(h.arcDeg, 3)}°)</td><td class="mono">${h.years !== null ? fnum(h.years, 2) + " yr" : "—"}</td><td class="mono">${dStr ? escHtml(dStr) : "—"}</td></tr>`;
    }).join("");
    const lead = hits.length ? `nearest contact ${hits[0].significator} → ${hits[0].promissor} at ${fmtDmsJS(hits[0].arcDeg)}` : "no contacts inside the arc limit";
    const fn = `${FOOTNOTE_TAG}, primary-direction scan (ranked from 0°00′ outward): significators ${sigs.map(s => s.name).join(", ")} against ${bodies.length} bodies up to ${fnum(maxArc, 1)}°, ${POLE_SYSTEM_LABELS_JS[spec.system]}, ${MOTION_LABELS_JS[spec.motion]}, ${spec.rayMode}; RAMC = ${fnum(ctx.ramc, 4)}°, φ = ${latLabel(ctx.lat)}, ε = ${fnum(ctx.eps, 4)}°; ${hits.length} hit${hits.length === 1 ? "" : "s"}, ${lead}.`;
    out.innerHTML = `<div class="callout ok"><strong>${hits.length} direction${hits.length === 1 ? "" : "s"}</strong> within 0°–${fnum(maxArc, 1)}°${hits.length > shown.length ? ` (showing first ${shown.length})` : ""}, ordered from 0°00′ outward.</div>` +
      `<div class="table-wrap"><table><thead><tr><th>#</th><th>Significator</th><th>Promissor</th><th>Arc</th><th>Years</th><th>Date</th></tr></thead><tbody>${rows || '<tr><td colspan="6">No hits within the chosen arc limit.</td></tr>'}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function runDirRapt() {
  const out = document.getElementById("dir-rapt-out");
  try {
    const { ctx, bodies, birthCal } = readDirFrame();
    const spec = readDirSpec();
    const b1 = resolveDirPoint(document.getElementById("dir-rapt-a").value, bodies, false);
    const b2 = resolveDirPoint(document.getElementById("dir-rapt-b").value, bodies, false);
    const hits = raptParallelHitsJS(b1, b2, ctx, true);
    const rows = hits.map(h => {
      const yrs = safeYearsJS(h.arcDeg, spec, ctx);
      const dStr = dirHitDateStr(h.arcDeg, spec, ctx, birthCal);
      return `<tr><td><span class="badge ${h.kind === "parallel" ? "ok" : "cursive"}">${escHtml(h.kind)}</span></td><td class="mono">${escHtml(h.axis)}</td><td class="mono"><strong>${escHtml(fmtDmsJS(h.arcDeg))}</strong> (${fnum(h.arcDeg, 4)}°)</td><td class="mono">${yrs !== null ? fnum(yrs, 2) + " yr" : "—"}</td><td class="mono">${dStr ? escHtml(dStr) : "—"}</td><td class="mono">${fnum(h.psi1Deg, 2)}° / ${fnum(h.psi2Deg, 2)}°</td></tr>`;
    }).join("");
    const fn = `${FOOTNOTE_TAG}, rapt parallels of ${b1.name} and ${b2.name} at RAMC = ${fnum(ctx.ramc, 4)}°, φ = ${latLabel(ctx.lat)}, ε = ${fnum(ctx.eps, 4)}°: ${hits.length} exact branch${hits.length === 1 ? "" : "es"} in [0°, 360°): ${hits.map(h => `${h.kind} about ${h.axis} at ${fmtDmsJS(h.arcDeg)}`).join("; ")}. Solved piecewise-linearly across horizon crossings.`;
    out.innerHTML = `<div class="callout ok"><strong>${escHtml(b1.name)} &amp; ${escHtml(b2.name)}:</strong> ${hits.length} rapt parallel / contraparallel branch${hits.length === 1 ? "" : "es"} in [0°, 360°).</div>` +
      `<div class="table-wrap"><table><thead><tr><th>Kind</th><th>Axis</th><th>Arc</th><th>Years</th><th>Date</th><th>Mundane phases (ψ₁ / ψ₂)</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function runDirInverse() {
  const out = document.getElementById("dir-inv-out");
  try {
    const ctx = readDirBaseCtx();
    const sigLon = parseLon(document.getElementById("dir-inv-sig").value);
    const betaRaw = String(document.getElementById("dir-inv-beta").value ?? "").trim();
    const beta = betaRaw === "" ? 0.0 : parseSignedAngleOrDms(betaRaw, "Latitude β");
    const arc = parseAngleLoose(document.getElementById("dir-inv-arc").value, "Arc");
    const motion = document.getElementById("dir-inv-motion").value;
    const sig = makeBodyPosJS("Significator", sigLon, beta);
    const inv = regiomontanusInverseJS(sig, arc, ctx, motion);
    const isProb28 = Math.abs(ctx.ramc - (117 + 28 / 60)) < 0.02 && Math.abs(ctx.lat - 48.0) < 0.02 && Math.abs(sigLon - 175.0) < 0.02 && Math.abs(arc - 24.0) < 0.02 && motion === "converse_true";
    const note28 = isProb28
      ? `<div class="callout"><strong>Regiomontanus 1559 Problem XXVIII check:</strong> exact canon OA under pole 31° is <code>${escHtml(fmtDmsJS(inv.oaSigUnderPoleDeg))}</code>, yielding <strong><code>${escHtml(fmtLon(inv.lonDeg))}</code></strong>. The 1559 edition prints <code>173°12′</code> (subtracting the 48° ascensional difference 2°13′ rather than the 31° difference) and inverts <code>149°12′</code> under pole 31° to <code>3°30′ Virgo</code>.</div>`
      : "";
    const fn = `${FOOTNOTE_TAG}, Regiomontanus inversion (Tabulae Directionum Prob. XXVIII): significator ${fmtLon(sigLon)}${beta ? ` (β ${fsgn(beta, 2)}°)` : ""}, arc ${fmtDmsJS(arc)} (${fnum(arc, 4)}°), ${MOTION_LABELS_JS[motion]}; RAMC = ${fnum(ctx.ramc, 4)}°, φ = ${latLabel(ctx.lat)}, ε = ${fnum(ctx.eps, 4)}°; DSA ${fmtDmsJS(inv.dsaDeg)}, circle pole ${fmtDmsJS(inv.poleDeg, true)}, OA under pole ${fmtDmsJS(inv.oaSigUnderPoleDeg)}, target OA ${fmtDmsJS(inv.targetOaDeg)}, reached degree ${fmtLon(inv.lonDeg)}.`;
    out.innerHTML = `<div class="callout ok"><strong>Reached ecliptic degree:</strong> <code>${escHtml(fmtLon(inv.lonDeg))}</code> (${fnum(inv.lonDeg, 4)}°) · <strong>Circle pole:</strong> <code>${escHtml(fmtDmsJS(inv.poleDeg, true))}</code> (${fsgn(inv.poleDeg, 4)}°) · <strong>DSA / NSA:</strong> <code>${escHtml(fmtDmsJS(inv.dsaDeg))}</code> / <code>${escHtml(fmtDmsJS(inv.nsaDeg))}</code></div>` +
      note28 +
      `<div class="table-wrap"><table><thead><tr><th>Quantity</th><th>DMS</th><th>Decimal</th></tr></thead><tbody>` +
      `<tr><td>Significator RA / Dec</td><td class="mono">${escHtml(fmtDmsJS(inv.sigRaDeg))} / ${escHtml(fmtDmsJS(inv.sigDecDeg, true))}</td><td class="mono">${fnum(inv.sigRaDeg, 4)}° / ${fsgn(inv.sigDecDeg, 4)}°</td></tr>` +
      `<tr><td>Circle foot offset east of MC</td><td class="mono">${escHtml(fmtDmsJS(inv.meridianDistanceDeg, true))}</td><td class="mono">${fsgn(inv.meridianDistanceDeg, 4)}°</td></tr>` +
      `<tr><td>Pole of circle of position</td><td class="mono">${escHtml(fmtDmsJS(inv.poleDeg, true))}</td><td class="mono">${fsgn(inv.poleDeg, 4)}°</td></tr>` +
      `<tr><td>OA of significator under pole</td><td class="mono">${escHtml(fmtDmsJS(inv.oaSigUnderPoleDeg))}</td><td class="mono">${fnum(inv.oaSigUnderPoleDeg, 4)}°</td></tr>` +
      `<tr><td>Target OA on ecliptic</td><td class="mono">${escHtml(fmtDmsJS(inv.targetOaDeg))}</td><td class="mono">${fnum(inv.targetOaDeg, 4)}°</td></tr>` +
      `<tr><td><strong>Reached ecliptic longitude</strong></td><td class="mono"><strong>${escHtml(fmtLon(inv.lonDeg))}</strong></td><td class="mono"><strong>${fnum(inv.lonDeg, 4)}°</strong></td></tr>` +
      `</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) {
    out.innerHTML = `<div class="callout"><strong>Error:</strong> ${escHtml(e.message)}</div>`;
  }
}

function loadDirPreset(key) {
  const p = DIR_PRESETS_JS[key];
  if (!p) return;
  document.getElementById("dir-ramc").value = p.ramc;
  document.getElementById("dir-lat").value = p.lat;
  document.getElementById("dir-eps").value = p.eps;
  document.getElementById("dir-aya").value = p.aya;
  document.getElementById("dir-bodies").value = p.bodies;
  document.getElementById("dir-sig").value = p.sig;
  document.getElementById("dir-prom").value = p.prom;
  document.getElementById("dir-aspect").value = p.aspect;
  document.getElementById("dir-system").value = p.system;
  document.getElementById("dir-motion").value = p.motion;
  document.getElementById("dir-ray").value = p.ray;
  document.getElementById("dir-key").value = p.key;
  document.getElementById("dir-rapt-a").value = p.raptA;
  document.getElementById("dir-rapt-b").value = p.raptB;
  document.getElementById("dir-scan-sigs").value = p.scanSigs;
  runDirPair();
  runDirScan();
  runDirRapt();
}


/* --- v0.5 FIXED STARS, HELIACAL PHASES, PARANS & GOAL-YEAR (sidera.phasis) --- */
const PHASE_LABELS_JS = {
  heliacal_rising: "Heliacal rising (first morning visibility)", heliacal_setting: "Heliacal setting (last evening visibility)",
  acronychal_rising: "Acronychal rising (last visible evening rising)", cosmical_setting: "Cosmical setting (first visible morning setting)",
  evening_first: "Evening first", morning_last: "Morning last", evening_rising_first: "First visible evening rising",
  morning_setting_last: "Last visible morning setting",
};
function errorHtml(e) { return `<div class="callout"><strong>Error:</strong> ${escHtml(e && e.message ? e.message : String(e))}</div>`; }
function trimNum(x, d = 2) { return Number.isFinite(x) ? String(Number(x.toFixed(d))) : "—"; }
function fmtArc(x, d = 2) { return Number.isFinite(x) ? `${x >= 0 ? "+" : "−"}${Math.abs(x).toFixed(d)}°` : "—"; }
function fmtJdLocal(jd, lon, cal = "historical") { return formatJdUtJS(jd, cal, lon / 15.0); }
function readOptFloat(id, label, min, max) {
  const raw = String(document.getElementById(id).value ?? "").trim();
  return raw === "" ? null : parseStrictFloat(raw, label, min, max);
}
function readLmtDate(prefix) {
  const y = parseStrictInt(document.getElementById(`${prefix}-year`).value, "Year", -3000, 3000);
  const m = parseStrictInt(document.getElementById(`${prefix}-month`).value, "Month", 1, 12);
  const d = parseStrictInt(document.getElementById(`${prefix}-day`).value, "Day", 1, 31);
  const h = parseStrictFloat(document.getElementById(`${prefix}-hour`).value, "Local mean time (h)", 0, 24, true, false);
  const lat = parseStrictFloat(document.getElementById(`${prefix}-lat`).value, "Latitude", -89.9, 89.9);
  const lon = parseStrictFloat(document.getElementById(`${prefix}-lon`).value, "Longitude", -180, 180);
  const calEl = document.getElementById(`${prefix}-cal`);
  const cal = calEl && calEl.value ? calEl.value : "historical";
  validateCalendarDate(y, m, d, cal);
  return { y, m, d, h, lat, lon, cal, jd: jdFromLocalMeanTimeJS(y, m, d, h, lon, cal) };
}
function parsePlanetLonLines(text, label) {
  const out = {};
  String(text || "").split(/\r?\n/).map(s => s.trim()).filter(Boolean).forEach((line, i) => {
    const eq = line.indexOf("=");
    if (eq < 0) throw new Error(`${label} line ${i + 1}: expected "Planet = Longitude" (got "${line}").`);
    const raw = line.slice(0, eq).trim();
    const name = SEVEN_CLASSICAL_JS.find(p => p.toLowerCase() === raw.toLowerCase());
    if (!name) throw new Error(`${label} line ${i + 1}: unknown planet "${raw}" (use Sun, Moon, Mercury, Venus, Mars, Jupiter or Saturn).`);
    if (Object.prototype.hasOwnProperty.call(out, name)) throw new Error(`${label}: ${name} is listed twice.`);
    const lon = parseLon(line.slice(eq + 1));
    if (!Number.isFinite(lon)) throw new Error(`${label} line ${i + 1}: cannot read the longitude of ${name}.`);
    out[name] = lon;
  });
  return out;
}
function populateStarSelects() {
  const opts = PHASIS_STARS_JS.map(s => `<option value="${escHtml(s.name)}">${escHtml(s.name)} (${escHtml(s.designation)}${s.almagest_lon === null ? ", not in Almagest" : ""})</option>`).join("");
  ["ph-star", "ph-hel-star"].forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    const keep = el.value;
    el.innerHTML = opts;
    el.value = keep || (id === "ph-star" ? "Regulus" : "Sirius");
  });
}

function runPhStar() {
  const out = document.getElementById("ph-star-out");
  try {
    const star = getStarJS(String(document.getElementById("ph-star").value || ""));
    const year = parseStrictFloat(document.getElementById("ph-year").value, "Year", -3000, 3000);
    const jd = PHASIS_J2000_JD_JS + (year - 2000.0) * PHASIS_JULIAN_YEAR_DAYS_JS;
    const pos = precessStarToJdJS(star, jd);
    const g = gauricoStarPrecessionJS(star, year);
    const inAlm = star.almagest_lon !== null;
    let html = `<div class="callout ok"><strong>${escHtml(star.name)}</strong> (${escHtml(star.designation)}, mag ${fnum(star.mag, 2)}) in ${escHtml(String(year))}: <strong>${fmtLon(pos.lon)}</strong>, latitude ${fmtArc(pos.lat)} · <em>Tetrabiblos</em> I.9: ${escHtml(star.temperament.join(", "))} (${escHtml(star.tetrabiblos_group)})</div>`;
    html += `<div class="table-wrap"><table><thead><tr><th>Quantity</th><th>Value</th></tr></thead><tbody>`;
    html += `<tr><td>J2000 RA / Dec</td><td class="mono">${fnum(star.ra, 4)}° / ${fmtArc(star.dec, 4)}</td></tr>`;
    html += `<tr><td>Mean RA / Dec of date</td><td class="mono">${fnum(pos.ra, 4)}° / ${fmtArc(pos.dec, 4)}</td></tr>`;
    html += `<tr><td>Ecliptic longitude / latitude of date</td><td class="mono">${fmtLon(pos.lon)} (${fnum(pos.lon, 4)}°) / ${fmtArc(pos.lat, 4)}</td></tr>`;
    html += `<tr><td>Mean obliquity ε of date</td><td class="mono">${fnum(pos.obliquity, 4)}°</td></tr>`;
    html += `<tr><td><em>Almagest</em> VII–VIII (epoch AD 137)</td><td class="mono">${inAlm ? `${fmtLon(star.almagest_lon)}, ${fmtArc(star.almagest_lat)}, mag ${fnum(star.almagest_mag, 0)}` : "not catalogued"}</td></tr>`;
    if (inAlm) {
      const e = g.errors_deg;
      html += `<tr><td>Ptolemy's 1°/century from AD 137</td><td class="mono">${fmtLon(g.ptolemaic_rate_lon)} (error ${fmtArc(e.ptolemaic_rate)})</td></tr>`;
      html += `<tr><td>Alfonsine frozen (+17;08°, 1252)</td><td class="mono">${fmtLon(g.alfonsine_frozen_lon)} (error ${fmtArc(e.alfonsine_frozen)})</td></tr>`;
      html += `<tr><td>Alfonsine mean motion (360° / 49,000 y)</td><td class="mono">${fmtLon(g.alfonsine_mean_lon)} (error ${fmtArc(e.alfonsine_mean)})</td></tr>`;
    }
    html += `</tbody></table></div><p class="note">${escHtml(star.note)}</p>`;
    html += footnoteHtml(`${FOOTNOTE_TAG}, ${star.name} (${star.designation}) at year ${year}: ecliptic longitude ${fmtLon(pos.lon)} (${fnum(pos.lon, 4)}°), latitude ${fsgn(pos.lat, 4)}°, from the J2000 place with linear proper motion and IAU 1976 precession (Meeus, Astronomical Algorithms ch. 21), mean obliquity ${fnum(pos.obliquity, 4)}°` +
      (inAlm ? `; Almagest VII–VIII ${fmtLon(star.almagest_lon)}; Ptolemaic-rate ${fmtLon(g.ptolemaic_rate_lon)}, Alfonsine frozen ${fmtLon(g.alfonsine_frozen_lon)}, Alfonsine mean ${fmtLon(g.alfonsine_mean_lon)} (errors ${fsgn(g.errors_deg.ptolemaic_rate)}°, ${fsgn(g.errors_deg.alfonsine_frozen)}°, ${fsgn(g.errors_deg.alfonsine_mean)}°).` : "; not in the Almagest catalogue."));
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = errorHtml(e);
  }
}

function runPhAudit() {
  const out = document.getElementById("ph-audit-out");
  try {
    const rows = almagestOffsetAuditJS();
    const mean = rows.reduce((a, r) => a + r.offset_deg, 0) / rows.length;
    let html = `<div class="callout ok"><strong>${rows.length} <em>Almagest</em> stars</strong> at AD 137: mean modern-minus-Ptolemy longitude offset <strong>${fsgn(mean)}°</strong> (Ptolemy's longitudes run about 1° low); flagged rows lie more than 1.5° from the mean.</div>`;
    html += `<div class="table-wrap"><table><thead><tr><th>Star</th><th>Modern lon. AD 137</th><th><em>Almagest</em> lon.</th><th>Offset</th><th>Lat. offset</th><th>Flag</th></tr></thead><tbody>`;
    rows.forEach(r => {
      html += `<tr><td>${escHtml(r.star)}</td><td class="mono">${fmtLon(r.modern_lon_ad137)}</td><td class="mono">${fmtLon(r.almagest_lon)}</td><td class="mono">${fmtArc(r.offset_deg)}</td><td class="mono">${fmtArc(r.lat_offset_deg)}</td><td>${r.flag ? "check" : "—"}</td></tr>`;
    });
    html += `</tbody></table></div>`;
    html += footnoteHtml(`${FOOTNOTE_TAG}, Almagest star-catalogue offset audit at the catalogue epoch (AD 137 Jul 20, Antoninus 1): ${rows.length} stars, mean modern-minus-Ptolemy longitude offset ${fsgn(mean)}°, modern places from J2000 coordinates with proper motion and IAU 1976 precession; catalogue values after Toomer, Ptolemy's Almagest (1984).`);
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = errorHtml(e);
  }
}

function runPhHeliacal() {
  const out = document.getElementById("ph-hel-out");
  try {
    const star = getStarJS(String(document.getElementById("ph-hel-star").value || ""));
    const year = parseStrictInt(document.getElementById("ph-hel-year").value, "Year", -3000, 3000);
    const lat = parseStrictFloat(document.getElementById("ph-hel-lat").value, "Latitude", -89.9, 89.9);
    const lon = parseStrictFloat(document.getElementById("ph-hel-lon").value, "Longitude", -180, 180);
    const av = readOptFloat("ph-hel-av", "Arcus visionis", 0.5, 30);
    const cal = document.getElementById("ph-hel-cal").value || "historical";
    if (!["historical", "julian", "gregorian"].includes(cal)) throw new Error(`Unknown calendar mode "${cal}".`);
    const r = findHeliacalEventsInYearJS(star, year, lat, lon, av, cal);
    let html = `<div class="callout ${r.events.length ? "ok" : ""}"><strong>${escHtml(r.target)}</strong>, year ${year}, φ = ${latLabel(lat)}, λ = ${fnum(lon, 2)}° E · arcus visionis <strong>${fnum(r.arcus_visionis_deg, 1)}°</strong>${av === null ? " (11° + magnitude)" : " (your value)"}.` +
      (r.circumpolar_or_hidden ? " The star never crosses the horizon here (never rises, or never sets)." : r.events.length ? "" : " No visibility transition this year.") + `</div>`;
    if (r.events.length) {
      html += `<div class="table-wrap"><table><thead><tr><th>Phase</th><th>Date (${escHtml(cal)})</th><th>Event (UT, h)</th><th>Local mean time</th><th>Sun's depression</th></tr></thead><tbody>`;
      r.events.forEach(ev => {
        html += `<tr><td>${escHtml(PHASE_LABELS_JS[ev.phase] || ev.phase)}</td><td class="mono">${escHtml(ev.date)}</td><td class="mono">${fnum(ev.ut_hour, 2)} h</td><td class="mono">${escHtml(fmtJdLocal(ev.jd_event, lon, cal))}</td><td class="mono">${fnum(ev.depression_deg, 2)}°</td></tr>`;
      });
      html += `</tbody></table></div>`;
    }
    const hr = r.events.find(e => e.phase === "heliacal_rising");
    html += footnoteHtml(`${FOOTNOTE_TAG}, ${r.target} phases in year ${year} at φ = ${latLabel(lat)}, λ = ${fnum(lon, 2)}° E: ` +
      (r.events.length ? r.events.map(e => `${(PHASE_LABELS_JS[e.phase] || e.phase).split(" (")[0]} ${e.date} (Sun ${fnum(e.depression_deg, 1)}° below the horizon)`).join("; ") : "no visibility transition") +
      `; arcus visionis ${fnum(r.arcus_visionis_deg, 1)}°, star place by IAU 1976 precession, Sun by Meeus ch. 25 with ΔT (Espenak–Meeus), apparent horizon −0;34°.` +
      (hr ? ` Browser ephemeris: dates agree with the Swiss Ephemeris (Python package) to within a day or two.` : ""));
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = errorHtml(e);
  }
}

function runPhParans() {
  const out = document.getElementById("ph-par-out");
  try {
    const y = parseStrictInt(document.getElementById("ph-par-year").value, "Year", -3000, 3000);
    const m = parseStrictInt(document.getElementById("ph-par-month").value, "Month", 1, 12);
    const d = parseStrictInt(document.getElementById("ph-par-day").value, "Day", 1, 31);
    validateCalendarDate(y, m, d, "historical");
    const lat = parseStrictFloat(document.getElementById("ph-par-lat").value, "Latitude", -89.9, 89.9);
    const orb = parseStrictFloat(document.getElementById("ph-par-orb").value, "Orb", 0.01, 10);
    const jd = historicalToJd(y, m, d, 0.0);
    const sun = sunApparentJS(jd), moon = moonApparentJS(jd);
    const given = parsePlanetLonLines(document.getElementById("ph-par-planets").value, "Other planets");
    const planets = { Sun: { lon: sun.lon, lat: 0.0 }, Moon: { lon: moon.lon, lat: moon.lat } };
    Object.entries(given).forEach(([k, v]) => { planets[k] = { lon: v, lat: 0.0 }; });
    const rows = computeStarParansFromPlanetsJS(jd, lat, null, orb, planets);
    let html = `<div class="callout ${rows.length ? "ok" : ""}"><strong>${rows.length} paran${rows.length === 1 ? "" : "s"}</strong> within ${fnum(orb, 2)}° of RAMC (≈ ${fnum(orb * 4, 1)} min of time) at φ = ${latLabel(lat)} on ${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")} 0h UT · Sun ${fmtLon(sun.lon)}, Moon ${fmtLon(moon.lon)}${Object.keys(given).length ? " · " + Object.entries(given).map(([k, v]) => `${escHtml(k)} ${fmtLon(v)}`).join(", ") : ""}.</div>`;
    if (rows.length) {
      html += `<div class="table-wrap"><table><thead><tr><th>Star</th><th>Star on</th><th>Planet</th><th>Planet on</th><th>RAMC</th><th>Orb</th></tr></thead><tbody>`;
      rows.slice(0, 60).forEach(r => {
        html += `<tr><td>${escHtml(r.star)}</td><td>${escHtml(r.star_angle)}</td><td>${escHtml(r.planet)}</td><td>${escHtml(r.planet_angle)}</td><td class="mono">${fnum(r.ramc, 2)}°</td><td class="mono">${fnum(r.orb_deg, 3)}° (${fnum(r.orb_minutes_time, 1)} min)</td></tr>`;
      });
      html += `</tbody></table></div>`;
    }
    html += footnoteHtml(`${FOOTNOTE_TAG}, star–planet parans at φ = ${latLabel(lat)}, ${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")} 0h UT, orb ${fnum(orb, 2)}° of RAMC: ` +
      (rows.length ? rows.slice(0, 8).map(r => `${r.star} ${r.star_angle} with ${r.planet} ${r.planet_angle} (${fnum(r.orb_deg, 2)}°)`).join("; ") : "none") +
      `; geometric horizon, mean obliquity of date, planets frozen at the instant (Sun and Moon by offline Meeus ephemeris).`);
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = errorHtml(e);
  }
}

function runPhGoal() {
  const out = document.getElementById("ph-goal-out");
  try {
    const sel = String(document.getElementById("ph-goal-body").value || "all");
    const bodies = sel === "all" ? Object.keys(GOAL_YEAR_PERIODS_JS) : [sel];
    if (!bodies.every(b => Object.prototype.hasOwnProperty.call(GOAL_YEAR_PERIODS_JS, b))) throw new Error(`Unknown Goal-Year body "${sel}".`);
    const rows = bodies.flatMap(b => goalYearResidualsJS(b));
    let html = `<div class="table-wrap"><table><thead><tr><th>Body</th><th>Years</th><th>Span (days)</th><th>Synodic periods</th><th>Synodic residual</th><th>Sidereal revolutions</th><th>Sidereal residual</th></tr></thead><tbody>`;
    rows.forEach(r => {
      html += `<tr><td>${escHtml(r.body)}</td><td class="mono">${r.years}</td><td class="mono">${fnum(r.span_days, 2)}</td><td class="mono">${r.synodic_periods}</td><td class="mono">${fsgn(r.synodic_residual_cycles, 4)} (${fsgn(r.synodic_residual_cycles * MEAN_SYNODIC_DAYS_JS[r.body], 1)} d)</td><td class="mono">${r.sidereal_revolutions}</td><td class="mono">${fsgn(r.sidereal_residual_cycles, 4)}</td></tr>`;
    });
    html += `</tbody></table></div>`;
    html += footnoteHtml(`${FOOTNOTE_TAG}, Babylonian Goal-Year periods: ` + rows.map(r => `${r.body} ${r.years} y = ${r.synodic_periods} synodic periods (residual ${fsgn(r.synodic_residual_cycles, 3)} cycles)`).join("; ") +
      `; spans in tropical years (the Moon: 223 synodic months, the Saros), mean synodic and sidereal periods after modern values; cf. Hunger & Pingree, Astral Sciences in Mesopotamia (1999).`);
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = errorHtml(e);
  }
}

function loadPhPreset(kind, key) {
  const p = PHASIS_PRESETS_JS[kind] && PHASIS_PRESETS_JS[kind][key];
  if (!p) return;
  if (kind === "star") {
    document.getElementById("ph-star").value = p.star;
    document.getElementById("ph-year").value = String(p.year);
    runPhStar();
  } else {
    document.getElementById("ph-hel-star").value = p.star;
    document.getElementById("ph-hel-year").value = String(p.year);
    document.getElementById("ph-hel-lat").value = String(+p.lat.toFixed(4));
    document.getElementById("ph-hel-lon").value = String(+p.lon.toFixed(4));
    document.getElementById("ph-hel-cal").value = p.cal;
    runPhHeliacal();
  }
}

/* --- v0.5 COURT ASTROLOGY: PLANETARY HOURS, DECUMBITURE, WORLD SYSTEMS (sidera.courts) --- */
function runCtHours() {
  const out = document.getElementById("ct-hr-out");
  try {
    const t = readLmtDate("ct-hr");
    const h0 = parseStrictFloat(document.getElementById("ct-hr-h0").value || "-0.8333", "Sunrise altitude", -2, 1);
    const ph = planetaryHoursAtJS(t.jd, t.lat, t.lon, h0);
    const table = planetaryHourTableFromCrossingsJS(t.jd, ph.sunriseJd, ph.sunsetJd, ph.nextSunriseJd, t.lon);
    const loc = jd => fmtJdLocal(jd, t.lon, t.cal).slice(11, 16);
    let html = `<div class="callout ok"><strong>Hour of ${escHtml(ph.hourRuler)}</strong> · ${ph.isDay ? "day" : "night"} hour ${ph.seasonalHour} of 12 (planetary hour ${ph.hourOfPlanetaryDay} of 24) on the planetary day of <strong>${escHtml(ph.planetaryDayRuler)}</strong> (${escHtml(ph.planetaryDayName)}); civil weekday ${escHtml(ph.civilWeekday)}. Day hours last ${fnum(ph.dayHourLengthMinutes, 1)} min, night hours ${fnum(ph.nightHourLengthMinutes, 1)} min; ${fnum(ph.seasonalHoursElapsed, 2)} seasonal hours have elapsed since ${ph.isDay ? "sunrise" : "sunset"}.</div>`;
    html += `<p class="note">Sunrise ${escHtml(loc(ph.sunriseJd))}, sunset ${escHtml(loc(ph.sunsetJd))}, next sunrise ${escHtml(loc(ph.nextSunriseJd))} (local mean time).</p>`;
    html += `<div class="table-wrap"><table><thead><tr><th>Hour</th><th>Day / night</th><th>Ruler</th><th>Begins (LMT)</th><th>Ends (LMT)</th></tr></thead><tbody>`;
    table.forEach(r => {
      const cur = r.hour === ph.hourOfPlanetaryDay;
      html += `<tr${cur ? ' class="row-current"' : ""}><td class="mono">${r.hour}${cur ? " ◀" : ""}</td><td>${r.isDay ? "day" : "night"} ${r.seasonalHour}</td><td>${escHtml(r.ruler)}</td><td class="mono">${escHtml(loc(r.startJd))}</td><td class="mono">${escHtml(loc(r.endJd))}</td></tr>`;
    });
    html += `</tbody></table></div>`;
    html += footnoteHtml(`${FOOTNOTE_TAG}, seasonal and planetary hours for ${t.y}-${String(t.m).padStart(2, "0")}-${String(t.d).padStart(2, "0")} ${fnum(t.h, 2)} h local mean time at φ = ${latLabel(t.lat)}, λ = ${fnum(t.lon, 2)}° E (${t.cal} calendar): hour of ${ph.hourRuler}, ${ph.isDay ? "day" : "night"} hour ${ph.seasonalHour}, planetary day of ${ph.planetaryDayRuler}; day hour ${fnum(ph.dayHourLengthMinutes, 1)} min, night hour ${fnum(ph.nightHourLengthMinutes, 1)} min; sunrise at solar altitude ${fnum(h0, 4)}°, Chaldean order, Sun by Meeus ch. 25 with ΔT.`);
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = errorHtml(e);
  }
}

function runCtDecumbiture() {
  const out = document.getElementById("ct-dec-out");
  try {
    const t = readLmtDate("ct-dec");
    const orb = parseStrictFloat(document.getElementById("ct-dec-orb").value, "Aspect orb", 0.5, 15);
    const fixed = parsePlanetLonLines(document.getElementById("ct-dec-planets").value, "Fixed planets");
    delete fixed.Moon; delete fixed.Sun;
    const r = computeDecumbitureCrisesJS(t.jd, t.lat, t.lon, orb, fixed);
    const ph = r.planetary_hour_onset;
    const aspStr = list => list.length ? list.map(a => `${a.aspect} ${a.planet} (${fnum(a.orb_deg, 1)}°)`).join(", ") : "—";
    let html = `<div class="callout ok"><strong>Onset</strong> ${escHtml(r.date_onset_local)} (local mean time) · Moon ${fmtLon(r.moon_lon_onset)} moving ${fnum(r.moon_speed_onset, 2)}°/day${ph ? ` · hour of ${escHtml(ph.hourRuler)}` : ""} · onset aspects: ${escHtml(aspStr(r.onset_aspects))}</div>`;
    html += `<div class="table-wrap"><table><thead><tr><th>Moon's arc</th><th>Kind</th><th>Station</th><th>Local date &amp; time</th><th>Day</th><th>Moon</th><th>Aspects</th><th>Tally</th></tr></thead><tbody>`;
    r.stations.forEach(s => {
      html += `<tr><td class="mono">${s.arc_deg}°</td><td>${escHtml(s.kind)}</td><td>${escHtml(s.label)}</td><td class="mono">${escHtml(s.date_local)}</td><td class="mono">${fnum(s.days_after_onset, 2)}</td><td class="mono">${fmtLon(s.moon_lon)}</td><td>${escHtml(aspStr(s.aspects))}</td><td class="mono">${s.tally > 0 ? "+" : ""}${s.tally}</td></tr>`;
    });
    html += `</tbody></table></div>`;
    html += footnoteHtml(`${FOOTNOTE_TAG}, Galenic critical days from a decumbiture at ${r.date_onset_local} local mean time, φ = ${latLabel(t.lat)}, λ = ${fnum(t.lon, 2)}° E: Moon ${fmtLon(r.moon_lon_onset)} at onset; crises at ` +
      r.stations.filter(s => s.kind === "crisis").map(s => `${s.arc_deg}° (day ${fnum(s.days_after_onset, 1)}, ${s.date_local})`).join(", ") +
      `; Moon by Meeus ch. 47 with ΔT (browser ephemeris), aspect orb ${fnum(orb, 1)}°, Sun computed${Object.keys(fixed).length ? ", " + Object.keys(fixed).join(", ") + " held fixed" : ""}; scheme after Galen, De diebus decretoriis III.`);
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = errorHtml(e);
  }
}

function runCtCosmology() {
  const out = document.getElementById("ct-cos-out");
  try {
    const par = parseStrictFloat(document.getElementById("ct-cos-par").value, "Comet parallax", 0, 5400, false, true);
    const upper = String(document.getElementById("ct-cos-kind").value || "upper") !== "exact";
    const starLim = parseStrictFloat(document.getElementById("ct-cos-star").value, "Stellar parallax limit", 0.001, 600, true, true);
    const comet = cometParallaxSphereTestJS(par, upper);
    const mars = marsSunOrbitIntersectionJS();
    const stars = annualStellarParallaxBoundJS(starLim);
    const rows = compareCosmologicalDistancesJS();
    const gaps = ptolemaicSphereContiguityJS();
    const n0 = x => Number.isFinite(x) ? Math.round(x).toLocaleString("en-US") : "—";
    let html = `<div class="callout ${comet.supralunar ? "ok" : ""}"><strong>Comet at ${fnum(par, 1)}′ parallax:</strong> ${escHtml(comet.verdict)} (top of the lunar shell: ${fnum(comet.moon_shell_top_re, 2)} Earth radii = ${fnum(comet.moon_shell_top_parallax_arcmin, 1)}′).</div>`;
    html += `<div class="table-wrap"><table><thead><tr><th>Body</th><th>Ptolemy shell (Earth radii)</th><th>Copernicus radius (AU)</th><th>Copernican Earth distance (Earth radii)</th><th>Modern mean (Earth radii)</th></tr></thead><tbody>`;
    rows.forEach(r => {
      const cop = r.copernicus_geo_min_re === null ? "—" : `${n0(r.copernicus_geo_min_re)}–${n0(r.copernicus_geo_max_re)}`;
      html += `<tr><td>${escHtml(r.body)}</td><td class="mono">${trimNum(r.ptolemy_min_re)}–${trimNum(r.ptolemy_max_re)}</td><td class="mono">${r.copernicus_radius_au === null ? "—" : fnum(r.copernicus_radius_au, 4)}${Number.isFinite(r.copernicus_ratio_error) ? ` (${fsgn(100 * r.copernicus_ratio_error, 1)}%)` : ""}</td><td class="mono">${cop}</td><td class="mono">${n0(r.modern_mean_re)}</td></tr>`;
    });
    html += `</tbody></table></div>`;
    html += `<div class="table-wrap"><table><thead><tr><th>Inner shell</th><th>Outer shell</th><th>Gap (Earth radii)</th><th>Contiguous</th></tr></thead><tbody>`;
    gaps.forEach(g => { html += `<tr><td>${escHtml(g.inner)}</td><td>${escHtml(g.outer)}</td><td class="mono">${fnum(g.gap_re, 2)}</td><td>${g.contiguous ? "yes" : "no"}</td></tr>`; });
    html += `</tbody></table></div>`;
    html += `<p class="note"><strong>Tycho's test:</strong> Mars circling the Sun at ${fnum(mars.r_mars_au, 4)} AU comes within ${fnum(mars.mars_least_distance_au, 4)} AU of the Earth, nearer than the Sun; the two paths ${mars.orbits_intersect ? "cross, so no solid spheres can carry both" : "do not cross"}. <strong>Stellar parallax:</strong> below ${fnum(starLim, 2)}′ the Copernican stars lie beyond ${n0(stars.min_star_distance_au)} AU = ${n0(stars.min_star_distance_re)} Earth radii, ${fnum(stars.ratio_to_ptolemy_star_sphere, 0)}× Ptolemy's star sphere.</p>`;
    html += footnoteHtml(`${FOOTNOTE_TAG}, world-system comparison: comet horizontal parallax ${fnum(par, 1)}′ (${upper ? "upper bound" : "measured"}) gives ${comet.distance_kind} ${n0(comet.distance_re)} Earth radii, ${comet.ptolemaic_region} region; Ptolemaic shells after Goldstein's reconstruction of the Planetary Hypotheses (1967), Copernican radii from De revolutionibus V and IV.19 (Earth–Sun 1142 Earth radii), Tycho's Mars–Sun intersection ${mars.orbits_intersect ? "confirmed" : "not found"}; annual stellar parallax below ${fnum(starLim, 2)}′ requires stars beyond ${n0(stars.min_star_distance_re)} Earth radii.`);
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = errorHtml(e);
  }
}

function loadCtPreset(key) {
  const p = COURTS_PRESETS_JS[key];
  if (!p) return;
  ["year", "month", "day"].forEach(k => { document.getElementById(`ct-hr-${k}`).value = String(p[k]); });
  document.getElementById("ct-hr-hour").value = String(+p.hour.toFixed(4));
  document.getElementById("ct-hr-lat").value = String(+p.lat.toFixed(4));
  document.getElementById("ct-hr-lon").value = String(+p.lon.toFixed(4));
  document.getElementById("ct-hr-cal").value = p.cal;
  runCtHours();
}

/* --- v1.1 TAB 11: DE SPHAERA, NOTEWORTHY CITIES & BABYLONIAN ZODIAC --- */
function populateCitySelects() {
  const opts = NOTEWORTHY_CITIES_JS.map(c =>
    `<option value="${escHtml(c.name)}">${escHtml(c.name)} (${escHtml(c.historical_name)} · ${escHtml(c.tradition.replace(/_/g, " "))})</option>`
  ).join("");
  [["sph-city-a", "Alexandria"], ["sph-city-b", "Babylon"]].forEach(([id, def]) => {
    const el = document.getElementById(id);
    if (!el) return;
    const keep = el.value;
    el.innerHTML = opts;
    el.value = keep || def;
  });
}

function runSphClime() {
  const out = document.getElementById("sph-clime-out");
  try {
    const eps = parseAngleLoose(document.getElementById("sph-eps").value, "Obliquity ε");
    if (!(eps > 0 && eps < 45)) throw new Error(`Obliquity ε must lie in (0, 45), got ${eps}.`);
    const hrsRaw = String(document.getElementById("sph-hours").value ?? "").trim();
    let lat;
    if (hrsRaw !== "") {
      const hrs = parseStrictFloat(hrsRaw, "Longest day (h)", 12, 24);
      lat = latFromMaxDaylightJS(hrs, eps);
    } else {
      lat = parseStrictFloat(document.getElementById("sph-lat").value, "Latitude φ", -90, 90);
    }
    const alt = parseStrictFloat(document.getElementById("sph-alt").value, "Altitude h", 0, 90);
    const gnom = parseStrictFloat(document.getElementById("sph-gnomon").value, "Gnomon parts", 0.1, 1000);
    const maxH = maxDaylightHoursJS(lat, eps), minH = minDaylightHoursJS(lat, eps);
    const cls = classifyClimeJS(lat, eps);
    const gn = gnomonShadowsJS(alt, gnom);
    const sol = solstitialEquinoctialShadowsJS(lat, eps, gnom);
    const bands = computeSacroboscoClimesJS(eps);
    const fmtSh = v => v === null ? "∞" : `${fnum(v, 2)} (${formatSexagJS(v, 1)})`;
    const rows = bands.map(b => `<tr${cls.clime_number === b.number ? ' class="row-current"' : ""}>` +
      `<td class="mono">${escHtml(b.roman)}</td><td><strong>${escHtml(b.name)}</strong> (${escHtml(b.landmark)})</td>` +
      `<td class="mono">${fnum(b.mid_hours, 1)} h (${fnum(b.south_hours, 2)}–${fnum(b.north_hours, 2)})</td>` +
      `<td class="mono">${fnum(b.south_lat_deg, 2)}° – ${fnum(b.north_lat_deg, 2)}°</td>` +
      `<td class="mono">${fnum(b.mid_lat_deg, 2)}° N</td><td class="mono">${fnum(b.width_deg, 2)}° (${fnum(b.width_alfraganus_miles, 0)} mi)</td></tr>`).join("");
    const climeLabel = cls.clime ? `Clime ${cls.clime.roman} — ${cls.clime_name}` : cls.zone.replace(/_/g, " ");
    const fn = `${FOOTNOTE_TAG}, De sphaera climata & gnomon shadows: φ = ${latLabel(lat)}, ε = ${fnum(eps, 4)}° (${formatSexagJS(eps, 2)}); longest day ${fnum(maxH, 3)} h (${_sphFormatHmJS(maxH)}), shortest ${fnum(minH, 3)} h; Sacrobosco zone ${climeLabel}; gnomon (${gnom} parts) at h = ${fnum(alt, 1)}° gives umbra recta ${gn.umbra_recta === null ? "infinite" : fnum(gn.umbra_recta, 3)}, umbra versa ${gn.umbra_versa === null ? "infinite" : fnum(gn.umbra_versa, 3)}; noon shadows (summer / equinox / winter): ${fmtSh(sol.summer_solstice_shadow)} / ${fmtSh(sol.equinox_shadow)} / ${fmtSh(sol.winter_solstice_shadow)}.`;
    out.innerHTML = `<div class="callout ok"><strong>φ = ${latLabel(lat)}</strong>${hrsRaw !== "" ? ` (inverted from ${escHtml(hrsRaw)} h)` : ""} · <strong>Longest / Shortest Day:</strong> <code>${_sphFormatHmJS(maxH)}</code> / <code>${_sphFormatHmJS(minH)}</code> · <strong>Sacrobosco:</strong> <code>${escHtml(climeLabel)}</code><br>` +
      `<strong>Gnomon (${gnom}p at h = ${fnum(alt, 1)}°):</strong> <em>umbra recta</em> <code>${fmtSh(gn.umbra_recta)}</code> · <em>umbra versa</em> <code>${fmtSh(gn.umbra_versa)}</code> · <strong>Noon shadows (${escHtml(sol.shadow_zone)}):</strong> SS <code>${fmtSh(sol.summer_solstice_shadow)}</code> (${escHtml(sol.summer_solstice_shadow_dir)}), Eq <code>${fmtSh(sol.equinox_shadow)}</code>, WS <code>${fmtSh(sol.winter_solstice_shadow)}</code></div>` +
      `<h3>Sacrobosco's Seven <em>Climata</em> (<em>De sphaera</em> Ch. 3, ε = ${escHtml(formatSexagJS(eps, 2))})</h3>` +
      `<div class="table-wrap"><table><thead><tr><th>Clime</th><th>Name &amp; Landmark</th><th>Daylight Band</th><th>Latitude Span</th><th>Midpoint</th><th>Width (al-Farghānī mi)</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function runSphParallels() {
  const out = document.getElementById("sph-parallels-out");
  try {
    const eps = parseAngleLoose(document.getElementById("sph-eps").value, "Obliquity ε");
    if (!(eps > 0 && eps < 45)) throw new Error(`Obliquity ε must lie in (0, 45), got ${eps}.`);
    const pars = ptolemyAlmagestParallelsJS(eps);
    const fmtS = v => v === null ? "—" : fnum(v, 2);
    const rows = pars.map(p => `<tr><td class="mono">${p.index}</td><td>${escHtml(p.name)}</td><td class="mono">${escHtml(p.daylight_hm)}</td>` +
      `<td class="mono">${fnum(p.latitude_deg, 3)}°</td><td class="mono">${fnum(p.almagest_latitude_deg, 2)}°</td><td>${escHtml(p.shadow_zone)}</td>` +
      `<td class="mono">${fmtS(p.summer_solstice_shadow_60)} / ${fmtS(p.equinox_shadow_60)} / ${fmtS(p.winter_solstice_shadow_60)}</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, Ptolemy's Almagest II.6 sequence of ${pars.length} parallels at ε = ${formatSexagJS(eps, 2)} (${fnum(eps, 4)}°): Equator (12h00m) through Arctic Circle (24h00m, ${fnum(pars[32].latitude_deg, 3)}°) and six polar-day parallels to the North Pole, with 60-part gnomon noon shadow lengths.`;
    out.innerHTML = `<h3>Ptolemy's 39 <em>Almagest</em> II.6 Parallels (60p Gnomon Shadows)</h3>` +
      `<div class="table-wrap"><table><thead><tr><th>#</th><th>Parallel</th><th>Max Day</th><th>Exact φ</th><th><em>Almagest</em> φ</th><th>Zone</th><th>60p Shadows (SS / Eq / WS)</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function runSphCity() {
  const out = document.getElementById("sph-city-out");
  try {
    const aName = document.getElementById("sph-city-a").value;
    const bName = document.getElementById("sph-city-b").value;
    const mode = document.getElementById("sph-city-mode").value || "historical";
    const res = cityMeridianOffsetJS(aName, bName, mode);
    const altMode = mode === "historical" ? "modern" : "historical";
    const alt = cityMeridianOffsetJS(aName, bName, altMode);
    const ca = getCityJS(aName), cb = getCityJS(bName);
    const fn = `${FOOTNOTE_TAG}, Noteworthy Cities meridian offset (${mode}): ${res.city_a} to ${res.city_b}, Δλ = ${fsgn(res.delta_lon_deg, 3)}° (${res.time_offset_hms} noon shift; ${altMode} Δλ = ${fsgn(alt.delta_lon_deg, 3)}°, ${alt.time_offset_hms}). Sources: ${ca.source_citation}; ${cb.source_citation}.`;
    out.innerHTML = `<div class="callout ${res.same_prime_meridian ? "ok" : ""}"><strong>${escHtml(res.city_a)} → ${escHtml(res.city_b)} (${escHtml(mode)}):</strong> ` +
      `Δλ = <code>${fsgn(res.delta_lon_deg, 2)}°</code> · <strong>Noon shift:</strong> <code>${escHtml(res.time_offset_hms)}</code> (${fsgn(res.delta_hours, 3)} h)<br>` +
      `${escHtml(res.note)} (Contrast ${escHtml(altMode)}: <code>${fsgn(alt.delta_lon_deg, 2)}°</code>, <code>${escHtml(alt.time_offset_hms)}</code>.)</div>` +
      `<div class="table-wrap"><table><thead><tr><th>City</th><th>Historical Name</th><th>Hist. λ / φ</th><th>Prime Meridian</th><th>Modern λ / φ</th><th>Max Day</th><th>Primary Source</th></tr></thead><tbody>` +
      [ca, cb].map(c => `<tr><td><strong>${escHtml(c.name)}</strong></td><td>${escHtml(c.historical_name)}</td>` +
        `<td class="mono">${escHtml(formatSexagJS(c.historical_lon_deg, 1))} / ${escHtml(formatSexagJS(c.historical_lat_deg, 1))}</td>` +
        `<td class="mono">${escHtml(c.prime_meridian)}</td><td class="mono">${fnum(c.modern_lon_deg, 2)}° / ${fnum(c.modern_lat_deg, 2)}°</td>` +
        `<td class="mono">${escHtml(c.max_daylight_hm)}</td><td>${escHtml(c.source_citation)}</td></tr>`).join("") +
      `</tbody></table></div>` + footnoteHtml(fn);
    const astLatEl = document.getElementById("ast-lat");
    const astOutEl = document.getElementById("sph-astrolabe-out");
    if (astLatEl && astOutEl) {
      const cityLat = mode === "historical" ? ca.historical_lat_deg : ca.modern_lat_deg;
      if (Number.isFinite(cityLat) && cityLat > 0 && cityLat < 66) {
        astLatEl.value = String(+cityLat.toFixed(2));
        runSphAstrolabe(ca.name);
      }
    }
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function runSphStretch() {
  const out = document.getElementById("sph-stretch-out");
  try {
    const rep = analyzePtolemaicLongitudeStretchJS("Alexandria", false);
    const rows = rep.residuals.map(r => `<tr${Math.abs(r.residual_deg) >= 3.0 ? ' class="row-outlier"' : ""}><td>${escHtml(r.city)}</td>` +
      `<td class="mono">${fsgn(r.modern_delta_lon_deg, 2)}°</td><td class="mono">${fsgn(r.ptolemaic_delta_lon_deg, 2)}°</td>` +
      `<td class="mono">${fsgn(r.predicted_ptolemaic_delta_deg, 2)}°</td><td class="mono">${fsgn(r.residual_deg, 2)}°</td>` +
      `<td class="mono">${r.local_stretch_ratio === null ? "—" : fnum(r.local_stretch_ratio, 3) + "×"}</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, Ptolemaic Mediterranean longitude-stretch regression (Halma 1822 Handy Tables, n = ${rep.n_cities} cities anchored at ${rep.anchor}): OLS slope ${fnum(rep.slope, 4)}× (origin-anchored ${fnum(rep.anchored_slope, 4)}×), intercept ${fsgn(rep.intercept_deg, 2)}°, R² = ${fnum(rep.r_squared, 5)}, RMS residual ${fnum(rep.rms_residual_deg, 2)}° (cf. Eratosthenes/Posidonius 700/500 = 1.40×).`;
    out.innerHTML = `<div class="callout ok"><strong>Ptolemaic Longitude Elongation (n = ${rep.n_cities}, anchor ${escHtml(rep.anchor)}):</strong> ` +
      `OLS slope <code>${fnum(rep.slope, 4)}×</code> · origin-anchored <code>${fnum(rep.anchored_slope, 4)}×</code> · <strong>R²:</strong> <code>${fnum(rep.r_squared, 5)}</code> · <strong>RMS:</strong> <code>${fnum(rep.rms_residual_deg, 2)}°</code></div>` +
      `<div class="table-wrap"><table><thead><tr><th>City</th><th>Modern Δλ</th><th>Ptolemy Δλ</th><th>OLS Pred.</th><th>Residual</th><th>Ratio</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function runBabSystem() {
  const out = document.getElementById("bab-sys-out");
  try {
    const key = document.getElementById("bab-model").value;
    const steps = parseStrictInt(document.getElementById("bab-steps").value, "Steps", 1, 60);
    const rawStart = String(document.getElementById("bab-start").value ?? "").trim();
    if (key in SYSTEM_A_MODELS_JS) {
      const m = SYSTEM_A_MODELS_JS[key];
      const lon0 = /[A-Za-z♈-♓]/.test(rawStart) ? parseLon(rawStart) : parseManuscriptValueJS(rawStart, "Start longitude");
      const seq = systemASeriesJS(lon0, m.zones, steps);
      const P = systemAPeriodJS(m.zones);
      const rows = seq.map((v, i) => {
        const diff = i === 0 ? "—" : `${fnum(norm360(v - seq[i - 1]), 3)}° (${formatSexagJS(norm360(v - seq[i - 1]), 2)})`;
        return `<tr><td class="mono">${i}</td><td class="mono"><strong>${escHtml(fmtLon(v))}</strong></td><td class="mono">${escHtml(formatSexagJS(v, 2))}</td><td class="mono">${escHtml(diff)}</td></tr>`;
      }).join("");
      const fn = `${FOOTNOTE_TAG}, ${m.name}: start ${fmtLon(lon0)}, ${steps} synodic steps; exact period P = ${m.period_fraction} = ${m.period_sexag} (${fnum(P, 6)}); final position ${fmtLon(seq[seq.length - 1])}.`;
      out.innerHTML = `<div class="callout ok"><strong>${escHtml(m.name)}</strong> · Period <code>P = ${escHtml(m.period_fraction)} = ${escHtml(m.period_sexag)}</code> (${fnum(P, 5)}) · Mean synodic arc <code>${fnum(360 / P, 3)}°</code></div>` +
        `<div class="table-wrap"><table><thead><tr><th>Step</th><th>Zodiac Longitude</th><th>Sexagesimal (°)</th><th>Δλ</th></tr></thead><tbody>${rows}</tbody></table></div>` + footnoteHtml(fn);
    } else if (key in ZIGZAG_SPECS_JS) {
      const sp = ZIGZAG_SPECS_JS[key];
      let v0 = parseManuscriptValueJS(rawStart, "Start value");
      if (v0 < sp.m || v0 > sp.M) v0 = 0.5 * (sp.m + sp.M);
      const seq = systemBZigzagSeriesJS(v0, 1, sp.m, sp.M, sp.d, steps + 1);
      const P = 2.0 * (sp.M - sp.m) / sp.d;
      const rows = seq.map(r => `<tr><td class="mono">${r.index}</td><td class="mono"><strong>${escHtml(formatSexagJS(r.value, 2))}</strong></td><td class="mono">${fnum(r.value, 4)}</td><td>${r.direction > 0 ? "ascending (+)" : "descending (−)"}</td></tr>`).join("");
      const fn = `${FOOTNOTE_TAG}, ${sp.name}: m = ${formatSexagJS(sp.m, 3)}, M = ${formatSexagJS(sp.M, 3)}, d = ${formatSexagJS(sp.d, 2)}, exact period P = ${sp.period_fraction} (${fnum(P, 5)}); ${steps + 1} rows from ${formatSexagJS(v0, 2)}.`;
      out.innerHTML = `<div class="callout ok"><strong>${escHtml(sp.name)}</strong> · m = <code>${escHtml(formatSexagJS(sp.m, 2))}</code>, M = <code>${escHtml(formatSexagJS(sp.M, 2))}</code>, d = <code>${escHtml(formatSexagJS(sp.d, 2))}</code> · Period <code>P = ${escHtml(sp.period_fraction)}</code> (${fnum(P, 4)} ${escHtml(sp.unit)})</div>` +
        `<div class="table-wrap"><table><thead><tr><th>Step</th><th>Sexagesimal</th><th>Decimal</th><th>Branch</th></tr></thead><tbody>${rows}</tbody></table></div>` + footnoteHtml(fn);
    } else { throw new Error(`Unknown Babylonian model "${key}".`); }
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function runBabAnaphora() {
  const out = document.getElementById("bab-anaph-out");
  try {
    const scheme = document.getElementById("bab-anaph-scheme").value;
    const sunRaw = String(document.getElementById("bab-anaph-sun").value ?? "").trim();
    const sunLon = /[A-Za-z♈-♓]/.test(sunRaw) ? parseLon(sunRaw) : parseManuscriptValueJS(sunRaw, "Sun longitude");
    const hrs = parseStrictFloat(document.getElementById("bab-anaph-hrs").value, "Hours since sunrise", 0, 24);
    const sch = babylonianRisingTimesJS(scheme);
    const asc = ascendantFromAnaphoraJS(sunLon, hrs, sch);
    const cmp = compareAnaphoraToSphericalJS(sch);
    const rows = cmp.signs.map(s => `<tr><td>${escHtml(s.sign)}</td><td class="mono">${escHtml(formatSexagJS(s.anaphora_us, 2))} UŠ (${fnum(s.anaphora_us, 2)}°)</td>` +
      `<td class="mono">${fnum(s.spherical_us, 2)}°</td><td class="mono">${fsgn(s.residual_us, 2)}°</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, Babylonian/Greco-Egyptian anaphora (${sch.name}, total ${fnum(sch.total_us, 1)} UŠ): Sun ${fmtLon(sunLon)}, +${fnum(hrs, 2)} h gives linear Ascendant ${asc.asc_formatted} vs. spherical ${asc.spherical_asc_formatted} at φ = ${fnum(asc.spherical_lat_deg, 2)}° N (Δ = ${fsgn(asc.residual_deg, 2)}°); 12-sign RMS vs. spherical ${fnum(cmp.rms_residual_us, 2)} UŠ.`;
    out.innerHTML = `<div class="callout ok"><strong>${escHtml(sch.name)}</strong> (<code>M:m = ${escHtml(sch.ratio_label)}</code>, total <code>${fnum(sch.total_us, 1)} UŠ</code>)<br>` +
      `<strong>Linear Ascendant:</strong> <code>${escHtml(asc.asc_formatted)}</code> · <strong>Spherical (φ = ${fnum(asc.spherical_lat_deg, 2)}° N):</strong> <code>${escHtml(asc.spherical_asc_formatted)}</code> · <strong>Δ:</strong> <code>${fsgn(asc.residual_deg, 2)}°</code> · <strong>12-sign RMS:</strong> <code>${fnum(cmp.rms_residual_us, 2)} UŠ</code></div>` +
      `<div class="table-wrap"><table><thead><tr><th>Sign</th><th>Anaphora (UŠ)</th><th>Spherical OA</th><th>Linear − Spherical</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function runBabDodekatemoria() {
  const out = document.getElementById("bab-dod-out");
  try {
    const baseRaw = String(document.getElementById("bab-dod-base").value ?? "").trim();
    const baseLon = /[A-Za-z♈-♓]/.test(baseRaw) ? parseLon(baseRaw) : parseManuscriptValueJS(baseRaw, "Base longitude");
    const targRaw = String(document.getElementById("bab-dod-target").value ?? "").trim();
    const orb = parseStrictFloat(document.getElementById("bab-dod-orb").value, "Orb", 0, 30);
    const p12 = dodekatemoria12JS(baseLon), p13 = dodekatemoria13JS(baseLon);
    const degIn = norm360(baseLon) % 30.0;
    let idHtml = "", idNote = "";
    if (targRaw !== "") {
      const targLon = /[A-Za-z♈-♓]/.test(targRaw) ? parseLon(targRaw) : parseManuscriptValueJS(targRaw, "Target longitude");
      const id = identifyDodekatemoriaSchemeJS(baseLon, targLon, orb);
      const bcls = id.verdict === "x13" || id.verdict === "x12" ? "ok" : (id.verdict === "ambiguous" ? "cursive" : "rasm");
      idHtml = ` · <strong>Target ${escHtml(fmtLon(targLon))}:</strong> <span class="badge ${bcls}">${escHtml(id.verdict)}</span> (${escHtml(id.note)})`;
      idNote = ` Target ${fmtLon(targLon)} → verdict ${id.verdict} (${id.note}).`;
    }
    const fn = `${FOOTNOTE_TAG}, dodekatemoria solver for ${fmtLon(baseLon)} (${fnum(degIn, 2)}° in sign): Hellenistic ×12 = ${fmtLon(p12)}, Babylonian/Kalendartext ×13 = ${fmtLon(p13)} (separation ${fnum(Math.abs(signedDiff(p13, p12)), 2)}°).${idNote}`;
    out.innerHTML = `<div class="callout ok"><strong>Base:</strong> <code>${escHtml(fmtLon(baseLon))}</code> · <strong>×12 (Hellenistic):</strong> <code>${escHtml(fmtLon(p12))}</code> · <strong>×13 (Babylonian <em>Kalendartext</em>):</strong> <code>${escHtml(fmtLon(p13))}</code> (sep. <code>${fnum(degIn, 2)}°</code>)${idHtml}</div>` +
      `<div class="table-wrap"><table><thead><tr><th>Scheme</th><th>Rule</th><th>Longitude</th><th>Decimal</th></tr></thead><tbody>` +
      `<tr><td>Hellenistic ×12</td><td class="mono">sign_start + 12 · d</td><td class="mono"><strong>${escHtml(fmtLon(p12))}</strong></td><td class="mono">${fnum(p12, 4)}°</td></tr>` +
      `<tr><td>Babylonian ×13 (<em>Kalendartext</em>)</td><td class="mono">lon + 12 · d</td><td class="mono"><strong>${escHtml(fmtLon(p13))}</strong></td><td class="mono">${fnum(p13, 4)}°</td></tr>` +
      `</tbody></table></div>` + footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function loadSphClimePreset(key) {
  const p = SPHAERA_PRESETS_JS.clime[key]; if (!p) return;
  document.getElementById("sph-lat").value = p.lat;
  document.getElementById("sph-hours").value = p.hours;
  document.getElementById("sph-eps").value = p.eps;
  document.getElementById("sph-alt").value = p.alt;
  document.getElementById("sph-gnomon").value = p.gnomon;
  runSphClime();
}
function loadSphCityPreset(key) {
  const p = SPHAERA_PRESETS_JS.cities[key]; if (!p) return;
  document.getElementById("sph-city-a").value = p.a;
  document.getElementById("sph-city-b").value = p.b;
  document.getElementById("sph-city-mode").value = p.mode;
  runSphCity();
}
function loadBabPreset(key) {
  const p = SPHAERA_PRESETS_JS.babylonian[key]; if (!p) return;
  if (p.model) {
    document.getElementById("bab-model").value = p.model;
    document.getElementById("bab-start").value = p.start;
    document.getElementById("bab-steps").value = p.steps;
    runBabSystem();
  } else if (p.scheme) {
    document.getElementById("bab-anaph-scheme").value = p.scheme;
    document.getElementById("bab-anaph-sun").value = p.sun;
    document.getElementById("bab-anaph-hrs").value = p.hrs;
    runBabAnaphora();
  } else if (p.base) {
    document.getElementById("bab-dod-base").value = p.base;
    document.getElementById("bab-dod-target").value = p.target;
    document.getElementById("bab-dod-orb").value = p.orb;
    runBabDodekatemoria();
  }
}

/* --- v1.2 STEREOGRAPHIC ASTROLABE PLATE & MERCATOR CARTOGRAPHY (sidera.mercator) --- */
function runSphAstrolabe(cityLabel = "") {
  const out = document.getElementById("sph-astrolabe-out");
  if (!out) return;
  try {
    const lat = parseStrictFloat(document.getElementById("ast-lat").value, "Tympan latitude φ", 0.5, 66.0);
    const eps = parseAngleLoose(document.getElementById("ast-eps").value, "Obliquity ε");
    if (!(eps > 0 && eps < 45)) throw new Error(`Obliquity ε must lie in (0, 45), got ${eps}.`);
    if (lat >= 90.0 - eps) throw new Error(`Latitude φ (${lat}°) must lie south of the Arctic Circle (${fnum(90 - eps, 2)}°).`);
    const par = astrolabeParallelRadiiJS(100.0, eps);
    const ecl = astrolabeEclipticCircleJS(100.0, eps);
    const hor = astrolabeAlmucantarCircleJS(0.0, lat, 100.0);
    const alm30 = astrolabeAlmucantarCircleJS(30.0, lat, 100.0);
    const alm60 = astrolabeAlmucantarCircleJS(60.0, lat, 100.0);
    const pv = astrolabeAzimuthCircleJS(90.0, lat, 100.0);
    const titleStr = cityLabel ? `${cityLabel} · φ = ${fnum(lat, 2)}° N · ε = ${fnum(eps, 2)}°` : `Tympan · φ = ${fnum(lat, 2)}° N · ε = ${fnum(eps, 2)}°`;
    const box = astrolabeBoxHtml(lat, eps, {
      title: titleStr,
      caption: `Ptolemaic south-pole stereographic projection (R_Eq = 100): r_Can = ${fnum(par.r_cancer, 3)}, r_Cap = ${fnum(par.r_capricorn, 3)}, r_Can·r_Cap − R_Eq² = ${par.product_identity_err.toExponential(1)}.`,
    });
    const rows = [
      ["Tropic of Cancer (+ε)", "0.000", fnum(par.r_cancer, 4), "r_Eq · tan((90° − ε)/2)"],
      ["Celestial Equator (0°)", "0.000", fnum(par.r_equator, 4), "Reference radius R_Eq = 100"],
      ["Tropic of Capricorn (−ε)", "0.000", fnum(par.r_capricorn, 4), "r_Can · r_Cap = r_Eq²"],
      ["Ecliptic Rete Circle", fnum(ecl.center_y, 4), fnum(ecl.radius, 4), "(r_Cap ± r_Can)/2"],
      ["Horizon (alt = 0°)", fnum(hor.center_y, 4), fnum(hor.radius, 4), "y_c = R_Eq cot φ, r = R_Eq csc φ"],
      ["Almucantar 30°", fnum(alm30.center_y, 4), fnum(alm30.radius, 4), "R_Eq cos φ / (sin φ + sin 30°)"],
      ["Almucantar 60°", fnum(alm60.center_y, 4), fnum(alm60.radius, 4), "R_Eq cos φ / (sin φ + sin 60°)"],
      ["Prime Vertical (az = 90°)", fnum(pv.center_y, 4), fnum(pv.radius, 4), "Center on y = −R_Eq tan φ"],
    ].map(([n, yc, r, note]) => `<tr><td>${escHtml(n)}</td><td class="mono">${escHtml(yc)}</td><td class="mono">${escHtml(r)}</td><td>${escHtml(note)}</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, stereographic planispheric astrolabe tympan at φ = ${latLabel(lat)}, ε = ${fnum(eps, 4)}° (R_Eq = 100): r_Can = ${fnum(par.r_cancer, 4)}, r_Cap = ${fnum(par.r_capricorn, 4)} (Planisphaerium identity error ${par.product_identity_err.toExponential(1)}); ecliptic rete center y = ${fnum(ecl.center_y, 4)}, r = ${fnum(ecl.radius, 4)}; horizon center y = ${fnum(hor.center_y, 4)}, r = ${fnum(hor.radius, 4)}; prime vertical center y = ${fnum(pv.center_y, 4)}, r = ${fnum(pv.radius, 4)}.`;
    out.innerHTML = `<div class="callout ok"><strong>${escHtml(titleStr)}</strong> · <code>r<sub>Can</sub> = ${fnum(par.r_cancer, 3)}</code> · <code>r<sub>Cap</sub> = ${fnum(par.r_capricorn, 3)}</code> · <code>r<sub>Can</sub>·r<sub>Cap</sub> = ${fnum(par.r_cancer * par.r_capricorn, 6)}</code> · Horizon <code>r = ${fnum(hor.radius, 2)}</code></div>` +
      box +
      `<div class="table-wrap"><table><thead><tr><th>Astrolabe Circle (R_Eq = 100)</th><th>Center y_c</th><th>Radius r</th><th>Planisphaerium Formula</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function loadAstPreset(key) {
  const p = SPHAERA_PRESETS_JS.astrolabe && SPHAERA_PRESETS_JS.astrolabe[key];
  if (!p) return;
  document.getElementById("ast-lat").value = p.lat;
  document.getElementById("ast-eps").value = p.eps;
  runSphAstrolabe(p.label.split(" (")[0]);
}

function runSphMercator() {
  const out = document.getElementById("sph-mercator-out");
  if (!out) return;
  try {
    const lat1 = parseStrictFloat(document.getElementById("mer-lat1").value, "Origin latitude φ₁", -85, 85);
    const lon1 = parseStrictFloat(document.getElementById("mer-lon1").value, "Origin longitude λ₁", -180, 180);
    const lat2 = parseStrictFloat(document.getElementById("mer-lat2").value, "Destination latitude φ₂", -85, 85);
    const lon2 = parseStrictFloat(document.getElementById("mer-lon2").value, "Destination longitude λ₂", -180, 180);
    const lox = loxodromeCourseJS(lat1, lon1, lat2, lon2);
    const ort = orthodromeCourseJS(lat1, lon1, lat2, lon2);
    const w1 = wrightMeridionalPartsJS(lat1, 1.0);
    const w2 = wrightMeridionalPartsJS(lat2, 1.0);
    const rows = [
      ["Mercator Loxodrome (Rhumb Line)", `${fnum(lox.bearing_deg, 2)}° (constant)`, `${fnum(lox.distance_km, 2)} km`, `${fnum(lox.distance_nm, 2)} nmi`],
      ["Great-Circle Orthodrome", `${fnum(ort.initial_bearing_deg, 2)}° → ${fnum(ort.final_bearing_deg, 2)}°`, `${fnum(ort.distance_km, 2)} km`, `${fnum(ort.distance_nm, 2)} nmi`],
      ["Loxodrome Excess (Rhumb − Great Circle)", "—", `${fsgn(ort.loxodrome_excess_km, 2)} km`, `${fnum(ort.distance_km > 0 ? 100 * ort.loxodrome_excess_km / ort.distance_km : 0, 3)}%`],
    ].map(([m, b, km, nm]) => `<tr><td><strong>${escHtml(m)}</strong></td><td class="mono">${escHtml(b)}</td><td class="mono">${escHtml(km)}</td><td class="mono">${escHtml(nm)}</td></tr>`).join("");
    const wRows = [
      [`Origin φ₁ = ${latLabel(lat1)}`, fnum(w1.exact_parts, 3), fnum(w1.wright_parts, 3), fsgn(w1.diff_parts, 4)],
      [`Destination φ₂ = ${latLabel(lat2)}`, fnum(w2.exact_parts, 3), fnum(w2.wright_parts, 3), fsgn(w2.diff_parts, 4)],
    ].map(([l, ex, wr, df]) => `<tr><td>${escHtml(l)}</td><td class="mono">${escHtml(ex)}′</td><td class="mono">${escHtml(wr)}′</td><td class="mono">${escHtml(df)}′</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, Mercator (1569) conformal loxodrome vs. orthodrome (${latLabel(lat1)}, ${fnum(lon1, 2)}° E → ${latLabel(lat2)}, ${fnum(lon2, 2)}° E): constant rhumb bearing ${fnum(lox.bearing_deg, 2)}°, distance ${fnum(lox.distance_km, 2)} km (${fnum(lox.distance_nm, 2)} nmi) vs. great-circle ${fnum(ort.distance_km, 2)} km (excess ${fsgn(ort.loxodrome_excess_km, 2)} km); meridional parts at φ₁ exact ${fnum(w1.exact_parts, 2)}′ vs. Edward Wright (1599) 1′-secant sum ${fnum(w1.wright_parts, 2)}′ (Δ = ${fsgn(w1.diff_parts, 3)}′).`;
    out.innerHTML = `<div class="callout ok"><strong>Loxodrome Bearing:</strong> <code>${fnum(lox.bearing_deg, 2)}°</code> · <strong>Rhumb:</strong> <code>${fnum(lox.distance_km, 1)} km</code> vs. <strong>Orthodrome:</strong> <code>${fnum(ort.distance_km, 1)} km</code> (excess <code>${fsgn(ort.loxodrome_excess_km, 2)} km</code>) · <strong>Δ Meridional Parts:</strong> <code>${fsgn(lox.delta_meridional_parts, 2)}′</code></div>` +
      `<div class="table-wrap"><table><thead><tr><th>Course</th><th>Bearing</th><th>Distance (km)</th><th>Nautical Miles / %</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      `<div class="table-wrap"><table><thead><tr><th>Meridional Parts (1′ step)</th><th>Exact ln tan(π/4 + φ/2)</th><th>Wright (1599) ∑ sec(k′)</th><th>Wright − Exact</th></tr></thead><tbody>${wRows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

/* --- v1.3 125-CHART HISTORICAL SYLLOGE EXPLORER (SIDERA_CORPUS_V1, 8-ENGINE EPHEMERIS) --- */
const CORPUS_TRAD_LABELS_JS = {
  babylonian: "Babylonian",
  hellenistic_greek: "Hellenistic Greek",
  byzantine: "Byzantine",
  perso_arabic: "Perso-Arabic",
  medieval_latin: "Medieval Latin",
  renaissance_latin: "Renaissance Latin",
};
const CORPUS_EPHEM_LABELS_JS = {
  almagest: "Almagest",
  handy_tables: "Handy Tables",
  al_battani: "al-Battānī",
  toledan: "Toledan (1080)",
  alfonsine: "Alfonsine 1483",
  prutenic: "Prutenic 1551",
  rudolphine: "Rudolphine (1627)",
  swiss: "Modern (Swiss)",
};
let SELECTED_CORPUS_ID = null;
let LAST_CORPUS_DISHAS = "";

function encodeCorpusNumeralJS(degInt, script) {
  const v = Math.max(0, Math.min(59, Math.floor(Number(degInt) || 0)));
  if (script === "greek") return greekEncode(v);
  if (script === "latin") return romanEncode(v);
  if (script === "arabic") return toAbjad(v)[0];
  if (script === "cuneiform") {
    const tens = Math.floor(v / 10), ones = v % 10;
    return (tens ? "𒌋".repeat(tens) : "") + (ones ? "𒁹".repeat(ones) : (tens ? "" : "—"));
  }
  return String(v);
}

function getCorpusListJS() {
  return (typeof SIDERA_CORPUS_V1 !== "undefined" && Array.isArray(SIDERA_CORPUS_V1)) ? SIDERA_CORPUS_V1 : [];
}

function filterCorpusRecordsJS() {
  const all = getCorpusListJS();
  const tradEl = document.getElementById("cor-trad");
  const houseEl = document.getElementById("cor-house");
  const ephemEl = document.getElementById("cor-ephem");
  const searchEl = document.getElementById("cor-search");
  const trad = tradEl ? tradEl.value : "all";
  const house = houseEl ? houseEl.value : "all";
  const ephem = ephemEl ? ephemEl.value : "all";
  const q = String(searchEl ? searchEl.value : "").trim().toLowerCase();
  return all.filter(r => {
    const v = r.verification || {};
    const hb = v.house_best && v.house_best.system ? v.house_best.system : null;
    const eb = v.ephemeris_best_match || null;
    if (trad && trad !== "all" && r.tradition !== trad) return false;
    if (house && house !== "all" && hb !== house) return false;
    if (ephem && ephem !== "all" && eb !== ephem) return false;
    if (q) {
      const src = r.primary_source || {};
      const pl = r.place && r.place.name ? r.place.name : "";
      const hay = [r.id, r.title, pl, r.date_display, r.tradition, r.category, src.author, src.work, r.philological_note].join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function corpusChartDishasJsonJS(rec) {
  const ang = rec.angles || {};
  const payload = {
    schema: "sidera-dishas-horoscope",
    version: "1.3.0",
    metadata: {
      generator: "Sidera v1.3.0",
      id: rec.id,
      title: rec.title,
      tradition: rec.tradition,
      category: rec.category,
      date_display: rec.date_display,
      julian_day_ut: rec.julian_day_ut,
      calendar: rec.calendar,
      place: rec.place,
      numeral_script: rec.numeral_script,
      zodiac_frame: rec.zodiac_frame,
      source: rec.primary_source,
    },
    angles: {
      asc: ang.asc ? { text: ang.asc.text, lon_deg: ang.asc.lon_deg, sexagesimal: formatSexagJS(ang.asc.lon_deg, 2), basis: ang.asc.basis } : null,
      mc: ang.mc ? { text: ang.mc.text, lon_deg: ang.mc.lon_deg, sexagesimal: formatSexagJS(ang.mc.lon_deg, 2), basis: ang.mc.basis } : null,
    },
    planets: Object.fromEntries(Object.entries(rec.planets || {}).map(([k, p]) => [
      k, { text: p.text, lon_deg: p.lon_deg, sexagesimal: formatSexagJS(p.lon_deg, 2), basis: p.basis },
    ])),
    house_cusps: rec.house_cusps ? Object.fromEntries(Object.entries(rec.house_cusps).map(([h, p]) => [
      h, { text: p.text, lon_deg: p.lon_deg, sexagesimal: formatSexagJS(p.lon_deg, 2), basis: p.basis },
    ])) : {},
    forensics: rec.verification || {},
  };
  return JSON.stringify(payload, null, 2);
}

function renderCorpusList() {
  const listEl = document.getElementById("cor-list");
  const statsEl = document.getElementById("cor-stats");
  if (!listEl) return;
  const all = getCorpusListJS();
  const filtered = filterCorpusRecordsJS();
  if (statsEl) {
    statsEl.textContent = `Showing ${filtered.length} of ${all.length} verified historical charts.`;
  }
  if (!filtered.length) {
    listEl.innerHTML = `<div class="corpus-item"><span>No charts match the current filters.</span></div>`;
    const det = document.getElementById("cor-detail");
    if (det) det.innerHTML = `<div class="callout">No matching chart in the ${all.length}-chart sylloge. Widen a filter or clear the search box.</div>`;
    LAST_CORPUS_DISHAS = "";
    return;
  }
  if (!SELECTED_CORPUS_ID || !filtered.some(r => r.id === SELECTED_CORPUS_ID)) {
    SELECTED_CORPUS_ID = filtered[0].id;
  }
  listEl.innerHTML = filtered.map(r => {
    const sel = r.id === SELECTED_CORPUS_ID;
    const v = r.verification || {};
    const ep = v.ephemeris_best_match ? (CORPUS_EPHEM_LABELS_JS[v.ephemeris_best_match] || v.ephemeris_best_match) : "—";
    const ho = v.house_best && v.house_best.system ? (HOUSE_SYSTEM_LABELS_JS[v.house_best.system] || v.house_best.system) : "—";
    const tr = CORPUS_TRAD_LABELS_JS[r.tradition] || r.tradition;
    return `<button type="button" class="corpus-item${sel ? " selected" : ""}" role="option" aria-selected="${sel ? "true" : "false"}" data-cor-id="${escHtml(r.id)}">` +
      `<span class="corpus-item-title">${escHtml(r.title)}</span>` +
      `<span class="corpus-item-meta">${escHtml(tr)} · ${escHtml(r.date_display)} · Ephem: ${escHtml(ep)} · House: ${escHtml(ho)}</span></button>`;
  }).join("");
  selectCorpusChart(SELECTED_CORPUS_ID);
}

function selectCorpusChart(id) {
  const det = document.getElementById("cor-detail");
  if (!det) return;
  const all = getCorpusListJS();
  const rec = all.find(r => r.id === id);
  if (!rec) { det.innerHTML = errorHtml(new Error(`Unknown corpus chart "${id}".`)); return; }
  SELECTED_CORPUS_ID = rec.id;
  const listEl = document.getElementById("cor-list");
  if (listEl && listEl.querySelectorAll) {
    listEl.querySelectorAll("[data-cor-id]").forEach(b => {
      const on = b.dataset.corId === rec.id;
      b.classList.toggle("selected", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
  }
  LAST_CORPUS_DISHAS = corpusChartDishasJsonJS(rec);
  const v = rec.verification || {};
  const ang = rec.angles || {};
  const ascObj = ang.asc || null, mcObj = ang.mc || null;
  const placeName = rec.place && rec.place.name ? rec.place.name : "—";
  const tradLbl = CORPUS_TRAD_LABELS_JS[rec.tradition] || rec.tradition;
  const epLbl = v.ephemeris_best_match
    ? `${CORPUS_EPHEM_LABELS_JS[v.ephemeris_best_match] || v.ephemeris_best_match} (RMS ${fnum(v.ephemeris_rms_deg, 2)}°${v.ephemeris_confidence ? `, ${v.ephemeris_confidence}` : ""})`
    : "not dated / < 3 bodies";
  const hb = v.house_best || null;
  const hoLbl = hb && hb.system
    ? `${HOUSE_SYSTEM_LABELS_JS[hb.system] || hb.system} (RMS ${fnum(hb.rms_deg, 2)}°${Number.isFinite(hb.implied_latitude_deg) ? `, φ ${latLabel(hb.implied_latitude_deg)}` : ""})`
    : "no intermediate cusps";
  const src = rec.primary_source || {};
  const srcLine = [src.author, src.work, src.edition, src.year, src.page].filter(Boolean).join(", ");

  // Build cusps array (if all 12 present, else derive from asc)
  let cuspsArr = null;
  const hcMap = rec.house_cusps || {};
  if (Object.keys(hcMap).length >= 12) {
    const arr = Array.from({ length: 12 }, (_, i) => hcMap[String(i + 1)] && hcMap[String(i + 1)].lon_deg);
    if (arr.every(Number.isFinite)) cuspsArr = arr;
  }
  const planetsList = Object.entries(rec.planets || {}).map(([name, p]) => ({ name, lon: p.lon_deg }));
  const chartHtml = chartBoxHtml({
    asc: ascObj ? ascObj.lon_deg : null,
    mc: mcObj ? mcObj.lon_deg : null,
    cusps: cuspsArr,
    planets: planetsList,
    title: `${rec.title} (${rec.date_display})`,
    caption: cuspsArr ? "Verbatim printed house cusps and planetary longitudes." : (ascObj ? "Verbatim printed planetary longitudes on a whole-sign frame from the stated Ascendant." : "Verbatim printed planetary longitudes (no stated Ascendant)."),
  });

  const bodyRows = [];
  if (ascObj) bodyRows.push(["Ascendant", ascObj]);
  if (mcObj) bodyRows.push(["Midheaven", mcObj]);
  Object.entries(rec.planets || {}).forEach(([k, p]) => bodyRows.push([k, p]));
  const posRowsHtml = bodyRows.map(([name, p]) => {
    const dIn = Math.floor(norm360(p.lon_deg) % 30);
    const glyph = encodeCorpusNumeralJS(dIn, rec.numeral_script);
    return `<tr><td><strong>${escHtml(name)}</strong></td><td class="mono">${escHtml(p.text)}</td><td class="mono">${escHtml(fmtLon(p.lon_deg))}</td>` +
      `<td class="${rec.numeral_script === "arabic" ? "ar" : "mono"}">${escHtml(glyph)} (${dIn}°)</td><td>${escHtml(String(p.basis || "").replace(/_/g, " "))}</td></tr>`;
  }).join("");

  let forenHtml = "";
  if (Array.isArray(v.ephemeris_rankings) && v.ephemeris_rankings.length) {
    const eRows = v.ephemeris_rankings.map((e, i) => `<tr${i === 0 ? ' class="row-current"' : ""}><td>#${e.rank || (i + 1)} ${escHtml(CORPUS_EPHEM_LABELS_JS[e.engine] || e.engine)}</td>` +
      `<td class="mono">${fnum(e.rms_deg, 3)}°</td><td class="mono">${fnum(e.median_abs_deg, 3)}°</td><td class="mono">${fsgn(e.mean_bias_deg, 3)}°</td></tr>`).join("");
    forenHtml += `<h3>${v.ephemeris_rankings.length}-Engine Ephemeris-Tradition Forensic Ranking</h3><div class="table-wrap"><table><thead><tr><th>Ephemeris Engine</th><th>RMS (°)</th><th>Median |Δ|</th><th>Mean Bias</th></tr></thead><tbody>${eRows}</tbody></table></div>`;
  }
  if (hb && hb.system) {
    let hRowsHtml = `<tr class="row-current"><td>#1 ${escHtml(HOUSE_SYSTEM_LABELS_JS[hb.system] || hb.system)}</td><td class="mono">${fnum(hb.rms_deg, 3)}°</td><td class="mono">${Number.isFinite(hb.implied_latitude_deg) ? latLabel(hb.implied_latitude_deg) : "—"}</td></tr>`;
    try {
      const cuspInput = {};
      Object.entries(hcMap).forEach(([h, p]) => { if (p && Number.isFinite(p.lon_deg)) cuspInput[h] = p.lon_deg; });
      if (Object.keys(cuspInput).length >= 3 && (cuspInput["10"] !== undefined || cuspInput["4"] !== undefined)) {
        const inv = identifyHouseSystemJS(cuspInput, Number.isFinite(rec.obliquity_deg) ? rec.obliquity_deg : 23.5, null);
        const feas = inv.rankings.filter(x => x.feasible);
        if (feas.length) {
          hRowsHtml = feas.slice(0, 6).map((h, i) => `<tr${i === 0 ? ' class="row-current"' : ""}><td>#${i + 1} ${escHtml(HOUSE_SYSTEM_LABELS_JS[h.system] || h.system)}</td>` +
            `<td class="mono">${fnum(h.rms, 3)}°</td><td class="mono">${Number.isFinite(h.impliedLat) ? latLabel(h.impliedLat) : "—"}</td></tr>`).join("");
        }
      }
    } catch (_err) { /* fall back to precomputed house_best row */ }
    forenHtml += `<h3>House-System Forensic Ranking</h3><div class="table-wrap"><table><thead><tr><th>House Canon</th><th>RMS (°)</th><th>Implied φ</th></tr></thead><tbody>${hRowsHtml}</tbody></table></div>`;
  }

  const fn = `${FOOTNOTE_TAG}, Open Historical Horoscope Sylloge record "${rec.id}" (${rec.title}; ${tradLbl}; ${rec.date_display}; ${placeName}): source ${srcLine}; numeral script ${rec.numeral_script}; ephemeris best match ${epLbl}; house canon ${hoLbl}${Number.isFinite(v.asc_mc_latitude_deg) ? `; (ASC, MC) implied latitude ${latLabel(v.asc_mc_latitude_deg)}` : ""}.`;
  const extraBtns = `<button type="button" class="btn ghost" data-cor-dishas="${escHtml(rec.id)}">Copy DISHAS JSON</button>`;
  det.innerHTML = `<div class="callout ok"><strong>${escHtml(rec.title)}</strong> <code>[${escHtml(rec.id)}]</code> · <span class="badge ok">${escHtml(tradLbl)}</span><br>` +
    `<strong>Date:</strong> ${escHtml(rec.date_display)} · <strong>Place:</strong> ${escHtml(placeName)} · <strong>Script:</strong> <code>${escHtml(rec.numeral_script)}</code><br>` +
    `<strong>Ephemeris #1:</strong> ${escHtml(epLbl)} · <strong>House Canon #1:</strong> ${escHtml(hoLbl)}${Number.isFinite(v.asc_mc_latitude_deg) ? ` · <strong>(ASC, MC) φ:</strong> <code>${latLabel(v.asc_mc_latitude_deg)}</code>` : ""}<br>` +
    `<strong>Source:</strong> ${escHtml(srcLine)}</div>` +
    `<div class="corpus-actions"><button type="button" class="btn" data-cor-load="${escHtml(rec.id)}">Load into Auditor</button></div>` +
    chartHtml +
    `<h3>Verbatim Printed Positions &amp; Paleographic Numerals (${escHtml(rec.numeral_script)})</h3>` +
    `<div class="table-wrap"><table><thead><tr><th>Body / Angle</th><th>Verbatim Text</th><th>Longitude</th><th>Degree Numeral</th><th>Provenance</th></tr></thead><tbody>${posRowsHtml}</tbody></table></div>` +
    forenHtml +
    (rec.philological_note ? `<p class="note">${escHtml(rec.philological_note)}</p>` : "") +
    footnoteHtml(fn, extraBtns);
}

function loadCorpusChartIntoAuditor(id) {
  const rec = getCorpusListJS().find(r => r.id === id);
  if (!rec) return;
  const presetEl = document.getElementById("ha-preset");
  if (presetEl) presetEl.value = "custom";
  const scriptMap = { greek: "greek", latin: "latin", arabic: "arabic" };
  const scEl = document.getElementById("ha-custom-script");
  if (scEl) scEl.value = scriptMap[rec.numeral_script] || "greek";
  const lines = Object.entries(rec.planets || {})
    .filter(([k]) => ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"].includes(k))
    .map(([k, p]) => `${k} = ${fmtLon(p.lon_deg)}`);
  const inEl = document.getElementById("ha-custom-input");
  if (inEl && lines.length) inEl.value = lines.join("\n");
  const ang = rec.angles || {};
  const ascEl = document.getElementById("ha-custom-asc");
  const mcEl = document.getElementById("ha-custom-mc");
  if (ascEl) ascEl.value = ang.asc ? fmtLon(ang.asc.lon_deg) : "";
  if (mcEl) mcEl.value = ang.mc ? fmtLon(ang.mc.lon_deg) : "";
  if (Number.isFinite(rec.julian_day_ut)) {
    const calMode = rec.calendar && rec.calendar.includes("gregorian") ? "gregorian" : "julian";
    const cal = jdToCal(rec.julian_day_ut, calMode);
    const setV = (eid, val) => { const e = document.getElementById(eid); if (e) e.value = String(val); };
    setV("alm-year", cal.year); setV("alm-month", cal.month); setV("alm-day", cal.day);
    setV("alm-hour", Number(cal.hour.toFixed(2))); setV("alm-cal", calMode);
    runAlmagestCalc();
  }
  runHoroscopeAuditJS();
}

/* --- v1.2 MAGINI (1607) DIES CRITICI, AL-KINDI 2^k & ALCHEMEAST MIZAN (sidera.iatro) --- */
function runCtMagini() {
  const out = document.getElementById("mag-out");
  if (!out) return;
  try {
    const y = parseStrictInt(document.getElementById("mag-year").value, "Year", -3000, 3000);
    const m = parseStrictInt(document.getElementById("mag-month").value, "Month", 1, 12);
    const d = parseStrictInt(document.getElementById("mag-day").value, "Day", 1, 31);
    const h = parseStrictFloat(document.getElementById("mag-hour").value, "Hour UT", 0, 24, true, false);
    const cal = document.getElementById("mag-cal").value || "historical";
    validateCalendarDate(y, m, d, cal);
    const jd = eraToJd(cal, y, m, d, h);
    const sched = computeMaginiDiesCriticiJS(jd, { calendar: cal });
    const mel = zodiacalMelothesiaJS(sched.moon_lon_onset);
    const rows = sched.stations.map(s => `<tr${s.kind === "radical" ? ' class="row-highlight"' : ""}>` +
      `<td class="mono">${s.index}</td><td class="mono">${fnum(s.arc_deg, 1)}°</td>` +
      `<td><span class="badge ${s.kind === "radical" ? "rasm" : (s.kind === "indicative" ? "cursive" : "tens")}">${escHtml(s.kind)}</span></td>` +
      `<td class="mono">${escHtml(s.date_local)}</td><td class="mono"><strong>${fnum(s.days_true, 2)} d</strong></td>` +
      `<td class="mono">${fsgn(s.shift_vs_mean_hours, 1)} h</td><td class="mono">${fsgn(s.shift_vs_galen_hours, 1)} h</td>` +
      `<td class="mono">${fnum(s.days_synodic, 2)} d</td><td class="mono">${escHtml(s.moon_lon_formatted)}</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, Magini (1607) 16-point anomalistic Dies Critici for ${sched.date_onset_local}: onset Moon ${sched.moon_lon_onset_formatted} (${fnum(sched.moon_speed_onset, 2)}°/d, ${sched.onset_anomaly_regime}; melothesia ${mel.sign}: ${mel.body_parts.join(", ")}); 90° crisis at ${fnum(sched.first_quarter_days, 3)} d (${fsgn(sched.first_quarter_shift_vs_mean_hours, 1)} h vs mean, ${fsgn(sched.first_quarter_shift_vs_galen_hours, 1)} h vs Galen 26d 22h 00m), 180° at ${fnum(sched.opposition_days, 3)} d, 270° at ${fnum(sched.third_quarter_days, 3)} d, 360° return at ${fnum(sched.return_days, 3)} d (synodic ${fnum(sched.synodic_return_days, 3)} d); Meeus ch. 47 lunar motion.`;
    out.innerHTML = `<div class="callout ok"><strong>Onset:</strong> ${escHtml(sched.date_onset_local)} · <strong>Moon:</strong> <code>${escHtml(sched.moon_lon_onset_formatted)}</code> (${fnum(sched.moon_speed_onset, 2)}°/d · <code>${escHtml(sched.onset_anomaly_regime)}</code>) · <strong>1st Quarter (90°):</strong> <code>${fnum(sched.first_quarter_days, 2)} d</code> (<code>${fsgn(sched.first_quarter_shift_vs_mean_hours, 1)} h</code> vs mean, <code>${fsgn(sched.first_quarter_shift_vs_galen_hours, 1)} h</code> vs Galen) · <strong>Phlebotomy Warning (${escHtml(mel.sign)}):</strong> avoid ${escHtml(mel.body_parts.slice(0, 4).join(", "))}</div>` +
      `<div class="table-wrap"><table><thead><tr><th>#</th><th>Arc</th><th>Class</th><th>Date (UT)</th><th>True Days</th><th>vs Mean</th><th>vs Galen</th><th>Synodic</th><th>Moon</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function loadMagPreset(key) {
  const p = IATRO_PRESETS_JS.magini && IATRO_PRESETS_JS.magini[key];
  if (!p) return;
  document.getElementById("mag-year").value = String(p.year);
  document.getElementById("mag-month").value = String(p.month);
  document.getElementById("mag-day").value = String(p.day);
  document.getElementById("mag-hour").value = String(p.hour);
  document.getElementById("mag-cal").value = p.cal;
  runCtMagini();
}

function runCtAlkindi() {
  const out = document.getElementById("iatro-out");
  if (!out) return;
  try {
    const h = parseStrictFloat(document.getElementById("alk-hot").value, "Hot parts", 1e-6, 1e6);
    const c = parseStrictFloat(document.getElementById("alk-cold").value, "Cold parts", 1e-6, 1e6);
    const r = alkindiDegreeFromPartsJS(h, c);
    const ladder = [0, 1, 2, 3, 4].map(k => `<tr${r.degree === k ? ' class="row-current"' : ""}><td class="mono">${k}</td><td class="mono">2<sup>${k}</sup> : 1 = ${alkindiRatioFromDegreeJS(k)}:1</td><td>${k === 0 ? "Temperate (aequalis)" : `${ordinal(k)} degree (inizio / medio / fine)`}</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, al-Kindī De medicinarum compositarum gradibus (2^k geometric pharmacology): Hot:Cold = ${fnum(h, 4)}:${fnum(c, 4)} (ratio ${fnum(r.ratio_float, 6)}, log2 = ${fsgn(r.signed_log2_degree, 4)}) → ${r.summary}.`;
    out.innerHTML = `<div class="callout ok"><strong>al-Kindī Compound Degree:</strong> ${escHtml(r.summary)} · <code>log₂(H/C) = ${fsgn(r.signed_log2_degree, 4)}</code>${r.exceeds_fourth_degree ? ' · <span class="badge rasm">exceeds 4th degree</span>' : ""}</div>` +
      `<div class="table-wrap"><table><thead><tr><th>Degree k</th><th>al-Kindī Ratio</th><th>Galenic Scale</th></tr></thead><tbody>${ladder}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function runCtMizan() {
  const out = document.getElementById("iatro-out");
  if (!out) return;
  try {
    const word = String(document.getElementById("miz-word").value ?? "").trim();
    const lonRaw = String(document.getElementById("miz-lon").value ?? "").trim();
    const hVal = parseStrictFloat(document.getElementById("alk-hot").value, "Hot parts", 1e-6, 1e6);
    const cVal = parseStrictFloat(document.getElementById("alk-cold").value, "Cold parts", 1e-6, 1e6);
    const miz = analyzeMizanWordJS(word, { scheme: "kraus" });
    const mel = zodiacalMelothesiaJS(lonRaw);
    const alk = alkindiDegreeFromPartsJS(hVal, cVal);
    const letRows = miz.letters.map(l => `<tr><td class="mono">${l.position}</td><td class="ar">${escHtml(l.letter)}</td><td>${escHtml(l.name)}</td><td>${escHtml(l.quality)}</td><td class="mono">Rank ${l.martaba_rank} (×${l.martaba_weight})</td><td class="mono">Row ${l.degree_row}</td></tr>`).join("");
    const balRows = ["Hot", "Cold", "Dry", "Moist"].map(q => `<tr><td><strong>${q}</strong></td><td class="mono">${fnum(miz.manifest[q], 2)}</td><td class="mono">${fnum(miz.latent[q], 2)}</td><td class="mono">${fnum(miz.manifest[q] + miz.latent[q], 2)}</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, Jābirian Mīzān al-Ḥurūf (1:3:5:8 = 17, Kraus scheme) for "${word}" (${miz.normalized_letters.join(" ")}): manifest Hot ${fnum(miz.manifest.Hot, 1)}, Cold ${fnum(miz.manifest.Cold, 1)}, Dry ${fnum(miz.manifest.Dry, 1)}, Moist ${fnum(miz.manifest.Moist, 1)} (sum ${fnum(miz.manifest_total, 1)}/${fnum(miz.base_total, 0)}); latent complement Hot ${fnum(miz.latent.Hot, 1)}, Cold ${fnum(miz.latent.Cold, 1)}, Dry ${fnum(miz.latent.Dry, 1)}, Moist ${fnum(miz.latent.Moist, 1)} (axes = ${fnum(miz.hot_cold_axis_total, 0)} each); al-Kindī ${alk.summary}; melothesia ${mel.sign} (${mel.element}/${mel.humor}; parts: ${mel.body_parts.join(", ")}; avoid phlebotomy on ${mel.contraindicated_veins.join(", ")}).`;
    out.innerHTML = `<div class="callout ok"><strong><em>Mīzān al-Ḥurūf</em> (<span class="ar">${escHtml(word)}</span>):</strong> Base <code>${fnum(miz.base_total, 0)}</code> · Manifest <code>${fnum(miz.manifest_total, 1)}</code> (dominant: <strong>${escHtml(miz.dominant_manifest_qualities.join(" / "))}</strong>) · Hot+Cold = <code>${fnum(miz.hot_cold_axis_total, 0)}</code>, Dry+Moist = <code>${fnum(miz.dry_moist_axis_total, 0)}</code><br>` +
      `<strong>al-Kindī (${fnum(hVal, 1)}:${fnum(cVal, 1)}):</strong> ${escHtml(alk.summary)} · <strong>Melothesia (${escHtml(mel.sign)}, ${escHtml(mel.humor)}):</strong> ${escHtml(mel.body_parts.join(", "))} · <em>Phlebotomia</em> avoid: ${escHtml(mel.contraindicated_veins.join(", "))}</div>` +
      `<div class="table-wrap"><table><thead><tr><th>Quality</th><th>Manifest (<em>Ẓāhir</em>)</th><th>Latent (<em>Bāṭin</em>)</th><th>Total</th></tr></thead><tbody>${balRows}</tbody></table></div>` +
      `<div class="table-wrap"><table><thead><tr><th>Pos.</th><th>Letter</th><th>Name</th><th>Quality (Kraus)</th><th><em>Martaba</em> Weight</th><th>Intensity Row</th></tr></thead><tbody>${letRows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function loadIatroPreset(key) {
  const p = IATRO_PRESETS_JS.mizan && IATRO_PRESETS_JS.mizan[key];
  if (!p) return;
  document.getElementById("miz-word").value = p.word;
  document.getElementById("alk-hot").value = p.hot;
  document.getElementById("alk-cold").value = p.cold;
  document.getElementById("miz-lon").value = p.lon;
  runCtMizan();
}

/* --- v1.3 GALILEO 1610 MEDICEAN STARS WOODCUT, BRUNO DE IMMENSO & TUSI COUPLE (sidera.bruno_galileo) --- */
function runCtMedicean() {
  const out = document.getElementById("ct-med-out");
  if (!out) return;
  try {
    const mode = document.getElementById("med-mode").value || "stack";
    const y = parseStrictInt(document.getElementById("med-year").value, "Year", -3000, 3000);
    const m = parseStrictInt(document.getElementById("med-month").value, "Month", 1, 12);
    const d = parseStrictInt(document.getElementById("med-day").value, "Day", 1, 31);
    const h = parseStrictFloat(document.getElementById("med-hour").value, "Hour UT", 0, 24, true, false);
    validateCalendarDate(y, m, d, "gregorian");
    if (mode === "stack") {
      const box = mediceanMoonsBoxHtml(SIDEREUS_NUNCIUS_1610_LOG_JS, {
        title: "Galileo's Padua Log: 7–15 Jan 1610 (Sidereus Nuncius, Venice 1610)",
        caption: "Analytical Meeus Ch. 43 / Laplace-resonance elongations in R_J (Ori. East left, Occ. West right), matching Galileo's 8 Padua woodcuts (fols. 17r–19r).",
      });
      const rows = SIDEREUS_NUNCIUS_1610_LOG_JS.map(e => {
        const cfg = mediceanMoonsElongationsJS(e.jd_ut);
        const cells = cfg.moons.map(mn => `<td class="mono">${fsgn(mn.x_rj, 2)} R_J (${fsgn(mn.elongation_arcmin, 2)}′)</td>`).join("");
        return `<tr><td class="mono">${escHtml(e.label)}</td><td class="mono">${escHtml(e.folio)}</td><td class="mono">${e.galileo_east_count}E ${e.galileo_west_count}W</td>${cells}</tr>`;
      }).join("");
      const c0 = mediceanMoonsElongationsJS(SIDEREUS_NUNCIUS_1610_LOG_JS[0].jd_ut);
      const fn = `${FOOTNOTE_TAG}, Galileo (1610) Sidereus Nuncius Padua log (7–15 Jan 1610, 8 observations, fols. 17r–19r): analytical Meeus Ch. 43 / Lieske E2 Galilean satellite elongations with light-time correction and Laplace resonance λ₁ − 3λ₂ + 2λ₃ = ${fnum(c0.laplace_mean_angle_deg, 3)}° (residual ${fsgn(c0.laplace_residual_deg, 4)}°); Jan 7 17h UT Io/Europa merged East (−5.86/−5.93 R_J), Callisto −23.92 R_J, Ganymede +14.22 R_J West (2E, 1W); Jan 13 18h UT first all-four sighting (1E, 3W); Jan 15 19h UT all four strictly West (0E, 4W).`;
      out.innerHTML = `<div class="callout ok"><strong>Galileo's Padua Log (7–15 Jan 1610):</strong> 8 observations verified (fols. 17r–19r) · <strong>Scale:</strong> <code>1 R_J ≈ ${fnum(c0.arcsec_per_rj, 2)}″</code> (Jupiter diam. <code>${fnum(c0.jupiter_apparent_diameter_arcsec, 1)}″</code>) · <strong>Laplace Resonance:</strong> <code>${fnum(c0.laplace_mean_angle_deg, 3)}°</code></div>` +
        box +
        `<div class="table-wrap"><table><thead><tr><th>Padua UT</th><th>Folio</th><th>Galileo</th><th>I Io</th><th>II Europa</th><th>III Ganymede</th><th>IV Callisto</th></tr></thead><tbody>${rows}</tbody></table></div>` +
        footnoteHtml(fn);
    } else {
      const jd = gregorianToJd(y, m, d, h);
      const cfg = mediceanMoonsElongationsJS(jd);
      const lbl = `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")} ${fnum(h, 2)}h`;
      const box = mediceanMoonsBoxHtml(cfg, {
        label: lbl,
        title: `Medicean Stars of Jupiter — ${lbl} UT (Gregorian)`,
        caption: `Jupiter Δ = ${fnum(cfg.jupiter_earth_distance_au, 4)} AU · 1 R_J = ${fnum(cfg.arcsec_per_rj, 2)}″ (${fnum(cfg.arcmin_per_rj, 3)}′) · ${cfg.ascii_diagram}`,
      });
      const rows = cfg.moons.map(mn => {
        const st = mn.in_transit ? "Transit" : (mn.in_occultation ? "Occulted" : mn.side);
        return `<tr><td><strong>${mn.roman_numeral} ${escHtml(mn.name)}</strong></td><td class="mono">${fsgn(mn.x_rj, 3)} R_J</td><td class="mono">${fsgn(mn.elongation_arcmin, 3)}′ (${fsgn(mn.elongation_arcsec, 1)}″)</td><td class="mono">${fsgn(mn.z_rj, 2)} R_J</td><td>${escHtml(st)}</td></tr>`;
      }).join("");
      const fn = `${FOOTNOTE_TAG}, Medicean stars of Jupiter at ${lbl} UT (JD ${fnum(jd, 4)}): Δ = ${fnum(cfg.jupiter_earth_distance_au, 4)} AU, 1 R_J = ${fnum(cfg.arcsec_per_rj, 2)}″, Laplace angle ${fnum(cfg.laplace_mean_angle_deg, 3)}°; ${cfg.moons.map(mn => `${mn.roman_numeral} ${mn.name} ${fsgn(mn.x_rj, 2)} R_J (${fsgn(mn.elongation_arcmin, 2)}′ ${mn.side})`).join("; ")}.`;
      out.innerHTML = `<div class="callout ok"><strong>${escHtml(lbl)} UT:</strong> <code>${escHtml(cfg.ascii_diagram)}</code> · <strong>Δ:</strong> <code>${fnum(cfg.jupiter_earth_distance_au, 4)} AU</code> · <strong>1 R_J:</strong> <code>${fnum(cfg.arcsec_per_rj, 2)}″</code></div>` +
        box +
        `<div class="table-wrap"><table><thead><tr><th>Satellite</th><th>x (R_J)</th><th>Elongation</th><th>z (R_J)</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table></div>` +
        footnoteHtml(fn);
    }
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function loadMediceanPreset(key) {
  const p = MEDICEAN_PRESETS_JS[key];
  if (!p) return;
  document.getElementById("med-mode").value = p.mode;
  document.getElementById("med-year").value = String(p.year);
  document.getElementById("med-month").value = String(p.month);
  document.getElementById("med-day").value = String(p.day);
  document.getElementById("med-hour").value = String(p.hour);
  runCtMedicean();
}

function runCtBrunoTusi() {
  const out = document.getElementById("ct-bg-out");
  if (!out) return;
  try {
    const tusiAng = parseStrictFloat(document.getElementById("bg-tusi-ang").value, "Tusi angle θ", -3600, 3600);
    const piMax = parseStrictFloat(document.getElementById("bg-pi-max").value, "Parallax limit π_max (″)", 0.0001, 300000);
    const thApp = parseStrictFloat(document.getElementById("bg-theta-app").value, "Apparent diameter θ_app (″)", 0.0001, 600000);
    const distPc = parseStrictFloat(document.getElementById("bg-dist-pc").value, "Star distance (pc)", 0.001, 1e6);
    const moonFrac = parseStrictFloat(document.getElementById("bg-moon-frac").value, "Lunar peak offset (d/D)", 0.0, 0.5);

    const tusi = tusiCoupleStateJS(tusiAng, 1.0, 1.0);
    const tycho = tychoStarDiameterParadoxJS(piMax, thApp);
    const galStrip = tychoStarDiameterParadoxJS(piMax, 5.0);
    const bruno = brunoExoplanetVisibilityJS(distPc);
    const moon = galileoLunarMountainHeightJS(moonFrac, 1000.0);

    const rows = [
      ["Tusi-Couple / Copernicus III.4", `θ = ${fnum(tusiAng, 1)}°, r₁ = r₂ = 1`, `x = ${fnum(tusi.x, 6)}, y = ${tusi.y.toExponential(2)}`, `Rectilinear (|y| < 1e−15)`],
      ["Tycho Giant-Star Paradox", `π ≤ ${fnum(piMax, 1)}″, θ = ${fnum(thApp, 1)}″`, `D ≥ ${fnum(tycho.min_distance_au, 1)} AU · R★ ≥ ${fnum(tycho.implied_star_radius_au, 3)} AU (${fnum(tycho.implied_star_radius_solar, 1)} R☉)`, tycho.exceeds_earth_orbit_radius ? "Exceeds 1 AU orbit" : "Sub-AU (resolved)"],
      ["Galileo Irradiation-Stripped", `π ≤ ${fnum(piMax, 1)}″, θ = 5.0″`, `R★ ≥ ${fnum(galStrip.implied_star_radius_au, 4)} AU (${fnum(galStrip.implied_star_radius_solar, 2)} R☉)`, "Paradox collapsed"],
      ["Bruno De Immenso Exoplanet", `D = ${fnum(distPc, 2)} pc, 1 AU Earth`, `Sep. ${fnum(bruno.max_angular_separation_arcsec, 4)}″ · Contrast ${bruno.flux_contrast.toExponential(2)} (+${fnum(bruno.delta_mag, 2)} mag)`, bruno.naked_eye_visible ? "Visible" : "Merged in glare (invisible)"],
      ["Galileo 1610 Lunar Mountain", `d = ${fnum(moonFrac, 4)} D_moon (R = 1000 mi)`, `H = ${fnum(moon.height_italian_miles, 4)} Italian mi (${fnum(moon.height_iau_km, 3)} km IAU)`, moon.exceeds_four_italian_miles ? "> 4 Italian mi" : "≤ 4 Italian mi"],
    ].map(([m, inp, res, ver]) => `<tr><td><strong>${escHtml(m)}</strong></td><td class="mono">${escHtml(inp)}</td><td class="mono">${escHtml(res)}</td><td>${escHtml(ver)}</td></tr>`).join("");

    const fn = `${FOOTNOTE_TAG}, early-modern cosmological mechanics: Tusi-couple at θ = ${fnum(tusiAng, 1)}° yields x = ${fnum(tusi.x, 6)}, |y| = ${tusi.lateral_error.toExponential(1)}; Tycho giant-star bound at π_max = ${fnum(piMax, 1)}″, θ_app = ${fnum(thApp, 1)}″ gives D ≥ ${fnum(tycho.min_distance_au, 1)} AU and R_star ≥ ${fnum(tycho.implied_star_radius_au, 3)} AU (${fnum(tycho.implied_star_radius_solar, 1)} R_sun; shrinking to ${fnum(galStrip.implied_star_radius_au, 4)} AU at Galileo's 5″ disk); Bruno De immenso Earth-twin at ${fnum(distPc, 2)} pc gives separation ${fnum(bruno.max_angular_separation_arcsec, 4)}″ and flux contrast ${bruno.flux_contrast.toExponential(2)} (+${fnum(bruno.delta_mag, 2)} mag, true sol disk ${fnum(bruno.star_true_angular_diameter_arcsec, 5)}″); Galileo Sidereus Nuncius lunar mountain at d/D = ${fnum(moonFrac, 4)} yields H = ${fnum(moon.height_italian_miles, 4)} Italian miles (${fnum(moon.height_iau_km, 3)} km IAU).`;
    out.innerHTML = `<div class="callout ok"><strong>Tusi |y|:</strong> <code>${tusi.lateral_error.toExponential(1)}</code> · <strong>Tycho R★:</strong> <code>${fnum(tycho.implied_star_radius_au, 3)} AU</code> · <strong>Bruno Sep.:</strong> <code>${fnum(bruno.max_angular_separation_arcsec, 3)}″</code> (<code>+${fnum(bruno.delta_mag, 2)} mag</code>) · <strong>Galileo Lunar Peak:</strong> <code>${fnum(moon.height_italian_miles, 3)} mi</code> (<code>${fnum(moon.height_iau_km, 2)} km</code>)</div>` +
      `<div class="table-wrap"><table><thead><tr><th>Model / Argument</th><th>Parameters</th><th>Result</th><th>Assessment</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

/* --- v1.3 REVOLUTIONS, FIRDARIA, VALENS DECENNIALS & BIANCHINI 1495 RAYS (tab-directions) --- */
function loadRevPreset(key) {
  const p = REV_PRESETS_JS[key];
  if (!p) return;
  document.getElementById("rev-ramc").value = p.ramc;
  document.getElementById("rev-years").value = String(p.years);
  document.getElementById("rev-canon").value = p.canon;
  document.getElementById("rev-ret-ramc").value = p.retRamc;
  document.getElementById("rev-lat").value = p.lat;
  document.getElementById("rev-lon").value = p.lon;
  document.getElementById("rev-age").value = p.age;
  document.getElementById("rev-sect").value = p.sect;
  runPdRevolution();
  runPdTimeLords();
}

function runPdRevolution() {
  const out = document.getElementById("pd-rev-out");
  if (!out) return;
  try {
    const ramc0 = parseAngleLoose(document.getElementById("rev-ramc").value, "Natal RAMC");
    const yrs = parseStrictInt(document.getElementById("rev-years").value, "Elapsed years", 1, 500);
    const canon = document.getElementById("rev-canon").value || "alfonsine_1483";
    const retRaw = String(document.getElementById("rev-ret-ramc").value ?? "").trim();
    const latRaw = String(document.getElementById("rev-lat").value ?? "").trim();
    const lat = latRaw === "" ? null : parseStrictFloat(latRaw, "Latitude φ", -89.9, 89.9);
    const tab = tabulatedRevolutionRamcJS(ramc0, yrs, canon, { latDeg: lat, obliquityDeg: 23.5 });
    const retRamc = retRaw === "" ? tab.return_ramc_deg : parseAngleLoose(retRaw, "Observed Return RAMC");
    const cls = classifyRevolutionCanonJS(ramc0, retRamc, yrs);
    const rows = cls.rankings.map((r, i) => `<tr${i === 0 ? ' class="row-current"' : ""}>` +
      `<td class="mono">#${i + 1}</td><td><strong>${escHtml(r.canon_name)}</strong> <span class="badge ${r.tradition === "sidereal" ? "rasm" : (r.tradition === "julian" ? "cursive" : "ok")}">${escHtml(r.tradition)}</span></td>` +
      `<td class="mono">${escHtml(EXCESS_OF_REVOLUTION_CANONS_JS[r.canon].excess_dms)}</td>` +
      `<td class="mono">${fnum(r.predicted_ramc_deg, 2)}°</td><td class="mono">${fsgn(r.residual_deg, 3)}°</td><td class="mono">${fnum(r.implied_excess_per_year_deg, 4)}°/yr</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, solar revolution excess (faḍl al-dawr): natal RAMC ${fnum(tab.natal_ramc_deg, 2)}°, N = ${yrs} yr; ${tab.canon_name} (${tab.excess_per_year_dms}/yr) predicts RAMC ${fnum(tab.return_ramc_deg, 2)}° (MC ${tab.mc_str}${tab.asc_str ? `, ASC ${tab.asc_str} at φ = ${latLabel(lat)}` : ""}); forensic classification of return RAMC ${fnum(cls.return_ramc_deg, 2)}° ranks ${cls.best_canon} (${cls.best_tradition}) #1 at |Δ| = ${fnum(cls.best_abs_residual_deg, 3)}° (nearest other tradition Δ = ${fnum(cls.separation_to_other_tradition_deg, 2)}°${cls.ambiguous_aliasing ? "; modulo-360° aliasing warning" : ""}).`;
    out.innerHTML = `<div class="callout ok"><strong>Tabulated (${escHtml(tab.canon)}):</strong> Return RAMC <code>${fnum(tab.return_ramc_deg, 2)}°</code> (<code>${escHtml(tab.return_ramc_dms)}</code>) · MC <code>${escHtml(tab.mc_str)}</code>${tab.asc_str ? ` · ASC <code>${escHtml(tab.asc_str)}</code>` : ""}<br>` +
      `<strong>Forensic Classifier (vs Return RAMC ${fnum(cls.return_ramc_deg, 2)}°):</strong> <code>#1 ${escHtml(cls.best_canon)}</code> (${escHtml(cls.best_tradition)}, |res| <code>${fnum(cls.best_abs_residual_deg, 3)}°</code>)${cls.ambiguous_aliasing ? ' · <span class="badge rasm">aliasing warning</span>' : ""}</div>` +
      `<div class="table-wrap"><table><thead><tr><th>Rank</th><th>Historical Canon</th><th>Excess / yr</th><th>Pred. RAMC</th><th>Obs − Pred</th><th>Implied / yr</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function runPdTimeLords() {
  const out = document.getElementById("pd-tl-out");
  if (!out) return;
  try {
    const lonStr = String(document.getElementById("rev-lon").value ?? "").trim();
    const age = parseStrictFloat(document.getElementById("rev-age").value, "Age (years)", 0, 150);
    const sect = document.getElementById("rev-sect").value || "diurnal";
    const basis = document.getElementById("rev-valens-basis").value || "egyptian_360";
    const prof = computeProfectionJS(lonStr, age);
    const fird = computeFirdariaJS(sect, age);
    // Read natal planet longitudes from Primary Directions chart frame if available, else canonical Hadrian-like sample
    const sampleLons = { Sun: "8° Aquarius", Moon: "1° Aquarius", Mercury: "12° Capricorn", Venus: "12° Pisces", Mars: "22° Pisces", Jupiter: "1° Aquarius", Saturn: "10° Capricorn" };
    const bodiesEl = document.getElementById("dir-bodies");
    if (bodiesEl && bodiesEl.value) {
      const epsVal = Number(document.getElementById("dir-eps") ? document.getElementById("dir-eps").value : 23.5) || 23.5;
      bodiesEl.value.split(/\n+/).forEach(line => {
        const eqIdx = line.indexOf("=");
        if (eqIdx < 0) return;
        const rawN = line.slice(0, eqIdx).trim().toLowerCase();
        const ck = VALENS_PLANET_ALIASES_JS[rawN];
        if (!ck || !(ck in VALENS_MINOR_MONTHS_JS)) return;
        const rhs = line.slice(eqIdx + 1).trim();
        try {
          if (/^ra\b/i.test(rhs)) {
            const m = rhs.match(/ra\s+([^\s]+)\s+dec\s+([^\s]+)/i);
            if (m) sampleLons[ck] = equatorialToEclipticJS(parseAngleLoose(m[1], "RA"), parseAngleLoose(m[2], "Dec"), epsVal)[0];
          } else {
            sampleLons[ck] = parseLon(rhs.replace(/\blat\b.*$/i, "").trim());
          }
        } catch (_err) { /* keep default */ }
      });
    }
    const starter = fird.sect === "diurnal" ? "Sun" : "Moon";
    const val = computeValensDecennialsJS(sampleLons, { starter, yearBasis: basis, ageYears: age });
    const fa = fird.active, va = val.active;
    const rows = [
      ["Annual Profection (Discrete)", `${prof.annual.sign} (House ${prof.annual.house})`, prof.annual.lord, `${prof.annual.lon_str} (age ${prof.completed_years}y)`],
      ["Annual Profection (Continuous)", `${prof.annual_continuous.sign} (House ${prof.annual_continuous.house})`, prof.annual_continuous.lord, `${prof.annual_continuous.lon_str} (30°/yr)`],
      ["Monthly Profection (30.4375d)", `${prof.monthly.sign} (House ${prof.monthly.house})`, prof.monthly.lord, `Step ${prof.monthly.step_index + 1}/12`],
      ["Daily Profection (2.5d)", `${prof.daily.sign} (House ${prof.daily.house})`, prof.daily.lord, `Day ${fnum(prof.days_into_year, 1)} of year`],
      [`Firdāriyya (${fird.scheme})`, `${fa.major_lord}${fa.sub_lord ? ` / ${fa.sub_lord}` : " (Node)"}`, fa.major_lord, `Major ${fnum(fa.major_start_year, 0)}–${fnum(fa.major_end_year, 0)}y${fa.sub_start_year !== null ? ` · Sub ${fnum(fa.sub_start_year, 2)}–${fnum(fa.sub_end_year, 2)}y` : ""}`],
      [`Valens Decennials (129m · ${basis})`, `${va.general_lord} / ${va.sub_lord} / ${va.sub_sub_lord}`, va.general_lord, `Starter ${val.starter} · Seq: ${val.zodiacal_sequence.join("→")}`],
    ].map(([m, res, lord, span]) => `<tr><td><strong>${escHtml(m)}</strong></td><td class="mono">${escHtml(res)}</td><td><strong>${escHtml(lord)}</strong></td><td class="mono">${escHtml(span)}</td></tr>`).join("");
    const fn = `${FOOTNOTE_TAG}, classical time-lords at age ${fnum(age, 2)} yr from ${fmtLon(prof.natal_lon_deg)}: annual profection ${prof.annual.sign} (House ${prof.annual.house}, lord ${prof.annual.lord}), monthly ${prof.monthly.sign} (${prof.monthly.lord}), daily ${prof.daily.sign} (${prof.daily.lord}); Persian firdāriyya (${fird.scheme}, 75-yr cycle) ${fa.major_lord}${fa.sub_lord ? ` / ${fa.sub_lord}` : ""}; Vettius Valens 129-month decennials (${basis}, starter ${val.starter}, sequence ${val.zodiacal_sequence.join("-")}) ${va.general_lord} / ${va.sub_lord} / ${va.sub_sub_lord}.`;
    out.innerHTML = `<div class="callout ok"><strong>Age ${fnum(age, 2)}y:</strong> Profection <code>${escHtml(prof.annual.sign)}</code> (<strong>${escHtml(prof.annual.lord)}</strong>) · <strong>Firdāriyya:</strong> <code>${escHtml(fa.major_lord)}${fa.sub_lord ? ` / ${escHtml(fa.sub_lord)}` : ""}</code> · <strong>Valens 129m:</strong> <code>${escHtml(va.general_lord)} / ${escHtml(va.sub_lord)} / ${escHtml(va.sub_sub_lord)}</code></div>` +
      `<div class="table-wrap"><table><thead><tr><th>Time-Lord System</th><th>Active Sign / Period</th><th>Primary Lord</th><th>Interval / Sequence</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function runPdBianchini() {
  const out = document.getElementById("pd-bia-out");
  if (!out) return;
  try {
    const lon = parseLon(document.getElementById("bia-lon").value);
    const beta = parseStrictFloat(document.getElementById("bia-beta").value, "Planet latitude β (°)", -85, 85);
    const asp = parseStrictFloat(document.getElementById("bia-aspect").value, "Aspect angle (°)", -180, 180);
    const latRaw = String(document.getElementById("rev-lat") ? document.getElementById("rev-lat").value : "").trim();
    const phi = latRaw === "" ? 45.0 : parseStrictFloat(latRaw, "Latitude φ (°)", -65, 65);
    const r = bianchiniRayWithLatitudeJS(lon, beta, asp, { phiDeg: phi });
    const gc = exactSphericalRayEclipticIntersectionJS(lon, beta, asp);
    const aspects = [60, -60, 90, -90, 120, -120, 180];
    const rows = aspects.map(a => {
      const ra = bianchiniRayWithLatitudeJS(lon, beta, a, { phiDeg: phi });
      const gca = exactSphericalRayEclipticIntersectionJS(lon, beta, a);
      return `<tr${Math.abs(a - asp) < 1e-6 ? ' class="row-current"' : ""}>` +
        `<td><strong>${escHtml(ra.aspect_label)}</strong> (${a > 0 ? "+" : ""}${a}°)</td>` +
        `<td class="mono">${escHtml(fmtLon(ra.ray_lon_deg))}</td>` +
        `<td class="mono">${fsgn(ra.ray_lat_bianchini_deg, 3)}°</td>` +
        `<td class="mono">${fsgn(ra.ray_lat_great_circle_deg, 3)}° (${fsgn(ra.bianchini_vs_great_circle_lat_arcmin, 2)}′)</td>` +
        `<td class="mono">${fsgn(ra.ecliptic_projection_shift_deg * 60, 2)}′</td>` +
        `<td class="mono">${gca.great_circle_feasible ? `${escHtml(fmtLon(gca.ecliptic_hit_lon_deg))} (${fsgn(gca.longitude_shift_deg * 60, 2)}′)` : "infeasible (antipode −β)"}</td></tr>`;
    }).join("");
    const fn = `${FOOTNOTE_TAG}, Giovanni Bianchini (1495, Ferrara) planetary ray cum latitudine for planet at ${fmtLon(lon)}, β = ${fsgn(beta, 2)}°, ${r.aspect_label} (${asp}°), ε = 23°33′30″, φ = ${latLabel(phi)}: Bianchini cosine law β_ray = β cos θ = ${fsgn(r.ray_lat_bianchini_deg, 4)}° vs. inclined great circle ${fsgn(r.ray_lat_great_circle_deg, 4)}° (Δ = ${fsgn(r.bianchini_vs_great_circle_lat_arcmin, 2)}′); ray RA ${fnum(r.ray_ra_deg, 4)}° (ΔRA ${fsgn(r.ra_shift_deg, 4)}°), meridian projection shift ${fsgn(r.ecliptic_projection_shift_deg * 60, 2)}′, OA shift ${r.oa_shift_deg !== null ? `${fsgn(r.oa_shift_deg * 60, 2)}′` : "n/a"}; exact spherical ecliptic intersection ${gc.great_circle_feasible ? `${fmtLon(gc.ecliptic_hit_lon_deg)} (Δλ ${fsgn(gc.longitude_shift_deg * 60, 2)}′)` : "infeasible on ecliptic for opposition with β ≠ 0"}.`;
    out.innerHTML = `<div class="callout ok"><strong>Bianchini (1495) ${escHtml(r.aspect_label)}:</strong> <code>β_ray = β cos θ = ${fsgn(r.ray_lat_bianchini_deg, 3)}°</code> (vs inclined GC <code>${fsgn(r.ray_lat_great_circle_deg, 3)}°</code>, Δ <code>${fsgn(r.bianchini_vs_great_circle_lat_arcmin, 2)}′</code>) · <strong>RA shift:</strong> <code>${fsgn(r.ra_shift_deg * 60, 2)}′</code> · <strong>OA shift (φ=${fnum(phi, 1)}°):</strong> <code>${fsgn(r.oa_shift_deg * 60, 2)}′</code></div>` +
      `<div class="table-wrap"><table><thead><tr><th>Aspect Ray</th><th>Ray Lon.</th><th>β cos θ</th><th>Inclined GC (Δ)</th><th>Meridian Δλ</th><th>Exact Spherical Ecliptic Hit</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      footnoteHtml(fn);
  } catch (e) { out.innerHTML = errorHtml(e); }
}

function loadWorkedExample(tabName, exampleKey) {
  if (!exampleKey) return;
  if (tabName === "abjad" && exampleKey === "abjad_17") { runAbjad(17); return; }
  if (tabName === "conj" && exampleKey === "conj_disagree") {
    const cf = document.getElementById("conj-filter");
    if (cf) cf.value = "disagree";
    renderConjTable(); runProfCalc(); return;
  }
  if (tabName === "phasis" && exampleKey === "regulus1530") { loadPhPreset("star", "regulus1530"); return; }
  if (tabName === "sphaera" && exampleKey === "louvain_astrolabe") { loadAstPreset("louvain"); runSphMercator(); return; }
  if (tabName === "courts" && exampleKey === "padua_stack") { loadMediceanPreset("padua_stack"); runCtBrunoTusi(); return; }
  if (tabName === "directions" && exampleKey === "cromwell_sun_jupiter") {
    loadDirPreset("cromwell_sun_jupiter"); loadRevPreset("alfonsine_10y"); runPdBianchini(); return;
  }
  if (tabName === "chain") { loadChainPreset(exampleKey); return; }
  if (tabName === "houses") { loadHousePreset(exampleKey); return; }
  if (tabName === "zij" && FORENSICS_PRESETS_JS[exampleKey]) { loadForensicsPreset(exampleKey); return; }
  if (tabName === "almagest" && HOROSCOPE_PRESETS[exampleKey]) {
    document.getElementById("ha-preset").value = exampleKey;
    runHoroscopeAuditJS();
    if (exampleKey === "hadrian_l76") {
      document.getElementById("alm-year").value = "76";
      document.getElementById("alm-month").value = "1";
      document.getElementById("alm-day").value = "24";
      document.getElementById("alm-hour").value = "6";
      document.getElementById("alm-cal").value = "julian";
      runAlmagestCalc();
    }
    return;
  }
  if (tabName === "geom" && exampleKey === "hadrian_l76") {
    document.getElementById("geom-asc").value = "1° Aquarius 00'";
    document.getElementById("geom-mc").value = "22° Scorpio 00'";
    document.getElementById("geom-eps").value = "23.68";
    runGeomSolver();
    return;
  }
  if (typeof applyPresetParam === "function") applyPresetParam(exampleKey, null);
}

/* --- TAB SWITCHING & INIT --- */
const VALID_TABS = new Set(["home", "chain", "geom", "abjad", "conj", "almagest", "houses", "zij", "directions", "phasis", "courts", "sphaera"]);
const VALID_LENSES = new Set(["all", "persian", "greek"]);
let CURRENT_LENS = "all";
let CURRENT_TAB = "home";
let CURRENT_FOCUS = false;

function matchesLens(tradAttr, lens) {
  if (!tradAttr || lens === "all") return true;
  const parts = tradAttr.split(",").map(s => s.trim());
  return parts.includes(lens) || parts.includes("all");
}

function syncUrlState() {
  if (!window.history || !window.history.replaceState) return;
  const params = new URLSearchParams();
  if (CURRENT_LENS !== "all") params.set("tradition", CURRENT_LENS);
  if (CURRENT_TAB !== "home") params.set("tool", CURRENT_TAB);
  if (CURRENT_FOCUS && CURRENT_TAB !== "home") params.set("focus", "1");
  const qs = params.toString();
  const next = window.location.pathname + (qs ? "?" + qs : "");
  window.history.replaceState(null, "", next);
}

function applyLens(lens) {
  CURRENT_LENS = VALID_LENSES.has(lens) ? lens : "all";
  document.querySelectorAll(".lens-btn").forEach(b => {
    b.classList.toggle("active", b.dataset.lens === CURRENT_LENS);
  });
  document.querySelectorAll("#main-tabs button").forEach(b => {
    const hide = !matchesLens(b.dataset.traditions, CURRENT_LENS);
    b.classList.toggle("hidden-by-lens", hide);
  });
  document.querySelectorAll(".door-card").forEach(c => {
    const hide = !matchesLens(c.dataset.traditions, CURRENT_LENS);
    c.classList.toggle("hidden-by-lens", hide);
  });
  document.querySelectorAll("[data-section-traditions]").forEach(el => {
    const hide = !matchesLens(el.dataset.sectionTraditions, CURRENT_LENS);
    el.style.display = hide ? "none" : "";
  });
  document.querySelectorAll("#tab-geom .presets button[data-traditions]").forEach(b => {
    const hide = !matchesLens(b.dataset.traditions, CURRENT_LENS);
    b.style.display = hide ? "none" : "";
  });
  // Emphasize only the matching dossier button in the header when a tradition lens is chosen
  const pLink = document.getElementById("hdr-persian-note");
  const gLink = document.getElementById("hdr-greek-note");
  if (pLink && gLink) {
    pLink.style.display = (CURRENT_LENS === "greek") ? "none" : "";
    gLink.style.display = (CURRENT_LENS === "persian") ? "none" : "";
  }
}

function applyFocusChrome() {
  const lensBar = document.getElementById("lens-bar");
  const tabsNav = document.getElementById("main-tabs");
  const banner = document.getElementById("focus-banner");
  const bannerTxt = document.getElementById("focus-banner-text");
  const inFocus = CURRENT_FOCUS && CURRENT_TAB !== "home";
  if (lensBar) lensBar.style.display = inFocus ? "none" : "";
  if (tabsNav) tabsNav.style.display = inFocus ? "none" : "";
  if (banner) banner.classList.toggle("visible", inFocus);
  if (bannerTxt) {
    const labelMap = { persian: "Arabic & Persian", greek: "Greek & Latin", all: "Focused tool" };
    bannerTxt.textContent = (labelMap[CURRENT_LENS] || "Focused tool") + " · Single-instrument view";
  }
}

function activateTab(tabName, opts = {}) {
  const target = VALID_TABS.has(tabName) ? tabName : "home";
  CURRENT_TAB = target;
  if (typeof opts.focus === "boolean") {
    CURRENT_FOCUS = opts.focus && target !== "home";
  } else if (target === "home") {
    CURRENT_FOCUS = false;
  }
  if (opts.lens && VALID_LENSES.has(opts.lens)) {
    applyLens(opts.lens);
  } else if (CURRENT_LENS !== "all") {
    const btn = document.querySelector(`#main-tabs button[data-tab="${target}"]`);
    if (btn && !matchesLens(btn.dataset.traditions, CURRENT_LENS)) {
      applyLens("all");
    }
  }
  document.querySelectorAll("#main-tabs button").forEach(b => {
    const isAct = b.dataset.tab === target;
    b.classList.toggle("active", isAct);
    b.setAttribute("aria-selected", isAct ? "true" : "false");
  });
  document.querySelectorAll("section.panel").forEach(p => {
    p.classList.toggle("active", p.id === "tab-" + target);
  });
  applyFocusChrome();
  if (!opts.skipUrl) syncUrlState();
}

function applyPresetParam(preset, valParam) {
  if (valParam !== null && valParam !== "" && CURRENT_TAB === "abjad") {
    document.getElementById("abjad-val").value = valParam;
    runAbjad();
  }
  if (!preset) return;
  if (CURRENT_TAB === "chain" && ["musa940","mashaallah","musaEq","musa4c","abumashar"].includes(preset)) {
    loadChainPreset(preset);
  } else if (CURRENT_TAB === "almagest" && HOROSCOPE_PRESETS[preset]) {
    document.getElementById("ha-preset").value = preset;
    runHoroscopeAuditJS();
    const almMap = {
      hadrian_l76: [76,1,24,6,"julian"],
      antigonus_l40: [40,4,5,10,"julian"],
      ptolemy_antoninus_139: [139,5,17,12,"julian"],
      conjunction_1504: [1504,5,25,12,"julian"],
    };
    if (almMap[preset]) {
      const [y,m,d,h,c] = almMap[preset];
      document.getElementById("alm-year").value = y;
      document.getElementById("alm-month").value = m;
      document.getElementById("alm-day").value = d;
      document.getElementById("alm-hour").value = h;
      document.getElementById("alm-cal").value = c;
      runAlmagestCalc();
    }
  } else if (CURRENT_TAB === "houses" && HOUSE_PRESETS_JS[preset]) {
    loadHousePreset(preset);
  } else if (CURRENT_TAB === "zij" && ZIJ_PRESET_DATES[preset]) {
    const [zy, zm, zd, zh, zc] = ZIJ_PRESET_DATES[preset];
    document.getElementById("zij-year").value = zy;
    document.getElementById("zij-month").value = zm;
    document.getElementById("zij-day").value = zd;
    document.getElementById("zij-hour").value = zh;
    document.getElementById("zij-cal").value = zc;
    runZijCompare();
  } else if (CURRENT_TAB === "zij" && FORENSICS_PRESETS_JS[preset]) {
    loadForensicsPreset(preset);
  } else if (CURRENT_TAB === "directions" && DIR_PRESETS_JS[preset]) {
    loadDirPreset(preset);
  } else if (CURRENT_TAB === "sphaera") {
    if (SPHAERA_PRESETS_JS.clime[preset]) loadSphClimePreset(preset);
    else if (SPHAERA_PRESETS_JS.cities[preset]) loadSphCityPreset(preset);
    else if (SPHAERA_PRESETS_JS.babylonian[preset]) loadBabPreset(preset);
  } else if (CURRENT_TAB === "geom") {
    const geomPresets = {
      hadrian_l76: ["1° Aquarius 00'", "22° Scorpio 00'", "23.68"],
      am571: ["27° Libra 54'", "24° Cancer 47'", "23.61"],
      am749: ["27° Virgo 00'", "27° Gemini 23'", "23.61"],
      am809: ["27° Leo 27'", "26° Taurus 40'", "23.61"],
      am809p: ["7° Leo 27'", "26° Taurus 40'", "23.61"],
    };
    if (geomPresets[preset]) {
      const [a, m, e] = geomPresets[preset];
      document.getElementById("geom-asc").value = a;
      document.getElementById("geom-mc").value = m;
      document.getElementById("geom-eps").value = e;
      runGeomSolver();
    }
  }
}

document.querySelectorAll("#main-tabs button").forEach(btn => {
  btn.addEventListener("click", () => activateTab(btn.dataset.tab, { focus: false }));
});
document.querySelectorAll(".lens-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    applyLens(btn.dataset.lens);
    const curBtn = document.querySelector(`#main-tabs button[data-tab="${CURRENT_TAB}"]`);
    if (curBtn && curBtn.classList.contains("hidden-by-lens")) {
      activateTab("home", { focus: false, skipUrl: true });
    }
    syncUrlState();
  });
});
document.querySelectorAll("[data-open-tool]").forEach(btn => {
  btn.addEventListener("click", () => {
    const tab = btn.dataset.openTool;
    const ex = btn.dataset.loadExample || "";
    activateTab(tab, {
      lens: btn.dataset.openLens || CURRENT_LENS,
      focus: !ex && btn.dataset.openFocus === "1",
    });
    if (ex) loadWorkedExample(tab, ex);
    window.scrollTo(0, 0);
  });
});
document.getElementById("btn-exit-focus").addEventListener("click", () => {
  CURRENT_FOCUS = false;
  applyFocusChrome();
  syncUrlState();
});
document.getElementById("btn-back-overview").addEventListener("click", () => {
  activateTab("home", { lens: "all", focus: false });
  window.scrollTo(0, 0);
});
document.getElementById("brand-home").addEventListener("click", (ev) => {
  ev.preventDefault();
  activateTab("home", { lens: "all", focus: false });
});

document.querySelectorAll("[data-chain-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadChainPreset(btn.dataset.chainPreset));
});
document.querySelectorAll("[data-geom-asc]").forEach(btn => {
  btn.addEventListener("click", () => {
    document.getElementById("geom-asc").value = btn.dataset.geomAsc;
    document.getElementById("geom-mc").value = btn.dataset.geomMc;
    document.getElementById("geom-eps").value = btn.dataset.geomEps;
    runGeomSolver();
  });
});
document.getElementById("btn-chain-run").addEventListener("click", runChainAudit);
document.getElementById("btn-chain-copy").addEventListener("click", () => {
  const el = document.getElementById("chain-copied");
  if (navigator.clipboard && LAST_CHAIN_MD) {
    navigator.clipboard.writeText(LAST_CHAIN_MD).then(() => {
      el.textContent = "Copied!";
      setTimeout(() => { el.textContent = ""; }, 1800);
    }).catch(() => {
      el.textContent = "Clipboard unavailable on this origin.";
      setTimeout(() => { el.textContent = ""; }, 2200);
    });
  }
});
document.getElementById("btn-geom-run").addEventListener("click", runGeomSolver);
document.getElementById("btn-hr-run").addEventListener("click", runHourCheck);
document.getElementById("btn-abjad-run").addEventListener("click", () => runAbjad());
document.getElementById("abjad-max").addEventListener("change", () => runAbjad());
document.getElementById("conj-filter").addEventListener("change", renderConjTable);
document.getElementById("btn-conj-csv").addEventListener("click", exportConjCSV);
document.getElementById("btn-pr-run").addEventListener("click", runProfCalc);
document.querySelectorAll("[data-alm-preset]").forEach(btn => {
  btn.addEventListener("click", () => {
    const k = btn.dataset.almPreset;
    const map = {
      hadrian_l76: [76,1,24,6,"julian"],
      antigonus_l40: [40,4,5,10,"julian"],
      antoninus_139: [139,5,17,12,"julian"],
      conjunction_1504: [1504,5,25,12,"julian"],
    };
    const [y,m,d,h,c] = map[k];
    document.getElementById("alm-year").value = y;
    document.getElementById("alm-month").value = m;
    document.getElementById("alm-day").value = d;
    document.getElementById("alm-hour").value = h;
    document.getElementById("alm-cal").value = c;
    runAlmagestCalc();
  });
});
document.getElementById("btn-alm-run").addEventListener("click", runAlmagestCalc);
document.getElementById("btn-ha-run").addEventListener("click", runHoroscopeAuditJS);
document.getElementById("ha-preset").addEventListener("change", runHoroscopeAuditJS);
document.getElementById("btn-pal-run").addEventListener("click", runPalExplorer);
document.getElementById("pal-script").addEventListener("change", runPalExplorer);
document.getElementById("pal-max").addEventListener("change", runPalExplorer);

/* v0.3 instruments: houses, zij */
document.getElementById("btn-houses-run").addEventListener("click", runHousesCompute);
document.getElementById("houses-system").addEventListener("change", runHousesCompute);
document.querySelectorAll("[data-house-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadHousePreset(btn.dataset.housePreset));
});
document.getElementById("btn-houses-inv-run").addEventListener("click", runHouseInverter);
document.querySelectorAll("[data-house-inv-preset]").forEach(btn => {
  btn.addEventListener("click", () => {
    const k = btn.dataset.houseInvPreset;
    if (k === "campanus_morin") {
      const hc = computeHousesJS(parseSexagJS("284;27"), 48 + 50 / 60, 23.5, "campanus");
      document.getElementById("houses-inv-input").value = [10, 11, 12, 1, 2, 3].map(h => `${h} = ${fmtLon(hc.cusps[h - 1])}`).join("\n");
      document.getElementById("houses-inv-lat").value = "";
    } else if (HOUSE_INV_PRESETS_JS[k]) {
      document.getElementById("houses-inv-input").value = HOUSE_INV_PRESETS_JS[k];
      document.getElementById("houses-inv-lat").value = "";
    }
    document.getElementById("houses-inv-eps").value = "23.5";
    runHouseInverter();
  });
});
document.getElementById("btn-zij-run").addEventListener("click", runZijCompare);
document.querySelectorAll("[data-zij-preset]").forEach(btn => {
  btn.addEventListener("click", () => {
    const [y, m, d, h, c] = ZIJ_PRESET_DATES[btn.dataset.zijPreset];
    document.getElementById("zij-year").value = y;
    document.getElementById("zij-month").value = m;
    document.getElementById("zij-day").value = d;
    document.getElementById("zij-hour").value = h;
    document.getElementById("zij-cal").value = c;
    runZijCompare();
  });
});
document.getElementById("btn-zij-dec-run").addEventListener("click", runZijCrack);
document.getElementById("zij-dec-quantum").addEventListener("change", runZijCrack);
document.querySelectorAll("[data-zij-dec-preset]").forEach(btn => {
  btn.addEventListener("click", () => {
    const k = btn.dataset.zijDecPreset;
    document.getElementById("zij-dec-input").value = k === "battani"
      ? zijDemoDeclinationTable(ZIJ_MODELS_JS.battani_sabi.obliquity, 6, -18)
      : zijDemoDeclinationTable(ZIJ_MODELS_JS.ptolemy_almagest.obliquity, 9, 20);
    document.getElementById("zij-dec-quantum").value = "1";
    runZijCrack();
  });
});
document.getElementById("btn-zij-eq-run").addEventListener("click", runZijEquationCrack);
document.querySelectorAll("[data-zij-eq-preset]").forEach(btn => {
  btn.addEventListener("click", () => {
    document.getElementById("zij-eq-input").value = btn.dataset.zijEqPreset === "displaced"
      ? zijDemoEquationTable("ilkhani_paradosis", true)
      : zijDemoEquationTable("ptolemy_almagest", false);
    runZijEquationCrack();
  });
});
document.getElementById("btn-zij-sexag-run").addEventListener("click", runZijSexag);
document.getElementById("btn-zij-for-run").addEventListener("click", runZijForensics);
document.getElementById("zij-for-mode").addEventListener("change", runZijForensics);
document.getElementById("zij-for-quantum").addEventListener("change", runZijForensics);
document.querySelectorAll("[data-forensics-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadForensicsPreset(btn.dataset.forensicsPreset));
});

/* v0.4 instrument: primary directions */
document.getElementById("btn-dir-run").addEventListener("click", runDirPair);
["dir-aspect", "dir-system", "dir-motion", "dir-ray", "dir-key", "dir-opp"].forEach(id => {
  document.getElementById(id).addEventListener("change", runDirPair);
});
document.getElementById("btn-dir-scan").addEventListener("click", runDirScan);
document.getElementById("dir-scan-aspects").addEventListener("change", runDirScan);
document.getElementById("btn-dir-rapt").addEventListener("click", runDirRapt);
document.getElementById("btn-dir-inv").addEventListener("click", runDirInverse);
document.getElementById("dir-inv-motion").addEventListener("change", runDirInverse);
document.querySelectorAll("[data-dir-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadDirPreset(btn.dataset.dirPreset));
});
document.querySelectorAll("[data-dir-inv-preset]").forEach(btn => {
  btn.addEventListener("click", () => {
    if (btn.dataset.dirInvPreset === "regio1559") {
      document.getElementById("dir-ramc").value = "117;28";
      document.getElementById("dir-lat").value = "48";
      document.getElementById("dir-eps").value = "23.5";
      document.getElementById("dir-aya").value = "0";
      document.getElementById("dir-inv-sig").value = "25° Virgo 00'";
      document.getElementById("dir-inv-beta").value = "0";
      document.getElementById("dir-inv-arc").value = "24";
      document.getElementById("dir-inv-motion").value = "converse_true";
      runDirInverse();
    }
  });
});

/* v0.5 instruments: fixed stars & heliacal phases, court astrology */
document.getElementById("btn-ph-star-run").addEventListener("click", runPhStar);
document.getElementById("ph-star").addEventListener("change", runPhStar);
document.getElementById("btn-ph-audit-run").addEventListener("click", runPhAudit);
document.getElementById("btn-ph-hel-run").addEventListener("click", runPhHeliacal);
document.getElementById("btn-ph-par-run").addEventListener("click", runPhParans);
document.getElementById("btn-ph-goal-run").addEventListener("click", runPhGoal);
document.getElementById("ph-goal-body").addEventListener("change", runPhGoal);
document.querySelectorAll("[data-ph-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadPhPreset("star", btn.dataset.phPreset));
});
document.querySelectorAll("[data-ph-hel-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadPhPreset("heliacal", btn.dataset.phHelPreset));
});
document.getElementById("btn-ct-hr-run").addEventListener("click", runCtHours);
document.getElementById("btn-ct-dec-run").addEventListener("click", runCtDecumbiture);
document.getElementById("btn-ct-cos-run").addEventListener("click", runCtCosmology);
document.getElementById("ct-cos-kind").addEventListener("change", runCtCosmology);
document.querySelectorAll("[data-ct-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadCtPreset(btn.dataset.ctPreset));
});

/* v1.1 instrument: De Sphaera, Noteworthy Cities & Babylonian ZODIAC */
document.getElementById("btn-sph-clime-run").addEventListener("click", runSphClime);
document.getElementById("sph-gnomon").addEventListener("change", runSphClime);
document.getElementById("btn-sph-par-run").addEventListener("click", runSphParallels);
document.getElementById("btn-sph-city-run").addEventListener("click", runSphCity);
document.getElementById("sph-city-a").addEventListener("change", runSphCity);
document.getElementById("sph-city-b").addEventListener("change", runSphCity);
document.getElementById("sph-city-mode").addEventListener("change", runSphCity);
document.getElementById("btn-sph-stretch-run").addEventListener("click", runSphStretch);
document.getElementById("btn-bab-sys-run").addEventListener("click", runBabSystem);
document.getElementById("bab-model").addEventListener("change", runBabSystem);
document.getElementById("btn-bab-anaph-run").addEventListener("click", runBabAnaphora);
document.getElementById("bab-anaph-scheme").addEventListener("change", runBabAnaphora);
document.getElementById("btn-bab-dod-run").addEventListener("click", runBabDodekatemoria);
document.querySelectorAll("[data-sph-clime-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadSphClimePreset(btn.dataset.sphClimePreset));
});
document.querySelectorAll("[data-sph-city-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadSphCityPreset(btn.dataset.sphCityPreset));
});
document.querySelectorAll("[data-bab-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadBabPreset(btn.dataset.babPreset));
});

/* v1.2 instruments: Astrolabe Plate, Mercator Loxodrome, Magini/AlchemEast & 100-Chart Historical Sylloge */
document.getElementById("btn-ast-run").addEventListener("click", () => runSphAstrolabe());
document.getElementById("btn-mer-run").addEventListener("click", runSphMercator);
document.querySelectorAll("[data-ast-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadAstPreset(btn.dataset.astPreset));
});
document.getElementById("btn-mag-run").addEventListener("click", runCtMagini);
document.getElementById("btn-alk-run").addEventListener("click", runCtAlkindi);
document.getElementById("btn-miz-run").addEventListener("click", runCtMizan);
document.querySelectorAll("[data-mag-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadMagPreset(btn.dataset.magPreset));
});
document.querySelectorAll("[data-iatro-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadIatroPreset(btn.dataset.iatroPreset));
});
["cor-trad", "cor-house", "cor-ephem"].forEach(id => {
  document.getElementById(id).addEventListener("change", renderCorpusList);
});
document.getElementById("cor-search").addEventListener("input", renderCorpusList);

/* v1.3 instruments: Galileo 1610 Medicean Stars, Bruno/Tusi, Solar Revolutions, Firdaria/Decennials & Bianchini 1495 */
document.getElementById("btn-med-run").addEventListener("click", runCtMedicean);
document.getElementById("med-mode").addEventListener("change", runCtMedicean);
document.querySelectorAll("[data-med-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadMediceanPreset(btn.dataset.medPreset));
});
document.getElementById("btn-bg-run").addEventListener("click", runCtBrunoTusi);
document.getElementById("btn-rev-run").addEventListener("click", runPdRevolution);
document.getElementById("rev-canon").addEventListener("change", runPdRevolution);
document.querySelectorAll("[data-rev-preset]").forEach(btn => {
  btn.addEventListener("click", () => loadRevPreset(btn.dataset.revPreset));
});
document.getElementById("btn-tl-run").addEventListener("click", runPdTimeLords);
["rev-sect", "rev-valens-basis"].forEach(id => {
  document.getElementById(id).addEventListener("change", runPdTimeLords);
});
document.getElementById("btn-bia-run").addEventListener("click", runPdBianchini);
document.getElementById("bia-aspect").addEventListener("change", runPdBianchini);

/* Scholarly footnotes and chart diagrams (delegated so re-rendered output stays wired) */
function copyTextToClipboard(text) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    return navigator.clipboard.writeText(text);
  }
  return new Promise((resolve, reject) => {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(ta);
      ok ? resolve() : reject(new Error("copy refused"));
    } catch (err) { reject(err); }
  });
}

function downloadChartSvg(box) {
  const view = box.querySelector(".chart-view:not([hidden]) svg") || box.querySelector("svg");
  if (!view) return;
  const style = box.querySelector(".chart-view:not([hidden])");
  const kind = style && style.dataset.style ? style.dataset.style : (box.dataset.svgKind || "wheel");
  const css = kind === "residuals" ? RESID_STANDALONE_CSS : (kind === "astrolabe" ? ASTROLABE_STANDALONE_CSS : (kind === "medicean" ? MEDICEAN_STANDALONE_CSS : CHART_STANDALONE_CSS));
  const ns = "http:" + "//www.w3.org/2000/svg";
  const markup = view.outerHTML
    .replace("<svg ", `<svg xmlns="${ns}" style="background:#fff;color:#111" `)
    .replace(/(<svg[^>]*>)/, `$1<style>${css}</style>`);
  const blob = new Blob([markup], { type: "image/svg+xml" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `sidera_${kind}.svg`;
  a.click();
}

document.addEventListener("click", ev => {
  const target = ev.target && ev.target.closest ? ev.target : null;
  if (!target) return;
  const copyBtn = target.closest("[data-copy-footnote]");
  if (copyBtn) {
    const box = copyBtn.closest(".footnote-box");
    const textEl = box && box.querySelector(".footnote-text");
    const fb = box && box.querySelector(".copy-feedback");
    if (!textEl) return;
    const say = (msg, ms) => { if (fb) { fb.textContent = msg; setTimeout(() => { fb.textContent = ""; }, ms); } };
    copyTextToClipboard(textEl.textContent).then(() => say("Copied!", 1800)).catch(() => say("Clipboard unavailable. Select the footnote and copy it by hand.", 3200));
    return;
  }
  const latexBtn = target.closest("[data-copy-latex]");
  if (latexBtn) {
    const box = latexBtn.closest(".footnote-box");
    const fb = box && box.querySelector(".copy-feedback");
    const textEl = box && box.querySelector(".footnote-text");
    const say = (msg, ms) => { if (fb) { fb.textContent = msg; setTimeout(() => { fb.textContent = ""; }, ms); } };
    if (latexBtn.dataset.forensicsLatex === "1" && LAST_FORENSICS_LATEX) {
      copyTextToClipboard(LAST_FORENSICS_LATEX).then(() => say("Critical-apparatus LaTeX (†) copied.", 2000))
        .catch(() => say("Clipboard unavailable. LaTeX could not be copied.", 3200));
      return;
    }
    const scope = box && box.parentElement;
    const tables = scope ? Array.from(scope.querySelectorAll("table")) : [];
    const grids = tables.map(t => Array.from(t.rows).map(tr => Array.from(tr.cells).map(td => td.textContent.trim())));
    const latex = resultLatexJS(grids, textEl ? textEl.textContent : "");
    copyTextToClipboard(latex).then(() => say(grids.length ? `LaTeX copied (${grids.length} table${grids.length > 1 ? "s" : ""}).` : "LaTeX footnote copied.", 2000))
      .catch(() => say("Clipboard unavailable. LaTeX could not be copied.", 3200));
    return;
  }
  const dishasBtn = target.closest("[data-copy-dishas]");
  if (dishasBtn) {
    const box = dishasBtn.closest(".footnote-box");
    const fb = box && box.querySelector(".copy-feedback");
    const say = (msg, ms) => { if (fb) { fb.textContent = msg; setTimeout(() => { fb.textContent = ""; }, ms); } };
    if (!LAST_FORENSICS_DISHAS) { say("Nothing to export.", 1800); return; }
    copyTextToClipboard(LAST_FORENSICS_DISHAS).then(() => say("DISHAS JSON copied.", 2000))
      .catch(() => say("Clipboard unavailable. DISHAS JSON could not be copied.", 3200));
    return;
  }
  const aspBtn = target.closest("[data-chart-aspects]");
  if (aspBtn) {
    const box = aspBtn.closest("[data-chart-box]");
    if (!box) return;
    const on = aspBtn.getAttribute("aria-pressed") !== "true";
    aspBtn.setAttribute("aria-pressed", on ? "true" : "false");
    aspBtn.classList.toggle("active", on);
    box.querySelectorAll("g.c-aspects").forEach(g => { if (on) g.removeAttribute("display"); else g.setAttribute("display", "none"); });
    return;
  }
  const styleBtn = target.closest("[data-chart-style]");
  if (styleBtn) {
    const box = styleBtn.closest("[data-chart-box]");
    if (!box) return;
    const want = styleBtn.dataset.chartStyle;
    box.querySelectorAll("[data-chart-style]").forEach(b => {
      const on = b.dataset.chartStyle === want;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    box.querySelectorAll(".chart-view").forEach(v => { v.hidden = v.dataset.style !== want; });
    return;
  }
  const corItem = target.closest("[data-cor-id]");
  if (corItem) {
    selectCorpusChart(corItem.dataset.corId);
    return;
  }
  const corLoad = target.closest("[data-cor-load]");
  if (corLoad) {
    loadCorpusChartIntoAuditor(corLoad.dataset.corLoad);
    return;
  }
  const corDishas = target.closest("[data-cor-dishas]");
  if (corDishas) {
    const box = corDishas.closest(".footnote-box");
    const fb = box && box.querySelector(".copy-feedback");
    const say = (msg, ms) => { if (fb) { fb.textContent = msg; setTimeout(() => { fb.textContent = ""; }, ms); } };
    if (!LAST_CORPUS_DISHAS) { say("Nothing to export.", 1800); return; }
    copyTextToClipboard(LAST_CORPUS_DISHAS).then(() => say("DISHAS JSON copied.", 2000))
      .catch(() => say("Clipboard unavailable. DISHAS JSON could not be copied.", 3200));
    return;
  }
  const dl = target.closest("[data-download-svg]");
  if (dl) {
    const box = dl.closest("[data-chart-box]");
    if (box) downloadChartSvg(box);
  }
});

buildAbjadGrid();
computeConjComparison();
runChainAudit();
runGeomSolver();
runHourCheck();
runAbjad(17);
renderConjTable();
runProfCalc();
runAlmagestCalc();
runHoroscopeAuditJS();
renderCorpusList();
runPalExplorer();
document.getElementById("zij-dec-input").value = zijDemoDeclinationTable(ZIJ_MODELS_JS.ptolemy_almagest.obliquity, 9, 20);
document.getElementById("zij-eq-input").value = zijDemoEquationTable("ptolemy_almagest", false);
renderZijGlossary();
runHousesCompute();
runHouseInverter();
runZijCompare();
loadForensicsPreset("almagest_declination");
runZijCrack();
runZijEquationCrack();
runZijSexag();
runDirPair();
runDirScan();
runDirRapt();
runDirInverse();
runPdRevolution();
runPdTimeLords();
runPdBianchini();
populateStarSelects();
runPhStar();
runPhHeliacal();
runPhParans();
runPhGoal();
runCtHours();
runCtDecumbiture();
runCtMagini();
runCtMizan();
runCtCosmology();
runCtMedicean();
runCtBrunoTusi();
populateCitySelects();
runSphClime();
runSphCity();
runSphAstrolabe("Rhodes");
runSphMercator();
runBabSystem();
runBabAnaphora();
runBabDodekatemoria();

(function initFromQuery() {
  const qs = new URLSearchParams(window.location.search || "");
  const lensParam = (qs.get("tradition") || "all").toLowerCase();
  const normalizedLens = lensParam === "latin" ? "greek" : (lensParam === "arabic" ? "persian" : lensParam);
  const toolParam = (qs.get("tool") || qs.get("view") || "home").toLowerCase();
  const focusParam = qs.get("focus") === "1";
  const presetParam = qs.get("preset");
  const valParam = qs.get("val");
  applyLens(VALID_LENSES.has(normalizedLens) ? normalizedLens : "all");
  activateTab(VALID_TABS.has(toolParam) ? toolParam : "home", { focus: focusParam, skipUrl: true });
  applyPresetParam(presetParam, valParam);
})();
