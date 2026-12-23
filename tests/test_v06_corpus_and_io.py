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
    export_browser_corpus_js,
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
    export_latex_critical_table,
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


def test_corpus_has_125_records_and_validates(records):
    rep = validate_corpus_schema()
    assert rep.ok, rep.errors
    assert rep.n_records == 125
    assert len(records) == 125


def test_every_record_validates_individually():
    schema = load_schema()
    for rec in load_corpus_payload()["records"]:
        assert validate_record(rec, schema) == [], rec["id"]


def test_ids_unique_and_span_754bce_to_1661(records):
    ids = [r.id for r in records]
    assert len(ids) == len(set(ids))
    dated = [r.julian_day_ut for r in records if r.julian_day_ut is not None]
    assert min(dated) < 1446400.0          # Tarutius, Oct 754 BCE
    assert max(dated) > 2320000.0          # Richelieu 1641 revolution
    assert {"tarutius_rome_754bce", "parilia_rome_753bce", "babylon_721bce_almagest_iv6",
            "babylon_720bce_almagest_iv6_mar", "babylon_720bce_almagest_iv6_sep",
            "babylon_410bce_ab251", "babylon_263bce_mlc1870", "babylon_249bce_ncbt1231",
            "babylon_235bce_mlc2190", "babylon_229bce_chaldean_saturn",
            "hipparchus_rhodes_128bce", "valens_l75_iii",
            "hadrian_l76", "valens_l110_iii", "antigonus_l113", "valens_l114_v",
            "ptolemy_mars_opp_130", "ptolemy_hadrian_133_eclipse", "ptolemy_hadrian_134_eclipse",
            "ptolemy_hadrian_136_eclipse", "ptolemy_venus_138_dec",
            "ptolemy_antoninus_139_feb9", "ptolemy_mars_opp_139",
            "anon_handy_tables_213", "seyrig_gem_215", "theon_rome_360", "theon_eclipse_364",
            "byzantine_par_gr_2399_364", "byzantine_rhetorius_l428", "byzantine_leo_i_prince_l463",
            "abu_mashar_571", "mashaallah_630_hijra_era", "mashaallah_650_sasanian_fall",
            "bonatti_toledo_656_ingress", "mashaallah_749_abbasid", "mashaallah_809_fire_shift",
            "mashaallah_829_ingress", "al_battani_883_raqqa_lunar_eclipse",
            "al_battani_891_raqqa_eclipse", "al_battani_901_antioch_solar_eclipse",
            "musa_nawbakht_928", "ibn_ezra_winchester_1067_ingress",
            "ibn_ezra_winchester_1067_conjunction",
            "erfurt_world_ingress_1351", "paradosis_1352_12_25", "regiomontanus_1436",
            "bianchini_ferrara_1438", "bianchini_ferrara_1495_houses",
            "gaurico_1552_lodovico_sforza", "gaurico_1552_pietro_pomponazzi",
            "gaurico_1552_pico_della_mirandola", "gaurico_1552_francesco_gonzaga",
            "regiomontanus_prob14_1467", "cardano_erasmus_1467", "cardano_paul_iii_1468",
            "gaurico_1552_paul_iii", "gaurico_1552_tiberio_bacilieri",
            "giuntini_1583_lorenzo_campeggio_1474",
            "gaurico_1552_michelangelo", "gaurico_1552_leo_x", "gaurico_1552_alfonso_deste",
            "gaurico_1552_clement_vii", "gaurico_1552_martin_luther",
            "reinhold_1551_duke_albrecht_1490", "giuntini_1583_marco_antonio_campeggio_1491",
            "gaurico_1552_henry_viii_england", "gaurico_1552_rodolfo_pio_carpi",
            "gaurico_1552_federico_gonzaga", "cardano_own_1501",
            "morin_1661_cardano_rudolphine_1501", "gaurico_1552_ferdinand_i",
            "cardano_farnese_1503", "conjunction_1504_cancer",
            "giuntini_1583_ercole_gonzaga_1505", "gaurico_1552_ferrante_sanseverino",
            "cardano_hamilton_1512", "gaurico_1552_lorenzino_de_medici",
            "cardano_1578_claudius_lavallus_1515", "gaurico_1552_henry_ii_france",
            "gaurico_1552_cosimo_i_medici", "giuntini_1583_philippe_tinghi_1523",
            "rantzau_heinrich_1526", "gaurico_1552_maximilian_ii",
            "hemminga_1533", "rantzau_christine_1533", "morin_1661_cardano_revolutio_1534",
            "cardano_edward_vi_1537", "morin_1661_lesdiguieres_1543",
            "giuntini_1583_elizabeth_gate_1546", "kepler_1627_rudolph_ii_1552",
            "morin_1661_cardano_morbus_1553", "galileo_favaro_1564_galileo_galilei",
            "morin_1661_louis_tronson_1576", "magini_1607_triandula_1581",
            "morin_1583_campanus", "morin_1661_jb_morin", "morin_1661_wallenstein",
            "morin_1661_richelieu", "morin_1661_charles_condren_1588",
            "placidus_1590_jan22", "magini_1607_obs20_self_1590",
            "kepler_1627_maestlin_mars_venus_1590",
            "magini_1607_scappi_1592", "morin_1661_gustavus_adolphus", "cromwell_1599",
            "magini_1607_prince_mantua_1605", "placidus_mantua_1609",
            "morin_maria_ludovica_1611", "francobacci_rome_1625",
            "louis_xiv_1638", "morin_1661_louis_xiv_full_1638",
            "morin_1661_richelieu_revolutio_1641"} <= set(ids)


