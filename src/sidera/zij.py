"""Historical zij parameter models, DISHAS sexagesimal arithmetic, and table-cracking tools.

Implements:
1. DISHAS-compatible semicolon-comma sexagesimal parsing and formatting
   (e.g., ``0;59,8,19,37,19,13,56``, ``23;51,20``, ``-2;14,0``).
2. Six canonical historical astronomical table (*zij*) solar/obliquity parameter sets:
   - Ptolemy *Almagest* (AD 150, Alexandria; Toomer 1984)
   - Ptolemy *Handy Tables* (*Procheiroi Kanones*, Philip epoch, 66 deg apogee;
     Halma 1822; van Dalen 2013/2018)
   - al-Khwarizmi *Sindhind Zij* (Maslama recension; eps=23;51, q_max=2;14, apogee=82;39;
     van Dalen 2013/2018)
   - al-Battani *Zij al-Sabi* (Raqqa ca. AD 900; eps=23;35, q_max=1;59,10)
   - Alfonsine Tables (Toledo AD 1252; eps=23;33,30, tropical rate 0;59,8,19,37,19,13,56/d,
     8th-sphere trepidation)
   - Nasir al-Din al-Tusi *Zij-i Ilkhani* / Byzantine *Paradosis* (Maragha/Tybene 72 deg E,
     eps=23;30, displaced positive equation tables; Bardi 2018)
3. Benno van Dalen's tabular analysis diagnostics:
   - Least-Squares (LSQ) and **LNEC (Least Number of Errors Criterion)** parameter
     estimators for manuscript declination and solar-equation tables.
   - Three-class residual taxonomy (``rounding``, ``computational``, ``scribal``).
   - Automatic detection of positive equation-table displacement (Kushyar / *Ilkhani* / *Paradosis*).
4. Multilingual Byzantine-Greek / Perso-Arabic *zij* column glossary (Bardi 2018) and
   Luca Gaurico's 1530 Ptolemaic star-catalogue precession increment (+19 deg 50 min; Juste 2026).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Iterable, Sequence

from .core import format_lon, norm360, signed_diff

DEG2RAD = math.pi / 180.0
RAD2DEG = 180.0 / math.pi


# ---------------------------------------------------------------------------
# DISHAS Semicolon-Comma Sexagesimal Arithmetic
# ---------------------------------------------------------------------------

_SEXAG_RE = re.compile(r"^\s*([+-]?)\s*(\d+)(?:;(\d+(?:,\d+)*))?\s*$")


def parse_sexagesimal(text: str) -> float:
    """Parse a DISHAS-style sexagesimal string (e.g., ``'0;59,8,19,36'`` or ``'-2;14,0'``)."""
    m = _SEXAG_RE.match(text)
    if not m:
        raise ValueError(f"Invalid sexagesimal string: {text!r} (expected e.g. '23;51,20' or '0;59,8,19')")
    sign = -1.0 if m.group(1) == "-" else 1.0
    whole = int(m.group(2))
    val = float(whole)
    if m.group(3):
        frac_parts = [int(p) for p in m.group(3).split(",")]
        for idx, p in enumerate(frac_parts, start=1):
            if p >= 60:
                raise ValueError(f"Sexagesimal fractional digit >= 60 in {text!r} (got {p})")
            val += p / (60.0 ** idx)
    return sign * val


def format_sexagesimal(value: float, places: int = 2, pad_frac: bool = False) -> str:
    """Format a decimal value in DISHAS semicolon-comma sexagesimal notation."""
    if places < 0 or places > 8:
        raise ValueError(f"places must be in 0..8, got {places}")
    sign = "-" if value < 0 else ""
    scale = 60 ** places
    total_units = int(round(abs(value) * scale))
    if total_units == 0:
        sign = ""
    digits: list[int] = []
    rem = total_units
    for _ in range(places):
        digits.append(rem % 60)
        rem //= 60
    whole = rem
    digits.reverse()
    if places == 0:
        return f"{sign}{whole}"
    if pad_frac:
        frac_str = ",".join(f"{d:02d}" for d in digits)
    else:
        frac_str = ",".join(str(d) for d in digits)
    return f"{sign}{whole};{frac_str}"


def s60(whole: int, *frac: int) -> float:
    """Exact decimal value from integer part and base-60 fractional places."""
    val = float(whole)
    sign = -1.0 if whole < 0 else 1.0
    mag = abs(val)
    for idx, p in enumerate(frac, start=1):
        mag += p / (60.0 ** idx)
    return sign * mag


# ---------------------------------------------------------------------------
# Canonical Historical Zij Models
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ZijModel:
    """Historical *zij* solar, obliquity, and meridian parameter specification."""

    key: str
    name: str
    tradition: str
    era_name: str
    epoch_jd_noon: float
    meridian_label: str
    meridian_east_deg: float  # Approx Greenwich longitude East (deg)
    obliquity_deg: float
    obliquity_sexag: str
    mean_sun_epoch_deg: float
    mean_sun_daily_deg: float
    solar_apogee_epoch_deg: float
    apogee_precession_deg_per_day: float  # 0.0 for tropically fixed (Almagest/HT) or sidereal (Khwarizmi)
    eccentricity_r60: float               # e on R=60 deferent (eccentric model)
    max_solar_eq_deg: float               # tabulated max solar equation
    equation_method: str                  # "eccentric" (Ptolemaic) or "sine" (Sindhind method of sines)
    frame: str                            # "tropical" or "sidereal"
    displacement_deg: float = 0.0         # >0 for displaced positive equation tables (e.g. Ilkhani/Paradosis)
    trepidation_amp_deg: float = 0.0      # >0 for Alfonsine 8th-sphere trepidation
    trepidation_period_yr: float = 7000.0
    trepidation_zero_year: float = 16.0
    source_note: str = ""

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "name": self.name,
            "tradition": self.tradition,
            "era_name": self.era_name,
            "epoch_jd_noon": self.epoch_jd_noon,
            "meridian_label": self.meridian_label,
            "obliquity_deg": round(self.obliquity_deg, 6),
            "obliquity_sexag": self.obliquity_sexag,
            "mean_sun_daily_sexag": format_sexagesimal(self.mean_sun_daily_deg, places=6),
            "solar_apogee_epoch_deg": round(self.solar_apogee_epoch_deg, 4),
            "max_solar_eq_sexag": format_sexagesimal(self.max_solar_eq_deg, places=2),
            "equation_method": self.equation_method,
            "frame": self.frame,
            "displacement_deg": round(self.displacement_deg, 4),
            "source_note": self.source_note,
        }


ZIJ_MODELS: dict[str, ZijModel] = {
    "ptolemy_almagest": ZijModel(
        key="ptolemy_almagest",
        name="Ptolemy, Almagest (AD 150)",
        tradition="Greek / Alexandrian",
        era_name="Nabonassar (747 BC Feb 26 noon)",
        epoch_jd_noon=1448638.0,
        meridian_label="Alexandria (60;30° E of Fortunate Isles)",
        meridian_east_deg=29.90,
        obliquity_deg=s60(23, 51, 20),
        obliquity_sexag="23;51,20",
        mean_sun_epoch_deg=s60(330, 45),
        mean_sun_daily_deg=s60(0, 59, 8, 17, 13, 12, 31),
        solar_apogee_epoch_deg=s60(65, 30),
        apogee_precession_deg_per_day=0.0,
        eccentricity_r60=s60(2, 29, 30),
        max_solar_eq_deg=s60(2, 23),
        equation_method="eccentric",
        frame="tropical",
        source_note="Almagest Books I.12, III.2–6 (Toomer 1984; Heiberg 1898). Fixed tropical apogee 65;30°.",
    ),
    "ptolemy_handy_tables": ZijModel(
        key="ptolemy_handy_tables",
        name="Ptolemy, Handy Tables (Procheiroi Kanones)",
        tradition="Greek / Byzantine",
        era_name="Philip Arrhidaeus (324 BC Nov 12 noon)",
        epoch_jd_noon=1603398.0,
        meridian_label="Alexandria",
        meridian_east_deg=29.90,
        obliquity_deg=s60(23, 51, 20),
        obliquity_sexag="23;51,20",
        mean_sun_epoch_deg=norm360(s60(330, 45) + 154760.0 * s60(0, 59, 8, 17, 13, 12, 31)),
        mean_sun_daily_deg=s60(0, 59, 8, 17, 13, 12, 31),
        solar_apogee_epoch_deg=66.0,  # Rounded 66° apogee in Handy Tables (van Dalen 2013/2018)
        apogee_precession_deg_per_day=0.0,
        eccentricity_r60=s60(2, 29, 30),
        max_solar_eq_deg=s60(2, 23),
        equation_method="eccentric",
        frame="tropical",
        source_note="Handy Tables / Theon Little Commentary (Halma 1822; Tihon & Mercier 2011; van Dalen 2018): Philip epoch, rounded 66° solar apogee.",
    ),
    "khwarizmi_sindhind": ZijModel(
        key="khwarizmi_sindhind",
        name="al-Khwarizmi, Zij al-Sindhind (Maslama Recension)",
        tradition="Indo-Islamic / Andalusian",
        era_name="Hijra (AD 622 Jul 15 noon)",
        epoch_jd_noon=1948439.0,
        meridian_label="Arin / Ujjain (Cordoba in Maslama)",
        meridian_east_deg=75.78,
        obliquity_deg=s60(23, 51),
        obliquity_sexag="23;51",
        mean_sun_epoch_deg=s60(113, 25, 48),
        mean_sun_daily_deg=s60(0, 59, 8, 10, 21, 33, 30),
        solar_apogee_epoch_deg=s60(82, 39),
        apogee_precession_deg_per_day=0.0,
        eccentricity_r60=s60(2, 20, 15),
        max_solar_eq_deg=s60(2, 14),
        equation_method="sine",
        frame="sidereal",
        source_note="al-Khwarizmi / Maslama (Suter 1914; Neugebauer 1962; van Dalen 2018 p. 3): eps=23;51°, apogee=82;39°, max solar eq=2;14° (method of sines).",
    ),
    "battani_sabi": ZijModel(
        key="battani_sabi",
        name="al-Battani, Zij al-Sabi (Raqqa, ca. AD 900)",
        tradition="Abbasid / Ptolemaic Reform",
        era_name="Raqqa Working Epoch (AD 880 Mar 1 noon)",
        epoch_jd_noon=2042538.0,
        meridian_label="Raqqa (Syria)",
        meridian_east_deg=39.01,
        obliquity_deg=s60(23, 35),
        obliquity_sexag="23;35",
        mean_sun_epoch_deg=s60(343, 49),
        mean_sun_daily_deg=s60(0, 59, 8, 20, 46, 56, 14),  # 365d 5h 46m 24s tropical year
        solar_apogee_epoch_deg=s60(82, 17),
        apogee_precession_deg_per_day=1.0 / (66.0 * 365.25),
        eccentricity_r60=s60(2, 4, 45),
        max_solar_eq_deg=s60(1, 59, 10),
        equation_method="eccentric",
        frame="tropical",
        source_note="al-Battani Opus Astronomicum (Nallino 1899–1907; van Dalen 2018 p. 4): eps=23;35°, e=2;04,45, max eq=1;59,10°, precession 1°/66 yr.",
    ),
    "alfonsine_toledo": ZijModel(
        key="alfonsine_toledo",
        name="Alfonsine Tables (Toledo, AD 1252)",
        tradition="Medieval & Renaissance Latin",
        era_name="Alfonso X Accession (AD 1252 Jun 1 noon)",
        epoch_jd_noon=2178503.0,
        meridian_label="Toledo (11° E of Fortunate Isles)",
        meridian_east_deg=-4.02,
        obliquity_deg=s60(23, 33, 30),
        obliquity_sexag="23;33,30",
        mean_sun_epoch_deg=s60(77, 25),
        mean_sun_daily_deg=s60(0, 59, 8, 19, 37, 19, 13, 56),  # 365d 5h 49m 16s
        solar_apogee_epoch_deg=s60(88, 40),
        apogee_precession_deg_per_day=360.0 / (49000.0 * 365.25),
        eccentricity_r60=s60(2, 16),
        max_solar_eq_deg=s60(2, 10),
        equation_method="eccentric",
        frame="tropical",
        trepidation_amp_deg=9.0,
        trepidation_period_yr=7000.0,
        trepidation_zero_year=16.0,
        source_note="Parisian Alfonsine Tables (Chabas & Goldstein 2003; DISHAS): rate 0;59,8,19,37,19,13,56°/d, eps=23;33,30°, 49000-yr precession + 7000-yr trepidation.",
    ),
    "ilkhani_paradosis": ZijModel(
        key="ilkhani_paradosis",
        name="Zij-i Ilkhani (Maragha 1272) / Byzantine Paradosis (1352)",
        tradition="Ilkhanid Persian / Byzantine Greek",
        era_name="Yazdijird III / Maragha Epoch (AD 1272 Jan 1 noon)",
        epoch_jd_noon=2185656.0,
        meridian_label="Tybene / Tabriz (72° E of Fortunate Isles)",
        meridian_east_deg=46.29,
        obliquity_deg=s60(23, 30),
        obliquity_sexag="23;30",
        mean_sun_epoch_deg=s60(287, 37),
        mean_sun_daily_deg=s60(0, 59, 8, 19, 44, 10, 32),
        solar_apogee_epoch_deg=s60(88, 40),
        apogee_precession_deg_per_day=1.0 / (70.0 * 365.25),
        eccentricity_r60=s60(2, 6, 9),
        max_solar_eq_deg=s60(2, 0, 30),
        equation_method="eccentric",
        frame="tropical",
        displacement_deg=s60(2, 1),  # Displaced positive solar equation table (+2;01°)
        source_note="Nasir al-Din al-Tusi Zij-i Ilkhani & Byzantine Paradosis (Bardi 2018, Linkoping kl. f. 10): Tybene 72° E, eps=23;30°, precession 1°/70 yr, displaced solar equation.",
    ),
}


@dataclass(frozen=True)
class ZijSolarResult:
    """Computed historical *zij* solar position, equation, and declination."""

    model_key: str
    model_name: str
    jd_ut: float
    mean_lon_deg: float
    apogee_deg: float
    anomaly_deg: float
    equation_deg: float
    displaced_equation_deg: float | None
    true_lon_deg: float
    declination_deg: float
    frame: str

    def to_dict(self) -> dict:
        return {
            "model_key": self.model_key,
            "model_name": self.model_name,
            "jd_ut": round(self.jd_ut, 6),
            "mean_lon_deg": round(self.mean_lon_deg, 6),
            "mean_lon_str": format_lon(self.mean_lon_deg),
            "apogee_deg": round(self.apogee_deg, 4),
            "anomaly_deg": round(self.anomaly_deg, 4),
            "equation_deg": round(self.equation_deg, 5),
            "equation_sexag": format_sexagesimal(self.equation_deg, places=2),
            "displaced_equation_deg": round(self.displaced_equation_deg, 5) if self.displaced_equation_deg is not None else None,
            "true_lon_deg": round(self.true_lon_deg, 6),
            "true_lon_str": format_lon(self.true_lon_deg),
            "declination_deg": round(self.declination_deg, 5),
            "declination_sexag": format_sexagesimal(self.declination_deg, places=2),
            "frame": self.frame,
        }


def zij_solar_equation(anomaly_deg: float, model: ZijModel | str) -> float:
    """Compute signed solar equation ``q(kappa)`` in degrees for anomaly ``kappa`` from apogee."""
    m = ZIJ_MODELS[model] if isinstance(model, str) else model
    k = norm360(anomaly_deg) * DEG2RAD
    if m.equation_method == "sine":
        # Indo-Islamic method of sines: q(k) = -q_max * sin(k)
        return -m.max_solar_eq_deg * math.sin(k)
    # Exact Ptolemaic eccentric equation: -atan2(e sin k, 60 + e cos k)
    e = m.eccentricity_r60
    return -math.atan2(e * math.sin(k), 60.0 + e * math.cos(k)) * RAD2DEG


def zij_declination(lon_deg: float, obliquity_deg: float) -> float:
    """Exact solar declination ``asin(sin(lon) * sin(eps))`` in degrees."""
    val = math.sin(norm360(lon_deg) * DEG2RAD) * math.sin(obliquity_deg * DEG2RAD)
    val = max(-1.0, min(1.0, val))
    return math.asin(val) * RAD2DEG


def zij_solar_position(jd_ut: float, model: ZijModel | str = "ptolemy_almagest") -> ZijSolarResult:
    """Compute solar longitude, equation, and declination under a historical *zij* model."""
    m = ZIJ_MODELS[model] if isinstance(model, str) else model
    # Convert JD UT to local mean time at the zij's prime meridian
    jd_local = jd_ut + m.meridian_east_deg / 360.0
    dt = jd_local - m.epoch_jd_noon

    mean_lon = norm360(m.mean_sun_epoch_deg + dt * m.mean_sun_daily_deg)
    apogee = norm360(m.solar_apogee_epoch_deg + dt * m.apogee_precession_deg_per_day)
    if m.trepidation_amp_deg > 0.0:
        # Alfonsine 8th-sphere trepidation increment relative to epoch
        yr_now = 2000.0 + (jd_ut - 2451545.0) / 365.25
        yr_ep = 2000.0 + (m.epoch_jd_noon - 2451545.0) / 365.25
        trep_now = m.trepidation_amp_deg * math.sin(
            2.0 * math.pi * (yr_now - m.trepidation_zero_year) / m.trepidation_period_yr
        )
        trep_ep = m.trepidation_amp_deg * math.sin(
            2.0 * math.pi * (yr_ep - m.trepidation_zero_year) / m.trepidation_period_yr
        )
        apogee = norm360(apogee + (trep_now - trep_ep))

    anomaly = norm360(mean_lon - apogee)
    eq = zij_solar_equation(anomaly, m)
    displaced = (eq + m.displacement_deg) if m.displacement_deg > 0.0 else None
    true_lon = norm360(mean_lon + eq)
    dec = zij_declination(true_lon, m.obliquity_deg)

    return ZijSolarResult(
        model_key=m.key,
        model_name=m.name,
        jd_ut=jd_ut,
        mean_lon_deg=mean_lon,
        apogee_deg=apogee,
        anomaly_deg=anomaly,
        equation_deg=eq,
        displaced_equation_deg=displaced,
        true_lon_deg=true_lon,
        declination_deg=dec,
        frame=m.frame,
    )


def compare_zij_solar(jd_ut: float, reference_sky_lon: float | None = None) -> list[dict]:
    """Compare solar longitude across all six historical *zij* models at ``jd_ut``."""
    rows: list[dict] = []
    for key, model in ZIJ_MODELS.items():
        res = zij_solar_position(jd_ut, model)
        d = res.to_dict()
        if reference_sky_lon is not None:
            d["diff_vs_sky_deg"] = round(signed_diff(res.true_lon_deg, reference_sky_lon), 4)
        rows.append(d)
    if reference_sky_lon is not None:
        rows.sort(key=lambda r: abs(r["diff_vs_sky_deg"]))
    return rows


def gaurico_precession_1530(ptolemy_star_lon_deg: float) -> float:
    """Apply Luca Gaurico's AD 1530 Ptolemaic star-catalogue increment (+19°50′; Juste 2026 C.1.25)."""
    return norm360(ptolemy_star_lon_deg + s60(19, 50))


