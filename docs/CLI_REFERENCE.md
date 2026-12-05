# Sidera — Python Package & CLI Reference (`v1.0.0rc1`)

Every interactive calculation in the modular browser workbench (`web/index.html`) is backed by a deterministic, unit-tested Python library (`src/sidera/`) and command-line interface (`sidera`). All CLI subcommands accept `--json` for strict RFC 8259 JSON output (`allow_nan=False`), scholarly reporting commands support `--latex` or DISHAS/CSV export, and invalid inputs exit cleanly with `sidera: error: ...` and zero raw Python tracebacks.

For Sidera's four-layer design, mathematical invariants, open-corpus schema, and JS-vs-Python parity guarantees, see **[docs/ARCHITECTURE.md](ARCHITECTURE.md)**.

---

## 1. Module Overview

| Module | Layer | Purpose |
| :--- | :---: | :--- |
| `sidera.core` | 1 | Exact spherical astronomy (`oblique_ascension`, `solve_latitude_from_asc_mc`), zodiac degree parser/formatter |
| `sidera.ephem` | 1 | Swiss Ephemeris (`pyswisseph`) Julian/Gregorian wrapper with `1582-10-15` historical cutover handling |
| `sidera.eras` | 1 | Bidirectional conversions across Julian, Gregorian, Nabonassar, Philip Arrhidaeus, Augustus, Alexandrian/Diocletian, Seleucid, Yazdijird III, Byzantine Anno Mundi, and tabular Hijri eras |
| `sidera.ptolemy` | 2 | Analytical longitudinal models of Ptolemy's *Almagest* Books III–XI (Table IV.4 lunar rates, equants, Mercury crank, `1°/100 yr` planetary apogee precession) |
| `sidera.ptolemy_latitudes` | 2 | Full 3-D *Almagest* Book XIII planetary and lunar (`±5°00′`) ecliptic latitudes beside Ptolemy's revised *Handy Tables* latitude models (`Δβ = β_HT − β_Almagest`) |
| `sidera.zij` | 2 | Multi-*zīj* solar parameter engine (*Almagest*, *Handy Tables*, al-Khwārizmī, al-Battānī, Alfonsine, *Zīj-i Īlkhānī* / Byzantine *Paradosis*), DISHAS sexagesimal I/O, LNEC/LSQ table fitting, and 20-term Byzantine–Persian glossary |
| `sidera.historical_ephem` | 2 | 7-planet + Lunar Node (`Caput`/`Cauda`) ephemerides for *Almagest* (Book XIII `β`), *Handy Tables* (Philip 324 BC epoch, *HT* `β`), and *Alfonsine Tables* (Toledo 1252 + 8th-sphere trepidation), with Swiss Ephemeris comparison |
| `sidera.bounds` | 3 | Full `360°` Egyptian, Ptolemaic (Boll–Boer/Hübner *Apotelesmatika* I.21), and diurnal/nocturnal Chaldean bounds, Dorothean & Ptolemaic triplicities, sect, and whole-sign houses |
| `sidera.abjad` | 3 | Eastern Arabic *abjad* (`جُمَّل`) sexagesimal encoder (`0–59`) and paleographic neighbor generator (*rasm*, cursive table-hand, and ±10/±20 shifts) |
| `sidera.paleography` | 3 | Greek Milesian (`α–νθ`) and Medieval Latin Roman (`i–lix`, subtractive & additive) encoders, decoders, and scribal slip generators |
| `sidera.horoscopes` | 3 | Multi-frame manuscript horoscope auditor comparing text positions against Swiss Ephemeris, *Almagest*, and empirical sidereal norms, plus classical Lots |
| `sidera.forensics` | 3 | Excess-of-revolution Ascendant chain auditor, Moon-pinned chart reconstruction, and multi-century horoscope blind dating |
| `sidera.conjunctions` | 3 | Meeus Table 31.A vs. linear 1901 Saturn–Jupiter conjunction series, 4-tier Persian mundane stack, `Y − Y₀` vs. `Y − Y₀ − 1` profections, `1°/yr` *qisma*, and fardārs |
| `sidera.geography` | 3 | Rising-sign longitude strips and historical/modern capital pivot bands |
| `sidera.houses` | 3 | Eight historical 12-cusp house systems (Whole Sign, Equal, Porphyry, Alcabitius, Campanus, Regiomontanus, Placidus, Equatorial) and automated forensic house-system inverter |
| `sidera.directions` | 3 | Spherical Primary Directions (cardinal, semi-arc, Regiomontanus), rapt parallels & aspects, Francobacci 3-body mundane equidistance, Placidian crepusculine/twilight arcs, Bianchini & *in mundo* ray latitudes, bound circumambulation, 9 time keys, and 55 primary-source benchmarks |
| `sidera.phasis` | 3 | 30-star *Almagest* VII–VIII / J2000 bright-star catalogue with IAU precession, Ptolemy *Phaseis* / *Almagest* XIII.7 heliacal visibility (*arcus visionis*), parans, and Babylonian Goal-Year period audits |
| `sidera.courts` | 3 | Seasonal (*horae inaequales*) and Chaldean planetary hours, Galenic medical *decumbiture* (*critici dies* lunar crises), and Ptolemaic / Copernican / Tychonic / Bruno celestial-sphere & comet parallax comparator |
| `sidera.corpus` | 4 | Pure-Python JSON Schema Draft 2020-12 validator, loader, filter, and batch astronomical/house/paleographic verifier for the 30-chart Open Historical Horoscope Corpus (`data/horoscope_corpus_v1.json`) |
| `sidera.io_formats` | 4 | Plain-LaTeX critical-apparatus tables (`horoscope`, `houses`, `directions`) with balance checks, DISHAS-style JSON/CSV table round-trips, corpus CSV export, and `kanon`-style base-60 tuples |
| `sidera.cli` | 4 | Unified command-line interface (`sidera`) with `--json`, `--latex`, DISHAS/CSV export, and traceback-free error exits |

