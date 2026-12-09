"""Iatromathematics, pharmacological degree calculus, and Graeco-Arabic corpuscular balances.

Four historically grounded modules bridging Renaissance medical astrology (Bologna and Padua),
Abbasid mathematical pharmacology, and Graeco-Arabic alchemical theory:

1. **Giovanni Antonio Magini (1607) 16-Point Anomalistic Lunar *Dies Critici* vs. Galen's
   Medicinal Month** (:func:`compute_magini_dies_critici`, :func:`compare_perigee_apogee_crises`,
   :data:`MAGINI_1607_BENCHMARKS`):
   - In *De astrologica ratione, ac usu dierum criticorum, seu decretoriorum* (Venice, 1607),
     Bologna mathematics professor Giovanni Antonio Magini divides the 360-degree lunar circuit
     from illness onset (*decumbiture*, ``jd_onset``) into 16 stations spaced by 22°30′
     (``22.5°``): four radical/judicial crises (``90°, 180°, 270°, 360°``), four indicative
     stations (``45°, 135°, 225°, 315°``), and eight intercident/empty semi-octile stations
     (``22.5°, 67.5°, ..., 337.5°``).
   - Uses exact root bisection over true anomalistic lunar motion (``sidera.ephem``, varying
     from ~11.8°/day at apogee to ~15.2°/day at perigee) to locate each station to ``< 1e-9°``,
     comparing true arrival times against (a) mean lunar motion (``13.176358°/day``), (b)
     Galen's *De diebus decretoriis* III.9 "Medicinal Month" (``26d 22h 00m`` = mean of
     ``27d 8h`` zodiacal and ``26d 12h`` illumination months as tabulated in Magini 1607
     ff. 32r-33r, together with the ``26d 22h 30m`` illumination variant), and (c) synodic
     Sun-Moon elongation (``Δ(λ_moon - λ_sun) = k * 22.5°``).
   - Demonstrates Magini's astronomical explanation for why Hippocratic crises shift from
     day 6 to day 7 or day 8 (a 24-32+ hour spread between lunar perigee and apogee), and
     verifies four 300-DPI primary benchmarks from Magini (1607), ff. 34r, 34v, 91r-v, and
     93r-v.

2. **Yaʿqūb ibn Isḥāq al-Kindī's Geometric Compound-Degree Pharmacology**
   (*Risāla fī maʿrifat quwā al-adwiya al-murakkaba* / Gerard of Cremona, *De medicinarum
   compositarum gradibus* [*Quia primos*]; :func:`alkindi_ratio_from_degree`,
   :func:`alkindi_degree_from_parts`, :func:`alkindi_compound_mixture`):
   - Exact ``2^k`` geometric proportion law: Temperate ``1:1`` (``2^0``), 1st degree ``2:1``,
     2nd degree ``4:1``, 3rd degree ``8:1``, 4th degree ``16:1``, with scholastic ``inizio /
     medio / fine`` fractional subdivisions and exact ``Fraction`` multi-simple compounding
     ``(∑ w_i h_i, ∑ w_i c_i) -> log2(H / C)``.

3. **Jābirian *Mīzān al-Ḥurūf* ("Balance of Letters", ``1 : 3 : 5 : 8`` = ``17``-Part
   Corpuscular Analysis)** (:data:`JABIR_ELEMENTAL_LETTERS`, :func:`analyze_mizan_word`):
   - Partitions the 28 canonical Eastern Arabic *abjad* letters sequentially modulo 4 into the
     four primary qualities (*ṭabāʾiʿ*) under both Paul Kraus's canonical *Kitāb al-Aḥjār*
     cycle (``ʾ = Hot, b = Cold, j = Dry, d = Moist``) and the elemental cycle
     (``Hot, Dry, Cold, Moist``), weighted across the four ranks (*marātib*: ``1, 3, 5, 8``
     parts, summing to the canonical base ``17`` of the 3x3 *budūḥ* gnomon).
   - Decomposes Arabic substance roots into manifest (*ẓāhir*) and latent (*bāṭin* complement
     to ``17``) elemental balances with exact rational conservation.

4. **Classical Iatromathematical *Melothesia*, Planetary Humors, and *Phlebotomia* Safety**
   (:func:`zodiacal_melothesia`, :func:`planetary_humors`, :func:`phlebotomy_safety_audit`):
   - Canonical head-to-foot zodiacal anatomy (Manilius *Astronomica* IV.701-709; Ptolemy
     *Tetrabiblos* III.12; Magini 1607 Book II, Cap. II, ff. 44v-45r) and planetary organ and
     humoral rulerships, paired with the Renaissance bloodletting (*phlebotomia*) safety audit
     from Pseudo-Ptolemy *Centiloquium* Aph. 20 and Magini 1607 Book II, Cap. XXVII
     (ff. 76v-77v).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Mapping, Optional, Sequence, Union

from .abjad import ABJAD_TENS, ABJAD_UNITS  # noqa: F401  (shared Arabic abjad lineage)
from .core import SIGNS, SIGNS_SHORT, SIGN_GLYPHS, format_lon, norm360, sign_index, sign_name, signed_diff
from .ephem import SEVEN_CLASSICAL, format_jd, julday, planet_state

# ---------------------------------------------------------------------------
# Pillar 1: Magini (1607) 16-Point Anomalistic Lunar Dies Critici
# ---------------------------------------------------------------------------

MEAN_LUNAR_RATE_DEG_PER_DAY: float = 13.176358
"""Mean sidereal/tropical lunar daily motion in degrees/day (360° / 27.321662d)."""

MEAN_TROPICAL_MONTH_DAYS: float = 27.321582241
"""Mean tropical lunar month in days."""

MEAN_SYNODIC_MONTH_DAYS: float = 29.530588853
"""Mean synodic lunation (new moon to new moon) in days."""

MEAN_ANOMALISTIC_MONTH_DAYS: float = 27.55454988
"""Mean anomalistic lunar month (perigee to perigee) in days."""

GALEN_ZODIACAL_MONTH_DAYS: Fraction = Fraction(82, 3)
"""Galen's zodiacal/peragration month: 27d 8h = 27 + 1/3 days (Magini 1607, f. 31v)."""

GALEN_ILLUMINATION_MONTH_DAYS: Fraction = Fraction(53, 2)
"""Galen's illumination month (*mensis illuminationis*): 26d 12h = 26.5 days (Magini 1607, f. 31v)."""

GALEN_ILLUMINATION_MONTH_ALT_DAYS: Fraction = Fraction(637, 24)
"""Alternative illumination month estimate: 26d 13h = 637/24 days."""

GALEN_MEDICINAL_MONTH_EXACT: Fraction = (GALEN_ZODIACAL_MONTH_DAYS + GALEN_ILLUMINATION_MONTH_DAYS) / 2
"""Galen's canonical Medicinal Month (*De diebus decretoriis* III.9; Magini 1607 ff. 32r-33r):
average of 27d 8h and 26d 12h = 323/12 days = 26d 22h 00m (four hebdomadae of 6d 17h 30m)."""

GALEN_MEDICINAL_MONTH_DAYS: float = float(GALEN_MEDICINAL_MONTH_EXACT)
"""Galen's canonical Medicinal Month in decimal days (26.9166666667 d = 26d 22h 00m)."""

GALEN_MEDICINAL_MONTH_26D22H30M_EXACT: Fraction = (
    GALEN_ZODIACAL_MONTH_DAYS + GALEN_ILLUMINATION_MONTH_ALT_DAYS
) / 2
"""Galenic Medicinal Month illumination-26d13h variant: average of 27d 8h and 26d 13h = 1293/48 d = 26d 22h 30m."""

GALEN_MEDICINAL_MONTH_26D22H30M_DAYS: float = float(GALEN_MEDICINAL_MONTH_26D22H30M_EXACT)
"""Galenic Medicinal Month 26d 22h 30m variant in decimal days (26.9375 d)."""

GALEN_HEBDOMADA_EXACT: Fraction = GALEN_MEDICINAL_MONTH_EXACT / 4
"""Galen's medicinal week (*hebdomada medicinalis*): 323/48 days = 6d 17h 30m
(= 6 + 1/2 + 1/5 + 1/60 + 1/120 + 1/240 d = 6 + 1/2 + 1/6 + 1/24 + 1/48 d; Magini 1607 f. 32r)."""

_BENEFICS: frozenset[str] = frozenset({"Jupiter", "Venus"})
_MALEFICS: frozenset[str] = frozenset({"Saturn", "Mars"})
_PTOLEMAIC_ASPECTS: dict[int, str] = {
    0: "conjunction",
    60: "sextile",
    90: "square",
    120: "trine",
    180: "opposition",
}

MAGINI_16_STATIONS: tuple[dict[str, object], ...] = (
    {"index": 1, "arc_deg": 22.5, "kind": "intercident", "latin": "Intercidens I (semi-octilis)", "nominal_day": 1.7},
    {"index": 2, "arc_deg": 45.0, "kind": "indicative", "latin": "Semitetragonus I sinister (Indicativus I)", "nominal_day": 3.5},
    {"index": 3, "arc_deg": 67.5, "kind": "intercident", "latin": "Intercidens II (tri-semi-octilis)", "nominal_day": 5.1},
    {"index": 4, "arc_deg": 90.0, "kind": "radical", "latin": "Tetragonus sinister (Decretorius I)", "nominal_day": 7.0},
    {"index": 5, "arc_deg": 112.5, "kind": "intercident", "latin": "Intercidens III", "nominal_day": 8.5},
    {"index": 6, "arc_deg": 135.0, "kind": "indicative", "latin": "Semitetragonus II sinister (Indicativus II)", "nominal_day": 10.5},
    {"index": 7, "arc_deg": 157.5, "kind": "intercident", "latin": "Intercidens IV", "nominal_day": 12.0},
    {"index": 8, "arc_deg": 180.0, "kind": "radical", "latin": "Diameter seu oppositus (Decretorius II)", "nominal_day": 14.0},
    {"index": 9, "arc_deg": 202.5, "kind": "intercident", "latin": "Intercidens V", "nominal_day": 15.4},
    {"index": 10, "arc_deg": 225.0, "kind": "indicative", "latin": "Semitetragonus I dexter (Indicativus III)", "nominal_day": 17.5},
    {"index": 11, "arc_deg": 247.5, "kind": "intercident", "latin": "Intercidens VI", "nominal_day": 18.8},
    {"index": 12, "arc_deg": 270.0, "kind": "radical", "latin": "Tetragonus dexter (Decretorius III)", "nominal_day": 20.5},
    {"index": 13, "arc_deg": 292.5, "kind": "intercident", "latin": "Intercidens VII", "nominal_day": 22.2},
    {"index": 14, "arc_deg": 315.0, "kind": "indicative", "latin": "Semitetragonus II dexter (Indicativus IV)", "nominal_day": 24.0},
    {"index": 15, "arc_deg": 337.5, "kind": "intercident", "latin": "Intercidens VIII", "nominal_day": 25.6},
    {"index": 16, "arc_deg": 360.0, "kind": "radical", "latin": "Reditus ad Epocham (Decretorius IV)", "nominal_day": 27.3},
)


@dataclass(frozen=True)
class GalenMedicinalDay:
    """One row of Galen's 28-day Medicinal Month table (Magini 1607, Book I, f. 33r)."""

    medicinal_day: int
    hebdomada: int
    exact_days: Fraction
    days_int: int
    hours_int: int
    minutes_int: int
    decimal_days: float

    def to_dict(self) -> dict[str, object]:
        return {
            "medicinal_day": self.medicinal_day,
            "hebdomada": self.hebdomada,
            "exact_days": f"{self.exact_days.numerator}/{self.exact_days.denominator}",
            "days_int": self.days_int,
            "hours_int": self.hours_int,
            "minutes_int": self.minutes_int,
            "decimal_days": round(self.decimal_days, 6),
        }


def galen_medicinal_month_table() -> tuple[GalenMedicinalDay, ...]:
    """Reproduce all 28 rows of Magini (1607), Book I, f. 33r (PDF p. 94) for Galen's Medicinal Month.

    Each medicinal day equals ``(26d 22h 00m) / 28 = 323 / 336`` days (``23h 04m 17.14s``);
    four hebdomadae end at ``6d 17h 30m``, ``13d 11h 00m``, ``20d 04h 30m``, and ``26d 22h 00m``.
    """
    rows: list[GalenMedicinalDay] = []
    step = GALEN_MEDICINAL_MONTH_EXACT / 28
    for n in range(1, 29):
        val = step * n
        total_min = int(round(float(val) * 1440.0))
        d_int, rem = divmod(total_min, 1440)
        h_int, m_int = divmod(rem, 60)
        rows.append(
            GalenMedicinalDay(
                medicinal_day=n,
                hebdomada=(n - 1) // 7 + 1,
                exact_days=val,
                days_int=d_int,
                hours_int=h_int,
                minutes_int=m_int,
                decimal_days=float(val),
            )
        )
    return tuple(rows)


@dataclass(frozen=True)
class AspectContact:
    """A Ptolemaic lunar aspect contact to a transiting, radical, or natal planet."""

    target_planet: str
    aspect: str
    exact_angle_deg: int
    orb_deg: float
    nature: str  # "benefic" | "malefic" | "neutral"
    reference: str  # "transit" | "radical" | "natal"

    def to_dict(self) -> dict[str, object]:
        return {
            "target_planet": self.target_planet,
            "aspect": self.aspect,
            "exact_angle_deg": self.exact_angle_deg,
            "orb_deg": round(self.orb_deg, 4),
            "nature": self.nature,
            "reference": self.reference,
        }


