"""Comprehensive test suite for sidera.bruno_galileo (v1.3.0).

Verifies all three pillars:
1. Copernicus De revolutionibus III.4 / Nasir al-Din al-Tusi double-epicycle
   rectilinear and elliptical libration (< 1e-15 lateral accuracy across 360 deg).
2. Tycho Brahe's anti-Copernican giant-star paradox (>= 1.0 AU radius at pi=1',
   theta=2') and Giordano Bruno's De immenso (1591) exoplanet visibility optics
   (angular separation, Lambertian contrast, glare merging).
3. Galileo Galilei's Sidereus Nuncius (Venice, 1610) lunar mountain height
   (> 4 Italian miles at d = D/20) and Medicean satellites (Io, Europa, Ganymede,
   Callisto) analytical theory, Laplace resonance, Meeus Ch. 43 Example 43.a,
   transits/occultations, and Galileo's 7-15 January 1610 Padua observation log.
"""

from __future__ import annotations

import json
import math

import pytest

from sidera import bruno_galileo as bg
from sidera.bruno_galileo import (
    ARCSEC_PER_RADIAN,
    COPERNICUS_III4_OBLIQUITY_PARAMS,
    GALILEO_MOON_RADIUS_ITALIAN_MILES,
    JUPITER_EQUATORIAL_RADIUS_KM,
    MEDICEAN_SATELLITES,
    MOON_IAU_RADIUS_KM,
    PARSEC_AU,
    SIDEREUS_NUNCIUS_1610_LOG,
    TYCHO_MAGNITUDE_DIAMETERS_ARCSEC,
    audit_sidereus_nuncius_log,
    bruno_exoplanet_visibility,
    copernicus_obliquity_libration,
    galileo_lunar_mountain_height,
    lambert_phase_function,
    medicean_moons_elongations,
    tusi_couple_state,
    tycho_star_diameter_paradox,
    verify_tusi_couple_exactness,
)
from sidera.ephem import julday


# ---------------------------------------------------------------------------
# Pillar 1: Tusi Couple & Copernicus De revolutionibus III.4 Libration
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("radius", [0.1, 1.0, 6.0, 60.0])
def test_tusi_couple_rectilinear_exactness_full_360(radius: float) -> None:
    """When r1 == r2 == r, lateral |y(theta)| < 1e-15 across a full 360 deg sweep."""
    rep = verify_tusi_couple_exactness(r1=radius, samples=361, tolerance=1e-15)
    assert rep.is_rectilinear is True
    assert rep.exact_within_tol is True
    assert rep.max_lateral_y < 1e-15 * max(1.0, radius)
    assert rep.max_x_residual < 1e-15 * max(1.0, radius)
    assert rep.x_min == pytest.approx(-2.0 * radius, abs=1e-13)
    assert rep.x_max == pytest.approx(+2.0 * radius, abs=1e-13)


@pytest.mark.parametrize("theta_deg", [0.0, 30.0, 45.0, 60.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0, 360.0])
def test_tusi_couple_pointwise_kinematics_and_angles(theta_deg: float) -> None:
    """Verify (+omega, -2*omega) rotation rates and x(theta) = 2*r*cos(theta), y == 0."""
    r = 2.5
    st = tusi_couple_state(theta_deg, r1=r)
    assert st.r1 == r
    assert st.r2 == r
    assert st.inner_relative_deg == pytest.approx(-2.0 * theta_deg, abs=1e-15)
    assert st.arm2_absolute_deg == pytest.approx(-theta_deg, abs=1e-15)
    assert st.x == pytest.approx(2.0 * r * math.cos(math.radians(theta_deg)), abs=1e-14)
    assert abs(st.y) < 1e-15
    assert st.lateral_error < 1e-15
    assert st.is_rectilinear is True
    assert st.semi_major_axis == pytest.approx(5.0, abs=1e-15)
    assert st.semi_minor_axis == pytest.approx(0.0, abs=1e-15)


