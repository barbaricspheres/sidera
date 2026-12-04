"""Tests for Sidera v0.3: historical house systems, North forensic inverter, zij engine, van Dalen LNEC, Byzantine eras, and Heilen Gold Corpus."""

from __future__ import annotations

import json
import math

import pytest
import swisseph as swe

from sidera import cli
from sidera.core import signed_diff
from sidera.ephem import julday
from sidera.eras import byzantine_to_jd, jd_to_byzantine, julian_to_jd, summarize_eras
from sidera.horoscopes import BENCHMARK_HOROSCOPES, audit_benchmark
from sidera.houses import (
    HOUSE_BENCHMARKS,
    HouseSystem,
    compute_houses,
    compute_houses_from_asc_mc,
    identify_house_system,
)
from sidera.zij import (
    BYZANTINE_PERSIAN_GLOSSARY,
    ZIJ_MODELS,
    compare_zij_solar,
    fit_obliquity_from_declinations,
    fit_solar_equation_table,
    format_sexagesimal,
    gaurico_precession_1530,
    parse_sexagesimal,
    s60,
    zij_declination,
    zij_solar_equation,
    zij_solar_position,
)


def test_all_eight_house_systems_match_swisseph_north_and_south():
    """Verify exact analytical agreement against Swiss Ephemeris across 8 systems and both hemispheres."""
    swe_codes = {
        HouseSystem.WHOLE_SIGN: b"W",
        HouseSystem.EQUAL: b"E",
        HouseSystem.PORPHYRY: b"O",
        HouseSystem.ALCABITIUS: b"B",
        HouseSystem.CAMPANUS: b"C",
        HouseSystem.REGIOMONTANUS: b"R",
        HouseSystem.PLACIDUS: b"P",
        HouseSystem.EQUATORIAL: b"X",
    }
    cases = [
        (2451545.25, 48.0, 11.5),       # Munich / Regiomontanus latitude
        (2257000.123, 52.3667, -0.18),  # Huntingdon / Cromwell latitude
        (1950000.4, 33.31, 44.37),      # Baghdad
        (2451545.75, -33.86, 151.21),   # Southern hemisphere
    ]
    for jd, lat, lon in cases:
        eps = swe.calc_ut(jd, swe.ECL_NUT)[0][0]
        _, ascmc = swe.houses_ex(jd, lat, lon, b"P")
        ramc = ascmc[2]
        for sys_enum, code in swe_codes.items():
            swe_c, _ = swe.houses_ex(jd, lat, lon, code)
            hc = compute_houses(ramc, lat, obliquity_deg=eps, system=sys_enum)
            max_err = max(abs(signed_diff(a, b)) for a, b in zip(hc.cusps, swe_c))
            assert max_err < 1e-7, f"{sys_enum.value} lat={lat} max_err={max_err}"


def test_regiomontanus_1559_prob14_and_north_forensic_inverter():
    """Verify Regiomontanus 1559 Problema XIV (p. 39) and automated house-system inversion."""
    bm = HOUSE_BENCHMARKS["regiomontanus_prob14_1559"]
    hc = compute_houses(bm["ramc_deg"], bm["latitude_deg"], bm["obliquity_deg"], HouseSystem.REGIOMONTANUS)
    # Exact match on ASC (24°14′ Vir) and H2 (17°01′ Lib), <= 2′ on H11/H12
    assert abs(signed_diff(hc.cusp(1), 150.0 + 24.0 + 14.0 / 60.0)) < 0.03
    assert abs(signed_diff(hc.cusp(2), 180.0 + 17.0 + 1.0 / 60.0)) < 0.03
    assert abs(signed_diff(hc.cusp(11), 120.0 + 1.0 + 28.0 / 60.0)) < 0.06
    assert abs(signed_diff(hc.cusp(12), 150.0 + 1.0 + 4.0 / 60.0)) < 0.06
    # Regiomontanus polar elevations at phi=48°: H11/H3 ≈ 29°02′, H12/H2 ≈ 43°53′
    assert abs(hc.poles[11] - (29.0 + 2.0 / 60.0)) < 0.03
    assert abs(hc.poles[12] - (43.0 + 53.0 / 60.0)) < 0.03

    # Forensic inverter identifies Regiomontanus #1 without being told latitude or system
    rep = identify_house_system(bm["cusps"], obliquity_deg=bm["obliquity_deg"])
    assert rep.best_match.system == HouseSystem.REGIOMONTANUS
    assert rep.best_match.rms_error_deg < 0.20
    assert abs(rep.best_match.implied_latitude_deg - 48.0) < 0.15

    # Synthetic blind identification recovers Placidus, Campanus, Alcabitius, and Porphyry from partial cusps
    for true_sys in (HouseSystem.PLACIDUS, HouseSystem.CAMPANUS, HouseSystem.ALCABITIUS, HouseSystem.PORPHYRY):
        syn = compute_houses(142.5, 45.2, obliquity_deg=23.5, system=true_sys)
        partial = {h: syn.cusp(h) for h in (1, 10, 11, 12, 2, 3)}
        inv = identify_house_system(partial, obliquity_deg=23.5)
        assert inv.best_match.system == true_sys, f"Expected {true_sys}, got {inv.best_match.system}"
        assert inv.best_match.rms_error_deg < 0.01
        assert abs(inv.best_match.implied_latitude_deg - 45.2) < 0.05


