#!/usr/bin/env python3
"""Reproducible primary-direction benchmarks from public-domain and open-access sources.

Run from the Sidera repository root:
    PYTHONPATH=src python3 examples/verify_primary_directions.py

Sources (PDF page numbers of the scans used):
  - Gansten (2012), Balbillus and the Method of aphesis, GRBS 52: 587-602 (Balbillus L -42, L -71)
  - Cardano (1578, Basel; with Dasypodius's Scholia/Resolutio), Quadripartitum III.10, PDF pp. 383-384, 392-393
  - Regiomontanus, Tabulae Directionum Profectionumque (Tuebingen 1559), Problem XXVIII, PDF pp. 58-59
  - Morin, Astrologia Gallica (The Hague 1661), Book XXII, PDF pp. 629 (Louis XIV) and 668 (Hemminga)
  - Placidus de Titis, Physiomathematica (Milan 1675), Mantua 1609 PDF pp. 325-326
  - Francobacci, Additamenta to Placidus (1675), Panciroli rapt squares pp. 346-347, Rome 1625 pp. 351-369
  - Partridge, Supplement to Placidus (London 1790), Twilight pp. 96/99, Cromwell pp. 181-193

Exit status 0 when every benchmark lies within its stated tolerance.
"""

from __future__ import annotations

import sys

from sidera.core import format_dms, format_lon
from sidera.directions import (
    PD_BENCHMARKS,
    PD_OPEN_DISCREPANCIES,
    BodyPosition,
    ChartContext,
    DirectionMotion,
    DirectionSpec,
    PoleSystem,
    RayLatMode,
    TimeKey,
    angle,
    birth_time_sensitivity,
    compare_direction_methods,
    distribute_through_bounds,
    rapt_parallel_hits,
    regiomontanus_inverse,
    run_pd_benchmarks,
)
from sidera import directions as D


def _fmt(bench_id: str, value: float) -> str:
    if "result" in bench_id:
        return format_lon(value)
    return format_dms(value, signed=value < 0)


