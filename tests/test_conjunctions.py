"""Unit tests for multi-parameter conjunctions, Appendix A vs Meeus, and Persian mundane stacks."""

from sidera.conjunctions import (
    FARDAR_YEARS,
    appendixa_linear_series,
    compare_mean_series,
    find_saturn_mars_cancer,
    meeus_mean_js,
    meeus_mean_series,
    persian_mundane_stack,
)
from sidera.core import signed_diff
from sidera.ephem import julday


def test_appendixa_linear_series_122_rows_and_three_disagreements():
    lin = appendixa_linear_series()
    assert len(lin) == 122
    assert lin[0].year == -184  # 185 BC in astronomical year numbering (-184)
    assert lin[105].year == 1901  # Row #106 = 1901 epoch
    assert lin[-1].year == 2219

    comp = compare_mean_series()
    assert len(comp) == 122
    disagreements = [r for r in comp if not r.sign_agrees]
    assert len(disagreements) == 3
    # The exact three triplicity-shift disagreements: 6 BC (-5), AD 193, AD 2199
    assert [r.meeus_year for r in disagreements] == [-5, 193, 2199]
    assert all(r.triplicity_shift_disagreement for r in disagreements)
    # Linear series lags Meeus by ~0.61° to ~0.95° throughout
    for r in comp:
        assert -1.05 < r.delta_deg < -0.55


def test_1901_mean_conjunction_gap():
    jd_dykes = julday(1901, 7, 20, 20 + 3 / 60 + 50 / 3600, calendar="gregorian")
    meeus = meeus_mean_series(1890, 1915)
    m1901 = [r for r in meeus if r.year == 1901][0]
    assert m1901.month == 7 and m1901.day == 29
    assert abs((m1901.jd_ut - jd_dykes) - 8.3) < 0.25
    j, s = meeus_mean_js(jd_dykes)
    assert abs(signed_diff(j, s)) < 0.5


def test_saturn_mars_cancer_915_and_917_not_916():
    hits = find_saturn_mars_cancer(615, 950)
    years = {h.year for h in hits}
    for expected_yr in (622, 652, 680, 710, 738, 768, 798, 826, 857, 887, 945):
        assert expected_yr in years
    assert 916 not in years
    assert 915 in years and 917 in years


def test_persian_mundane_stack_tehran_2025():
    stack = persian_mundane_stack(2025, lat_deg=35.69, lon_deg=51.42, model="meeus_mean")
    assert [lv.level for lv in stack] == ["Shift", "Sixty", "Twenty", "Annual Ingress"]
    shift, _, twenty, annual = stack
    assert shift.conjunction_year == 2000 and shift.conjunction_sign == "Gemini"
    assert twenty.conjunction_year == 2020 and twenty.conjunction_sign == "Aquarius"
    assert twenty.profected_conj_inclusive == "Cancer"
    assert twenty.ingress_asc_sign == "Aries"
    assert annual.ingress_asc_sign == "Cancer"
    assert annual.mars_sign == "Cancer"


def test_fardar_years_sum_75():
    assert sum(y for _, y in FARDAR_YEARS) == 75
    assert dict(FARDAR_YEARS)["Venus"] == 8
