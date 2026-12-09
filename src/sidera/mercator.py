"""Stereographic planispheric astrolabe geometry, Mercator loxodromes, Wright meridional parts,
and Gerhard Mercator's 1569 *Chronologia* eclipse synchronism verifier.

Pure-Python mathematical cartography and instrument geometry grounded in primary
editions and modern technical scholarship, paired with Swiss Ephemeris analytical
syzygy and local-visibility audits for canonical ancient eclipses:

1. **Stereographic Planispheric Astrolabe Geometry (*Planisphaerium* / Hermannus
   Contractus / Renaissance Louvain Astrolabes):**
   - South-pole northern stereographic projection onto the equatorial plane
     (``r(delta) = R_eq * tan((90 deg - delta) / 2)``) in a unified right-handed
     tympan/rete coordinate frame: North Celestial Pole at ``(0, 0)``, upper
     meridian (South / midday) toward ``+y``, West toward ``+x``, East toward
     ``-x``, and lower meridian (North / midnight) toward ``-y``, so diurnal
     motion rotates clockwise.
   - ``astrolabe_parallel_radii``: Tropic of Cancer, Celestial Equator, and
     Tropic of Capricorn radii verifying Ptolemy's geometric-mean theorem
     ``r_cancer * r_capricorn == r_equator**2`` (*Planisphaerium* §1, ed.
     Heiberg 1907 pp. 227-229, Hermann of Carinthia's 1143 Latin translation).
   - ``astrolabe_ecliptic_circle``: eccentric ecliptic ring on the *rete*
     (``center_offset_y = (r_cap - r_can) / 2``, ``radius = (r_cap + r_can) / 2``).
   - ``astrolabe_almucantar_circle``: exact circles of constant altitude
     (twilight ``-18 deg``, horizon ``0 deg``, almucantars ``10..80 deg``) on a
     latitude plate (*tympan*) ``phi``, handling the South-Pole line limit
     ``sin(phi) + sin(alt) == 0``.
   - ``astrolabe_azimuth_circle``: vertical circles of constant azimuth
     (clockwise from North) passing through both the stereographic zenith and
     nadir, with meridian and pole line degeneracies handled cleanly.
   - ``astrolabe_unequal_hour_circle``: classical medieval and Renaissance
     3-point circular-arc construction for nocturnal seasonal/unequal hours
     ``1..11`` through Capricorn, Equator, and Cancer division points (Hermann
     of Reichenau *De mensura astrolabii*, latitude 48 deg N; Louvain brass
     astrolabes), together with an exact quantifier of the geometric deviation
     against the true transcendental seasonal-hour curve across ``[-eps, +eps]``.
   - ``astrolabe_rete_star_xy`` and ``LOUVAIN_ASTROLABE_STARS``: star-pointer
     projection on the *rete* at reference orientation (``lst_deg = 270 deg``,
     matching *Planisphaerium* §1) or rotated to any Local Sidereal Time.

2. **Mercator (1541 Globe / 1569 World Map) Conformal Projection & Loxodromes
   vs. Edward Wright (1599) Meridional Parts:**
   - ``mercator_isometric_latitude``: exact conformal isometric latitude
     ``psi = ln tan(pi/4 + phi/2)`` in radians, equatorial arcminutes
     (meridional parts), and conformal local scale factor ``sec(phi)``.
   - ``wright_meridional_parts_table``: Edward Wright's 1599 *Certaine Errors
     in Navigation* discrete secant summation ``sum_{k=1..N} delta * sec(k*delta)``
     explaining Mercator's 1569 graticule, quantified against the closed-form
     logarithmic integral and trapezoidal rule.
   - ``loxodrome_course`` and ``orthodrome_course``: constant-bearing rhumb-line
     navigation (Mercator 1541 globe / 1569 chart) vs. spherical great-circle
     geodesic initial/final bearings, distance, and exact rhumb-line excess.

3. **Mercator's 1569 *Chronologia* Historical Eclipse & Era Synchronism Verifier:**
   - ``CHRONOLOGIA_ECLIPSE_BENCHMARKS``: 10 canonical ancient eclipses (721 BCE
     to AD 364) anchoring Ptolemy's *Almagest*, Theon of Alexandria's Basel 1538
     *Commentary*, and Gerhard Mercator's 1569 Cologne *Chronologia*.
   - ``audit_historical_eclipse``: solves exact geocentric syzygy ``jd_ut`` via
     Swiss Ephemeris (Moshier analytical Sun/Moon/Node), computes argument of
     latitude ``|Delta lambda_node|``, horizontal lunar parallax, topocentric
     altitude correction, umbral/solar local magnitude, local visibility
     (including moonrise-eclipsed events such as AD 33 Apr 3 at Jerusalem), and
     Era of Nabonassar synchronism.

Scholarly references:
- Ptolemy, *Planisphaerium*, in *Opera Astronomica Minora* (ed. J. L. Heiberg,
  Leipzig: Teubner, 1907, pp. 227-259).
- Ptolemy & Theon of Alexandria, *Magnae Constructionis Lib. XIII &
  Commentariorum Lib. XI* (Basel: Walder, 1538, pp. 332-335).
- Gerhard Mercator, *Chronologia. Hoc est, Temporum Demonstratio Exactissima*
  (Cologne: Haeredes Arnoldi Birckmanni, 1569, pp. 42-48, 87-118).
- Edward Wright, *Certaine Errors in Navigation* (London: Valentine Sims, 1599).
- David Juste (2026), "Hermann der Lahme und das Astrolab im Spiegel der
  neuesten Forschung" (PAL Munich).
- Steven Vanden Broecke (2003), *The Limits of Influence: Pico, Louvain, and
  the Crisis of Renaissance Astrology* (Leiden: Brill).
- Gunther Oestmann (2004, 2014), historical astrolabes, globes, and
  Renaissance cosmography.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterator, Optional

import swisseph as swe

from .core import norm360, signed_diff
from .ephem import _ephe_flag, format_jd, julday, planet_state
from .eras import jd_to_nabonassar

# ---------------------------------------------------------------------------
# Fundamental astronomical & geodetic constants
# ---------------------------------------------------------------------------

PTOLEMY_PLANISPHAERIUM_OBLIQUITY_DEG: float = 23.0 + 51.0 / 60.0 + 20.0 / 3600.0
"""Ptolemy's Almagest I.12 / Planisphaerium §2 obliquity: 23°51′20″ (~23.855556°)."""

RENAISSANCE_OBLIQUITY_DEG: float = 23.5
"""Canonical Renaissance Louvain/astrolabe obliquity default: 23°30′ (23.5°)."""

EARTH_MEAN_RADIUS_KM: float = 6371.0088
"""IUGG mean spherical Earth radius in kilometers."""

EARTH_EQUATORIAL_RADIUS_KM: float = 6378.137
"""WGS84/IUGG equatorial Earth radius in kilometers (for lunar horizontal parallax)."""

AU_KM: float = 149_597_870.7
"""IAU 2012 exact astronomical unit in kilometers."""

NAUTICAL_MILE_KM: float = 1.852
"""International nautical mile in kilometers."""

RAD_TO_ARCMIN: float = 10800.0 / math.pi
"""Equatorial arcminutes per radian (~3437.7467707849396′/rad = meridional parts factor)."""

LUNAR_ECLIPSE_NODE_LIMIT_DEG: float = 13.0
"""Conservative geocentric node-distance limit (degrees) for umbral/penumbral lunar eclipses."""

SOLAR_ECLIPSE_NODE_LIMIT_DEG: float = 18.5
"""Conservative geocentric node-distance limit (degrees) for global solar eclipses."""


def _clamp(value: float, lo: float, hi: float) -> float:
    return lo if value < lo else (hi if value > hi else value)


def _circumcircle(
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
) -> tuple[float, float, float]:
    """Return exact Euclidean circumcircle ``(cx, cy, radius)`` through 3 non-collinear points."""
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    denom = 2.0 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(denom) < 1e-14:
        raise ValueError("Points are collinear; circumcircle degenerates to a straight line.")
    n1 = x1 * x1 + y1 * y1
    n2 = x2 * x2 + y2 * y2
    n3 = x3 * x3 + y3 * y3
    cx = (n1 * (y2 - y3) + n2 * (y3 - y1) + n3 * (y1 - y2)) / denom
    cy = (n1 * (x3 - x2) + n2 * (x1 - x3) + n3 * (x2 - x1)) / denom
    radius = math.hypot(x1 - cx, y1 - cy)
    return cx, cy, radius


# ---------------------------------------------------------------------------
# Pillar 1: Stereographic Planispheric Astrolabe Geometry
# ---------------------------------------------------------------------------


def astrolabe_declination_radius(dec_deg: float, equator_radius: float = 100.0) -> float:
    """South-pole stereographic projection radius ``r = R_eq * tan((90° - dec) / 2)``.

    Maps North Celestial Pole (``+90°``) to ``0.0``, Celestial Equator (``0°``)
    to ``equator_radius``, Tropic of Cancer (``+eps``) inside the equator, and
    Tropic of Capricorn (``-eps``) outside the equator.
    """
    if equator_radius <= 0.0:
        raise ValueError(f"equator_radius must be positive, got {equator_radius}")
    if not (-90.0 < dec_deg <= 90.0):
        raise ValueError(f"dec_deg must lie in (-90, 90], got {dec_deg}")
    return equator_radius * math.tan(math.radians((90.0 - dec_deg) / 2.0))


@dataclass(frozen=True)
class AstrolabeParallelRadii:
    """Tropic of Cancer, Equator, and Tropic of Capricorn radii on a planispheric astrolabe.

    Supports both attribute access (``res.r_cancer``) and 3-tuple unpacking
    (``r_can, r_eq, r_cap = astrolabe_parallel_radii()``).
    """

    equator_radius: float
    obliquity_deg: float
    r_cancer: float
    r_equator: float
    r_capricorn: float
    geometric_mean_product: float
    geometric_mean_residual: float

    def __iter__(self) -> Iterator[float]:
        yield self.r_cancer
        yield self.r_equator
        yield self.r_capricorn

    def to_dict(self) -> dict[str, float]:
        return {
            "equator_radius": self.equator_radius,
            "obliquity_deg": self.obliquity_deg,
            "r_cancer": self.r_cancer,
            "r_equator": self.r_equator,
            "r_capricorn": self.r_capricorn,
            "geometric_mean_product": self.geometric_mean_product,
            "geometric_mean_residual": self.geometric_mean_residual,
        }


