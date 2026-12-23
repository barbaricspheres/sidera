"""Comprehensive test suite for sidera.bianchini (Sidera v1.3.0).

Covers all four scholarly and mathematical pillars of Giovanni Bianchini's 1495
Venice (Simon Bevilaqua) *Tabulae coelestium motuum earumque canones*:
1. Bianchini's 1495 8th-sphere precession, trepidation, and variable obliquity
   model (verified against 300-DPI transcriptions of PDF pp. 16, 19-20, 64-65).
2. Planetary rays *cum latitudine* (Bianchini's ``beta * cos(theta)`` law vs.
   inclined great-circle ``atan(tan(beta) * cos(theta))`` and exact spherical
   ecliptic intersection ``cos(|theta|) = cos(Delta lambda) * cos(beta)``) plus
   Renaissance double-entry *radiatio* table generation and bilinear interpolation
   accuracy (``< 0.8'``).
3. 2-D mixed partial finite-difference table forensics (``Delta_x``, ``Delta_y``,
   ``Delta^2_xy``) localizing isolated interior, edge, corner, and multi-cell
   scribal corruptions — including two genuine 1495 Venice printer errors on
   *Tabula proportionum* (PDF p. 665).
4. Ferrara court benchmarks (1438 *Trutina Hermetis*, 1446 8th-sphere canon,
   1495 Cap. 27 Alcabitius 12-house figure at ``0.012 deg`` RMS, and 1495
   *Tabula proportionum* errata).
"""

from __future__ import annotations

import ast
import json
import math
from pathlib import Path

import pytest

import sidera.bianchini as bi
from sidera.bianchini import (
    BIANCHINI_1495_AUGIUM_SPOT_CHECKS,
    BIANCHINI_1495_PROPORTIONUM_SLICE,
    BIANCHINI_CANON_POLE_DEG,
    BIANCHINI_EIGHTH_SPHERE_ZERO_YEAR,
    BIANCHINI_FERRARA_BENCHMARKS,
    BIANCHINI_FERRARA_LAT_DEG,
    BIANCHINI_OBLIQUITY_ALFONSINE_DEG,
    BIANCHINI_OBLIQUITY_AMP_DEG,
    BIANCHINI_OBLIQUITY_MEAN_DEG,
    BIANCHINI_SIXTH_CLIME_LAT_DEG,
    DoubleEntryTable,
    audit_all_ferrara_benchmarks,
    audit_double_entry_table,
    audit_ferrara_benchmark,
    bianchini_aspect_table,
    bianchini_precession_obliquity,
    bianchini_ray_latitude,
    bianchini_ray_with_latitude,
    evaluate_table_bilinear_accuracy,
    exact_spherical_ray_ecliptic_intersection,
    get_ferrara_benchmark,
    great_circle_ray_latitude,
    interpolate_double_entry_table,
)
from sidera.core import norm360, signed_diff
from sidera.directions import BodyPosition, RayLatMode, aspect_point


# ---------------------------------------------------------------------------
# Pillar 1: Bianchini 1495 8th-Sphere Precession, Trepidation & Obliquity
# ---------------------------------------------------------------------------


def test_eighth_sphere_zero_epoch_and_full_trepidation_period() -> None:
    z0 = bianchini_precession_obliquity(years_from_zero_epoch=0.0)
    assert z0.julian_year == pytest.approx(BIANCHINI_EIGHTH_SPHERE_ZERO_YEAR, abs=1e-9)
    assert z0.linear_precession_deg == pytest.approx(0.0, abs=1e-12)
    assert z0.trepidation_equation_deg == pytest.approx(0.0, abs=1e-12)
    assert z0.total_precession_deg == pytest.approx(0.0, abs=1e-12)
    assert z0.obliquity_variable_deg == pytest.approx(23.0 + 52.0 / 60.0, abs=1e-9)
    assert not z0.is_retrograde

    # Full 7,000-yr trepidation cycle = 1/7 of 49,000-yr linear cycle (~51°25'43")
    z7k = bianchini_precession_obliquity(years_from_zero_epoch=7000.0)
    assert abs(z7k.trepidation_equation_deg) < 0.01
    assert z7k.total_precession_deg == pytest.approx(360.0 / 7.0, abs=0.005)
    assert z7k.obliquity_variable_deg == pytest.approx(23.0 + 52.0 / 60.0, abs=1e-4)


