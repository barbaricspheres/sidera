"""v1.3.0: Toledan Tables (1080), Kepler Tabulae Rudolphinae (1627), Mars 8' proof & 8-engine classifier."""

from __future__ import annotations

import json
import math

import pytest

from sidera.core import norm360, signed_diff
from sidera.corpus import get_corpus_record
from sidera.ephem import julday
from sidera.historical_ephem import (
    ALL_EPHEMERIS_ENGINES,
    BODIES,
    EPHEMERIS_TRADITION_LABELS,
    JD_RUDOLPHINE_CHRISTI_LOCAL,
    JD_RUDOLPHINE_EPOCH_LOCAL,
    JD_TOLEDAN_HIJRA_ASTRONOMICAL_NOON,
    JD_TOLEDAN_HIJRA_NOON,
    JD_UT_RUDOLPHINE_CHRISTI_EPOCH,
    JD_UT_RUDOLPHINE_EPOCH,
    JD_UT_TOLEDAN_ASTRONOMICAL_EPOCH,
    JD_UT_TOLEDAN_EPOCH,
    KEPLER_MARS_VICARIOUS_E1,
    KEPLER_MARS_VICARIOUS_E2,
    MODELS,
    NODE_BODIES,
    RUDOLPHINE_EARTH_ECCENTRICITY,
    RUDOLPHINE_MARS_ECCENTRICITY,
    RUDOLPHINE_MOON_ANNUAL_EQ_DEG,
    RUDOLPHINE_MOON_PARAMS,
    RUDOLPHINE_MOON_VARIATION_DEG,
    RUDOLPHINE_OBLIQUITY_DEG,
    RUDOLPHINE_ORBITAL_ELEMENTS,
    RUDOLPHINE_PRECESSION_ARCSEC_PER_YR,
    RUDOLPHINE_PROVENANCE,
    TOLEDAN_DAILY_RATES,
    TOLEDAN_OBLIQUITY_DEG,
    TOLEDAN_PLANET_PARAMS,
    TOLEDAN_PROVENANCE,
    TOLEDAN_RADICES,
    TOLEDAN_SUN_APOGEE_SIDEREAL_DEG,
    TOLEDAN_SUN_E,
    TOLEDAN_SUN_MAX_EQ_DEG,
    TOLEDAN_TREPIDATION_EPICYCLE_DEG,
    TOLEDAN_TREPIDATION_MAX_DEG,
    TOLEDAN_TREPIDATION_PERIOD_ARABIC_YR,
    TOLEDAN_TREPIDATION_PERIOD_JULIAN_YR,
    TOLEDAN_TREPIDATION_RADIX_HIJRA_DEG,
    TOLEDAN_TREPIDATION_RATE_DEG_PER_DAY,
    TOLEDO_EAST_LON_DEG,
    URANIBORG_EAST_LON_DEG,
    EphemerisClassificationReport,
    KeplerEquationSolution,
    KeplerVicariousComparison,
    RudolphineLunarState,
    ToledanTrepidation,
    alfonsine_positions,
    alfonsine_precession,
    almagest_positions,
    classify_ephemeris_tradition,
    compare_historical_ephemerides,
    eccentric_sun,
    kepler_mars_vicarious_vs_ellipse,
    rudolphine_lunar_state,
    rudolphine_positions,
    solve_kepler_equation,
    swiss_positions,
    toledan_positions,
    toledan_trepidation,
    toledan_trepidation_equation,
)
from sidera.ptolemy import sexagesimal
from sidera.ptolemy_latitudes import epicycle_geometry


# ---------------------------------------------------------------------------
# 1. Toledan Tables (ca. AD 1080, al-Zarqali, Toledo) & Thabit Trepidation
# ---------------------------------------------------------------------------


