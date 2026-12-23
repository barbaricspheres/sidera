"""Comprehensive tests for Sidera v1.1 Babylonian mathematical astronomy (sidera.babylonian).

Covers:
1. Exact Fraction-backed sexagesimal rational arithmetic, regular-number tests,
   and Ossendrijver (2014) Powers-of-9 reciprocal tables.
2. System A step-function engines (Solar Column B, Jupiter 2-zone, Saturn 2-zone,
   Mars 6-zone) with exact integral P = Pi/Z and zero drift over 1,000+ steps.
3. System B reflecting zigzag engines (Solar Col A, Lunar Col F, Lunar A Col F,
   Babylon daylight) and forensic noisy/damaged tablet parameter recovery.
4. Babylonian & Greco-Egyptian rising-time (anaphora) schemes (Babylon 3:2 A & B,
   Alexandria 7:5 A & B, Rome 5:3 A) + spherical trigonometric residual audit.
5. x12 vs. x13 dodekatemoria discriminator (0..30 deg ambiguity) & 31 canonical
   Babylonian Normal Stars + KUS/SU.SI cubit-finger conversions.
"""

from __future__ import annotations

import json
import math
from fractions import Fraction
from pathlib import Path

import pytest

import sidera.babylonian as bab
from sidera.babylonian import (
    BABYLONIAN_NORMAL_STARS,
    BABYLONIAN_RISING_SCHEMES,
    FINGERS_PER_CUBIT,
    SYSTEM_A_MODELS,
    ZIGZAG_SPECS,
    RisingTimeScheme,
    SexagesimalRational,
    StepZone,
    ZigzagSpec,
    ascendant_from_anaphora,
    babylonian_rising_times,
    compare_anaphora_to_spherical,
    cubits_fingers_to_deg,
    deg_to_cubits_fingers,
    dodekatemoria_12,
    dodekatemoria_13,
    fit_system_b_zigzag,
    format_sexagesimal_rational,
    get_normal_star,
    identify_dodekatemoria_scheme,
    is_regular_sexagesimal,
    is_terminating_sexagesimal,
    nearest_normal_star,
    parse_sexagesimal_rational,
    powers_of_9_reciprocal_table,
    reciprocal_sexagesimal,
    regular_factorization,
    system_a_period,
    system_a_series,
    system_a_step_advance,
    system_b_zigzag_series,
    system_b_zigzag_step,
)


# ---------------------------------------------------------------------------
# 1. Exact Sexagesimal Rational Arithmetic & Powers-of-9 Reciprocals
# ---------------------------------------------------------------------------

