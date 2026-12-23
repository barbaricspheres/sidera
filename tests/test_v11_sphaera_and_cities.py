"""v1.1: Classical cosmography (De sphaera), Ptolemy's Noteworthy Cities,
gnomonics, Ptolemy's Analemma, and the 9-ring Meteoroscope.
"""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

from sidera import sphaera
from sidera.core import declination, right_ascension, signed_diff
from sidera.sphaera import (
    ALFRAGANUS_MILES_PER_DEG,
    AL_MAMUN_OBLIQUITY_DEG,
    METEOROSCOPE_RINGS,
    NOTEWORTHY_CITIES,
    PTOLEMY_OBLIQUITY_DEG,
    SACROBOSCO_OBLIQUITY_DEG,
    SACROBOSCO_SEVEN_CLIMES,
    AnalemmaResult,
    CityRecord,
    ClimeBand,
    ClimeClassification,
    GnomonShadowPair,
    LongitudeStretchReport,
    MeridianOffsetResult,
    MeteoroscopeSolution,
    ParallelSpec,
    PoeticPhaseResult,
    SolstitialShadowsResult,
    analemma_angles,
    analyze_ptolemaic_longitude_stretch,
    city_meridian_offset,
    classify_clime,
    compute_sacrobosco_climes,
    daylight_hours,
    format_time_offset,
    get_city,
    gnomon_shadows,
    latitude_from_max_daylight,
    max_daylight_hours,
    meteoroscope_ring_settings,
    min_daylight_hours,
    poetic_rising_setting,
    ptolemy_almagest_parallels,
    solstitial_equinoctial_shadows,
)


# ---------------------------------------------------------------------------
# 1. Daylight & Almagest II.6 Parallels
# ---------------------------------------------------------------------------


def test_daylight_equator_and_arctic_saturation():
    assert max_daylight_hours(0.0) == pytest.approx(12.0, abs=1e-12)
    assert min_daylight_hours(0.0) == pytest.approx(12.0, abs=1e-12)
    arctic = 90.0 - PTOLEMY_OBLIQUITY_DEG
    assert max_daylight_hours(arctic) == pytest.approx(24.0, abs=1e-12)
    assert min_daylight_hours(arctic) == pytest.approx(0.0, abs=1e-12)
    assert max_daylight_hours(75.0) == 24.0
    assert min_daylight_hours(75.0) == 0.0
    assert max_daylight_hours(-75.0) == 24.0
    assert min_daylight_hours(-75.0) == 0.0
    assert daylight_hours(70.0, 23.5) == 24.0
    assert daylight_hours(70.0, -23.5) == 0.0
    assert daylight_hours(-70.0, -23.5) == 24.0
    assert daylight_hours(-70.0, 23.5) == 0.0
    assert daylight_hours(45.0, 0.0) == 12.0
    assert daylight_hours(90.0, 10.0) == 24.0
    assert daylight_hours(90.0, -10.0) == 0.0


def test_rhodes_almagest_ii6_14h30m_latitude():
    """Almagest II.6 #11: Rhodes 14h30m longest day -> 36°00' (exact 36°00'48\")."""
    lat_rhodes = latitude_from_max_daylight(14.5, PTOLEMY_OBLIQUITY_DEG)
    assert lat_rhodes == pytest.approx(36.0, abs=0.02)
    h_rhodes = max_daylight_hours(36.0, PTOLEMY_OBLIQUITY_DEG)
    assert h_rhodes == pytest.approx(14.5, abs=0.002)


def test_latitude_daylight_roundtrip_and_bounds():
    for hours in [12.0, 12.5, 13.0, 14.0, 14.5, 15.0, 16.0, 18.0, 20.0, 22.0, 24.0]:
        lat = latitude_from_max_daylight(hours, PTOLEMY_OBLIQUITY_DEG)
        assert max_daylight_hours(lat, PTOLEMY_OBLIQUITY_DEG) == pytest.approx(
            hours, abs=1e-11
        )
    assert latitude_from_max_daylight(12.0) == 0.0
    assert latitude_from_max_daylight(24.0) == pytest.approx(
        90.0 - PTOLEMY_OBLIQUITY_DEG, abs=1e-12
    )
    with pytest.raises(ValueError):
        latitude_from_max_daylight(11.99)
    with pytest.raises(ValueError):
        latitude_from_max_daylight(24.01)
    with pytest.raises(ValueError):
        max_daylight_hours(91.0)


