"""v0.6: schema-validated open horoscope corpus and scholarly interchange layer."""

from __future__ import annotations

import copy
import json
import math

import pytest

from sidera import corpus, io_formats
from sidera.corpus import (
    CATEGORIES,
    TRADITIONS,
    filter_corpus,
    get_corpus_record,
    load_corpus,
    load_corpus_payload,
    load_schema,
    validate_corpus_schema,
    validate_instance,
    validate_record,
    verify_corpus_all,
)
from sidera.core import parse_lon, signed_diff
from sidera.horoscopes import audit_benchmark
from sidera.io_formats import (
    export_corpus_csv,
    export_dishas_table_json,
    export_latex_directions_table,
    export_latex_horoscope_table,
    export_latex_houses_table,
    export_table_csv,
    from_kanon_sexagesimal_tuple,
    import_dishas_table_json,
    import_table_csv,
    kanon_string,
    latex_escape,
    latex_is_balanced,
    to_kanon_sexagesimal_tuple,
)


@pytest.fixture(scope="module")
def records():
    return load_corpus()


@pytest.fixture(scope="module")
def verification():
    return verify_corpus_all()


# ------------------------------------------------------------------ schema & corpus shape


def test_schema_is_draft_2020_12_and_uses_only_supported_keywords():
    schema = load_schema()
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in ("properties", "patternProperties", "$defs"):
                    for sub in v.values():
                        walk(sub)
                elif isinstance(v, (dict, list)):
                    walk(v)
                if k not in ("properties", "patternProperties", "$defs"):
                    assert k in corpus.SUPPORTED_KEYWORDS, k
        elif isinstance(node, list):
            for x in node:
                walk(x)

    walk(schema)


def test_corpus_has_25_plus_records_and_validates(records):
    rep = validate_corpus_schema()
    assert rep.ok, rep.errors
    assert rep.n_records >= 30
    assert len(records) == rep.n_records


def test_every_record_validates_individually():
    schema = load_schema()
    for rec in load_corpus_payload()["records"]:
        assert validate_record(rec, schema) == [], rec["id"]


def test_ids_unique_and_span_754bce_to_1661(records):
    ids = [r.id for r in records]
    assert len(ids) == len(set(ids))
    dated = [r.julian_day_ut for r in records if r.julian_day_ut is not None]
    assert min(dated) < 1446400.0          # Tarutius, Oct 754 BCE
    assert max(dated) > 2318000.0          # after 1634 CE
    assert {"tarutius_rome_754bce", "parilia_rome_753bce", "hadrian_l76", "seyrig_gem_215",
            "abu_mashar_571", "musa_nawbakht_928", "paradosis_1352_12_25", "regiomontanus_1436",
            "regiomontanus_prob14_1467", "cardano_own_1501", "conjunction_1504_cancer",
            "cardano_hamilton_1512", "cardano_edward_vi_1537", "cromwell_1599",
            "placidus_mantua_1609", "louis_xiv_1638"} <= set(ids)


def test_chronological_order_of_dated_records(records):
    jds = [r.julian_day_ut for r in records if r.julian_day_ut is not None]
    assert jds == sorted(jds)


def test_all_traditions_and_most_categories_present(records):
    assert {r.tradition for r in records} == set(TRADITIONS)
    assert {"nativity", "mundane_ingress", "foundation", "conjunction", "ephemeris_reference"} <= {r.category for r in records}


def test_every_position_states_basis_and_text_agrees_with_lon(records):
    for r in records:
        pts = list(r.planets.values()) + list(r.house_cusps.values()) + [p for p in (r.asc, r.mc) if p]
        for p in pts:
            assert p.basis in ("printed_transcription", "published_transcription", "derived", "modern_reference")
            try:
                parsed = parse_lon(p.text)
            except ValueError:
                continue
            assert abs(signed_diff(parsed, p.lon_deg)) <= 0.5 / 60 + 1e-9, (r.id, p.text)


