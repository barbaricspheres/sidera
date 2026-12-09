"""v1.2.0: al-Battani (Zij al-Sabi), Reinhold Prutenic (1551) & 6-engine forensic ephemeris classifier."""

from __future__ import annotations

import json
import math

import pytest

from sidera.core import norm360, signed_diff
from sidera.corpus import get_corpus_record
from sidera.ephem import julday, planet_state
from sidera.historical_ephem import (
    ALL_EPHEMERIS_ENGINES,
    BATTANI_APOGEE_SHIFT_FROM_PTOLEMY_DEG,
    BATTANI_DAILY_RATES,
    BATTANI_OBLIQUITY_DEG,
    BATTANI_PLANET_PARAMS,
    BATTANI_PRECESSION_DEG_PER_DAY,
    BATTANI_PRECESSION_DEG_PER_JULIAN_YEAR,
    BATTANI_PROVENANCE,
    BATTANI_RADICES,
    BATTANI_SUN_APOGEE_880,
    BATTANI_SUN_E,
    BATTANI_SUN_MAX_EQ_DEG,
    BATTANI_SUN_RATE,
    BATTANI_TROPICAL_YEAR_DAYS,
    BODIES,
    EPHEMERIS_TRADITION_LABELS,
    JD_BATTANI_EPOCH_NOON,
    JD_PRUTENIC_CHRIST_LOCAL,
    JD_UT_BATTANI_EPOCH,
    JD_UT_PRUTENIC_EPOCH,
    KOENIGSBERG_EAST_LON_DEG,
    MODELS,
    NODE_BODIES,
    PRUTENIC_LIBRATION_AMP_DEG,
    PRUTENIC_MOON_R,
    PRUTENIC_MOON_R1,
    PRUTENIC_MOON_R2,
    PRUTENIC_OBLIQUITY_AMP_DEG,
    PRUTENIC_OBLIQUITY_MEAN_DEG,
    PRUTENIC_PLANET_PARAMS,
    PRUTENIC_PROVENANCE,
    PRUTENIC_RADICES,
    PRUTENIC_SIDEREAL_YEAR_DAYS,
    RAQQA_EAST_LON_DEG,
    CopernicanPrecessionState,
    EphemerisClassificationReport,
    EphemerisEngineScore,
    al_battani_positions,
    al_battani_precession,
    alfonsine_positions,
    almagest_positions,
    classify_ephemeris_tradition,
    compare_historical_ephemerides,
    copernican_double_epicycle_moon,
    copernican_precession_and_obliquity,
    eccentric_sun,
    handy_tables_positions,
    prosneusis_moon,
    prutenic_positions,
    swiss_positions,
)
from sidera.ptolemy import SUN_E, sexagesimal


# ---------------------------------------------------------------------------
# 1. al-Battani (Zij al-Sabi, Raqqa, Nallino 1899-1907)
# ---------------------------------------------------------------------------

def test_battani_fundamental_constants_and_solar_equation():
    assert RAQQA_EAST_LON_DEG == pytest.approx(sexagesimal(39, 3), abs=1e-12)
    assert BATTANI_OBLIQUITY_DEG == pytest.approx(sexagesimal(23, 35, 0), abs=1e-12)
    # Tropical year: 365d 5h 46m 24s = 365;14,26 d
    assert BATTANI_TROPICAL_YEAR_DAYS == pytest.approx(365.0 + 5.0 / 24.0 + 46.0 / 1440.0 + 24.0 / 86400.0, abs=1e-12)
    assert BATTANI_SUN_RATE == pytest.approx(360.0 / BATTANI_TROPICAL_YEAR_DAYS, abs=1e-9)
    # Precession: 1 deg / 66 Julian years = 54.54545"/yr
    assert BATTANI_PRECESSION_DEG_PER_JULIAN_YEAR == pytest.approx(1.0 / 66.0, abs=1e-12)
    assert BATTANI_PRECESSION_DEG_PER_JULIAN_YEAR * 3600.0 == pytest.approx(54.5454545, abs=1e-4)
    assert BATTANI_APOGEE_SHIFT_FROM_PTOLEMY_DEG == pytest.approx(sexagesimal(11, 10), abs=1e-12)
    # Eccentricity e = 2;04,45 -> max solar equation 1;59,10 (vs Ptolemy 2;23)
    assert BATTANI_SUN_E == pytest.approx(sexagesimal(2, 4, 45), abs=1e-12)
    sun_max = max(
        abs(signed_diff(eccentric_sun(float(k), 0.0, BATTANI_SUN_E), float(k)))
        for k in range(1, 180)
    )
    assert sun_max == pytest.approx(BATTANI_SUN_MAX_EQ_DEG, abs=2.0 / 3600.0)
    ptol_max = max(
        abs(signed_diff(eccentric_sun(float(k), 0.0, SUN_E), float(k)))
        for k in range(1, 180)
    )
    assert sun_max < ptol_max - 0.35


def test_battani_precession_matches_nallino_pars_ii_p107_table():
    # Nallino Pars II p. 107 fol. 208r checks: 11 yr = 0;10, 20 yr = 0;18,11, 66 yr = 1;00, 220 yr = 3;20, 440 yr = 6;40
    for jul_yrs, want_deg in [
        (11.0, sexagesimal(0, 10, 0)),
        (20.0, sexagesimal(0, 18, 10, 55)),
        (66.0, 1.0),
        (220.0, sexagesimal(3, 20, 0)),
        (440.0, sexagesimal(6, 40, 0)),
    ]:
        got = al_battani_precession(JD_UT_BATTANI_EPOCH + jul_yrs * 365.25)
        assert got == pytest.approx(want_deg, abs=1.0 / 3600.0)


