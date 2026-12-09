"""Copernican-Maragha Tusi-couple libration, Giordano Bruno's infinite-worlds optics
vs. Tycho Brahe's giant-star paradox, and Galileo Galilei's 1610 *Sidereus Nuncius*
lunar mountain geometry and Medicean satellites (Io, Europa, Ganymede, Callisto).

Pure-Python closed-form kinematics, photometry, and celestial mechanics with zero
external ephemeris-file requirement, structured so every model can be verified
analytically and mirrored to full floating-point parity in browser tools:

1. **Copernicus *De revolutionibus* III.4 / Nasir al-Din al-Tusi Double-Epicycle
   Rectilinear Libration:**
   - ``tusi_couple_state`` & ``verify_tusi_couple_exactness``: models two circles of
     radii ``(r1, r2)`` rotating at angular rates ``(+omega, -2*omega)`` (inner circle
     rotating at ``-2*theta`` relative to the deferent arm at ``+theta``, hence
     absolute arm angle ``-theta``). When ``r1 == r2 == r``, proves identically that
     ``x(theta) = 2*r*cos(theta)`` and lateral ``y(theta) == 0`` (``< 1e-15`` across
     a full ``360 deg`` sweep); when ``r1 != r2``, traces the generalized Copernicus
     III.4 ellipse with semi-axes ``a = r1 + r2`` and ``b = |r1 - r2|``.
   - ``copernicus_obliquity_libration``: evaluates Copernicus's *De revolutionibus*
     III.4 / III.10 obliquity libration between ``23 deg 28'`` and ``23 deg 52'``
     (mean ``23 deg 40'``, half-amplitude ``12'`` = ``2r``).

2. **Giordano Bruno (*De immenso*, 1591) vs. Tycho Brahe's Giant-Star Paradox &
   Exoplanet Optical Visibility:**
   - ``tycho_star_diameter_paradox``: given Tycho Brahe's maximum undetected annual
     stellar parallax ``pi_max`` (canonically ``60"`` = ``1'``) and pre-telescopic
     apparent stellar diameter ``theta_app`` (``120"`` = ``2'`` for 1st-magnitude
     stars before Galileo identified ocular irradiation), computes the minimum
     heliocentric distance ``D_au = 1 / sin(pi_max)`` (``>= 3,437.75 AU``) and the
     implied physical star radius ``R_star_au = D_au * tan(theta_app / 2)``
     (``>= 1.0 AU``, larger than the entire Copernican Earth-Sun orbit), alongside
     Galileo's irradiation-stripped resolution (``~5"`` telescopic disk) and modern
     sub-milliarcsecond stellar disks.
   - ``lambert_phase_function`` & ``bruno_exoplanet_visibility``: models Bruno's
     physical distinction between self-luminous *soles* and dark reflecting *terrae*
     orbiting distant suns (*De immenso* I, III-V; *Camoeracensis acrotismus* LXVI).
     Computes maximum angular separation ``theta_sep_arcsec = a_planet_au / D_pc``
     (exact ``atan(a_au / D_au)``), Lambertian reflected-to-stellar flux contrast
     ``(R_p / a_p)^2 * A_g * Phi(alpha)``, magnitude contrast ``Delta m``, true
     stellar angular diameter, and glare-merging thresholds proving that Earth-like
     *terrae* around distant suns are optically merged into stellar glare and
     invisible to the naked eye.

3. **Galileo Galilei (*Sidereus Nuncius*, Venice 1610) Lunar Mountain Height &
   Medicean Stars (Io, Europa, Ganymede, Callisto):**
   - ``galileo_lunar_mountain_height``: exact Pythagorean secant-tangent theorem
     from *Sidereus Nuncius* fol. 13v-14r (``(R + H)^2 = R^2 + d^2 =>
     H = sqrt(R^2 + d^2) - R``). For Galileo's quadrature observation of sunlit
     peaks ``d = (1/20) * D_moon = (1/10) * R_moon`` (``100`` Italian miles for
     ``CF = 2,000`` and ``CE = 1,000`` Italian miles), computes ``H = 4.987562``
     Italian miles (Galileo's *"plusquam quatuor milliaria"*, nearly 5x terrestrial
     Apennine heights) as well as the IAU modern lunar scale (``R_moon = 1737.4 km``).
   - ``medicean_moons_elongations`` & ``SIDEREUS_NUNCIUS_1610_LOG`` &
     ``audit_sidereus_nuncius_log``: analytical J2000-anchored Galilean satellite
     model (Meeus, *Astronomical Algorithms*, 2nd ed., Ch. 43, pp. 301-304,
     incorporating mutual perturbations and the ``lambda_1 - 3*lambda_2 + 2*lambda_3
     = 180 deg`` Laplace resonance), projecting apparent East (``-``) / West (``+``)
     elongations in Jupiter equatorial radii ``R_J`` and arcminutes/arcseconds,
     transits (``|x| < 1 R_J``, ``z > 0``), and occultations (``|x| < 1 R_J``,
     ``z < 0``). Reproduces Galileo's historic 7-15 January 1610 Padua observations
     from the 1610 Venice first edition (fols. 17r-19r).

Primary and scholarly references:
- Nasir al-Din al-Tusi (1261), *al-Tadhkira fi 'ilm al-hay'a* II.11; and *Tahrir
  al-Majisti* (Maragha Ilkhanid tradition; cf. Lohr 2025, Bardi 2018).
- Nicolaus Copernicus (1543), *De revolutionibus orbium coelestium* (Nuremberg:
  Petreius), Book III, Ch. 4 & 10.
- Giordano Bruno (1584), *La cena de le ceneri* (London); (1588), *Camoeracensis
  acrotismus* LXVI; (1591), *De innumerabilibus, immenso et infigurabili*
  (Frankfurt; ed. F. Fiorentino, *Opera Latine Conscripta* I.1-I.2, Naples,
  1879-1884), Books I, III-V.
- Tycho Brahe (1596), *Epistolae astronomicae* (Uraniborg); (1602), *Astronomiae
  instauratae progymnasmata* (Prague).
- Galileo Galilei (1610), *Sidereus Nuncius* (Venice: Thomas Baglioni), fols.
  13v-14r and 17r-19r; (1632), *Dialogo sopra i due massimi sistemi del mondo*
  (Florence), Day III.
- Jean Meeus (1998), *Astronomical Algorithms*, 2nd ed., Ch. 43-44, pp. 301-315.
- Dario Tessicini (2024), "Questioning Copernicus: cosmological principles on the
  eve of the Scientific Revolution," *J. Phys.: Conf. Ser.* 2877, 012096.
- Unsal Cimen (2024), "Copernicus and Copernicans: Galileo, Kepler, Bruno,"
  *Studia Historiae Scientiarum* 23, 131-153.
- Pietro Daniel Omodeo (2014), *Copernicus in the Cultural Debates of the
  Renaissance* (Leiden: Brill).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from .core import norm360, signed_diff
from .mercator import AU_KM as _AU_KM

# ---------------------------------------------------------------------------
# Fundamental astronomical, historical, and optical constants
# ---------------------------------------------------------------------------

JUPITER_EQUATORIAL_RADIUS_KM: float = 71_492.0
"""IAU equatorial radius of Jupiter in kilometers."""

JUPITER_FLATTENING: float = 0.06487
"""IAU geometric flattening (R_eq - R_pol) / R_eq of Jupiter."""

_JUPITER_POLAR_RATIO: float = 1.0 - JUPITER_FLATTENING

MOON_IAU_RADIUS_KM: float = 1_737.4
"""IAU volumetric mean radius of the Moon in kilometers."""

GALILEO_MOON_RADIUS_ITALIAN_MILES: float = 1_000.0
"""Galileo's lunar semidiameter CE = 1,000 Italian miles (*Sidereus Nuncius* fol. 13v)."""

ITALIAN_MILE_KM: float = 1.6536
"""Historical Florentine/Tuscan mile (*miglio*) in kilometers."""

SOLAR_RADIUS_KM: float = 695_700.0
"""IAU 2015 nominal solar radius in kilometers."""

EARTH_VOLUMETRIC_RADIUS_KM: float = 6_371.0088
"""IUGG volumetric mean radius of the Earth in kilometers."""

ARCSEC_PER_RADIAN: float = 648_000.0 / math.pi
"""Exact arcseconds per radian (~206,264.80624709636)."""

PARSEC_AU: float = 648_000.0 / math.pi
"""Astronomical units per parsec (exact IAU definition: 648,000 / pi AU)."""

LIGHT_YEAR_AU: float = 63_241.07708426628
"""IAU Julian light-year (365.25 d * c) expressed in astronomical units."""

TYCHO_MAGNITUDE_DIAMETERS_ARCSEC: dict[int, float] = {
    1: 120.0,  # 2'00" for 1st-magnitude fixed stars
    2: 90.0,   # 1'30" for 2nd-magnitude stars
    3: 65.0,   # 1'05" for 3rd-magnitude stars
    4: 45.0,   # 0'45" for 4th-magnitude stars
    5: 30.0,   # 0'30" for 5th-magnitude stars
    6: 20.0,   # 0'20" for 6th-magnitude stars
}
"""Tycho Brahe's pre-telescopic apparent angular diameters of stars by magnitude class."""

