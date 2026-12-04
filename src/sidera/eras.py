"""Historical astronomical calendars and eras for Greek, Arabic, Persian, and Latin sources.

Pure-Python exact Julian Day conversions for the classical astronomical epochs used across
Ptolemy's Almagest and Handy Tables, Greco-Egyptian papyrus horoscopes, Byzantine Paradosis
tables, and Islamic/Persian zijes:

  - Proleptic Julian & Gregorian calendars (with 1582-10-15 historical switch)
  - Era of Nabonassar (747 BC Feb 26 noon Alexandria = JD 1448638.0; 365-day Egyptian year)
  - Era of Philip Arrhidaeus (324 BC Nov 12 noon Alexandria = JD 1603398.0; 365-day Egyptian year)
  - Era of Diocletian / Martyrs (AD 284 Aug 29; Alexandrian 365.25-day fixed calendar)
  - Era of Yazdijird III (AD 632 Jun 16; 365-day Persian vague year)
  - Alexandrian fixed calendar (Augustus reform, Thoth 1 = Aug 29 / Aug 30 before Julian leap year)
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Epoch JD constants (standard UT Julian Days: integer = 12:00 UT noon, .5 = 00:00 UT midnight)
# Note: Alexandria 30°E mean noon is 10:00 UT (subtract 2/24 = 0.0833333 d from *_NOON for JD_UT).
JD_NABONASSAR_NOON: float = 1448638.0      # 747 BC (-746) Feb 26, 12:00 UT (JDN 1448638; 12:00 Alex = 1448637.9167 UT)
JD_PHILIP_NOON: float = 1603398.0          # 324 BC (-323) Nov 12, 12:00 UT (Nab + 424*365; 12:00 Alex = 1603397.9167 UT)
JD_DIOCLETIAN_MIDNIGHT: float = 1825029.5  # AD 284 Aug 29, 00:00 UT (Julian)
JD_YAZDIJIRD_MIDNIGHT: float = 1952062.5   # AD 632 Jun 16, 00:00 UT (Julian)
JD_GREGORIAN_START: float = 2299160.5      # AD 1582 Oct 15, 00:00 UT

EGYPTIAN_MONTHS: tuple[str, ...] = (
    "Thoth",
    "Phaophi",
    "Athyr",
    "Choiak",
    "Tybi",
    "Mechir",
    "Phamenoth",
    "Pharmouthi",
    "Pachon",
    "Payni",
    "Epiphi",
    "Mesore",
    "Epagomenal",
)

PERSIAN_MONTHS: tuple[str, ...] = (
    "Farwardin",
    "Ardibihisht",
    "Khurdad",
    "Tir",
    "Murdad",
    "Shahrivar",
    "Mihr",
    "Aban",
    "Adhar",
    "Day",
    "Bahman",
    "Isfandarmudh",
    "Epagomenal",
)


def julian_to_jd(year: int, month: int, day: int, hour: float = 0.0) -> float:
    """Pure-Python proleptic Julian calendar date (astronomical year: 1 BC = 0) to JD."""
    y, m = year, month
    if m <= 2:
        y -= 1
        m += 12
    d = day + hour / 24.0
    return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d - 1524.5


def gregorian_to_jd(year: int, month: int, day: int, hour: float = 0.0) -> float:
    """Pure-Python proleptic Gregorian calendar date (astronomical year: 1 BC = 0) to JD."""
    y, m = year, month
    if m <= 2:
        y -= 1
        m += 12
    a = math.floor(y / 100)
    b = 2 - a + math.floor(a / 4)
    d = day + hour / 24.0
    return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d + b - 1524.5


def historical_to_jd(year: int, month: int, day: int, hour: float = 0.0) -> float:
    """Convert historical date (Julian before 1582-10-15, Gregorian from 1582-10-15) to JD."""
    if year == 1582 and month == 10 and 5 <= day <= 14:
        raise ValueError(f"1582-10-{day:02d} does not exist in the historical calendar.")
    if (year, month, day) < (1582, 10, 15):
        return julian_to_jd(year, month, day, hour)
    return gregorian_to_jd(year, month, day, hour)


def jd_to_calendar(jd: float, calendar: str = "historical") -> tuple[int, int, int, float]:
    """Pure-Python JD to (astronomical_year, month, day, hour)."""
    cal = calendar.lower()
    if cal not in ("historical", "julian", "gregorian"):
        raise ValueError(f"Unknown calendar mode: {calendar!r}")
    j = jd + 0.5
    z = math.floor(j)
    f = j - z
    use_greg = (cal == "gregorian") or (cal == "historical" and z >= 2299161)
    if not use_greg:
        a = z
    else:
        alpha = math.floor((z - 1867216.25) / 36524.25)
        a = z + 1 + alpha - math.floor(alpha / 4)
    b = a + 1524
    c = math.floor((b - 122.1) / 365.25)
    d = math.floor(365.25 * c)
    e = math.floor((b - d) / 30.6001)
    day = int(b - d - math.floor(30.6001 * e))
    hour = f * 24.0
    month = e - 1 if e < 14 else e - 13
    year = c - 4716 if month > 2 else c - 4715
    return int(year), int(month), day, hour


@dataclass(frozen=True)
class VagueYearDate:
    era: str
    year: int       # 1-indexed regnal/era year
    month: int      # 1..12 normal months, 13 = 5 epagomenal days
    month_name: str
    day: int        # 1..30 (or 1..5 for epagomenal)
    days_since_epoch: float

    def format(self) -> str:
        return f"{self.era} {self.year}, {self.month_name} {self.day}"


def jd_to_nabonassar(jd: float) -> VagueYearDate:
    """Convert JD (Alexandria mean noon epoch JD 1448638.0) to Era of Nabonassar Egyptian vague date."""
    delta = jd - (JD_NABONASSAR_NOON - 0.5)  # civil day starts at 00:00 (or noon-to-noon: use midnight boundary)
    d_int = math.floor(delta)
    y_idx, rem = divmod(d_int, 365)
    m_idx = min(rem // 30, 12)
    day = (rem - m_idx * 30) + 1
    return VagueYearDate(
        era="Nabonassar",
        year=int(y_idx) + 1,
        month=int(m_idx) + 1,
        month_name=EGYPTIAN_MONTHS[m_idx],
        day=int(day),
        days_since_epoch=jd - JD_NABONASSAR_NOON,
    )


def nabonassar_to_jd(
    year: int,
    month: int,
    day: int,
    hour_from_noon: float = 0.0,
    lon_deg: float = 0.0,
) -> float:
    """Convert 1-indexed Era of Nabonassar Egyptian vague date to JD (noon = 0.0h).

    By default (lon_deg=0.0) returns JD on the Greenwich/civil noon scale (Nabonassar 1,
    Thoth 1, 0h = JD 1448638.0). Pass lon_deg=30.0 for Alexandria mean time converted to JD UT
    (Nabonassar 1, Thoth 1, 0h Alexandria = JD_UT 1448637.91667).
    """
    if not (1 <= month <= 13):
        raise ValueError(f"Month must be 1..13, got {month}")
    max_d = 5 if month == 13 else 30
    if not (1 <= day <= max_d):
        raise ValueError(f"Day must be 1..{max_d} for month {month}, got {day}")
    days = (year - 1) * 365 + (month - 1) * 30 + (day - 1)
    return JD_NABONASSAR_NOON + days + hour_from_noon / 24.0 - lon_deg / 360.0


def jd_to_philip(jd: float) -> VagueYearDate:
    """Convert JD to Era of Philip Arrhidaeus (Handy Tables epoch, 324 BC Nov 12)."""
    delta = jd - (JD_PHILIP_NOON - 0.5)
    d_int = math.floor(delta)
    y_idx, rem = divmod(d_int, 365)
    m_idx = min(rem // 30, 12)
    day = (rem - m_idx * 30) + 1
    return VagueYearDate(
        era="Philip",
        year=int(y_idx) + 1,
        month=int(m_idx) + 1,
        month_name=EGYPTIAN_MONTHS[m_idx],
        day=int(day),
        days_since_epoch=jd - JD_PHILIP_NOON,
    )


def philip_to_jd(
    year: int,
    month: int,
    day: int,
    hour_from_noon: float = 0.0,
    lon_deg: float = 0.0,
) -> float:
    """Convert 1-indexed Era of Philip Arrhidaeus Egyptian vague date to JD (noon = 0.0h)."""
    if not (1 <= month <= 13):
        raise ValueError(f"Month must be 1..13, got {month}")
    max_d = 5 if month == 13 else 30
    if not (1 <= day <= max_d):
        raise ValueError(f"Day must be 1..{max_d} for month {month}, got {day}")
    days = (year - 1) * 365 + (month - 1) * 30 + (day - 1)
    return JD_PHILIP_NOON + days + hour_from_noon / 24.0 - lon_deg / 360.0


def jd_to_yazdijird(jd: float) -> VagueYearDate:
    """Convert JD to Era of Yazdijird III (AD 632 Jun 16, 365-day Persian vague year)."""
    d_int = math.floor(jd - JD_YAZDIJIRD_MIDNIGHT)
    y_idx, rem = divmod(d_int, 365)
    m_idx = min(rem // 30, 12)
    day = (rem - m_idx * 30) + 1
    return VagueYearDate(
        era="Yazdijird",
        year=int(y_idx) + 1,
        month=int(m_idx) + 1,
        month_name=PERSIAN_MONTHS[m_idx],
        day=int(day),
        days_since_epoch=jd - JD_YAZDIJIRD_MIDNIGHT,
    )


def yazdijird_to_jd(year: int, month: int, day: int, hour: float = 0.0) -> float:
    """Convert 1-indexed Era of Yazdijird III Persian vague date to JD (midnight = 0.0h)."""
    if not (1 <= month <= 13):
        raise ValueError(f"Month must be 1..13, got {month}")
    max_d = 5 if month == 13 else 30
    if not (1 <= day <= max_d):
        raise ValueError(f"Day must be 1..{max_d} for month {month}, got {day}")
    days = (year - 1) * 365 + (month - 1) * 30 + (day - 1)
    return JD_YAZDIJIRD_MIDNIGHT + days + hour / 24.0


@dataclass(frozen=True)
class AlexandrianDate:
    diocletian_year: int  # 1 = AD 284/285 (may be <= 0 before AD 284)
    julian_year_start: int
    month: int            # 1..12 normal, 13 = epagomenal (5 or 6 days)
    month_name: str
    day: int

    def format(self) -> str:
        return f"Alexandrian {self.month_name} {self.day} (Diocletian {self.diocletian_year})"


def jd_to_alexandrian(jd: float) -> AlexandrianDate:
    """Convert JD to fixed Alexandrian calendar (Augustus reform / Era of Diocletian).

    In the fixed Alexandrian calendar, Thoth 1 falls on Julian August 29 in ordinary years
    and on Julian August 30 immediately preceding a Julian leap year (year % 4 == 3).
    """
    jy, _, _, _ = jd_to_calendar(jd, calendar="julian")
    # Find Thoth 1 of the Alexandrian year containing jd
    def thoth1_jd(y: int) -> float:
        # Preceding a Julian leap year (y + 1 divisible by 4, i.e., y % 4 == 3) -> Aug 30
        return julian_to_jd(y, 8, 30 if (y % 4 == 3) else 29, 0.0)

    t1 = thoth1_jd(jy)
    if jd < t1:
        jy -= 1
        t1 = thoth1_jd(jy)
    d_off = int(math.floor(jd - t1))
    m_idx = min(d_off // 30, 12)
    day = (d_off - m_idx * 30) + 1
    dioc = jy - 283  # AD 284 Aug 29 = Diocletian Year 1
    return AlexandrianDate(
        diocletian_year=dioc,
        julian_year_start=jy,
        month=m_idx + 1,
        month_name=EGYPTIAN_MONTHS[m_idx],
        day=day,
    )


def alexandrian_to_jd(diocletian_year: int, month: int, day: int, hour: float = 0.0) -> float:
    """Convert fixed Alexandrian / Era of Diocletian date to JD (midnight = 0.0h).

    Diocletian Year 1 begins AD 284 Aug 29; Diocletian years with diocletian_year % 4 == 3
    (equivalently julian_year_start % 4 == 2) carry 6 epagomenal days (ending Aug 29).
    """
    if not (1 <= month <= 13):
        raise ValueError(f"Month must be 1..13, got {month}")
    is_leap = (diocletian_year % 4) == 3
    max_d = (6 if is_leap else 5) if month == 13 else 30
    if not (1 <= day <= max_d):
        raise ValueError(f"Day must be 1..{max_d} for Alexandrian year {diocletian_year} month {month}, got {day}")
    jy = diocletian_year + 283
    thoth1 = julian_to_jd(jy, 8, 30 if (jy % 4 == 3) else 29, 0.0)
    return thoth1 + (month - 1) * 30 + (day - 1) + hour / 24.0


@dataclass(frozen=True)
class ByzantineDate:
    """Byzantine Annus Mundi (1 Sept 5509 BCE) and Incarnation Era (Bardi 2018)."""

    annus_mundi: int        # Year 1 begins 1 Sept 5509 BCE (astronomical -5508)
    julian_year: int
    month: int
    day: int
    indiction: int          # 1..15 Byzantine indiction cycle
    incarnation_year: int   # 25 Dec 5500 BCE era (9 yr 116 d offset per Linkoping kl. f. 10)

    def format(self) -> str:
        return f"Byzantine AM {self.annus_mundi} (Indiction {self.indiction})"


def jd_to_byzantine(jd: float) -> ByzantineDate:
    """Convert JD to Byzantine Annus Mundi (year starts Julian Sept 1; 5509 BCE = AM 1)."""
    jy, jm, jday, _ = jd_to_calendar(jd, calendar="julian")
    # Sept 1..Dec 31 belong to AM = jy + 5509; Jan 1..Aug 31 belong to AM = jy + 5508
    am = (jy + 5509) if jm >= 9 else (jy + 5508)
    indiction = ((am - 1) % 15) + 1
    # Byzantine Incarnation epoch (25 Dec 5500 BCE -> offset 9 yr 116 d from AM 1 Sept 5509 BCE)
    inc_yr = (jy + 5500) if (jm == 12 and jday >= 25) else (jy + 5499)
    return ByzantineDate(
        annus_mundi=am,
        julian_year=jy,
        month=jm,
        day=jday,
        indiction=indiction,
        incarnation_year=inc_yr,
    )


def byzantine_to_jd(annus_mundi: int, month: int, day: int, hour: float = 0.0) -> float:
    """Convert Byzantine Annus Mundi date (Julian month/day) to JD."""
    if not (1 <= month <= 12):
        raise ValueError(f"Month must be 1..12, got {month}")
    jy = (annus_mundi - 5509) if month >= 9 else (annus_mundi - 5508)
    return julian_to_jd(jy, month, day, hour)


def summarize_eras(jd_ut: float) -> dict[str, str]:
    """Return all major ancient and medieval era representations for a Julian Day UT."""
    jy, jm, jday, jh = jd_to_calendar(jd_ut, calendar="julian")
    gy, gm, gday, _ = jd_to_calendar(jd_ut, calendar="gregorian")
    nab = jd_to_nabonassar(jd_ut)
    phi = jd_to_philip(jd_ut)
    alex = jd_to_alexandrian(jd_ut)
    yz = jd_to_yazdijird(jd_ut)
    byz = jd_to_byzantine(jd_ut)
    j_yr = f"{1 - jy} BC" if jy <= 0 else f"AD {jy}"
    g_yr = f"{1 - gy} BC" if gy <= 0 else f"AD {gy}"
    return {
        "jd_ut": f"{jd_ut:.4f}",
        "julian": f"{j_yr}-{jm:02d}-{jday:02d} {jh:05.2f}h",
        "gregorian": f"{g_yr}-{gm:02d}-{gday:02d}",
        "nabonassar": nab.format(),
        "philip": phi.format(),
        "alexandrian": alex.format(),
        "yazdijird": yz.format(),
        "byzantine": byz.format(),
    }
