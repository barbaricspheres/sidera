"""Seven-planet plus lunar-node ephemerides from eight historical table traditions and forensic classifier.

Engines
-------
1. ``almagest_positions``      Ptolemy, Almagest (Nabonassar epoch; ``sidera.ptolemy``), with Book XIII
                               latitudes and the mean lunar nodes.
2. ``handy_tables_positions``  Ptolemy, Handy Tables (Procheiroi Kanones). Epoch: Philip Arrhidaeus 1,
                               Thoth 1, Alexandria noon (324 BC Nov 12, JD 1603398.0). The Almagest mean
                               motions and models carried forward 424 Egyptian years (154,760 days), the
                               radices rounded to the arcminute as the Handy Tables print them, the solar
                               apogee rounded to 66 deg, and the Handy Tables latitude theory.
3. ``al_battani_positions``    al-Battani, *Zij al-Sabi* (Raqqa 39;03 E; Nallino 1899-1907). Obliquity
                               23;35 deg, precession 1 deg per 66 Julian years (54.545 arcsec/yr),
                               tropical year 365d 5h 46m 24s (365;14,26 d), solar eccentricity
                               e = 2;04,45 (max equation 1;59,10 deg), moving solar apogee 82;17 deg
                               at AD 880, and Ptolemaic lunar/planetary equant-epicycle geometry shifted
                               to the Raqqa meridian with 1 deg/66 yr apogee motion.
4. ``toledan_positions``       Toledan Tables (ca. AD 1080, al-Zarqali / Toledo ~4;01 W; Toomer 1968,
                               Pedersen 2002). Hijra epoch (15 July 622 noon Toledo = JD 1948439.0;
                               astronomical noon preceding 15 July = JD 1948438.0). Sidereal mean motions
                               converted to tropical via Thabit ibn Qurra's pure *De motu octavae sphaerae*
                               access-and-recess trepidation (no linear term, max +/-10;45 deg on
                               obliquity 23;33,30 deg, period ~4,181.5 Arabic / ~4,057 Julian years),
                               fixed sidereal solar apogee 77;50 deg, and solar/Venus max equation 1;59,10 deg.
5. ``alfonsine_positions``     Parisian Alfonsine Tables (*Tabulae Astronomicae Alfonsi Regis*, Venice:
                               Erhard Ratdolt, 4 July 1483, editio princeps, fols. c4r-c5v, c8r-d1r,
                               d3v-g5v; companion check Santritter 1492). Default ``radix_mode="parisian_1483"``
                               uses all 68 printed Toledo epoch radices across 4 eras (Nabonassar, Caesar,
                               Incarnation, Alfonso) and all 13 printed 1-day sexagesimal mean motions in
                               Parisian *signa physica* (60-degree signs). Mean longitudes are tropical
                               (9th sphere); planetary apogees carry both the 49,000-year linear motion
                               of the apogees and the 7,000-year oscillatory 8th-sphere trepidation
                               ``arcsin(sin(9 deg) * sin(theta))`` (d3v). Equation eccentricities match
                               the 1483 equation tables (e2v-g5v): solar max equation 2;10 deg (e = 2;16,06),
                               lunar epicycle max 4;56 deg (r = 5;09,40), Jupiter max equation of center
                               5;57 deg (e = 3;07), Venus max equation of center 2;10 deg (e = 1;08,03),
                               and Ptolemaic parameters for Saturn, Mars, and Mercury. Pass
                               ``radix_mode="reconstructed_1252"`` to compare against the legacy Toledo-1252
                               modern-mean reconstruction.
6. ``prutenic_positions``      Erasmus Reinhold, *Prutenicae Tabulae Coelestium Motuum* (Tuebingen 1551,
                               Koenigsberg meridian 20;30 E), implementing Copernicus *De revolutionibus*
                               Books III-V: 25,816-Egyptian-year mean precession, 1,717-year +/-1;10 deg
                               equinoctial libration, 3,434-year obliquity oscillation (23;28..23;52 deg),
                               3,434-year variable solar eccentricity (0.0417..0.0322) and moving solar
                               apogee (~96;40 deg in 1551), double-epicycle Moon, and heliocentric
                               epicyclet planetary models.
7. ``rudolphine_positions``    Johannes Kepler, *Tabulae Rudolphinae* (Ulm 1627, Uraniborg / Hven meridian
                               12;41 E). True Keplerian heliocentric elliptical orbits solved via
                               Newton-Raphson (``M = E - e sin E`` to ``< 1e-13 rad``) with curtate-distance
                               reduction to the ecliptic, Kepler's 1627 bisected Earth eccentricity (0.01800
                               vs modern 0.01675 -> ~8' solar signature), Mars eccentricity 0.09264, and the
                               Tycho/Kepler lunar model (elliptical equation, evection, Tycho's 40'30"
                               variation, -11' annual equation, and oscillating 5;00..5;17,30 inclination).
                               Also exposes ``kepler_mars_vicarious_vs_ellipse`` reproducing the celebrated
                               *Astronomia Nova* (1609) Ch. 16-58 octant ~8' proof.
8. ``swiss_positions``         Modern reference (Swiss Ephemeris).

``compare_historical_ephemerides(jd_ut)`` returns one row per body (Sun..Saturn, AscendingNode,
DescendingNode) across all eight engines, and ``classify_ephemeris_tradition(jd, observed_longitudes)``
ranks all eight engines by circular angular residual RMS to identify the underlying table tradition of
any dated manuscript or printed horoscope.
"""

from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Mapping, Sequence

from .core import norm360, signed_diff
from .ptolemy import (
    JD_UT_NABONASSAR_EPOCH,
    MOON_ANOM_0,
    MOON_E,
    MOON_EPICYCLE,
    MOON_LAT_0,
    MOON_LON_0,
    MOON_R,
    PLANET_PARAMS,
    PTOLEMY_PRECESSION_DEG_PER_DAY,
    RATE_MOON_ANOM,
    RATE_MOON_LAT,
    RATE_MOON_LON,
    RATE_SUN_LON,
    SUN_E,
    SUN_LON_0,
    almagest_all_planets,
    sexagesimal,
)
from .ptolemy_latitudes import (
    RATE_MOON_NODE,
    EpicycleGeometry,
    almagest_geometry,
    almagest_latitude_from_geometry,
    almagest_moon_latitude,
    epicycle_geometry,
    handy_tables_latitude_from_geometry,
    lunar_latitude_from_elements,
)

DEG = math.pi / 180.0

BODIES: tuple[str, ...] = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")
NODE_BODIES: tuple[str, ...] = ("AscendingNode", "DescendingNode")
NODE_ALIASES: dict[str, str] = {"AscendingNode": "Caput Draconis", "DescendingNode": "Cauda Draconis"}


@dataclass(frozen=True)
class HistoricalPosition:
    body: str
    model: str
    lon_deg: float
    lat_deg: float
    mean_lon_deg: float | None = None
    apogee_deg: float | None = None

    def to_dict(self) -> dict:
        return {
            "body": self.body,
            "model": self.model,
            "lon_deg": round(self.lon_deg, 5),
            "lat_deg": round(self.lat_deg, 5),
            "mean_lon_deg": None if self.mean_lon_deg is None else round(self.mean_lon_deg, 5),
            "apogee_deg": None if self.apogee_deg is None else round(self.apogee_deg, 4),
        }


# ---------------------------------------------------------------------------
# Parisian Alfonsine Sexagesimal Physical-Sign (60-deg) Arithmetic
# ---------------------------------------------------------------------------

_PHYS_SEMI_RE = re.compile(
    r"^\s*([+-]?)\s*(\d+)\s*[sS]\s+(\d+)(?:;(\d+(?:,\d+)*))?\s*$"
)
_PHYS_COMMA_INT_RE = re.compile(
    r"^\s*([+-]?)\s*(\d+),(\d+)(?:;(\d+(?:,\d+)*))?\s*$"
)
_PLAIN_SEMI_RE = re.compile(
    r"^\s*([+-]?)\s*(\d+)(?:;(\d+(?:,\d+)*))?\s*$"
)
_PHYS_SYMBOLIC_RE = re.compile(
    r"^\s*([+-]?)\s*(\d+)\s*[sS]\s+(.+?)\s*$"
)
_SYMBOL_TOKEN_RE = re.compile(
    r"(\d+)\s*(?:°|deg|\u2032|\u2033|\u2034|\u2057|''''|'''|''|'|\")?"
)


def sexagesimal_tuple_to_fraction(digits: Sequence[int]) -> Fraction:
    """Convert a Parisian physical-sign tuple ``[s, d, m, sec, third, ...]`` to exact ``Fraction`` degrees.

    Position 0 is physical signs of 60 degrees (``s * 60``), position 1 is degrees (``d``),
    and positions ``2..k`` are base-60 fractional places (``minutes / 60 + seconds / 60^2 + ...``).
    """
    if len(digits) < 2:
        raise ValueError(f"Expected at least [sign, deg], got {digits!r}")
    s_val, d_val = int(digits[0]), int(digits[1])
    total = Fraction(s_val * 60 + d_val)
    for place, digit in enumerate(digits[2:], start=1):
        val = int(digit)
        if not (0 <= val < 60):
            raise ValueError(f"Sexagesimal fractional digit out of range 0..59: {val}")
        total += Fraction(val, 60 ** place)
    return total


def parse_physical_sign_fraction(spec: str) -> Fraction:
    """Parse a Parisian physical-sign specification (60-deg signs) into exact ``Fraction`` degrees.

    Accepted formats:
    - Semicolon-comma physical signs: ``"2s 17;45,19"``, ``"0s 0;59,8,19,37,19,13,56"``,
      ``"-0s 0;3,10,38"``, ``"2s 17"``
    - Symbolic / printed notation: ``"2s 17°45′19″"``, ``"4s 38° 21' 00\" 30''' 28''''"``,
      ``"2s 17 45 19"``
    - Base-60 comma-integer DISHAS form: ``"2,17;45,19"`` (= ``2*60 + 17 + 45/60 + 19/3600``)
    - Plain sexagesimal degrees (no sign prefix): ``"0;59,8,19,37,19,13,56"``, ``"137;45,19"``

    Enforces Parisian physical sign bounds (``0 <= s <= 5`` and ``0 <= d <= 59`` whenever an
    explicit ``s`` sign or base-60 comma integer is specified) and ``0 <= frac <= 59``.
    """
    if not isinstance(spec, str) or not spec.strip():
        raise ValueError(f"Empty physical-sign specification: {spec!r}")
    text = spec.strip()

    m = _PHYS_SEMI_RE.match(text)
    if m:
        sign = -1 if m.group(1) == "-" else 1
        s_val = int(m.group(2))
        d_val = int(m.group(3))
        if not (0 <= s_val <= 5):
            raise ValueError(f"Physical sign must be in 0..5 in {spec!r}, got {s_val}")
        if not (0 <= d_val <= 59):
            raise ValueError(f"Degrees after physical sign must be in 0..59 in {spec!r}, got {d_val}")
        frac = [int(x) for x in m.group(4).split(",")] if m.group(4) else []
        return sign * sexagesimal_tuple_to_fraction([s_val, d_val, *frac])

    m = _PHYS_COMMA_INT_RE.match(text)
    if m:
        sign = -1 if m.group(1) == "-" else 1
        s_val = int(m.group(2))
        d_val = int(m.group(3))
        if not (0 <= s_val <= 5):
            raise ValueError(f"Physical sign must be in 0..5 in {spec!r}, got {s_val}")
        if not (0 <= d_val <= 59):
            raise ValueError(f"Degrees must be in 0..59 in {spec!r}, got {d_val}")
        frac = [int(x) for x in m.group(4).split(",")] if m.group(4) else []
        return sign * sexagesimal_tuple_to_fraction([s_val, d_val, *frac])

    m = _PLAIN_SEMI_RE.match(text)
    if m:
        sign = -1 if m.group(1) == "-" else 1
        whole = int(m.group(2))
        frac = [int(x) for x in m.group(3).split(",")] if m.group(3) else []
        total = Fraction(whole)
        for place, val in enumerate(frac, start=1):
            if not (0 <= val < 60):
                raise ValueError(f"Sexagesimal fractional digit out of range 0..59 in {spec!r}: {val}")
            total += Fraction(val, 60 ** place)
        return sign * total

    m = _PHYS_SYMBOLIC_RE.match(text)
    if m:
        sign = -1 if m.group(1) == "-" else 1
        s_val = int(m.group(2))
        if not (0 <= s_val <= 5):
            raise ValueError(f"Physical sign must be in 0..5 in {spec!r}, got {s_val}")
        rest = m.group(3)
        # Reject stray non-sexagesimal letters or embedded negative signs
        cleaned = re.sub(r"[°\u2032\u2033\u2034\u2057'\"\s,;]+", " ", rest).strip()
        if not cleaned or not re.fullmatch(r"\d+(?: \d+)*", cleaned):
            raise ValueError(f"Invalid physical-sign specification: {spec!r}")
        nums = [int(tok) for tok in cleaned.split()]
        if not (0 <= nums[0] <= 59):
            raise ValueError(f"Degrees after physical sign must be in 0..59 in {spec!r}, got {nums[0]}")
        return sign * sexagesimal_tuple_to_fraction([s_val, *nums])

    raise ValueError(
        f"Invalid physical-sign specification: {spec!r} "
        "(expected e.g. '2s 17;45,19' or '2s 17° 45\\' 19\"')"
    )


def physical_sign_to_arcsec(spec: str) -> Fraction:
    """Convert a Parisian physical-sign string losslessly to exact ``Fraction`` arcseconds."""
    return parse_physical_sign_fraction(spec) * 3600


def parse_physical_sign(spec: str) -> float:
    """Parse a Parisian physical-sign string (e.g. ``'2s 17;45,19'`` -> ``137.75527777777778`` deg)."""
    return float(parse_physical_sign_fraction(spec))


def format_physical_sign(
    deg: float | Fraction,
    places: int = 3,
    *,
    normalize: bool = True,
    pad_frac: bool = False,
) -> str:
    """Format decimal or ``Fraction`` degrees in Parisian physical-sign notation (``0s..5s`` of 60 deg).

    Examples:
    - ``format_physical_sign(137 + 45/60 + 19/3600, places=2)`` -> ``"2s 17;45,19"``
    - ``format_physical_sign(Fraction(495919, 3600), places=3)`` -> ``"2s 17;45,19,0"``
    """
    if not (0 <= places <= 8):
        raise ValueError(f"places must be in 0..8, got {places}")
    scale = 60 ** places
    modulus = 360 * scale

    if isinstance(deg, Fraction):
        if normalize:
            val = deg % Fraction(360)
            total_units = int(round(val * scale)) % modulus
            sign_str = ""
        else:
            sign_str = "-" if deg < 0 else ""
            total_units = int(round(abs(deg) * scale))
            if total_units == 0:
                sign_str = ""
    else:
        fdeg = float(deg)
        if not math.isfinite(fdeg):
            raise ValueError(f"Cannot format non-finite degree value: {deg!r}")
        if normalize:
            val_f = norm360(fdeg)
            total_units = int(round(val_f * scale)) % modulus
            sign_str = ""
        else:
            sign_str = "-" if fdeg < 0 else ""
            total_units = int(round(abs(fdeg) * scale))
            if total_units == 0:
                sign_str = ""

    rem = total_units
    frac_digits: list[int] = []
    for _ in range(places):
        rem, digit = divmod(rem, 60)
        frac_digits.append(digit)
    frac_digits.reverse()

    phys_sign, deg_int = divmod(rem, 60)
    if places == 0:
        return f"{sign_str}{phys_sign}s {deg_int}"
    if pad_frac:
        frac_str = ",".join(f"{d:02d}" for d in frac_digits)
    else:
        frac_str = ",".join(str(d) for d in frac_digits)
    return f"{sign_str}{phys_sign}s {deg_int};{frac_str}"


# ---------------------------------------------------------------------------
# Shared Ptolemaic kernels
# ---------------------------------------------------------------------------

def eccentric_sun(mean_lon: float, apogee: float, e: float) -> float:
    """True solar longitude on a simple eccentre of eccentricity ``e`` (R = 60)."""
    k = (mean_lon - apogee) * DEG
    return norm360(apogee + math.degrees(math.atan2(60.0 * math.sin(k), e + 60.0 * math.cos(k))))


def prosneusis_moon(
    sun_mean: float,
    mean_lon: float,
    mean_anom: float,
    *,
    epicycle_r: float = MOON_EPICYCLE,
) -> tuple[float, float]:
    """Almagest V / Alfonsine lunar model; returns ``(true_longitude, equation_of_anomaly)``.

    Defaults to Ptolemy's ``MOON_EPICYCLE = 5;15`` (max equation 5;01 deg). Pass
    ``epicycle_r=ALF_MOON_EPICYCLE`` (``5;09,40`` -> max equation 4;56 deg) for the
    1483 Parisian Alfonsine lunar equation table.
    """
    d2 = 2.0 * (mean_lon - sun_mean) * DEG
    rho = MOON_E * math.cos(d2) + math.sqrt(MOON_R * MOON_R - (MOON_E * math.sin(d2)) ** 2)
    c3 = math.degrees(math.atan2(MOON_E * math.sin(d2), rho + MOON_E * math.cos(d2)))
    ar = (mean_anom + c3) * DEG
    eq = math.degrees(math.atan2(-epicycle_r * math.sin(ar), rho + epicycle_r * math.cos(ar)))
    return norm360(mean_lon + eq), eq


def _node_rows(model: str, asc: float) -> dict[str, HistoricalPosition]:
    return {
        "AscendingNode": HistoricalPosition("AscendingNode", model, norm360(asc), 0.0),
        "DescendingNode": HistoricalPosition("DescendingNode", model, norm360(asc + 180.0), 0.0),
    }


# ---------------------------------------------------------------------------
# Almagest
# ---------------------------------------------------------------------------

def almagest_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Almagest 7 planets with Book XIII latitudes, plus mean lunar nodes."""
    lon = almagest_all_planets(jd_ut)
    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition("Sun", "almagest", lon["Sun"].true_lon_deg, 0.0, lon["Sun"].mean_lon_deg, lon["Sun"].apogee_deg)
    }
    moon = almagest_moon_latitude(jd_ut)
    out["Moon"] = HistoricalPosition("Moon", "almagest", lon["Moon"].true_lon_deg, moon.beta_deg, lon["Moon"].mean_lon_deg)
    for b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        lat = almagest_latitude_from_geometry(b, almagest_geometry(b, jd_ut))
        out[b] = HistoricalPosition(b, "almagest", lon[b].true_lon_deg, lat.beta_deg, lon[b].mean_lon_deg, lon[b].apogee_deg)
    out.update(_node_rows("almagest", moon.ascending_node_deg))
    return out


# ---------------------------------------------------------------------------
# Handy Tables
# ---------------------------------------------------------------------------

JD_PHILIP_NOON: float = 1603398.0
JD_UT_PHILIP_EPOCH: float = JD_PHILIP_NOON - 30.0 / 360.0
NAB_TO_PHILIP_DAYS: float = 424 * 365.0   # 154,760 days
HT_SUN_APOGEE: float = 66.0


def _arcmin(x: float) -> float:
    return round(norm360(x) * 60.0) / 60.0


#: Handy Tables radices at the Philip epoch: Almagest radices + 154,760 days, rounded to 1'.
HT_RADICES: dict[str, dict[str, float]] = {
    "Sun": {"lon0": _arcmin(SUN_LON_0 + RATE_SUN_LON * NAB_TO_PHILIP_DAYS), "apogee0": HT_SUN_APOGEE},
    "Moon": {
        "lon0": _arcmin(MOON_LON_0 + RATE_MOON_LON * NAB_TO_PHILIP_DAYS),
        "anom0": _arcmin(MOON_ANOM_0 + RATE_MOON_ANOM * NAB_TO_PHILIP_DAYS),
        "lat0": _arcmin(MOON_LAT_0 + RATE_MOON_LAT * NAB_TO_PHILIP_DAYS),
    },
}
for _b, _p in PLANET_PARAMS.items():
    HT_RADICES[_b] = {
        "lon0": _arcmin(_p["lon0"] + _p["rate_lon"] * NAB_TO_PHILIP_DAYS),
        "anom0": _arcmin(_p["anom0"] + _p["rate_anom"] * NAB_TO_PHILIP_DAYS),
        "apogee0": _arcmin(_p["apogee0"] + PTOLEMY_PRECESSION_DEG_PER_DAY * NAB_TO_PHILIP_DAYS),
    }


def handy_tables_geometry(body: str, jd_ut: float) -> EpicycleGeometry:
    t = jd_ut - JD_UT_PHILIP_EPOCH
    p, r0 = PLANET_PARAMS[body], HT_RADICES[body]
    return epicycle_geometry(
        body,
        mean_lon=norm360(r0["lon0"] + p["rate_lon"] * t),
        mean_anom=norm360(r0["anom0"] + p["rate_anom"] * t),
        apogee=norm360(r0["apogee0"] + PTOLEMY_PRECESSION_DEG_PER_DAY * t),
        e=p["e"],
        r=p["r"],
    )


def handy_tables_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Handy Tables 7 planets with Handy Tables latitudes, plus mean lunar nodes."""
    t = jd_ut - JD_UT_PHILIP_EPOCH
    sun_mean = norm360(HT_RADICES["Sun"]["lon0"] + RATE_SUN_LON * t)
    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition("Sun", "handy_tables", eccentric_sun(sun_mean, HT_SUN_APOGEE, SUN_E), 0.0, sun_mean, HT_SUN_APOGEE)
    }
    rm = HT_RADICES["Moon"]
    m_lon = norm360(rm["lon0"] + RATE_MOON_LON * t)
    m_anom = norm360(rm["anom0"] + RATE_MOON_ANOM * t)
    m_arg = norm360(rm["lat0"] + RATE_MOON_LAT * t)
    true_lon, eq = prosneusis_moon(sun_mean, m_lon, m_anom)
    lat = lunar_latitude_from_elements(m_lon, m_arg, eq)
    out["Moon"] = HistoricalPosition("Moon", "handy_tables", true_lon, lat.beta_deg, m_lon)
    for b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        g = handy_tables_geometry(b, jd_ut)
        beta = handy_tables_latitude_from_geometry(b, g).beta_deg
        out[b] = HistoricalPosition(b, "handy_tables", g.true_lon_deg, beta, None, g.apogee_deg)
    out.update(_node_rows("handy_tables", lat.ascending_node_deg))
    return out