def test_placidus_poles_and_polar_latitude_guard():
    """Verify Placidian house poles (Partridge 1790 Cromwell) and polar singularity rejection."""
    hc_from = compute_houses_from_asc_mc("24°14′ Virgo", "22°49′ Gemini", obliquity_deg=23.5, system="regiomontanus")
    assert abs(hc_from.latitude_deg - 48.0) < 0.25

    crom = HOUSE_BENCHMARKS["partridge_cromwell_1599"]
    hc_p = compute_houses(crom["ramc_deg"], crom["latitude_deg"], crom["obliquity_deg"], HouseSystem.PLACIDUS)
    assert 23.0 <= hc_p.poles[11] <= 25.0
    assert 40.5 <= hc_p.poles[12] <= 42.2

    with pytest.raises(ValueError, match="polar latitude"):
        compute_houses(90.0, 72.0, obliquity_deg=23.5, system=HouseSystem.PLACIDUS)


def test_dishas_sexagesimal_parsing_formatting_and_errors():
    """Verify DISHAS semicolon-comma sexagesimal round-trips and validation."""
    rate = parse_sexagesimal("0;59,8,19,36")
    assert abs(rate - (59 / 60 + 8 / 3600 + 19 / 216000 + 36 / 12960000)) < 1e-12
    assert format_sexagesimal(rate, places=4) == "0;59,8,19,36"
    assert format_sexagesimal(-s60(2, 14, 0), places=2) == "-2;14,0"
    # Base-60 carry boundary
    assert format_sexagesimal(23.0 + 51.0 / 60.0 + 59.99 / 3600.0, places=2) == "23;52,0"
    with pytest.raises(ValueError):
        parse_sexagesimal("23;61,0")
    with pytest.raises(ValueError):
        parse_sexagesimal("not-sexagesimal")


def test_six_zij_models_1504_alfonsine_vs_almagest_and_displaced_paradosis():
    """Verify Alfonsine Tables beat unmodified Almagest by >5 deg in 1504, and Paradosis displacement."""
    jd_1504 = julday(1504, 5, 25, 12.0, calendar="julian")
    sky_sun = 73.1003
    rows = compare_zij_solar(jd_1504, reference_sky_lon=sky_sun)
    by_key = {r["model_key"]: r for r in rows}

    # Alfonsine Tables track true sky in 1504 within < 0.5°, while raw Almagest lags by > 5°
    assert abs(by_key["alfonsine_toledo"]["diff_vs_sky_deg"]) < 0.5
    assert abs(by_key["ptolemy_almagest"]["diff_vs_sky_deg"]) > 5.0

    # Ilkhani / Byzantine Paradosis displaced solar equation is strictly positive over 0..359°
    par = ZIJ_MODELS["ilkhani_paradosis"]
    for deg in range(0, 360, 5):
        eq = zij_solar_equation(float(deg), par)
        assert eq + par.displacement_deg > 0.0

    # Gaurico AD 1530 precession increment (+19°50′) and Bardi 20-term glossary
    assert abs(gaurico_precession_1530(100.0) - (119.0 + 50.0 / 60.0)) < 1e-9
    assert len(BYZANTINE_PERSIAN_GLOSSARY) == 20
    assert any("Τυβήνη" in row["greek"] for row in BYZANTINE_PERSIAN_GLOSSARY)


