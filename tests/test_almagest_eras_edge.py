"""Independent cold-audit mathematical & astronomical edge-case tests for ptolemy.py, eras.py, and ephem.py.

Verifies primary Almagest parameters, worked historical observations (Books III, IV, V, IX, X, XI,
and Toomer 1984 Appendix A), quadrant/wraparound/retrograde behavior, BC leap years, noon-vs-midnight
boundaries, era round-trip inversions, and 1582 Gregorian cutover handling.
"""

from __future__ import annotations

import math

import pytest
import swisseph as swe

from sidera import core, ephem, eras, ptolemy


# ---------------------------------------------------------------------------
# 1. Primary Almagest parameters, precession law & table identities
# ---------------------------------------------------------------------------


def test_almagest_corrected_lunar_and_planetary_mean_motion_rates():
    # Almagest IV.3 & IV.7 (Table IV.4): corrected lunar anomaly rate 13;3,53,56,17,51,59 deg/day
    # (NOT the preliminary uncorrected Hipparchan 13;3,53,56,29,38,38 deg/day).
    expected_moon_anom = ptolemy.sexagesimal(13, 3, 53, 56, 17, 51) + 59.0 / (60.0 ** 6)
    expected_moon_lat = ptolemy.sexagesimal(13, 13, 45, 39, 48, 56) + 37.0 / (60.0 ** 6)
    assert abs(ptolemy.RATE_MOON_ANOM - expected_moon_anom) < 1e-14
    assert abs(ptolemy.RATE_MOON_LAT - expected_moon_lat) < 1e-14

    # Verify Ptolemy's 30-day monthly increments in Almagest IV.3 (Table IV.4):
    # anomaly: 31;56,58,8,55,59,30°; latitude: 36;52,49,54,28,18,30°
    assert abs(core.norm360(30.0 * ptolemy.RATE_MOON_ANOM) - (ptolemy.sexagesimal(31, 56, 58, 8, 55, 59) + 30.0 / (60.0 ** 6))) < 1e-11
    assert abs(core.norm360(30.0 * ptolemy.RATE_MOON_LAT) - (ptolemy.sexagesimal(36, 52, 49, 54, 28, 18) + 30.0 / (60.0 ** 6))) < 1e-11

    # Outer planet period conservation (Almagest IX.3): rate_lon + rate_anom == RATE_SUN_LON
    for body in ("Saturn", "Jupiter", "Mars"):
        p = ptolemy.PLANET_PARAMS[body]
        assert abs((p["rate_lon"] + p["rate_anom"]) - ptolemy.RATE_SUN_LON) < 1e-12


def test_almagest_solar_apogee_fixed_while_planetary_apogees_precess():
    # Per Almagest III.4, solar apogee stays fixed at 65;30° (Gemini 5;30°) across all epochs.
    s0 = ptolemy.almagest_sun(0.0)
    s884 = ptolemy.almagest_sun(884.0 * 365.0)
    assert s0.apogee_deg == pytest.approx(65.5, abs=1e-12)
    assert s884.apogee_deg == pytest.approx(65.5, abs=1e-12)

    # All five planetary apogees precess by 1° per 100 Egyptian years (36500 days).
    # At Antoninus Year 1 (Nabonassar 885, t = 884 Egyptian yr = +8;50.4°), they match Almagest IX–XI:
    antoninus_apogees = {
        "Saturn": 233.0,    # Sco 23° (XI.5)
        "Jupiter": 161.0,   # Vir 11° (XI.3)
        "Mars": 115.5,      # Cnc 25;30° (X.9)
        "Venus": 55.0,      # Tau 25° (X.1)
        "Mercury": 190.0,   # Lib 10° (IX.7)
    }
    t_ant1 = 884.0 * 365.0
    for body, expected_ap in antoninus_apogees.items():
        pos = ptolemy.almagest_planet(body, t_ant1)
        assert abs(core.signed_diff(pos.apogee_deg, expected_ap)) < 1.0 / 60.0


# ---------------------------------------------------------------------------
# 2. Primary Almagest worked observations & equation tables
# ---------------------------------------------------------------------------