COPERNICUS_III4_OBLIQUITY_PARAMS: dict[str, float] = {
    "mean_obliquity_deg": 23.0 + 40.0 / 60.0,
    "half_amplitude_deg": 12.0 / 60.0,
    "min_obliquity_deg": 23.0 + 28.0 / 60.0,
    "max_obliquity_deg": 23.0 + 52.0 / 60.0,
    "tusi_radius_deg": 6.0 / 60.0,
    "period_egyptian_years": 1717.0,
    "equinox_libration_period_egyptian_years": 3434.0,
}
"""Copernicus *De revolutionibus* III.4 / III.10 obliquity & trepidation libration parameters."""


# ---------------------------------------------------------------------------
# Pure-Python Gregorian Julian Day helper (matches Swiss Ephemeris GREG_CAL)
# ---------------------------------------------------------------------------


def _gregorian_jd(year: int, month: int, day: int, hour_ut: float = 0.0) -> float:
    """Exact Gregorian calendar date to Julian Day UT (Meeus Ch. 7)."""
    y = year
    m = month
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + (a // 4)
    return (
        math.floor(365.25 * (y + 4716))
        + math.floor(30.6001 * (m + 1))
        + day
        + hour_ut / 24.0
        + b
        - 1524.5
    )


# ---------------------------------------------------------------------------
# Pillar 1: Copernicus III.4 / Nasir al-Din al-Tusi Double-Epicycle Libration
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TusiCoupleState:
    """Instantaneous kinematic state of a planar Tusi couple / Copernicus III.4 device."""

    theta_deg: float
    inner_relative_deg: float
    arm2_absolute_deg: float
    r1: float
    r2: float
    center_x: float
    center_y: float
    x: float
    y: float
    x_expected: float
    y_expected: float
    lateral_error: float
    is_rectilinear: bool
    semi_major_axis: float
    semi_minor_axis: float

    def to_dict(self) -> dict[str, object]:
        return {
            "theta_deg": self.theta_deg,
            "inner_relative_deg": self.inner_relative_deg,
            "arm2_absolute_deg": self.arm2_absolute_deg,
            "r1": self.r1,
            "r2": self.r2,
            "center_x": self.center_x,
            "center_y": self.center_y,
            "x": self.x,
            "y": self.y,
            "x_expected": self.x_expected,
            "y_expected": self.y_expected,
            "lateral_error": self.lateral_error,
            "is_rectilinear": self.is_rectilinear,
            "semi_major_axis": self.semi_major_axis,
            "semi_minor_axis": self.semi_minor_axis,
        }


@dataclass(frozen=True)
class TusiExactnessReport:
    """Full-cycle numerical verification of Tusi-couple rectilinearity or ellipticity."""

    r1: float
    r2: float
    samples: int
    is_rectilinear: bool
    max_lateral_y: float
    max_x_residual: float
    max_y_residual: float
    max_ellipse_residual: float
    x_min: float
    x_max: float
    tolerance: float
    exact_within_tol: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "r1": self.r1,
            "r2": self.r2,
            "samples": self.samples,
            "is_rectilinear": self.is_rectilinear,
            "max_lateral_y": self.max_lateral_y,
            "max_x_residual": self.max_x_residual,
            "max_y_residual": self.max_y_residual,
            "max_ellipse_residual": self.max_ellipse_residual,
            "x_min": self.x_min,
            "x_max": self.x_max,
            "tolerance": self.tolerance,
            "exact_within_tol": self.exact_within_tol,
        }


@dataclass(frozen=True)
class CopernicusObliquityLibration:
    """Copernicus *De revolutionibus* III.4/III.10 obliquity libration driven by a Tusi couple."""

    libration_angle_deg: float
    mean_obliquity_deg: float
    half_amplitude_deg: float
    delta_obliquity_deg: float
    obliquity_deg: float
    lateral_residual_deg: float
    tusi_state: TusiCoupleState

    def to_dict(self) -> dict[str, object]:
        return {
            "libration_angle_deg": self.libration_angle_deg,
            "mean_obliquity_deg": self.mean_obliquity_deg,
            "half_amplitude_deg": self.half_amplitude_deg,
            "delta_obliquity_deg": self.delta_obliquity_deg,
            "obliquity_deg": self.obliquity_deg,
            "lateral_residual_deg": self.lateral_residual_deg,
            "tusi_state": self.tusi_state.to_dict(),
        }


def tusi_couple_state(
    theta_deg: float,
    r1: float = 1.0,
    r2: Optional[float] = None,
) -> TusiCoupleState:
    """Compute the planar Tusi-couple / Copernicus III.4 double-epicycle state at angle ``theta_deg``.

    The center ``C`` of the inner circle moves along a deferent of radius ``r1`` at
    angle ``+theta`` (``+omega * t``), while the inner circle of radius ``r2`` rotates
    at ``-2 * theta`` (``-2 * omega * t``) relative to the deferent arm ``OC``, so its
    radius vector ``CP`` has inertial orientation ``theta + (-2 * theta) = -theta``.

    When ``r1 == r2 == r`` (default ``r2 is None``), the traced point ``P`` executes
    pure rectilinear simple harmonic motion along the diameter ``[-2r, +2r]``:
    ``x(theta) = 2*r*cos(theta)`` and ``y(theta) == 0`` identically.
    When ``r1 != r2``, ``P`` traces an ellipse of semi-axes ``a = r1 + r2`` and
    ``b = |r1 - r2|`` (Copernicus, *De revolutionibus* III.4).
    """
    if r1 < 0.0:
        raise ValueError(f"r1 must be non-negative, got {r1!r}")
    r2_val = r1 if r2 is None else float(r2)
    if r2_val < 0.0:
        raise ValueError(f"r2 must be non-negative, got {r2_val!r}")

    r1_val = float(r1)
    theta_f = float(theta_deg)
    inner_rel_deg = -2.0 * theta_f
    arm2_abs_deg = theta_f + inner_rel_deg

    theta_rad = math.radians(theta_f)
    arm2_rad = math.radians(arm2_abs_deg)

    cx = r1_val * math.cos(theta_rad)
    cy = r1_val * math.sin(theta_rad)
    x = cx + r2_val * math.cos(arm2_rad)
    y = cy + r2_val * math.sin(arm2_rad)

    x_exp = (r1_val + r2_val) * math.cos(theta_rad)
    y_exp = (r1_val - r2_val) * math.sin(theta_rad)

    scale = max(1.0, r1_val, r2_val)
    is_rect = abs(r1_val - r2_val) <= 1e-15 * scale
    lat_err = abs(y) if is_rect else abs(y - y_exp)

    return TusiCoupleState(
        theta_deg=theta_f,
        inner_relative_deg=inner_rel_deg,
        arm2_absolute_deg=arm2_abs_deg,
        r1=r1_val,
        r2=r2_val,
        center_x=cx,
        center_y=cy,
        x=x,
        y=y,
        x_expected=x_exp,
        y_expected=y_exp,
        lateral_error=lat_err,
        is_rectilinear=is_rect,
        semi_major_axis=r1_val + r2_val,
        semi_minor_axis=abs(r1_val - r2_val),
    )


def verify_tusi_couple_exactness(
    r1: float = 1.0,
    r2: Optional[float] = None,
    *,
    samples: int = 361,
    tolerance: float = 1e-15,
) -> TusiExactnessReport:
    """Sweep a full ``0..360 deg`` cycle of the Tusi couple and verify exactness.

    For ``r1 == r2 == r``, verifies ``max |y(theta)| < tolerance`` (default ``1e-15``)
    and ``max |x(theta) - 2*r*cos(theta)| < tolerance`` across all ``samples`` angles.
    For ``r1 != r2``, verifies the exact ellipse identity ``(x/a)^2 + (y/b)^2 == 1``.
    """
    if samples < 2:
        raise ValueError(f"samples must be >= 2, got {samples!r}")
    if tolerance <= 0.0:
        raise ValueError(f"tolerance must be positive, got {tolerance!r}")

    r1_val = float(r1)
    r2_val = r1_val if r2 is None else float(r2)
    if r1_val < 0.0 or r2_val < 0.0:
        raise ValueError(f"Radii must be non-negative, got r1={r1_val!r}, r2={r2_val!r}")

    max_lat_y = 0.0
    max_x_res = 0.0
    max_y_res = 0.0
    max_ell_res = 0.0
    x_min = math.inf
    x_max = -math.inf

    scale = max(1.0, r1_val, r2_val)
    is_rect = abs(r1_val - r2_val) <= 1e-15 * scale
    a = r1_val + r2_val
    b = abs(r1_val - r2_val)

    step = 360.0 / float(samples - 1)
    for idx in range(samples):
        theta = idx * step
        st = tusi_couple_state(theta, r1_val, r2_val)
        max_lat_y = max(max_lat_y, abs(st.y))
        max_x_res = max(max_x_res, abs(st.x - st.x_expected))
        max_y_res = max(max_y_res, abs(st.y - st.y_expected))
        x_min = min(x_min, st.x)
        x_max = max(x_max, st.x)
        if not is_rect and a > 0.0 and b > 0.0:
            ell_val = (st.x / a) ** 2 + (st.y / b) ** 2
            max_ell_res = max(max_ell_res, abs(ell_val - 1.0))

    if is_rect:
        exact_ok = (max_lat_y < tolerance * scale) and (max_x_res < tolerance * scale)
    else:
        exact_ok = (
            max_x_res < tolerance * scale
            and max_y_res < tolerance * scale
            and max_ell_res < max(tolerance, 1e-13)
        )

    return TusiExactnessReport(
        r1=r1_val,
        r2=r2_val,
        samples=samples,
        is_rectilinear=is_rect,
        max_lateral_y=max_lat_y,
        max_x_residual=max_x_res,
        max_y_residual=max_y_res,
        max_ellipse_residual=max_ell_res,
        x_min=x_min,
        x_max=x_max,
        tolerance=tolerance,
        exact_within_tol=exact_ok,
    )


