"""Tests for CHA2DS2-VA score calculator."""

import pytest
from pydantic import ValidationError
from cardioriskmcp.calculators.cha2ds2_va import Cha2ds2VaCalculator, Cha2ds2VaInput
from cardioriskmcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return Cha2ds2VaCalculator()


class TestInputModel:
    """Tests for the Cha2ds2VaInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = Cha2ds2VaInput.model_validate(data)
        assert result.congestive_heart_failure is True
        assert result.hypertension is False
        assert result.age == 70

    def test_boolean_string_normalization(self):
        data = {
            "congestive_heart_failure": "yes",
            "hypertension": "no",
            "age": 80,
            "diabetes": "1",
            "stroke_tia_thromboembolism": "0",
            "vascular_disease": "true",
        }
        result = Cha2ds2VaInput.model_validate(data)
        assert result.congestive_heart_failure is True
        assert result.hypertension is False
        assert result.diabetes is True
        assert result.stroke_tia_thromboembolism is False
        assert result.vascular_disease is True

    def test_no_sex_field(self):
        """Test that sex is not a required field."""
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = Cha2ds2VaInput.model_validate(data)
        assert result.age == 70

    def test_invalid_age_too_low(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 10,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError):
            Cha2ds2VaInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 150,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError):
            Cha2ds2VaInput.model_validate(data)

    def test_missing_required_field_age(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError) as exc_info:
            Cha2ds2VaInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_invalid_boolean_string(self):
        data = {
            "congestive_heart_failure": "maybe",
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError):
            Cha2ds2VaInput.model_validate(data)


class TestCalculate:
    def test_zero_risk_factors(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 50,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 0
        assert result.risk_level == "low"

    def test_one_risk_factor_age_70(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1
        assert result.risk_level == "moderate"

    def test_age_80(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 80,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 2
        assert result.risk_level == "high"

    def test_all_risk_factors(self, calculator):
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 80,
            "diabetes": True,
            "stroke_tia_thromboembolism": True,
            "vascular_disease": True,
        }
        result = calculator.calculate(input_data)
        # C=1, H=1, A2=2, D=1, S2=2, V=1 = 8
        assert result.score == 8
        assert result.risk_level == "high"

    def test_score_breakdown(self, calculator):
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        # C=1, H=1, A=1 = 3
        assert result.score == 3
        assert result.risk_level == "high"

    def test_sex_neutral_same_score_male(self, calculator):
        """Test that score is the same regardless of sex (using same clinical data)."""
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 60,
            "diabetes": True,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        # C=1, D=1 = 2
        assert result.score == 2
        assert result.risk_level == "high"

    def test_sex_neutral_same_score_female(self, calculator):
        """Test that score is the same regardless of sex (using same clinical data)."""
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 60,
            "diabetes": True,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        # C=1, D=1 = 2
        assert result.score == 2
        assert result.risk_level == "high"

    def test_unified_thresholds_low(self, calculator):
        """Score 0 → low risk (no anticoagulation)."""
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 0
        assert result.risk_level == "low"

    def test_unified_thresholds_moderate(self, calculator):
        """Score 1 → moderate risk (consider anticoagulation)."""
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1
        assert result.risk_level == "moderate"

    def test_unified_thresholds_high(self, calculator):
        """Score >= 2 → high risk (start anticoagulation)."""
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 2
        assert result.risk_level == "high"

    def test_minimal_input_all_risk_factors_false(self, calculator):
        input_data = {
            "age": 70,
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 1  # Age 65-74 = 1 point
        assert result.risk_level == "moderate"

    def test_stroke_tia_two_points(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 50,
            "diabetes": False,
            "stroke_tia_thromboembolism": True,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == 2
        assert result.risk_level == "high"
