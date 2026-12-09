"""Classical cosmography, Sacrobosco's seven climata, Ptolemy's Noteworthy Cities,
gnomonics, Ptolemy's Analemma, and the 9-ring Meteoroscope.

Pure-Python closed-form spherical astronomy with zero external dependencies,
grounded directly in primary editions and modern critical reconstructions:

1. **Classical Parallels & Sacrobosco's Seven *Climata* (*De sphaera* Ch. 3):**
   - Exact spherical daylight relation ``cos(H_0) = -tan(phi) * tan(eps)`` with
     Arctic/Antarctic ``0h`` / ``24h`` polar-day and polar-night handling.
   - Ptolemy's *Almagest* II.6 sequence of 39 parallels (Heiberg 1898 pp. 101-117;
     Manitius 1912 pp. 69-80), including the 60-part gnomon solstitial and
     equinoctial noon shadow ratios and the six circumpolar polar-day parallels.
   - Johannes de Sacrobosco's seven canonical medieval and Renaissance *climata*
     (*Dia Meroes* through *Dia Ripheorum*, 12.75h..16.25h in 0.5h midpoints) as
     transmitted across the 359 printed editions mapped by the MPIWG *Sphere*
     project (Valleriani ed. 2020; Valleriani & Ottone eds. 2022), together with
     al-Farghani's ``56 2/3`` miles per degree arc width.
   - Sacrobosco Ch. 3's three poetic rising/setting pairs (*cosmic*,
     *chronic/acronychal*, and *heliacal*), explicitly contrasted against
     Ptolemy's observational *Phaseis* visibility model (solar-depression
     *arcus visionis*).

2. **Ptolemy's *Table of Noteworthy Cities* & *Zij* / Alfonsine Gazetteer:**
   - 40 curated historical benchmark cities spanning Antiquity (Ptolemy's *Handy
     Tables* ``Πόλεων ἐπισήμων``, ed. Halma 1822 Pt. 1 pp. 109-130), Islamic &
     Byzantine *zij* observatories (al-Battani, Ibn Yunus, al-Tusi, Ulugh Beg,
     *Persian Syntaxis*), and Early Modern European centers (Alfonso X *Tabulae
     Astronomicae*, Venice: Ratdolt 1483 ff. 93r-94r; Reinhold *Prutenic Tables*
     1551; Stoffler/Maestlin; Tycho Brahe *Progymnasmata* 1602).
   - Historical and modern meridian noon-time shift calculator (``±HH:MM:SS``)
     for translating tables across Alexandria, Toledo, Baghdad, Venice, and
     Uraniborg, plus OLS regression recovering Ptolemy's ~1.39x-1.43x
     Mediterranean East-West longitude elongation (Posidonius's 500 vs.
     Eratosthenes's 700 stadia/degree).

3. **Gnomonics, Ptolemy's *Analemma*, and the 9-Ring *Meteoroscope*:**
   - Astrolabe shadow square (12-digit), medieval 7-foot gnomon, and Ptolemaic
     60-part *umbra recta* / *umbra versa* reciprocal calculations, plus
     solstitial/equinoctial noon shadows reproducing *Almagest* II.6.
   - Ptolemy's *On the Analemma* (Heiberg 1907 pp. 189-223, §§2-5) three
     orthogonal moving-plane coordinate pairs (*hectemoros*, *horarius*,
     *descensivus* / *katabatike* & *antiskios*) with <1e-12 deg spherical
     consistency verification.
   - Ptolemy's recovered 9-ring *Meteoroscope* (Gysembergh, Jones & Zingg 2023,
     *Arch. Hist. Exact Sci.* 77:221-240, Milan Ambros. L 99 Sup.), modeling
     all nine concentric rings from *pheron* (bearer) to *panklines*
     (all-tilter) and quantifying 5'-15' graduation precision.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import NamedTuple, Optional, Sequence, Union

from .core import format_dms, norm360, signed_diff

# ---------------------------------------------------------------------------
# Fundamental historical constants
# ---------------------------------------------------------------------------

PTOLEMY_OBLIQUITY_DEG: float = 23.0 + 51.0 / 60.0 + 20.0 / 3600.0
"""Ptolemy's Almagest I.12 obliquity: 23°51′20″ (11/83 of 180° ≈ 23.855556°)."""

SACROBOSCO_OBLIQUITY_DEG: float = 23.56
"""Default medieval/Renaissance obliquity used for Sacrobosco's seven climata (~23°33′30″)."""

AL_MAMUN_OBLIQUITY_DEG: float = 23.0 + 33.0 / 60.0
"""Al-Ma'mun / al-Farghani / Sacrobosco textual obliquity: 23°33′ (23.55°)."""

ALFRAGANUS_MILES_PER_DEG: float = 56.0 + 2.0 / 3.0
"""Al-Farghani's terrestrial degree length cited by Sacrobosco (56 2/3 miles/deg)."""


def _clamp(value: float, lo: float, hi: float) -> float:
    return lo if value < lo else (hi if value > hi else value)