def test_chronological_order_of_dated_records(records):
    jds = [r.julian_day_ut for r in records if r.julian_day_ut is not None]
    assert jds == sorted(jds)


def test_all_traditions_and_all_categories_present(records):
    assert len(TRADITIONS) == 6
    assert "babylonian" in TRADITIONS
    assert {r.tradition for r in records} == set(TRADITIONS)
    assert {"nativity", "mundane_ingress", "foundation", "conjunction", "ephemeris_reference", "decumbiture"} == {r.category for r in records}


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
    bab = filter_corpus(tradition="babylonian")
    assert len(bab) == 8 and all(r.tradition == "babylonian" for r in bab)
    pa = filter_corpus(tradition="perso_arabic")
    assert len(pa) >= 17 and all(r.tradition == "perso_arabic" for r in pa)
    dec = filter_corpus(category="decumbiture")
    assert len(dec) == 5 and all(r.category == "decumbiture" for r in dec)
    ingress = filter_corpus(tradition="perso_arabic", category="mundane_ingress")
    assert {r.id for r in ingress} >= {
        "abu_mashar_571", "mashaallah_630_hijra_era", "mashaallah_650_sasanian_fall",
        "mashaallah_749_abbasid", "abu_mashar_749", "abu_mashar_809",
        "mashaallah_809_fire_shift", "mashaallah_829_ingress", "musa_nawbakht_943",
    }
    assert filter_corpus(category="foundation") == tuple(r for r in records if r.category == "foundation")
    with pytest.raises(ValueError):
        filter_corpus(tradition="unknown_tradition")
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
        (lambda d: d.__setitem__("tradition", "unknown_tradition"), "not in enum"),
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
    assert verification.n_records == 125
    assert verification.n_records == len(records)
    assert verification.all_schema_ok
    assert verification.all_paleography_ok
    s = verification.summary()
    assert s["schema_ok"] == 125
    assert s["paleography_ok"] == 125
    assert s["astronomically_audited"] >= 105
    assert s["ephemeris_classified"] >= 85
    assert s["house_systems_ranked"] >= 60
    assert s["latitude_solved"] >= 64
    assert s["numerals_checked"] >= 1500
    assert set(s["ephemeris_best_counts"]) == {
        "almagest", "handy_tables", "al_battani", "toledan", "alfonsine", "prutenic", "rudolphine", "swiss"
    }
    json.dumps(verification.to_dict(), allow_nan=False)  # fully finite & serializable


def test_babylonian_cuneiform_records_and_wedge_paleography(verification):
    for cid in ("babylon_410bce_ab251", "babylon_263bce_mlc1870", "babylon_249bce_ncbt1231", "babylon_235bce_mlc2190"):
        v = verification.by_id(cid)
        assert v.schema_ok and v.paleography_ok
        assert v.astronomical_status == "audited"
        assert len(v.paleography) >= 2
        assert all(set(p.glyph) <= {"𒌋", "𒁹", "0"} for p in v.paleography)
    arist = verification.by_id("babylon_235bce_mlc2190")
    assert 3.0 < arist.audit.median_shift_deg < 7.0
    anu = verification.by_id("babylon_249bce_ncbt1231")
    assert 2.0 < anu.audit.median_shift_deg < 6.0


def test_late_antique_ptolemaic_theon_and_valens_benchmarks(verification):
    v110 = verification.by_id("valens_l110_iii")
    assert v110.latitude_status == "solved" and 30.8 < v110.asc_mc_latitude_deg < 31.4  # Alexandria 31.0 N
    v114 = verification.by_id("valens_l114_v")
    assert v114.astronomical_status == "audited" and 3.5 < v114.audit.median_shift_deg < 6.0
    v213 = verification.by_id("anon_handy_tables_213")
    assert v213.astronomical_status == "audited" and v213.audit.rms_vs_almagest_deg < 0.35
    v360 = verification.by_id("theon_rome_360")
    assert v360.astronomical_status == "audited" and v360.audit.rms_vs_almagest_deg < 0.1
    v364 = verification.by_id("theon_eclipse_364")
    assert v364.astronomical_status == "audited" and v364.audit.rms_vs_sky_deg < 0.4
    byz364 = verification.by_id("byzantine_par_gr_2399_364")
    assert byz364.astronomical_status == "audited" and byz364.audit.rms_vs_almagest_deg < 0.35


def test_perso_arabic_mashaallah_and_medieval_erfurt_ingresses(verification):
    for cid in ("mashaallah_630_hijra_era", "mashaallah_749_abbasid", "mashaallah_809_fire_shift"):
        v = verification.by_id(cid)
        assert v.astronomical_status == "audited"
        assert len(v.audit.planets) >= 6
    erf = verification.by_id("erfurt_world_ingress_1351")
    assert erf.astronomical_status == "audited" and erf.audit.rms_vs_sky_deg < 2.0


