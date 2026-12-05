"""Verification suite for sidera.directions (spherical primary directions).

Three tiers:
  A. Spherical identities and invariants (every system, every motion, all four
     quadrants, both hemispheres, circumpolar guards).
  B. Time keys, calendar arithmetic, circumambulation through the bounds,
     scanning, inversion, and rapt parallels against brute force.
  C. Primary-source benchmarks (Balbillus via Gansten 2012, Cardano/Ptolemy 1578,
     Regiomontanus 1559, Morin 1661, Placidus & Francobacci 1675, Partridge 1790).
"""

from __future__ import annotations

import math
import pathlib
import random

import pytest

from sidera import directions as D
from sidera.bounds import BoundSystem, bound_at
from sidera.core import declination, norm360, oblique_ascension, right_ascension, signed_diff
from sidera.directions import (
    PD_BENCHMARKS,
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
    aspect_point,
    direction_arc,
    dtheta_to_phase,
    equatorial_of,
    mundane_phase,
    regio_position,
)

ARCMIN = 1.0 / 60.0
SYSTEMS = list(PoleSystem)


def _close(a: float, b: float, tol: float = 1e-9) -> bool:
    return abs(signed_diff(a, b)) <= tol


def _random_cases(n: int, seed: int, lats=(-55.0, 55.0), max_lat_body: float = 5.0):
    rng = random.Random(seed)
    for _ in range(n):
        ctx = ChartContext(
            ramc_deg=rng.uniform(0, 360),
            lat_deg=rng.uniform(*lats),
            eps_deg=rng.uniform(23.0, 24.0),
        )
        s = BodyPosition("S", lon_deg=rng.uniform(0, 360), lat_deg=rng.uniform(-max_lat_body, max_lat_body))
        p = BodyPosition("P", lon_deg=rng.uniform(0, 360), lat_deg=rng.uniform(-max_lat_body, max_lat_body))
        yield ctx, s, p


# ---------------------------------------------------------------------------
# Tier A -- spherical identities
# ---------------------------------------------------------------------------


def test_ecliptic_equatorial_matches_core_for_zero_latitude():
    for lon in range(0, 360, 7):
        ra, dec = D.ecliptic_to_equatorial(lon, 0.0, 23.5)
        assert _close(ra, right_ascension(lon, 23.5), 1e-10)
        assert abs(dec - declination(lon, 23.5)) < 1e-10


def test_ecliptic_equatorial_round_trip_with_latitude():
    rng = random.Random(1)
    for _ in range(500):
        lon, lat, eps = rng.uniform(0, 360), rng.uniform(-89.9, 89.9), rng.uniform(20, 26)
        ra, dec = D.ecliptic_to_equatorial(lon, lat, eps)
        lon2, lat2 = D.equatorial_to_ecliptic(ra, dec, eps)
        assert _close(lon, lon2, 1e-8) and abs(lat - lat2) < 1e-9


def test_ecliptic_pole_is_finite():
    ra, dec = D.ecliptic_to_equatorial(90.0, 90.0 - 23.5, 23.5)
    assert abs(dec - 90.0) < 1e-12 and ra == 0.0


def test_sidereal_frame_invariant_uses_tropical_longitude():
    aya = 24.1
    ctx_t = ChartContext(ramc_deg=100.0, lat_deg=23.18, eps_deg=23.44)
    ctx_s = ChartContext(ramc_deg=100.0, lat_deg=23.18, eps_deg=23.44, ayanamsa_deg=aya)
    body_t = BodyPosition("Mars", lon_deg=200.0, lat_deg=1.2)
    body_s = BodyPosition("Mars", lon_deg=200.0 - aya, lat_deg=1.2)
    assert equatorial_of(body_t, ctx_t) == pytest.approx(equatorial_of(body_s, ctx_s), abs=1e-10)
    assert _close(ctx_s.asc_lon_deg, ctx_t.asc_lon_deg - aya, 1e-9)
    sig_t, sig_s = BodyPosition("Sun", 150.0), BodyPosition("Sun", 150.0 - aya)
    for sysm in SYSTEMS:
        assert _close(direction_arc(sig_t, body_t, ctx_t, sysm), direction_arc(sig_s, body_s, ctx_s, sysm), 1e-9)


def test_ascensional_difference_and_circumpolar_guards():
    assert D.ascensional_difference(0.0, 50.0) == 0.0
    with pytest.raises(CircumpolarError):
        D.ascensional_difference(30.0, 65.0)
    assert D.semi_arcs(30.0, 65.0) == (180.0, 0.0)
    assert D.semi_arcs(-30.0, 65.0) == (0.0, 180.0)
    dsa, nsa = D.semi_arcs(20.0, 40.0)
    assert dsa + nsa == pytest.approx(180.0)
    # Southern hemisphere mirror: north declination has the short day.
    dsa_s, _ = D.semi_arcs(20.0, -40.0)
    assert dsa_s == pytest.approx(nsa)


def test_oblique_ascension_matches_core():
    for lon in range(0, 360, 11):
        ra, dec = D.ecliptic_to_equatorial(lon, 0.0, 23.5)
        assert _close(D.oblique_ascension_eq(ra, dec, 48.0), oblique_ascension(lon, 48.0, 23.5), 1e-9)


@pytest.mark.parametrize("lat", [-45.0, 0.0, 30.0, 52.0])
def test_cardinal_formulas_for_angles(lat):
    ctx = ChartContext(ramc_deg=123.4, lat_deg=lat, eps_deg=23.44)
    p = BodyPosition("P", lon_deg=211.0, lat_deg=2.0)
    ra, dec = equatorial_of(p, ctx)
    ad = D.ascensional_difference(dec, lat)
    expect = {
        "MC": norm360(ra - ctx.ramc_deg),
        "IC": norm360(ra - ctx.ramc_deg - 180.0),
        "ASC": norm360(ra - ad - ctx.ramc_deg - 90.0),
        "DSC": norm360(ra + ad - ctx.ramc_deg - 270.0),
    }
    for name, val in expect.items():
        for sysm in SYSTEMS:
            got = direction_arc(angle(name), p, ctx, sysm)
            assert _close(got, val, 1e-9), (name, sysm, got, val)


