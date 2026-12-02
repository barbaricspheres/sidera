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

SIGN_GLYPHS: dict[str, int] = {
    "♈": 0,
    "♉": 1,
    "♊": 2,
    "♋": 3,
    "♌": 4,
    "♍": 5,
    "♎": 6,
    "♏": 7,
    "♐": 8,
    "♑": 9,
    "♒": 10,
    "♓": 11,
}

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
_SIGN_MAP.update(SIGN_GLYPHS)


def norm360(deg: float) -> float:
    """Normalize an angle in degrees to [0, 360)."""
    return deg % 360.0


def signed_diff(a: float, b: float) -> float:
    """Signed shortest angular difference (a - b) in degrees on (-180, +180]."""
    d = (a - b + 180.0) % 360.0 - 180.0
    return 180.0 if d == -180.0 else d


def format_hist_year(astro_year: int) -> str:
    """Format an astronomical year (where 0 = 1 BC, -5 = 6 BC) into historical BC/AD."""
    if astro_year <= 0:
        return f"{1 - astro_year} BC"
    return f"AD {astro_year}"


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


_TOKEN_RE = re.compile(r"[A-Za-z]+|[♈♉♊♋♌♍♎♏♐♑♒♓]|\d+(?:\.\d+)?")


def parse_lon(text: str) -> float:
    """Parse human-readable ecliptic longitude strings into decimal degrees [0, 360).

    Supports all standard historical, philological, and traditional notations:
      - Sign last:   "5°30' Gemini", "05°30′12″ Gem", "13 35 27 Pisces"
      - Sign middle: "5° Gemini 30'", "13° Pisces 53'", "08 Aqr 38" (Dykes / Solar Fire style)
      - Sign first:  "Libra 27°54'", "Scorpio 20.77", "Leo 17"
      - Glyphs:      "5° ♊ 30'", "27°54′ ♎"
      - Raw decimal: "207.9"
    """
    s = text.strip()
    # Remove variation selectors attached to Unicode zodiac glyphs
    s = s.replace("\ufe0e", "").replace("\ufe0f", "")
    try:
        return norm360(float(s))
    except ValueError:
        pass

    tokens = _TOKEN_RE.findall(s)
    if not tokens:
        raise ValueError(f"Unrecognized longitude string: {text!r}")

    # Ignore unit letters 'd', 'm', 's' only when attached to numbers
    cleaned: list[str] = []
    for tok in tokens:
        low = tok.lower()
        if low in ("d", "m", "s", "deg", "min", "sec") and low not in _SIGN_MAP:
            continue
        cleaned.append(tok)

    sign_positions = [i for i, t in enumerate(cleaned) if t.lower() in _SIGN_MAP]
    if len(sign_positions) != 1:
        raise ValueError(f"Unrecognized longitude string (expected exactly one zodiac sign): {text!r}")

    s_pos = sign_positions[0]
    s_idx = _SIGN_MAP[cleaned[s_pos].lower()]
    num_tokens = [t for i, t in enumerate(cleaned) if i != s_pos]
    if not (1 <= len(num_tokens) <= 3):
        raise ValueError(f"Expected 1 to 3 numeric components (deg [min [sec]]) in {text!r}")

    try:
        nums = [float(x) for x in num_tokens]
    except ValueError as exc:
        raise ValueError(f"Non-numeric degree/minute token in {text!r}") from exc

    deg_f = nums[0]
    min_f = nums[1] if len(nums) >= 2 else 0.0
    sec_f = nums[2] if len(nums) >= 3 else 0.0
    if not (0.0 <= deg_f < 30.0 + 1e-9):
        raise ValueError(f"In-sign degree must be in [0, 30), got {deg_f} in {text!r}")
    if not (0.0 <= min_f < 60.0 + 1e-9) or not (0.0 <= sec_f < 60.0 + 1e-9):
        raise ValueError(f"Minutes/seconds must be in [0, 60), got {min_f}, {sec_f} in {text!r}")

    return norm360(s_idx * 30.0 + deg_f + min_f / 60.0 + sec_f / 3600.0)


def mean_obliquity(year: float) -> float:
    """Mean obliquity of the ecliptic (degrees) via Laskar/Meeus Ch. 22 polynomial.

    Accurate to < 1 arcsecond across ~2000 BC to AD 3000.
    For historical medieval tables, callers may also pass explicit classical values
    such as 23.5833° (al-Maʾmūn / 23°35′) or 23.8556° (Ptolemy / 23°51′20″).
    """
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
    """Solve geographic latitude φ directly from ecliptic Ascendant and Midheaven."""
    ramc = ramc_from_mc(mc_deg, eps_deg)
    oa_req = norm360(ramc + 90.0)
    ra_asc = right_ascension(asc_deg, eps_deg)
    dec_asc = declination(asc_deg, eps_deg)
    ad_deg = signed_diff(ra_asc, oa_req)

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
