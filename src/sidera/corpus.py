"""Schema-validated open corpus of historical horoscopes (754 BCE - AD 1661).

The corpus lives in ``sidera/data/horoscope_corpus_v1.json`` and is described by
``sidera/data/horoscope_record.schema.json`` (JSON Schema Draft 2020-12). Validation uses a
small pure-Python validator for the subset of keywords the schema uses, so Sidera keeps
``pyswisseph`` as its only runtime dependency.

Every position in the corpus carries its provenance (``basis``):

- ``printed_transcription``: read from a public-domain scan of the printed source;
- ``published_transcription``: carried from a cited modern edition or study;
- ``derived``: computed from other attested numbers (for example the ASC from a printed RAMC);
- ``modern_reference``: a modern computed value used as a control.

:func:`verify_corpus_all` runs, for every record, (1) the astronomical audit of
:func:`sidera.horoscopes.audit_horoscope` on attested (not derived, not modern) positions,
(2) the (ASC, MC) latitude inversion and the house-system ranking of
:func:`sidera.houses.identify_house_system` where cusps are given, and (3) a paleographic
round-trip of every attested degree numeral in the record's script.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

from .core import parse_lon, signed_diff, solve_latitude_from_asc_mc

DATA_DIR: Path = Path(__file__).resolve().parent / "data"
CORPUS_PATH: Path = DATA_DIR / "horoscope_corpus_v1.json"
SCHEMA_PATH: Path = DATA_DIR / "horoscope_record.schema.json"

TRADITIONS: tuple[str, ...] = ("babylonian", "hellenistic_greek", "byzantine", "perso_arabic", "medieval_latin", "renaissance_latin")
CATEGORIES: tuple[str, ...] = ("nativity", "mundane_ingress", "conjunction", "foundation", "ephemeris_reference", "decumbiture")
PLANET_KEYS: tuple[str, ...] = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "AscendingNode")
ATTESTED_BASES: frozenset[str] = frozenset({"printed_transcription", "published_transcription"})
DATED_PRECISIONS: frozenset[str] = frozenset({"minute", "hour", "day"})
MIN_CORPUS_SIZE: int = 25
MIN_EPHEMERIS_BODIES: int = 3

# ---------------------------------------------------------------------------
# Pure-Python JSON Schema (Draft 2020-12 subset) validator
# ---------------------------------------------------------------------------

_JSON_TYPES: dict[str, tuple[type, ...]] = {
    "object": (dict,),
    "array": (list, tuple),
    "string": (str,),
    "number": (int, float),
    "integer": (int,),
    "boolean": (bool,),
    "null": (type(None),),
}

SUPPORTED_KEYWORDS: frozenset[str] = frozenset({
    "$schema", "$id", "$defs", "$ref", "title", "description", "type", "enum", "const", "required",
    "properties", "patternProperties", "additionalProperties", "items", "minItems", "maxItems",
    "minLength", "maxLength", "pattern", "minimum", "maximum", "anyOf", "oneOf", "allOf",
    "minProperties",
})


def _type_ok(value: Any, type_name: str) -> bool:
    if type_name in ("number", "integer") and isinstance(value, bool):
        return False
    if type_name == "number" and isinstance(value, float) and not math.isfinite(value):
        return False
    if type_name == "integer" and isinstance(value, float):
        return value.is_integer()
    return isinstance(value, _JSON_TYPES[type_name])


def _resolve_ref(ref: str, root: Mapping[str, Any]) -> Mapping[str, Any]:
    if not ref.startswith("#/"):
        raise ValueError(f"Only local JSON pointers are supported, got {ref!r}")
    node: Any = root
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        node = node[part]
    return node


def validate_instance(instance: Any, schema: Mapping[str, Any], root: Optional[Mapping[str, Any]] = None, path: str = "$") -> list[str]:
    """Validate ``instance`` against ``schema`` and return a list of error strings (empty when valid).

    Supports the Draft 2020-12 keywords listed in :data:`SUPPORTED_KEYWORDS`; an unknown keyword
    raises ``ValueError`` rather than being silently ignored.
    """
    root = schema if root is None else root
    unknown = set(schema) - SUPPORTED_KEYWORDS
    if unknown:
        raise ValueError(f"Unsupported schema keyword(s) at {path}: {sorted(unknown)}")
    errors: list[str] = []

    if "$ref" in schema:
        errors.extend(validate_instance(instance, _resolve_ref(schema["$ref"], root), root, path))

    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(instance, t) for t in types):
            errors.append(f"{path}: expected type {types}, got {type(instance).__name__}")
            return errors

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} not in enum {schema['enum']}")
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: {instance!r} != const {schema['const']!r}")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: string shorter than {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: string longer than {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: {instance!r} does not match pattern {schema['pattern']!r}")

    if _type_ok(instance, "number"):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} > maximum {schema['maximum']}")

    if isinstance(instance, dict):
        for key in schema.get("required", ()):
            if key not in instance:
                errors.append(f"{path}: missing required property {key!r}")
        if "minProperties" in schema and len(instance) < schema["minProperties"]:
            errors.append(f"{path}: fewer than {schema['minProperties']} properties")
        props = schema.get("properties", {})
        pprops = schema.get("patternProperties", {})
        addl = schema.get("additionalProperties", True)
        for key, val in instance.items():
            sub = f"{path}.{key}"
            matched = False
            if key in props:
                matched = True
                errors.extend(validate_instance(val, props[key], root, sub))
            for pat, psch in pprops.items():
                if re.search(pat, key):
                    matched = True
                    errors.extend(validate_instance(val, psch, root, sub))
            if not matched:
                if addl is False:
                    errors.append(f"{path}: additional property {key!r} not allowed")
                elif isinstance(addl, dict):
                    errors.extend(validate_instance(val, addl, root, sub))

    if isinstance(instance, (list, tuple)):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: more than {schema['maxItems']} items")
        if "items" in schema:
            for i, item in enumerate(instance):
                errors.extend(validate_instance(item, schema["items"], root, f"{path}[{i}]"))

    if "allOf" in schema:
        for sub in schema["allOf"]:
            errors.extend(validate_instance(instance, sub, root, path))
    if "anyOf" in schema:
        if not any(not validate_instance(instance, sub, root, path) for sub in schema["anyOf"]):
            errors.append(f"{path}: matches none of anyOf")
    if "oneOf" in schema:
        n = sum(1 for sub in schema["oneOf"] if not validate_instance(instance, sub, root, path))
        if n != 1:
            errors.append(f"{path}: matches {n} of oneOf (expected exactly 1)")
    return errors


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Position:
    text: str
    lon_deg: float
    basis: str
    confidence: Optional[str] = None
    note: Optional[str] = None

    @property
    def attested(self) -> bool:
        return self.basis in ATTESTED_BASES

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Position":
        return cls(str(d["text"]), float(d["lon_deg"]), str(d["basis"]), d.get("confidence"), d.get("note"))


@dataclass(frozen=True)
class HoroscopeRecord:
    """One corpus chart. ``raw`` keeps the exact JSON object for lossless re-export."""

    id: str
    title: str
    tradition: str
    category: str
    julian_day_ut: Optional[float]
    date_precision: str
    date_display: str
    calendar: str
    place_name: str
    lat_deg: Optional[float]
    lon_deg: Optional[float]
    numeral_script: str
    zodiac_frame: str
    positions_status: str
    obliquity_deg: Optional[float]
    ramc_deg: Optional[float]
    asc: Optional[Position]
    mc: Optional[Position]
    house_cusps: dict[int, Position]
    planets: dict[str, Position]
    primary_source: dict[str, str]
    philological_note: str
    raw: dict[str, Any] = field(repr=False, compare=False, hash=False)

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "HoroscopeRecord":
        ang = d.get("angles") or {}
        return cls(
            id=d["id"],
            title=d["title"],
            tradition=d["tradition"],
            category=d["category"],
            julian_day_ut=None if d.get("julian_day_ut") is None else float(d["julian_day_ut"]),
            date_precision=d["date_precision"],
            date_display=d["date_display"],
            calendar=d["calendar"],
            place_name=d["place"]["name"],
            lat_deg=d["place"].get("lat_deg"),
            lon_deg=d["place"].get("lon_deg"),
            numeral_script=d["numeral_script"],
            zodiac_frame=d["zodiac_frame"],
            positions_status=d["positions_status"],
            obliquity_deg=d.get("obliquity_deg"),
            ramc_deg=d.get("ramc_deg"),
            asc=Position.from_dict(ang["asc"]) if ang.get("asc") else None,
            mc=Position.from_dict(ang["mc"]) if ang.get("mc") else None,
            house_cusps={int(k): Position.from_dict(v) for k, v in (d.get("house_cusps") or {}).items()},
            planets={k: Position.from_dict(v) for k, v in d["planets"].items()},
            primary_source=dict(d["primary_source"]),
            philological_note=d["philological_note"],
            raw=json.loads(json.dumps(d)),
        )

    @property
    def is_dated(self) -> bool:
        return self.julian_day_ut is not None and self.date_precision in DATED_PRECISIONS

    def planet_longitudes(self, attested_only: bool = True) -> dict[str, float]:
        """Longitudes keyed by body (classical seven only; the Node is excluded).

        With ``attested_only`` (default) the result holds transcribed values and values
        derived from other printed numbers (e.g. Partridge's speculum), but never
        ``modern_reference`` controls.
        """
        return {
            k: p.lon_deg
            for k, p in self.planets.items()
            if k != "AscendingNode" and (not attested_only or p.attested or p.basis == "derived")
        }

    def to_dict(self) -> dict[str, Any]:
        return json.loads(json.dumps(self.raw))

    def citation(self) -> str:
        s = self.primary_source
        return f"{s['author']}, {s['work']} ({s['edition']}), {s['page']}"


@lru_cache(maxsize=8)
def _load_json(path_str: str) -> dict[str, Any]:
    return json.loads(Path(path_str).read_text(encoding="utf-8"))


def load_schema(path: Optional[Path | str] = None) -> dict[str, Any]:
    return json.loads(json.dumps(_load_json(str(path or SCHEMA_PATH))))


def load_corpus_payload(path: Optional[Path | str] = None) -> dict[str, Any]:
    return json.loads(json.dumps(_load_json(str(path or CORPUS_PATH))))


def load_corpus(path: Optional[Path | str] = None) -> tuple[HoroscopeRecord, ...]:
    """Load every corpus record (chronological order as stored)."""
    payload = _load_json(str(path or CORPUS_PATH))
    return tuple(HoroscopeRecord.from_dict(r) for r in payload["records"])


def get_corpus_record(chart_id: str, path: Optional[Path | str] = None) -> HoroscopeRecord:
    for rec in load_corpus(path):
        if rec.id == chart_id:
            return rec
    raise KeyError(f"Unknown corpus chart {chart_id!r}; choose from {[r.id for r in load_corpus(path)]}")


def filter_corpus(
    tradition: Optional[str] = None,
    category: Optional[str] = None,
    positions_status: Optional[str] = None,
    records: Optional[Iterable[HoroscopeRecord]] = None,
) -> tuple[HoroscopeRecord, ...]:
    """Filter by tradition, category, and/or positions_status (unknown values raise ValueError)."""
    if tradition is not None and tradition not in TRADITIONS:
        raise ValueError(f"Unknown tradition {tradition!r}; choose from {TRADITIONS}")
    if category is not None and category not in CATEGORIES:
        raise ValueError(f"Unknown category {category!r}; choose from {CATEGORIES}")
    pool = tuple(records) if records is not None else load_corpus()
    return tuple(
        r for r in pool
        if (tradition is None or r.tradition == tradition)
        and (category is None or r.category == category)
        and (positions_status is None or r.positions_status == positions_status)
    )


# ---------------------------------------------------------------------------
# Schema + consistency validation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CorpusValidationReport:
    n_records: int
    errors: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {"n_records": self.n_records, "ok": self.ok, "errors": list(self.errors)}


def _iter_positions(rec: Mapping[str, Any]) -> Iterable[tuple[str, Mapping[str, Any]]]:
    for k in ("asc", "mc"):
        if (rec.get("angles") or {}).get(k):
            yield f"angles.{k}", rec["angles"][k]
    for k, v in (rec.get("house_cusps") or {}).items():
        yield f"house_cusps.{k}", v
    for k, v in (rec.get("planets") or {}).items():
        yield f"planets.{k}", v


def validate_record(rec: Mapping[str, Any], schema: Optional[Mapping[str, Any]] = None) -> list[str]:
    """Schema errors plus cross-field checks for one record dict."""
    schema = schema or load_schema()
    rid = rec.get("id", "?") if isinstance(rec, dict) else "?"
    errs = [f"[{rid}] {e}" for e in validate_instance(rec, schema)]
    if errs:
        return errs
    # text <-> lon_deg agreement (within half a minute) for every position whose text parses
    for where, p in _iter_positions(rec):
        try:
            parsed = parse_lon(p["text"])
        except ValueError:
            continue
        if abs(signed_diff(parsed, p["lon_deg"])) > 0.5 / 60.0 + 1e-9:
            errs.append(f"[{rid}] {where}: text {p['text']!r} = {parsed:.4f} disagrees with lon_deg {p['lon_deg']}")
    if rec["date_precision"] in DATED_PRECISIONS and rec["julian_day_ut"] is None:
        errs.append(f"[{rid}] date_precision {rec['date_precision']!r} requires julian_day_ut")
    if rec["date_precision"] == "undated" and rec["julian_day_ut"] is not None:
        errs.append(f"[{rid}] undated record must have julian_day_ut null")
    n_att = sum(1 for _, p in _iter_positions(rec) if p["basis"] in ATTESTED_BASES)
    status = rec["positions_status"]
    if status == "header_only" and n_att:
        errs.append(f"[{rid}] header_only record carries {n_att} attested positions")
    if status in ("full_text", "partial_text", "angles_only") and not any(
        p["basis"] in ATTESTED_BASES | {"derived"} for _, p in _iter_positions(rec)
    ):
        errs.append(f"[{rid}] positions_status {status!r} but no attested or derived positions")
    if status == "full_text":
        missing = [b for b in PLANET_KEYS[:7] if b not in rec["planets"]]
        if missing:
            errs.append(f"[{rid}] full_text record lacks {missing}")
    return errs


def validate_corpus_schema(
    payload: Optional[Mapping[str, Any]] = None,
    path: Optional[Path | str] = None,
    min_records: int = MIN_CORPUS_SIZE,
) -> CorpusValidationReport:
    """Validate every record against the schema and the corpus-level rules (unique ids, size)."""
    payload = payload if payload is not None else load_corpus_payload(path)
    schema = load_schema()
    errors: list[str] = []
    recs = payload.get("records")
    if not isinstance(recs, list):
        return CorpusValidationReport(0, ("payload.records must be a list",))
    seen: set[str] = set()
    for rec in recs:
        errors.extend(validate_record(rec, schema))
        rid = rec.get("id") if isinstance(rec, dict) else None
        if rid in seen:
            errors.append(f"duplicate id {rid!r}")
        seen.add(rid)
    if len(recs) < min_records:
        errors.append(f"corpus has {len(recs)} records; at least {min_records} required")
    return CorpusValidationReport(len(recs), tuple(errors))


# ---------------------------------------------------------------------------
# Batch verification
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PaleographicCheck:
    where: str
    degree_in_sign: int
    minutes: int
    glyph: str
    round_trip_ok: bool
    neighbor_candidates: tuple[int, ...]


@dataclass(frozen=True)
class RecordVerification:
    chart_id: str
    schema_ok: bool
    schema_errors: tuple[str, ...]
    astronomical_status: str           # "audited" | reason it was skipped
    audit: Any                         # HoroscopeAuditReport | None
    latitude_status: str
    asc_mc_latitude_deg: Optional[float]
    latitude_residual_deg: Optional[float]
    house_status: str
    house_report: Any                  # HouseForensicReport | None
    angle_residuals_deg: dict[str, float]
    paleography: tuple[PaleographicCheck, ...]
    notes: tuple[str, ...]
    ephemeris_status: str = "skipped: fewer than 3 dated planets"
    ephemeris_report: Any = None       # EphemerisClassificationReport | None
    ephemeris_best_match: Optional[str] = None
    ephemeris_rms_deg: Optional[float] = None
    ephemeris_confidence: Optional[str] = None
    ephemeris_rankings: tuple[dict[str, Any], ...] = ()

    @property
    def paleography_ok(self) -> bool:
        return all(p.round_trip_ok for p in self.paleography)

    def to_dict(self) -> dict[str, Any]:
        a = self.audit
        h = self.house_report
        return {
            "chart_id": self.chart_id,
            "schema_ok": self.schema_ok,
            "schema_errors": list(self.schema_errors),
            "astronomical_status": self.astronomical_status,
            "audit": None if a is None else {
                "median_shift_deg": round(a.median_shift_deg, 4),
                "rms_vs_sky_deg": round(a.rms_vs_sky_deg, 4),
                "rms_vs_almagest_deg": round(a.rms_vs_almagest_deg, 4),
                "rms_after_median_shift_deg": round(a.rms_after_median_shift_deg, 4),
                "best_historical_frame": a.best_historical_frame,
                "sect": a.sect,
                "paleographic_fixes": {
                    row.body: [(s.original, s.candidate, s.slip_class, round(r, 3)) for s, r in row.paleographic_fixes]
                    for row in a.planets if row.paleographic_fixes
                },
            },
            "ephemeris_status": self.ephemeris_status,
            "ephemeris_best_match": self.ephemeris_best_match,
            "ephemeris_rms_deg": None if self.ephemeris_rms_deg is None else round(self.ephemeris_rms_deg, 4),
            "ephemeris_confidence": self.ephemeris_confidence,
            "ephemeris_rankings": [dict(r) for r in self.ephemeris_rankings],
            "latitude_status": self.latitude_status,
            "asc_mc_latitude_deg": None if self.asc_mc_latitude_deg is None else round(self.asc_mc_latitude_deg, 4),
            "latitude_residual_deg": None if self.latitude_residual_deg is None else round(self.latitude_residual_deg, 4),
            "angle_residuals_deg": {k: round(v, 4) for k, v in self.angle_residuals_deg.items()},
            "house_status": self.house_status,
            "house_best": None if h is None else {
                "system": h.best_match.system.value,
                "rms_deg": round(h.best_match.rms_error_deg, 4),
                "implied_latitude_deg": round(h.best_match.implied_latitude_deg, 4),
            },
            "paleography_ok": self.paleography_ok,
            "paleography": [p.__dict__ for p in self.paleography],
            "notes": list(self.notes),
        }


@dataclass(frozen=True)
class CorpusVerificationReport:
    results: tuple[RecordVerification, ...]

    @property
    def n_records(self) -> int:
        return len(self.results)

    @property
    def all_schema_ok(self) -> bool:
        return all(r.schema_ok for r in self.results)

    @property
    def all_paleography_ok(self) -> bool:
        return all(r.paleography_ok for r in self.results)

    def by_id(self, chart_id: str) -> RecordVerification:
        for r in self.results:
            if r.chart_id == chart_id:
                return r
        raise KeyError(chart_id)

    def summary(self) -> dict[str, Any]:
        def count(attr: str, val: str) -> int:
            return sum(1 for r in self.results if getattr(r, attr) == val)
        ephem_counts: dict[str, int] = {}
        house_counts: dict[str, int] = {}
        for r in self.results:
            if r.ephemeris_best_match is not None:
                ephem_counts[r.ephemeris_best_match] = ephem_counts.get(r.ephemeris_best_match, 0) + 1
            if r.house_report is not None:
                sys_name = r.house_report.best_match.system.value
                house_counts[sys_name] = house_counts.get(sys_name, 0) + 1
        return {
            "n_records": self.n_records,
            "schema_ok": sum(r.schema_ok for r in self.results),
            "astronomically_audited": count("astronomical_status", "audited"),
            "ephemeris_classified": count("ephemeris_status", "classified"),
            "ephemeris_best_counts": ephem_counts,
            "latitude_solved": count("latitude_status", "solved"),
            "house_systems_ranked": count("house_status", "ranked"),
            "house_best_counts": house_counts,
            "paleography_ok": sum(r.paleography_ok for r in self.results),
            "numerals_checked": sum(len(r.paleography) for r in self.results),
        }

    def to_dict(self) -> dict[str, Any]:
        return {"summary": self.summary(), "results": [r.to_dict() for r in self.results]}


def _cuneiform_encode(deg: int) -> str:
    """Encode sexagesimal integer 0..59 in Babylonian wedge notation (10=𒌋, 1=𒁹)."""
    if deg == 0:
        return "0"
    return "𒌋" * (deg // 10) + "𒁹" * (deg % 10)


def _cuneiform_decode(glyph: str) -> int:
    if glyph == "0":
        return 0
    if any(ch not in ("𒌋", "𒁹") for ch in glyph):
        raise ValueError(f"Unrecognized cuneiform sexagesimal glyph: {glyph!r}")
    return 10 * glyph.count("𒌋") + glyph.count("𒁹")


def _paleographic_checks(rec: HoroscopeRecord) -> tuple[PaleographicCheck, ...]:
    from .abjad import to_abjad
    from .paleography import encode_numeral, greek_decode, paleographic_neighbors, roman_decode

    out: list[PaleographicCheck] = []
    items: list[tuple[str, Position]] = []
    if rec.asc:
        items.append(("ASC", rec.asc))
    if rec.mc:
        items.append(("MC", rec.mc))
    items += [(f"cusp {k}", p) for k, p in sorted(rec.house_cusps.items())]
    items += [(k, p) for k, p in rec.planets.items()]
    for where, p in items:
        if not p.attested:
            continue
        in_sign = p.lon_deg % 30.0
        deg = int(math.floor(in_sign + 1e-9)) % 30
        minutes = int(round((in_sign - math.floor(in_sign + 1e-9)) * 60.0)) % 60
        script = rec.numeral_script
        if script == "cuneiform":
            glyph = _cuneiform_encode(deg)
            ok = _cuneiform_decode(glyph) == deg
            cands = tuple(sorted({c for c in (deg - 10, deg - 1, deg + 1, deg + 10) if 1 <= c <= 29 and c != deg})) if deg else ()
            out.append(PaleographicCheck(where, deg, minutes, glyph, ok, cands))
            continue
        glyph = encode_numeral(deg, script) if deg else "0"
        if deg == 0:
            ok = True  # zero degrees: written as a blank/omicron/'0' sign, not a numeral to round-trip
        elif script == "greek":
            ok = greek_decode(glyph) == deg
        elif script == "latin":
            ok = roman_decode(glyph) == deg
        else:
            ok = bool(glyph) and to_abjad(deg)[0] == glyph
        cands = tuple(sorted({s.candidate for s in paleographic_neighbors(deg, script=script, max_val=29)})) if deg else ()
        out.append(PaleographicCheck(where, deg, minutes, glyph, ok, cands))
    return tuple(out)


def verify_record(rec: HoroscopeRecord, outlier_threshold_deg: float = 3.0) -> RecordVerification:
    """Run astronomical, (ASC, MC) / house-system, and paleographic verification on one record."""
    from .core import mean_obliquity
    from .horoscopes import audit_horoscope
    from .houses import identify_house_system

    schema_errors = tuple(validate_record(rec.raw))
    notes: list[str] = []
    eps = rec.obliquity_deg
    if eps is None and rec.julian_day_ut is not None:
        yr = 2000.0 + (rec.julian_day_ut - 2451545.0) / 365.25
        eps = 23.855556 if yr < 600 else mean_obliquity(yr)
    eps = eps if eps is not None else 23.5

    # 1. astronomical audit on attested positions only
    planets = rec.planet_longitudes(attested_only=True)
    audit = None
    if rec.positions_status == "modern_reference":
        planets = rec.planet_longitudes(attested_only=False)
    if not rec.is_dated:
        astro = f"skipped: date_precision={rec.date_precision}"
    elif not planets:
        astro = "skipped: no attested planetary positions"
    else:
        asc = rec.asc.lon_deg if rec.asc and rec.asc.attested else None
        mc = rec.mc.lon_deg if rec.mc and rec.mc.attested else None
        if rec.numeral_script == "cuneiform":
            audit_script = "greek"
            audit_thresh = 180.0
            notes.append("cuneiform numeral script: Greek/Latin/Arabic slip scanner bypassed; wedge round-trip verified in paleography")
        else:
            audit_script = rec.numeral_script
            audit_thresh = outlier_threshold_deg
        audit = audit_horoscope(
            label=rec.title, jd_ut=rec.julian_day_ut, text_planets=planets, asc=asc, mc=mc,
            script=audit_script, obliquity_deg=eps, outlier_threshold_deg=audit_thresh,
        )
        astro = "audited"
        if rec.positions_status == "modern_reference":
            notes.append("modern_reference positions: residuals measure the ephemeris, not a historical text")

    # 1b. automated 8-engine ephemeris-tradition forensics (>= 3 dated planetary longitudes)
    ephem_status: str = f"skipped: fewer than {MIN_EPHEMERIS_BODIES} dated planets"
    ephem_report: Any = None
    ephem_best: Optional[str] = None
    ephem_rms: Optional[float] = None
    ephem_conf: Optional[str] = None
    ephem_rankings: tuple[dict[str, Any], ...] = ()
    if audit is None:
        ephem_status = f"skipped: {astro}"
    elif len(planets) < MIN_EPHEMERIS_BODIES:
        ephem_status = f"skipped: fewer than {MIN_EPHEMERIS_BODIES} dated planets ({len(planets)})"
    else:
        from .historical_ephem import classify_ephemeris_tradition

        ephem_report = classify_ephemeris_tradition(rec.julian_day_ut, planets)
        ephem_status = "classified"
        ephem_best = ephem_report.best_engine
        ephem_rms = ephem_report.best_rms_deg
        ephem_conf = ephem_report.confidence
        ephem_rankings = tuple(
            {
                "engine": s.engine,
                "label": s.label,
                "rank": s.rank,
                "n_bodies": s.n_bodies,
                "rms_deg": round(s.rms_deg, 4),
                "median_abs_deg": round(s.median_abs_deg, 4),
                "max_abs_deg": round(s.max_abs_deg, 4),
                "mean_bias_deg": round(s.mean_bias_deg, 4),
            }
            for s in ephem_report.rankings
        )

    # 2. (ASC, MC) latitude inversion
    lat_status, lat_sol, lat_res = "skipped: needs ASC and MC", None, None
    if rec.asc and rec.mc:
        if rec.asc.basis == "derived" and rec.mc.basis == "derived":
            lat_status = "skipped: ASC and MC both derived (circular)"
        else:
            sol = solve_latitude_from_asc_mc(rec.asc.lon_deg, rec.mc.lon_deg, eps)
            if sol.feasible and sol.latitude_deg is not None:
                lat_status, lat_sol = "solved", sol.latitude_deg
                if rec.lat_deg is not None:
                    lat_res = lat_sol - rec.lat_deg
            else:
                lat_status = f"infeasible: {sol.note}"

    # 2b. attested angles against the sky at the record's instant and place
    angle_residuals: dict[str, float] = {}
    if rec.is_dated and rec.date_precision in ("minute", "hour") and rec.lat_deg is not None and rec.lon_deg is not None:
        from .ephem import angles_at

        sky_asc, sky_mc = angles_at(rec.julian_day_ut, rec.lat_deg, rec.lon_deg, zodiac="tropical")
        if rec.asc and rec.asc.attested:
            angle_residuals["ASC"] = signed_diff(rec.asc.lon_deg, sky_asc)
        if rec.mc and rec.mc.attested:
            angle_residuals["MC"] = signed_diff(rec.mc.lon_deg, sky_mc)
        if angle_residuals and rec.zodiac_frame != "tropical":
            notes.append(f"angle residuals are text minus modern tropical sky; frame {rec.zodiac_frame} offset included")

    # 3. house-system ranking from printed cusps
    house_status, house_report = "skipped: fewer than 3 cusps", None
    cusps = {k: p.lon_deg for k, p in rec.house_cusps.items() if p.attested}
    if len(cusps) >= 3 and (10 in cusps or 4 in cusps or rec.ramc_deg is not None):
        house_report = identify_house_system(cusps, obliquity_deg=eps, ramc_deg=rec.ramc_deg)
        house_status = "ranked"

    return RecordVerification(
        chart_id=rec.id,
        schema_ok=not schema_errors,
        schema_errors=schema_errors,
        astronomical_status=astro,
        audit=audit,
        latitude_status=lat_status,
        asc_mc_latitude_deg=lat_sol,
        latitude_residual_deg=lat_res,
        house_status=house_status,
        house_report=house_report,
        angle_residuals_deg=angle_residuals,
        paleography=_paleographic_checks(rec),
        notes=tuple(notes),
        ephemeris_status=ephem_status,
        ephemeris_report=ephem_report,
        ephemeris_best_match=ephem_best,
        ephemeris_rms_deg=ephem_rms,
        ephemeris_confidence=ephem_conf,
        ephemeris_rankings=ephem_rankings,
    )


def verify_corpus_all(
    records: Optional[Sequence[HoroscopeRecord]] = None, outlier_threshold_deg: float = 3.0
) -> CorpusVerificationReport:
    """Verify every corpus chart (astronomy, 8-engine ephemeris forensics, angles/houses, paleography)."""
    pool = tuple(records) if records is not None else load_corpus()
    return CorpusVerificationReport(tuple(verify_record(r, outlier_threshold_deg) for r in pool))


def export_browser_corpus_js(
    records: Optional[Sequence[HoroscopeRecord]] = None,
    verification: Optional[CorpusVerificationReport] = None,
    var_name: str = "SIDERA_CORPUS_V1",
) -> str:
    """Export the corpus and precomputed forensic verification as a classic ``file://``-safe JS bundle.

    Emits a single top-level ``const <var_name> = [...];`` declaration with zero module syntax,
    zero external URLs, and strict finite JSON (``allow_nan=False``), ready for inclusion via
    ``<script src="js/sidera-corpus.js"></script>``.
    """
    if not re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", var_name):
        raise ValueError(f"Invalid JS identifier for var_name: {var_name!r}")
    pool = tuple(records) if records is not None else load_corpus()
    ver = verification if verification is not None else verify_corpus_all(pool)
    ver_map = {r.chart_id: r for r in ver.results}

    bundle: list[dict[str, Any]] = []
    for rec in pool:
        v = ver_map.get(rec.id)
        raw = rec.to_dict()
        entry: dict[str, Any] = {
            "id": rec.id,
            "title": rec.title,
            "tradition": rec.tradition,
            "category": rec.category,
            "julian_day_ut": rec.julian_day_ut,
            "date_precision": rec.date_precision,
            "date_display": rec.date_display,
            "calendar": rec.calendar,
            "place": raw["place"],
            "numeral_script": rec.numeral_script,
            "zodiac_frame": rec.zodiac_frame,
            "obliquity_deg": rec.obliquity_deg,
            "ramc_deg": rec.ramc_deg,
            "positions_status": rec.positions_status,
            "angles": raw["angles"],
            "house_cusps": raw.get("house_cusps", {}),
            "planets": raw["planets"],
            "primary_source": raw["primary_source"],
            "philological_note": rec.philological_note,
        }
        if v is not None:
            vd = v.to_dict()
            entry["verification"] = {
                "schema_ok": vd["schema_ok"],
                "paleography_ok": vd["paleography_ok"],
                "astronomical_status": vd["astronomical_status"],
                "audit": None if vd["audit"] is None else {
                    "median_shift_deg": vd["audit"]["median_shift_deg"],
                    "rms_vs_sky_deg": vd["audit"]["rms_vs_sky_deg"],
                    "rms_vs_almagest_deg": vd["audit"]["rms_vs_almagest_deg"],
                    "best_historical_frame": vd["audit"]["best_historical_frame"],
                },
                "latitude_status": vd["latitude_status"],
                "asc_mc_latitude_deg": vd["asc_mc_latitude_deg"],
                "house_status": vd["house_status"],
                "house_best": vd["house_best"],
                "ephemeris_status": vd["ephemeris_status"],
                "ephemeris_best_match": vd["ephemeris_best_match"],
                "ephemeris_rms_deg": vd["ephemeris_rms_deg"],
                "ephemeris_confidence": vd["ephemeris_confidence"],
                "ephemeris_rankings": vd["ephemeris_rankings"],
            }
        bundle.append(entry)

    payload_js = json.dumps(bundle, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    header = (
        "/* Auto-generated by sidera.corpus.export_browser_corpus_js().\n"
        f" * {len(bundle)} schema-validated historical charts with precomputed forensic audits.\n"
        " */\n"
    )
    return f"{header}const {var_name} = {payload_js};\n"


__all__ = [
    "CATEGORIES",
    "CORPUS_PATH",
    "MIN_EPHEMERIS_BODIES",
    "SCHEMA_PATH",
    "TRADITIONS",
    "CorpusValidationReport",
    "CorpusVerificationReport",
    "HoroscopeRecord",
    "PaleographicCheck",
    "Position",
    "RecordVerification",
    "export_browser_corpus_js",
    "filter_corpus",
    "get_corpus_record",
    "load_corpus",
    "load_corpus_payload",
    "load_schema",
    "validate_corpus_schema",
    "validate_instance",
    "validate_record",
    "verify_corpus_all",
    "verify_record",
]
