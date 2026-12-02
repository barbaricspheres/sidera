"""Geographic rising-sign and pivot-band mapper for historical and modern ingresses.

Addresses the regional/imperial chorography problem raised in medieval mundane
manuals (e.g., Musa b. Nawbakht, Periods & Epochs §13): determining exactly which
historical capitals and longitude strips share a given rising sign or angular
planet at an ingress or eclipse.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .core import SIGNS, format_lon, sign_index
from .ephem import angles_at, planet_state, solar_ingress_jd

HISTORICAL_CAPITALS: tuple[tuple[str, float, float], ...] = (
    ("Washington, D.C.", 38.90, -77.04),
    ("London", 51.51, -0.13),
    ("Paris", 48.86, 2.35),
    ("Toledo", 39.86, -4.02),
    ("Cordoba", 37.88, -4.78),
    ("Rome", 41.90, 12.50),
    ("Sarajevo", 43.86, 18.41),
    ("Constantinople / Istanbul", 41.01, 28.98),
    ("Cairo", 30.04, 31.24),
    ("Ankara", 39.93, 32.86),
    ("Jerusalem", 31.78, 35.22),
    ("Damascus", 33.51, 36.29),
    ("Moscow", 55.75, 37.62),
    ("Mecca", 21.42, 39.83),
    ("Baghdad", 33.31, 44.37),
    ("Riyadh", 24.71, 46.68),
    ("Baku", 40.41, 49.87),
    ("Tehran", 35.69, 51.42),
    ("Doha", 25.29, 51.53),
    ("Nishapur / Balkh", 36.45, 62.80),
    ("Kabul", 34.53, 69.17),
    ("Islamabad", 33.69, 73.05),
    ("Ujjain", 23.18, 75.78),
    ("Delhi", 28.61, 77.21),
    ("Beijing", 39.90, 116.40),
    ("Tokyo", 35.68, 139.65),
)


@dataclass(frozen=True)
class CapitalIngressRow:
    capital: str
    lat_deg: float
    lon_deg: float
    asc_deg: float
    asc_sign: str
    mc_deg: float
    mc_sign: str
    angular_planets: list[str]  # planets in whole-sign 1st, 4th, 7th, or 10th from ASC


def ingress_capital_band(
    year: int,
    target_lon_deg: float = 0.0,
    zodiac: str = "tropical",
    capitals: tuple[tuple[str, float, float], ...] = HISTORICAL_CAPITALS,
    highlight_sign: Optional[str] = None,
) -> list[CapitalIngressRow]:
    """Cast a solar ingress across historical/modern capitals and flag whole-sign pivot planets."""
    jd = solar_ingress_jd(year, target_lon_deg=target_lon_deg, zodiac=zodiac, calendar="historical")
    planets = {
        name: sign_index(planet_state(jd, name, zodiac=zodiac).lon)
        for name in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")
    }
    rows: list[CapitalIngressRow] = []
    for cname, lat, lon in capitals:
        asc, mc = angles_at(jd, lat, lon, zodiac=zodiac)
        a_idx = sign_index(asc)
        m_idx = sign_index(mc)
        if highlight_sign and SIGNS[a_idx].lower() != highlight_sign.lower():
            continue
        stakes = {a_idx, (a_idx + 3) % 12, (a_idx + 6) % 12, (a_idx + 9) % 12}
        ang = [f"{p} (H{((ps - a_idx) % 12) + 1})" for p, ps in planets.items() if ps in stakes]
        rows.append(
            CapitalIngressRow(
                capital=cname,
                lat_deg=lat,
                lon_deg=lon,
                asc_deg=asc,
                asc_sign=SIGNS[a_idx],
                mc_deg=mc,
                mc_sign=SIGNS[m_idx],
                angular_planets=ang,
            )
        )
    return rows


@dataclass(frozen=True)
class LongitudeStripResult:
    latitude_deg: float
    matching_longitudes_deg: list[float]
    min_lon_deg: Optional[float]
    max_lon_deg: Optional[float]
    globe_fraction_pct: float
    matching_capitals: list[str]


def longitude_strip_for_signs(
    constraints: list[tuple[int, str]],
    latitude_deg: float = 35.69,
    zodiac: str = "tropical",
    step_deg: float = 0.5,
) -> LongitudeStripResult:
    """Find the exact longitude strip at a latitude satisfying one or more (ingress_year, asc_sign) locks.

    Example: constraints=[(2020, 'Aries'), (2025, 'Cancer')] at lat=35.69°N reproduces the
    ~19° Middle Eastern band (34.5°E to 53.5°E, ~5.4% of the circle) containing Tehran,
    Baghdad, Riyadh, Doha, Baku, Jerusalem, and Moscow.
    """
    jds = [
        (solar_ingress_jd(yr, 0.0, zodiac=zodiac, calendar="historical"), sname.lower())
        for yr, sname in constraints
    ]
    n_steps = int(round(360.0 / step_deg))
    matches: list[float] = []
    for i in range(n_steps):
        lon = -180.0 + i * step_deg
        ok = True
        for jd, want in jds:
            asc, _ = angles_at(jd, latitude_deg, lon, zodiac=zodiac)
            if SIGNS[sign_index(asc)].lower() != want:
                ok = False
                break
        if ok:
            matches.append(lon)

    cap_hits: list[str] = []
    for cname, clat, clon in HISTORICAL_CAPITALS:
        ok = True
        for jd, want in jds:
            asc, _ = angles_at(jd, clat, clon, zodiac=zodiac)
            if SIGNS[sign_index(asc)].lower() != want:
                ok = False
                break
        if ok:
            cap_hits.append(cname)

    return LongitudeStripResult(
        latitude_deg=latitude_deg,
        matching_longitudes_deg=matches,
        min_lon_deg=min(matches) if matches else None,
        max_lon_deg=max(matches) if matches else None,
        globe_fraction_pct=(len(matches) / n_steps) * 100.0,
        matching_capitals=cap_hits,
    )
