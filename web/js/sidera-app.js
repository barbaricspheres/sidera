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
      <div class="callout ok"><strong>${val}</strong> = <span class="ar" style="font-size:24px;">${escHtml(ar)}</span> <code>(${escHtml(tr)})</code> · ${nbs.length} attested single-step neighbor(s) in 0–${maxVal}.</div>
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
  const tr = rows.map(r => `<tr style="${!r.same?'background:var(--accent-soft);':''}">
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
    let html = `<div class="callout ok"><strong>${v}</strong> (${escHtml(sc)}) = <strong style="font-size:16px;">${escHtml(g)}</strong> · ${nbs.length} attested scribal neighbors in 0–${mx}</div>`;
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

const FOOTNOTE_TAG = "Sidera v1.0-rc1 (offline browser workbench)";

function footnoteHtml(text) {
  return `<div class="footnote-box"><div class="footnote-label">Scholarly footnote</div>` +
    `<div class="footnote-text">${escHtml(text)}</div>` +
    `<div class="footnote-actions"><button type="button" class="btn ghost" data-copy-footnote>Copy Footnote</button>` +
    `<button type="button" class="btn ghost" data-copy-latex title="Copy the result tables as LaTeX (booktabs) together with the scholarly footnote">Copy LaTeX</button>` +
    `<span class="copy-feedback" role="status" aria-live="polite"></span></div></div>`;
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
        compareRows += `<tr${sys === system ? ' style="background:var(--accent-soft);"' : ""}><td>${escHtml(HOUSE_SYSTEM_LABELS_JS[sys])}</td>${[10, 11, 12, 1, 2, 3].map(h => `<td class="mono">${escHtml(fmtLon(h2.cusps[h - 1]))}</td>`).join("")}</tr>`;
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

/* --- TAB SWITCHING & INIT --- */
const VALID_TABS = new Set(["home", "chain", "geom", "abjad", "conj", "almagest", "houses", "zij", "directions", "phasis", "courts"]);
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
  } else if (CURRENT_TAB === "directions" && DIR_PRESETS_JS[preset]) {
    loadDirPreset(preset);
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
    activateTab(btn.dataset.openTool, {
      lens: btn.dataset.openLens || CURRENT_LENS,
      focus: btn.dataset.openFocus === "1",
    });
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
  const kind = style && style.dataset.style ? style.dataset.style : "wheel";
  const ns = "http:" + "//www.w3.org/2000/svg";
  const markup = view.outerHTML
    .replace("<svg ", `<svg xmlns="${ns}" style="background:#fff;color:#111" `)
    .replace(/(<svg[^>]*>)/, `$1<style>${CHART_STANDALONE_CSS}</style>`);
  const blob = new Blob([markup], { type: "image/svg+xml" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `sidera_chart_${kind}.svg`;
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
    const scope = box && box.parentElement;
    const tables = scope ? Array.from(scope.querySelectorAll("table")) : [];
    const grids = tables.map(t => Array.from(t.rows).map(tr => Array.from(tr.cells).map(td => td.textContent.trim())));
    const latex = resultLatexJS(grids, textEl ? textEl.textContent : "");
    const say = (msg, ms) => { if (fb) { fb.textContent = msg; setTimeout(() => { fb.textContent = ""; }, ms); } };
    copyTextToClipboard(latex).then(() => say(grids.length ? `LaTeX copied (${grids.length} table${grids.length > 1 ? "s" : ""}).` : "LaTeX footnote copied.", 2000))
      .catch(() => say("Clipboard unavailable. LaTeX could not be copied.", 3200));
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
runPalExplorer();
document.getElementById("zij-dec-input").value = zijDemoDeclinationTable(ZIJ_MODELS_JS.ptolemy_almagest.obliquity, 9, 20);
document.getElementById("zij-eq-input").value = zijDemoEquationTable("ptolemy_almagest", false);
renderZijGlossary();
runHousesCompute();
runHouseInverter();
runZijCompare();
runZijCrack();
runZijEquationCrack();
runZijSexag();
runDirPair();
runDirScan();
runDirRapt();
runDirInverse();
populateStarSelects();
runPhStar();
runPhHeliacal();
runPhParans();
runPhGoal();
runCtHours();
runCtDecumbiture();
runCtCosmology();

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
