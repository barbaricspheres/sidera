"""Unit tests for core spherical astronomy, Dykes-style parsing, and Arabic Abjad engine."""

import math

from sidera.abjad import abjad_neighbors, explain_degree_discrepancy, to_abjad
from sidera.core import (
    asc_from_oa,
    asc_from_ramc,
    format_hist_year,
    format_lon,
    mc_from_ramc,
    mean_obliquity,
    oblique_ascension,
    parse_lon,
    ramc_from_mc,
    signed_diff,
    solve_latitude_from_asc_mc,
)


def test_parse_all_historical_and_dykes_notations():
    cases = (
        ("5°30' Gemini", 65.5),
        ("5° Gemini 30'", 65.5),
        ("05 Gem 30", 65.5),
        ("5° ♊ 30'", 65.5),
        ("Libra 27°54'", 207.9),
        ("27° Libra 54′", 207.9),
        ("13 35 27 Pisces", 330.0 + 13.0 + 35.0 / 60.0 + 27.0 / 3600.0),
        ("20°46′ Sco", 230.0 + 46.0 / 60.0),
        ("0°00' Aries", 0.0),
        ("29°59' Pisces", 359.0 + 59.0 / 60.0),
    )
    for text, expected in cases:
        val = parse_lon(text)
        assert abs(val - expected) < 1e-6
        reparsed = parse_lon(format_lon(val))
        assert abs(signed_diff(reparsed, expected)) < 0.02


def test_format_hist_year():
    assert format_hist_year(-184) == "185 BC"
    assert format_hist_year(-5) == "6 BC"
    assert format_hist_year(0) == "1 BC"
    assert format_hist_year(1) == "AD 1"
    assert format_hist_year(809) == "AD 809"


def test_oa_and_asc_inversion_exact():
    eps = 23.5833
    for lat in (0.0, 21.42, 33.31, 45.0):
        for lam in (0.0, 37.5, 90.0, 147.2, 230.77, 315.4):
            oa = oblique_ascension(lam, lat, eps)
            recovered = asc_from_oa(oa, lat, eps)
            assert abs(signed_diff(recovered, lam)) < 1e-6


def test_solve_latitude_from_asc_mc_exact():
    eps = 23.61
    for true_lat in (-25.0, 0.0, 4.52, 21.42, 33.31, 36.0, 48.86):
        for ramc in (15.0, 75.0, 140.0, 225.0, 310.0):
            mc = mc_from_ramc(ramc, eps)
            asc = asc_from_ramc(ramc, true_lat, eps)
            if abs(math.sin(math.radians(asc))) < 0.05:
                continue
            sol = solve_latitude_from_asc_mc(asc, mc, eps_deg=eps)
            assert sol.feasible is True
            assert sol.latitude_deg is not None
            assert abs(sol.latitude_deg - true_lat) < 1e-4
            assert abs(signed_diff(ramc_from_mc(mc, eps), ramc)) < 1e-4


def test_solve_latitude_flags_impossible_pair():
    sol = solve_latitude_from_asc_mc(asc_deg=180.0, mc_deg=0.0, eps_deg=23.61)
    assert sol.feasible is False


def test_mean_obliquity_historical_values():
    assert 23.55 < mean_obliquity(800) < 23.65
    assert abs(mean_obliquity(2000) - 23.439291) < 0.001


def test_abjad_encoding_and_classes():
    assert to_abjad(3)[0] == "ج"
    assert to_abjad(8)[0] == "ح"
    assert to_abjad(17)[0] == "يز"
    assert to_abjad(27)[0] == "كز"

    n13 = abjad_neighbors(13, max_val=29)
    assert any(nb.candidate == 18 and nb.error_class == "rasm" for nb in n13)

    hits_17_27 = explain_degree_discrepancy(17.0, 27.0, tolerance_deg=1.0)
    assert any(nb.candidate == 27 and nb.error_class == "tens_or_verbal" for nb in hits_17_27)
    assert not any(nb.candidate == 27 and nb.error_class == "rasm" for nb in hits_17_27)
