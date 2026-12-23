"""Comprehensive tests for sidera.revolutions (Sidera v1.3.0).

Covers all four historical timing and forensic pillars:
1. Historical excess-of-revolution (fadl al-dawr / conversio anni / Sanskrit dhruvaka)
   tables across all 7 canons, exact sexagesimal 360° * (Y - 365) identities to < 0.01″,
   tabulated RAMC/MC/ASC advancement, Swiss Ephemeris exact solar returns (< 1e-6° Sun
   match, < 0.01 s time), and forensic tropical vs. sidereal canon classification.
2. Classical annual (discrete & continuous), monthly (30.4375 d vs. 28 d Ptolemy IV.10 vs.
   28.096 d), and daily (2.5 d, 2 1/3 d, 1°/day) profections with traditional domicile lords.
3. Persian / Arabic firdariyya 75-year cycle: diurnal, nocturnal deferred nodes (Abu Ma'shar /
   Alcabitius), and nocturnal embedded nodes (Bonatti), with exact P/7 planetary sub-periods
   and standalone nodal periods.
4. Hellenistic Vettius Valens 129-month decennials (19+25+20+8+15+12+30 = 129m), zodiacal
   ordering from Sun / Moon / ASC, exact (m_i * m_j) / 129 conservation across 360-day
   Egyptian and 365.25-day Julian calendars, and Valens Additamenta Saturn benchmark.
"""

from __future__ import annotations

import json
import math
from fractions import Fraction

import pytest

import sidera.revolutions as rev
from sidera.core import SIGNS, asc_from_ramc, mc_from_ramc, norm360, signed_diff
from sidera.ephem import SEVEN_CLASSICAL, julday, planet_state
from sidera.houses import HouseSystem


# ---------------------------------------------------------------------------
# 0. Module exports & strict RFC 8259 JSON serialization
# ---------------------------------------------------------------------------


def test_module_all_exports_complete_and_unique() -> None:
    assert len(rev.__all__) == len(set(rev.__all__))
    assert len(rev.__all__) >= 35
    for name in rev.__all__:
        assert hasattr(rev, name), f"Missing exported symbol: {name}"
        assert getattr(rev, name) is not None


def test_all_pillar_outputs_json_serializable() -> None:
    jd_natal = julday(1490, 5, 17, 9.5, calendar="julian")
    tab = rev.tabulated_revolution_ramc(38.63, 10, canon="alfonsine_1483", lat_deg=45.44)
    sr = rev.exact_solar_return(jd_natal, 10, 45.44, 12.33)
    clf = rev.classify_revolution_canon(38.63, tab.return_ramc_deg, 10)
    prof = rev.compute_profection("15°20′ Scorpio", 30.25, asc_deg="10°00′ Leo")
    fird = rev.compute_firdaria("nocturnal_embedded_nodes", 40.5, jd_natal=jd_natal)
    valens = rev.compute_valens_decennials(
        {
            "Sun": 45.0,
            "Moon": 348.0,
            "Mercury": 62.0,
            "Venus": 20.0,
            "Mars": 115.0,
            "Jupiter": 210.0,
            "Saturn": 280.0,
        },
        starter="Sun",
        year_basis="egyptian_360",
        age_years=15.0,
        jd_natal=jd_natal,
    )

    payload = {
        "canons": {k: c.to_dict() for k, c in rev.EXCESS_OF_REVOLUTION_CANONS.items()},
        "tabulated": tab.to_dict(),
        "solar_return": sr.to_dict(),
        "classification": clf.to_dict(),
        "profection": prof.to_dict(),
        "firdaria": fird.to_dict(),
        "valens": valens.to_dict(),
    }
    encoded = json.dumps(payload, allow_nan=False)
    decoded = json.loads(encoded)
    assert len(decoded["canons"]) == 7
    assert decoded["classification"]["best_canon"] == "alfonsine_1483"
    assert len(decoded["firdaria"]["periods"]) == 9
    assert len(decoded["valens"]["periods"]) == 7


# ---------------------------------------------------------------------------
# 1. Excess of Revolution Canons — exact sexagesimal 360° * (Y - 365) identities
# ---------------------------------------------------------------------------


def test_exact_seven_canon_keys_present() -> None:
    expected = {
        "ptolemy_almagest",
        "julian_quarter",
        "al_battani",
        "alfonsine_1483",
        "prutenic_mean",
        "persian_shah_sindhind",
        "suryasiddhanta_tajika",
    }
    assert set(rev.EXCESS_OF_REVOLUTION_CANONS.keys()) == expected
    assert len(rev.CANON_KEYS) == 7


@pytest.mark.parametrize("canon_key", rev.CANON_KEYS)
def test_excess_of_revolution_identity_exact_for_all_canons(canon_key: str) -> None:
    canon = rev.get_revolution_canon(canon_key)
    # Exact rational identity: excess == 360 * (Y - 365)
    assert canon.excess_exact_deg == (canon.year_length_exact - 365) * 360
    # Floating-point identity well below 0.01 arcsec (within float64 ULP at ~365 d)
    diff_arcsec = abs(canon.excess_deg - 360.0 * (canon.year_length_days - 365.0)) * 3600.0
    assert diff_arcsec < 1e-6
    # Verify sexagesimal tuple reconstruction matches year_length_exact identically
    reconstructed = Fraction(0)
    for place, digit in enumerate(canon.year_length_sexagesimal):
        reconstructed += Fraction(digit, 60 ** place)
    assert reconstructed == canon.year_length_exact


