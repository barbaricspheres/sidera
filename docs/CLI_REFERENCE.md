# Sidera — Python Package & CLI Reference (`v1.3.0`)

Every interactive calculation in the modular browser workbench (`web/index.html`) is backed by a deterministic, unit-tested Python library (`src/sidera/`) and command-line interface (`sidera`). All CLI subcommands accept `--json` for strict RFC 8259 JSON output (`allow_nan=False`), scholarly reporting commands support `--latex` (verified balanced via `latex_is_balanced`) or DISHAS/CSV export, and invalid inputs exit cleanly with `sidera: error: ...` and zero raw Python tracebacks.

For Sidera's four-layer design, mathematical invariants, 125-chart open-corpus schema, modular 7-asset `web/` workbench, and JS-vs-Python parity guarantees, see **[docs/ARCHITECTURE.md](ARCHITECTURE.md)**.

---

## 1. Module Overview (27 Library Modules + CLI)

| Module | Layer | Purpose |
| :--- | :---: | :--- |
| `sidera.core` | 1 | Exact spherical astronomy (`oblique_ascension`, `solve_latitude_from_asc_mc`), zodiac degree parser/formatter |
| `sidera.ephem` | 1 | Swiss Ephemeris (`pyswisseph`) Julian/Gregorian wrapper with `1582-10-15` historical cutover handling |
| `sidera.eras` | 1 | Bidirectional conversions across Julian, Gregorian, Nabonassar, Philip Arrhidaeus, Augustus, Alexandrian/Diocletian, Seleucid, Yazdijird III, Byzantine Anno Mundi, and tabular Hijri eras |
| `sidera.ptolemy` | 2 | Analytical longitudinal models of Ptolemy's *Almagest* Books III–XI (Table IV.4 lunar rates, equants, Mercury crank, `1°/100 yr` planetary apogee precession) |
| `sidera.ptolemy_latitudes` | 2 | Full 3-D *Almagest* Book XIII planetary and lunar (`±5°00′`) ecliptic latitudes beside Ptolemy's revised *Handy Tables* latitude models (`Δβ = β_HT − β_Almagest`) |
| `sidera.zij` | 2 | Multi-*zīj* solar parameter engine (*Almagest*, *Handy Tables*, al-Khwārizmī, al-Battānī, Alfonsine, *Zīj-i Īlkhānī* / Byzantine *Paradosis*), DISHAS sexagesimal I/O, LNEC/LSQ table fitting, and 20-term Byzantine–Persian glossary |
| `sidera.historical_ephem` | 2 | **Eight-engine** 7-planet + Lunar Node (`Caput`/`Cauda`) ephemeris suite & forensic classifier (`classify_ephemeris_tradition`): *Almagest* (Book XIII `β`), *Handy Tables* (`324 BC` Philip epoch, *HT* `β`), **al-Battānī *Zīj al-Ṣābiʾ*** (Raqqa `1191` Seleucid), **Toledan Tables** (al-Zarqālī `ca. 1080`, Thābit ibn Qurra pure `±10°45′` trepidation), **Ratdolt 1483 Parisian Alfonsine Tables** (`68` Toledo radices, `13` daily motions, `60°` *signa physica*), **Erasmus Reinhold 1551 *Prutenicae Tabulae*** (Copernican libration, Königsberg radices), **Johannes Kepler 1627 *Tabulae Rudolphinae*** (elliptical orbits, Uraniborg radices, Tycho lunar variation/annual equation, Mars *Astronomia Nova* `~8′` vicarious-vs-ellipse proof), and **Swiss Ephemeris** (modern reference) |
| `sidera.sphaera` | 2 | Classical *De Sphaera* & historical geodesy: *Almagest* II.6 39 parallels, Sacrobosco's 7 *climata*, 40 curated *Noteworthy Cities*, meridian noon offsets, ~`1.4×` Mediterranean longitude-stretch OLS regression, `12p`/`7p`/`60p` gnomonics (*umbra recta/versa*), *Analemma* 3-plane spherical triad, and Ptolemy's 9-ring *Meteoroscope* (`2023`) |
| `sidera.mercator` | 2 | Stereographic planispheric astrolabe geometry (Ptolemy *Planisphaerium* `r_can * r_cap == r_eq²`, ecliptic rete, almucantars, azimuths, 3-point nocturnal unequal-hour arcs, Louvain rete stars), Mercator (`1541`/`1569`) conformal isometric latitude & loxodrome vs. orthodrome, Edward Wright (`1599`) `1′` secant-sum meridional parts, and Mercator (`1569`) *Chronologia* 10-eclipse syzygy/visibility verifier |
| `sidera.babylonian` | 2 | Exact `fractions.Fraction`-backed Babylonian arithmetic astronomy (zero floating-point drift): base-60 rationals & regular reciprocals, System A synodic step engines (`Solar 2783/225`, `Jupiter 391/36`, `Saturn 256/9`, `Mars 133/18`), System B reflecting zigzag series & noisy-tablet parameter fitter, `360 UŠ` rising-time (`anaphora`) schemes, `×12` vs. `×13` *dodekatemoria* discriminator, cubits/fingers, and 31 Sachs–Hunger Normal Stars |
| `sidera.bianchini` | 2 | Giovanni Bianchini (`1495`, Venice) 8th-sphere precession & variable obliquity (`[23°28′, 23°52′]`), planetary rays *cum latitudine* (`β cos θ` vs. exact spherical great-circle ecliptic intersection), double-entry *radiatio* tables & bilinear accuracy, 2-D mixed partial finite-difference (`Δ²_xy`) table forensics (localizing real 1495 Bevilaqua printer errata), and 4 Ferrara court benchmarks |
| `sidera.bruno_galileo` | 2 | Naṣīr al-Dīn al-Ṭūsī / Copernicus *De revolutionibus* III.4 double-epicycle rectilinear libration (`|y| < 1e-15`), Tycho Brahe's anti-Copernican giant-star diameter paradox (`R_star >= 1.0 AU`), Giordano Bruno's *De immenso* (`1591`) dark-*terra* exoplanet optical visibility & glare-merging proof, Galileo's *Sidereus Nuncius* (`1610`) lunar mountain altitude (`4.99` Italian miles) and 4 Medicean satellites (`Io, Europa, Ganymede, Callisto`, matching `8/8` Padua `7–15 Jan 1610` logs) |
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
| `sidera.iatro` | 3 | Bologna iatromathematics & Graeco-Arabic pharmacological metrology: Magini (`1607`) 16-station (`22.5°`) anomalistic lunar *Dies Critici* vs. Galen's Medicinal Month & 4 Venice printed benchmarks, al-Kindī's `2^k` compound-degree pharmacology (*De gradibus*), Jābirian `1:3:5:8 = 17` *mīzān al-ḥurūf* ("Balance of Letters"), and classical *melothesia* / *phlebotomia* lunar-sign safety audit |
| `sidera.revolutions` | 3 | Historical solar revolutions (*faḍl al-dawr* `360° × (Y − 365)` exact `Fraction` tables across 7 tropical & sidereal canons), exact Swiss Ephemeris solar returns, forensic revolution canon classifier, annual/monthly/daily profections, 75-yr *firdāriyya* (diurnal + both nocturnal node variants), and Vettius Valens 129-month *decennials* |
| `sidera.corpus` | 4 | Pure-Python JSON Schema Draft 2020-12 validator, loader, filter, browser bundle exporter (`export_browser_corpus_js`), and batch astronomical, 8-engine ephemeris-tradition, house-canon, and paleographic verifier for the **125-chart** Open Historical Horoscope Sylloge (`data/horoscope_corpus_v1.json`) across 6 traditions and 6 categories |
| `sidera.io_formats` | 4 | Plain-LaTeX critical-apparatus tables (`horoscope`, `houses`, `directions`, and `booktabs` numerical `export_latex_critical_table` with `Δ¹`/`Δ²` and `†` outlier footnotes), DISHAS-style JSON/CSV table round-trips, corpus CSV export, and `kanon`-style base-60 tuples |
| `sidera.cli` | 4 | Unified command-line interface (`sidera`) with `--json`, `--latex`, DISHAS/CSV export, 8-engine ephemeris classification + `--mars-vicarious`, `bianchini`, `bruno-galileo`, `revolutions`, `mercator`, `iatro`, `sphaera`, `babylonian`, `table-audit`, and traceback-free error exits |