def astrolabe_parallel_radii(
    equator_radius: float = 100.0,
    obliquity_deg: float = RENAISSANCE_OBLIQUITY_DEG,
) -> AstrolabeParallelRadii:
    """Compute concentric Tropic of Cancer, Equator, and Tropic of Capricorn radii.

    Verifies Ptolemy's *Planisphaerium* §1 geometric-mean theorem
    ``r_cancer * r_capricorn == r_equator**2`` (Heiberg 1907 pp. 227-228).
    """
    if equator_radius <= 0.0:
        raise ValueError(f"equator_radius must be positive, got {equator_radius}")
    if not (0.0 < obliquity_deg < 90.0):
        raise ValueError(f"obliquity_deg must lie in (0, 90), got {obliquity_deg}")
    r_can = astrolabe_declination_radius(obliquity_deg, equator_radius)
    r_eq = float(equator_radius)
    r_cap = astrolabe_declination_radius(-obliquity_deg, equator_radius)
    prod = r_can * r_cap
    residual = abs(prod - r_eq * r_eq)
    return AstrolabeParallelRadii(
        equator_radius=r_eq,
        obliquity_deg=float(obliquity_deg),
        r_cancer=r_can,
        r_equator=r_eq,
        r_capricorn=r_cap,
        geometric_mean_product=prod,
        geometric_mean_residual=residual,
    )


@dataclass(frozen=True)
class AstrolabeEclipticCircle:
    """Eccentric ecliptic ring on the astrolabe *rete* (*Planisphaerium* §1).

    In the canonical reference orientation (Capricorn 0° at ``(0, +r_capricorn)``,
    Cancer 0° at ``(0, -r_cancer)``, Aries 0° at ``(-R_eq, 0)``, Libra 0° at
    ``(+R_eq, 0)``), the ecliptic circle is centered at ``(0, center_offset_y)``
    with radius ``(r_capricorn + r_cancer) / 2``. Supports 2-tuple unpacking
    ``(center_offset_y, radius)``.
    """

    equator_radius: float
    obliquity_deg: float
    center_x: float
    center_offset_y: float
    radius: float
    r_cancer: float
    r_capricorn: float

    def __iter__(self) -> Iterator[float]:
        yield self.center_offset_y
        yield self.radius

    def to_dict(self) -> dict[str, float]:
        return {
            "equator_radius": self.equator_radius,
            "obliquity_deg": self.obliquity_deg,
            "center_x": self.center_x,
            "center_offset_y": self.center_offset_y,
            "radius": self.radius,
            "r_cancer": self.r_cancer,
            "r_capricorn": self.r_capricorn,
        }


def astrolabe_ecliptic_circle(
    equator_radius: float = 100.0,
    obliquity_deg: float = RENAISSANCE_OBLIQUITY_DEG,
) -> AstrolabeEclipticCircle:
    """Compute the eccentric ecliptic circle ``(center_offset_y, radius)`` on the *rete*.

    Exact Ptolemaic formulas (*Planisphaerium* §1, Heiberg 1907 p. 228):
    ``radius = (r_capricorn + r_cancer) / 2 = R_eq * sec(eps)`` and
    ``center_offset_y = (r_capricorn - r_cancer) / 2 = R_eq * tan(eps)``.
    """
    par = astrolabe_parallel_radii(equator_radius=equator_radius, obliquity_deg=obliquity_deg)
    y_c = 0.5 * (par.r_capricorn - par.r_cancer)
    r_ecl = 0.5 * (par.r_capricorn + par.r_cancer)
    return AstrolabeEclipticCircle(
        equator_radius=par.equator_radius,
        obliquity_deg=par.obliquity_deg,
        center_x=0.0,
        center_offset_y=y_c,
        radius=r_ecl,
        r_cancer=par.r_cancer,
        r_capricorn=par.r_capricorn,
    )


@dataclass(frozen=True)
class AstrolabeAlmucantarCircle:
    """Circle of constant altitude (horizon, twilight, or almucantar) on a latitude plate.

    Centered on the local meridian ``(0, center_y)`` with radius ``radius``.
    When ``sin(lat) + sin(alt) == 0`` (circle passes through the South Celestial
    Pole), the stereographic image is a horizontal line ``y = line_y`` with
    ``is_line = True`` and ``center_y = radius = inf``. Supports 2-tuple unpacking
    ``(center_y, radius)``.
    """

    alt_deg: float
    lat_deg: float
    equator_radius: float
    center_x: float
    center_y: float
    radius: float
    is_line: bool
    line_y: Optional[float]
    zenith_y: float
    south_meridian_y: Optional[float]
    north_meridian_y: float

    def __iter__(self) -> Iterator[float]:
        yield self.center_y
        yield self.radius

    def to_dict(self) -> dict[str, object]:
        return {
            "alt_deg": self.alt_deg,
            "lat_deg": self.lat_deg,
            "equator_radius": self.equator_radius,
            "center_x": self.center_x,
            "center_y": None if math.isinf(self.center_y) else self.center_y,
            "radius": None if math.isinf(self.radius) else self.radius,
            "is_line": self.is_line,
            "line_y": self.line_y,
            "zenith_y": self.zenith_y,
            "south_meridian_y": self.south_meridian_y,
            "north_meridian_y": self.north_meridian_y,
        }


def astrolabe_almucantar_circle(
    alt_deg: float,
    lat_deg: float,
    equator_radius: float = 100.0,
) -> AstrolabeAlmucantarCircle:
    """Compute the stereographic circle ``(center_y, radius)`` for altitude ``alt_deg`` at ``lat_deg``.

    Closed-form stereographic identities:
    - ``center_y = R_eq * cos(phi) / (sin(phi) + sin(a))``
    - ``radius   = R_eq * cos(a) / |sin(phi) + sin(a)|``

    For the horizon (``alt_deg = 0``), this reduces to ``center_y = R_eq * cot(phi)``
    and ``radius = R_eq * csc(phi)``, passing strictly through the East and West
    equinoctial points ``(±R_eq, 0)``. For ``alt_deg = 90°`` (Zenith), ``radius = 0``
    and ``center_y = R_eq * tan((90° - phi) / 2)``.
    """
    if equator_radius <= 0.0:
        raise ValueError(f"equator_radius must be positive, got {equator_radius}")
    if not (-90.0 < lat_deg <= 90.0):
        raise ValueError(f"lat_deg must lie in (-90, 90], got {lat_deg}")
    if not (-90.0 <= alt_deg <= 90.0):
        raise ValueError(f"alt_deg must lie in [-90, 90], got {alt_deg}")

    phi = math.radians(lat_deg)
    alt = math.radians(alt_deg)
    zenith_y = equator_radius * math.tan(math.radians((90.0 - lat_deg) / 2.0))
    north_y = equator_radius * math.tan(math.radians((alt_deg - lat_deg) / 2.0))

    denom = math.sin(phi) + math.sin(alt)
    if abs(denom) < 1e-12:
        return AstrolabeAlmucantarCircle(
            alt_deg=float(alt_deg),
            lat_deg=float(lat_deg),
            equator_radius=float(equator_radius),
            center_x=0.0,
            center_y=math.inf,
            radius=math.inf,
            is_line=True,
            line_y=north_y,
            zenith_y=zenith_y,
            south_meridian_y=None,
            north_meridian_y=north_y,
        )

    south_y = equator_radius / math.tan(math.radians((lat_deg + alt_deg) / 2.0))
    center_y = equator_radius * math.cos(phi) / denom
    radius = equator_radius * math.cos(alt) / abs(denom)
    return AstrolabeAlmucantarCircle(
        alt_deg=float(alt_deg),
        lat_deg=float(lat_deg),
        equator_radius=float(equator_radius),
        center_x=0.0,
        center_y=center_y,
        radius=radius,
        is_line=False,
        line_y=None,
        zenith_y=zenith_y,
        south_meridian_y=south_y,
        north_meridian_y=north_y,
    )


@dataclass(frozen=True)
class AstrolabeAzimuthCircle:
    """Vertical circle of constant azimuth passing through stereographic Zenith and Nadir.

    Azimuth ``az_deg`` is measured clockwise from North (``0° = North``,
    ``90° = East``, ``180° = South``, ``270° = West``), matching ``sidera.sphaera``.
    The local meridian (``az_deg = 0°`` or ``180°``) and polar plates
    (``lat_deg = 90°``) degenerate to straight lines (``is_line = True``).
    Supports 3-tuple unpacking ``(center_x, center_y, radius)``.
    """

    az_deg: float
    lat_deg: float
    equator_radius: float
    center_x: float
    center_y: float
    radius: float
    is_line: bool
    zenith_y: float
    nadir_y: Optional[float]

    def __iter__(self) -> Iterator[float]:
        yield self.center_x
        yield self.center_y
        yield self.radius

    def to_dict(self) -> dict[str, object]:
        return {
            "az_deg": self.az_deg,
            "lat_deg": self.lat_deg,
            "equator_radius": self.equator_radius,
            "center_x": None if math.isinf(self.center_x) else self.center_x,
            "center_y": None if math.isinf(self.center_y) else self.center_y,
            "radius": None if math.isinf(self.radius) else self.radius,
            "is_line": self.is_line,
            "zenith_y": self.zenith_y,
            "nadir_y": self.nadir_y,
        }


