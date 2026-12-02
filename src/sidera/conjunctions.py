"""Multi-parameter Saturn-Jupiter conjunction, Saturn-Mars, and Persian mundane stack engine.

Implements side-by-side historical and modern conjunction models:
  - Meeus Astronomical Algorithms (2nd ed., Table 31.A, mean equinox of date) secular mean
  - Constant-rate linear tropical mean series (e.g., Dykes Periods & Epochs Appendix A, 1901 epoch)
  - True geocentric/apparent Saturn-Jupiter conjunctions (Swiss Ephemeris)
  - Historical medieval year/conjunction parameters (Abu Ma'shar, Masha'allah, Musa b. Nawbakht)
  - March-before base ingress (Musa/Dykes rule) vs. calendar-year ingress
  - Full 4-tier Persian Mundane Stack (Shift, Sixty, Twenty, Annual Ingress + profections + qisma + fardars)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .core import SIGNS, format_lon, norm360, sign_index, signed_diff
from .ephem import angles_at, format_jd, julday, planet_state, revjul, solar_ingress_jd

TRIPLICITIES: tuple[str, ...] = ("Fire", "Earth", "Air", "Water")

HISTORICAL_YEAR_LENGTHS: dict[str, float] = {
    "tropical": 365.24219,
    "julian": 365.25000,
    "sasanian": 365.2584375,
    "abu_mashar": 365.25900,
    "mashaallah": 365.0 + 93.25 / 360.0,
    "musa_ch7": 131493630.0 / 360000.0,
}

# Classical mundane / greater fardar sequence (sum = 75 years; Venus = 8)
FARDAR_YEARS: tuple[tuple[str, int], ...] = (
    ("Sun", 10),
    ("Venus", 8),
    ("Mercury", 13),
    ("Moon", 9),
    ("Saturn", 11),
    ("Jupiter", 12),
    ("Mars", 7),
    ("NorthNode", 3),
    ("SouthNode", 2),
)


def triplicity_of_sign(sign_idx: int) -> str:
    """Return triplicity name ('Fire', 'Earth', 'Air', 'Water') for sign_idx 0..11."""
    return TRIPLICITIES[sign_idx % 4]


def meeus_mean_js(jd_ut: float) -> tuple[float, float]:
    """Mean heliocentric longitudes of Jupiter and Saturn (mean equinox of date).

    Source: Jean Meeus, *Astronomical Algorithms* (2nd ed., 1998), Table 31.A.
    Includes secular T, T^2, and T^3 terms in Julian centuries from J2000.0 (JD 2451545.0).
    """
    t = (jd_ut - 2451545.0) / 36525.0
    jup = 34.351519 + 3036.3027748 * t + 0.00022330 * (t**2) + 0.000000037 * (t**3)
    sat = 50.077444 + 1223.5110686 * t + 0.00051908 * (t**2) - 0.000000030 * (t**3)
    return norm360(jup), norm360(sat)


@dataclass(frozen=True)
class ConjunctionRow:
    index: int
    kind: str  # "meeus_mean", "linear_1901", "true"
    jd_ut: float
    date_ut: str
    year: int
    month: int
    day: int
    lon_deg: float
    sign: str
    triplicity: str
    is_triplicity_shift: bool
    base_ingress_year_musa: int  # March immediately before conjunction (Musa / Dykes rule)
    base_ingress_year_calendar: int


def _base_ingress_year_before(jd_ut: float, year: int) -> int:
    """Return the year of the Aries ingress immediately preceding jd_ut (Musa Preface 8 / Ch. 7.37)."""
    ing_same = solar_ingress_jd(year, 0.0, zodiac="tropical", calendar="historical")
    return year if jd_ut >= ing_same else year - 1


def meeus_mean_series(start_year: int = -200, end_year: int = 2250) -> list[ConjunctionRow]:
    """Compute all Meeus Table 31.A secular mean Saturn-Jupiter conjunctions in [start_year, end_year]."""
    jd_start = julday(start_year, 1, 1, 0.0, calendar="historical")
    jd_end = julday(end_year, 12, 31, 23.0, calendar="historical")

    def _diff(t: float) -> float:
        j, s = meeus_mean_js(t)
        return signed_diff(j, s)

    rows: list[ConjunctionRow] = []
    step = 60.0  # mean synodic period ≈ 7253 days; 60d step cleanly brackets every zero crossing
    t = jd_start
    prev = _diff(t)
    prev_trip: Optional[str] = None
    idx = 0
    while t < jd_end:
        t2 = t + step
        cur = _diff(t2)
        if prev <= 0.0 < cur and abs(cur - prev) < 90.0:
            a, b = t, t2
            for _ in range(60):
                m = 0.5 * (a + b)
                if _diff(a) * _diff(m) <= 0.0:
                    b = m
                else:
                    a = m
            jd_c = 0.5 * (a + b)
            lon_c, _ = meeus_mean_js(jd_c)
            y, mo, d, _ = revjul(jd_c, calendar="historical")
            sidx = sign_index(lon_c)
            trip = triplicity_of_sign(sidx)
            is_shift = prev_trip is not None and trip != prev_trip
            prev_trip = trip
            idx += 1
            rows.append(
                ConjunctionRow(
                    index=idx,
                    kind="meeus_mean",
                    jd_ut=jd_c,
                    date_ut=format_jd(jd_c, calendar="historical"),
                    year=y,
                    month=mo,
                    day=d,
                    lon_deg=lon_c,
                    sign=SIGNS[sidx],
                    triplicity=trip,
                    is_triplicity_shift=is_shift,
                    base_ingress_year_musa=_base_ingress_year_before(jd_c, y),
                    base_ingress_year_calendar=y,
                )
            )
        t = t2
        prev = cur
    return rows


def appendixa_linear_series(
    epoch_jd: float = 2415585.836,
    epoch_lon_deg: float = 285.2043109,
    period_days: float = (2531641.053 - 1653973.471) / 121.0,
    arc_deg: float = 242.9754326,
    epoch_row: int = 106,
    total_rows: int = 122,
) -> list[ConjunctionRow]:
    """Reproduce a constant-rate linear tropical mean conjunction series (default: Dykes PE App. A).

    Defaults match Dykes's Periods & Epochs Appendix A (Fig. 86): 122 rows from 185 BC (#1)
    to AD 2219 (#122), anchored at row #106 (20 July 1901, 20:03:50 UT, 15°12′16″ Capricorn).
    """
    rows: list[ConjunctionRow] = []
    prev_trip: Optional[str] = None
    for k in range(1, total_rows + 1):
        delta = k - epoch_row
        jd_c = epoch_jd + delta * period_days
        lon_c = norm360(epoch_lon_deg + delta * arc_deg)
        y, mo, d, _ = revjul(jd_c, calendar="historical")
        sidx = sign_index(lon_c)
        trip = triplicity_of_sign(sidx)
        is_shift = prev_trip is not None and trip != prev_trip
        prev_trip = trip
        rows.append(
            ConjunctionRow(
                index=k,
                kind="linear_1901",
                jd_ut=jd_c,
                date_ut=format_jd(jd_c, calendar="historical"),
                year=y,
                month=mo,
                day=d,
                lon_deg=lon_c,
                sign=SIGNS[sidx],
                triplicity=trip,
                is_triplicity_shift=is_shift,
                base_ingress_year_musa=_base_ingress_year_before(jd_c, y),
                base_ingress_year_calendar=y,
            )
        )
    return rows


@dataclass(frozen=True)
class SeriesComparisonRow:
    row_index: int
    linear_year: int
    linear_lon: float
    linear_sign: str
    meeus_year: int
    meeus_lon: float
    meeus_sign: str
    delta_days: float  # linear - meeus
    delta_deg: float  # linear - meeus
    sign_agrees: bool
    triplicity_shift_disagreement: bool


def compare_mean_series() -> list[SeriesComparisonRow]:
    """Compare all 122 rows of the constant-rate 1901 linear series against Meeus Table 31.A."""
    lin = appendixa_linear_series()
    meeus = meeus_mean_series(start_year=-210, end_year=2250)
    out: list[SeriesComparisonRow] = []
    for lr in lin:
        mr = min(meeus, key=lambda x: abs(x.jd_ut - lr.jd_ut))
        dlon = signed_diff(lr.lon_deg, mr.lon_deg)
        dday = lr.jd_ut - mr.jd_ut
        same = lr.sign == mr.sign
        shift_dis = lr.triplicity != mr.triplicity
        out.append(
            SeriesComparisonRow(
                row_index=lr.index,
                linear_year=lr.year,
                linear_lon=lr.lon_deg,
                linear_sign=lr.sign,
                meeus_year=mr.year,
                meeus_lon=mr.lon_deg,
                meeus_sign=mr.sign,
                delta_days=dday,
                delta_deg=dlon,
                sign_agrees=same,
                triplicity_shift_disagreement=shift_dis,
            )
        )
    return out


def find_true_conjunctions(
    start_year: int,
    end_year: int,
    zodiac: str = "tropical",
    body_a: str = "Jupiter",
    body_b: str = "Saturn",
) -> list[ConjunctionRow]:
    """Find all exact true geocentric conjunctions of body_a and body_b in [start_year, end_year]."""
    jd_start = julday(start_year, 1, 1, 0.0, calendar="historical")
    jd_end = julday(end_year, 12, 31, 23.0, calendar="historical")

    def _diff(t: float) -> float:
        pa = planet_state(t, body_a, zodiac=zodiac)
        pb = planet_state(t, body_b, zodiac=zodiac)
        return signed_diff(pa.lon, pb.lon)

    step = 2.0 if body_a == "Mars" or body_b == "Mars" else 5.0
    rows: list[ConjunctionRow] = []
    t = jd_start
    prev = _diff(t)
    prev_trip: Optional[str] = None
    idx = 0
    while t < jd_end:
        t2 = t + step
        cur = _diff(t2)
        if prev * cur <= 0.0 and abs(cur - prev) < 90.0:
            a, b = t, t2
            for _ in range(50):
                m = 0.5 * (a + b)
                if _diff(a) * _diff(m) <= 0.0:
                    b = m
                else:
                    a = m
            jd_c = 0.5 * (a + b)
            lon_c = planet_state(jd_c, body_b, zodiac=zodiac).lon
            y, mo, d, _ = revjul(jd_c, calendar="historical")
            sidx = sign_index(lon_c)
            trip = triplicity_of_sign(sidx)
            is_shift = prev_trip is not None and trip != prev_trip
            prev_trip = trip
            idx += 1
            rows.append(
                ConjunctionRow(
                    index=idx,
                    kind="true",
                    jd_ut=jd_c,
                    date_ut=format_jd(jd_c, calendar="historical"),
                    year=y,
                    month=mo,
                    day=d,
                    lon_deg=lon_c,
                    sign=SIGNS[sidx],
                    triplicity=trip,
                    is_triplicity_shift=is_shift,
                    base_ingress_year_musa=_base_ingress_year_before(jd_c, y),
                    base_ingress_year_calendar=y,
                )
            )
        t = t2
        prev = cur
    return rows


@dataclass(frozen=True)
class SaturnMarsCancerHit:
    jd_ut: float
    date_julian: str
    year: int
    tropical_lon: float
    fagan_bradley_lon: float
    sassanian_lon: float
    in_cancer_tropical: bool
    in_cancer_fb: bool
    in_cancer_sassanian: bool


def find_saturn_mars_cancer(start_year: int = 615, end_year: int = 950) -> list[SaturnMarsCancerHit]:
    """Find every true Saturn-Mars conjunction falling in Cancer (tropical, Fagan-Bradley, or Sasanian)."""
    trues = find_true_conjunctions(start_year, end_year, zodiac="tropical", body_a="Mars", body_b="Saturn")
    hits: list[SaturnMarsCancerHit] = []
    for row in trues:
        tl = planet_state(row.jd_ut, "Saturn", zodiac="tropical").lon
        fb = planet_state(row.jd_ut, "Saturn", zodiac="fagan_bradley").lon
        ss = planet_state(row.jd_ut, "Saturn", zodiac="sassanian").lon
        c_t = sign_index(tl) == 3
        c_fb = sign_index(fb) == 3
        c_ss = sign_index(ss) == 3
        if c_t or c_fb or c_ss:
            hits.append(
                SaturnMarsCancerHit(
                    jd_ut=row.jd_ut,
                    date_julian=format_jd(row.jd_ut, calendar="julian"),
                    year=row.year,
                    tropical_lon=tl,
                    fagan_bradley_lon=fb,
                    sassanian_lon=ss,
                    in_cancer_tropical=c_t,
                    in_cancer_fb=c_fb,
                    in_cancer_sassanian=c_ss,
                )
            )
    return hits


@dataclass(frozen=True)
class MundaneLevelSummary:
    level: str  # "Shift", "Sixty", "Twenty", "Annual Ingress"
    conjunction_year: Optional[int]
    base_ingress_year: int
    conjunction_lon_deg: Optional[float]
    conjunction_sign: Optional[str]
    ingress_jd_ut: float
    ingress_date_ut: str
    ingress_asc_deg: float
    ingress_asc_sign: str
    ingress_mc_deg: float
    profected_asc_inclusive: str  # count = Y - Y0 (Musa / Dykes)
    profected_asc_exclusive: str  # count = Y - Y0 - 1 (BRD VIII.2 truncated sign count)
    profected_conj_inclusive: Optional[str]
    qisma_1deg_per_yr_from_asc: str
    mars_sign: str
    jupiter_sign: str
    saturn_sign: str


def persian_mundane_stack(
    target_year: int,
    lat_deg: float,
    lon_deg: float,
    model: str = "meeus_mean",
    zodiac: str = "tropical",
    base_ingress_rule: str = "before",
) -> list[MundaneLevelSummary]:
    """Assemble the complete 4-tier Persian mundane hierarchy for any year and capital.

    Identifies the active Triplicity Shift, governing Sixty (return to the shift's sign),
    active Twenty, and the target year's Aries Ingress; casts each base Aries ingress at
    (lat_deg, lon_deg); and computes simultaneous profections under both conventions
    (Y - Y0 and Y - Y0 - 1) plus 1°/year qisma distributions.
    """
    if model == "meeus_mean":
        series = meeus_mean_series(start_year=max(-500, target_year - 350), end_year=target_year + 30)
    elif model == "linear_1901":
        series = appendixa_linear_series()
    elif model == "true":
        series = find_true_conjunctions(max(-500, target_year - 350), target_year + 30, zodiac=zodiac)
    else:
        raise ValueError(f"Unknown model: {model!r}")

    def _base_yr(r: ConjunctionRow) -> int:
        return r.base_ingress_year_musa if base_ingress_rule == "before" else r.base_ingress_year_calendar

    past = [r for r in series if _base_yr(r) <= target_year]
    if not past:
        raise ValueError(f"No conjunction found prior to year {target_year} under model {model!r}")

    twenty = past[-1]
    shifts = [r for r in past if r.is_triplicity_shift]
    shift = shifts[-1] if shifts else past[0]
    sixties = [r for r in past if r.index >= shift.index and r.sign == shift.sign]
    sixty = sixties[-1] if sixties else shift

    def _summarize(level: str, row: Optional[ConjunctionRow], yr_ing: int) -> MundaneLevelSummary:
        jd_ing = solar_ingress_jd(yr_ing, 0.0, zodiac=zodiac, calendar="historical")
        asc_deg, mc_deg = angles_at(jd_ing, lat_deg, lon_deg, zodiac=zodiac)
        asc_idx = sign_index(asc_deg)
        dt = target_year - yr_ing
        prof_inc = SIGNS[(asc_idx + dt) % 12]
        prof_exc = SIGNS[(asc_idx + max(0, dt - 1)) % 12] if dt > 0 else SIGNS[asc_idx]
        prof_conj = SIGNS[(sign_index(row.lon_deg) + dt) % 12] if row is not None else None
        qisma = format_lon(norm360(asc_deg + dt))
        mars = planet_state(jd_ing, "Mars", zodiac=zodiac)
        jup = planet_state(jd_ing, "Jupiter", zodiac=zodiac)
        sat = planet_state(jd_ing, "Saturn", zodiac=zodiac)
        return MundaneLevelSummary(
            level=level,
            conjunction_year=row.year if row is not None else None,
            base_ingress_year=yr_ing,
            conjunction_lon_deg=row.lon_deg if row is not None else None,
            conjunction_sign=row.sign if row is not None else None,
            ingress_jd_ut=jd_ing,
            ingress_date_ut=format_jd(jd_ing, calendar="historical"),
            ingress_asc_deg=asc_deg,
            ingress_asc_sign=SIGNS[asc_idx],
            ingress_mc_deg=mc_deg,
            profected_asc_inclusive=prof_inc,
            profected_asc_exclusive=prof_exc,
            profected_conj_inclusive=prof_conj,
            qisma_1deg_per_yr_from_asc=qisma,
            mars_sign=SIGNS[sign_index(mars.lon)],
            jupiter_sign=SIGNS[sign_index(jup.lon)],
            saturn_sign=SIGNS[sign_index(sat.lon)],
        )

    return [
        _summarize("Shift", shift, _base_yr(shift)),
        _summarize("Sixty", sixty, _base_yr(sixty)),
        _summarize("Twenty", twenty, _base_yr(twenty)),
        _summarize("Annual Ingress", None, target_year),
    ]