class TestSexagesimalRationalArithmetic:
    def test_parse_canonical_absolute_strings(self) -> None:
        assert parse_sexagesimal_rational("28;7,30") == Fraction(225, 8)
        assert parse_sexagesimal_rational("1,49;0") == Fraction(109, 1)
        assert parse_sexagesimal_rational("12;22,8") == Fraction(2783, 225)
        assert parse_sexagesimal_rational("46,23") == Fraction(2783, 1)
        assert parse_sexagesimal_rational("1,0,0") == Fraction(3600, 1)
        assert parse_sexagesimal_rational("-2;14,0") == Fraction(-67, 30)
        # DISHAS ungrouped integer degree notation
        assert parse_sexagesimal_rational("330;45") == Fraction(1323, 4)
        assert parse_sexagesimal_rational("5,30;45") == Fraction(1323, 4)

    def test_parse_floating_cuneiform_strings(self) -> None:
        assert parse_sexagesimal_rational("6.40", floating=True) == Fraction(20, 3)
        assert parse_sexagesimal_rational("12.9", floating=True) == Fraction(729, 60)
        assert parse_sexagesimal_rational("4.56.17.46.40", floating=True) == Fraction(60**4, 729 * 60**2)
        assert parse_sexagesimal_rational("0.0.6.40", floating=True) == Fraction(20, 3)
        assert parse_sexagesimal_rational("0", floating=True) == Fraction(0)

    def test_format_roundtrip_absolute_and_floating(self) -> None:
        assert format_sexagesimal_rational(Fraction(225, 8)) == "28;7,30"
        assert format_sexagesimal_rational(Fraction(225, 8), pad=True) == "28;07,30"
        assert format_sexagesimal_rational(Fraction(109), min_places=1) == "1,49;0"
        assert format_sexagesimal_rational(Fraction(2783, 225)) == "12;22,8"
        assert format_sexagesimal_rational(Fraction(2783)) == "46,23"
        assert format_sexagesimal_rational(Fraction(1323, 4), base60_integer=False) == "330;45"
        assert format_sexagesimal_rational(Fraction(-67, 30)) == "-2;14"
        assert format_sexagesimal_rational(Fraction(0), min_places=2, pad=True) == "0;00,00"
        assert format_sexagesimal_rational(Fraction(1, 9), floating=True) == "6.40"
        assert format_sexagesimal_rational(Fraction(729), floating=True) == "12.9"

    def test_format_non_terminating_half_up_rounding(self) -> None:
        # 1/7 = 0;8,34,17,8,34... -> at 3 places: 0;8,34,17; at 2 places: 0;8,34
        assert not is_terminating_sexagesimal(Fraction(1, 7))
        assert format_sexagesimal_rational(Fraction(1, 7), max_places=3) == "0;8,34,17"
        assert format_sexagesimal_rational(Fraction(1, 7), max_places=2) == "0;8,34"
        # 2/7 = 0;17,8,34,17... -> at 2 places: 0;17,9 (34 >= 30 rounds up!)
        assert format_sexagesimal_rational(Fraction(2, 7), max_places=2) == "0;17,9"

    def test_invalid_sexagesimal_digits_rejected(self) -> None:
        with pytest.raises(ValueError):
            parse_sexagesimal_rational("12;60,0")
        with pytest.raises(ValueError):
            parse_sexagesimal_rational("1,65;0")
        with pytest.raises(ValueError):
            parse_sexagesimal_rational("6.60", floating=True)
        with pytest.raises(ValueError):
            parse_sexagesimal_rational("")

    def test_regular_numbers_and_factorization(self) -> None:
        for n in (1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 16, 18, 20, 24, 25, 27, 30, 32, 36, 40, 45, 48, 50, 54, 60, 81, 225, 729, 810):
            assert is_regular_sexagesimal(n), f"{n} should be regular"
        for n in (0, -6, 7, 11, 13, 14, 17, 19, 21, 22, 23, 223, 251, 448, 2783, 6247, 10019):
            assert not is_regular_sexagesimal(n), f"{n} should be irregular"

        assert regular_factorization(60) == (2, 1, 1)
        assert regular_factorization(729) == (0, 6, 0)
        assert regular_factorization(810) == (1, 4, 1)
        with pytest.raises(ValueError):
            regular_factorization(7)
        with pytest.raises(ValueError):
            regular_factorization(223)

    def test_ossendrijver_2014_powers_of_9_and_reciprocals(self) -> None:
        # Ossendrijver (2014) Table 1: 9^k paired with (6.40)^k
        assert reciprocal_sexagesimal(9, floating=True) == (Fraction(1, 9), "6.40")
        assert reciprocal_sexagesimal(81, floating=True) == (Fraction(1, 81), "44.26.40")
        assert reciprocal_sexagesimal(729, floating=True) == (Fraction(1, 729), "4.56.17.46.40")
        assert reciprocal_sexagesimal(9**4, floating=True) == (Fraction(1, 9**4), "32.55.18.31.6.40")
        # Ossendrijver (2014) Text C: IGI 1;11,6,40 (= 32/27) -> 27/32 = 0;50,37,30
        rec_c, s_c = reciprocal_sexagesimal("1;11,6,40")
        assert rec_c == Fraction(27, 32)
        assert s_c == "0;50,37,30"

        tbl = powers_of_9_reciprocal_table(10)
        assert len(tbl) == 11
        for row in tbl:
            k = row["power"]
            assert row["value"] == 9**k
            assert row["reciprocal_fraction"] * row["value"] == 1
            assert row["factorization_2_3_5"] == (0, 2 * k, 0)
            # Re-parse exact absolute reciprocal back to exact Fraction
            assert parse_sexagesimal_rational(row["reciprocal_absolute"]) == row["reciprocal_fraction"]
        assert tbl[3]["value_floating"] == "12.9"
        assert tbl[3]["reciprocal_floating"] == "4.56.17.46.40"

        with pytest.raises(ValueError):
            reciprocal_sexagesimal(7)

    def test_sexagesimal_rational_value_type_operations(self) -> None:
        a = SexagesimalRational.parse("28;7,30")
        b = SexagesimalRational.from_parts(1, 52, 30)
        assert (a + b) == SexagesimalRational(30)
        assert (SexagesimalRational(30) - a) == b
        assert (a / SexagesimalRational(30)) == SexagesimalRational(Fraction(15, 16))
        assert a.is_regular is True
        assert (a * a.reciprocal()) == SexagesimalRational(1)
        assert SexagesimalRational(7).is_regular is False
        assert SexagesimalRational(7).is_terminating is True
        d = a.to_dict()
        assert d["sexagesimal"] == "28;7,30"
        assert d["numerator"] == 225 and d["denominator"] == 8

    def test_sexagesimal_rational_ordering_and_reverse_operators(self) -> None:
        r1 = SexagesimalRational.parse("12;22,8")
        r2 = SexagesimalRational.parse("12;22,9")
        assert r1 < r2 and r1 <= r2 and (-r2) < (-r1)
        assert abs(-r1) == r1
        assert (1 + SexagesimalRational("0;30")) == SexagesimalRational("1;30")
        assert (2 - SexagesimalRational("0;30")) == SexagesimalRational("1;30")
        assert (3 * SexagesimalRational("0;20")) == SexagesimalRational(1)
        assert (1 / SexagesimalRational("0;15")) == SexagesimalRational(4)
        assert (SexagesimalRational(370) % 360) == SexagesimalRational(10)
        assert int(r1) == 12
        assert math.isclose(float(r1), 2783 / 225, rel_tol=1e-12)

    def test_to_fraction_and_format_error_handling(self) -> None:
        with pytest.raises(TypeError):
            bab.to_fraction(True)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            bab.to_fraction(float("inf"))
        with pytest.raises(ValueError):
            format_sexagesimal_rational(1, max_places=-1)
        with pytest.raises(ValueError):
            format_sexagesimal_rational(1, max_places=2, min_places=4)
        assert bab.to_fraction("2783/225") == Fraction(2783, 225)
        assert bab.to_fraction("28.125") == Fraction(225, 8)


