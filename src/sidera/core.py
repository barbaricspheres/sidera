"""Core spherical astronomy, zodiacal parsing/formatting, and historical obliquity utilities.

Pure-Python mathematical primitives with zero external ephemeris dependency so that
every spherical identity can be audited independently and mirrored in browser tools.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Optional

SIGNS: tuple[str, ...] = (
    "Aries",
    "Taurus",
    "Gemini",
    "Cancer",
    "Leo",
    "Virgo",
    "Libra",
    "Scorpio",
    "Sagittarius",
    "Capricorn",
    "Aquarius",
    "Pisces",
)

SIGNS_SHORT: tuple[str, ...] = (
    "Ari",
    "Tau",
    "Gem",
    "Cnc",
    "Leo",
    "Vir",
    "Lib",
    "Sco",
    "Sgr",
    "Cap",
    "Aqr",
    "Psc",
)

_SIGN_MAP: dict[str, int] = {}
for _idx, (_full, _short) in enumerate(zip(SIGNS, SIGNS_SHORT)):
    _SIGN_MAP[_full.lower()] = _idx
    _SIGN_MAP[_short.lower()] = _idx
_SIGN_MAP.update(
    {
        "can": 3,
        "cnc": 3,
        "scp": 7,
        "sag": 8,
        "sgr": 8,
        "cap": 9,
        "aqu": 10,
        "aqr": 10,
        "pis": 11,
        "psc": 11,
    }
)


def norm360(deg: float) -> float:
    """Normalize an angle in degrees to [0, 360)."""
    return deg % 360.0


def signed_diff(a: float, b: float) -> float:
    """Signed shortest angular difference (a - b) in degrees on (-180, +180]."""
    d = (a - b + 180.0) % 360.0 - 180.0
    return 180.0 if d == -180.0 else d


def sign_index(lon_deg: float) -> int:
    """Return 0-based zodiac sign index (0=Aries .. 11=Pisces)."""
    return int(norm360(lon_deg) // 30.0)


def sign_name(lon_deg: float, short: bool = False) -> str:
    """Return the zodiac sign name for an ecliptic longitude."""
    idx = sign_index(lon_deg)
    return SIGNS_SHORT[idx] if short else SIGNS[idx]


def format_lon(lon_deg: float, short: bool = False, seconds: bool = False) -> str:
    """Format an ecliptic longitude as DD°MM′ Sign (or DD°MM′SS″ Sign)."""
    lon = norm360(lon_deg)
    idx = int(lon // 30.0)
    rem = lon - 30.0 * idx
    if seconds:
        total_sec = int(round(rem * 3600.0))
        if total_sec >= 30 * 3600:
            total_sec -= 30 * 3600
            idx = (idx + 1) % 12
        d, r = divmod(total_sec, 3600)
        m, s = divmod(r, 60)
        sn = SIGNS_SHORT[idx] if short else SIGNS[idx]
        return f"{d:02d}°{m:02d}′{s:02d}″ {sn}"
    total_min = int(round(rem * 60.0))
    if total_min >= 30 * 60:
        total_min -= 30 * 60
        idx = (idx + 1) % 12
    d, m = divmod(total_min, 60)
    sn = SIGNS_SHORT[idx] if short else SIGNS[idx]
    return f"{d:02d}°{m:02d}′ {sn}"


def format_dms(deg: float, signed: bool = False) -> str:
    """Format a scalar angle in degrees as DD°MM′."""
    sign = ""
    if signed:
        sign = "+" if deg >= 0 else "−"
    elif deg < 0:
        sign = "−"
    total_min = int(round(abs(deg) * 60.0))
    d, m = divmod(total_min, 60)
    return f"{sign}{d}°{m:02d}′"


_LON_RE_NUM_FIRST = re.compile(
    r"^\s*(\d{1,2}(?:\.\d+)?)\s*(?:[°d]\s*(\d{1,2}(?:\.\d+)?)?\s*(?:[′'m]\s*(\d{1,2}(?:\.\d+)?)?[″\"s]?)?)?\s*([A-Za-z]+)\s*$"
)
_LON_RE_SIGN_FIRST = re.compile(
    r"^\s*([A-Za-z]+)\s+(\d{1,2}(?:\.\d+)?)\s*(?:[°d]\s*(\d{1,2}(?:\.\d+)?)?\s*(?:[′'m]\s*(\d{1,2}(?:\.\d+)?)?[″\"s]?)?)?\s*$"
)


def parse_lon(text: str) -> float:
    """Parse human-readable ecliptic longitude strings into decimal degrees [0, 360).

    Accepts forms such as:
      - "5°30' Gemini", "05°30′ Gem", "27 Leo", "Libra 27°54'", "Scorpio 20.77", "207.9"
    """
    s = text.strip()
    try:
        return norm360(float(s))
    except ValueError:
        pass

    m = _LON_RE_NUM_FIRST.match(s)
    if m:
        deg_f = float(m.group(1))
        min_f = float(m.group(2)) if m.group(2) is not None else 0.0
        sec_f = float(m.group(3)) if m.group(3) is not None else 0.0
        sign_str = m.group(4).lower()
    else:
        m = _LON_RE_SIGN_FIRST.match(s)
        if not m:
            raise ValueError(f"Unrecognized longitude string: {text!r}")
        sign_str = m.group(1).lower()
        deg_f = float(m.group(2))
        min_f = float(m.group(3)) if m.group(3) is not None else 0.0
        sec_f = float(m.group(4)) if m.group(4) is not None else 0.0

    if sign_str not in _SIGN_MAP:
        raise ValueError(f"Unknown zodiac sign: {sign_str!r}")
    return norm360(_SIGN_MAP[sign_str] * 30.0 + deg_f + min_f / 60.0 + sec_f / 3600.0)


def mean_obliquity(year: float) -> float:
    """Mean obliquity of the ecliptic (degrees) via Laskar/Meeus Ch. 22 polynomial.

    Accurate to < 1 arcsecond across ~2000 BC to AD 3000.
    For historical medieval tables, callers may also pass explicit classical values
    such as 23.5833° (al-Maʾmūn / 23°35′) or 23.8556° (Ptolemy / 23°51′20″).
    """
    # Julian millennia from J2000.0 (astronomical year numbering: 1 BC = 0)
    u = (year - 2000.0) / 10000.0
    eps_arcsec = (
        84381.448
        - 4680.93 * u
        - 1.55 * u**2
        + 1999.25 * u**3
        - 51.38 * u**4
        - 249.67 * u**5
        - 39.05 * u**6
        + 7.12 * u**7
        + 27.87 * u**8
        + 5.79 * u**9
        + 2.45 * u**10
    )
    return eps_arcsec / 3600.0


def right_ascension(lon_deg: float, eps_deg: float = 23.5833) -> float:
    """Right ascension (degrees, [0, 360)) of an ecliptic point (beta = 0)."""
    l = math.radians(norm360(lon_deg))
    e = math.radians(eps_deg)
    return norm360(math.degrees(math.atan2(math.sin(l) * math.cos(e), math.cos(l))))


def declination(lon_deg: float, eps_deg: float = 23.5833) -> float:
    """Declination (degrees) of an ecliptic point (beta = 0)."""
    l = math.radians(norm360(lon_deg))
    e = math.radians(eps_deg)
    return math.degrees(math.asin(math.sin(l) * math.sin(e)))


def oblique_ascension(lon_deg: float, lat_deg: float, eps_deg: float = 23.5833) -> float:
    """Oblique ascension (degrees, [0, 360)) of an ecliptic degree at geographic latitude."""
    ra = right_ascension(lon_deg, eps_deg)
    dec = math.radians(declination(lon_deg, eps_deg))
    phi = math.radians(lat_deg)
    x = math.tan(phi) * math.tan(dec)
    if abs(x) >= 1.0:
        raise ValueError(f"Circumpolar ecliptic point at lat={lat_deg}° for lon={lon_deg}°")
    ad = math.degrees(math.asin(x))
    return norm360(ra - ad)


def mc_from_ramc(ramc_deg: float, eps_deg: float = 23.5833) -> float:
    """Ecliptic longitude of Midheaven (MC) from Right Ascension of Midheaven (RAMC)."""
    r = math.radians(norm360(ramc_deg))
    e = math.radians(eps_deg)
    return norm360(math.degrees(math.atan2(math.sin(r), math.cos(r) * math.cos(e))))


def ramc_from_mc(mc_deg: float, eps_deg: float = 23.5833) -> float:
    """RAMC (degrees, [0, 360)) corresponding to ecliptic Midheaven longitude."""
    return right_ascension(mc_deg, eps_deg)


def asc_from_ramc(ramc_deg: float, lat_deg: float, eps_deg: float = 23.5833) -> float:
    """Ecliptic Ascendant longitude (degrees, [0, 360)) from RAMC and latitude."""
    r = math.radians(norm360(ramc_deg))
    e = math.radians(eps_deg)
    phi = math.radians(lat_deg)
    y = math.cos(r)
    x = -(math.sin(r) * math.cos(e) + math.tan(phi) * math.sin(e))
    return norm360(math.degrees(math.atan2(y, x)))


def asc_from_oa(oa_deg: float, lat_deg: float, eps_deg: float = 23.5833) -> float:
    """Invert oblique_ascension(lam, lat) == oa_deg via exact RAMC identity (OA(ASC) = RAMC + 90°)."""
    ramc = norm360(oa_deg - 90.0)
    return asc_from_ramc(ramc, lat_deg, eps_deg)


@dataclass(frozen=True)
class LatitudeSolution:
    """Result of solving geographic latitude from an (ASC, MC) pair."""

    feasible: bool
    latitude_deg: Optional[float]
    ramc_deg: float
    asc_oa_implied_deg: float
    asc_ra_deg: float
    asc_dec_deg: float
    note: str


def solve_latitude_from_asc_mc(
    asc_deg: float,
    mc_deg: float,
    eps_deg: float = 23.5833,
) -> LatitudeSolution:
    """Solve geographic latitude φ directly from ecliptic Ascendant and Midheaven.

    Uses the exact spherical identity:
        OA(ASC) = RAMC + 90°  =>  AD(ASC) = RA(ASC) - (RAMC + 90°)
        sin(AD) = tan(φ) * tan(δ(ASC))  =>  tan(φ) = sin(AD) / tan(δ(ASC))

    Checks both quadrant validity (ASC must lie within ~180° east of MC) and
    returns feasible=False when the printed pair is geometrically impossible on Earth
    (or indeterminate when ASC sits on the vernal/autumnal equinox, δ = 0).
    """
    ramc = ramc_from_mc(mc_deg, eps_deg)
    oa_req = norm360(ramc + 90.0)
    ra_asc = right_ascension(asc_deg, eps_deg)
    dec_asc = declination(asc_deg, eps_deg)
    ad_deg = signed_diff(ra_asc, oa_req)

    # Ascendant must be within (-90°, +90°) of OA = RAMC + 90° (normal eastern horizon)
    if abs(ad_deg) >= 89.5:
        return LatitudeSolution(
            feasible=False,
            latitude_deg=None,
            ramc_deg=ramc,
            asc_oa_implied_deg=oa_req,
            asc_ra_deg=ra_asc,
            asc_dec_deg=dec_asc,
            note=f"Geometrically impossible pair: implied ascensional difference {ad_deg:+.2f}° exceeds horizon bounds.",
        )

    tan_dec = math.tan(math.radians(dec_asc))
    if abs(tan_dec) < 1e-4:
        # Near 0° Aries / 0° Libra, RA(ASC) == OA(ASC) for every latitude
        if abs(ad_deg) < 1.5:
            return LatitudeSolution(
                feasible=True,
                latitude_deg=None,
                ramc_deg=ramc,
                asc_oa_implied_deg=oa_req,
                asc_ra_deg=ra_asc,
                asc_dec_deg=dec_asc,
                note="Ascendant sits on the equinoctial point (δ ≈ 0°); latitude is mathematically indeterminate.",
            )
        return LatitudeSolution(
            feasible=False,
            latitude_deg=None,
            ramc_deg=ramc,
            asc_oa_implied_deg=oa_req,
            asc_ra_deg=ra_asc,
            asc_dec_deg=dec_asc,
            note=f"Equinoctial Ascendant requires RAMC+90° ≈ RA(ASC), but discrepancy is {ad_deg:+.2f}°.",
        )

    tan_phi = math.sin(math.radians(ad_deg)) / tan_dec
    phi = math.degrees(math.atan(tan_phi))
    # Verify round-trip asc_from_ramc(ramc, phi) == asc_deg
    check_asc = asc_from_ramc(ramc, phi, eps_deg)
    err = abs(signed_diff(check_asc, asc_deg))
    if abs(phi) > 66.5 or err > 0.5:
        return LatitudeSolution(
            feasible=False,
            latitude_deg=phi if abs(phi) <= 90 else None,
            ramc_deg=ramc,
            asc_oa_implied_deg=oa_req,
            asc_ra_deg=ra_asc,
            asc_dec_deg=dec_asc,
            note=f"Implied latitude {phi:+.2f}° lies outside classical climes or fails hemisphere verification (err {err:.2f}°).",
        )

    hem = "N" if phi >= 0 else "S"
    return LatitudeSolution(
        feasible=True,
        latitude_deg=phi,
        ramc_deg=ramc,
        asc_oa_implied_deg=oa_req,
        asc_ra_deg=ra_asc,
        asc_dec_deg=dec_asc,
        note=f"Exact spherical fit at {abs(phi):.2f}° {hem} (obliquity {eps_deg:.2f}°).",
    )