def test_ptolemy_almagest_exact_88d48m00s() -> None:
    c = rev.get_revolution_canon("ptolemy_almagest")
    assert c.tradition == "tropical"
    assert c.year_length_exact == Fraction(365) + Fraction(1, 4) - Fraction(1, 300)
    assert c.excess_exact_deg == Fraction(88) + Fraction(48, 60)
    assert abs(c.excess_deg - 88.8) < 1e-12
    assert c.excess_dms == "88°48′00.00″"
    assert c.year_hms == "365d 05h 55m 12.00s"


def test_julian_quarter_exact_90d00m00s() -> None:
    c = rev.get_revolution_canon("julian_quarter")
    assert c.tradition == "julian"
    assert c.year_length_exact == Fraction(1461, 4)
    assert c.excess_exact_deg == Fraction(90, 1)
    assert c.excess_dms == "90°00′00.00″"
    assert c.year_hms == "365d 06h 00m 00.00s"


def test_al_battani_exact_86d36m00s() -> None:
    c = rev.get_revolution_canon("al_battani")
    assert c.tradition == "tropical"
    assert c.year_length_sexagesimal == (365, 14, 26)
    assert c.excess_exact_deg == Fraction(86) + Fraction(36, 60)
    assert abs(c.excess_deg - 86.6) < 1e-12
    assert c.excess_dms == "86°36′00.00″"
    assert c.year_hms == "365d 05h 46m 24.00s"


def test_alfonsine_1483_exact_87d18m59_70s() -> None:
    c = rev.get_revolution_canon("alfonsine_1483")
    assert c.tradition == "tropical"
    assert c.year_length_sexagesimal == (365, 14, 33, 9, 57)
    # 0;14,33,9,57 * 360° = 87° 18' 59.70"
    expected_exact = Fraction(87) + Fraction(18, 60) + Fraction(597, 36000)
    assert c.excess_exact_deg == expected_exact
    assert c.excess_dms == "87°18′59.70″"
    # Verify alignment with Ratdolt 1483 fol. d5r daily rate 0;59,8,19,37,19,13,56 to < 0.01"
    rate_d5r = (
        Fraction(59, 60)
        + Fraction(8, 60**2)
        + Fraction(19, 60**3)
        + Fraction(37, 60**4)
        + Fraction(19, 60**5)
        + Fraction(13, 60**6)
        + Fraction(56, 60**7)
    )
    excess_from_rate = (Fraction(360) / rate_d5r - 365) * 360
    assert abs(float(c.excess_exact_deg - excess_from_rate)) * 3600.0 < 0.01


def test_prutenic_mean_exact_87d18m56_50s() -> None:
    c = rev.get_revolution_canon("prutenic_mean")
    assert c.tradition == "tropical"
    assert c.year_length_sexagesimal == (365, 14, 33, 9, 25)
    expected_exact = Fraction(87) + Fraction(18, 60) + Fraction(565, 36000)
    assert c.excess_exact_deg == expected_exact
    assert c.excess_dms == "87°18′56.50″"
    # Within 3.5"/yr of Alfonsine 1483 mean tropical year
    alf = rev.get_revolution_canon("alfonsine_1483")
    assert 3.0 < abs(alf.excess_deg - c.excess_deg) * 3600.0 < 3.5


def test_persian_shah_sindhind_exact_93d02m15s() -> None:
    c = rev.get_revolution_canon("persian_shah_sindhind")
    assert c.tradition == "sidereal"
    assert c.year_length_exact == Fraction(1577916450, 4320000)
    assert c.year_length_days == pytest.approx(365.2584375, abs=1e-12)
    assert c.excess_exact_deg == Fraction(93) + Fraction(2, 60) + Fraction(15, 3600)
    assert c.excess_dms == "93°02′15.00″"
    assert c.year_hms == "365d 06h 12m 09.00s"


def test_suryasiddhanta_tajika_exact_93d09m00s() -> None:
    c = rev.get_revolution_canon("suryasiddhanta_tajika")
    assert c.tradition == "sidereal"
    assert c.year_length_sexagesimal == (365, 15, 31, 30)
    assert c.year_length_days == pytest.approx(365.25875, abs=1e-12)
    assert c.excess_exact_deg == Fraction(93) + Fraction(9, 60)
    assert c.excess_dms == "93°09′00.00″"
    assert c.ghatis_palas_vipalas == "15g 31p 30v"
    assert c.year_hms == "365d 06h 12m 36.00s"


def test_ten_year_tropical_vs_sidereal_two_sign_gulf() -> None:
    # After 10 years, Battani/Alfonsine vs Persian/Tajika diverge by ~58°–65.5° (~two full zodiac signs!)
    alf10 = rev.tabulated_revolution_ramc(100.0, 10, canon="alfonsine_1483")
    bat10 = rev.tabulated_revolution_ramc(100.0, 10, canon="al_battani")
    taj10 = rev.tabulated_revolution_ramc(100.0, 10, canon="suryasiddhanta_tajika")
    assert abs(signed_diff(taj10.return_ramc_deg, alf10.return_ramc_deg)) == pytest.approx(58.334167, abs=1e-4)
    assert abs(signed_diff(taj10.return_ramc_deg, bat10.return_ramc_deg)) == pytest.approx(65.5, abs=1e-6)