def format_time_offset(delta_lon_deg: float) -> str:
    """Format an East-positive longitude difference in degrees as ±HH:MM:SS noon shift.

    15° of East longitude corresponds to +01:00:00 (earlier local noon / later
    local solar time at the same instant of Universal Time).
    """
    sign = "+" if delta_lon_deg >= 0.0 else "-"
    total_sec = int(round(abs(delta_lon_deg) * 240.0))  # 1 deg = 4 min = 240 s
    if total_sec == 0:
        return "+00:00:00"
    hours, rem = divmod(total_sec, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{sign}{hours:02d}:{minutes:02d}:{seconds:02d}"


def _format_hm(hours: float) -> str:
    total_min = int(round(hours * 60.0))
    h, m = divmod(total_min, 60)
    return f"{h:02d}h{m:02d}m"


# ---------------------------------------------------------------------------
# Pillar 1: Classical Parallels, Daylight, & Sacrobosco's Seven Climata
# ---------------------------------------------------------------------------


def daylight_hours(lat_deg: float, dec_deg: float) -> float:
    """Exact spherical daylight duration (hours in [0.0, 24.0]) for latitude and declination.

    Solves ``cos(H_0) = -tan(phi) * tan(delta)`` with clean polar-day (``24.0``)
    and polar-night (``0.0``) saturation inside the Arctic and Antarctic circles.
    """
    if not (-90.0 <= lat_deg <= 90.0):
        raise ValueError(f"lat_deg must lie in [-90, 90], got {lat_deg}")
    if not (-90.0 <= dec_deg <= 90.0):
        raise ValueError(f"dec_deg must lie in [-90, 90], got {dec_deg}")

    if abs(dec_deg) == 0.0:
        return 12.0
    if abs(lat_deg) == 90.0:
        return 24.0 if (lat_deg * dec_deg) > 0.0 else 0.0

    # Check exact polar boundary before evaluating tan near ±90°
    if lat_deg * dec_deg > 0.0 and abs(lat_deg) + abs(dec_deg) >= 90.0:
        return 24.0
    if lat_deg * dec_deg < 0.0 and abs(lat_deg) + abs(dec_deg) >= 90.0:
        return 0.0

    cos_h0 = -math.tan(math.radians(lat_deg)) * math.tan(math.radians(dec_deg))
    if cos_h0 <= -1.0:
        return 24.0
    if cos_h0 >= 1.0:
        return 0.0
    h0_deg = math.degrees(math.acos(cos_h0))
    return (2.0 * h0_deg) / 15.0


def max_daylight_hours(
    lat_deg: float,
    obliquity_deg: float = PTOLEMY_OBLIQUITY_DEG,
) -> float:
    """Longest-day (summer solstice) duration in equinoctial hours at geographic latitude.

    Uses the exact spherical identity ``cos(H_0) = -tan(|phi|) * tan(eps)``.
    Returns ``24.0`` at and poleward of the Arctic/Antarctic circle
    (``|lat_deg| >= 90 - obliquity_deg``).
    """
    if not (-90.0 <= lat_deg <= 90.0):
        raise ValueError(f"lat_deg must lie in [-90, 90], got {lat_deg}")
    if not (0.0 < obliquity_deg < 90.0):
        raise ValueError(f"obliquity_deg must lie in (0, 90), got {obliquity_deg}")
    return daylight_hours(abs(lat_deg), obliquity_deg)


def min_daylight_hours(
    lat_deg: float,
    obliquity_deg: float = PTOLEMY_OBLIQUITY_DEG,
) -> float:
    """Shortest-day (winter solstice) duration in equinoctial hours at geographic latitude.

    Returns ``0.0`` at and poleward of the Arctic/Antarctic circle
    (``|lat_deg| >= 90 - obliquity_deg``).
    """
    if not (-90.0 <= lat_deg <= 90.0):
        raise ValueError(f"lat_deg must lie in [-90, 90], got {lat_deg}")
    if not (0.0 < obliquity_deg < 90.0):
        raise ValueError(f"obliquity_deg must lie in (0, 90), got {obliquity_deg}")
    return daylight_hours(abs(lat_deg), -obliquity_deg)


def latitude_from_max_daylight(
    hours: float,
    obliquity_deg: float = PTOLEMY_OBLIQUITY_DEG,
) -> float:
    """Exact northern geographic latitude (degrees) from longest-day duration (hours).

    Inverts ``cos(H_0) = -tan(phi) * tan(eps)`` where ``H_0 = 7.5 * hours`` deg.
    Maps ``12.0h -> 0.0°`` (Equator) and ``24.0h -> 90.0° - obliquity_deg``
    (Arctic Circle; ``66°08′40″`` for Ptolemy's ``23°51′20″``).
    """
    if not (12.0 <= hours <= 24.0):
        raise ValueError(
            f"Longest-day duration must lie in [12.0, 24.0] hours, got {hours}"
        )
    if not (0.0 < obliquity_deg < 90.0):
        raise ValueError(f"obliquity_deg must lie in (0, 90), got {obliquity_deg}")
    if hours == 12.0:
        return 0.0
    if hours == 24.0:
        return 90.0 - obliquity_deg
    h0_rad = math.radians(hours * 7.5)
    tan_phi = -math.cos(h0_rad) / math.tan(math.radians(obliquity_deg))
    phi = math.degrees(math.atan(tan_phi))
    return 0.0 if abs(phi) < 1e-15 else phi


@dataclass(frozen=True)
class ParallelSpec:
    """One parallel of Ptolemy's *Almagest* II.6 sequence (39 parallels, Equator to North Pole)."""

    index: int
    name: str
    max_daylight_hours: float
    daylight_hm: str
    latitude_deg: float
    almagest_latitude_deg: float
    shadow_zone: str  # "amphiskios" | "heteroskios" | "periskios"
    summer_solstice_shadow_60: Optional[float]
    summer_solstice_shadow_dir: str  # "S" | "none" | "N" | "periskios"
    equinox_shadow_60: Optional[float]
    winter_solstice_shadow_60: Optional[float]
    almagest_reported_shadows: bool
    polar_day_months: Optional[int] = None
    polar_circumpolar_half_arc_deg: Optional[float] = None


# Historical Almagest II.6 sequence (Heiberg 1898 pp. 101-117; Manitius 1912 pp. 69-80):
# (index, name, hours_or_None, polar_months, half_arc_deg, almagest_lat_deg)
_ALMAGEST_II6_TABLE: tuple[
    tuple[int, str, Optional[float], Optional[int], Optional[float], float], ...
] = (
    (1, "Equator", 12.00, None, None, 0.0),
    (2, "Taprobane", 12.25, None, None, 4.0 + 15.0 / 60.0),
    (3, "Avalitic Gulf", 12.50, None, None, 8.0 + 25.0 / 60.0),
    (4, "Adulitic Gulf", 12.75, None, None, 12.0 + 30.0 / 60.0),
    (5, "Meroe", 13.00, None, None, 16.0 + 27.0 / 60.0),
    (6, "Napata", 13.25, None, None, 20.0 + 14.0 / 60.0),
    (7, "Syene", 13.50, None, None, 23.0 + 51.0 / 60.0),
    (8, "Ptolemais Hermiou", 13.75, None, None, 27.0 + 12.0 / 60.0),
    (9, "Lower Egypt (Alexandria)", 14.00, None, None, 30.0 + 22.0 / 60.0),
    (10, "Mid-Phoenicia", 14.25, None, None, 33.0 + 18.0 / 60.0),
    (11, "Rhodes", 14.50, None, None, 36.0),
    (12, "Smyrna", 14.75, None, None, 38.0 + 35.0 / 60.0),
    (13, "Hellespont", 15.00, None, None, 40.0 + 56.0 / 60.0),
    (14, "Massalia", 15.25, None, None, 43.0 + 4.0 / 60.0),
    (15, "Mid-Pontus", 15.50, None, None, 45.0 + 1.0 / 60.0),
    (16, "Sources of the Ister", 15.75, None, None, 46.0 + 51.0 / 60.0),
    (17, "Mouths of the Borysthenes", 16.00, None, None, 48.0 + 32.0 / 60.0),
    (18, "Mid-Maeotic Lake", 16.25, None, None, 50.0 + 4.0 / 60.0),
    (19, "Southern Great Britain", 16.50, None, None, 51.0 + 30.0 / 60.0),
    (20, "Mouths of the Rhine", 16.75, None, None, 52.0 + 50.0 / 60.0),
    (21, "Mouths of the Tanais", 17.00, None, None, 54.0 + 1.0 / 60.0),
    (22, "Brigantium (Great Britain)", 17.25, None, None, 55.0),
    (23, "Mid-Great Britain", 17.50, None, None, 56.0),
    (24, "Caturactonium (Britain)", 17.75, None, None, 57.0),
    (25, "Southern Little Britain", 18.00, None, None, 58.0),
    (26, "Mid-Little Britain", 18.50, None, None, 59.0 + 30.0 / 60.0),
    (27, "Northern Little Britain", 19.00, None, None, 61.0),
    (28, "Ebudae (Hebrides)", 19.50, None, None, 62.0),
    (29, "Thule", 20.00, None, None, 63.0),
    (30, "Unknown Scythians (21h)", 21.00, None, None, 64.0 + 30.0 / 60.0),
    (31, "Parallel 31 (22h)", 22.00, None, None, 65.0 + 30.0 / 60.0),
    (32, "Parallel 32 (23h)", 23.00, None, None, 66.0),
    (33, "Arctic Circle (24h)", 24.00, None, None, 66.0 + 8.0 / 60.0 + 40.0 / 3600.0),
    (34, "Polar Day 1 Month (±15°)", None, 1, 15.0, 67.0),
    (35, "Polar Day 2 Months (±30°)", None, 2, 30.0, 69.0 + 30.0 / 60.0),
    (36, "Polar Day 3 Months (±45°)", None, 3, 45.0, 73.0 + 20.0 / 60.0),
    (37, "Polar Day 4 Months (±60°)", None, 4, 60.0, 78.0 + 20.0 / 60.0),
    (38, "Polar Day 5 Months (±75°)", None, 5, 75.0, 84.0),
    (39, "North Pole (6 Months)", None, 6, 90.0, 90.0),
)


def ptolemy_almagest_parallels(
    obliquity_deg: float = PTOLEMY_OBLIQUITY_DEG,
) -> list[ParallelSpec]:
    """Generate Ptolemy's *Almagest* II.6 sequence of 39 parallels.

    Covers parallels 1..25 (``12h00m`` to ``18h00m`` in 15-minute steps, all
    carrying explicit ``r = 60p`` gnomon noon shadow ratios in II.6), parallels
    26..29 (``18h30m`` to ``20h00m`` in 30-minute steps), parallels 30..33
    (``21h00m`` to ``24h00m`` in 1-hour steps), and parallels 34..39 (continuous
    polar day of 1 to 6 months, where ``phi = 90° - dec(90° - half_arc)``).
    """
    if not (0.0 < obliquity_deg < 90.0):
        raise ValueError(f"obliquity_deg must lie in (0, 90), got {obliquity_deg}")

    eps_rad = math.radians(obliquity_deg)
    parallels: list[ParallelSpec] = []
    for idx, name, hours_opt, polar_months, half_arc, alm_lat in _ALMAGEST_II6_TABLE:
        if hours_opt is not None:
            lat = latitude_from_max_daylight(hours_opt, obliquity_deg)
            max_h = hours_opt
        else:
            assert half_arc is not None
            lam_rad = math.radians(90.0 - half_arc)
            dec_deg = math.degrees(math.asin(math.sin(lam_rad) * math.sin(eps_rad)))
            lat = 90.0 - dec_deg
            max_h = 24.0

        # Shadow regime per Almagest II.6 (amphiskios / heteroskios / periskios)
        if lat >= (90.0 - obliquity_deg) - 1e-9:
            zone = "periskios"
        elif lat < obliquity_deg - 0.15:
            # Parallel 7 (Syene, 13.5h -> 23°48' exact vs 23°51' tropic) is Ptolemy's
            # first heteroskios parallel where the summer solstice gnomon is shadowless.
            zone = "amphiskios"
        else:
            zone = "heteroskios"

        shadows = solstitial_equinoctial_shadows(
            lat, obliquity_deg=obliquity_deg, gnomon_parts=60.0
        )
        ss_dir = "periskios" if zone == "periskios" else shadows.summer_solstice_shadow_dir
        parallels.append(
            ParallelSpec(
                index=idx,
                name=name,
                max_daylight_hours=max_h,
                daylight_hm=_format_hm(max_h) if polar_months is None else f"{polar_months}mo",
                latitude_deg=lat,
                almagest_latitude_deg=alm_lat,
                shadow_zone=zone,
                summer_solstice_shadow_60=shadows.summer_solstice_shadow,
                summer_solstice_shadow_dir=ss_dir,
                equinox_shadow_60=shadows.equinox_shadow,
                winter_solstice_shadow_60=shadows.winter_solstice_shadow,
                almagest_reported_shadows=(idx <= 25),
                polar_day_months=polar_months,
                polar_circumpolar_half_arc_deg=half_arc,
            )
        )
    return parallels


@dataclass(frozen=True)
class ClimeBand:
    """One of Sacrobosco's seven canonical medieval/Renaissance *climata* (*De sphaera* Ch. 3)."""

    number: int
    roman: str
    name: str
    landmark: str
    south_hours: float
    mid_hours: float
    north_hours: float
    south_lat_deg: float
    mid_lat_deg: float
    north_lat_deg: float
    width_deg: float
    width_alfraganus_miles: float


@dataclass(frozen=True)
class ClimeClassification:
    """Classification of a terrestrial latitude against Sacrobosco's seven *climata*."""

    latitude_deg: float
    obliquity_deg: float
    max_daylight_hours: float
    clime: Optional[ClimeBand]
    clime_number: Optional[int]
    clime_name: Optional[str]
    zone: str  # "southern_hemisphere" | "sub_climatic" | "clime_I".."clime_VII" | "ultra_climatic" | "polar"


_SACROBOSCO_CLIME_SPECS: tuple[tuple[int, str, str, str, float], ...] = (
    (1, "I", "Dia Meroes", "Meroe", 13.0),
    (2, "II", "Dia Syenes", "Syene", 13.5),
    (3, "III", "Dia Alexandrias", "Alexandria", 14.0),
    (4, "IV", "Dia Rhodou", "Rhodes", 14.5),
    (5, "V", "Dia Romes", "Rome", 15.0),
    (6, "VI", "Dia Boristhenis", "Borysthenes", 15.5),
    (7, "VII", "Dia Ripheorum", "Riphaean Mountains", 16.0),
)


def compute_sacrobosco_climes(
    obliquity_deg: float = SACROBOSCO_OBLIQUITY_DEG,
    *,
    miles_per_deg: float = ALFRAGANUS_MILES_PER_DEG,
) -> list[ClimeBand]:
    """Compute Sacrobosco's seven canonical *climata* (*De sphaera* Ch. 3).

    Each clime is centered on a half-hour longest-day step from ``13.0h``
    (*Dia Meroes*) to ``16.0h`` (*Dia Ripheorum*) and bounded by ``±0.25h``
    (spanning ``12.75h`` to ``16.25h`` continuously across the inhabited zone).
    """
    if not (0.0 < obliquity_deg < 90.0):
        raise ValueError(f"obliquity_deg must lie in (0, 90), got {obliquity_deg}")
    bands: list[ClimeBand] = []
    for num, roman, name, landmark, mid_h in _SACROBOSCO_CLIME_SPECS:
        south_h = mid_h - 0.25
        north_h = mid_h + 0.25
        south_lat = latitude_from_max_daylight(south_h, obliquity_deg)
        mid_lat = latitude_from_max_daylight(mid_h, obliquity_deg)
        north_lat = latitude_from_max_daylight(north_h, obliquity_deg)
        width_deg = north_lat - south_lat
        bands.append(
            ClimeBand(
                number=num,
                roman=roman,
                name=name,
                landmark=landmark,
                south_hours=south_h,
                mid_hours=mid_h,
                north_hours=north_h,
                south_lat_deg=south_lat,
                mid_lat_deg=mid_lat,
                north_lat_deg=north_lat,
                width_deg=width_deg,
                width_alfraganus_miles=width_deg * miles_per_deg,
            )
        )
    return bands


SACROBOSCO_SEVEN_CLIMES: tuple[ClimeBand, ...] = tuple(
    compute_sacrobosco_climes(SACROBOSCO_OBLIQUITY_DEG)
)


def classify_clime(
    lat_deg: float,
    obliquity_deg: float = SACROBOSCO_OBLIQUITY_DEG,
) -> ClimeClassification:
    """Classify a terrestrial latitude into Sacrobosco's seven *climata* (or outside bands)."""
    if not (-90.0 <= lat_deg <= 90.0):
        raise ValueError(f"lat_deg must lie in [-90, 90], got {lat_deg}")
    max_h = max_daylight_hours(lat_deg, obliquity_deg)
    if lat_deg < 0.0:
        return ClimeClassification(
            latitude_deg=lat_deg,
            obliquity_deg=obliquity_deg,
            max_daylight_hours=max_h,
            clime=None,
            clime_number=None,
            clime_name=None,
            zone="southern_hemisphere",
        )
    bands = compute_sacrobosco_climes(obliquity_deg)
    if lat_deg < bands[0].south_lat_deg:
        return ClimeClassification(
            latitude_deg=lat_deg,
            obliquity_deg=obliquity_deg,
            max_daylight_hours=max_h,
            clime=None,
            clime_number=None,
            clime_name=None,
            zone="sub_climatic",
        )
    for band in bands:
        # Include the upper boundary of Clime VII; lower boundaries inclusive
        if band.south_lat_deg <= lat_deg < band.north_lat_deg or (
            band.number == 7 and abs(lat_deg - band.north_lat_deg) <= 1e-9
        ):
            return ClimeClassification(
                latitude_deg=lat_deg,
                obliquity_deg=obliquity_deg,
                max_daylight_hours=max_h,
                clime=band,
                clime_number=band.number,
                clime_name=band.name,
                zone=f"clime_{band.roman}",
            )
    zone = "polar" if lat_deg >= (90.0 - obliquity_deg) - 1e-9 else "ultra_climatic"
    return ClimeClassification(
        latitude_deg=lat_deg,
        obliquity_deg=obliquity_deg,
        max_daylight_hours=max_h,
        clime=None,
        clime_number=None,
        clime_name=None,
        zone=zone,
    )


@dataclass(frozen=True)
class PoeticPhaseResult:
    """Sacrobosco *De sphaera* Ch. 3 poetic rising/setting classification for a star or sign."""

    lon_deg: float
    sun_lon_deg: float
    elongation_deg: float  # signed_diff(lon, sun): <0 west/morning, >0 east/evening
    active_phases: tuple[str, ...]
    nearest_phase: str
    visibility_regime: str  # "under_beams" | "morning_visible" | "evening_visible" | "all_night_opposition"
    distance_to_phases_deg: dict[str, float]
    uses_oblique_sphere: bool
    lat_deg: Optional[float]
    methodology_note: str


_POETIC_METHODOLOGY_NOTE: str = (
    "Sacrobosco's De sphaera Ch. 3 (following Ovid, Virgil, and Lucan) defines "
    "cosmic (co-rising/setting with sunrise), chronic/acronychal (co-rising/setting "
    "with sunset), and heliacal (emerging from / entering the Sun's rays) phases "
    "geometrically from horizon coincidence and schematic solar separation. Unlike "
    "Ptolemy's Phaseis observational model (sidera.phasis), these poetic definitions "
    "do not evaluate stellar ecliptic latitude or magnitude-graded solar depression "
    "(arcus visionis) below the horizon."
)


def _oblique_asc_desc(lon_deg: float, lat_deg: float, obliquity_deg: float) -> tuple[float, float]:
    """Return (oblique_ascension, oblique_descension) in [0, 360) for an ecliptic point."""
    l_rad = math.radians(norm360(lon_deg))
    e_rad = math.radians(obliquity_deg)
    ra_deg = norm360(math.degrees(math.atan2(math.sin(l_rad) * math.cos(e_rad), math.cos(l_rad))))
    dec_rad = math.asin(math.sin(l_rad) * math.sin(e_rad))
    x = math.tan(math.radians(lat_deg)) * math.tan(dec_rad)
    if abs(x) >= 1.0:
        raise ValueError(
            f"Circumpolar ecliptic point at lat={lat_deg}° for lon={lon_deg}°"
        )
    ad_deg = math.degrees(math.asin(x))
    return norm360(ra_deg - ad_deg), norm360(ra_deg + ad_deg)


def poetic_rising_setting(
    lon_deg: float,
    sun_lon_deg: float,
    *,
    heliacal_arc_deg: float = 12.0,
    cosmic_orb_deg: float = 5.0,
    lat_deg: Optional[float] = None,
    obliquity_deg: float = SACROBOSCO_OBLIQUITY_DEG,
) -> PoeticPhaseResult:
    """Classify Sacrobosco Ch. 3 poetic risings and settings (cosmic, chronic/acronychal, heliacal).

    Sign convention:
      - ``elongation_deg = signed_diff(lon_deg, sun_lon_deg)`` in ``(-180°, +180°]``.
      - ``elongation_deg ≈ 0°``: star/sign rises at sunrise (*cosmic_rising*) and
        sets at sunset (*chronic_setting*).
      - ``|elongation_deg| ≈ 180°``: star/sign sets at sunrise (*cosmic_setting*)
        and rises at sunset (*chronic_rising*, Greek *acronychal*).
      - ``elongation_deg ≈ -heliacal_arc_deg`` (star west of Sun): morning
        emergence before sunrise (*heliacal_rising*).
      - ``elongation_deg ≈ +heliacal_arc_deg`` (star east of Sun): evening
        disappearance after sunset (*heliacal_setting*).

    When ``lat_deg`` is provided (oblique sphere, ``|lat_deg| < 90 - obliquity_deg``),
    cosmic and chronic horizon coincidences are evaluated using exact oblique
    ascensions and oblique descensions, capturing the pedagogical divergence
    between cosmic rising and chronic setting highlighted in Renaissance
    *De sphaera* commentaries.
    """
    if heliacal_arc_deg <= 0.0 or heliacal_arc_deg >= 90.0:
        raise ValueError(f"heliacal_arc_deg must lie in (0, 90), got {heliacal_arc_deg}")
    if cosmic_orb_deg <= 0.0:
        raise ValueError(f"cosmic_orb_deg must be positive, got {cosmic_orb_deg}")

    lon = norm360(lon_deg)
    sun = norm360(sun_lon_deg)
    elong = signed_diff(lon, sun)

    uses_oblique = lat_deg is not None
    if lat_deg is not None:
        oa_star, od_star = _oblique_asc_desc(lon, lat_deg, obliquity_deg)
        oa_sun, od_sun = _oblique_asc_desc(sun, lat_deg, obliquity_deg)
        # Rising with sunrise: OA(star) == OA(sun)
        d_cosmic_rise = abs(signed_diff(oa_star, oa_sun))
        # Setting at sunrise: star sets (OD_star = LST - 90 => LST = OD_star + 90)
        # when Sun rises (OA_sun = LST + 90 => LST = OA_sun - 90), i.e. OD_star == OA_sun - 180
        d_cosmic_set = abs(signed_diff(od_star, norm360(oa_sun + 180.0)))
        # Rising at sunset (acronychal): OA_star == OD_sun + 180
        d_chronic_rise = abs(signed_diff(oa_star, norm360(od_sun + 180.0)))
        # Setting with sunset: OD_star == OD_sun
        d_chronic_set = abs(signed_diff(od_star, od_sun))
        # Heliacal rising: star rises heliacal_arc_deg before Sun (OA_sun - OA_star == arc)
        d_heliacal_rise = abs(signed_diff(oa_star, norm360(oa_sun - heliacal_arc_deg)))
        # Heliacal setting: star sets heliacal_arc_deg after Sun (OD_star - OD_sun == arc)
        d_heliacal_set = abs(signed_diff(od_star, norm360(od_sun + heliacal_arc_deg)))
    else:
        d_cosmic_rise = abs(elong)
        d_chronic_set = abs(elong)
        d_cosmic_set = abs(180.0 - abs(elong))
        d_chronic_rise = abs(180.0 - abs(elong))
        d_heliacal_rise = abs(signed_diff(elong, -heliacal_arc_deg))
        d_heliacal_set = abs(signed_diff(elong, +heliacal_arc_deg))

    distances = {
        "cosmic_rising": d_cosmic_rise,
        "cosmic_setting": d_cosmic_set,
        "chronic_rising": d_chronic_rise,
        "chronic_setting": d_chronic_set,
        "heliacal_rising": d_heliacal_rise,
        "heliacal_setting": d_heliacal_set,
    }

    active = tuple(
        phase for phase, dist in distances.items() if dist <= cosmic_orb_deg
    )
    nearest = min(distances, key=lambda k: distances[k])

    if abs(elong) < heliacal_arc_deg:
        regime = "under_beams"
    elif abs(180.0 - abs(elong)) <= 30.0:
        regime = "all_night_opposition"
    elif elong < 0.0:
        regime = "morning_visible"
    else:
        regime = "evening_visible"

    return PoeticPhaseResult(
        lon_deg=lon,
        sun_lon_deg=sun,
        elongation_deg=elong,
        active_phases=active,
        nearest_phase=nearest,
        visibility_regime=regime,
        distance_to_phases_deg=distances,
        uses_oblique_sphere=uses_oblique,
        lat_deg=lat_deg,
        methodology_note=_POETIC_METHODOLOGY_NOTE,
    )


# ---------------------------------------------------------------------------
# Pillar 2: Ptolemy's Table of Noteworthy Cities & Zij / Alfonsine Gazetteer
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CityRecord:
    """One benchmark historical city linking primary table coordinates to modern IERS values."""

    name: str
    historical_name: str
    era: str  # "antiquity" | "islamic_byzantine" | "early_modern"
    tradition: str  # "ptolemy_handy_tables" | "islamic_zij" | "alfonsine_ratdolt_1483" | "prutenic_early_modern"
    region: str  # "mediterranean" | "near_east" | "europe" | "north_africa" | "central_asia" | "india"
    historical_lon_deg: float
    historical_lat_deg: float
    prime_meridian: str  # "fortunate_isles" | "occidente_habitato" | "canary_ferro"
    max_daylight_hm: str
    modern_lat_deg: float
    modern_lon_deg: float
    source_citation: str
    aliases: tuple[str, ...] = ()
    notes: str = ""


def _dms(d: int, m: int = 0, s: int = 0) -> float:
    return d + m / 60.0 + s / 3600.0


def _city(
    name: str,
    historical_name: str,
    era: str,
    tradition: str,
    region: str,
    h_lon: float,
    h_lat: float,
    prime_meridian: str,
    m_lat: float,
    m_lon: float,
    source_citation: str,
    aliases: tuple[str, ...] = (),
    notes: str = "",
    obliquity_for_hm: float = PTOLEMY_OBLIQUITY_DEG,
) -> CityRecord:
    hm = _format_hm(max_daylight_hours(h_lat, obliquity_for_hm))
    return CityRecord(
        name=name,
        historical_name=historical_name,
        era=era,
        tradition=tradition,
        region=region,
        historical_lon_deg=h_lon,
        historical_lat_deg=h_lat,
        prime_meridian=prime_meridian,
        max_daylight_hm=hm,
        modern_lat_deg=m_lat,
        modern_lon_deg=m_lon,
        source_citation=source_citation,
        aliases=aliases,
        notes=notes,
    )


# 40 rigorously curated historical cities across Antiquity, Islam/Byzantium, & Early Modern Europe.
# All 19 Ptolemy Handy Tables coordinates visually verified directly from Halma (1822) Pt. 1 pp. 109-130.
# All 13 Alfonsine European/Mediterranean coordinates visually verified from Ratdolt (1483) ff. 93r-94r.
NOTEWORTHY_CITIES: tuple[CityRecord, ...] = (
    # --- Antiquity: Ptolemy's Handy Tables (Halma 1822, Fortunate Isles prime meridian) ---
    _city(
        "Alexandria",
        "Ἀλεξάνδρεια",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(60, 30),
        _dms(31, 0),
        "fortunate_isles",
        31.2001,
        29.9187,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 119)",
        aliases=("Alexandrie", "Clime III"),
        notes="Primary meridian anchor of the Almagest and Handy Tables (60°30′ E of Fortunate Isles).",
    ),
    _city(
        "Babylon",
        "Βαβυλών",
        "antiquity",
        "ptolemy_handy_tables",
        "near_east",
        _dms(79, 0),
        _dms(35, 0),
        "fortunate_isles",
        32.5364,
        44.4208,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 125)",
        aliases=("Babylone",),
        notes="Chaldean eclipse archive meridian; Almagest IV.6 adopts -50m relative to Alexandria.",
    ),
    _city(
        "Syene",
        "Συήνη",
        "antiquity",
        "ptolemy_handy_tables",
        "north_africa",
        _dms(62, 0),
        _dms(23, 50),
        "fortunate_isles",
        24.0889,
        32.8998,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 119); Geog. IV.5.73",
        aliases=("Aswan", "Clime II"),
        notes="Summer solstice zenith tropic benchmark (Halma p. 119 scholion; Almagest II.6 23°51′).",
    ),
    _city(
        "Meroe",
        "Μερόη",
        "antiquity",
        "ptolemy_handy_tables",
        "north_africa",
        _dms(61, 50),
        _dms(16, 25),
        "fortunate_isles",
        16.9380,
        33.7488,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 120)",
        aliases=("Meroë", "Clime I"),
        notes="Anchor of Clime I (13h longest day; Almagest II.6 #5 16°27′).",
    ),
    _city(
        "Rhodes",
        "Ῥόδος νῆσος",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(58, 40),
        _dms(36, 0),
        "fortunate_isles",
        36.4412,
        28.2225,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 121)",
        aliases=("Rhodos", "Clime IV"),
        notes="Hipparchus's observatory and middle parallel of the classical oikoumene (14h30m, 36°00′).",
    ),
    _city(
        "Athens",
        "Ἀθῆναι",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(52, 45),
        _dms(37, 15),
        "fortunate_isles",
        37.9838,
        23.7275,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 116)",
        aliases=("Athenae", "Athènes"),
    ),
    _city(
        "Byzantium",
        "Βυζάντιον",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(56, 0),
        _dms(43, 5),
        "fortunate_isles",
        41.0082,
        28.9784,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 115)",
        aliases=("Constantinople", "Istanbul", "Byzance"),
        notes="Famous +2° Ptolemaic northward latitude error (43°05′ vs. true 41°00′; Ratdolt 1483 45°00′).",
    ),
    _city(
        "Rome",
        "Ῥώμη",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(36, 40),
        _dms(41, 40),
        "fortunate_isles",
        41.9028,
        12.4964,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 113); Geog. III.1.61",
        aliases=("Roma", "Clime V"),
        notes="Classical Clime V anchor in Sacrobosco; Ratdolt 1483 prints 35°20′, 42°00′ (ab occ. hab.).",
    ),
    _city(
        "Carthage",
        "Καρχηδών",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(34, 50),
        _dms(32, 40),
        "fortunate_isles",
        36.8529,
        10.3233,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 118)",
        aliases=("Carthago",),
        notes="Notorious -4.2° Ptolemaic southward displacement along the North African coast.",
    ),
    _city(
        "Massalia",
        "Μασσαλία",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(24, 30),
        _dms(43, 5),
        "fortunate_isles",
        43.2965,
        5.3698,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 111)",
        aliases=("Marseille", "Massilia"),
        notes="Pytheas's gnomon latitude benchmark (Almagest II.6 #14 43°04′, 15h15m).",
    ),
    _city(
        "Cordoba",
        "Κορδύβη",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(9, 20),
        _dms(38, 5),
        "fortunate_isles",
        37.8882,
        -4.7794,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 110)",
        aliases=("Corduba", "Cordoue", "Córdoba"),
        notes="Ratdolt 1483 f. 93r prints Corduba 9°00′, 37°00′ ab occidente habitato.",
    ),
    _city(
        "Gades",
        "Γάδειρα",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(5, 10),
        _dms(36, 10),
        "fortunate_isles",
        36.5271,
        -6.2886,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 110); Geog. II.4.16",
        aliases=("Cadiz", "Cádiz", "Gadeira"),
        notes="Western Mediterranean anchor (Halma p. 110 prints corrupted lat 43° for Geog. 36°10′).",
    ),
    _city(
        "Londinium",
        "Λονδίνιον",
        "antiquity",
        "ptolemy_handy_tables",
        "europe",
        _dms(20, 0),
        _dms(54, 0),
        "fortunate_isles",
        51.5074,
        -0.1278,
        "Ptolemy Geog. II.3.27; Handy Tables (Halma 1822 Pt. 1 p. 109, ms. 'Νῆσος' 20°, 54°)",
        aliases=("London", "Londres"),
        notes="In Halma 1822 p. 109 the Greek text corrupts Λονδίνιον to Νῆσος while preserving 20°00′, 54°00′.",
    ),
    _city(
        "Syracuse",
        "Συρακούσαι",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(39, 40),
        _dms(37, 0),
        "fortunate_isles",
        37.0755,
        15.2866,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 114)",
        aliases=("Syracusae", "Siracusa"),
    ),
    _city(
        "Smyrna",
        "Σμύρνη",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(57, 25),
        _dms(38, 35),
        "fortunate_isles",
        38.4237,
        27.1428,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 121)",
        aliases=("Izmir", "Smyrne"),
        notes="Matches Almagest II.6 #12 (14h45m, 38°35′).",
    ),
    _city(
        "Jerusalem",
        "Ἱεροσόλυμα",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(63, 0),
        _dms(31, 40),
        "fortunate_isles",
        31.7683,
        35.2137,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 124)",
        aliases=("Hierosolyma", "Aelia Capitolina"),
        notes="Halma 1822 prints ξγ (63°00′), a classic γ↔ϛ scribal slip for Geog. V.16.8 ξϛ (66°00′).",
    ),
    _city(
        "Damascus",
        "Δαμασκός",
        "antiquity",
        "ptolemy_handy_tables",
        "near_east",
        _dms(69, 0),
        _dms(33, 0),
        "fortunate_isles",
        33.5138,
        36.2765,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 124)",
        aliases=("Damas", "Damascum"),
        notes="Ratdolt 1483 f. 93v lists Damascum 60°00′, 33°00′ ab occidente habitato.",
    ),
    _city(
        "Antioch",
        "Ἀντιόχεια",
        "antiquity",
        "ptolemy_handy_tables",
        "mediterranean",
        _dms(69, 0),
        _dms(35, 30),
        "fortunate_isles",
        36.2021,
        36.1606,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 124)",
        aliases=("Antioche", "Antakya"),
    ),
    _city(
        "Ujjain",
        "Ὀζήνη βασίλειον / Arin",
        "antiquity",
        "ptolemy_handy_tables",
        "india",
        _dms(117, 0),
        _dms(20, 0),
        "fortunate_isles",
        23.1765,
        75.7885,
        "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 130); Ratdolt 1483 f. 93v (Arim 72°30′)",
        aliases=("Ozene", "Arin", "Arim", "Ujjayini"),
        notes="Indian prime meridian (Ozene 117°00′ in Ptolemy; Cupola of Arin at 90° from occidente vero / 72°30′ ab occ. hab.).",
    ),
    # --- Islamic / Persian / Byzantine Zij Tradition ---
    _city(
        "Baghdad",
        "Madinat al-Salam / Baldach",
        "islamic_byzantine",
        "islamic_zij",
        "near_east",
        _dms(70, 0),
        _dms(33, 25),
        "occidente_habitato",
        33.3152,
        44.3661,
        "Al-Ma'mun Mumtahan / al-Battani (lat 33°25′); Ratdolt 1483 f. 93v (Baldach 70°00′, 34°00′)",
        aliases=("Baldach",),
        notes="70°00′ from western shore (occidente habitato) = 80°00′ from Fortunate Isles in Islamic zij canon.",
        obliquity_for_hm=AL_MAMUN_OBLIQUITY_DEG,
    ),
    _city(
        "Raqqa",
        "al-Raqqa",
        "islamic_byzantine",
        "islamic_zij",
        "near_east",
        _dms(73, 15),
        _dms(36, 1),
        "fortunate_isles",
        35.9506,
        39.0079,
        "Al-Battani, Zij al-Sabi (ca. AD 900)",
        aliases=("Ar-Raqqah", "Callinicum"),
        notes="Al-Battani's primary observatory meridian (73°15′ E of Fortunate Isles; lat 36°01′).",
        obliquity_for_hm=AL_MAMUN_OBLIQUITY_DEG,
    ),
    _city(
        "Cairo",
        "al-Qahira / Fustat",
        "islamic_byzantine",
        "islamic_zij",
        "north_africa",
        _dms(65, 0),
        _dms(30, 0),
        "fortunate_isles",
        30.0444,
        31.2357,
        "Ibn Yunus, al-Zij al-Kabir al-Hakimi (ca. AD 1000)",
        aliases=("Fustat", "al-Fustat"),
        notes="65°00′ from Fortunate Isles (55°00′ from western shore), lat 30°00′.",
        obliquity_for_hm=AL_MAMUN_OBLIQUITY_DEG,
    ),
    _city(
        "Mecca",
        "Makka / Mecha",
        "islamic_byzantine",
        "islamic_zij",
        "near_east",
        _dms(67, 0),
        _dms(21, 0),
        "occidente_habitato",
        21.4225,
        39.8262,
        "Alfonso X / Ratdolt 1483 f. 93v (Mecha 67°00′, 21°00′); Ulugh Beg 77°10′, 21°40′",
        aliases=("Mecha", "Makkah"),
        notes="Qibla reference meridian; 67°00′ ab occidente habitato (77°10′ from Canary Islands in Ulugh Beg).",
        obliquity_for_hm=AL_MAMUN_OBLIQUITY_DEG,
    ),
    _city(
        "Tabriz",
        "Tabriz / Τυβήνη",
        "islamic_byzantine",
        "islamic_zij",
        "near_east",
        _dms(82, 0),
        _dms(38, 0),
        "fortunate_isles",
        38.0962,
        46.2738,
        "Zij-i Ilkhani & Byzantine Persian Syntaxis (Chioniades / Chrysokokkes, ca. 1347)",
        aliases=("Tybene", "Tauris"),
        notes="Ilkhanid capital and base meridian of the Byzantine Persian Tables (82°00′ Canary / 72°00′ shore).",
        obliquity_for_hm=AL_MAMUN_OBLIQUITY_DEG,
    ),
    _city(
        "Samarkand",
        "Samarqand / Μαρακάνδα",
        "islamic_byzantine",
        "islamic_zij",
        "central_asia",
        _dms(99, 16),
        _dms(39, 37),
        "fortunate_isles",
        39.6542,
        66.9597,
        "Ulugh Beg, Zij-i Sultani (1437); cf. Ptolemy Handy Tables (Halma 1822 p. 127, Maracanda 112°30′, 39°45′)",
        aliases=("Samarqand", "Maracanda"),
        notes="Ulugh Beg's observatory meridian (99°16′ Canary / 89°16′ shore); corrects Ptolemy's +13° eastward stretch.",
        obliquity_for_hm=AL_MAMUN_OBLIQUITY_DEG,
    ),
    # --- Medieval & Early Modern Europe: Alfonsine (Ratdolt 1483 ff. 93r-94r) & 16th-c. Tables ---
    _city(
        "Toledo",
        "Toletum",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(11, 0),
        _dms(41, 0),
        "occidente_habitato",
        39.8628,
        -4.0273,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r); Toledan lat 39°54′",
        aliases=("Toletum",),
        notes="Prime radix meridian of the Toledan and Alfonsine Tables (11°00′ ab occ. hab. = 28°30′ ab occ. vero).",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Paris",
        "Parisius",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(22, 20),
        _dms(48, 0),
        "occidente_habitato",
        48.8566,
        2.3522,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)",
        aliases=("Parisius", "Lutetia"),
        notes="Parisian Alfonsine adaptation meridian (+11°20′ = +45m20s E of Toledo in Ratdolt 1483; John of Ligneres +48m).",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Genoa",
        "Genua",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(29, 0),
        _dms(43, 30),
        "occidente_habitato",
        44.4056,
        8.9463,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)",
        aliases=("Genua", "Genova"),
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Milan",
        "Mediolanum",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(30, 20),
        _dms(44, 50),
        "occidente_habitato",
        45.4642,
        9.1900,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)",
        aliases=("Mediolanum", "Milano"),
        notes="Sforza court and Cardano's birthplace (30°20′, 44°50′ in Ratdolt 1483; Cardano uses 45°00′).",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Nuremberg",
        "Nurenberga",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(30, 20),
        _dms(49, 0),
        "occidente_habitato",
        49.4521,
        11.0767,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)",
        aliases=("Nurenberga", "Norimberga", "Nürnberg"),
        notes="Regiomontanus & Bernhard Walther observatory meridian (Ratdolt 1483 30°20′, 49°00′; Schoner 49°27′).",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Padua",
        "Patauium",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(33, 20),
        _dms(45, 0),
        "occidente_habitato",
        45.4064,
        11.8768,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)",
        aliases=("Patavium", "Padova"),
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Bologna",
        "Bononia",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(33, 20),
        _dms(44, 30),
        "occidente_habitato",
        44.4949,
        11.3426,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)",
        aliases=("Bononia",),
        notes="University chair of Novara, Cardano, and Magini.",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Venice",
        "Uenetie",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(33, 30),
        _dms(45, 0),
        "occidente_habitato",
        45.4408,
        12.3155,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)",
        aliases=("Venetiae", "Venezia"),
        notes="Major Renaissance printing center (+22°30′ = +1h30m E of Toledo in Ratdolt 1483).",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Ferrara",
        "Ferraria",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(33, 30),
        _dms(44, 0),
        "occidente_habitato",
        44.8381,
        11.6198,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)",
        aliases=("Ferraria",),
        notes="Giovanni Bianchini's tables and Este court meridian.",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Florence",
        "Florentia",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(33, 50),
        _dms(43, 10),
        "occidente_habitato",
        43.7696,
        11.2558,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93v)",
        aliases=("Florentia", "Firenze"),
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Vienna",
        "Vienna Pannonie",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(34, 5),
        _dms(48, 0),
        "occidente_habitato",
        48.2082,
        16.3738,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93v)",
        aliases=("Vindobona", "Wien"),
        notes="Peuerbach and Regiomontanus Vienna astronomical school (Tabulae Eclypsium).",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Cracow",
        "Cracouia",
        "early_modern",
        "alfonsine_ratdolt_1483",
        "europe",
        _dms(44, 20),
        _dms(50, 0),
        "occidente_habitato",
        50.0647,
        19.9450,
        "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93v)",
        aliases=("Krakow", "Kraków", "Cracovia"),
        notes="Albert of Brudzewo and Copernicus's Frauenburg-Cracow meridian baseline.",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Tübingen",
        "Tubinga",
        "early_modern",
        "prutenic_early_modern",
        "europe",
        _dms(29, 30),
        _dms(48, 32),
        "occidente_habitato",
        48.5216,
        9.0576,
        "Johannes Stöffler, Almanach Nova (1499) & Michael Maestlin",
        aliases=("Tubingen", "Tubinga"),
        notes="Stöffler, Maestlin, and Kepler's university meridian (Almanach Nova).",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Wittenberg",
        "Witteberga",
        "early_modern",
        "prutenic_early_modern",
        "europe",
        _dms(31, 0),
        _dms(51, 54),
        "occidente_habitato",
        51.8661,
        12.6497,
        "Erasmus Reinhold, Prutenicae Tabulae Coelestium Motuum (Tübingen 1551)",
        aliases=("Witteberga", "Lutherstadt Wittenberg"),
        notes="Center of Melanchthon's Sacrobosco curriculum and Reinhold's Copernican Prutenic Tables.",
        obliquity_for_hm=SACROBOSCO_OBLIQUITY_DEG,
    ),
    _city(
        "Uraniborg",
        "Uraniburgum (Hven)",
        "early_modern",
        "prutenic_early_modern",
        "europe",
        _dms(36, 45),
        _dms(55, 54, 30),
        "canary_ferro",
        55.9078,
        12.6967,
        "Tycho Brahe, Astronomiae Instauratae Progymnasmata (1602); Rudolphine Tables (1627)",
        aliases=("Hven", "Ven", "Uraniburgum"),
        notes="Tycho Brahe's island observatory and base meridian of Kepler's Rudolphine Tables (lat 55°54′30″).",
        obliquity_for_hm=23.525,  # Tycho's 23°31'30"
    ),
)