def main() -> int:
    print("Sidera primary directions: primary-source benchmarks")
    print("=" * 100)
    results = run_pd_benchmarks(PD_BENCHMARKS)
    failures = 0
    for r in results:
        flag = "PASS" if r.passed else "FAIL"
        failures += 0 if r.passed else 1
        print(
            f"[{flag}] {r.bench_id:44s} printed {_fmt(r.bench_id, r.expected):>14s}  "
            f"computed {_fmt(r.bench_id, r.computed):>14s}  delta {r.delta * 60:+6.2f}'  (tol {r.tolerance * 60:.0f}')"
        )
        print(f"       {r.source}, {r.locus}")
    print()

    print("Regiomontanus 1559, Problem XXVIII -- full chain under exact spherical trigonometry")
    out = regiomontanus_inverse(D.REGIO_1559_FORTUNE, 24.0, D.regio_1559_ctx(), DirectionMotion.CONVERSE_TRUE)
    print(f"  RA {format_dms(out['sig_ra_deg'])}, dec {format_dms(out['sig_dec_deg'])}, DSA {format_dms(out['dsa_deg'])}, "
          f"NSA {format_dms(out['nsa_deg'])}")
    print(f"  shifted RA {format_dms(out['shifted_ra_deg'])}, circle foot {format_dms(out['meridian_distance_deg'])} east, "
          f"pole {format_dms(out['pole_deg'])}")
    print(f"  OA under pole {format_dms(out['oa_sig_under_pole_deg'])} (printed 173°12′), target {format_dms(out['target_oa_deg'])}"
          f" -> {format_lon(out['lon_deg'])} (printed 3°30′ Virgo)")
    print()

    print("Balbillus L -71 (Alexandria): oblique ascension versus Ptolemy's semi-arc, across the Gemini ascendant")
    for asc in (0.0, 10.0, 20.0, 29.9):
        ctx = D.balbillus_l71_ctx(asc)
        cmp = compare_direction_methods(BodyPosition("Saturn", 274.0), BodyPosition("Mars", 314.0), ctx,
                                        ray_mode=RayLatMode.ECLIPTIC_ZERO, key=TimeKey.PTOLEMY_EQUATORIAL)
        print(f"  ASC {asc:4.1f} Gem: rising times {format_dms(cmp['cardinal'].arc_deg)}, semi-arc "
              f"{format_dms(cmp['semi_arc'].arc_deg)}, Regiomontanus {format_dms(cmp['regiomontanus'].arc_deg)}")
    print()

    print("Partridge 1790 (Cromwell, RAMC 237°40′): rapt parallels and contraparallels of the Sun with Mars and Jupiter")
    ctx = D.cromwell_ctx()
    for other in ("Mars", "Jupiter"):
        for h in rapt_parallel_hits(D.CROMWELL_SPECULUM["Sun"], D.CROMWELL_SPECULUM[other], ctx):
            print(f"  Sun-{other:7s} {h.kind:15s} about {h.axis:3s} arc {format_dms(h.arc_deg)}")
    print()

    print("Partridge 1790 (Cromwell 52°00′ horizon frame): Crepusculine / Parallel-of-Twilight Sun directions")
    hctx = D.cromwell_horizon_ctx()
    for lbl, lon, pr in (
        ("Sun * Mars (10°25′ Gem)", 70.0 + 25.0 / 60.0, "17°43′"),
        ("Sun △ Sat  (11°47′ Gem)", 71.0 + 47.0 / 60.0, "18°51′"),
        ("Sun □ Moon (14°36′ Gem)", 74.0 + 36.0 / 60.0, "21°16′"),
        ("Sun □ Mars (10°25′ Cnc)", 100.0 + 25.0 / 60.0, "48°27′"),
        ("Sun □ Sat  (11°47′ Cnc)", 101.0 + 47.0 / 60.0, "50°08′"),
    ):
        arc = D.crepusculine_arc(D.CROMWELL_SPECULUM["Sun"], BodyPosition(lbl, lon), hctx)
        print(f"  {lbl:25s}  printed {pr}   computed {format_dms(arc)}")
    print()

    print("Francobacci 1675 (Panciroli & Rome 1625): rapt mundane squares and three-body mundane equidistances")
    p_hits = [h for h in D.rapt_aspect_hits(D._PANCIROLI_SUN, D._PANCIROLI_MARS, 90.0, D.panciroli_ctx(), signed=True) if 50 < h.arc_deg < 65]
    print(f"  Card. Panciroli Sun □ Mars rapt square: before sunset {format_dms(p_hits[0].arc_deg)} (pr 55°56′), "
          f"after sunset {format_dms(p_hits[1].arc_deg)} (pr 59°57′)")
    for lbl, mid, f1, f2, imm, approx, pr in (
        ("Mar immob, Sun mid Jup", "Sun", "Mars", "Jupiter", "flank1", 47.47, "47°28′"),
        ("Moo immob, Mar + Mer  ", "Moon", "Mars", "Mercury", "mid", 55.68, "55°41′"),
        ("Moo immob, Mer + Jup  ", "Moon", "Mercury", "Jupiter", "mid", 145.85, "145°51′"),
    ):
        a = D._franc_eq3(mid, f1, f2, imm, approx)
        print(f"  Rome 1625 {lbl}: printed {pr}   computed {format_dms(a)}")
    print()

    print("Louis XIV (Morin 1661): birth-time sensitivity of the Ascendant converse to the corrected lunar square")
    band = birth_time_sensitivity(angle("ASC"), D.LOUIS_XIV_MOON_SQUARE_PRINTED, D.louis_xiv_ctx(),
                                  DirectionSpec(system=PoleSystem.REGIOMONTANUS, motion=DirectionMotion.CONVERSE_TRUE,
                                                key=TimeKey.NAIBOD), minutes=4.0)
    print(f"  +/-4 min = +/-{band.dramc_deg:.5f}° RAMC; arc {format_dms(band.arc_deg)} "
          f"(early {format_dms(band.arc_early_deg)}, late {format_dms(band.arc_late_deg)}); "
          f"{band.d_arc_per_min:+.5f}°/min; Naibod {band.years:.2f} yr")
    print()

    print("Circumambulation of the Louis XIV Ascendant through the Egyptian bounds (rising times, Naibod)")
    eras = distribute_through_bounds(angle("ASC"), D.louis_xiv_ctx(), "egyptian",
                                     DirectionSpec(system=PoleSystem.CARDINAL, key=TimeKey.NAIBOD), max_arc_deg=60.0)
    for e in eras:
        print(f"  {e.lord:8s} {format_lon(e.start_lon)} -> {format_lon(e.end_lon)}   "
              f"arc {format_dms(e.arc_start_deg):>8s} - {format_dms(e.arc_end_deg):>8s}   "
              f"age {e.years_start:5.1f} - {e.years_end:5.1f}")
    print()

    print("Open discrepancies (printed values the engine does not reproduce; reported, not hidden)")
    for d in PD_OPEN_DISCREPANCIES:
        print(f"  - {d['id']}: printed {d['printed']}; engine {d['engine']}. {d['note']} [{d['source']}]")
    print()

    print("=" * 100)
    print(f"{len(results) - failures}/{len(results)} benchmarks within tolerance")
    if failures:
        print("SOME CHECKS FAILED")
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
