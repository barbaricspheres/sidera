"""Cross-language numerical parity, DOM/XSS safety, modular file:// web layout, and CLI tests for Sidera (v0.2-v0.5)."""

from __future__ import annotations

import json
import math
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
from sidera.core import mean_obliquity
from sidera.courts import (
    COSMOLOGICAL_MODELS,
    CRISIS_STATIONS,
    CHALDEAN_ORDER,
    DAY_RULERS,
    WEEKDAYS,
    annual_stellar_parallax_bound,
    civil_weekday,
    comet_parallax_sphere_test,
    compare_cosmological_distances,
    compute_decumbiture_crises,
    distance_from_parallax_re,
    jd_from_local_mean_time,
    mars_sun_orbit_intersection,
    moon_aspects,
    planetary_hour_table,
    planetary_hours_at,
    ptolemaic_shell_at,
    ptolemaic_sphere_contiguity,
    sun_horizon_crossings,
    tychonic_geocentric_range_au,
    weekday_index,
)
from sidera.ephem import julday, planet_state
from sidera.phasis import (
    ALMAGEST_EPOCH_JD,
    GOAL_YEAR_PERIODS,
    MEAN_SIDEREAL_DAYS,
    MEAN_SYNODIC_DAYS,
    _STAR_ROWS,
    almagest_offset_audit,
    angle_ramcs,
    arcus_visionis,
    compute_star_parans,
    find_heliacal_events_in_year,
    gaurico_precession_1530,
    get_star,
    precess_equatorial_from_j2000,
    precess_star_to_jd,
    semi_arc_deg,
    star_lon_at_year,
    goal_year_span_days,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_DIR = REPO_ROOT / "web"
HTML_PATH = WEB_DIR / "index.html"
CSS_PATH = WEB_DIR / "css" / "sidera.css"
# Classic (non-module) scripts, in the order index.html loads them; file:// safe, no bundler.
JS_FILES = ("sidera-math.js", "sidera-svg.js", "sidera-presets.js", "sidera-corpus.js", "sidera-app.js")
APP_MARKER = "/* --- TAB SWITCHING & INIT --- */"


def _read_js(name: str) -> str:
    return (WEB_DIR / "js" / name).read_text(encoding="utf-8")


def _load_full_js() -> str:
    """Every web/js file concatenated in load order (router and DOM wiring included)."""
    return "\n".join(_read_js(name) for name in JS_FILES)


def _load_pure_js() -> tuple[str, str]:
    """(static bundle, pure JS).

    The static bundle is ``index.html`` + ``css/sidera.css`` (the markup and styles a scholar opens over file://).
    The pure JS is ``sidera-math.js`` + ``sidera-svg.js`` + ``sidera-presets.js`` + ``sidera-corpus.js`` + the
    handler half of ``sidera-app.js`` above the TAB SWITCHING marker: everything callable under a minimal Node DOM mock.
    """
    html = HTML_PATH.read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>\s*\S", html), "index.html must not carry inline script bodies"
    assert 'type="module"' not in html, "ES modules fail over file:// (CORS); use classic scripts"
    css = CSS_PATH.read_text(encoding="utf-8")
    app = _read_js("sidera-app.js")
    assert APP_MARKER in app
    pure_js = "\n".join([
        _read_js("sidera-math.js"), _read_js("sidera-svg.js"), _read_js("sidera-presets.js"),
        _read_js("sidera-corpus.js"), app.split(APP_MARKER)[0],
    ])
    return html + "\n" + css, pure_js


def _run_node_json(js_code: str) -> dict:
    proc = subprocess.run(["node"], input=js_code, check=True, capture_output=True, text=True)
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
    assert "v1.3.0" in html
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
    full_script = _load_full_js()
    subprocess.run(["node", "--check"], input=full_script, check=True, capture_output=True, text=True)


def test_package_version_and_exports_complete():
    assert re.match(r"^(0\.[3-9]|1\.\d+)\.\d+((a|b|rc)\d+|-dev)?$", sidera.__version__)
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
    full_js = _load_full_js()
    assert "data-copy-footnote" in full_js and 'document.addEventListener("click"' in full_js
    assert "[data-copy-latex]" in full_js and "[data-chart-aspects]" in full_js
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
        assert "data-copy-latex" in out_html and "Copy LaTeX" in out_html, f"no Copy LaTeX in {key}"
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


# ---------------------------------------------------------------------------
# v1.0 modular web layout (Bottleneck 1): classic scripts, file:// safe, offline
# ---------------------------------------------------------------------------

_LOAD_ORDER_HARNESS = r"""
const fs = require("fs"); const vm = require("vm"); const path = require("path");
const dir = process.argv[1]; const files = JSON.parse(process.argv[2]); const query = process.argv[3] || "";
const defaults = JSON.parse(process.argv[4] || "{}");
function mkEl() {
  return { value: "", innerHTML: "", textContent: "", style: {}, dataset: {}, hidden: false,
    classList: { toggle() {}, add() {}, remove() {}, contains() { return false; } },
    addEventListener() {}, setAttribute() {}, getAttribute() { return null; }, removeAttribute() {},
    querySelector() { return null; }, querySelectorAll() { return []; }, closest() { return null; },
    appendChild() {}, focus() {}, scrollIntoView() {} };
}
const els = {};
global.document = { getElementById: id => (els[id] = els[id] || Object.assign(mkEl(), { value: defaults[id] ?? "" })),
  querySelectorAll: () => [], querySelector: () => null, addEventListener() {}, createElement: () => mkEl(), body: mkEl() };
global.window = { location: { search: query, pathname: "/index.html", hash: "" }, history: { replaceState() {} },
  addEventListener() {}, scrollTo() {} };
global.navigator = {};
for (const f of files) vm.runInThisContext(fs.readFileSync(path.join(dir, f), "utf8"), { filename: f });
console.log(JSON.stringify({ ok: true, tab: CURRENT_TAB, focus: CURRENT_FOCUS, lens: CURRENT_LENS,
  starOptions: (els["ph-star"] || {}).innerHTML || "", phStar: (els["ph-star-out"] || {}).innerHTML || "",
  ctHr: (els["ct-hr-out"] || {}).innerHTML || "", ctCos: (els["ct-cos-out"] || {}).innerHTML || "",
  cityOptions: (els["sph-city-a"] || {}).innerHTML || "", sphClime: (els["sph-clime-out"] || {}).innerHTML || "",
  zijFor: (els["zij-for-out"] || {}).innerHTML || "" }));
"""


def _form_defaults(html: str) -> dict:
    """Initial control values exactly as index.html declares them (inputs, textareas, selected options)."""
    vals: dict[str, str] = {}
    for m in re.finditer(r"<input\b([^>]*)>", html):
        attrs = m.group(1)
        idm = re.search(r'\bid="([^"]+)"', attrs)
        if idm:
            vm_ = re.search(r'\bvalue="([^"]*)"', attrs)
            vals[idm.group(1)] = vm_.group(1) if vm_ else ""
    for m in re.finditer(r'<textarea\b[^>]*\bid="([^"]+)"[^>]*>([\s\S]*?)</textarea>', html):
        vals[m.group(1)] = m.group(2)
    for m in re.finditer(r'<select\b[^>]*\bid="([^"]+)"[^>]*>([\s\S]*?)</select>', html):
        opts = re.findall(r'<option\b([^>]*)>([^<]*)</option>', m.group(2))
        pick = next((o for o in opts if "selected" in o[0]), opts[0] if opts else None)
        if pick is not None:
            vm_ = re.search(r'value="([^"]*)"', pick[0])
            vals[m.group(1)] = vm_.group(1) if vm_ else pick[1]
    return vals


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_web_is_modular_classic_script_file_url_safe_and_offline():
    html = HTML_PATH.read_text(encoding="utf-8")
    css = CSS_PATH.read_text(encoding="utf-8")
    # Layout: one stylesheet link and four ordered classic scripts; no modules, no inline script or style bodies
    assert '<link rel="stylesheet" href="css/sidera.css">' in html
    srcs = re.findall(r'<script src="js/([a-z-]+\.js)"></script>', html)
    assert tuple(srcs) == JS_FILES, srcs
    assert "<script>" not in html and "<style>" not in html and 'type="module"' not in html
    assert not re.search(r"^\s*(import|export)\s", _load_full_js(), re.M), "ES module syntax breaks file:// loading"
    n_lines = len(html.splitlines())
    assert n_lines < 1100, f"index.html exceeds 1100-line modular cap ({n_lines} lines)"
    assert len(re.findall(r'\sstyle="', html)) == 0, "presentation belongs in css/sidera.css (zero inline style=)"
    assert "v1.3.0" in html and "v1.3.0" in _read_js("sidera-app.js") and "v1.3.0" in _read_js("sidera-math.js")
    # UX guarantees carried by the stylesheet
    assert "@media (prefers-color-scheme: dark)" in css and ".table-wrap" in css and "flex-wrap: wrap" in css
    assert "@media print" in css
    # Offline integrity and no inline handlers anywhere under web/
    for f in [HTML_PATH, CSS_PATH] + [WEB_DIR / "js" / name for name in JS_FILES]:
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"https?://", text), f"network URL in {f.name}"
        assert "fetch(" not in text and "XMLHttpRequest" not in text, f"network call in {f.name}"
    assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", html, re.I)
    # Every JS file parses on its own
    for name in JS_FILES:
        subprocess.run(["node", "--check", str(WEB_DIR / "js" / name)], check=True, capture_output=True, text=True)
    # Browser-faithful load: each file runs as its own classic script against one shared global (as over file://),
    # so a load-time reference to a later file fails here even though plain concatenation would hoist it.
    for query in ("", "?tool=phasis&focus=1", "?tool=courts&tradition=greek", "?tool=sphaera&focus=1", "?tool=sphaera&tradition=persian", "?tool=bogus&tradition=xx"):
        proc = subprocess.run(
            ["node", "-e", _LOAD_ORDER_HARNESS, str(WEB_DIR / "js"), json.dumps(list(JS_FILES)), query,
             json.dumps(_form_defaults(html))],
            check=True, capture_output=True, text=True,
        )
        out = json.loads(proc.stdout.strip())
        assert out["ok"] is True
        if "phasis" in query:
            assert out["tab"] == "phasis" and out["focus"] is True
            assert out["starOptions"].count("<option") == 30
            assert "Regulus" in out["phStar"] and "data-copy-latex" in out["phStar"]
        if "courts" in query:
            assert out["tab"] == "courts" and out["lens"] == "greek"
            assert "data-copy-footnote" in out["ctHr"] and "data-copy-latex" in out["ctCos"]
        if "sphaera" in query:
            assert out["tab"] == "sphaera"
            assert out["cityOptions"].count("<option") == 40
            assert "Dia Rhodou" in out["sphClime"] and "data-copy-latex" in out["sphClime"]
            assert "svg class=\"sidera-resid\"" in out["zijFor"]
            if "focus=1" in query:
                assert out["focus"] is True
            if "tradition=persian" in query:
                assert out["lens"] == "persian"
        if "bogus" in query:
            assert out["tab"] == "home" and out["lens"] == "all"
    # The v0.5 and v1.1 instruments are first-class tabs with lens, overview door and deep-link target
    assert re.search(r'data-tab="phasis" data-traditions="greek,persian"', html)
    assert re.search(r'data-tab="courts" data-traditions="greek"', html)
    assert re.search(r'data-tab="sphaera" data-traditions="greek,persian"', html)
    for tool in ("phasis", "courts", "sphaera"):
        assert f'data-open-tool="{tool}"' in html and f'id="tab-{tool}"' in html


# ---------------------------------------------------------------------------
# v1.0 SVG anti-collision fan-out (Bottleneck 4): stelliums never overlap
# ---------------------------------------------------------------------------

STELLIUM_CASES = {
    # 5 planets inside 6 degrees of Scorpio
    "scorpio5": [("Sun", 221.0), ("Mercury", 222.5), ("Venus", 223.0), ("Mars", 224.2), ("Saturn", 226.9), ("Moon", 40.0), ("Jupiter", 120.0)],
    # Tarutius, Horoscope of Rome (754 BCE): four planets at exactly 15 Scorpio, Ascendant there too
    "tarutius": [("Sun", 45.0), ("Moon", 195.0), ("Mercury", 225.0), ("Venus", 225.0), ("Mars", 225.0), ("Jupiter", 345.0), ("Saturn", 225.0)],
    # all seven inside 15 degrees, straddling 0 Aries
    "seven_across_aries": [("Sun", 352.0), ("Moon", 354.5), ("Mercury", 357.0), ("Venus", 359.5), ("Mars", 1.0), ("Jupiter", 3.5), ("Saturn", 6.0)],
    # 1504 Cancer conjunction cluster
    "cancer1504": [("Sun", 72.4), ("Moon", 95.0), ("Mercury", 60.2), ("Venus", 98.1), ("Mars", 96.0), ("Jupiter", 96.9), ("Saturn", 97.6)],
}


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_svg_anti_collision_fan_out_never_overlaps_stellium_labels():
    _, pure_js = _load_pure_js()
    harness = (
        pure_js
        + f"""
        const cases = {json.dumps(STELLIUM_CASES)};
        const out = {{}};
        const pts = (svg, cls) => [...svg.matchAll(new RegExp('<text class="' + cls + '" x="([-0-9.]+)" y="([-0-9.]+)"', "g"))].map(m => [Number(m[1]), Number(m[2])]);
        for (const [key, rows] of Object.entries(cases)) {{
          const planets = rows.map(([name, lon]) => ({{ name, lon }}));
          const asc = key === "tarutius" ? 225.0 : 200.0;
          const o = {{ asc, planets, aspects: true }};
          const wheel = renderChartSvg({{ ...o, style: "wheel" }});
          const square = renderChartSvg({{ ...o, style: "square" }});
          const layout = chartWheelLayout(o, chartPlanets(planets));
          out[key] = {{
            disp: chartFanOutAngles(rows.map(r => r[1]), 8),
            glyphs: pts(wheel, "t-planet"), degs: pts(wheel, "t-deg"),
            squareGlyphs: pts(square, "t-planet(?: t-planet-sm)?"),
            shifted: layout.filter(L => L.shifted).length,
            leads: (wheel.match(/class="c-lead"/g) || []).length,
            chords: (wheel.match(/class="c-asp-/g) || []).length,
            hiddenChords: renderChartSvg({{ ...o, aspects: false }}).includes('class="c-aspects" display="none"'),
            wheel, square,
          }};
        }}
        out.edge = {{ empty: chartFanOutAngles([]), one: chartFanOutAngles([123.4]),
                      crowd: chartFanOutAngles(Array.from({{ length: 60 }}, () => 10.0), 8) }};
        console.log(JSON.stringify(out));
        """
    )
    js = _run_node_json(harness)

    def min_pair(points):
        best = 1e9
        for i in range(len(points)):
            for j in range(i + 1, len(points)):
                best = min(best, ((points[i][0] - points[j][0]) ** 2 + (points[i][1] - points[j][1]) ** 2) ** 0.5)
        return best

    for key, rows in STELLIUM_CASES.items():
        r = js[key]
        lons = [lon for _, lon in rows]
        disp = r["disp"]
        # 1. circular separation >= 8 deg between every pair of display angles, across 0/360 too
        for i in range(len(disp)):
            for j in range(i + 1, len(disp)):
                assert abs(signed_diff(disp[i], disp[j])) >= 8.0 - 1e-9, (key, i, j, disp)
        # 2. zodiacal order preserved (cyclic order of display angles equals cyclic order of true longitudes)
        order_true = sorted(range(len(lons)), key=lambda k: (lons[k], k))
        order_disp = sorted(range(len(disp)), key=lambda k: disp[k])
        rot = order_disp.index(order_true[0])
        assert order_disp[rot:] + order_disp[:rot] == order_true, key
        # 3. minimal displacement: a cluster of n stays within (n-1)/2 * 8 deg of its members
        assert max(abs(signed_diff(d, t)) for d, t in zip(disp, lons)) <= 3 * 8.0 + 1e-9, key
        # 4. pixel-level: no two planet glyphs or degree labels closer than 10 px, wheel and square
        assert len(r["glyphs"]) == len(rows) and len(r["degs"]) == len(rows)
        assert min_pair(r["glyphs"]) >= 10.0, (key, min_pair(r["glyphs"]))
        assert min_pair(r["degs"]) >= 10.0, (key, min_pair(r["degs"]))
        assert len(r["squareGlyphs"]) == len(rows)
        assert min_pair(r["squareGlyphs"]) >= 10.0, (key, min_pair(r["squareGlyphs"]))
        # 5. every displaced label is tied to its true degree by a leader line
        assert r["leads"] == r["shifted"] and r["shifted"] >= 2, key
        # 6. Ptolemaic aspect chords match an independent count; hidden unless requested
        expected = sum(
            1
            for i in range(len(lons))
            for j in range(i + 1, len(lons))
            for ang in (60, 90, 120, 180)
            if abs(abs(signed_diff(lons[i], lons[j])) - ang) <= 6.0
        )
        assert r["chords"] == expected, (key, r["chords"], expected)
        assert r["hiddenChords"] is True or expected == 0
        for svg in (r["wheel"], r["square"]):
            assert "NaN" not in svg and "undefined" not in svg and not re.search(r"https?://", svg)
    assert js["tarutius"]["shifted"] >= 4
    assert js["edge"]["empty"] == [] and abs(js["edge"]["one"][0] - 123.4) < 1e-12
    crowd = js["edge"]["crowd"]
    assert len(crowd) == 60 and min(abs(signed_diff(crowd[i], crowd[(i + 1) % 60])) for i in range(60)) >= 6.0 - 1e-9


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_copy_latex_tables_escape_and_footnote():
    _, pure_js = _load_pure_js()
    harness = (
        pure_js
        + r"""
        const rows = [["Body", "Lon. & Lat.", "Δ (arcmin)"], ["Sun", "12° Leo 30′", "−2.5 ± 0.1"], ["50% $x_1$ {a} #~^\\", "", ""]];
        console.log(JSON.stringify({
          tab: tableToLatexJS(rows), empty: tableToLatexJS([]),
          full: resultLatexJS([rows], "Sidera v1.3.0, test & check 100%"),
          fn: footnoteHtml("x <b>y</b>"),
        }));
        """
    )
    js = _run_node_json(harness)
    tab = js["tab"]
    assert tab.startswith("\\begin{tabular}{lll}") and tab.endswith("\\end{tabular}")
    assert "\\toprule" in tab and "\\midrule" in tab and "\\bottomrule" in tab
    assert "Lon. \\& Lat." in tab and "12\\textdegree{} Leo 30$'$" in tab and "$-$2.5 $\\pm$ 0.1" in tab
    assert "50\\% \\$x\\_1\\$ \\{a\\} \\#\\textasciitilde{}\\textasciicircum{}\\textbackslash{}" in tab
    assert js["empty"] == ""
    assert "% Sidera v1.3.0" in js["full"]
    assert "\\begin{table}[ht]" in js["full"] and "\\footnote{Sidera v1.3.0, test \\& check 100\\%}" in js["full"]
    assert "data-copy-latex" in js["fn"] and "Copy LaTeX" in js["fn"] and "<b>" not in js["fn"]


