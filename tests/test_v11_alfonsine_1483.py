"""v1.1.0: Authentic 1483 Ratdolt Parisian Alfonsine Tables — physical signs, era proofs, and 7-planet verification."""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

from sidera.core import norm360, signed_diff
from sidera.ephem import julday, planet_state
from sidera.historical_ephem import (
    ALFONSINE_1483_APOGEES,
    ALFONSINE_1483_DAILY_RATES,
    ALFONSINE_1483_EPOCHS,
    ALFONSINE_1483_PLANET_PARAMS,
    ALFONSINE_1483_RADICES,
    ALFONSINE_PROVENANCE,
    ALF_MOON_EPICYCLE,
    ALF_SUN_E,
    BODIES,
    JD_ALFONSO_NOON,
    JD_INCARNATION_NOON,
    JD_UT_ALFONSO_EPOCH,
    alfonsine_mean_motions,
    alfonsine_positions,
    alfonsine_precession,
    alfonsine_trepidation_equation,
    compare_historical_ephemerides,
    eccentric_sun,
    format_physical_sign,
    parse_physical_sign,
    parse_physical_sign_fraction,
    physical_sign_to_arcsec,
    sexagesimal_tuple_to_fraction,
    verify_alfonsine_era_consistency,
)
from sidera.ptolemy import sexagesimal
from sidera.ptolemy_latitudes import epicycle_geometry


# ---------------------------------------------------------------------------
# 1. Parisian Physical-Sign (60-degree signa physica) Arithmetic
# ---------------------------------------------------------------------------

def test_physical_sign_parse_canonical_and_symbolic():
    want = 137.0 + 45.0 / 60.0 + 19.0 / 3600.0
    assert parse_physical_sign("2s 17;45,19") == pytest.approx(want, abs=1e-12)
    assert parse_physical_sign("2S 17;45,19") == pytest.approx(want, abs=1e-12)
    assert parse_physical_sign("2,17;45,19") == pytest.approx(want, abs=1e-12)
    assert parse_physical_sign("2s 17° 45' 19\"") == pytest.approx(want, abs=1e-12)
    assert parse_physical_sign("2s 17°45′19″") == pytest.approx(want, abs=1e-12)
    assert parse_physical_sign("2s 17 45 19") == pytest.approx(want, abs=1e-12)
    assert parse_physical_sign("137;45,19") == pytest.approx(want, abs=1e-12)
    assert parse_physical_sign("2s 17") == pytest.approx(137.0, abs=1e-12)
    assert parse_physical_sign("-0s 0;3,10,38") == pytest.approx(
        -(3.0 / 60.0 + 10.0 / 3600.0 + 38.0 / 216000.0), abs=1e-12
    )


def test_physical_sign_fraction_and_arcsec_lossless():
    frac = parse_physical_sign_fraction("2s 17;45,19")
    assert frac == Fraction(495919, 3600)
    assert physical_sign_to_arcsec("2s 17;45,19") == Fraction(495919, 1)

    # Full 7-place Parisian solar daily rate round-trips with zero Rational drift
    sun_spec = "0s 0;59,8,19,37,19,13,56"
    sun_frac = parse_physical_sign_fraction(sun_spec)
    assert sun_frac == Fraction(689794775309, 699840000000)
    assert format_physical_sign(sun_frac, places=7) == sun_spec

    # Symbolic Unicode thirds and fourths
    inc_sun = parse_physical_sign_fraction("4s 38°21′00″30‴28⁗")
    assert inc_sun == ALFONSINE_1483_RADICES["sol_venus_mercurius_medius_motus"]["entries"]["incarnation"]["fraction"]