# ---------------------------------------------------------------------------
# 2. System A Step-Function Engine
# ---------------------------------------------------------------------------

class TestSystemAStepEngine:
    def test_solar_system_a_exact_integral_period_identity(self) -> None:
        sun = SYSTEM_A_MODELS["solar_column_b"]
        # Fast 30 deg across 194 deg (Vir 13 -> Psc 27), Slow 28;7,30 across 166 deg (Psc 27 -> Vir 13)
        assert sun.zones[0].span_deg == Fraction(194)
        assert sun.zones[1].span_deg == Fraction(166)
        assert sun.zones[1].rate_deg / sun.zones[0].rate_deg == Fraction(15, 16)
        assert sun.period == Fraction(2783, 225)
        assert sun.period == parse_sexagesimal_rational("12;22,8")
        assert sun.pi_period == 2783
        assert sun.z_waves == 225
        # Prove integral sum(span_i / rate_i) == 12;22,8 with ZERO remainder
        integral = sum(z.span_deg / z.rate_deg for z in sun.zones)
        assert integral - parse_sexagesimal_rational("12;22,8") == Fraction(0)

    def test_planetary_system_a_exact_period_identities(self) -> None:
        jup = SYSTEM_A_MODELS["jupiter_2zone"]
        assert jup.period == Fraction(391, 36)
        assert format_sexagesimal_rational(jup.period, base60_integer=False) == "10;51,40"
        assert jup.pi_period == 391 and jup.z_waves == 36

        sat = SYSTEM_A_MODELS["saturn_2zone"]
        assert sat.period == Fraction(256, 9)
        assert format_sexagesimal_rational(sat.period, base60_integer=False) == "28;26,40"
        assert sat.pi_period == 256 and sat.z_waves == 9

        mars = SYSTEM_A_MODELS["mars_6zone"]
        assert mars.period == Fraction(133, 18)
        assert format_sexagesimal_rational(mars.period, base60_integer=False) == "7;23,20"
        assert mars.pi_period == 133 and mars.z_waves == 18

    def test_system_a_boundary_interpolation_and_multi_zone_crossing(self) -> None:
        sun = SYSTEM_A_MODELS["solar_column_b"]
        # Crossing fast (30) -> slow (28;7,30) at 357 deg:
        # Start at 347 deg -> 10 deg inside fast, 20 deg overshoot scaled by 15/16 = 18;45 deg -> 357 + 18;45 = 15;45 deg
        nxt = system_a_step_advance(Fraction(347), sun.zones)
        assert nxt == parse_sexagesimal_rational("15;45")

        # Mars 6-zone multi-zone crossing: Cap 0 (270 deg) has w=90 deg across 60 deg zone -> 30 deg overshoot * (67.5/90) = 22.5 -> 352.5 deg
        mars = SYSTEM_A_MODELS["mars_6zone"]
        nxt_mars = system_a_step_advance(Fraction(270), mars.zones)
        assert nxt_mars == Fraction(705, 2)  # 352;30 deg = Psc 22°30'

    def test_system_a_exact_start_on_zone_boundaries_forward_and_backward(self) -> None:
        sun = SYSTEM_A_MODELS["solar_column_b"]
        # Starting exactly on Vir 13 (163 deg, fast start): forward moves +30 -> 193 deg; backward enters slow zone -> 163 - 28;7,30
        assert sun.advance(163, 1) == Fraction(193)
        assert sun.advance(163, -1) == Fraction(163) - parse_sexagesimal_rational("28;7,30")
        assert sun.advance(sun.advance(163, -1), 1) == Fraction(163)
        # Starting exactly on Psc 27 (357 deg, slow start): forward moves +28;7,30 -> 25;7,30; backward enters fast -> 327 deg
        assert sun.advance(357, 1) == parse_sexagesimal_rational("25;7,30")
        assert sun.advance(357, -1) == Fraction(327)
        assert sun.advance(357, 0) == Fraction(357)

    @pytest.mark.parametrize("model_key", sorted(SYSTEM_A_MODELS))
    def test_system_a_zero_drift_over_1000_steps_and_full_period_return(self, model_key: str) -> None:
        model = SYSTEM_A_MODELS[model_key]
        lon0 = Fraction(43, 4)  # arbitrary non-integer starting degree 10;45 deg
        # 1,000 steps forward then 1,000 steps backward must return IDENTICALLY
        fwd_1000 = model.advance(lon0, 1000)
        back_1000 = model.advance(fwd_1000, -1000)
        assert back_1000 == lon0, f"{model_key} failed +-1000 exact reversibility"

        # Full great period Pi must return IDENTICALLY to lon0
        ret_pi = model.advance(lon0, model.pi_period)
        assert ret_pi == lon0, f"{model_key} failed exact Pi={model.pi_period} return"
        assert model.mean_synodic_arc == Fraction(360 * model.z_waves, model.pi_period)

    def test_system_a_series_length_and_zone_validation(self) -> None:
        sun = SYSTEM_A_MODELS["solar_column_b"]
        seq = system_a_series("13;0", sun.zones, 12)
        assert len(seq) == 13
        assert seq[0] == Fraction(13)
        assert all(isinstance(x, Fraction) and 0 <= x < 360 for x in seq)

        # Non-360 deg zones rejected
        with pytest.raises(ValueError):
            system_a_period([StepZone(Fraction(0), Fraction(180), Fraction(30))])
        # Non-contiguous gap rejected
        with pytest.raises(ValueError):
            system_a_period([
                StepZone(Fraction(0), Fraction(100), Fraction(30)),
                StepZone(Fraction(110), Fraction(10), Fraction(30)),
            ])
        with pytest.raises(ValueError):
            StepZone(Fraction(0), Fraction(180), Fraction(0))