@pytest.mark.parametrize("r1,r2", [(3.0, 1.0), (5.0, 2.0), (1.0, 4.0)])
def test_tusi_couple_unequal_radii_traces_exact_ellipse(r1: float, r2: float) -> None:
    """Copernicus III.4 generalization: unequal radii trace an exact ellipse (a=r1+r2, b=|r1-r2|)."""
    rep = verify_tusi_couple_exactness(r1=r1, r2=r2, samples=361)
    assert rep.is_rectilinear is False
    assert rep.exact_within_tol is True
    assert rep.max_ellipse_residual < 1e-14
    assert rep.x_max == pytest.approx(r1 + r2, abs=1e-13)
    assert rep.max_lateral_y == pytest.approx(abs(r1 - r2), abs=1e-13)


def test_tusi_couple_radius_swap_symmetry() -> None:
    """Swapping (r1, r2) preserves x(theta) and negates y(theta)."""
    a = tusi_couple_state(37.0, r1=4.0, r2=1.5)
    b = tusi_couple_state(37.0, r1=1.5, r2=4.0)
    assert a.x == pytest.approx(b.x, abs=1e-14)
    assert a.y == pytest.approx(-b.y, abs=1e-14)


def test_tusi_couple_zero_radii_origin() -> None:
    st = tusi_couple_state(123.0, r1=0.0, r2=0.0)
    assert st.x == 0.0
    assert st.y == 0.0
    assert st.is_rectilinear is True


def test_copernicus_iii4_obliquity_libration_extrema() -> None:
    """Copernicus De rev. III.4/III.10 obliquity oscillates smoothly between 23d28' and 23d52'."""
    eps_max = copernicus_obliquity_libration(0.0)
    eps_mid_1 = copernicus_obliquity_libration(90.0)
    eps_min = copernicus_obliquity_libration(180.0)
    eps_mid_2 = copernicus_obliquity_libration(270.0)

    assert eps_max.obliquity_deg == pytest.approx(23.0 + 52.0 / 60.0, abs=1e-14)
    assert eps_mid_1.obliquity_deg == pytest.approx(23.0 + 40.0 / 60.0, abs=1e-14)
    assert eps_min.obliquity_deg == pytest.approx(23.0 + 28.0 / 60.0, abs=1e-14)
    assert eps_mid_2.obliquity_deg == pytest.approx(23.0 + 40.0 / 60.0, abs=1e-14)
    assert eps_max.lateral_residual_deg < 1e-15
    assert eps_mid_1.lateral_residual_deg < 1e-15
    assert COPERNICUS_III4_OBLIQUITY_PARAMS["period_egyptian_years"] == 1717.0


def test_tusi_validation_errors() -> None:
    with pytest.raises(ValueError):
        tusi_couple_state(0.0, r1=-1.0)
    with pytest.raises(ValueError):
        tusi_couple_state(0.0, r1=1.0, r2=-0.5)
    with pytest.raises(ValueError):
        verify_tusi_couple_exactness(1.0, samples=1)
    with pytest.raises(ValueError):
        verify_tusi_couple_exactness(1.0, tolerance=0.0)
    with pytest.raises(ValueError):
        copernicus_obliquity_libration(0.0, half_amplitude_deg=-0.1)


# ---------------------------------------------------------------------------
# Pillar 2: Tycho Brahe's Giant-Star Paradox & Bruno's De Immenso Optics
# ---------------------------------------------------------------------------


def test_tycho_giant_star_paradox_canonical_1st_magnitude() -> None:
    """At Tycho's pi_max=60\" (1') and theta_app=120\" (2'), D >= 3437.7 AU and R_star >= 1.0 AU."""
    res = tycho_star_diameter_paradox(max_parallax_arcsec=60.0, apparent_diameter_arcsec=120.0)
    assert res.min_distance_au > 3_437.7
    assert res.min_distance_au == pytest.approx(1.0 / math.sin(math.radians(1.0 / 60.0)), rel=1e-12)
    assert res.implied_star_radius_au >= 1.0
    assert res.implied_star_diameter_au >= 2.0
    assert res.implied_star_radius_solar > 214.0
    assert res.implied_star_volume_solar > 9.8e6
    assert res.exceeds_earth_orbit_radius is True
    assert res.exceeds_earth_orbit_diameter is True


