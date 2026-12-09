"""Comprehensive tests for sidera.iatro (Sidera v1.2.0).

Covers all four scholarly pillars:
1. Giovanni Antonio Magini (1607) 16-point anomalistic lunar dies critici, Galen's
   Medicinal Month (ff. 32r-33r), perigee vs. apogee timing shifts, and 300-DPI
   primary benchmarks (ff. 34r, 34v, 91r-v, 93r-v).
2. Ya'qub ibn Ishaq al-Kindi's 2^k geometric pharmacology (De gradibus / Quia primos).
3. Jabirian Mizan al-Huruf ("Balance of Letters", 1:3:5:8 = 17-part corpuscular balance).
4. Classical zodiacal melothesia, planetary humors (Ptolemy III.12 & Magini II.2), and
   Renaissance phlebotomia (bloodletting) lunar-sign safety audits (Magini II.27).
"""

from __future__ import annotations

import json
import math
from fractions import Fraction

import pytest

import sidera.iatro as iatro
from sidera.core import SIGNS, norm360, sign_name, signed_diff
from sidera.ephem import julday, planet_state


# ---------------------------------------------------------------------------
# 0. Module exports and JSON serialization integrity
# ---------------------------------------------------------------------------


def test_module_all_exports_complete_and_unique() -> None:
    assert len(iatro.__all__) == len(set(iatro.__all__))
    assert len(iatro.__all__) >= 50
    for name in iatro.__all__:
        assert hasattr(iatro, name), f"Missing exported symbol: {name}"
        assert getattr(iatro, name) is not None


def test_all_pillar_outputs_json_serializable() -> None:
    jd = julday(1606, 1, 1, 12.0 - 11.34 / 15.0, calendar="gregorian")
    sched = iatro.compute_magini_dies_critici(jd, natal_planets={"Saturn": 10.0, "Jupiter": 181.5})
    comp = iatro.compare_perigee_apogee_crises()
    bm_ver = iatro.verify_magini_benchmark("magini_1607_book1_1606_jan_01")
    deg = iatro.alkindi_degree_from_parts(5, 3)
    mix = iatro.alkindi_compound_mixture(
        [
            {"name": "cardamom", "weight": 2, "hot_cold_degree": 2, "dry_moist_degree": 1},
            {"name": "sugar", "weight": 1, "hot_cold_degree": -1, "dry_moist_degree": -1},
        ]
    )
    miz = iatro.analyze_mizan_word("ذهب")
    melo = iatro.zodiacal_melothesia("Aries")
    hum = iatro.planetary_humors("Saturn")
    phleb = iatro.phlebotomy_safety_audit(jd, "kidneys", patient_age_group="youth")

    payload = {
        "schedule": sched.to_dict(),
        "comparison": comp.to_dict(),
        "benchmark_verification": bm_ver.to_dict(),
        "galen_table": [r.to_dict() for r in iatro.galen_medicinal_month_table()],
        "alkindi_degree": deg.to_dict(),
        "alkindi_mixture": mix.to_dict(),
        "mizan": miz.to_dict(),
        "melothesia": melo.to_dict(),
        "humor": hum.to_dict(),
        "phlebotomy": phleb.to_dict(),
    }
    encoded = json.dumps(payload, allow_nan=False)
    decoded = json.loads(encoded)
    assert len(decoded["schedule"]["stations"]) == 16
    assert len(decoded["galen_table"]) == 28


# ---------------------------------------------------------------------------
# 1. Magini (1607) 16-Point Anomalistic Dies Critici & Galen's Medicinal Month
# ---------------------------------------------------------------------------


def test_magini_16_stations_taxonomy_and_spacing() -> None:
    assert len(iatro.MAGINI_16_STATIONS) == 16
    arcs = [s["arc_deg"] for s in iatro.MAGINI_16_STATIONS]
    assert arcs == [k * 22.5 for k in range(1, 17)]

    radicals = [s["arc_deg"] for s in iatro.MAGINI_16_STATIONS if s["kind"] == "radical"]
    indicatives = [s["arc_deg"] for s in iatro.MAGINI_16_STATIONS if s["kind"] == "indicative"]
    intercidents = [s["arc_deg"] for s in iatro.MAGINI_16_STATIONS if s["kind"] == "intercident"]

    assert radicals == [90.0, 180.0, 270.0, 360.0]
    assert indicatives == [45.0, 135.0, 225.0, 315.0]
    assert len(intercidents) == 8
    assert intercidents == [22.5, 67.5, 112.5, 157.5, 202.5, 247.5, 292.5, 337.5]


def test_galen_medicinal_month_exact_rational_identities() -> None:
    # Magini 1607 ff. 31v-33r: average of 27d 8h and 26d 12h = 26d 22h 00m = 323/12 days
    assert iatro.GALEN_ZODIACAL_MONTH_DAYS == Fraction(82, 3)
    assert iatro.GALEN_ILLUMINATION_MONTH_DAYS == Fraction(53, 2)
    assert iatro.GALEN_MEDICINAL_MONTH_EXACT == Fraction(323, 12)
    assert iatro.GALEN_HEBDOMADA_EXACT == Fraction(323, 48)

    # Verify Galen's two Egyptian-fraction decompositions printed on Magini f. 32r (PDF p. 92)
    galen_egyptian_1 = (
        Fraction(6, 1)
        + Fraction(1, 2)
        + Fraction(1, 5)
        + Fraction(1, 60)
        + Fraction(1, 120)
        + Fraction(1, 240)
    )
    galen_egyptian_2 = (
        Fraction(6, 1) + Fraction(1, 2) + Fraction(1, 6) + Fraction(1, 24) + Fraction(1, 48)
    )
    assert galen_egyptian_1 == iatro.GALEN_HEBDOMADA_EXACT
    assert galen_egyptian_2 == iatro.GALEN_HEBDOMADA_EXACT

    # Variant 26d 22h 30m = average of 27d 8h and 26d 13h
    assert iatro.GALEN_MEDICINAL_MONTH_26D22H30M_EXACT == Fraction(1293, 48)
    assert math.isclose(iatro.GALEN_MEDICINAL_MONTH_26D22H30M_DAYS, 26.0 + 22.5 / 24.0, abs_tol=1e-12)