def astrolabe_azimuth_circle(
    az_deg: float,
    lat_deg: float,
    equator_radius: float = 100.0,
) -> AstrolabeAzimuthCircle:
    """Compute the stereographic vertical circle ``(center_x, center_y, radius)`` for azimuth ``az_deg``.

    Every vertical circle passes through the stereographic Zenith
    ``(0, R_eq * tan((90° - phi)/2))`` and Nadir ``(0, -R_eq * cot((90° - phi)/2))``.
    Its center lies on their perpendicular bisector ``y_c = -R_eq * tan(phi)`` at:
    - ``center_x = R_eq * sec(phi) * cot(A)``
    - ``center_y = -R_eq * tan(phi)``
    - ``radius   = R_eq * sec(phi) * |csc(A)|``
    """
    if equator_radius <= 0.0:
        raise ValueError(f"equator_radius must be positive, got {equator_radius}")
    if not (-90.0 < lat_deg <= 90.0):
        raise ValueError(f"lat_deg must lie in (-90, 90], got {lat_deg}")

    az_norm = norm360(az_deg)
    phi = math.radians(lat_deg)
    az = math.radians(az_norm)
    zenith_y = equator_radius * math.tan(math.radians((90.0 - lat_deg) / 2.0))

    cos_phi = math.cos(phi)
    if cos_phi < 1e-12:
        # North Pole observer: Zenith is the pole (0, 0), Nadir is at infinity;
        # all vertical circles are straight radial rays through the origin.
        return AstrolabeAzimuthCircle(
            az_deg=az_norm,
            lat_deg=float(lat_deg),
            equator_radius=float(equator_radius),
            center_x=math.inf,
            center_y=math.inf,
            radius=math.inf,
            is_line=True,
            zenith_y=0.0,
            nadir_y=None,
        )

    nadir_y = -equator_radius / math.tan(math.radians((90.0 - lat_deg) / 2.0))
    center_y = -equator_radius * math.tan(phi)
    sin_az = math.sin(az)

    if abs(sin_az) < 1e-12:
        # Local meridian (North-South line x = 0)
        return AstrolabeAzimuthCircle(
            az_deg=az_norm,
            lat_deg=float(lat_deg),
            equator_radius=float(equator_radius),
            center_x=math.inf,
            center_y=center_y,
            radius=math.inf,
            is_line=True,
            zenith_y=zenith_y,
            nadir_y=nadir_y,
        )

    half_zn = equator_radius / cos_phi
    center_x = half_zn * (math.cos(az) / sin_az)
    radius = abs(half_zn / sin_az)
    return AstrolabeAzimuthCircle(
        az_deg=az_norm,
        lat_deg=float(lat_deg),
        equator_radius=float(equator_radius),
        center_x=center_x,
        center_y=center_y,
        radius=radius,
        is_line=False,
        zenith_y=zenith_y,
        nadir_y=nadir_y,
    )


@dataclass(frozen=True)
class AstrolabeUnequalHourCircle:
    """Classical 3-point circular-arc approximation for nocturnal unequal/seasonal hour ``1..11``.

    Constructed by passing a Euclidean circle through the ``k/12`` nocturnal
    division points on the Tropic of Cancer, Celestial Equator, and Tropic of
    Capricorn below the horizon (hour 6 is the exact straight midnight meridian
    ``x = 0``). Also reports the exact maximum hour-angle deviation between the
    3-point circle and the true transcendental seasonal-hour curve across
    ``delta in [-obliquity_deg, +obliquity_deg]``.
    """

    hour_index: int
    lat_deg: float
    equator_radius: float
    obliquity_deg: float
    center_x: float
    center_y: float
    radius: float
    is_line: bool
    cancer_point: tuple[float, float]
    equator_point: tuple[float, float]
    capricorn_point: tuple[float, float]
    max_hour_angle_error_deg: float
    max_hour_angle_error_arcmin: float
    max_error_dec_deg: float

    def to_dict(self) -> dict[str, object]:
        return {
            "hour_index": self.hour_index,
            "lat_deg": self.lat_deg,
            "equator_radius": self.equator_radius,
            "obliquity_deg": self.obliquity_deg,
            "center_x": None if math.isinf(self.center_x) else self.center_x,
            "center_y": None if math.isinf(self.center_y) else self.center_y,
            "radius": None if math.isinf(self.radius) else self.radius,
            "is_line": self.is_line,
            "cancer_point": [self.cancer_point[0], self.cancer_point[1]],
            "equator_point": [self.equator_point[0], self.equator_point[1]],
            "capricorn_point": [self.capricorn_point[0], self.capricorn_point[1]],
            "max_hour_angle_error_deg": self.max_hour_angle_error_deg,
            "max_hour_angle_error_arcmin": self.max_hour_angle_error_arcmin,
            "max_error_dec_deg": self.max_error_dec_deg,
        }


def _nocturnal_hour_angle(hour_index: int, dec_deg: float, lat_deg: float) -> float:
    """Exact local hour angle (deg) of nocturnal unequal hour ``hour_index`` (0..12) after sunset."""
    x = math.tan(math.radians(lat_deg)) * math.tan(math.radians(dec_deg))
    if abs(x) >= 1.0:
        raise ValueError(
            f"Latitude {lat_deg}° is inside the polar circle for declination {dec_deg}°; "
            "nocturnal unequal hours do not intersect the tropic."
        )
    semi_nocturnal_deg = math.degrees(math.acos(x))
    return 180.0 + ((hour_index - 6.0) / 6.0) * semi_nocturnal_deg


def astrolabe_unequal_hour_circle(
    hour_index: int,
    lat_deg: float = 36.0,
    equator_radius: float = 100.0,
    obliquity_deg: float = RENAISSANCE_OBLIQUITY_DEG,
) -> AstrolabeUnequalHourCircle:
    """Compute the medieval/Renaissance 3-point nocturnal unequal-hour circle (``hour_index`` in ``1..11``).

    Defaults to ``lat_deg = 36.0°`` (Rhodes, Ptolemy's canonical central clime)
    if omitted. Pass any sub-arctic latitude ``|lat_deg| < 90° - obliquity_deg``
    (e.g., Alexandria ``31.2°``, Bologna ``44.5°``, Reichenau ``48.0°`` for
    Hermannus Contractus, Louvain ``50.88°`` for Mercator).
    """
    if not isinstance(hour_index, int) or not (1 <= hour_index <= 11):
        raise ValueError(f"hour_index must be an integer in 1..11, got {hour_index!r}")
    if equator_radius <= 0.0:
        raise ValueError(f"equator_radius must be positive, got {equator_radius}")
    if not (0.0 < obliquity_deg < 90.0):
        raise ValueError(f"obliquity_deg must lie in (0, 90), got {obliquity_deg}")
    if abs(lat_deg) >= 90.0 - obliquity_deg - 1e-9:
        raise ValueError(
            f"lat_deg={lat_deg}° must satisfy |lat_deg| < 90° - obliquity_deg "
            f"({90.0 - obliquity_deg:.2f}°) for non-circumpolar tropics."
        )

    def _pt(dec_val: float) -> tuple[float, float]:
        r = astrolabe_declination_radius(dec_val, equator_radius)
        h_rad = math.radians(_nocturnal_hour_angle(hour_index, dec_val, lat_deg))
        return r * math.sin(h_rad), r * math.cos(h_rad)

    p_can = _pt(obliquity_deg)
    p_eq = _pt(0.0)
    p_cap = _pt(-obliquity_deg)

    if hour_index == 6 or abs(lat_deg) < 1e-12:
        # Midnight meridian (k = 6) or equatorial plate (lat = 0°, radial lines)
        return AstrolabeUnequalHourCircle(
            hour_index=hour_index,
            lat_deg=float(lat_deg),
            equator_radius=float(equator_radius),
            obliquity_deg=float(obliquity_deg),
            center_x=math.inf,
            center_y=math.inf,
            radius=math.inf,
            is_line=True,
            cancer_point=p_can,
            equator_point=p_eq,
            capricorn_point=p_cap,
            max_hour_angle_error_deg=0.0,
            max_hour_angle_error_arcmin=0.0,
            max_error_dec_deg=0.0,
        )

    cx, cy, rad = _circumcircle(p_can, p_eq, p_cap)

    # Quantify the exact deviation of the 3-point circle from the true seasonal-hour
    # curve across intermediate declinations delta in [-obliquity_deg, +obliquity_deg].
    d_center = math.hypot(cx, cy)
    ang_center = math.degrees(math.atan2(cx, cy))
    max_err_deg = 0.0
    max_err_dec = 0.0
    samples = 96
    for i in range(samples + 1):
        dec = -obliquity_deg + (2.0 * obliquity_deg) * (i / samples)
        r = astrolabe_declination_radius(dec, equator_radius)
        h_true = _nocturnal_hour_angle(hour_index, dec, lat_deg)
        cos_delta = _clamp((r * r + d_center * d_center - rad * rad) / (2.0 * r * d_center), -1.0, 1.0)
        da = math.degrees(math.acos(cos_delta))
        err = min(
            abs(signed_diff(norm360(ang_center + da), h_true)),
            abs(signed_diff(norm360(ang_center - da), h_true)),
        )
        if err > max_err_deg:
            max_err_deg = err
            max_err_dec = dec

    return AstrolabeUnequalHourCircle(
        hour_index=hour_index,
        lat_deg=float(lat_deg),
        equator_radius=float(equator_radius),
        obliquity_deg=float(obliquity_deg),
        center_x=cx,
        center_y=cy,
        radius=rad,
        is_line=False,
        cancer_point=p_can,
        equator_point=p_eq,
        capricorn_point=p_cap,
        max_hour_angle_error_deg=max_err_deg,
        max_hour_angle_error_arcmin=max_err_deg * 60.0,
        max_error_dec_deg=max_err_dec,
    )


