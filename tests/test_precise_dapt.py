"""Tests for PRECISE-DAPT Score calculator."""

import pytest
from typing import Any
from pydantic import ValidationError
from cardiomcp.calculators.precise_dapt import PreciseDaptCalculator, PreciseDaptInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return PreciseDaptCalculator()


def _base_input(**overrides: Any) -> dict:
    """Return a base valid input with optional overrides."""
    base = {
        "age": 50,
        "hemoglobin": 14.0,
        "wbc_count": 7.0,
        "creatinine_clearance": 100.0,
        "prior_spontaneous_bleeding": False,
    }
    base.update(overrides)
    return base


class TestPreciseDaptCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "precise_dapt"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


class TestInputModel:
    """Tests for the PreciseDaptInput Pydantic model directly."""

    def test_valid_input(self):
        data = _base_input()
        result = PreciseDaptInput.model_validate(data)
        assert result.age == 50
        assert result.hemoglobin == 14.0
        assert result.prior_spontaneous_bleeding is False

    def test_invalid_age_too_low(self):
        data = _base_input(age=15)
        with pytest.raises(ValidationError):
            PreciseDaptInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = _base_input(age=100)
        with pytest.raises(ValidationError):
            PreciseDaptInput.model_validate(data)

    def test_missing_required_field(self):
        data = _base_input()
        del data["age"]
        with pytest.raises(ValidationError) as exc_info:
            PreciseDaptInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors


class TestCalculate:
    def test_minimal_score(self, calculator):
        """Age 20, Hb >= 13, WBC < 10, CrCl >= 90, no prior bleeding => 0 + 0 + 0 + 0 + 0 = 0."""
        input_data = _base_input(
            age=20,
            hemoglobin=14.0,
            wbc_count=5.0,
            creatinine_clearance=100.0,
            prior_spontaneous_bleeding=False,
        )
        result = calculator.calculate(input_data)
        assert result.score == 0
        assert result.risk_level == "non_high_bleeding_risk"

    def test_age_points(self, calculator):
        """Age 50 => 30 age points (capped at 30). Hb>=13, WBC<10, CrCl>=90 => 30."""
        input_data = _base_input(
            age=50,
            hemoglobin=14.0,
            wbc_count=5.0,
            creatinine_clearance=100.0,
            prior_spontaneous_bleeding=False,
        )
        result = calculator.calculate(input_data)
        assert result.score == 30
        assert result.risk_level == "high_bleeding_risk"

    def test_age_points_below_cap(self, calculator):
        """Age 40 => 20 age points. Rest 0 => 20."""
        input_data = _base_input(
            age=40,
            hemoglobin=14.0,
            wbc_count=5.0,
            creatinine_clearance=100.0,
            prior_spontaneous_bleeding=False,
        )
        result = calculator.calculate(input_data)
        assert result.score == 20
        assert result.risk_level == "non_high_bleeding_risk"

    def test_low_hemoglobin(self, calculator):
        """Age 20, Hb < 10 => 0 + 15 = 15."""
        input_data = _base_input(
            age=20,
            hemoglobin=9.0,
            wbc_count=5.0,
            creatinine_clearance=100.0,
            prior_spontaneous_bleeding=False,
        )
        result = calculator.calculate(input_data)
        assert result.score == 15
        assert result.risk_level == "non_high_bleeding_risk"

    def test_hemoglobin_tiers(self, calculator):
        """Test all hemoglobin tiers."""
        # Hb < 10 => +15
        result = calculator.calculate(_base_input(age=20, hemoglobin=9.5, wbc_count=5.0, creatinine_clearance=100.0))
        assert result.score == 15
        # Hb < 11 => +12
        result = calculator.calculate(_base_input(age=20, hemoglobin=10.5, wbc_count=5.0, creatinine_clearance=100.0))
        assert result.score == 12
        # Hb < 12 => +9
        result = calculator.calculate(_base_input(age=20, hemoglobin=11.5, wbc_count=5.0, creatinine_clearance=100.0))
        assert result.score == 9
        # Hb < 13 => +6
        result = calculator.calculate(_base_input(age=20, hemoglobin=12.5, wbc_count=5.0, creatinine_clearance=100.0))
        assert result.score == 6
        # Hb >= 13 => +0
        result = calculator.calculate(_base_input(age=20, hemoglobin=13.5, wbc_count=5.0, creatinine_clearance=100.0))
        assert result.score == 0

    def test_wbc_tiers(self, calculator):
        """Test WBC tiers."""
        # WBC >= 20 => +15
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=21.0, creatinine_clearance=100.0))
        assert result.score == 15
        # WBC >= 15 => +10
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=16.0, creatinine_clearance=100.0))
        assert result.score == 10
        # WBC >= 10 => +5
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=12.0, creatinine_clearance=100.0))
        assert result.score == 5
        # WBC < 10 => +0
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=8.0, creatinine_clearance=100.0))
        assert result.score == 0

    def test_crcl_tiers(self, calculator):
        """Test CrCl tiers."""
        # CrCl < 30 => +25
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=20.0))
        assert result.score == 25
        # CrCl < 60 => +15
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=45.0))
        assert result.score == 15
        # CrCl < 90 => +10
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=75.0))
        assert result.score == 10
        # CrCl >= 90 => +0
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=100.0))
        assert result.score == 0

    def test_prior_bleeding(self, calculator):
        """Prior bleeding adds 26 points."""
        input_data = _base_input(
            age=20,
            hemoglobin=14.0,
            wbc_count=5.0,
            creatinine_clearance=100.0,
            prior_spontaneous_bleeding=True,
        )
        result = calculator.calculate(input_data)
        assert result.score == 26
        assert result.risk_level == "high_bleeding_risk"

    def test_high_risk_patient(self, calculator):
        """Age 65 (45 capped to 30) + Hb 9 (15) + WBC 22 (15) + CrCl 20 (25) + bleeding (26) = 111."""
        input_data = _base_input(
            age=65,
            hemoglobin=9.0,
            wbc_count=22.0,
            creatinine_clearance=20.0,
            prior_spontaneous_bleeding=True,
        )
        result = calculator.calculate(input_data)
        # age: min(max(65-20, 0), 30) = 30
        # hb < 10: 15
        # wbc >= 20: 15
        # crcl < 30: 25
        # prior bleeding: 26
        assert result.score == 111
        assert result.risk_level == "high_bleeding_risk"

    def test_exactly_threshold_25(self, calculator):
        """Age 25 (5) + Hb 10.5 (12) + WBC 5 (0) + CrCl 45 (15) + no bleeding = 32 => high."""
        input_data = _base_input(
            age=25,
            hemoglobin=10.5,
            wbc_count=5.0,
            creatinine_clearance=45.0,
            prior_spontaneous_bleeding=False,
        )
        result = calculator.calculate(input_data)
        # age: 25-20 = 5
        # hb < 11: 12
        # wbc < 10: 0
        # crcl < 60: 15
        assert result.score == 32
        assert result.risk_level == "high_bleeding_risk"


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
            "hemoglobin",
            "wbc_count",
            "creatinine_clearance",
            "prior_spontaneous_bleeding",
        }
        assert expected_fields.issubset(properties.keys())