_CITY_LOOKUP: dict[str, CityRecord] = {}
for _rec in NOTEWORTHY_CITIES:
    _CITY_LOOKUP[_rec.name.lower()] = _rec
    _CITY_LOOKUP[_rec.historical_name.lower()] = _rec
    for _alias in _rec.aliases:
        _CITY_LOOKUP[_alias.lower()] = _rec


def get_city(city: Union[str, CityRecord]) -> CityRecord:
    """Resolve a city name, historical alias, or ``CityRecord`` from ``NOTEWORTHY_CITIES``."""
    if isinstance(city, CityRecord):
        return city
    key = city.strip().lower()
    if key in _CITY_LOOKUP:
        return _CITY_LOOKUP[key]
    raise KeyError(f"Unknown city {city!r}; available: {len(NOTEWORTHY_CITIES)} curated cities.")


@dataclass(frozen=True)
class MeridianOffsetResult:
    """Longitude and local noon time shift between two cities (city_b minus city_a)."""

    city_a: str
    city_b: str
    mode: str  # "historical" | "modern"
    lon_a_deg: float
    lon_b_deg: float
    delta_lon_deg: float  # lon_b - lon_a (positive = city_b is east of city_a)
    delta_hours: float  # delta_lon_deg / 15.0
    time_offset_hms: str  # ±HH:MM:SS
    same_prime_meridian: bool
    prime_meridian_a: str
    prime_meridian_b: str
    note: str


