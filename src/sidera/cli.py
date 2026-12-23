"""Command-line interface for Sidera."""

from __future__ import annotations

import argparse
import csv
import json
import math
import pathlib
import re
import sys
from dataclasses import asdict
from fractions import Fraction
from typing import Any

from . import __version__
from .abjad import abjad_neighbors, to_abjad
from .babylonian import (
    BABYLONIAN_NORMAL_STARS,
    BABYLONIAN_RISING_SCHEMES,
    SYSTEM_A_MODELS,
    ZIGZAG_SPECS,
    ZigzagSpec,
    ascendant_from_anaphora,
    babylonian_rising_times,
    compare_anaphora_to_spherical,
    dodekatemoria_12,
    dodekatemoria_13,
    fit_system_b_zigzag,
    format_sexagesimal_rational,
    identify_dodekatemoria_scheme,
    is_regular_sexagesimal,
    parse_sexagesimal_rational,
    reciprocal_sexagesimal,
    system_a_period,
    system_a_series,
    system_b_zigzag_series,
)
from .bianchini import (
    BIANCHINI_1495_PROPORTIONUM_SLICE,
    BIANCHINI_FERRARA_BENCHMARKS,
    BIANCHINI_OBLIQUITY_ALFONSINE_DEG,
    audit_all_ferrara_benchmarks,
    audit_double_entry_table,
    bianchini_aspect_table,
    bianchini_precession_obliquity,
    bianchini_ray_with_latitude,
    exact_spherical_ray_ecliptic_intersection,
    interpolate_double_entry_table,
)
from .bounds import BoundSystem, bound_at, domicile_lord, triplicity_lords
from .bruno_galileo import (
    SIDEREUS_NUNCIUS_1610_LOG,
    audit_sidereus_nuncius_log,
    bruno_exoplanet_visibility,
    copernicus_obliquity_libration,
    galileo_lunar_mountain_height,
    medicean_moons_elongations,
    tusi_couple_state,
    tycho_star_diameter_paradox,
    verify_tusi_couple_exactness,
)
from .conjunctions import (
    appendixa_linear_series,
    compare_mean_series,
    find_true_conjunctions,
    meeus_mean_series,
    persian_mundane_stack,
)
from .core import format_dms, format_hist_year, format_lon, mean_obliquity, parse_lon, signed_diff
from .corpus import (
    CATEGORIES,
    PLANET_KEYS,
    TRADITIONS,
    filter_corpus,
    get_corpus_record,
    validate_corpus_schema,
    verify_corpus_all,
    verify_record,
)
from .courts import (
    COSMOLOGICAL_MODELS,
    annual_stellar_parallax_bound,
    comet_parallax_sphere_test,
    compare_cosmological_distances,
    compute_decumbiture_crises,
    jd_from_local_mean_time,
    mars_sun_orbit_intersection,
    planetary_hour_table,
    planetary_hours_at,
    ptolemaic_sphere_contiguity,
)
from .directions import (
    ANGLE_NAMES,
    PD_BENCHMARKS,
    PD_OPEN_DISCREPANCIES,
    PTOLEMAIC_ASPECTS,
    BodyPosition,
    ChartContext,
    CircumpolarError,
    DirectionHit,
    DirectionMotion,
    DirectionSpec,
    PoleSystem,
    RayLatMode,
    TimeKey,
    angle,
    arc_to_years,
    aspect_point,
    crepusculine_arc,
    distribute_through_bounds,
    equatorial_of,
    obscure_semi_arc,
    rapt_parallel_hits,
    run_pd_benchmarks,
    scan_directions,
    twilight_arc,
)
from .ephem import SEVEN_CLASSICAL, all_planets, format_jd, julday
from .eras import gregorian_to_jd, historical_to_jd, julian_to_jd, summarize_eras
from .forensics import (
    EXCESS_YEAR_MODELS,
    audit_excess_chain,
    date_horoscope,
    reconstruct_chart_from_moon,
    solve_chart_geometry,
)
from .geography import ingress_capital_band
from .historical_ephem import (
    ALFONSINE_1483_EPOCHS,
    ALFONSINE_PROVENANCE,
    ALL_EPHEMERIS_ENGINES,
    BATTANI_PROVENANCE,
    EPHEMERIS_TRADITION_LABELS,
    KEPLER_MARS_VICARIOUS_E1,
    KEPLER_MARS_VICARIOUS_E2,
    NODE_ALIASES,
    PRUTENIC_PROVENANCE,
    RUDOLPHINE_MARS_ECCENTRICITY,
    RUDOLPHINE_PROVENANCE,
    TOLEDAN_PROVENANCE,
    alfonsine_precession,
    classify_ephemeris_tradition,
    compare_historical_ephemerides,
    copernican_precession_and_obliquity,
    kepler_mars_vicarious_vs_ellipse,
    toledan_trepidation,
    verify_alfonsine_era_consistency,
)
from .horoscopes import BENCHMARK_HOROSCOPES, audit_benchmark, audit_horoscope
from .houses import (
    HOUSE_BENCHMARKS,
    HOUSE_SYSTEM_LABELS,
    HouseSystem,
    compute_houses,
    compute_houses_from_asc_mc,
    identify_house_system,
)
from .iatro import (
    JABIR_SCHEMES,
    MAGINI_1607_BENCHMARKS,
    alkindi_degree_from_parts,
    analyze_mizan_word,
    compare_perigee_apogee_crises,
    compute_magini_dies_critici,
    phlebotomy_safety_audit,
    verify_magini_benchmark,
    zodiacal_melothesia,
)
from .io_formats import (
    export_corpus_csv,
    export_dishas_table_json,
    export_latex_critical_table,
    export_latex_directions_table,
    export_latex_horoscope_table,
    export_latex_houses_table,
    import_dishas_table_json,
    import_table_csv,
    latex_dm,
    latex_escape,
    latex_is_balanced,
    latex_lon,
)
from .mercator import (
    CHRONOLOGIA_ECLIPSE_BENCHMARKS,
    astrolabe_plate_geometry,
    audit_all_chronologia_benchmarks,
    audit_chronologia_benchmark,
    audit_historical_eclipse,
    loxodrome_course,
    mercator_isometric_latitude,
    orthodrome_course,
    wright_meridional_parts_table,
)
from .paleography import encode_numeral, greek_decode, paleographic_neighbors
from .phasis import (
    ARCUS_VISIONIS_PLANETS,
    BRIGHT_STARS,
    GOAL_YEAR_PERIODS,
    audit_goal_year_return,
    compute_star_parans,
    find_heliacal_events_in_year,
    get_star,
    heliacal_phase_status,
    local_sidereal_deg,
    precess_star_to_jd,
)
from .ptolemy import almagest_all_planets
from .ptolemy_latitudes import compare_latitudes
from .revolutions import (
    CANON_KEYS,
    EXCESS_OF_REVOLUTION_CANONS,
    FIRDARIA_SEQUENCES,
    PROFECTION_DAILY_SCHEMES,
    PROFECTION_MONTHLY_SCHEMES,
    VALENS_YEAR_BASES,
    classify_revolution_canon,
    compute_firdaria,
    compute_profection,
    compute_valens_decennials,
    exact_solar_return,
    tabulated_revolution_ramc,
)
from .sphaera import (
    NOTEWORTHY_CITIES,
    PTOLEMY_OBLIQUITY_DEG,
    SACROBOSCO_OBLIQUITY_DEG,
    analyze_ptolemaic_longitude_stretch,
    city_meridian_offset,
    classify_clime,
    compute_sacrobosco_climes,
    gnomon_shadows,
    latitude_from_max_daylight,
    max_daylight_hours,
    meteoroscope_ring_settings,
    min_daylight_hours,
    ptolemy_almagest_parallels,
    solstitial_equinoctial_shadows,
)
from .zij import (
    BYZANTINE_PERSIAN_GLOSSARY,
    ZIJ_MODELS,
    compare_zij_solar,
    fit_obliquity_from_declinations,
    format_sexagesimal,
    parse_sexagesimal,
    zij_declination,
    zij_solar_position,
)

_DATE_RE = re.compile(r"^(-?)(\d+)-(\d{1,2})-(\d{1,2})$")
_TIME_RE = re.compile(r"^(\d{1,2})(?::(\d{1,2})(?::(\d{1,2}(?:\.\d+)?))?)?$")
_INT_RE = re.compile(r"^-?\d+$")
_CLASSICAL_MAP = {name.lower(): name for name in SEVEN_CLASSICAL}


def _emit_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False))


def _latex_simple_table(
    spec: str,
    header: str,
    rows: list[str],
    caption: str,
    label: str,
    notes: list[str] | None = None,
) -> str:
    safe_label = "".join(ch for ch in label if ch.isalnum() or ch in ":-_.")
    out = [
        "\\begin{table}[htbp]",
        "\\centering",
        f"\\caption{{{latex_escape(caption)}}}",
        f"\\label{{{safe_label}}}",
        f"\\begin{{tabular}}{{{spec}}}",
        "\\hline",
        header + " \\\\",
        "\\hline",
    ]
    out += [r + " \\\\" for r in rows]
    out += ["\\hline", "\\end{tabular}"]
    if notes:
        out.append("\\par\\smallskip")
        out.append("\\begin{minipage}{0.92\\linewidth}\\footnotesize")
        out += [n + "\\par" for n in notes]
        out.append("\\end{minipage}")
    out.append("\\end{table}")
    return "\n".join(out) + "\n"


def _check_finite(
    name: str,
    val: float,
    low: float | None = None,
    high: float | None = None,
    inclusive_low: bool = True,
    inclusive_high: bool = True,
) -> float:
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite, got {val!r}")
    if low is not None and (val < low if inclusive_low else val <= low):
        op = ">=" if inclusive_low else ">"
        raise ValueError(f"{name} must be {op} {low}, got {val}")
    if high is not None and (val > high if inclusive_high else val >= high):
        op = "<=" if inclusive_high else "<"
        raise ValueError(f"{name} must be {op} {high}, got {val}")
    return val


def _split_kv(item: str, label: str) -> tuple[str, str]:
    if "=" not in item:
        raise ValueError(f"Expected {label} in KEY=VALUE form, got {item!r}")
    k, v = item.split("=", 1)
    k, v = k.strip(), v.strip()
    if not k or not v:
        raise ValueError(f"Expected non-empty KEY=VALUE for {label}, got {item!r}")
    return k, v


def _days_in_month(year: int, month: int, calendar: str) -> int:
    if month == 2:
        cal = calendar.lower()
        use_greg = (cal == "gregorian") or (cal == "historical" and year > 1582)
        if use_greg:
            is_leap = (year % 4 == 0) and (year % 100 != 0 or year % 400 == 0)
        else:
            is_leap = (year % 4) == 0
        return 29 if is_leap else 28
    return (0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month]


def _parse_ymd_hms(
    date_str: str,
    time_str: str = "12:00",
    calendar: str = "historical",
) -> tuple[int, int, int, float]:
    m_date = _DATE_RE.match(date_str.strip())
    if not m_date:
        raise ValueError(f"Expected date YYYY-MM-DD (or -YYYY-MM-DD for BC), got {date_str!r}")
    neg, y_s, m_s, d_s = m_date.groups()
    y = -int(y_s) if neg else int(y_s)
    m, d = int(m_s), int(d_s)
    if not (1 <= m <= 12):
        raise ValueError(f"Month must be in 1..12, got {m} in {date_str!r}")
    max_d = _days_in_month(y, m, calendar)
    if not (1 <= d <= max_d):
        raise ValueError(f"Day must be in 1..{max_d} for {y}-{m:02d} ({calendar}), got {d}")
    if calendar.lower() == "historical" and y == 1582 and m == 10 and 5 <= d <= 14:
        raise ValueError(f"1582-10-{d:02d} does not exist in the historical calendar.")

    m_time = _TIME_RE.match(time_str.strip())
    if not m_time:
        raise ValueError(f"Expected time HH:MM[:SS], got {time_str!r}")
    hh = int(m_time.group(1))
    mm = int(m_time.group(2)) if m_time.group(2) is not None else 0
    ss = float(m_time.group(3)) if m_time.group(3) is not None else 0.0
    if not (0 <= hh < 24 and 0 <= mm < 60 and 0.0 <= ss < 60.0):
        raise ValueError(f"Time out of range (00:00:00..23:59:59.999), got {time_str!r}")
    return y, m, d, hh + mm / 60.0 + ss / 3600.0


def _cmd_geometry(args: argparse.Namespace) -> int:
    asc = parse_lon(args.asc)
    mc = parse_lon(args.mc)
    _check_finite("year", args.year)
    if args.obliquity is not None:
        _check_finite("obliquity", args.obliquity, 0.0, 90.0, False, False)
    audit = solve_chart_geometry(asc, mc, year=args.year, eps_deg=args.obliquity)
    sol = audit.solution
    if args.json:
        _emit_json(
            {
                "asc_deg": asc,
                "asc_formatted": format_lon(asc),
                "mc_deg": mc,
                "mc_formatted": format_lon(mc),
                "solution": asdict(sol),
                "nearest_climes": [{"name": n, "delta_lat_deg": d} for n, d in audit.nearest_climes],
                "abjad_asc_candidates": [
                    {"neighbor": asdict(nb), "solution": asdict(csol)}
                    for nb, csol in audit.abjad_asc_candidates[:5]
                ],
            }
        )
        return 0
    print(f"ASC: {format_lon(asc)} | MC: {format_lon(mc)} | RAMC: {sol.ramc_deg:.2f}°")
    print(f"Result: {sol.note}")
    if audit.nearest_climes:
        print("Nearest historical climes / cities:")
        for name, diff in audit.nearest_climes:
            print(f"  - {name:46s} (|Δφ| = {diff:.2f}°)")
    if audit.abjad_asc_candidates:
        print("Possible single-step Abjad/scribal emendations of ASC:")
        for nb, csol in audit.abjad_asc_candidates[:5]:
            print(
                f"  - {nb.original}° ({nb.original_abjad}) → {nb.candidate}° ({nb.candidate_abjad}) "
                f"[{nb.error_class}]: φ = {csol.latitude_deg:+.2f}° ({nb.reason})"
            )
    return 0


def _cmd_chain(args: argparse.Namespace) -> int:
    _check_finite("latitude", args.lat, -90.0, 90.0, False, False)
    if args.obliquity is not None:
        _check_finite("obliquity", args.obliquity, 0.0, 90.0, False, False)
    entries: list[tuple[int, float]] = []
    for pair in args.entry:
        yr_s, lon_s = _split_kv(pair, "YEAR=LON")
        if not _INT_RE.match(yr_s):
            raise ValueError(f"Expected integer year in {pair!r}, got {yr_s!r}")
        entries.append((int(yr_s), parse_lon(lon_s)))
    audit = audit_excess_chain(entries, latitude_deg=args.lat, year_model=args.model, eps_deg=args.obliquity)
    if args.json:
        _emit_json(
            {
                "latitude_deg": audit.latitude_deg,
                "year_model": audit.year_model,
                "expected_excess_deg": audit.expected_excess_deg,
                "obliquity_deg": audit.obliquity_deg,
                "pairwise_steps": [asdict(st) for st in audit.pairwise_steps],
                "end_to_end_oa_per_year_deg": audit.end_to_end_oa_per_year_deg,
                "end_to_end_residual_deg": audit.end_to_end_residual_deg,
                "predictions_from_root": {
                    str(yr): {"predicted_asc_deg": pred, "predicted_formatted": format_lon(pred), "diff_deg": diff}
                    for yr, (pred, diff) in audit.predictions_from_root.items()
                },
                "emendations": [asdict(em) for em in audit.emendations[:5]],
            }
        )
        return 0
    print(
        f"Chain audit at φ={audit.latitude_deg:.2f}°N | model={audit.year_model} "
        f"(expected {audit.expected_excess_deg:.2f}°/yr, ε={audit.obliquity_deg:.2f}°)"
    )
    print("\nPairwise steps:")
    for st in audit.pairwise_steps:
        print(
            f"  {st.year_from} → {st.year_to} ({st.years_elapsed}y): "
            f"OA jump = {st.oa_jump_deg:.2f}° ({st.oa_per_year_deg:.2f}°/yr, residual {st.residual_deg:+.2f}°/yr)"
        )
    print(
        f"\nEnd-to-end mean: {audit.end_to_end_oa_per_year_deg:.2f}°/yr "
        f"(residual {audit.end_to_end_residual_deg:+.2f}°/yr)"
    )
    if audit.emendations:
        print("\nSuggested paleographic emendations for anomalous intermediate charts:")
        for em in audit.emendations[:5]:
            print(
                f"  Year {em.year}: {format_lon(em.stated_asc_deg)} → {format_lon(em.suggested_asc_deg)} "
                f"({em.neighbor.original_abjad} → {em.neighbor.candidate_abjad}, {em.neighbor.error_class})"
            )
            print(
                f"    Steps before: {em.old_steps_deg[0]:.2f}° / {em.old_steps_deg[1]:.2f}°  →  "
                f"after: {em.new_steps_deg[0]:.2f}° / {em.new_steps_deg[1]:.2f}° "
                f"(max |err| = {em.max_abs_error_after_deg:.2f}°)"
            )
    return 0


def _cmd_date(args: argparse.Namespace) -> int:
    stated: dict[str, float] = {}
    for pname, raw in (
        ("Sun", args.sun),
        ("Moon", args.moon),
        ("Mercury", args.mercury),
        ("Venus", args.venus),
        ("Mars", args.mars),
        ("Jupiter", args.jupiter),
        ("Saturn", args.saturn),
        ("MeanNode", args.node),
    ):
        if raw:
            stated[pname] = parse_lon(raw)
    if ":" not in args.years:
        raise ValueError(f"Expected --years START:END, got {args.years!r}")
    y0_s, y1_s = args.years.split(":", 1)
    if not (_INT_RE.match(y0_s.strip()) and _INT_RE.match(y1_s.strip())):
        raise ValueError(f"Expected integer years in START:END, got {args.years!r}")
    y0, y1 = int(y0_s.strip()), int(y1_s.strip())
    if y0 > y1:
        raise ValueError(f"Start year {y0} must be <= end year {y1}")
    if args.top < 1:
        raise ValueError(f"--top must be >= 1, got {args.top}")
    hits = date_horoscope(stated, start_year=y0, end_year=y1, zodiac=args.zodiac, max_results=args.top)
    if args.json:
        _emit_json(
            {
                "window": [y0, y1],
                "zodiac": args.zodiac,
                "hits": [asdict(rec) for rec in hits],
            }
        )
        return 0 if hits else 1
    if not hits:
        print("No matching historical date found within 15° RMS residual.")
        return 1
    print(f"Top {len(hits)} historical date candidate(s) across {y0}..{y1} (zodiac={args.zodiac}):")
    for idx, rec in enumerate(hits, 1):
        print(f"\n  [{idx}] {rec.date_ut} | zodiac={rec.zodiac} | RMS residual={rec.rms_residual_deg:.2f}°")
        for r in rec.residuals:
            abj = (
                f"  [Abjad candidate: {r.abjad_explanations[0].original_abjad}->"
                f"{r.abjad_explanations[0].candidate_abjad} ({r.abjad_explanations[0].error_class})]"
                if r.abjad_explanations
                else ""
            )
            print(
                f"      {r.planet:8s}: stated {format_lon(r.stated_deg):18s} | "
                f"computed {format_lon(r.computed_deg):18s} (Δ={r.diff_deg:+.2f}°){abj}"
            )
    return 0


def _cmd_reconstruct(args: argparse.Namespace) -> int:
    if args.month is not None and not (1 <= args.month <= 12):
        raise ValueError(f"--month must be in 1..12, got {args.month}")
    if args.day is not None and not (1 <= args.day <= 31):
        raise ValueError(f"--day must be in 1..31, got {args.day}")
    if args.month is not None and args.day is not None:
        max_d = _days_in_month(args.year, args.month, "historical")
        if args.day > max_d:
            raise ValueError(f"Day must be in 1..{max_d} for {args.year}-{args.month:02d}, got {args.day}")
    stated: dict[str, float] = {}
    for item in args.planet or []:
        k, v = _split_kv(item, "PLANET=LON")
        stated[k] = parse_lon(v)
    rec = reconstruct_chart_from_moon(
        year=args.year,
        moon_lon_deg=parse_lon(args.moon),
        stated_planets=stated,
        approx_month=args.month,
        approx_day=args.day,
        zodiac=args.zodiac,
    )
    if args.json:
        _emit_json(asdict(rec))
        return 0
    print(f"Reconstructed instant: {rec.date_ut} ({rec.zodiac}) | Sun {format_lon(rec.sun_deg)} | RMS {rec.rms_residual_deg:.2f}°")
    for cname, asc in rec.asc_by_city.items():
        print(f"  ASC at {cname:20s}: {format_lon(asc)}")
    for r in rec.residuals:
        abj = (
            f"  [Abjad: {r.abjad_explanations[0].original_abjad}->"
            f"{r.abjad_explanations[0].candidate_abjad} ({r.abjad_explanations[0].error_class})]"
            if r.abjad_explanations
            else ""
        )
        print(
            f"  {r.planet:8s}: stated {format_lon(r.stated_deg):18s} vs "
            f"computed {format_lon(r.computed_deg):18s} (Δ={r.diff_deg:+.2f}°){abj}"
        )
    return 0


def _cmd_abjad(args: argparse.Namespace) -> int:
    if not (0 <= args.max_val <= 59):
        raise ValueError(f"--max-val must be in 0..59, got {args.max_val}")
    val = args.value
    ar, tr = to_abjad(val)
    nbs = abjad_neighbors(val, max_val=args.max_val)
    if args.json:
        _emit_json(
            {
                "value": val,
                "abjad": ar,
                "transliteration": tr,
                "max_val": args.max_val,
                "neighbors": [asdict(nb) for nb in nbs],
            }
        )
        return 0
    print(f"{val} = {ar} ({tr})")
    for nb in nbs:
        print(f"  → {nb.candidate:2d} ({nb.candidate_abjad:2s}) [{nb.error_class:14s}] {nb.reason}")
    return 0


def _cmd_stack(args: argparse.Namespace) -> int:
    _check_finite("latitude", args.lat, -90.0, 90.0, False, False)
    _check_finite("longitude", args.lon, -180.0, 360.0)
    levels = persian_mundane_stack(
        args.year,
        lat_deg=args.lat,
        lon_deg=args.lon,
        model=args.model,
        zodiac=args.zodiac,
        base_ingress_rule=args.ingress_rule,
    )
    if args.json:
        _emit_json(
            {
                "year": args.year,
                "lat_deg": args.lat,
                "lon_deg": args.lon,
                "model": args.model,
                "zodiac": args.zodiac,
                "ingress_rule": args.ingress_rule,
                "levels": [asdict(lv) for lv in levels],
            }
        )
        return 0
    print(
        f"Persian Mundane Stack for {format_hist_year(args.year)} at "
        f"({args.lat:.2f}°, {args.lon:.2f}°) [{args.model}, {args.zodiac}]"
    )
    for lv in levels:
        cstr = (
            f"{format_hist_year(lv.conjunction_year)} ({format_lon(lv.conjunction_lon_deg)})"
            if lv.conjunction_year is not None and lv.conjunction_lon_deg is not None
            else "—"
        )
        print(
            f"  {lv.level:14s} | base ingress {format_hist_year(lv.base_ingress_year):8s} ({lv.ingress_date_ut}) | "
            f"ASC {format_lon(lv.ingress_asc_deg):18s} | conj {cstr}"
        )
        print(
            f"                 | prof ASC (Y-Y0)={lv.profected_asc_inclusive:11s} "
            f"(Y-Y0-1)={lv.profected_asc_exclusive:11s} | qisma={lv.qisma_1deg_per_yr_from_asc} | "
            f"Mars={lv.mars_sign}, Jup={lv.jupiter_sign}, Sat={lv.saturn_sign}"
        )
    return 0


def _cmd_compare_appa(args: argparse.Namespace) -> int:
    mode = getattr(args, "mode", "compare")
    if mode == "compare":
        rows = compare_mean_series()
        disagreements = [r for r in rows if not r.sign_agrees]
        if args.json:
            _emit_json(
                {
                    "mode": "compare",
                    "total_rows": len(rows),
                    "sign_agreements": len(rows) - len(disagreements),
                    "disagreement_count": len(disagreements),
                    "disagreements": [asdict(r) for r in disagreements],
                    "rows": [asdict(r) for r in rows],
                }
            )
            return 0
        print(f"Compared {len(rows)} rows (Constant-Rate 1901 Linear Series vs. Meeus Table 31.A):")
        print(f"Sign agreements: {len(rows) - len(disagreements)}/{len(rows)} | Disagreements: {len(disagreements)}")
        for r in disagreements:
            print(
                f"  Row #{r.row_index:3d}: Linear {format_hist_year(r.linear_year):8s} ({format_lon(r.linear_lon):18s}) vs. "
                f"Meeus {format_hist_year(r.meeus_year):8s} ({format_lon(r.meeus_lon):18s}) | "
                f"Δ={r.delta_days:+.1f}d, {r.delta_deg:+.2f}°"
            )
        return 0

    y0 = args.start_year if args.start_year is not None else (1900 if mode == "true" else -200)
    y1 = args.end_year if args.end_year is not None else (2100 if mode == "true" else 2250)
    if y0 > y1:
        raise ValueError(f"--start-year {y0} must be <= --end-year {y1}")
    if mode == "meeus":
        crows = meeus_mean_series(start_year=y0, end_year=y1)
    elif mode == "linear":
        crows = appendixa_linear_series()
    else:
        crows = find_true_conjunctions(start_year=y0, end_year=y1, zodiac=args.zodiac)
    if args.json:
        _emit_json({"mode": mode, "count": len(crows), "rows": [asdict(r) for r in crows]})
        return 0
    print(f"Saturn–Jupiter Conjunctions ({mode}, {len(crows)} rows):")
    for r in crows:
        sh = f" [SHIFT -> {r.triplicity}]" if r.is_triplicity_shift else ""
        print(f"  #{r.index:3d}  {r.date_ut:32s}  {format_lon(r.lon_deg):18s}  ({r.triplicity}){sh}")
    return 0


def _cmd_band(args: argparse.Namespace) -> int:
    rows = ingress_capital_band(args.year, zodiac=args.zodiac, highlight_sign=args.sign)
    if args.json:
        _emit_json({"year": args.year, "zodiac": args.zodiac, "sign_filter": args.sign, "rows": [asdict(r) for r in rows]})
        return 0
    print(f"Aries Ingress {format_hist_year(args.year)} ({args.zodiac}) Capital Matrix:")
    for r in rows:
        ang = ", ".join(r.angular_planets) if r.angular_planets else "—"
        print(f"  {r.capital:26s} | ASC {format_lon(r.asc_deg):18s} | MC {format_lon(r.mc_deg):18s} | Stakes: {ang}")
    return 0


def _cmd_eras(args: argparse.Namespace) -> int:
    cal = args.calendar.lower()
    y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
    if cal == "julian":
        jd = julian_to_jd(y, m, d, h)
    elif cal == "gregorian":
        jd = gregorian_to_jd(y, m, d, h)
    else:
        jd = historical_to_jd(y, m, d, h)
    summary = summarize_eras(jd)
    if args.json:
        _emit_json({"jd_ut_exact": jd, "calendar": cal, "eras": summary})
        return 0
    for k, v in summary.items():
        print(f"  {k:12s}: {v}")
    return 0


def _cmd_almagest(args: argparse.Namespace) -> int:
    cal = args.calendar.lower()
    y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
    jd = julday(y, m, d, h, calendar=cal)
    alm = almagest_all_planets(jd)
    sky = all_planets(jd, zodiac="tropical", include_nodes=False) if args.compare_sky else None
    if args.json:
        bodies_out: dict[str, Any] = {}
        for b in SEVEN_CLASSICAL:
            ap = alm[b]
            entry = asdict(ap)
            entry["formatted"] = format_lon(ap.true_lon_deg)
            if sky:
                entry["modern_sky_lon_deg"] = sky[b].lon
                entry["modern_sky_formatted"] = format_lon(sky[b].lon)
                entry["alm_minus_sky_deg"] = signed_diff(ap.true_lon_deg, sky[b].lon)
            bodies_out[b] = entry
        _emit_json(
            {
                "date": args.date,
                "time_ut": args.time,
                "calendar": cal,
                "jd_ut": jd,
                "eras": summarize_eras(jd),
                "planets": bodies_out,
            }
        )
        return 0
    print(f"Ptolemy Almagest (AD 150) — {args.date} {args.time} UT ({cal}) · JD {jd:.4f}")
    if sky:
        print(f"{'Body':8s}  {'Almagest':18s}  {'Modern Sky':18s}  {'Alm - Sky':>9s}  {'EqCtr':>7s}  {'EqAnom':>7s}")
    else:
        print(f"{'Body':8s}  {'Almagest':18s}  {'Mean Lon':18s}  {'EqCtr':>7s}  {'EqAnom':>7s}")
    for b in SEVEN_CLASSICAL:
        ap = alm[b]
        if sky:
            diff = signed_diff(ap.true_lon_deg, sky[b].lon)
            print(
                f"{b:8s}  {format_lon(ap.true_lon_deg):18s}  {format_lon(sky[b].lon):18s}  "
                f"{diff:+8.2f}°  {ap.eq_center_deg:+6.2f}°  {ap.eq_anomaly_deg:+6.2f}°"
            )
        else:
            print(
                f"{b:8s}  {format_lon(ap.true_lon_deg):18s}  {format_lon(ap.mean_lon_deg):18s}  "
                f"{ap.eq_center_deg:+6.2f}°  {ap.eq_anomaly_deg:+6.2f}°"
            )
    return 0


def _cmd_paleography(args: argparse.Namespace) -> int:
    if not (0 <= args.max_val <= 59):
        raise ValueError(f"--max-val must be in 0..59, got {args.max_val}")
    glyph = encode_numeral(args.value, script=args.script)
    slips = paleographic_neighbors(args.value, script=args.script, max_val=args.max_val)
    if args.json:
        _emit_json(
            {
                "value": args.value,
                "script": args.script,
                "glyph": glyph,
                "max_val": args.max_val,
                "neighbors": [asdict(s) for s in slips],
            }
        )
        return 0
    print(f"{args.value} ({args.script}) = {glyph}")
    for s in slips:
        print(
            f"  [{s.slip_class:19s}] {s.original:2d} ({s.original_glyph}) → "
            f"{s.candidate:2d} ({s.candidate_glyph})  | {s.mechanism}"
        )
    return 0


