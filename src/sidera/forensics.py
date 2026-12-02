"""Manuscript horoscope forensic solver.

Automates the four recurring computational diagnostics faced by translators and
historians editing Greek, Arabic, and Latin astrological manuscripts:

  1. Backwards latitude & Ptolemy 7-Clime / medieval city fitting from (ASC, MC).
  2. Exact date/time reconstruction from manuscript Moon + planetary longitudes
     across tropical and Sasanian sidereal zodiacs, with automated Abjad scribal-slip
     checks on any outlier planet.
  3. Multi-chart excess-of-revolution chain auditing (OA vs. RAMC advancement across
     Sasanian, Abu Ma'shar, Masha'allah, and tropical year lengths), automatically
     detecting single corrupted middle entries that cause anti-correlated pairwise
     anomalies (such as Musa b. Nawbakht's 940-941-942 Ascendant sequence).
  4. Stated solar-hour vs. drawn-Ascendant verification for historical ingresses.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .abjad import AbjadNeighbor, explain_degree_discrepancy
from .core import (
    LatitudeSolution,
    asc_from_oa,
    asc_from_ramc,
    format_lon,
    mc_from_ramc,
    mean_obliquity,
    norm360,
    oblique_ascension,
    signed_diff,
    solve_latitude_from_asc_mc,
)
from .ephem import all_planets, angles_at, format_jd, julday, planet_state

# Historical reference latitudes: Ptolemy's 7 Climes + key centers of astral science
CLIMES_AND_CITIES: tuple[tuple[str, float, Optional[float]], ...] = (
    ("Equator (Middle of the Earth)", 0.00, None),
    ("Clime I (Meroe, 13h longest day)", 16.45, None),
    ("Mecca", 21.42, 39.83),
    ("Ujjain / Arin (Indian prime meridian)", 23.18, 75.78),
    ("Clime II (Syene, 13.5h)", 23.85, None),
    ("Cairo / Fustat", 30.04, 31.24),
    ("Clime III (Lower Egypt / Alexandria, 14h)", 30.37, 29.92),
    ("Jerusalem", 31.78, 35.22),
    ("Damascus", 33.51, 36.29),
    ("Baghdad", 33.31, 44.37),
    ("Kufa / Babylon", 32.03, 44.40),
    ("Clime IV (Rhodes / Middle of 4th Clime, 14.5h)", 36.00, None),
    ("Raqqa (al-Battani)", 35.95, 39.01),
    ("Nishapur / Balkh (Khurasan)", 36.45, 62.80),
    ("Cordoba", 37.88, -4.78),
    ("Toledo", 39.86, -4.02),
    ("Clime V (Hellespont / Rome, 15h)", 40.93, 12.50),
    ("Constantinople", 41.01, 28.98),
    ("Clime VI (Mid-Pontus / Florence-Venice, 15.5h)", 45.02, 11.25),
    ("Clime VII (Borysthenes / Paris, 16h)", 48.53, 2.35),
)

EXCESS_YEAR_MODELS: dict[str, float] = {
    "tropical_modern": 365.24219,
    "julian": 365.25000,
    "sasanian_zij_al_shah": 365.2584375,
    "abu_mashar": 365.25900,
    "mashaallah_93d15m": 365.0 + 93.25 / 360.0,  # 365.25902778
    "musa_ch7_derived": 131493630.0 / 360000.0,  # 365.26008333
}


@dataclass(frozen=True)
class GeometryAudit:
    solution: LatitudeSolution
    nearest_climes: list[tuple[str, float]]
    abjad_asc_candidates: list[tuple[AbjadNeighbor, LatitudeSolution]] = field(default_factory=list)


def solve_chart_geometry(
    asc_deg: float,
    mc_deg: float,
    year: float = 800.0,
    eps_deg: Optional[float] = None,
    check_abjad_if_unusual: bool = True,
) -> GeometryAudit:
    """Solve implied latitude from manuscript (ASC, MC) and rank nearest historical climes/cities.

    If the implied latitude is impossible or lies outside classical Middle Eastern/Mediterranean
    climes (< 15° or > 52° N), automatically checks whether a 1-step Arabic Abjad slip in the
    Ascendant degree produces a clean classical latitude.
    """
    eps = eps_deg if eps_deg is not None else mean_obliquity(year)
    sol = solve_latitude_from_asc_mc(asc_deg, mc_deg, eps_deg=eps)

    nearest: list[tuple[str, float]] = []
    if sol.feasible and sol.latitude_deg is not None:
        nearest = sorted(
            [(name, abs(lat - sol.latitude_deg)) for name, lat, _ in CLIMES_AND_CITIES],
            key=lambda x: x[1],
        )[:5]

    abjad_cands: list[tuple[AbjadNeighbor, LatitudeSolution]] = []
    unusual = (not sol.feasible) or (sol.latitude_deg is not None and not (15.0 <= sol.latitude_deg <= 52.0))
    if check_abjad_if_unusual and unusual:
        sign_base = int(norm360(asc_deg) // 30.0) * 30.0
        deg_in_sign = norm360(asc_deg) - sign_base
        deg_int = int(deg_in_sign)
        deg_frac = deg_in_sign - deg_int
        from .abjad import abjad_neighbors

        for nb in abjad_neighbors(deg_int, max_val=29, include_tens_verbal=True):
            cand_asc = norm360(sign_base + nb.candidate + deg_frac)
            csol = solve_latitude_from_asc_mc(cand_asc, mc_deg, eps_deg=eps)
            if csol.feasible and csol.latitude_deg is not None and 15.0 <= csol.latitude_deg <= 45.0:
                abjad_cands.append((nb, csol))

    return GeometryAudit(solution=sol, nearest_climes=nearest, abjad_asc_candidates=abjad_cands)


@dataclass(frozen=True)
class PlanetResidual:
    planet: str
    stated_deg: float
    computed_deg: float
    diff_deg: float  # computed - stated
    abjad_explanations: list[AbjadNeighbor]


@dataclass(frozen=True)
class ChartReconstruction:
    jd_ut: float
    date_ut: str
    zodiac: str
    sun_deg: float
    residuals: list[PlanetResidual]
    asc_by_city: dict[str, float]


def reconstruct_chart_from_moon(
    year: int,
    moon_lon_deg: float,
    stated_planets: dict[str, float],
    approx_month: int = 3,
    approx_day: int = 20,
    zodiac: str = "sassanian",
    calendar: str = "historical",
    ref_lon_deg: float = 44.37,
) -> ChartReconstruction:
    """Pin an undated medieval chart to the exact instant matching its stated Moon longitude.

    Recomputes all classical planets at that instant, measures residuals (computed − stated),
    checks Arabic Abjad / scribal explanations on any planet deviating by > 2°, and reports
    the computed Ascendant across key latitudes (Equator, Mecca, Baghdad, 36° N).
    """
    jd = julday(year, approx_month, approx_day, 0.0, calendar=calendar)
    for _ in range(60):
        m = planet_state(jd, "Moon", zodiac=zodiac)
        diff = signed_diff(m.lon, moon_lon_deg)
        jd -= diff / max(m.speed, 11.5)
        if abs(diff) < 1e-6:
            break

    computed = all_planets(jd, zodiac=zodiac, include_nodes=True)
    residuals: list[PlanetResidual] = []
    for name, stated in stated_planets.items():
        key = "MeanNode" if name.lower() in ("node", "meannode", "head", "rahu") else name
        if key not in computed:
            continue
        comp_lon = computed[key].lon
        diff = signed_diff(comp_lon, stated)
        explanations: list[AbjadNeighbor] = []
        if abs(diff) > 2.0 and int(norm360(comp_lon) // 30) == int(norm360(stated) // 30):
            explanations = explain_degree_discrepancy(stated % 30.0, comp_lon % 30.0, tolerance_deg=2.0)
        residuals.append(
            PlanetResidual(
                planet=name,
                stated_deg=norm360(stated),
                computed_deg=comp_lon,
                diff_deg=diff,
                abjad_explanations=explanations,
            )
        )

    asc_cities: dict[str, float] = {}
    for cname, clat, clon in (
        ("Equator (0°)", 0.0, ref_lon_deg),
        ("Mecca (21.4°N)", 21.42, 39.83),
        ("Baghdad (33.3°N)", 33.31, 44.37),
        ("4th Clime (36.0°N)", 36.00, ref_lon_deg),
    ):
        asc_deg, _ = angles_at(jd, clat, clon, zodiac=zodiac)
        asc_cities[cname] = asc_deg

    return ChartReconstruction(
        jd_ut=jd,
        date_ut=format_jd(jd, calendar=calendar),
        zodiac=zodiac,
        sun_deg=computed["Sun"].lon,
        residuals=residuals,
        asc_by_city=asc_cities,
    )


@dataclass(frozen=True)
class StepAudit:
    year_from: int
    year_to: int
    years_elapsed: int
    oa_jump_deg: float
    oa_per_year_deg: float
    expected_oa_per_year_deg: float
    residual_deg: float


@dataclass(frozen=True)
class EmendationSuggestion:
    year: int
    stated_asc_deg: float
    suggested_asc_deg: float
    neighbor: AbjadNeighbor
    old_steps_deg: tuple[float, ...]
    new_steps_deg: tuple[float, ...]
    max_abs_error_after_deg: float


@dataclass(frozen=True)
class ChainAudit:
    latitude_deg: float
    year_model: str
    expected_excess_deg: float
    obliquity_deg: float
    pairwise_steps: list[StepAudit]
    end_to_end_oa_per_year_deg: float
    end_to_end_residual_deg: float
    emendations: list[EmendationSuggestion]
    predictions_from_root: dict[int, tuple[float, float]]  # year -> (predicted_deg, pred - stated)


def audit_excess_chain(
    entries: list[tuple[int, float]],
    latitude_deg: float = 33.31,
    year_model: str = "sasanian_zij_al_shah",
    eps_deg: Optional[float] = None,
) -> ChainAudit:
    """Audit a multi-year sequence of (year, ascendant_deg) charts for excess of revolution.

    Computes:
      1. Pairwise consecutive OA jumps (and per-year OA advance vs. expected excess);
      2. End-to-end multi-year average advance (revealing anti-correlated canceling errors);
      3. Direct forward projection from the first chart to every subsequent chart;
      4. Automated single-chart paleographic emendations (Arabic Abjad & tens-digit slips)
         for any anomalous intermediate chart whose correction brings all adjacent steps
         within 5° of the expected annual excess.
    """
    if len(entries) < 2:
        raise ValueError("Need at least two (year, asc_deg) entries to audit a chain.")
    ordered = sorted(entries, key=lambda x: x[0])
    if year_model not in EXCESS_YEAR_MODELS:
        raise ValueError(f"Unknown year_model: {year_model!r}. Choices: {list(EXCESS_YEAR_MODELS)}")
    year_len = EXCESS_YEAR_MODELS[year_model]
    expected_ex = (year_len - 365.0) * 360.0
    avg_year = sum(y for y, _ in ordered) / len(ordered)
    eps = eps_deg if eps_deg is not None else mean_obliquity(avg_year)

    oas = [oblique_ascension(asc, latitude_deg, eps) for _, asc in ordered]

    pairwise: list[StepAudit] = []
    for i in range(len(ordered) - 1):
        y0, _ = ordered[i]
        y1, _ = ordered[i + 1]
        dt = y1 - y0
        if dt <= 0:
            raise ValueError(f"Years must be strictly increasing: {y0} -> {y1}")
        raw_jump = norm360(oas[i + 1] - oas[i])
        # Unwrap against expected multi-year advance
        expected_total = dt * expected_ex
        turns = round((expected_total - raw_jump) / 360.0)
        unwrapped = raw_jump + 360.0 * turns
        per_yr = unwrapped / dt
        pairwise.append(
            StepAudit(
                year_from=y0,
                year_to=y1,
                years_elapsed=dt,
                oa_jump_deg=unwrapped,
                oa_per_year_deg=per_yr,
                expected_oa_per_year_deg=expected_ex,
                residual_deg=per_yr - expected_ex,
            )
        )

    # End-to-end span
    total_dt = ordered[-1][0] - ordered[0][0]
    total_raw = norm360(oas[-1] - oas[0])
    total_expected = total_dt * expected_ex
    total_turns = round((total_expected - total_raw) / 360.0)
    end_to_end_per_yr = (total_raw + 360.0 * total_turns) / total_dt

    # Root projection
    y_root, _ = ordered[0]
    oa_root = oas[0]
    preds: dict[int, tuple[float, float]] = {}
    for y, stated in ordered[1:]:
        n = y - y_root
        pred_oa = norm360(oa_root + n * expected_ex)
        pred_asc = asc_from_oa(pred_oa, latitude_deg, eps)
        preds[y] = (pred_asc, signed_diff(pred_asc, stated))

    # Emendation search for any intermediate entry sitting between two anomalous steps
    emendations: list[EmendationSuggestion] = []
    from .abjad import abjad_neighbors

    for idx in range(1, len(ordered) - 1):
        left_res = pairwise[idx - 1].residual_deg
        right_res = pairwise[idx].residual_deg
        if abs(left_res) < 5.0 and abs(right_res) < 5.0:
            continue
        y_mid, asc_mid = ordered[idx]
        sign_base = int(norm360(asc_mid) // 30.0) * 30.0
        deg_in_sign = norm360(asc_mid) - sign_base
        deg_int = int(deg_in_sign)
        deg_frac = deg_in_sign - deg_int

        for nb in abjad_neighbors(deg_int, max_val=29, include_tens_verbal=True):
            cand_asc = norm360(sign_base + nb.candidate + deg_frac)
            cand_oa = oblique_ascension(cand_asc, latitude_deg, eps)

            dt_l = y_mid - ordered[idx - 1][0]
            dt_r = ordered[idx + 1][0] - y_mid

            raw_l = norm360(cand_oa - oas[idx - 1])
            turns_l = round((dt_l * expected_ex - raw_l) / 360.0)
            per_l = (raw_l + 360.0 * turns_l) / dt_l

            raw_r = norm360(oas[idx + 1] - cand_oa)
            turns_r = round((dt_r * expected_ex - raw_r) / 360.0)
            per_r = (raw_r + 360.0 * turns_r) / dt_r

            max_err = max(abs(per_l - expected_ex), abs(per_r - expected_ex))
            old_max = max(abs(left_res), abs(right_res))
            if max_err < old_max - 3.0 and max_err <= 8.5:
                emendations.append(
                    EmendationSuggestion(
                        year=y_mid,
                        stated_asc_deg=asc_mid,
                        suggested_asc_deg=cand_asc,
                        neighbor=nb,
                        old_steps_deg=(pairwise[idx - 1].oa_per_year_deg, pairwise[idx].oa_per_year_deg),
                        new_steps_deg=(per_l, per_r),
                        max_abs_error_after_deg=max_err,
                    )
                )

    emendations.sort(key=lambda e: e.max_abs_error_after_deg)
    return ChainAudit(
        latitude_deg=latitude_deg,
        year_model=year_model,
        expected_excess_deg=expected_ex,
        obliquity_deg=eps,
        pairwise_steps=pairwise,
        end_to_end_oa_per_year_deg=end_to_end_per_yr,
        end_to_end_residual_deg=end_to_end_per_yr - expected_ex,
        emendations=emendations,
        predictions_from_root=preds,
    )


def verify_equinox_hour(
    hours_from_sunrise: float,
    latitudes: tuple[float, ...] = (21.42, 23.18, 33.31, 36.00),
    eps_deg: float = 23.61,
) -> dict[str, object]:
    """Compute MC and Ascendant across latitudes for a stated equal-hour offset from sunrise at 0° Aries.

    Useful for checking medieval textual hour statements (e.g., Abu Ma'shar's 571 '2nd hour of night',
    749 'end of 12th hour of day / sunset', 809 '7.5 hours of day') directly against drawn wheels.
    """
    ramc = norm360((hours_from_sunrise - 6.0) * 15.0)
    mc = mc_from_ramc(ramc, eps_deg)
    ascs = {f"{lat:.2f}°N": asc_from_ramc(ramc, lat, eps_deg) for lat in latitudes}
    return {
        "hours_from_sunrise": hours_from_sunrise,
        "ramc_deg": ramc,
        "mc_deg": mc,
        "mc_str": format_lon(mc),
        "ascendants": ascs,
    }