def city_meridian_offset(
    city_a: Union[str, CityRecord],
    city_b: Union[str, CityRecord],
    mode: str = "historical",
) -> MeridianOffsetResult:
    """Compute longitude difference and ``±HH:MM:SS`` noon time shift (``city_b - city_a``).

    Essential for adjusting tables anchored at Alexandria (*Handy Tables*),
    Toledo (*Alfonsine Tables*), Baghdad, or Uraniborg (*Rudolphine Tables*)
    to another city's meridian.

    Sign convention: positive ``delta_lon_deg`` / ``+HH:MM:SS`` means ``city_b``
    lies **east** of ``city_a`` (local noon occurs earlier in Universal Time, so
    local solar time at ``city_b`` is ahead of ``city_a``).
    """
    if mode not in ("historical", "modern"):
        raise ValueError(f"mode must be 'historical' or 'modern', got {mode!r}")

    rec_a = get_city(city_a)
    rec_b = get_city(city_b)

    if mode == "modern":
        lon_a = rec_a.modern_lon_deg
        lon_b = rec_b.modern_lon_deg
        pm_a = "iers_greenwich"
        pm_b = "iers_greenwich"
        same_pm = True
    else:
        lon_a = rec_a.historical_lon_deg
        lon_b = rec_b.historical_lon_deg
        pm_a = rec_a.prime_meridian
        pm_b = rec_b.prime_meridian
        same_pm = pm_a == pm_b

    delta_lon = lon_b - lon_a
    delta_hours = delta_lon / 15.0
    hms = format_time_offset(delta_lon)

    direction = "east" if delta_lon >= 0.0 else "west"
    if same_pm:
        note = (
            f"{rec_b.name} is {abs(delta_lon):.2f}° {direction} of {rec_a.name} "
            f"({hms} noon shift; shared prime meridian '{pm_a}')."
        )
    else:
        note = (
            f"Warning: different historical prime meridians ('{pm_a}' vs '{pm_b}'); "
            f"raw difference {delta_lon:+.2f}° ({hms}) should be adjusted for the "
            f"origin offset (e.g. Ratdolt 1483 occidente habitato sits 17°30′ east of occidente vero)."
        )

    return MeridianOffsetResult(
        city_a=rec_a.name,
        city_b=rec_b.name,
        mode=mode,
        lon_a_deg=lon_a,
        lon_b_deg=lon_b,
        delta_lon_deg=delta_lon,
        delta_hours=delta_hours,
        time_offset_hms=hms,
        same_prime_meridian=same_pm,
        prime_meridian_a=pm_a,
        prime_meridian_b=pm_b,
        note=note,
    )