def test_galen_medicinal_month_table_matches_magini_f33r() -> None:
    rows = iatro.galen_medicinal_month_table()
    assert len(rows) == 28
    # Spot-check printed rows verbatim from Magini 1607 f. 33r (PDF p. 94)
    expected = {
        1: (0, 23, 4),
        2: (1, 22, 9),    # exact 22h 8.57m (Magini truncates 22h 8m)
        7: (6, 17, 30),   # Prima hebdomada end
        14: (13, 11, 0),  # Secunda hebdomada end
        21: (20, 4, 30),  # Tertia hebdomada end
        28: (26, 22, 0),  # Quarta hebdomada end
    }
    by_day = {r.medicinal_day: r for r in rows}
    for day, (d, h, m) in expected.items():
        r = by_day[day]
        assert (r.days_int, r.hours_int, r.minutes_int) == (d, h, m)


@pytest.mark.parametrize(
    "jd_onset",
    [
        julday(1606, 1, 1, 11.244, calendar="gregorian"),
        julday(1553, 5, 10, 19.387, calendar="julian"),
        julday(1592, 3, 27, 16.411, calendar="gregorian"),
        julday(2025, 6, 15, 0.0, calendar="gregorian"),
    ],
)
def test_magini_16_station_root_bisection_accuracy_sub_microdegree(jd_onset: float) -> None:
    sched = iatro.compute_magini_dies_critici(jd_onset)
    assert len(sched.stations) == 16

    moon0 = planet_state(jd_onset, "Moon").lon
    sun0 = planet_state(jd_onset, "Sun").lon
    elong0 = norm360(moon0 - sun0)

    prev_jd = jd_onset
    prev_syn = jd_onset
    for k, st in enumerate(sched.stations, start=1):
        assert st.index == k
        assert st.arc_deg == k * 22.5
        assert st.jd_true > prev_jd
        assert st.jd_synodic > prev_syn
        prev_jd = st.jd_true
        prev_syn = st.jd_synodic

        # Direct independent check of Moon longitude at root jd_true
        m_lon = planet_state(st.jd_true, "Moon").lon
        err_moon = abs(signed_diff(m_lon, norm360(moon0 + k * 22.5)))
        assert err_moon < 1e-6, f"Station k={k} lunar error {err_moon}"
        assert abs(st.angular_residual_deg) < 1e-6

        # Direct independent check of synodic elongation at root jd_synodic
        m_syn = planet_state(st.jd_synodic, "Moon").lon
        s_syn = planet_state(st.jd_synodic, "Sun").lon
        err_syn = abs(signed_diff(norm360(m_syn - s_syn), norm360(elong0 + k * 22.5)))
        assert err_syn < 1e-6, f"Station k={k} synodic error {err_syn}"

        # Exact timing comparisons
        assert math.isclose(st.days_mean, (k * 22.5) / iatro.MEAN_LUNAR_RATE_DEG_PER_DAY, abs_tol=1e-12)
        assert math.isclose(st.shift_vs_mean_hours, (st.days_true - st.days_mean) * 24.0, abs_tol=1e-9)
        assert math.isclose(st.shift_vs_galen_hours, (st.days_true - st.days_galen) * 24.0, abs_tol=1e-9)
        assert st.days_synodic > st.days_true

    # Return sanity: tropical ~27.3d, synodic ~29.5d
    assert 26.5 <= sched.return_days <= 28.2
    assert 28.5 <= sched.synodic_return_days <= 30.6


def test_perigee_vs_apogee_day7_crisis_shift_exceeds_24_hours() -> None:
    comp = iatro.compare_perigee_apogee_crises()
    assert comp.day7_perigee_days < 6.4
    assert comp.day7_apogee_days > 7.4
    assert comp.day7_spread_hours > 24.0
    assert 28.0 <= comp.day7_spread_hours <= 34.0
    # Opposition (180°) spread is also large
    assert comp.day14_spread_hours > 24.0


def test_extreme_lunar_perigee_vs_apogee_spread_in_2025() -> None:
    # Scan one anomalistic month in Jan 2025 to locate the fastest-90° (perigee-centered)
    # and slowest-90° (apogee-centered) decumbiture onsets
    base = julday(2025, 1, 1, 0.0, calendar="gregorian")
    q1_times = [
        (base + d, iatro.compute_magini_dies_critici(base + d).first_quarter_days)
        for d in range(28)
    ]
    jd_fast = min(q1_times, key=lambda x: x[1])[0]
    jd_slow = max(q1_times, key=lambda x: x[1])[0]
    comp = iatro.compare_perigee_apogee_crises(jd_perigee=jd_fast, jd_apogee=jd_slow)
    assert comp.day7_perigee_days < 6.45
    assert comp.day7_apogee_days > 7.35
    # Perigee-centered vs apogee-centered first-quarter spread exceeds 24 hours (~26-34h)
    assert comp.day7_spread_hours >= 24.0


def test_magini_1607_benchmark_1606_jan_01_all_8_octants() -> None:
    bm = iatro.get_magini_benchmark("magini_1607_book1_1606_jan_01")
    assert bm.pdf_page == 97
    assert "34v" in bm.folio
    assert len(bm.printed_stations) == 8

    ver = iatro.verify_magini_benchmark("magini_1607_book1_1606_jan_01")
    assert abs(ver.moon_onset_diff_deg) < 0.8
    assert ver.max_station_timing_diff_hours < 2.2
    assert ver.rms_station_timing_diff_hours < 1.3
    assert len(ver.station_timing_diffs_hours) == 8


def test_magini_1607_benchmark_campionibus_1553_apogee_delay() -> None:
    bm = iatro.get_magini_benchmark("magini_1607_book1_campionibus_1553")
    ver = iatro.verify_magini_benchmark("magini_1607_book1_campionibus_1553")
    assert abs(ver.moon_onset_diff_deg) < 0.35

    # After 7 completed days, Moon is near Leo 3-4° (far short of Leo 10° square)
    m7 = planet_state(bm.jd_onset + 7.0, "Moon").lon
    assert abs(signed_diff(m7, 123.2)) < 0.8
    # At Galen's hebdomada (6d 17h 30m), Moon is near Cancer 29°58′ (120°)
    m_galen = planet_state(bm.jd_onset + float(iatro.GALEN_HEBDOMADA_EXACT), "Moon").lon
    assert abs(signed_diff(m_galen, 119.97)) < 0.8

    sched = iatro.compute_magini_dies_critici(bm.jd_onset, calendar="julian")
    assert sched.first_quarter_days > 7.5  # Day 8 crisis!