def test_regio_angle_poles():
    ctx = ChartContext(ramc_deg=10.0, lat_deg=48.0, eps_deg=23.5)
    for name, pole in (("ASC", 48.0), ("DSC", -48.0), ("MC", 0.0), ("IC", 0.0)):
        ra, dec = equatorial_of(angle(name), ctx)
        assert regio_position(ra, dec, ctx)[1] == pytest.approx(pole, abs=1e-9)


@pytest.mark.parametrize("seed", [3, 4, 5])
def test_semi_arc_direct_and_converse_invariants(seed):
    n = 0
    for ctx, s, p in _random_cases(150, seed):
        try:
            arc = direction_arc(s, p, ctx, PoleSystem.SEMI_ARC, DirectionMotion.DIRECT)
            conv = direction_arc(s, p, ctx, PoleSystem.SEMI_ARC, DirectionMotion.CONVERSE_TRUE)
        except CircumpolarError:
            continue
        s_eq, p_eq = equatorial_of(s, ctx), equatorial_of(p, ctx)
        moved = ctx.rotated(arc)
        assert _close(mundane_phase(*p_eq, moved), mundane_phase(*s_eq, ctx), 1e-7)
        moved_c = ctx.rotated(conv)
        assert _close(mundane_phase(*s_eq, moved_c), mundane_phase(*p_eq, ctx), 1e-7)
        n += 1
    assert n > 100


@pytest.mark.parametrize("seed", [6, 7, 8])
def test_regiomontanus_direct_and_converse_invariants(seed):
    n = 0
    for ctx, s, p in _random_cases(150, seed):
        try:
            arc = direction_arc(s, p, ctx, PoleSystem.REGIOMONTANUS, DirectionMotion.DIRECT)
            conv = direction_arc(s, p, ctx, PoleSystem.REGIOMONTANUS, DirectionMotion.CONVERSE_TRUE)
        except CircumpolarError:
            continue
        s_eq, p_eq = equatorial_of(s, ctx), equatorial_of(p, ctx)
        _, pole_s, d_s = regio_position(*s_eq, ctx)
        _, pole_p2, d_p2 = regio_position(*p_eq, ctx, ctx.ramc_deg + arc)
        assert _close(d_p2, d_s, 1e-7) and abs(pole_p2 - pole_s) < 1e-7
        _, pole_p, d_p = regio_position(*p_eq, ctx)
        _, pole_s2, d_s2 = regio_position(*s_eq, ctx, ctx.ramc_deg + conv)
        assert _close(d_s2, d_p, 1e-7) and abs(pole_s2 - pole_p) < 1e-7
        n += 1
    assert n > 100


def test_converse_identities_all_systems():
    for ctx, s, p in _random_cases(60, 9):
        for sysm in SYSTEMS:
            try:
                d_sp = direction_arc(s, p, ctx, sysm, DirectionMotion.DIRECT)
                d_ps = direction_arc(p, s, ctx, sysm, DirectionMotion.DIRECT)
                c_sp = direction_arc(s, p, ctx, sysm, DirectionMotion.CONVERSE_TRUE)
                pre = direction_arc(s, p, ctx, sysm, DirectionMotion.CONVERSE_PRENATAL)
            except CircumpolarError:
                continue
            assert _close(c_sp, d_ps, 1e-9)
            assert _close(pre, -d_sp, 1e-9)


def test_regiomontanus_converse_sign_fix():
    """True converse equals OA_poleP(S) - foot(P), not foot(P) - OA_poleP(S)."""
    ctx = ChartContext(ramc_deg=117.0 + 28 / 60, lat_deg=48.0, eps_deg=23.5)
    s, p = BodyPosition("S", 175.0), BodyPosition("P", 140.0)
    s_ra, s_dec = equatorial_of(s, ctx)
    foot_p, pole_p, _ = regio_position(*equatorial_of(p, ctx), ctx)
    expect = norm360(D.oblique_ascension_eq(s_ra, s_dec, pole_p) - foot_p)
    assert _close(direction_arc(s, p, ctx, PoleSystem.REGIOMONTANUS, DirectionMotion.CONVERSE_TRUE), expect, 1e-12)


def test_mundane_aspects_and_parallels_invariants():
    for ctx, s, p in _random_cases(80, 10):
        s_eq, p_eq = equatorial_of(s, ctx), equatorial_of(p, ctx)
        try:
            psi_s, psi_p = mundane_phase(*s_eq, ctx), mundane_phase(*p_eq, ctx)
        except CircumpolarError:
            continue
        # zero aspect in mundo equals the zodiacal conjunction arc of the same point
        for sysm in (PoleSystem.SEMI_ARC, PoleSystem.REGIOMONTANUS):
            try:
                assert _close(D.mundane_aspect_arc(s, p, 0.0, ctx, sysm), direction_arc(s, p, ctx, sysm), 1e-9)
            except CircumpolarError:
                pass
        for a in (60.0, -90.0, 120.0, 180.0):
            arc = D.mundane_aspect_arc(s, p, a, ctx, PoleSystem.SEMI_ARC, DirectionMotion.DIRECT)
            assert _close(mundane_phase(*p_eq, ctx.rotated(arc)), psi_s + a, 1e-7)
            arc_c = D.mundane_aspect_arc(s, p, a, ctx, PoleSystem.SEMI_ARC, DirectionMotion.CONVERSE_TRUE)
            assert _close(mundane_phase(*s_eq, ctx.rotated(arc_c)), psi_p - a, 1e-7)
        par = D.mundane_parallel_arc(s, p, ctx)
        assert _close(mundane_phase(*p_eq, ctx.rotated(par)), -psi_s, 1e-7)
        cpar = D.mundane_parallel_arc(s, p, ctx, DirectionMotion.CONVERSE_TRUE, contra=True)
        assert _close(mundane_phase(*s_eq, ctx.rotated(cpar)), 180.0 - psi_p, 1e-7)


def test_regiomontanus_mundane_aspect_lands_on_target_circle():
    ctx = ChartContext(ramc_deg=200.0, lat_deg=45.0, eps_deg=23.44)
    s, p = BodyPosition("S", 250.0, 1.0), BodyPosition("P", 300.0, -2.0)
    s_eq, p_eq = equatorial_of(s, ctx), equatorial_of(p, ctx)
    _, _, d_s = regio_position(*s_eq, ctx)
    for a in (60.0, 90.0, -120.0):
        arc = D.mundane_aspect_arc(s, p, a, ctx, PoleSystem.REGIOMONTANUS)
        _, _, d_p = regio_position(*p_eq, ctx, ctx.ramc_deg + arc)
        assert _close(d_p, d_s - a, 1e-7)


