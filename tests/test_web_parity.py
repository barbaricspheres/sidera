"""Cross-language numerical parity, DOM/XSS safety, and CLI ergonomics tests for Sidera v0.2."""

from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

import sidera
from sidera import cli
from sidera.abjad import abjad_neighbors, to_abjad
from sidera.bounds import BoundSystem, bound_at
from sidera.conjunctions import compare_mean_series
from sidera.core import oblique_ascension, parse_lon, signed_diff, solve_latitude_from_asc_mc
from sidera.ephem import SEVEN_CLASSICAL
from sidera.eras import (
    alexandrian_to_jd,
    gregorian_to_jd,
    historical_to_jd,
    jd_to_alexandrian,
    jd_to_calendar,
    jd_to_nabonassar,
    jd_to_philip,
    jd_to_yazdijird,
    julian_to_jd,
    nabonassar_to_jd,
    philip_to_jd,
    yazdijird_to_jd,
)
from sidera.horoscopes import BENCHMARK_HOROSCOPES, audit_benchmark
from sidera.paleography import greek_encode, greek_neighbors, latin_roman_neighbors, roman_encode
from sidera.ptolemy import almagest_all_planets

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML_PATH = REPO_ROOT / "web" / "index.html"


def _load_pure_js() -> tuple[str, str]:
    html = HTML_PATH.read_text(encoding="utf-8")
    match = re.search(r"<script>([\s\S]*?)</script>", html)
    assert match is not None, "Expected inline <script> block in web/index.html"
    full_js = match.group(1)
    pure_js = full_js.split("/* --- TAB SWITCHING & INIT --- */")[0]
    return html, pure_js