def test_tycho_magnitude_table_monotonicity() -> None:
    """Tycho's 6 magnitude classes yield strictly decreasing implied star radii."""
    radii = [
        tycho_star_diameter_paradox(60.0, TYCHO_MAGNITUDE_DIAMETERS_ARCSEC[m]).implied_star_radius_au
        for m in range(1, 7)
    ]
    assert all(radii[i] > radii[i + 1] for i in range(len(radii) - 1))
    # Even a 6th-magnitude star (20\") at 3,438 AU still implied > 35 R_sun under Tycho's halo!
    mag6 = tycho_star_diameter_paradox(60.0, TYCHO_MAGNITUDE_DIAMETERS_ARCSEC[6])
    assert mag6.implied_star_radius_solar > 35.0


def test_galileo_irradiation_stripping_resolves_tycho_paradox() -> None:
    """Galileo's ~5\" telescopic angular diameter collapses R_star from >1 AU to ~0.042 AU."""
    gal = tycho_star_diameter_paradox(max_parallax_arcsec=60.0, apparent_diameter_arcsec=5.0)
    assert gal.implied_star_radius_au < 0.05
    assert gal.implied_star_radius_solar == pytest.approx(8.96, abs=0.05)
    assert gal.exceeds_earth_orbit_radius is False
    assert gal.exceeds_earth_orbit_diameter is False


def test_modern_sun_like_star_parallax_and_disk() -> None:
    """A 1 R_sun star at Alpha Cen distance (pi=0.747\", theta=0.00695\") recovers ~1.0 R_sun."""
    res = tycho_star_diameter_paradox(max_parallax_arcsec=0.747, apparent_diameter_arcsec=0.00695)
    assert res.min_distance_pc == pytest.approx(1.0 / 0.747, rel=1e-4)
    assert res.implied_star_radius_solar == pytest.approx(1.0, abs=0.02)
    assert res.exceeds_earth_orbit_radius is False


def test_lambert_phase_function_cardinal_and_monotonic() -> None:
    assert lambert_phase_function(0.0) == pytest.approx(1.0, abs=1e-15)
    assert lambert_phase_function(90.0) == pytest.approx(1.0 / math.pi, abs=1e-15)
    assert lambert_phase_function(180.0) == pytest.approx(0.0, abs=1e-15)
    vals = [lambert_phase_function(float(a)) for a in range(0, 181, 15)]
    assert all(vals[i] > vals[i + 1] for i in range(len(vals) - 1))


@pytest.mark.parametrize("dist_pc", [1.34, 2.0, 3.65, 10.0, 50.0])
def test_bruno_exoplanet_nearby_soles_sub_arcsecond_and_invisible(dist_pc: float) -> None:
    """Earth-like terra at 1 AU around nearby soles has < 1\" separation and ~1e-10 contrast."""
    vis = bruno_exoplanet_visibility(dist_pc)
    assert vis.max_angular_separation_arcsec < 1.0
    assert vis.max_angular_separation_arcsec == pytest.approx(1.0 / dist_pc, rel=1e-6)
    assert vis.star_true_angular_diameter_arcsec < 0.01
    assert 1e-11 < vis.flux_contrast < 1e-9
    assert vis.delta_mag is not None and vis.delta_mag > 22.0
    assert vis.merged_in_naked_eye_glare is True
    assert vis.merged_in_galileo_telescope is True
    assert vis.contrast_below_visual_limit is True
    assert vis.naked_eye_visible is False
    assert vis.galileo_telescope_visible is False


def test_bruno_exoplanet_at_tycho_minimum_distance_3438_au() -> None:
    """Even at Tycho's 3,438 AU minimum star distance, a 1 AU terra is buried in stellar glare."""
    vis = bruno_exoplanet_visibility(distance_au=3_438.0)
    assert vis.distance_au == pytest.approx(3_438.0, abs=1e-12)
    assert vis.distance_pc == pytest.approx(3_438.0 / PARSEC_AU, rel=1e-12)
    # 1 AU at 3,438 AU subtends 60.0\" = right inside Tycho's 60\" glare radius (120\" diameter)
    assert vis.max_angular_separation_arcsec <= 60.0
    assert vis.merged_in_naked_eye_glare is True
    assert vis.flux_contrast < 1e-9
    assert vis.delta_mag is not None and vis.delta_mag > 24.0
    assert vis.naked_eye_visible is False