@dataclass(frozen=True)
class AstrolabeRetePoint:
    """Projected star-pointer or ecliptic position ``(x, y, r)`` on the astrolabe *rete*.

    At default ``lst_deg = 270°`` (Capricorn 0° on the upper meridian), every
    ecliptic point ``(RA(lambda), dec(lambda))`` lies strictly on the reference
    ecliptic circle returned by ``astrolabe_ecliptic_circle``. For arbitrary
    ``lst_deg``, ``hour_angle_deg = lst_deg - ra_deg`` places the star directly
    over its exact tympan almucantar and azimuth circle. Supports 3-tuple
    unpacking ``(x, y, r)``.
    """

    ra_deg: float
    dec_deg: float
    lst_deg: float
    hour_angle_deg: float
    equator_radius: float
    x: float
    y: float
    r: float
    inside_capricorn: bool

    def __iter__(self) -> Iterator[float]:
        yield self.x
        yield self.y
        yield self.r

    def to_dict(self) -> dict[str, object]:
        return {
            "ra_deg": self.ra_deg,
            "dec_deg": self.dec_deg,
            "lst_deg": self.lst_deg,
            "hour_angle_deg": self.hour_angle_deg,
            "equator_radius": self.equator_radius,
            "x": self.x,
            "y": self.y,
            "r": self.r,
            "inside_capricorn": self.inside_capricorn,
        }


def astrolabe_rete_star_xy(
    ra_deg: float,
    dec_deg: float,
    equator_radius: float = 100.0,
    *,
    lst_deg: float = 270.0,
    obliquity_deg: float = RENAISSANCE_OBLIQUITY_DEG,
) -> AstrolabeRetePoint:
    """Project equatorial ``(ra_deg, dec_deg)`` to *rete* coordinates ``(x, y, r)``.

    Uses hour angle ``H = lst_deg - ra_deg`` with ``x = r * sin(H)`` and
    ``y = r * cos(H)``, where ``r = R_eq * tan((90° - dec) / 2)``.
    At default ``lst_deg = 270°``, ``x = -r * cos(ra)`` and ``y = -r * sin(ra)``,
    aligning Capricorn 0° with ``(0, +r_capricorn)`` and Cancer 0° with
    ``(0, -r_cancer)`` (*Planisphaerium* §1).
    """
    r = astrolabe_declination_radius(dec_deg, equator_radius)
    ra_norm = norm360(ra_deg)
    lst_norm = norm360(lst_deg)
    ha_deg = norm360(lst_norm - ra_norm)
    ha_rad = math.radians(ha_deg)
    x = r * math.sin(ha_rad)
    y = r * math.cos(ha_rad)
    r_cap = astrolabe_declination_radius(-obliquity_deg, equator_radius)
    return AstrolabeRetePoint(
        ra_deg=ra_norm,
        dec_deg=float(dec_deg),
        lst_deg=lst_norm,
        hour_angle_deg=ha_deg,
        equator_radius=float(equator_radius),
        x=x,
        y=y,
        r=r,
        inside_capricorn=(r <= r_cap + 1e-9),
    )


@dataclass(frozen=True)
class AstrolabeStarSpec:
    """Canonical bright astrolabe *rete* star pointer (Almagest / Mercator 1551 Louvain tradition)."""

    name: str
    arabic_latin_name: str
    bayer: str
    ra_1551_deg: float
    dec_1551_deg: float
    ra_j2000_deg: float
    dec_j2000_deg: float
    magnitude: float

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "arabic_latin_name": self.arabic_latin_name,
            "bayer": self.bayer,
            "ra_1551_deg": self.ra_1551_deg,
            "dec_1551_deg": self.dec_1551_deg,
            "ra_j2000_deg": self.ra_j2000_deg,
            "dec_j2000_deg": self.dec_j2000_deg,
            "magnitude": self.magnitude,
        }


# Twelve canonical astrolabe rete pointer stars (equatorial coordinates precessed to
# Mercator's 1551 Louvain celestial globe epoch alongside J2000 values).
LOUVAIN_ASTROLABE_STARS: tuple[AstrolabeStarSpec, ...] = (
    AstrolabeStarSpec("Aldebaran", "Aldebaran (Oculus Tauri)", "alpha Tau", 62.66, 15.65, 68.98, 16.51, 0.85),
    AstrolabeStarSpec("Capella", "Alhaioth (Capella)", "alpha Aur", 70.95, 45.45, 79.17, 46.00, 0.08),
    AstrolabeStarSpec("Rigel", "Rigel (Pes Orionis)", "beta Ori", 72.73, -8.83, 78.63, -8.20, 0.13),
    AstrolabeStarSpec("Sirius", "Alhabor (Canis Maior)", "alpha CMa", 96.46, -16.12, 101.29, -16.72, -1.46),
    AstrolabeStarSpec("Procyon", "Algomeisa (Canis Minor)", "alpha CMi", 109.25, 6.22, 114.83, 5.22, 0.34),
    AstrolabeStarSpec("Regulus", "Cor Leonis (Regulus)", "alpha Leo", 146.15, 14.12, 152.09, 11.97, 1.35),
    AstrolabeStarSpec("Spica", "Azimech (Spica Virginis)", "alpha Vir", 195.46, -8.78, 201.30, -11.16, 0.97),
    AstrolabeStarSpec("Arcturus", "Alramech (Arcturus)", "alpha Boo", 208.77, 21.62, 213.92, 19.18, -0.05),
    AstrolabeStarSpec("Antares", "Cor Scorpii (Antares)", "alpha Sco", 240.37, -25.25, 247.35, -26.43, 1.06),
    AstrolabeStarSpec("Vega", "Wega (Vultur Cadens)", "alpha Lyr", 275.34, 38.49, 279.23, 38.78, 0.03),
    AstrolabeStarSpec("Altair", "Altair (Vultur Volans)", "alpha Aql", 292.18, 7.64, 297.70, 8.87, 0.77),
    AstrolabeStarSpec("Fomalhaut", "Fomahant (Os Piscis)", "alpha PsA", 338.23, -31.89, 344.41, -29.62, 1.16),
)


@dataclass(frozen=True)
class AstrolabePlateGeometry:
    """Complete stereographic tympan and rete specification for one latitude plate."""

    lat_deg: float
    equator_radius: float
    obliquity_deg: float
    parallels: AstrolabeParallelRadii
    ecliptic: AstrolabeEclipticCircle
    horizon: AstrolabeAlmucantarCircle
    twilight: AstrolabeAlmucantarCircle
    almucantars: tuple[AstrolabeAlmucantarCircle, ...]
    azimuths: tuple[AstrolabeAzimuthCircle, ...]
    unequal_hours: tuple[AstrolabeUnequalHourCircle, ...]
    rete_stars: tuple[tuple[str, AstrolabeRetePoint], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "lat_deg": self.lat_deg,
            "equator_radius": self.equator_radius,
            "obliquity_deg": self.obliquity_deg,
            "parallels": self.parallels.to_dict(),
            "ecliptic": self.ecliptic.to_dict(),
            "horizon": self.horizon.to_dict(),
            "twilight": self.twilight.to_dict(),
            "almucantars": [a.to_dict() for a in self.almucantars],
            "azimuths": [z.to_dict() for z in self.azimuths],
            "unequal_hours": [h.to_dict() for h in self.unequal_hours],
            "rete_stars": [{"name": n, **pt.to_dict()} for n, pt in self.rete_stars],
        }


def astrolabe_plate_geometry(
    lat_deg: float,
    equator_radius: float = 100.0,
    obliquity_deg: float = RENAISSANCE_OBLIQUITY_DEG,
    *,
    almucantar_step_deg: int = 10,
    azimuth_step_deg: int = 30,
    lst_deg: float = 270.0,
) -> AstrolabePlateGeometry:
    """Build a complete tympan and rete geometry payload for latitude ``lat_deg``."""
    if almucantar_step_deg <= 0 or 90 % almucantar_step_deg != 0:
        raise ValueError(f"almucantar_step_deg must divide 90 cleanly, got {almucantar_step_deg}")
    if azimuth_step_deg <= 0 or 360 % azimuth_step_deg != 0:
        raise ValueError(f"azimuth_step_deg must divide 360 cleanly, got {azimuth_step_deg}")

    parallels = astrolabe_parallel_radii(equator_radius=equator_radius, obliquity_deg=obliquity_deg)
    ecliptic = astrolabe_ecliptic_circle(equator_radius=equator_radius, obliquity_deg=obliquity_deg)
    horizon = astrolabe_almucantar_circle(0.0, lat_deg, equator_radius=equator_radius)
    twilight = astrolabe_almucantar_circle(-18.0, lat_deg, equator_radius=equator_radius)
    almucantars = tuple(
        astrolabe_almucantar_circle(float(a), lat_deg, equator_radius=equator_radius)
        for a in range(almucantar_step_deg, 90, almucantar_step_deg)
    )
    azimuths = tuple(
        astrolabe_azimuth_circle(float(az), lat_deg, equator_radius=equator_radius)
        for az in range(0, 180, azimuth_step_deg)
    )
    if abs(lat_deg) < 90.0 - obliquity_deg - 1e-9:
        unequal_hours = tuple(
            astrolabe_unequal_hour_circle(
                k, lat_deg=lat_deg, equator_radius=equator_radius, obliquity_deg=obliquity_deg
            )
            for k in range(1, 12)
        )
    else:
        unequal_hours = ()

    rete_stars = tuple(
        (
            st.name,
            astrolabe_rete_star_xy(
                st.ra_1551_deg,
                st.dec_1551_deg,
                equator_radius=equator_radius,
                lst_deg=lst_deg,
                obliquity_deg=obliquity_deg,
            ),
        )
        for st in LOUVAIN_ASTROLABE_STARS
    )
    return AstrolabePlateGeometry(
        lat_deg=float(lat_deg),
        equator_radius=float(equator_radius),
        obliquity_deg=float(obliquity_deg),
        parallels=parallels,
        ecliptic=ecliptic,
        horizon=horizon,
        twilight=twilight,
        almucantars=almucantars,
        azimuths=azimuths,
        unequal_hours=unequal_hours,
        rete_stars=rete_stars,
    )


