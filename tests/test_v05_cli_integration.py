"""CLI integration and package export tests for Sidera v0.4–v1.0-rc1."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tomllib
import pytest

import sidera
from sidera import (
    cli,
    corpus,
    courts,
    directions,
    historical_ephem,
    io_formats,
    phasis,
    ptolemy_latitudes,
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
# v1.0-rc1 package metadata, version, and full symbol exports
# ---------------------------------------------------------------------------


def test_v10_version_pyproject_package_data_and_all_exports(capsys):
    assert sidera.__version__ == "1.0.0rc1"
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == "1.0.0rc1"
    pkg_data = pyproject["tool"]["setuptools"]["package-data"]
    assert "data/*.json" in pkg_data["sidera"]

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["--version"])
    assert excinfo.value.code == 0
    assert "1.0.0rc1" in capsys.readouterr().out

    exported = set(sidera.__all__)
    for mod in (corpus, io_formats, directions):
        for name in mod.__all__:
            assert name in exported, f"{mod.__name__}.{name} missing from sidera.__all__"
            assert getattr(sidera, name) is getattr(mod, name)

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

    for name in (
        "ALFONSINE_PROVENANCE",
        "AlfonsinePrecession",
        "HistoricalPosition",
        "almagest_positions",
        "handy_tables_positions",
        "alfonsine_positions",
        "alfonsine_precession",
        "swiss_positions",
        "compare_historical_ephemerides",
    ):
        assert name in exported
        assert getattr(sidera, name) is getattr(historical_ephem, name)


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