---

## 2. Core Horoscope, Chronology & Forensics Commands

```bash
# Print package version (sidera 1.3.0)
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

## 4. Eight-Engine Historical Ephemerides, *Zīj* Solar Tables & Table Forensics (`sidera zij`, `sidera ephem-compare`, `sidera table-audit`)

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

### Eight-Engine Ephemeris Comparison, Forensic Classifier & Mars `8′` Proof (`sidera ephem-compare`)

Compare all seven classical planets plus `AscendingNode` (`Caput Draconis`) and `DescendingNode` (`Cauda Draconis`) across all **eight engines**: **Almagest** (Book XIII `β`), **Handy Tables** (`324 BC` Philip epoch, *HT* `β`), **al-Battānī *Zīj al-Ṣābiʾ*** (Raqqa `1191` Seleucid), **Toledan Tables** (al-Zarqālī `ca. 1080`, Thābit ibn Qurra pure `±10°45′` trepidation), **Ratdolt 1483 Parisian Alfonsine Tables** (`--radix-mode parisian_1483`, default), **Erasmus Reinhold 1551 *Prutenicae Tabulae*** (Copernican libration & Königsberg radices), **Johannes Kepler 1627 *Tabulae Rudolphinae*** (elliptical orbits, Uraniborg radices, Tycho lunar variation), and **Swiss Ephemeris** (modern reference).

Pass `--classify` (with inline JSON, a JSON file path, a corpus chart ID, or paired with `--chart-id ID`) to rank all eight engines by circular angular RMS, median/max residual, and systematic bias. Pass `--mars-vicarious [M_DEG]` to run Kepler's *Astronomia Nova* (`1609`) Ch. 16–58 Mars circular vicarious-vs-ellipse `~8′` octant proof, `--alfonsine-eras` for the 17-table `ΔJD × daily_rate == Δradix` proof, or `--latex` for balanced LaTeX output.

```bash
# Compare all 8 engines + Book XIII vs. Handy Tables latitudes for Duke Albrecht (1490-05-17)
sidera ephem-compare --date 1490-05-17 --time 10:56 --calendar julian --latitudes

