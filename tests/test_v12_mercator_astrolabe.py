"""Comprehensive test suite for sidera.mercator (v1.2.0).

Verifies all three pillars:
1. Stereographic planispheric astrolabe geometry (Ptolemy Planisphaerium,
   Hermannus Contractus, Louvain Renaissance astrolabes).
2. Mercator (1541/1569) conformal isometric latitude, Edward Wright (1599)
   secant-sum meridional parts, and loxodrome vs. orthodrome navigation.
3. Gerhard Mercator's 1569 Chronologia & Ptolemy's Almagest historical eclipse
   synchronisms (10 ancient eclipses, 721 BCE to AD 364).
"""

from __future__ import annotations

import json
import math

import pytest

from sidera.core import declination, norm360, right_ascension, signed_diff
from sidera.ephem import julday
from sidera.mercator import (
    CHRONOLOGIA_ECLIPSE_BENCHMARKS,
    EARTH_MEAN_RADIUS_KM,
    LOUVAIN_ASTROLABE_STARS,
    PTOLEMY_PLANISPHAERIUM_OBLIQUITY_DEG,
    RAD_TO_ARCMIN,
    RENAISSANCE_OBLIQUITY_DEG,
    astrolabe_almucantar_circle,
    astrolabe_azimuth_circle,
    astrolabe_declination_radius,
    astrolabe_ecliptic_circle,
    astrolabe_parallel_radii,
    astrolabe_plate_geometry,
    astrolabe_rete_star_xy,
    astrolabe_unequal_hour_circle,
    audit_all_chronologia_benchmarks,
    audit_chronologia_benchmark,
    audit_historical_eclipse,
    get_chronologia_benchmark,
    loxodrome_course,
    mercator_isometric_latitude,
    orthodrome_course,
    wright_meridional_parts_table,
)


# ---------------------------------------------------------------------------
# Pillar 1: Planispheric Astrolabe Geometry
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("equator_radius", [1.0, 60.0, 100.0, 250.0])
@pytest.mark.parametrize(
    "obliquity_deg",
    [PTOLEMY_PLANISPHAERIUM_OBLIQUITY_DEG, RENAISSANCE_OBLIQUITY_DEG, 23.439291],
)
def test_planisphaerium_geometric_mean_identity(equator_radius: float, obliquity_deg: float) -> None:
    """Ptolemy Planisphaerium §1: r_cancer * r_capricorn == r_equator**2 to < 1e-12."""
    res = astrolabe_parallel_radii(equator_radius=equator_radius, obliquity_deg=obliquity_deg)
    r_can, r_eq, r_cap = res  # verify 3-tuple unpacking matches attributes
    assert r_can == res.r_cancer
    assert r_eq == res.r_equator == equator_radius
    assert r_cap == res.r_capricorn
    assert 0.0 < r_can < r_eq < r_cap
    rel_err = abs(r_can * r_cap - r_eq * r_eq) / (r_eq * r_eq)
    assert rel_err < 1e-14
    assert res.geometric_mean_residual < 1e-10
    if equator_radius == 100.0:
        assert abs(r_can * r_cap - r_eq * r_eq) < 1e-11


def test_declination_radius_cardinal_points() -> None:
    assert astrolabe_declination_radius(90.0, 100.0) == pytest.approx(0.0, abs=1e-14)
    assert astrolabe_declination_radius(0.0, 100.0) == pytest.approx(100.0, abs=1e-12)
    assert astrolabe_declination_radius(45.0, 100.0) == pytest.approx(
        100.0 * math.tan(math.radians(22.5)), abs=1e-12
    )
    with pytest.raises(ValueError):
        astrolabe_declination_radius(-90.0, 100.0)
    with pytest.raises(ValueError):
        astrolabe_declination_radius(0.0, -10.0)