def test_almagest_worked_sun_examples_book_iii_and_appendix_a():
    # (a) Almagest III.7: Autumnal equinox, Hadrian 17 (Nab 880), Athyr 7, 2h after noon Alexandria
    #     = AD 132 Sep 25, 12:00 UT (14:00 Alexandria Mean Time).
    jd_eq_ut = eras.nabonassar_to_jd(880, 3, 7, hour_from_noon=2.0, lon_deg=30.0)
    assert abs(jd_eq_ut - ephem.julday(132, 9, 25, 12.0, calendar="julian")) < 1e-9
    sun_132 = ptolemy.almagest_all_planets(jd_eq_ut)["Sun"]
    assert abs(core.signed_diff(sun_132.mean_lon_deg, ptolemy.sexagesimal(182, 10))) < 1.5 / 60.0
    assert abs(core.signed_diff(sun_132.true_lon_deg, 180.0)) < 1.0 / 60.0
    assert sun_132.eq_center_deg < 0.0  # kappa = 116;40° in (0, 180) => negative equation

    # A 0.5-day error shifts the Sun by ~0.5°, violating the 1' bound:
    sun_half_day = ptolemy.almagest_all_planets(jd_eq_ut + 0.5)["Sun"]
    assert abs(core.signed_diff(sun_half_day.true_lon_deg, 180.0)) > 0.45

    # (b) Toomer Appendix A Ex. 7 (Almagest III.8): Nab 548, Mechir 9/10, 1 1/3h after midnight
    #     t = 547 yr 158 d 13h 20m -> mean = 354;02°, eq = +2;14° (positive!), true = 356;16° (Psc 26;16°)
    jd_ex7 = eras.nabonassar_to_jd(548, 6, 9, hour_from_noon=13.0 + 1.0 / 3.0, lon_deg=30.0)
    sun_ex7 = ptolemy.almagest_all_planets(jd_ex7)["Sun"]
    assert abs(core.signed_diff(sun_ex7.mean_lon_deg, ptolemy.sexagesimal(354, 2, 21))) < 0.5 / 60.0
    assert sun_ex7.eq_center_deg > 2.2  # kappa = 288;32° in (180, 360) => positive equation
    assert abs(core.signed_diff(sun_ex7.true_lon_deg, ptolemy.sexagesimal(356, 16))) < 1.0 / 60.0


def test_almagest_worked_lunar_examples_book_v_xi_and_appendix_a():
    # (a) Toomer Appendix A Ex. 9 (Almagest V.9): Nab 466, Thoth 7/8, 2h after midnight Alexandria
    #     t = 465 yr 6 d 14h -> mean_lon=169;35°, mean_anom=209;03°, c3=-13;04°, eq=+2;04°, true=171;39°
    #     (Uncorrected Hipparchan rate yields 209;12°, failing this 1' assertion by 9'.)
    jd_ex9 = eras.nabonassar_to_jd(466, 1, 7, hour_from_noon=14.0, lon_deg=30.0)
    moon_ex9 = ptolemy.almagest_all_planets(jd_ex9)["Moon"]
    assert abs(core.signed_diff(moon_ex9.mean_lon_deg, ptolemy.sexagesimal(169, 35))) < 1.0 / 60.0
    assert abs(core.signed_diff(moon_ex9.mean_anom_deg, ptolemy.sexagesimal(209, 3))) < 1.0 / 60.0
    assert moon_ex9.eq_center_deg < -13.0  # 2*eta = 250;48° in (180, 360) => negative c3
    assert abs(moon_ex9.eq_center_deg - (-ptolemy.sexagesimal(13, 4, 49))) < 1.0 / 60.0
    assert abs(core.signed_diff(moon_ex9.true_lon_deg, ptolemy.sexagesimal(171, 39))) < 2.0 / 60.0

    # (b) Almagest XI.6 (Toomer p. 538 n.33): Antoninus 2 (Nab 886), Mechir 6/7, 8 p.m. Alex
    #     = AD 138 Dec 22, 18:00 UT -> mean_lon=308;58°, mean_anom=174;20°, true_lon=309;35°
    #     (Uncorrected rate drifts +17.6' to 174;38°!)
    jd_xi6 = eras.nabonassar_to_jd(886, 6, 6, hour_from_noon=8.0, lon_deg=30.0)
    assert abs(jd_xi6 - ephem.julday(138, 12, 22, 18.0, calendar="julian")) < 1e-9
    moon_xi6 = ptolemy.almagest_all_planets(jd_xi6)["Moon"]
    assert abs(core.signed_diff(moon_xi6.mean_lon_deg, ptolemy.sexagesimal(308, 58))) < 1.0 / 60.0
    assert abs(core.signed_diff(moon_xi6.mean_anom_deg, ptolemy.sexagesimal(174, 20))) < 0.5 / 60.0
    assert abs(core.signed_diff(moon_xi6.true_lon_deg, ptolemy.sexagesimal(309, 35))) < 1.0 / 60.0

    # (c) Almagest V.5 Obs 2 / V.6: Hipparchus -126 Jul 7, 4h after noon (620 yr 286 d 4h)
    #     2*eta ≈ 90;30° => positive prosneusis c3 ≈ +12;01°, eq_anom ≈ +1;26°
    t_v6 = 620.0 * 365.0 + 286.0 + 4.0 / 24.0
    moon_v6 = ptolemy.almagest_moon(t_v6)
    assert moon_v6.eq_center_deg > 11.9 and moon_v6.eq_center_deg < 12.2
    assert abs(moon_v6.eq_anomaly_deg - ptolemy.sexagesimal(1, 26)) < 3.0 / 60.0


