"""Unit and historical benchmark tests for Sidera v0.2 (eras, Almagest, paleography, bounds, horoscopes)."""

import math
import pytest

from sidera import core, ephem
from sidera.bounds import BOUND_TABLES, BoundSystem, bound_at
from sidera.eras import (
    JD_NABONASSAR_NOON,
    JD_PHILIP_NOON,
    historical_to_jd,
    jd_to_alexandrian,
    jd_to_nabonassar,
    jd_to_philip,
    jd_to_yazdijird,
    julian_to_jd,
    nabonassar_to_jd,
)
from sidera.horoscopes import audit_benchmark, compute_lots, rising_times_clime, visibility_phase
from sidera.paleography import encode_numeral, greek_encode, greek_neighbors, latin_roman_neighbors, paleographic_neighbors, roman_encode
from sidera.ptolemy import almagest_all_planets, almagest_moon, babylonian_sidereal_offset_deg


def test_oct_1582_historical_calendar_boundary():
    # Oct 4, 1582 Julian immediately precedes Oct 15, 1582 Gregorian
    jd_oct4 = ephem.julday(1582, 10, 4, 0.0, calendar="historical")
    jd_oct15 = ephem.julday(1582, 10, 15, 0.0, calendar="historical")
    assert abs((jd_oct15 - jd_oct4) - 1.0) < 1e-9
    # Non-existent gap dates raise ValueError
    with pytest.raises(ValueError):
        ephem.julday(1582, 10, 10, 0.0, calendar="historical")
    with pytest.raises(ValueError):
        historical_to_jd(1582, 10, 10, 0.0)


def test_ancient_eras_nabonassar_philip_alexandrian_yazdijird():
    # Nabonassar 1, Thoth 1, noon Alexandria = 747 BC Feb 26 = JD 1448638.0
    assert abs(nabonassar_to_jd(1, 1, 1, 0.0) - JD_NABONASSAR_NOON) < 1e-9
    n1 = jd_to_nabonassar(JD_NABONASSAR_NOON)
    assert (n1.year, n1.month_name, n1.day) == (1, "Thoth", 1)

    p1 = jd_to_philip(JD_PHILIP_NOON)
    assert (p1.year, p1.month_name, p1.day) == (1, "Thoth", 1)

    # Emperor Hadrian birthday: AD 76-01-24 Julian -> Alexandrian Tybi 28 (leap year 76 -> Thoth 1 = Aug 30, 75)
    jd_had = julian_to_jd(76, 1, 24, 6.0)
    alex = jd_to_alexandrian(jd_had)
    assert (alex.month_name, alex.day) == ("Tybi", 28)

    # Yazdijird III epoch: AD 632-06-16 Julian -> Year 1, Farwardin 1
    jd_yz = julian_to_jd(632, 6, 16, 12.0)
    yz = jd_to_yazdijird(jd_yz)
    assert (yz.year, yz.month_name, yz.day) == (1, "Farwardin", 1)


def test_almagest_engine_matches_ptolemy_equinox_and_antoninus_era():
    # 1. Ptolemy's own Book III.1 vernal equinox: Antoninus Yr 3, Pachon 7, 1h after noon Alex = AD 140-03-22 11:00 UT
    jd_eq = ephem.julday(140, 3, 22, 11.0, calendar="julian")
    alm_eq = almagest_all_planets(jd_eq)["Sun"].true_lon_deg
    assert abs(core.signed_diff(alm_eq, 0.0)) < 0.05, f"Almagest AD 140 equinox {alm_eq:.3f}° not at 0° Ari"

    # 2. All 7 planets in AD 139-05-17 share Ptolemy's well-known ~0.5°-1.6° AD 140 equinox lag
    jd = ephem.julday(139, 5, 17, 12.0, calendar="julian")
    alm = almagest_all_planets(jd)
    sky = ephem.all_planets(jd, zodiac="tropical", include_nodes=False)
    for body, tol in (("Sun", 1.3), ("Moon", 1.7), ("Venus", 1.5), ("Mars", 1.0), ("Jupiter", 1.2), ("Saturn", 1.0), ("Mercury", 1.5)):
        err = abs(core.signed_diff(alm[body].true_lon_deg, sky[body].lon))
        assert err < tol, f"Almagest {body} error {err:.2f}° >= {tol}°"


