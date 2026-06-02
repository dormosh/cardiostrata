"""Tests for DAPT Score calculator."""

import pytest
from typing import Any
from pydantic import ValidationError
from cardiomcp.calculators.dapt import DaptCalculator, DaptInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return DaptCalculator()


def _base_input(**overrides: Any) -> dict:
    """Return a base valid input with optional overrides."""
    base = {
        "age": 55,
        "current_smoker": False,
        "diabetes": False,
        "mi_presentation": False,
        "prior_pci_or_mi": False,
        "paclitaxel_eluting_stent": False,
        "stent_diameter_lt_3mm": False,
        "chf_lvef_lt_30": False,
        "vein_graft_stent": False,
    }
    base.update(overrides)
    return base


class TestDaptCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "dapt"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


class TestInputModel:
    """Tests for the DaptInput Pydantic model directly."""

    def test_valid_input(self):
        data = _base_input()
        result = DaptInput.model_validate(data)
        assert result.age == 55
        assert result.current_smoker is False

    def test_invalid_age_too_low(self):
        data = _base_input(age=10)
        with pytest.raises(ValidationError):
            DaptInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = _base_input(age=150)
        with pytest.raises(ValidationError):
            DaptInput.model_validate(data)

    def test_missing_required_field(self):
        data = _base_input()
        del data["age"]
        with pytest.raises(ValidationError) as exc_info:
            DaptInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors


class TestCalculate:
    def test_zero_score_all_false_young(self, calculator):
        """Age 55, all booleans False => score = 0 (low)."""
        input_data = _base_input(age=55)
        result = calculator.calculate(input_data)
        assert result.score == 0
        assert result.risk_level == "low"

    def test_age_80_negative_score(self, calculator):
        """Age 80, all booleans False => score = -2 (low)."""
        input_data = _base_input(age=80)
        result = calculator.calculate(input_data)
        assert result.score == -2
        assert result.risk_level == "low"

    def test_age_70_negative_one(self, calculator):
        """Age 70, all booleans False => score = -1 (low)."""
        input_data = _base_input(age=70)
        result = calculator.calculate(input_data)
        assert result.score == -1
        assert result.risk_level == "low"

    def test_single_positive_feature(self, calculator):
        """Age 55, smoker only => score = 1 (low)."""
        input_data = _base_input(current_smoker=True)
        result = calculator.calculate(input_data)
        assert result.score == 1
        assert result.risk_level == "low"

    def test_two_positive_features_high(self, calculator):
        """Age 55, smoker + diabetes => score = 2 (high)."""
        input_data = _base_input(current_smoker=True, diabetes=True)
        result = calculator.calculate(input_data)
        assert result.score == 2
        assert result.risk_level == "high"

    def test_chf_lvef_adds_2(self, calculator):
        """Age 55, CHF LVEF < 30% only => score = 2 (high)."""
        input_data = _base_input(chf_lvef_lt_30=True)
        result = calculator.calculate(input_data)
        assert result.score == 2
        assert result.risk_level == "high"

    def test_vein_graft_adds_2(self, calculator):
        """Age 55, vein graft only => score = 2 (high)."""
        input_data = _base_input(vein_graft_stent=True)
        result = calculator.calculate(input_data)
        assert result.score == 2
        assert result.risk_level == "high"

    def test_all_features_true(self, calculator):
        """Age 55, all booleans True => 0 + 1+1+1+1+1+1+2+2 = 10 (high)."""
        input_data = _base_input(
            current_smoker=True,
            diabetes=True,
            mi_presentation=True,
            prior_pci_or_mi=True,
            paclitaxel_eluting_stent=True,
            stent_diameter_lt_3mm=True,
            chf_lvef_lt_30=True,
            vein_graft_stent=True,
        )
        result = calculator.calculate(input_data)
        assert result.score == 10
        assert result.risk_level == "high"

    def test_age_80_with_all_features(self, calculator):
        """Age 80 (-2) + all features (10) => score = 8 (high)."""
        input_data = _base_input(
            age=80,
            current_smoker=True,
            diabetes=True,
            mi_presentation=True,
            prior_pci_or_mi=True,
            paclitaxel_eluting_stent=True,
            stent_diameter_lt_3mm=True,
            chf_lvef_lt_30=True,
            vein_graft_stent=True,
        )
        result = calculator.calculate(input_data)
        assert result.score == 8
        assert result.risk_level == "high"

    def test_age_80_no_features(self, calculator):
        """Age 80 (-2), no features => score = -2 (low)."""
        input_data = _base_input(age=80)
        result = calculator.calculate(input_data)
        assert result.score == -2
        assert result.risk_level == "low"


class TestInputSchema:
    def test_get_input_schema_returns_dict(self, calculator):
        schema = calculator.get_input_schema()
        assert isinstance(schema, dict)
        assert "properties" in schema
        assert "type" in schema

    def test_schema_contains_expected_fields(self, calculator):
        schema = calculator.get_input_schema()
        properties = schema.get("properties", {})
        expected_fields = {
            "age",
            "current_smoker",
            "diabetes",
            "mi_presentation",
            "prior_pci_or_mi",
            "paclitaxel_eluting_stent",
            "stent_diameter_lt_3mm",
            "chf_lvef_lt_30",
            "vein_graft_stent",
        }
        assert expected_fields.issubset(properties.keys())