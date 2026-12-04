"""Exact analytical Ptolemy Almagest (AD 150) 7-planet longitudinal engine.

Pure-Python implementation of Claudius Ptolemy's geometrical planetary theories directly
from the parameters in Almagest Books III, IV, V, IX, X, and XI (Toomer 1984 / Heiberg):

  - Epoch: Nabonassar 1, Thoth 1, Alexandria mean noon (747 BC Feb 26, JD 1448638.0;
    Alexandria longitude 30°E => UT = Alexandria Mean Time - 2.0 hours, JD_UT = 1448637.91667).
  - Sun (Book III): simple eccentric model (e = 2;30 in R = 60, fixed tropical apogee 65;30°).
  - Moon (Book V): prosneusis / double-elongation crank model (R = 49;41, e = 10;19, r = 5;15).
  - Saturn, Jupiter, Mars, Venus (Books IX–XI): bisected eccentricity (equant at 2e,
    deferent center at e, epicycle radius r) with Ptolemaic precession (+1° / 100 Egyptian yr).
  - Mercury (Book IX): rotating crank-circle deferent (e_crank = 3;00, equant = 3;00,
    crank center at 6;00 from Earth, epicycle radius r = 22;30) with Ptolemaic precession.

Zero external ephemeris dependency: mirrors 1-to-1 in web/index.html Tab 5 for auditing
ancient Greek, Byzantine, Arabic, and medieval Latin horoscopes against Ptolemy's own math.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .core import norm360, signed_diff
from .eras import JD_NABONASSAR_NOON


def sexagesimal(d: float, m: float = 0.0, s: float = 0.0, t: float = 0.0, u: float = 0.0, v: float = 0.0) -> float:
    """Convert base-60 sexagesimal notation d;m,s,t,u,v to decimal degrees."""
    return d + m / 60.0 + s / 3600.0 + t / 216000.0 + u / 12960000.0 + v / 777600000.0


# Epoch: Nabonassar 1, Thoth 1, Alexandria mean noon (Alexandria ~30°E -> 2h east of Greenwich)
ALEXANDRIA_LON_DEG: float = 30.0
JD_UT_NABONASSAR_EPOCH: float = JD_NABONASSAR_NOON - ALEXANDRIA_LON_DEG / 360.0  # 1448637.9166667

# Ptolemaic precession of fixed stars & planetary apogees: 1° per 100 Egyptian years (36500 days)
PTOLEMY_PRECESSION_DEG_PER_DAY: float = 1.0 / 36500.0

# Exact 6-place sexagesimal daily mean motions (Almagest Books III.1, IV.3/IV.7/IV.9 corrected, IX.3)
RATE_SUN_LON: float = sexagesimal(0, 59, 8, 17, 13, 12) + 31.0 / (60.0 ** 6)
RATE_MOON_LON: float = sexagesimal(13, 10, 34, 58, 33, 30) + 30.0 / (60.0 ** 6)
# Corrected tabular lunar anomaly & latitude rates (Almagest IV.3 & IV.7/IV.9, Table IV.4)
RATE_MOON_ANOM: float = sexagesimal(13, 3, 53, 56, 17, 51) + 59.0 / (60.0 ** 6)
RATE_MOON_LAT: float = sexagesimal(13, 13, 45, 39, 48, 56) + 37.0 / (60.0 ** 6)

RATE_SATURN_LON: float = sexagesimal(0, 2, 0, 33, 31, 28) + 51.0 / (60.0 ** 6)
RATE_SATURN_ANOM: float = sexagesimal(0, 57, 7, 43, 41, 43) + 40.0 / (60.0 ** 6)

RATE_JUPITER_LON: float = sexagesimal(0, 4, 59, 14, 26, 46) + 31.0 / (60.0 ** 6)
RATE_JUPITER_ANOM: float = sexagesimal(0, 54, 9, 2, 46, 26)

RATE_MARS_LON: float = sexagesimal(0, 31, 26, 36, 53, 51) + 33.0 / (60.0 ** 6)
RATE_MARS_ANOM: float = sexagesimal(0, 27, 41, 40, 19, 20) + 58.0 / (60.0 ** 6)

RATE_VENUS_ANOM: float = sexagesimal(0, 36, 59, 25, 53, 11) + 28.0 / (60.0 ** 6)
RATE_MERCURY_ANOM: float = sexagesimal(3, 6, 24, 6, 59, 35) + 50.0 / (60.0 ** 6)

# Epoch positions at Nabonassar 1, Thoth 1, Alexandria noon (Almagest III.7, IV.8, IX.4)
SUN_LON_0: float = sexagesimal(330, 45)      # Pisces 0;45°
SUN_APOGEE: float = sexagesimal(65, 30)      # Gemini 5;30° (fixed tropical in Almagest)
SUN_E: float = sexagesimal(2, 30)            # 2;30 in R=60

MOON_LON_0: float = sexagesimal(41, 22)      # Taurus 11;22°
MOON_ANOM_0: float = sexagesimal(268, 49)    # 268;49°
MOON_LAT_0: float = sexagesimal(354, 15)     # argument of latitude from northernmost limit -> node = lon - (lat_arg + 90)
MOON_R: float = sexagesimal(49, 41)
MOON_E: float = sexagesimal(10, 19)
MOON_EPICYCLE: float = sexagesimal(5, 15)

PLANET_PARAMS: dict[str, dict[str, float]] = {
    "Saturn": {
        "lon0": sexagesimal(296, 43),     # Cap 26;43°
        "anom0": sexagesimal(34, 2),      # 34;02°
        "apogee0": sexagesimal(224, 10),  # Sco 14;10° (at Nab 1; Almagest IX.4 gives Antoninus 1 = 233° - 8;50°)
        "rate_lon": RATE_SATURN_LON,
        "rate_anom": RATE_SATURN_ANOM,
        "e": sexagesimal(3, 25),
        "r": sexagesimal(6, 30),
    },
    "Jupiter": {
        "lon0": sexagesimal(184, 41),     # Lib 4;41°
        "anom0": sexagesimal(146, 4),     # 146;04°
        "apogee0": sexagesimal(152, 9),   # Vir 2;09°
        "rate_lon": RATE_JUPITER_LON,
        "rate_anom": RATE_JUPITER_ANOM,
        "e": sexagesimal(2, 45),
        "r": sexagesimal(11, 30),
    },
    "Mars": {
        "lon0": sexagesimal(3, 32),       # Ari 3;32°
        "anom0": sexagesimal(327, 13),    # 327;13°
        "apogee0": sexagesimal(106, 40),  # Cnc 16;40°
        "rate_lon": RATE_MARS_LON,
        "rate_anom": RATE_MARS_ANOM,
        "e": sexagesimal(6, 0),
        "r": sexagesimal(39, 30),
    },
    "Venus": {
        "lon0": SUN_LON_0,                # Psc 0;45°
        "anom0": sexagesimal(71, 7),      # 71;07°
        "apogee0": sexagesimal(46, 10),   # Tau 16;10°
        "rate_lon": RATE_SUN_LON,
        "rate_anom": RATE_VENUS_ANOM,
        "e": sexagesimal(1, 15),
        "r": sexagesimal(43, 10),
    },
    "Mercury": {
        "lon0": SUN_LON_0,                # Psc 0;45°
        "anom0": sexagesimal(21, 55),     # 21;55°
        "apogee0": sexagesimal(181, 10),  # Lib 1;10°
        "rate_lon": RATE_SUN_LON,
        "rate_anom": RATE_MERCURY_ANOM,
        "e": sexagesimal(3, 0),
        "r": sexagesimal(22, 30),
    },
}


@dataclass(frozen=True)
class AlmagestPosition:
    body: str
    true_lon_deg: float
    mean_lon_deg: float
    mean_anom_deg: float
    apogee_deg: float
    eq_center_deg: float
    eq_anomaly_deg: float


def almagest_sun(t_days: float) -> AlmagestPosition:
    """Ptolemy Almagest Book III solar longitude for t_days since Nabonassar 1 noon Alexandria."""
    mean_lon = norm360(SUN_LON_0 + RATE_SUN_LON * t_days)
    kappa = norm360(mean_lon - SUN_APOGEE)
    kr = math.radians(kappa)
    # Vector from Earth to Sun: deferent center at (e, 0) from Earth along apogee direction
    x = SUN_E + 60.0 * math.cos(kr)
    y = 60.0 * math.sin(kr)
    true_kappa = math.degrees(math.atan2(y, x))
    eq_c = signed_diff(true_kappa, kappa)
    true_lon = norm360(SUN_APOGEE + true_kappa)
    return AlmagestPosition(
        body="Sun",
        true_lon_deg=true_lon,
        mean_lon_deg=mean_lon,
        mean_anom_deg=kappa,
        apogee_deg=SUN_APOGEE,
        eq_center_deg=eq_c,
        eq_anomaly_deg=0.0,
    )


def almagest_moon(t_days: float) -> AlmagestPosition:
    """Ptolemy Almagest Book V lunar longitude (prosneusis + evection) at t_days since Nab 1."""
    sun_mean = norm360(SUN_LON_0 + RATE_SUN_LON * t_days)
    mean_lon = norm360(MOON_LON_0 + RATE_MOON_LON * t_days)
    mean_anom = norm360(MOON_ANOM_0 + RATE_MOON_ANOM * t_days)

    # Double mean elongation 2*eta
    d2 = math.radians(2.0 * (mean_lon - sun_mean))
    # Distance rho from Earth to epicycle center C
    sin_d2 = math.sin(d2)
    cos_d2 = math.cos(d2)
    rho = MOON_E * cos_d2 + math.sqrt(MOON_R * MOON_R - (MOON_E * sin_d2) ** 2)
    # Prosneusis correction c3 (Almagest V.8): shifts true epicycle apogee
    c3 = math.degrees(math.atan2(MOON_E * sin_d2, rho + MOON_E * cos_d2))
    true_anom = norm360(mean_anom + c3)
    ar = math.radians(true_anom)
    # Moon revolves retrograde on epicycle (counter-clockwise from Earth view => -sin(a))
    eq_anom = math.degrees(math.atan2(-MOON_EPICYCLE * math.sin(ar), rho + MOON_EPICYCLE * math.cos(ar)))
    true_lon = norm360(mean_lon + eq_anom)
    return AlmagestPosition(
        body="Moon",
        true_lon_deg=true_lon,
        mean_lon_deg=mean_lon,
        mean_anom_deg=mean_anom,
        apogee_deg=norm360(2.0 * sun_mean - mean_lon),
        eq_center_deg=c3,
        eq_anomaly_deg=eq_anom,
    )


def almagest_planet(body: str, t_days: float) -> AlmagestPosition:
    """Ptolemy Almagest Books IX–XI exact equant/crank + epicycle longitude for the 5 planets."""
    if body not in PLANET_PARAMS:
        raise ValueError(f"Unknown Almagest planet: {body!r}")
    p = PLANET_PARAMS[body]
    apogee = norm360(p["apogee0"] + PTOLEMY_PRECESSION_DEG_PER_DAY * t_days)
    mean_lon = norm360(p["lon0"] + p["rate_lon"] * t_days)
    mean_anom = norm360(p["anom0"] + p["rate_anom"] * t_days)

    # Mean centrum kappa_bar measured from current apogee
    k_bar = norm360(mean_lon - apogee)
    kr = math.radians(k_bar)
    e = p["e"]
    r = p["r"]

    if body == "Mercury":
        # Crank circle: center F at (6, 0), radius 3; deferent center M rotates backward by k_bar
        # Equant Q is at (3, 0); ray from Q at angle k_bar intersects circle(M, R=60) at C
        mx = 6.0 + e * math.cos(kr)
        my = -e * math.sin(kr)
        qx, qy = e, 0.0
        dx, dy = qx - mx, qy - my
        b = 2.0 * (dx * math.cos(kr) + dy * math.sin(kr))
        c = dx * dx + dy * dy - 3600.0
        rho_q = (-b + math.sqrt(max(0.0, b * b - 4.0 * c))) / 2.0
        cx = qx + rho_q * math.cos(kr)
        cy = qy + rho_q * math.sin(kr)
    else:
        # Standard bisected eccentricity: M at (e, 0), equant Q at (2e, 0), |C - M| = 60
        b = 2.0 * e * math.cos(kr)
        c = e * e - 3600.0
        rho_q = (-b + math.sqrt(max(0.0, b * b - 4.0 * c))) / 2.0
        cx = 2.0 * e + rho_q * math.cos(kr)
        cy = rho_q * math.sin(kr)

    # True centrum kappa_true seen from Earth E=(0,0)
    k_true = math.degrees(math.atan2(cy, cx))
    # Equation of center q = k_true - k_bar (negative in 0..180, positive in 180..360)
    eq_center = signed_diff(k_true, k_bar)

    # Epicycle anomaly measured from mean apogee (parallel to equant line Q->C, angle k_bar)
    # Planet vector from C has angle (k_bar + mean_anom) in apogee frame
    pa = math.radians(k_bar + mean_anom)
    px = cx + r * math.cos(pa)
    py = cy + r * math.sin(pa)
    true_angle = math.degrees(math.atan2(py, px))
    eq_anomaly = signed_diff(true_angle, k_true)
    true_lon = norm360(apogee + true_angle)

    return AlmagestPosition(
        body=body,
        true_lon_deg=true_lon,
        mean_lon_deg=mean_lon,
        mean_anom_deg=mean_anom,
        apogee_deg=apogee,
        eq_center_deg=eq_center,
        eq_anomaly_deg=eq_anomaly,
    )


def almagest_all_planets(jd_ut: float) -> dict[str, AlmagestPosition]:
    """Compute all 7 classical Almagest longitudes for any Julian Day UT."""
    t_days = jd_ut - JD_UT_NABONASSAR_EPOCH
    out: dict[str, AlmagestPosition] = {
        "Sun": almagest_sun(t_days),
        "Moon": almagest_moon(t_days),
    }
    for name in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        out[name] = almagest_planet(name, t_days)
    return out


def babylonian_sidereal_offset_deg(jd_ut: float, norm: str = "system_b_8ari") -> float:
    """Approximate historical sidereal offset (lambda_sidereal - lambda_tropical) in degrees.

    Ancient Greco-Egyptian and Babylonian horoscopes systematically sit ahead of modern
    tropical longitudes by +4° to +8° around AD 1–200 (Neugebauer & van Hoesen; Jones 1999):
      - 'system_b_8ari': Babylonian System B norm (vernal equinox at 8° Aries around 100 BC;
        Spica ≈ 29° Virgo, Aldebaran ≈ 15° Taurus; matches Fagan-Bradley / standard ancient norm)
      - 'system_a_10ari': Babylonian System A norm (vernal equinox at 10° Aries around 100 BC;
        +2° ahead of System B)
      - 'spica_29vir': Spica fixed at 29°00′ Virgo (exact 1.396°/century precession from AD 221)
    """
    # Years since J2000.0 (JD 2451545.0)
    centuries_from_j2000 = (jd_ut - 2451545.0) / 36525.0
    # General precession in longitude ~ 1.39697° / Julian century
    # At AD 221 (c = -17.79), tropical equinox coincides with Spica-29-Virgo (ayanamsa = 0)
    # So ayanamsa(t) = (t_yr - 221.0) * 0.0139697; wait:
    # Wait: sidereal = tropical - ayanamsa! Before AD 221, ayanamsa is NEGATIVE,
    # meaning sidereal longitude is GREATER than tropical longitude!
    # E.g. at AD 76 (year +76): (76 - 221) * 0.01397 = -2.03° => sidereal - tropical = +2.03° (Spica 29° Vir),
    # whereas Babylonian System B (vernal point at 8° Ari around ~350 BC / zero epoch ~AD 285-350):
    # Jones (1999) empirical papyrus formula: Delta_lambda = lambda_text - lambda_trop ≈ +4.7° at AD 1,
    # decreasing by 1.397°/century (zero crossing ~AD 336, matching Aldebaran 15° Tau / Spica 29° Vir + 2°).
    year_approx = 2000.0 + centuries_from_j2000 * 100.0
    n = norm.lower()
    if n == "spica_29vir":
        return -(year_approx - 221.0) * 0.0139697
    if n in ("system_b_8ari", "papyrus_norm"):
        # Standard Greco-Egyptian papyrus sidereal norm (Jones 1999: zero crossing ~AD 336,
        # giving +4.7° at AD 1, +3.6° at AD 76, +2.6° at AD 150)
        return -(year_approx - 336.0) * 0.0139697
    if n == "system_a_10ari":
        # +2° ahead of System B (zero crossing ~AD 480)
        return -(year_approx - 480.0) * 0.0139697
    raise ValueError(f"Unknown ancient sidereal norm: {norm!r}")
