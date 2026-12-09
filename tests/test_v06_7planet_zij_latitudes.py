"""v0.6: Ptolemy Book XIII vs Handy Tables latitudes; Almagest / Handy Tables / Alfonsine 7-planet ephemerides."""

from __future__ import annotations

import math

import pytest

from sidera.core import signed_diff
from sidera.ephem import julday, planet_state
from sidera.historical_ephem import (
    ALFONSINE_PROVENANCE,
    BODIES,
    HT_RADICES,
    HT_SUN_APOGEE,
    JD_UT_ALFONSO_EPOCH,
    alfonsine_positions,
    alfonsine_precession,
    almagest_positions,
    compare_historical_ephemerides,
    handy_tables_positions,
)
from sidera.ptolemy import sexagesimal
from sidera.ptolemy_latitudes import (
    RATE_MOON_NODE,
    RATE_MOON_NODE_SEXAG,
    TOOMER_XIII5_MAXIMA,
    almagest_geometry,
    almagest_latitude_from_geometry,
    almagest_latitude_maxima,
    almagest_moon_latitude,
    compare_latitudes,
    handy_tables_latitude_from_geometry,
    handy_tables_latitude_maxima,
)

ARCMIN = 1.0 / 60.0


# --------------------------------------------------------------------------- latitudes

def test_lunar_node_rate_matches_almagest_sexagesimal():
    assert RATE_MOON_NODE == pytest.approx(RATE_MOON_NODE_SEXAG, abs=1e-9)
    assert RATE_MOON_NODE < 0.0


@pytest.mark.parametrize("body", ["Saturn", "Jupiter", "Mars"])
def test_outer_planet_maxima_match_toomer_xiii5(body):
    got = almagest_latitude_maxima(body)
    want = TOOMER_XIII5_MAXIMA[body]
    assert got["north"] == pytest.approx(want["north"], abs=3 * ARCMIN)
    assert got["south"] == pytest.approx(want["south"], abs=3 * ARCMIN)


@pytest.mark.parametrize("body,slant_tol", [("Venus", 3 * ARCMIN), ("Mercury", 15 * ARCMIN)])
def test_inner_planet_maxima_match_toomer_xiii5(body, slant_tol):
    got = almagest_latitude_maxima(body)
    want = TOOMER_XIII5_MAXIMA[body]
    assert got["inclination"] == pytest.approx(want["inclination"], abs=3 * ARCMIN)
    assert got["slant"] == pytest.approx(want["slant"], abs=slant_tol)


def test_lunar_latitude_bounded_by_five_degrees():
    jd0 = julday(1252, 6, 1, 12.0)
    betas = [almagest_moon_latitude(jd0 + 0.37 * i).beta_deg for i in range(400)]
    assert max(abs(b) for b in betas) <= 5.0 + 1e-9
    assert max(betas) > 4.95 and min(betas) < -4.95


@pytest.mark.parametrize("year,month,day", [(150, 1, 1), (1252, 6, 1), (1504, 5, 25)])
def test_lunar_latitude_tracks_modern(year, month, day):
    jd = julday(year, month, day, 12.0)
    assert abs(almagest_moon_latitude(jd).beta_deg - planet_state(jd, "Moon").lat) < 1.0


def test_handy_tables_maxima_and_differences():
    # Outer planets: epicycle parallel to the ecliptic lowers Saturn/Jupiter, Mars 1;50 raises north.
    assert handy_tables_latitude_maxima("Saturn")["north"] < almagest_latitude_maxima("Saturn")["north"]
    assert handy_tables_latitude_maxima("Mars")["north"] > almagest_latitude_maxima("Mars")["north"]
    assert 8.0 < handy_tables_latitude_maxima("Venus")["south"] < 9.5
    rows = compare_latitudes(julday(1504, 5, 25, 12.0))
    assert [r["body"] for r in rows] == ["Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"]
    for r in rows:
        assert r["delta_beta_deg"] == pytest.approx(r["beta_handy_tables_deg"] - r["beta_almagest_deg"], abs=2e-5)
        assert abs(r["delta_beta_deg"]) < 2.5
    assert abs(next(r for r in rows if r["body"] == "Mars")["delta_beta_deg"]) > 0.1


@pytest.mark.parametrize("body", ["Venus", "Mars", "Saturn"])
def test_handy_tables_latitudes_improve_on_almagest(body):
    jds = [julday(150, 1, 1, 12.0) + 211.7 * i for i in range(120)]
    ea = eh = 0.0
    for jd in jds:
        g = almagest_geometry(body, jd)
        ref = planet_state(jd, body).lat
        ea += (almagest_latitude_from_geometry(body, g).beta_deg - ref) ** 2
        eh += (handy_tables_latitude_from_geometry(body, g).beta_deg - ref) ** 2
    assert math.sqrt(eh / len(jds)) < math.sqrt(ea / len(jds))