def copernicus_obliquity_libration(
    libration_angle_deg: float,
    *,
    mean_obliquity_deg: float = COPERNICUS_III4_OBLIQUITY_PARAMS["mean_obliquity_deg"],
    half_amplitude_deg: float = COPERNICUS_III4_OBLIQUITY_PARAMS["half_amplitude_deg"],
) -> CopernicusObliquityLibration:
    """Evaluate Copernicus's *De revolutionibus* III.4/III.10 Tusi-couple obliquity libration.

    Using two equal circles of radius ``r = half_amplitude_deg / 2`` (``6'`` = ``0.1 deg``),
    the rectilinear displacement ``x = 2r cos(theta) = 12' cos(theta)`` oscillates the
    ecliptic obliquity smoothly between ``23 deg 28'`` and ``23 deg 52'`` with zero
    lateral excursion.
    """
    if half_amplitude_deg < 0.0:
        raise ValueError(f"half_amplitude_deg must be non-negative, got {half_amplitude_deg!r}")
    r = half_amplitude_deg / 2.0
    st = tusi_couple_state(libration_angle_deg, r1=r, r2=r)
    return CopernicusObliquityLibration(
        libration_angle_deg=float(libration_angle_deg),
        mean_obliquity_deg=float(mean_obliquity_deg),
        half_amplitude_deg=float(half_amplitude_deg),
        delta_obliquity_deg=st.x,
        obliquity_deg=float(mean_obliquity_deg) + st.x,
        lateral_residual_deg=abs(st.y),
        tusi_state=st,
    )


# ---------------------------------------------------------------------------
# Pillar 2: Tycho Brahe's Giant-Star Paradox & Bruno's De Immenso Optics
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TychoStarParadoxResult:
    """Quantification of Tycho Brahe's anti-Copernican giant-star diameter objection."""

    max_parallax_arcsec: float
    apparent_diameter_arcsec: float
    min_distance_au: float
    min_distance_pc: float
    min_distance_ly: float
    implied_star_radius_au: float
    implied_star_diameter_au: float
    implied_star_radius_solar: float
    implied_star_volume_solar: float
    exceeds_earth_orbit_radius: bool
    exceeds_earth_orbit_diameter: bool
    paradox_verdict: str

    def to_dict(self) -> dict[str, object]:
        return {
            "max_parallax_arcsec": self.max_parallax_arcsec,
            "apparent_diameter_arcsec": self.apparent_diameter_arcsec,
            "min_distance_au": self.min_distance_au,
            "min_distance_pc": self.min_distance_pc,
            "min_distance_ly": self.min_distance_ly,
            "implied_star_radius_au": self.implied_star_radius_au,
            "implied_star_diameter_au": self.implied_star_diameter_au,
            "implied_star_radius_solar": self.implied_star_radius_solar,
            "implied_star_volume_solar": self.implied_star_volume_solar,
            "exceeds_earth_orbit_radius": self.exceeds_earth_orbit_radius,
            "exceeds_earth_orbit_diameter": self.exceeds_earth_orbit_diameter,
            "paradox_verdict": self.paradox_verdict,
        }


@dataclass(frozen=True)
class BrunoExoplanetVisibility:
    """Optical visibility analysis of a dark reflecting *terra* orbiting a distant *sol*.

    Models Giordano Bruno's *De immenso* (1591, Books I, III-V) and *Camoeracensis
    acrotismus* (1588, LXVI) distinction between self-luminous suns (*soles*) and
    non-luminous planetary earths (*terrae*), together with Galileo's irradiation
    stripping (1610/1632) and Lambertian reflected-light photometry.
    """

    distance_pc: float
    distance_au: float
    distance_ly: float
    semi_major_axis_au: float
    planet_radius_earth: float
    geometric_albedo: float
    phase_angle_deg: float
    lambert_phase: float
    star_radius_solar: float
    max_angular_separation_arcsec: float
    small_angle_separation_arcsec: float
    star_true_angular_diameter_arcsec: float
    naked_eye_glare_radius_arcsec: float
    galileo_disk_radius_arcsec: float
    flux_contrast: float
    delta_mag: Optional[float]
    merged_in_naked_eye_glare: bool
    merged_in_galileo_telescope: bool
    contrast_below_visual_limit: bool
    naked_eye_visible: bool
    galileo_telescope_visible: bool
    verdict: str

    def to_dict(self) -> dict[str, object]:
        return {
            "distance_pc": self.distance_pc,
            "distance_au": self.distance_au,
            "distance_ly": self.distance_ly,
            "semi_major_axis_au": self.semi_major_axis_au,
            "planet_radius_earth": self.planet_radius_earth,
            "geometric_albedo": self.geometric_albedo,
            "phase_angle_deg": self.phase_angle_deg,
            "lambert_phase": self.lambert_phase,
            "star_radius_solar": self.star_radius_solar,
            "max_angular_separation_arcsec": self.max_angular_separation_arcsec,
            "small_angle_separation_arcsec": self.small_angle_separation_arcsec,
            "star_true_angular_diameter_arcsec": self.star_true_angular_diameter_arcsec,
            "naked_eye_glare_radius_arcsec": self.naked_eye_glare_radius_arcsec,
            "galileo_disk_radius_arcsec": self.galileo_disk_radius_arcsec,
            "flux_contrast": self.flux_contrast,
            "delta_mag": self.delta_mag,
            "merged_in_naked_eye_glare": self.merged_in_naked_eye_glare,
            "merged_in_galileo_telescope": self.merged_in_galileo_telescope,
            "contrast_below_visual_limit": self.contrast_below_visual_limit,
            "naked_eye_visible": self.naked_eye_visible,
            "galileo_telescope_visible": self.galileo_telescope_visible,
            "verdict": self.verdict,
        }


def tycho_star_diameter_paradox(
    max_parallax_arcsec: float = 60.0,
    apparent_diameter_arcsec: float = 120.0,
    *,
    solar_radius_km: float = SOLAR_RADIUS_KM,
) -> TychoStarParadoxResult:
    """Compute Tycho Brahe's anti-Copernican giant-star lower bound.

    If annual stellar parallax remains below ``max_parallax_arcsec`` (Tycho's
    naked-eye bound of ``60"`` = ``1'``), a Copernican fixed star must lie at least

        D_au = 1 / sin(pi_max)

    astronomical units away (``>= 3,437.75 AU``). Combining this minimum distance
    with an assumed apparent angular diameter ``apparent_diameter_arcsec`` (``120"``
    = ``2'`` for 1st-magnitude stars before Galileo recognized ocular irradiation)
    yields an implied physical stellar radius

        R_star_au = D_au * tan(theta_app / 2)

    which reaches ``>= 1.0000 AU`` (diameter ``>= 2.0000 AU``, exceeding the entire
    Copernican Earth-Sun orbit and ~215 solar radii). Once telescopic observation
    strips the irradiation halo (Galileo's ``~5"`` or modern ``< 0.01"``), the
    paradox collapses.
    """
    if max_parallax_arcsec <= 0.0 or max_parallax_arcsec >= 324_000.0:
        raise ValueError(
            f"max_parallax_arcsec must be in (0, 324000), got {max_parallax_arcsec!r}"
        )
    if apparent_diameter_arcsec <= 0.0 or apparent_diameter_arcsec >= 648_000.0:
        raise ValueError(
            f"apparent_diameter_arcsec must be in (0, 648000), got {apparent_diameter_arcsec!r}"
        )
    if solar_radius_km <= 0.0:
        raise ValueError(f"solar_radius_km must be positive, got {solar_radius_km!r}")

    pi_rad = math.radians(max_parallax_arcsec / 3600.0)
    theta_rad = math.radians(apparent_diameter_arcsec / 3600.0)

    d_au = 1.0 / math.sin(pi_rad)
    d_pc = d_au / PARSEC_AU
    d_ly = d_au / LIGHT_YEAR_AU

    r_star_au = d_au * math.tan(theta_rad / 2.0)
    diam_star_au = 2.0 * r_star_au

    solar_radius_au = solar_radius_km / _AU_KM
    r_star_solar = r_star_au / solar_radius_au
    vol_star_solar = r_star_solar ** 3

    exceeds_radius = r_star_au >= 1.0
    exceeds_diam = diam_star_au >= 2.0

    if exceeds_radius:
        verdict = (
            f"Giant-star paradox triggered: at pi_max={max_parallax_arcsec:.2f}\" and "
            f"theta_app={apparent_diameter_arcsec:.2f}\", D >= {d_au:,.1f} AU implies "
            f"R_star >= {r_star_au:.3f} AU ({r_star_solar:.1f} R_sun), exceeding Earth's "
            "entire orbital radius."
        )
    else:
        verdict = (
            f"Paradox resolved (irradiation stripped): at pi_max={max_parallax_arcsec:.2f}\" "
            f"and theta_app={apparent_diameter_arcsec:.4f}\", D >= {d_au:,.1f} AU implies "
            f"R_star >= {r_star_au:.4f} AU ({r_star_solar:.2f} R_sun), physically consistent "
            "with Sun-like stars (soles)."
        )

    return TychoStarParadoxResult(
        max_parallax_arcsec=float(max_parallax_arcsec),
        apparent_diameter_arcsec=float(apparent_diameter_arcsec),
        min_distance_au=d_au,
        min_distance_pc=d_pc,
        min_distance_ly=d_ly,
        implied_star_radius_au=r_star_au,
        implied_star_diameter_au=diam_star_au,
        implied_star_radius_solar=r_star_solar,
        implied_star_volume_solar=vol_star_solar,
        exceeds_earth_orbit_radius=exceeds_radius,
        exceeds_earth_orbit_diameter=exceeds_diam,
        paradox_verdict=verdict,
    )