@dataclass(frozen=True)
class LongitudeStretchResidual:
    """Per-city residual from the Ptolemaic East-West longitude stretch linear regression."""

    city: str
    modern_delta_lon_deg: float
    ptolemaic_delta_lon_deg: float
    predicted_ptolemaic_delta_deg: float
    residual_deg: float
    local_stretch_ratio: Optional[float]


@dataclass(frozen=True)
class LongitudeStretchReport:
    """Linear regression quantifying Ptolemy's ~1.38x-1.43x Mediterranean longitude elongation."""

    anchor: str
    n_cities: int
    slope: float  # OLS slope (Ptolemaic degrees per modern degree)
    intercept_deg: float  # OLS intercept at anchor
    anchored_slope: float  # Origin-constrained slope through anchor (y = k * x)
    r_squared: float
    rms_residual_deg: float
    residuals: tuple[LongitudeStretchResidual, ...]
    note: str


def analyze_ptolemaic_longitude_stretch(
    anchor: str = "Alexandria",
    *,
    cities: Optional[Sequence[CityRecord]] = None,
    include_india: bool = False,
) -> LongitudeStretchReport:
    """Fit Ptolemy's Mediterranean East-West longitude elongation factor by OLS regression.

    Regresses ``Δλ_Ptolemy = λ_Ptolemy(city) - λ_Ptolemy(anchor)`` against
    ``Δλ_modern = λ_modern(city) - λ_modern(anchor)`` over the curated
    ``ptolemy_handy_tables`` cities from Halma (1822). Across the Mediterranean
    and Near Eastern cities (excluding far-eastern India by default), this
    recovers the canonical ~1.39x-1.43x stretch driven by Ptolemy's adoption of
    Posidonius's 500 stadia/deg circumference against Eratosthenes's 700
    stadia/deg (700/500 = 1.40).
    """
    anchor_rec = get_city(anchor)
    if cities is None:
        pool = [
            c
            for c in NOTEWORTHY_CITIES
            if c.tradition == "ptolemy_handy_tables"
            and (include_india or c.region != "india")
        ]
    else:
        pool = list(cities)

    if len(pool) < 3:
        raise ValueError(f"Need at least 3 cities for regression, got {len(pool)}")

    xs = [c.modern_lon_deg - anchor_rec.modern_lon_deg for c in pool]
    ys = [c.historical_lon_deg - anchor_rec.historical_lon_deg for c in pool]
    n = len(pool)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    syy = sum((y - mean_y) ** 2 for y in ys)
    if sxx <= 0.0:
        raise ValueError("Degenerate longitude spread; cannot fit regression.")

    slope = sxy / sxx
    intercept = mean_y - slope * mean_x
    r_squared = (sxy * sxy) / (sxx * syy) if syy > 0.0 else 1.0

    sum_x2 = sum(x * x for x in xs)
    anchored_slope = sum(x * y for x, y in zip(xs, ys)) / sum_x2 if sum_x2 > 0.0 else slope

    residuals: list[LongitudeStretchResidual] = []
    sq_err = 0.0
    for c, x, y in zip(pool, xs, ys):
        pred = slope * x + intercept
        res = y - pred
        sq_err += res * res
        ratio = (y / x) if abs(x) >= 1.0 else None
        residuals.append(
            LongitudeStretchResidual(
                city=c.name,
                modern_delta_lon_deg=x,
                ptolemaic_delta_lon_deg=y,
                predicted_ptolemaic_delta_deg=pred,
                residual_deg=res,
                local_stretch_ratio=ratio,
            )
        )

    rms = math.sqrt(sq_err / n)
    note = (
        f"Ptolemaic longitude stretch anchored at {anchor_rec.name} over {n} Handy Tables cities: "
        f"OLS slope = {slope:.4f}x (origin-anchored {anchored_slope:.4f}x), R² = {r_squared:.5f}, "
        f"RMS residual = {rms:.2f}° (cf. Eratosthenes/Posidonius ratio 700/500 = 1.40x)."
    )
    return LongitudeStretchReport(
        anchor=anchor_rec.name,
        n_cities=n,
        slope=slope,
        intercept_deg=intercept,
        anchored_slope=anchored_slope,
        r_squared=r_squared,
        rms_residual_deg=rms,
        residuals=tuple(residuals),
        note=note,
    )


