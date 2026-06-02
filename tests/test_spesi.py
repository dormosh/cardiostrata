"""Tests for Simplified Pulmonary Embolism Severity Index (sPESI) calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.spesi import SpesiiCalculator, SpesiiInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return SpesiiCalculator()


class TestSpesiCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "spesi"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


class TestInputModel:
    """Tests for the SpesiiInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        result = SpesiiInput.model_validate(data)
        assert result.age == 55
        assert result.heart_rate == 80
        assert result.systolic_bp == 120

    def test_invalid_age_too_low(self):
        data = {
            "age": 10,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        with pytest.raises(ValidationError):
            SpesiiInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = {
            "age": 150,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        with pytest.raises(ValidationError):
            SpesiiInput.model_validate(data)

    def test_missing_required_field(self):
        data = {
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        with pytest.raises(ValidationError) as exc_info:
            SpesiiInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_invalid_heart_rate_too_low(self):
        data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 10,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        with pytest.raises(ValidationError):
            SpesiiInput.model_validate(data)

    def test_invalid_oxygen_saturation_above_100(self):
        data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 101.0,
        }
        with pytest.raises(ValidationError):
            SpesiiInput.model_validate(data)

    def test_invalid_systolic_bp_too_low(self):
        data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 30,
            "oxygen_saturation": 98.0,
        }
        with pytest.raises(ValidationError):
            SpesiiInput.model_validate(data)

    def test_boolean_string_normalization(self):
        data = {
            "age": 55,
            "cancer_history": "1",
            "chronic_cardiopulmonary_disease": "true",
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        result = SpesiiInput.model_validate(data)
        assert result.cancer_history is True
        assert result.chronic_cardiopulmonary_disease is True


class TestCalculate:
    def test_young_patient_no_risk_factors_score_zero(self, calculator):
        """Young patient with no risk factors — score 0, low risk."""
        input_data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 0.0
        assert result.risk_level == "low"

    def test_all_criteria_met_score_six(self, calculator):
        """Elderly patient with all criteria met — score 6, high risk."""
        input_data = {
            "age": 85,
            "cancer_history": True,
            "chronic_cardiopulmonary_disease": True,
            "heart_rate": 120,
            "systolic_bp": 85,
            "oxygen_saturation": 85.0,
        }
        result = calculator.calculate(input_data)
        # age>80=1, cancer=1, cardiopulmonary=1, hr=1, sbp=1, spo2=1 => 6
        assert result.score == 6.0
        assert result.risk_level == "high"

    def test_age_threshold_exactly_80(self, calculator):
        """Age exactly 80 should NOT trigger (criterion is age > 80)."""
        input_data = {
            "age": 80,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 0.0

    def test_age_threshold_81(self, calculator):
        """Age 81 SHOULD trigger (criterion is age > 80)."""
        input_data = {
            "age": 81,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1.0
        assert result.risk_level == "high"

    def test_heart_rate_at_threshold_110(self, calculator):
        """Heart rate exactly 110 should trigger."""
        input_data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 110,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1.0

    def test_heart_rate_below_threshold_109(self, calculator):
        """Heart rate 109 should NOT trigger."""
        input_data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 109,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 0.0

    def test_systolic_bp_at_99(self, calculator):
        """Systolic BP 99 should trigger (below 100)."""
        input_data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 99,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1.0

    def test_systolic_bp_at_100(self, calculator):
        """Systolic BP exactly 100 should NOT trigger."""
        input_data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 100,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 0.0

    def test_oxygen_saturation_below_90(self, calculator):
        """SpO2 below 90 should trigger."""
        input_data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 89.9,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1.0

    def test_oxygen_saturation_at_90(self, calculator):
        """SpO2 exactly 90 should NOT trigger."""
        input_data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 90.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 0.0

    def test_cancer_history_only(self, calculator):
        """Only cancer history contributes 1 point."""
        input_data = {
            "age": 55,
            "cancer_history": True,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1.0
        assert result.risk_level == "high"

    def test_chronic_cardiopulmonary_only(self, calculator):
        """Only chronic cardiopulmonary disease contributes 1 point."""
        input_data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": True,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1.0
        assert result.risk_level == "high"

    def test_score_zero_always_low_risk(self, calculator):
        """Any score of 0 results in low risk."""
        input_data = {
            "age": 80,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 109,
            "systolic_bp": 100,
            "oxygen_saturation": 90.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 0.0
        assert result.risk_level == "low"

    def test_any_positive_score_is_high_risk(self, calculator):
        """Any score > 0 results in high risk."""
        input_data = {
            "age": 81,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1.0
        assert result.risk_level == "high"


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
            "cancer_history",
            "chronic_cardiopulmonary_disease",
            "heart_rate",
            "systolic_bp",
            "oxygen_saturation",
        }
        assert expected_fields.issubset(properties.keys())