def test_ecliptic_circle_identities_and_all_360_degrees_incidence() -> None:
    """Every ecliptic point (0..359 deg) projects strictly onto the eccentric ecliptic circle."""
    eps = PTOLEMY_PLANISPHAERIUM_OBLIQUITY_DEG
    r_eq = 100.0
    ecl = astrolabe_ecliptic_circle(equator_radius=r_eq, obliquity_deg=eps)
    y_c, r_ecl = ecl
    assert y_c == pytest.approx(r_eq * math.tan(math.radians(eps)), abs=1e-12)
    assert r_ecl == pytest.approx(r_eq / math.cos(math.radians(eps)), abs=1e-12)
    assert y_c == pytest.approx(0.5 * (ecl.r_capricorn - ecl.r_cancer), abs=1e-12)
    assert r_ecl == pytest.approx(0.5 * (ecl.r_capricorn + ecl.r_cancer), abs=1e-12)

    # Verify equinoxes and solstices
    assert math.hypot(-r_eq - 0.0, 0.0 - y_c) == pytest.approx(r_ecl, abs=1e-11)
    assert math.hypot(+r_eq - 0.0, 0.0 - y_c) == pytest.approx(r_ecl, abs=1e-11)
    assert math.hypot(0.0, -ecl.r_cancer - y_c) == pytest.approx(r_ecl, abs=1e-11)
    assert math.hypot(0.0, +ecl.r_capricorn - y_c) == pytest.approx(r_ecl, abs=1e-11)

    # Sweep ecliptic longitudes 0..355 deg at 5-degree steps
    for lon in range(0, 360, 5):
        ra = right_ascension(float(lon), eps)
        dec = declination(float(lon), eps)
        x, y, _ = astrolabe_rete_star_xy(ra, dec, equator_radius=r_eq, obliquity_deg=eps)
        dist = math.hypot(x - ecl.center_x, y - ecl.center_offset_y)
        assert dist == pytest.approx(r_ecl, abs=1e-10)


def test_louvain_astrolabe_stars_projection() -> None:
    assert len(LOUVAIN_ASTROLABE_STARS) == 12
    inside_names = set()
    outside_names = set()
    for st in LOUVAIN_ASTROLABE_STARS:
        pt = astrolabe_rete_star_xy(st.ra_1551_deg, st.dec_1551_deg, equator_radius=100.0)
        x, y, r = pt
        assert math.hypot(x, y) == pytest.approx(r, abs=1e-12)
        if pt.inside_capricorn:
            inside_names.add(st.name)
        else:
            outside_names.add(st.name)
    assert {"Aldebaran", "Capella", "Sirius", "Regulus", "Spica", "Arcturus", "Vega", "Altair"} <= inside_names
    assert {"Antares", "Fomalhaut"} == outside_names


@pytest.mark.parametrize("lat_deg", [31.2, 36.0, 44.5, 48.0, 50.88])
def test_horizon_circle_passes_through_east_west_equinoxes(lat_deg: float) -> None:
    """Horizon (alt=0) has center_y = R*cot(phi), radius = R*csc(phi), passing through (±R, 0)."""
    r_eq = 100.0
    hor = astrolabe_almucantar_circle(0.0, lat_deg, equator_radius=r_eq)
    cy, rad = hor
    assert not hor.is_line
    phi = math.radians(lat_deg)
    assert cy == pytest.approx(r_eq / math.tan(phi), abs=1e-11)
    assert rad == pytest.approx(r_eq / math.sin(phi), abs=1e-11)
    # Passes strictly through East (-R, 0) and West (+R, 0)
    assert math.hypot(-r_eq, 0.0 - cy) == pytest.approx(rad, abs=1e-10)
    assert math.hypot(+r_eq, 0.0 - cy) == pytest.approx(rad, abs=1e-10)


def test_almucantar_zenith_pole_twilight_and_south_pole_degeneracy() -> None:
    # Zenith (alt=90) has zero radius at y_Z
    zen = astrolabe_almucantar_circle(90.0, 48.0, equator_radius=100.0)
    assert not zen.is_line
    assert zen.radius == pytest.approx(0.0, abs=1e-13)
    assert zen.center_y == pytest.approx(zen.zenith_y, abs=1e-12)

    # North Pole plate (lat=90): concentric circles centered on origin
    pole_alm = astrolabe_almucantar_circle(30.0, 90.0, equator_radius=100.0)
    assert not pole_alm.is_line
    assert pole_alm.center_y == pytest.approx(0.0, abs=1e-13)
    assert pole_alm.radius == pytest.approx(astrolabe_declination_radius(30.0, 100.0), abs=1e-12)

    # Twilight (-18 deg) at Louvain 50.88 N encloses the horizon
    hor = astrolabe_almucantar_circle(0.0, 50.88, equator_radius=100.0)
    twi = astrolabe_almucantar_circle(-18.0, 50.88, equator_radius=100.0)
    assert not twi.is_line
    assert twi.radius > hor.radius

    # South-pole degeneracy: sin(lat) + sin(alt) == 0 -> horizontal straight line
    eq_hor = astrolabe_almucantar_circle(0.0, 0.0, equator_radius=100.0)
    assert eq_hor.is_line
    assert math.isinf(eq_hor.radius)
    assert eq_hor.line_y == pytest.approx(0.0, abs=1e-13)

    twi_18 = astrolabe_almucantar_circle(-18.0, 18.0, equator_radius=100.0)
    assert twi_18.is_line
    assert twi_18.line_y == pytest.approx(-100.0 * math.tan(math.radians(18.0)), abs=1e-11)


