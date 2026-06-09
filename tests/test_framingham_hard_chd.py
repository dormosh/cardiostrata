"""Tests for Framingham Hard CHD score calculator."""

import math
import pytest
from pydantic import ValidationError
from cardioriskmcp.calculators.framingham_hard_chd import (
    FraminghamHardCHDCalculator,
    FraminghamHardCHDInput,
    _FRAMINGHAM_COEFFICIENTS,
)
from cardioriskmcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return FraminghamHardCHDCalculator()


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


class TestInputModel:
    """Tests for the FraminghamHardCHDInput Pydantic model directly."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 45,
            "sex": "male",
            "smoker": True,
            "total_cholesterol": 200,
            "hdl_cholesterol": 45,
            "systolic_bp": 130,
            "bp_medication": False,
        }
        if overrides:
            data.update(overrides)
        return data

    def test_valid_input(self):
        result = FraminghamHardCHDInput.model_validate(self._valid_data())
        assert result.age == 45
        assert result.sex == "male"
        assert result.smoker is True

    def test_sex_normalization(self):
        assert FraminghamHardCHDInput.model_validate(self._valid_data({"sex": "M"})).sex == "male"
        assert FraminghamHardCHDInput.model_validate(self._valid_data({"sex": "f"})).sex == "female"

    def test_invalid_age_too_low(self):
        with pytest.raises(ValidationError):
            FraminghamHardCHDInput.model_validate(self._valid_data({"age": 19}))

    def test_invalid_age_too_high(self):
        with pytest.raises(ValidationError):
            FraminghamHardCHDInput.model_validate(self._valid_data({"age": 80}))


class TestCalculate:
    """Tests for Framingham Hard CHD score calculation."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 45,
            "sex": "male",
            "smoker": True,
            "total_cholesterol": 200,
            "hdl_cholesterol": 45,
            "systolic_bp": 130,
            "bp_medication": False,
        }
        if overrides:
            data.update(overrides)
        return data

    def test_male_low_risk(self, calculator):
        input_data = self._valid_data({
            "age": 42, "sex": "male", "smoker": False,
            "total_cholesterol": 150, "hdl_cholesterol": 65,
            "systolic_bp": 110, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("male", 42, 150, 65, 110, False, False)
        assert abs(result.score - round(expected, 2)) < 0.01
        assert result.risk_level == "low"

    def test_male_high_risk(self, calculator):
        input_data = self._valid_data({
            "age": 67, "smoker": True,
            "total_cholesterol": 250, "hdl_cholesterol": 30,
            "systolic_bp": 170, "bp_medication": True,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("male", 67, 250, 30, 170, True, True)
        assert abs(result.score - round(expected, 2)) < 0.01
        assert result.risk_level in ("moderate", "high")

    def test_female_low_risk(self, calculator):
        input_data = self._valid_data({
            "age": 42, "sex": "female", "smoker": False,
            "total_cholesterol": 150, "hdl_cholesterol": 65,
            "systolic_bp": 110, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("female", 42, 150, 65, 110, False, False)
        assert abs(result.score - round(expected, 2)) < 0.01
        assert result.risk_level == "low"

    def test_female_high_risk(self, calculator):
        input_data = self._valid_data({
            "age": 77, "sex": "female", "smoker": True,
            "total_cholesterol": 300, "hdl_cholesterol": 30,
            "systolic_bp": 170, "bp_medication": True,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("female", 77, 300, 30, 170, True, True)
        assert abs(result.score - round(expected, 2)) < 0.01
        assert result.risk_level in ("moderate", "high")

    def test_male_age_cap_for_smoker(self, calculator):
        """Age > 70 for men caps ln(Age) in smoker interaction."""
        input_data = self._valid_data({
            "age": 72, "smoker": True,
            "total_cholesterol": 200, "hdl_cholesterol": 45,
            "systolic_bp": 130, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("male", 72, 200, 45, 130, False, True)
        assert abs(result.score - round(expected, 2)) < 0.01

    def test_female_age_cap_for_smoker(self, calculator):
        """Age > 78 for women caps ln(Age) in smoker interaction."""
        input_data = self._valid_data({
            "age": 79, "sex": "female", "smoker": True,
            "total_cholesterol": 200, "hdl_cholesterol": 45,
            "systolic_bp": 130, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("female", 79, 200, 45, 130, False, True)
        assert abs(result.score - round(expected, 2)) < 0.01

    def test_risk_level_low(self, calculator):
        input_data = self._valid_data({
            "age": 25, "smoker": False,
            "total_cholesterol": 150, "hdl_cholesterol": 60,
            "systolic_bp": 110, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        assert result.risk_level == "low"
        assert result.score < 10.0

    def test_score_is_percentage(self, calculator):
        """Score should be a percentage between 0 and 100."""
        input_data = self._valid_data({
            "age": 55, "sex": "female", "smoker": False,
            "total_cholesterol": 180, "hdl_cholesterol": 55,
            "systolic_bp": 120, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        assert 0 <= result.score <= 100