def test_ptolemy_almagest_39_parallels_structure():
    parallels = ptolemy_almagest_parallels()
    assert len(parallels) == 39
    assert all(isinstance(p, ParallelSpec) for p in parallels)
    assert [p.index for p in parallels] == list(range(1, 40))

    # 15m steps from 12h (#1) to 18h (#25)
    for i in range(25):
        assert parallels[i].max_daylight_hours == pytest.approx(12.0 + 0.25 * i)
        assert parallels[i].almagest_reported_shadows is True
    # 30m steps from 18h30m (#26) to 20h (#29)
    assert [p.max_daylight_hours for p in parallels[25:29]] == [18.5, 19.0, 19.5, 20.0]
    # 1h steps from 21h (#30) to 24h (#33)
    assert [p.max_daylight_hours for p in parallels[29:33]] == [21.0, 22.0, 23.0, 24.0]
    # Polar day 1..6 months (#34..#39)
    assert [p.polar_day_months for p in parallels[33:39]] == [1, 2, 3, 4, 5, 6]
    assert parallels[-1].latitude_deg == pytest.approx(90.0, abs=1e-12)
    # Strictly increasing latitudes
    lats = [p.latitude_deg for p in parallels]
    assert all(a < b for a, b in zip(lats, lats[1:]))


def test_ptolemy_almagest_parallels_match_historical_latitudes_and_shadows():
    by_idx = {p.index: p for p in ptolemy_almagest_parallels()}

    # Meroe (#5, 13h): 16°27', ss ~7;45, eq ~17;45, ws ~51
    meroe = by_idx[5]
    assert meroe.name == "Meroe"
    assert meroe.shadow_zone == "amphiskios"
    assert meroe.summer_solstice_shadow_dir == "S"
    assert meroe.latitude_deg == pytest.approx(16.0 + 27.0 / 60.0, abs=0.05)
    assert meroe.summer_solstice_shadow_60 == pytest.approx(7.75, abs=0.15)
    assert meroe.equinox_shadow_60 == pytest.approx(17.75, abs=0.15)
    assert meroe.winter_solstice_shadow_60 == pytest.approx(51.0, abs=0.25)

    # Syene (#7, 13h30m): first heteroskios, ~23°51'
    syene = by_idx[7]
    assert syene.name == "Syene"
    assert syene.shadow_zone == "heteroskios"
    assert syene.summer_solstice_shadow_60 is not None
    assert syene.summer_solstice_shadow_60 < 0.1

    # Rhodes (#11, 14h30m): 36°00', Almagest II.6 ss=12;55, eq=43;36, ws=103;20
    rhodes = by_idx[11]
    assert rhodes.name == "Rhodes"
    assert rhodes.latitude_deg == pytest.approx(36.0, abs=0.02)
    assert rhodes.summer_solstice_shadow_60 == pytest.approx(12.0 + 55.0 / 60.0, abs=0.1)
    assert rhodes.equinox_shadow_60 == pytest.approx(43.0 + 36.0 / 60.0, abs=0.1)
    assert rhodes.winter_solstice_shadow_60 == pytest.approx(103.0 + 20.0 / 60.0, abs=0.15)

    # Mid-Pontus (#15, 15h30m): 45°00', eq shadow = 60p
    pontus = by_idx[15]
    assert pontus.latitude_deg == pytest.approx(45.0, abs=0.02)
    assert pontus.equinox_shadow_60 == pytest.approx(60.0, abs=0.05)

    # Arctic Circle (#33, 24h): 66°08'40", first periskios, winter solstice shadow None
    arctic = by_idx[33]
    assert arctic.shadow_zone == "periskios"
    assert arctic.latitude_deg == pytest.approx(66.0 + 8.0 / 60.0 + 40.0 / 3600.0, abs=1e-9)
    assert arctic.winter_solstice_shadow_60 is None

    # Polar parallels (#34..#39) match Almagest II.6 to < 0.25°
    for idx in range(34, 40):
        assert by_idx[idx].latitude_deg == pytest.approx(
            by_idx[idx].almagest_latitude_deg, abs=0.25
        )


# ---------------------------------------------------------------------------
# 2. Sacrobosco's Seven Climata & Poetic Rising/Setting
# ---------------------------------------------------------------------------