---

## 2. Core Horoscope, Chronology & Forensics Commands

```bash
# Print package version
sidera --version

# Audit Emperor Hadrian's horoscope (L 76, AD 76-01-24) with Greek paleography scan
sidera verify-chart --preset hadrian_l76

# Export the Hadrian L 76 audit directly as a LaTeX critical-apparatus table
sidera verify-chart --preset hadrian_l76 --latex

# Compute exact Ptolemy Almagest 7-planet positions for Antoninus Year 2 (AD 139)
sidera almagest --date 0139-02-09 --time 04:45

# Convert a historical date across Nabonassar, Philip, Alexandrian, Byzantine, and Yazdijird eras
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

## 3. Historical Houses (`sidera houses`)

Compute all 12 cusps under any of eight historical house divisions (`whole_sign`, `equal`, `porphyry`, `alcabitius`, `campanus`, `regiomontanus`, `placidus`, `equatorial`), forensically rank every system against manuscript cusps, or emit a LaTeX table via `--latex`.

```bash
# Compute 12 Regiomontanus house cusps from RAMC and geographic latitude
sidera houses --ramc 82.175 --lat 45.0 --obliquity 23.5 --system regiomontanus

# Emit the computed 12-cusp table as LaTeX
sidera houses --ramc 82.175 --lat 45.0 --obliquity 23.5 --system regiomontanus --latex

# Compute Alcabitius cusps directly from manuscript (ASC, MC)
sidera houses --asc "24°15' Virgo" --mc "22°40' Gemini" --system alcabitius

# Forensically identify which house system produced a built-in historical benchmark (JSON or LaTeX)
sidera houses --identify --benchmark regiomontanus_prob14_1559 --json
sidera houses --identify --benchmark regiomontanus_prob14_1559 --latex

# Rank all 8 house systems against arbitrary manuscript cusps
sidera houses --identify --obliquity 23.5 --cusp "1=24°15' Virgo" "10=22°40' Gemini" "11=27°23' Cancer" "12=27°41' Leo"
```

---

## 4. Historical *Zīj* Solar Tables & Multi-Table 7-Planet Comparison (`sidera zij`, `sidera ephem-compare`)

### Solar *Zīj* Engine & Sexagesimals (`sidera zij`)

```bash
# Compute the solar longitude under the Zij-i Ilkhani / Byzantine Paradosis (AD 1352)
sidera zij --date 1352-12-25 --time 12:00 --calendar julian --model ilkhani_paradosis

# Compare all 6 historical zij solar traditions side-by-side against Swiss Ephemeris
sidera zij --date 1352-12-25 --time 12:00 --calendar julian --compare --json

# Convert between DISHAS base-60 sexagesimal notation and decimal degrees
sidera zij --sexag "0;59,8,19,36"
sidera zij --sexag 23.55833333

