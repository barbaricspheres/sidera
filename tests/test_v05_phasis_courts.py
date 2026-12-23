"""Tests for sidera.phasis (stars, heliacal phases, parans, Goal-Year) and sidera.courts."""

from __future__ import annotations

import math

import pytest

from sidera import courts, phasis
from sidera.core import signed_diff
from sidera.ephem import julday, revjul

REQUIRED_STARS = (
    "Aldebaran Regulus Spica Antares Sirius Fomalhaut Vega Arcturus Procyon Pollux Castor Capella "
    "Betelgeuse Rigel Altair Deneb Algol Alcyone Vindemiatrix Denebola Canopus Achernar Bellatrix "
    "Alphard Alphecca Zubenelgenubi Zubeneschamali Scheat Markab Rasalhague"
).split()

AUGSBURG_LON = 10.0 + 54.0 / 60.0
WOLF_LAT = 48.0 + 8.0 / 60.0
BEIRUT_LON = 35.5
SEYRIG_LAT = 33.0 + 40.0 / 60.0


# ----------------------------------------------------------------- catalogue


def test_catalogue_has_thirty_required_stars():
    assert len(phasis.BRIGHT_STARS) == 30
    assert set(REQUIRED_STARS) == set(phasis.BRIGHT_STARS)
    assert phasis.get_star("Pleiades").name == "Alcyone"
    with pytest.raises(KeyError):
        phasis.get_star("Nonesuch")


@pytest.mark.parametrize(
    "name,lon,lat",
    [
        ("Regulus", 149.829, 0.465),
        ("Spica", 203.841, -2.055),
        ("Aldebaran", 69.789, -5.467),
        ("Antares", 249.763, -4.570),
        ("Sirius", 104.081, -39.605),
    ],
)
def test_j2000_ecliptic_positions(name, lon, lat):
    p = phasis.precess_star_to_jd(name, phasis.J2000_JD)
    assert abs(signed_diff(p.lon, lon)) < 0.02
    assert abs(p.lat - lat) < 0.02


def test_precession_identity_and_rate():
    s = phasis.get_star("Spica")
    ra, dec = phasis.precess_equatorial_from_j2000(s.ra, s.dec, phasis.J2000_JD)
    assert abs(ra - s.ra) < 1e-9 and abs(dec - s.dec) < 1e-9
    d_century = signed_diff(phasis.star_lon_at_year("Spica", 2100.0), phasis.star_lon_at_year("Spica", 2000.0))
    assert abs(d_century - 1.397) < 0.01  # ~50.3"/yr general precession


def test_coordinate_roundtrip():
    for lon, lat in [(0.0, 0.0), (123.4, 5.6), (301.2, -40.1), (89.9, 66.0)]:
        ra, dec = phasis.ecliptic_to_equatorial(lon, lat, 23.44)
        l2, b2 = phasis.equatorial_to_ecliptic(ra, dec, 23.44)
        assert abs(signed_diff(l2, lon)) < 1e-9 and abs(b2 - lat) < 1e-9