def _cmd_audit_horoscope(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Choose either --json or --latex, not both.")
    if args.preset:
        rep = audit_benchmark(args.preset)
    else:
        if not args.date or not args.planet:
            raise ValueError("Provide either --preset or both --date and --planet PLANET=LON ...")
        if args.obliquity is not None:
            _check_finite("obliquity", args.obliquity, 0.0, 90.0, False, False)
        cal = args.calendar.lower()
        y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
        jd = julday(y, m, d, h, calendar=cal)
        planets: dict[str, str] = {}
        for item in args.planet:
            k, v = _split_kv(item, "PLANET=LON")
            canon = _CLASSICAL_MAP.get(k.lower())
            if canon is None:
                raise ValueError(
                    f"Unknown classical planet {k!r}; choose from {', '.join(SEVEN_CLASSICAL)}"
                )
            parse_lon(v)
            planets[canon] = v
        rep = audit_horoscope(
            label=args.label or f"Manuscript Chart ({args.date})",
            jd_ut=jd,
            text_planets=planets,
            asc=args.asc,
            mc=args.mc,
            script=args.script,
            obliquity_deg=args.obliquity,
        )
    if args.latex:
        tex = export_latex_horoscope_table(
            rep,
            caption=f"Audit of {rep.label}",
            label=f"tab:{args.preset or 'horoscope-audit'}",
        )
        print(tex, end="")
        return 0
    if args.json:
        payload = asdict(rep)
        for p_row in payload["planets"]:
            p_row["paleographic_fixes"] = [
                {"slip": slip, "new_residual_deg": res} for slip, res in p_row["paleographic_fixes"]
            ]
        _emit_json(payload)
        return 0
    print(f"=== {rep.label} ===")
    print(f"Date: {rep.eras['julian']} | {rep.eras['nabonassar']} | {rep.eras['alexandrian']}")
    print(
        f"Median (text - sky): {rep.median_shift_deg:+.2f}° | Closest Frame: {rep.best_historical_frame} "
        f"| RMS sky={rep.rms_vs_sky_deg:.2f}° / Almagest={rep.rms_vs_almagest_deg:.2f}° / shifted={rep.rms_after_median_shift_deg:.2f}°"
    )
    if rep.latitude_solution and rep.latitude_solution.feasible and rep.latitude_solution.latitude_deg is not None:
        cities = ", ".join(f"{c[0]} (Δ{c[2]:.2f}°)" for c in rep.nearest_cities[:3])
        hem = "N" if rep.latitude_solution.latitude_deg >= 0 else "S"
        print(f"Implied φ: {abs(rep.latitude_solution.latitude_deg):.2f}° {hem} | Nearest: {cities}")
    if rep.sect:
        print(f"Sect: {rep.sect}")
    print(
        f"\n{'Body':8s}  {'Text':18s}  {'Modern Sky':18s}  {'Almagest':18s}  "
        f"{'ΔSky':>6s}  {'ΔShift':>6s}  {'EgBnd':7s}  {'PtBnd':7s}"
    )
    for r in rep.planets:
        print(
            f"{r.body:8s}  {format_lon(r.text_lon_deg):18s}  {format_lon(r.sky_lon_deg):18s}  "
            f"{format_lon(r.almagest_lon_deg):18s}  {r.diff_vs_sky_deg:+5.2f}°  {r.diff_after_median_shift_deg:+5.2f}°  "
            f"{r.egyptian_bound_lord:7s}  {r.ptolemaic_bound_lord:7s}"
        )
        for slip, new_res in r.paleographic_fixes:
            print(
                f"          ↳ Paleographic candidate ({slip.script}/{slip.slip_class}): "
                f"{slip.original}° ({slip.original_glyph}) → {slip.candidate}° ({slip.candidate_glyph}) "
                f"reduces residual to {new_res:+.2f}° [{slip.mechanism}]"
            )
    if rep.lots:
        print("\nClassical Lots:")
        for lot in rep.lots[:5]:
            print(f"  - {lot.name:30s}: {lot.formatted:18s} (EgBnd {lot.egyptian_bound}, PtBnd {lot.ptolemaic_bound})")
    return 0


def _cmd_bounds(args: argparse.Namespace) -> int:
    raw_lon = args.lon_opt if args.lon_opt is not None else args.lon
    if not raw_lon:
        raise ValueError("Provide a zodiacal longitude, e.g. sidera bounds \"19° Aries 00'\" or --lon \"19° Aries 00'\".")
    lon = parse_lon(raw_lon)
    is_day = args.sect == "day"
    systems = (
        (BoundSystem.EGYPTIAN, BoundSystem.PTOLEMAIC, BoundSystem.CHALDEAN)
        if args.system == "all"
        else (BoundSystem(args.system),)
    )
    spans = {sys_e.value: bound_at(lon, sys_e, is_day=is_day) for sys_e in systems}
    dom = domicile_lord(lon)
    trip_dor = triplicity_lords(lon, is_day=is_day, system="dorothean")
    trip_ptol = triplicity_lords(lon, is_day=is_day, system="ptolemaic")
    if args.json:
        _emit_json(
            {
                "lon_deg": lon,
                "formatted": format_lon(lon),
                "sect": args.sect,
                "domicile_lord": dom,
                "triplicity_dorothean": list(trip_dor),
                "triplicity_ptolemaic": list(trip_ptol),
                "bounds": {
                    k: {
                        "system": sp.system.value,
                        "sign_index": sp.sign_index,
                        "sign_name": sp.sign_name,
                        "start_in_sign": sp.start_in_sign,
                        "end_in_sign": sp.end_in_sign,
                        "start_lon": sp.start_lon,
                        "end_lon": sp.end_lon,
                        "lord": sp.lord,
                    }
                    for k, sp in spans.items()
                },
            }
        )
        return 0
    print(f"Longitude: {format_lon(lon)} ({lon:.4f}°) · Sect: {args.sect}")
    print(f"  Domicile   : {dom}")
    print(f"  Triplicity : Dorothean {', '.join(trip_dor)} | Ptolemaic {', '.join(trip_ptol)}")
    for sys_name, sp in spans.items():
        print(f"  Bound ({sys_name:9s}): {sp.lord:8s} ({sp.start_in_sign:02d}°–{sp.end_in_sign:02d}° {sp.sign_name})")
    return 0


def _cmd_houses(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Choose either --json or --latex, not both.")
    _check_finite("obliquity", args.obliquity, 0.1, 45.0, True, True)
    if args.identify or args.benchmark or args.cusp:
        cusps_in: dict[int, str | float] = {}
        lat_fix = args.lat
        ramc_fix = args.ramc
        eps = args.obliquity
        if args.benchmark:
            bm = HOUSE_BENCHMARKS[args.benchmark]
            if "cusps" not in bm:
                hc_ref = compute_houses(bm["ramc_deg"], bm["latitude_deg"], bm["obliquity_deg"], bm["expected_system"])
                cusps_in = {h: hc_ref.cusp(h) for h in (1, 2, 3, 10, 11, 12)}
            else:
                cusps_in = dict(bm["cusps"])
            eps = bm["obliquity_deg"]
            if ramc_fix is None and "ramc_deg" in bm:
                ramc_fix = bm["ramc_deg"]
        if args.cusp:
            for item in args.cusp:
                k, v = _split_kv(item, "HOUSE=LON")
                h_num = int(k)
                parse_lon(v)
                cusps_in[h_num] = v
        rep = identify_house_system(cusps_in, obliquity_deg=eps, latitude_deg=lat_fix, ramc_deg=ramc_fix)
        if args.latex:
            cap = (
                f"House-system identification ({args.benchmark})"
                if args.benchmark
                else "House-system identification from manuscript cusps"
            )
            lbl = f"tab:houses-{args.benchmark}" if args.benchmark else "tab:house-systems"
            print(export_latex_houses_table(rep, caption=cap, label=lbl), end="")
            return 0
        if args.json:
            _emit_json(rep.to_dict())
            return 0
        print(f"House-System Forensic Identification (ε = {rep.obliquity_deg:.2f}°, RAMC = {rep.ramc_deg:.2f}°)")
        if rep.asc_mc_latitude_deg is not None:
            print(f"  Exact (ASC, MC) latitude: {rep.asc_mc_latitude_deg:.2f}°")
        print(f"\n{'System':15s}  {'RMS':>7s}  {'Max|Δ|':>7s}  {'Fit φ':>7s}  Label")
        for r in rep.rankings:
            if not r.feasible:
                print(f"{r.system.value:15s}  {'N/A':>7s}  {'N/A':>7s}  {'—':>7s}  {r.note}")
            else:
                print(
                    f"{r.system.value:15s}  {r.rms_error_deg:6.2f}°  {r.max_abs_error_deg:6.2f}°  "
                    f"{r.implied_latitude_deg:6.2f}°  {r.system_label}"
                )
        return 0

    if args.asc and args.mc:
        hc = compute_houses_from_asc_mc(args.asc, args.mc, obliquity_deg=args.obliquity, system=args.system)
    elif args.ramc is not None and args.lat is not None:
        _check_finite("ramc", args.ramc)
        _check_finite("lat", args.lat, -89.9, 89.9, True, True)
        hc = compute_houses(args.ramc, args.lat, obliquity_deg=args.obliquity, system=args.system)
    else:
        raise ValueError("Provide either (--ramc and --lat), (--asc and --mc), or --identify with --cusp / --benchmark.")

    if args.latex:
        rows = [
            f"{i} & {latex_lon(hc.cusp(i))} & {latex_dm(hc.poles[i]) if i in hc.poles else '--'}"
            for i in range(1, 13)
        ]
        notes = [
            f"RAMC {latex_dm(hc.ramc_deg)}; latitude {latex_dm(hc.latitude_deg)}; "
            f"obliquity {latex_dm(hc.obliquity_deg)}."
        ]
        tex = _latex_simple_table(
            "rlr",
            "House & Cusp & Pole",
            rows,
            f"{HOUSE_SYSTEM_LABELS[hc.system]} house cusps",
            f"tab:houses-{hc.system.value}",
            notes,
        )
        print(tex, end="")
        return 0
    if args.json:
        _emit_json(hc.to_dict())
        return 0
    print(f"{HOUSE_SYSTEM_LABELS[hc.system]} · RAMC {hc.ramc_deg:.2f}° · φ {hc.latitude_deg:.2f}° · ε {hc.obliquity_deg:.2f}°")
    for i in range(1, 13):
        pole_s = f"  (pole {hc.poles[i]:.2f}°)" if i in hc.poles else ""
        print(f"  House {i:2d}: {format_lon(hc.cusp(i)):18s}{pole_s}")
    return 0


def _cmd_zij(args: argparse.Namespace) -> int:
    if args.glossary:
        if args.json:
            _emit_json({"glossary": list(BYZANTINE_PERSIAN_GLOSSARY)})
            return 0
        print("Byzantine Greek / Perso-Arabic Zij Column Glossary (Bardi 2018):")
        for row in BYZANTINE_PERSIAN_GLOSSARY:
            print(f"  {row['greek']:24s}  {row['arabic_persian']:22s}  {row['meaning']}")
        return 0

    if args.sexag is not None:
        raw = args.sexag.strip()
        if ";" in raw:
            dec = parse_sexagesimal(raw)
            sex = format_sexagesimal(dec, places=4)
        else:
            dec = float(raw)
            sex = format_sexagesimal(dec, places=4)
        if args.json:
            _emit_json({"input": raw, "decimal": dec, "sexagesimal": sex})
            return 0
        print(f"{raw}  =  decimal {dec:.8f}  =  DISHAS {sex}")
        return 0

    if not args.date:
        raise ValueError("Provide --date YYYY-MM-DD (or --sexag VALUE, or --glossary).")
    cal = args.calendar.lower()
    y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
    jd = julday(y, m, d, h, calendar=cal)

    if args.compare:
        sky_sun = all_planets(jd)["Sun"].lon
        rows = compare_zij_solar(jd, reference_sky_lon=sky_sun)
        if args.json:
            _emit_json({"jd_ut": jd, "sky_sun_deg": sky_sun, "sky_sun_str": format_lon(sky_sun), "models": rows})
            return 0
        print(f"Historical Zij Solar Comparison — {args.date} {args.time} UT (Modern Sky Sun: {format_lon(sky_sun)})")
        print(f"{'Model':20s}  {'True Sun':18s}  {'ΔSky':>7s}  {'Eq':>8s}  {'Dec':>8s}  Frame")
        for r in rows:
            print(
                f"{r['model_key']:20s}  {r['true_lon_str']:18s}  {r['diff_vs_sky_deg']:+6.2f}°  "
                f"{r['equation_sexag']:>8s}  {r['declination_sexag']:>8s}  {r['frame']}"
            )
        return 0

    res = zij_solar_position(jd, model=args.model)
    if args.json:
        _emit_json(res.to_dict())
        return 0
    print(f"{res.model_name} — {args.date} {args.time} UT (JD {jd:.4f})")
    print(f"  Mean Sun : {format_lon(res.mean_lon_deg)} | Apogee : {res.apogee_deg:.2f}° | Anomaly : {res.anomaly_deg:.2f}°")
    print(f"  Equation : {format_sexagesimal(res.equation_deg, places=2)} ({res.equation_deg:+.4f}°)")
    if res.displaced_equation_deg is not None:
        print(f"  Displaced: {format_sexagesimal(res.displaced_equation_deg, places=2)} (positive table entry)")
    print(f"  True Sun : {format_lon(res.true_lon_deg)} ({res.frame}) | Declination : {format_sexagesimal(res.declination_deg, places=2)}")
    return 0


def _cmd_directions(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Choose either --json or --latex, not both.")
    bm_map = {b.bench_id: b for b in PD_BENCHMARKS}
    if args.benchmark:
        if args.benchmark == "all":
            targets = PD_BENCHMARKS
        elif args.benchmark in bm_map:
            targets = (bm_map[args.benchmark],)
        else:
            raise ValueError(f"Unknown primary-directions benchmark {args.benchmark!r}")
        results = run_pd_benchmarks(targets)
        passed = sum(1 for r in results if r.passed)
        if args.latex:
            rows = [
                " & ".join([
                    latex_escape(r.bench_id),
                    latex_dm(r.expected, signed=r.expected < 0),
                    latex_dm(r.computed, signed=r.computed < 0),
                    f"${r.delta * 60:+.2f}^{{\\prime}}$",
                    "PASS" if r.passed else "FAIL",
                ])
                for r in results
            ]
            tex = _latex_simple_table(
                "lrrrl",
                "Benchmark & Expected & Computed & $\\Delta$ & Status",
                rows,
                f"Primary Directions Benchmarks ({passed}/{len(results)} passed)",
                f"tab:pd-bench-{args.benchmark}",
            )
            print(tex, end="")
            return 0 if passed == len(results) else 1
        if args.json:
            payload: dict[str, Any] = {
                "mode": "benchmark",
                "benchmark": args.benchmark,
                "total": len(results),
                "passed": passed,
                "all_passed": passed == len(results),
                "results": [r.as_dict() for r in results],
            }
            if args.benchmark == "all":
                payload["open_discrepancies"] = list(PD_OPEN_DISCREPANCIES)
            _emit_json(payload)
            return 0 if passed == len(results) else 1
        print(f"Primary Directions Benchmarks ({passed}/{len(results)} passed):")
        for r in results:
            tag = "PASS" if r.passed else "FAIL"
            print(
                f"  [{tag}] {r.bench_id:42s} expected {format_dms(r.expected, signed=r.expected < 0):>11s}  "
                f"computed {format_dms(r.computed, signed=r.computed < 0):>11s}  "
                f"Δ={r.delta * 60:+6.2f}′ (tol {r.tolerance * 60:.0f}′)"
            )
        if args.benchmark == "all" and PD_OPEN_DISCREPANCIES:
            print("\nOpen historical discrepancies:")
            for d in PD_OPEN_DISCREPANCIES:
                print(f"  - {d['id']}: printed {d['printed']} vs engine {d['engine']} [{d['source']}]")
        return 0 if passed == len(results) else 1

    if sum([bool(args.rapt), bool(args.bounds), bool(args.twilight)]) > 1:
        raise ValueError("Choose at most one of --rapt, --bounds, or --twilight.")

    if not args.date or args.lat is None or args.lon is None:
        raise ValueError("Provide --benchmark ID (or 'all') or --date YYYY-MM-DD with --lat LAT and --lon LON.")

    _check_finite("lat", args.lat, -89.9, 89.9, False, False)
    _check_finite("lon", args.lon, -180.0, 360.0)
    _check_finite("max-arc", args.max_arc, 0.0, 360.0, False, True)
    if args.top < 1:
        raise ValueError(f"--top must be >= 1, got {args.top}")
    if args.obliquity is not None:
        _check_finite("obliquity", args.obliquity, 0.0, 45.0, False, False)
    if args.custom_key_rate is not None:
        _check_finite("custom-key-rate", args.custom_key_rate, 0.0, None, False, True)
    if args.key == "custom" and args.custom_key_rate is None:
        raise ValueError("--key custom requires a positive --custom-key-rate (deg/year).")

    cal = args.calendar.lower()
    y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
    jd = julday(y, m, d, h, calendar=cal)
    eps = args.obliquity if args.obliquity is not None else mean_obliquity(y + (m - 1) / 12.0)
    ramc = local_sidereal_deg(jd, args.lon)
    planets = all_planets(jd, zodiac="tropical", include_nodes=False)
    sun = planets["Sun"]
    ctx = ChartContext(
        ramc_deg=ramc,
        lat_deg=args.lat,
        eps_deg=eps,
        jd_ut=jd,
        sun_lon_deg=sun.lon,
        sun_speed_deg_per_day=sun.speed,
        label=f"{args.date} {args.time} UT",
    )

    angle_map = {n.lower(): angle(n) for n in ANGLE_NAMES}
    planet_map = {p.lower(): BodyPosition(p, st.lon, st.lat) for p, st in planets.items()}
    all_bodies = {**angle_map, **planet_map}

    def _resolve_body(raw_name: str, allow_angles: bool = True) -> BodyPosition:
        key = raw_name.strip().lower()
        table = all_bodies if allow_angles else planet_map
        if key not in table:
            valid = ", ".join((*ANGLE_NAMES, *SEVEN_CLASSICAL) if allow_angles else SEVEN_CLASSICAL)
            raise ValueError(f"Unknown body {raw_name!r}; choose from {valid}")
        return table[key]

    if args.rapt:
        bodies = (
            [_resolve_body(n, allow_angles=False) for n in args.prom]
            if args.prom
            else [planet_map[p.lower()] for p in SEVEN_CLASSICAL]
        )
        if len(bodies) < 2:
            raise ValueError("--rapt requires at least two classical planets.")
        rapt_rows: list[dict[str, Any]] = []
        skipped: list[str] = []
        for i in range(len(bodies)):
            for j in range(i + 1, len(bodies)):
                try:
                    hits_ij = rapt_parallel_hits(bodies[i], bodies[j], ctx)
                except CircumpolarError:
                    skipped.append(f"{bodies[i].name}-{bodies[j].name}")
                    continue
                for hit in hits_ij:
                    if hit.arc_deg <= args.max_arc:
                        row = hit.as_dict()
                        try:
                            row["years"] = arc_to_years(hit.arc_deg, args.key, ctx, args.custom_key_rate)
                        except ValueError:
                            row["years"] = None
                        rapt_rows.append(row)
        rapt_rows.sort(key=lambda r: (r["arc_deg"], r["body1"], r["body2"]))
        if args.latex:
            rows = [
                " & ".join([
                    latex_escape(r["body1"]),
                    latex_escape(r["body2"]),
                    latex_escape(r["kind"]),
                    latex_escape(r["axis"]),
                    latex_dm(r["arc_deg"]),
                    "--" if r["years"] is None else f"{r['years']:.2f}",
                ])
                for r in rapt_rows[: args.top]
            ]
            tex = _latex_simple_table(
                "llllrr",
                "Body 1 & Body 2 & Kind & Axis & Arc & Years",
                rows,
                f"Rapt parallels and contraparallels ({args.date} {args.time} UT)",
                "tab:directions-rapt",
            )
            print(tex, end="")
            return 0
        if args.json:
            _emit_json(
                {
                    "mode": "rapt",
                    "date": args.date,
                    "time_ut": args.time,
                    "calendar": cal,
                    "jd_ut": jd,
                    "lat_deg": args.lat,
                    "lon_deg": args.lon,
                    "ramc_deg": ramc,
                    "obliquity_deg": eps,
                    "key": args.key,
                    "max_arc_deg": args.max_arc,
                    "count": len(rapt_rows),
                    "hits": rapt_rows,
                    "skipped_circumpolar": skipped,
                }
            )
            return 0
        print(
            f"Rapt Parallels & Contraparallels — {args.date} {args.time} UT ({cal}) · "
            f"φ={args.lat:.2f}°, λ={args.lon:.2f}°, RAMC={ramc:.2f}° [key={args.key}]"
        )
        for r in rapt_rows[: args.top]:
            yrs = f"{r['years']:6.2f} yr" if r["years"] is not None else "    —  "
            print(
                f"  {r['arc_dms']:>9s} ({yrs})  {r['body1']:8s}–{r['body2']:8s}  "
                f"{r['kind']:14s} about {r['axis']}"
            )
        if not rapt_rows:
            print("  (No rapt parallel hits within --max-arc.)")
        return 0

    if args.bounds:
        sig = _resolve_body(args.sig[0] if args.sig else "ASC", allow_angles=True)
        spec = DirectionSpec(
            system=PoleSystem(args.pole),
            motion=DirectionMotion.DIRECT,
            ray_mode=RayLatMode(args.ray_mode),
            key=TimeKey(args.key),
            custom_deg_per_year=args.custom_key_rate,
        )
        eras = distribute_through_bounds(sig, ctx, bound_system=args.bounds, spec=spec, max_arc_deg=args.max_arc)
        if args.latex:
            rows = [
                " & ".join([
                    latex_escape(e.lord),
                    latex_lon(e.start_lon),
                    latex_lon(e.end_lon),
                    latex_dm(e.arc_start_deg),
                    latex_dm(e.arc_end_deg),
                    "--" if e.years_start is None else f"{e.years_start:.2f}",
                    "--" if e.years_end is None else f"{e.years_end:.2f}",
                ])
                for e in eras
            ]
            tex = _latex_simple_table(
                "lllrrrr",
                "Lord & Start & End & Arc Start & Arc End & Age Start & Age End",
                rows,
                f"Circumambulation of {sig.name} through {args.bounds} bounds ({args.date} {args.time} UT)",
                "tab:directions-bounds",
            )
            print(tex, end="")
            return 0
        if args.json:
            _emit_json(
                {
                    "mode": "bounds",
                    "significator": sig.name,
                    "bound_system": args.bounds,
                    "date": args.date,
                    "time_ut": args.time,
                    "calendar": cal,
                    "jd_ut": jd,
                    "lat_deg": args.lat,
                    "lon_deg": args.lon,
                    "ramc_deg": ramc,
                    "pole": spec.system.value,
                    "key": spec.key.value,
                    "max_arc_deg": args.max_arc,
                    "count": len(eras),
                    "eras": [e.as_dict() for e in eras],
                }
            )
            return 0
        print(
            f"Circumambulation of {sig.name} through {args.bounds} bounds ({spec.system.value}, {spec.key.value}) — "
            f"{args.date} {args.time} UT"
        )
        for e in eras:
            y0 = f"{e.years_start:5.2f}" if e.years_start is not None else "  —  "
            y1 = f"{e.years_end:5.2f}" if e.years_end is not None else "  —  "
            print(
                f"  {e.lord:8s}  {format_lon(e.start_lon):16s} → {format_lon(e.end_lon):16s}  "
                f"arc {format_dms(e.arc_start_deg):>8s}–{format_dms(e.arc_end_deg):>8s}  age {y0}–{y1} yr"
            )
        return 0

    if args.twilight:
        _check_finite("twilight-depression", args.twilight_depression, 0.0, 90.0, False, False)
        ray_mode = RayLatMode(args.ray_mode)
        if ray_mode == RayLatMode.IN_MUNDO:
            raise ValueError("--twilight uses zodiacal/ecliptic aspect rays; choose a ray mode other than 'in_mundo'.")
        motion = DirectionMotion(args.motion)
        use_lat = ray_mode != RayLatMode.ECLIPTIC_ZERO
        sigs = [_resolve_body(n, allow_angles=False) for n in (args.sig or SEVEN_CLASSICAL)]
        proms = [_resolve_body(n, allow_angles=False) for n in (args.prom or SEVEN_CLASSICAL)]
        tw_hits: list[DirectionHit] = []
        tw_geom: list[dict[str, Any]] = []
        skipped_above: list[str] = []
        last_above_err: str | None = None
        for sig in sigs:
            s_ra, s_dec = equatorial_of(sig, ctx, use_lat=use_lat)
            t_arc = twilight_arc(s_dec, ctx.lat_deg, args.twilight_depression)
            o_arc = obscure_semi_arc(s_dec, ctx.lat_deg, args.twilight_depression)
            sig_ok = False
            for prom in proms:
                if prom.name == sig.name:
                    continue
                for asp in PTOLEMAIC_ASPECTS:
                    point = aspect_point(prom, asp, ray_mode, ctx=ctx)
                    try:
                        arc = crepusculine_arc(
                            sig,
                            point,
                            ctx,
                            motion=motion,
                            depression_deg=args.twilight_depression,
                            mode=args.twilight_mode,
                            sig_use_lat=use_lat,
                            prom_use_lat=use_lat,
                        )
                    except CircumpolarError:
                        continue
                    except ValueError as exc:
                        last_above_err = str(exc)
                        break
                    sig_ok = True
                    if arc <= args.max_arc:
                        try:
                            yrs = arc_to_years(arc, args.key, ctx, args.custom_key_rate)
                        except ValueError:
                            yrs = None
                        tw_hits.append(
                            DirectionHit(
                                significator=sig.name,
                                promissor=point.name,
                                aspect_deg=asp,
                                system="crepusculine",
                                motion=motion.value,
                                ray_mode=ray_mode.value,
                                arc_deg=arc,
                                years=yrs,
                                key=args.key,
                                promissor_lon=point.lon_deg,
                                promissor_lat=point.lat_deg,
                                note=f"crepusculine ({args.twilight_mode}, dep={args.twilight_depression:g}°)",
                            )
                        )
                else:
                    continue
                break
            if sig_ok:
                tw_geom.append(
                    {
                        "body": sig.name,
                        "dec_deg": round(s_dec, 4),
                        "twilight_arc_deg": None if t_arc is None else round(t_arc, 4),
                        "obscure_semi_arc_deg": round(o_arc, 4),
                        "continual_twilight": o_arc <= 0.0,
                    }
                )
            else:
                skipped_above.append(sig.name)
        if args.sig and not tw_geom and last_above_err is not None:
            raise ValueError(last_above_err)
        tw_hits.sort(key=lambda h: (h.arc_deg, h.significator, h.promissor))
        if args.latex:
            tex = export_latex_directions_table(
                tw_hits[: args.top],
                caption=(
                    f"Crepusculine primary directions ({args.twilight_mode}, "
                    f"{args.twilight_depression:g}° twilight, {args.key}) — {args.date} {args.time} UT"
                ),
                label="tab:directions-twilight",
            )
            print(tex, end="")
            return 0
        if args.json:
            _emit_json(
                {
                    "mode": "twilight",
                    "date": args.date,
                    "time_ut": args.time,
                    "calendar": cal,
                    "jd_ut": jd,
                    "lat_deg": args.lat,
                    "lon_deg": args.lon,
                    "ramc_deg": ramc,
                    "obliquity_deg": eps,
                    "motion": motion.value,
                    "ray_mode": ray_mode.value,
                    "key": args.key,
                    "twilight_mode": args.twilight_mode,
                    "twilight_depression_deg": args.twilight_depression,
                    "max_arc_deg": args.max_arc,
                    "significator_geometry": tw_geom,
                    "skipped_above_horizon": skipped_above,
                    "count": len(tw_hits),
                    "hits": [hit.as_dict() for hit in tw_hits],
                }
            )
            return 0
        print(
            f"Crepusculine / Parallel-of-Twilight Primary Directions "
            f"({args.twilight_mode}, dep={args.twilight_depression:g}°, {motion.value}, {args.key}) — "
            f"{args.date} {args.time} UT ({cal})"
        )
        print(f"  φ={args.lat:.2f}°, λ={args.lon:.2f}°, RAMC={ramc:.2f}°, ε={eps:.2f}°")
        for g in tw_geom:
            t_s = f"{g['twilight_arc_deg']:.2f}°" if g["twilight_arc_deg"] is not None else "continual"
            print(f"  {g['body']:8s}  dec={g['dec_deg']:+6.2f}°  T={t_s:>9s}  O={g['obscure_semi_arc_deg']:6.2f}°")
        if skipped_above:
            print(f"  Skipped (above horizon): {', '.join(skipped_above)}")
        for hit in tw_hits[: args.top]:
            yrs = f"{hit.years:6.2f} yr" if hit.years is not None else "    —  "
            print(f"  {hit.arc_dms:>9s} ({yrs})  {hit.significator:7s} → {hit.promissor:28s} [{hit.note}]")
        if not tw_hits:
            print("  (No crepusculine direction hits within --max-arc.)")
        return 0

    sigs = [_resolve_body(n, allow_angles=True) for n in (args.sig or ("ASC", "MC", "Sun", "Moon"))]
    proms = [_resolve_body(n, allow_angles=True) for n in (args.prom or SEVEN_CLASSICAL)]
    spec = DirectionSpec(
        system=PoleSystem(args.pole),
        motion=DirectionMotion(args.motion),
        ray_mode=RayLatMode(args.ray_mode),
        key=TimeKey(args.key),
        custom_deg_per_year=args.custom_key_rate,
    )
    hits = scan_directions(sigs, proms, ctx, spec=spec, max_arc_deg=args.max_arc)
    if args.latex:
        tex = export_latex_directions_table(
            hits[: args.top],
            caption=(
                f"Primary directions ({spec.system.value}, {spec.motion.value}, {spec.key.value}) — "
                f"{args.date} {args.time} UT"
            ),
            label="tab:directions",
        )
        print(tex, end="")
        return 0
    if args.json:
        _emit_json(
            {
                "mode": "scan",
                "date": args.date,
                "time_ut": args.time,
                "calendar": cal,
                "jd_ut": jd,
                "lat_deg": args.lat,
                "lon_deg": args.lon,
                "ramc_deg": ramc,
                "obliquity_deg": eps,
                "asc_deg": ctx.asc_lon_deg,
                "asc_formatted": format_lon(ctx.asc_lon_deg),
                "mc_deg": ctx.mc_lon_deg,
                "mc_formatted": format_lon(ctx.mc_lon_deg),
                "pole": spec.system.value,
                "motion": spec.motion.value,
                "ray_mode": spec.ray_mode.value,
                "key": spec.key.value,
                "max_arc_deg": args.max_arc,
                "count": len(hits),
                "hits": [hit.as_dict() for hit in hits],
            }
        )
        return 0
    print(
        f"Primary Directions ({spec.system.value}, {spec.motion.value}, {spec.key.value}) — "
        f"{args.date} {args.time} UT ({cal})"
    )
    print(
        f"  φ={args.lat:.2f}°, λ={args.lon:.2f}°, RAMC={ramc:.2f}°, ε={eps:.2f}° | "
        f"ASC {format_lon(ctx.asc_lon_deg)} · MC {format_lon(ctx.mc_lon_deg)}"
    )
    for hit in hits[: args.top]:
        yrs = f"{hit.years:6.2f} yr" if hit.years is not None else "    —  "
        print(f"  {hit.arc_dms:>9s} ({yrs})  {hit.significator:7s} → {hit.promissor:28s} [{hit.note}]")
    if not hits:
        print("  (No direction hits within --max-arc.)")
    return 0


def _cmd_phasis(args: argparse.Namespace) -> int:
    goal_map = {k.lower(): k for k in GOAL_YEAR_PERIODS}
    planet_vis_map = {k.lower(): k for k in ARCUS_VISIONIS_PLANETS["ptolemy"]}

    def _resolve_star(raw: str):
        try:
            return get_star(raw)
        except KeyError:
            raise ValueError(
                f"Unknown star {raw!r}; run 'sidera phasis --stars' to list the 30 catalogue stars."
            ) from None

    def _resolve_target(raw: str) -> str:
        low = raw.strip().lower()
        if low in planet_vis_map:
            return planet_vis_map[low]
        return _resolve_star(raw).name

    cal = args.calendar.lower()

    if args.stars:
        star_objs = [_resolve_star(args.star)] if args.star else list(BRIGHT_STARS.values())
        jd: float | None = None
        if args.date:
            y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
            jd = julday(y, m, d, h, calendar=cal)
        rows: list[dict[str, Any]] = []
        for s in star_objs:
            row: dict[str, Any] = {
                "name": s.name,
                "designation": s.designation,
                "ra_j2000_deg": s.ra,
                "dec_j2000_deg": s.dec,
                "mag": s.mag,
                "almagest_lon_deg": s.almagest_lon,
                "almagest_lon_str": format_lon(s.almagest_lon) if s.almagest_lon is not None else None,
                "almagest_lat_deg": s.almagest_lat,
                "almagest_mag": s.almagest_mag,
                "almagest_verified": s.almagest_verified,
                "temperament": list(s.temperament),
                "tetrabiblos_group": s.tetrabiblos_group,
                "note": s.note,
            }
            if jd is not None:
                pos = precess_star_to_jd(s, jd)
                row["lon_of_date_deg"] = pos.lon
                row["lon_of_date_str"] = format_lon(pos.lon)
                row["lat_of_date_deg"] = pos.lat
                row["ra_of_date_deg"] = pos.ra
                row["dec_of_date_deg"] = pos.dec
            rows.append(row)
        if args.json:
            _emit_json(
                {
                    "mode": "stars",
                    "count": len(rows),
                    "date": args.date,
                    "jd_ut": jd,
                    "stars": rows,
                }
            )
            return 0
        hdr = f" ({args.date})" if args.date else " (J2000 & Almagest AD 137)"
        print(f"Bright-Star Catalogue — {len(rows)} star(s){hdr}:")
        print(f"  {'Star':15s}  {'Desig':11s}  {'Mag':>5s}  {'Almagest (AD 137)':18s}  {'Temperament':18s}" + ("  Lon of Date" if jd is not None else ""))
        for r in rows:
            alm_s = r["almagest_lon_str"] or "—"
            temp_s = "/".join(r["temperament"])
            extra = f"  {r['lon_of_date_str']}" if jd is not None else ""
            print(f"  {r['name']:15s}  {r['designation']:11s}  {r['mag']:+5.2f}  {alm_s:18s}  {temp_s:18s}{extra}")
        return 0

    if args.goal_year:
        raw_body = args.goal_year.strip().lower()
        if raw_body == "all":
            bodies = list(GOAL_YEAR_PERIODS)
            label_body = "all"
        elif raw_body in goal_map:
            bodies = [goal_map[raw_body]]
            label_body = bodies[0]
        else:
            raise ValueError(
                f"Unknown Goal-Year body {args.goal_year!r}; choose from {', '.join(GOAL_YEAR_PERIODS)}, or all."
            )
        date_str = args.date or "2024-06-01"
        y, m, d, h = _parse_ymd_hms(date_str, args.time, calendar=cal)
        jd = julday(y, m, d, h, calendar=cal)
        returns: list[dict[str, Any]] = []
        for b in bodies:
            returns.extend(audit_goal_year_return(b, jd))
        if args.json:
            _emit_json(
                {
                    "mode": "goal_year",
                    "body": label_body,
                    "date": date_str,
                    "time_ut": args.time,
                    "calendar": cal,
                    "jd_target": jd,
                    "count": len(returns),
                    "returns": returns,
                }
            )
            return 0
        print(f"Babylonian Goal-Year Return Audit — {date_str} {args.time} UT ({cal}, JD {jd:.2f}):")
        print(f"  {'Body':8s}  {'Yrs':>3s}  {'Syn':>4s}  {'Sid':>4s}  {'ΔElong':>8s}  {'ΔLon':>8s}")
        for r in returns:
            print(
                f"  {r['body']:8s}  {r['years']:3d}  {r['synodic_periods']:4d}  {r['sidereal_revolutions']:4d}  "
                f"{r['delta_elongation_deg']:+7.2f}°  {r['delta_lon_deg']:+7.2f}°"
            )
        return 0

    if args.parans:
        if not args.date or args.lat is None:
            raise ValueError("--parans requires --date YYYY-MM-DD and --lat LAT.")
        _check_finite("lat", args.lat, -89.9, 89.9, False, False)
        if args.lon is not None:
            _check_finite("lon", args.lon, -180.0, 360.0)
        _check_finite("orb", args.orb, 0.0, 15.0, False, True)
        if args.obliquity is not None:
            _check_finite("obliquity", args.obliquity, 0.0, 45.0, False, False)
        y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
        jd = julday(y, m, d, h, calendar=cal)
        star_filter = [_resolve_star(args.star).name] if args.star else None
        parans = compute_star_parans(
            jd,
            args.lat,
            obliquity_deg=args.obliquity,
            orb_deg=args.orb,
            lon_deg=args.lon,
            stars=star_filter,
        )
        if args.json:
            _emit_json(
                {
                    "mode": "parans",
                    "date": args.date,
                    "time_ut": args.time,
                    "calendar": cal,
                    "jd_ut": jd,
                    "lat_deg": args.lat,
                    "lon_deg": args.lon,
                    "orb_deg": args.orb,
                    "count": len(parans),
                    "parans": parans,
                }
            )
            return 0
        print(
            f"Bright-Star Paranatellonta (Parans) — {args.date} {args.time} UT ({cal}) · "
            f"φ={args.lat:.2f}°, orb≤{args.orb:.2f}° ({len(parans)} match(es))"
        )
        for p in parans[:30]:
            print(
                f"  {p['star']:15s} {p['star_angle']:16s} with {p['planet']:8s} {p['planet_angle']:16s} "
                f"orb={p['orb_deg']:.3f}° ({p['orb_minutes_time']:.1f} min)"
            )
        if not parans:
            print("  (No parans found within orb.)")
        return 0

    if not args.date or args.lat is None:
        raise ValueError(
            "Provide --stars, --goal-year BODY, --parans --date YYYY-MM-DD --lat LAT, or --date YYYY-MM-DD --lat LAT."
        )
    _check_finite("lat", args.lat, -89.9, 89.9, False, False)
    lon = 0.0 if args.lon is None else _check_finite("lon", args.lon, -180.0, 360.0)
    if args.arcus_visionis is not None:
        _check_finite("arcus-visionis", args.arcus_visionis, 0.0, 45.0, False, False)
    y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
    jd = julday(y, m, d, h, calendar=cal)

    if args.year_scan:
        target = _resolve_target(args.star) if args.star else "Sirius"
        res = find_heliacal_events_in_year(
            target, y, args.lat, lon, av_override=args.arcus_visionis, calendar=cal
        )
        if args.json:
            _emit_json({"mode": "heliacal_year", "calendar": cal, **res})
            return 0
        print(
            f"Heliacal Visibility Events — {res['target']} in {format_hist_year(y)} at "
            f"φ={args.lat:.2f}°, λ={lon:.2f}° (arcus visionis {res['arcus_visionis_deg']:.2f}°)"
        )
        for ev in res["events"]:
            print(f"  {ev['phase']:22s}  {ev['date']:12s}  depression {ev['depression_deg']:5.2f}°")
        if not res["events"]:
            print("  (No horizon visibility transitions in this year.)")
        return 0

    targets = [_resolve_target(args.star)] if args.star else list(BRIGHT_STARS)
    statuses = [
        heliacal_phase_status(jd, t, args.lat, lon, av_override=args.arcus_visionis)
        for t in targets
    ]
    if args.json:
        _emit_json(
            {
                "mode": "heliacal",
                "date": args.date,
                "time_ut": args.time,
                "calendar": cal,
                "jd_ut": jd,
                "lat_deg": args.lat,
                "lon_deg": lon,
                "count": len(statuses),
                "targets": statuses,
            }
        )
        return 0
    print(f"Heliacal Visibility Status — {args.date} ({cal}) at φ={args.lat:.2f}°, λ={lon:.2f}°:")
    print(f"  {'Target':15s}  {'AV':>5s}  {'Rise Depr':>10s}  {'RiseVis':7s}  {'Set Depr':>10s}  {'SetVis':6s}")
    for st in statuses:
        if st["never_crosses_horizon"]:
            print(f"  {st['target']:15s}  {st['arcus_visionis_deg']:5.2f}  {'—':>10s}  {'circ/hd':7s}  {'—':>10s}  {'—':6s}")
            continue
        rd = st["rising"]["depression_deg"]
        sd = st["setting"]["depression_deg"]
        print(
            f"  {st['target']:15s}  {st['arcus_visionis_deg']:5.2f}  {rd:+9.2f}°  "
            f"{'yes' if st['rising_visible'] else 'no':7s}  {sd:+9.2f}°  {'yes' if st['setting_visible'] else 'no':6s}"
        )
    return 0


def _cmd_courts(args: argparse.Namespace) -> int:
    is_hours = bool(args.hours)
    is_decum = bool(args.decumbiture)
    is_cosmo = bool(args.cosmology)
    is_comet = args.comet_parallax is not None
    selected = sum([is_hours, is_decum, is_cosmo or is_comet])
    if selected == 0:
        raise ValueError("Provide one of --hours, --decumbiture, --cosmology, or --comet-parallax ARCMIN.")
    if selected > 1:
        raise ValueError("Choose only one mode: --hours, --decumbiture, or --cosmology/--comet-parallax.")

    if is_hours or is_decum:
        mode_flag = "--hours" if is_hours else "--decumbiture"
        if not args.date or args.lat is None or args.lon is None:
            raise ValueError(f"{mode_flag} requires --date YYYY-MM-DD, --lat LAT, and --lon LON.")
        _check_finite("lat", args.lat, -89.9, 89.9, False, False)
        _check_finite("lon", args.lon, -180.0, 360.0)
        cal = args.calendar.lower()
        y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
        if args.time_scale == "lmt":
            jd = jd_from_local_mean_time(y, m, d, h, args.lon, calendar=cal)
        else:
            jd = julday(y, m, d, h, calendar=cal)
        tz = args.lon / 15.0

        if is_hours:
            ph = planetary_hours_at(jd, args.lat, args.lon)
            tbl = planetary_hour_table(jd, args.lat, args.lon) if args.table else None
            if args.json:
                payload: dict[str, Any] = {
                    "mode": "hours",
                    "date": args.date,
                    "time": args.time,
                    "time_scale": args.time_scale,
                    "calendar": cal,
                    "lat_deg": args.lat,
                    "lon_deg": args.lon,
                    "planetary_hour": ph.as_dict(),
                    "sunrise_local": format_jd(ph.sunrise_jd, calendar=cal, tz_hours=tz),
                    "sunset_local": format_jd(ph.sunset_jd, calendar=cal, tz_hours=tz),
                    "hour_start_local": format_jd(ph.hour_start_jd, calendar=cal, tz_hours=tz),
                    "hour_end_local": format_jd(ph.hour_end_jd, calendar=cal, tz_hours=tz),
                }
                if tbl is not None:
                    payload["table"] = tbl
                _emit_json(payload)
                return 0
            half = "day" if ph.is_day else "night"
            print(
                f"Seasonal & Planetary Hours — {args.date} {args.time} {args.time_scale.upper()} ({cal}) · "
                f"φ={args.lat:.2f}°, λ={args.lon:.2f}°"
            )
            print(f"  Civil weekday   : {ph.civil_weekday}")
            print(f"  Planetary day   : {ph.planetary_day_name} (ruler: {ph.planetary_day_ruler})")
            print(
                f"  Seasonal hour   : {ph.seasonal_hour} ({half}, {ph.seasonal_hours_elapsed:.2f} elapsed, "
                f"{ph.hour_length_minutes:.1f} min/hr)"
            )
            print(f"  Hour ruler      : {ph.hour_ruler} (hour {ph.hour_of_planetary_day} of 24)")
            print(f"  Sunrise / Sunset: {format_jd(ph.sunrise_jd, calendar=cal, tz_hours=tz)} / {format_jd(ph.sunset_jd, calendar=cal, tz_hours=tz)}")
            print(
                f"  Hour window     : {format_jd(ph.hour_start_jd, calendar=cal, tz_hours=tz)} → "
                f"{format_jd(ph.hour_end_jd, calendar=cal, tz_hours=tz)}"
            )
            if tbl is not None:
                print("\n  Full 24-hour planetary day:")
                for row in tbl:
                    tag = "Day  " if row["is_day"] else "Night"
                    print(
                        f"    #{row['hour']:2d} ({tag} {row['seasonal_hour']:2d})  {row['ruler']:8s}  "
                        f"{format_jd(row['start_jd'], calendar=cal, tz_hours=tz)}"
                    )
            return 0

        _check_finite("orb", args.orb, 0.0, 30.0, False, True)
        res = compute_decumbiture_crises(jd, args.lat, args.lon, aspect_orb_deg=args.orb)
        if args.json:
            _emit_json(
                {
                    "mode": "decumbiture",
                    "date": args.date,
                    "time": args.time,
                    "time_scale": args.time_scale,
                    "calendar": cal,
                    "lat_deg": args.lat,
                    "lon_deg": args.lon,
                    "aspect_orb_deg": args.orb,
                    "moon_lon_onset_str": format_lon(res["moon_lon_onset"]),
                    **res,
                }
            )
            return 0
        print(
            f"Medical Decumbiture & Galenic Critical Days — {args.date} {args.time} {args.time_scale.upper()} ({cal}) · "
            f"φ={args.lat:.2f}°, λ={args.lon:.2f}°"
        )
        ph_on = res["planetary_hour_onset"]
        ph_str = f"{ph_on['hour_ruler']} ({'day' if ph_on['is_day'] else 'night'} hr {ph_on['seasonal_hour']})" if ph_on else "N/A"
        print(f"  Onset Moon: {format_lon(res['moon_lon_onset'])} | Onset planetary hour: {ph_str}")
        print(f"\n  {'Arc':>4s}  {'Day':>6s}  {'Kind':10s}  {'Local Date':31s}  {'Moon':16s}  {'Tally':>5s}  Aspects")
        for st in res["stations"]:
            asp = ", ".join(f"{a['aspect']} {a['planet']}" for a in st["aspects"]) or "—"
            print(
                f"  {st['arc_deg']:3d}°  {st['days_after_onset']:6.2f}  {st['kind']:10s}  "
                f"{st['date_local']:31s}  {format_lon(st['moon_lon']):16s}  {st['tally']:+5d}  {asp}"
            )
        return 0

    comet_res: dict[str, Any] | None = None
    if is_comet:
        _check_finite("comet-parallax", args.comet_parallax, 0.0, 5400.0, False, True)
        comet_res = comet_parallax_sphere_test(
            args.comet_parallax, is_upper_bound=not args.exact_parallax
        )

    if is_cosmo:
        _check_finite("stellar-parallax-limit", args.stellar_parallax_limit, 0.0, 60.0, False, True)
        models_json: dict[str, dict[str, Any]] = {}
        for k, m in COSMOLOGICAL_MODELS.items():
            entry: dict[str, Any] = {}
            for fk, fv in m.items():
                if isinstance(fv, tuple):
                    entry[fk] = list(fv)
                elif isinstance(fv, float) and math.isinf(fv):
                    entry[fk] = "infinite"
                else:
                    entry[fk] = fv
            models_json[k] = entry
        distances = compare_cosmological_distances()
        contiguity = ptolemaic_sphere_contiguity()
        mars_sun = mars_sun_orbit_intersection()
        stellar_bound = annual_stellar_parallax_bound(limit_arcmin=args.stellar_parallax_limit)
        if args.json:
            payload = {
                "mode": "cosmology",
                "models": models_json,
                "distances": distances,
                "ptolemaic_contiguity": contiguity,
                "mars_sun_intersection": mars_sun,
                "annual_stellar_parallax": stellar_bound,
            }
            if comet_res is not None:
                payload["comet_parallax_test"] = comet_res
            _emit_json(payload)
            return 0
        print("Cosmological Distance & Celestial-Sphere Comparator (Ptolemy · Copernicus · Tycho · Bruno):")
        print(f"  {'Body':8s}  {'Ptolemy (R_E)':20s}  {'Copernicus (AU)':>15s}  {'Modern (AU)':>11s}")
        for row in distances:
            ptol_s = f"{row['ptolemy_min_re']:7.1f}–{row['ptolemy_max_re']:<7.1f}"
            cop_s = f"{row['copernicus_radius_au']:.4f}" if row.get("copernicus_radius_au") is not None else "—"
            mod_s = f"{row['modern_radius_au']:.4f}" if row.get("modern_radius_au") is not None else "—"
            print(f"  {row['body']:8s}  {ptol_s:20s}  {cop_s:>15s}  {mod_s:>11s}")
        print(
            f"\n  Tycho Mars–Sun intersection: intersects={mars_sun['orbits_intersect']} "
            f"(Mars least distance {mars_sun['mars_least_distance_au']:.4f} AU < 1 AU; solid spheres possible: {mars_sun['solid_spheres_possible']})"
        )
        print(
            f"  Annual stellar parallax < {stellar_bound['limit_arcmin']:.2f}′ ⇒ stars > "
            f"{stellar_bound['min_star_distance_au']:.0f} AU ({stellar_bound['min_star_distance_re']:.0f} R_E)"
        )
        if comet_res is not None:
            print(f"  Comet parallax ({comet_res['horizontal_parallax_arcmin']:.2f}′): {comet_res['verdict']}")
        return 0

    assert comet_res is not None
    if args.json:
        _emit_json({"mode": "comet_parallax", **comet_res})
        return 0
    print(f"Comet Parallax Sphere Test (horizontal parallax = {comet_res['horizontal_parallax_arcmin']:.2f}′):")
    print(f"  Distance ({comet_res['distance_kind']}) : {comet_res['distance_re']:.2f} Earth radii")
    print(f"  Lunar shell top          : {comet_res['moon_shell_top_re']:.2f} R_E (parallax {comet_res['moon_shell_top_parallax_arcmin']:.2f}′)")
    print(f"  Supralunar               : {comet_res['supralunar']} ({comet_res['ptolemaic_region']})")
    print(f"  Verdict                  : {comet_res['verdict']}")
    return 0


def _parse_observed_longitudes_mapping(raw_map: dict[str, Any]) -> dict[str, float]:
    """Parse a mapping of planet names -> float degrees or sign-degree strings."""
    if not isinstance(raw_map, dict) or not raw_map:
        raise ValueError("Observed longitudes JSON must be a non-empty object mapping planet names to longitudes.")
    out: dict[str, float] = {}
    for k, v in raw_map.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[str(k)] = _check_finite(f"longitude[{k}]", float(v)) % 360.0
        elif isinstance(v, str):
            out[str(k)] = _parse_lon_or_number(v) % 360.0
        elif isinstance(v, dict) and "lon_deg" in v:
            out[str(k)] = _check_finite(f"longitude[{k}]", float(v["lon_deg"])) % 360.0
        else:
            raise ValueError(f"Unsupported longitude value for {k!r}: {v!r}")
    return out


def _cmd_ephem_compare(args: argparse.Namespace) -> int:
    want_latex = bool(getattr(args, "latex", False))
    if args.json and want_latex:
        raise ValueError("Cannot combine --json and --latex.")

    classify_arg = getattr(args, "classify", None)
    chart_id_arg = getattr(args, "chart_id", None)
    mars_vic_arg = getattr(args, "mars_vicarious", None)
    has_classify = classify_arg is not None or chart_id_arg is not None
    has_mars_vic = mars_vic_arg is not None

    if not args.date and not args.alfonsine_eras and not has_classify and not has_mars_vic:
        raise ValueError(
            "Provide --date YYYY-MM-DD, --chart-id ID, --classify ..., --mars-vicarious [M_DEG], and/or --alfonsine-eras."
        )

    mars_vic_query = None
    mars_vic_sweep = None
    if has_mars_vic:
        try:
            m_deg = _check_finite("mars-vicarious mean anomaly", float(mars_vic_arg))
        except ValueError:
            raise ValueError(f"--mars-vicarious expects a finite mean anomaly in degrees, got {mars_vic_arg!r}") from None
        mars_vic_query = kepler_mars_vicarious_vs_ellipse(m_deg)
        mars_vic_sweep = [
            kepler_mars_vicarious_vs_ellipse(float(ang))
            for ang in (0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0)
        ]

    radix_mode = args.radix_mode
    era_rep: dict[str, Any] | None = None
    epochs_out: dict[str, Any] | None = None
    if args.alfonsine_eras:
        era_rep = verify_alfonsine_era_consistency()
        epochs_out = {k: asdict(v) for k, v in ALFONSINE_1483_EPOCHS.items()}

    if not args.date and not has_classify:
        if has_mars_vic and not args.alfonsine_eras:
            assert mars_vic_query is not None and mars_vic_sweep is not None
            if args.json:
                _emit_json(
                    _sanitize_json(
                        {
                            "mode": "mars_vicarious",
                            "engines": list(ALL_EPHEMERIS_ENGINES),
                            "query": mars_vic_query.to_dict(),
                            "octant_sweep": [row.to_dict() for row in mars_vic_sweep],
                            "rudolphine_provenance": dict(RUDOLPHINE_PROVENANCE),
                        }
                    )
                )
                return 0
            if want_latex:
                lrows = [
                    f"${row.mean_anomaly_deg:.1f}^\\circ$ & ${row.ellipse_lon_deg:.4f}^\\circ$ & "
                    f"${row.bisected_minus_vicarious_arcmin:+.2f}'$ & ${row.bisected_minus_ellipse_arcmin:+.2f}'$ & "
                    f"${row.vicarious_minus_ellipse_arcmin:+.2f}'$ & ${row.vicarious_radius_error_pct:+.2f}\\%$"
                    for row in mars_vic_sweep
                ]
                tex = _latex_simple_table(
                    "r r r r r r",
                    "$M$ & True Ellipse $\\nu$ & Bisected $-$ Vic. & Bisected $-$ Ell. & Vic. $-$ Ell. & Vic. $\\Delta r$",
                    lrows,
                    caption="Kepler (1609) Astronomia Nova Ch. 16--58: Mars Circular Vicarious vs. Bisected Ellipse Octant Proof",
                    label="tab:kepler-mars-vicarious",
                    notes=[
                        f"At $M = {mars_vic_query.mean_anomaly_deg:.1f}^\\circ$: bisected equant $-$ vicarious $= {mars_vic_query.bisected_minus_vicarious_arcmin:+.2f}'$, "
                        f"bisected $-$ ellipse $= {mars_vic_query.bisected_minus_ellipse_arcmin:+.2f}'$, "
                        f"Kepler equation residual ${mars_vic_query.kepler_residual_rad:.2e}$ rad."
                    ],
                )
                print(tex, end="")
                return 0
            _print_mars_vicarious(mars_vic_query, mars_vic_sweep)
            return 0
        assert era_rep is not None and epochs_out is not None
        if args.json:
            payload_e: dict[str, Any] = {
                "mode": "alfonsine_eras",
                "alfonsine_radix_mode": radix_mode,
                "alfonsine_1483_epochs": epochs_out,
                "alfonsine_era_consistency": era_rep,
                "alfonsine_provenance": dict(ALFONSINE_PROVENANCE),
            }
            if mars_vic_query is not None and mars_vic_sweep is not None:
                payload_e["mars_vicarious"] = {
                    "query": mars_vic_query.to_dict(),
                    "octant_sweep": [row.to_dict() for row in mars_vic_sweep],
                }
            _emit_json(_sanitize_json(payload_e))
            return 0
        _print_alfonsine_eras(era_rep, epochs_out)
        if mars_vic_query is not None and mars_vic_sweep is not None:
            print()
            _print_mars_vicarious(mars_vic_query, mars_vic_sweep)
        return 0

    cal = args.calendar.lower()
    jd: float | None = None
    date_label: str = args.date or ""
    time_label: str = args.time
    chart_id_used: str | None = None
    chart_title: str | None = None
    obs_longitudes: dict[str, float] | None = None

    if args.date:
        y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
        jd = julday(y, m, d, h, calendar=cal)

    def _load_corpus_for_classify(cid: str):
        try:
            rec = get_corpus_record(cid)
        except KeyError:
            raise ValueError(
                f"Unknown corpus chart {cid!r}; run 'sidera corpus --list' to list available chart IDs."
            ) from None
        if not rec.planets:
            raise ValueError(f"Corpus chart {cid!r} has no stored planetary longitudes to classify.")
        if rec.julian_day_ut is None and jd is None:
            raise ValueError(f"Corpus chart {cid!r} has no fixed julian_day_ut; provide --date YYYY-MM-DD.")
        return rec

    def _corpus_planet_longitudes(rec) -> dict[str, float]:
        lons = rec.planet_longitudes(attested_only=(rec.positions_status != "modern_reference"))
        return lons if lons else {b: p.lon_deg for b, p in rec.planets.items()}

    if chart_id_arg is not None:
        rec = _load_corpus_for_classify(chart_id_arg)
        chart_id_used = rec.id
        chart_title = rec.title
        obs_longitudes = _corpus_planet_longitudes(rec)
        if jd is None:
            assert rec.julian_day_ut is not None
            jd = float(rec.julian_day_ut)
            date_label = rec.date_display
            time_label = "UT"
            cal = rec.calendar
    elif classify_arg is not None:
        if classify_arg == "__auto__":
            if jd is not None:
                raise ValueError("Pass a JSON object, JSON file, or corpus chart ID to --classify (or pair with --chart-id ID).")
            rec = _load_corpus_for_classify("reinhold_1551_duke_albrecht_1490")
            chart_id_used = rec.id
            chart_title = rec.title
            obs_longitudes = _corpus_planet_longitudes(rec)
            assert rec.julian_day_ut is not None
            jd = float(rec.julian_day_ut)
            date_label = rec.date_display
            time_label = "UT"
            cal = rec.calendar
        else:
            raw_s = classify_arg.strip()
            parsed_obj: Any = None
            if raw_s.startswith("{"):
                try:
                    parsed_obj = json.loads(raw_s)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON passed to --classify: {exc}") from None
            elif pathlib.Path(raw_s).is_file():
                try:
                    parsed_obj = json.loads(pathlib.Path(raw_s).read_text(encoding="utf-8"))
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON in file {raw_s!r}: {exc}") from None
            else:
                try:
                    rec = _load_corpus_for_classify(raw_s)
                except ValueError:
                    raise ValueError(
                        f"Could not parse --classify value {raw_s!r} as JSON object, existing JSON file, or corpus chart ID."
                    ) from None
                chart_id_used = rec.id
                chart_title = rec.title
                obs_longitudes = _corpus_planet_longitudes(rec)
                if jd is None:
                    assert rec.julian_day_ut is not None
                    jd = float(rec.julian_day_ut)
                    date_label = rec.date_display
                    time_label = "UT"
                    cal = rec.calendar

            if parsed_obj is not None:
                if not isinstance(parsed_obj, dict):
                    raise ValueError("--classify JSON must be an object mapping planet names to longitudes.")
                if "planets" in parsed_obj and isinstance(parsed_obj["planets"], dict):
                    obs_longitudes = _parse_observed_longitudes_mapping(parsed_obj["planets"])
                    if jd is None and "julian_day_ut" in parsed_obj and parsed_obj["julian_day_ut"] is not None:
                        jd = _check_finite("julian_day_ut", float(parsed_obj["julian_day_ut"]))
                        date_label = str(parsed_obj.get("date_display", f"JD {jd:.4f}"))
                        time_label = "UT"
                elif "longitudes" in parsed_obj and isinstance(parsed_obj["longitudes"], dict):
                    obs_longitudes = _parse_observed_longitudes_mapping(parsed_obj["longitudes"])
                    if jd is None and "jd_ut" in parsed_obj and parsed_obj["jd_ut"] is not None:
                        jd = _check_finite("jd_ut", float(parsed_obj["jd_ut"]))
                        date_label = str(parsed_obj.get("date", f"JD {jd:.4f}"))
                        time_label = "UT"
                else:
                    obs_longitudes = _parse_observed_longitudes_mapping(parsed_obj)
                if jd is None:
                    raise ValueError("--classify with raw longitude JSON requires --date YYYY-MM-DD (or jd_ut in JSON).")

    assert jd is not None
    rows = compare_historical_ephemerides(
        jd,
        include_swiss=True,
        alfonsine_radix_mode=radix_mode,
        include_battani=True,
        include_toledan=True,
        include_prutenic=True,
        include_rudolphine=True,
    )
    lat_rows = compare_latitudes(jd)
    prec = alfonsine_precession(jd)
    tol_trep = toledan_trepidation(jd)
    cop_prec = copernican_precession_and_obliquity(jd)
    cls_report = (
        classify_ephemeris_tradition(jd, obs_longitudes, alfonsine_radix_mode=radix_mode)
        if obs_longitudes is not None
        else None
    )

    if args.json:
        enriched: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["swiss_lon_str"] = format_lon(r["swiss_lon_deg"])
            item["almagest_lon_str"] = format_lon(r["almagest_lon_deg"])
            item["handy_tables_lon_str"] = format_lon(r["handy_tables_lon_deg"])
            item["al_battani_lon_str"] = format_lon(r["al_battani_lon_deg"])
            item["toledan_lon_str"] = format_lon(r["toledan_lon_deg"])
            item["alfonsine_lon_str"] = format_lon(r["alfonsine_lon_deg"])
            item["prutenic_lon_str"] = format_lon(r["prutenic_lon_deg"])
            item["rudolphine_lon_str"] = format_lon(r["rudolphine_lon_deg"])
            enriched.append(item)
        payload: dict[str, Any] = {
            "date": date_label,
            "time_ut": time_label,
            "calendar": cal,
            "jd_ut": jd,
            "engines": list(ALL_EPHEMERIS_ENGINES),
            "eras": summarize_eras(jd),
            "include_latitudes": bool(args.latitudes),
            "alfonsine_radix_mode": radix_mode,
            "toledan_trepidation": tol_trep.to_dict(),
            "alfonsine_precession": {
                "linear_deg": round(prec.linear_deg, 5),
                "access_argument_deg": round(prec.access_argument_deg, 5),
                "trepidation_deg": round(prec.trepidation_deg, 5),
                "total_deg": round(prec.total_deg, 5),
            },
            "copernican_precession": cop_prec.to_dict(),
            "toledan_provenance": dict(TOLEDAN_PROVENANCE),
            "alfonsine_provenance": dict(ALFONSINE_PROVENANCE),
            "al_battani_provenance": dict(BATTANI_PROVENANCE),
            "prutenic_provenance": dict(PRUTENIC_PROVENANCE),
            "rudolphine_provenance": dict(RUDOLPHINE_PROVENANCE),
            "bodies": enriched,
            "latitudes": lat_rows,
        }
        if cls_report is not None:
            payload["mode"] = "classify"
            if chart_id_used is not None:
                payload["chart_id"] = chart_id_used
                payload["chart_title"] = chart_title
            payload["observed_longitudes"] = dict(obs_longitudes or {})
            payload["classification"] = cls_report.to_dict()
        if mars_vic_query is not None and mars_vic_sweep is not None:
            payload["mars_vicarious"] = {
                "query": mars_vic_query.to_dict(),
                "octant_sweep": [row.to_dict() for row in mars_vic_sweep],
            }
        if era_rep is not None and epochs_out is not None:
            payload["alfonsine_1483_epochs"] = epochs_out
            payload["alfonsine_era_consistency"] = era_rep
        _emit_json(_sanitize_json(payload))
        return 0

    if want_latex:
        if cls_report is not None:
            lrows = [
                f"{sc.rank} & {latex_escape(sc.label)} & {sc.n_bodies} & "
                f"${sc.rms_deg:.3f}^\\circ$ & ${sc.median_abs_deg:.3f}^\\circ$ & "
                f"${sc.max_abs_deg:.3f}^\\circ$ & ${sc.mean_bias_deg:+.3f}^\\circ$"
                for sc in cls_report.rankings
            ]
            cap_subj = chart_title or date_label
            tex = _latex_simple_table(
                "r l r r r r r",
                "Rank & Ephemeris Engine & $N$ & RMS & Median $|\\Delta|$ & Max $|\\Delta|$ & Mean Bias",
                lrows,
                caption=f"Eight-Engine Ephemeris-Tradition Forensic Classification — {cap_subj}",
                label=f"tab:ephem-classify-{chart_id_used or 'custom'}",
                notes=[
                    f"Best match: {latex_escape(EPHEMERIS_TRADITION_LABELS.get(cls_report.best_engine, cls_report.best_engine))} "
                    f"(RMS ${cls_report.best_rms_deg:.3f}^\\circ$, confidence: {latex_escape(cls_report.confidence)})."
                ],
            )
            print(tex, end="")
            return 0
        lrows = []
        for r in rows:
            lbl = "Caput Drac." if r["body"] == "AscendingNode" else ("Cauda Drac." if r["body"] == "DescendingNode" else r["body"])
            lrows.append(
                f"{latex_escape(lbl)} & {latex_lon(r['swiss_lon_deg'])} & "
                f"${r['almagest_dlon_deg']:+.2f}^\\circ$ & ${r['handy_tables_dlon_deg']:+.2f}^\\circ$ & "
                f"${r['al_battani_dlon_deg']:+.2f}^\\circ$ & ${r['toledan_dlon_deg']:+.2f}^\\circ$ & "
                f"${r['alfonsine_dlon_deg']:+.2f}^\\circ$ & ${r['prutenic_dlon_deg']:+.2f}^\\circ$ & "
                f"${r['rudolphine_dlon_deg']:+.2f}^\\circ$"
            )
        tex = _latex_simple_table(
            "l l r r r r r r r",
            "Body & Swiss Sky & $\\Delta$ Alm. & $\\Delta$ HT & $\\Delta$ Battani & $\\Delta$ Toledan & $\\Delta$ Alfons. & $\\Delta$ Prut. & $\\Delta$ Rud.",
            lrows,
            caption=f"Eight-Engine Historical Ephemeris Comparison — {date_label} {time_label} ({cal})",
            label="tab:ephem-compare-8engine",
        )
        print(tex, end="")
        return 0

    print(
        f"Eight-Engine Historical Ephemeris Comparison — {date_label} {time_label} ({cal}) · JD {jd:.4f}\n"
        f"  Toledan (1080)  : Thabit pure trepidation {tol_trep.total_deg:+.3f}° (arg {tol_trep.argument_deg:.2f}°, linear 0°)\n"
        f"  Alfonsine ({radix_mode}): linear {prec.linear_deg:+.2f}° + trepidation {prec.trepidation_deg:+.2f}° = {prec.total_deg:+.2f}°\n"
        f"  Prutenic (1551) : precession {cop_prec.true_precession_deg:.3f}° (libration {cop_prec.libration_deg:+.3f}°, "
        f"ε={cop_prec.obliquity_deg:.3f}°, e_sun={cop_prec.solar_eccentricity:.4f})\n"
        f"  Rudolphine(1627): Kepler elliptical orbits (Uraniborg 12°41′46″ E, Earth e=0.01800, Mars e=0.09265)"
    )
    print(
        f"\n{'Body':11s}  {'Swiss/Modern':14s}  {'Alm (Δ)':>9s}  {'HT (Δ)':>9s}  "
        f"{'Batt (Δ)':>9s}  {'Tol (Δ)':>9s}  {'Alf (Δ)':>9s}  {'Prut (Δ)':>9s}  {'Rud (Δ)':>9s}"
    )
    for r in rows:
        label = r["body"]
        if label in NODE_ALIASES:
            label = "Caput Drac." if label == "AscendingNode" else "Cauda Drac."
        print(
            f"{label:11s}  {format_lon(r['swiss_lon_deg']):14s}  "
            f"{r['almagest_dlon_deg']:+8.2f}°  {r['handy_tables_dlon_deg']:+8.2f}°  "
            f"{r['al_battani_dlon_deg']:+8.2f}°  {r['toledan_dlon_deg']:+8.2f}°  "
            f"{r['alfonsine_dlon_deg']:+8.2f}°  {r['prutenic_dlon_deg']:+8.2f}°  "
            f"{r['rudolphine_dlon_deg']:+8.2f}°"
        )

    if cls_report is not None:
        hdr_subj = f" — {chart_title} [{chart_id_used}]" if chart_id_used else ""
        print(f"\nForensic 8-Engine Ephemeris-Tradition Classification{hdr_subj}:")
        print(
            f"  Best match : {cls_report.best_engine} ({EPHEMERIS_TRADITION_LABELS.get(cls_report.best_engine, cls_report.best_engine)}) | "
            f"RMS = {cls_report.best_rms_deg:.3f}° | runner-up: {cls_report.runner_up_engine} ({cls_report.runner_up_rms_deg:.3f}°) | "
            f"ratio = {cls_report.separation_ratio:.2f}x | confidence = {cls_report.confidence}"
        )
        print(
            f"  {'Rank':4s}  {'Engine':14s}  {'Label':36s}  {'N':>2s}  {'RMS':>7s}  {'Med |Δ|':>7s}  {'Max |Δ|':>7s}  {'Bias':>7s}"
        )
        for sc in cls_report.rankings:
            print(
                f"  {sc.rank:4d}  {sc.engine:14s}  {sc.label[:36]:36s}  {sc.n_bodies:2d}  "
                f"{sc.rms_deg:6.3f}°  {sc.median_abs_deg:6.3f}°  {sc.max_abs_deg:6.3f}°  {sc.mean_bias_deg:+6.3f}°"
            )
        best_sc = cls_report.rankings[0]
        res_s = ", ".join(f"{b}={d:+.2f}°" for b, d in best_sc.residuals_deg.items())
        print(f"  Best-engine residuals (obs - model): {res_s}")

    if args.latitudes:
        by_body = {r["body"]: r for r in rows}
        print(
            f"\nEcliptic Latitudes (β) — Book XIII vs. Handy Tables (Δβ = β_HT − β_Alm):\n"
            f"{'Body':10s}  {'Swiss β':>8s}  {'Almagest':>9s}  {'Handy T.':>9s}  "
            f"{'Δβ':>7s}  {'Battani':>8s}  {'Toledan':>8s}  {'Alfons.':>8s}  {'Pruten.':>8s}  {'Rudolph.':>8s}"
        )
        for lr in lat_rows:
            b = lr["body"]
            rb = by_body[b]
            print(
                f"{b:10s}  {rb['swiss_lat_deg']:+7.2f}°  {lr['beta_almagest_deg']:+8.2f}°  "
                f"{lr['beta_handy_tables_deg']:+8.2f}°  {lr['delta_beta_deg']:+6.2f}°  "
                f"{rb['al_battani_lat_deg']:+7.2f}°  {rb['toledan_lat_deg']:+7.2f}°  "
                f"{rb['alfonsine_lat_deg']:+7.2f}°  {rb['prutenic_lat_deg']:+7.2f}°  "
                f"{rb['rudolphine_lat_deg']:+7.2f}°"
            )
    if mars_vic_query is not None and mars_vic_sweep is not None:
        print()
        _print_mars_vicarious(mars_vic_query, mars_vic_sweep)
    if era_rep is not None and epochs_out is not None:
        print()
        _print_alfonsine_eras(era_rep, epochs_out)
    if radix_mode == "parisian_1483":
        print(
            "\nProvenance: Ratdolt 1483 Parisian Alfonsine, Toledan Tables (al-Zarqali/Thabit), "
            "Nallino 1899–1907 al-Battani (Raqqa), Reinhold 1551/1585 Prutenic (Koenigsberg), "
            "and Kepler 1627 Tabulae Rudolphinae (Uraniborg)."
        )
    else:
        print(
            "\nNote: Legacy reconstructed_1252 Alfonsine mode selected; use --radix-mode parisian_1483 for 1483 printed tables."
        )
    return 0


def _print_mars_vicarious(q: Any, sweep: list[Any]) -> None:
    print(
        f"Kepler (1609) Astronomia Nova Ch. 16–58 — Mars Circular Vicarious vs. Bisected Ellipse:\n"
        f"  Parameters : e_ellipse = {q.e_ellipse:.6f}, a = {q.a_au:.5f} AU | "
        f"vicarious (e1={q.e1_vicarious:.5f}, e2={q.e2_vicarious:.5f})\n"
        f"  Query M={q.mean_anomaly_deg:.2f}° : true ν = {q.ellipse_lon_deg:.5f}° (r={q.ellipse_radius_au:.5f} AU, "
        f"Kepler residual {q.kepler_residual_rad:.2e} rad)\n"
        f"               bisected − vicarious = {q.bisected_minus_vicarious_arcmin:+.3f}′ | "
        f"bisected − ellipse = {q.bisected_minus_ellipse_arcmin:+.3f}′ | "
        f"vicarious − ellipse = {q.vicarious_minus_ellipse_arcmin:+.3f}′ (Δr = {q.vicarious_radius_error_pct:+.2f}%)"
    )
    print(f"\n  {'M (deg)':>8s}  {'Ellipse ν':>10s}  {'Bis-Vic':>9s}  {'Bis-Ell':>9s}  {'Vic-Ell':>9s}  {'Lunula':>9s}  {'Vic Δr':>8s}")
    for row in sweep:
        print(
            f"  {row.mean_anomaly_deg:8.1f}  {row.ellipse_lon_deg:10.4f}  "
            f"{row.bisected_minus_vicarious_arcmin:+8.3f}′  {row.bisected_minus_ellipse_arcmin:+8.3f}′  "
            f"{row.vicarious_minus_ellipse_arcmin:+8.3f}′  {row.lunula_circle_minus_ellipse_arcmin:+8.3f}′  "
            f"{row.vicarious_radius_error_pct:+7.2f}%"
        )


def _print_alfonsine_eras(era_rep: dict[str, Any], epochs_out: dict[str, Any]) -> None:
    print("Parisian Alfonsine 1483 Toledo Epochs & Cross-Era Consistency (ΔJD × daily_rate == Δradix):")
    print(f"  Edition : {era_rep['edition']}")
    print(
        f"  Summary : {'ALL PASSED' if era_rep['all_passed'] else 'FAILURES'} | "
        f"{era_rep['tables_checked']} tables × 3 pairs ({era_rep['era_pairs_checked']} checks) | "
        f"max residual (5/6-col) = {era_rep['max_residual_arcsec_high_precision']:.4f}″ | "
        f"max (all) = {era_rep['max_residual_arcsec_all']:.4f}″"
    )
    print(f"\n  {'Era':14s}  {'Toledo Noon JDN':>15s}  {'Δ from Incarn.':>14s}  {'Date (Julian)'}")
    for key, ep in epochs_out.items():
        print(
            f"  {key:14s}  {ep['jdn_toledo_noon']:15.1f}  {ep['days_from_incarnation']:+14d}d  "
            f"{ep['civil_date_julian']}"
        )
    print(f"\n  {'Table':38s}  {'Fol.':5s}  {'Cols':>4s}  {'Max |Δ|':>9s}  Status")
    for row in era_rep["rows"]:
        st = "PASS" if row["passed"] else "FAIL"
        print(
            f"  {row['table']:38s}  {row['signature']:5s}  {row['columns_printed']:4d}  "
            f"{row['max_abs_residual_arcsec']:8.4f}″  {st}"
        )


def _cmd_corpus(args: argparse.Namespace) -> int:
    has_list = bool(args.list)
    has_show = args.show is not None
    has_verify = bool(args.verify_all)
    has_latex = args.export_latex is not None
    has_dishas = args.export_dishas is not None
    has_csv = bool(args.export_csv)
    has_ephem_summary = bool(getattr(args, "ephem_summary", False))
    want_latex = bool(getattr(args, "latex", False))

    if args.json and want_latex:
        raise ValueError("Cannot combine --json and --latex.")

    # Allow `--show ID --export-dishas` shorthand
    if has_show and has_dishas and args.export_dishas == "__all__":
        args.export_dishas = args.show
        has_show = False

    n_modes = sum([has_list, has_show, has_verify, has_latex, has_dishas, has_csv, has_ephem_summary])
    if n_modes == 0:
        raise ValueError(
            "Provide one of --list, --show ID, --verify-all, --ephem-summary, --export-latex ID, --export-dishas [ID], or --export-csv."
        )
    if n_modes > 1:
        raise ValueError(
            "Choose only one corpus action: --list, --show ID, --verify-all, --ephem-summary, --export-latex ID, --export-dishas, or --export-csv."
        )
    if want_latex and not has_ephem_summary:
        raise ValueError("--latex is supported with --ephem-summary (use --export-latex ID for individual charts).")

    def _get_rec(chart_id: str):
        try:
            return get_corpus_record(chart_id)
        except KeyError:
            raise ValueError(
                f"Unknown corpus chart {chart_id!r}; run 'sidera corpus --list' to list available chart IDs."
            ) from None

    if has_ephem_summary:
        records = filter_corpus(tradition=args.tradition, category=args.category)
        ver_rep = verify_corpus_all(records)
        s = ver_rep.summary()
        rec_by_id = {r.id: r for r in records}

        tradition_counts: dict[str, int] = {t: 0 for t in TRADITIONS}
        category_counts: dict[str, int] = {c: 0 for c in CATEGORIES}
        for r in records:
            tradition_counts[r.tradition] = tradition_counts.get(r.tradition, 0) + 1
            category_counts[r.category] = category_counts.get(r.category, 0) + 1

        ephem_rows: dict[str, dict[str, Any]] = {
            eng: {
                "engine": eng,
                "label": EPHEMERIS_TRADITION_LABELS.get(eng, eng),
                "count": 0,
                "decisive": 0,
                "probable": 0,
                "ambiguous": 0,
                "rms_values": [],
            }
            for eng in ALL_EPHEMERIS_ENGINES
        }
        house_rows: dict[str, dict[str, Any]] = {}
        trad_x_ephem: dict[str, dict[str, int]] = {}

        for vr in ver_rep.results:
            rec = rec_by_id[vr.chart_id]
            if vr.ephemeris_best_match is not None:
                eng = vr.ephemeris_best_match
                er = ephem_rows[eng]
                er["count"] += 1
                conf = vr.ephemeris_confidence or "ambiguous"
                if conf in ("decisive", "probable", "ambiguous"):
                    er[conf] += 1
                if vr.ephemeris_rms_deg is not None:
                    er["rms_values"].append(float(vr.ephemeris_rms_deg))
                tx = trad_x_ephem.setdefault(rec.tradition, {})
                tx[eng] = tx.get(eng, 0) + 1
            if vr.house_report is not None:
                bm = vr.house_report.best_match
                sys_key = bm.system.value
                hr = house_rows.setdefault(
                    sys_key,
                    {
                        "system": sys_key,
                        "label": HOUSE_SYSTEM_LABELS.get(bm.system, sys_key),
                        "count": 0,
                        "rms_values": [],
                    },
                )
                hr["count"] += 1
                hr["rms_values"].append(float(bm.rms_error_deg))

        ephem_breakdown = []
        for eng in ALL_EPHEMERIS_ENGINES:
            er = ephem_rows[eng]
            vals = er.pop("rms_values")
            er["mean_rms_deg"] = round(sum(vals) / len(vals), 4) if vals else None
            ephem_breakdown.append(er)

        house_breakdown = []
        for sys_key, hr in sorted(house_rows.items(), key=lambda kv: (-kv[1]["count"], kv[0])):
            vals = hr.pop("rms_values")
            hr["mean_rms_deg"] = round(sum(vals) / len(vals), 4) if vals else None
            house_breakdown.append(hr)

        if args.json:
            _emit_json(
                _sanitize_json(
                    {
                        "mode": "ephem_summary",
                        "tradition": args.tradition,
                        "category": args.category,
                        "summary": s,
                        "tradition_counts": tradition_counts,
                        "category_counts": category_counts,
                        "ephemeris_breakdown": ephem_breakdown,
                        "house_breakdown": house_breakdown,
                        "tradition_x_ephemeris": trad_x_ephem,
                    }
                )
            )
            return 0

        if want_latex:
            erows = []
            for e in ephem_breakdown:
                rms_tex = f"${e['mean_rms_deg']:.3f}^\\circ$" if e["mean_rms_deg"] is not None else "---"
                erows.append(
                    f"{latex_escape(e['label'])} & {e['count']} & {e['decisive']} & {e['probable']} & {e['ambiguous']} & {rms_tex}"
                )
            t1 = _latex_simple_table(
                "l r r r r r",
                "Ephemeris Tradition & Charts & Decisive & Probable & Ambiguous & Mean RMS",
                erows,
                caption=f"Open Historical Horoscope Corpus ({s['n_records']} charts) — Ephemeris-Tradition Breakdown",
                label="tab:corpus-ephem-summary",
            )
            hrows = []
            for h in house_breakdown:
                rms_tex = f"${h['mean_rms_deg']:.3f}^\\circ$" if h["mean_rms_deg"] is not None else "---"
                hrows.append(f"{latex_escape(h['label'])} & {h['count']} & {rms_tex}")
            t2 = _latex_simple_table(
                "l r r",
                "House Division Canon & Charts & Mean RMS",
                hrows,
                caption=f"Open Historical Horoscope Corpus ({s['n_records']} charts) — House-Canon Breakdown",
                label="tab:corpus-house-summary",
            )
            print(t1 + "\n" + t2, end="")
            return 0

        print(
            f"Open Historical Horoscope Corpus — Ephemeris-Tradition & House-Canon Summary ({s['n_records']} charts)\n"
            f"  Schema OK: {s['schema_ok']}/{s['n_records']} | Paleography OK: {s['paleography_ok']}/{s['n_records']} "
            f"({s['numerals_checked']} numerals)\n"
            f"  Astronomically audited: {s['astronomically_audited']} | Latitude solved: {s['latitude_solved']} | "
            f"Ephemeris classified: {s['ephemeris_classified']} | Houses ranked: {s['house_systems_ranked']}"
        )
        print("\nEphemeris-Tradition Breakdown (8 engines):")
        print(f"  {'Engine':14s}  {'Tradition':32s}  {'Charts':>6s}  {'Decis.':>6s}  {'Prob.':>5s}  {'Ambig.':>6s}  {'Mean RMS':>8s}")
        for e in ephem_breakdown:
            rms_s = f"{e['mean_rms_deg']:.3f}°" if e["mean_rms_deg"] is not None else "—"
            print(
                f"  {e['engine']:14s}  {e['label'][:32]:32s}  {e['count']:6d}  {e['decisive']:6d}  "
                f"{e['probable']:5d}  {e['ambiguous']:6d}  {rms_s:>8s}"
            )
        print("\nHouse-Canon Breakdown:")
        print(f"  {'System':16s}  {'Label':32s}  {'Charts':>6s}  {'Mean RMS':>8s}")
        for h in house_breakdown:
            rms_s = f"{h['mean_rms_deg']:.3f}°" if h["mean_rms_deg"] is not None else "—"
            print(f"  {h['system']:16s}  {h['label'][:32]:32s}  {h['count']:6d}  {rms_s:>8s}")
        print("\nTraditions:")
        print("  " + " | ".join(f"{t}: {tradition_counts[t]}" for t in TRADITIONS))
        print("Categories:")
        print("  " + " | ".join(f"{c}: {category_counts[c]}" for c in CATEGORIES))
        return 0

    if has_list:
        records = filter_corpus(tradition=args.tradition, category=args.category)
        if args.json:
            _emit_json(
                {
                    "mode": "list",
                    "tradition": args.tradition,
                    "category": args.category,
                    "count": len(records),
                    "records": [
                        {
                            "id": r.id,
                            "title": r.title,
                            "tradition": r.tradition,
                            "category": r.category,
                            "date_display": r.date_display,
                            "julian_day_ut": r.julian_day_ut,
                            "positions_status": r.positions_status,
                            "n_planets": len(r.planets),
                            "n_cusps": len(r.house_cusps),
                            "source": r.citation(),
                        }
                        for r in records
                    ],
                }
            )
            return 0
        filt = []
        if args.tradition:
            filt.append(f"tradition={args.tradition}")
        if args.category:
            filt.append(f"category={args.category}")
        hdr = f" ({', '.join(filt)})" if filt else ""
        print(f"Sidera Open Historical Horoscope Corpus — {len(records)} chart(s){hdr}:")
        print(f"  {'ID':28s}  {'Tradition':18s}  {'Category':16s}  {'Date':18s}  Status")
        for r in records:
            print(f"  {r.id:28s}  {r.tradition:18s}  {r.category:16s}  {r.date_display:18s}  {r.positions_status}")
        return 0

    if has_show:
        rec = _get_rec(args.show)
        ver = verify_record(rec)
        if args.json:
            _emit_json({"mode": "show", "record": rec.to_dict(), "verification": ver.to_dict()})
            return 0
        print(f"=== {rec.title} [{rec.id}] ===")
        print(f"Tradition : {rec.tradition} | Category: {rec.category} | Script: {rec.numeral_script} | Frame: {rec.zodiac_frame}")
        print(f"Date      : {rec.date_display} ({rec.calendar}, precision={rec.date_precision}, JD={rec.julian_day_ut})")
        print(f"Place     : {rec.place_name} (lat={rec.lat_deg}, lon={rec.lon_deg})")
        print(f"Source    : {rec.citation()}")
        if rec.asc or rec.mc:
            asc_s = f"{rec.asc.text} [{rec.asc.basis}]" if rec.asc else "—"
            mc_s = f"{rec.mc.text} [{rec.mc.basis}]" if rec.mc else "—"
            print(f"Angles    : ASC {asc_s} | MC {mc_s}")
        if rec.planets:
            print("Planets   :")
            for b in PLANET_KEYS:
                if b in rec.planets:
                    p = rec.planets[b]
                    print(f"  {b:14s}  {p.text:18s} ({format_lon(p.lon_deg):16s}) [{p.basis}]")
        if rec.house_cusps:
            cusp_s = ", ".join(f"H{k}={p.text}" for k, p in sorted(rec.house_cusps.items()))
            print(f"Cusps     : {cusp_s}")
        print(
            f"Audit     : schema={'OK' if ver.schema_ok else 'FAIL'} | astro={ver.astronomical_status} | "
            f"lat={ver.latitude_status} | houses={ver.house_status} | ephem={ver.ephemeris_status} | "
            f"paleography={'OK' if ver.paleography_ok else 'FAIL'} ({len(ver.paleography)} numerals)"
        )
        if ver.audit is not None:
            print(
                f"            RMS sky={ver.audit.rms_vs_sky_deg:.2f}° | Almagest={ver.audit.rms_vs_almagest_deg:.2f}° | "
                f"shifted={ver.audit.rms_after_median_shift_deg:.2f}° (median {ver.audit.median_shift_deg:+.2f}°, "
                f"frame {ver.audit.best_historical_frame})"
            )
        if ver.ephemeris_best_match is not None and ver.ephemeris_rms_deg is not None:
            print(
                f"            Best ephemeris match: {ver.ephemeris_best_match} "
                f"(RMS {ver.ephemeris_rms_deg:.3f}°, {ver.ephemeris_confidence})"
            )
        if ver.house_report is not None:
            bm = ver.house_report.best_match
            print(f"            Best house match: {bm.system.value} (RMS {bm.rms_error_deg:.3f}°, φ={bm.implied_latitude_deg:.2f}°)")
        print(f"Note      : {rec.philological_note}")
        return 0

    if has_verify:
        records = filter_corpus(tradition=args.tradition, category=args.category)
        schema_rep = validate_corpus_schema() if (args.tradition is None and args.category is None) else None
        ver_rep = verify_corpus_all(records)
        all_ok = ver_rep.all_schema_ok and ver_rep.all_paleography_ok and (schema_rep.ok if schema_rep else True)
        if args.json:
            payload: dict[str, Any] = {
                "mode": "verify_all",
                "tradition": args.tradition,
                "category": args.category,
                "all_ok": all_ok,
                **ver_rep.to_dict(),
            }
            if schema_rep is not None:
                payload["corpus_schema"] = schema_rep.to_dict()
            _emit_json(payload)
            return 0 if all_ok else 1
        s = ver_rep.summary()
        print(
            f"Open Corpus Verification — {s['n_records']} chart(s) | "
            f"schema {s['schema_ok']}/{s['n_records']} | "
            f"audited {s['astronomically_audited']} | "
            f"lat solved {s['latitude_solved']} | "
            f"houses ranked {s['house_systems_ranked']} | "
            f"ephem classified {s['ephemeris_classified']} | "
            f"paleography {s['paleography_ok']}/{s['n_records']} ({s['numerals_checked']} numerals)"
        )
        for r in ver_rep.results:
            tag = "OK  " if (r.schema_ok and r.paleography_ok) else "FAIL"
            extra = []
            if r.audit is not None:
                extra.append(f"RMS_sky={r.audit.rms_vs_sky_deg:.2f}° ({r.audit.best_historical_frame})")
            if r.ephemeris_best_match is not None and r.ephemeris_rms_deg is not None:
                extra.append(f"ephem={r.ephemeris_best_match} ({r.ephemeris_rms_deg:.2f}°)")
            if r.asc_mc_latitude_deg is not None:
                extra.append(f"φ={r.asc_mc_latitude_deg:.2f}°")
            if r.house_report is not None:
                bm = r.house_report.best_match
                extra.append(f"houses={bm.system.value} ({bm.rms_error_deg:.2f}°)")
            detail = " | ".join(extra) if extra else r.astronomical_status
            print(f"  [{tag}] {r.chart_id:28s}  {detail}")
        return 0 if all_ok else 1

    if has_latex:
        rec = _get_rec(args.export_latex)
        ver = verify_record(rec)
        parts: list[str] = []
        if ver.audit is not None:
            parts.append(
                export_latex_horoscope_table(
                    ver.audit,
                    caption=f"{rec.title} ({rec.date_display})",
                    label=f"tab:{rec.id}",
                )
            )
        if ver.house_report is not None:
            parts.append(
                export_latex_houses_table(
                    ver.house_report,
                    caption=f"{rec.title} — house-system identification",
                    label=f"tab:{rec.id}-houses",
                )
            )
        if not parts:
            raise ValueError(
                f"Corpus chart {rec.id!r} ({rec.positions_status}) has no attested planetary positions or house cusps for LaTeX table export."
            )
        tex = "\n".join(parts)
        if args.json:
            _emit_json(
                {
                    "mode": "export_latex",
                    "chart_id": rec.id,
                    "balanced": latex_is_balanced(tex),
                    "latex": tex,
                }
            )
            return 0
        print(tex, end="")
        return 0

    if has_dishas:
        target = args.export_dishas
        if target != "__all__":
            rec = _get_rec(target)
            entries: list[tuple[int, float]] = []
            body_labels: list[str] = []
            for idx, body in enumerate(PLANET_KEYS, 1):
                if body in rec.planets:
                    entries.append((idx, rec.planets[body].lon_deg))
                    body_labels.append(body)
            arg_name = "body_index"
            if not entries and rec.house_cusps:
                for h_num, pos in sorted(rec.house_cusps.items()):
                    entries.append((h_num, pos.lon_deg))
                    body_labels.append(f"cusp_{h_num}")
                arg_name = "house_cusp"
            if not entries:
                raise ValueError(f"Corpus chart {rec.id!r} has no stored longitudes for DISHAS table export.")
            out_json = export_dishas_table_json(
                title=f"{rec.title} ({rec.date_display})",
                arg_name=arg_name,
                entries=entries,
                entry_name="longitude_deg",
                arg_places=0,
                entry_places=2,
                metadata={
                    "chart_id": rec.id,
                    "tradition": rec.tradition,
                    "category": rec.category,
                    "julian_day_ut": rec.julian_day_ut,
                    "source": rec.citation(),
                    "bodies": body_labels,
                },
            )
            print(out_json)
            return 0

        records = filter_corpus(tradition=args.tradition, category=args.category)
        entries_all: list[tuple[int, float]] = []
        row_meta: list[dict[str, Any]] = []
        for idx, rec in enumerate(records, 1):
            point_name: str | None = None
            lon_val: float | None = None
            if "Sun" in rec.planets:
                point_name, lon_val = "Sun", rec.planets["Sun"].lon_deg
            elif rec.planets:
                first_b = next(b for b in PLANET_KEYS if b in rec.planets)
                point_name, lon_val = first_b, rec.planets[first_b].lon_deg
            elif rec.asc is not None:
                point_name, lon_val = "ASC", rec.asc.lon_deg
            elif rec.mc is not None:
                point_name, lon_val = "MC", rec.mc.lon_deg
            elif rec.house_cusps:
                h_first = min(rec.house_cusps)
                point_name, lon_val = f"cusp_{h_first}", rec.house_cusps[h_first].lon_deg
            if point_name is None or lon_val is None:
                continue
            entries_all.append((idx, lon_val))
            row_meta.append(
                {
                    "record_index": idx,
                    "chart_id": rec.id,
                    "title": rec.title,
                    "point": point_name,
                    "tradition": rec.tradition,
                    "julian_day_ut": rec.julian_day_ut,
                    "source": rec.citation(),
                }
            )
        out_json = export_dishas_table_json(
            title="Sidera Open Historical Horoscope Corpus (v1)",
            arg_name="record_index",
            entries=entries_all,
            entry_name="primary_longitude_deg",
            arg_places=0,
            entry_places=2,
            metadata={
                "corpus_size": len(records),
                "exported_rows": len(entries_all),
                "tradition": args.tradition,
                "category": args.category,
                "rows": row_meta,
            },
        )
        print(out_json)
        return 0

    records = filter_corpus(tradition=args.tradition, category=args.category)
    csv_text = export_corpus_csv(records)
    if args.json:
        _emit_json({"mode": "export_csv", "count": len(records), "csv": csv_text})
        return 0
    print(csv_text, end="")
    return 0


def _sanitize_json(obj: Any) -> Any:
    """Recursively convert Fraction, NamedTuple, or inf values for strict JSON output."""
    if isinstance(obj, Fraction):
        return float(obj)
    if isinstance(obj, float):
        if math.isinf(obj):
            return "infinite" if obj > 0 else "-infinite"
        return obj
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    return obj


def _cmd_sphaera(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Choose either --json or --latex, not both.")
    if args.obliquity is not None:
        _check_finite("obliquity", args.obliquity, 0.1, 45.0, True, True)
    if args.lat is not None:
        _check_finite("lat", args.lat, -90.0, 90.0, True, True)
    if args.daylight is not None:
        _check_finite("daylight", args.daylight, 0.0, 24.0, True, True)
    if args.gnomon is not None:
        _check_finite("gnomon", args.gnomon, 0.0, 90.0, False, True)
    _check_finite("gnomon-parts", args.gnomon_parts, 0.0, 1000.0, False, True)

    has_explicit = any([
        args.lat is not None,
        args.daylight is not None,
        args.climes,
        args.parallels,
        args.cities,
        args.city_offset is not None,
        args.stretch,
        args.gnomon is not None,
        args.meteoroscope is not None,
    ])
    show_climes = bool(args.climes or not has_explicit)

    eps_climes = args.obliquity if args.obliquity is not None else 23.56
    eps_ptol = args.obliquity if args.obliquity is not None else PTOLEMY_OBLIQUITY_DEG

    payload: dict[str, Any] = {"obliquity_climes_deg": eps_climes, "obliquity_ptolemy_deg": eps_ptol}
    text_blocks: list[str] = []
    latex_blocks: list[str] = []

    if args.lat is not None:
        max_h = max_daylight_hours(args.lat, eps_ptol)
        min_h = min_daylight_hours(args.lat, eps_ptol)
        cl = classify_clime(args.lat, eps_climes)
        sh = solstitial_equinoctial_shadows(args.lat, eps_ptol, gnomon_parts=60.0)
        payload["latitude_report"] = {
            "latitude_deg": args.lat,
            "max_daylight_hours": max_h,
            "min_daylight_hours": min_h,
            "clime_classification": asdict(cl),
            "solstitial_shadows_60p": asdict(sh),
        }
        s_sum = f"{sh.summer_solstice_shadow:.2f}p" if sh.summer_solstice_shadow is not None else "—"
        s_eq = f"{sh.equinox_shadow:.2f}p" if sh.equinox_shadow is not None else "—"
        s_win = f"{sh.winter_solstice_shadow:.2f}p" if sh.winter_solstice_shadow is not None else "—"
        text_blocks.append(
            f"Latitude Report (φ = {args.lat:+.4f}°, ε = {eps_ptol:.4f}°):\n"
            f"  Max / Min daylight : {max_h:.4f}h / {min_h:.4f}h\n"
            f"  Sacrobosco clime   : {cl.clime_name} (zone: {cl.zone})\n"
            f"  60p Noon Shadows   : Summer {s_sum} ({sh.summer_solstice_shadow_dir}) | "
            f"Equinox {s_eq} | Winter {s_win}"
        )
        latex_blocks.append(
            _latex_simple_table(
                "lr",
                "Quantity & Value",
                [
                    f"Latitude $\\varphi$ & ${args.lat:+.4f}^\\circ$",
                    f"Longest daylight $M$ & ${max_h:.4f}$ h",
                    f"Shortest daylight $m$ & ${min_h:.4f}$ h",
                    f"Sacrobosco clime & {latex_escape(cl.clime_name)} ({latex_escape(cl.zone)})",
                    f"Summer shadow ($60^p$) & {latex_escape(s_sum)}",
                    f"Equinox shadow ($60^p$) & {latex_escape(s_eq)}",
                    f"Winter shadow ($60^p$) & {latex_escape(s_win)}",
                ],
                caption=f"De Sphaera latitude summary for $\\varphi = {args.lat:+.2f}^\\circ$",
                label="tab:sphaera-latitude",
            )
        )

    if args.daylight is not None:
        lat_sol = latitude_from_max_daylight(args.daylight, eps_ptol)
        cl = classify_clime(lat_sol, eps_climes)
        payload["daylight_report"] = {
            "max_daylight_hours": args.daylight,
            "latitude_deg": lat_sol,
            "latitude_dms": format_dms(lat_sol),
            "clime_classification": asdict(cl),
        }
        text_blocks.append(
            f"Daylight-to-Latitude Inversion (M = {args.daylight:.4f}h, ε = {eps_ptol:.4f}°):\n"
            f"  Implied latitude : {lat_sol:.4f}° ({format_dms(lat_sol)} N)\n"
            f"  Sacrobosco clime : {cl.clime_name} (zone: {cl.zone})"
        )
        latex_blocks.append(
            _latex_simple_table(
                "lr",
                "Quantity & Value",
                [
                    f"Longest daylight $M$ & ${args.daylight:.4f}$ h",
                    f"Implied latitude $\\varphi$ & ${lat_sol:.4f}^\\circ$",
                    f"Sacrobosco clime & {latex_escape(cl.clime_name)}",
                ],
                caption=f"Latitude from longest daylight $M = {args.daylight:.2f}$ h",
                label="tab:sphaera-daylight",
            )
        )

    if show_climes:
        climes = compute_sacrobosco_climes(eps_climes)
        payload["climes"] = [asdict(c) for c in climes]
        lines = [
            f"Sacrobosco's Seven Climata (De sphaera Ch. 3, ε = {eps_climes:.4f}°):",
            f"  {'#':>2s}  {'Name':16s}  {'Mid M':>6s}  {'South φ':>8s}  {'Mid φ':>8s}  {'North φ':>8s}  {'Width':>7s}  {'Miles':>7s}",
        ]
        lrows: list[str] = []
        for c in climes:
            lines.append(
                f"  {c.roman:>2s}  {c.name:16s}  {c.mid_hours:5.1f}h  "
                f"{c.south_lat_deg:7.2f}°  {c.mid_lat_deg:7.2f}°  {c.north_lat_deg:7.2f}°  "
                f"{c.width_deg:6.2f}°  {c.width_alfraganus_miles:7.1f}"
            )
            lrows.append(
                f"{latex_escape(c.roman)} & {latex_escape(c.name)} & {c.mid_hours:.1f} & "
                f"{c.south_lat_deg:.2f} & {c.mid_lat_deg:.2f} & {c.north_lat_deg:.2f} & "
                f"{c.width_deg:.2f} & {c.width_alfraganus_miles:.1f}"
            )
        text_blocks.append("\n".join(lines))
        latex_blocks.append(
            _latex_simple_table(
                "clrrrrrr",
                "No. & Clime & $M$ (h) & $\\varphi_S$ ($^\\circ$) & $\\varphi_M$ ($^\\circ$) & "
                "$\\varphi_N$ ($^\\circ$) & $\\Delta\\varphi$ ($^\\circ$) & Miles",
                lrows,
                caption=f"Sacrobosco's seven climata ($\\varepsilon = {eps_climes:.2f}^\\circ$)",
                label="tab:sacrobosco-climes",
            )
        )

    if args.parallels:
        pars = ptolemy_almagest_parallels(eps_ptol)
        payload["parallels"] = [asdict(pr) for pr in pars]
        lines = [
            f"Ptolemy's Almagest II.6 Sequence of 39 Parallels (ε = {eps_ptol:.4f}°):",
            f"  {'#':>2s}  {'Daylight':>8s}  {'φ (deg)':>8s}  {'Zone':13s}  {'Sum 60p':>8s}  {'Eq 60p':>8s}  {'Win 60p':>8s}",
        ]
        lrows = []
        for pr in pars:
            ss = f"{pr.summer_solstice_shadow_60:.2f}" if pr.summer_solstice_shadow_60 is not None else "—"
            es = f"{pr.equinox_shadow_60:.2f}" if pr.equinox_shadow_60 is not None else "—"
            ws = f"{pr.winter_solstice_shadow_60:.2f}" if pr.winter_solstice_shadow_60 is not None else "—"
            lines.append(
                f"  {pr.index:2d}  {pr.daylight_hm:>8s}  {pr.latitude_deg:7.2f}°  "
                f"{pr.shadow_zone:13s}  {ss:>8s}  {es:>8s}  {ws:>8s}"
            )
            lrows.append(
                f"{pr.index} & {latex_escape(pr.daylight_hm)} & {pr.latitude_deg:.2f} & "
                f"{latex_escape(ss)} & {latex_escape(es)} & {latex_escape(ws)}"
            )
        text_blocks.append("\n".join(lines))
        latex_blocks.append(
            _latex_simple_table(
                "rccccc",
                "No. & Daylight & $\\varphi$ ($^\\circ$) & Summer ($60^p$) & Equinox ($60^p$) & Winter ($60^p$)",
                lrows,
                caption="Ptolemy's Almagest II.6 sequence of 39 parallels",
                label="tab:almagest-parallels",
            )
        )

    if args.cities:
        cities = list(NOTEWORTHY_CITIES)
        payload["cities"] = [asdict(ct) for ct in cities]
        lines = [
            f"Curated Historical Noteworthy Cities Gazetteer ({len(cities)} benchmark cities):",
            f"  {'City':18s}  {'Tradition':18s}  {'Hist λ':>7s}  {'Hist φ':>7s}  {'Mod λ':>7s}  {'Mod φ':>7s}  Prime Meridian",
        ]
        lrows = []
        for ct in cities:
            lines.append(
                f"  {ct.name:18s}  {ct.tradition:18s}  {ct.historical_lon_deg:6.2f}°  "
                f"{ct.historical_lat_deg:6.2f}°  {ct.modern_lon_deg:+6.2f}°  {ct.modern_lat_deg:+6.2f}°  "
                f"{ct.prime_meridian}"
            )
            lrows.append(
                f"{latex_escape(ct.name)} & {latex_escape(ct.tradition)} & {ct.historical_lon_deg:.2f} & "
                f"{ct.historical_lat_deg:.2f} & {ct.modern_lon_deg:+.2f} & {ct.modern_lat_deg:+.2f}"
            )
        text_blocks.append("\n".join(lines))
        latex_blocks.append(
            _latex_simple_table(
                "llrrrr",
                "City & Tradition & Hist. $\\lambda$ & Hist. $\\varphi$ & Mod. $\\lambda$ & Mod. $\\varphi$",
                lrows,
                caption=f"Curated historical cities gazetteer ({len(cities)} cities)",
                label="tab:noteworthy-cities",
            )
        )

    if args.city_offset is not None:
        city_a, city_b = args.city_offset
        off_hist = city_meridian_offset(city_a, city_b, mode="historical")
        off_mod = city_meridian_offset(city_a, city_b, mode="modern")
        payload["city_offset"] = {
            "historical": asdict(off_hist),
            "modern": asdict(off_mod),
        }
        text_blocks.append(
            f"Meridian Noon Offset ({off_hist.city_a} → {off_hist.city_b}):\n"
            f"  Historical : Δλ = {off_hist.delta_lon_deg:+.2f}° | Δt = {off_hist.time_offset_hms} "
            f"(same meridian: {off_hist.same_prime_meridian})\n"
            f"  Modern IERS: Δλ = {off_mod.delta_lon_deg:+.2f}° | Δt = {off_mod.time_offset_hms}"
        )
        latex_blocks.append(
            _latex_simple_table(
                "lrr",
                "Mode & $\\Delta\\lambda$ ($^\\circ$) & $\\Delta t$ (HMS)",
                [
                    f"Historical & ${off_hist.delta_lon_deg:+.2f}^\\circ$ & {latex_escape(off_hist.time_offset_hms)}",
                    f"Modern IERS & ${off_mod.delta_lon_deg:+.2f}^\\circ$ & {latex_escape(off_mod.time_offset_hms)}",
                ],
                caption=f"Meridian offset from {off_hist.city_a} to {off_hist.city_b}",
                label="tab:city-offset",
            )
        )

    if args.stretch:
        rep = analyze_ptolemaic_longitude_stretch(anchor=args.anchor, include_india=args.include_india)
        payload["longitude_stretch"] = asdict(rep)
        lines = [
            f"Ptolemaic Mediterranean Longitude-Stretch Regression (anchor={rep.anchor}, n={rep.n_cities}):",
            f"  OLS slope = {rep.slope:.4f}× (intercept {rep.intercept_deg:+.2f}°) | "
            f"Origin-anchored slope = {rep.anchored_slope:.4f}× | R² = {rep.r_squared:.5f} | RMS = {rep.rms_residual_deg:.2f}°",
            f"  {'City':18s}  {'Mod Δλ':>8s}  {'Ptol Δλ':>8s}  {'Pred Δλ':>8s}  {'Resid':>7s}  {'Ratio':>6s}",
        ]
        lrows = []
        for r in rep.residuals:
            rat = f"{r.local_stretch_ratio:.2f}×" if r.local_stretch_ratio is not None else "—"
            lines.append(
                f"  {r.city:18s}  {r.modern_delta_lon_deg:+7.2f}°  {r.ptolemaic_delta_lon_deg:+7.2f}°  "
                f"{r.predicted_ptolemaic_delta_deg:+7.2f}°  {r.residual_deg:+6.2f}°  {rat:>6s}"
            )
            lrows.append(
                f"{latex_escape(r.city)} & ${r.modern_delta_lon_deg:+.2f}$ & ${r.ptolemaic_delta_lon_deg:+.2f}$ & "
                f"${r.predicted_ptolemaic_delta_deg:+.2f}$ & ${r.residual_deg:+.2f}$"
            )
        text_blocks.append("\n".join(lines))
        latex_blocks.append(
            _latex_simple_table(
                "lrrrr",
                "City & Mod. $\\Delta\\lambda$ & Ptol. $\\Delta\\lambda$ & Pred. $\\Delta\\lambda$ & Residual ($^\\circ$)",
                lrows,
                caption=f"Ptolemaic Mediterranean longitude-stretch regression (anchor {rep.anchor})",
                label="tab:ptolemaic-stretch",
                notes=[
                    f"OLS slope ${rep.slope:.4f}\\times$, origin-anchored ${rep.anchored_slope:.4f}\\times$, "
                    f"$R^2 = {rep.r_squared:.5f}$, RMS ${rep.rms_residual_deg:.2f}^\\circ$ ($n={rep.n_cities}$)."
                ],
            )
        )

    if args.gnomon is not None:
        g_main = gnomon_shadows(args.gnomon, gnomon_parts=args.gnomon_parts)
        g_12 = gnomon_shadows(args.gnomon, gnomon_parts=12.0)
        g_60 = gnomon_shadows(args.gnomon, gnomon_parts=60.0)
        payload["gnomon"] = {
            "altitude_deg": args.gnomon,
            "gnomon_parts": args.gnomon_parts,
            "umbra_recta": g_main.umbra_recta,
            "umbra_versa": g_main.umbra_versa,
            "product_check": g_main.umbra_recta * g_main.umbra_versa,
            "astrolabe_12p": {"umbra_recta": g_12.umbra_recta, "umbra_versa": g_12.umbra_versa},
            "ptolemy_60p": {"umbra_recta": g_60.umbra_recta, "umbra_versa": g_60.umbra_versa},
        }
        text_blocks.append(
            f"Gnomon Shadow Square (altitude = {args.gnomon:.2f}°, gnomon = {args.gnomon_parts:g}p):\n"
            f"  Umbra recta (horizontal) : {g_main.umbra_recta:.4f}p\n"
            f"  Umbra versa (vertical)   : {g_main.umbra_versa:.4f}p\n"
            f"  Identity check (r·v=g²)  : {g_main.umbra_recta * g_main.umbra_versa:.4f} == {args.gnomon_parts**2:.4f}\n"
            f"  Reference 12p astrolabe  : recta {g_12.umbra_recta:.3f}p | versa {g_12.umbra_versa:.3f}p\n"
            f"  Reference 60p Almagest   : recta {g_60.umbra_recta:.3f}p | versa {g_60.umbra_versa:.3f}p"
        )
        latex_blocks.append(
            _latex_simple_table(
                "lrr",
                "Scale & Umbra recta & Umbra versa",
                [
                    f"${args.gnomon_parts:g}^p$ (requested) & {g_main.umbra_recta:.4f} & {g_main.umbra_versa:.4f}",
                    f"$12^p$ astrolabe & {g_12.umbra_recta:.4f} & {g_12.umbra_versa:.4f}",
                    f"$60^p$ Almagest & {g_60.umbra_recta:.4f} & {g_60.umbra_versa:.4f}",
                ],
                caption=f"Gnomon shadows at altitude ${args.gnomon:.2f}^\\circ$",
                label="tab:sphaera-gnomon",
            )
        )

    if args.meteoroscope is not None:
        obs_lat = args.lat if args.lat is not None else 31.0
        sol = meteoroscope_ring_settings(
            args.meteoroscope,
            args.ecl_lat,
            observer_lat_deg=obs_lat,
            lst_deg=args.lst,
            obliquity_deg=eps_ptol,
            graduation_step_arcmin=args.grad_arcmin,
        )
        payload["meteoroscope"] = asdict(sol)
        text_blocks.append(
            f"Ptolemy's 9-Ring Meteoroscope (λ={sol.lon_deg:.2f}°, β={sol.lat_ecl_deg:+.2f}°, φ={sol.observer_lat_deg:.2f}°):\n"
            f"  Equatorial (RA, Dec) : {sol.ra_deg:.4f}°, {sol.dec_deg:+.4f}°\n"
            f"  Horizontal (Alt, Az) : {sol.altitude_deg:+.4f}°, {sol.azimuth_deg:.4f}°\n"
            f"  Graduation budget    : step {sol.graduation_step_arcmin:.1f}′ → multi-ring RMS {sol.multi_ring_budget_arcmin:.2f}′ "
            f"(round-trip Δλ={sol.inverse_lon_error_deg:.2e}°)"
        )
        latex_blocks.append(
            _latex_simple_table(
                "lr",
                "Ring / Coordinate & Value",
                [
                    f"Ecliptic $(\\lambda, \\beta)$ & $({sol.lon_deg:.2f}^\\circ, {sol.lat_ecl_deg:+.2f}^\\circ)$",
                    f"Equatorial $(\\alpha, \\delta)$ & $({sol.ra_deg:.4f}^\\circ, {sol.dec_deg:+.4f}^\\circ)$",
                    f"Horizontal $(h, A)$ & $({sol.altitude_deg:+.4f}^\\circ, {sol.azimuth_deg:.4f}^\\circ)$",
                    f"Multi-ring budget ({sol.graduation_step_arcmin:.0f}$'$) & {sol.multi_ring_budget_arcmin:.2f}$'$",
                ],
                caption="Ptolemy's 9-ring Meteoroscope solution",
                label="tab:meteoroscope",
            )
        )

    if args.json:
        _emit_json(_sanitize_json(payload))
        return 0
    if args.latex:
        print("\n".join(latex_blocks), end="")
        return 0
    print("\n\n".join(text_blocks))
    return 0


def _parse_lon_or_number(raw: str) -> float:
    s = raw.strip()
    try:
        return float(s)
    except ValueError:
        pass
    if ";" in s:
        return float(parse_sexagesimal_rational(s))
    return parse_lon(s)


def _cmd_babylonian(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Choose either --json or --latex, not both.")
    if args.steps < 1 or args.steps > 500:
        raise ValueError(f"--steps must be in 1..500, got {args.steps}")

    has_explicit = any([
        args.rising_times is not None,
        args.dodekatemoria is not None,
        args.zigzag is not None,
        args.system_a_sun,
        args.system_a is not None,
        args.regular is not None,
        args.normal_stars,
    ])
    rt_scheme = args.rising_times if args.rising_times is not None else ("babylon_system_a" if not has_explicit else None)

    payload: dict[str, Any] = {}
    text_blocks: list[str] = []
    latex_blocks: list[str] = []

    if rt_scheme is not None:
        scheme_keys = list(BABYLONIAN_RISING_SCHEMES) if rt_scheme == "all" else [rt_scheme]
        rt_out: list[dict[str, Any]] = []
        for sk in scheme_keys:
            sc = babylonian_rising_times(sk)
            comp = compare_anaphora_to_spherical(sk)
            entry = {
                "scheme": sc.to_dict(),
                "spherical_comparison": comp.to_dict(),
            }
            if args.sun_lon is not None and args.hours_since_sunrise is not None:
                sun_deg = _parse_lon_or_number(args.sun_lon)
                asc_res = ascendant_from_anaphora(sun_deg, args.hours_since_sunrise, scheme=sk)
                entry["ascendant"] = asc_res.to_dict()
            rt_out.append(entry)

            total_us = sum(sc.sign_times_us)
            lines = [
                f"Babylonian / Greco-Egyptian Rising Times ({sc.name}, ratio {sc.ratio_label}, sum = {float(total_us):.0f} UŠ):",
                f"  RMS vs spherical (φ={comp.lat_deg:.2f}°): {comp.rms_residual_us:.2f} UŠ | Max |Δ| = {comp.max_abs_residual_us:.2f} UŠ",
                f"  {'Sign':12s}  {'Anaphora (UŠ)':>14s}  {'Sexag.':>10s}  {'Spherical':>10s}  {'Δ (UŠ)':>8s}",
            ]
            lrows: list[str] = []
            for row, val_us in zip(comp.signs, sc.sign_times_us):
                sx = format_sexagesimal_rational(val_us, min_places=1)
                lines.append(
                    f"  {row.sign:12s}  {float(row.anaphora_us):14.4f}  {sx:>10s}  "
                    f"{row.spherical_us:10.4f}  {row.residual_us:+8.2f}"
                )
                lrows.append(
                    f"{latex_escape(row.sign)} & {latex_escape(sx)} & {float(row.anaphora_us):.2f} & "
                    f"{row.spherical_us:.2f} & ${row.residual_us:+.2f}$"
                )
            if "ascendant" in entry:
                a = entry["ascendant"]
                lines.append(
                    f"  Ascendant ({args.hours_since_sunrise}h after sunrise, Sun {format_lon(_parse_lon_or_number(args.sun_lon))}): "
                    f"Anaphora {a['asc_formatted']} vs Spherical {a['spherical_asc_formatted']} (Δ={a['residual_deg']:+.2f}°)"
                )
            text_blocks.append("\n".join(lines))
            latex_blocks.append(
                _latex_simple_table(
                    "lcrrr",
                    "Sign & Sexag. (U\\v{S}) & Anaphora & Spherical & $\\Delta$ (U\\v{S})",
                    lrows,
                    caption=f"Rising times for {sc.name} (sum $360$ U\\v{{S}})",
                    label=f"tab:anaphora-{sk}",
                )
            )
        payload["rising_times"] = rt_out

    if args.dodekatemoria is not None:
        base_deg = _parse_lon_or_number(args.dodekatemoria)
        d12 = dodekatemoria_12(base_deg)
        d13 = dodekatemoria_13(base_deg)
        d_info: dict[str, Any] = {
            "base_lon_deg": base_deg,
            "base_formatted": format_lon(base_deg),
            "dodekatemoria_12_deg": float(d12),
            "dodekatemoria_12_sexag": format_sexagesimal_rational(d12),
            "dodekatemoria_12_formatted": format_lon(float(d12)),
            "dodekatemoria_13_deg": float(d13),
            "dodekatemoria_13_sexag": format_sexagesimal_rational(d13),
            "dodekatemoria_13_formatted": format_lon(float(d13)),
        }
        lines = [
            f"Dodekatemoria (Micro-Zodiac) for {format_lon(base_deg)} ({base_deg:.4f}°):",
            f"  ×12 (Hellenistic / Paul) : {format_lon(float(d12)):18s} ({float(d12):.4f}°)",
            f"  ×13 (Babylonian / Kal.)  : {format_lon(float(d13)):18s} ({float(d13):.4f}°)",
            f"  Separation (×13 − ×12)   : {base_deg % 30.0:.4f}°",
        ]
        if args.target is not None:
            tgt_deg = _parse_lon_or_number(args.target)
            ident = identify_dodekatemoria_scheme(base_deg, tgt_deg)
            d_info["identification"] = ident.to_dict()
            lines.append(
                f"  Discriminator vs {format_lon(tgt_deg)}: verdict={ident.verdict} "
                f"(Δ12={ident.residual_12_deg:+.2f}°, Δ13={ident.residual_13_deg:+.2f}°, ambiguous={ident.ambiguous_zone})"
            )
        payload["dodekatemoria"] = d_info
        text_blocks.append("\n".join(lines))
        latex_blocks.append(
            _latex_simple_table(
                "lrr",
                "Scheme & Longitude & Decimal ($^\\circ$)",
                [
                    f"Base position & {latex_lon(base_deg)} & {base_deg:.4f}",
                    f"$\\times 12$ (Hellenistic) & {latex_lon(float(d12))} & {float(d12):.4f}",
                    f"$\\times 13$ (Babylonian) & {latex_lon(float(d13))} & {float(d13):.4f}",
                ],
                caption="Comparison of $\\times 12$ and $\\times 13$ dodekatemoria",
                label="tab:dodekatemoria",
            )
        )

    if args.zigzag is not None:
        if args.zigzag == "custom":
            if not (args.z_min and args.z_max and args.z_step):
                raise ValueError("Custom --zigzag requires --z-min, --z-max, and --z-step.")
            spec = ZigzagSpec(
                m=parse_sexagesimal_rational(args.z_min),
                M=parse_sexagesimal_rational(args.z_max),
                d=parse_sexagesimal_rational(args.z_step),
                key="custom",
                name="Custom System B Zigzag",
            )
        else:
            if args.zigzag not in ZIGZAG_SPECS:
                raise ValueError(
                    f"Unknown zigzag spec {args.zigzag!r}; choose from {', '.join(ZIGZAG_SPECS)} or 'custom'."
                )
            spec = ZIGZAG_SPECS[args.zigzag]
        v0 = parse_sexagesimal_rational(args.v0) if args.v0 is not None else spec.m
        series = system_b_zigzag_series(v0, args.direction, spec, args.steps)
        rows_out = [
            {
                "step": idx,
                "value_sexag": format_sexagesimal_rational(val),
                "value_decimal": float(val),
                "direction": d_i,
            }
            for idx, (val, d_i) in enumerate(series)
        ]
        payload["zigzag"] = {
            "spec": spec.to_dict(),
            "steps": args.steps,
            "series": rows_out,
        }
        lines = [
            f"Babylonian System B Zigzag ({spec.name}):",
            f"  m = {format_sexagesimal_rational(spec.m)} | M = {format_sexagesimal_rational(spec.M)} | "
            f"d = {format_sexagesimal_rational(spec.d)} | P = {spec.period} ({format_sexagesimal_rational(spec.period)})",
            f"  {'Step':>4s}  {'Sexagesimal':>16s}  {'Decimal':>12s}  {'Dir':>4s}",
        ]
        lrows = []
        for r in rows_out:
            dsym = "+1" if r["direction"] > 0 else "-1"
            lines.append(f"  {r['step']:4d}  {r['value_sexag']:>16s}  {r['value_decimal']:12.6f}  {dsym:>4s}")
            lrows.append(f"{r['step']} & {latex_escape(r['value_sexag'])} & {r['value_decimal']:.6f} & ${dsym}$")
        text_blocks.append("\n".join(lines))
        latex_blocks.append(
            _latex_simple_table(
                "rrcr",
                "Step & Sexagesimal & Decimal & Dir.",
                lrows,
                caption=f"Babylonian System B zigzag ({spec.name})",
                label=f"tab:zigzag-{spec.key}",
            )
        )

    sys_a_key = args.system_a if args.system_a is not None else ("solar_column_b" if args.system_a_sun else None)
    if sys_a_key is not None:
        if sys_a_key not in SYSTEM_A_MODELS:
            raise ValueError(
                f"Unknown System A model {sys_a_key!r}; choose from {', '.join(SYSTEM_A_MODELS)}."
            )
        model = SYSTEM_A_MODELS[sys_a_key]
        period_frac = system_a_period(model.zones)
        lon0 = parse_sexagesimal_rational(args.lon0) if args.lon0 is not None else Fraction(0)
        series_a = system_a_series(lon0, model.zones, args.steps)
        rows_a = [
            {
                "step": idx,
                "lon_sexag": format_sexagesimal_rational(val),
                "lon_decimal": float(val),
                "formatted": format_lon(float(val)),
            }
            for idx, val in enumerate(series_a)
        ]
        payload["system_a"] = {
            "model": model.to_dict(),
            "period_fraction": f"{period_frac.numerator}/{period_frac.denominator}",
            "period_sexag": format_sexagesimal_rational(period_frac),
            "steps": args.steps,
            "series": rows_a,
        }
        lines = [
            f"Babylonian System A Step Function ({model.name}):",
            f"  Exact rational period P = {period_frac.numerator}/{period_frac.denominator} "
            f"= {format_sexagesimal_rational(period_frac)} (0 drift)",
            f"  {'Step':>4s}  {'Sexagesimal':>16s}  {'Zodiacal Longitude':18s}",
        ]
        lrows = []
        for r in rows_a:
            lines.append(f"  {r['step']:4d}  {r['lon_sexag']:>16s}  {r['formatted']:18s}")
            lrows.append(f"{r['step']} & {latex_escape(r['lon_sexag'])} & {latex_lon(r['lon_decimal'])}")
        text_blocks.append("\n".join(lines))
        latex_blocks.append(
            _latex_simple_table(
                "rcl",
                "Step & Sexagesimal & Longitude",
                lrows,
                caption=f"Babylonian System A series ({model.name})",
                label=f"tab:system-a-{sys_a_key}",
            )
        )

    if args.regular is not None:
        n = args.regular
        if n <= 0:
            raise ValueError(f"--regular requires a positive integer, got {n}")
        is_reg = is_regular_sexagesimal(n)
        rec_info: dict[str, Any] = {"n": n, "is_regular": is_reg}
        if is_reg:
            rf, rs = reciprocal_sexagesimal(n)
            rec_info["reciprocal_fraction"] = f"{rf.numerator}/{rf.denominator}"
            rec_info["reciprocal_sexag"] = rs
            text_blocks.append(f"Sexagesimal Regularity: {n} is REGULAR -> 1/{n} = {rs} (exact)")
        else:
            text_blocks.append(f"Sexagesimal Regularity: {n} is IRREGULAR (contains prime factor outside {{2, 3, 5}})")
        payload["regular"] = rec_info

    if args.normal_stars:
        stars_out = [asdict(st) for st in BABYLONIAN_NORMAL_STARS]
        payload["normal_stars"] = stars_out
        lines = [
            f"Babylonian Normal Stars ({len(stars_out)} canonical Sachs–Hunger reference stars):",
            f"  {'#':>2s}  {'Akkadian':20s}  {'Bayer':10s}  {'λ (-300)':>9s}  {'β (-300)':>8s}  Modern Name",
        ]
        for st in BABYLONIAN_NORMAL_STARS:
            lines.append(
                f"  {st.number:2d}  {st.akkadian_name:20s}  {st.bayer_id:10s}  "
                f"{st.lon_m300_deg:8.2f}°  {st.lat_m300_deg:+7.2f}°  {st.modern_name}"
            )
        text_blocks.append("\n".join(lines))

    if args.json:
        _emit_json(_sanitize_json(payload))
        return 0
    if args.latex:
        if not latex_blocks:
            raise ValueError("Selected babylonian option does not emit a LaTeX table; use --rising-times, --dodekatemoria, --zigzag, or --system-a.")
        print("\n".join(latex_blocks), end="")
        return 0
    print("\n\n".join(text_blocks))
    return 0


# Curated manuscript table presets for `sidera table-audit`
_TABLE_AUDIT_PRESETS: dict[str, dict[str, Any]] = {
    "almagest_declination": {
        "title": "Almagest I.14 Declination Fragment (2 scribal corruptions at 30° and 66°)",
        "mode": "declination",
        "arg_label": "$\\lambda$ ($^\\circ$)",
        "model_label": "LNEC $\\delta(\\lambda)$",
        "rows": [
            (6, "2;25"),
            (12, "4;49"),
            (18, "7;11"),
            (24, "9;28"),
            (30, "12;10"),   # scribal slip (+30′ vs 11;40)
            (36, "13;45"),
            (42, "15;42"),
            (48, "17;29"),
            (54, "19;06"),
            (60, "20;30"),
            (66, "22;01"),   # scribal slip (+20′ vs 21;41)
            (72, "22;37"),
            (78, "23;18"),
            (84, "23;43"),
            (90, "23;51"),
        ],
    },
    "babylonian_zigzag": {
        "title": "Babylonian System B Lunar Velocity Col. F Fragment (1 scribal slip at row 5)",
        "mode": "zigzag",
        "arg_label": "Row",
        "model_label": "System B Fit",
        "rows": [
            (1, "11;05,05"),
            (2, "11;41,05"),
            (3, "12;17,05"),
            (4, "12;53,05"),
            (5, "13;59,05"),  # scribal slip (+0;30 vs 13;29,05)
            (6, "14;05,05"),
            (7, "14;41,05"),
            (8, "15;15,05"),
            (9, "14;39,05"),
            (10, "14;03,05"),
            (11, "13;27,05"),
            (12, "12;51,05"),
        ],
    },
}


def _parse_table_value(raw: Any) -> tuple[float, Fraction | None]:
    if isinstance(raw, (int, float)):
        v = float(raw)
        _check_finite("table value", v)
        return v, Fraction(str(raw))
    if isinstance(raw, Fraction):
        return float(raw), raw
    s = str(raw).strip()
    if not s:
        raise ValueError("Empty table value.")
    if ";" in s or "," in s:
        fr = parse_sexagesimal_rational(s)
        return float(fr), fr
    try:
        v = float(s)
        _check_finite("table value", v)
        return v, Fraction(s)
    except ValueError:
        pass
    try:
        g = greek_decode(s)
        return float(g), Fraction(g)
    except ValueError:
        pass
    raise ValueError(f"Could not parse manuscript table value {raw!r} as decimal, sexagesimal, or Greek numeral.")


def _load_table_audit_entries(args: argparse.Namespace) -> tuple[list[tuple[float, float, Fraction | None]], str, str, str]:
    """Return (entries[(arg, val_float, val_frac)], title, default_mode, arg_label)."""
    sources = sum([
        args.file is not None,
        bool(args.row),
        args.entries is not None,
        args.preset is not None,
    ])
    if sources > 1:
        raise ValueError("Provide only one input source: --file, --row, --entries, or --preset.")

    if sources == 0 or args.preset is not None:
        pkey = args.preset or "almagest_declination"
        pr = _TABLE_AUDIT_PRESETS[pkey]
        out: list[tuple[float, float, Fraction | None]] = []
        for a, v_raw in pr["rows"]:
            vf, vfr = _parse_table_value(v_raw)
            out.append((float(a), vf, vfr))
        return out, pr["title"], pr["mode"], pr["arg_label"]

    if args.file is not None:
        fpath = pathlib.Path(args.file)
        if not fpath.is_file():
            raise ValueError(f"Table file not found: {args.file}")
        raw_text = fpath.read_text(encoding="utf-8")
        if fpath.suffix.lower() == ".json":
            parsed_json = json.loads(raw_text)
            if isinstance(parsed_json, dict) and "format" in parsed_json and (
                "values" in parsed_json or "entries" in parsed_json
            ):
                dishas = import_dishas_table_json(raw_text)
                raw_vals = parsed_json.get("values")
                out = []
                for idx_e, (a, v) in enumerate(dishas["entries"]):
                    vfr: Fraction | None = None
                    if isinstance(raw_vals, list) and idx_e < len(raw_vals) and isinstance(raw_vals[idx_e], dict):
                        s_sex = raw_vals[idx_e].get("entry_sexagesimal")
                        if isinstance(s_sex, str) and (";" in s_sex or "," in s_sex):
                            vfr = parse_sexagesimal_rational(s_sex)
                    out.append((float(a), float(v), vfr if vfr is not None else Fraction(v).limit_denominator(216000)))
                return out, dishas.get("title", fpath.name), "auto", dishas.get("arg_name", "Arg.")
            if isinstance(parsed_json, dict) and "rows" in parsed_json:
                items = parsed_json["rows"]
                title = str(parsed_json.get("title", fpath.name))
            elif isinstance(parsed_json, list):
                items = parsed_json
                title = fpath.name
            else:
                raise ValueError("JSON table file must be a DISHAS table, a list of rows, or {'rows': [...]}.")
            out = []
            for idx, item in enumerate(items, 1):
                if isinstance(item, dict):
                    a_raw = item.get("arg", item.get("argument", item.get("x", idx)))
                    v_raw = item.get("value", item.get("manuscript", item.get("entry")))
                    if v_raw is None:
                        raise ValueError(f"JSON row #{idx} missing 'value'/'manuscript' key.")
                    af, _ = _parse_table_value(a_raw)
                    vf, vfr = _parse_table_value(v_raw)
                    out.append((af, vf, vfr))
                elif isinstance(item, (list, tuple)) and len(item) >= 2:
                    af, _ = _parse_table_value(item[0])
                    vf, vfr = _parse_table_value(item[1])
                    out.append((af, vf, vfr))
                else:
                    vf, vfr = _parse_table_value(item)
                    out.append((float(idx), vf, vfr))
            return out, title, "auto", "Arg."

        # CSV / delimited text
        try:
            csv_pairs = import_table_csv(raw_text)
            if csv_pairs:
                out = [(float(a), float(v), Fraction(str(v))) for a, v in csv_pairs]
                return out, fpath.name, "auto", "Arg."
        except Exception:
            pass
        out = []
        reader = csv.reader(raw_text.splitlines())
        idx = 0
        for row in reader:
            cells = [c.strip() for c in row if c.strip()]
            if not cells or cells[0].startswith("#"):
                continue
            try:
                if len(cells) >= 2:
                    af, _ = _parse_table_value(cells[0])
                    vf, vfr = _parse_table_value(cells[1])
                else:
                    idx += 1
                    af = float(idx)
                    vf, vfr = _parse_table_value(cells[0])
                out.append((af, vf, vfr))
            except ValueError:
                if not out:
                    continue  # skip header row
                raise
        return out, fpath.name, "auto", "Arg."

    raw_items: list[str] = []
    if args.row:
        raw_items.extend(args.row)
    elif args.entries is not None:
        raw_items.extend([tok.strip() for tok in args.entries.split("|") if tok.strip()])
        if len(raw_items) == 1 and " " in raw_items[0] and "=" in raw_items[0]:
            raw_items = [tok.strip() for tok in raw_items[0].split() if tok.strip()]

    out = []
    for idx, item in enumerate(raw_items, 1):
        if "=" in item:
            k, v = _split_kv(item, "ARG=VALUE")
            af, _ = _parse_table_value(k)
            vf, vfr = _parse_table_value(v)
        else:
            af = float(idx)
            vf, vfr = _parse_table_value(item)
        out.append((af, vf, vfr))
    return out, "Inline Manuscript Table", "auto", "Arg."


def _infer_table_mode(entries: list[tuple[float, float, Fraction | None]]) -> str:
    args_v = [a for a, _, _ in entries]
    vals_v = [v for _, v, _ in entries]
    diffs = [vals_v[i] - vals_v[i - 1] for i in range(1, len(vals_v))]
    has_pos = any(d > 1e-9 for d in diffs)
    has_neg = any(d < -1e-9 for d in diffs)
    if has_pos and has_neg and len(entries) >= 5:
        return "zigzag"
    if all(0.0 <= a <= 90.0 for a in args_v) and all(0.0 <= v <= 26.0 for v in vals_v) and max(args_v) >= 20.0:
        return "declination"
    return "differences"


def _cmd_table_audit(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Choose either --json or --latex, not both.")
    _check_finite("outlier-arcmin", args.outlier_arcmin, 0.0, 600.0, False, True)
    thresh_deg = args.outlier_arcmin / 60.0

    entries, title, default_mode, arg_label = _load_table_audit_entries(args)
    if len(entries) < 3:
        raise ValueError(f"table-audit requires at least 3 rows, got {len(entries)}.")

    mode = args.mode
    if mode == "auto":
        mode = default_mode if default_mode != "auto" else _infer_table_mode(entries)

    # First and second finite differences on manuscript values
    vals = [v for _, v, _ in entries]
    d1: list[float | None] = [None] + [vals[i] - vals[i - 1] for i in range(1, len(vals))]
    d2: list[float | None] = [None, None] + [
        (d1[i] - d1[i - 1]) if (d1[i] is not None and d1[i - 1] is not None) else None
        for i in range(2, len(vals))
    ]

    fit_summary: dict[str, Any] = {"mode": mode}
    audit_rows: list[dict[str, Any]] = []
    model_label = "Model"
    apparatus_notes: list[str] = []

    if mode == "declination":
        pairs = [(a, v) for a, v, _ in entries]
        rep = fit_obliquity_from_declinations(pairs)
        eps_fit = rep.lnec_obliquity_deg
        nearest_str = (
            f"{rep.nearest_zij_models[0][0]} ({rep.nearest_zij_models[0][1]}, Δ={rep.nearest_zij_models[0][2]:.2f}′)"
            if rep.nearest_zij_models
            else "—"
        )
        model_label = f"LNEC $\\varepsilon={format_sexagesimal(eps_fit, 2)}$"
        fit_summary.update(
            {
                "fitted_obliquity_deg": eps_fit,
                "lsq_obliquity_deg": rep.lsq_obliquity_deg,
                "fitted_obliquity_sexag": format_sexagesimal(eps_fit, 2),
                "lnec_exact_count": rep.lnec_exact_count,
                "lnec_error_count": rep.lnec_error_count,
                "nearest_historical_obliquity": nearest_str,
                "rms_arcmin": rep.rms_arcmin,
            }
        )
        apparatus_notes.append(
            f"LNEC fitted obliquity $\\varepsilon = {eps_fit:.4f}^\\circ$ "
            f"({format_sexagesimal(eps_fit, 2)}; {rep.lnec_exact_count}/{rep.n_entries} exact; "
            f"nearest: {latex_escape(nearest_str)})."
        )
        for i, (a, v, _) in enumerate(entries):
            pred = zij_declination(a, eps_fit)
            res = v - pred
            is_out = abs(res) > thresh_deg
            note = f"Residual {res * 60.0:+.1f}' exceeds {args.outlier_arcmin:.1f}' threshold" if is_out else ""
            audit_rows.append(
                {
                    "argument": a,
                    "manuscript": v,
                    "model": pred,
                    "residual": res,
                    "delta1": d1[i],
                    "delta2": d2[i],
                    "is_outlier": is_out,
                    "note": note,
                }
            )

    elif mode == "zigzag":
        seq = [fr if fr is not None else v for _, v, fr in entries]
        zrep = fit_system_b_zigzag(seq)
        model_label = "System B Fit"
        fit_summary.update(
            {
                "m_sexag": format_sexagesimal_rational(zrep.m),
                "M_sexag": format_sexagesimal_rational(zrep.M),
                "d_sexag": format_sexagesimal_rational(zrep.d),
                "period_fraction": f"{zrep.period.numerator}/{zrep.period.denominator}",
                "period_sexag": format_sexagesimal_rational(zrep.period),
                "nearest_canonical_spec": zrep.nearest_canonical_spec,
                "scribal_error_indices": list(zrep.scribal_error_indices),
                "rms_residual": float(zrep.rms_residual),
            }
        )
        apparatus_notes.append(
            f"Babylonian System B fit: $m={format_sexagesimal_rational(zrep.m)}$, "
            f"$M={format_sexagesimal_rational(zrep.M)}$, $d={format_sexagesimal_rational(zrep.d)}$, "
            f"$P={zrep.period.numerator}/{zrep.period.denominator}$."
        )
        for i, ((a, v, _), zrow) in enumerate(zip(entries, zrep.rows)):
            pred = float(zrow.predicted)
            res = float(zrow.residual)
            is_out = (zrow.index in zrep.scribal_error_indices) or (abs(res) > thresh_deg)
            note = f"Zigzag scribal deviation ({res * 60.0:+.1f}')" if is_out else ""
            audit_rows.append(
                {
                    "argument": a,
                    "manuscript": v,
                    "model": pred,
                    "residual": res,
                    "delta1": d1[i],
                    "delta2": d2[i],
                    "is_outlier": is_out,
                    "note": note,
                }
            )

    else:
        abs_d2 = sorted(abs(x) for x in d2 if x is not None)
        med_d2 = abs_d2[len(abs_d2) // 2] if abs_d2 else 0.0
        spike_lim = max(thresh_deg, 3.0 * med_d2)
        fit_summary["median_abs_delta2_deg"] = med_d2
        fit_summary["spike_threshold_deg"] = spike_lim
        for i, (a, v, _) in enumerate(entries):
            is_out = d2[i] is not None and abs(d2[i]) > spike_lim
            note = f"Second-difference spike |Δ²|={abs(d2[i]) * 60.0:.1f}'" if is_out and d2[i] is not None else ""
            audit_rows.append(
                {
                    "argument": a,
                    "manuscript": v,
                    "model": None,
                    "residual": None,
                    "delta1": d1[i],
                    "delta2": d2[i],
                    "is_outlier": is_out,
                    "note": note,
                }
            )

    outliers = [r for r in audit_rows if r["is_outlier"]]
    fit_summary["n_rows"] = len(audit_rows)
    fit_summary["outlier_count"] = len(outliers)
    fit_summary["outlier_args"] = [r["argument"] for r in outliers]

    if args.latex:
        tex = export_latex_critical_table(
            audit_rows,
            caption=args.caption or title,
            label=args.label or "tab:table-audit",
            model_label=model_label,
            arg_label=arg_label,
            arg_places=0,
            entry_places=2,
            outlier_threshold_deg=thresh_deg,
            notes=apparatus_notes or None,
        )
        print(tex, end="")
        return 0

    if args.json:
        _emit_json(
            _sanitize_json(
                {
                    "title": title,
                    "summary": fit_summary,
                    "rows": audit_rows,
                }
            )
        )
        return 0

    print(f"Manuscript Table Audit — {title}")
    print(f"  Mode: {mode} | Rows: {len(audit_rows)} | Outliers flagged: {len(outliers)}")
    if mode == "declination":
        print(
            f"  LNEC Obliquity: {fit_summary['fitted_obliquity_deg']:.4f}° "
            f"({fit_summary['fitted_obliquity_sexag']}; nearest: {fit_summary['nearest_historical_obliquity']})"
        )
    elif mode == "zigzag":
        print(
            f"  System B Fit  : m={fit_summary['m_sexag']}, M={fit_summary['M_sexag']}, "
            f"d={fit_summary['d_sexag']}, P={fit_summary['period_fraction']} ({fit_summary['period_sexag']})"
        )
    print(f"\n  {'Arg':>6s}  {'Manuscript':>11s}  {'Model':>11s}  {'Δ (arcmin)':>10s}  {'Δ¹':>9s}  {'Δ²':>9s}  Flag")
    for r in audit_rows:
        ms_s = format_sexagesimal(r["manuscript"], 2)
        mod_s = format_sexagesimal(r["model"], 2) if r["model"] is not None else "—"
        res_s = f"{r['residual'] * 60.0:+9.2f}′" if r["residual"] is not None else "—"
        d1_s = f"{r['delta1'] * 60.0:+8.1f}′" if r["delta1"] is not None else "—"
        d2_s = f"{r['delta2'] * 60.0:+8.1f}′" if r["delta2"] is not None else "—"
        fl = "† OUTLIER" if r["is_outlier"] else ""
        print(f"  {r['argument']:6.1f}  {ms_s:>11s}  {mod_s:>11s}  {res_s:>10s}  {d1_s:>9s}  {d2_s:>9s}  {fl}")
    return 0


def _cmd_mercator(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Cannot combine --json and --latex.")

    do_astrolabe = args.astrolabe is not None
    do_lox = args.loxodrome is not None
    do_wright = args.wright is not None
    do_eclipses = bool(args.eclipses)
    do_eclipse = args.eclipse is not None

    if not any([do_astrolabe, do_lox, do_wright, do_eclipses, do_eclipse]):
        do_eclipses = True

    out_json: dict[str, Any] = {"command": "mercator"}
    latex_blocks: list[str] = []
    text_sections: list[str] = []

    if do_astrolabe:
        lat = _check_finite("astrolabe latitude", float(args.astrolabe), -89.5, 89.5)
        r_eq = _check_finite("equator-radius", float(args.equator_radius), 0.0, None, False)
        eps = _check_finite("obliquity", float(args.obliquity), 0.0, 90.0, False, False)
        plate = astrolabe_plate_geometry(lat, equator_radius=r_eq, obliquity_deg=eps)
        p = plate.parallels
        e = plate.ecliptic
        prod_err = abs(p.r_cancer * p.r_capricorn - p.r_equator ** 2)
        out_json["astrolabe"] = plate.to_dict()
        out_json["astrolabe"]["geometric_mean_residual"] = prod_err

        if args.latex:
            lrows = [
                f"Tropic of Cancer & ${p.r_cancer:.4f}$ & $r_{{\\mathrm{{can}}}} \\cdot r_{{\\mathrm{{cap}}}} - r_{{\\mathrm{{eq}}}}^2 = {prod_err:.2e}$",
                f"Celestial Equator & ${p.r_equator:.4f}$ & Reference circle",
                f"Tropic of Capricorn & ${p.r_capricorn:.4f}$ & Outer tympan limb",
                f"Ecliptic Rete & ${e.radius:.4f}$ & Center offset $y_c = {e.center_offset_y:.4f}$",
                f"Horizon ($a=0^\\circ$) & {(f'${plate.horizon.radius:.4f}$' if not plate.horizon.is_line else 'Line')} & Center $y_c = {(f'{plate.horizon.center_y:.4f}' if not plate.horizon.is_line else '0')}$",
            ]
            for uh in plate.unequal_hours:
                rad_s = "Line" if uh.is_line else f"${uh.radius:.3f}$"
                lrows.append(
                    f"Unequal Hour {uh.hour_index} & {rad_s} & Max 3-pt dev. ${uh.max_hour_angle_error_deg:.3f}^\\circ$"
                )
            latex_blocks.append(
                _latex_simple_table(
                    "l r l",
                    "Astrolabe Element & Radius & Notes / Deviation",
                    lrows,
                    caption=f"Stereographic Planispheric Astrolabe Plate Geometry ($\\varphi={lat:.2f}^\\circ$, $\\varepsilon={eps:.2f}^\\circ$, $R_{{\\mathrm{{eq}}}}={r_eq:.1f}$)",
                    label="tab:mercator-astrolabe",
                )
            )
        else:
            max_uh_err = max(uh.max_hour_angle_error_deg for uh in plate.unequal_hours)
            lines = [
                f"Planispheric Astrolabe Plate (Ptolemy Planisphaerium) — φ = {lat:.2f}°, ε = {eps:.2f}°, R_eq = {r_eq:.1f}",
                f"  Parallels   : r_Cancer = {p.r_cancer:.4f}, r_Equator = {p.r_equator:.4f}, r_Capricorn = {p.r_capricorn:.4f}",
                f"  Mean check  : |r_Can * r_Cap - r_Eq^2| = {prod_err:.2e}",
                f"  Ecliptic    : center_y = {e.center_offset_y:.4f}, radius = {e.radius:.4f}",
                f"  Horizon     : {'straight line' if plate.horizon.is_line else f'center_y = {plate.horizon.center_y:.4f}, radius = {plate.horizon.radius:.4f}'}",
                f"  Almucantars : {len(plate.almucantars)} circles (step 10°) | Azimuths: {len(plate.azimuths)} circles (step 30°)",
                f"  Unequal hrs : {len(plate.unequal_hours)} nocturnal 3-point circles (max deviation vs true seasonal curve: {max_uh_err:.4f}°)",
                f"  Rete stars  : {len(plate.rete_stars)} Louvain astrolabe pointers",
            ]
            text_sections.append("\n".join(lines))

    if do_lox:
        lat1, lon1, lat2, lon2 = [float(x) for x in args.loxodrome]
        _check_finite("lat1", lat1, -89.9, 89.9)
        _check_finite("lon1", lon1, -360.0, 360.0)
        _check_finite("lat2", lat2, -89.9, 89.9)
        _check_finite("lon2", lon2, -360.0, 360.0)
        lox = loxodrome_course(lat1, lon1, lat2, lon2)
        orth = orthodrome_course(lat1, lon1, lat2, lon2)
        out_json["loxodrome"] = lox.to_dict()
        out_json["orthodrome"] = orth.to_dict()

        if args.latex:
            lrows = [
                f"Loxodrome (Rhumb Line) & ${lox.bearing_deg:.2f}^\\circ$ & ${lox.bearing_deg:.2f}^\\circ$ & ${lox.distance_km:.2f}$ & ${lox.distance_nm:.2f}$",
                f"Orthodrome (Great Circle) & ${orth.initial_bearing_deg:.2f}^\\circ$ & ${orth.final_bearing_deg:.2f}^\\circ$ & ${orth.distance_km:.2f}$ & ${orth.distance_nm:.2f}$",
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l r r r r",
                    "Course & Initial Az. & Final Az. & Distance (km) & Distance (nm)",
                    lrows,
                    caption=f"Mercator Loxodrome vs. Great-Circle Orthodrome ({lat1:.2f}, {lon1:.2f}) to ({lat2:.2f}, {lon2:.2f})",
                    label="tab:mercator-loxodrome",
                    notes=[f"Rhumb-line excess: $+{orth.rhumb_excess_km:.2f}$ km ($+{orth.rhumb_excess_pct:.2f}\\%$)."],
                )
            )
        else:
            lines = [
                f"Mercator Loxodrome vs. Great-Circle Orthodrome: ({lat1:+.2f}°, {lon1:+.2f}°) -> ({lat2:+.2f}°, {lon2:+.2f}°)",
                f"  Loxodrome  : constant bearing {lox.bearing_deg:.2f}° | {lox.distance_km:.2f} km ({lox.distance_nm:.2f} nm) | ΔMP = {lox.delta_meridional_parts_arcmin:+.2f}′",
                f"  Orthodrome : init bearing {orth.initial_bearing_deg:.2f}° -> final {orth.final_bearing_deg:.2f}° | {orth.distance_km:.2f} km ({orth.distance_nm:.2f} nm)",
                f"  Excess     : +{orth.rhumb_excess_km:.2f} km (+{orth.rhumb_excess_pct:.2f}%)",
            ]
            text_sections.append("\n".join(lines))

    if do_wright:
        wlat = _check_finite("wright latitude", float(args.wright), 0.0, 89.9, False, True)
        step = _check_finite("step-arcmin", float(args.step_arcmin), 0.0, 60.0, False, True)
        iso = mercator_isometric_latitude(wlat)
        wt = wright_meridional_parts_table(wlat, step_arcmin=step)
        out_json["isometric_latitude"] = iso.to_dict()
        out_json["wright_meridional_parts"] = wt.to_dict()

        if args.latex:
            sample_rows = [r for r in wt.table_by_degree if r.lat_deg % 10 == 0 or r == wt.table_by_degree[-1]]
            lrows = [
                f"${r.lat_deg:.1f}^\\circ$ & ${r.wright_parts_arcmin:.2f}'$ & ${r.exact_parts_arcmin:.2f}'$ & ${r.error_arcmin:+.4f}'$"
                for r in sample_rows
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "r r r r",
                    "Latitude $\\varphi$ & Wright (1599) Sum & Exact $\\ln\\tan$ & Residual ($\\Delta$)",
                    lrows,
                    caption=f"Edward Wright (1599) Meridional Parts vs. Exact Mercator Isometric Latitude ($\\varphi \\le {wlat:.1f}^\\circ$, step ${step}'$)",
                    label="tab:mercator-wright",
                )
            )
        else:
            lines = [
                f"Mercator Conformal Projection & Edward Wright (1599) Meridional Parts — φ = {wlat:.2f}° (step {step}′)",
                f"  Exact isometric lat : ψ = {iso.psi_rad:.6f} rad | {iso.meridional_parts_arcmin:.4f}′ | scale sec(φ) = {iso.scale_factor:.4f}",
                f"  Wright secant sum   : {wt.wright_parts_arcmin:.4f}′ (N={wt.num_steps} steps, err = {wt.error_arcmin:+.4f}′, trap err = {wt.trapezoidal_error_arcmin:+.5f}′)",
            ]
            text_sections.append("\n".join(lines))

    if do_eclipses:
        audits = audit_all_chronologia_benchmarks()
        out_json["chronologia_eclipses"] = [a.to_dict() for a in audits]
        if args.latex:
            lrows = [
                f"{latex_escape(a.benchmark_key or '')} & {latex_escape(a.date_syzygy_ut[:10])} & "
                f"{latex_escape(a.kind)} & ${a.magnitude:.3f}$ & ${a.node_distance_deg:.2f}^\\circ$ & "
                f"${a.local_max_altitude_during_eclipse_deg:+.1f}^\\circ$ & {'Yes' if a.locally_visible else 'No'}"
                for a in audits
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l l l r r r c",
                    "Benchmark & Date (UT) & Kind & Mag. & $|\\Delta\\lambda_N|$ & Max Alt. & Visible",
                    lrows,
                    caption="Mercator (1569) Chronologia \\& Almagest Historical Eclipse Verification",
                    label="tab:mercator-chronologia-eclipses",
                )
            )
        else:
            lines = [f"Mercator (1569) Chronologia & Almagest Eclipse Benchmarks ({len(audits)} eclipses):"]
            lines.append(f"  {'Benchmark':22s}  {'Date (UT)':16s}  {'Kind':6s}  {'Type':10s}  {'Mag':>6s}  {'|ΔNode|':>7s}  {'MaxAlt':>7s}  Vis")
            for a in audits:
                vis = "YES" if a.locally_visible else "NO"
                lines.append(
                    f"  {(a.benchmark_key or ''):22s}  {a.date_syzygy_ut[:16]:16s}  {a.kind:6s}  "
                    f"{a.eclipse_type:10s}  {a.magnitude:6.3f}  {a.node_distance_deg:6.2f}°  "
                    f"{a.local_max_altitude_during_eclipse_deg:+6.1f}°  {vis}"
                )
            text_sections.append("\n".join(lines))

    if do_eclipse:
        raw_ec = args.eclipse.strip()
        bench_keys = {b.key.lower(): b.key for b in CHRONOLOGIA_ECLIPSE_BENCHMARKS}
        if raw_ec.lower() in bench_keys:
            res = audit_chronologia_benchmark(bench_keys[raw_ec.lower()])
        else:
            try:
                jd_approx = _check_finite("eclipse JD", float(raw_ec))
            except ValueError:
                avail = ", ".join(b.key for b in CHRONOLOGIA_ECLIPSE_BENCHMARKS)
                raise ValueError(
                    f"Unknown eclipse benchmark or invalid JD {raw_ec!r}; available keys: {avail}"
                ) from None
            obs_lat = _check_finite("observer-lat", float(args.observer_lat), -90.0, 90.0)
            obs_lon = _check_finite("observer-lon", float(args.observer_lon), -180.0, 180.0)
            res = audit_historical_eclipse(jd_approx, kind=args.kind, observer_lat=obs_lat, observer_lon=obs_lon)
        out_json["eclipse"] = res.to_dict()
        if args.latex:
            lrows = [
                f"{latex_escape(res.benchmark_key or 'custom')} & {latex_escape(res.date_syzygy_ut)} & "
                f"{latex_escape(res.kind)} ({latex_escape(res.eclipse_type)}) & ${res.magnitude:.3f}$ & "
                f"${res.node_distance_deg:.2f}^\\circ$ & ${res.local_max_altitude_during_eclipse_deg:+.1f}^\\circ$"
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l l l r r r",
                    "Eclipse & Syzygy (UT) & Type & Mag. & $|\\Delta\\lambda_N|$ & Max Alt.",
                    lrows,
                    caption="Historical Eclipse Syzygy \\& Visibility Audit",
                    label="tab:mercator-eclipse",
                )
            )
        else:
            lines = [
                f"Historical Eclipse Audit — {res.benchmark_key or f'JD {res.jd_syzygy_ut:.4f}'} ({res.kind}, {res.eclipse_type})",
                f"  Syzygy UT   : {res.date_syzygy_ut} (JD {res.jd_syzygy_ut:.5f}) | Nabonassar: {res.nabonassar_str}",
                f"  Sun / Moon  : Sun {format_lon(res.sun_lon_deg)} | Moon {format_lon(res.moon_lon_deg)} (β = {res.moon_lat_deg:+.3f}°)",
                f"  Node dist.  : |Δλ_node| = {res.node_distance_deg:.3f}° | within limit = {res.within_eclipse_limit} | mag = {res.magnitude:.3f}",
                f"  Observer    : ({res.observer_lat:+.2f}°, {res.observer_lon:+.2f}°) | max alt = {res.local_max_altitude_during_eclipse_deg:+.2f}° | visible = {res.locally_visible}",
            ]
            text_sections.append("\n".join(lines))

    if args.json:
        _emit_json(_sanitize_json(out_json))
        return 0
    if args.latex:
        print("\n".join(latex_blocks), end="")
        return 0
    print("\n\n".join(text_sections))
    return 0


def _cmd_iatro(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Cannot combine --json and --latex.")

    do_dies = args.dies_critici is not None
    do_alkindi = args.alkindi is not None
    do_mizan = args.mizan is not None
    do_melothesia = args.melothesia is not None
    do_phlebotomy = args.phlebotomy is not None
    do_perigee = bool(args.perigee_apogee)
    do_benchmarks = bool(args.benchmarks)

    if not any([do_dies, do_alkindi, do_mizan, do_melothesia, do_phlebotomy, do_perigee, do_benchmarks]):
        do_perigee = True
        do_benchmarks = True

    out_json: dict[str, Any] = {"command": "iatro"}
    latex_blocks: list[str] = []
    text_sections: list[str] = []

    jd_ut_for_date: float | None = None
    cal = args.calendar.lower()
    tz = _check_finite("tz", float(args.tz), -14.0, 14.0)
    orb = _check_finite("orb", float(args.orb), 0.1, 30.0)

    if do_dies:
        y, m, d, h = _parse_ymd_hms(args.dies_critici, args.time, calendar=cal)
        jd_ut_for_date = julday(y, m, d, h, calendar=cal) - tz / 24.0
        sched = compute_magini_dies_critici(jd_ut_for_date, tz_hours=tz, aspect_orb_deg=orb, calendar=cal)
        out_json["dies_critici"] = sched.to_dict()

        if args.latex:
            lrows = [
                f"{st.index} & ${st.arc_deg:.1f}^\\circ$ & {latex_escape(st.kind)} & "
                f"{latex_escape(st.date_local[:16])} & ${st.days_true:.2f}$ & "
                f"${st.shift_vs_mean_hours:+.1f}$ & ${st.shift_vs_galen_hours:+.1f}$"
                for st in sched.stations
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "r r l l r r r",
                    "St. & Arc & Class & Date (Local) & Days & $\\Delta$Mean (h) & $\\Delta$Galen (h)",
                    lrows,
                    caption=f"Magini (1607) 16-Point Anomalistic Dies Critici — Onset {args.dies_critici} {args.time}",
                    label="tab:iatro-dies-critici",
                )
            )
        else:
            lines = [
                f"Magini (1607) 16-Point Anomalistic Lunar Dies Critici — Onset {sched.date_onset_local}",
                f"  Onset Moon : {sched.moon_lon_onset_formatted} (speed {sched.moon_speed_onset:.3f}°/d, {sched.onset_anomaly_regime})",
                f"  Day-7 (90°): +{sched.first_quarter_days:.3f}d (vs mean {sched.first_quarter_shift_vs_mean_hours:+.2f}h, vs Galen {sched.first_quarter_shift_vs_galen_hours:+.2f}h)",
                f"  Day-14 (180°): +{sched.opposition_days:.3f}d | Return (360°): +{sched.return_days:.3f}d | Synodic: +{sched.synodic_return_days:.3f}d",
                f"  {'#':>2s}  {'Arc':>6s}  {'Kind':11s}  {'Local Date':16s}  {'Days':>6s}  {'Moon':14s}  {'ΔMean':>7s}  {'ΔGalen':>7s}",
            ]
            for st in sched.stations:
                lines.append(
                    f"  {st.index:2d}  {st.arc_deg:5.1f}°  {st.kind:11s}  {st.date_local[:16]:16s}  "
                    f"{st.days_true:6.2f}  {st.moon_lon_formatted[:14]:14s}  "
                    f"{st.shift_vs_mean_hours:+6.1f}h  {st.shift_vs_galen_hours:+6.1f}h"
                )
            text_sections.append("\n".join(lines))

    if do_phlebotomy:
        date_src = args.dies_critici or args.date
        if jd_ut_for_date is None:
            if not date_src:
                raise ValueError("--phlebotomy requires --dies-critici DATE or --date DATE.")
            y, m, d, h = _parse_ymd_hms(date_src, args.time, calendar=cal)
            jd_ut_for_date = julday(y, m, d, h, calendar=cal) - tz / 24.0
        phl = phlebotomy_safety_audit(jd_ut_for_date, args.phlebotomy, aspect_orb_deg=orb, tz_hours=tz, calendar=cal)
        out_json["phlebotomy"] = phl.to_dict()
        if args.latex:
            lrows = [
                f"{latex_escape(phl.target_body_part)} & {latex_escape(phl.target_sign)} & "
                f"{latex_escape(phl.moon_sign)} & {latex_escape(phl.verdict)}"
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l l l l",
                    "Target Body Part & Ruling Sign & Moon Sign & Verdict",
                    lrows,
                    caption=f"Classical Phlebotomia Safety Audit — {date_src}",
                    label="tab:iatro-phlebotomy",
                )
            )
        else:
            lines = [
                f"Phlebotomia Safety Audit — {phl.date_local} | Target: {phl.target_body_part} ({phl.target_sign})",
                f"  Moon    : {phl.moon_lon_formatted} ({phl.moon_sign}) | lunar-sign contraindicated = {phl.moon_sign_contraindicated}",
                f"  Verdict : {phl.verdict}",
            ]
            if phl.malefic_warnings:
                lines.append("  Warnings: " + "; ".join(phl.malefic_warnings))
            text_sections.append("\n".join(lines))

    if do_perigee:
        pa = compare_perigee_apogee_crises()
        out_json["perigee_apogee_comparison"] = pa.to_dict()
        if args.latex:
            lrows = [
                f"Perigee (1606-01-01) & ${pa.day7_perigee_days:.3f}$ & ${pa.day14_perigee_days:.3f}$",
                f"Apogee (1553-05-10) & ${pa.day7_apogee_days:.3f}$ & ${pa.day14_apogee_days:.3f}$",
                f"Spread (Apogee $-$ Perigee) & $+{pa.day7_spread_hours:.2f}$ h & $+{pa.day14_spread_hours:.2f}$ h",
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l r r",
                    "Lunar Anomaly Regime & First Quarter ($90^\\circ$, d) & Opposition ($180^\\circ$, d)",
                    lrows,
                    caption="Magini (1607) Perigee vs. Apogee Crisis-Timing Spread",
                    label="tab:iatro-perigee-apogee",
                )
            )
        else:
            lines = [
                "Magini (1607) Perigee vs. Apogee Lunar Crisis Shift:",
                f"  Perigee (1606-01-01): 90° at +{pa.day7_perigee_days:.3f}d | 180° at +{pa.day14_perigee_days:.3f}d",
                f"  Apogee  (1553-05-10): 90° at +{pa.day7_apogee_days:.3f}d | 180° at +{pa.day14_apogee_days:.3f}d",
                f"  Spread              : Day-7 = {pa.day7_spread_hours:+.2f}h | Day-14 = {pa.day14_spread_hours:+.2f}h",
            ]
            text_sections.append("\n".join(lines))

    if do_benchmarks:
        bvs = [verify_magini_benchmark(b.benchmark_id) for b in MAGINI_1607_BENCHMARKS]
        out_json["magini_benchmarks"] = [bv.to_dict() for bv in bvs]
        if args.latex:
            lrows = []
            for bv in bvs:
                rms_s = (
                    f"${bv.rms_station_timing_diff_hours:.2f}$ h"
                    if bv.rms_station_timing_diff_hours is not None
                    else "---"
                )
                lrows.append(
                    f"{latex_escape(bv.benchmark_id)} & ${bv.moon_onset_diff_deg:+.3f}^\\circ$ & {rms_s}"
                )
            latex_blocks.append(
                _latex_simple_table(
                    "l r r",
                    "Magini (1607) Benchmark & Onset Moon $\\Delta\\lambda$ & Station Timing RMS",
                    lrows,
                    caption="Verification of Magini (1607) Venice Printed Decumbiture Benchmarks",
                    label="tab:iatro-magini-benchmarks",
                )
            )
        else:
            lines = [f"Magini (1607) Printed Benchmarks ({len(bvs)} records):"]
            for bv in bvs:
                rms_s = (
                    f"station RMS {bv.rms_station_timing_diff_hours:.2f}h (max {bv.max_station_timing_diff_hours:.2f}h)"
                    if bv.rms_station_timing_diff_hours is not None
                    else "onset only"
                )
                lines.append(f"  {bv.benchmark_id:36s}  onset Δ={bv.moon_onset_diff_deg:+.3f}° | {rms_s}")
            text_sections.append("\n".join(lines))

    if do_alkindi:
        hot_p = _check_finite("hot parts", float(args.alkindi[0]), 0.0, None, False)
        cold_p = _check_finite("cold parts", float(args.alkindi[1]), 0.0, None, False)
        ak = alkindi_degree_from_parts(hot_p, cold_p)
        out_json["alkindi"] = ak.to_dict()
        ratio_f = float(ak.ratio)
        if args.latex:
            lrows = [
                f"${hot_p:g}$ & ${cold_p:g}$ & {latex_escape(ak.dominant_quality)} & "
                f"${ratio_f:.4f}$ & ${ak.signed_log2_degree:+.4f}$ & {ak.degree} ({latex_escape(ak.sub_degree)})"
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "r r l r r l",
                    "Hot Parts & Cold Parts & Dominant & Ratio & $\\log_2(H/C)$ & Degree",
                    lrows,
                    caption="al-Kindi Geometric Compound-Degree Pharmacology ($2^k$ Law)",
                    label="tab:iatro-alkindi",
                )
            )
        else:
            lines = [
                f"al-Kindi Geometric Pharmacology (2^k Law) — Hot={hot_p:g}, Cold={cold_p:g}",
                f"  Dominant : {ak.dominant_quality} | ratio = {ak.ratio} ({ratio_f:.4f}) | log2(H/C) = {ak.signed_log2_degree:+.4f}",
                f"  Grade    : Degree {ak.degree} ({ak.sub_degree}) | {ak.summary}",
            ]
            text_sections.append("\n".join(lines))

    if do_mizan:
        mz = analyze_mizan_word(args.mizan, strip_al=not args.keep_al, scheme=args.scheme)
        out_json["mizan"] = mz.to_dict()
        if args.latex:
            lrows = [
                f"{latex_escape(q)} & ${float(mz.manifest[q]):.3f}$ & ${float(mz.latent[q]):.3f}$ & ${float(mz.manifest[q] + mz.latent[q]):.3f}$"
                for q in ("Hot", "Cold", "Dry", "Moist")
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l r r r",
                    "Quality & Manifest (Zahir) & Latent (Batin) & Sum",
                    lrows,
                    caption=f"Jabirian Mizan al-Huruf (1:3:5:8 = 17, scheme: {args.scheme})",
                    label="tab:iatro-mizan",
                    notes=[
                        f"Base total = {float(mz.base_total):g}, manifest = {float(mz.manifest_total):g}, "
                        f"latent = {float(mz.latent_total):g}, Hot+Cold = {float(mz.hot_cold_axis_total):g}, Dry+Moist = {float(mz.dry_moist_axis_total):g}."
                    ],
                )
            )
        else:
            lines = [
                f"Jabirian Mizan al-Huruf (1:3:5:8 = 17) — input '{mz.input_text}' (scheme={mz.scheme})",
                f"  Letters  : {' '.join(mz.normalized_letters)} ({len(mz.normalized_letters)} letters, base={float(mz.base_total):g})",
                f"  Manifest : Hot={float(mz.manifest['Hot']):g}, Cold={float(mz.manifest['Cold']):g}, Dry={float(mz.manifest['Dry']):g}, Moist={float(mz.manifest['Moist']):g} (sum={float(mz.manifest_total):g})",
                f"  Latent   : Hot={float(mz.latent['Hot']):g}, Cold={float(mz.latent['Cold']):g}, Dry={float(mz.latent['Dry']):g}, Moist={float(mz.latent['Moist']):g} (sum={float(mz.latent_total):g})",
                f"  Axes     : Hot+Cold = {float(mz.hot_cold_axis_total):g} | Dry+Moist = {float(mz.dry_moist_axis_total):g} | dominant: {', '.join(mz.dominant_manifest_qualities)}",
            ]
            text_sections.append("\n".join(lines))

    if do_melothesia:
        raw_mel = args.melothesia.strip()
        try:
            arg_mel: Any = _parse_lon_or_number(raw_mel)
        except ValueError:
            arg_mel = raw_mel
        ml = zodiacal_melothesia(arg_mel)
        out_json["melothesia"] = ml.to_dict()
        if args.latex:
            lrows = [
                f"{latex_escape(ml.sign)} ({latex_escape(ml.latin_name)}) & {latex_escape(ml.element)} / {latex_escape(ml.humor)} & "
                f"{latex_escape(', '.join(ml.body_parts))} & {latex_escape(', '.join(ml.contraindicated_veins))}"
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l l l l",
                    "Sign & Element / Humor & Ruled Body Parts & Contraindicated Veins",
                    lrows,
                    caption=f"Classical Zodiacal Melothesia — {ml.sign}",
                    label="tab:iatro-melothesia",
                )
            )
        else:
            lines = [
                f"Classical Zodiacal Melothesia — {ml.sign} ({ml.latin_name})",
                f"  Element / Humor : {ml.element} | {ml.humor} ({', '.join(ml.qualities)})",
                f"  Body Parts      : {', '.join(ml.body_parts)}",
                f"  Avoid Veins     : {', '.join(ml.contraindicated_veins)}",
            ]
            text_sections.append("\n".join(lines))

    if args.json:
        _emit_json(_sanitize_json(out_json))
        return 0
    if args.latex:
        print("\n".join(latex_blocks), end="")
        return 0
    print("\n\n".join(text_sections))
    return 0


