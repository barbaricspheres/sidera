"""Unit tests for manuscript horoscope forensics and excess-of-revolution chain auditing."""

from sidera.core import parse_lon, signed_diff
from sidera.ephem import cast_chart_at_lat
from sidera.forensics import (
    audit_excess_chain,
    reconstruct_chart_from_moon,
    solve_chart_geometry,
    verify_equinox_hour,
)


def test_musa_940_941_942_chain_emendation():
    """Musa's 940->941->942 Ascendants have canceling pairwise errors; 17°->27° Leo restores ~92° OA."""
    entries = [
        (940, parse_lon("5°30' Gemini")),
        (941, parse_lon("17°00' Leo")),
        (942, parse_lon("20°46' Scorpio")),
    ]
    audit = audit_excess_chain(entries, latitude_deg=33.31, year_model="sasanian_zij_al_shah", eps_deg=23.58)
    assert len(audit.pairwise_steps) == 2
    # Pairwise jumps are ~80.1° and ~111.9°
    assert 79.0 < audit.pairwise_steps[0].oa_per_year_deg < 81.5
    assert 110.5 < audit.pairwise_steps[1].oa_per_year_deg < 113.5
    # End-to-end 2-year average at 30°N sits near 94°; at 33.3°N emendation to 27° Leo is suggested
    assert any(
        em.year == 941
        and int(em.suggested_asc_deg % 30) == 27
        and abs(em.new_steps_deg[0] - 92.12) < 0.3
        for em in audit.emendations
    )


def test_mashaallah_and_musa_571_749_809_excess_chains():
    # Masha'allah at Baghdad 33.3°N: 93°15' gives Δ=-1.0° (749) and +2.6° (809);
    # 365.259d gives Δ=-2.5° (749) and +0.5° (809)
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

    # Musa at Equator (Sasanian 365.2584375): predicts 749 within 0.5° and 809 within 2.5°
    mu = audit_excess_chain(
        [(571, 267.0), (749, 267.467), (809, 92.0)],
        latitude_deg=0.0,
        year_model="sasanian_zij_al_shah",
        eps_deg=23.61,
    )
    assert abs(mu.predictions_from_root[749][1]) < 0.5
    assert abs(mu.predictions_from_root[809][1]) < 2.5


def test_abu_mashar_571_749_809_recasts_and_sasanian_sun():
    # All three Dykes recast charts place the Sun within 1° of Sasanian 0° Aries
    for yr, mo, dy, lat_h, phi, exp_asc in (
        (571, 3, 19, 19 + 44 / 60 + 41 / 3600, 4 + 31 / 60, parse_lon("27°57' Libra")),
        (749, 3, 20, 17 + 36 / 60 + 14 / 3600, 4 + 31 / 60, parse_lon("27°01' Virgo")),
        (809, 3, 20, 15 + 23 / 60 + 37 / 3600, 22 + 55 / 60, parse_lon("27°28' Leo")),
    ):
        ch = cast_chart_at_lat(yr, mo, dy, lat_h, phi, 39.0, calendar="julian")
        assert abs(signed_diff(ch["asc_deg"], exp_asc)) < 0.15  # type: ignore[arg-type]
        assert abs(signed_diff(ch["sun_sassanian_deg"], 0.0)) < 1.0  # type: ignore[arg-type]


def test_geometry_solver_recovers_fitted_latitudes():
    # 571 chart (Libra 27°54' ASC, Cancer 24°47' MC) -> ~4.5° N
    g571 = solve_chart_geometry(parse_lon("27°54' Libra"), parse_lon("24°47' Cancer"), year=571, eps_deg=23.61)
    assert g571.solution.feasible and g571.solution.latitude_deg is not None
    assert abs(g571.solution.latitude_deg - 4.52) < 0.5

    # 809 chart (Leo 27°27' ASC, Taurus 26°40' MC) -> ~22.9° N (near Mecca/Ujjain)
    g809 = solve_chart_geometry(parse_lon("27°27' Leo"), parse_lon("26°40' Taurus"), year=809, eps_deg=23.61)
    assert g809.solution.feasible and g809.solution.latitude_deg is not None
    assert abs(g809.solution.latitude_deg - 22.9) < 0.5


def test_stated_hours_for_749_and_809():
    # 749 sunset (12.0h from sunrise) gives Libra 0° at all latitudes (3° from Virgo 27°, not Scorpio)
    v749 = verify_equinox_hour(12.0, latitudes=(21.42, 33.31), eps_deg=23.61)
    assert abs(signed_diff(v749["ascendants"]["33.31°N"], 180.0)) < 0.01  # type: ignore[index]

    # 809 7.5h of day gives early Leo at Baghdad (~Leo 3.6°), far closer to Leo 7°27' than Leo 27°27'
    v809 = verify_equinox_hour(7.5, latitudes=(33.31,), eps_deg=23.61)
    asc_809 = v809["ascendants"]["33.31°N"]  # type: ignore[index]
    assert abs(signed_diff(asc_809, parse_lon("7°27' Leo"))) < 5.0
    assert abs(signed_diff(asc_809, parse_lon("27°27' Leo"))) > 20.0


def test_musa_928_and_943_moon_reconstruction():
    rec928 = reconstruct_chart_from_moon(928, parse_lon("16°34' Aquarius"), {"Jupiter": parse_lon("13°07' Sagittarius")}, zodiac="sassanian")
    assert abs(signed_diff(rec928.sun_deg, 0.5)) < 0.4  # ~0°32' Sasanian Aries
    assert abs(rec928.residuals[0].diff_deg) < 1.0

    rec943 = reconstruct_chart_from_moon(943, parse_lon("28°12' Leo"), {"Saturn": parse_lon("9°07' Gemini")}, zodiac="sassanian")
    assert abs(signed_diff(rec943.sun_deg, 0.37)) < 0.4  # ~0°22' Sasanian Aries
    assert abs(rec943.residuals[0].diff_deg) < 1.0
