#!/usr/bin/env python3
"""Reproducible verification of Sidera v1.1.0 modules:
  (a) 1483 Parisian Alfonsine Tables era-consistency & 1504-05-25 Cancer conjunction;
  (b) De Sphaera (Almagest II.6 Rhodes, Sacrobosco's 7 Climata, Halma 1822 Noteworthy
      Cities ~1.4x Mediterranean longitude stretch, Analemma, & 2023 9-ring Meteoroscope);
  (c) Exact Fraction-backed Babylonian System A/B arithmetic astronomy, 360 US anaphora
      rising times, and x12 vs x13 dodekatemoria;
  (d) 60/60 Open Historical Horoscope Corpus schema, paleography, and house-system audit.

Run:  PYTHONPATH=src python examples/verify_sphaera_babylonian_alfonsine.py
Exits 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import sys
from fractions import Fraction

from sidera import (
    ALFONSINE_1483_EPOCHS,
    ALFONSINE_1483_RADICES,
    BABYLONIAN_RISING_SCHEMES,
    METEOROSCOPE_RINGS,
    NOTEWORTHY_CITIES,
    PTOLEMY_OBLIQUITY_DEG,
    SACROBOSCO_SEVEN_CLIMES,
    SYSTEM_A_MODELS,
    TRADITIONS,
    ZIGZAG_SPECS,
    alfonsine_positions,
    analemma_angles,
    analyze_ptolemaic_longitude_stretch,
    babylonian_rising_times,
    city_meridian_offset,
    classify_clime,
    compare_anaphora_to_spherical,
    compare_historical_ephemerides,
    compute_sacrobosco_climes,
    dodekatemoria_12,
    dodekatemoria_13,
    fit_system_b_zigzag,
    format_lon,
    format_physical_sign,
    format_sexagesimal_rational,
    gnomon_shadows,
    identify_dodekatemoria_scheme,
    is_regular_sexagesimal,
    julday,
    latitude_from_max_daylight,
    load_corpus,
    max_daylight_hours,
    meteoroscope_ring_settings,
    parse_physical_sign,
    ptolemy_almagest_parallels,
    reciprocal_sexagesimal,
    solstitial_equinoctial_shadows,
    system_a_period,
    system_a_step_advance,
    system_b_zigzag_series,
    validate_corpus_schema,
    verify_alfonsine_era_consistency,
    verify_corpus_all,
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
    # (a) 1483 Parisian Alfonsine Tables & 1504-05-25 Cancer Conjunction
    # ------------------------------------------------------------------
    section("1. Ratdolt 1483 Parisian Alfonsine Tables (era consistency & 1504-05-25)")

    era_rep = verify_alfonsine_era_consistency()
    check(
        f"All {era_rep['tables_checked']} printed tables x 3 era pairs ({era_rep['era_pairs_checked']} checks) consistent",
        era_rep["all_passed"] and era_rep["tables_checked"] == 17 and era_rep["era_pairs_checked"] == 51,
        f"max 5/6-col residual {era_rep['max_residual_arcsec_high_precision']:.4f}\", "
        f"all {era_rep['max_residual_arcsec_all']:.4f}\"",
    )
    delta_alf = ALFONSINE_1483_EPOCHS["alfonso"].days_from_incarnation
    check(
        f"Toledo noon epoch span Incarnation -> Alfonso = {delta_alf}d (base-60 2,6,57,59)",
        delta_alf == 457079 and ALFONSINE_1483_EPOCHS["alfonso"].jdn_toledo_noon == 2178502.0,
    )
    sun_alf_deg = parse_physical_sign("1s 16;37,12,38,42")
    check(
        f"60-deg physical-sign round-trip: {format_physical_sign(sun_alf_deg, 4)}",
        abs(sun_alf_deg - 76.6201796296) < 1e-6 and len(ALFONSINE_1483_RADICES) == 17,
    )
    ident = era_rep["identities"]
    check(
        "Exact Fraction identities: Moon - Sun == Elongation & Moon + Node == Arg. Lat.",
        all(ident.values()),
    )

    jd_1504 = julday(1504, 5, 25, 12.0, calendar="julian")
    alf_1504 = alfonsine_positions(jd_1504, radix_mode="parisian_1483")
    cmp_1504 = {r["body"]: r for r in compare_historical_ephemerides(jd_1504, include_swiss=True)}
    print(
        f"    1504-05-25 12:00 UT (Julian): "
        f"Jupiter {format_lon(alf_1504['Jupiter'].lon_deg)} (d={cmp_1504['Jupiter']['alfonsine_dlon_deg']:+.2f} deg), "
        f"Saturn {format_lon(alf_1504['Saturn'].lon_deg)} (d={cmp_1504['Saturn']['alfonsine_dlon_deg']:+.2f} deg)"
    )
    check(
        "1504-05-25 Cancer Great Conjunction: Parisian 1483 Jupiter & Saturn in Cancer within 1.5 deg of sky",
        (90.0 <= alf_1504["Jupiter"].lon_deg < 120.0)
        and (90.0 <= alf_1504["Saturn"].lon_deg < 120.0)
        and abs(cmp_1504["Jupiter"]["alfonsine_dlon_deg"]) < 1.5
        and abs(cmp_1504["Saturn"]["alfonsine_dlon_deg"]) < 1.5,
        f"Almagest lags Jupiter by {cmp_1504['Jupiter']['almagest_dlon_deg']:+.2f} deg",
    )

    # ------------------------------------------------------------------
    # (b) De Sphaera, Almagest II.6, Noteworthy Cities & Meteoroscope
    # ------------------------------------------------------------------
    section("2. De Sphaera: Almagest II.6 Rhodes, Sacrobosco Climata, Cities & Meteoroscope")

    parallels = ptolemy_almagest_parallels()
    rhodes = [p for p in parallels if abs(p.max_daylight_hours - 14.5) < 1e-9][0]
    rhodes_lat = latitude_from_max_daylight(14.5, PTOLEMY_OBLIQUITY_DEG)
    rhodes_sh = solstitial_equinoctial_shadows(rhodes_lat, PTOLEMY_OBLIQUITY_DEG, gnomon_parts=60.0)
    check(
        f"Almagest II.6 sequence ({len(parallels)} parallels): Rhodes 14h30m -> phi={rhodes_lat:.3f} deg",
        len(parallels) == 39 and abs(rhodes_lat - 36.013) < 0.05 and abs(rhodes.latitude_deg - rhodes_lat) < 1e-6,
        f"60p shadows S={rhodes_sh.summer_solstice_shadow:.2f} / E={rhodes_sh.equinox_shadow:.2f} / "
        f"W={rhodes_sh.winter_solstice_shadow:.2f}",
    )

    climes = compute_sacrobosco_climes(23.56)
    cl_rhodes = classify_clime(36.0, 23.56)
    check(
        f"Sacrobosco's {len(climes)} Climata (12.75h..16.25h); 36 deg N -> {cl_rhodes.clime_name}",
        len(climes) == 7 and len(SACROBOSCO_SEVEN_CLIMES) == 7 and cl_rhodes.clime_number == 4,
    )

    stretch = analyze_ptolemaic_longitude_stretch("Alexandria")
    print(
        f"    Noteworthy Cities ({len(NOTEWORTHY_CITIES)} curated): Halma 1822 stretch (n={stretch.n_cities}) "
        f"OLS={stretch.slope:.4f}x, anchored={stretch.anchored_slope:.4f}x, R^2={stretch.r_squared:.5f}"
    )
    check(
        "Halma 1822 Noteworthy Cities Mediterranean longitude stretch ~1.4x (R^2 > 0.98)",
        len(NOTEWORTHY_CITIES) >= 36
        and 1.35 <= stretch.slope <= 1.45
        and 1.38 <= stretch.anchored_slope <= 1.46
        and stretch.r_squared > 0.98,
    )

    off = city_meridian_offset("Alexandria", "Babylon", mode="historical")
    check(
        f"Historical meridian offset Alexandria -> Babylon: dlon={off.delta_lon_deg:+.2f} deg ({off.time_offset_hms})",
        abs(off.delta_lon_deg - 18.5) < 2.0,
    )

    g12 = gnomon_shadows(30.0, gnomon_parts=12.0)
    check(
        "Gnomon shadow identity umbra_recta * umbra_versa == gnomon^2",
        abs(g12.umbra_recta * g12.umbra_versa - 144.0) < 1e-9,
    )

    ana = analemma_angles(hour_angle_deg=35.0, dec_deg=15.0, lat_deg=36.0)
    check(
        "Ptolemy Analemma 3-plane orthogonal identities (< 1e-9 deg)",
        ana.max_orthogonal_error_deg < 1e-9 and abs(ana.direction_cosine_sum - 1.0) < 1e-12,
    )

    met = meteoroscope_ring_settings(120.0, 2.5, observer_lat_deg=31.0, lst_deg=95.0, graduation_step_arcmin=10.0)
    check(
        f"Ptolemy 9-ring Meteoroscope (2023): {len(METEOROSCOPE_RINGS)} rings, round-trip < 1e-9 deg",
        len(METEOROSCOPE_RINGS) == 9
        and met.inverse_lon_error_deg < 1e-9
        and met.inverse_lat_error_deg < 1e-9
        and 5.0 <= met.multi_ring_budget_arcmin <= 15.0,
        f"budget={met.multi_ring_budget_arcmin:.2f}' at 10' graduation",
    )

    # ------------------------------------------------------------------
    # (c) Babylonian System A/B Exact Rationals, Rising Times & Dodekatemoria
    # ------------------------------------------------------------------
    section("3. Babylonian System A/B Exact Rationals, 360 US Anaphora & Dodekatemoria")

    p_sun = system_a_period(SYSTEM_A_MODELS["solar_column_b"].zones)
    p_jup = system_a_period(SYSTEM_A_MODELS["jupiter_2zone"].zones)
    p_sat = system_a_period(SYSTEM_A_MODELS["saturn_2zone"].zones)
    p_mar = system_a_period(SYSTEM_A_MODELS["mars_6zone"].zones)
    check(
        f"Exact System A rational periods: Sun={p_sun} ({format_sexagesimal_rational(p_sun)}), "
        f"Jup={p_jup}, Sat={p_sat}, Mar={p_mar}",
        p_sun == Fraction(2783, 225)
        and p_jup == Fraction(391, 36)
        and p_sat == Fraction(256, 9)
        and p_mar == Fraction(133, 18),
    )

    lon0 = Fraction(15, 1)
    # Exact period return over Pi = 2783 steps has ZERO drift!
    lon_ret = system_a_step_advance(lon0, SYSTEM_A_MODELS["solar_column_b"].zones, steps=2783)
    check(
        "System A Solar Column B zero-drift exact return after 2,783 synodic months",
        lon_ret == lon0,
    )

    lunar_spec = ZIGZAG_SPECS["lunar_b_velocity"]
    z_ser = system_b_zigzag_series(lunar_spec.m, 1, lunar_spec, 12)
    corrupted = [v for v, _ in z_ser]
    corrupted[4] = corrupted[4] + Fraction(1, 2)  # +0;30 scribal error at index 4
    z_fit = fit_system_b_zigzag(corrupted)
    check(
        f"System B Col. F exact period P={lunar_spec.period} ({format_sexagesimal_rational(lunar_spec.period)}) "
        f"& noisy tablet recovery flags exact slip index {z_fit.scribal_error_indices}",
        lunar_spec.period == Fraction(251, 18)
        and z_fit.m == lunar_spec.m
        and z_fit.M == lunar_spec.M
        and z_fit.d == lunar_spec.d
        and z_fit.scribal_error_indices == (4,),
    )

    check(
        "Base-60 regularity & reciprocal: 729 = 9^3 regular, 7 irregular",
        is_regular_sexagesimal(729)
        and not is_regular_sexagesimal(7)
        and reciprocal_sexagesimal(729)[0] == Fraction(1, 729),
    )

    for sk in ("babylon_system_a", "babylon_system_b", "alexandria_system_a"):
        sc = babylonian_rising_times(sk)
        comp = compare_anaphora_to_spherical(sk)
        check(
            f"Anaphora {sk} ({sc.ratio_label}): sums to {sum(sc.sign_times_us)} US",
            sum(sc.sign_times_us) == Fraction(360, 1) and comp.rms_residual_us < 3.0,
            f"RMS vs spherical = {comp.rms_residual_us:.2f} US",
        )

    base = Fraction(42, 1)  # 12 deg Taurus
    d12 = dodekatemoria_12(base)
    d13 = dodekatemoria_13(base)
    ident_12 = identify_dodekatemoria_scheme(base, d12)
    ident_13 = identify_dodekatemoria_scheme(base, d13)
    check(
        f"Dodekatemoria x12 ({format_lon(float(d12))}) vs x13 ({format_lon(float(d13))}): separation == deg_in_sign",
        ((d13 - d12) % 360) == Fraction(12, 1)
        and ident_12.verdict == "x12"
        and ident_13.verdict == "x13",
    )

    # ------------------------------------------------------------------
    # (d) Open Historical Horoscope Corpus Verification (>=60 charts)
    # ------------------------------------------------------------------
    section("4. Open Historical Horoscope Corpus (>=60 charts across 6 traditions)")

    records = load_corpus()
    schema_rep = validate_corpus_schema()
    ver_rep = verify_corpus_all(records)
    summ = ver_rep.summary()
    trads_present = {r.tradition for r in records}
    print(
        f"    Corpus: {summ['n_records']} charts | schema {summ['schema_ok']}/{summ['n_records']} | "
        f"paleography {summ['paleography_ok']}/{summ['n_records']} ({summ['numerals_checked']} numerals) | "
        f"audited {summ['astronomically_audited']} | lat solved {summ['latitude_solved']} | "
        f"houses ranked {summ['house_systems_ranked']}"
    )
    check(
        f"{len(records)}/{len(records)} corpus schema-valid (>=60), paleography-OK, all 6 traditions populated",
        len(records) >= 60
        and schema_rep.ok
        and ver_rep.all_schema_ok
        and ver_rep.all_paleography_ok
        and trads_present == set(TRADITIONS)
        and len(TRADITIONS) == 6,
    )
    check(
        "Multi-tradition verification depth (>=40 audited, >=20 latitude-solved, >=18 house-ranked)",
        summ["astronomically_audited"] >= 40
        and summ["latitude_solved"] >= 20
        and summ["house_systems_ranked"] >= 18,
    )

    print(f"\n{'ALL CHECKS PASSED' if not FAILS else str(len(FAILS)) + ' CHECK(S) FAILED: ' + '; '.join(FAILS)}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