def test_four_house_systems_proved_across_60_printed_charts(verification):
    ranked = {r.chart_id: r.house_report.best_match for r in verification.results if r.house_report is not None}
    assert len(ranked) == 60
    systems = {bm.system.value for bm in ranked.values()}
    assert {"alcabitius", "campanus", "regiomontanus", "placidus"} == systems

    # High-latitude Dasypodius 1578 Rantzau pair -> Regiomontanus
    hr = verification.by_id("rantzau_heinrich_1526")
    assert hr.house_report.best_match.system.value == "regiomontanus"
    assert hr.house_report.best_match.rms_error_deg < 0.20
    assert 54.5 < hr.asc_mc_latitude_deg < 55.0
    cr = verification.by_id("rantzau_christine_1533")
    assert cr.house_report.best_match.system.value == "regiomontanus"
    assert cr.house_report.best_match.rms_error_deg < 0.35

    # Morin 1661 Book XVII Campanus polemical figure -> Campanus
    mc = verification.by_id("morin_1583_campanus")
    assert mc.house_report.best_match.system.value == "campanus"
    assert mc.house_report.best_match.rms_error_deg < 0.25
    assert 45.0 < mc.asc_mc_latitude_deg < 46.2
    assert mc.audit.rms_vs_sky_deg < 0.25

    # Gaurico 1552 quartet -> Regiomontanus (down to 0.03 deg RMS on Michelangelo)
    for cid in ("gaurico_1552_michelangelo", "gaurico_1552_clement_vii", "gaurico_1552_martin_luther", "gaurico_1552_henry_ii_france"):
        g = verification.by_id(cid)
        assert g.house_report.best_match.system.value == "regiomontanus", cid
        assert g.house_report.best_match.rms_error_deg < 0.40, cid
    assert verification.by_id("gaurico_1552_michelangelo").house_report.best_match.rms_error_deg < 0.05

    # Cardano 1578 Erasmus, Pope Paul III, Pier Luigi Farnese -> Regiomontanus
    for cid in ("cardano_erasmus_1467", "cardano_paul_iii_1468", "cardano_farnese_1503"):
        c = verification.by_id(cid)
        assert c.house_report.best_match.system.value == "regiomontanus", cid
        assert c.house_report.best_match.rms_error_deg < 0.55, cid

    # Morin 1661 Rudolphine charts -> Regiomontanus + sub-degree planets
    for cid in ("morin_1661_wallenstein", "morin_1661_richelieu", "morin_maria_ludovica_1611"):
        m = verification.by_id(cid)
        assert m.house_report.best_match.system.value == "regiomontanus", cid
        assert m.house_report.best_match.rms_error_deg < 0.30, cid
    assert verification.by_id("morin_1661_richelieu").audit.rms_vs_sky_deg < 0.20
    assert verification.by_id("morin_maria_ludovica_1611").audit.rms_vs_sky_deg < 0.15

    # Placidus 1675 & Francobacci 1625 -> Placidus
    for cid in ("placidus_1590_jan22", "placidus_mantua_1609", "francobacci_rome_1625"):
        p = verification.by_id(cid)
        assert p.house_report.best_match.system.value == "placidus", cid
        assert p.house_report.best_match.rms_error_deg < 0.40, cid
    assert verification.by_id("francobacci_rome_1625").audit.rms_vs_sky_deg < 0.40
    assert 41.5 < verification.by_id("francobacci_rome_1625").asc_mc_latitude_deg < 42.3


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


# ------------------------------------------------------------------ LaTeX critical table (v1.1)


@pytest.mark.parametrize(
    "deg, expected_glyph",
    [
        (0, "0"),
        (1, "𒁹"),
        (9, "𒁹𒁹𒁹𒁹𒁹𒁹𒁹𒁹𒁹"),
        (10, "𒌋"),
        (13, "𒌋𒁹𒁹𒁹"),
        (24, "𒌋𒌋𒁹𒁹𒁹𒁹"),
    ],
)
def test_cuneiform_wedge_round_trip(deg, expected_glyph):
    g = corpus._cuneiform_encode(deg)
    assert g == expected_glyph
    assert corpus._cuneiform_decode(g) == deg


def test_cuneiform_decode_rejects_invalid_glyph():
    with pytest.raises(ValueError):
        corpus._cuneiform_decode("X")


def test_latex_critical_table_booktabs_finite_diffs_and_dagger_outliers():
    rows = [
        {"argument": 10, "manuscript": "3;58,0", "model": "3;58,0"},
        {"argument": 20, "manuscript": "7;50,0", "model": "7;50,0"},
        {"argument": 30, "manuscript": "12;30,0", "model": "11;30,0", "note": "scribal +1 deg slip"},
        {"argument": 40, "manuscript": "14;52,0", "model": "14;52,0"},
    ]
    tex = export_latex_critical_table(
        rows,
        caption="Almagest I.14 Declination Fragment (100% & #1_test)",
        label="tab:alm-decl-audit",
        model_label="Ptolemy ($\\varepsilon$ = 23;51,20)",
    )
    assert latex_is_balanced(tex)
    assert "\\toprule" in tex and "\\midrule" in tex and "\\bottomrule" in tex
    assert "\\begin{tabular}{rrrrrr}" in tex
    assert "\\label{tab:alm-decl-audit}" in tex
    assert "100\\% \\& \\#1\\_test" in tex
    assert "\\Delta^{1}" in tex and "\\Delta^{2}" in tex
    # Row 3 (arg 30) flagged with \dagger in both tabular and apparatus footnote
    assert "$^{\\dagger}$" in tex
    assert tex.count("\\dagger") >= 2
    assert "scribal +1 deg slip" in tex
    # Every tabular row has 6 columns (5 '&')
    body_rows = [ln for ln in tex.splitlines() if ln.endswith("\\\\") and "&" in ln]
    assert len(body_rows) == 1 + len(rows)
    assert all(ln.count("&") == 5 for ln in body_rows)


