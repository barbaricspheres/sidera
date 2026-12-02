"""Sidera: Computational verification and forensic tools for historical horoscopes and astral tables."""

__version__ = "0.1.0"

from .abjad import (
    ABJAD_TENS,
    ABJAD_UNITS,
    abjad_neighbors,
    to_abjad,
)
from .conjunctions import (
    HISTORICAL_YEAR_LENGTHS,
    appendixa_linear_series,
    compare_mean_series,
    find_saturn_mars_cancer,
    find_true_conjunctions,
    meeus_mean_js,
    meeus_mean_series,
    persian_mundane_stack,
)
from .core import (
    SIGNS,
    SIGNS_SHORT,
    asc_from_oa,
    asc_from_ramc,
    format_dms,
    format_hist_year,
    format_lon,
    mc_from_ramc,
    mean_obliquity,
    oblique_ascension,
    parse_lon,
    solve_latitude_from_asc_mc,
)
from .forensics import (
    CLIMES_AND_CITIES,
    audit_excess_chain,
    date_horoscope,
    reconstruct_chart_from_moon,
    solve_chart_geometry,
)
from .geography import (
    HISTORICAL_CAPITALS,
    ingress_capital_band,
    longitude_strip_for_signs,
)

__all__ = [
    "__version__",
    "ABJAD_TENS",
    "ABJAD_UNITS",
    "CLIMES_AND_CITIES",
    "HISTORICAL_CAPITALS",
    "HISTORICAL_YEAR_LENGTHS",
    "SIGNS",
    "SIGNS_SHORT",
    "abjad_neighbors",
    "appendixa_linear_series",
    "asc_from_oa",
    "asc_from_ramc",
    "audit_excess_chain",
    "compare_mean_series",
    "date_horoscope",
    "find_saturn_mars_cancer",
    "find_true_conjunctions",
    "format_dms",
    "format_hist_year",
    "format_lon",
    "ingress_capital_band",
    "longitude_strip_for_signs",
    "mc_from_ramc",
    "mean_obliquity",
    "meeus_mean_js",
    "meeus_mean_series",
    "oblique_ascension",
    "parse_lon",
    "persian_mundane_stack",
    "reconstruct_chart_from_moon",
    "solve_chart_geometry",
    "solve_latitude_from_asc_mc",
    "to_abjad",
]