def test_magini_1607_benchmark_scappi_1592_bologna_death_day() -> None:
    bm = iatro.get_magini_benchmark("magini_1607_obs22_scappi_1592")
    ver = iatro.verify_magini_benchmark("magini_1607_obs22_scappi_1592")
    assert abs(ver.moon_onset_diff_deg) < 0.15

    sched = iatro.compute_magini_dies_critici(bm.jd_onset, tz_hours=bm.east_lon_deg / 15.0)
    # Full Moon opposition at onset (Libra 4° vs Aries 7°)
    assert abs(abs(signed_diff(sched.moon_lon_onset, sched.sun_lon_onset)) - 180.0) < 4.0
    # First quarter (90°) arrives on 4 April 1592 (+7.52d)
    st90 = sched.stations[3]
    assert "1592-04-04" in st90.date_local
    assert 7.45 <= st90.days_true <= 7.60


def test_magini_1607_benchmark_magini_self_1590() -> None:
    bm = iatro.get_magini_benchmark("magini_1607_obs20_magini_self_1590")
    ver = iatro.verify_magini_benchmark("magini_1607_obs20_magini_self_1590")
    assert abs(ver.moon_onset_diff_deg) < 1.0
    sun0 = planet_state(bm.jd_onset, "Sun").lon
    assert bm.printed_sun_lon_deg is not None
    assert abs(signed_diff(sun0, bm.printed_sun_lon_deg)) < 0.4


def test_magini_aspect_concourse_and_natal_planets() -> None:
    jd = julday(1606, 1, 1, 12.0 - 11.34 / 15.0, calendar="gregorian")
    m0 = planet_state(jd, "Moon").lon
    # Place natal Jupiter exactly on the 90° crisis point and natal Saturn on the 180° point
    sched = iatro.compute_magini_dies_critici(
        jd,
        natal_planets={"Jupiter": norm360(m0 + 90.0), "Saturn": norm360(m0 + 180.0)},
        aspect_orb_deg=5.0,
    )
    st90 = sched.stations[3]
    st180 = sched.stations[7]
    assert any(a.target_planet == "Jupiter" and a.aspect == "conjunction" and a.orb_deg < 0.01 for a in st90.natal_aspects)
    assert any(a.target_planet == "Saturn" and a.aspect == "conjunction" and a.orb_deg < 0.01 for a in st180.natal_aspects)
    for st in sched.stations:
        assert st.concourse_tally == st.benefic_count - st.malefic_count
        assert st.clinical_verdict in ("favorable", "adverse", "mixed", "quiet")


def test_magini_validation_errors() -> None:
    jd = julday(1606, 1, 1, 12.0, calendar="gregorian")
    with pytest.raises(ValueError):
        iatro.compute_magini_dies_critici(jd, aspect_orb_deg=-1.0)
    with pytest.raises(ValueError):
        iatro.compute_magini_dies_critici(jd, galen_month_days=0.0)
    with pytest.raises(KeyError):
        iatro.get_magini_benchmark("nonexistent_benchmark")


# ---------------------------------------------------------------------------
# 2. al-Kindī Geometric Compound-Degree Pharmacology (De gradibus)
# ---------------------------------------------------------------------------


def test_alkindi_ratio_from_degree_exact_powers_of_two() -> None:
    assert iatro.alkindi_ratio_from_degree(0) == Fraction(1, 1)
    assert iatro.alkindi_ratio_from_degree(1) == Fraction(2, 1)
    assert iatro.alkindi_ratio_from_degree(2) == Fraction(4, 1)
    assert iatro.alkindi_ratio_from_degree(3) == Fraction(8, 1)
    assert iatro.alkindi_ratio_from_degree(4) == Fraction(16, 1)
    assert iatro.alkindi_ratio_from_degree(-1) == Fraction(1, 2)
    assert iatro.alkindi_ratio_from_degree(-2) == Fraction(1, 4)
    assert iatro.alkindi_ratio_from_degree(-3) == Fraction(1, 8)
    assert iatro.alkindi_ratio_from_degree(-4) == Fraction(1, 16)


def test_alkindi_ratio_from_degree_validation() -> None:
    with pytest.raises(ValueError):
        iatro.alkindi_ratio_from_degree(5)
    with pytest.raises(ValueError):
        iatro.alkindi_ratio_from_degree(-5)
    with pytest.raises(TypeError):
        iatro.alkindi_ratio_from_degree(1.5)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        iatro.alkindi_ratio_from_degree(True)


def test_alkindi_degree_from_parts_exact_integer_degrees() -> None:
    temp = iatro.alkindi_degree_from_parts(3, 3)
    assert temp.dominant_quality == "temperate"
    assert temp.degree == 0
    assert temp.sub_degree == "temperate"
    assert temp.ratio == Fraction(1, 1)
    assert temp.signed_log2_degree == 0.0

    for k in range(1, 5):
        r = iatro.alkindi_ratio_from_degree(k)
        res_hot = iatro.alkindi_degree_from_parts(r, 1)
        assert res_hot.dominant_quality == "hot"
        assert res_hot.degree == k
        assert res_hot.sub_degree == "fine"
        assert math.isclose(res_hot.signed_log2_degree, float(k), abs_tol=1e-12)
        assert not res_hot.exceeds_fourth_degree

        res_cold = iatro.alkindi_degree_from_parts(1, r)
        assert res_cold.dominant_quality == "cold"
        assert res_cold.degree == k
        assert res_cold.sub_degree == "fine"
        assert math.isclose(res_cold.signed_log2_degree, -float(k), abs_tol=1e-12)


