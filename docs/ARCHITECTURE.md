# Sidera — Architecture & Mathematical Invariants (`v1.0.0rc1`)

Sidera is a deterministic, open-source (`AGPL-3.0-or-later`) computational verification platform for pre-modern horoscopes, historical planetary tables (*zīj*es and European ephemerides), spherical house divisions, primary directions, fixed-star visibility, and scribal numeral paleography.

The codebase maintains **one external runtime dependency** (`pyswisseph>=2.10.0` for modern retrocalculation) and pairs its Python library and CLI with a **zero-bundler, offline-only browser workbench** that opens directly over `file://` or static web hosting with zero network requests.

---

## 1. Four-Layer Clean-Room Architecture

Sidera separates low-level spherical geometry and chronology from historical table engines, classical procedural instruments, and scholarly interchange formats. Dependencies flow strictly downward from Layer 4 to Layer 1; analytical kernels avoid importing Swiss Ephemeris (`pyswisseph`) unless a caller explicitly requests a modern-sky comparison or a true-solar direction key.

```text
sidera/
├── src/sidera/
│   ├── Layer 1 — Exact Spherical, Chronological & Sexagesimal Kernels
│   │   ├── core.py                 # Spherical trig, OA/RA/Dec, (ASC, MC) -> latitude inversion, degree I/O
│   │   ├── ephem.py                # Swiss Ephemeris wrapper with historical Oct 1582 calendar cutover
│   │   └── eras.py                 # Bidirectional Julian, Gregorian, Nabonassar, Philip, Alexandrian,
│   │                               # Diocletian, Byzantine Anno Mundi, and Yazdijird III conversions
│   ├── Layer 2 — Historical Astronomical Table & Ephemeris Engines
│   │   ├── ptolemy.py              # Analytical Almagest Books III–XI 7-planet longitudes (Table IV.4 lunar)
│   │   ├── ptolemy_latitudes.py    # 3-D Almagest Book XIII vs. Handy Tables planetary & lunar latitudes
│   │   ├── zij.py                  # 6 solar zij models, DISHAS sexagesimal I/O, LNEC/LSQ table fitting,
│   │   │                           # and 20-term Byzantine Greek / Perso-Arabic glossary
│   │   └── historical_ephem.py     # 7-planet + Lunar Node (Caput/Cauda) Almagest, Handy Tables (324 BC),
│   │                               # and Alfonsine (1252 Toledo + 8th-sphere trepidation) comparison engine
│   ├── Layer 3 — Classical Procedures, Forensics & Paleography
│   │   ├── bounds.py               # 360° Egyptian, Ptolemaic (Hübner), and day/night Chaldean bounds;
│   │   │                           # Dorothean/Ptolemaic triplicities, sect, whole-sign houses
│   │   ├── abjad.py                # Eastern Arabic abjad (0–59) encoder and scribal slip generator
│   │   ├── paleography.py          # Greek Milesian (α–νθ) and Medieval Latin Roman (i–lix) codecs & slips
│   │   ├── houses.py               # 8 historical 12-cusp house systems + automated forensic system inverter
│   │   ├── directions.py           # Spherical Primary Directions (cardinal, semi-arc, Regiomontanus),
│   │   │                           # rapt parallels & aspects, 3-body equidistance, crepusculine twilight
│   │   │                           # arcs, bound circumambulation, 9 time keys, 55 primary-source benchmarks
│   │   ├── phasis.py               # 30 bright stars (29 Almagest VII–VIII), IAU precession, heliacal
│   │   │                           # visibility (arcus visionis), parans, Babylonian Goal-Year audits
│   │   ├── courts.py               # Seasonal/planetary hours, Galenic decumbiture crises, and
│   │   │                           # Ptolemy / Copernicus / Tycho / Bruno sphere & comet parallax tests
│   │   ├── conjunctions.py         # Meeus Table 31.A vs. linear 1901 Saturn–Jupiter series, Persian stack
│   │   ├── geography.py            # Rising-sign longitude strips and historical/modern capital bands
│   │   ├── forensics.py            # Excess-of-revolution Ascendant chain audit, Moon pinning, blind dating
│   │   └── horoscopes.py           # Multi-frame horoscope auditor, classical Lots, built-in benchmarks
│   └── Layer 4 — Open-Data Corpus, Scholarly Interchange & CLI
│       ├── data/
│       │   ├── horoscope_record.schema.json  # JSON Schema Draft 2020-12 record definition
│       │   └── horoscope_corpus_v1.json      # 30 primary-source charts (754 BCE – AD 1661)
│       ├── corpus.py               # Pure-Python Draft 2020-12 validator & batch astronomical/house/script audit
│       ├── io_formats.py           # LaTeX apparatus tables, DISHAS-style JSON/CSV, kanon base-60 tuples
│       └── cli.py                  # Unified CLI (sidera) with --json, --latex, and clean error exits
├── web/                            # Modular Zero-Bundler Offline Workbench (file:// & static hosting)
│   ├── index.html                  # Semantic HTML across Overview + 10 focused browser instruments
│   ├── css/sidera.css              # Light/dark tokens, print rules, responsive layout
│   ├── js/sidera-math.js           # Pure JS kernels verified against Python via Node.js
│   ├── js/sidera-svg.js            # Monochrome Circular Wheel & Square Figura Coeli with label fan-out
│   ├── js/sidera-presets.js        # Historical presets & chart specula
│   ├── js/sidera-app.js            # Tradition lenses, ?tool=/focus=1 router, Copy Footnote & Copy LaTeX
│   ├── verification_notes.html     # Standalone Perso-Arabic worked verification dossier
│   └── greek_latin_notes.html      # Standalone Greek & Ptolemaic worked verification dossier
├── examples/                       # Four reproducible benchmark scripts
└── docs/
    ├── ARCHITECTURE.md             # This document
    └── CLI_REFERENCE.md            # Tested CLI commands, flags, JSON, LaTeX, and DISHAS examples
```

