#!/usr/bin/env python3
"""Reproducible verification script for Ancient Greek & Renaissance Latin horoscopes.

Demonstrates Sidera v0.2.0 across four public-domain benchmarks relevant to historians of
ancient and medieval astral science (PAL Munich, Osnabrück, MPIWG/Italy):
  1. Emperor Hadrian (AD 76-01-24, Antigonus of Nicaea / Hephaistio II.18, L 76)
  2. Antigonus of Nicaea 2nd Nativity (AD 40-04-05, Hephaistio II.18, L 40)
  3. Ptolemy Working Era Reference (AD 139-05-17, Antoninus Year 2)
  4. Great Conjunction in Cancer (AD 1504-05-25 Julian, True Sky vs. Almagest precession)
"""

from __future__ import annotations

from sidera.core import format_lon
from sidera.horoscopes import audit_benchmark


def main() -> None:
    for key in ("hadrian_l76", "antigonus_l40", "ptolemy_antoninus_139", "conjunction_1504"):
        rep = audit_benchmark(key)
        print("=" * 84)
        print(rep.label)
        print("=" * 84)
        print(
            f"Date: {rep.eras['julian']} | {rep.eras['nabonassar']} | "
            f"{rep.eras['alexandrian']} | {rep.eras['yazdijird']}"
        )
        print(
            f"Median (text - sky): {rep.median_shift_deg:+.2f}° | Closest Frame: {rep.best_historical_frame} | "
            f"RMS sky={rep.rms_vs_sky_deg:.2f}° / Almagest={rep.rms_vs_almagest_deg:.2f}° / shifted={rep.rms_after_median_shift_deg:.2f}°"
        )
        if rep.latitude_solution and rep.latitude_solution.feasible:
            top3 = ", ".join(f"{name} (Δ{d:.2f}°)" for name, _, d in rep.nearest_cities[:3])
            print(f"Implied φ from (ASC, MC): {rep.latitude_solution.latitude_deg:.2f}° N | Nearest: {top3}")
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
            for lot in rep.lots[:4]:
                print(f"  - {lot.name:30s}: {lot.formatted:14s} (EgBnd {lot.egyptian_bound}, PtBnd {lot.ptolemaic_bound})")
        print()


if __name__ == "__main__":
    main()