def test_toledan_fundamental_constants_and_epochs():
    assert JD_TOLEDAN_HIJRA_NOON == 1948439.0
    assert JD_TOLEDAN_HIJRA_ASTRONOMICAL_NOON == 1948438.0
    assert JD_TOLEDAN_HIJRA_NOON - JD_TOLEDAN_HIJRA_ASTRONOMICAL_NOON == 1.0
    assert JD_UT_TOLEDAN_EPOCH == pytest.approx(1948439.0 - TOLEDO_EAST_LON_DEG / 360.0, abs=1e-12)
    assert JD_UT_TOLEDAN_ASTRONOMICAL_EPOCH == pytest.approx(1948438.0 - TOLEDO_EAST_LON_DEG / 360.0, abs=1e-12)
    assert TOLEDAN_OBLIQUITY_DEG == pytest.approx(sexagesimal(23, 33, 30), abs=1e-12)
    assert TOLEDAN_TREPIDATION_MAX_DEG == pytest.approx(sexagesimal(10, 45, 0), abs=1e-12)
    assert TOLEDAN_TREPIDATION_EPICYCLE_DEG == pytest.approx(sexagesimal(4, 18, 43), abs=1e-12)
    assert TOLEDAN_TREPIDATION_RADIX_HIJRA_DEG == pytest.approx(sexagesimal(1, 34, 2), abs=1e-12)
    assert TOLEDAN_TREPIDATION_PERIOD_ARABIC_YR == pytest.approx(4181.54, abs=0.2)
    assert TOLEDAN_TREPIDATION_PERIOD_JULIAN_YR == pytest.approx(4056.95, abs=0.2)
    assert TOLEDAN_SUN_APOGEE_SIDEREAL_DEG == pytest.approx(sexagesimal(77, 50, 0), abs=1e-12)
    assert TOLEDAN_SUN_MAX_EQ_DEG == pytest.approx(sexagesimal(1, 59, 10), abs=1e-12)
    assert TOLEDAN_SUN_E == pytest.approx(sexagesimal(2, 4, 45), abs=1e-12)


@pytest.mark.parametrize(
    "arg_deg,printed_pb11_deg",
    [
        (0.0, 0.0),
        (5.0, sexagesimal(0, 55, 53)),
        (15.0, sexagesimal(2, 46, 1)),
        (30.0, sexagesimal(5, 21, 5)),
        (45.0, sexagesimal(7, 34, 44)),
        (60.0, sexagesimal(9, 17, 45)),
        (75.0, sexagesimal(10, 22, 46)),
        (90.0, sexagesimal(10, 45, 0)),
        (180.0, 0.0),
        (270.0, -sexagesimal(10, 45, 0)),
    ],
)
def test_thabit_trepidation_equation_matches_toledan_pb11_table(arg_deg, printed_pb11_deg):
    got = toledan_trepidation_equation(arg_deg)
    assert abs(got - printed_pb11_deg) * 3600.0 < 1.5


def test_thabit_pure_trepidation_bounds_zero_linear_and_alfonsine_contrast():
    # Sweep full 4,200-year cycle: strictly bounded by +/-10;45 deg with zero linear drift
    step_days = 365.25 * 20.0
    vals = []
    for i in range(220):
        t = toledan_trepidation(JD_UT_TOLEDAN_ASTRONOMICAL_EPOCH - 500 * 365.25 + i * step_days)
        assert isinstance(t, ToledanTrepidation)
        assert t.linear_deg == 0.0
        assert t.total_deg == t.trepidation_deg
        assert t.obliquity_deg == pytest.approx(sexagesimal(23, 33, 30), abs=1e-12)
        assert abs(t.trepidation_deg) <= TOLEDAN_TREPIDATION_MAX_DEG + 1e-12
        vals.append(t.trepidation_deg)
    assert max(vals) > 10.74
    assert min(vals) < -10.74

    # Historical arc: crosses ~0 deg in late antiquity (~AD 605), rises to +7.2..+9.0 deg in 11th-13th c.
    t_605 = toledan_trepidation(julday(605, 1, 1, 12.0, calendar="julian"))
    t_1080 = toledan_trepidation(julday(1080, 1, 1, 12.0, calendar="julian"))
    t_1252 = toledan_trepidation(julday(1252, 6, 1, 12.0, calendar="julian"))
    t_1500 = toledan_trepidation(julday(1500, 1, 1, 12.0, calendar="julian"))
    assert abs(t_605.trepidation_deg) < 0.15
    assert 7.0 < t_1080.trepidation_deg < 7.4
    assert 8.8 < t_1252.trepidation_deg < 9.3
    assert 10.4 < t_1500.trepidation_deg < 10.75

    # Sharp contrast against 1483 Parisian Alfonsine (49,000-yr linear + +/-9 deg trepidation)
    alf_1500 = alfonsine_precession(julday(1500, 1, 1, 12.0, calendar="julian"))
    assert alf_1500.linear_deg > 10.5
    assert alf_1500.total_deg - t_1500.total_deg > 8.5

    # Strict JSON serialization
    payload = t_1080.to_dict()
    assert json.loads(json.dumps(payload, allow_nan=False))["linear_deg"] == 0.0