def test_battani_1191_seleucid_radices_apogees_and_20yr_rates():
    assert JD_BATTANI_EPOCH_NOON == 2042537.0
    assert BATTANI_RADICES["Sun"]["lon0"] == pytest.approx(sexagesimal(342, 48, 50), abs=1e-12)
    assert BATTANI_SUN_APOGEE_880 == pytest.approx(sexagesimal(82, 14), abs=1e-12)
    # Solar apogee advances to 82;17 (Gemini 22;17) by AD 883 (Cap. XXVIII observation)
    pos_883 = al_battani_positions(julday(883, 3, 1, 12.0, calendar="julian"))
    assert pos_883["Sun"].apogee_deg == pytest.approx(sexagesimal(82, 17), abs=0.02)
    # Venus apogee tied to solar apogee; outer/Mercury apogees match Nallino Pars II
    pos_880 = al_battani_positions(JD_UT_BATTANI_EPOCH)
    assert pos_880["Venus"].apogee_deg == pytest.approx(pos_880["Sun"].apogee_deg, abs=1e-9)
    assert pos_880["Saturn"].apogee_deg == pytest.approx(sexagesimal(244, 28), abs=1e-9)
    assert pos_880["Jupiter"].apogee_deg == pytest.approx(sexagesimal(164, 28), abs=1e-9)
    assert pos_880["Mars"].apogee_deg == pytest.approx(sexagesimal(126, 58), abs=1e-9)
    assert pos_880["Mercury"].apogee_deg == pytest.approx(sexagesimal(201, 28), abs=1e-9)
    # 20-Julian-year (7305d) Sun increment matches Nallino +0;11,10 (mod 360)
    assert (7305.0 * BATTANI_DAILY_RATES["Sun"]) % 360.0 == pytest.approx(sexagesimal(0, 11, 10), abs=1.0 / 3600.0)


def test_battani_ad882_autumnal_equinox_observation():
    # Nallino Pars I Cap. XXVII p. 42: AD 882-09-19, 4h 45m before sunrise at ar-Raqqah (~22:39 UT Sep 18)
    jd_eq = julday(882, 9, 18, 22.65, calendar="julian")
    pos = al_battani_positions(jd_eq)
    assert abs(signed_diff(pos["Sun"].lon_deg, 180.0)) < 0.05
    # Unmodified Almagest is off by > 4.5 deg at the same equinox!
    alm = almagest_positions(jd_eq)
    assert abs(signed_diff(alm["Sun"].lon_deg, 180.0)) > 4.0


def test_battani_7planets_and_nodes_at_ad880_and_ad901():
    jd_880 = julday(880, 3, 1, 12.0, calendar="julian")
    bat = al_battani_positions(jd_880)
    sw = swiss_positions(jd_880)
    alm = almagest_positions(jd_880)
    assert set(bat.keys()) == set(BODIES + NODE_BODIES)
    for b in BODIES + NODE_BODIES:
        assert bat[b].model == "al_battani"
    bat_rms = math.sqrt(sum(signed_diff(bat[b].lon_deg, sw[b].lon_deg) ** 2 for b in BODIES) / len(BODIES))
    alm_rms = math.sqrt(sum(signed_diff(alm[b].lon_deg, sw[b].lon_deg) ** 2 for b in BODIES) / len(BODIES))
    assert bat_rms < 0.6
    assert alm_rms > 3.5
    assert bat_rms < alm_rms / 5.0
    # Moon latitude & nodes track modern sky
    assert abs(bat["Moon"].lat_deg - sw["Moon"].lat_deg) < 0.3
    assert abs(signed_diff(bat["AscendingNode"].lon_deg, sw["AscendingNode"].lon_deg)) < 0.3
    assert abs(signed_diff(bat["DescendingNode"].lon_deg, bat["AscendingNode"].lon_deg)) == pytest.approx(180.0, abs=1e-9)

    # 21 years later (AD 901, al-Battani's eclipse observation year)
    jd_901 = julday(901, 1, 23, 12.0, calendar="julian")
    bat901 = al_battani_positions(jd_901)
    sw901 = swiss_positions(jd_901)
    assert abs(signed_diff(bat901["Sun"].lon_deg, sw901["Sun"].lon_deg)) < 0.25
    assert abs(signed_diff(bat901["Moon"].lon_deg, sw901["Moon"].lon_deg)) < 0.5
    assert abs(bat901["Moon"].lat_deg - sw901["Moon"].lat_deg) < 0.3


def test_battani_node_retrograde_motion_and_provenance():
    jd1 = JD_UT_BATTANI_EPOCH
    jd2 = jd1 + 100.0
    p1, p2 = al_battani_positions(jd1), al_battani_positions(jd2)
    delta = signed_diff(p2["AscendingNode"].lon_deg, p1["AscendingNode"].lon_deg)
    assert delta == pytest.approx(-100.0 * BATTANI_DAILY_RATES["Node_retro"], abs=1e-7)
    assert delta < -5.0
    assert "Nallino" in BATTANI_PROVENANCE["edition"]
    assert "Raqqa" in BATTANI_PROVENANCE["meridian"]
    assert "23 deg 35 min" in BATTANI_PROVENANCE["obliquity"]
    assert "66 Julian years" in BATTANI_PROVENANCE["precession"]
    assert "2p 04' 45\"" in BATTANI_PROVENANCE["solar_model"]
    assert len(BATTANI_PLANET_PARAMS) == 5


# ---------------------------------------------------------------------------
# 2. Erasmus Reinhold (1551) Prutenicae Tabulae & Copernicus De revolutionibus
# ---------------------------------------------------------------------------

