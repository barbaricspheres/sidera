"""CLI integration and package export tests for Sidera v0.4 (directions) and v0.5 (phasis, courts)."""

from __future__ import annotations

import json
import pytest

import sidera
from sidera import cli, courts, directions, phasis, zij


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
