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
from sidera.directions import (
    CROMWELL_SPECULUM,
    LOUIS_XIV_MOON_SQUARE_PRINTED,
    REGIO_1559_FORTUNE,
    BodyPosition,
    ChartContext,
    CircumpolarError,
    DirectionMotion,
    DirectionSpec,
    OppositionLatMode,
    PoleSystem,
    PromissorSpec,
    RayLatMode,
    TimeKey,
    angle,
    arc_to_days,
    arc_to_years,
    balbillus_l71_ctx,
    birth_time_sensitivity,
    cromwell_ctx,
    days_to_arc,
    direct_pair,
    direction_arc,
    distribute_through_bounds,
    dtheta_to_phase,
    ecliptic_from_oa,
    ecliptic_to_equatorial,
    equatorial_to_ecliptic,
    louis_xiv_ctx,
    mundane_aspect_arc,
    mundane_parallel_arc,
    mundane_phase,
    rapt_parallel_hits,
    regio_1559_ctx,
    regio_pole,
    regio_position,
    regiomontanus_inverse,
    scan_directions,
    semi_arcs,
    years_to_arc,
    zodiacal_parallel_longitudes,
)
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
from sidera.houses import HOUSE_BENCHMARKS, HouseSystem, compute_houses, identify_house_system
from sidera.paleography import greek_encode, greek_neighbors, latin_roman_neighbors, roman_encode
from sidera.ptolemy import almagest_all_planets
from sidera.zij import (
    BYZANTINE_PERSIAN_GLOSSARY,
    ZIJ_MODELS,
    fit_obliquity_from_declinations,
    fit_solar_equation_table,
    format_sexagesimal,
    parse_sexagesimal,
    zij_declination,
    zij_solar_equation,
    zij_solar_position,
)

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
    assert "v0.4" in html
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
    assert re.match(r"^0\.[3-5]\.\d+(-dev)?$", sidera.__version__)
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


# ---------------------------------------------------------------------------
# v0.3 browser instruments: houses, zij, SVG charts, scholarly footnotes
# ---------------------------------------------------------------------------

PARITY_TOL = 1e-7  # degrees


def _mock_dom_prefix(ids: list[str]) -> str:
    """Minimal Node DOM: ``getElementById`` over blank elements, nothing else."""
    return (
        "const __els = {};\n"
        "function __mk(v) { return { value: v || '', innerHTML: '', textContent: '', style: {}, dataset: {}, classList: { toggle(){} } }; }\n"
        f"{json.dumps(ids)}.forEach(id => {{ __els[id] = __mk(''); }});\n"
        "global.document = { getElementById: id => __els[id], querySelectorAll: () => [] };\n"
    )


