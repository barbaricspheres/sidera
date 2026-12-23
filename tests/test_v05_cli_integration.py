"""CLI integration, package export, citation, and JOSS metadata tests for Sidera v0.4–v1.3.0."""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 compatibility
    import tomli as tomllib  # type: ignore[no-redef]
import pytest

import sidera
from sidera import (
    babylonian,
    bianchini,
    bruno_galileo,
    cli,
    corpus,
    courts,
    directions,
    historical_ephem,
    iatro,
    io_formats,
    mercator,
    phasis,
    ptolemy_latitudes,
    revolutions,
    sphaera,
    zij,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _strict_loads(text: str):
    """Parse JSON while strictly rejecting non-standard NaN / Infinity constants."""
    def _reject(const: str):
        raise ValueError(f"Non-standard JSON constant: {const}")

    return json.loads(text, parse_constant=_reject)


def _run_cli(argv: list[str], capsys) -> tuple[int, str, str]:
    rc = cli.main(argv)
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _run_cli_json(argv: list[str], capsys) -> tuple[int, dict]:
    rc, out, _ = _run_cli(argv, capsys)
    return rc, _strict_loads(out)


# ---------------------------------------------------------------------------
# Package __all__ completeness and collision safety
# ---------------------------------------------------------------------------


def test_package_all_has_no_duplicates_and_every_symbol_is_importable():
    names = sidera.__all__
    assert len(names) == len(set(names)), "Duplicate entries found in sidera.__all__"
    missing = [name for name in names if not hasattr(sidera, name)]
    assert not missing, f"Symbols listed in sidera.__all__ but missing on package: {missing}"


def test_directions_phasis_courts_all_symbols_exported():
    exported = set(sidera.__all__)

    for name in directions.__all__:
        assert name in exported, f"directions.{name} missing from sidera.__all__"
        assert getattr(sidera, name) is getattr(directions, name)

    for name in courts.__all__:
        assert name in exported, f"courts.{name} missing from sidera.__all__"
        assert getattr(sidera, name) is getattr(courts, name)

    for name in phasis.__all__:
        if name == "gaurico_precession_1530":
            # zij.gaurico_precession_1530 keeps its v0.3 top-level name; phasis variant is aliased
            assert "gaurico_precession_1530" in exported
            assert "phasis_gaurico_precession_1530" in exported
            assert getattr(sidera, "gaurico_precession_1530") is zij.gaurico_precession_1530
            assert getattr(sidera, "phasis_gaurico_precession_1530") is phasis.gaurico_precession_1530
        elif name in ("ecliptic_to_equatorial", "equatorial_to_ecliptic"):
            assert name in exported
            assert getattr(sidera, name) is getattr(directions, name)
        else:
            assert name in exported, f"phasis.{name} missing from sidera.__all__"
            assert getattr(sidera, name) is getattr(phasis, name)


def test_gaurico_precession_both_variants_work():
    # v0.3 zij float signature preserved
    val = sidera.gaurico_precession_1530(122.5)
    assert isinstance(val, float)
    # v0.5 phasis star-comparison dict signature exposed via alias
    rep = sidera.phasis_gaurico_precession_1530("Regulus")
    assert isinstance(rep, dict) and rep["star"] == "Regulus"


# ---------------------------------------------------------------------------
# sidera directions
# ---------------------------------------------------------------------------


def test_cli_directions_benchmark_all_and_single_json(capsys):
    rc, data = _run_cli_json(["directions", "--benchmark", "all", "--json"], capsys)
    assert rc == 0
    assert data["mode"] == "benchmark"
    assert data["total"] == len(directions.PD_BENCHMARKS)
    assert data["all_passed"] is True
    assert len(data["results"]) == data["total"]
    assert isinstance(data["open_discrepancies"], list)

    rc1, one = _run_cli_json(["directions", "--benchmark", "regio1559_pole", "--json"], capsys)
    assert rc1 == 0
    assert one["total"] == 1
    assert one["passed"] == 1
    assert abs(one["results"][0]["computed"] - 31.0) < 0.25


def test_cli_directions_benchmark_text(capsys):
    rc, out, _ = _run_cli(["directions", "--benchmark", "balbillus_L-42_oa"], capsys)
    assert rc == 0
    assert "PASS" in out
    assert "balbillus_L-42_oa" in out


@pytest.mark.parametrize("pole", ["cardinal", "semi_arc", "regiomontanus"])
@pytest.mark.parametrize("motion", ["direct", "converse_true", "converse_prenatal"])
def test_cli_directions_poles_and_motions_json(pole, motion, capsys):
    rc, data = _run_cli_json(
        [
            "directions",
            "--date", "1638-09-05",
            "--time", "11:11",
            "--lat", "48.90",
            "--lon", "2.09",
            "--pole", pole,
            "--motion", motion,
            "--key", "naibod",
            "--max-arc", "45",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert data["mode"] == "scan"
    assert data["pole"] == pole
    assert data["motion"] == motion
    assert data["key"] == "naibod"
    assert data["count"] == len(data["hits"])
    arcs = [h["arc_deg"] for h in data["hits"]]
    assert arcs == sorted(arcs)


@pytest.mark.parametrize("key_args", [
    ["--key", "ptolemy_equatorial"],
    ["--key", "placidus_solar_rate"],
    ["--key", "true_solar_ra"],
    ["--key", "custom", "--custom-key-rate", "1.0"],
])
def test_cli_directions_time_keys(key_args, capsys):
    rc, data = _run_cli_json(
        [
            "directions",
            "--date", "1638-09-05",
            "--time", "11:11",
            "--lat", "48.90",
            "--lon", "2.09",
            "--max-arc", "30",
            *key_args,
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert data["count"] > 0
    assert all(h["years"] is not None for h in data["hits"])


def test_cli_directions_rapt_and_bounds_json_and_text(capsys):
    rc, data = _run_cli_json(
        [
            "directions",
            "--date", "1599-04-25",
            "--time", "03:00",
            "--calendar", "julian",
            "--lat", "52.37",
            "--lon", "-0.18",
            "--rapt",
            "--max-arc", "60",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert data["mode"] == "rapt"
    assert data["count"] > 0
    arcs = [h["arc_deg"] for h in data["hits"]]
    assert arcs == sorted(arcs)

    rc_b, data_b = _run_cli_json(
        [
            "directions",
            "--date", "1638-09-05",
            "--time", "11:11",
            "--lat", "48.90",
            "--lon", "2.09",
            "--pole", "cardinal",
            "--bounds", "egyptian",
            "--max-arc", "40",
            "--json",
        ],
        capsys,
    )
    assert rc_b == 0
    assert data_b["mode"] == "bounds"
    assert data_b["count"] > 0

    rc_t, out_t, _ = _run_cli(
        [
            "directions",
            "--date", "1638-09-05",
            "--time", "11:11",
            "--lat", "48.90",
            "--lon", "2.09",
            "--rapt",
            "--max-arc", "30",
        ],
        capsys,
    )
    assert rc_t == 0
    assert "Rapt Parallels" in out_t


@pytest.mark.parametrize("bad_argv", [
    ["directions"],
    ["directions", "--date", "1638-09-05"],
    ["directions", "--date", "1638-09-05", "--lat", "95.0", "--lon", "2.0"],
    ["directions", "--date", "1638-99-05", "--lat", "48.9", "--lon", "2.0"],
    ["directions", "--date", "1638-09-05", "--lat", "48.9", "--lon", "2.0", "--key", "custom"],
    ["directions", "--date", "1638-09-05", "--lat", "48.9", "--lon", "2.0", "--sig", "Pluto"],
    ["directions", "--pole", "nonexistent", "--date", "1638-09-05", "--lat", "48.9", "--lon", "2.0"],
    ["directions", "--benchmark", "nonexistent_id"],
])
def test_cli_directions_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# sidera phasis
# ---------------------------------------------------------------------------


def test_cli_phasis_stars_catalogue_json_and_text(capsys):
    rc, data = _run_cli_json(["phasis", "--stars", "--json"], capsys)
    assert rc == 0
    assert data["mode"] == "stars"
    assert data["count"] == 30
    names = {s["name"] for s in data["stars"]}
    assert {"Sirius", "Regulus", "Spica", "Aldebaran", "Antares"} <= names

    rc2, one = _run_cli_json(
        ["phasis", "--stars", "--star", "Regulus", "--date", "1530-01-01", "--json"],
        capsys,
    )
    assert rc2 == 0
    assert one["count"] == 1
    assert "lon_of_date_deg" in one["stars"][0]

    rc_t, out_t, _ = _run_cli(["phasis", "--stars"], capsys)
    assert rc_t == 0
    assert "Sirius" in out_t


def test_cli_phasis_heliacal_single_date_and_year_scan(capsys):
    rc, data = _run_cli_json(
        [
            "phasis",
            "--date", "0139-07-19",
            "--calendar", "julian",
            "--lat", "29.85",
            "--lon", "31.25",
            "--star", "Sirius",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert data["mode"] == "heliacal"
    assert data["count"] == 1
    assert data["targets"][0]["target"] == "Sirius"

    rc_all, all_data = _run_cli_json(
        ["phasis", "--date", "2024-06-01", "--lat", "31.2", "--json"],
        capsys,
    )
    assert rc_all == 0
    assert all_data["count"] == 30

    rc_yr, yr_data = _run_cli_json(
        [
            "phasis",
            "--date", "0139-01-01",
            "--calendar", "julian",
            "--lat", "29.85",
            "--lon", "31.25",
            "--star", "Sirius",
            "--year-scan",
            "--json",
        ],
        capsys,
    )
    assert rc_yr == 0
    assert yr_data["mode"] == "heliacal_year"
    phases = {e["phase"] for e in yr_data["events"]}
    assert "heliacal_rising" in phases


def test_cli_phasis_parans_and_goal_year(capsys):
    rc, data = _run_cli_json(
        [
            "phasis",
            "--parans",
            "--date", "2000-01-01",
            "--lat", "40.0",
            "--lon", "0.0",
            "--orb", "0.5",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert data["mode"] == "parans"
    assert data["count"] > 0
    orbs = [p["orb_deg"] for p in data["parans"]]
    assert orbs == sorted(orbs)

    rc_g, gdata = _run_cli_json(
        ["phasis", "--goal-year", "Saturn", "--date", "2024-06-01", "--json"],
        capsys,
    )
    assert rc_g == 0
    assert gdata["mode"] == "goal_year"
    assert gdata["returns"][0]["years"] == 59
    assert abs(gdata["returns"][0]["delta_elongation_deg"]) < 8.0

    rc_all, gall = _run_cli_json(
        ["phasis", "--goal-year", "all", "--date", "-0300-03-01", "--calendar", "julian", "--json"],
        capsys,
    )
    assert rc_all == 0
    assert gall["count"] == 8

    rc_t, out_t, _ = _run_cli(["phasis", "--goal-year", "Venus", "--date", "2024-06-01"], capsys)
    assert rc_t == 0
    assert "Venus" in out_t


@pytest.mark.parametrize("bad_argv", [
    ["phasis"],
    ["phasis", "--parans", "--date", "2000-01-01"],
    ["phasis", "--date", "2024-06-01"],
    ["phasis", "--date", "2024-06-01", "--lat", "91.0"],
    ["phasis", "--stars", "--star", "NonesuchStar"],
    ["phasis", "--goal-year", "Pluto"],
    ["phasis", "--parans", "--date", "2000-01-01", "--lat", "40.0", "--orb", "-1.0"],
    ["phasis", "--date", "2024-13-40", "--lat", "40.0"],
])
def test_cli_phasis_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# sidera courts
# ---------------------------------------------------------------------------


def test_cli_courts_hours_wolf_and_seyrig_json_and_text(capsys):
    # Hieronymus Wolf letter: 1558-01-01 10:15 LMT, 48°08'N, 10°54'E -> Saturday, 4th day hour, Sun
    rc, wolf = _run_cli_json(
        [
            "courts",
            "--hours",
            "--date", "1558-01-01",
            "--time", "10:15",
            "--calendar", "julian",
            "--lat", "48.1333",
            "--lon", "10.90",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert wolf["mode"] == "hours"
    ph = wolf["planetary_hour"]
    assert ph["civil_weekday"] == "Saturday"
    assert ph["is_day"] is True
    assert ph["seasonal_hour"] == 4
    assert ph["hour_ruler"] == "Sun"

    # Seyrig Gem with --table: 215-06-23 01:46 LMT, 33°40'N, 35.5°E -> civil Friday, planetary Thursday
    rc2, sey = _run_cli_json(
        [
            "courts",
            "--hours",
            "--table",
            "--date", "0215-06-23",
            "--time", "01:46",
            "--calendar", "julian",
            "--lat", "33.6667",
            "--lon", "35.5",
            "--json",
        ],
        capsys,
    )
    assert rc2 == 0
    assert sey["planetary_hour"]["civil_weekday"] == "Friday"
    assert sey["planetary_hour"]["planetary_day_name"] == "Thursday"
    assert len(sey["table"]) == 24

    rc_t, out_t, _ = _run_cli(
        [
            "courts",
            "--hours",
            "--date", "1558-01-01",
            "--time", "10:15",
            "--calendar", "julian",
            "--lat", "48.1333",
            "--lon", "10.90",
        ],
        capsys,
    )
    assert rc_t == 0
    assert "Sun" in out_t


def test_cli_courts_decumbiture_json_and_text(capsys):
    rc, data = _run_cli_json(
        [
            "courts",
            "--decumbiture",
            "--date", "1500-03-01",
            "--time", "09:00",
            "--calendar", "julian",
            "--lat", "45.46",
            "--lon", "9.19",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert data["mode"] == "decumbiture"
    assert len(data["stations"]) == 8
    arcs = [s["arc_deg"] for s in data["stations"]]
    assert arcs == [45, 90, 135, 180, 225, 270, 315, 360]
    assert 6.0 < data["stations"][1]["days_after_onset"] < 8.5

    rc_t, out_t, _ = _run_cli(
        [
            "courts",
            "--decumbiture",
            "--date", "1500-03-01",
            "--time", "09:00",
            "--calendar", "julian",
            "--lat", "45.46",
            "--lon", "9.19",
        ],
        capsys,
    )
    assert rc_t == 0
    assert "Medical Decumbiture" in out_t


def test_cli_courts_cosmology_and_comet_parallax_strict_json(capsys):
    rc, cosmo = _run_cli_json(["courts", "--cosmology", "--json"], capsys)
    assert rc == 0
    assert cosmo["mode"] == "cosmology"
    assert set(cosmo["models"]) == {"ptolemy", "copernicus", "tycho", "bruno"}
    assert cosmo["models"]["bruno"]["universe_radius_re"] == "infinite"
    assert cosmo["mars_sun_intersection"]["orbits_intersect"] is True
    assert len(cosmo["distances"]) == 7

    rc_c, comet = _run_cli_json(["courts", "--comet-parallax", "15", "--json"], capsys)
    assert rc_c == 0
    assert comet["mode"] == "comet_parallax"
    assert comet["supralunar"] is True
    assert comet["ptolemaic_region"] == "Venus"
    assert comet["distance_re"] > 228.0

    rc_both, both = _run_cli_json(["courts", "--cosmology", "--comet-parallax", "15", "--json"], capsys)
    assert rc_both == 0
    assert both["mode"] == "cosmology"
    assert both["comet_parallax_test"]["supralunar"] is True

    rc_t, out_t, _ = _run_cli(["courts", "--cosmology", "--comet-parallax", "15"], capsys)
    assert rc_t == 0
    assert "Supralunar" in out_t


@pytest.mark.parametrize("bad_argv", [
    ["courts"],
    ["courts", "--hours", "--decumbiture", "--date", "1558-01-01", "--lat", "48.0", "--lon", "10.0"],
    ["courts", "--hours", "--date", "1558-01-01"],
    ["courts", "--decumbiture", "--date", "1500-03-01", "--lat", "45.46", "--lon", "9.19", "--orb", "0"],
    ["courts", "--comet-parallax", "0"],
    ["courts", "--comet-parallax", "-5"],
    ["courts", "--hours", "--date", "2024-06-21", "--lat", "80.0", "--lon", "0.0"],
    ["courts", "--hours", "--date", "1558-01-01", "--lat", "95.0", "--lon", "10.0"],
])
def test_cli_courts_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.3.0 package metadata, version, and full symbol exports (all 27 modules)
# ---------------------------------------------------------------------------


def test_v10_version_pyproject_package_data_and_all_exports(capsys):
    assert sidera.__version__ == "1.3.0"
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == "1.3.0"
    pkg_data = pyproject["tool"]["setuptools"]["package-data"]
    assert "data/*.json" in pkg_data["sidera"]
    assert "*.json" in pkg_data["sidera.data"]

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["--version"])
    assert excinfo.value.code == 0
    assert "1.3.0" in capsys.readouterr().out

    exported = set(sidera.__all__)
    lib_mods = sorted(
        p.stem
        for p in (REPO_ROOT / "src" / "sidera").glob("*.py")
        if p.stem not in ("__init__", "cli", "__main__")
    )
    assert len(lib_mods) == 27

    for mod in (
        corpus,
        io_formats,
        directions,
        sphaera,
        babylonian,
        mercator,
        iatro,
        bianchini,
        bruno_galileo,
        revolutions,
    ):
        for name in mod.__all__:
            assert name in exported, f"{mod.__name__}.{name} missing from sidera.__all__"
            assert getattr(sidera, name) is getattr(mod, name)

    for name in historical_ephem.__all__:
        if name == "MODELS":
            assert "HISTORICAL_EPHEM_MODELS" in exported
            assert getattr(sidera, "HISTORICAL_EPHEM_MODELS") is historical_ephem.MODELS
        else:
            assert name in exported, f"historical_ephem.{name} missing from sidera.__all__"
            assert getattr(sidera, name) is getattr(historical_ephem, name)

    for name in (
        "ALMAGEST_LATITUDE_PARAMS",
        "HT_LATITUDE_PARAMS",
        "TOOMER_XIII5_MAXIMA",
        "EpicycleGeometry",
        "LatitudeResult",
        "LunarLatitude",
        "almagest_planet_latitude",
        "almagest_moon_latitude",
        "handy_tables_planet_latitude",
        "compare_latitudes",
        "almagest_latitude_maxima",
        "handy_tables_latitude_maxima",
        "epicycle_geometry",
    ):
        assert name in exported
        assert getattr(sidera, name) is getattr(ptolemy_latitudes, name)


# ---------------------------------------------------------------------------
# v1.0-rc1 sidera ephem-compare
# ---------------------------------------------------------------------------


def test_cli_ephem_compare_1504_and_bc_json_and_text(capsys):
    rc, data = _run_cli_json(
        ["ephem-compare", "--date", "1504-05-25", "--time", "12:00", "--latitudes", "--json"],
        capsys,
    )
    assert rc == 0
    assert data["include_latitudes"] is True
    assert len(data["bodies"]) == 9
    by_body = {r["body"]: r for r in data["bodies"]}
    assert set(by_body) == {
        "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
        "AscendingNode", "DescendingNode",
    }
    # Alfonsine tracks 1504 Cancer conjunction within ~1.5 deg while Almagest lags ~5 deg
    assert abs(by_body["Jupiter"]["alfonsine_dlon_deg"]) < 2.0
    assert abs(by_body["Saturn"]["alfonsine_dlon_deg"]) < 2.0
    assert by_body["Jupiter"]["almagest_dlon_deg"] < -4.0
    assert by_body["Saturn"]["almagest_dlon_deg"] < -4.0
    assert len(data["latitudes"]) == 6
    assert "delta_beta_deg" in data["latitudes"][0]
    assert "total_deg" in data["alfonsine_precession"]
    assert "planet_and_moon_radices" in data["alfonsine_provenance"]

    rc_t, out_t, _ = _run_cli(["ephem-compare", "--date", "1504-05-25", "--latitudes"], capsys)
    assert rc_t == 0
    assert "Caput Drac." in out_t
    assert "Ecliptic Latitudes" in out_t
    assert "Alfonsine" in out_t

    # Negative astronomical BC date (Philip Arrhidaeus epoch)
    rc_bc, bc_data = _run_cli_json(
        ["ephem-compare", "--date", "-0323-11-12", "--time", "10:00", "--calendar", "julian", "--json"],
        capsys,
    )
    assert rc_bc == 0
    assert len(bc_data["bodies"]) == 9


@pytest.mark.parametrize("bad_argv", [
    ["ephem-compare"],
    ["ephem-compare", "--date", "1582-10-10", "--calendar", "historical"],
    ["ephem-compare", "--date", "2021-02-29", "--calendar", "gregorian"],
    ["ephem-compare", "--date", "1504-05-25", "--time", "25:00"],
    ["ephem-compare", "--date", "not-a-date"],
])
def test_cli_ephem_compare_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.0-rc1 sidera corpus
# ---------------------------------------------------------------------------


def test_cli_corpus_list_show_and_verify_all(capsys):
    rc_l, listed = _run_cli_json(["corpus", "--list", "--json"], capsys)
    assert rc_l == 0
    assert listed["mode"] == "list"
    assert listed["count"] >= 25
    assert listed["count"] == len(listed["records"])
    assert {r["tradition"] for r in listed["records"]} == set(corpus.TRADITIONS)

    rc_f, ren = _run_cli_json(["corpus", "--list", "--tradition", "renaissance_latin", "--json"], capsys)
    assert rc_f == 0
    assert ren["count"] >= 5
    assert all(r["tradition"] == "renaissance_latin" for r in ren["records"])

    rc_lt, out_lt, _ = _run_cli(["corpus", "--list", "--tradition", "hellenistic_greek"], capsys)
    assert rc_lt == 0
    assert "hadrian_l76" in out_lt

    rc_s, shown = _run_cli_json(["corpus", "--show", "placidus_mantua_1609", "--json"], capsys)
    assert rc_s == 0
    assert shown["mode"] == "show"
    assert shown["record"]["id"] == "placidus_mantua_1609"
    assert shown["verification"]["schema_ok"] is True
    assert shown["verification"]["house_best"]["system"] == "placidus"

    rc_st, out_st, _ = _run_cli(["corpus", "--show", "hadrian_l76"], capsys)
    assert rc_st == 0
    assert "Hadrian" in out_st
    assert "schema=OK" in out_st

    rc_v, ver = _run_cli_json(["corpus", "--verify-all", "--json"], capsys)
    assert rc_v == 0
    assert ver["mode"] == "verify_all"
    assert ver["all_ok"] is True
    assert ver["summary"]["n_records"] >= 25
    assert ver["summary"]["schema_ok"] == ver["summary"]["n_records"]
    assert ver["summary"]["paleography_ok"] == ver["summary"]["n_records"]
    assert ver["summary"]["astronomically_audited"] >= 14
    assert ver["summary"]["house_systems_ranked"] >= 5

    rc_vt, out_vt, _ = _run_cli(["corpus", "--verify-all"], capsys)
    assert rc_vt == 0
    assert "Open Corpus Verification" in out_vt
    assert "placidus_mantua_1609" in out_vt


def test_cli_corpus_exports_latex_dishas_and_csv(capsys):
    rc_lx, tex, _ = _run_cli(["corpus", "--export-latex", "hadrian_l76"], capsys)
    assert rc_lx == 0
    assert "\\begin{table}" in tex and "\\begin{tabular}" in tex and "\\end{tabular}" in tex
    assert "Hadrian" in tex
    assert io_formats.latex_is_balanced(tex)

    rc_lxj, lx_json = _run_cli_json(["corpus", "--export-latex", "placidus_mantua_1609", "--json"], capsys)
    assert rc_lxj == 0
    assert lx_json["balanced"] is True
    assert lx_json["latex"].count("\\begin{table}") == 2
    assert io_formats.latex_is_balanced(lx_json["latex"])

    # Single-chart DISHAS JSON round-trip
    rc_d1, out_d1, _ = _run_cli(["corpus", "--export-dishas", "hadrian_l76"], capsys)
    assert rc_d1 == 0
    parsed_d1 = io_formats.import_dishas_table_json(out_d1)
    assert len(parsed_d1["entries"]) == 7
    assert parsed_d1["metadata"]["chart_id"] == "hadrian_l76"

    # Full-corpus and filtered DISHAS JSON round-trips
    rc_da, out_da, _ = _run_cli(["corpus", "--export-dishas"], capsys)
    assert rc_da == 0
    parsed_da = io_formats.import_dishas_table_json(out_da)
    assert len(parsed_da["entries"]) >= 20

    rc_df, out_df, _ = _run_cli(["corpus", "--export-dishas", "--tradition", "hellenistic_greek"], capsys)
    assert rc_df == 0
    parsed_df = io_formats.import_dishas_table_json(out_df)
    assert parsed_df["metadata"]["tradition"] == "hellenistic_greek"
    assert len(parsed_df["entries"]) >= 5

    # Corpus CSV export
    rc_c, csv_out, _ = _run_cli(["corpus", "--export-csv"], capsys)
    assert rc_c == 0
    assert csv_out.startswith("chart_id,tradition,category,")
    assert "hadrian_l76" in csv_out


@pytest.mark.parametrize("bad_argv", [
    ["corpus"],
    ["corpus", "--list", "--verify-all"],
    ["corpus", "--show", "no_such_chart_id"],
    ["corpus", "--export-latex", "no_such_chart_id"],
    ["corpus", "--export-latex", "wolf_letter_1558"],
    ["corpus", "--export-dishas", "wolf_letter_1558"],
    ["corpus", "--list", "--tradition", "nonexistent_tradition"],
])
def test_cli_corpus_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.0-rc1 --latex outputs & directions --twilight
# ---------------------------------------------------------------------------


def test_cli_latex_flags_on_verify_chart_houses_and_directions(capsys):
    invocations = [
        ["verify-chart", "--preset", "hadrian_l76", "--latex"],
        ["houses", "--identify", "--benchmark", "regiomontanus_prob14_1559", "--latex"],
        ["houses", "--ramc", "82.175", "--lat", "45.0", "--system", "regiomontanus", "--latex"],
        ["directions", "--date", "1638-09-05", "--time", "11:11", "--lat", "48.90", "--lon", "2.09", "--max-arc", "20", "--latex"],
        ["directions", "--date", "1599-04-25", "--time", "03:00", "--calendar", "julian", "--lat", "52.0", "--lon", "-0.18", "--rapt", "--max-arc", "60", "--latex"],
        ["directions", "--date", "1638-09-05", "--time", "11:11", "--lat", "48.90", "--lon", "2.09", "--bounds", "egyptian", "--max-arc", "30", "--latex"],
        ["directions", "--benchmark", "regio1559_pole", "--latex"],
        ["directions", "--date", "1599-04-25", "--time", "03:00", "--calendar", "julian", "--lat", "52.0", "--lon", "-0.18", "--twilight", "--sig", "Sun", "--max-arc", "60", "--latex"],
    ]
    for argv in invocations:
        rc, tex, _ = _run_cli(argv, capsys)
        assert rc == 0, argv
        assert "\\begin{table}" in tex and "\\begin{tabular}" in tex and "\\end{tabular}" in tex, argv
        assert io_formats.latex_is_balanced(tex), f"Unbalanced LaTeX for {argv}"


def test_cli_directions_twilight_json_text_and_errors(capsys):
    rc, data = _run_cli_json(
        [
            "directions",
            "--date", "1599-04-25",
            "--time", "03:00",
            "--calendar", "julian",
            "--lat", "52.0",
            "--lon", "-0.18",
            "--twilight",
            "--sig", "Sun",
            "--max-arc", "60",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert data["mode"] == "twilight"
    assert data["twilight_depression_deg"] == 18.0
    assert data["count"] > 0
    assert data["significator_geometry"][0]["body"] == "Sun"
    arcs = [h["arc_deg"] for h in data["hits"]]
    assert arcs == sorted(arcs)

    rc_t, out_t, _ = _run_cli(
        [
            "directions",
            "--date", "1599-04-25",
            "--time", "03:00",
            "--calendar", "julian",
            "--lat", "52.0",
            "--lon", "-0.18",
            "--twilight",
            "--sig", "Sun",
            "--max-arc", "60",
        ],
        capsys,
    )
    assert rc_t == 0
    assert "Crepusculine" in out_t

    bad_cases = [
        ["verify-chart", "--preset", "hadrian_l76", "--json", "--latex"],
        ["houses", "--ramc", "82.175", "--lat", "45.0", "--json", "--latex"],
        ["directions", "--benchmark", "regio1559_pole", "--json", "--latex"],
        ["directions", "--date", "1599-04-25", "--lat", "52.0", "--lon", "-0.18", "--twilight", "--rapt"],
        ["directions", "--date", "1599-04-25", "--lat", "52.0", "--lon", "-0.18", "--twilight", "--twilight-depression", "0"],
        ["directions", "--date", "1599-04-25", "--lat", "52.0", "--lon", "-0.18", "--twilight", "--ray-mode", "in_mundo"],
        # Daytime Sun explicitly requested under crepusculine auto mode -> clean error
        ["directions", "--date", "1638-09-05", "--time", "11:11", "--lat", "48.90", "--lon", "2.09", "--twilight", "--sig", "Sun"],
    ]
    for argv in bad_cases:
        with pytest.raises(SystemExit) as excinfo:
            cli.main(argv)
        assert "sidera: error:" in str(excinfo.value), argv


def test_cli_v10_subcommands_subprocess_zero_tracebacks():
    env = {"PYTHONPATH": str(REPO_ROOT / "src")}
    for argv in (
        ["ephem-compare", "--date", "1582-10-10"],
        ["corpus", "--show", "does_not_exist"],
        ["directions", "--date", "1638-09-05", "--time", "11:11", "--lat", "48.90", "--lon", "2.09", "--twilight", "--sig", "Sun"],
        ["sphaera", "--lat", "95.0"],
        ["babylonian", "--steps", "0"],
        ["table-audit", "--file", "/nonexistent/table.csv"],
    ):
        proc = subprocess.run(
            [sys.executable, "-m", "sidera.cli", *argv],
            capture_output=True,
            text=True,
            env=env,
        )
        assert proc.returncode != 0
        assert "Traceback" not in proc.stderr
        assert "sidera: error:" in proc.stderr


# ---------------------------------------------------------------------------
# v1.1.0 ephem-compare (--radix-mode & --alfonsine-eras)
# ---------------------------------------------------------------------------


def test_cli_ephem_compare_v11_radix_modes_and_alfonsine_eras(capsys):
    rc_e, era_only = _run_cli_json(["ephem-compare", "--alfonsine-eras", "--json"], capsys)
    assert rc_e == 0
    assert era_only["mode"] == "alfonsine_eras"
    assert era_only["alfonsine_era_consistency"]["all_passed"] is True
    assert era_only["alfonsine_era_consistency"]["tables_checked"] == 17
    assert era_only["alfonsine_era_consistency"]["era_pairs_checked"] == 51
    assert era_only["alfonsine_1483_epochs"]["alfonso"]["days_from_incarnation"] == 457079

    rc_t, out_t, _ = _run_cli(["ephem-compare", "--date", "1504-05-25", "--alfonsine-eras"], capsys)
    assert rc_t == 0
    assert "ALL PASSED" in out_t
    assert "parisian_1483" in out_t
    assert "Radix" in out_t or "Toledo Noon JDN" in out_t

    rc_p, p1483 = _run_cli_json(
        ["ephem-compare", "--date", "1504-05-25", "--radix-mode", "parisian_1483", "--json"],
        capsys,
    )
    rc_r, r1252 = _run_cli_json(
        ["ephem-compare", "--date", "1504-05-25", "--radix-mode", "reconstructed_1252", "--json"],
        capsys,
    )
    assert rc_p == 0 and rc_r == 0
    assert p1483["alfonsine_radix_mode"] == "parisian_1483"
    assert r1252["alfonsine_radix_mode"] == "reconstructed_1252"
    p_by = {b["body"]: b for b in p1483["bodies"]}
    assert abs(p_by["Jupiter"]["alfonsine_dlon_deg"]) < 1.5
    assert abs(p_by["Saturn"]["alfonsine_dlon_deg"]) < 1.5


# ---------------------------------------------------------------------------
# v1.1.0 sidera sphaera
# ---------------------------------------------------------------------------


def test_cli_sphaera_default_climes_and_parallels(capsys):
    rc_def, out_def, _ = _run_cli(["sphaera"], capsys)
    assert rc_def == 0
    assert "Dia Rhodou" in out_def
    assert "Sacrobosco" in out_def

    rc_j, data = _run_cli_json(["sphaera", "--climes", "--parallels", "--json"], capsys)
    assert rc_j == 0
    assert len(data["climes"]) == 7
    assert len(data["parallels"]) == 39

    rc_lx, tex, _ = _run_cli(["sphaera", "--climes", "--latex"], capsys)
    assert rc_lx == 0
    assert "\\begin{table}" in tex and io_formats.latex_is_balanced(tex)


def test_cli_sphaera_lat_daylight_gnomon_and_meteoroscope(capsys):
    rc, data = _run_cli_json(
        ["sphaera", "--lat", "36.0", "--daylight", "14.5", "--gnomon", "30", "--meteoroscope", "120", "--json"],
        capsys,
    )
    assert rc == 0
    assert data["latitude_report"]["clime_classification"]["clime_number"] == 4
    assert abs(data["daylight_report"]["latitude_deg"] - 36.013) < 0.05
    assert abs(data["gnomon"]["product_check"] - 144.0) < 1e-6
    assert data["meteoroscope"]["inverse_lon_error_deg"] < 1e-9

    rc_t, out_t, _ = _run_cli(["sphaera", "--lat", "36.0", "--gnomon", "45.0"], capsys)
    assert rc_t == 0
    assert "Umbra recta" in out_t


def test_cli_sphaera_cities_offset_and_stretch_json_text_latex(capsys):
    rc, data = _run_cli_json(
        ["sphaera", "--cities", "--city-offset", "Alexandria", "Toledo", "--stretch", "--json"],
        capsys,
    )
    assert rc == 0
    assert len(data["cities"]) == 40
    assert data["city_offset"]["historical"]["city_a"] == "Alexandria"
    assert data["city_offset"]["historical"]["city_b"] == "Toledo"
    st = data["longitude_stretch"]
    assert 1.35 <= st["slope"] <= 1.45
    assert st["r_squared"] > 0.98

    rc_lx, tex, _ = _run_cli(["sphaera", "--stretch", "--latex"], capsys)
    assert rc_lx == 0
    assert "\\begin{table}" in tex and io_formats.latex_is_balanced(tex)

    rc_t, out_t, _ = _run_cli(["sphaera", "--stretch", "--city-offset", "Alexandria", "Babylon"], capsys)
    assert rc_t == 0
    assert "OLS slope" in out_t and "Meridian Noon Offset" in out_t


@pytest.mark.parametrize("bad_argv", [
    ["sphaera", "--json", "--latex"],
    ["sphaera", "--lat", "95.0"],
    ["sphaera", "--daylight", "25.0"],
    ["sphaera", "--gnomon", "0"],
    ["sphaera", "--gnomon", "95"],
    ["sphaera", "--obliquity", "0"],
    ["sphaera", "--city-offset", "Alexandria", "NoSuchCity"],
])
def test_cli_sphaera_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.1.0 sidera babylonian
# ---------------------------------------------------------------------------


def test_cli_babylonian_default_and_rising_times_schemes(capsys):
    rc_def, out_def, _ = _run_cli(["babylonian"], capsys)
    assert rc_def == 0
    assert "360 UŠ" in out_def

    rc_all, data = _run_cli_json(["babylonian", "--rising-times", "all", "--json"], capsys)
    assert rc_all == 0
    assert len(data["rising_times"]) == 5

    rc_asc, asc_d = _run_cli_json(
        [
            "babylonian",
            "--rising-times", "alexandria_system_a",
            "--sun-lon", "15° Aries",
            "--hours-since-sunrise", "4.0",
            "--json",
        ],
        capsys,
    )
    assert rc_asc == 0
    assert "ascendant" in asc_d["rising_times"][0]

    rc_lx, tex, _ = _run_cli(["babylonian", "--rising-times", "babylon_system_b", "--latex"], capsys)
    assert rc_lx == 0
    assert "\\begin{table}" in tex and io_formats.latex_is_balanced(tex)


def test_cli_babylonian_dodekatemoria_system_a_zigzag_regular_stars(capsys):
    rc, data = _run_cli_json(
        [
            "babylonian",
            "--dodekatemoria", "12° Taurus",
            "--target", "6° Libra",
            "--system-a-sun",
            "--zigzag", "lunar_b_velocity",
            "--steps", "12",
            "--regular", "729",
            "--normal-stars",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert data["dodekatemoria"]["identification"]["verdict"] == "x13"
    assert data["system_a"]["period_fraction"] == "2783/225"
    assert len(data["system_a"]["series"]) == 13
    assert data["zigzag"]["spec"]["period_fraction"] == "251/18"
    assert len(data["zigzag"]["series"]) == 13
    assert data["regular"]["is_regular"] is True
    assert len(data["normal_stars"]) == 31

    rc_c, cust = _run_cli_json(
        [
            "babylonian",
            "--zigzag", "custom",
            "--z-min", "11;05,05",
            "--z-max", "15;16,05",
            "--z-step", "0;36",
            "--steps", "10",
            "--json",
        ],
        capsys,
    )
    assert rc_c == 0
    assert cust["zigzag"]["spec"]["period_fraction"] == "251/18"

    rc_t, out_t, _ = _run_cli(
        ["babylonian", "--dodekatemoria", "42.0", "--system-a", "jupiter_2zone", "--regular", "7"],
        capsys,
    )
    assert rc_t == 0
    assert "391/36" in out_t and "IRREGULAR" in out_t


@pytest.mark.parametrize("bad_argv", [
    ["babylonian", "--json", "--latex"],
    ["babylonian", "--steps", "0"],
    ["babylonian", "--steps", "999"],
    ["babylonian", "--regular", "0"],
    ["babylonian", "--zigzag", "custom"],
    ["babylonian", "--zigzag", "nonexistent_spec"],
    ["babylonian", "--rising-times", "nonexistent_scheme"],
])
def test_cli_babylonian_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.1.0 sidera table-audit
# ---------------------------------------------------------------------------


def test_cli_table_audit_presets_json_text_and_latex(capsys):
    rc_lx, tex, _ = _run_cli(["table-audit", "--latex"], capsys)
    assert rc_lx == 0
    assert "\\begin{table}" in tex and "\\toprule" in tex and "\\dagger" in tex
    assert io_formats.latex_is_balanced(tex)

    rc_d, decl = _run_cli_json(["table-audit", "--preset", "almagest_declination", "--json"], capsys)
    assert rc_d == 0
    assert decl["summary"]["mode"] == "declination"
    assert decl["summary"]["outlier_count"] == 2
    assert decl["summary"]["outlier_args"] == [30.0, 66.0]

    rc_z, zz = _run_cli_json(["table-audit", "--preset", "babylonian_zigzag", "--json"], capsys)
    assert rc_z == 0
    assert zz["summary"]["mode"] == "zigzag"
    assert zz["summary"]["period_fraction"] == "251/18"
    assert zz["summary"]["outlier_count"] == 1
    assert zz["summary"]["outlier_args"] == [5.0]

    rc_zt, out_zt, _ = _run_cli(["table-audit", "--preset", "babylonian_zigzag"], capsys)
    assert rc_zt == 0
    assert "OUTLIER" in out_zt and "251/18" in out_zt


def test_cli_table_audit_inline_csv_and_dishas_json_files(tmp_path, capsys):
    # Inline --row audit
    rc_in, in_d = _run_cli_json(
        [
            "table-audit",
            "--mode", "declination",
            "--row", "6=2;25", "12=4;49", "18=7;11", "24=9;28", "30=12;10", "36=13;45", "60=20;30", "90=23;51",
            "--json",
        ],
        capsys,
    )
    assert rc_in == 0
    assert 30.0 in in_d["summary"]["outlier_args"]

    # External CSV file
    csv_file = tmp_path / "decl.csv"
    csv_file.write_text("arg,val\n6,2;25\n12,4;49\n18,7;11\n30,12;10\n60,20;30\n90,23;51\n", encoding="utf-8")
    rc_csv, csv_d = _run_cli_json(["table-audit", "--file", str(csv_file), "--json"], capsys)
    assert rc_csv == 0
    assert csv_d["summary"]["n_rows"] == 6
    assert 30.0 in csv_d["summary"]["outlier_args"]

    # External DISHAS JSON file
    dishas_text = io_formats.export_dishas_table_json(
        title="Test Zigzag",
        arg_name="row",
        entries=[
            (1, 11 + 5 / 60 + 5 / 3600),
            (2, 11 + 41 / 60 + 5 / 3600),
            (3, 12 + 17 / 60 + 5 / 3600),
            (4, 12 + 53 / 60 + 5 / 3600),
            (5, 13 + 59 / 60 + 5 / 3600),
            (6, 14 + 5 / 60 + 5 / 3600),
            (7, 14 + 41 / 60 + 5 / 3600),
            (8, 15 + 15 / 60 + 5 / 3600),
            (9, 14 + 39 / 60 + 5 / 3600),
            (10, 14 + 3 / 60 + 5 / 3600),
        ],
    )
    jfile = tmp_path / "dishas.json"
    jfile.write_text(dishas_text, encoding="utf-8")
    rc_js, js_d = _run_cli_json(["table-audit", "--file", str(jfile), "--mode", "zigzag", "--json"], capsys)
    assert rc_js == 0
    assert js_d["summary"]["outlier_count"] == 1
    assert 5.0 in js_d["summary"]["outlier_args"]

    # Pure finite-difference mode (smooth linear table with 1 scribal spike at row 6)
    rc_df, df_d = _run_cli_json(
        ["table-audit", "--mode", "differences", "--entries", "1.0|2.0|3.0|4.0|5.0|7.0|7.0|8.0|9.0", "--json"],
        capsys,
    )
    assert rc_df == 0
    assert df_d["summary"]["outlier_count"] >= 1


@pytest.mark.parametrize("bad_argv", [
    ["table-audit", "--json", "--latex"],
    ["table-audit", "--file", "/no/such/file.csv"],
    ["table-audit", "--row", "1=2", "2=3"],
    ["table-audit", "--preset", "almagest_declination", "--row", "1=2", "2=3", "3=4"],
    ["table-audit", "--outlier-arcmin", "0"],
])
def test_cli_table_audit_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.1.0 & v1.2.0 corpus & standalone benchmark scripts
# ---------------------------------------------------------------------------


def test_cli_corpus_v11_60_charts_and_six_traditions(capsys):
    rc, ver = _run_cli_json(["corpus", "--verify-all", "--json"], capsys)
    assert rc == 0
    assert ver["all_ok"] is True
    assert ver["summary"]["n_records"] >= 60
    assert ver["summary"]["schema_ok"] == ver["summary"]["n_records"]
    assert ver["summary"]["paleography_ok"] == ver["summary"]["n_records"]

    rc_bab, bab_list = _run_cli_json(["corpus", "--list", "--tradition", "babylonian", "--json"], capsys)
    assert rc_bab == 0
    assert bab_list["count"] >= 3


def test_v11_standalone_benchmark_script_exits_zero():
    script = REPO_ROOT / "examples" / "verify_sphaera_babylonian_alfonsine.py"
    assert script.is_file()
    proc = subprocess.run(
        [sys.executable, str(script)],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(REPO_ROOT / "src")},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "ALL CHECKS PASSED" in proc.stdout


# ---------------------------------------------------------------------------
# v1.2.0 sidera mercator
# ---------------------------------------------------------------------------


def test_cli_mercator_default_and_eclipses_json_text_latex(capsys):
    rc_def, out_def, _ = _run_cli(["mercator"], capsys)
    assert rc_def == 0
    assert "mardokempados_721bc" in out_def
    assert "theon_ad364" in out_def

    rc_j, data = _run_cli_json(["mercator", "--eclipses", "--json"], capsys)
    assert rc_j == 0
    assert len(data["chronologia_eclipses"]) == 10
    assert all(e["within_eclipse_limit"] is True for e in data["chronologia_eclipses"])

    rc_lx, tex, _ = _run_cli(["mercator", "--eclipses", "--latex"], capsys)
    assert rc_lx == 0
    assert "\\begin{table}" in tex and io_formats.latex_is_balanced(tex)


def test_cli_mercator_astrolabe_loxodrome_wright_and_single_eclipse(capsys):
    rc, data = _run_cli_json(
        [
            "mercator",
            "--astrolabe", "50.88",
            "--loxodrome", "51.43", "6.76", "40.71", "-74.01",
            "--wright", "60",
            "--eclipse", "mardokempados_721bc",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert data["astrolabe"]["geometric_mean_residual"] < 1e-11
    assert len(data["astrolabe"]["unequal_hours"]) == 11
    assert data["loxodrome"]["distance_km"] > data["orthodrome"]["distance_km"]
    assert abs(data["wright_meridional_parts"]["error_arcmin"]) < 0.6
    assert data["eclipse"]["benchmark_key"] == "mardokempados_721bc"
    assert data["eclipse"]["global_eclipse_occurred"] is True

    # Numeric JD eclipse audit (Mardokempados -720-03-19)
    rc_jd, jd_d = _run_cli_json(
        ["mercator", "--eclipse", "1458156.3", "--kind", "lunar", "--observer-lat", "32.54", "--observer-lon", "44.42", "--json"],
        capsys,
    )
    assert rc_jd == 0
    assert jd_d["eclipse"]["kind"] == "lunar"
    assert jd_d["eclipse"]["within_eclipse_limit"] is True

    # Plain-text and balanced LaTeX output across all modes
    rc_t, out_t, _ = _run_cli(
        ["mercator", "--astrolabe", "48.0", "--loxodrome", "51.43", "6.76", "40.71", "-74.01", "--wright", "60", "--eclipse", "theon_ad364"],
        capsys,
    )
    assert rc_t == 0
    assert "Planispheric Astrolabe" in out_t and "Loxodrome" in out_t and "Edward Wright" in out_t and "theon_ad364" in out_t

    rc_lx, tex, _ = _run_cli(
        ["mercator", "--astrolabe", "48.0", "--loxodrome", "51.43", "6.76", "40.71", "-74.01", "--wright", "60", "--eclipse", "thales_585bc", "--latex"],
        capsys,
    )
    assert rc_lx == 0
    assert tex.count("\\begin{table}") == 4
    assert io_formats.latex_is_balanced(tex)


@pytest.mark.parametrize("bad_argv", [
    ["mercator", "--json", "--latex"],
    ["mercator", "--astrolabe", "90.0"],
    ["mercator", "--equator-radius", "0", "--astrolabe", "45"],
    ["mercator", "--wright", "0"],
    ["mercator", "--wright", "90.0"],
    ["mercator", "--eclipse", "no_such_eclipse_key"],
])
def test_cli_mercator_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.2.0 sidera iatro
# ---------------------------------------------------------------------------


def test_cli_iatro_default_perigee_apogee_and_benchmarks(capsys):
    rc_def, out_def, _ = _run_cli(["iatro"], capsys)
    assert rc_def == 0
    assert "Perigee" in out_def and "Apogee" in out_def and "magini_1607_book1_1606_jan_01" in out_def

    rc_j, data = _run_cli_json(["iatro", "--perigee-apogee", "--benchmarks", "--json"], capsys)
    assert rc_j == 0
    assert data["perigee_apogee_comparison"]["day7_spread_hours"] > 24.0
    assert len(data["magini_benchmarks"]) == 4

    rc_lx, tex, _ = _run_cli(["iatro", "--perigee-apogee", "--benchmarks", "--latex"], capsys)
    assert rc_lx == 0
    assert tex.count("\\begin{table}") == 2
    assert io_formats.latex_is_balanced(tex)


def test_cli_iatro_dies_critici_alkindi_mizan_melothesia_phlebotomy(capsys):
    rc, data = _run_cli_json(
        [
            "iatro",
            "--dies-critici", "1606-01-01",
            "--time", "12:00",
            "--tz", "1.0",
            "--alkindi", "8", "1",
            "--mizan", "ذهب",
            "--melothesia", "15.0",
            "--phlebotomy", "kidneys",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert len(data["dies_critici"]["stations"]) == 16
    assert data["alkindi"]["degree"] == 3
    assert abs(data["alkindi"]["signed_log2_degree"] - 3.0) < 1e-12
    assert data["mizan"]["base_total"] == 17.0
    assert data["mizan"]["hot_cold_axis_total"] == 17.0
    assert data["mizan"]["dry_moist_axis_total"] == 17.0
    assert data["melothesia"]["sign"] == "Aries"
    assert data["phlebotomy"]["moon_sign"] == "Libra"
    assert data["phlebotomy"]["moon_sign_contraindicated"] is True

    # Plain text + sign-name melothesia + BC date handling
    rc_t, out_t, _ = _run_cli(
        ["iatro", "--dies-critici", "-0300-03-01", "--calendar", "julian", "--alkindi", "4", "1", "--mizan", "فضة", "--melothesia", "Scorpio"],
        capsys,
    )
    assert rc_t == 0
    assert "Dies Critici" in out_t and "al-Kindi" in out_t and "Mizan" in out_t and "Scorpio" in out_t

    rc_lx, tex, _ = _run_cli(
        ["iatro", "--dies-critici", "1606-01-01", "--alkindi", "4", "1", "--mizan", "ذهب", "--melothesia", "15.0", "--phlebotomy", "head", "--latex"],
        capsys,
    )
    assert rc_lx == 0
    assert tex.count("\\begin{table}") == 5
    assert io_formats.latex_is_balanced(tex)


@pytest.mark.parametrize("bad_argv", [
    ["iatro", "--json", "--latex"],
    ["iatro", "--dies-critici", "1582-10-10"],
    ["iatro", "--alkindi", "0", "4"],
    ["iatro", "--alkindi", "4", "-1"],
    ["iatro", "--phlebotomy", "head"],
    ["iatro", "--melothesia", "NotASign"],
])
def test_cli_iatro_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.2.0 sidera ephem-compare (6 engines + --classify)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("chart_id,expected_engines", [
    ("ptolemy_antoninus_139", ("almagest",)),
    ("gaurico_1552_michelangelo", ("alfonsine",)),
    ("reinhold_1551_duke_albrecht_1490", ("prutenic",)),
    ("morin_1661_richelieu", ("rudolphine",)),
    ("morin_maria_ludovica_1611", ("swiss", "rudolphine")),
])
def test_cli_ephem_compare_v12_six_engines_and_classify_chart_id(chart_id, expected_engines, capsys):
    rc, data = _run_cli_json(["ephem-compare", "--classify", "--chart-id", chart_id, "--json"], capsys)
    assert rc == 0
    assert data["mode"] == "classify"
    assert data["chart_id"] == chart_id
    assert len(data["engines"]) == 8
    assert data["classification"]["best_engine"] in expected_engines
    if chart_id in ("ptolemy_antoninus_139", "gaurico_1552_michelangelo", "reinhold_1551_duke_albrecht_1490"):
        assert data["classification"]["confidence"] == "decisive"
    assert len(data["classification"]["rankings"]) == 8
    first_b = data["bodies"][0]
    assert "al_battani_lon_str" in first_b and "toledan_lon_str" in first_b
    assert "prutenic_lon_str" in first_b and "rudolphine_lon_str" in first_b


def test_cli_ephem_compare_v12_classify_inline_json_file_and_latex(tmp_path, capsys):
    # Default --classify with no extra args
    rc_auto, out_auto, _ = _run_cli(["ephem-compare", "--classify"], capsys)
    assert rc_auto == 0
    assert "prutenic" in out_auto and "al-Battani" in out_auto

    # Inline JSON observed longitudes for Duke Albrecht 1490-05-17 10:56 Koenigsberg (~09:34 UT)
    obs_payload = {
        "Sun": 64.8592,
        "Moon": 42.3411,
        "Saturn": 297.3881,
        "Jupiter": 48.2811,
        "Mars": 37.5825,
        "Venus": 59.7825,
        "Mercury": 40.4981,
    }
    rc_in, in_d = _run_cli_json(
        [
            "ephem-compare",
            "--date", "1490-05-17",
            "--time", "09:34",
            "--calendar", "julian",
            "--classify", json.dumps(obs_payload),
            "--json",
        ],
        capsys,
    )
    assert rc_in == 0
    assert in_d["classification"]["best_engine"] == "prutenic"

    # External JSON file with jd_ut + longitudes
    rec = corpus.get_corpus_record("gaurico_1552_michelangelo")
    jfile = tmp_path / "obs.json"
    jfile.write_text(
        json.dumps({"jd_ut": rec.julian_day_ut, "longitudes": rec.planet_longitudes(attested_only=True)}),
        encoding="utf-8",
    )
    rc_f, f_d = _run_cli_json(["ephem-compare", "--classify", str(jfile), "--json"], capsys)
    assert rc_f == 0
    assert f_d["classification"]["best_engine"] == "alfonsine"

    # Balanced LaTeX on both compare and classify
    rc_lx1, tex1, _ = _run_cli(["ephem-compare", "--date", "1490-05-17", "--latex"], capsys)
    rc_lx2, tex2, _ = _run_cli(["ephem-compare", "--classify", "--chart-id", "reinhold_1551_duke_albrecht_1490", "--latex"], capsys)
    assert rc_lx1 == 0 and rc_lx2 == 0
    assert "\\begin{table}" in tex1 and io_formats.latex_is_balanced(tex1)
    assert "\\begin{table}" in tex2 and io_formats.latex_is_balanced(tex2)


@pytest.mark.parametrize("bad_argv", [
    ["ephem-compare", "--date", "1490-05-17", "--json", "--latex"],
    ["ephem-compare", "--chart-id", "no_such_chart_id"],
    ["ephem-compare", "--date", "1490-05-17", "--classify"],
    ["ephem-compare", "--date", "1490-05-17", "--classify", "{bad json"],
])
def test_cli_ephem_compare_v12_classify_invalid_inputs(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.2.0 100-Chart Sylloge (--ephem-summary) & 6/6 Standalone Benchmarks
# ---------------------------------------------------------------------------


def test_cli_corpus_v12_100_charts_and_ephem_summary_json_text_latex(capsys):
    rc_v, ver = _run_cli_json(["corpus", "--verify-all", "--json"], capsys)
    assert rc_v == 0
    assert ver["all_ok"] is True
    assert ver["summary"]["n_records"] >= 100
    assert ver["summary"]["schema_ok"] == ver["summary"]["n_records"]
    assert ver["summary"]["paleography_ok"] == ver["summary"]["n_records"]
    assert ver["summary"]["ephemeris_classified"] >= 60
    assert ver["summary"]["house_systems_ranked"] >= 40

    rc_s, summ = _run_cli_json(["corpus", "--ephem-summary", "--json"], capsys)
    assert rc_s == 0
    assert summ["mode"] == "ephem_summary"
    assert summ["summary"]["n_records"] >= 100
    assert len(summ["ephemeris_breakdown"]) == 8
    assert all(e["count"] >= 1 for e in summ["ephemeris_breakdown"])
    house_systems = {h["system"] for h in summ["house_breakdown"]}
    assert {"regiomontanus", "placidus", "alcabitius", "campanus"}.issubset(house_systems)
    assert set(summ["tradition_counts"]) == set(corpus.TRADITIONS)
    assert set(summ["category_counts"]) == set(corpus.CATEGORIES)

    rc_t, out_t, _ = _run_cli(["corpus", "--ephem-summary"], capsys)
    assert rc_t == 0
    assert "Ephemeris-Tradition Breakdown (8 engines)" in out_t and "House-Canon Breakdown" in out_t

    rc_lx, tex, _ = _run_cli(["corpus", "--ephem-summary", "--latex"], capsys)
    assert rc_lx == 0
    assert tex.count("\\begin{table}") == 2
    assert io_formats.latex_is_balanced(tex)

    # --show reports ephemeris best match
    rc_sh, out_sh, _ = _run_cli(["corpus", "--show", "reinhold_1551_duke_albrecht_1490"], capsys)
    assert rc_sh == 0
    assert "Best ephemeris match: prutenic" in out_sh


def test_cli_v12_subcommands_subprocess_zero_tracebacks():
    env = {"PYTHONPATH": str(REPO_ROOT / "src")}
    for argv in (
        ["mercator", "--astrolabe", "95.0"],
        ["iatro", "--alkindi", "0", "4"],
        ["ephem-compare", "--chart-id", "does_not_exist"],
        ["corpus", "--ephem-summary", "--json", "--latex"],
    ):
        proc = subprocess.run(
            [sys.executable, "-m", "sidera.cli", *argv],
            capture_output=True,
            text=True,
            env=env,
        )
        assert proc.returncode != 0
        assert "Traceback" not in proc.stderr
        assert "sidera: error:" in proc.stderr


def test_v12_standalone_benchmark_script_exits_zero():
    script = REPO_ROOT / "examples" / "verify_mercator_prutenic_iatro_100charts.py"
    assert script.is_file()
    proc = subprocess.run(
        [sys.executable, str(script)],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(REPO_ROOT / "src")},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "ALL CHECKS PASSED" in proc.stdout
    all_scripts = sorted((REPO_ROOT / "examples").glob("verify_*.py"))
    assert len(all_scripts) == 7


# ---------------------------------------------------------------------------
# v1.3.0 sidera bianchini
# ---------------------------------------------------------------------------


def test_cli_bianchini_default_ferrara_and_precession_json_text_latex(capsys):
    rc_def, out_def, _ = _run_cli(["bianchini"], capsys)
    assert rc_def == 0
    assert "ferrara_1495_cap27_houses" in out_def
    assert "Bianchini (1495)" in out_def

    rc_j, data = _run_cli_json(["bianchini", "--ferrara", "--precession", "1446.449", "--json"], capsys)
    assert rc_j == 0
    assert data["ferrara_all_passed"] is True
    assert len(data["ferrara_benchmarks"]) == 4
    assert 19.0 < data["precession"]["total_precession_deg"] < 19.3

    rc_lx, tex, _ = _run_cli(["bianchini", "--ferrara", "--precession", "1446.449", "--latex"], capsys)
    assert rc_lx == 0
    assert tex.count("\\begin{table}") == 2
    assert io_formats.latex_is_balanced(tex)


def test_cli_bianchini_ray_table_and_audit_2d_json_text_latex(tmp_path, capsys):
    rc, data = _run_cli_json(
        ["bianchini", "--ray", "120", "4.0", "60", "--table", "60", "--audit-2d", "--json"],
        capsys,
    )
    assert rc == 0
    assert abs(data["ray"]["ray_lat_bianchini_deg"] - 2.0) < 1e-6
    assert data["exact_spherical_intersection"]["great_circle_feasible"] is True
    assert data["aspect_table"]["bilinear_accuracy"]["max_error_arcmin"] < 1.0
    assert data["audit_2d"]["n_anomalies"] == 2
    pairs = sorted((a["row_arg"], a["col_arg"]) for a in data["audit_2d"]["anomalies"])
    assert pairs == [(22.0, 18.0), (29.0, 11.0)]

    # External 2-D JSON and CSV file audit (8x8 smooth grid with 1 interior corruption)
    grid = [[float(r * c) / 10.0 for c in range(1, 9)] for r in range(1, 9)]
    grid[3][4] += 2.5
    jfile = tmp_path / "mat.json"
    jfile.write_text(json.dumps({"title": "Synthetic 8x8", "grid": grid}), encoding="utf-8")
    rc_jf, jf_d = _run_cli_json(["bianchini", "--audit-2d", str(jfile), "--json"], capsys)
    assert rc_jf == 0
    assert jf_d["audit_2d"]["n_anomalies"] == 1
    assert (jf_d["audit_2d"]["anomalies"][0]["row_index"], jf_d["audit_2d"]["anomalies"][0]["col_index"]) == (3, 4)

    cfile = tmp_path / "mat.csv"
    lines = ["r/c," + ",".join(str(c) for c in range(1, 9))]
    for idx, row in enumerate(grid, start=1):
        lines.append(f"{idx}," + ",".join(f"{v:.3f}" for v in row))
    cfile.write_text("\n".join(lines), encoding="utf-8")
    rc_cf, cf_d = _run_cli_json(["bianchini", "--audit-2d", str(cfile), "--json"], capsys)
    assert rc_cf == 0
    assert cf_d["audit_2d"]["n_anomalies"] == 1

    # Negative latitude with --ray + text + LaTeX
    rc_t, out_t, _ = _run_cli(["bianchini", "--ray", "120", "-4.0", "120", "--table", "90", "--audit-2d"], capsys)
    assert rc_t == 0
    assert "Radiatio cum Latitudine" in out_t and "Δ²_xy" in out_t

    rc_lx, tex, _ = _run_cli(["bianchini", "--ray", "120", "4.0", "60", "--table", "60", "--audit-2d", "--latex"], capsys)
    assert rc_lx == 0
    assert tex.count("\\begin{table}") == 3
    assert io_formats.latex_is_balanced(tex)


@pytest.mark.parametrize("bad_argv", [
    ["bianchini", "--json", "--latex"],
    ["bianchini", "--ray", "120", "95.0", "60"],
    ["bianchini", "--audit-2d", "/no/such/matrix.csv"],
    ["bianchini", "--obliquity", "0", "--ferrara"],
    ["bianchini", "--phi", "70", "--ferrara"],
])
def test_cli_bianchini_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.3.0 sidera bruno-galileo
# ---------------------------------------------------------------------------


def test_cli_bruno_galileo_default_and_all_modes_json_text_latex(capsys):
    rc_def, out_def, _ = _run_cli(["bruno-galileo"], capsys)
    assert rc_def == 0
    assert "8/8 sides" in out_def and "8/8 apparent counts" in out_def

    rc_j, data = _run_cli_json(
        [
            "bruno-galileo",
            "--medicean", "1610-01-15",
            "--time", "19:00",
            "--padua-1610",
            "--lunar-mountain", "0.05",
            "--bruno-exoplanet", "1.34",
            "--tycho-paradox",
            "--tusi", "60",
            "--json",
        ],
        capsys,
    )
    assert rc_j == 0
    assert len(data["medicean"]["west_moons"]) == 4
    assert data["padua_1610"]["all_sides_match"] is True
    assert data["padua_1610"]["all_apparent_counts_match"] is True
    assert abs(data["lunar_mountain"]["height_italian_miles"] - 4.987562) < 1e-4
    assert data["bruno_exoplanet"]["max_angular_separation_arcsec"] < 1.0
    assert data["bruno_exoplanet"]["naked_eye_visible"] is False
    assert data["tycho_paradox"]["implied_star_radius_au"] >= 1.0
    assert data["tusi_exactness"]["max_lateral_y"] < 1e-15

    rc_t, out_t, _ = _run_cli(
        [
            "bruno-galileo",
            "--medicean", "1610-01-07",
            "--time", "17:00",
            "--lunar-mountain", "0.05",
            "--bruno-exoplanet", "1.34",
            "--tycho-paradox",
            "--tusi", "45",
        ],
        capsys,
    )
    assert rc_t == 0
    assert "Medicean Stars" in out_t and "Lunar Mountain" in out_t and "De Immenso" in out_t and "Tusi" in out_t

    rc_lx, tex, _ = _run_cli(
        [
            "bruno-galileo",
            "--medicean", "1610-01-13",
            "--padua-1610",
            "--lunar-mountain", "0.05",
            "--bruno-exoplanet", "1.34",
            "--tycho-paradox",
            "--tusi", "60",
            "--latex",
        ],
        capsys,
    )
    assert rc_lx == 0
    assert tex.count("\\begin{table}") == 6
    assert io_formats.latex_is_balanced(tex)


@pytest.mark.parametrize("bad_argv", [
    ["bruno-galileo", "--json", "--latex"],
    ["bruno-galileo", "--medicean", "1582-10-10"],
    ["bruno-galileo", "--lunar-mountain", "-0.1"],
    ["bruno-galileo", "--bruno-exoplanet", "0"],
    ["bruno-galileo", "--tycho-paradox", "--max-parallax", "0"],
    ["bruno-galileo", "--tusi", "45", "--r1", "-1"],
])
def test_cli_bruno_galileo_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.3.0 sidera revolutions
# ---------------------------------------------------------------------------


def test_cli_revolutions_default_and_all_modes_json_text_latex(capsys):
    rc_def, out_def, _ = _run_cli(["revolutions"], capsys)
    assert rc_def == 0
    assert "al_battani" in out_def and "suryasiddhanta_tajika" in out_def

    # 10-year Alfonsine return RAMC from 100.0 -> 100 + 10 * 87.316583 = 253.16583
    rc_j, data = _run_cli_json(
        [
            "revolutions",
            "--excess",
            "--return", "1475-03-06", "10",
            "--calendar", "julian",
            "--lat", "43.63",
            "--lon", "11.98",
            "--classify", "100.0", "253.1658", "10",
            "--profection", "12.25",
            "--natal-lon", "15° Scorpio",
            "--firdaria", "25.0",
            "--decennials", "15.0",
            "--json",
        ],
        capsys,
    )
    assert rc_j == 0
    assert len(data["excess_canons"]) == 7
    assert abs(data["solar_return"]["sun_residual_deg"]) < 1e-7
    assert data["classification"]["best_canon"] == "alfonsine_1483"
    assert data["profection"]["annual"]["sign"] == "Scorpio"
    assert data["profection"]["annual"]["lord"] == "Mars"
    assert data["firdaria"]["cycle_years"] == 75
    assert data["firdaria"]["active"]["major_lord"] == "Mercury"
    assert data["decennials"]["general_period_months"] == 129
    assert data["decennials"]["active"]["general_lord"] is not None

    # Negative BC date with --return
    rc_bc, bc_d = _run_cli_json(
        ["revolutions", "--return", "-0300-03-01", "5", "--calendar", "julian", "--json"],
        capsys,
    )
    assert rc_bc == 0
    assert abs(bc_d["solar_return"]["sun_residual_deg"]) < 1e-6

    # Plain text + balanced LaTeX across all 6 modes
    rc_t, out_t, _ = _run_cli(
        [
            "revolutions",
            "--excess",
            "--return", "1475-03-06", "10",
            "--calendar", "julian",
            "--classify", "100.0", "311.5", "10",
            "--profection", "30",
            "--firdaria", "40",
            "--sect", "nocturnal_embedded_nodes",
            "--decennials", "10",
        ],
        capsys,
    )
    assert rc_t == 0
    assert "suryasiddhanta_tajika" in out_t and "Firdariyya" in out_t and "Valens" in out_t

    rc_lx, tex, _ = _run_cli(
        [
            "revolutions",
            "--excess",
            "--return", "1475-03-06", "10",
            "--calendar", "julian",
            "--classify", "100.0", "253.1658", "10",
            "--profection", "12.25",
            "--firdaria", "25.0",
            "--decennials", "15.0",
            "--latex",
        ],
        capsys,
    )
    assert rc_lx == 0
    assert tex.count("\\begin{table}") == 6
    assert io_formats.latex_is_balanced(tex)


@pytest.mark.parametrize("bad_argv", [
    ["revolutions", "--json", "--latex"],
    ["revolutions", "--return", "1582-10-10", "5"],
    ["revolutions", "--return", "1500-01-01", "-1"],
    ["revolutions", "--classify", "100", "200", "0"],
    ["revolutions", "--profection", "-2"],
    ["revolutions", "--firdaria", "-1"],
    ["revolutions", "--decennials", "-1"],
])
def test_cli_revolutions_invalid_inputs_raise_system_exit(bad_argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(bad_argv)
    assert excinfo.value.code != 0


# ---------------------------------------------------------------------------
# v1.3.0 ephem-compare --mars-vicarious, CITATION.cff, .zenodo.json, JOSS & 7th benchmark
# ---------------------------------------------------------------------------


def test_cli_ephem_compare_v13_mars_vicarious_json_text_latex(capsys):
    rc_j, data = _run_cli_json(["ephem-compare", "--mars-vicarious", "--json"], capsys)
    assert rc_j == 0
    assert data["mode"] == "mars_vicarious"
    assert len(data["engines"]) == 8
    assert 7.9 < abs(data["query"]["bisected_minus_vicarious_arcmin"]) < 8.2
    assert len(data["octant_sweep"]) == 8

    rc_t, out_t, _ = _run_cli(["ephem-compare", "--mars-vicarious", "45"], capsys)
    assert rc_t == 0
    assert "Astronomia Nova" in out_t and "-7.996" in out_t

    rc_lx, tex, _ = _run_cli(["ephem-compare", "--mars-vicarious", "--latex"], capsys)
    assert rc_lx == 0
    assert "\\begin{table}" in tex and io_formats.latex_is_balanced(tex)


def test_v13_citation_cff_and_zenodo_json_valid_and_synced():
    import yaml

    cff_path = REPO_ROOT / "CITATION.cff"
    zenodo_path = REPO_ROOT / ".zenodo.json"
    assert cff_path.is_file() and zenodo_path.is_file()

    cff = yaml.safe_load(cff_path.read_text(encoding="utf-8"))
    assert cff["cff-version"] == "1.2.0"
    assert cff["version"] == "1.3.0"
    assert cff["license"] == "AGPL-3.0-or-later"
    assert cff["repository-code"] == "https://github.com/barbaricspheres/sidera"
    assert cff["authors"][0]["given-names"] == "Jonathan"
    assert cff["authors"][0]["family-names"] == "Kraft"
    assert cff["authors"][0]["orcid"] == "https://orcid.org/0009-0002-8211-7853"

    zen = json.loads(zenodo_path.read_text(encoding="utf-8"))
    assert zen["version"] == "1.3.0"
    assert zen["license"] == "AGPL-3.0-or-later"
    assert zen["upload_type"] == "software"
    assert zen["creators"][0]["name"] == "Kraft, Jonathan"
    assert zen["creators"][0]["orcid"] == "0009-0002-8211-7853"
    assert any("github.com/barbaricspheres/sidera" in r["identifier"] for r in zen["related_identifiers"])


def test_v13_joss_paper_structure_word_count_and_bidirectional_bib_resolution():
    import yaml

    paper_path = REPO_ROOT / "joss" / "paper.md"
    bib_path = REPO_ROOT / "joss" / "paper.bib"
    assert paper_path.is_file() and bib_path.is_file()

    raw_md = paper_path.read_text(encoding="utf-8")
    assert raw_md.startswith("---\n")
    _, fm_text, body = raw_md.split("---\n", 2)
    fm = yaml.safe_load(fm_text)
    assert fm["bibliography"] == "paper.bib"
    assert fm["authors"][0]["name"] == "Jonathan Kraft"
    assert fm["authors"][0]["orcid"] == "0009-0002-8211-7853"

    for heading in (
        "# Summary",
        "# Statement of Need",
        "# Architecture and Mathematical Scope",
        "# Verification Against Primary Historical Witnesses",
        "# Acknowledgements",
        "# References",
    ):
        assert heading in body, f"Missing required JOSS section: {heading}"

    words = re.findall(r"\b[\w'-]+\b", body)
    assert 1100 <= len(words) <= 1450, f"JOSS word count {len(words)} outside [1100, 1450]"

    cited_keys = set(re.findall(r"@([A-Za-z][A-Za-z0-9_-]*)", body))
    bib_text = bib_path.read_text(encoding="utf-8")
    bib_entries = re.findall(r"@\w+\{([^,]+),(.*?)\n\}", bib_text, flags=re.S)
    bib_keys = {k.strip() for k, _ in bib_entries}
    assert cited_keys, "No [@key] citations found in joss/paper.md"
    assert cited_keys == bib_keys, f"Mismatch cited={cited_keys - bib_keys}, unused={bib_keys - cited_keys}"

    for key, entry_body in bib_entries:
        assert re.search(r"\byear\s*=", entry_body), f"Missing year in BibTeX entry {key}"
        assert re.search(r"\b(doi|isbn|url)\s*=", entry_body), f"Missing DOI/ISBN/URL in BibTeX entry {key}"


def test_cli_v13_subcommands_subprocess_zero_tracebacks():
    env = {"PYTHONPATH": str(REPO_ROOT / "src")}
    for argv in (
        ["bianchini", "--audit-2d", "/no/such/file.csv"],
        ["bruno-galileo", "--bruno-exoplanet", "-2"],
        ["revolutions", "--classify", "100", "200", "0"],
        ["ephem-compare", "--mars-vicarious", "notanumber"],
    ):
        proc = subprocess.run(
            [sys.executable, "-m", "sidera.cli", *argv],
            capture_output=True,
            text=True,
            env=env,
        )
        assert proc.returncode != 0
        assert "Traceback" not in proc.stderr
        assert "sidera: error:" in proc.stderr


def test_v13_standalone_benchmark_script_exits_zero():
    script = REPO_ROOT / "examples" / "verify_rudolphine_bianchini_bruno_revolutions.py"
    assert script.is_file()
    proc = subprocess.run(
        [sys.executable, str(script)],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(REPO_ROOT / "src")},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "ALL CHECKS PASSED" in proc.stdout
