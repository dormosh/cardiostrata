"""Tests for SCORE2-OP coronary risk calculator for older persons."""

import math
import pytest
from pydantic import ValidationError
from cardioriskmcp.calculators.score2_op import Score2OPCalculator, Score2OPInput
from cardioriskmcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return Score2OPCalculator()


class TestInputModel:
    """Tests for the Score2OPInput Pydantic model directly."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        if overrides:
            data.update(overrides)
        return data

    def test_valid_input(self):
        result = Score2OPInput.model_validate(self._valid_data())
        assert result.age == 75
        assert result.sex == "male"
        assert result.diabetes is False
        assert result.smoking is False

    def test_valid_input_diabetic_smoker(self):
        data = self._valid_data({"diabetes": True, "smoking": True})
        result = Score2OPInput.model_validate(data)
        assert result.diabetes is True
        assert result.smoking is True

    def test_sex_normalization(self):
        assert Score2OPInput.model_validate(self._valid_data({"sex": "MALE"})).sex == "male"
        assert Score2OPInput.model_validate(self._valid_data({"sex": "Female"})).sex == "female"
        assert Score2OPInput.model_validate(self._valid_data({"sex": "m"})).sex == "male"
        assert Score2OPInput.model_validate(self._valid_data({"sex": "f"})).sex == "female"

    def test_invalid_sex(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"sex": "other"}))

    def test_region_normalization(self):
        assert Score2OPInput.model_validate(self._valid_data({"region": "MODERATE"})).region == "moderate"
        assert Score2OPInput.model_validate(self._valid_data({"region": "Low"})).region == "low"
        assert Score2OPInput.model_validate(self._valid_data({"region": "very-high"})).region == "very_high"

    def test_invalid_region(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"region": "extreme"}))

    def test_age_too_low(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"age": 69}))

    def test_age_too_high(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"age": 101}))

    def test_age_boundary_min(self):
        assert Score2OPInput.model_validate(self._valid_data({"age": 70})).age == 70

    def test_hdl_cholesterol_required(self):
        data = self._valid_data()
        del data["hdl_cholesterol"]
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_hdl_below_min(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"hdl_cholesterol": 0.05}))

    def test_hdl_above_max(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"hdl_cholesterol": 5.5}))

    def test_diabetes_required(self):
        data = self._valid_data()
        del data["diabetes"]
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_sbp_below_min(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"sbp": 59}))


class TestCalculate:
    """Tests for SCORE2-OP score calculation."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        if overrides:
            data.update(overrides)
        return data

    def test_male_moderate_risk(self, calculator):
        input_data = self._valid_data({"smoking": True, "total_cholesterol": 6.3, "hdl_cholesterol": 1.4})
        result = calculator.calculate(input_data)
        assert isinstance(result, CalculatorResult)
        assert result.score > 0
        assert result.risk_level in ("low to moderate", "high", "very high")

    def test_female_low_risk(self, calculator):
        input_data = self._valid_data({
            "age": 72, "sex": "female", "smoking": False, "sbp": 130,
            "total_cholesterol": 5.0, "hdl_cholesterol": 1.5, "region": "low",
        })
        result = calculator.calculate(input_data)
        assert result.score >= 0

    def test_male_high_risk(self, calculator):
        input_data = self._valid_data({
            "age": 85, "diabetes": True, "smoking": True, "sbp": 160,
            "total_cholesterol": 7.5, "hdl_cholesterol": 0.9, "region": "very_high",
        })
        result = calculator.calculate(input_data)
        assert result.score > 0

    def test_all_regions(self, calculator):
        for region in ["low", "moderate", "high", "very_high"]:
            result = calculator.calculate(self._valid_data({"region": region}))
            assert result.score >= 0

    def test_smoking_increases_risk(self, calculator):
        assert calculator.calculate(self._valid_data({"smoking": True})).score > calculator.calculate(self._valid_data()).score

    def test_diabetes_increases_risk(self, calculator):
        assert calculator.calculate(self._valid_data({"diabetes": True})).score > calculator.calculate(self._valid_data()).score

    def test_higher_age_increases_risk(self, calculator):
        assert calculator.calculate(self._valid_data({"age": 85})).score >= calculator.calculate(self._valid_data({"age": 72})).score

    def test_higher_sbp_increases_risk(self, calculator):
        assert calculator.calculate(self._valid_data({"sbp": 160})).score >= calculator.calculate(self._valid_data({"sbp": 120})).score

    def test_higher_hdl_decreases_risk(self, calculator):
        assert calculator.calculate(self._valid_data({"hdl_cholesterol": 1.8})).score <= calculator.calculate(self._valid_data({"hdl_cholesterol": 0.9})).score

    def test_boundary_age_70(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 70, "sbp": 120, "total_cholesterol": 5.0, "region": "low",
        }))
        assert result.score >= 0

    def test_risk_category_low_to_moderate(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 70, "sex": "female", "sbp": 120,
            "total_cholesterol": 4.5, "hdl_cholesterol": 1.5, "region": "low",
        }))
        assert result.score < 7.5
        assert result.risk_level == "low to moderate"

    def test_risk_category_high(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 85, "diabetes": True, "smoking": True, "sbp": 160,
            "total_cholesterol": 7.0, "hdl_cholesterol": 1.0, "region": "very_high",
        }))
        assert result.risk_level in ("high", "very high")