def lambert_phase_function(phase_angle_deg: float) -> float:
    """Ideal Lambertian sphere reflected-light phase function ``Phi(alpha)``.

    ``alpha = 0 deg`` is full illumination (``Phi = 1``), ``alpha = 90 deg`` is
    quadrature / maximum elongation (``Phi = 1 / pi ~= 0.31831``), and
    ``alpha = 180 deg`` is new / dark (``Phi = 0``).
    """
    if not (0.0 <= phase_angle_deg <= 180.0):
        raise ValueError(f"phase_angle_deg must be in [0, 180], got {phase_angle_deg!r}")
    if phase_angle_deg == 0.0:
        return 1.0
    if phase_angle_deg == 180.0:
        return 0.0
    alpha = math.radians(phase_angle_deg)
    val = (math.sin(alpha) + (math.pi - alpha) * math.cos(alpha)) / math.pi
    return max(0.0, val)


def bruno_exoplanet_visibility(
    distance_pc: float = 1.34,
    *,
    semi_major_axis_au: float = 1.0,
    planet_radius_earth: float = 1.0,
    geometric_albedo: float = 0.367,
    phase_angle_deg: float = 90.0,
    star_radius_solar: float = 1.0,
    naked_eye_glare_diameter_arcsec: float = 120.0,
    galileo_disk_diameter_arcsec: float = 5.0,
    distance_au: Optional[float] = None,
) -> BrunoExoplanetVisibility:
    """Quantify the optical visibility of a dark *terra* orbiting a distant *sol*.

    Evaluates Giordano Bruno's optical argument in *De immenso* (1591) and
    *Camoeracensis acrotismus* LXVI (1588) — that earths (*terrae*) orbiting other
    suns (*soles*) remain invisible from Earth because of both tiny angular
    separation and extreme brightness contrast relative to their luminous host star:

    - Maximum angular separation: ``theta_sep = atan(a_p / D)`` (in arcseconds,
      closely equal to ``a_p [AU] / D [pc]``).
    - Reflected-to-stellar flux contrast:
      ``C = (R_p / a_p)^2 * A_g * Phi(alpha)`` where ``Phi(alpha)`` is the
      Lambertian phase function (``1/pi`` at quadrature ``alpha = 90 deg``).
    - Magnitude difference: ``Delta m = -2.5 * log10(C)`` (``~24.2 mag`` for an
      Earth twin at quadrature, ``~22.9 mag`` at full phase).
    - True stellar angular diameter: ``theta_star = 2 * atan(R_star / D)``
      (``~0.007"`` at 1.34 pc vs Tycho's ``120"`` ocular irradiation halo).

    Supply either ``distance_pc`` (default ``1.34 pc``, Alpha Centauri) or
    ``distance_au`` (e.g., ``3438.0`` for Tycho's minimum parallax bound).
    """
    if distance_au is not None:
        if distance_au <= 0.0:
            raise ValueError(f"distance_au must be positive, got {distance_au!r}")
        d_au = float(distance_au)
        d_pc = d_au / PARSEC_AU
    else:
        if distance_pc <= 0.0:
            raise ValueError(f"distance_pc must be positive, got {distance_pc!r}")
        d_pc = float(distance_pc)
        d_au = d_pc * PARSEC_AU

    if semi_major_axis_au <= 0.0:
        raise ValueError(f"semi_major_axis_au must be positive, got {semi_major_axis_au!r}")
    if planet_radius_earth <= 0.0:
        raise ValueError(f"planet_radius_earth must be positive, got {planet_radius_earth!r}")
    if geometric_albedo < 0.0:
        raise ValueError(f"geometric_albedo must be non-negative, got {geometric_albedo!r}")
    if star_radius_solar <= 0.0:
        raise ValueError(f"star_radius_solar must be positive, got {star_radius_solar!r}")
    if naked_eye_glare_diameter_arcsec <= 0.0:
        raise ValueError(
            "naked_eye_glare_diameter_arcsec must be positive, "
            f"got {naked_eye_glare_diameter_arcsec!r}"
        )
    if galileo_disk_diameter_arcsec <= 0.0:
        raise ValueError(
            f"galileo_disk_diameter_arcsec must be positive, got {galileo_disk_diameter_arcsec!r}"
        )

    phi = lambert_phase_function(phase_angle_deg)
    d_ly = d_au / LIGHT_YEAR_AU

    # Angular separation at quadrature (exact atan vs small-angle a_AU / D_pc)
    sep_arcsec_exact = math.degrees(math.atan(semi_major_axis_au / d_au)) * 3600.0
    sep_arcsec_small = semi_major_axis_au / d_pc

    # True angular diameter of the host sun (sol)
    star_radius_km = star_radius_solar * SOLAR_RADIUS_KM
    star_true_diam_arcsec = (
        2.0 * math.degrees(math.atan(star_radius_km / (d_au * _AU_KM))) * 3600.0
    )

    # Reflected-to-stellar flux ratio (R_p / a_p)^2 * A_g * Phi(alpha)
    planet_radius_km = planet_radius_earth * EARTH_VOLUMETRIC_RADIUS_KM
    orbit_radius_km = semi_major_axis_au * _AU_KM
    contrast = ((planet_radius_km / orbit_radius_km) ** 2) * geometric_albedo * phi
    delta_mag: Optional[float] = (-2.5 * math.log10(contrast)) if contrast > 0.0 else None

    naked_glare_rad = naked_eye_glare_diameter_arcsec / 2.0
    galileo_disk_rad = galileo_disk_diameter_arcsec / 2.0

    merged_naked = sep_arcsec_exact <= naked_glare_rad
    merged_galileo = sep_arcsec_exact <= galileo_disk_rad
    # Even isolated visual contrast beyond ~10 mag adjacent to a bright star is undetectable
    contrast_unresolvable = (delta_mag is None) or (delta_mag > 10.0)

    naked_visible = (not merged_naked) and (not contrast_unresolvable)
    galileo_visible = (not merged_galileo) and (not contrast_unresolvable)

    dmag_str = f"+{delta_mag:.2f} mag" if delta_mag is not None else "inf mag (dark phase)"
    verdict = (
        f"Invisible to naked eye and early telescopes: separation {sep_arcsec_exact:.4f}\" "
        f"(vs {naked_glare_rad:.1f}\" naked-eye glare radius, {galileo_disk_rad:.1f}\" "
        f"Galileo disk radius) and reflected contrast {contrast:.2e} ({dmag_str}); "
        f"true host sol disk is only {star_true_diam_arcsec:.5f}\"."
    )

    return BrunoExoplanetVisibility(
        distance_pc=d_pc,
        distance_au=d_au,
        distance_ly=d_ly,
        semi_major_axis_au=float(semi_major_axis_au),
        planet_radius_earth=float(planet_radius_earth),
        geometric_albedo=float(geometric_albedo),
        phase_angle_deg=float(phase_angle_deg),
        lambert_phase=phi,
        star_radius_solar=float(star_radius_solar),
        max_angular_separation_arcsec=sep_arcsec_exact,
        small_angle_separation_arcsec=sep_arcsec_small,
        star_true_angular_diameter_arcsec=star_true_diam_arcsec,
        naked_eye_glare_radius_arcsec=naked_glare_rad,
        galileo_disk_radius_arcsec=galileo_disk_rad,
        flux_contrast=contrast,
        delta_mag=delta_mag,
        merged_in_naked_eye_glare=merged_naked,
        merged_in_galileo_telescope=merged_galileo,
        contrast_below_visual_limit=contrast_unresolvable,
        naked_eye_visible=naked_visible,
        galileo_telescope_visible=galileo_visible,
        verdict=verdict,
    )


# ---------------------------------------------------------------------------
# Pillar 3A: Galileo (Sidereus Nuncius, 1610, fol. 13v-14r) Lunar Mountains
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GalileoLunarMountainResult:
    """Pythagorean secant-tangent lunar mountain height from *Sidereus Nuncius* (1610)."""

    illuminated_offset_fraction: float
    reference: str
    phase_angle_deg: float
    moon_radius_miles: float
    moon_diameter_miles: float
    terminator_offset_miles: float
    secant_ed_miles: float
    height_italian_miles: float
    height_paraxial_miles: float
    exceeds_four_italian_miles: bool
    ratio_to_terrestrial_apennines: float
    moon_radius_km: float
    terminator_offset_km: float
    height_iau_km: float
    height_florentine_mile_km: float
    selenocentric_angle_deg: float

    def to_dict(self) -> dict[str, object]:
        return {
            "illuminated_offset_fraction": self.illuminated_offset_fraction,
            "reference": self.reference,
            "phase_angle_deg": self.phase_angle_deg,
            "moon_radius_miles": self.moon_radius_miles,
            "moon_diameter_miles": self.moon_diameter_miles,
            "terminator_offset_miles": self.terminator_offset_miles,
            "secant_ed_miles": self.secant_ed_miles,
            "height_italian_miles": self.height_italian_miles,
            "height_paraxial_miles": self.height_paraxial_miles,
            "exceeds_four_italian_miles": self.exceeds_four_italian_miles,
            "ratio_to_terrestrial_apennines": self.ratio_to_terrestrial_apennines,
            "moon_radius_km": self.moon_radius_km,
            "terminator_offset_km": self.terminator_offset_km,
            "height_iau_km": self.height_iau_km,
            "height_florentine_mile_km": self.height_florentine_mile_km,
            "selenocentric_angle_deg": self.selenocentric_angle_deg,
        }