# ---------------------------------------------------------------------------
# Parisian Alfonsine Tables (Ratdolt 1483 Editio Princeps, Toledo Meridian)
# ---------------------------------------------------------------------------

TOLEDO_EAST_LON_DEG: float = -4.02  # Toledo ~4 deg 01 min W of Greenwich (-0h 16m 05s UT)

# Ratdolt 1483 astronomical noon-preceding Toledo epochs (proven by c4r-c5v and 13.18 deg/d Moon):
# - Incarnation: 1 BC Dec 31 noon Toledo (preceding AD 1 Jan 1) = JDN 1721423.0
# - Alfonso: AD 1252 May 31 noon Toledo (preceding AD 1252 Jun 1) = JDN 2178502.0 (Delta = 457,079 d)
JD_ALFONSO_NOON: float = 2178502.0
JD_INCARNATION_NOON: float = 1721423.0
JD_UT_ALFONSO_EPOCH: float = JD_ALFONSO_NOON - TOLEDO_EAST_LON_DEG / 360.0
JD_UT_INCARNATION_EPOCH: float = JD_INCARNATION_NOON - TOLEDO_EAST_LON_DEG / 360.0

# Legacy v0.6 reconstructed civil-June-1 epoch preserved strictly for radix_mode="reconstructed_1252"
_JD_RECONSTRUCTED_1252_NOON: float = 2178503.0
_JD_UT_RECONSTRUCTED_1252_EPOCH: float = _JD_RECONSTRUCTED_1252_NOON - TOLEDO_EAST_LON_DEG / 360.0
_JD_RECONSTRUCTED_INCARNATION_NOON: float = 1721424.0


@dataclass(frozen=True)
class AlfonsineEraEpoch:
    """Printed epoch root of the 1483 Parisian *Tabulae Alfonsinae* (Toledo noon)."""

    key: str
    latin_label: str
    civil_date_julian: str
    jdn_toledo_noon: float
    jd_ut: float
    days_from_incarnation: int
    days_before_alfonso: int
    printed_sexagesimal_days_to_alfonso: tuple[int, int, int, int]
    printed_era_table_ref: str


ALFONSINE_1483_EPOCHS: dict[str, AlfonsineEraEpoch] = {
    "nabonassar": AlfonsineEraEpoch(
        key="nabonassar",
        latin_label="Ra. nabugodo. / Ra. nabugodono.",
        civil_date_julian="747 BC Feb 26 (astronomical 0h = 747 BC Feb 25 noon Toledo)",
        jdn_toledo_noon=1448637.0,
        jd_ut=1448637.0 - TOLEDO_EAST_LON_DEG / 360.0,
        days_from_incarnation=-272786,
        days_before_alfonso=729865,
        printed_sexagesimal_days_to_alfonso=(3, 22, 44, 25),
        printed_era_table_ref="Ratdolt 1483 c4r (PDF p. 50)",
    ),
    "caesar": AlfonsineEraEpoch(
        key="caesar",
        latin_label="Radix cesaris (Era Hispanica)",
        civil_date_julian="38 BC Jan 1 (astronomical 0h = 39 BC Dec 31 noon Toledo)",
        jdn_toledo_noon=1707543.0,
        jd_ut=1707543.0 - TOLEDO_EAST_LON_DEG / 360.0,
        days_from_incarnation=-13880,
        days_before_alfonso=470959,
        printed_sexagesimal_days_to_alfonso=(2, 10, 49, 19),
        printed_era_table_ref="Ratdolt 1483 c5r (PDF p. 52)",
    ),
    "incarnation": AlfonsineEraEpoch(
        key="incarnation",
        latin_label="Ra. incarnationis",
        civil_date_julian="AD 1 Jan 1 (astronomical 0h = 1 BC Dec 31 noon Toledo)",
        jdn_toledo_noon=1721423.0,
        jd_ut=1721423.0 - TOLEDO_EAST_LON_DEG / 360.0,
        days_from_incarnation=0,
        days_before_alfonso=457079,
        printed_sexagesimal_days_to_alfonso=(2, 6, 57, 59),
        printed_era_table_ref="Ratdolt 1483 c5v (PDF p. 53)",
    ),
    "alfonso": AlfonsineEraEpoch(
        key="alfonso",
        latin_label="Radix alfontij",
        civil_date_julian="AD 1252 Jun 1 (astronomical 0h = AD 1252 May 31 noon Toledo)",
        jdn_toledo_noon=2178502.0,
        jd_ut=2178502.0 - TOLEDO_EAST_LON_DEG / 360.0,
        days_from_incarnation=457079,
        days_before_alfonso=0,
        printed_sexagesimal_days_to_alfonso=(0, 0, 0, 0),
        printed_era_table_ref="Ratdolt 1483 c4r-c5v (PDF pp. 50-53)",
    ),
}


def _rate_entry(
    latin_heading: str,
    signature: str,
    pdf_page: int,
    digits: tuple[int, ...],
    checksum_60d: tuple[int, ...],
    *,
    printed_verbatim_1483: tuple[int, ...] | None = None,
    erratum_note: str | None = None,
) -> dict[str, Any]:
    frac = sexagesimal_tuple_to_fraction(digits)
    places = len(digits) - 2
    row: dict[str, Any] = {
        "latin_heading": latin_heading,
        "signature": signature,
        "pdf_page": pdf_page,
        "sexagesimal": digits,
        "physical_sign": format_physical_sign(frac, places=places, normalize=False),
        "fraction": frac,
        "deg_per_day": float(frac),
        "row_60d_checksum": checksum_60d,
    }
    if printed_verbatim_1483 is not None:
        row["printed_verbatim_1483"] = printed_verbatim_1483
    if erratum_note is not None:
        row["erratum_note"] = erratum_note
    return row


#: All 13 printed 1-day sexagesimal mean-motion tables from Ratdolt 1483 (d4r-e2r, PDF pp. 66-78).
ALFONSINE_1483_DAILY_RATES: dict[str, dict[str, Any]] = {
    "motus_accessus_recessus_8ae_sphaerae": _rate_entry(
        "Tabula medij motus accessus & recessus octaue sphaere.",
        "d4r", 66,
        (0, 0, 0, 0, 30, 24, 49),
        (0, 0, 0, 30, 24, 49, 0),
    ),
    "motus_augium_et_stellarum_fixarum": _rate_entry(
        "Tabula medij motus Augium & Stellarum fixarum.",
        "d4v", 67,
        (0, 0, 0, 0, 4, 20, 41, 17, 12),
        (0, 0, 0, 4, 20, 41, 17, 12, 0),
    ),
    "sol_venus_mercurius": _rate_entry(
        "Tabula medij motus Solis Veneris & Mercurij.",
        "d5r", 68,
        (0, 0, 59, 8, 19, 37, 19, 13, 56),
        (0, 59, 8, 19, 37, 19, 13, 56, 0),
    ),
    "luna_medius_motus": _rate_entry(
        "Tabula medij motus Lune.",
        "d5v", 69,
        (0, 13, 10, 35, 1, 15, 11, 4, 35),
        (13, 10, 35, 1, 15, 11, 4, 35, 0),
    ),
    "luna_argumentum": _rate_entry(
        "Tabula medij argumenti Lune.",
        "d6r", 70,
        (0, 13, 3, 53, 57, 30, 21, 4, 13),
        (13, 3, 53, 57, 30, 21, 4, 13, 0),
    ),
    "luna_argumentum_latitudinis": _rate_entry(
        "Tabula argumenti latitudinis lune.",
        "d6v", 71,
        (0, 13, 13, 45, 39, 22, 25, 53, 45),
        (13, 13, 45, 39, 22, 25, 53, 45, 0),
    ),
    "luna_elongatio_a_sole": _rate_entry(
        "Tabula medij motus in elongatione sui a sole.",
        "d7r", 72,
        (0, 12, 11, 26, 41, 37, 51, 50, 39),
        (12, 11, 26, 41, 37, 51, 50, 39, 0),
    ),
    "caput_draconis": _rate_entry(
        "Tabula medij motus capitis draconis.",
        "d7v", 73,
        (0, 0, 3, 10, 38, 7, 14, 49, 10),
        (0, 3, 10, 38, 7, 14, 49, 10, 0),
    ),
    "saturnus": _rate_entry(
        "Tabula medij motus saturni.",
        "d8r", 74,
        (0, 0, 2, 0, 35, 17, 40, 21),
        (0, 2, 0, 35, 17, 40, 21, 0),
        printed_verbatim_1483=(0, 0, 2, 0, 35, 17, 40, 41),
        erratum_note=(
            "Ratdolt 1483 d8r row 1 prints '41' in the 6th sexagesimal place; "
            "row 2 (0;4,1,10,35,20,42), row 3 (0;6,1,45,53,1,3), and row 60 "
            "(2;0,35,17,40,21,0) prove the canonical Parisian digit is '21'."
        ),
    ),
    "iuppiter": _rate_entry(
        "Tabula medij motus Jouis.",
        "d8v", 75,
        (0, 0, 4, 59, 15, 27, 7, 23, 50),
        (0, 4, 59, 15, 27, 7, 23, 50, 0),
    ),
    "mars": _rate_entry(
        "Tabula medij motus martis",
        "e1r", 76,
        (0, 0, 31, 26, 38, 40, 5, 0),
        (0, 31, 26, 38, 40, 5, 0, 0),
    ),
    "venus_argumentum": _rate_entry(
        "Tabula medij argumenti veneris.",
        "e1v", 77,
        (0, 0, 36, 59, 27, 23, 59, 31),
        (0, 36, 59, 27, 23, 59, 31, 0),
    ),
    "mercurius_argumentum": _rate_entry(
        "Tabula medij argumenti Mercurij.",
        "e2r", 78,
        (0, 3, 6, 24, 7, 42, 40, 52),
        (3, 6, 24, 7, 42, 40, 52, 0),
    ),
}


def _radix_table(
    latin_heading: str,
    signature: str,
    pdf_page: int,
    rate_key: str,
    entries_raw: dict[str, tuple[int, ...]],
    *,
    notes: str = "",
) -> dict[str, Any]:
    entries: dict[str, dict[str, Any]] = {}
    for era, tup in entries_raw.items():
        frac = sexagesimal_tuple_to_fraction(tup)
        places = len(tup) - 2
        entries[era] = {
            "sexagesimal": tup,
            "physical_sign": format_physical_sign(frac, places=places, normalize=True),
            "fraction": frac,
            "degrees": float(frac),
        }
    return {
        "latin_heading": latin_heading,
        "signature": signature,
        "pdf_page": pdf_page,
        "rate_key": rate_key,
        "columns_printed": len(next(iter(entries_raw.values()))),
        "entries": entries,
        "notes": notes,
    }


#: All 17 printed radix tables (68 epoch entries across 4 eras) from Ratdolt 1483 (c8r-d1r, PDF pp. 58-60).
ALFONSINE_1483_RADICES: dict[str, dict[str, Any]] = {
    "motus_accessus_recessus_8ae_sphaerae": _radix_table(
        "Radices motus octaue sphaere ad eras subscriptas.",
        "c8r", 58, "motus_accessus_recessus_8ae_sphaerae",
        {
            "nabonassar": (5, 20, 48, 0),
            "caesar": (5, 57, 15, 18),
            "incarnation": (5, 59, 12, 34),
            "alfonso": (1, 3, 34, 4),
        },
        notes="8th-sphere trepidation argument theta; equation on d3v (p. 65) = arcsin(sin(9 deg) * sin(theta)).",
    ),
    "sol_venus_mercurius_medius_motus": _radix_table(
        "Radices motus solis ad eras subscriptas.",
        "c8r", 58, "sol_venus_mercurius",
        {
            "nabonassar": (5, 27, 48, 42, 21, 7),
            "caesar": (4, 37, 34, 41, 16, 59),
            "incarnation": (4, 38, 21, 0, 30, 28),
            "alfonso": (1, 16, 37, 12, 38, 42),
        },
        notes="Shared tropical mean longitude for Sun, Venus, and Mercury.",
    ),
    "aux_solis_et_veneris": _radix_table(
        "Radices augis solis & veneris ad eras ifrascriptas sine motu 8e sphaere.",
        "c8r", 58, "motus_augium_et_stellarum_fixarum",
        {
            "nabonassar": (1, 5, 56, 11),
            "caesar": (1, 11, 8, 38),
            "incarnation": (1, 11, 25, 23),
            "alfonso": (1, 20, 37, 0),
        },
        notes="Printed to arcseconds only; includes 49,000-yr linear augium motion, excludes 8th-sphere trepidation.",
    ),
    "luna_medius_motus": _radix_table(
        "Radices motus lune ad eras infrascriptas.",
        "c8r", 58, "luna_medius_motus",
        {
            "nabonassar": (0, 26, 46, 43, 14, 51),
            "caesar": (1, 54, 25, 20, 23, 57),
            "incarnation": (2, 2, 46, 50, 16, 40),
            "alfonso": (5, 36, 5, 21, 11, 45),
        },
        notes="Mean tropical lunar longitude; satisfies luna - sol == luna_elongatio to the 4th place.",
    ),
    "luna_argumentum": _radix_table(
        "Radices argumenti lune ad eras infrascriptas.",
        "c8r", 58, "luna_argumentum",
        {
            "nabonassar": (4, 13, 3, 49, 59, 42),
            "caesar": (4, 56, 57, 51, 30, 2),
            "incarnation": (3, 19, 0, 14, 31, 17),
            "alfonso": (4, 10, 51, 40, 9, 0),
        },
        notes="Mean lunar anomaly (argumentum).",
    ),
    "luna_argumentum_latitudinis": _radix_table(
        "Radices argumenti latitudinis lune ad eras infra scriptas.",
        "c8v", 59, "luna_argumentum_latitudinis",
        {
            "nabonassar": (1, 13, 17, 42, 0, 42),
            "caesar": (3, 11, 6, 54, 9, 18),
            "incarnation": (3, 34, 28, 42, 38, 29),
            "alfonso": (2, 32, 4, 7, 3, 1),
        },
        notes="Counted from the ascending node; constant +0;14,0 offset from luna_medius_motus + caput_draconis.",
    ),
    "luna_elongatio_a_sole": _radix_table(
        "Radices elongationis lune a sole ad eras subscriptas.",
        "c8v", 59, "luna_elongatio_a_sole",
        {
            "nabonassar": (0, 58, 58, 0, 53, 44),
            "caesar": (3, 16, 50, 39, 6, 58),
            "incarnation": (3, 24, 25, 49, 46, 12),
            "alfonso": (4, 19, 28, 8, 33, 3),
        },
        notes="Mean lunar elongation from the Sun (exact difference luna_medius_motus - sol).",
    ),
    "caput_draconis": _radix_table(
        "Radices capitis draconis ad eras subscriptas.",
        "c8v", 59, "caput_draconis",
        {
            "nabonassar": (0, 46, 44, 59, 5),
            "caesar": (1, 16, 55, 34, 5),
            "incarnation": (1, 31, 55, 52, 41),
            "alfonso": (2, 56, 12, 46, 11),
        },
        notes="Tabulated retrograde from Aries 0 deg; mean Ascending Node = (360 - caput_draconis) mod 360.",
    ),
    "saturnus_medius_motus": _radix_table(
        "Radices motus saturni ad eras subscriptas.",
        "c8v", 59, "saturnus",
        {
            "nabonassar": (4, 56, 38, 55, 54),
            "caesar": (5, 29, 9, 15, 23),
            "incarnation": (1, 14, 5, 20, 12),
            "alfonso": (4, 24, 44, 33, 26),
        },
        notes="Saturn mean tropical longitude.",
    ),
    "aux_saturni": _radix_table(
        "Radices augis saturni ad eras subscriptas sine motu octaue sphaere.",
        "c8v", 59, "motus_augium_et_stellarum_fixarum",
        {
            "nabonassar": (3, 47, 54, 28, 41),
            "caesar": (3, 53, 6, 56, 57),
            "incarnation": (3, 53, 23, 42, 4),
            "alfonso": (4, 2, 35, 20, 41),
        },
        notes="Saturn apogee excluding 8th-sphere trepidation.",
    ),
    "iuppiter_medius_motus": _radix_table(
        "Radices motus iouis ad eras subscriptas.",
        "c8v", 59, "iuppiter",
        {
            "nabonassar": (3, 4, 42, 54, 59),
            "caesar": (1, 46, 49, 6, 9),
            "incarnation": (3, 0, 37, 20, 44),
            "alfonso": (0, 16, 16, 15, 14),
        },
        notes="Jupiter mean tropical longitude.",
    ),
    "aux_iouis": _radix_table(
        "Radices augis iouis ad eras subscriptas sine motu octaue sphaere.",
        "d1r", 60, "motus_augium_et_stellarum_fixarum",
        {
            "nabonassar": (2, 28, 7, 46, 41),
            "caesar": (2, 33, 20, 14, 57),
            "incarnation": (2, 33, 37, 0, 4),
            "alfonso": (2, 42, 48, 38, 41),
        },
        notes="Jupiter apogee excluding 8th-sphere trepidation.",
    ),
    "mars_medius_motus": _radix_table(
        "Radices motus martis ad eras subscriptas.",
        "d1r", 60, "mars",
        {
            "nabonassar": (0, 3, 2, 11, 59),
            "caesar": (5, 27, 21, 44, 31),
            "incarnation": (0, 41, 25, 29, 43),
            "alfonso": (3, 1, 51, 36, 19, 43),
        },
        notes="Mars mean tropical longitude; Radix alfontij prints a 6th place (43 fourths) confirmed to +0.009 arcsec.",
    ),
    "aux_martis": _radix_table(
        "Radices augis martis ad eras subscriptas sine motu octaue sphaere.",
        "d1r", 60, "motus_augium_et_stellarum_fixarum",
        {
            "nabonassar": (1, 49, 42, 59, 41),
            "caesar": (1, 54, 55, 27, 57),
            "incarnation": (1, 55, 12, 13, 4),
            "alfonso": (2, 4, 23, 51, 41),
        },
        notes="Mars apogee excluding 8th-sphere trepidation.",
    ),
    "venus_argumentum": _radix_table(
        "Radices argumenti veneris ad eras subscriptas",
        "d1r", 60, "venus_argumentum",
        {
            "nabonassar": (1, 12, 30, 16, 56),
            "caesar": (3, 32, 7, 44, 6),
            "incarnation": (2, 9, 22, 2, 36),
            "alfonso": (0, 45, 45, 55, 19),
        },
        notes="Venus mean epicyclic anomaly (argumentum).",
    ),
    "mercurius_argumentum": _radix_table(
        "Radices argumenti mercurij ad eras subscriptas.",
        "d1r", 60, "mercurius_argumentum",
        {
            "nabonassar": (0, 20, 29, 14, 50),
            "caesar": (2, 4, 22, 14, 6),
            "incarnation": (0, 45, 23, 58, 0),
            "alfonso": (3, 33, 48, 38, 56),
        },
        notes="Mercury mean epicyclic anomaly (argumentum).",
    ),
    "aux_mercurii": _radix_table(
        "Radices augis mercurij ad eras subscriptas sine motu 8e sphaere",
        "d1r", 60, "motus_augium_et_stellarum_fixarum",
        {
            "nabonassar": (3, 5, 10, 19, 41),
            "caesar": (3, 10, 22, 47, 57),
            "incarnation": (3, 10, 39, 33, 4),
            "alfonso": (3, 19, 51, 11, 41),
        },
        notes="Mercury apogee excluding 8th-sphere trepidation.",
    ),
}

#: Printed 1483 planetary apogee (*aux*) radices keyed by body name (excluding 8th-sphere trepidation).
ALFONSINE_1483_APOGEES: dict[str, dict[str, Any]] = {
    "Sun": ALFONSINE_1483_RADICES["aux_solis_et_veneris"],
    "Venus": ALFONSINE_1483_RADICES["aux_solis_et_veneris"],
    "Saturn": ALFONSINE_1483_RADICES["aux_saturni"],
    "Jupiter": ALFONSINE_1483_RADICES["aux_iouis"],
    "Mars": ALFONSINE_1483_RADICES["aux_martis"],
    "Mercury": ALFONSINE_1483_RADICES["aux_mercurii"],
}

# Authentic Ratdolt 1483 precession, solar, lunar, and planetary equation parameters (e2v-g5v, pp. 79-117).
ALF_LINEAR_RATE: float = ALFONSINE_1483_DAILY_RATES["motus_augium_et_stellarum_fixarum"]["deg_per_day"]
ALF_ACCESS_RATE: float = ALFONSINE_1483_DAILY_RATES["motus_accessus_recessus_8ae_sphaerae"]["deg_per_day"]
ALF_ACCESS_RADIX_INCARNATION: float = ALFONSINE_1483_RADICES["motus_accessus_recessus_8ae_sphaerae"]["entries"]["incarnation"]["degrees"]
ALF_LINEAR_RADIX_INCARNATION: float = 0.0
ALF_TREPIDATION_AMPLITUDE: float = 9.0

ALF_SUN_RATE: float = ALFONSINE_1483_DAILY_RATES["sol_venus_mercurius"]["deg_per_day"]
# Exact solar eccentricity producing Ratdolt 1483 e3r max solar equation 2;10,00 deg (e = 2;16,06 in R = 60).
ALF_SUN_MAX_EQ_DEG: float = sexagesimal(2, 10)
ALF_SUN_E: float = 60.0 * math.sin(ALF_SUN_MAX_EQ_DEG * DEG)
# Exact lunar epicycle radius producing Ratdolt 1483 e5v max lunar equation of anomaly 4;56,00 deg (r = 5;09,40).
ALF_MOON_EPICYCLE: float = 60.0 * math.sin(sexagesimal(4, 56) * DEG)

