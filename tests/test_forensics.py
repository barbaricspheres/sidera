"""Unit tests for manuscript horoscope forensics, blind dating, and excess chains."""

from sidera.core import parse_lon, signed_diff
from sidera.ephem import cast_chart_at_lat, revjul
from sidera.forensics import (
    audit_excess_chain,
    date_horoscope,
    reconstruct_chart_from_moon,
    solve_chart_geometry,
    verify_equinox_hour,
)


def test_musa_940_941_942_chain_emendation():
    entries = [
        (940, parse_lon("5° Gemini 30'")),
        (941, parse_lon("17° Leo 00'")),
        (942, parse_lon("20° Scorpio 46'")),
    ]
    audit = audit_excess_chain(entries, latitude_deg=33.31, year_model="sasanian_zij_al_shah", eps_deg=23.58)
    assert len(audit.pairwise_steps) == 2
    assert 79.0 < audit.pairwise_steps[0].oa_per_year_deg < 81.5
    assert 110.5 < audit.pairwise_steps[1].oa_per_year_deg < 113.5
    assert any(
        em.year == 941
        and int(em.suggested_asc_deg % 30) == 27
        and abs(em.new_steps_deg[0] - 92.12) < 0.3
        for em in audit.emendations
    )


def test_mashaallah_and_musa_571_749_809_excess_chains():
    ma_93 = audit_excess_chain(
        [(571, 202.0), (749, 235.0), (809, 93.0)],
        latitude_deg=33.3,
        year_model="mashaallah_93d15m",
        eps_deg=23.61,
    )
    assert abs(ma_93.predictions_from_root[749][1]) < 1.5
    assert abs(ma_93.predictions_from_root[809][1]) < 3.0

    ma_am = audit_excess_chain(
        [(571, 202.0), (749, 235.0), (809, 93.0)],
        latitude_deg=33.3,
        year_model="abu_mashar",
        eps_deg=23.61,
    )
    assert abs(ma_am.predictions_from_root[749][1]) < 3.0
    assert abs(ma_am.predictions_from_root[809][1]) < 1.0

    mu = audit_excess_chain(
        [(571, 267.0), (749, 267.467), (809, 92.0)],
        latitude_deg=0.0,
        year_model="sasanian_zij_al_shah",
        eps_deg=23.61,
    )
    assert abs(mu.predictions_from_root[749][1]) < 0.5
    assert abs(mu.predictions_from_root[809][1]) < 2.5


def test_abu_mashar_571_749_809_recasts_and_sasanian_sun():
    for yr, mo, dy, lat_h, phi, exp_asc in (
        (571, 3, 19, 19 + 44 / 60 + 41 / 3600, 4 + 31 / 60, parse_lon("27°57' Libra")),
        (749, 3, 20, 17 + 36 / 60 + 14 / 3600, 4 + 31 / 60, parse_lon("27°01' Virgo")),
        (809, 3, 20, 15 + 23 / 60 + 37 / 3600, 22 + 55 / 60, parse_lon("27°28' Leo")),
    ):
        ch = cast_chart_at_lat(yr, mo, dy, lat_h, phi, 39.0, calendar="julian")
        assert abs(signed_diff(ch["asc_deg"], exp_asc)) < 0.15  # type: ignore[arg-type]
        assert abs(signed_diff(ch["sun_sassanian_deg"], 0.0)) < 1.0  # type: ignore[arg-type]


def test_geometry_solver_recovers_fitted_latitudes():
    g571 = solve_chart_geometry(parse_lon("27° Libra 54'"), parse_lon("24° Cancer 47'"), year=571, eps_deg=23.61)
    assert g571.solution.feasible and g571.solution.latitude_deg is not None
    assert abs(g571.solution.latitude_deg - 4.52) < 0.5

    g809 = solve_chart_geometry(parse_lon("27° Leo 27'"), parse_lon("26° Taurus 40'"), year=809, eps_deg=23.61)
    assert g809.solution.feasible and g809.solution.latitude_deg is not None
    assert abs(g809.solution.latitude_deg - 22.9) < 0.5


def test_stated_hours_for_749_and_809():
    v749 = verify_equinox_hour(12.0, latitudes=(21.42, 33.31), eps_deg=23.61)
    assert abs(signed_diff(v749["ascendants"]["33.31°N"], 180.0)) < 0.01  # type: ignore[index]

    v809 = verify_equinox_hour(7.5, latitudes=(33.31,), eps_deg=23.61)
    asc_809 = v809["ascendants"]["33.31°N"]  # type: ignore[index]
    assert abs(signed_diff(asc_809, parse_lon("7°27' Leo"))) < 5.0
    assert abs(signed_diff(asc_809, parse_lon("27°27' Leo"))) > 20.0


def test_musa_928_and_943_moon_reconstruction_resilient_to_bad_day_hint():
    # Even if approx_month=1, approx_day=1 (80 days away!), Sun=0° Aries forces March 21 pass
    rec928 = reconstruct_chart_from_moon(
        928,
        parse_lon("16° Aquarius 34'"),
        {"Sun": parse_lon("0° Aries 00'"), "Jupiter": parse_lon("13° Sagittarius 07'")},
        approx_month=1,
        approx_day=1,
        zodiac="sassanian",
    )
    y, m, d, _ = revjul(rec928.jd_ut, calendar="julian")
    assert (y, m, d) == (928, 3, 21)
    assert abs(signed_diff(rec928.sun_deg, 0.5)) < 0.4


def test_blind_date_horoscope_across_six_centuries():
    hits = date_horoscope(
        {
            "Sun": parse_lon("0° Aries 00'"),
            "Moon": parse_lon("28° Leo 12'"),
            "Jupiter": parse_lon("13 35 27 Pisces"),
            "Saturn": parse_lon("9 07 09 Gemini"),
            "Venus": parse_lon("20 29 20 Aquarius"),
        },
        start_year=500,
        end_year=1100,
        zodiac="auto",
        max_results=3,
    )
    assert len(hits) >= 1
    top = hits[0]
    y, m, d, _ = revjul(top.jd_ut, calendar="julian")
    assert (y, m, d) == (943, 3, 21)
    assert top.zodiac == "sassanian"
    assert top.rms_residual_deg < 1.5