def test_sacrobosco_seven_climes_canonical_boundaries():
    climes = compute_sacrobosco_climes(SACROBOSCO_OBLIQUITY_DEG)
    assert len(climes) == 7
    assert tuple(climes) == SACROBOSCO_SEVEN_CLIMES
    expected_names = [
        "Dia Meroes",
        "Dia Syenes",
        "Dia Alexandrias",
        "Dia Rhodou",
        "Dia Romes",
        "Dia Boristhenis",
        "Dia Ripheorum",
    ]
    assert [c.name for c in climes] == expected_names
    assert [c.mid_hours for c in climes] == [13.0, 13.5, 14.0, 14.5, 15.0, 15.5, 16.0]
    assert climes[0].south_hours == 12.75
    assert climes[-1].north_hours == 16.25

    # Exact contiguity (each clime's north bound == next clime's south bound)
    for c1, c2 in zip(climes, climes[1:]):
        assert c1.north_hours == c2.south_hours
        assert c1.north_lat_deg == pytest.approx(c2.south_lat_deg, abs=1e-12)

    # Sacrobosco Ch. 3 proposition: clime latitudinal width narrows monotonically poleward
    widths = [c.width_deg for c in climes]
    assert all(w1 > w2 for w1, w2 in zip(widths, widths[1:]))
    # Al-Farghani miles width check (56 2/3 miles/deg)
    for c in climes:
        assert c.width_alfraganus_miles == pytest.approx(
            c.width_deg * ALFRAGANUS_MILES_PER_DEG, rel=1e-12
        )


def test_sacrobosco_climes_al_mamun_obliquity_sensitivity():
    c_sacro = compute_sacrobosco_climes(AL_MAMUN_OBLIQUITY_DEG)
    c_ptol = compute_sacrobosco_climes(PTOLEMY_OBLIQUITY_DEG)
    # Smaller obliquity pushes every clime slightly poleward for the same longest day
    for a, b in zip(c_sacro, c_ptol):
        assert a.mid_lat_deg > b.mid_lat_deg


def test_classify_clime_across_terrestrial_zones():
    eq = classify_clime(0.0)
    assert eq.zone == "sub_climatic" and eq.clime is None

    south = classify_clime(-33.9)
    assert south.zone == "southern_hemisphere" and south.clime is None

    # Canonical cities into Sacrobosco's seven climes
    assert classify_clime(16.9).clime_name == "Dia Meroes"
    assert classify_clime(24.1).clime_name == "Dia Syenes"
    assert classify_clime(31.2).clime_name == "Dia Alexandrias"
    assert classify_clime(36.4).clime_name == "Dia Rhodou"
    assert classify_clime(41.9).clime_name == "Dia Romes"
    assert classify_clime(45.4).clime_name == "Dia Boristhenis"
    assert classify_clime(48.9).clime_name == "Dia Ripheorum"

    # North of Clime VII (~50.5° at 23.56°) -> ultra_climatic; north of Arctic -> polar
    london = classify_clime(51.51)
    assert london.zone == "ultra_climatic" and london.clime is None
    polar = classify_clime(70.0)
    assert polar.zone == "polar" and polar.max_daylight_hours == 24.0


def test_poetic_rising_setting_six_classical_phases():
    # Conjunction: cosmic rising & chronic setting
    conj = poetic_rising_setting(120.0, 120.0)
    assert isinstance(conj, PoeticPhaseResult)
    assert "cosmic_rising" in conj.active_phases
    assert "chronic_setting" in conj.active_phases
    assert conj.visibility_regime == "under_beams"

    # Opposition: chronic (acronychal) rising & cosmic setting
    opp = poetic_rising_setting(300.0, 120.0)
    assert "chronic_rising" in opp.active_phases
    assert "cosmic_setting" in opp.active_phases
    assert opp.visibility_regime == "all_night_opposition"

    # Morning emergence (star 12° west of Sun -> elongation = -12°)
    hr = poetic_rising_setting(108.0, 120.0, heliacal_arc_deg=12.0)
    assert hr.elongation_deg == pytest.approx(-12.0)
    assert hr.nearest_phase == "heliacal_rising"
    assert "heliacal_rising" in hr.active_phases
    assert hr.visibility_regime == "morning_visible"

    # Evening disappearance (star 12° east of Sun -> elongation = +12°)
    hs = poetic_rising_setting(132.0, 120.0, heliacal_arc_deg=12.0)
    assert hs.elongation_deg == pytest.approx(+12.0)
    assert hs.nearest_phase == "heliacal_setting"
    assert "heliacal_setting" in hs.active_phases
    assert hs.visibility_regime == "evening_visible"

    # Explicitly distinguishes Ovid/Virgil/Sacrobosco poetic definitions from Ptolemy's Phaseis
    assert "Phaseis" in conj.methodology_note
    assert "arcus visionis" in conj.methodology_note
    assert "Ovid" in conj.methodology_note


