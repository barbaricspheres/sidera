"""Fixed stars, heliacal visibility, parans, and Babylonian Goal-Year periods.

Four tools for working with stellar and planetary phenomena as ancient and medieval
astronomers recorded them:

1. ``BRIGHT_STARS`` -- a 30-star catalogue carrying J2000 equatorial coordinates
   (Hipparcos-era values, with proper motions), the ecliptic coordinates and magnitudes of
   Ptolemy's *Almagest* VII-VIII star catalogue (epoch Antoninus 1 = AD 137), and the
   planetary "temperament" each star is assigned in *Tetrabiblos* I.9 (paraphrased).
   ``precess_star_to_jd`` carries a star to any date with the IAU 1976 (Lieske) precession
   angles as given by Meeus, *Astronomical Algorithms* ch. 21, plus linear proper motion.
   ``gaurico_precession_1530`` compares Renaissance (Alfonsine-tradition) star longitudes
   with the modern value for the same year.

2. Heliacal phases (*phaseis*): the Sun's depression below the horizon at the moment a
   star or planet rises or sets, judged against an *arcus visionis* threshold. Planet
   thresholds are those of *Almagest* XIII.7 (Saturn 11, Jupiter 10, Mars 11;30, Venus 5,
   Mercury 10 degrees). Star thresholds use a magnitude-graded linear convention anchored
   on 12 degrees for first magnitude (user-overridable).

3. Paranatellonta (parans): moments when a star and a planet stand on the four angles
   (rising, culminating, setting, anti-culminating) at the same sidereal time.

4. Babylonian Goal-Year periods: the planetary periods after which the Late Babylonian
   Goal-Year texts expect a phenomenon to recur near the same calendar date (Saturn 59,
   Jupiter 71/83, Mars 47/79, Venus 8, Mercury 46 years; the Moon's 18-year Saros of 223
   synodic months). ``audit_goal_year_return`` tests a period against the ephemeris.

Accuracy notes. The IAU 1976 polynomial is arcsecond-grade within a few centuries of J2000
and degrades to the arcminute level two millennia away; that is ample for visibility work,
where the *arcus visionis* itself is uncertain by a degree or more. Refraction and
extinction are not modelled beyond a fixed apparent-horizon altitude.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional, Union

import swisseph as swe

from .core import mean_obliquity, norm360, signed_diff
from .ephem import SEVEN_CLASSICAL, _ephe_flag, julday, planet_state, revjul

J2000_JD: float = 2451545.0
JULIAN_YEAR_DAYS: float = 365.25
TROPICAL_YEAR_DAYS: float = 365.24219
SIDEREAL_RATE_DEG_PER_DAY: float = 360.98564736629
ALMAGEST_EPOCH_YEAR: float = 137.0  # Antoninus 1 (AD 137), epoch of the Almagest star catalogue
ALMAGEST_EPOCH_JD: float = float(swe.julday(137, 7, 20, 12.0, swe.JUL_CAL))  # AD 137 Jul 20 (Julian), Thoth 1 of Antoninus 1

ANGLES: tuple[str, ...] = ("rising", "culminating", "setting", "anti-culminating")


# ---------------------------------------------------------------------------
# Star catalogue
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FixedStar:
    """One catalogue star.

    ``ra``/``dec`` are J2000 degrees; ``pm_ra``/``pm_dec`` are proper motions in mas/yr
    (``pm_ra`` already multiplied by cos dec). ``almagest_lon``/``almagest_lat`` are Ptolemy's
    ecliptic coordinates (degrees, epoch AD 137) and ``almagest_mag`` his magnitude.
    ``almagest_verified`` is True where the value has been checked against Toomer's
    translation; False marks a provisional value to be confirmed before citation.
    ``almagest_lon`` is None where Ptolemy's catalogue has no entry for this star.
    """

    name: str
    designation: str
    ra: float
    dec: float
    mag: float
    pm_ra: float
    pm_dec: float
    almagest_lon: Optional[float]
    almagest_lat: Optional[float]
    almagest_mag: Optional[float]
    almagest_verified: bool
    temperament: tuple[str, ...]
    tetrabiblos_group: str
    note: str = ""

    @property
    def ptolemy_lon(self) -> Optional[float]:
        return self.almagest_lon

    @property
    def ptolemy_lat(self) -> Optional[float]:
        return self.almagest_lat


def _hms(h: float, m: float, s: float) -> float:
    return 15.0 * (h + m / 60.0 + s / 3600.0)


def _dms(d: float, m: float, s: float = 0.0) -> float:
    sign = -1.0 if d < 0 or (d == 0 and str(d).startswith("-")) else 1.0
    return sign * (abs(d) + m / 60.0 + s / 3600.0)


def _zod(sign_idx: int, deg: float, minute: float = 0.0) -> float:
    return sign_idx * 30.0 + deg + minute / 60.0


_ARI, _TAU, _GEM, _CNC, _LEO, _VIR, _LIB, _SCO, _SGR, _CAP, _AQR, _PSC = range(12)

_STAR_ROWS: tuple[FixedStar, ...] = (
    FixedStar("Aldebaran", "alpha Tau", _hms(4, 35, 55.24), _dms(16, 30, 33.5), 0.85, 63.0, -190.0,
              _zod(_TAU, 12, 40), -_dms(5, 10), 1.0, True, ("Mars",),
              "the bright star of the Hyades",
              "Almagest XXIII.14 (Toomer p. 362): Tau 12;40, -5;10, mag 1."),
    FixedStar("Regulus", "alpha Leo", _hms(10, 8, 22.31), _dms(11, 58, 1.9), 1.35, -249.0, 5.0,
              _zod(_LEO, 2, 30), _dms(0, 10), 1.0, True, ("Mars", "Jupiter"),
              "the bright star on the heart of the Lion",
              "Almagest XXVI.8 (Toomer p. 367): Leo 2;30, +0;10, mag 1."),
    FixedStar("Spica", "alpha Vir", _hms(13, 25, 11.58), -_dms(11, 9, 40.8), 0.97, -43.0, -32.0,
              _zod(_VIR, 26, 40), -_dms(2, 0), 1.0, True, ("Venus", "Mars"),
              "Spica: Venus, and to a lesser degree Mars",
              "Almagest XXVII.14 (Toomer p. 369): Vir 26;40, -2;00, mag 1."),
    FixedStar("Antares", "alpha Sco", _hms(16, 29, 24.46), -_dms(26, 25, 55.2), 1.06, -12.0, -23.0,
              _zod(_SCO, 12, 40), -_dms(4, 0), 2.0, True, ("Mars", "Jupiter"),
              "the bright star in the body of the Scorpion",
              "Almagest XXIX.8 (Toomer p. 372): Sco 12;40, -4;00, mag 2."),
    FixedStar("Sirius", "alpha CMa", _hms(6, 45, 8.92), -_dms(16, 42, 58.0), -1.46, -546.0, -1223.0,
              _zod(_GEM, 17, 40), -_dms(39, 10), 1.0, True, ("Jupiter", "Mars"),
              "the Dog: Jupiter, and to a lesser degree Mars",
              "Almagest XXXVIII.1 (Toomer p. 387): Gem 17;40, -39;10, mag 1."),
    FixedStar("Fomalhaut", "alpha PsA", _hms(22, 57, 39.05), -_dms(29, 37, 20.1), 1.16, 329.0, -164.0,
              _zod(_AQR, 7, 0), -_dms(20, 20), 1.0, True, ("Venus", "Mercury"),
              "the bright star at the mouth of the Southern Fish",
              "Almagest XXXII.42 / XLVIII.1 (Toomer pp. 378, 398): Aqr 7;00, -20;20, mag 1 "
              "(Greek ms. D and Arabic tradition give -23;00)."),
    FixedStar("Vega", "alpha Lyr", _hms(18, 36, 56.34), _dms(38, 47, 1.3), 0.03, 201.0, 286.0,
              _zod(_SGR, 17, 20), _dms(62, 0), 1.0, True, ("Venus", "Mercury"),
              "the bright star of the Lyre",
              "Almagest VIII.1 (Toomer p. 349): Sgr 17;20, +62;00, mag 1."),
    FixedStar("Arcturus", "alpha Boo", _hms(14, 15, 39.67), _dms(19, 10, 56.7), -0.05, -1093.0, -2000.0,
              _zod(_VIR, 27, 0), _dms(31, 30), 1.0, True, ("Jupiter", "Mars"),
              "Arcturus",
              "Almagest V.23 outside Bootes (Toomer p. 347): Vir 27;00, +31;30, mag 1."),
    FixedStar("Procyon", "alpha CMi", _hms(7, 39, 18.12), _dms(5, 13, 30.0), 0.34, -716.0, -1035.0,
              _zod(_GEM, 29, 10), -_dms(16, 10), 1.0, True, ("Mercury", "Mars"),
              "Procyon: Mercury, and to a lesser degree Mars",
              "Almagest XXXIX.2 (Toomer p. 388): Gem 29;10 (D, Ar; other Greek mss. 29;30), -16;10, mag 1."),
    FixedStar("Pollux", "beta Gem", _hms(7, 45, 18.95), _dms(28, 1, 34.3), 1.14, -626.0, -46.0,
              _zod(_GEM, 26, 40), _dms(6, 15), 2.0, True, ("Mars",),
              "the star on the head of the following Twin",
              "Almagest XXIV.2 (Toomer p. 364): Gem 26;40, +6;15, mag 2."),
    FixedStar("Castor", "alpha Gem", _hms(7, 34, 35.87), _dms(31, 53, 17.8), 1.58, -191.0, -145.0,
              _zod(_GEM, 23, 20), _dms(9, 30), 2.0, True, ("Mercury",),
              "the star on the head of the preceding Twin",
              "Almagest XXIV.1 (Toomer p. 364): Gem 23;20, +9;30 (D, Ar variant +9;40), mag 2."),
    FixedStar("Capella", "alpha Aur", _hms(5, 16, 41.36), _dms(45, 59, 52.8), 0.08, 75.0, -427.0,
              _zod(_TAU, 25, 0), _dms(22, 30), 1.0, True, ("Mars", "Mercury"),
              "the bright stars of the Charioteer",
              "Almagest XII.3 (Toomer p. 353): Tau 25;00, +22;30, mag 1."),
    FixedStar("Betelgeuse", "alpha Ori", _hms(5, 55, 10.31), _dms(7, 24, 25.4), 0.50, 27.0, 11.0,
              _zod(_GEM, 2, 0), -_dms(17, 0), 1.0, True, ("Mars", "Mercury"),
              "the stars in the shoulders of Orion",
              "Almagest XXXV.2 (Toomer p. 382): Gem 2;00, -17;00, mag <1."),
    FixedStar("Rigel", "beta Ori", _hms(5, 14, 32.27), -_dms(8, 12, 5.9), 0.13, 1.0, 0.0,
              _zod(_TAU, 19, 50), -_dms(31, 30), 1.0, True, ("Jupiter", "Saturn"),
              "the other bright stars of Orion",
              "Almagest XXXV.35 (Toomer p. 384): Tau 19;50, -31;30, mag 1."),
    FixedStar("Altair", "alpha Aql", _hms(19, 50, 46.99), _dms(8, 52, 6.0), 0.76, 537.0, 386.0,
              _zod(_CAP, 3, 50), _dms(29, 10), 2.0, True, ("Mars", "Jupiter"),
              "the stars of the Eagle",
              "Almagest XVI.3 (Toomer p. 356): Cap 3;50, +29;10, mag >2."),
    FixedStar("Deneb", "alpha Cyg", _hms(20, 41, 25.92), _dms(45, 16, 49.2), 1.25, 2.0, 2.0,
              _zod(_AQR, 9, 10), _dms(60, 0), 2.0, True, ("Venus", "Mercury"),
              "the bright stars of the Swan",
              "Almagest IX.5 (Toomer p. 350): Aqr 9;10, +60;00, mag 2 (tail of the Bird)."),
    FixedStar("Algol", "beta Per", _hms(3, 8, 10.13), _dms(40, 57, 20.3), 2.12, 3.0, -2.0,
              _zod(_ARI, 29, 40), _dms(23, 0), 2.0, True, ("Saturn", "Jupiter"),
              "the stars in the Gorgon's head of Perseus",
              "Almagest XI.12 (Toomer p. 352): Ari 29;40, +23;00, mag 2."),
    FixedStar("Alcyone", "eta Tau", _hms(3, 47, 29.08), _dms(24, 6, 18.5), 2.87, 19.0, -43.0,
              _zod(_TAU, 2, 30), _dms(3, 40), 5.0, True, ("Moon", "Mars"),
              "the Pleiades",
              "Almagest XXIII.31 (Toomer p. 363): Tau 2;30, +3;40, mag 5. Ptolemy catalogues the "
              "Pleiades outline rather than eta Tau alone (XXIII.30: Tau 2;10, +4;30; XXIII.31: "
              "Tau 2;30, +3;40; XXIII.32: Tau 3;40, +3;20)."),
    FixedStar("Vindemiatrix", "epsilon Vir", _hms(13, 2, 10.60), _dms(10, 57, 32.9), 2.83, -275.0, 20.0,
              _zod(_VIR, 12, 10), _dms(15, 10), 3.0, True, ("Saturn", "Mercury"),
              "the star called Vindemiator (the Grape-Gatherer)",
              "Almagest XXVII.13 (Toomer p. 369): Vir 12;10, +15;10 (D, Ar; other Greek mss. +20;15), mag >3."),
    FixedStar("Denebola", "beta Leo", _hms(11, 49, 3.58), _dms(14, 34, 19.4), 2.13, -499.0, -114.0,
              _zod(_LEO, 24, 30), _dms(11, 50), 1.0, True, ("Saturn", "Venus"),
              "the stars in the tail of the Lion",
              "Almagest XXVI.27 (Toomer p. 368): Leo 24;30, +11;50, mag <1."),
    FixedStar("Canopus", "alpha Car", _hms(6, 23, 57.11), -_dms(52, 41, 44.4), -0.74, 20.0, 24.0,
              _zod(_GEM, 17, 10), -_dms(75, 0), 1.0, True, ("Saturn", "Jupiter"),
              "the bright star of the Ship Argo",
              "Almagest XL.44 (Toomer p. 391): Gem 17;10, -75;00, mag 1."),
    FixedStar("Achernar", "alpha Eri", _hms(1, 37, 42.85), -_dms(57, 14, 12.3), 0.46, 88.0, -40.0,
              None, None, None, True, ("Jupiter",),
              "the last bright star of the River",
              "Absent from the Almagest catalogue: Ptolemy's last star of Eridanus (XXXVI.34, "
              "Toomer p. 386, Ari 0;10, -53;30) is theta Eridani (Acamar); alpha Eri lay below "
              "the Alexandrian horizon."),
    FixedStar("Bellatrix", "gamma Ori", _hms(5, 25, 7.86), _dms(6, 20, 58.9), 1.64, -9.0, -13.0,
              _zod(_TAU, 24, 0), -_dms(17, 30), 2.0, True, ("Mars", "Mercury"),
              "the stars in the shoulders of Orion",
              "Almagest XXXV.3 (Toomer p. 383): Tau 24;00, -17;30, mag 2."),
    FixedStar("Alphard", "alpha Hya", _hms(9, 27, 35.24), -_dms(8, 39, 31.0), 1.98, -15.0, 34.0,
              _zod(_LEO, 0, 0), -_dms(20, 30), 2.0, True, ("Saturn", "Venus"),
              "the bright stars of the Hydra",
              "Almagest XLI.12 (Toomer p. 392): Leo 0;00, -20;30 (P-K emend -23;00), mag 2."),
    FixedStar("Alphecca", "alpha CrB", _hms(15, 34, 41.27), _dms(26, 42, 52.9), 2.23, 120.0, -89.0,
              _zod(_LIB, 14, 40), _dms(44, 30), 2.0, True, ("Venus", "Mercury"),
              "the stars of the Northern Crown",
              "Almagest VI.1 (Toomer p. 347): Lib 14;40, +44;30, mag >2."),
    FixedStar("Zubenelgenubi", "alpha2 Lib", _hms(14, 50, 52.71), -_dms(16, 2, 30.4), 2.75, -106.0, -69.0,
              _zod(_LIB, 18, 0), _dms(0, 40), 2.0, True, ("Jupiter", "Mercury"),
              "the stars at the tips of the Claws",
              "Almagest XXVIII.1 (Toomer p. 371): Lib 18;00, +0;40, mag 2."),
    FixedStar("Zubeneschamali", "beta Lib", _hms(15, 17, 0.41), -_dms(9, 22, 58.5), 2.61, -96.0, -20.0,
              _zod(_LIB, 22, 10), _dms(8, 50), 2.0, True, ("Jupiter", "Mercury"),
              "the stars at the tips of the Claws",
              "Almagest XXVIII.3 (Toomer p. 371): Lib 22;10, +8;50, mag 2."),
    FixedStar("Scheat", "beta Peg", _hms(23, 3, 46.46), _dms(28, 4, 58.0), 2.42, 188.0, 137.0,
              _zod(_PSC, 2, 10), _dms(31, 0), 2.0, True, ("Mars", "Mercury"),
              "the bright stars of Pegasus",
              "Almagest XIX.3 (Toomer p. 358): Psc 2;10, +31;00, mag <2."),
    FixedStar("Markab", "alpha Peg", _hms(23, 4, 45.65), _dms(15, 12, 19.0), 2.49, 61.0, -43.0,
              _zod(_AQR, 26, 40), _dms(19, 40), 2.0, True, ("Mars", "Mercury"),
              "the bright stars of Pegasus",
              "Almagest XIX.4 (Toomer p. 358): Aqr 26;40, +19;40, mag <2."),
    FixedStar("Rasalhague", "alpha Oph", _hms(17, 34, 56.07), _dms(12, 33, 36.1), 2.07, 110.0, -222.0,
              _zod(_SCO, 24, 50), _dms(36, 0), 3.0, True, ("Saturn", "Venus"),
              "the stars of the Serpent-Bearer",
              "Almagest XIII.1 (Toomer p. 354): Sco 24;50, +36;00, mag >3."),
)

BRIGHT_STARS: dict[str, FixedStar] = {s.name: s for s in _STAR_ROWS}
_STAR_ALIASES: dict[str, str] = {
    "pleiades": "Alcyone",
    "alcyone": "Alcyone",
    "dog star": "Sirius",
    "cor leonis": "Regulus",
    "basiliscus": "Regulus",
}


def get_star(name: Union[str, FixedStar]) -> FixedStar:
    """Look up a catalogue star by name (case-insensitive; 'Pleiades' maps to Alcyone)."""
    if isinstance(name, FixedStar):
        return name
    key = name.strip().lower()
    if key in _STAR_ALIASES:
        return BRIGHT_STARS[_STAR_ALIASES[key]]
    for s in _STAR_ROWS:
        if s.name.lower() == key:
            return s
    raise KeyError(f"Unknown star: {name!r}")


# ---------------------------------------------------------------------------
# Coordinate transforms and precession
# ---------------------------------------------------------------------------


def equatorial_to_ecliptic(ra_deg: float, dec_deg: float, eps_deg: float) -> tuple[float, float]:
    """(RA, Dec) -> (ecliptic longitude, latitude), all degrees."""
    a, d, e = math.radians(ra_deg), math.radians(dec_deg), math.radians(eps_deg)
    sin_b = math.sin(d) * math.cos(e) - math.cos(d) * math.sin(e) * math.sin(a)
    lam = math.atan2(math.sin(a) * math.cos(e) * math.cos(d) + math.sin(d) * math.sin(e), math.cos(a) * math.cos(d))
    return norm360(math.degrees(lam)), math.degrees(math.asin(max(-1.0, min(1.0, sin_b))))


def ecliptic_to_equatorial(lon_deg: float, lat_deg: float, eps_deg: float) -> tuple[float, float]:
    """(ecliptic longitude, latitude) -> (RA, Dec), all degrees."""
    l, b, e = math.radians(lon_deg), math.radians(lat_deg), math.radians(eps_deg)
    sin_d = math.sin(b) * math.cos(e) + math.cos(b) * math.sin(e) * math.sin(l)
    ra = math.atan2(math.sin(l) * math.cos(e) * math.cos(b) - math.sin(b) * math.sin(e), math.cos(l) * math.cos(b))
    return norm360(math.degrees(ra)), math.degrees(math.asin(max(-1.0, min(1.0, sin_d))))


def precess_equatorial_from_j2000(ra_deg: float, dec_deg: float, jd: float) -> tuple[float, float]:
    """Rigorous IAU 1976 precession (Meeus 21.2-21.4) of J2000 mean (RA, Dec) to the mean equator of ``jd``."""
    t = (jd - J2000_JD) / 36525.0
    zeta = (2306.2181 * t + 0.30188 * t**2 + 0.017998 * t**3) / 3600.0
    z = (2306.2181 * t + 1.09468 * t**2 + 0.018203 * t**3) / 3600.0
    theta = (2004.3109 * t - 0.42665 * t**2 - 0.041833 * t**3) / 3600.0
    a0, d0 = math.radians(ra_deg), math.radians(dec_deg)
    ze, th = math.radians(zeta), math.radians(theta)
    A = math.cos(d0) * math.sin(a0 + ze)
    B = math.cos(th) * math.cos(d0) * math.cos(a0 + ze) - math.sin(th) * math.sin(d0)
    C = math.sin(th) * math.cos(d0) * math.cos(a0 + ze) + math.cos(th) * math.sin(d0)
    ra = norm360(math.degrees(math.atan2(A, B)) + z)
    dec = math.degrees(math.asin(max(-1.0, min(1.0, C))))
    return ra, dec


def _year_of_jd(jd: float) -> float:
    return 2000.0 + (jd - J2000_JD) / JULIAN_YEAR_DAYS


@dataclass(frozen=True)
class StarPosition:
    """Mean place of a star on a given date (mean equator/equinox of date)."""

    name: str
    jd: float
    ra: float
    dec: float
    lon: float
    lat: float
    obliquity: float
    mag: float


def precess_star_to_jd(star: Union[str, FixedStar], jd: float, apply_proper_motion: bool = True) -> StarPosition:
    """Carry a catalogue star from J2000 to ``jd`` (proper motion, then IAU 1976 precession).

    Returns RA/Dec on the mean equator of date and ecliptic longitude/latitude on the mean
    ecliptic of date (mean obliquity, Laskar/Meeus).
    """
    s = get_star(star)
    ra0, dec0 = s.ra, s.dec
    if apply_proper_motion:
        yrs = (jd - J2000_JD) / JULIAN_YEAR_DAYS
        cos_d = max(1e-6, math.cos(math.radians(dec0)))
        ra0 = ra0 + (s.pm_ra / 3.6e6) * yrs / cos_d
        dec0 = dec0 + (s.pm_dec / 3.6e6) * yrs
    ra, dec = precess_equatorial_from_j2000(ra0, dec0, jd)
    eps = mean_obliquity(_year_of_jd(jd))
    lon, lat = equatorial_to_ecliptic(ra, dec, eps)
    return StarPosition(name=s.name, jd=jd, ra=ra, dec=dec, lon=lon, lat=lat, obliquity=eps, mag=s.mag)


def star_lon_at_year(star: Union[str, FixedStar], year: float) -> float:
    """Tropical ecliptic longitude of a star at a decimal (astronomical) year."""
    jd = J2000_JD + (year - 2000.0) * JULIAN_YEAR_DAYS
    return precess_star_to_jd(star, jd).lon


ALFONSINE_INCREMENT_1252_DEG: float = 17.0 + 8.0 / 60.0  # added to Almagest longitudes in the Alfonsine star tables
ALFONSINE_EPOCH_YEAR: float = 1252.0
ALFONSINE_MEAN_RATE_DEG_PER_YR: float = 360.0 / 49000.0  # mean motion of the eighth sphere (49,000-yr period)
PTOLEMAIC_RATE_DEG_PER_YR: float = 1.0 / 100.0  # Almagest VII.2: 1 degree per century


def gaurico_precession_1530(star: Union[str, FixedStar], year: float = 1530.0) -> dict[str, object]:
    """Compare Renaissance star longitudes for ``year`` with the modern precessed value.

    Three historical reconstructions are reported side by side, all starting from the
    star's *Almagest* longitude:

    * ``ptolemaic_rate_lon`` -- Almagest + 1 degree per century from AD 137 (Ptolemy's rate);
    * ``alfonsine_frozen_lon`` -- Almagest + 17;08 degrees (the Alfonsine star-table
      increment for 1252), as reused unchanged by many later practitioners;
    * ``alfonsine_mean_lon`` -- the 1252 increment carried on at the mean motion of the
      eighth sphere (360 degrees in 49,000 years). The access-and-recess (trepidation)
      term of the full Alfonsine model is not modelled, so this is a first-order figure.

    The Alfonsine tables were the working ephemeris of early-sixteenth-century Italian
    astrologers, Gaurico's circle among them; 1530 is the default comparison year.
    """
    s = get_star(star)
    modern = star_lon_at_year(s, year)
    out: dict[str, object] = {
        "star": s.name,
        "year": year,
        "modern_lon": modern,
        "almagest_lon": s.almagest_lon,
        "almagest_verified": s.almagest_verified,
    }
    if s.almagest_lon is None:
        out.update(ptolemaic_rate_lon=None, alfonsine_frozen_lon=None, alfonsine_mean_lon=None,
                   errors_deg={}, note=s.note)
        return out
    ptol = norm360(s.almagest_lon + (year - ALMAGEST_EPOCH_YEAR) * PTOLEMAIC_RATE_DEG_PER_YR)
    alf_frozen = norm360(s.almagest_lon + ALFONSINE_INCREMENT_1252_DEG)
    alf_mean = norm360(alf_frozen + (year - ALFONSINE_EPOCH_YEAR) * ALFONSINE_MEAN_RATE_DEG_PER_YR)
    out.update(
        ptolemaic_rate_lon=ptol,
        alfonsine_frozen_lon=alf_frozen,
        alfonsine_mean_lon=alf_mean,
        errors_deg={
            "ptolemaic_rate": signed_diff(ptol, modern),
            "alfonsine_frozen": signed_diff(alf_frozen, modern),
            "alfonsine_mean": signed_diff(alf_mean, modern),
        },
        note=s.note,
    )
    return out


def almagest_offset_audit() -> list[dict[str, object]]:
    """Modern-minus-Ptolemy longitude offsets at the Almagest epoch (AD 137) for every star.

    Ptolemy's longitudes run about 1 degree low (his solar theory and 1-degree-per-century
    precession), so a healthy entry shows an offset near +1 degree. Entries far from the
    mean are flagged; the audit is how provisional values are screened.
    """
    rows: list[dict[str, object]] = []
    for s in _STAR_ROWS:
        if s.almagest_lon is None:
            continue
        pos = precess_star_to_jd(s, ALMAGEST_EPOCH_JD)
        rows.append({
            "star": s.name,
            "verified": s.almagest_verified,
            "modern_lon_ad137": pos.lon,
            "almagest_lon": s.almagest_lon,
            "offset_deg": signed_diff(pos.lon, s.almagest_lon),
            "modern_lat_ad137": pos.lat,
            "almagest_lat": s.almagest_lat,
            "lat_offset_deg": pos.lat - (s.almagest_lat or 0.0),
        })
    offs = [r["offset_deg"] for r in rows]  # type: ignore[misc]
    mean = sum(offs) / len(offs)  # type: ignore[arg-type]
    for r in rows:
        r["flag"] = abs(r["offset_deg"] - mean) > 1.5  # type: ignore[operator]
    return rows


# ---------------------------------------------------------------------------
# Horizon geometry, Sun altitude, rise/set
# ---------------------------------------------------------------------------

APPARENT_HORIZON_DEG: float = -0.5667  # star/planet centre at apparent horizon (standard refraction)
SUN_APPARENT_HORIZON_DEG: float = -0.8333  # Sun's upper limb at apparent horizon


def local_sidereal_deg(jd_ut: float, lon_deg: float) -> float:
    """Local apparent sidereal time in degrees (east longitude positive)."""
    return norm360(swe.sidtime(jd_ut) * 15.0 + lon_deg)


def body_equatorial(jd_ut: float, body: str) -> tuple[float, float]:
    """Apparent (RA, Dec) of a Swiss Ephemeris body (true equator of date)."""
    from .ephem import PLANETS

    flag = _ephe_flag() | swe.FLG_EQUATORIAL
    res, _ = swe.calc_ut(jd_ut, PLANETS[body], flag)
    return norm360(float(res[0])), float(res[1])


def altitude_deg(ra_deg: float, dec_deg: float, jd_ut: float, lat_deg: float, lon_deg: float) -> float:
    """Geometric altitude of a point (RA, Dec) at (jd_ut, lat, lon)."""
    h = math.radians(local_sidereal_deg(jd_ut, lon_deg) - ra_deg)
    phi, d = math.radians(lat_deg), math.radians(dec_deg)
    s = math.sin(phi) * math.sin(d) + math.cos(phi) * math.cos(d) * math.cos(h)
    return math.degrees(math.asin(max(-1.0, min(1.0, s))))


def sun_altitude(jd_ut: float, lat_deg: float, lon_deg: float) -> float:
    ra, dec = body_equatorial(jd_ut, "Sun")
    return altitude_deg(ra, dec, jd_ut, lat_deg, lon_deg)


def semi_arc_deg(dec_deg: float, lat_deg: float, h0_deg: float = 0.0) -> Optional[float]:
    """Hour angle (degrees) of rising/setting for altitude ``h0``; None if never crosses."""
    phi, d, h0 = math.radians(lat_deg), math.radians(dec_deg), math.radians(h0_deg)
    den = math.cos(phi) * math.cos(d)
    if abs(den) < 1e-12:
        return None
    c = (math.sin(h0) - math.sin(phi) * math.sin(d)) / den
    if c <= -1.0 or c >= 1.0:
        return None
    return math.degrees(math.acos(c))


def _next_hour_angle_time(jd_start: float, ra_deg: float, lon_deg: float, target_ha_deg: float) -> float:
    """First UT after ``jd_start`` at which the hour angle of a fixed RA equals ``target_ha_deg``."""
    ha_now = norm360(local_sidereal_deg(jd_start, lon_deg) - ra_deg)
    delta = norm360(target_ha_deg - ha_now)
    return jd_start + delta / SIDEREAL_RATE_DEG_PER_DAY


def next_event_fixed(
    jd_start: float, ra_deg: float, dec_deg: float, lat_deg: float, lon_deg: float, event: str,
    h0_deg: float = APPARENT_HORIZON_DEG,
) -> Optional[float]:
    """Next rising/setting/culmination of a fixed point after ``jd_start`` (None if circumpolar/never rises)."""
    if event == "culminating":
        return _next_hour_angle_time(jd_start, ra_deg, lon_deg, 0.0)
    if event == "anti-culminating":
        return _next_hour_angle_time(jd_start, ra_deg, lon_deg, 180.0)
    h = semi_arc_deg(dec_deg, lat_deg, h0_deg)
    if h is None:
        return None
    if event == "rising":
        return _next_hour_angle_time(jd_start, ra_deg, lon_deg, -h)
    if event == "setting":
        return _next_hour_angle_time(jd_start, ra_deg, lon_deg, h)
    raise ValueError(f"Unknown event {event!r}")


def next_event_body(
    jd_start: float, body: str, lat_deg: float, lon_deg: float, event: str,
    h0_deg: Optional[float] = None,
) -> Optional[float]:
    """Next rising/setting of a moving Swiss-Ephemeris body (iterated fixed-point solution)."""
    if h0_deg is None:
        h0_deg = SUN_APPARENT_HORIZON_DEG if body == "Sun" else APPARENT_HORIZON_DEG
    ra, dec = body_equatorial(jd_start, body)
    t = next_event_fixed(jd_start, ra, dec, lat_deg, lon_deg, event, h0_deg)
    if t is None:
        return None
    for _ in range(6):
        ra, dec = body_equatorial(t, body)
        t2 = next_event_fixed(t - 0.3, ra, dec, lat_deg, lon_deg, event, h0_deg)
        if t2 is None:
            return None
        if abs(t2 - t) < 1e-6:
            t = t2
            break
        t = t2
    return t if t >= jd_start - 1e-6 else next_event_body(jd_start + 0.3, body, lat_deg, lon_deg, event, h0_deg)


# ---------------------------------------------------------------------------
# Arcus visionis and heliacal phases
# ---------------------------------------------------------------------------

ARCUS_VISIONIS_PLANETS: dict[str, dict[str, float]] = {
    # Almagest XIII.7
    "ptolemy": {"Saturn": 11.0, "Jupiter": 10.0, "Mars": 11.5, "Venus": 5.0, "Mercury": 10.0},
}


def arcus_visionis(target: Union[str, FixedStar], model: str = "ptolemy", override: Optional[float] = None) -> float:
    """Solar depression (degrees) needed to see ``target`` on the horizon.

    Planets: *Almagest* XIII.7. Stars: 11 + magnitude degrees (12 for first magnitude),
    clamped to [8, 17]; ``override`` replaces either.
    """
    if override is not None:
        return float(override)
    if isinstance(target, str) and target in ARCUS_VISIONIS_PLANETS.get(model, {}):
        return ARCUS_VISIONIS_PLANETS[model][target]
    s = get_star(target)
    return max(8.0, min(17.0, 11.0 + s.mag))


def _target_radec(target: Union[str, FixedStar], jd: float) -> tuple[float, float, bool]:
    """(RA, Dec, is_planet) for a planet name or star."""
    if isinstance(target, str) and target in SEVEN_CLASSICAL:
        ra, dec = body_equatorial(jd, target)
        return ra, dec, True
    pos = precess_star_to_jd(target, jd)
    return pos.ra, pos.dec, False


def local_noon_jd(jd_day: float, lon_deg: float) -> float:
    """UT Julian Day of local mean noon on the civil day containing ``jd_day`` (local mean time)."""
    local = jd_day + lon_deg / 360.0
    return math.floor(local) - lon_deg / 360.0  # JD .0 is noon


def solar_depression_at_star_rise_set(
    jd_day: float,
    target: Union[str, FixedStar],
    lat_deg: float,
    lon_deg: float,
    event: str = "rising",
) -> Optional[dict[str, float]]:
    """Sun's depression below the horizon when ``target`` rises or sets.

    The search window is the 24 hours following local mean noon of the civil day that
    contains ``jd_day`` (so evening events precede the following morning's). Returns None
    for a target that never crosses the horizon at this latitude.
    """
    noon = local_noon_jd(jd_day, lon_deg)
    ra, dec, is_planet = _target_radec(target, noon + 0.5)
    t = next_event_fixed(noon, ra, dec, lat_deg, lon_deg, event)
    if t is None:
        return None
    if is_planet:
        for _ in range(3):
            ra, dec = body_equatorial(t, str(target))
            t2 = next_event_fixed(noon, ra, dec, lat_deg, lon_deg, event)
            if t2 is None:
                return None
            t = t2
    sun_alt = sun_altitude(t, lat_deg, lon_deg)
    return {
        "jd_event": t,
        "sun_altitude_deg": sun_alt,
        "depression_deg": -sun_alt,
        "half": "evening" if (t - noon) < 0.5 else "morning",
    }


def heliacal_phase_status(
    jd_day: float,
    target: Union[str, FixedStar],
    lat_deg: float,
    lon_deg: float,
    av_override: Optional[float] = None,
) -> dict[str, object]:
    """Visibility of ``target``'s rising and setting on one night against its *arcus visionis*."""
    av = arcus_visionis(target, override=av_override)
    rise = solar_depression_at_star_rise_set(jd_day, target, lat_deg, lon_deg, "rising")
    sett = solar_depression_at_star_rise_set(jd_day, target, lat_deg, lon_deg, "setting")
    name = target.name if isinstance(target, FixedStar) else (target if target in SEVEN_CLASSICAL else get_star(target).name)
    return {
        "target": name,
        "arcus_visionis_deg": av,
        "rising": rise,
        "setting": sett,
        "rising_visible": bool(rise and rise["depression_deg"] >= av),
        "setting_visible": bool(sett and sett["depression_deg"] >= av),
        "never_crosses_horizon": rise is None,
    }


_PHASE_NAMES: dict[tuple[str, bool, str], str] = {
    # (event, became_visible, half) -> phase name
    ("rising", True, "morning"): "heliacal_rising",        # morning first (Gamma)
    ("rising", False, "morning"): "morning_last",           # inner planets before superior conjunction
    ("rising", False, "evening"): "acronychal_rising",      # last visible evening rising
    ("rising", True, "evening"): "evening_rising_first",
    ("setting", True, "evening"): "evening_first",          # inner planets after superior conjunction
    ("setting", False, "evening"): "heliacal_setting",      # evening last (Omega)
    ("setting", True, "morning"): "cosmical_setting",       # first visible morning setting
    ("setting", False, "morning"): "morning_setting_last",
}


def find_heliacal_events_in_year(
    target: Union[str, FixedStar],
    year: int,
    lat_deg: float,
    lon_deg: float,
    av_override: Optional[float] = None,
    calendar: str = "historical",
) -> dict[str, object]:
    """Scan one calendar year day by day and report every visibility transition.

    Returns ``{"target", "year", "arcus_visionis_deg", "events": [...], "circumpolar_or_hidden"}``
    where each event carries the phase name (``heliacal_rising``, ``heliacal_setting``,
    ``acronychal_rising``, ``cosmical_setting``, ``evening_first``, ``morning_last``), the
    UT JD of the rising/setting on the first (or last) night of visibility, its calendar
    date, and the solar depression.
    """
    av = arcus_visionis(target, override=av_override)
    jd0 = julday(year, 1, 1, 12.0, calendar=calendar)
    jd1 = julday(year + 1, 1, 1, 12.0, calendar=calendar)
    n_days = int(round(jd1 - jd0))
    events: list[dict[str, object]] = []
    for ev in ("rising", "setting"):
        prev: Optional[tuple[bool, dict[str, float]]] = None
        first = solar_depression_at_star_rise_set(jd0 - 1.0, target, lat_deg, lon_deg, ev)
        if first is not None:
            prev = (first["depression_deg"] >= av, first)
        for k in range(n_days):
            r = solar_depression_at_star_rise_set(jd0 + k, target, lat_deg, lon_deg, ev)
            if r is None:
                prev = None
                continue
            vis = r["depression_deg"] >= av
            if prev is not None and vis != prev[0]:
                rec = r if vis else prev[1]  # the visible night (first or last)
                phase = _PHASE_NAMES[(ev, vis, str(rec["half"]))]
                y, m, d, h = revjul(rec["jd_event"], calendar=calendar)
                events.append({
                    "phase": phase,
                    "event": ev,
                    "jd_event": rec["jd_event"],
                    "date": f"{y:04d}-{m:02d}-{d:02d}" if y > 0 else f"{y:+05d}-{m:02d}-{d:02d}",
                    "ut_hour": h,
                    "depression_deg": rec["depression_deg"],
                })
            prev = (vis, r)
    events.sort(key=lambda e: e["jd_event"])  # type: ignore[arg-type,return-value]
    name = target.name if isinstance(target, FixedStar) else (target if target in SEVEN_CLASSICAL else get_star(target).name)
    return {
        "target": name,
        "year": year,
        "lat_deg": lat_deg,
        "lon_deg": lon_deg,
        "arcus_visionis_deg": av,
        "events": events,
        "circumpolar_or_hidden": not events and solar_depression_at_star_rise_set(jd0, target, lat_deg, lon_deg) is None,
    }


def first_event(result: dict[str, object], phase: str) -> Optional[dict[str, object]]:
    """Pick the first event of a given phase from :func:`find_heliacal_events_in_year` output."""
    for e in result["events"]:  # type: ignore[union-attr]
        if e["phase"] == phase:
            return e
    return None


# ---------------------------------------------------------------------------
# Paranatellonta (parans)
# ---------------------------------------------------------------------------


def angle_ramcs(ra_deg: float, dec_deg: float, lat_deg: float, h0_deg: float = 0.0) -> dict[str, Optional[float]]:
    """RAMC (local sidereal time, degrees) at which a point rises, culminates, sets, anti-culminates."""
    h = semi_arc_deg(dec_deg, lat_deg, h0_deg)
    return {
        "rising": norm360(ra_deg - h) if h is not None else None,
        "culminating": norm360(ra_deg),
        "setting": norm360(ra_deg + h) if h is not None else None,
        "anti-culminating": norm360(ra_deg + 180.0),
    }


def compute_star_parans(
    jd: float,
    lat_deg: float,
    obliquity_deg: Optional[float] = None,
    orb_deg: float = 1.0,
    lon_deg: Optional[float] = None,
    stars: Optional[list[str]] = None,
    planets: tuple[str, ...] = SEVEN_CLASSICAL,
) -> list[dict[str, object]]:
    """Every star-planet paran on the day of ``jd`` at latitude ``lat_deg``.

    Both bodies are expressed in ecliptic coordinates of date (planets from the ephemeris,
    stars from :func:`precess_star_to_jd`) and converted to equatorial with
    ``obliquity_deg`` (default: mean obliquity of date), so a historical obliquity can be
    imposed consistently on both. Angles use the geometric horizon (altitude 0), the
    convention of the classical paran tables. ``orb_deg`` is measured in RAMC (1 degree is
    about 4 minutes of time). If ``lon_deg`` is given, the UT of each paran within the 24 h
    after ``jd`` is also reported. Planet positions are frozen at ``jd`` (the Moon moves
    about 13 degrees a day; tighten the window for lunar parans).
    """
    eps = obliquity_deg if obliquity_deg is not None else mean_obliquity(_year_of_jd(jd))
    names = stars if stars is not None else list(BRIGHT_STARS)
    planet_ramcs: dict[str, dict[str, Optional[float]]] = {}
    for p in planets:
        st = planet_state(jd, p)
        ra, dec = ecliptic_to_equatorial(st.lon, st.lat, eps)
        planet_ramcs[p] = angle_ramcs(ra, dec, lat_deg)
    out: list[dict[str, object]] = []
    lst0 = local_sidereal_deg(jd, lon_deg) if lon_deg is not None else None
    for sname in names:
        pos = precess_star_to_jd(sname, jd)
        ra, dec = ecliptic_to_equatorial(pos.lon, pos.lat, eps)
        sr = angle_ramcs(ra, dec, lat_deg)
        for p, pr in planet_ramcs.items():
            for sa in ANGLES:
                if sr[sa] is None:
                    continue
                for pa in ANGLES:
                    if pr[pa] is None:
                        continue
                    d = signed_diff(sr[sa], pr[pa])  # type: ignore[arg-type]
                    if abs(d) <= orb_deg:
                        ramc = norm360(pr[pa] + d / 2.0)  # type: ignore[operator]
                        rec: dict[str, object] = {
                            "star": sname,
                            "star_angle": sa,
                            "planet": p,
                            "planet_angle": pa,
                            "ramc_star": sr[sa],
                            "ramc_planet": pr[pa],
                            "ramc": ramc,
                            "orb_deg": abs(d),
                            "orb_minutes_time": abs(d) * 4.0 * 360.0 / 360.98564736629,
                        }
                        if lst0 is not None:
                            rec["jd_ut"] = jd + norm360(ramc - lst0) / SIDEREAL_RATE_DEG_PER_DAY
                        out.append(rec)
    out.sort(key=lambda r: r["orb_deg"])  # type: ignore[arg-type,return-value]
    return out


# ---------------------------------------------------------------------------
# Babylonian Goal-Year periods
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GoalYearPeriod:
    body: str
    years: int
    synodic_periods: int
    sidereal_revolutions: int
    note: str = ""


GOAL_YEAR_PERIODS: dict[str, tuple[GoalYearPeriod, ...]] = {
    "Saturn": (GoalYearPeriod("Saturn", 59, 57, 2),),
    "Jupiter": (GoalYearPeriod("Jupiter", 71, 65, 6), GoalYearPeriod("Jupiter", 83, 76, 7)),
    "Mars": (GoalYearPeriod("Mars", 47, 22, 25), GoalYearPeriod("Mars", 79, 37, 42)),
    "Venus": (GoalYearPeriod("Venus", 8, 5, 8),),
    "Mercury": (GoalYearPeriod("Mercury", 46, 145, 46),),
    "Moon": (GoalYearPeriod("Moon", 18, 223, 241, "Saros: 223 synodic months = 6585.32 d; 241 sidereal months"),),
}

MEAN_SYNODIC_DAYS: dict[str, float] = {
    "Saturn": 378.09, "Jupiter": 398.88, "Mars": 779.94, "Venus": 583.92, "Mercury": 115.88, "Moon": 29.530589,
}
MEAN_SIDEREAL_DAYS: dict[str, float] = {
    "Saturn": 10759.22, "Jupiter": 4332.59, "Mars": 686.98, "Venus": 365.2564, "Mercury": 365.2564, "Moon": 27.321662,
}


def goal_year_span_days(period: GoalYearPeriod) -> float:
    """Length of the Goal-Year interval in days (Saros exactly for the Moon)."""
    if period.body == "Moon":
        return period.synodic_periods * MEAN_SYNODIC_DAYS["Moon"]
    return period.years * TROPICAL_YEAR_DAYS


def audit_goal_year_return(body: str, jd_target: float, years: Optional[int] = None) -> list[dict[str, object]]:
    """Test the Goal-Year period(s) for ``body`` against the ephemeris.

    For each period, compares the body's longitude and its elongation from the Sun at
    ``jd_target`` with the same quantities one Goal-Year span earlier. Small differences in
    elongation mean the same synodic phenomenon recurs near the same date, which is what
    the Goal-Year texts rely on. Also reports the mean-motion residuals.
    """
    if body not in GOAL_YEAR_PERIODS:
        raise ValueError(f"No Goal-Year period for {body!r}")
    out: list[dict[str, object]] = []
    for gp in GOAL_YEAR_PERIODS[body]:
        if years is not None and gp.years != years:
            continue
        span = goal_year_span_days(gp)
        jd_goal = jd_target - span
        b1, s1 = planet_state(jd_target, body), planet_state(jd_target, "Sun")
        b0, s0 = planet_state(jd_goal, body), planet_state(jd_goal, "Sun")
        el1, el0 = signed_diff(b1.lon, s1.lon), signed_diff(b0.lon, s0.lon)
        syn_resid = span / MEAN_SYNODIC_DAYS[body] - gp.synodic_periods
        sid_resid = span / MEAN_SIDEREAL_DAYS[body] - gp.sidereal_revolutions
        out.append({
            "body": body,
            "years": gp.years,
            "span_days": span,
            "jd_goal_year": jd_goal,
            "jd_target": jd_target,
            "synodic_periods": gp.synodic_periods,
            "sidereal_revolutions": gp.sidereal_revolutions,
            "synodic_residual_cycles": syn_resid,
            "sidereal_residual_cycles": sid_resid,
            "lon_goal_year": b0.lon,
            "lon_target": b1.lon,
            "delta_lon_deg": signed_diff(b1.lon, b0.lon),
            "elongation_goal_year": el0,
            "elongation_target": el1,
            "delta_elongation_deg": signed_diff(el1, el0),
            "note": gp.note,
        })
    return out


__all__ = [
    "ANGLES",
    "ARCUS_VISIONIS_PLANETS",
    "BRIGHT_STARS",
    "FixedStar",
    "GOAL_YEAR_PERIODS",
    "GoalYearPeriod",
    "StarPosition",
    "almagest_offset_audit",
    "angle_ramcs",
    "arcus_visionis",
    "audit_goal_year_return",
    "compute_star_parans",
    "ecliptic_to_equatorial",
    "equatorial_to_ecliptic",
    "find_heliacal_events_in_year",
    "first_event",
    "gaurico_precession_1530",
    "get_star",
    "heliacal_phase_status",
    "next_event_body",
    "next_event_fixed",
    "precess_equatorial_from_j2000",
    "precess_star_to_jd",
    "solar_depression_at_star_rise_set",
    "star_lon_at_year",
    "sun_altitude",
]