@pytest.mark.parametrize("lat_deg", [31.2, 36.0, 44.5, 48.0, 50.88])
@pytest.mark.parametrize("az_deg", [15.0, 30.0, 60.0, 90.0, 120.0, 150.0, 225.0, 270.0, 315.0])
def test_azimuth_circle_passes_through_zenith_and_nadir(lat_deg: float, az_deg: float) -> None:
    """Every finite azimuth circle passes strictly through both stereographic Zenith and Nadir."""
    az = astrolabe_azimuth_circle(az_deg, lat_deg, equator_radius=100.0)
    cx, cy, rad = az
    assert not az.is_line
    assert az.nadir_y is not None
    # Zenith incidence
    assert math.hypot(0.0 - cx, az.zenith_y - cy) == pytest.approx(rad, abs=1e-10)
    # Nadir incidence
    assert math.hypot(0.0 - cx, az.nadir_y - cy) == pytest.approx(rad, abs=1e-10)


def test_azimuth_prime_vertical_meridian_and_opposite_symmetry() -> None:
    # Prime vertical (90 deg East / 270 deg West) passes through East (-R, 0) & West (+R, 0)
    pv = astrolabe_azimuth_circle(90.0, 44.5, equator_radius=100.0)
    assert not pv.is_line
    assert pv.center_x == pytest.approx(0.0, abs=1e-12)
    assert math.hypot(-100.0, 0.0 - pv.center_y) == pytest.approx(pv.radius, abs=1e-10)
    assert math.hypot(+100.0, 0.0 - pv.center_y) == pytest.approx(pv.radius, abs=1e-10)

    # Opposite azimuths lie on identical vertical circle
    az60 = astrolabe_azimuth_circle(60.0, 48.0, equator_radius=100.0)
    az240 = astrolabe_azimuth_circle(240.0, 48.0, equator_radius=100.0)
    assert az60.center_x == pytest.approx(az240.center_x, abs=1e-10)
    assert az60.center_y == pytest.approx(az240.center_y, abs=1e-10)
    assert az60.radius == pytest.approx(az240.radius, abs=1e-10)

    # Meridian (0 / 180) and North Pole degenerate to straight lines
    assert astrolabe_azimuth_circle(0.0, 48.0).is_line
    assert astrolabe_azimuth_circle(180.0, 48.0).is_line
    assert astrolabe_azimuth_circle(45.0, 90.0).is_line


def test_unified_spherical_incidence_rete_star_on_almucantar_and_azimuth() -> None:
    """Any celestial point (alt, az) converted to (RA, dec) at LST projects onto BOTH circles."""
    lat = 48.0  # Hermannus Contractus, Reichenau
    lst = 135.0
    r_eq = 100.0
    phi = math.radians(lat)

    for alt_deg in (0.0, 20.0, 45.0, 70.0):
        for az_deg in (30.0, 75.0, 120.0, 210.0, 270.0, 315.0):
            a_r = math.radians(alt_deg)
            az_r = math.radians(az_deg)
            sin_dec = math.sin(phi) * math.sin(a_r) + math.cos(phi) * math.cos(a_r) * math.cos(az_r)
            dec_deg = math.degrees(math.asin(sin_dec))
            y_h = -math.cos(a_r) * math.sin(az_r)
            x_h = math.cos(phi) * math.sin(a_r) - math.sin(phi) * math.cos(a_r) * math.cos(az_r)
            ha_deg = math.degrees(math.atan2(y_h, x_h))
            ra_deg = norm360(lst - ha_deg)

            pt = astrolabe_rete_star_xy(ra_deg, dec_deg, equator_radius=r_eq, lst_deg=lst)
            alm = astrolabe_almucantar_circle(alt_deg, lat, equator_radius=r_eq)
            azc = astrolabe_azimuth_circle(az_deg, lat, equator_radius=r_eq)

            assert math.hypot(pt.x - alm.center_x, pt.y - alm.center_y) == pytest.approx(
                alm.radius, abs=1e-9
            )
            assert math.hypot(pt.x - azc.center_x, pt.y - azc.center_y) == pytest.approx(
                azc.radius, abs=1e-9
            )