def _load_2d_table_file(path_str: str) -> tuple[list[list[float]], list[float] | None, list[float] | None, str]:
    """Load a 2-D double-entry matrix from JSON or CSV (supporting sexagesimal cells)."""
    p = pathlib.Path(path_str)
    if not p.is_file():
        raise ValueError(f"2-D table file not found: {path_str!r}")
    raw = p.read_text(encoding="utf-8").strip()
    if not raw:
        raise ValueError(f"2-D table file is empty: {path_str!r}")

    def _to_float(tok: Any) -> float:
        if isinstance(tok, (int, float)) and not isinstance(tok, bool):
            return _check_finite("table cell", float(tok))
        s = str(tok).strip()
        if ";" in s:
            return _check_finite("table cell", parse_sexagesimal(s))
        return _check_finite("table cell", float(s))

    if p.suffix.lower() == ".json" or raw.startswith(("{", "[")):
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in 2-D table file {path_str!r}: {exc}") from None
        if isinstance(obj, dict) and "grid" in obj:
            grid = [[_to_float(v) for v in row] for row in obj["grid"]]
            r_args = [_to_float(v) for v in obj["row_args"]] if obj.get("row_args") is not None else None
            c_args = [_to_float(v) for v in obj["col_args"]] if obj.get("col_args") is not None else None
            return grid, r_args, c_args, str(obj.get("title", p.name))
        if isinstance(obj, list) and obj and isinstance(obj[0], list):
            grid = [[_to_float(v) for v in row] for row in obj]
            return grid, None, None, p.name
        raise ValueError("JSON 2-D table must be a 2-D array or an object with a 'grid' matrix.")

    rows_raw = [r for r in csv.reader(raw.splitlines()) if any(c.strip() for c in r)]
    if len(rows_raw) < 3:
        raise ValueError("CSV 2-D table requires at least 3 rows.")
    first = rows_raw[0]
    try:
        _to_float(first[0])
        has_header = False
    except ValueError:
        has_header = True

    if has_header:
        c_args = [_to_float(c) for c in first[1:]]
        r_args = []
        grid = []
        for row in rows_raw[1:]:
            r_args.append(_to_float(row[0]))
            grid.append([_to_float(v) for v in row[1:]])
        return grid, r_args, c_args, p.name

    grid = [[_to_float(v) for v in row] for row in rows_raw]
    return grid, None, None, p.name