def galileo_lunar_mountain_height(
    illuminated_offset_fraction: float = 0.05,
    moon_radius_miles: float = GALILEO_MOON_RADIUS_ITALIAN_MILES,
    *,
    moon_radius_km: float = MOON_IAU_RADIUS_KM,
    reference: str = "diameter",
    phase_angle_deg: float = 90.0,
    terrestrial_apennine_miles: float = 1.0,
) -> GalileoLunarMountainResult:
    """Compute lunar mountain height via Galileo's *Sidereus Nuncius* (1610, fol. 13v) proof.

    At lunar quadrature (``phase_angle_deg = 90 deg``), a solar ray ``GCD`` tangent
    to the terminator ``C`` illuminates a mountain peak ``D`` of altitude ``H = AD``
    separated by distance ``d = CD`` into the dark hemisphere:

        (R + H)^2 = R^2 + d^2   =>   H = sqrt(R^2 + d^2) - R.

    In *Sidereus Nuncius* fol. 13v-14r, Galileo takes ``CF = 2R = 2,000`` Italian
    miles (``CE = R = 1,000``) and observes bright peaks at ``d = (1/20) * CF = 100``
    Italian miles (``illuminated_offset_fraction = 0.05`` with ``reference='diameter'``),
    giving ``ED = sqrt(1,010,000) = 1,004.9876`` and ``H = 4.9876`` (> 4 Italian
    miles, far exceeding Galileo's ~1-mile estimate for terrestrial mountains).

    For general phase angle ``alpha`` in ``(0, 180)``, apparent foreshortening is
    inverted via ``d_true = d_apparent / sin(alpha)``.
    """
    if illuminated_offset_fraction < 0.0:
        raise ValueError(
            "illuminated_offset_fraction must be non-negative, "
            f"got {illuminated_offset_fraction!r}"
        )
    if moon_radius_miles <= 0.0:
        raise ValueError(f"moon_radius_miles must be positive, got {moon_radius_miles!r}")
    if moon_radius_km <= 0.0:
        raise ValueError(f"moon_radius_km must be positive, got {moon_radius_km!r}")
    if not (0.0 < phase_angle_deg < 180.0):
        raise ValueError(f"phase_angle_deg must be in (0, 180), got {phase_angle_deg!r}")
    if terrestrial_apennine_miles <= 0.0:
        raise ValueError(
            f"terrestrial_apennine_miles must be positive, got {terrestrial_apennine_miles!r}"
        )

    ref = reference.lower().strip()
    if ref == "diameter":
        factor = 2.0
    elif ref == "radius":
        factor = 1.0
    else:
        raise ValueError(f"reference must be 'diameter' or 'radius', got {reference!r}")

    sin_phase = math.sin(math.radians(phase_angle_deg))
    r_mi = float(moon_radius_miles)
    d_mi = (float(illuminated_offset_fraction) * factor * r_mi) / sin_phase
    ed_mi = math.hypot(r_mi, d_mi)
    h_mi = ed_mi - r_mi
    h_paraxial_mi = (d_mi * d_mi) / (2.0 * r_mi)

    r_km = float(moon_radius_km)
    d_km = (float(illuminated_offset_fraction) * factor * r_km) / sin_phase
    h_km = math.hypot(r_km, d_km) - r_km

    beta_deg = math.degrees(math.atan2(d_mi, r_mi))

    return GalileoLunarMountainResult(
        illuminated_offset_fraction=float(illuminated_offset_fraction),
        reference=ref,
        phase_angle_deg=float(phase_angle_deg),
        moon_radius_miles=r_mi,
        moon_diameter_miles=2.0 * r_mi,
        terminator_offset_miles=d_mi,
        secant_ed_miles=ed_mi,
        height_italian_miles=h_mi,
        height_paraxial_miles=h_paraxial_mi,
        exceeds_four_italian_miles=h_mi > 4.0,
        ratio_to_terrestrial_apennines=h_mi / float(terrestrial_apennine_miles),
        moon_radius_km=r_km,
        terminator_offset_km=d_km,
        height_iau_km=h_km,
        height_florentine_mile_km=h_mi * ITALIAN_MILE_KM,
        selenocentric_angle_deg=beta_deg,
    )


# ---------------------------------------------------------------------------
# Pillar 3B: Galileo's Medicean Stars (Io, Europa, Ganymede, Callisto) Engine
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MediceanSatelliteSpec:
    """Canonical orbital constants for one of Jupiter's four Galilean moons."""

    name: str
    roman_numeral: str
    sidereal_period_days: float
    synodic_period_days: float
    mean_radius_rj: float
    j2000_u0_deg: float
    synodic_rate_deg_per_day: float

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "roman_numeral": self.roman_numeral,
            "sidereal_period_days": self.sidereal_period_days,
            "synodic_period_days": self.synodic_period_days,
            "mean_radius_rj": self.mean_radius_rj,
            "j2000_u0_deg": self.j2000_u0_deg,
            "synodic_rate_deg_per_day": self.synodic_rate_deg_per_day,
        }


MEDICEAN_SATELLITES: tuple[MediceanSatelliteSpec, ...] = (
    MediceanSatelliteSpec(
        name="Io",
        roman_numeral="I",
        sidereal_period_days=1.769138,
        synodic_period_days=360.0 / 203.4058646,
        mean_radius_rj=5.9057,
        j2000_u0_deg=163.8069,
        synodic_rate_deg_per_day=203.4058646,
    ),
    MediceanSatelliteSpec(
        name="Europa",
        roman_numeral="II",
        sidereal_period_days=3.551181,
        synodic_period_days=360.0 / 101.2916335,
        mean_radius_rj=9.3966,
        j2000_u0_deg=358.4140,
        synodic_rate_deg_per_day=101.2916335,
    ),
    MediceanSatelliteSpec(
        name="Ganymede",
        roman_numeral="III",
        sidereal_period_days=7.154553,
        synodic_period_days=360.0 / 50.2345180,
        mean_radius_rj=14.9883,
        j2000_u0_deg=5.7176,
        synodic_rate_deg_per_day=50.2345180,
    ),
    MediceanSatelliteSpec(
        name="Callisto",
        roman_numeral="IV",
        sidereal_period_days=16.689018,
        synodic_period_days=360.0 / 21.4879800,
        mean_radius_rj=26.3627,
        j2000_u0_deg=224.8092,
        synodic_rate_deg_per_day=21.4879800,
    ),
)
"""Canonical orbital parameters of the four Medicean stars (Meeus Ch. 43 / Lieske E2)."""


@dataclass(frozen=True)
class MediceanMoonState:
    """Apparent jovicentric state of a single Galilean satellite."""

    name: str
    roman_numeral: str
    sidereal_period_days: float
    mean_radius_rj: float
    radius_rj: float
    mean_u_deg: float
    corrected_u_deg: float
    x_rj: float
    y_rj: float
    z_rj: float
    elongation_arcsec: float
    elongation_arcmin: float
    side: str
    in_transit: bool
    in_occultation: bool
    on_oblate_disk: bool
    visible_outside_disk: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "roman_numeral": self.roman_numeral,
            "sidereal_period_days": self.sidereal_period_days,
            "mean_radius_rj": self.mean_radius_rj,
            "radius_rj": self.radius_rj,
            "mean_u_deg": self.mean_u_deg,
            "corrected_u_deg": self.corrected_u_deg,
            "x_rj": self.x_rj,
            "y_rj": self.y_rj,
            "z_rj": self.z_rj,
            "elongation_arcsec": self.elongation_arcsec,
            "elongation_arcmin": self.elongation_arcmin,
            "side": self.side,
            "in_transit": self.in_transit,
            "in_occultation": self.in_occultation,
            "on_oblate_disk": self.on_oblate_disk,
            "visible_outside_disk": self.visible_outside_disk,
        }


@dataclass(frozen=True)
class MediceanConfiguration:
    """Full configuration of Jupiter's four Medicean satellites at a Julian Day."""

    jd_ut: float
    jde: float
    delta_t_seconds: float
    jupiter_earth_distance_au: float
    jupiter_sun_distance_au: float
    phase_angle_deg: float
    jovicentric_earth_declination_deg: float
    arcsec_per_rj: float
    arcmin_per_rj: float
    jupiter_apparent_diameter_arcsec: float
    laplace_mean_angle_deg: float
    laplace_residual_deg: float
    moons: tuple[MediceanMoonState, ...]
    east_moons: tuple[str, ...]
    west_moons: tuple[str, ...]
    ascii_diagram: str

    def by_name(self, name: str) -> MediceanMoonState:
        """Retrieve a satellite state by name (case-insensitive) or Roman numeral."""
        key = name.strip().lower()
        for m in self.moons:
            if m.name.lower() == key or m.roman_numeral.lower() == key:
                return m
        raise KeyError(f"Unknown Medicean satellite: {name!r}")

    def to_dict(self) -> dict[str, object]:
        return {
            "jd_ut": self.jd_ut,
            "jde": self.jde,
            "delta_t_seconds": self.delta_t_seconds,
            "jupiter_earth_distance_au": self.jupiter_earth_distance_au,
            "jupiter_sun_distance_au": self.jupiter_sun_distance_au,
            "phase_angle_deg": self.phase_angle_deg,
            "jovicentric_earth_declination_deg": self.jovicentric_earth_declination_deg,
            "arcsec_per_rj": self.arcsec_per_rj,
            "arcmin_per_rj": self.arcmin_per_rj,
            "jupiter_apparent_diameter_arcsec": self.jupiter_apparent_diameter_arcsec,
            "laplace_mean_angle_deg": self.laplace_mean_angle_deg,
            "laplace_residual_deg": self.laplace_residual_deg,
            "moons": [m.to_dict() for m in self.moons],
            "east_moons": list(self.east_moons),
            "west_moons": list(self.west_moons),
            "ascii_diagram": self.ascii_diagram,
        }


