"""Cross-language numerical parity tests between Python Sidera and web/index.html JavaScript."""

import json
import pathlib
import re
import shutil
import subprocess
import pytest

from sidera.conjunctions import compare_mean_series
from sidera.core import oblique_ascension, parse_lon, solve_latitude_from_asc_mc


@pytest.mark.skipif(shutil.which("node") is None, reason="node runtime not installed")
def test_browser_js_matches_python_core_and_conjunctions():
    html_path = pathlib.Path(__file__).resolve().parent.parent / "web" / "index.html"
    html = html_path.read_text(encoding="utf-8")
    # Ensure zero inline onclick attributes remain
    assert "onclick=" not in html

    full_js = re.search(r"<script>([\s\S]*?)</script>", html).group(1)  # type: ignore[union-attr]
    pure_js = full_js.split("/* --- TAB SWITCHING & INIT --- */")[0]

    harness = (
        pure_js
        + """
        computeConjComparison();
        const out = {
          dykesParse: parseLon("5° Gemini 30'"),
          threeNumParse: parseLon("13 35 27 Pisces"),
          oaBaghdad: oaOf(parseLon("17° Leo 00'"), 33.31, 23.58),
          lat571: solveLat(parseLon("27° Libra 54'"), parseLon("24° Cancer 47'"), 23.61),
          disagreements: CONJ_DATA.filter(r => !r.same).map(r => ({k: r.k, yr: r.calM.year, dDeg: r.dDeg, dDays: r.dDays}))
        };
        console.log(JSON.stringify(out));
        """
    )
    proc = subprocess.run(["node", "-e", harness], check=True, capture_output=True, text=True)
    js = json.loads(proc.stdout.strip())

    assert abs(js["dykesParse"] - parse_lon("5° Gemini 30'")) < 1e-9
    assert abs(js["threeNumParse"] - parse_lon("13 35 27 Pisces")) < 1e-9
    assert abs(js["oaBaghdad"] - oblique_ascension(parse_lon("17° Leo 00'"), 33.31, 23.58)) < 1e-9

    py_lat = solve_latitude_from_asc_mc(parse_lon("27° Libra 54'"), parse_lon("24° Cancer 47'"), 23.61)
    assert abs(js["lat571"]["lat"] - py_lat.latitude_deg) < 1e-9  # type: ignore[operator]

    py_dis = [r for r in compare_mean_series() if not r.sign_agrees]
    assert len(js["disagreements"]) == len(py_dis) == 3
    for j_row, p_row in zip(js["disagreements"], py_dis):
        assert j_row["k"] == p_row.row_index
        assert j_row["yr"] == p_row.meeus_year
        assert abs(j_row["dDeg"] - p_row.delta_deg) < 1e-4
        assert abs(j_row["dDays"] - p_row.delta_days) < 1e-2