# ---------------------------------------------------------------------------
# 3. System B Linear Zigzag Engine & Forensic Tablet Fitter
# ---------------------------------------------------------------------------

class TestSystemBZigzagAndFitter:
    @pytest.mark.parametrize("spec_key", sorted(ZIGZAG_SPECS))
    def test_canonical_zigzag_period_formula_and_serialization(self, spec_key: str) -> None:
        spec = ZIGZAG_SPECS[spec_key]
        assert spec.amplitude == spec.M - spec.m
        assert spec.mean == (spec.m + spec.M) / 2
        assert spec.period == 2 * spec.amplitude / spec.d
        assert spec.pi_period == spec.period.numerator
        assert spec.z_waves == spec.period.denominator
        d = spec.to_dict()
        assert d["key"] == spec_key
        assert d["pi_period"] == spec.pi_period

    def test_canonical_zigzag_exact_periods_and_means(self) -> None:
        sun_b = ZIGZAG_SPECS["solar_b_velocity"]
        assert sun_b.period == Fraction(10019, 810)
        assert sun_b.mean == parse_sexagesimal_rational("29;6,19,20")
        assert sun_b.pi_period == 10019 and sun_b.z_waves == 810

        moon_b = ZIGZAG_SPECS["lunar_b_velocity"]
        assert moon_b.period == Fraction(251, 18)
        assert moon_b.mean == parse_sexagesimal_rational("13;10,35")
        assert moon_b.amplitude == parse_sexagesimal_rational("4;11")
        assert moon_b.pi_period == 251 and moon_b.z_waves == 18

        moon_a = ZIGZAG_SPECS["lunar_a_velocity"]
        assert moon_a.period == Fraction(6247, 448)
        assert moon_a.mean == parse_sexagesimal_rational("13;30,30")
        assert moon_a.amplitude == Fraction(6247, 1280)
        assert moon_a.pi_period == 6247 and moon_a.z_waves == 448

        day = ZIGZAG_SPECS["babylon_daylight_schematic"]
        assert day.period == Fraction(12)
        assert day.mean == Fraction(180)
        assert day.M / day.m == Fraction(3, 2)

    def test_zigzag_reflection_law_upper_and_lower(self) -> None:
        spec = ZigzagSpec(m=Fraction(10), M=Fraction(20), d=Fraction(3))
        # Upper reflection: 19 + 3 = 22 > 20 -> 2*20 - 22 = 18, dir = -1
        v_next, d_next = system_b_zigzag_step(Fraction(19), 1, spec)
        assert v_next == Fraction(18) and d_next == -1
        # Lower reflection: 11 - 3 = 8 < 10 -> 2*10 - 8 = 12, dir = +1
        v_low, d_low = system_b_zigzag_step(Fraction(11), -1, spec)
        assert v_low == Fraction(12) and d_low == 1
        # Half-step symmetric reflection: M - d/2 = 18.5 -> 2*20 - (18.5 + 3) = 18.5, dir = -1
        v_half, d_half = system_b_zigzag_step(Fraction(37, 2), 1, spec)
        assert v_half == Fraction(37, 2) and d_half == -1

    def test_zigzag_validation_errors(self) -> None:
        with pytest.raises(ValueError):
            ZigzagSpec(Fraction(20), Fraction(10), Fraction(1))
        with pytest.raises(ValueError):
            ZigzagSpec(Fraction(10), Fraction(20), Fraction(0))
        spec = ZIGZAG_SPECS["lunar_b_velocity"]
        with pytest.raises(ValueError):
            system_b_zigzag_step(spec.mean, 0, spec)
        with pytest.raises(ValueError):
            system_b_zigzag_step(spec.M + 1, 1, spec)
        with pytest.raises(ValueError):
            system_b_zigzag_series(spec.mean, 1, spec, -1)

    def test_zigzag_exact_great_period_returns_zero_drift(self) -> None:
        for key in ("lunar_b_velocity", "lunar_a_velocity", "babylon_daylight_schematic"):
            spec = ZIGZAG_SPECS[key]
            series = system_b_zigzag_series(spec.mean, 1, spec, spec.pi_period)
            assert series[-1] == series[0], f"{key} failed exact return after Pi={spec.pi_period}"
        # Also verify Solar System B full 10,019-month exact return
        sun_b = ZIGZAG_SPECS["solar_b_velocity"]
        cur = (sun_b.mean, 1)
        for _ in range(sun_b.pi_period):
            cur = system_b_zigzag_step(cur[0], cur[1], sun_b)
        assert cur == (sun_b.mean, 1)

    def test_fit_zigzag_clean_solar_b_and_lunar_a_columns(self) -> None:
        sun_b = ZIGZAG_SPECS["solar_b_velocity"]
        seq = system_b_zigzag_series(parse_sexagesimal_rational("28;40,39,40"), 1, sun_b, 20)
        str_col = [format_sexagesimal_rational(v, base60_integer=False) for v, _ in seq]
        rep = fit_system_b_zigzag(str_col)
        assert rep.m == sun_b.m and rep.M == sun_b.M and rep.d == sun_b.d
        assert rep.period == Fraction(10019, 810)
        assert rep.exact_count == 21 and rep.scribal_error_indices == ()
        assert rep.nearest_canonical_spec == "solar_b_velocity"

        # Lunar System A Column F (5-place sexagesimal extrema, P = 6247/448)
        moon_a = ZIGZAG_SPECS["lunar_a_velocity"]
        seq_a = [v for v, _ in system_b_zigzag_series(moon_a.mean, 1, moon_a, 24)]
        rep_a = fit_system_b_zigzag(seq_a)
        assert rep_a.m == moon_a.m and rep_a.M == moon_a.M and rep_a.d == moon_a.d
        assert rep_a.period == Fraction(6247, 448)
        assert rep_a.nearest_canonical_spec == "lunar_a_velocity"

    def test_fit_zigzag_recovers_params_despite_interior_and_turning_point_scribal_errors(self) -> None:
        lunar = ZIGZAG_SPECS["lunar_b_velocity"]
        seq = [v for v, _ in system_b_zigzag_series(parse_sexagesimal_rational("12;15,5"), 1, lunar, 26)]
        peak_idx = max(range(len(seq)), key=lambda i: seq[i])
        damaged = list(seq)
        damaged[0] = damaged[0] + Fraction(1, 4)        # corrupted first line
        damaged[peak_idx] = damaged[peak_idx] - Fraction(1, 2)  # corrupted peak turning row!
        damaged[18] = damaged[18] + Fraction(2, 3)      # corrupted interior row

        rep = fit_system_b_zigzag(damaged)
        assert rep.m == lunar.m
        assert rep.M == lunar.M
        assert rep.d == lunar.d
        assert rep.period == Fraction(251, 18)
        assert set(rep.scribal_error_indices) == {0, peak_idx, 18}
        assert rep.nearest_canonical_spec == "lunar_b_velocity"
        assert rep.rows[peak_idx].status == "scribal_error"
        assert rep.rows[peak_idx].predicted == seq[peak_idx]
        assert rep.to_dict()["nearest_canonical_spec"] == "lunar_b_velocity"

    def test_fit_zigzag_noisy_rounded_papyrus_column(self) -> None:
        lunar = ZIGZAG_SPECS["lunar_b_velocity"]
        seq = [round(float(v), 3) for v, _ in system_b_zigzag_series(parse_sexagesimal_rational("11;35,5"), 1, lunar, 24)]
        seq[11] += 1.25  # gross scribal typo
        rep = fit_system_b_zigzag(seq, tolerance=0.002)
        assert abs(float(rep.d) - 0.6) < 0.002
        assert abs(float(rep.m) - float(lunar.m)) < 0.003
        assert abs(float(rep.M) - float(lunar.M)) < 0.003
        assert rep.scribal_error_indices == (11,)
        assert rep.nearest_canonical_spec == "lunar_b_velocity"

    def test_fit_zigzag_exact_extremum_hit_half_step_and_edge_errors(self) -> None:
        # Exact extremum hits (Babylon daylight 144..216 step 12)
        dl = ZIGZAG_SPECS["babylon_daylight_schematic"]
        seq_dl = [v for v, _ in system_b_zigzag_series(144, 1, dl, 16)]
        rep_dl = fit_system_b_zigzag(seq_dl)
        assert (rep_dl.m, rep_dl.M, rep_dl.d) == (Fraction(144), Fraction(216), Fraction(12))
        assert rep_dl.scribal_error_indices == ()

        # Equal-adjacent half-step reflection: m=10, M=20, d=2, starting at 15
        spec_h = ZigzagSpec(Fraction(10), Fraction(20), Fraction(2))
        seq_h = [v for v, _ in system_b_zigzag_series(15, 1, spec_h, 14)]
        assert seq_h[2] == seq_h[3] == Fraction(19)  # equal pair across M=20
        rep_h = fit_system_b_zigzag(seq_h)
        assert (rep_h.m, rep_h.M, rep_h.d) == (Fraction(10), Fraction(20), Fraction(2))
        assert rep_h.exact_count == len(seq_h)

        # Partial half-cycle (only peak visible) notes bounded m cleanly
        rep_part = fit_system_b_zigzag([15, 17, 19, 19, 17, 15])
        assert rep_part.M == Fraction(20) and rep_part.d == Fraction(2)
        assert "lower reflection" in rep_part.note.lower()

        # Short or constant columns raise ValueError
        with pytest.raises(ValueError):
            fit_system_b_zigzag([1, 2, 3])
        with pytest.raises(ValueError):
            fit_system_b_zigzag([5, 5, 5, 5, 5])