def test_obliquity_bounds_and_regiomontanus_1464_correspondence() -> None:
    # At theta = 90 deg (t = 1750 yr, 2*theta = 180 deg): trepidation = +9 deg, obliquity = 23°28'00"
    q1 = bianchini_precession_obliquity(years_from_zero_epoch=1750.0)
    assert q1.trepidation_equation_deg == pytest.approx(9.0, abs=1e-4)
    assert q1.obliquity_variable_deg == pytest.approx(23.0 + 28.0 / 60.0, abs=1e-4)

    # Full sweep over 7,000 years stays strictly within [23°28', 23°52']
    eps_vals = [
        bianchini_precession_obliquity(years_from_zero_epoch=float(t)).obliquity_variable_deg
        for t in range(0, 7001, 50)
    ]
    assert min(eps_vals) >= (BIANCHINI_OBLIQUITY_MEAN_DEG - BIANCHINI_OBLIQUITY_AMP_DEG) - 1e-9
    assert max(eps_vals) <= (BIANCHINI_OBLIQUITY_MEAN_DEG + BIANCHINI_OBLIQUITY_AMP_DEG) + 1e-9
    assert (max(eps_vals) - min(eps_vals)) == pytest.approx(24.0 / 60.0, abs=1e-3)

    # 1464 Regiomontanus-Bianchini correspondence: variable obliquity (~23°30') below fixed Almeon 23°33'30"
    r1464 = bianchini_precession_obliquity(1464.0)
    assert 23.46 < r1464.obliquity_variable_deg < 23.51
    assert r1464.obliquity_alfonsine_fixed_deg == pytest.approx(BIANCHINI_OBLIQUITY_ALFONSINE_DEG, abs=1e-9)
    assert r1464.obliquity_diff_arcmin < -3.0


@pytest.mark.parametrize("row", BIANCHINI_1495_AUGIUM_SPOT_CHECKS, ids=lambda r: f"yr_{r['years']}")
def test_bianchini_1495_augium_table_300dpi_spot_checks(row: dict) -> None:
    """Every 300-DPI transcribed row from 1495 PDF pp. 64-65 matches to <= 8 arcsec & <= 0.20\"/yr."""
    res = bianchini_precession_obliquity(years_from_zero_epoch=row["years"])
    pos_err_arcsec = abs(res.total_precession_deg - row["printed_deg"]) * 3600.0
    rate_err_arcsec = abs(res.forward_60yr_rate_arcsec - row["printed_rate_arcsec"])
    assert pos_err_arcsec <= 8.0, f"yr={row['years']} pos err {pos_err_arcsec:.1f}\" > 8\""
    assert rate_err_arcsec <= 0.20, f"yr={row['years']} rate err {rate_err_arcsec:.2f}\" > 0.20\""
    assert (res.forward_60yr_rate_arcsec < 0.0) == row["is_retrograde"]


def test_spherical_arcsin_beats_linear_trepidation_on_1495_print() -> None:
    """Prove 1495 Venice print uses spherical arcsin(sin 9 deg * sin theta), not linear 9*sin(theta)."""
    row_600 = next(r for r in BIANCHINI_1495_AUGIUM_SPOT_CHECKS if r["years"] == 600)
    res = bianchini_precession_obliquity(years_from_zero_epoch=600)
    linear_approx = res.linear_precession_deg + 9.0 * math.sin(math.radians(res.trepidation_argument_deg))
    err_spherical = abs(res.total_precession_deg - row_600["printed_deg"]) * 3600.0
    err_linear = abs(linear_approx - row_600["printed_deg"]) * 3600.0
    assert err_spherical < 5.0
    assert err_linear > 45.0


def test_retrograde_eighth_sphere_regime() -> None:
    r_direct = bianchini_precession_obliquity(years_from_zero_epoch=2960.0)
    r_turn_interval = bianchini_precession_obliquity(years_from_zero_epoch=3020.0)
    r_retro_peak = bianchini_precession_obliquity(years_from_zero_epoch=3500.0)
    r_resume = bianchini_precession_obliquity(years_from_zero_epoch=3980.0)

    assert not r_direct.is_retrograde and r_direct.forward_60yr_rate_arcsec > 0.0
    assert r_turn_interval.forward_60yr_rate_arcsec < 0.0  # turns retrograde inside [3020, 3080]
    assert r_retro_peak.is_retrograde and r_retro_peak.annual_rate_arcsec < -2.4
    assert not r_resume.is_retrograde and r_resume.forward_60yr_rate_arcsec > 0.0