def test_mundane_phase_cardinal_points():
    ctx = ChartContext(ramc_deg=40.0, lat_deg=50.0, eps_deg=23.44)
    dec = 10.0
    dsa, nsa = D.semi_arcs(dec, 50.0)
    assert mundane_phase(40.0, dec, ctx) == pytest.approx(0.0)
    assert mundane_phase(40.0 - dsa, dec, ctx) == pytest.approx(90.0)
    assert mundane_phase(220.0, dec, ctx) == pytest.approx(180.0)
    assert mundane_phase(40.0 + dsa, dec, ctx) == pytest.approx(270.0)
    for psi in (10.0, 100.0, 200.0, 300.0):
        t = dtheta_to_phase(77.0, dec, psi, ctx)
        assert _close(mundane_phase(77.0, dec, ctx.rotated(t)), psi, 1e-9)


def test_ray_latitude_modes():
    body = BodyPosition("Moon", lon_deg=100.0, lat_deg=-4.0)
    assert aspect_point(body, 90.0, RayLatMode.ECLIPTIC_ZERO).lat_deg == 0.0
    assert aspect_point(body, 0.0, RayLatMode.BODY_LAT_ZERO_RAYS).lat_deg == -4.0
    assert aspect_point(body, 120.0, RayLatMode.BODY_LAT_ZERO_RAYS).lat_deg == 0.0
    assert aspect_point(body, 180.0, RayLatMode.BODY_LAT_ZERO_RAYS).lat_deg == 0.0
    assert aspect_point(body, 180.0, RayLatMode.BODY_LAT_ZERO_RAYS, OppositionLatMode.NEGATED).lat_deg == 4.0
    for a in (60.0, -60.0, 90.0, 120.0, 180.0):
        pt = aspect_point(body, a, RayLatMode.BIANCHINI)
        assert pt.lat_deg == pytest.approx(-4.0 * math.cos(math.radians(a)))
        assert _close(pt.lon_deg, 100.0 + a)
    assert aspect_point(body, -90.0).name == "dexter square Moon"
    assert aspect_point(body, 60.0).name == "sinister sextile Moon"
    with pytest.raises(ValueError):
        aspect_point(body, 90.0, RayLatMode.IN_MUNDO)


def test_ecliptic_zero_mode_ignores_latitudes():
    ctx = ChartContext(ramc_deg=50.0, lat_deg=40.0, eps_deg=23.44)
    s, p = BodyPosition("S", 120.0, 3.0), BodyPosition("P", 160.0, -4.0)
    h = D.direct_pair(s, p, ctx, DirectionSpec(ray_mode=RayLatMode.ECLIPTIC_ZERO))
    h0 = D.direct_pair(BodyPosition("S", 120.0), BodyPosition("P", 160.0), ctx, DirectionSpec())
    assert _close(h.arc_deg, h0.arc_deg, 1e-12)


def test_zodiacal_parallels():
    eps = 23.44
    for dec in (-20.0, -5.0, 0.0, 12.0, 23.0):
        for contra in (False, True):
            lons = D.zodiacal_parallel_longitudes(dec, eps, contra)
            assert len(lons) == 2
            for lon in lons:
                assert D.ecliptic_to_equatorial(lon, 0.0, eps)[1] == pytest.approx(-dec if contra else dec, abs=1e-9)
    assert D.zodiacal_parallel_longitudes(25.0, eps) == []
    ctx = ChartContext(ramc_deg=0.0, lat_deg=40.0, eps_deg=eps)
    pts = D.parallel_points(BodyPosition("Moon", 60.0, 5.0), ctx)
    _, d_moon = equatorial_of(BodyPosition("Moon", 60.0, 5.0), ctx)
    for pt in pts:
        assert equatorial_of(pt, ctx)[1] == pytest.approx(d_moon, abs=1e-9)


# ---------------------------------------------------------------------------
# Tier B -- rapt parallels, keys, bounds, scanning, inversion, sensitivity
# ---------------------------------------------------------------------------


def _brute_force_rapt(b1, b2, ctx, target, step=0.005):
    e1, e2 = equatorial_of(b1, ctx), equatorial_of(b2, ctx)
    roots = []
    prev = None
    t = 0.0
    while t < 360.0:
        f = signed_diff(mundane_phase(*e1, ctx, ctx.ramc_deg + t) + mundane_phase(*e2, ctx, ctx.ramc_deg + t), target)
        if prev is not None and abs(f) < 30 and abs(prev[1]) < 30 and (prev[1] < 0 <= f or prev[1] > 0 >= f):
            roots.append(t)
        prev = (t, f)
        t += step
    return roots


@pytest.mark.parametrize(
    "lat,l1,l2",
    [(59.33, 80.0, 100.0), (59.33, 60.0, 130.0), (41.9, 20.0, 200.0), (-33.9, 300.0, 40.0), (52.37, 44.0, 106.0)],
)
def test_rapt_parallels_match_brute_force(lat, l1, l2):
    ctx = ChartContext(ramc_deg=17.0, lat_deg=lat, eps_deg=23.44)
    b1, b2 = BodyPosition("A", l1, 1.0), BodyPosition("B", l2, -0.5)
    hits = D.rapt_parallel_hits(b1, b2, ctx)
    e1, e2 = equatorial_of(b1, ctx), equatorial_of(b2, ctx)
    for h in hits:
        s = mundane_phase(*e1, ctx, ctx.ramc_deg + h.arc_deg) + mundane_phase(*e2, ctx, ctx.ramc_deg + h.arc_deg)
        assert _close(s, 0.0 if h.kind == "parallel" else 180.0, 1e-7)
        assert 0.0 <= h.arc_deg < 360.0
    for kind, tgt in (("parallel", 0.0), ("contraparallel", 180.0)):
        brute = _brute_force_rapt(b1, b2, ctx, tgt)
        mine = [h.arc_deg for h in hits if h.kind == kind]
        assert len(mine) == len(brute), (kind, mine, brute)
        for a, b in zip(sorted(mine), sorted(brute)):
            assert abs(a - b) < 0.01
    assert [h.arc_deg for h in hits] == sorted(h.arc_deg for h in hits)


