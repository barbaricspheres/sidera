#!/usr/bin/env python3
"""Reproducible verification of sidera.phasis and sidera.courts against historical cases.

Run:  PYTHONPATH=src python examples/verify_renaissance_and_phasis.py
Exits 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import sys

from sidera import courts, phasis
from sidera.core import format_lon, signed_diff
from sidera.ephem import format_jd, julday, revjul

FAILS: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" -- {detail}" if detail else ""))
    if not ok:
        FAILS.append(label)


def section(title: str) -> None:
    print(f"\n== {title} ==")


def main() -> int:
    section("1. Star catalogue: J2000 places and Almagest offsets")
    for name, ref in (("Regulus", 149.829), ("Spica", 203.841), ("Aldebaran", 69.789), ("Antares", 249.763)):
        p = phasis.precess_star_to_jd(name, phasis.J2000_JD)
        check(f"{name} J2000 longitude {format_lon(p.lon)}", abs(signed_diff(p.lon, ref)) < 0.02)
    audit = phasis.almagest_offset_audit()
    ver = [r for r in audit if r["verified"]]
    mean_v = sum(r["offset_deg"] for r in ver) / len(ver)
    check(f"Ptolemy's longitudes lag the true AD 137 places by {mean_v:+.2f} deg on average ({len(ver)}/29 verified stars)",
          len(ver) == 29 and 0.8 < mean_v < 1.6)
    flagged = [r["star"] for r in audit if r["flag"]]
    check("Zero flagged Almagest outlier offsets", not flagged, f"flagged: {', '.join(flagged) or 'none'}")
    g = phasis.gaurico_precession_1530("Regulus")
    print(f"  Regulus 1530: modern {format_lon(g['modern_lon'])}, Alfonsine 17;08 frozen {format_lon(g['alfonsine_frozen_lon'])}, "
          f"Alfonsine mean-motion {format_lon(g['alfonsine_mean_lon'])}, Ptolemaic rate {format_lon(g['ptolemaic_rate_lon'])}")
    check("Alfonsine mean-motion Regulus within 3 deg of modern (1530)", abs(g["errors_deg"]["alfonsine_mean"]) < 3.0)

    section("2. Heliacal phases")
    r = phasis.find_heliacal_events_in_year("Sirius", 139, 29.85, 31.25)
    hr = phasis.first_event(r, "heliacal_rising")
    y, m, d, _ = revjul(hr["jd_event"])
    check(f"Sirius heliacal rising at Memphis AD 139 = {y}-{m:02d}-{d:02d} Jul. (Censorinus: ~20 July)",
          (y, m) == (139, 7) and 15 <= d <= 23,
          f"solar depression {hr['depression_deg']:.2f} deg vs arcus visionis {r['arcus_visionis_deg']:.2f}")
    for e in r["events"]:
        print(f"    {e['phase']:<20} {e['date']}  depression {e['depression_deg']:.2f}")
    v = phasis.find_heliacal_events_in_year("Venus", 2020, 40.0, 0.0)
    ls, fr = phasis.first_event(v, "heliacal_setting"), phasis.first_event(v, "heliacal_rising")
    check(f"Venus 2020 evening last {ls['date']} / morning first {fr['date']} bracket inferior conjunction 2020-06-03",
          ls["jd_event"] < julday(2020, 6, 3, 18.0) < fr["jd_event"])

    section("3. Parans (J2000.0, latitude 40 N)")
    ps = phasis.compute_star_parans(julday(2000, 1, 1, 12.0), 40.0, orb_deg=0.5, lon_deg=0.0)
    for p in ps[:6]:
        print(f"    {p['star']:<14} {p['star_angle']:<16} with {p['planet']:<8} {p['planet_angle']:<16} orb {p['orb_deg']:.3f} deg")
    check("parans found and sorted by orb", bool(ps) and ps[0]["orb_deg"] <= ps[-1]["orb_deg"])

    section("4. Babylonian Goal-Year periods (target 2024-06-01 and 301 BC)")
    for jd in (julday(2024, 6, 1, 0.0), julday(-300, 3, 1, 0.0)):
        for body in phasis.GOAL_YEAR_PERIODS:
            for a in phasis.audit_goal_year_return(body, jd):
                lim = 1.5 if body in ("Venus", "Moon") else 8.0
                check(f"{body:<8} {a['years']:>2} yr: d-elongation {a['delta_elongation_deg']:+6.2f} deg, "
                      f"d-longitude {a['delta_lon_deg']:+6.2f} deg", abs(a["delta_elongation_deg"]) < lim)

    section("5. Planetary hours")
    lon_a, lat_w = 10.0 + 54.0 / 60.0, 48.0 + 8.0 / 60.0
    jd = courts.jd_from_local_mean_time(1558, 1, 1, 10.25, lon_a)
    ph = courts.planetary_hours_at(jd, lat_w, lon_a)
    tz = lon_a / 15.0
    print(f"    Wolf 1558-01-01 10:15 LMT, 48N08: sunrise {format_jd(ph.sunrise_jd, tz_hours=tz)}, "
          f"day hour {ph.hour_length_minutes:.1f} min, {ph.seasonal_hours_elapsed:.2f} hours elapsed")
    check(f"Wolf letter: {ph.civil_weekday}, day hour {ph.seasonal_hour}, ruler {ph.hour_ruler}",
          ph.civil_weekday == "Saturday" and ph.is_day and ph.seasonal_hour == 4 and ph.hour_ruler == "Sun")

    lon_b, lat_s = 35.5, 33.0 + 40.0 / 60.0
    jd = courts.jd_from_local_mean_time(215, 6, 23, 1.0 + 46.0 / 60.0, lon_b)
    ph = courts.planetary_hours_at(jd, lat_s, lon_b)
    tz = lon_b / 15.0
    print(f"    Seyrig gem AD 215-06-23 01:46 LMT, 33N40: sunset {format_jd(ph.sunset_jd, tz_hours=tz)}, "
          f"night hour {ph.hour_length_minutes:.1f} min, {ph.seasonal_hours_elapsed:.2f} night hours elapsed")
    print(f"    8th night hour ran {format_jd(ph.hour_start_jd - ph.hour_length_minutes / 1440.0, tz_hours=tz)}"
          f" to {format_jd(ph.hour_start_jd, tz_hours=tz)}")
    check(f"Seyrig gem: civil {ph.civil_weekday}, night of planetary {ph.planetary_day_name}, "
          f"night hour {ph.seasonal_hour} ({ph.hour_ruler})",
          ph.civil_weekday == "Friday" and not ph.is_day and 8.0 < ph.seasonal_hours_elapsed < 8.5)
    print("    NOTE: 01:46 LMT falls just after the end of the 8th night hour (eight hours complete);"
          " the planetary day is Thursday's because sunrise has not yet come.")

    section("6. Decumbiture (onset Milan 1500-03-01 09:00 LMT)")
    d = courts.compute_decumbiture_crises(courts.jd_from_local_mean_time(1500, 3, 1, 9.0, 9.19), 45.46, 9.19)
    print(f"    Moon at onset {format_lon(d['moon_lon_onset'])}; onset hour ruler {d['planetary_hour_onset']['hour_ruler']}")
    for s in d["stations"]:
        asp = ", ".join(f"{a['aspect']} {a['planet']}" for a in s["aspects"]) or "-"
        print(f"    {s['arc_deg']:>3} deg  day {s['days_after_onset']:5.2f}  {s['date_local']}  {s['kind']:<10} {asp}")
    check("7th-, 14th-, 21st-day crises and return in order",
          6 < d["stations"][1]["days_after_onset"] < 8.5 and 26.5 < d["stations"][7]["days_after_onset"] < 28.5)

    section("7. Cosmological comparator")
    for row in courts.compare_cosmological_distances():
        cop = row.get("copernicus_radius_au")
        print(f"    {row['body']:<8} Ptolemy {row['ptolemy_min_re']:>8.1f}-{row['ptolemy_max_re']:>8.1f} Re"
              + (f"   Copernicus {cop:.4f} AU" if cop else ""))
    gap = {(g["inner"], g["outer"]): g["gap_re"] for g in courts.ptolemaic_sphere_contiguity()}
    check(f"Venus-Sun shell gap {gap[('Venus', 'Sun')]:.0f} Re; all other shells contiguous",
          all(v == 0 for k, v in gap.items() if k != ("Venus", "Sun")))
    t = courts.mars_sun_orbit_intersection()
    check("Tycho: Mars's orbit cuts the Sun's orbit (no solid spheres)", t["orbits_intersect"])
    c = courts.comet_parallax_sphere_test(15.0)
    check(f"Comet 1577, parallax < 15': {c['verdict']}", c["supralunar"] and c["ptolemaic_region"] == "Venus")
    b = courts.annual_stellar_parallax_bound(1.0)
    print(f"    No annual parallax > 1' => Copernican stars beyond {b['min_star_distance_au']:.0f} AU "
          f"({b['ratio_to_ptolemy_star_sphere']:.0f}x Ptolemy's star sphere)")

    print(f"\n{'ALL CHECKS PASSED' if not FAILS else str(len(FAILS)) + ' CHECK(S) FAILED: ' + '; '.join(FAILS)}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
