#!/usr/bin/env python3
"""Reproducible computational verification script for historical charts and tables
in Benjamin N. Dykes's translations of:
  - Abu Ma'shar, The Book of Religions & Dynasties (BRD / AW3)
  - Musa b. Nawbakht, The Book of Periods & Epochs (PE / AW4A)

Run from the Sidera repository root:
    python3 examples/verify_dykes_rd_pe.py
"""

from __future__ import annotations

from sidera.conjunctions import (
    FARDAR_YEARS,
    compare_mean_series,
    find_saturn_mars_cancer,
)
from sidera.core import SIGNS, format_hist_year, format_lon, parse_lon
from sidera.ephem import angles_at, cast_chart_at_lat, format_jd, solar_ingress_jd
from sidera.forensics import (
    audit_excess_chain,
    date_horoscope,
    reconstruct_chart_from_moon,
    verify_equinox_hour,
)
from sidera.geography import longitude_strip_for_signs


def main() -> None:
    print("=" * 78)
    print("SIDERA v0.1.0 — REPRODUCIBLE COMPUTATIONAL VERIFICATION (BRD & PE)")
    print("=" * 78)

    # 1. Abu Ma'shar VIII.2 sign-vs-degree arithmetic
    print("\n[1] ABU MA'SHAR VIII.2 — SIGN COUNT VS. DEGREE DISTRIBUTION (AD 749 & 809)")
    print("-" * 78)
    for yz_ord, ad in ((117, 749), (177, 809)):
        comp_yz = yz_ord - 1
        trunc_sum = comp_yz + 61
        true_elapsed = ad - 571
        sign_lib_trunc = SIGNS[(6 + trunc_sum) % 12]
        sign_sco_trunc = SIGNS[(7 + trunc_sum) % 12]
        sign_lib_true = SIGNS[(6 + true_elapsed) % 12]
        sign_sco_true = SIGNS[(7 + true_elapsed) % 12]
        qisma_true = format_lon((350.0 + true_elapsed) % 360.0)
        qisma_trunc = format_lon((350.0 + trunc_sum) % 360.0)
        print(
            f"  AD {ad} (Yazdigird yr {yz_ord}, {comp_yz} complete): "
            f"trunc sum {comp_yz}+61={trunc_sum} -> Libra->{sign_lib_trunc}, Scorpio->{sign_sco_trunc}"
        )
        print(
            f"    True elapsed {true_elapsed}y -> Libra->{sign_lib_true}, Scorpio->{sign_sco_true} | "
            f"qisma from 20° Pisces: +{true_elapsed}° = {qisma_true} (start of 19th portion; +{trunc_sum}° = {qisma_trunc})"
        )
    fardar_sum = sum(y for _, y in FARDAR_YEARS)
    print(f"  Fardar cycle sum (Venus = 8): {fardar_sum} years")

    # 2. Musa's 940-941-942 Ascendant chain & paleographic check (PE pp. 15-16)
    print("\n[2] MUSA B. NAWBAKHT 940-941-942 ASCENDANT CHAIN (PE pp. 15-16)")
    print("-" * 78)
    musa_940_942 = [
        (940, parse_lon("5° Gemini 30'")),
        (941, parse_lon("17° Leo 00'")),
        (942, parse_lon("20° Scorpio 46'")),
    ]
    for lat, label in ((30.0, "30.0°N"), (33.31, "Baghdad 33.3°N"), (36.0, "4th Clime 36.0°N")):
        ca = audit_excess_chain(musa_940_942, latitude_deg=lat, year_model="sasanian_zij_al_shah", eps_deg=23.58)
        s0, s1 = ca.pairwise_steps
        print(
            f"  {label:17s} | Pairwise OA: {s0.oa_per_year_deg:6.2f}° + {s1.oa_per_year_deg:6.2f}° "
            f"| 2-yr mean: {ca.end_to_end_oa_per_year_deg:5.2f}°/yr (expected {ca.expected_excess_deg:.2f}°)"
        )
        for em in ca.emendations[:1]:
            print(
                f"    -> Emendation ({em.year}): {format_lon(em.stated_asc_deg)} ({em.neighbor.original_abjad}) "
                f"-> {format_lon(em.suggested_asc_deg)} ({em.neighbor.candidate_abjad}) [{em.neighbor.error_class}] "
                f"gives steps {em.new_steps_deg[0]:.2f}° / {em.new_steps_deg[1]:.2f}°"
            )

    # 3. Recast Abu Ma'shar charts (571, 749, 809) & stated hours
    print("\n[3] RECAST ABU MA'SHAR CHARTS (571, 749, 809) & STATED TEXT HOURS")
    print("-" * 78)
    recasts = (
        ("571 (Fig. 53)", 571, 3, 19, 19 + 44 / 60 + 41 / 3600, 4 + 31 / 60, 39.0),
        ("749 (Fig. 55)", 749, 3, 20, 17 + 36 / 60 + 14 / 3600, 4 + 31 / 60, 39.0),
        ("809 (Fig. 57)", 809, 3, 20, 15 + 23 / 60 + 37 / 3600, 22 + 55 / 60, 39.0),
    )
    for label, y, mo, d, lat_h, phi, lam in recasts:
        ch = cast_chart_at_lat(y, mo, d, lat_h, phi, lam, calendar="julian")
        trop_sun = ch["planets_tropical"]["Sun"].lon  # type: ignore[index]
        sas_sun = ch["sun_sassanian_deg"]
        print(
            f"  {label:14s}: ASC {format_lon(ch['asc_deg']):14s} MC {format_lon(ch['mc_deg']):14s} | "  # type: ignore[arg-type]
            f"Sun trop {format_lon(trop_sun):13s} | Sun Sasanian {format_lon(sas_sun)}"  # type: ignore[arg-type]
        )
    print("  Stated text hours (Sun at 0° Aries, equal hours, ε=23.61°):")
    for tag, hrs, stated in (
        ("571 (end 2nd hr night, 14.0h)", 14.0, "Libra 27°54'"),
        ("749 (end 12th hr day / sunset, 12.0h)", 12.0, "Virgo 27°00'"),
        ("809 (7.5h of day)", 7.5, "Leo 7°27' (emended 27°27')"),
    ):
        vh = verify_equinox_hour(hrs, latitudes=(21.42, 33.31), eps_deg=23.61)
        ascs = vh["ascendants"]  # type: ignore[assignment]
        print(
            f"    {tag:38s}: MC {vh['mc_str']:13s} | "
            f"ASC Mecca {format_lon(ascs['21.42°N']):13s} | Baghdad {format_lon(ascs['33.31°N']):13s} | stated {stated}"
        )

    # 4. Appendix A (122 rows) vs Meeus Table 31.A
    print("\n[4] PERIODS & EPOCHS APPENDIX A (122 ROWS) VS. MEEUS TABLE 31.A")
    print("-" * 78)
    comp = compare_mean_series()
    dis = [r for r in comp if not r.sign_agrees]
    print(f"  Total rows: {len(comp)} | Sign agreements: {len(comp) - len(dis)}/{len(comp)} | Disagreements: {len(dis)}")
    for r in dis:
        print(
            f"    Row #{r.row_index:3d}: Linear {format_hist_year(r.linear_year):8s} ({format_lon(r.linear_lon):16s}) vs. "
            f"Meeus {format_hist_year(r.meeus_year):8s} ({format_lon(r.meeus_lon):16s}) | Δ={r.delta_days:+.1f}d, {r.delta_deg:+.2f}°"
        )

    # 5. Excess-of-revolution test (571 -> 749 -> 809) across authors
    print("\n[5] EXCESS-OF-REVOLUTION TEST (571 -> 749 -> 809)")
    print("-" * 78)
    for name, lat, model, seq in (
        ("Masha'allah (Baghdad 33.3°N, 93°15')", 33.31, "mashaallah_93d15m", [(571, 202.0), (749, 235.0), (809, 93.0)]),
        ("Musa (Equator 0°, Sasanian)", 0.0, "sasanian_zij_al_shah", [(571, 267.0), (749, 267.467), (809, 92.0)]),
        ("Musa (4th Clime 36°N, Sasanian)", 36.0, "sasanian_zij_al_shah", [(571, 251.333), (749, 251.533), (809, 91.733)]),
    ):
        ca = audit_excess_chain(seq, latitude_deg=lat, year_model=model, eps_deg=23.61)
        parts = [f"571->{yr}: pred {format_lon(p)} (Δ={d:+.1f}°)" for yr, (p, d) in ca.predictions_from_root.items()]
        print(f"  {name:37s} | " + " | ".join(parts))

    # 6. Saturn-Mars conjunctions in Cancer (BRD Fig. 21, AD 615-950)
    print("\n[6] SATURN-MARS IN CANCER (BRD FIG. 21, AD 615-950)")
    print("-" * 78)
    sm_hits = find_saturn_mars_cancer(615, 950)
    years_found = sorted({h.year for h in sm_hits})
    print(f"  Computed Cancer passes (tropical/FB/Sasanian): {years_found}")
    print("  Note: AD 916 has no Saturn-Mars conjunction; true passes occur in 915 and 917.")
    for h in sm_hits:
        if h.year in (915, 917):
            print(
                f"    {h.date_julian}: trop {format_lon(h.tropical_lon)} | "
                f"FB {format_lon(h.fagan_bradley_lon)} | Sasanian {format_lon(h.sassanian_lon)}"
            )

    # 7. Modern charts & Tehran 2020/2025 geographic strip
    print("\n[7] MODERN EXAMPLES & GEOGRAPHIC LONGITUDE STRIP (TEHRAN 2020/2025)")
    print("-" * 78)
    for label, yr, lat, lon, tz in (
        ("Sarajevo 1901", 1901, 43 + 52 / 60, 18 + 25 / 60, 1.0),
        ("Sarajevo 1903", 1903, 43 + 52 / 60, 18 + 25 / 60, 1.0),
        ("Tehran 2020", 2020, 35 + 40 / 60, 51 + 26 / 60, 3.5),
        ("Tehran 2025", 2025, 35 + 40 / 60, 51 + 26 / 60, 3.5),
        ("Washington 2024", 2024, 38 + 56.25 / 60, -(77 + 5.25 / 60), -4.0),
        ("Washington 2025", 2025, 38 + 56.25 / 60, -(77 + 5.25 / 60), -4.0),
    ):
        jd = solar_ingress_jd(yr, 0.0, zodiac="tropical")
        asc, mc = angles_at(jd, lat, lon, zodiac="tropical")
        print(f"  {label:16s}: {format_jd(jd, tz_hours=tz):31s} | ASC {format_lon(asc):14s} | MC {format_lon(mc)}")

    strip = longitude_strip_for_signs([(2020, "Aries"), (2025, "Cancer")], latitude_deg=35.69)
    print(
        f"  Dual Aries-2020 + Cancer-2025 band at 35.7°N: "
        f"{strip.min_lon_deg:.1f}°E to {strip.max_lon_deg:.1f}°E ({strip.globe_fraction_pct:.1f}% of circle)"
    )
    print(f"  Capitals inside band: {', '.join(strip.matching_capitals)}")

    # 8. Musa 928 & 943 Sasanian reconstructions + Blind Multi-Century Dating
    print("\n[8] MUSA'S 928 & 943 CHARTS + BLIND MULTI-CENTURY HOROSCOPE DATING")
    print("-" * 78)
    rec_928 = reconstruct_chart_from_moon(
        928,
        parse_lon("16° Aquarius 34'"),
        {"Sun": parse_lon("0° Aries 00'"), "Jupiter": parse_lon("13° Sagittarius 07'"), "Saturn": parse_lon("18° Sagittarius 56'"), "Mars": parse_lon("25° Aries 18'")},
        zodiac="sassanian",
    )
    rec_943 = reconstruct_chart_from_moon(
        943,
        parse_lon("28° Leo 12'"),
        {"Sun": parse_lon("0° Aries 00'"), "Jupiter": parse_lon("13 35 27 Pisces"), "Saturn": parse_lon("9 07 09 Gemini"), "Mars": parse_lon("15 24 15 Aries")},
        zodiac="sassanian",
    )
    for yr, rec in ((928, rec_928), (943, rec_943)):
        print(f"  {yr}: {rec.date_ut} | Sun (Sasanian) {format_lon(rec.sun_deg)} | Baghdad ASC {format_lon(rec.asc_by_city['Baghdad (33.3°N)'])}")

    blind = date_horoscope(
        {
            "Sun": parse_lon("0° Aries 00'"),
            "Moon": parse_lon("28° Leo 12'"),
            "Jupiter": parse_lon("13 35 27 Pisces"),
            "Saturn": parse_lon("9 07 09 Gemini"),
            "Venus": parse_lon("20 29 20 Aquarius"),
        },
        start_year=500,
        end_year=1100,
        zodiac="auto",
        max_results=1,
    )[0]
    print(f"  Blind 600-year search (AD 500-1100, zodiac=auto) on Musa Fig. 48 recovered: {blind.date_ut} ({blind.zodiac}, RMS={blind.rms_residual_deg:.2f}°)")


if __name__ == "__main__":
    main()