def test_alkindi_scholastic_subdegrees_inizio_medio_fine() -> None:
    # 1st degree (0, 1]: log2(6/5)=0.263 inizio, log2(3/2)=0.585 medio, log2(9/5)=0.848 fine
    r1_i = iatro.alkindi_degree_from_parts(6, 5)
    r1_m = iatro.alkindi_degree_from_parts(3, 2)
    r1_f = iatro.alkindi_degree_from_parts(9, 5)
    assert (r1_i.degree, r1_i.sub_degree) == (1, "inizio")
    assert (r1_m.degree, r1_m.sub_degree) == (1, "medio")
    assert (r1_f.degree, r1_f.sub_degree) == (1, "fine")

    # 2nd degree (1, 2]: log2(5/2)=1.322 inizio, log2(3/1)=1.585 medio, log2(7/2)=1.807 fine
    r2_i = iatro.alkindi_degree_from_parts(5, 2)
    r2_m = iatro.alkindi_degree_from_parts(3, 1)
    r2_f = iatro.alkindi_degree_from_parts(7, 2)
    assert (r2_i.degree, r2_i.sub_degree) == (2, "inizio")
    assert (r2_m.degree, r2_m.sub_degree) == (2, "medio")
    assert (r2_f.degree, r2_f.sub_degree) == (2, "fine")


def test_alkindi_subdegree_exponent_exact_fractions() -> None:
    assert iatro.alkindi_subdegree_exponent(0, "inizio") == Fraction(0, 1)
    assert iatro.alkindi_subdegree_exponent(1, "inizio") == Fraction(1, 3)
    assert iatro.alkindi_subdegree_exponent(1, "medio") == Fraction(2, 3)
    assert iatro.alkindi_subdegree_exponent(1, "fine") == Fraction(1, 1)
    assert iatro.alkindi_subdegree_exponent(3, "inizio") == Fraction(7, 3)
    assert iatro.alkindi_subdegree_exponent(-2, "medio") == Fraction(-5, 3)
    with pytest.raises(ValueError):
        iatro.alkindi_subdegree_exponent(2, "invalid")


def test_alkindi_compound_mixture_exact_arithmetic_and_invariants() -> None:
    # 1. Scale invariance: any weights of identical 2nd-degree hot drugs stay exactly 2nd-degree hot
    same = iatro.alkindi_compound_mixture(
        [
            iatro.AlKindiIngredient("pepper", Fraction(2, 1), hot_cold_degree=2),
            iatro.AlKindiIngredient("ginger", Fraction(5, 1), hot_cold_degree=2),
        ]
    )
    assert same.total_weight == Fraction(7, 1)
    assert same.hot_cold.ratio == Fraction(4, 1)
    assert same.hot_cold.degree == 2
    assert math.isclose(same.hot_cold.signed_log2_degree, 2.0, abs_tol=1e-12)

    # 2. Equal-weight opposite degrees cancel cleanly to Temperate (1:1) under BOTH normalizations
    for norm in ("alkindi_parts", "unit_mass"):
        balanced = iatro.alkindi_compound_mixture(
            [
                {"name": "warm_simple", "weight": 3, "hot_cold_degree": 2},
                {"name": "cool_simple", "weight": 3, "hot_cold_degree": -2},
            ],
            normalization=norm,
        )
        assert balanced.hot_cold.dominant_quality == "temperate"
        assert balanced.hot_cold.ratio == Fraction(1, 1)

    # 3. Exact multi-simple compound: 1 unit 2nd-deg hot (4,1) + 1 unit 1st-deg cold (1,2) -> (5, 3)
    mix = iatro.alkindi_compound_mixture(
        [
            {"name": "A", "weight": 1, "hot_cold_degree": 2},
            {"name": "B", "weight": 1, "hot_cold_degree": -1},
        ]
    )
    assert mix.hot_cold.positive_parts == Fraction(5, 1)
    assert mix.hot_cold.negative_parts == Fraction(3, 1)
    assert mix.hot_cold.ratio == Fraction(5, 3)
    assert math.isclose(mix.hot_cold.signed_log2_degree, math.log2(5.0 / 3.0), abs_tol=1e-12)
    assert (mix.hot_cold.degree, mix.hot_cold.sub_degree) == (1, "fine")


def test_alkindi_compound_mixture_two_axes_and_unit_mass() -> None:
    mix = iatro.alkindi_compound_mixture(
        [
            {"name": "cardamom", "weight": 1, "hot_cold_degree": 1, "dry_moist_degree": 1},
            {"name": "sugar", "weight": 2, "hot_cold_degree": 1, "dry_moist_degree": -1},
            {"name": "myrobalan", "weight": 1, "hot_cold_degree": -1, "dry_moist_degree": 2},
        ],
        normalization="alkindi_parts",
    )
    assert mix.dry_moist is not None
    # Hot: 1*2 + 2*2 + 1*1 = 7; Cold: 1*1 + 2*1 + 1*2 = 5 -> ratio 7/5
    assert mix.hot_cold.ratio == Fraction(7, 5)
    # Dry: 1*2 + 2*1 + 1*4 = 8; Moist: 1*1 + 2*2 + 1*1 = 6 -> ratio 4/3
    assert mix.dry_moist.ratio == Fraction(4, 3)
    assert mix.dry_moist.dominant_quality == "dry"

    # Unit-mass mode on unequal degrees: (4/5 + 1/3) : (1/5 + 2/3) = 17/15 : 13/15 = 17/13
    um = iatro.alkindi_compound_mixture(
        [
            {"name": "hot2", "weight": 1, "hot_cold_degree": 2},
            {"name": "cold1", "weight": 1, "hot_cold_degree": -1},
        ],
        normalization="unit_mass",
    )
    assert um.hot_cold.ratio == Fraction(17, 13)


def test_alkindi_beyond_fourth_degree_and_errors() -> None:
    extreme = iatro.alkindi_degree_from_parts(32, 1)
    assert extreme.degree == 5
    assert extreme.exceeds_fourth_degree is True
    with pytest.raises(ValueError):
        iatro.alkindi_degree_from_parts(0, 1)
    with pytest.raises(ValueError):
        iatro.alkindi_degree_from_parts(1, -2)
    with pytest.raises(ValueError):
        iatro.alkindi_compound_mixture([])
    with pytest.raises(ValueError):
        iatro.alkindi_compound_mixture([{"name": "x", "weight": 1}], normalization="unknown")


# ---------------------------------------------------------------------------
# 3. Jabirian Mizan al-Huruf (1:3:5:8 = 17-Part Corpuscular Analysis)
# ---------------------------------------------------------------------------