def test_rapt_parallels_high_latitude_multiple_branches():
    """At 59.33 N two northern bodies with DSA1 + DSA2 > 360 - dRA meet the upper meridian twice.

    The phase sum grows by 720 deg per rotation, so there are exactly two parallels
    and two contraparallels; here both parallels fall about the MC (short-way and
    long-way separations), and the contraparallels straddle the ASC and the DSC.
    """
    ctx = ChartContext(ramc_deg=0.0, lat_deg=59.33, eps_deg=23.44)
    b1, b2 = BodyPosition("A", 40.0, 5.0), BodyPosition("B", 140.0, 5.0)
    hits = D.rapt_parallel_hits(b1, b2, ctx)
    e1, e2 = equatorial_of(b1, ctx), equatorial_of(b2, ctx)
    dsa1 = D.semi_arcs(e1[1], 59.33)[0]
    dsa2 = D.semi_arcs(e2[1], 59.33)[0]
    assert dsa1 + dsa2 > 360.0 - abs(signed_diff(e1[0], e2[0]))
    mc = [h for h in hits if h.kind == "parallel" and h.axis == "MC"]
    contra = [h for h in hits if h.kind == "contraparallel"]
    assert len(mc) == 2 and len(hits) == 4
    assert {h.axis for h in contra} == {"ASC", "DSC"}
    for h in mc:
        assert h.psi1_deg <= 90.0 or h.psi1_deg >= 270.0
        assert h.psi2_deg <= 90.0 or h.psi2_deg >= 270.0


def test_rapt_parallel_circumpolar_guard():
    ctx = ChartContext(ramc_deg=0.0, lat_deg=70.0, eps_deg=23.44)
    with pytest.raises(CircumpolarError):
        D.rapt_parallel_hits(BodyPosition("A", 90.0), BodyPosition("B", 200.0), ctx)


def test_time_key_constants():
    assert D.arc_to_days(1.0, TimeKey.NAIBOD) == pytest.approx(370.5607, abs=1e-4)
    assert D.arc_to_days(1.0, TimeKey.CARDANO) == pytest.approx(370.1779, abs=1e-3)
    assert D.arc_to_days(1.0, TimeKey.PTOLEMY_EQUATORIAL) == pytest.approx(365.24219)
    assert D.arc_to_days(1.0, TimeKey.PTOLEMY_JULIAN) == pytest.approx(365.25)
    assert D.arc_to_days(1.0, TimeKey.PTOLEMY_360) == pytest.approx(360.0)
    assert D.NAIBOD_DEG_PER_YEAR * 60 == pytest.approx(59 + 8.33 / 60, abs=1e-3)
    # Morin's Tabula Naibodae: 100 years = 98 deg 33' 53"
    assert D.years_to_arc(100.0, TimeKey.NAIBOD) == pytest.approx(98 + 33 / 60 + 53 / 3600, abs=2 / 3600)
    assert D.arc_to_years(10.0, TimeKey.CUSTOM, custom_deg_per_year=2.0) == pytest.approx(5.0)
    with pytest.raises(ValueError):
        D.arc_to_years(10.0, TimeKey.CUSTOM)
    for key in (TimeKey.NAIBOD, TimeKey.CARDANO, TimeKey.PTOLEMY_360):
        assert D.days_to_arc(D.arc_to_days(37.0, key), key) == pytest.approx(37.0)


def test_placidus_solar_rate_key():
    ctx = ChartContext(ramc_deg=0.0, lat_deg=45.0, eps_deg=23.44, sun_lon_deg=90.0, sun_speed_deg_per_day=0.9533)
    rate = D.solar_ra_rate(90.0, 23.44, 0.9533)
    assert rate == pytest.approx(math.cos(math.radians(23.44)) / math.cos(math.radians(23.44)) ** 2 * 0.9533)
    assert D.arc_to_years(rate, TimeKey.PLACIDUS_SOLAR_RATE, ctx) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        D.arc_to_years(5.0, TimeKey.PLACIDUS_SOLAR_RATE, ChartContext(ramc_deg=0.0, lat_deg=45.0))


def test_true_solar_keys_with_ephemeris():
    pytest.importorskip("swisseph")
    from sidera.ephem import julday

    jd = julday(2000, 3, 20, 12.0, calendar="gregorian")
    ctx = ChartContext(ramc_deg=0.0, lat_deg=45.0, eps_deg=23.44, jd_ut=jd)
    y_ra = D.arc_to_years(30.0, TimeKey.TRUE_SOLAR_RA, ctx)
    y_lon = D.arc_to_years(30.0, TimeKey.TRUE_SOLAR_LON, ctx)
    assert 25.0 < y_ra < 35.0 and 25.0 < y_lon < 35.0
    # Near the equinox the Sun moves slower in RA than in longitude (cos eps factor).
    assert y_ra > y_lon
    assert D.years_to_arc(y_ra, TimeKey.TRUE_SOLAR_RA, ctx) == pytest.approx(30.0, abs=1e-6)
    assert D.years_to_arc(y_lon, TimeKey.TRUE_SOLAR_LON, ctx) == pytest.approx(30.0, abs=1e-6)


def test_julian_day_matches_ephemeris_and_round_trips():
    pytest.importorskip("swisseph")
    from sidera.ephem import julday

    for y, m, d, cal in ((1533, 2, 6, "julian"), (1599, 4, 25, "julian"), (1638, 9, 5, "gregorian"), (-42, 12, 27, "julian"), (2024, 2, 29, "gregorian")):
        assert D.julian_day(y, m, d, 6.0, cal) == pytest.approx(julday(y, m, d, 6.0, calendar=cal), abs=1e-9)
        yy, mm, dd, hh = D.calendar_from_jd(D.julian_day(y, m, d, 6.0, cal), cal)
        assert (yy, mm, dd) == (y, m, d) and hh == pytest.approx(6.0, abs=1e-6)
    with pytest.raises(ValueError):
        D.julian_day(1582, 10, 10)


def test_birth_time_sensitivity_uses_sidereal_rate():
    assert D.OMEGA_EARTH_DEG_PER_MIN == pytest.approx(0.2506844773, abs=1e-10)
    ctx = ChartContext(ramc_deg=100.0, lat_deg=40.0, eps_deg=23.44)
    band = D.birth_time_sensitivity(angle("MC"), BodyPosition("Jupiter", 140.0), ctx, DirectionSpec(), minutes=4.0)
    assert band.dramc_deg == pytest.approx(1.00274, abs=1e-5)
    assert band.d_arc_per_min == pytest.approx(-D.OMEGA_EARTH_DEG_PER_MIN, abs=1e-9)
    assert band.arc_early_deg - band.arc_late_deg == pytest.approx(2 * band.dramc_deg, abs=1e-9)


