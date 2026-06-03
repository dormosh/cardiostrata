"""Tests for Simplified Pulmonary Embolism Severity Index (sPESI) calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.spesi import SpesiiCalculator, SpesiiInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return SpesiiCalculator()


class TestInputModel:
    """Tests for the SpesiiInput Pydantic model directly."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        if overrides:
            data.update(overrides)
        return data

    def test_valid_input(self):
        result = SpesiiInput.model_validate(self._valid_data())
        assert result.age == 55
        assert result.heart_rate == 80
        assert result.systolic_bp == 120

    def test_invalid_age_too_low(self):
        with pytest.raises(ValidationError):
            SpesiiInput.model_validate(self._valid_data({"age": 10}))

    def test_invalid_age_too_high(self):
        with pytest.raises(ValidationError):
            SpesiiInput.model_validate(self._valid_data({"age": 150}))

    def test_missing_required_field(self):
        data = self._valid_data()
        del data["age"]
        with pytest.raises(ValidationError) as exc_info:
            SpesiiInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_invalid_heart_rate_too_low(self):
        with pytest.raises(ValidationError):
            SpesiiInput.model_validate(self._valid_data({"heart_rate": 10}))

    def test_invalid_oxygen_saturation_above_100(self):
        with pytest.raises(ValidationError):
            SpesiiInput.model_validate(self._valid_data({"oxygen_saturation": 101.0}))

    def test_invalid_systolic_bp_too_low(self):
        with pytest.raises(ValidationError):
            SpesiiInput.model_validate(self._valid_data({"systolic_bp": 30}))

    def test_boolean_string_normalization(self):
        data = self._valid_data({
            "cancer_history": "1",
            "chronic_cardiopulmonary_disease": "true",
        })
        result = SpesiiInput.model_validate(data)
        assert result.cancer_history is True
        assert result.chronic_cardiopulmonary_disease is True


class TestCalculate:
    def _valid_data(self, overrides=None):
        data = {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        }
        if overrides:
            data.update(overrides)
        return data

    def test_young_patient_no_risk_factors(self, calculator):
        result = calculator.calculate(self._valid_data())
        assert result.score == 0.0
        assert result.risk_level == "low"

    def test_all_criteria_met_score_six(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 85, "cancer_history": True, "chronic_cardiopulmonary_disease": True,
            "heart_rate": 120, "systolic_bp": 85, "oxygen_saturation": 85.0,
        }))
        assert result.score == 6.0
        assert result.risk_level == "high"

    def test_age_threshold_exactly_80(self, calculator):
        result = calculator.calculate(self._valid_data({"age": 80}))
        assert result.score == 0.0

    def test_age_threshold_81(self, calculator):
        result = calculator.calculate(self._valid_data({"age": 81}))
        assert result.score == 1.0
        assert result.risk_level == "high"

    def test_heart_rate_at_threshold_110(self, calculator):
        result = calculator.calculate(self._valid_data({"heart_rate": 110}))
        assert result.score == 1.0

    def test_heart_rate_below_threshold_109(self, calculator):
        result = calculator.calculate(self._valid_data({"heart_rate": 109}))
        assert result.score == 0.0

    def test_systolic_bp_at_99(self, calculator):
        result = calculator.calculate(self._valid_data({"systolic_bp": 99}))
        assert result.score == 1.0

    def test_systolic_bp_at_100(self, calculator):
        result = calculator.calculate(self._valid_data({"systolic_bp": 100}))
        assert result.score == 0.0

    def test_oxygen_saturation_below_90(self, calculator):
        result = calculator.calculate(self._valid_data({"oxygen_saturation": 89.9}))
        assert result.score == 1.0

    def test_oxygen_saturation_at_90(self, calculator):
        result = calculator.calculate(self._valid_data({"oxygen_saturation": 90.0}))
        assert result.score == 0.0

    def test_cancer_history_only(self, calculator):
        result = calculator.calculate(self._valid_data({"cancer_history": True}))
        assert result.score == 1.0
        assert result.risk_level == "high"

    def test_chronic_cardiopulmonary_only(self, calculator):
        result = calculator.calculate(self._valid_data({"chronic_cardiopulmonary_disease": True}))
        assert result.score == 1.0
        assert result.risk_level == "high"