def test_jabir_28_letters_and_magic_square_constants() -> None:
    assert len(iatro.JABIR_ABJAD_SEQUENCE) == 28
    assert len(iatro.JABIR_ELEMENTAL_LETTERS) == 28
    assert sum(iatro.JABIR_MARTABA_WEIGHTS) == 17 == iatro.JABIR_CANONICAL_BASE
    assert sum(iatro.JABIR_MAGIC_SQUARE_GNOMON) == 17
    assert iatro.JABIR_CANONICAL_BASE + iatro.JABIR_MAGIC_SQUARE_LETTERS_SUM == 45  # sum(1..9)

    for scheme in ("kraus", "elemental"):
        counts = {"Hot": 0, "Cold": 0, "Dry": 0, "Moist": 0}
        for ch in iatro.JABIR_ABJAD_SEQUENCE:
            counts[iatro.JABIR_ELEMENTAL_LETTERS[ch].quality_for(scheme)] += 1
        assert counts == {"Hot": 7, "Cold": 7, "Dry": 7, "Moist": 7}

    # Verify canonical Kraus abjad cycle: alif=Hot, ba=Cold, jim=Dry, dal=Moist
    assert iatro.JABIR_ELEMENTAL_LETTERS["ا"].quality_kraus == "Hot"
    assert iatro.JABIR_ELEMENTAL_LETTERS["ب"].quality_kraus == "Cold"
    assert iatro.JABIR_ELEMENTAL_LETTERS["ج"].quality_kraus == "Dry"
    assert iatro.JABIR_ELEMENTAL_LETTERS["د"].quality_kraus == "Moist"

    # Verify elemental cycle: alif=Hot, ba=Dry, jim=Cold, dal=Moist
    assert iatro.JABIR_ELEMENTAL_LETTERS["ب"].quality_elemental == "Dry"
    assert iatro.JABIR_ELEMENTAL_LETTERS["ج"].quality_elemental == "Cold"


def test_mizan_gold_dhahab_and_strip_al() -> None:
    res = iatro.analyze_mizan_word("ذهب")
    assert res.normalized_letters == ("ذ", "ه", "ب")
    # ذ=Hot(1), ه=Hot(3), ب=Cold(5) -> manifest Hot=4, Cold=5, total=9, deficit=8
    assert res.manifest == {
        "Hot": Fraction(4, 1),
        "Cold": Fraction(5, 1),
        "Dry": Fraction(0, 1),
        "Moist": Fraction(0, 1),
    }
    assert res.manifest_total == Fraction(9, 1)
    assert res.rank_deficit_to_base == Fraction(8, 1)
    assert res.manifest_total + res.rank_deficit_to_base == Fraction(17, 1)
    assert res.hot_cold_axis_total == Fraction(17, 1)
    assert res.dry_moist_axis_total == Fraction(17, 1)

    # Definite article strip_al=True yields identical result to bare root
    res_al = iatro.analyze_mizan_word("الذهب", strip_al=True)
    assert res_al.normalized_letters == res.normalized_letters
    assert res_al.manifest == res.manifest

    # Keeping definite article produces 5 letters (2 cycles -> base 34) and preserves conservation
    res_keep = iatro.analyze_mizan_word("الذهب", strip_al=False)
    assert len(res_keep.normalized_letters) == 5
    assert res_keep.base_total == Fraction(34, 1)
    assert res_keep.manifest_total + res_keep.rank_deficit_to_base == Fraction(34, 1)
    assert res_keep.hot_cold_axis_total == Fraction(34, 1)
    assert res_keep.dry_moist_axis_total == Fraction(34, 1)


def test_mizan_four_letter_metals_17_plus_17_conservation() -> None:
    # usrub (lead): أ=Hot(1), س=Dry(3), ر=Moist(5), ب=Cold(8) — all four qualities in one word!
    usrub = iatro.analyze_mizan_word("أسرب")
    assert usrub.manifest == {
        "Hot": Fraction(1, 1),
        "Dry": Fraction(3, 1),
        "Moist": Fraction(5, 1),
        "Cold": Fraction(8, 1),
    }
    assert usrub.manifest_total == Fraction(17, 1)
    assert usrub.latent_total == Fraction(17, 1)
    assert usrub.manifest_total + usrub.latent_total == Fraction(34, 1)
    assert usrub.hot_cold_axis_total == Fraction(17, 1)
    assert usrub.dry_moist_axis_total == Fraction(17, 1)

    # hadid (iron) and rasas (lead): 4 letters each
    for word in ("حديد", "رصاص"):
        res = iatro.analyze_mizan_word(word, deduplicate_repeats=False)
        assert res.manifest_total == Fraction(17, 1)
        assert res.latent_total == Fraction(17, 1)
        assert res.rank_deficit_to_base == Fraction(0, 1)
        assert res.hot_cold_axis_total == Fraction(17, 1)
        assert res.dry_moist_axis_total == Fraction(17, 1)

        # Deduplicating repeated letters (hadhf al-mukarrar): 3 unique letters -> 1+3+5=9, deficit=8
        dedup = iatro.analyze_mizan_word(word, deduplicate_repeats=True)
        assert len(dedup.normalized_letters) == 3
        assert dedup.manifest_total == Fraction(9, 1)
        assert dedup.rank_deficit_to_base == Fraction(8, 1)
        assert dedup.hot_cold_axis_total == Fraction(17, 1)
        assert dedup.dry_moist_axis_total == Fraction(17, 1)


def test_mizan_silver_fidda_ta_marbuta_and_diacritics() -> None:
    f_ha = iatro.analyze_mizan_word("فِضَّةٌ", ta_marbuta_as="ha")
    assert f_ha.normalized_letters == ("ف", "ض", "ه")
    # ف=Hot(1), ض=Cold(3), ه=Hot(5) -> Hot=6, Cold=3
    assert f_ha.manifest["Hot"] == Fraction(6, 1)
    assert f_ha.manifest["Cold"] == Fraction(3, 1)
    assert f_ha.manifest_total + f_ha.rank_deficit_to_base == Fraction(17, 1)

    f_ta = iatro.analyze_mizan_word("فضة", ta_marbuta_as="ta")
    assert f_ta.normalized_letters == ("ف", "ض", "ت")
    # ف=Hot(1), ض=Cold(3), ت=Cold(5) -> Hot=1, Cold=8
    assert f_ta.manifest["Hot"] == Fraction(1, 1)
    assert f_ta.manifest["Cold"] == Fraction(8, 1)


