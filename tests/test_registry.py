"""Integration tests for calculator registry discovery behavior."""

import pytest
from cardioriskmcp.core.registry import CalculatorRegistry
from cardioriskmcp.core.base import CalculatorDescription

EXPECTED_CALCULATOR_IDS = {
    "dapt", "duke_treadmill", "cha2ds2_va", "cha2ds2_vasc",
    "euroscore_ii", "framingham_hard_chd", "grace2", "has_bled",
    "hcm_risk_scd", "khorana", "lmna_risk_vta", "pah_risk_3strata", "pah_risk_4strata", "pesi", "pln_risk",
    "prevent_cvd_base10y", "qrisk3", "reveal2", "reveal2_lite",
    "score2", "score2_diabetes", "score2_op", "precise_dapt",
    "smart", "smart2", "spesi",
}

def test_describe_all_returns_expected_calculators():
    registry = CalculatorRegistry()
    descriptions = registry.describe_all()
    ids = {d.id for d in descriptions}
    assert ids == EXPECTED_CALCULATOR_IDS
    assert len(descriptions) >= 26

def test_describe_all_returns_sorted_descriptions():
    registry = CalculatorRegistry()
    descriptions = registry.describe_all()
    ids = [d.id for d in descriptions]
    assert ids == sorted(ids)

def test_describe_all_each_has_schema():
    registry = CalculatorRegistry()
    descriptions = registry.describe_all()
    for d in descriptions:
        assert isinstance(d, CalculatorDescription)
        assert d.id
        assert d.description
        assert d.score_unit in ("points", "percentage")
        assert isinstance(d.schema, dict)

def test_describe_one_returns_description():
    registry = CalculatorRegistry()
    desc = registry.describe_one("cha2ds2_vasc")
    assert desc.id == "cha2ds2_vasc"
    assert desc.score_unit == "points"
    assert "properties" in desc.schema

def test_describe_one_unknown_raises_with_context():
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.describe_one("unknown_calculator")
    assert "unknown_calculator" in str(exc_info.value)
    assert "Available:" in str(exc_info.value)

def test_calculate_success():
    registry = CalculatorRegistry()
    result = registry.calculate("cha2ds2_vasc", {
        "age": 70, "sex": "male",
        "congestive_heart_failure": False, "hypertension": True,
        "diabetes": False, "stroke_tia_thromboembolism": False,
        "vascular_disease": False,
    })
    assert result.score == 2.0
    assert result.score_type == "points"

def test_calculate_pah_risk_3strata_success():
    """Registry exposes the ESC/ERS three-strata PAH calculator end to end."""
    registry = CalculatorRegistry()
    result = registry.calculate("pah_risk_3strata", {
        "who_functional_class": 3,
        "six_minute_walk_distance_m": 380,
        "bnp_ng_l": 600,
    })
    assert result.score == 2.0
    assert result.score_type == "points"
    assert result.risk_level == "intermediate"


def test_calculate_pah_risk_4strata_success():
    """Registry exposes the COMPERA 2.0 four-strata PAH calculator end to end.

    WHO-FC III (3) + 6MWD 380 m (2) + NT-proBNP 800 ng/L (3) = 8 / 3 = 2.67,
    rounded to 3 = intermediate-high.
    """
    registry = CalculatorRegistry()
    result = registry.calculate("pah_risk_4strata", {
        "who_functional_class": 3,
        "six_minute_walk_distance_m": 380,
        "nt_probnp_ng_l": 800,
    })
    assert result.score == 3.0
    assert result.score_type == "points"
    assert result.risk_level == "intermediate_high"


def test_calculate_pah_risk_4strata_requires_all_three_variables():
    """The four-strata model refuses an incomplete variable set."""
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("pah_risk_4strata", {
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
        })
    assert "bnp_ng_l or nt_probnp_ng_l" in str(exc_info.value)


def test_calculate_not_found_raises_with_context():
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("nonexistent", {})
    assert "not found" in str(exc_info.value)
    assert "Available:" in str(exc_info.value)

def test_calculate_validation_error_wrapped():
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("cha2ds2_vasc", {"age": "bad"})
    assert "validation error" in str(exc_info.value).lower()
    assert "cha2ds2_vasc" in str(exc_info.value)

def test_has_calculator_known():
    registry = CalculatorRegistry()
    assert registry.has_calculator("smart") is True
    assert registry.has_calculator("unknown") is False