def test_physical_sign_format_roundtrip_and_rollover():
    assert format_physical_sign(137.0 + 45.0 / 60.0 + 19.0 / 3600.0, places=2) == "2s 17;45,19"
    assert format_physical_sign(Fraction(495919, 3600), places=3) == "2s 17;45,19,0"
    assert format_physical_sign(Fraction(495919, 3600), places=3, pad_frac=True) == "2s 17;45,19,00"
    assert format_physical_sign(137.0, places=0) == "2s 17"

    # Rollover at 360 degrees must wrap cleanly to 0s 0;0,0 rather than 6s 0;0,0
    assert format_physical_sign(359.9999999, places=3) == "0s 0;0,0,0"
    assert format_physical_sign(-0.5, places=2) == "5s 59;30,0"
    assert format_physical_sign(-0.5, places=2, normalize=False) == "-0s 0;30,0"

    # Lossless round-trip across every one of the 68 printed 1483 epoch radices
    for tbl in ALFONSINE_1483_RADICES.values():
        for entry in tbl["entries"].values():
            places = len(entry["sexagesimal"]) - 2
            s = format_physical_sign(entry["fraction"], places=places)
            assert s == entry["physical_sign"]
            assert parse_physical_sign_fraction(s) == entry["fraction"]


def test_physical_sign_invalid_inputs_raise():
    for bad in ("", "   ", "abc", "6s 0;0,0", "2s 60;0,0", "2s 17;60,0", "2s 17;45,61", "2s -5;0", "2,60;0"):
        with pytest.raises(ValueError):
            parse_physical_sign(bad)
    with pytest.raises(ValueError):
        format_physical_sign(float("nan"))
    with pytest.raises(ValueError):
        format_physical_sign(10.0, places=9)
    with pytest.raises(ValueError):
        sexagesimal_tuple_to_fraction([1])


# ---------------------------------------------------------------------------
# 2. Ratdolt 1483 Epochs, Catalog Structure & Printed Errata
# ---------------------------------------------------------------------------

def test_1483_epochs_and_base60_day_counts():
    assert JD_INCARNATION_NOON == 1721423.0
    assert JD_ALFONSO_NOON == 2178502.0
    assert int(JD_ALFONSO_NOON - JD_INCARNATION_NOON) == 457079

    expected = {
        "nabonassar": (1448637.0, -272786, 729865, (3, 22, 44, 25)),
        "caesar": (1707543.0, -13880, 470959, (2, 10, 49, 19)),
        "incarnation": (1721423.0, 0, 457079, (2, 6, 57, 59)),
        "alfonso": (2178502.0, 457079, 0, (0, 0, 0, 0)),
    }
    for key, (jdn, d_inc, d_alf, b60) in expected.items():
        ep = ALFONSINE_1483_EPOCHS[key]
        assert ep.jdn_toledo_noon == jdn
        assert ep.days_from_incarnation == d_inc
        assert ep.days_before_alfonso == d_alf
        assert ep.printed_sexagesimal_days_to_alfonso == b60
        assert b60[0] * 60**3 + b60[1] * 60**2 + b60[2] * 60 + b60[3] == d_alf


def test_1483_catalog_completeness_and_row60_checksums():
    assert len(ALFONSINE_1483_RADICES) == 17
    assert sum(len(t["entries"]) for t in ALFONSINE_1483_RADICES.values()) == 68
    assert len(ALFONSINE_1483_DAILY_RATES) == 13
    assert set(ALFONSINE_1483_APOGEES.keys()) == {"Sun", "Venus", "Saturn", "Jupiter", "Mars", "Mercury"}
    assert ALFONSINE_1483_APOGEES["Sun"] is ALFONSINE_1483_APOGEES["Venus"]

    # Every 1-day rate multiplied by 60 equals the printed row-60 checksum (shifted one sexagesimal place left)
    for key, r in ALFONSINE_1483_DAILY_RATES.items():
        digits = r["sexagesimal"]
        chk = r["row_60d_checksum"]
        assert digits[0] == 0
        assert tuple(digits[1:]) + (0,) == chk, key


def test_1483_saturn_row1_erratum_recorded_and_corrected():
    sat = ALFONSINE_1483_DAILY_RATES["saturnus"]
    assert sat["sexagesimal"] == (0, 0, 2, 0, 35, 17, 40, 21)
    assert sat["printed_verbatim_1483"] == (0, 0, 2, 0, 35, 17, 40, 41)
    assert "d8r" in sat["erratum_note"]
    assert sat["fraction"] == Fraction(173647069, 5184000000)