def _run_node_json(js_code: str) -> dict:
    proc = subprocess.run(["node", "-e", js_code], check=True, capture_output=True, text=True)
    return json.loads(proc.stdout.strip())


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_matches_python_core_and_conjunctions():
    html, pure_js = _load_pure_js()
    html_markup = re.sub(r"<script[\s\S]*?</script>", "", html, flags=re.I)
    assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", html_markup, re.I)

    harness = (
        pure_js
        + """
        computeConjComparison();
        const out = {
          dykesParse: parseLon("5° Gemini 30'"),
          threeNumParse: parseLon("13 35 27 Pisces"),
          oaBaghdad: oaOf(parseLon("17° Leo 00'"), 33.31, 23.58),
          lat571: solveLat(parseLon("27° Libra 54'"), parseLon("24° Cancer 47'"), 23.61),
          disagreements: CONJ_DATA.filter(r => !r.same).map(r => ({k: r.k, yr: r.calM.year, dDeg: r.dDeg, dDays: r.dDays}))
        };
        console.log(JSON.stringify(out));
        """
    )
    js = _run_node_json(harness)

    assert abs(js["dykesParse"] - parse_lon("5° Gemini 30'")) < 1e-9
    assert abs(js["threeNumParse"] - parse_lon("13 35 27 Pisces")) < 1e-9
    assert abs(js["oaBaghdad"] - oblique_ascension(parse_lon("17° Leo 00'"), 33.31, 23.58)) < 1e-9

    py_lat = solve_latitude_from_asc_mc(parse_lon("27° Libra 54'"), parse_lon("24° Cancer 47'"), 23.61)
    assert py_lat.latitude_deg is not None
    assert abs(js["lat571"]["lat"] - py_lat.latitude_deg) < 1e-9

    py_dis = [r for r in compare_mean_series() if not r.sign_agrees]
    assert len(js["disagreements"]) == len(py_dis) == 3
    for j_row, p_row in zip(js["disagreements"], py_dis):
        assert j_row["k"] == p_row.row_index
        assert j_row["yr"] == p_row.meeus_year
        assert abs(j_row["dDeg"] - p_row.delta_deg) < 1e-4
        assert abs(j_row["dDays"] - p_row.delta_days) < 1e-2


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_almagest_parity_across_five_epochs():
    _, pure_js = _load_pure_js()
    epochs = {
        "747BC_nabonassar": (-746, 2, 26, 10.0, "julian"),
        "AD76_hadrian": (76, 1, 24, 6.0, "julian"),
        "AD140_equinox": (140, 3, 22, 11.0, "julian"),
        "AD1492_columbus": (1492, 10, 12, 12.0, "julian"),
        "AD1504_conjunction": (1504, 5, 25, 12.0, "julian"),
    }
    harness = (
        pure_js
        + f"""
        const epochs = {json.dumps(epochs)};
        const out = {{}};
        for (const [k, [y, m, d, h, cal]] of Object.entries(epochs)) {{
          const jd = eraToJd(cal, y, m, d, h);
          out[k] = {{ jd, pos: almagestAllPlanets(jd) }};
        }}
        console.log(JSON.stringify(out));
        """
    )
    js = _run_node_json(harness)

    for label, (y, m, d, h, _cal) in epochs.items():
        py_jd = julian_to_jd(y, m, d, h)
        assert abs(js[label]["jd"] - py_jd) < 1e-9, f"{label} JD mismatch"
        py_alm = almagest_all_planets(py_jd)
        for body in SEVEN_CLASSICAL:
            j_pos = js[label]["pos"][body]
            p_pos = py_alm[body]
            assert abs(signed_diff(j_pos["lon"], p_pos.true_lon_deg)) < 1e-9, f"{label} {body} true lon mismatch"
            assert abs(signed_diff(j_pos["meanLon"], p_pos.mean_lon_deg)) < 1e-9, f"{label} {body} mean lon mismatch"
            assert abs(j_pos["eqCtr"] - p_pos.eq_center_deg) < 1e-9, f"{label} {body} eqCtr mismatch"
            assert abs(j_pos["eqAnom"] - p_pos.eq_anomaly_deg) < 1e-9, f"{label} {body} eqAnom mismatch"


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_all_six_eras_and_calendar_conversions():
    _, pure_js = _load_pure_js()
    harness = (
        pure_js
        + """
        let gapError = false;
        try { eraToJd("historical", 1582, 10, 10, 0); } catch (e) { gapError = true; }
        const out = {
          gapError,
          julianBC: eraToJd("julian", -746, 2, 26, 10.0),
          julianHad: eraToJd("julian", 76, 1, 24, 6.0),
          greg1582: eraToJd("gregorian", 1582, 10, 15, 0.0),
          greg2025: eraToJd("gregorian", 2025, 3, 20, 9.0),
          histOct4: eraToJd("historical", 1582, 10, 4, 0.0),
          histOct15: eraToJd("historical", 1582, 10, 15, 0.0),
          nab1: eraToJd("nabonassar", 1, 1, 1, 0.0),
          nab823: eraToJd("nabonassar", 823, 6, 23, -6.0),
          nabAlex: eraToJd("nabonassar", 1, 1, 1, 0.0, 30.0),
          phi1: eraToJd("philip", 1, 1, 1, 0.0),
          phi462: eraToJd("philip", 462, 11, 2, 0.0),
          alex1: eraToJd("alexandrian", 1, 1, 1, 0.0),
          alexLeapEpag6: eraToJd("alexandrian", 3, 13, 6, 12.0),
          alexHad: eraToJd("alexandrian", -208, 5, 28, 6.0),
          yz1: eraToJd("yazdijird", 1, 1, 1, 0.0),
          yz873: eraToJd("yazdijird", 873, 7, 17, 12.0),
          fwd: {},
        };
        const sampleJds = {
          bc: julianToJd(-44, 3, 15, 12.0),
          had: julianToJd(76, 1, 24, 6.0),
          post1582_sep: gregorianToJd(1600, 9, 5, 12.0),
          post1582_jan: gregorianToJd(1901, 1, 5, 12.0),
        };
        for (const [k, jd] of Object.entries(sampleJds)) {
          out.fwd[k] = {
            jd,
            calJul: jdToCal(jd, "julian"),
            calGreg: jdToCal(jd, "gregorian"),
            nab: jdToVagueEra(jd, JD_NABONASSAR_NOON - 0.5, "Nabonassar", EGYPTIAN_MONTHS),
            phi: jdToVagueEra(jd, JD_PHILIP_NOON - 0.5, "Philip", EGYPTIAN_MONTHS),
            alex: jdToAlexandrian(jd),
            yz: jdToVagueEra(jd, JD_YAZDIJIRD_MIDNIGHT, "Yazdijird", PERSIAN_MONTHS),
          };
        }
        console.log(JSON.stringify(out));
        """
    )
    js = _run_node_json(harness)

    assert js["gapError"] is True
    assert abs(js["julianBC"] - julian_to_jd(-746, 2, 26, 10.0)) < 1e-9
    assert abs(js["julianHad"] - julian_to_jd(76, 1, 24, 6.0)) < 1e-9
    assert abs(js["greg1582"] - gregorian_to_jd(1582, 10, 15, 0.0)) < 1e-9
    assert abs(js["greg2025"] - gregorian_to_jd(2025, 3, 20, 9.0)) < 1e-9
    assert abs(js["histOct4"] - historical_to_jd(1582, 10, 4, 0.0)) < 1e-9
    assert abs(js["histOct15"] - historical_to_jd(1582, 10, 15, 0.0)) < 1e-9
    assert abs((js["histOct15"] - js["histOct4"]) - 1.0) < 1e-9
    assert abs(js["nab1"] - nabonassar_to_jd(1, 1, 1, 0.0)) < 1e-9
    assert abs(js["nab823"] - nabonassar_to_jd(823, 6, 23, -6.0)) < 1e-9
    assert abs(js["nabAlex"] - nabonassar_to_jd(1, 1, 1, 0.0, lon_deg=30.0)) < 1e-9
    assert abs(js["phi1"] - philip_to_jd(1, 1, 1, 0.0)) < 1e-9
    assert abs(js["phi462"] - philip_to_jd(462, 11, 2, 0.0)) < 1e-9
    assert abs(js["alex1"] - alexandrian_to_jd(1, 1, 1, 0.0)) < 1e-9
    assert abs(js["alexLeapEpag6"] - alexandrian_to_jd(3, 13, 6, 12.0)) < 1e-9
    assert abs(js["alexHad"] - alexandrian_to_jd(-208, 5, 28, 6.0)) < 1e-9
    assert abs(js["yz1"] - yazdijird_to_jd(1, 1, 1, 0.0)) < 1e-9
    assert abs(js["yz873"] - yazdijird_to_jd(873, 7, 17, 12.0)) < 1e-9

    for label, row in js["fwd"].items():
        jd = row["jd"]
        jy, jm, jd_d, jh = jd_to_calendar(jd, "julian")
        gy, gm, gd_d, gh = jd_to_calendar(jd, "gregorian")
        assert (row["calJul"]["year"], row["calJul"]["month"], row["calJul"]["day"]) == (jy, jm, jd_d), label
        assert abs(row["calJul"]["hour"] - jh) < 1e-9
        assert (row["calGreg"]["year"], row["calGreg"]["month"], row["calGreg"]["day"]) == (gy, gm, gd_d), label
        assert abs(row["calGreg"]["hour"] - gh) < 1e-9
        assert row["nab"] == jd_to_nabonassar(jd).format()
        assert row["phi"] == jd_to_philip(jd).format()
        assert row["alex"] == jd_to_alexandrian(jd).format()
        assert row["yz"] == jd_to_yazdijird(jd).format()


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_all_three_bound_systems_across_360_degrees():
    _, pure_js = _load_pure_js()
    harness = (
        pure_js
        + """
        const out = { egyptian: [], ptolemaic: [], chaldeanDay: [], chaldeanNight: [], edges: {} };
        for (let d = 0; d < 360; d++) {
          out.egyptian.push(boundLordJS(d, "egyptian"));
          out.ptolemaic.push(boundLordJS(d, "ptolemaic"));
          out.chaldeanDay.push(boundLordJS(d, "chaldean", true));
          out.chaldeanNight.push(boundLordJS(d, "chaldean", false));
        }
        for (const x of [0.0, 5.999999, 6.0, 29.999999, 359.999999, -1e-16]) {
          out.edges[String(x)] = [
            boundLordJS(x, "egyptian"),
            boundLordJS(x, "ptolemaic"),
            boundLordJS(x, "chaldean", true),
            boundLordJS(x, "chaldean", false),
          ];
        }
        console.log(JSON.stringify(out));
        """
    )
    js = _run_node_json(harness)

    for d in range(360):
        assert js["egyptian"][d] == bound_at(float(d), BoundSystem.EGYPTIAN).lord, f"Egyptian mismatch at {d}°"
        assert js["ptolemaic"][d] == bound_at(float(d), BoundSystem.PTOLEMAIC).lord, f"Ptolemaic mismatch at {d}°"
        assert js["chaldeanDay"][d] == bound_at(float(d), BoundSystem.CHALDEAN, is_day=True).lord, f"Chaldean day mismatch at {d}°"
        assert js["chaldeanNight"][d] == bound_at(float(d), BoundSystem.CHALDEAN, is_day=False).lord, f"Chaldean night mismatch at {d}°"

    for x_str, lords in js["edges"].items():
        x = float(x_str)
        assert lords == [
            bound_at(x, BoundSystem.EGYPTIAN).lord,
            bound_at(x, BoundSystem.PTOLEMAIC).lord,
            bound_at(x, BoundSystem.CHALDEAN, is_day=True).lord,
            bound_at(x, BoundSystem.CHALDEAN, is_day=False).lord,
        ]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_greek_latin_arabic_paleography_full_parity():
    _, pure_js = _load_pure_js()
    harness = (
        pure_js
        + """
        const out = { greek: {}, latin: {}, arabic: {} };
        for (let v = 0; v <= 59; v++) {
          out.greek[v] = {
            g: greekEncode(v),
            n29: v <= 29 ? greekNeighborsJS(v, 29).map(x => [x.cand, x.cls]) : null,
            n59: greekNeighborsJS(v, 59).map(x => [x.cand, x.cls]),
          };
          out.latin[v] = {
            g: romanEncode(v),
            n29: v <= 29 ? latinNeighborsJS(v, 29).map(x => [x.cand, x.cls]) : null,
            n59: latinNeighborsJS(v, 59).map(x => [x.cand, x.cls]),
          };
          out.arabic[v] = {
            g: toAbjad(v),
            n29: v <= 29 ? abjadNeighbors(v, 29).map(x => [x.cand, x.cls]) : null,
            n59: abjadNeighbors(v, 59).map(x => [x.cand, x.cls]),
          };
        }
        console.log(JSON.stringify(out));
        """
    )
    js = _run_node_json(harness)

    for v in range(60):
        sv = str(v)
        assert js["greek"][sv]["g"] == greek_encode(v)
        assert js["greek"][sv]["n59"] == [[s.candidate, s.slip_class] for s in greek_neighbors(v, max_val=59)]
        assert js["latin"][sv]["g"] == roman_encode(v)
        assert js["latin"][sv]["n59"] == [[s.candidate, s.slip_class] for s in latin_roman_neighbors(v, max_val=59)]
        assert tuple(js["arabic"][sv]["g"]) == to_abjad(v)
        assert js["arabic"][sv]["n59"] == [[s.candidate, s.error_class] for s in abjad_neighbors(v, max_val=59)]
        if v <= 29:
            assert js["greek"][sv]["n29"] == [[s.candidate, s.slip_class] for s in greek_neighbors(v, max_val=29)]
            assert js["latin"][sv]["n29"] == [[s.candidate, s.slip_class] for s in latin_roman_neighbors(v, max_val=29)]
            assert js["arabic"][sv]["n29"] == [[s.candidate, s.error_class] for s in abjad_neighbors(v, max_val=29)]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_matches_all_benchmark_horoscope_presets():
    _, pure_js = _load_pure_js()
    harness = (
        pure_js
        + """
        const bodies = ["Sun","Moon","Mercury","Venus","Mars","Jupiter","Saturn"];
        const out = {};
        for (const [key, p] of Object.entries(HOROSCOPE_PRESETS)) {
          const alm = almagestAllPlanets(p.jd);
          const diffs = bodies.map(b => signedDiff(p.text[b], p.sky[b]));
          const medShift = circularMedianDeg(diffs);
          const rmsSky = Math.sqrt(bodies.reduce((s,b) => s + Math.pow(signedDiff(p.text[b], p.sky[b]), 2), 0) / bodies.length);
          const rmsShift = Math.sqrt(bodies.reduce((s,b) => s + Math.pow(signedDiff(p.text[b], norm360(p.sky[b] + medShift)), 2), 0) / bodies.length);
          const lat = (p.asc && p.mc) ? solveLat(parseLon(p.asc), parseLon(p.mc), p.eps).lat : null;
          out[key] = {
            jd: p.jd,
            script: p.script,
            text: p.text,
            sky: p.sky,
            alm: Object.fromEntries(bodies.map(b => [b, alm[b].lon])),
            medShift,
            rmsSky,
            rmsShift,
            lat,
          };
        }
        console.log(JSON.stringify(out));
        """
    )
    js = _run_node_json(harness)

    assert set(js.keys()) == set(BENCHMARK_HOROSCOPES.keys())
    # Pure analytical JS-vs-Python formulas match to < 1e-9 deg; precomputed
    # Swiss Ephemeris Moshier values differ by ~2e-9 deg across ARM64 vs x86_64 libm.
    sky_tol = 1e-6
    for key in BENCHMARK_HOROSCOPES:
        rep = audit_benchmark(key)
        j = js[key]
        assert abs(j["jd"] - rep.jd_ut) < 1e-9, f"{key} JD mismatch"
        assert j["script"] == rep.script
        assert abs(j["medShift"] - rep.median_shift_deg) < sky_tol, f"{key} median_shift mismatch"
        assert abs(j["rmsSky"] - rep.rms_vs_sky_deg) < sky_tol, f"{key} rms_vs_sky mismatch"
        assert abs(j["rmsShift"] - rep.rms_after_median_shift_deg) < sky_tol, f"{key} rms_shifted mismatch"
        if rep.latitude_solution and rep.latitude_solution.feasible and rep.latitude_solution.latitude_deg is not None:
            assert abs(j["lat"] - rep.latitude_solution.latitude_deg) < 1e-9
        for row in rep.planets:
            b = row.body
            assert abs(signed_diff(j["text"][b], row.text_lon_deg)) < 1e-9, f"{key} {b} text mismatch"
            assert abs(signed_diff(j["sky"][b], row.sky_lon_deg)) < sky_tol, f"{key} {b} sky mismatch"
            assert abs(signed_diff(j["alm"][b], row.almagest_lon_deg)) < 1e-9, f"{key} {b} almagest mismatch"


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_html_security_ux_and_malformed_input_resilience():
    html, pure_js = _load_pure_js()

    # Static offline-integrity, security, and layout checks
    assert "v0.2.1" in html
    assert "Verification Notes (BRD &amp; PE)" in html
    assert 'href="greek_latin_notes.html"' in html
    assert 'id="tab-home"' in html
    assert 'data-lens="persian"' in html
    assert 'data-lens="greek"' in html
    assert "flex-wrap: wrap" in html
    assert "@media (prefers-color-scheme: dark)" in html
    assert ".table-wrap" in html
    html_markup = re.sub(r"<script[\s\S]*?</script>", "", html, flags=re.I)
    assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", html_markup, re.I)
    assert not re.search(r"https?://", html), "web/index.html must contain zero external network URLs"

    # Verify standalone companion dossiers are offline-pure and free of inline event handlers
    for note_file in ("verification_notes.html", "greek_latin_notes.html"):
        note_path = REPO_ROOT / "web" / note_file
        assert note_path.exists(), f"Missing companion dossier {note_file}"
        note_html = note_path.read_text(encoding="utf-8")
        note_markup = re.sub(r"<script[\s\S]*?</script>", "", note_html, flags=re.I)
        assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", note_markup, re.I)
        assert not re.search(r"https?://", note_html), f"{note_file} must contain zero external network URLs"
    assert "tradition=persian" in (REPO_ROOT / "web" / "verification_notes.html").read_text(encoding="utf-8")
    assert "tradition=greek" in (REPO_ROOT / "web" / "greek_latin_notes.html").read_text(encoding="utf-8")

    # Execute every tab handler with empty, malformed, and XSS inputs under a minimal Node DOM mock
    harness = (
        pure_js
        + """
        const els = {};
        function mkEl(val="") { return { value: val, innerHTML: "", textContent: "", style: {}, dataset: {}, classList: { toggle(){} } }; }
        const ids = [
          "chain-input","chain-lat","chain-model","chain-eps","chain-out",
          "geom-asc","geom-mc","geom-eps","geom-out",
          "hr-val","hr-eps","hr-out",
          "abjad-val","abjad-max","abjad-out",
          "pr-y0","pr-y1","pr-lon","pr-qisma","pr-out",
          "alm-year","alm-month","alm-day","alm-hour","alm-cal","alm-out",
          "ha-preset","ha-custom-wrap","ha-custom-input","ha-custom-script","ha-custom-asc","ha-custom-mc","ha-out",
          "pal-script","pal-val","pal-max","pal-out"
        ];
        ids.forEach(id => { els[id] = mkEl(""); });
        global.document = {
          getElementById: id => els[id],
          querySelectorAll: () => [],
        };

        const payload = '<img src=x onerror="alert(1)">';
        const results = {};

        // 1. XSS + empty + duplicate-year tests on Tab 1
        els["chain-input"].value = payload;
        els["chain-lat"].value = "";
        els["chain-model"].value = "365.2584375";
        els["chain-eps"].value = "";
        runChainAudit();
        results.chainXss = els["chain-out"].innerHTML;

        els["chain-input"].value = "940 = 5° Gemini 30'\\n940 = 10° Gemini 00'";
        els["chain-lat"].value = "33.31";
        els["chain-eps"].value = "23.58";
        runChainAudit();
        results.chainDup = els["chain-out"].innerHTML;

        // 2. XSS + empty eps on Tab 2
        els["geom-asc"].value = payload;
        els["geom-mc"].value = "24° Cancer 47'";
        els["geom-eps"].value = "";
        runGeomSolver();
        results.geomXss = els["geom-out"].innerHTML;

        els["geom-asc"].value = "27° Libra 54'";
        els["geom-mc"].value = "24° Cancer 47'";
        els["geom-eps"].value = "";
        runGeomSolver();
        results.geomEmptyEps = els["geom-out"].innerHTML;

        els["hr-val"].value = "";
        els["hr-eps"].value = "";
        runHourCheck();
        results.hrEmpty = els["hr-out"].innerHTML;

        // 3. Out-of-range & empty on Tab 3
        els["abjad-val"].value = "45";
        els["abjad-max"].value = "29";
        runAbjad();
        results.abjadOob = els["abjad-out"].innerHTML;

        // 4. Empty years & XSS longitude on Tab 4
        els["pr-y0"].value = "";
        els["pr-y1"].value = "749";
        els["pr-lon"].value = payload;
        els["pr-qisma"].value = "20° Pisces";
        runProfCalc();
        results.profEmpty = els["pr-out"].innerHTML;

        // 5. Invalid calendar date (1582-10-10 & Feb 30 & empty) on Tab 5
        els["alm-year"].value = "1582";
        els["alm-month"].value = "10";
        els["alm-day"].value = "10";
        els["alm-hour"].value = "12";
        els["alm-cal"].value = "historical";
        runAlmagestCalc();
        results.almGap = els["alm-out"].innerHTML;

        els["alm-year"].value = "";
        els["alm-month"].value = "";
        els["alm-day"].value = "";
        runAlmagestCalc();
        results.almEmpty = els["alm-out"].innerHTML;

        // 6. Custom planet XSS escaping on Tab 5 Card 2
        els["alm-year"].value = "76";
        els["alm-month"].value = "1";
        els["alm-day"].value = "24";
        els["alm-hour"].value = "6";
        els["alm-cal"].value = "julian";
        els["ha-preset"].value = "custom";
        els["ha-custom-script"].value = "greek";
        els["ha-custom-input"].value = "<script>alert(1)</script> = 8° Aquarius 00'\\nSun = 8° Aquarius 00'";
        els["ha-custom-asc"].value = "";
        els["ha-custom-mc"].value = "";
        runHoroscopeAuditJS();
        results.haCustomXss = els["ha-out"].innerHTML;

        // 7. Out-of-range & empty on Tab 5 Card 3
        els["pal-script"].value = "latin";
        els["pal-val"].value = "59";
        els["pal-max"].value = "59";
        runPalExplorer();
        results.pal59 = els["pal-out"].innerHTML;

        els["pal-val"].value = "";
        runPalExplorer();
        results.palEmpty = els["pal-out"].innerHTML;

        console.log(JSON.stringify(results));
        """
    )
    res = _run_node_json(harness)

    for key, out_html in res.items():
        assert "<img" not in out_html, f"Unescaped HTML/XSS in {key}: {out_html}"
        assert "<script" not in out_html, f"Unescaped script in {key}: {out_html}"
        assert "NaN" not in out_html, f"NaN leaked into DOM in {key}: {out_html}"
        assert "undefined" not in out_html, f"undefined leaked into DOM in {key}: {out_html}"

    assert "&lt;img src" in res["chainXss"]
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in res["geomXss"]
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in res["haCustomXss"]
    assert "<table>" in res["haCustomXss"]
    assert "Error:" in res["chainDup"]
    assert "Error:" in res["geomEmptyEps"]
    assert "Error:" in res["hrEmpty"]
    assert "Error:" in res["abjadOob"]
    assert "Error:" in res["profEmpty"]
    assert "Error:" in res["almGap"]
    assert "Error:" in res["almEmpty"]
    assert "Error:" in res["palEmpty"]
    assert "lix" in res["pal59"]

    # Verify full inline <script> (including UI router & URL query parser) parses cleanly in Node
    full_script = re.search(r"<script>([\s\S]*?)</script>", html).group(1)
    subprocess.run(["node", "--check"], input=full_script, check=True, capture_output=True, text=True)


