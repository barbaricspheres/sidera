"""Seven-planet plus lunar-node ephemerides from three historical table traditions.

Engines
-------
1. ``almagest_positions``      Ptolemy, Almagest (Nabonassar epoch; ``sidera.ptolemy``), with Book XIII
                               latitudes and the mean lunar nodes.
2. ``handy_tables_positions``  Ptolemy, Handy Tables (Procheiroi Kanones). Epoch: Philip Arrhidaeus 1,
                               Thoth 1, Alexandria noon (324 BC Nov 12, JD 1603398.0). The Almagest mean
                               motions and models carried forward 424 Egyptian years (154,760 days), the
                               radices rounded to the arcminute as the Handy Tables print them, the solar
                               apogee rounded to 66 deg, and the Handy Tables latitude theory.
3. ``alfonsine_positions``     Alfonsine-structure engine. Epoch: Alfonso X accession, Toledo noon
                               (AD 1252 Jun 1, JD 2178503.0). Mean motions counted in the eighth sphere;
                               tropical longitude = eighth-sphere longitude + linear motion of the eighth
                               sphere (360 deg in 49,000 Julian years) + access and recess (9 deg amplitude,
                               7,000-year period; Chabas & Goldstein 2003; Poulle 1984). Apogees are fixed in
                               the eighth sphere. Ptolemaic geometry: equant + epicycle (Mercury crank),
                               prosneusis lunar model, solar eccentricity 2;16 (greatest equation 2;10).

Provenance of the Alfonsine numbers (see ``ALFONSINE_PROVENANCE``): the structure, the precession
and trepidation constants, the solar mean motion 0;59,8,19,37,19,13,56 deg/day, the solar radix
77;25 and the eighth-sphere apogee radices at the Incarnation are table values carried in the
literature. The planetary and lunar epoch radices and the non-solar mean motions are a
**reconstruction** (modern mean elements of date at the Toledo epoch, rounded to the arcminute),
standing in until the printed Parisian radices are transcribed. Residuals against modern theory
therefore measure the Alfonsine geometry and precession model, not the accuracy of the printed
Alfonsine radices.

``compare_historical_ephemerides(jd_ut)`` returns one row per body (Sun..Saturn, AscendingNode,
DescendingNode) with Swiss Ephemeris longitude and latitude beside all three engines.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .core import norm360, signed_diff
from .ptolemy import (
    JD_UT_NABONASSAR_EPOCH,
    MOON_ANOM_0,
    MOON_E,
    MOON_EPICYCLE,
    MOON_LAT_0,
    MOON_LON_0,
    MOON_R,
    PLANET_PARAMS,
    PTOLEMY_PRECESSION_DEG_PER_DAY,
    RATE_MOON_ANOM,
    RATE_MOON_LAT,
    RATE_MOON_LON,
    RATE_SUN_LON,
    SUN_E,
    SUN_LON_0,
    almagest_all_planets,
    sexagesimal,
)
from .ptolemy_latitudes import (
    RATE_MOON_NODE,
    EpicycleGeometry,
    almagest_latitude_from_geometry,
    epicycle_geometry,
    handy_tables_latitude_from_geometry,
    almagest_geometry,
    almagest_moon_latitude,
    lunar_latitude_from_elements,
)

DEG = math.pi / 180.0

BODIES: tuple[str, ...] = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")
NODE_BODIES: tuple[str, ...] = ("AscendingNode", "DescendingNode")
NODE_ALIASES: dict[str, str] = {"AscendingNode": "Caput Draconis", "DescendingNode": "Cauda Draconis"}


@dataclass(frozen=True)
class HistoricalPosition:
    body: str
    model: str
    lon_deg: float
    lat_deg: float
    mean_lon_deg: float | None = None
    apogee_deg: float | None = None

    def to_dict(self) -> dict:
        return {
            "body": self.body,
            "model": self.model,
            "lon_deg": round(self.lon_deg, 5),
            "lat_deg": round(self.lat_deg, 5),
            "mean_lon_deg": None if self.mean_lon_deg is None else round(self.mean_lon_deg, 5),
            "apogee_deg": None if self.apogee_deg is None else round(self.apogee_deg, 4),
        }


# ---------------------------------------------------------------------------
# Shared Ptolemaic kernels
# ---------------------------------------------------------------------------

def eccentric_sun(mean_lon: float, apogee: float, e: float) -> float:
    """True solar longitude on a simple eccentre of eccentricity ``e`` (R = 60)."""
    k = (mean_lon - apogee) * DEG
    return norm360(apogee + math.degrees(math.atan2(60.0 * math.sin(k), e + 60.0 * math.cos(k))))


def prosneusis_moon(sun_mean: float, mean_lon: float, mean_anom: float) -> tuple[float, float]:
    """Almagest V lunar model; returns (true longitude, equation of anomaly)."""
    d2 = 2.0 * (mean_lon - sun_mean) * DEG
    rho = MOON_E * math.cos(d2) + math.sqrt(MOON_R * MOON_R - (MOON_E * math.sin(d2)) ** 2)
    c3 = math.degrees(math.atan2(MOON_E * math.sin(d2), rho + MOON_E * math.cos(d2)))
    ar = (mean_anom + c3) * DEG
    eq = math.degrees(math.atan2(-MOON_EPICYCLE * math.sin(ar), rho + MOON_EPICYCLE * math.cos(ar)))
    return norm360(mean_lon + eq), eq


def _node_rows(model: str, asc: float) -> dict[str, HistoricalPosition]:
    return {
        "AscendingNode": HistoricalPosition("AscendingNode", model, norm360(asc), 0.0),
        "DescendingNode": HistoricalPosition("DescendingNode", model, norm360(asc + 180.0), 0.0),
    }


# ---------------------------------------------------------------------------
# Almagest
# ---------------------------------------------------------------------------

def almagest_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Almagest 7 planets with Book XIII latitudes, plus mean lunar nodes."""
    lon = almagest_all_planets(jd_ut)
    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition("Sun", "almagest", lon["Sun"].true_lon_deg, 0.0, lon["Sun"].mean_lon_deg, lon["Sun"].apogee_deg)
    }
    moon = almagest_moon_latitude(jd_ut)
    out["Moon"] = HistoricalPosition("Moon", "almagest", lon["Moon"].true_lon_deg, moon.beta_deg, lon["Moon"].mean_lon_deg)
    for b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        lat = almagest_latitude_from_geometry(b, almagest_geometry(b, jd_ut))
        out[b] = HistoricalPosition(b, "almagest", lon[b].true_lon_deg, lat.beta_deg, lon[b].mean_lon_deg, lon[b].apogee_deg)
    out.update(_node_rows("almagest", moon.ascending_node_deg))
    return out


