"""Classical zodiacal bounds (horia/terms), domiciles, exaltations, triplicities, and whole-sign houses.

Pure-Python historical tables strictly following public-domain primary texts and critical editions:
  - Egyptian bounds (Dorotheus, Vettius Valens, Firmicus Maternus, Paulus Alexandrinus,
    Antigonus of Nicaea, Abu Ma'shar; Tetrabiblos I.20 Vat. gr. 1453; totals 57/79/66/82/76 = 360°)
  - Ptolemaic bounds (Ptolemy, Tetrabiblos I.21, Boll-Boer 1940 / Hubner 1998 Teubner critical text;
    totals 57/79/66/82/76 = 360°; differs in 6 signs from Robbins 1940 Loeb / Proclus Paraphrase
    and in Gemini from Renaissance / Lilly 1647 printings)
  - Chaldean bounds (Ptolemy, Tetrabiblos I.21: 8-7-6-5-4 descending by triplicity; diurnal table
    gives Saturn 78 / Mercury 66, nocturnal table swaps Saturn and Mercury giving Mercury 78 / Saturn 66)
  - Classical domiciles, exaltation degrees, Dorothean vs. Ptolemaic (Tetrabiblos I.18) vs.
    Renaissance/Lilly triplicity lords, whole-sign houses, and diurnal/nocturnal sect
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from .core import SIGNS, norm360


def _safe_norm360(lon_deg: float) -> float:
    """Normalize finite ecliptic longitude strictly onto [0.0, 360.0)."""
    if not math.isfinite(lon_deg):
        raise ValueError(f"Longitude must be finite, got {lon_deg!r}")
    lon = norm360(lon_deg)
    # Guard IEEE-754 edge case where (-1e-17) % 360.0 evaluates to 360.0
    return 0.0 if lon >= 360.0 else lon


def _safe_sign_index(lon_deg: float) -> int:
    """Return 0-based sign index in 0..11, immune to (-1e-17) % 360.0 == 360.0."""
    return int(_safe_norm360(lon_deg) // 30.0) % 12


class BoundSystem(str, Enum):
    EGYPTIAN = "egyptian"
    PTOLEMAIC = "ptolemaic"
    CHALDEAN = "chaldean"


# Each sign maps to 5 tuples of (end_degree_in_sign, ruler) summing cleanly to 30°.
EGYPTIAN_BOUNDS: tuple[tuple[tuple[int, str], ...], ...] = (
    ((6, "Jupiter"), (12, "Venus"), (20, "Mercury"), (25, "Mars"), (30, "Saturn")),       # Aries
    ((8, "Venus"), (14, "Mercury"), (22, "Jupiter"), (27, "Saturn"), (30, "Mars")),       # Taurus
    ((6, "Mercury"), (12, "Jupiter"), (17, "Venus"), (24, "Mars"), (30, "Saturn")),       # Gemini
    ((7, "Mars"), (13, "Venus"), (19, "Mercury"), (26, "Jupiter"), (30, "Saturn")),       # Cancer
    ((6, "Jupiter"), (11, "Venus"), (18, "Saturn"), (24, "Mercury"), (30, "Mars")),       # Leo
    ((7, "Mercury"), (17, "Venus"), (21, "Jupiter"), (28, "Mars"), (30, "Saturn")),       # Virgo
    ((6, "Saturn"), (14, "Mercury"), (21, "Jupiter"), (28, "Venus"), (30, "Mars")),       # Libra
    ((7, "Mars"), (11, "Venus"), (19, "Mercury"), (24, "Jupiter"), (30, "Saturn")),       # Scorpio
    ((12, "Jupiter"), (17, "Venus"), (21, "Mercury"), (26, "Saturn"), (30, "Mars")),      # Sagittarius
    ((7, "Mercury"), (14, "Jupiter"), (22, "Venus"), (26, "Saturn"), (30, "Mars")),       # Capricorn
    ((7, "Mercury"), (13, "Venus"), (20, "Jupiter"), (25, "Mars"), (30, "Saturn")),       # Aquarius
    ((12, "Venus"), (16, "Jupiter"), (19, "Mercury"), (28, "Mars"), (30, "Saturn")),      # Pisces
)

# Ptolemy Tetrabiblos I.21 — Boll-Boer (1940) / Hubner (1998) Teubner critical text.
# Preserves Ptolemy's own I.21 ordering rules (e.g. Saturn first in Leo) and the ancient
# summation postscript (Saturn 57, Jupiter 79, Mars 66, Venus 82, Mercury 76 = 360°).
# Note: Robbins (1940 Loeb, following Cod. Vat. gr. 1453 Proclus Paraphrase) diverges in 6 signs
# (Taurus Sat 2/Mar 6; Leo Jup first; Libra Mer/Jup swapped; Scorpio Ven/Jup swapped;
# Capricorn Sat/Mar swapped; Pisces Mar 5/Sat 5). Renaissance printings (Cardano 1554/1578;
# Lilly 1647) also diverge in Gemini and contain typographical sum discrepancies in Cardano.
PTOLEMAIC_BOUNDS: tuple[tuple[tuple[int, str], ...], ...] = (
    ((6, "Jupiter"), (14, "Venus"), (21, "Mercury"), (26, "Mars"), (30, "Saturn")),       # Aries
    ((8, "Venus"), (15, "Mercury"), (22, "Jupiter"), (26, "Saturn"), (30, "Mars")),       # Taurus
    ((7, "Mercury"), (13, "Jupiter"), (20, "Venus"), (26, "Mars"), (30, "Saturn")),       # Gemini
    ((6, "Mars"), (13, "Jupiter"), (20, "Mercury"), (27, "Venus"), (30, "Saturn")),       # Cancer
    ((6, "Saturn"), (13, "Mercury"), (19, "Venus"), (25, "Jupiter"), (30, "Mars")),       # Leo
    ((7, "Mercury"), (13, "Venus"), (18, "Jupiter"), (24, "Saturn"), (30, "Mars")),       # Virgo
    ((6, "Saturn"), (11, "Venus"), (19, "Jupiter"), (24, "Mercury"), (30, "Mars")),       # Libra
    ((6, "Mars"), (14, "Jupiter"), (21, "Venus"), (27, "Mercury"), (30, "Saturn")),       # Scorpio
    ((8, "Jupiter"), (14, "Venus"), (19, "Mercury"), (25, "Saturn"), (30, "Mars")),       # Sagittarius
    ((6, "Venus"), (12, "Mercury"), (19, "Jupiter"), (25, "Mars"), (30, "Saturn")),       # Capricorn
    ((6, "Saturn"), (12, "Mercury"), (20, "Venus"), (25, "Jupiter"), (30, "Mars")),       # Aquarius
    ((8, "Venus"), (14, "Jupiter"), (20, "Mercury"), (26, "Mars"), (30, "Saturn")),       # Pisces
)

# Chaldean bounds — Diurnal (Tetrabiblos I.21: 8-7-6-5-4 descending; Saturn precedes Mercury)
# Totals: Saturn 78, Venus 75, Jupiter 72, Mars 69, Mercury 66 = 360°.
CHALDEAN_BOUNDS: tuple[tuple[tuple[int, str], ...], ...] = (
    ((8, "Jupiter"), (15, "Venus"), (21, "Saturn"), (26, "Mercury"), (30, "Mars")),       # Aries (Fire)
    ((8, "Venus"), (15, "Saturn"), (21, "Mercury"), (26, "Mars"), (30, "Jupiter")),       # Taurus (Earth)
    ((8, "Saturn"), (15, "Mercury"), (21, "Mars"), (26, "Jupiter"), (30, "Venus")),       # Gemini (Air)
    ((8, "Mars"), (15, "Jupiter"), (21, "Venus"), (26, "Saturn"), (30, "Mercury")),       # Cancer (Water)
    ((8, "Jupiter"), (15, "Venus"), (21, "Saturn"), (26, "Mercury"), (30, "Mars")),       # Leo (Fire)
    ((8, "Venus"), (15, "Saturn"), (21, "Mercury"), (26, "Mars"), (30, "Jupiter")),       # Virgo (Earth)
    ((8, "Saturn"), (15, "Mercury"), (21, "Mars"), (26, "Jupiter"), (30, "Venus")),       # Libra (Air)
    ((8, "Mars"), (15, "Jupiter"), (21, "Venus"), (26, "Saturn"), (30, "Mercury")),       # Scorpio (Water)
    ((8, "Jupiter"), (15, "Venus"), (21, "Saturn"), (26, "Mercury"), (30, "Mars")),       # Sagittarius (Fire)
    ((8, "Venus"), (15, "Saturn"), (21, "Mercury"), (26, "Mars"), (30, "Jupiter")),       # Capricorn (Earth)
    ((8, "Saturn"), (15, "Mercury"), (21, "Mars"), (26, "Jupiter"), (30, "Venus")),       # Aquarius (Air)
    ((8, "Mars"), (15, "Jupiter"), (21, "Venus"), (26, "Saturn"), (30, "Mercury")),       # Pisces (Water)
)

# Chaldean bounds — Nocturnal (Tetrabiblos I.21: Mercury precedes Saturn by night)
# Totals: Mercury 78, Venus 75, Jupiter 72, Mars 69, Saturn 66 = 360°.
CHALDEAN_BOUNDS_NIGHT: tuple[tuple[tuple[int, str], ...], ...] = (
    ((8, "Jupiter"), (15, "Venus"), (21, "Mercury"), (26, "Saturn"), (30, "Mars")),       # Aries (Fire)
    ((8, "Venus"), (15, "Mercury"), (21, "Saturn"), (26, "Mars"), (30, "Jupiter")),       # Taurus (Earth)
    ((8, "Mercury"), (15, "Saturn"), (21, "Mars"), (26, "Jupiter"), (30, "Venus")),       # Gemini (Air)
    ((8, "Mars"), (15, "Jupiter"), (21, "Venus"), (26, "Mercury"), (30, "Saturn")),       # Cancer (Water)
    ((8, "Jupiter"), (15, "Venus"), (21, "Mercury"), (26, "Saturn"), (30, "Mars")),       # Leo (Fire)
    ((8, "Venus"), (15, "Mercury"), (21, "Saturn"), (26, "Mars"), (30, "Jupiter")),       # Virgo (Earth)
    ((8, "Mercury"), (15, "Saturn"), (21, "Mars"), (26, "Jupiter"), (30, "Venus")),       # Libra (Air)
    ((8, "Mars"), (15, "Jupiter"), (21, "Venus"), (26, "Mercury"), (30, "Saturn")),       # Scorpio (Water)
    ((8, "Jupiter"), (15, "Venus"), (21, "Mercury"), (26, "Saturn"), (30, "Mars")),       # Sagittarius (Fire)
    ((8, "Venus"), (15, "Mercury"), (21, "Saturn"), (26, "Mars"), (30, "Jupiter")),       # Capricorn (Earth)
    ((8, "Mercury"), (15, "Saturn"), (21, "Mars"), (26, "Jupiter"), (30, "Venus")),       # Aquarius (Air)
    ((8, "Mars"), (15, "Jupiter"), (21, "Venus"), (26, "Mercury"), (30, "Saturn")),       # Pisces (Water)
)

BOUND_TABLES: dict[BoundSystem, tuple[tuple[tuple[int, str], ...], ...]] = {
    BoundSystem.EGYPTIAN: EGYPTIAN_BOUNDS,
    BoundSystem.PTOLEMAIC: PTOLEMAIC_BOUNDS,
    BoundSystem.CHALDEAN: CHALDEAN_BOUNDS,
}

DOMICILE_LORDS: tuple[str, ...] = (
    "Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
    "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter",
)

# Classical exaltation sign index -> (planet, exact degree in sign)
EXALTATION_BY_SIGN: dict[int, tuple[str, int]] = {
    0: ("Sun", 19),
    1: ("Moon", 3),
    3: ("Jupiter", 15),
    5: ("Mercury", 15),
    6: ("Saturn", 21),
    9: ("Mars", 28),
    11: ("Venus", 27),
}

# Dorothean triplicity lords: element -> (day, night, participating)
DOROTHEAN_TRIPLICITY: dict[str, tuple[str, str, str]] = {
    "Fire": ("Sun", "Jupiter", "Saturn"),
    "Earth": ("Venus", "Moon", "Mars"),
    "Air": ("Saturn", "Mercury", "Jupiter"),
    "Water": ("Venus", "Mars", "Moon"),
}

# Ptolemaic triplicity primary lords (Tetrabiblos I.18): element -> (day, night)
# Note: in Tetrabiblos I.18, Water is governed primarily by Mars both day and night,
# with Venus (day) and Moon (night) as co-rulers (synoikodespotousi). Later Renaissance
# simplifications (e.g. Lilly 1647, p. 104) retain Mars alone for Water.
PTOLEMAIC_TRIPLICITY: dict[str, tuple[str, str]] = {
    "Fire": ("Sun", "Jupiter"),
    "Earth": ("Venus", "Moon"),
    "Air": ("Saturn", "Mercury"),
    "Water": ("Mars", "Mars"),
}
PTOLEMAIC_WATER_CORULERS: tuple[str, str] = ("Venus", "Moon")  # (day co-ruler, night co-ruler)

SIGN_ELEMENT: tuple[str, ...] = (
    "Fire", "Earth", "Air", "Water",
    "Fire", "Earth", "Air", "Water",
    "Fire", "Earth", "Air", "Water",
)


@dataclass(frozen=True)
class BoundSpan:
    system: BoundSystem
    sign_index: int
    sign_name: str
    start_in_sign: int
    end_in_sign: int
    start_lon: float
    end_lon: float
    lord: str


def bound_at(
    lon_deg: float,
    system: BoundSystem | str = BoundSystem.EGYPTIAN,
    is_day: bool = True,
) -> BoundSpan:
    """Return the zodiacal bound (horion/term) containing continuous cardinal lon_deg.

    Bound intervals are half-open [start_in_sign, end_in_sign) in cardinal ecliptic longitude
    (0.0°..29.999...°). When auditing Greek texts that state an ordinal degree N (1..30,
    meaning the arc [N-1, N), e.g. Antigonus L 40 Mercury in the 6th degree of Aries = [5°, 6°)
    in Jupiter's bound 0°–6°), pass an interior point of [N-1, N) such as N - 0.5.

    For BoundSystem.CHALDEAN, is_day selects the diurnal (Saturn before Mercury, default) vs.
    nocturnal (Mercury before Saturn) table per Ptolemy Tetrabiblos I.21.
    """
    sys_enum = BoundSystem(system.lower()) if isinstance(system, str) else system
    lon = _safe_norm360(lon_deg)
    s_idx = int(lon // 30.0) % 12
    in_sign = lon - 30.0 * s_idx
    table = CHALDEAN_BOUNDS_NIGHT if (sys_enum == BoundSystem.CHALDEAN and not is_day) else BOUND_TABLES[sys_enum]
    prev = 0
    for end_deg, ruler in table[s_idx]:
        if in_sign < end_deg or end_deg == 30:
            return BoundSpan(
                system=sys_enum,
                sign_index=s_idx,
                sign_name=SIGNS[s_idx],
                start_in_sign=prev,
                end_in_sign=end_deg,
                start_lon=30.0 * s_idx + prev,
                end_lon=30.0 * s_idx + end_deg,
                lord=ruler,
            )
        prev = end_deg
    raise RuntimeError("Unreachable bound lookup state")


def domicile_lord(lon_deg: float) -> str:
    return DOMICILE_LORDS[_safe_sign_index(lon_deg)]


def whole_sign_house(lon_deg: float, asc_deg: float) -> int:
    """Return the 1-based Hellenistic whole-sign place (1..12) of lon_deg from asc_deg."""
    return ((_safe_sign_index(lon_deg) - _safe_sign_index(asc_deg)) % 12) + 1


def is_day_chart(sun_deg: float, asc_deg: float) -> bool:
    """Return True if Sun lies in the diurnal hemisphere above the ecliptic horizon [ASC, DSC).

    Uses ecliptic longitude arc norm360(ASC - Sun) in [0°, 180°) -> diurnal (houses 7–12),
    [180°, 360°) -> nocturnal (houses 1–6). Near ASC/DSC (±6°), callers auditing historical
    charts with rounded longitudes should flag horizon ambiguity.
    """
    arc_above = _safe_norm360(_safe_norm360(asc_deg) - _safe_norm360(sun_deg))
    return arc_above < 180.0


def triplicity_lords(lon_deg: float, is_day: bool, system: str = "dorothean") -> tuple[str, ...]:
    """Return triplicity lords ordered by active sect for lon_deg.

    Supported systems:
      - 'dorothean': 3-tuple (sect_lord, contrary_sect_lord, participating_lord).
      - 'ptolemaic': exact Tetrabiblos I.18 — Fire/Earth/Air give (sect_lord, partner);
        Water gives ('Mars', 'Venus') by day and ('Mars', 'Moon') by night.
      - 'lilly' / 'ptolemaic_renaissance': Renaissance 2-lord simplification where Water
        is governed by ('Mars',) alone both day and night.
    """
    elem = SIGN_ELEMENT[_safe_sign_index(lon_deg)]
    sys_key = system.lower()
    if sys_key == "dorothean":
        d, n, p = DOROTHEAN_TRIPLICITY[elem]
        return (d, n, p) if is_day else (n, d, p)
    if sys_key == "ptolemaic":
        if elem == "Water":
            co_day, co_night = PTOLEMAIC_WATER_CORULERS
            return ("Mars", co_day) if is_day else ("Mars", co_night)
        d, n = PTOLEMAIC_TRIPLICITY[elem]
        return (d, n) if is_day else (n, d)
    if sys_key in ("lilly", "ptolemaic_renaissance"):
        if elem == "Water":
            return ("Mars",)
        d, n = PTOLEMAIC_TRIPLICITY[elem]
        return (d, n) if is_day else (n, d)
    raise ValueError(f"Unknown triplicity system: {system!r} (expected 'dorothean', 'ptolemaic', or 'lilly')")