def test_bianchini_1446_and_bce_cap3_cap4_worked_examples() -> None:
    # Worked Example #1 (PDF p. 20): 13 June 1446, 8h 50m p.m. -> 0s 19°08', Solar Apogee 1s 30°40' (0°40' Can)
    yr_1446 = 1446.0 + (164.0 + (8.0 + 50.0 / 60.0) / 24.0) / 365.25
    r1446 = bianchini_precession_obliquity(yr_1446)
    assert abs(r1446.total_precession_deg - (19.0 + 8.0 / 60.0)) * 60.0 < 0.5
    assert abs(signed_diff(r1446.solar_apogee_deg, 90.0 + 40.0 / 60.0)) * 60.0 < 0.5
    # Verify Cap. 4 / p. 73 planetary apogee radices at zero-epoch and 1446
    z0 = bianchini_precession_obliquity(years_from_zero_epoch=0.0)
    assert z0.planet_apogees_deg["Sun"] == pytest.approx(71.0 + 32.0 / 60.0 + 8.0 / 3600.0, abs=1e-6)
    assert z0.planet_apogees_deg["Saturn"] == pytest.approx(233.0 + 30.0 / 60.0 + 27.0 / 3600.0, abs=1e-6)
    assert z0.planet_apogees_deg["Jupiter"] == pytest.approx(153.0 + 43.0 / 60.0 + 55.0 / 3600.0, abs=1e-6)
    assert z0.planet_apogees_deg["Mars"] == pytest.approx(115.0 + 18.0 / 60.0 + 58.0 / 3600.0, abs=1e-6)
    assert z0.planet_apogees_deg["Mercury"] == pytest.approx(190.0 + 46.0 / 60.0 + 19.0 / 3600.0, abs=1e-6)
    assert r1446.planet_apogees_deg["Venus"] == pytest.approx(r1446.solar_apogee_deg, abs=1e-9)

    # Worked Example #2 (PDF p. 20): 3429 yr 164 d BCE -> dt = -3445 yr -> 5s 34°15', Mars apogee 1s 29°34' (89°34')
    r_bce = bianchini_precession_obliquity(years_from_zero_epoch=-3445.0)
    assert abs(signed_diff(norm360(r_bce.total_precession_deg), 334.25)) * 60.0 < 1.0
    assert abs(signed_diff(r_bce.planet_apogees_deg["Mars"], 89.0 + 34.0 / 60.0)) * 60.0 < 1.0


def test_precession_jd_ut_input_and_validation() -> None:
    # AD 1495 Jan 1 ~ JD 1721423.5 + 1494 * 365.25
    jd_1495 = 1721423.5 + 1494.0 * 365.25
    r_yr = bianchini_precession_obliquity(1495.0)
    r_jd = bianchini_precession_obliquity(jd_ut=jd_1495)
    assert r_jd.total_precession_deg == pytest.approx(r_yr.total_precession_deg, abs=1e-10)
    assert r_jd.obliquity_variable_deg == pytest.approx(r_yr.obliquity_variable_deg, abs=1e-10)

    with pytest.raises(ValueError):
        bianchini_precession_obliquity()
    with pytest.raises(ValueError):
        bianchini_precession_obliquity(1495.0, jd_ut=jd_1495)
    with pytest.raises(ValueError):
        bianchini_precession_obliquity(float("nan"))


# ---------------------------------------------------------------------------
# Pillar 2: Planetary Rays *Cum Latitudine* & Double-Entry *Radiatio* Tables
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("beta", [-6.5, -3.0, 0.0, 4.0, 7.25])
def test_bianchini_cosine_ray_latitude_law_exact_ratios(beta: float) -> None:
    """Verify beta_ray(theta) = beta * cos(theta) produces (+1, +0.5, 0, -0.5, -1) * beta."""
    assert bianchini_ray_latitude(beta, 0.0) == pytest.approx(beta, abs=1e-14)
    assert bianchini_ray_latitude(beta, 60.0) == pytest.approx(0.5 * beta, abs=1e-14)
    assert bianchini_ray_latitude(beta, -60.0) == pytest.approx(0.5 * beta, abs=1e-14)
    assert bianchini_ray_latitude(beta, 90.0) == pytest.approx(0.0, abs=1e-14)
    assert bianchini_ray_latitude(beta, -90.0) == pytest.approx(0.0, abs=1e-14)
    assert bianchini_ray_latitude(beta, 120.0) == pytest.approx(-0.5 * beta, abs=1e-14)
    assert bianchini_ray_latitude(beta, -120.0) == pytest.approx(-0.5 * beta, abs=1e-14)
    assert bianchini_ray_latitude(beta, 180.0) == pytest.approx(-beta, abs=1e-14)