# ---------------------------------------------------------------------------
# Handy Tables
# ---------------------------------------------------------------------------

JD_PHILIP_NOON: float = 1603398.0
JD_UT_PHILIP_EPOCH: float = JD_PHILIP_NOON - 30.0 / 360.0
NAB_TO_PHILIP_DAYS: float = 424 * 365.0   # 154,760 days
HT_SUN_APOGEE: float = 66.0


def _arcmin(x: float) -> float:
    return round(norm360(x) * 60.0) / 60.0


#: Handy Tables radices at the Philip epoch: Almagest radices + 154,760 days, rounded to 1'.
HT_RADICES: dict[str, dict[str, float]] = {
    "Sun": {"lon0": _arcmin(SUN_LON_0 + RATE_SUN_LON * NAB_TO_PHILIP_DAYS), "apogee0": HT_SUN_APOGEE},
    "Moon": {
        "lon0": _arcmin(MOON_LON_0 + RATE_MOON_LON * NAB_TO_PHILIP_DAYS),
        "anom0": _arcmin(MOON_ANOM_0 + RATE_MOON_ANOM * NAB_TO_PHILIP_DAYS),
        "lat0": _arcmin(MOON_LAT_0 + RATE_MOON_LAT * NAB_TO_PHILIP_DAYS),
    },
}
for _b, _p in PLANET_PARAMS.items():
    HT_RADICES[_b] = {
        "lon0": _arcmin(_p["lon0"] + _p["rate_lon"] * NAB_TO_PHILIP_DAYS),
        "anom0": _arcmin(_p["anom0"] + _p["rate_anom"] * NAB_TO_PHILIP_DAYS),
        "apogee0": _arcmin(_p["apogee0"] + PTOLEMY_PRECESSION_DEG_PER_DAY * NAB_TO_PHILIP_DAYS),
    }


