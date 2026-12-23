#!/usr/bin/env python3
"""Reproducible verification of Sidera v1.2.0 modules:
  (a) Six-engine historical ephemeris separation (Almagest, Handy Tables,
      al-Battani Zij al-Sabi, Alfonsine 1483, Prutenic 1551, & Rudolphine/Swiss);
  (b) Planisphaerium stereographic astrolabe (r_can * r_cap == r_eq^2, almucantars,
      azimuths, unequal-hour arcs), Mercator loxodrome vs. orthodrome, Edward Wright
      (1599) meridional parts, & Mercator (1569) Chronologia historical eclipses;
  (c) Magini (1607) anomalistic 16-station Dies Critici (perigee vs. apogee shift &
      printed Venice benchmarks), al-Kindi 2^k compound degrees, Jabirian 1:3:5:8=17
      mizan al-huruf, & classical melothesia/phlebotomia;
  (d) 100/100 Open Historical Horoscope Sylloge verification across 6 traditions,
      6 categories, 4 house canons, and all 6 ephemeris engines.

Run:  PYTHONPATH=src python examples/verify_mercator_prutenic_iatro_100charts.py
Exits 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction

from sidera import (
    ALL_EPHEMERIS_ENGINES,
    BATTANI_OBLIQUITY_DEG,
    BATTANI_SUN_MAX_EQ_DEG,
    CATEGORIES,
    CHRONOLOGIA_ECLIPSE_BENCHMARKS,
    JABIR_CANONICAL_BASE,
    JABIR_MARTABA_WEIGHTS,
    MAGINI_1607_BENCHMARKS,
    TRADITIONS,
    al_battani_positions,
    al_battani_precession,
    alkindi_compound_mixture,
    alkindi_degree_from_parts,
    alkindi_ratio_from_degree,
    almagest_positions,
    analyze_mizan_word,
    astrolabe_ecliptic_circle,
    astrolabe_parallel_radii,
    astrolabe_plate_geometry,
    astrolabe_unequal_hour_circle,
    audit_all_chronologia_benchmarks,
    classify_ephemeris_tradition,
    compare_historical_ephemerides,
    compare_perigee_apogee_crises,
    compute_magini_dies_critici,
    copernican_precession_and_obliquity,
    format_lon,
    get_corpus_record,
    julday,
    load_corpus,
    loxodrome_course,
    mercator_isometric_latitude,
    orthodrome_course,
    phlebotomy_safety_audit,
    prutenic_positions,
    signed_diff,
    swiss_positions,
    validate_corpus_schema,
    verify_corpus_all,
    verify_magini_benchmark,
    wright_meridional_parts_table,
    zodiacal_melothesia,
)

FAILS: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" -- {detail}" if detail else ""))
    if not ok:
        FAILS.append(label)


def section(title: str) -> None:
    print(f"\n== {title} ==")


def _classify_corpus(chart_id: str):
    rec = get_corpus_record(chart_id)
    assert rec.julian_day_ut is not None
    obs = rec.planet_longitudes(attested_only=(rec.positions_status != "modern_reference"))
    return classify_ephemeris_tradition(rec.julian_day_ut, obs)


def main() -> int:
    # ------------------------------------------------------------------
    # (a) Six-Engine Historical Ephemeris Separation
    # ------------------------------------------------------------------
    section("1. Six-Engine Historical Ephemeris Separation (Almagest .. Rudolphine/Swiss)")

    # 1a. al-Battani Raqqa parameters & AD 882-09-19 autumnal equinox
    jd_eq_882 = julday(882, 9, 19, 1.25, calendar="julian") - 39.05 / 360.0
    bat_eq = al_battani_positions(jd_eq_882)
    alm_eq = almagest_positions(jd_eq_882)
    err_bat_eq = abs(signed_diff(bat_eq["Sun"].lon_deg, 180.0))
    err_alm_eq = abs(signed_diff(alm_eq["Sun"].lon_deg, 180.0))
    check(
        "al-Battani Zij al-Sabi obliquity 23°35', max solar eq 1°59'10\", & AD 882 equinox",
        abs(BATTANI_OBLIQUITY_DEG - (23.0 + 35.0 / 60.0)) < 1e-6
        and abs(BATTANI_SUN_MAX_EQ_DEG - (1.0 + 59.0 / 60.0 + 10.0 / 3600.0)) < 0.01
        and err_bat_eq < 0.1
        and err_alm_eq > 3.0,
        f"Battani |ΔSun|={err_bat_eq:.3f}° vs Almagest {err_alm_eq:.2f}°; prec(880)={al_battani_precession(julday(880, 3, 1, 12.0, calendar='julian')):.3f}°",
    )

    # 1b. al-Battani AD 880 7-planet sky comparison against Almagest
    jd_880 = julday(880, 3, 1, 12.0, calendar="julian")
    sw_880 = swiss_positions(jd_880)
    obs_880 = {b: sw_880[b].lon_deg for b in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")}
    rep_880 = classify_ephemeris_tradition(jd_880, obs_880)
    bat_rms_880 = rep_880.scores_by_engine["al_battani"].rms_deg
    alm_rms_880 = rep_880.scores_by_engine["almagest"].rms_deg
    check(
        "AD 880 7-planet sky: al-Battani beats unmodified Almagest by >5x",
        bat_rms_880 < 0.6 and alm_rms_880 > 3.5 and (alm_rms_880 / bat_rms_880) > 5.0,
        f"al_battani RMS={bat_rms_880:.3f}° vs almagest RMS={alm_rms_880:.3f}° ({alm_rms_880 / bat_rms_880:.1f}x)",
    )

    # 1c. Copernican / Reinhold 1551 Prutenic libration & obliquity + compare_historical_ephemerides 6 engines
    cop_1551 = copernican_precession_and_obliquity(julday(1551, 1, 1, 12.0, calendar="julian"))
    cmp_1490 = compare_historical_ephemerides(julday(1490, 5, 17, 10.9333, calendar="julian"))
    check(
        "Reinhold 1551 Copernican precession/libration/obliquity & 6-engine compare row completeness",
        23.45 < cop_1551.obliquity_deg < 23.52
        and 0.032 < cop_1551.solar_eccentricity < 0.034
        and len(cmp_1490) == 9
        and all(
            k in cmp_1490[0]
            for k in (
                "swiss_lon_deg",
                "almagest_lon_deg",
                "handy_tables_lon_deg",
                "al_battani_lon_deg",
                "alfonsine_lon_deg",
                "prutenic_lon_deg",
            )
        ),
        f"1551 true_prec={cop_1551.true_precession_deg:.3f}°, lib={cop_1551.libration_deg:+.3f}°, ε={cop_1551.obliquity_deg:.4f}°",
    )

    # 1d. Empirical 5-tradition separation on canonical historical horoscopes
    rep_ant = _classify_corpus("ptolemy_antoninus_139")
    rep_leo = _classify_corpus("byzantine_leo_i_prince_l463")
    rep_mic = _classify_corpus("gaurico_1552_michelangelo")
    rep_alb = _classify_corpus("reinhold_1551_duke_albrecht_1490")
    rep_mor = _classify_corpus("morin_maria_ludovica_1611")

    check(
        "Almagest AD 139 Antoninus chart classifies as 'almagest' #1 decisive",
        rep_ant.best_engine == "almagest" and rep_ant.best_rms_deg < 0.05 and rep_ant.confidence == "decisive",
        f"best={rep_ant.best_engine} RMS={rep_ant.best_rms_deg:.4f}° ({rep_ant.confidence})",
    )
    check(
        "Byzantine AD 463 Leo I Prince classifies as 'handy_tables' #1",
        rep_leo.best_engine == "handy_tables" and rep_leo.best_rms_deg < 0.5,
        f"best={rep_leo.best_engine} RMS={rep_leo.best_rms_deg:.3f}° vs swiss {rep_leo.scores_by_engine['swiss'].rms_deg:.2f}°",
    )
    check(
        "Gaurico 1552 Michelangelo (1475) classifies as 'alfonsine' #1 decisive",
        rep_mic.best_engine == "alfonsine" and rep_mic.best_rms_deg < 0.3 and rep_mic.confidence == "decisive",
        f"best={rep_mic.best_engine} RMS={rep_mic.best_rms_deg:.3f}° vs prutenic {rep_mic.scores_by_engine['prutenic'].rms_deg:.2f}°",
    )
    check(
        "Reinhold 1551 Duke Albrecht (1490) classifies as 'prutenic' #1 decisive",
        rep_alb.best_engine == "prutenic" and rep_alb.best_rms_deg < 0.25 and rep_alb.confidence == "decisive",
        f"best={rep_alb.best_engine} RMS={rep_alb.best_rms_deg:.3f}° vs alfonsine {rep_alb.scores_by_engine['alfonsine'].rms_deg:.3f}°",
    )
    check(
        "Morin 1661 Maria Ludovica (1611, Rudolphine era) classifies as Rudolphine/Swiss #1 (<0.15° vs Prutenic >0.3°)",
        rep_mor.best_engine in ("swiss", "rudolphine")
        and rep_mor.best_rms_deg < 0.15
        and rep_mor.scores_by_engine["prutenic"].rms_deg > 0.30,
        f"best={rep_mor.best_engine} RMS={rep_mor.best_rms_deg:.3f}° vs prutenic {rep_mor.scores_by_engine['prutenic'].rms_deg:.3f}°",
    )

    # Verify Prutenic positions directly on Tycho's 1563 Great Conjunction
    jd_1563 = julday(1563, 8, 25, 12.0, calendar="julian")
    pru_1563 = prutenic_positions(jd_1563)
    sep_1563 = abs(signed_diff(pru_1563["Jupiter"].lon_deg, pru_1563["Saturn"].lon_deg))
    check(
        "Prutenic 1551 captures Tycho's 1563-08-25 Jupiter-Saturn Great Conjunction within 0.2°",
        sep_1563 < 0.2,
        f"|Jup - Sat| = {sep_1563:.3f}° ({format_lon(pru_1563['Saturn'].lon_deg)})",
    )

    # ------------------------------------------------------------------
    # (b) Planisphaerium Astrolabe, Wright 1599, & Mercator 1569 Eclipses
    # ------------------------------------------------------------------
    section("2. Planisphaerium Astrolabe, Mercator/Wright 1599, & Chronologia Eclipses")

    par = astrolabe_parallel_radii(equator_radius=100.0, obliquity_deg=23.5)
    geom_err = abs(par.r_cancer * par.r_capricorn - par.r_equator ** 2)
    ecl = astrolabe_ecliptic_circle(equator_radius=100.0, obliquity_deg=23.5)
    plate_reichenau = astrolabe_plate_geometry(48.0, equator_radius=100.0, obliquity_deg=23.5)
    uh_reichenau = max(
        astrolabe_unequal_hour_circle(h, lat_deg=48.0, equator_radius=100.0, obliquity_deg=23.5).max_hour_angle_error_deg
        for h in range(1, 12)
    )
    check(
        "Ptolemy Planisphaerium geometric mean identity r_cancer * r_capricorn == r_equator^2",
        geom_err < 1e-11 and abs(ecl.radius - (par.r_capricorn + par.r_cancer) / 2.0) < 1e-11,
        f"|r_can*r_cap - r_eq^2| = {geom_err:.2e}; r_ecl={ecl.radius:.4f}",
    )
    check(
        "Hermannus Contractus Reichenau (48° N) 3-point unequal-hour circle accuracy < 0.2°",
        uh_reichenau < 0.20 and len(plate_reichenau.unequal_hours) == 11,
        f"max 3-point error = {uh_reichenau:.4f}° across 11 nocturnal hour curves",
    )

    iso_60 = mercator_isometric_latitude(60.0)
    wr_60 = wright_meridional_parts_table(60.0, step_arcmin=1.0)
    lox = loxodrome_course(51.43, 6.76, 40.71, -74.01)
    orth = orthodrome_course(51.43, 6.76, 40.71, -74.01)
    check(
        "Edward Wright (1599) 1' secant sum converges to exact Mercator ln tan within 0.6' at 60° N",
        abs(iso_60.scale_factor - 2.0) < 1e-9
        and abs(wr_60.error_arcmin) < 0.6
        and abs(wr_60.trapezoidal_error_arcmin) < 0.001,
        f"exact={iso_60.meridional_parts_arcmin:.4f}', Wright={wr_60.wright_parts_arcmin:.4f}' (err={wr_60.error_arcmin:+.4f}')",
    )
    check(
        "Mercator loxodrome vs. orthodrome (Duisburg -> New York) rhumb excess > 0",
        lox.distance_km > orth.distance_km and 250.0 < orth.rhumb_excess_km < 350.0,
        f"lox={lox.distance_km:.1f} km vs orth={orth.distance_km:.1f} km (+{orth.rhumb_excess_km:.1f} km / +{orth.rhumb_excess_pct:.2f}%)",
    )

    ec_audits = audit_all_chronologia_benchmarks()
    all_syzygy = all(a.syzygy_residual_deg < 1e-4 for a in ec_audits)
    all_limit = all(a.within_eclipse_limit for a in ec_audits)
    all_global = all(a.global_eclipse_occurred for a in ec_audits)
    check(
        f"All {len(ec_audits)}/{len(CHRONOLOGIA_ECLIPSE_BENCHMARKS)} Mercator 1569 Chronologia & Almagest eclipses verified",
        len(ec_audits) == 10 and all_syzygy and all_limit and all_global,
        f"max syzygy res={max(a.syzygy_residual_deg for a in ec_audits):.2e}°, visible={sum(1 for a in ec_audits if a.locally_visible)}/{len(ec_audits)}",
    )

    # ------------------------------------------------------------------
    # (c) Magini 1607 Dies Critici, al-Kindi 2^k, & Jabirian 1:3:5:8=17
    # ------------------------------------------------------------------
    section("3. Magini 1607 Dies Critici, al-Kindi 2^k Pharmacology, & Jabirian Mizan")

    pa = compare_perigee_apogee_crises()
    sched_1606 = compute_magini_dies_critici(julday(1606, 1, 1, 11.0, calendar="gregorian"), tz_hours=1.0)
    bv_1606 = verify_magini_benchmark("magini_1607_book1_1606_jan_01")
    all_magini_ok = all(
        abs(verify_magini_benchmark(b.benchmark_id).moon_onset_diff_deg) < 1.2 for b in MAGINI_1607_BENCHMARKS
    )
    check(
        "Magini 1607 16-station anomalistic lunar bisection (<1e-5°) & perigee/apogee Day-7 spread > 24h",
        len(sched_1606.stations) == 16
        and max(abs(st.angular_residual_deg) for st in sched_1606.stations) < 1e-5
        and pa.day7_spread_hours > 24.0
        and pa.day14_spread_hours > 36.0,
        f"Day-7 spread={pa.day7_spread_hours:+.2f}h ({pa.day7_perigee_days:.3f}d vs {pa.day7_apogee_days:.3f}d), Day-14={pa.day14_spread_hours:+.2f}h",
    )
    check(
        f"Magini 1607 Venice printed benchmarks ({len(MAGINI_1607_BENCHMARKS)}/4 onset < 1.2°, Book I Cap. IX RMS < 1.5h)",
        all_magini_ok and bv_1606.rms_station_timing_diff_hours is not None and bv_1606.rms_station_timing_diff_hours < 1.5,
        f"1606-01-01 onset Δ={bv_1606.moon_onset_diff_deg:+.3f}°, 8-station RMS={bv_1606.rms_station_timing_diff_hours:.2f}h",
    )

    # al-Kindi 2^k law & compound mixture
    ratios_ok = [alkindi_ratio_from_degree(k) for k in range(5)] == [
        Fraction(1), Fraction(2), Fraction(4), Fraction(8), Fraction(16)
    ]
    ak_deg3 = alkindi_degree_from_parts(8, 1)
    mix = alkindi_compound_mixture([{"name": "A", "hot": 4, "cold": 1}, {"name": "B", "hot": 1, "cold": 4}])
    check(
        "al-Kindi De gradibus 2^k geometric law (1:1..16:1) & temperate compounding cancellation",
        ratios_ok
        and ak_deg3.degree == 3
        and abs(ak_deg3.signed_log2_degree - 3.0) < 1e-12
        and mix.hot_cold.degree == 0
        and math.isclose(float(mix.hot_cold.ratio), 1.0, abs_tol=1e-12),
        f"deg3={ak_deg3.summary}; symmetric mix ratio={mix.hot_cold.ratio}",
    )

    # Jabirian mizan 1:3:5:8 = 17 conservation + classical melothesia/phlebotomia
    mz_gold = analyze_mizan_word("ذهب")
    mel_aries = zodiacal_melothesia(15.0)
    phl_check = phlebotomy_safety_audit(julday(1606, 1, 1, 11.0, calendar="gregorian"), "kidneys", tz_hours=1.0)
    check(
        "Jabirian 1:3:5:8 == 17 mizan al-huruf manifest+latent conservation (ذهب gold) & melothesia",
        JABIR_MARTABA_WEIGHTS == (1, 3, 5, 8)
        and sum(JABIR_MARTABA_WEIGHTS) == JABIR_CANONICAL_BASE == 17
        and mz_gold.hot_cold_axis_total == mz_gold.base_total
        and mz_gold.dry_moist_axis_total == mz_gold.base_total
        and mel_aries.sign == "Aries"
        and phl_check.moon_sign == "Libra"
        and phl_check.moon_sign_contraindicated is True,
        f"gold manifest={float(mz_gold.manifest_total):g}, latent={float(mz_gold.latent_total):g}, base={float(mz_gold.base_total):g}; Libra Moon blocks kidneys",
    )

    # ------------------------------------------------------------------
    # (d) 100/100 Open Historical Horoscope Sylloge Verification
    # ------------------------------------------------------------------
    section("4. Open Historical Horoscope Sylloge (100/100 charts, 6 traditions, 6 engines)")

    records = load_corpus()
    schema_rep = validate_corpus_schema()
    ver_rep = verify_corpus_all(records)
    summ = ver_rep.summary()
    trads_present = {r.tradition for r in records}
    cats_present = {r.category for r in records}
    ephem_counts = summ["ephemeris_best_counts"]
    house_counts = summ["house_best_counts"]

    print(
        f"    Sylloge: {summ['n_records']} charts | schema {summ['schema_ok']}/{summ['n_records']} | "
        f"paleography {summ['paleography_ok']}/{summ['n_records']} ({summ['numerals_checked']} numerals) | "
        f"audited {summ['astronomically_audited']} | lat solved {summ['latitude_solved']} | "
        f"houses ranked {summ['house_systems_ranked']} | ephem classified {summ['ephemeris_classified']}"
    )
    print(f"    Ephemeris winners : {ephem_counts}")
    print(f"    House canon winners: {house_counts}")

    check(
        "Open Sylloge (>=100 charts) schema-valid, 100% paleography-OK, all 6 traditions & 6 categories populated",
        len(records) >= 100
        and schema_rep.ok
        and ver_rep.all_schema_ok
        and ver_rep.all_paleography_ok
        and trads_present == set(TRADITIONS)
        and cats_present == set(CATEGORIES),
    )
    check(
        "All ephemeris engines & all 4 house canons populated in live Sylloge verification",
        set(ephem_counts.keys()) == set(ALL_EPHEMERIS_ENGINES)
        and all(v >= 1 for v in ephem_counts.values())
        and summ["ephemeris_classified"] >= 60
        and summ["house_systems_ranked"] >= 40
        and {"regiomontanus", "placidus", "alcabitius", "campanus"}.issubset(house_counts.keys()),
    )

    print(f"\n{'ALL CHECKS PASSED' if not FAILS else str(len(FAILS)) + ' CHECK(S) FAILED: ' + '; '.join(FAILS)}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
