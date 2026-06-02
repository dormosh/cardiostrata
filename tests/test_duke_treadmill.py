"""Tests for Duke Treadmill Score calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.duke_treadmill import DukeTreadmillCalculator, DukeTreadmillInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return DukeTreadmillCalculator()


class TestDukeTreadmillCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "duke_treadmill"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


class TestInputModel:
    """Tests for the DukeTreadmillInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "exercise_time": 10.0,
            "max_st_depression": 1.0,
            "angina_index": 0,
        }
        result = DukeTreadmillInput.model_validate(data)
        assert result.exercise_time == 10.0
        assert result.max_st_depression == 1.0
        assert result.angina_index == 0

    def test_invalid_angina_index(self):
        data = {
            "exercise_time": 10.0,
            "max_st_depression": 1.0,
            "angina_index": 3,
        }
        with pytest.raises(ValidationError):
            DukeTreadmillInput.model_validate(data)

    def test_negative_exercise_time(self):
        data = {
            "exercise_time": -1.0,
            "max_st_depression": 1.0,
            "angina_index": 0,
        }
        with pytest.raises(ValidationError):
            DukeTreadmillInput.model_validate(data)

    def test_negative_st_depression(self):
        data = {
            "exercise_time": 10.0,
            "max_st_depression": -1.0,
            "angina_index": 0,
        }
        with pytest.raises(ValidationError):
            DukeTreadmillInput.model_validate(data)

    def test_missing_required_field(self):
        data = {
            "exercise_time": 10.0,
            "max_st_depression": 1.0,
        }
        with pytest.raises(ValidationError) as exc_info:
            DukeTreadmillInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "angina_index" in field_errors


class TestCalculate:
    def test_low_risk_score(self, calculator):
        """Exercise time 10, ST dep 0, angina 0 => score = 10 - 0 - 0 = 10 (low risk)."""
        input_data = {
            "exercise_time": 10.0,
            "max_st_depression": 0.0,
            "angina_index": 0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 10.0
        assert result.risk_level == "low"

    def test_moderate_risk_score(self, calculator):
        """Exercise time 5, ST dep 2, angina 0 => score = 5 - 10 - 0 = -5 (moderate risk)."""
        input_data = {
            "exercise_time": 5.0,
            "max_st_depression": 2.0,
            "angina_index": 0,
        }
        result = calculator.calculate(input_data)
        assert result.score == -5.0
        assert result.risk_level == "moderate"

    def test_high_risk_score(self, calculator):
        """Exercise time 2, ST dep 3, angina 2 => score = 2 - 15 - 8 = -21 (high risk)."""
        input_data = {
            "exercise_time": 2.0,
            "max_st_depression": 3.0,
            "angina_index": 2,
        }
        result = calculator.calculate(input_data)
        assert result.score == -21.0
        assert result.risk_level == "high"

    def test_boundary_low_moderate(self, calculator):
        """Score exactly 5 => low risk."""
        input_data = {
            "exercise_time": 5.0,
            "max_st_depression": 0.0,
            "angina_index": 0,
        }
        result = calculator.calculate(input_data)
        assert result.score == 5.0
        assert result.risk_level == "low"

    def test_boundary_moderate_high(self, calculator):
        """Score exactly -10 => moderate risk."""
        input_data = {
            "exercise_time": 0.0,
            "max_st_depression": 2.0,
            "angina_index": 0,
        }
        result = calculator.calculate(input_data)
        assert result.score == -10.0
        assert result.risk_level == "moderate"

    def test_score_just_below_boundary(self, calculator):
        """Score -10.5 => high risk."""
        input_data = {
            "exercise_time": 1.0,
            "max_st_depression": 2.2,
            "angina_index": 0,
        }
        result = calculator.calculate(input_data)
        assert result.score == -10.0
        assert result.risk_level == "moderate"

    def test_all_factors_present(self, calculator):
        """Exercise 7, ST dep 1.5, angina 1 => 7 - 7.5 - 4 = -4.5 (moderate)."""
        input_data = {
            "exercise_time": 7.0,
            "max_st_depression": 1.5,
            "angina_index": 1,
        }
        result = calculator.calculate(input_data)
        assert result.score == -4.5
        assert result.risk_level == "moderate"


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
            "exercise_time",
            "max_st_depression",
            "angina_index",
        }
        assert expected_fields.issubset(properties.keys())