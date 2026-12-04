"""Spherical primary directions, circumambulation through the bounds, and rapt parallels.

Pure analytical spherical astronomy on the diurnal sphere (standard library plus
``sidera.core`` and ``sidera.bounds``; the optional true-solar time keys import
``sidera.ephem`` lazily).  Every arc is an angle of diurnal rotation (degrees of
the equator passing the meridian), so all three classical pole systems share one
frame:

* ``PoleSystem.CARDINAL`` -- ascensional times: right ascension on the meridian,
  oblique ascension on the eastern horizon, oblique descension on the western
  horizon.  For a significator that is not an angle the arc is taken entirely by
  oblique ascension (the uniform rising-time *aphesis* of Valens and Paulus).
* ``PoleSystem.SEMI_ARC`` -- Ptolemy's proportional semi-arc method as worked out
  by Placidus (*Physiomathematica*, Milan 1675): a body keeps its proportional
  place in its own diurnal or nocturnal semi-arc.
* ``PoleSystem.REGIOMONTANUS`` -- circles of position through the north and south
  points of the horizon (*Tabulae Directionum*, Problems XX and XXVI-XXVIII).

Direction motion:

* ``DIRECT`` -- the promissor is carried by the diurnal motion to the natal
  mundane locus of the significator.
* ``CONVERSE_TRUE`` -- the significator is carried by the same forward diurnal
  motion to the natal mundane locus of the promissor; arithmetically
  ``arc_converse(S -> P) == arc_direct(P -> S)``.
* ``CONVERSE_PRENATAL`` -- the naive negated arc ``360 - arc_direct(S -> P)``,
  exposed only for diagnostic comparison with historical tables.

Angles (ASC, MC, DSC, IC) used as significators are represented by the equator
point under them (right ascension RAMC + 90, 0, 270, 180 degrees, declination 0),
which reproduces the cardinal formulas exactly in all three systems and gives the
classical converse of an angle (e.g. Morin 1661, Book XXII, the Ascendant of
Louis XIV carried to the circle of position of the corrected lunar square).

Frame invariant: diurnal rotation is about the polar axis, anchored to the
tropical equinox.  Body longitudes are given in the chart's native zodiac; every
equatorial conversion uses ``norm360(lon + ctx.ayanamsa_deg)``, while the bound
tables operate on the native longitude.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, replace
from enum import Enum
from typing import Callable, Iterable, Optional, Sequence, Union

from .bounds import BoundSystem, bound_at
from .core import asc_from_ramc, format_dms, format_lon, mc_from_ramc, norm360, signed_diff

__all__ = [
    # constants
    "OMEGA_EARTH_DEG_PER_MIN",
    "TROPICAL_YEAR_DAYS",
    "JULIAN_YEAR_DAYS",
    "NAIBOD_DEG_PER_YEAR",
    "CARDANO_DEG_PER_YEAR",
    "ANGLE_NAMES",
    "PTOLEMAIC_ASPECTS",
    # enums
    "PoleSystem",
    "DirectionMotion",
    "RayLatMode",
    "OppositionLatMode",
    "TimeKey",
    "CircumpolarError",
    # dataclasses
    "ChartContext",
    "BodyPosition",
    "PromissorSpec",
    "DirectionSpec",
    "DirectionHit",
    "RaptParallelHit",
    "UncertaintyBand",
    "BoundEra",
    "PDBenchmark",
    "BenchmarkResult",
    # spherical kernels
    "ecliptic_to_equatorial",
    "equatorial_to_ecliptic",
    "ascensional_difference",
    "semi_arcs",
    "oblique_ascension_eq",
    "oblique_descension_eq",
    "angle",
    "equatorial_of",
    "mundane_phase",
    "dtheta_to_phase",
    "regio_position",
    "regio_pole",
    "aspect_point",
    "aspect_name",
    "zodiacal_parallel_longitudes",
    "parallel_points",
    # arcs
    "direction_arc",
    "mundane_aspect_arc",
    "mundane_parallel_arc",
    "rapt_parallel_hits",
    "direct_pair",
    "compare_direction_methods",
    "directed_longitude",
    "ecliptic_from_oa",
    "regiomontanus_inverse",
    "birth_time_sensitivity",
    "scan_directions",
    "distribute_through_bounds",
    # time keys and calendar
    "arc_to_days",
    "arc_to_years",
    "years_to_arc",
    "days_to_arc",
    "arc_to_jd",
    "julian_day",
    "calendar_from_jd",
    "solar_ra_rate",
    # benchmarks
    "PD_BENCHMARKS",
    "PD_OPEN_DISCREPANCIES",
    "CROMWELL_SPECULUM",
    "cromwell_ctx",
    "regio_1559_ctx",
    "louis_xiv_ctx",
    "balbillus_l71_ctx",
    "run_pd_benchmarks",
]

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

#: Earth's sidereal rotation rate in degrees of RAMC per minute of clock time.
OMEGA_EARTH_DEG_PER_MIN: float = 360.985647366 / 1440.0
TROPICAL_YEAR_DAYS: float = 365.24219
JULIAN_YEAR_DAYS: float = 365.25
#: Naibod: the Sun's mean motion per tropical year, 0°59'08.33".
NAIBOD_DEG_PER_YEAR: float = 360.0 / TROPICAL_YEAR_DAYS
#: Cardano's key, 0°59'12" per year.
CARDANO_DEG_PER_YEAR: float = 59.0 / 60.0 + 12.0 / 3600.0

ANGLE_NAMES: tuple[str, ...] = ("ASC", "MC", "DSC", "IC")
_ANGLE_OFFSETS: dict[str, float] = {"ASC": 90.0, "MC": 0.0, "DSC": 270.0, "IC": 180.0}

#: Conjunction and the Ptolemaic aspects, signed (+ sinister / - dexter).
PTOLEMAIC_ASPECTS: tuple[float, ...] = (0.0, 60.0, -60.0, 90.0, -90.0, 120.0, -120.0, 180.0)

_ASPECT_NAMES: dict[int, str] = {
    0: "conjunction",
    30: "semisextile",
    45: "semisquare",
    60: "sextile",
    72: "quintile",
    90: "square",
    120: "trine",
    135: "sesquiquadrate",
    144: "biquintile",
    150: "quincunx",
    180: "opposition",
}


class CircumpolarError(ValueError):
    """Raised when a point never rises or never sets under the requested pole."""


class PoleSystem(str, Enum):
    CARDINAL = "cardinal"
    SEMI_ARC = "semi_arc"
    REGIOMONTANUS = "regiomontanus"


class DirectionMotion(str, Enum):
    DIRECT = "direct"
    CONVERSE_TRUE = "converse_true"
    CONVERSE_PRENATAL = "converse_prenatal"


class RayLatMode(str, Enum):
    ECLIPTIC_ZERO = "ecliptic_zero"
    BODY_LAT_ZERO_RAYS = "body_lat_zero_rays"
    BIANCHINI = "bianchini"
    IN_MUNDO = "in_mundo"


class OppositionLatMode(str, Enum):
    ZERO = "zero"
    NEGATED = "negated"


class TimeKey(str, Enum):
    PTOLEMY_EQUATORIAL = "ptolemy_equatorial"
    PTOLEMY_JULIAN = "ptolemy_julian"
    PTOLEMY_360 = "ptolemy_360"
    NAIBOD = "naibod"
    TRUE_SOLAR_RA = "true_solar_ra"
    TRUE_SOLAR_LON = "true_solar_lon"
    PLACIDUS_SOLAR_RATE = "placidus_solar_rate"
    CARDANO = "cardano"
    CUSTOM = "custom"


def _enum(cls, value):
    return value if isinstance(value, cls) else cls(str(value).lower())


def _finite(name: str, value: float) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ChartContext:
    """Diurnal frame of one nativity.

    ``ramc_deg`` is the right ascension of the midheaven (tropical equinox),
    ``lat_deg`` the geographic latitude (south negative), ``eps_deg`` the obliquity
    used by the source, ``ayanamsa_deg`` the offset added to native longitudes to
    obtain tropical ones (0 for tropical charts).  ``jd_ut`` and the solar fields are
    only needed by the solar time keys.
    """

    ramc_deg: float
    lat_deg: float
    eps_deg: float = 23.4392911
    ayanamsa_deg: float = 0.0
    jd_ut: Optional[float] = None
    sun_lon_deg: Optional[float] = None
    sun_speed_deg_per_day: float = NAIBOD_DEG_PER_YEAR
    label: str = ""

    def __post_init__(self) -> None:
        _finite("ramc_deg", self.ramc_deg)
        _finite("lat_deg", self.lat_deg)
        _finite("eps_deg", self.eps_deg)
        _finite("ayanamsa_deg", self.ayanamsa_deg)
        if not (-89.9 < self.lat_deg < 89.9):
            raise ValueError(f"Latitude must lie strictly inside (-89.9, 89.9), got {self.lat_deg}")
        if not (0.0 < self.eps_deg < 45.0):
            raise ValueError(f"Obliquity must lie in (0, 45), got {self.eps_deg}")

    @property
    def raic_deg(self) -> float:
        return norm360(self.ramc_deg + 180.0)

    @property
    def mc_lon_deg(self) -> float:
        """Ecliptic longitude of the MC in the native zodiac."""
        return norm360(mc_from_ramc(self.ramc_deg, self.eps_deg) - self.ayanamsa_deg)

    @property
    def asc_lon_deg(self) -> float:
        """Ecliptic longitude of the Ascendant in the native zodiac."""
        return norm360(asc_from_ramc(self.ramc_deg, self.lat_deg, self.eps_deg) - self.ayanamsa_deg)

    def angle_lon_deg(self, name: str) -> float:
        key = name.upper()
        if key == "ASC":
            return self.asc_lon_deg
        if key == "DSC":
            return norm360(self.asc_lon_deg + 180.0)
        if key == "MC":
            return self.mc_lon_deg
        if key == "IC":
            return norm360(self.mc_lon_deg + 180.0)
        raise ValueError(f"Unknown angle {name!r}")

    def rotated(self, dtheta_deg: float) -> "ChartContext":
        """Return the same sphere after a forward diurnal rotation of ``dtheta_deg``."""
        return replace(self, ramc_deg=norm360(self.ramc_deg + dtheta_deg))

    @classmethod
    def from_mc(cls, mc_lon_deg: float, lat_deg: float, eps_deg: float = 23.4392911, **kw) -> "ChartContext":
        """Build a context from a (native) MC longitude."""
        aya = kw.get("ayanamsa_deg", 0.0)
        ra, _ = ecliptic_to_equatorial(norm360(mc_lon_deg + aya), 0.0, eps_deg)
        return cls(ramc_deg=ra, lat_deg=lat_deg, eps_deg=eps_deg, **kw)


@dataclass(frozen=True)
class BodyPosition:
    """A body or point.  Longitude/latitude are native-zodiac ecliptic coordinates.

    ``ra_deg``/``dec_deg`` may be supplied to use printed equatorial coordinates
    (e.g. a historical speculum) instead of converting.  ``is_angle`` marks the four
    angles, which act as equator points when they are significators.
    """

    name: str
    lon_deg: float = 0.0
    lat_deg: float = 0.0
    ra_deg: Optional[float] = None
    dec_deg: Optional[float] = None
    is_angle: bool = False

    def __post_init__(self) -> None:
        _finite("lon_deg", self.lon_deg)
        _finite("lat_deg", self.lat_deg)
        if not (-90.0 <= self.lat_deg <= 90.0):
            raise ValueError(f"Latitude must lie in [-90, 90], got {self.lat_deg}")
        if (self.ra_deg is None) != (self.dec_deg is None):
            raise ValueError("ra_deg and dec_deg must be given together")

    @property
    def has_override(self) -> bool:
        return self.ra_deg is not None and self.dec_deg is not None


@dataclass(frozen=True)
class PromissorSpec:
    """A promissor body together with the (signed) aspect whose point is directed."""

    body: BodyPosition
    aspect_deg: float = 0.0

    @property
    def label(self) -> str:
        if abs(self.aspect_deg) < 1e-9:
            return self.body.name
        return f"{aspect_name(self.aspect_deg)} {self.body.name}"


@dataclass(frozen=True)
class DirectionSpec:
    system: PoleSystem = PoleSystem.SEMI_ARC
    motion: DirectionMotion = DirectionMotion.DIRECT
    ray_mode: RayLatMode = RayLatMode.BODY_LAT_ZERO_RAYS
    opposition_mode: OppositionLatMode = OppositionLatMode.ZERO
    aspect_deg: float = 0.0
    key: TimeKey = TimeKey.NAIBOD
    custom_deg_per_year: Optional[float] = None

    def normalized(self) -> "DirectionSpec":
        return replace(
            self,
            system=_enum(PoleSystem, self.system),
            motion=_enum(DirectionMotion, self.motion),
            ray_mode=_enum(RayLatMode, self.ray_mode),
            opposition_mode=_enum(OppositionLatMode, self.opposition_mode),
            key=_enum(TimeKey, self.key),
        )


@dataclass(frozen=True)
class DirectionHit:
    significator: str
    promissor: str
    aspect_deg: float
    system: str
    motion: str
    ray_mode: str
    arc_deg: float
    years: Optional[float]
    key: str
    promissor_lon: Optional[float] = None
    promissor_lat: Optional[float] = None
    note: str = ""

    @property
    def arc_dms(self) -> str:
        return format_dms(self.arc_deg)

    def as_dict(self) -> dict:
        d = asdict(self)
        d["arc_dms"] = self.arc_dms
        return d


@dataclass(frozen=True)
class RaptParallelHit:
    body1: str
    body2: str
    kind: str  # "parallel" (mirror about the meridian) or "contraparallel" (mirror about the horizon)
    axis: str  # "MC", "IC", "ASC" or "DSC"
    arc_deg: float
    psi1_deg: float
    psi2_deg: float

    def as_dict(self) -> dict:
        d = asdict(self)
        d["arc_dms"] = format_dms(self.arc_deg)
        return d


@dataclass(frozen=True)
class UncertaintyBand:
    minutes: float
    dramc_deg: float
    arc_deg: float
    arc_early_deg: float
    arc_late_deg: float
    d_arc_per_min: float
    years: Optional[float]
    years_early: Optional[float]
    years_late: Optional[float]

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class BoundEra:
    lord: str
    sign: str
    start_lon: float
    end_lon: float
    arc_start_deg: float
    arc_end_deg: float
    years_start: Optional[float]
    years_end: Optional[float]
    partners: tuple[tuple[str, float], ...] = ()

    def as_dict(self) -> dict:
        d = asdict(self)
        d["start"] = format_lon(self.start_lon)
        d["end"] = format_lon(self.end_lon)
        return d


# ---------------------------------------------------------------------------
# Spherical kernels
# ---------------------------------------------------------------------------


def ecliptic_to_equatorial(lon_deg: float, lat_deg: float, eps_deg: float) -> tuple[float, float]:
    """(RA, Dec) in degrees of a point with *tropical* longitude ``lon_deg`` and latitude ``lat_deg``.

    Uses ``atan2(z, hypot(x, y))`` for the declination, which keeps full double
    precision near the poles, and returns RA 0 when the point sits on a pole.
    """
    lam = math.radians(norm360(lon_deg))
    bet = math.radians(lat_deg)
    eps = math.radians(eps_deg)
    cb = math.cos(bet)
    x = cb * math.cos(lam)
    y = cb * math.sin(lam) * math.cos(eps) - math.sin(bet) * math.sin(eps)
    z = cb * math.sin(lam) * math.sin(eps) + math.sin(bet) * math.cos(eps)
    rxy = math.hypot(x, y)
    ra = 0.0 if rxy < 1e-15 else norm360(math.degrees(math.atan2(y, x)))
    dec = math.degrees(math.atan2(z, rxy))
    return ra, dec


def equatorial_to_ecliptic(ra_deg: float, dec_deg: float, eps_deg: float) -> tuple[float, float]:
    """Inverse of :func:`ecliptic_to_equatorial`: returns (tropical longitude, latitude)."""
    a = math.radians(norm360(ra_deg))
    d = math.radians(dec_deg)
    eps = math.radians(eps_deg)
    cd = math.cos(d)
    x = cd * math.cos(a)
    y = cd * math.sin(a) * math.cos(eps) + math.sin(d) * math.sin(eps)
    z = -cd * math.sin(a) * math.sin(eps) + math.sin(d) * math.cos(eps)
    rxy = math.hypot(x, y)
    lon = 0.0 if rxy < 1e-15 else norm360(math.degrees(math.atan2(y, x)))
    lat = math.degrees(math.atan2(z, rxy))
    return lon, lat


def ascensional_difference(dec_deg: float, pole_deg: float) -> float:
    """Ascensional difference ``asin(tan(pole) tan(dec))`` in degrees.

    Raises :class:`CircumpolarError` when ``|tan(pole) tan(dec)| >= 1`` (the point
    never crosses the horizon of that pole).
    """
    x = math.tan(math.radians(pole_deg)) * math.tan(math.radians(dec_deg))
    if abs(x) >= 1.0:
        raise CircumpolarError(
            f"Circumpolar: |tan({pole_deg:.4f}) tan({dec_deg:.4f})| = {abs(x):.6f} >= 1"
        )
    return math.degrees(math.asin(x))


def semi_arcs(dec_deg: float, lat_deg: float) -> tuple[float, float]:
    """Diurnal and nocturnal semi-arcs (DSA, NSA).

    Circumpolar points return (180, 0) if they never set and (0, 180) if they never rise.
    """
    x = math.tan(math.radians(lat_deg)) * math.tan(math.radians(dec_deg))
    if x >= 1.0:
        return 180.0, 0.0
    if x <= -1.0:
        return 0.0, 180.0
    ad = math.degrees(math.asin(x))
    return 90.0 + ad, 90.0 - ad


def oblique_ascension_eq(ra_deg: float, dec_deg: float, pole_deg: float) -> float:
    """Oblique ascension under a (signed) pole: ``RA - AD``."""
    return norm360(ra_deg - ascensional_difference(dec_deg, pole_deg))


def oblique_descension_eq(ra_deg: float, dec_deg: float, pole_deg: float) -> float:
    """Oblique descension under a (signed) pole: ``RA + AD``."""
    return norm360(ra_deg + ascensional_difference(dec_deg, pole_deg))


def angle(name: str) -> BodyPosition:
    """The angle ``ASC``, ``MC``, ``DSC`` or ``IC`` as a significator."""
    key = name.upper()
    if key not in _ANGLE_OFFSETS:
        raise ValueError(f"Unknown angle {name!r}; expected one of {ANGLE_NAMES}")
    return BodyPosition(name=key, is_angle=True)


def _body_lon(body: BodyPosition, ctx: ChartContext) -> float:
    return ctx.angle_lon_deg(body.name) if body.is_angle else norm360(body.lon_deg)


def equatorial_of(body: BodyPosition, ctx: ChartContext, use_lat: bool = True) -> tuple[float, float]:
    """(RA, Dec) of a body in the chart frame (angles become equator points)."""
    if body.is_angle:
        return norm360(ctx.ramc_deg + _ANGLE_OFFSETS[body.name.upper()]), 0.0
    if body.has_override:
        return norm360(float(body.ra_deg)), float(body.dec_deg)
    lon_trop = norm360(body.lon_deg + ctx.ayanamsa_deg)
    return ecliptic_to_equatorial(lon_trop, body.lat_deg if use_lat else 0.0, ctx.eps_deg)


def mundane_phase(ra_deg: float, dec_deg: float, ctx: ChartContext, ramc_deg: Optional[float] = None) -> float:
    """Placidian mundane phase psi in [0, 360): MC 0, DSC 90, IC 180, ASC 270.

    psi grows with the diurnal motion, proportionally to the body's own diurnal
    semi-arc above the horizon and nocturnal semi-arc below it.
    """
    ramc = ctx.ramc_deg if ramc_deg is None else ramc_deg
    dsa, nsa = semi_arcs(dec_deg, ctx.lat_deg)
    if dsa <= 0.0 or nsa <= 0.0:
        raise CircumpolarError("Mundane phase undefined for a circumpolar point")
    hu = signed_diff(ramc, ra_deg)  # positive west of the upper meridian
    if abs(hu) <= dsa:
        return norm360(90.0 * hu / dsa)
    hl = signed_diff(ramc + 180.0, ra_deg)  # positive east of the lower meridian
    return norm360(180.0 + 90.0 * hl / nsa)


def dtheta_to_phase(ra_deg: float, dec_deg: float, psi_target_deg: float, ctx: ChartContext) -> float:
    """Forward diurnal rotation in [0, 360) that brings a body to mundane phase ``psi_target_deg``."""
    dsa, nsa = semi_arcs(dec_deg, ctx.lat_deg)
    if dsa <= 0.0 or nsa <= 0.0:
        raise CircumpolarError("Mundane phase undefined for a circumpolar point")
    psi = norm360(psi_target_deg)
    if psi <= 90.0 or psi >= 270.0:
        s = psi if psi <= 90.0 else psi - 360.0
        return norm360(ra_deg + s / 90.0 * dsa - ctx.ramc_deg)
    return norm360(ra_deg + (psi - 180.0) / 90.0 * nsa - ctx.raic_deg)


def regio_position(
    ra_deg: float, dec_deg: float, ctx: ChartContext, ramc_deg: Optional[float] = None
) -> tuple[float, float, float]:
    """Regiomontanus circle of position: (equatorial foot RA, signed pole, foot offset east of MC).

    The tangent-free foot offset is
    ``atan2(cos(phi) cos(dec) sin(dA), cos(phi) cos(dec) cos(dA) + sin(phi) sin(dec))``
    with ``dA = RA - RAMC`` (east positive); the pole is ``atan(tan(phi) sin(offset))``.
    """
    ramc = ctx.ramc_deg if ramc_deg is None else ramc_deg
    da = math.radians(signed_diff(ra_deg, ramc))
    phi = math.radians(ctx.lat_deg)
    d = math.radians(dec_deg)
    y = math.cos(phi) * math.cos(d) * math.sin(da)
    x = math.cos(phi) * math.cos(d) * math.cos(da) + math.sin(phi) * math.sin(d)
    deq = math.degrees(math.atan2(y, x))
    pole = regio_pole(deq, ctx.lat_deg)
    return norm360(ramc + deq), pole, deq


def regio_pole(offset_deg: float, lat_deg: float) -> float:
    """Signed pole of the Regiomontanus circle whose equator foot lies ``offset_deg`` east of the MC."""
    return math.degrees(math.atan(math.tan(math.radians(lat_deg)) * math.sin(math.radians(offset_deg))))


def aspect_name(aspect_deg: float) -> str:
    a = signed_diff(aspect_deg, 0.0)
    mag = int(round(abs(a)))
    base = _ASPECT_NAMES.get(mag, f"{abs(a):g}°")
    if mag in (0, 180):
        return base
    return f"{'sinister' if a > 0 else 'dexter'} {base}"


def aspect_point(
    body: BodyPosition,
    aspect_deg: float,
    ray_mode: RayLatMode = RayLatMode.BODY_LAT_ZERO_RAYS,
    opposition_mode: OppositionLatMode = OppositionLatMode.ZERO,
    ctx: Optional[ChartContext] = None,
) -> BodyPosition:
    """Ecliptic point of a zodiacal aspect ray (``+`` sinister, ``-`` dexter) with its ray latitude.

    * ``ECLIPTIC_ZERO``: latitude 0 for every point.
    * ``BODY_LAT_ZERO_RAYS``: the body's latitude on the conjunction, 0 on all other
      rays; the opposition takes 0 (``OppositionLatMode.ZERO``) or ``-beta``
      (``NEGATED``).
    * ``BIANCHINI``: ``beta * cos(aspect)``.
    """
    mode = _enum(RayLatMode, ray_mode)
    opp = _enum(OppositionLatMode, opposition_mode)
    if mode == RayLatMode.IN_MUNDO:
        raise ValueError("In-mundo aspects are not ecliptic points; use mundane_aspect_arc")
    a = signed_diff(aspect_deg, 0.0)
    if body.is_angle:
        if ctx is None:
            raise ValueError("Aspects of an angle need the chart context")
        base_lon, beta = ctx.angle_lon_deg(body.name), 0.0
    else:
        base_lon, beta = body.lon_deg, body.lat_deg
    is_conj = abs(a) < 1e-9
    if is_conj and body.has_override and not body.is_angle:
        if mode == RayLatMode.ECLIPTIC_ZERO:
            return BodyPosition(name=body.name, lon_deg=norm360(base_lon), lat_deg=0.0)
        return body
    if mode == RayLatMode.ECLIPTIC_ZERO:
        lat = 0.0
    elif mode == RayLatMode.BODY_LAT_ZERO_RAYS:
        if is_conj:
            lat = beta
        elif abs(abs(a) - 180.0) < 1e-9:
            lat = -beta if opp == OppositionLatMode.NEGATED else 0.0
        else:
            lat = 0.0
    else:  # BIANCHINI
        lat = beta * math.cos(math.radians(a))
    name = body.name if is_conj else f"{aspect_name(a)} {body.name}"
    return BodyPosition(name=name, lon_deg=norm360(base_lon + a), lat_deg=lat)


def zodiacal_parallel_longitudes(dec_deg: float, eps_deg: float, contra: bool = False) -> list[float]:
    """Tropical ecliptic longitudes (0, 1 or 2) whose declination equals ``dec`` (or ``-dec`` if contra)."""
    target = -dec_deg if contra else dec_deg
    s = math.sin(math.radians(target)) / math.sin(math.radians(eps_deg))
    if abs(s) > 1.0 + 1e-15:
        return []
    s = max(-1.0, min(1.0, s))
    l1 = norm360(math.degrees(math.asin(s)))
    l2 = norm360(180.0 - math.degrees(math.asin(s)))
    return [l1] if abs(signed_diff(l1, l2)) < 1e-9 else sorted([l1, l2])


def parallel_points(body: BodyPosition, ctx: ChartContext, contra: bool = False) -> list[BodyPosition]:
    """Ecliptic points (latitude 0, native zodiac) in zodiacal parallel/contraparallel of ``body``."""
    _, dec = equatorial_of(body, ctx)
    tag = "contraparallel" if contra else "parallel"
    return [
        BodyPosition(name=f"{tag} {body.name}", lon_deg=norm360(lt - ctx.ayanamsa_deg), lat_deg=0.0)
        for lt in zodiacal_parallel_longitudes(dec, ctx.eps_deg, contra=contra)
    ]


# ---------------------------------------------------------------------------
# Direction arcs
# ---------------------------------------------------------------------------


def _direct_kernel(
    s_eq: tuple[float, float],
    p_eq: tuple[float, float],
    ctx: ChartContext,
    system: PoleSystem,
    s_angle: Optional[str] = None,
) -> float:
    """Forward rotation carrying P to the natal mundane locus of S."""
    s_ra, s_dec = s_eq
    p_ra, p_dec = p_eq
    if system == PoleSystem.CARDINAL:
        if s_angle in ("MC", "IC"):
            return norm360(p_ra - s_ra)
        if s_angle == "ASC":
            return norm360(oblique_ascension_eq(p_ra, p_dec, ctx.lat_deg) - s_ra)
        if s_angle == "DSC":
            return norm360(oblique_descension_eq(p_ra, p_dec, ctx.lat_deg) - s_ra)
        return norm360(
            oblique_ascension_eq(p_ra, p_dec, ctx.lat_deg) - oblique_ascension_eq(s_ra, s_dec, ctx.lat_deg)
        )
    if system == PoleSystem.SEMI_ARC:
        return dtheta_to_phase(p_ra, p_dec, mundane_phase(s_ra, s_dec, ctx), ctx)
    if system == PoleSystem.REGIOMONTANUS:
        foot, pole, _ = regio_position(s_ra, s_dec, ctx)
        return norm360(oblique_ascension_eq(p_ra, p_dec, pole) - foot)
    raise ValueError(f"Unknown pole system {system!r}")


def _sig_eq(sig: BodyPosition, ctx: ChartContext, use_lat: bool) -> tuple[tuple[float, float], Optional[str]]:
    return equatorial_of(sig, ctx, use_lat=use_lat), (sig.name.upper() if sig.is_angle else None)


def _prom_eq(prom: BodyPosition, ctx: ChartContext, use_lat: bool) -> tuple[float, float]:
    if prom.is_angle:  # an angle as promissor is its ecliptic degree
        lon_trop = norm360(ctx.angle_lon_deg(prom.name) + ctx.ayanamsa_deg)
        return ecliptic_to_equatorial(lon_trop, 0.0, ctx.eps_deg)
    return equatorial_of(prom, ctx, use_lat=use_lat)


def direction_arc(
    significator: BodyPosition,
    promissor: BodyPosition,
    ctx: ChartContext,
    system: Union[PoleSystem, str] = PoleSystem.SEMI_ARC,
    motion: Union[DirectionMotion, str] = DirectionMotion.DIRECT,
    sig_use_lat: bool = True,
    prom_use_lat: bool = True,
) -> float:
    """Arc of direction (degrees of diurnal rotation, [0, 360)) between two points."""
    system = _enum(PoleSystem, system)
    motion = _enum(DirectionMotion, motion)
    s_eq, s_angle = _sig_eq(significator, ctx, sig_use_lat)
    p_eq = _prom_eq(promissor, ctx, prom_use_lat)
    if motion == DirectionMotion.DIRECT:
        return _direct_kernel(s_eq, p_eq, ctx, system, s_angle)
    if motion == DirectionMotion.CONVERSE_TRUE:
        return _direct_kernel(p_eq, s_eq, ctx, system, None)
    return norm360(-_direct_kernel(s_eq, p_eq, ctx, system, s_angle))


def mundane_aspect_arc(
    significator: BodyPosition,
    promissor: BodyPosition,
    aspect_deg: float,
    ctx: ChartContext,
    system: Union[PoleSystem, str] = PoleSystem.SEMI_ARC,
    motion: Union[DirectionMotion, str] = DirectionMotion.DIRECT,
) -> float:
    """Arc to an aspect *in mundo* (aspect measured in mundane phase: square = one quadrant).

    Direct: the promissor is carried to phase ``psi_S + aspect``; true converse: the
    significator is carried to phase ``psi_P - aspect``.  Under Regiomontanus the
    aspect is measured on the equator from the significator's circle foot (equal
    30-degree mundane houses), and the target circle takes its own pole.
    CARDINAL is treated as SEMI_ARC here.
    """
    system = _enum(PoleSystem, system)
    motion = _enum(DirectionMotion, motion)
    s_eq, _ = _sig_eq(significator, ctx, True)
    p_eq = _prom_eq(promissor, ctx, True)
    a = signed_diff(aspect_deg, 0.0)

    def kernel(mover: tuple[float, float], fixed: tuple[float, float], asp: float) -> float:
        if system == PoleSystem.REGIOMONTANUS:
            _, _, d_fixed = regio_position(fixed[0], fixed[1], ctx)
            d_t = d_fixed - asp
            pole_t = regio_pole(d_t, ctx.lat_deg)
            return norm360(oblique_ascension_eq(mover[0], mover[1], pole_t) - (ctx.ramc_deg + d_t))
        return dtheta_to_phase(mover[0], mover[1], mundane_phase(fixed[0], fixed[1], ctx) + asp, ctx)

    if motion == DirectionMotion.DIRECT:
        return kernel(p_eq, s_eq, a)
    if motion == DirectionMotion.CONVERSE_TRUE:
        return kernel(s_eq, p_eq, -a)
    return norm360(-kernel(p_eq, s_eq, a))


def mundane_parallel_arc(
    significator: BodyPosition,
    promissor: BodyPosition,
    ctx: ChartContext,
    motion: Union[DirectionMotion, str] = DirectionMotion.DIRECT,
    contra: bool = False,
) -> float:
    """Placidian mundane parallel (mirror about the meridian) or contraparallel (about the horizon).

    Direct: the promissor is carried to phase ``-psi_S`` (``180 - psi_S`` for the
    contraparallel); true converse: the significator is carried to ``-psi_P``.
    """
    motion = _enum(DirectionMotion, motion)
    s_eq, _ = _sig_eq(significator, ctx, True)
    p_eq = _prom_eq(promissor, ctx, True)

    def mirror(psi: float) -> float:
        return norm360((180.0 - psi) if contra else -psi)

    if motion == DirectionMotion.DIRECT:
        return dtheta_to_phase(p_eq[0], p_eq[1], mirror(mundane_phase(*s_eq, ctx)), ctx)
    if motion == DirectionMotion.CONVERSE_TRUE:
        return dtheta_to_phase(s_eq[0], s_eq[1], mirror(mundane_phase(*p_eq, ctx)), ctx)
    return norm360(-dtheta_to_phase(p_eq[0], p_eq[1], mirror(mundane_phase(*s_eq, ctx)), ctx))


def rapt_parallel_hits(
    b1: BodyPosition,
    b2: BodyPosition,
    ctx: ChartContext,
    include_contra: bool = True,
) -> list[RaptParallelHit]:
    """All rapt parallels and contraparallels of two bodies carried together, arcs in [0, 360).

    Both bodies move with the diurnal rotation; their mundane phases are piecewise
    linear in the rotation (slope 90/DSA above the horizon, 90/NSA below).  A rapt
    parallel is ``psi1 + psi2 = 0 (mod 360)`` (equal proportional distance on either
    side of the meridian, about the MC or the IC); a rapt contraparallel is
    ``psi1 + psi2 = 180 (mod 360)`` (either side of the horizon, about the ASC or the
    DSC).  Each linear segment is solved exactly, so every branch is returned,
    including the double branches that appear at high latitude.
    """
    e1 = _prom_eq(b1, ctx, True)
    e2 = _prom_eq(b2, ctx, True)
    arcs = []
    for e in (e1, e2):
        dsa, nsa = semi_arcs(e[1], ctx.lat_deg)
        if dsa <= 0.0 or nsa <= 0.0:
            raise CircumpolarError("Rapt parallels are undefined for a circumpolar body")
        arcs.append((dsa, nsa))
    bps = {0.0, 360.0}
    for e in (e1, e2):
        for psi in (90.0, 270.0):
            t = dtheta_to_phase(e[0], e[1], psi, ctx)
            if 0.0 < t < 360.0:
                bps.add(t)
    pts = sorted(bps)
    targets: list[tuple[str, float]] = [("parallel", 0.0)]
    if include_contra:
        targets.append(("contraparallel", 180.0))
    hits: list[RaptParallelHit] = []
    seen: list[tuple[str, float]] = []
    for t0, t1 in zip(pts[:-1], pts[1:]):
        if t1 - t0 < 1e-12:
            continue
        mid = 0.5 * (t0 + t1)
        slopes = []
        psis = []
        for e, (dsa, nsa) in zip((e1, e2), arcs):
            psi = mundane_phase(e[0], e[1], ctx, ctx.ramc_deg + mid)
            upper = psi <= 90.0 or psi >= 270.0
            slopes.append(90.0 / (dsa if upper else nsa))
            psis.append(psi)
        s = slopes[0] + slopes[1]
        sum_mid = psis[0] + psis[1]
        for kind, tgt in targets:
            lo = sum_mid + s * (t0 - mid)
            hi = sum_mid + s * (t1 - mid)
            n_lo = math.ceil((lo - tgt) / 360.0 - 1e-12)
            n_hi = math.floor((hi - tgt) / 360.0 + 1e-12)
            for n in range(n_lo, n_hi + 1):
                t = mid + (tgt + 360.0 * n - sum_mid) / s
                if t < t0 - 1e-9 or t >= t1 - 1e-12 or t >= 360.0:
                    continue
                t = max(0.0, t)
                if any(k == kind and abs(t - tt) < 1e-7 for k, tt in seen):
                    continue
                seen.append((kind, t))
                p1 = mundane_phase(e1[0], e1[1], ctx, ctx.ramc_deg + t)
                p2 = mundane_phase(e2[0], e2[1], ctx, ctx.ramc_deg + t)
                if kind == "parallel":
                    axis = "MC" if (p1 <= 90.0 or p1 >= 270.0) else "IC"
                else:
                    axis = "ASC" if p1 >= 180.0 else "DSC"
                hits.append(RaptParallelHit(b1.name, b2.name, kind, axis, t, p1, p2))
    hits.sort(key=lambda h: h.arc_deg)
    return hits


# ---------------------------------------------------------------------------
# Time keys and calendar
# ---------------------------------------------------------------------------


def julian_day(year: int, month: int, day: int, hour: float = 0.0, calendar: str = "historical") -> float:
    """Julian Day (astronomical year numbering).  'historical' = Julian before 1582-10-15."""
    cal = calendar.lower()
    if cal == "historical":
        if (year, month) == (1582, 10) and 5 <= day <= 14:
            raise ValueError("1582-10-05..14 do not exist in the historical calendar")
        gregorian = (year, month, day) >= (1582, 10, 15)
    elif cal in ("julian", "gregorian"):
        gregorian = cal == "gregorian"
    else:
        raise ValueError(f"Unknown calendar {calendar!r}")
    y, m = (year - 1, month + 12) if month <= 2 else (year, month)
    b = 0
    if gregorian:
        a = math.floor(y / 100)
        b = 2 - a + math.floor(a / 4)
    return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + day + b - 1524.5 + hour / 24.0


def calendar_from_jd(jd: float, calendar: str = "historical") -> tuple[int, int, int, float]:
    """Inverse of :func:`julian_day` -> (year, month, day, hour)."""
    cal = calendar.lower()
    z = math.floor(jd + 0.5)
    f = jd + 0.5 - z
    gregorian = (cal == "gregorian") or (cal == "historical" and z >= 2299161)
    if gregorian:
        alpha = math.floor((z - 1867216.25) / 36524.25)
        a = z + 1 + alpha - math.floor(alpha / 4)
    else:
        a = z
    b = a + 1524
    c = math.floor((b - 122.1) / 365.25)
    d = math.floor(365.25 * c)
    e = math.floor((b - d) / 30.6001)
    day_f = b - d - math.floor(30.6001 * e) + f
    month = e - 1 if e < 14 else e - 13
    year = c - 4716 if month > 2 else c - 4715
    day = int(math.floor(day_f))
    return int(year), int(month), day, (day_f - day) * 24.0


def solar_ra_rate(sun_lon_deg: float, eps_deg: float, lon_speed_deg_per_day: float = NAIBOD_DEG_PER_YEAR) -> float:
    """Daily motion of the Sun in right ascension: ``cos(eps) / cos^2(dec) * lambda_dot``."""
    _, dec = ecliptic_to_equatorial(sun_lon_deg, 0.0, eps_deg)
    return math.cos(math.radians(eps_deg)) / math.cos(math.radians(dec)) ** 2 * lon_speed_deg_per_day


def _static_days_per_degree(key: TimeKey, ctx: Optional[ChartContext], custom: Optional[float]) -> float:
    if key == TimeKey.PTOLEMY_EQUATORIAL:
        return TROPICAL_YEAR_DAYS
    if key == TimeKey.PTOLEMY_JULIAN:
        return JULIAN_YEAR_DAYS
    if key == TimeKey.PTOLEMY_360:
        return 360.0
    if key == TimeKey.NAIBOD:
        return TROPICAL_YEAR_DAYS / NAIBOD_DEG_PER_YEAR
    if key == TimeKey.CARDANO:
        return TROPICAL_YEAR_DAYS / CARDANO_DEG_PER_YEAR
    if key == TimeKey.CUSTOM:
        if not custom or custom <= 0:
            raise ValueError("TimeKey.CUSTOM needs a positive custom_deg_per_year")
        return TROPICAL_YEAR_DAYS / custom
    if key == TimeKey.PLACIDUS_SOLAR_RATE:
        if ctx is None or ctx.sun_lon_deg is None:
            raise ValueError("PLACIDUS_SOLAR_RATE needs ctx.sun_lon_deg")
        lon_trop = norm360(ctx.sun_lon_deg + ctx.ayanamsa_deg)
        return TROPICAL_YEAR_DAYS / solar_ra_rate(lon_trop, ctx.eps_deg, ctx.sun_speed_deg_per_day)
    raise ValueError(f"{key} is not a static key")


def _true_solar_days_after_birth(arc: float, ctx: ChartContext, which: str) -> float:
    """Days after birth for the Sun to advance ``arc`` in RA ('ra') or longitude ('lon')."""
    if ctx.jd_ut is None:
        raise ValueError("True solar keys need ctx.jd_ut")
    from . import ephem as _ephem  # lazy: Swiss Ephemeris only when this key is used

    swe = _ephem.swe
    flags = _ephem._ephe_flag() | (swe.FLG_EQUATORIAL if which == "ra" else 0)
    jd0 = float(ctx.jd_ut)

    def coord(jd: float) -> float:
        return float(swe.calc_ut(jd, swe.SUN, flags)[0][0])

    c0 = coord(jd0)

    def advance(t: float) -> float:
        return norm360(coord(jd0 + t) - c0) if t > 0 else 0.0

    if arc <= 0:
        return 0.0
    if arc >= 300.0:
        raise ValueError("True solar keys are limited to arcs below 300 degrees")
    lo, hi = 0.0, arc / 0.85 + 2.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if advance(mid) < arc:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-10:
            break
    return 0.5 * (lo + hi)


def arc_to_days(
    arc_deg: float,
    key: Union[TimeKey, str] = TimeKey.NAIBOD,
    ctx: Optional[ChartContext] = None,
    custom_deg_per_year: Optional[float] = None,
) -> float:
    """Days of life signified by an arc under a time key."""
    key = _enum(TimeKey, key)
    if key in (TimeKey.TRUE_SOLAR_RA, TimeKey.TRUE_SOLAR_LON):
        if ctx is None:
            raise ValueError("True solar keys need a ChartContext with jd_ut")
        t = _true_solar_days_after_birth(arc_deg, ctx, "ra" if key == TimeKey.TRUE_SOLAR_RA else "lon")
        return t * TROPICAL_YEAR_DAYS
    return arc_deg * _static_days_per_degree(key, ctx, custom_deg_per_year)


def arc_to_years(
    arc_deg: float,
    key: Union[TimeKey, str] = TimeKey.NAIBOD,
    ctx: Optional[ChartContext] = None,
    custom_deg_per_year: Optional[float] = None,
) -> float:
    """Tropical years of life signified by an arc."""
    return arc_to_days(arc_deg, key, ctx, custom_deg_per_year) / TROPICAL_YEAR_DAYS


def days_to_arc(
    days: float,
    key: Union[TimeKey, str] = TimeKey.NAIBOD,
    ctx: Optional[ChartContext] = None,
    custom_deg_per_year: Optional[float] = None,
) -> float:
    key = _enum(TimeKey, key)
    if key in (TimeKey.TRUE_SOLAR_RA, TimeKey.TRUE_SOLAR_LON):
        if ctx is None or ctx.jd_ut is None:
            raise ValueError("True solar keys need ctx.jd_ut")
        from . import ephem as _ephem

        swe = _ephem.swe
        flags = _ephem._ephe_flag() | (swe.FLG_EQUATORIAL if key == TimeKey.TRUE_SOLAR_RA else 0)
        t = days / TROPICAL_YEAR_DAYS
        c0 = float(swe.calc_ut(ctx.jd_ut, swe.SUN, flags)[0][0])
        c1 = float(swe.calc_ut(ctx.jd_ut + t, swe.SUN, flags)[0][0])
        return norm360(c1 - c0)
    return days / _static_days_per_degree(key, ctx, custom_deg_per_year)


def years_to_arc(
    years: float,
    key: Union[TimeKey, str] = TimeKey.NAIBOD,
    ctx: Optional[ChartContext] = None,
    custom_deg_per_year: Optional[float] = None,
) -> float:
    return days_to_arc(years * TROPICAL_YEAR_DAYS, key, ctx, custom_deg_per_year)


def arc_to_jd(
    arc_deg: float,
    key: Union[TimeKey, str],
    ctx: ChartContext,
    custom_deg_per_year: Optional[float] = None,
) -> float:
    if ctx.jd_ut is None:
        raise ValueError("arc_to_jd needs ctx.jd_ut")
    return float(ctx.jd_ut) + arc_to_days(arc_deg, key, ctx, custom_deg_per_year)


# ---------------------------------------------------------------------------
# High-level API
# ---------------------------------------------------------------------------


def _safe_years(arc: float, spec: DirectionSpec, ctx: ChartContext) -> Optional[float]:
    try:
        return arc_to_years(arc, spec.key, ctx, spec.custom_deg_per_year)
    except (ValueError, ImportError):
        return None


def direct_pair(
    significator: BodyPosition,
    promissor: Union[BodyPosition, PromissorSpec],
    ctx: ChartContext,
    spec: DirectionSpec = DirectionSpec(),
) -> DirectionHit:
    """Direct one significator to one promissor (or aspect ray) under a full specification."""
    spec = spec.normalized()
    if isinstance(promissor, PromissorSpec):
        body, asp = promissor.body, promissor.aspect_deg
    else:
        body, asp = promissor, spec.aspect_deg
    asp = signed_diff(asp, 0.0)
    if spec.ray_mode == RayLatMode.IN_MUNDO:
        arc = mundane_aspect_arc(significator, body, asp, ctx, spec.system, spec.motion)
        label = body.name if abs(asp) < 1e-9 else f"{aspect_name(asp)} {body.name}"
        p_lon = p_lat = None
        note = "in mundo"
    else:
        point = aspect_point(body, asp, spec.ray_mode, spec.opposition_mode, ctx)
        use_lat = spec.ray_mode != RayLatMode.ECLIPTIC_ZERO
        arc = direction_arc(significator, point, ctx, spec.system, spec.motion, sig_use_lat=use_lat)
        label, p_lon, p_lat = point.name, point.lon_deg, point.lat_deg
        note = "in zodiaco"
    return DirectionHit(
        significator=significator.name,
        promissor=label,
        aspect_deg=asp,
        system=spec.system.value,
        motion=spec.motion.value,
        ray_mode=spec.ray_mode.value,
        arc_deg=arc,
        years=_safe_years(arc, spec, ctx),
        key=spec.key.value,
        promissor_lon=p_lon,
        promissor_lat=p_lat,
        note=note,
    )


def compare_direction_methods(
    significator: BodyPosition,
    promissor: Union[BodyPosition, PromissorSpec],
    ctx: ChartContext,
    motion: Union[DirectionMotion, str] = DirectionMotion.DIRECT,
    ray_mode: Union[RayLatMode, str] = RayLatMode.BODY_LAT_ZERO_RAYS,
    key: Union[TimeKey, str] = TimeKey.NAIBOD,
) -> dict[str, DirectionHit]:
    """The same direction under all three pole systems."""
    out: dict[str, DirectionHit] = {}
    for sysm in PoleSystem:
        spec = DirectionSpec(system=sysm, motion=_enum(DirectionMotion, motion), ray_mode=_enum(RayLatMode, ray_mode), key=_enum(TimeKey, key))
        out[sysm.value] = direct_pair(significator, promissor, ctx, spec)
    return out


def directed_longitude(
    significator: BodyPosition,
    arc_deg: float,
    ctx: ChartContext,
    system: Union[PoleSystem, str] = PoleSystem.SEMI_ARC,
    motion: Union[DirectionMotion, str] = DirectionMotion.DIRECT,
    step_deg: float = 0.5,
) -> list[float]:
    """Ecliptic longitudes (latitude 0, native zodiac) reached by a direction of ``arc_deg``.

    Solves ``direction_arc(S, point(lon), ...) == arc`` by sampling and bisection; roots
    are returned nearest the significator first (forward in the zodiac first for direct
    motion, backward first for converse motion).
    """
    system = _enum(PoleSystem, system)
    motion = _enum(DirectionMotion, motion)
    lam_s = _body_lon(significator, ctx)

    def resid(lon: float) -> Optional[float]:
        try:
            a = direction_arc(significator, BodyPosition("x", lon_deg=norm360(lon)), ctx, system, motion)
        except CircumpolarError:
            return None
        return signed_diff(a, arc_deg)

    n = int(round(360.0 / step_deg))
    roots: list[float] = []
    prev_l, prev_r = lam_s, resid(lam_s)
    for i in range(1, n + 1):
        lon = lam_s + i * step_deg
        r = resid(lon)
        if r is not None and prev_r is not None and abs(r) < 90 and abs(prev_r) < 90:
            if r == 0.0:
                roots.append(norm360(lon))
            elif prev_r * r < 0:
                a, b, ra = prev_l, lon, prev_r
                for _ in range(100):
                    m = 0.5 * (a + b)
                    rm = resid(m)
                    if rm is None:
                        break
                    if ra * rm <= 0:
                        b = m
                    else:
                        a, ra = m, rm
                    if b - a < 1e-11:
                        break
                roots.append(norm360(0.5 * (a + b)))
        prev_l, prev_r = lon, r
    forward = motion == DirectionMotion.DIRECT

    def order(lon: float) -> tuple[int, float]:
        d = signed_diff(lon, lam_s)
        preferred = (d >= 0) if forward else (d <= 0)
        return (0 if preferred else 1, abs(d))

    uniq: list[float] = []
    for r in sorted(roots, key=order):
        if all(abs(signed_diff(r, u)) > 1e-7 for u in uniq):
            uniq.append(r)
    return uniq


def ecliptic_from_oa(oa_deg: float, pole_deg: float, eps_deg: float) -> float:
    """Tropical ecliptic longitude (latitude 0) whose oblique ascension under ``pole_deg`` is ``oa_deg``.

    Closed form: the point is the ascendant of a horizon at latitude ``pole_deg``
    whose RAMC is ``oa - 90``; the antipodal root is taken if the first fails the check.
    """
    lon = asc_from_ramc(norm360(oa_deg - 90.0), pole_deg, eps_deg)
    ra, dec = ecliptic_to_equatorial(lon, 0.0, eps_deg)
    if abs(signed_diff(oblique_ascension_eq(ra, dec, pole_deg), oa_deg)) > 1e-6:
        lon = norm360(lon + 180.0)
    return lon


def regiomontanus_inverse(
    significator: BodyPosition,
    arc_deg: float,
    ctx: ChartContext,
    motion: Union[DirectionMotion, str] = DirectionMotion.CONVERSE_TRUE,
) -> dict:
    """Closed-form Regiomontanus inversion (Tabulae Directionum, Problem XXVIII).

    Converse: carry the significator forward by ``arc``; read the pole of its circle
    of position there; the natal point on that circle has
    ``OA_pole(P) = OA_pole(S) - arc`` and is found with the ascendant identity at
    latitude = pole.  Direct: ``OA_poleS(P) = foot(S) + arc``.
    Returns the intermediate quantities for audit.
    """
    motion = _enum(DirectionMotion, motion)
    s_ra, s_dec = equatorial_of(significator, ctx)
    dsa, nsa = semi_arcs(s_dec, ctx.lat_deg)
    if motion == DirectionMotion.CONVERSE_TRUE:
        moved_ramc = norm360(ctx.ramc_deg + arc_deg)
        foot_moved, pole, deq = regio_position(s_ra, s_dec, ctx, moved_ramc)
        oa_s = oblique_ascension_eq(s_ra, s_dec, pole)
        target = norm360(oa_s - arc_deg)
        shifted_ra = norm360(s_ra - arc_deg)
    elif motion == DirectionMotion.DIRECT:
        foot, pole, deq = regio_position(s_ra, s_dec, ctx)
        oa_s = foot
        target = norm360(foot + arc_deg)
        shifted_ra = s_ra
    else:
        raise ValueError("regiomontanus_inverse supports DIRECT and CONVERSE_TRUE")
    lon_trop = ecliptic_from_oa(target, pole, ctx.eps_deg)
    return {
        "dsa_deg": dsa,
        "nsa_deg": nsa,
        "sig_ra_deg": s_ra,
        "sig_dec_deg": s_dec,
        "shifted_ra_deg": shifted_ra,
        "meridian_distance_deg": deq,
        "pole_deg": pole,
        "oa_sig_under_pole_deg": oa_s,
        "target_oa_deg": target,
        "lon_deg": norm360(lon_trop - ctx.ayanamsa_deg),
    }


def birth_time_sensitivity(
    significator: BodyPosition,
    promissor: Union[BodyPosition, PromissorSpec],
    ctx: ChartContext,
    spec: DirectionSpec = DirectionSpec(),
    minutes: float = 4.0,
) -> UncertaintyBand:
    """Arc band for a birth-time uncertainty of +/- ``minutes`` (RAMC moves at the sidereal rate).

    Body positions are held fixed; the Moon moves about 0.5 degree per hour, so for
    lunar directions with large ``minutes`` recompute positions separately.
    """
    spec = spec.normalized()
    d = OMEGA_EARTH_DEG_PER_MIN * minutes
    base = direct_pair(significator, promissor, ctx, spec)
    early = direct_pair(significator, promissor, ctx.rotated(-d), spec)
    late = direct_pair(significator, promissor, ctx.rotated(+d), spec)
    slope = signed_diff(late.arc_deg, early.arc_deg) / (2.0 * minutes) if minutes else 0.0
    return UncertaintyBand(
        minutes=minutes,
        dramc_deg=d,
        arc_deg=base.arc_deg,
        arc_early_deg=early.arc_deg,
        arc_late_deg=late.arc_deg,
        d_arc_per_min=slope,
        years=base.years,
        years_early=early.years,
        years_late=late.years,
    )


def scan_directions(
    significators: Sequence[BodyPosition],
    promissors: Sequence[BodyPosition],
    ctx: ChartContext,
    spec: DirectionSpec = DirectionSpec(),
    aspects: Sequence[float] = PTOLEMAIC_ASPECTS,
    max_arc_deg: float = 90.0,
    motions: Optional[Sequence[Union[DirectionMotion, str]]] = None,
) -> list[DirectionHit]:
    """Every significator/promissor/aspect combination with arc <= ``max_arc_deg``, ranked from 0 outward."""
    spec = spec.normalized()
    motion_list = [spec.motion] if motions is None else [_enum(DirectionMotion, m) for m in motions]
    hits: list[DirectionHit] = []
    for sig in significators:
        for prom in promissors:
            if prom.name == sig.name:
                continue
            for asp in aspects:
                for mot in motion_list:
                    try:
                        h = direct_pair(sig, PromissorSpec(prom, asp), ctx, replace(spec, motion=mot))
                    except CircumpolarError:
                        continue
                    if h.arc_deg <= max_arc_deg:
                        hits.append(h)
    hits.sort(key=lambda h: (h.arc_deg, h.significator, h.promissor))
    return hits


def distribute_through_bounds(
    significator: BodyPosition,
    ctx: ChartContext,
    bound_system: Union[BoundSystem, str] = BoundSystem.EGYPTIAN,
    spec: DirectionSpec = DirectionSpec(system=PoleSystem.SEMI_ARC),
    max_arc_deg: float = 90.0,
    is_day: bool = True,
    partners: Sequence[BodyPosition] = (),
    partner_aspects: Sequence[float] = PTOLEMAIC_ASPECTS,
) -> list[BoundEra]:
    """Circumambulation (*tasyir*, distribution) of a significator through the bounds.

    The bound boundaries following the significator in the zodiac are directed to it
    (direct motion, latitude 0); each bound lord governs from the arrival of its
    bound's first degree until the next boundary arrives.  ``partners`` adds the
    rays of the given bodies (conjunction and ``partner_aspects``) met in each era.
    """
    spec = spec.normalized()
    bsys = BoundSystem(bound_system.lower()) if isinstance(bound_system, str) else bound_system
    lam_s = _body_lon(significator, ctx)
    use_lat = spec.ray_mode != RayLatMode.ECLIPTIC_ZERO

    def arc_to(lon: float) -> float:
        return direction_arc(
            significator, BodyPosition("b", lon_deg=norm360(lon)), ctx, spec.system, DirectionMotion.DIRECT, sig_use_lat=use_lat
        )

    partner_hits: list[tuple[str, float]] = []
    for body in partners:
        if body.name == significator.name:
            continue
        for asp in partner_aspects:
            try:
                h = direct_pair(significator, PromissorSpec(body, asp), ctx, replace(spec, motion=DirectionMotion.DIRECT))
            except CircumpolarError:
                continue
            if h.arc_deg <= max_arc_deg:
                partner_hits.append((h.promissor, h.arc_deg))
    partner_hits.sort(key=lambda t: t[1])

    eras: list[BoundEra] = []
    span = bound_at(lam_s, bsys, is_day=is_day)
    arc_start = 0.0
    cur_lon = lam_s
    travelled = 0.0
    while travelled < 360.0:
        end_lon = norm360(span.end_lon)
        try:
            arc_end = arc_to(end_lon)
        except CircumpolarError:
            break
        if arc_end < arc_start - 1e-9:  # wrapped past a full circle
            break
        inside = tuple((n, a) for n, a in partner_hits if arc_start <= a < min(arc_end, max_arc_deg))
        eras.append(
            BoundEra(
                lord=span.lord,
                sign=span.sign_name,
                start_lon=norm360(span.start_lon) if eras else lam_s,
                end_lon=end_lon,
                arc_start_deg=arc_start,
                arc_end_deg=arc_end,
                years_start=_safe_years(arc_start, spec, ctx),
                years_end=_safe_years(arc_end, spec, ctx),
                partners=inside,
            )
        )
        if arc_end >= max_arc_deg:
            break
        travelled += norm360(end_lon - cur_lon) or 30.0
        cur_lon = end_lon
        arc_start = arc_end
        span = bound_at(end_lon + 1e-9, bsys, is_day=is_day)
    return eras


# ---------------------------------------------------------------------------
# Primary-source benchmarks
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PDBenchmark:
    bench_id: str
    source: str
    locus: str
    description: str
    expected: float
    tolerance: float
    compute: Callable[[], float] = field(repr=False, compare=False)
    unit: str = "deg"


@dataclass(frozen=True)
class BenchmarkResult:
    bench_id: str
    expected: float
    computed: float
    delta: float
    tolerance: float
    passed: bool
    source: str
    locus: str
    description: str

    def as_dict(self) -> dict:
        return asdict(self)


def _dm(d: float, m: float = 0.0, s: float = 0.0) -> float:
    sign = -1.0 if d < 0 or (d == 0 and m < 0) else 1.0
    return sign * (abs(d) + abs(m) / 60.0 + abs(s) / 3600.0)


_PTOLEMY_EPS = _dm(23, 51, 20)
_ALEXANDRIA_LAT = 31.0  # Ptolemy, Geography IV.5: Alexandria 31 deg N


def _sign(idx: int, deg: float, minute: float = 0.0) -> float:
    return idx * 30.0 + deg + minute / 60.0


# --- Balbillus (Gansten 2012, GRBS 52: 587-602) -----------------------------------------


def _balbillus_l42_oa() -> float:
    # Sun 9 Cap on the Ascendant; destroyer = Moon's square ray at 19 Pis; arc by rising times.
    sun = BodyPosition("Sun", _sign(9, 9))
    ray = BodyPosition("square Moon", _sign(11, 19))
    ctx = ChartContext(ramc_deg=0.0, lat_deg=_ALEXANDRIA_LAT, eps_deg=_PTOLEMY_EPS)
    return direction_arc(sun, ray, ctx, PoleSystem.CARDINAL, DirectionMotion.DIRECT)


def _balbillus_l71_oa() -> float:
    sat = BodyPosition("Saturn", _sign(9, 4))
    mars = BodyPosition("Mars", _sign(10, 14))
    ctx = ChartContext(ramc_deg=0.0, lat_deg=_ALEXANDRIA_LAT, eps_deg=_PTOLEMY_EPS)
    return direction_arc(sat, mars, ctx, PoleSystem.CARDINAL, DirectionMotion.DIRECT)


def balbillus_l71_ctx(asc_deg_in_gemini: float = 15.0) -> ChartContext:
    """Alexandria frame of L -71 with the Ascendant at the given degree of Gemini."""
    eps = _PTOLEMY_EPS
    asc_trop = 60.0 + asc_deg_in_gemini
    # RAMC from the ascendant: OA(ASC) = RAMC + 90.
    ra, dec = ecliptic_to_equatorial(asc_trop, 0.0, eps)
    ramc = norm360(oblique_ascension_eq(ra, dec, _ALEXANDRIA_LAT) - 90.0)
    return ChartContext(ramc_deg=ramc, lat_deg=_ALEXANDRIA_LAT, eps_deg=eps, label=f"L -71 ASC {asc_deg_in_gemini:g} Gem")


def _balbillus_l71_semi_arc(asc_deg_in_gemini: float = 15.0) -> float:
    sat = BodyPosition("Saturn", _sign(9, 4))
    mars = BodyPosition("Mars", _sign(10, 14))
    return direction_arc(sat, mars, balbillus_l71_ctx(asc_deg_in_gemini), PoleSystem.SEMI_ARC, DirectionMotion.DIRECT)


# --- Regiomontanus, Tabulae Directionum (Tuebingen 1559), Problem XXVIII ---------------


def regio_1559_ctx() -> ChartContext:
    return ChartContext(ramc_deg=_dm(117, 28), lat_deg=48.0, eps_deg=23.5, label="Regiomontanus 1559 Prob. XXVIII")


REGIO_1559_FORTUNE = BodyPosition("Part of Fortune", _sign(5, 25))


def _regio_1559(field_name: str) -> float:
    out = regiomontanus_inverse(REGIO_1559_FORTUNE, 24.0, regio_1559_ctx(), DirectionMotion.CONVERSE_TRUE)
    return out[field_name]


def _regio_1559_printed_oa() -> float:
    """Reproduce the printed OA 173 deg 12': RA 175 deg 25' less the ascensional difference at 48 deg.

    The canon calls for the oblique ascension under the pole 31 deg, which is
    174 deg 13' exactly; the printed value subtracts the birth-latitude difference
    (2 deg 13', the excess of the printed semi-arc 92 deg 13' over 90 deg).
    """
    ctx = regio_1559_ctx()
    ra, dec = equatorial_of(REGIO_1559_FORTUNE, ctx)
    return norm360(ra - ascensional_difference(dec, ctx.lat_deg))


def _regio_1559_printed_chain_result() -> float:
    """Invert the printed OA 149 deg 12' (= 173 deg 12' - 24 deg) under pole 31: printed 3 deg 30' Virgo."""
    return ecliptic_from_oa(_dm(149, 12), 31.0, 23.5)


