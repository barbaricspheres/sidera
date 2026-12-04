"""Independent philological, mathematical, and boundary edge-case tests for Sidera v0.2.

Covers:
  - All 180 diurnal bound entries + 60 nocturnal Chaldean entries (bounds.py)
  - Planetary 360° bound totals (Egyptian/Ptolemaic 57/79/66/82/76; Chaldean day 78/72/69/75/66 & night 66/72/69/75/78)
  - Boll-Boer / Hubner Teubner Ptolemaic bounds vs. Robbins (Vat. gr. 1453) divergences
  - Sign/bound transitions at 0.0°, 29.999°, 359.999°, 360.0°, and IEEE-754 -1e-16 wraparound
  - Domiciles, exaltations, Dorothean / Ptolemaic (Tetrabiblos I.18) / Lilly triplicities, whole-sign houses, sect
  - Hermetic Lots day/night reversal verified against Paulus Alexandrinus Ch. 23 worked illustration
  - Greek Milesian (stigma/digamma/st, 0..59, ordinal arcs) & Medieval Latin (subtractive + additive iiii/viiii)
  - Strict neighbor graph symmetry across 0..29 and 0..59 (Greek, Latin) and core Arabic Abjad symmetry
  - Circular wrap-around safety on audit_horoscope near ±180°, cazimi 17′ orb, and Heilen (2017) Seyrig Gem
"""

from __future__ import annotations

import math
import pytest

from sidera.bounds import (
    BOUND_TABLES,
    CHALDEAN_BOUNDS,
    CHALDEAN_BOUNDS_NIGHT,
    DOMICILE_LORDS,
    EGYPTIAN_BOUNDS,
    EXALTATION_BY_SIGN,
    PTOLEMAIC_BOUNDS,
    BoundSystem,
    bound_at,
    domicile_lord,
    is_day_chart,
    triplicity_lords,
    whole_sign_house,
)
from sidera.core import norm360, parse_lon, signed_diff
from sidera.ephem import SEVEN_CLASSICAL, all_planets, julday
from sidera.horoscopes import (
    ANCIENT_CITIES,
    audit_benchmark,
    audit_horoscope,
    compute_lots,
    rising_times_clime,
    visibility_phase,
)
from sidera.paleography import (
    greek_decode,
    greek_encode,
    greek_neighbors,
    latin_roman_neighbors,
    ordinal_degree_interval,
    paleographic_neighbors,
    roman_decode,
    roman_encode,
)

FIVE_NON_LUMINARIES = {"Saturn", "Jupiter", "Mars", "Venus", "Mercury"}