def test_bruno_exoplanet_full_vs_quadrature_contrast_ratio_pi() -> None:
    """Ratio of full-phase (0 deg) to quadrature (90 deg) Lambertian flux contrast equals pi."""
    full = bruno_exoplanet_visibility(2.0, phase_angle_deg=0.0)
    quad = bruno_exoplanet_visibility(2.0, phase_angle_deg=90.0)
    assert full.flux_contrast / quad.flux_contrast == pytest.approx(math.pi, rel=1e-12)
    assert full.delta_mag is not None and quad.delta_mag is not None
    assert quad.delta_mag - full.delta_mag == pytest.approx(2.5 * math.log10(math.pi), abs=1e-12)


def test_bruno_exoplanet_jupiter_analog_and_dark_phase() -> None:
    """Even a Jupiter-sized terra at 5.2 AU around a 10 pc sol is < 1\" and > 22 mag fainter."""
    jup = bruno_exoplanet_visibility(
        10.0,
        semi_major_axis_au=5.2,
        planet_radius_earth=11.209,
        geometric_albedo=0.52,
        phase_angle_deg=90.0,
    )
    assert jup.max_angular_separation_arcsec == pytest.approx(0.52, abs=1e-3)
    assert jup.delta_mag is not None and jup.delta_mag > 22.0
    assert jup.naked_eye_visible is False

    dark = bruno_exoplanet_visibility(2.0, phase_angle_deg=180.0)
    assert dark.flux_contrast == 0.0
    assert dark.delta_mag is None
    assert dark.naked_eye_visible is False


def test_tycho_and_bruno_validation_errors() -> None:
    with pytest.raises(ValueError):
        tycho_star_diameter_paradox(0.0, 120.0)
    with pytest.raises(ValueError):
        tycho_star_diameter_paradox(60.0, -5.0)
    with pytest.raises(ValueError):
        lambert_phase_function(-1.0)
    with pytest.raises(ValueError):
        lambert_phase_function(181.0)
    with pytest.raises(ValueError):
        bruno_exoplanet_visibility(0.0)
    with pytest.raises(ValueError):
        bruno_exoplanet_visibility(distance_au=-100.0)
    with pytest.raises(ValueError):
        bruno_exoplanet_visibility(1.34, semi_major_axis_au=0.0)
    with pytest.raises(ValueError):
        bruno_exoplanet_visibility(1.34, geometric_albedo=-0.1)


# ---------------------------------------------------------------------------
# Pillar 3A: Galileo (Sidereus Nuncius 1610, fol. 13v-14r) Lunar Mountains
# ---------------------------------------------------------------------------


def test_galileo_lunar_mountain_canonical_1_over_20_diameter() -> None:
    """Sidereus Nuncius fol. 13v-14r: d = D/20 = 100 mi, R = 1000 mi => H = 4.9876 (> 4 mi)."""
    res = galileo_lunar_mountain_height(1.0 / 20.0, GALILEO_MOON_RADIUS_ITALIAN_MILES)
    assert res.moon_diameter_miles == pytest.approx(2_000.0, abs=1e-12)
    assert res.terminator_offset_miles == pytest.approx(100.0, abs=1e-12)
    assert res.secant_ed_miles == pytest.approx(math.sqrt(1_010_000.0), abs=1e-12)
    assert res.secant_ed_miles > 1_004.0
    assert res.height_italian_miles == pytest.approx(4.987562112089, abs=1e-9)
    assert res.height_italian_miles > 4.0
    assert res.exceeds_four_italian_miles is True
    assert res.ratio_to_terrestrial_apennines == pytest.approx(4.987562112089, abs=1e-9)
    # Modern IAU scaling: R = 1737.4 km => H = 8.6654 km
    expected_iau_km = math.hypot(MOON_IAU_RADIUS_KM, 0.1 * MOON_IAU_RADIUS_KM) - MOON_IAU_RADIUS_KM
    assert res.height_iau_km == pytest.approx(expected_iau_km, abs=1e-12)
    assert 8.6 < res.height_iau_km < 8.7


