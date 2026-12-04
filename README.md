# Sidera

**Computational verification and forensic tools for pre-modern horoscopes, historical conjunction tables, and classical astronomical procedures.**

- **Live Zero-Install Browser Workbench:** https://barbaricspheres.github.io/sidera/
- **Worked Verification Notes (*BRD* & *PE*):** https://barbaricspheres.github.io/sidera/verification_notes.html

`Sidera` is an open-source, deterministic Python library, CLI, and zero-install browser workbench designed for historians of the astral sciences, philologists, and translators editing Greek, Arabic, Sanskrit, and Latin astrological texts.

Every calculation is self-contained, auditable, unit-tested, and cites its underlying spherical astronomy or historical table model explicitly.

---

## What `Sidera` Does (v0.2.0)

1. **Ancient Greek, Byzantine & Medieval Latin Horoscope Forensic Auditor (`sidera.ptolemy`, `sidera.eras`, `sidera.paleography`, `sidera.bounds`, `sidera.horoscopes`)**
   - **Exact Analytical Ptolemy *Almagest* (AD 150) 7-Planet Engine (`almagest`):** Pure-Python (and browser-mirrored) geometrical longitudinal models from *Almagest* Books III–XI (eccentric Sun, prosneusis/evection Moon, equant Saturn/Jupiter/Mars/Venus, Mercury crank mechanism, and `1°/100 Egyptian yr` precession) verified directly against Toomer (1984).
   - **Historical Astronomical Eras (`eras`):** Exact conversions across proleptic Julian/Gregorian (with 1582-10-15 historical switch), **Nabonassar** (`747 BC Feb 26`), **Philip Arrhidaeus** (`324 BC Nov 12`), **Alexandrian / Diocletian** (`AD 284 Aug 29`), and **Yazdijird III** (`AD 632 Jun 16`).
   - **Multi-Script Paleographic Slip Engine (`paleography`):** Extends Arabic *Abjad* (`جُمَّل`) with **Greek Milesian alphabetic numerals (`α–νθ`)** (separating papyrus/majuscule, Byzantine minuscule, and dropped-tens slips) and **Medieval Latin Roman numerals (`i–lix`)** (inversions `iv↔vi`, `ix↔xi`, minim drops, `v/x` confusions).
   - **Multi-Frame Horoscope Auditing (`audit-horoscope`):** Compares any manuscript horoscope side-by-side against modern Swiss Ephemeris, exact *Almagest* longitudes, and empirical sidereal-shift norms (Babylonian System A/B, Greco-Egyptian papyrus norm, Spica `29° Vir`, Sasanian Persian), computes Egyptian/Ptolemaic/Chaldean bounds and classical Lots, and runs automated paleographic outlier diagnostics (e.g., recovering Italica's `37.03° N` latitude and Venus `ιβʹ 12° → ιηʹ 18° Pisces` in Emperor Hadrian's horoscope `L 76`).

2. **Manuscript Horoscope Forensic Solver (`sidera.forensics`)**
   - **Implied Latitude & Clime Inversion (`geometry` / `asc-mc`):** Solves exact geographic latitude $\varphi$ from any manuscript `(ASC, MC)` pair, ranks nearest Ptolemaic climes and medieval astronomical centers (Baghdad, Mecca, Raqqa, Ujjain, Cairo, Cordoba, Toledo, Constantinople), and flags geometrically impossible pairs.
   - **Moon-Pinned Chart Reconstruction:** Locates the exact Julian/Gregorian instant matching a manuscript's stated Moon longitude (tropical or Sasanian sidereal), reports planetary residuals, and checks Arabic *abjad* scribal slips on outliers.
   - **Multi-Chart Excess-of-Revolution Chain Auditor (`chain`):** Audits sequences of annual revolution Ascendants across historical year lengths (Sasanian `365.2584375 d`, Abū Maʿshar `365.259 d`, Māshāʾallāh `93°15′`, tropical `365.24219 d`). Detects anti-correlated pairwise jumps caused by a single corrupted intermediate entry and tests paleographic emendations automatically.

3. **Arabic *Abjad* (`جُمَّل`) Paleographic Slip Engine (`sidera.abjad`)**
   - Encodes sexagesimal integers (`0–59`) in Eastern Arabic *abjad* notation and distinguishes strictly between:
     - **Undotted *rasm* (`iʿjām`) dot confusions** (e.g., `ج 3 ↔ ح 8`, `ي 10 ↔ ن 50 ↔ ب 2`);
     - **Attested cursive table-stroke confusions** (e.g., `د 4 ↔ ز 7 ↔ و 6`, `ك 20 ↔ ل 30`, `ه 5 ↔ م 40 ↔ 0`);
     - **Tens-digit / verbal / Hindu-Arabic slips** (e.g., `17 ↔ 27`).