def test_poetic_rising_setting_oblique_sphere_divergence():
    """On an oblique sphere, cosmic rising (OA match) and chronic setting (OD match) diverge."""
    # Star at 40° (Taurus 10°) while Sun at 20° (Aries 20°) at lat=45°N: OA diff != OD diff
    res = poetic_rising_setting(40.0, 20.0, lat_deg=45.0)
    assert res.uses_oblique_sphere is True
    assert res.distance_to_phases_deg["cosmic_rising"] != pytest.approx(
        res.distance_to_phases_deg["chronic_setting"], abs=0.5
    )


# ---------------------------------------------------------------------------
# 3. Ptolemy's Table of Noteworthy Cities & Zij Gazetteer
# ---------------------------------------------------------------------------


def test_noteworthy_cities_catalog_coverage_and_uniqueness():
    assert 36 <= len(NOTEWORTHY_CITIES) <= 40
    assert len(NOTEWORTHY_CITIES) == 40
    names = [c.name for c in NOTEWORTHY_CITIES]
    assert len(names) == len(set(names))

    eras = {c.era for c in NOTEWORTHY_CITIES}
    assert eras == {"antiquity", "islamic_byzantine", "early_modern"}

    # Every benchmark city named in the historical specification resolves cleanly
    required = [
        "Alexandria", "Babylon", "Syene", "Meroe", "Rhodes", "Athens",
        "Byzantium", "Constantinople", "Rome", "Carthage", "Massalia",
        "Cordoba", "Toledo", "London", "Londinium", "Jerusalem", "Damascus",
        "Baghdad", "Tabriz", "Samarkand", "Ujjain", "Arin", "Venice",
        "Bologna", "Milan", "Ferrara", "Florence", "Genoa", "Padua",
        "Nuremberg", "Wittenberg", "Vienna", "Paris", "Tübingen", "Tubingen",
        "Cracow", "Krakow", "Uraniborg",
    ]
    for cname in required:
        rec = get_city(cname)
        assert isinstance(rec, CityRecord)
        assert rec.source_citation
        assert -90.0 <= rec.modern_lat_deg <= 90.0
        assert -180.0 <= rec.modern_lon_deg <= 180.0
        assert rec.max_daylight_hm.endswith("m")

    with pytest.raises(KeyError):
        get_city("Atlantis")


def test_halma_1822_and_ratdolt_1483_primary_coordinates():
    # Visually verified Halma (1822) Handy Tables coordinates
    alex = get_city("Alexandria")
    assert alex.historical_lon_deg == pytest.approx(60.5)
    assert alex.historical_lat_deg == pytest.approx(31.0)
    assert "Halma 1822" in alex.source_citation

    rhodes = get_city("Rhodes")
    assert rhodes.historical_lon_deg == pytest.approx(58.0 + 40.0 / 60.0)
    assert rhodes.historical_lat_deg == pytest.approx(36.0)

    rome = get_city("Rome")
    assert rome.historical_lon_deg == pytest.approx(36.0 + 40.0 / 60.0)
    assert rome.historical_lat_deg == pytest.approx(41.0 + 40.0 / 60.0)

    byz = get_city("Byzantium")
    assert byz.historical_lon_deg == pytest.approx(56.0)
    assert byz.historical_lat_deg == pytest.approx(43.0 + 5.0 / 60.0)

    bab = get_city("Babylon")
    assert bab.historical_lon_deg == pytest.approx(79.0)
    assert bab.historical_lat_deg == pytest.approx(35.0)

    # Visually verified Ratdolt (1483) Alfonsine Tables coordinates
    toledo = get_city("Toledo")
    assert toledo.historical_lon_deg == pytest.approx(11.0)
    assert toledo.historical_lat_deg == pytest.approx(41.0)
    assert toledo.prime_meridian == "occidente_habitato"

    venice = get_city("Venice")
    assert venice.historical_lon_deg == pytest.approx(33.5)
    assert venice.historical_lat_deg == pytest.approx(45.0)

    paris = get_city("Paris")
    assert paris.historical_lon_deg == pytest.approx(22.0 + 20.0 / 60.0)
    assert paris.historical_lat_deg == pytest.approx(48.0)


