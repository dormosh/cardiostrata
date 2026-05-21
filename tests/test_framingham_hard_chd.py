"""Tests for Framingham Hard CHD score calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.framingham_hard_chd import FraminghamHardCHDCalculator, FraminghamHardCHDInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return FraminghamHardCHDCalculator()


class TestFraminghamHardCHDCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "framingham_hard_chd"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


class TestInputModel:
    """Tests for the FraminghamHardCHDInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "age": 45,
            "sex": "male",
            "smoker": True,
            "total_cholesterol": 200,
            "hdl_cholesterol": 45,
            "systolic_bp": 130,
            "bp_medication": False,
        }
        result = FraminghamHardCHDInput.model_validate(data)
        assert result.age == 45
        assert result.sex == "male"
        assert result.smoker is True
        assert result.total_cholesterol == 200
        assert result.hdl_cholesterol == 45
        assert result.systolic_bp == 130
        assert result.bp_medication is False

    def test_sex_normalization(self):
        data = {
            "age": 45,
            "sex": "M",
            "smoker": True,
            "total_cholesterol": 200,
            "hdl_cholesterol": 45,
            "systolic_bp": 130,
            "bp_medication": False,
        }
        result = FraminghamHardCHDInput.model_validate(data)
        assert result.sex == "male"

        data["sex"] = "f"
        result = FraminghamHardCHDInput.model_validate(data)
        assert result.sex == "female"

    def test_invalid_age_too_low(self):
        data = {
            "age": 19,
            "sex": "male",
            "smoker": True,
            "total_cholesterol": 200,
            "hdl_cholesterol": 45,
            "systolic_bp": 130,
            "bp_medication": False,
        }
        with pytest.raises(ValidationError):
            FraminghamHardCHDInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = {
            "age": 80,
            "sex": "male",
            "smoker": True,
            "total_cholesterol": 200,
            "hdl_cholesterol": 45,
            "systolic_bp": 130,
            "bp_medication": False,
        }
        with pytest.raises(ValidationError):
            FraminghamHardCHDInput.model_validate(data)


class TestCalculate:
    def test_male_low_risk(self, calculator):
        # Age 40-44: 0 pts
        # Chol < 160: 0 pts
        # Smoker False: 0 pts
        # HDL >= 60: -1 pt
        # SBP < 120, No Med: 0 pts
        # Total: -1
        input_data = {
            "age": 42,
            "sex": "male",
            "smoker": False,
            "total_cholesterol": 150,
            "hdl_cholesterol": 65,
            "systolic_bp": 110,
            "bp_medication": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == -1.0
        assert result.metadata["ten_year_risk_hard_chd"] == "< 1%"

    def test_male_high_risk_scenario(self, calculator):
        # Age 65-69: 11 pts
        # Chol 240-279: 2 pts (age 65-69)
        # Smoker True: 2 pts (age 65-69)
        # HDL 30: 2 pts
        # SBP 160, Med True: 3 pts
        # Total: 11 + 2 + 2 + 2 + 3 = 20
        input_data = {
            "age": 67,
            "sex": "male",
            "smoker": True,
            "total_cholesterol": 250,
            "hdl_cholesterol": 30,
            "systolic_bp": 170,
            "bp_medication": True,
        }
        result = calculator.calculate(input_data)
        assert result.score == 20.0
        assert result.metadata["ten_year_risk_hard_chd"] == ">= 30%"

    def test_female_low_risk(self, calculator):
        # Age 40-44: 0 pts
        # Chol < 160: 0 pts
        # Smoker False: 0 pts
        # HDL >= 60: -1 pt
        # SBP < 120, No Med: 0 pts
        # Total: -1
        input_data = {
            "age": 42,
            "sex": "female",
            "smoker": False,
            "total_cholesterol": 150,
            "hdl_cholesterol": 65,
            "systolic_bp": 110,
            "bp_medication": False,
        }
        result = calculator.calculate(input_data)
        assert result.score == -1.0
        assert result.metadata["ten_year_risk_hard_chd"] == "< 1%"

    def test_female_high_risk_scenario(self, calculator):
        # Age 75+: 16 pts
        # Chol 280+: 2 pts (age 75+)
        # Smoker True: 1 pt (age 75+)
        # HDL 30: 2 pts
        # SBP 160, Med True: 6 pts
        # Total: 16 + 2 + 1 + 2 + 6 = 27
        input_data = {
            "age": 77,
            "sex": "female",
            "smoker": True,
            "total_cholesterol": 300,
            "hdl_cholesterol": 30,
            "systolic_bp": 170,
            "bp_medication": True,
        }
        result = calculator.calculate(input_data)
        assert result.score == 27.0
        assert result.metadata["ten_year_risk_hard_chd"] == ">= 30%"

    def test_metadata_completeness(self, calculator):
        input_data = {
            "age": 50,
            "sex": "male",
            "smoker": True,
            "total_cholesterol": 200,
            "hdl_cholesterol": 45,
            "systolic_bp": 130,
            "bp_medication": True,
        }
        result = calculator.calculate(input_data)
        metadata = result.metadata
        assert "total_points" in metadata
        assert "ten_year_risk_hard_chd" in metadata
        assert "age" in metadata
        assert "sex" in metadata
        assert "smoker" in metadata
        assert "total_cholesterol" in metadata
        assert "hdl_cholesterol" in metadata
        assert "systolic_bp" in metadata
        assert "bp_medication" in metadata