def test_toledan_solar_and_venus_equation_maxima_and_moving_apogee():
    sun_max = max(
        abs(signed_diff(eccentric_sun(float(k), 0.0, TOLEDAN_SUN_E), float(k)))
        for k in range(1, 180)
    )
    assert sun_max == pytest.approx(TOLEDAN_SUN_MAX_EQ_DEG, abs=2.0 / 3600.0)

    # Venus uses half solar eccentricity -> identical 1;59,10 max eq_c (Toomer 1968 p. 65)
    vp = TOLEDAN_PLANET_PARAMS["Venus"]
    ven_max = max(
        abs(signed_diff(epicycle_geometry("Venus", float(k), 0.0, 0.0, vp["e"], vp["r"]).k_true_deg, float(k)))
        for k in range(1, 180)
    )
    assert ven_max == pytest.approx(TOLEDAN_SUN_MAX_EQ_DEG, abs=3.0 / 60.0)

    # Tropical solar & Venus apogee equals fixed sidereal 77;50 + Thabit trepidation
    jd_1080 = julday(1080, 1, 1, 12.0, calendar="julian")
    pos = toledan_positions(jd_1080)
    tr = toledan_trepidation(jd_1080).trepidation_deg
    assert pos["Sun"].apogee_deg == pytest.approx(norm360(TOLEDAN_SUN_APOGEE_SIDEREAL_DEG + tr), abs=1e-9)
    assert pos["Venus"].apogee_deg == pytest.approx(pos["Sun"].apogee_deg, abs=1e-9)
    assert 84.9 < pos["Sun"].apogee_deg < 85.2


def test_toledan_positions_ad1080_ad1200_and_provenance():
    jd_1080 = julday(1080, 1, 1, 12.0, calendar="julian")
    tol = toledan_positions(jd_1080)
    sw = swiss_positions(jd_1080)
    alm = almagest_positions(jd_1080)
    assert set(tol.keys()) == set(BODIES + NODE_BODIES)
    for b in BODIES + NODE_BODIES:
        assert tol[b].model == "toledan"
        assert 0.0 <= tol[b].lon_deg < 360.0
        assert abs(tol[b].lat_deg) <= 9.0
    # Sun matches AD 1080 sky to < 0.12 deg, Jupiter < 0.3 deg, Venus < 0.5 deg
    assert abs(signed_diff(tol["Sun"].lon_deg, sw["Sun"].lon_deg)) < 0.12
    assert abs(signed_diff(tol["Jupiter"].lon_deg, sw["Jupiter"].lon_deg)) < 0.3
    assert abs(signed_diff(tol["Venus"].lon_deg, sw["Venus"].lon_deg)) < 0.5
    assert abs(signed_diff(tol["AscendingNode"].lon_deg, sw["AscendingNode"].lon_deg)) < 0.6
    assert abs(signed_diff(tol["DescendingNode"].lon_deg, tol["AscendingNode"].lon_deg)) == pytest.approx(180.0, abs=1e-9)

    # Beats unmodified Almagest decisively at AD 1080
    tol_rms = math.sqrt(sum(signed_diff(tol[b].lon_deg, sw[b].lon_deg) ** 2 for b in BODIES) / len(BODIES))
    alm_rms = math.sqrt(sum(signed_diff(alm[b].lon_deg, sw[b].lon_deg) ** 2 for b in BODIES) / len(BODIES))
    assert tol_rms < 1.3
    assert alm_rms > 4.5
    assert tol_rms < alm_rms / 3.5

    # Retrograde lunar node motion check
    tol2 = toledan_positions(jd_1080 + 100.0)
    dnode = signed_diff(tol2["AscendingNode"].lon_deg, tol["AscendingNode"].lon_deg)
    assert -5.4 < dnode < -5.2

    # Provenance & catalog completeness
    assert len(TOLEDAN_DAILY_RATES) == 9
    assert len(TOLEDAN_RADICES) == 7
    assert len(TOLEDAN_PLANET_PARAMS) == 5
    assert "Toomer" in TOLEDAN_PROVENANCE["edition"]
    assert "Pedersen" in TOLEDAN_PROVENANCE["edition"]
    assert "PAL Munich" in TOLEDAN_PROVENANCE["edition"]
    assert "10;45" in TOLEDAN_PROVENANCE["trepidation"]
    assert "77;50" in TOLEDAN_PROVENANCE["solar_and_planetary"]


# ---------------------------------------------------------------------------
# 2. Kepler's Equation Solver (Newton-Raphson < 1e-13 rad)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ecc", [0.0, 0.006923, 0.01800, 0.04822, 0.05700, 0.092648, 0.21000, 0.5, 0.9, 0.99])
@pytest.mark.parametrize("m_deg", [0.0, 1.0, 45.0, 90.0, 135.0, 179.0, 180.0, 270.0, 359.0])
def test_kepler_equation_newton_raphson_convergence_sub_1e13(ecc, m_deg):
    sol = solve_kepler_equation(m_deg, ecc)
    assert isinstance(sol, KeplerEquationSolution)
    assert sol.residual_rad < 1e-13
    assert sol.iterations >= 1
    # Verify M = E - e*sin(E) directly
    e_rad = math.radians(sol.eccentric_anomaly_deg)
    m_check = norm360(math.degrees(e_rad - ecc * math.sin(e_rad)))
    assert abs(signed_diff(m_check, norm360(m_deg))) < 1e-11
    # Verify exact radius factor r/a = 1 - e cos E
    assert sol.radius_factor == pytest.approx(1.0 - ecc * math.cos(e_rad), abs=1e-14)
    assert (1.0 - ecc) - 1e-12 <= sol.radius_factor <= (1.0 + ecc) + 1e-12