def test_almagest_worked_planetary_examples_books_ix_x_xi():
    # (a) Mars — Almagest X.8 & Appendix A Ex. 14: Nab 886, Epiphi 15/16, 9 p.m. Alex
    #     = AD 139 May 30, 19:00 UT -> mean_lon=252;40°, mean_anom=172;46°, eq_c=-8;22°, eq_a=-2;43°, true=241;35°
    jd_mars = eras.nabonassar_to_jd(886, 11, 15, hour_from_noon=9.0, lon_deg=30.0)
    assert abs(jd_mars - ephem.julday(139, 5, 30, 19.0, calendar="julian")) < 1e-9
    mars = ptolemy.almagest_all_planets(jd_mars)["Mars"]
    assert abs(core.signed_diff(mars.mean_lon_deg, ptolemy.sexagesimal(252, 40))) < 1.0 / 60.0
    assert abs(core.signed_diff(mars.mean_anom_deg, ptolemy.sexagesimal(172, 46))) < 1.0 / 60.0
    assert abs(mars.eq_center_deg - (-ptolemy.sexagesimal(8, 22))) < 1.0 / 60.0
    assert abs(mars.eq_anomaly_deg - (-ptolemy.sexagesimal(2, 43))) < 1.0 / 60.0
    assert abs(core.signed_diff(mars.true_lon_deg, ptolemy.sexagesimal(241, 35))) < 1.0 / 60.0

    # (b) Saturn — Almagest XI.5 3rd opposition: Hadrian 20 (Nab 883), Mesore 24, noon Alex
    #     = AD 136 Jul 8, 10:00 UT -> mean_lon=289;30°, mean_anom=174;44°, true=284;14°
    jd_sat = eras.nabonassar_to_jd(883, 12, 24, hour_from_noon=0.0, lon_deg=30.0)
    assert abs(jd_sat - ephem.julday(136, 7, 8, 10.0, calendar="julian")) < 1e-9
    sat = ptolemy.almagest_all_planets(jd_sat)["Saturn"]
    assert abs(core.signed_diff(sat.mean_lon_deg, ptolemy.sexagesimal(289, 30))) < 1.0 / 60.0
    assert abs(core.signed_diff(sat.mean_anom_deg, ptolemy.sexagesimal(174, 44))) < 1.0 / 60.0
    assert abs(core.signed_diff(sat.true_lon_deg, ptolemy.sexagesimal(284, 14))) < 1.0 / 60.0

    # (c) Jupiter — Almagest XI.3 ancient observation: Nab 507, Epiphi 17/18, dawn (-240 Sep 4)
    t_jup = 506.0 * 365.0 + 316.75
    jup = ptolemy.almagest_planet("Jupiter", t_jup)
    assert abs(core.signed_diff(jup.mean_lon_deg, ptolemy.sexagesimal(82, 54))) < 1.0 / 60.0
    assert abs(core.signed_diff(jup.mean_anom_deg, ptolemy.sexagesimal(77, 2))) < 1.0 / 60.0
    assert abs(core.signed_diff(jup.true_lon_deg, ptolemy.sexagesimal(97, 33))) < 3.0 / 60.0

    # (d) Venus — Almagest X.4 Timocharis observation: Nab 476, Mesore 17/18, dawn (-271 Oct 12)
    t_ven = 475.0 * 365.0 + 346.75
    ven = ptolemy.almagest_planet("Venus", t_ven)
    assert abs(core.signed_diff(ven.mean_anom_deg, ptolemy.sexagesimal(252, 7))) < 2.0 / 60.0
    assert abs(core.signed_diff(ven.true_lon_deg, ptolemy.sexagesimal(154, 10))) < 3.0 / 60.0

    # (e) Mercury — Almagest IX.10 ancient observation: Nab 484, Thoth 18/19, dawn (-264 Nov 15)
    t_mer = 483.0 * 365.0 + 17.75
    mer = ptolemy.almagest_planet("Mercury", t_mer)
    assert abs(core.signed_diff(mer.mean_anom_deg, ptolemy.sexagesimal(212, 34))) < 1.0 / 60.0
    assert abs(core.signed_diff(mer.true_lon_deg, ptolemy.sexagesimal(213, 20))) < 2.0 / 60.0