@pytest.mark.parametrize(
    ("lat_deg", "max_allowed_deg"),
    [
        (31.2, 0.05),   # Alexandria
        (36.0, 0.06),   # Rhodes (Ptolemy central clime)
        (44.5, 0.15),   # Bologna (Magini)
        (48.0, 0.20),   # Reichenau (Hermannus Contractus) -> < 0.2 deg!
        (50.88, 0.30),  # Louvain (Mercator)
    ],
)
def test_unequal_hour_circles_incidence_symmetry_and_accuracy(
    lat_deg: float, max_allowed_deg: float
) -> None:
    """3-point unequal hour circles hit all 3 tropic/equator points and track true curve closely."""
    hours = {k: astrolabe_unequal_hour_circle(k, lat_deg=lat_deg) for k in range(1, 12)}

    # Hour 6 = exact midnight meridian straight line
    assert hours[6].is_line
    assert hours[6].max_hour_angle_error_deg == 0.0

    for k in range(1, 12):
        h = hours[k]
        if k != 6:
            assert not h.is_line
            # Passes strictly through all three defining division points
            for px, py in (h.cancer_point, h.equator_point, h.capricorn_point):
                assert math.hypot(px - h.center_x, py - h.center_y) == pytest.approx(
                    h.radius, abs=1e-9
                )
            assert h.max_hour_angle_error_deg < max_allowed_deg

    # East-West mirror symmetry across midnight meridian
    for k in range(1, 6):
        left = hours[k]
        right = hours[12 - k]
        assert left.center_x == pytest.approx(-right.center_x, abs=1e-10)
        assert left.center_y == pytest.approx(right.center_y, abs=1e-10)
        assert left.radius == pytest.approx(right.radius, abs=1e-10)
        assert left.max_hour_angle_error_deg == pytest.approx(
            right.max_hour_angle_error_deg, abs=1e-10
        )


def test_unequal_hour_validation_and_full_plate_payload() -> None:
    with pytest.raises(ValueError):
        astrolabe_unequal_hour_circle(0, lat_deg=36.0)
    with pytest.raises(ValueError):
        astrolabe_unequal_hour_circle(12, lat_deg=36.0)
    with pytest.raises(ValueError):
        astrolabe_unequal_hour_circle(3, lat_deg=70.0)

    # Default lat_deg=36.0 works if omitted
    h3_default = astrolabe_unequal_hour_circle(3)
    assert h3_default.lat_deg == 36.0
    assert h3_default.max_hour_angle_error_deg < 0.06

    # Complete plate geometry bundle serializes cleanly to JSON
    plate = astrolabe_plate_geometry(50.88, equator_radius=100.0, obliquity_deg=23.5)
    assert len(plate.almucantars) == 8  # 10..80 deg
    assert len(plate.azimuths) == 6     # 0, 30, 60, 90, 120, 150
    assert len(plate.unequal_hours) == 11
    assert len(plate.rete_stars) == 12
    encoded = json.dumps(plate.to_dict())
    assert "r_capricorn" in encoded and "Aldebaran" in encoded


# ---------------------------------------------------------------------------
# Pillar 2: Mercator Projection, Wright (1599) Meridional Parts & Loxodromes
# ---------------------------------------------------------------------------