# Run Kepler's Astronomia Nova Mars ~8' circular vicarious-vs-ellipse octant proof (text, JSON, or LaTeX)
sidera ephem-compare --mars-vicarious
sidera ephem-compare --mars-vicarious 45 --json
sidera ephem-compare --mars-vicarious --latex

# Forensically classify charts from the 125-chart Sylloge across all 8 engines
sidera ephem-compare --classify --chart-id reinhold_1551_duke_albrecht_1490
sidera ephem-compare --classify --chart-id morin_1661_richelieu --json
sidera ephem-compare --classify --chart-id gaurico_1552_michelangelo --latex

# Forensically classify arbitrary observed longitudes passed as inline JSON
sidera ephem-compare --date 1490-05-17 --time 09:34 --calendar julian \
  --classify '{"Sun": 64.86, "Moon": 42.34, "Saturn": 297.39, "Jupiter": 48.28, "Mars": 37.58}' --json

# Verify the 1483 Ratdolt cross-era consistency proof alone (JSON or text)
sidera ephem-compare --alfonsine-eras --json

# Evaluate at the Philip Arrhidaeus Handy Tables epoch (324 BC Nov 12, astronomical year -323)
sidera ephem-compare --date -0323-11-12 --time 10:00 --calendar julian --latitudes
```

### Manuscript Table Forensics & Critical Apparatus (`sidera table-audit`)

```bash
# Audit the default Almagest I.14 declination fragment and emit a balanced booktabs LaTeX critical table
sidera table-audit --latex