def test_almagest_mercury_crank_geometry_and_xi11_symmetry():
    # Verify Mercury's rotating crank deferent reproduces Almagest IX.9 & XI.11:
    # Equation of center at k_bar = 90° is -3;01°, at k_bar = 270° is +3;01°, and max epicycle
    # equation at k_bar = 120° (least distance DZ = 55;34) is 23;53° (half of 47;46°).
    p = ptolemy.PLANET_PARAMS["Mercury"]
    rate_k = p["rate_lon"] - ptolemy.PTOLEMY_PRECESSION_DEG_PER_DAY
    k0 = core.norm360(p["lon0"] - p["apogee0"])
    t_90 = core.norm360(90.0 - k0) / rate_k
    t_270 = core.norm360(270.0 - k0) / rate_k
    m90 = ptolemy.almagest_planet("Mercury", t_90)
    m270 = ptolemy.almagest_planet("Mercury", t_270)
    assert abs(m90.eq_center_deg - (-ptolemy.sexagesimal(3, 1))) < 0.2 / 60.0
    assert abs(m270.eq_center_deg - (+ptolemy.sexagesimal(3, 1))) < 0.2 / 60.0
    assert abs(m90.eq_center_deg + m270.eq_center_deg) < 1e-6

    # Almagest III.4 / Table III.6: max solar equation 2;23° at kappa = 92;23° and 267;37°
    k_sun0 = core.norm360(ptolemy.SUN_LON_0 - ptolemy.SUN_APOGEE)
    t_s92 = core.norm360(ptolemy.sexagesimal(92, 23) - k_sun0) / ptolemy.RATE_SUN_LON
    t_s267 = core.norm360(ptolemy.sexagesimal(267, 37) - k_sun0) / ptolemy.RATE_SUN_LON
    s92 = ptolemy.almagest_sun(t_s92)
    s267 = ptolemy.almagest_sun(t_s267)
    assert abs(s92.eq_center_deg - (-ptolemy.sexagesimal(2, 23))) < 0.5 / 60.0
    assert abs(s267.eq_center_deg - (+ptolemy.sexagesimal(2, 23))) < 0.5 / 60.0
    assert abs(s92.eq_center_deg + s267.eq_center_deg) < 1e-6


# ---------------------------------------------------------------------------
# 3. Quadrant continuity, 0°/360° wraparound & retrograde detection
# ---------------------------------------------------------------------------