def test_distribute_through_bounds_ascendant_by_rising_times():
    ctx = ChartContext(ramc_deg=200.0, lat_deg=36.0, eps_deg=23.44)
    asc_lon = ctx.asc_lon_deg
    eras = D.distribute_through_bounds(
        angle("ASC"), ctx, BoundSystem.EGYPTIAN, DirectionSpec(system=PoleSystem.CARDINAL), max_arc_deg=80.0
    )
    assert eras[0].lord == bound_at(asc_lon, BoundSystem.EGYPTIAN).lord
    assert eras[0].arc_start_deg == 0.0
    assert _close(eras[0].start_lon, asc_lon, 1e-9)
    for a, b in zip(eras[:-1], eras[1:]):
        assert a.arc_end_deg == pytest.approx(b.arc_start_deg)
        assert a.end_lon == pytest.approx(b.start_lon)
        assert b.arc_start_deg > a.arc_start_deg
    assert eras[-1].arc_end_deg >= 80.0
    for e in eras:
        expect = norm360(oblique_ascension(e.end_lon, 36.0, 23.44) - ctx.ramc_deg - 90.0)
        assert _close(e.arc_end_deg, expect, 1e-8)
        assert e.lord == bound_at(e.start_lon + 0.01, BoundSystem.EGYPTIAN).lord


def test_distribute_through_bounds_with_partners_and_sidereal_frame():
    aya = 22.0
    ctx = ChartContext(ramc_deg=300.0, lat_deg=23.18, eps_deg=23.6, ayanamsa_deg=aya)
    sun = BodyPosition("Sun", 100.0)
    partners = [BodyPosition("Jupiter", 130.0, 1.0), BodyPosition("Saturn", 160.0, -2.0)]
    eras = D.distribute_through_bounds(sun, ctx, "ptolemaic", DirectionSpec(), max_arc_deg=70.0, partners=partners)
    assert eras[0].lord == bound_at(100.0, BoundSystem.PTOLEMAIC).lord
    met = [n for e in eras for n, _ in e.partners]
    assert "Jupiter" in met
    for e in eras:
        for _, a in e.partners:
            assert e.arc_start_deg <= a < e.arc_end_deg


def test_scan_directions_ranked_from_zero():
    ctx = ChartContext(ramc_deg=57.0 + 40 / 60, lat_deg=52.0 + 22 / 60, eps_deg=23.5)
    bodies = [
        BodyPosition("Sun", 43.9),
        BodyPosition("Moon", 165.0, -2.5),
        BodyPosition("Jupiter", 105.3, 0.4),
        BodyPosition("Saturn", 191.8, 2.9),
    ]
    hits = D.scan_directions([angle("ASC"), angle("MC"), bodies[0]], bodies, ctx, max_arc_deg=60.0,
                             motions=[DirectionMotion.DIRECT, DirectionMotion.CONVERSE_TRUE])
    assert hits and all(h.arc_deg <= 60.0 for h in hits)
    arcs = [h.arc_deg for h in hits]
    assert arcs == sorted(arcs)
    assert {h.motion for h in hits} == {"direct", "converse_true"}
    assert all(h.years == pytest.approx(D.arc_to_years(h.arc_deg)) for h in hits)


def test_scan_skips_circumpolar_promissors():
    ctx = ChartContext(ramc_deg=0.0, lat_deg=68.0, eps_deg=23.44)
    hits = D.scan_directions([BodyPosition("Sun", 10.0)], [BodyPosition("Moon", 90.0, 5.0)], ctx,
                             DirectionSpec(system=PoleSystem.SEMI_ARC), max_arc_deg=360.0)
    assert all(math.isfinite(h.arc_deg) for h in hits)


def test_direct_pair_in_mundo_and_hit_dict():
    ctx = ChartContext(ramc_deg=10.0, lat_deg=45.0, eps_deg=23.44)
    h = D.direct_pair(BodyPosition("Sun", 30.0), PromissorSpec(BodyPosition("Mars", 300.0), 90.0), ctx,
                      DirectionSpec(ray_mode=RayLatMode.IN_MUNDO))
    assert h.note == "in mundo" and h.promissor == "sinister square Mars" and h.promissor_lon is None
    d = h.as_dict()
    assert d["arc_dms"] == h.arc_dms and d["system"] == "semi_arc"
    cmp = D.compare_direction_methods(BodyPosition("Sun", 30.0), BodyPosition("Mars", 80.0), ctx)
    assert set(cmp) == {"cardinal", "semi_arc", "regiomontanus"}


@pytest.mark.parametrize("system", SYSTEMS)
@pytest.mark.parametrize("motion", [DirectionMotion.DIRECT, DirectionMotion.CONVERSE_TRUE])
def test_directed_longitude_roots_reproduce_arc(system, motion):
    ctx = ChartContext(ramc_deg=117.0 + 28 / 60, lat_deg=48.0, eps_deg=23.5)
    sig = BodyPosition("S", 175.0)
    roots = D.directed_longitude(sig, 24.0, ctx, system, motion)
    assert roots
    for r in roots:
        assert _close(direction_arc(sig, BodyPosition("x", r), ctx, system, motion), 24.0, 1e-7)


def test_regiomontanus_inverse_closed_form_matches_numeric():
    ctx = D.regio_1559_ctx()
    out = D.regiomontanus_inverse(D.REGIO_1559_FORTUNE, 24.0, ctx)
    num = D.directed_longitude(D.REGIO_1559_FORTUNE, 24.0, ctx, PoleSystem.REGIOMONTANUS, DirectionMotion.CONVERSE_TRUE)
    assert _close(out["lon_deg"], num[0], 1e-7)
    # Forward check: the converse arc from 25 Vir to the found point is 24 deg.
    arc = direction_arc(D.REGIO_1559_FORTUNE, BodyPosition("x", out["lon_deg"]), ctx,
                        PoleSystem.REGIOMONTANUS, DirectionMotion.CONVERSE_TRUE)
    assert arc == pytest.approx(24.0, abs=1e-9)
    direct = D.regiomontanus_inverse(D.REGIO_1559_FORTUNE, 24.0, ctx, DirectionMotion.DIRECT)
    arc_d = direction_arc(D.REGIO_1559_FORTUNE, BodyPosition("x", direct["lon_deg"]), ctx, PoleSystem.REGIOMONTANUS)
    assert arc_d == pytest.approx(24.0, abs=1e-9)


