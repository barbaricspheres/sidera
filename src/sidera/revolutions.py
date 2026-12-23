"""Historical solar revolutions, excess-of-revolution forensics, profections, firdaria, and Valens decennials.

Four clean-room historical time-lord and revolution-forensic engines derived strictly
from primary astronomical/astrological sources and open-access technical scholarship:

1. **Historical *Excess of Revolution* (*Faḍl al-dawr* / *Conversio anni* / Sanskrit
   *Dhruvaka*) Tables, Exact Solar Returns, and Forensic Canon Classifier**
   (:data:`EXCESS_OF_REVOLUTION_CANONS`, :func:`tabulated_revolution_ramc`,
   :func:`exact_solar_return`, :func:`classify_revolution_canon`,
   :func:`classify_revolution_from_angles`):
   - In ancient, Islamic, Byzantine, Latin, and Sanskrit (*Tājika*) astronomy, an annual
     solar revolution (*taḥwīl sinī al-ʿālam* / *revolutio annorum* / *varṣapraveśa*)
     advances the natal meridian ``RAMC`` (equivalently ``OA(ASC)``) by the canon's
     **excess of revolution**:

     .. math::

         \\Delta\\mathrm{RAMC} = 360^\\circ \\times (Y - 365)

     where :math:`Y = 365 + f` is the canon's solar year in mean solar days. In sexagesimal
     fractions of a day (:math:`Y = 365; a, b, c, \\ldots`, directly matching Sanskrit
     *ghaṭīs*, *palas*, *vipalas* where 1 day = 60 *ghaṭīs*), multiplying by :math:`360^\\circ`
     equals :math:`6a^\\circ + (6b)' + (6c)'' + \\cdots`.
   - Encodes all seven canonical historical year models with exact ``Fraction`` arithmetic:
     ``ptolemy_almagest`` (``88°48′00″``), ``julian_quarter`` (``90°00′00″``),
     ``al_battani`` (``86°36′00″``), ``alfonsine_1483`` (``87°18′59.70″``),
     ``prutenic_mean`` (``87°18′56.50″``), ``persian_shah_sindhind`` (``93°02′15″``), and
     ``suryasiddhanta_tajika`` (``93°09′00″``).
   - Quantifies the ~6°/year divergence between tropical (*Battānī*/*Alfonsine*/*Prutenic*)
     and sidereal (*Zīj al-Shāh*/*Sindhind*/*Tājika*) canons (~60° = two whole zodiacal signs
     after 10 years), solves exact Swiss Ephemeris tropical/sidereal solar returns to
     ``< 1e-9°`` (``< 1e-4 s``) with full 12-cusp houses via :mod:`sidera.houses`, and
     classifies manuscript revolution charts strictly from ``0°00′`` residual outward.

2. **Classical Annual, Monthly, and Daily Profections** (:func:`compute_profection`):
   - Exact Hellenistic, Arabic, and Renaissance 12-sign (``30°/yr``) discrete and continuous
     profections: annual (1 sign/yr discrete & ``30°/yr`` continuous), monthly
     (``30.4375 d`` 12-signs/yr Arabic/Renaissance vs. Ptolemy *Tetrabiblos* IV.10
     ``28 d`` / ``28.096 d`` 13-signs/yr variants), and daily (``2.5 d``/sign, Ptolemy
     ``2 1/3 d``/sign, or ``1°/day`` continuous), returning profected sign, whole-sign
     house ``1..12``, and traditional domicile lord (Mars in Scorpio, Saturn in Aquarius).

3. **Persian / Arabic *Firdāriyya*** (:func:`compute_firdaria`):
   - Canonical 75-year planetary time-lord cycle in descending Chaldean order with
     7 equal ``P/7``-year planetary sub-periods and standalone nodal periods (``NorthNode``
     3 yr, ``SouthNode`` 2 yr, no sub-rulers): diurnal sequence plus both manuscript-attested
     nocturnal sequences — ``nocturnal_deferred_nodes`` (Abū Maʿshar / al-Qabīṣī / Alcabitius)
     and ``nocturnal_embedded_nodes`` (Guido Bonatti / late Latin tradition).

4. **Hellenistic Vettius Valens 129-Month *Decennials*** (:func:`compute_valens_decennials`):
   - Canonical Alexandrian minor-years *aphesis* (``Sun 19, Moon 25, Mercury 20, Venus 8,
     Mars 15, Jupiter 12, Saturn 30`` months -> exact sum ``129`` months = 10 years 9 months),
     ordered by natal zodiacal sequence from ``Sun``, ``Moon``, or ``ASC`` across all three
     levels: 129-month general periods, ``m_i``-month sub-periods, and exact proportional
     ``(m_i * m_j) / 129`` sub-sub-periods (Valens *Anthologies* VI.6 & Additamenta 359P) in
     360-day Egyptian (``3,870 d``), 365-day vague Egyptian (``3,923.75 d``), or 365.25-day
     Julian (``3,926.4375 d``) calendars.

Scholarly references:
- Claudius Ptolemy, *Almagest* III.1 (ed. G. J. Toomer, 1984); *Tetrabiblos* IV.10
  (ed. F. E. Robbins, 1940; W. Hübner, Teubner 1998).
- Vettius Valens, *Anthologiae* Books IV & VI.6, Additamenta (ed. D. Pingree, Teubner 1986).
- Brahmagupta, *Brāhmasphuṭasiddhānta* (628 CE); *Sūryasiddhānta*; Nīlakaṇṭha,
  *Tājikanīlakaṇṭhī* (1587); Martin Gansten (2012, 2018).
- Abū Maʿshar al-Balkhī, *Kitāb taḥāwīl sinī al-mawālīd* (*De revolutionibus nativitatum*,
  Books I-IV); al-Qabīṣī (*Alcabitius*), *Libellus Isagogicus* (Venice: Ratdolt, 1485).
- Muḥammad ibn Jābir al-Battānī, *Zīj al-Ṣābiʾ* (ed. C. A. Nallino, Milan 1899-1907).
- Alfonso X of Castile, *Tabulae Astronomicae* (Venice: Erhard Ratdolt, 1483, fol. d5r).
- Erasmus Reinhold, *Prutenicae Tabulae Coelestium Motuum* (Tübingen, 1551).
- Benno van Dalen (2018), *Islamic Astronomical Tables*; David Juste (2026), PAL Munich;
  Alberto Bardi (2018); Stephan Heilen (2015).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Mapping, Sequence

import swisseph as swe

from .bounds import DOMICILE_LORDS, domicile_lord
from .core import (
    SIGNS,
    format_lon,
    mc_from_ramc,
    norm360,
    oblique_ascension,
    parse_lon,
    ramc_from_mc,
    sign_index,
    signed_diff,
)
from .ephem import SEVEN_CLASSICAL, all_planets, format_jd, planet_state
from .houses import HouseCusps, HouseSystem, compute_houses

# ---------------------------------------------------------------------------
# Internal sexagesimal & formatting helpers
# ---------------------------------------------------------------------------


def _sexagesimal_fraction(digits: Sequence[int]) -> Fraction:
    """Convert base-60 tuple ``(whole, m1, m2, ...)`` into an exact ``Fraction``."""
    total = Fraction(0)
    for place, digit in enumerate(digits):
        total += Fraction(int(digit), 60 ** place)
    return total


def _format_sexagesimal_tuple(digits: Sequence[int]) -> str:
    if not digits:
        return "0"
    if len(digits) == 1:
        return str(digits[0])
    frac = ",".join(f"{d:02d}" if idx > 0 else f"{d:02d}" for idx, d in enumerate(digits[1:]))
    return f"{digits[0]};{frac}"


def _format_dms_seconds(deg: float | Fraction, *, precision: int = 2) -> str:
    """Format an angle in degrees as ``DD°MM′SS.ss″``."""
    val = float(deg)
    sign = "−" if val < 0 else ""
    total_sec = round(abs(val) * 3600.0, precision)
    d = int(total_sec // 3600.0)
    rem = total_sec - d * 3600.0
    m = int(rem // 60.0)
    s = rem - m * 60.0
    if round(s, precision) >= 60.0:
        s = 0.0
        m += 1
        if m >= 60:
            m = 0
            d += 1
    sec_fmt = f"{s:0{3 + precision}.{precision}f}" if precision > 0 else f"{int(round(s)):02d}"
    return f"{sign}{d}°{m:02d}′{sec_fmt}″"


def _format_year_hms(year_days: Fraction) -> str:
    """Format a year length ``365 + f`` days as ``365d HHh MMm SS.ss s``."""
    frac_sec = float((year_days - 365) * 86400)
    h = int(frac_sec // 3600.0)
    rem = frac_sec - h * 3600.0
    m = int(rem // 60.0)
    s = rem - m * 60.0
    if round(s, 2) >= 60.0:
        s = 0.0
        m += 1
        if m >= 60:
            m = 0
            h += 1
    return f"365d {h:02d}h {m:02d}m {s:05.2f}s"


def _format_ghatis(year_days: Fraction) -> str:
    """Format the fractional day ``Y - 365`` in Sanskrit sexagesimal *ghaṭīs / palas / vipalas*."""
    rem = (year_days - 365) * 60
    g = int(rem)
    rem = (rem - g) * 60
    p = int(rem)
    rem = (rem - p) * 60
    v = float(rem)
    if abs(v - round(v)) < 1e-6:
        return f"{g:02d}g {p:02d}p {int(round(v)):02d}v"
    return f"{g:02d}g {p:02d}p {v:05.2f}v"


def _fraction_str(val: Fraction) -> str:
    return f"{val.numerator}/{val.denominator}" if val.denominator != 1 else str(val.numerator)


def _parse_angle(value: float | str) -> float:
    if isinstance(value, str):
        return parse_lon(value)
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"Angle must be finite, got {value!r}")
    return norm360(val)


def _canonical_planet_name(name: str) -> str:
    """Normalize classical planet and lunar node labels."""
    low = name.strip().lower().replace(" ", "").replace("_", "").replace("-", "")
    aliases = {
        "sun": "Sun",
        "sol": "Sun",
        "moon": "Moon",
        "luna": "Moon",
        "mercury": "Mercury",
        "mercurius": "Mercury",
        "venus": "Venus",
        "mars": "Mars",
        "jupiter": "Jupiter",
        "iuppiter": "Jupiter",
        "saturn": "Saturn",
        "saturnus": "Saturn",
        "northnode": "NorthNode",
        "caput": "NorthNode",
        "caputdraconis": "NorthNode",
        "rahu": "NorthNode",
        "head": "NorthNode",
        "ascendingnode": "NorthNode",
        "southnode": "SouthNode",
        "cauda": "SouthNode",
        "caudadraconis": "SouthNode",
        "ketu": "SouthNode",
        "tail": "SouthNode",
        "descendingnode": "SouthNode",
        "asc": "ASC",
        "ascendant": "ASC",
        "horoskopos": "ASC",
    }
    if low not in aliases:
        raise ValueError(f"Unrecognized planetary or point name: {name!r}")
    return aliases[low]


# ---------------------------------------------------------------------------
# Pillar 1: Historical Excess of Revolution (Fadl al-dawr / Conversio anni / Dhruvaka)
# ---------------------------------------------------------------------------

IAU_PRECESSION_DEG_PER_YEAR: float = 50.28796195 / 3600.0
"""Modern IAU 2006 general precession in ecliptic longitude (~50.288″/yr = 0.013969°/yr)."""


@dataclass(frozen=True)
class ExcessOfRevolutionCanon:
    """Canonical historical solar year length and exact sexagesimal excess of revolution."""

    key: str
    name: str
    tradition: str  # "tropical" | "julian" | "sidereal"
    year_length_sexagesimal: tuple[int, ...]
    year_length_sexagesimal_str: str
    year_length_exact: Fraction
    year_length_days: float
    year_hms: str
    ghatis_palas_vipalas: str
    excess_exact_deg: Fraction
    excess_deg: float
    excess_dms: str
    weekday_advance_days: int
    source: str
    notes: str

    def to_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "name": self.name,
            "tradition": self.tradition,
            "year_length_sexagesimal": list(self.year_length_sexagesimal),
            "year_length_sexagesimal_str": self.year_length_sexagesimal_str,
            "year_length_exact": _fraction_str(self.year_length_exact),
            "year_length_days": round(self.year_length_days, 10),
            "year_hms": self.year_hms,
            "ghatis_palas_vipalas": self.ghatis_palas_vipalas,
            "excess_exact_deg": _fraction_str(self.excess_exact_deg),
            "excess_deg": round(self.excess_deg, 8),
            "excess_dms": self.excess_dms,
            "weekday_advance_days": self.weekday_advance_days,
            "source": self.source,
            "notes": self.notes,
        }


def _make_canon(
    key: str,
    name: str,
    tradition: str,
    sexag: tuple[int, ...],
    source: str,
    notes: str,
) -> ExcessOfRevolutionCanon:
    y_exact = _sexagesimal_fraction(sexag)
    ex_exact = (y_exact - 365) * 360
    return ExcessOfRevolutionCanon(
        key=key,
        name=name,
        tradition=tradition,
        year_length_sexagesimal=sexag,
        year_length_sexagesimal_str=_format_sexagesimal_tuple(sexag),
        year_length_exact=y_exact,
        year_length_days=float(y_exact),
        year_hms=_format_year_hms(y_exact),
        ghatis_palas_vipalas=_format_ghatis(y_exact),
        excess_exact_deg=ex_exact,
        excess_deg=float(ex_exact),
        excess_dms=_format_dms_seconds(ex_exact, precision=2),
        weekday_advance_days=1,
        source=source,
        notes=notes,
    )


EXCESS_OF_REVOLUTION_CANONS: dict[str, ExcessOfRevolutionCanon] = {
    "ptolemy_almagest": _make_canon(
        key="ptolemy_almagest",
        name="Ptolemy (Almagest III.1)",
        tradition="tropical",
        sexag=(365, 14, 48),
        source="Claudius Ptolemy, Almagest III.1 (365 + 1/4 - 1/300 = 365;14,48 d).",
        notes=(
            "Classical Alexandrian tropical year (365d 5h 55m 12s). Excess of revolution "
            "equals 88°48′00″ exactly (0;14,48 × 360°)."
        ),
    ),
    "julian_quarter": _make_canon(
        key="julian_quarter",
        name="Julian / Babylonian System B & Valens (365 1/4 d)",
        tradition="julian",
        sexag=(365, 15),
        source="Sosigenes Julian year; Vettius Valens & Greco-Roman quarter-day revolution rule.",
        notes=(
            "Exact quarter-day year (365d 6h 00m 00s). Advances RAMC by exactly 90°00′00″ "
            "(one quadrant) per solar revolution, cycling through all 4 quadrants every 4 years."
        ),
    ),
    "al_battani": _make_canon(
        key="al_battani",
        name="al-Battānī (Zīj al-Ṣābiʾ, Raqqa ca. 900)",
        tradition="tropical",
        sexag=(365, 14, 26),
        source="al-Battānī, Zīj al-Ṣābiʾ Cap. XXVII (ed. Nallino, Pars I p. 42: 365d 5h 46m 24s).",
        notes=(
            "Widely adopted tropical revolution canon in Islamic, Byzantine, and early Latin "
            "astrology. Excess of revolution equals 86°36′00″ exactly — over 6.5°/yr less than "
            "sidereal Persian/Tājika canons."
        ),
    ),
    "alfonsine_1483": _make_canon(
        key="alfonsine_1483",
        name="Parisian Alfonsine Tables (Ratdolt, Venice 1483)",
        tradition="tropical",
        sexag=(365, 14, 33, 9, 57),
        source=(
            "Tabulae Astronomicae Alfonsi Regis (Venice: Erhard Ratdolt, 1483, fol. d5r; "
            "360° / 0;59,8,19,37,19,13,56°/d = 365;14,33,9,57 d)."
        ),
        notes=(
            "Dominant late-medieval and Renaissance Latin tropical revolution canon "
            "(365d 5h 49m 15.98s -> excess 87°18′59.70″, commonly rounded to 87°19′)."
        ),
    ),
    "prutenic_mean": _make_canon(
        key="prutenic_mean",
        name="Prutenic Mean Tropical Year (Copernicus 1543 / Reinhold 1551)",
        tradition="tropical",
        sexag=(365, 14, 33, 9, 25),
        source=(
            "Erasmus Reinhold, Prutenicae Tabulae (Tübingen 1551; 360° × 365d / "
            "(359;44,49,10,28,28 + 0;0,50,12,5,8) = 365;14,33,9,25 d)."
        ),
        notes=(
            "Mean tropical year underlying Reinhold's Prutenic tables (365d 5h 49m 15.77s -> "
            "excess 87°18′56.50″), within 3.2″/yr of the Parisian Alfonsine mean value while "
            "Copernicus's instantaneous true tropical year oscillates with equinoctial libration."
        ),
    ),
    "persian_shah_sindhind": _make_canon(
        key="persian_shah_sindhind",
        name="Persian Zīj al-Shāh / al-Khwārizmī Sindhind (Brāhmasphuṭasiddhānta)",
        tradition="sidereal",
        sexag=(365, 15, 30, 22, 30),
        source=(
            "Brahmagupta, Brāhmasphuṭasiddhānta (1,577,916,450 / 4,320,000 = 365;15,30,22,30 d); "
            "Sasanian Zīj al-Shāh & al-Khwārizmī Zīj al-Sindhind."
        ),
        notes=(
            "Canonical Sasanian and early Abbasid sidereal solar year (365d 6h 12m 09s -> "
            "excess 93°02′15″). Exceeds Alfonsine/Battānī tropical canons by 5.7°–6.4° per year."
        ),
    ),
    "suryasiddhanta_tajika": _make_canon(
        key="suryasiddhanta_tajika",
        name="Sūryasiddhānta & Sanskrit Tājika Varṣaphala (Dhruvaka)",
        tradition="sidereal",
        sexag=(365, 15, 31, 30),
        source=(
            "Sūryasiddhānta (1,577,917,828 / 4,320,000 ≈ 365;15,31,31,24 d) & Sanskrit Tājika "
            "dhruvaka manuals (Nīlakaṇṭha, Tājikanīlakaṇṭhī: 1d 15g 31p 30v = 365;15,31,30 d)."
        ),
        notes=(
            "Standard Sanskrit Tājika varṣapraveśa revolution constant (365d 6h 12m 36s = "
            "15 ghaṭīs 31 palas 30 vipalas -> excess 93°09′00″ exactly; full Sūryasiddhānta "
            "Mahāyuga ratio gives 93°09′08.40″). Diverges from tropical canons by ~58°–65° in 10 years."
        ),
    ),
}

CANON_KEYS: tuple[str, ...] = tuple(EXCESS_OF_REVOLUTION_CANONS.keys())


def get_revolution_canon(canon: str) -> ExcessOfRevolutionCanon:
    """Retrieve one of the seven historical excess-of-revolution canons by key."""
    key = canon.strip().lower()
    if key not in EXCESS_OF_REVOLUTION_CANONS:
        raise ValueError(
            f"Unknown excess-of-revolution canon: {canon!r}. "
            f"Expected one of: {', '.join(CANON_KEYS)}"
        )
    return EXCESS_OF_REVOLUTION_CANONS[key]


@dataclass(frozen=True)
class TabulatedRevolutionResult:
    """Result of advancing a natal RAMC via a historical excess-of-revolution table."""

    canon: str
    canon_name: str
    tradition: str
    natal_ramc_deg: float
    years_elapsed: int
    excess_per_year_deg: float
    excess_per_year_dms: str
    total_excess_deg: float
    wrapped_delta_ramc_deg: float
    return_ramc_deg: float
    return_ramc_dms: str
    total_days_elapsed: float
    obliquity_deg: float
    mc_deg: float
    mc_str: str
    lat_deg: float | None = None
    asc_deg: float | None = None
    asc_str: str | None = None
    houses: HouseCusps | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "canon": self.canon,
            "canon_name": self.canon_name,
            "tradition": self.tradition,
            "natal_ramc_deg": round(self.natal_ramc_deg, 6),
            "years_elapsed": self.years_elapsed,
            "excess_per_year_deg": round(self.excess_per_year_deg, 8),
            "excess_per_year_dms": self.excess_per_year_dms,
            "total_excess_deg": round(self.total_excess_deg, 6),
            "wrapped_delta_ramc_deg": round(self.wrapped_delta_ramc_deg, 6),
            "return_ramc_deg": round(self.return_ramc_deg, 6),
            "return_ramc_dms": self.return_ramc_dms,
            "total_days_elapsed": round(self.total_days_elapsed, 6),
            "obliquity_deg": round(self.obliquity_deg, 6),
            "mc_deg": round(self.mc_deg, 6),
            "mc_str": self.mc_str,
            "lat_deg": None if self.lat_deg is None else round(self.lat_deg, 6),
            "asc_deg": None if self.asc_deg is None else round(self.asc_deg, 6),
            "asc_str": self.asc_str,
            "houses": None if self.houses is None else self.houses.to_dict(),
        }


def tabulated_revolution_ramc(
    natal_ramc_deg: float,
    years_elapsed: int,
    canon: str = "alfonsine_1483",
    *,
    lat_deg: float | None = None,
    obliquity_deg: float = 23.5,
    house_system: HouseSystem | str = HouseSystem.REGIOMONTANUS,
) -> TabulatedRevolutionResult:
    """Compute a solar revolution's meridian RAMC (and optional houses) via a historical canon.

    Parameters
    ----------
    natal_ramc_deg:
        Natal Right Ascension of Midheaven in degrees ``[0, 360)``.
    years_elapsed:
        Completed solar years since birth (non-negative integer ``>= 0``).
    canon:
        Key in :data:`EXCESS_OF_REVOLUTION_CANONS` (default ``"alfonsine_1483"``).
    lat_deg:
        Optional geographic latitude in degrees; when supplied, computes ASC and all 12
        house cusps using :func:`sidera.houses.compute_houses`.
    obliquity_deg:
        Obliquity of the ecliptic in degrees (default ``23.5``).
    house_system:
        House system for optional 12-cusp computation (default ``Regiomontanus``).
    """
    if isinstance(years_elapsed, bool) or not isinstance(years_elapsed, int) or years_elapsed < 0:
        raise ValueError(f"years_elapsed must be a non-negative integer, got {years_elapsed!r}")
    if not math.isfinite(natal_ramc_deg):
        raise ValueError(f"natal_ramc_deg must be finite, got {natal_ramc_deg!r}")

    spec = get_revolution_canon(canon)
    ramc0 = norm360(float(natal_ramc_deg))
    total_ex = float(spec.excess_exact_deg * years_elapsed)
    wrapped = norm360(total_ex)
    ret_ramc = norm360(ramc0 + total_ex)
    mc = mc_from_ramc(ret_ramc, obliquity_deg)

    houses_res: HouseCusps | None = None
    asc: float | None = None
    asc_str: str | None = None
    if lat_deg is not None:
        houses_res = compute_houses(
            ret_ramc,
            lat_deg,
            obliquity_deg=obliquity_deg,
            system=house_system,
        )
        asc = houses_res.asc_deg
        asc_str = format_lon(asc)

    return TabulatedRevolutionResult(
        canon=spec.key,
        canon_name=spec.name,
        tradition=spec.tradition,
        natal_ramc_deg=ramc0,
        years_elapsed=years_elapsed,
        excess_per_year_deg=spec.excess_deg,
        excess_per_year_dms=spec.excess_dms,
        total_excess_deg=total_ex,
        wrapped_delta_ramc_deg=wrapped,
        return_ramc_deg=ret_ramc,
        return_ramc_dms=_format_dms_seconds(ret_ramc, precision=2),
        total_days_elapsed=float(spec.year_length_exact * years_elapsed),
        obliquity_deg=float(obliquity_deg),
        mc_deg=mc,
        mc_str=format_lon(mc),
        lat_deg=lat_deg,
        asc_deg=asc,
        asc_str=asc_str,
        houses=houses_res,
    )


@dataclass(frozen=True)
class SolarReturnResult:
    """Exact Swiss Ephemeris solar return chart with root-solved timestamp and houses."""

    jd_natal: float
    date_natal_ut: str
    jd_return: float
    date_return_ut: str
    years_elapsed: int
    elapsed_days: float
    mean_year_days: float
    lat_deg: float
    lon_deg: float
    sidereal_ayanamsa_rate: float
    frame: str
    natal_sun_lon_deg: float
    target_sun_lon_deg: float
    return_sun_lon_deg: float
    sun_residual_deg: float
    obliquity_deg: float
    natal_ramc_deg: float
    return_ramc_deg: float
    delta_ramc_deg: float
    effective_excess_per_year_deg: float
    asc_deg: float
    asc_str: str
    mc_deg: float
    mc_str: str
    houses: HouseCusps
    planets_lon_deg: dict[str, float]

    def to_dict(self) -> dict[str, object]:
        return {
            "jd_natal": round(self.jd_natal, 8),
            "date_natal_ut": self.date_natal_ut,
            "jd_return": round(self.jd_return, 8),
            "date_return_ut": self.date_return_ut,
            "years_elapsed": self.years_elapsed,
            "elapsed_days": round(self.elapsed_days, 8),
            "mean_year_days": round(self.mean_year_days, 8),
            "lat_deg": round(self.lat_deg, 6),
            "lon_deg": round(self.lon_deg, 6),
            "sidereal_ayanamsa_rate": round(self.sidereal_ayanamsa_rate, 8),
            "frame": self.frame,
            "natal_sun_lon_deg": round(self.natal_sun_lon_deg, 8),
            "target_sun_lon_deg": round(self.target_sun_lon_deg, 8),
            "return_sun_lon_deg": round(self.return_sun_lon_deg, 8),
            "sun_residual_deg": self.sun_residual_deg,
            "obliquity_deg": round(self.obliquity_deg, 6),
            "natal_ramc_deg": round(self.natal_ramc_deg, 6),
            "return_ramc_deg": round(self.return_ramc_deg, 6),
            "delta_ramc_deg": round(self.delta_ramc_deg, 6),
            "effective_excess_per_year_deg": round(self.effective_excess_per_year_deg, 6),
            "asc_deg": round(self.asc_deg, 6),
            "asc_str": self.asc_str,
            "mc_deg": round(self.mc_deg, 6),
            "mc_str": self.mc_str,
            "houses": self.houses.to_dict(),
            "planets_lon_deg": {k: round(v, 6) for k, v in self.planets_lon_deg.items()},
        }


def _ramc_and_obliquity_at(jd_ut: float, lat_deg: float, lon_deg: float) -> tuple[float, float]:
    """Return exact apparent ``(RAMC_deg, true_obliquity_deg)`` from Swiss Ephemeris."""
    _, ascmc = swe.houses(jd_ut, lat_deg, lon_deg, b"W")
    ramc = norm360(float(ascmc[2]))
    eps = float(swe.calc_ut(jd_ut, swe.ECL_NUT, 0)[0][0])
    return ramc, eps


def exact_solar_return(
    jd_natal: float,
    years_elapsed: int,
    lat_deg: float,
    lon_deg: float,
    *,
    sidereal_ayanamsa_rate: float = 0.0,
    house_system: HouseSystem | str = HouseSystem.REGIOMONTANUS,
    calendar: str = "historical",
    obliquity_deg: float | None = None,
) -> SolarReturnResult:
    """Solve the exact Swiss Ephemeris solar return instant (< 0.01 s) and compute ASC/MC & houses.

    Parameters
    ----------
    jd_natal:
        Natal Julian Day (UT).
    years_elapsed:
        Completed solar years after birth (non-negative integer ``>= 0``).
    lat_deg:
        Geographic latitude (degrees, North positive).
    lon_deg:
        Geographic longitude (degrees, East positive).
    sidereal_ayanamsa_rate:
        Linear precession/ayanāṃśa drift rate in **degrees per year** (default ``0.0``
        for a pure tropical return; pass e.g. :data:`IAU_PRECESSION_DEG_PER_YEAR` or
        ``1.0 / 66.0`` for a sidereal solar return where the Sun returns to
        ``lambda_natal + sidereal_ayanamsa_rate * years_elapsed`` tropically).
    house_system:
        House system passed to :func:`sidera.houses.compute_houses` (default ``Regiomontanus``).
    calendar:
        Calendar convention for formatted dates (``"historical"``, ``"julian"``, ``"gregorian"``).
    obliquity_deg:
        Optional fixed obliquity override; when ``None``, uses Swiss Ephemeris true obliquity
        at the return instant.
    """
    if isinstance(years_elapsed, bool) or not isinstance(years_elapsed, int) or years_elapsed < 0:
        raise ValueError(f"years_elapsed must be a non-negative integer, got {years_elapsed!r}")
    if not all(math.isfinite(x) for x in (jd_natal, lat_deg, lon_deg, sidereal_ayanamsa_rate)):
        raise ValueError("jd_natal, lat_deg, lon_deg, and sidereal_ayanamsa_rate must be finite.")
    if not (-89.9 <= lat_deg <= 89.9):
        raise ValueError(f"lat_deg must be in [-89.9, 89.9], got {lat_deg}")
    if not (-180.0 <= lon_deg <= 180.0):
        raise ValueError(f"lon_deg must be in [-180.0, 180.0], got {lon_deg}")

    sun_natal = planet_state(jd_natal, "Sun", zodiac="tropical")
    target_lon = norm360(sun_natal.lon + sidereal_ayanamsa_rate * years_elapsed)

    if years_elapsed == 0:
        jd_ret = float(jd_natal)
    else:
        approx_yr = 365.2421897 + sidereal_ayanamsa_rate / 0.98564736
        jd_ret = float(jd_natal) + years_elapsed * approx_yr
        for _ in range(40):
            sun_cur = planet_state(jd_ret, "Sun", zodiac="tropical")
            diff = signed_diff(sun_cur.lon, target_lon)
            if abs(diff) < 1e-10:
                break
            jd_ret -= diff / max(sun_cur.speed, 0.90)

        # Final bracketing bisection safety polish if Newton stalled near floating-point floor
        sun_chk = planet_state(jd_ret, "Sun", zodiac="tropical")
        if abs(signed_diff(sun_chk.lon, target_lon)) > 1e-9:
            lo, hi = jd_ret - 0.05, jd_ret + 0.05
            f_lo = signed_diff(planet_state(lo, "Sun", zodiac="tropical").lon, target_lon)
            for _ in range(60):
                mid = 0.5 * (lo + hi)
                f_mid = signed_diff(planet_state(mid, "Sun", zodiac="tropical").lon, target_lon)
                if abs(f_mid) < 1e-11:
                    jd_ret = mid
                    break
                if (f_lo <= 0.0 and f_mid <= 0.0) or (f_lo > 0.0 and f_mid > 0.0):
                    lo, f_lo = mid, f_mid
                else:
                    hi = mid
                jd_ret = mid

    sun_ret = planet_state(jd_ret, "Sun", zodiac="tropical")
    sun_res = signed_diff(sun_ret.lon, target_lon)

    ramc_natal, _ = _ramc_and_obliquity_at(jd_natal, lat_deg, lon_deg)
    ramc_ret, eps_true = _ramc_and_obliquity_at(jd_ret, lat_deg, lon_deg)
    eps_used = float(obliquity_deg) if obliquity_deg is not None else eps_true
    houses_res = compute_houses(ramc_ret, lat_deg, obliquity_deg=eps_used, system=house_system)

    elapsed = jd_ret - jd_natal
    mean_yr = elapsed / years_elapsed if years_elapsed > 0 else 0.0
    delta_ramc = norm360(ramc_ret - ramc_natal)
    if years_elapsed > 0:
        expected_total = (elapsed - 365.0 * years_elapsed) * 360.0
        turns = round((expected_total - delta_ramc) / 360.0)
        eff_excess = (delta_ramc + 360.0 * turns) / years_elapsed
    else:
        eff_excess = 0.0

    raw_planets = all_planets(jd_ret, zodiac="tropical", include_nodes=True)
    planets_lon = {name: raw_planets[name].lon for name in (*SEVEN_CLASSICAL, "MeanNode")}

    return SolarReturnResult(
        jd_natal=float(jd_natal),
        date_natal_ut=format_jd(jd_natal, calendar=calendar),
        jd_return=jd_ret,
        date_return_ut=format_jd(jd_ret, calendar=calendar),
        years_elapsed=years_elapsed,
        elapsed_days=elapsed,
        mean_year_days=mean_yr,
        lat_deg=float(lat_deg),
        lon_deg=float(lon_deg),
        sidereal_ayanamsa_rate=float(sidereal_ayanamsa_rate),
        frame="tropical" if sidereal_ayanamsa_rate == 0.0 else "sidereal",
        natal_sun_lon_deg=sun_natal.lon,
        target_sun_lon_deg=target_lon,
        return_sun_lon_deg=sun_ret.lon,
        sun_residual_deg=sun_res,
        obliquity_deg=eps_used,
        natal_ramc_deg=ramc_natal,
        return_ramc_deg=ramc_ret,
        delta_ramc_deg=delta_ramc,
        effective_excess_per_year_deg=eff_excess,
        asc_deg=houses_res.asc_deg,
        asc_str=format_lon(houses_res.asc_deg),
        mc_deg=houses_res.mc_deg,
        mc_str=format_lon(houses_res.mc_deg),
        houses=houses_res,
        planets_lon_deg=planets_lon,
    )


@dataclass(frozen=True)
class RevolutionCanonScore:
    """Residual fit of one historical excess-of-revolution canon against an observed return."""

    canon: str
    canon_name: str
    tradition: str
    expected_excess_per_year_deg: float
    predicted_ramc_deg: float
    residual_deg: float  # signed_diff(observed_return_ramc, predicted_ramc)
    abs_residual_deg: float
    residual_per_year_deg: float
    implied_excess_per_year_deg: float

    def to_dict(self) -> dict[str, object]:
        return {
            "canon": self.canon,
            "canon_name": self.canon_name,
            "tradition": self.tradition,
            "expected_excess_per_year_deg": round(self.expected_excess_per_year_deg, 6),
            "predicted_ramc_deg": round(self.predicted_ramc_deg, 6),
            "residual_deg": round(self.residual_deg, 6),
            "abs_residual_deg": round(self.abs_residual_deg, 6),
            "residual_per_year_deg": round(self.residual_per_year_deg, 6),
            "implied_excess_per_year_deg": round(self.implied_excess_per_year_deg, 6),
        }


@dataclass(frozen=True)
class RevolutionClassificationReport:
    """Ranked forensic classification of a revolution chart against historical excess canons."""

    natal_ramc_deg: float
    return_ramc_deg: float
    observed_delta_ramc_deg: float
    years_elapsed: int
    best_canon: str
    best_tradition: str
    best_abs_residual_deg: float
    separation_to_runner_up_deg: float
    separation_to_other_tradition_deg: float
    ambiguous_aliasing: bool
    rankings: tuple[RevolutionCanonScore, ...]
    note: str

    @property
    def best_match(self) -> RevolutionCanonScore:
        return self.rankings[0]

    def to_dict(self) -> dict[str, object]:
        return {
            "natal_ramc_deg": round(self.natal_ramc_deg, 6),
            "return_ramc_deg": round(self.return_ramc_deg, 6),
            "observed_delta_ramc_deg": round(self.observed_delta_ramc_deg, 6),
            "years_elapsed": self.years_elapsed,
            "best_canon": self.best_canon,
            "best_tradition": self.best_tradition,
            "best_abs_residual_deg": round(self.best_abs_residual_deg, 6),
            "separation_to_runner_up_deg": round(self.separation_to_runner_up_deg, 6),
            "separation_to_other_tradition_deg": round(self.separation_to_other_tradition_deg, 6),
            "ambiguous_aliasing": self.ambiguous_aliasing,
            "rankings": [r.to_dict() for r in self.rankings],
            "note": self.note,
        }


def classify_revolution_canon(
    natal_ramc_deg: float,
    return_ramc_deg: float,
    years_elapsed: int,
    *,
    canons: Sequence[str] | None = None,
) -> RevolutionClassificationReport:
    """Forensically rank historical excess-of-revolution canons against a manuscript return.

    Compares the observed meridian shift ``return_ramc_deg - natal_ramc_deg (mod 360°)``
    over ``years_elapsed`` years against every canon in :data:`EXCESS_OF_REVOLUTION_CANONS`
    (strictly ranked from ``0°00′`` absolute circular residual outward, zero statistical
    gatekeeping). Also flags modulo-360° aliasing when tropical and sidereal canons converge
    (around multiples of ~60–62 years).
    """
    if isinstance(years_elapsed, bool) or not isinstance(years_elapsed, int) or years_elapsed <= 0:
        raise ValueError(f"years_elapsed must be a positive integer >= 1, got {years_elapsed!r}")
    if not (math.isfinite(natal_ramc_deg) and math.isfinite(return_ramc_deg)):
        raise ValueError("natal_ramc_deg and return_ramc_deg must be finite.")

    ramc0 = norm360(float(natal_ramc_deg))
    ramc1 = norm360(float(return_ramc_deg))
    obs_delta = norm360(ramc1 - ramc0)

    keys = tuple(canons) if canons is not None else CANON_KEYS
    if not keys:
        raise ValueError("Provide at least one canon key to classify.")

    scores: list[RevolutionCanonScore] = []
    for k in keys:
        spec = get_revolution_canon(k)
        pred = norm360(ramc0 + float(spec.excess_exact_deg * years_elapsed))
        res = signed_diff(ramc1, pred)
        abs_res = abs(res)
        res_per_yr = res / years_elapsed
        implied_ex = spec.excess_deg + res_per_yr
        scores.append(
            RevolutionCanonScore(
                canon=spec.key,
                canon_name=spec.name,
                tradition=spec.tradition,
                expected_excess_per_year_deg=spec.excess_deg,
                predicted_ramc_deg=pred,
                residual_deg=res,
                abs_residual_deg=abs_res,
                residual_per_year_deg=res_per_yr,
                implied_excess_per_year_deg=implied_ex,
            )
        )

    scores.sort(key=lambda r: (r.abs_residual_deg, r.canon))
    best = scores[0]
    runner_sep = (scores[1].abs_residual_deg - best.abs_residual_deg) if len(scores) > 1 else 0.0

    other_trad = [r for r in scores if r.tradition != best.tradition]
    other_sep = (other_trad[0].abs_residual_deg - best.abs_residual_deg) if other_trad else 180.0
    aliasing = bool(other_trad and other_trad[0].abs_residual_deg < 3.0 and best.abs_residual_deg < 3.0)

    if aliasing:
        note = (
            f"Best fit {best.canon} ({best.tradition}, |res|={best.abs_residual_deg:.2f}°), "
            f"but modulo-360° aliasing at N={years_elapsed} yr brings {other_trad[0].canon} "
            f"({other_trad[0].tradition}, |res|={other_trad[0].abs_residual_deg:.2f}°) within 3°."
        )
    else:
        other_msg = (
            f"; nearest other-tradition canon is {other_trad[0].canon} "
            f"({other_trad[0].tradition}) at |res|={other_trad[0].abs_residual_deg:.2f}°"
            if other_trad
            else ""
        )
        note = (
            f"Best fit {best.canon} ({best.tradition}, |res|={best.abs_residual_deg:.3f}°, "
            f"implied {best.implied_excess_per_year_deg:.4f}°/yr){other_msg}."
        )

    return RevolutionClassificationReport(
        natal_ramc_deg=ramc0,
        return_ramc_deg=ramc1,
        observed_delta_ramc_deg=obs_delta,
        years_elapsed=years_elapsed,
        best_canon=best.canon,
        best_tradition=best.tradition,
        best_abs_residual_deg=best.abs_residual_deg,
        separation_to_runner_up_deg=runner_sep,
        separation_to_other_tradition_deg=other_sep,
        ambiguous_aliasing=aliasing,
        rankings=tuple(scores),
        note=note,
    )


def classify_revolution_from_angles(
    *,
    years_elapsed: int,
    natal_mc_deg: float | str | None = None,
    return_mc_deg: float | str | None = None,
    natal_asc_deg: float | str | None = None,
    return_asc_deg: float | str | None = None,
    lat_deg: float | None = None,
    obliquity_deg: float = 23.5,
    canons: Sequence[str] | None = None,
) -> RevolutionClassificationReport:
    """Classify a revolution canon directly from manuscript MC or (ASC, latitude) angles.

    Uses ``RAMC = RA(MC)`` when MC angles are provided, or ``RAMC = OA(ASC) - 90°`` when
    Ascendants and geographic latitude are provided (since ``Delta OA(ASC) == Delta RAMC``).
    """
    if natal_mc_deg is not None and return_mc_deg is not None:
        r0 = ramc_from_mc(_parse_angle(natal_mc_deg), obliquity_deg)
        r1 = ramc_from_mc(_parse_angle(return_mc_deg), obliquity_deg)
    elif natal_asc_deg is not None and return_asc_deg is not None and lat_deg is not None:
        oa0 = oblique_ascension(_parse_angle(natal_asc_deg), lat_deg, obliquity_deg)
        oa1 = oblique_ascension(_parse_angle(return_asc_deg), lat_deg, obliquity_deg)
        r0 = norm360(oa0 - 90.0)
        r1 = norm360(oa1 - 90.0)
    else:
        raise ValueError(
            "Provide either (natal_mc_deg, return_mc_deg) or "
            "(natal_asc_deg, return_asc_deg, lat_deg)."
        )
    return classify_revolution_canon(r0, r1, years_elapsed, canons=canons)


# ---------------------------------------------------------------------------
# Pillar 2: Classical Annual, Monthly & Daily Profections
# ---------------------------------------------------------------------------

PROFECTION_MONTHLY_SCHEMES: dict[str, dict[str, object]] = {
    "30.4375d": {
        "canonical": "30.4375d",
        "signs_per_year": 12,
        "step_days": 365.25 / 12.0,
        "description": "12 signs/yr (30.4375 d/sign; Abū Maʿshar / Alcabitius / Renaissance).",
    },
    "28d": {
        "canonical": "28d",
        "signs_per_year": 13,
        "step_days": 28.0,
        "description": "13 signs/yr (28 d/sign; Ptolemy Tetrabiblos IV.10 / Valens / Paulus).",
    },
    "28.096d": {
        "canonical": "28.096d",
        "signs_per_year": 13,
        "step_days": 365.25 / 13.0,
        "description": "13 equal signs/yr (365.25/13 ≈ 28.09615 d/sign; Abū Maʿshar 13-month exact).",
    },
}

_MONTHLY_ALIASES: dict[str, str] = {
    "30.4375d": "30.4375d",
    "12_per_year": "30.4375d",
    "twelve_per_year": "30.4375d",
    "arabic": "30.4375d",
    "28d": "28d",
    "13_per_year": "28d",
    "thirteen_per_year": "28d",
    "ptolemy": "28d",
    "ptolemy_28d": "28d",
    "28.096d": "28.096d",
    "13_exact": "28.096d",
}

PROFECTION_DAILY_SCHEMES: dict[str, dict[str, object]] = {
    "2.5d": {
        "canonical": "2.5d",
        "step_days": 2.5,
        "mode": "sign_step",
        "description": "1 sign per 2.5 days (12 signs per 30-day month; Abū Maʿshar / medieval).",
    },
    "2.333d": {
        "canonical": "2.333d",
        "step_days": 28.0 / 12.0,
        "mode": "sign_step",
        "description": "1 sign per 2 1/3 days (12 signs per 28-day month; Ptolemy Tetrabiblos IV.10).",
    },
    "1deg_per_day": {
        "canonical": "1deg_per_day",
        "step_days": 1.0,
        "mode": "degree_continuous",
        "description": "1° per day continuous from annual profected degree (Abū Maʿshar small daily profection).",
    },
}

_DAILY_ALIASES: dict[str, str] = {
    "2.5d": "2.5d",
    "sign_2.5d": "2.5d",
    "2.333d": "2.333d",
    "ptolemy": "2.333d",
    "ptolemy_2_1_3d": "2.333d",
    "1deg_per_day": "1deg_per_day",
    "1deg": "1deg_per_day",
    "degree_per_day": "1deg_per_day",
}


@dataclass(frozen=True)
class ProfectionLayer:
    """One level (annual discrete, annual continuous, monthly, or daily) of a profection."""

    level: str
    sign_index: int
    sign: str
    house: int  # 1..12 relative to Ascendant (or profected base point if ASC omitted)
    lord: str   # Traditional domicile ruler (Mars Scorpio, Saturn Aquarius)
    lon_deg: float
    lon_str: str
    step_index: int
    rate_description: str

    def to_dict(self) -> dict[str, object]:
        return {
            "level": self.level,
            "sign_index": self.sign_index,
            "sign": self.sign,
            "house": self.house,
            "lord": self.lord,
            "lon_deg": round(self.lon_deg, 6),
            "lon_str": self.lon_str,
            "step_index": self.step_index,
            "rate_description": self.rate_description,
        }


@dataclass(frozen=True)
class ProfectionResult:
    """Complete Hellenistic / Arabic / Renaissance annual, monthly, and daily profection."""

    natal_lon_deg: float
    natal_sign: str
    natal_lord: str
    asc_deg: float
    asc_sign: str
    age_years: float
    completed_years: int
    days_into_year: float
    year_days: float
    monthly_scheme: str
    daily_scheme: str
    annual: ProfectionLayer
    annual_continuous: ProfectionLayer
    monthly: ProfectionLayer
    daily: ProfectionLayer

    @property
    def sign(self) -> str:
        return self.annual.sign

    @property
    def house(self) -> int:
        return self.annual.house

    @property
    def lord(self) -> str:
        return self.annual.lord

    def to_dict(self) -> dict[str, object]:
        return {
            "natal_lon_deg": round(self.natal_lon_deg, 6),
            "natal_lon_str": format_lon(self.natal_lon_deg),
            "natal_sign": self.natal_sign,
            "natal_lord": self.natal_lord,
            "asc_deg": round(self.asc_deg, 6),
            "asc_sign": self.asc_sign,
            "age_years": round(self.age_years, 8),
            "completed_years": self.completed_years,
            "days_into_year": round(self.days_into_year, 6),
            "year_days": round(self.year_days, 6),
            "monthly_scheme": self.monthly_scheme,
            "daily_scheme": self.daily_scheme,
            "annual": self.annual.to_dict(),
            "annual_continuous": self.annual_continuous.to_dict(),
            "monthly": self.monthly.to_dict(),
            "daily": self.daily.to_dict(),
        }


def compute_profection(
    natal_lon_deg: float | str,
    age_years: float,
    *,
    asc_deg: float | str | None = None,
    year_days: float = 365.25,
    monthly_scheme: str = "30.4375d",
    daily_scheme: str = "2.5d",
) -> ProfectionResult:
    """Compute classical annual (discrete & continuous), monthly, and daily profections.

    Parameters
    ----------
    natal_lon_deg:
        Natal ecliptic longitude (degrees or string such as ``"15°20′ Scorpio"``) of the
        profected point (commonly the Ascendant, Sun, Moon, or Lot of Fortune).
    age_years:
        Elapsed solar years since birth (``>= 0.0``; fractional part drives continuous
        annual, monthly, and daily profections).
    asc_deg:
        Optional natal Ascendant longitude for whole-sign house numbering ``1..12``.
        When omitted, ``natal_lon_deg`` itself is treated as the Ascendant (House 1 at age 0).
    year_days:
        Year length in days used to convert fractional ``age_years`` into elapsed days
        within the profection year (default ``365.25``).
    monthly_scheme:
        Monthly profection rate: ``"30.4375d"`` (12 signs/yr), ``"28d"`` (Ptolemy
        *Tetrabiblos* IV.10, 13 signs/yr), or ``"28.096d"`` (``365.25 / 13`` d/sign).
    daily_scheme:
        Daily profection rate: ``"2.5d"`` (1 sign per 2.5 d), ``"2.333d"`` (Ptolemy
        2 1/3 d per sign), or ``"1deg_per_day"`` (continuous 1°/day from annual degree).
    """
    age = float(age_years)
    if not math.isfinite(age) or age < 0.0:
        raise ValueError(f"age_years must be finite and >= 0, got {age_years!r}")
    if not math.isfinite(year_days) or year_days <= 0.0:
        raise ValueError(f"year_days must be positive, got {year_days!r}")

    m_key = _MONTHLY_ALIASES.get(monthly_scheme.strip().lower())
    if m_key is None:
        raise ValueError(
            f"Unknown monthly_scheme: {monthly_scheme!r}. "
            f"Choices: {', '.join(PROFECTION_MONTHLY_SCHEMES)}"
        )
    d_key = _DAILY_ALIASES.get(daily_scheme.strip().lower())
    if d_key is None:
        raise ValueError(
            f"Unknown daily_scheme: {daily_scheme!r}. "
            f"Choices: {', '.join(PROFECTION_DAILY_SCHEMES)}"
        )

    natal_lon = _parse_angle(natal_lon_deg)
    asc_lon = natal_lon if asc_deg is None else _parse_angle(asc_deg)

    natal_sidx = sign_index(natal_lon)
    deg_in_sign = natal_lon - 30.0 * natal_sidx
    asc_sidx = sign_index(asc_lon)

    completed_years = int(math.floor(age + 1e-12))
    frac_year = max(0.0, age - completed_years)
    days_into_year = frac_year * year_days

    def _house(s_idx: int) -> int:
        return ((s_idx - asc_sidx) % 12) + 1

    # 1. Annual discrete (1 sign / yr)
    ann_sidx = (natal_sidx + completed_years) % 12
    ann_lon = norm360(ann_sidx * 30.0 + deg_in_sign)
    annual_layer = ProfectionLayer(
        level="annual_discrete",
        sign_index=ann_sidx,
        sign=SIGNS[ann_sidx],
        house=_house(ann_sidx),
        lord=DOMICILE_LORDS[ann_sidx],
        lon_deg=ann_lon,
        lon_str=format_lon(ann_lon),
        step_index=completed_years,
        rate_description="1 sign (30°) per completed solar year",
    )

    # 2. Annual continuous (30° / yr)
    cont_lon = norm360(natal_lon + 30.0 * age)
    cont_sidx = sign_index(cont_lon)
    annual_cont_layer = ProfectionLayer(
        level="annual_continuous",
        sign_index=cont_sidx,
        sign=SIGNS[cont_sidx],
        house=_house(cont_sidx),
        lord=domicile_lord(cont_lon),
        lon_deg=cont_lon,
        lon_str=format_lon(cont_lon),
        step_index=completed_years,
        rate_description="30°/yr continuous ecliptic advancement",
    )

    # 3. Monthly profection
    m_spec = PROFECTION_MONTHLY_SCHEMES[m_key]
    m_step_days = float(m_spec["step_days"])
    m_signs_yr = int(m_spec["signs_per_year"])
    month_idx = min(m_signs_yr - 1, int(math.floor((days_into_year + 1e-12) / m_step_days)))
    mon_sidx = (ann_sidx + month_idx) % 12
    mon_lon = norm360(mon_sidx * 30.0 + deg_in_sign)
    monthly_layer = ProfectionLayer(
        level="monthly",
        sign_index=mon_sidx,
        sign=SIGNS[mon_sidx],
        house=_house(mon_sidx),
        lord=DOMICILE_LORDS[mon_sidx],
        lon_deg=mon_lon,
        lon_str=format_lon(mon_lon),
        step_index=month_idx,
        rate_description=str(m_spec["description"]),
    )

    # 4. Daily profection
    d_spec = PROFECTION_DAILY_SCHEMES[d_key]
    days_into_month = max(0.0, days_into_year - month_idx * m_step_days)
    if d_spec["mode"] == "sign_step":
        d_step_days = float(d_spec["step_days"])
        day_step = int(math.floor((days_into_month + 1e-12) / d_step_days))
        day_sidx = (mon_sidx + day_step) % 12
        day_lon = norm360(day_sidx * 30.0 + deg_in_sign)
    else:
        day_step = int(math.floor(days_into_year + 1e-12))
        day_lon = norm360(ann_lon + days_into_year)
        day_sidx = sign_index(day_lon)

    daily_layer = ProfectionLayer(
        level="daily",
        sign_index=day_sidx,
        sign=SIGNS[day_sidx],
        house=_house(day_sidx),
        lord=DOMICILE_LORDS[day_sidx],
        lon_deg=day_lon,
        lon_str=format_lon(day_lon),
        step_index=day_step,
        rate_description=str(d_spec["description"]),
    )

    return ProfectionResult(
        natal_lon_deg=natal_lon,
        natal_sign=SIGNS[natal_sidx],
        natal_lord=DOMICILE_LORDS[natal_sidx],
        asc_deg=asc_lon,
        asc_sign=SIGNS[asc_sidx],
        age_years=age,
        completed_years=completed_years,
        days_into_year=days_into_year,
        year_days=float(year_days),
        monthly_scheme=m_key,
        daily_scheme=d_key,
        annual=annual_layer,
        annual_continuous=annual_cont_layer,
        monthly=monthly_layer,
        daily=daily_layer,
    )


# ---------------------------------------------------------------------------
# Pillar 3: Persian / Arabic Firdāriyya (75-Year Planetary Time-Lord Cycle)
# ---------------------------------------------------------------------------

FIRDARIA_CYCLE_YEARS: int = 75
"""Total duration of one complete *firdāriyya* cycle in solar years (70 planetary + 5 nodal)."""

FIRDARIA_CHALDEAN_ORDER: tuple[str, ...] = (
    "Sun",
    "Venus",
    "Mercury",
    "Moon",
    "Saturn",
    "Jupiter",
    "Mars",
)
"""Descending Chaldean planetary sequence governing major and sub-period rotations."""

FIRDARIA_PLANET_YEARS: dict[str, int] = {
    "Sun": 10,
    "Venus": 8,
    "Mercury": 13,
    "Moon": 9,
    "Saturn": 11,
    "Jupiter": 12,
    "Mars": 7,
    "NorthNode": 3,
    "SouthNode": 2,
}

FIRDARIA_DIURNAL: tuple[tuple[str, int], ...] = (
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

FIRDARIA_NOCTURNAL_DEFERRED_NODES: tuple[tuple[str, int], ...] = (
    ("Moon", 9),
    ("Saturn", 11),
    ("Jupiter", 12),
    ("Mars", 7),
    ("Sun", 10),
    ("Venus", 8),
    ("Mercury", 13),
    ("NorthNode", 3),
    ("SouthNode", 2),
)

FIRDARIA_NOCTURNAL_EMBEDDED_NODES: tuple[tuple[str, int], ...] = (
    ("Moon", 9),
    ("Saturn", 11),
    ("Jupiter", 12),
    ("Mars", 7),
    ("NorthNode", 3),
    ("SouthNode", 2),
    ("Sun", 10),
    ("Venus", 8),
    ("Mercury", 13),
)

FIRDARIA_SEQUENCES: dict[str, tuple[tuple[str, int], ...]] = {
    "diurnal": FIRDARIA_DIURNAL,
    "nocturnal_deferred_nodes": FIRDARIA_NOCTURNAL_DEFERRED_NODES,
    "nocturnal_embedded_nodes": FIRDARIA_NOCTURNAL_EMBEDDED_NODES,
}

_FIRDARIA_AUTHORITIES: dict[str, str] = {
    "diurnal": "Abū Maʿshar (On Solar Revolutions IV) / al-Qabīṣī / Guido Bonatti (diurnal nativities).",
    "nocturnal_deferred_nodes": (
        "Abū Maʿshar (Book IV) & al-Qabīṣī / Alcabitius (Libellus Isagogicus IV): "
        "nocturnal nativities with Nodes deferred to years 70-75."
    ),
    "nocturnal_embedded_nodes": (
        "Guido Bonatti (Liber Astronomiae) & late Latin manuscript tradition: "
        "nocturnal nativities with Nodes embedded after Mars (years 39-44)."
    ),
}

_FIRDARIA_ALIASES: dict[str, str] = {
    "diurnal": "diurnal",
    "day": "diurnal",
    "nocturnal": "nocturnal_deferred_nodes",
    "night": "nocturnal_deferred_nodes",
    "nocturnal_deferred_nodes": "nocturnal_deferred_nodes",
    "alcabitius": "nocturnal_deferred_nodes",
    "abu_mashar": "nocturnal_deferred_nodes",
    "nocturnal_embedded_nodes": "nocturnal_embedded_nodes",
    "bonatti": "nocturnal_embedded_nodes",
}


@dataclass(frozen=True)
class FirdariaSubPeriod:
    """One equal ``P/7``-year planetary sub-period inside a non-nodal major *firdāriyya*."""

    index: int  # 1..7
    major_lord: str
    sub_lord: str
    start_year_exact: Fraction
    end_year_exact: Fraction
    duration_years_exact: Fraction
    start_year: float
    end_year: float
    duration_years: float
    duration_days: float
    jd_start: float | None = None
    jd_end: float | None = None
    date_start_ut: str | None = None
    date_end_ut: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "index": self.index,
            "major_lord": self.major_lord,
            "sub_lord": self.sub_lord,
            "start_year_exact": _fraction_str(self.start_year_exact),
            "end_year_exact": _fraction_str(self.end_year_exact),
            "duration_years_exact": _fraction_str(self.duration_years_exact),
            "start_year": round(self.start_year, 8),
            "end_year": round(self.end_year, 8),
            "duration_years": round(self.duration_years, 8),
            "duration_days": round(self.duration_days, 6),
            "jd_start": None if self.jd_start is None else round(self.jd_start, 6),
            "jd_end": None if self.jd_end is None else round(self.jd_end, 6),
            "date_start_ut": self.date_start_ut,
            "date_end_ut": self.date_end_ut,
        }


@dataclass(frozen=True)
class FirdariaMajorPeriod:
    """One major *firdāriyya* period (planet with 7 sub-periods, or standalone Node)."""

    index: int  # 1..9
    lord: str
    is_node: bool
    start_year: int
    end_year: int
    duration_years: int
    duration_days: float
    sub_periods: tuple[FirdariaSubPeriod, ...]
    jd_start: float | None = None
    jd_end: float | None = None
    date_start_ut: str | None = None
    date_end_ut: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "index": self.index,
            "lord": self.lord,
            "is_node": self.is_node,
            "start_year": self.start_year,
            "end_year": self.end_year,
            "duration_years": self.duration_years,
            "duration_days": round(self.duration_days, 6),
            "sub_periods": [sp.to_dict() for sp in self.sub_periods],
            "jd_start": None if self.jd_start is None else round(self.jd_start, 6),
            "jd_end": None if self.jd_end is None else round(self.jd_end, 6),
            "date_start_ut": self.date_start_ut,
            "date_end_ut": self.date_end_ut,
        }


@dataclass(frozen=True)
class FirdariaActiveState:
    """Active major and sub-period *firdāriyya* lords at a queried age."""

    age_years: float
    cycle_number: int
    age_in_cycle_years: float
    major_lord: str
    sub_lord: str | None
    is_node_period: bool
    major_start_year: float
    major_end_year: float
    sub_start_year: float | None
    sub_end_year: float | None

    def to_dict(self) -> dict[str, object]:
        return {
            "age_years": round(self.age_years, 8),
            "cycle_number": self.cycle_number,
            "age_in_cycle_years": round(self.age_in_cycle_years, 8),
            "major_lord": self.major_lord,
            "sub_lord": self.sub_lord,
            "is_node_period": self.is_node_period,
            "major_start_year": round(self.major_start_year, 8),
            "major_end_year": round(self.major_end_year, 8),
            "sub_start_year": None if self.sub_start_year is None else round(self.sub_start_year, 8),
            "sub_end_year": None if self.sub_end_year is None else round(self.sub_end_year, 8),
        }


@dataclass(frozen=True)
class FirdariaSchedule:
    """Full 75-year Persian / Arabic *firdāriyya* schedule and optional active-age lookup."""

    scheme: str
    sect: str
    authority: str
    cycle_years: int
    year_days: float
    periods: tuple[FirdariaMajorPeriod, ...]
    active: FirdariaActiveState | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "scheme": self.scheme,
            "sect": self.sect,
            "authority": self.authority,
            "cycle_years": self.cycle_years,
            "year_days": round(self.year_days, 6),
            "periods": [p.to_dict() for p in self.periods],
            "active": None if self.active is None else self.active.to_dict(),
        }


def compute_firdaria(
    sect: str = "diurnal",
    age_years: float | None = None,
    *,
    jd_natal: float | None = None,
    year_days: float = 365.25,
    calendar: str = "historical",
) -> FirdariaSchedule:
    """Build a canonical 75-year *firdāriyya* schedule and optional active-age lookup.

    Parameters
    ----------
    sect:
        ``"diurnal"`` (or ``"day"``), ``"nocturnal_deferred_nodes"`` (default for
        ``"nocturnal"`` / ``"night"`` — Abū Maʿshar & Alcabitius), or
        ``"nocturnal_embedded_nodes"`` (Bonatti / late Latin variant).
    age_years:
        Optional age in solar years (``>= 0.0``) to evaluate active major & sub-period lords.
        Ages ``>= 75`` wrap seamlessly into cycle 2, 3, etc.
    jd_natal:
        Optional natal Julian Day UT to stamp exact Julian dates onto all periods/sub-periods.
    year_days:
        Year length in days for duration/date conversion (default ``365.25``).
    calendar:
        Calendar convention for formatted dates when ``jd_natal`` is supplied.
    """
    scheme = _FIRDARIA_ALIASES.get(sect.strip().lower())
    if scheme is None:
        raise ValueError(
            f"Unknown firdaria sect/variant: {sect!r}. "
            f"Expected one of: {', '.join(FIRDARIA_SEQUENCES)} (or 'day'/'night'/'nocturnal')."
        )
    if not math.isfinite(year_days) or year_days <= 0.0:
        raise ValueError(f"year_days must be positive, got {year_days!r}")
    if age_years is not None:
        if not math.isfinite(age_years) or age_years < 0.0:
            raise ValueError(f"age_years must be finite and >= 0, got {age_years!r}")

    seq = FIRDARIA_SEQUENCES[scheme]
    periods: list[FirdariaMajorPeriod] = []
    cursor = 0

    for idx, (lord, dur) in enumerate(seq, start=1):
        start_yr = cursor
        end_yr = cursor + dur
        is_node = lord in ("NorthNode", "SouthNode")

        subs: list[FirdariaSubPeriod] = []
        if not is_node:
            ch_idx = FIRDARIA_CHALDEAN_ORDER.index(lord)
            sub_dur = Fraction(dur, 7)
            for s_i in range(7):
                s_lord = FIRDARIA_CHALDEAN_ORDER[(ch_idx + s_i) % 7]
                s_start = Fraction(start_yr) + sub_dur * s_i
                s_end = s_start + sub_dur
                s_jd0 = None if jd_natal is None else jd_natal + float(s_start) * year_days
                s_jd1 = None if jd_natal is None else jd_natal + float(s_end) * year_days
                subs.append(
                    FirdariaSubPeriod(
                        index=s_i + 1,
                        major_lord=lord,
                        sub_lord=s_lord,
                        start_year_exact=s_start,
                        end_year_exact=s_end,
                        duration_years_exact=sub_dur,
                        start_year=float(s_start),
                        end_year=float(s_end),
                        duration_years=float(sub_dur),
                        duration_days=float(sub_dur) * year_days,
                        jd_start=s_jd0,
                        jd_end=s_jd1,
                        date_start_ut=None if s_jd0 is None else format_jd(s_jd0, calendar=calendar),
                        date_end_ut=None if s_jd1 is None else format_jd(s_jd1, calendar=calendar),
                    )
                )

        m_jd0 = None if jd_natal is None else jd_natal + start_yr * year_days
        m_jd1 = None if jd_natal is None else jd_natal + end_yr * year_days
        periods.append(
            FirdariaMajorPeriod(
                index=idx,
                lord=lord,
                is_node=is_node,
                start_year=start_yr,
                end_year=end_yr,
                duration_years=dur,
                duration_days=dur * year_days,
                sub_periods=tuple(subs),
                jd_start=m_jd0,
                jd_end=m_jd1,
                date_start_ut=None if m_jd0 is None else format_jd(m_jd0, calendar=calendar),
                date_end_ut=None if m_jd1 is None else format_jd(m_jd1, calendar=calendar),
            )
        )
        cursor = end_yr

    active_state: FirdariaActiveState | None = None
    if age_years is not None:
        age_f = float(age_years)
        cycle_idx = int(math.floor((age_f + 1e-12) / FIRDARIA_CYCLE_YEARS))
        cycle_offset = cycle_idx * FIRDARIA_CYCLE_YEARS
        age_in_cycle = max(0.0, age_f - cycle_offset)
        # Guard upper boundary rounding to exact 75.0
        if age_in_cycle >= FIRDARIA_CYCLE_YEARS:
            cycle_idx += 1
            cycle_offset += FIRDARIA_CYCLE_YEARS
            age_in_cycle = 0.0

        chosen_major = periods[-1]
        for mp in periods:
            if mp.start_year - 1e-12 <= age_in_cycle < mp.end_year - 1e-12:
                chosen_major = mp
                break

        sub_lord: str | None = None
        sub_s: float | None = None
        sub_e: float | None = None
        if not chosen_major.is_node:
            chosen_sub = chosen_major.sub_periods[-1]
            for sp in chosen_major.sub_periods:
                if sp.start_year - 1e-12 <= age_in_cycle < sp.end_year - 1e-12:
                    chosen_sub = sp
                    break
            sub_lord = chosen_sub.sub_lord
            sub_s = cycle_offset + chosen_sub.start_year
            sub_e = cycle_offset + chosen_sub.end_year

        active_state = FirdariaActiveState(
            age_years=age_f,
            cycle_number=cycle_idx + 1,
            age_in_cycle_years=age_in_cycle,
            major_lord=chosen_major.lord,
            sub_lord=sub_lord,
            is_node_period=chosen_major.is_node,
            major_start_year=float(cycle_offset + chosen_major.start_year),
            major_end_year=float(cycle_offset + chosen_major.end_year),
            sub_start_year=sub_s,
            sub_end_year=sub_e,
        )

    return FirdariaSchedule(
        scheme=scheme,
        sect="diurnal" if scheme == "diurnal" else "nocturnal",
        authority=_FIRDARIA_AUTHORITIES[scheme],
        cycle_years=FIRDARIA_CYCLE_YEARS,
        year_days=float(year_days),
        periods=tuple(periods),
        active=active_state,
    )


# ---------------------------------------------------------------------------
# Pillar 4: Hellenistic Vettius Valens 129-Month Decennials (Anthologies IV / VI.6)
# ---------------------------------------------------------------------------

VALENS_MINOR_YEARS_MONTHS: dict[str, int] = {
    "Sun": 19,
    "Moon": 25,
    "Mercury": 20,
    "Venus": 8,
    "Mars": 15,
    "Jupiter": 12,
    "Saturn": 30,
}
"""Alexandrian minor-year periods allotted in months (sum = 129 months = 10y 9m)."""

VALENS_DECENNIAL_MONTHS: int = sum(VALENS_MINOR_YEARS_MONTHS.values())  # 129
VALENS_FULL_CYCLE_MONTHS: int = 7 * VALENS_DECENNIAL_MONTHS             # 903

VALENS_YEAR_BASES: dict[str, dict[str, object]] = {
    "egyptian_360": {
        "year_days_exact": Fraction(360, 1),
        "month_days_exact": Fraction(30, 1),
        "description": "Schematic 360-day Egyptian year (12 × 30 d months -> 129m = 3,870 d; Valens IV & Additamenta).",
    },
    "julian_365_25": {
        "year_days_exact": Fraction(1461, 4),
        "month_days_exact": Fraction(1461, 48),
        "description": "Alexandrian / Julian 365.25-day year (30.4375 d/month -> 129m = 3,926.4375 d).",
    },
    "egyptian_365": {
        "year_days_exact": Fraction(365, 1),
        "month_days_exact": Fraction(365, 12),
        "description": "Vague 365-day Egyptian civil year (30.4167 d/month -> 129m = 3,923.75 d).",
    },
}

_VALENS_BASIS_ALIASES: dict[str, str] = {
    "egyptian_360": "egyptian_360",
    "egyptian": "egyptian_360",
    "360": "egyptian_360",
    "julian_365_25": "julian_365_25",
    "julian": "julian_365_25",
    "365.25": "julian_365_25",
    "egyptian_365": "egyptian_365",
    "vague_365": "egyptian_365",
    "365": "egyptian_365",
}


@dataclass(frozen=True)
class ValensSubSubPeriod:
    """Level-3 proportional Valens decennial period of length ``(m_i * m_j) / 129`` months."""

    index: int  # 1..7
    general_lord: str
    sub_lord: str
    sub_sub_lord: str
    duration_months_exact: Fraction
    duration_months: float
    duration_days_exact: Fraction
    duration_days: float
    start_months_exact: Fraction
    end_months_exact: Fraction
    start_days: float
    end_days: float

    def to_dict(self) -> dict[str, object]:
        return {
            "index": self.index,
            "general_lord": self.general_lord,
            "sub_lord": self.sub_lord,
            "sub_sub_lord": self.sub_sub_lord,
            "duration_months_exact": _fraction_str(self.duration_months_exact),
            "duration_months": round(self.duration_months, 8),
            "duration_days_exact": _fraction_str(self.duration_days_exact),
            "duration_days": round(self.duration_days, 6),
            "start_months_exact": _fraction_str(self.start_months_exact),
            "end_months_exact": _fraction_str(self.end_months_exact),
            "start_days": round(self.start_days, 6),
            "end_days": round(self.end_days, 6),
        }


@dataclass(frozen=True)
class ValensSubPeriod:
    """Level-2 Valens decennial sub-period of ``m_i`` months (summing to 129 months)."""

    index: int  # 1..7
    general_lord: str
    sub_lord: str
    duration_months: int
    duration_days: float
    start_months: int
    end_months: int
    start_days: float
    end_days: float
    sub_sub_periods: tuple[ValensSubSubPeriod, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "index": self.index,
            "general_lord": self.general_lord,
            "sub_lord": self.sub_lord,
            "duration_months": self.duration_months,
            "duration_days": round(self.duration_days, 6),
            "start_months": self.start_months,
            "end_months": self.end_months,
            "start_days": round(self.start_days, 6),
            "end_days": round(self.end_days, 6),
            "sub_sub_periods": [ss.to_dict() for ss in self.sub_sub_periods],
        }


@dataclass(frozen=True)
class ValensGeneralPeriod:
    """Level-1 Valens decennial general period of 129 months (10 years 9 months)."""

    index: int  # 1..7
    general_lord: str
    minor_months: int
    duration_months: int
    duration_years: float
    duration_days: float
    start_months: int
    end_months: int
    start_days: float
    end_days: float
    sub_periods: tuple[ValensSubPeriod, ...]
    jd_start: float | None = None
    jd_end: float | None = None
    date_start_ut: str | None = None
    date_end_ut: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "index": self.index,
            "general_lord": self.general_lord,
            "minor_months": self.minor_months,
            "duration_months": self.duration_months,
            "duration_years": round(self.duration_years, 6),
            "duration_days": round(self.duration_days, 6),
            "start_months": self.start_months,
            "end_months": self.end_months,
            "start_days": round(self.start_days, 6),
            "end_days": round(self.end_days, 6),
            "sub_periods": [sp.to_dict() for sp in self.sub_periods],
            "jd_start": None if self.jd_start is None else round(self.jd_start, 6),
            "jd_end": None if self.jd_end is None else round(self.jd_end, 6),
            "date_start_ut": self.date_start_ut,
            "date_end_ut": self.date_end_ut,
        }


@dataclass(frozen=True)
class ValensActiveState:
    """Active Level-1 / Level-2 / Level-3 Vettius Valens decennial rulers at a queried age."""

    age_days: float
    age_years: float
    cycle_number: int
    general_lord: str
    sub_lord: str
    sub_sub_lord: str
    general_start_days: float
    general_end_days: float
    sub_start_days: float
    sub_end_days: float
    sub_sub_start_days: float
    sub_sub_end_days: float

    def to_dict(self) -> dict[str, object]:
        return {
            "age_days": round(self.age_days, 6),
            "age_years": round(self.age_years, 8),
            "cycle_number": self.cycle_number,
            "general_lord": self.general_lord,
            "sub_lord": self.sub_lord,
            "sub_sub_lord": self.sub_sub_lord,
            "general_start_days": round(self.general_start_days, 6),
            "general_end_days": round(self.general_end_days, 6),
            "sub_start_days": round(self.sub_start_days, 6),
            "sub_end_days": round(self.sub_end_days, 6),
            "sub_sub_start_days": round(self.sub_sub_start_days, 6),
            "sub_sub_end_days": round(self.sub_sub_end_days, 6),
        }


@dataclass(frozen=True)
class ValensDecennialSchedule:
    """Complete 7-planet (903-month) Vettius Valens 129-month *decennials* schedule."""

    starter: str
    zodiacal_sequence: tuple[str, ...]
    year_basis: str
    year_days: float
    month_days: float
    general_period_months: int
    general_period_days: float
    full_cycle_months: int
    full_cycle_days: float
    periods: tuple[ValensGeneralPeriod, ...]
    active: ValensActiveState | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "starter": self.starter,
            "zodiacal_sequence": list(self.zodiacal_sequence),
            "year_basis": self.year_basis,
            "year_days": round(self.year_days, 6),
            "month_days": round(self.month_days, 8),
            "general_period_months": self.general_period_months,
            "general_period_days": round(self.general_period_days, 6),
            "full_cycle_months": self.full_cycle_months,
            "full_cycle_days": round(self.full_cycle_days, 6),
            "periods": [p.to_dict() for p in self.periods],
            "active": None if self.active is None else self.active.to_dict(),
        }


def compute_valens_decennials(
    planet_longitudes: Mapping[str, float | str],
    *,
    starter: str = "Sun",
    asc_deg: float | str | None = None,
    year_basis: str = "egyptian_360",
    age_years: float | None = None,
    age_days: float | None = None,
    jd_natal: float | None = None,
    calendar: str = "historical",
) -> ValensDecennialSchedule:
    """Compute Vettius Valens's 129-month *decennials* in natal zodiacal sequence.

    Follows *Anthologies* Book IV, Book VI.6 (252K/241P), and the fifth-century Additamenta
    (367K/359P):
    - Orders all 7 classical planets in increasing natal ecliptic longitude starting from
      ``starter`` (``"Sun"`` for diurnal births, ``"Moon"`` for nocturnal births, or ``"ASC"``
      starting with the planet immediately following the Ascendant).
    - Each general period lasts **129 months** (10 years 9 months = ``Sun 19 + Moon 25 +
      Mercury 20 + Venus 8 + Mars 15 + Jupiter 12 + Saturn 30``).
    - Within each 129-month general period, the 7 Level-2 sub-periods last ``m_i`` months
      (summing identically to ``129`` months), and each Level-2 sub-period subdivides into
      7 proportional Level-3 sub-sub-periods of ``(m_i * m_j) / 129`` months (exact
      ``Fraction`` conservation).

    Parameters
    ----------
    planet_longitudes:
        Mapping of all 7 classical planets (``Sun, Moon, Mercury, Venus, Mars, Jupiter,
        Saturn``) to ecliptic longitudes in degrees (or longitude strings).
    starter:
        Aphetic starter: ``"Sun"``, ``"Moon"``, ``"ASC"`` (requires ``asc_deg``), or any
        of the 7 classical planets.
    asc_deg:
        Natal Ascendant longitude (required when ``starter="ASC"``).
    year_basis:
        Calendar conversion basis: ``"egyptian_360"`` (360-day year, 30 d/mo, 3,870 d per
        129m), ``"julian_365_25"`` (365.25-day year, 30.4375 d/mo, 3,926.4375 d per 129m),
        or ``"egyptian_365"`` (365-day vague year, 3,923.75 d per 129m).
    age_years / age_days:
        Optional age to query the active Level-1 / Level-2 / Level-3 ruler triad (specify
        at most one).
    jd_natal:
        Optional natal Julian Day UT to compute calendar timestamps for Level-1 periods.
    calendar:
        Calendar convention for formatted dates when ``jd_natal`` is supplied.
    """
    if age_years is not None and age_days is not None:
        raise ValueError("Provide either age_years or age_days, not both.")

    basis_key = _VALENS_BASIS_ALIASES.get(year_basis.strip().lower())
    if basis_key is None:
        raise ValueError(
            f"Unknown year_basis: {year_basis!r}. "
            f"Expected one of: {', '.join(VALENS_YEAR_BASES)}"
        )

    normalized_lons: dict[str, float] = {}
    for raw_k, raw_v in planet_longitudes.items():
        canon_k = _canonical_planet_name(raw_k)
        if canon_k in VALENS_MINOR_YEARS_MONTHS:
            normalized_lons[canon_k] = _parse_angle(raw_v)

    missing = [p for p in SEVEN_CLASSICAL if p not in normalized_lons]
    if missing:
        raise ValueError(
            f"planet_longitudes must supply all 7 classical planets; missing: {', '.join(missing)}"
        )

    starter_canon = _canonical_planet_name(starter)
    if starter_canon == "ASC":
        if asc_deg is None:
            raise ValueError("asc_deg must be provided when starter='ASC'.")
        start_lon = _parse_angle(asc_deg)
        ordered = tuple(
            sorted(
                SEVEN_CLASSICAL,
                key=lambda p: (norm360(normalized_lons[p] - start_lon), SEVEN_CLASSICAL.index(p)),
            )
        )
    elif starter_canon in VALENS_MINOR_YEARS_MONTHS:
        start_lon = normalized_lons[starter_canon]
        others = sorted(
            (p for p in SEVEN_CLASSICAL if p != starter_canon),
            key=lambda p: (norm360(normalized_lons[p] - start_lon), SEVEN_CLASSICAL.index(p)),
        )
        ordered = (starter_canon, *others)
    else:
        raise ValueError(
            f"Invalid starter {starter!r}; expected 'Sun', 'Moon', 'ASC', or a classical planet."
        )

    b_spec = VALENS_YEAR_BASES[basis_key]
    year_days_exact: Fraction = b_spec["year_days_exact"]  # type: ignore[assignment]
    month_days_exact: Fraction = b_spec["month_days_exact"]  # type: ignore[assignment]
    year_days_f = float(year_days_exact)
    month_days_f = float(month_days_exact)

    general_periods: list[ValensGeneralPeriod] = []
    for g_idx, g_lord in enumerate(ordered):
        g_start_m = g_idx * VALENS_DECENNIAL_MONTHS
        g_end_m = g_start_m + VALENS_DECENNIAL_MONTHS
        g_start_d = float(g_start_m * month_days_exact)
        g_end_d = float(g_end_m * month_days_exact)

        sub_periods: list[ValensSubPeriod] = []
        sub_m_cursor = g_start_m
        for s_off in range(7):
            s_idx = (g_idx + s_off) % 7
            s_lord = ordered[s_idx]
            m_i = VALENS_MINOR_YEARS_MONTHS[s_lord]
            s_start_m = sub_m_cursor
            s_end_m = sub_m_cursor + m_i
            s_start_d = float(s_start_m * month_days_exact)
            s_end_d = float(s_end_m * month_days_exact)

            sub_subs: list[ValensSubSubPeriod] = []
            ss_m_cursor = Fraction(s_start_m)
            for ss_off in range(7):
                ss_idx = (s_idx + ss_off) % 7
                ss_lord = ordered[ss_idx]
                m_j = VALENS_MINOR_YEARS_MONTHS[ss_lord]
                dur_m_ex = Fraction(m_i * m_j, VALENS_DECENNIAL_MONTHS)
                dur_d_ex = dur_m_ex * month_days_exact
                ss_start_m = ss_m_cursor
                ss_end_m = ss_m_cursor + dur_m_ex
                sub_subs.append(
                    ValensSubSubPeriod(
                        index=ss_off + 1,
                        general_lord=g_lord,
                        sub_lord=s_lord,
                        sub_sub_lord=ss_lord,
                        duration_months_exact=dur_m_ex,
                        duration_months=float(dur_m_ex),
                        duration_days_exact=dur_d_ex,
                        duration_days=float(dur_d_ex),
                        start_months_exact=ss_start_m,
                        end_months_exact=ss_end_m,
                        start_days=float(ss_start_m * month_days_exact),
                        end_days=float(ss_end_m * month_days_exact),
                    )
                )
                ss_m_cursor = ss_end_m

            sub_periods.append(
                ValensSubPeriod(
                    index=s_off + 1,
                    general_lord=g_lord,
                    sub_lord=s_lord,
                    duration_months=m_i,
                    duration_days=float(m_i * month_days_exact),
                    start_months=s_start_m,
                    end_months=s_end_m,
                    start_days=s_start_d,
                    end_days=s_end_d,
                    sub_sub_periods=tuple(sub_subs),
                )
            )
            sub_m_cursor = s_end_m

        g_jd0 = None if jd_natal is None else jd_natal + g_start_d
        g_jd1 = None if jd_natal is None else jd_natal + g_end_d
        general_periods.append(
            ValensGeneralPeriod(
                index=g_idx + 1,
                general_lord=g_lord,
                minor_months=VALENS_MINOR_YEARS_MONTHS[g_lord],
                duration_months=VALENS_DECENNIAL_MONTHS,
                duration_years=VALENS_DECENNIAL_MONTHS / 12.0,
                duration_days=float(VALENS_DECENNIAL_MONTHS * month_days_exact),
                start_months=g_start_m,
                end_months=g_end_m,
                start_days=g_start_d,
                end_days=g_end_d,
                sub_periods=tuple(sub_periods),
                jd_start=g_jd0,
                jd_end=g_jd1,
                date_start_ut=None if g_jd0 is None else format_jd(g_jd0, calendar=calendar),
                date_end_ut=None if g_jd1 is None else format_jd(g_jd1, calendar=calendar),
            )
        )

    general_days = float(VALENS_DECENNIAL_MONTHS * month_days_exact)
    full_cycle_days = float(VALENS_FULL_CYCLE_MONTHS * month_days_exact)

    active_state: ValensActiveState | None = None
    if age_years is not None or age_days is not None:
        if age_years is not None:
            if not math.isfinite(age_years) or age_years < 0.0:
                raise ValueError(f"age_years must be finite and >= 0, got {age_years!r}")
            q_days = float(age_years) * year_days_f
            q_years = float(age_years)
        else:
            assert age_days is not None
            if not math.isfinite(age_days) or age_days < 0.0:
                raise ValueError(f"age_days must be finite and >= 0, got {age_days!r}")
            q_days = float(age_days)
            q_years = q_days / year_days_f

        cycle_idx = int(math.floor((q_days + 1e-12) / full_cycle_days))
        cycle_offset_d = cycle_idx * full_cycle_days
        in_cycle_d = max(0.0, q_days - cycle_offset_d)
        if in_cycle_d >= full_cycle_days:
            cycle_idx += 1
            cycle_offset_d += full_cycle_days
            in_cycle_d = 0.0

        chosen_g = general_periods[-1]
        for gp in general_periods:
            if gp.start_days - 1e-9 <= in_cycle_d < gp.end_days - 1e-9:
                chosen_g = gp
                break

        chosen_s = chosen_g.sub_periods[-1]
        for sp in chosen_g.sub_periods:
            if sp.start_days - 1e-9 <= in_cycle_d < sp.end_days - 1e-9:
                chosen_s = sp
                break

        chosen_ss = chosen_s.sub_sub_periods[-1]
        for ssp in chosen_s.sub_sub_periods:
            if ssp.start_days - 1e-9 <= in_cycle_d < ssp.end_days - 1e-9:
                chosen_ss = ssp
                break

        active_state = ValensActiveState(
            age_days=q_days,
            age_years=q_years,
            cycle_number=cycle_idx + 1,
            general_lord=chosen_g.general_lord,
            sub_lord=chosen_s.sub_lord,
            sub_sub_lord=chosen_ss.sub_sub_lord,
            general_start_days=cycle_offset_d + chosen_g.start_days,
            general_end_days=cycle_offset_d + chosen_g.end_days,
            sub_start_days=cycle_offset_d + chosen_s.start_days,
            sub_end_days=cycle_offset_d + chosen_s.end_days,
            sub_sub_start_days=cycle_offset_d + chosen_ss.start_days,
            sub_sub_end_days=cycle_offset_d + chosen_ss.end_days,
        )

    return ValensDecennialSchedule(
        starter=starter_canon,
        zodiacal_sequence=ordered,
        year_basis=basis_key,
        year_days=year_days_f,
        month_days=month_days_f,
        general_period_months=VALENS_DECENNIAL_MONTHS,
        general_period_days=general_days,
        full_cycle_months=VALENS_FULL_CYCLE_MONTHS,
        full_cycle_days=full_cycle_days,
        periods=tuple(general_periods),
        active=active_state,
    )


__all__ = [
    # Pillar 1: Excess of Revolution & Exact Solar Returns
    "CANON_KEYS",
    "EXCESS_OF_REVOLUTION_CANONS",
    "IAU_PRECESSION_DEG_PER_YEAR",
    "ExcessOfRevolutionCanon",
    "RevolutionCanonScore",
    "RevolutionClassificationReport",
    "SolarReturnResult",
    "TabulatedRevolutionResult",
    "classify_revolution_canon",
    "classify_revolution_from_angles",
    "exact_solar_return",
    "get_revolution_canon",
    "tabulated_revolution_ramc",
    # Pillar 2: Profections
    "PROFECTION_DAILY_SCHEMES",
    "PROFECTION_MONTHLY_SCHEMES",
    "ProfectionLayer",
    "ProfectionResult",
    "compute_profection",
    # Pillar 3: Firdaria
    "FIRDARIA_CHALDEAN_ORDER",
    "FIRDARIA_CYCLE_YEARS",
    "FIRDARIA_DIURNAL",
    "FIRDARIA_NOCTURNAL_DEFERRED_NODES",
    "FIRDARIA_NOCTURNAL_EMBEDDED_NODES",
    "FIRDARIA_PLANET_YEARS",
    "FIRDARIA_SEQUENCES",
    "FirdariaActiveState",
    "FirdariaMajorPeriod",
    "FirdariaSchedule",
    "FirdariaSubPeriod",
    "compute_firdaria",
    # Pillar 4: Vettius Valens 129-Month Decennials
    "VALENS_DECENNIAL_MONTHS",
    "VALENS_FULL_CYCLE_MONTHS",
    "VALENS_MINOR_YEARS_MONTHS",
    "VALENS_YEAR_BASES",
    "ValensActiveState",
    "ValensDecennialSchedule",
    "ValensGeneralPeriod",
    "ValensSubPeriod",
    "ValensSubSubPeriod",
    "compute_valens_decennials",
]