# ---------------------------------------------------------------------------
# 4. Babylonian & Greco-Egyptian Rising-Time (Anaphora) Schemes
# ---------------------------------------------------------------------------

class TestRisingTimeAnaphoraSchemes:
    def test_babylon_system_a_exact_values_and_360_sum(self) -> None:
        sch = babylonian_rising_times("babylon_system_a")
        expected = tuple(Fraction(x) for x in (20, 24, 28, 32, 36, 40, 40, 36, 32, 28, 24, 20))
        assert sch.sign_times_us == expected
        assert sch.total_us == Fraction(360)
        assert sch.ratio_label == "3:2"
        assert sch.step_us == Fraction(4)
        assert sch.double_step_us == Fraction(4)
        assert sch.longest_day_us == Fraction(216)
        assert sch.shortest_day_us == Fraction(144)

    def test_babylon_system_b_double_step_and_360_sum(self) -> None:
        sch = babylonian_rising_times("babylon_system_b")
        expected = tuple(Fraction(x) for x in (21, 24, 27, 33, 36, 39, 39, 36, 33, 27, 24, 21))
        assert sch.sign_times_us == expected
        assert sch.total_us == Fraction(360)
        assert sch.ratio_label == "3:2"
        assert sch.step_us == Fraction(3)
        assert sch.double_step_us == Fraction(6)
        # Verify double-step jump across 0 deg Cancer (Gem -> Cnc: 27 -> 33)
        assert sch.sign_times_us[3] - sch.sign_times_us[2] == Fraction(6)

    def test_alexandria_clime3_system_a_7_to_5_exact(self) -> None:
        sch = babylonian_rising_times("alexandria_system_a")
        expected_half = tuple(
            parse_sexagesimal_rational(s)
            for s in ("21;40", "25;0", "28;20", "31;40", "35;0", "38;20")
        )
        assert sch.sign_times_us == expected_half + tuple(reversed(expected_half))
        assert sch.total_us == Fraction(360)
        assert sch.ratio_label == "7:5"
        assert sch.longest_day_hours == Fraction(14)
        assert sch.shortest_day_hours == Fraction(10)
        assert sch.step_us == Fraction(10, 3)  # 3;20 US

    @pytest.mark.parametrize("scheme_key", sorted(BABYLONIAN_RISING_SCHEMES))
    def test_canonical_rising_scheme_invariants_and_spherical_fit(self, scheme_key: str) -> None:
        sch = babylonian_rising_times(scheme_key)
        assert sch.total_us == Fraction(360)
        assert sch.daylight_us(90) == sch.longest_day_us    # Summer solstice 0 Cnc
        assert sch.daylight_us(270) == sch.shortest_day_us  # Winter solstice 0 Cap
        assert sch.daylight_us(0) == Fraction(180)          # Vernal equinox 0 Ari
        assert sch.daylight_us(180) == Fraction(180)        # Autumn equinox 0 Lib
        assert sch.seasonal_hour_us(90) == sch.longest_day_us / 12
        cmp = compare_anaphora_to_spherical(sch)
        assert len(cmp.signs) == 12
        assert cmp.rms_residual_us < 3.5

    def test_custom_rising_climes_and_validation_errors(self) -> None:
        # Custom Rhodes Clime 4 (M = 14.5 h = 217.5 US) in both System A and System B
        rhodes_a = babylonian_rising_times(longest_day_hours=Fraction(29, 2), system="system_a", reference_lat_deg=36.0)
        rhodes_b = babylonian_rising_times(longest_day_hours=Fraction(29, 2), system="system_b", reference_lat_deg=36.0)
        assert rhodes_a.total_us == Fraction(360) and rhodes_b.total_us == Fraction(360)
        assert rhodes_a.daylight_us(90) == Fraction(435, 2)
        assert rhodes_b.double_step_us == 2 * rhodes_b.step_us

        with pytest.raises(KeyError):
            babylonian_rising_times("unknown_clime")
        with pytest.raises(ValueError):
            babylonian_rising_times(longest_day_hours=12)
        with pytest.raises(ValueError):
            babylonian_rising_times(longest_day_hours=14, system="system_z")

    def test_oblique_ascension_exact_rational_roundtrip(self) -> None:
        sch = babylonian_rising_times("alexandria_system_a")
        for deg in (Fraction(0), Fraction(15), Fraction(47, 2), Fraction(123), Fraction(289, 3), Fraction(359)):
            oa = sch.oblique_ascension_us(deg)
            recovered = sch.longitude_from_oa_us(oa)
            assert recovered == deg

    def test_ascendant_from_anaphora_equinoctial_seasonal_and_spherical_residuals(self) -> None:
        # At sunrise (t = 0 h), ASC == Sun identically
        r0 = ascendant_from_anaphora(45, 0, scheme="babylon_system_a")
        assert r0.asc_lon_frac == Fraction(45)
        assert abs(r0.residual_deg) < 1e-6

        # At vernal equinox (Sun = 0 Ari) after 4 equinoctial hours = 60 US under Babylon System A:
        # Ari (20) + Tau (24) = 44 US, remaining 16 US into Gem (28 US) -> 60 + 30*(16/28) = 77 + 1/7 deg
        r_eq = ascendant_from_anaphora(0, 4, scheme="babylon_system_a", seasonal_hours=False)
        assert r_eq.elapsed_us == Fraction(60)
        assert r_eq.asc_lon_frac == Fraction(60) + Fraction(30 * 16, 28)

        # At sunset (12 seasonal hours), ASC == Sun + 180 deg identically
        r12 = ascendant_from_anaphora(120, 12, scheme="alexandria_system_a", seasonal_hours=True)
        assert r12.asc_lon_frac == Fraction(300)
        assert abs(r12.residual_deg) < 1e-6

        # At summer solstice noon (6 seasonal hours, Sun = 90 deg), ASC == 180 deg (0 Lib)
        r_noon = ascendant_from_anaphora(90, 6, scheme="babylon_system_b", seasonal_hours=True)
        assert r_noon.asc_lon_frac == Fraction(180)
        assert abs(r_noon.residual_deg) < 1e-6

        # Spherical comparison: Babylon System B double-step improves RMS over System A at Babylon
        cmp_a = compare_anaphora_to_spherical("babylon_system_a")
        cmp_b = compare_anaphora_to_spherical("babylon_system_b")
        assert cmp_b.rms_residual_us < cmp_a.rms_residual_us
        assert cmp_b.max_abs_residual_us < 4.0