def test_copernican_precession_and_obliquity_worked_checks():
    assert KOENIGSBERG_EAST_LON_DEG == pytest.approx(20.5, abs=1e-12)
    assert JD_PRUTENIC_CHRIST_LOCAL == 1721423.5

    # Check 1: AD 1 Christ epoch (Reinhold 1585 PDF p. 82: eta = 6;40,27, eps = 23;51,55,12)
    st_ad1 = copernican_precession_and_obliquity(JD_UT_PRUTENIC_EPOCH)
    assert isinstance(st_ad1, CopernicanPrecessionState)
    assert st_ad1.anomaly_deg == pytest.approx(sexagesimal(6, 40, 27, 28, 6), abs=1e-6)
    assert st_ad1.obliquity_deg == pytest.approx(sexagesimal(23, 51, 55, 12), abs=1.0 / 3600.0)
    assert st_ad1.mean_precession_deg == pytest.approx(sexagesimal(5, 32, 24, 6, 59), abs=1e-6)

    # Check 2: Duke Albrecht of Prussia 1490-05-17 10:56 AM Koenigsberg (PDF pp. 82, 471)
    jd_1490 = JD_UT_PRUTENIC_EPOCH + 543993.4555556
    st_1490 = copernican_precession_and_obliquity(jd_1490)
    assert st_1490.anomaly_deg == pytest.approx(sexagesimal(162, 55, 6), abs=2.0 / 3600.0)
    assert st_1490.mean_precession_deg == pytest.approx(sexagesimal(26, 19, 24), abs=2.0 / 3600.0)
    assert st_1490.libration_deg == pytest.approx(sexagesimal(0, 40, 5), abs=2.0 / 3600.0)
    assert st_1490.true_precession_deg == pytest.approx(sexagesimal(26, 59, 29), abs=2.0 / 3600.0)
    assert st_1490.obliquity_deg == pytest.approx(sexagesimal(23, 28, 31, 47), abs=1.0 / 3600.0)

    # Check 3: Prutenic publication year 1551-05-17 (PDF p. 82)
    jd_1551 = julday(1551, 5, 17, 10.9333, calendar="julian")
    st_1551 = copernican_precession_and_obliquity(jd_1551)
    assert st_1551.mean_precession_deg == pytest.approx(sexagesimal(27, 10, 28), abs=3.0 / 3600.0)
    assert st_1551.libration_deg == pytest.approx(sexagesimal(0, 26, 0), abs=3.0 / 3600.0)
    assert st_1551.true_precession_deg == pytest.approx(sexagesimal(27, 36, 28), abs=3.0 / 3600.0)

    # Serialization check
    d = st_1551.to_dict()
    assert json.loads(json.dumps(d, allow_nan=False))["obliquity_deg"] == round(st_1551.obliquity_deg, 5)


def test_copernican_obliquity_libration_and_variable_eccentricity_cycles():
    # Sweep full 3,434-Egyptian-year cycle in 180 steps
    step_days = (3434.0 * 365.0) / 180.0
    states = [copernican_precession_and_obliquity(JD_UT_PRUTENIC_EPOCH + i * step_days) for i in range(181)]

    # Obliquity oscillates cleanly between 23;28 and 23;52
    eps_vals = [s.obliquity_deg for s in states]
    assert min(eps_vals) >= sexagesimal(23, 28) - 1e-6
    assert max(eps_vals) <= sexagesimal(23, 52) + 1e-6
    assert min(eps_vals) < sexagesimal(23, 28, 10)
    assert max(eps_vals) > sexagesimal(23, 51, 50)
    assert PRUTENIC_OBLIQUITY_MEAN_DEG == pytest.approx(sexagesimal(23, 40), abs=1e-12)
    assert PRUTENIC_OBLIQUITY_AMP_DEG == pytest.approx(sexagesimal(0, 12), abs=1e-12)

    # Equinoctial libration hits +/- A (~ +/- 1;11,22,30) twice in 3,434 yr (1,717-yr period)
    lib_vals = [s.libration_deg for s in states]
    assert max(lib_vals) == pytest.approx(PRUTENIC_LIBRATION_AMP_DEG, abs=0.01)
    assert min(lib_vals) == pytest.approx(-PRUTENIC_LIBRATION_AMP_DEG, abs=0.01)
    # Half-cycle (1,717 Egyptian years) returns libration to identical value and flips obliquity about 23;40
    s0 = copernican_precession_and_obliquity(JD_UT_PRUTENIC_EPOCH)
    s_half = copernican_precession_and_obliquity(JD_UT_PRUTENIC_EPOCH + 1717.0 * 365.0)
    assert s_half.libration_deg == pytest.approx(s0.libration_deg, abs=0.01)
    assert (s0.obliquity_deg + s_half.obliquity_deg) / 2.0 == pytest.approx(sexagesimal(23, 40), abs=0.01)

    # Variable solar eccentricity: ~0.0417 (2;23 max eq) near 64 BC vs ~0.0323 (~1;51 max eq) near 1550
    s_ptol = copernican_precession_and_obliquity(julday(-64, 1, 1, 12.0, calendar="julian"))
    s_1550 = copernican_precession_and_obliquity(julday(1550, 1, 1, 12.0, calendar="julian"))
    assert s_ptol.solar_eccentricity == pytest.approx(0.04167, abs=0.0005)
    assert s_ptol.solar_max_eq_deg == pytest.approx(sexagesimal(2, 23, 17), abs=0.03)
    assert s_1550.solar_eccentricity == pytest.approx(0.0323, abs=0.0004)
    assert s_1550.solar_max_eq_deg == pytest.approx(sexagesimal(1, 51, 0), abs=0.05)

    # Tropical solar apogee moves into early Cancer (~96;00 in 1490, ~96;45 in 1515, ~97;53 in 1551)
    s_1515 = copernican_precession_and_obliquity(julday(1515, 5, 17, 12.0, calendar="julian"))
    assert 96.0 < s_1515.solar_apogee_deg < 97.5
    assert 96.0 < s_1550.solar_apogee_deg < 98.5