def test_latex_critical_table_accepts_dataclasses_fractions_and_explicit_deltas():
    from dataclasses import dataclass
    from fractions import Fraction

    @dataclass
    class AuditRow:
        arg: int
        observed: Fraction
        predicted: Fraction
        delta1: Fraction | None = None
        delta2: Fraction | None = None
        outlier: bool = False
        reason: str = ""

    rows = [
        AuditRow(1, Fraction(11, 1), Fraction(11, 1)),
        AuditRow(2, Fraction(12, 1), Fraction(12, 1), Fraction(1, 1)),
        AuditRow(3, Fraction(14, 1), Fraction(13, 1), Fraction(2, 1), Fraction(1, 1), True, "off by +1"),
    ]
    tex = export_latex_critical_table(
        rows,
        caption="System B Zigzag Audit",
        label="tab:sysb",
        model_label="System B",
        notes=["Computed from exact rational zigzag parameters."],
    )
    assert latex_is_balanced(tex)
    assert "$^{\\dagger}$" in tex
    assert "off by +1" in tex
    assert "Computed from exact rational zigzag parameters." in tex


def test_latex_critical_table_handles_missing_model_and_babylonian_zigzag_report():
    from sidera.babylonian import ZIGZAG_SPECS, fit_system_b_zigzag, system_b_zigzag_series

    spec = ZIGZAG_SPECS["lunar_b_velocity"]
    pts = [v for v, _ in system_b_zigzag_series(spec.m, 1, spec, 6)]
    pts[3] = pts[3] + 1  # inject +1 deg scribal outlier
    rep = fit_system_b_zigzag(pts)
    tex = export_latex_critical_table(
        rep.rows,
        caption="Babylonian System B Column F Audit",
        label="tab:bab-col-f",
        model_label="System B Col. F",
    )
    assert latex_is_balanced(tex)
    assert "\\toprule" in tex and "\\bottomrule" in tex
    assert "\\dagger" in tex

    # Model-free finite-difference table
    tex_nomod = export_latex_critical_table(
        [{"argument": 0, "manuscript": "0;0,0"}, {"argument": 10, "manuscript": "3;58,0"}, {"argument": 20, "manuscript": "7;50,0"}],
        caption="Raw manuscript differences",
        label="tab:raw-diffs",
    )
    assert latex_is_balanced(tex_nomod)
    assert "--" in tex_nomod


def test_latex_critical_table_rejects_row_without_manuscript():
    with pytest.raises(ValueError):
        export_latex_critical_table([{"argument": 1, "model": 2.0}])


@pytest.mark.parametrize(
    "tradition, min_count",
    [
        ("babylonian", 8),
        ("hellenistic_greek", 23),
        ("byzantine", 4),
        ("perso_arabic", 17),
        ("medieval_latin", 8),
        ("renaissance_latin", 65),
    ],
)
def test_all_six_traditions_reach_v13_counts(tradition, min_count):
    subset = filter_corpus(tradition=tradition)
    assert len(subset) >= min_count
    assert all(r.tradition == tradition for r in subset)


def test_corpus_spans_all_four_numeral_scripts(records):
    scripts = {r.numeral_script for r in records}
    assert scripts == {"cuneiform", "greek", "latin", "arabic"}


# ------------------------------------------------------------------ v1.2.0: 100-chart sylloge & ephemeris forensics


def test_babylonian_almagest_iv6_mardokempados_triad(verification):
    for cid in (
        "babylon_721bce_almagest_iv6",
        "babylon_720bce_almagest_iv6_mar",
        "babylon_720bce_almagest_iv6_sep",
    ):
        v = verification.by_id(cid)
        assert v.schema_ok and v.paleography_ok
        assert v.astronomical_status == "audited"
        assert v.audit.rms_vs_almagest_deg < 0.20, cid
        assert v.ephemeris_status.startswith("skipped"), cid


def test_greco_roman_hipparchus_valens_and_hadrian_eclipses(verification):
    hip = verification.by_id("hipparchus_rhodes_128bce")
    assert hip.astronomical_status == "audited" and hip.audit.rms_vs_sky_deg < 0.30
    val = verification.by_id("valens_l75_iii")
    assert val.astronomical_status == "audited" and len(val.audit.planets) == 7
    assert val.latitude_status == "solved"
    for cid in (
        "ptolemy_hadrian_133_eclipse",
        "ptolemy_hadrian_134_eclipse",
        "ptolemy_hadrian_136_eclipse",
        "ptolemy_antoninus_139_feb9",
    ):
        v = verification.by_id(cid)
        assert v.astronomical_status == "audited"
        assert v.audit.rms_vs_almagest_deg < 0.25, cid


def test_byzantine_handy_tables_and_earliest_alcabitius(verification):
    r428 = verification.by_id("byzantine_rhetorius_l428")
    assert r428.astronomical_status == "audited"
    assert r428.audit.rms_vs_almagest_deg < 0.15
    assert r428.audit.rms_vs_sky_deg > 2.5
    assert r428.ephemeris_best_match in ("almagest", "handy_tables")
    assert r428.ephemeris_rms_deg < 0.15
    assert r428.house_status == "ranked"
    assert r428.house_report.best_match.system.value == "alcabitius"
    assert r428.house_report.best_match.rms_error_deg < 0.35
    assert 40.0 < r428.house_report.best_match.implied_latitude_deg < 41.5

    r463 = verification.by_id("byzantine_leo_i_prince_l463")
    assert r463.ephemeris_status == "classified"
    assert r463.ephemeris_best_match == "handy_tables"
    assert r463.ephemeris_rms_deg < 0.45