def handy_tables_geometry(body: str, jd_ut: float) -> EpicycleGeometry:
    t = jd_ut - JD_UT_PHILIP_EPOCH
    p, r0 = PLANET_PARAMS[body], HT_RADICES[body]
    return epicycle_geometry(
        body,
        mean_lon=norm360(r0["lon0"] + p["rate_lon"] * t),
        mean_anom=norm360(r0["anom0"] + p["rate_anom"] * t),
        apogee=norm360(r0["apogee0"] + PTOLEMY_PRECESSION_DEG_PER_DAY * t),
        e=p["e"],
        r=p["r"],
    )


def handy_tables_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Handy Tables 7 planets with Handy Tables latitudes, plus mean lunar nodes."""
    t = jd_ut - JD_UT_PHILIP_EPOCH
    sun_mean = norm360(HT_RADICES["Sun"]["lon0"] + RATE_SUN_LON * t)
    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition("Sun", "handy_tables", eccentric_sun(sun_mean, HT_SUN_APOGEE, SUN_E), 0.0, sun_mean, HT_SUN_APOGEE)
    }
    rm = HT_RADICES["Moon"]
    m_lon = norm360(rm["lon0"] + RATE_MOON_LON * t)
    m_anom = norm360(rm["anom0"] + RATE_MOON_ANOM * t)
    m_arg = norm360(rm["lat0"] + RATE_MOON_LAT * t)
    true_lon, eq = prosneusis_moon(sun_mean, m_lon, m_anom)
    lat = lunar_latitude_from_elements(m_lon, m_arg, eq)
    out["Moon"] = HistoricalPosition("Moon", "handy_tables", true_lon, lat.beta_deg, m_lon)
    for b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        g = handy_tables_geometry(b, jd_ut)
        beta = handy_tables_latitude_from_geometry(b, g).beta_deg
        out[b] = HistoricalPosition(b, "handy_tables", g.true_lon_deg, beta, None, g.apogee_deg)
    out.update(_node_rows("handy_tables", lat.ascending_node_deg))
    return out


# ---------------------------------------------------------------------------
# Alfonsine Tables (Toledo 1252 epoch, eighth-sphere motions)
# ---------------------------------------------------------------------------

JD_ALFONSO_NOON: float = 2178503.0
TOLEDO_EAST_LON_DEG: float = -4.02
JD_UT_ALFONSO_EPOCH: float = JD_ALFONSO_NOON - TOLEDO_EAST_LON_DEG / 360.0
JD_INCARNATION_NOON: float = 1721424.0    # AD 1 Jan 1 noon (Julian)

ALF_LINEAR_RATE: float = 360.0 / (49000.0 * 365.25)        # deg/day, motion of the eighth sphere
ALF_ACCESS_RATE: float = 360.0 / (7000.0 * 365.25)         # deg/day, access and recess
ALF_ACCESS_RADIX_INCARNATION: float = sexagesimal(359, 12, 34)
ALF_LINEAR_RADIX_INCARNATION: float = 0.0
ALF_TREPIDATION_AMPLITUDE: float = 9.0

ALF_SUN_RATE: float = sexagesimal(0, 59, 8, 19, 37, 19) + 13.0 / 60.0 ** 7 + 56.0 / 60.0 ** 8
ALF_SUN_E: float = sexagesimal(2, 16)

#: Eighth-sphere apogee radices at the Incarnation (fixed in the eighth sphere).
ALF_APOGEES_8TH: dict[str, float] = {
    "Sun": sexagesimal(71, 25, 23),
    "Venus": sexagesimal(71, 25, 23),
    "Saturn": sexagesimal(234, 23, 23),
    "Jupiter": sexagesimal(153, 37, 23),
    "Mars": sexagesimal(114, 10, 23),
    "Mercury": sexagesimal(190, 39, 23),
}

#: Tropical radices at the Toledo epoch and mean tropical rates (deg/day).
ALF_RADICES: dict[str, dict[str, float]] = {
    "Sun": {"lon0": sexagesimal(77, 25), "rate_lon": ALF_SUN_RATE},
    "Moon": {"lon0": sexagesimal(348, 44), "anom0": sexagesimal(263, 48), "node0": sexagesimal(183, 46),
             "rate_lon": 13.176396474584804, "rate_anom": 13.064992950184804, "rate_node": -0.052953765615331966},
    "Saturn": {"lon0": sexagesimal(263, 46), "rate_lon": 0.03349790742231348},
    "Jupiter": {"lon0": sexagesimal(16, 32), "rate_lon": 0.08312943941957564},
    "Mars": {"lon0": sexagesimal(182, 2), "rate_lon": 0.5240710868473648},
    "Venus": {"anom0": sexagesimal(45, 17), "rate_anom": 0.6165213744668036},
    "Mercury": {"anom0": sexagesimal(224, 8), "rate_anom": 3.1067297035263515},
}

ALFONSINE_PROVENANCE: dict[str, str] = {
    "structure": "table value: eighth-sphere mean motions + 49,000-yr linear motion + 7,000-yr +/-9 deg access and recess",
    "sun_rate": "table value: 0;59,8,19,37,19,13,56 deg/day (365d 5h 49m 16s)",
    "sun_radix": "table value: 77;25 at Toledo 1252 epoch (as carried in sidera.zij)",
    "apogees": "recalled table values at the Incarnation (eighth sphere): verify against Chabas & Goldstein 2003",
    "access_radix": "recalled table value 359;12,34 at the Incarnation: verify",
    "planet_and_moon_radices": "RECONSTRUCTION: modern mean elements of date at the Toledo epoch, rounded to 1'",
    "planet_and_moon_rates": "RECONSTRUCTION: modern mean tropical rates (to be replaced by the printed table rates)",
    "geometry": "Ptolemaic eccentricities and epicycle radii (Almagest IX-XI), solar e = 2;16",
    "latitudes": "Almagest Book XIII theory applied to the Alfonsine geometry",
}


@dataclass(frozen=True)
class AlfonsinePrecession:
    linear_deg: float
    access_argument_deg: float
    trepidation_deg: float

    @property
    def total_deg(self) -> float:
        return self.linear_deg + self.trepidation_deg


def alfonsine_precession(jd_ut: float) -> AlfonsinePrecession:
    """Motion of the eighth sphere since the Incarnation: linear term plus access and recess."""
    d = jd_ut - JD_INCARNATION_NOON
    lin = ALF_LINEAR_RADIX_INCARNATION + ALF_LINEAR_RATE * d
    arg = norm360(ALF_ACCESS_RADIX_INCARNATION + ALF_ACCESS_RATE * d)
    return AlfonsinePrecession(lin, arg, ALF_TREPIDATION_AMPLITUDE * math.sin(arg * DEG))


def alfonsine_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Alfonsine-structure 7 planets (Book XIII latitudes) plus mean lunar nodes."""
    t = jd_ut - JD_UT_ALFONSO_EPOCH
    prec = alfonsine_precession(jd_ut)
    prec0 = alfonsine_precession(JD_UT_ALFONSO_EPOCH)
    d_trep = prec.trepidation_deg - prec0.trepidation_deg   # non-uniform part beyond the mean rates

    def apogee(body: str) -> float:
        return norm360(ALF_APOGEES_8TH[body] + prec.total_deg)

    rs = ALF_RADICES["Sun"]
    sun_mean = norm360(rs["lon0"] + rs["rate_lon"] * t + d_trep)
    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition("Sun", "alfonsine", eccentric_sun(sun_mean, apogee("Sun"), ALF_SUN_E), 0.0, sun_mean, apogee("Sun"))
    }
    rm = ALF_RADICES["Moon"]
    m_lon = norm360(rm["lon0"] + rm["rate_lon"] * t + d_trep)
    m_anom = norm360(rm["anom0"] + rm["rate_anom"] * t)
    node = norm360(rm["node0"] + rm["rate_node"] * t + d_trep)
    true_lon, eq = prosneusis_moon(sun_mean, m_lon, m_anom)
    arg_n = norm360(m_lon - node - 90.0)
    lat = lunar_latitude_from_elements(m_lon, arg_n, eq)
    out["Moon"] = HistoricalPosition("Moon", "alfonsine", true_lon, lat.beta_deg, m_lon)
    for b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        p, r0 = PLANET_PARAMS[b], ALF_RADICES[b]
        if b in ("Mars", "Jupiter", "Saturn"):
            mean_lon = norm360(r0["lon0"] + r0["rate_lon"] * t + d_trep)
            mean_anom = norm360(sun_mean - mean_lon)
        else:
            mean_lon = sun_mean
            mean_anom = norm360(r0["anom0"] + r0["rate_anom"] * t)
        g = epicycle_geometry(b, mean_lon, mean_anom, apogee(b), p["e"], p["r"])
        beta = almagest_latitude_from_geometry(b, g).beta_deg
        out[b] = HistoricalPosition(b, "alfonsine", g.true_lon_deg, beta, mean_lon, g.apogee_deg)
    out.update(_node_rows("alfonsine", node))
    return out