### Packaging and Distribution Invariants

- Package metadata (`pyproject.toml`) sets `version = "1.0.0rc1"` (matching `sidera.__version__`), installs the `sidera` console entry point (`sidera.cli:main`), and declares `[tool.setuptools.package-data]` (`sidera = ["data/*.json"]`) so the open corpus and JSON Schema ship inside built wheels and source distributions.
- `sidera/__init__.py` re-exports all public symbols across every layer with a duplicate-free, import-verified `__all__`. Where two modules define related functions with distinct call signatures (`zij.gaurico_precession_1530(lon_deg)` vs. `phasis.gaurico_precession_1530(star_name, year)`), the top-level package keeps the earlier `zij` signature and exposes the `phasis` variant explicitly as `phasis_gaurico_precession_1530`.

---

## 2. Mathematical & Astronomical Invariants

### Coordinate and Angle Conventions

- **Longitudes (`norm360`)**: Ecliptic longitudes lie strictly in `[0°, 360°)`, with `0°` = `0° Aries` (`Aries = 0` .. `Pisces = 11`). Signed angular separations (`signed_diff(a, b)`) lie in `[-180°, +180°)`.
- **Geographic coordinates**: North latitude and East longitude are positive (`-90° < φ < +90°`, `-180° <= λ <= 360°`).
- **Calendars (`eras.py`, `ephem.py`, `cli.py`)**: Astronomical year numbering is used throughout (`Year 0 = 1 BCE`, `Year -746 = 747 BCE`). In `historical` calendar mode, dates on or before `1582-10-04` are Julian, dates on or after `1582-10-15` are Gregorian, and the nonexistent gap `1582-10-05..14` is explicitly rejected.
- **No statistical gatekeeping**: Horoscope forensics, blind dating, house-system rankings, and primary-direction scans sort results strictly from `0°00′` outward by astronomical residual or equatorial arc. Open historical discrepancies (for example `PD_OPEN_DISCREPANCIES` in `directions.py` or misprinted woodcut cusps in `horoscope_corpus_v1.json`) are preserved and reported verbatim rather than suppressed or silently adjusted.

### Spherical Astronomy & House Division (`core.py`, `houses.py`)

- **Ascendant/Midheaven latitude inversion**: Given ecliptic `(ASC, MC)` and obliquity `ε`, `RAMC = atan2(sin(MC) cos(ε), cos(MC))` and `OA(ASC) = RAMC + 90°`. From `AD = RA(ASC) − OA(ASC)`, the geographic latitude is recovered analytically from `tan(φ) = sin(AD) / tan(δ_ASC)` whenever `ASC` is not near an equinox (`|tan(δ_ASC)| > 0`).
- **Eight house systems**: `Whole Sign`, `Equal`, `Porphyry`, `Alcabitius`, `Campanus`, `Regiomontanus`, `Placidus`, and `Equatorial` share a common `(RAMC, φ, ε)` contract. Placidus solves each intermediate cusp iteratively along its diurnal/nocturnal trisection (`±30°`, `±60°`) and flags circumpolar latitudes cleanly. `identify_house_system` ranks all eight systems by cusp RMS residual against arbitrary manuscript cusps (with optional fixed latitude or golden-section latitude fit).