#: Authentic 1483 Ratdolt eccentricities and epicycle radii (R = 60), verified from fols. e7r-g5v (pp. 88-117).
ALFONSINE_1483_PLANET_PARAMS: dict[str, dict[str, float]] = {
    "Saturn": {"e": sexagesimal(3, 25), "r": sexagesimal(6, 30)},       # f1r (p. 91): max eq_c 6;31, eq_a 6;13
    "Jupiter": {"e": sexagesimal(3, 7), "r": sexagesimal(11, 30)},      # f3v (p. 97): max eq_c 5;57 (vs Almagest 5;15!), eq_a 11;03
    "Mars": {"e": sexagesimal(6, 0), "r": sexagesimal(39, 30)},         # f6v (p. 103): max eq_c 11;24
    "Venus": {"e": ALF_SUN_E / 2.0, "r": sexagesimal(43, 10)},          # g1v (p. 109): max eq_c 2;10 (matches Sun, vs Almagest 2;23!)
    "Mercury": {"e": sexagesimal(3, 0), "r": sexagesimal(22, 30)},      # g4v (p. 115): max eq_c 3;02, eq_a 22;02
}

# ---------------------------------------------------------------------------
# Legacy v0.6 reconstructed constants (retained strictly for radix_mode="reconstructed_1252")
# ---------------------------------------------------------------------------

_RECONSTRUCTED_SUN_E: float = sexagesimal(2, 16)
_RECONSTRUCTED_LINEAR_RATE: float = 360.0 / (49000.0 * 365.25)
_RECONSTRUCTED_ACCESS_RATE: float = 360.0 / (7000.0 * 365.25)

#: Legacy v0.6 recalled Incarnation apogees (retained for ``radix_mode="reconstructed_1252"``;
#: superseded by ``ALFONSINE_1483_APOGEES``).
ALF_APOGEES_8TH: dict[str, float] = {
    "Sun": sexagesimal(71, 25, 23),
    "Venus": sexagesimal(71, 25, 23),
    "Saturn": sexagesimal(234, 23, 23),
    "Jupiter": sexagesimal(153, 37, 23),
    "Mars": sexagesimal(114, 10, 23),
    "Mercury": sexagesimal(190, 39, 23),
}

#: Legacy v0.6 reconstructed Toledo-1252 tropical radices and rates (used only when
#: ``radix_mode="reconstructed_1252"``; default ``"parisian_1483"`` uses ``ALFONSINE_1483_RADICES``).
ALF_RADICES: dict[str, dict[str, float]] = {
    "Sun": {"lon0": sexagesimal(77, 25), "rate_lon": ALF_SUN_RATE},
    "Moon": {
        "lon0": sexagesimal(348, 44),
        "anom0": sexagesimal(263, 48),
        "node0": sexagesimal(183, 46),
        "rate_lon": 13.176396474584804,
        "rate_anom": 13.064992950184804,
        "rate_node": -0.052953765615331966,
    },
    "Saturn": {"lon0": sexagesimal(263, 46), "rate_lon": 0.03349790742231348},
    "Jupiter": {"lon0": sexagesimal(16, 32), "rate_lon": 0.08312943941957564},
    "Mars": {"lon0": sexagesimal(182, 2), "rate_lon": 0.5240710868473648},
    "Venus": {"anom0": sexagesimal(45, 17), "rate_anom": 0.6165213744668036},
    "Mercury": {"anom0": sexagesimal(224, 8), "rate_anom": 3.1067297035263515},
}

ALFONSINE_PROVENANCE: dict[str, str] = {
    "edition": (
        "Alfonso X of Castile, Tabulae astronomicae (Venice: Erhard Ratdolt, 4 July 1483, "
        "editio princeps; BNCF Magl. A.5.43, GW 1257, 204 pp.), fols. c4r-c5v, c8r-d1r, d3v-g5v."
    ),
    "epochs": (
        "Ratdolt 1483 c4r-c5v (PDF pp. 50-53) Toledo noon-preceding astronomical epochs: "
        "Nabonassar JDN 1448637.0 (Delta=-272,786d), Caesar JDN 1707543.0 (Delta=-13,880d), "
        "Incarnation 1 BC Dec 31 noon JDN 1721423.0, Alfonso 1252 May 31 noon JDN 2178502.0 "
        "(Delta=+457,079d = 2,6,57,59 base-60)."
    ),
    "structure": (
        "Parisian Alfonsine Tables (parisian_1483 default): tropical 9th-sphere mean motions; "
        "apogees carry 49,000-yr linear motus augium + 7,000-yr 8th-sphere trepidation "
        "arcsin(sin(9 deg) * sin(theta)) (d3v, PDF p. 65). Legacy reconstructed_1252 retained as fallback."
    ),
    "sun_rate": "Ratdolt 1483 d5r (PDF p. 68): 0s 0;59,8,19,37,19,13,56 deg/day (365d 5h 49m 16s).",
    "sun_radix": "Ratdolt 1483 c8r (PDF p. 58): 1s 16;37,12,38,42 (Alfonso) / 4s 38;21,0,30,28 (Incarnation).",
    "apogees": (
        "Ratdolt 1483 c8r-d1r (PDF pp. 58-60): printed 'Radices augis ... sine motu 8e sphaere' "
        "for Sun/Venus, Saturn, Jupiter, Mars, and Mercury across all 4 eras."
    ),
    "access_radix": (
        "Ratdolt 1483 c8r (PDF p. 58): 5s 59;12,34 (Incarnation), 1s 3;34,4 (Alfonso); "
        "rate d4r (p. 66) 0;0,0,30,24,49 deg/day; equation d3v (p. 65) max 9;00,00 deg."
    ),
    "planet_and_moon_radices": (
        "Ratdolt 1483 c8r-d1r (PDF pp. 58-60): all 68 printed Toledo epoch radices across 17 tables "
        "x 4 eras (Nabonassar, Caesar, Incarnation, Alfonso), 300-DPI visually verified."
    ),
    "planet_and_moon_rates": (
        "Ratdolt 1483 d4r-e2r (PDF pp. 66-78): all 13 printed 1-day sexagesimal mean-motion tables, "
        "verified against row-60 checksums and cross-era differences."
    ),
    "era_consistency": (
        "Exact Fraction cross-check across all 17 tables x 4 eras: <= 0.032 arcsec residual on all "
        "5/6-column tables and <= 1.63 arcsec on 4-column arcsecond-only aux_solis_et_veneris."
    ),
    "geometry": (
        "Ratdolt 1483 equation tables (e2v-g5v, PDF pp. 79-117): Sun max eq 2;10 (e = 2;16,06), "
        "Moon epicycle max 4;56 (r = 5;09,40), Jupiter max eq_c 5;57 (e = 3;07), Venus max eq_c "
        "2;10 (e = 1;08,03), Saturn/Mars/Mercury Ptolemaic eccentricities and epicycles."
    ),
    "latitudes": (
        "Almagest Book XIII latitude theory applied to Alfonsine geometry; Moon uses printed 1483 "
        "argumentum latitudinis (c8v, d6v) counted from the ascending node."
    ),
    "printed_errata": (
        "Ratdolt 1483 d8r row 1 (Saturn 1d) prints '41' in 6th place vs canonical '21' proven by "
        "rows 2/3/60 (both recorded in ALFONSINE_1483_DAILY_RATES['saturnus']); e3r (Sun eq 1s 23 deg) "
        "prints 3;8,2 instead of 2;8,2."
    ),
}


@dataclass(frozen=True)
class AlfonsinePrecession:
    linear_deg: float
    access_argument_deg: float
    trepidation_deg: float

    @property
    def total_deg(self) -> float:
        return self.linear_deg + self.trepidation_deg


def alfonsine_trepidation_equation(access_argument_deg: float) -> float:
    """Ratdolt 1483 d3v (p. 65) 8th-sphere trepidation equation ``arcsin(sin(9 deg) * sin(theta))``."""
    val = math.sin(ALF_TREPIDATION_AMPLITUDE * DEG) * math.sin(norm360(access_argument_deg) * DEG)
    val = max(-1.0, min(1.0, val))
    return math.degrees(math.asin(val))


def alfonsine_precession(jd_ut: float) -> AlfonsinePrecession:
    """Motion of the eighth sphere since the 1483 Incarnation epoch (1 BC Dec 31 noon Toledo).

    Returns linear 49,000-year *motus augium* precession, 7,000-year *accessus et recessus*
    argument ``theta``, and spherical trepidation equation ``arcsin(sin(9 deg) * sin(theta))``
    matching Ratdolt 1483 fol. d3v (PDF p. 65) to < 0.3 arcsec.
    """
    d = jd_ut - JD_UT_INCARNATION_EPOCH
    lin = ALF_LINEAR_RADIX_INCARNATION + ALF_LINEAR_RATE * d
    arg = norm360(ALF_ACCESS_RADIX_INCARNATION + ALF_ACCESS_RATE * d)
    return AlfonsinePrecession(lin, arg, alfonsine_trepidation_equation(arg))


def _reconstructed_precession(jd_ut: float) -> AlfonsinePrecession:
    """Legacy v0.6 precession kernel used strictly when ``radix_mode='reconstructed_1252'``."""
    d = jd_ut - _JD_RECONSTRUCTED_INCARNATION_NOON
    lin = ALF_LINEAR_RADIX_INCARNATION + _RECONSTRUCTED_LINEAR_RATE * d
    arg = norm360(ALF_ACCESS_RADIX_INCARNATION + _RECONSTRUCTED_ACCESS_RATE * d)
    return AlfonsinePrecession(lin, arg, ALF_TREPIDATION_AMPLITUDE * math.sin(arg * DEG))


def _validate_era(era: str) -> AlfonsineEraEpoch:
    key = era.strip().lower()
    if key not in ALFONSINE_1483_EPOCHS:
        valid = ", ".join(sorted(ALFONSINE_1483_EPOCHS))
        raise ValueError(f"Unknown Alfonsine 1483 era {era!r}; expected one of: {valid}")
    return ALFONSINE_1483_EPOCHS[key]


def alfonsine_mean_motions(jd: float, era: str = "alfonso") -> dict[str, Any]:
    """Compute Parisian 1483 Alfonsine mean longitudes, arguments, and tropical apogees at ``jd`` UT.

    Propagation may start from any of the four printed Ratdolt 1483 eras (``"nabonassar"``,
    ``"caesar"``, ``"incarnation"``, or ``"alfonso"``); all four agree to <= 0.032 arcsec on
    planetary mean longitudes and <= 1.63 arcsec on the 4-column solar/Venus apogee table.
    """
    epoch = _validate_era(era)
    dt = jd - epoch.jd_ut

    def propagate(table_key: str) -> float:
        tbl = ALFONSINE_1483_RADICES[table_key]
        r0 = tbl["entries"][epoch.key]["degrees"]
        rate = ALFONSINE_1483_DAILY_RATES[tbl["rate_key"]]["deg_per_day"]
        return norm360(r0 + rate * dt)

    access_arg = propagate("motus_accessus_recessus_8ae_sphaerae")
    trep_deg = alfonsine_trepidation_equation(access_arg)
    d_linear = ALF_LINEAR_RATE * dt

    sun_mean = propagate("sol_venus_mercurius_medius_motus")
    moon_mean = propagate("luna_medius_motus")
    moon_anom = propagate("luna_argumentum")
    moon_arg_lat = propagate("luna_argumentum_latitudinis")
    moon_elong = propagate("luna_elongatio_a_sole")
    caput_retro = propagate("caput_draconis")
    asc_node = norm360(360.0 - caput_retro)
    desc_node = norm360(asc_node + 180.0)

    saturn_mean = propagate("saturnus_medius_motus")
    jupiter_mean = propagate("iuppiter_medius_motus")
    mars_mean = propagate("mars_medius_motus")
    venus_anom = propagate("venus_argumentum")
    mercury_anom = propagate("mercurius_argumentum")

    apogees: dict[str, float] = {}
    for body, tbl in ALFONSINE_1483_APOGEES.items():
        aux0 = tbl["entries"][epoch.key]["degrees"]
        apogees[body] = norm360(aux0 + d_linear + trep_deg)

    mean_lons: dict[str, float] = {
        "Sun": sun_mean,
        "Moon": moon_mean,
        "Mercury": sun_mean,
        "Venus": sun_mean,
        "Mars": mars_mean,
        "Jupiter": jupiter_mean,
        "Saturn": saturn_mean,
        "AscendingNode": asc_node,
        "DescendingNode": desc_node,
    }
    mean_args: dict[str, float] = {
        "MoonAnomaly": moon_anom,
        "MoonArgLatitude": moon_arg_lat,
        "MoonElongation": moon_elong,
        "CaputDraconisRetrograde": caput_retro,
        "VenusAnomaly": venus_anom,
        "MercuryAnomaly": mercury_anom,
        "AccessRecess": access_arg,
    }
    physical_signs: dict[str, str] = {
        body: format_physical_sign(val, places=3) for body, val in mean_lons.items()
    }
    return {
        "era": epoch.key,
        "epoch_jdn_toledo_noon": epoch.jdn_toledo_noon,
        "epoch_jd_ut": epoch.jd_ut,
        "jd_ut": jd,
        "dt_days": dt,
        "mean_longitudes_deg": mean_lons,
        "mean_arguments_deg": mean_args,
        "precession_deg": {
            "linear_augium_since_era": d_linear,
            "access_argument_deg": access_arg,
            "trepidation_deg": trep_deg,
        },
        "apogees_deg": apogees,
        "physical_signs": physical_signs,
    }


def verify_alfonsine_era_consistency(reference_era: str = "incarnation") -> dict[str, Any]:
    """Cross-check all 68 printed Ratdolt 1483 radices against ``Delta_JD * daily_rate (mod 360)``.

    Uses exact ``Fraction`` arithmetic across all 17 radix tables and all 4 eras (Nabonassar,
    Caesar, Incarnation, Alfonso), verifies internal 1483 identities (elongation, latitude rate,
    printed base-60 day counts), and documents authentic 1483 print errata.
    """
    ref_epoch = _validate_era(reference_era)
    other_eras = [k for k in ALFONSINE_1483_EPOCHS if k != ref_epoch.key]

    rows: list[dict[str, Any]] = []
    max_high_prec_arcsec = 0.0
    max_all_arcsec = 0.0
    all_passed = True

    for table_key, tbl in ALFONSINE_1483_RADICES.items():
        rate_frac: Fraction = ALFONSINE_1483_DAILY_RATES[tbl["rate_key"]]["fraction"]
        r_ref: Fraction = tbl["entries"][ref_epoch.key]["fraction"]
        cols = int(tbl["columns_printed"])
        # 5/6-column tables (to thirds/fourths) agree to <= 0.05 arcsec; 4-column tables
        # (arcseconds only) agree to <= 3.5 arcsec across the full 2,000-year span.
        tol_arcsec = 0.1 if cols >= 5 else 3.5

        era_residuals: dict[str, float] = {}
        table_max = 0.0
        for era_key in other_eras:
            ep = ALFONSINE_1483_EPOCHS[era_key]
            delta_days = ep.days_from_incarnation - ref_epoch.days_from_incarnation
            pred = (r_ref + delta_days * rate_frac) % Fraction(360)
            obs: Fraction = tbl["entries"][era_key]["fraction"]
            diff_deg = (obs - pred + Fraction(180)) % Fraction(360) - Fraction(180)
            diff_arcsec = float(diff_deg * 3600)
            era_residuals[era_key] = round(diff_arcsec, 5)
            abs_arcsec = abs(diff_arcsec)
            table_max = max(table_max, abs_arcsec)
            max_all_arcsec = max(max_all_arcsec, abs_arcsec)
            if cols >= 5:
                max_high_prec_arcsec = max(max_high_prec_arcsec, abs_arcsec)

        passed = table_max <= tol_arcsec
        if not passed:
            all_passed = False
        rows.append(
            {
                "table": table_key,
                "signature": tbl["signature"],
                "pdf_page": tbl["pdf_page"],
                "columns_printed": cols,
                "tolerance_arcsec": tol_arcsec,
                "max_abs_residual_arcsec": round(table_max, 5),
                "residuals_arcsec": era_residuals,
                "passed": passed,
            }
        )

    # Verify exact internal 1483 mathematical identities in Fraction arithmetic
    r_sol = ALFONSINE_1483_DAILY_RATES["sol_venus_mercurius"]["fraction"]
    r_moon = ALFONSINE_1483_DAILY_RATES["luna_medius_motus"]["fraction"]
    r_elong = ALFONSINE_1483_DAILY_RATES["luna_elongatio_a_sole"]["fraction"]
    r_caput = ALFONSINE_1483_DAILY_RATES["caput_draconis"]["fraction"]
    r_arglat = ALFONSINE_1483_DAILY_RATES["luna_argumentum_latitudinis"]["fraction"]

    elong_rate_exact = (r_moon - r_sol) == r_elong
    arglat_rate_exact = (r_moon + r_caput) == r_arglat

    elong_radix_exact = all(
        (
            ALFONSINE_1483_RADICES["luna_medius_motus"]["entries"][e]["fraction"]
            - ALFONSINE_1483_RADICES["sol_venus_mercurius_medius_motus"]["entries"][e]["fraction"]
        )
        % Fraction(360)
        == ALFONSINE_1483_RADICES["luna_elongatio_a_sole"]["entries"][e]["fraction"]
        for e in ALFONSINE_1483_EPOCHS
    )

    arglat_offsets = [
        (
            ALFONSINE_1483_RADICES["luna_medius_motus"]["entries"][e]["fraction"]
            + ALFONSINE_1483_RADICES["caput_draconis"]["entries"][e]["fraction"]
            - ALFONSINE_1483_RADICES["luna_argumentum_latitudinis"]["entries"][e]["fraction"]
        )
        % Fraction(360)
        for e in ALFONSINE_1483_EPOCHS
    ]
    arglat_offset_spread_arcsec = float((max(arglat_offsets) - min(arglat_offsets)) * 3600)
    arglat_offset_14min_consistent = (
        arglat_offset_spread_arcsec <= 0.02
        and all(abs(float((off - Fraction(14, 60)) * 3600)) <= 0.5 for off in arglat_offsets)
    )

    sexagesimal_days_exact = all(
        sum(d * (60 ** (3 - i)) for i, d in enumerate(ep.printed_sexagesimal_days_to_alfonso))
        == ep.days_before_alfonso
        and int(ALFONSINE_1483_EPOCHS["alfonso"].jdn_toledo_noon - ep.jdn_toledo_noon)
        == ep.days_before_alfonso
        for ep in ALFONSINE_1483_EPOCHS.values()
    )

    identities = {
        "elongation_rate_exact": elong_rate_exact,
        "elongation_radices_exact_all_4_eras": elong_radix_exact,
        "lunar_arg_latitude_rate_exact": arglat_rate_exact,
        "lunar_arg_latitude_constant_offset_all_4_eras": arglat_offset_14min_consistent,
        "printed_base60_era_day_counts_exact": sexagesimal_days_exact,
    }
    all_passed = all_passed and all(identities.values())

    return {
        "reference_era": ref_epoch.key,
        "edition": ALFONSINE_PROVENANCE["edition"],
        "all_passed": all_passed,
        "tables_checked": len(rows),
        "era_pairs_checked": len(rows) * len(other_eras),
        "max_residual_arcsec_high_precision": round(max_high_prec_arcsec, 5),
        "max_residual_arcsec_all": round(max_all_arcsec, 5),
        "identities": identities,
        "rows": rows,
        "printed_errata": [
            {
                "table": "saturnus_1d",
                "signature": "d8r",
                "pdf_page": 74,
                "printed": "0s 0;2,0,35,17,40,41",
                "canonical": "0s 0;2,0,35,17,40,21",
                "proof": "Row 2 (4,1,10,35,20,42), Row 3 (6,1,45,53,1,3), and Row 60 (2,0,35,17,40,21,0).",
            },
            {
                "table": "aequatio_solis_1s_23deg",
                "signature": "e3r",
                "pdf_page": 80,
                "printed": "3;8,2",
                "canonical": "2;8,2",
                "proof": "Monotonicity between 1s 22 deg (2;7,37) and 1s 24 deg (2;8,27).",
            },
        ],
    }