# --- Morin, Astrologia Gallica (1661), Book XXII ---------------------------------------

_RUDOLPHINE_EPS = _dm(23, 31, 30)


def louis_xiv_ctx() -> ChartContext:
    return ChartContext(ramc_deg=_dm(151, 44), lat_deg=49.0, eps_deg=_RUDOLPHINE_EPS, label="Louis XIV (Morin 1661)")


#: Morin's corrected sinister square of the Moon: 5 deg 42' Scorpio, latitude 4 deg 17' S.
LOUIS_XIV_MOON_SQUARE = BodyPosition("corrected square Moon", _sign(7, 5, 42), -_dm(4, 17))
#: The same point with Morin's printed equatorial values (RA 211 deg 54', Dec 17 deg 30' S).
LOUIS_XIV_MOON_SQUARE_PRINTED = BodyPosition(
    "corrected square Moon (printed)", _sign(7, 5, 42), -_dm(4, 17), ra_deg=_dm(211, 54), dec_deg=-_dm(17, 30)
)


def _louis_ra() -> float:
    ctx = louis_xiv_ctx()
    return equatorial_of(LOUIS_XIV_MOON_SQUARE, ctx)[0]


def _louis_dec() -> float:
    ctx = louis_xiv_ctx()
    return equatorial_of(LOUIS_XIV_MOON_SQUARE, ctx)[1]