def test_perso_arabic_al_battani_raqqa_and_mashaallah_v12(verification):
    bat = verification.by_id("al_battani_891_raqqa_eclipse")
    assert bat.astronomical_status == "audited"
    assert bat.audit.rms_vs_sky_deg < 0.10
    assert bat.audit.rms_vs_almagest_deg > 4.0
    for cid in ("mashaallah_650_sasanian_fall", "mashaallah_829_ingress"):
        v = verification.by_id(cid)
        assert v.astronomical_status == "audited" and len(v.audit.planets) == 7
        assert v.ephemeris_status == "classified"


def test_medieval_latin_bianchini_ferrara_and_bonatti(verification):
    b1438 = verification.by_id("bianchini_ferrara_1438")
    assert b1438.astronomical_status == "audited"
    assert b1438.audit.rms_vs_sky_deg < 0.15
    b1495 = verification.by_id("bianchini_ferrara_1495_houses")
    assert b1495.astronomical_status == "skipped: date_precision=undated"
    assert b1495.house_status == "ranked"
    assert b1495.house_report.best_match.system.value == "alcabitius"
    assert b1495.house_report.best_match.rms_error_deg < 0.02
    assert 45.0 < b1495.house_report.best_match.implied_latitude_deg < 45.5
    bon = verification.by_id("bonatti_toledo_656_ingress")
    assert bon.astronomical_status == "audited" and len(bon.audit.planets) == 7


def test_ephemeris_classifier_separates_handy_alfonsine_prutenic_rudolphine(verification):
    # Ptolemaic / Handy Tables
    assert verification.by_id("byzantine_leo_i_prince_l463").ephemeris_best_match == "handy_tables"
    assert verification.by_id("byzantine_rhetorius_l428").ephemeris_best_match in ("almagest", "handy_tables")

    # Alfonsine 1483 (Gaurico 1552 & Cardano 1578 & Dasypodius Rantzau)
    for cid in (
        "gaurico_1552_lodovico_sforza",
        "gaurico_1552_francesco_gonzaga",
        "gaurico_1552_paul_iii",
        "gaurico_1552_michelangelo",
        "gaurico_1552_leo_x",
        "gaurico_1552_martin_luther",
        "gaurico_1552_federico_gonzaga",
        "gaurico_1552_lorenzino_de_medici",
        "gaurico_1552_cosimo_i_medici",
        "rantzau_heinrich_1526",
        "rantzau_christine_1533",
        "cardano_edward_vi_1537",
    ):
        v = verification.by_id(cid)
        assert v.ephemeris_status == "classified", cid
        assert v.ephemeris_best_match == "alfonsine", cid
        assert v.ephemeris_confidence == "decisive", cid
        assert v.ephemeris_rms_deg < 0.35, cid

    # Prutenic 1551 (Reinhold Albrecht 1490, Magini 1607, Giuntini Tinghi 1523)
    for cid in (
        "reinhold_1551_duke_albrecht_1490",
        "giuntini_1583_philippe_tinghi_1523",
        "magini_1607_triandula_1581",
        "magini_1607_obs20_self_1590",
        "magini_1607_prince_mantua_1605",
    ):
        v = verification.by_id(cid)
        assert v.ephemeris_status == "classified", cid
        assert v.ephemeris_best_match == "prutenic", cid
        assert v.ephemeris_confidence == "decisive", cid
        assert v.ephemeris_rms_deg < 0.40, cid

    # Rudolphine 1627+ (Kepler 1627 Maestlin, Morin 1661, Francobacci 1625) & Swiss control
    for cid in (
        "kepler_1627_maestlin_mars_venus_1590",
        "morin_1661_jb_morin",
        "morin_1583_campanus",
        "morin_1661_richelieu",
        "morin_1661_louis_tronson_1576",
        "morin_1661_lesdiguieres_1543",
        "francobacci_rome_1625",
    ):
        v = verification.by_id(cid)
        assert v.ephemeris_status == "classified", cid
        assert v.ephemeris_best_match == "rudolphine", cid
        assert v.ephemeris_rms_deg < 0.30, cid
    for cid in (
        "morin_1661_cardano_rudolphine_1501",
        "morin_maria_ludovica_1611",
        "morin_1661_louis_xiv_full_1638",
    ):
        v = verification.by_id(cid)
        assert v.ephemeris_status == "classified", cid
        assert v.ephemeris_best_match in ("rudolphine", "swiss"), cid


def test_controlled_table_pairs_cardano_vs_morin_and_giuntini_hybrid(verification):
    # Cardano's own 1501 (Alcabitius + Alfonsine) vs Morin's 1501 recomputation (Regiomontanus + Rudolphine/Swiss)
    c1501 = verification.by_id("cardano_own_1501")
    m1501 = verification.by_id("morin_1661_cardano_rudolphine_1501")
    assert c1501.house_report.best_match.system.value == "alcabitius"
    assert c1501.ephemeris_best_match == "alfonsine"
    assert m1501.house_report.best_match.system.value == "regiomontanus"
    assert m1501.ephemeris_best_match in ("rudolphine", "swiss")

    # Morin's verbatim Cardano 1553 decumbiture & 1534 solar revolution stay Alfonsine
    m1553 = verification.by_id("morin_1661_cardano_morbus_1553")
    assert m1553.ephemeris_best_match == "alfonsine" and m1553.ephemeris_rms_deg < 0.20
    m1534 = verification.by_id("morin_1661_cardano_revolutio_1534")
    assert m1534.ephemeris_best_match == "alfonsine" and m1534.ephemeris_rms_deg < 0.35

    # Giuntini 1583 Speculum mixes Alfonsine borrowings (Campeggio, Gate) and Prutenic computations (Tinghi)
    assert verification.by_id("giuntini_1583_marco_antonio_campeggio_1491").ephemeris_best_match == "alfonsine"
    assert verification.by_id("giuntini_1583_lorenzo_campeggio_1474").ephemeris_best_match == "alfonsine"
    assert verification.by_id("giuntini_1583_elizabeth_gate_1546").ephemeris_best_match == "alfonsine"
    assert verification.by_id("giuntini_1583_philippe_tinghi_1523").ephemeris_best_match == "prutenic"