def _alfonsine_positions_reconstructed_1252(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Legacy v0.6 Toledo-1252 modern-mean reconstruction (retained for comparison)."""
    t = jd_ut - _JD_UT_RECONSTRUCTED_1252_EPOCH
    prec = _reconstructed_precession(jd_ut)
    prec0 = _reconstructed_precession(_JD_UT_RECONSTRUCTED_1252_EPOCH)
    d_trep = prec.trepidation_deg - prec0.trepidation_deg

    def apogee(body: str) -> float:
        return norm360(ALF_APOGEES_8TH[body] + prec.total_deg)

    rs = ALF_RADICES["Sun"]
    sun_mean = norm360(rs["lon0"] + rs["rate_lon"] * t + d_trep)
    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition(
            "Sun", "alfonsine", eccentric_sun(sun_mean, apogee("Sun"), _RECONSTRUCTED_SUN_E), 0.0, sun_mean, apogee("Sun")
        )
    }
    rm = ALF_RADICES["Moon"]
    m_lon = norm360(rm["lon0"] + rm["rate_lon"] * t + d_trep)
    m_anom = norm360(rm["anom0"] + rm["rate_anom"] * t)
    node = norm360(rm["node0"] + rm["rate_node"] * t + d_trep)
    true_lon, eq = prosneusis_moon(sun_mean, m_lon, m_anom)
    arg_n = norm360(m_lon - node - 90.0)
    lat = lunar_latitude_from_elements(m_lon, arg_n, eq)
    out["Moon"] = HistoricalPosition("Moon", "alfonsine", true_lon, lat.beta_deg, m_lon)
    for b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        p, r0 = PLANET_PARAMS[b], ALF_RADICES[b]
        if b in ("Mars", "Jupiter", "Saturn"):
            mean_lon = norm360(r0["lon0"] + r0["rate_lon"] * t + d_trep)
            mean_anom = norm360(sun_mean - mean_lon)
        else:
            mean_lon = sun_mean
            mean_anom = norm360(r0["anom0"] + r0["rate_anom"] * t)
        g = epicycle_geometry(b, mean_lon, mean_anom, apogee(b), p["e"], p["r"])
        beta = almagest_latitude_from_geometry(b, g).beta_deg
        out[b] = HistoricalPosition(b, "alfonsine", g.true_lon_deg, beta, mean_lon, g.apogee_deg)
    out.update(_node_rows("alfonsine", node))
    return out


def alfonsine_positions(
    jd_ut: float,
    *,
    radix_mode: str = "parisian_1483",
    era: str = "alfonso",
) -> dict[str, HistoricalPosition]:
    """Alfonsine 7 planets (Book XIII latitudes) plus mean lunar nodes.

    Parameters
    ----------
    jd_ut:
        Julian Day (UT).
    radix_mode:
        ``"parisian_1483"`` (default) uses the authentic Ratdolt 1483 printed Parisian
        sexagesimal radices, daily mean motions, apogees, spherical trepidation, and
        1483 equation parameters. ``"reconstructed_1252"`` selects the legacy v0.6
        Toledo-1252 modern-mean reconstruction for side-by-side comparison.
    era:
        Root era for ``"parisian_1483"`` propagation (``"alfonso"``, ``"incarnation"``,
        ``"caesar"``, or ``"nabonassar"``). All four agree to <= 0.032 arcsec.
    """
    mode = radix_mode.strip().lower()
    if mode == "reconstructed_1252":
        return _alfonsine_positions_reconstructed_1252(jd_ut)
    if mode != "parisian_1483":
        raise ValueError(
            f"Unknown Alfonsine radix_mode {radix_mode!r}; expected 'parisian_1483' or 'reconstructed_1252'"
        )

    mm = alfonsine_mean_motions(jd_ut, era=era)
    mlons = mm["mean_longitudes_deg"]
    margs = mm["mean_arguments_deg"]
    apogees = mm["apogees_deg"]

    sun_mean = mlons["Sun"]
    sun_apogee = apogees["Sun"]
    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition(
            "Sun",
            "alfonsine",
            eccentric_sun(sun_mean, sun_apogee, ALF_SUN_E),
            0.0,
            sun_mean,
            sun_apogee,
        )
    }

    m_lon = mlons["Moon"]
    m_anom = margs["MoonAnomaly"]
    m_arg_lat = margs["MoonArgLatitude"]
    true_lon, eq = prosneusis_moon(sun_mean, m_lon, m_anom, epicycle_r=ALF_MOON_EPICYCLE)
    # 1483 argumentum latitudinis is counted from the ascending node; convert to Almagest north-limit frame.
    lat = lunar_latitude_from_elements(m_lon, norm360(m_arg_lat - 90.0), eq)
    out["Moon"] = HistoricalPosition("Moon", "alfonsine", true_lon, lat.beta_deg, m_lon)

    for b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        p = ALFONSINE_1483_PLANET_PARAMS[b]
        if b in ("Mars", "Jupiter", "Saturn"):
            mean_lon = mlons[b]
            mean_anom = norm360(sun_mean - mean_lon)
        else:
            mean_lon = sun_mean
            mean_anom = margs["VenusAnomaly"] if b == "Venus" else margs["MercuryAnomaly"]
        g = epicycle_geometry(b, mean_lon, mean_anom, apogees[b], p["e"], p["r"])
        beta = almagest_latitude_from_geometry(b, g).beta_deg
        out[b] = HistoricalPosition(b, "alfonsine", g.true_lon_deg, beta, mean_lon, g.apogee_deg)

    out.update(_node_rows("alfonsine", mlons["AscendingNode"]))
    return out


# ---------------------------------------------------------------------------
# al-Battani (Zij al-Sabi, Raqqa 39;03 E; Nallino 1899-1907)
# ---------------------------------------------------------------------------

RAQQA_EAST_LON_DEG: float = sexagesimal(39, 3)  # ar-Raqqah (Syria), 39 deg 03 min E
BATTANI_OBLIQUITY_DEG: float = sexagesimal(23, 35, 0)  # 23 deg 35 min 00 sec (Cap. IV, p. 12)
BATTANI_TROPICAL_YEAR_DAYS: float = sexagesimal(365, 14, 26)  # 365d 5h 46m 24s = 365;14,26 d
BATTANI_SUN_RATE: float = sexagesimal(0, 59, 8, 20, 46, 56) + 14.0 / (60.0 ** 6)  # Cap. XXVII, p. 42
BATTANI_PRECESSION_DEG_PER_JULIAN_YEAR: float = 1.0 / 66.0  # 1 deg per 66 Julian years (54.545"/yr)
BATTANI_PRECESSION_DEG_PER_DAY: float = 1.0 / (66.0 * 365.25)
BATTANI_SUN_E: float = sexagesimal(2, 4, 45)  # e = 2p 04' 45" in R = 60 (Cap. XXVIII, p. 44)
BATTANI_SUN_MAX_EQ_DEG: float = sexagesimal(1, 59, 10)  # 1 deg 59 min 10 sec

# Epoch: Annus Romanus (Seleucid / Dhu al-Qarnayn) 1191 fictus = 1 Adhar (1 March AD 880), noon-preceding
# astronomical 0d = AD 880 Feb 29 12:00 LMT ar-Raqqah (JDN 2042537.0; leap year 880).
JD_BATTANI_EPOCH_NOON: float = 2042537.0
JD_UT_BATTANI_EPOCH: float = JD_BATTANI_EPOCH_NOON - RAQQA_EAST_LON_DEG / 360.0
BATTANI_SUN_APOGEE_880: float = sexagesimal(82, 14)  # 82;14 at AD 880 (82;17 at AD 883, Cap. XXVIII)
BATTANI_APOGEE_SHIFT_FROM_PTOLEMY_DEG: float = sexagesimal(11, 10)  # Star catalogue shift AD 138 -> AD 880

# Exact daily mean-motion rates from Nallino Pars II 20-Julian-year (7,305d) tables (fols. 186v-205v).
_BATTANI_20YR_DAYS: float = 7305.0
BATTANI_DAILY_RATES: dict[str, float] = {
    "Sun": BATTANI_SUN_RATE,
    "Moon_lon": (267.0 * 360.0 + sexagesimal(133, 35, 33)) / _BATTANI_20YR_DAYS,
    "Moon_anom": (265.0 * 360.0 + sexagesimal(39, 41, 59)) / _BATTANI_20YR_DAYS,
    "Node_retro": (1.0 * 360.0 + sexagesimal(26, 48, 23)) / _BATTANI_20YR_DAYS,
    "Saturn": sexagesimal(244, 43) / _BATTANI_20YR_DAYS,
    "Jupiter": (1.0 * 360.0 + sexagesimal(247, 18)) / _BATTANI_20YR_DAYS,
    "Mars": (10.0 * 360.0 + sexagesimal(228, 22)) / _BATTANI_20YR_DAYS,
    "Venus_anom": (12.0 * 360.0 + sexagesimal(183, 43)) / _BATTANI_20YR_DAYS,
    "Mercury_anom": (63.0 * 360.0 + sexagesimal(14, 28)) / _BATTANI_20YR_DAYS,
}

#: al-Battani 1191 Seleucid (AD 880) planetary apogees (moving at 1 deg / 66 Julian years) & Ptolemaic ecc/epicycles.
BATTANI_PLANET_PARAMS: dict[str, dict[str, float]] = {
    "Saturn": {
        "apogee0": sexagesimal(244, 28),
        "rate_lon": BATTANI_DAILY_RATES["Saturn"],
        "rate_anom": BATTANI_SUN_RATE - BATTANI_DAILY_RATES["Saturn"],
        "e": PLANET_PARAMS["Saturn"]["e"],
        "r": PLANET_PARAMS["Saturn"]["r"],
    },
    "Jupiter": {
        "apogee0": sexagesimal(164, 28),
        "rate_lon": BATTANI_DAILY_RATES["Jupiter"],
        "rate_anom": BATTANI_SUN_RATE - BATTANI_DAILY_RATES["Jupiter"],
        "e": PLANET_PARAMS["Jupiter"]["e"],
        "r": PLANET_PARAMS["Jupiter"]["r"],
    },
    "Mars": {
        "apogee0": sexagesimal(126, 58),
        "rate_lon": BATTANI_DAILY_RATES["Mars"],
        "rate_anom": BATTANI_SUN_RATE - BATTANI_DAILY_RATES["Mars"],
        "e": PLANET_PARAMS["Mars"]["e"],
        "r": PLANET_PARAMS["Mars"]["r"],
    },
    "Venus": {
        "apogee0": BATTANI_SUN_APOGEE_880,  # Venus apogee tied to solar apogee 82;14 at AD 880 (82;17 in AD 883)
        "rate_lon": BATTANI_SUN_RATE,
        "rate_anom": BATTANI_DAILY_RATES["Venus_anom"],
        "e": PLANET_PARAMS["Venus"]["e"],
        "r": PLANET_PARAMS["Venus"]["r"],
    },
    "Mercury": {
        "apogee0": sexagesimal(201, 28),
        "rate_lon": BATTANI_SUN_RATE,
        "rate_anom": BATTANI_DAILY_RATES["Mercury_anom"],
        "e": PLANET_PARAMS["Mercury"]["e"],
        "r": PLANET_PARAMS["Mercury"]["r"],
    },
}

#: al-Battani printed 1191 Seleucid radices (AD 880 Feb 29 noon Raqqa, Nallino Pars II pp. 72, 75, 102, 238).
BATTANI_RADICES: dict[str, dict[str, float]] = {
    "Sun": {
        "lon0": sexagesimal(342, 48, 50),
        "apogee0": BATTANI_SUN_APOGEE_880,
    },
    "Moon": {
        "lon0": sexagesimal(165, 40, 17),
        "anom0": sexagesimal(108, 20, 0),
        "node_complement0": sexagesimal(176, 23, 0),  # 360 - Omega; true Omega = 183;37,00
        "rate_lon": BATTANI_DAILY_RATES["Moon_lon"],
        "rate_anom": BATTANI_DAILY_RATES["Moon_anom"],
        "rate_node_retro": BATTANI_DAILY_RATES["Node_retro"],
    },
    "Saturn": {"lon0": sexagesimal(28, 30), "apogee0": sexagesimal(244, 28)},
    "Jupiter": {"lon0": sexagesimal(234, 52), "apogee0": sexagesimal(164, 28)},
    "Mars": {"lon0": sexagesimal(206, 46), "apogee0": sexagesimal(126, 58)},
    "Venus": {"lon0": sexagesimal(342, 48, 50), "anom0": sexagesimal(99, 30), "apogee0": BATTANI_SUN_APOGEE_880},
    "Mercury": {"lon0": sexagesimal(342, 48, 50), "anom0": sexagesimal(91, 0), "apogee0": sexagesimal(201, 28)},
}

BATTANI_PROVENANCE: dict[str, str] = {
    "edition": (
        "Muhammad ibn Jabir al-Battani, Al-Battani sive Albatenii Opus Astronomicum, "
        "ed. C. A. Nallino (Milan 1899-1907, Pubblicazioni del R. Osservatorio di Brera XL), "
        "Pars I (1903), Pars II Tabulae (1907, Escorial MS 908), Pars III (1899)."
    ),
    "meridian": (
        "ar-Raqqah (Syria), 39 deg 03 min E (modern 39;01 E, 35;57 N; al-Battani adopted lat 36;00 N "
        "and offset +2/3 h = +10 deg east of Alexandria; Nallino Pars I Cap. IV p. 12 & Cap. XXVII p. 42)."
    ),
    "epoch": (
        "Annus Romanus (Seleucid / Dhu al-Qarnayn) 1191 fictus = 1 Adhar (1 March AD 880), "
        "astronomical 0d = AD 880 Feb 29 12:00 LMT ar-Raqqah (JDN 2042537.0; "
        "Nallino Pars II p. 72 fol. 186v, p. 75 fol. 188r, p. 102 fol. 205v, p. 238)."
    ),
    "obliquity": "23 deg 35 min 00 sec (solstitial arc 47;10 deg; Nallino Pars I Cap. IV p. 12, PDF p. 101).",
    "precession": (
        "1 deg per 66 Julian years (0;00,54,33 deg/yr = 54.545\"/yr; +11;10 deg star catalogue shift "
        "from Ptolemy AD 138 to AD 880; Nallino Pars II p. 107 fol. 208r, PDF p. 556)."
    ),
    "solar_model": (
        "Tropical year 365d 5h 46m 24s = 365;14,26 d (1d mean Sun = 0;59,8,20,46,56,14 deg/d), "
        "eccentricity e = 2p 04' 45\" (max equation 1;59,10 deg), solar apogee 82;14 deg at AD 880 "
        "(82;17 deg at AD 883, Gemini 22;17), anchored to autumnal equinox AD 882-09-19 "
        "(Nallino Pars I Cap. XXVII-XXVIII pp. 42-44, PDF pp. 131-133)."
    ),
    "planetary_and_lunar": (
        "Printed 1191 Seleucid radices and 20-Julian-year (7,305d) increments for Moon, Node, Saturn, "
        "Jupiter, Mars, Venus, and Mercury with apogees Sat 244;28, Jup 164;28, Mar 126;58, Ven 82;14, "
        "Mer 201;28 moving at 1 deg / 66 Julian yr; pure Ptolemaic Almagest XI.11 equant/epicycle geometry "
        "(Nallino Pars II p. 238, PDF p. 687)."
    ),
    "latitudes": "Almagest Book XIII planetary latitudes and 5;00 deg lunar inclination applied to al-Battani geometry.",
}


def al_battani_precession(jd_ut: float) -> float:
    """Cumulative al-Battani precession (deg) since 1191 Seleucid (AD 880 Feb 29 noon Raqqa) at 1 deg / 66 Julian years."""
    return (jd_ut - JD_UT_BATTANI_EPOCH) * BATTANI_PRECESSION_DEG_PER_DAY


def al_battani_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """al-Battani (*Zij al-Sabi*, Raqqa) 7 planets with Book XIII latitudes, plus mean lunar nodes."""
    t = jd_ut - JD_UT_BATTANI_EPOCH
    d_prec = t * BATTANI_PRECESSION_DEG_PER_DAY

    sun_mean = norm360(BATTANI_RADICES["Sun"]["lon0"] + BATTANI_SUN_RATE * t)
    sun_apogee = norm360(BATTANI_RADICES["Sun"]["apogee0"] + d_prec)
    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition(
            "Sun",
            "al_battani",
            eccentric_sun(sun_mean, sun_apogee, BATTANI_SUN_E),
            0.0,
            sun_mean,
            sun_apogee,
        )
    }

    rm = BATTANI_RADICES["Moon"]
    m_lon = norm360(rm["lon0"] + rm["rate_lon"] * t)
    m_anom = norm360(rm["anom0"] + rm["rate_anom"] * t)
    node_comp = norm360(rm["node_complement0"] + rm["rate_node_retro"] * t)
    asc_node = norm360(360.0 - node_comp)
    true_lon, eq = prosneusis_moon(sun_mean, m_lon, m_anom)
    arg_north = norm360(m_lon - asc_node - 90.0)
    lat = lunar_latitude_from_elements(m_lon, arg_north, eq)
    out["Moon"] = HistoricalPosition("Moon", "al_battani", true_lon, lat.beta_deg, m_lon)

    for b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        p = BATTANI_PLANET_PARAMS[b]
        r0 = BATTANI_RADICES[b]
        apogee = norm360(r0["apogee0"] + d_prec)
        if b in ("Mars", "Jupiter", "Saturn"):
            mean_lon = norm360(r0["lon0"] + p["rate_lon"] * t)
            mean_anom = norm360(sun_mean - mean_lon)
        else:
            mean_lon = sun_mean
            mean_anom = norm360(r0["anom0"] + p["rate_anom"] * t)
        g = epicycle_geometry(b, mean_lon, mean_anom, apogee, p["e"], p["r"])
        beta = almagest_latitude_from_geometry(b, g).beta_deg
        out[b] = HistoricalPosition(b, "al_battani", g.true_lon_deg, beta, mean_lon, g.apogee_deg)

    out.update(_node_rows("al_battani", asc_node))
    return out


# ---------------------------------------------------------------------------
# Erasmus Reinhold (1551) Prutenicae Tabulae Coelestium Motuum (Copernicus)
# ---------------------------------------------------------------------------

KOENIGSBERG_EAST_LON_DEG: float = sexagesimal(20, 30)  # Koenigsberg (Mons Regius Borussiae) 20 deg 30 min E
PRUTENIC_EGYPTIAN_YEAR_DAYS: float = 365.0
# Initium annorum Christi Dei = midnight 31 Dec 1 BCE / 1 Jan AD 1, Koenigsberg meridian (JDN 1721423.5).
JD_PRUTENIC_CHRIST_LOCAL: float = 1721423.5
JD_UT_PRUTENIC_EPOCH: float = JD_PRUTENIC_CHRIST_LOCAL - KOENIGSBERG_EAST_LON_DEG / 360.0

# Copernicus De revolutionibus III.6-12 / Reinhold Prutenicae (1551 / 1585 PDF pp. 82, 190, 214, 221)
PRUTENIC_MEAN_PREC_PERIOD_EGY_YR: float = 25816.0  # 360 deg in 25,816 Egyptian years (50.201"/Egy yr)
PRUTENIC_LIBRATION_PERIOD_EGY_YR: float = 1717.0   # 2*eta period (equinoctial libration)
PRUTENIC_OBLIQUITY_PERIOD_EGY_YR: float = 3434.0   # eta period (obliquity & solar eccentricity)

PRUTENIC_PREC_RADIX_CHRIST_DEG: float = sexagesimal(5, 32, 24, 6, 59)  # 0s 5;32,24,06,59 (PDF p. 190)
PRUTENIC_PREC_RATE_DEG_PER_DAY: float = sexagesimal(0, 0, 50, 12, 5, 8) / PRUTENIC_EGYPTIAN_YEAR_DAYS
PRUTENIC_ANOMALY_RADIX_CHRIST_DEG: float = sexagesimal(6, 40, 27, 28, 6)  # 0s 6;40,27,28,06 (PDF p. 190)
PRUTENIC_ANOMALY_RATE_DEG_PER_DAY: float = sexagesimal(0, 6, 17, 24, 8, 48) / PRUTENIC_EGYPTIAN_YEAR_DAYS
# Reinhold's exact prosthaphaeresis table amplitude on fol. 18r (PDF p. 221): 1;11,22,30 (Copernicus rounded: 1;10)
PRUTENIC_LIBRATION_AMP_DEG: float = sexagesimal(1, 11, 22, 30)
PRUTENIC_OBLIQUITY_MEAN_DEG: float = sexagesimal(23, 40, 0)       # Midpoint of 23;28 .. 23;52
PRUTENIC_OBLIQUITY_AMP_DEG: float = sexagesimal(0, 12, 0)         # +/- 12'

# Reinhold variable solar eccentricity (PDF p. 270: min eq 1;50,38 -> e_min ~ 0.03218; max eq 2;23,17 -> e_max ~ 0.04167)
_PRUTENIC_SUN_E_MAX: float = math.sin(math.radians(sexagesimal(2, 23, 17)))
_PRUTENIC_SUN_E_MIN: float = math.sin(math.radians(sexagesimal(1, 50, 38)))
PRUTENIC_SUN_E_MID: float = 0.5 * (_PRUTENIC_SUN_E_MAX + _PRUTENIC_SUN_E_MIN)
PRUTENIC_SUN_E_AMP: float = 0.5 * (_PRUTENIC_SUN_E_MAX - _PRUTENIC_SUN_E_MIN)

PRUTENIC_SIDEREAL_YEAR_DAYS: float = 365.0 + 6.0 / 24.0 + 9.0 / 1440.0 + 40.0 / 86400.0  # 365d 6h 9m 40s
PRUTENIC_SUN_SIDEREAL_RATE: float = sexagesimal(359, 44, 49, 10, 28, 28) / PRUTENIC_EGYPTIAN_YEAR_DAYS
# Exact Reinhold Epilogismos benchmark interval: Duke Albrecht (1490-05-17 10:56 AM Koenigsberg) = 543,993.4555556 d
_PRUTENIC_DT_ALBRECHT_1490: float = 543993.4555556
PRUTENIC_SUN_ANOMALY_RADIX_CHRIST_DEG: float = sexagesimal(211, 29, 2, 20, 49)  # 3s 31;29,02,20,49 (PDF p. 190)
PRUTENIC_SUN_ANOMALY_RATE_DEG_PER_DAY: float = (
    1489.0 * 360.0 + norm360(sexagesimal(325, 28, 56) - PRUTENIC_SUN_ANOMALY_RADIX_CHRIST_DEG)
) / _PRUTENIC_DT_ALBRECHT_1490
PRUTENIC_SUN_APOGEE_SID_CHRIST_DEG: float = norm360(
    sexagesimal(272, 29, 51, 32, 55) - PRUTENIC_SUN_ANOMALY_RADIX_CHRIST_DEG
)
PRUTENIC_SUN_APOGEE_SID_RATE_DEG_PER_DAY: float = (
    PRUTENIC_SUN_SIDEREAL_RATE - PRUTENIC_SUN_ANOMALY_RATE_DEG_PER_DAY
)

# Copernicus De rev. IV.8 double-epicycle Moon (R = 10,000)
PRUTENIC_MOON_R1: float = 1097.0
PRUTENIC_MOON_R2: float = 237.0
PRUTENIC_MOON_R: float = 10000.0

#: Verified Reinhold 1551/1585 Christi Dei radices (PDF p. 190) and daily mean motions (fols. 46r-80r & Epilogismos pp. 471, 473).
PRUTENIC_RADICES: dict[str, dict[str, float]] = {
    "Sun": {
        "sid_lon0": sexagesimal(272, 29, 51, 32, 55),   # 4s 32;29,51,32,55
        "rate_sid": PRUTENIC_SUN_SIDEREAL_RATE,
        "anom0": PRUTENIC_SUN_ANOMALY_RADIX_CHRIST_DEG,
        "rate_anom": PRUTENIC_SUN_ANOMALY_RATE_DEG_PER_DAY,
    },
    "Moon": {
        "elong0": sexagesimal(209, 58, 22, 36, 56),     # 3s 29;58,22,36,56
        "rate_elong": sexagesimal(12, 11, 26, 41, 29, 57) + 49.0 / (60.0 ** 6) + 37.0 / (60.0 ** 7),
        "anom0": sexagesimal(207, 13, 27, 41, 16),      # 3s 27;13,27,41,16
        # Copernicus De rev. IV.4 daily lunar anomaly rate (matches Duke Albrecht 1490 Moon lon to -0.84' & lat to +0.04')
        "rate_anom": sexagesimal(13, 3, 53, 56, 29, 38) + 38.0 / (60.0 ** 6),
        "arg_lat0": sexagesimal(129, 41, 50, 37, 59),   # 2s 9;41,50,37,59 (counted from northern limit!)
        "rate_arg_lat": (
            19990.0 * 360.0 + norm360(sexagesimal(49, 17, 59) - sexagesimal(129, 41, 50, 37, 59))
        ) / _PRUTENIC_DT_ALBRECHT_1490,
    },
    "Saturn": {
        "sid_lon0": sexagesimal(66, 41, 51, 25, 54),    # 1s 6;41,51,25,54
        "rate_sid": sexagesimal(0, 2, 0, 27, 17, 53) + 48.0 / (60.0 ** 6) + 56.0 / (60.0 ** 7),
        "aphelion_sid0": sexagesimal(225, 0, 5, 6),     # 3s 45;00,05,06
        "rate_aphelion_sid": sexagesimal(15, 11, 7) / _PRUTENIC_DT_ALBRECHT_1490,
    },
    "Jupiter": {
        "sid_lon0": sexagesimal(174, 14, 3, 24, 41),    # 2s 54;14,03,24,41
        "rate_sid": sexagesimal(0, 4, 59, 7, 34, 45) + 13.0 / (60.0 ** 6) + 58.0 / (60.0 ** 7),
        "aphelion_sid0": sexagesimal(153, 55, 54, 31),  # 2s 33;55,54,31
        "rate_aphelion_sid": sexagesimal(4, 28, 53) / _PRUTENIC_DT_ALBRECHT_1490,
    },
    "Mars": {
        "sid_lon0": sexagesimal(34, 7, 46, 34, 59),     # 0s 34;07,46,34,59
        "rate_sid": sexagesimal(0, 31, 26, 30, 58, 57) + 37.0 / (60.0 ** 6) + 39.0 / (60.0 ** 7),
        "aphelion_sid0": sexagesimal(107, 45, 32),      # 1s 47;45,32
        "rate_aphelion_sid": sexagesimal(11, 53, 59) / _PRUTENIC_DT_ALBRECHT_1490,
    },
    "Venus": {
        "anom0": sexagesimal(126, 46, 31, 35, 37),      # 2s 6;46,31,35,37
        "rate_anom": sexagesimal(0, 36, 59, 28, 0, 7) + 18.0 / (60.0 ** 6) + 12.0 / (60.0 ** 7),
        "aphelion_sid0": sexagesimal(48, 21, 0),        # 0s 48;21,00 (fixed sidereally under fixed stars)
        "rate_aphelion_sid": 0.0,
    },
    "Mercury": {
        "anom0": sexagesimal(46, 53, 1, 26, 57),        # 0s 46;53,01,26,57
        # Printed 1d Mercury commutation (Reinhold 1585 fol. 79r, PDF p. 343): 3;06,24,14,05,35,47,48
        "rate_anom": sexagesimal(3, 6, 24, 14, 5, 35) + 47.0 / (60.0 ** 6) + 48.0 / (60.0 ** 7),
        "aphelion_sid0": sexagesimal(186, 34, 48, 41),  # 3s 6;34,48,41
        "rate_aphelion_sid": sexagesimal(23, 58, 50) / _PRUTENIC_DT_ALBRECHT_1490,  # -> 210;33,39 sid / 237;33,09 trop at 1490
    },
}

#: Copernicus De revolutionibus V / Reinhold 1551 orbital eccentricities & radii (in R = 10,000 deferent units).
PRUTENIC_PLANET_PARAMS: dict[str, dict[str, float]] = {
    "Saturn": {"e1": 855.0, "e2": 285.0, "r_orb": 1090.0},
    "Jupiter": {"e1": 687.0, "e2": 229.0, "r_orb": 1916.0},
    "Mars": {"e1": 1460.0, "e2": 500.0, "r_orb": 6580.0},
    "Venus": {"e1": 312.0, "e2": 104.0, "r_orb": 7193.0},
    "Mercury": {"e1": 736.0, "e2": 212.0, "r_mid": 3763.0, "dr": 190.0},
}

PRUTENIC_PROVENANCE: dict[str, str] = {
    "edition": (
        "Erasmus Reinhold, Prutenicae Tabulae Coelestium Motuum (Tuebingen: Ulrich Morhart, 1551, "
        "editio princeps [SD633_300]; verified against Wittenberg: Matthaeus Welack, 1585 [ARes34403]), "
        "implementing Nicolaus Copernicus, De revolutionibus orbium coelestium (Nuremberg 1543)."
    ),
    "meridian": (
        "Koenigsberg (Mons Regius Borussiae) / Frombork (Frauenburg), 20 deg 30 min E "
        "(Reinhold table lat 54;17 N; Ansbach -0h56m, Wittenberg -0h47m, Venice -0h50m, Toledo -2h05m; "
        "1585 fol. 7r sig. T3, PDF p. 171)."
    ),
    "epoch": (
        "Initium annorum Christi Dei = midnight 31 Dec 1 BCE / 1 Jan AD 1 Koenigsberg meridian "
        "(JDN 1721423.5 local, JD_UT 1721423.44306); all 20 printed Christi Dei radices to fourths "
        "transcribed from Reinhold 1585 PDF p. 190."
    ),
    "precession_and_obliquity": (
        "Copernicus De rev. III.6-12 / Reinhold 1585 PDF pp. 82, 214, 216, 221: mean precession "
        "0;0,50,12,5,8 deg/Egy yr (25,816 Egy yr), simple anomaly eta 0;6,17,24,8,48 deg/Egy yr "
        "(3,434 / 1,717 Egy yr), equinoctial libration -A*sin(2*eta) with Reinhold table amplitude "
        "A = 1;11,22,30 (fol. 18r PDF p. 221; Copernicus rounded 1;10), obliquity 23;40 + 0;12*cos(eta) "
        "(23;28..23;52 deg). Reproduces Reinhold's 1490 (+40'05\", eps 23;28,31,47) and 1551 (+26'00\") checks to < 1\"."
    ),
    "solar_model": (
        "Copernicus De rev. III.16-22 / Reinhold 1585 PDF pp. 262, 267, 270, 471: 3,434-yr variable "
        "solar eccentricity (min eq 1;50,38 -> e_min ~ 0.03218 near 1550; max eq 2;23,17 -> e_max ~ 0.04167 "
        "at Ptolemy) and moving tropical solar apogee (Cancer 5;57 in 1490, Cancer 6;45 in 1515, Cancer 7;53 in 1551)."
    ),
    "lunar_model": (
        "Copernicus De rev. IV.8 double-epicycle Moon (R = 10,000, r1 = 1,097, r2 = 237; syzygy max eq 4;56, "
        "quadrature 7;40), argument of latitude counted from northernmost limit (5;00 deg inclination; PDF p. 471)."
    ),
    "planetary_models": (
        "Copernicus De rev. V heliocentric epicyclet models (Sat 855/285/1090, Jup 687/229/1916, Mar 1460/500/6580, "
        "Ven 312/104/7193 fixed sidereal apogee 48;21, Mer 736/212 oscillating radius 3763 - 190*cos(2k)) with "
        "Reinhold 1551/1585 sidereal apogee motions and mean rates (fols. 46r-80r, Epilogismos PDF pp. 471, 473)."
    ),
    "benchmark_duke_albrecht_1490": (
        "Duke Albrecht of Prussia nativity (17 May 1490, 10:56 AM Koenigsberg, 543,993.455556 d since Christ, "
        "Reinhold 1585 Epilogismos PDF pp. 471 & 473): reproduces all 7 planets at 0.20 deg RMS "
        "(Sun -0.00 deg, Moon +0.01 deg [lat +0.04'], Sat +0.01 deg, Jup -0.02 deg, Mar -0.09 deg, Ven +0.06 deg, Mer -0.51 deg)."
    ),
    "latitudes": "Book XIII ecliptic latitudes applied to Prutenic geocentric geometry; Moon uses printed north-limit argument.",
}


@dataclass(frozen=True)
class CopernicanPrecessionState:
    """Copernicus / Reinhold 1551 precession, equinoctial libration, obliquity, and solar eccentricity."""

    jd_ut: float
    mean_precession_deg: float
    anomaly_deg: float
    double_anomaly_deg: float
    libration_deg: float
    true_precession_deg: float
    obliquity_deg: float
    solar_eccentricity: float
    solar_eccentricity_r60: float
    solar_max_eq_deg: float
    solar_apogee_deg: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "jd_ut": round(self.jd_ut, 6),
            "mean_precession_deg": round(self.mean_precession_deg, 5),
            "anomaly_deg": round(self.anomaly_deg, 5),
            "double_anomaly_deg": round(self.double_anomaly_deg, 5),
            "libration_deg": round(self.libration_deg, 5),
            "true_precession_deg": round(self.true_precession_deg, 5),
            "obliquity_deg": round(self.obliquity_deg, 5),
            "solar_eccentricity": round(self.solar_eccentricity, 6),
            "solar_eccentricity_r60": round(self.solar_eccentricity_r60, 5),
            "solar_max_eq_deg": round(self.solar_max_eq_deg, 5),
            "solar_apogee_deg": round(self.solar_apogee_deg, 4),
        }


def copernican_precession_and_obliquity(jd_ut: float) -> CopernicanPrecessionState:
    """Compute Copernicus *De revolutionibus* III.6-20 / Reinhold *Prutenicae* 1551 precession,
    obliquity, variable solar eccentricity, and tropical solar apogee at ``jd_ut``."""
    dt = jd_ut - JD_UT_PRUTENIC_EPOCH
    mean_prec = PRUTENIC_PREC_RADIX_CHRIST_DEG + PRUTENIC_PREC_RATE_DEG_PER_DAY * dt
    eta = norm360(PRUTENIC_ANOMALY_RADIX_CHRIST_DEG + PRUTENIC_ANOMALY_RATE_DEG_PER_DAY * dt)
    two_eta = norm360(2.0 * eta)
    libration = -PRUTENIC_LIBRATION_AMP_DEG * math.sin(two_eta * DEG)
    true_prec = mean_prec + libration
    obliquity = PRUTENIC_OBLIQUITY_MEAN_DEG + PRUTENIC_OBLIQUITY_AMP_DEG * math.cos(eta * DEG)

    # 3,434-yr small-circle variable solar eccentricity & apogee equation (De rev. III.20 / Reinhold PDF p. 270)
    ex = PRUTENIC_SUN_E_MID + PRUTENIC_SUN_E_AMP * math.cos(eta * DEG)
    ey = -PRUTENIC_SUN_E_AMP * math.sin(eta * DEG)
    sol_e = math.hypot(ex, ey)
    sol_e_r60 = 60.0 * sol_e
    sol_max_eq = math.degrees(math.asin(min(1.0, sol_e)))
    apogee_libration = math.degrees(math.atan2(ey, ex))
    sol_apogee_sid = (
        PRUTENIC_SUN_APOGEE_SID_CHRIST_DEG
        + PRUTENIC_SUN_APOGEE_SID_RATE_DEG_PER_DAY * dt
        + apogee_libration
    )
    sol_apogee_trop = norm360(sol_apogee_sid + true_prec)

    return CopernicanPrecessionState(
        jd_ut=jd_ut,
        mean_precession_deg=mean_prec,
        anomaly_deg=eta,
        double_anomaly_deg=two_eta,
        libration_deg=libration,
        true_precession_deg=true_prec,
        obliquity_deg=obliquity,
        solar_eccentricity=sol_e,
        solar_eccentricity_r60=sol_e_r60,
        solar_max_eq_deg=sol_max_eq,
        solar_apogee_deg=sol_apogee_trop,
    )


def copernican_double_epicycle_moon(
    sun_mean: float,
    mean_lon: float,
    mean_anom: float,
    *,
    r1: float = PRUTENIC_MOON_R1,
    r2: float = PRUTENIC_MOON_R2,
    deferent_r: float = PRUTENIC_MOON_R,
) -> tuple[float, float]:
    """Copernicus *De revolutionibus* IV.8 / Reinhold 1551 double-epicycle lunar longitude.

    Returns ``(true_longitude_deg, equation_of_anomaly_deg)``.
    """
    a = mean_anom * DEG
    d2 = 2.0 * (mean_lon - sun_mean) * DEG
    x = deferent_r + r1 * math.cos(a) - r2 * math.cos(a - d2)
    y = -r1 * math.sin(a) + r2 * math.sin(a - d2)
    eq = math.degrees(math.atan2(y, x))
    return norm360(mean_lon + eq), eq


def _copernican_superior_geometry(
    mean_lon: float,
    sun_mean: float,
    aphelion: float,
    e1_10k: float,
    e2_10k: float,
    r_orb_10k: float,
) -> EpicycleGeometry:
    """Copernicus *De revolutionibus* V.4-16 heliocentric deferent (e1) + double-speed epicyclet (e2)."""
    R = 10000.0
    k_bar = norm360(mean_lon - aphelion)
    kr = k_bar * DEG
    # Heliocentric planet vector relative to mean Sun O_E in aphelion frame:
    xp = e1_10k + R * math.cos(kr) - e2_10k * math.cos(2.0 * kr)
    yp = R * math.sin(kr) - e2_10k * math.sin(2.0 * kr)
    k_true = math.degrees(math.atan2(yp, xp))
    rho_60 = math.hypot(xp, yp) * (60.0 / R)
    # Earth lies opposite the mean Sun => geocentric P - E adds +r_orb along mean Sun direction
    s_rel = norm360(sun_mean - aphelion) * DEG
    gx = xp + r_orb_10k * math.cos(s_rel)
    gy = yp + r_orb_10k * math.sin(s_rel)
    true_angle = math.degrees(math.atan2(gy, gx))
    alpha_true = norm360(norm360(sun_mean - aphelion) - k_true)
    return EpicycleGeometry(
        apogee_deg=norm360(aphelion),
        k_true_deg=norm360(k_true),
        rho=rho_60,
        alpha_true_deg=alpha_true,
        r=r_orb_10k * (60.0 / R),
        true_lon_deg=norm360(aphelion + true_angle),
    )


def _copernican_inferior_geometry(
    body: str,
    sun_mean: float,
    commutation: float,
    aphelion: float,
    params: Mapping[str, float],
) -> EpicycleGeometry:
    """Copernicus *De revolutionibus* V.21-27 heliocentric Venus / Mercury models."""
    R = 10000.0
    s_deg = norm360(sun_mean - aphelion)
    sr = s_deg * DEG
    ar = norm360(s_deg + commutation) * DEG
    e1 = params["e1"]
    e2 = params["e2"]
    if body == "Venus":
        cx = R * math.cos(sr) + e1 + e2 * math.cos(2.0 * sr)
        cy = R * math.sin(sr) - e2 * math.sin(2.0 * sr)
        r_p = params["r_orb"]
    else:  # Mercury: oscillating orbital diameter r(s) = r_mid - dr * cos(2*s)
        cx = R * math.cos(sr) + e1 + e2 * math.cos(2.0 * sr)
        cy = R * math.sin(sr) + e2 * math.sin(2.0 * sr)
        r_p = params["r_mid"] - params["dr"] * math.cos(2.0 * sr)
    k_true = math.degrees(math.atan2(cy, cx))
    rho_60 = math.hypot(cx, cy) * (60.0 / R)
    gx = cx + r_p * math.cos(ar)
    gy = cy + r_p * math.sin(ar)
    true_angle = math.degrees(math.atan2(gy, gx))
    return EpicycleGeometry(
        apogee_deg=norm360(aphelion),
        k_true_deg=norm360(k_true),
        rho=rho_60,
        alpha_true_deg=norm360(s_deg + commutation - k_true),
        r=r_p * (60.0 / R),
        true_lon_deg=norm360(aphelion + true_angle),
    )


def prutenic_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Reinhold (1551) *Prutenicae Tabulae* 7 planets and mean lunar nodes at ``jd_ut`` UT."""
    dt = jd_ut - JD_UT_PRUTENIC_EPOCH
    prec = copernican_precession_and_obliquity(jd_ut)
    p_trop = prec.true_precession_deg

    sun_sid = norm360(PRUTENIC_RADICES["Sun"]["sid_lon0"] + PRUTENIC_RADICES["Sun"]["rate_sid"] * dt)
    sun_mean = norm360(sun_sid + p_trop)
    sun_true = eccentric_sun(sun_mean, prec.solar_apogee_deg, prec.solar_eccentricity_r60)
    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition("Sun", "prutenic", sun_true, 0.0, sun_mean, prec.solar_apogee_deg)
    }

    rm = PRUTENIC_RADICES["Moon"]
    m_elong = norm360(rm["elong0"] + rm["rate_elong"] * dt)
    m_mean = norm360(sun_mean + m_elong)
    m_anom = norm360(rm["anom0"] + rm["rate_anom"] * dt)
    m_arg_north = norm360(rm["arg_lat0"] + rm["rate_arg_lat"] * dt)
    m_true, m_eq = copernican_double_epicycle_moon(sun_mean, m_mean, m_anom)
    m_lat = lunar_latitude_from_elements(m_mean, m_arg_north, m_eq)
    out["Moon"] = HistoricalPosition("Moon", "prutenic", m_true, m_lat.beta_deg, m_mean)

    for b in ("Mars", "Jupiter", "Saturn"):
        r0 = PRUTENIC_RADICES[b]
        p = PRUTENIC_PLANET_PARAMS[b]
        mean_lon = norm360(r0["sid_lon0"] + r0["rate_sid"] * dt + p_trop)
        aphelion = norm360(r0["aphelion_sid0"] + r0["rate_aphelion_sid"] * dt + p_trop)
        g = _copernican_superior_geometry(mean_lon, sun_mean, aphelion, p["e1"], p["e2"], p["r_orb"])
        beta = almagest_latitude_from_geometry(b, g).beta_deg
        out[b] = HistoricalPosition(b, "prutenic", g.true_lon_deg, beta, mean_lon, g.apogee_deg)

    for b in ("Venus", "Mercury"):
        r0 = PRUTENIC_RADICES[b]
        p = PRUTENIC_PLANET_PARAMS[b]
        mean_lon = sun_mean
        commutation = norm360(r0["anom0"] + r0["rate_anom"] * dt)
        aphelion = norm360(r0["aphelion_sid0"] + r0["rate_aphelion_sid"] * dt + p_trop)
        g = _copernican_inferior_geometry(b, sun_mean, commutation, aphelion, p)
        beta = almagest_latitude_from_geometry(b, g).beta_deg
        out[b] = HistoricalPosition(b, "prutenic", g.true_lon_deg, beta, mean_lon, g.apogee_deg)

    out.update(_node_rows("prutenic", m_lat.ascending_node_deg))
    return out