def _planet_nature(planet: str) -> str:
    if planet in _BENEFICS:
        return "benefic"
    if planet in _MALEFICS:
        return "malefic"
    return "neutral"


def _moon_aspects_against(
    moon_lon: float,
    targets: Mapping[str, float],
    orb_deg: float,
    reference: str,
) -> tuple[AspectContact, ...]:
    contacts: list[AspectContact] = []
    for planet, plon in targets.items():
        if planet == "Moon" and reference == "transit":
            continue
        sep = abs(signed_diff(moon_lon, plon))
        for ang, name in _PTOLEMAIC_ASPECTS.items():
            orb = abs(sep - ang)
            if orb <= orb_deg:
                contacts.append(
                    AspectContact(
                        target_planet=planet,
                        aspect=name,
                        exact_angle_deg=ang,
                        orb_deg=orb,
                        nature=_planet_nature(planet),
                        reference=reference,
                    )
                )
    contacts.sort(key=lambda c: c.orb_deg)
    return tuple(contacts)


def _anomaly_regime(moon_speed_deg_per_day: float) -> str:
    if moon_speed_deg_per_day >= 13.8:
        return "perigee_fast"
    if moon_speed_deg_per_day <= 12.6:
        return "apogee_slow"
    return "mean"


def _solve_unwrapped_lunar_arcs(
    jd_onset: float,
    target_arcs: Sequence[float],
    *,
    synodic: bool = False,
) -> tuple[list[float], list[float]]:
    """Find exact root-bisected JDs where unwrapped Δλ_moon (or synodic Δ(λ_moon - λ_sun)) hits target_arcs.

    Returns ``(jds, residuals_deg)`` in the same order as ``target_arcs`` (assumed sorted positive).
    """
    def _angle(t: float) -> float:
        m = planet_state(t, "Moon").lon
        if not synodic:
            return m
        s = planet_state(t, "Sun").lon
        return norm360(m - s)

    t_prev = jd_onset
    a0 = _angle(jd_onset)
    a_prev = a0
    acc = 0.0
    step_days = 0.25
    jds: list[float] = []
    residuals: list[float] = []

    for target in target_arcs:
        while acc < target - 1e-12:
            t_next = t_prev + step_days
            a_next = _angle(t_next)
            d_step = signed_diff(a_next, a_prev)
            if d_step < 0.0:
                d_step += 360.0
            if acc + d_step >= target:
                rem = target - acc
                lo, hi = t_prev, t_next
                for _ in range(64):
                    mid = 0.5 * (lo + hi)
                    a_mid = _angle(mid)
                    d_mid = signed_diff(a_mid, a_prev)
                    if d_mid < rem:
                        lo = mid
                    else:
                        hi = mid
                    if hi - lo < 1e-12:
                        break
                t_hit = 0.5 * (lo + hi)
                a_hit = _angle(t_hit)
                hit_arc = acc + signed_diff(a_hit, a_prev)
                jds.append(t_hit)
                residuals.append(signed_diff(a_hit, norm360(a0 + target)))
                # Advance cursor to t_hit so the next station continues cleanly
                t_prev = t_hit
                a_prev = a_hit
                acc = hit_arc
                break
            acc += d_step
            t_prev = t_next
            a_prev = a_next
    return jds, residuals


@dataclass(frozen=True)
class MaginiCriticalStation:
    """One of Magini's 16 lunar stations spaced by 22°30′ from decumbiture onset."""

    index: int  # 1..16
    arc_deg: float  # 22.5 .. 360.0
    kind: str  # "radical" | "indicative" | "intercident"
    latin_label: str
    jd_true: float
    date_local: str
    days_true: float
    moon_lon: float
    moon_lon_formatted: str
    moon_speed_deg_per_day: float
    anomaly_regime: str
    angular_residual_deg: float
    jd_mean: float
    days_mean: float
    shift_vs_mean_hours: float
    days_galen: float
    shift_vs_galen_hours: float
    days_galen_26d22h30m: float
    shift_vs_galen_26d22h30m_hours: float
    jd_synodic: float
    days_synodic: float
    synodic_minus_true_hours: float
    transit_aspects: tuple[AspectContact, ...]
    radical_aspects: tuple[AspectContact, ...]
    natal_aspects: tuple[AspectContact, ...]
    benefic_count: int
    malefic_count: int
    concourse_tally: int
    clinical_verdict: str

    def to_dict(self) -> dict[str, object]:
        return {
            "index": self.index,
            "arc_deg": self.arc_deg,
            "kind": self.kind,
            "latin_label": self.latin_label,
            "jd_true": round(self.jd_true, 8),
            "date_local": self.date_local,
            "days_true": round(self.days_true, 6),
            "moon_lon": round(self.moon_lon, 6),
            "moon_lon_formatted": self.moon_lon_formatted,
            "moon_speed_deg_per_day": round(self.moon_speed_deg_per_day, 5),
            "anomaly_regime": self.anomaly_regime,
            "angular_residual_deg": self.angular_residual_deg,
            "jd_mean": round(self.jd_mean, 8),
            "days_mean": round(self.days_mean, 6),
            "shift_vs_mean_hours": round(self.shift_vs_mean_hours, 4),
            "days_galen": round(self.days_galen, 6),
            "shift_vs_galen_hours": round(self.shift_vs_galen_hours, 4),
            "days_galen_26d22h30m": round(self.days_galen_26d22h30m, 6),
            "shift_vs_galen_26d22h30m_hours": round(self.shift_vs_galen_26d22h30m_hours, 4),
            "jd_synodic": round(self.jd_synodic, 8),
            "days_synodic": round(self.days_synodic, 6),
            "synodic_minus_true_hours": round(self.synodic_minus_true_hours, 4),
            "transit_aspects": [a.to_dict() for a in self.transit_aspects],
            "radical_aspects": [a.to_dict() for a in self.radical_aspects],
            "natal_aspects": [a.to_dict() for a in self.natal_aspects],
            "benefic_count": self.benefic_count,
            "malefic_count": self.malefic_count,
            "concourse_tally": self.concourse_tally,
            "clinical_verdict": self.clinical_verdict,
        }


@dataclass(frozen=True)
class MaginiCriticalSchedule:
    """Complete 16-station Magini (1607) anomalistic critical-day schedule for one decumbiture."""

    jd_onset: float
    date_onset_local: str
    moon_lon_onset: float
    moon_lon_onset_formatted: str
    sun_lon_onset: float
    moon_speed_onset: float
    onset_anomaly_regime: str
    galen_month_days: float
    galen_month_26d22h30m_days: float
    stations: tuple[MaginiCriticalStation, ...]
    first_quarter_days: float
    first_quarter_shift_vs_mean_hours: float
    first_quarter_shift_vs_galen_hours: float
    first_quarter_shift_vs_7d_hours: float
    opposition_days: float
    opposition_shift_vs_14d_hours: float
    third_quarter_days: float
    return_days: float
    synodic_return_days: float
    max_abs_shift_vs_mean_hours: float

    def to_dict(self) -> dict[str, object]:
        return {
            "jd_onset": round(self.jd_onset, 8),
            "date_onset_local": self.date_onset_local,
            "moon_lon_onset": round(self.moon_lon_onset, 6),
            "moon_lon_onset_formatted": self.moon_lon_onset_formatted,
            "sun_lon_onset": round(self.sun_lon_onset, 6),
            "moon_speed_onset": round(self.moon_speed_onset, 5),
            "onset_anomaly_regime": self.onset_anomaly_regime,
            "galen_month_days": round(self.galen_month_days, 6),
            "galen_month_26d22h30m_days": round(self.galen_month_26d22h30m_days, 6),
            "first_quarter_days": round(self.first_quarter_days, 6),
            "first_quarter_shift_vs_mean_hours": round(self.first_quarter_shift_vs_mean_hours, 4),
            "first_quarter_shift_vs_galen_hours": round(self.first_quarter_shift_vs_galen_hours, 4),
            "first_quarter_shift_vs_7d_hours": round(self.first_quarter_shift_vs_7d_hours, 4),
            "opposition_days": round(self.opposition_days, 6),
            "opposition_shift_vs_14d_hours": round(self.opposition_shift_vs_14d_hours, 4),
            "third_quarter_days": round(self.third_quarter_days, 6),
            "return_days": round(self.return_days, 6),
            "synodic_return_days": round(self.synodic_return_days, 6),
            "max_abs_shift_vs_mean_hours": round(self.max_abs_shift_vs_mean_hours, 4),
            "stations": [s.to_dict() for s in self.stations],
        }


def compute_magini_dies_critici(
    jd_onset: float,
    *,
    tz_hours: float = 0.0,
    aspect_orb_deg: float = 6.0,
    natal_planets: Optional[Mapping[str, float]] = None,
    galen_month_days: float = GALEN_MEDICINAL_MONTH_DAYS,
    calendar: str = "historical",
) -> MaginiCriticalSchedule:
    """Compute Magini's (1607) 16-point anomalistic lunar critical-day schedule from decumbiture onset.

    Solves exact root-bisected UT timestamps for ``Δλ_moon(t) = k * 22.5°`` (``k = 1..16``)
    and compares each station against mean lunar motion (``13.176358°/d``), Galen's Medicinal
    Month (``26d 22h 00m`` canonical Magini ff. 32r-33r, plus the ``26d 22h 30m`` illumination
    variant), and true synodic Sun-Moon elongation (``Δ(λ_moon - λ_sun) = k * 22.5°``).
    Also evaluates transiting, radical (onset), and optional natal benefic/malefic lunar
    aspect concourses at every station.
    """
    if aspect_orb_deg < 0.0:
        raise ValueError(f"aspect_orb_deg must be non-negative, got {aspect_orb_deg}")
    if galen_month_days <= 0.0:
        raise ValueError(f"galen_month_days must be positive, got {galen_month_days}")

    moon0 = planet_state(jd_onset, "Moon")
    sun0 = planet_state(jd_onset, "Sun")
    radical_map = {
        p: planet_state(jd_onset, p).lon
        for p in SEVEN_CLASSICAL
        if p != "Moon"
    }

    arcs = [float(spec["arc_deg"]) for spec in MAGINI_16_STATIONS]
    true_jds, true_res = _solve_unwrapped_lunar_arcs(jd_onset, arcs, synodic=False)
    syn_jds, _ = _solve_unwrapped_lunar_arcs(jd_onset, arcs, synodic=True)

    stations: list[MaginiCriticalStation] = []
    for spec, t_true, res_deg, t_syn in zip(MAGINI_16_STATIONS, true_jds, true_res, syn_jds):
        k = int(spec["index"])  # type: ignore[arg-type]
        arc = float(spec["arc_deg"])  # type: ignore[arg-type]
        m_st = planet_state(t_true, "Moon")
        transit_map = {
            p: planet_state(t_true, p).lon
            for p in SEVEN_CLASSICAL
            if p != "Moon"
        }
        tr_asp = _moon_aspects_against(m_st.lon, transit_map, aspect_orb_deg, "transit")
        rad_asp = _moon_aspects_against(m_st.lon, radical_map, aspect_orb_deg, "radical")
        nat_asp = (
            _moon_aspects_against(m_st.lon, natal_planets, aspect_orb_deg, "natal")
            if natal_planets
            else ()
        )
        all_asp = tr_asp + rad_asp + nat_asp
        ben = sum(1 for a in all_asp if a.nature == "benefic")
        mal = sum(1 for a in all_asp if a.nature == "malefic")
        tally = ben - mal
        if ben == 0 and mal == 0:
            verdict = "quiet"
        elif ben > 0 and mal == 0:
            verdict = "favorable"
        elif mal > 0 and ben == 0:
            verdict = "adverse"
        else:
            verdict = "mixed"

        d_true = t_true - jd_onset
        d_mean = arc / MEAN_LUNAR_RATE_DEG_PER_DAY
        d_galen = (k / 16.0) * galen_month_days
        d_galen_alt = (k / 16.0) * GALEN_MEDICINAL_MONTH_26D22H30M_DAYS
        d_syn = t_syn - jd_onset

        stations.append(
            MaginiCriticalStation(
                index=k,
                arc_deg=arc,
                kind=str(spec["kind"]),
                latin_label=str(spec["latin"]),
                jd_true=t_true,
                date_local=format_jd(t_true, calendar=calendar, tz_hours=tz_hours),
                days_true=d_true,
                moon_lon=m_st.lon,
                moon_lon_formatted=format_lon(m_st.lon),
                moon_speed_deg_per_day=m_st.speed,
                anomaly_regime=_anomaly_regime(m_st.speed),
                angular_residual_deg=res_deg,
                jd_mean=jd_onset + d_mean,
                days_mean=d_mean,
                shift_vs_mean_hours=(d_true - d_mean) * 24.0,
                days_galen=d_galen,
                shift_vs_galen_hours=(d_true - d_galen) * 24.0,
                days_galen_26d22h30m=d_galen_alt,
                shift_vs_galen_26d22h30m_hours=(d_true - d_galen_alt) * 24.0,
                jd_synodic=t_syn,
                days_synodic=d_syn,
                synodic_minus_true_hours=(d_syn - d_true) * 24.0,
                transit_aspects=tr_asp,
                radical_aspects=rad_asp,
                natal_aspects=nat_asp,
                benefic_count=ben,
                malefic_count=mal,
                concourse_tally=tally,
                clinical_verdict=verdict,
            )
        )

    st_q1 = stations[3]   # 90°
    st_opp = stations[7]  # 180°
    st_q3 = stations[11]  # 270°
    st_ret = stations[15] # 360°

    return MaginiCriticalSchedule(
        jd_onset=jd_onset,
        date_onset_local=format_jd(jd_onset, calendar=calendar, tz_hours=tz_hours),
        moon_lon_onset=moon0.lon,
        moon_lon_onset_formatted=format_lon(moon0.lon),
        sun_lon_onset=sun0.lon,
        moon_speed_onset=moon0.speed,
        onset_anomaly_regime=_anomaly_regime(moon0.speed),
        galen_month_days=galen_month_days,
        galen_month_26d22h30m_days=GALEN_MEDICINAL_MONTH_26D22H30M_DAYS,
        stations=tuple(stations),
        first_quarter_days=st_q1.days_true,
        first_quarter_shift_vs_mean_hours=st_q1.shift_vs_mean_hours,
        first_quarter_shift_vs_galen_hours=st_q1.shift_vs_galen_hours,
        first_quarter_shift_vs_7d_hours=(st_q1.days_true - 7.0) * 24.0,
        opposition_days=st_opp.days_true,
        opposition_shift_vs_14d_hours=(st_opp.days_true - 14.0) * 24.0,
        third_quarter_days=st_q3.days_true,
        return_days=st_ret.days_true,
        synodic_return_days=st_ret.days_synodic,
        max_abs_shift_vs_mean_hours=max(abs(s.shift_vs_mean_hours) for s in stations),
    )