# Print the 20-term Byzantine Greek / Perso-Arabic zij column glossary
sidera zij --glossary
```

### Full 7-Planet + Lunar Node & Latitude Comparison (`sidera ephem-compare`)

Compare all seven classical planets plus `AscendingNode` (`Caput Draconis`) and `DescendingNode` (`Cauda Draconis`) across **Swiss Ephemeris**, **Ptolemy *Almagest*** (with Book XIII `β`), **Ptolemy *Handy Tables*** (Philip 324 BC epoch, with *Handy Tables* `β`), and the **Alfonsine Tables** (Toledo 1252 epoch + 8th-sphere linear precession and `±9°` trepidation). Pass `--latitudes` to print the side-by-side ecliptic latitude table (`Δβ = β_HT − β_Almagest`).

```bash
# Compare all 7 planets + Lunar Nodes and Book XIII vs. Handy Tables latitudes on the 1504 Cancer conjunction
sidera ephem-compare --date 1504-05-25 --latitudes

# Emit machine-readable JSON (includes longitudes, latitudes, Alfonsine 8th-sphere precession, and provenance)
sidera ephem-compare --date 1504-05-25 --time 12:00 --calendar julian --latitudes --json

# Evaluate at the Philip Arrhidaeus Handy Tables epoch (324 BC Nov 12, astronomical year -323)
sidera ephem-compare --date -0323-11-12 --time 10:00 --calendar julian --latitudes
```

---

## 5. Open Historical Horoscope Corpus & Interchange (`sidera corpus`)

Inspect, filter, batch-verify, and export Sidera's schema-validated 30-chart corpus (`754 BCE` – `AD 1661`) across `hellenistic_greek`, `byzantine`, `perso_arabic`, `medieval_latin`, and `renaissance_latin` traditions.

```bash
# List all 30 charts in the corpus, or filter by tradition / category
sidera corpus --list
sidera corpus --list --tradition renaissance_latin
sidera corpus --list --category nativity --json

# Inspect a single chart record together with its live astronomical, house, and paleographic audit
sidera corpus --show placidus_mantua_1609
sidera corpus --show hadrian_l76 --json

# Run full schema, astronomical, (ASC, MC) latitude, house-system, and paleographic verification across all 30 charts
sidera corpus --verify-all
sidera corpus --verify-all --tradition renaissance_latin --json

# Export a corpus chart as plain-LaTeX critical-apparatus table(s) (horoscope audit and/or house ranking)
sidera corpus --export-latex hadrian_l76
sidera corpus --export-latex placidus_mantua_1609 --json

# Export DISHAS-style sexagesimal/decimal JSON tables (single chart or full/filtered corpus)
sidera corpus --export-dishas hadrian_l76
sidera corpus --export-dishas --tradition hellenistic_greek
sidera corpus --export-dishas

# Export the corpus as a flat CSV table (one row per chart and attested/stored point)
sidera corpus --export-csv
```

---

## 6. Spherical Primary Directions (`sidera directions`)

Compute Primary Directions across three classical pole systems (`cardinal`, `semi_arc`, `regiomontanus`), three motion conventions (`direct`, `converse_true`, `converse_prenatal`), four ray-latitude modes (`ecliptic_zero`, `body_lat_zero_rays`, `bianchini`, `in_mundo`), and nine time keys (`ptolemy_equatorial`, `ptolemy_julian`, `ptolemy_360`, `naibod`, `true_solar_ra`, `true_solar_lon`, `placidus_solar_rate`, `cardano`, `custom`), plus rapt parallels (`--rapt`), circumambulation through bounds (`--bounds`), Placidian crepusculine/twilight arcs (`--twilight`), LaTeX output (`--latex`), and 55 primary-source benchmarks (`PD_BENCHMARKS`).

```bash
# Run all 55 primary-source benchmarks (Balbillus, Ptolemy, Cardano, Regiomontanus, Morin, Placidus, Francobacci, Partridge)
sidera directions --benchmark all

# Run a single named benchmark as JSON or LaTeX
sidera directions --benchmark regio1559_pole --json
sidera directions --benchmark francobacci1675_rome_moo_mer_jup --latex

# Scan Ptolemy/Placidus semi-arc direct Primary Directions with the Naibod key (text or LaTeX)
sidera directions --date 1638-09-05 --time 11:11 --lat 48.90 --lon 2.09 --pole semi_arc --motion direct --key naibod
sidera directions --date 1638-09-05 --time 11:11 --lat 48.90 --lon 2.09 --max-arc 25 --latex

# Scan Regiomontanus true mundane converse directions (Louis XIV example)
sidera directions --date 1638-09-05 --time 11:11 --lat 48.90 --lon 2.09 --pole regiomontanus --motion converse_true --key naibod --json

# Compute Placidian Crepusculine / Parallel-of-Twilight arcs for sub-horizon significators (Partridge 1790 method)
sidera directions --date 1599-04-25 --time 03:00 --calendar julian --lat 52.0 --lon -0.18 --twilight --sig Sun --max-arc 60
sidera directions --date 1599-04-25 --time 03:00 --calendar julian --lat 52.0 --lon -0.18 --twilight --twilight-depression 18 --twilight-mode auto --sig Sun --max-arc 60 --latex