def test_almagest_offsets_and_achernar_absent():
    rows = phasis.almagest_offset_audit()
    assert len(rows) == 29
    verified = [r for r in rows if r["verified"]]
    assert len(verified) == 29
    assert not any(r["flag"] for r in rows), [r for r in rows if r["flag"]]
    for r in verified:
        assert 0.5 < r["offset_deg"] < 2.5, r  # Ptolemy's ~1 degree systematic lag
    # Spot-check verified Toomer (1984) Books VII.5-VIII.1 coordinates
    assert phasis.BRIGHT_STARS["Fomalhaut"].almagest_lat == pytest.approx(-(20.0 + 20.0 / 60.0))
    assert phasis.BRIGHT_STARS["Procyon"].almagest_lon == pytest.approx(60.0 + 29.0 + 10.0 / 60.0)
    assert phasis.BRIGHT_STARS["Castor"].almagest_lon == pytest.approx(60.0 + 23.0 + 20.0 / 60.0)
    assert phasis.BRIGHT_STARS["Pollux"].almagest_lon == pytest.approx(60.0 + 26.0 + 40.0 / 60.0)
    assert phasis.BRIGHT_STARS["Deneb"].almagest_lon == pytest.approx(300.0 + 9.0 + 10.0 / 60.0)
    assert phasis.BRIGHT_STARS["Algol"].almagest_lon == pytest.approx(29.0 + 40.0 / 60.0)
    assert phasis.BRIGHT_STARS["Algol"].almagest_lat == pytest.approx(23.0)
    assert phasis.BRIGHT_STARS["Alcyone"].almagest_lon == pytest.approx(30.0 + 2.0 + 30.0 / 60.0)
    assert phasis.BRIGHT_STARS["Vindemiatrix"].almagest_lon == pytest.approx(150.0 + 12.0 + 10.0 / 60.0)
    assert phasis.BRIGHT_STARS["Alphard"].almagest_lon == pytest.approx(120.0)
    assert phasis.BRIGHT_STARS["Zubeneschamali"].almagest_lat == pytest.approx(8.0 + 50.0 / 60.0)
    assert phasis.BRIGHT_STARS["Scheat"].almagest_lon == pytest.approx(330.0 + 2.0 + 10.0 / 60.0)
    assert phasis.BRIGHT_STARS["Markab"].almagest_lon == pytest.approx(300.0 + 26.0 + 40.0 / 60.0)
    assert phasis.BRIGHT_STARS["Rasalhague"].almagest_lon == pytest.approx(210.0 + 24.0 + 50.0 / 60.0)
    assert phasis.BRIGHT_STARS["Achernar"].almagest_lon is None
    assert phasis.BRIGHT_STARS["Achernar"].almagest_verified is True
    assert "theta Eridani" in phasis.BRIGHT_STARS["Achernar"].note


def test_tetrabiblos_temperaments():
    assert phasis.BRIGHT_STARS["Regulus"].temperament == ("Mars", "Jupiter")
    assert phasis.BRIGHT_STARS["Spica"].temperament[0] == "Venus"
    assert phasis.BRIGHT_STARS["Aldebaran"].temperament == ("Mars",)
    assert phasis.BRIGHT_STARS["Alcyone"].temperament == ("Moon", "Mars")
    for s in phasis.BRIGHT_STARS.values():
        assert 1 <= len(s.temperament) <= 2


def test_gaurico_precession_1530():
    g = phasis.gaurico_precession_1530("Regulus")
    assert abs(g["errors_deg"]["alfonsine_mean"]) < 3.0
    assert g["errors_deg"]["ptolemaic_rate"] < -5.0  # 1 deg/century is far too slow
    assert abs(signed_diff(g["alfonsine_frozen_lon"], 122.5 + 17.0 + 8.0 / 60.0)) < 1e-9
    assert phasis.gaurico_precession_1530("Achernar")["alfonsine_mean_lon"] is None


# ----------------------------------------------------------------- arcus visionis


def test_arcus_visionis_values():
    assert phasis.arcus_visionis("Saturn") == 11.0
    assert phasis.arcus_visionis("Jupiter") == 10.0
    assert phasis.arcus_visionis("Mars") == 11.5
    assert phasis.arcus_visionis("Venus") == 5.0
    assert phasis.arcus_visionis("Mercury") == 10.0
    assert phasis.arcus_visionis("Regulus") == pytest.approx(12.35)
    assert phasis.arcus_visionis("Sirius", override=7.5) == 7.5


def test_sirius_heliacal_rising_ad139_memphis():
    # Censorinus: the Sothic rising coincided with Egyptian New Year (~20 July Julian) in AD 139.
    r = phasis.find_heliacal_events_in_year("Sirius", 139, 29.85, 31.25)
    ev = phasis.first_event(r, "heliacal_rising")
    assert ev is not None
    y, m, d, _ = revjul(ev["jd_event"])
    assert (y, m) == (139, 7) and 15 <= d <= 23
    assert ev["depression_deg"] >= r["arcus_visionis_deg"]
    hs = phasis.first_event(r, "heliacal_setting")
    assert hs is not None and hs["jd_event"] < ev["jd_event"]


def test_venus_inferior_conjunction_2020():
    r = phasis.find_heliacal_events_in_year("Venus", 2020, 40.0, 0.0)
    conj = julday(2020, 6, 3, 18.0)
    last = phasis.first_event(r, "heliacal_setting")
    first = phasis.first_event(r, "heliacal_rising")
    assert last is not None and first is not None
    assert 0 < conj - last["jd_event"] < 12
    assert 0 < first["jd_event"] - conj < 12