def _format_galileo_ascii(moons: tuple[MediceanMoonState, ...]) -> str:
    """Render a compact *Sidereus Nuncius*-style horizontal line: Ori. (left) ... O ... Occ. (right)."""
    visible = [m for m in moons if m.visible_outside_disk]
    east = sorted((m for m in visible if m.x_rj < 0.0), key=lambda m: m.x_rj)
    west = sorted((m for m in visible if m.x_rj > 0.0), key=lambda m: m.x_rj)
    east_str = " ".join(f"*{m.roman_numeral}" for m in east)
    west_str = " ".join(f"*{m.roman_numeral}" for m in west)
    parts = ["Ori."]
    if east_str:
        parts.append(east_str)
    parts.append("O")
    if west_str:
        parts.append(west_str)
    parts.append("Occ.")
    return "  ".join(parts)


def medicean_moons_elongations(
    jd_ut: float,
    *,
    delta_t_seconds: float = 0.0,
) -> MediceanConfiguration:
    """Compute apparent East/West elongations of Jupiter's four Medicean satellites.

    Implements the analytical J2000 Galilean satellite theory of Meeus
    (*Astronomical Algorithms*, 2nd ed., Ch. 43, pp. 301-304), including light-time
    correction ``Delta / 173`` days, Jupiter-Earth phase angle ``psi``, mutual
    Laplace-resonance perturbations (``lambda_1 - 3*lambda_2 + 2*lambda_3 ~= 180 deg``),
    and Jovicentric Earth declination ``D_E``.

    Sign convention (matching Meeus Ch. 43 and Galileo's 1610 Venice woodcuts):
    - ``x_rj < 0``: **East** (``Ori.``, left of Jupiter ``O`` in *Sidereus Nuncius*)
    - ``x_rj > 0``: **West** (``Occ.``, right of Jupiter ``O`` in *Sidereus Nuncius*)
    - ``z_rj > 0``: in front of Jupiter (``|x_rj| < 1`` => **transit**)
    - ``z_rj < 0``: behind Jupiter (``|x_rj| < 1`` => **occultation**)
    """
    jd_f = float(jd_ut)
    dt_sec = float(delta_t_seconds)
    jde = jd_f + dt_sec / 86_400.0
    d = jde - 2_451_545.0

    # Argument for long-period Jupiter-Saturn inequality & solar/Jovian anomalies
    v_deg = norm360(172.74 + 0.00111588 * d)
    m_deg = norm360(357.529 + 0.9856003 * d)
    n_deg = norm360(20.020 + 0.0830853 * d + 0.329 * math.sin(math.radians(v_deg)))
    j_deg = norm360(66.115 + 0.9025179 * d - 0.329 * math.sin(math.radians(v_deg)))

    m_rad = math.radians(m_deg)
    n_rad = math.radians(n_deg)
    a_deg = 1.915 * math.sin(m_rad) + 0.020 * math.sin(2.0 * m_rad)
    b_deg = 5.555 * math.sin(n_rad) + 0.168 * math.sin(2.0 * n_rad)
    k_deg = j_deg + a_deg - b_deg
    k_rad = math.radians(k_deg)

    # Heliocentric radii of Earth (R) and Jupiter (r) and geocentric distance (Delta)
    r_earth = 1.00014 - 0.01671 * math.cos(m_rad) - 0.00014 * math.cos(2.0 * m_rad)
    r_jup = 5.20872 - 0.25208 * math.cos(n_rad) - 0.00611 * math.cos(2.0 * n_rad)
    delta_au = math.sqrt(
        r_jup * r_jup + r_earth * r_earth - 2.0 * r_jup * r_earth * math.cos(k_rad)
    )

    # Phase angle psi (geocentric-heliocentric longitude difference at Jupiter)
    sin_psi = max(-1.0, min(1.0, (r_earth / delta_au) * math.sin(k_rad)))
    psi_deg = math.degrees(math.asin(sin_psi))

    # Light-time corrected time since J2000 (1 AU / c = 1/173.1446 days; Meeus 173.0)
    dt = d - delta_au / 173.0

    # Mean angles u1..u4 measured from inferior geocentric conjunction
    u1 = norm360(163.8069 + 203.4058646 * dt + psi_deg - b_deg)
    u2 = norm360(358.4140 + 101.2916335 * dt + psi_deg - b_deg)
    u3 = norm360(5.7176 + 50.2345180 * dt + psi_deg - b_deg)
    u4 = norm360(224.8092 + 21.4879800 * dt + psi_deg - b_deg)

    # Laplace resonance check on mean orbital longitudes: u1 - 3*u2 + 2*u3 ~= 180 deg
    laplace_angle = norm360(u1 - 3.0 * u2 + 2.0 * u3)
    laplace_resid = signed_diff(laplace_angle, 180.0)

    # Principal mutual perturbations and orbital-eccentricity corrections
    g_rad = math.radians(norm360(331.18 + 50.310482 * dt))
    h_rad = math.radians(norm360(87.45 + 21.569231 * dt))
    u12_rad = math.radians(2.0 * (u1 - u2))
    u23_rad = math.radians(2.0 * (u2 - u3))

    u1_corr = norm360(u1 + 0.473 * math.sin(u12_rad))
    u2_corr = norm360(u2 + 1.065 * math.sin(u23_rad))
    u3_corr = norm360(u3 + 0.165 * math.sin(g_rad))
    u4_corr = norm360(u4 + 0.843 * math.sin(h_rad))

    r1 = 5.9057 - 0.0244 * math.cos(u12_rad)
    r2 = 9.3966 - 0.0882 * math.cos(u23_rad)
    r3 = 14.9883 - 0.0216 * math.cos(g_rad)
    r4 = 26.3627 - 0.1939 * math.cos(h_rad)

    # Jovicentric declination of Earth (D_E)
    lam_deg = 34.35 + 0.083091 * d + 0.329 * math.sin(math.radians(v_deg)) + b_deg
    ds_deg = 3.12 * math.sin(math.radians(lam_deg + 42.8))
    de_deg = (
        ds_deg
        - 2.22 * math.sin(math.radians(psi_deg)) * math.cos(math.radians(lam_deg + 22.0))
        - 1.30 * ((r_jup - delta_au) / delta_au) * math.sin(math.radians(lam_deg - 100.5))
    )
    sin_de = math.sin(math.radians(de_deg))

    # Angular scale: 1 R_J in arcseconds and arcminutes
    arcsec_per_rj = math.degrees(JUPITER_EQUATORIAL_RADIUS_KM / (delta_au * _AU_KM)) * 3600.0
    arcmin_per_rj = arcsec_per_rj / 60.0

    raw_rows = (
        (MEDICEAN_SATELLITES[0], r1, u1, u1_corr),
        (MEDICEAN_SATELLITES[1], r2, u2, u2_corr),
        (MEDICEAN_SATELLITES[2], r3, u3, u3_corr),
        (MEDICEAN_SATELLITES[3], r4, u4, u4_corr),
    )

    moons_list: list[MediceanMoonState] = []
    for spec, r_i, u_mean, u_c in raw_rows:
        u_rad = math.radians(u_c)
        x_rj = r_i * math.sin(u_rad)
        z_rj = r_i * math.cos(u_rad)
        y_rj = -z_rj * sin_de

        in_transit = (abs(x_rj) < 1.0) and (z_rj > 0.0)
        in_occultation = (abs(x_rj) < 1.0) and (z_rj < 0.0)
        on_oblate = (x_rj * x_rj + (y_rj / _JUPITER_POLAR_RATIO) ** 2) < 1.0
        vis_outside = (not in_transit) and (not in_occultation)

        if x_rj < 0.0:
            side = "East"
        elif x_rj > 0.0:
            side = "West"
        else:
            side = "Center"

        elong_arcsec = x_rj * arcsec_per_rj
        elong_arcmin = elong_arcsec / 60.0

        moons_list.append(
            MediceanMoonState(
                name=spec.name,
                roman_numeral=spec.roman_numeral,
                sidereal_period_days=spec.sidereal_period_days,
                mean_radius_rj=spec.mean_radius_rj,
                radius_rj=r_i,
                mean_u_deg=u_mean,
                corrected_u_deg=u_c,
                x_rj=x_rj,
                y_rj=y_rj,
                z_rj=z_rj,
                elongation_arcsec=elong_arcsec,
                elongation_arcmin=elong_arcmin,
                side=side,
                in_transit=in_transit,
                in_occultation=in_occultation,
                on_oblate_disk=on_oblate,
                visible_outside_disk=vis_outside,
            )
        )

    moons = tuple(moons_list)
    east_names = tuple(
        m.name for m in sorted((m for m in moons if m.visible_outside_disk and m.x_rj < 0.0), key=lambda m: m.x_rj)
    )
    west_names = tuple(
        m.name for m in sorted((m for m in moons if m.visible_outside_disk and m.x_rj > 0.0), key=lambda m: m.x_rj)
    )

    return MediceanConfiguration(
        jd_ut=jd_f,
        jde=jde,
        delta_t_seconds=dt_sec,
        jupiter_earth_distance_au=delta_au,
        jupiter_sun_distance_au=r_jup,
        phase_angle_deg=psi_deg,
        jovicentric_earth_declination_deg=de_deg,
        arcsec_per_rj=arcsec_per_rj,
        arcmin_per_rj=arcmin_per_rj,
        jupiter_apparent_diameter_arcsec=2.0 * arcsec_per_rj,
        laplace_mean_angle_deg=laplace_angle,
        laplace_residual_deg=laplace_resid,
        moons=moons,
        east_moons=east_names,
        west_moons=west_names,
        ascii_diagram=_format_galileo_ascii(moons),
    )