def test_almagest_moon_prosneusis_peak_matches_book_v8():
    # Verify Almagest Book V.8 max prosneusis c3 occurs near 2*eta = 114° (~13°08')
    # Sweep one synodic month from Nabonassar 1
    max_c3 = max(abs(almagest_moon(d * 0.25).eq_center_deg) for d in range(120))
    assert 13.0 <= max_c3 <= 13.25


def test_greek_and_latin_paleography_slips():
    assert greek_encode(0) == "ο̄"
    assert greek_encode(12) == "ιβʹ"
    assert greek_encode(18) == "ιηʹ"
    nbs_12 = {s.candidate: s for s in greek_neighbors(12, max_val=29)}
    assert 18 in nbs_12 and nbs_12[18].slip_class == "byzantine_minuscule"

    assert roman_encode(4) == "iv"
    assert roman_encode(29) == "xxix"
    nbs_iv = {s.candidate: s for s in latin_roman_neighbors(4, max_val=29)}
    assert 6 in nbs_iv and nbs_iv[6].slip_class == "inversion"

    assert encode_numeral(17, "arabic") == "يز"
    assert any(s.candidate == 27 for s in paleographic_neighbors(17, script="arabic", max_val=29))


def test_bound_tables_partition_360_and_verify_antigonus_l40():
    for sys_enum, table in BOUND_TABLES.items():
        assert len(table) == 12
        for sign_bounds in table:
            assert sign_bounds[-1][0] == 30
            assert len(sign_bounds) == 5
    # Verify Egyptian bounds explicitly cited in Antigonus L 40
    assert bound_at(core.parse_lon("19° Aries 00'"), BoundSystem.EGYPTIAN).lord == "Mercury"
    assert bound_at(core.parse_lon("15° Gemini 00'"), BoundSystem.EGYPTIAN).lord == "Venus"
    assert bound_at(core.parse_lon("6° Aquarius 00'"), BoundSystem.EGYPTIAN).lord == "Mercury"
    assert bound_at(core.parse_lon("15° Aries 00'"), BoundSystem.EGYPTIAN).lord == "Mercury"
    assert bound_at(core.parse_lon("5° Aries 00'"), BoundSystem.EGYPTIAN).lord == "Jupiter"


def test_hadrian_l76_audit_recovers_italica_latitude_and_venus_slip():
    rep = audit_benchmark("hadrian_l76")
    # Implied latitude from (1° Aqr, 22° Sco) at Ptolemy's obliquity = 37.03° N (Italica 37.44° N)
    assert rep.latitude_solution is not None and rep.latitude_solution.feasible
    assert abs(rep.latitude_solution.latitude_deg - 37.03) < 0.1
    assert rep.nearest_cities[0][0].startswith("Italica")
    # Sidereal shift matches Greco-Egyptian papyrus / Babylonian System B norm (~+4.45°)
    assert 3.5 < rep.median_shift_deg < 5.5
    assert "System B" in rep.best_historical_frame
    # Automated Greek paleography catches Venus 12° -> 18° Psc (ιβʹ -> ιηʹ)
    venus = next(r for r in rep.planets if r.body == "Venus")
    assert any(slip.candidate == 18 and abs(res) < 1.0 for slip, res in venus.paleographic_fixes)


def test_1504_great_conjunction_almagest_precession_drift():
    rep = audit_benchmark("conjunction_1504")
    jup = next(r for r in rep.planets if r.body == "Jupiter")
    sat = next(r for r in rep.planets if r.body == "Saturn")
    # True sky conjunction in Cancer ~16°27'; unmodified Almagest lags ~5° behind by AD 1504
    assert abs(core.signed_diff(jup.sky_lon_deg, sat.sky_lon_deg)) < 0.1
    assert 4.5 < (jup.sky_lon_deg - jup.almagest_lon_deg) < 6.0
    assert 4.5 < (sat.sky_lon_deg - sat.almagest_lon_deg) < 6.0


def test_rising_times_sum_360_and_lots_visibility():
    rt = rising_times_clime(30.97, 23.855556)
    assert abs(sum(deg for _, deg in rt) - 360.0) < 1e-9
    lots = compute_lots(301.0, 308.0, 301.0, is_day=False)
    assert len(lots) == 3
    v = visibility_phase("Saturn", 270.0, 302.7, speed_deg_day=0.09)
    assert v.solar_side == "oriental (morning)" and v.phase_label == "visible"
    assert babylonian_sidereal_offset_deg(julian_to_jd(76, 1, 24, 6.0), "system_b_8ari") > 3.0