def test_city_meridian_offset_historical_and_modern():
    # Handy Tables: Alexandria (60°30') -> Babylon (79°00') = +18°30' = +01:14:00
    ab_hist = city_meridian_offset("Alexandria", "Babylon", mode="historical")
    assert isinstance(ab_hist, MeridianOffsetResult)
    assert ab_hist.same_prime_meridian is True
    assert ab_hist.delta_lon_deg == pytest.approx(18.5)
    assert ab_hist.time_offset_hms == "+01:14:00"

    # Handy Tables: Alexandria (60°30') -> Rome (36°40') = -23°50' = -01:35:20
    ar_hist = city_meridian_offset("Alexandria", "Rome", mode="historical")
    assert ar_hist.delta_lon_deg == pytest.approx(-(23.0 + 50.0 / 60.0))
    assert ar_hist.time_offset_hms == "-01:35:20"

    # Modern IERS: Alexandria (29.92°E) -> Rome (12.50°E) ~ -17.42° ~ -01:09:41
    ar_mod = city_meridian_offset("Alexandria", "Rome", mode="modern")
    assert ar_mod.delta_lon_deg == pytest.approx(12.4964 - 29.9187, abs=1e-4)
    assert ar_mod.time_offset_hms == "-01:09:41"

    # Alfonsine (Ratdolt 1483): Toledo (11°00') -> Venice (33°30') = +22°30' = +01:30:00
    tv = city_meridian_offset("Toledo", "Venice", mode="historical")
    assert tv.same_prime_meridian is True
    assert tv.delta_lon_deg == pytest.approx(22.5)
    assert tv.time_offset_hms == "+01:30:00"

    # Anti-symmetry
    vt = city_meridian_offset("Venice", "Toledo", mode="historical")
    assert vt.delta_lon_deg == pytest.approx(-tv.delta_lon_deg)
    assert vt.time_offset_hms == "-01:30:00"

    # Cross-prime-meridian warning
    cross = city_meridian_offset("Alexandria", "Toledo", mode="historical")
    assert cross.same_prime_meridian is False
    assert "Warning" in cross.note

    with pytest.raises(ValueError):
        city_meridian_offset("Alexandria", "Rome", mode="sidereal")


def test_format_time_offset_edge_cases():
    assert format_time_offset(0.0) == "+00:00:00"
    assert format_time_offset(15.0) == "+01:00:00"
    assert format_time_offset(-15.0) == "-01:00:00"
    assert format_time_offset(0.25) == "+00:01:00"
    assert format_time_offset(-1.0 / 240.0) == "-00:00:01"


def test_ptolemaic_mediterranean_longitude_stretch_regression():
    """OLS regression over Halma (1822) Handy Tables recovers ~1.38x-1.43x stretch."""
    report = analyze_ptolemaic_longitude_stretch(anchor="Alexandria")
    assert isinstance(report, LongitudeStretchReport)
    assert report.anchor == "Alexandria"
    assert report.n_cities >= 16
    assert 1.38 <= report.slope <= 1.43
    assert 1.38 <= report.anchored_slope <= 1.44
    assert report.r_squared > 0.99
    assert report.rms_residual_deg < 2.5
    assert len(report.residuals) == report.n_cities

    # Residual diagnostics catch Halma 1822's ξγ (63°) scribal slip for Jerusalem (vs Geog. 66°)
    by_city = {r.city: r for r in report.residuals}
    assert by_city["Jerusalem"].residual_deg < -2.5

    # OLS slope is mathematically invariant to choice of anchor city
    report_rome = analyze_ptolemaic_longitude_stretch(anchor="Rome")
    assert report_rome.slope == pytest.approx(report.slope, abs=1e-12)
    assert report_rome.r_squared == pytest.approx(report.r_squared, abs=1e-12)

    # Including Ujjain (India) still yields a strong stretch and high R²
    report_all = analyze_ptolemaic_longitude_stretch(anchor="Alexandria", include_india=True)
    assert report_all.n_cities == report.n_cities + 1
    assert report_all.r_squared > 0.99


# ---------------------------------------------------------------------------
# 4. Gnomonics: Umbra Recta, Umbra Versa, & Almagest II.6 Noon Shadows
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("gnomon", [7.0, 12.0, 60.0])
@pytest.mark.parametrize("alt", [10.0, 22.5, 30.0, 45.0, 60.0, 75.0])
def test_gnomon_shadows_reciprocal_identity(gnomon: float, alt: float):
    """Exact identity: umbra_recta * umbra_versa == gnomon_parts ** 2."""
    pair = gnomon_shadows(alt, gnomon_parts=gnomon)
    assert isinstance(pair, GnomonShadowPair)
    ur, uv = pair  # supports tuple unpacking
    assert ur == pair.umbra_recta
    assert uv == pair.umbra_versa
    assert ur is not None and uv is not None
    assert ur * uv == pytest.approx(gnomon * gnomon, rel=1e-12)