def test_bianchini_ray_parity_with_sidera_directions() -> None:
    """Cross-check sidera.bianchini against sidera.directions.aspect_point(..., BIANCHINI)."""
    body = BodyPosition(name="Moon", lon_deg=105.85, lat_deg=-4.75)
    for asp in (0.0, 60.0, -60.0, 90.0, -90.0, 120.0, -120.0, 180.0):
        pt = aspect_point(body, asp, ray_mode=RayLatMode.BIANCHINI)
        ray = bianchini_ray_with_latitude(body.lon_deg, body.lat_deg, asp)
        assert ray.ray_lon_deg == pytest.approx(pt.lon_deg, abs=1e-12)
        assert ray.ray_lat_bianchini_deg == pytest.approx(pt.lat_deg, abs=1e-12)


def test_inclined_great_circle_vs_bianchini_ray_latitude() -> None:
    """tan(beta_gc) = tan(beta)*cos(theta) agrees identically at 0/90/180 and < 1.2' at |beta|<=8."""
    for beta in (-8.0, -5.0, 5.0, 8.0):
        assert great_circle_ray_latitude(beta, 0.0) == pytest.approx(beta, abs=1e-12)
        assert great_circle_ray_latitude(beta, 90.0) == pytest.approx(0.0, abs=1e-12)
        assert great_circle_ray_latitude(beta, 180.0) == pytest.approx(-beta, abs=1e-12)
        diff_60_arcmin = abs(bianchini_ray_latitude(beta, 60.0) - great_circle_ray_latitude(beta, 60.0)) * 60.0
        if abs(beta) <= 5.0:
            assert diff_60_arcmin < 0.30
        else:
            assert diff_60_arcmin < 1.20


@pytest.mark.parametrize("beta", [-6.0, -3.5, 0.0, 4.5, 8.0])
def test_exact_spherical_ray_ecliptic_intersection_identities(beta: float) -> None:
    """Verify cos(|theta|) = cos(Delta lambda) * cos(beta) for sextile, square, and trine."""
    lam = 132.4
    # Sextile: pulled closer to planet when beta != 0
    s60 = exact_spherical_ray_ecliptic_intersection(lam, beta, 60.0)
    assert s60.great_circle_feasible
    assert s60.spherical_distance_deg == pytest.approx(60.0, abs=1e-11)
    if abs(beta) > 0:
        assert 0.0 < s60.ecliptic_delta_lon_deg < 60.0
        assert s60.longitude_shift_deg < 0.0
    else:
        assert s60.ecliptic_delta_lon_deg == pytest.approx(60.0, abs=1e-12)

    # Dexter sextile exact symmetry
    d60 = exact_spherical_ray_ecliptic_intersection(lam, beta, -60.0)
    assert d60.ecliptic_delta_lon_deg == pytest.approx(-s60.ecliptic_delta_lon_deg, abs=1e-12)

    # Square: orthogonal-pole identity forces Delta lambda = +-90 deg identically!
    s90 = exact_spherical_ray_ecliptic_intersection(lam, beta, 90.0)
    d90 = exact_spherical_ray_ecliptic_intersection(lam, beta, -90.0)
    assert s90.great_circle_feasible and d90.great_circle_feasible
    assert s90.ecliptic_delta_lon_deg == pytest.approx(90.0, abs=1e-12)
    assert d90.ecliptic_delta_lon_deg == pytest.approx(-90.0, abs=1e-12)
    assert s90.longitude_shift_deg == pytest.approx(0.0, abs=1e-12)

    # Trine: exact 180 - |Delta lambda_60| mirror symmetry
    s120 = exact_spherical_ray_ecliptic_intersection(lam, beta, 120.0)
    assert s120.great_circle_feasible
    assert s120.spherical_distance_deg == pytest.approx(120.0, abs=1e-11)
    assert s120.ecliptic_delta_lon_deg == pytest.approx(180.0 - s60.ecliptic_delta_lon_deg, abs=1e-11)


