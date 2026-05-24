"""Tests for SCORE2-Diabetes risk calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.score2_diabetes import SCORE2DiabetesCalculator, Score2DiabetesInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return SCORE2DiabetesCalculator()


# =========================================================
# Calculator metadata
# =========================================================

class TestSCORE2DiabetesCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "score2_diabetes"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


# =========================================================
# Score2DiabetesInput model validation
# =========================================================

class TestScore2DiabetesInputModel:
    def test_valid_diabetic_input(self):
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
        result = Score2DiabetesInput.model_validate(data)
        assert result.age == 60
        assert result.sex == "male"
        assert result.diabetes is True
        assert result.smoking is False
        assert result.sbp == 140
        assert result.total_cholesterol == 5.5
        assert result.hdl_cholesterol == 1.3
        assert result.hba1c == 50
        assert result.egfr == 90
        assert result.age_diabetes_diagnosis == 60
        assert result.region == "low"

    def test_valid_non_diabetic_input(self):
        """Non-diabetic patient should not require age_diabetes_diagnosis."""
        data = {
            "age": 60,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "hba1c": 50,
            "egfr": 90,
            "age_diabetes_diagnosis": None,
            "region": "low",
        }
        result = Score2DiabetesInput.model_validate(data)
        assert result.diabetes is False
        assert result.age_diabetes_diagnosis is None

    def test_sex_normalization(self):
        data = {
            "age": 60,
            "sex": "FEMALE",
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
        result = Score2DiabetesInput.model_validate(data)
        assert result.sex == "female"

    def test_region_normalization(self):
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
            "region": "Very High",
        }
        result = Score2DiabetesInput.model_validate(data)
        assert result.region == "very_high"

    def test_age_diabetes_diagnosis_required_when_diabetic(self):
        """age_diabetes_diagnosis must be provided when diabetes is True."""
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
            "age_diabetes_diagnosis": None,
            "region": "low",
        }
        with pytest.raises(ValidationError):
            Score2DiabetesInput.model_validate(data)

    def test_age_out_of_range(self):
        data = {
            "age": 15,  # Too young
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
        with pytest.raises(ValidationError):
            Score2DiabetesInput.model_validate(data)

    def test_age_upper_bound(self):
        data = {
            "age": 70,  # Too old (max is 69)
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
        with pytest.raises(ValidationError):
            Score2DiabetesInput.model_validate(data)


# =========================================================
# Calculator output tests
# =========================================================

class TestCalculate:
    def test_implementation_example(self, calculator):
        """Test the example provided in the R implementation."""
        input_data = {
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

        result = calculator.calculate(input_data)

        assert isinstance(result, CalculatorResult)
        assert round(result.score, 1) == 8.4
        assert result.risk_level == "moderate"

    def test_female_example(self, calculator):
        """Test a female patient example."""
        input_data = {
            "age": 60,
            "sex": "female",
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

        result = calculator.calculate(input_data)
        assert isinstance(result, CalculatorResult)
        assert result.score > 0
        assert isinstance(result.risk_level, str)

    def test_non_diabetic_patient(self, calculator):
        """Test a patient without diabetes."""
        input_data = {
            "age": 60,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "hba1c": 50,
            "egfr": 90,
            "age_diabetes_diagnosis": None,
            "region": "low",
        }

        result = calculator.calculate(input_data)
        assert isinstance(result, CalculatorResult)
        assert result.score > 0

    def test_different_regions(self, calculator):
        """Test that risk increases with region severity."""
        input_data_base = {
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
        }

        regions = ["low", "moderate", "high", "very_high"]
        scores = []
        for region in regions:
            input_data = {**input_data_base, "region": region}
            result = calculator.calculate(input_data)
            scores.append(result.score)

        # Check that scores are non-decreasing with region severity
        for i in range(len(scores) - 1):
            assert scores[i + 1] >= scores[i]

    def test_smoking_impact(self, calculator):
        """Test that smoking increases risk."""
        input_data_base = {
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

        non_smoker_result = calculator.calculate(input_data_base)

        smoker_input = {**input_data_base, "smoking": True}
        smoker_result = calculator.calculate(smoker_input)

        assert smoker_result.score > non_smoker_result.score


# =========================================================
# Input schema tests
# =========================================================

class TestInputSchema:
    def test_schema_has_all_fields(self, calculator):
        schema = calculator.get_input_schema()
        properties = schema.get("properties", schema)
        expected_fields = [
            "age", "sex", "diabetes", "smoking", "sbp",
            "total_cholesterol", "hdl_cholesterol", "hba1c",
            "egfr", "age_diabetes_diagnosis", "region",
        ]
        for field in expected_fields:
            assert field in properties, f"Missing field: {field}"

    def test_schema_does_not_have_units_fields(self, calculator):
        """Units fields should not be present."""
        schema = calculator.get_input_schema()
        properties = schema.get("properties", schema)
        assert "cholesterol_units" not in properties
        assert "hba1c_units" not in properties


# =========================================================
# Risk level tests
# =========================================================

class TestGetRiskLevel:
    def test_low_risk(self, calculator):
        assert calculator._get_risk_level(3.0) == "low"

    def test_low_risk_boundary(self, calculator):
        assert calculator._get_risk_level(4.99) == "low"

    def test_moderate_risk(self, calculator):
        assert calculator._get_risk_level(5.0) == "moderate"

    def test_moderate_risk_boundary(self, calculator):
        assert calculator._get_risk_level(9.99) == "moderate"

    def test_high_risk(self, calculator):
        assert calculator._get_risk_level(10.0) == "high"

    def test_high_risk_boundary(self, calculator):
        assert calculator._get_risk_level(19.99) == "high"

    def test_very_high_risk(self, calculator):
        assert calculator._get_risk_level(20.0) == "very high"

    def test_very_high_risk_above_boundary(self, calculator):
        assert calculator._get_risk_level(35.0) == "very high"