def test_mizan_scheme_selection_and_validation() -> None:
    k_res = iatro.analyze_mizan_word("ذهب", scheme="kraus")
    e_res = iatro.analyze_mizan_word("ذهب", scheme="elemental")
    assert k_res.manifest["Cold"] == Fraction(5, 1)
    assert e_res.manifest["Dry"] == Fraction(5, 1)
    assert e_res.manifest_total + e_res.rank_deficit_to_base == Fraction(17, 1)

    with pytest.raises(ValueError):
        iatro.analyze_mizan_word("ذهب", scheme="unknown")
    with pytest.raises(ValueError):
        iatro.analyze_mizan_word("   1234   ")
    with pytest.raises(ValueError):
        iatro.normalize_arabic_mizan("ذهب", ta_marbuta_as="invalid")


# ---------------------------------------------------------------------------
# 4. Classical Melothesia, Planetary Humors & Phlebotomia Safety Audit
# ---------------------------------------------------------------------------


def test_zodiacal_melothesia_all_12_signs_and_lookups() -> None:
    assert len(iatro.ZODIACAL_MELOTHESIA) == 12
    for idx, sign in enumerate(SIGNS):
        rec = iatro.zodiacal_melothesia(sign)
        assert rec.sign == sign
        assert rec.sign_index == idx
        assert rec.house_correspondence == idx + 1
        assert len(rec.body_parts) >= 2
        assert len(rec.contraindicated_veins) >= 1
        # Verify index, longitude, and lowercase lookups agree
        assert iatro.zodiacal_melothesia(idx) == rec
        assert iatro.zodiacal_melothesia(idx * 30.0 + 15.25) == rec
        assert iatro.zodiacal_melothesia(sign.lower()) == rec

    # Head-to-foot boundaries
    assert "head" in iatro.zodiacal_melothesia("Aries").body_parts
    assert "neck" in iatro.zodiacal_melothesia("Taurus").body_parts
    assert "heart" in iatro.zodiacal_melothesia("Leo").body_parts
    assert "knees" in iatro.zodiacal_melothesia("Capricorn").body_parts
    assert "feet" in iatro.zodiacal_melothesia("Pisces").body_parts
    # Glyph and Latin lookups
    assert iatro.zodiacal_melothesia("♈").sign == "Aries"
    assert iatro.zodiacal_melothesia("Scorpius").sign == "Scorpio"
    assert iatro.zodiacal_melothesia(375.0).sign == "Aries"

    with pytest.raises(ValueError):
        iatro.zodiacal_melothesia("Ophiuchus")
    with pytest.raises(TypeError):
        iatro.zodiacal_melothesia(True)  # type: ignore[arg-type]


def test_planetary_humors_ptolemy_iii12_and_magini_ii2() -> None:
    all_h = iatro.planetary_humors()
    assert isinstance(all_h, dict)
    assert set(all_h.keys()) == {"Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"}

    sat = iatro.planetary_humors("saturn")
    assert isinstance(sat, iatro.PlanetaryHumor)
    assert sat.temperament == "melancholic"
    assert "spleen" in sat.ptolemy_iii12_organs
    assert "bones" in sat.ptolemy_iii12_organs

    jup = iatro.planetary_humors("Jupiter")
    assert isinstance(jup, iatro.PlanetaryHumor)
    assert jup.temperament == "sanguine"
    assert "lungs" in jup.ptolemy_iii12_organs
    assert "liver" in jup.magini_1607_organs

    mars = iatro.planetary_humors("Mars")
    assert isinstance(mars, iatro.PlanetaryHumor)
    assert mars.temperament == "choleric"
    assert "left ear" in mars.ptolemy_iii12_organs

    with pytest.raises(ValueError):
        iatro.planetary_humors("Uranus")


def test_body_part_to_sign_aliases() -> None:
    checks = {
        "head": "Aries",
        "cephalic vein": "Aries",
        "neck": "Taurus",
        "basilic vein": "Gemini",
        "chest": "Cancer",
        "heart": "Leo",
        "intestines": "Virgo",
        "kidneys": "Libra",
        "genitals": "Scorpio",
        "thighs": "Sagittarius",
        "knees": "Capricorn",
        "saphenous vein": "Aquarius",
        "feet": "Pisces",
    }
    for part, expected_sign in checks.items():
        assert iatro.body_part_to_sign(part) == expected_sign
    with pytest.raises(ValueError):
        iatro.body_part_to_sign("nonexistent_organ")


def test_phlebotomy_lunar_sign_prohibition_across_all_12_signs() -> None:
    # Sample a full sidereal month in 2025 to hit every single zodiacal sign
    base = julday(2025, 3, 1, 0.0, calendar="gregorian")
    seen_signs: dict[str, float] = {}
    for step in range(120):
        t = base + step * 0.25
        s = sign_name(planet_state(t, "Moon").lon)
        if s not in seen_signs:
            seen_signs[s] = t
        if len(seen_signs) == 12:
            break
    assert len(seen_signs) == 12

    for sign, t in seen_signs.items():
        rec = iatro.ZODIACAL_MELOTHESIA[sign]
        target_part = rec.body_parts[0]
        audit_same = iatro.phlebotomy_safety_audit(t, target_part)
        assert audit_same.moon_sign == sign
        assert audit_same.target_sign == sign
        assert audit_same.moon_sign_contraindicated is True
        assert audit_same.verdict == "contraindicated"

        # Opposite sign's body part is NOT ruled by the Moon's current sign
        opp_sign = SIGNS[(rec.sign_index + 6) % 12]
        opp_part = iatro.ZODIACAL_MELOTHESIA[opp_sign].body_parts[0]
        audit_opp = iatro.phlebotomy_safety_audit(t, opp_part)
        assert audit_opp.moon_sign_contraindicated is False