# ---------------------------------------------------------------------------
# Pillar 2: Mercator (1541 / 1569) Conformal Projection, Wright (1599)
#           Meridional Parts, & Loxodrome vs. Orthodrome Navigation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MercatorIsometricLat:
    """Spherical Mercator isometric latitude ``psi = ln tan(pi/4 + phi/2)``."""

    lat_deg: float
    psi_rad: float
    meridional_parts_arcmin: float
    scale_factor: float

    def to_dict(self) -> dict[str, float]:
        return {
            "lat_deg": self.lat_deg,
            "psi_rad": self.psi_rad,
            "meridional_parts_arcmin": self.meridional_parts_arcmin,
            "scale_factor": self.scale_factor,
        }


def mercator_isometric_latitude(lat_deg: float) -> MercatorIsometricLat:
    """Compute Mercator's conformal isometric latitude in radians and equatorial arcminutes.

    Exact analytical integral ``psi(phi) = integral_0^phi sec(u) du = ln tan(pi/4 + phi/2)``,
    converted to meridional parts via ``M = (10800 / pi) * psi(phi)`` equatorial arcminutes.
    """
    if not (-90.0 < lat_deg < 90.0):
        raise ValueError(f"lat_deg must lie strictly inside (-90, 90), got {lat_deg}")
    phi = math.radians(lat_deg)
    # Mathematically identical to ln(tan(pi/4 + phi/2)) = ln(sec(phi) + tan(phi)),
    # with exact 0.0 at the Equator and bit-exact odd symmetry psi(-phi) == -psi(phi).
    psi = math.asinh(math.tan(phi))
    return MercatorIsometricLat(
        lat_deg=float(lat_deg),
        psi_rad=psi,
        meridional_parts_arcmin=psi * RAD_TO_ARCMIN,
        scale_factor=1.0 / math.cos(phi),
    )


@dataclass(frozen=True)
class WrightMeridionalRow:
    """One integer-degree row of Edward Wright's (1599) secant-sum meridional parts table."""

    lat_deg: int
    wright_parts_arcmin: float
    exact_parts_arcmin: float
    error_arcmin: float

    def to_dict(self) -> dict[str, object]:
        return {
            "lat_deg": self.lat_deg,
            "wright_parts_arcmin": self.wright_parts_arcmin,
            "exact_parts_arcmin": self.exact_parts_arcmin,
            "error_arcmin": self.error_arcmin,
        }


@dataclass(frozen=True)
class WrightMeridionalTable:
    """Edward Wright's 1599 discrete secant-sum meridional parts vs. exact Mercator integral."""

    lat_deg: float
    step_arcmin: float
    num_steps: int
    wright_parts_arcmin: float
    exact_parts_arcmin: float
    error_arcmin: float
    relative_error_ppm: float
    trapezoidal_parts_arcmin: float
    trapezoidal_error_arcmin: float
    table_by_degree: tuple[WrightMeridionalRow, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "lat_deg": self.lat_deg,
            "step_arcmin": self.step_arcmin,
            "num_steps": self.num_steps,
            "wright_parts_arcmin": self.wright_parts_arcmin,
            "exact_parts_arcmin": self.exact_parts_arcmin,
            "error_arcmin": self.error_arcmin,
            "relative_error_ppm": self.relative_error_ppm,
            "trapezoidal_parts_arcmin": self.trapezoidal_parts_arcmin,
            "trapezoidal_error_arcmin": self.trapezoidal_error_arcmin,
            "table_by_degree": [row.to_dict() for row in self.table_by_degree],
        }


def wright_meridional_parts_table(
    lat_deg: float,
    step_arcmin: float = 1.0,
) -> WrightMeridionalTable:
    """Compute Edward Wright's 1599 *Certaine Errors in Navigation* secant-sum meridional parts.

    Evaluates the right-endpoint Riemann sum ``sum_{k=1..N} delta * sec(k * delta)``
    (in equatorial arcminutes, default ``delta = 1'`` as in Wright 1599, or
    ``1/6'`` = ``10"`` as in Wright's 1610 second edition) alongside the exact
    logarithmic integral ``(10800 / pi) * ln tan(pi/4 + phi/2)`` and trapezoidal
    quadrature. At ``60° N`` with ``step_arcmin = 1.0``, Euler-Maclaurin predicts
    ``+0.5 * (sec(60°) - 1) = +0.500'`` (< ``0.6'``).
    """
    if not (-90.0 < lat_deg < 90.0):
        raise ValueError(f"lat_deg must lie strictly inside (-90, 90), got {lat_deg}")
    if step_arcmin <= 0.0:
        raise ValueError(f"step_arcmin must be positive, got {step_arcmin}")

    sign = -1.0 if lat_deg < 0.0 else 1.0
    abs_lat = abs(lat_deg)
    exact_iso = mercator_isometric_latitude(lat_deg)

    if abs_lat == 0.0:
        return WrightMeridionalTable(
            lat_deg=0.0,
            step_arcmin=float(step_arcmin),
            num_steps=0,
            wright_parts_arcmin=0.0,
            exact_parts_arcmin=0.0,
            error_arcmin=0.0,
            relative_error_ppm=0.0,
            trapezoidal_parts_arcmin=0.0,
            trapezoidal_error_arcmin=0.0,
            table_by_degree=(),
        )

    total_arcmin = abs_lat * 60.0
    n_full = int(math.floor(total_arcmin / step_arcmin + 1e-12))
    rem_arcmin = max(0.0, total_arcmin - n_full * step_arcmin)
    step_rad = math.radians(step_arcmin / 60.0)

    running_right = 0.0
    running_trap = 0.0
    prev_sec = 1.0  # sec(0) = 1
    deg_rows: list[WrightMeridionalRow] = []
    next_deg = 1

    for k in range(1, n_full + 1):
        ang_rad = k * step_rad
        sec_k = 1.0 / math.cos(ang_rad)
        running_right += step_arcmin * sec_k
        running_trap += 0.5 * step_arcmin * (prev_sec + sec_k)
        prev_sec = sec_k

        ang_deg = (k * step_arcmin) / 60.0
        if ang_deg + 1e-9 >= next_deg and next_deg <= int(math.floor(abs_lat + 1e-9)):
            row_exact = mercator_isometric_latitude(sign * next_deg).meridional_parts_arcmin
            row_wright = sign * running_right
            deg_rows.append(
                WrightMeridionalRow(
                    lat_deg=int(sign * next_deg),
                    wright_parts_arcmin=row_wright,
                    exact_parts_arcmin=row_exact,
                    error_arcmin=row_wright - row_exact,
                )
            )
            next_deg += 1

    num_steps = n_full
    if rem_arcmin > 1e-11:
        sec_end = 1.0 / math.cos(math.radians(abs_lat))
        running_right += rem_arcmin * sec_end
        running_trap += 0.5 * rem_arcmin * (prev_sec + sec_end)
        num_steps += 1

    wright_signed = sign * running_right
    trap_signed = sign * running_trap
    err = wright_signed - exact_iso.meridional_parts_arcmin
    trap_err = trap_signed - exact_iso.meridional_parts_arcmin
    rel_ppm = (
        abs(err) / abs(exact_iso.meridional_parts_arcmin) * 1e6
        if abs(exact_iso.meridional_parts_arcmin) > 1e-12
        else 0.0
    )
    return WrightMeridionalTable(
        lat_deg=float(lat_deg),
        step_arcmin=float(step_arcmin),
        num_steps=num_steps,
        wright_parts_arcmin=wright_signed,
        exact_parts_arcmin=exact_iso.meridional_parts_arcmin,
        error_arcmin=err,
        relative_error_ppm=rel_ppm,
        trapezoidal_parts_arcmin=trap_signed,
        trapezoidal_error_arcmin=trap_err,
        table_by_degree=tuple(deg_rows),
    )


@dataclass(frozen=True)
class LoxodromeCourse:
    """Exact spherical constant-bearing rhumb-line (loxodrome) course between two coordinates."""

    lat1_deg: float
    lon1_deg: float
    lat2_deg: float
    lon2_deg: float
    earth_radius_km: float
    bearing_deg: float
    distance_km: float
    distance_nm: float
    delta_lat_deg: float
    delta_lon_deg: float
    delta_psi_rad: float
    delta_meridional_parts_arcmin: float

    def to_dict(self) -> dict[str, float]:
        return {
            "lat1_deg": self.lat1_deg,
            "lon1_deg": self.lon1_deg,
            "lat2_deg": self.lat2_deg,
            "lon2_deg": self.lon2_deg,
            "earth_radius_km": self.earth_radius_km,
            "bearing_deg": self.bearing_deg,
            "distance_km": self.distance_km,
            "distance_nm": self.distance_nm,
            "delta_lat_deg": self.delta_lat_deg,
            "delta_lon_deg": self.delta_lon_deg,
            "delta_psi_rad": self.delta_psi_rad,
            "delta_meridional_parts_arcmin": self.delta_meridional_parts_arcmin,
        }


def loxodrome_course(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    earth_radius_km: float = EARTH_MEAN_RADIUS_KM,
) -> LoxodromeCourse:
    """Compute exact spherical loxodrome (rhumb-line) constant bearing and distance.

    Uses shortest longitude difference ``signed_diff(lon2, lon1)`` across the
    antimeridian and exact isometric latitude difference ``Delta psi = psi(lat2) - psi(lat1)``:
    - ``bearing = norm360(atan2(Delta lon_rad, Delta psi))``
    - ``q = Delta lat_rad / Delta psi`` (or ``cos(lat1)`` along a parallel)
    - ``distance = R * hypot(Delta lat_rad, q * Delta lon_rad)``
    """
    if not (-90.0 < lat1 < 90.0) or not (-90.0 < lat2 < 90.0):
        raise ValueError(f"Latitudes must lie strictly inside (-90, 90), got ({lat1}, {lat2})")
    if earth_radius_km <= 0.0:
        raise ValueError(f"earth_radius_km must be positive, got {earth_radius_km}")

    iso1 = mercator_isometric_latitude(lat1)
    iso2 = mercator_isometric_latitude(lat2)
    dlat_deg = lat2 - lat1
    dlon_deg = signed_diff(lon2, lon1)
    dlat_rad = math.radians(dlat_deg)
    dlon_rad = math.radians(dlon_deg)
    dpsi = iso2.psi_rad - iso1.psi_rad

    if abs(dlat_rad) < 1e-15 and abs(dlon_rad) < 1e-15:
        bearing = 0.0
        dist_km = 0.0
    else:
        bearing = norm360(math.degrees(math.atan2(dlon_rad, dpsi)))
        q = (dlat_rad / dpsi) if abs(dpsi) > 1e-12 else math.cos(math.radians(lat1))
        dist_km = earth_radius_km * math.hypot(dlat_rad, q * dlon_rad)

    return LoxodromeCourse(
        lat1_deg=float(lat1),
        lon1_deg=float(lon1),
        lat2_deg=float(lat2),
        lon2_deg=float(lon2),
        earth_radius_km=float(earth_radius_km),
        bearing_deg=bearing,
        distance_km=dist_km,
        distance_nm=dist_km / NAUTICAL_MILE_KM,
        delta_lat_deg=dlat_deg,
        delta_lon_deg=dlon_deg,
        delta_psi_rad=dpsi,
        delta_meridional_parts_arcmin=iso2.meridional_parts_arcmin - iso1.meridional_parts_arcmin,
    )