### Historical Planetary Tables & Latitudes (`ptolemy.py`, `ptolemy_latitudes.py`, `zij.py`, `historical_ephem.py`)

- **Ptolemy *Almagest* (`ptolemy.py`, `ptolemy_latitudes.py`)**: Implements exact analytical solutions of *Almagest* Books III–XI (simple solar eccentre, prosneusis lunar model using Table IV.4 mean motions, equant-epicycle models for Saturn/Jupiter/Mars/Venus, and Mercury's crank mechanism with `1°/100 Egyptian years` apogee precession). Planetary and lunar latitudes (`β`) are computed from full three-dimensional geometry rather than Book XIII.6 interpolation tables:
  - Lunar orbit inclined `5°00′` with ascending-node regression `rate_lon − rate_lat = −0;3,10,41,15,26,7 °/d`.
  - Outer planets (Saturn, Jupiter, Mars): inclined eccentre plus oscillating epicycle tilt (Book XIII) beside the *Handy Tables* / *Planetary Hypotheses* fixed-inclination revision (`epicycle` kept parallel to the ecliptic; Mars eccentre inclination revised from `1°00′` to `1°50′`).
  - Inner planets (Venus, Mercury): Book XIII eccentre deviation, apogee-diameter inclination, and cross-diameter slant beside the *Handy Tables* fixed-tilt revision, computing `Δβ = β_HT − β_Almagest`.
- **Multi-table 7-planet + Lunar Node engines (`historical_ephem.py`)**: Evaluates all seven classical planets plus `AscendingNode` (`Caput Draconis`) and `DescendingNode` (`Cauda Draconis`) across:
  1. **Ptolemy *Almagest*** (Nabonassar 1 Thoth 1 Alexandria noon, `JD 1448638.0` / `JD_UT 1448637.9167`) with Book XIII latitudes;
  2. **Ptolemy *Handy Tables*** (Philip Arrhidaeus 1 Thoth 1 Alexandria noon, `324 BC Nov 12`, `JD 1603398.0`, radices rounded to `1′`, solar apogee `66°`) with *Handy Tables* latitudes;
  3. **Alfonsine Tables** (Toledo accession noon, `AD 1252 Jun 1`, `JD 2178503.0`), combining eighth-sphere mean motions with linear precession (`360° / 49,000 Julian yr`) and `±9°` trepidation (`7,000 Julian yr` period). Provenance of every constant—distinguishing verified table values from modern-epoch reconstructions—is carried explicitly in `ALFONSINE_PROVENANCE`.
- **Solar *zīj* parameter recovery (`zij.py`)**: Supports six solar traditions (`ptolemy_almagest`, `ptolemy_handy`, `khwarizmi`, `battani`, `alfonsine`, `ilkhani_paradosis`), DISHAS semicolon-comma sexagesimal parsing/formatting, and Least Number of Errors Criterion (LNEC) alongside least-squares fitting for obliquity and displaced solar equation tables.

### Spherical Primary Directions (`directions.py`)

- **Unified equatorial rotation frame**: Every direction arc is a forward angle of diurnal rotation (`Δθ ∈ [0°, 360°)`), unifying `PoleSystem.CARDINAL` (rising times / OA-OD-RA), `PoleSystem.SEMI_ARC` (Ptolemy/Placidus proportional semi-arcs), and `PoleSystem.REGIOMONTANUS` (circles of position through the north/south horizon points).
- **Motion and latitude invariants**:
  - `DIRECT` carries the promissor to the significator's natal mundane locus; `CONVERSE_TRUE` carries the significator forward to the promissor's natal mundane locus (`arc_converse(S -> P) == arc_direct(P -> S)`); `CONVERSE_PRENATAL` provides `360° − arc_direct` strictly for historical diagnostic comparison.
  - Four ray-latitude modes (`ecliptic_zero`, `body_lat_zero_rays`, `bianchini` with `β cos(Δλ)`, and `in_mundo`).
  - Circumpolar configurations raise `CircumpolarError` instead of silently emitting wrong-hemisphere roots.
- **Extended primary-source procedures**:
  - **Rapt parallels (`rapt_parallel_hits`)**, **rapt mundane aspects (`rapt_aspect_hits`, Francobacci 1675 *Caput Ultimum*)**, and **three-body mundane equidistance (`mundane_equidistance_hits`, Francobacci 1675 *Cap. VII*)** solve exact piecewise-linear diurnal phase equations across all horizon breakpoints, capturing horizon double-crossings without numerical step misses.
  - **Crepusculine / Parallel-of-Twilight arcs (`crepusculine_arc`, `twilight_arc`, `obscure_semi_arc`)** implement Placidus and Partridge's (1790) three sub-horizon regimes: almucantar twilight parallel (`0 < dep <= 18°`), proportional obscure semi-arc (`O = 180° − H_18`), and horizon-parallel fallback under continual twilight.
  - **55 primary-source benchmarks (`PD_BENCHMARKS`)** verified against Balbillus, Ptolemy (*Tetrabiblos* III.10), Cardano (1578), Regiomontanus (1559), Morin (1661), Placidus (1675), Francobacci (1675), and Partridge (1790).

### Fixed Stars, Heliacal Visibility & Court Practice (`phasis.py`, `courts.py`)

- **Fixed stars & visibility (`phasis.py`)**: 30 bright stars (29 with verified *Almagest* VII–VIII coordinates + Achernar control), IAU equatorial precession with optional proper motion, Ptolemy *Phaseis* / *Almagest* XIII.7 *arcus visionis* thresholds, single-night and full-year horizon visibility scans, RAMC-matched *paranatellonta* (parans), and Babylonian Goal-Year return audits.
- **Court practice & cosmology (`courts.py`)**: Exact sunrise/sunset-bounded seasonal (*horae inaequales*) and Chaldean planetary hours (civil weekday vs. sunrise-to-sunrise planetary day), Galenic *decumbiture* (*critici dies* at `45°` octants through `360°` lunar return), and quantitative distance/parallax comparisons across Ptolemaic nested spheres, Copernican heliocentric AU ratios, Tycho's intersecting Mars–Sun orbits and 1577 comet parallax bound, and Bruno's infinite-universe stellar parallax bound.

---

## 3. Modular Zero-Bundler Web Architecture (`web/`)

The browser workbench is designed for historians working offline or behind restricted networks: double-clicking `web/index.html` over `file://` works identically to serving it on static web hosting.

- **No bundler, no ES modules, no network requests**: Because `<script type="module">` triggers CORS failures under `file://`, `web/index.html` loads one stylesheet (`css/sidera.css`) and four classic scripts in strict dependency order:
  1. `web/js/sidera-math.js` — pure deterministic kernels (spherical trig, eras, *Almagest*, bounds, paleography, houses, *zīj*, primary directions, fixed stars/*phasis*, seasonal hours, decumbiture, cosmology, plus offline VSOP87-truncated Sun / Meeus Ch. 47 Moon / Espenak–Meeus ΔT ephemeris where Swiss Ephemeris is unavailable in browser);
  2. `web/js/sidera-svg.js` — monochrome publication-grade SVG renderer for both the Classical Circular Wheel and Renaissance Square `Figura Coeli`, featuring circular minimum-separation (`8°`) angular anti-collision fan-out across `0°/360°`, radial tick leader lines (`c-lead`), square-compartment overflow reflow, and optional Ptolemaic aspect chords;
  3. `web/js/sidera-presets.js` — verified historical horoscope, house, and direction presets;
  4. `web/js/sidera-app.js` — URL deep-linking (`?tool=...&tradition=...&focus=1`), tradition lenses (`all`, `persian`, `greek`), XSS-safe `escHtml()` rendering, delegated `addEventListener` wiring (zero inline `on*=` attributes), `Copy Footnote`, and `Copy LaTeX` (booktabs table + `\footnote{...}`).
- **Security & accessibility guarantees**: Zero external `http://`/`https://` URLs, zero `fetch()` / `XMLHttpRequest` calls, dark-mode `@media (prefers-color-scheme: dark)` and `@media print` stylesheets, and responsive `.table-wrap` containers.

---

## 4. Open Historical Horoscope Corpus & Scholarly Interchange (`corpus.py`, `io_formats.py`)

### Schema-Validated Open Corpus (`src/sidera/data/`)

- **`horoscope_record.schema.json`** (JSON Schema Draft 2020-12) defines every field of a historical chart record: `id`, `title`, `tradition` (`hellenistic_greek`, `byzantine`, `perso_arabic`, `medieval_latin`, `renaissance_latin`), `category` (`nativity`, `mundane_ingress`, `conjunction`, `foundation`, `ephemeris_reference`), `julian_day_ut`, `date_precision`, `date_display`, `calendar`, `place`, `numeral_script`, `zodiac_frame`, `positions_status`, `angles`, optional `house_cusps`, `planets` (`Sun..Saturn` + optional `AscendingNode`), `primary_source`, and `philological_note`.
- **Provenance tagging**: Every stored longitude declares its `basis` (`printed_transcription`, `published_transcription`, `derived`, or `modern_reference`). `verify_record()` audits astronomical residuals strictly on attested values (keeping modern controls separate) and verifies paleographic numeral round-trips across Greek Milesian, Arabic *abjad*, and Latin Roman scripts.
- **Zero-dependency validation**: `corpus.py` implements a strict pure-Python validator (`validate_instance`) covering the Draft 2020-12 keywords used by the schema, raising `ValueError` on unsupported keywords rather than silently ignoring them.
- **Coverage (`horoscope_corpus_v1.json`)**: 30 primary-source records spanning `754 BCE` (Tarutius's Rome) to `AD 1638/1661` (Louis XIV / Morin), including primary-scan transcriptions that independently confirm **Alcabitius** (Cardano 1501), **Regiomontanus** (1467, Edward VI 1537, Hamilton 1512), and **Placidus** (Mantua 1609) house divisions.

### Scholarly Interchange (`io_formats.py`)

- **LaTeX critical-apparatus tables**: `export_latex_horoscope_table`, `export_latex_houses_table`, and `export_latex_directions_table` emit self-contained plain-LaTeX `\begin{table}...\begin{tabular}` environments with escaped text, math-mode degree/minute notation (`$8^{\circ}00^{\prime}$~Aqr`), lettered paleographic apparatus footnotes, and structural balance verification (`latex_is_balanced`).
- **DISHAS-style JSON & CSV + `kanon` tuples**: `export_dishas_table_json` / `import_dishas_table_json` (`format = "sidera-dishas-table"`) store every argument and entry in both semicolon-comma sexagesimal text and lossless decimal form, rejecting decimal/sexagesimal disagreements on import. `export_table_csv`, `import_table_csv`, `export_corpus_csv`, and `to_kanon_sexagesimal_tuple` / `from_kanon_sexagesimal_tuple` support interoperability with external historical-astronomy workflows without adding runtime dependencies.

---

## 5. Testing, Cross-Language Parity & Error Handling

- **Python unit & integration tests (`tests/`)**: Cover spherical astronomy, era conversions, *Almagest* longitudes and Book XIII vs. *Handy Tables* latitudes, 7-planet *Handy Tables* and *Alfonsine* ephemerides, 8 house systems, 6 *zīj* models + LNEC fitting, 55 Primary Direction benchmarks, 30-star *phasis* & Goal-Year audits, seasonal hours/decumbiture/cosmology, 30-chart corpus schema + batch audits, LaTeX/DISHAS interchange, and full CLI JSON/LaTeX/error behavior.
- **Automated Node.js JS-vs-Python parity (`tests/test_web_parity.py`)**: Executes `node --check` on every `web/js/*.js` file, verifies classic browser load order in a VM sandbox, checks XSS escaping and zero external URLs across all web assets, asserts pixel-level non-overlapping (`>= 10 px`) SVG label placement on dense stelliums (including Tarutius `754 BCE` and `1504` Cancer), and verifies JS-vs-Python numerical parity:
  - Deterministic analytical kernels (core spherical trig, eras, *Almagest*, bounds, paleography, 8 house systems, *zīj* & LNEC, Primary Directions, star precession, parans, Goal-Years, cosmology): `< 1e-6°` (and `< 1e-8°` for Primary Directions).
  - Browser offline ephemeris approximations (VSOP87 Sun, Meeus Ch. 47 Moon) vs. Swiss Ephemeris across `AD 137–2000`: Sun `< 0.01°`, Moon `< 0.05°`, sunrise/sunset `< 2 min`, identical planetary-hour rulers, heliacal phase dates within `±2 d`, decumbiture station times `< 0.05 d`.
- **CLI contract (`cli.py`)**: Every subcommand supports `--json` (strict RFC 8259 JSON with `allow_nan=False`), `verify-chart`/`houses`/`directions` and `corpus --export-latex` emit structurally balanced LaTeX, and every invalid argument or domain error exits via `SystemExit("sidera: error: ...")` with zero raw Python tracebacks.