# ---------------------------------------------------------------------------
# v0.5 browser instruments: tab-phasis and tab-courts (UI, XSS, footnotes)
# ---------------------------------------------------------------------------

PHASIS_COURTS_IDS = [
    "ph-star", "ph-year", "ph-star-out", "ph-audit-out", "ph-hel-star", "ph-hel-year", "ph-hel-lat", "ph-hel-lon",
    "ph-hel-av", "ph-hel-cal", "ph-hel-out", "ph-par-year", "ph-par-month", "ph-par-day", "ph-par-lat", "ph-par-orb",
    "ph-par-planets", "ph-par-out", "ph-goal-body", "ph-goal-out",
    "ct-hr-year", "ct-hr-month", "ct-hr-day", "ct-hr-hour", "ct-hr-lat", "ct-hr-lon", "ct-hr-h0", "ct-hr-cal", "ct-hr-out",
    "ct-dec-year", "ct-dec-month", "ct-dec-day", "ct-dec-hour", "ct-dec-lat", "ct-dec-lon", "ct-dec-orb", "ct-dec-planets",
    "ct-dec-out", "ct-cos-par", "ct-cos-kind", "ct-cos-star", "ct-cos-out",
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_phasis_and_courts_tabs_render_footnotes_latex_and_resist_bad_input():
    html, pure_js = _load_pure_js()
    for pid in PHASIS_COURTS_IDS:
        assert f'id="{pid}"' in html, f"missing control {pid}"
    harness = (
        pure_js
        + _mock_dom_prefix(PHASIS_COURTS_IDS)
        + """
        const E = id => __els[id];
        const set = (id, v) => { E(id).value = v; };
        const payload = '<img src=x onerror="alert(1)">';
        const R = {}, bad = {};
        populateStarSelects(); R.options = E("ph-star").innerHTML;
        set("ph-star", "Regulus"); set("ph-year", "1530"); runPhStar(); R.star = E("ph-star-out").innerHTML;
        set("ph-star", "Achernar"); runPhStar(); R.achernar = E("ph-star-out").innerHTML;
        runPhAudit(); R.audit = E("ph-audit-out").innerHTML;
        loadPhPreset("heliacal", "sirius139"); R.sirius = E("ph-hel-out").innerHTML;
        loadPhPreset("heliacal", "canopus1558"); R.canopus = E("ph-hel-out").innerHTML;
        set("ph-par-year", "2000"); set("ph-par-month", "1"); set("ph-par-day", "1"); set("ph-par-lat", "40"); set("ph-par-orb", "1");
        set("ph-par-planets", "Jupiter = 25° Aries 15'\\nSaturn = 10° Taurus 24'"); runPhParans(); R.parans = E("ph-par-out").innerHTML;
        set("ph-goal-body", "all"); runPhGoal(); R.goal = E("ph-goal-out").innerHTML;
        loadCtPreset("wolf1558"); R.wolf = E("ct-hr-out").innerHTML;
        set("ct-hr-h0", "0"); runCtHours(); R.wolfGeom = E("ct-hr-out").innerHTML;
        set("ct-dec-year", "1500"); set("ct-dec-month", "3"); set("ct-dec-day", "1"); set("ct-dec-hour", "9"); set("ct-dec-lat", "45.46");
        set("ct-dec-lon", "9.19"); set("ct-dec-orb", "6"); set("ct-dec-planets", "Saturn = 5° Cancer\\nJupiter = 20° Leo");
        runCtDecumbiture(); R.decumb = E("ct-dec-out").innerHTML;
        set("ct-cos-par", "15"); set("ct-cos-kind", "upper"); set("ct-cos-star", "1"); runCtCosmology(); R.cosmo = E("ct-cos-out").innerHTML;
        set("ct-cos-par", "60"); set("ct-cos-kind", "exact"); runCtCosmology(); R.cosmoSub = E("ct-cos-out").innerHTML;

        set("ph-star", payload); runPhStar(); bad.star = E("ph-star-out").innerHTML;
        set("ph-star", "Regulus"); set("ph-year", ""); runPhStar(); bad.starYear = E("ph-star-out").innerHTML;
        set("ph-hel-star", "Sirius"); set("ph-hel-year", "139"); set("ph-hel-lat", "95"); runPhHeliacal(); bad.helLat = E("ph-hel-out").innerHTML;
        set("ph-hel-lat", "29.85"); set("ph-hel-av", payload); runPhHeliacal(); bad.helAv = E("ph-hel-out").innerHTML;
        set("ph-hel-av", ""); set("ph-hel-cal", payload); runPhHeliacal(); bad.helCal = E("ph-hel-out").innerHTML;
        set("ph-par-planets", payload + " = 10 Aries"); runPhParans(); bad.parPlanet = E("ph-par-out").innerHTML;
        set("ph-par-planets", "Jupiter = 10 Aries\\nJupiter = 11 Aries"); runPhParans(); bad.parDup = E("ph-par-out").innerHTML;
        set("ph-par-planets", ""); set("ph-par-month", "2"); set("ph-par-day", "30"); runPhParans(); bad.parDate = E("ph-par-out").innerHTML;
        set("ph-goal-body", payload); runPhGoal(); bad.goal = E("ph-goal-out").innerHTML;
        set("ct-hr-lat", "89.5"); set("ct-hr-month", "6"); set("ct-hr-day", "21"); runCtHours(); bad.hrPolar = E("ct-hr-out").innerHTML;
        set("ct-hr-lat", ""); runCtHours(); bad.hrEmpty = E("ct-hr-out").innerHTML;
        set("ct-hr-lat", "48"); set("ct-hr-year", "1582"); set("ct-hr-month", "10"); set("ct-hr-day", "10"); set("ct-hr-cal", "historical"); runCtHours(); bad.hrGap = E("ct-hr-out").innerHTML;
        set("ct-dec-planets", payload); runCtDecumbiture(); bad.decPayload = E("ct-dec-out").innerHTML;
        set("ct-dec-planets", ""); set("ct-dec-hour", "25"); runCtDecumbiture(); bad.decHour = E("ct-dec-out").innerHTML;
        set("ct-cos-par", payload); runCtCosmology(); bad.cosPayload = E("ct-cos-out").innerHTML;
        set("ct-cos-par", "0"); runCtCosmology(); bad.cosZero = E("ct-cos-out").innerHTML;
        console.log(JSON.stringify({ R, bad }));
        """
    )
    res = _run_node_json(harness)
    for key, out_html in {**res["R"], **res["bad"]}.items():
        assert "<img" not in out_html and "<script" not in out_html, f"unescaped markup in {key}"
        for leak in ("NaN", "undefined", "Infinity", "[object"):
            assert leak not in out_html, f"{leak} leaked in {key}"
        assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", out_html, re.I), f"inline handler in {key}"
        assert not re.search(r"https?://", out_html), f"URL in {key}"
    R, bad = res["R"], res["bad"]
    assert R["options"].count("<option") == 30 and "not in Almagest" in R["options"]
    for key, out_html in R.items():
        if key == "options":
            continue
        assert "data-copy-footnote" in out_html and "Copy Footnote" in out_html, f"no Copy Footnote in {key}"
        assert "data-copy-latex" in out_html and "Copy LaTeX" in out_html, f"no Copy LaTeX in {key}"
        assert out_html.count("footnote-text") == 1, key
        if key != "canopus":
            assert "<table>" in out_html and "table-wrap" in out_html, f"no result table in {key}"
    assert "Regulus" in R["star"] and "Alfonsine" in R["star"] and "Tetrabiblos" in R["star"]
    assert "not catalogued" in R["achernar"]
    assert R["audit"].count("<tr>") == 29 + 1
    assert "Heliacal rising" in R["sirius"] and "0139-07-" in R["sirius"]
    assert "never crosses the horizon" in R["canopus"]
    assert "Saturn" in R["parans"] and "paran" in R["parans"]
    assert R["goal"].count("<tr>") == 8 + 1
    assert "Hour of Sun" in R["wolf"] and "Saturn</strong> (Saturday)" in R["wolf"] and R["wolf"].count("<tr") == 25
    assert "crisis of the 7th day" in R["decumb"] and "Saturn" in R["decumb"] and "Jupiter" in R["decumb"]
    assert "Supralunar: at least 229 Earth radii, within the Venus region" in R["cosmo"]
    assert "Tycho" in R["cosmo"] and "cross" in R["cosmo"]
    assert "Sublunar" in R["cosmoSub"] or "Supralunar at about" in R["cosmoSub"]
    for key, out_html in bad.items():
        assert "Error:" in out_html, f"expected a clean error for {key}: {out_html[:200]}"
        assert "data-copy-footnote" not in out_html, key
    assert "&lt;img" in bad["star"] and "&lt;img" in bad["parPlanet"]


# ---------------------------------------------------------------------------
# v0.5 phasis & courts kernels: JS-vs-Python parity (deterministic < 1e-6 deg; offline ephemeris to stated tolerances)
# ---------------------------------------------------------------------------

KERNEL_TOL = 1e-6
_JS_CACHE: dict[str, str] = {}

def _run_js(body: str):
    if "src" not in _JS_CACHE:
        _JS_CACHE["src"] = _load_pure_js()[1]
    code = (
        _JS_CACHE["src"]
        + "\nconst __rep = (k, v) => (v === Infinity ? '__inf__' : (v === -Infinity ? '__-inf__' : v));\n"
        + "const __out = (() => {\n" + body + "\n})();\n"
        + "process.stdout.write(JSON.stringify(__out, __rep));\n"
    )
    proc = subprocess.run(["node"], input=code, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr[-3000:]
    return json.loads(proc.stdout, object_hook=None)


def _fix_inf(v):
    if v == "__inf__":
        return math.inf
    if v == "__-inf__":
        return -math.inf
    if isinstance(v, list):
        return [_fix_inf(x) for x in v]
    if isinstance(v, dict):
        return {k: _fix_inf(x) for k, x in v.items()}
    return v


def _ang(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def _close(py, js, tol=KERNEL_TOL, path="", angle_keys=()):
    """Recursive comparison: numbers within tol (angular wrap for angle_keys), all else equal."""
    js = _fix_inf(js)
    if isinstance(py, tuple):
        py = list(py)
    if isinstance(py, dict):
        assert isinstance(js, dict), path
        assert set(py) == set(js), f"{path}: keys {sorted(set(py) ^ set(js))}"
        for k in py:
            _close(py[k], js[k], tol, f"{path}.{k}", angle_keys)
    elif isinstance(py, list):
        assert isinstance(js, list) and len(py) == len(js), f"{path}: len {len(py)} vs {len(js) if isinstance(js, list) else js}"
        for i, (a, b) in enumerate(zip(py, js)):
            _close(a, b, tol, f"{path}[{i}]", angle_keys)
    elif isinstance(py, bool) or py is None or isinstance(py, str):
        assert py == js, f"{path}: {py!r} vs {js!r}"
    elif isinstance(py, (int, float)):
        assert isinstance(js, (int, float)) and not isinstance(js, bool), f"{path}: {js!r}"
        if math.isinf(py):
            assert py == js, path
        elif path.split(".")[-1] in angle_keys:
            assert _ang(py, js) < tol, f"{path}: {py} vs {js}"
        else:
            assert abs(py - js) < tol, f"{path}: {py} vs {js}"
    else:
        raise AssertionError(f"{path}: unhandled type {type(py)}")


STAR_NAMES = [s.name for s in _STAR_ROWS]
EPOCHS = {
    "almagest_137": ALMAGEST_EPOCH_JD,
    "bc500": julday(-500, 3, 21, 12.0, calendar="julian"),
    "ad1500": julday(1500, 6, 1, 0.0, calendar="julian"),
    "j2000": 2451545.0,
    "ad2100": julday(2100, 1, 1, 0.0, calendar="gregorian"),
}


# ---------------------------------------------------------------------------
# Deterministic kernels
# ---------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_star_table_matches_python_exactly():
    js = _run_js("return {stars: PHASIS_STARS_JS, alias: [getStarJS('Pleiades').name, getStarJS(' dog star ').name, "
                 "getStarJS('Cor Leonis').name, getStarJS('basiliscus').name, getStarJS('SPICA').name], "
                 "epoch: ALMAGEST_EPOCH_JD_JS};")
    assert len(js["stars"]) == 30
    assert sum(1 for s in js["stars"] if s["almagest_lon"] is not None) == 29
    assert js["epoch"] == ALMAGEST_EPOCH_JD
    for s, j in zip(_STAR_ROWS, js["stars"]):
        for k in ("name", "designation", "ra", "dec", "mag", "pm_ra", "pm_dec", "almagest_lon", "almagest_lat",
                  "almagest_mag", "almagest_verified", "tetrabiblos_group", "note"):
            assert getattr(s, k) == j[k], (s.name, k)
        assert list(s.temperament) == j["temperament"]
    assert js["alias"] == [get_star("Pleiades").name, get_star(" dog star ").name, get_star("Cor Leonis").name,
                           get_star("basiliscus").name, get_star("SPICA").name]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_obliquity_and_precession_all_stars_all_epochs():
    years = [-1000.0, 137.0, 1252.0, 1530.0, 2000.0, 2500.0]
    js = _run_js(f"""
      const names = {json.dumps(STAR_NAMES)}, epochs = {json.dumps(EPOCHS)}, years = {json.dumps(years)};
      const out = {{obl: years.map(meanObliquityJS), pos: {{}}, nopm: {{}}, lonyr: {{}}, eq: {{}}}};
      for (const [k, jd] of Object.entries(epochs)) {{
        out.pos[k] = names.map(n => precessStarToJdJS(n, jd));
        out.nopm[k] = names.map(n => precessStarToJdJS(n, jd, false));
        out.eq[k] = precessEquatorialFromJ2000JS(101.287, -16.716, jd);
      }}
      for (const y of years) out.lonyr[y] = names.map(n => starLonAtYearJS(n, y));
      return out;""")
    for y, v in zip(years, js["obl"]):
        assert abs(mean_obliquity(y) - v) < 1e-12
    ang = ("ra", "lon")
    for k, jd in EPOCHS.items():
        for n, jp, jn in zip(STAR_NAMES, js["pos"][k], js["nopm"][k]):
            p = precess_star_to_jd(n, jd)
            _close(p.__dict__, jp, angle_keys=ang, path=f"{k}.{n}")
            q = precess_star_to_jd(n, jd, apply_proper_motion=False)
            _close(q.__dict__, jn, angle_keys=ang, path=f"{k}.{n}.nopm")
        ra, dec = precess_equatorial_from_j2000(101.287, -16.716, jd)
        assert _ang(ra, js["eq"][k][0]) < KERNEL_TOL and abs(dec - js["eq"][k][1]) < KERNEL_TOL
    for y in years:
        for n, v in zip(STAR_NAMES, js["lonyr"][str(int(y)) if float(y).is_integer() else str(y)]):
            assert _ang(star_lon_at_year(n, y), v) < KERNEL_TOL


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_gaurico_and_almagest_offset_audit():
    years = [1530.0, 1252.0, 137.0]
    js = _run_js(f"""
      const names = {json.dumps(STAR_NAMES)}, years = {json.dumps(years)};
      return {{g: years.map(y => names.map(n => gauricoStarPrecessionJS(n, y))), gd: gauricoStarPrecessionJS('Regulus'),
               audit: almagestOffsetAuditJS()}};""")
    ang = ("modern_lon", "ptolemaic_rate_lon", "alfonsine_frozen_lon", "alfonsine_mean_lon", "modern_lon_ad137")
    for y, row in zip(years, js["g"]):
        for n, j in zip(STAR_NAMES, row):
            _close(gaurico_precession_1530(n, y), j, angle_keys=ang, path=f"gaurico.{n}.{y}")
    _close(gaurico_precession_1530("Regulus"), js["gd"], angle_keys=ang)
    audit = almagest_offset_audit()
    assert len(audit) == 29
    _close(audit, js["audit"], angle_keys=ang, path="audit")


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_semi_arc_angle_ramcs_arcus_visionis():
    cases = [(-16.7, 31.2, 0.0), (45.9, 51.5, 0.0), (-52.7, 45.0, 0.0), (80.0, 60.0, -0.5667), (12.0, 0.0, -0.8333),
             (-29.6, 41.9, 0.0), (89.0, 52.0, 0.0)]
    js = _run_js(f"""
      const cases = {json.dumps(cases)};
      return {{sa: cases.map(c => semiArcDegJS(...c)), ar: cases.map(c => angleRamcsJS(123.4, c[0], c[1], c[2])),
               av: [{json.dumps(STAR_NAMES)}.map(n => arcusVisionisJS(n)),
                    ['Saturn','Jupiter','Mars','Venus','Mercury'].map(p => arcusVisionisJS(p)),
                    arcusVisionisJS('Sirius', 9.5), arcusVisionisJS('Mars', 7)]}};""")
    for c, v, r in zip(cases, js["sa"], js["ar"]):
        py = semi_arc_deg(*c)
        assert (py is None and v is None) or abs(py - v) < 1e-9
        _close(angle_ramcs(123.4, c[0], c[1], c[2]), r, tol=1e-9,
               angle_keys=("rising", "culminating", "setting", "anti-culminating"))
    assert js["av"][0] == [arcus_visionis(n) for n in STAR_NAMES]
    assert js["av"][1] == [arcus_visionis(p) for p in ("Saturn", "Jupiter", "Mars", "Venus", "Mercury")]
    assert js["av"][2] == arcus_visionis("Sirius", override=9.5)
    assert js["av"][3] == arcus_visionis("Mars", override=7)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_goal_year_periods_and_residuals():
    js = _run_js("const o = {}; for (const b of Object.keys(GOAL_YEAR_PERIODS_JS)) o[b] = "
                 "{periods: GOAL_YEAR_PERIODS_JS[b], spans: GOAL_YEAR_PERIODS_JS[b].map(goalYearSpanDaysJS), res: goalYearResidualsJS(b)}; return o;")
    assert set(js) == set(GOAL_YEAR_PERIODS)
    for body, gps in GOAL_YEAR_PERIODS.items():
        for gp, jp, span, res in zip(gps, js[body]["periods"], js[body]["spans"], js[body]["res"]):
            assert (gp.body, gp.years, gp.synodic_periods, gp.sidereal_revolutions, gp.note) == (
                jp["body"], jp["years"], jp["synodic_periods"], jp["sidereal_revolutions"], jp["note"])
            assert span == goal_year_span_days(gp)
            assert res["span_days"] == span
            assert abs(res["synodic_residual_cycles"] - (span / MEAN_SYNODIC_DAYS[body] - gp.synodic_periods)) < 1e-12
            assert abs(res["sidereal_residual_cycles"] - (span / MEAN_SIDEREAL_DAYS[body] - gp.sidereal_revolutions)) < 1e-12


def _close_parans(py, js):
    """Same records; order equal up to ties (culminating/anti-culminating pairs share an orb to the ulp)."""
    assert len(py) == len(js)
    for a, b in zip(py, js):
        assert abs(a["orb_deg"] - b["orb_deg"]) < KERNEL_TOL
    key = lambda r: (r["star"], r["planet"], r["star_angle"], r["planet_angle"])
    _close(sorted(py, key=key), sorted(js, key=key), angle_keys=("ramc_star", "ramc_planet", "ramc"))


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("jd,lat,eps,orb", [
    (julday(1500, 3, 12, 6.0, calendar="julian"), 45.47, None, 1.0),
    (ALMAGEST_EPOCH_JD, 31.2, 23.8556, 1.5),
    (2451545.0, 51.5, None, 2.0),
])
def test_star_parans_with_python_planets(jd, lat, eps, orb):
    planets = {p: {"lon": planet_state(jd, p).lon, "lat": planet_state(jd, p).lat}
               for p in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")}
    py = compute_star_parans(jd, lat, obliquity_deg=eps, orb_deg=orb)
    js = _run_js(f"return computeStarParansFromPlanetsJS({jd!r}, {lat!r}, {json.dumps(eps)}, {orb!r}, {json.dumps(planets)});")
    assert len(py) > 0
    _close_parans(py, js)
    sub = compute_star_parans(jd, lat, obliquity_deg=eps, orb_deg=orb, stars=["Sirius", "Regulus"])
    js2 = _run_js(f"return computeStarParansFromPlanetsJS({jd!r}, {lat!r}, {json.dumps(eps)}, {orb!r}, {json.dumps(planets)}, ['Sirius','Regulus']);")
    _close_parans(sub, js2)


PH_CASES = {
    "milan_1500": (julday(1500, 3, 12, 9.5, calendar="julian"), 45.4642, 9.19),
    "milan_1500_night": (julday(1500, 3, 12, 22.25, calendar="julian"), 45.4642, 9.19),
    "london_1650": (julday(1650, 6, 21, 14.0, calendar="gregorian"), 51.5074, -0.1278),
    "london_1650_predawn": (julday(1650, 12, 3, 5.0, calendar="gregorian"), 51.5074, -0.1278),
    "alexandria_137": (julday(137, 7, 20, 3.0, calendar="julian"), 31.2, 29.9),
}
_PH_MAP = {
    "jd_ut": "jdUt", "is_day": "isDay", "seasonal_hour": "seasonalHour", "hour_of_planetary_day": "hourOfPlanetaryDay",
    "hour_fraction": "hourFraction", "seasonal_hours_elapsed": "seasonalHoursElapsed",
    "hour_length_minutes": "hourLengthMinutes", "day_hour_length_minutes": "dayHourLengthMinutes",
    "night_hour_length_minutes": "nightHourLengthMinutes", "sunrise_jd": "sunriseJd", "sunset_jd": "sunsetJd",
    "next_sunrise_jd": "nextSunriseJd", "planetary_day_ruler": "planetaryDayRuler",
    "planetary_day_name": "planetaryDayName", "civil_weekday": "civilWeekday", "hour_ruler": "hourRuler",
    "hour_start_jd": "hourStartJd", "hour_end_jd": "hourEndJd",
}
_TBL_MAP = {"hour": "hour", "is_day": "isDay", "seasonal_hour": "seasonalHour", "ruler": "ruler",
            "start_jd": "startJd", "end_jd": "endJd"}


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("case", list(PH_CASES))
def test_planetary_hour_from_python_crossings(case):
    jd, lat, lon = PH_CASES[case]
    ph = planetary_hours_at(jd, lat, lon)
    tbl = planetary_hour_table(jd, lat, lon)
    js = _run_js(f"return [planetaryHourFromCrossingsJS({jd!r}, {ph.sunrise_jd!r}, {ph.sunset_jd!r}, {ph.next_sunrise_jd!r}, {lon!r}),"
                 f" planetaryHourTableFromCrossingsJS({jd!r}, {ph.sunrise_jd!r}, {ph.sunset_jd!r}, {ph.next_sunrise_jd!r}, {lon!r})];")
    _close({_PH_MAP[k]: v for k, v in ph.as_dict().items()}, js[0], tol=1e-9)
    _close([{_TBL_MAP[k]: v for k, v in r.items()} for r in tbl], js[1], tol=1e-9)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_moon_aspects_from_python_longitudes():
    jds = [julday(1500, m, 5, 10.0, calendar="julian") for m in range(1, 13)] + [2451545.0 + 7.3 * k for k in range(12)]
    payload = []
    for jd in jds:
        payload.append({"moon": planet_state(jd, "Moon").lon,
                        "lons": {p: planet_state(jd, p).lon for p in ("Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")}})
    js = _run_js(f"return {json.dumps(payload)}.map(c => [moonAspectsFromLonsJS(c.moon, c.lons), moonAspectsFromLonsJS(c.moon, c.lons, 9)]);")
    n = 0
    for jd, (a6, a9) in zip(jds, js):
        _close(moon_aspects(jd), a6, tol=1e-9)
        _close(moon_aspects(jd, 9.0), a9, tol=1e-9)
        n += len(a6)
    assert n > 0


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_courts_calendar_helpers():
    cases = [(1500, 3, 12, 9.5, 9.19, "historical"), (1650, 6, 21, 14.0, -0.1278, "historical"),
             (137, 7, 20, 3.0, 29.9, "julian"), (1600, 1, 1, 0.0, 12.5, "gregorian"), (-746, 2, 26, 10.0, 31.0, "julian")]
    js = _run_js(f"""
      const cases = {json.dumps(cases)};
      const jds = cases.map(c => jdFromLocalMeanTimeJS(...c));
      return {{jds, wd: jds.map(j => weekdayIndexJS(j)), civ: jds.map((j, i) => civilWeekdayJS(j, cases[i][4])),
               consts: [WEEKDAYS_JS, DAY_RULERS_JS, CHALDEAN_ORDER_JS, CRISIS_STATIONS_JS]}};""")
    for c, jd, wd, civ in zip(cases, js["jds"], js["wd"], js["civ"]):
        py = jd_from_local_mean_time(*c[:5], calendar=c[5])
        assert abs(py - jd) < 1e-9
        assert weekday_index(py) == wd
        assert civil_weekday(py, c[4]) == civ
    assert js["consts"][0] == list(WEEKDAYS) and js["consts"][1] == list(DAY_RULERS) and js["consts"][2] == list(CHALDEAN_ORDER)
    assert js["consts"][3] == [list(s) for s in CRISIS_STATIONS]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_cosmology_all():
    parallaxes = [0.0, 1.0, 15.0, 53.6, 60.0, 100.0, 2.9, 0.18, 0.17]
    dists = [10.0, 40.0, 64.1667, 100.0, 1100.0, 1200.0, 5000.0, 19000.0, 21000.0]
    js = _run_js(f"""
      const px = {json.dumps(parallaxes)}, ds = {json.dumps(dists)};
      return {{models: COSMOLOGICAL_MODELS_JS, contig: ptolemaicSphereContiguityJS(),
               tych: [tychonicGeocentricRangeAuJS('Mars'), tychonicGeocentricRangeAuJS('Venus'), tychonicGeocentricRangeAuJS('Mars', 1.5237)],
               mars: [marsSunOrbitIntersectionJS(), marsSunOrbitIntersectionJS(2.5), marsSunOrbitIntersectionJS(0.5, 1.0)],
               cmp: compareCosmologicalDistancesJS(),
               dist: px.map(distanceFromParallaxReJS), shell: ds.map(ptolemaicShellAtJS),
               comet: px.flatMap(p => [cometParallaxSphereTestJS(p), cometParallaxSphereTestJS(p, false)]),
               bound: [annualStellarParallaxBoundJS(), annualStellarParallaxBoundJS(0.5), annualStellarParallaxBoundJS(1.0, 23455)]}};""")
    _close(COSMOLOGICAL_MODELS, js["models"], tol=1e-12)
    _close(ptolemaic_sphere_contiguity(), js["contig"], tol=1e-12)
    _close([tychonic_geocentric_range_au("Mars"), tychonic_geocentric_range_au("Venus"), tychonic_geocentric_range_au("Mars", 1.5237)],
           js["tych"], tol=1e-12)
    _close([mars_sun_orbit_intersection(), mars_sun_orbit_intersection(2.5), mars_sun_orbit_intersection(0.5, 1.0)], js["mars"], tol=1e-12)
    _close(compare_cosmological_distances(), js["cmp"], tol=1e-9)
    _close([distance_from_parallax_re(p) for p in parallaxes], js["dist"], tol=1e-9)
    assert js["shell"] == [ptolemaic_shell_at(d) for d in dists]
    _close([r for p in parallaxes for r in (comet_parallax_sphere_test(p), comet_parallax_sphere_test(p, False))], js["comet"], tol=1e-9)
    _close([annual_stellar_parallax_bound(), annual_stellar_parallax_bound(0.5), annual_stellar_parallax_bound(1.0, 23455)],
           js["bound"], tol=1e-6)


# ---------------------------------------------------------------------------
# Offline ephemeris tolerances vs Swiss Ephemeris
# ---------------------------------------------------------------------------

EPH_YEARS = {137: "julian", 1500: "julian", 1650: "gregorian", 2000: "gregorian"}


def _eph_jds():
    out = []
    for y, cal in EPH_YEARS.items():
        for m in range(1, 13):
            out.append((y, julday(y, m, 1 + 2 * m, (7.3 * m) % 24, calendar=cal)))
    return out


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_sun_and_moon_longitudes_within_tolerance():
    jds = _eph_jds()
    js = _run_js(f"return {json.dumps([j for _, j in jds])}.map(j => [sunApparentJS(j).lon, moonApparentJS(j).lon, moonApparentJS(j).lat, moonApparentJS(j).speed]);")
    worst: dict[int, list[float]] = {}
    for (y, jd), (slon, mlon, mlat, msp) in zip(jds, js):
        s, m = planet_state(jd, "Sun"), planet_state(jd, "Moon")
        w = worst.setdefault(y, [0.0, 0.0, 0.0, 0.0])
        w[0] = max(w[0], _ang(slon, s.lon))
        w[1] = max(w[1], _ang(mlon, m.lon))
        w[2] = max(w[2], abs(mlat - m.lat))
        w[3] = max(w[3], abs(msp - m.speed))
    print("worst |dSun|, |dMoon lon|, |dMoon lat|, |dMoon speed| by year:", worst)
    for y, (ds, dm, db, dv) in worst.items():
        assert ds < 0.01, (y, ds)
        assert dm < 0.05, (y, dm)
        assert db < 0.05, (y, db)
        assert dv < 0.01, (y, dv)


SUNRISE_SITES = {
    "milan_1500": (julday(1500, 3, 12, 0.0, calendar="julian"), 45.4642, 9.19),
    "london_1650": (julday(1650, 6, 21, 0.0, calendar="gregorian"), 51.5074, -0.1278),
    "london_1650_winter": (julday(1650, 12, 3, 0.0, calendar="gregorian"), 51.5074, -0.1278),
    "alexandria_137": (julday(137, 7, 20, 0.0, calendar="julian"), 31.2, 29.9),
    "london_2000": (julday(2000, 9, 23, 0.0, calendar="gregorian"), 51.5074, -0.1278),
}


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("site", list(SUNRISE_SITES))
def test_sunrise_sunset_within_two_minutes(site):
    jd0, lat, lon = SUNRISE_SITES[site]
    py = sun_horizon_crossings(jd0, jd0 + 2.0, lat, lon)
    js = _run_js(f"return sunHorizonCrossingsJS({jd0!r}, {jd0 + 2.0!r}, {lat!r}, {lon!r});")
    assert [k for _, k in py] == [k for _, k in js]
    worst = max(abs(a - b[0]) * 1440.0 for (a, _), b in zip(py, js))
    print(f"{site}: worst sunrise/sunset error {worst:.3f} min")
    assert worst < 2.0


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("case", list(PH_CASES))
def test_planetary_hour_ruler_identical(case):
    jd, lat, lon = PH_CASES[case]
    ph = planetary_hours_at(jd, lat, lon)
    tbl = planetary_hour_table(jd, lat, lon)
    js = _run_js(f"return [planetaryHoursAtJS({jd!r}, {lat!r}, {lon!r}), planetaryHourTableJS({jd!r}, {lat!r}, {lon!r})];")
    jh, jt = js
    assert jh["hourRuler"] == ph.hour_ruler
    assert jh["planetaryDayRuler"] == ph.planetary_day_ruler
    assert jh["seasonalHour"] == ph.seasonal_hour and jh["isDay"] == ph.is_day
    assert jh["civilWeekday"] == ph.civil_weekday
    assert abs(jh["sunriseJd"] - ph.sunrise_jd) * 1440 < 2.0
    assert abs(jh["sunsetJd"] - ph.sunset_jd) * 1440 < 2.0
    assert [r["ruler"] for r in jt] == [r["ruler"] for r in tbl]
    assert max(abs(a["start_jd"] - b["startJd"]) for a, b in zip(tbl, jt)) * 1440 < 2.0


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_planetary_hour_milan_1500_and_london_1650_named():
    for jd, lat, lon in (PH_CASES["milan_1500"], PH_CASES["london_1650"]):
        ph = planetary_hours_at(jd, lat, lon)
        js = _run_js(f"return planetaryHoursAtJS({jd!r}, {lat!r}, {lon!r}).hourRuler;")
        assert js == ph.hour_ruler


HELIACAL_CASES = [
    ("Sirius", 137, 31.2, 29.9),      # Alexandria, Ptolemy's epoch
    ("Sirius", -1000, 29.85, 31.25),  # Memphis, Sothic rising
    ("Regulus", 1500, 45.4642, 9.19),  # Milan
    ("Spica", 137, 31.2, 29.9),
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("star,year,lat,lon", HELIACAL_CASES)
def test_heliacal_events_within_two_days(star, year, lat, lon):
    py = find_heliacal_events_in_year(star, year, lat, lon)
    js = _run_js(f"return findHeliacalEventsInYearJS({star!r}, {year}, {lat!r}, {lon!r});")
    assert js["target"] == py["target"] and js["arcus_visionis_deg"] == py["arcus_visionis_deg"]
    assert js["circumpolar_or_hidden"] == py["circumpolar_or_hidden"]
    py_by = {}
    for e in py["events"]:
        py_by.setdefault(e["phase"], []).append(e)
    js_by = {}
    for e in js["events"]:
        js_by.setdefault(e["phase"], []).append(e)
    assert set(py_by) == set(js_by)
    worst = 0.0
    for ph in py_by:
        assert len(py_by[ph]) == len(js_by[ph]), ph
        for a, b in zip(py_by[ph], js_by[ph]):
            worst = max(worst, abs(a["jd_event"] - b["jd_event"]))
    print(f"{star} {year}: worst heliacal event offset {worst:.4f} d")
    assert worst <= 2.0 + 0.01
    if star == "Sirius":
        hr_py = [e for e in py["events"] if e["phase"] == "heliacal_rising"][0]
        hr_js = [e for e in js["events"] if e["phase"] == "heliacal_rising"][0]
        assert abs(hr_py["jd_event"] - hr_js["jd_event"]) <= 2.01
        if hr_py["date"] == hr_js["date"]:
            assert abs(hr_py["ut_hour"] - hr_js["ut_hour"]) < 0.1


DECUMB_CASES = [
    (julday(1500, 3, 12, 9.5, calendar="julian"), 45.4642, 9.19),
    (julday(1650, 6, 21, 14.0, calendar="gregorian"), 51.5074, -0.1278),
    (julday(137, 7, 20, 3.0, calendar="julian"), 31.2, 29.9),
    (julday(2000, 1, 1, 12.0, calendar="gregorian"), 51.5074, -0.1278),
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("jd,lat,lon", DECUMB_CASES)
def test_decumbiture_station_times(jd, lat, lon):
    py = compute_decumbiture_crises(jd, lat, lon)
    js = _run_js(f"return computeDecumbitureCrisesJS({jd!r}, {lat!r}, {lon!r});")
    assert abs(js["moon_lon_onset"] - py["moon_lon_onset"]) < 0.05
    assert len(js["stations"]) == len(py["stations"]) == 8
    worst = 0.0
    for a, b in zip(py["stations"], js["stations"]):
        assert (a["arc_deg"], a["kind"], a["label"]) == (b["arc_deg"], b["kind"], b["label"])
        worst = max(worst, abs(a["jd_ut"] - b["jd_ut"]))
        # Sun aspects only are computed in JS; they must agree with Python's Sun aspects (borderline orbs excepted).
        sun_py = [x["aspect"] for x in a["aspects"] if x["planet"] == "Sun" and abs(x["orb_deg"] - 6.0) > 0.05]
        sun_js = [x["aspect"] for x in b["aspects"] if x["planet"] == "Sun" and abs(x["orb_deg"] - 6.0) > 0.05]
        assert sun_py == sun_js
    print(f"decumbiture jd={jd}: worst station-time error {worst:.5f} d")
    assert worst < 0.05
    if py["planetary_hour_onset"] is not None:
        assert js["planetary_hour_onset"]["hourRuler"] == py["planetary_hour_onset"]["hour_ruler"]
    assert js["date_onset_local"] == py["date_onset_local"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_decumbiture_with_caller_planets_matches_python_tally():
    jd, lat, lon = DECUMB_CASES[0]
    py = compute_decumbiture_crises(jd, lat, lon)
    # Freeze the outer planets at onset; compare only Saturn/Jupiter (slow) contacts.
    lons = {p: planet_state(jd, p).lon for p in ("Saturn",)}
    js = _run_js(f"return computeDecumbitureCrisesJS({jd!r}, {lat!r}, {lon!r}, 6, {json.dumps(lons)});")
    for a, b in zip(py["stations"], js["stations"]):
        sp = sorted(x["aspect"] + x["planet"] for x in a["aspects"] if x["planet"] in lons and abs(x["orb_deg"] - 6.0) > 1.5)
        sj = sorted(x["aspect"] + x["planet"] for x in b["aspects"] if x["planet"] in lons and abs(x["orb_deg"] - 6.0) > 1.5)
        assert sp == sj, (a["arc_deg"], sp, sj)


# ---------------------------------------------------------------------------
# v1.1 Table Forensics Lab: multi-script parser, LNEC/Zigzag, SVG, LaTeX, DISHAS JSON
# ---------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_multiscript_table_parser_greek_abjad_sexagesimal_decimal():
    js = _run_js(r"""
      const vals = {
        sexag: parseManuscriptValueJS("23;51,20"),
        negSexag: parseManuscriptValueJS("-2;00,30"),
        multiInt: parseManuscriptValueJS("1,15;30"),
        dms: parseManuscriptValueJS("23°51′20″"),
        dec: parseManuscriptValueJS("14.75"),
        greekSexag: parseManuscriptValueJS("κγ;να,κ"),
        greekInt: parseManuscriptValueJS("λʹ"),
        greekZero: parseManuscriptValueJS("ο̄;νε"),
        greekSeventy: parseManuscriptValueJS("οʹ"),
        abjadSexag: parseManuscriptValueJS("كج;نا,ك"),
        abjadInt: parseManuscriptValueJS("ل"),
        abjadZero: parseManuscriptValueJS("٠;نه"),
      };
      const mixed = parseForensicsTableJS([
        "# mixed scripts",
        "ϛʹ, β;κε,κβ",
        "يب, د;مط,كه",
        "18 = 7;10,46",
        "24, 9.468056",
      ].join("\n"));
      return { vals, mixed };
    """)
    v = js["vals"]
    eps = 23.0 + 51.0 / 60.0 + 20.0 / 3600.0
    assert abs(v["sexag"] - eps) < 1e-12
    assert abs(v["negSexag"] - (-2.0 - 30.0 / 3600.0)) < 1e-12
    assert abs(v["multiInt"] - 75.5) < 1e-12
    assert abs(v["dms"] - eps) < 1e-12
    assert abs(v["dec"] - 14.75) < 1e-12
    assert abs(v["greekSexag"] - eps) < 1e-12
    assert abs(v["greekInt"] - 30.0) < 1e-12
    assert abs(v["greekZero"] - 55.0 / 60.0) < 1e-12
    assert abs(v["greekSeventy"] - 70.0) < 1e-12
    assert abs(v["abjadSexag"] - eps) < 1e-12
    assert abs(v["abjadInt"] - 30.0) < 1e-12
    assert abs(v["abjadZero"] - 55.0 / 60.0) < 1e-12
    assert len(js["mixed"]) == 4
    assert [round(r[0]) for r in js["mixed"]] == [6, 12, 18, 24]
    assert abs(js["mixed"][0][1] - (2 + 25 / 60 + 22 / 3600)) < 1e-9
    assert abs(js["mixed"][1][1] - (4 + 49 / 60 + 25 / 3600)) < 1e-9


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_table_forensics_almagest_zigzag_and_paradosis_presets():
    js = _run_js(r"""
      const out = {};
      for (const [k, p] of Object.entries(FORENSICS_PRESETS_JS)) {
        const entries = parseForensicsTableJS(p.text);
        const repAuto = analyzeTableForensicsJS(entries, { mode: "auto", title: p.label });
        const repExp = analyzeTableForensicsJS(entries, { mode: p.mode, title: p.label });
        out[k] = { autoMode: repAuto.mode, rep: repExp };
      }
      return out;
    """)
    alm = js["almagest_declination"]
    assert alm["autoMode"] == "declination"
    assert abs(alm["rep"]["fittedParams"]["obliquity_deg"] - (23 + 51 / 60 + 20 / 3600)) < 0.5 / 60.0
    assert alm["rep"]["outlierCount"] == 2
    assert [o["argument"] for o in alm["rep"]["outliers"]] == [30, 66]

    zig = js["babylonian_zigzag"]
    assert zig["autoMode"] == "zigzag"
    fp = zig["rep"]["fittedParams"]
    assert abs(fp["m"] - (11 + 5 / 60 + 5 / 3600)) < 1e-9
    assert abs(fp["M"] - (15 + 16 / 60 + 5 / 3600)) < 1e-9
    assert abs(fp["d"] - 0.6) < 1e-9
    assert abs(fp["period"] - (251.0 / 18.0)) < 1e-9
    assert zig["rep"]["outlierCount"] == 1
    assert [o["argument"] for o in zig["rep"]["outliers"]] == [8]

    par = js["paradosis_equation"]
    assert par["autoMode"] == "equation"
    pfp = par["rep"]["fittedParams"]
    assert abs(pfp["displacement_deg"] - (2 + 1 / 60)) < 1e-3
    assert abs(pfp["max_eq_deg"] - (2 + 0.5 / 60)) < 1e-2
    assert par["rep"]["outlierCount"] == 1
    assert [o["argument"] for o in par["rep"]["outliers"]] == [140]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_table_residuals_svg_zero_overlap_and_dark_mode_css():
    css = CSS_PATH.read_text(encoding="utf-8")
    assert "svg.sidera-resid" in css and ".sidera-resid .r-out-ring" in css
    js = _run_js(r"""
      const out = {};
      for (const [k, p] of Object.entries(FORENSICS_PRESETS_JS)) {
        const rep = analyzeTableForensicsJS(parseForensicsTableJS(p.text), { mode: p.mode, title: p.label });
        const svg = renderTableResidualsSvg(rep, { title: p.label });
        const texts = [...svg.matchAll(/<text class="([^"]+)" x="([-0-9.]+)" y="([-0-9.]+)"[^>]*>([^<]*)<\/text>/g)]
          .map(m => ({ cls: m[1], x: Number(m[2]), y: Number(m[3]), txt: m[4] }));
        out[k] = {
          svg, texts,
          rings: (svg.match(/class="r-out-ring"/g) || []).length,
          outLabels: (svg.match(/class="r-out-lbl"/g) || []).length,
          outliers: rep.outlierCount,
        };
      }
      return out;
    """)
    for k, r in js.items():
        svg = r["svg"]
        assert svg.startswith('<svg class="sidera-resid"') and svg.endswith("</svg>"), k
        assert "NaN" not in svg and "undefined" not in svg and not re.search(r"https?://", svg), k
        assert r["outLabels"] == r["outliers"], (k, r["outLabels"], r["outliers"])
        assert r["rings"] >= r["outliers"], (k, r["rings"], r["outliers"])
        # Zero text label collisions (any two text labels within 10 px vertically must be >= 28 px apart horizontally)
        ts = r["texts"]
        for i in range(len(ts)):
            for j in range(i + 1, len(ts)):
                dy = abs(ts[i]["y"] - ts[j]["y"])
                dx = abs(ts[i]["x"] - ts[j]["x"])
                assert not (dy < 10.0 and dx < 28.0), (k, ts[i], ts[j])


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_table_forensics_balanced_latex_and_dishas_json_roundtrip():
    from sidera.io_formats import import_dishas_table_json, latex_is_balanced

    js = _run_js(r"""
      const out = {};
      for (const [k, p] of Object.entries(FORENSICS_PRESETS_JS)) {
        const rep = analyzeTableForensicsJS(parseForensicsTableJS(p.text), { mode: p.mode, title: p.label });
        out[k] = {
          latex: forensicsLatexJS(rep, { title: p.label }),
          dishas: exportDishasTableJsonJS(rep, { title: p.label, argName: p.argName, entryName: p.entryName }),
          n: rep.nEntries,
          outliers: rep.outlierCount,
        };
      }
      return out;
    """)
    for k, r in js.items():
        tex = r["latex"]
        assert "% Sidera v1.3.0" in tex, k
        assert "\\toprule" in tex and "\\midrule" in tex and "\\bottomrule" in tex, k
        assert "$\\dagger$" in tex, f"expected dagger marker in {k}"
        assert latex_is_balanced(tex), f"unbalanced LaTeX in {k}:\n{tex}"
        parsed = import_dishas_table_json(r["dishas"])
        assert len(parsed["entries"]) == r["n"], k
        assert parsed["metadata"]["outlier_count"] == r["outliers"], k
        assert parsed["metadata"]["generator"] == "Sidera v1.3.0", k


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_table_forensics_ui_handler_xss_and_bad_input():
    html, pure_js = _load_pure_js()
    ids = ["zij-for-input", "zij-for-mode", "zij-for-quantum", "zij-for-thresh", "zij-for-out"]
    for cid in ids:
        assert f'id="{cid}"' in html, f"missing control {cid}"
    harness = (
        pure_js
        + _mock_dom_prefix(ids)
        + """
        const E = id => __els[id];
        const good = {}, bad = {};
        for (const k of Object.keys(FORENSICS_PRESETS_JS)) {
          loadForensicsPreset(k);
          good[k] = { html: E("zij-for-out").innerHTML, latex: LAST_FORENSICS_LATEX, dishas: LAST_FORENSICS_DISHAS };
        }
        const payload = '<img src=x onerror="alert(1)">';
        E("zij-for-input").value = payload + "\\n1, 2\\n3, 4";
        runZijForensics(); bad.xss = E("zij-for-out").innerHTML;
        E("zij-for-input").value = "1, 2";
        runZijForensics(); bad.short = E("zij-for-out").innerHTML;
        E("zij-for-input").value = FORENSICS_PRESETS_JS.almagest_declination.text;
        E("zij-for-thresh").value = "-5";
        runZijForensics(); bad.thresh = E("zij-for-out").innerHTML;
        console.log(JSON.stringify({ good, bad }));
        """
    )
    res = _run_node_json(harness)
    for k, g in res["good"].items():
        h = g["html"]
        assert "svg class=\"sidera-resid\"" in h, k
        assert "data-copy-footnote" in h and "data-copy-latex" in h and "data-copy-dishas" in h, k
        assert "Copy DISHAS JSON" in h and "row-outlier" in h, k
        assert "NaN" not in h and "undefined" not in h and not re.search(r"https?://", h), k
        assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", h, re.I), k
        assert "$\\dagger$" in g["latex"] and '"sidera-dishas-table"' in g["dishas"], k
    for k, h in res["bad"].items():
        assert "Error:" in h and "<img" not in h and "data-copy-dishas" not in h, (k, h[:200])
    assert "&lt;img" in res["bad"]["xss"]


# ---------------------------------------------------------------------------
# v1.1 De Sphaera, Noteworthy Cities & Babylonian ZODIAC parity (< 1e-6) + Tab 11 UI
# ---------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_sphaera_daylight_climes_and_39_parallels_parity():
    from sidera.sphaera import (
        classify_clime,
        compute_sacrobosco_climes,
        latitude_from_max_daylight,
        max_daylight_hours,
        min_daylight_hours,
        ptolemy_almagest_parallels,
    )

    lats = [-35.0, 0.0, 12.0, 16.45, 23.85, 31.0, 36.0, 41.67, 48.53, 51.9, 66.15, 75.0, 90.0]
    hrs = [12.0, 13.0, 13.5, 14.0, 14.5, 15.0, 16.0, 18.0, 20.0, 24.0]
    js = _run_js(f"""
      const lats = {json.dumps(lats)}, hrs = {json.dumps(hrs)};
      return {{
        maxH: lats.map(l => maxDaylightHoursJS(l)),
        minH: lats.map(l => minDaylightHoursJS(l)),
        invLat: hrs.map(h => latFromMaxDaylightJS(h)),
        climes: computeSacroboscoClimesJS(),
        cls: lats.map(l => classifyClimeJS(l)),
        pars: ptolemyAlmagestParallelsJS(),
      }};
    """)
    for l, mh, minh, cl in zip(lats, js["maxH"], js["minH"], js["cls"]):
        assert abs(mh - max_daylight_hours(l)) < KERNEL_TOL
        assert abs(minh - min_daylight_hours(l)) < KERNEL_TOL
        py_c = classify_clime(l)
        assert cl["zone"] == py_c.zone and cl["clime_number"] == py_c.clime_number and cl["clime_name"] == py_c.clime_name
        assert abs(cl["max_daylight_hours"] - py_c.max_daylight_hours) < KERNEL_TOL
    for h, jl in zip(hrs, js["invLat"]):
        assert abs(jl - latitude_from_max_daylight(h)) < KERNEL_TOL
    py_climes = compute_sacrobosco_climes()
    assert len(js["climes"]) == len(py_climes) == 7
    for pc, jc in zip(py_climes, js["climes"]):
        _close(pc.__dict__, jc, tol=KERNEL_TOL, path=f"clime.{pc.roman}")
    py_pars = ptolemy_almagest_parallels()
    assert len(js["pars"]) == len(py_pars) == 39
    for pp, jp in zip(py_pars, js["pars"]):
        _close(pp.__dict__, jp, tol=KERNEL_TOL, path=f"parallel.{pp.index}")


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_sphaera_gnomon_shadows_and_analemma_parity():
    from sidera.sphaera import analemma_angles, gnomon_shadows, solstitial_equinoctial_shadows

    alt_cases = [(0.0, 12.0), (15.0, 12.0), (45.0, 12.0), (54.0, 60.0), (60.0, 7.0), (90.0, 60.0)]
    sol_lats = [0.0, 16.45, 23.855555555555554, 31.0, 36.0, 41.67, 70.0]
    ana_cases = [(-45.0, 23.5, 36.0), (0.0, 0.0, 31.0), (30.0, -15.0, 48.0), (60.0, 20.0, 51.9)]
    js = _run_js(f"""
      return {{
        gn: {json.dumps(alt_cases)}.map(([a, g]) => gnomonShadowsJS(a, g)),
        sol: {json.dumps(sol_lats)}.map(l => solstitialEquinoctialShadowsJS(l)),
        ana: {json.dumps(ana_cases)}.map(([h, d, l]) => analemmaAnglesJS(h, d, l)),
      }};
    """)
    for (a, g), jg in zip(alt_cases, js["gn"]):
        pg = gnomon_shadows(a, g)
        _close({"umbra_recta": pg.umbra_recta, "umbra_versa": pg.umbra_versa}, jg, tol=KERNEL_TOL)
    for l, js_s in zip(sol_lats, js["sol"]):
        _close(solstitial_equinoctial_shadows(l).__dict__, js_s, tol=KERNEL_TOL, path=f"sol.{l}")
    for (h, d, l), ja in zip(ana_cases, js["ana"]):
        pa = analemma_angles(h, d, l)
        for k in ("altitude_deg", "zenith_distance_deg", "azimuth_deg", "u_south", "u_east", "u_zenith",
                  "hectemoros_deg", "hectemoros_ray_arc_deg", "horarius_deg", "horarius_plane_deg",
                  "descensivus_deg", "descensivus_plane_deg", "ancient_descensivus_deg", "antiskios_deg",
                  "direction_cosine_sum", "tangent_product"):
            pv, jv = getattr(pa, k), ja[k]
            if pv is None:
                assert jv is None
            else:
                assert abs(pv - jv) < KERNEL_TOL, (k, pv, jv)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_noteworthy_cities_40_catalog_and_meridian_offsets_parity():
    from sidera.sphaera import NOTEWORTHY_CITIES, city_meridian_offset

    pairs = [
        ("Alexandria", "Babylon", "historical"),
        ("Alexandria", "Rome", "historical"),
        ("Toledo", "Venice", "historical"),
        ("Toledo", "Wittenberg", "historical"),
        ("Alexandria", "Toledo", "historical"),
        ("Alexandria", "Babylon", "modern"),
        ("Toledo", "Venice", "modern"),
    ]
    js = _run_js(f"""
      return {{
        cities: NOTEWORTHY_CITIES_JS,
        offsets: {json.dumps(pairs)}.map(([a, b, m]) => cityMeridianOffsetJS(a, b, m)),
      }};
    """)
    assert len(js["cities"]) == len(NOTEWORTHY_CITIES) == 40
    for pc, jc in zip(NOTEWORTHY_CITIES, js["cities"]):
        assert jc["name"] == pc.name and jc["tradition"] == pc.tradition and jc["prime_meridian"] == pc.prime_meridian
        assert jc["max_daylight_hm"] == pc.max_daylight_hm
        assert abs(jc["historical_lon_deg"] - pc.historical_lon_deg) < 1e-9
        assert abs(jc["historical_lat_deg"] - pc.historical_lat_deg) < 1e-9
        assert abs(jc["modern_lon_deg"] - pc.modern_lon_deg) < 1e-9
        assert abs(jc["modern_lat_deg"] - pc.modern_lat_deg) < 1e-9
    for (a, b, m), jo in zip(pairs, js["offsets"]):
        po = city_meridian_offset(a, b, mode=m)
        assert jo["time_offset_hms"] == po.time_offset_hms
        assert jo["same_prime_meridian"] == po.same_prime_meridian
        assert abs(jo["delta_lon_deg"] - po.delta_lon_deg) < KERNEL_TOL
        assert abs(jo["delta_hours"] - po.delta_hours) < KERNEL_TOL


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_ptolemaic_longitude_stretch_regression_parity():
    from sidera.sphaera import analyze_ptolemaic_longitude_stretch

    py = analyze_ptolemaic_longitude_stretch("Alexandria", include_india=False)
    js = _run_js("return analyzePtolemaicLongitudeStretchJS('Alexandria', false);")
    assert js["anchor"] == py.anchor and js["n_cities"] == py.n_cities == 18
    for k in ("slope", "intercept_deg", "anchored_slope", "r_squared", "rms_residual_deg"):
        assert abs(js[k] - getattr(py, k)) < KERNEL_TOL, (k, js[k], getattr(py, k))
    assert 1.38 < js["slope"] < 1.43 and js["r_squared"] > 0.99
    assert len(js["residuals"]) == len(py.residuals)
    for pr, jr in zip(py.residuals, js["residuals"]):
        _close(pr.__dict__, jr, tol=KERNEL_TOL, path=f"stretch.{pr.city}")


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("model_key", ["solar_column_b", "jupiter_2zone", "saturn_2zone", "mars_6zone"])
def test_v11_babylonian_system_a_parity(model_key):
    from sidera.babylonian import SYSTEM_A_MODELS, system_a_step_advance

    m = SYSTEM_A_MODELS[model_key]
    py_seq = [float(x) for x in m.series(10, 24)]
    py_back = float(system_a_step_advance(py_seq[-1], m.zones, steps=-24))
    js = _run_js(f"""
      const m = SYSTEM_A_MODELS_JS[{model_key!r}];
      const seq = systemASeriesJS(10, m.zones, 24);
      const back = systemAStepAdvanceJS(seq[seq.length - 1], m.zones, -24);
      return {{ P: systemAPeriodJS(m.zones), seq, back }};
    """)
    assert abs(js["P"] - float(m.period)) < KERNEL_TOL
    assert len(js["seq"]) == len(py_seq) == 25
    for a, b in zip(py_seq, js["seq"]):
        assert _ang(a, b) < KERNEL_TOL, (model_key, a, b)
    assert _ang(py_back, js["back"]) < KERNEL_TOL


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("spec_key", ["solar_b_velocity", "lunar_b_velocity", "lunar_a_velocity", "babylon_daylight_schematic"])
def test_v11_babylonian_system_b_zigzag_series_and_fitter_parity(spec_key):
    from sidera.babylonian import ZIGZAG_SPECS, fit_system_b_zigzag, system_b_zigzag_series

    sp = ZIGZAG_SPECS[spec_key]
    v0 = float(sp.mean)
    py_seq = system_b_zigzag_series(sp.mean, 1, sp, 22)
    # Inject one scribal error at row 9 and compare fitter recovery
    noisy = [float(v) for v, _ in py_seq]
    noisy[9] += 0.25
    py_fit = fit_system_b_zigzag(noisy, tolerance=1e-5)
    js = _run_js(f"""
      const sp = ZIGZAG_SPECS_JS[{spec_key!r}];
      const seq = systemBZigzagSeriesJS(0.5 * (sp.m + sp.M), 1, sp.m, sp.M, sp.d, 23);
      const fit = fitSystemBZigzagJS({json.dumps(noisy)}, 0.5);
      return {{ seq, fit }};
    """)
    for (pv, pd), jr in zip(py_seq, js["seq"]):
        assert abs(float(pv) - jr["value"]) < KERNEL_TOL
        assert pd == jr["direction"]
    for k in ("m", "M", "d", "period"):
        assert abs(js["fit"][k] - float(getattr(py_fit, k))) < 1e-4, (spec_key, k, js["fit"][k], float(getattr(py_fit, k)))


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("scheme_key", ["babylon_system_a", "babylon_system_b", "alexandria_system_a", "alexandria_system_b", "rome_system_a"])
def test_v11_babylonian_anaphora_rising_times_parity(scheme_key):
    from sidera.babylonian import ascendant_from_anaphora, babylonian_rising_times, compare_anaphora_to_spherical

    sch = babylonian_rising_times(scheme_key)
    py_eq = ascendant_from_anaphora(15.0, 4.0, scheme=scheme_key, seasonal_hours=False)
    py_se = ascendant_from_anaphora(90.0, 6.0, scheme=scheme_key, seasonal_hours=True)
    py_cmp = compare_anaphora_to_spherical(scheme_key)
    js = _run_js(f"""
      return {{
        sch: babylonianRisingTimesJS({scheme_key!r}),
        eq: ascendantFromAnaphoraJS(15.0, 4.0, {scheme_key!r}, false),
        se: ascendantFromAnaphoraJS(90.0, 6.0, {scheme_key!r}, true),
        cmp: compareAnaphoraToSphericalJS({scheme_key!r}),
      }};
    """)
    assert abs(js["sch"]["total_us"] - 360.0) < 1e-12
    for pt, jt in zip(sch.sign_times_us, js["sch"]["sign_times_us"]):
        assert abs(float(pt) - jt) < KERNEL_TOL
    for py_a, js_a in ((py_eq, js["eq"]), (py_se, js["se"])):
        assert _ang(py_a.asc_lon_deg, js_a["asc_lon_deg"]) < KERNEL_TOL
        assert _ang(py_a.spherical_asc_deg, js_a["spherical_asc_deg"]) < KERNEL_TOL
        assert abs(py_a.residual_deg - js_a["residual_deg"]) < KERNEL_TOL
    assert abs(js["cmp"]["rms_residual_us"] - py_cmp.rms_residual_us) < KERNEL_TOL
    assert abs(js["cmp"]["max_abs_residual_us"] - py_cmp.max_abs_residual_us) < KERNEL_TOL


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_babylonian_dodekatemoria_x12_x13_and_cubits_parity():
    from sidera.babylonian import (
        cubits_fingers_to_deg,
        dodekatemoria_12,
        dodekatemoria_13,
        identify_dodekatemoria_scheme,
        is_regular_sexagesimal,
    )

    lons = [0.0, 1.0, 15.0, 45.0, 123.5, 299.25, 359.0]
    id_cases = [(45.0, 210.0, 2.0), (45.0, 225.0, 2.0), (30.5, 36.2, 2.0), (45.0, 90.0, 2.0)]
    cub_cases = [(2, 12, 2.0), (1, 8, 2.5), (0, 6, 2.0)]
    reg_cases = [1, 2, 7, 9, 12, 14, 60, 81, 125]
    js = _run_js(f"""
      return {{
        d12: {json.dumps(lons)}.map(dodekatemoria12JS),
        d13: {json.dumps(lons)}.map(dodekatemoria13JS),
        ids: {json.dumps(id_cases)}.map(([b, t, o]) => identifyDodekatemoriaSchemeJS(b, t, o)),
        cub: {json.dumps(cub_cases)}.map(([c, f, s]) => cubitsFingersToDegJS(c, f, s)),
        reg: {json.dumps(reg_cases)}.map(isRegularSexagesimalJS),
      }};
    """)
    for l, j12, j13 in zip(lons, js["d12"], js["d13"]):
        assert _ang(float(dodekatemoria_12(l)), j12) < KERNEL_TOL
        assert _ang(float(dodekatemoria_13(l)), j13) < KERNEL_TOL
    for (b, t, o), jid in zip(id_cases, js["ids"]):
        pid = identify_dodekatemoria_scheme(b, t, orb_deg=o)
        assert jid["verdict"] == pid.verdict and jid["ambiguous_zone"] == pid.ambiguous_zone
        assert abs(jid["residual_12_deg"] - pid.residual_12_deg) < KERNEL_TOL
        assert abs(jid["residual_13_deg"] - pid.residual_13_deg) < KERNEL_TOL
    for (c, f, s), jc in zip(cub_cases, js["cub"]):
        assert abs(jc - float(cubits_fingers_to_deg(c, f, cubit_deg=s))) < KERNEL_TOL
    for n, jr in zip(reg_cases, js["reg"]):
        assert jr is is_regular_sexagesimal(n)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v11_tab_sphaera_ui_presets_footnotes_latex_and_xss_resilience():
    html, pure_js = _load_pure_js()
    ids = [
        "sph-lat", "sph-hours", "sph-eps", "sph-alt", "sph-gnomon", "sph-clime-out", "sph-parallels-out",
        "sph-city-a", "sph-city-b", "sph-city-mode", "sph-city-out", "sph-stretch-out",
        "bab-model", "bab-start", "bab-steps", "bab-sys-out",
        "bab-anaph-scheme", "bab-anaph-sun", "bab-anaph-hrs", "bab-anaph-out",
        "bab-dod-base", "bab-dod-target", "bab-dod-orb", "bab-dod-out",
    ]
    for cid in ids:
        assert f'id="{cid}"' in html, f"missing Tab 11 control {cid}"
    harness = (
        pure_js
        + _mock_dom_prefix(ids)
        + """
        const E = id => __els[id];
        const set = (id, v) => { E(id).value = v; };
        const payload = '<img src=x onerror="alert(1)">';
        const good = {}, bad = {};
        populateCitySelects();
        good.cityOpts = E("sph-city-a").innerHTML;
        loadSphClimePreset("rhodes"); good.rhodes = E("sph-clime-out").innerHTML;
        set("sph-hours", "14.5"); runSphClime(); good.invHours = E("sph-clime-out").innerHTML;
        runSphParallels(); good.parallels = E("sph-parallels-out").innerHTML;
        loadSphCityPreset("alex_babylon"); good.alexBab = E("sph-city-out").innerHTML;
        loadSphCityPreset("toledo_venice"); good.tolVen = E("sph-city-out").innerHTML;
        runSphStretch(); good.stretch = E("sph-stretch-out").innerHTML;
        loadBabPreset("solar_a"); good.solarA = E("bab-sys-out").innerHTML;
        loadBabPreset("lunar_b"); good.lunarB = E("bab-sys-out").innerHTML;
        loadBabPreset("anaph_bab"); good.anaphBab = E("bab-anaph-out").innerHTML;
        loadBabPreset("anaph_alex"); good.anaphAlex = E("bab-anaph-out").innerHTML;
        loadBabPreset("dod_x13"); good.dodX13 = E("bab-dod-out").innerHTML;

        set("sph-hours", ""); set("sph-lat", payload); runSphClime(); bad.clime = E("sph-clime-out").innerHTML;
        set("sph-eps", "0"); runSphParallels(); bad.pars = E("sph-parallels-out").innerHTML;
        set("sph-city-a", payload); runSphCity(); bad.city = E("sph-city-out").innerHTML;
        set("bab-model", payload); runBabSystem(); bad.babSys = E("bab-sys-out").innerHTML;
        set("bab-anaph-sun", payload); runBabAnaphora(); bad.anaph = E("bab-anaph-out").innerHTML;
        set("bab-dod-base", payload); runBabDodekatemoria(); bad.dod = E("bab-dod-out").innerHTML;
        console.log(JSON.stringify({ good, bad }));
        """
    )
    res = _run_node_json(harness)
    assert res["good"]["cityOpts"].count("<option") == 40
    for k, h in {**res["good"], **res["bad"]}.items():
        assert "<img" not in h and "<script" not in h, f"unescaped HTML in {k}"
        for leak in ("NaN", "undefined", "Infinity", "[object"):
            assert leak not in h, f"{leak} leaked in {k}"
        assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", h, re.I), f"inline handler in {k}"
        assert not re.search(r"https?://", h), f"URL in {k}"
    for k, h in res["good"].items():
        if k == "cityOpts":
            continue
        assert "data-copy-footnote" in h and "data-copy-latex" in h, f"missing copy buttons in {k}"
        assert "<table>" in h and "table-wrap" in h, f"missing table in {k}"
    assert "Dia Rhodou" in res["good"]["rhodes"] and "14h30m" in res["good"]["rhodes"]
    assert res["good"]["parallels"].count("<tr>") == 39 + 1
    assert "+01:14:00" in res["good"]["alexBab"] and "+01:30:00" in res["good"]["tolVen"]
    assert "1.3896×" in res["good"]["stretch"] and "Jerusalem" in res["good"]["stretch"]
    assert "2783/225" in res["good"]["solarA"] and "251/18" in res["good"]["lunarB"]
    assert "360.0 UŠ" in res["good"]["anaphBab"] and "7:5" in res["good"]["anaphAlex"]
    assert "x13" in res["good"]["dodX13"] and "15°00′ Scorpio" in res["good"]["dodX13"]
    for k, h in res["bad"].items():
        assert "Error:" in h and "data-copy-footnote" not in h, (k, h[:200])
    assert "&lt;img" in res["bad"]["city"] and "&lt;img" in res["bad"]["dod"]


# ---------------------------------------------------------------------------
# v1.2 Astrolabe Plate SVG, Mercator/Wright, Magini/AlchemEast & 100-Chart Sylloge Explorer
# ---------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v12_modular_layout_11_tabs_7_assets_and_version_tags():
    html = HTML_PATH.read_text(encoding="utf-8")
    css = CSS_PATH.read_text(encoding="utf-8")
    assert len(html.splitlines()) < 1100
    # Exactly 11 top-level instrument tabs (12 nav buttons including Overview, zero tab bloat)
    tab_buttons = re.findall(r'<button[^>]+role="tab"[^>]+data-tab="([^"]+)"', html)
    assert len(tab_buttons) == 12 and tab_buttons[0] == "home"
    assert len(tab_buttons) - 1 == 11
    # Exactly 7 static web assets: index.html + css/sidera.css + 5 classic JS scripts
    assets = [HTML_PATH, CSS_PATH] + [WEB_DIR / "js" / name for name in JS_FILES]
    assert len(assets) == 7 and all(p.is_file() for p in assets)
    assert len(JS_FILES) == 5 and "sidera-corpus.js" in JS_FILES
    assert 'type="module"' not in html and not re.search(r"^\s*(import|export)\s", _load_full_js(), re.M)
    assert len(re.findall(r'\sstyle="', html)) == 0
    assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", html, re.I)
    assert "v1.3.0" in html and "v1.3.0" in _read_js("sidera-math.js") and "v1.3.0" in _read_js("sidera-app.js")
    assert "v1.2.0" not in html and "v1.2.0" not in _read_js("sidera-math.js") and "v1.2.0" not in _read_js("sidera-app.js")
    assert "svg.sidera-astrolabe" in css and "svg.sidera-medicean" in css and ".corpus-list" in css and ".frontispiece" in css


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("city,lat", [("Alexandria", 31.0), ("Rhodes", 36.0), ("Bologna", 44.5), ("Louvain", 50.9)])
def test_v12_mercator_astrolabe_parallel_ecliptic_almucantar_azimuth_parity(city, lat):
    from sidera.mercator import (
        astrolabe_almucantar_circle,
        astrolabe_azimuth_circle,
        astrolabe_ecliptic_circle,
        astrolabe_parallel_radii,
        astrolabe_rete_star_xy,
    )

    js = _run_js(f"""
      return {{
        par: astrolabeParallelRadiiJS(100.0, 23.5),
        ecl: astrolabeEclipticCircleJS(100.0, 23.5),
        alm: [0, 10, 30, 60, 80].map(a => astrolabeAlmucantarCircleJS(a, {lat!r}, 100.0)),
        az: [0, 30, 60, 90, 120, 150].map(a => astrolabeAzimuthCircleJS(a, {lat!r}, 100.0)),
        star: astrolabeReteStarXyJS(146.15, 14.12, 100.0, 270.0, 23.5),
      }};
    """)
    pp = astrolabe_parallel_radii(100.0, 23.5)
    assert abs(js["par"]["r_cancer"] - pp.r_cancer) < KERNEL_TOL
    assert abs(js["par"]["r_capricorn"] - pp.r_capricorn) < KERNEL_TOL
    assert abs(js["par"]["r_cancer"] * js["par"]["r_capricorn"] - 10000.0) < 1e-9
    pe = astrolabe_ecliptic_circle(100.0, 23.5)
    assert abs(js["ecl"]["center_offset_y"] - pe.center_offset_y) < KERNEL_TOL
    assert abs(js["ecl"]["radius"] - pe.radius) < KERNEL_TOL
    for a, ja in zip((0, 10, 30, 60, 80), js["alm"]):
        pa = astrolabe_almucantar_circle(a, lat, 100.0)
        assert abs(ja["center_y"] - pa.center_y) < KERNEL_TOL
        assert abs(ja["radius"] - pa.radius) < KERNEL_TOL
    for a, jz in zip((0, 30, 60, 90, 120, 150), js["az"]):
        pz = astrolabe_azimuth_circle(a, lat, 100.0)
        assert jz["is_line"] == pz.is_line
        if not pz.is_line:
            assert abs(jz["center_x"] - pz.center_x) < KERNEL_TOL
            assert abs(jz["center_y"] - pz.center_y) < KERNEL_TOL
            assert abs(jz["radius"] - pz.radius) < KERNEL_TOL
    ps = astrolabe_rete_star_xy(146.15, 14.12, 100.0, lst_deg=270.0, obliquity_deg=23.5)
    assert abs(js["star"]["x"] - ps.x) < KERNEL_TOL and abs(js["star"]["y"] - ps.y) < KERNEL_TOL


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("lat", [31.0, 36.0, 44.5, 48.0, 50.88])
def test_v12_mercator_unequal_hour_circles_parity(lat):
    from sidera.mercator import astrolabe_unequal_hour_circle

    js = _run_js(f"return [1,2,3,4,5,6,7,8,9,10,11].map(h => astrolabeUnequalHourCircleJS(h, {lat!r}, 100.0, 23.5));")
    for h, ju in zip(range(1, 12), js):
        pu = astrolabe_unequal_hour_circle(h, lat_deg=lat, equator_radius=100.0, obliquity_deg=23.5)
        assert ju["is_line"] == pu.is_line
        if not pu.is_line:
            assert abs(ju["center_x"] - pu.center_x) < KERNEL_TOL
            assert abs(ju["center_y"] - pu.center_y) < KERNEL_TOL
            assert abs(ju["radius"] - pu.radius) < KERNEL_TOL
            assert abs(ju["max_hour_angle_error_deg"] - pu.max_hour_angle_error_deg) < KERNEL_TOL


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("route", [
    (51.43, 6.76, 40.71, -74.01),
    (50.88, 4.70, 31.20, 29.92),
    (36.0, 28.2, 36.0, 12.5),
    (-33.86, 151.21, 35.68, 139.69),
])
def test_v12_mercator_isometric_wright_loxodrome_orthodrome_parity(route):
    from sidera.mercator import (
        loxodrome_course,
        mercator_isometric_latitude,
        orthodrome_course,
        wright_meridional_parts_table,
    )

    lat1, lon1, lat2, lon2 = route
    js = _run_js(f"""
      return {{
        iso1: mercatorIsometricLatJS({lat1!r}),
        iso2: mercatorIsometricLatJS({lat2!r}),
        wr1: wrightMeridionalPartsJS({lat1!r}, 1.0),
        lox: loxodromeCourseJS({lat1!r}, {lon1!r}, {lat2!r}, {lon2!r}),
        ort: orthodromeCourseJS({lat1!r}, {lon1!r}, {lat2!r}, {lon2!r}),
      }};
    """)
    p1 = mercator_isometric_latitude(lat1)
    p2 = mercator_isometric_latitude(lat2)
    assert abs(js["iso1"]["psi_rad"] - p1.psi_rad) < KERNEL_TOL
    assert abs(js["iso2"]["meridional_parts_arcmin"] - p2.meridional_parts_arcmin) < KERNEL_TOL
    pw = wright_meridional_parts_table(lat1, 1.0)
    assert abs(js["wr1"]["wright_parts_arcmin"] - pw.wright_parts_arcmin) < KERNEL_TOL
    assert abs(js["wr1"]["trapezoidal_parts_arcmin"] - pw.trapezoidal_parts_arcmin) < KERNEL_TOL
    pl = loxodrome_course(lat1, lon1, lat2, lon2)
    assert abs(js["lox"]["bearing_deg"] - pl.bearing_deg) < KERNEL_TOL
    assert abs(js["lox"]["distance_km"] - pl.distance_km) < KERNEL_TOL
    po = orthodrome_course(lat1, lon1, lat2, lon2)
    assert abs(js["ort"]["initial_bearing_deg"] - po.initial_bearing_deg) < KERNEL_TOL
    assert abs(js["ort"]["distance_km"] - po.distance_km) < KERNEL_TOL
    assert abs(js["ort"]["rhumb_excess_km"] - po.rhumb_excess_km) < KERNEL_TOL


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("city,lat", [("Alexandria", 31.0), ("Rhodes", 36.0), ("Bologna", 44.5), ("Louvain", 50.9)])
def test_v12_astrolabe_plate_svg_valid_xml_zero_overlaps_and_dark_mode(city, lat):
    import xml.etree.ElementTree as ET

    svg = _run_js(f"return renderAstrolabePlateSvg({lat!r}, 23.5, {{ title: {city!r} }});")
    assert svg.startswith('<svg class="sidera-astrolabe" viewBox="0 0 320 320"') and svg.endswith("</svg>")
    assert "NaN" not in svg and "undefined" not in svg and "Infinity" not in svg and not re.search(r"https?://", svg)
    root = ET.fromstring(svg)
    assert svg.count('class="a-alm"') == 8
    assert svg.count('class="a-az"') == 5
    assert svg.count('class="a-hour"') == 11
    assert 'class="a-horizon"' in svg and 'class="a-ecliptic"' in svg and 'class="a-limb"' in svg
    texts = [(float(e.attrib["x"]), float(e.attrib["y"]), e.text or "") for e in root.iter("text")]
    assert len(texts) >= 6
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            dx = abs(texts[i][0] - texts[j][0])
            dy = abs(texts[i][1] - texts[j][1])
            assert not (dy < 11.0 and dx < 22.0), (city, texts[i], texts[j])


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v12_iatro_alkindi_2k_degrees_parity():
    from sidera.iatro import alkindi_degree_from_parts, alkindi_ratio_from_degree

    cases = [(1, 1), (2, 1), (4, 1), (8, 1), (16, 1), (1, 2), (1, 8), (3, 2), (5, 1), (32, 1)]
    js = _run_js(f"""
      return {{
        ratios: [-4,-3,-2,-1,0,1,2,3,4].map(alkindiRatioFromDegreeJS),
        degs: {json.dumps(cases)}.map(([h, c]) => alkindiDegreeFromPartsJS(h, c)),
      }};
    """)
    for d, jr in zip(range(-4, 5), js["ratios"]):
        assert abs(jr - float(alkindi_ratio_from_degree(d))) < 1e-12
    for (h, c), jd in zip(cases, js["degs"]):
        pd = alkindi_degree_from_parts(h, c)
        assert jd["dominant_quality"] == pd.dominant_quality
        assert jd["degree"] == pd.degree and jd["sub_degree"] == pd.sub_degree
        assert jd["exceeds_fourth_degree"] == pd.exceeds_fourth_degree
        assert abs(jd["signed_log2_degree"] - pd.signed_log2_degree) < KERNEL_TOL


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("scheme", ["kraus", "elemental"])
def test_v12_iatro_jabir_mizan_17_conservation_parity(scheme):
    from sidera.iatro import analyze_mizan_word

    words = ["ذهب", "فضة", "رصاص", "حديد", "الذهب", "نحاس", "زئبق"]
    js = _run_js(f"return {json.dumps(words)}.map(w => analyzeMizanWordJS(w, {{ scheme: {scheme!r} }}));")
    for w, jm in zip(words, js):
        pm = analyze_mizan_word(w, scheme=scheme)
        assert jm["normalized_letters"] == list(pm.normalized_letters)
        assert abs(jm["base_total"] - float(pm.base_total)) < 1e-12
        assert abs(jm["hot_cold_axis_total"] - float(pm.base_total)) < 1e-12
        assert abs(jm["dry_moist_axis_total"] - float(pm.base_total)) < 1e-12
        for q in ("Hot", "Cold", "Dry", "Moist"):
            assert abs(jm["manifest"][q] - float(pm.manifest[q])) < 1e-12
            assert abs(jm["latent"][q] - float(pm.latent[q])) < 1e-12


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v12_iatro_melothesia_12_signs_parity():
    from sidera.iatro import zodiacal_melothesia

    inputs = [0, 35.0, "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpius", "Sagittarius", "Capricornus", "Aquarius", "Pisces"]
    js = _run_js(f"return {json.dumps(inputs)}.map(zodiacalMelothesiaJS);")
    for inp, jm in zip(inputs, js):
        pm = zodiacal_melothesia(inp)
        assert jm["sign"] == pm.sign and jm["element"] == pm.element and jm["humor"] == pm.humor
        assert jm["body_parts"] == list(pm.body_parts)
        assert jm["contraindicated_veins"] == list(pm.contraindicated_veins)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("bm_id", ["magini_1607_book1_1606_jan_01", "magini_1607_book1_campionibus_1553"])
def test_v12_iatro_magini_16_station_dies_critici_parity(bm_id):
    from sidera.iatro import compute_magini_dies_critici, get_magini_benchmark

    bm = get_magini_benchmark(bm_id)
    py = compute_magini_dies_critici(bm.jd_onset, calendar=bm.calendar)
    js = _run_js(f"return computeMaginiDiesCriticiJS({bm.jd_onset!r}, {{ calendar: {bm.calendar!r} }});")
    assert len(js["stations"]) == 16
    assert abs(js["first_quarter_days"] - py.first_quarter_days) * 24.0 < 0.1
    assert abs(js["opposition_days"] - py.opposition_days) * 24.0 < 0.1
    for ps, js_s in zip(py.stations, js["stations"]):
        assert js_s["arc_deg"] == ps.arc_deg and js_s["kind"] == ps.kind
        assert abs(js_s["angular_residual_deg"]) < 1e-6
        assert abs(js_s["days_true"] - ps.days_true) * 24.0 < 0.1


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v12_sidera_corpus_100_exact_parity_with_json():
    from sidera.corpus import load_corpus

    records = load_corpus()
    assert len(records) == 125
    js = _run_js("""
      return {
        n: SIDERA_CORPUS_V1.length,
        ids: SIDERA_CORPUS_V1.map(r => r.id),
        trads: [...new Set(SIDERA_CORPUS_V1.map(r => r.tradition))].sort(),
        ephems: [...new Set(SIDERA_CORPUS_V1.map(r => r.verification && r.verification.ephemeris_best_match).filter(Boolean))].sort(),
        houses: [...new Set(SIDERA_CORPUS_V1.map(r => r.verification && r.verification.house_best && r.verification.house_best.system).filter(Boolean))].sort(),
      };
    """)
    assert js["n"] == 125
    assert js["ids"] == [r.id for r in records]
    assert set(js["trads"]) == {"babylonian", "hellenistic_greek", "byzantine", "perso_arabic", "medieval_latin", "renaissance_latin"}
    assert set(js["ephems"]) == {"almagest", "handy_tables", "al_battani", "toledan", "alfonsine", "prutenic", "rudolphine", "swiss"}
    assert len(js["houses"]) >= 4


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v12_corpus_explorer_ui_filters_load_auditor_latex_dishas_and_xss():
    from sidera.io_formats import latex_is_balanced

    html, pure_js = _load_pure_js()
    ids = [
        "cor-trad", "cor-house", "cor-ephem", "cor-search", "cor-stats", "cor-list", "cor-detail",
        "ha-preset", "ha-custom-wrap", "ha-custom-input", "ha-custom-script", "ha-custom-asc", "ha-custom-mc", "ha-out",
        "alm-year", "alm-month", "alm-day", "alm-hour", "alm-cal", "alm-out",
    ]
    for cid in ids:
        assert f'id="{cid}"' in html, f"missing Corpus Explorer control {cid}"
    harness = (
        pure_js
        + _mock_dom_prefix(ids)
        + """
        const E = id => __els[id];
        const set = (id, v) => { E(id).value = v; };
        set("cor-trad", "all"); set("cor-house", "all"); set("cor-ephem", "all"); set("cor-search", "");
        renderCorpusList();
        const allStats = E("cor-stats").textContent;
        const allItems = (E("cor-list").innerHTML.match(/data-cor-id="/g) || []).length;
        set("cor-trad", "babylonian"); renderCorpusList();
        const babStats = E("cor-stats").textContent;
        set("cor-trad", "all"); set("cor-ephem", "toledan"); renderCorpusList();
        const tolStats = E("cor-stats").textContent;
        const tolDetail = E("cor-detail").innerHTML;
        set("cor-ephem", "rudolphine"); renderCorpusList();
        const rudStats = E("cor-stats").textContent;
        const rudDetail = E("cor-detail").innerHTML;
        set("cor-ephem", "prutenic"); renderCorpusList();
        const prutDetail = E("cor-detail").innerHTML;
        set("cor-ephem", "all"); set("cor-house", "regiomontanus"); renderCorpusList();
        const regDetail = E("cor-detail").innerHTML;
        const regDishas = LAST_CORPUS_DISHAS;
        selectCorpusChart("reinhold_1551_duke_albrecht_1490");
        const albrechtDetail = E("cor-detail").innerHTML;
        loadCorpusChartIntoAuditor("reinhold_1551_duke_albrecht_1490");
        const loadedAudit = E("ha-out").innerHTML;
        const loadedPreset = E("ha-preset").value;
        const sampleLatex = resultLatexJS([[["Body","Lon"],["Sun","4° Gemini 51′"]]], "Sidera v1.3.0 corpus check");
        set("cor-house", "all"); set("cor-search", '<img src=x onerror="alert(1)">'); renderCorpusList();
        const xssOut = E("cor-detail").innerHTML;
        console.log(JSON.stringify({ allStats, allItems, babStats, tolStats, tolDetail, rudStats, rudDetail, prutDetail, regDetail, regDishas, albrechtDetail, loadedAudit, loadedPreset, sampleLatex, xssOut }));
        """
    )
    res = _run_node_json(harness)
    assert res["allStats"] == "Showing 125 of 125 verified historical charts."
    assert res["allItems"] == 125
    assert "Showing 8 of 125" in res["babStats"]
    assert "Showing 3 of 125" in res["tolStats"] and "Toledan (1080)" in res["tolDetail"]
    assert "Showing 11 of 125" in res["rudStats"] and "Rudolphine (1627)" in res["rudDetail"]
    assert "8-Engine Ephemeris-Tradition Forensic Ranking" in res["rudDetail"]
    for h in (res["tolDetail"], res["rudDetail"], res["prutDetail"], res["regDetail"], res["albrechtDetail"], res["loadedAudit"]):
        assert "data-copy-footnote" in h and "data-copy-latex" in h and "<svg" in h
        assert "NaN" not in h and "undefined" not in h and not re.search(r"https?://", h)
        assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", h, re.I)
    assert "data-cor-load=" in res["albrechtDetail"] and "data-cor-dishas=" in res["albrechtDetail"]
    assert "Prutenic 1551" in res["albrechtDetail"] and res["loadedPreset"] == "custom"
    assert 'data-chart-style="square"' in res["regDetail"]
    dishas_obj = json.loads(res["regDishas"])
    assert dishas_obj["schema"] == "sidera-dishas-horoscope" and dishas_obj["version"] == "1.3.0"
    assert latex_is_balanced(res["sampleLatex"])
    assert "<img" not in res["xssOut"] and "No matching chart" in res["xssOut"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v12_tab_sphaera_astrolabe_mercator_ui_and_city_sync():
    html, pure_js = _load_pure_js()
    ids = [
        "ast-lat", "ast-eps", "sph-astrolabe-out",
        "mer-lat1", "mer-lon1", "mer-lat2", "mer-lon2", "sph-mercator-out",
        "sph-city-a", "sph-city-b", "sph-city-mode", "sph-city-out",
    ]
    for cid in ids:
        assert f'id="{cid}"' in html, f"missing Astrolabe/Mercator control {cid}"
    harness = (
        pure_js
        + _mock_dom_prefix(ids)
        + """
        const E = id => __els[id];
        const set = (id, v) => { E(id).value = v; };
        const payload = '<img src=x onerror="alert(1)">';
        populateCitySelects();
        loadAstPreset("louvain"); const louvain = E("sph-astrolabe-out").innerHTML;
        set("sph-city-a", "Bologna"); set("sph-city-b", "Alexandria"); set("sph-city-mode", "modern");
        runSphCity();
        const syncedLat = E("ast-lat").value;
        const syncedSvg = E("sph-astrolabe-out").innerHTML;
        set("mer-lat1", "51.43"); set("mer-lon1", "6.76"); set("mer-lat2", "40.71"); set("mer-lon2", "-74.01");
        runSphMercator(); const merc = E("sph-mercator-out").innerHTML;
        set("ast-lat", payload); runSphAstrolabe(); const badAst = E("sph-astrolabe-out").innerHTML;
        set("mer-lat1", "95"); runSphMercator(); const badMer = E("sph-mercator-out").innerHTML;
        console.log(JSON.stringify({ louvain, syncedLat, syncedSvg, merc, badAst, badMer }));
        """
    )
    res = _run_node_json(harness)
    assert 'svg class="sidera-astrolabe"' in res["louvain"] and "50.90° N" in res["louvain"]
    assert abs(float(res["syncedLat"]) - 44.49) < 0.1 and "Bologna" in res["syncedSvg"]
    assert "Mercator Loxodrome" in res["merc"] and "Wright (1599)" in res["merc"]
    for h in (res["louvain"], res["syncedSvg"], res["merc"]):
        assert "data-copy-footnote" in h and "data-copy-latex" in h
        assert "NaN" not in h and "undefined" not in h and not re.search(r"https?://", h)
    assert "Error:" in res["badAst"] and "<img" not in res["badAst"] and "Error:" in res["badMer"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v12_tab_courts_magini_alkindi_mizan_ui_and_xss():
    html, pure_js = _load_pure_js()
    ids = [
        "mag-year", "mag-month", "mag-day", "mag-hour", "mag-cal", "mag-out",
        "alk-hot", "alk-cold", "miz-word", "miz-lon", "iatro-out",
    ]
    for cid in ids:
        assert f'id="{cid}"' in html, f"missing Iatro/AlchemEast control {cid}"
    harness = (
        pure_js
        + _mock_dom_prefix(ids)
        + """
        const E = id => __els[id];
        const set = (id, v) => { E(id).value = v; };
        const payload = '<img src=x onerror="alert(1)">';
        loadMagPreset("perigee_1607"); const magPer = E("mag-out").innerHTML;
        loadMagPreset("apogee_1607"); const magApo = E("mag-out").innerHTML;
        set("alk-hot", "8"); set("alk-cold", "1"); runCtAlkindi(); const alk = E("iatro-out").innerHTML;
        loadIatroPreset("dhahab"); const miz = E("iatro-out").innerHTML;
        set("mag-year", payload); runCtMagini(); const badMag = E("mag-out").innerHTML;
        set("miz-word", payload); runCtMizan(); const badMiz = E("iatro-out").innerHTML;
        console.log(JSON.stringify({ magPer, magApo, alk, miz, badMag, badMiz }));
        """
    )
    res = _run_node_json(harness)
    assert res["magPer"].count("<tr") == 16 + 1 and "6.27 d" in res["magPer"]
    assert res["magApo"].count("<tr") == 16 + 1 and "7.54 d" in res["magApo"]
    assert "3rd degree" in res["alk"] and "Hot" in res["alk"]
    assert "17" in res["miz"] and "Leo" in res["miz"]
    for h in (res["magPer"], res["magApo"], res["alk"], res["miz"]):
        assert "data-copy-footnote" in h and "data-copy-latex" in h
        assert "NaN" not in h and "undefined" not in h and not re.search(r"https?://", h)
    assert "Error:" in res["badMag"] and "<img" not in res["badMag"]
    assert "Error:" in res["badMiz"] and "<img" not in res["badMiz"]


def test_v12_web_assets_offline_no_inline_handlers_or_styles():
    for path in [HTML_PATH, CSS_PATH] + [WEB_DIR / "js" / name for name in JS_FILES]:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://", text), f"external URL in {path.name}"
        assert "fetch(" not in text and "XMLHttpRequest" not in text, f"network call in {path.name}"
    html = HTML_PATH.read_text(encoding="utf-8")
    assert len(re.findall(r'\sstyle="', html)) == 0
    assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", html, re.I)


# ---------------------------------------------------------------------------
# v1.3 Galileo 1610 Medicean Stars Woodcut SVG, Bruno/Tusi, Revolutions, Bianchini 1495 & Frontispiece
# ---------------------------------------------------------------------------


def _svg_text_bbox(el) -> tuple[float, float, float, float, str]:
    """Conservative pixel bounding box (x0, y0, x1, y1, text) for an SVG <text> element."""
    x = float(el.attrib["x"])
    y = float(el.attrib["y"])
    txt = el.text or ""
    cls = el.attrib.get("class", "")
    anchor = el.attrib.get("text-anchor", "middle")
    fs = 12.0 if "title" in cls else (9.5 if ("card" in cls or "hdr" in cls) else (9.0 if "date" in cls else 8.2))
    w = max(4.5, len(txt) * fs * 0.56)
    h = fs * 1.05
    if anchor == "start":
        x0, x1 = x, x + w
    elif anchor == "end":
        x0, x1 = x - w, x
    else:
        x0, x1 = x - 0.5 * w, x + 0.5 * w
    return (x0, y - 0.5 * h, x1, y + 0.5 * h, txt)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v13_frontispiece_3_bands_11_instruments_8_engine_options_and_worked_examples():
    html = HTML_PATH.read_text(encoding="utf-8")
    assert 'class="frontispiece"' in html and 'class="scope-strip"' in html
    assert "27 modules · 8 historical ephemeris engines · 125 audited charts · 55 primary-direction benchmarks · 100% offline file://" in html
    assert html.count('class="band-rule"') == 3
    for band in ("<span>Band I</span>", "<span>Band II</span>", "<span>Band III</span>"):
        assert band in html
    # All 11 instruments represented with both Open Instrument and Load Worked Example controls
    open_tools = re.findall(r'data-open-tool="([^"]+)" data-load-example="([^"]+)"', html)
    assert len(open_tools) == 11, open_tools
    expected_tabs = {"almagest", "abjad", "geom", "chain", "zij", "houses", "directions", "conj", "phasis", "sphaera", "courts"}
    assert {t for t, _ in open_tools} == expected_tabs
    # 8-engine Ephemeris Tradition filter in Sylloge Explorer
    for opt in ('value="toledan">Toledan (1080)', 'value="rudolphine">Rudolphine (1627)', 'value="swiss">Modern (Swiss)'):
        assert opt in html, opt
    # Verify every single one of the 11 Load Worked Example buttons executes cleanly via loadWorkedExample()
    _, pure_js = _load_pure_js()
    all_ids = sorted(set(re.findall(r'\bid="([^"]+)"', html)))
    harness = (
        pure_js
        + _mock_dom_prefix(all_ids)
        + f"""
        const pairs = {json.dumps(open_tools)};
        computeConjComparison();
        populateStarSelects();
        populateCitySelects();
        __els["abjad-max"].value = "59";
        __els["pr-y0"].value = "571"; __els["pr-y1"].value = "749";
        __els["pr-lon"].value = "27° Libra 54'"; __els["pr-qisma"].value = "20° Pisces 00'";
        __els["mer-lat1"].value = "50.88"; __els["mer-lon1"].value = "4.70";
        __els["mer-lat2"].value = "31.20"; __els["mer-lon2"].value = "29.92";
        __els["dir-eps"].value = "23.5"; __els["rev-valens-basis"].value = "egyptian_360";
        __els["bia-lon"].value = "15° Taurus"; __els["bia-beta"].value = "5"; __els["bia-aspect"].value = "60";
        __els["bg-tusi-ang"].value = "45"; __els["bg-pi-max"].value = "60";
        __els["bg-theta-app"].value = "120"; __els["bg-dist-pc"].value = "1.34"; __els["bg-moon-frac"].value = "0.05";
        for (const [tab, ex] of pairs) loadWorkedExample(tab, ex);
        console.log(JSON.stringify({{
          almagest: __els["ha-out"].innerHTML,
          abjad: __els["abjad-out"].innerHTML,
          geom: __els["geom-out"].innerHTML,
          chain: __els["chain-out"].innerHTML,
          zij: __els["zij-for-out"].innerHTML,
          houses: __els["houses-out"].innerHTML,
          directions: __els["dir-out"].innerHTML,
          conj: __els["conj-table-wrap"].innerHTML,
          phasis: __els["ph-star-out"].innerHTML,
          sphaera: __els["sph-astrolabe-out"].innerHTML,
          courts: __els["ct-med-out"].innerHTML,
        }}));
        """
    )
    res = _run_node_json(harness)
    for k, out_html in res.items():
        assert len(out_html) > 100 and "Error:" not in out_html, (k, out_html[:200])
        assert "NaN" not in out_html and "undefined" not in out_html, k
    assert "<svg" in res["almagest"] and "<svg" in res["geom"] and "<svg" in res["zij"]
    assert "<svg" in res["houses"] and "<svg" in res["sphaera"] and "<svg" in res["courts"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("theta,r1,r2", [(0.0, 1.0, None), (30.0, 1.0, 1.0), (45.0, 2.5, 2.5), (137.5, 0.1, None), (60.0, 1.5, 0.5)])
def test_v13_tusi_couple_state_parity(theta, r1, r2):
    from sidera.bruno_galileo import tusi_couple_state

    py = tusi_couple_state(theta, r1, r2)
    js = _run_js(f"return tusiCoupleStateJS({theta!r}, {r1!r}, {json.dumps(r2)});")
    assert js["is_rectilinear"] == py.is_rectilinear
    for k in ("x", "y", "center_x", "center_y", "x_expected", "y_expected", "lateral_error", "semi_major_axis", "semi_minor_axis"):
        assert abs(js[k] - getattr(py, k)) < 1e-12, (k, js[k], getattr(py, k))
    if py.is_rectilinear:
        assert abs(js["y"]) < 1e-15


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize(
    "pi_max,th_app,dist_pc,moon_frac",
    [(60.0, 120.0, 1.34, 0.05), (60.0, 5.0, 10.0, 0.025), (1.0, 0.01, 4.2, 0.10), (30.0, 90.0, 0.5, 0.04)],
)
def test_v13_tycho_bruno_galileo_lunar_mountain_parity(pi_max, th_app, dist_pc, moon_frac):
    from sidera.bruno_galileo import bruno_exoplanet_visibility, galileo_lunar_mountain_height, tycho_star_diameter_paradox

    p_ty = tycho_star_diameter_paradox(pi_max, th_app)
    p_br = bruno_exoplanet_visibility(dist_pc)
    p_mo = galileo_lunar_mountain_height(moon_frac, 1000.0)
    js = _run_js(f"""
      return {{
        ty: tychoStarDiameterParadoxJS({pi_max!r}, {th_app!r}),
        br: brunoExoplanetVisibilityJS({dist_pc!r}),
        mo: galileoLunarMountainHeightJS({moon_frac!r}, 1000.0),
      }};
    """)
    for k in ("min_distance_au", "min_distance_pc", "implied_star_radius_au", "implied_star_radius_solar"):
        assert abs(js["ty"][k] - getattr(p_ty, k)) < 1e-9, k
    assert js["ty"]["exceeds_earth_orbit_radius"] == p_ty.exceeds_earth_orbit_radius
    for k in ("distance_au", "max_angular_separation_arcsec", "small_angle_separation_arcsec", "star_true_angular_diameter_arcsec", "flux_contrast", "delta_mag"):
        assert abs(js["br"][k] - getattr(p_br, k)) < 1e-10, k
    assert js["br"]["naked_eye_visible"] == p_br.naked_eye_visible
    for k in ("terminator_offset_miles", "secant_ed_miles", "height_italian_miles", "height_iau_km", "selenocentric_angle_deg"):
        assert abs(js["mo"][k] - getattr(p_mo, k)) < 1e-10, k
    assert js["mo"]["exceeds_four_italian_miles"] == p_mo.exceeds_four_italian_miles


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize(
    "label,jd",
    [
        ("jan7", 2309117.2083333335),
        ("jan8", 2309118.2083333335),
        ("jan10", 2309120.2083333335),
        ("jan11", 2309121.2083333335),
        ("jan12", 2309122.2083333335),
        ("jan13", 2309123.25),
        ("jan15_h3", 2309125.2916666665),
        ("jan15_h7", 2309125.4583333335),
        ("meeus_1992", 2448972.5),
    ],
)
def test_v13_medicean_moons_elongations_parity(label, jd):
    from sidera.bruno_galileo import medicean_moons_elongations

    py = medicean_moons_elongations(jd)
    js = _run_js(f"return mediceanMoonsElongationsJS({jd!r});")
    for k in ("jupiter_earth_distance_au", "phase_angle_deg", "arcsec_per_rj", "laplace_mean_angle_deg", "laplace_residual_deg"):
        assert abs(js[k] - getattr(py, k)) < 1e-9, (label, k)
    assert js["east_moons"] == list(py.east_moons)
    assert js["west_moons"] == list(py.west_moons)
    assert js["ascii_diagram"] == py.ascii_diagram
    for pm, jm in zip(py.moons, js["moons"]):
        assert jm["name"] == pm.name and jm["side"] == pm.side
        assert jm["in_transit"] == pm.in_transit and jm["in_occultation"] == pm.in_occultation
        for f in ("x_rj", "y_rj", "z_rj", "elongation_arcsec", "elongation_arcmin"):
            assert abs(jm[f] - getattr(pm, f)) < 1e-9, (label, pm.name, f)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v13_medicean_moons_woodcut_svg_valid_xml_zero_overlaps():
    import xml.etree.ElementTree as ET

    svgs = _run_js("""
      return {
        stack: renderMediceanMoonsSvg(SIDEREUS_NUNCIUS_1610_LOG_JS),
        jan7: renderMediceanMoonsSvg(SIDEREUS_NUNCIUS_1610_LOG_JS[0].jd_ut, { label: "1610-01-07 17h" }),
        jan13: renderMediceanMoonsSvg(SIDEREUS_NUNCIUS_1610_LOG_JS[5].jd_ut, { label: "1610-01-13 18h" }),
        jan15: renderMediceanMoonsSvg(SIDEREUS_NUNCIUS_1610_LOG_JS[6].jd_ut, { label: "1610-01-15 19h" }),
        box: mediceanMoonsBoxHtml("padua1610"),
      };
    """)
    assert 'data-download-svg' in svgs["box"] and 'data-svg-kind="medicean"' in svgs["box"]
    for name in ("stack", "jan7", "jan13", "jan15"):
        svg = svgs[name]
        assert svg.startswith('<svg class="sidera-medicean" viewBox="0 0 640 ') and svg.endswith("</svg>")
        assert "NaN" not in svg and "undefined" not in svg and "Infinity" not in svg and not re.search(r"https?://", svg)
        assert "Ori." in svg and "Occ." in svg and 'class="m-jup"' in svg and 'class="m-star"' in svg
        root = ET.fromstring(svg)
        boxes = [_svg_text_bbox(el) for el in root.iter("text")]
        assert len(boxes) >= 12, name
        for i in range(len(boxes)):
            x0a, y0a, x1a, y1a, ta = boxes[i]
            for j in range(i + 1, len(boxes)):
                x0b, y0b, x1b, y1b, tb = boxes[j]
                overlap = (x0a < x1b and x1a > x0b) and (y0a < y1b and y1a > y0b)
                assert not overlap, (name, boxes[i], boxes[j])


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize(
    "canon",
    ["al_battani", "alfonsine_1483", "prutenic_mean", "ptolemy_almagest", "julian_quarter", "persian_shah_sindhind", "suryasiddhanta_tajika"],
)
def test_v13_revolutions_tabulated_ramc_and_classifier_parity(canon):
    from sidera.revolutions import classify_revolution_canon, tabulated_revolution_ramc

    py_tab = tabulated_revolution_ramc(82.1666667, 10, canon, lat_deg=48.0, obliquity_deg=23.5)
    py_cls = classify_revolution_canon(82.1666667, py_tab.return_ramc_deg, 10)
    js = _run_js(f"""
      const tab = tabulatedRevolutionRamcJS(82.1666667, 10, {canon!r}, {{ latDeg: 48.0, obliquityDeg: 23.5 }});
      const cls = classifyRevolutionCanonJS(82.1666667, tab.return_ramc_deg, 10);
      return {{ tab, cls }};
    """)
    for k in ("excess_per_year_deg", "total_excess_deg", "wrapped_delta_ramc_deg", "return_ramc_deg", "total_days_elapsed", "mc_deg", "asc_deg"):
        assert abs(js["tab"][k] - getattr(py_tab, k)) < 1e-8, (canon, k)
    assert js["cls"]["best_canon"] == py_cls.best_canon == canon
    assert js["cls"]["best_tradition"] == py_cls.best_tradition
    assert abs(js["cls"]["best_abs_residual_deg"] - py_cls.best_abs_residual_deg) < 1e-8
    assert abs(js["cls"]["separation_to_other_tradition_deg"] - py_cls.separation_to_other_tradition_deg) < 1e-8
    assert [r["canon"] for r in js["cls"]["rankings"]] == [r.canon for r in py_cls.rankings]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize(
    "sect,basis,starter,age",
    [
        ("diurnal", "egyptian_360", "Sun", 0.0),
        ("diurnal", "julian_365_25", "Sun", 28.5),
        ("nocturnal_deferred_nodes", "egyptian_360", "Moon", 41.25),
        ("nocturnal_embedded_nodes", "egyptian_365", "Moon", 41.25),
        ("diurnal", "egyptian_360", "ASC", 77.3),
        ("nocturnal_deferred_nodes", "julian_365_25", "Sun", 72.1),
    ],
)
def test_v13_profections_firdaria_and_valens_decennials_parity(sect, basis, starter, age):
    from sidera.revolutions import compute_firdaria, compute_profection, compute_valens_decennials

    lons = {"Sun": 308.0, "Moon": 301.0, "Mercury": 282.0, "Venus": 342.0, "Mars": 352.0, "Jupiter": 301.5, "Saturn": 280.0}
    py_pr = compute_profection(225.5, age, asc_deg=301.0, monthly_scheme="28d", daily_scheme="2.333d")
    py_fi = compute_firdaria(sect, age)
    py_va = compute_valens_decennials(lons, starter=starter, asc_deg=301.0, year_basis=basis, age_years=age)
    js = _run_js(f"""
      return {{
        pr: computeProfectionJS(225.5, {age!r}, {{ ascDeg: 301.0, monthlyScheme: "28d", dailyScheme: "2.333d" }}),
        fi: computeFirdariaJS({sect!r}, {age!r}),
        va: computeValensDecennialsJS({json.dumps(lons)}, {{ starter: {starter!r}, ascDeg: 301.0, yearBasis: {basis!r}, ageYears: {age!r} }}),
      }};
    """)
    for layer in ("annual", "annual_continuous", "monthly", "daily"):
        assert js["pr"][layer]["sign"] == getattr(py_pr, layer).sign
        assert js["pr"][layer]["house"] == getattr(py_pr, layer).house
        assert js["pr"][layer]["lord"] == getattr(py_pr, layer).lord
        assert abs(signed_diff(js["pr"][layer]["lon_deg"], getattr(py_pr, layer).lon_deg)) < 1e-8
    assert js["fi"]["scheme"] == py_fi.scheme
    assert js["fi"]["active"]["major_lord"] == py_fi.active.major_lord
    assert js["fi"]["active"]["sub_lord"] == py_fi.active.sub_lord
    assert abs(js["fi"]["active"]["age_in_cycle_years"] - py_fi.active.age_in_cycle_years) < 1e-8
    assert js["va"]["zodiacal_sequence"] == list(py_va.zodiacal_sequence)
    assert js["va"]["active"]["general_lord"] == py_va.active.general_lord
    assert js["va"]["active"]["sub_lord"] == py_va.active.sub_lord
    assert js["va"]["active"]["sub_sub_lord"] == py_va.active.sub_sub_lord
    assert abs(js["va"]["active"]["sub_sub_end_days"] - py_va.active.sub_sub_end_days) < 1e-8


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
@pytest.mark.parametrize("aspect", [0.0, 60.0, -60.0, 90.0, -90.0, 120.0, -120.0, 180.0])
def test_v13_bianchini_1495_ray_with_latitude_parity(aspect):
    from sidera.bianchini import bianchini_ray_with_latitude, exact_spherical_ray_ecliptic_intersection

    py_r = bianchini_ray_with_latitude(45.0, 5.25, aspect, phi_deg=44.8333)
    py_g = exact_spherical_ray_ecliptic_intersection(45.0, 5.25, aspect)
    js = _run_js(f"""
      return {{
        r: bianchiniRayWithLatitudeJS(45.0, 5.25, {aspect!r}, {{ phiDeg: 44.8333 }}),
        g: exactSphericalRayEclipticIntersectionJS(45.0, 5.25, {aspect!r}),
      }};
    """)
    assert js["r"]["aspect_label"] == py_r.aspect_label
    for k in ("ray_lon_deg", "ray_lat_bianchini_deg", "ray_lat_great_circle_deg", "ray_ra_deg", "ray_dec_deg", "ra_shift_deg", "ecliptic_projection_lon_deg", "ray_oa_deg", "oa_shift_deg"):
        assert abs(js["r"][k] - getattr(py_r, k)) < 1e-8, (aspect, k)
    assert js["g"]["great_circle_feasible"] == py_g.great_circle_feasible
    for k in ("ecliptic_delta_lon_deg", "ecliptic_hit_lon_deg", "longitude_shift_deg", "spherical_distance_deg"):
        assert abs(js["g"][k] - getattr(py_g, k)) < 1e-8, (aspect, k)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_v13_tab_courts_medicean_bruno_and_tab_directions_rev_bianchini_ui_xss():
    html, pure_js = _load_pure_js()
    ids = [
        "med-mode", "med-year", "med-month", "med-day", "med-hour", "ct-med-out",
        "bg-tusi-ang", "bg-pi-max", "bg-theta-app", "bg-dist-pc", "bg-moon-frac", "ct-bg-out",
        "rev-ramc", "rev-years", "rev-canon", "rev-ret-ramc", "rev-lat", "pd-rev-out",
        "rev-lon", "rev-age", "rev-sect", "rev-valens-basis", "pd-tl-out", "dir-bodies", "dir-eps",
        "bia-lon", "bia-beta", "bia-aspect", "pd-bia-out",
    ]
    for cid in ids:
        assert f'id="{cid}"' in html, f"missing v1.3 control {cid}"
    harness = (
        pure_js
        + _mock_dom_prefix(ids)
        + """
        const E = id => __els[id];
        const set = (id, v) => { E(id).value = v; };
        const payload = '<img src=x onerror="alert(1)">';
        loadMediceanPreset("padua_stack"); const medStack = E("ct-med-out").innerHTML;
        loadMediceanPreset("jan13_1610"); const medJan13 = E("ct-med-out").innerHTML;
        set("bg-tusi-ang", "45"); set("bg-pi-max", "60"); set("bg-theta-app", "120");
        set("bg-dist-pc", "1.34"); set("bg-moon-frac", "0.05");
        runCtBrunoTusi(); const bgOut = E("ct-bg-out").innerHTML;
        set("rev-valens-basis", "egyptian_360"); set("dir-eps", "23.5");
        loadRevPreset("alfonsine_10y"); const revAlf = E("pd-rev-out").innerHTML; const tlAlf = E("pd-tl-out").innerHTML;
        loadRevPreset("tajika_10y"); const revTaj = E("pd-rev-out").innerHTML;
        set("bia-lon", "15° Taurus"); set("bia-beta", "5"); set("bia-aspect", "60");
        runPdBianchini(); const biaOut = E("pd-bia-out").innerHTML;

        set("med-year", payload); runCtMedicean(); const badMed = E("ct-med-out").innerHTML;
        set("bg-dist-pc", payload); runCtBrunoTusi(); const badBg = E("ct-bg-out").innerHTML;
        set("rev-ramc", payload); runPdRevolution(); const badRev = E("pd-rev-out").innerHTML;
        set("bia-lon", payload); runPdBianchini(); const badBia = E("pd-bia-out").innerHTML;
        console.log(JSON.stringify({ medStack, medJan13, bgOut, revAlf, tlAlf, revTaj, biaOut, badMed, badBg, badRev, badBia }));
        """
    )
    res = _run_node_json(harness)
    for k in ("medStack", "medJan13", "bgOut", "revAlf", "tlAlf", "revTaj", "biaOut"):
        h = res[k]
        assert "data-copy-footnote" in h and "data-copy-latex" in h, k
        assert "NaN" not in h and "undefined" not in h and "Infinity" not in h and not re.search(r"https?://", h), k
        assert not re.search(r"<[^>]+?\bon[a-z]+\s*=", h, re.I), k
    assert 'svg class="sidera-medicean"' in res["medStack"] and "data-download-svg" in res["medStack"]
    assert "4.9876" in res["bgOut"] and "1.000 AU" in res["bgOut"]
    assert "alfonsine_1483" in res["revAlf"] and "suryasiddhanta_tajika" in res["revTaj"]
    assert "Valens Decennials" in res["tlAlf"] and "Firdāriyya" in res["tlAlf"]
    assert "2.500°" in res["biaOut"] and "Bianchini" in res["biaOut"]
    for k in ("badMed", "badBg", "badRev", "badBia"):
        assert "Error:" in res[k] and "<img" not in res[k], k