def test_gnomon_shadows_special_angles_and_validation():
    ur45, uv45 = gnomon_shadows(45.0, 12.0)
    assert ur45 == pytest.approx(12.0, abs=1e-12)
    assert uv45 == pytest.approx(12.0, abs=1e-12)

    ur30, uv30 = gnomon_shadows(30.0, 12.0)
    assert ur30 == pytest.approx(12.0 * math.sqrt(3.0), abs=1e-12)
    assert uv30 == pytest.approx(12.0 / math.sqrt(3.0), abs=1e-12)

    ur0, uv0 = gnomon_shadows(0.0, 12.0)
    assert ur0 is None and uv0 == 0.0

    ur90, uv90 = gnomon_shadows(90.0, 12.0)
    assert ur90 == 0.0 and uv90 is None

    with pytest.raises(ValueError):
        gnomon_shadows(-1.0)
    with pytest.raises(ValueError):
        gnomon_shadows(91.0)
    with pytest.raises(ValueError):
        gnomon_shadows(45.0, gnomon_parts=0.0)


def test_solstitial_equinoctial_shadows_almagest_ii6_cities():
    # Syene (exact tropic): shadowless at summer solstice, equinox 26;30, winter 65;50
    syene = solstitial_equinoctial_shadows(PTOLEMY_OBLIQUITY_DEG, PTOLEMY_OBLIQUITY_DEG, 60.0)
    assert isinstance(syene, SolstitialShadowsResult)
    assert syene.summer_solstice_shadow == 0.0
    assert syene.summer_solstice_shadow_dir == "none"
    assert syene.equinox_shadow == pytest.approx(26.53, abs=0.1)
    assert syene.winter_solstice_shadow == pytest.approx(65.98, abs=0.15)

    # Meroe (16°27'): amphiskios, southward summer solstice shadow ~7;45
    meroe = solstitial_equinoctial_shadows(16.0 + 27.0 / 60.0, PTOLEMY_OBLIQUITY_DEG, 60.0)
    assert meroe.shadow_zone == "amphiskios"
    assert meroe.summer_solstice_shadow_dir == "S"
    assert meroe.summer_solstice_shadow == pytest.approx(7.80, abs=0.05)

    # Alexandria (30°22' Almagest II.6 #9): ss 6;50, eq 35;05, ws 83;05
    alex = solstitial_equinoctial_shadows(30.0 + 22.0 / 60.0, PTOLEMY_OBLIQUITY_DEG, 60.0)
    assert alex.shadow_zone == "heteroskios"
    assert alex.summer_solstice_shadow_dir == "N"
    assert alex.summer_solstice_shadow == pytest.approx(6.0 + 50.0 / 60.0, abs=0.1)
    assert alex.equinox_shadow == pytest.approx(35.0 + 5.0 / 60.0, abs=0.15)
    assert alex.winter_solstice_shadow == pytest.approx(83.0 + 5.0 / 60.0, abs=0.25)

    # Rhodes (36°00'): ss 12;55, eq 43;36, ws 103;20
    rhodes = solstitial_equinoctial_shadows(36.0, PTOLEMY_OBLIQUITY_DEG, 60.0)
    assert rhodes.summer_solstice_shadow == pytest.approx(12.90, abs=0.05)
    assert rhodes.equinox_shadow == pytest.approx(43.59, abs=0.05)
    assert rhodes.winter_solstice_shadow == pytest.approx(103.32, abs=0.05)

    # Rome (41°40' Handy Tables): heteroskios, winter shadow > 130p
    rome = solstitial_equinoctial_shadows(41.0 + 40.0 / 60.0, PTOLEMY_OBLIQUITY_DEG, 60.0)
    assert rome.shadow_zone == "heteroskios"
    assert rome.winter_solstice_shadow is not None and rome.winter_solstice_shadow > 130.0

    # Arctic Circle: periskios, winter solstice sun does not rise -> shadow None
    arctic = solstitial_equinoctial_shadows(66.5, PTOLEMY_OBLIQUITY_DEG, 60.0)
    assert arctic.shadow_zone == "periskios"
    assert arctic.winter_solstice_shadow is None


# ---------------------------------------------------------------------------
# 5. Ptolemy's Analemma (Heiberg 1907 pp. 190-193)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "ha,dec,lat",
    [
        (-45.0, 23.5, 36.0),
        (30.0, 23.5, 31.0),
        (-60.0, 0.0, 41.9),
        (45.0, -15.0, 45.0),
        (15.0, 20.0, 16.45),  # tropical / north-of-zenith noon case
        (-30.0, -23.5, -33.9),  # southern hemisphere
    ],
)
def test_analemma_three_plane_orthogonal_consistency(ha: float, dec: float, lat: float):
    """All three Analemma moving-plane pairs reconstruct the exact same ray to < 1e-9°."""
    res = analemma_angles(ha, dec, lat)
    assert isinstance(res, AnalemmaResult)
    assert res.max_orthogonal_error_deg < 1e-9
    assert res.direction_cosine_sum == pytest.approx(1.0, abs=1e-12)
    assert res.tangent_product is not None
    assert res.tangent_product == pytest.approx(1.0, abs=1e-12)
    # Ptolemy vs predecessors complementary definitions (Heiberg 1907 p. 191)
    assert res.descensivus_deg + res.ancient_descensivus_deg == pytest.approx(90.0, abs=1e-12)
    assert res.descensivus_plane_deg + res.antiskios_deg == pytest.approx(90.0, abs=1e-12)