def test_tabulated_revolution_ramc_zero_years_and_houses() -> None:
    r0 = rev.tabulated_revolution_ramc(123.45, 0, canon="alfonsine_1483", lat_deg=41.9)
    assert r0.return_ramc_deg == pytest.approx(123.45, abs=1e-12)
    assert r0.total_excess_deg == 0.0
    assert r0.houses is not None
    assert r0.asc_deg == pytest.approx(asc_from_ramc(123.45, 41.9, 23.5), abs=1e-9)
    assert r0.mc_deg == pytest.approx(mc_from_ramc(123.45, 23.5), abs=1e-9)


def test_tabulated_revolution_julian_4yr_exact_periodicity() -> None:
    r4 = rev.tabulated_revolution_ramc(72.5, 4, canon="julian_quarter")
    assert r4.total_excess_deg == pytest.approx(360.0, abs=1e-12)
    assert r4.return_ramc_deg == pytest.approx(72.5, abs=1e-12)


def test_tabulated_revolution_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError):
        rev.tabulated_revolution_ramc(100.0, -1)
    with pytest.raises(ValueError):
        rev.tabulated_revolution_ramc(100.0, 5, canon="nonexistent_canon")
    with pytest.raises(ValueError):
        rev.tabulated_revolution_ramc(float("nan"), 5)


# ---------------------------------------------------------------------------
# 2. Forensic Revolution Classifier (Alfonsine vs. Battani vs. Sindhind / Tajika)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("true_canon", rev.CANON_KEYS)
def test_classifier_identifies_every_canon_at_age_17(true_canon: str) -> None:
    natal_ramc = 215.4
    tab = rev.tabulated_revolution_ramc(natal_ramc, 17, canon=true_canon)
    report = rev.classify_revolution_canon(natal_ramc, tab.return_ramc_deg, 17)
    assert report.best_canon == true_canon
    assert report.best_abs_residual_deg < 1e-9
    assert report.best_tradition == rev.EXCESS_OF_REVOLUTION_CANONS[true_canon].tradition
    assert not report.ambiguous_aliasing


def test_classifier_separates_alfonsine_from_tajika_with_manuscript_noise() -> None:
    natal_ramc = 45.0
    # Manuscript computed with Alfonsine 1483 at age 12 with +0.35° rounding slip
    alf = rev.tabulated_revolution_ramc(natal_ramc, 12, canon="alfonsine_1483")
    rep_alf = rev.classify_revolution_canon(natal_ramc, norm360(alf.return_ramc_deg + 0.35), 12)
    assert rep_alf.best_tradition == "tropical"
    assert rep_alf.best_canon in ("alfonsine_1483", "prutenic_mean")
    assert rep_alf.best_abs_residual_deg == pytest.approx(0.35, abs=0.02)
    # Closest sidereal canon is ~70° away!
    assert rep_alf.separation_to_other_tradition_deg > 15.0

    # Manuscript computed with Tajika 93°09' at age 12 with -0.25° rounding slip
    taj = rev.tabulated_revolution_ramc(natal_ramc, 12, canon="suryasiddhanta_tajika")
    rep_taj = rev.classify_revolution_canon(natal_ramc, norm360(taj.return_ramc_deg - 0.25), 12)
    assert rep_taj.best_tradition == "sidereal"
    assert rep_taj.best_canon == "suryasiddhanta_tajika"
    assert rep_taj.best_abs_residual_deg == pytest.approx(0.25, abs=1e-6)
    assert rep_taj.separation_to_other_tradition_deg > 30.0


def test_classifier_flags_modulo_360_aliasing_near_age_62() -> None:
    # 93.15 - 87.316583 = 5.8334°/yr -> 62 * 5.8334 = 361.67° (within 1.7° mod 360!)
    natal_ramc = 10.0
    alf62 = rev.tabulated_revolution_ramc(natal_ramc, 62, canon="alfonsine_1483")
    rep = rev.classify_revolution_canon(natal_ramc, alf62.return_ramc_deg, 62)
    assert rep.best_canon == "alfonsine_1483"
    assert rep.ambiguous_aliasing is True


def test_classify_revolution_from_angles_mc_and_asc_agree() -> None:
    natal_ramc = 142.0
    lat = 33.31  # Baghdad
    eps = 23.5833
    tab = rev.tabulated_revolution_ramc(
        natal_ramc, 15, canon="persian_shah_sindhind", lat_deg=lat, obliquity_deg=eps
    )
    natal_mc = mc_from_ramc(natal_ramc, eps)
    natal_asc = asc_from_ramc(natal_ramc, lat, eps)

    rep_mc = rev.classify_revolution_from_angles(
        years_elapsed=15, natal_mc_deg=natal_mc, return_mc_deg=tab.mc_deg, obliquity_deg=eps
    )
    rep_asc = rev.classify_revolution_from_angles(
        years_elapsed=15,
        natal_asc_deg=natal_asc,
        return_asc_deg=tab.asc_deg,
        lat_deg=lat,
        obliquity_deg=eps,
    )
    assert rep_mc.best_canon == "persian_shah_sindhind"
    assert rep_asc.best_canon == "persian_shah_sindhind"
    assert rep_mc.best_abs_residual_deg < 1e-6
    assert rep_asc.best_abs_residual_deg < 1e-6