@pytest.mark.parametrize(
    "planet,printed_true_anom_at_E90_from_aphelion",
    [
        ("Earth", sexagesimal(88, 58, 7)),
        ("Saturn", sexagesimal(86, 43, 56)),
        ("Jupiter", sexagesimal(87, 14, 10)),
        ("Mars", sexagesimal(84, 41, 3)),
        ("Venus", sexagesimal(89, 36, 12)),
        ("Mercury", sexagesimal(77, 52, 40)),
    ],
)
def test_kepler_1627_printed_true_anomaly_at_E90_tables(planet, printed_true_anom_at_E90_from_aphelion):
    # In Kepler 1627 tables, E=90 deg from aphelion corresponds to M_ap = 90 deg + e (rad),
    # i.e. M_peri = 270 deg - e (rad) -> true anomaly from aphelion = 180 - nu_peri (mod 360).
    e = RUDOLPHINE_ORBITAL_ELEMENTS[planet]["e"]
    m_ap_deg = 90.0 + math.degrees(e)
    sol = solve_kepler_equation(m_ap_deg + 180.0, e)
    nu_ap = norm360(sol.true_anomaly_deg - 180.0)
    assert abs(signed_diff(nu_ap, printed_true_anom_at_E90_from_aphelion)) * 3600.0 < 2.0


def test_kepler_equation_invalid_eccentricity_and_json():
    for bad_e in (-0.1, 1.0, 1.25):
        with pytest.raises(ValueError):
            solve_kepler_equation(45.0, bad_e)
    d = solve_kepler_equation(45.0, RUDOLPHINE_MARS_ECCENTRICITY).to_dict()
    assert json.loads(json.dumps(d, allow_nan=False))["residual_rad"] < 1e-13


# ---------------------------------------------------------------------------
# 3. Kepler's Astronomia Nova (1609) Mars 8' Vicarious-vs-Ellipse Proof
# ---------------------------------------------------------------------------


def test_kepler_mars_vicarious_vs_ellipse_octant_8_arcmin_proof():
    assert KEPLER_MARS_VICARIOUS_E1 == pytest.approx(0.11332, abs=1e-9)
    assert KEPLER_MARS_VICARIOUS_E2 == pytest.approx(0.07232, abs=1e-9)
    assert RUDOLPHINE_MARS_ECCENTRICITY == pytest.approx(0.092648, abs=1e-9)

    # 1. Apsides (M = 0, 180): zero longitude error, but vicarious radius errs by ~2.3% / +1.9%
    c0 = kepler_mars_vicarious_vs_ellipse(0.0)
    c180 = kepler_mars_vicarious_vs_ellipse(180.0)
    assert isinstance(c0, KeplerVicariousComparison)
    assert c0.kepler_residual_rad < 1e-13
    assert abs(c0.bisected_minus_ellipse_arcmin) < 1e-9
    assert abs(c0.vicarious_minus_ellipse_arcmin) < 1e-9
    assert abs(c180.bisected_minus_ellipse_arcmin) < 1e-9
    assert c0.vicarious_radius_error_pct < -2.0
    assert c180.vicarious_radius_error_pct > 1.7

    # 2. Octants (M = 45 deg & 135 deg): the famous ~8' discrepancy!
    c45 = kepler_mars_vicarious_vs_ellipse(45.0)
    c135 = kepler_mars_vicarious_vs_ellipse(135.0)
    assert 7.9 <= abs(c45.bisected_minus_vicarious_arcmin) <= 8.5
    assert 8.0 <= abs(c45.bisected_minus_ellipse_arcmin) <= 9.0
    assert 5.0 <= abs(c135.bisected_minus_ellipse_arcmin) <= 7.0
    assert 7.0 <= abs(c45.lunula_circle_minus_ellipse_arcmin) <= 7.5
    assert 7.0 <= abs(c135.lunula_circle_minus_ellipse_arcmin) <= 7.5

    # 3. Full 360-deg orbit sweep: Ch. 16 unbisected vicarious matches ellipse longitudes to < 2' everywhere!
    sweep = [kepler_mars_vicarious_vs_ellipse(float(m)) for m in range(360)]
    max_vic_lon = max(abs(c.vicarious_minus_ellipse_arcmin) for c in sweep)
    max_bis_vic = max(abs(c.bisected_minus_vicarious_arcmin) for c in sweep)
    max_bis_ell = max(abs(c.bisected_minus_ellipse_arcmin) for c in sweep)
    assert max_vic_lon < 1.5
    assert 7.9 <= max_bis_vic <= 8.5
    assert 8.5 <= max_bis_ell <= 9.0

    # 4. Exact odd symmetry across perihelion (M vs 360 - M) & strict JSON serialization
    c315 = kepler_mars_vicarious_vs_ellipse(315.0)
    assert c45.bisected_minus_ellipse_arcmin == pytest.approx(-c315.bisected_minus_ellipse_arcmin, abs=1e-9)
    assert c45.bisected_minus_vicarious_arcmin == pytest.approx(-c315.bisected_minus_vicarious_arcmin, abs=1e-9)
    payload = c45.to_dict()
    assert json.loads(json.dumps(payload, allow_nan=False))["mean_anomaly_deg"] == 45.0


