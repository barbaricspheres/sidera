"""Ptolemy's planetary and lunar ecliptic latitudes: Almagest Book XIII beside the Handy Tables.

Two latitude theories by the same author, side by side:

1. **Almagest (Books V.12 and XIII.1-6).**
   - Moon: orbit inclined 5;00 deg to the ecliptic; argument of latitude counted from the
     northern limit (Almagest IV.4 radix 354;15 at Nabonassar); the node regresses at
     ``rate_lon - rate_lat = -0;3,10,41,15,26,7 deg/day``. True argument = mean argument
     + equation of anomaly (V.9); ``sin(beta) = sin(5 deg) * cos(true argument from north limit)``.
   - Saturn, Jupiter, Mars (XIII.1-3): eccentre fixed-inclined at the centre of the ecliptic
     (2;30 / 1;30 / 1;00 deg); northern limit of the eccentre about the beginning of Libra for
     Saturn and Jupiter and at the apogee for Mars, so that the argument from the northern limit
     is ``true centrum + 50`` (Saturn), ``true centrum - 20`` (Jupiter), ``true centrum`` (Mars).
     The epicycle's apogee-perigee diameter is tilted to the eccentre by 4;30 / 2;30 / 2;15 deg
     at the limits (perigee end on the same side as the eccentre), varying as the cosine of the
     argument from the northern limit; the cross diameter stays parallel to the ecliptic.
   - Venus, Mercury (XIII.1-4): eccentre deviation 0;10 deg always north (Venus) / 0;45 deg
     always south (Mercury), greatest at apogee and perigee and nil at the nodes; epicycle
     ``inclination`` of the apogee diameter 2;30 / 6;15 deg (greatest at the nodes of the
     eccentre) and ``slant`` of the cross diameter 3;30 / 7;00 deg (greatest at apogee and
     perigee of the eccentre), with Ptolemy's stated directions (XIII.1).

2. **Handy Tables / Planetary Hypotheses revision** (Halma 1822; Tihon & Mercier 2011;
   Neugebauer, HAMA V C 4; Swerdlow 2005). Ptolemy replaced the oscillating tilts by fixed ones:
   - outer planets: eccentre inclined 2;30 (Saturn), 1;30 (Jupiter), 1;50 (Mars) deg and the
     epicycle kept parallel to the ecliptic;
   - Venus and Mercury: eccentre with a fixed inclination of 0;10 / 0;45 deg (north / south at
     the apogee) and an epicycle of fixed orientation inclined 3;30 / 6;30 deg to the
     ecliptic, its northern limit pointing 90 deg ahead of (Venus) or behind (Mercury) the
     apogee, which reproduces the directions Ptolemy reports in Almagest XIII.1.
   The Handy Tables orientation of the inner-planet epicycles is a geometric reconstruction
   that matches Ptolemy's stated phenomena; it is labelled as such in ``HT_LATITUDE_PARAMS``.

Every latitude here is computed from full three-dimensional geometry (Earth at the origin),
not from the tabular interpolation scheme of XIII.6, so the geometric maxima can be checked
against the extreme entries of Toomer's Table XIII.5 (``TOOMER_XIII5_MAXIMA``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .core import norm360, signed_diff
from .ptolemy import (
    JD_UT_NABONASSAR_EPOCH,
    MOON_LAT_0,
    PLANET_PARAMS,
    PTOLEMY_PRECESSION_DEG_PER_DAY,
    RATE_MOON_LAT,
    RATE_MOON_LON,
    almagest_moon,
    sexagesimal,
)

DEG = math.pi / 180.0

#: Daily motion of the lunar node (negative = regression), Almagest IV.4 / table IV.4.
RATE_MOON_NODE: float = RATE_MOON_LON - RATE_MOON_LAT
#: Published sexagesimal value of the same quantity, for cross-checking.
RATE_MOON_NODE_SEXAG: float = -(sexagesimal(0, 3, 10, 41, 15, 26) + 7.0 / 60.0 ** 7)

MOON_INCLINATION: float = 5.0

#: Almagest XIII.3 parameters. ``i_ecc``: eccentre inclination (outer) or deviation (inner);
#: ``i_epi``: epicycle inclination of the apogee diameter; ``slant``: tilt of the cross diameter;
#: ``north_limit_from_apogee``: centrum of the eccentre's northern limit (outer planets).
ALMAGEST_LATITUDE_PARAMS: dict[str, dict[str, float]] = {
    "Saturn": {"i_ecc": sexagesimal(2, 30), "i_epi": sexagesimal(4, 30), "north_limit_from_apogee": -50.0},
    "Jupiter": {"i_ecc": sexagesimal(1, 30), "i_epi": sexagesimal(2, 30), "north_limit_from_apogee": 20.0},
    "Mars": {"i_ecc": sexagesimal(1, 0), "i_epi": sexagesimal(2, 15), "north_limit_from_apogee": 0.0},
    "Venus": {"i_ecc": sexagesimal(0, 10), "i_epi": sexagesimal(2, 30), "slant": sexagesimal(3, 30), "side": +1.0},
    "Mercury": {"i_ecc": sexagesimal(0, 45), "i_epi": sexagesimal(6, 15), "slant": sexagesimal(7, 0), "side": -1.0},
}

#: Handy Tables / Planetary Hypotheses latitude parameters.
HT_LATITUDE_PARAMS: dict[str, dict[str, float | str]] = {
    "Saturn": {"i_ecc": sexagesimal(2, 30), "north_limit_from_apogee": -50.0, "status": "HT/PH value"},
    "Jupiter": {"i_ecc": sexagesimal(1, 30), "north_limit_from_apogee": 20.0, "status": "HT/PH value"},
    "Mars": {"i_ecc": sexagesimal(1, 50), "north_limit_from_apogee": 0.0, "status": "HT/PH value"},
    "Venus": {
        "i_ecc": sexagesimal(0, 10),
        "i_epi": sexagesimal(3, 30),
        "epi_north_limit_from_apogee": 90.0,
        "side": +1.0,
        "status": "HT/PH inclinations; epicycle orientation reconstructed from Almagest XIII.1 phenomena",
    },
    "Mercury": {
        "i_ecc": sexagesimal(0, 45),
        "i_epi": sexagesimal(6, 30),
        "epi_north_limit_from_apogee": 270.0,
        "side": -1.0,
        "status": "HT/PH inclinations; epicycle orientation reconstructed from Almagest XIII.1 phenomena",
    },
}

#: Extreme entries of Toomer's Table XIII.5 (deg). Outer planets: latitude at epicycle perigee
#: with the epicycle at the northern / southern limit. Inner planets: greatest value in the
#: inclination column (perigee, mean distance at the nodes) and in the slant column.
TOOMER_XIII5_MAXIMA: dict[str, dict[str, float]] = {
    "Saturn": {"north": sexagesimal(3, 2), "south": sexagesimal(3, 5)},
    "Jupiter": {"north": sexagesimal(2, 4), "south": sexagesimal(2, 8)},
    "Mars": {"north": sexagesimal(4, 21), "south": sexagesimal(7, 7)},
    "Venus": {"inclination": sexagesimal(6, 22), "slant": sexagesimal(2, 30)},
    "Mercury": {"inclination": sexagesimal(4, 5), "slant": sexagesimal(2, 30)},
}


# ---------------------------------------------------------------------------
# Shared Ptolemaic geometry
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EpicycleGeometry:
    """Ptolemaic planet geometry in the ecliptic projection (Earth at origin, R = 60)."""

    apogee_deg: float        # longitude of the eccentre apogee
    k_true_deg: float        # true centrum (angle at Earth from apogee to epicycle centre)
    rho: float               # Earth to epicycle centre
    alpha_true_deg: float    # planet anomaly from the true epicycle apogee (direction Earth->centre)
    r: float                 # epicycle radius
    true_lon_deg: float      # longitude of the planet (zero latitude)


def epicycle_geometry(body: str, mean_lon: float, mean_anom: float, apogee: float, e: float, r: float) -> EpicycleGeometry:
    """Equant (or Mercury crank) plus epicycle geometry, identical to ``ptolemy.almagest_planet``."""
    k_bar = norm360(mean_lon - apogee)
    kr = k_bar * DEG
    if body == "Mercury":
        mx = 2.0 * e + e * math.cos(kr)
        my = -e * math.sin(kr)
        qx, qy = e, 0.0
        dx, dy = qx - mx, qy - my
        b = 2.0 * (dx * math.cos(kr) + dy * math.sin(kr))
        c = dx * dx + dy * dy - 3600.0
        rho_q = (-b + math.sqrt(max(0.0, b * b - 4.0 * c))) / 2.0
        cx, cy = qx + rho_q * math.cos(kr), qy + rho_q * math.sin(kr)
    else:
        b = 2.0 * e * math.cos(kr)
        c = e * e - 3600.0
        rho_q = (-b + math.sqrt(max(0.0, b * b - 4.0 * c))) / 2.0
        cx, cy = 2.0 * e + rho_q * math.cos(kr), rho_q * math.sin(kr)
    k_true = math.degrees(math.atan2(cy, cx))
    pa = (k_bar + mean_anom) * DEG
    px, py = cx + r * math.cos(pa), cy + r * math.sin(pa)
    true_angle = math.degrees(math.atan2(py, px))
    return EpicycleGeometry(
        apogee_deg=norm360(apogee),
        k_true_deg=norm360(k_true),
        rho=math.hypot(cx, cy),
        alpha_true_deg=norm360(k_bar + mean_anom - k_true),
        r=r,
        true_lon_deg=norm360(apogee + true_angle),
    )


def almagest_geometry(body: str, jd_ut: float) -> EpicycleGeometry:
    """Almagest geometry of a planet at ``jd_ut`` (same parameters as ``sidera.ptolemy``)."""
    if body not in PLANET_PARAMS:
        raise ValueError(f"Unknown Almagest planet: {body!r}")
    p = PLANET_PARAMS[body]
    t = jd_ut - JD_UT_NABONASSAR_EPOCH
    return epicycle_geometry(
        body,
        mean_lon=norm360(p["lon0"] + p["rate_lon"] * t),
        mean_anom=norm360(p["anom0"] + p["rate_anom"] * t),
        apogee=norm360(p["apogee0"] + PTOLEMY_PRECESSION_DEG_PER_DAY * t),
        e=p["e"],
        r=p["r"],
    )


def _frame(lon_c: float, beta_c: float) -> tuple[tuple[float, float, float], ...]:
    """Unit vectors at the epicycle centre: radial e, vertical-perpendicular n, eastward t."""
    lc, bc = lon_c * DEG, beta_c * DEG
    e_hat = (math.cos(bc) * math.cos(lc), math.cos(bc) * math.sin(lc), math.sin(bc))
    n_hat = (-math.sin(bc) * math.cos(lc), -math.sin(bc) * math.sin(lc), math.cos(bc))
    t_hat = (-math.sin(lc), math.cos(lc), 0.0)
    return e_hat, n_hat, t_hat


def _beta_of(v: tuple[float, float, float]) -> float:
    return math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))


def _combine(c: tuple[float, ...], terms: list[tuple[float, tuple[float, float, float]]]) -> tuple[float, float, float]:
    x, y, z = c
    for k, u in terms:
        x += k * u[0]
        y += k * u[1]
        z += k * u[2]
    return (x, y, z)


@dataclass(frozen=True)
class LatitudeResult:
    body: str
    model: str
    beta_deg: float
    lon_deg: float
    argument_deg: float          # argument from northern limit (outer) or true centrum (inner)
    components: dict[str, float]

    def to_dict(self) -> dict:
        return {
            "body": self.body,
            "model": self.model,
            "beta_deg": round(self.beta_deg, 5),
            "lon_deg": round(self.lon_deg, 5),
            "argument_deg": round(self.argument_deg, 4),
            "components": {k: round(v, 5) for k, v in self.components.items()},
        }


# ---------------------------------------------------------------------------
# Almagest Book XIII latitudes
# ---------------------------------------------------------------------------

def almagest_latitude_from_geometry(body: str, g: EpicycleGeometry) -> LatitudeResult:
    """Book XIII latitude for a planet whose longitude geometry is ``g``."""
    p = ALMAGEST_LATITUDE_PARAMS[body]
    lon_c = norm360(g.apogee_deg + g.k_true_deg)
    a = g.alpha_true_deg * DEG
    if body in ("Saturn", "Jupiter", "Mars"):
        omega = norm360(g.k_true_deg - p["north_limit_from_apogee"])
        cw = math.cos(omega * DEG)
        beta_c = math.degrees(math.asin(math.sin(p["i_ecc"] * DEG) * cw))
        tau = p["i_epi"] * cw * DEG
        e_hat, n_hat, t_hat = _frame(lon_c, beta_c)
        c = tuple(g.rho * u for u in e_hat)
        v = _combine(c, [
            (g.r * math.cos(a) * math.cos(tau), e_hat),
            (-g.r * math.cos(a) * math.sin(tau), n_hat),
            (g.r * math.sin(a), t_hat),
        ])
        beta = _beta_of(v)
        return LatitudeResult(body, "almagest", beta, g.true_lon_deg, omega,
                              {"eccentre_deg": beta_c, "epicycle_deg": beta - beta_c})
    side = p["side"]
    kappa = g.k_true_deg * DEG
    beta_c = side * p["i_ecc"] * abs(math.cos(kappa))
    tau = -side * p["i_epi"] * math.sin(kappa) * DEG       # apogee-diameter inclination
    sigma = side * p["slant"] * math.cos(kappa) * DEG       # cross-diameter slant
    e_hat, n_hat, t_hat = _frame(lon_c, beta_c)
    c = tuple(g.rho * u for u in e_hat)
    v = _combine(c, [
        (g.r * math.cos(a) * math.cos(tau), e_hat),
        (-g.r * math.cos(a) * math.sin(tau), n_hat),
        (g.r * math.sin(a) * math.cos(sigma), t_hat),
        (g.r * math.sin(a) * math.sin(sigma), n_hat),
    ])
    beta = _beta_of(v)
    # Separate effects (Ptolemy's columns): inclination alone and slant alone, about the eccentre.
    v_inc = _combine(c, [(g.r * math.cos(a) * math.cos(tau), e_hat), (-g.r * math.cos(a) * math.sin(tau), n_hat),
                         (g.r * math.sin(a), t_hat)])
    v_sl = _combine(c, [(g.r * math.cos(a), e_hat), (g.r * math.sin(a) * math.cos(sigma), t_hat),
                        (g.r * math.sin(a) * math.sin(sigma), n_hat)])
    return LatitudeResult(body, "almagest", beta, g.true_lon_deg, g.k_true_deg, {
        "deviation_deg": beta_c,
        "inclination_deg": _beta_of(v_inc) - beta_c,
        "slant_deg": _beta_of(v_sl) - beta_c,
    })


def almagest_planet_latitude(body: str, jd_ut: float) -> LatitudeResult:
    """Almagest Book XIII ecliptic latitude of Saturn, Jupiter, Mars, Venus or Mercury."""
    if body not in ALMAGEST_LATITUDE_PARAMS:
        raise ValueError(f"No Book XIII latitude model for {body!r}")
    return almagest_latitude_from_geometry(body, almagest_geometry(body, jd_ut))


@dataclass(frozen=True)
class LunarLatitude:
    beta_deg: float
    ascending_node_deg: float
    descending_node_deg: float
    arg_from_north_limit_deg: float   # true argument


def lunar_latitude_from_elements(mean_lon: float, arg_north_mean: float, eq_anomaly: float,
                                 inclination: float = MOON_INCLINATION) -> LunarLatitude:
    """Ptolemaic lunar latitude from mean longitude, mean argument from the northern limit,
    and the equation of anomaly (Almagest V.9: the latitude argument is corrected by it)."""
    arg_true = norm360(arg_north_mean + eq_anomaly)
    beta = math.degrees(math.asin(math.sin(inclination * DEG) * math.cos(arg_true * DEG)))
    node = norm360(mean_lon - arg_north_mean - 90.0)
    return LunarLatitude(beta, node, norm360(node + 180.0), arg_true)


def almagest_moon_latitude(jd_ut: float) -> LunarLatitude:
    """Almagest lunar latitude (5;00 deg inclined orbit) and mean ascending/descending nodes."""
    t = jd_ut - JD_UT_NABONASSAR_EPOCH
    m = almagest_moon(t)
    arg_n = norm360(MOON_LAT_0 + RATE_MOON_LAT * t)
    return lunar_latitude_from_elements(m.mean_lon_deg, arg_n, m.eq_anomaly_deg)


# ---------------------------------------------------------------------------
# Handy Tables latitudes
# ---------------------------------------------------------------------------

def handy_tables_latitude_from_geometry(body: str, g: EpicycleGeometry) -> LatitudeResult:
    """Handy Tables / Planetary Hypotheses latitude for a planet whose geometry is ``g``."""
    p = HT_LATITUDE_PARAMS[body]
    lon_c = norm360(g.apogee_deg + g.k_true_deg)
    a = g.alpha_true_deg * DEG
    if body in ("Saturn", "Jupiter", "Mars"):
        omega = norm360(g.k_true_deg - float(p["north_limit_from_apogee"]))
        beta_c = math.degrees(math.asin(math.sin(float(p["i_ecc"]) * DEG) * math.cos(omega * DEG)))
        zc = g.rho * math.sin(beta_c * DEG)
        hc = g.rho * math.cos(beta_c * DEG)
        # epicycle parallel to the ecliptic: planet offset is purely horizontal
        lc = lon_c * DEG
        x = hc * math.cos(lc) + g.r * math.cos(lc + a)
        y = hc * math.sin(lc) + g.r * math.sin(lc + a)
        beta = math.degrees(math.atan2(zc, math.hypot(x, y)))
        return LatitudeResult(body, "handy_tables", beta, g.true_lon_deg, omega,
                              {"eccentre_deg": beta_c, "epicycle_deg": beta - beta_c})
    side = float(p["side"])
    kappa = g.k_true_deg * DEG
    beta_c = side * float(p["i_ecc"]) * math.cos(kappa)
    zc = g.rho * math.sin(beta_c * DEG)
    hc = g.rho * math.cos(beta_c * DEG)
    lc = lon_c * DEG
    lam_n = (g.apogee_deg + float(p["epi_north_limit_from_apogee"])) * DEG
    x = hc * math.cos(lc) + g.r * math.cos(lc + a)
    y = hc * math.sin(lc) + g.r * math.sin(lc + a)
    z_epi = g.r * math.sin(float(p["i_epi"]) * DEG) * math.cos(lc + a - lam_n)
    beta = math.degrees(math.atan2(zc + z_epi, math.hypot(x, y)))
    return LatitudeResult(body, "handy_tables", beta, g.true_lon_deg, g.k_true_deg,
                          {"deviation_deg": beta_c, "epicycle_deg": beta - beta_c})


def handy_tables_planet_latitude(body: str, jd_ut: float) -> LatitudeResult:
    """Handy Tables latitude, evaluated on the Almagest longitude geometry at ``jd_ut``."""
    if body not in HT_LATITUDE_PARAMS:
        raise ValueError(f"No Handy Tables latitude model for {body!r}")
    return handy_tables_latitude_from_geometry(body, almagest_geometry(body, jd_ut))


# ---------------------------------------------------------------------------
# Table maxima and comparison
# ---------------------------------------------------------------------------

def _sample_geometry(body: str, k_true: float, alpha: float, apogee: float = 0.0) -> EpicycleGeometry:
    """Geometry with the epicycle centre at true centrum ``k_true`` and planet at anomaly ``alpha``."""
    p = PLANET_PARAMS[body]
    # invert the equant numerically: find mean centrum giving the requested true centrum
    k_bar = k_true
    for _ in range(30):
        g = epicycle_geometry(body, apogee + k_bar, 0.0, apogee, p["e"], p["r"])
        k_bar = norm360(k_bar - signed_diff(g.k_true_deg, k_true))
    g = epicycle_geometry(body, apogee + k_bar, 0.0, apogee, p["e"], p["r"])
    return EpicycleGeometry(apogee, g.k_true_deg, g.rho, norm360(alpha), p["r"], g.true_lon_deg)


def almagest_latitude_maxima(body: str) -> dict[str, float]:
    """Geometric counterparts of the extreme entries of Toomer Table XIII.5 (deg)."""
    p = ALMAGEST_LATITUDE_PARAMS[body]
    if body in ("Saturn", "Jupiter", "Mars"):
        kn = p["north_limit_from_apogee"]
        north = almagest_latitude_from_geometry(body, _sample_geometry(body, kn, 180.0)).beta_deg
        south = almagest_latitude_from_geometry(body, _sample_geometry(body, kn + 180.0, 180.0)).beta_deg
        return {"north": north, "south": -south}
    inc = max(abs(almagest_latitude_from_geometry(body, _sample_geometry(body, 90.0, a)).components["inclination_deg"])
              for a in range(90, 271))
    sl = max(abs(almagest_latitude_from_geometry(body, _sample_geometry(body, 0.0, a)).components["slant_deg"])
             for a in range(0, 360))
    return {"inclination": inc, "slant": sl}


def handy_tables_latitude_maxima(body: str) -> dict[str, float]:
    """Greatest north and south latitude of the Handy Tables model over all configurations."""
    hi, lo = -90.0, 90.0
    for k in range(0, 360, 5):
        for a in range(0, 360, 5):
            b = handy_tables_latitude_from_geometry(body, _sample_geometry(body, float(k), float(a))).beta_deg
            hi, lo = max(hi, b), min(lo, b)
    return {"north": hi, "south": -lo}


def compare_latitudes(jd_ut: float) -> list[dict]:
    """Almagest XIII and Handy Tables latitudes for Moon and the five planets, with
    ``delta_beta_deg = beta_HT - beta_Almagest``."""
    rows: list[dict] = []
    moon = almagest_moon_latitude(jd_ut)
    rows.append({"body": "Moon", "beta_almagest_deg": round(moon.beta_deg, 5),
                 "beta_handy_tables_deg": round(moon.beta_deg, 5), "delta_beta_deg": 0.0})
    for body in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        g = almagest_geometry(body, jd_ut)
        ba = almagest_latitude_from_geometry(body, g).beta_deg
        bh = handy_tables_latitude_from_geometry(body, g).beta_deg
        rows.append({"body": body, "beta_almagest_deg": round(ba, 5),
                     "beta_handy_tables_deg": round(bh, 5), "delta_beta_deg": round(bh - ba, 5)})
    return rows