def test_classifier_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError):
        rev.classify_revolution_canon(10.0, 97.0, 0)
    with pytest.raises(ValueError):
        rev.classify_revolution_canon(10.0, 97.0, 5, canons=[])
    with pytest.raises(ValueError):
        rev.classify_revolution_from_angles(years_elapsed=5)


# ---------------------------------------------------------------------------
# 3. Exact Swiss Ephemeris Solar Return Root-Finding (< 1e-6° Sun, < 0.01 s)
# ---------------------------------------------------------------------------


def test_exact_solar_return_tropical_sub_microdegree_match() -> None:
    # Venice nativity: 1501-09-24 18:40 UT (Julian)
    jd_natal = julday(1501, 9, 24, 18.0 + 40.0 / 60.0, calendar="julian")
    sr = rev.exact_solar_return(jd_natal, 25, 45.44, 12.33, house_system=HouseSystem.REGIOMONTANUS)

    assert sr.frame == "tropical"
    assert abs(sr.sun_residual_deg) < 1e-8
    # Independent direct planet_state check (< 1e-6° as required!)
    sun0 = planet_state(jd_natal, "Sun", zodiac="tropical")
    sun1 = planet_state(sr.jd_return, "Sun", zodiac="tropical")
    assert abs(signed_diff(sun1.lon, sun0.lon)) < 1e-6
    # Time accuracy check: |residual| / speed * 86400 < 0.01 seconds
    time_err_sec = abs(sr.sun_residual_deg) / sun1.speed * 86400.0
    assert time_err_sec < 0.01
    # Tropical mean year ~365.242 d & effective excess ~87.2°/yr
    assert 365.23 < sr.mean_year_days < 365.255
    assert 86.5 < sr.effective_excess_per_year_deg < 88.0
    assert len(sr.houses.cusps) == 12
    assert set(SEVEN_CLASSICAL).issubset(sr.planets_lon_deg.keys())


def test_exact_solar_return_sidereal_shifts_ramc_by_precession() -> None:
    jd_natal = julday(1600, 3, 21, 6.0, calendar="gregorian")
    sr_trop = rev.exact_solar_return(jd_natal, 10, 44.5, 11.34, sidereal_ayanamsa_rate=0.0)
    sr_sid = rev.exact_solar_return(
        jd_natal, 10, 44.5, 11.34, sidereal_ayanamsa_rate=rev.IAU_PRECESSION_DEG_PER_YEAR
    )

    assert sr_sid.frame == "sidereal"
    assert abs(sr_sid.sun_residual_deg) < 1e-8
    expected_sun = norm360(sr_trop.natal_sun_lon_deg + 10.0 * rev.IAU_PRECESSION_DEG_PER_YEAR)
    assert abs(signed_diff(sr_sid.return_sun_lon_deg, expected_sun)) < 1e-6
    # Sidereal return occurs ~0.14 days (~3.4h) later after 10 years -> RAMC ~51° higher!
    dt_days = sr_sid.jd_return - sr_trop.jd_return
    assert 0.13 < dt_days < 0.155
    dramc = signed_diff(sr_sid.return_ramc_deg, sr_trop.return_ramc_deg)
    assert 48.0 < dramc < 55.0
    assert sr_sid.effective_excess_per_year_deg > sr_trop.effective_excess_per_year_deg + 4.5


def test_exact_solar_return_zero_years_returns_natal_instant() -> None:
    jd_natal = julday(1564, 2, 15, 15.0, calendar="julian")
    sr0 = rev.exact_solar_return(jd_natal, 0, 43.72, 10.40)
    assert sr0.jd_return == jd_natal
    assert sr0.elapsed_days == 0.0
    assert sr0.sun_residual_deg == 0.0
    assert sr0.delta_ramc_deg == 0.0


def test_exact_solar_return_matches_tropical_classifier_over_30_years() -> None:
    jd_natal = julday(1520, 6, 10, 12.0, calendar="julian")
    sr30 = rev.exact_solar_return(jd_natal, 30, 45.44, 12.33)
    rep = rev.classify_revolution_canon(sr30.natal_ramc_deg, sr30.return_ramc_deg, 30)
    assert rep.best_tradition == "tropical"


def test_exact_solar_return_invalid_inputs_raise() -> None:
    jd = julday(1600, 1, 1, 12.0, calendar="gregorian")
    with pytest.raises(ValueError):
        rev.exact_solar_return(jd, -2, 45.0, 12.0)
    with pytest.raises(ValueError):
        rev.exact_solar_return(jd, 5, 95.0, 12.0)
    with pytest.raises(ValueError):
        rev.exact_solar_return(jd, 5, 45.0, 200.0)


# ---------------------------------------------------------------------------
# 4. Classical Annual, Monthly & Daily Profections
# ---------------------------------------------------------------------------