def test_decumbiture_category_and_magini_1607_prutenic_signature(verification):
    dec_ids = {r.id for r in filter_corpus(category="decumbiture")}
    assert dec_ids == {
        "morin_1661_cardano_morbus_1553",
        "magini_1607_triandula_1581",
        "magini_1607_obs20_self_1590",
        "magini_1607_scappi_1592",
        "magini_1607_prince_mantua_1605",
    }
    pm = verification.by_id("magini_1607_prince_mantua_1605")
    assert pm.ephemeris_best_match == "prutenic"
    assert pm.ephemeris_rms_deg < 0.15
    assert pm.audit.rms_vs_sky_deg > 2.5
    assert pm.house_report.best_match.system.value == "regiomontanus"
    assert pm.house_report.best_match.rms_error_deg < 0.20


def test_morin_1661_regiomontanus_vs_campanus_and_stockholm_59n(verification):
    jbm = verification.by_id("morin_1661_jb_morin")
    camp = verification.by_id("morin_1583_campanus")
    assert jbm.house_report.best_match.system.value == "regiomontanus"
    assert jbm.house_report.best_match.rms_error_deg < 0.15
    assert camp.house_report.best_match.system.value == "campanus"
    assert camp.house_report.best_match.rms_error_deg < 0.20

    ga = verification.by_id("morin_1661_gustavus_adolphus")
    assert ga.house_report.best_match.system.value == "regiomontanus"
    assert ga.house_report.best_match.rms_error_deg < 0.40
    assert 58.5 < ga.asc_mc_latitude_deg < 59.5


def test_gaurico_1552_italian_court_suite_house_and_alfonsine(verification):
    for cid in (
        "gaurico_1552_lodovico_sforza",
        "gaurico_1552_francesco_gonzaga",
        "gaurico_1552_paul_iii",
        "gaurico_1552_leo_x",
        "gaurico_1552_alfonso_deste",
        "gaurico_1552_henry_viii_england",
        "gaurico_1552_federico_gonzaga",
        "gaurico_1552_lorenzino_de_medici",
        "gaurico_1552_cosimo_i_medici",
    ):
        v = verification.by_id(cid)
        assert v.house_status == "ranked" and v.house_report.best_match.system.value == "regiomontanus", cid
        assert v.ephemeris_best_match == "alfonsine", cid


def test_ephemeris_classification_skipped_below_three_dated_planets(verification):
    for cid in ("babylon_721bce_almagest_iv6", "al_battani_891_raqqa_eclipse", "bianchini_ferrara_1438", "bianchini_ferrara_1495_houses"):
        v = verification.by_id(cid)
        assert v.ephemeris_status.startswith("skipped"), cid
        assert v.ephemeris_best_match is None
        assert v.ephemeris_rms_deg is None
        assert v.ephemeris_rankings == ()


def test_record_verification_to_dict_includes_ephemeris_fields(verification):
    d = verification.by_id("reinhold_1551_duke_albrecht_1490").to_dict()
    assert d["ephemeris_status"] == "classified"
    assert d["ephemeris_best_match"] == "prutenic"
    assert d["ephemeris_confidence"] == "decisive"
    assert 0.0 < d["ephemeris_rms_deg"] < 0.25
    assert len(d["ephemeris_rankings"]) == 8
    assert d["ephemeris_rankings"][0]["engine"] == "prutenic"
    json.dumps(d, allow_nan=False)


def test_export_browser_corpus_js_valid_classic_script_and_125_entries(records, verification):
    js = export_browser_corpus_js(records, verification)
    assert "const SIDERA_CORPUS_V1 = [" in js
    assert "import " not in js and "export " not in js
    assert "http://" not in js and "https://" not in js
    assert "NaN" not in js and "Infinity" not in js
    prefix = "const SIDERA_CORPUS_V1 = "
    start = js.index(prefix) + len(prefix)
    payload = json.loads(js[start:].rstrip().rstrip(";"))
    assert len(payload) == 125
    assert [row["id"] for row in payload] == [r.id for r in records]
    albrecht = [row for row in payload if row["id"] == "reinhold_1551_duke_albrecht_1490"][0]
    assert albrecht["verification"]["ephemeris_best_match"] == "prutenic"
    maestlin = [row for row in payload if row["id"] == "kepler_1627_maestlin_mars_venus_1590"][0]
    assert maestlin["verification"]["ephemeris_best_match"] == "rudolphine"
    assert len(maestlin["verification"]["ephemeris_rankings"]) == 8
    with pytest.raises(ValueError):
        export_browser_corpus_js(records[:1], var_name="123-bad")