def test_modern_reference_values_never_masquerade_as_transcriptions(records):
    for r in records:
        if r.positions_status == "modern_reference":
            assert all(p.basis == "modern_reference" for p in r.planets.values()), r.id
        if r.positions_status == "header_only":
            assert not r.planets and r.asc is None and r.mc is None


def test_get_and_filter(records):
    h = get_corpus_record("hadrian_l76")
    assert h.tradition == "hellenistic_greek" and h.category == "nativity"
    assert set(h.planet_longitudes()) == {"Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"}
    with pytest.raises(KeyError):
        get_corpus_record("no_such_chart")
    pa = filter_corpus(tradition="perso_arabic")
    assert len(pa) >= 8 and all(r.tradition == "perso_arabic" for r in pa)
    ingress = filter_corpus(tradition="perso_arabic", category="mundane_ingress")
    assert {r.id for r in ingress} >= {"abu_mashar_571", "abu_mashar_749", "abu_mashar_809", "musa_nawbakht_943"}
    assert filter_corpus(category="foundation") == tuple(r for r in records if r.category == "foundation")
    with pytest.raises(ValueError):
        filter_corpus(tradition="babylonian")
    with pytest.raises(ValueError):
        filter_corpus(category="election")


def test_record_round_trip_lossless(records):
    for r in records:
        again = corpus.HoroscopeRecord.from_dict(r.to_dict())
        assert again == r


# ------------------------------------------------------------------ validator negatives


def _hadrian_raw():
    return copy.deepcopy(get_corpus_record("hadrian_l76").raw)


@pytest.mark.parametrize(
    "mutate, fragment",
    [
        (lambda d: d.pop("primary_source"), "missing required property 'primary_source'"),
        (lambda d: d.__setitem__("tradition", "babylonian"), "not in enum"),
        (lambda d: d.__setitem__("julian_day_ut", "1748000"), "expected type"),
        (lambda d: d["planets"].__setitem__("Pluto", {"text": "1 Ari", "lon_deg": 1.0, "basis": "derived"}), "additional property 'Pluto'"),
        (lambda d: d["planets"]["Sun"].__setitem__("lon_deg", 361.0), "maximum"),
        (lambda d: d["planets"]["Sun"].__setitem__("basis", "guess"), "not in enum"),
        (lambda d: d.__setitem__("id", "Bad Id"), "pattern"),
        (lambda d: d["place"].__setitem__("lat_deg", 95.0), "maximum"),
        (lambda d: d.__setitem__("house_cusps", {"13": {"text": "1 Ari", "lon_deg": 1.0, "basis": "derived"}}), "additional property '13'"),
        (lambda d: d["angles"].__setitem__("asc", 5), "anyOf"),
    ],
)
def test_schema_rejects_bad_records(mutate, fragment):
    d = _hadrian_raw()
    mutate(d)
    errs = validate_record(d)
    assert errs and any(fragment in e for e in errs), errs


def test_cross_field_checks():
    d = _hadrian_raw()
    d["planets"]["Sun"]["lon_deg"] = 310.0  # text says 8 Aquarius = 308
    assert any("disagrees" in e for e in validate_record(d))
    d = _hadrian_raw()
    d["julian_day_ut"] = None
    assert any("requires julian_day_ut" in e for e in validate_record(d))
    d = _hadrian_raw()
    del d["planets"]["Saturn"]
    assert any("full_text record lacks" in e for e in validate_record(d))


def test_corpus_level_rules():
    payload = load_corpus_payload()
    dup = copy.deepcopy(payload)
    dup["records"].append(copy.deepcopy(dup["records"][0]))
    assert any("duplicate id" in e for e in validate_corpus_schema(dup).errors)
    small = {"records": payload["records"][:3]}
    assert any("at least 25" in e for e in validate_corpus_schema(small).errors)


def test_validator_types_and_refs():
    s = {"$defs": {"n": {"type": "integer", "minimum": 0}}, "type": "array", "items": {"$ref": "#/$defs/n"}, "minItems": 1}
    assert validate_instance([1, 2], s) == []
    assert validate_instance([], s)
    assert validate_instance([1.5], s)
    assert validate_instance([True], s)  # booleans are not integers
    assert validate_instance([-1], s)
    with pytest.raises(ValueError):
        validate_instance(1, {"format": "date"})