# --------------------------------------------------------------------------- Handy Tables

def test_handy_tables_epoch_and_closeness_to_almagest():
    assert HT_RADICES["Sun"]["apogee0"] == HT_SUN_APOGEE == 66.0
    jd = julday(150, 1, 1, 12.0)
    ht, alm = handy_tables_positions(jd), almagest_positions(jd)
    for b in BODIES:
        assert abs(signed_diff(ht[b].lon_deg, alm[b].lon_deg)) < 0.2
    assert ht["Sun"].lon_deg != alm["Sun"].lon_deg


# --------------------------------------------------------------------------- Alfonsine

def test_alfonsine_precession_at_epoch():
    p = alfonsine_precession(JD_UT_ALFONSO_EPOCH)
    assert p.total_deg == pytest.approx(17.25, abs=0.1)
    sun_apogee = alfonsine_positions(JD_UT_ALFONSO_EPOCH)["Sun"].apogee_deg
    assert sun_apogee == pytest.approx(sexagesimal(88, 40), abs=0.1)
    assert "Ratdolt 1483" in ALFONSINE_PROVENANCE["planet_and_moon_radices"]
    assert "68" in ALFONSINE_PROVENANCE["planet_and_moon_radices"]


def _residuals(jd, model):
    pos = model(jd)
    out = {b: signed_diff(pos[b].lon_deg, planet_state(jd, b).lon) for b in BODIES}
    out["AscendingNode"] = signed_diff(pos["AscendingNode"].lon_deg, planet_state(jd, "MeanNode").lon)
    return out


def test_alfonsine_1252_epoch():
    res = _residuals(julday(1252, 6, 1, 12.0), alfonsine_positions)
    for b in ("Sun", "AscendingNode"):
        assert abs(res[b]) < 0.3, (b, res[b])
    assert abs(res["Moon"]) < 0.6, res["Moon"]
    assert max(abs(v) for v in res.values()) < 2.0
    # Legacy reconstructed_1252 fallback remains available for comparison
    res_rec = _residuals(julday(1252, 6, 1, 12.0), lambda j: alfonsine_positions(j, radix_mode="reconstructed_1252"))
    for b in ("Sun", "Moon", "AscendingNode"):
        assert abs(res_rec[b]) < 0.3, (b, res_rec[b])


def test_alfonsine_1436():
    res = _residuals(julday(1436, 6, 6, 12.0), alfonsine_positions)
    assert max(abs(v) for b, v in res.items() if b != "Mercury") < 1.5
    assert abs(res["Mercury"]) < 2.0


def test_alfonsine_1504_great_conjunction_in_cancer():
    jd = julday(1504, 5, 25, 12.0)
    alf, alm = alfonsine_positions(jd), almagest_positions(jd)
    for b in ("Jupiter", "Saturn"):
        modern = planet_state(jd, b).lon
        assert 90.0 <= alf[b].lon_deg < 120.0
        assert abs(signed_diff(alf[b].lon_deg, modern)) < 2.0
        assert signed_diff(alm[b].lon_deg, modern) < -4.0
    assert abs(signed_diff(alf["Jupiter"].lon_deg, alf["Saturn"].lon_deg)) < 2.0
    res = _residuals(jd, alfonsine_positions)
    assert max(abs(v) for b, v in res.items() if b != "Mercury") < 1.5


def test_compare_table_shape():
    rows = compare_historical_ephemerides(julday(1504, 5, 25, 12.0))
    assert [r["body"] for r in rows] == list(BODIES) + ["AscendingNode", "DescendingNode"]
    asc, desc = rows[-2], rows[-1]
    assert asc["alias"] == "Caput Draconis" and desc["alias"] == "Cauda Draconis"
    for k in ("swiss", "almagest", "handy_tables", "alfonsine"):
        assert abs(signed_diff(desc[f"{k}_lon_deg"], asc[f"{k}_lon_deg"])) == pytest.approx(180.0, abs=1e-3)
    for r in rows[:7]:
        for k in ("almagest", "handy_tables", "alfonsine"):
            assert f"{k}_dlon_deg" in r and f"{k}_lat_deg" in r
        if r["body"] != "Sun":
            assert abs(r["alfonsine_lat_deg"] - r["swiss_lat_deg"]) < 1.5