@pytest.mark.parametrize("frac", [0.005, 0.02, 0.05, 0.10, 0.15])
def test_galileo_lunar_mountain_pythagorean_and_paraxial_invariants(frac: float) -> None:
    """Verify exact Pythagorean theorem (R+H)^2 - R^2 == d^2 and H < d^2/(2R) strictly."""
    res = galileo_lunar_mountain_height(frac)
    r = res.moon_radius_miles
    h = res.height_italian_miles
    d = res.terminator_offset_miles
    assert (r + h) ** 2 - r * r == pytest.approx(d * d, rel=1e-12)
    assert h < res.height_paraxial_miles


def test_galileo_lunar_mountain_radius_reference_and_phase_foreshortening() -> None:
    """d = (1/20)*D == (1/10)*R, and non-quadrature phases invert sin(phase) foreshortening."""
    by_diam = galileo_lunar_mountain_height(0.05, reference="diameter")
    by_rad = galileo_lunar_mountain_height(0.10, reference="radius")
    assert by_diam.height_italian_miles == pytest.approx(by_rad.height_italian_miles, abs=1e-14)
    assert by_diam.height_iau_km == pytest.approx(by_rad.height_iau_km, abs=1e-14)

    zero = galileo_lunar_mountain_height(0.0)
    assert zero.height_italian_miles == 0.0
    assert zero.exceeds_four_italian_miles is False

    oblique = galileo_lunar_mountain_height(0.05, phase_angle_deg=60.0)
    assert oblique.terminator_offset_miles == pytest.approx(100.0 / math.sin(math.radians(60.0)), abs=1e-10)
    assert oblique.height_italian_miles > by_diam.height_italian_miles


def test_galileo_lunar_mountain_validation_errors() -> None:
    with pytest.raises(ValueError):
        galileo_lunar_mountain_height(-0.01)
    with pytest.raises(ValueError):
        galileo_lunar_mountain_height(0.05, moon_radius_miles=0.0)
    with pytest.raises(ValueError):
        galileo_lunar_mountain_height(0.05, moon_radius_km=-10.0)
    with pytest.raises(ValueError):
        galileo_lunar_mountain_height(0.05, reference="circumference")
    with pytest.raises(ValueError):
        galileo_lunar_mountain_height(0.05, phase_angle_deg=180.0)


# ---------------------------------------------------------------------------
# Pillar 3B: Medicean Moons & Galileo's 7-15 January 1610 Padua Log
# ---------------------------------------------------------------------------


def test_medicean_satellite_constants_and_periods() -> None:
    assert len(MEDICEAN_SATELLITES) == 4
    names = [s.name for s in MEDICEAN_SATELLITES]
    assert names == ["Io", "Europa", "Ganymede", "Callisto"]
    assert [s.roman_numeral for s in MEDICEAN_SATELLITES] == ["I", "II", "III", "IV"]
    assert MEDICEAN_SATELLITES[0].sidereal_period_days == pytest.approx(1.769138, abs=1e-6)
    assert MEDICEAN_SATELLITES[1].sidereal_period_days == pytest.approx(3.551181, abs=1e-6)
    assert MEDICEAN_SATELLITES[2].sidereal_period_days == pytest.approx(7.154553, abs=1e-6)
    assert MEDICEAN_SATELLITES[3].sidereal_period_days == pytest.approx(16.689018, abs=1e-6)
    # 1:2:4 Laplace orbital-period ratios
    assert MEDICEAN_SATELLITES[1].sidereal_period_days / MEDICEAN_SATELLITES[0].sidereal_period_days == pytest.approx(2.007, abs=0.01)
    assert MEDICEAN_SATELLITES[2].sidereal_period_days / MEDICEAN_SATELLITES[1].sidereal_period_days == pytest.approx(2.015, abs=0.01)