@dataclass(frozen=True)
class OrthodromeCourse:
    """Spherical great-circle (orthodrome) course paired with exact rhumb-line excess."""

    lat1_deg: float
    lon1_deg: float
    lat2_deg: float
    lon2_deg: float
    earth_radius_km: float
    initial_bearing_deg: float
    final_bearing_deg: float
    bearing_change_deg: float
    central_angle_deg: float
    distance_km: float
    distance_nm: float
    loxodrome_bearing_deg: float
    loxodrome_distance_km: float
    rhumb_excess_km: float
    rhumb_excess_pct: float

    def to_dict(self) -> dict[str, float]:
        return {
            "lat1_deg": self.lat1_deg,
            "lon1_deg": self.lon1_deg,
            "lat2_deg": self.lat2_deg,
            "lon2_deg": self.lon2_deg,
            "earth_radius_km": self.earth_radius_km,
            "initial_bearing_deg": self.initial_bearing_deg,
            "final_bearing_deg": self.final_bearing_deg,
            "bearing_change_deg": self.bearing_change_deg,
            "central_angle_deg": self.central_angle_deg,
            "distance_km": self.distance_km,
            "distance_nm": self.distance_nm,
            "loxodrome_bearing_deg": self.loxodrome_bearing_deg,
            "loxodrome_distance_km": self.loxodrome_distance_km,
            "rhumb_excess_km": self.rhumb_excess_km,
            "rhumb_excess_pct": self.rhumb_excess_pct,
        }


def orthodrome_course(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    earth_radius_km: float = EARTH_MEAN_RADIUS_KM,
) -> OrthodromeCourse:
    """Compute spherical great-circle (orthodrome) bearings, distance, and rhumb-line excess."""
    if not (-90.0 < lat1 < 90.0) or not (-90.0 < lat2 < 90.0):
        raise ValueError(f"Latitudes must lie strictly inside (-90, 90), got ({lat1}, {lat2})")
    if earth_radius_km <= 0.0:
        raise ValueError(f"earth_radius_km must be positive, got {earth_radius_km}")

    lox = loxodrome_course(lat1, lon1, lat2, lon2, earth_radius_km=earth_radius_km)

    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dl = math.radians(signed_diff(lon2, lon1))

    y_init = math.sin(dl) * math.cos(p2)
    x_init = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    cos_sig = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)
    sin_sig = math.hypot(y_init, x_init)
    sigma = math.atan2(sin_sig, cos_sig)

    if sigma < 1e-15:
        init_b = 0.0
        final_b = 0.0
    else:
        init_b = norm360(math.degrees(math.atan2(y_init, x_init)))
        y_back = math.sin(-dl) * math.cos(p1)
        x_back = math.cos(p2) * math.sin(p1) - math.sin(p2) * math.cos(p1) * math.cos(dl)
        final_b = norm360(math.degrees(math.atan2(y_back, x_back)) + 180.0)

    dist_km = earth_radius_km * sigma
    excess_km = max(0.0, lox.distance_km - dist_km)
    excess_pct = (100.0 * excess_km / dist_km) if dist_km > 1e-12 else 0.0
    bearing_change = signed_diff(final_b, init_b)

    return OrthodromeCourse(
        lat1_deg=float(lat1),
        lon1_deg=float(lon1),
        lat2_deg=float(lat2),
        lon2_deg=float(lon2),
        earth_radius_km=float(earth_radius_km),
        initial_bearing_deg=init_b,
        final_bearing_deg=final_b,
        bearing_change_deg=bearing_change,
        central_angle_deg=math.degrees(sigma),
        distance_km=dist_km,
        distance_nm=dist_km / NAUTICAL_MILE_KM,
        loxodrome_bearing_deg=lox.bearing_deg,
        loxodrome_distance_km=lox.distance_km,
        rhumb_excess_km=excess_km,
        rhumb_excess_pct=excess_pct,
    )


# ---------------------------------------------------------------------------
# Pillar 3: Mercator's 1569 Chronologia Historical Eclipse Synchronisms
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ChronologiaEclipseSpec:
    """One canonical historical eclipse anchoring Ptolemy's *Almagest* and Mercator's 1569 *Chronologia*."""

    key: str
    name: str
    kind: str  # "lunar" | "solar"
    year: int  # astronomical year (1 BCE = 0, 721 BCE = -720)
    month: int
    day: int
    approx_hour_ut: float
    calendar: str
    place: str
    observer_lat: float
    observer_lon: float
    primary_source: str
    era_anchor: str
    historical_note: str

    @property
    def jd_approx(self) -> float:
        return julday(self.year, self.month, self.day, self.approx_hour_ut, calendar=self.calendar)

    def to_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "name": self.name,
            "kind": self.kind,
            "year": self.year,
            "month": self.month,
            "day": self.day,
            "approx_hour_ut": self.approx_hour_ut,
            "calendar": self.calendar,
            "jd_approx": self.jd_approx,
            "place": self.place,
            "observer_lat": self.observer_lat,
            "observer_lon": self.observer_lon,
            "primary_source": self.primary_source,
            "era_anchor": self.era_anchor,
            "historical_note": self.historical_note,
        }