def test_ecliptic_from_oa_inverts():
    for pole in (-40.0, 0.0, 31.0, 55.0):
        for lon in range(0, 360, 13):
            ra, dec = D.ecliptic_to_equatorial(lon, 0.0, 23.5)
            try:
                oa = D.oblique_ascension_eq(ra, dec, pole)
            except CircumpolarError:
                continue
            assert _close(D.ecliptic_from_oa(oa, pole, 23.5), lon, 1e-7)


def test_input_validation():
    with pytest.raises(ValueError):
        ChartContext(ramc_deg=float("nan"), lat_deg=10.0)
    with pytest.raises(ValueError):
        ChartContext(ramc_deg=0.0, lat_deg=90.0)
    with pytest.raises(ValueError):
        BodyPosition("x", lon_deg=0.0, ra_deg=10.0)
    with pytest.raises(ValueError):
        angle("XX")
    assert PoleSystem("regiomontanus") is PoleSystem.REGIOMONTANUS
    assert D.direct_pair(BodyPosition("S", 10.0), BodyPosition("P", 50.0), ChartContext(ramc_deg=0.0, lat_deg=30.0),
                         DirectionSpec(system="cardinal", motion="direct", ray_mode="bianchini", key="naibod")).system == "cardinal"


# ---------------------------------------------------------------------------
# Tier C -- primary-source benchmarks
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bench", PD_BENCHMARKS, ids=[b.bench_id for b in PD_BENCHMARKS])
def test_pd_benchmark(bench):
    (res,) = D.run_pd_benchmarks([bench])
    assert res.passed, f"{bench.bench_id}: expected {bench.expected:.4f}, got {res.computed:.4f} (delta {res.delta * 60:+.2f}')"


def test_balbillus_l42_oa_versus_ecliptic():
    """Gansten 2012: the ecliptic interval (70 deg, about 12 years more) is not the arc; OA gives about 58."""
    arc = D._balbillus_l42_oa()
    assert 57.0 < arc < 59.0
    assert 70.0 - arc > 11.0


def test_balbillus_l71_semi_arc_band_across_gemini():
    arcs = [D._balbillus_l71_semi_arc(a) for a in (0.0, 10.0, 20.0, 29.9)]
    assert all(44.5 < a < 47.0 for a in arcs)
    assert arcs == sorted(arcs)
    assert D._balbillus_l71_oa() < min(arcs) - 7.0


def test_regio_1559_exact_chain_and_printed_slip():
    ctx = D.regio_1559_ctx()
    out = D.regiomontanus_inverse(D.REGIO_1559_FORTUNE, 24.0, ctx)
    assert out["sig_ra_deg"] == pytest.approx(175 + 25 / 60, abs=1 * ARCMIN)
    assert out["sig_dec_deg"] == pytest.approx(2.0, abs=1 * ARCMIN)
    assert out["shifted_ra_deg"] == pytest.approx(151 + 25 / 60, abs=1 * ARCMIN)
    # Printed meridian distance 33 deg 57' east is the RA offset; the circle foot lies at 32 deg 45'.
    assert norm360(out["shifted_ra_deg"] - ctx.ramc_deg) == pytest.approx(33 + 57 / 60, abs=1 * ARCMIN)
    assert out["pole_deg"] == pytest.approx(31.0, abs=0.1)
    # Exact OA under pole 31 is 174 deg 13'; the printed 173 deg 12' used the 48-deg difference.
    assert out["oa_sig_under_pole_deg"] == pytest.approx(174 + 13 / 60, abs=1 * ARCMIN)
    assert D._regio_1559_printed_oa() == pytest.approx(173 + 12 / 60, abs=1 * ARCMIN)
    # Exact chain lands at 4 deg 22' Virgo, the printed chain at 3 deg 30' Virgo.
    assert out["lon_deg"] == pytest.approx(150 + 4 + 22 / 60, abs=1 * ARCMIN)
    assert D._regio_1559_printed_chain_result() == pytest.approx(153.5, abs=6 * ARCMIN)


def test_morin_louis_xiv_converse_equals_ninety_minus_foot_offset():
    ctx = D.louis_xiv_ctx()
    p = D.LOUIS_XIV_MOON_SQUARE_PRINTED
    _, pole, d = regio_position(p.ra_deg, p.dec_deg, ctx)
    arc = D._louis_converse_arc()
    assert arc == pytest.approx(90.0 - d, abs=1e-9)
    assert norm360(p.ra_deg - ctx.ramc_deg) == pytest.approx(60 + 10 / 60, abs=1e-9)
    # With Morin's own pole (48 deg 33') the arc is 241 deg 44' - 232 deg 48' = 8 deg 56'.
    assert (241 + 44 / 60) - D._louis_oa_under_morin_pole() == pytest.approx(8 + 56 / 60, abs=1.5 * ARCMIN)


def test_benchmarks_cite_sources():
    for b in PD_BENCHMARKS:
        assert b.source and b.locus and b.description and b.tolerance > 0
    assert len({b.bench_id for b in PD_BENCHMARKS}) == len(PD_BENCHMARKS)
    for d in D.PD_OPEN_DISCREPANCIES:
        assert {"id", "source", "printed", "engine", "note"} <= set(d)


def test_louis_xiv_ascendant_matches_morin_figure():
    """Morin's figure (PDF p. 629): RAMC 151 deg 44', OA of the Ascendant 241 deg 44'; the cusp label reads
    14 deg 45' Scorpio.  Exact trigonometry with the Rudolphine obliquity gives 14 deg 36' (difference 10')."""
    ctx = D.louis_xiv_ctx()
    assert ctx.asc_lon_deg == pytest.approx(210 + 14 + 45 / 60, abs=15 * ARCMIN)
    ra, dec = equatorial_of(angle("ASC"), ctx)
    assert ra == pytest.approx(241 + 44 / 60, abs=1e-9)


