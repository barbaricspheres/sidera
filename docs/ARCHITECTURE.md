# Sidera — Architecture & Mathematical Invariants (`v1.3.0`)

Sidera is a deterministic, open-source (`AGPL-3.0-or-later`) computational verification platform for pre-modern horoscopes, historical planetary tables (*Almagest*, *Handy Tables*, al-Battānī *Zīj al-Ṣābiʾ*, *Toledan Tables* ca. `1080`, Parisian *Alfonsine Tables* `1483`, Copernican *Prutenic Tables* `1551`, Kepler's *Tabulae Rudolphinae* `1627`, and Babylonian cuneiform ephemerides), *De Sphaera* historical geodesy, stereographic planispheric astrolabes, Mercator mathematical cartography and eclipse chronology, Giovanni Bianchini's `1495` latitude-ray and 2-D table forensics, Copernican/Tusi-couple, Giordano Bruno (`1591`) and Galileo (`1610`) cosmology and Medicean satellites, Bologna iatromathematics and Graeco-Arabic pharmacological metrology, spherical house divisions, primary directions, historical solar revolutions and classical time-lord systems, fixed-star visibility, and scribal numeral paleography.

The codebase maintains **one external runtime dependency** (`pyswisseph>=2.10.0` for modern retrocalculation) and pairs its **27-module** Python library (`812` top-level exports in `__all__`) and CLI with a **zero-bundler, offline-only modular browser workbench** across **7** static assets that opens directly over `file://` or static web hosting with zero network requests.

---

## 1. Four-Layer Clean-Room Architecture

Sidera separates low-level spherical geometry and chronology from historical table engines, classical procedural instruments, and scholarly interchange formats. Dependencies flow strictly downward from Layer 4 to Layer 1; pure analytical kernels (`ptolemy`, `ptolemy_latitudes`, `zij`, `sphaera`, `babylonian`, `bianchini`, `bruno_galileo`, `bounds`, `houses`, `abjad`, `paleography`) avoid importing Swiss Ephemeris (`pyswisseph`) unless a caller explicitly requests a modern-sky comparison, historical eclipse syzygy audit, exact solar return, anomalistic lunar *Dies Critici*, or a true-solar direction key.

```text
sidera/
├── CITATION.cff                    # CFF 1.2.0 software citation metadata (v1.3.0)
├── .zenodo.json                    # Zenodo archival metadata (AGPL-3.0-or-later, v1.3.0)
├── joss/
│   ├── paper.md                    # JOSS technical software manuscript (1,100-1,450 words)
│   └── paper.bib                   # Complete verified scholarly BibTeX bibliography
├── src/sidera/                     # 27 library modules + cli.py (812 top-level exports in __all__)
│   ├── Layer 1 — Exact Spherical, Chronological & Sexagesimal Kernels
│   │   ├── core.py                 # Spherical trig, OA/RA/Dec, (ASC, MC) -> latitude inversion, degree I/O
│   │   ├── ephem.py                # Swiss Ephemeris wrapper with historical Oct 1582 calendar cutover
│   │   └── eras.py                 # Bidirectional Julian, Gregorian, Nabonassar, Philip, Alexandrian,
│   │                               # Diocletian, Byzantine Anno Mundi, and Yazdijird III conversions
│   ├── Layer 2 — Historical Astronomical Table, Geodesy, Instrument & Cosmology Engines
│   │   ├── ptolemy.py              # Analytical Almagest Books III–XI 7-planet longitudes (Table IV.4 lunar)
│   │   ├── ptolemy_latitudes.py    # 3-D Almagest Book XIII vs. Handy Tables planetary & lunar latitudes
│   │   ├── zij.py                  # 6 solar zij models, DISHAS sexagesimal I/O, LNEC/LSQ table fitting,
│   │   │                           # and 20-term Byzantine Greek / Perso-Arabic glossary
│   │   ├── historical_ephem.py     # Eight-engine 7-planet + Lunar Node suite & classify_ephemeris_tradition:
│   │   │                           # Almagest (Book XIII β), Handy Tables (324 BC, HT β), al-Battani
│   │   │                           # Zij al-Sabi (Raqqa 1191 Seleucid), Toledan Tables (ca. 1080, Thabit
│   │   │                           # pure +/-10°45' trepidation), Ratdolt 1483 Parisian Alfonsine (68 Toledo
│   │   │                           # radices, 60° signa physica), Reinhold 1551 Prutenic Tables (Copernican
│   │   │                           # libration, Koenigsberg), Kepler 1627 Tabulae Rudolphinae (elliptical
│   │   │                           # orbits, Tycho lunar variation, Mars 8' vicarious proof), & Swiss Ephemeris
│   │   ├── sphaera.py              # Almagest II.6 39 parallels, Sacrobosco's 7 climata, 40 Noteworthy Cities,
│   │   │                           # meridian noon offsets, ~1.4x Mediterranean longitude-stretch regression,
│   │   │                           # 12p/7p/60p gnomonics, Analemma 3-plane triad, & 9-ring Meteoroscope (2023)
│   │   ├── mercator.py             # Planisphaerium stereographic astrolabe (r_can*r_cap == r_eq², almucantars,
│   │   │                           # azimuths, 3-point unequal hours, Louvain rete stars), Mercator loxodrome
│   │   │                           # vs. orthodrome, Wright (1599) meridional parts, & 10 Chronologia eclipses
│   │   ├── babylonian.py           # Exact Fraction-backed base-60 rationals & reciprocals, System A step
│   │   │                           # engines, System B zigzag & noisy-tablet fitter, 360 US anaphora rising
│   │   │                           # times, x12 vs x13 dodekatemoria discriminator, & 31 Normal Stars
│   │   ├── bianchini.py            # Giovanni Bianchini (1495, Venice) 8th-sphere precession & variable obliquity,
│   │   │                           # β cos(θ) rays cum latitudine & exact spherical intersection, double-entry
│   │   │                           # radiatio tables, 2-D Δ²_xy table forensics, & 4 Ferrara court benchmarks
│   │   └── bruno_galileo.py        # Al-Tusi / Copernicus III.4 rectilinear libration (|y| < 1e-15), Tycho giant-star
│   │                               # paradox vs. Bruno De immenso (1591) dark-terra optics, Galileo Sidereus Nuncius
│   │                               # (1610) lunar mountain height (>4 mi) & 4 Medicean satellites (8/8 Padua log)
│   ├── Layer 3 — Classical Procedures, Forensics, Iatromathematics, Timing & Paleography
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
│   │   ├── iatro.py                # Magini (1607) 16-station anomalistic lunar Dies Critici vs. Galen's
│   │   │                           # Medicinal Month & 4 Venice benchmarks, al-Kindi 2^k compound degrees,
│   │   │                           # Jabirian 1:3:5:8=17 mizan al-huruf, & melothesia/phlebotomia audit
│   │   ├── revolutions.py          # Exact Fraction fadl al-dawr (7 tropical/sidereal canons), exact Swiss
│   │   │                           # solar returns, forensic revolution canon classifier, annual/monthly/daily
│   │   │                           # profections, 75-yr firdariyya (3 variants), & Valens 129m decennials
│   │   ├── conjunctions.py         # Meeus Table 31.A vs. linear 1901 Saturn–Jupiter series, Persian stack
│   │   ├── geography.py            # Rising-sign longitude strips and historical/modern capital bands
│   │   ├── forensics.py            # Excess-of-revolution Ascendant chain audit, Moon pinning, blind dating
│   │   └── horoscopes.py           # Multi-frame horoscope auditor, classical Lots, built-in benchmarks
│   └── Layer 4 — Open-Data Sylloge, Scholarly Interchange & CLI
│       ├── data/
│       │   ├── horoscope_record.schema.json  # JSON Schema Draft 2020-12 record definition (6 traditions, 6 categories)
│       │   └── horoscope_corpus_v1.json      # 125 primary-source charts (754 BCE – AD 1661)
│       ├── corpus.py               # Pure-Python Draft 2020-12 validator, 8-engine ephemeris/house/script audit,
│       │                           # and file://-safe browser corpus JS exporter (export_browser_corpus_js)
│       ├── io_formats.py           # Balanced LaTeX tables (incl. booktabs critical table with Δ¹/Δ² & †),
│       │                           # DISHAS-style JSON/CSV round-trips, corpus CSV, kanon base-60 tuples
│       └── cli.py                  # Unified CLI (sidera) with --json, --latex, bianchini, bruno-galileo,
│                                   # revolutions, ephem-compare --mars-vicarious / --classify, mercator, iatro,
│                                   # corpus --ephem-summary, sphaera, babylonian, table-audit
├── web/                            # Modular Zero-Bundler Offline Workbench (7 static assets; file:// safe)
│   ├── index.html                  # Pure semantic HTML across Overview Frontispiece + 11 browser instruments
│   ├── css/sidera.css              # Light/dark tokens, SVG styling (wheel, square, astrolabe, Medicean), print CSS
│   ├── js/sidera-math.js           # Pure deterministic JS kernels verified against Python via Node.js
│   ├── js/sidera-svg.js            # Monochrome inline <svg> renderers: Wheel, Square Figura Coeli, Residual Plot,
│   │                               # Planispheric Astrolabe Plate, & Galileo 1610 Medicean Stars Woodcut Stack
│   ├── js/sidera-presets.js        # Historical presets, forensics tables, & Sphaera/Babylonian/Padua cases
│   ├── js/sidera-corpus.js         # Embedded 125-chart SIDERA_CORPUS_V1 with precomputed 8-engine forensic audits
│   ├── js/sidera-app.js            # 125-chart Sylloge Explorer, 11-instrument UI, Footnote/LaTeX/DISHAS exporters
│   ├── verification_notes.html     # Standalone Perso-Arabic worked verification dossier
│   └── greek_latin_notes.html      # Standalone Greek & Ptolemaic worked verification dossier
├── examples/                       # Seven standalone reproducible benchmark scripts (all exit 0)
└── docs/
    ├── ARCHITECTURE.md             # This document
    └── CLI_REFERENCE.md            # Tested CLI commands, flags, JSON, LaTeX, and DISHAS examples
```

### Packaging and Distribution Invariants

- Package metadata (`pyproject.toml`, `CITATION.cff`, `.zenodo.json`) synchronizes `version = "1.3.0"` across `sidera.__version__`, `sidera --version`, and browser workbench tags, installs the `sidera` console entry point (`sidera.cli:main`), and declares `[tool.setuptools.package-data]` (`sidera = ["data/*.json"]` and `"sidera.data" = ["*.json"]`) so the 125-chart open Sylloge and JSON Schema ship inside built wheels and source distributions.
- `sidera/__init__.py` re-exports **812** unique public symbols across all **27** library modules with a duplicate-free, import-verified `__all__`. Where two modules define related functions with distinct call signatures (`zij.gaurico_precession_1530(lon_deg)` vs. `phasis.gaurico_precession_1530(star_name, year)`, or `historical_ephem.MODELS`), the top-level package preserves backward compatibility and exposes the disambiguated symbols explicitly (`phasis_gaurico_precession_1530`, `HISTORICAL_EPHEM_MODELS`).

---

## 2. Mathematical & Astronomical Invariants

### Coordinate and Angle Conventions

- **Longitudes (`norm360`)**: Ecliptic longitudes lie strictly in `[0°, 360°)`, with `0°` = `0° Aries` (`Aries = 0` .. `Pisces = 11`). Signed angular separations (`signed_diff(a, b)`) lie in `[-180°, +180°)`.
- **Geographic coordinates**: North latitude and East longitude are positive (`-90° < φ < +90°`, `-180° <= λ <= 360°`).
- **Calendars (`eras.py`, `ephem.py`, `cli.py`)**: Astronomical year numbering is used throughout (`Year 0 = 1 BCE`, `Year -746 = 747 BCE`). In `historical` calendar mode, dates on or before `1582-10-04` are Julian, dates on or after `1582-10-15` are Gregorian, and the nonexistent gap `1582-10-05..14` is explicitly rejected.
- **No statistical gatekeeping**: Horoscope forensics, blind dating, ephemeris-tradition rankings, revolution-canon rankings, house-system rankings, and primary-direction scans sort results strictly from `0°00′` outward by astronomical residual or equatorial arc. Open historical discrepancies (including `PD_OPEN_DISCREPANCIES`, the `1483` Saturn `d8r` erratum, the `1495` Bevilaqua *Tabula proportionum* typos, Kepler's `1627` Saturn `1600` aphelion `1°` typesetter typo, and misprinted woodcut cusps in `horoscope_corpus_v1.json`) are preserved and reported verbatim.

### Eight-Engine Historical Ephemeris Suite & Forensic Table Classifier (`ptolemy.py`, `ptolemy_latitudes.py`, `zij.py`, `historical_ephem.py`)

- **Eight-engine 7-planet + Lunar Node comparison & forensic classifier (`historical_ephem.py`)**: Evaluates all seven classical planets plus `AscendingNode` (`Caput Draconis`) and `DescendingNode` (`Cauda Draconis`) across:
  1. **Ptolemy *Almagest*** (Nabonassar 1 Thoth 1 Alexandria noon, `JD 1448638.0`) with Book XIII latitudes;
  2. **Ptolemy *Handy Tables*** (Philip Arrhidaeus 1 Thoth 1 Alexandria noon, `324 BC Nov 12`, `JD 1603398.0`, radices rounded to `1′`, solar apogee `66°`) with *Handy Tables* latitudes;
  3. **al-Battānī *Zīj al-Ṣābiʾ*** (`al_battani_positions`, Raqqa `39°03′ E`, Nallino `1899–1907` Pars I–III): `1191` Seleucid epoch, obliquity `23°35′00″`, tropical year `365;14,26 d`, solar eccentricity `2;04,45` (max eq. `1°59′10″`), precession `1° / 66 Julian years`;
  4. **Toledan Tables (`toledan_positions`, ca. `1080`, Toledo `4°01′ W`)**: Hijra epoch `15 July 622 noon Toledo` (`JD 1948439.0`), Thābit ibn Qurra pure access-and-recess trepidation (`linear_deg == 0.0`, `±10°45′` bound on `ε = 23°33′30″`, period `4,181.5` Arabic years, crossing `0°` ca. AD `605` and rising to `+7.20°` in `1080` and `+9.05°` in `1252`), and fixed sidereal solar apogee `77°50′` + trepidation;
  5. **Ratdolt 1483 Parisian Alfonsine Tables (`radix_mode="parisian_1483"`, default)**: All **68** Toledo noon-preceding epoch radices, all **13** printed 1-day sexagesimal mean motions, exact `60°` *signa physica* converters, 8th-sphere trepidation `arcsin(sin 9° sin θ)`, and 17-table cross-era proof (`51` checks, max `0.0314″` on 5/6-column tables);
  6. **Erasmus Reinhold 1551 *Prutenicae Tabulae Coelestium Motuum*** (`prutenic_positions`, Königsberg `20°30′ E`, *De revolutionibus* III–V): all **20** printed `Christi Dei` radices, equinoctial libration, variable obliquity (`23°28′`–`23°52′`) and solar eccentricity (`0.0417`–`0.0322`), Copernican double-epicycle Moon, reproducing Reinhold's **Duke Albrecht (`1490-05-17`)** *Epilogismos* at `0.198°` RMS and Tycho's `1563-08-25` Great Conjunction to `0.068°`;
  7. **Johannes Kepler 1627 *Tabulae Rudolphinae*** (`rudolphine_positions`, Uraniborg `12°41′46″ E`, `1600` completed Julian = `1601-01-01` noon = `JDN 2305824.0`): true Keplerian elliptical orbits (`M = E − e sin E` Newton-Raphson `< 1e-13 rad`), curtate ecliptic reduction, Tycho/Kepler lunar model (`40′30″` variation, `-11′` annual equation, `5°00′..5°17′30″` oscillating inclination), `51″/yr` linear precession, reproducing Kepler's *Praecepta pp. 68–69* `1590-10-03` Maestlin Mars–Venus occultation to `2.3″` (`Sun`), `8.3″` (`Mars`), and `2.5″` (`Venus`) (`0.001°` RMS, `46×` tighter than modern Swiss Ephemeris!), proving Kepler's *Astronomia Nova* Mars octant discrepancy (`-7.996′` bisected vs. vicarious, `-8.804′` bisected vs. ellipse at `M = 45°`), and separating Kepler's Earth eccentricity (`0.01800` vs. modern `0.01675`) on Jean-Baptiste Morin's `1661` nativities;
  8. **Swiss Ephemeris (`swiss`)**: Modern analytical benchmark reference.

### Bianchini (`1495`), Tusi/Bruno/Galileo (`1591`–`1610`), and Historical Revolutions (`bianchini.py`, `bruno_galileo.py`, `revolutions.py`)

- **Giovanni Bianchini (`bianchini.py`)**: 8th-sphere precession (`49,000`-yr linear + `7,000`-yr spherical trepidation from zero-crossing `15 yr 137 d` AD) and variable obliquity (`[23°28′, 23°52′]`); planetary rays *cum latitudine* under Bianchini's `β_ray = β cos(θ)` law vs. exact great-circle ecliptic intersection (`cos|θ| = cos Δλ cos β`, with exact `±90°` orthogonal-pole identity); `36×17` double-entry *radiatio* tables with `< 0.8′` bilinear error; `O(h⁴)` interior / `O(h³)` boundary 2-D mixed partial finite-difference (`Δ²_xy`) forensics blindly catching **2/2 genuine 1495 Bevilaqua printer typos** on *Tabula proportionum* (`PDF p. 665`: `(22, 18)` and `(29, 11)`); and 4 Ferrara court benchmarks (`ferrara_1495_cap27_houses` Alcabitius `0.0126°` RMS).
- **Al-Ṭūsī, Bruno & Galileo (`bruno_galileo.py`)**: Double-epicycle rectilinear libration (`|y(θ)| < 1e-15` across `360°`, plus Copernicus III.4 obliquity libration); Tycho Brahe's anti-Copernican giant-star diameter bound (`π_max = 60″, θ_app = 120″ => D >= 3,437.75 AU, R_star >= 1.000 AU = 215.0 R_sun`); Giordano Bruno's *De immenso* (`1591`) dark-*terra* reflection contrast (`~2.1 × 10⁻¹⁰` / `+24.18 mag` and `0.746″` separation at `1.34 pc`, proving naked-eye and early-telescopic invisibility); Galileo's *Sidereus Nuncius* (`1610`) lunar mountain altitude (`d = D_moon / 20 => 4.9876 > 4` Italian miles = `8.67 km` IAU); and analytical J2000 Galilean satellite theory (Laplace resonance `λ₁ − 3λ₂ + 2λ₃ ≈ 180°` within `0.014°`) reproducing **8/8** Padua `7–15 January 1610` East/West sides and apparent star counts.
- **Solar Revolutions & Classical Time-Lords (`revolutions.py`)**: Exact `Fraction`-backed *faḍl al-dawr* (`360° × (Y − 365)`) across all **7** canons (`al_battani` `86°36′00″`, `prutenic_mean` `87°18′56.50″`, `alfonsine_1483` `87°18′59.70″`, `ptolemy_almagest` `88°48′00″`, `julian_quarter` `90°00′00″`, `persian_shah_sindhind` `93°02′15″`, `suryasiddhanta_tajika` `93°09′00″`), exact Swiss Ephemeris solar returns (`< 1e-9°`), forensic revolution-canon classification separating tropical vs. sidereal tables (`~58°`–`65°` gulf after 10 years), classical annual/monthly/daily profections, 75-year diurnal and both nocturnal *firdāriyya* variants, and Vettius Valens's 129-month *decennials* with exact `Fraction(m_i * m_j, 129)` sub-sub-period conservation.

### *De Sphaera*, Astrolabe, Mercator, Babylonian & Iatromathematics (`sphaera.py`, `mercator.py`, `babylonian.py`, `iatro.py`)

- ***De Sphaera* & Planispheric Astrolabe (`sphaera.py`, `mercator.py`)**: 39 *Almagest* II.6 parallels, 7 Sacrobosco *climata*, 40 *Noteworthy Cities*, ~`1.4×` Mediterranean longitude-stretch regression (`R² = 0.990`), `12p`/`7p`/`60p` gnomonics, *Analemma* triad, 9-ring *Meteoroscope*; stereographic astrolabe verifying `r_cancer * r_capricorn == r_equator²` to `< 1e-11`, 11 nocturnal 3-point unequal-hour circles (`< 0.2°`), Edward Wright (`1599`) meridional parts, Mercator loxodrome vs. orthodrome, and 10 *Chronologia* (`1569`) historical eclipse audits (`< 1e-4°` syzygy).
- **Babylonian & Bologna Iatromathematics (`babylonian.py`, `iatro.py`)**: Exact `Fraction` System A/B arithmetic, `360 UŠ` anaphora, `×12` vs. `×13` *dodekatemoria*, 31 Normal Stars; Magini (`1607`) 16-station anomalistic lunar *Dies Critici* (`30.58h` Day-7 spread, 4 Venice benchmarks), al-Kindī `2^k` compound degrees, Jābirian `1:3:5:8 = 17` *mīzān al-ḥurūf*, and *melothesia* / *phlebotomia* audits.

---

## 3. Modular Zero-Bundler Web Architecture (`web/`)

The browser workbench opens identically over `file://` or static web hosting with **zero bundlers, zero ES modules, zero external network requests, and zero inline `on*=` or `style=` attributes**. Across Overview + **11** browser instruments (zero tab sprawl), `web/index.html` loads one stylesheet (`web/css/sidera.css`) and five classic scripts in strict dependency order:

1. `web/js/sidera-math.js` — pure deterministic JS kernels verified against Python via Node.js (including spherical trig, eras, *Almagest*, houses, *zīj* & LNEC, *De Sphaera*, Babylonian System A/B, *Planisphaerium* astrolabe & Mercator/Wright, Magini/al-Kindī/Jābir iatromathematics, **Tusi-couple / Bruno / Galileo 1610 Medicean moons, Bianchini 1495 rays, and Solar Revolutions / Firdāriyya / Valens Decennials**);
2. `web/js/sidera-svg.js` — monochrome publication-grade inline `<svg>` renderers with zero text collisions: Circular Wheel, Renaissance Square `Figura Coeli`, Table Residual & `Δ²` Plot (`renderTableResidualsSvg`), Stereographic Planispheric Astrolabe Plate (`renderAstrolabePlateSvg`), and **Galileo's `1610` *Sidereus Nuncius* Medicean Stars Woodcut Stack (`renderMediceanMoonsSvg`)**;
3. `web/js/sidera-presets.js` — verified historical horoscopes, table forensics presets, and *De Sphaera* / Babylonian / Padua cases;
4. `web/js/sidera-corpus.js` — generated reproducibly via `sidera.corpus.export_browser_corpus_js()`, embedding all **125** verified historical charts with precomputed house-canon and **8-engine** ephemeris-tradition audits for instant offline filtering;
5. `web/js/sidera-app.js` — URL deep-linking (`?tool=...&tradition=...&focus=1`), tradition lenses, interactive **125-Chart Historical Sylloge Explorer**, XSS-safe rendering, delegated `addEventListener` wiring, `Copy Footnote`, `Copy LaTeX`, and `Copy DISHAS JSON`.

---

## 4. 125-Chart Open Historical Horoscope Sylloge & Scholarly Interchange (`corpus.py`, `io_formats.py`)

- **Schema & provenance (`src/sidera/data/`)**: `horoscope_record.schema.json` (JSON Schema Draft 2020-12) validates every record across **6 traditions** (`babylonian`, `hellenistic_greek`, `byzantine`, `perso_arabic`, `medieval_latin`, `renaissance_latin`) and **6 categories** (`nativity`, `mundane_ingress`, `conjunction`, `foundation`, `ephemeris_reference`, `decumbiture`), covering `cuneiform`, `greek`, `arabic`, and `latin` numeral scripts.
- **Coverage (`horoscope_corpus_v1.json`, `v1.3.0`)**: **125** primary-source records spanning **2,415 years (`754 BCE` – `AD 1661`)**: `8` Babylonian, `23` Hellenistic Greek, `4` Byzantine, `17` Perso-Arabic, `8` Medieval Latin, and `65` Renaissance & Early Modern charts (`Kepler 1627`, `Galileo 1564` Favaro Vol. XIX, `Reinhold 1551`, `Gaurico 1552`, `Cardano 1578`, `Dasypodius 1578`, `Giuntini 1583`, `Magini 1607`, `Morin 1661`, `Placidus/Francobacci 1675`). Live batch verification (`verify_corpus_all()`) confirms **`125/125`** schema OK, **`125/125`** paleography OK (`1,525` numerals checked), `108` astronomically audited, `64` `(ASC, MC)` latitudes solved, **`60` house systems ranked** across 4 canons (`regiomontanus`: `51`, `alcabitius`: `4`, `placidus`: `4`, `campanus`: `1`), and **`86` ephemeris-tradition classified** across all **8** engines (`alfonsine`: `43`, `rudolphine`: `11`, `swiss`: `8`, `al_battani`: `6`, `prutenic`: `6`, `almagest`: `5`, `handy_tables`: `4`, `toledan`: `3`).
- **Scholarly interchange (`io_formats.py`)**: Balanced `booktabs`/plain-LaTeX critical-apparatus tables (`latex_is_balanced`), DISHAS-style JSON/CSV table round-trips, corpus CSV export, and `kanon` base-60 tuples.

---

## 5. Testing, Cross-Language Parity & Error Handling

- **Python unit & integration tests (`tests/`)**: Cover all 27 library modules, all 8 historical ephemeris engines, Kepler's Mars `8′` proof, Bianchini `1495` rays & 2-D `Δ²_xy` forensics, Tusi-couple / Bruno / Galileo `1610` Medicean moons, all 7 *faḍl al-dawr* canons / *firdāriyya* / Valens `129`-month *decennials*, 125-chart Sylloge schema + batch audits, `CITATION.cff`, `.zenodo.json`, JOSS `paper.md` + `paper.bib` bidirectional verification, all 7 standalone benchmarks, and full CLI JSON/LaTeX/error behavior.
- **Automated Node.js JS-vs-Python parity (`tests/test_web_parity.py`)**: Runs `node --check` on all 5 `web/js/*.js` files, verifies `SIDERA_CORPUS_V1.length === 125` parity with `horoscope_corpus_v1.json`, enforces zero external URLs / inline handlers, asserts zero SVG text collisions across all renderers (including `renderMediceanMoonsSvg`, `renderAstrolabePlateSvg`, `renderTableResidualsSvg`, Wheel, and Square), and verifies `< 1e-6` JS-vs-Python numerical parity across deterministic kernels.
- **CLI contract (`cli.py`)**: Every subcommand supports strict RFC 8259 `--json` (`allow_nan=False`), scholarly subcommands emit balanced `--latex`, and invalid inputs exit cleanly via `SystemExit("sidera: error: ...")` with zero raw Python tracebacks.