4. **Multi-Parameter Conjunction & Persian Mundane Stack Engine (`sidera.conjunctions`)**
   - Compares **Meeus Table 31.A** secular mean Saturn–Jupiter conjunctions (mean equinox of date), **constant-rate linear tropical mean series** (reproducing 122/122 rows of the 1901-epoch table), and **true Swiss Ephemeris** conjunctions.
   - Assembles the full 4-tier hierarchy (**Triplicity Shift → Sixty → Twenty → Annual Ingress**) with March-before vs. calendar-year base ingress rules, profections under both `Y − Y₀` and `Y − Y₀ − 1`, `1°/yr` *qisma* distributions, and classical fardār periods.
   - Audits Saturn–Mars conjunctions in Cancer across tropical, Fagan–Bradley, and Sasanian sidereal zodiacs.

5. **Geographic Rising-Sign & Pivot-Band Mapper (`sidera.geography`)**
   - Maps exact longitude strips and historical/modern capital matrices sharing an ingress rising sign or whole-sign angular configuration.

6. **Zero-Install 5-Tab Browser Workbench (`web/index.html`)**
   - A standalone, offline-ready HTML/JavaScript scholarly workbench mirroring all five core verification suites—excess-of-revolution chains, spherical `(ASC, MC)` latitude & clime inversion, Arabic *abjad* / Greek Milesian / Latin Roman paleographic slips, multi-parameter conjunctions & profections, and the Ptolemy *Almagest* + Greek/Latin horoscope forensic auditor—usable immediately in any browser with zero Python installation.

---

## Quick Start

### Zero-Install Browser Workbench
Open `web/index.html` directly in any modern browser (or host via GitHub Pages). No server, login, or dependencies required.

### Python Package & CLI
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Example CLI commands:
```bash
# Audit Musa b. Nawbakht's 940-941-942 Ascendant chain at Baghdad (accepts DD° Sign MM')
sidera chain "940=5° Gemini 30'" "941=17° Leo 00'" "942=20° Scorpio 46'" --lat 33.31

# Blind-date an undated medieval horoscope across centuries (auto-tests Sasanian & tropical)
sidera date --years 500:1100 --sun "0° Aries 00'" --moon "28° Leo 12'" --jupiter "13 35 27 Pisces" --saturn "9 07 09 Gemini"

# Solve implied latitude & climes for a manuscript (ASC, MC) pair
sidera geometry --asc "27° Libra 54'" --mc "24° Cancer 47'" --year 571

# Explore attested Arabic Abjad scribal neighbors for 17°
sidera abjad 17 --max-val 29

# Compare constant-rate 1901 linear series against Meeus Table 31.A (122 rows)
sidera compare-appa

# Build the 4-tier Persian Mundane Stack for Tehran in 2025
sidera stack --year 2025 --lat 35.69 --lon 51.42

# Compute exact Ptolemy Almagest 7-planet positions for Antoninus Year 2 (AD 139)
sidera almagest --date 0139-02-09 --time 04:45

# Audit Emperor Hadrian's horoscope (L 76, AD 76-01-24) with Greek paleography scan
sidera verify-chart --preset hadrian_l76

# Inspect Egyptian, Ptolemaic, and Chaldean bounds & classical dignities
sidera bounds "18° Pisces 00'" --sect day

# Run the full historical verification scripts
python3 examples/verify_dykes_rd_pe.py
python3 examples/verify_greek_latin_horoscopes.py
```

---

## Roadmap

- **v0.3 (`sidera.houses` & `sidera.zij`):** Historical 12-cusp house inverter (Porphyry, Alcabitius, Campanus, Regiomontanus, Placidus) and multi-*zīj* table parameter engine (Ptolemy *Handy Tables*, al-Khwārizmī, al-Battānī, Alfonsine, Persian *Zīj-i Īlkhānī* / Byzantine *Paradosis*) with an ancient Greek & Renaissance Latin benchmark corpus.
- **v0.4 (`sidera.directions`):** Exact spherical Primary Directions verification suite (cardinal OA/RA, Ptolemy/Placidus semi-arc direct & true mundane converse, Regiomontanus circles of position, rapt parallels, Bianchini & *in mundo* ray latitudes, and Naibod / Ptolemy / solar RA time keys).
- **v0.5 (`sidera.courts` & `sidera.phasis`):** Early-modern court prognostication & medical decumbiture forensics, horizon phasis, fixed-star parans, and Babylonian Goal-Year cycles.

---

## License & Citation

Distributed under the **GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later)** for full open-source compatibility with the Swiss Ephemeris (`pyswisseph`). See `LICENSE` and `CITATION.cff`.