def test_jupiter_heliacal_rising_2020():
    r = phasis.find_heliacal_events_in_year("Jupiter", 2020, 40.0, 0.0)
    ev = phasis.first_event(r, "heliacal_rising")
    y, m, d, _ = revjul(ev["jd_event"])
    assert (y, m) == (2020, 1)
    assert phasis.first_event(r, "acronychal_rising") is not None


def test_never_rising_and_circumpolar():
    r = phasis.find_heliacal_events_in_year("Canopus", 1558, WOLF_LAT, AUGSBURG_LON)
    assert r["events"] == [] and r["circumpolar_or_hidden"]
    st = phasis.heliacal_phase_status(julday(1558, 1, 1, 12.0), "Capella", 60.0, 0.0)
    assert st["never_crosses_horizon"]


def test_heliacal_phase_status_after_rising():
    st = phasis.heliacal_phase_status(julday(139, 8, 15, 12.0), "Sirius", 29.85, 31.25)
    assert st["rising_visible"] and st["rising"]["half"] == "morning"
    d = phasis.solar_depression_at_star_rise_set(julday(139, 8, 15, 12.0), "Sirius", 29.85, 31.25, "rising")
    assert d["depression_deg"] > 9.5


# ----------------------------------------------------------------- parans


def test_parans_j2000():
    jd = julday(2000, 1, 1, 12.0)
    ps = phasis.compute_star_parans(jd, 40.0, orb_deg=1.0, lon_deg=0.0)
    assert ps and all(p["orb_deg"] <= 1.0 for p in ps)
    assert [p["orb_deg"] for p in ps] == sorted(p["orb_deg"] for p in ps)
    top = {(p["star"], p["star_angle"], p["planet"], p["planet_angle"]) for p in ps[:2]}
    assert ("Sirius", "culminating", "Sun", "anti-culminating") in top
    # at a rising paran the star stands on the (geometric) horizon
    for p in ps:
        if p["star_angle"] == "rising" and p["orb_deg"] < 0.2:
            pos = phasis.precess_star_to_jd(p["star"], p["jd_ut"])
            alt = phasis.altitude_deg(pos.ra, pos.dec, p["jd_ut"], 40.0, 0.0)
            assert abs(alt) < 0.6
            break


def test_angle_ramcs_never_rises():
    r = phasis.angle_ramcs(0.0, -60.0, 48.0)
    assert r["rising"] is None and r["setting"] is None and r["culminating"] == 0.0


# ----------------------------------------------------------------- Goal-Year


def test_goal_year_periods_table():
    assert [g.years for g in phasis.GOAL_YEAR_PERIODS["Jupiter"]] == [71, 83]
    assert [g.years for g in phasis.GOAL_YEAR_PERIODS["Mars"]] == [47, 79]
    assert phasis.GOAL_YEAR_PERIODS["Saturn"][0].years == 59
    assert phasis.GOAL_YEAR_PERIODS["Venus"][0].years == 8
    assert phasis.GOAL_YEAR_PERIODS["Mercury"][0].years == 46
    assert phasis.GOAL_YEAR_PERIODS["Moon"][0].synodic_periods == 223


@pytest.mark.parametrize("jd", [julday(2024, 6, 1, 0.0), julday(-300, 3, 1, 0.0)])
def test_goal_year_returns(jd):
    for body in phasis.GOAL_YEAR_PERIODS:
        for a in phasis.audit_goal_year_return(body, jd):
            assert abs(a["synodic_residual_cycles"]) < 0.02
            lim = 1.5 if body in ("Venus", "Moon") else 8.0
            assert abs(a["delta_elongation_deg"]) < lim, a
    with pytest.raises(ValueError):
        phasis.audit_goal_year_return("Sun", jd)


# ----------------------------------------------------------------- planetary hours


def test_wolf_1558_augsburg_saturday_sun_hour():
    jd = courts.jd_from_local_mean_time(1558, 1, 1, 10.25, AUGSBURG_LON)
    for h0 in (-0.8333, 0.0):
        ph = courts.planetary_hours_at(jd, WOLF_LAT, AUGSBURG_LON, h0)
        assert ph.civil_weekday == "Saturday" and ph.planetary_day_ruler == "Saturn"
        assert ph.is_day and ph.seasonal_hour == 4 and ph.hour_ruler == "Sun"
        assert 40.0 < ph.hour_length_minutes < 46.0