def test_annual_profection_12_year_cycle_and_traditional_domiciles() -> None:
    # Ascendant in Aries (12° Aries): verify full 12-year cycle including Scorpio->Mars & Aquarius->Saturn
    expected_lords = [
        ("Aries", 1, "Mars"),
        ("Taurus", 2, "Venus"),
        ("Gemini", 3, "Mercury"),
        ("Cancer", 4, "Moon"),
        ("Leo", 5, "Sun"),
        ("Virgo", 6, "Mercury"),
        ("Libra", 7, "Venus"),
        ("Scorpio", 8, "Mars"),
        ("Sagittarius", 9, "Jupiter"),
        ("Capricorn", 10, "Saturn"),
        ("Aquarius", 11, "Saturn"),
        ("Pisces", 12, "Jupiter"),
    ]
    for age, (sign, house, lord) in enumerate(expected_lords):
        p = rev.compute_profection(12.0, float(age))
        assert p.sign == sign
        assert p.house == house
        assert p.lord == lord
        assert p.annual.lon_deg == pytest.approx(age * 30.0 + 12.0, abs=1e-9)
        assert p.annual_continuous.lon_deg == pytest.approx(age * 30.0 + 12.0, abs=1e-9)

    # Age 12 returns to Aries (House 1)
    p12 = rev.compute_profection(12.0, 12.0)
    assert p12.sign == "Aries"
    assert p12.house == 1
    assert p12.lord == "Mars"


def test_profection_continuous_vs_discrete_halfway_through_year() -> None:
    # Natal 20° Aries; at age 0.5, discrete stays Aries (20° Ari) while continuous moves +15° to 5° Taurus!
    p = rev.compute_profection(20.0, 0.5)
    assert p.annual.sign == "Aries"
    assert p.annual.lord == "Mars"
    assert p.annual_continuous.lon_deg == pytest.approx(35.0, abs=1e-9)
    assert p.annual_continuous.sign == "Taurus"
    assert p.annual_continuous.lord == "Venus"


def test_profection_non_ascendant_point_uses_asc_for_house() -> None:
    # ASC in Leo (130°), profecting Sun in Scorpio (225°) at age 3 -> Aquarius (House 7 from Leo, Saturn)
    p = rev.compute_profection(225.0, 3.0, asc_deg=130.0)
    assert p.natal_sign == "Scorpio"
    assert p.natal_lord == "Mars"
    assert p.annual.sign == "Aquarius"
    assert p.annual.lord == "Saturn"
    assert p.annual.house == 7


def test_profection_monthly_12_vs_ptolemy_28d_variants() -> None:
    # At 340 days into year 0 (Aries ASC):
    # - 30.4375 d/sign (12/yr): floor(340 / 30.4375) = 11 -> Pisces (House 12)
    # - 28 d/sign (13/yr Ptolemy IV.10): floor(340 / 28) = 12 -> Aries (returns to House 1 for 13th month!)
    age = 340.0 / 365.25
    p12 = rev.compute_profection(5.0, age, monthly_scheme="30.4375d")
    p13 = rev.compute_profection(5.0, age, monthly_scheme="28d")
    assert p12.monthly.step_index == 11
    assert p12.monthly.sign == "Pisces"
    assert p12.monthly.lord == "Jupiter"
    assert p13.monthly.step_index == 12
    assert p13.monthly.sign == "Aries"
    assert p13.monthly.lord == "Mars"


def test_profection_daily_2_5d_vs_1deg_per_day() -> None:
    # 10 days into year 0 from 5° Aries:
    # - 2.5 d/sign: floor(10 / 2.5) = 4 signs from Aries -> Leo (Sun)
    # - 1°/day: 5° Aries + 10° = 15° Aries -> Aries (Mars)
    age = 10.0 / 365.25
    p_step = rev.compute_profection(5.0, age, daily_scheme="2.5d")
    p_deg = rev.compute_profection(5.0, age, daily_scheme="1deg_per_day")
    assert p_step.daily.step_index == 4
    assert p_step.daily.sign == "Leo"
    assert p_step.daily.lord == "Sun"
    assert p_deg.daily.lon_deg == pytest.approx(15.0, abs=1e-6)
    assert p_deg.daily.sign == "Aries"
    assert p_deg.daily.lord == "Mars"

    # At 45 days into year 0 from 5° Aries under 1°/day -> 50° = 20° Taurus (Venus)
    p_deg45 = rev.compute_profection(5.0, 45.0 / 365.25, daily_scheme="1deg_per_day")
    assert p_deg45.daily.lon_deg == pytest.approx(50.0, abs=1e-6)
    assert p_deg45.daily.sign == "Taurus"
    assert p_deg45.daily.lord == "Venus"


def test_profection_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError):
        rev.compute_profection(0.0, -0.5)
    with pytest.raises(ValueError):
        rev.compute_profection(0.0, 1.0, monthly_scheme="invalid")
    with pytest.raises(ValueError):
        rev.compute_profection(0.0, 1.0, daily_scheme="invalid")


# ---------------------------------------------------------------------------
# 5. Persian / Arabic Firdariyya (75-Year Cycle & Nocturnal Variants)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "scheme", ("diurnal", "nocturnal_deferred_nodes", "nocturnal_embedded_nodes")
)
def test_firdaria_all_three_schemes_sum_to_75_years_with_exact_subperiods(scheme: str) -> None:
    sched = rev.compute_firdaria(scheme)
    assert sched.cycle_years == 75
    assert len(sched.periods) == 9
    assert sum(p.duration_years for p in sched.periods) == 75
    assert sched.periods[0].start_year == 0
    assert sched.periods[-1].end_year == 75

    cursor = 0
    for mp in sched.periods:
        assert mp.start_year == cursor
        assert mp.end_year == cursor + mp.duration_years
        cursor = mp.end_year
        if mp.is_node:
            assert mp.lord in ("NorthNode", "SouthNode")
            assert mp.sub_periods == ()
        else:
            assert len(mp.sub_periods) == 7
            expected_sub_dur = Fraction(mp.duration_years, 7)
            assert sum((sp.duration_years_exact for sp in mp.sub_periods), Fraction(0)) == Fraction(
                mp.duration_years
            )
            assert mp.sub_periods[0].sub_lord == mp.lord
            assert mp.sub_periods[0].start_year_exact == Fraction(mp.start_year)
            assert mp.sub_periods[-1].end_year_exact == Fraction(mp.end_year)
            for sp in mp.sub_periods:
                assert sp.duration_years_exact == expected_sub_dur
                assert sp.sub_lord not in ("NorthNode", "SouthNode")