# ---------------------------------------------------------------------------
# 3. Cross-Era Mathematical Consistency Proof (Delta_JD * rate == Delta_radix)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ref_era", ["incarnation", "alfonso", "caesar", "nabonassar"])
def test_verify_alfonsine_era_consistency_all_reference_eras(ref_era):
    report = verify_alfonsine_era_consistency(reference_era=ref_era)
    assert report["all_passed"] is True
    assert report["tables_checked"] == 17
    assert report["era_pairs_checked"] == 51
    assert report["max_residual_arcsec_high_precision"] < 0.06
    assert report["max_residual_arcsec_all"] < 3.5
    assert all(report["identities"].values())
    assert len(report["printed_errata"]) >= 2


@pytest.mark.parametrize(
    "table_key",
    [
        "sol_venus_mercurius_medius_motus",
        "luna_medius_motus",
        "luna_argumentum",
        "luna_argumentum_latitudinis",
        "luna_elongatio_a_sole",
        "caput_draconis",
        "saturnus_medius_motus",
        "iuppiter_medius_motus",
        "mars_medius_motus",
        "venus_argumentum",
        "mercurius_argumentum",
        "aux_saturni",
        "aux_iouis",
        "aux_martis",
        "aux_mercurii",
    ],
)
def test_incarnation_to_alfonso_delta_jd_exact_subarcsec(table_key):
    tbl = ALFONSINE_1483_RADICES[table_key]
    r_inc = tbl["entries"]["incarnation"]["fraction"]
    r_alf = tbl["entries"]["alfonso"]["fraction"]
    rate = ALFONSINE_1483_DAILY_RATES[tbl["rate_key"]]["fraction"]
    pred = (r_inc + 457079 * rate) % Fraction(360)
    diff_deg = (r_alf - pred + Fraction(180)) % Fraction(360) - Fraction(180)
    assert abs(float(diff_deg * 3600)) < 0.02, (table_key, float(diff_deg * 3600))


def test_1483_internal_lunar_identities_in_exact_fractions():
    r_sol = ALFONSINE_1483_DAILY_RATES["sol_venus_mercurius"]["fraction"]
    r_moon = ALFONSINE_1483_DAILY_RATES["luna_medius_motus"]["fraction"]
    r_elong = ALFONSINE_1483_DAILY_RATES["luna_elongatio_a_sole"]["fraction"]
    r_caput = ALFONSINE_1483_DAILY_RATES["caput_draconis"]["fraction"]
    r_arglat = ALFONSINE_1483_DAILY_RATES["luna_argumentum_latitudinis"]["fraction"]

    assert r_moon - r_sol == r_elong
    assert r_moon + r_caput == r_arglat

    for era in ALFONSINE_1483_EPOCHS:
        sol = ALFONSINE_1483_RADICES["sol_venus_mercurius_medius_motus"]["entries"][era]["fraction"]
        moon = ALFONSINE_1483_RADICES["luna_medius_motus"]["entries"][era]["fraction"]
        elong = ALFONSINE_1483_RADICES["luna_elongatio_a_sole"]["entries"][era]["fraction"]
        assert (moon - sol) % Fraction(360) == elong, era


# ---------------------------------------------------------------------------
# 4. Ratdolt 1483 Trepidation (d3v) & Equation Tables (e2v-g5v)
# ---------------------------------------------------------------------------

def test_1483_trepidation_equation_matches_printed_d3v_and_c8r():
    # Printed d3v (p. 65) table entries and c8r (p. 58) 'Eius motus est' values
    cases = [
        (30.0, sexagesimal(4, 29, 10)),
        (60.0, sexagesimal(7, 47, 10)),
        (90.0, sexagesimal(9, 0, 0)),
        (parse_physical_sign("5s 20;48,0"), -sexagesimal(5, 40, 27)),  # Nabonassar
        (parse_physical_sign("5s 57;15,18"), -sexagesimal(0, 25, 45)),  # Caesar
        (parse_physical_sign("5s 59;12,34"), -sexagesimal(0, 7, 25)),   # Incarnation
    ]
    for theta, printed_deg in cases:
        got = alfonsine_trepidation_equation(theta)
        assert abs(got - printed_deg) * 3600.0 < 0.5, (theta, got, printed_deg)

    # Precession at Alfonso epoch = 457,079 days since Incarnation
    p = alfonsine_precession(JD_UT_ALFONSO_EPOCH)
    assert p.linear_deg == pytest.approx(9.19406, abs=1e-4)
    assert p.access_argument_deg == pytest.approx(parse_physical_sign("1s 3;34,4"), abs=1e-3)
    assert p.trepidation_deg == pytest.approx(8.0525, abs=1e-3)