def _louis_pole() -> float:
    ctx = louis_xiv_ctx()
    p = LOUIS_XIV_MOON_SQUARE_PRINTED
    return regio_position(p.ra_deg, p.dec_deg, ctx)[1]


def _louis_oa_under_morin_pole() -> float:
    p = LOUIS_XIV_MOON_SQUARE_PRINTED
    return oblique_ascension_eq(p.ra_deg, p.dec_deg, _dm(48, 33))


def _louis_converse_arc() -> float:
    return direction_arc(angle("ASC"), LOUIS_XIV_MOON_SQUARE_PRINTED, louis_xiv_ctx(), PoleSystem.REGIOMONTANUS, DirectionMotion.CONVERSE_TRUE)


def _hemminga_naibod_arc() -> float:
    birth = julian_day(1533, 2, 6, calendar="julian")
    marriage = julian_day(1563, 8, 1, calendar="julian")
    return days_to_arc(marriage - birth, TimeKey.NAIBOD)


def _hemminga_rectified_ramc() -> float:
    # MC directed to the corrected square of Venus (RA 195 deg 04'): RAMC = RA(P) - arc.
    return norm360(_dm(195, 4) - _hemminga_naibod_arc())


# --- Partridge (1790), Cromwell speculum (phi = 52 deg 22') ----------------------------

