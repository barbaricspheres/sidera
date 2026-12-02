"""Command-line interface for Sidera."""

from __future__ import annotations

import argparse

from .abjad import abjad_neighbors, to_abjad
from .conjunctions import compare_mean_series, persian_mundane_stack
from .core import format_hist_year, format_lon, parse_lon
from .forensics import (
    audit_excess_chain,
    date_horoscope,
    reconstruct_chart_from_moon,
    solve_chart_geometry,
)
from .geography import ingress_capital_band


def _cmd_geometry(args: argparse.Namespace) -> int:
    asc = parse_lon(args.asc)
    mc = parse_lon(args.mc)
    audit = solve_chart_geometry(asc, mc, year=args.year, eps_deg=args.obliquity)
    sol = audit.solution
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
    entries: list[tuple[int, float]] = []
    for pair in args.entry:
        yr_s, lon_s = pair.split("=", 1)
        entries.append((int(yr_s.strip()), parse_lon(lon_s.strip())))
    audit = audit_excess_chain(entries, latitude_deg=args.lat, year_model=args.model, eps_deg=args.obliquity)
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
    y0_s, y1_s = args.years.split(":", 1)
    hits = date_horoscope(stated, start_year=int(y0_s), end_year=int(y1_s), zodiac=args.zodiac, max_results=args.top)
    if not hits:
        print("No matching historical date found within 15° RMS residual.")
        return 1
    print(f"Top {len(hits)} historical date candidate(s) across {y0_s}..{y1_s} (zodiac={args.zodiac}):")
    for idx, rec in enumerate(hits, 1):
        print(f"\n  [{idx}] {rec.date_ut} | zodiac={rec.zodiac} | RMS residual={rec.rms_residual_deg:.2f}°")
        for r in rec.residuals:
            abj = f"  [Abjad candidate: {r.abjad_explanations[0].original_abjad}->{r.abjad_explanations[0].candidate_abjad} ({r.abjad_explanations[0].error_class})]" if r.abjad_explanations else ""
            print(f"      {r.planet:8s}: stated {format_lon(r.stated_deg):15s} | computed {format_lon(r.computed_deg):15s} (Δ={r.diff_deg:+.2f}°){abj}")
    return 0


def _cmd_reconstruct(args: argparse.Namespace) -> int:
    stated: dict[str, float] = {}
    for item in args.planet or []:
        k, v = item.split("=", 1)
        stated[k.strip()] = parse_lon(v.strip())
    rec = reconstruct_chart_from_moon(
        year=args.year,
        moon_lon_deg=parse_lon(args.moon),
        stated_planets=stated,
        approx_month=args.month,
        approx_day=args.day,
        zodiac=args.zodiac,
    )
    print(f"Reconstructed instant: {rec.date_ut} ({rec.zodiac}) | Sun {format_lon(rec.sun_deg)} | RMS {rec.rms_residual_deg:.2f}°")
    for cname, asc in rec.asc_by_city.items():
        print(f"  ASC at {cname:20s}: {format_lon(asc)}")
    for r in rec.residuals:
        abj = f"  [Abjad: {r.abjad_explanations[0].original_abjad}->{r.abjad_explanations[0].candidate_abjad} ({r.abjad_explanations[0].error_class})]" if r.abjad_explanations else ""
        print(f"  {r.planet:8s}: stated {format_lon(r.stated_deg):15s} vs computed {format_lon(r.computed_deg):15s} (Δ={r.diff_deg:+.2f}°){abj}")
    return 0


def _cmd_abjad(args: argparse.Namespace) -> int:
    val = args.value
    ar, tr = to_abjad(val)
    print(f"{val} = {ar} ({tr})")
    for nb in abjad_neighbors(val, max_val=args.max_val):
        print(f"  → {nb.candidate:2d} ({nb.candidate_abjad:2s}) [{nb.error_class:14s}] {nb.reason}")
    return 0


def _cmd_stack(args: argparse.Namespace) -> int:
    levels = persian_mundane_stack(
        args.year,
        lat_deg=args.lat,
        lon_deg=args.lon,
        model=args.model,
        zodiac=args.zodiac,
        base_ingress_rule=args.ingress_rule,
    )
    print(f"Persian Mundane Stack for {format_hist_year(args.year)} at ({args.lat:.2f}°, {args.lon:.2f}°) [{args.model}, {args.zodiac}]")
    for lv in levels:
        cstr = f"{format_hist_year(lv.conjunction_year)} ({format_lon(lv.conjunction_lon_deg)})" if lv.conjunction_year is not None and lv.conjunction_lon_deg is not None else "—"
        print(
            f"  {lv.level:14s} | base ingress {format_hist_year(lv.base_ingress_year):8s} ({lv.ingress_date_ut}) | "
            f"ASC {format_lon(lv.ingress_asc_deg):15s} | conj {cstr}"
        )
        print(
            f"                 | prof ASC (Y-Y0)={lv.profected_asc_inclusive:11s} "
            f"(Y-Y0-1)={lv.profected_asc_exclusive:11s} | qisma={lv.qisma_1deg_per_yr_from_asc} | "
            f"Mars={lv.mars_sign}, Jup={lv.jupiter_sign}, Sat={lv.saturn_sign}"
        )
    return 0