# ---------------------------------------------------------------------------
# Benno van Dalen Tabular Analysis: LNEC, LSQ & 3-Class Error Taxonomy
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TableResidualRow:
    argument_deg: float
    text_value_deg: float
    model_value_deg: float
    residual_arcmin: float
    error_class: str  # "exact", "rounding", "computational", "scribal"


@dataclass(frozen=True)
class ObliquityFitReport:
    """Parameter-cracking result for a manuscript solar declination table."""

    n_entries: int
    quantum_arcmin: float
    lsq_obliquity_deg: float
    lnec_obliquity_deg: float
    lnec_exact_count: int
    lnec_error_count: int
    rms_arcmin: float
    counts_by_class: dict[str, int]
    nearest_zij_models: tuple[tuple[str, str, float, int], ...]  # (key, sexag, abs_diff_arcmin, exact_matches)
    rows: tuple[TableResidualRow, ...]

    def to_dict(self) -> dict:
        return {
            "n_entries": self.n_entries,
            "quantum_arcmin": self.quantum_arcmin,
            "lsq_obliquity_deg": round(self.lsq_obliquity_deg, 5),
            "lsq_obliquity_sexag": format_sexagesimal(self.lsq_obliquity_deg, places=2),
            "lnec_obliquity_deg": round(self.lnec_obliquity_deg, 5),
            "lnec_obliquity_sexag": format_sexagesimal(self.lnec_obliquity_deg, places=2),
            "lnec_exact_count": self.lnec_exact_count,
            "lnec_error_count": self.lnec_error_count,
            "rms_arcmin": round(self.rms_arcmin, 4),
            "counts_by_class": dict(self.counts_by_class),
            "nearest_zij_models": [
                {"key": k, "obliquity_sexag": s, "diff_arcmin": round(d, 3), "exact_matches": cnt}
                for k, s, d, cnt in self.nearest_zij_models
            ],
        }