# Inspect the Almagest I.14 declination LNEC audit or Babylonian System B zigzag audit as JSON
sidera table-audit --preset almagest_declination --json
sidera table-audit --preset babylonian_zigzag --json

# Audit an inline sexagesimal table via System B zigzag recovery and export LaTeX
sidera table-audit --mode zigzag --entries "11;05,05|11;41,05|12;17,05|12;53,05|13;59,05|14;05,05|14;41,05|15;15,05|14;39,05|14;03,05" --latex

# Audit an external CSV or DISHAS JSON file with a custom 1.5-arcminute outlier threshold
sidera table-audit --file path/to/declinations.csv --mode declination --outlier-arcmin 1.5 --json
```

---

## 5. Giovanni Bianchini (`1495`) Rays *Cum Latitudine* & 2-D Table Forensics (`sidera bianchini`)

Compute Giovanni Bianchini's (`1495`, Venice) 8th-sphere precession and variable obliquity (`--precession YEAR`), evaluate planetary aspect rays *cum latitudine* via Bianchini's cosine law (`β cos θ`) alongside exact spherical ecliptic intersections (`--ray LON LAT ASPECT`), build and measure double-entry *radiatio* tables (`--table ASPECT`), localize isolated scribal corruptions via 2-D mixed partial finite differences `Δ²_xy` (`--audit-2d [FILE]`, defaulting to the genuine 1495 *Tabula proportionum* slice), and run all 4 Ferrara court benchmarks (`--ferrara`). Running `sidera bianchini` with no flags runs `--ferrara` and `--precession 1446.449`.

```bash
# Verify all 4 Ferrara court benchmarks and 1446 precession/apogee (default)
sidera bianchini
sidera bianchini --ferrara --latex

# Compute a sinister sextile (+60°) ray cum latitudine at (120°, +4.0°)
sidera bianchini --ray 120 4.0 60
sidera bianchini --ray 120 -4.0 120 --phi 44.83 --json

# Generate a 36x17 double-entry radiatio table and check bilinear interpolation accuracy (< 1')
sidera bianchini --table 60 --json
sidera bianchini --table 60 --latex

# Run 2-D mixed-difference (Δ²_xy) forensics on the 1495 Tabula proportionum slice or an external file
sidera bianchini --audit-2d
sidera bianchini --audit-2d path/to/double_entry.csv --json
```

---

## 6. Tusi Couple, Giordano Bruno (`1591`) & Galileo Galilei (`1610`) (`sidera bruno-galileo`)

Evaluate Naṣīr al-Dīn al-Ṭūsī / Copernicus *De revolutionibus* III.4 double-epicycle rectilinear libration (`--tusi ANGLE`), quantify Tycho Brahe's anti-Copernican giant-star parallax paradox (`--tycho-paradox`), prove Giordano Bruno's *De immenso* (`1591`) optical glare-merging invisibility of dark *terrae* around distant *soles* (`--bruno-exoplanet DIST_PC`), compute Galileo's *Sidereus Nuncius* (`1610`) lunar mountain height (`--lunar-mountain FRAC`), compute apparent East/West elongations of Jupiter's four Medicean satellites (`--medicean DATE`), and audit Galileo's full 8-entry January 7–15, 1610 Padua log (`--padua-1610`, default when no flags given).

```bash
# Audit all 8 Padua Jan 7-15, 1610 Sidereus Nuncius satellite observations (default)
sidera bruno-galileo
sidera bruno-galileo --padua-1610 --latex