def test_mercator_isometric_latitude_exact_identities() -> None:
    eq = mercator_isometric_latitude(0.0)
    assert eq.psi_rad == 0.0
    assert eq.meridional_parts_arcmin == 0.0
    assert eq.scale_factor == 1.0

    # 60 deg N: psi = ln(2 + sqrt(3)), scale = 2.0, M ≈ 4527.36776'
    m60 = mercator_isometric_latitude(60.0)
    expected_psi = math.log(2.0 + math.sqrt(3.0))
    assert m60.psi_rad == pytest.approx(expected_psi, abs=1e-13)
    assert m60.meridional_parts_arcmin == pytest.approx(expected_psi * RAD_TO_ARCMIN, abs=1e-10)
    assert m60.meridional_parts_arcmin == pytest.approx(4527.36776, abs=1e-4)
    assert m60.scale_factor == pytest.approx(2.0, abs=1e-13)

    # Exact equivalence with ln tan(pi/4 + phi/2) across [-85, +85] deg
    for lat in (-85.0, -60.0, -30.0, -10.0, 10.0, 30.0, 50.88, 75.0, 85.0):
        iso = mercator_isometric_latitude(lat)
        ln_tan = math.log(math.tan(math.pi / 4.0 + math.radians(lat) / 2.0))
        assert iso.psi_rad == pytest.approx(ln_tan, abs=1e-13)

    # Odd symmetry
    m60s = mercator_isometric_latitude(-60.0)
    assert m60s.psi_rad == pytest.approx(-m60.psi_rad, abs=1e-13)
    assert m60s.meridional_parts_arcmin == pytest.approx(-m60.meridional_parts_arcmin, abs=1e-10)

    # Numerical derivative d(psi)/d(phi) == sec(phi)
    h = 1e-4
    phi_deg = 48.0
    num_deriv = (
        mercator_isometric_latitude(phi_deg + h).psi_rad
        - mercator_isometric_latitude(phi_deg - h).psi_rad
    ) / math.radians(2.0 * h)
    assert num_deriv == pytest.approx(1.0 / math.cos(math.radians(phi_deg)), rel=1e-10)

    with pytest.raises(ValueError):
        mercator_isometric_latitude(90.0)
    with pytest.raises(ValueError):
        mercator_isometric_latitude(-90.0)


def test_wright_1599_meridional_parts_convergence_at_60n() -> None:
    """Edward Wright (1599) 1' secant sum converges to exact ln tan within < 0.6' at 60 deg N."""
    w60 = wright_meridional_parts_table(60.0, step_arcmin=1.0)
    assert w60.num_steps == 3600
    assert len(w60.table_by_degree) == 60
    # Euler-Maclaurin prediction: +0.5 * (sec(60) - 1) = +0.5000'
    assert 0.49 < w60.error_arcmin < 0.51
    assert abs(w60.error_arcmin) < 0.6
    # Trapezoidal quadrature is O(h^2): < 0.001'
    assert abs(w60.trapezoidal_error_arcmin) < 1e-3

    # Wright 1610 second-edition 10" (1/6') step cuts error by ~6x
    w60_fine = wright_meridional_parts_table(60.0, step_arcmin=1.0 / 6.0)
    assert abs(w60_fine.error_arcmin) < 0.09
    assert abs(w60_fine.error_arcmin) < abs(w60.error_arcmin) / 5.5

    # Odd symmetry for Southern hemisphere and zero edge case
    w60s = wright_meridional_parts_table(-60.0, step_arcmin=1.0)
    assert w60s.wright_parts_arcmin == pytest.approx(-w60.wright_parts_arcmin, abs=1e-10)
    w0 = wright_meridional_parts_table(0.0)
    assert w0.wright_parts_arcmin == 0.0 and w0.num_steps == 0


def test_loxodrome_vs_orthodrome_cardinal_and_parallel_identities() -> None:
    # 1. Pure meridian: loxodrome == orthodrome exactly
    mer = orthodrome_course(10.0, 15.0, 50.0, 15.0)
    assert mer.initial_bearing_deg == pytest.approx(0.0, abs=1e-12)
    assert mer.final_bearing_deg == pytest.approx(0.0, abs=1e-12)
    assert mer.loxodrome_bearing_deg == pytest.approx(0.0, abs=1e-12)
    assert mer.rhumb_excess_km == pytest.approx(0.0, abs=1e-9)
    assert mer.distance_km == pytest.approx(
        EARTH_MEAN_RADIUS_KM * math.radians(40.0), abs=1e-6
    )

    # 2. Pure Equator: loxodrome == orthodrome exactly
    eq = orthodrome_course(0.0, -20.0, 0.0, 40.0)
    assert eq.initial_bearing_deg == pytest.approx(90.0, abs=1e-12)
    assert eq.loxodrome_bearing_deg == pytest.approx(90.0, abs=1e-12)
    assert eq.rhumb_excess_km == pytest.approx(0.0, abs=1e-9)
    assert eq.distance_km == pytest.approx(
        EARTH_MEAN_RADIUS_KM * math.radians(60.0), abs=1e-6
    )

    # 3. Non-equatorial parallel (50 N, 60 deg longitude span): rhumb > great circle
    par = orthodrome_course(50.0, 0.0, 50.0, 60.0)
    expected_lox_km = EARTH_MEAN_RADIUS_KM * math.cos(math.radians(50.0)) * math.radians(60.0)
    assert par.loxodrome_bearing_deg == pytest.approx(90.0, abs=1e-10)
    assert par.loxodrome_distance_km == pytest.approx(expected_lox_km, abs=1e-6)
    assert par.rhumb_excess_km > 80.0
    assert par.initial_bearing_deg < 90.0  # great circle curves poleward
    assert par.final_bearing_deg > 90.0