@dataclass(frozen=True)
class PerigeeApogeeComparison:
    """Comparison of anomalistic lunar crisis timing between fast (perigee) and slow (apogee) onsets."""

    jd_perigee: float
    jd_apogee: float
    perigee_onset_speed_deg_per_day: float
    apogee_onset_speed_deg_per_day: float
    day7_perigee_days: float
    day7_apogee_days: float
    day7_spread_hours: float
    day14_perigee_days: float
    day14_apogee_days: float
    day14_spread_hours: float
    day21_perigee_days: float
    day21_apogee_days: float
    day21_spread_hours: float
    return_perigee_days: float
    return_apogee_days: float
    return_spread_hours: float

    def to_dict(self) -> dict[str, object]:
        return {
            "jd_perigee": round(self.jd_perigee, 6),
            "jd_apogee": round(self.jd_apogee, 6),
            "perigee_onset_speed_deg_per_day": round(self.perigee_onset_speed_deg_per_day, 5),
            "apogee_onset_speed_deg_per_day": round(self.apogee_onset_speed_deg_per_day, 5),
            "day7_perigee_days": round(self.day7_perigee_days, 5),
            "day7_apogee_days": round(self.day7_apogee_days, 5),
            "day7_spread_hours": round(self.day7_spread_hours, 3),
            "day14_perigee_days": round(self.day14_perigee_days, 5),
            "day14_apogee_days": round(self.day14_apogee_days, 5),
            "day14_spread_hours": round(self.day14_spread_hours, 3),
            "day21_perigee_days": round(self.day21_perigee_days, 5),
            "day21_apogee_days": round(self.day21_apogee_days, 5),
            "day21_spread_hours": round(self.day21_spread_hours, 3),
            "return_perigee_days": round(self.return_perigee_days, 5),
            "return_apogee_days": round(self.return_apogee_days, 5),
            "return_spread_hours": round(self.return_spread_hours, 3),
        }


def compare_perigee_apogee_crises(
    jd_perigee: Optional[float] = None,
    jd_apogee: Optional[float] = None,
) -> PerigeeApogeeComparison:
    """Compare Magini 16-point crisis timing for a perigee-fast onset vs. an apogee-slow onset.

    Defaults to Magini's own facing Book I examples: ``1606-01-01 12:00 LMT Bologna`` (f. 34v,
    Moon accelerating into perigee -> 90° crisis at ~6.27d) versus ``1553-05-10 20:00 LMT Milan``
    (f. 34r, Antonius de Campionibus near apogee -> 90° crisis at ~7.54d, a ~30.6-hour shift).
    """
    if jd_perigee is None:
        jd_perigee = julday(1606, 1, 1, 12.0 - 11.34 / 15.0, calendar="gregorian")
    if jd_apogee is None:
        jd_apogee = julday(1553, 5, 10, 20.0 - 9.19 / 15.0, calendar="julian")
    fast = compute_magini_dies_critici(jd_perigee)
    slow = compute_magini_dies_critici(jd_apogee)
    return PerigeeApogeeComparison(
        jd_perigee=jd_perigee,
        jd_apogee=jd_apogee,
        perigee_onset_speed_deg_per_day=fast.moon_speed_onset,
        apogee_onset_speed_deg_per_day=slow.moon_speed_onset,
        day7_perigee_days=fast.first_quarter_days,
        day7_apogee_days=slow.first_quarter_days,
        day7_spread_hours=(slow.first_quarter_days - fast.first_quarter_days) * 24.0,
        day14_perigee_days=fast.opposition_days,
        day14_apogee_days=slow.opposition_days,
        day14_spread_hours=(slow.opposition_days - fast.opposition_days) * 24.0,
        day21_perigee_days=fast.third_quarter_days,
        day21_apogee_days=slow.third_quarter_days,
        day21_spread_hours=(slow.third_quarter_days - fast.third_quarter_days) * 24.0,
        return_perigee_days=fast.return_days,
        return_apogee_days=slow.return_days,
        return_spread_hours=(slow.return_days - fast.return_days) * 24.0,
    )


@dataclass(frozen=True)
class MaginiBenchmarkStation:
    """One printed crisis station from a Magini (1607) worked table."""

    arc_deg: float
    printed_moon_lon_deg: float
    printed_elapsed_days: float
    printed_label: str

    def to_dict(self) -> dict[str, object]:
        return {
            "arc_deg": self.arc_deg,
            "printed_moon_lon_deg": round(self.printed_moon_lon_deg, 5),
            "printed_elapsed_days": round(self.printed_elapsed_days, 6),
            "printed_label": self.printed_label,
        }


@dataclass(frozen=True)
class MaginiBenchmark:
    """A 300-DPI verified historical benchmark from Giovanni Antonio Magini (1607, Venice)."""

    benchmark_id: str
    title: str
    folio: str
    pdf_page: int
    date_label: str
    calendar: str
    city: str
    east_lon_deg: float
    jd_onset: float
    printed_moon_lon_deg: float
    printed_sun_lon_deg: Optional[float]
    printed_stations: tuple[MaginiBenchmarkStation, ...]
    clinical_note: str

    def to_dict(self) -> dict[str, object]:
        return {
            "benchmark_id": self.benchmark_id,
            "title": self.title,
            "folio": self.folio,
            "pdf_page": self.pdf_page,
            "date_label": self.date_label,
            "calendar": self.calendar,
            "city": self.city,
            "east_lon_deg": self.east_lon_deg,
            "jd_onset": round(self.jd_onset, 6),
            "printed_moon_lon_deg": round(self.printed_moon_lon_deg, 5),
            "printed_sun_lon_deg": None if self.printed_sun_lon_deg is None else round(self.printed_sun_lon_deg, 5),
            "printed_stations": [s.to_dict() for s in self.printed_stations],
            "clinical_note": self.clinical_note,
        }


MAGINI_1607_BENCHMARKS: tuple[MaginiBenchmark, ...] = (
    MaginiBenchmark(
        benchmark_id="magini_1607_book1_1606_jan_01",
        title="Magini 1607 Canonical Worked Crisis Table (1 January 1606 Noon)",
        folio="Book I, Cap. IX, f. 34v",
        pdf_page=97,
        date_label="1606-01-01 12:00 LMT (Gregorian)",
        calendar="gregorian",
        city="Bologna",
        east_lon_deg=11.34,
        jd_onset=julday(1606, 1, 1, 12.0 - 11.34 / 15.0, calendar="gregorian"),
        printed_moon_lon_deg=181.0 + 5.0 / 60.0,  # Libra 1°05′
        printed_sun_lon_deg=None,
        printed_stations=(
            MaginiBenchmarkStation(45.0, 226.0 + 5.0 / 60.0, 3.0 + (4.0 + 20.0 / 60.0) / 24.0, "Semitetragonus 1. sinist. Indicativus 1 (4d 4h 20m P.M.)"),
            MaginiBenchmarkStation(90.0, 271.0 + 5.0 / 60.0, 6.0 + (5.0 + 5.0 / 60.0) / 24.0, "Tetragonus sinister. Decretorius 1 (7d 5h 5m P.M.)"),
            MaginiBenchmarkStation(135.0, 316.0 + 5.0 / 60.0, 9.0 + (7.0 + 27.0 / 60.0) / 24.0, "Semitetragonus 2. sinist. Indicativus 2 (10d 7h 27m P.M.)"),
            MaginiBenchmarkStation(180.0, 1.0 + 5.0 / 60.0, 12.0 + (15.0 + 10.0 / 60.0) / 24.0, "Diameter seu oppositus. Decretorius 2 (13d 15h 10m P.M.)"),
            MaginiBenchmarkStation(225.0, 46.0 + 5.0 / 60.0, 16.0 + (5.0 + 18.0 / 60.0) / 24.0, "Semitetragonus 1. dext. Indicativus 3 (17d 5h 18m P.M.)"),
            MaginiBenchmarkStation(270.0, 91.0 + 5.0 / 60.0, 19.0 + (23.0 + 40.0 / 60.0) / 24.0, "Tetragonus dexter. Decretorius 3 (20d 23h 40m P.M.)"),
            MaginiBenchmarkStation(315.0, 136.0 + 5.0 / 60.0, 23.0 + (17.0 + 34.0 / 60.0) / 24.0, "Semitetragonus 2. dext. Indicativus 4 (24d 17h 34m P.M.)"),
            MaginiBenchmarkStation(360.0, 181.0 + 5.0 / 60.0, 27.0 + (6.0 + 10.0 / 60.0) / 24.0, "Reditus ad Epocham. Decretorius 4 (28d 6h 10m P.M.)"),
        ),
        clinical_note=(
            "Perigee-accelerated lunar circuit: first square arrives at 6d 5h 05m (current 7th day) "
            "and opposition at 12d 15h 10m (13th day not yet completed), matching modern Swiss "
            "Ephemeris within <= 2.1h across all 8 octant stations."
        ),
    ),
    MaginiBenchmark(
        benchmark_id="magini_1607_book1_campionibus_1553",
        title="Antonius de Campionibus Decumbiture (10 May 1553, Cardano II.63 cited by Magini)",
        folio="Book I, Cap. IX, f. 34r",
        pdf_page=96,
        date_label="1553-05-10 20:00 LMT (Julian)",
        calendar="julian",
        city="Milan",
        east_lon_deg=9.19,
        jd_onset=julday(1553, 5, 10, 20.0 - 9.19 / 15.0, calendar="julian"),
        printed_moon_lon_deg=40.0,  # Taurus 10°
        printed_sun_lon_deg=None,
        printed_stations=(
            MaginiBenchmarkStation(83.2, 123.0 + 12.0 / 60.0, 7.0, "7 completed days (17 May 8h P.M.): Moon slow at Leo 3°12′, short of 90°"),
        ),
        clinical_note=(
            "Apogee-retarded lunar motion: after 7 full days Moon reaches only Leo 3°12′ (83°12′ arc), "
            "and at Galen's hebdomada (6d 17h 30m) sits at Cancer 29°58′; true 90° square falls on Day 8 (~7.54d)."
        ),
    ),
    MaginiBenchmark(
        benchmark_id="magini_1607_obs22_scappi_1592",
        title="Senator Mario Scappi of Bologna Decumbiture (27 March 1592)",
        folio="Book II, Observatio XXII, ff. 93r-93v",
        pdf_page=210,
        date_label="1592-03-27 17:10 LMT (Gregorian, 23h 00m Italian hours)",
        calendar="gregorian",
        city="Bologna",
        east_lon_deg=11.34,
        jd_onset=julday(1592, 3, 27, 17.0 + 10.0 / 60.0 - 11.34 / 15.0, calendar="gregorian"),
        printed_moon_lon_deg=184.0 + 6.0 / 60.0,  # Libra 4°06′
        printed_sun_lon_deg=6.0 + 42.0 / 60.0,    # Aries 6°42′
        printed_stations=(
            MaginiBenchmarkStation(90.0, 274.0 + 6.0 / 60.0, 7.52, "First square (Capricorn 4°06′) on 4 April 1592, recorded day of death"),
        ),
        clinical_note=(
            "Observed at Bologna by Vincentius Pavaninus under Magini: Full Moon (Libra 4°06′ vs Sun Aries 6°42′) "
            "in exact T-square with Saturn (Cancer 5°55′); apogee-slow Moon passed first square on 4 April (+7.52d)."
        ),
    ),
    MaginiBenchmark(
        benchmark_id="magini_1607_obs20_magini_self_1590",
        title="Giovanni Antonio Magini's Own Quartan Fever Decumbiture (4 October 1590)",
        folio="Book II, Observatio XX, ff. 91r-91v",
        pdf_page=206,
        date_label="1590-10-04 14:14 LMT (Gregorian, 20h 30m Italian hours)",
        calendar="gregorian",
        city="Bologna",
        east_lon_deg=11.34,
        jd_onset=julday(1590, 10, 4, 14.0 + 14.0 / 60.0 - 11.34 / 15.0, calendar="gregorian"),
        printed_moon_lon_deg=256.0,                # Sagittarius 16°00′
        printed_sun_lon_deg=190.0 + 41.0 / 60.0,   # Libra 10°41′
        printed_stations=(),
        clinical_note=(
            "Magini's own quartan fever onset (Moon Sagittarius 16°00′, Saturn Gemini 28°42′); "
            "resolved on 21 December 1590 when Sun reached Sagittarius 29° opposite radical Saturn."
        ),
    ),
)