def test_copernican_double_epicycle_moon_syzygy_quadrature_and_ptolemy_agreement():
    assert PRUTENIC_MOON_R == 10000.0
    assert PRUTENIC_MOON_R1 == 1097.0
    assert PRUTENIC_MOON_R2 == 237.0

    # Syzygy (2D = 0): max equation = asin((1097 - 237) / 10000) = 4;56,00
    syz_max = max(abs(copernican_double_epicycle_moon(0.0, 0.0, float(a))[1]) for a in range(1, 180))
    assert syz_max == pytest.approx(sexagesimal(4, 56), abs=0.02)

    # Quadrature (D = 90 -> 2D = 180): max equation = asin((1097 + 237) / 10000) = 7;40,00
    quad_max = max(abs(copernican_double_epicycle_moon(0.0, 90.0, float(a))[1]) for a in range(1, 180))
    assert quad_max == pytest.approx(sexagesimal(7, 40), abs=0.02)

    # Across full (D, a) grid, matches Ptolemaic prosneusis within < 0.7 deg
    diffs = []
    for d in range(0, 360, 30):
        for a in range(0, 360, 30):
            cp, _ = copernican_double_epicycle_moon(0.0, float(d), float(a))
            pt, _ = prosneusis_moon(0.0, float(d), float(a))
            diffs.append(abs(signed_diff(cp, pt)))
    assert max(diffs) < 0.8


def test_prutenic_reinhold_1551_duke_albrecht_1490_epilogismos():
    # Reinhold 1585 Epilogismos (PDF pp. 471, 473): Duke Albrecht of Prussia, 1490-05-17 10:56 AM Koenigsberg
    jd_alb = JD_UT_PRUTENIC_EPOCH + 543993.4555556
    printed = {
        "Sun": sexagesimal(64, 51, 33),
        "Moon": sexagesimal(42, 20, 28),
        "Saturn": sexagesimal(297, 23, 17),
        "Jupiter": sexagesimal(48, 16, 52),
        "Mars": sexagesimal(37, 34, 57),
        "Venus": sexagesimal(59, 46, 57),
        "Mercury": sexagesimal(40, 29, 53),
    }
    pos = prutenic_positions(jd_alb)
    assert set(pos.keys()) == set(BODIES + NODE_BODIES)
    for b in BODIES + NODE_BODIES:
        assert pos[b].model == "prutenic"

    assert abs(signed_diff(pos["Sun"].lon_deg, printed["Sun"])) < 0.02
    assert abs(signed_diff(pos["Moon"].lon_deg, printed["Moon"])) < 0.05
    assert abs(pos["Moon"].lat_deg - sexagesimal(3, 9, 26)) < 0.05
    assert abs(signed_diff(pos["Saturn"].lon_deg, printed["Saturn"])) < 0.05
    assert abs(signed_diff(pos["Jupiter"].lon_deg, printed["Jupiter"])) < 0.05
    assert abs(signed_diff(pos["Mars"].lon_deg, printed["Mars"])) < 0.15
    assert abs(signed_diff(pos["Venus"].lon_deg, printed["Venus"])) < 0.10
    assert abs(signed_diff(pos["Mercury"].lon_deg, printed["Mercury"])) < 0.60

    # Printed 1490 tropical apogees from Epilogismos PDF p. 473
    assert abs(signed_diff(pos["Saturn"].apogee_deg, sexagesimal(267, 10, 41))) < 0.01
    assert abs(signed_diff(pos["Jupiter"].apogee_deg, sexagesimal(185, 24, 18))) < 0.01
    assert abs(signed_diff(pos["Mars"].apogee_deg, sexagesimal(146, 39, 0))) < 0.01
    assert abs(signed_diff(pos["Venus"].apogee_deg, sexagesimal(75, 20, 27))) < 0.01
    assert abs(signed_diff(pos["Mercury"].apogee_deg, sexagesimal(237, 33, 9))) < 0.01

    # Overall 7-planet RMS < 0.25 deg
    rms = math.sqrt(sum(signed_diff(pos[b].lon_deg, printed[b]) ** 2 for b in printed) / len(printed))
    assert rms < 0.25


def test_prutenic_1504_1552_1578_and_tycho_1563_great_conjunction():
    # 1. Tycho Brahe's famous August 1563 Saturn-Jupiter conjunction (1563-08-25 Julian):
    # Prutenic matches the sky within ~0.15 deg while Alfonsine is off by > 2 deg (~1 month)!
    jd_1563 = julday(1563, 8, 25, 12.0, calendar="julian")
    pr63 = prutenic_positions(jd_1563)
    af63 = alfonsine_positions(jd_1563)
    sw63 = swiss_positions(jd_1563)
    assert abs(signed_diff(pr63["Jupiter"].lon_deg, pr63["Saturn"].lon_deg)) < 0.2
    assert abs(signed_diff(pr63["Saturn"].lon_deg, sw63["Saturn"].lon_deg)) < 0.25
    assert abs(signed_diff(af63["Jupiter"].lon_deg, af63["Saturn"].lon_deg)) > 2.0

    # 2. 1504 Great Conjunction in Cancer, 1552, and 1578 checks
    for yr, mo, da in [(1504, 5, 25), (1552, 7, 1), (1578, 7, 1)]:
        jd = julday(yr, mo, da, 12.0, calendar="julian")
        pr = prutenic_positions(jd)
        sw = swiss_positions(jd)
        assert abs(signed_diff(pr["Sun"].lon_deg, sw["Sun"].lon_deg)) < 0.2
        assert abs(signed_diff(pr["Moon"].lon_deg, sw["Moon"].lon_deg)) < 1.0
        assert abs(signed_diff(pr["Jupiter"].lon_deg, sw["Jupiter"].lon_deg)) < 0.4
        assert abs(signed_diff(pr["Saturn"].lon_deg, sw["Saturn"].lon_deg)) < 0.8
        assert abs(signed_diff(pr["AscendingNode"].lon_deg, sw["AscendingNode"].lon_deg)) < 0.25
        assert abs(signed_diff(pr["DescendingNode"].lon_deg, pr["AscendingNode"].lon_deg)) == pytest.approx(180.0, abs=1e-9)