def test_loxodrome_vs_orthodrome_transatlantic_antimeridian_and_coincident() -> None:
    # Lisbon -> Santo Domingo (classic 16th-century Iberian-Mercator crossing)
    ib = orthodrome_course(38.72, -9.14, 18.49, -69.93)
    assert 240.0 < ib.loxodrome_bearing_deg < 260.0
    assert ib.rhumb_excess_km > 50.0
    assert ib.loxodrome_distance_km > ib.distance_km > 6000.0

    # Duisburg (Mercator's workshop!) -> New York
    merc = orthodrome_course(51.43, 6.76, 40.71, -74.01)
    assert merc.rhumb_excess_km > 200.0
    assert abs(merc.bearing_change_deg) > 45.0

    # Antimeridian shortest wrap: Tokyo (139.69 E) -> San Francisco (-122.42 E)
    pac = loxodrome_course(35.68, 139.69, 37.77, -122.42)
    assert pac.delta_lon_deg > 0.0  # eastward across Pacific (+97.89 deg)
    assert 80.0 < pac.bearing_deg < 95.0
    assert 8000.0 < pac.distance_km < 9500.0

    # Coincident points
    zero = orthodrome_course(50.88, 4.70, 50.88, 4.70)
    assert zero.distance_km == 0.0
    assert zero.loxodrome_distance_km == 0.0
    assert zero.rhumb_excess_km == 0.0
    assert json.dumps(zero.to_dict())


# ---------------------------------------------------------------------------
# Pillar 3: Mercator's 1569 Chronologia Historical Eclipse Synchronisms
# ---------------------------------------------------------------------------


def test_all_10_chronologia_benchmarks_confirmed_syzygy_node_and_visibility() -> None:
    """All 10 canonical Almagest/Chronologia eclipses verify syzygy, node limit, & local visibility."""
    assert len(CHRONOLOGIA_ECLIPSE_BENCHMARKS) == 10
    results = audit_all_chronologia_benchmarks()
    assert len(results) == 10

    for spec, res in zip(CHRONOLOGIA_ECLIPSE_BENCHMARKS, results):
        assert res.benchmark_key == spec.key
        assert res.kind == spec.kind
        assert res.syzygy_residual_deg < 1e-5
        limit = 13.0 if spec.kind == "lunar" else 18.0
        assert res.node_distance_deg < limit, f"{spec.key}: node_distance={res.node_distance_deg}"
        assert res.within_eclipse_limit is True
        assert res.global_eclipse_occurred is True
        assert res.magnitude > 0.05, f"{spec.key}: magnitude={res.magnitude}"
        assert res.locally_visible is True, f"{spec.key}: not locally visible"
        assert 0.88 < res.lunar_horizontal_parallax_deg < 1.05
        # Verify JSON serializability of every result
        assert json.dumps(res.to_dict())