_MAGINI_BENCHMARK_MAP: dict[str, MaginiBenchmark] = {
    b.benchmark_id: b for b in MAGINI_1607_BENCHMARKS
}


def get_magini_benchmark(benchmark_id: str) -> MaginiBenchmark:
    """Retrieve one 300-DPI verified Magini (1607) benchmark by ID."""
    if benchmark_id not in _MAGINI_BENCHMARK_MAP:
        raise KeyError(
            f"Unknown Magini benchmark {benchmark_id!r}; valid IDs: {sorted(_MAGINI_BENCHMARK_MAP)}"
        )
    return _MAGINI_BENCHMARK_MAP[benchmark_id]


@dataclass(frozen=True)
class MaginiBenchmarkVerification:
    """Verification of a printed Magini (1607) benchmark against modern ephemeris computation."""

    benchmark_id: str
    folio: str
    moon_onset_printed_deg: float
    moon_onset_computed_deg: float
    moon_onset_diff_deg: float
    station_timing_diffs_hours: tuple[tuple[float, float], ...]  # (arc_deg, computed_minus_printed_hours)
    max_station_timing_diff_hours: float
    rms_station_timing_diff_hours: float

    def to_dict(self) -> dict[str, object]:
        return {
            "benchmark_id": self.benchmark_id,
            "folio": self.folio,
            "moon_onset_printed_deg": round(self.moon_onset_printed_deg, 5),
            "moon_onset_computed_deg": round(self.moon_onset_computed_deg, 5),
            "moon_onset_diff_deg": round(self.moon_onset_diff_deg, 4),
            "station_timing_diffs_hours": [
                {"arc_deg": a, "diff_hours": round(dh, 4)} for a, dh in self.station_timing_diffs_hours
            ],
            "max_station_timing_diff_hours": round(self.max_station_timing_diff_hours, 4),
            "rms_station_timing_diff_hours": round(self.rms_station_timing_diff_hours, 4),
        }


def verify_magini_benchmark(benchmark_id: str) -> MaginiBenchmarkVerification:
    """Compare a 300-DPI Magini (1607) benchmark against ``compute_magini_dies_critici``."""
    bm = get_magini_benchmark(benchmark_id)
    sched = compute_magini_dies_critici(bm.jd_onset, tz_hours=bm.east_lon_deg / 15.0, calendar=bm.calendar)
    onset_diff = signed_diff(sched.moon_lon_onset, bm.printed_moon_lon_deg)
    station_by_arc = {s.arc_deg: s for s in sched.stations}
    diffs: list[tuple[float, float]] = []
    for ps in bm.printed_stations:
        if ps.arc_deg in station_by_arc:
            dh = (station_by_arc[ps.arc_deg].days_true - ps.printed_elapsed_days) * 24.0
            diffs.append((ps.arc_deg, dh))
        else:
            # Non-octant elapsed-day check (e.g. Campionibus +7d)
            m_later = planet_state(bm.jd_onset + ps.printed_elapsed_days, "Moon").lon
            arc_err_deg = signed_diff(m_later, ps.printed_moon_lon_deg)
            # Express arc error in equivalent lunar hours (~0.5°/h)
            dh = arc_err_deg / (planet_state(bm.jd_onset + ps.printed_elapsed_days, "Moon").speed / 24.0)
            diffs.append((ps.arc_deg, dh))

    max_dh = max((abs(d) for _, d in diffs), default=0.0)
    rms_dh = math.sqrt(sum(d * d for _, d in diffs) / len(diffs)) if diffs else 0.0
    return MaginiBenchmarkVerification(
        benchmark_id=bm.benchmark_id,
        folio=bm.folio,
        moon_onset_printed_deg=bm.printed_moon_lon_deg,
        moon_onset_computed_deg=sched.moon_lon_onset,
        moon_onset_diff_deg=onset_diff,
        station_timing_diffs_hours=tuple(diffs),
        max_station_timing_diff_hours=max_dh,
        rms_station_timing_diff_hours=rms_dh,
    )


# ---------------------------------------------------------------------------
# Pillar 2: al-Kindī's Geometric Compound-Degree Pharmacology (De gradibus)
# ---------------------------------------------------------------------------

ALKINDI_DEGREE_RATIOS: dict[int, Fraction] = {
    0: Fraction(1, 1),
    1: Fraction(2, 1),
    2: Fraction(4, 1),
    3: Fraction(8, 1),
    4: Fraction(16, 1),
}
"""Canonical 2^k geometric ratios from al-Kindī's *De medicinarum compositarum gradibus*."""

ALKINDI_SUBDEGREES: tuple[str, ...] = ("inizio", "medio", "fine")
"""Scholastic tripartite subdivision of each Galenic pharmacological degree (k-1, k]."""


def alkindi_ratio_from_degree(degree: int) -> Fraction:
    """Return al-Kindī's exact geometric part ratio ``2^degree`` as a ``Fraction``.

    - ``0`` (Temperate) -> ``Fraction(1, 1)`` (1:1)
    - ``1`` (1st degree) -> ``Fraction(2, 1)`` (2:1)
    - ``2`` (2nd degree) -> ``Fraction(4, 1)`` (4:1)
    - ``3`` (3rd degree) -> ``Fraction(8, 1)`` (8:1)
    - ``4`` (4th degree) -> ``Fraction(16, 1)`` (16:1)

    Negative integers ``-4..-1`` return the reciprocal ``Fraction(1, 2**abs(degree))``
    representing the opposite pole (e.g., Cold 1st degree = ``1/2`` Hot:Cold).
    """
    if isinstance(degree, bool) or not isinstance(degree, int):
        raise TypeError(f"degree must be an int in -4..4, got {type(degree).__name__}")
    if not (-4 <= degree <= 4):
        raise ValueError(f"Galenic/al-Kindī degree must lie in -4..4, got {degree}")
    if degree >= 0:
        return Fraction(1 << degree, 1)
    return Fraction(1, 1 << (-degree))


def alkindi_subdegree_exponent(degree: int, sub_degree: str = "fine") -> Fraction:
    """Convert an integer degree (0..4) plus scholastic sub-degree into an exact rational exponent.

    Within each Galenic degree interval ``(k - 1, k]``:
    - ``"inizio"`` (beginning / *initium*): ``k - 2/3``
    - ``"medio"`` (middle / *medium*): ``k - 1/3``
    - ``"fine"`` / ``"full"`` / ``"exact"`` (end / *finis*, completing the degree): ``k``
    - ``degree == 0`` (Temperate): ``Fraction(0, 1)``
    """
    if isinstance(degree, bool) or not isinstance(degree, int):
        raise TypeError(f"degree must be an int in -4..4, got {type(degree).__name__}")
    if not (-4 <= degree <= 4):
        raise ValueError(f"degree must lie in -4..4, got {degree}")
    if degree == 0:
        return Fraction(0, 1)
    sign = 1 if degree > 0 else -1
    k = abs(degree)
    sd = sub_degree.strip().lower()
    if sd in ("inizio", "initium", "beginning"):
        mag = Fraction(k, 1) - Fraction(2, 3)
    elif sd in ("medio", "medium", "middle"):
        mag = Fraction(k, 1) - Fraction(1, 3)
    elif sd in ("fine", "finis", "end", "full", "exact"):
        mag = Fraction(k, 1)
    else:
        raise ValueError(f"Unknown sub_degree {sub_degree!r}; expected inizio, medio, or fine")
    return sign * mag


def _to_fraction_number(val: Union[int, float, Fraction, str]) -> Fraction:
    if isinstance(val, bool):
        raise TypeError("Boolean value not allowed for numerical parts")
    if isinstance(val, Fraction):
        return val
    if isinstance(val, int):
        return Fraction(val, 1)
    if isinstance(val, str):
        return Fraction(val)
    if isinstance(val, float):
        if not math.isfinite(val):
            raise ValueError(f"Value must be finite, got {val}")
        return Fraction(val).limit_denominator(10**9)
    raise TypeError(f"Unsupported numeric type: {type(val).__name__}")


@dataclass(frozen=True)
class AlKindiDegreeResult:
    """Result of al-Kindī's logarithmic degree evaluation from opposing qualitative parts."""

    positive_parts: Fraction
    negative_parts: Fraction
    positive_label: str
    negative_label: str
    dominant_quality: str  # positive_label | negative_label | "temperate"
    ratio: Fraction  # positive_parts / negative_parts
    dominant_ratio: Fraction  # >= 1
    signed_log2_degree: float  # log2(positive_parts / negative_parts)
    abs_degree_continuous: float  # |log2(ratio)|
    degree: int  # 0 (temperate), 1..4 (or >4 if beyond 4th)
    sub_degree: str  # "temperate" | "inizio" | "medio" | "fine"
    exceeds_fourth_degree: bool
    summary: str

    def to_dict(self) -> dict[str, object]:
        return {
            "positive_parts": f"{self.positive_parts.numerator}/{self.positive_parts.denominator}",
            "negative_parts": f"{self.negative_parts.numerator}/{self.negative_parts.denominator}",
            "positive_label": self.positive_label,
            "negative_label": self.negative_label,
            "dominant_quality": self.dominant_quality,
            "ratio": f"{self.ratio.numerator}/{self.ratio.denominator}",
            "ratio_float": round(float(self.ratio), 6),
            "dominant_ratio": f"{self.dominant_ratio.numerator}/{self.dominant_ratio.denominator}",
            "signed_log2_degree": round(self.signed_log2_degree, 6),
            "abs_degree_continuous": round(self.abs_degree_continuous, 6),
            "degree": self.degree,
            "sub_degree": self.sub_degree,
            "exceeds_fourth_degree": self.exceeds_fourth_degree,
            "summary": self.summary,
        }


def alkindi_degree_from_parts(
    hot_parts: Union[int, float, Fraction, str],
    cold_parts: Union[int, float, Fraction, str],
    *,
    positive_label: str = "hot",
    negative_label: str = "cold",
) -> AlKindiDegreeResult:
    """Compute al-Kindī's pharmacological degree ``log2(hot_parts / cold_parts)`` and sub-degree.

    Uses exact ``Fraction`` ratios so integer/rational compounding stays drift-free.
    Each non-temperate degree ``k`` spans ``(k - 1, k]`` subdivided into three equal
    scholastic thirds: ``inizio`` ``(k-1, k-2/3]``, ``medio`` ``(k-2/3, k-1/3]``, and
    ``fine`` ``(k-1/3, k]`` (reaching exact ``2^k : 1`` at ``fine``).
    """
    h = _to_fraction_number(hot_parts)
    c = _to_fraction_number(cold_parts)
    if h <= 0 or c <= 0:
        raise ValueError(f"Both qualitative part counts must be strictly positive, got ({h}, {c})")

    ratio = h / c
    signed_deg = math.log2(float(ratio))
    abs_deg = abs(signed_deg)

    if h == c or abs_deg < 1e-12:
        dominant = "temperate"
        dom_ratio = Fraction(1, 1)
        deg_int = 0
        sub_deg = "temperate"
        exceeds = False
        summary = f"Temperate (1:1 {positive_label}:{negative_label})"
    else:
        dominant = positive_label if h > c else negative_label
        dom_ratio = ratio if h > c else Fraction(c, h)
        # Partition (k-1, k] into thirds: inizio / medio / fine
        deg_int = max(1, int(math.ceil(abs_deg - 1e-12)))
        frac_in_deg = abs_deg - (deg_int - 1)
        if frac_in_deg <= (1.0 / 3.0) + 1e-12:
            sub_deg = "inizio"
        elif frac_in_deg <= (2.0 / 3.0) + 1e-12:
            sub_deg = "medio"
        else:
            sub_deg = "fine"
        exceeds = abs_deg > 4.0 + 1e-12
        ord_suffix = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}.get(deg_int, f"{deg_int}th")
        summary = (
            f"{dominant.capitalize()} in the {ord_suffix} degree ({sub_deg}; "
            f"ratio {dom_ratio.numerator}:{dom_ratio.denominator}, log2={abs_deg:.4f})"
        )

    return AlKindiDegreeResult(
        positive_parts=h,
        negative_parts=c,
        positive_label=positive_label,
        negative_label=negative_label,
        dominant_quality=dominant,
        ratio=ratio,
        dominant_ratio=dom_ratio,
        signed_log2_degree=signed_deg,
        abs_degree_continuous=abs_deg,
        degree=deg_int,
        sub_degree=sub_deg,
        exceeds_fourth_degree=exceeds,
        summary=summary,
    )


@dataclass(frozen=True)
class AlKindiIngredient:
    """One simple drug in an al-Kindī compound prescription."""

    name: str
    weight: Fraction
    hot_cold_degree: int = 0  # +1..+4 Hot, 0 Temperate, -1..-4 Cold
    hot_cold_sub_degree: str = "fine"
    dry_moist_degree: Optional[int] = None  # +1..+4 Dry, 0 Temperate, -1..-4 Moist
    dry_moist_sub_degree: str = "fine"

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "weight": f"{self.weight.numerator}/{self.weight.denominator}",
            "hot_cold_degree": self.hot_cold_degree,
            "hot_cold_sub_degree": self.hot_cold_sub_degree,
            "dry_moist_degree": self.dry_moist_degree,
            "dry_moist_sub_degree": self.dry_moist_sub_degree,
        }