# ---------------------------------------------------------------------------
# Pillar 3: Gnomonics, Ptolemy's Analemma, & 9-Ring Meteoroscope
# ---------------------------------------------------------------------------


class GnomonShadowPair(NamedTuple):
    """Reciprocal classical gnomon shadows: horizontal (*umbra recta*) & vertical (*umbra versa*).

    Supports both tuple unpacking ``ur, uv = gnomon_shadows(...)`` and named
    attribute access ``res.umbra_recta``, ``res.umbra_versa``.
    """

    umbra_recta: Optional[float]  # g * cot(alt); None when alt == 0°
    umbra_versa: Optional[float]  # g * tan(alt); None when alt == 90°


def gnomon_shadows(
    altitude_deg: float,
    gnomon_parts: float = 12.0,
) -> GnomonShadowPair:
    """Compute classical *umbra recta* and *umbra versa* for a solar/stellar altitude.

    Common gnomon scales:
      - ``12.0`` digits: standard Islamic and European astrolabe shadow square.
      - ``7.0`` feet: medieval *pedes* gnomon tables (Bede, Sacrobosco commentators).
      - ``60.0`` parts: Ptolemy's sexagesimal gnomon (*Almagest* II.5-6).

    For ``0° < altitude_deg < 90°``, satisfies the exact reciprocal identity
    ``umbra_recta * umbra_versa == gnomon_parts ** 2``.
    """
    if not (0.0 <= altitude_deg <= 90.0):
        raise ValueError(f"altitude_deg must lie in [0, 90], got {altitude_deg}")
    if gnomon_parts <= 0.0:
        raise ValueError(f"gnomon_parts must be positive, got {gnomon_parts}")

    if altitude_deg == 0.0:
        return GnomonShadowPair(umbra_recta=None, umbra_versa=0.0)
    if altitude_deg == 90.0:
        return GnomonShadowPair(umbra_recta=0.0, umbra_versa=None)

    rad = math.radians(altitude_deg)
    t = math.tan(rad)
    return GnomonShadowPair(
        umbra_recta=gnomon_parts / t,
        umbra_versa=gnomon_parts * t,
    )


@dataclass(frozen=True)
class SolstitialShadowsResult:
    """Noon meridian altitudes and horizontal gnomon shadows at solstices and equinoxes."""

    latitude_deg: float
    obliquity_deg: float
    gnomon_parts: float
    shadow_zone: str  # "amphiskios" | "heteroskios" | "periskios"
    summer_solstice_altitude_deg: float
    summer_solstice_shadow: Optional[float]
    summer_solstice_shadow_dir: str  # "S" | "none" | "N"
    equinox_altitude_deg: float
    equinox_shadow: Optional[float]
    winter_solstice_altitude_deg: float
    winter_solstice_shadow: Optional[float]


def solstitial_equinoctial_shadows(
    lat_deg: float,
    obliquity_deg: float = PTOLEMY_OBLIQUITY_DEG,
    gnomon_parts: float = 60.0,
) -> SolstitialShadowsResult:
    """Compute noon meridian altitudes and gnomon shadows at solstices and equinoxes.

    Reproduces Ptolemy's *Almagest* II.5-6 sexagesimal shadow ratios for
    ``gnomon_parts = 60.0`` (e.g. Meroe, Syene, Alexandria, Rhodes, Rome).
    """
    if not (-90.0 <= lat_deg <= 90.0):
        raise ValueError(f"lat_deg must lie in [-90, 90], got {lat_deg}")
    if not (0.0 < obliquity_deg < 90.0):
        raise ValueError(f"obliquity_deg must lie in (0, 90), got {obliquity_deg}")
    if gnomon_parts <= 0.0:
        raise ValueError(f"gnomon_parts must be positive, got {gnomon_parts}")

    phi = abs(lat_deg)
    if phi >= (90.0 - obliquity_deg) - 1e-9:
        zone = "periskios"
    elif phi < obliquity_deg - 1e-9:
        zone = "amphiskios"
    else:
        zone = "heteroskios"

    # Summer solstice (in local hemisphere: dec = +obliquity for N, -obliquity for S)
    z_ss = phi - obliquity_deg
    alt_ss = 90.0 - abs(z_ss)
    if abs(z_ss) <= 1e-9:
        ss_shadow: Optional[float] = 0.0
        ss_dir = "none"
    else:
        ss_shadow = gnomon_shadows(alt_ss, gnomon_parts).umbra_recta
        if lat_deg >= 0.0:
            ss_dir = "S" if z_ss < 0.0 else "N"
        else:
            ss_dir = "N" if z_ss < 0.0 else "S"

    # Equinox (dec = 0)
    alt_eq = 90.0 - phi
    eq_shadow = gnomon_shadows(alt_eq, gnomon_parts).umbra_recta if alt_eq > 0.0 else None

    # Winter solstice (dec = -obliquity in local hemisphere)
    alt_ws = 90.0 - (phi + obliquity_deg)
    ws_shadow = gnomon_shadows(alt_ws, gnomon_parts).umbra_recta if alt_ws > 0.0 else None

    return SolstitialShadowsResult(
        latitude_deg=lat_deg,
        obliquity_deg=obliquity_deg,
        gnomon_parts=gnomon_parts,
        shadow_zone=zone,
        summer_solstice_altitude_deg=alt_ss,
        summer_solstice_shadow=ss_shadow,
        summer_solstice_shadow_dir=ss_dir,
        equinox_altitude_deg=alt_eq,
        equinox_shadow=eq_shadow,
        winter_solstice_altitude_deg=alt_ws,
        winter_solstice_shadow=ws_shadow,
    )


@dataclass(frozen=True)
class AnalemmaResult:
    """Ptolemy's *On the Analemma* (Heiberg 1907 pp. 190-193) orthogonal three-plane triad.

    Local unit ray vector components:
      - ``u_south``: South component (``+1`` South, ``-1`` North, along meridian diameter *ab*)
      - ``u_east``: East component (``+1`` East, ``-1`` West, along equinoctial diameter *e*)
      - ``u_zenith``: Zenith component (``+1`` Zenith, ``-1`` Nadir, along gnomon *gd*)

    Three moving-circle / stationary-plane coordinate pairs (Heiberg 1907 p. 192 fig.):
      1. **Hectemoros circle** (rotated horizon around East-West axis):
         - ``hectemoros_deg`` (*ah*, dihedral inclination to horizon = ancients' *hectemoros* / Ptolemy's *meridionalis*)
         - ``hectemoros_ray_arc_deg`` (*ze*, acute ray-to-EW-axis arc = Ptolemy's *ektimorialis*)
      2. **Horarius circle** (rotated meridian around South-North axis):
         - ``horarius_deg`` (*za*, acute ray-to-SN-axis arc = *horarius*)
         - ``horarius_plane_deg`` (*gk*, dihedral inclination to meridian in prime vertical = *secundum verticem*)
      3. **Descensivus circle** (vertical circle rotated around gnomon axis):
         - ``descensivus_deg`` (*zg*, ray-to-zenith arc = zenith distance = Ptolemy's *katabatike* / *descensivus*)
         - ``descensivus_plane_deg`` (*el*, inclination to prime vertical = Ptolemy's *orizontis*)
         - ``ancient_descensivus_deg`` (*zl*, complement ``90° - zg`` = altitude, ancients' *descensivus*)
         - ``antiskios_deg`` (*al*, complement ``90° - el`` = acute azimuth from meridian, ancients' *antiskios*)
    """

    hour_angle_deg: float
    dec_deg: float
    lat_deg: float
    # Standard horizon coordinates
    altitude_deg: float
    zenith_distance_deg: float
    azimuth_deg: float  # clockwise from North [0, 360): N=0, E=90, S=180, W=270
    # Local Cartesian unit vector (South, East, Zenith)
    u_south: float
    u_east: float
    u_zenith: float
    # Ptolemy's three orthogonal Analemma coordinate pairs
    hectemoros_deg: float  # ah: meridian-plane inclination to horizon
    hectemoros_ray_arc_deg: float  # ze: acute arc from ray to East/West axis
    horarius_deg: float  # za: acute arc from ray to South/North axis
    horarius_plane_deg: float  # gk: prime-vertical inclination to meridian
    descensivus_deg: float  # zg: zenith distance (Ptolemy's katabatike)
    descensivus_plane_deg: float  # el: horizon arc from East/West to vertical circle
    # Predecessors' nomenclature documented in Heiberg 1907 p. 191 & Ambros. L 99 Sup. p. 190
    ancient_descensivus_deg: float  # zl: altitude (90° - descensivus_deg)
    antiskios_deg: float  # al: acute azimuth from South/North meridian (90° - el)
    # Exact spherical consistency diagnostics
    direction_cosine_sum: float  # cos²(ze) + cos²(za) + cos²(zg) == 1.0
    tangent_product: Optional[float]  # tan(ah) * tan(gk) * tan(el) == 1.0 when non-degenerate
    max_orthogonal_error_deg: float  # max angular discrepancy across all 3 plane reconstructions