# ---------------------------------------------------------------------------
# Galileo's Padua 7-15 January 1610 Observation Log (*Sidereus Nuncius* 1610)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SidereusNunciusEntry:
    """Verified Padua 1610 observation from Galileo's *Sidereus Nuncius* (Venice, 1610)."""

    entry_id: str
    date_iso: str
    jd_ut: float
    padua_time_note: str
    folio: str
    galileo_east_count: int
    galileo_west_count: int
    galileo_woodcut: str
    expected_east_moons: tuple[str, ...]
    expected_west_moons: tuple[str, ...]
    galileo_note: str
    optical_note: str

    def to_dict(self) -> dict[str, object]:
        return {
            "entry_id": self.entry_id,
            "date_iso": self.date_iso,
            "jd_ut": self.jd_ut,
            "padua_time_note": self.padua_time_note,
            "folio": self.folio,
            "galileo_east_count": self.galileo_east_count,
            "galileo_west_count": self.galileo_west_count,
            "galileo_woodcut": self.galileo_woodcut,
            "expected_east_moons": list(self.expected_east_moons),
            "expected_west_moons": list(self.expected_west_moons),
            "galileo_note": self.galileo_note,
            "optical_note": self.optical_note,
        }


@dataclass(frozen=True)
class SidereusNunciusAuditRow:
    """Comparison of one 1610 Padua log entry against the analytical orbital model."""

    entry_id: str
    date_iso: str
    folio: str
    galileo_east_count: int
    galileo_west_count: int
    model_east_moons: tuple[str, ...]
    model_west_moons: tuple[str, ...]
    resolved_east_count: int
    resolved_west_count: int
    sides_match: bool
    apparent_counts_match: bool
    configuration: MediceanConfiguration

    def to_dict(self) -> dict[str, object]:
        return {
            "entry_id": self.entry_id,
            "date_iso": self.date_iso,
            "folio": self.folio,
            "galileo_east_count": self.galileo_east_count,
            "galileo_west_count": self.galileo_west_count,
            "model_east_moons": list(self.model_east_moons),
            "model_west_moons": list(self.model_west_moons),
            "resolved_east_count": self.resolved_east_count,
            "resolved_west_count": self.resolved_west_count,
            "sides_match": self.sides_match,
            "apparent_counts_match": self.apparent_counts_match,
            "configuration": self.configuration.to_dict(),
        }


@dataclass(frozen=True)
class SidereusNunciusAuditReport:
    """Aggregate audit of Galileo's 7-15 January 1610 Padua Medicean-stars log."""

    entries_checked: int
    sides_matched: int
    apparent_counts_matched: int
    max_laplace_residual_deg: float
    all_sides_match: bool
    all_apparent_counts_match: bool
    rows: tuple[SidereusNunciusAuditRow, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "entries_checked": self.entries_checked,
            "sides_matched": self.sides_matched,
            "apparent_counts_matched": self.apparent_counts_matched,
            "max_laplace_residual_deg": self.max_laplace_residual_deg,
            "all_sides_match": self.all_sides_match,
            "all_apparent_counts_match": self.all_apparent_counts_match,
            "rows": [r.to_dict() for r in self.rows],
        }


SIDEREUS_NUNCIUS_1610_LOG: tuple[SidereusNunciusEntry, ...] = (
    SidereusNunciusEntry(
        entry_id="sn_1610_01_07_h1",
        date_iso="1610-01-07T17:00:00Z",
        jd_ut=_gregorian_jd(1610, 1, 7, 17.0),
        padua_time_note="hora 1 noctis (~1h after Padua sunset)",
        folio="fol. 17r-17v",
        galileo_east_count=2,
        galileo_west_count=1,
        galileo_woodcut="Ori.   *     *  O   *   Occ.",
        expected_east_moons=("Callisto", "Europa", "Io"),
        expected_west_moons=("Ganymede",),
        galileo_note=(
            "First discovery night: two stars East of Jupiter and one West; "
            "initially presumed fixed stars along the ecliptic."
        ),
        optical_note=(
            "Io (-5.86 R_J) and Europa (-5.93 R_J) lay only ~0.07 R_J (~1.6\") apart "
            "and merged into a single star in Galileo's ~20x perspicillum, alongside "
            "Callisto far East (-23.9 R_J) and Ganymede West (+14.2 R_J)."
        ),
    ),
    SidereusNunciusEntry(
        entry_id="sn_1610_01_08_h1",
        date_iso="1610-01-08T17:00:00Z",
        jd_ut=_gregorian_jd(1610, 1, 8, 17.0),
        padua_time_note="hora 1 noctis (~1h after Padua sunset)",
        folio="fol. 17v",
        galileo_east_count=0,
        galileo_west_count=3,
        galileo_woodcut="Ori.      O  *  *  *   Occ.",
        expected_east_moons=("Callisto",),
        expected_west_moons=("Io", "Europa", "Ganymede"),
        galileo_note=(
            "All three observed stars stood West of Jupiter at roughly equal spacing, "
            "forcing Galileo to question whether Jupiter's retrograde motion could "
            "explain their displacement."
        ),
        optical_note=(
            "Io (+5.0 R_J), Europa (+8.3 R_J), and Ganymede (+12.7 R_J) formed an "
            "equidistant trio West of Jupiter; Callisto (-26.3 R_J, ~10.1' East) "
            "lay outside Galileo's narrow initial field of view."
        ),
    ),
    SidereusNunciusEntry(
        entry_id="sn_1610_01_10_h1",
        date_iso="1610-01-10T17:00:00Z",
        jd_ut=_gregorian_jd(1610, 1, 10, 17.0),
        padua_time_note="hora 1 noctis (Jan 9 overcast in Padua)",
        folio="fol. 17v",
        galileo_east_count=2,
        galileo_west_count=0,
        galileo_woodcut="Ori.    *   *  O       Occ.",
        expected_east_moons=("Callisto", "Ganymede", "Europa"),
        expected_west_moons=("Io",),
        galileo_note=(
            "Two stars East only, Galileo deducing the third lay hidden behind "
            "Jupiter ('tertia, ut opinatus fui, sub Iove latitante')."
        ),
        optical_note=(
            "Europa (-9.4 R_J) and Ganymede (-10.2 R_J) lay ~0.9 R_J apart East "
            "with Callisto (-20.1 R_J) farther East, while Io (+1.2 R_J, z = -5.8 R_J) "
            "was entering occultation behind Jupiter's limb."
        ),
    ),
    SidereusNunciusEntry(
        entry_id="sn_1610_01_11_h1",
        date_iso="1610-01-11T17:00:00Z",
        jd_ut=_gregorian_jd(1610, 1, 11, 17.0),
        padua_time_note="hora 1 noctis",
        folio="fol. 18r",
        galileo_east_count=2,
        galileo_west_count=0,
        galileo_woodcut="Ori.    *  *    O      Occ.",
        expected_east_moons=("Ganymede", "Callisto"),
        expected_west_moons=("Europa", "Io"),
        galileo_note=(
            "Two stars East, the easternmost nearly twice as bright as the inner "
            "one; the night Galileo concluded beyond doubt that the stars revolve "
            "around Jupiter like Venus and Mercury around the Sun."
        ),
        optical_note=(
            "Brighter Ganymede (-15.0 R_J) stood outside fainter Callisto (-12.4 R_J) "
            "on the East, while Io (+1.2 R_J) and Europa (+1.0 R_J) skirted Jupiter's "
            "western limb in transit glare."
        ),
    ),
    SidereusNunciusEntry(
        entry_id="sn_1610_01_12_h1",
        date_iso="1610-01-12T17:00:00Z",
        jd_ut=_gregorian_jd(1610, 1, 12, 17.0),
        padua_time_note="hora 1 noctis (3rd tiny star emerged near Jupiter by hora 3)",
        folio="fol. 18r-18v",
        galileo_east_count=2,
        galileo_west_count=1,
        galileo_woodcut="Ori.    *  *O   *      Occ.",
        expected_east_moons=("Ganymede", "Io", "Callisto"),
        expected_west_moons=("Europa",),
        galileo_note=(
            "Two bright stars equidistant on opposite sides of Jupiter (~2' each), "
            "plus a faint third star emerging almost touching Jupiter's eastern limb "
            "at hora 3."
        ),
        optical_note=(
            "Ganymede (-8.9 R_J East) and Europa (+9.0 R_J West) balanced symmetrically, "
            "while Io (-3.4 R_J) and Callisto (-3.0 R_J) lay ~0.4 R_J apart close to "
            "Jupiter's eastern limb."
        ),
    ),
    SidereusNunciusEntry(
        entry_id="sn_1610_01_13_h2",
        date_iso="1610-01-13T18:00:00Z",
        jd_ut=_gregorian_jd(1610, 1, 13, 18.0),
        padua_time_note="hora 2 noctis",
        folio="fol. 18v",
        galileo_east_count=1,
        galileo_west_count=3,
        galileo_woodcut="Ori.     *  O * * *    Occ.",
        expected_east_moons=("Europa",),
        expected_west_moons=("Ganymede", "Io", "Callisto"),
        galileo_note=(
            "First sighting of all four Medicean stars simultaneously: one star East "
            "at 2' and three stars West spaced ~1' apart."
        ),
        optical_note=(
            "Europa stood alone East at -5.21 R_J (-1.98', matching Galileo's 'minuta duo'), "
            "while Ganymede (+4.17 R_J), Io (+5.47 R_J), and Callisto (+7.21 R_J) "
            "were cleanly separated on the West."
        ),
    ),
    SidereusNunciusEntry(
        entry_id="sn_1610_01_15_h3",
        date_iso="1610-01-15T19:00:00Z",
        jd_ut=_gregorian_jd(1610, 1, 15, 19.0),
        padua_time_note="hora 3 noctis (Jan 14 overcast in Padua)",
        folio="fol. 18v-19r",
        galileo_east_count=0,
        galileo_west_count=4,
        galileo_woodcut="Ori.     O  *  *  *   * Occ.",
        expected_east_moons=(),
        expected_west_moons=("Io", "Europa", "Ganymede", "Callisto"),
        galileo_note=(
            "All four Medicean stars lined up strictly West of Jupiter in order of "
            "distance, with the outermost star separated by ~4' from the third."
        ),
        optical_note=(
            "Io (+4.93 R_J = 1.86'), Europa (+8.13 R_J = 3.07'), Ganymede "
            "(+13.06 R_J = 4.93'), and Callisto (+22.80 R_J = 8.60') stood strictly "
            "in orbital order West (Ganymede-Callisto gap = 3.67' vs Galileo's 4')."
        ),
    ),
    SidereusNunciusEntry(
        entry_id="sn_1610_01_15_h7",
        date_iso="1610-01-15T23:00:00Z",
        jd_ut=_gregorian_jd(1610, 1, 15, 23.0),
        padua_time_note="hora 7 noctis (~4h after hora 3)",
        folio="fol. 19r",
        galileo_east_count=0,
        galileo_west_count=3,
        galileo_woodcut="Ori.     O    * *   *  Occ.",
        expected_east_moons=(),
        expected_west_moons=("Io", "Europa", "Ganymede", "Callisto"),
        galileo_note=(
            "Four hours later only three stars remained visible West of Jupiter "
            "(at ~3', +1', +4'30\"), closing together an hour later."
        ),
        optical_note=(
            "Europa (+3.45'), Ganymede (+4.47', gap 1.02'), and Callisto (+8.89', "
            "gap 4.42') remained clearly resolved West while Io retreated inward "
            "toward Jupiter's western limb (+2.29 R_J -> +1.47 R_J by hora 8)."
        ),
    ),
)
"""Galileo's Padua 7-15 January 1610 Medicean-stars log (*Sidereus Nuncius* fols. 17r-19r)."""