def test_philological_notes_live_verification_metrics_match_verify_record(records, verification):
    import re

    checked = 0
    for rec in records:
        note = rec.philological_note
        if "Live verification:" not in note:
            continue
        v = verification.by_id(rec.id)
        checked += 1
        m_house = re.search(r"House fit:\s+([a-z_]+)\s+(\d+\.\d{3})\s+deg RMS", note)
        if m_house:
            assert v.house_report is not None, rec.id
            assert m_house.group(1) == v.house_report.best_match.system.value, rec.id
            assert abs(float(m_house.group(2)) - v.house_report.best_match.rms_error_deg) <= 0.0011, rec.id
        m_eph = re.search(r"ephemeris match:\s+([a-z_]+)\s+(\d+\.\d{3})\s+deg RMS", note)
        if m_eph:
            assert v.ephemeris_best_match == m_eph.group(1), rec.id
            assert abs(float(m_eph.group(2)) - v.ephemeris_rms_deg) <= 0.0011, rec.id
        m_lat = re.search(r"\(ASC, MC\) latitude\s+(-?\d+\.\d{2})\s+N", note)
        if m_lat:
            assert v.asc_mc_latitude_deg is not None, rec.id
            assert abs(float(m_lat.group(1)) - v.asc_mc_latitude_deg) <= 0.011, rec.id
    assert checked >= 65


def test_corpus_metadata_version_and_no_local_paths():
    payload = load_corpus_payload()
    assert payload["version"] == "1.3.0"
    raw_text = corpus.CORPUS_PATH.read_text(encoding="utf-8")
    assert "file://" not in raw_text
    assert "http://" not in raw_text
    assert "https://" not in raw_text


def test_corpus_backward_compatible_with_all_v11_benchmarks(verification):
    v11_ids = (
        "tarutius_rome_754bce", "parilia_rome_753bce", "babylon_410bce_ab251",
        "babylon_263bce_mlc1870", "babylon_249bce_ncbt1231", "babylon_235bce_mlc2190",
        "hadrian_l76", "valens_l110_iii", "antigonus_l113", "valens_l114_v",
        "theon_rome_360", "theon_eclipse_364", "byzantine_par_gr_2399_364",
        "mashaallah_630_hijra_era", "mashaallah_749_abbasid", "mashaallah_809_fire_shift",
        "musa_nawbakht_928", "musa_nawbakht_943", "erfurt_world_ingress_1351",
        "paradosis_1352_12_25", "regiomontanus_prob14_1467", "cardano_own_1501",
        "gaurico_1552_michelangelo", "gaurico_1552_clement_vii", "gaurico_1552_martin_luther",
        "gaurico_1552_henry_ii_france", "rantzau_heinrich_1526", "rantzau_christine_1533",
        "morin_1583_campanus", "morin_1661_wallenstein", "morin_1661_richelieu",
        "placidus_1590_jan22", "placidus_mantua_1609", "morin_maria_ludovica_1611",
        "francobacci_rome_1625", "louis_xiv_1638",
    )
    for cid in v11_ids:
        v = verification.by_id(cid)
        assert v.schema_ok and v.paleography_ok, cid


def test_corpus_125_csv_and_dishas_round_trip(records):
    csv_text = export_corpus_csv(records)
    ids_in_csv = {ln.split(",", 1)[0] for ln in csv_text.splitlines()[1:] if ln}
    assert len(ids_in_csv) == 125
    assert ids_in_csv == {r.id for r in records}
    # Round-trip a real corpus chart's planetary longitudes through DISHAS JSON
    albrecht = get_corpus_record("reinhold_1551_duke_albrecht_1490")
    entries = [(i + 1, albrecht.planets[b].lon_deg) for i, b in enumerate(("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"))]
    dishas_txt = export_dishas_table_json(albrecht.title, "body_index", entries, entry_name="longitude_deg", entry_places=3)
    back = import_dishas_table_json(dishas_txt)
    assert len(back["entries"]) == 7
    assert abs(back["entries"][0][1] - albrecht.planets["Sun"].lon_deg) < 1e-9


# ------------------------------------------------------------------ v1.3.0: 125-chart sylloge & 8-engine forensics


@pytest.mark.parametrize(
    "cid",
    [
        "babylon_229bce_chaldean_saturn",
        "ptolemy_mars_opp_130",
        "ptolemy_venus_138_dec",
        "ptolemy_mars_opp_139",
    ],
)
def test_v13_almagest_x_xi_planetary_benchmarks(verification, cid):
    v = verification.by_id(cid)
    assert v.schema_ok and v.paleography_ok
    assert v.astronomical_status == "audited"
    assert v.audit.rms_vs_almagest_deg < 0.05


@pytest.mark.parametrize(
    "cid",
    [
        "al_battani_883_raqqa_lunar_eclipse",
        "al_battani_901_antioch_solar_eclipse",
    ],
)
def test_v13_al_battani_raqqa_antioch_eclipses(verification, cid):
    from sidera.historical_ephem import al_battani_positions

    v = verification.by_id(cid)
    rec = get_corpus_record(cid)
    assert v.schema_ok and v.paleography_ok
    assert v.astronomical_status == "audited"
    assert v.audit.rms_vs_sky_deg < 0.20
    assert v.audit.rms_vs_almagest_deg > 4.0
    bat = al_battani_positions(rec.julian_day_ut)
    assert abs(signed_diff(rec.planets["Sun"].lon_deg, bat["Sun"].lon_deg)) < 0.02