_CROMWELL_LAT = _dm(52, 22)


def _cromwell_dsa(dec: float) -> float:
    return semi_arcs(dec, _CROMWELL_LAT)[0]


def cromwell_ctx() -> ChartContext:
    """Partridge's speculum frame.  The printed meridian distances fit RAMC 237 deg 40'
    (57 deg 40' is the RAIC): the 'space of one house' equals NSA/3 for the bodies
    measured from the IC."""
    return ChartContext(ramc_deg=_dm(237, 40), lat_deg=_CROMWELL_LAT, eps_deg=23.5, label="Cromwell (Partridge 1790)")


def _spec(name: str, ra: float, dec: float) -> BodyPosition:
    return BodyPosition(name, 0.0, 0.0, ra_deg=ra, dec_deg=dec)


#: Partridge's printed right ascensions (with latitude) and declinations, PDF p. 183.
CROMWELL_SPECULUM: dict[str, BodyPosition] = {
    "Saturn": _spec("Saturn", _dm(192, 4), -_dm(2, 0)),
    "Jupiter": _spec("Jupiter", _dm(106, 23), _dm(22, 24)),
    "Mars": _spec("Mars", _dm(9, 59), _dm(3, 9)),
    "Sun": _spec("Sun", _dm(41, 26), _dm(16, 5)),
    "Venus": _spec("Venus", _dm(57, 26), _dm(20, 41)),
    "Mercury": _spec("Mercury", _dm(43, 45), _dm(17, 4)),
    "Moon": _spec("Moon", _dm(164, 52), _dm(3, 47)),
}