def _cmd_bianchini(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Cannot combine --json and --latex.")

    do_ray = args.ray is not None
    do_table = args.table is not None
    do_audit_2d = args.audit_2d is not None
    do_ferrara = bool(args.ferrara)
    do_precession = args.precession is not None

    if not any([do_ray, do_table, do_audit_2d, do_ferrara, do_precession]):
        do_ferrara = True
        do_precession = True

    eps = _check_finite("obliquity", float(args.obliquity), 0.1, 45.0, False, False)
    phi = None if args.phi is None else _check_finite("phi", float(args.phi), -65.9, 65.9)

    out_json: dict[str, Any] = {"command": "bianchini"}
    latex_blocks: list[str] = []
    text_sections: list[str] = []

    if do_precession:
        yr = float(args.precession) if args.precession is not None else 1446.449
        _check_finite("precession year", yr)
        prec = bianchini_precession_obliquity(yr)
        out_json["precession"] = prec.to_dict()
        if args.latex:
            lrows = [
                f"Linear motus augium & ${prec.linear_precession_deg:+.5f}^\\circ$ & $49,000$-yr Alfonsine term",
                f"Spherical trepidation & ${prec.trepidation_equation_deg:+.5f}^\\circ$ & $\\theta = {prec.trepidation_argument_deg:.3f}^\\circ$",
                f"Total precession & ${prec.total_precession_deg:+.5f}^\\circ$ & Rate ${prec.annual_rate_arcsec:+.2f}''$/yr",
                f"Variable obliquity $\\varepsilon_{{\\mathrm{{var}}}}$ & ${prec.obliquity_variable_deg:.5f}^\\circ$ & vs. fixed Almeon ${prec.obliquity_alfonsine_fixed_deg:.5f}^\\circ$",
                f"Solar apogee & {latex_lon(prec.solar_apogee_deg)} & Radix $+ P(t)$",
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l r l",
                    "Quantity & Value & Notes",
                    lrows,
                    caption=f"Giovanni Bianchini (1495) 8th-Sphere Precession \\& Obliquity (Year {yr:g})",
                    label="tab:bianchini-precession",
                )
            )
        else:
            lines = [
                f"Bianchini (1495) 8th-Sphere Precession & Obliquity — Year {prec.julian_year:.3f} (t = {prec.years_from_zero_epoch:+.3f} yr from zero-epoch)",
                f"  Precession   : linear {prec.linear_precession_deg:+.5f}° + trepidation {prec.trepidation_equation_deg:+.5f}° = {prec.total_precession_deg:+.5f}°",
                f"  Annual rate  : {prec.annual_rate_arcsec:+.2f}″/yr (60-yr table rate {prec.forward_60yr_rate_arcsec:+.2f}″/yr, retrograde={prec.is_retrograde})",
                f"  Obliquity    : variable {prec.obliquity_variable_deg:.5f}° vs. fixed Almeon {prec.obliquity_alfonsine_fixed_deg:.5f}° (Δ={prec.obliquity_diff_arcmin:+.2f}′)",
                f"  Solar apogee : {format_lon(prec.solar_apogee_deg)}",
            ]
            text_sections.append("\n".join(lines))

    if do_ray:
        lon_val = _parse_lon_or_number(args.ray[0])
        try:
            lat_val = _check_finite("latitude", float(args.ray[1]), -89.8, 89.8)
            asp_val = _check_finite("aspect", float(args.ray[2]), -360.0, 360.0)
        except ValueError as exc:
            raise ValueError(f"--ray expects LON LAT ASPECT: {exc}") from None
        ray = bianchini_ray_with_latitude(lon_val, lat_val, asp_val, eps_deg=eps, phi_deg=phi)
        sph = exact_spherical_ray_ecliptic_intersection(lon_val, lat_val, asp_val, eps_deg=eps)
        out_json["ray"] = ray.to_dict()
        out_json["exact_spherical_intersection"] = sph.to_dict()
        if args.latex:
            lrows = [
                f"Planet $(\\lambda, \\beta)$ & {latex_lon(ray.planet_lon_deg)} & ${ray.planet_lat_deg:+.4f}^\\circ$",
                f"Bianchini ray ($\\beta\\cos\\theta$) & {latex_lon(ray.ray_lon_deg)} & ${ray.ray_lat_bianchini_deg:+.4f}^\\circ$",
                f"Great-circle ray ($\\arctan(\\tan\\beta\\cos\\theta)$) & {latex_lon(ray.ray_lon_deg)} & ${ray.ray_lat_great_circle_deg:+.4f}^\\circ$",
                f"Exact ecliptic hit & {latex_lon(sph.ecliptic_hit_lon_deg)} & Shift ${sph.longitude_shift_deg * 60.0:+.2f}'$ ({'feasible' if sph.great_circle_feasible else 'infeasible'})",
                f"Meridian projection & {latex_lon(ray.ecliptic_projection_lon_deg)} & Shift ${ray.ecliptic_projection_shift_deg * 60.0:+.2f}'$",
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l l l",
                    "Quantity & Ecliptic Longitude & Latitude / Shift",
                    lrows,
                    caption=f"Bianchini Radiatio cum Latitudine ({ray.aspect_label}, $\\beta={lat_val:+.2f}^\\circ$)",
                    label="tab:bianchini-ray",
                )
            )
        else:
            lines = [
                f"Bianchini Radiatio cum Latitudine — Planet {format_lon(ray.planet_lon_deg)}, β={ray.planet_lat_deg:+.3f}°, aspect {ray.aspect_deg:+.1f}° ({ray.aspect_label})",
                f"  Bianchini law   : β_ray = β cos(θ) = {ray.ray_lat_bianchini_deg:+.4f}° | inclined GC = {ray.ray_lat_great_circle_deg:+.4f}° (diff {ray.bianchini_vs_great_circle_lat_arcmin:+.3f}′)",
                f"  Ray equatorial  : RA = {ray.ray_ra_deg:.4f}° (ΔRA = {ray.ra_shift_deg:+.4f}°), Dec = {ray.ray_dec_deg:+.4f}°",
                f"  Meridian proj.  : {format_lon(ray.ecliptic_projection_lon_deg)} (shift {ray.ecliptic_projection_shift_deg * 60.0:+.2f}′)",
                f"  Exact GC hit    : {format_lon(sph.ecliptic_hit_lon_deg)} (Δλ = {sph.ecliptic_delta_lon_deg:+.4f}°, shift {sph.longitude_shift_deg * 60.0:+.2f}′, feasible={sph.great_circle_feasible})",
            ]
            if ray.ray_oa_deg is not None and ray.oa_shift_deg is not None:
                lines.append(f"  Oblique asc.    : OA = {ray.ray_oa_deg:.4f}° (ΔOA = {ray.oa_shift_deg:+.4f}° at φ={ray.phi_deg:.2f}°)")
            text_sections.append("\n".join(lines))

    if do_table:
        asp_t = _check_finite("table aspect", float(args.table), -360.0, 360.0)
        lon_step = _check_finite("lon-step", float(args.lon_step), 1.0, 90.0)
        lat_step = _check_finite("lat-step", float(args.lat_step), 0.25, 8.0)
        tbl = bianchini_aspect_table(
            asp_t,
            eps_deg=eps,
            lon_step_deg=lon_step,
            lat_step_deg=lat_step,
            mode=args.mode,
            phi_deg=phi,
        )
        out_json["aspect_table"] = tbl.to_dict()
        sample_interp = interpolate_double_entry_table(tbl, 15.0, 2.5)
        out_json["sample_interpolation"] = sample_interp.to_dict()
        acc = tbl.bilinear_accuracy
        if args.latex:
            col_indices = [0, len(tbl.col_args) // 4, len(tbl.col_args) // 2, (3 * len(tbl.col_args)) // 4, len(tbl.col_args) - 1]
            col_indices = sorted(set(col_indices))
            hdr = "$\\lambda$ & " + " & ".join(f"$\\beta={tbl.col_args[j]:+.0f}^\\circ$" for j in col_indices)
            lrows = []
            for i in range(0, len(tbl.row_args), max(1, len(tbl.row_args) // 12)):
                vals = " & ".join(f"${tbl.grid[i][j]:+.3f}^\\circ$" for j in col_indices)
                lrows.append(f"${tbl.row_args[i]:.0f}^\\circ$ & {vals}")
            notes = []
            if acc is not None:
                notes.append(f"Bilinear accuracy across {acc.n_test_points} interior checks: max error ${acc.max_error_arcmin:.3f}'$, RMS ${acc.rms_error_arcmin:.3f}'$.")
            latex_blocks.append(
                _latex_simple_table(
                    "r " + " ".join("r" for _ in col_indices),
                    hdr,
                    lrows,
                    caption=f"Bianchini Double-Entry Radiatio Table ({asp_t:+.0f}$^\\circ$, mode: {args.mode})",
                    label="tab:bianchini-table",
                    notes=notes or None,
                )
            )
        else:
            acc_s = f"max bilinear err = {acc.max_error_arcmin:.3f}′, RMS = {acc.rms_error_arcmin:.3f}′" if acc else "n/a"
            lines = [
                f"Bianchini Double-Entry Radiatio Table — {tbl.title} ({tbl.shape[0]}x{tbl.shape[1]}, mode={args.mode})",
                f"  Bilinear check : {acc_s}",
                f"  Sample (15°, +2.5°): value = {sample_interp.value:+.4f}° (Δ²_xy = {sample_interp.mixed_diff_delta2_xy:+.5f}°)",
            ]
            text_sections.append("\n".join(lines))

    if do_audit_2d:
        raw_f = args.audit_2d.strip()
        if raw_f in ("__preset_1495__", "preset", "proportionum_1495"):
            sl = BIANCHINI_1495_PROPORTIONUM_SLICE
            rep2d = audit_double_entry_table(sl["grid"], sl["row_args"], sl["col_args"], min_abs_error=0.05)
            src_label = sl["source"]
        else:
            grid, r_args, c_args, src_label = _load_2d_table_file(raw_f)
            rep2d = audit_double_entry_table(grid, r_args, c_args)
        out_json["audit_2d"] = {"source": src_label, **rep2d.to_dict()}
        if args.latex:
            lrows = [
                f"({a.row_arg:g}, {a.col_arg:g}) & ${a.observed_value:.4f}$ & ${a.reconstructed_value:.4f}$ & "
                f"${a.estimated_error:+.4f}$ & {latex_escape(a.cell_position)} & {latex_escape(a.error_class)}"
                for a in rep2d.anomalies
            ] or ["--- & --- & --- & 0 & --- & Clean table"]
            latex_blocks.append(
                _latex_simple_table(
                    "l r r r l l",
                    "Cell $(x, y)$ & Observed & Reconstructed & Est. Error & Position & Class",
                    lrows,
                    caption=f"2-D Mixed-Difference ($\\Delta^2_{{xy}}$) Double-Entry Table Audit — {src_label[:60]}",
                    label="tab:bianchini-audit-2d",
                )
            )
        else:
            lines = [
                f"2-D Mixed Partial Finite-Difference Audit (Δ²_xy) — {src_label}",
                f"  Shape: {rep2d.n_rows}x{rep2d.n_cols} | Clean: {rep2d.clean} | Anomalies: {len(rep2d.anomalies)} | max |Δ²_xy| = {rep2d.max_abs_mixed_diff:.4f}",
            ]
            for a in rep2d.anomalies:
                lines.append(
                    f"  † Cell ({a.row_arg:g}, {a.col_arg:g}) [{a.cell_position}/{a.error_class}]: "
                    f"obs={a.observed_value:.4f}, recon={a.reconstructed_value:.4f}, err={a.estimated_error:+.4f} (z={a.z_score:.1f})"
                )
            text_sections.append("\n".join(lines))

    if do_ferrara:
        audits = audit_all_ferrara_benchmarks()
        out_json["ferrara_benchmarks"] = [a.to_dict() for a in audits]
        out_json["ferrara_all_passed"] = all(a.passed for a in audits)
        if args.latex:
            lrows = [
                f"{latex_escape(a.key)} & {latex_escape(a.kind)} & {'PASS' if a.passed else 'FAIL'} & {latex_escape(a.summary[:80])}"
                for a in audits
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l l c l",
                    "Benchmark & Kind & Status & Summary",
                    lrows,
                    caption="Giovanni Bianchini (1495) Ferrara Court Benchmarks",
                    label="tab:bianchini-ferrara",
                )
            )
        else:
            lines = [f"Bianchini (1495) Ferrara Court Benchmarks ({sum(a.passed for a in audits)}/{len(audits)} PASSED):"]
            for a in audits:
                lines.append(f"  [{'PASS' if a.passed else 'FAIL'}] {a.key:32s}  {a.summary}")
            text_sections.append("\n".join(lines))

    if args.json:
        _emit_json(_sanitize_json(out_json))
        return 0
    if args.latex:
        print("\n".join(latex_blocks), end="")
        return 0
    print("\n\n".join(text_sections))
    return 0


def _cmd_bruno_galileo(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Cannot combine --json and --latex.")

    do_medicean = args.medicean is not None
    do_padua = bool(args.padua_1610)
    do_lunar = args.lunar_mountain is not None
    do_bruno = args.bruno_exoplanet is not None
    do_tycho = bool(args.tycho_paradox)
    do_tusi = args.tusi is not None

    if not any([do_medicean, do_padua, do_lunar, do_bruno, do_tycho, do_tusi]):
        do_padua = True

    out_json: dict[str, Any] = {"command": "bruno-galileo"}
    latex_blocks: list[str] = []
    text_sections: list[str] = []

    if do_medicean:
        cal = args.calendar.lower()
        y, m, d, h = _parse_ymd_hms(args.medicean, args.time, calendar=cal)
        jd_ut = julday(y, m, d, h, calendar=cal)
        dt_sec = _check_finite("delta-t", float(args.delta_t))
        cfg = medicean_moons_elongations(jd_ut, delta_t_seconds=dt_sec)
        out_json["medicean"] = cfg.to_dict()
        if args.latex:
            lrows = [
                f"{latex_escape(ms.name)} ({ms.roman_numeral}) & ${ms.x_rj:+.2f}\\,R_J$ & "
                f"${ms.elongation_arcmin:+.2f}'$ & {latex_escape(ms.side)} & "
                f"{'Transit' if ms.in_transit else ('Occultation' if ms.in_occultation else 'Visible')}"
                for ms in cfg.moons
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l r r l l",
                    "Satellite & $x$ ($R_J$) & Elongation & Side & Status",
                    lrows,
                    caption=f"Galilean (Medicean) Satellites — {args.medicean} {args.time} UT",
                    label="tab:medicean-moons",
                    notes=[f"Laplace resonance $\\lambda_1 - 3\\lambda_2 + 2\\lambda_3 = {cfg.laplace_mean_angle_deg:.4f}^\\circ$ (residual ${cfg.laplace_residual_deg:+.4f}^\\circ$)."],
                )
            )
        else:
            lines = [
                f"Galileo Medicean Stars — {args.medicean} {args.time} UT ({cal}) · JD {jd_ut:.5f}",
                f"  Diagram : {cfg.ascii_diagram}",
                f"  Scale   : Δ = {cfg.jupiter_earth_distance_au:.4f} AU | 1 R_J = {cfg.arcsec_per_rj:.2f}″ | Laplace = {cfg.laplace_mean_angle_deg:.4f}° (res {cfg.laplace_residual_deg:+.4f}°)",
                f"  {'Moon':10s}  {'Num':>3s}  {'x (R_J)':>8s}  {'Elong':>8s}  {'Side':6s}  Status",
            ]
            for ms in cfg.moons:
                st = "TRANSIT" if ms.in_transit else ("OCCULTATION" if ms.in_occultation else "visible")
                lines.append(f"  {ms.name:10s}  {ms.roman_numeral:>3s}  {ms.x_rj:+8.2f}  {ms.elongation_arcmin:+7.2f}′  {ms.side:6s}  {st}")
            text_sections.append("\n".join(lines))

    if do_padua:
        rep = audit_sidereus_nuncius_log()
        out_json["padua_1610"] = rep.to_dict()
        if args.latex:
            lrows = [
                f"{latex_escape(r.date_iso[:16])} & {latex_escape(r.folio)} & "
                f"{r.galileo_east_count}E / {r.galileo_west_count}W & "
                f"{r.resolved_east_count}E / {r.resolved_west_count}W & "
                f"{'PASS' if (r.sides_match and r.apparent_counts_match) else 'DIFF'}"
                for r in rep.rows
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l l c c c",
                    "Padua Observation (UT) & Folio & Galileo Woodcut & Optical Model & Match",
                    lrows,
                    caption="Galileo (1610) Sidereus Nuncius Padua Log (7--15 January 1610)",
                    label="tab:galileo-padua-1610",
                    notes=[
                        f"Matched {rep.sides_matched}/{rep.entries_checked} East/West sides and "
                        f"{rep.apparent_counts_matched}/{rep.entries_checked} apparent star counts "
                        f"(max Laplace residual ${rep.max_laplace_residual_deg:.4f}^\\circ$)."
                    ],
                )
            )
        else:
            lines = [
                f"Galileo (1610) Sidereus Nuncius Padua Log — {rep.sides_matched}/{rep.entries_checked} sides, "
                f"{rep.apparent_counts_matched}/{rep.entries_checked} apparent counts (max Laplace res {rep.max_laplace_residual_deg:.4f}°):",
                f"  {'Date (UT)':16s}  {'Folio':10s}  {'Galileo':8s}  {'Model':8s}  Diagram",
            ]
            for r in rep.rows:
                lines.append(
                    f"  {r.date_iso[:16]:16s}  {r.folio:10s}  {r.galileo_east_count}E/{r.galileo_west_count}W    "
                    f"{r.resolved_east_count}E/{r.resolved_west_count}W    {r.configuration.ascii_diagram}"
                )
            text_sections.append("\n".join(lines))

    if do_lunar:
        frac = _check_finite("lunar-mountain fraction", float(args.lunar_mountain), 0.0, 1.0)
        r_mi = _check_finite("moon-radius-miles", float(args.moon_radius_miles), 0.1, None, False)
        lm = galileo_lunar_mountain_height(frac, moon_radius_miles=r_mi, reference=args.reference)
        out_json["lunar_mountain"] = lm.to_dict()
        if args.latex:
            lrows = [
                f"Terminator offset $d$ & ${lm.terminator_offset_miles:.2f}$ Italian mi & ${lm.terminator_offset_km:.2f}$ km (IAU)",
                f"Secant $ED = \\sqrt{{R^2 + d^2}}$ & ${lm.secant_ed_miles:.4f}$ Italian mi & ---",
                f"Mountain altitude $H = ED - R$ & ${lm.height_italian_miles:.4f}$ Italian mi & ${lm.height_iau_km:.4f}$ km (IAU)",
                f"Ratio to Apennines ($1$ mi) & ${lm.ratio_to_terrestrial_apennines:.2f}\\times$ & Exceeds 4 mi: {'Yes' if lm.exceeds_four_italian_miles else 'No'}",
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l r l",
                    "Quantity & Galileo (1610) Scale & IAU / Comparison",
                    lrows,
                    caption=f"Galileo (1610) Sidereus Nuncius Lunar Mountain Height ($f={frac:g}$ of {args.reference})",
                    label="tab:galileo-lunar-mountain",
                )
            )
        else:
            lines = [
                f"Galileo (1610, fol. 13v–14r) Lunar Mountain Proof — offset fraction {lm.illuminated_offset_fraction:g} of {lm.reference}",
                f"  Offset d : {lm.terminator_offset_miles:.2f} Italian miles (R={lm.moon_radius_miles:.1f} mi) | {lm.terminator_offset_km:.2f} km (IAU)",
                f"  Height H : {lm.height_italian_miles:.4f} Italian miles (>4 mi: {lm.exceeds_four_italian_miles}) | {lm.height_iau_km:.4f} km (IAU)",
            ]
            text_sections.append("\n".join(lines))

    if do_bruno:
        dist_pc = _check_finite("bruno-exoplanet distance (pc)", float(args.bruno_exoplanet), 0.0, None, False)
        a_au = _check_finite("planet-au", float(args.planet_au), 0.0, None, False)
        r_re = _check_finite("planet-re", float(args.planet_re), 0.0, None, False)
        alb = _check_finite("albedo", float(args.albedo), 0.0, 2.0)
        ph_deg = _check_finite("phase-deg", float(args.phase_deg), 0.0, 180.0)
        bv = bruno_exoplanet_visibility(
            dist_pc,
            semi_major_axis_au=a_au,
            planet_radius_earth=r_re,
            geometric_albedo=alb,
            phase_angle_deg=ph_deg,
        )
        out_json["bruno_exoplanet"] = bv.to_dict()
        if args.latex:
            dmag_s = f"$+{bv.delta_mag:.2f}$ mag" if bv.delta_mag is not None else "Dark phase"
            lrows = [
                f"Distance $D$ & ${bv.distance_pc:.3f}$ pc (${bv.distance_au:,.0f}$ AU)",
                f"Max angular separation & ${bv.max_angular_separation_arcsec:.4f}''$",
                f"True host sol disk & ${bv.star_true_angular_diameter_arcsec:.5f}''$",
                f"Reflected flux contrast & ${bv.flux_contrast:.2e}$ ({dmag_s})",
                f"Naked-eye / Galileo visible & {'Yes' if bv.naked_eye_visible else 'No'} / {'Yes' if bv.galileo_telescope_visible else 'No'}",
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l r",
                    "Optical Quantity & Value",
                    lrows,
                    caption=f"Giordano Bruno (1591) De Immenso Exoplanet Visibility ($D={dist_pc:g}$ pc, $a={a_au:g}$ AU)",
                    label="tab:bruno-exoplanet",
                )
            )
        else:
            dmag_s = f"+{bv.delta_mag:.2f} mag" if bv.delta_mag is not None else "inf mag"
            lines = [
                f"Giordano Bruno (1591) De Immenso — Terra Optical Visibility at D = {bv.distance_pc:.3f} pc ({bv.distance_au:,.1f} AU)",
                f"  Separation : {bv.max_angular_separation_arcsec:.4f}″ (host true disk {bv.star_true_angular_diameter_arcsec:.5f}″)",
                f"  Contrast   : {bv.flux_contrast:.2e} ({dmag_s}) | merged in glare={bv.merged_in_naked_eye_glare} | visible={bv.naked_eye_visible}",
                f"  Verdict    : {bv.verdict}",
            ]
            text_sections.append("\n".join(lines))

    if do_tycho:
        pi_max = _check_finite("max-parallax", float(args.max_parallax), 0.0, 324000.0, False, False)
        th_app = _check_finite("app-diameter", float(args.app_diameter), 0.0, 648000.0, False, False)
        tp = tycho_star_diameter_paradox(max_parallax_arcsec=pi_max, apparent_diameter_arcsec=th_app)
        out_json["tycho_paradox"] = tp.to_dict()
        if args.latex:
            lrows = [
                f"Parallax upper bound $\\pi_{{\\max}}$ & ${tp.max_parallax_arcsec:.2f}''$",
                f"Assumed stellar diameter $\\theta_{{\\mathrm{{app}}}}$ & ${tp.apparent_diameter_arcsec:.2f}''$",
                f"Minimum distance $D_{{\\min}}$ & ${tp.min_distance_au:,.1f}$ AU (${tp.min_distance_pc:.4f}$ pc)",
                f"Implied star radius $R_\\star$ & ${tp.implied_star_radius_au:.4f}$ AU (${tp.implied_star_radius_solar:.1f}\\,R_\\odot$)",
                f"Exceeds Earth orbit ($1$ AU) & {'Yes' if tp.exceeds_earth_orbit_radius else 'No'}",
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l r",
                    "Parameter & Implied Bound",
                    lrows,
                    caption="Tycho Brahe Anti-Copernican Giant-Star Parallax Paradox",
                    label="tab:tycho-paradox",
                )
            )
        else:
            lines = [
                f"Tycho Brahe Giant-Star Paradox — π_max = {tp.max_parallax_arcsec:.2f}″, θ_app = {tp.apparent_diameter_arcsec:.2f}″",
                f"  Min distance : {tp.min_distance_au:,.2f} AU ({tp.min_distance_pc:.4f} pc / {tp.min_distance_ly:.3f} ly)",
                f"  Star radius  : {tp.implied_star_radius_au:.4f} AU ({tp.implied_star_radius_solar:.1f} R_sun) | exceeds Earth orbit: {tp.exceeds_earth_orbit_radius}",
                f"  Verdict      : {tp.paradox_verdict}",
            ]
            text_sections.append("\n".join(lines))

    if do_tusi:
        ang = _check_finite("tusi angle", float(args.tusi))
        r1 = _check_finite("r1", float(args.r1), 0.0)
        r2 = None if args.r2 is None else _check_finite("r2", float(args.r2), 0.0)
        ts = tusi_couple_state(ang, r1=r1, r2=r2)
        ex = verify_tusi_couple_exactness(r1=r1, r2=r2)
        out_json["tusi_state"] = ts.to_dict()
        out_json["tusi_exactness"] = ex.to_dict()
        if r2 is None:
            out_json["copernicus_obliquity_libration"] = copernicus_obliquity_libration(ang).to_dict()
        if args.latex:
            lrows = [
                f"Angle $\\theta$ & ${ts.theta_deg:.2f}^\\circ$ & Inner relative ${ts.inner_relative_deg:.2f}^\\circ$",
                f"Position $(x, y)$ & $({ts.x:+.6f},\\; {ts.y:+.2e})$ & Rectilinear: {'Yes' if ts.is_rectilinear else 'No'}",
                f"Full-cycle $\\max |y|$ & ${ex.max_lateral_y:.2e}$ & Exact ($< 10^{{-15}}$): {'Yes' if ex.exact_within_tol else 'No'}",
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l r l",
                    "Metric & Value & Verification",
                    lrows,
                    caption="Al-Tusi / Copernicus De revolutionibus III.4 Double-Epicycle Libration",
                    label="tab:tusi-couple",
                )
            )
        else:
            lines = [
                f"Al-Tusi / Copernicus III.4 Double-Epicycle Libration — θ = {ts.theta_deg:.2f}° (r1={ts.r1:g}, r2={ts.r2:g})",
                f"  State      : x = {ts.x:+.8f}, y = {ts.y:+.2e} (rectilinear={ts.is_rectilinear}, lateral_error={ts.lateral_error:.2e})",
                f"  360° sweep : max |y| = {ex.max_lateral_y:.2e}, max |Δx| = {ex.max_x_residual:.2e}, exact(<1e-15)={ex.exact_within_tol}",
            ]
            text_sections.append("\n".join(lines))

    if args.json:
        _emit_json(_sanitize_json(out_json))
        return 0
    if args.latex:
        print("\n".join(latex_blocks), end="")
        return 0
    print("\n\n".join(text_sections))
    return 0