# ---------------------------------------------------------------------------
# Unified comparison
# ---------------------------------------------------------------------------

MODELS: dict[str, object] = {
    "almagest": almagest_positions,
    "handy_tables": handy_tables_positions,
    "alfonsine": alfonsine_positions,
}


def swiss_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Modern reference (Swiss Ephemeris, tropical, mean node)."""
    from .ephem import planet_state

    out = {b: HistoricalPosition(b, "swiss", planet_state(jd_ut, b).lon, planet_state(jd_ut, b).lat) for b in BODIES}
    out.update(_node_rows("swiss", planet_state(jd_ut, "MeanNode").lon))
    return out


def compare_historical_ephemerides(jd_ut: float, include_swiss: bool = True) -> list[dict]:
    """One row per body: Swiss Ephemeris beside Almagest, Handy Tables and Alfonsine longitudes and
    latitudes, with signed longitude residuals ``model - swiss`` (deg)."""
    results = {k: f(jd_ut) for k, f in MODELS.items()}  # type: ignore[operator]
    ref = swiss_positions(jd_ut) if include_swiss else None
    rows: list[dict] = []
    for b in BODIES + NODE_BODIES:
        row: dict = {"body": b}
        if b in NODE_ALIASES:
            row["alias"] = NODE_ALIASES[b]
        if ref is not None:
            row["swiss_lon_deg"] = round(ref[b].lon_deg, 4)
            row["swiss_lat_deg"] = round(ref[b].lat_deg, 4)
        for k, res in results.items():
            row[f"{k}_lon_deg"] = round(res[b].lon_deg, 4)
            row[f"{k}_lat_deg"] = round(res[b].lat_deg, 4)
            if ref is not None:
                row[f"{k}_dlon_deg"] = round(signed_diff(res[b].lon_deg, ref[b].lon_deg), 4)
        rows.append(row)
    return rows
