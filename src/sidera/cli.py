"""Command-line interface for Sidera."""

from __future__ import annotations

import argparse
import json
import math
import re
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
from .core import format_hist_year, format_lon, parse_lon, signed_diff
from .ephem import SEVEN_CLASSICAL, all_planets, julday
from .eras import gregorian_to_jd, historical_to_jd, julian_to_jd, summarize_eras
from .forensics import (
    EXCESS_YEAR_MODELS,
    audit_excess_chain,
    date_horoscope,
    reconstruct_chart_from_moon,
    solve_chart_geometry,
)
from .geography import ingress_capital_band
from .horoscopes import BENCHMARK_HOROSCOPES, audit_benchmark, audit_horoscope
from .houses import (
    HOUSE_BENCHMARKS,
    HOUSE_SYSTEM_LABELS,
    HouseSystem,
    compute_houses,
    compute_houses_from_asc_mc,
    identify_house_system,
)
from .paleography import encode_numeral, paleographic_neighbors
from .ptolemy import almagest_all_planets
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
    print(json.dumps(payload, indent=2, ensure_ascii=False))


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

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.json = bool(getattr(args, "json_root", False) or getattr(args, "json_sub", False))
    try:
        return int(args.func(args))
    except ValueError as exc:
        raise SystemExit(f"sidera: error: {exc}") from None


if __name__ == "__main__":
    raise SystemExit(main())