# ---------------------------------------------------------------------------
# 5. x12 vs. x13 Dodekatemoria & Normal Stars (KUS / SU.SI)
# ---------------------------------------------------------------------------

class TestDodekatemoriaAndNormalStars:
    def test_dodekatemoria_12_and_13_exact_values_and_difference_identity(self) -> None:
        # 0 deg of any sign -> both yield sign_start
        for s in range(12):
            assert dodekatemoria_12(30 * s) == Fraction(30 * s)
            assert dodekatemoria_13(30 * s) == Fraction(30 * s)

        # 2;30 Aries -> x12 gives 0 Taurus (30 deg), x13 gives 2;30 Taurus (32.5 deg)
        assert dodekatemoria_12("2;30") == Fraction(30)
        assert dodekatemoria_13("2;30") == Fraction(65, 2)

        # 10 Leo (130 deg) -> x12 gives 0 Sgr (240 deg), x13 gives 10 Sgr (250 deg)
        assert dodekatemoria_12(130) == Fraction(240)
        assert dodekatemoria_13(130) == Fraction(250)

        # Wrap-around near end of Pisces: 25 Psc (355 deg)
        # x12: (330 + 12*25) % 360 = 630 % 360 = 270 (0 Cap)
        # x13: (355 + 12*25) % 360 = 655 % 360 = 295 (25 Cap)
        assert dodekatemoria_12(355) == Fraction(270)
        assert dodekatemoria_13(355) == Fraction(295)

        # Universal algebraic identity across all 0..360 deg: (x13 - x12) mod 360 == deg_in_sign
        for deg_num in range(0, 360 * 2, 5):
            lam = Fraction(deg_num, 2)
            diff = (dodekatemoria_13(lam) - dodekatemoria_12(lam)) % 360
            assert diff == lam % 30

    def test_identify_dodekatemoria_scheme_and_0_to_30_ambiguity(self) -> None:
        # Exact ambiguity at 0 deg of sign
        id_zero = identify_dodekatemoria_scheme(60, 60, orb_deg=2.0)
        assert id_zero.verdict == "ambiguous"
        assert id_zero.ambiguous_zone is True
        assert id_zero.scheme_separation_deg == 0.0

        # Near 0 deg (1.5 deg into Taurus = 31.5 deg): separation is 1.5 deg < 2*orb -> ambiguous
        id_near = identify_dodekatemoria_scheme(31.5, float(dodekatemoria_13(31.5)), orb_deg=2.0)
        assert id_near.verdict == "ambiguous"
        assert id_near.ambiguous_zone is True
        assert math.isclose(id_near.scheme_separation_deg, 1.5, abs_tol=1e-9)

        # Clear x12 discrimination at 15 Leo (135 deg): separation = 15 deg
        id_12 = identify_dodekatemoria_scheme(135, 300, orb_deg=2.0)
        assert id_12.verdict == "x12"
        assert id_12.ambiguous_zone is False
        assert math.isclose(id_12.scheme_separation_deg, 15.0, abs_tol=1e-9)

        # Clear x13 discrimination at 15 Leo (135 deg): target 315 deg
        id_13 = identify_dodekatemoria_scheme(135, 315, orb_deg=2.0)
        assert id_13.verdict == "x13"
        assert id_13.ambiguous_zone is False

        # Neither rule matches
        id_none = identify_dodekatemoria_scheme(135, 45, orb_deg=2.0)
        assert id_none.verdict == "neither"

        with pytest.raises(ValueError):
            identify_dodekatemoria_scheme(135, 315, orb_deg=-0.5)

    def test_cubits_and_fingers_both_scales_and_errors(self) -> None:
        assert FINGERS_PER_CUBIT == 24
        # Theoretical 2.0 deg scale: 1 KUS = 2 deg, 1 SU.SI = 5' = 1/12 deg
        assert cubits_fingers_to_deg(1, 0, cubit_deg=2) == Fraction(2)
        assert cubits_fingers_to_deg(0, 1, cubit_deg=2) == Fraction(1, 12)
        assert cubits_fingers_to_deg(1, 4, cubit_deg=2) == Fraction(7, 3)  # Ossendrijver 2025: 1 cubit 4 fingers
        assert cubits_fingers_to_deg(Fraction(2, 3), 0, cubit_deg=2) == Fraction(4, 3)

        # Diary empirical 2.5 deg scale (Jones 2004): 1 KUS = 2;30 deg, 1 SU.SI = 6'15" = 5/48 deg
        assert cubits_fingers_to_deg(1, 0, cubit_deg=Fraction(5, 2)) == Fraction(5, 2)
        assert cubits_fingers_to_deg(0, 1, cubit_deg=Fraction(5, 2)) == Fraction(5, 48)
        assert cubits_fingers_to_deg(2, 12, cubit_deg=Fraction(5, 2)) == Fraction(25, 4)

        # Inverse roundtrip (positive and negative)
        c, f = deg_to_cubits_fingers(Fraction(7, 3), cubit_deg=2)
        assert c == 1 and f == Fraction(4)
        cn, fn = deg_to_cubits_fingers(Fraction(-1, 2), cubit_deg=2)
        assert cn == 0 and fn == Fraction(-6)

        with pytest.raises(ValueError):
            cubits_fingers_to_deg(1, 0, cubit_deg=0)
        with pytest.raises(ValueError):
            deg_to_cubits_fingers(2, cubit_deg=-1)

    def test_babylonian_normal_stars_catalogue_lookups_and_epochs(self) -> None:
        assert len(BABYLONIAN_NORMAL_STARS) == 31
        assert [s.number for s in BABYLONIAN_NORMAL_STARS] == list(range(1, 32))

        # Lookups by number, modern name, Bayer ID, and Akkadian (with/without diacritics)
        spica = get_normal_star("Spica")
        assert spica == get_normal_star(22)
        assert spica == get_normal_star("alpha Vir")
        assert spica == get_normal_star("SA4 šá ABSIN")
        assert spica == get_normal_star("sa4 sa absin")

        regulus = get_normal_star("LUGAL")
        assert regulus.modern_name == "Regulus"
        assert regulus.bayer_id == "alpha Leo"

        # Precession sanity check across all 31 stars: ~31.9-32.0 deg from -300 to J2000
        for star in BABYLONIAN_NORMAL_STARS:
            shift = (star.lon_j2000_deg - star.lon_m300_deg) % 360.0
            assert 31.7 <= shift <= 32.2, f"Unexpected precession shift for {star.bayer_id}: {shift}"
            assert abs(star.lat_m300_deg) <= 11.0

        # Nearest Normal Star queries at both -300 and J2000 (including wrap across 0 Aries)
        near_m300, diff_m300 = nearest_normal_star(172.0, epoch="-300")
        assert near_m300.modern_name == "Spica" and abs(diff_m300) < 0.2

        near_j2000, diff_j2000 = nearest_normal_star(249.8, epoch="J2000")
        assert near_j2000.modern_name == "Antares" and abs(diff_j2000) < 0.1

        near_wrap, diff_wrap = nearest_normal_star(358.0, epoch="-300")
        assert near_wrap.bayer_id == "eta Psc" and diff_wrap > 0

        with pytest.raises(KeyError):
            get_normal_star("NotAStar")
        with pytest.raises(KeyError):
            get_normal_star(99)
        with pytest.raises(ValueError):
            nearest_normal_star(100.0, epoch="AD150")

    def test_public_exports_json_serialization_and_clean_room(self) -> None:
        # Every symbol in __all__ is importable on sidera.babylonian
        for sym in bab.__all__:
            assert hasattr(bab, sym), f"Missing exported symbol: {sym}"

        # Key dataclass to_dict() outputs are strictly JSON-serializable
        payload = {
            "rational": SexagesimalRational.parse("28;7,30").to_dict(),
            "sys_a": SYSTEM_A_MODELS["solar_column_b"].to_dict(),
            "sys_b": ZIGZAG_SPECS["lunar_b_velocity"].to_dict(),
            "rising": BABYLONIAN_RISING_SCHEMES["alexandria_system_a"].to_dict(),
            "asc": ascendant_from_anaphora(30, 4, scheme="babylon_system_a").to_dict(),
            "cmp": compare_anaphora_to_spherical("babylon_system_b").to_dict(),
            "dodek": identify_dodekatemoria_scheme(130, 250).to_dict(),
            "star": get_normal_star("Antares").to_dict(),
        }
        encoded = json.dumps(payload)
        assert len(encoded) > 200

        # Verify zero external dependencies (module imports only stdlib + sidera.core)
        src_text = Path(bab.__file__).read_text(encoding="utf-8")
        assert "swisseph" not in src_text
        assert "numpy" not in src_text
        assert "scipy" not in src_text