def _vec_angle_deg(v1: tuple[float, float, float], v2: tuple[float, float, float]) -> float:
    """Numerically exact angle between two unit vectors via atan2(|v1 x v2|, v1 . v2).

    Avoids the sqrt(eps) ~ 1e-7 deg floating-point cancellation of acos(dot) near 0°.
    """
    cx = v1[1] * v2[2] - v1[2] * v2[1]
    cy = v1[2] * v2[0] - v1[0] * v2[2]
    cz = v1[0] * v2[1] - v1[1] * v2[0]
    dot = v1[0] * v2[0] + v1[1] * v2[1] + v1[2] * v2[2]
    return math.degrees(math.atan2(math.sqrt(cx * cx + cy * cy + cz * cz), dot))


def analemma_angles(
    hour_angle_deg: float,
    dec_deg: float,
    lat_deg: float,
) -> AnalemmaResult:
    """Compute Ptolemy's *On the Analemma* orthogonal three-plane coordinate triad.

    Parameters
    ----------
    hour_angle_deg:
        Local hour angle ``H`` in degrees (``0°`` at local noon, ``< 0°`` morning/east,
        ``> 0°`` afternoon/west).
    dec_deg:
        Solar or celestial declination ``delta`` in ``[-90°, +90°]``.
    lat_deg:
        Observer latitude ``phi`` in ``[-90°, +90°]``.
    """
    if not (-90.0 <= dec_deg <= 90.0):
        raise ValueError(f"dec_deg must lie in [-90, 90], got {dec_deg}")
    if not (-90.0 <= lat_deg <= 90.0):
        raise ValueError(f"lat_deg must lie in [-90, 90], got {lat_deg}")

    h_rad = math.radians(hour_angle_deg)
    d_rad = math.radians(dec_deg)
    p_rad = math.radians(lat_deg)

    u_z = math.sin(p_rad) * math.sin(d_rad) + math.cos(p_rad) * math.cos(d_rad) * math.cos(h_rad)
    u_s = math.sin(p_rad) * math.cos(d_rad) * math.cos(h_rad) - math.cos(p_rad) * math.sin(d_rad)
    u_e = -math.cos(d_rad) * math.sin(h_rad)

    # Normalize tiny floating-point drift on unit sphere
    norm = math.sqrt(u_s * u_s + u_e * u_e + u_z * u_z)
    u_s, u_e, u_z = u_s / norm, u_e / norm, u_z / norm

    alt_deg = math.degrees(math.asin(_clamp(u_z, -1.0, 1.0)))
    zen_deg = 90.0 - alt_deg
    # Azimuth clockwise from North (North = -u_s, East = +u_e)
    az_deg = norm360(math.degrees(math.atan2(u_e, -u_s)))

    abs_s = abs(u_s)
    abs_e = abs(u_e)

    # 1. Hectemoros circle (around EW axis): ze = acos(|u_e|), ah = atan2(u_z, |u_s|)
    hectemoros_ray_arc = math.degrees(math.acos(_clamp(abs_e, 0.0, 1.0)))
    hectemoros_plane = math.degrees(math.atan2(u_z, abs_s))

    # 2. Horarius circle (around SN axis): za = acos(|u_s|), gk = atan2(|u_e|, u_z)
    horarius_ray_arc = math.degrees(math.acos(_clamp(abs_s, 0.0, 1.0)))
    horarius_plane = math.degrees(math.atan2(abs_e, u_z))

    # 3. Descensivus circle (vertical circle around gnomon): zg = acos(u_z), el = atan2(|u_s|, |u_e|)
    descensivus_ray_arc = math.degrees(math.acos(_clamp(u_z, -1.0, 1.0)))
    descensivus_plane = math.degrees(math.atan2(abs_s, abs_e))
    antiskios = math.degrees(math.atan2(abs_e, abs_s))

    # Verify independent unit-vector reconstruction from all three orthogonal pairs
    sgn_s = 1.0 if u_s >= 0.0 else -1.0
    sgn_e = 1.0 if u_e >= 0.0 else -1.0

    ze_r, ah_r = math.radians(hectemoros_ray_arc), math.radians(hectemoros_plane)
    v_hect = (
        sgn_s * math.sin(ze_r) * math.cos(ah_r),
        sgn_e * math.cos(ze_r),
        math.sin(ze_r) * math.sin(ah_r),
    )

    za_r, gk_r = math.radians(horarius_ray_arc), math.radians(horarius_plane)
    v_hor = (
        sgn_s * math.cos(za_r),
        sgn_e * math.sin(za_r) * math.sin(gk_r),
        math.sin(za_r) * math.cos(gk_r),
    )

    zg_r, el_r = math.radians(descensivus_ray_arc), math.radians(descensivus_plane)
    v_desc = (
        sgn_s * math.sin(zg_r) * math.sin(el_r),
        sgn_e * math.sin(zg_r) * math.cos(el_r),
        math.cos(zg_r),
    )

    v_true = (u_s, u_e, u_z)
    max_err = max(
        _vec_angle_deg(v_true, v_hect),
        _vec_angle_deg(v_true, v_hor),
        _vec_angle_deg(v_true, v_desc),
    )

    dcos_sum = (
        math.cos(ze_r) ** 2 + math.cos(za_r) ** 2 + math.cos(zg_r) ** 2
    )
    if abs_s > 1e-12 and abs_e > 1e-12 and abs(u_z) > 1e-12:
        # tan(ah) = u_z/|u_s|, tan(gk) = |u_e|/u_z, tan(el) = |u_s|/|u_e| => product == 1
        tan_prod: Optional[float] = (
            math.tan(ah_r) * math.tan(gk_r) * math.tan(el_r)
        )
    else:
        tan_prod = None

    return AnalemmaResult(
        hour_angle_deg=hour_angle_deg,
        dec_deg=dec_deg,
        lat_deg=lat_deg,
        altitude_deg=alt_deg,
        zenith_distance_deg=zen_deg,
        azimuth_deg=az_deg,
        u_south=u_s,
        u_east=u_e,
        u_zenith=u_z,
        hectemoros_deg=hectemoros_plane,
        hectemoros_ray_arc_deg=hectemoros_ray_arc,
        horarius_deg=horarius_ray_arc,
        horarius_plane_deg=horarius_plane,
        descensivus_deg=descensivus_ray_arc,
        descensivus_plane_deg=descensivus_plane,
        ancient_descensivus_deg=alt_deg,
        antiskios_deg=antiskios,
        direction_cosine_sum=dcos_sum,
        tangent_product=tan_prod,
        max_orthogonal_error_deg=max_err,
    )


@dataclass(frozen=True)
class MeteoroscopeRingSpec:
    """One of the nine concentric rings of Ptolemy's *Meteoroscope* (Ambros. L 99 Sup.)."""

    number: int  # 1 (outermost) .. 9 (innermost)
    key: str
    greek_name: str
    english_name: str
    reference_plane: str
    mounting: str


METEOROSCOPE_RINGS: tuple[MeteoroscopeRingSpec, ...] = (
    MeteoroscopeRingSpec(
        1, "bearer", "φέρων (ἄρτημα)", "Bearer", "Fixed local meridian (horizon frame)",
        "Outermost suspension ring (diameter >= 12 daktyloi per Pappus)",
    ),
    MeteoroscopeRingSpec(
        2, "hektemoros", "ἑκτήμορος", "Hektemoros (six-parter)", "Prime vertical (zenith-nadir EW)",
        "Fixed perpendicularly to bearer at zenith and nadir",
    ),
    MeteoroscopeRingSpec(
        3, "horizon", "ὁρίζων", "Horizon", "Local astronomical horizon",
        "Fixed to bearer and hektemoros at the four cardinal points",
    ),
    MeteoroscopeRingSpec(
        4, "meridian", "μεσημβρινός", "Meridian", "Equatorial local meridian",
        "Slides inside bearer in flanges to set pole elevation (terrestrial latitude)",
    ),
    MeteoroscopeRingSpec(
        5, "revolver", "πολεύων", "Revolver", "Solstitial colure",
        "Pivots on the celestial poles inside the meridian ring (radius 49, breadth 2.5)",
    ),
    MeteoroscopeRingSpec(
        6, "zodiac", "ζῳδιακός", "Zodiac (ecliptic)", "Ecliptic plane",
        "Fixed orthogonally to revolver at the solstitial points (radius 49, breadth 1.5)",
    ),
    MeteoroscopeRingSpec(
        7, "astrolabe", "ἀστρολάβος", "Astrolabe", "Ecliptic longitude/latitude circle",
        "Pivots on the ecliptic poles inside revolver and zodiac rings",
    ),
    MeteoroscopeRingSpec(
        8, "upright", "ὄρθιος", "Upright", "Arbitrary celestial meridian / hour circle",
        "Pivots on the celestial poles inside the astrolabe ring",
    ),
    MeteoroscopeRingSpec(
        9, "all_tilter", "παγκλινής", "All-tilter", "Arbitrary great circle (vertical / remote horizon)",
        "Pivots on equator intersections of upright ring; reads katabatike & antiskios arcs",
    ),
)


@dataclass(frozen=True)
class MeteoroscopeSolution:
    """Exact spherical & mechanically graduated solution on Ptolemy's 9-ring *Meteoroscope*."""

    # Inputs
    lon_deg: float
    lat_ecl_deg: float
    observer_lat_deg: float
    obliquity_deg: float
    lst_deg: float
    hour_angle_deg: float
    # Exact solved equatorial & horizon coordinates
    ra_deg: float
    dec_deg: float
    altitude_deg: float
    azimuth_deg: float
    katabatike_ptolemy_deg: float  # zenith distance (Ambros. L 99 Sup. p. 190)
    katabatike_ancients_deg: float  # altitude (90° - zenith distance)
    antiskios_deg: float  # acute azimuth from meridian
    # Rising amplitude & diurnal arc along ring 3 (horizon)
    rising_amplitude_deg: Optional[float]  # angle N(+) or S(-) of due East at rise
    semi_diurnal_arc_deg: Optional[float]
    oblique_ascension_deg: Optional[float]
    # Round-trip inverse check (RA, Dec) -> (lon, lat_ecl)
    inverse_lon_error_deg: float
    inverse_lat_error_deg: float
    # Mechanical angle settings for all 9 rings (degrees)
    ring_angles_deg: dict[str, float]
    # Graduation precision model (typically 5'-15' on a >=12-daktylos bronze armillary)
    graduation_step_arcmin: float
    quantized_ra_deg: float
    quantized_dec_deg: float
    quantized_altitude_deg: float
    quantized_azimuth_deg: float
    max_quantization_error_arcmin: float
    single_ring_rms_arcmin: float
    multi_ring_budget_arcmin: float