def test_chronologia_almagest_anchor_eclipses_specifics() -> None:
    """Spot-check Ptolemy's Almagest IV.6/IV.9/VI.5 and Theon's AD 364 eyewitness eclipse."""
    # -720-03-19 Mardokempados Year 1 (Nabonassar Year 27), Babylon total lunar eclipse
    m1 = audit_chronologia_benchmark("mardokempados_721bc")
    assert m1.nabonassar_year == 27
    assert m1.eclipse_type == "total"
    assert m1.magnitude > 1.3
    assert m1.local_altitude_greatest_deg > 30.0

    # -490-04-25 Darius I Year 31 (Nabonassar Year 257), Babylon shallow southern partial
    dar = audit_chronologia_benchmark("darius_491bc")
    assert dar.nabonassar_year == 257
    assert dar.eclipse_type == "partial"
    assert 0.05 < dar.magnitude < 0.30
    assert dar.local_altitude_greatest_deg > 30.0

    # -330-09-20 Arbela / Gaugamela Alexander total lunar eclipse
    arb = audit_chronologia_benchmark("arbela_331bc")
    assert arb.eclipse_type == "total"
    assert arb.magnitude > 1.1
    assert arb.local_altitude_greatest_deg > 25.0

    # -140-01-27 Hipparchus Rhodes partial lunar eclipse
    hip = audit_chronologia_benchmark("hipparchus_141bc")
    assert hip.eclipse_type == "partial"
    assert 0.15 < hip.magnitude < 0.45
    assert hip.local_altitude_greatest_deg > 40.0

    # AD 136-03-06 Hadrian Year 20 (Nabonassar Year 883), Alexandria partial lunar eclipse
    had = audit_chronologia_benchmark("hadrian_ad136")
    assert had.nabonassar_year == 883
    assert had.eclipse_type == "partial"
    assert 0.35 < had.magnitude < 0.65
    assert had.local_altitude_greatest_deg > 25.0

    # AD 364-06-16 Theon of Alexandria eyewitness solar eclipse (Basel 1538 pp. 332-335)
    theon = audit_chronologia_benchmark("theon_ad364")
    assert theon.eclipse_type == "partial"
    assert 0.25 < theon.magnitude < 0.50
    assert theon.solar_obscuration_fraction is not None and 0.15 < theon.solar_obscuration_fraction < 0.35
    assert theon.local_altitude_greatest_deg > 25.0


def test_chronologia_classical_and_paschal_eclipses_thales_thucydides_phlegon_jerusalem() -> None:
    # -584-05-28 Thales / Battle of Halys solar eclipse
    th = audit_chronologia_benchmark("thales_585bc")
    assert th.magnitude > 0.90
    assert th.local_altitude_greatest_deg > 0.0

    # -430-08-03 Thucydides Athens Peloponnesian War Year 1 solar eclipse
    thu = audit_chronologia_benchmark("thucydides_431bc")
    assert thu.magnitude > 0.80
    assert thu.local_altitude_greatest_deg > 10.0

    # AD 29-11-24 Phlegon of Tralles Ol. 202 solar eclipse over Bithynia
    phl = audit_chronologia_benchmark("phlegon_ad29")
    assert phl.magnitude > 0.95
    assert phl.local_altitude_greatest_deg > 20.0

    # AD 33-04-03 Jerusalem Nisan 14 lunar eclipse: rises partially eclipsed!
    jer = audit_chronologia_benchmark("jerusalem_ad33")
    assert jer.eclipse_type == "partial"
    assert jer.magnitude > 0.45
    assert jer.local_altitude_greatest_deg < 0.0  # maximum occurs just before moonrise
    assert jer.local_max_altitude_during_eclipse_deg > 0.0  # visible before umbral end U4
    assert jer.locally_visible is True


def test_non_eclipse_syzygy_and_antipodal_non_visibility() -> None:
    # Ordinary Full Moon far from lunar nodes (2000-03-20): no eclipse
    jd_plain = julday(2000, 3, 20, 5.0, calendar="gregorian")
    plain = audit_historical_eclipse(jd_plain, kind="lunar", observer_lat=31.2, observer_lon=29.92)
    assert plain.syzygy_residual_deg < 1e-5
    assert plain.node_distance_deg > 20.0
    assert plain.within_eclipse_limit is False
    assert plain.global_eclipse_occurred is False
    assert plain.magnitude == 0.0
    assert plain.eclipse_type == "none"
    assert plain.locally_visible is False

    # Theon's AD 364 solar eclipse viewed from the antipodal South Pacific: global yes, local no
    spec_theon = get_chronologia_benchmark("theon_ad364")
    antipodal = audit_historical_eclipse(
        spec_theon.jd_approx,
        kind="solar",
        observer_lat=-31.20,
        observer_lon=-150.08,
    )
    assert antipodal.global_eclipse_occurred is True
    assert antipodal.locally_visible is False
    assert antipodal.magnitude == 0.0
    assert antipodal.eclipse_type == "none"

    with pytest.raises(KeyError):
        get_chronologia_benchmark("nonexistent_eclipse")
    with pytest.raises(ValueError):
        audit_historical_eclipse(jd_plain, kind="annular")