# ---------------------------------------------------------------------------
# 4. Kepler (1627) Tabulae Rudolphinae & Tycho/Kepler Lunar Model
# ---------------------------------------------------------------------------


def test_rudolphine_1627_constants_epochs_and_365d_motions():
    assert URANIBORG_EAST_LON_DEG == pytest.approx(sexagesimal(12, 41, 46), abs=1e-12)
    assert JD_RUDOLPHINE_CHRISTI_LOCAL == 1721424.0
    assert JD_RUDOLPHINE_EPOCH_LOCAL == 2305824.0
    assert JD_RUDOLPHINE_EPOCH_LOCAL - JD_RUDOLPHINE_CHRISTI_LOCAL == 584400.0
    assert JD_UT_RUDOLPHINE_EPOCH - JD_UT_RUDOLPHINE_CHRISTI_EPOCH == pytest.approx(584400.0, abs=1e-9)
    assert RUDOLPHINE_PRECESSION_ARCSEC_PER_YR == 51.0
    assert RUDOLPHINE_OBLIQUITY_DEG == pytest.approx(sexagesimal(23, 31, 30), abs=1e-12)
    assert RUDOLPHINE_EARTH_ECCENTRICITY == 0.01800

    # Cross-check 365-day motions implied by Christi -> 1600 radices against Kepler's printed 365d rows!
    expected_365d = {
        "Earth": sexagesimal(359, 45, 40),
        "Saturn": sexagesimal(12, 13, 36),
        "Jupiter": sexagesimal(30, 20, 32),
        "Mars": sexagesimal(191, 17, 8),
        "Venus": sexagesimal(224, 47, 36),
        "Mercury": sexagesimal(53, 43, 15),
    }
    for body, want_365 in expected_365d.items():
        got_365 = (RUDOLPHINE_ORBITAL_ELEMENTS[body]["n_deg_per_day"] * 365.0) % 360.0
        assert abs(signed_diff(got_365, want_365)) * 3600.0 < 3.0, (body, got_365, want_365)

    # Lunar 365-day motions match printed p. 78 rows to < 3"
    assert abs(signed_diff((RUDOLPHINE_MOON_PARAMS["n_L_deg_per_day"] * 365.0) % 360.0, 120.0 + sexagesimal(9, 23, 3))) * 3600.0 < 3.0
    assert abs(signed_diff((-RUDOLPHINE_MOON_PARAMS["n_Omega_deg_per_day"] * 365.0) % 360.0, sexagesimal(19, 19, 43))) * 3600.0 < 3.0


def test_rudolphine_1627_worked_example_1590_maestlin_mars_venus_occultation():
    # Tabulae Rudolphinae (Ulm 1627) Praecepta pp. 68-69: 1590-10-03 05:00 Julian Uraniborg mean time
    jd_1590_ut = julday(1590, 10, 3, 5.0, calendar="julian") - URANIBORG_EAST_LON_DEG / 360.0
    pos = rudolphine_positions(jd_1590_ut)
    # Sun: 19;21,47 Libra (199.36306 deg) -> reproduces to -2.3 arcsec!
    assert abs(signed_diff(pos["Sun"].lon_deg, 180.0 + sexagesimal(19, 21, 47))) * 3600.0 < 5.0
    # Mars: 15;31,12 Virgo (165.52000 deg), lat +1;16 N -> reproduces to -8.3 arcsec!
    assert abs(signed_diff(pos["Mars"].lon_deg, 150.0 + sexagesimal(15, 31, 12))) * 3600.0 < 15.0
    assert abs(pos["Mars"].lat_deg - sexagesimal(1, 16, 0)) * 60.0 < 0.5
    # Venus: 15;27,14 Virgo (165.45389 deg), lat +1;16 N -> reproduces to -2.5 arcsec!
    assert abs(signed_diff(pos["Venus"].lon_deg, 150.0 + sexagesimal(15, 27, 14))) * 3600.0 < 5.0
    assert abs(pos["Venus"].lat_deg - sexagesimal(1, 16, 0)) * 60.0 < 0.5