def test_almagest_and_ephem_wraparound_and_retrograde_stations():
    # Sweep AD 140 across a full year (including 0°/360° vernal equinox crossing)
    jd_start = ephem.julday(140, 1, 1, 12.0, calendar="julian")
    for body, span, max_daily_step in (
        ("Sun", 366, 1.1),
        ("Moon", 60, 15.5),
        ("Mercury", 130, 2.3),
        ("Venus", 600, 1.3),
        ("Mars", 800, 0.85),
        ("Jupiter", 410, 0.26),
        ("Saturn", 390, 0.14),
    ):
        prev = ptolemy.almagest_all_planets(jd_start)[body].true_lon_deg
        alm_retro_days = 0
        swe_retro_days = 0
        for d in range(1, span + 1):
            cur = ptolemy.almagest_all_planets(jd_start + d)[body].true_lon_deg
            assert 0.0 <= cur < 360.0
            step = core.signed_diff(cur, prev)
            assert abs(step) < max_daily_step, f"{body} discontinuity {step}° on day {d}"
            if step < 0.0:
                alm_retro_days += 1
            if ephem.planet_state(jd_start + d, body, zodiac="tropical").retrograde:
                swe_retro_days += 1
            prev = cur
        if body in ("Sun", "Moon"):
            assert alm_retro_days == 0 and swe_retro_days == 0
        else:
            # Every planet must show realistic retrograde arcs in both engines
            assert alm_retro_days >= 15 and swe_retro_days >= 15
            assert abs(alm_retro_days - swe_retro_days) <= 5

    # Mean lunar node is always retrograde in Swiss Ephemeris
    assert ephem.planet_state(jd_start, "MeanNode", zodiac="tropical").retrograde is True

    # Invalid inputs raise ValueError
    with pytest.raises(ValueError):
        ptolemy.almagest_planet("Uranus", 0.0)
    with pytest.raises(ValueError):
        ptolemy.babylonian_sidereal_offset_deg(jd_start, norm="unknown_norm")


# ---------------------------------------------------------------------------
# 4. Historical chronological calendars & era round-trips (eras.py)
# ---------------------------------------------------------------------------


def test_eras_noon_vs_midnight_and_alexandria_offset_boundaries():
    # Standard JD noon = integer; midnight = .5
    assert eras.julian_to_jd(-746, 2, 26, 12.0) == pytest.approx(eras.JD_NABONASSAR_NOON, abs=1e-12)
    assert eras.julian_to_jd(-746, 2, 26, 10.0) == pytest.approx(ptolemy.JD_UT_NABONASSAR_EPOCH, abs=1e-12)
    assert eras.nabonassar_to_jd(1, 1, 1, 0.0, lon_deg=30.0) == pytest.approx(ptolemy.JD_UT_NABONASSAR_EPOCH, abs=1e-12)
    assert eras.philip_to_jd(1, 1, 1, 0.0) == pytest.approx(eras.JD_PHILIP_NOON, abs=1e-12)
    assert eras.nabonassar_to_jd(425, 1, 1, 0.0) == pytest.approx(eras.JD_PHILIP_NOON, abs=1e-12)

    # Midnight boundary flips civil Egyptian date precisely at +/-12h from noon (catches 0.5-day error)
    assert (eras.jd_to_nabonassar(eras.nabonassar_to_jd(1, 1, 1, -12.0)).year,
            eras.jd_to_nabonassar(eras.nabonassar_to_jd(1, 1, 1, -12.0)).month,
            eras.jd_to_nabonassar(eras.nabonassar_to_jd(1, 1, 1, -12.0)).day) == (1, 1, 1)
    before_mid = eras.jd_to_nabonassar(eras.nabonassar_to_jd(1, 1, 1, -12.001))
    assert (before_mid.year, before_mid.month, before_mid.day) == (0, 13, 5)
    after_mid = eras.jd_to_nabonassar(eras.nabonassar_to_jd(1, 1, 1, 12.0))
    assert (after_mid.year, after_mid.month, after_mid.day) == (1, 1, 2)


