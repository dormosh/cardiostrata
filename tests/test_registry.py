"""Integration tests for calculator registry discovery behavior."""

from pathlib import Path

from cardioriskmcp.core.registry import CalculatorRegistry


EXPECTED_CALCULATOR_IDS = {
    "dapt",
    "duke_treadmill",
    "cha2ds2_va",
    "cha2ds2_vasc",
    "euroscore_ii",
    "framingham_hard_chd",
    "grace2",
    "has_bled",
    "hcm_risk_scd",
    "khorana",
    "lmna_risk_vta",
    "pesi",
    "pln_risk",
    "prevent_cvd_base10y",
    "qrisk3",
    "reveal2",
    "reveal2_lite",
    "score2",
    "score2_diabetes",
    "score2_op",
    "precise_dapt",
    "smart",
    "smart2",
    "spesi",
}


def test_registry_auto_discovers_expected_calculators():
    registry = CalculatorRegistry()
    calculators = registry.list_calculators()
    discovered = {calc.name for calc in calculators}

    assert discovered == EXPECTED_CALCULATOR_IDS


def test_registry_has_and_get_known_calculator():
    registry = CalculatorRegistry()

    assert registry.has_calculator("smart")
    smart = registry.get_calculator("smart")
    assert smart.name == "smart"


def test_registry_get_unknown_calculator_raises_value_error():
    registry = CalculatorRegistry()

    try:
        registry.get_calculator("unknown_calculator")
    except ValueError as exc:
        assert "unknown_calculator" in str(exc)
    else:
        raise AssertionError("Expected ValueError for unknown calculator id")