# Compute Medicean satellite elongations & Laplace resonance for 1610-01-15 19:00 UT
sidera bruno-galileo --medicean 1610-01-15 --time 19:00 --json

# Compute Galileo's lunar mountain proof (d = 1/20 D_moon -> 4.9876 > 4 Italian miles)
sidera bruno-galileo --lunar-mountain 0.05
sidera bruno-galileo --lunar-mountain 0.05 --latex

# Quantify Tycho's giant-star paradox & Bruno's exoplanet optical visibility at 1.34 pc
sidera bruno-galileo --tycho-paradox --bruno-exoplanet 1.34 --json

# Verify al-Tusi / Copernicus III.4 rectilinear libration (|y| < 1e-15 across 360°)
sidera bruno-galileo --tusi 60 --json
```

---

## 7. Solar Revolutions (*Faḍl al-dawr*), Profections, *Firdāriyya* & Valens *Decennials* (`sidera revolutions`)

Inspect all seven historical *excess of revolution* (`360° × (Y − 365)`) canons (`--excess`, default), compute exact Swiss Ephemeris solar returns beside tabulated historical RAMCs (`--return NATAL_DATE YEARS`), forensically classify manuscript revolutions against tropical (*Battānī*, *Alfonsine*, *Prutenic*) and sidereal (*Zīj al-Shāh*, *Sūryasiddhānta* / *Tājika*) canons (`--classify NATAL_RAMC RETURN_RAMC YEARS`), evaluate classical annual/monthly/daily profections (`--profection AGE`), compute 75-year diurnal and nocturnal *firdāriyya* schedules (`--firdaria AGE`), and evaluate Vettius Valens's 129-month *decennials* (`--decennials AGE`).

```bash
# Display all 7 historical excess-of-revolution canons (default)
sidera revolutions
sidera revolutions --excess --latex

# Solve exact solar return + tabulated Alfonsine revolution RAMC for 1475-03-06 + 10 yr
sidera revolutions --return 1475-03-06 10 --calendar julian --lat 43.63 --lon 11.98 --json

# Forensically classify whether a manuscript revolution used tropical or sidereal excess
sidera revolutions --classify 100.0 253.1658 10
sidera revolutions --classify 100.0 311.5 10 --latex

# Compute annual (discrete & continuous), monthly, and daily profections at age 12.25
sidera revolutions --profection 12.25 --natal-lon "15° Scorpio" --json

# Compute 75-year Persian/Arabic firdariyya (diurnal or nocturnal node variants)
sidera revolutions --firdaria 25.0 --sect diurnal
sidera revolutions --firdaria 40.0 --sect nocturnal_embedded_nodes --json

# Compute Vettius Valens 129-month decennials at age 15 (360-day Egyptian or Julian basis)
sidera revolutions --decennials 15.0 --starter Sun --year-basis egyptian_360 --json
```

---

## 8. *De Sphaera*, *Noteworthy Cities* & Gnomonics (`sidera sphaera`)

```bash
# Display Sacrobosco's seven canonical climata (text, JSON, or LaTeX)
sidera sphaera
sidera sphaera --climes --latex

# Display Ptolemy's 39 Almagest II.6 parallels with 60p solstitial/equinoctial shadows
sidera sphaera --parallels

# Inspect latitude properties and invert longest daylight (Rhodes 14.5h -> 36°01' N)
sidera sphaera --lat 36.0
sidera sphaera --daylight 14.5 --json

# List all 40 curated historical cities and compute meridian noon offsets
sidera sphaera --cities
sidera sphaera --city-offset Alexandria Toledo --json

# Run the Halma 1822 Mediterranean longitude-stretch regression (~1.39x OLS / ~1.42x anchored, R^2=0.990)
sidera sphaera --stretch
sidera sphaera --stretch --anchor Alexandria --latex