def test_van_dalen_lnec_cracks_battani_declination_and_displaced_solar_tables():
    """Prove LNEC recovers exact 23;35° despite 5° scribal typos and detects displaced tables."""
    eps_true = s60(23, 35)
    q = 1.0 / 60.0  # 1 arcminute rounding
    entries = []
    for lam in range(1, 91):
        dec_r = round(zij_declination(float(lam), eps_true) / q) * q
        entries.append((float(lam), dec_r))
    # Inject 2 massive scribal corruptions (5° and 3°) that corrupt ordinary LSQ
    entries[19] = (20.0, entries[19][1] + 5.0)
    entries[59] = (60.0, entries[59][1] - 3.0)

    rep = fit_obliquity_from_declinations(entries, quantum_arcmin=1.0)
    assert abs(rep.lnec_obliquity_deg - eps_true) * 60.0 < 0.3
    assert rep.lnec_exact_count == 88
    assert rep.lnec_error_count == 2
    assert rep.counts_by_class["scribal"] == 2
    assert rep.nearest_zij_models[0][0] == "battani_sabi"
    # Verify LNEC beat LSQ under scribal corruption
    assert abs(rep.lnec_obliquity_deg - eps_true) < abs(rep.lsq_obliquity_deg - eps_true)

    # Displaced Ilkhani/Paradosis eccentric solar equation table
    par = ZIJ_MODELS["ilkhani_paradosis"]
    disp_entries = [
        (float(k), round((zij_solar_equation(float(k), par) + par.displacement_deg) / q) * q)
        for k in range(0, 360, 6)
    ]
    s_rep = fit_solar_equation_table(disp_entries, quantum_arcmin=1.0)
    assert abs(s_rep.detected_displacement_deg - par.displacement_deg) < 0.05
    assert s_rep.best_method == "eccentric"
    assert abs(s_rep.lnec_max_eq_deg - par.max_solar_eq_deg) * 60.0 < 1.0
    assert s_rep.nearest_zij_models[0][0] == "ilkhani_paradosis"

    # al-Khwarizmi Sindhind method-of-sines table
    khw = ZIJ_MODELS["khwarizmi_sindhind"]
    sine_entries = [
        (float(k), round(zij_solar_equation(float(k), khw) / q) * q)
        for k in range(0, 360, 6)
    ]
    k_rep = fit_solar_equation_table(sine_entries, quantum_arcmin=1.0)
    assert k_rep.detected_displacement_deg == 0.0
    assert k_rep.best_method == "sine"
    assert abs(k_rep.lnec_max_eq_deg - khw.max_solar_eq_deg) * 60.0 < 0.5
    assert k_rep.nearest_zij_models[0][0] == "khwarizmi_sindhind"


def test_byzantine_annus_mundi_and_heilen_gold_corpus_benchmarks():
    """Verify Byzantine Annus Mundi round-trip (Bardi 2018) and Heilen's 3 ancient benchmarks."""
    # Paradosis worked epoch 25 Dec 1352 CE -> Byzantine AM 6861 (Sept 1 rollover)
    jd_1352 = julian_to_jd(1352, 12, 25, 0.0)
    byz = jd_to_byzantine(jd_1352)
    assert byz.annus_mundi == 6861
    assert abs(byzantine_to_jd(byz.annus_mundi, byz.month, byz.day, 0.0) - jd_1352) < 1e-9
    # Aug 31, 1352 is still AM 6860; Sept 1, 1352 starts AM 6861
    assert jd_to_byzantine(julian_to_jd(1352, 8, 31, 12.0)).annus_mundi == 6860
    assert jd_to_byzantine(julian_to_jd(1352, 9, 1, 12.0)).annus_mundi == 6861
    assert "byzantine" in summarize_eras(jd_1352)

    # Heilen Gold Corpus #1 benchmarks
    assert {"seyrig_gem_215", "tarutius_rome_oct754", "parilia_rome_apr753"} <= set(BENCHMARK_HOROSCOPES)
    seyrig = audit_benchmark("seyrig_gem_215")
    assert 1.0 <= seyrig.median_shift_deg <= 4.0
    parilia = audit_benchmark("parilia_rome_apr753")
    assert 15.0 <= parilia.median_shift_deg <= 17.0
    assert parilia.rms_after_median_shift_deg < 1.0
    tarutius = audit_benchmark("tarutius_rome_oct754")
    # Corrupted Taurus Sun stands > 120° away from the true Oct 754 BCE Libra Sun
    sun_row = [r for r in tarutius.planets if r.body == "Sun"][0]
    assert abs(sun_row.diff_vs_sky_deg) > 120.0


def test_cli_houses_and_zij_json(capsys):
    """Verify new v0.3 CLI subcommands emit valid JSON and exit 0."""
    for argv in (
        ["houses", "--identify", "--benchmark", "regiomontanus_prob14_1559", "--json"],
        ["houses", "--ramc", "82.1667", "--lat", "48.0", "--system", "regiomontanus", "--json"],
        ["zij", "--date", "1504-05-25", "--compare", "--json"],
        ["zij", "--sexag", "0;59,8,19,36", "--json"],
        ["zij", "--glossary", "--json"],
    ):
        rc = cli.main(argv)
        assert rc == 0
        payload = json.loads(capsys.readouterr().out)
        assert isinstance(payload, dict)
