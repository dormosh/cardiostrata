"""Tests for Framingham Hard CHD score calculator."""

import math
import pytest
from pydantic import ValidationError
from cardiomcp.calculators.framingham_hard_chd import (
    FraminghamHardCHDCalculator,
    FraminghamHardCHDInput,
    _FRAMINGHAM_COEFFICIENTS,
)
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


def _compute_expected_risk(sex: str, age: int, tc: float, hdl: float,
                           sbp: float, bp_treated: bool, smoker: bool) -> float:
    """Manually compute expected Framingham risk using the formula."""
    c = _FRAMINGHAM_COEFFICIENTS[sex]
    ln_age = math.log(age)
    ln_tc = math.log(tc)
    ln_hdl = math.log(hdl)
    ln_sbp = math.log(sbp)
    bp_val = 1 if bp_treated else 0
    smoke_val = 1 if smoker else 0

    # Age cap for smoker interaction
    age_cap = 70 if sex == "male" else 78
    ln_age_for_smoker = math.log(min(age, age_cap)) if smoker else ln_age

    L = (
        c["ln_age"] * ln_age
        + c["ln_tc"] * ln_tc
        + c["ln_hdl"] * ln_hdl
        + c["ln_sbp"] * ln_sbp
        + c["bp_treated"] * bp_val
        + c["smoker"] * smoke_val
        + c["ln_age_ln_tc"] * ln_age * ln_tc
        + c["ln_age_smoker"] * ln_age_for_smoker * smoke_val
        + c["intercept"]
    )

    if sex == "male":
        L += c["ln_age_ln_age"] * ln_age * ln_age

    baseline = c["baseline_survival"]
    risk = 1.0 - baseline ** math.exp(L)
    return max(0.0, min(1.0, risk)) * 100.0


class TestCalculate:
    def test_male_low_risk(self, calculator):
        # 42yo male, non-smoker, low cholesterol, high HDL, low BP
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
        expected = _compute_expected_risk("male", 42, 150, 65, 110, False, False)
        assert abs(result.score - round(expected, 2)) < 0.01
        assert result.risk_level == "low"
        assert "risk_percent" in result.metadata
        assert "risk_probability" in result.metadata
        assert "linear_predictor" in result.metadata

    def test_male_high_risk_scenario(self, calculator):
        # 67yo male, smoker, high cholesterol, low HDL, high BP on meds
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
        expected = _compute_expected_risk("male", 67, 250, 30, 170, True, True)
        assert abs(result.score - round(expected, 2)) < 0.01
        assert result.risk_level in ("moderate", "high")

    def test_female_low_risk(self, calculator):
        # 42yo female, non-smoker, low cholesterol, high HDL, low BP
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
        expected = _compute_expected_risk("female", 42, 150, 65, 110, False, False)
        assert abs(result.score - round(expected, 2)) < 0.01
        assert result.risk_level == "low"

    def test_female_high_risk_scenario(self, calculator):
        # 77yo female, smoker, high cholesterol, low HDL, high BP on meds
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
        expected = _compute_expected_risk("female", 77, 300, 30, 170, True, True)
        assert abs(result.score - round(expected, 2)) < 0.01
        assert result.risk_level in ("moderate", "high")

    def test_male_age_cap_for_smoker(self, calculator):
        """Verify that age > 70 for men caps ln(Age) in smoker interaction."""
        # Test with age 72 (above cap of 70)
        input_data = {
            "age": 72,
            "sex": "male",
            "smoker": True,
            "total_cholesterol": 200,
            "hdl_cholesterol": 45,
            "systolic_bp": 130,
            "bp_medication": False,
        }
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("male", 72, 200, 45, 130, False, True)
        assert abs(result.score - round(expected, 2)) < 0.01

    def test_female_age_cap_for_smoker(self, calculator):
        """Verify that age > 78 for women caps ln(Age) in smoker interaction."""
        # Test with age 79 (above cap of 78)
        input_data = {
            "age": 79,
            "sex": "female",
            "smoker": True,
            "total_cholesterol": 200,
            "hdl_cholesterol": 45,
            "systolic_bp": 130,
            "bp_medication": False,
        }
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("female", 79, 200, 45, 130, False, True)
        assert abs(result.score - round(expected, 2)) < 0.01

    def test_risk_level_thresholds(self, calculator):
        """Verify risk level thresholds: low < 10%, moderate 10-20%, high >= 20%."""
        # Young male, low risk profile -> should be low
        input_data = {
            "age": 25,
            "sex": "male",
            "smoker": False,
            "total_cholesterol": 150,
            "hdl_cholesterol": 60,
            "systolic_bp": 110,
            "bp_medication": False,
        }
        result = calculator.calculate(input_data)
        assert result.risk_level == "low"
        assert result.score < 10.0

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
        assert "risk_percent" in metadata
        assert "risk_probability" in metadata
        assert "linear_predictor" in metadata
        assert "age" in metadata
        assert "sex" in metadata
        assert "smoker" in metadata
        assert "total_cholesterol" in metadata
        assert "hdl_cholesterol" in metadata
        assert "systolic_bp" in metadata
        assert "bp_medication" in metadata

    def test_score_is_probability_percentage(self, calculator):
        """Score should be a percentage value between 0 and 100."""
        input_data = {
            "age": 55,
            "sex": "female",
            "smoker": False,
            "total_cholesterol": 180,
            "hdl_cholesterol": 55,
            "systolic_bp": 120,
            "bp_medication": False,
        }
        result = calculator.calculate(input_data)
        assert 0 <= result.score <= 100
        assert abs(result.metadata["risk_percent"] - result.score) < 0.01
        assert abs(result.metadata["risk_probability"] - result.score / 100) < 0.001