HOUSE_CASES = [
    (82.1666667, 48.0, 23.5),
    (284.45, 48.8333333, 23.5),
    (67.2, 52.3666667, 23.5),
    (0.0, 0.0, 23.5),
    (123.4, 33.31, 23.58),
    (250.0, -33.86, 23.5),
    (15.0, 59.33, 23.5),
    (200.0, 40.0, 23.855556),
    (310.7, 31.2, 23.66),
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_all_eight_house_systems_match_python_to_1e7_degrees():
    _, pure_js = _load_pure_js()
    harness = (
        pure_js
        + f"""
        const cases = {json.dumps(HOUSE_CASES)};
        const rows = [];
        for (const [ramc, lat, eps] of cases) {{
          for (const sys of HOUSE_SYSTEMS_JS) {{
            try {{
              const hc = computeHousesJS(ramc, lat, eps, sys);
              rows.push({{ ramc, lat, eps, sys, ok: true, asc: hc.asc, mc: hc.mc, cusps: hc.cusps, poles: hc.poles }});
            }} catch (e) {{
              rows.push({{ ramc, lat, eps, sys, ok: false }});
            }}
          }}
        }}
        let rangeErrors = 0;
        for (const bad of [[10, 95, 23.5], [10, 40, 90], [10, NaN, 23.5]]) {{
          try {{ computeHousesJS(bad[0], bad[1], bad[2], "placidus"); }} catch (e) {{ rangeErrors += 1; }}
        }}
        console.log(JSON.stringify({{ rows, rangeErrors }}));
        """
    )
    js = _run_node_json(harness)
    assert js["rangeErrors"] == 3
    assert len(js["rows"]) == len(HOUSE_CASES) * len(HouseSystem)
    compared = 0
    for row in js["rows"]:
        try:
            py = compute_houses(row["ramc"], row["lat"], row["eps"], row["sys"])
        except ValueError:
            assert row["ok"] is False, f"JS should reject {row['sys']} at {row['lat']}"
            continue
        assert row["ok"] is True, f"JS failed where Python succeeded: {row}"
        label = f"{row['sys']} ramc={row['ramc']} lat={row['lat']}"
        assert abs(signed_diff(row["asc"], py.asc_deg)) < PARITY_TOL, label
        assert abs(signed_diff(row["mc"], py.mc_deg)) < PARITY_TOL, label
        for h in range(12):
            assert abs(signed_diff(row["cusps"][h], py.cusps[h])) < PARITY_TOL, f"{label} cusp {h + 1}"
        assert {int(k) for k in row["poles"]} == set(py.poles), label
        for k, v in row["poles"].items():
            assert abs(v - py.poles[int(k)]) < PARITY_TOL, f"{label} pole {k}"
        compared += 1
    assert compared >= 60


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_north_inverter_matches_python_rankings_and_residuals():
    _, pure_js = _load_pure_js()
    campanus_hc = compute_houses(284.0 + 27.0 / 60.0, 48.0 + 50.0 / 60.0, 23.5, "campanus")
    cases = {
        "reg1559": {"cusps": {str(k): v for k, v in HOUSE_BENCHMARKS["regiomontanus_prob14_1559"]["cusps"].items()}, "lat": None},
        "reg1559_fixed": {"cusps": {str(k): v for k, v in HOUSE_BENCHMARKS["regiomontanus_prob14_1559"]["cusps"].items()}, "lat": 48.0},
        "campanus_morin": {"cusps": {str(h): campanus_hc.cusps[h - 1] for h in (10, 11, 12, 1, 2, 3)}, "lat": None},
        "sparse": {"cusps": {"10": "22° Gemini 40'", "1": "24° Virgo 14'"}, "lat": None},
    }
    harness = (
        pure_js
        + f"""
        const cases = {json.dumps(cases)};
        const out = {{}};
        for (const [k, c] of Object.entries(cases)) {{
          const rep = identifyHouseSystemJS(c.cusps, 23.5, c.lat);
          out[k] = {{ ascMcLat: rep.ascMcLat, ramc: rep.ramc, rankings: rep.rankings.map(r => ({{
            system: r.system, feasible: r.feasible, lat: r.impliedLat, rms: r.rms, maxAbs: r.maxAbs, residuals: r.residuals }})) }};
        }}
        console.log(JSON.stringify(out));
        """
    )
    js = _run_node_json(harness)
    for key, case in cases.items():
        py = identify_house_system(
            {int(h): v for h, v in case["cusps"].items()},
            obliquity_deg=23.5,
            latitude_deg=case["lat"],
        )
        j = js[key]
        assert abs(j["ramc"] - py.ramc_deg) < PARITY_TOL
        if py.asc_mc_latitude_deg is None:
            assert j["ascMcLat"] is None
        else:
            assert abs(j["ascMcLat"] - py.asc_mc_latitude_deg) < PARITY_TOL
        assert [r["system"] for r in j["rankings"]] == [r.system.value for r in py.rankings], key
        for jr, pr in zip(j["rankings"], py.rankings):
            assert jr["feasible"] == pr.feasible
            if not pr.feasible:
                continue
            # A fixed latitude is exact to 1e-7 deg. A fitted latitude is the argmin of a nearly flat RMS curve
            # (golden-section ties are decided by last-bit libm differences between V8 and CPython), so the fitted
            # latitude and the residuals that follow from it agree to 1e-4 deg while the RMS agrees to 1e-6 deg.
            fit_tol = PARITY_TOL if case["lat"] is not None else 1e-4
            rms_tol = PARITY_TOL if case["lat"] is not None else 1e-6
            assert abs(jr["lat"] - pr.implied_latitude_deg) < fit_tol, f"{key} {pr.system.value} lat"
            assert abs(jr["rms"] - pr.rms_error_deg) < rms_tol, f"{key} {pr.system.value} rms"
            assert abs(jr["maxAbs"] - pr.max_abs_error_deg) < fit_tol
            for h, v in pr.cusp_residuals.items():
                assert abs(jr["residuals"][str(h)] - v) < fit_tol, f"{key} {pr.system.value} H{h}"
    assert js["reg1559"]["rankings"][0]["system"] == "regiomontanus"
    assert js["campanus_morin"]["rankings"][0]["system"] == "campanus"


ZIJ_JDS = [
    julian_to_jd(-746, 2, 26, 10.0),
    julian_to_jd(76, 1, 24, 6.0),
    julian_to_jd(139, 5, 17, 12.0),
    julian_to_jd(880, 3, 1, 12.0),
    julian_to_jd(1252, 6, 1, 12.0),
    julian_to_jd(1272, 1, 1, 12.0),
    julian_to_jd(1504, 5, 25, 12.0),
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_zij_models_dishas_and_van_dalen_lnec_match_python():
    _, pure_js = _load_pure_js()
    sexag_ok = ["0;59,8,19,37,19,13,56", "23;51,20", "-2;14,0", "0", "5;0", "+12;30", "  7;5,4  "]
    sexag_bad = ["abc", "1;60", "1;2,", ";5", "1;;2", ""]
    fmt_values = [23.8555555556, -2.2333333, 0.0, 0.5, 59.99999999, 0.9855555, 365.2584375, -0.00000001]
    decl_entries = []
    for lam in range(5, 95, 5):
        arcmin = round(zij_declination(float(lam), ZIJ_MODELS["ptolemy_almagest"].obliquity_deg) * 60)
        if lam == 50:
            arcmin += 20
        if lam == 75:
            arcmin -= 3
        decl_entries.append((float(lam), arcmin / 60.0))
    eq_signed = [(float(k), round(zij_solar_equation(float(k), "ptolemy_almagest") * 60) / 60.0) for k in range(15, 360, 15)]
    ilk = ZIJ_MODELS["ilkhani_paradosis"]
    eq_disp = [
        (float(k), round((zij_solar_equation(float(k), ilk) + ilk.displacement_deg) * 60) / 60.0)
        for k in range(15, 360, 15)
    ]
    harness = (
        pure_js
        + f"""
        const out = {{ sexag: [], sexagBad: [], fmt: [], solar: [], decl: null, eqSigned: null, eqDisp: null, glossary: BYZANTINE_PERSIAN_GLOSSARY_JS }};
        for (const s of {json.dumps(sexag_ok)}) out.sexag.push(parseSexagJS(s));
        for (const s of {json.dumps(sexag_bad)}) {{ try {{ parseSexagJS(s); out.sexagBad.push(false); }} catch (e) {{ out.sexagBad.push(true); }} }}
        for (const v of {json.dumps(fmt_values)}) for (let p = 0; p <= 8; p++) {{
          out.fmt.push([v, p, formatSexagJS(v, p), formatSexagJS(v, p, true)]);
        }}
        for (const jd of {json.dumps(ZIJ_JDS)}) for (const key of ZIJ_MODEL_KEYS_JS) out.solar.push({{ jd, key, r: zijSolarPositionJS(jd, key) }});
        out.decl = fitObliquityFromDeclinationsJS({json.dumps(decl_entries)}, 1.0);
        out.eqSigned = fitSolarEquationTableJS({json.dumps(eq_signed)}, 1.0);
        out.eqDisp = fitSolarEquationTableJS({json.dumps(eq_disp)}, 1.0);
        out.gauricoJs = gauricoPrecession1530JS(10.0);
        console.log(JSON.stringify(out));
        """
    )
    js = _run_node_json(harness)

    for text, val in zip(sexag_ok, js["sexag"]):
        assert abs(val - parse_sexagesimal(text)) < 1e-12, text
    for text, flagged in zip(sexag_bad, js["sexagBad"]):
        with pytest.raises(ValueError):
            parse_sexagesimal(text)
        assert flagged is True, text
    for v, places, plain, padded in js["fmt"]:
        assert plain == format_sexagesimal(v, places=places), (v, places)
        assert padded == format_sexagesimal(v, places=places, pad_frac=True), (v, places)

    assert len(js["solar"]) == len(ZIJ_JDS) * 6
    for row in js["solar"]:
        py = zij_solar_position(row["jd"], row["key"])
        r = row["r"]
        label = f"{row['key']} jd={row['jd']}"
        assert abs(signed_diff(r["trueLon"], py.true_lon_deg)) < PARITY_TOL, label
        assert abs(signed_diff(r["meanLon"], py.mean_lon_deg)) < PARITY_TOL, label
        assert abs(signed_diff(r["apogee"], py.apogee_deg)) < PARITY_TOL, label
        assert abs(signed_diff(r["anomaly"], py.anomaly_deg)) < PARITY_TOL, label
        assert abs(r["equation"] - py.equation_deg) < PARITY_TOL, label
        assert abs(r["declination"] - py.declination_deg) < PARITY_TOL, label
        if py.displaced_equation_deg is None:
            assert r["displacedEquation"] is None, label
        else:
            assert abs(r["displacedEquation"] - py.displaced_equation_deg) < PARITY_TOL, label
        assert r["frame"] == py.frame

    py_decl = fit_obliquity_from_declinations(decl_entries, quantum_arcmin=1.0)
    j = js["decl"]
    assert abs(j["lnecEps"] - py_decl.lnec_obliquity_deg) < PARITY_TOL
    assert abs(j["lsqEps"] - py_decl.lsq_obliquity_deg) < PARITY_TOL
    assert j["lnecExact"] == py_decl.lnec_exact_count and j["lnecErr"] == py_decl.lnec_error_count
    assert abs(j["rmsArcmin"] - py_decl.rms_arcmin) < 1e-5
    assert j["counts"] == py_decl.counts_by_class
    assert [(n["key"], n["sexag"], n["exact"]) for n in j["nearest"]] == [(k, s, c) for k, s, _d, c in py_decl.nearest_zij_models]
    for jr, pr in zip(j["rows"], py_decl.rows):
        assert abs(jr["residualArcmin"] - pr.residual_arcmin) < 1e-5 and jr["cls"] == pr.error_class
    assert py_decl.counts_by_class["scribal"] >= 1, "generated table must contain a detectable scribal slip"

    for label, entries in (("eqSigned", eq_signed), ("eqDisp", eq_disp)):
        py_eq = fit_solar_equation_table(entries, quantum_arcmin=1.0)
        je = js[label]
        assert je["method"] == py_eq.best_method, label
        assert abs(je["lnecMaxEq"] - py_eq.lnec_max_eq_deg) < PARITY_TOL, label
        assert abs(je["displacement"] - py_eq.detected_displacement_deg) < PARITY_TOL, label
        assert je["lnecExact"] == py_eq.lnec_exact_count and je["counts"] == py_eq.counts_by_class, label
        assert [n["key"] for n in je["nearest"]] == [n[0] for n in py_eq.nearest_zij_models], label
    assert js["eqDisp"]["displacement"] > 0.0 and js["eqSigned"]["displacement"] == 0.0

    assert js["glossary"] == [dict(g) for g in BYZANTINE_PERSIAN_GLOSSARY]
    assert len(js["glossary"]) == 20


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_svg_charts_wheel_and_square_are_monochrome_safe_and_offline():
    _, pure_js = _load_pure_js()
    harness = (
        pure_js
        + """
        const cusps = computeHousesJS(82.1666667, 48.0, 23.5, "regiomontanus");
        const planets = [
          { name: "Sun", lon: 302.7 }, { name: "Moon", lon: 297.3 }, { name: "Mercury", lon: 276.9 },
          { name: "Venus", lon: 344.0 }, { name: "Mars", lon: 349.2 }, { name: "Jupiter", lon: 296.6 },
          { name: "Saturn", lon: 270.0 }, { name: '<img src=x onerror="alert(1)">', lon: 100 },
          { name: "Bad", lon: NaN }, { name: "Null", lon: null },
        ];
        const base = { asc: cusps.asc, mc: cusps.mc, cusps: cusps.cusps, planets, title: 'Test <b>title</b>' };
        const wheel = renderChartSvg({ ...base, style: "wheel" });
        const square = renderChartSvg({ ...base, style: "square" });
        const noAsc = renderChartSvg({ planets, style: "wheel" });
        const squareNoCusps = renderChartSvg({ planets, style: "square" });
        const wholeSign = renderChartSvg({ asc: 123.4, style: "square" });
        const box = chartBoxHtml({ ...base, caption: "cap" });
        const boxNoCusps = chartBoxHtml({ planets });
        const houses = Array.from({ length: 12 }, (_, i) => houseOfLonJS(cusps.cusps[i] + 0.001, cusps.cusps));
        console.log(JSON.stringify({ wheel, square, noAsc, squareNoCusps, wholeSign, box, boxNoCusps, houses }));
        """
    )
    js = _run_node_json(harness)
    for key in ("wheel", "square", "noAsc", "squareNoCusps", "wholeSign", "box", "boxNoCusps"):
        out_svg = js[key]
        assert out_svg.count("<svg") >= 1, key
        assert "NaN" not in out_svg and "undefined" not in out_svg and "Infinity" not in out_svg, key
        assert "<img" not in out_svg and "<b>" not in out_svg, f"unescaped markup in {key}"
        assert not re.search(r"https?://", out_svg), key
        assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", out_svg, re.I), key
    assert js["houses"] == list(range(1, 13))

    wheel, square = js["wheel"], js["square"]
    # Wheel: zodiac ring, 12 sign dividers, house cusp rays, horizon and meridian axes, planet glyphs, theme-aware classes
    assert wheel.count('class="c-ring"') >= 14
    assert wheel.count('class="c-axis"') + wheel.count('class="c-cusp"') >= 12
    assert 'class="c-horizon"' in wheel and 'class="c-meridian"' in wheel
    for glyph in ("☉", "☽", "☿", "♀", "♂", "♃", "♄"):
        assert glyph in wheel and glyph in square, glyph
    for sign in ("♈", "♎", "♓"):
        assert sign in wheel
    assert "currentColor" in wheel and "var(" not in wheel
    # Square chart: outer frame, diamond, two diagonals, 12 compartments numbered 1..12
    assert square.count("<rect") == 1
    assert square.count("<line") >= 6
    for h in range(1, 13):
        assert f"{h} · " in square, f"house {h} missing from square chart"
    assert "ASC" in square and "DSC" in square and "MC" in square and "IC" in square
    # Planet with no Ascendant: wheel without horizon
    assert 'class="c-horizon"' not in js["noAsc"]
    assert "<rect" not in js["squareNoCusps"], "square without cusps falls back to wheel"
    assert "<rect" in js["wholeSign"], "ASC alone gives whole-sign cusps for the square chart"
    # Toggle widget
    box = js["box"]
    assert 'data-chart-style="wheel"' in box and 'data-chart-style="square"' in box
    assert "Wheel" in box and "Square" in box and "Download SVG" in box
    assert box.count('class="sidera-chart"') == 2
    assert 'data-style="square" hidden' in box
    assert "data-chart-style" not in js["boxNoCusps"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_every_instrument_renders_copy_footnote_and_new_tools_resist_bad_input():
    html, pure_js = _load_pure_js()

    # Static contract: footnote button and chart toggles are bound with addEventListener, never inline handlers
    html_markup = re.sub(r"<script[\s\S]*?</script>", "", html, flags=re.I)
    assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", html_markup, re.I)
    assert not re.search(r"https?://", html)
    full_js = re.search(r"<script>([\s\S]*?)</script>", html).group(1)
    assert "data-copy-footnote" in full_js and 'document.addEventListener("click"' in full_js
    assert "Copy Footnote" in full_js
    assert not re.search(r"\bon[a-z]+\s*=", html_markup, re.I)
    # 2.2: no triage bar above the Overview; the tradition filter and 3-door overview remain
    for banned in ("triage", "question-bar", "ask-bar", "what do you want to"):
        assert banned not in html.lower(), banned
    assert 'id="lens-bar"' in html and 'id="tab-home"' in html
    # New instruments each have a tab, a lens assignment, an overview card and a deep-link target
    assert re.search(r'data-tab="houses" data-traditions="greek,persian"', html)
    assert re.search(r'data-tab="zij" data-traditions="greek,persian"', html)
    assert re.search(r'data-tab="directions" data-traditions="greek"', html)
    for tool in ("houses", "zij", "directions"):
        assert f'data-open-tool="{tool}"' in html
        assert f'id="tab-{tool}"' in html

    ids = [
        "chain-input", "chain-lat", "chain-model", "chain-eps", "chain-out",
        "geom-asc", "geom-mc", "geom-eps", "geom-out", "hr-val", "hr-eps", "hr-out",
        "abjad-val", "abjad-max", "abjad-out", "pr-y0", "pr-y1", "pr-lon", "pr-qisma", "pr-out",
        "alm-year", "alm-month", "alm-day", "alm-hour", "alm-cal", "alm-out",
        "ha-preset", "ha-custom-wrap", "ha-custom-input", "ha-custom-script", "ha-custom-asc", "ha-custom-mc", "ha-out",
        "pal-script", "pal-val", "pal-max", "pal-out", "conj-filter", "conj-summary", "conj-table-wrap",
        "houses-ramc", "houses-lat", "houses-system", "houses-eps", "houses-out",
        "houses-inv-input", "houses-inv-lat", "houses-inv-eps", "houses-inv-out",
        "zij-year", "zij-month", "zij-day", "zij-hour", "zij-cal", "zij-ref", "zij-out",
        "zij-dec-input", "zij-dec-quantum", "zij-dec-out", "zij-eq-input", "zij-eq-out",
        "zij-sexag-in", "zij-sexag-places", "zij-sexag-out", "zij-glossary",
    ]
    harness = (
        pure_js
        + _mock_dom_prefix(ids)
        + """
        const E = id => __els[id];
        const payload = '<img src=x onerror="alert(1)">';
        const R = {};
        const set = (id, v) => { E(id).value = v; };

        // Good inputs on every instrument
        set("chain-input", "940 = 5° Gemini 30'\\n941 = 17° Leo 00'\\n942 = 20° Scorpio 46'"); set("chain-lat", "33.31"); set("chain-model", "365.2584375"); set("chain-eps", "23.58");
        runChainAudit(); R.chain = E("chain-out").innerHTML;
        set("geom-asc", "27° Libra 54'"); set("geom-mc", "24° Cancer 47'"); set("geom-eps", "23.61");
        runGeomSolver(); R.geom = E("geom-out").innerHTML;
        set("hr-val", "7.5"); set("hr-eps", "23.61"); runHourCheck(); R.hr = E("hr-out").innerHTML;
        set("abjad-val", "17"); set("abjad-max", "59"); runAbjad(); R.abjad = E("abjad-out").innerHTML;
        set("pr-y0", "571"); set("pr-y1", "749"); set("pr-lon", "27° Libra 54'"); set("pr-qisma", "20° Pisces 00'"); runProfCalc(); R.prof = E("pr-out").innerHTML;
        set("alm-year", "76"); set("alm-month", "1"); set("alm-day", "24"); set("alm-hour", "6"); set("alm-cal", "julian"); runAlmagestCalc(); R.alm = E("alm-out").innerHTML;
        set("ha-preset", "hadrian_l76"); runHoroscopeAuditJS(); R.haHadrian = E("ha-out").innerHTML;
        set("ha-preset", "ptolemy_antoninus_139"); runHoroscopeAuditJS(); R.haNoAsc = E("ha-out").innerHTML;
        set("ha-preset", "custom"); set("ha-custom-script", "greek");
        set("ha-custom-input", "Sun = 8° Aquarius 00'\\nMoon = 1° Aquarius 00'"); set("ha-custom-asc", "1° Aquarius 00'"); set("ha-custom-mc", "22° Scorpio 00'");
        runHoroscopeAuditJS(); R.haCustom = E("ha-out").innerHTML;
        set("pal-script", "greek"); set("pal-val", "12"); set("pal-max", "59"); runPalExplorer(); R.pal = E("pal-out").innerHTML;
        set("conj-filter", "modern"); computeConjComparison(); renderConjTable(); R.conj = E("conj-table-wrap").innerHTML;

        set("houses-ramc", "82;10"); set("houses-lat", "48"); set("houses-eps", "23.5"); set("houses-system", "regiomontanus");
        runHousesCompute(); R.houses = E("houses-out").innerHTML;
        for (const sys of ["whole_sign", "equal", "porphyry", "alcabitius", "campanus", "placidus", "equatorial"]) {
          set("houses-system", sys); runHousesCompute(); R["houses_" + sys] = E("houses-out").innerHTML;
        }
        set("houses-system", "placidus"); set("houses-lat", "85"); runHousesCompute(); R.housesPolar = E("houses-out").innerHTML;
        set("houses-lat", "-33.86"); set("houses-system", "regiomontanus"); runHousesCompute(); R.housesSouth = E("houses-out").innerHTML;
        loadHousePreset("partridge_cromwell"); R.housesPartridge = E("houses-out").innerHTML;
        set("houses-inv-input", "10 = 22° Gemini 40'\\n11 = 1° Leo 28'\\n12 = 1° Virgo 04'\\n1 = 24° Virgo 14'\\n2 = 17° Libra 01'\\n3 = 15° Scorpio 24'");
        set("houses-inv-lat", ""); set("houses-inv-eps", "23.5"); runHouseInverter(); R.housesInv = E("houses-inv-out").innerHTML;
        set("zij-year", "76"); set("zij-month", "1"); set("zij-day", "24"); set("zij-hour", "6"); set("zij-cal", "julian"); set("zij-ref", "");
        runZijCompare(); R.zij = E("zij-out").innerHTML;
        set("zij-ref", "2° Aquarius 00'"); runZijCompare(); R.zijRef = E("zij-out").innerHTML;
        set("zij-dec-input", zijDemoDeclinationTable(ZIJ_MODELS_JS.ptolemy_almagest.obliquity, 9, 20)); set("zij-dec-quantum", "1");
        runZijCrack(); R.zijCrack = E("zij-dec-out").innerHTML;
        set("zij-eq-input", zijDemoEquationTable("ilkhani_paradosis", true)); runZijEquationCrack(); R.zijEq = E("zij-eq-out").innerHTML;
        set("zij-sexag-in", "0;59,8,19,37,19,13,56"); set("zij-sexag-places", "6"); runZijSexag(); R.zijSexag = E("zij-sexag-out").innerHTML;
        set("zij-sexag-in", "23.855556"); runZijSexag(); R.zijSexagDec = E("zij-sexag-out").innerHTML;
        renderZijGlossary(); R.glossary = E("zij-glossary").innerHTML;

        // Hostile or malformed inputs on the new tools
        const bad = {};
        set("houses-ramc", payload); runHousesCompute(); bad.housesRamc = E("houses-out").innerHTML;
        set("houses-ramc", "82;10"); set("houses-lat", "95"); runHousesCompute(); bad.housesLat = E("houses-out").innerHTML;
        set("houses-lat", ""); runHousesCompute(); bad.housesEmptyLat = E("houses-out").innerHTML;
        set("houses-lat", "48"); set("houses-eps", "90"); runHousesCompute(); bad.housesEps = E("houses-out").innerHTML;
        set("houses-inv-input", payload); runHouseInverter(); bad.invPayload = E("houses-inv-out").innerHTML;
        set("houses-inv-input", "10 = 22° Gemini 40'"); runHouseInverter(); bad.invOne = E("houses-inv-out").innerHTML;
        set("houses-inv-input", "13 = 22° Gemini 40'\\n1 = 4° Leo"); runHouseInverter(); bad.invHouse13 = E("houses-inv-out").innerHTML;
        set("houses-inv-input", "10 = 22° Gemini 40'\\n10 = 4° Leo"); runHouseInverter(); bad.invDup = E("houses-inv-out").innerHTML;
        set("houses-inv-input", "1 = 22° Gemini 40'\\n2 = 4° Leo"); runHouseInverter(); bad.invNoRamc = E("houses-inv-out").innerHTML;
        set("zij-year", ""); runZijCompare(); bad.zijEmptyYear = E("zij-out").innerHTML;
        set("zij-year", "1582"); set("zij-month", "10"); set("zij-day", "10"); set("zij-cal", "historical"); runZijCompare(); bad.zijGap = E("zij-out").innerHTML;
        set("zij-year", "76"); set("zij-month", "1"); set("zij-day", "24"); set("zij-ref", payload); runZijCompare(); bad.zijRefPayload = E("zij-out").innerHTML;
        set("zij-dec-input", payload); runZijCrack(); bad.crackPayload = E("zij-dec-out").innerHTML;
        set("zij-dec-input", ""); runZijCrack(); bad.crackEmpty = E("zij-dec-out").innerHTML;
        set("zij-dec-input", "30 = 11;28"); runZijCrack(); bad.crackOne = E("zij-dec-out").innerHTML;
        set("zij-dec-input", "30 = 11;99\\n40 = 3"); runZijCrack(); bad.crackBadSexag = E("zij-dec-out").innerHTML;
        set("zij-dec-input", "30 = 11;28\\n40 = 14;45"); set("zij-dec-quantum", "0"); runZijCrack(); bad.crackQuantum = E("zij-dec-out").innerHTML;
        set("zij-eq-input", payload); runZijEquationCrack(); bad.eqPayload = E("zij-eq-out").innerHTML;
        set("zij-eq-input", "10 = 1\\n20 = 2"); runZijEquationCrack(); bad.eqTwo = E("zij-eq-out").innerHTML;
        set("zij-sexag-in", payload); runZijSexag(); bad.sexagPayload = E("zij-sexag-out").innerHTML;
        set("zij-sexag-in", "1;60"); runZijSexag(); bad.sexagSixty = E("zij-sexag-out").innerHTML;
        set("zij-sexag-in", "1;5"); set("zij-sexag-places", "9"); runZijSexag(); bad.sexagPlaces = E("zij-sexag-out").innerHTML;
        set("ha-preset", "custom"); set("ha-custom-input", payload + " = 8° Aquarius 00'\\nSun = 8° Aquarius 00'"); set("ha-custom-asc", payload); set("ha-custom-mc", "");
        runHoroscopeAuditJS(); bad.haPayload = E("ha-out").innerHTML;
        console.log(JSON.stringify({ R, bad }));
        """
    )
    res = _run_node_json(harness)

    for key, out_html in {**res["R"], **res["bad"]}.items():
        assert "<img" not in out_html, f"Unescaped HTML in {key}"
        assert "<script" not in out_html, f"Unescaped script in {key}"
        assert "NaN" not in out_html, f"NaN leaked in {key}"
        assert "undefined" not in out_html, f"undefined leaked in {key}"
        assert "Infinity" not in out_html, f"Infinity leaked in {key}"
        assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", out_html, re.I), f"inline handler in {key}"
        assert not re.search(r"https?://", out_html), f"URL in {key}"

    # 2.1: a Copy Footnote button on every instrument output (all handlers except the glossary table)
    for key, out_html in res["R"].items():
        if key in ("glossary", "housesPolar"):
            continue
        assert "data-copy-footnote" in out_html and "Copy Footnote" in out_html, f"no Copy Footnote in {key}"
        assert out_html.count("footnote-text") == 1, key
    for key in ("housesPolar",):
        assert "Error:" in res["R"][key]
    # 2.3: diagrams on Horoscope Auditor, Historical Houses and Chart Latitude, with the Wheel / Square toggle
    for key in ("geom", "haHadrian", "haCustom", "houses", "houses_placidus", "housesSouth", "housesPartridge"):
        assert 'data-chart-style="square"' in res["R"][key] and "<svg" in res["R"][key], key
    assert "<svg" in res["R"]["haNoAsc"] and 'data-chart-style="square"' not in res["R"]["haNoAsc"]
    # Footnote carries exact parameters, latitude, system and residuals
    houses = res["R"]["houses"]
    assert "Regiomontanus" in houses and "φ = 48.00° N" in houses and "ε = 23.5000°" in houses
    assert "maximum residual against the printed cusps" in houses
    assert "Tabulae Directionum Prob. XIV" in houses
    assert "house poles" in res["R"]["housesPartridge"] and "Placidus" in res["R"]["housesPartridge"]
    assert "Best match" in res["R"]["housesInv"] and "Regiomontanus" in res["R"]["housesInv"]
    assert "back-substitution residual" in res["R"]["geom"] and "φ = " in res["R"]["geom"]
    assert "LNEC" in res["R"]["zijCrack"] and "scribal" in res["R"]["zijCrack"]
    assert "displacement" in res["R"]["zijEq"]
    assert "Ilkhani" in res["R"]["zij"] and "Alfonsine" in res["R"]["zij"]
    assert "0;59,8,19,37,19,13" in res["R"]["zijSexag"]
    assert res["R"]["glossary"].count("<tr>") == 21

    for key in (
        "housesRamc", "housesLat", "housesEmptyLat", "housesEps", "invPayload", "invOne", "invHouse13", "invDup",
        "zijEmptyYear", "zijGap", "zijRefPayload", "crackPayload", "crackEmpty", "crackOne", "crackBadSexag",
        "crackQuantum", "eqPayload", "eqTwo", "sexagPayload", "sexagSixty", "sexagPlaces",
    ):
        assert "Error:" in res["bad"][key], f"expected a clean error for {key}"
        assert "data-copy-footnote" not in res["bad"][key]
    assert "&lt;img src" in res["bad"]["housesRamc"] or "&lt;img" in res["bad"]["housesRamc"]
    assert "&lt;img" in res["bad"]["haPayload"] or "Error:" in res["bad"]["haPayload"]

    # Whole script (router, URL parser, delegated copy / toggle / download handlers) parses in Node
    subprocess.run(["node", "--check"], input=full_js, check=True, capture_output=True, text=True)


# ---------------------------------------------------------------------------
# v0.4 browser instrument: primary directions (sidera.directions) parity & UI
# ---------------------------------------------------------------------------

PD_PARITY_TOL = 1e-8  # degrees (strictly tighter than the 1e-7 deg contract)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_primary_directions_full_spherical_and_benchmark_parity():
    _, pure_js = _load_pure_js()

    # Build a diverse matrix of contexts: Northern mid-lat, Stockholm high-lat, Sydney South, Equator, Sidereal ayanamsa
    ctx_specs = {
        "north_48": {"ramc": 117.4666667, "lat": 48.0, "eps": 23.5, "ayanamsa": 0.0, "sunLon": 175.0},
        "stockholm_59": {"ramc": 42.5, "lat": 59.33, "eps": 23.4392911, "ayanamsa": 0.0, "sunLon": 63.2},
        "sydney_south": {"ramc": 215.25, "lat": -33.86, "eps": 23.4392911, "ayanamsa": 0.0, "sunLon": 280.5},
        "equator": {"ramc": 88.0, "lat": 0.0, "eps": 23.5, "ayanamsa": 0.0, "sunLon": 12.0},
        "sidereal_aya": {"ramc": 151.7333333, "lat": 49.0, "eps": 23.525, "ayanamsa": 23.5, "sunLon": 150.0},
    }
    body_specs = [
        {"name": "Sun", "lon": 142.3, "lat": 0.0},
        {"name": "Moon", "lon": 215.7, "lat": -4.2833333},
        {"name": "Saturn", "lon": 310.25, "lat": 2.15},
        {"name": "Mars", "lon": 18.6, "lat": -1.75},
    ]

    harness = (
        pure_js
        + f"""
        const ctxSpecs = {json.dumps(ctx_specs)};
        const bodySpecs = {json.dumps(body_specs)};
        const out = {{
          kernels: [],
          matrix: [],
          parallels: [],
          rapt: {{}},
          keys: [],
          inverse: {{}},
          sensitivity: null,
          bounds: null,
          scan: null,
          circumpolarBlocked: false,
          benchmarks: {{}},
        }};

        // 1. Spherical kernels
        for (const [lon, lat, eps] of [[0,0,23.5],[37.4,4.2,23.5],[142.3,-3.8,23.855556],[270.0,0.0,23.4392911],[315.8,-5.1,23.525]]) {{
          const [ra, dec] = eclipticToEquatorialJS(lon, lat, eps);
          const [lon2, lat2] = equatorialToEclipticJS(ra, dec, eps);
          const [dsa, nsa] = semiArcsJS(dec, 48.0);
          const ctx = makeChartCtxJS({{ ramc: 117.4666667, lat: 48.0, eps }});
          const psi = mundanePhaseJS(ra, dec, ctx);
          const dt = dthetaToPhaseJS(ra, dec, 135.0, ctx);
          const rp = regioPositionJS(ra, dec, ctx);
          const zpl = zodiacalParallelLongitudesJS(dec, eps, false);
          const zcl = zodiacalParallelLongitudesJS(dec, eps, true);
          const eoa = eclipticFromOaPD(149.2, 31.0, eps);
          out.kernels.push({{ lon, lat, eps, ra, dec, lon2, lat2, dsa, nsa, psi, dt, rp, zpl, zcl, eoa }});
        }}

        // 2. Full system x motion x ray_mode x aspect matrix across all 5 contexts
        for (const [ck, cs] of Object.entries(ctxSpecs)) {{
          const ctx = makeChartCtxJS(cs);
          const sigs = [makeAngleBodyJS("ASC"), makeAngleBodyJS("MC"), makeAngleBodyJS("DSC"), makeAngleBodyJS("IC"), makeBodyPosJS(bodySpecs[0].name, bodySpecs[0].lon, bodySpecs[0].lat), makeBodyPosJS(bodySpecs[1].name, bodySpecs[1].lon, bodySpecs[1].lat)];
          const prom = makeBodyPosJS(bodySpecs[2].name, bodySpecs[2].lon, bodySpecs[2].lat);
          for (const sig of sigs) {{
            for (const sys of ["cardinal", "semi_arc", "regiomontanus"]) {{
              for (const mot of ["direct", "converse_true", "converse_prenatal"]) {{
                for (const ray of ["ecliptic_zero", "body_lat_zero_rays", "bianchini", "in_mundo"]) {{
                  for (const asp of [0.0, -90.0, 180.0]) {{
                    for (const opp of (ray === "body_lat_zero_rays" && asp === 180.0 ? ["zero", "negated"] : ["zero"])) {{
                      const hit = directPairJS(sig, prom, ctx, {{ system: sys, motion: mot, rayMode: ray, oppMode: opp, aspectDeg: asp, key: "naibod" }});
                      out.matrix.push({{ ck, sig: sig.name, sigAngle: sig.isAngle, sys, mot, ray, asp, opp, arc: hit.arcDeg, yrs: hit.years }});
                    }}
                  }}
                }}
              }}
            }}
          }}
          // Mundane parallels & contraparallels
          const bA = makeBodyPosJS(bodySpecs[0].name, bodySpecs[0].lon, bodySpecs[0].lat);
          const bB = makeBodyPosJS(bodySpecs[3].name, bodySpecs[3].lon, bodySpecs[3].lat);
          for (const mot of ["direct", "converse_true", "converse_prenatal"]) {{
            for (const contra of [false, true]) {{
              out.parallels.push({{ ck, mot, contra, arc: mundaneParallelArcJS(bA, bB, ctx, mot, contra) }});
            }}
          }}
          // Rapt parallels across high-lat, southern hemisphere, equator, and mid-lat
          out.rapt[ck] = raptParallelHitsJS(bA, bB, ctx, true);
        }}

        // 3. Time keys
        const keyCtx = makeChartCtxJS(ctxSpecs.north_48);
        for (const key of ["ptolemy_equatorial", "ptolemy_julian", "ptolemy_360", "naibod", "cardano", "placidus_solar_rate", "custom"]) {{
          const custom = key === "custom" ? 0.985 : null;
          out.keys.push({{
            key,
            days: arcToDaysJS(30.05, key, keyCtx, custom),
            years: arcToYearsJS(30.05, key, keyCtx, custom),
            arcFromYears: yearsToArcJS(30.5, key, keyCtx, custom),
            arcFromDays: daysToArcJS(11134.0, key, keyCtx, custom),
          }});
        }}

        // 4. Regiomontanus inverse (converse + direct)
        const rCtx = makeChartCtxJS({{ ramc: 117 + 28 / 60, lat: 48.0, eps: 23.5 }});
        const rSig = makeBodyPosJS("Part of Fortune", 175.0, 0.0);
        out.inverse.converse = regiomontanusInverseJS(rSig, 24.0, rCtx, "converse_true");
        out.inverse.direct = regiomontanusInverseJS(rSig, 24.0, rCtx, "direct");

        // 5. Birth-time sensitivity
        const bSun = makeBodyPosJS(bodySpecs[0].name, bodySpecs[0].lon, bodySpecs[0].lat);
        const bSat = makeBodyPosJS(bodySpecs[2].name, bodySpecs[2].lon, bodySpecs[2].lat);
        out.sensitivity = birthTimeSensitivityJS(bSun, bSat, keyCtx, {{ system: "semi_arc", motion: "direct", rayMode: "body_lat_zero_rays", aspectDeg: -90.0, key: "naibod" }}, 4.0);

        // 6. Bound distribution + scan
        const allBodies = bodySpecs.map(b => makeBodyPosJS(b.name, b.lon, b.lat));
        out.bounds = distributeThroughBoundsJS(makeAngleBodyJS("ASC"), keyCtx, "egyptian", {{ system: "semi_arc", rayMode: "body_lat_zero_rays", key: "naibod" }}, 45.0, true, allBodies);
        out.scan = scanDirectionsJS([makeAngleBodyJS("ASC"), makeAngleBodyJS("MC")], allBodies, keyCtx, {{ system: "regiomontanus", motion: "direct", rayMode: "body_lat_zero_rays", key: "naibod" }}, PTOLEMAIC_ASPECTS_JS, 45.0);

        // 7. Circumpolar guard at 70 N
        try {{
          const polarCtx = makeChartCtxJS({{ ramc: 0.0, lat: 70.0, eps: 23.5 }});
          directionArcJS(makeAngleBodyJS("ASC"), makeBodyPosJS("Solstice", 90.0, 0.0), polarCtx, "semi_arc", "direct");
        }} catch (e) {{
          out.circumpolarBlocked = !!e.isCircumpolar;
        }}

        // 8. Historical primary-source benchmarks
        const cromCtx = makeChartCtxJS({{ ramc: 237 + 40 / 60, lat: 52 + 22 / 60, eps: 23.5 }});
        const cromBodies = parseDirBodies(CROMWELL_BODIES_TEXT, cromCtx);
        const byName = n => cromBodies.find(b => b.name === n);
        out.benchmarks.cromSunSqJup = mundaneAspectArcJS(byName("Sun"), byName("Jupiter"), -90.0, cromCtx, "semi_arc", "direct");
        out.benchmarks.cromMoonSqMarsConv = mundaneAspectArcJS(byName("Moon"), byName("Mars"), 90.0, cromCtx, "semi_arc", "converse_true");
        out.benchmarks.cromMcOppJup = directionArcJS(makeAngleBodyJS("IC"), byName("Jupiter"), cromCtx, "semi_arc", "direct");
        out.benchmarks.cromAscSextSun = mundaneAspectArcJS(makeAngleBodyJS("ASC"), byName("Sun"), -60.0, cromCtx, "semi_arc", "direct");
        out.benchmarks.cromRaptSunMars = raptParallelHitsJS(byName("Sun"), byName("Mars"), cromCtx, true);

        const l14Ctx = makeChartCtxJS({{ ramc: 151 + 44 / 60, lat: 49.0, eps: s60JS(23, 31, 30) }});
        const l14SqPrinted = makeBodyPosJS("corrected square Moon (printed)", 7 * 30 + 5 + 42 / 60, -(4 + 17 / 60), 211 + 54 / 60, -(17 + 30 / 60));
        out.benchmarks.louis14AscConv = directionArcJS(makeAngleBodyJS("ASC"), l14SqPrinted, l14Ctx, "regiomontanus", "converse_true");

        const epsPt = s60JS(23, 51, 20);
        const [aRa, aDec] = eclipticToEquatorialJS(75.0, 0.0, epsPt);
        const balCtx = makeChartCtxJS({{ ramc: norm360(obliqueAscensionEqJS(aRa, aDec, 31.0) - 90.0), lat: 31.0, eps: epsPt }});
        out.benchmarks.balbillusL71Oa = directionArcJS(makeBodyPosJS("Saturn", 274.0, 0.0), makeBodyPosJS("Mars", 314.0, 0.0), balCtx, "cardinal", "direct");
        out.benchmarks.balbillusL71SemiArc = directionArcJS(makeBodyPosJS("Saturn", 274.0, 0.0), makeBodyPosJS("Mars", 314.0, 0.0), balCtx, "semi_arc", "direct");

        console.log(JSON.stringify(out));
        """
    )
    js = _run_node_json(harness)

    # 1. Verify kernels
    for k in js["kernels"]:
        ra, dec = ecliptic_to_equatorial(k["lon"], k["lat"], k["eps"])
        lon2, lat2 = equatorial_to_ecliptic(ra, dec, k["eps"])
        dsa, nsa = semi_arcs(dec, 48.0)
        ctx = ChartContext(ramc_deg=117.4666667, lat_deg=48.0, eps_deg=k["eps"])
        psi = mundane_phase(ra, dec, ctx)
        dt = dtheta_to_phase(ra, dec, 135.0, ctx)
        rp = regio_position(ra, dec, ctx)
        zpl = zodiacal_parallel_longitudes(dec, k["eps"], contra=False)
        zcl = zodiacal_parallel_longitudes(dec, k["eps"], contra=True)
        eoa = ecliptic_from_oa(149.2, 31.0, k["eps"])
        assert abs(signed_diff(k["ra"], ra)) < PD_PARITY_TOL
        assert abs(k["dec"] - dec) < PD_PARITY_TOL
        assert abs(signed_diff(k["lon2"], lon2)) < PD_PARITY_TOL
        assert abs(k["lat2"] - lat2) < PD_PARITY_TOL
        assert abs(k["dsa"] - dsa) < PD_PARITY_TOL and abs(k["nsa"] - nsa) < PD_PARITY_TOL
        assert abs(signed_diff(k["psi"], psi)) < PD_PARITY_TOL
        assert abs(signed_diff(k["dt"], dt)) < PD_PARITY_TOL
        assert abs(signed_diff(k["rp"][0], rp[0])) < PD_PARITY_TOL
        assert abs(k["rp"][1] - rp[1]) < PD_PARITY_TOL and abs(k["rp"][2] - rp[2]) < PD_PARITY_TOL
        assert len(k["zpl"]) == len(zpl) and all(abs(signed_diff(a, b)) < PD_PARITY_TOL for a, b in zip(k["zpl"], zpl))
        assert len(k["zcl"]) == len(zcl) and all(abs(signed_diff(a, b)) < PD_PARITY_TOL for a, b in zip(k["zcl"], zcl))
        assert abs(signed_diff(k["eoa"], eoa)) < PD_PARITY_TOL

    # 2. Verify full system x motion x ray_mode x aspect matrix across all 5 contexts
    py_ctxs = {
        k: ChartContext(ramc_deg=v["ramc"], lat_deg=v["lat"], eps_deg=v["eps"], ayanamsa_deg=v["ayanamsa"], sun_lon_deg=v["sunLon"])
        for k, v in ctx_specs.items()
    }
    py_bodies = {b["name"]: BodyPosition(b["name"], b["lon"], b["lat"]) for b in body_specs}
    py_prom = py_bodies["Saturn"]
    assert len(js["matrix"]) >= 1000
    for row in js["matrix"]:
        sig = angle(row["sig"]) if row["sigAngle"] else py_bodies[row["sig"]]
        spec = DirectionSpec(
            system=PoleSystem(row["sys"]),
            motion=DirectionMotion(row["mot"]),
            ray_mode=RayLatMode(row["ray"]),
            opposition_mode=OppositionLatMode(row["opp"]),
            aspect_deg=row["asp"],
            key=TimeKey.NAIBOD,
        )
        py_hit = direct_pair(sig, PromissorSpec(py_prom, row["asp"]), py_ctxs[row["ck"]], spec)
        assert abs(signed_diff(row["arc"], py_hit.arc_deg)) < PD_PARITY_TOL, row
        assert abs(row["yrs"] - py_hit.years) < PD_PARITY_TOL, row

    # Confirm direct != true converse != naive converse on a non-angular significator
    non_ang = [r for r in js["matrix"] if r["ck"] == "north_48" and r["sig"] == "Sun" and r["sys"] == "semi_arc" and r["ray"] == "body_lat_zero_rays" and r["asp"] == 0.0]
    by_mot = {r["mot"]: r["arc"] for r in non_ang}
    assert abs(signed_diff(by_mot["converse_true"], by_mot["converse_prenatal"])) > 1.0

    # Verify mundane parallels & rapt parallels
    for row in js["parallels"]:
        py_arc = mundane_parallel_arc(py_bodies["Sun"], py_bodies["Mars"], py_ctxs[row["ck"]], DirectionMotion(row["mot"]), contra=row["contra"])
        assert abs(signed_diff(row["arc"], py_arc)) < PD_PARITY_TOL, row
    for ck, py_ctx in py_ctxs.items():
        py_rapt = rapt_parallel_hits(py_bodies["Sun"], py_bodies["Mars"], py_ctx, include_contra=True)
        j_rapt = js["rapt"][ck]
        assert len(j_rapt) == len(py_rapt), ck
        for jh, ph in zip(j_rapt, py_rapt):
            assert jh["kind"] == ph.kind and jh["axis"] == ph.axis, ck
            assert abs(jh["arcDeg"] - ph.arc_deg) < PD_PARITY_TOL, ck
            assert abs(signed_diff(jh["psi1Deg"], ph.psi1_deg)) < PD_PARITY_TOL
            assert abs(signed_diff(jh["psi2Deg"], ph.psi2_deg)) < PD_PARITY_TOL

    # 3. Verify time keys
    for row in js["keys"]:
        k = TimeKey(row["key"])
        custom = 0.985 if k == TimeKey.CUSTOM else None
        assert abs(row["days"] - arc_to_days(30.05, k, py_ctxs["north_48"], custom)) < PD_PARITY_TOL
        assert abs(row["years"] - arc_to_years(30.05, k, py_ctxs["north_48"], custom)) < PD_PARITY_TOL
        assert abs(row["arcFromYears"] - years_to_arc(30.5, k, py_ctxs["north_48"], custom)) < PD_PARITY_TOL
        assert abs(row["arcFromDays"] - days_to_arc(11134.0, k, py_ctxs["north_48"], custom)) < PD_PARITY_TOL

    # 4. Verify Regiomontanus inversion
    for mot_key, mot_enum in (("converse", DirectionMotion.CONVERSE_TRUE), ("direct", DirectionMotion.DIRECT)):
        py_inv = regiomontanus_inverse(REGIO_1559_FORTUNE, 24.0, regio_1559_ctx(), mot_enum)
        j_inv = js["inverse"][mot_key]
        assert abs(j_inv["dsaDeg"] - py_inv["dsa_deg"]) < PD_PARITY_TOL
        assert abs(j_inv["poleDeg"] - py_inv["pole_deg"]) < PD_PARITY_TOL
        assert abs(signed_diff(j_inv["oaSigUnderPoleDeg"], py_inv["oa_sig_under_pole_deg"])) < PD_PARITY_TOL
        assert abs(signed_diff(j_inv["targetOaDeg"], py_inv["target_oa_deg"])) < PD_PARITY_TOL
        assert abs(signed_diff(j_inv["lonDeg"], py_inv["lon_deg"])) < PD_PARITY_TOL

    # 5. Verify birth-time sensitivity
    py_sens = birth_time_sensitivity(
        py_bodies["Sun"], PromissorSpec(py_bodies["Saturn"], -90.0), py_ctxs["north_48"],
        DirectionSpec(system=PoleSystem.SEMI_ARC, motion=DirectionMotion.DIRECT, ray_mode=RayLatMode.BODY_LAT_ZERO_RAYS, key=TimeKey.NAIBOD),
        minutes=4.0,
    )
    js_sens = js["sensitivity"]
    assert abs(js_sens["arcDeg"] - py_sens.arc_deg) < PD_PARITY_TOL
    assert abs(js_sens["arcEarlyDeg"] - py_sens.arc_early_deg) < PD_PARITY_TOL
    assert abs(js_sens["arcLateDeg"] - py_sens.arc_late_deg) < PD_PARITY_TOL
    assert abs(js_sens["dArcPerMin"] - py_sens.d_arc_per_min) < PD_PARITY_TOL

    # 6. Verify bound distribution and scan ranking
    py_bounds = distribute_through_bounds(
        angle("ASC"), py_ctxs["north_48"], BoundSystem.EGYPTIAN,
        DirectionSpec(system=PoleSystem.SEMI_ARC, ray_mode=RayLatMode.BODY_LAT_ZERO_RAYS, key=TimeKey.NAIBOD),
        max_arc_deg=45.0, is_day=True, partners=list(py_bodies.values()),
    )
    assert len(js["bounds"]) == len(py_bounds)
    for je, pe in zip(js["bounds"], py_bounds):
        assert je["lord"] == pe.lord and je["sign"] == pe.sign
        assert abs(je["arcStartDeg"] - pe.arc_start_deg) < PD_PARITY_TOL
        assert abs(je["arcEndDeg"] - pe.arc_end_deg) < PD_PARITY_TOL
        assert len(je["partners"]) == len(pe.partners)
        for (jn, ja), (pn, pa) in zip(je["partners"], pe.partners):
            assert jn == pn and abs(ja - pa) < PD_PARITY_TOL

    py_scan = scan_directions(
        [angle("ASC"), angle("MC")], list(py_bodies.values()), py_ctxs["north_48"],
        DirectionSpec(system=PoleSystem.REGIOMONTANUS, motion=DirectionMotion.DIRECT, ray_mode=RayLatMode.BODY_LAT_ZERO_RAYS, key=TimeKey.NAIBOD),
        max_arc_deg=45.0,
    )
    assert len(js["scan"]) == len(py_scan)
    for jh, ph in zip(js["scan"], py_scan):
        assert jh["significator"] == ph.significator and jh["promissor"] == ph.promissor
        assert abs(jh["arcDeg"] - ph.arc_deg) < PD_PARITY_TOL

    # 7. Verify circumpolar guard matches Python CircumpolarError
    with pytest.raises(CircumpolarError):
        direction_arc(angle("ASC"), BodyPosition("Solstice", 90.0), ChartContext(ramc_deg=0.0, lat_deg=70.0, eps_deg=23.5), PoleSystem.SEMI_ARC)
    assert js["circumpolarBlocked"] is True

    # 8. Verify historical primary-source benchmarks match Python to < 1e-8 deg
    b = js["benchmarks"]
    assert abs(b["cromSunSqJup"] - mundane_aspect_arc(CROMWELL_SPECULUM["Sun"], CROMWELL_SPECULUM["Jupiter"], -90.0, cromwell_ctx())) < PD_PARITY_TOL
    assert abs(b["cromMoonSqMarsConv"] - mundane_aspect_arc(CROMWELL_SPECULUM["Moon"], CROMWELL_SPECULUM["Mars"], 90.0, cromwell_ctx(), motion=DirectionMotion.CONVERSE_TRUE)) < PD_PARITY_TOL
    assert abs(b["cromMcOppJup"] - direction_arc(angle("IC"), CROMWELL_SPECULUM["Jupiter"], cromwell_ctx(), PoleSystem.SEMI_ARC)) < PD_PARITY_TOL
    assert abs(b["cromAscSextSun"] - mundane_aspect_arc(angle("ASC"), CROMWELL_SPECULUM["Sun"], -60.0, cromwell_ctx())) < PD_PARITY_TOL
    py_crom_rapt = rapt_parallel_hits(CROMWELL_SPECULUM["Sun"], CROMWELL_SPECULUM["Mars"], cromwell_ctx())
    assert len(b["cromRaptSunMars"]) == len(py_crom_rapt)
    for jh, ph in zip(b["cromRaptSunMars"], py_crom_rapt):
        assert jh["kind"] == ph.kind and jh["axis"] == ph.axis and abs(jh["arcDeg"] - ph.arc_deg) < PD_PARITY_TOL
    assert abs(b["louis14AscConv"] - direction_arc(angle("ASC"), LOUIS_XIV_MOON_SQUARE_PRINTED, louis_xiv_ctx(), PoleSystem.REGIOMONTANUS, DirectionMotion.CONVERSE_TRUE)) < PD_PARITY_TOL
    assert abs(b["balbillusL71Oa"] - direction_arc(BodyPosition("Saturn", 274.0), BodyPosition("Mars", 314.0), balbillus_l71_ctx(15.0), PoleSystem.CARDINAL)) < PD_PARITY_TOL
    assert abs(b["balbillusL71SemiArc"] - direction_arc(BodyPosition("Saturn", 274.0), BodyPosition("Mars", 314.0), balbillus_l71_ctx(15.0), PoleSystem.SEMI_ARC)) < PD_PARITY_TOL


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_directions_ui_footnotes_presets_and_xss_resilience():
    _, pure_js = _load_pure_js()
    ids = [
        "dir-ramc", "dir-lat", "dir-eps", "dir-aya", "dir-bodies",
        "dir-sig", "dir-prom", "dir-aspect", "dir-system", "dir-motion", "dir-ray",
        "dir-key", "dir-opp", "dir-custom", "dir-by", "dir-bm", "dir-bd", "dir-bh", "dir-bcal",
        "dir-out", "dir-scan-sigs", "dir-scan-max", "dir-scan-aspects", "dir-scan-out",
        "dir-rapt-a", "dir-rapt-b", "dir-rapt-out",
        "dir-inv-sig", "dir-inv-beta", "dir-inv-arc", "dir-inv-motion", "dir-inv-out",
    ]
    harness = (
        pure_js
        + _mock_dom_prefix(ids)
        + """
        const E = id => __els[id];
        const set = (id, v) => { E(id).value = v; };
        const payload = '<img src=x onerror="alert(1)">';
        const good = {}, bad = {};

        // Initialize optional fields cleanly
        set("dir-opp", "zero"); set("dir-custom", "1"); set("dir-by", "1599"); set("dir-bm", "4"); set("dir-bd", "25"); set("dir-bh", "3"); set("dir-bcal", "julian");
        set("dir-scan-max", "60"); set("dir-scan-aspects", "ptolemaic");
        set("dir-inv-sig", "25° Virgo 00'"); set("dir-inv-beta", "0"); set("dir-inv-arc", "24"); set("dir-inv-motion", "converse_true");

        for (const preset of ["cromwell_sun_jupiter", "cromwell_moon_mars", "cromwell_mc_jupiter", "morin_louis14", "balbillus_l71"]) {
          loadDirPreset(preset);
          good["pair_" + preset] = E("dir-out").innerHTML;
          good["scan_" + preset] = E("dir-scan-out").innerHTML;
          good["rapt_" + preset] = E("dir-rapt-out").innerHTML;
        }

        // Regiomontanus 1559 Prob XXVIII inversion (even with empty body list!)
        set("dir-ramc", "117;28"); set("dir-lat", "48"); set("dir-eps", "23.5"); set("dir-aya", "0"); set("dir-bodies", "");
        runDirInverse();
        good.invRegio28 = E("dir-inv-out").innerHTML;

        // Custom body with XSS name (should escape cleanly in rendered table and footnote)
        const xssTag = '<script>alert(1)</script>';
        set("dir-bodies", xssTag + " = 10° Aries 00'\\nSun = 5° Taurus 00'");
        set("dir-sig", xssTag); set("dir-prom", "Sun"); set("dir-aspect", "0"); set("dir-ray", "body_lat_zero_rays");
        runDirPair();
        good.xssBodyName = E("dir-out").innerHTML;

        // Hostile / malformed / circumpolar inputs
        set("dir-ramc", payload); runDirPair(); bad.badRamc = E("dir-out").innerHTML;
        set("dir-ramc", "117;28"); set("dir-lat", "95"); runDirPair(); bad.badLat = E("dir-out").innerHTML;
        set("dir-lat", "70"); set("dir-bodies", "Solstice = 0° Cancer 00'"); set("dir-sig", "ASC"); set("dir-prom", "Solstice"); set("dir-system", "semi_arc");
        runDirPair(); bad.circumpolar = E("dir-out").innerHTML;
        set("dir-lat", "48"); set("dir-bodies", "Sun = 10° Aries"); set("dir-sig", "Missing"); set("dir-prom", "Sun");
        runDirPair(); bad.missingSig = E("dir-out").innerHTML;
        set("dir-scan-sigs", ""); runDirScan(); bad.emptyScan = E("dir-scan-out").innerHTML;
        set("dir-rapt-a", "Unknown"); set("dir-rapt-b", "Sun"); runDirRapt(); bad.missingRapt = E("dir-rapt-out").innerHTML;
        set("dir-inv-sig", payload); runDirInverse(); bad.badInv = E("dir-inv-out").innerHTML;
        set("dir-inv-sig", "25° Virgo 00'"); set("dir-by", "1582"); set("dir-bm", "10"); set("dir-bd", "10"); set("dir-bcal", "historical"); set("dir-sig", "ASC"); set("dir-prom", "Sun");
        runDirPair(); bad.badBirthGap = E("dir-out").innerHTML;

        console.log(JSON.stringify({ good, bad }));
        """
    )
    res = _run_node_json(harness)

    for key, out_html in {**res["good"], **res["bad"]}.items():
        assert "<img" not in out_html, f"Unescaped HTML in {key}"
        assert "<script" not in out_html, f"Unescaped script in {key}"
        assert "NaN" not in out_html, f"NaN leaked in {key}"
        assert "undefined" not in out_html, f"undefined leaked in {key}"
        assert "Infinity" not in out_html, f"Infinity leaked in {key}"
        assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", out_html, re.I), f"inline handler in {key}"
        assert not re.search(r"https?://", out_html), f"URL in {key}"

    for key, out_html in res["good"].items():
        assert "data-copy-footnote" in out_html and "Copy Footnote" in out_html, f"missing Copy Footnote in {key}"
        assert out_html.count("footnote-text") == 1, key

    # Spot-check scholarly content on key presets
    assert "4°48′" in res["good"]["pair_cromwell_sun_jupiter"]
    assert "69°21′" in res["good"]["pair_cromwell_moon_mars"]
    assert "48°43′" in res["good"]["pair_cromwell_mc_jupiter"]
    assert "8°50′" in res["good"]["pair_morin_louis14"]
    assert "37°21′" in res["good"]["pair_balbillus_l71"]
    assert "46°06′" in res["good"]["rapt_cromwell_sun_jupiter"]
    assert "04°22′ Virgo" in res["good"]["invRegio28"] and "3°30′ Virgo" in res["good"]["invRegio28"]
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in res["good"]["xssBodyName"]

    for key, out_html in res["bad"].items():
        assert "Error:" in out_html, f"expected clean error in {key}"
        assert "data-copy-footnote" not in out_html, f"unexpected footnote on error in {key}"