def _count_resolved_stars(
    xs: list[float],
    *,
    merge_threshold_rj: float,
    glare_threshold_rj: float,
    fov_radius_rj: float,
) -> int:
    """Count distinct apparent stars on one side of Jupiter under a 20x telescope aperture."""
    filtered = sorted(
        abs(x) for x in xs if glare_threshold_rj <= abs(x) <= fov_radius_rj
    )
    if not filtered:
        return 0
    clusters = 1
    anchor = filtered[0]
    for pos in filtered[1:]:
        if pos - anchor >= merge_threshold_rj:
            clusters += 1
            anchor = pos
    return clusters


def audit_sidereus_nuncius_log(
    *,
    merge_threshold_rj: float = 1.2,
    glare_threshold_rj: float = 2.4,
    fov_radius_rj: float = 25.0,
    delta_t_seconds: float = 0.0,
) -> SidereusNunciusAuditReport:
    """Verify every Padua entry in ``SIDEREUS_NUNCIUS_1610_LOG`` against the orbital model.

    Checks both the exact East/West side ordering of all four satellites and the
    apparent star counts seen through Galileo's ~20x *perspicillum* under a single
    uniform optical model across all eight entries:
    - close-pair angular merging below ``merge_threshold_rj`` (default ``1.2 R_J``, ~27"),
    - Jovian chromatic/irradiation limb glare below ``glare_threshold_rj`` (default
      ``2.4 R_J``, ~32" outside Jupiter's limb), and
    - narrow initial Galilean field-of-view cutoff above ``fov_radius_rj`` (default
      ``25.0 R_J``, ~9.6' from Jupiter).
    """
    if merge_threshold_rj < 0.0:
        raise ValueError(f"merge_threshold_rj must be non-negative, got {merge_threshold_rj!r}")
    if glare_threshold_rj < 1.0:
        raise ValueError(f"glare_threshold_rj must be >= 1.0, got {glare_threshold_rj!r}")
    if fov_radius_rj <= glare_threshold_rj:
        raise ValueError("fov_radius_rj must exceed glare_threshold_rj")

    rows: list[SidereusNunciusAuditRow] = []
    sides_ok = 0
    counts_ok = 0
    max_laplace = 0.0

    for entry in SIDEREUS_NUNCIUS_1610_LOG:
        cfg = medicean_moons_elongations(entry.jd_ut, delta_t_seconds=delta_t_seconds)
        max_laplace = max(max_laplace, abs(cfg.laplace_residual_deg))

        side_match = (
            cfg.east_moons == entry.expected_east_moons
            and cfg.west_moons == entry.expected_west_moons
        )
        east_xs = [m.x_rj for m in cfg.moons if m.x_rj < 0.0]
        west_xs = [m.x_rj for m in cfg.moons if m.x_rj > 0.0]

        res_east = _count_resolved_stars(
            east_xs,
            merge_threshold_rj=merge_threshold_rj,
            glare_threshold_rj=glare_threshold_rj,
            fov_radius_rj=fov_radius_rj,
        )
        res_west = _count_resolved_stars(
            west_xs,
            merge_threshold_rj=merge_threshold_rj,
            glare_threshold_rj=glare_threshold_rj,
            fov_radius_rj=fov_radius_rj,
        )
        count_match = (
            res_east == entry.galileo_east_count
            and res_west == entry.galileo_west_count
        )

        if side_match:
            sides_ok += 1
        if count_match:
            counts_ok += 1

        rows.append(
            SidereusNunciusAuditRow(
                entry_id=entry.entry_id,
                date_iso=entry.date_iso,
                folio=entry.folio,
                galileo_east_count=entry.galileo_east_count,
                galileo_west_count=entry.galileo_west_count,
                model_east_moons=cfg.east_moons,
                model_west_moons=cfg.west_moons,
                resolved_east_count=res_east,
                resolved_west_count=res_west,
                sides_match=side_match,
                apparent_counts_match=count_match,
                configuration=cfg,
            )
        )

    n = len(rows)
    return SidereusNunciusAuditReport(
        entries_checked=n,
        sides_matched=sides_ok,
        apparent_counts_matched=counts_ok,
        max_laplace_residual_deg=max_laplace,
        all_sides_match=(sides_ok == n),
        all_apparent_counts_match=(counts_ok == n),
        rows=tuple(rows),
    )


__all__ = [
    "ARCSEC_PER_RADIAN",
    "COPERNICUS_III4_OBLIQUITY_PARAMS",
    "EARTH_VOLUMETRIC_RADIUS_KM",
    "GALILEO_MOON_RADIUS_ITALIAN_MILES",
    "ITALIAN_MILE_KM",
    "JUPITER_EQUATORIAL_RADIUS_KM",
    "JUPITER_FLATTENING",
    "LIGHT_YEAR_AU",
    "MEDICEAN_SATELLITES",
    "MOON_IAU_RADIUS_KM",
    "PARSEC_AU",
    "SIDEREUS_NUNCIUS_1610_LOG",
    "SOLAR_RADIUS_KM",
    "TYCHO_MAGNITUDE_DIAMETERS_ARCSEC",
    "BrunoExoplanetVisibility",
    "CopernicusObliquityLibration",
    "GalileoLunarMountainResult",
    "MediceanConfiguration",
    "MediceanMoonState",
    "MediceanSatelliteSpec",
    "SidereusNunciusAuditReport",
    "SidereusNunciusAuditRow",
    "SidereusNunciusEntry",
    "TusiCoupleState",
    "TusiExactnessReport",
    "TychoStarParadoxResult",
    "audit_sidereus_nuncius_log",
    "bruno_exoplanet_visibility",
    "copernicus_obliquity_libration",
    "galileo_lunar_mountain_height",
    "lambert_phase_function",
    "medicean_moons_elongations",
    "tusi_couple_state",
    "tycho_star_diameter_paradox",
    "verify_tusi_couple_exactness",
]
