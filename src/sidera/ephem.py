"""Clean Swiss Ephemeris interface for historical astronomy and pre-modern horoscopy.

Supports tropical, Sasanian sidereal (SIDM_SASSANIAN), and Fagan-Bradley sidereal
zodiacs; proleptic Julian vs. Gregorian calendar conversions; Aries ingresses;
and exact planetary positions with optional Swiss ephemeris data files or Moshier
fallback (zero external data-file requirement out of the box).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

import swisseph as swe

from .core import norm360, signed_diff

PLANETS: dict[str, int] = {
    "Sun": swe.SUN,
    "Moon": swe.MOON,
    "Mercury": swe.MERCURY,
    "Venus": swe.VENUS,
    "Mars": swe.MARS,
    "Jupiter": swe.JUPITER,
    "Saturn": swe.SATURN,
    "MeanNode": swe.MEAN_NODE,
    "TrueNode": swe.TRUE_NODE,
}

SEVEN_CLASSICAL: tuple[str, ...] = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")

ZODIAC_MODES: dict[str, Optional[int]] = {
    "tropical": None,
    "sassanian": swe.SIDM_SASSANIAN,
    "sasanian": swe.SIDM_SASSANIAN,
    "fagan_bradley": swe.SIDM_FAGAN_BRADLEY,
    "lahiri": swe.SIDM_LAHIRI,
}


def _ephe_flag() -> int:
    """Use Swiss ephemeris files if SIDERA_EPHE_PATH is set and non-empty, else Moshier."""
    ephe_path = os.environ.get("SIDERA_EPHE_PATH") or os.environ.get("SE_EPHE_PATH")
    if ephe_path and os.path.isdir(ephe_path):
        swe.set_ephe_path(ephe_path)
        return swe.FLG_SWIEPH | swe.FLG_SPEED
    return swe.FLG_MOSEPH | swe.FLG_SPEED


def calendar_for_year(
    year: int,
    calendar: str = "historical",
    month: int = 1,
    day: int = 1,
) -> int:
    """Resolve calendar flag: 'historical' uses Julian before 1582-10-15, Gregorian from 1582-10-15.

    Raises ValueError if a non-existent Gregorian reform gap date (1582-10-05..1582-10-14)
    is requested under 'historical' mode.
    """
    c = calendar.lower()
    if c == "julian":
        return swe.JUL_CAL
    if c == "gregorian":
        return swe.GREG_CAL
    if c == "historical":
        if year == 1582 and month == 10 and 5 <= day <= 14:
            raise ValueError(
                f"1582-10-{day:02d} does not exist in the historical Julian/Gregorian calendar "
                "(skipped by the Oct 1582 Gregorian reform); specify calendar='julian' or 'gregorian'."
            )
        return swe.JUL_CAL if (year, month, day) < (1582, 10, 15) else swe.GREG_CAL
    raise ValueError(f"Unknown calendar mode: {calendar!r}")


def julday(
    year: int,
    month: int,
    day: int,
    hour_ut: float = 0.0,
    calendar: str = "historical",
) -> float:
    """Convert calendar date (astronomical year numbering: 1 BC = 0) to Julian Day UT."""
    cal = calendar_for_year(year, calendar, month=month, day=day)
    return float(swe.julday(year, month, day, hour_ut, cal))


def revjul(jd_ut: float, calendar: str = "historical") -> tuple[int, int, int, float]:
    """Convert Julian Day UT to (year, month, day, hour_ut)."""
    c = calendar.lower()
    if c == "historical":
        # 1582-10-15 Gregorian = JD 2299160.5
        cal = swe.JUL_CAL if jd_ut < 2299160.5 else swe.GREG_CAL
    elif c == "julian":
        cal = swe.JUL_CAL
    elif c == "gregorian":
        cal = swe.GREG_CAL
    else:
        raise ValueError(f"Unknown calendar mode: {calendar!r}")
    y, m, d, h = swe.revjul(jd_ut, cal)
    return int(y), int(m), int(d), float(h)


def format_jd(jd_ut: float, calendar: str = "historical", tz_hours: float = 0.0) -> str:
    """Format a Julian Day UT as YYYY-MM-DD HH:MM:SS (with calendar tag for Julian dates)."""
    shifted = jd_ut + tz_hours / 24.0
    y, m, d, h = revjul(shifted, calendar=calendar)
    total_sec = int(round(h * 3600.0))
    if total_sec >= 86400:
        shifted = julday(y, m, d, 0.0, calendar=calendar) + 1.0
        y, m, d, _ = revjul(shifted, calendar=calendar)
        total_sec -= 86400
    hh, rem = divmod(total_sec, 3600)
    mm, ss = divmod(rem, 60)
    c = calendar.lower()
    cal_tag = "Jul" if (c == "julian" or (c == "historical" and shifted < 2299160.5)) else "Greg"
    if tz_hours == 0.0:
        tz_str = "UT"
    else:
        sign = "+" if tz_hours >= 0 else "-"
        tz_total_min = int(round(abs(tz_hours) * 60.0))
        tz_hh, tz_mm = divmod(tz_total_min, 60)
        tz_str = f"UT{sign}{tz_hh:02d}:{tz_mm:02d}"
    return f"{y:+05d}-{m:02d}-{d:02d} {hh:02d}:{mm:02d}:{ss:02d} {tz_str} ({cal_tag})" if y <= 0 else f"{y:04d}-{m:02d}-{d:02d} {hh:02d}:{mm:02d}:{ss:02d} {tz_str} ({cal_tag})"


@dataclass(frozen=True)
class PlanetState:
    name: str
    lon: float
    lat: float
    speed: float

    @property
    def retrograde(self) -> bool:
        return self.speed < 0.0


def planet_state(jd_ut: float, body_name: str, zodiac: str = "tropical") -> PlanetState:
    """Compute ecliptic longitude, latitude, and daily longitude speed for a planet."""
    if body_name not in PLANETS:
        raise ValueError(f"Unknown body: {body_name!r}")
    z = zodiac.lower()
    if z not in ZODIAC_MODES:
        raise ValueError(f"Unknown zodiac mode: {zodiac!r}")
    flag = _ephe_flag()
    sid_mode = ZODIAC_MODES[z]
    if sid_mode is not None:
        swe.set_sid_mode(sid_mode)
        flag |= swe.FLG_SIDEREAL
    res, _ = swe.calc_ut(jd_ut, PLANETS[body_name], flag)
    return PlanetState(
        name=body_name,
        lon=norm360(float(res[0])),
        lat=float(res[1]),
        speed=float(res[3]),
    )


def all_planets(
    jd_ut: float,
    zodiac: str = "tropical",
    include_nodes: bool = True,
) -> dict[str, PlanetState]:
    """Compute states for the seven classical planets (and optionally Mean/True Node)."""
    names = list(SEVEN_CLASSICAL) + (["MeanNode", "TrueNode"] if include_nodes else [])
    return {n: planet_state(jd_ut, n, zodiac=zodiac) for n in names}


def angles_at(
    jd_ut: float,
    lat_deg: float,
    lon_deg: float,
    zodiac: str = "tropical",
    house_system: bytes = b"W",
) -> tuple[float, float]:
    """Compute (Ascendant, Midheaven) longitudes at (jd_ut, lat_deg, lon_deg)."""
    z = zodiac.lower()
    if z not in ZODIAC_MODES:
        raise ValueError(f"Unknown zodiac mode: {zodiac!r}")
    sid_mode = ZODIAC_MODES[z]
    if sid_mode is not None:
        swe.set_sid_mode(sid_mode)
        _, ascmc = swe.houses_ex(jd_ut, lat_deg, lon_deg, house_system, swe.FLG_SIDEREAL)
    else:
        _, ascmc = swe.houses(jd_ut, lat_deg, lon_deg, house_system)
    return norm360(float(ascmc[0])), norm360(float(ascmc[1]))


def solar_ingress_jd(
    year: int,
    target_lon_deg: float = 0.0,
    zodiac: str = "tropical",
    calendar: str = "historical",
) -> float:
    """Solve exact Julian Day UT when the Sun reaches target_lon_deg (default 0° Aries)."""
    z = zodiac.lower()
    if z not in ZODIAC_MODES:
        raise ValueError(f"Unknown zodiac mode: {zodiac!r}")
    # Rough month estimate from target_lon_deg (0° Ari ≈ Mar 20)
    approx_day_of_year = 79.0 + (norm360(target_lon_deg) / 360.0) * 365.2422
    jd = julday(year, 1, 1, 0.0, calendar=calendar) + approx_day_of_year
    if z in ("sassanian", "sasanian") and year < 1500:
        jd += 1.5
    for _ in range(50):
        sun = planet_state(jd, "Sun", zodiac=z)
        diff = signed_diff(sun.lon, target_lon_deg)
        jd -= diff / max(sun.speed, 0.90)
        if abs(diff) < 1e-8:
            break
    return jd


def jd_from_local_apparent_time(
    year: int,
    month: int,
    day: int,
    lat_hours: float,
    lon_deg: float,
    calendar: str = "historical",
) -> tuple[float, float, float]:
    """Solve (jd_ut, armc_deg, obliquity_deg) for a date and Local Apparent Time (LAT).

    Used to reproduce historical charts cast in local apparent solar time (sundial /
    equinoctial hours), such as Abu Ma'shar's 571, 749, and 809 charts.
    """
    jd = julday(year, month, day, lat_hours - lon_deg / 15.0, calendar=calendar)
    flag = _ephe_flag() | swe.FLG_EQUATORIAL
    armc = 0.0
    eps = 23.58
    for _ in range(6):
        sun_ra = float(swe.calc_ut(jd, swe.SUN, flag)[0][0])
        eps = float(swe.calc_ut(jd, swe.ECL_NUT, 0)[0][0])
        armc = norm360(sun_ra + (lat_hours - 12.0) * 15.0)
        lst = norm360(swe.sidtime(jd) * 15.0 + lon_deg)
        jd += signed_diff(armc, lst) / 360.985647
    return jd, armc, eps


def cast_chart_at_lat(
    year: int,
    month: int,
    day: int,
    lat_hours: float,
    lat_deg: float,
    lon_deg: float,
    calendar: str = "historical",
) -> dict[str, object]:
    """Cast a chart from date + Local Apparent Time and return angles + tropical & Sasanian positions."""
    jd, armc, eps = jd_from_local_apparent_time(year, month, day, lat_hours, lon_deg, calendar=calendar)
    _, ascmc = swe.houses_armc(armc, lat_deg, eps, b"W")
    trop = all_planets(jd, zodiac="tropical", include_nodes=False)
    sun_sas = planet_state(jd, "Sun", zodiac="sassanian")
    return {
        "jd_ut": jd,
        "date_ut": format_jd(jd, calendar=calendar),
        "armc_deg": armc,
        "obliquity_deg": eps,
        "asc_deg": norm360(float(ascmc[0])),
        "mc_deg": norm360(float(ascmc[1])),
        "planets_tropical": trop,
        "sun_sassanian_deg": sun_sas.lon,
    }