# ------------------------------------------------------------------ batch verification


def test_verify_corpus_all_covers_every_record(verification, records):
    assert verification.n_records == len(records)
    assert verification.all_schema_ok
    assert verification.all_paleography_ok
    s = verification.summary()
    assert s["astronomically_audited"] >= 14
    assert s["house_systems_ranked"] >= 5
    assert s["latitude_solved"] >= 6
    assert s["numerals_checked"] >= 150
    json.dumps(verification.to_dict())  # fully serializable


def test_primary_scan_house_systems_alcabitius_regiomontanus_placidus(verification):
    # Cardano's own 1501 nativity ("diuisionem domorum antiquam") -> Alcabitius, Milan/Pavia lat ~45.26 N
    car = verification.by_id("cardano_own_1501")
    assert car.astronomical_status == "audited"
    assert abs(car.audit.median_shift_deg) < 0.5
    assert car.latitude_status == "solved" and 44.5 < car.asc_mc_latitude_deg < 46.0
    assert car.house_status == "ranked" and car.house_report.best_match.system.value == "alcabitius"

    # Cardano's Edward VI (1537) and Archbishop Hamilton (1512) -> Regiomontanus
    ed6 = verification.by_id("cardano_edward_vi_1537")
    assert ed6.house_status == "ranked" and ed6.house_report.best_match.system.value == "regiomontanus"
    assert ed6.house_report.best_match.rms_error_deg < 0.35
    ham = verification.by_id("cardano_hamilton_1512")
    assert ham.house_status == "ranked" and ham.house_report.best_match.system.value == "regiomontanus"
    assert ham.audit.rms_vs_sky_deg < 0.8

    # Placidus 1609 Mantua -> Placidus (Pol. 45), preserving the literal 1675 Sun typo (27°17′ vs 22°15′ Gem)
    pl = verification.by_id("placidus_mantua_1609")
    assert pl.house_status == "ranked" and pl.house_report.best_match.system.value == "placidus"
    assert pl.house_report.best_match.rms_error_deg < 0.25
    assert 44.5 < pl.house_report.best_match.implied_latitude_deg < 46.0
    sun_row = [row for row in pl.audit.planets if row.body == "Sun"][0]
    assert 4.5 < sun_row.diff_vs_sky_deg < 5.5


def test_latex_all_audited_and_house_ranked_charts_are_balanced(verification):
    for res in verification.results:
        if res.audit is not None:
            tex = export_latex_horoscope_table(res.audit, label=f"tab:{res.chart_id}")
            assert latex_is_balanced(tex), res.chart_id
        if res.house_report is not None:
            tex_h = export_latex_houses_table(res.house_report, label=f"tab:houses-{res.chart_id}")
            assert latex_is_balanced(tex_h), res.chart_id


def test_hadrian_latitude_and_greek_frame(verification):
    v = verification.by_id("hadrian_l76")
    assert v.astronomical_status == "audited"
    assert v.latitude_status == "solved"
    assert 35.0 < v.asc_mc_latitude_deg < 39.0  # Italica 37.4 N
    assert abs(v.audit.median_shift_deg) < 8.0


def test_parilia_sidereal_offset_and_sasanian_frames(verification):
    p = verification.by_id("parilia_rome_753bce").audit
    assert 14.0 < p.median_shift_deg < 18.0 and p.rms_after_median_shift_deg < 1.0
    for cid in ("musa_nawbakht_928", "musa_nawbakht_943"):
        a = verification.by_id(cid).audit
        assert a.best_historical_frame.startswith("Sasanian")


def test_regiomontanus_cusps_identify_regiomontanus(verification):
    v = verification.by_id("regiomontanus_prob14_1467")
    assert v.house_status == "ranked"
    assert v.house_report.best_match.system.value == "regiomontanus"
    assert v.house_report.best_match.rms_error_deg < 0.25
    assert v.astronomical_status.startswith("skipped")