def test_analemma_meridian_noon_and_east_west_symmetry():
    # Local noon at Rhodes (36°) on equinox (0°): alt=54°, az=180° (due South), hectemoros=54°
    noon = analemma_angles(0.0, 0.0, 36.0)
    assert noon.altitude_deg == pytest.approx(54.0, abs=1e-12)
    assert noon.azimuth_deg == pytest.approx(180.0, abs=1e-12)
    assert noon.hectemoros_deg == pytest.approx(54.0, abs=1e-12)
    assert noon.hectemoros_ray_arc_deg == pytest.approx(90.0, abs=1e-12)
    assert noon.antiskios_deg == pytest.approx(0.0, abs=1e-12)
    assert noon.max_orthogonal_error_deg < 1e-9

    # Morning (-45°) vs afternoon (+45°) symmetry
    am = analemma_angles(-45.0, 15.0, 36.0)
    pm = analemma_angles(+45.0, 15.0, 36.0)
    assert am.altitude_deg == pytest.approx(pm.altitude_deg, abs=1e-12)
    assert am.hectemoros_deg == pytest.approx(pm.hectemoros_deg, abs=1e-12)
    assert am.horarius_deg == pytest.approx(pm.horarius_deg, abs=1e-12)
    assert am.descensivus_deg == pytest.approx(pm.descensivus_deg, abs=1e-12)
    assert am.antiskios_deg == pytest.approx(pm.antiskios_deg, abs=1e-12)
    assert am.azimuth_deg + pm.azimuth_deg == pytest.approx(360.0, abs=1e-12)
    assert am.u_east == pytest.approx(-pm.u_east, abs=1e-12)


def test_analemma_equinoctial_sunrise_due_east():
    rise = analemma_angles(-90.0, 0.0, 36.0)
    assert rise.altitude_deg == pytest.approx(0.0, abs=1e-12)
    assert rise.azimuth_deg == pytest.approx(90.0, abs=1e-12)
    assert rise.descensivus_deg == pytest.approx(90.0, abs=1e-12)
    assert rise.antiskios_deg == pytest.approx(90.0, abs=1e-12)
    assert rise.max_orthogonal_error_deg < 1e-9


# ---------------------------------------------------------------------------
# 6. Ptolemy's 9-Ring Meteoroscope (Gysembergh, Jones & Zingg 2023)
# ---------------------------------------------------------------------------


def test_meteoroscope_nine_rings_specification():
    assert len(METEOROSCOPE_RINGS) == 9
    assert [r.number for r in METEOROSCOPE_RINGS] == list(range(1, 10))
    keys = [r.key for r in METEOROSCOPE_RINGS]
    assert keys == [
        "bearer",
        "hektemoros",
        "horizon",
        "meridian",
        "revolver",
        "zodiac",
        "astrolabe",
        "upright",
        "all_tilter",
    ]
    assert "φέρων" in METEOROSCOPE_RINGS[0].greek_name
    assert "παγκλινής" in METEOROSCOPE_RINGS[8].greek_name


def test_meteoroscope_ecliptic_to_equatorial_matches_core_and_inverts():
    # On the ecliptic (lat_ecl = 0°): matches core.right_ascension / core.declination exactly
    for lon in [0.0, 35.0, 90.0, 145.5, 210.0, 270.0, 325.25]:
        sol = meteoroscope_ring_settings(
            lon, 0.0, observer_lat_deg=31.0, hour_angle_deg=-30.0
        )
        assert isinstance(sol, MeteoroscopeSolution)
        assert sol.ra_deg == pytest.approx(
            right_ascension(lon, PTOLEMY_OBLIQUITY_DEG), abs=1e-11
        )
        assert sol.dec_deg == pytest.approx(
            declination(lon, PTOLEMY_OBLIQUITY_DEG), abs=1e-11
        )
        assert sol.inverse_lon_error_deg < 1e-11
        assert sol.inverse_lat_error_deg < 1e-11

    # Off-ecliptic star (e.g., Sirius-like β = -39.5°, λ = 104°; Arcturus-like β = +31°, λ = 197°)
    for lon, beta in [(104.0, -39.5), (197.0, 31.0), (149.8, 0.5), (270.0, 66.0)]:
        sol = meteoroscope_ring_settings(
            lon, beta, observer_lat_deg=36.0, lst_deg=150.0
        )
        assert sol.inverse_lon_error_deg < 1e-10
        assert sol.inverse_lat_error_deg < 1e-10
        assert set(sol.ring_angles_deg.keys()) == {r.key for r in METEOROSCOPE_RINGS}