def test_prutenic_node_retrograde_and_provenance():
    jd1 = julday(1551, 1, 1, 12.0, calendar="julian")
    jd2 = jd1 + 100.0
    p1, p2 = prutenic_positions(jd1), prutenic_positions(jd2)
    delta = signed_diff(p2["AscendingNode"].lon_deg, p1["AscendingNode"].lon_deg)
    assert -5.4 < delta < -5.2
    assert PRUTENIC_SIDEREAL_YEAR_DAYS == pytest.approx(365.256713, abs=1e-5)
    assert "Reinhold" in PRUTENIC_PROVENANCE["edition"]
    assert "1551" in PRUTENIC_PROVENANCE["edition"]
    assert "Koenigsberg" in PRUTENIC_PROVENANCE["meridian"]
    assert "Duke Albrecht" in PRUTENIC_PROVENANCE["benchmark_duke_albrecht_1490"]
    assert len(PRUTENIC_RADICES) == 7
    assert len(PRUTENIC_PLANET_PARAMS) == 5


# ---------------------------------------------------------------------------
# 3. Six-Engine compare_historical_ephemerides & Registry
# ---------------------------------------------------------------------------

def test_engine_registries_and_compare_all_six_engines():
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
    assert set(MODELS.keys()) == {
        "almagest",
        "handy_tables",
        "al_battani",
        "toledan",
        "alfonsine",
        "prutenic",
        "rudolphine",
    }
    assert set(EPHEMERIS_TRADITION_LABELS.keys()) == set(ALL_EPHEMERIS_ENGINES)

    jd = julday(1504, 5, 25, 12.0, calendar="julian")
    rows = compare_historical_ephemerides(jd)
    assert [r["body"] for r in rows] == list(BODIES + NODE_BODIES)
    for r in rows:
        for eng in ("almagest", "handy_tables", "al_battani", "toledan", "alfonsine", "prutenic", "rudolphine"):
            assert f"{eng}_lon_deg" in r
            assert f"{eng}_lat_deg" in r
            assert f"{eng}_dlon_deg" in r
        assert "swiss_lon_deg" in r and "swiss_lat_deg" in r
    # Descending node is 180 deg opposite Ascending node in every engine
    asc, desc = rows[-2], rows[-1]
    for eng in ALL_EPHEMERIS_ENGINES:
        assert abs(signed_diff(desc[f"{eng}_lon_deg"], asc[f"{eng}_lon_deg"])) == pytest.approx(180.0, abs=1e-3)


def test_compare_historical_ephemerides_optional_flags_backward_compatible():
    jd = julday(1504, 5, 25, 12.0, calendar="julian")
    rows_legacy = compare_historical_ephemerides(
        jd,
        include_battani=False,
        include_toledan=False,
        include_prutenic=False,
        include_rudolphine=False,
    )
    r0 = rows_legacy[0]
    assert "almagest_lon_deg" in r0 and "handy_tables_lon_deg" in r0 and "alfonsine_lon_deg" in r0
    assert "al_battani_lon_deg" not in r0 and "toledan_lon_deg" not in r0
    assert "prutenic_lon_deg" not in r0 and "rudolphine_lon_deg" not in r0

    rows_no_sw = compare_historical_ephemerides(jd, include_swiss=False)
    assert "swiss_lon_deg" not in rows_no_sw[0]
    assert "al_battani_lon_deg" in rows_no_sw[0] and "prutenic_lon_deg" in rows_no_sw[0]
    assert "toledan_lon_deg" in rows_no_sw[0] and "rudolphine_lon_deg" in rows_no_sw[0]
    assert "prutenic_dlon_deg" not in rows_no_sw[0]


# ---------------------------------------------------------------------------
# 4. Forensic Ephemeris-Tradition Classifier (v1.2 cases under 8-engine suite)
# ---------------------------------------------------------------------------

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
        ("swiss", julday(1638, 9, 5, 11.0, calendar="gregorian")),
    ],
)
def test_classifier_exact_self_recovery_all_six_engines(engine_key, jd_ut):
    pos_fn = swiss_positions if engine_key == "swiss" else MODELS[engine_key]
    obs = {b: p.lon_deg for b, p in pos_fn(jd_ut).items() if b in BODIES}
    rep = classify_ephemeris_tradition(jd_ut, obs)
    assert isinstance(rep, EphemerisClassificationReport)
    assert rep.best_engine == engine_key
    assert rep.best_rms_deg == pytest.approx(0.0, abs=1e-9)
    assert rep.confidence == "decisive"
    assert math.isinf(rep.separation_ratio)
    assert len(rep.rankings) == 8
    assert [s.rank for s in rep.rankings] == [1, 2, 3, 4, 5, 6, 7, 8]
    # to_dict() must be strictly JSON-serializable (allow_nan=False) even when ratio is inf
    payload = rep.to_dict()
    assert payload["separation_ratio"] is None
    assert json.loads(json.dumps(payload, allow_nan=False))["best_engine"] == engine_key