def test_firdaria_diurnal_exact_sequence_and_chaldean_sublords() -> None:
    sched = rev.compute_firdaria("diurnal")
    assert [(p.lord, p.duration_years) for p in sched.periods] == [
        ("Sun", 10),
        ("Venus", 8),
        ("Mercury", 13),
        ("Moon", 9),
        ("Saturn", 11),
        ("Jupiter", 12),
        ("Mars", 7),
        ("NorthNode", 3),
        ("SouthNode", 2),
    ]
    # Check Jupiter's 12-year period (years 51..63): sub-lords rotate Chaldean from Jupiter
    jup = sched.periods[5]
    assert jup.lord == "Jupiter"
    assert (jup.start_year, jup.end_year) == (51, 63)
    assert [sp.sub_lord for sp in jup.sub_periods] == [
        "Jupiter",
        "Mars",
        "Sun",
        "Venus",
        "Mercury",
        "Moon",
        "Saturn",
    ]


def test_firdaria_nocturnal_deferred_vs_embedded_nodes_divergence() -> None:
    # Both share Moon(9), Saturn(11), Jupiter(12), Mars(7) for ages 0..39
    def_30 = rev.compute_firdaria("nocturnal_deferred_nodes", 30.0)
    emb_30 = rev.compute_firdaria("nocturnal_embedded_nodes", 30.0)
    assert def_30.active is not None and emb_30.active is not None
    assert def_30.active.major_lord == "Jupiter"
    assert emb_30.active.major_lord == "Jupiter"

    # At age 40.5:
    # - Deferred (Abu Ma'shar / Alcabitius): Sun major (years 39..49), Sun/Venus sub!
    # - Embedded (Bonatti / late Latin): NorthNode major (years 39..42), NO sub-lord!
    def_40 = rev.compute_firdaria("nocturnal_deferred_nodes", 40.5)
    emb_40 = rev.compute_firdaria("nocturnal_embedded_nodes", 40.5)
    assert def_40.active is not None and emb_40.active is not None
    assert def_40.active.major_lord == "Sun"
    assert def_40.active.sub_lord == "Venus"
    assert def_40.active.is_node_period is False

    assert emb_40.active.major_lord == "NorthNode"
    assert emb_40.active.sub_lord is None
    assert emb_40.active.is_node_period is True

    # At age 72.0:
    # - Deferred: NorthNode (years 70..73, sub_lord None)
    # - Embedded: Mercury (years 62..75)
    def_72 = rev.compute_firdaria("nocturnal_deferred_nodes", 72.0)
    emb_72 = rev.compute_firdaria("nocturnal_embedded_nodes", 72.0)
    assert def_72.active is not None and emb_72.active is not None
    assert def_72.active.major_lord == "NorthNode"
    assert def_72.active.sub_lord is None
    assert emb_72.active.major_lord == "Mercury"
    assert emb_72.active.sub_lord is not None


def test_firdaria_cycle_wrap_at_age_75_and_beyond() -> None:
    s75 = rev.compute_firdaria("diurnal", 75.0)
    s76 = rev.compute_firdaria("diurnal", 76.0)
    assert s75.active is not None and s76.active is not None
    assert s75.active.cycle_number == 2
    assert s75.active.major_lord == "Sun"
    assert s75.active.sub_lord == "Sun"
    assert s75.active.major_start_year == 75.0
    assert s75.active.major_end_year == 85.0
    assert s76.active.cycle_number == 2
    assert s76.active.major_lord == "Sun"


def test_firdaria_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError):
        rev.compute_firdaria("twilight")
    with pytest.raises(ValueError):
        rev.compute_firdaria("diurnal", -1.0)


# ---------------------------------------------------------------------------
# 6. Hellenistic Vettius Valens 129-Month Decennials
# ---------------------------------------------------------------------------


_SAMPLE_NATIVITY = {
    "Sun": 135.0,      # 15° Leo
    "Moon": 348.0,     # 18° Pisces
    "Mercury": 152.0,  # 2° Virgo
    "Venus": 100.0,    # 10° Cancer
    "Mars": 205.0,     # 25° Libra
    "Jupiter": 25.0,   # 25° Aries
    "Saturn": 310.0,   # 10° Aquarius
}


def test_valens_minor_years_sum_to_129_months() -> None:
    assert rev.VALENS_MINOR_YEARS_MONTHS == {
        "Sun": 19,
        "Moon": 25,
        "Mercury": 20,
        "Venus": 8,
        "Mars": 15,
        "Jupiter": 12,
        "Saturn": 30,
    }
    assert sum(rev.VALENS_MINOR_YEARS_MONTHS.values()) == 129
    assert rev.VALENS_DECENNIAL_MONTHS == 129
    assert rev.VALENS_FULL_CYCLE_MONTHS == 903