def _ingredient_axis_parts(
    weight: Fraction,
    degree: int,
    sub_degree: str,
    normalization: str,
) -> tuple[Fraction, Fraction]:
    """Return ``(pos_parts, neg_parts)`` contributed by one weighted simple drug."""
    exp_frac = alkindi_subdegree_exponent(degree, sub_degree)
    if exp_frac.denominator == 1:
        k = exp_frac.numerator
        if k >= 0:
            p_unit = Fraction(1 << k, 1)
            n_unit = Fraction(1, 1)
        else:
            p_unit = Fraction(1, 1)
            n_unit = Fraction(1 << (-k), 1)
    else:
        # Rational approximation to 2^|exp| for scholastic fractional thirds
        mag_ratio = Fraction(2.0 ** abs(float(exp_frac))).limit_denominator(10**6)
        if exp_frac > 0:
            p_unit, n_unit = mag_ratio, Fraction(1, 1)
        else:
            p_unit, n_unit = Fraction(1, 1), mag_ratio

    if normalization == "alkindi_parts":
        return weight * p_unit, weight * n_unit
    if normalization == "unit_mass":
        total = p_unit + n_unit
        return weight * (p_unit / total), weight * (n_unit / total)
    raise ValueError(f"Unknown normalization {normalization!r}; expected 'alkindi_parts' or 'unit_mass'")


@dataclass(frozen=True)
class AlKindiCompoundResult:
    """Aggregated compound-drug temperament under al-Kindī's geometric pharmacology."""

    normalization: str
    ingredients: tuple[AlKindiIngredient, ...]
    total_weight: Fraction
    hot_cold: AlKindiDegreeResult
    dry_moist: Optional[AlKindiDegreeResult]

    def to_dict(self) -> dict[str, object]:
        return {
            "normalization": self.normalization,
            "total_weight": f"{self.total_weight.numerator}/{self.total_weight.denominator}",
            "ingredients": [i.to_dict() for i in self.ingredients],
            "hot_cold": self.hot_cold.to_dict(),
            "dry_moist": None if self.dry_moist is None else self.dry_moist.to_dict(),
        }


def alkindi_compound_mixture(
    ingredients: Sequence[Union[AlKindiIngredient, Mapping[str, object]]],
    *,
    normalization: str = "alkindi_parts",
) -> AlKindiCompoundResult:
    """Aggregate multiple weighted simple drugs into a compound Galenic degree via al-Kindī's law.

    Under ``normalization="alkindi_parts"`` (default, matching al-Kindī's *Quia primos*), each
    unit weight of a ``k``-th degree hot simple supplies ``(2^k, 1)`` hot:cold parts, and the
    compound sums ``(∑ w_i h_i, ∑ w_i c_i)`` before taking ``log2(H / C)``. Under
    ``normalization="unit_mass"``, each simple's parts are first normalized to sum to 1 per
    unit weight ``(2^k/(2^k+1), 1/(2^k+1))``.
    """
    if not ingredients:
        raise ValueError("ingredients must be non-empty")
    if normalization not in ("alkindi_parts", "unit_mass"):
        raise ValueError(f"Unknown normalization {normalization!r}; expected 'alkindi_parts' or 'unit_mass'")

    parsed: list[AlKindiIngredient] = []
    for item in ingredients:
        if isinstance(item, AlKindiIngredient):
            ing = item
        else:
            ing = AlKindiIngredient(
                name=str(item.get("name", "simple")),
                weight=_to_fraction_number(item.get("weight", 1)),  # type: ignore[arg-type]
                hot_cold_degree=int(item.get("hot_cold_degree", 0)),  # type: ignore[arg-type]
                hot_cold_sub_degree=str(item.get("hot_cold_sub_degree", "fine")),
                dry_moist_degree=(
                    None if item.get("dry_moist_degree") is None else int(item["dry_moist_degree"])  # type: ignore[arg-type]
                ),
                dry_moist_sub_degree=str(item.get("dry_moist_sub_degree", "fine")),
            )
        if ing.weight <= 0:
            raise ValueError(f"Ingredient {ing.name!r} weight must be positive, got {ing.weight}")
        parsed.append(ing)

    total_w = sum((i.weight for i in parsed), Fraction(0, 1))
    sum_h = Fraction(0, 1)
    sum_c = Fraction(0, 1)
    has_dm = any(i.dry_moist_degree is not None for i in parsed)
    sum_d = Fraction(0, 1)
    sum_m = Fraction(0, 1)

    for ing in parsed:
        hp, cp = _ingredient_axis_parts(ing.weight, ing.hot_cold_degree, ing.hot_cold_sub_degree, normalization)
        sum_h += hp
        sum_c += cp
        if has_dm:
            dm_deg = 0 if ing.dry_moist_degree is None else ing.dry_moist_degree
            dp, mp = _ingredient_axis_parts(ing.weight, dm_deg, ing.dry_moist_sub_degree, normalization)
            sum_d += dp
            sum_m += mp

    hc_res = alkindi_degree_from_parts(sum_h, sum_c, positive_label="hot", negative_label="cold")
    dm_res = (
        alkindi_degree_from_parts(sum_d, sum_m, positive_label="dry", negative_label="moist")
        if has_dm
        else None
    )
    return AlKindiCompoundResult(
        normalization=normalization,
        ingredients=tuple(parsed),
        total_weight=total_w,
        hot_cold=hc_res,
        dry_moist=dm_res,
    )


# ---------------------------------------------------------------------------
# Pillar 3: Jābirian Mīzān al-Ḥurūf ("Balance of Letters", 1:3:5:8 = 17)
# ---------------------------------------------------------------------------

JABIR_MARTABA_WEIGHTS: tuple[int, int, int, int] = (1, 3, 5, 8)
"""Four canonical Jābirian *marātib* (ranks): 1st=1, 2nd=3, 3rd=5, 4th=8 parts (sum = 17)."""

JABIR_CANONICAL_BASE: int = 17
"""Canonical Jābirian corpuscular base 1 + 3 + 5 + 8 = 17 (gnomon of the 3x3 *budūḥ* square)."""

JABIR_MAGIC_SQUARE_GNOMON: tuple[int, int, int, int] = (1, 3, 5, 8)
"""Gnomon entries (1, 3, 5, 8 -> sum 17) of the 3x3 magic square (4-9-2 / 3-5-7 / 8-1-6)."""

JABIR_MAGIC_SQUARE_LETTERS_SUM: int = 28
"""Complementary five cells (2 + 4 + 6 + 7 + 9 = 28) matching the 28 Arabic *abjad* letters."""

JABIR_SCHEMES: dict[str, tuple[str, str, str, str]] = {
    "kraus": ("Hot", "Cold", "Dry", "Moist"),
    "elemental": ("Hot", "Dry", "Cold", "Moist"),
}
"""Modulo-4 quality cycles over the 28 Eastern *abjad* letters:
- ``"kraus"``: canonical *Kitāb al-Aḥjār* / Kraus (1942, II, p. 225) cycle (ʾ=Hot, b=Cold, j=Dry, d=Moist).
- ``"elemental"``: Fire-Earth-Air-Water / Hot-Dry-Cold-Moist mod-4 ordering.
"""

# (letter, transliteration, standard Eastern abjad numerical value)
_EASTERN_ABJAD_28: tuple[tuple[str, str, int], ...] = (
    ("ا", "alif", 1),
    ("ب", "bāʾ", 2),
    ("ج", "jīm", 3),
    ("د", "dāl", 4),
    ("ه", "hāʾ", 5),
    ("و", "wāw", 6),
    ("ز", "zāy", 7),
    ("ح", "ḥāʾ", 8),
    ("ط", "ṭāʾ", 9),
    ("ي", "yāʾ", 10),
    ("ك", "kāf", 20),
    ("ل", "lām", 30),
    ("م", "mīm", 40),
    ("ن", "nūn", 50),
    ("س", "sīn", 60),
    ("ع", "ʿayn", 70),
    ("ف", "fāʾ", 80),
    ("ص", "ṣād", 90),
    ("ق", "qāf", 100),
    ("ر", "rāʾ", 200),
    ("ش", "shīn", 300),
    ("ت", "tāʾ", 400),
    ("ث", "thāʾ", 500),
    ("خ", "khāʾ", 600),
    ("ذ", "dhāl", 700),
    ("ض", "ḍād", 800),
    ("ظ", "ẓāʾ", 900),
    ("غ", "ghayn", 1000),
)

# Seven row intensity subdivisions (Kraus II, p. 225: 1..7 within each quality column)
_JABIR_ROW_INTENSITIES: tuple[Fraction, ...] = (
    Fraction(1, 2),  # row 1 (alif..dal): 1st subdivision (half-daniq / degree 1)
    Fraction(1, 1),  # row 2 (ha..ha')
    Fraction(2, 1),  # row 3 (ta..lam)
    Fraction(3, 1),  # row 4 (mim..ayn)
    Fraction(4, 1),  # row 5 (fa..ra)
    Fraction(5, 1),  # row 6 (shin..dhal)
    Fraction(6, 1),  # row 7 (dad..ghayn)
)


@dataclass(frozen=True)
class JabirLetterEntry:
    """One of the 28 Arabic *abjad* letters in the Jābirian *Mīzān al-Ḥurūf* table."""

    letter: str
    name: str
    abjad_order: int  # 1..28
    abjad_value: int  # 1..1000
    column_mod4: int  # 0..3
    degree_row: int  # 1..7
    row_intensity: Fraction
    quality_kraus: str
    quality_elemental: str

    def quality_for(self, scheme: str = "kraus") -> str:
        s = scheme.strip().lower()
        if s == "kraus":
            return self.quality_kraus
        if s == "elemental":
            return self.quality_elemental
        raise ValueError(f"Unknown mīzān scheme {scheme!r}; expected one of {sorted(JABIR_SCHEMES)}")

    def to_dict(self) -> dict[str, object]:
        return {
            "letter": self.letter,
            "name": self.name,
            "abjad_order": self.abjad_order,
            "abjad_value": self.abjad_value,
            "column_mod4": self.column_mod4,
            "degree_row": self.degree_row,
            "row_intensity": f"{self.row_intensity.numerator}/{self.row_intensity.denominator}",
            "quality_kraus": self.quality_kraus,
            "quality_elemental": self.quality_elemental,
        }


JABIR_ABJAD_SEQUENCE: tuple[str, ...] = tuple(ch for ch, _, _ in _EASTERN_ABJAD_28)

