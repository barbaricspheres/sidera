# Sidera — Python Package & CLI Reference (`v0.2.1`)

Every interactive calculation in `web/index.html` is backed by a deterministic, unit-tested Python library (`src/sidera/`) and command-line interface (`sidera`). All CLI subcommands accept `--json` for machine-readable output.

---

## 1. Module Overview

| Module | Purpose |
| :--- | :--- |
| `sidera.core` | Exact spherical astronomy (`oblique_ascension`, `solve_latitude_from_asc_mc`), zodiac degree parser/formatter |
| `sidera.ephem` | Swiss Ephemeris (`pyswisseph`) Julian/Gregorian wrapper with 1582-10-15 historical cutover handling |
| `sidera.ptolemy` | Analytical longitudinal models of Ptolemy's *Almagest* Books III–XI (Table IV.4 lunar rates, equants, Mercury crank, `1°/100 yr` planetary apogee precession) |
| `sidera.eras` | Bidirectional conversions across Julian, Gregorian, Nabonassar, Philip Arrhidaeus, Augustus, Alexandrian/Diocletian, Seleucid, Yazdijird III, and tabular Hijri eras |
| `sidera.bounds` | Full `360°` Egyptian, Ptolemaic (Boll–Boer/Hübner *Apotelesmatika* I.21), and diurnal/nocturnal Chaldean bounds, Dorothean & Ptolemaic triplicities, sect, whole-sign houses, and classical Lots |
| `sidera.abjad` | Eastern Arabic *abjad* (`جُمَّل`) sexagesimal encoder (`0–59`) and paleographic neighbor generator (*rasm*, cursive table-hand, and ±10/±20 shifts) |
| `sidera.paleography` | Greek Milesian (`α–νθ`) and Medieval Latin Roman (`i–lix`, subtractive & additive) encoders, decoders, and scribal slip generators |
| `sidera.horoscopes` | Multi-frame manuscript horoscope auditor comparing text positions against Swiss Ephemeris, *Almagest*, and empirical sidereal norms |
| `sidera.forensics` | Excess-of-revolution Ascendant chain auditor, Moon-pinned chart reconstruction, and multi-century horoscope blind dating |
| `sidera.conjunctions` | Meeus Table 31.A vs. linear 1901 Saturn–Jupiter conjunction series, 4-tier Persian mundane stack, `Y − Y₀` vs. `Y − Y₀ − 1` profections, `1°/yr` *qisma*, and fardārs |
| `sidera.geography` | Rising-sign longitude strips and historical/modern capital pivot bands |

---

## 2. Example CLI Commands

```bash
# Audit Emperor Hadrian's horoscope (L 76, AD 76-01-24) with Greek paleography scan
sidera verify-chart --preset hadrian_l76

# Compute exact Ptolemy Almagest 7-planet positions for Antoninus Year 2 (AD 139)
sidera almagest --date 0139-02-09 --time 04:45

# Convert a historical date across Nabonassar, Philip, Alexandrian, and Yazdijird eras
sidera era --date 76-01-24 --time 06:00 --calendar julian

# Inspect Egyptian, Ptolemaic, and Chaldean bounds & classical dignities
sidera bounds "18° Pisces 00'" --sect day

# Explore Greek Milesian or Medieval Latin Roman scribal neighbors (0–59)
sidera paleography 12 --script greek --max-val 29
sidera paleography 14 --script latin --max-val 29

# Audit Musa b. Nawbakht's 940-941-942 Ascendant chain at Baghdad
sidera chain "940=5° Gemini 30'" "941=17° Leo 00'" "942=20° Scorpio 46'" --lat 33.31

# Solve implied geographic latitude & nearest historical cities from (ASC, MC)
sidera asc-mc --asc "27° Libra 54'" --mc "24° Cancer 47'" --year 571

# Explore attested Arabic Abjad scribal neighbors for 17°
sidera abjad 17 --max-val 29

# Blind-date an undated medieval horoscope across centuries
sidera date --years 500:1100 --sun "0° Aries 00'" --moon "28° Leo 12'" --jupiter "13 35 27 Pisces" --saturn "9 07 09 Gemini"

# Compare constant-rate 1901 linear series against Meeus Table 31.A (122 rows)
sidera compare-appa

# Build the 4-tier Persian Mundane Stack for Tehran in 2025
sidera stack --year 2025 --lat 35.69 --lon 51.42
```

---

## 3. Reproducible Verification Scripts

```bash
# Perso-Arabic verification suite (Abu Ma'shar BRD & Musa b. Nawbakht PE)
python3 examples/verify_dykes_rd_pe.py

# Greek, Ptolemaic & Renaissance verification suite (Hadrian L 76, L 40, Almagest AD 139, 1504 Conjunction)
python3 examples/verify_greek_latin_horoscopes.py
```

---

## 4. Planned Roadmap

- **`v0.3` (`sidera.houses` & `sidera.zij`):** Historical 12-cusp house inverter (Porphyry, Alcabitius, Campanus, Regiomontanus, Placidus) and multi-*zīj* table parameter engine (Ptolemy *Handy Tables*, al-Khwārizmī, al-Battānī, Alfonsine, Persian *Zīj-i Īlkhānī* / Byzantine *Paradosis*) with focused per-tradition views.
- **`v0.4` (`sidera.directions`):** Exact spherical Primary Directions verification suite (cardinal OA/RA, Ptolemy/Placidus semi-arc direct & true mundane converse, Regiomontanus circles of position, rapt parallels, Bianchini & *in mundo* ray latitudes, and Naibod / Ptolemy / solar RA time keys).
- **`v0.5` (`sidera.courts` & `sidera.phasis`):** Early-modern court prognostication & medical decumbiture forensics, horizon phasis, fixed-star parans, and Babylonian Goal-Year cycles.