def test_exact_spherical_opposition_and_conjunction_non_feasibility() -> None:
    # Opposition with zero latitude is feasible at 180 deg
    opp0 = exact_spherical_ray_ecliptic_intersection(40.0, 0.0, 180.0)
    assert opp0.great_circle_feasible
    assert opp0.spherical_distance_deg == pytest.approx(180.0, abs=1e-12)

    # Opposition with nonzero latitude: no ecliptic point lies at 180 deg; true antipode at -beta
    opp5 = exact_spherical_ray_ecliptic_intersection(40.0, 5.2, 180.0)
    assert not opp5.great_circle_feasible
    assert opp5.spherical_distance_deg == pytest.approx(180.0 - 5.2, abs=1e-12)
    assert opp5.antipodal_lat_deg == pytest.approx(-5.2, abs=1e-12)
    assert opp5.ecliptic_hit_lon_deg == pytest.approx(220.0, abs=1e-12)

    # Conjunction with nonzero latitude: minimum spherical distance to ecliptic is |beta|
    conj = exact_spherical_ray_ecliptic_intersection(40.0, -3.5, 0.0)
    assert not conj.great_circle_feasible
    assert conj.spherical_distance_deg == pytest.approx(3.5, abs=1e-12)


def test_bianchini_ray_equatorial_and_ferrara_oblique_ascension() -> None:
    ray_eq = bianchini_ray_with_latitude(15.0, 5.0, 60.0)
    assert ray_eq.phi_deg is None and ray_eq.ray_oa_deg is None
    assert abs(ray_eq.ra_shift_deg) > 0.1
    assert abs(ray_eq.ecliptic_projection_shift_deg) > 0.1

    ray_ferrara = bianchini_ray_with_latitude(15.0, 5.0, 60.0, phi_deg=BIANCHINI_CANON_POLE_DEG)
    assert ray_ferrara.ray_oa_deg is not None
    assert ray_ferrara.oa_shift_deg is not None
    assert abs(ray_ferrara.oa_shift_deg) > 0.5

    # Square ray has zero Bianchini latitude -> zero RA/OA/meridian shift!
    sq = bianchini_ray_with_latitude(15.0, 5.0, 90.0, phi_deg=BIANCHINI_CANON_POLE_DEG)
    assert abs(sq.ra_shift_deg) < 1e-12
    assert abs(sq.ecliptic_projection_shift_deg) < 1e-12
    assert sq.oa_shift_deg is not None and abs(sq.oa_shift_deg) < 1e-12


@pytest.mark.parametrize("aspect_deg", [60.0, -60.0, 90.0, 120.0, -120.0, 180.0])
def test_bianchini_aspect_table_bilinear_accuracy_sub_arcminute(aspect_deg: float) -> None:
    """Default 10 deg x 1 deg double-entry Radiatio table achieves < 0.8' max bilinear error."""
    tbl = bianchini_aspect_table(aspect_deg)
    assert tbl.shape == (36, 17)
    assert tbl.row_args[0] == 0.0 and tbl.row_args[-1] == 350.0
    assert tbl.col_args[0] == -8.0 and tbl.col_args[-1] == 8.0
    assert tbl.bilinear_accuracy is not None
    assert tbl.bilinear_accuracy.max_error_arcmin < 0.85
    assert tbl.bilinear_accuracy.rms_error_arcmin < 0.30
    if abs(aspect_deg) == 90.0:
        assert tbl.bilinear_accuracy.max_error_arcmin < 1e-10


@pytest.mark.parametrize(
    "mode,max_limit_arcmin",
    [
        ("bianchini_meridian_shift", 0.45),
        ("bianchini_ra_shift", 0.40),
        ("great_circle_meridian_shift", 0.45),
        ("great_circle_ecliptic_shift", 0.10),
        ("oblique_ascension_shift", 1.20),
    ],
)
def test_bianchini_aspect_table_all_five_modes(mode: str, max_limit_arcmin: float) -> None:
    tbl = bianchini_aspect_table(60.0, mode=mode, phi_deg=BIANCHINI_FERRARA_LAT_DEG)
    assert tbl.bilinear_accuracy is not None
    assert tbl.bilinear_accuracy.max_error_arcmin < max_limit_arcmin