def test_seyrig_gem_ad215_beirut():
    jd = courts.jd_from_local_mean_time(215, 6, 23, 1.0 + 46.0 / 60.0, BEIRUT_LON)
    ph = courts.planetary_hours_at(jd, SEYRIG_LAT, BEIRUT_LON)
    assert ph.civil_weekday == "Friday"
    # before sunrise, so still the night of the planetary day of Thursday (Jupiter)
    assert ph.planetary_day_name == "Thursday" and ph.planetary_day_ruler == "Jupiter"
    assert not ph.is_day
    assert 8.0 < ph.seasonal_hours_elapsed < 8.5  # eight night hours complete
    assert ph.seasonal_hour == 9 and ph.hour_ruler == "Saturn"
    # the 8th night hour ended less than a quarter hour before the recorded time
    assert 0 < (jd - ph.hour_start_jd) * 1440.0 < 15.0


def test_planetary_hour_table_cycle():
    jd = julday(2024, 3, 20, 12.0)
    tab = courts.planetary_hour_table(jd, 0.0, 0.0)
    assert len(tab) == 24
    ph = courts.planetary_hours_at(jd, 0.0, 0.0)
    assert tab[0]["ruler"] == ph.planetary_day_ruler == tab[7]["ruler"]
    nxt = courts.CHALDEAN_ORDER[(courts.CHALDEAN_ORDER.index(tab[23]["ruler"]) + 1) % 7]
    assert nxt == courts.DAY_RULERS[(courts.DAY_RULERS.index(ph.planetary_day_ruler) + 1) % 7]
    assert 59.0 < ph.day_hour_length_minutes < 62.0  # equinox at the equator


def test_elect_jupiter_hours_week():
    jd0 = julday(1490, 5, 1, 12.0)
    w = courts.elect_planetary_hour_windows(jd0, jd0 + 7.0, 45.46, 9.19, "Jupiter")
    assert 22 <= len(w) <= 26
    assert all(r["ruler"] == "Jupiter" for r in w)


# ----------------------------------------------------------------- decumbiture


def test_decumbiture_stations():
    jd = courts.jd_from_local_mean_time(1500, 3, 1, 9.0, 9.19)
    d = courts.compute_decumbiture_crises(jd, 45.46, 9.19)
    st = d["stations"]
    assert [s["arc_deg"] for s in st] == [45, 90, 135, 180, 225, 270, 315, 360]
    days = [s["days_after_onset"] for s in st]
    assert days == sorted(days)
    assert 6.0 < days[1] < 8.5 and 12.5 < days[3] < 15.5 and 19.0 < days[5] < 22.5 and 26.5 < days[7] < 28.5
    for s in st:
        assert abs(signed_diff(s["moon_lon"], d["moon_lon_onset"] + s["arc_deg"])) < 1e-4
    assert d["planetary_hour_onset"]["hour_ruler"] in courts.CHALDEAN_ORDER


# ----------------------------------------------------------------- cosmology


def test_ptolemaic_spheres_and_models():
    gaps = {(g["inner"], g["outer"]): g["gap_re"] for g in courts.ptolemaic_sphere_contiguity()}
    assert gaps[("Venus", "Sun")] == pytest.approx(81.0)
    assert gaps[("Mars", "Jupiter")] == 0.0
    assert set(courts.COSMOLOGICAL_MODELS) == {"ptolemy", "copernicus", "tycho", "bruno"}
    assert courts.COSMOLOGICAL_MODELS["bruno"]["universe_radius_re"] == math.inf


def test_compare_distances_and_tycho():
    rows = {r["body"]: r for r in courts.compare_cosmological_distances()}
    assert rows["Saturn"]["ptolemy_max_re"] == 19865.0
    for p in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        assert abs(rows[p]["copernicus_ratio_error"]) < 0.05
    t = courts.mars_sun_orbit_intersection()
    assert t["orbits_intersect"] and not t["solid_spheres_possible"]
    assert t["mars_nearer_than_sun_at_opposition"]


def test_comet_1577_parallax():
    c = courts.comet_parallax_sphere_test(15.0)
    assert 228.0 < c["distance_re"] < 230.0
    assert c["supralunar"] and c["ptolemaic_region"] == "Venus"
    assert "incompatible" in c["verdict"]
    m = courts.comet_parallax_sphere_test(60.0, is_upper_bound=False)
    assert not m["supralunar"] and m["ptolemaic_region"] == "Moon"
    b = courts.annual_stellar_parallax_bound(1.0)
    assert b["min_star_distance_au"] == pytest.approx(3437.75, abs=0.01)