# ---------------------------------------------------------------------------
# Toledan Tables (ca. AD 1080, al-Zarqali, Toledo ~4;01 W; Toomer 1968 / Pedersen 2002)
# ---------------------------------------------------------------------------

# Civil Hijra (1 Muharram AH 1 = Thursday 15 July AD 622) noon Toledo = JDN 1948439.0.
# The Toledan Tables reckon completed Arabic days from astronomical noon preceding 15 July
# (Wednesday 14 July AD 622 noon Toledo = JDN 1948438.0; Toomer 1968 p. 11; Pedersen 2002).
JD_TOLEDAN_HIJRA_NOON: float = 1948439.0
JD_TOLEDAN_HIJRA_ASTRONOMICAL_NOON: float = 1948438.0
JD_UT_TOLEDAN_EPOCH: float = JD_TOLEDAN_HIJRA_NOON - TOLEDO_EAST_LON_DEG / 360.0
JD_UT_TOLEDAN_ASTRONOMICAL_EPOCH: float = JD_TOLEDAN_HIJRA_ASTRONOMICAL_NOON - TOLEDO_EAST_LON_DEG / 360.0

TOLEDAN_OBLIQUITY_DEG: float = sexagesimal(23, 33, 30)  # al-Ma'mun / al-Zarqali obliquity 23;33,30 deg
# Thabit ibn Qurra *De motu octavae sphaerae* (Toomer 1968 Tables 80-81; Pedersen 2002 PA11/PB11):
# Pure access-and-recess trepidation (zero linear term!), max +/-10;45 deg on eps = 23;33,30 deg.
TOLEDAN_TREPIDATION_MAX_DEG: float = sexagesimal(10, 45, 0)       # Exact PB11 maximum = 10;45,00 deg
TOLEDAN_TREPIDATION_EPICYCLE_DEG: float = sexagesimal(4, 18, 43)  # Canonical De motu small-circle radius
TOLEDAN_TREPIDATION_RADIX_HIJRA_DEG: float = sexagesimal(1, 34, 2)  # PA11 Hijra radix = 1;34,02 deg
_TOLEDAN_30AR_DAYS: float = 10631.0  # 30 Arabic lunar years (19 common + 11 leap) = 10,631 days
TOLEDAN_TREPIDATION_RATE_DEG_PER_DAY: float = sexagesimal(2, 34, 58) / _TOLEDAN_30AR_DAYS
TOLEDAN_TREPIDATION_PERIOD_ARABIC_YR: float = 360.0 / (
    TOLEDAN_TREPIDATION_RATE_DEG_PER_DAY * (_TOLEDAN_30AR_DAYS / 30.0)
)
TOLEDAN_TREPIDATION_PERIOD_JULIAN_YR: float = 360.0 / (TOLEDAN_TREPIDATION_RATE_DEG_PER_DAY * 365.25)