def _planetary_totals(table: tuple[tuple[tuple[int, str], ...], ...]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for sign_bounds in table:
        prev = 0
        for end_deg, lord in sign_bounds:
            assert end_deg > prev, f"Non-increasing bound end {end_deg} <= {prev}"
            totals[lord] = totals.get(lord, 0) + (end_deg - prev)
            prev = end_deg
        assert prev == 30
    return totals


# ---------------------------------------------------------------------------
# 1. Bound tables (all 180 + 60 nocturnal Chaldean spans) & transitions
# ---------------------------------------------------------------------------


def test_all_bound_tables_structure_and_exact_360_planetary_totals():
    for table in (EGYPTIAN_BOUNDS, PTOLEMAIC_BOUNDS, CHALDEAN_BOUNDS, CHALDEAN_BOUNDS_NIGHT):
        assert len(table) == 12
        for sign_bounds in table:
            assert len(sign_bounds) == 5
            assert sign_bounds[-1][0] == 30
            assert {lord for _, lord in sign_bounds} == FIVE_NON_LUMINARIES

    # Egyptian canonical totals (Tetrabiblos I.20 postscript: 57 + 79 + 66 + 82 + 76 = 360)
    eg_tot = _planetary_totals(EGYPTIAN_BOUNDS)
    assert eg_tot == {"Saturn": 57, "Jupiter": 79, "Mars": 66, "Venus": 82, "Mercury": 76}
    assert sum(eg_tot.values()) == 360

    # Ptolemaic Boll-Boer / Hubner Teubner critical text totals (Tetrabiblos I.21: identical 360° sum)
    pt_tot = _planetary_totals(PTOLEMAIC_BOUNDS)
    assert pt_tot == {"Saturn": 57, "Jupiter": 79, "Mars": 66, "Venus": 82, "Mercury": 76}
    assert sum(pt_tot.values()) == 360

    # Chaldean diurnal totals (Tetrabiblos I.21: Sat 78, Ven 75, Jup 72, Mar 69, Mer 66 = 360)
    ch_day = _planetary_totals(CHALDEAN_BOUNDS)
    assert ch_day == {"Saturn": 78, "Venus": 75, "Jupiter": 72, "Mars": 69, "Mercury": 66}
    assert sum(ch_day.values()) == 360

    # Chaldean nocturnal totals (Tetrabiblos I.21: Mer 78, Ven 75, Jup 72, Mar 69, Sat 66 = 360)
    ch_night = _planetary_totals(CHALDEAN_BOUNDS_NIGHT)
    assert ch_night == {"Mercury": 78, "Venus": 75, "Jupiter": 72, "Mars": 69, "Saturn": 66}
    assert sum(ch_night.values()) == 360


def test_ptolemaic_bounds_follow_boll_boer_hubner_teubner_not_robbins():
    # Six diagnostic sign positions where Boll-Boer/Hubner diverges from Robbins 1940 (Vat. gr. 1453)
    assert bound_at(parse_lon("25° Taurus 00'"), BoundSystem.PTOLEMAIC).lord == "Saturn"      # Teubner Sat 22-26 (Robbins Sat 22-24)
    assert bound_at(parse_lon("2° Leo 00'"), BoundSystem.PTOLEMAIC).lord == "Saturn"          # Teubner Sat 0-6 per I.21 rule (Robbins Jup)
    assert bound_at(parse_lon("15° Libra 00'"), BoundSystem.PTOLEMAIC).lord == "Jupiter"      # Teubner Jup 11-19 (Robbins Mer 11-16)
    assert bound_at(parse_lon("10° Scorpio 00'"), BoundSystem.PTOLEMAIC).lord == "Jupiter"    # Teubner Jup 6-14 (Robbins Ven 6-13)
    assert bound_at(parse_lon("22° Capricorn 00'"), BoundSystem.PTOLEMAIC).lord == "Mars"     # Teubner Mar 19-25 (Robbins Sat 19-25)
    assert bound_at(parse_lon("25°30' Pisces"), BoundSystem.PTOLEMAIC).lord == "Mars"         # Teubner Mar 20-26 (Robbins Sat 25-30)


def test_chaldean_day_night_swap_and_bound_boundary_transitions():
    # Aries 15°-21°: Saturn by day, Mercury by night; Aries 21°-26°: Mercury by day, Saturn by night
    assert bound_at(17.0, BoundSystem.CHALDEAN, is_day=True).lord == "Saturn"
    assert bound_at(17.0, BoundSystem.CHALDEAN, is_day=False).lord == "Mercury"
    assert bound_at(23.0, BoundSystem.CHALDEAN, is_day=True).lord == "Mercury"
    assert bound_at(23.0, BoundSystem.CHALDEAN, is_day=False).lord == "Saturn"

    # Half-open boundary transitions at 0.0°, exact inner edge, 29.999°, 359.999°, 360.0°, and -1e-16
    assert bound_at(0.0, BoundSystem.EGYPTIAN).lord == "Jupiter"
    assert bound_at(5.999999, BoundSystem.EGYPTIAN).lord == "Jupiter"
    assert bound_at(6.0, BoundSystem.EGYPTIAN).lord == "Venus"
    assert bound_at(29.999, BoundSystem.EGYPTIAN).lord == "Saturn"
    assert bound_at(29.999, BoundSystem.EGYPTIAN).sign_name == "Aries"
    assert bound_at(30.0, BoundSystem.EGYPTIAN).sign_name == "Taurus"
    assert bound_at(30.0, BoundSystem.EGYPTIAN).lord == "Venus"
    assert bound_at(359.999, BoundSystem.EGYPTIAN).sign_name == "Pisces"
    assert bound_at(359.999, BoundSystem.EGYPTIAN).lord == "Saturn"
    assert bound_at(360.0, BoundSystem.EGYPTIAN).sign_name == "Aries"
    assert bound_at(360.0, BoundSystem.EGYPTIAN).lord == "Jupiter"

    # IEEE-754 edge case: (-1e-16) % 360.0 == 360.0 must wrap safely to 0° Aries (no IndexError)
    b_neg_eps = bound_at(-1e-16, BoundSystem.EGYPTIAN)
    assert (b_neg_eps.sign_index, b_neg_eps.lord) == (0, "Jupiter")
    assert domicile_lord(-1e-16) == "Mars"
    assert whole_sign_house(-1e-16, 0.0) == 1

    # Non-finite values rejected cleanly
    with pytest.raises(ValueError):
        bound_at(float("nan"))
    with pytest.raises(ValueError):
        bound_at(float("inf"))


def test_antigonus_l40_ordinal_degree_bound_agreement():
    # Antigonus L 40 (Hephaistio II.18) places Mercury "around 6 degrees of Aries, in the bounds of Zeus".
    # Under ancient Greek ordinal counting, the 6th degree is the arc [5°, 6°), inside Jupiter's 0°–6° bound.
    lo, hi = ordinal_degree_interval(6)
    assert (lo, hi) == (5, 6)
    assert bound_at(0.5 * (lo + hi), BoundSystem.EGYPTIAN).lord == "Jupiter"
    # Continuous cardinal 6°00′ begins Venus's [6°, 12°) bound
    assert bound_at(6.0, BoundSystem.EGYPTIAN).lord == "Venus"


# ---------------------------------------------------------------------------
# 2. Dignities, triplicities, whole-sign houses, sect, and Hermetic Lots
# ---------------------------------------------------------------------------


def test_domiciles_exaltations_triplicities_houses_and_sect():
    assert len(DOMICILE_LORDS) == 12
    for s_idx, expected in enumerate(DOMICILE_LORDS):
        assert domicile_lord(s_idx * 30.0) == expected
        assert domicile_lord(s_idx * 30.0 + 29.999) == expected

    assert EXALTATION_BY_SIGN == {
        0: ("Sun", 19),
        1: ("Moon", 3),
        3: ("Jupiter", 15),
        5: ("Mercury", 15),
        6: ("Saturn", 21),
        9: ("Mars", 28),
        11: ("Venus", 27),
    }

    # Dorothean vs. Ptolemaic (Tetrabiblos I.18) vs. Lilly (1647) triplicities
    assert triplicity_lords(10.0, is_day=True, system="dorothean") == ("Sun", "Jupiter", "Saturn")
    assert triplicity_lords(10.0, is_day=False, system="dorothean") == ("Jupiter", "Sun", "Saturn")
    assert triplicity_lords(100.0, is_day=True, system="dorothean") == ("Venus", "Mars", "Moon")
    assert triplicity_lords(100.0, is_day=False, system="dorothean") == ("Mars", "Venus", "Moon")

    # Tetrabiblos I.18 Water triplicity: Mars primary + Venus day co-ruler / Moon night co-ruler
    assert triplicity_lords(100.0, is_day=True, system="ptolemaic") == ("Mars", "Venus")
    assert triplicity_lords(100.0, is_day=False, system="ptolemaic") == ("Mars", "Moon")
    assert triplicity_lords(100.0, is_day=True, system="lilly") == ("Mars",)
    assert triplicity_lords(100.0, is_day=False, system="lilly") == ("Mars",)
    with pytest.raises(ValueError):
        triplicity_lords(10.0, is_day=True, system="unknown_tradition")

    # Whole-sign houses including 0°/29.999° transitions and Pisces -> Aries wraparound
    assert whole_sign_house(parse_lon("0° Aquarius 00'"), parse_lon("29° Aquarius 59'")) == 1
    assert whole_sign_house(parse_lon("29° Capricorn 59'"), parse_lon("1° Aquarius 00'")) == 12
    assert whole_sign_house(parse_lon("0° Aries 00'"), parse_lon("1° Aquarius 00'")) == 3
    assert whole_sign_house(parse_lon("22° Scorpio 00'"), parse_lon("1° Aquarius 00'")) == 10

    # Sect near ASC and DSC boundaries
    asc = 301.0  # 1° Aquarius (DSC = 121.0 = 1° Leo)
    assert is_day_chart(300.0, asc) is True    # 1° above ASC (12th house, just risen)
    assert is_day_chart(302.0, asc) is False   # 1° below ASC (1st house, pre-dawn)
    assert is_day_chart(122.0, asc) is True    # 1° above DSC (7th house, about to set)
    assert is_day_chart(120.0, asc) is False   # 1° below DSC (6th house, just set)
    assert is_day_chart(308.0, 301.0) is False # Hadrian L 76: Sun 8° Aqr below ASC 1° Aqr (nocturnal)
    assert is_day_chart(19.0, 114.0) is True   # Antigonus L 40: Sun 19° Ari above ASC 24° Cnc (diurnal)


def test_hermetic_lots_paulus_alexandrinus_worked_example_and_reversal():
    # Paulus Alexandrinus, Introductory Matters Ch. 23 worked diurnal example:
    # Sun = 29° Pisces (359°), Moon = 29° Aquarius (329°), ASC = 11° Leo (131°), Venus = 15° Aquarius (315°)
    # Expected: Fortune = 11° Cancer (101°), Spirit = 11° Virgo (161°), Eros = 15° Capricorn (285°)
    asc = parse_lon("11° Leo 00'")
    sun = parse_lon("29° Pisces 00'")
    moon = parse_lon("29° Aquarius 00'")
    planets = {
        "Venus": parse_lon("15° Aquarius 00'"),
        "Mercury": parse_lon("20° Pisces 00'"),
        "Mars": parse_lon("5° Aries 00'"),
        "Jupiter": parse_lon("10° Taurus 00'"),
        "Saturn": parse_lon("15° Gemini 00'"),
    }
    day_lots = {lot.name: lot.lon_deg for lot in compute_lots(asc, sun, moon, is_day=True, planets=planets)}
    night_lots = {lot.name: lot.lon_deg for lot in compute_lots(asc, sun, moon, is_day=False, planets=planets)}

    assert abs(signed_diff(day_lots["Fortune (Valens/Paulus)"], parse_lon("11° Cancer 00'"))) < 1e-9
    assert abs(signed_diff(day_lots["Spirit (Valens/Paulus)"], parse_lon("11° Virgo 00'"))) < 1e-9
    assert abs(signed_diff(day_lots["Eros (Hermetic)"], parse_lon("15° Capricorn 00'"))) < 1e-9

    # Day/night reversal swaps Fortune and Spirit exactly while Ptolemy unreversed Fortune stays fixed
    assert abs(signed_diff(night_lots["Fortune (Valens/Paulus)"], day_lots["Spirit (Valens/Paulus)"])) < 1e-9
    assert abs(signed_diff(night_lots["Spirit (Valens/Paulus)"], day_lots["Fortune (Valens/Paulus)"])) < 1e-9
    assert abs(signed_diff(night_lots["Fortune (Ptolemy unreversed)"], day_lots["Fortune (Ptolemy unreversed)"])) < 1e-9
    assert len(day_lots) == 8  # 3 core + 5 remaining Hermetic lots


# ---------------------------------------------------------------------------
# 3. Greek Milesian, Medieval Latin Roman, and Arabic Abjad paleography
# ---------------------------------------------------------------------------


def test_greek_and_latin_encoding_decoding_and_boundaries():
    # Complete 0..59 round-trip for Greek (stigma, digamma, στ) and Latin (subtractive & medieval additive)
    for v in range(60):
        assert greek_decode(greek_encode(v, six_glyph="stigma")) == v
        assert greek_decode(greek_encode(v, six_glyph="digamma")) == v
        assert greek_decode(greek_encode(v, six_glyph="st")) == v
        assert roman_decode(roman_encode(v, medieval_lower=True, additive=False)) == v
        assert roman_decode(roman_encode(v, medieval_lower=False, additive=True)) == v

    # Explicit 6-glyph variants and 10+unit combinations
    assert greek_encode(6, six_glyph="stigma") == "ϛʹ"
    assert greek_encode(6, six_glyph="digamma") == "ϝʹ"
    assert greek_encode(6, six_glyph="st") == "στʹ"
    assert greek_encode(16, six_glyph="digamma") == "ιϝʹ"
    assert greek_encode(26, six_glyph="st") == "κστʹ"
    assert [greek_encode(v) for v in range(11, 20)] == ["ιαʹ", "ιβʹ", "ιγʹ", "ιδʹ", "ιεʹ", "ιϛʹ", "ιζʹ", "ιηʹ", "ιθʹ"]
    assert [greek_encode(v) for v in range(21, 30)] == ["καʹ", "κβʹ", "κγʹ", "κδʹ", "κεʹ", "κϛʹ", "κζʹ", "κηʹ", "κθʹ"]
    assert greek_encode(59) == "νθʹ"

    # Medieval Latin additive forms & final minim lengthening (j)
    assert roman_encode(4, additive=True) == "iiii"
    assert roman_encode(9, additive=True) == "viiii"
    assert roman_encode(14, additive=True) == "xiiii"
    assert roman_encode(19, additive=True) == "xviiii"
    assert roman_encode(24, additive=True) == "xxiiii"
    assert roman_encode(29, additive=True) == "xxviiii"
    assert roman_encode(40, additive=True) == "xxxx"
    assert roman_encode(59, additive=True) == "lviiii"
    assert roman_decode("iiij") == 4
    assert roman_decode("viiij") == 9
    assert roman_decode("xiiij") == 14
    assert roman_decode("nihil") == 0

    # Invalid / out-of-range inputs rejected (including Heilen 2017 Palestrina gem corruption ΒΑ)
    for bad in (-1, 60):
        with pytest.raises(ValueError):
            greek_encode(bad)
        with pytest.raises(ValueError):
            roman_encode(bad)
    for bad_gr in ("", "ΒΑ", "ξ", "αα", "οα"):
        with pytest.raises(ValueError):
            greek_decode(bad_gr)
    for bad_la in ("", "lx", "ic", "vx", "zzzz"):
        with pytest.raises(ValueError):
            roman_decode(bad_la)
    for bad_ord in (0, 31):
        with pytest.raises(ValueError):
            ordinal_degree_interval(bad_ord)


def test_paleographic_neighbor_symmetry_and_boundary_safety():
    # Regression guard: latin_roman_neighbors(59, max_val=59) must not overflow roman_encode(61)
    nbs_59 = latin_roman_neighbors(59, max_val=59)
    assert all(0 <= s.candidate <= 59 and s.candidate != 59 for s in nbs_59)
    assert 58 in {s.candidate for s in nbs_59}

    # Regression guard: Greek zero omicron ο ↔ θ must NOT fire on tens 10/20/30/40/50
    assert 9 in {s.candidate for s in greek_neighbors(0, max_val=59)}
    assert 0 in {s.candidate for s in greek_neighbors(9, max_val=59)}
    for tens in (10, 20, 30, 40, 50):
        cands = {s.candidate for s in greek_neighbors(tens, max_val=59)}
        assert (tens + 9) not in cands, f"Bogus zero-omicron slip {tens} -> {tens + 9} fired"

    # Regression guard: Medieval additive notation noted on minim slips touching 4/9/14/19/24/29
    nbs_4 = {s.candidate: s for s in latin_roman_neighbors(4, max_val=29)}
    assert "iiii" in nbs_4[3].mechanism
    nbs_9 = {s.candidate: s for s in latin_roman_neighbors(9, max_val=29)}
    assert "viiii" in nbs_9[8].mechanism

    # Strict full-graph symmetry for Greek and Latin across both 0..29 and 0..59
    for max_val in (29, 59):
        for fn in (greek_neighbors, latin_roman_neighbors):
            adj = {v: {s.candidate for s in fn(v, max_val=max_val)} for v in range(max_val + 1)}
            for a, nbrs in adj.items():
                assert a not in nbrs
                assert all(0 <= b <= max_val for b in nbrs)
                for b in nbrs:
                    assert a in adj[b], f"{fn.__name__}(max={max_val}) asymmetric edge {a} -> {b}"

    # Core Arabic Abjad rasm & cursive symmetry via unified paleographic_neighbors
    core_arabic_pairs = [(3, 8), (13, 18), (4, 7), (14, 17), (24, 27), (6, 7), (4, 6), (20, 30), (10, 50), (0, 5)]
    for a, b in core_arabic_pairs:
        a_nbs = {s.candidate for s in paleographic_neighbors(a, script="arabic", max_val=59)}
        b_nbs = {s.candidate for s in paleographic_neighbors(b, script="arabic", max_val=59)}
        assert b in a_nbs and a in b_nbs, f"Arabic Abjad pair {a} <-> {b} not symmetric"


# ---------------------------------------------------------------------------
# 4. Horoscope forensics: circular wrap-around, cazimi orb, sect, Seyrig Gem
# ---------------------------------------------------------------------------


def test_audit_horoscope_circular_wraparound_near_180():
    # Even-count (6 planets) opposite-sign shift straddling ±180°: linear median/mean fail to 0.0°!
    jd = julday(150, 6, 15, 12.0, calendar="julian")
    sky = all_planets(jd, zodiac="tropical", include_nodes=False)
    offsets_even = {
        "Sun": 179.0,
        "Moon": 179.5,
        "Mercury": -179.5,
        "Venus": -179.0,
        "Mars": 178.5,
        "Jupiter": -178.5,
    }
    text_even = {b: norm360(sky[b].lon + off) for b, off in offsets_even.items()}
    rep_even = audit_horoscope("Synthetic 180° Inversion (even)", jd, text_even, script="greek")
    assert abs(signed_diff(rep_even.median_shift_deg, 180.0)) < 1e-6
    assert abs(signed_diff(rep_even.mean_shift_deg, 180.0)) < 1e-6
    assert rep_even.rms_after_median_shift_deg < 1.2

    # Odd-count (7 planets) straddling ±180° WITH a rogue outlier near 0°:
    # Linear median would collapse to +5.0°; circular median must stay near +179.5°.
    offsets_outlier = dict(offsets_even)
    offsets_outlier["Saturn"] = 5.0
    text_outlier = {b: norm360(sky[b].lon + off) for b, off in offsets_outlier.items()}
    rep_out = audit_horoscope("Synthetic 180° + Outlier", jd, text_outlier, script="greek")
    assert abs(signed_diff(rep_out.median_shift_deg, 179.5)) < 1e-6
    sat_row = next(r for r in rep_out.planets if r.body == "Saturn")
    assert abs(signed_diff(sat_row.diff_after_median_shift_deg, -174.5)) < 1e-4


def test_heilen_2017_seyrig_gem_and_all_benchmarks():
    # Parisian Seyrig horoscope-gem (Heilen & Mastrocinque 2017, MHNH 17, Table 1, p. 131):
    # 23 June AD 215, ~01:46 AM local Beirut (~23:24 UT on 22 June AD 215, Julian)
    jd_seyrig = julday(215, 6, 22, 23.4, calendar="julian")
    rep = audit_horoscope(
        label="Parisian Seyrig Horoscope-Gem (Hor. gr. 215.VI.23)",
        jd_ut=jd_seyrig,
        text_planets={
            "Sun": "1° Cancer 00'",
            "Moon": "18° Libra 00'",
            "Saturn": "27° Virgo 00'",
            "Jupiter": "17° Libra 00'",
            "Mars": "19° Gemini 00'",
            "Venus": "2° Cancer 00'",
            "Mercury": "21° Cancer 00'",
        },
        asc="11° Taurus 00'",
        script="greek",
    )
    # Nocturnal chart (Sun 1° Cnc below ASC 11° Tau -> 3rd whole-sign house)
    assert rep.sect == "nocturnal"
    # Positive sidereal shift (ancient sidereal longitudes sit ahead of modern tropical sky)
    assert 1.5 < rep.median_shift_deg < 4.5
    # Heilen 2017 p. 132 n. 122: Jupiter and Mars occupy their own Egyptian bounds
    jup = next(r for r in rep.planets if r.body == "Jupiter")
    mars = next(r for r in rep.planets if r.body == "Mars")
    assert jup.egyptian_bound_lord == "Jupiter"  # Libra 14°-21°
    assert mars.egyptian_bound_lord == "Mars"    # Gemini 17°-24°

    # Verify all 4 built-in presets run cleanly and match sect/offset expectations
    had = audit_benchmark("hadrian_l76")
    assert had.sect == "nocturnal"
    l40 = audit_benchmark("antigonus_l40")
    assert l40.sect == "diurnal"
    assert l40.median_shift_deg > 4.0
    ant = audit_benchmark("ptolemy_antoninus_139")
    assert ant.rms_vs_almagest_deg < 0.05
    assert 0.5 < ant.rms_vs_sky_deg < 1.5
    assert ant.best_historical_frame == "Ptolemy Almagest (Sun)"
    c1504 = audit_benchmark("conjunction_1504")
    assert abs(c1504.median_shift_deg) < 0.05


def test_sect_without_moon_horizon_ambiguity_cazimi_orb_and_rising_times():
    jd = julday(100, 3, 21, 12.0, calendar="julian")
    # Fragmentary chart with ASC + Sun but missing Moon must still determine sect
    rep_no_moon = audit_horoscope("Papyrus Fragment", jd, {"Sun": "10° Pisces 00'"}, asc="25° Aries 00'")
    assert rep_no_moon.sect == "diurnal"
    assert rep_no_moon.lots == ()

    # Horizon ambiguity within ±6° of ASC or DSC
    rep_near_asc = audit_horoscope("Dawn Chart", jd, {"Sun": "23° Aries 00'"}, asc="25° Aries 00'")
    assert rep_near_asc.sect == "ambiguous_horizon"
    rep_near_dsc = audit_horoscope("Sunset Chart", jd, {"Sun": "23° Libra 00'"}, asc="25° Aries 00'")
    assert rep_near_dsc.sect == "ambiguous_horizon"

    # Classical visibility orbs: cazimi <= 17′ (0.2833°), combust <= 8.5°, under_beams < 15°, visible >= 15°
    assert visibility_phase("Mercury", 10.25, 10.0).phase_label == "cazimi"
    assert visibility_phase("Mercury", 10.50, 10.0).phase_label == "combust"  # regression guard against old 0.9833°
    assert visibility_phase("Mars", 18.50, 10.0).phase_label == "combust"
    assert visibility_phase("Venus", 22.0, 10.0).phase_label == "under_beams"
    assert visibility_phase("Jupiter", 25.0, 10.0).phase_label == "visible"
    # Wrap-around across 0° Aries: 355° is 5° oriental (morning) of Sun at 0° Aries
    v_wrap = visibility_phase("Saturn", 355.0, 0.0)
    assert v_wrap.solar_side == "oriental (morning)" and abs(v_wrap.elongation_deg + 5.0) < 1e-9

    # Rising times: sum to 360° and mirror signs around equinoxes have identical ascensional times
    rt = dict(rising_times_clime(36.0, 23.855556))
    assert abs(sum(rt.values()) - 360.0) < 1e-9
    for s1, s2 in (("Aries", "Pisces"), ("Taurus", "Aquarius"), ("Gemini", "Capricorn"), ("Cancer", "Sagittarius"), ("Leo", "Scorpio"), ("Virgo", "Libra")):
        assert abs(rt[s1] - rt[s2]) < 1e-9

    # Ptolemaic climes in ANCIENT_CITIES: Meroe = Clime I (13h), Syene = Clime II (13.5h)
    city_names = [name for name, _, _ in ANCIENT_CITIES]
    assert any("Meroe" in n and "Clime I" in n for n in city_names)
    assert any("Syene" in n and "Clime II" in n for n in city_names)
