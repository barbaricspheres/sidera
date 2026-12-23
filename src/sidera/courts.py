"""Renaissance court astrology: planetary hours, decumbiture, and cosmological geometry.

Three tool groups for the working practice of fifteenth- and sixteenth-century court and
university astrologers, and for the cosmological debates that surrounded them:

1. Seasonal hours (*horae inaequales*) and Chaldean planetary hours
   (:func:`planetary_hours_at`). Day and night are each split into twelve equal parts
   between true sunrise and sunset; the planetary day begins at sunrise and is named for
   the ruler of its first hour.

2. Medical decumbiture and Galenic critical days (:func:`compute_decumbiture_crises`).
   The Moon's progress from its place at the onset of illness (the *decubitus*) is timed to
   each 45-degree station: the quarters (90, 180, 270 degrees) are the crises of the 7th,
   14th and 21st days in the Galenic scheme; the octants (45, 135, 225, 315) are the
   intercalary "indicative" days; 360 degrees is the lunar return.

3. Cosmological comparator (:data:`COSMOLOGICAL_MODELS`,
   :func:`compare_cosmological_distances`, :func:`comet_parallax_sphere_test`): Ptolemy's
   nested-sphere distances from the *Planetary Hypotheses* (in Earth radii), Copernicus's
   heliocentric radii from *De revolutionibus* (1543), the Tychonic geoheliocentric system
   with its crossing Mars and Sun orbits, and the parallax arguments over the comet of
   1577 that turned against solid celestial spheres.

Time conventions. All functions take and return Julian Days in UT. Use
:func:`jd_from_local_mean_time` to convert a recorded local clock time (local mean time,
the usual assumption for Renaissance and ancient records) into UT.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from .core import norm360, signed_diff
from .ephem import format_jd, julday, planet_state, revjul
from .phasis import SUN_APPARENT_HORIZON_DEG, sun_altitude

# ---------------------------------------------------------------------------
# Calendar helpers
# ---------------------------------------------------------------------------

WEEKDAYS: tuple[str, ...] = ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
DAY_RULERS: tuple[str, ...] = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
CHALDEAN_ORDER: tuple[str, ...] = ("Saturn", "Jupiter", "Mars", "Sun", "Venus", "Mercury", "Moon")


def jd_from_local_mean_time(
    year: int, month: int, day: int, hour_local: float, lon_deg: float, calendar: str = "historical"
) -> float:
    """UT Julian Day for a local-mean-time clock reading at east longitude ``lon_deg``."""
    return julday(year, month, day, hour_local - lon_deg / 15.0, calendar=calendar)


def weekday_index(jd_local: float) -> int:
    """Weekday (0 = Sunday .. 6 = Saturday) of the civil date containing a *local* JD."""
    return int((math.floor(jd_local + 0.5) + 1) % 7)


def civil_weekday(jd_ut: float, lon_deg: float) -> str:
    """Civil (midnight-to-midnight, local mean time) weekday of an instant."""
    return WEEKDAYS[weekday_index(jd_ut + lon_deg / 360.0)]


# ---------------------------------------------------------------------------
# Sunrise / sunset
# ---------------------------------------------------------------------------


def _sun_crossing(jd_a: float, jd_b: float, lat: float, lon: float, h0: float) -> float:
    fa = sun_altitude(jd_a, lat, lon) - h0
    for _ in range(50):
        mid = 0.5 * (jd_a + jd_b)
        fm = sun_altitude(mid, lat, lon) - h0
        if (fm > 0) == (fa > 0):
            jd_a, fa = mid, fm
        else:
            jd_b = mid
        if jd_b - jd_a < 1e-7:
            break
    return 0.5 * (jd_a + jd_b)


def sun_horizon_crossings(
    jd_start: float, jd_end: float, lat_deg: float, lon_deg: float, h0_deg: float = SUN_APPARENT_HORIZON_DEG
) -> list[tuple[float, str]]:
    """All sunrises ('rise') and sunsets ('set') between two UT instants (20-minute scan + bisection)."""
    step = 1.0 / 72.0
    out: list[tuple[float, str]] = []
    t = jd_start
    f_prev = sun_altitude(t, lat_deg, lon_deg) - h0_deg
    while t < jd_end:
        t2 = min(t + step, jd_end)
        f2 = sun_altitude(t2, lat_deg, lon_deg) - h0_deg
        if (f_prev <= 0) != (f2 <= 0):
            x = _sun_crossing(t, t2, lat_deg, lon_deg, h0_deg)
            out.append((x, "rise" if f2 > 0 else "set"))
        t, f_prev = t2, f2
    return out


# ---------------------------------------------------------------------------
# Seasonal and planetary hours
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PlanetaryHour:
    jd_ut: float
    is_day: bool
    seasonal_hour: int  # 1..12 within day or night
    hour_of_planetary_day: int  # 1..24 counted from sunrise
    hour_fraction: float  # position within the current hour, 0..1
    seasonal_hours_elapsed: float  # e.g. 3.42 = 3 full hours elapsed since sunrise/sunset
    hour_length_minutes: float
    day_hour_length_minutes: float
    night_hour_length_minutes: float
    sunrise_jd: float
    sunset_jd: float
    next_sunrise_jd: float
    planetary_day_ruler: str
    planetary_day_name: str
    civil_weekday: str
    hour_ruler: str
    hour_start_jd: float
    hour_end_jd: float

    def as_dict(self) -> dict[str, object]:
        return dict(self.__dict__)


def planetary_hours_at(
    jd_ut: float,
    lat_deg: float,
    lon_deg: float,
    h0_deg: float = SUN_APPARENT_HORIZON_DEG,
) -> PlanetaryHour:
    """Seasonal hour and Chaldean planetary hour at an instant.

    The planetary day runs from sunrise to the next sunrise and takes its ruler from the
    civil weekday of that sunrise (Sunday = Sun ... Saturday = Saturn). Hours of the day and
    hours of the night are each one twelfth of the actual light or dark interval; hour
    rulers follow the Chaldean order (Saturn, Jupiter, Mars, Sun, Venus, Mercury, Moon)
    starting from the day ruler. ``h0_deg`` sets the solar altitude defining sunrise
    (default: upper limb on the refracted horizon; pass 0.0 for the Sun's centre on the
    geometric horizon).
    """
    events = sun_horizon_crossings(jd_ut - 1.5, jd_ut + 1.5, lat_deg, lon_deg, h0_deg)
    rises = [t for t, k in events if k == "rise"]
    sets = [t for t, k in events if k == "set"]
    prev_rise = max((t for t in rises if t <= jd_ut), default=None)
    if prev_rise is None:
        raise ValueError("No sunrise found within 36 h (polar day/night?)")
    next_rise = min((t for t in rises if t > jd_ut), default=None)
    sunset = min((t for t in sets if t > prev_rise), default=None)
    if next_rise is None or sunset is None or sunset > next_rise:
        raise ValueError("Sun does not rise and set normally on this date at this latitude")
    day_len = (sunset - prev_rise) / 12.0
    night_len = (next_rise - sunset) / 12.0
    if jd_ut < sunset:
        is_day, start, hl = True, prev_rise, day_len
    else:
        is_day, start, hl = False, sunset, night_len
    elapsed = (jd_ut - start) / hl
    idx = min(12, int(math.floor(elapsed)) + 1)
    hour_of_day = idx if is_day else 12 + idx
    wd = weekday_index(prev_rise + lon_deg / 360.0)
    day_ruler = DAY_RULERS[wd]
    start_i = CHALDEAN_ORDER.index(day_ruler)
    hour_ruler = CHALDEAN_ORDER[(start_i + hour_of_day - 1) % 7]
    h_start = start + (idx - 1) * hl
    return PlanetaryHour(
        jd_ut=jd_ut,
        is_day=is_day,
        seasonal_hour=idx,
        hour_of_planetary_day=hour_of_day,
        hour_fraction=elapsed - (idx - 1),
        seasonal_hours_elapsed=elapsed,
        hour_length_minutes=hl * 1440.0,
        day_hour_length_minutes=day_len * 1440.0,
        night_hour_length_minutes=night_len * 1440.0,
        sunrise_jd=prev_rise,
        sunset_jd=sunset,
        next_sunrise_jd=next_rise,
        planetary_day_ruler=day_ruler,
        planetary_day_name=WEEKDAYS[wd],
        civil_weekday=civil_weekday(jd_ut, lon_deg),
        hour_ruler=hour_ruler,
        hour_start_jd=h_start,
        hour_end_jd=h_start + hl,
    )


def planetary_hour_table(jd_ut: float, lat_deg: float, lon_deg: float) -> list[dict[str, object]]:
    """All 24 planetary hours of the planetary day containing ``jd_ut``."""
    ph = planetary_hours_at(jd_ut, lat_deg, lon_deg)
    dl = (ph.sunset_jd - ph.sunrise_jd) / 12.0
    nl = (ph.next_sunrise_jd - ph.sunset_jd) / 12.0
    start_i = CHALDEAN_ORDER.index(ph.planetary_day_ruler)
    rows: list[dict[str, object]] = []
    for n in range(1, 25):
        if n <= 12:
            s = ph.sunrise_jd + (n - 1) * dl
            e = s + dl
        else:
            s = ph.sunset_jd + (n - 13) * nl
            e = s + nl
        rows.append({
            "hour": n,
            "is_day": n <= 12,
            "seasonal_hour": n if n <= 12 else n - 12,
            "ruler": CHALDEAN_ORDER[(start_i + n - 1) % 7],
            "start_jd": s,
            "end_jd": e,
        })
    return rows


def elect_planetary_hour_windows(
    jd_start: float, jd_end: float, lat_deg: float, lon_deg: float, ruler: str
) -> list[dict[str, object]]:
    """Every planetary hour ruled by ``ruler`` between two UT instants (court-election helper)."""
    if ruler not in CHALDEAN_ORDER:
        raise ValueError(f"Unknown planet {ruler!r}")
    out: list[dict[str, object]] = []
    t = jd_start
    seen: set[int] = set()
    while t < jd_end:
        table = planetary_hour_table(t, lat_deg, lon_deg)
        for row in table:
            key = int(round(row["start_jd"] * 1e5))  # type: ignore[operator]
            if row["ruler"] == ruler and row["end_jd"] > jd_start and row["start_jd"] < jd_end and key not in seen:  # type: ignore[operator]
                seen.add(key)
                out.append(row)
        t = table[-1]["end_jd"] + 1e-4  # type: ignore[operator]
    return out


# ---------------------------------------------------------------------------
# Court practice reference (Milan / Sforza)
# ---------------------------------------------------------------------------

SFORZA_COURT_WORKFLOW: tuple[dict[str, str], ...] = (
    {"step": "nativity", "task": "Cast and revise the ruler's nativity; recompute annual revolutions (solar returns)."},
    {"step": "annual_judgement", "task": "Issue the yearly prognostication (iudicium) from the Aries ingress and eclipses."},
    {"step": "election", "task": "Elect hours for departures, entries into cities, ceremonies, and military moves."},
    {"step": "interrogation", "task": "Answer horary questions put by the ruler or his officials."},
    {"step": "medicine", "task": "Time bloodletting and purges; judge the course of illness from the decumbiture."},
)
"""Generic outline of the duties of a fifteenth-century Milanese court astrologer, as
described in the historical literature on the Sforza court (e.g. Azzolini 2013). The
tools in this module cover the election (planetary hours) and medicine (decumbiture)
steps."""


# ---------------------------------------------------------------------------
# Decumbiture and critical days
# ---------------------------------------------------------------------------

CRISIS_STATIONS: tuple[tuple[int, str, str], ...] = (
    (45, "indicative", "first octant (about day 3-4)"),
    (90, "crisis", "first quarter: crisis of the 7th day"),
    (135, "indicative", "second octant (about day 10-11)"),
    (180, "crisis", "opposition: major crisis of the 14th day"),
    (225, "indicative", "third octant (about day 17)"),
    (270, "crisis", "last quarter: crisis of the 20th-21st day"),
    (315, "indicative", "fourth octant (about day 24)"),
    (360, "return", "lunar return to the decumbiture place (about day 27-28)"),
)

MALEFICS: tuple[str, ...] = ("Saturn", "Mars")
BENEFICS: tuple[str, ...] = ("Jupiter", "Venus")
ASPECTS: dict[int, str] = {0: "conjunction", 60: "sextile", 90: "square", 120: "trine", 180: "opposition"}


def _moon_time_at_lon(jd_guess: float, target_lon: float) -> float:
    t = jd_guess
    for _ in range(30):
        m = planet_state(t, "Moon")
        d = signed_diff(m.lon, target_lon)
        t -= d / max(m.speed, 10.0)
        if abs(d) < 1e-7:
            break
    return t


def moon_aspects(jd_ut: float, orb_deg: float = 6.0) -> list[dict[str, object]]:
    """Ptolemaic aspects of the Moon to the other six planets at an instant."""
    moon = planet_state(jd_ut, "Moon")
    out: list[dict[str, object]] = []
    for p in ("Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        st = planet_state(jd_ut, p)
        sep = abs(signed_diff(moon.lon, st.lon))
        for ang, name in ASPECTS.items():
            if abs(sep - ang) <= orb_deg:
                out.append({
                    "planet": p,
                    "aspect": name,
                    "orb_deg": abs(sep - ang),
                    "nature": "malefic" if p in MALEFICS else "benefic" if p in BENEFICS else "neutral",
                })
    out.sort(key=lambda a: a["orb_deg"])  # type: ignore[arg-type,return-value]
    return out


def compute_decumbiture_crises(
    jd_onset: float,
    lat_deg: float,
    lon_deg: float,
    aspect_orb_deg: float = 6.0,
    tz_hours: Optional[float] = None,
) -> dict[str, object]:
    """Galenic critical-day schedule from the onset (decumbiture) of an illness.

    Returns the Moon's onset longitude, the planetary hour at onset, and for each 45-degree
    station the exact UT of the Moon's arrival, the elapsed days, the Moon's longitude,
    and its aspects to the malefics, benefics, Sun and Mercury, with a simple tally
    (benefic minus malefic contacts) as a reading aid. ``tz_hours`` formats local times
    (default: local mean time from ``lon_deg``).
    """
    tz = lon_deg / 15.0 if tz_hours is None else tz_hours
    moon0 = planet_state(jd_onset, "Moon")
    try:
        hour = planetary_hours_at(jd_onset, lat_deg, lon_deg).as_dict()
    except ValueError:
        hour = None
    stations: list[dict[str, object]] = []
    for deg, kind, label in CRISIS_STATIONS:
        target = norm360(moon0.lon + deg)
        t = _moon_time_at_lon(jd_onset + deg / 13.18, target)
        asp = moon_aspects(t, aspect_orb_deg)
        mal = sum(1 for a in asp if a["nature"] == "malefic")
        ben = sum(1 for a in asp if a["nature"] == "benefic")
        stations.append({
            "arc_deg": deg,
            "kind": kind,
            "label": label,
            "jd_ut": t,
            "days_after_onset": t - jd_onset,
            "date_local": format_jd(t, tz_hours=tz),
            "moon_lon": planet_state(t, "Moon").lon,
            "aspects": asp,
            "malefic_contacts": mal,
            "benefic_contacts": ben,
            "tally": ben - mal,
        })
    return {
        "jd_onset": jd_onset,
        "date_onset_local": format_jd(jd_onset, tz_hours=tz),
        "moon_lon_onset": moon0.lon,
        "moon_speed_onset": moon0.speed,
        "onset_aspects": moon_aspects(jd_onset, aspect_orb_deg),
        "planetary_hour_onset": hour,
        "stations": stations,
    }


# ---------------------------------------------------------------------------
# Cosmological comparator
# ---------------------------------------------------------------------------

EARTH_RADIUS_KM: float = 6378.137
AU_KM: float = 149_597_870.7
AU_IN_EARTH_RADII: float = AU_KM / EARTH_RADIUS_KM  # ~23,455

PTOLEMY_SPHERES_RE: dict[str, tuple[float, float]] = {
    # Planetary Hypotheses I (Goldstein 1967 reconstruction), Earth radii
    "Moon": (33.0 + 33.0 / 60.0, 64.0 + 10.0 / 60.0),
    "Mercury": (64.0 + 10.0 / 60.0, 166.0),
    "Venus": (166.0, 1079.0),
    "Sun": (1160.0, 1260.0),
    "Mars": (1260.0, 8820.0),
    "Jupiter": (8820.0, 14187.0),
    "Saturn": (14187.0, 19865.0),
}
PTOLEMY_FIXED_STARS_RE: float = 20000.0

COPERNICUS_RADII_AU: dict[str, float] = {
    # De revolutionibus V, mean orbital radii relative to the Earth's orbit
    "Mercury": 0.3763,
    "Venus": 0.7193,
    "Earth": 1.0,
    "Mars": 1.5198,
    "Jupiter": 5.2192,
    "Saturn": 9.1743,
}
COPERNICUS_SUN_DISTANCE_RE: float = 1142.0  # De revolutionibus IV.19, mean Earth-Sun distance in Earth radii

MODERN_RADII_AU: dict[str, float] = {
    "Mercury": 0.3871, "Venus": 0.7233, "Earth": 1.0, "Mars": 1.5237, "Jupiter": 5.2034, "Saturn": 9.5371,
}
MODERN_MOON_DISTANCE_RE: float = 60.27

COSMOLOGICAL_MODELS: dict[str, dict[str, object]] = {
    "ptolemy": {
        "label": "Ptolemy, Planetary Hypotheses (2nd c.)",
        "centre": "Earth",
        "order": ("Moon", "Mercury", "Venus", "Sun", "Mars", "Jupiter", "Saturn", "fixed stars"),
        "solid_spheres": True,
        "spheres_contiguous": True,
        "sun_distance_re": 1210.0,
        "universe_radius_re": PTOLEMY_FIXED_STARS_RE,
        "note": "Each planet's thick shell spans its least to greatest distance; shells nest without gaps.",
    },
    "copernicus": {
        "label": "Copernicus, De revolutionibus (1543)",
        "centre": "Sun (mean Sun)",
        "order": ("Mercury", "Venus", "Earth+Moon", "Mars", "Jupiter", "Saturn", "fixed stars"),
        "solid_spheres": True,
        "spheres_contiguous": False,
        "sun_distance_re": COPERNICUS_SUN_DISTANCE_RE,
        "universe_radius_re": None,
        "note": "Relative radii fixed by geometry; absence of annual stellar parallax requires an immense star sphere.",
    },
    "tycho": {
        "label": "Tycho Brahe, geoheliocentric system (1588)",
        "centre": "Earth (planets circle the Sun, the Sun circles the Earth)",
        "order": ("Moon", "Sun with Mercury, Venus, Mars, Jupiter, Saturn", "fixed stars"),
        "solid_spheres": False,
        "spheres_contiguous": False,
        "sun_distance_re": 1150.0,
        "universe_radius_re": 14000.0,
        "note": "Mars's path round the Sun intersects the Sun's path round the Earth, ruling out solid orbs.",
    },
    "bruno": {
        "label": "Giordano Bruno, La cena de le ceneri / De l'infinito (1584)",
        "centre": "none (infinite universe of many suns)",
        "order": ("heliocentric planetary system", "stars as suns at all distances"),
        "solid_spheres": False,
        "spheres_contiguous": False,
        "sun_distance_re": None,
        "universe_radius_re": math.inf,
        "note": "Rejects both crystalline spheres and a bounding sphere of fixed stars.",
    },
}


def ptolemaic_sphere_contiguity() -> list[dict[str, object]]:
    """Gaps (or overlaps) between consecutive Ptolemaic shells, in Earth radii."""
    names = list(PTOLEMY_SPHERES_RE)
    rows: list[dict[str, object]] = []
    for a, b in zip(names, names[1:]):
        gap = PTOLEMY_SPHERES_RE[b][0] - PTOLEMY_SPHERES_RE[a][1]
        rows.append({"inner": a, "outer": b, "gap_re": gap, "contiguous": abs(gap) < 1.0})
    return rows


def tychonic_geocentric_range_au(planet: str, radius_au: Optional[float] = None) -> tuple[float, float]:
    """Least and greatest Earth distance (AU) of a planet circling the Sun at ``radius_au``."""
    r = radius_au if radius_au is not None else COPERNICUS_RADII_AU[planet]
    return abs(r - 1.0), r + 1.0


def mars_sun_orbit_intersection(r_mars_au: float = COPERNICUS_RADII_AU["Mars"], r_sun_au: float = 1.0) -> dict[str, object]:
    """Tycho's test: does Mars's circle round the Sun cut the Sun's circle round the Earth?

    Two circles of radii R (Sun about Earth) and r (Mars about the Sun, centre on the first
    circle) intersect when |R - r| < R < R + r, i.e. when r > 0 and r < 2R.
    The intersection means no solid sphere could carry both bodies.
    """
    least = abs(r_mars_au - r_sun_au)
    intersects = r_mars_au < 2.0 * r_sun_au and least < r_sun_au
    return {
        "r_mars_au": r_mars_au,
        "r_sun_au": r_sun_au,
        "mars_least_distance_au": least,
        "mars_nearer_than_sun_at_opposition": least < r_sun_au,
        "orbits_intersect": intersects,
        "solid_spheres_possible": not intersects,
        "ptolemaic_mars_least_re": PTOLEMY_SPHERES_RE["Mars"][0],
        "ptolemaic_sun_greatest_re": PTOLEMY_SPHERES_RE["Sun"][1],
    }


def compare_cosmological_distances() -> list[dict[str, object]]:
    """Planet-by-planet distances in the Ptolemaic, Copernican, Tychonic and modern schemes.

    Ptolemaic values are the nested-shell limits in Earth radii. Copernican and Tychonic
    geocentric ranges are converted to Earth radii with Copernicus's own solar distance
    (1142 Earth radii); modern ranges use 1 AU = 23,455 Earth radii.
    """
    rows: list[dict[str, object]] = []
    for p in ("Moon", "Mercury", "Venus", "Sun", "Mars", "Jupiter", "Saturn"):
        pmin, pmax = PTOLEMY_SPHERES_RE[p]
        row: dict[str, object] = {
            "body": p,
            "ptolemy_min_re": pmin,
            "ptolemy_max_re": pmax,
            "ptolemy_mean_re": 0.5 * (pmin + pmax),
        }
        if p == "Moon":
            row.update(copernicus_radius_au=None, modern_radius_au=None,
                       copernicus_geo_min_re=None, copernicus_geo_max_re=None,
                       modern_mean_re=MODERN_MOON_DISTANCE_RE)
        elif p == "Sun":
            row.update(copernicus_radius_au=1.0, modern_radius_au=1.0,
                       copernicus_geo_min_re=COPERNICUS_SUN_DISTANCE_RE,
                       copernicus_geo_max_re=COPERNICUS_SUN_DISTANCE_RE,
                       modern_mean_re=AU_IN_EARTH_RADII)
        else:
            lo, hi = tychonic_geocentric_range_au(p)
            mlo, mhi = tychonic_geocentric_range_au(p, MODERN_RADII_AU[p])
            row.update(
                copernicus_radius_au=COPERNICUS_RADII_AU[p],
                modern_radius_au=MODERN_RADII_AU[p],
                copernicus_ratio_error=COPERNICUS_RADII_AU[p] / MODERN_RADII_AU[p] - 1.0,
                copernicus_geo_min_re=lo * COPERNICUS_SUN_DISTANCE_RE,
                copernicus_geo_max_re=hi * COPERNICUS_SUN_DISTANCE_RE,
                modern_geo_min_re=mlo * AU_IN_EARTH_RADII,
                modern_geo_max_re=mhi * AU_IN_EARTH_RADII,
                modern_mean_re=MODERN_RADII_AU[p] * AU_IN_EARTH_RADII,
            )
        rows.append(row)
    return rows


def distance_from_parallax_re(horizontal_parallax_arcmin: float) -> float:
    """Geocentric distance in Earth radii from horizontal parallax: d = 1 / sin(p)."""
    p = math.radians(horizontal_parallax_arcmin / 60.0)
    if p <= 0:
        return math.inf
    return 1.0 / math.sin(p)


def ptolemaic_shell_at(distance_re: float) -> str:
    """Which Ptolemaic shell (or region) contains a geocentric distance."""
    if distance_re < PTOLEMY_SPHERES_RE["Moon"][0]:
        return "sublunar (below the lunar shell)"
    for p, (lo, hi) in PTOLEMY_SPHERES_RE.items():
        if lo <= distance_re <= hi:
            return p
    if PTOLEMY_SPHERES_RE["Venus"][1] < distance_re < PTOLEMY_SPHERES_RE["Sun"][0]:
        return "gap between Venus and Sun shells"
    if distance_re <= PTOLEMY_FIXED_STARS_RE:
        return "beyond Saturn, below the fixed stars"
    return "beyond the sphere of fixed stars"


def comet_parallax_sphere_test(horizontal_parallax_arcmin: float, is_upper_bound: bool = True) -> dict[str, object]:
    """Judge a comet's place from its measured horizontal parallax.

    If ``is_upper_bound`` (the usual case: no parallax detected above the stated limit),
    the result is a lower bound on distance. A comet farther than the top of the lunar
    shell (64;10 Earth radii, parallax about 53.6 arcmin) is celestial, not an exhalation
    in the upper air as the Aristotelian account required; and a comet moving for months
    at such distances must pass through the planetary shells, which solid spheres forbid.
    For the 1577 comet Tycho set the bound below 15 arcmin, i.e. beyond about 229 Earth
    radii -- inside the Ptolemaic shell of Venus.
    """
    d = distance_from_parallax_re(horizontal_parallax_arcmin)
    moon_top = PTOLEMY_SPHERES_RE["Moon"][1]
    moon_top_parallax = math.degrees(math.asin(1.0 / moon_top)) * 60.0
    supra = d > moon_top
    shell = ptolemaic_shell_at(d)
    return {
        "horizontal_parallax_arcmin": horizontal_parallax_arcmin,
        "is_upper_bound": is_upper_bound,
        "distance_re": d,
        "distance_kind": "lower bound" if is_upper_bound else "estimate",
        "moon_shell_top_re": moon_top,
        "moon_shell_top_parallax_arcmin": moon_top_parallax,
        "supralunar": supra,
        "ptolemaic_region": shell,
        "verdict": (
            f"Supralunar: at least {d:.0f} Earth radii, within the {shell} region; a comet there "
            "crosses planetary shells, which is incompatible with solid crystalline spheres."
            if supra and is_upper_bound else
            f"Supralunar at about {d:.0f} Earth radii ({shell})." if supra else
            f"Sublunar or lunar distance ({d:.0f} Earth radii); consistent with an atmospheric comet."
        ),
    }


def annual_stellar_parallax_bound(limit_arcmin: float = 1.0, earth_orbit_re: float = COPERNICUS_SUN_DISTANCE_RE) -> dict[str, object]:
    """Minimum star distance a heliocentric universe needs if annual parallax stays below ``limit_arcmin``.

    Tycho's objection: with no parallax above about 1 arcmin, Copernican stars must lie
    beyond ~3,438 Earth-orbit radii -- millions of Earth radii, versus Ptolemy's 20,000.
    """
    p = math.radians(limit_arcmin / 60.0)
    d_au = 1.0 / math.tan(p)
    return {
        "limit_arcmin": limit_arcmin,
        "min_star_distance_au": d_au,
        "min_star_distance_re": d_au * earth_orbit_re,
        "ratio_to_ptolemy_star_sphere": d_au * earth_orbit_re / PTOLEMY_FIXED_STARS_RE,
        "ratio_to_copernican_saturn": d_au / COPERNICUS_RADII_AU["Saturn"],
    }


__all__ = [
    "CHALDEAN_ORDER",
    "COSMOLOGICAL_MODELS",
    "COPERNICUS_RADII_AU",
    "CRISIS_STATIONS",
    "DAY_RULERS",
    "PTOLEMY_SPHERES_RE",
    "PlanetaryHour",
    "SFORZA_COURT_WORKFLOW",
    "WEEKDAYS",
    "annual_stellar_parallax_bound",
    "civil_weekday",
    "comet_parallax_sphere_test",
    "compare_cosmological_distances",
    "compute_decumbiture_crises",
    "distance_from_parallax_re",
    "elect_planetary_hour_windows",
    "jd_from_local_mean_time",
    "mars_sun_orbit_intersection",
    "moon_aspects",
    "planetary_hour_table",
    "planetary_hours_at",
    "ptolemaic_shell_at",
    "ptolemaic_sphere_contiguity",
    "sun_horizon_crossings",
    "tychonic_geocentric_range_au",
]