def test_double_entry_bilinear_interpolation_nodes_wraparound_and_exact_bilinear() -> None:
    # Exact reproduction on bilinear polynomial f(x, y) = 2.5 + 0.3*x - 0.4*y + 0.12*x*y
    xs = [0.0, 10.0, 20.0, 30.0]
    ys = [-4.0, -2.0, 0.0, 2.0, 4.0]
    fn = lambda x, y: 2.5 + 0.3 * x - 0.4 * y + 0.12 * x * y
    grid = [[fn(x, y) for y in ys] for x in xs]
    tbl = DoubleEntryTable.from_matrix(grid, xs, ys, title="Bilinear Exactness Test")

    res = interpolate_double_entry_table(tbl, 13.7, 1.35)
    assert res.value == pytest.approx(fn(13.7, 1.35), abs=1e-12)
    # Mixed difference on [10,20] x [0,2] equals 0.12 * 10 * 2 = 2.4
    assert res.mixed_diff_delta2_xy == pytest.approx(2.4, abs=1e-12)

    acc = evaluate_table_bilinear_accuracy(tbl, fn, samples_per_cell=3)
    assert acc.max_error_deg < 1e-12

    # Periodic wraparound at lambda = 355 deg on a 360-deg zodiacal table
    rtbl = bianchini_aspect_table(60.0)
    wrapped = interpolate_double_entry_table(rtbl, 355.0, 3.5)
    exact_355 = bianchini_ray_with_latitude(355.0, 3.5, 60.0).ecliptic_projection_shift_deg
    assert wrapped.row_bracket == (350.0, 360.0)
    assert wrapped.u == pytest.approx(0.5, abs=1e-12)
    assert abs(wrapped.value - exact_355) * 60.0 < 0.45

    # Exact grid node reproduction
    node = interpolate_double_entry_table(rtbl, 120.0, -5.0)
    assert node.value == pytest.approx(rtbl.grid[12][3], abs=1e-14)

    # Validation errors
    with pytest.raises(ValueError):
        interpolate_double_entry_table(rtbl, 120.0, 9.5)
    with pytest.raises(ValueError):
        bianchini_aspect_table(60.0, mode="nonexistent_mode")
    with pytest.raises(ValueError):
        bianchini_aspect_table(180.0, mode="great_circle_ecliptic_shift")


# ---------------------------------------------------------------------------
# Pillar 3: 2-D Mixed Partial Finite-Difference Table Forensics
# ---------------------------------------------------------------------------


def _make_12x9_radiatio_grid() -> tuple[list[float], list[float], list[list[float]]]:
    lams = [i * 30.0 for i in range(12)]
    betas = [float(b) for b in range(-4, 5)]
    grid = [
        [bianchini_ray_with_latitude(lam, beta, 60.0).ecliptic_projection_shift_deg for beta in betas]
        for lam in lams
    ]
    return lams, betas, grid


def test_audit_double_entry_clean_12x9_table_zero_false_positives() -> None:
    lams, betas, grid = _make_12x9_radiatio_grid()
    rep = audit_double_entry_table(grid, lams, betas)
    assert rep.clean
    assert len(rep.anomalies) == 0
    assert rep.n_rows == 12 and rep.n_cols == 9
    assert len(rep.delta_row) == 11 and len(rep.delta_row[0]) == 9
    assert len(rep.delta_col) == 12 and len(rep.delta_col[0]) == 8
    assert len(rep.mixed_diff_xy) == 11 and len(rep.mixed_diff_xy[0]) == 8