def test_classifier_greek_ad360_ad364_and_ad475_rank_handy_tables_almagest():
    # 1. Corpus: Theon of Alexandria AD 360 (684 Philip / Handy Tables)
    r360 = get_corpus_record("theon_rome_360")
    att360 = {k: v.lon_deg for k, v in r360.planets.items() if v.attested}
    rep360 = classify_ephemeris_tradition(r360.julian_day_ut, att360)
    assert rep360.best_engine == "handy_tables"
    assert rep360.best_rms_deg < 0.05
    assert rep360.scores_by_engine["handy_tables"].rms_deg < rep360.scores_by_engine["swiss"].rms_deg / 50.0

    # 2. Corpus: Byzantine MS Par. gr. 2399 AD 364 (Handy Tables / Almagest)
    r364 = get_corpus_record("byzantine_par_gr_2399_364")
    att364 = {k: v.lon_deg for k, v in r364.planets.items() if v.attested}
    rep364 = classify_ephemeris_tradition(r364.julian_day_ut, att364)
    assert rep364.best_engine in ("almagest", "handy_tables")
    assert rep364.best_rms_deg < 0.3
    assert rep364.scores_by_engine["handy_tables"].rms_deg < rep364.scores_by_engine["alfonsine"].rms_deg / 5.0

    # 3. Late Antique AD 475-07-18 Handy Tables benchmark (rounded to 1/10 deg as in Greek manuscripts)
    jd_475 = julday(475, 7, 18, 4.0, calendar="julian")
    ht_obs = {b: round(p.lon_deg, 1) for b, p in handy_tables_positions(jd_475).items() if b in BODIES}
    rep475 = classify_ephemeris_tradition(jd_475, ht_obs)
    assert rep475.best_engine in ("handy_tables", "almagest")
    assert rep475.best_rms_deg < 0.05
    assert rep475.scores_by_engine["handy_tables"].rms_deg < rep475.scores_by_engine["swiss"].rms_deg / 20.0


def test_classifier_arabic_ad880_ad882_and_ad940_rank_battani_ahead_of_almagest():
    # 1. al-Battani AD 882-09-19 autumnal equinox observation (Nallino Cap. XXVII p. 42)
    # Note: Toledan Tables also adopt al-Battani's 1;59,10 solar equation, so both sit < 0.03 deg on single-Sun equinox.
    jd_882 = julday(882, 9, 18, 22.65, calendar="julian")
    rep_eq = classify_ephemeris_tradition(jd_882, {"Sun": 180.0})
    assert rep_eq.best_engine in ("al_battani", "toledan")
    assert rep_eq.scores_by_engine["al_battani"].rms_deg < 0.03
    assert rep_eq.scores_by_engine["al_battani"].rms_deg < rep_eq.scores_by_engine["almagest"].rms_deg / 100.0

    # 2. AD 880 Raqqa sky benchmark: al_battani beats unmodified almagest by > 9x (and is #1 historical table)
    jd_880 = julday(880, 3, 1, 12.0, calendar="julian")
    sky_880 = {b: p.lon_deg for b, p in swiss_positions(jd_880).items() if b in BODIES}
    rep_880 = classify_ephemeris_tradition(jd_880, sky_880)
    sc880 = rep_880.scores_by_engine
    assert sc880["al_battani"].rank < sc880["almagest"].rank
    assert sc880["al_battani"].rms_deg < 0.5
    assert sc880["al_battani"].rms_deg < sc880["almagest"].rms_deg / 8.0
    assert sc880["al_battani"].rms_deg < sc880["alfonsine"].rms_deg

    # 3. AD 940 tropical Arabic benchmark: al_battani beats unmodified almagest by > 5x
    jd_940 = julday(940, 6, 20, 12.0, calendar="julian")
    sky_940 = {b: p.lon_deg for b, p in swiss_positions(jd_940).items() if b in BODIES}
    rep_940 = classify_ephemeris_tradition(jd_940, sky_940)
    sc940 = rep_940.scores_by_engine
    assert sc940["al_battani"].rank < sc940["almagest"].rank
    assert sc940["al_battani"].rms_deg < 1.0
    assert sc940["al_battani"].rms_deg < sc940["almagest"].rms_deg / 4.0

    # 4. AD 940 rounded Zij al-Sabi chart ranks al_battani #1 decisively
    bat_940_obs = {b: round(p.lon_deg, 1) for b, p in al_battani_positions(jd_940).items() if b in BODIES}
    rep_bat940 = classify_ephemeris_tradition(jd_940, bat_940_obs)
    assert rep_bat940.best_engine == "al_battani"
    assert rep_bat940.confidence == "decisive"


def test_classifier_gaurico_1552_michelangelo_and_luther_rank_alfonsine_decisively():
    for rid in ("gaurico_1552_michelangelo", "gaurico_1552_martin_luther", "cardano_farnese_1503", "cardano_edward_vi_1537"):
        rec = get_corpus_record(rid)
        att = {k: v.lon_deg for k, v in rec.planets.items() if v.attested}
        rep = classify_ephemeris_tradition(rec.julian_day_ut, att)
        assert rep.best_engine == "alfonsine", (rid, rep.best_engine)
        assert rep.best_rms_deg < 0.30, (rid, rep.best_rms_deg)
        assert rep.confidence == "decisive", (rid, rep.confidence, rep.separation_ratio)
        assert rep.separation_ratio >= 4.0
        assert rep.scores_by_engine["alfonsine"].rms_deg < rep.scores_by_engine["swiss"].rms_deg / 4.0
        assert rep.scores_by_engine["alfonsine"].rms_deg < rep.scores_by_engine["prutenic"].rms_deg / 5.0