def test_phlebotomy_malefic_affliction_and_age_quarter_rules() -> None:
    # Locate an exact Moon-Saturn conjunction in 2025
    t = julday(2025, 1, 1, 0.0, calendar="gregorian")
    conj_jd = None
    for step in range(280):
        cand = t + step * 0.1
        m = planet_state(cand, "Moon").lon
        sat = planet_state(cand, "Saturn").lon
        if abs(signed_diff(m, sat)) < 1.5:
            conj_jd = cand
            break
    assert conj_jd is not None

    # Pick a body part outside Moon's sign so contraindication comes strictly from Saturn
    m_sign = sign_name(planet_state(conj_jd, "Moon").lon)
    other_sign = SIGNS[(SIGNS.index(m_sign) + 3) % 12]
    other_part = iatro.ZODIACAL_MELOTHESIA[other_sign].body_parts[0]

    audit_sat = iatro.phlebotomy_safety_audit(conj_jd, other_part)
    assert audit_sat.moon_sign_contraindicated is False
    assert any("Saturn" in w for w in audit_sat.malefic_warnings)
    assert audit_sat.verdict == "contraindicated"

    # Find a clean instant unafflicted by Saturn, Mars, or Nodes to test age-quarter match/mismatch
    clean_jd = None
    for step in range(400):
        cand = t + step * 0.1
        ms = sign_name(planet_state(cand, "Moon").lon)
        safe_sign = SIGNS[(SIGNS.index(ms) + 4) % 12]
        safe_part = iatro.ZODIACAL_MELOTHESIA[safe_sign].body_parts[0]
        res = iatro.phlebotomy_safety_audit(cand, safe_part)
        if res.verdict == "favorable":
            clean_jd = (cand, safe_part, res.recommended_age_group)
            break
    assert clean_jd is not None
    c_jd, c_part, c_age = clean_jd

    matched = iatro.phlebotomy_safety_audit(c_jd, c_part, patient_age_group=c_age)
    assert matched.age_quarter_match is True
    assert matched.verdict == "favorable"

    wrong_age = "elderly" if c_age != "elderly" else "youth"
    mismatched = iatro.phlebotomy_safety_audit(c_jd, c_part, patient_age_group=wrong_age)
    assert mismatched.age_quarter_match is False
    assert mismatched.verdict == "caution"

    with pytest.raises(ValueError):
        iatro.phlebotomy_safety_audit(c_jd, c_part, patient_age_group="infant")


# ---------------------------------------------------------------------------
# 5. Extended Edge-Case, Conservation & Primary-Source Parity Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("station_idx", range(8))
def test_magini_1606_each_printed_octant_individually(station_idx: int) -> None:
    bm = iatro.get_magini_benchmark("magini_1607_book1_1606_jan_01")
    ps = bm.printed_stations[station_idx]
    sched = iatro.compute_magini_dies_critici(bm.jd_onset, tz_hours=bm.east_lon_deg / 15.0)
    by_arc = {s.arc_deg: s for s in sched.stations}
    st = by_arc[ps.arc_deg]
    diff_hours = abs(st.days_true - ps.printed_elapsed_days) * 24.0
    assert diff_hours < 2.2, f"1606-01-01 {ps.arc_deg}° diff {diff_hours:.2f}h"


def test_magini_galen_26d22h30m_variant_and_custom_month() -> None:
    jd = julday(1606, 1, 1, 11.244, calendar="gregorian")
    s_default = iatro.compute_magini_dies_critici(jd)
    s_alt = iatro.compute_magini_dies_critici(jd, galen_month_days=iatro.GALEN_MEDICINAL_MONTH_26D22H30M_DAYS)
    for a, b in zip(s_default.stations, s_alt.stations):
        assert math.isclose(a.days_galen_26d22h30m, b.days_galen, abs_tol=1e-12)
        assert math.isclose(a.shift_vs_galen_26d22h30m_hours, b.shift_vs_galen_hours, abs_tol=1e-9)
    # 30-minute difference at full lunar return (station 16)
    assert math.isclose(
        (s_alt.stations[-1].days_galen - s_default.stations[-1].days_galen) * 24.0,
        0.5,
        abs_tol=1e-9,
    )


def test_magini_radical_aspects_on_scappi_1592_t_square() -> None:
    bm = iatro.get_magini_benchmark("magini_1607_obs22_scappi_1592")
    sched = iatro.compute_magini_dies_critici(bm.jd_onset, tz_hours=bm.east_lon_deg / 15.0)
    # At 90° square (station 4), Moon in Capricorn 4° squares radical Sun (Aries 7°) and opposes radical Saturn (Cancer 6°)
    st90 = sched.stations[3]
    assert any(a.target_planet == "Sun" and a.aspect == "square" for a in st90.radical_aspects)
    assert any(a.target_planet == "Saturn" and a.aspect == "opposition" for a in st90.radical_aspects)
    assert st90.malefic_count >= 1


def test_magini_benchmark_catalog_complete_and_verifiable() -> None:
    assert len(iatro.MAGINI_1607_BENCHMARKS) == 4
    ids = [b.benchmark_id for b in iatro.MAGINI_1607_BENCHMARKS]
    assert len(ids) == len(set(ids))
    for bm in iatro.MAGINI_1607_BENCHMARKS:
        assert bm.pdf_page in (96, 97, 206, 210)
        ver = iatro.verify_magini_benchmark(bm.benchmark_id)
        assert abs(ver.moon_onset_diff_deg) < 1.0


def test_alkindi_hot_cold_inversion_and_dry_moist_labels() -> None:
    hot = iatro.alkindi_degree_from_parts(7, 2)
    cold = iatro.alkindi_degree_from_parts(2, 7)
    assert math.isclose(hot.signed_log2_degree, -cold.signed_log2_degree, abs_tol=1e-12)
    assert hot.degree == cold.degree == 2
    assert hot.sub_degree == cold.sub_degree == "fine"
    assert hot.dominant_ratio == cold.dominant_ratio == Fraction(7, 2)

    dry = iatro.alkindi_degree_from_parts("8", Fraction(1, 1), positive_label="dry", negative_label="moist")
    assert dry.dominant_quality == "dry"
    assert dry.degree == 3
    assert dry.ratio == Fraction(8, 1)


