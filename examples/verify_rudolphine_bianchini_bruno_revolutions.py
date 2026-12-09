#!/usr/bin/env python3
"""Reproducible verification of Sidera v1.3.0 modules:
  (a) Eight-engine historical ephemeris suite: Toledan Tables (1080, Thabit pure
      trepidation +/-10°45') and Kepler's Tabulae Rudolphinae (1627, elliptical
      orbits, 1590 Maestlin Mars-Venus occultation, Astronomia Nova Mars ~8'
      vicarious-vs-ellipse octant proof, Tycho lunar variation, & Morin 1661
      Rudolphine forensic separation);
  (b) Giovanni Bianchini (1495, Venice): 8th-sphere precession & variable
      obliquity, planetary rays cum latitudine (beta * cos theta & exact
      spherical intersection), double-entry bilinear accuracy (<1'), 2-D
      mixed-difference (Delta^2_xy) localization of genuine 1495 Bevilaqua
      printer errata, and all 4/4 Ferrara court benchmarks;
  (c) Al-Tusi / Copernicus III.4 rectilinear libration (|y| < 1e-15), Tycho
      Brahe's giant-star parallax paradox vs. Giordano Bruno's De immenso (1591)
      exoplanet optical glare proof, Galileo's 1610 Sidereus Nuncius lunar
      mountain altitude (>4 Italian miles), and 8/8 Padua Jan 7-15, 1610
      Medicean satellite configurations;
  (d) Historical solar revolutions (exact Fraction fadl al-dawr = 360*(Y-365)
      across all 7 tropical & sidereal canons, forensic revolution classifier,
      exact Swiss Ephemeris solar returns), classical profections, 75-yr
      diurnal & nocturnal firdariyya, and Vettius Valens 129-month decennials;
  (e) 125/125 Open Historical Horoscope Sylloge verification across all 6
      traditions, 6 categories, 4 house canons, and all 8 ephemeris engines.

Run:  PYTHONPATH=src python examples/verify_rudolphine_bianchini_bruno_revolutions.py
Exits 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction

from sidera import (
    ALL_EPHEMERIS_ENGINES,
    BIANCHINI_1495_PROPORTIONUM_SLICE,
    CANON_KEYS,
    CATEGORIES,
    EXCESS_OF_REVOLUTION_CANONS,
    FIRDARIA_CYCLE_YEARS,
    TOLEDAN_TREPIDATION_MAX_DEG,
    TRADITIONS,
    URANIBORG_EAST_LON_DEG,
    VALENS_DECENNIAL_MONTHS,
    VALENS_MINOR_YEARS_MONTHS,
    almagest_positions,
    audit_all_ferrara_benchmarks,
    audit_double_entry_table,
    audit_sidereus_nuncius_log,
    bianchini_aspect_table,
    bianchini_precession_obliquity,
    bianchini_ray_latitude,
    bianchini_ray_with_latitude,
    bruno_exoplanet_visibility,
    classify_ephemeris_tradition,
    classify_revolution_canon,
    compare_historical_ephemerides,
    compute_firdaria,
    compute_profection,
    compute_valens_decennials,
    copernicus_obliquity_libration,
    exact_solar_return,
    exact_spherical_ray_ecliptic_intersection,
    format_lon,
    galileo_lunar_mountain_height,
    get_corpus_record,
    julday,
    kepler_mars_vicarious_vs_ellipse,
    load_corpus,
    medicean_moons_elongations,
    rudolphine_positions,
    signed_diff,
    solve_kepler_equation,
    swiss_positions,
    tabulated_revolution_ramc,
    toledan_positions,
    toledan_trepidation,
    toledan_trepidation_equation,
    tusi_couple_state,
    tycho_star_diameter_paradox,
    validate_corpus_schema,
    verify_corpus_all,
    verify_tusi_couple_exactness,
)

FAILS: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" -- {detail}" if detail else ""))
    if not ok:
        FAILS.append(label)


def section(title: str) -> None:
    print(f"\n== {title} ==")


def main() -> int:
    # ------------------------------------------------------------------
    # (a) 8-Engine Ephemeris Suite: Toledan 1080 & Kepler Rudolphine 1627
    # ------------------------------------------------------------------
    section("1. Eight-Engine Ephemeris Suite (Toledan 1080, Kepler Rudolphine 1627 & Mars 8' Proof)")

    # 1a. Thabit ibn Qurra pure trepidation (+/-10°45', zero linear term) & AD 1080 sky
    max_trep = toledan_trepidation_equation(90.0)
    min_trep = toledan_trepidation_equation(270.0)
    jd_1080 = julday(1080, 6, 1, 12.0, calendar="julian")
    tol_tr_1080 = toledan_trepidation(jd_1080)
    sw_1080 = swiss_positions(jd_1080)
    tol_1080 = toledan_positions(jd_1080)
    alm_1080 = almagest_positions(jd_1080)
    tol_sun_err = abs(signed_diff(tol_1080["Sun"].lon_deg, sw_1080["Sun"].lon_deg))
    alm_sun_err = abs(signed_diff(alm_1080["Sun"].lon_deg, sw_1080["Sun"].lon_deg))
    check(
        "Toledan 1080 Thabit pure trepidation (+/-10°45', linear=0) & AD 1080 solar accuracy",
        abs(max_trep - TOLEDAN_TREPIDATION_MAX_DEG) < 1e-6
        and abs(min_trep + TOLEDAN_TREPIDATION_MAX_DEG) < 1e-6
        and tol_tr_1080.linear_deg == 0.0
        and 7.0 < tol_tr_1080.total_deg < 7.5
        and tol_sun_err < 0.20
        and alm_sun_err > 4.0,
        f"trep(90°)=+{max_trep:.4f}°, trep(1080)=+{tol_tr_1080.total_deg:.3f}°, |ΔSun|={tol_sun_err:.3f}° vs Almagest {alm_sun_err:.2f}°",
    )

    # 1b. Kepler equation Newton-Raphson convergence & Mars ~8' Astronomia Nova octant proof
    sol_hi = solve_kepler_equation(45.0, 0.95)
    mv_45 = kepler_mars_vicarious_vs_ellipse(45.0)
    mv_135 = kepler_mars_vicarious_vs_ellipse(135.0)
    check(
        "Kepler equation convergence (<1e-13 rad) & Mars Astronomia Nova ~8' octant discrepancy",
        sol_hi.residual_rad < 1e-13
        and mv_45.kepler_residual_rad < 1e-13
        and 7.9 < abs(mv_45.bisected_minus_vicarious_arcmin) < 8.2
        and 8.5 < abs(mv_45.bisected_minus_ellipse_arcmin) < 9.1
        and abs(mv_45.vicarious_minus_ellipse_arcmin) < 1.2
        and abs(mv_135.lunula_circle_minus_ellipse_arcmin) > 7.0,
        f"M=45°: bis-vic={mv_45.bisected_minus_vicarious_arcmin:+.3f}', bis-ell={mv_45.bisected_minus_ellipse_arcmin:+.3f}', vic-ell={mv_45.vicarious_minus_ellipse_arcmin:+.3f}'",
    )

    # 1c. Kepler 1627 Praecepta pp. 68-69 Maestlin Mars-Venus occultation (1590-10-03 05:00 Jul Uraniborg)
    jd_1590 = julday(1590, 10, 3, 5.0, calendar="julian") - URANIBORG_EAST_LON_DEG / 360.0
    rud_1590 = rudolphine_positions(jd_1590)
    err_sun_arcsec = abs(signed_diff(rud_1590["Sun"].lon_deg, 199.0 + 21.0 / 60.0 + 47.0 / 3600.0)) * 3600.0
    err_mars_arcsec = abs(signed_diff(rud_1590["Mars"].lon_deg, 165.0 + 31.0 / 60.0 + 12.0 / 3600.0)) * 3600.0
    err_ven_arcsec = abs(signed_diff(rud_1590["Venus"].lon_deg, 165.0 + 27.0 / 60.0 + 14.0 / 3600.0)) * 3600.0
    check(
        "Kepler 1627 Praecepta pp. 68-69 worked example (1590-10-03 Maestlin occultation < 15\")",
        err_sun_arcsec < 10.0 and err_mars_arcsec < 15.0 and err_ven_arcsec < 10.0,
        f"|ΔSun|={err_sun_arcsec:.1f}\", |ΔMars|={err_mars_arcsec:.1f}\", |ΔVenus|={err_ven_arcsec:.1f}\"",
    )

    # 1d. 8-engine comparison row completeness & Morin 1661 Richelieu ranking 'rudolphine' #1
    cmp_1638 = compare_historical_ephemerides(julday(1638, 9, 5, 11.1833, calendar="gregorian"))
    rec_rich = get_corpus_record("morin_1661_richelieu")
    assert rec_rich.julian_day_ut is not None
    rep_rich = classify_ephemeris_tradition(rec_rich.julian_day_ut, rec_rich.planet_longitudes(attested_only=True))
    check(
        "All 8 engines present in compare_historical_ephemerides & Morin 1661 Richelieu ranks 'rudolphine' #1",
        len(ALL_EPHEMERIS_ENGINES) == 8
        and len(cmp_1638) == 9
        and all(f"{e}_lon_deg" in cmp_1638[0] for e in ALL_EPHEMERIS_ENGINES)
        and rep_rich.best_engine == "rudolphine"
        and rep_rich.best_rms_deg < 0.10,
        f"Richelieu best={rep_rich.best_engine} RMS={rep_rich.best_rms_deg:.4f}° vs swiss {rep_rich.scores_by_engine['swiss'].rms_deg:.4f}°",
    )

    # ------------------------------------------------------------------
    # (b) Giovanni Bianchini (1495, Venice) Precession, Rays & 2-D Forensics
    # ------------------------------------------------------------------
    section("2. Giovanni Bianchini (1495) Precession, Radiatio cum Latitudine & 2-D Δ²_xy Forensics")

    prec_1446 = bianchini_precession_obliquity(1446.449)
    beta_in = 4.0
    cos_ok = (
        math.isclose(bianchini_ray_latitude(beta_in, 0.0), 4.0, abs_tol=1e-12)
        and math.isclose(bianchini_ray_latitude(beta_in, 60.0), 2.0, abs_tol=1e-12)
        and math.isclose(bianchini_ray_latitude(beta_in, 90.0), 0.0, abs_tol=1e-12)
        and math.isclose(bianchini_ray_latitude(beta_in, 120.0), -2.0, abs_tol=1e-12)
        and math.isclose(bianchini_ray_latitude(beta_in, 180.0), -4.0, abs_tol=1e-12)
    )
    ray_60 = bianchini_ray_with_latitude(120.0, 4.0, 60.0)
    sph_90 = exact_spherical_ray_ecliptic_intersection(120.0, 4.0, 90.0)
    sph_180 = exact_spherical_ray_ecliptic_intersection(120.0, 4.0, 180.0)
    tbl_60 = bianchini_aspect_table(60.0)
    check(
        "Bianchini 1495 β cos(θ) ray law, orthogonal ±90° pole, & double-entry bilinear accuracy < 1'",
        cos_ok
        and abs(ray_60.bianchini_vs_great_circle_lat_arcmin) < 0.3
        and abs(sph_90.ecliptic_delta_lon_deg - 90.0) < 1e-12
        and sph_180.great_circle_feasible is False
        and tbl_60.bilinear_accuracy is not None
        and tbl_60.bilinear_accuracy.max_error_arcmin < 1.0
        and 23.45 < prec_1446.obliquity_variable_deg < 23.88,
        f"1446 solar apogee={format_lon(prec_1446.solar_apogee_deg)}, table max bilinear err={tbl_60.bilinear_accuracy.max_error_arcmin:.3f}'",
    )

    sl = BIANCHINI_1495_PROPORTIONUM_SLICE
    rep_2d = audit_double_entry_table(sl["grid"], sl["row_args"], sl["col_args"], min_abs_error=0.05)
    found_2d = sorted((a.row_arg, a.col_arg) for a in rep_2d.anomalies)
    ferrara_audits = audit_all_ferrara_benchmarks()
    check(
        "2-D mixed-difference (Δ²_xy) catches 2/2 real 1495 Bevilaqua typos & all 4/4 Ferrara benchmarks pass",
        found_2d == [(22.0, 18.0), (29.0, 11.0)]
        and len(ferrara_audits) == 4
        and all(a.passed for a in ferrara_audits),
        f"localized cells={found_2d}; Ferrara benchmarks={sum(a.passed for a in ferrara_audits)}/{len(ferrara_audits)}",
    )

    # ------------------------------------------------------------------
    # (c) Tusi Couple, Bruno De Immenso (1591) & Galileo Sidereus Nuncius (1610)
    # ------------------------------------------------------------------
    section("3. Al-Tusi / Copernicus III.4, Giordano Bruno (1591) & Galileo (1610)")

    tusi_ex = verify_tusi_couple_exactness(1.0)
    tusi_st = tusi_couple_state(60.0, 1.0)
    cop_ob = copernicus_obliquity_libration(0.0)
    check(
        "Al-Tusi / Copernicus III.4 rectilinear libration exactness (max |y| < 1e-15 across 360°)",
        tusi_ex.exact_within_tol
        and tusi_ex.max_lateral_y < 1e-15
        and abs(tusi_st.x - 1.0) < 1e-15
        and abs(cop_ob.obliquity_deg - (23.0 + 52.0 / 60.0)) < 1e-9,
        f"max |y|={tusi_ex.max_lateral_y:.2e}, copernicus max ε={cop_ob.obliquity_deg:.4f}°",
    )

    tycho = tycho_star_diameter_paradox(60.0, 120.0)
    bruno_ac = bruno_exoplanet_visibility(1.34)
    bruno_tycho = bruno_exoplanet_visibility(distance_au=3438.0)
    check(
        "Tycho giant-star paradox (R_star >= 1.0 AU) & Bruno De immenso exoplanet glare-merging proof",
        tycho.min_distance_au > 3437.0
        and tycho.implied_star_radius_au >= 1.0
        and tycho.exceeds_earth_orbit_radius is True
        and bruno_ac.max_angular_separation_arcsec < 1.0
        and bruno_ac.flux_contrast < 1e-9
        and bruno_ac.naked_eye_visible is False
        and bruno_tycho.merged_in_naked_eye_glare is True,
        f"Tycho R_star={tycho.implied_star_radius_au:.3f} AU ({tycho.implied_star_radius_solar:.1f} R_sun); Bruno 1.34pc sep={bruno_ac.max_angular_separation_arcsec:.3f}\", C={bruno_ac.flux_contrast:.2e}",
    )

    lm = galileo_lunar_mountain_height(0.05)
    padua = audit_sidereus_nuncius_log()
    jan15 = medicean_moons_elongations(julday(1610, 1, 15, 19.0, calendar="gregorian"))
    check(
        "Galileo 1610 lunar mountain (>4 Italian mi) & 8/8 Padua Jan 7-15 Medicean observations matched",
        abs(lm.height_italian_miles - 4.987562) < 1e-4
        and lm.exceeds_four_italian_miles is True
        and padua.entries_checked == 8
        and padua.all_sides_match is True
        and padua.all_apparent_counts_match is True
        and padua.max_laplace_residual_deg < 0.05
        and len(jan15.west_moons) == 4,
        f"H={lm.height_italian_miles:.4f} mi ({lm.height_iau_km:.2f} km IAU); Padua={padua.sides_matched}/{padua.entries_checked} sides, {padua.apparent_counts_matched}/{padua.entries_checked} counts",
    )

    # ------------------------------------------------------------------
    # (d) Solar Revolutions (Fadl al-dawr), Profections, Firdaria & Valens Decennials
    # ------------------------------------------------------------------
    section("4. Solar Revolutions (Fadl al-dawr), Profections, Firdaria & Valens 129m Decennials")

    excess_id_ok = all(
        c.excess_exact_deg == (c.year_length_exact - 365) * 360
        for c in EXCESS_OF_REVOLUTION_CANONS.values()
    )
    tab_alf = tabulated_revolution_ramc(100.0, 10, canon="alfonsine_1483")
    tab_taj = tabulated_revolution_ramc(100.0, 10, canon="suryasiddhanta_tajika")
    cls_alf = classify_revolution_canon(100.0, tab_alf.return_ramc_deg, 10)
    cls_taj = classify_revolution_canon(100.0, tab_taj.return_ramc_deg, 10)
    sr_exact = exact_solar_return(julday(1475, 3, 6, 1.5, calendar="julian"), 10, 43.63, 11.98)
    gulf_10yr = abs(signed_diff(tab_taj.return_ramc_deg, tab_alf.return_ramc_deg))
    check(
        "All 7 fadl al-dawr canons exact 360*(Y-365), tropical vs sidereal classifier & exact solar return",
        len(CANON_KEYS) == 7
        and excess_id_ok
        and cls_alf.best_canon == "alfonsine_1483"
        and cls_taj.best_canon == "suryasiddhanta_tajika"
        and 55.0 < gulf_10yr < 62.0
        and abs(sr_exact.sun_residual_deg) < 1e-7,
        f"10-yr Alfonsine vs Tajika gulf={gulf_10yr:.2f}°; exact solar return Sun res={sr_exact.sun_residual_deg:.2e}°",
    )

    prof = compute_profection("15° Scorpio", 12.25)
    f_day = compute_firdaria("diurnal", age_years=25.0)
    f_noc1 = compute_firdaria("nocturnal_deferred_nodes", age_years=25.0)
    f_noc2 = compute_firdaria("nocturnal_embedded_nodes", age_years=40.0)
    valens = compute_valens_decennials(
        {"Sun": 308.0, "Moon": 301.0, "Mercury": 312.0, "Venus": 342.0, "Mars": 316.0, "Jupiter": 317.0, "Saturn": 286.0},
        starter="Sun",
        age_years=15.0,
    )
    valens_subsub_sum = sum(
        ss.duration_months_exact
        for gp in valens.periods
        for sp in gp.sub_periods
        for ss in sp.sub_sub_periods
    )
    check(
        "Profections, 75-yr Firdaria (diurnal + 2 nocturnal variants), & Valens 129-month exact conservation",
        prof.annual.sign == "Scorpio"
        and prof.annual.lord == "Mars"
        and sum(p.duration_years for p in f_day.periods) == FIRDARIA_CYCLE_YEARS == 75
        and sum(p.duration_years for p in f_noc1.periods) == 75
        and sum(p.duration_years for p in f_noc2.periods) == 75
        and f_noc2.active is not None
        and f_noc2.active.major_lord == "NorthNode"
        and sum(VALENS_MINOR_YEARS_MONTHS.values()) == VALENS_DECENNIAL_MONTHS == 129
        and valens_subsub_sum == Fraction(7 * 129, 1)
        and valens.active is not None,
        f"prof(12.25)={prof.annual.sign}/{prof.annual.lord}; Firdaria 75y OK; Valens L1/L2/L3={valens.active.general_lord}/{valens.active.sub_lord}/{valens.active.sub_sub_lord}",
    )

    # ------------------------------------------------------------------
    # (e) 125-Chart Open Historical Horoscope Sylloge (6 Traditions, 8 Engines)
    # ------------------------------------------------------------------
    section("5. Open Historical Horoscope Sylloge (125/125 Charts, 6 Traditions, 8 Ephemeris Engines)")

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
        "125/125 Sylloge schema-valid, 125/125 paleography-OK, all 6 traditions & 6 categories populated",
        len(records) == 125
        and schema_rep.ok
        and ver_rep.all_schema_ok
        and ver_rep.all_paleography_ok
        and trads_present == set(TRADITIONS)
        and cats_present == set(CATEGORIES),
    )
    check(
        "All 8 ephemeris engines & all 4 house canons populated in live 125-chart verification",
        set(ephem_counts.keys()) == set(ALL_EPHEMERIS_ENGINES)
        and all(v >= 1 for v in ephem_counts.values())
        and summ["ephemeris_classified"] >= 80
        and summ["house_systems_ranked"] >= 50
        and {"regiomontanus", "placidus", "alcabitius", "campanus"}.issubset(house_counts.keys()),
    )

    print(f"\n{'ALL CHECKS PASSED' if not FAILS else str(len(FAILS)) + ' CHECK(S) FAILED: ' + '; '.join(FAILS)}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