def test_meeus_chapter_43_example_43a_benchmark() -> None:
    """Reproduce Meeus (Astronomical Algorithms 2nd ed., Ex. 43.a, 1992-12-16 0h TD)."""
    jd = 2_448_972.5
    cfg = medicean_moons_elongations(jd)
    assert cfg.jupiter_earth_distance_au == pytest.approx(5.6615, abs=0.002)
    assert cfg.phase_angle_deg == pytest.approx(-9.924, abs=0.02)
    assert cfg.jovicentric_earth_declination_deg == pytest.approx(-2.496, abs=0.02)

    io, eu, ga, ca = cfg.moons
    assert io.x_rj == pytest.approx(-3.45, abs=0.02)
    assert io.y_rj == pytest.approx(+0.21, abs=0.02)
    assert eu.x_rj == pytest.approx(+7.44, abs=0.02)
    assert eu.y_rj == pytest.approx(+0.25, abs=0.02)
    assert ga.x_rj == pytest.approx(+1.23, abs=0.02)
    assert ga.y_rj == pytest.approx(+0.65, abs=0.02)
    assert ca.x_rj == pytest.approx(+7.08, abs=0.02)
    assert ca.y_rj == pytest.approx(+1.10, abs=0.02)


@pytest.mark.parametrize(
    "year,month,day",
    [(1610, 1, 7), (1610, 1, 15), (1700, 6, 15), (1850, 3, 21), (2000, 1, 1), (2026, 5, 1), (2100, 12, 31)],
)
def test_laplace_resonance_invariant_across_five_centuries(year: int, month: int, day: int) -> None:
    """Laplace resonance lambda_1 - 3*lambda_2 + 2*lambda_3 == 180 deg holds across 1610-2100."""
    jd = julday(year, month, day, 12.0, calendar="gregorian")
    cfg = medicean_moons_elongations(jd)
    assert cfg.laplace_mean_angle_deg == pytest.approx(180.0, abs=0.05)
    assert abs(cfg.laplace_residual_deg) < 0.05


def test_medicean_angular_units_and_by_name_lookup() -> None:
    """Verify theta\" = x_RJ * R_J_km / Delta_km and lookup by name or Roman numeral."""
    jd = julday(1610, 1, 7, 17.0, calendar="gregorian")
    cfg = medicean_moons_elongations(jd)
    expected_arcsec_per_rj = (
        math.degrees(JUPITER_EQUATORIAL_RADIUS_KM / (cfg.jupiter_earth_distance_au * 149_597_870.7))
        * 3600.0
    )
    assert cfg.arcsec_per_rj == pytest.approx(expected_arcsec_per_rj, rel=1e-12)
    assert cfg.arcmin_per_rj == pytest.approx(cfg.arcsec_per_rj / 60.0, rel=1e-12)
    assert cfg.jupiter_apparent_diameter_arcsec == pytest.approx(2.0 * cfg.arcsec_per_rj, rel=1e-12)

    for m in cfg.moons:
        assert m.elongation_arcsec == pytest.approx(m.x_rj * cfg.arcsec_per_rj, rel=1e-12)
        assert m.elongation_arcmin == pytest.approx(m.elongation_arcsec / 60.0, rel=1e-12)
        if m.x_rj < 0.0:
            assert m.side == "East"
        elif m.x_rj > 0.0:
            assert m.side == "West"

    assert cfg.by_name("Io") == cfg.by_name("I") == cfg.by_name("io")
    assert cfg.by_name("Callisto") == cfg.by_name("IV")
    with pytest.raises(KeyError):
        cfg.by_name("Titan")