def _crom(name: str) -> BodyPosition:
    return CROMWELL_SPECULUM[name]


def _crom_rapt_sun_mars_contra() -> float:
    hits = rapt_parallel_hits(_crom("Sun"), _crom("Mars"), cromwell_ctx())
    return [h.arc_deg for h in hits if h.kind == "contraparallel"][0]


def _crom_sun_zodiacal(lon_text_deg: float) -> float:
    return direction_arc(_crom("Sun"), BodyPosition("point", lon_text_deg), cromwell_ctx(), PoleSystem.SEMI_ARC)


PD_BENCHMARKS: tuple[PDBenchmark, ...] = (
    PDBenchmark(
        "balbillus_L-42_oa",
        "Gansten 2012, Balbillus and the Method of aphesis, GRBS 52",
        "pp. 593-597 (PDF 7-11)",
        "L -42: Sun (9 Cap, rising) to the Moon's square ray at 19 Pis by oblique ascension, Alexandria; "
        "the ecliptic interval is 70 deg, the rising-time arc about 58 deg",
        58.0,
        1.0,
        _balbillus_l42_oa,
    ),
    PDBenchmark(
        "balbillus_L-71_oa",
        "Gansten 2012, GRBS 52",
        "p. 600 (PDF 14)",
        "L -71: Saturn (4 Cap) to Mars (14 Aqu) by oblique ascension, Alexandria: about 37 deg",
        37.0,
        1.0,
        _balbillus_l71_oa,
    ),
    PDBenchmark(
        "balbillus_L-71_semi_arc",
        "Gansten 2012, GRBS 52",
        "p. 600 (PDF 14)",
        "L -71: the same direction by Ptolemy's proportional semi-arc method (ASC 15 Gem): around 45-47 deg",
        46.0,
        1.5,
        _balbillus_l71_semi_arc,
    ),
    PDBenchmark(
        "regio1559_dsa",
        "Regiomontanus, Tabulae Directionum (Tuebingen 1559), Problem XXVIII",
        "PDF pp. 58-59",
        "Diurnal semi-arc of the Part of Fortune (25 Vir, dec 2 N, phi 48): 92 deg 13'",
        _dm(92, 13),
        2.0 / 60.0,
        lambda: _regio_1559("dsa_deg"),
    ),
    PDBenchmark(
        "regio1559_pole",
        "Regiomontanus 1559, Problem XXVIII",
        "PDF pp. 58-59",
        "Pole of the circle of position of the significator carried 24 deg: 31 deg",
        31.0,
        0.25,
        lambda: _regio_1559("pole_deg"),
    ),
    PDBenchmark(
        "regio1559_oa_printed",
        "Regiomontanus 1559, Problem XXVIII",
        "PDF pp. 58-59",
        "Printed oblique ascension of the significator, 173 deg 12' (= RA 175 deg 25' less the 48-deg "
        "ascensional difference; the exact value under pole 31 is 174 deg 13')",
        _dm(173, 12),
        1.0 / 60.0,
        _regio_1559_printed_oa,
    ),
    PDBenchmark(
        "regio1559_result_printed_chain",
        "Regiomontanus 1559, Problem XXVIII",
        "PDF p. 59",
        "OA 149 deg 12' inverted under pole 31: printed 3 deg 30' Virgo ('ad quartum gradum Virginis')",
        _sign(5, 3, 30),
        6.0 / 60.0,
        _regio_1559_printed_chain_result,
    ),
    PDBenchmark(
        "morin_louis14_ra",
        "Morin, Astrologia Gallica (The Hague 1661), Book XXII",
        "PDF p. 629 (book p. 555)",
        "Corrected sinister square of the Moon, 5 deg 42' Sco, lat 4 deg 17' S: right ascension 211 deg 54'",
        _dm(211, 54),
        3.0 / 60.0,
        _louis_ra,
    ),
    PDBenchmark(
        "morin_louis14_dec",
        "Morin 1661, Book XXII",
        "PDF p. 629",
        "Same point: declination 17 deg 30' S",
        -_dm(17, 30),
        3.0 / 60.0,
        _louis_dec,
    ),
    PDBenchmark(
        "morin_louis14_pole",
        "Morin 1661, Book XXII",
        "PDF p. 629",
        "Pole of the square's circle of position at meridian distance 60 deg 10' (RAMC 151 deg 44'): Morin 48 deg 33'",
        _dm(48, 33),
        10.0 / 60.0,
        _louis_pole,
    ),
    PDBenchmark(
        "morin_louis14_oa",
        "Morin 1661, Book XXII",
        "PDF p. 629",
        "Oblique ascension of the square under Morin's pole 48 deg 33': 232 deg 48'",
        _dm(232, 48),
        2.0 / 60.0,
        _louis_oa_under_morin_pole,
    ),
    PDBenchmark(
        "morin_louis14_arc",
        "Morin 1661, Book XXII",
        "PDF p. 629",
        "Ascendant carried (converse, Regiomontanus) to the square: Morin's smallpox arc 8 deg 57'",
        _dm(8, 57),
        10.0 / 60.0,
        _louis_converse_arc,
    ),
    PDBenchmark(
        "morin_hemminga_naibod",
        "Morin 1661, Book XXII, Sect. V",
        "PDF p. 668",
        "Naibod arc from 6 Feb 1533 to the marriage of 1 Aug 1563 (Julian): 30 deg 03'",
        _dm(30, 3),
        1.0 / 60.0,
        _hemminga_naibod_arc,
    ),
    PDBenchmark(
        "morin_hemminga_ramc",
        "Morin 1661, Book XXII, Sect. V",
        "PDF p. 668",
        "Rectified RAMC = RA(corrected square Venus) 195 deg 04' - 30 deg 03' = 165 deg 01'",
        _dm(165, 1),
        1.0 / 60.0,
        _hemminga_rectified_ramc,
    ),
    PDBenchmark(
        "partridge_cromwell_dsa_jupiter",
        "Partridge, Supplement to Placidus (London 1790)",
        "PDF p. 183",
        "Cromwell speculum: Jupiter dec 22 deg 24' N at 52 deg 22': printed semi-diurnal arc 122 deg 24' "
        "(exact 122 deg 19'; the printed arc implies dec 22 deg 26.5')",
        _dm(122, 24),
        6.0 / 60.0,
        lambda: _cromwell_dsa(_dm(22, 24)),
    ),
    PDBenchmark(
        "partridge_cromwell_dsa_sun",
        "Partridge 1790",
        "PDF p. 183",
        "Cromwell speculum: Sun dec 16 deg 05' N: semi-diurnal arc 111 deg 58'",
        _dm(111, 58),
        2.0 / 60.0,
        lambda: _cromwell_dsa(_dm(16, 5)),
    ),
    PDBenchmark(
        "partridge_cromwell_dsa_venus",
        "Partridge 1790",
        "PDF p. 183",
        "Cromwell speculum: Venus dec 20 deg 41' N: semi-diurnal arc 119 deg 19'",
        _dm(119, 19),
        2.0 / 60.0,
        lambda: _cromwell_dsa(_dm(20, 41)),
    ),
    PDBenchmark(
        "partridge_cromwell_dsa_moon",
        "Partridge 1790",
        "PDF p. 183",
        "Cromwell speculum: Moon dec 3 deg 47' N: semi-diurnal arc 94 deg 55'",
        _dm(94, 55),
        2.0 / 60.0,
        lambda: _cromwell_dsa(_dm(3, 47)),
    ),
    PDBenchmark(
        "partridge_asc_sextile_sun_mundo",
        "Partridge 1790, Table of Directions",
        "PDF p. 185",
        "Ascendant to the sextile of the Sun (in mundo: Sun carried to the third-house cusp): 6 deg 27'",
        _dm(6, 27),
        2.0 / 60.0,
        lambda: mundane_aspect_arc(angle("ASC"), _crom("Sun"), -60.0, cromwell_ctx()),
    ),
    PDBenchmark(
        "partridge_mc_opposition_jupiter",
        "Partridge 1790, Table of Directions",
        "PDF pp. 185-193",
        "Midheaven to the opposition of Jupiter (Jupiter carried to the IC): 48 deg 44'",
        _dm(48, 44),
        2.0 / 60.0,
        lambda: direction_arc(angle("IC"), _crom("Jupiter"), cromwell_ctx(), PoleSystem.SEMI_ARC),
    ),
    PDBenchmark(
        "partridge_sun_square_jupiter_mundo_dd",
        "Partridge 1790, Table of Directions",
        "PDF p. 185",
        "Sun to the square of Jupiter in mundo, direct (Jupiter carried): 4 deg 54' "
        "(semi-arc proportion gives 4 deg 48')",
        _dm(4, 54),
        8.0 / 60.0,
        lambda: mundane_aspect_arc(_crom("Sun"), _crom("Jupiter"), -90.0, cromwell_ctx()),
    ),
    PDBenchmark(
        "partridge_moon_square_mars_mundo_converse",
        "Partridge 1790, Table of Directions",
        "PDF pp. 185-193",
        "Moon to the square of Mars in mundo, converse (Moon carried past the DSC on its nocturnal arc): 69 deg 17'",
        _dm(69, 17),
        5.0 / 60.0,
        lambda: mundane_aspect_arc(_crom("Moon"), _crom("Mars"), 90.0, cromwell_ctx(), motion=DirectionMotion.CONVERSE_TRUE),
    ),
    PDBenchmark(
        "partridge_sun_square_venus_mundo_converse",
        "Partridge 1790, Table of Directions",
        "PDF pp. 185-193",
        "Sun to the square of Venus in mundo, converse: 52 deg 17'",
        _dm(52, 17),
        5.0 / 60.0,
        lambda: mundane_aspect_arc(_crom("Sun"), _crom("Venus"), -90.0, cromwell_ctx(), motion=DirectionMotion.CONVERSE_TRUE),
    ),
    PDBenchmark(
        "partridge_moon_parallel_mars_mundo_converse",
        "Partridge 1790, Table of Directions",
        "PDF pp. 185-193",
        "Moon to the mundane parallel of Mars (about the meridian), converse: 59 deg 56'",
        _dm(59, 56),
        5.0 / 60.0,
        lambda: mundane_parallel_arc(_crom("Moon"), _crom("Mars"), cromwell_ctx(), DirectionMotion.CONVERSE_TRUE),
    ),
    PDBenchmark(
        "partridge_rapt_sun_mars_horizon",
        "Partridge 1790, Table of Directions",
        "PDF pp. 185-193",
        "Rapt parallel of the Sun and Mars about the horizon (both carried together): 46 deg 03'",
        _dm(46, 3),
        5.0 / 60.0,
        _crom_rapt_sun_mars_contra,
    ),
    PDBenchmark(
        "partridge_sun_sextile_jupiter_zodiac",
        "Partridge 1790, Table of Directions",
        "PDF p. 185",
        "Sun to the sextile of Jupiter in the zodiac (15 deg 03' Taurus, no latitude), semi-arc: 1 deg 01'",
        _dm(1, 1),
        3.0 / 60.0,
        lambda: _crom_sun_zodiacal(_sign(1, 15, 3)),
    ),
    PDBenchmark(
        "partridge_sun_parallel_mercury_zodiac",
        "Partridge 1790, Table of Directions",
        "PDF p. 185",
        "Sun to the zodiacal parallel of Mercury (20 deg 56' Taurus), semi-arc: 6 deg 23'",
        _dm(6, 23),
        5.0 / 60.0,
        lambda: _crom_sun_zodiacal(_sign(1, 20, 56)),
    ),
    PDBenchmark(
        "partridge_sun_conjunction_venus_zodiac",
        "Partridge 1790, Table of Directions",
        "PDF pp. 185-193",
        "Sun to the body of Venus in the zodiac (29 deg 52' Taurus, no latitude), semi-arc: 14 deg 48' "
        "(Partridge works under the Sun's pole 17 deg 16')",
        _dm(14, 48),
        8.0 / 60.0,
        lambda: _crom_sun_zodiacal(_sign(1, 29, 52)),
    ),
)