def test_1483_equation_table_maxima_sun_moon_and_planets():
    # Sun (e3r, p. 80): exact max equation 2 deg 10 min 00 sec
    sun_max = max(
        abs(signed_diff(eccentric_sun(float(k), 0.0, ALF_SUN_E), float(k)))
        for k in range(1, 180)
    )
    assert sun_max == pytest.approx(sexagesimal(2, 10), abs=1.0 / 3600.0)

    # Moon (e5v, p. 85): max equation of anomaly at apogee (rho=60) = 4 deg 56 min 00 sec
    moon_max = math.degrees(math.asin(ALF_MOON_EPICYCLE / 60.0))
    assert moon_max == pytest.approx(sexagesimal(4, 56), abs=1.0 / 3600.0)

    # Five planets (e7r-g5v, pp. 88-117): verify printed max equation of center
    expected_eq_center = {
        "Saturn": sexagesimal(6, 31),
        "Jupiter": sexagesimal(5, 57),  # Alfonsine 5;57 vs Almagest 5;15
        "Mars": sexagesimal(11, 24),
        "Venus": sexagesimal(2, 10),    # Alfonsine 2;10 (matches Sun) vs Almagest 2;23
        "Mercury": sexagesimal(3, 2),
    }
    for body, want in expected_eq_center.items():
        p = ALFONSINE_1483_PLANET_PARAMS[body]
        got = max(
            abs(signed_diff(epicycle_geometry(body, float(k), 0.0, 0.0, p["e"], p["r"]).k_true_deg, float(k)))
            for k in range(1, 180)
        )
        assert abs(got - want) < 1.5 / 60.0, (body, got, want)


# ---------------------------------------------------------------------------
# 5. Era Invariance & Historical Benchmarks (1252, 1436, 1501, 1504, 1537)
# ---------------------------------------------------------------------------

def test_mean_motions_and_positions_invariant_across_all_4_eras():
    jd = julday(1504, 5, 25, 12.0)
    mm_ref = alfonsine_mean_motions(jd, era="alfonso")
    pos_ref = alfonsine_positions(jd, era="alfonso")
    for era in ("incarnation", "caesar", "nabonassar"):
        mm = alfonsine_mean_motions(jd, era=era)
        for body, lon in mm_ref["mean_longitudes_deg"].items():
            assert abs(signed_diff(mm["mean_longitudes_deg"][body], lon)) * 3600.0 < 0.06, (era, body)
        for body, aux in mm_ref["apogees_deg"].items():
            assert abs(signed_diff(mm["apogees_deg"][body], aux)) * 3600.0 < 3.5, (era, body)
        pos = alfonsine_positions(jd, era=era)
        for body in BODIES + ("AscendingNode", "DescendingNode"):
            assert abs(signed_diff(pos[body].lon_deg, pos_ref[body].lon_deg)) < 0.001, (era, body)