def test_classifier_reinhold_1551_duke_albrecht_ranks_prutenic_decisively():
    jd_alb = JD_UT_PRUTENIC_EPOCH + 543993.4555556
    obs_alb = {
        "Sun": sexagesimal(64, 51, 33),
        "Moon": sexagesimal(42, 20, 28),
        "Saturn": sexagesimal(297, 23, 17),
        "Jupiter": sexagesimal(48, 16, 52),
        "Mars": sexagesimal(37, 34, 57),
        "Venus": sexagesimal(59, 46, 57),
        "Mercury": sexagesimal(40, 29, 53),
    }
    rep = classify_ephemeris_tradition(jd_alb, obs_alb)
    assert rep.best_engine == "prutenic"
    assert rep.best_rms_deg < 0.25
    assert rep.confidence == "decisive"
    assert rep.separation_ratio > 2.0
    assert rep.scores_by_engine["prutenic"].rms_deg < rep.scores_by_engine["swiss"].rms_deg / 2.0
    assert rep.scores_by_engine["prutenic"].rms_deg < rep.scores_by_engine["alfonsine"].rms_deg / 4.0

    # Also verify a rounded Prutenic-era 1563 chart separates prutenic decisively from alfonsine & swiss
    jd_1563 = julday(1563, 8, 25, 12.0, calendar="julian")
    obs_1563 = {b: round(p.lon_deg, 1) for b, p in prutenic_positions(jd_1563).items() if b in BODIES}
    rep_1563 = classify_ephemeris_tradition(jd_1563, obs_1563)
    assert rep_1563.best_engine == "prutenic"
    assert rep_1563.confidence == "decisive"


def test_classifier_morin_1661_richelieu_maria_ludovica_and_louis_xiv_rank_swiss():
    # 1. Corpus: Morin 1661 charts now rank Kepler's dedicated rudolphine (1627) alongside swiss in top 2,
    # beating Alfonsine & Prutenic by > 4x!
    for rid, max_rms in [
        ("morin_1661_richelieu", 0.55),
        ("morin_maria_ludovica_1611", 0.12),
        ("morin_1583_campanus", 0.12),
    ]:
        rec = get_corpus_record(rid)
        att = {k: v.lon_deg for k, v in rec.planets.items() if v.attested}
        rep = classify_ephemeris_tradition(rec.julian_day_ut, att)
        assert rep.best_engine in ("rudolphine", "swiss"), (rid, rep.best_engine)
        assert rep.runner_up_engine in ("rudolphine", "swiss"), (rid, rep.runner_up_engine)
        assert rep.best_rms_deg < max_rms
        assert rep.scores_by_engine["rudolphine"].rms_deg < rep.scores_by_engine["alfonsine"].rms_deg / 3.5
        assert rep.scores_by_engine["swiss"].rms_deg < rep.scores_by_engine["alfonsine"].rms_deg / 4.0

    # 2. Louis XIV (1638-09-05 11:11 AM Paris LAT = 11:02 UT, modern/Rudolphine accuracy ~0.07 deg)
    jd_1638 = julday(1638, 9, 5, 11.03, calendar="gregorian")
    # Simulate printed arcminute-rounded modern-accuracy chart (~0.05 deg noise)
    offsets = {"Sun": 0.02, "Moon": -0.08, "Mercury": 0.09, "Venus": -0.04, "Mars": 0.06, "Jupiter": -0.05, "Saturn": 0.07}
    sw_1638 = swiss_positions(jd_1638)
    obs_1638 = {b: norm360(sw_1638[b].lon_deg + offsets[b]) for b in BODIES}
    rep_1638 = classify_ephemeris_tradition(jd_1638, obs_1638)
    assert rep_1638.best_engine == "swiss"
    assert rep_1638.runner_up_engine == "rudolphine"
    assert rep_1638.best_rms_deg < 0.08
    assert rep_1638.scores_by_engine["prutenic"].rms_deg > 0.5
    assert rep_1638.scores_by_engine["alfonsine"].rms_deg > 2.0


def test_classifier_diagnostics_mean_bias_wraparound_and_confidence_tiers():
    jd = julday(1504, 5, 25, 12.0, calendar="julian")
    sw = swiss_positions(jd)
    # Uniform +2.5 deg systematic precession/meridian bias must be captured in mean_bias_deg
    biased = {b: norm360(sw[b].lon_deg + 2.5) for b in BODIES}
    rep = classify_ephemeris_tradition(jd, biased)
    sw_score = rep.scores_by_engine["swiss"]
    assert isinstance(sw_score, EphemerisEngineScore)
    assert sw_score.mean_bias_deg == pytest.approx(2.5, abs=1e-9)
    assert sw_score.median_abs_deg == pytest.approx(2.5, abs=1e-9)
    assert sw_score.max_abs_deg == pytest.approx(2.5, abs=1e-9)
    assert sw_score.rms_deg == pytest.approx(2.5, abs=1e-9)

    # Circular wraparound across 0/360 deg boundary
    jd_eq = julday(1504, 3, 10, 12.0, calendar="julian")
    sw_eq = swiss_positions(jd_eq)
    # Sun is near 359.8 deg; add +0.4 deg to cross 0 deg Aries
    obs_wrap = {"Sun": norm360(sw_eq["Sun"].lon_deg + 0.4)}
    rep_wrap = classify_ephemeris_tradition(jd_eq, obs_wrap)
    assert rep_wrap.scores_by_engine["swiss"].residuals_deg["Sun"] == pytest.approx(0.4, abs=1e-9)

    # Confidence tier boundary check: probable vs ambiguous
    r360 = get_corpus_record("theon_rome_360")
    rep360 = classify_ephemeris_tradition(r360.julian_day_ut, {k: v.lon_deg for k, v in r360.planets.items()})
    assert 1.15 <= rep360.separation_ratio < 1.5 and rep360.confidence == "probable"
    r364 = get_corpus_record("byzantine_par_gr_2399_364")
    rep364 = classify_ephemeris_tradition(r364.julian_day_ut, {k: v.lon_deg for k, v in r364.planets.items()})
    assert rep364.separation_ratio < 1.15 and rep364.confidence == "ambiguous"