class TestReferenceVerification:
    """Manual verification against reference implementation."""

    def test_reference_male_moderate(self):
        """Verify male, moderate region calculation."""
        cage = 75 - 73  # = 2
        csbp = 140 - 150  # = -10
        ctchol = 6.3 - 6  # = 0.3
        chdl = 1.4 - 1.4  # = 0
        diabetes, smoking = 0, 1

        x = (
            0.0634 * cage + 0.4245 * diabetes + 0.3524 * smoking + 0.0094 * csbp
            + 0.0850 * ctchol + (-0.3564) * chdl
            + (-0.0174) * diabetes * cage + (-0.0247) * smoking * cage
            + (-0.0005) * csbp * cage + 0.0073 * ctchol * cage + 0.0091 * chdl * cage
        )

        uncalibrated_risk = 1.0 - (0.7576 ** math.exp(x - 0.0929))
        ln_term = math.log(-math.log(1.0 - uncalibrated_risk))
        calibrated_risk_percent = (1.0 - math.exp(-math.exp(0.01 + 1.25 * ln_term))) * 100.0

        result = Score2OPCalculator().calculate({
            "age": 75, "sex": "male", "diabetes": False, "smoking": True,
            "sbp": 140, "total_cholesterol": 6.3, "hdl_cholesterol": 1.4, "region": "moderate",
        })
        assert abs(result.score - calibrated_risk_percent) < 0.1

    def test_reference_female_low(self):
        """Verify female, low region calculation."""
        cage = 72 - 73
        csbp = 130 - 150
        ctchol = 5.0 - 6
        chdl = 1.5 - 1.4
        diabetes, smoking = 0, 0

        x = (
            0.0789 * cage + 0.6010 * diabetes + 0.4921 * smoking + 0.0102 * csbp
            + 0.0605 * ctchol + (-0.3040) * chdl
            + (-0.0107) * diabetes * cage + (-0.0255) * smoking * cage
            + (-0.0004) * csbp * cage + (-0.0009) * ctchol * cage + 0.0154 * chdl * cage
        )

        uncalibrated_risk = 1.0 - (0.8082 ** math.exp(x - 0.2290))
        ln_term = math.log(-math.log(1.0 - uncalibrated_risk))
        calibrated_risk_percent = (1.0 - math.exp(-math.exp(-0.52 + 1.01 * ln_term))) * 100.0

        result = Score2OPCalculator().calculate({
            "age": 72, "sex": "female", "diabetes": False, "smoking": False,
            "sbp": 130, "total_cholesterol": 5.0, "hdl_cholesterol": 1.5, "region": "low",
        })
        assert abs(result.score - calibrated_risk_percent) < 0.1

    def test_reference_diabetic_male_high(self):
        """Verify diabetic male in high risk region."""
        cage = 80 - 73
        csbp = 155 - 150
        ctchol = 5.8 - 6
        chdl = 1.1 - 1.4
        diabetes, smoking = 1, 0

        x = (
            0.0634 * cage + 0.4245 * diabetes + 0.3524 * smoking + 0.0094 * csbp
            + 0.0850 * ctchol + (-0.3564) * chdl
            + (-0.0174) * diabetes * cage + (-0.0247) * smoking * cage
            + (-0.0005) * csbp * cage + 0.0073 * ctchol * cage + 0.0091 * chdl * cage
        )

        uncalibrated_risk = 1.0 - (0.7576 ** math.exp(x - 0.0929))
        ln_term = math.log(-math.log(1.0 - uncalibrated_risk))
        calibrated_risk_percent = (1.0 - math.exp(-math.exp(0.08 + 1.15 * ln_term))) * 100.0

        result = Score2OPCalculator().calculate({
            "age": 80, "sex": "male", "diabetes": True, "smoking": False,
            "sbp": 155, "total_cholesterol": 5.8, "hdl_cholesterol": 1.1, "region": "high",
        })
        assert abs(result.score - calibrated_risk_percent) < 0.1