def test_rudolphine_tycho_lunar_variation_40m30s_annual_eq_11m_and_inclination():
    assert RUDOLPHINE_MOON_VARIATION_DEG == pytest.approx(sexagesimal(0, 40, 30), abs=1e-12)
    assert RUDOLPHINE_MOON_ANNUAL_EQ_DEG == pytest.approx(sexagesimal(0, 11, 0), abs=1e-12)

    # Tycho Variation = +40'30" sin(2D): 0 at syzygy/quadrature, +/-40'30" at octants
    for d_deg, want_var in [
        (0.0, 0.0),
        (45.0, sexagesimal(0, 40, 30)),
        (90.0, 0.0),
        (135.0, -sexagesimal(0, 40, 30)),
        (180.0, 0.0),
        (225.0, sexagesimal(0, 40, 30)),
        (315.0, -sexagesimal(0, 40, 30)),
    ]:
        st = rudolphine_lunar_state(0.0, 0.0, d_deg, 0.0, 0.0)
        assert isinstance(st, RudolphineLunarState)
        assert st.variation_deg == pytest.approx(want_var, abs=1e-9)

    # Tycho/Kepler Annual Equation = -11'00" sin(M_sun_peri)
    assert rudolphine_lunar_state(0.0, 0.0, 0.0, 0.0, 0.0).annual_equation_deg == pytest.approx(0.0, abs=1e-9)
    assert rudolphine_lunar_state(0.0, 90.0, 0.0, 0.0, 0.0).annual_equation_deg == pytest.approx(-sexagesimal(0, 11, 0), abs=1e-9)
    assert rudolphine_lunar_state(0.0, 270.0, 0.0, 0.0, 0.0).annual_equation_deg == pytest.approx(sexagesimal(0, 11, 0), abs=1e-9)

    # Oscillating inclination 5;00..5;17,30 & nodal oscillation +/-1;46
    st_node = rudolphine_lunar_state(0.0, 0.0, 90.0, 0.0, 0.0)
    st_quad = rudolphine_lunar_state(90.0, 0.0, 90.0, 0.0, 0.0)
    st_oct = rudolphine_lunar_state(45.0, 0.0, 90.0, 0.0, 0.0)
    assert st_node.inclination_deg == pytest.approx(sexagesimal(5, 17, 30), abs=1e-9)
    assert st_quad.inclination_deg == pytest.approx(sexagesimal(5, 0, 0), abs=1e-9)
    assert signed_diff(st_oct.true_node_deg, 0.0) == pytest.approx(sexagesimal(1, 46, 0), abs=1e-9)

    # Full-year 1601 accuracy against Swiss Ephemeris
    lon_errs, lat_errs = [], []
    for k in range(24):
        jd = JD_UT_RUDOLPHINE_EPOCH + k * 14.3
        rp, sp = rudolphine_positions(jd), swiss_positions(jd)
        lon_errs.append(signed_diff(rp["Moon"].lon_deg, sp["Moon"].lon_deg))
        lat_errs.append(rp["Moon"].lat_deg - sp["Moon"].lat_deg)
    assert math.sqrt(sum(e * e for e in lon_errs) / len(lon_errs)) < 0.14
    assert math.sqrt(sum(e * e for e in lat_errs) / len(lat_errs)) < 0.05
    assert json.loads(json.dumps(st_oct.to_dict(), allow_nan=False))["mean_node_deg"] == 0.0