def test_medicean_io_occultation_and_transit_in_january_1610() -> None:
    """Verify occultation (|x|<1, z<0) on Jan 10 and transit (|x|<1, z>0) on Jan 11, 1610."""
    # Jan 10, 1610 ~18:22 UT: Io behind Jupiter ('sub Iove latitante', fol. 17v)
    jd_occ = julday(1610, 1, 10, 18.37, calendar="gregorian")
    cfg_occ = medicean_moons_elongations(jd_occ)
    io_occ = cfg_occ.by_name("Io")
    assert abs(io_occ.x_rj) < 0.2
    assert io_occ.z_rj < -5.5
    assert io_occ.in_occultation is True
    assert io_occ.in_transit is False
    assert io_occ.on_oblate_disk is True
    assert io_occ.visible_outside_disk is False
    assert "Io" not in cfg_occ.east_moons and "Io" not in cfg_occ.west_moons

    # Jan 11, 1610 ~15:36 UT: Io transiting in front of Jupiter
    jd_tr = julday(1610, 1, 11, 15.60, calendar="gregorian")
    cfg_tr = medicean_moons_elongations(jd_tr)
    io_tr = cfg_tr.by_name("Io")
    assert abs(io_tr.x_rj) < 0.2
    assert io_tr.z_rj > 5.5
    assert io_tr.in_transit is True
    assert io_tr.in_occultation is False
    assert io_tr.on_oblate_disk is True
    assert io_tr.visible_outside_disk is False
    assert "Io" not in cfg_tr.east_moons and "Io" not in cfg_tr.west_moons


def test_galileo_padua_jan_7_1610_two_east_one_west() -> None:
    """7 Jan 1610 (fol. 17r): Callisto far East, Io+Europa merged East, Ganymede West."""
    jd = julday(1610, 1, 7, 17.0, calendar="gregorian")
    cfg = medicean_moons_elongations(jd)
    io, eu, ga, ca = cfg.moons
    assert ca.x_rj < -20.0
    assert io.x_rj < -5.0 and eu.x_rj < -5.0
    assert abs(io.x_rj - eu.x_rj) < 0.15  # Visually merged (< 4\") in Galileo's ~20x scope
    assert ga.x_rj > +12.0
    assert cfg.east_moons == ("Callisto", "Europa", "Io")
    assert cfg.west_moons == ("Ganymede",)


def test_galileo_padua_jan_8_1610_three_west_in_a_row() -> None:
    """8 Jan 1610 (fol. 17v): Io, Europa, Ganymede all West in an ordered line."""
    jd = julday(1610, 1, 8, 17.0, calendar="gregorian")
    cfg = medicean_moons_elongations(jd)
    io, eu, ga, ca = cfg.moons
    assert 0.0 < io.x_rj < eu.x_rj < ga.x_rj
    assert ca.x_rj < -25.0  # Far East (~10.1'), outside Galileo's narrow initial view
    assert cfg.west_moons == ("Io", "Europa", "Ganymede")


def test_galileo_padua_jan_13_1610_first_sighting_of_all_four() -> None:
    """13 Jan 1610 (fol. 18v): 1 East (Europa ~2') and 3 West (Ganymede, Io, Callisto)."""
    jd = julday(1610, 1, 13, 18.0, calendar="gregorian")
    cfg = medicean_moons_elongations(jd)
    io, eu, ga, ca = cfg.moons
    assert eu.x_rj < -4.5
    assert eu.elongation_arcmin == pytest.approx(-2.0, abs=0.15)  # Galileo: 'minuta duo'
    assert 0.0 < ga.x_rj < io.x_rj < ca.x_rj
    assert cfg.east_moons == ("Europa",)
    assert cfg.west_moons == ("Ganymede", "Io", "Callisto")


def test_galileo_padua_jan_15_1610_all_four_west_in_line() -> None:
    """15 Jan 1610 hora 3 (fol. 18v-19r): all 4 moons strictly West in order I < II < III < IV."""
    jd = julday(1610, 1, 15, 19.0, calendar="gregorian")
    cfg = medicean_moons_elongations(jd)
    io, eu, ga, ca = cfg.moons
    assert 0.0 < io.x_rj < eu.x_rj < ga.x_rj < ca.x_rj
    assert cfg.east_moons == ()
    assert cfg.west_moons == ("Io", "Europa", "Ganymede", "Callisto")
    # Outer gap Callisto - Ganymede ~3.7' matches Galileo's 'minutis quatuor' (~4')
    assert 3.3 < (ca.elongation_arcmin - ga.elongation_arcmin) < 4.2