CHRONOLOGIA_ECLIPSE_BENCHMARKS: tuple[ChronologiaEclipseSpec, ...] = (
    ChronologiaEclipseSpec(
        key="mardokempados_721bc",
        name="Mardokempados Year 1 Lunar Eclipse (Babylon)",
        kind="lunar",
        year=-720,
        month=3,
        day=19,
        approx_hour_ut=18.5,
        calendar="julian",
        place="Babylon",
        observer_lat=32.54,
        observer_lon=44.42,
        primary_source="Ptolemy, Almagest IV.6; Mercator, Chronologia (Cologne 1569), PDF p. 42",
        era_anchor="Nabonassar Year 27, Thoth 29/30 (Mardokempados Year 1)",
        historical_note=(
            "Earliest Babylonian lunar eclipse used in Ptolemy's lunar anomaly derivation "
            "and Mercator's primary anchor tying Nabonassar Year 1 to sacred and Greek history."
        ),
    ),
    ChronologiaEclipseSpec(
        key="thales_585bc",
        name="Eclipse of Thales / Battle of the Halys (Solar)",
        kind="solar",
        year=-584,
        month=5,
        day=28,
        approx_hour_ut=15.0,
        calendar="julian",
        place="Halys / Central Anatolia",
        observer_lat=39.00,
        observer_lon=34.00,
        primary_source="Herodotus I.74; Pliny NH II.53; Mercator, Chronologia (Cologne 1569)",
        era_anchor="Nabonassar Year 163 / Olympiad 48.4 (Medes vs. Lydians)",
        historical_note=(
            "Late-afternoon near-total/total solar eclipse in Anatolia halting the battle "
            "between Alyattes and Cyaxares; canonical benchmark of classical Greek chronology."
        ),
    ),
    ChronologiaEclipseSpec(
        key="darius_491bc",
        name="Darius I Hystaspis Year 31 Lunar Eclipse (Babylon)",
        kind="lunar",
        year=-490,
        month=4,
        day=25,
        approx_hour_ut=19.5,
        calendar="julian",
        place="Babylon",
        observer_lat=32.54,
        observer_lon=44.42,
        primary_source="Ptolemy, Almagest IV.9; Mercator, Chronologia (Cologne 1569), PDF p. 42",
        era_anchor="Nabonassar Year 257, Tybi 3/4 (Darius I Year 31)",
        historical_note=(
            "Shallow southern partial lunar eclipse (~2 digits) observed at Babylon "
            "shortly before Marathon; cited explicitly in Mercator's summary basis."
        ),
    ),
    ChronologiaEclipseSpec(
        key="thucydides_431bc",
        name="Thucydides Peloponnesian War Year 1 Solar Eclipse (Athens)",
        kind="solar",
        year=-430,
        month=8,
        day=3,
        approx_hour_ut=15.0,
        calendar="julian",
        place="Athens",
        observer_lat=37.98,
        observer_lon=23.73,
        primary_source="Thucydides II.28; Mercator, Chronologia (Cologne 1569)",
        era_anchor="Olympiad 87.2 (First Summer of the Peloponnesian War)",
        historical_note=(
            "Deep afternoon annular/partial eclipse at Athens (~88% magnitude); Thucydides "
            "notes the Sun became crescent-shaped and bright stars became visible."
        ),
    ),
    ChronologiaEclipseSpec(
        key="arbela_331bc",
        name="Arbela / Gaugamela Alexander Lunar Eclipse",
        kind="lunar",
        year=-330,
        month=9,
        day=20,
        approx_hour_ut=18.5,
        calendar="julian",
        place="Arbela (Erbil)",
        observer_lat=36.19,
        observer_lon=44.01,
        primary_source="Ptolemy, Geography I.4; Plutarch, Alexander 31; Mercator, Chronologia (1569)",
        era_anchor="Nabonassar Year 417 / 11 days before the Battle of Gaugamela",
        historical_note=(
            "Total lunar eclipse observed simultaneously in Mesopotamia and Carthage/Sicily; "
            "used by Ptolemy for terrestrial longitude difference and by Mercator for Alexander's reign."
        ),
    ),
    ChronologiaEclipseSpec(
        key="hipparchus_141bc",
        name="Hipparchus Rhodes Lunar Eclipse (Almagest VI.5)",
        kind="lunar",
        year=-140,
        month=1,
        day=27,
        approx_hour_ut=20.0,
        calendar="julian",
        place="Rhodes",
        observer_lat=36.43,
        observer_lon=28.22,
        primary_source="Ptolemy, Almagest VI.5 (Hipparchus observation at Rhodes)",
        era_anchor="Callippic Period III, Year 37, Tybi 2/3",
        historical_note=(
            "Partial lunar eclipse (~3 digits from the south) recorded by Hipparchus at Rhodes "
            "and paired with the Babylon eclipse of -720 to determine lunar shadow radii."
        ),
    ),
    ChronologiaEclipseSpec(
        key="phlegon_ad29",
        name="Phlegon of Tralles Olympiad 202 Solar Eclipse (Bithynia)",
        kind="solar",
        year=29,
        month=11,
        day=24,
        approx_hour_ut=9.0,
        calendar="julian",
        place="Nicaea / Bithynia",
        observer_lat=40.43,
        observer_lon=29.72,
        primary_source=(
            "Phlegon of Tralles (Eusebius, Chronicon Ol. 202); "
            "Mercator, Chronologia (Cologne 1569), De Tempore Passionis PDF pp. 87-91"
        ),
        era_anchor="Olympiad 202 / Tiberius Year 16",
        historical_note=(
            "Near-central total solar eclipse across Bithynia (~99.9% magnitude at Nicaea) "
            "debated in Mercator's 1569 chronology of the Passion."
        ),
    ),
    ChronologiaEclipseSpec(
        key="jerusalem_ad33",
        name="Jerusalem Nisan 14 Lunar Eclipse (AD 33 April 3)",
        kind="lunar",
        year=33,
        month=4,
        day=3,
        approx_hour_ut=15.0,
        calendar="julian",
        place="Jerusalem",
        observer_lat=31.78,
        observer_lon=35.22,
        primary_source="Mercator, Chronologia (Cologne 1569), De Tempore Passionis PDF pp. 87-91",
        era_anchor="Tiberius Year 19 / Nisan 14 Paschal Full Moon",
        historical_note=(
            "Partial umbral lunar eclipse (~0.58 magnitude) whose maximum occurred shortly "
            "before Jerusalem moonrise; the Moon rose partially eclipsed above the eastern horizon."
        ),
    ),
    ChronologiaEclipseSpec(
        key="hadrian_ad136",
        name="Ptolemy Hadrian Year 20 Lunar Eclipse (Alexandria)",
        kind="lunar",
        year=136,
        month=3,
        day=6,
        approx_hour_ut=1.5,
        calendar="julian",
        place="Alexandria",
        observer_lat=31.20,
        observer_lon=29.92,
        primary_source="Ptolemy, Almagest IV.6; Mercator, Chronologia (Cologne 1569), PDF p. 42",
        era_anchor="Nabonassar Year 883, Pharmouthi 19/20 (Hadrian Year 20)",
        historical_note=(
            "Third of Ptolemy's own Alexandrian lunar eclipse trio (half-diameter from the north) "
            "used to verify the lunar anomaly and anchor Roman imperial regnal chronology."
        ),
    ),
    ChronologiaEclipseSpec(
        key="theon_ad364",
        name="Theon of Alexandria Eyewitness Solar Eclipse (AD 364 June 16)",
        kind="solar",
        year=364,
        month=6,
        day=16,
        approx_hour_ut=13.5,
        calendar="julian",
        place="Alexandria",
        observer_lat=31.20,
        observer_lon=29.92,
        primary_source="Theon of Alexandria, Commentary on Almagest VI (Basel 1538, pp. 332-335)",
        era_anchor="Era of Nabonassar Year 1112 / Era of Diocletian Year 80, Payni 22",
        historical_note=(
            "Afternoon partial solar eclipse (~0.35 magnitude) explicitly observed and calculated "
            "step-by-step by Theon at Alexandria using both the Almagest and Handy Tables."
        ),
    ),
)

_BENCHMARK_BY_KEY: dict[str, ChronologiaEclipseSpec] = {
    b.key: b for b in CHRONOLOGIA_ECLIPSE_BENCHMARKS
}


def get_chronologia_benchmark(key: str) -> ChronologiaEclipseSpec:
    """Look up a canonical *Chronologia* eclipse benchmark by key."""
    if key not in _BENCHMARK_BY_KEY:
        valid = ", ".join(sorted(_BENCHMARK_BY_KEY))
        raise KeyError(f"Unknown Chronologia eclipse benchmark {key!r}; valid keys: {valid}")
    return _BENCHMARK_BY_KEY[key]


def _local_body_altitude(
    jd_ut: float,
    body_id: int,
    observer_lat: float,
    observer_lon: float,
) -> float:
    """Compute geocentric local altitude (degrees) of Sun or Moon at (jd_ut, lat, lon)."""
    eq_flag = _ephe_flag() | swe.FLG_EQUATORIAL
    res, _ = swe.calc_ut(jd_ut, body_id, eq_flag)
    ra_deg = float(res[0])
    dec_rad = math.radians(float(res[1]))
    lst_deg = norm360(float(swe.sidtime(jd_ut)) * 15.0 + observer_lon)
    ha_rad = math.radians(lst_deg - ra_deg)
    phi_rad = math.radians(observer_lat)
    sin_alt = (
        math.sin(phi_rad) * math.sin(dec_rad)
        + math.cos(phi_rad) * math.cos(dec_rad) * math.cos(ha_rad)
    )
    return math.degrees(math.asin(_clamp(sin_alt, -1.0, 1.0)))


def _eclipse_type_from_flag(ret_flag: int) -> str:
    if ret_flag & swe.ECL_ANNULAR_TOTAL:
        return "hybrid"
    if ret_flag & swe.ECL_TOTAL:
        return "total"
    if ret_flag & swe.ECL_ANNULAR:
        return "annular"
    if ret_flag & swe.ECL_PARTIAL:
        return "partial"
    if ret_flag & swe.ECL_PENUMBRAL:
        return "penumbral"
    return "none"


@dataclass(frozen=True)
class EclipseAuditResult:
    """Astronomical syzygy, node-proximity, parallax, magnitude, and local-visibility audit."""

    kind: str
    jd_syzygy_ut: float
    date_syzygy_ut: str
    jd_greatest_ut: float
    date_greatest_ut: str
    sun_lon_deg: float
    moon_lon_deg: float
    moon_lat_deg: float
    syzygy_residual_deg: float
    mean_node_lon_deg: float
    node_distance_deg: float
    within_eclipse_limit: bool
    lunar_horizontal_parallax_deg: float
    topocentric_parallax_alt_deg: float
    magnitude: float
    penumbral_magnitude: Optional[float]
    solar_obscuration_fraction: Optional[float]
    eclipse_type: str
    global_eclipse_occurred: bool
    observer_lat: float
    observer_lon: float
    local_altitude_syzygy_deg: float
    local_altitude_greatest_deg: float
    local_max_altitude_during_eclipse_deg: float
    locally_visible: bool
    nabonassar_year: int
    nabonassar_str: str
    benchmark_key: Optional[str] = None

    def to_dict(self) -> dict[str, object]:
        return {
            "benchmark_key": self.benchmark_key,
            "kind": self.kind,
            "jd_syzygy_ut": self.jd_syzygy_ut,
            "date_syzygy_ut": self.date_syzygy_ut,
            "jd_greatest_ut": self.jd_greatest_ut,
            "date_greatest_ut": self.date_greatest_ut,
            "sun_lon_deg": self.sun_lon_deg,
            "moon_lon_deg": self.moon_lon_deg,
            "moon_lat_deg": self.moon_lat_deg,
            "syzygy_residual_deg": self.syzygy_residual_deg,
            "mean_node_lon_deg": self.mean_node_lon_deg,
            "node_distance_deg": self.node_distance_deg,
            "within_eclipse_limit": self.within_eclipse_limit,
            "lunar_horizontal_parallax_deg": self.lunar_horizontal_parallax_deg,
            "topocentric_parallax_alt_deg": self.topocentric_parallax_alt_deg,
            "magnitude": self.magnitude,
            "penumbral_magnitude": self.penumbral_magnitude,
            "solar_obscuration_fraction": self.solar_obscuration_fraction,
            "eclipse_type": self.eclipse_type,
            "global_eclipse_occurred": self.global_eclipse_occurred,
            "observer_lat": self.observer_lat,
            "observer_lon": self.observer_lon,
            "local_altitude_syzygy_deg": self.local_altitude_syzygy_deg,
            "local_altitude_greatest_deg": self.local_altitude_greatest_deg,
            "local_max_altitude_during_eclipse_deg": self.local_max_altitude_during_eclipse_deg,
            "locally_visible": self.locally_visible,
            "nabonassar_year": self.nabonassar_year,
            "nabonassar_str": self.nabonassar_str,
        }