def test_rudolphine_earth_eccentricity_8_arcmin_solar_signature_and_louis_xiv_1638():
    # Full-year 1638 solar signature: Kepler e=0.01800 vs modern e~0.01675 -> +/- ~7.8' sinusoid!
    sun_arcmins = [
        signed_diff(
            rudolphine_positions(julday(1638, 1, 1, 12.0, calendar="gregorian") + d)["Sun"].lon_deg,
            swiss_positions(julday(1638, 1, 1, 12.0, calendar="gregorian") + d)["Sun"].lon_deg,
        ) * 60.0
        for d in range(0, 366, 5)
    ]
    assert 7.4 <= max(sun_arcmins) <= 8.4
    assert -8.4 <= min(sun_arcmins) <= -7.4

    # Louis XIV (1638-09-05 11:02 UT): 7-planet Rudolphine vs Swiss < 0.12 deg RMS, Sun ~ -7.2'
    jd_louis = julday(1638, 9, 5, 11.02, calendar="gregorian")
    rp = rudolphine_positions(jd_louis)
    sp = swiss_positions(jd_louis)
    assert set(rp.keys()) == set(BODIES + NODE_BODIES)
    for b in BODIES + NODE_BODIES:
        assert rp[b].model == "rudolphine"
    rms = math.sqrt(sum(signed_diff(rp[b].lon_deg, sp[b].lon_deg) ** 2 for b in BODIES) / len(BODIES))
    assert rms < 0.12
    assert -8.0 < signed_diff(rp["Sun"].lon_deg, sp["Sun"].lon_deg) * 60.0 < -6.5
    assert abs(signed_diff(rp["DescendingNode"].lon_deg, rp["AscendingNode"].lon_deg)) == pytest.approx(180.0, abs=1e-9)

    # Provenance checks
    assert "1627" in RUDOLPHINE_PROVENANCE["edition"]
    assert "Uraniborg" in RUDOLPHINE_PROVENANCE["meridian_and_epoch"]
    assert "0.01800" in RUDOLPHINE_PROVENANCE["orbital_physics"]
    assert "24;57,36" in RUDOLPHINE_PROVENANCE["printed_errata_1627"]
    assert "Maestlin" in RUDOLPHINE_PROVENANCE["worked_example_1590"]


def test_rudolphine_morin_1661_charts_solar_signature_and_7planet_rms():
    # On Morin's 1661 printed Rudolphine charts, Kepler's e_Earth=0.01800 eliminates the +/-0.10-0.13 deg
    # Swiss solar residual down to < 0.01 deg (< 0.5 arcmin!) across 110 years (1501..1611)!
    for rid in (
        "morin_1661_cardano_rudolphine_1501",
        "morin_1583_campanus",
        "morin_1661_wallenstein",
        "morin_1661_richelieu",
        "morin_maria_ludovica_1611",
    ):
        rec = get_corpus_record(rid)
        rp = rudolphine_positions(rec.julian_day_ut)
        sp = swiss_positions(rec.julian_day_ut)
        obs_sun = rec.planets["Sun"].lon_deg
        err_rud = abs(signed_diff(obs_sun, rp["Sun"].lon_deg))
        err_sw = abs(signed_diff(obs_sun, sp["Sun"].lon_deg))
        assert err_rud < 0.01, (rid, err_rud)
        assert err_sw > 0.09, (rid, err_sw)
        assert err_rud < err_sw / 10.0

    # 7-planet RMS < 0.10 deg on Morin 1583, Richelieu 1585, and Maria Ludovica 1611;
    # Rudolphine beats modern Swiss on both Morin 1583 and Richelieu 1585!
    for rid in ("morin_1583_campanus", "morin_1661_richelieu"):
        rec = get_corpus_record(rid)
        att7 = {b: rec.planets[b].lon_deg for b in BODIES if b in rec.planets and rec.planets[b].attested}
        rep7 = classify_ephemeris_tradition(rec.julian_day_ut, att7)
        assert rep7.best_engine == "rudolphine", (rid, rep7.best_engine)
        assert rep7.best_rms_deg < 0.10, (rid, rep7.best_rms_deg)
        assert rep7.scores_by_engine["rudolphine"].rms_deg < rep7.scores_by_engine["swiss"].rms_deg

    rec_ml = get_corpus_record("morin_maria_ludovica_1611")
    att7_ml = {b: rec_ml.planets[b].lon_deg for b in BODIES if b in rec_ml.planets and rec_ml.planets[b].attested}
    rep_ml = classify_ephemeris_tradition(rec_ml.julian_day_ut, att7_ml)
    assert rep_ml.scores_by_engine["rudolphine"].rms_deg < 0.10


# ---------------------------------------------------------------------------
# 5. Eight-Engine Comparison & 2,000-Year Forensic Classifier Separation
# ---------------------------------------------------------------------------