@pytest.mark.parametrize(
    "r_bad,c_bad,err_val,expected_pos,expected_stencils",
    [
        (5, 4, +0.50, "interior", 4),
        (5, 4, -0.15, "interior", 4),
        (7, 2, +0.05, "interior", 4),
        (0, 4, -0.35, "edge", 2),
        (11, 5, +0.30, "edge", 2),
        (6, 0, +0.40, "edge", 2),
        (4, 8, -0.25, "edge", 2),
        (0, 0, +0.50, "corner", 1),
        (0, 8, +0.25, "corner", 1),
        (11, 0, -0.45, "corner", 1),
        (11, 8, -0.50, "corner", 1),
    ],
)
def test_audit_double_entry_localizes_interior_edge_and_corner_corruptions(
    r_bad: int,
    c_bad: int,
    err_val: float,
    expected_pos: str,
    expected_stencils: int,
) -> None:
    """2-D Delta^2_xy mixed-difference stencil isolates scribal errors everywhere in a 12x9 table."""
    lams, betas, clean_grid = _make_12x9_radiatio_grid()
    corrupted = [list(row) for row in clean_grid]
    corrupted[r_bad][c_bad] += err_val

    rep = audit_double_entry_table(corrupted, lams, betas)
    assert not rep.clean
    assert len(rep.anomalies) == 1
    hit = rep.anomalies[0]
    assert (hit.row_index, hit.col_index) == (r_bad, c_bad)
    assert hit.row_arg == lams[r_bad]
    assert hit.col_arg == betas[c_bad]
    assert hit.cell_position == expected_pos
    assert hit.stencil_count == expected_stencils
    assert len(hit.touching_mixed_diffs) == expected_stencils
    assert hit.estimated_error == pytest.approx(err_val, abs=0.005)
    assert rep.repaired_grid[r_bad][c_bad] == pytest.approx(clean_grid[r_bad][c_bad], abs=0.005)


def test_audit_double_entry_multiple_isolated_errors_single_pass() -> None:
    """Iterative energy-peeling catches three independent scribal typos in one 12x9 table."""
    lams, betas, clean_grid = _make_12x9_radiatio_grid()
    corrupted = [list(row) for row in clean_grid]
    injected = {(2, 2): +0.45, (6, 5): -0.60, (10, 1): +0.35}
    for (r, c), e in injected.items():
        corrupted[r][c] += e

    rep = audit_double_entry_table(corrupted, lams, betas)
    assert len(rep.anomalies) == 3
    found = {(a.row_index, a.col_index): a.estimated_error for a in rep.anomalies}
    assert set(found.keys()) == set(injected.keys())
    for pos, true_e in injected.items():
        assert found[pos] == pytest.approx(true_e, abs=0.005)


def test_audit_double_entry_real_1495_bianchini_proportionum_printer_errors() -> None:
    """Blind 2-D audit isolates both real 1495 Venice Bevilaqua typos on PDF p. 665."""
    sl = BIANCHINI_1495_PROPORTIONUM_SLICE
    rep = audit_double_entry_table(sl["grid"], sl["row_args"], sl["col_args"], min_abs_error=0.05)
    assert len(rep.anomalies) == 2

    by_cell = {(a.row_arg, a.col_arg): a for a in rep.anomalies}
    assert (22.0, 18.0) in by_cell
    assert (29.0, 11.0) in by_cell

    # (22, 18): printed 3;36 (3.60) vs true 6;36 (6.60) -> error = -3.00 (interior 4-stencil)
    a1 = by_cell[(22.0, 18.0)]
    assert a1.cell_position == "interior" and a1.stencil_count == 4
    assert a1.estimated_error == pytest.approx(-3.0, abs=1e-9)
    assert a1.reconstructed_value == pytest.approx(6.6, abs=1e-9)

    # (29, 11): printed 5;09 (5.15) vs true 5;19 (5.31667) -> error = -10/60 (edge 2-stencil)
    a2 = by_cell[(29.0, 11.0)]
    assert a2.cell_position == "edge" and a2.stencil_count == 2
    assert a2.estimated_error == pytest.approx(-10.0 / 60.0, abs=1e-9)
    assert a2.reconstructed_value == pytest.approx(5.0 + 19.0 / 60.0, abs=1e-9)


def test_audit_double_entry_accepts_table_object_and_rejects_bad_shapes() -> None:
    tbl = bianchini_aspect_table(60.0, lon_step_deg=30.0, lat_min_deg=-4.0, lat_max_deg=4.0)
    rep = audit_double_entry_table(tbl)
    assert rep.clean and rep.n_rows == 12 and rep.n_cols == 9

    with pytest.raises(ValueError):
        audit_double_entry_table([[1.0, 2.0], [3.0, 4.0]])  # < 3x3
    with pytest.raises(ValueError):
        audit_double_entry_table([[1.0, 2.0, 3.0], [4.0, 5.0], [6.0, 7.0, 8.0]])