def test_v13_ibn_ezra_1067_winchester_alcabitius_and_conjunction(verification):
    ing = verification.by_id("ibn_ezra_winchester_1067_ingress")
    assert ing.schema_ok and ing.paleography_ok
    assert ing.house_status == "ranked"
    assert ing.house_report.best_match.system.value == "alcabitius"
    assert 49.5 < ing.house_report.best_match.implied_latitude_deg < 51.5
    assert ing.house_report.best_match.rms_error_deg < 1.20

    conj = verification.by_id("ibn_ezra_winchester_1067_conjunction")
    rec_c = get_corpus_record("ibn_ezra_winchester_1067_conjunction")
    assert conj.schema_ok and conj.paleography_ok
    assert conj.ephemeris_status == "classified"
    assert rec_c.planets["Saturn"].lon_deg == rec_c.planets["Jupiter"].lon_deg == 168.85


def test_v13_kepler_1627_maestlin_occultation_rudolphine_sub10arcsec(verification):
    v = verification.by_id("kepler_1627_maestlin_mars_venus_1590")
    assert v.schema_ok and v.paleography_ok
    assert v.ephemeris_status == "classified"
    assert v.ephemeris_best_match == "rudolphine"
    assert v.ephemeris_confidence == "decisive"
    assert v.ephemeris_rms_deg < 0.003  # 5.2 arcseconds!
    assert v.audit.rms_vs_sky_deg > 40.0 * v.ephemeris_rms_deg


def test_v13_kepler_1627_rudolph_ii_worked_nativity_and_carry_slip(verification):
    from sidera.historical_ephem import rudolphine_positions

    v = verification.by_id("kepler_1627_rudolph_ii_1552")
    rec = get_corpus_record("kepler_1627_rudolph_ii_1552")
    assert v.schema_ok and v.paleography_ok
    assert len(rec.planets) == 8  # all 7 planets + AscendingNode
    rud = rudolphine_positions(rec.julian_day_ut)
    for body in ("Sun", "Moon", "Venus", "Mars", "Jupiter", "Saturn"):
        assert abs(signed_diff(rec.planets[body].lon_deg, rud[body].lon_deg)) < 0.20, body
    # Literal printed Mercury 7°02'35" Leo preserves Kepler's p. 61 30-degree carry omission
    assert 15.0 < signed_diff(rec.planets["Mercury"].lon_deg, rud["Mercury"].lon_deg) < 18.0


def test_v13_galileo_1564_favaro_nativity_prutenic_and_regiomontanus(verification):
    v = verification.by_id("galileo_favaro_1564_galileo_galilei")
    rec = get_corpus_record("galileo_favaro_1564_galileo_galilei")
    assert v.schema_ok and v.paleography_ok
    assert v.ephemeris_best_match == "prutenic"
    assert v.house_status == "ranked"
    assert v.house_report.best_match.system.value == "regiomontanus"
    assert v.house_report.best_match.rms_error_deg < 0.60
    assert abs(rec.planets["AscendingNode"].lon_deg - 274.766667) < 0.01


@pytest.mark.parametrize(
    "cid, expected_engines, max_house_rms",
    [
        ("morin_1661_lesdiguieres_1543", ("rudolphine",), 0.25),
        ("morin_1661_cardano_revolutio_1534", ("alfonsine",), 1.10),
        ("morin_1661_richelieu_revolutio_1641", ("alfonsine", "rudolphine", "swiss"), 0.50),
        ("morin_1661_louis_tronson_1576", ("rudolphine",), 0.25),
        ("morin_1661_charles_condren_1588", ("alfonsine", "rudolphine"), 0.10),
        ("morin_1661_louis_xiv_full_1638", ("rudolphine", "swiss"), 0.30),
    ],
)
def test_v13_morin_1661_suite_houses_and_tables(verification, cid, expected_engines, max_house_rms):
    v = verification.by_id(cid)
    assert v.schema_ok and v.paleography_ok
    assert v.house_status == "ranked"
    assert v.house_report.best_match.system.value == "regiomontanus"
    assert v.house_report.best_match.rms_error_deg < max_house_rms
    assert v.ephemeris_best_match in expected_engines
    if cid == "morin_1661_louis_tronson_1576":
        assert v.ephemeris_rms_deg < 0.20


@pytest.mark.parametrize(
    "cid",
    [
        "gaurico_1552_rodolfo_pio_carpi",
        "gaurico_1552_ferdinand_i",
        "gaurico_1552_maximilian_ii",
        "gaurico_1552_ferrante_sanseverino",
        "gaurico_1552_pietro_pomponazzi",
        "gaurico_1552_tiberio_bacilieri",
        "cardano_1578_claudius_lavallus_1515",
        "giuntini_1583_lorenzo_campeggio_1474",
    ],
)
def test_v13_renaissance_alfonsine_regiomontanus_suite(verification, cid):
    v = verification.by_id(cid)
    assert v.schema_ok and v.paleography_ok
    assert v.house_status == "ranked"
    assert v.house_report.best_match.system.value == "regiomontanus"
    assert v.ephemeris_best_match == "alfonsine"
    assert v.ephemeris_rms_deg < 0.80


@pytest.mark.parametrize(
    "engine",
    ["almagest", "handy_tables", "al_battani", "toledan", "alfonsine", "prutenic", "rudolphine", "swiss"],
)
def test_v13_all_eight_ephemeris_engines_represented_in_corpus(verification, engine):
    counts = verification.summary()["ephemeris_best_counts"]
    assert counts.get(engine, 0) >= 3, (engine, counts)



