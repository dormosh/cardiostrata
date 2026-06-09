"""Tests for SCORE2 coronary risk calculator."""

import math
import pytest
from pydantic import ValidationError
from cardioriskmcp.calculators.score2 import Score2Calculator, Score2Input
from cardioriskmcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return Score2Calculator()


class TestInputModel:
    """Tests for the Score2Input Pydantic model directly."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 50,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        if overrides:
            data.update(overrides)
        return data

    def test_valid_input(self):
        result = Score2Input.model_validate(self._valid_data())
        assert result.age == 50
        assert result.sex == "male"
        assert result.smoking is False
        assert result.sbp == 130
        assert result.total_cholesterol == 5.5
        assert result.hdl_cholesterol == 1.3
        assert result.region == "moderate"

    def test_sex_normalization(self):
        result = Score2Input.model_validate(self._valid_data({"sex": "MALE"}))
        assert result.sex == "male"

        result = Score2Input.model_validate(self._valid_data({"sex": "Female"}))
        assert result.sex == "female"

    def test_invalid_sex(self):
        with pytest.raises(ValidationError):
            Score2Input.model_validate(self._valid_data({"sex": "other"}))

    def test_region_normalization(self):
        result = Score2Input.model_validate(self._valid_data({"region": "MODERATE"}))
        assert result.region == "moderate"

        result = Score2Input.model_validate(self._valid_data({"region": "Low"}))
        assert result.region == "low"

    def test_invalid_region(self):
        with pytest.raises(ValidationError):
            Score2Input.model_validate(self._valid_data({"region": "extreme"}))

    def test_age_too_low(self):
        with pytest.raises(ValidationError):
            Score2Input.model_validate(self._valid_data({"age": 39}))

    def test_age_too_high(self):
        with pytest.raises(ValidationError):
            Score2Input.model_validate(self._valid_data({"age": 70}))

    def test_age_boundary_min(self):
        result = Score2Input.model_validate(self._valid_data({"age": 40}))
        assert result.age == 40

    def test_age_boundary_max(self):
        result = Score2Input.model_validate(self._valid_data({"age": 69}))
        assert result.age == 69


class TestCalculate:
    """Tests for SCORE2 score calculation."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 50,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        if overrides:
            data.update(overrides)
        return data

    def test_male_moderate_risk_example(self, calculator):
        """Test the example from the Python reference implementation."""
        input_data = self._valid_data({
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
        })
        result = calculator.calculate(input_data)
        assert isinstance(result, CalculatorResult)
        assert result.score > 0
        assert result.risk_level in ("low", "moderate", "high")

    def test_female_low_risk(self, calculator):
        input_data = self._valid_data({
            "age": 45,
            "sex": "female",
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.5,
            "region": "low",
        })
        result = calculator.calculate(input_data)
        assert result.score >= 0

    def test_male_high_risk(self, calculator):
        input_data = self._valid_data({
            "age": 65,
            "smoking": True,
            "sbp": 160,
            "total_cholesterol": 7.5,
            "hdl_cholesterol": 0.9,
            "region": "high",
        })
        result = calculator.calculate(input_data)
        assert result.score > 0

    def test_risk_score_non_negative(self, calculator):
        result = calculator.calculate(self._valid_data())
        assert 0 <= result.score <= 100

    def test_all_regions(self, calculator):
        """Test all four regions produce valid scores."""
        for region in ["low", "moderate", "high", "very_high"]:
            result = calculator.calculate(self._valid_data({"region": region}))
            assert result.score >= 0

    def test_smoking_increases_risk(self, calculator):
        non_smoker = self._valid_data()
        smoker = self._valid_data({"smoking": True})
        assert calculator.calculate(smoker).score > calculator.calculate(non_smoker).score

    def test_higher_age_increases_risk(self, calculator):
        young = self._valid_data({"age": 45})
        older = self._valid_data({"age": 65})
        assert calculator.calculate(older).score >= calculator.calculate(young).score

    def test_higher_sbp_increases_risk(self, calculator):
        low = self._valid_data({"sbp": 120})
        high = self._valid_data({"sbp": 160})
        assert calculator.calculate(high).score >= calculator.calculate(low).score

    def test_higher_hdl_decreases_risk(self, calculator):
        low_hdl = self._valid_data({"hdl_cholesterol": 0.9})
        high_hdl = self._valid_data({"hdl_cholesterol": 1.8})
        assert calculator.calculate(high_hdl).score <= calculator.calculate(low_hdl).score

    def test_boundary_age_40(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 40, "sbp": 120, "total_cholesterol": 5.0, "region": "low",
        }))
        assert result.score >= 0

    def test_boundary_age_69(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 69, "sbp": 120, "total_cholesterol": 5.0, "region": "low",
        }))
        assert result.score >= 0


class TestReferenceVerification:
    """Manual verification against reference implementation."""

    def test_reference_example_manual_calculation(self):
        """Manually verify the reference example calculation."""
        c = {
            "age": 0.3742,
            "smoking": 0.6012,
            "sbp": 0.2777,
            "tchol": 0.1458,
            "hdl": -0.2698,
            "age_smoking": -0.0755,
            "age_sbp": -0.0255,
            "age_tchol": -0.0281,
            "age_hdl": 0.0426,
            "baseline_survival": 0.9605,
        }

        cage = (50 - 60) / 5  # = -2.0
        csbp = (140 - 120) / 20  # = 1.0
        ctchol = (6.3 - 6) / 1  # = 0.3
        chdl = (1.4 - 1.3) / 0.5  # = 0.2
        smoke = 1

        lp = (
            c["age"] * cage
            + c["smoking"] * smoke
            + c["sbp"] * csbp
            + c["tchol"] * ctchol
            + c["hdl"] * chdl
            + c["age_smoking"] * cage * smoke
            + c["age_sbp"] * cage * csbp
            + c["age_tchol"] * cage * ctchol
            + c["age_hdl"] * cage * chdl
        )

        baseline_survival = c["baseline_survival"]
        uncalibrated_risk = 1 - (baseline_survival ** math.exp(lp))

        scales = {"scale1": -0.1565, "scale2": 0.8009}  # moderate, male
        recalibrated_lp = (
            scales["scale1"]
            + scales["scale2"] * math.log(-math.log(1 - uncalibrated_risk))
        )
        recalibrated_risk = 1 - math.exp(-math.exp(recalibrated_lp))

        calculator = Score2Calculator()
        result = calculator.calculate({
            "age": 50,
            "sex": "male",
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
            "region": "moderate",
        })

        assert abs(result.score - recalibrated_risk * 100) < 0.01