# al-Zarqali solar parameters in the Toledan Tables (Toomer 1968 Table 27 & 39; Pedersen CA01, EA01)
TOLEDAN_SUN_APOGEE_SIDEREAL_DEG: float = sexagesimal(77, 50, 0)  # 2s 17;50 sidereal solar & Venus apogee
TOLEDAN_SUN_MAX_EQ_DEG: float = sexagesimal(1, 59, 10)           # al-Battani / al-Zarqali 1;59,10 deg max eq
TOLEDAN_SUN_E: float = sexagesimal(2, 4, 45)                     # e = 2;04,45 in R = 60

#: Daily sidereal mean motions of the Toledan Tables (Toomer 1968 Tables 27-35, pp. 44-45; Pedersen CA01-CA81).
TOLEDAN_DAILY_RATES: dict[str, float] = {
    "Sun": sexagesimal(0, 59, 8, 11, 28) + 27.0 / (60.0 ** 5),
    "Moon_lon": sexagesimal(13, 10, 34, 52, 48) + 47.0 / (60.0 ** 5),
    "Moon_anom": sexagesimal(13, 3, 53, 56, 17) + 52.0 / (60.0 ** 5),
    "Node_retro": sexagesimal(0, 3, 10, 46, 40) + 59.0 / (60.0 ** 5),
    "Saturn": sexagesimal(0, 2, 0, 26, 35) + 17.0 / (60.0 ** 5),
    "Jupiter": sexagesimal(0, 4, 59, 7, 37) + 19.0 / (60.0 ** 5),
    "Mars": sexagesimal(0, 31, 26, 32, 15) + 17.0 / (60.0 ** 5),
    "Venus_anom": sexagesimal(0, 36, 59, 29, 27) + 29.0 / (60.0 ** 5),
    "Mercury_anom": sexagesimal(3, 6, 24, 7, 39) + 31.0 / (60.0 ** 5),
}

#: Toledan Tables fixed sidereal planetary apogees & Ptolemaic/al-Zarqali eccentricities/epicycles (R = 60).
TOLEDAN_PLANET_PARAMS: dict[str, dict[str, float]] = {
    "Saturn": {
        "apogee_sid": sexagesimal(240, 5, 0),
        "rate_sid": TOLEDAN_DAILY_RATES["Saturn"],
        "e": PLANET_PARAMS["Saturn"]["e"],
        "r": PLANET_PARAMS["Saturn"]["r"],
    },
    "Jupiter": {
        "apogee_sid": sexagesimal(164, 30, 0),
        "rate_sid": TOLEDAN_DAILY_RATES["Jupiter"],
        "e": PLANET_PARAMS["Jupiter"]["e"],
        "r": PLANET_PARAMS["Jupiter"]["r"],
    },
    "Mars": {
        "apogee_sid": sexagesimal(121, 50, 0),
        "rate_sid": TOLEDAN_DAILY_RATES["Mars"],
        "e": PLANET_PARAMS["Mars"]["e"],
        "r": PLANET_PARAMS["Mars"]["r"],
    },
    "Venus": {
        "apogee_sid": TOLEDAN_SUN_APOGEE_SIDEREAL_DEG,  # Tied to sidereal solar apogee 77;50
        "rate_anom": TOLEDAN_DAILY_RATES["Venus_anom"],
        "e": TOLEDAN_SUN_E / 2.0,  # Max eq_c 1;59,10 matching Sun (Toomer 1968 p. 65)
        "r": PLANET_PARAMS["Venus"]["r"],
    },
    "Mercury": {
        "apogee_sid": sexagesimal(197, 30, 0),
        "rate_anom": TOLEDAN_DAILY_RATES["Mercury_anom"],
        "e": PLANET_PARAMS["Mercury"]["e"],
        "r": PLANET_PARAMS["Mercury"]["r"],
    },
}

#: Toledan Tables Hijra radices (astronomical Hijra = 14 July AD 622 noon Toledo, JDN 1948438.0; Toomer 1968 pp. 44-45).
TOLEDAN_RADICES: dict[str, dict[str, float]] = {
    "Sun": {
        "sid_lon0": sexagesimal(113, 41, 11),
        "apogee_sid": TOLEDAN_SUN_APOGEE_SIDEREAL_DEG,
    },
    "Moon": {
        "sid_lon0": sexagesimal(120, 8, 30),
        "anom0": sexagesimal(108, 8, 39),
        "node_retro0": sexagesimal(234, 19, 41),  # Sidereal Ascending Node = 360 - 234;19,41 = 125;40,19
    },
    "Saturn": {"sid_lon0": sexagesimal(115, 51, 15)},
    "Jupiter": {"sid_lon0": sexagesimal(331, 27, 54)},
    "Mars": {"sid_lon0": sexagesimal(211, 25, 38)},
    "Venus": {"anom0": sexagesimal(45, 28, 37)},
    "Mercury": {"anom0": sexagesimal(73, 52, 55)},
}

TOLEDAN_PROVENANCE: dict[str, str] = {
    "edition": (
        "Toledan Tables (ca. AD 1080, Ibrahim ibn Yahya al-Zarqali / Toledo school; critical editions "
        "G. J. Toomer, 'A Survey of the Toledan Tables', Osiris 15 [1968], 5-174; F. S. Pedersen, "
        "The Toledan Tables: A Review of the Manuscripts and the Textual Versions, 4 vols. [Copenhagen 2002]; "
        "Contextualized in PAL Munich scholarship: B. van Dalen 2018, D. Juste et al. 2020, Chabas & Goldstein 2012)."
    ),
    "meridian_and_epoch": (
        "Toledo meridian (~4 deg 01 min W of Greenwich, 28;30 from western shore / 4h 10m west of Baghdad). "
        "Civil Hijra 1 Muharram AH 1 = Thursday 15 July AD 622 noon Toledo (JDN 1948439.0); astronomical "
        "radices reckoned from preceding Wednesday 14 July AD 622 noon Toledo (JDN 1948438.0; Toomer 1968 p. 11)."
    ),
    "trepidation": (
        "Thabit ibn Qurra, De motu octavae sphaerae (Neugebauer 1962; Toomer Tables 80-81; Pedersen PA11/PB11): "
        "pure oscillatory access-and-recess with zero linear precession term; radix 1;34,02 deg at Hijra, "
        "increment 2;34,58 deg per 30 Arabic years (10,631 d -> period 4,181.5 Arabic / 4,057 Julian yr), "
        "spherical equation arcsin(sin(10;45 deg) * sin(theta)) bounded strictly within +/-10;45 deg on "
        "obliquity 23;33,30 deg (De motu text small-circle radius 4;18,43 deg; spherical inverse 4;16,31 deg; "
        "crossing 0 deg near AD 605 and reaching +7.2 deg in AD 1080 and +9.0 deg in AD 1252)."
    ),
    "solar_and_planetary": (
        "Sidereal mean motions (CA01-CA81) converted to tropical by adding Thabit's trepidation. "
        "Fixed sidereal apogees: Sun/Venus 77;50, Saturn 240;05, Jupiter 164;30, Mars 121;50, Mercury 197;30. "
        "Solar and Venus equation of center max 1;59,10 deg (e = 2;04,45 for Sun, 1;02,22.5 for Venus, "
        "adopted from al-Battani); lunar and remaining planetary equations Ptolemaic."
    ),
    "latitudes": "Almagest Book XIII planetary latitudes and 5;00 deg lunar inclination applied to Toledan geometry.",
}


@dataclass(frozen=True)
class ToledanTrepidation:
    """Thabit ibn Qurra pure oscillatory access-and-recess trepidation (Toledan Tables PA11/PB11)."""

    jd_ut: float
    argument_deg: float
    trepidation_deg: float
    linear_deg: float = 0.0
    obliquity_deg: float = TOLEDAN_OBLIQUITY_DEG

    @property
    def total_deg(self) -> float:
        return self.trepidation_deg

    def to_dict(self) -> dict[str, Any]:
        return {
            "jd_ut": round(self.jd_ut, 6),
            "argument_deg": round(self.argument_deg, 5),
            "trepidation_deg": round(self.trepidation_deg, 5),
            "linear_deg": round(self.linear_deg, 5),
            "total_deg": round(self.total_deg, 5),
            "obliquity_deg": round(self.obliquity_deg, 5),
        }


def toledan_trepidation_equation(argument_deg: float) -> float:
    """Toledan Table PB11 (*Aequatio diversitatis longitudinis*) ``arcsin(sin(10;45 deg) * sin(theta))``."""
    val = math.sin(TOLEDAN_TREPIDATION_MAX_DEG * DEG) * math.sin(norm360(argument_deg) * DEG)
    val = max(-1.0, min(1.0, val))
    return math.degrees(math.asin(val))


def toledan_trepidation(jd_ut: float) -> ToledanTrepidation:
    """Compute Thabit ibn Qurra's pure *De motu octavae sphaerae* trepidation (no linear term) at ``jd_ut``."""
    dt = jd_ut - JD_UT_TOLEDAN_ASTRONOMICAL_EPOCH
    arg = norm360(TOLEDAN_TREPIDATION_RADIX_HIJRA_DEG + TOLEDAN_TREPIDATION_RATE_DEG_PER_DAY * dt)
    eq = toledan_trepidation_equation(arg)
    return ToledanTrepidation(
        jd_ut=jd_ut,
        argument_deg=arg,
        trepidation_deg=eq,
        linear_deg=0.0,
        obliquity_deg=TOLEDAN_OBLIQUITY_DEG,
    )


def toledan_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Toledan Tables (ca. AD 1080, al-Zarqali) 7 planets with Book XIII latitudes, plus mean lunar nodes."""
    dt = jd_ut - JD_UT_TOLEDAN_ASTRONOMICAL_EPOCH
    trep = toledan_trepidation(jd_ut).trepidation_deg

    sun_sid = norm360(TOLEDAN_RADICES["Sun"]["sid_lon0"] + TOLEDAN_DAILY_RATES["Sun"] * dt)
    sun_mean = norm360(sun_sid + trep)
    sun_apogee = norm360(TOLEDAN_SUN_APOGEE_SIDEREAL_DEG + trep)
    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition(
            "Sun",
            "toledan",
            eccentric_sun(sun_mean, sun_apogee, TOLEDAN_SUN_E),
            0.0,
            sun_mean,
            sun_apogee,
        )
    }

    rm = TOLEDAN_RADICES["Moon"]
    m_sid = norm360(rm["sid_lon0"] + TOLEDAN_DAILY_RATES["Moon_lon"] * dt)
    m_lon = norm360(m_sid + trep)
    m_anom = norm360(rm["anom0"] + TOLEDAN_DAILY_RATES["Moon_anom"] * dt)
    node_retro = norm360(rm["node_retro0"] + TOLEDAN_DAILY_RATES["Node_retro"] * dt)
    asc_node = norm360(360.0 - node_retro + trep)
    true_lon, eq = prosneusis_moon(sun_mean, m_lon, m_anom)
    arg_north = norm360(m_lon - asc_node - 90.0)
    lat = lunar_latitude_from_elements(m_lon, arg_north, eq)
    out["Moon"] = HistoricalPosition("Moon", "toledan", true_lon, lat.beta_deg, m_lon)

    for b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        p = TOLEDAN_PLANET_PARAMS[b]
        r0 = TOLEDAN_RADICES[b]
        apogee = norm360(p["apogee_sid"] + trep)
        if b in ("Mars", "Jupiter", "Saturn"):
            mean_lon = norm360(r0["sid_lon0"] + p["rate_sid"] * dt + trep)
            mean_anom = norm360(sun_mean - mean_lon)
        else:
            mean_lon = sun_mean
            mean_anom = norm360(r0["anom0"] + p["rate_anom"] * dt)
        g = epicycle_geometry(b, mean_lon, mean_anom, apogee, p["e"], p["r"])
        beta = almagest_latitude_from_geometry(b, g).beta_deg
        out[b] = HistoricalPosition(b, "toledan", g.true_lon_deg, beta, mean_lon, g.apogee_deg)

    out.update(_node_rows("toledan", asc_node))
    return out


# ---------------------------------------------------------------------------
# Johannes Kepler (1627) Tabulae Rudolphinae (Uraniborg / Hven 12;41,46 E)
# ---------------------------------------------------------------------------

URANIBORG_EAST_LON_DEG: float = sexagesimal(12, 41, 46)  # Tycho Brahe's Uraniborg (Hven), 12 deg 41' 46" E (0h 50m 47s)
# Verbatim 1627 epoch caption (printed p. 42, PDF p. 190):
# "Ad Meridiem aequabilem diei primi Ianuarii Iuliani, qui annum in margine, post Christum, proxime sequitur, jam finitum."
# - Row Christi (0 completed years AD): 0001-01-01 12:00 Julian Uraniborg = JDN 1721424.0
# - Row 1600 (1600 completed years AD): 1601-01-01 12:00 Julian (= 1601-01-11 Greg) Uraniborg = JDN 2305824.0 (Delta = 584,400 d)
JD_RUDOLPHINE_CHRISTI_LOCAL: float = 1721424.0
JD_RUDOLPHINE_EPOCH_LOCAL: float = 2305824.0
_RUDOLPHINE_DAYS_1600: float = 584400.0  # Exact 1600 * 365.25 Julian days from Christi to 1600
JD_UT_RUDOLPHINE_CHRISTI_EPOCH: float = JD_RUDOLPHINE_CHRISTI_LOCAL - URANIBORG_EAST_LON_DEG / 360.0
JD_UT_RUDOLPHINE_EPOCH: float = JD_RUDOLPHINE_EPOCH_LOCAL - URANIBORG_EAST_LON_DEG / 360.0

RUDOLPHINE_PRECESSION_ARCSEC_PER_YR: float = 51.0          # Printed p. 42: pure linear 51"/Jul yr (1;25 per century)
RUDOLPHINE_OBLIQUITY_DEG: float = sexagesimal(23, 31, 30)  # Tycho / Kepler obliquity 23;31,30 deg
RUDOLPHINE_EARTH_ECCENTRICITY: float = 0.01800             # Printed pp. 44-45: bisected solar ecc (vs modern ~0.01675 -> ~8' signature!)
RUDOLPHINE_MARS_ECCENTRICITY: float = 0.092648             # Printed pp. 62-63: a=152350, ae=14115 -> e = 0.092648
KEPLER_MARS_VICARIOUS_E1: float = 0.11332                  # Astronomia Nova Ch. 16 unbisected Sun-to-deferent eccentricity
KEPLER_MARS_VICARIOUS_E2: float = 0.07232                  # Astronomia Nova Ch. 16 unbisected deferent-to-equant eccentricity
RUDOLPHINE_MOON_VARIATION_DEG: float = sexagesimal(0, 40, 30)   # Tycho Brahe's 40'30" sin(2D) variation
RUDOLPHINE_MOON_ANNUAL_EQ_DEG: float = sexagesimal(0, 11, 0)    # Tycho/Kepler -11'00" sin(M_sun) annual equation


def _dms30(sign: int, deg: int, arcmin: int, arcsec: int) -> float:
    """Zodiacal 30-degree sign notation ``sign*30 + deg + arcmin/60 + arcsec/3600`` (Kepler 1627 tables)."""
    return sign * 30.0 + sexagesimal(deg, arcmin, arcsec)


def _rudolphine_rate_from_radices(radix_christi_deg: float, radix_1600_deg: float, approx_deg_per_day: float) -> float:
    """Exact daily tropical rate bridging Kepler's printed ``Christi`` and ``1600`` radices (584,400 days)."""
    delta = norm360(radix_1600_deg - radix_christi_deg)
    revs = round((approx_deg_per_day * _RUDOLPHINE_DAYS_1600 - delta) / 360.0)
    return (revs * 360.0 + delta) / _RUDOLPHINE_DAYS_1600


def _rudolphine_secular_rate(radix_christi_deg: float, radix_1600_deg: float) -> float:
    """Exact daily secular drift of aphelion or ascending node across 584,400 days (``Christi`` -> ``1600``)."""
    return norm360(radix_1600_deg - radix_christi_deg) / _RUDOLPHINE_DAYS_1600


#: Verbatim 300-DPI Kepler (1627, Ulm) *Tabulae Rudolphinae* heliocentric orbital elements at row ``1600``
#: (1601 Jan 1 mean noon Julian Uraniborg, JDN 2305824.0; pp. 42-77). Mean motions and secular rates
#: bridge the printed ``Christi`` (JDN 1721424.0) and ``1600`` (JDN 2305824.0) rows across 584,400 days.
#: Note: ``varpi0_deg`` is perihelion (= ``(aphelion0_deg + 180) mod 360``).
_SUN_L_CHRISTI = _dms30(9, 8, 49, 57)
_SUN_L_1600 = _dms30(9, 20, 55, 23)
_SUN_AP_CHRISTI = _dms30(2, 8, 20, 44)
_SUN_AP_1600 = _dms30(3, 5, 44, 8)  # Sun apogee Cancer 5;44,08 -> Earth perihelion 95;44,08, Earth aphelion 275;44,08

RUDOLPHINE_ORBITAL_ELEMENTS: dict[str, dict[str, float]] = {
    "Earth": {
        "a": 1.00000,
        "e": RUDOLPHINE_EARTH_ECCENTRICITY,
        "i_deg": 0.0,
        "L0_deg": norm360(_SUN_L_1600 + 180.0),
        "L_christi_deg": norm360(_SUN_L_CHRISTI + 180.0),
        "n_deg_per_day": _rudolphine_rate_from_radices(_SUN_L_CHRISTI, _SUN_L_1600, 0.9856473),
        "aphelion0_deg": norm360(_SUN_AP_1600 + 180.0),
        "varpi0_deg": _SUN_AP_1600,
        "dvarpi_deg_per_day": _rudolphine_secular_rate(_SUN_AP_CHRISTI, _SUN_AP_1600),
        "Omega0_deg": 0.0,
        "dOmega_deg_per_day": 0.0,
    },
    "Saturn": {
        "a": 9.51000,
        "e": 0.05700,
        "i_deg": sexagesimal(2, 32, 0),
        "L0_deg": _dms30(6, 28, 26, 39),
        "L_christi_deg": _dms30(2, 12, 36, 23),
        "n_deg_per_day": _rudolphine_rate_from_radices(_dms30(2, 12, 36, 23), _dms30(6, 28, 26, 39), 0.0334979),
        # 1627 p. 48 prints 8s 24;57,36 (1-deg typesetter typo vs +2;06,07.5/c series 1400..1800 -> true 8s 25;57,36)
        "aphelion0_deg": _dms30(8, 25, 57, 36),
        "varpi0_deg": norm360(_dms30(8, 25, 57, 36) + 180.0),
        "dvarpi_deg_per_day": _rudolphine_secular_rate(_dms30(7, 22, 19, 36), _dms30(8, 25, 57, 36)),
        "Omega0_deg": _dms30(3, 20, 59, 59),
        "dOmega_deg_per_day": _rudolphine_secular_rate(_dms30(2, 19, 14, 33), _dms30(3, 20, 59, 59)),
    },
    "Jupiter": {
        "a": 5.20000,
        "e": 0.04822,
        "i_deg": sexagesimal(1, 19, 20),
        "L0_deg": _dms30(5, 10, 44, 35),
        "L_christi_deg": _dms30(5, 29, 49, 33),
        "n_deg_per_day": _rudolphine_rate_from_radices(_dms30(5, 29, 49, 33), _dms30(5, 10, 44, 35), 0.0831294),
        "aphelion0_deg": _dms30(6, 6, 52, 1),
        "varpi0_deg": norm360(_dms30(6, 6, 52, 1) + 180.0),
        "dvarpi_deg_per_day": _rudolphine_secular_rate(_dms30(5, 15, 53, 50), _dms30(6, 6, 52, 1)),
        "Omega0_deg": _dms30(3, 5, 25, 58),
        "dOmega_deg_per_day": _rudolphine_secular_rate(_dms30(3, 3, 52, 43), _dms30(3, 5, 25, 58)),
    },
    "Mars": {
        "a": 1.52350,
        "e": RUDOLPHINE_MARS_ECCENTRICITY,
        "i_deg": sexagesimal(1, 50, 30),
        "L0_deg": _dms30(10, 7, 14, 47),
        "L_christi_deg": _dms30(1, 10, 32, 10),
        "n_deg_per_day": _rudolphine_rate_from_radices(_dms30(1, 10, 32, 10), _dms30(10, 7, 14, 47), 0.5240711),
        "aphelion0_deg": _dms30(4, 28, 59, 54),
        "varpi0_deg": norm360(_dms30(4, 28, 59, 54) + 180.0),
        "dvarpi_deg_per_day": _rudolphine_secular_rate(_dms30(3, 29, 14, 40), _dms30(4, 28, 59, 54)),
        "Omega0_deg": _dms30(1, 16, 44, 32),
        "dOmega_deg_per_day": _rudolphine_secular_rate(_dms30(0, 29, 4, 40), _dms30(1, 16, 44, 32)),
    },
    "Venus": {
        "a": 0.72414,
        "e": 0.006923,
        "i_deg": sexagesimal(3, 22, 0),
        "L0_deg": _dms30(11, 22, 23, 11),
        "L_christi_deg": _dms30(1, 12, 6, 11),
        "n_deg_per_day": _rudolphine_rate_from_radices(_dms30(1, 12, 6, 11), _dms30(11, 22, 23, 11), 1.6021687),
        "aphelion0_deg": _dms30(10, 1, 14, 22),
        "varpi0_deg": norm360(_dms30(10, 1, 14, 22) + 180.0),
        "dvarpi_deg_per_day": _rudolphine_secular_rate(_dms30(8, 26, 33, 10), _dms30(10, 1, 14, 22)),
        "Omega0_deg": _dms30(2, 13, 0, 45),
        "dOmega_deg_per_day": _rudolphine_secular_rate(_dms30(1, 22, 7, 25), _dms30(2, 13, 0, 45)),
    },
    "Mercury": {
        "a": 0.38806,
        "e": 0.21000,
        "i_deg": sexagesimal(6, 54, 0),
        "L0_deg": _dms30(2, 6, 47, 19),
        "L_christi_deg": _dms30(10, 16, 30, 51),
        "n_deg_per_day": _rudolphine_rate_from_radices(_dms30(10, 16, 30, 51), _dms30(2, 6, 47, 19), 4.0923770),
        "aphelion0_deg": _dms30(8, 12, 49, 48),
        "varpi0_deg": norm360(_dms30(8, 12, 49, 48) + 180.0),
        "dvarpi_deg_per_day": _rudolphine_secular_rate(_dms30(6, 26, 14, 39), _dms30(8, 12, 49, 48)),
        "Omega0_deg": _dms30(1, 12, 25, 22),
        "dOmega_deg_per_day": _rudolphine_secular_rate(_dms30(0, 4, 32, 11), _dms30(1, 12, 25, 22)),
    },
}