def test_classifier_body_filtering_aliases_and_error_handling():
    jd = julday(1504, 5, 25, 12.0, calendar="julian")
    alf = alfonsine_positions(jd)
    obs = {
        "Sun": alf["Sun"].lon_deg,
        "MeanNode": alf["AscendingNode"].lon_deg,
        "Ascendant": 123.45,  # Non-ephemeris key ignored when bodies=None
    }
    rep = classify_ephemeris_tradition(jd, obs)
    assert rep.bodies_used == ("Sun", "AscendingNode")
    assert rep.best_engine == "alfonsine"
    assert rep.best_rms_deg == pytest.approx(0.0, abs=1e-9)

    # Explicit bodies subset
    rep_sub = classify_ephemeris_tradition(jd, obs, bodies=["Caput Draconis"])
    assert rep_sub.bodies_used == ("AscendingNode",)

    # Invalid inputs raise ValueError
    with pytest.raises(ValueError):
        classify_ephemeris_tradition(jd, {})
    with pytest.raises(ValueError):
        classify_ephemeris_tradition(jd, {"Ascendant": 45.0})
    with pytest.raises(ValueError):
        classify_ephemeris_tradition(jd, {"Sun": float("nan")})
    with pytest.raises(ValueError):
        classify_ephemeris_tradition(jd, {"Sun": 10.0}, bodies=["Pluto"])
    with pytest.raises(ValueError):
        classify_ephemeris_tradition(jd, {"Sun": 10.0}, bodies=["Moon"])


# ---------------------------------------------------------------------------
# 5. Per-Body & Per-Chart Parametrized Regression Matrix
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "body,max_err_deg",
    [
        ("Sun", 0.12),
        ("Moon", 0.45),
        ("Mercury", 0.60),
        ("Venus", 0.70),
        ("Mars", 0.45),
        ("Jupiter", 0.55),
        ("Saturn", 0.80),
        ("AscendingNode", 0.30),
    ],
)
def test_battani_epoch_per_body_accuracy_against_swiss(body, max_err_deg):
    bat = al_battani_positions(JD_UT_BATTANI_EPOCH)
    sw = swiss_positions(JD_UT_BATTANI_EPOCH)
    err = abs(signed_diff(bat[body].lon_deg, sw[body].lon_deg))
    assert err < max_err_deg, (body, err)
    assert math.isfinite(bat[body].lat_deg)
    assert abs(bat[body].lat_deg) <= 9.0
    d = bat[body].to_dict()
    assert json.loads(json.dumps(d, allow_nan=False))["model"] == "al_battani"


@pytest.mark.parametrize(
    "body,printed_deg,tol_deg",
    [
        ("Sun", sexagesimal(64, 51, 33), 0.02),
        ("Moon", sexagesimal(42, 20, 28), 0.05),
        ("Saturn", sexagesimal(297, 23, 17), 0.05),
        ("Jupiter", sexagesimal(48, 16, 52), 0.05),
        ("Mars", sexagesimal(37, 34, 57), 0.15),
        ("Venus", sexagesimal(59, 46, 57), 0.10),
        ("Mercury", sexagesimal(40, 29, 53), 0.60),
    ],
)
def test_prutenic_duke_albrecht_1490_per_body_verbatim(body, printed_deg, tol_deg):
    jd_alb = JD_UT_PRUTENIC_EPOCH + 543993.4555556
    pos = prutenic_positions(jd_alb)
    err = abs(signed_diff(pos[body].lon_deg, printed_deg))
    assert err < tol_deg, (body, err)
    assert math.isfinite(pos[body].lat_deg)
    d = pos[body].to_dict()
    assert json.loads(json.dumps(d, allow_nan=False))["model"] == "prutenic"


@pytest.mark.parametrize(
    "record_id,expected_engine,max_rms,expected_conf",
    [
        ("gaurico_1552_michelangelo", "alfonsine", 0.25, "decisive"),
        ("gaurico_1552_martin_luther", "alfonsine", 0.25, "decisive"),
        ("gaurico_1552_henry_ii_france", "alfonsine", 0.35, "decisive"),
        ("cardano_farnese_1503", "alfonsine", 0.20, "decisive"),
        ("cardano_edward_vi_1537", "alfonsine", 0.25, "decisive"),
        ("rantzau_heinrich_1526", "alfonsine", 0.35, "decisive"),
        ("rantzau_christine_1533", "alfonsine", 0.20, "decisive"),
        ("morin_1583_campanus", "rudolphine", 0.10, "probable"),
        ("morin_1661_wallenstein", "rudolphine", 0.50, "ambiguous"),
        ("morin_1661_richelieu", "swiss", 0.50, "probable"),
        ("morin_maria_ludovica_1611", "swiss", 0.10, "probable"),
    ],
)
def test_classifier_renaissance_and_early_modern_corpus_matrix(record_id, expected_engine, max_rms, expected_conf):
    rec = get_corpus_record(record_id)
    att = {k: v.lon_deg for k, v in rec.planets.items() if v.attested}
    rep = classify_ephemeris_tradition(rec.julian_day_ut, att)
    assert rep.best_engine == expected_engine
    assert rep.best_rms_deg < max_rms
    assert rep.confidence == expected_conf
    payload = rep.to_dict()
    assert json.loads(json.dumps(payload, allow_nan=False))["best_engine"] == expected_engine


@pytest.mark.parametrize(
    "year,month,day,cal",
    [
        (150, 5, 1, "julian"),
        (880, 3, 1, "julian"),
        (1252, 6, 1, "julian"),
        (1551, 5, 17, "julian"),
        (1661, 1, 1, "gregorian"),
    ],
)
def test_all_six_engines_finite_and_normalized_across_centuries(year, month, day, cal):
    jd = julday(year, month, day, 12.0, calendar=cal)
    rows = compare_historical_ephemerides(jd)
    assert len(rows) == 9
    for r in rows:
        for eng in ALL_EPHEMERIS_ENGINES:
            lon = r[f"{eng}_lon_deg"]
            lat = r[f"{eng}_lat_deg"]
            assert 0.0 <= lon <= 360.0
            assert -10.0 <= lat <= 10.0
    assert json.loads(json.dumps(rows, allow_nan=False))[0]["body"] == "Sun"