def classify_table_residual(
    residual_arcmin: float,
    quantum_arcmin: float = 1.0,
    scribal_threshold_arcmin: float = 15.0,
) -> str:
    """Classify a single table discrepancy into van Dalen's 3-class taxonomy.

    - ``exact``         : within half a rounding quantum (``|Δ| <= 0.55 * q``)
    - ``rounding``      : off by ~1 rounding unit (``0.55 * q < |Δ| <= 1.55 * q``)
    - ``computational`` : systematic interpolation / table-algorithm error
    - ``scribal``       : large isolated manuscript corruption (``|Δ| > scribal_threshold_arcmin``)
    """
    a = abs(residual_arcmin)
    if a <= 0.55 * quantum_arcmin:
        return "exact"
    if a <= 1.55 * quantum_arcmin:
        return "rounding"
    if a <= scribal_threshold_arcmin:
        return "computational"
    return "scribal"


def fit_obliquity_from_declinations(
    entries: Sequence[tuple[float, float]],
    quantum_arcmin: float = 1.0,
    eps_min_deg: float = 23.25,
    eps_max_deg: float = 24.05,
    step_arcsec: float = 10.0,
) -> ObliquityFitReport:
    """Crack the underlying obliquity ``epsilon`` from a transcribed declination table.

    Implements both standard Least-Squares (LSQ) and Benno van Dalen's
    **LNEC (Least Number of Errors Criterion)**, which counts entries matching
    rounded ``asin(sin(lam)*sin(eps))`` at ``quantum_arcmin`` and is immune to
    large scribal copyist typos that skew LSQ.
    """
    if len(entries) < 2:
        raise ValueError("Provide at least 2 (longitude_deg, declination_deg) entries.")
    if quantum_arcmin <= 0:
        raise ValueError(f"quantum_arcmin must be > 0, got {quantum_arcmin}")

    q_deg = quantum_arcmin / 60.0
    step_deg = step_arcsec / 3600.0
    n_steps = max(2, int(round((eps_max_deg - eps_min_deg) / step_deg)))

    def eval_eps(eps: float) -> tuple[int, float]:
        err_cnt = 0
        ss = 0.0
        for lam, text_dec in entries:
            pred = zij_declination(lam, eps)
            pred_rounded = round(pred / q_deg) * q_deg
            diff = text_dec - pred
            ss += diff * diff
            if abs(text_dec - pred_rounded) > 0.55 * q_deg:
                err_cnt += 1
        return err_cnt, ss

    # Grid search over [eps_min_deg, eps_max_deg]
    best_lsq_eps = eps_min_deg
    best_lsq_ss = 1e18
    best_lnec_err = len(entries) + 1
    lnec_candidates: list[tuple[float, float]] = []

    for i in range(n_steps + 1):
        eps = eps_min_deg + i * step_deg
        err_cnt, ss = eval_eps(eps)
        if ss < best_lsq_ss:
            best_lsq_ss = ss
            best_lsq_eps = eps
        if err_cnt < best_lnec_err:
            best_lnec_err = err_cnt
            lnec_candidates = [(eps, ss)]
        elif err_cnt == best_lnec_err:
            lnec_candidates.append((eps, ss))

    # Among tied minimum-error candidates, take the median-center / trimmed-residual winner
    lnec_eps = lnec_candidates[len(lnec_candidates) // 2][0]

    rows: list[TableResidualRow] = []
    counts = {"exact": 0, "rounding": 0, "computational": 0, "scribal": 0}
    sq_sum_arcmin = 0.0
    for lam, text_dec in entries:
        pred = zij_declination(lam, lnec_eps)
        res_arcmin = (text_dec - pred) * 60.0
        cls = classify_table_residual(res_arcmin, quantum_arcmin=quantum_arcmin)
        counts[cls] += 1
        sq_sum_arcmin += res_arcmin * res_arcmin
        rows.append(
            TableResidualRow(
                argument_deg=lam,
                text_value_deg=text_dec,
                model_value_deg=pred,
                residual_arcmin=res_arcmin,
                error_class=cls,
            )
        )

    # Rank canonical zij obliquities
    zij_ranks: list[tuple[str, str, float, int]] = []
    seen_eps: set[str] = set()
    for key, m in ZIJ_MODELS.items():
        if m.obliquity_sexag in seen_eps:
            continue
        seen_eps.add(m.obliquity_sexag)
        err_cnt, _ = eval_eps(m.obliquity_deg)
        exact_cnt = len(entries) - err_cnt
        diff_arcmin = abs(m.obliquity_deg - lnec_eps) * 60.0
        zij_ranks.append((key, m.obliquity_sexag, diff_arcmin, exact_cnt))
    zij_ranks.sort(key=lambda t: (-t[3], t[2]))

    return ObliquityFitReport(
        n_entries=len(entries),
        quantum_arcmin=quantum_arcmin,
        lsq_obliquity_deg=best_lsq_eps,
        lnec_obliquity_deg=lnec_eps,
        lnec_exact_count=len(entries) - best_lnec_err,
        lnec_error_count=best_lnec_err,
        rms_arcmin=math.sqrt(sq_sum_arcmin / len(entries)),
        counts_by_class=counts,
        nearest_zij_models=tuple(zij_ranks),
        rows=tuple(rows),
    )


@dataclass(frozen=True)
class SolarEquationFitReport:
    """Parameter-cracking result for a manuscript solar-equation table."""

    n_entries: int
    detected_displacement_deg: float
    best_method: str  # "eccentric" or "sine"
    lnec_max_eq_deg: float
    lnec_exact_count: int
    lnec_error_count: int
    counts_by_class: dict[str, int]
    nearest_zij_models: tuple[tuple[str, str, float], ...]  # (key, max_eq_sexag, diff_arcmin)
    rows: tuple[TableResidualRow, ...]


def fit_solar_equation_table(
    entries: Sequence[tuple[float, float]],
    quantum_arcmin: float = 1.0,
) -> SolarEquationFitReport:
    """Crack max solar equation, method (eccentric vs. sine), and positive displacement.

    Accepts ``(anomaly_deg, table_value_deg)`` pairs where ``table_value_deg``
    may be signed (``-q_max .. +q_max``) or positively displaced (``0 .. 2*q_max``,
    as in Kushyar's *Jami Zij* and the *Zij-i Ilkhani* / Byzantine *Paradosis*).
    """
    if len(entries) < 3:
        raise ValueError("Provide at least 3 (anomaly_deg, value_deg) entries.")
    q_deg = quantum_arcmin / 60.0
    vals = [v for _, v in entries]
    # Detect positive displacement when all entries are non-negative and span > 1 deg
    min_v, max_v = min(vals), max(vals)
    disp = 0.0
    if min_v >= -0.05 and max_v > 2.8:
        disp = 0.5 * (min_v + max_v)
    centered = [(k, v - disp) for k, v in entries]

    best_overall: tuple[int, float, str, float] | None = None  # (err_cnt, ss, method, qmax)
    for method in ("eccentric", "sine"):
        # Search q_max from 1.5° to 2.6° in 10" steps
        for step in range(0, int(round((2.6 - 1.5) * 360)) + 1):
            qmax = 1.5 + step / 360.0
            e_r60 = 60.0 * math.sin(qmax * DEG2RAD)
            err_cnt = 0
            ss = 0.0
            for k_deg, y in centered:
                kr = norm360(k_deg) * DEG2RAD
                if method == "sine":
                    pred = -qmax * math.sin(kr)
                else:
                    pred = -math.atan2(e_r60 * math.sin(kr), 60.0 + e_r60 * math.cos(kr)) * RAD2DEG
                # Support both sign conventions (negative for 0..180 or positive magnitude)
                if abs(y - pred) > abs(y + pred):
                    pred = -pred
                pred_r = round(pred / q_deg) * q_deg
                d = y - pred
                ss += d * d
                if abs(y - pred_r) > 0.55 * q_deg:
                    err_cnt += 1
            cand = (err_cnt, ss, method, qmax)
            if best_overall is None or (cand[0], cand[1]) < (best_overall[0], best_overall[1]):
                best_overall = cand

    assert best_overall is not None
    err_cnt, _, best_method, best_qmax = best_overall
    e_r60 = 60.0 * math.sin(best_qmax * DEG2RAD)

    rows: list[TableResidualRow] = []
    counts = {"exact": 0, "rounding": 0, "computational": 0, "scribal": 0}
    for k_deg, orig_v in entries:
        y = orig_v - disp
        kr = norm360(k_deg) * DEG2RAD
        pred = (
            -best_qmax * math.sin(kr)
            if best_method == "sine"
            else -math.atan2(e_r60 * math.sin(kr), 60.0 + e_r60 * math.cos(kr)) * RAD2DEG
        )
        if abs(y - pred) > abs(y + pred):
            pred = -pred
        res_arcmin = (y - pred) * 60.0
        cls = classify_table_residual(res_arcmin, quantum_arcmin=quantum_arcmin)
        counts[cls] += 1
        rows.append(
            TableResidualRow(
                argument_deg=k_deg,
                text_value_deg=orig_v,
                model_value_deg=pred + disp,
                residual_arcmin=res_arcmin,
                error_class=cls,
            )
        )

    ranks = [
        (key, format_sexagesimal(m.max_solar_eq_deg, places=2), abs(m.max_solar_eq_deg - best_qmax) * 60.0)
        for key, m in ZIJ_MODELS.items()
    ]
    ranks.sort(key=lambda t: t[2])

    return SolarEquationFitReport(
        n_entries=len(entries),
        detected_displacement_deg=disp,
        best_method=best_method,
        lnec_max_eq_deg=best_qmax,
        lnec_exact_count=len(entries) - err_cnt,
        lnec_error_count=err_cnt,
        counts_by_class=counts,
        nearest_zij_models=tuple(ranks),
        rows=tuple(rows),
    )


# ---------------------------------------------------------------------------
# Byzantine-Greek / Perso-Arabic Zij Column Glossary (Bardi 2018, pp. 77–78)
# ---------------------------------------------------------------------------

BYZANTINE_PERSIAN_GLOSSARY: tuple[dict[str, str], ...] = (
    {"greek": "ἀλμανσοῦντα", "arabic_persian": "al-mabsūṭa", "meaning": "collected / single-year mean motion table"},
    {"greek": "ἀλουασάτ", "arabic_persian": "al-wasaṭ", "meaning": "mean longitude / mean motion"},
    {"greek": "ἀλουασὰτ μουαδάλ", "arabic_persian": "al-wasaṭ al-muʿaddal", "meaning": "adjusted / equated mean motion"},
    {"greek": "αὔτζ", "arabic_persian": "awj", "meaning": "apogee"},
    {"greek": "μαρκάζ", "arabic_persian": "markaz", "meaning": "centrum (argument from apogee)"},
    {"greek": "χασσά", "arabic_persian": "ḥiṣṣa", "meaning": "anomaly (epicyclic argument)"},
    {"greek": "ταδὶλ ἀουάλ", "arabic_persian": "taʿdīl awwal", "meaning": "first equation (equation of center)"},
    {"greek": "ταδὶλ ἀχήρ", "arabic_persian": "taʿdīl al-ākhir", "meaning": "second equation (equation of anomaly)"},
    {"greek": "δακάϊκ ἀλνισπά", "arabic_persian": "daqāʾiq al-nisba", "meaning": "proportional minutes (interpolation factor)"},
    {"greek": "τακουήμ", "arabic_persian": "taqwīm", "meaning": "true longitude / ephemeris"},
    {"greek": "μπουχτ", "arabic_persian": "buht", "meaning": "true daily velocity"},
    {"greek": "ἀρτζ", "arabic_persian": "ʿarḍ", "meaning": "celestial latitude"},
    {"greek": "μέϊλ", "arabic_persian": "mayl", "meaning": "solar declination"},
    {"greek": "ματάλε", "arabic_persian": "maṭāliʿ", "meaning": "ascensions (right / oblique)"},
    {"greek": "ἰκτιλάφ", "arabic_persian": "ikhtilāf", "meaning": "parallax / discrepancy"},
    {"greek": "ἰτζτιμά", "arabic_persian": "ijtimāʿ", "meaning": "conjunction (new moon / syzygy)"},
    {"greek": "ἰστικπάλ", "arabic_persian": "istiqbāl", "meaning": "opposition (full moon)"},
    {"greek": "τζαζάϊρ χαλιδάτ", "arabic_persian": "jazāʾir khālidāt", "meaning": "Fortunate Isles (prime meridian 0°)"},
    {"greek": "Τυβήνη", "arabic_persian": "Dvin / Tabrīz (72° E)", "meaning": "Paradosis reference meridian (72° E of Fortunate Isles)"},
    {"greek": "ζήτζ", "arabic_persian": "zīj", "meaning": "astronomical handbook with numerical tables"},
)