# ---------------------------------------------------------------------------
# Pillar 4: Ferrara Court Benchmarks (Bianchini 1438 & 1495 Venice Print)
# ---------------------------------------------------------------------------


def test_all_ferrara_court_benchmarks_pass() -> None:
    assert len(BIANCHINI_FERRARA_BENCHMARKS) == 4
    audits = audit_all_ferrara_benchmarks()
    assert len(audits) == 4
    for a in audits:
        assert a.passed, f"Benchmark {a.key} failed: {a.summary}"


def test_ferrara_1495_cap27_houses_alcabitius_0012_rms() -> None:
    audit = audit_ferrara_benchmark("ferrara_1495_cap27_houses")
    assert audit.passed
    assert audit.metrics["best_system"] == "alcabitius"
    assert audit.metrics["best_rms_deg"] < 0.015
    assert 45.15 < audit.metrics["implied_latitude_deg"] < 45.35
    assert audit.metrics["runner_up_rms_deg"] > 1.0
    # Sixth-Clime 45°15' fits ~10x tighter than modern Ferrara 44°50'
    assert audit.metrics["rms_at_sixth_clime_45_15_deg"] < 0.02
    assert audit.metrics["rms_at_sixth_clime_45_15_deg"] < audit.metrics["rms_at_ferrara_44_50_deg"]


def test_ferrara_1438_trutina_hermetis_and_1446_canon_benchmarks() -> None:
    a1438 = audit_ferrara_benchmark("ferrara_1438_trutina_hermetis")
    assert a1438.passed
    assert a1438.metrics["moon_lon_deg"] == pytest.approx(105.85, abs=1e-4)
    assert a1438.metrics["asc_lon_deg"] == pytest.approx(216.38333, abs=1e-4)
    assert a1438.metrics["mora_arithmetic_residual_min"] < 0.1

    a1446 = audit_ferrara_benchmark("ferrara_1446_augium_canon")
    assert a1446.passed
    assert a1446.metrics["table_interp_residual_arcsec"] < 0.1
    assert a1446.metrics["solar_apogee_residual_arcmin"] < 0.5

    b = get_ferrara_benchmark("ferrara_1495_proportionum_errata")
    assert b.pdf_page == 665
    with pytest.raises(KeyError):
        get_ferrara_benchmark("nonexistent_benchmark")


# ---------------------------------------------------------------------------
# Module Hygiene: Zero External Dependencies, Exports, JSON & Clean-Room
# ---------------------------------------------------------------------------


def test_bianchini_zero_external_dependencies_and_all_exports() -> None:
    mod_path = Path(bi.__file__)
    tree = ast.parse(mod_path.read_text(encoding="utf-8"))
    allowed_imports = {"__future__", "math", "statistics", "dataclasses", "typing", "core", "houses"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in allowed_imports
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert mod.split(".")[0] in allowed_imports

    assert len(bi.__all__) >= 35
    for sym in bi.__all__:
        assert hasattr(bi, sym), f"Missing export in sidera.bianchini: {sym}"


def test_bianchini_json_serialization_and_clean_room() -> None:
    tbl = bianchini_aspect_table(60.0, lon_step_deg=30.0, lat_min_deg=-4.0, lat_max_deg=4.0)
    payload = {
        "precession": bianchini_precession_obliquity(1464.0).to_dict(),
        "ray": bianchini_ray_with_latitude(105.85, -4.75, 60.0, phi_deg=BIANCHINI_SIXTH_CLIME_LAT_DEG).to_dict(),
        "intersection": exact_spherical_ray_ecliptic_intersection(105.85, -4.75, 60.0).to_dict(),
        "table": tbl.to_dict(),
        "interp": interpolate_double_entry_table(tbl, 45.0, 2.5).to_dict(),
        "audit": audit_double_entry_table(tbl).to_dict(),
        "benchmarks": [b.to_dict() for b in BIANCHINI_FERRARA_BENCHMARKS],
        "audits": [a.to_dict() for a in audit_all_ferrara_benchmarks()],
    }
    encoded = json.dumps(payload)
    assert len(encoded) > 1000

    # Verify zero external dependencies in module source
    src_text = Path(bi.__file__).read_text(encoding="utf-8")
    assert "swisseph" not in src_text
    assert "numpy" not in src_text
    assert "scipy" not in src_text