def test_meteoroscope_horizon_katabatike_antiskios_and_rising_amplitude():
    # Summer solstice Sun at Alexandria (31°N), 2h before noon (H = -30°)
    sol = meteoroscope_ring_settings(
        90.0, 0.0, observer_lat_deg=31.0, hour_angle_deg=-30.0
    )
    ana = analemma_angles(-30.0, PTOLEMY_OBLIQUITY_DEG, 31.0)
    assert sol.altitude_deg == pytest.approx(ana.altitude_deg, abs=1e-12)
    assert sol.azimuth_deg == pytest.approx(ana.azimuth_deg, abs=1e-12)
    assert sol.katabatike_ptolemy_deg == pytest.approx(90.0 - ana.altitude_deg, abs=1e-12)
    assert sol.katabatike_ancients_deg == pytest.approx(ana.altitude_deg, abs=1e-12)
    assert sol.antiskios_deg == pytest.approx(ana.antiskios_deg, abs=1e-12)

    # Exact rising amplitude sin(omega) = sin(dec) / cos(phi)
    expected_amp = math.degrees(
        math.asin(
            math.sin(math.radians(PTOLEMY_OBLIQUITY_DEG))
            / math.cos(math.radians(31.0))
        )
    )
    assert sol.rising_amplitude_deg == pytest.approx(expected_amp, abs=1e-12)
    assert sol.semi_diurnal_arc_deg == pytest.approx(
        max_daylight_hours(31.0, PTOLEMY_OBLIQUITY_DEG) * 7.5, abs=1e-11
    )

    # Circumpolar star at 50°N (declination > 40°): never rises/sets
    circ = meteoroscope_ring_settings(90.0, 40.0, observer_lat_deg=50.0)
    assert circ.rising_amplitude_deg is None
    assert circ.semi_diurnal_arc_deg is None


def test_meteoroscope_graduation_precision_quantization():
    for step in (5.0, 10.0, 15.0):
        sol = meteoroscope_ring_settings(
            137.42,
            12.34,
            observer_lat_deg=36.0,
            lst_deg=110.25,
            graduation_step_arcmin=step,
        )
        # Quantized readout never deviates by more than half a tick
        assert sol.max_quantization_error_arcmin <= (step / 2.0) + 1e-9
        assert sol.single_ring_rms_arcmin == pytest.approx(
            step / math.sqrt(12.0), rel=1e-12
        )
    # Default 10' graduation yields realistic ~5'-15' combined multi-ring accuracy budget
    default_sol = meteoroscope_ring_settings(60.0, 5.0, observer_lat_deg=31.0, hour_angle_deg=25.0)
    assert 5.0 <= default_sol.multi_ring_budget_arcmin <= 15.0

    with pytest.raises(ValueError):
        meteoroscope_ring_settings(0.0, lst_deg=10.0, hour_angle_deg=10.0)


# ---------------------------------------------------------------------------
# 7. Module Architecture & Zero-Dependency / Clean-Room Checks
# ---------------------------------------------------------------------------


def test_sphaera_zero_external_dependencies_and_all_exports():
    mod_path = Path(sphaera.__file__)
    tree = ast.parse(mod_path.read_text(encoding="utf-8"))
    allowed_imports = {"__future__", "math", "dataclasses", "typing", "core"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in allowed_imports
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert mod.split(".")[0] in allowed_imports

    # Every symbol declared in __all__ exists on module
    assert len(sphaera.__all__) >= 30
    for name in sphaera.__all__:
        assert hasattr(sphaera, name), f"Missing export {name}"


def test_sphaera_public_docstrings_and_citations():
    """Verify every curated city and meteoroscope ring carries non-empty scholarly metadata."""
    assert sphaera.__doc__ and "Almagest" in sphaera.__doc__
    assert all(len(c.source_citation) >= 10 for c in NOTEWORTHY_CITIES)
    assert all(r.greek_name and r.english_name for r in METEOROSCOPE_RINGS)