JABIR_ELEMENTAL_LETTERS: dict[str, JabirLetterEntry] = {
    ch: JabirLetterEntry(
        letter=ch,
        name=tr,
        abjad_order=idx + 1,
        abjad_value=val,
        column_mod4=idx % 4,
        degree_row=(idx // 4) + 1,
        row_intensity=_JABIR_ROW_INTENSITIES[idx // 4],
        quality_kraus=JABIR_SCHEMES["kraus"][idx % 4],
        quality_elemental=JABIR_SCHEMES["elemental"][idx % 4],
    )
    for idx, (ch, tr, val) in enumerate(_EASTERN_ABJAD_28)
}

JABIR_METAL_BENCHMARKS: dict[str, dict[str, str]] = {
    "gold": {"arabic": "ذهب", "transliteration": "dhahab", "with_al": "الذهب"},
    "silver": {"arabic": "فضة", "transliteration": "fiḍḍa", "with_al": "الفضة"},
    "lead_rasas": {"arabic": "رصاص", "transliteration": "raṣāṣ", "with_al": "الرصاص"},
    "lead_usrub": {"arabic": "أسرب", "transliteration": "usrub", "with_al": "الأسرب"},
    "iron": {"arabic": "حديد", "transliteration": "ḥadīd", "with_al": "الحديد"},
    "copper": {"arabic": "نحاس", "transliteration": "nuḥās", "with_al": "النحاس"},
    "mercury": {"arabic": "زئبق", "transliteration": "ziʾbaq", "with_al": "الزئبق"},
}

_ARABIC_DIACRITICS_AND_IGNORED: frozenset[str] = frozenset(
    {
        "\u0640",  # tatwil
        "\u064b", "\u064c", "\u064d", "\u064e", "\u064f",
        "\u0650", "\u0651", "\u0652", "\u0653", "\u0654",
        "\u0655", "\u0656", "\u0670", "\u0621",  # standalone hamza
    }
)


def normalize_arabic_mizan(
    arabic_text: str,
    *,
    strip_al: bool = True,
    deduplicate_repeats: bool = False,
    ta_marbuta_as: str = "ha",
) -> tuple[str, ...]:
    """Normalize Arabic text into canonical 28-letter *abjad* consonants for Jābirian *mīzān* analysis.

    Strips vowel marks (*ḥarakāt*), *shadda*, *tatwīl*, spaces, and punctuation; maps hamza
    carriers (``أ إ آ ٱ -> ا``, ``ؤ -> و``, ``ئ ى -> ي``) and *tāʾ marbūṭa* (``ة`` -> ``ه``
    when ``ta_marbuta_as="ha"`` [default pausal convention] or ``ت`` when ``"ta"``).
    Optionally strips an initial definite article ``ال`` (``strip_al=True``) and removes
    repeated letters preserving first occurrence (``deduplicate_repeats=True``, Jābir's
    *ḥadhf al-mukarrar* rule).
    """
    if ta_marbuta_as not in ("ha", "ta"):
        raise ValueError(f"ta_marbuta_as must be 'ha' or 'ta', got {ta_marbuta_as!r}")

    ta_target = "ه" if ta_marbuta_as == "ha" else "ت"
    char_map = {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ؤ": "و",
        "ئ": "ي",
        "ى": "ي",
        "ة": ta_target,
    }
    letters: list[str] = []
    for ch in arabic_text:
        if ch in _ARABIC_DIACRITICS_AND_IGNORED or ch.isspace() or ch in "-_.,;:!?()[]«»":
            continue
        mapped = char_map.get(ch, ch)
        if mapped in JABIR_ELEMENTAL_LETTERS:
            letters.append(mapped)

    if strip_al and len(letters) > 2 and letters[0] == "ا" and letters[1] == "ل":
        letters = letters[2:]

    if deduplicate_repeats:
        seen: set[str] = set()
        deduped: list[str] = []
        for ch in letters:
            if ch not in seen:
                seen.add(ch)
                deduped.append(ch)
        letters = deduped

    return tuple(letters)


@dataclass(frozen=True)
class MizanLetterBreakdown:
    """One letter's contribution to a Jābirian *Mīzān al-Ḥurūf* decomposition."""

    position: int  # 1-indexed
    letter: str
    name: str
    quality: str
    martaba_rank: int  # 1..4
    martaba_weight: int  # 1, 3, 5, or 8
    degree_row: int  # 1..7
    row_intensity: Fraction

    def to_dict(self) -> dict[str, object]:
        return {
            "position": self.position,
            "letter": self.letter,
            "name": self.name,
            "quality": self.quality,
            "martaba_rank": self.martaba_rank,
            "martaba_weight": self.martaba_weight,
            "degree_row": self.degree_row,
            "row_intensity": f"{self.row_intensity.numerator}/{self.row_intensity.denominator}",
        }


@dataclass(frozen=True)
class MizanAnalysis:
    """Manifest (*ẓāhir*) and latent (*bāṭin*) 17-part Jābirian *Mīzān al-Ḥurūf* analysis."""

    input_text: str
    normalized_letters: tuple[str, ...]
    scheme: str
    strip_al: bool
    deduplicate_repeats: bool
    base_total: Fraction  # 17 * n_cycles (17 for words of 1..4 consonants)
    manifest: dict[str, Fraction]  # Hot, Cold, Dry, Moist
    latent: dict[str, Fraction]    # per-axis bāṭin complement to base_total (17)
    manifest_total: Fraction
    latent_total: Fraction
    rank_deficit_to_base: Fraction  # base_total - manifest_total
    hot_cold_axis_total: Fraction   # manifest[Hot]+manifest[Cold]+latent[Hot]+latent[Cold] == base_total
    dry_moist_axis_total: Fraction  # manifest[Dry]+manifest[Moist]+latent[Dry]+latent[Moist] == base_total
    dominant_manifest_qualities: tuple[str, ...]
    letters: tuple[MizanLetterBreakdown, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "input_text": self.input_text,
            "normalized_letters": list(self.normalized_letters),
            "scheme": self.scheme,
            "strip_al": self.strip_al,
            "deduplicate_repeats": self.deduplicate_repeats,
            "base_total": float(self.base_total),
            "manifest": {k: float(v) for k, v in self.manifest.items()},
            "manifest_exact": {k: f"{v.numerator}/{v.denominator}" for k, v in self.manifest.items()},
            "latent": {k: float(v) for k, v in self.latent.items()},
            "latent_exact": {k: f"{v.numerator}/{v.denominator}" for k, v in self.latent.items()},
            "manifest_total": float(self.manifest_total),
            "latent_total": float(self.latent_total),
            "rank_deficit_to_base": float(self.rank_deficit_to_base),
            "hot_cold_axis_total": float(self.hot_cold_axis_total),
            "dry_moist_axis_total": float(self.dry_moist_axis_total),
            "dominant_manifest_qualities": list(self.dominant_manifest_qualities),
            "letters": [lb.to_dict() for lb in self.letters],
        }


def analyze_mizan_word(
    arabic_text: str,
    *,
    strip_al: bool = True,
    deduplicate_repeats: bool = False,
    scheme: str = "kraus",
    ta_marbuta_as: str = "ha",
) -> MizanAnalysis:
    """Decompose an Arabic substance name via the Jābirian *Mīzān al-Ḥurūf* (``1:3:5:8 = 17``).

    Each consonant position ``p = 0, 1, 2, 3`` carries the four canonical *marātib* weights
    ``(1, 3, 5, 8)`` summing to ``17`` (cycling every 4 consonants for longer words, so
    ``base_total = 17 * ceil(n / 4)``).

    Two exact rational conservation laws hold simultaneously:
    1. **Rank-budget conservation:** ``manifest_total + rank_deficit_to_base == base_total``.
    2. **Opposing-axis *ẓāhir* + *bāṭin* conservation:** On each complementary pair
       ``(Hot, Cold)`` and ``(Dry, Moist)``, the latent (*bāṭin*) interior supplies the
       exact complement ``base_total - (manifest_a + manifest_b)`` to the weaker/contrary
       pole (split evenly on a tie), ensuring both axes sum identically to ``base_total``
       (``17``), and for any 4-consonant root (``manifest_total == 17``) both manifest and
       latent totals equal ``17`` (grand total ``34 = 2 * 17``).
    """
    s = scheme.strip().lower()
    if s not in JABIR_SCHEMES:
        raise ValueError(f"Unknown mīzān scheme {scheme!r}; expected one of {sorted(JABIR_SCHEMES)}")

    letters = normalize_arabic_mizan(
        arabic_text,
        strip_al=strip_al,
        deduplicate_repeats=deduplicate_repeats,
        ta_marbuta_as=ta_marbuta_as,
    )
    if not letters:
        raise ValueError(f"No valid Arabic abjad letters found in {arabic_text!r}")

    n_cycles = (len(letters) + 3) // 4
    base_total = Fraction(JABIR_CANONICAL_BASE * n_cycles, 1)

    manifest: dict[str, Fraction] = {
        "Hot": Fraction(0, 1),
        "Cold": Fraction(0, 1),
        "Dry": Fraction(0, 1),
        "Moist": Fraction(0, 1),
    }
    breakdowns: list[MizanLetterBreakdown] = []

    for idx, ch in enumerate(letters):
        entry = JABIR_ELEMENTAL_LETTERS[ch]
        qual = entry.quality_for(s)
        rank = (idx % 4) + 1
        weight = JABIR_MARTABA_WEIGHTS[idx % 4]
        manifest[qual] += Fraction(weight, 1)
        breakdowns.append(
            MizanLetterBreakdown(
                position=idx + 1,
                letter=ch,
                name=entry.name,
                quality=qual,
                martaba_rank=rank,
                martaba_weight=weight,
                degree_row=entry.degree_row,
                row_intensity=entry.row_intensity,
            )
        )

    manifest_total = sum(manifest.values(), Fraction(0, 1))
    rank_deficit = base_total - manifest_total

    # Latent (bāṭin) interior complements each opposing axis to base_total (17 * n_cycles)
    latent: dict[str, Fraction] = {
        "Hot": Fraction(0, 1),
        "Cold": Fraction(0, 1),
        "Dry": Fraction(0, 1),
        "Moist": Fraction(0, 1),
    }
    for pos_q, neg_q in (("Hot", "Cold"), ("Dry", "Moist")):
        axis_deficit = base_total - (manifest[pos_q] + manifest[neg_q])
        if manifest[pos_q] > manifest[neg_q]:
            latent[neg_q] = axis_deficit
        elif manifest[neg_q] > manifest[pos_q]:
            latent[pos_q] = axis_deficit
        else:
            latent[pos_q] = axis_deficit / 2
            latent[neg_q] = axis_deficit / 2

    latent_total = sum(latent.values(), Fraction(0, 1))
    hc_axis = manifest["Hot"] + manifest["Cold"] + latent["Hot"] + latent["Cold"]
    dm_axis = manifest["Dry"] + manifest["Moist"] + latent["Dry"] + latent["Moist"]

    max_m = max(manifest.values())
    dom = tuple(q for q in ("Hot", "Cold", "Dry", "Moist") if manifest[q] == max_m and max_m > 0)

    return MizanAnalysis(
        input_text=arabic_text,
        normalized_letters=letters,
        scheme=s,
        strip_al=strip_al,
        deduplicate_repeats=deduplicate_repeats,
        base_total=base_total,
        manifest=manifest,
        latent=latent,
        manifest_total=manifest_total,
        latent_total=latent_total,
        rank_deficit_to_base=rank_deficit,
        hot_cold_axis_total=hc_axis,
        dry_moist_axis_total=dm_axis,
        dominant_manifest_qualities=dom,
        letters=tuple(breakdowns),
    )


# ---------------------------------------------------------------------------
# Pillar 4: Classical Iatromathematical Melothesia, Planetary Humors & Phlebotomy
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ZodiacalMelothesia:
    """Classical *a capite ad calcem* zodiacal anatomy and Renaissance phlebotomy rulership."""

    sign: str
    sign_index: int
    latin_name: str
    element: str
    humor: str
    qualities: tuple[str, str]
    house_correspondence: int
    body_parts: tuple[str, ...]
    contraindicated_veins: tuple[str, ...]
    primary_sources: str

    def to_dict(self) -> dict[str, object]:
        return {
            "sign": self.sign,
            "sign_index": self.sign_index,
            "latin_name": self.latin_name,
            "element": self.element,
            "humor": self.humor,
            "qualities": list(self.qualities),
            "house_correspondence": self.house_correspondence,
            "body_parts": list(self.body_parts),
            "contraindicated_veins": list(self.contraindicated_veins),
            "primary_sources": self.primary_sources,
        }


ZODIACAL_MELOTHESIA: dict[str, ZodiacalMelothesia] = {
    "Aries": ZodiacalMelothesia(
        sign="Aries",
        sign_index=0,
        latin_name="Aries",
        element="Fire",
        humor="choleric",
        qualities=("hot", "dry"),
        house_correspondence=1,
        body_parts=("head", "face", "eyes", "ears", "brain"),
        contraindicated_veins=("cephalic vein", "head veins"),
        primary_sources="Manilius IV.704; Magini 1607 Book II, Cap. II (f. 44v) & Cap. XXVII (f. 77v)",
    ),
    "Taurus": ZodiacalMelothesia(
        sign="Taurus",
        sign_index=1,
        latin_name="Taurus",
        element="Earth",
        humor="melancholic",
        qualities=("cold", "dry"),
        house_correspondence=2,
        body_parts=("neck", "throat", "gullet", "cervical spine"),
        contraindicated_veins=("jugular veins", "throat veins"),
        primary_sources="Manilius IV.704; Magini 1607 Book II, Cap. II (f. 44v)",
    ),
    "Gemini": ZodiacalMelothesia(
        sign="Gemini",
        sign_index=2,
        latin_name="Gemini",
        element="Air",
        humor="sanguine",
        qualities=("hot", "moist"),
        house_correspondence=3,
        body_parts=("shoulders", "arms", "hands", "shoulder blades", "lungs"),
        contraindicated_veins=("basilic vein", "median cubital vein", "brachial veins"),
        primary_sources="Manilius IV.705; Magini 1607 Book II, Cap. II (f. 44v)",
    ),
    "Cancer": ZodiacalMelothesia(
        sign="Cancer",
        sign_index=3,
        latin_name="Cancer",
        element="Water",
        humor="phlegmatic",
        qualities=("cold", "moist"),
        house_correspondence=4,
        body_parts=("chest", "breasts", "lungs", "ribs", "liver", "spleen", "upper stomach"),
        contraindicated_veins=("pulmonary veins", "cardiac veins", "thoracic veins"),
        primary_sources="Manilius IV.705; Magini 1607 Book II, Cap. II (f. 44v) & Cap. XXVII (f. 77v)",
    ),
    "Leo": ZodiacalMelothesia(
        sign="Leo",
        sign_index=4,
        latin_name="Leo",
        element="Fire",
        humor="choleric",
        qualities=("hot", "dry"),
        house_correspondence=5,
        body_parts=("heart", "stomach", "back", "sides", "diaphragm", "spine"),
        contraindicated_veins=("cardiac vessels", "dorsal veins"),
        primary_sources="Manilius IV.706; Magini 1607 Book II, Cap. II (f. 44v)",
    ),
    "Virgo": ZodiacalMelothesia(
        sign="Virgo",
        sign_index=5,
        latin_name="Virgo",
        element="Earth",
        humor="melancholic",
        qualities=("cold", "dry"),
        house_correspondence=6,
        body_parts=("belly", "abdomen", "intestines", "bowels"),
        contraindicated_veins=("mesenteric vessels", "abdominal veins"),
        primary_sources="Manilius IV.706; Magini 1607 Book II, Cap. II (f. 44v)",
    ),
    "Libra": ZodiacalMelothesia(
        sign="Libra",
        sign_index=6,
        latin_name="Libra",
        element="Air",
        humor="sanguine",
        qualities=("hot", "moist"),
        house_correspondence=7,
        body_parts=("loins", "kidneys", "buttocks", "navel", "bladder", "lower belly"),
        contraindicated_veins=("gluteal veins", "lumbar veins"),
        primary_sources="Manilius IV.707; Magini 1607 Book II, Cap. II (f. 44v) & Cap. XXVII (f. 77v)",
    ),
    "Scorpio": ZodiacalMelothesia(
        sign="Scorpio",
        sign_index=7,
        latin_name="Scorpius",
        element="Water",
        humor="phlegmatic",
        qualities=("cold", "moist"),
        house_correspondence=8,
        body_parts=("groin", "genitals", "bladder", "anus", "pelvis"),
        contraindicated_veins=("pudendal veins", "inguinal veins"),
        primary_sources="Manilius IV.707; Magini 1607 Book II, Cap. II (f. 44v)",
    ),
    "Sagittarius": ZodiacalMelothesia(
        sign="Sagittarius",
        sign_index=8,
        latin_name="Sagittarius",
        element="Fire",
        humor="choleric",
        qualities=("hot", "dry"),
        house_correspondence=9,
        body_parts=("thighs", "hips", "femora"),
        contraindicated_veins=("femoral veins", "thigh veins"),
        primary_sources="Manilius IV.708; Magini 1607 Book II, Cap. II (f. 44v-45r) & Cap. XXVII (f. 77v)",
    ),
    "Capricorn": ZodiacalMelothesia(
        sign="Capricorn",
        sign_index=9,
        latin_name="Capricornus",
        element="Earth",
        humor="melancholic",
        qualities=("cold", "dry"),
        house_correspondence=10,
        body_parts=("knees", "hams", "patellae"),
        contraindicated_veins=("popliteal veins", "knee veins"),
        primary_sources="Manilius IV.708; Magini 1607 Book II, Cap. II (f. 45r)",
    ),
    "Aquarius": ZodiacalMelothesia(
        sign="Aquarius",
        sign_index=10,
        latin_name="Aquarius",
        element="Air",
        humor="sanguine",
        qualities=("hot", "moist"),
        house_correspondence=11,
        body_parts=("shins", "calves", "ankles", "lower legs", "tibiae"),
        contraindicated_veins=("saphenous vein", "tibial veins"),
        primary_sources="Manilius IV.708; Magini 1607 Book II, Cap. II (f. 45r) & Cap. XXVII (f. 77v)",
    ),
    "Pisces": ZodiacalMelothesia(
        sign="Pisces",
        sign_index=11,
        latin_name="Pisces",
        element="Water",
        humor="phlegmatic",
        qualities=("cold", "moist"),
        house_correspondence=12,
        body_parts=("feet", "toes", "soles"),
        contraindicated_veins=("pedal veins", "foot veins"),
        primary_sources="Manilius IV.709; Magini 1607 Book II, Cap. II (f. 45r) & Cap. XXVII (f. 77v)",
    ),
}


def zodiacal_melothesia(sign_or_lon: Union[str, int, float]) -> ZodiacalMelothesia:
    """Look up canonical zodiacal *melothesia* by sign name, abbreviation, glyph, index (0..11), or longitude."""
    if isinstance(sign_or_lon, bool):
        raise TypeError("sign_or_lon cannot be bool")
    if isinstance(sign_or_lon, int) and 0 <= sign_or_lon < 12:
        return ZODIACAL_MELOTHESIA[SIGNS[sign_or_lon]]
    if isinstance(sign_or_lon, (int, float)):
        return ZODIACAL_MELOTHESIA[sign_name(float(sign_or_lon))]
    if isinstance(sign_or_lon, str):
        key = sign_or_lon.strip()
        if key in ZODIACAL_MELOTHESIA:
            return ZODIACAL_MELOTHESIA[key]
        if key in SIGN_GLYPHS:
            return ZODIACAL_MELOTHESIA[SIGNS[SIGN_GLYPHS[key]]]
        low = key.lower()
        for idx, s in enumerate(SIGNS):
            if low == s.lower() or low == SIGNS_SHORT[idx].lower():
                return ZODIACAL_MELOTHESIA[s]
        for s, rec in ZODIACAL_MELOTHESIA.items():
            if low == rec.latin_name.lower():
                return rec
        raise ValueError(f"Unknown zodiac sign {sign_or_lon!r}")
    raise TypeError(f"Unsupported type for sign_or_lon: {type(sign_or_lon).__name__}")


@dataclass(frozen=True)
class PlanetaryHumor:
    """Classical planetary humoral temperament and organ rulerships (Ptolemy III.12 & Magini 1607 II.2)."""

    planet: str
    qualities: tuple[str, ...]
    humor: str
    temperament: str
    ptolemy_iii12_organs: tuple[str, ...]
    magini_1607_organs: tuple[str, ...]
    senses: tuple[str, ...]
    oriental_effect: str
    occidental_effect: str
    benefic_malefic: str
    primary_sources: str

    def to_dict(self) -> dict[str, object]:
        return {
            "planet": self.planet,
            "qualities": list(self.qualities),
            "humor": self.humor,
            "temperament": self.temperament,
            "ptolemy_iii12_organs": list(self.ptolemy_iii12_organs),
            "magini_1607_organs": list(self.magini_1607_organs),
            "senses": list(self.senses),
            "oriental_effect": self.oriental_effect,
            "occidental_effect": self.occidental_effect,
            "benefic_malefic": self.benefic_malefic,
            "primary_sources": self.primary_sources,
        }


PLANETARY_HUMORS: dict[str, PlanetaryHumor] = {
    "Saturn": PlanetaryHumor(
        planet="Saturn",
        qualities=("cold", "dry"),
        humor="black bile (melancholia)",
        temperament="melancholic",
        ptolemy_iii12_organs=("right ear", "spleen", "bladder", "phlegm", "bones"),
        magini_1607_organs=("spleen", "right ear", "bones", "urinary bladder", "teeth", "cartilage", "ligaments"),
        senses=("hearing (right ear)",),
        oriental_effect="colder and more humid (Magini II.1 / Ptolemy III.11)",
        occidental_effect="drier and cold-constricted",
        benefic_malefic="malefic",
        primary_sources="Ptolemy Tetrabiblos I.4, III.11-12; Magini 1607 Book II, Cap. I-II (ff. 43v-45r)",
    ),
    "Jupiter": PlanetaryHumor(
        planet="Jupiter",
        qualities=("hot", "moist"),
        humor="blood (sanguis)",
        temperament="sanguine",
        ptolemy_iii12_organs=("touch", "lungs", "arteries", "semen"),
        magini_1607_organs=("liver", "flesh", "blood", "veins", "pulse"),
        senses=("touch",),
        oriental_effect="warmer and moister (temperate sanguine)",
        occidental_effect="more humid",
        benefic_malefic="benefic",
        primary_sources="Ptolemy Tetrabiblos I.4, III.11-12; Magini 1607 Book II, Cap. I-II (ff. 43v-45r)",
    ),
    "Mars": PlanetaryHumor(
        planet="Mars",
        qualities=("hot", "dry"),
        humor="yellow bile (cholera)",
        temperament="choleric",
        ptolemy_iii12_organs=("left ear", "kidneys", "veins", "genitals"),
        magini_1607_organs=("gallbladder", "kidneys", "intestines", "seat", "left ear"),
        senses=("hearing (left ear)",),
        oriental_effect="hotter and drier in excess",
        occidental_effect="predominantly dry",
        benefic_malefic="malefic",
        primary_sources="Ptolemy Tetrabiblos I.4, III.11-12; Magini 1607 Book II, Cap. I-II (ff. 43v-45r)",
    ),
    "Sun": PlanetaryHumor(
        planet="Sun",
        qualities=("hot", "dry"),
        humor="temperate yellow bile / vital heat",
        temperament="choleric (moderate)",
        ptolemy_iii12_organs=("sight", "brain", "heart", "sinews", "all right-hand parts"),
        magini_1607_organs=("right eye", "heart", "arteries", "right side of the body"),
        senses=("sight (right eye)",),
        oriental_effect="vital warming and moderate drying",
        occidental_effect="modulated by zodiacal seasonal quadrant",
        benefic_malefic="luminary",
        primary_sources="Ptolemy Tetrabiblos I.4, III.12; Magini 1607 Book II, Cap. I-II (ff. 43v-45r)",
    ),
    "Venus": PlanetaryHumor(
        planet="Venus",
        qualities=("warm", "moist"),
        humor="natural phlegm / temperate sanguine-phlegmatic",
        temperament="phlegmatic-temperate",
        ptolemy_iii12_organs=("smell", "liver", "flesh"),
        magini_1607_organs=("generative vessels", "reproductive organs", "kidneys", "lips", "olfactory organs"),
        senses=("smell", "taste"),
        oriental_effect="warm and moist, tending toward temperate sanguine",
        occidental_effect="more humid and phlegmatic",
        benefic_malefic="benefic",
        primary_sources="Ptolemy Tetrabiblos I.4, III.12; Magini 1607 Book II, Cap. I-II (ff. 43v-45r)",
    ),
    "Mercury": PlanetaryHumor(
        planet="Mercury",
        qualities=("variable", "dry"),
        humor="mixed / mutable (conforms to aspecting planets)",
        temperament="variable",
        ptolemy_iii12_organs=("speech and thought", "tongue", "bile", "buttocks"),
        magini_1607_organs=("brain", "tongue", "nerves", "imagination", "hands"),
        senses=("speech", "intellect"),
        oriental_effect="inclining toward warmth",
        occidental_effect="inclining toward dryness",
        benefic_malefic="neutral",
        primary_sources="Ptolemy Tetrabiblos I.4, III.11-12; Magini 1607 Book II, Cap. I-II (ff. 43v-45v)",
    ),
    "Moon": PlanetaryHumor(
        planet="Moon",
        qualities=("cold", "moist"),
        humor="phlegm (pituita)",
        temperament="phlegmatic",
        ptolemy_iii12_organs=("taste", "esophagus", "stomach", "belly", "womb", "all left-hand parts"),
        magini_1607_organs=("brain", "left eye", "stomach", "belly", "womb", "left side of the body"),
        senses=("taste",),
        oriental_effect="phase-dependent: Q1 cold-moist, Q2 hot-moist, Q3 hot-dry, Q4 cold-dry (Magini II.1)",
        occidental_effect="waning quarters draw down moisture and vital strength",
        benefic_malefic="luminary",
        primary_sources="Ptolemy Tetrabiblos I.4, III.12; Magini 1607 Book II, Cap. I-II (ff. 43v-45v)",
    ),
}


def planetary_humors(planet: Optional[str] = None) -> Union[PlanetaryHumor, dict[str, PlanetaryHumor]]:
    """Return classical humoral and organ rulerships for one classical planet or all seven."""
    if planet is None:
        return dict(PLANETARY_HUMORS)
    low = planet.strip().lower()
    for name, rec in PLANETARY_HUMORS.items():
        if name.lower() == low:
            return rec
    raise ValueError(f"Unknown classical planet {planet!r}; expected one of {list(PLANETARY_HUMORS)}")


PHLEBOTOMY_AGE_QUARTERS: dict[int, str] = {
    1: "youth",
    2: "young_adult",
    3: "mature",
    4: "elderly",
}
"""Magini (1607), Book II, Cap. XXVII (f. 77r) lunar-quarter correspondence to patient age groups."""

BODY_PART_SIGN_ALIASES: dict[str, str] = {
    # Aries
    "head": "Aries", "face": "Aries", "eye": "Aries", "eyes": "Aries", "ear": "Aries",
    "ears": "Aries", "brain": "Aries", "cephalic": "Aries", "cephalic vein": "Aries",
    # Taurus
    "neck": "Taurus", "throat": "Taurus", "gullet": "Taurus", "jugular": "Taurus", "jugular vein": "Taurus",
    # Gemini
    "shoulder": "Gemini", "shoulders": "Gemini", "arm": "Gemini", "arms": "Gemini",
    "hand": "Gemini", "hands": "Gemini", "basilic": "Gemini", "basilic vein": "Gemini",
    "median": "Gemini", "median cubital vein": "Gemini", "brachial": "Gemini",
    # Cancer
    "chest": "Cancer", "breast": "Cancer", "breasts": "Cancer", "lung": "Cancer",
    "lungs": "Cancer", "rib": "Cancer", "ribs": "Cancer", "liver": "Cancer", "spleen": "Cancer",
    "pulmonary": "Cancer", "pulmonary vein": "Cancer",
    # Leo
    "heart": "Leo", "stomach": "Leo", "back": "Leo", "spine": "Leo", "diaphragm": "Leo", "cardiac": "Leo",
    # Virgo
    "belly": "Virgo", "abdomen": "Virgo", "intestine": "Virgo", "intestines": "Virgo", "bowels": "Virgo",
    # Libra
    "loin": "Libra", "loins": "Libra", "kidney": "Libra", "kidneys": "Libra",
    "buttock": "Libra", "buttocks": "Libra", "nates": "Libra", "navel": "Libra",
    # Scorpio
    "groin": "Scorpio", "genitals": "Scorpio", "bladder": "Scorpio", "anus": "Scorpio", "pelvis": "Scorpio",
    # Sagittarius
    "thigh": "Sagittarius", "thighs": "Sagittarius", "hip": "Sagittarius", "hips": "Sagittarius",
    "femoral": "Sagittarius", "femoral vein": "Sagittarius", "coxae": "Sagittarius",
    # Capricorn
    "knee": "Capricorn", "knees": "Capricorn", "ham": "Capricorn", "hams": "Capricorn",
    "popliteal": "Capricorn", "popliteal vein": "Capricorn",
    # Aquarius
    "shin": "Aquarius", "shins": "Aquarius", "calf": "Aquarius", "calves": "Aquarius",
    "ankle": "Aquarius", "ankles": "Aquarius", "leg": "Aquarius", "legs": "Aquarius",
    "tibia": "Aquarius", "tibiae": "Aquarius", "saphenous": "Aquarius", "saphenous vein": "Aquarius",
    # Pisces
    "foot": "Pisces", "feet": "Pisces", "toe": "Pisces", "toes": "Pisces",
    "pedal": "Pisces", "pedal vein": "Pisces",
}


def body_part_to_sign(body_part: str) -> str:
    """Resolve an anatomical region or vein name to its governing zodiacal sign."""
    key = " ".join(body_part.strip().lower().split())
    if key in BODY_PART_SIGN_ALIASES:
        return BODY_PART_SIGN_ALIASES[key]
    for sign, rec in ZODIACAL_MELOTHESIA.items():
        if key == sign.lower() or key in rec.body_parts or key in rec.contraindicated_veins:
            return sign
    raise ValueError(
        f"Unrecognized anatomical body part or vein {body_part!r}; "
        f"examples: 'head', 'cephalic vein', 'arm', 'chest', 'kidneys', 'thigh', 'shin', 'foot'"
    )


@dataclass(frozen=True)
class PhlebotomyAuditResult:
    """Renaissance *phlebotomia* (bloodletting) astrological safety audit (Magini 1607 II.27)."""

    jd_ut: float
    date_local: str
    target_body_part: str
    target_sign: str
    moon_lon: float
    moon_lon_formatted: str
    moon_sign: str
    moon_sign_body_parts: tuple[str, ...]
    moon_sign_contraindicated: bool
    lunar_quarter: int  # 1..4
    recommended_age_group: str
    patient_age_group: Optional[str]
    age_quarter_match: Optional[bool]
    malefic_warnings: tuple[str, ...]
    benefic_supports: tuple[str, ...]
    verdict: str  # "contraindicated" | "caution" | "favorable"
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "jd_ut": round(self.jd_ut, 6),
            "date_local": self.date_local,
            "target_body_part": self.target_body_part,
            "target_sign": self.target_sign,
            "moon_lon": round(self.moon_lon, 5),
            "moon_lon_formatted": self.moon_lon_formatted,
            "moon_sign": self.moon_sign,
            "moon_sign_body_parts": list(self.moon_sign_body_parts),
            "moon_sign_contraindicated": self.moon_sign_contraindicated,
            "lunar_quarter": self.lunar_quarter,
            "recommended_age_group": self.recommended_age_group,
            "patient_age_group": self.patient_age_group,
            "age_quarter_match": self.age_quarter_match,
            "malefic_warnings": list(self.malefic_warnings),
            "benefic_supports": list(self.benefic_supports),
            "verdict": self.verdict,
            "reasons": list(self.reasons),
        }


def phlebotomy_safety_audit(
    jd_ut: float,
    target_body_part: str,
    *,
    patient_age_group: Optional[str] = None,
    aspect_orb_deg: float = 6.0,
    square_applying_orb_deg: float = 12.0,
    square_separating_orb_deg: float = 8.0,
    tz_hours: float = 0.0,
    calendar: str = "historical",
) -> PhlebotomyAuditResult:
    """Audit an instant for bloodletting (*phlebotomia*) under classical *melothesia* & Magini II.27.

    Enforces:
    1. **Primary lunar-sign rule** (Pseudo-Ptolemy *Centiloquium* Aph. 20; Magini 1607 f. 77v):
       never incise the body part ruled by the Moon's current zodiacal sign.
    2. **Malefic lunar affliction check** (Magini 1607 f. 77r):
       - Conjunction/opposition of Moon to Saturn, Mars, or the Lunar Nodes within ``13°`` (~1 day).
       - Square of Moon to Saturn or Mars within Magini's asymmetric ``12°`` applying / ``8°``
         separating orb.
    3. **Benefic support check** (Magini 1607 f. 77r):
       - Conjunction, trine, sextile, or square to Jupiter or uncombust Venus (``> 8.5°`` from Sun),
         plus Sun trine/sextile Moon.
    4. **Lunar-quarter age congruence** (Magini 1607 f. 77r):
       - Q1 ``0°..90°`` youth, Q2 ``90°..180°`` young_adult, Q3 ``180°..270°`` mature,
         Q4 ``270°..360°`` elderly.
    """
    target_sign = body_part_to_sign(target_body_part)
    moon = planet_state(jd_ut, "Moon")
    sun = planet_state(jd_ut, "Sun")
    m_sign = sign_name(moon.lon)
    m_melo = ZODIACAL_MELOTHESIA[m_sign]
    moon_in_target = m_sign == target_sign

    elong = norm360(moon.lon - sun.lon)
    quarter = min(4, int(elong // 90.0) + 1)
    rec_age = PHLEBOTOMY_AGE_QUARTERS[quarter]
    age_match: Optional[bool] = None
    norm_age: Optional[str] = None
    if patient_age_group is not None:
        norm_age = patient_age_group.strip().lower()
        valid_ages = set(PHLEBOTOMY_AGE_QUARTERS.values())
        if norm_age not in valid_ages:
            raise ValueError(f"Unknown patient_age_group {patient_age_group!r}; expected one of {sorted(valid_ages)}")
        age_match = norm_age == rec_age

    malefic_warnings: list[str] = []
    benefic_supports: list[str] = []
    reasons: list[str] = []

    if moon_in_target:
        reasons.append(
            f"HARD PROHIBITION: Moon is in {m_sign} ({format_lon(moon.lon)}), which rules {target_body_part} "
            f"(Pseudo-Ptolemy Centiloquium Aph. 20; Magini 1607 II.27, f. 77v)."
        )

    # Check Saturn, Mars, and Lunar Nodes
    node_lon = planet_state(jd_ut, "MeanNode").lon
    malefic_points: dict[str, tuple[float, float]] = {
        "Saturn": (planet_state(jd_ut, "Saturn").lon, planet_state(jd_ut, "Saturn").speed),
        "Mars": (planet_state(jd_ut, "Mars").lon, planet_state(jd_ut, "Mars").speed),
        "NorthNode": (node_lon, -0.053),
        "SouthNode": (norm360(node_lon + 180.0), -0.053),
    }
    conj_opp_orb = 13.0  # ~1 day before and after per Magini f. 77r
    for name, (plon, _pspd) in malefic_points.items():
        diff_signed = signed_diff(moon.lon, plon)  # >0 means Moon ahead (separating from conj)
        sep = abs(diff_signed)
        if sep <= conj_opp_orb:
            msg = f"Moon conjunction {name} (orb {sep:.2f}° <= 13° ~ 1 day)"
            malefic_warnings.append(msg)
            reasons.append(msg)
        elif abs(sep - 180.0) <= conj_opp_orb:
            msg = f"Moon opposition {name} (orb {abs(sep - 180.0):.2f}° <= 13° ~ 1 day)"
            malefic_warnings.append(msg)
            reasons.append(msg)
        if name in ("Saturn", "Mars"):
            # Two square points: plon + 90 and plon + 270
            for sq_off in (90.0, 270.0):
                sq_pt = norm360(plon + sq_off)
                rel = signed_diff(moon.lon, sq_pt)  # negative = applying, positive = separating
                if -square_applying_orb_deg <= rel <= square_separating_orb_deg:
                    phase_tag = "applying" if rel < 0 else "separating"
                    msg = f"Moon square {name} ({phase_tag} orb {abs(rel):.2f}°; Magini limit 12° app / 8° sep)"
                    malefic_warnings.append(msg)
                    reasons.append(msg)

    # Check Jupiter, Venus (uncombust > 8.5° from Sun), and Sun trine/sextile
    for bname in ("Jupiter", "Venus"):
        bst = planet_state(jd_ut, bname)
        combust = bname == "Venus" and abs(signed_diff(bst.lon, sun.lon)) <= 8.5
        sep = abs(signed_diff(moon.lon, bst.lon))
        for ang, aname in ((0, "conjunction"), (60, "sextile"), (90, "square"), (120, "trine")):
            if abs(sep - ang) <= aspect_orb_deg:
                if combust:
                    msg = f"Venus {aname} Moon discounted: Venus combust ({abs(signed_diff(bst.lon, sun.lon)):.2f}° from Sun)"
                    reasons.append(msg)
                else:
                    msg = f"Benefic support: Moon {aname} {bname} (orb {abs(sep - ang):.2f}°)"
                    benefic_supports.append(msg)
                    reasons.append(msg)

    sun_sep = abs(signed_diff(moon.lon, sun.lon))
    for ang, aname in ((60, "sextile"), (120, "trine")):
        if abs(sun_sep - ang) <= aspect_orb_deg:
            msg = f"Laudable solar support: Moon {aname} Sun (orb {abs(sun_sep - ang):.2f}°)"
            benefic_supports.append(msg)
            reasons.append(msg)

    if age_match is False:
        reasons.append(
            f"Lunar quarter Q{quarter} favors {rec_age!r}, whereas patient age group is {norm_age!r} (Magini II.27, f. 77r)."
        )

    if moon_in_target or malefic_warnings:
        verdict = "contraindicated"
    elif age_match is False:
        verdict = "caution"
    else:
        verdict = "favorable"
        if not reasons:
            reasons.append(
                f"Moon in {m_sign} (clear of target sign {target_sign}) and unafflicted by Saturn, Mars, or the Nodes."
            )

    return PhlebotomyAuditResult(
        jd_ut=jd_ut,
        date_local=format_jd(jd_ut, calendar=calendar, tz_hours=tz_hours),
        target_body_part=target_body_part,
        target_sign=target_sign,
        moon_lon=moon.lon,
        moon_lon_formatted=format_lon(moon.lon),
        moon_sign=m_sign,
        moon_sign_body_parts=m_melo.body_parts,
        moon_sign_contraindicated=moon_in_target,
        lunar_quarter=quarter,
        recommended_age_group=rec_age,
        patient_age_group=norm_age,
        age_quarter_match=age_match,
        malefic_warnings=tuple(malefic_warnings),
        benefic_supports=tuple(benefic_supports),
        verdict=verdict,
        reasons=tuple(reasons),
    )


__all__ = [
    # Pillar 1: Magini (1607) 16-point dies critici & Galen's Medicinal Month
    "MEAN_LUNAR_RATE_DEG_PER_DAY",
    "MEAN_TROPICAL_MONTH_DAYS",
    "MEAN_SYNODIC_MONTH_DAYS",
    "MEAN_ANOMALISTIC_MONTH_DAYS",
    "GALEN_ZODIACAL_MONTH_DAYS",
    "GALEN_ILLUMINATION_MONTH_DAYS",
    "GALEN_ILLUMINATION_MONTH_ALT_DAYS",
    "GALEN_MEDICINAL_MONTH_EXACT",
    "GALEN_MEDICINAL_MONTH_DAYS",
    "GALEN_MEDICINAL_MONTH_26D22H30M_EXACT",
    "GALEN_MEDICINAL_MONTH_26D22H30M_DAYS",
    "GALEN_HEBDOMADA_EXACT",
    "MAGINI_16_STATIONS",
    "MAGINI_1607_BENCHMARKS",
    "GalenMedicinalDay",
    "AspectContact",
    "MaginiCriticalStation",
    "MaginiCriticalSchedule",
    "PerigeeApogeeComparison",
    "MaginiBenchmarkStation",
    "MaginiBenchmark",
    "MaginiBenchmarkVerification",
    "galen_medicinal_month_table",
    "compute_magini_dies_critici",
    "compare_perigee_apogee_crises",
    "get_magini_benchmark",
    "verify_magini_benchmark",
    # Pillar 2: al-Kindī geometric pharmacology
    "ALKINDI_DEGREE_RATIOS",
    "ALKINDI_SUBDEGREES",
    "AlKindiDegreeResult",
    "AlKindiIngredient",
    "AlKindiCompoundResult",
    "alkindi_ratio_from_degree",
    "alkindi_subdegree_exponent",
    "alkindi_degree_from_parts",
    "alkindi_compound_mixture",
    # Pillar 3: Jābirian Mīzān al-Ḥurūf (1:3:5:8 = 17)
    "JABIR_MARTABA_WEIGHTS",
    "JABIR_CANONICAL_BASE",
    "JABIR_MAGIC_SQUARE_GNOMON",
    "JABIR_MAGIC_SQUARE_LETTERS_SUM",
    "JABIR_ABJAD_SEQUENCE",
    "JABIR_SCHEMES",
    "JABIR_ELEMENTAL_LETTERS",
    "JABIR_METAL_BENCHMARKS",
    "JabirLetterEntry",
    "MizanLetterBreakdown",
    "MizanAnalysis",
    "normalize_arabic_mizan",
    "analyze_mizan_word",
    # Pillar 4: Classical melothesia, planetary humors & phlebotomy safety
    "ZODIACAL_MELOTHESIA",
    "PLANETARY_HUMORS",
    "PHLEBOTOMY_AGE_QUARTERS",
    "BODY_PART_SIGN_ALIASES",
    "ZodiacalMelothesia",
    "PlanetaryHumor",
    "PhlebotomyAuditResult",
    "zodiacal_melothesia",
    "planetary_humors",
    "body_part_to_sign",
    "phlebotomy_safety_audit",
]