def test_alfonsine_1252_exact_epoch_and_june1():
    # At JD_UT_ALFONSO_EPOCH (1252 May 31 noon Toledo), mean motions match printed Radix alfontij verbatim
    mm = alfonsine_mean_motions(JD_UT_ALFONSO_EPOCH, era="alfonso")
    assert mm["dt_days"] == pytest.approx(0.0, abs=1e-12)
    assert mm["mean_longitudes_deg"]["Sun"] == pytest.approx(parse_physical_sign("1s 16;37,12,38,42"), abs=1e-9)
    assert mm["mean_longitudes_deg"]["Moon"] == pytest.approx(parse_physical_sign("5s 36;5,21,11,45"), abs=1e-9)
    assert mm["mean_longitudes_deg"]["Saturn"] == pytest.approx(parse_physical_sign("4s 24;44,33,26"), abs=1e-9)
    assert mm["mean_longitudes_deg"]["Jupiter"] == pytest.approx(parse_physical_sign("0s 16;16,15,14"), abs=1e-9)
    assert mm["mean_longitudes_deg"]["Mars"] == pytest.approx(parse_physical_sign("3s 1;51,36,19,43"), abs=1e-9)
    assert mm["mean_longitudes_deg"]["AscendingNode"] == pytest.approx(
        norm360(360.0 - parse_physical_sign("2s 56;12,46,11")), abs=1e-9
    )

    # 1252-06-01 noon UT (civil accession date)
    jd = julday(1252, 6, 1, 12.0)
    pos = alfonsine_positions(jd)
    assert abs(signed_diff(pos["Sun"].lon_deg, planet_state(jd, "Sun").lon)) < 0.25
    assert abs(signed_diff(pos["Moon"].lon_deg, planet_state(jd, "Moon").lon)) < 0.55
    assert abs(signed_diff(pos["AscendingNode"].lon_deg, planet_state(jd, "MeanNode").lon)) < 0.05
    for b in BODIES:
        assert abs(signed_diff(pos[b].lon_deg, planet_state(jd, b).lon)) < 1.5, b


def test_alfonsine_1436_regiomontanus():
    jd = julday(1436, 6, 6, 12.0)
    pos = alfonsine_positions(jd)
    assert abs(signed_diff(pos["Sun"].lon_deg, planet_state(jd, "Sun").lon)) < 0.2
    assert abs(signed_diff(pos["Moon"].lon_deg, planet_state(jd, "Moon").lon)) < 0.35
    assert abs(signed_diff(pos["AscendingNode"].lon_deg, planet_state(jd, "MeanNode").lon)) < 0.05
    for b in BODIES:
        assert abs(signed_diff(pos[b].lon_deg, planet_state(jd, b).lon)) < 1.5, b


def test_alfonsine_1501_cardano():
    jd = julday(1501, 9, 24, 12.0)
    pos = alfonsine_positions(jd)
    assert abs(signed_diff(pos["Sun"].lon_deg, planet_state(jd, "Sun").lon)) < 0.1
    assert abs(signed_diff(pos["Moon"].lon_deg, planet_state(jd, "Moon").lon)) < 0.85
    assert abs(signed_diff(pos["AscendingNode"].lon_deg, planet_state(jd, "MeanNode").lon)) < 0.05
    assert abs(signed_diff(pos["Mars"].lon_deg, planet_state(jd, "Mars").lon)) < 0.2
    assert abs(signed_diff(pos["Venus"].lon_deg, planet_state(jd, "Venus").lon)) < 0.2
    assert abs(signed_diff(pos["Jupiter"].lon_deg, planet_state(jd, "Jupiter").lon)) < 1.0
    assert abs(signed_diff(pos["Saturn"].lon_deg, planet_state(jd, "Saturn").lon)) < 2.2


def test_alfonsine_1504_cancer_great_conjunction():
    jd = julday(1504, 5, 25, 12.0)
    pos = alfonsine_positions(jd)
    # Both Saturn and Jupiter stand in Cancer (90..120 deg) within 1.5 deg of each other
    assert 105.0 < pos["Jupiter"].lon_deg < 108.0
    assert 106.0 < pos["Saturn"].lon_deg < 110.0
    assert abs(signed_diff(pos["Jupiter"].lon_deg, pos["Saturn"].lon_deg)) < 1.5
    # Authentic 1483 Jupiter eccentricity (e=3;07) puts Jupiter within 0.15 deg of modern sky
    assert abs(signed_diff(pos["Jupiter"].lon_deg, planet_state(jd, "Jupiter").lon)) < 0.15
    assert abs(signed_diff(pos["Saturn"].lon_deg, planet_state(jd, "Saturn").lon)) < 1.5
    assert abs(signed_diff(pos["Sun"].lon_deg, planet_state(jd, "Sun").lon)) < 0.2
    assert abs(signed_diff(pos["AscendingNode"].lon_deg, planet_state(jd, "MeanNode").lon)) < 0.05