def _cmd_revolutions(args: argparse.Namespace) -> int:
    if args.json and args.latex:
        raise ValueError("Cannot combine --json and --latex.")

    do_excess = bool(args.excess)
    do_return = args.solar_return is not None
    do_classify = args.classify is not None
    do_profection = args.profection is not None
    do_firdaria = args.firdaria is not None
    do_decennials = args.decennials is not None

    if not any([do_excess, do_return, do_classify, do_profection, do_firdaria, do_decennials]):
        do_excess = True

    out_json: dict[str, Any] = {"command": "revolutions"}
    latex_blocks: list[str] = []
    text_sections: list[str] = []

    if do_excess:
        canons = [EXCESS_OF_REVOLUTION_CANONS[k] for k in CANON_KEYS]
        out_json["excess_canons"] = [c.to_dict() for c in canons]
        if args.latex:
            lrows = [
                f"{latex_escape(c.key)} & {latex_escape(c.tradition)} & {latex_escape(c.year_length_sexagesimal_str)} & "
                f"{latex_escape(c.year_hms)} & {latex_escape(c.excess_dms)} & ${c.excess_deg:.4f}^\\circ$"
                for c in canons
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l l l l r r",
                    "Canon & Frame & Year (Base-60) & Year (HMS) & Excess (DMS) & Excess (deg)",
                    lrows,
                    caption="Historical Excess of Revolution (Fadl al-dawr / Conversio anni / Dhruvaka) Canons",
                    label="tab:revolutions-excess",
                )
            )
        else:
            lines = ["Historical Excess of Revolution (Fadl al-dawr = 360° × (Y − 365)) — 7 Canons:"]
            lines.append(f"  {'Canon':22s}  {'Frame':9s}  {'Year (Sexag.)':15s}  {'Year (HMS)':18s}  {'Excess (DMS)':13s}  {'10-yr ΔRAMC':>11s}")
            for c in canons:
                ten_yr = (c.excess_deg * 10.0) % 360.0
                lines.append(
                    f"  {c.key:22s}  {c.tradition:9s}  {c.year_length_sexagesimal_str:15s}  "
                    f"{c.year_hms:18s}  {c.excess_dms:13s}  {ten_yr:10.2f}°"
                )
            text_sections.append("\n".join(lines))

    if do_return:
        natal_date_s, years_s = args.solar_return
        try:
            yrs = int(years_s)
        except ValueError:
            raise ValueError(f"--return YEARS must be a non-negative integer, got {years_s!r}") from None
        if yrs < 0:
            raise ValueError(f"--return YEARS must be >= 0, got {yrs}")
        cal = args.calendar.lower()
        y, m, d, h = _parse_ymd_hms(natal_date_s, args.time, calendar=cal)
        jd_natal = julday(y, m, d, h, calendar=cal)
        lat = _check_finite("lat", float(args.lat), -89.9, 89.9)
        lon = _check_finite("lon", float(args.lon), -180.0, 180.0)
        sid_rate = _check_finite("sidereal-rate", float(args.sidereal_rate), 0.0, 1.0)
        sr = exact_solar_return(
            jd_natal,
            yrs,
            lat,
            lon,
            sidereal_ayanamsa_rate=sid_rate,
            house_system=args.system,
            calendar=cal,
        )
        tab = tabulated_revolution_ramc(
            sr.natal_ramc_deg,
            yrs,
            canon=args.canon,
            lat_deg=lat,
            obliquity_deg=sr.obliquity_deg,
            house_system=args.system,
        )
        out_json["solar_return"] = sr.to_dict()
        out_json["tabulated_revolution"] = tab.to_dict()
        if args.latex:
            lrows = [
                f"Exact Swiss Ephemeris ({latex_escape(sr.frame)}) & {latex_escape(sr.date_return_ut[:19])} & ${sr.return_ramc_deg:.3f}^\\circ$ & {latex_lon(sr.mc_deg)} & {latex_lon(sr.asc_deg)}",
                f"Tabulated ({latex_escape(tab.canon)}) & +{tab.total_days_elapsed:.2f} d & ${tab.return_ramc_deg:.3f}^\\circ$ & {latex_lon(tab.mc_deg)} & {latex_lon(tab.asc_deg) if tab.asc_deg is not None else '---'}",
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l l r l l",
                    "Method & Return Epoch & Return RAMC & MC & ASC",
                    lrows,
                    caption=f"Solar Return Comparison — Natal {natal_date_s} +{yrs} yr ({args.canon})",
                    label="tab:revolutions-return",
                )
            )
        else:
            lines = [
                f"Solar Return — Natal {sr.date_natal_ut} +{yrs} yr at ({lat:+.2f}°, {lon:+.2f}°)",
                f"  Exact Return ({sr.frame:8s}): {sr.date_return_ut} | Sun residual {sr.sun_residual_deg:.2e}°",
                f"    RAMC {sr.natal_ramc_deg:.3f}° -> {sr.return_ramc_deg:.3f}° (Δ={sr.delta_ramc_deg:.3f}°) | MC {sr.mc_str} | ASC {sr.asc_str}",
                f"  Tabulated ({tab.canon}): RAMC {tab.return_ramc_deg:.3f}° (Δ={tab.wrapped_delta_ramc_deg:.3f}°) | MC {tab.mc_str} | ASC {tab.asc_str or '—'}",
            ]
            text_sections.append("\n".join(lines))

    if do_classify:
        try:
            r0 = _check_finite("natal_ramc", float(args.classify[0]))
            r1 = _check_finite("return_ramc", float(args.classify[1]))
            yrs_c = int(args.classify[2])
        except ValueError as exc:
            raise ValueError(f"--classify expects NATAL_RAMC RETURN_RAMC YEARS: {exc}") from None
        rep = classify_revolution_canon(r0, r1, yrs_c)
        out_json["classification"] = rep.to_dict()
        if args.latex:
            lrows = [
                f"{idx} & {latex_escape(sc.canon)} & {latex_escape(sc.tradition)} & "
                f"${sc.expected_excess_per_year_deg:.4f}^\\circ$ & ${sc.predicted_ramc_deg:.2f}^\\circ$ & ${sc.residual_deg:+.3f}^\\circ$"
                for idx, sc in enumerate(rep.rankings, start=1)
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "r l l r r r",
                    "Rank & Canon & Frame & Excess/yr & Pred. RAMC & Residual",
                    lrows,
                    caption=f"Forensic Excess-of-Revolution Classification ($N={yrs_c}$ yr, $\\Delta\\mathrm{{RAMC}}={rep.observed_delta_ramc_deg:.2f}^\\circ$)",
                    label="tab:revolutions-classify",
                )
            )
        else:
            lines = [
                f"Forensic Excess-of-Revolution Classifier — RAMC {rep.natal_ramc_deg:.2f}° -> {rep.return_ramc_deg:.2f}° (Δ={rep.observed_delta_ramc_deg:.2f}°, N={yrs_c} yr)",
                f"  Best canon : {rep.best_canon} ({rep.best_tradition}, |res|={rep.best_abs_residual_deg:.3f}°, aliasing={rep.ambiguous_aliasing})",
                f"  {'Rank':>4s}  {'Canon':22s}  {'Frame':9s}  {'Excess/yr':>10s}  {'Pred RAMC':>10s}  {'Residual':>10s}",
            ]
            for idx, sc in enumerate(rep.rankings, start=1):
                lines.append(
                    f"  {idx:4d}  {sc.canon:22s}  {sc.tradition:9s}  {sc.expected_excess_per_year_deg:9.4f}°  "
                    f"{sc.predicted_ramc_deg:9.2f}°  {sc.residual_deg:+9.3f}°"
                )
            text_sections.append("\n".join(lines))

    if do_profection:
        age_p = _check_finite("profection age", float(args.profection), 0.0)
        natal_lon = _parse_lon_or_number(args.natal_lon)
        asc_val = None if args.asc is None else _parse_lon_or_number(args.asc)
        pr = compute_profection(
            natal_lon,
            age_p,
            asc_deg=asc_val,
            monthly_scheme=args.monthly_scheme,
            daily_scheme=args.daily_scheme,
        )
        out_json["profection"] = pr.to_dict()
        if args.latex:
            layers = (pr.annual, pr.annual_continuous, pr.monthly, pr.daily)
            lrows = [
                f"{latex_escape(ly.level)} & {latex_escape(ly.sign)} & {ly.house} & {latex_escape(ly.lord)} & {latex_lon(ly.lon_deg)}"
                for ly in layers
            ]
            latex_blocks.append(
                _latex_simple_table(
                    "l l r l l",
                    "Layer & Sign & House & Domicile Lord & Longitude",
                    lrows,
                    caption=f"Classical Profections (Natal {format_lon(pr.natal_lon_deg)}, Age {age_p:g} yr)",
                    label="tab:revolutions-profection",
                )
            )
        else:
            lines = [
                f"Classical Profections — Natal {format_lon(pr.natal_lon_deg)} ({pr.natal_sign}, lord {pr.natal_lord}) at age {pr.age_years:g} yr",
                f"  Annual discrete   : {pr.annual.sign:12s} (House {pr.annual.house:2d}, lord {pr.annual.lord:7s}) | {pr.annual.lon_str}",
                f"  Annual continuous : {pr.annual_continuous.sign:12s} (House {pr.annual_continuous.house:2d}, lord {pr.annual_continuous.lord:7s}) | {pr.annual_continuous.lon_str}",
                f"  Monthly ({pr.monthly_scheme:8s}): {pr.monthly.sign:12s} (House {pr.monthly.house:2d}, lord {pr.monthly.lord:7s}) | {pr.monthly.lon_str}",
                f"  Daily   ({pr.daily_scheme:8s}): {pr.daily.sign:12s} (House {pr.daily.house:2d}, lord {pr.daily.lord:7s}) | {pr.daily.lon_str}",
            ]
            text_sections.append("\n".join(lines))

    if do_firdaria:
        age_f = _check_finite("firdaria age", float(args.firdaria), 0.0)
        fd = compute_firdaria(sect=args.sect, age_years=age_f)
        out_json["firdaria"] = fd.to_dict()
        if args.latex:
            lrows = [
                f"{p.index} & {latex_escape(p.lord)} & {p.start_year}--{p.end_year} & {p.duration_years} yr & {len(p.sub_periods)}"
                for p in fd.periods
            ]
            act_note = (
                f"Active at age {age_f:g} yr: major {fd.active.major_lord}, sub {fd.active.sub_lord or 'standalone node'}."
                if fd.active
                else ""
            )
            latex_blocks.append(
                _latex_simple_table(
                    "r l c r r",
                    "\\# & Major Lord & Ages (yr) & Duration & Sub-periods",
                    lrows,
                    caption=f"Persian / Arabic Firdariyya 75-Year Cycle ({fd.scheme})",
                    label="tab:revolutions-firdaria",
                    notes=[latex_escape(act_note)] if act_note else None,
                )
            )
        else:
            act = fd.active
            lines = [
                f"Persian / Arabic Firdariyya (75-yr cycle, scheme={fd.scheme}) — {fd.authority}",
            ]
            if act is not None:
                sub_s = act.sub_lord if act.sub_lord else "none (standalone node)"
                lines.append(
                    f"  Active at age {act.age_years:g} yr (cycle {act.cycle_number}): "
                    f"Major {act.major_lord} ({act.major_start_year:g}–{act.major_end_year:g} yr) | Sub {sub_s}"
                )
            for p in fd.periods:
                lines.append(f"  {p.index}. {p.lord:10s}  ages {p.start_year:2d}–{p.end_year:2d} ({p.duration_years:2d} yr, {len(p.sub_periods)} sub-periods)")
            text_sections.append("\n".join(lines))

    if do_decennials:
        age_d = _check_finite("decennials age", float(args.decennials), 0.0)
        asc_d = None if args.asc is None else _parse_lon_or_number(args.asc)
        if args.planet:
            p_map = {}
            for item in args.planet:
                k, v = _split_kv(item, "PLANET=LON")
                p_map[k] = _parse_lon_or_number(v)
        elif args.date:
            cal = args.calendar.lower()
            y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
            jd_d = julday(y, m, d, h, calendar=cal)
            p_map = {name: st.lon for name, st in all_planets(jd_d).items() if name in SEVEN_CLASSICAL}
        else:
            # Default historical specimen: Hadrian L 76 (AD 76-01-24) attested longitudes
            p_map = {
                "Sun": 308.0,
                "Moon": 301.0,
                "Mercury": 312.0,
                "Venus": 342.0,
                "Mars": 316.0,
                "Jupiter": 317.0,
                "Saturn": 286.0,
            }
        vd = compute_valens_decennials(
            p_map,
            starter=args.starter,
            asc_deg=asc_d,
            year_basis=args.year_basis,
            age_years=age_d,
        )
        out_json["decennials"] = vd.to_dict()
        if args.latex:
            lrows = [
                f"{gp.index} & {latex_escape(gp.general_lord)} & {gp.minor_months} m & "
                f"{gp.start_months}--{gp.end_months} m & ${gp.duration_days:.1f}$ d"
                for gp in vd.periods
            ]
            act_n = (
                f"Active at age {age_d:g} yr: {vd.active.general_lord} / {vd.active.sub_lord} / {vd.active.sub_sub_lord}."
                if vd.active
                else ""
            )
            latex_blocks.append(
                _latex_simple_table(
                    "r l r c r",
                    "\\# & General Lord & Minor Years & Months & Days",
                    lrows,
                    caption=f"Vettius Valens 129-Month Decennials (Starter: {vd.starter}, Basis: {vd.year_basis})",
                    label="tab:revolutions-decennials",
                    notes=[latex_escape(act_n)] if act_n else None,
                )
            )
        else:
            lines = [
                f"Vettius Valens 129-Month Decennials — starter={vd.starter}, basis={vd.year_basis} ({vd.general_period_days:.2f} d/period)",
                f"  Zodiacal order : {' -> '.join(vd.zodiacal_sequence)}",
            ]
            if vd.active is not None:
                a = vd.active
                lines.append(
                    f"  Active at age {a.age_years:g} yr ({a.age_days:.1f} d, cycle {a.cycle_number}): "
                    f"L1 {a.general_lord} / L2 {a.sub_lord} / L3 {a.sub_sub_lord}"
                )
            for gp in vd.periods:
                lines.append(f"  {gp.index}. {gp.general_lord:8s}  months {gp.start_months:3d}–{gp.end_months:3d} ({gp.duration_days:.1f} d, minor={gp.minor_months}m)")
            text_sections.append("\n".join(lines))

    if args.json:
        _emit_json(_sanitize_json(out_json))
        return 0
    if args.latex:
        print("\n".join(latex_blocks), end="")
        return 0
    print("\n\n".join(text_sections))
    return 0