# Compute rapt parallels and contraparallels for a chart
sidera directions --date 1599-04-25 --time 03:00 --calendar julian --lat 52.37 --lon -0.18 --rapt --max-arc 60 --json

# Circumambulate (distribute) the Ascendant through Egyptian bounds
sidera directions --date 1638-09-05 --time 11:11 --lat 48.90 --lon 2.09 --pole cardinal --bounds egyptian --max-arc 60
```

---

## 7. Fixed Stars, Heliacal Visibility, Parans & Goal-Year Audits (`sidera phasis`)

Inspect the 30-star *Almagest* VII–VIII / J2000 bright-star catalogue, test single-night or full-year heliacal visibility (*arcus visionis*), find bright-star *paranatellonta* (parans) with the seven classical planets, and audit Babylonian Goal-Year planetary return periods (`Saturn` 59 yr, `Jupiter` 71/83 yr, `Mars` 47/79 yr, `Venus` 8 yr, `Mercury` 46 yr, `Moon` 18 yr Saros).

```bash
# List the 30-star Almagest / J2000 bright-star catalogue (add --date to precess)
sidera phasis --stars
sidera phasis --stars --star Regulus --date 1530-01-01 --json

# Check heliacal rising/setting visibility on a specific date and latitude
sidera phasis --date 0139-07-19 --calendar julian --lat 29.85 --lon 31.25 --star Sirius

# Scan a full calendar year for Sirius's heliacal rising and setting at Memphis (AD 139)
sidera phasis --date 0139-01-01 --calendar julian --lat 29.85 --lon 31.25 --star Sirius --year-scan --json

# Find bright-star parans with the seven classical planets within 0.5° RAMC
sidera phasis --parans --date 2000-01-01 --lat 40.0 --lon 0.0 --orb 0.5 --json

# Audit Babylonian Goal-Year return periods for Saturn or all six bodies
sidera phasis --goal-year Saturn --date 2024-06-01
sidera phasis --goal-year all --date=-0300-03-01 --calendar julian --json
```

---

## 8. Renaissance Court Practice, Decumbiture & Cosmology (`sidera courts`)

Compute seasonal (*horae inaequales*) and Chaldean planetary hours (`--time` defaults to local mean time via `--time-scale lmt`; pass `--time-scale ut` for Universal Time), trace Galenic medical *decumbiture* (*critici dies*) lunar crises, and compare Ptolemaic nested spheres against Copernican, Tychonic, and Bruno cosmological geometry and comet parallax bounds.

```bash
# Verify Hieronymus Wolf's 1558-01-01 10:15 LMT Augsburg letter (Saturday, 4th day hour, Sun)
sidera courts --hours --date 1558-01-01 --time 10:15 --calendar julian --lat 48.1333 --lon 10.90

# Include the full 24-hour planetary-day table as JSON
sidera courts --hours --table --date 0215-06-23 --time 01:46 --calendar julian --lat 33.6667 --lon 35.5 --json

# Compute Galenic critici dies (45° octants, 7th/14th/21st-day crises, lunar return) for a Milan decumbiture
sidera courts --decumbiture --date 1500-03-01 --time 09:00 --calendar julian --lat 45.46 --lon 9.19 --json

# Compare Ptolemaic nested spheres, Copernican AU ratios, Tycho's Mars-Sun intersection, and stellar parallax
sidera courts --cosmology

# Test Tycho Brahe's 1577 Great Comet parallax upper bound (< 15 arcmin -> strictly supralunar)
sidera courts --comet-parallax 15 --json

# Run the full cosmological comparison together with a comet parallax test
sidera courts --cosmology --comet-parallax 15 --json
```

---

## 9. Reproducible Verification Scripts

```bash
# Perso-Arabic verification suite (Abu Ma'shar BRD & Musa b. Nawbakht PE)
python3 examples/verify_dykes_rd_pe.py

# Greek, Ptolemaic & Renaissance verification suite (Hadrian L 76, L 40, Almagest AD 139, 1504 Conjunction)
python3 examples/verify_greek_latin_horoscopes.py

# Spherical Primary Directions primary-source benchmark suite (55 benchmarks across 8 historical authors)
python3 examples/verify_primary_directions.py

# Fixed-star phasis, parans, Babylonian Goal-Year, planetary hours, decumbiture & cosmology suite
python3 examples/verify_renaissance_and_phasis.py
```
