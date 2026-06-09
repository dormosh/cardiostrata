"""Tests for SCORE2-Diabetes risk calculator."""

import pytest
from pydantic import ValidationError
from cardioriskmcp.calculators.score2_diabetes import Score2DiabetesCalculator, Score2DiabetesInput
from cardioriskmcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return Score2DiabetesCalculator()


class TestInputModel:
    """Tests for the Score2DiabetesInput Pydantic model directly."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 60,
            "sex": "male",
            "diabetes": True,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "hba1c": 50,
            "egfr": 90,
            "age_diabetes_diagnosis": 60,
            "region": "low",
        }
        if overrides:
            data.update(overrides)
        return data

    def test_valid_diabetic_input(self):
        result = Score2DiabetesInput.model_validate(self._valid_data())
        assert result.age == 60
        assert result.hba1c == 50
        assert result.region == "low"

    def test_valid_non_diabetic_input(self):
        data = self._valid_data({"diabetes": False, "age_diabetes_diagnosis": None})
        result = Score2DiabetesInput.model_validate(data)
        assert result.diabetes is False
        assert result.age_diabetes_diagnosis is None

    def test_sex_normalization(self):
        assert Score2DiabetesInput.model_validate(self._valid_data({"sex": "FEMALE"})).sex == "female"

    def test_region_normalization(self):
        assert Score2DiabetesInput.model_validate(self._valid_data({"region": "Very High"})).region == "very_high"

    def test_age_diabetes_diagnosis_required_when_diabetic(self):
        data = self._valid_data({"age_diabetes_diagnosis": None})
        with pytest.raises(ValidationError):
            Score2DiabetesInput.model_validate(data)

    def test_age_out_of_range(self):
        with pytest.raises(ValidationError):
            Score2DiabetesInput.model_validate(self._valid_data({"age": 15}))

    def test_age_upper_bound(self):
        with pytest.raises(ValidationError):
            Score2DiabetesInput.model_validate(self._valid_data({"age": 70}))


class TestCalculate:
    """Tests for SCORE2-Diabetes score calculation."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 60,
            "sex": "male",
            "diabetes": True,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "hba1c": 50,
            "egfr": 90,
            "age_diabetes_diagnosis": 60,
            "region": "low",
        }
        if overrides:
            data.update(overrides)
        return data

    def test_implementation_example(self, calculator):
        """Test the example provided in the R implementation."""
        result = calculator.calculate(self._valid_data())
        assert round(result.score, 1) == 8.4
        assert result.risk_level == "moderate"

    def test_female_example(self, calculator):
        result = calculator.calculate(self._valid_data({"sex": "female"}))
        assert result.score > 0

    def test_non_diabetic_patient(self, calculator):
        result = calculator.calculate(self._valid_data({
            "diabetes": False, "age_diabetes_diagnosis": None,
        }))
        assert result.score > 0

    def test_risk_increases_with_region_severity(self, calculator):
        base = self._valid_data()
        scores = []
        for region in ["low", "moderate", "high", "very_high"]:
            result = calculator.calculate({**base, "region": region})
            scores.append(result.score)
        for i in range(len(scores) - 1):
            assert scores[i + 1] >= scores[i]

    def test_smoking_impact(self, calculator):
        base = self._valid_data()
        non_smoker = calculator.calculate(base)
        smoker = calculator.calculate({**base, "smoking": True})
        assert smoker.score > non_smoker.score