def build_parser() -> argparse.ArgumentParser:
    json_parent = argparse.ArgumentParser(add_help=False)
    json_parent.add_argument(
        "--json",
        action="store_true",
        dest="json_sub",
        default=False,
        help="Emit machine-readable JSON output.",
    )

    p = argparse.ArgumentParser(
        prog="sidera",
        description="Computational verification and forensic tools for pre-modern horoscopes and astral tables.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument(
        "--json",
        action="store_true",
        dest="json_root",
        default=False,
        help="Emit machine-readable JSON output.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    g = sub.add_parser(
        "geometry",
        aliases=["asc-mc"],
        parents=[json_parent],
        help="Solve implied latitude and climes from manuscript (ASC, MC).",
    )
    g.add_argument("--asc", required=True, help="Ascendant longitude, e.g. '27° Libra 54′' or '27°54′ Libra'")
    g.add_argument("--mc", required=True, help="Midheaven longitude, e.g. '24° Cancer 47′'")
    g.add_argument("--year", type=float, default=800.0, help="Historical year for obliquity (default 800)")
    g.add_argument("--obliquity", type=float, default=None, help="Explicit obliquity in degrees")
    g.set_defaults(func=_cmd_geometry)

    c = sub.add_parser(
        "chain",
        parents=[json_parent],
        help="Audit a multi-year Ascendant sequence for excess of revolution.",
    )
    c.add_argument("entry", nargs="+", help="Pairs of YEAR=LON, e.g. \"940=5° Gemini 30'\" \"941=17° Leo\" \"942=20° Scorpio 46'\"")
    c.add_argument("--lat", type=float, default=33.31, help="Geographic latitude in degrees (default 33.31 Baghdad)")
    c.add_argument("--model", default="sasanian_zij_al_shah", choices=tuple(EXCESS_YEAR_MODELS), help="Year-length model")
    c.add_argument("--obliquity", type=float, default=None, help="Explicit obliquity in degrees")
    c.set_defaults(func=_cmd_chain)

    d = sub.add_parser(
        "date",
        parents=[json_parent],
        help="Date an undated manuscript horoscope across centuries from planetary longitudes.",
    )
    d.add_argument("--years", default="500:1100", help="Search window START:END (astronomical years, default 500:1100)")
    d.add_argument("--zodiac", default="auto", choices=("auto", "sassanian", "tropical"), help="Zodiac frame (default: auto tests both)")
    d.add_argument("--sun", default=None)
    d.add_argument("--moon", default=None)
    d.add_argument("--mercury", default=None)
    d.add_argument("--venus", default=None)
    d.add_argument("--mars", default=None)
    d.add_argument("--jupiter", default=None)
    d.add_argument("--saturn", default=None)
    d.add_argument("--node", default=None)
    d.add_argument("--top", type=int, default=5)
    d.set_defaults(func=_cmd_date)

    rc = sub.add_parser(
        "reconstruct",
        parents=[json_parent],
        help="Pin a chart in a known year by its Moon longitude and check planetary residuals.",
    )
    rc.add_argument("--year", type=int, required=True)
    rc.add_argument("--moon", required=True)
    rc.add_argument("--planet", nargs="*", help="Optional PLANET=LON pairs, e.g. Jupiter='13° Sgr 07′'")
    rc.add_argument("--month", type=int, default=None)
    rc.add_argument("--day", type=int, default=None)
    rc.add_argument("--zodiac", default="sassanian", choices=("sassanian", "tropical", "fagan_bradley"))
    rc.set_defaults(func=_cmd_reconstruct)

    a = sub.add_parser(
        "abjad",
        parents=[json_parent],
        help="Show Arabic Abjad encoding and attested paleographic slips for 0..59.",
    )
    a.add_argument("value", type=int, help="Integer in 0..59")
    a.add_argument("--max-val", type=int, default=59, help="Upper bound (29 for sign degrees, 59 for minutes)")
    a.set_defaults(func=_cmd_abjad)

    s = sub.add_parser(
        "stack",
        parents=[json_parent],
        help="Compute 4-tier Persian Mundane Stack (Shift/Sixty/Twenty/Ingress).",
    )
    s.add_argument("--year", type=int, required=True)
    s.add_argument("--lat", type=float, required=True)
    s.add_argument("--lon", type=float, required=True)
    s.add_argument("--model", default="meeus_mean", choices=("meeus_mean", "linear_1901", "true"))
    s.add_argument("--zodiac", default="tropical", choices=("tropical", "sassanian"))
    s.add_argument("--ingress-rule", default="before", choices=("before", "calendar"))
    s.set_defaults(func=_cmd_stack)

    ca = sub.add_parser(
        "compare-appa",
        aliases=["conjunctions"],
        parents=[json_parent],
        help="Compare 122-row constant-rate 1901 linear series against Meeus Table 31.A, or list Saturn-Jupiter conjunctions.",
    )
    ca.add_argument("--mode", default="compare", choices=("compare", "meeus", "linear", "true"))
    ca.add_argument("--start-year", type=int, default=None)
    ca.add_argument("--end-year", type=int, default=None)
    ca.add_argument("--zodiac", default="tropical", choices=("tropical", "sassanian", "fagan_bradley"))
    ca.set_defaults(func=_cmd_compare_appa)

    b = sub.add_parser(
        "band",
        parents=[json_parent],
        help="Show Aries ingress rising signs and pivot planets across capitals.",
    )
    b.add_argument("--year", type=int, required=True)
    b.add_argument("--zodiac", default="tropical", choices=("tropical", "sassanian"))
    b.add_argument("--sign", default=None, help="Filter to capitals with this rising sign")
    b.set_defaults(func=_cmd_band)

    er = sub.add_parser(
        "eras",
        aliases=["era"],
        parents=[json_parent],
        help="Convert a historical date into Julian, Gregorian, Nabonassar, Philip, Alexandrian, and Yazdijird eras.",
    )
    er.add_argument("--date", required=True, help="YYYY-MM-DD (or -YYYY-MM-DD for astronomical BC)")
    er.add_argument("--time", default="12:00", help="HH:MM UT (default 12:00)")
    er.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    er.set_defaults(func=_cmd_eras)

    alm = sub.add_parser(
        "almagest",
        parents=[json_parent],
        help="Compute exact analytical Ptolemy Almagest (AD 150) 7-planet longitudes.",
    )
    alm.add_argument("--date", required=True, help="YYYY-MM-DD (or -YYYY-MM-DD for astronomical BC)")
    alm.add_argument("--time", default="12:00", help="HH:MM UT (default 12:00)")
    alm.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    alm.add_argument("--compare-sky", action="store_true", help="Compare Almagest positions side-by-side with Swiss Ephemeris")
    alm.set_defaults(func=_cmd_almagest)

    pal = sub.add_parser(
        "paleography",
        parents=[json_parent],
        help="Explore Greek Milesian, Medieval Latin Roman, or Arabic Abjad scribal slips (0..59).",
    )
    pal.add_argument("value", type=int, help="Integer in 0..59")
    pal.add_argument("--script", default="greek", choices=("greek", "latin", "arabic"))
    pal.add_argument("--max-val", type=int, default=59)
    pal.set_defaults(func=_cmd_paleography)

    ah = sub.add_parser(
        "audit-horoscope",
        aliases=["verify-chart"],
        parents=[json_parent],
        help="Audit an ancient Greek, Arabic, or Medieval Latin horoscope against sky, Almagest, and sidereal norms.",
    )
    ah.add_argument("--preset", choices=tuple(sorted(BENCHMARK_HOROSCOPES)), default=None)
    ah.add_argument("--date", default=None, help="YYYY-MM-DD (astronomical year)")
    ah.add_argument("--time", default="12:00", help="HH:MM UT")
    ah.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    ah.add_argument("--script", default="greek", choices=("greek", "latin", "arabic"))
    ah.add_argument("--asc", default=None)
    ah.add_argument("--mc", default=None)
    ah.add_argument("--obliquity", type=float, default=None)
    ah.add_argument("--label", default=None)
    ah.add_argument("--planet", nargs="*", help="PLANET=LON pairs, e.g. Sun='8° Aquarius' Moon='1° Aquarius'")
    ah.add_argument("--latex", action="store_true", help="Emit a LaTeX critical-apparatus table")
    ah.set_defaults(func=_cmd_audit_horoscope)

    bd = sub.add_parser(
        "bounds",
        parents=[json_parent],
        help="Inspect Egyptian, Ptolemaic, and Chaldean bounds plus domicile and triplicity lords.",
    )
    bd.add_argument("lon", nargs="?", default=None, help="Ecliptic longitude, e.g. \"19° Aries 00'\"")
    bd.add_argument("--lon", dest="lon_opt", default=None, help="Alternative flag for ecliptic longitude")
    bd.add_argument("--system", default="all", choices=("all", "egyptian", "ptolemaic", "chaldean"))
    bd.add_argument("--sect", default="day", choices=("day", "night"), help="Chart sect (selects diurnal/nocturnal Chaldean bounds and triplicity order)")
    bd.set_defaults(func=_cmd_bounds)

    hs = sub.add_parser(
        "houses",
        parents=[json_parent],
        help="Compute historical 12-cusp houses or forensically identify which house system produced manuscript cusps.",
    )
    hs.add_argument("--ramc", type=float, default=None, help="RAMC in degrees")
    hs.add_argument("--lat", type=float, default=None, help="Geographic latitude in degrees")
    hs.add_argument("--asc", default=None, help="Ascendant longitude (alternative to --ramc/--lat)")
    hs.add_argument("--mc", default=None, help="Midheaven longitude (alternative to --ramc/--lat)")
    hs.add_argument("--obliquity", type=float, default=23.5, help="Ecliptic obliquity in degrees (default 23.5)")
    hs.add_argument("--system", default="regiomontanus", choices=tuple(s.value for s in HouseSystem))
    hs.add_argument("--identify", action="store_true", help="Rank all 8 historical house systems against --cusp or --benchmark")
    hs.add_argument("--benchmark", choices=tuple(sorted(HOUSE_BENCHMARKS)), default=None)
    hs.add_argument("--cusp", nargs="*", help="Manuscript house cusps as H=LON pairs, e.g. 1='24°14′ Vir' 10='22°40′ Gem'")
    hs.add_argument("--latex", action="store_true", help="Emit a LaTeX table of house cusps or system rankings")
    hs.set_defaults(func=_cmd_houses)

    zj = sub.add_parser(
        "zij",
        parents=[json_parent],
        help="Compute historical zij solar positions, compare 6 zij traditions, convert DISHAS sexagesimals, or print Byzantine-Persian glossary.",
    )
    zj.add_argument("--date", default=None, help="YYYY-MM-DD (or -YYYY-MM-DD for astronomical BC)")
    zj.add_argument("--time", default="12:00", help="HH:MM UT (default 12:00)")
    zj.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    zj.add_argument("--model", default="ptolemy_almagest", choices=tuple(sorted(ZIJ_MODELS)))
    zj.add_argument("--compare", action="store_true", help="Compare all 6 historical zij models side-by-side against Swiss Ephemeris")
    zj.add_argument("--sexag", default=None, help="Convert DISHAS sexagesimal (e.g. '0;59,8,19,36') or decimal number")
    zj.add_argument("--glossary", action="store_true", help="Print the 20-term Byzantine Greek / Perso-Arabic zij column glossary (Bardi 2018)")
    zj.set_defaults(func=_cmd_zij)

    dr = sub.add_parser(
        "directions",
        parents=[json_parent],
        help="Compute spherical Primary Directions, rapt parallels, circumambulation through bounds, or run historical benchmarks.",
    )
    dr.add_argument(
        "--benchmark",
        choices=("all",) + tuple(b.bench_id for b in PD_BENCHMARKS),
        default=None,
        help="Run 'all' or one named benchmark from PD_BENCHMARKS (Balbillus, Regiomontanus, Morin, Partridge)",
    )
    dr.add_argument("--date", default=None, help="YYYY-MM-DD (or -YYYY-MM-DD for astronomical BC)")
    dr.add_argument("--time", default="12:00", help="HH:MM[:SS] UT (default 12:00)")
    dr.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    dr.add_argument("--lat", type=float, default=None, help="Geographic latitude in degrees (-89.9..89.9)")
    dr.add_argument("--lon", type=float, default=None, help="Geographic longitude in degrees (east positive)")
    dr.add_argument("--obliquity", type=float, default=None, help="Explicit ecliptic obliquity in degrees")
    dr.add_argument(
        "--pole",
        default="semi_arc",
        choices=tuple(s.value for s in PoleSystem),
        help="Primary-direction pole system (default semi_arc)",
    )
    dr.add_argument(
        "--motion",
        default="direct",
        choices=tuple(m.value for m in DirectionMotion),
        help="Direction motion (default direct)",
    )
    dr.add_argument(
        "--ray-mode",
        default="body_lat_zero_rays",
        choices=tuple(r.value for r in RayLatMode),
        help="Aspect-ray latitude convention (default body_lat_zero_rays)",
    )
    dr.add_argument(
        "--key",
        default="naibod",
        choices=tuple(k.value for k in TimeKey),
        help="Time key converting equatorial arc to years (default naibod)",
    )
    dr.add_argument("--custom-key-rate", type=float, default=None, help="Degrees per year when --key custom is chosen")
    dr.add_argument("--rapt", action="store_true", help="Compute rapt parallels and contraparallels instead of pair scans")
    dr.add_argument(
        "--bounds",
        choices=("egyptian", "ptolemaic", "chaldean"),
        default=None,
        help="Circumambulate the first significator (default ASC) through the specified bound system",
    )
    dr.add_argument(
        "--twilight",
        action="store_true",
        help="Compute Placidian Crepusculine / Parallel-of-Twilight primary direction arcs",
    )
    dr.add_argument(
        "--twilight-depression",
        type=float,
        default=18.0,
        help="Twilight depression angle in degrees below horizon for --twilight (default 18.0)",
    )
    dr.add_argument(
        "--twilight-mode",
        default="auto",
        choices=("auto", "twilight_parallel", "obscure", "horizon_parallel"),
        help="Crepusculine regime for --twilight (default auto)",
    )
    dr.add_argument("--sig", nargs="*", help="Significators (default: ASC MC Sun Moon; or sub-horizon planets for --twilight)")
    dr.add_argument("--prom", nargs="*", help="Promissors (default: seven classical planets)")
    dr.add_argument("--max-arc", type=float, default=90.0, help="Maximum equatorial arc in degrees (default 90)")
    dr.add_argument("--top", type=int, default=25, help="Maximum hits shown in text output (default 25)")
    dr.add_argument("--latex", action="store_true", help="Emit a LaTeX table of primary directions")
    dr.set_defaults(func=_cmd_directions)

    ph = sub.add_parser(
        "phasis",
        parents=[json_parent],
        help="Compute fixed-star heliacal phases, bright-star parans, 30-star Almagest/J2000 catalogue, or Babylonian Goal-Year audits.",
    )
    ph.add_argument("--date", default=None, help="YYYY-MM-DD (or -YYYY-MM-DD for astronomical BC)")
    ph.add_argument("--time", default="12:00", help="HH:MM[:SS] UT (default 12:00)")
    ph.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    ph.add_argument("--lat", type=float, default=None, help="Observer geographic latitude in degrees")
    ph.add_argument("--lon", type=float, default=None, help="Observer geographic longitude in degrees (east positive)")
    ph.add_argument("--obliquity", type=float, default=None, help="Explicit obliquity in degrees (for --parans)")
    ph.add_argument("--orb", type=float, default=1.0, help="RAMC orb in degrees for --parans (default 1.0)")
    ph.add_argument("--star", default=None, help="Filter to a single star (or classical planet for heliacal visibility)")
    ph.add_argument("--arcus-visionis", type=float, default=None, help="Override arcus visionis threshold in degrees")
    ph.add_argument("--year-scan", action="store_true", help="Scan the full calendar year of --date for heliacal phase transitions")
    ph.add_argument("--parans", action="store_true", help="Find bright-star paranatellonta (parans) with the 7 classical planets")
    ph.add_argument("--stars", action="store_true", help="Display the 30-star Almagest/J2000 bright-star catalogue")
    ph.add_argument("--goal-year", default=None, metavar="BODY", help="Audit Babylonian Goal-Year return(s) for BODY (Saturn, Jupiter, Mars, Venus, Mercury, Moon, or all)")
    ph.set_defaults(func=_cmd_phasis)

    ct = sub.add_parser(
        "courts",
        parents=[json_parent],
        help="Compute seasonal/planetary hours, Galenic medical decumbiture critical days, or cosmological sphere & comet parallax tests.",
    )
    ct.add_argument("--hours", action="store_true", help="Compute seasonal (unequal) and Chaldean planetary hours")
    ct.add_argument("--table", action="store_true", help="Include the full 24-hour planetary-day table with --hours")
    ct.add_argument("--decumbiture", action="store_true", help="Compute Galenic critici dies (critical days) from illness onset")
    ct.add_argument("--cosmology", action="store_true", help="Compare Ptolemaic nested spheres, Copernican AU radii, Tychonic intersection, and stellar parallax")
    ct.add_argument("--comet-parallax", type=float, default=None, metavar="ARCMIN", help="Test horizontal parallax in arcminutes against Ptolemy's lunar and planetary shells")
    ct.add_argument("--exact-parallax", action="store_true", help="Treat --comet-parallax as an exact measurement instead of an upper bound")
    ct.add_argument("--stellar-parallax-limit", type=float, default=1.0, help="Annual stellar parallax upper limit in arcminutes for --cosmology (default 1.0)")
    ct.add_argument("--date", default=None, help="YYYY-MM-DD (or -YYYY-MM-DD for astronomical BC)")
    ct.add_argument("--time", default="12:00", help="HH:MM[:SS] clock time (default 12:00)")
    ct.add_argument("--time-scale", default="lmt", choices=("lmt", "ut"), help="Interpret --time as local mean time (lmt, default) or UT (ut)")
    ct.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    ct.add_argument("--lat", type=float, default=None, help="Observer geographic latitude in degrees")
    ct.add_argument("--lon", type=float, default=None, help="Observer geographic longitude in degrees (east positive)")
    ct.add_argument("--orb", type=float, default=6.0, help="Lunar aspect orb in degrees for --decumbiture (default 6.0)")
    ct.set_defaults(func=_cmd_courts)

    ec = sub.add_parser(
        "ephem-compare",
        parents=[json_parent],
        help="Compare 7 planets + Lunar Node across all 8 engines (Almagest, Handy Tables, al-Battani, Toledan, Alfonsine 1483, Prutenic 1551, Rudolphine 1627, Swiss/Modern), classify ephemeris traditions, or run Kepler's Mars vicarious proof.",
    )
    ec.add_argument("--date", default=None, help="YYYY-MM-DD (or -YYYY-MM-DD for astronomical BC)")
    ec.add_argument("--time", default="12:00", help="HH:MM[:SS] UT (default 12:00)")
    ec.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    ec.add_argument(
        "--latitudes",
        action="store_true",
        help="Print side-by-side ecliptic latitudes (Almagest Book XIII vs. Handy Tables Δβ, al-Battani, Toledan, Alfonsine, Prutenic, Rudolphine, and Swiss)",
    )
    ec.add_argument(
        "--radix-mode",
        default="parisian_1483",
        choices=("parisian_1483", "reconstructed_1252"),
        help="Alfonsine radix set: authentic Ratdolt 1483 Parisian (default) or legacy Toledo-1252 comparison",
    )
    ec.add_argument(
        "--alfonsine-eras",
        action="store_true",
        help="Print 1483 Ratdolt Toledo epoch radices and cross-era ΔJD × daily_rate == Δradix proof across all 17 tables",
    )
    ec.add_argument(
        "--mars-vicarious",
        nargs="?",
        const="45.0",
        default=None,
        metavar="M_DEG",
        help="Run Kepler's Astronomia Nova (1609) Mars circular vicarious-vs-ellipse ~8' octant proof (default M=45° + full octant sweep)",
    )
    ec.add_argument(
        "--classify",
        nargs="?",
        const="__auto__",
        default=None,
        metavar="JSON_OR_ID",
        help="Classify observed planetary longitudes across all 8 engines (inline JSON object, JSON file path, corpus chart ID, or paired with --chart-id)",
    )
    ec.add_argument(
        "--chart-id",
        default=None,
        metavar="ID",
        help="Corpus chart ID whose date and observed planetary longitudes to compare and classify",
    )
    ec.add_argument("--latex", action="store_true", help="Emit balanced LaTeX table")
    ec.set_defaults(func=_cmd_ephem_compare)

    cp = sub.add_parser(
        "corpus",
        parents=[json_parent],
        help="Inspect, verify, classify, and export Sidera's 125-chart schema-validated Open Historical Horoscope Corpus (LaTeX, DISHAS JSON, CSV).",
    )
    cp.add_argument("--list", action="store_true", help="List records in the open historical horoscope corpus")
    cp.add_argument("--tradition", choices=TRADITIONS, default=None, help="Filter corpus records by tradition")
    cp.add_argument("--category", choices=CATEGORIES, default=None, help="Filter corpus records by category")
    cp.add_argument("--show", default=None, metavar="ID", help="Display one corpus record and its verification summary")
    cp.add_argument("--verify-all", action="store_true", help="Run schema, astronomical, house, ephemeris, and paleographic verification across all corpus charts")
    cp.add_argument("--ephem-summary", action="store_true", help="Report 8-engine ephemeris-tradition and house-canon breakdown across the corpus")
    cp.add_argument("--export-latex", default=None, metavar="ID", help="Emit LaTeX critical-apparatus table(s) for chart ID")
    cp.add_argument(
        "--export-dishas",
        nargs="?",
        const="__all__",
        default=None,
        metavar="ID",
        help="Emit DISHAS-style JSON table for the corpus (or for one chart ID)",
    )
    cp.add_argument("--export-csv", action="store_true", help="Emit the corpus as a CSV table")
    cp.add_argument("--latex", action="store_true", help="Emit balanced LaTeX tables with --ephem-summary")
    cp.set_defaults(func=_cmd_corpus)

    sp_p = sub.add_parser(
        "sphaera",
        parents=[json_parent],
        help="Compute Sacrobosco's 7 climata, Almagest II.6 39 parallels, Noteworthy Cities, meridian offsets, longitude stretch, gnomon shadows, and Meteoroscope rings.",
    )
    sp_p.add_argument("--lat", type=float, default=None, help="Geographic latitude in degrees (-90..90)")
    sp_p.add_argument("--daylight", type=float, default=None, help="Longest daylight in hours (12..24) to invert to latitude")
    sp_p.add_argument("--climes", action="store_true", help="Display Sacrobosco's 7 canonical climata (default if no action flag given)")
    sp_p.add_argument("--parallels", action="store_true", help="Display Ptolemy's Almagest II.6 sequence of 39 parallels")
    sp_p.add_argument("--cities", action="store_true", help="List the 40 curated historical Noteworthy Cities")
    sp_p.add_argument("--city-offset", nargs=2, metavar=("CITY_A", "CITY_B"), default=None, help="Compute historical and modern meridian noon offset between two cities")
    sp_p.add_argument("--stretch", action="store_true", help="Run OLS regression quantifying Ptolemy's ~1.4x Mediterranean longitude stretch")
    sp_p.add_argument("--anchor", default="Alexandria", help="Reference city for --stretch (default Alexandria)")
    sp_p.add_argument("--include-india", action="store_true", help="Include distant eastern cities in --stretch regression")
    sp_p.add_argument("--gnomon", type=float, default=None, metavar="ALT", help="Compute umbra recta and umbra versa for solar altitude ALT (degrees)")
    sp_p.add_argument("--gnomon-parts", type=float, default=12.0, help="Gnomon length in parts/digits for --gnomon (default 12.0)")
    sp_p.add_argument("--meteoroscope", type=float, default=None, metavar="LON", help="Solve Ptolemy's 9-ring Meteoroscope for ecliptic longitude LON (degrees)")
    sp_p.add_argument("--ecl-lat", type=float, default=0.0, help="Ecliptic latitude β in degrees for --meteoroscope (default 0.0)")
    sp_p.add_argument("--lst", type=float, default=None, help="Local sidereal time in degrees for --meteoroscope")
    sp_p.add_argument("--grad-arcmin", type=float, default=10.0, help="Ring graduation step in arcminutes for --meteoroscope (default 10.0)")
    sp_p.add_argument("--obliquity", type=float, default=None, help="Override ecliptic obliquity in degrees")
    sp_p.add_argument("--latex", action="store_true", help="Emit balanced LaTeX table(s)")
    sp_p.set_defaults(func=_cmd_sphaera)

    bb = sub.add_parser(
        "babylonian",
        parents=[json_parent],
        help="Compute exact Fraction-backed Babylonian System A/B arithmetic astronomy, rising-time anaphora (360 US), x12/x13 dodekatemoria, and Normal Stars.",
    )
    bb.add_argument(
        "--rising-times",
        nargs="?",
        const="babylon_system_a",
        default=None,
        metavar="SCHEME",
        choices=("all",) + tuple(BABYLONIAN_RISING_SCHEMES),
        help="Display anaphora rising-time scheme (default babylon_system_a; or 'all')",
    )
    bb.add_argument("--sun-lon", default=None, help="Sun longitude (for ascendant_from_anaphora with --rising-times)")
    bb.add_argument("--hours-since-sunrise", type=float, default=None, help="Hours since sunrise (for ascendant_from_anaphora)")
    bb.add_argument("--dodekatemoria", default=None, metavar="LON", help="Compute exact x12 and x13 dodekatemoria for longitude LON")
    bb.add_argument("--target", default=None, metavar="LON2", help="Observed target longitude to discriminate x12 vs x13 dodekatemoria")
    bb.add_argument(
        "--zigzag",
        nargs="?",
        const="lunar_b_velocity",
        default=None,
        metavar="SPEC",
        help="Generate exact System B zigzag series (solar_b_velocity, lunar_b_velocity, lunar_a_velocity, babylon_daylight_schematic, or 'custom')",
    )
    bb.add_argument("--z-min", default=None, help="Custom zigzag minimum m (sexagesimal or decimal)")
    bb.add_argument("--z-max", default=None, help="Custom zigzag maximum M (sexagesimal or decimal)")
    bb.add_argument("--z-step", default=None, help="Custom zigzag step d (sexagesimal or decimal)")
    bb.add_argument("--v0", default=None, help="Starting zigzag value (default spec minimum m)")
    bb.add_argument("--direction", type=int, default=1, choices=(-1, 1), help="Initial zigzag direction (+1 ascending or -1 descending)")
    bb.add_argument("--system-a-sun", action="store_true", help="Compute exact Babylonian System A Solar Column B step series (P = 12;22,8)")
    bb.add_argument(
        "--system-a",
        nargs="?",
        const="solar_column_b",
        default=None,
        metavar="MODEL",
        choices=tuple(SYSTEM_A_MODELS),
        help="Compute exact Babylonian System A synodic step series for MODEL",
    )
    bb.add_argument("--lon0", default=None, help="Starting ecliptic longitude for System A series (default 0)")
    bb.add_argument("--steps", type=int, default=12, help="Number of series steps for --zigzag or --system-a (default 12)")
    bb.add_argument("--regular", type=int, default=None, metavar="N", help="Check base-60 regularity of integer N and compute its exact reciprocal")
    bb.add_argument("--normal-stars", action="store_true", help="List the 31 canonical Babylonian Diary Normal Stars")
    bb.add_argument("--latex", action="store_true", help="Emit balanced LaTeX table(s)")
    bb.set_defaults(func=_cmd_babylonian)

    ta = sub.add_parser(
        "table-audit",
        parents=[json_parent],
        help="Audit a manuscript astronomical table (CSV, DISHAS/plain JSON, inline rows, or preset) via finite differences + LNEC or System B zigzag + LaTeX apparatus.",
    )
    ta.add_argument("--file", default=None, help="Path to CSV or JSON (DISHAS or row list) table file")
    ta.add_argument("--row", nargs="+", default=None, metavar="ARG=VAL", help="Inline rows as ARG=VAL (e.g. 6=2;23 12=4;45 ...)")
    ta.add_argument("--entries", default=None, help="Pipe- or space-separated inline entries (e.g. '11;05,05|11;41,05|...')")
    ta.add_argument("--preset", choices=tuple(_TABLE_AUDIT_PRESETS), default=None, help="Built-in manuscript table preset (default almagest_declination if no input given)")
    ta.add_argument("--mode", default="auto", choices=("auto", "declination", "zigzag", "differences"), help="Audit model (default auto)")
    ta.add_argument("--outlier-arcmin", type=float, default=2.0, help="Outlier threshold in arcminutes (default 2.0)")
    ta.add_argument("--caption", default=None, help="Custom LaTeX table caption")
    ta.add_argument("--label", default=None, help="Custom LaTeX table label")
    ta.add_argument("--latex", action="store_true", help="Emit balanced booktabs LaTeX critical-apparatus table with dagger outlier markers")
    ta.set_defaults(func=_cmd_table_audit)

    mc = sub.add_parser(
        "mercator",
        parents=[json_parent],
        help="Compute Planisphaerium stereographic astrolabe plates, Mercator loxodromes, Wright (1599) meridional parts, and Mercator (1569) Chronologia eclipses.",
    )
    mc.add_argument("--astrolabe", type=float, default=None, metavar="LAT", help="Compute stereographic planispheric astrolabe plate geometry for latitude LAT (degrees)")
    mc.add_argument("--equator-radius", type=float, default=100.0, help="Astrolabe equator radius R_eq (default 100.0)")
    mc.add_argument("--obliquity", type=float, default=23.5, help="Ecliptic obliquity in degrees for --astrolabe (default 23.5)")
    mc.add_argument("--loxodrome", nargs=4, type=float, default=None, metavar=("LAT1", "LON1", "LAT2", "LON2"), help="Compare Mercator rhumb-line loxodrome vs. great-circle orthodrome")
    mc.add_argument("--wright", type=float, default=None, metavar="LAT", help="Compute Mercator isometric latitude and Edward Wright (1599) secant-sum meridional parts up to LAT")
    mc.add_argument("--step-arcmin", type=float, default=1.0, help="Secant summation step in arcminutes for --wright (default 1.0)")
    mc.add_argument("--eclipses", action="store_true", help="Audit all 10 Mercator (1569) Chronologia & Almagest historical eclipse benchmarks (default if no action flag given)")
    mc.add_argument("--eclipse", default=None, metavar="ID_OR_JD", help="Audit one Chronologia benchmark ID (e.g. mardokempados_721bc) or approximate Julian Day")
    mc.add_argument("--kind", default="lunar", choices=("lunar", "solar"), help="Eclipse kind when --eclipse is a numeric JD (default lunar)")
    mc.add_argument("--observer-lat", type=float, default=31.20, help="Observer latitude in degrees for numeric JD --eclipse (default Alexandria 31.20)")
    mc.add_argument("--observer-lon", type=float, default=29.92, help="Observer longitude in degrees for numeric JD --eclipse (default Alexandria 29.92)")
    mc.add_argument("--latex", action="store_true", help="Emit balanced LaTeX table(s)")
    mc.set_defaults(func=_cmd_mercator)

    ia = sub.add_parser(
        "iatro",
        parents=[json_parent],
        help="Compute Magini (1607) anomalistic Dies Critici, al-Kindi 2^k compound degrees, Jabirian 1:3:5:8=17 mizan al-huruf, and classical melothesia/phlebotomia.",
    )
    ia.add_argument("--dies-critici", default=None, metavar="DATE", help="Compute Magini (1607) 16-station anomalistic lunar Dies Critici from onset YYYY-MM-DD (or -YYYY-MM-DD)")
    ia.add_argument("--date", default=None, help="Alias date YYYY-MM-DD for --phlebotomy")
    ia.add_argument("--time", default="12:00", help="Onset clock time HH:MM[:SS] (default 12:00)")
    ia.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    ia.add_argument("--tz", type=float, default=0.0, help="Local timezone offset in hours from UT (default 0.0)")
    ia.add_argument("--orb", type=float, default=6.0, help="Lunar aspect orb in degrees (default 6.0)")
    ia.add_argument("--perigee-apogee", action="store_true", help="Compare Magini's 1606 perigee vs. 1553 apogee Day-7 & Day-14 crisis shift")
    ia.add_argument("--benchmarks", action="store_true", help="Verify all 4 printed Magini (1607) decumbiture benchmarks")
    ia.add_argument("--alkindi", nargs=2, type=float, default=None, metavar=("HOT", "COLD"), help="Compute al-Kindi 2^k geometric pharmacological degree from HOT and COLD parts")
    ia.add_argument("--mizan", default=None, metavar="ARABIC_WORD", help="Compute Jabirian 1:3:5:8=17 mizan al-huruf elemental balance for an Arabic word")
    ia.add_argument("--scheme", default="kraus", choices=tuple(JABIR_SCHEMES), help="Elemental letter-assignment scheme for --mizan (default kraus)")
    ia.add_argument("--keep-al", action="store_true", help="Retain Arabic definite article al- in --mizan analysis")
    ia.add_argument("--melothesia", default=None, metavar="LON", help="Look up classical zodiacal melothesia by ecliptic longitude or zodiac sign")
    ia.add_argument("--phlebotomy", default=None, metavar="BODY_PART", help="Run classical lunar-sign & malefic aspect phlebotomia safety audit for BODY_PART")
    ia.add_argument("--latex", action="store_true", help="Emit balanced LaTeX table(s)")
    ia.set_defaults(func=_cmd_iatro)

    bi = sub.add_parser(
        "bianchini",
        parents=[json_parent],
        help="Compute Giovanni Bianchini (1495) precession/obliquity, planetary rays cum latitudine, double-entry radiatio tables, 2-D Δ²_xy table forensics, and Ferrara benchmarks.",
    )
    bi.add_argument("--ray", nargs=3, default=None, metavar=("LON", "LAT", "ASPECT"), help="Compute Bianchini cosine-law ray and exact spherical ecliptic intersection for planet (LON, LAT) and ASPECT deg")
    bi.add_argument("--table", type=float, default=None, metavar="ASPECT", help="Generate Bianchini double-entry radiatio table for ASPECT deg and report bilinear accuracy")
    bi.add_argument("--lon-step", type=float, default=10.0, help="Longitude step in degrees for --table (default 10.0)")
    bi.add_argument("--lat-step", type=float, default=1.0, help="Latitude step in degrees for --table (default 1.0)")
    bi.add_argument("--mode", default="bianchini_meridian_shift", choices=("bianchini_meridian_shift", "bianchini_ra_shift", "bianchini_oa_shift", "great_circle_ecliptic_shift"), help="Table quantity mode for --table")
    bi.add_argument("--obliquity", type=float, default=BIANCHINI_OBLIQUITY_ALFONSINE_DEG, help="Ecliptic obliquity in degrees (default Almeon/Alfonsine 23°33′30″)")
    bi.add_argument("--phi", type=float, default=None, help="Optional geographic latitude φ in degrees for oblique-ascension ray shifts")
    bi.add_argument("--audit-2d", nargs="?", const="__preset_1495__", default=None, metavar="FILE", help="Run 2-D mixed partial finite-difference (Δ²_xy) forensic audit on a CSV/JSON matrix file (or built-in 1495 Tabula proportionum preset)")
    bi.add_argument("--ferrara", action="store_true", help="Verify all 4 Giovanni Bianchini (1495) Ferrara court benchmarks (default if no action flag given)")
    bi.add_argument("--precession", type=float, default=None, metavar="YEAR", help="Compute Bianchini (1495) 8th-sphere precession, trepidation, and variable obliquity at Julian YEAR")
    bi.add_argument("--latex", action="store_true", help="Emit balanced LaTeX table(s)")
    bi.set_defaults(func=_cmd_bianchini)

    bg = sub.add_parser(
        "bruno-galileo",
        parents=[json_parent],
        help="Compute Galileo (1610) Medicean satellite elongations & lunar mountain height, Bruno (1591) exoplanet visibility, Tycho giant-star paradox, and Tusi-couple libration.",
    )
    bg.add_argument("--medicean", default=None, metavar="DATE", help="Compute Galilean (Medicean) satellite East/West elongations on YYYY-MM-DD (or -YYYY-MM-DD)")
    bg.add_argument("--time", default="18:00", help="Observation time HH:MM[:SS] UT for --medicean (default 18:00)")
    bg.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    bg.add_argument("--delta-t", type=float, default=0.0, help="Delta-T offset in seconds for --medicean (default 0.0)")
    bg.add_argument("--padua-1610", action="store_true", help="Audit all 8 Padua observations (7–15 Jan 1610) from Galileo's Sidereus Nuncius (default if no action flag given)")
    bg.add_argument("--lunar-mountain", type=float, default=None, metavar="FRAC", help="Compute Galileo (1610) lunar mountain height from terminator offset fraction FRAC (e.g. 0.05 = D/20)")
    bg.add_argument("--moon-radius-miles", type=float, default=1000.0, help="Galileo's assumed lunar radius in Italian miles (default 1000.0)")
    bg.add_argument("--reference", default="diameter", choices=("diameter", "radius"), help="Reference scale for --lunar-mountain FRAC (default diameter)")
    bg.add_argument("--bruno-exoplanet", type=float, default=None, metavar="DIST_PC", help="Evaluate Giordano Bruno (1591) De immenso optical visibility of a dark terra at distance DIST_PC parsecs")
    bg.add_argument("--planet-au", type=float, default=1.0, help="Orbital semi-major axis in AU for --bruno-exoplanet (default 1.0)")
    bg.add_argument("--planet-re", type=float, default=1.0, help="Planet radius in Earth radii for --bruno-exoplanet (default 1.0)")
    bg.add_argument("--albedo", type=float, default=0.367, help="Geometric albedo for --bruno-exoplanet (default 0.367)")
    bg.add_argument("--phase-deg", type=float, default=90.0, help="Phase angle in degrees for --bruno-exoplanet (default 90.0)")
    bg.add_argument("--tycho-paradox", action="store_true", help="Quantify Tycho Brahe's anti-Copernican giant-star diameter paradox")
    bg.add_argument("--max-parallax", type=float, default=60.0, help="Parallax upper bound in arcsec for --tycho-paradox (default 60.0)")
    bg.add_argument("--app-diameter", type=float, default=120.0, help="Apparent stellar diameter in arcsec for --tycho-paradox (default 120.0)")
    bg.add_argument("--tusi", type=float, default=None, metavar="ANGLE", help="Evaluate al-Tusi / Copernicus III.4 double-epicycle rectilinear libration at ANGLE deg")
    bg.add_argument("--r1", type=float, default=1.0, help="Outer deferent radius r1 for --tusi (default 1.0)")
    bg.add_argument("--r2", type=float, default=None, help="Inner epicycle radius r2 for --tusi (default r1)")
    bg.add_argument("--latex", action="store_true", help="Emit balanced LaTeX table(s)")
    bg.set_defaults(func=_cmd_bruno_galileo)

    rv = sub.add_parser(
        "revolutions",
        parents=[json_parent],
        help="Compute historical excess-of-revolution (fadl al-dawr) tables, exact solar returns, forensic revolution canon classification, profections, firdaria, and Valens 129-month decennials.",
    )
    rv.add_argument("--excess", action="store_true", help="Display all 7 historical excess-of-revolution canons (default if no action flag given)")
    rv.add_argument("--return", dest="solar_return", nargs=2, default=None, metavar=("NATAL_DATE", "YEARS"), help="Solve exact Swiss Ephemeris solar return and tabulated revolution RAMC for NATAL_DATE + YEARS")
    rv.add_argument("--classify", nargs=3, default=None, metavar=("NATAL_RAMC", "RETURN_RAMC", "YEARS"), help="Forensically classify a manuscript revolution from NATAL_RAMC, RETURN_RAMC, and YEARS elapsed")
    rv.add_argument("--profection", type=float, default=None, metavar="AGE", help="Compute annual (discrete & continuous), monthly, and daily profections at AGE years")
    rv.add_argument("--firdaria", type=float, default=None, metavar="AGE", help="Compute 75-year Persian/Arabic firdariyya schedule and active lords at AGE years")
    rv.add_argument("--decennials", type=float, default=None, metavar="AGE", help="Compute Vettius Valens 129-month decennials and active L1/L2/L3 rulers at AGE years")
    rv.add_argument("--time", default="12:00", help="Natal clock time HH:MM[:SS] UT (default 12:00)")
    rv.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    rv.add_argument("--lat", type=float, default=45.0, help="Geographic latitude for --return (default 45.0)")
    rv.add_argument("--lon", type=float, default=11.0, help="Geographic longitude for --return (default 11.0)")
    rv.add_argument("--canon", default="alfonsine_1483", choices=CANON_KEYS, help="Tabulated revolution canon for --return (default alfonsine_1483)")
    rv.add_argument("--sidereal-rate", type=float, default=0.0, help="Sidereal ayanamsa drift rate deg/yr for --return (default 0.0 tropical)")
    rv.add_argument("--system", default="regiomontanus", choices=tuple(s.value for s in HouseSystem), help="House system for --return (default regiomontanus)")
    rv.add_argument("--natal-lon", default="0° Aries", help="Natal longitude for --profection (default 0° Aries)")
    rv.add_argument("--asc", default=None, help="Optional natal Ascendant for --profection or --decennials")
    rv.add_argument("--monthly-scheme", default="30.4375d", choices=tuple(PROFECTION_MONTHLY_SCHEMES), help="Monthly profection scheme (default 30.4375d)")
    rv.add_argument("--daily-scheme", default="2.5d", choices=tuple(PROFECTION_DAILY_SCHEMES), help="Daily profection scheme (default 2.5d)")
    rv.add_argument("--sect", default="diurnal", choices=tuple(FIRDARIA_SEQUENCES), help="Firdariyya sect/node variant (default diurnal)")
    rv.add_argument("--starter", default="Sun", help="Starter for Valens --decennials (default Sun; or Moon, ASC, or planet)")
    rv.add_argument("--year-basis", default="egyptian_360", choices=tuple(VALENS_YEAR_BASES), help="Calendar basis for --decennials (default egyptian_360)")
    rv.add_argument("--date", default=None, help="Optional natal date YYYY-MM-DD to compute planetary longitudes for --decennials")
    rv.add_argument("--planet", nargs="*", help="Optional PLANET=LON pairs for --decennials")
    rv.add_argument("--latex", action="store_true", help="Emit balanced LaTeX table(s)")
    rv.set_defaults(func=_cmd_revolutions)

    return p