def audit_historical_eclipse(
    jd_approx: float,
    kind: str = "lunar",
    observer_lat: float = 31.20,
    observer_lon: float = 29.92,
    *,
    benchmark_key: Optional[str] = None,
) -> EclipseAuditResult:
    """Solve exact syzygy and audit lunar/solar eclipse geometry and local visibility.

    Parameters
    ----------
    jd_approx:
        Approximate Julian Day UT within ~10 days of the target New or Full Moon.
    kind:
        ``"lunar"`` (opposition, 180°) or ``"solar"`` (conjunction, 0°).
    observer_lat, observer_lon:
        Observer geographic coordinates in degrees (North positive, East positive).
        Defaults to Alexandria (``31.20° N, 29.92° E``).
    benchmark_key:
        Optional identifier when called for a curated ``CHRONOLOGIA_ECLIPSE_BENCHMARKS`` entry.
    """
    k = kind.lower()
    if k not in ("lunar", "solar"):
        raise ValueError(f"kind must be 'lunar' or 'solar', got {kind!r}")
    if not (-90.0 <= observer_lat <= 90.0):
        raise ValueError(f"observer_lat must lie in [-90, 90], got {observer_lat}")
    if not (-180.0 <= observer_lon <= 180.0):
        raise ValueError(f"observer_lon must lie in [-180, 180], got {observer_lon}")

    target_elong = 180.0 if k == "lunar" else 0.0
    jd = float(jd_approx)
    for _ in range(30):
        sun = planet_state(jd, "Sun", zodiac="tropical")
        moon = planet_state(jd, "Moon", zodiac="tropical")
        diff = signed_diff(norm360(moon.lon - sun.lon), target_elong)
        rel_speed = moon.speed - sun.speed
        if abs(rel_speed) < 1.0:
            rel_speed = 12.19
        jd -= diff / rel_speed
        if abs(diff) < 1e-8:
            break

    sun = planet_state(jd, "Sun", zodiac="tropical")
    moon = planet_state(jd, "Moon", zodiac="tropical")
    node = planet_state(jd, "MeanNode", zodiac="tropical")
    syz_res = abs(signed_diff(norm360(moon.lon - sun.lon), target_elong))

    d_asc = abs(signed_diff(moon.lon, node.lon))
    d_desc = abs(signed_diff(moon.lon, norm360(node.lon + 180.0)))
    node_dist = min(d_asc, d_desc)
    limit = LUNAR_ECLIPSE_NODE_LIMIT_DEG if k == "lunar" else SOLAR_ECLIPSE_NODE_LIMIT_DEG
    within_limit = node_dist < limit

    # Exact lunar horizontal equatorial parallax from Swiss Ephemeris Earth-Moon distance
    ephe_flag = _ephe_flag()
    moon_raw, _ = swe.calc_ut(jd, swe.MOON, ephe_flag)
    moon_dist_km = float(moon_raw[2]) * AU_KM
    lunar_hp_deg = math.degrees(math.asin(_clamp(EARTH_EQUATORIAL_RADIUS_KM / moon_dist_km, 0.0, 1.0)))

    body_id = swe.MOON if k == "lunar" else swe.SUN
    alt_syz = _local_body_altitude(jd, body_id, observer_lat, observer_lon)

    ecl_flag = swe.FLG_SWIEPH if (ephe_flag & swe.FLG_SWIEPH) else swe.FLG_MOSEPH
    geopos = (float(observer_lon), float(observer_lat), 0.0)

    jd_greatest = jd
    magnitude = 0.0
    penumbral_mag: Optional[float] = None
    solar_obsc: Optional[float] = None
    eclipse_type = "none"
    global_occurred = False
    alt_greatest = alt_syz
    alt_max_during = alt_syz
    locally_visible = False

    if k == "lunar":
        ret_when, tret = swe.lun_eclipse_when(jd - 1.0, ecl_flag)
        if abs(float(tret[0]) - jd) <= 1.0:
            global_occurred = True
            jd_greatest = float(tret[0])
            eclipse_type = _eclipse_type_from_flag(int(ret_when))
            _, attr_max = swe.lun_eclipse_how(jd_greatest, geopos, ecl_flag)
            magnitude = max(0.0, float(attr_max[0]))
            penumbral_mag = max(0.0, float(attr_max[1]))
            alt_greatest = float(attr_max[5])

            # Check altitude across umbral contacts (U1 = tret[2], max = tret[0], U4 = tret[3])
            # or penumbral contacts (P1 = tret[6], P4 = tret[7]) if penumbral-only.
            contact_alts = [alt_greatest]
            for c_idx in (2, 3) if magnitude > 0.0 else (6, 7):
                t_c = float(tret[c_idx])
                if t_c > 0.0 and abs(t_c - jd_greatest) < 0.5:
                    _, attr_c = swe.lun_eclipse_how(t_c, geopos, ecl_flag)
                    contact_alts.append(float(attr_c[5]))
            alt_max_during = max(contact_alts)
            locally_visible = (magnitude > 0.0 or (penumbral_mag or 0.0) > 0.0) and (
                alt_max_during > -0.833
            )
    else:
        ret_glob, tret_glob = swe.sol_eclipse_when_glob(jd - 1.0, ecl_flag)
        if abs(float(tret_glob[0]) - jd) <= 1.0:
            global_occurred = True
            jd_greatest = float(tret_glob[0])
            alt_greatest = _local_body_altitude(jd_greatest, swe.SUN, observer_lat, observer_lon)
            alt_max_during = alt_greatest
            ret_loc, tret_loc, attr_loc = swe.sol_eclipse_when_loc(jd - 1.0, geopos, ecl_flag)
            if abs(float(tret_loc[0]) - jd) <= 1.0:
                jd_greatest = float(tret_loc[0])
                eclipse_type = _eclipse_type_from_flag(int(ret_loc))
                magnitude = max(0.0, float(attr_loc[0]))
                solar_obsc = max(0.0, float(attr_loc[2]))
                alt_greatest = float(attr_loc[5])
                alt_max_during = alt_greatest
                locally_visible = magnitude > 0.0 and alt_greatest > -0.833
            else:
                eclipse_type = "none"
                magnitude = 0.0
                solar_obsc = 0.0
                locally_visible = False

    topo_parallax_alt = -lunar_hp_deg * math.cos(math.radians(alt_greatest))
    nab = jd_to_nabonassar(jd)

    return EclipseAuditResult(
        kind=k,
        jd_syzygy_ut=jd,
        date_syzygy_ut=format_jd(jd, calendar="historical"),
        jd_greatest_ut=jd_greatest,
        date_greatest_ut=format_jd(jd_greatest, calendar="historical"),
        sun_lon_deg=sun.lon,
        moon_lon_deg=moon.lon,
        moon_lat_deg=moon.lat,
        syzygy_residual_deg=syz_res,
        mean_node_lon_deg=node.lon,
        node_distance_deg=node_dist,
        within_eclipse_limit=within_limit,
        lunar_horizontal_parallax_deg=lunar_hp_deg,
        topocentric_parallax_alt_deg=topo_parallax_alt,
        magnitude=magnitude,
        penumbral_magnitude=penumbral_mag,
        solar_obscuration_fraction=solar_obsc,
        eclipse_type=eclipse_type,
        global_eclipse_occurred=global_occurred,
        observer_lat=float(observer_lat),
        observer_lon=float(observer_lon),
        local_altitude_syzygy_deg=alt_syz,
        local_altitude_greatest_deg=alt_greatest,
        local_max_altitude_during_eclipse_deg=alt_max_during,
        locally_visible=locally_visible,
        nabonassar_year=nab.year,
        nabonassar_str=nab.format(),
        benchmark_key=benchmark_key,
    )


def audit_chronologia_benchmark(key: str) -> EclipseAuditResult:
    """Audit one canonical benchmark eclipse from ``CHRONOLOGIA_ECLIPSE_BENCHMARKS``."""
    spec = get_chronologia_benchmark(key)
    return audit_historical_eclipse(
        spec.jd_approx,
        kind=spec.kind,
        observer_lat=spec.observer_lat,
        observer_lon=spec.observer_lon,
        benchmark_key=spec.key,
    )


def audit_all_chronologia_benchmarks() -> list[EclipseAuditResult]:
    """Audit all 10 canonical *Almagest* / Mercator 1569 *Chronologia* eclipse benchmarks."""
    return [audit_chronologia_benchmark(spec.key) for spec in CHRONOLOGIA_ECLIPSE_BENCHMARKS]


__all__ = [
    # Constants
    "AU_KM",
    "CHRONOLOGIA_ECLIPSE_BENCHMARKS",
    "EARTH_EQUATORIAL_RADIUS_KM",
    "EARTH_MEAN_RADIUS_KM",
    "LOUVAIN_ASTROLABE_STARS",
    "LUNAR_ECLIPSE_NODE_LIMIT_DEG",
    "NAUTICAL_MILE_KM",
    "PTOLEMY_PLANISPHAERIUM_OBLIQUITY_DEG",
    "RAD_TO_ARCMIN",
    "RENAISSANCE_OBLIQUITY_DEG",
    "SOLAR_ECLIPSE_NODE_LIMIT_DEG",
    # Pillar 1: Stereographic Planispheric Astrolabe Geometry
    "AstrolabeAlmucantarCircle",
    "AstrolabeAzimuthCircle",
    "AstrolabeEclipticCircle",
    "AstrolabeParallelRadii",
    "AstrolabePlateGeometry",
    "AstrolabeRetePoint",
    "AstrolabeStarSpec",
    "AstrolabeUnequalHourCircle",
    "astrolabe_almucantar_circle",
    "astrolabe_azimuth_circle",
    "astrolabe_declination_radius",
    "astrolabe_ecliptic_circle",
    "astrolabe_parallel_radii",
    "astrolabe_plate_geometry",
    "astrolabe_rete_star_xy",
    "astrolabe_unequal_hour_circle",
    # Pillar 2: Mercator Conformal Projection, Wright Meridional Parts, Loxodrome vs. Orthodrome
    "LoxodromeCourse",
    "MercatorIsometricLat",
    "OrthodromeCourse",
    "WrightMeridionalRow",
    "WrightMeridionalTable",
    "loxodrome_course",
    "mercator_isometric_latitude",
    "orthodrome_course",
    "wright_meridional_parts_table",
    # Pillar 3: Mercator 1569 Chronologia Eclipse Synchronisms
    "ChronologiaEclipseSpec",
    "EclipseAuditResult",
    "audit_all_chronologia_benchmarks",
    "audit_chronologia_benchmark",
    "audit_historical_eclipse",
    "get_chronologia_benchmark",
]