def _cmd_compare_appa(_args: argparse.Namespace) -> int:
    rows = compare_mean_series()
    disagreements = [r for r in rows if not r.sign_agrees]
    print(f"Compared {len(rows)} rows (Constant-Rate 1901 Linear Series vs. Meeus Table 31.A):")
    print(f"Sign agreements: {len(rows) - len(disagreements)}/{len(rows)} | Disagreements: {len(disagreements)}")
    for r in disagreements:
        print(
            f"  Row #{r.row_index:3d}: Linear {format_hist_year(r.linear_year):8s} ({format_lon(r.linear_lon):16s}) vs. "
            f"Meeus {format_hist_year(r.meeus_year):8s} ({format_lon(r.meeus_lon):16s}) | Δ={r.delta_days:+.1f}d, {r.delta_deg:+.2f}°"
        )
    return 0


def _cmd_band(args: argparse.Namespace) -> int:
    rows = ingress_capital_band(args.year, zodiac=args.zodiac, highlight_sign=args.sign)
    print(f"Aries Ingress {format_hist_year(args.year)} ({args.zodiac}) Capital Matrix:")
    for r in rows:
        ang = ", ".join(r.angular_planets) if r.angular_planets else "—"
        print(f"  {r.capital:26s} | ASC {format_lon(r.asc_deg):16s} | MC {format_lon(r.mc_deg):16s} | Stakes: {ang}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sidera",
        description="Computational verification and forensic tools for pre-modern horoscopes and astral tables.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    g = sub.add_parser("geometry", help="Solve implied latitude and climes from manuscript (ASC, MC).")
    g.add_argument("--asc", required=True, help="Ascendant longitude, e.g. '27° Libra 54′' or '27°54′ Libra'")
    g.add_argument("--mc", required=True, help="Midheaven longitude, e.g. '24° Cancer 47′'")
    g.add_argument("--year", type=float, default=800.0, help="Historical year for obliquity (default 800)")
    g.add_argument("--obliquity", type=float, default=None, help="Explicit obliquity in degrees")
    g.set_defaults(func=_cmd_geometry)

    c = sub.add_parser("chain", help="Audit a multi-year Ascendant sequence for excess of revolution.")
    c.add_argument("entry", nargs="+", help="Pairs of YEAR=LON, e.g. \"940=5° Gemini 30'\" \"941=17° Leo\" \"942=20° Scorpio 46'\"")
    c.add_argument("--lat", type=float, default=33.31, help="Geographic latitude in degrees (default 33.31 Baghdad)")
    c.add_argument("--model", default="sasanian_zij_al_shah", help="Year-length model")
    c.add_argument("--obliquity", type=float, default=None, help="Explicit obliquity in degrees")
    c.set_defaults(func=_cmd_chain)

    d = sub.add_parser("date", help="Date an undated manuscript horoscope across centuries from planetary longitudes.")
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

    rc = sub.add_parser("reconstruct", help="Pin a chart in a known year by its Moon longitude and check planetary residuals.")
    rc.add_argument("--year", type=int, required=True)
    rc.add_argument("--moon", required=True)
    rc.add_argument("--planet", nargs="*", help="Optional PLANET=LON pairs, e.g. Jupiter='13° Sgr 07′'")
    rc.add_argument("--month", type=int, default=None)
    rc.add_argument("--day", type=int, default=None)
    rc.add_argument("--zodiac", default="sassanian", choices=("sassanian", "tropical", "fagan_bradley"))
    rc.set_defaults(func=_cmd_reconstruct)

    a = sub.add_parser("abjad", help="Show Arabic Abjad encoding and attested paleographic slips for 0..59.")
    a.add_argument("value", type=int, help="Integer in 0..59")
    a.add_argument("--max-val", type=int, default=59, help="Upper bound (29 for sign degrees, 59 for minutes)")
    a.set_defaults(func=_cmd_abjad)

    s = sub.add_parser("stack", help="Compute 4-tier Persian Mundane Stack (Shift/Sixty/Twenty/Ingress).")
    s.add_argument("--year", type=int, required=True)
    s.add_argument("--lat", type=float, required=True)
    s.add_argument("--lon", type=float, required=True)
    s.add_argument("--model", default="meeus_mean", choices=("meeus_mean", "linear_1901", "true"))
    s.add_argument("--zodiac", default="tropical", choices=("tropical", "sassanian"))
    s.add_argument("--ingress-rule", default="before", choices=("before", "calendar"))
    s.set_defaults(func=_cmd_stack)

    ca = sub.add_parser("compare-appa", help="Compare 122-row constant-rate 1901 linear series against Meeus Table 31.A.")
    ca.set_defaults(func=_cmd_compare_appa)

    b = sub.add_parser("band", help="Show Aries ingress rising signs and pivot planets across capitals.")
    b.add_argument("--year", type=int, required=True)
    b.add_argument("--zodiac", default="tropical", choices=("tropical", "sassanian"))
    b.add_argument("--sign", default=None, help="Filter to capitals with this rising sign")
    b.set_defaults(func=_cmd_band)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
