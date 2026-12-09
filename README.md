# Sidera

**Open-source verification tools and worked dossiers for historical horoscopes, pre-modern planetary tables, and scribal numeral slips.**

`Sidera` helps historians of the astral sciences, classicists, Arabists, and editors check the astronomy and paleography of ancient, medieval, and early-modern horoscopes without installing anything.

## Open in Browser (No Installation Required)

- **[Overview & Focused Instruments](https://barbaricspheres.github.io/sidera/)** — Pick a single question or filter by tradition:
  - **[Arabic & Persian Tools](https://barbaricspheres.github.io/sidera/?tradition=persian&tool=chain)** — Annual revolution chains, `(ASC, MC)` chart latitudes, Arabic *abjad* numeral slips, and Saturn–Jupiter conjunction tables.
  - **[Greek & Latin Tools](https://barbaricspheres.github.io/sidera/?tradition=greek&tool=almagest)** — Horoscope auditing against Ptolemy's *Almagest* and modern ephemerides, ancient calendar eras, classical bounds, and Greek/Roman numeral slips.
- **Worked Verification Dossiers (Print / PDF Ready):**
  - **[Abū Maʿshar & Mūsā b. Nawbakht (*BRD* & *PE*)](https://barbaricspheres.github.io/sidera/verification_notes.html)**
  - **[Ptolemy's *Almagest* & Ancient Greek/Renaissance Horoscopes](https://barbaricspheres.github.io/sidera/greek_latin_notes.html)**

## Python Library & CLI

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Full CLI subcommands, JSON output flags, Python module overview, and reproducible benchmark scripts are documented in **[docs/CLI_REFERENCE.md](docs/CLI_REFERENCE.md)**.

## License & Citation

Authored by **Jonathan Kraft** (*Barbaric Spheres* · [ORCID 0009-0002-8211-7853](https://orcid.org/0009-0002-8211-7853)). Distributed under the **GNU Affero General Public License v3.0 or later (`AGPL-3.0-or-later`)** for full open-source compatibility with the Swiss Ephemeris (`pyswisseph`). Machine-readable citation metadata is provided in [`CITATION.cff`](CITATION.cff).