def test_modern_reference_control_is_flagged(verification):
    v = verification.by_id("conjunction_1504_cancer")
    assert v.audit.rms_vs_sky_deg < 0.05
    assert any("modern_reference" in n for n in v.notes)


def test_derived_angles_are_not_used_for_circular_latitude(verification):
    for cid in ("louis_xiv_1638", "hemminga_1533", "morin_1583"):
        assert "derived" in verification.by_id(cid).latitude_status


def test_header_only_and_year_precision_records_are_skipped_not_faked(verification):
    assert verification.by_id("paradosis_1352_12_25").astronomical_status.startswith("skipped")
    assert verification.by_id("balbillus_l_minus_71").astronomical_status == "skipped: date_precision=year"


def test_attested_ascendant_residuals_reported(verification):
    v = verification.by_id("abu_mashar_749")
    assert "ASC" in v.angle_residuals_deg
    assert math.isfinite(v.angle_residuals_deg["ASC"])


# ------------------------------------------------------------------ LaTeX


def test_latex_horoscope_table_balanced_and_escaped():
    rep = audit_benchmark("seyrig_gem_215")
    tex = export_latex_horoscope_table(rep, caption="Seyrig gem 100% & #1_test", label="tab:seyrig")
    assert latex_is_balanced(tex)
    assert tex.startswith("\\begin{table}") and tex.rstrip().endswith("\\end{table}")
    assert "\\begin{tabular}{lllrlrrl}" in tex
    assert "100\\% \\& \\#1\\_test" in tex
    assert "^{\\circ}" in tex and "^{\\prime}" in tex and "\\Delta" in tex
    assert "\\label{tab:seyrig}" in tex
    body_rows = [ln for ln in tex.splitlines() if ln.endswith("\\\\") and "&" in ln]
    assert len(body_rows) == 1 + len(rep.planets)
    assert all(ln.count("&") == 7 for ln in body_rows)


def test_latex_apparatus_footnotes_for_paleographic_fixes():
    rep = corpus.verify_record(get_corpus_record("musa_nawbakht_943")).audit
    fixed = [r for r in rep.planets if r.paleographic_fixes]
    tex = export_latex_horoscope_table(rep)
    assert latex_is_balanced(tex)
    assert tex.count("$^{\\mathrm{") >= 2 * len(fixed)


def test_latex_houses_and_directions_tables():
    from sidera.directions import DirectionHit

    hrep = verify_corpus_all([get_corpus_record("regiomontanus_prob14_1467")]).results[0].house_report
    tex = export_latex_houses_table(hrep, label="tab:regio")
    assert latex_is_balanced(tex) and "Regiomontanus" in tex and "\\varphi" in tex
    hits = [
        DirectionHit("ASC", "Moon sq. (corr.)", 90.0, "regiomontanus", "converse", "zodiacal", 8.95, 8.95, "Ptolemy", note="Morin prints 8°57′"),
        DirectionHit("Sun", "Mars", 0.0, "semi_arc", "direct", "zodiacal", 46.0, None, "none"),
    ]
    tex2 = export_latex_directions_table(hits, caption="Directions_test")
    assert latex_is_balanced(tex2)
    assert "$8^{\\circ}57^{\\prime}$" in tex2 and "Directions\\_test" in tex2 and "--" in tex2


def test_latex_escape_and_balance_detector():
    assert latex_escape("a_b&c%$#{}~^\\") == "a\\_b\\&c\\%\\$\\#\\{\\}\\textasciitilde{}\\textasciicircum{}\\textbackslash{}"
    assert latex_is_balanced("\\begin{x}{a}$b$\\end{x}")
    assert not latex_is_balanced("{a")
    assert not latex_is_balanced("$a")
    assert not latex_is_balanced("\\begin{x}\\end{y}")
    assert latex_is_balanced("\\{ unbalanced escaped")


# ------------------------------------------------------------------ DISHAS / CSV / kanon