def test_alfonsine_1537_edward_vi():
    jd = julday(1537, 10, 12, 12.0)
    pos = alfonsine_positions(jd)
    assert abs(signed_diff(pos["Sun"].lon_deg, planet_state(jd, "Sun").lon)) < 0.05
    assert abs(signed_diff(pos["Moon"].lon_deg, planet_state(jd, "Moon").lon)) < 0.15
    assert abs(signed_diff(pos["AscendingNode"].lon_deg, planet_state(jd, "MeanNode").lon)) < 0.05
    assert abs(signed_diff(pos["Venus"].lon_deg, planet_state(jd, "Venus").lon)) < 0.1
    assert abs(signed_diff(pos["Jupiter"].lon_deg, planet_state(jd, "Jupiter").lon)) < 0.6
    assert abs(signed_diff(pos["Mars"].lon_deg, planet_state(jd, "Mars").lon)) < 0.9
    assert abs(signed_diff(pos["Saturn"].lon_deg, planet_state(jd, "Saturn").lon)) < 1.3


def test_lunar_node_retrograde_and_opposition_across_centuries():
    jd1 = julday(1252, 6, 1, 12.0)
    jd2 = jd1 + 100.0
    p1, p2 = alfonsine_positions(jd1), alfonsine_positions(jd2)
    # Ascending node moves backward by 100 * 0;3,10,38,... deg (~ -5.2954 deg)
    delta = signed_diff(p2["AscendingNode"].lon_deg, p1["AscendingNode"].lon_deg)
    assert delta == pytest.approx(-100.0 * ALFONSINE_1483_DAILY_RATES["caput_draconis"]["deg_per_day"], abs=1e-7)
    assert abs(signed_diff(p1["DescendingNode"].lon_deg, p1["AscendingNode"].lon_deg)) == pytest.approx(180.0, abs=1e-9)


# ---------------------------------------------------------------------------
# 6. Radix Modes, API Compatibility & Provenance Metadata
# ---------------------------------------------------------------------------

def test_radix_modes_and_invalid_arguments():
    jd = julday(1504, 5, 25, 12.0)
    p_def = alfonsine_positions(jd)
    p_1483 = alfonsine_positions(jd, radix_mode="parisian_1483")
    p_rec = alfonsine_positions(jd, radix_mode="reconstructed_1252")

    assert p_def["Jupiter"].lon_deg == p_1483["Jupiter"].lon_deg
    # Authentic 1483 Jupiter differs noticeably from legacy v0.6 modern-mean reconstruction
    assert abs(signed_diff(p_1483["Jupiter"].lon_deg, p_rec["Jupiter"].lon_deg)) > 0.1

    rows_1483 = compare_historical_ephemerides(jd, alfonsine_radix_mode="parisian_1483")
    rows_rec = compare_historical_ephemerides(jd, alfonsine_radix_mode="reconstructed_1252")
    j_1483 = next(r for r in rows_1483 if r["body"] == "Jupiter")
    j_rec = next(r for r in rows_rec if r["body"] == "Jupiter")
    assert j_1483["alfonsine_lon_deg"] == round(p_1483["Jupiter"].lon_deg, 4)
    assert j_rec["alfonsine_lon_deg"] == round(p_rec["Jupiter"].lon_deg, 4)

    with pytest.raises(ValueError):
        alfonsine_positions(jd, radix_mode="invalid_mode")
    with pytest.raises(ValueError):
        alfonsine_mean_motions(jd, era="invalid_era")


def test_alfonsine_provenance_cites_1483_folios_and_errata():
    for key in (
        "edition",
        "epochs",
        "structure",
        "sun_rate",
        "sun_radix",
        "apogees",
        "access_radix",
        "planet_and_moon_radices",
        "planet_and_moon_rates",
        "era_consistency",
        "geometry",
        "latitudes",
        "printed_errata",
    ):
        assert key in ALFONSINE_PROVENANCE
        assert isinstance(ALFONSINE_PROVENANCE[key], str) and len(ALFONSINE_PROVENANCE[key]) > 20
    assert "Ratdolt" in ALFONSINE_PROVENANCE["edition"]
    assert "1483" in ALFONSINE_PROVENANCE["edition"]
    assert "457,079" in ALFONSINE_PROVENANCE["epochs"]
    assert "d8r" in ALFONSINE_PROVENANCE["printed_errata"]