def _normalize_negative_dates(argv: list[str]) -> list[str]:
    """Attach negative BC dates to date flags so argparse does not mistake them for flags."""
    out: list[str] = []
    i = 0
    while i < len(argv):
        if (
            argv[i] in ("--date", "--dies-critici", "--medicean")
            and i + 1 < len(argv)
            and argv[i + 1].startswith("-")
            and _DATE_RE.match(argv[i + 1])
        ):
            out.append(f"{argv[i]}={argv[i + 1]}")
            i += 2
        elif (
            argv[i] == "--return"
            and i + 1 < len(argv)
            and argv[i + 1].startswith("-")
            and _DATE_RE.match(argv[i + 1])
        ):
            out.append(argv[i])
            out.append(" " + argv[i + 1])
            i += 2
        else:
            out.append(argv[i])
            i += 1
    return out


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(_normalize_negative_dates(raw_argv))
    args.json = bool(getattr(args, "json_root", False) or getattr(args, "json_sub", False))
    try:
        return int(args.func(args))
    except (ValueError, KeyError, CircumpolarError) as exc:
        msg = exc.args[0] if isinstance(exc, KeyError) and exc.args else str(exc)
        raise SystemExit(f"sidera: error: {msg}") from None


if __name__ == "__main__":
    raise SystemExit(main())