def test_eras_complete_roundtrip_inversions_bc_and_ad():
    # Nabonassar round-trip (pre-epoch year <= 0, epoch, epagomenal 5, Antoninus era, medieval)
    for y, m, d in [(0, 13, 5), (1, 1, 1), (1, 13, 5), (425, 1, 1), (886, 11, 15), (2250, 12, 30)]:
        for h in (-11.5, 0.0, 11.5):
            jd = eras.nabonassar_to_jd(y, m, d, hour_from_noon=h)
            got = eras.jd_to_nabonassar(jd)
            assert (got.year, got.month, got.day) == (y, m, d)

    # Philip Arrhidaeus round-trip
    for y, m, d in [(-10, 13, 5), (1, 1, 1), (197, 8, 11), (462, 9, 7)]:
        jd = eras.philip_to_jd(y, m, d, hour_from_noon=0.0)
        got = eras.jd_to_philip(jd)
        assert (got.year, got.month, got.day) == (y, m, d)

    # Yazdijird III round-trip (including pre-AD 632 negative years and midnight edge)
    for y, m, d in [(-61, 1, 1), (0, 13, 5), (1, 1, 1), (1, 13, 5), (309, 10, 15), (1394, 1, 1)]:
        jd = eras.yazdijird_to_jd(y, m, d, hour=0.0)
        got = eras.jd_to_yazdijird(jd)
        assert (got.year, got.month, got.day) == (y, m, d)
        # 1 minute before epoch midnight rolls back to Year 0 Epagomenal 5
        if (y, m, d) == (1, 1, 1):
            prev = eras.jd_to_yazdijird(jd - 1.0 / 1440.0)
            assert (prev.year, prev.month, prev.day) == (0, 13, 5)

    # Fixed Alexandrian / Diocletian round-trip across BC and AD leap cycles (6 epagomenal iff dioc % 4 == 3)
    for dioc in (-285, -284, -209, -208, -1, 0, 1, 2, 3, 4):
        is_leap = (dioc % 4) == 3
        test_dates = [(1, 1), (5, 28), (12, 30), (13, 5)] + ([(13, 6)] if is_leap else [])
        for m, d in test_dates:
            jd = eras.alexandrian_to_jd(dioc, m, d, hour=6.0)
            got = eras.jd_to_alexandrian(jd)
            assert (got.diocletian_year, got.month, got.day) == (dioc, m, d)
        if not is_leap:
            with pytest.raises(ValueError):
                eras.alexandrian_to_jd(dioc, 13, 6)

    # Invalid month/day raises ValueError
    with pytest.raises(ValueError):
        eras.nabonassar_to_jd(1, 13, 6)
    with pytest.raises(ValueError):
        eras.philip_to_jd(1, 14, 1)
    with pytest.raises(ValueError):
        eras.yazdijird_to_jd(1, 13, 6)


def test_bc_leap_years_and_swisseph_calendar_parity():
    # Verify eras.py matches pyswisseph to < 1e-9 across BC leap years, year 0 (1 BC), centuries & 1582
    bc_and_ad_years = [-4712, -748, -746, -400, -323, -100, -4, -1, 0, 1, 4, 76, 284, 632, 1582, 1900, 2000]
    for y in bc_and_ad_years:
        for m, d in [(1, 1), (2, 28), (3, 1), (12, 31)]:
            jd_j = eras.julian_to_jd(y, m, d, 6.0)
            assert abs(jd_j - swe.julday(y, m, d, 6.0, swe.JUL_CAL)) < 1e-9
            assert eras.jd_to_calendar(jd_j, "julian")[:3] == (y, m, d)

            jd_g = eras.gregorian_to_jd(y, m, d, 6.0)
            assert abs(jd_g - swe.julday(y, m, d, 6.0, swe.GREG_CAL)) < 1e-9
            assert eras.jd_to_calendar(jd_g, "gregorian")[:3] == (y, m, d)

        # Julian leap years: y % 4 == 0 (includes 1 BC = year 0, 5 BC = -4, 749 BC = -748)
        if y % 4 == 0:
            jd_leap = eras.julian_to_jd(y, 2, 29, 0.0)
            assert eras.jd_to_calendar(jd_leap, "julian")[:3] == (y, 2, 29)
            assert abs(eras.julian_to_jd(y, 3, 1, 0.0) - jd_leap - 1.0) < 1e-9

    # Year 0 / AD 1 boundary in summarize_eras: AD 1 Jan 1 Julian == 1 BC Dec 30 Gregorian
    s = eras.summarize_eras(eras.julian_to_jd(1, 1, 1, 0.0))
    assert s["julian"].startswith("AD 1-01-01")
    assert s["gregorian"] == "1 BC-12-30"

    # Unknown calendar string raises ValueError (no silent fallback)
    with pytest.raises(ValueError):
        eras.jd_to_calendar(2451545.0, calendar="jul")