def test_8engine_registry_labels_and_compare_table():
    assert len(ALL_EPHEMERIS_ENGINES) == 8
    assert ALL_EPHEMERIS_ENGINES == (
        "almagest",
        "handy_tables",
        "al_battani",
        "toledan",
        "alfonsine",
        "prutenic",
        "rudolphine",
        "swiss",
    )
    assert len(MODELS) == 7
    assert set(MODELS.keys()) == set(ALL_EPHEMERIS_ENGINES) - {"swiss"}
    assert set(EPHEMERIS_TRADITION_LABELS.keys()) == set(ALL_EPHEMERIS_ENGINES)

    jd = julday(1627, 6, 1, 12.0, calendar="gregorian")
    rows = compare_historical_ephemerides(jd)
    assert len(rows) == 9
    for r in rows:
        for eng in ALL_EPHEMERIS_ENGINES:
            assert 0.0 <= r[f"{eng}_lon_deg"] <= 360.0
            assert -10.0 <= r[f"{eng}_lat_deg"] <= 10.0
            if eng != "swiss":
                assert f"{eng}_dlon_deg" in r
    # Optional flag toggling works for new engines too
    rows_min = compare_historical_ephemerides(jd, include_toledan=False, include_rudolphine=False)
    assert "toledan_lon_deg" not in rows_min[0]
    assert "rudolphine_lon_deg" not in rows_min[0]
    assert "alfonsine_lon_deg" in rows_min[0]
    assert json.loads(json.dumps(rows, allow_nan=False))[0]["body"] == "Sun"


@pytest.mark.parametrize(
    "engine_key,jd_ut",
    [
        ("almagest", julday(150, 5, 1, 12.0, calendar="julian")),
        ("handy_tables", julday(475, 7, 18, 4.0, calendar="julian")),
        ("al_battani", julday(880, 3, 1, 12.0, calendar="julian")),
        ("toledan", julday(1080, 1, 1, 12.0, calendar="julian")),
        ("alfonsine", julday(1484, 10, 22, 12.0, calendar="julian")),
        ("prutenic", julday(1563, 8, 25, 12.0, calendar="julian")),
        ("rudolphine", julday(1627, 6, 1, 12.0, calendar="gregorian")),
        ("swiss", julday(1638, 9, 5, 11.02, calendar="gregorian")),
    ],
)
def test_8engine_classifier_exact_self_recovery_across_2000_years(engine_key, jd_ut):
    pos_fn = swiss_positions if engine_key == "swiss" else MODELS[engine_key]
    obs = {b: p.lon_deg for b, p in pos_fn(jd_ut).items() if b in BODIES}
    rep = classify_ephemeris_tradition(jd_ut, obs)
    assert isinstance(rep, EphemerisClassificationReport)
    assert rep.best_engine == engine_key
    assert rep.best_rms_deg == pytest.approx(0.0, abs=1e-9)
    assert rep.confidence == "decisive"
    assert math.isinf(rep.separation_ratio)
    assert len(rep.rankings) == 8
    assert [s.rank for s in rep.rankings] == list(range(1, 9))
    assert json.loads(json.dumps(rep.to_dict(), allow_nan=False))["best_engine"] == engine_key


def test_8engine_classifier_separates_toledan_from_alfonsine_and_rudolphine_from_swiss():
    # 1. Rounded (1') AD 1080 Toledan chart separates decisively from al_battani, alfonsine, and swiss
    jd_1080 = julday(1080, 6, 15, 12.0, calendar="julian")
    obs_tol = {b: round(p.lon_deg * 60.0) / 60.0 for b, p in toledan_positions(jd_1080).items() if b in BODIES}
    rep_tol = classify_ephemeris_tradition(jd_1080, obs_tol)
    assert rep_tol.best_engine == "toledan"
    assert rep_tol.confidence == "decisive"
    assert rep_tol.scores_by_engine["toledan"].rms_deg < 0.01
    assert rep_tol.scores_by_engine["alfonsine"].rms_deg > 0.5
    assert rep_tol.scores_by_engine["al_battani"].rms_deg > 0.5

    # 2. Rounded (1') 1638 Rudolphine chart separates decisively from modern Swiss via Kepler's 1627 elements!
    jd_1638 = julday(1638, 9, 5, 11.02, calendar="gregorian")
    obs_rud = {b: round(p.lon_deg * 60.0) / 60.0 for b, p in rudolphine_positions(jd_1638).items() if b in BODIES}
    rep_rud = classify_ephemeris_tradition(jd_1638, obs_rud)
    assert rep_rud.best_engine == "rudolphine"
    assert rep_rud.runner_up_engine == "swiss"
    assert rep_rud.confidence == "decisive"
    assert rep_rud.separation_ratio > 8.0
    assert rep_rud.scores_by_engine["prutenic"].rms_deg > 0.5
    assert rep_rud.scores_by_engine["alfonsine"].rms_deg > 2.0

    # 3. Rounded (1') 1638 modern chart separates decisively from Rudolphine!
    obs_sw = {b: round(p.lon_deg * 60.0) / 60.0 for b, p in swiss_positions(jd_1638).items() if b in BODIES}
    rep_sw = classify_ephemeris_tradition(jd_1638, obs_sw)
    assert rep_sw.best_engine == "swiss"
    assert rep_sw.runner_up_engine == "rudolphine"
    assert rep_sw.confidence == "decisive"
    assert rep_sw.separation_ratio > 8.0