def test_package_version_and_exports_complete():
    assert sidera.__version__ == "0.3.0-dev"
    assert len(sidera.__all__) == len(set(sidera.__all__))
    for name in sidera.__all__:
        assert hasattr(sidera, name), f"__all__ symbol {name!r} missing from sidera"
    for required in (
        "almagest_all_planets",
        "alexandrian_to_jd",
        "philip_to_jd",
        "yazdijird_to_jd",
        "CHALDEAN_BOUNDS",
        "CHALDEAN_BOUNDS_NIGHT",
        "bound_at",
        "greek_decode",
        "roman_decode",
        "BENCHMARK_HOROSCOPES",
        "audit_benchmark",
    ):
        assert required in sidera.__all__


def test_cli_all_subcommands_json_and_clean_errors(capsys):
    valid_invocations = [
        ["chain", "940=5° Gemini 30'", "941=17° Leo 00'", "942=20° Scorpio 46'", "--lat", "33.31", "--json"],
        ["asc-mc", "--asc", "27° Libra 54'", "--mc", "24° Cancer 47'", "--year", "571", "--json"],
        ["abjad", "17", "--max-val", "29", "--json"],
        ["conjunctions", "--json"],
        ["almagest", "--date", "76-01-24", "--time", "06:00", "--calendar", "julian", "--compare-sky", "--json"],
        ["era", "--date", "76-01-24", "--time", "06:00", "--calendar", "julian", "--json"],
        ["verify-chart", "--preset", "hadrian_l76", "--json"],
        ["bounds", "19° Aries 00'", "--json"],
        ["bounds", "--lon", "19° Aries 00'", "--system", "chaldean", "--sect", "night", "--json"],
        ["paleography", "59", "--script", "latin", "--json"],
        ["band", "--year", "2025", "--json"],
        ["stack", "--year", "2025", "--lat", "35.69", "--lon", "51.42", "--json"],
        ["reconstruct", "--year", "928", "--moon", "16° Aquarius 34'", "--planet", "Sun=0° Aries 00'", "--json"],
    ]
    for argv in valid_invocations:
        rc = cli.main(argv)
        assert rc == 0, f"CLI failed on {argv}"
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert isinstance(data, dict)

    # Bad inputs raise clean SystemExit with human-readable message (no raw ValueError traceback)
    bad_invocations = [
        ["chain", "not-a-pair"],
        ["chain", "abc=5° Gemini", "941=17° Leo"],
        ["asc-mc", "--asc", "bad-deg", "--mc", "24° Cancer 47'"],
        ["abjad", "99"],
        ["almagest", "--date", "1582-10-10", "--calendar", "historical"],
        ["era", "--date", "2021-02-29", "--calendar", "gregorian"],
        ["era", "--date", "not-a-date"],
        ["verify-chart", "--date", "76-01-24", "--planet", "BadPlanet=8° Aquarius"],
        ["bounds", "35° Aries"],
        ["bounds"],
    ]
    for argv in bad_invocations:
        with pytest.raises(SystemExit) as exc_info:
            cli.main(argv)
        assert "sidera: error:" in str(exc_info.value)

    # Subprocess check confirms zero raw Python tracebacks on stderr
    env = {"PYTHONPATH": str(REPO_ROOT / "src")}
    proc = subprocess.run(
        [sys.executable, "-m", "sidera.cli", "era", "--date", "1582-10-10"],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode != 0
    assert "Traceback" not in proc.stderr
    assert "sidera: error:" in proc.stderr
