# Sidera (`v1.3.0`)

**Open-source computational verification, eight-engine historical ephemerides, and paleographic forensics for pre-modern horoscopes, planetary tables, spherical instruments, and scribal numeral slips.**

`Sidera` helps historians of the astral sciences, classicists, Arabists, and manuscript editors audit ancient, medieval, and early-modern astronomical figures and tables reproducibly—either in Python or directly in an offline, zero-dependency browser workbench.

## Open in Browser (No Installation Required)

- **[Live Workbench & Focused Instruments](https://barbaricspheres.github.io/sidera/)** — Zero-bundler static application (`web/index.html`, works offline over `file://` with `< 5 ms` local filtering across the bundled 125-chart Sylloge):
  - **[Arabic & Persian Tools](https://barbaricspheres.github.io/sidera/?tradition=persian&tool=chain)** — Annual revolution chains (*faḍl al-dawr*), `(ASC, MC)` chart latitudes, Eastern Arabic *abjad* numeral slips, and Saturn–Jupiter conjunction tables.
  - **[Greek & Latin Tools](https://barbaricspheres.github.io/sidera/?tradition=greek&tool=almagest)** — Eight-engine historical ephemeris classification, ancient calendar eras, classical bounds, spherical house-division inversion, primary directions, astrolabe plates, and Greek/Roman numeral slips.
- **Worked Verification Dossiers (Print / PDF Ready):**
  - **[Abū Maʿshar & Mūsā b. Nawbakht (*BRD* & *PE*)](https://barbaricspheres.github.io/sidera/verification_notes.html)**
  - **[Ptolemy's *Almagest* & Ancient Greek/Renaissance Horoscopes](https://barbaricspheres.github.io/sidera/greek_latin_notes.html)**

## Scope & Four-Layer Architecture (`v1.3.0`)

- **27 deterministic Python modules (`812` public exports)** across four downward-flowing layers (`core`/`ephem`/`eras` → historical planetary, geodesy, instrument, and table engines → classical timing, house, direction, and paleographic forensics → open-data corpus, DISHAS/`kanon`/LaTeX interchange, and CLI), requiring only the Python standard library and `pyswisseph`.
- **Eight-engine planetary & lunar-node suite + automated tradition classifier:** Side-by-side analytical models for Ptolemy's *Almagest* (with 3-D Book XIII latitudes), *Handy Tables*, al-Battānī's *Zīj al-Ṣābiʾ*, the *Toledan Tables* (`1080`, Thābit pure trepidation), Erhard Ratdolt's `1483` *Tabulae Alfonsinae* (`68` Toledo radices verified across `51` era pairs to `≤ 0.0314″`), Erasmus Reinhold's `1551` Copernican *Prutenicae Tabulae*, Johannes Kepler's `1627` elliptical *Tabulae Rudolphinae*, and the modern Swiss Ephemeris.
- **125-chart JSON Schema (Draft 2020-12) Open Historical Horoscope Sylloge:** Spanning `754 BCE` to `AD 1661` across Babylonian, Hellenistic Greek, Byzantine, Perso-Arabic, Medieval Latin, and Renaissance Latin sources (`src/sidera/data/horoscope_corpus_v1.json`).
- **1,326 automated tests** across `24` test suites—including `152` cross-runtime Python-vs-JavaScript numerical parity (`< 10⁻⁶ deg`) and SVG verification checks, `55/55` primary-direction benchmarks, and seven standalone historical verification scripts in `examples/`.
- **Scholarly manuscript & interchange:** Turnkey *Journal of Open Source Software* manuscript package in [`joss/paper.md`](joss/paper.md) (`joss/paper.bib`), machine-readable citation metadata ([`CITATION.cff`](CITATION.cff), [`.zenodo.json`](.zenodo.json)), and one-command export to DISHAS JSON/CSV and balanced LaTeX `booktabs` critical apparatus.

## Python Library & CLI

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Full CLI subcommands, JSON/LaTeX output flags, module overview, and reproducible benchmark scripts are documented in **[docs/CLI_REFERENCE.md](docs/CLI_REFERENCE.md)**.

## License & Citation

Authored by **Jonathan Kraft** (*Barbaric Spheres* · [ORCID 0009-0002-8211-7853](https://orcid.org/0009-0002-8211-7853)). Distributed under the **GNU Affero General Public License v3.0 or later (`AGPL-3.0-or-later`)** for full open-source compatibility with the Swiss Ephemeris (`pyswisseph`). Machine-readable citation metadata is provided in [`CITATION.cff`](CITATION.cff).