def test_galileo_padua_jan_15_hora_7_three_west_and_io_retreating() -> None:
    """15 Jan 1610 hora 7 (fol. 19r): Eu-Ga ~1.0' and Ga-Ca ~4.4' while Io retreats inward."""
    jd = julday(1610, 1, 15, 23.0, calendar="gregorian")
    cfg = medicean_moons_elongations(jd)
    io, eu, ga, ca = cfg.moons
    assert 0.0 < io.x_rj < 2.4
    assert (ga.elongation_arcmin - eu.elongation_arcmin) == pytest.approx(1.0, abs=0.15)
    assert (ca.elongation_arcmin - ga.elongation_arcmin) == pytest.approx(4.5, abs=0.20)


def test_audit_sidereus_nuncius_1610_log_all_eight_entries_pass() -> None:
    """Uniform optical model reproduces all 8 Padua entries (sides & apparent star counts)."""
    assert len(SIDEREUS_NUNCIUS_1610_LOG) == 8
    report = audit_sidereus_nuncius_log()
    assert report.entries_checked == 8
    assert report.sides_matched == 8
    assert report.apparent_counts_matched == 8
    assert report.all_sides_match is True
    assert report.all_apparent_counts_match is True
    assert report.max_laplace_residual_deg < 0.02

    # Verify Gregorian JD constants in SIDEREUS_NUNCIUS_1610_LOG match Swiss Ephemeris julday
    jan7 = SIDEREUS_NUNCIUS_1610_LOG[0]
    assert jan7.jd_ut == pytest.approx(julday(1610, 1, 7, 17.0, calendar="gregorian"), abs=1e-9)

    with pytest.raises(ValueError):
        audit_sidereus_nuncius_log(merge_threshold_rj=-0.1)
    with pytest.raises(ValueError):
        audit_sidereus_nuncius_log(glare_threshold_rj=0.5)
    with pytest.raises(ValueError):
        audit_sidereus_nuncius_log(glare_threshold_rj=5.0, fov_radius_rj=4.0)


def test_delta_t_parameter_and_strict_json_and_all_exports() -> None:
    """Verify delta_t_seconds propagation, strict RFC 8259 JSON, and __all__ integrity."""
    jd = julday(1610, 1, 7, 17.0, calendar="gregorian")
    c0 = medicean_moons_elongations(jd, delta_t_seconds=0.0)
    c120 = medicean_moons_elongations(jd, delta_t_seconds=120.0)
    assert c120.jde - c0.jde == pytest.approx(120.0 / 86_400.0, abs=1e-9)
    assert abs(c120.by_name("Io").x_rj - c0.by_name("Io").x_rj) < 0.05

    payload = {
        "tusi": tusi_couple_state(45.0, 1.0).to_dict(),
        "tusi_exact": verify_tusi_couple_exactness(1.0).to_dict(),
        "copernicus_obliq": copernicus_obliquity_libration(30.0).to_dict(),
        "tycho": tycho_star_diameter_paradox(60.0, 120.0).to_dict(),
        "bruno": bruno_exoplanet_visibility(1.34).to_dict(),
        "bruno_dark": bruno_exoplanet_visibility(1.34, phase_angle_deg=180.0).to_dict(),
        "lunar_mtn": galileo_lunar_mountain_height(0.05).to_dict(),
        "medicean": c0.to_dict(),
        "audit": audit_sidereus_nuncius_log().to_dict(),
        "satellites": [s.to_dict() for s in MEDICEAN_SATELLITES],
        "log": [e.to_dict() for e in SIDEREUS_NUNCIUS_1610_LOG],
        "arcsec_per_rad": ARCSEC_PER_RADIAN,
    }
    encoded = json.dumps(payload, allow_nan=False)
    decoded = json.loads(encoded)
    assert decoded["audit"]["all_sides_match"] is True
    assert decoded["bruno_dark"]["delta_mag"] is None

    # Every symbol in __all__ must exist on the module and be unique
    assert len(bg.__all__) == len(set(bg.__all__))
    for name in bg.__all__:
        assert hasattr(bg, name), f"Missing exported symbol: {name}"