def test_cromwell_speculum_frame():
    """Partridge's printed meridian distances are measured from RAIC 57 deg 40' for the Sun, Venus, Mercury, Mars."""
    ctx = D.cromwell_ctx()
    sp = D.CROMWELL_SPECULUM
    assert norm360(sp["Sun"]["ra_deg"] if isinstance(sp["Sun"], dict) else sp["Sun"].ra_deg) == pytest.approx(41 + 26 / 60)
    for name, md in (("Sun", 16 + 14 / 60), ("Venus", 0 + 14 / 60), ("Mercury", 13 + 55 / 60), ("Mars", 47 + 41 / 60)):
        assert abs(signed_diff(sp[name].ra_deg, ctx.raic_deg)) == pytest.approx(md, abs=1e-9)
    assert abs(signed_diff(sp["Moon"].ra_deg, ctx.ramc_deg)) == pytest.approx(72 + 48 / 60, abs=1e-9)


def test_cromwell_horizon_frame_asc_matches_figure():
    """Partridge's Cromwell figure (PDF p. 181) prints ASC 26 deg 19' Cap, matching lat 52 deg 00'."""
    ctx = D.cromwell_horizon_ctx()
    assert _close(ctx.asc_lon_deg, 270.0 + 26.0 + 19.0 / 60.0, 1.0 * ARCMIN)


# ---------------------------------------------------------------------------
# Audit regressions, crepusculine arcs, rapt aspects, and 3-body equidistances
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ang", D.ANGLE_NAMES)
@pytest.mark.parametrize("sysm", SYSTEMS)
def test_converse_true_angle_promissor_all_systems(ang, sysm):
    """True converse to an angle promissor equals direct from that angle across all systems."""
    ctx = ChartContext(ramc_deg=110.0, lat_deg=42.0, eps_deg=23.44)
    body = BodyPosition("Mars", 215.0, -1.5)
    c = direction_arc(body, angle(ang), ctx, sysm, DirectionMotion.CONVERSE_TRUE)
    d = direction_arc(angle(ang), body, ctx, sysm, DirectionMotion.DIRECT)
    assert _close(c, d, 1e-9)


def test_regiomontanus_circumpolar_unreachable_hemisphere():
    """At Arctic latitude 70 N, a never-setting promissor (+23 dec) cannot reach lower-hemisphere circles."""
    ctx = ChartContext(ramc_deg=30.0, lat_deg=70.0, eps_deg=23.44)
    circumpolar_prom = BodyPosition("Solstice", 90.0, 0.0)
    with pytest.raises(CircumpolarError):
        direction_arc(angle("IC"), circumpolar_prom, ctx, PoleSystem.REGIOMONTANUS)
    lower_sig = BodyPosition("Lower", 250.0, 0.0)  # RA ~248, near IC (210)
    with pytest.raises(CircumpolarError):
        direction_arc(lower_sig, circumpolar_prom, ctx, PoleSystem.REGIOMONTANUS)


def test_rapt_parallel_boundary_and_wrap_dedup():
    """Exact horizon-crossing rapt parallels/contraparallels are neither missed nor duplicated at 0/360."""
    ctx = ChartContext(ramc_deg=0.0, lat_deg=45.0, eps_deg=23.44)
    # Two bodies that rise simultaneously on ASC (psi1 = psi2 = 270 at t = 0)
    b1 = BodyPosition("A", 0.0, 0.0, ra_deg=90.0, dec_deg=0.0)
    ad2 = D.ascensional_difference(15.0, 45.0)
    b2 = BodyPosition("B", 0.0, 0.0, ra_deg=90.0 + ad2, dec_deg=15.0)
    hits = D.rapt_parallel_hits(b1, b2, ctx)
    contras = [h for h in hits if h.kind == "contraparallel"]
    assert any(abs(signed_diff(h.arc_deg, 0.0)) < 1e-7 for h in contras)
    # No duplicate near 0 and 360
    assert len([h for h in contras if abs(signed_diff(h.arc_deg, 0.0)) < 1e-3]) == 1
    # One rising (psi=270) while the other sets (psi=90) at t=20 deg -> exact parallel on horizon
    b3 = BodyPosition("C", 0.0, 0.0, ra_deg=110.0, dec_deg=0.0)
    b4 = BodyPosition("D", 0.0, 0.0, ra_deg=290.0, dec_deg=0.0)
    hits2 = D.rapt_parallel_hits(b3, b4, ctx)
    pars = [h for h in hits2 if h.kind == "parallel"]
    assert any(abs(signed_diff(h.arc_deg, 20.0)) < 1e-7 for h in pars)


@pytest.mark.parametrize("lat_body", [0.0, 5.0, -5.0])
def test_distribute_through_bounds_wrap_360_to_0_aries(lat_body):
    """Circumambulation across 360 -> 0 Aries succeeds cleanly even when significator carries +/-5 deg latitude."""
    ctx = ChartContext(ramc_deg=200.0, lat_deg=45.0, eps_deg=23.44)
    sig = BodyPosition("Moon", 359.0, lat_body)
    eras = D.distribute_through_bounds(sig, ctx, BoundSystem.EGYPTIAN, DirectionSpec(), max_arc_deg=40.0)
    assert len(eras) >= 4
    assert eras[0].arc_start_deg == 0.0
    assert eras[-1].arc_end_deg >= 40.0
    assert any(e.sign == "Aries" for e in eras)
    for a, b in zip(eras[:-1], eras[1:]):
        assert a.arc_end_deg == pytest.approx(b.arc_start_deg)
        assert b.arc_end_deg > a.arc_end_deg


def test_directed_longitude_non_divisor_step_and_zero_arc():
    ctx = ChartContext(ramc_deg=100.0, lat_deg=40.0, eps_deg=23.44)
    sig = BodyPosition("Sun", 55.0)
    roots0 = D.directed_longitude(sig, 0.0, ctx, step_deg=0.7)
    assert roots0 and _close(roots0[0], 55.0, 1e-7)
    roots20 = D.directed_longitude(sig, 20.0, ctx, step_deg=0.7)
    assert roots20 and _close(direction_arc(sig, BodyPosition("x", roots20[0]), ctx), 20.0, 1e-7)