# Compute umbra recta / umbra versa shadow ratios and solve Ptolemy's 9-ring Meteoroscope
sidera sphaera --gnomon 30 --gnomon-parts 12
sidera sphaera --meteoroscope 120 --ecl-lat 2.5 --lat 31.0 --lst 95.0 --json
```

---

## 9. Planispheric Astrolabe, Mercator Cartography & *Chronologia* Eclipses (`sidera mercator`)

```bash
# Audit all 10 Mercator (1569) Chronologia & Almagest historical eclipse benchmarks
sidera mercator
sidera mercator --eclipses --latex

# Audit a single named Chronologia eclipse or an arbitrary approximate Julian Day
sidera mercator --eclipse mardokempados_721bc --json
sidera mercator --eclipse 1458156.3 --kind lunar --observer-lat 32.54 --observer-lon 44.42

# Compute stereographic planispheric astrolabe plate geometry for Louvain (50.88° N) or Reichenau (48° N)
sidera mercator --astrolabe 50.88 --obliquity 23.5
sidera mercator --astrolabe 48.0 --latex

# Compare Mercator rhumb-line loxodrome vs. great-circle orthodrome (Duisburg -> New York)
sidera mercator --loxodrome 51.43 6.76 40.71 -74.01 --json

# Compute Edward Wright (1599) 1' secant-sum meridional parts vs. exact Mercator ln tan at 60° N
sidera mercator --wright 60 --step-arcmin 1.0 --latex
```

---

## 10. Bologna Iatromathematics, al-Kindī Pharmacology & Jābirian *Mīzān* (`sidera iatro`)

```bash
# Display Magini's 1606 perigee vs. 1553 apogee crisis shift and verify all 4 Magini (1607) benchmarks
sidera iatro

# Compute Magini's 16-station anomalistic lunar Dies Critici for 1606-01-01 12:00 Bologna (+1h)
sidera iatro --dies-critici 1606-01-01 --time 12:00 --tz 1.0
sidera iatro --dies-critici 1606-01-01 --time 12:00 --tz 1.0 --latex

# Compute al-Kindi 2^k compound degree from hot and cold parts (e.g. 4:1 -> 2nd degree hot)
sidera iatro --alkindi 4 1 --json

# Decompose an Arabic root/metal via Jabirian 1:3:5:8 = 17 mizan al-huruf (ذهب gold)
sidera iatro --mizan "ذهب" --scheme kraus --json
sidera iatro --mizan "ذهب" --latex

# Inspect classical zodiacal melothesia (by ecliptic longitude or sign) and phlebotomia safety
sidera iatro --melothesia 15.0
sidera iatro --melothesia Scorpio --json
sidera iatro --dies-critici 1606-01-01 --time 12:00 --tz 1.0 --phlebotomy kidneys
```

---

## 11. Babylonian Arithmetic Astronomy (`sidera babylonian`)

```bash
# Display Babylon System A (3:2, 360 US) or all five anaphora rising-time schemes
sidera babylonian
sidera babylonian --rising-times alexandria_system_a --sun-lon "15° Aries" --hours-since-sunrise 4.0
sidera babylonian --rising-times all --json

# Compute exact x12 vs x13 dodekatemoria and discriminate against an observed target longitude
sidera babylonian --dodekatemoria "12° Taurus" --target "6° Libra" --json

# Generate exact System A Solar Column B (P = 2783/225 = 12;22,8) or Jupiter 2-zone steps
sidera babylonian --system-a-sun --steps 13
sidera babylonian --system-a jupiter_2zone --lon0 "25;0" --steps 12 --latex

# Generate exact System B reflecting zigzag series (built-in or custom m/M/d)
sidera babylonian --zigzag lunar_b_velocity --steps 14 --json
sidera babylonian --zigzag custom --z-min "11;05,05" --z-max "15;16,05" --z-step "0;36" --steps 12