def test_valens_zodiacal_ordering_from_sun_moon_and_asc() -> None:
    # Starting from Sun (135°): Sun(135), Mercury(152), Mars(205), Saturn(310), Moon(348), Jupiter(25), Venus(100)
    s_sun = rev.compute_valens_decennials(_SAMPLE_NATIVITY, starter="Sun")
    assert s_sun.zodiacal_sequence == (
        "Sun",
        "Mercury",
        "Mars",
        "Saturn",
        "Moon",
        "Jupiter",
        "Venus",
    )

    # Starting from Moon (348°): Moon(348), Jupiter(25), Venus(100), Sun(135), Mercury(152), Mars(205), Saturn(310)
    s_moon = rev.compute_valens_decennials(_SAMPLE_NATIVITY, starter="Moon")
    assert s_moon.zodiacal_sequence == (
        "Moon",
        "Jupiter",
        "Venus",
        "Sun",
        "Mercury",
        "Mars",
        "Saturn",
    )

    # Starting from ASC (180° Libra): planet immediately following ASC is Mars (205°)
    s_asc = rev.compute_valens_decennials(_SAMPLE_NATIVITY, starter="ASC", asc_deg=180.0)
    assert s_asc.zodiacal_sequence == (
        "Mars",
        "Saturn",
        "Moon",
        "Jupiter",
        "Venus",
        "Sun",
        "Mercury",
    )


@pytest.mark.parametrize(
    ("basis", "expected_general_days"),
    [
        ("egyptian_360", 3870.0),
        ("julian_365_25", 3926.4375),
        ("egyptian_365", 3923.75),
    ],
)
def test_valens_exact_proportional_conservation_across_calendars(
    basis: str, expected_general_days: float
) -> None:
    sched = rev.compute_valens_decennials(_SAMPLE_NATIVITY, starter="Sun", year_basis=basis)
    assert sched.general_period_months == 129
    assert sched.general_period_days == pytest.approx(expected_general_days, abs=1e-9)
    assert sched.full_cycle_months == 903
    assert sched.full_cycle_days == pytest.approx(7.0 * expected_general_days, abs=1e-9)

    for gp in sched.periods:
        assert gp.duration_months == 129
        assert gp.duration_days == pytest.approx(expected_general_days, abs=1e-9)
        assert sum(sp.duration_months for sp in gp.sub_periods) == 129
        assert gp.sub_periods[0].sub_lord == gp.general_lord

        total_l3_months = Fraction(0)
        for sp in gp.sub_periods:
            m_i = rev.VALENS_MINOR_YEARS_MONTHS[sp.sub_lord]
            assert sp.duration_months == m_i
            assert sp.sub_sub_periods[0].sub_sub_lord == sp.sub_lord
            sub_sum = Fraction(0)
            for ssp in sp.sub_sub_periods:
                m_j = rev.VALENS_MINOR_YEARS_MONTHS[ssp.sub_sub_lord]
                assert ssp.duration_months_exact == Fraction(m_i * m_j, 129)
                sub_sum += ssp.duration_months_exact
            # Exact rational conservation at Level 3 -> Level 2
            assert sub_sum == Fraction(m_i)
            total_l3_months += sub_sum
        # Exact rational conservation across entire Level 1 general period
        assert total_l3_months == Fraction(129)


def test_valens_additamenta_saturn_30m_benchmark() -> None:
    # Vettius Valens Additamenta (359P): Saturn 30 months = 900 Egyptian days (30d/mo),
    # divided proportionally by 129: exact (30 * m_j / 129) * 30 days agrees within < 1d of
    # Valens's rounded 900/129 ≈ 7 multiplier (Sat 210, Jup 84, Mar 105, Sun 133, Ven 56, Mer 140, Moo 175).
    sched = rev.compute_valens_decennials(
        _SAMPLE_NATIVITY, starter="Saturn", year_basis="egyptian_360"
    )
    sat_gen = sched.periods[0]
    sat_sub = sat_gen.sub_periods[0]
    assert sat_gen.general_lord == "Saturn"
    assert sat_sub.sub_lord == "Saturn"
    assert sat_sub.duration_days == pytest.approx(900.0, abs=1e-9)

    valens_approx_days = {
        "Saturn": 210.0,
        "Jupiter": 84.0,
        "Mars": 105.0,
        "Sun": 133.0,
        "Venus": 56.0,
        "Mercury": 140.0,
        "Moon": 175.0,
    }
    for ssp in sat_sub.sub_sub_periods:
        exact_d = ssp.duration_days
        m_j = rev.VALENS_MINOR_YEARS_MONTHS[ssp.sub_sub_lord]
        assert ssp.duration_days_exact == Fraction(900 * m_j, 129)
        assert abs(exact_d - valens_approx_days[ssp.sub_sub_lord]) < 0.75