#: Printed arcs the engine does not reproduce within a few minutes (kept visible, not hidden).
PD_OPEN_DISCREPANCIES: tuple[dict, ...] = (
    {
        "id": "partridge_sun_rapt_parallel_jupiter",
        "source": "Partridge 1790, PDF p. 187",
        "printed": "19 deg 27'",
        "engine": "proportional rapt parallel about the IC, 18 deg 55'",
        "note": "would need Jupiter NSA 55 deg 48' or Sun NSA 70 deg 14'; unexplained",
    },
    {
        "id": "partridge_moon_parallel_saturn_dd_vs_conv",
        "source": "Partridge 1790, PDF pp. 185-193",
        "printed": "D.D. 62 deg 18', Conv 62 deg 51'",
        "engine": "mundane parallel about the horizon with Saturn taken south (RA 191 deg 55', DSA 86 deg 57'): "
        "D.D. 62 deg 53', converse 62 deg 26'",
        "note": "the printed labels appear swapped; Saturn's printed semi-arcs contradict its south declination",
    },
    {
        "id": "regio1559_exact_chain",
        "source": "Regiomontanus 1559, Problem XXVIII, PDF p. 59",
        "printed": "3 deg 30' Virgo",
        "engine": "4 deg 22' Virgo with the oblique ascension taken under pole 31 as the canon requires",
        "note": "the printed 173 deg 12' subtracts the 48-deg ascensional difference (2 deg 13')",
    },
    {
        "id": "morin_louis14_pole",
        "source": "Morin 1661, PDF p. 629",
        "printed": "pole 48 deg 33', arc 8 deg 57'",
        "engine": "pole 48 deg 40', arc 8 deg 50'",
        "note": "residual of about 7' from Morin's pole computation",
    },
)


def run_pd_benchmarks(benchmarks: Iterable[PDBenchmark] = PD_BENCHMARKS) -> list[BenchmarkResult]:
    """Evaluate every benchmark; angular deltas use the shortest signed difference."""
    out: list[BenchmarkResult] = []
    for b in benchmarks:
        val = float(b.compute())
        delta = signed_diff(val, b.expected) if b.unit == "deg" else val - b.expected
        out.append(
            BenchmarkResult(
                bench_id=b.bench_id,
                expected=b.expected,
                computed=val,
                delta=delta,
                tolerance=b.tolerance,
                passed=abs(delta) <= b.tolerance,
                source=b.source,
                locus=b.locus,
                description=b.description,
            )
        )
    return out