SOLAR_EQ = [(0, "0;0,0"), (30, "0;59,20"), (60, "1;44,10"), (90, "2;0,30"), (120, "1;45,0"), (150, 1.0123456789)]


def test_dishas_json_round_trip_lossless():
    text = export_dishas_table_json("Solar equation (Ilkhani preset)", "mean anomaly", SOLAR_EQ,
                                    metadata={"source": "constructed", "unit": "degree"}, entry_name="equation")
    d = json.loads(text)
    assert d["format"] == io_formats.DISHAS_FORMAT
    assert d["values"][3]["entry"] == "2;0,30"
    back = import_dishas_table_json(text)
    assert back["title"].startswith("Solar equation") and back["arg_name"] == "mean anomaly"
    assert back["entry_name"] == "equation" and back["metadata"]["unit"] == "degree"
    assert [a for a, _ in back["entries"]] == [0, 30, 60, 90, 120, 150]
    assert back["entries"][-1][1] == 1.0123456789
    assert abs(back["entries"][3][1] - (2 + 0.5 / 60)) < 1e-12
    assert import_dishas_table_json(d) == back


def test_dishas_import_rejects_inconsistent_or_foreign_payloads():
    d = json.loads(export_dishas_table_json("t", "x", [(1, 2.5)]))
    d["values"][0]["entry_decimal"] = 2.6
    with pytest.raises(ValueError):
        import_dishas_table_json(d)
    with pytest.raises(ValueError):
        import_dishas_table_json({"format": "other"})
    with pytest.raises(ValueError):
        export_dishas_table_json("t", "x", [(1, float("nan"))])
    del d["values"][0]["entry_decimal"]
    d["values"][0]["entry"] = "2;36"
    assert import_dishas_table_json(d)["entries"] == [(1.0, 2.6)]


def test_csv_round_trip():
    text = export_table_csv(SOLAR_EQ, arg_name="anomaly", entry_name="equation")
    lines = text.splitlines()
    assert lines[0] == "anomaly,anomaly_decimal,equation,equation_decimal"
    assert lines[4].startswith("90,") and ",2;0,30," not in lines[4]  # sexagesimal comma is quoted
    back = import_table_csv(text)
    assert len(back) == len(SOLAR_EQ)
    assert back[-1] == (150.0, 1.0123456789)
    assert abs(back[1][1] - (59 / 60 + 20 / 3600)) < 1e-12


def test_corpus_csv_export(records):
    text = export_corpus_csv(records)
    rows = text.splitlines()
    assert rows[0].startswith("chart_id,tradition,category")
    assert sum(1 for r in rows if r.startswith("hadrian_l76,")) == 9  # ASC, MC, 7 planets
    assert any(r.startswith("paradosis_1352_12_25,") for r in rows)


@pytest.mark.parametrize(
    "val, places, expected",
    [
        (23.855556, 3, (1, (23,), (51, 20, 0))),
        (0.0, 2, (1, (0,), (0, 0))),
        (75.5, 3, (1, (1, 15), (30, 0, 0))),
        (-2.235, 3, (-1, (2,), (14, 6, 0))),
        (59.99999999, 2, (1, (1, 0), (0, 0))),
        (0.9856472, 4, (1, (0,), (59, 8, 19, 48))),
    ],
)
def test_kanon_tuples(val, places, expected):
    t = to_kanon_sexagesimal_tuple(val, places)
    assert t == expected
    assert abs(from_kanon_sexagesimal_tuple(t) - val) <= 0.5 * 60 ** -places + 1e-12


def test_kanon_string_and_errors():
    assert kanon_string((1, (1, 15), (30, 0))) == "01,15;30,00"
    assert kanon_string((-1, (2,), (14,))) == "-02;14"
    with pytest.raises(ValueError):
        to_kanon_sexagesimal_tuple(float("inf"))
    with pytest.raises(ValueError):
        from_kanon_sexagesimal_tuple((1, (60,), ()))
    with pytest.raises(ValueError):
        from_kanon_sexagesimal_tuple((0, (1,), ()))
