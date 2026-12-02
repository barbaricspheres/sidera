"""Unit tests for geographic rising-sign and pivot-band mapping."""

from sidera.geography import ingress_capital_band, longitude_strip_for_signs


def test_tehran_2020_2025_dual_strip():
    strip = longitude_strip_for_signs([(2020, "Aries"), (2025, "Cancer")], latitude_deg=35.69)
    assert strip.min_lon_deg is not None and strip.max_lon_deg is not None
    assert 33.5 <= strip.min_lon_deg <= 35.5
    assert 52.5 <= strip.max_lon_deg <= 54.5
    assert 4.8 <= strip.globe_fraction_pct <= 6.0
    for must_in in ("Tehran", "Baghdad", "Riyadh", "Jerusalem", "Doha", "Baku", "Moscow"):
        assert must_in in strip.matching_capitals
    for must_out in ("Washington, D.C.", "London", "Cairo", "Ankara", "Beijing"):
        assert must_out not in strip.matching_capitals


def test_ingress_capital_band_filtering():
    cancer_2025 = ingress_capital_band(2025, highlight_sign="Cancer")
    names = {r.capital for r in cancer_2025}
    assert "Tehran" in names and "Baghdad" in names
    assert "Washington, D.C." not in names