# ---------------------------------------------------------------------------
# 5. ephem.py Gregorian cutover, formatting, BC dates & LAT solver
# ---------------------------------------------------------------------------


def test_ephem_1582_cutover_format_jd_and_validation():
    # Timezone shift crossing 1582-10-04 23:00 UT -> 1582-10-15 01:00 UT+02:00 must tag (Greg), not (Jul)
    jd_oct4_23 = ephem.julday(1582, 10, 4, 23.0, calendar="historical")
    assert ephem.format_jd(jd_oct4_23, calendar="historical", tz_hours=2.0) == "1582-10-15 01:00:00 UT+02:00 (Greg)"

    # Midnight rollover from 1582-10-04 23:59:59.64 UT -> 1582-10-15 00:00:00 UT must tag (Greg)
    jd_oct4_end = ephem.julday(1582, 10, 4, 23.9999, calendar="historical")
    assert ephem.format_jd(jd_oct4_end, calendar="historical", tz_hours=0.0) == "1582-10-15 00:00:00 UT (Greg)"

    # Reverse timezone crossing 1582-10-15 01:00 UT with tz=-2 -> 1582-10-04 23:00 (Jul)
    jd_oct15_01 = ephem.julday(1582, 10, 15, 1.0, calendar="historical")
    assert ephem.format_jd(jd_oct15_01, calendar="historical", tz_hours=-2.0) == "1582-10-04 23:00:00 UT-02:00 (Jul)"

    # Fractional timezone near full hour must round cleanly to +06:00, never +05:60
    assert "UT+06:00" in ephem.format_jd(2451545.0, calendar="historical", tz_hours=5.999)
    assert ":60" not in ephem.format_jd(2451545.0, calendar="historical", tz_hours=5.999)

    # Unknown calendar in revjul raises ValueError
    with pytest.raises(ValueError):
        ephem.revjul(2451545.0, calendar="bogus")


def test_ephem_bc_dates_solar_ingress_and_local_apparent_time():
    # BC solar ingresses converge to < 1e-6° and land on expected Julian dates
    for yr in (-746, -323, 0, 140, 1582, 2025):
        jd_ari = ephem.solar_ingress_jd(yr, 0.0, zodiac="tropical", calendar="historical")
        sun = ephem.planet_state(jd_ari, "Sun", zodiac="tropical")
        assert abs(core.signed_diff(sun.lon, 0.0)) < 1e-6
        ry, rm, _, _ = ephem.revjul(jd_ari, calendar="historical")
        assert (ry, rm) == (yr, 3)

    # Local Apparent Time solver satisfies LST == RA_sun + (LAT - 12)*15 across BC, 1582, and modern dates
    flag = ephem._ephe_flag() | swe.FLG_EQUATORIAL
    for yr, mo, dy, lat_h, lon_d in [
        (-746, 2, 26, 12.0, 29.92),
        (140, 3, 22, 13.0, 29.92),
        (1582, 10, 15, 0.0, -74.0),
        (2025, 6, 21, 23.5, 139.7),
    ]:
        jd_ut, armc, eps = ephem.jd_from_local_apparent_time(yr, mo, dy, lat_h, lon_d, calendar="historical")
        sun_ra = float(swe.calc_ut(jd_ut, swe.SUN, flag)[0][0])
        lst = core.norm360(swe.sidtime(jd_ut) * 15.0 + lon_d)
        expected_armc = core.norm360(sun_ra + (lat_h - 12.0) * 15.0)
        assert abs(core.signed_diff(lst, expected_armc)) < 1e-5
        assert abs(core.signed_diff(armc, expected_armc)) < 1e-5
        assert 23.3 < eps < 24.0