_MOON_L_CHRISTI = _dms30(4, 15, 11, 9)
_MOON_L_1600 = _dms30(0, 20, 12, 45)
_MOON_AP_CHRISTI = _dms30(9, 11, 54, 27)
_MOON_AP_1600 = _dms30(7, 19, 42, 45)
_MOON_OM_CHRISTI = _dms30(8, 28, 48, 11)
_MOON_OM_1600 = _dms30(9, 11, 50, 24)
_MOON_N_L = _rudolphine_rate_from_radices(_MOON_L_CHRISTI, _MOON_L_1600, 13.1763965)
_MOON_N_AP = _rudolphine_rate_from_radices(_MOON_AP_CHRISTI, _MOON_AP_1600, 0.1114041)
_MOON_N_OM = -_rudolphine_rate_from_radices(_MOON_OM_1600, _MOON_OM_CHRISTI, 0.0529538)

#: Verbatim 300-DPI Kepler (1627) p. 78 lunar radices & Tycho/Kepler inequalities at row ``1600`` (Uraniborg noon).
RUDOLPHINE_MOON_PARAMS: dict[str, float] = {
    "L0_deg": _MOON_L_1600,
    "n_L_deg_per_day": _MOON_N_L,
    "apogee0_deg": _MOON_AP_1600,
    "n_apogee_deg_per_day": _MOON_N_AP,
    "M0_deg": norm360(_MOON_L_1600 - (_MOON_AP_1600 + 180.0)),  # Mean anomaly from perigee at row 1600
    "n_M_deg_per_day": _MOON_N_L - _MOON_N_AP,
    "Omega0_deg": _MOON_OM_1600,
    "n_Omega_deg_per_day": _MOON_N_OM,
    "e_mean": 0.05490,
    "evection_deg": sexagesimal(1, 16, 26),
    "variation_deg": RUDOLPHINE_MOON_VARIATION_DEG,
    "annual_eq_deg": RUDOLPHINE_MOON_ANNUAL_EQ_DEG,
    "annual_eq_apogee_deg": sexagesimal(0, 22, 0),  # Kepler physical annual equation on lunar apogee (+22' sin M_sun)
    "inc_mean_deg": sexagesimal(5, 8, 45),
    "inc_amp_deg": sexagesimal(0, 8, 45),
    "node_libration_deg": sexagesimal(1, 46, 0),
}

RUDOLPHINE_PROVENANCE: dict[str, str] = {
    "edition": (
        "Johannes Kepler, Tabulae Rudolphinae, quibus astronomicae scientiae, temporum longinquitate "
        "collapsae restauratio continetur (Ulm: Jonas Saur, 1627; 300-DPI verified pp. 34, 42-78, Praecepta pp. 68-69), "
        "grounded in Tycho Brahe's Uraniborg observations and Kepler's Astronomia Nova (Prague / Heidelberg, 1609)."
    ),
    "meridian_and_epoch": (
        "Uraniborg (Island of Hven, HUENNA, lat 55;55 N, 0h 00m reference, modern 12;41,46 E = +0h 50m 47s UT; p. 34). "
        "Mean-noon Julian epoch convention (p. 42): row Christi = 0001-01-01 12:00 Julian (JDN 1721424.0), "
        "row 1600 (1600 completed years AD) = 1601-01-01 12:00 Julian (= 1601-01-11 Greg, JDN 2305824.0, Delta = 584,400 d)."
    ),
    "orbital_physics": (
        "True Keplerian heliocentric elliptical orbits solving M = E - e sin E via Newton-Raphson to "
        "< 1e-13 rad, with curtate-distance reduction (r cos b) to the ecliptic and heliocentric-to-geocentric "
        "vector transformation. Verbatim 1627 parameters: Earth a=1.00000 e=0.01800 (bisected solar ecc vs modern "
        "~0.01675 -> ~8' solar signature in Morin 1661!), Saturn a=9.51000 e=0.05700 i=2;32, Jupiter a=5.20000 "
        "e=0.04822 i=1;19,20, Mars a=1.52350 e=0.092648 i=1;50,30, Venus a=0.72414 e=0.006923 i=3;22, "
        "Mercury a=0.38806 e=0.21000 i=6;54; pure linear precession 51\"/yr (1;25/c, p. 42)."
    ),
    "printed_errata_1627": (
        "Tabulae Rudolphinae (Ulm 1627) p. 48 prints Saturn 1600 aphelion as 8s 24;57,36 (1-deg typesetter typo); "
        "adjacent century rows 1400 (21;45,21), 1500 (23;51,29), 1700 (28;03,44), and 1800 (0;09,51 Cap) advance "
        "uniformly by +2;06,07.5/century, proving the canonical 1600 aphelion is 8s 25;57,36 (265.9600 deg)."
    ),
    "worked_example_1590": (
        "Kepler Praecepta pp. 68-69 (1590-10-03 05:00 Julian Uraniborg, Michael Maestlin's Mars-Venus occultation "
        "at Tuebingen, JDN 2302080.708333 local): reproduces Kepler's printed geocentric longitudes to -2.4\" (Sun "
        "19;21,47 Lib), -8.3\" (Mars 15;31,12 Vir, lat +1;16 N), and -2.5\" (Venus 15;27,14 Vir, lat +1;16 N, r_curt 0.71860)."
    ),
    "lunar_model": (
        "Tycho Brahe (1598 Progymnasmata) and Kepler (1627 Tabulae Rudolphinae p. 78) lunar theory: verbatim 1600 "
        "radices (L=20;12,45, Apogee=229;42,45, Node=281;50,24), elliptical equation of center (e=0.05490), "
        "evection (1;16,26 sin(2D - M)), Tycho's Variation (+40'30\" sin(2D)), Tycho/Kepler Annual Equation "
        "(-11'00\" sin(M_sun) on longitude, +22' on apogee), oscillating inclination (5;00..5;17,30 deg), "
        "and +/-1;46 deg nodal oscillation."
    ),
    "mars_vicarious_proof": (
        "Kepler Astronomia Nova (1609) Ch. 16-58: unbisected circular vicarious hypothesis "
        "(e1 = 0.11332, e2 = 0.07232) fits oppositions to < 1.2' but errs in radial distance by up to 2.3%; "
        "enforcing bisection (e1 = e2 = 0.092648) yields the celebrated ~8' octant discrepancy at M = 45 deg "
        "(-8.04' vs vicarious, -8.80' vs true ellipse) that refuted 1,500 years of circular astronomy."
    ),
}


@dataclass(frozen=True)
class KeplerEquationSolution:
    """Result of solving Kepler's equation ``M = E - e sin E`` via Newton-Raphson."""

    mean_anomaly_deg: float
    eccentricity: float
    eccentric_anomaly_deg: float
    true_anomaly_deg: float
    radius_factor: float
    iterations: int
    residual_rad: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "mean_anomaly_deg": round(self.mean_anomaly_deg, 6),
            "eccentricity": round(self.eccentricity, 7),
            "eccentric_anomaly_deg": round(self.eccentric_anomaly_deg, 6),
            "true_anomaly_deg": round(self.true_anomaly_deg, 6),
            "radius_factor": round(self.radius_factor, 8),
            "iterations": self.iterations,
            "residual_rad": self.residual_rad,
        }


def solve_kepler_equation(
    mean_anomaly_deg: float,
    eccentricity: float,
    *,
    tol: float = 1e-14,
    max_iter: int = 50,
) -> KeplerEquationSolution:
    """Solve Kepler's equation ``M = E - e sin E`` for elliptical orbits (``0 <= e < 1``) to ``< 1e-13 rad``."""
    e = float(eccentricity)
    if not (0.0 <= e < 1.0):
        raise ValueError(f"Elliptical eccentricity must satisfy 0 <= e < 1, got {eccentricity!r}")
    m_deg = norm360(float(mean_anomaly_deg))
    m_rad = m_deg * DEG

    # Second-order Fourier starter (or pi for high eccentricity) guarantees rapid quadratic convergence.
    e_rad = m_rad + e * math.sin(m_rad) + 0.5 * e * e * math.sin(2.0 * m_rad) if e < 0.8 else math.pi
    iterations = 0
    residual = abs(e_rad - e * math.sin(e_rad) - m_rad)
    for it in range(1, max_iter + 1):
        iterations = it
        f_val = e_rad - e * math.sin(e_rad) - m_rad
        f_prime = 1.0 - e * math.cos(e_rad)
        step = f_val / f_prime
        e_rad -= step
        residual = abs(e_rad - e * math.sin(e_rad) - m_rad)
        if residual <= tol and abs(step) <= tol:
            break

    nu_rad = 2.0 * math.atan2(
        math.sqrt(1.0 + e) * math.sin(0.5 * e_rad),
        math.sqrt(1.0 - e) * math.cos(0.5 * e_rad),
    )
    radius_factor = 1.0 - e * math.cos(e_rad)
    return KeplerEquationSolution(
        mean_anomaly_deg=m_deg,
        eccentricity=e,
        eccentric_anomaly_deg=norm360(math.degrees(e_rad)),
        true_anomaly_deg=norm360(math.degrees(nu_rad)),
        radius_factor=radius_factor,
        iterations=iterations,
        residual_rad=residual,
    )


def _circular_equant_from_perihelion(mean_anomaly_deg: float, e1: float, e2: float) -> tuple[float, float]:
    """Heliocentric ``(true_anomaly_deg, radius_factor)`` on a circular equant (deferent ``e1``, equant ``e2``)."""
    m_rad = norm360(mean_anomaly_deg) * DEG
    # Sun at origin; deferent center C at (-e1, 0); equant Q at (-(e1 + e2), 0); radius R = 1.
    # Ray from Q at angle m_rad intersects unit circle centered at C at distance t from Q.
    t = e2 * math.cos(m_rad) + math.sqrt(max(0.0, 1.0 - (e2 * math.sin(m_rad)) ** 2))
    xp = -(e1 + e2) + t * math.cos(m_rad)
    yp = t * math.sin(m_rad)
    return norm360(math.degrees(math.atan2(yp, xp))), math.hypot(xp, yp)


@dataclass(frozen=True)
class KeplerVicariousComparison:
    """Kepler *Astronomia Nova* (1609) Ch. 16-58 Mars circular vicarious-vs-ellipse comparison."""

    mean_anomaly_deg: float
    e_ellipse: float
    e1_vicarious: float
    e2_vicarious: float
    a_au: float
    eccentric_anomaly_deg: float
    kepler_residual_rad: float
    ellipse_lon_deg: float
    ellipse_radius_au: float
    bisected_circle_lon_deg: float
    bisected_circle_radius_au: float
    vicarious_lon_deg: float
    vicarious_radius_au: float
    bisected_minus_ellipse_arcmin: float
    bisected_minus_vicarious_arcmin: float
    vicarious_minus_ellipse_arcmin: float
    vicarious_radius_error_pct: float
    lunula_circle_minus_ellipse_arcmin: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "mean_anomaly_deg": round(self.mean_anomaly_deg, 5),
            "e_ellipse": round(self.e_ellipse, 6),
            "e1_vicarious": round(self.e1_vicarious, 6),
            "e2_vicarious": round(self.e2_vicarious, 6),
            "a_au": round(self.a_au, 5),
            "eccentric_anomaly_deg": round(self.eccentric_anomaly_deg, 5),
            "kepler_residual_rad": self.kepler_residual_rad,
            "ellipse_lon_deg": round(self.ellipse_lon_deg, 5),
            "ellipse_radius_au": round(self.ellipse_radius_au, 6),
            "bisected_circle_lon_deg": round(self.bisected_circle_lon_deg, 5),
            "bisected_circle_radius_au": round(self.bisected_circle_radius_au, 6),
            "vicarious_lon_deg": round(self.vicarious_lon_deg, 5),
            "vicarious_radius_au": round(self.vicarious_radius_au, 6),
            "bisected_minus_ellipse_arcmin": round(self.bisected_minus_ellipse_arcmin, 4),
            "bisected_minus_vicarious_arcmin": round(self.bisected_minus_vicarious_arcmin, 4),
            "vicarious_minus_ellipse_arcmin": round(self.vicarious_minus_ellipse_arcmin, 4),
            "vicarious_radius_error_pct": round(self.vicarious_radius_error_pct, 4),
            "lunula_circle_minus_ellipse_arcmin": round(self.lunula_circle_minus_ellipse_arcmin, 4),
        }


def kepler_mars_vicarious_vs_ellipse(
    mean_anomaly_deg: float,
    *,
    e_ellipse: float = RUDOLPHINE_MARS_ECCENTRICITY,
    e1_vicarious: float = KEPLER_MARS_VICARIOUS_E1,
    e2_vicarious: float = KEPLER_MARS_VICARIOUS_E2,
    a_au: float = 1.52350,
) -> KeplerVicariousComparison:
    """Reproduce Kepler's *Astronomia Nova* (1609) Ch. 16-58 Mars octant ~8' proof at ``mean_anomaly_deg``.

    Compares three heliocentric Mars models (mean anomaly ``M`` measured from perihelion):
    1. True Keplerian ellipse (``e = 0.09264``, ``M = E - e sin E``, ``r = a(1 - e cos E)``).
    2. Ptolemaic/Tychonic bisected circular equant (``e1 = e2 = e``, required by Tycho's distances):
       diverges by ``-8.80'`` vs the true ellipse and ``-8.04'`` vs the vicarious longitudes at ``M = 45 deg``.
    3. Kepler's Ch. 16 unbisected circular *vicarious hypothesis* (``e1 = 0.11332, e2 = 0.07232``):
       matches opposition longitudes to ``< 1.2'`` everywhere, but errs in radial distance by up to ``2.3%``.
    Also reports the Ch. 43-44 area-law circle-vs-ellipse *lunula* residual (``+7.20'`` at ``M = 45 deg``).
    """
    sol = solve_kepler_equation(mean_anomaly_deg, e_ellipse)
    e_rad = sol.eccentric_anomaly_deg * DEG
    ell_lon = sol.true_anomaly_deg
    ell_r = a_au * sol.radius_factor

    bis_lon, bis_rf = _circular_equant_from_perihelion(sol.mean_anomaly_deg, e_ellipse, e_ellipse)
    vic_lon, vic_rf = _circular_equant_from_perihelion(sol.mean_anomaly_deg, e1_vicarious, e2_vicarious)
    bis_r = a_au * bis_rf
    vic_r = a_au * vic_rf

    # Area-law circle (Ch. 43-44): same eccentric anomaly E, but circular y = sin(E) instead of sqrt(1 - e^2) sin(E)
    lunula_lon = norm360(math.degrees(math.atan2(math.sin(e_rad), math.cos(e_rad) - e_ellipse)))

    return KeplerVicariousComparison(
        mean_anomaly_deg=sol.mean_anomaly_deg,
        e_ellipse=e_ellipse,
        e1_vicarious=e1_vicarious,
        e2_vicarious=e2_vicarious,
        a_au=a_au,
        eccentric_anomaly_deg=sol.eccentric_anomaly_deg,
        kepler_residual_rad=sol.residual_rad,
        ellipse_lon_deg=ell_lon,
        ellipse_radius_au=ell_r,
        bisected_circle_lon_deg=bis_lon,
        bisected_circle_radius_au=bis_r,
        vicarious_lon_deg=vic_lon,
        vicarious_radius_au=vic_r,
        bisected_minus_ellipse_arcmin=signed_diff(bis_lon, ell_lon) * 60.0,
        bisected_minus_vicarious_arcmin=signed_diff(bis_lon, vic_lon) * 60.0,
        vicarious_minus_ellipse_arcmin=signed_diff(vic_lon, ell_lon) * 60.0,
        vicarious_radius_error_pct=((vic_r - ell_r) / ell_r) * 100.0,
        lunula_circle_minus_ellipse_arcmin=signed_diff(lunula_lon, ell_lon) * 60.0,
    )


def _kepler_heliocentric_xyz(
    el: Mapping[str, float],
    dt_days: float,
) -> tuple[float, float, float, float, float, float, float, float]:
    """Compute heliocentric rectangular ecliptic ``(X, Y, Z)`` using Kepler's equation and curtate distance.

    Returns ``(X, Y, Z, helio_lon_deg, helio_lat_deg, r_curtate_au, mean_lon_deg, aphelion_deg)``.
    """
    mean_lon = norm360(el["L0_deg"] + el["n_deg_per_day"] * dt_days)
    varpi = norm360(el["varpi0_deg"] + el["dvarpi_deg_per_day"] * dt_days)
    omega_node = norm360(el["Omega0_deg"] + el["dOmega_deg_per_day"] * dt_days)
    sol = solve_kepler_equation(mean_lon - varpi, el["e"])
    r = el["a"] * sol.radius_factor

    u_rad = (sol.true_anomaly_deg + varpi - omega_node) * DEG
    inc_rad = el["i_deg"] * DEG
    sin_b = max(-1.0, min(1.0, math.sin(u_rad) * math.sin(inc_rad)))
    b_rad = math.asin(sin_b)
    lon_h_rad = omega_node * DEG + math.atan2(math.sin(u_rad) * math.cos(inc_rad), math.cos(u_rad))
    r_curt = r * math.cos(b_rad)  # Kepler's *distantia curtata* (reduced onto the ecliptic plane)
    return (
        r_curt * math.cos(lon_h_rad),
        r_curt * math.sin(lon_h_rad),
        r * math.sin(b_rad),
        norm360(math.degrees(lon_h_rad)),
        math.degrees(b_rad),
        r_curt,
        mean_lon,
        norm360(varpi + 180.0),
    )


@dataclass(frozen=True)
class RudolphineLunarState:
    """Tycho Brahe / Kepler (1627) lunar longitude, latitude, variation, annual equation, and nodes."""

    true_lon_deg: float
    lat_deg: float
    mean_lon_deg: float
    mean_node_deg: float
    true_node_deg: float
    inclination_deg: float
    eq_center_deg: float
    evection_deg: float
    variation_deg: float
    annual_equation_deg: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "true_lon_deg": round(self.true_lon_deg, 5),
            "lat_deg": round(self.lat_deg, 5),
            "mean_lon_deg": round(self.mean_lon_deg, 5),
            "mean_node_deg": round(self.mean_node_deg, 5),
            "true_node_deg": round(self.true_node_deg, 5),
            "inclination_deg": round(self.inclination_deg, 5),
            "eq_center_deg": round(self.eq_center_deg, 5),
            "evection_deg": round(self.evection_deg, 5),
            "variation_deg": round(self.variation_deg, 5),
            "annual_equation_deg": round(self.annual_equation_deg, 5),
        }


def rudolphine_lunar_state(
    sun_ref_deg: float,
    sun_anom_peri_deg: float,
    moon_mean_deg: float,
    moon_anom_peri_deg: float,
    moon_mean_node_deg: float,
) -> RudolphineLunarState:
    """Compute Tycho Brahe / Kepler (1627) lunar longitude and latitude from solar & lunar arguments.

    Includes elliptical equation of center, evection, Tycho's ``40'30" sin(2D)`` variation,
    Tycho/Kepler ``-11'00" sin(M_sun)`` annual equation (with ``+22'`` on lunar apogee),
    oscillating inclination ``5;00..5;17,30``, ``+/-1;46`` nodal oscillation, and ecliptic reduction.
    """
    mp = RUDOLPHINE_MOON_PARAMS
    elong = norm360(moon_mean_deg - sun_ref_deg)
    sin_ms = math.sin(sun_anom_peri_deg * DEG)
    adj_anom = norm360(moon_anom_peri_deg - mp["annual_eq_apogee_deg"] * sin_ms)
    sol = solve_kepler_equation(adj_anom, mp["e_mean"])
    eq_center = signed_diff(sol.true_anomaly_deg, sol.mean_anomaly_deg)
    evection = mp["evection_deg"] * math.sin((2.0 * elong - adj_anom) * DEG)
    variation = mp["variation_deg"] * math.sin(2.0 * elong * DEG)
    annual_eq = -mp["annual_eq_deg"] * sin_ms

    lon_orbit = norm360(moon_mean_deg + eq_center + evection + variation + annual_eq)
    node_arg = 2.0 * (sun_ref_deg - moon_mean_node_deg) * DEG
    true_node = norm360(moon_mean_node_deg + mp["node_libration_deg"] * math.sin(node_arg))
    inc_deg = mp["inc_mean_deg"] + mp["inc_amp_deg"] * math.cos(node_arg)

    u_rad = (lon_orbit - true_node) * DEG
    inc_rad = inc_deg * DEG
    lon_ecl = norm360(true_node + math.degrees(math.atan2(math.sin(u_rad) * math.cos(inc_rad), math.cos(u_rad))))
    lat_ecl = math.degrees(math.asin(max(-1.0, min(1.0, math.sin(u_rad) * math.sin(inc_rad)))))
    return RudolphineLunarState(
        true_lon_deg=lon_ecl,
        lat_deg=lat_ecl,
        mean_lon_deg=norm360(moon_mean_deg),
        mean_node_deg=norm360(moon_mean_node_deg),
        true_node_deg=true_node,
        inclination_deg=inc_deg,
        eq_center_deg=eq_center,
        evection_deg=evection,
        variation_deg=variation,
        annual_equation_deg=annual_eq,
    )


