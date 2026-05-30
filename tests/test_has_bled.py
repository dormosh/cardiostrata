"""Tests for HAS-BLED score calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.has_bled import HasBledCalculator, HasBledInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return HasBledCalculator()


class TestHasBledCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "has_bled"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


class TestInputModel:
    """Tests for the HasBledInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "hypertension": True,
            "abnormal_renal_function": False,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": True,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        result = HasBledInput.model_validate(data)
        assert result.hypertension is True
        assert result.abnormal_renal_function is False
        assert result.elderly is True

    def test_boolean_string_normalization(self):
        data = {
            "hypertension": "yes",
            "abnormal_renal_function": "no",
            "abnormal_liver_function": "1",
            "stroke": "0",
            "bleeding_history": "true",
            "labile_inr": "false",
            "elderly": "1",
            "drug_usage": "0",
            "alcohol_usage": "no",
        }
        result = HasBledInput.model_validate(data)
        assert result.hypertension is True
        assert result.abnormal_renal_function is False
        assert result.abnormal_liver_function is True
        assert result.stroke is False
        assert result.bleeding_history is True
        assert result.labile_inr is False
        assert result.elderly is True
        assert result.drug_usage is False
        assert result.alcohol_usage is False

    def test_missing_required_field(self):
        data = {
            "hypertension": True,
            "abnormal_renal_function": False,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": True,
            "drug_usage": False,
            # missing alcohol_usage
        }
        with pytest.raises(ValidationError) as exc_info:
            HasBledInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "alcohol_usage" in field_errors

    def test_invalid_boolean_string(self):
        data = {
            "hypertension": "maybe",
            "abnormal_renal_function": False,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        with pytest.raises(ValidationError):
            HasBledInput.model_validate(data)


class TestCalculate:
    def test_score_zero(self, calculator):
        input_data = {
            "hypertension": False,
            "abnormal_renal_function": False,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 0
        assert result.risk_level == "low"

    def test_score_one(self, calculator):
        input_data = {
            "hypertension": True,
            "abnormal_renal_function": False,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1
        assert result.risk_level == "low"

    def test_score_two(self, calculator):
        input_data = {
            "hypertension": True,
            "abnormal_renal_function": True,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 2
        assert result.risk_level == "moderate"

    def test_score_three(self, calculator):
        input_data = {
            "hypertension": True,
            "abnormal_renal_function": True,
            "abnormal_liver_function": True,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 3
        assert result.risk_level == "high"

    def test_score_four(self, calculator):
        input_data = {
            "hypertension": True,
            "abnormal_renal_function": True,
            "abnormal_liver_function": True,
            "stroke": True,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 4
        assert result.risk_level == "high"

    def test_score_five(self, calculator):
        input_data = {
            "hypertension": True,
            "abnormal_renal_function": True,
            "abnormal_liver_function": True,
            "stroke": True,
            "bleeding_history": True,
            "labile_inr": False,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 5
        assert result.risk_level == "very_high"

    def test_all_risk_factors(self, calculator):
        input_data = {
            "hypertension": True,
            "abnormal_renal_function": True,
            "abnormal_liver_function": True,
            "stroke": True,
            "bleeding_history": True,
            "labile_inr": True,
            "elderly": True,
            "drug_usage": True,
            "alcohol_usage": True,
        }
        result = calculator.calculate(input_data)
        assert result.score == 9
        assert result.risk_level == "very_high"

    def test_score_six(self, calculator):
        input_data = {
            "hypertension": True,
            "abnormal_renal_function": True,
            "abnormal_liver_function": True,
            "stroke": True,
            "bleeding_history": True,
            "labile_inr": True,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 6
        assert result.risk_level == "very_high"


class TestGetRiskLevel:
    def test_risk_level_low_at_zero(self):
        assert HasBledCalculator._get_risk_level(0) == "low"

    def test_risk_level_low_at_one(self):
        assert HasBledCalculator._get_risk_level(1) == "low"

    def test_risk_level_moderate_at_two(self):
        assert HasBledCalculator._get_risk_level(2) == "moderate"

    def test_risk_level_high_at_three(self):
        assert HasBledCalculator._get_risk_level(3) == "high"

    def test_risk_level_high_at_four(self):
        assert HasBledCalculator._get_risk_level(4) == "high"

    def test_risk_level_very_high_at_five(self):
        assert HasBledCalculator._get_risk_level(5) == "very_high"

    def test_risk_level_very_high_at_nine(self):
        assert HasBledCalculator._get_risk_level(9) == "very_high"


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
            "hypertension",
            "abnormal_renal_function",
            "abnormal_liver_function",
            "stroke",
            "bleeding_history",
            "labile_inr",
            "elderly",
            "drug_usage",
            "alcohol_usage",
        }
        assert expected_fields.issubset(properties.keys())