# Test base-60 sexagesimal regularity & reciprocals, or list the 31 Babylonian Normal Stars
sidera babylonian --regular 729
sidera babylonian --normal-stars --json
```

---

## 12. 125-Chart Open Historical Horoscope Sylloge & Interchange (`sidera corpus`)

Inspect, filter, batch-verify, summarize, and export Sidera's schema-validated **125-chart** Sylloge (`754 BCE` – `AD 1661`) across six traditions (`babylonian`, `hellenistic_greek`, `byzantine`, `perso_arabic`, `medieval_latin`, `renaissance_latin`) and six categories (`nativity`, `mundane_ingress`, `conjunction`, `foundation`, `ephemeris_reference`, `decumbiture`), covering `cuneiform`, `greek`, `arabic`, and `latin` numeral round-trip checks, 4 house canons, and automated **8-engine** ephemeris-tradition forensics.

```bash
# List all 125 charts in the Sylloge, or filter by tradition / category
sidera corpus --list
sidera corpus --list --tradition babylonian
sidera corpus --list --category decumbiture --json

# Inspect a single chart record together with its live astronomical, ephemeris, house, and paleographic audit
sidera corpus --show reinhold_1551_duke_albrecht_1490
sidera corpus --show morin_1661_richelieu --json

# Run full schema, astronomical, 8-engine ephemeris, (ASC, MC) latitude, house-system, and paleographic audit (125/125)
sidera corpus --verify-all
sidera corpus --verify-all --tradition renaissance_latin --json

# Report 8-engine ephemeris-tradition and house-canon breakdown across all 125 charts (text, JSON, or LaTeX)
sidera corpus --ephem-summary
sidera corpus --ephem-summary --json
sidera corpus --ephem-summary --latex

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

## 13. Spherical Primary Directions (`sidera directions`)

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

## 14. Fixed Stars, Heliacal Visibility, Parans & Goal-Year Audits (`sidera phasis`)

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

## 15. Renaissance Court Practice, Decumbiture & Cosmology (`sidera courts`)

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
```

---

## 16. Seven Reproducible Verification Scripts

```bash
# 1. Perso-Arabic verification suite (Abu Ma'shar BRD & Musa b. Nawbakht PE)
python3 examples/verify_dykes_rd_pe.py

# 2. Greek, Ptolemaic & Renaissance verification suite (Hadrian L 76, L 40, Almagest AD 139, 1504 Conjunction)
python3 examples/verify_greek_latin_horoscopes.py

# 3. Spherical Primary Directions primary-source benchmark suite (55 benchmarks across 8 historical authors)
python3 examples/verify_primary_directions.py

# 4. Fixed-star phasis, parans, Babylonian Goal-Year, planetary hours, decumbiture & cosmology suite
python3 examples/verify_renaissance_and_phasis.py

# 5. v1.1.0 suite: Ratdolt 1483 Parisian Alfonsine era proof, De Sphaera/Cities/Meteoroscope,
#    Babylonian System A/B & dodekatemoria, and Open Historical Horoscope Corpus check
python3 examples/verify_sphaera_babylonian_alfonsine.py

# 6. v1.2.0 suite: Multi-engine historical ephemeris separation, Planisphaerium astrolabe &
#    Mercator/Wright 1599 + Chronologia eclipses, Magini 1607 Dies Critici / al-Kindi / Jabir mizan
python3 examples/verify_mercator_prutenic_iatro_100charts.py

# 7. v1.3.0 suite: 8-engine Toledan 1080 + Kepler Rudolphine 1627 + Mars 8' vicarious proof,
#    Bianchini 1495 rays & 2-D Δ²_xy forensics, Tusi/Bruno/Galileo 1610 Medicean satellites,
#    7-canon fadl al-dawr / Firdaria / Valens 129m decennials, & 125/125 Sylloge verification
python3 examples/verify_rudolphine_bianchini_bruno_revolutions.py
```