def test_alkindi_subdegree_monotonicity_and_temperate_dilution() -> None:
    vals = []
    for sd in ("inizio", "medio", "fine"):
        m = iatro.alkindi_compound_mixture([{"name": "herb", "weight": 1, "hot_cold_degree": 2, "hot_cold_sub_degree": sd}])
        vals.append(m.hot_cold.signed_log2_degree)
    assert vals[0] < vals[1] < vals[2]
    assert math.isclose(vals[0], 4.0 / 3.0, abs_tol=1e-5)
    assert math.isclose(vals[1], 5.0 / 3.0, abs_tol=1e-5)
    assert math.isclose(vals[2], 2.0, abs_tol=1e-12)

    # Diluting a 3rd-degree hot simple with Temperate (1:1) shrinks degree toward 0 without flipping sign
    pure = iatro.alkindi_compound_mixture([{"name": "hot3", "weight": 1, "hot_cold_degree": 3}])
    diluted = iatro.alkindi_compound_mixture(
        [
            {"name": "hot3", "weight": 1, "hot_cold_degree": 3},
            {"name": "water", "weight": 4, "hot_cold_degree": 0},
        ]
    )
    assert 0.0 < diluted.hot_cold.signed_log2_degree < pure.hot_cold.signed_log2_degree
    assert diluted.hot_cold.dominant_quality == "hot"

    with pytest.raises(ValueError):
        iatro.alkindi_compound_mixture([{"name": "bad", "weight": 0, "hot_cold_degree": 1}])


@pytest.mark.parametrize("metal_key", sorted(iatro.JABIR_METAL_BENCHMARKS.keys()))
def test_mizan_all_seven_classical_metals_conserve_17(metal_key: str) -> None:
    meta = iatro.JABIR_METAL_BENCHMARKS[metal_key]
    bare = iatro.analyze_mizan_word(meta["arabic"], strip_al=True)
    with_al = iatro.analyze_mizan_word(meta["with_al"], strip_al=True)
    assert bare.normalized_letters == with_al.normalized_letters
    assert bare.manifest == with_al.manifest
    assert bare.manifest_total + bare.rank_deficit_to_base == bare.base_total
    assert bare.hot_cold_axis_total == bare.base_total
    assert bare.dry_moist_axis_total == bare.base_total
    if len(bare.normalized_letters) == 4:
        assert bare.manifest_total == Fraction(17, 1)
        assert bare.latent_total == Fraction(17, 1)


def test_mizan_short_roots_abjad_values_and_alkindi_bridge() -> None:
    # Single-letter and two-letter roots conserve 17
    one = iatro.analyze_mizan_word("ا")
    assert one.manifest_total == Fraction(1, 1)
    assert one.rank_deficit_to_base == Fraction(16, 1)
    two = iatro.analyze_mizan_word("دم")
    assert two.manifest_total == Fraction(4, 1)
    assert two.rank_deficit_to_base == Fraction(13, 1)

    # Check standard Eastern abjad numerical milestones across the 28-letter table
    assert iatro.JABIR_ELEMENTAL_LETTERS["ا"].abjad_value == 1
    assert iatro.JABIR_ELEMENTAL_LETTERS["ي"].abjad_value == 10
    assert iatro.JABIR_ELEMENTAL_LETTERS["ق"].abjad_value == 100
    assert iatro.JABIR_ELEMENTAL_LETTERS["غ"].abjad_value == 1000

    # Hamza and alif-maqsura normalization
    assert iatro.normalize_arabic_mizan("أُإِآـؤئى", strip_al=False) == ("ا", "ا", "ا", "و", "ي", "ي")

    # Bridge Jabirian manifest Hot:Cold for gold (4:5) into al-Kindi's logarithmic degree
    gold = iatro.analyze_mizan_word("ذهب")
    kindi = iatro.alkindi_degree_from_parts(gold.manifest["Hot"], gold.manifest["Cold"])
    assert kindi.dominant_quality == "cold"
    assert (kindi.degree, kindi.sub_degree) == (1, "inizio")


def test_melothesia_element_humor_quadruplicities() -> None:
    by_el: dict[str, list[str]] = {}
    by_hum: dict[str, list[str]] = {}
    for s, rec in iatro.ZODIACAL_MELOTHESIA.items():
        by_el.setdefault(rec.element, []).append(s)
        by_hum.setdefault(rec.humor, []).append(s)
    assert {k: len(v) for k, v in by_el.items()} == {"Fire": 3, "Earth": 3, "Air": 3, "Water": 3}
    assert {k: len(v) for k, v in by_hum.items()} == {
        "choleric": 3,
        "melancholic": 3,
        "sanguine": 3,
        "phlegmatic": 3,
    }


def test_phlebotomy_asymmetric_square_orb_and_node_affliction() -> None:
    # Find an exact Moon-Saturn left square (Moon = Saturn + 90°) in 2025
    t0 = julday(2025, 1, 1, 0.0, calendar="gregorian")
    sq_jd = None
    for step in range(400):
        cand = t0 + step * 0.1
        m = planet_state(cand, "Moon").lon
        sat = planet_state(cand, "Saturn").lon
        if abs(signed_diff(m, norm360(sat + 90.0))) < 0.8:
            sq_jd = cand
            break
    assert sq_jd is not None

    # ~10° before exact square (~0.75d earlier): inside Magini's 12° applying square orb
    jd_app = sq_jd - 0.75
    app_audit = iatro.phlebotomy_safety_audit(jd_app, "head")
    assert any("square Saturn (applying" in w for w in app_audit.malefic_warnings)

    # ~10° after exact square (~0.75d later): outside Magini's 8° separating square orb
    jd_sep = sq_jd + 0.75
    sep_audit = iatro.phlebotomy_safety_audit(jd_sep, "head")
    assert not any("square Saturn" in w for w in sep_audit.malefic_warnings)

    # Find Moon conjunction North Node in 2025 -> triggers malefic warning
    node_jd = None
    for step in range(400):
        cand = t0 + step * 0.1
        if abs(signed_diff(planet_state(cand, "Moon").lon, planet_state(cand, "MeanNode").lon)) < 2.0:
            node_jd = cand
            break
    assert node_jd is not None
    node_audit = iatro.phlebotomy_safety_audit(node_jd, "heart")
    assert any("NorthNode" in w for w in node_audit.malefic_warnings)


def test_phlebotomy_all_four_lunar_quarters_and_benefic_support() -> None:
    t0 = julday(2025, 1, 1, 0.0, calendar="gregorian")
    seen_quarters: dict[int, str] = {}
    saw_benefic = False
    for step in range(150):
        cand = t0 + step * 0.2
        res = iatro.phlebotomy_safety_audit(cand, "head")
        seen_quarters[res.lunar_quarter] = res.recommended_age_group
        if res.benefic_supports:
            saw_benefic = True
    assert seen_quarters == {1: "youth", 2: "young_adult", 3: "mature", 4: "elderly"}
    assert saw_benefic is True