def rudolphine_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Kepler (1627) *Tabulae Rudolphinae* elliptical 7 planets and mean lunar nodes at ``jd_ut`` UT."""
    dt = jd_ut - JD_UT_RUDOLPHINE_EPOCH
    xe, ye, ze, lon_e, _lat_e, _rc_e, earth_mean, earth_aphelion = _kepler_heliocentric_xyz(
        RUDOLPHINE_ORBITAL_ELEMENTS["Earth"], dt
    )
    sun_true = norm360(lon_e + 180.0)
    sun_mean = norm360(earth_mean + 180.0)
    sun_apogee = norm360(earth_aphelion + 180.0)
    sun_anom_peri = norm360(sun_mean - (sun_apogee + 180.0))

    out: dict[str, HistoricalPosition] = {
        "Sun": HistoricalPosition("Sun", "rudolphine", sun_true, 0.0, sun_mean, sun_apogee)
    }

    mp = RUDOLPHINE_MOON_PARAMS
    m_mean = norm360(mp["L0_deg"] + mp["n_L_deg_per_day"] * dt)
    m_anom = norm360(mp["M0_deg"] + mp["n_M_deg_per_day"] * dt)
    m_node = norm360(mp["Omega0_deg"] + mp["n_Omega_deg_per_day"] * dt)
    m_state = rudolphine_lunar_state(sun_true, sun_anom_peri, m_mean, m_anom, m_node)
    out["Moon"] = HistoricalPosition("Moon", "rudolphine", m_state.true_lon_deg, m_state.lat_deg, m_mean)

    for b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        xp, yp, zp, _lh, _bh, _rc, mean_lon, aphelion = _kepler_heliocentric_xyz(
            RUDOLPHINE_ORBITAL_ELEMENTS[b], dt
        )
        gx, gy, gz = xp - xe, yp - ye, zp - ze
        geo_lon = norm360(math.degrees(math.atan2(gy, gx)))
        geo_lat = math.degrees(math.atan2(gz, math.hypot(gx, gy)))
        out[b] = HistoricalPosition(b, "rudolphine", geo_lon, geo_lat, mean_lon, aphelion)

    out.update(_node_rows("rudolphine", m_state.mean_node_deg))
    return out


# ---------------------------------------------------------------------------
# Unified comparison & 8-engine forensic table classifier
# ---------------------------------------------------------------------------

MODELS: dict[str, object] = {
    "almagest": almagest_positions,
    "handy_tables": handy_tables_positions,
    "al_battani": al_battani_positions,
    "toledan": toledan_positions,
    "alfonsine": alfonsine_positions,
    "prutenic": prutenic_positions,
    "rudolphine": rudolphine_positions,
}

ALL_EPHEMERIS_ENGINES: tuple[str, ...] = (
    "almagest",
    "handy_tables",
    "al_battani",
    "toledan",
    "alfonsine",
    "prutenic",
    "rudolphine",
    "swiss",
)

EPHEMERIS_TRADITION_LABELS: dict[str, str] = {
    "almagest": "Ptolemy Almagest (AD 150)",
    "handy_tables": "Ptolemy Handy Tables (Procheiroi Kanones)",
    "al_battani": "al-Battani Zij al-Sabi (Raqqa, ca. AD 880)",
    "toledan": "Toledan Tables (al-Zarqali, ca. AD 1080)",
    "alfonsine": "Parisian Alfonsine Tables (Ratdolt 1483)",
    "prutenic": "Reinhold Prutenic Tables (1551, Copernican)",
    "rudolphine": "Kepler Tabulae Rudolphinae (1627, Elliptical)",
    "swiss": "Swiss Ephemeris (Modern Reference)",
}

_CANONICAL_BODY_ALIASES: dict[str, str] = {
    "Sun": "Sun",
    "Moon": "Moon",
    "Mercury": "Mercury",
    "Venus": "Venus",
    "Mars": "Mars",
    "Jupiter": "Jupiter",
    "Saturn": "Saturn",
    "AscendingNode": "AscendingNode",
    "DescendingNode": "DescendingNode",
    "MeanNode": "AscendingNode",
    "NorthNode": "AscendingNode",
    "Caput Draconis": "AscendingNode",
    "SouthNode": "DescendingNode",
    "Cauda Draconis": "DescendingNode",
}


def swiss_positions(jd_ut: float) -> dict[str, HistoricalPosition]:
    """Modern reference (Swiss Ephemeris, tropical, mean node)."""
    from .ephem import planet_state

    out = {b: HistoricalPosition(b, "swiss", planet_state(jd_ut, b).lon, planet_state(jd_ut, b).lat) for b in BODIES}
    out.update(_node_rows("swiss", planet_state(jd_ut, "MeanNode").lon))
    return out


def compare_historical_ephemerides(
    jd_ut: float,
    include_swiss: bool = True,
    *,
    alfonsine_radix_mode: str = "parisian_1483",
    include_battani: bool = True,
    include_toledan: bool = True,
    include_prutenic: bool = True,
    include_rudolphine: bool = True,
) -> list[dict]:
    """One row per body: Swiss Ephemeris beside Almagest, Handy Tables, al-Battani, Toledan,
    Alfonsine, Prutenic, and Rudolphine longitudes and latitudes, with signed longitude residuals
    ``model - swiss`` (deg)."""
    results: dict[str, dict[str, HistoricalPosition]] = {
        "almagest": almagest_positions(jd_ut),
        "handy_tables": handy_tables_positions(jd_ut),
    }
    if include_battani:
        results["al_battani"] = al_battani_positions(jd_ut)
    if include_toledan:
        results["toledan"] = toledan_positions(jd_ut)
    results["alfonsine"] = alfonsine_positions(jd_ut, radix_mode=alfonsine_radix_mode)
    if include_prutenic:
        results["prutenic"] = prutenic_positions(jd_ut)
    if include_rudolphine:
        results["rudolphine"] = rudolphine_positions(jd_ut)

    ref = swiss_positions(jd_ut) if include_swiss else None
    rows: list[dict] = []
    for b in BODIES + NODE_BODIES:
        row: dict = {"body": b}
        if b in NODE_ALIASES:
            row["alias"] = NODE_ALIASES[b]
        if ref is not None:
            row["swiss_lon_deg"] = round(ref[b].lon_deg, 4)
            row["swiss_lat_deg"] = round(ref[b].lat_deg, 4)
        for k, res in results.items():
            row[f"{k}_lon_deg"] = round(res[b].lon_deg, 4)
            row[f"{k}_lat_deg"] = round(res[b].lat_deg, 4)
            if ref is not None:
                row[f"{k}_dlon_deg"] = round(signed_diff(res[b].lon_deg, ref[b].lon_deg), 4)
        rows.append(row)
    return rows


@dataclass(frozen=True)
class EphemerisEngineScore:
    """Residual diagnostics for one ephemeris engine against observed chart longitudes."""

    engine: str
    label: str
    rank: int
    n_bodies: int
    rms_deg: float
    median_abs_deg: float
    max_abs_deg: float
    mean_bias_deg: float
    residuals_deg: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "engine": self.engine,
            "label": self.label,
            "rank": self.rank,
            "n_bodies": self.n_bodies,
            "rms_deg": round(self.rms_deg, 5),
            "median_abs_deg": round(self.median_abs_deg, 5),
            "max_abs_deg": round(self.max_abs_deg, 5),
            "mean_bias_deg": round(self.mean_bias_deg, 5),
            "residuals_deg": {k: round(v, 5) for k, v in self.residuals_deg.items()},
        }


@dataclass(frozen=True)
class EphemerisClassificationReport:
    """Eight-engine forensic ephemeris-tradition classification report for a historical chart."""

    jd_ut: float
    bodies_used: tuple[str, ...]
    best_engine: str
    best_rms_deg: float
    runner_up_engine: str
    runner_up_rms_deg: float
    separation_ratio: float
    confidence: str
    rankings: tuple[EphemerisEngineScore, ...]

    @property
    def scores_by_engine(self) -> dict[str, EphemerisEngineScore]:
        return {s.engine: s for s in self.rankings}

    def to_dict(self) -> dict[str, Any]:
        return {
            "jd_ut": round(self.jd_ut, 6),
            "bodies_used": list(self.bodies_used),
            "best_engine": self.best_engine,
            "best_rms_deg": round(self.best_rms_deg, 5),
            "runner_up_engine": self.runner_up_engine,
            "runner_up_rms_deg": round(self.runner_up_rms_deg, 5),
            "separation_ratio": (
                round(self.separation_ratio, 4) if math.isfinite(self.separation_ratio) else None
            ),
            "confidence": self.confidence,
            "rankings": [s.to_dict() for s in self.rankings],
        }


def classify_ephemeris_tradition(
    jd: float,
    observed_longitudes: Mapping[str, float],
    *,
    bodies: Sequence[str] | None = None,
    alfonsine_radix_mode: str = "parisian_1483",
) -> EphemerisClassificationReport:
    """Rank all eight ephemeris traditions against observed historical planetary longitudes at ``jd`` UT.

    Evaluates circular angular residuals ``signed_diff(observed, model)`` across ``almagest``,
    ``handy_tables``, ``al_battani``, ``toledan``, ``alfonsine``, ``prutenic``, ``rudolphine``,
    and ``swiss``. Confidence tiers: ``"decisive"`` when ``rms_2nd / rms_1st >= 1.5``,
    ``"probable"`` when ``>= 1.15``, and ``"ambiguous"`` otherwise.
    """
    canonical_obs: dict[str, float] = {}
    for raw_key, raw_val in observed_longitudes.items():
        canon = _CANONICAL_BODY_ALIASES.get(raw_key)
        if canon is None:
            continue
        fval = float(raw_val)
        if not math.isfinite(fval):
            raise ValueError(f"Non-finite observed longitude for {raw_key!r}: {raw_val!r}")
        canonical_obs[canon] = norm360(fval)

    if bodies is not None:
        selected: list[str] = []
        for raw_b in bodies:
            canon = _CANONICAL_BODY_ALIASES.get(raw_b)
            if canon is None:
                raise ValueError(f"Unknown ephemeris body in bodies={bodies!r}: {raw_b!r}")
            if canon not in canonical_obs:
                raise ValueError(f"Requested body {raw_b!r} not found in observed_longitudes")
            if canon not in selected:
                selected.append(canon)
        body_list = tuple(selected)
    else:
        ordered = [b for b in BODIES + NODE_BODIES if b in canonical_obs]
        body_list = tuple(ordered)

    if not body_list:
        raise ValueError("At least one valid ephemeris body longitude is required for classification.")

    engine_positions: dict[str, dict[str, HistoricalPosition]] = {
        "almagest": almagest_positions(jd),
        "handy_tables": handy_tables_positions(jd),
        "al_battani": al_battani_positions(jd),
        "toledan": toledan_positions(jd),
        "alfonsine": alfonsine_positions(jd, radix_mode=alfonsine_radix_mode),
        "prutenic": prutenic_positions(jd),
        "rudolphine": rudolphine_positions(jd),
        "swiss": swiss_positions(jd),
    }

    raw_scores: list[tuple[tuple[float, float, float, int], str, float, float, float, float, dict[str, float]]] = []
    for idx, eng in enumerate(ALL_EPHEMERIS_ENGINES):
        pos = engine_positions[eng]
        residuals = {b: signed_diff(canonical_obs[b], pos[b].lon_deg) for b in body_list}
        diffs = list(residuals.values())
        abs_diffs = [abs(d) for d in diffs]
        rms = math.sqrt(sum(d * d for d in diffs) / len(diffs))
        med_abs = float(statistics.median(abs_diffs))
        max_abs = max(abs_diffs)
        mean_bias = sum(diffs) / len(diffs)
        raw_scores.append(((rms, med_abs, max_abs, idx), eng, rms, med_abs, max_abs, mean_bias, residuals))

    raw_scores.sort(key=lambda item: item[0])
    rankings = tuple(
        EphemerisEngineScore(
            engine=eng,
            label=EPHEMERIS_TRADITION_LABELS[eng],
            rank=rank,
            n_bodies=len(body_list),
            rms_deg=rms,
            median_abs_deg=med_abs,
            max_abs_deg=max_abs,
            mean_bias_deg=mean_bias,
            residuals_deg=residuals,
        )
        for rank, (_, eng, rms, med_abs, max_abs, mean_bias, residuals) in enumerate(raw_scores, start=1)
    )

    best = rankings[0]
    runner_up = rankings[1]
    if best.rms_deg <= 1e-9:
        ratio = 1.0 if runner_up.rms_deg <= 1e-9 else math.inf
    else:
        ratio = runner_up.rms_deg / best.rms_deg

    if ratio >= 1.5:
        confidence = "decisive"
    elif ratio >= 1.15:
        confidence = "probable"
    else:
        confidence = "ambiguous"

    return EphemerisClassificationReport(
        jd_ut=jd,
        bodies_used=body_list,
        best_engine=best.engine,
        best_rms_deg=best.rms_deg,
        runner_up_engine=runner_up.engine,
        runner_up_rms_deg=runner_up.rms_deg,
        separation_ratio=ratio,
        confidence=confidence,
        rankings=rankings,
    )


__all__ = [
    "ALFONSINE_1483_APOGEES",
    "ALFONSINE_1483_DAILY_RATES",
    "ALFONSINE_1483_EPOCHS",
    "ALFONSINE_1483_PLANET_PARAMS",
    "ALFONSINE_1483_RADICES",
    "ALFONSINE_PROVENANCE",
    "ALF_ACCESS_RADIX_INCARNATION",
    "ALF_ACCESS_RATE",
    "ALF_APOGEES_8TH",
    "ALF_LINEAR_RADIX_INCARNATION",
    "ALF_LINEAR_RATE",
    "ALF_MOON_EPICYCLE",
    "ALF_RADICES",
    "ALF_SUN_E",
    "ALF_SUN_MAX_EQ_DEG",
    "ALF_SUN_RATE",
    "ALF_TREPIDATION_AMPLITUDE",
    "ALL_EPHEMERIS_ENGINES",
    "AlfonsineEraEpoch",
    "AlfonsinePrecession",
    "BATTANI_APOGEE_SHIFT_FROM_PTOLEMY_DEG",
    "BATTANI_DAILY_RATES",
    "BATTANI_OBLIQUITY_DEG",
    "BATTANI_PLANET_PARAMS",
    "BATTANI_PRECESSION_DEG_PER_DAY",
    "BATTANI_PRECESSION_DEG_PER_JULIAN_YEAR",
    "BATTANI_PROVENANCE",
    "BATTANI_RADICES",
    "BATTANI_SUN_APOGEE_880",
    "BATTANI_SUN_E",
    "BATTANI_SUN_MAX_EQ_DEG",
    "BATTANI_SUN_RATE",
    "BATTANI_TROPICAL_YEAR_DAYS",
    "BODIES",
    "CopernicanPrecessionState",
    "EPHEMERIS_TRADITION_LABELS",
    "EphemerisClassificationReport",
    "EphemerisEngineScore",
    "HT_RADICES",
    "HT_SUN_APOGEE",
    "HistoricalPosition",
    "JD_ALFONSO_NOON",
    "JD_BATTANI_EPOCH_NOON",
    "JD_INCARNATION_NOON",
    "JD_PRUTENIC_CHRIST_LOCAL",
    "JD_RUDOLPHINE_CHRISTI_LOCAL",
    "JD_RUDOLPHINE_EPOCH_LOCAL",
    "JD_TOLEDAN_HIJRA_ASTRONOMICAL_NOON",
    "JD_TOLEDAN_HIJRA_NOON",
    "JD_UT_ALFONSO_EPOCH",
    "JD_UT_BATTANI_EPOCH",
    "JD_UT_INCARNATION_EPOCH",
    "JD_UT_PHILIP_EPOCH",
    "JD_UT_PRUTENIC_EPOCH",
    "JD_UT_RUDOLPHINE_CHRISTI_EPOCH",
    "JD_UT_RUDOLPHINE_EPOCH",
    "JD_UT_TOLEDAN_ASTRONOMICAL_EPOCH",
    "JD_UT_TOLEDAN_EPOCH",
    "KEPLER_MARS_VICARIOUS_E1",
    "KEPLER_MARS_VICARIOUS_E2",
    "KOENIGSBERG_EAST_LON_DEG",
    "KeplerEquationSolution",
    "KeplerVicariousComparison",
    "MODELS",
    "NAB_TO_PHILIP_DAYS",
    "NODE_ALIASES",
    "NODE_BODIES",
    "PRUTENIC_ANOMALY_RADIX_CHRIST_DEG",
    "PRUTENIC_ANOMALY_RATE_DEG_PER_DAY",
    "PRUTENIC_EGYPTIAN_YEAR_DAYS",
    "PRUTENIC_LIBRATION_AMP_DEG",
    "PRUTENIC_LIBRATION_PERIOD_EGY_YR",
    "PRUTENIC_MEAN_PREC_PERIOD_EGY_YR",
    "PRUTENIC_MOON_R",
    "PRUTENIC_MOON_R1",
    "PRUTENIC_MOON_R2",
    "PRUTENIC_OBLIQUITY_AMP_DEG",
    "PRUTENIC_OBLIQUITY_MEAN_DEG",
    "PRUTENIC_OBLIQUITY_PERIOD_EGY_YR",
    "PRUTENIC_PLANET_PARAMS",
    "PRUTENIC_PREC_RADIX_CHRIST_DEG",
    "PRUTENIC_PREC_RATE_DEG_PER_DAY",
    "PRUTENIC_PROVENANCE",
    "PRUTENIC_RADICES",
    "PRUTENIC_SIDEREAL_YEAR_DAYS",
    "PRUTENIC_SUN_ANOMALY_RADIX_CHRIST_DEG",
    "PRUTENIC_SUN_ANOMALY_RATE_DEG_PER_DAY",
    "PRUTENIC_SUN_APOGEE_SID_CHRIST_DEG",
    "PRUTENIC_SUN_APOGEE_SID_RATE_DEG_PER_DAY",
    "PRUTENIC_SUN_E_AMP",
    "PRUTENIC_SUN_E_MID",
    "PRUTENIC_SUN_SIDEREAL_RATE",
    "RAQQA_EAST_LON_DEG",
    "RUDOLPHINE_EARTH_ECCENTRICITY",
    "RUDOLPHINE_MARS_ECCENTRICITY",
    "RUDOLPHINE_MOON_ANNUAL_EQ_DEG",
    "RUDOLPHINE_MOON_PARAMS",
    "RUDOLPHINE_MOON_VARIATION_DEG",
    "RUDOLPHINE_OBLIQUITY_DEG",
    "RUDOLPHINE_ORBITAL_ELEMENTS",
    "RUDOLPHINE_PRECESSION_ARCSEC_PER_YR",
    "RUDOLPHINE_PROVENANCE",
    "RudolphineLunarState",
    "TOLEDAN_DAILY_RATES",
    "TOLEDAN_OBLIQUITY_DEG",
    "TOLEDAN_PLANET_PARAMS",
    "TOLEDAN_PROVENANCE",
    "TOLEDAN_RADICES",
    "TOLEDAN_SUN_APOGEE_SIDEREAL_DEG",
    "TOLEDAN_SUN_E",
    "TOLEDAN_SUN_MAX_EQ_DEG",
    "TOLEDAN_TREPIDATION_EPICYCLE_DEG",
    "TOLEDAN_TREPIDATION_MAX_DEG",
    "TOLEDAN_TREPIDATION_PERIOD_ARABIC_YR",
    "TOLEDAN_TREPIDATION_PERIOD_JULIAN_YR",
    "TOLEDAN_TREPIDATION_RADIX_HIJRA_DEG",
    "TOLEDAN_TREPIDATION_RATE_DEG_PER_DAY",
    "TOLEDO_EAST_LON_DEG",
    "ToledanTrepidation",
    "URANIBORG_EAST_LON_DEG",
    "al_battani_positions",
    "al_battani_precession",
    "alfonsine_mean_motions",
    "alfonsine_positions",
    "alfonsine_precession",
    "alfonsine_trepidation_equation",
    "almagest_positions",
    "classify_ephemeris_tradition",
    "compare_historical_ephemerides",
    "copernican_double_epicycle_moon",
    "copernican_precession_and_obliquity",
    "eccentric_sun",
    "format_physical_sign",
    "handy_tables_geometry",
    "handy_tables_positions",
    "kepler_mars_vicarious_vs_ellipse",
    "parse_physical_sign",
    "parse_physical_sign_fraction",
    "physical_sign_to_arcsec",
    "prosneusis_moon",
    "prutenic_positions",
    "rudolphine_lunar_state",
    "rudolphine_positions",
    "sexagesimal_tuple_to_fraction",
    "solve_kepler_equation",
    "swiss_positions",
    "toledan_positions",
    "toledan_trepidation",
    "toledan_trepidation_equation",
    "verify_alfonsine_era_consistency",
]