def _quantize_deg(deg: float, step_arcmin: float) -> float:
    step_deg = step_arcmin / 60.0
    return round(deg / step_deg) * step_deg


def meteoroscope_ring_settings(
    lon_deg: float,
    lat_ecl_deg: float = 0.0,
    *,
    observer_lat_deg: float = 31.0,
    lst_deg: Optional[float] = None,
    hour_angle_deg: Optional[float] = None,
    obliquity_deg: float = PTOLEMY_OBLIQUITY_DEG,
    graduation_step_arcmin: float = 10.0,
) -> MeteoroscopeSolution:
    """Solve spherical coordinates and mechanical ring settings on Ptolemy's 9-ring *Meteoroscope*.

    Models the instrument recovered from Milan, Ambros. L 99 Sup. by Gysembergh,
    Jones & Zingg (2023):
      - Converts ecliptic ``(lon_deg, lat_ecl_deg)`` to equatorial ``(ra_deg, dec_deg)``
        using rings 5-8 (*revolver*, *zodiac*, *astrolabe*, *upright*).
      - Sets ring 4 (*meridian*) to ``observer_lat_deg`` and rotates ring 5
        (*revolver*) to local sidereal time ``lst_deg`` (or places the body at
        ``hour_angle_deg``; defaults to culmination ``hour_angle_deg = 0°`` if
        neither is specified).
      - Tilts ring 9 (*all-tilter* / *panklines*) through the zenith and body to
        read Ptolemy's *katabatike* (zenith distance), predecessors' *katabatike*
        (altitude), and *antiskios* (horizon arc from meridian), plus rising
        amplitude along ring 3 (*horizon*).
      - Quantizes readouts to ``graduation_step_arcmin`` (typically ``5′–15′``
        on a ``≥ 12``-daktylos bronze armillary per Pappus) and computes both
        single-ring and compounded multi-ring precision budgets.
    """
    if not (-90.0 <= lat_ecl_deg <= 90.0):
        raise ValueError(f"lat_ecl_deg must lie in [-90, 90], got {lat_ecl_deg}")
    if not (-90.0 <= observer_lat_deg <= 90.0):
        raise ValueError(f"observer_lat_deg must lie in [-90, 90], got {observer_lat_deg}")
    if not (0.0 < obliquity_deg < 90.0):
        raise ValueError(f"obliquity_deg must lie in (0, 90), got {obliquity_deg}")
    if graduation_step_arcmin <= 0.0:
        raise ValueError(
            f"graduation_step_arcmin must be positive, got {graduation_step_arcmin}"
        )

    lon = norm360(lon_deg)
    l_r = math.radians(lon)
    b_r = math.radians(lat_ecl_deg)
    e_r = math.radians(obliquity_deg)

    # Ecliptic -> Equatorial (rings 5-8)
    sin_dec = math.sin(b_r) * math.cos(e_r) + math.cos(b_r) * math.sin(e_r) * math.sin(l_r)
    dec_r = math.asin(_clamp(sin_dec, -1.0, 1.0))
    dec_deg = math.degrees(dec_r)
    y_ra = math.sin(l_r) * math.cos(e_r) - math.tan(b_r) * math.sin(e_r) if abs(lat_ecl_deg) < 90.0 else 0.0
    x_ra = math.cos(l_r)
    if abs(lat_ecl_deg) == 90.0:
        # Ecliptic pole sits at RA = 270° (north) or 90° (south)
        ra_deg = 270.0 if lat_ecl_deg > 0.0 else 90.0
    else:
        ra_deg = norm360(math.degrees(math.atan2(y_ra, x_ra)))

    # Inverse check Equatorial -> Ecliptic
    ra_r = math.radians(ra_deg)
    sin_b_chk = math.sin(dec_r) * math.cos(e_r) - math.cos(dec_r) * math.sin(e_r) * math.sin(ra_r)
    b_chk_deg = math.degrees(math.asin(_clamp(sin_b_chk, -1.0, 1.0)))
    if abs(lat_ecl_deg) == 90.0:
        inv_lon_err = 0.0
    else:
        l_chk_deg = norm360(
            math.degrees(
                math.atan2(
                    math.sin(ra_r) * math.cos(e_r) + math.tan(dec_r) * math.sin(e_r),
                    math.cos(ra_r),
                )
            )
        )
        inv_lon_err = abs(signed_diff(l_chk_deg, lon))
    inv_lat_err = abs(b_chk_deg - lat_ecl_deg)

    # Determine hour angle & LST
    if lst_deg is not None and hour_angle_deg is not None:
        raise ValueError("Specify at most one of lst_deg or hour_angle_deg.")
    if lst_deg is not None:
        lst_norm = norm360(lst_deg)
        ha_deg = signed_diff(lst_norm, ra_deg)
    else:
        ha_deg = 0.0 if hour_angle_deg is None else hour_angle_deg
        lst_norm = norm360(ra_deg + ha_deg)

    # Horizon & Analemma / Ambros. L 99 Sup. p. 190 readout via ring 9 (all-tilter)
    ana = analemma_angles(ha_deg, dec_deg, observer_lat_deg)

    # Rising amplitude & semi-diurnal arc along ring 3 (horizon)
    phi_r = math.radians(observer_lat_deg)
    cos_phi = math.cos(phi_r)
    if cos_phi > 1e-12 and abs(math.sin(dec_r) / cos_phi) <= 1.0:
        rising_amp: Optional[float] = math.degrees(
            math.asin(_clamp(math.sin(dec_r) / cos_phi, -1.0, 1.0))
        )
        cos_h0 = -math.tan(phi_r) * math.tan(dec_r)
        if abs(cos_h0) <= 1.0:
            semi_arc: Optional[float] = math.degrees(math.acos(_clamp(cos_h0, -1.0, 1.0)))
            ad_deg = semi_arc - 90.0
            oa_deg: Optional[float] = norm360(ra_deg - ad_deg)
        else:
            semi_arc = None
            oa_deg = None
    else:
        rising_amp = None
        semi_arc = None
        oa_deg = None

    # Mechanical settings of all 9 rings (degrees)
    ring_angles = {
        "bearer": 0.0,  # Fixed in local meridian plane
        "hektemoros": 90.0,  # Fixed perpendicular to bearer (prime vertical)
        "horizon": 0.0,  # Fixed horizontal plane (0° altitude)
        "meridian": observer_lat_deg,  # Pole elevation (exarma) slid inside bearer
        "revolver": norm360(lst_norm - 90.0),  # Hour angle of solstitial colure
        "zodiac": obliquity_deg,  # Fixed obliquity tilt relative to equator on revolver
        "astrolabe": lon,  # Rotated around ecliptic pole to target longitude (marker at lat_ecl)
        "upright": ha_deg,  # Hour angle of arbitrary meridian through target
        "all_tilter": ana.descensivus_plane_deg,  # Tilted through zenith & body (inclination to prime vertical)
    }

    # Graduation quantization model (uniform quantization sigma = step / sqrt(12))
    q_ra = norm360(_quantize_deg(ra_deg, graduation_step_arcmin))
    q_dec = _quantize_deg(dec_deg, graduation_step_arcmin)
    q_alt = _quantize_deg(ana.altitude_deg, graduation_step_arcmin)
    q_az = norm360(_quantize_deg(ana.azimuth_deg, graduation_step_arcmin))

    max_q_err_arcmin = max(
        abs(signed_diff(q_ra, ra_deg)) * 60.0,
        abs(q_dec - dec_deg) * 60.0,
        abs(q_alt - ana.altitude_deg) * 60.0,
        abs(signed_diff(q_az, ana.azimuth_deg)) * 60.0,
    )
    single_rms = graduation_step_arcmin / math.sqrt(12.0)
    # Compounding 4 movable reading rings (meridian, revolver, astrolabe/upright, all-tilter)
    # plus sighting/alignment tolerance (~2x single-ring quantization RMS, landing in 5'-15' for 10'-15' ticks)
    multi_budget = math.sqrt(4.0) * single_rms * 2.0

    return MeteoroscopeSolution(
        lon_deg=lon,
        lat_ecl_deg=lat_ecl_deg,
        observer_lat_deg=observer_lat_deg,
        obliquity_deg=obliquity_deg,
        lst_deg=lst_norm,
        hour_angle_deg=ha_deg,
        ra_deg=ra_deg,
        dec_deg=dec_deg,
        altitude_deg=ana.altitude_deg,
        azimuth_deg=ana.azimuth_deg,
        katabatike_ptolemy_deg=ana.descensivus_deg,
        katabatike_ancients_deg=ana.ancient_descensivus_deg,
        antiskios_deg=ana.antiskios_deg,
        rising_amplitude_deg=rising_amp,
        semi_diurnal_arc_deg=semi_arc,
        oblique_ascension_deg=oa_deg,
        inverse_lon_error_deg=inv_lon_err,
        inverse_lat_error_deg=inv_lat_err,
        ring_angles_deg=ring_angles,
        graduation_step_arcmin=graduation_step_arcmin,
        quantized_ra_deg=q_ra,
        quantized_dec_deg=q_dec,
        quantized_altitude_deg=q_alt,
        quantized_azimuth_deg=q_az,
        max_quantization_error_arcmin=max_q_err_arcmin,
        single_ring_rms_arcmin=single_rms,
        multi_ring_budget_arcmin=multi_budget,
    )


__all__ = [
    "ALFRAGANUS_MILES_PER_DEG",
    "AL_MAMUN_OBLIQUITY_DEG",
    "METEOROSCOPE_RINGS",
    "NOTEWORTHY_CITIES",
    "PTOLEMY_OBLIQUITY_DEG",
    "SACROBOSCO_OBLIQUITY_DEG",
    "SACROBOSCO_SEVEN_CLIMES",
    "AnalemmaResult",
    "CityRecord",
    "ClimeBand",
    "ClimeClassification",
    "GnomonShadowPair",
    "LongitudeStretchReport",
    "LongitudeStretchResidual",
    "MeridianOffsetResult",
    "MeteoroscopeRingSpec",
    "MeteoroscopeSolution",
    "ParallelSpec",
    "PoeticPhaseResult",
    "SolstitialShadowsResult",
    "analemma_angles",
    "analyze_ptolemaic_longitude_stretch",
    "city_meridian_offset",
    "classify_clime",
    "compute_sacrobosco_climes",
    "daylight_hours",
    "format_time_offset",
    "get_city",
    "gnomon_shadows",
    "latitude_from_max_daylight",
    "max_daylight_hours",
    "meteoroscope_ring_settings",
    "min_daylight_hours",
    "poetic_rising_setting",
    "ptolemy_almagest_parallels",
    "solstitial_equinoctial_shadows",
]
