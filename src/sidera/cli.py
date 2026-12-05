"""Command-line interface for Sidera."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import asdict
from typing import Any

from . import __version__
from .abjad import abjad_neighbors, to_abjad
from .bounds import BoundSystem, bound_at, domicile_lord, triplicity_lords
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
    ALFONSINE_PROVENANCE,
    NODE_ALIASES,
    alfonsine_precession,
    compare_historical_ephemerides,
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
from .io_formats import (
    export_corpus_csv,
    export_dishas_table_json,
    export_latex_directions_table,
    export_latex_horoscope_table,
    export_latex_houses_table,
    latex_dm,
    latex_escape,
    latex_is_balanced,
    latex_lon,
)
from .paleography import encode_numeral, paleographic_neighbors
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
from .zij import (
    BYZANTINE_PERSIAN_GLOSSARY,
    ZIJ_MODELS,
    compare_zij_solar,
    format_sexagesimal,
    parse_sexagesimal,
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


def _cmd_ephem_compare(args: argparse.Namespace) -> int:
    cal = args.calendar.lower()
    y, m, d, h = _parse_ymd_hms(args.date, args.time, calendar=cal)
    jd = julday(y, m, d, h, calendar=cal)
    rows = compare_historical_ephemerides(jd, include_swiss=True)
    lat_rows = compare_latitudes(jd)
    prec = alfonsine_precession(jd)

    if args.json:
        enriched: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["swiss_lon_str"] = format_lon(r["swiss_lon_deg"])
            item["almagest_lon_str"] = format_lon(r["almagest_lon_deg"])
            item["handy_tables_lon_str"] = format_lon(r["handy_tables_lon_deg"])
            item["alfonsine_lon_str"] = format_lon(r["alfonsine_lon_deg"])
            enriched.append(item)
        _emit_json(
            {
                "date": args.date,
                "time_ut": args.time,
                "calendar": cal,
                "jd_ut": jd,
                "eras": summarize_eras(jd),
                "include_latitudes": bool(args.latitudes),
                "alfonsine_precession": {
                    "linear_deg": round(prec.linear_deg, 5),
                    "access_argument_deg": round(prec.access_argument_deg, 5),
                    "trepidation_deg": round(prec.trepidation_deg, 5),
                    "total_deg": round(prec.total_deg, 5),
                },
                "alfonsine_provenance": dict(ALFONSINE_PROVENANCE),
                "bodies": enriched,
                "latitudes": lat_rows,
            }
        )
        return 0

    print(
        f"Historical Ephemeris Comparison — {args.date} {args.time} UT ({cal}) · JD {jd:.4f}\n"
        f"  Alfonsine 8th-sphere precession: linear {prec.linear_deg:+.2f}° + "
        f"trepidation {prec.trepidation_deg:+.2f}° = {prec.total_deg:+.2f}°"
    )
    print(
        f"\n{'Body':14s}  {'Swiss Sky':16s}  {'Almagest (Δ)':24s}  "
        f"{'Handy Tables (Δ)':24s}  {'Alfonsine (Δ)':24s}"
    )
    for r in rows:
        label = r["body"]
        if label in NODE_ALIASES:
            label = "Caput Drac." if label == "AscendingNode" else "Cauda Drac."
        alm_s = f"{format_lon(r['almagest_lon_deg']):15s} ({r['almagest_dlon_deg']:+6.2f}°)"
        ht_s = f"{format_lon(r['handy_tables_lon_deg']):15s} ({r['handy_tables_dlon_deg']:+6.2f}°)"
        alf_s = f"{format_lon(r['alfonsine_lon_deg']):15s} ({r['alfonsine_dlon_deg']:+6.2f}°)"
        print(f"{label:14s}  {format_lon(r['swiss_lon_deg']):16s}  {alm_s:24s}  {ht_s:24s}  {alf_s:24s}")

    if args.latitudes:
        by_body = {r["body"]: r for r in rows}
        print(
            f"\nEcliptic Latitudes (β) — Book XIII vs. Handy Tables (Δβ = β_HT − β_Alm):\n"
            f"{'Body':10s}  {'Swiss β':>9s}  {'Almagest XIII':>13s}  {'Handy Tables':>12s}  "
            f"{'Δβ (HT-Alm)':>11s}  {'Alfonsine β':>11s}"
        )
        for lr in lat_rows:
            b = lr["body"]
            rb = by_body[b]
            print(
                f"{b:10s}  {rb['swiss_lat_deg']:+8.2f}°  {lr['beta_almagest_deg']:+12.2f}°  "
                f"{lr['beta_handy_tables_deg']:+11.2f}°  {lr['delta_beta_deg']:+10.2f}°  "
                f"{rb['alfonsine_lat_deg']:+10.2f}°"
            )
    print(
        "\nNote: Alfonsine non-solar radices/rates use modern-epoch reconstructions (see ALFONSINE_PROVENANCE)."
    )
    return 0


def _cmd_corpus(args: argparse.Namespace) -> int:
    has_list = bool(args.list)
    has_show = args.show is not None
    has_verify = bool(args.verify_all)
    has_latex = args.export_latex is not None
    has_dishas = args.export_dishas is not None
    has_csv = bool(args.export_csv)

    # Allow `--show ID --export-dishas` shorthand
    if has_show and has_dishas and args.export_dishas == "__all__":
        args.export_dishas = args.show
        has_show = False

    n_modes = sum([has_list, has_show, has_verify, has_latex, has_dishas, has_csv])
    if n_modes == 0:
        raise ValueError(
            "Provide one of --list, --show ID, --verify-all, --export-latex ID, --export-dishas [ID], or --export-csv."
        )
    if n_modes > 1:
        raise ValueError(
            "Choose only one corpus action: --list, --show ID, --verify-all, --export-latex ID, --export-dishas, or --export-csv."
        )

    def _get_rec(chart_id: str):
        try:
            return get_corpus_record(chart_id)
        except KeyError:
            raise ValueError(
                f"Unknown corpus chart {chart_id!r}; run 'sidera corpus --list' to list available chart IDs."
            ) from None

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
            f"lat={ver.latitude_status} | houses={ver.house_status} | "
            f"paleography={'OK' if ver.paleography_ok else 'FAIL'} ({len(ver.paleography)} numerals)"
        )
        if ver.audit is not None:
            print(
                f"            RMS sky={ver.audit.rms_vs_sky_deg:.2f}° | Almagest={ver.audit.rms_vs_almagest_deg:.2f}° | "
                f"shifted={ver.audit.rms_after_median_shift_deg:.2f}° (median {ver.audit.median_shift_deg:+.2f}°, "
                f"frame {ver.audit.best_historical_frame})"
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
            f"paleography {s['paleography_ok']}/{s['n_records']} ({s['numerals_checked']} numerals)"
        )
        for r in ver_rep.results:
            tag = "OK  " if (r.schema_ok and r.paleography_ok) else "FAIL"
            extra = []
            if r.audit is not None:
                extra.append(f"RMS_sky={r.audit.rms_vs_sky_deg:.2f}° ({r.audit.best_historical_frame})")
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
        help="Compare 7 planets + Lunar Node across Swiss Ephemeris, Almagest (Book XIII β), Handy Tables (HT β), and Alfonsine Tables.",
    )
    ec.add_argument("--date", required=True, help="YYYY-MM-DD (or -YYYY-MM-DD for astronomical BC)")
    ec.add_argument("--time", default="12:00", help="HH:MM[:SS] UT (default 12:00)")
    ec.add_argument("--calendar", default="historical", choices=("historical", "julian", "gregorian"))
    ec.add_argument(
        "--latitudes",
        action="store_true",
        help="Print side-by-side ecliptic latitudes (Almagest Book XIII vs. Handy Tables Δβ and Swiss/Alfonsine)",
    )
    ec.set_defaults(func=_cmd_ephem_compare)

    cp = sub.add_parser(
        "corpus",
        parents=[json_parent],
        help="Inspect, verify, and export Sidera's schema-validated Open Historical Horoscope Corpus (LaTeX, DISHAS JSON, CSV).",
    )
    cp.add_argument("--list", action="store_true", help="List records in the open historical horoscope corpus")
    cp.add_argument("--tradition", choices=TRADITIONS, default=None, help="Filter corpus records by tradition")
    cp.add_argument("--category", choices=CATEGORIES, default=None, help="Filter corpus records by category")
    cp.add_argument("--show", default=None, metavar="ID", help="Display one corpus record and its verification summary")
    cp.add_argument("--verify-all", action="store_true", help="Run schema, astronomical, house, and paleographic verification across all corpus charts")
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
    cp.set_defaults(func=_cmd_corpus)

    return p


def _normalize_negative_dates(argv: list[str]) -> list[str]:
    """Attach negative BC dates to '--date=' so argparse does not mistake them for flags."""
    out: list[str] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--date" and i + 1 < len(argv) and argv[i + 1].startswith("-") and _DATE_RE.match(argv[i + 1]):
            out.append(f"--date={argv[i + 1]}")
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