def test_crepusculine_all_three_regimes_and_invariants():
    """Verify exact spherical invariants for twilight_parallel, obscure, and horizon_parallel modes."""
    def altitude(ra_deg: float, dec_deg: float, ctx: ChartContext) -> float:
        hu = math.radians(signed_diff(ctx.ramc_deg, ra_deg))
        phi, dec = math.radians(ctx.lat_deg), math.radians(dec_deg)
        return math.degrees(math.asin(math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.cos(hu)))

    # 1. Twilight parallel (0 < dep <= 18 deg), both eastern (below ASC) and western (below DSC) sides
    ctx = ChartContext(ramc_deg=0.0, lat_deg=45.0, eps_deg=23.44)
    for s_ra, p_ra in ((105.0, 115.0), (255.0, 245.0)):  # below ASC (east) and below DSC (west), both sub-horizon
        sig = BodyPosition("S", 0.0, 0.0, ra_deg=s_ra, dec_deg=0.0)
        prom = BodyPosition("P", 0.0, 0.0, ra_deg=p_ra, dec_deg=-2.0)
        arc = D.crepusculine_arc(sig, prom, ctx, mode="twilight_parallel")
        assert _close(D.crepusculine_arc(sig, prom, ctx, mode="auto"), arc, 1e-9)
        alt_s = altitude(s_ra, 0.0, ctx)
        alt_p = altitude(prom.ra_deg, prom.dec_deg, ctx.rotated(arc))
        assert alt_p == pytest.approx(alt_s, abs=1e-7)
        # Converse identity:
        conv = D.crepusculine_arc(sig, prom, ctx, DirectionMotion.CONVERSE_TRUE, mode="twilight_parallel")
        assert _close(conv, D.crepusculine_arc(prom, sig, ctx, DirectionMotion.DIRECT, mode="twilight_parallel"), 1e-9)

    # 2. Obscure arc (dep > 18 deg, both bodies have positive obscure semi-arc)
    sig_obs = BodyPosition("S_obs", 0.0, 0.0, ra_deg=165.0, dec_deg=0.0)  # 15 deg E of IC (180), dep ~43 deg
    prom_obs = BodyPosition("P_obs", 0.0, 0.0, ra_deg=200.0, dec_deg=-10.0)
    arc_obs = D.crepusculine_arc(sig_obs, prom_obs, ctx, mode="obscure")
    assert _close(D.crepusculine_arc(sig_obs, prom_obs, ctx, mode="auto"), arc_obs, 1e-9)
    o_s = D.obscure_semi_arc(0.0, 45.0, 18.0)
    o_p = D.obscure_semi_arc(-10.0, 45.0, 18.0)
    hl_s = signed_diff(ctx.raic_deg, sig_obs.ra_deg)
    hl_p = signed_diff(ctx.rotated(arc_obs).raic_deg, prom_obs.ra_deg)
    assert hl_p / o_p == pytest.approx(hl_s / o_s, abs=1e-8)

    # 3. Continual twilight fallback (Cromwell Sun -> 10°25' Gem, O_p = 0)
    crom_ctx = D.cromwell_horizon_ctx()
    p_gem = BodyPosition("* Mars", 70.0 + 25.0 / 60.0)
    assert D.obscure_semi_arc(equatorial_of(p_gem, crom_ctx)[1], crom_ctx.lat_deg) == 0.0
    assert D.twilight_arc(equatorial_of(p_gem, crom_ctx)[1], crom_ctx.lat_deg) is None
    arc_auto = D.crepusculine_arc(D.CROMWELL_SPECULUM["Sun"], p_gem, crom_ctx, mode="auto")
    arc_hp = D.crepusculine_arc(D.CROMWELL_SPECULUM["Sun"], p_gem, crom_ctx, mode="horizon_parallel")
    assert _close(arc_auto, arc_hp, 1e-12)
    with pytest.raises(CircumpolarError):
        D.crepusculine_arc(D.CROMWELL_SPECULUM["Sun"], p_gem, crom_ctx, mode="obscure")

    # 4. Above-horizon guard
    above = BodyPosition("Above", 0.0, 0.0, ra_deg=10.0, dec_deg=0.0)
    with pytest.raises(ValueError):
        D.crepusculine_arc(above, prom_obs, ctx, mode="auto")


def test_rapt_aspect_hits_double_crossing_and_invariants():
    """Cardinal Panciroli Sun-Mars rapt square hits twice around sunset; every hit satisfies psi2 - psi1 == aspect."""
    ctx = D.panciroli_ctx()
    hits = D.rapt_aspect_hits(D._PANCIROLI_SUN, D._PANCIROLI_MARS, 90.0, ctx, signed=True)
    near_sunset = [h for h in hits if 50.0 < h.arc_deg < 65.0]
    assert len(near_sunset) == 2
    assert near_sunset[0].arc_deg == pytest.approx(56.0, abs=0.1)
    assert near_sunset[1].arc_deg == pytest.approx(59.97, abs=0.1)
    for h in hits:
        assert _close(h.psi2_deg - h.psi1_deg, h.aspect_deg, 1e-7)
        assert "arc_dms" in h.as_dict()


def test_mundane_equidistance_hits_invariants():
    """Francobacci 1625 three-body equidistances satisfy 2*psi_mid - psi1 - psi2 == 0 across horizon crossings."""
    ctx = D.francobacci_1625_ctx()
    sp = D.FRANCOBACCI_1625_SPECULUM
    for mid, f1, f2, imm in (
        ("Sun", "Saturn", "Jupiter", "mid"),
        ("Sun", "Mars", "Jupiter", "flank1"),
        ("Moon", "Mercury", "Jupiter", "mid"),
    ):
        hits = D.mundane_equidistance_hits(sp[mid], sp[f1], sp[f2], ctx, immobile=imm)
        assert hits
        for h in hits:
            assert _close(2.0 * h.psi_mid_deg - h.psi1_deg - h.psi2_deg, 0.0, 1e-7)
            assert 0.0 <= h.arc_deg < 360.0
            assert "arc_dms" in h.as_dict()
    with pytest.raises(ValueError):
        D.mundane_equidistance_hits(sp["Sun"], sp["Mars"], sp["Jupiter"], ctx, immobile="bad")


def test_calendar_from_jd_invalid_calendar():
    with pytest.raises(ValueError):
        D.calendar_from_jd(2451545.0, calendar="unknown")


# ---------------------------------------------------------------------------
# Lazy dependency hygiene
# ---------------------------------------------------------------------------


def test_lazy_swisseph_import():
    text = pathlib.Path(D.__file__).read_text(encoding="utf-8")
    before_true_solar = text.split("def _true_solar_days_after_birth")[0]
    assert "import swisseph" not in before_true_solar
    assert "from . import ephem" not in before_true_solar