def test_valens_active_lookup_and_cycle_wrap() -> None:
    # At age_days = 0: Sun / Sun / Sun
    s0 = rev.compute_valens_decennials(
        _SAMPLE_NATIVITY, starter="Sun", year_basis="egyptian_360", age_days=0.0
    )
    assert s0.active is not None
    assert (s0.active.general_lord, s0.active.sub_lord, s0.active.sub_sub_lord) == (
        "Sun",
        "Sun",
        "Sun",
    )

    # At age_days = 3870.0 (exact start of 2nd general period): Mercury / Mercury / Mercury
    s1 = rev.compute_valens_decennials(
        _SAMPLE_NATIVITY, starter="Sun", year_basis="egyptian_360", age_days=3870.0
    )
    assert s1.active is not None
    assert (s1.active.general_lord, s1.active.sub_lord, s1.active.sub_sub_lord) == (
        "Mercury",
        "Mercury",
        "Mercury",
    )

    # Wrap past 903 months (7 * 3870 = 27090 days) into cycle 2
    s_wrap = rev.compute_valens_decennials(
        _SAMPLE_NATIVITY, starter="Sun", year_basis="egyptian_360", age_days=27090.0
    )
    assert s_wrap.active is not None
    assert s_wrap.active.cycle_number == 2
    assert s_wrap.active.general_lord == "Sun"


def test_valens_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError):
        rev.compute_valens_decennials({"Sun": 10.0, "Moon": 20.0})
    with pytest.raises(ValueError):
        rev.compute_valens_decennials(_SAMPLE_NATIVITY, starter="ASC")
    with pytest.raises(ValueError):
        rev.compute_valens_decennials(_SAMPLE_NATIVITY, year_basis="gregorian_400")
    with pytest.raises(ValueError):
        rev.compute_valens_decennials(_SAMPLE_NATIVITY, age_years=10.0, age_days=100.0)
    with pytest.raises(ValueError):
        rev.compute_valens_decennials(_SAMPLE_NATIVITY, age_years=-1.0)


def test_profection_ptolemy_2_1_3d_daily_and_28_096d_monthly_variants() -> None:
    # 13 equal months (365.25/13 = 28.096154 d) and Ptolemy 2 1/3 d daily step
    age = (28.096154 * 2 + 5.0) / 365.25
    p = rev.compute_profection(
        "10°00′ Aries",
        age,
        monthly_scheme="28.096d",
        daily_scheme="2.333d",
    )
    assert p.monthly_scheme == "28.096d"
    assert p.daily_scheme == "2.333d"
    assert p.monthly.step_index == 2
    assert p.monthly.sign == "Gemini"
    # 5.0 / (28/12 = 2.3333) -> floor(2.1428) = 2 signs past Gemini -> Leo (Sun)
    assert p.daily.step_index == 2
    assert p.daily.sign == "Leo"
    assert p.daily.lord == "Sun"


def test_firdaria_jd_natal_timestamps_contiguous_across_75_years() -> None:
    jd0 = julday(1501, 9, 24, 18.6667, calendar="julian")
    sched = rev.compute_firdaria("nocturnal", jd_natal=jd0, year_days=365.25)
    assert sched.scheme == "nocturnal_deferred_nodes"
    assert sched.periods[0].jd_start == pytest.approx(jd0, abs=1e-9)
    assert sched.periods[-1].jd_end == pytest.approx(jd0 + 75.0 * 365.25, abs=1e-6)
    for prev_p, next_p in zip(sched.periods, sched.periods[1:]):
        assert prev_p.jd_end == pytest.approx(next_p.jd_start, abs=1e-9)
    for mp in sched.periods:
        if not mp.is_node:
            assert mp.sub_periods[0].jd_start == pytest.approx(mp.jd_start, abs=1e-9)
            assert mp.sub_periods[-1].jd_end == pytest.approx(mp.jd_end, abs=1e-9)
            for sp0, sp1 in zip(mp.sub_periods, mp.sub_periods[1:]):
                assert sp0.jd_end == pytest.approx(sp1.jd_start, abs=1e-9)


def test_valens_age_years_matches_age_days_and_jd_timestamps() -> None:
    jd0 = julday(120, 4, 15, 6.0, calendar="julian")
    s_yr = rev.compute_valens_decennials(
        _SAMPLE_NATIVITY,
        starter="Moon",
        year_basis="julian_365_25",
        age_years=15.0,
        jd_natal=jd0,
    )
    s_day = rev.compute_valens_decennials(
        _SAMPLE_NATIVITY,
        starter="Moon",
        year_basis="julian_365_25",
        age_days=15.0 * 365.25,
        jd_natal=jd0,
    )
    assert s_yr.active == s_day.active
    assert s_yr.periods[0].jd_start == pytest.approx(jd0, abs=1e-9)
    assert s_yr.periods[0].jd_end == pytest.approx(jd0 + 3926.4375, abs=1e-6)
    assert s_yr.periods[-1].jd_end == pytest.approx(jd0 + 7.0 * 3926.4375, abs=1e-6)


@pytest.mark.parametrize(
    "hsys",
    (
        HouseSystem.WHOLE_SIGN,
        HouseSystem.ALCABITIUS,
        HouseSystem.REGIOMONTANUS,
        HouseSystem.PLACIDUS,
    ),
)
def test_exact_solar_return_supports_multiple_house_systems(hsys: HouseSystem) -> None:
    jd_natal = julday(1638, 9, 5, 11.2, calendar="gregorian")
    sr = rev.exact_solar_return(
        jd_natal, 20, 48.8566, 2.3522, house_system=hsys, calendar="gregorian"
    )
    assert sr.houses.system == hsys
    assert abs(sr.sun_residual_deg) < 1e-8
    assert sr.houses.asc_deg == pytest.approx(sr.asc_deg, abs=1e-9)
    assert sr.houses.mc_deg == pytest.approx(sr.mc_deg, abs=1e-9)

