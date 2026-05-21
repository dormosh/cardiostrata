"""Tests for SCORE2-OP coronary risk calculator for older persons."""

import json
import math
import pytest
from pydantic import ValidationError
from cardiomcp.calculators.score2_op import SCORE2OPCalculator, Score2OPInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return SCORE2OPCalculator()


# =========================================================
# Calculator metadata
# =========================================================


class TestSCORE2OPCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "score2_op"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


# =========================================================
# Score2OPInput model validation
# =========================================================


class TestInputModel:
    def test_valid_input(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "region_risk_level": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.age == 75
        assert result.sex == "male"
        assert result.smoker is False
        assert result.systolic_bp == 140
        assert result.total_cholesterol == 5.5
        assert result.region_risk_level == "moderate"

    def test_valid_input_with_hdl(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": True,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region_risk_level": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.age == 75
        assert result.sex == "male"
        assert result.smoker is True
        assert result.systolic_bp == 140
        assert result.total_cholesterol == 5.5
        assert result.hdl_cholesterol == 1.3
        assert result.region_risk_level == "moderate"

    def test_sex_normalization_male(self):
        data = {
            "age": 75,
            "sex": "MALE",
            "smoker": False,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "region_risk_level": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.sex == "male"

    def test_sex_normalization_female(self):
        data = {
            "age": 75,
            "sex": "Female",
            "smoker": False,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "region_risk_level": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.sex == "female"

    def test_sex_normalization_male_short(self):
        data = {
            "age": 75,
            "sex": "m",
            "smoker": False,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "region_risk_level": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.sex == "male"

    def test_sex_normalization_female_short(self):
        data = {
            "age": 75,
            "sex": "f",
            "smoker": False,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "region_risk_level": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.sex == "female"

    def test_invalid_sex(self):
        data = {
            "age": 75,
            "sex": "other",
            "smoker": False,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "region_risk_level": "moderate",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_region_normalization(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "region_risk_level": "MODERATE",
        }
        result = Score2OPInput.model_validate(data)
        assert result.region_risk_level == "moderate"

    def test_region_case_insensitive(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "region_risk_level": "Low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.region_risk_level == "low"

    def test_region_hyphen_normalization(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "region_risk_level": "very-high",
        }
        result = Score2OPInput.model_validate(data)
        assert result.region_risk_level == "very_high"

    def test_invalid_region(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "region_risk_level": "extreme",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_age_boundary_min(self):
        """Age 70 is the minimum valid age."""
        data = {
            "age": 70,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 5.0,
            "region_risk_level": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.age == 70

    def test_age_below_minimum(self):
        """Age below 70 should raise validation error."""
        data = {
            "age": 69,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 5.0,
            "region_risk_level": "low",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_systolic_bp_boundary_min(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 60,
            "total_cholesterol": 5.0,
            "region_risk_level": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.systolic_bp == 60

    def test_systolic_bp_boundary_max(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 300,
            "total_cholesterol": 5.0,
            "region_risk_level": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.systolic_bp == 300

    def test_systolic_bp_below_min(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 59,
            "total_cholesterol": 5.0,
            "region_risk_level": "low",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_total_cholesterol_boundary_min(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 1.0,
            "region_risk_level": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.total_cholesterol == 1.0

    def test_total_cholesterol_boundary_max(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 20.0,
            "region_risk_level": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.total_cholesterol == 20.0

    def test_hdl_cholesterol_optional(self):
        """HDL cholesterol is optional."""
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 5.0,
            "region_risk_level": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.hdl_cholesterol is None

    def test_hdl_cholesterol_validation(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region_risk_level": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.hdl_cholesterol == 1.3

    def test_hdl_cholesterol_below_min(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 0.05,
            "region_risk_level": "low",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_hdl_cholesterol_above_max(self):
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 5.5,
            "region_risk_level": "low",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)


# =========================================================
# Calculator output tests
# =========================================================


class TestCalculate:
    def test_male_moderate_risk_example(self, calculator):
        """Test SCORE2-OP for a male patient in moderate risk region."""
        input_data = {
            "age": 75,
            "sex": "male",
            "smoker": True,
            "systolic_bp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
            "region_risk_level": "moderate",
        }
        result = calculator.calculate(input_data)

        assert isinstance(result, CalculatorResult)
        assert result.score > 0
        assert isinstance(result.risk_level, str)
        assert result.risk_level in ("Low-to-Moderate Risk", "High Risk", "Very High Risk")

        assert "risk_probability" in result.metadata
        assert "risk_percent" in result.metadata
        assert "linear_predictor" in result.metadata
        assert "non_hdl_cholesterol" in result.metadata

    def test_female_low_risk(self, calculator):
        """Female with low risk factors should have lower risk."""
        input_data = {
            "age": 72,
            "sex": "female",
            "smoker": False,
            "systolic_bp": 130,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.5,
            "region_risk_level": "low",
        }
        result = calculator.calculate(input_data)

        assert result.score >= 0
        assert result.risk_level in ("Low-to-Moderate Risk", "High Risk", "Very High Risk")
        assert result.metadata["sex"] == "female"
        assert result.metadata["region_risk_level"] == "low"

    def test_male_high_risk(self, calculator):
        """Male with high risk factors in very_high region."""
        input_data = {
            "age": 85,
            "sex": "male",
            "smoker": True,
            "systolic_bp": 160,
            "total_cholesterol": 7.5,
            "hdl_cholesterol": 0.9,
            "region_risk_level": "very_high",
        }
        result = calculator.calculate(input_data)

        assert result.score > 0
        assert result.metadata["smoker"] is True
        assert result.metadata["systolic_bp"] == 160

    def test_risk_percent_matches_probability(self, calculator):
        """risk_percent should equal risk_probability * 100."""
        input_data = {
            "age": 78,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.2,
            "region_risk_level": "moderate",
        }
        result = calculator.calculate(input_data)

        expected_percent = result.metadata["risk_probability"] * 100
        assert abs(result.score - expected_percent) < 0.01

    def test_all_regions_for_male(self, calculator):
        """Test all four regions for a male patient."""
        input_data_base = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
        }
        regions = ["low", "moderate", "high", "very_high"]
        scores = []
        for region in regions:
            input_data = {**input_data_base, "region_risk_level": region}
            result = calculator.calculate(input_data)
            scores.append(result.score)
            assert result.metadata["region_risk_level"] == region

        assert scores[0] >= 0
        assert scores[-1] >= 0

    def test_all_regions_for_female(self, calculator):
        """Test all four regions for a female patient."""
        input_data_base = {
            "age": 75,
            "sex": "female",
            "smoker": False,
            "systolic_bp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
        }
        regions = ["low", "moderate", "high", "very_high"]
        for region in regions:
            input_data = {**input_data_base, "region_risk_level": region}
            result = calculator.calculate(input_data)
            assert result.metadata["region_risk_level"] == region
            assert result.metadata["sex"] == "female"

    def test_smoking_increases_risk(self, calculator):
        """Smoking should increase risk compared to non-smoking."""
        non_smoker = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region_risk_level": "moderate",
        }
        smoker = {**non_smoker, "smoker": True}

        result_non_smoker = calculator.calculate(non_smoker)
        result_smoker = calculator.calculate(smoker)

        assert result_smoker.score > result_non_smoker.score

    def test_age_affects_linear_predictor(self, calculator):
        """Age affects the linear predictor through centered variables."""
        younger = {
            "age": 72,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region_risk_level": "moderate",
        }
        older = {**younger, "age": 85}

        result_younger = calculator.calculate(younger)
        result_older = calculator.calculate(older)

        # Age changes the linear predictor (age_c = (age - 60) / 5)
        assert result_older.metadata["linear_predictor"] != result_younger.metadata["linear_predictor"]
        assert result_older.metadata["age"] == 85
        assert result_younger.metadata["age"] == 72

    def test_higher_sbp_increases_risk(self, calculator):
        """Higher SBP should increase risk."""
        low_sbp = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region_risk_level": "moderate",
        }
        high_sbp = {**low_sbp, "systolic_bp": 160}

        result_low = calculator.calculate(low_sbp)
        result_high = calculator.calculate(high_sbp)

        assert result_high.score >= result_low.score

    def test_higher_hdl_decreases_risk(self, calculator):
        """Higher HDL should decrease risk (protective)."""
        low_hdl = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 0.9,
            "region_risk_level": "moderate",
        }
        high_hdl = {**low_hdl, "hdl_cholesterol": 1.8}

        result_low_hdl = calculator.calculate(low_hdl)
        result_high_hdl = calculator.calculate(high_hdl)

        assert result_high_hdl.score <= result_low_hdl.score

    def test_non_hdl_calculated_correctly(self, calculator):
        """Non-HDL cholesterol should be correctly calculated when HDL is provided."""
        input_data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 130,
            "total_cholesterol": 6.0,
            "hdl_cholesterol": 1.5,
            "region_risk_level": "moderate",
        }
        result = calculator.calculate(input_data)
        assert result.metadata["non_hdl_cholesterol"] == 4.5

    def test_non_hdl_equals_total_when_no_hdl(self, calculator):
        """Non-HDL should equal total cholesterol when HDL is not provided."""
        input_data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 130,
            "total_cholesterol": 5.5,
            "region_risk_level": "moderate",
        }
        result = calculator.calculate(input_data)
        assert result.metadata["non_hdl_cholesterol"] == 5.5

    def test_boundary_age_70(self, calculator):
        """Test with age exactly at boundary (70)."""
        input_data = {
            "age": 70,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region_risk_level": "low",
        }
        result = calculator.calculate(input_data)
        assert result.metadata["age"] == 70

    def test_risk_category_low_to_moderate(self, calculator):
        """Test that low risk produces 'Low-to-Moderate Risk' category."""
        input_data = {
            "age": 70,
            "sex": "female",
            "smoker": False,
            "systolic_bp": 120,
            "total_cholesterol": 4.5,
            "hdl_cholesterol": 1.5,
            "region_risk_level": "low",
        }
        result = calculator.calculate(input_data)
        assert result.score < 7.5
        assert result.risk_level == "Low-to-Moderate Risk"

    def test_risk_category_high(self, calculator):
        """Test that high risk produces 'High Risk' category."""
        input_data = {
            "age": 85,
            "sex": "male",
            "smoker": True,
            "systolic_bp": 160,
            "total_cholesterol": 7.0,
            "hdl_cholesterol": 1.0,
            "region_risk_level": "very_high",
        }
        result = calculator.calculate(input_data)
        assert result.risk_level in ("High Risk", "Very High Risk")


# =========================================================
# Input schema tests
# =========================================================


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
            "sex",
            "smoker",
            "systolic_bp",
            "total_cholesterol",
            "hdl_cholesterol",
            "region_risk_level",
        }
        assert expected_fields.issubset(properties.keys())

    def test_schema_has_required_fields(self, calculator):
        schema = calculator.get_input_schema()
        required = schema.get("required", [])
        expected_required = {
            "age",
            "sex",
            "smoker",
            "systolic_bp",
            "total_cholesterol",
            "region_risk_level",
        }
        assert expected_required.issubset(set(required))

    def test_schema_hdl_is_optional(self, calculator):
        schema = calculator.get_input_schema()
        required = schema.get("required", [])
        assert "hdl_cholesterol" not in required


# =========================================================
# Calculator registration tests
# =========================================================


class TestCalculatorRegistration:
    def test_calculator_is_registered(self):
        from cardiomcp.core.registry import _calculator_registry
        assert "score2_op" in _calculator_registry

    def test_get_input_model_returns_score2_op_input(self, calculator):
        model_class = calculator.get_input_model()
        assert model_class is Score2OPInput

    def test_input_model_validates_correctly(self, calculator):
        model_class = calculator.get_input_model()
        data = {
            "age": 75,
            "sex": "male",
            "smoker": False,
            "systolic_bp": 130,
            "total_cholesterol": 5.5,
            "region_risk_level": "moderate",
        }
        instance = model_class.model_validate(data)
        assert isinstance(instance, Score2OPInput)


# =========================================================
# Manual verification against reference implementation
# =========================================================


class TestReferenceVerification:
    def test_reference_example_manual_calculation(self):
        """Manually verify the reference example calculation."""
        # Reference: age=75, sex=male, smoking=True, sbp=140,
        #             total_cholesterol=6.3, hdl=1.4, region=moderate

        coeffs = {
            "alpha_smoker": 0.43770,
            "alpha_chol": 0.48458,
            "alpha_sbp": 0.53434,
            "beta_age": 0.50922,
            "beta_age_smoker": -0.05459,
            "beta_age_chol": -0.06655,
            "beta_age_sbp": -0.08215,
            "baseline_survival": 0.9465,
        }

        age_c = (75 - 60) / 5  # = 3.0
        sbp_c = (140 - 120) / 20  # = 1.0
        non_hdl = 6.3 - 1.4  # = 4.9
        chol_c = (non_hdl - 3.5) / 1.0  # = 1.4
        smoke = 1

        # Smoking contribution
        lp_smoker = coeffs["alpha_smoker"] + (coeffs["beta_age_smoker"] * age_c)
        total_lp = lp_smoker

        # Cholesterol contribution
        lp_chol = (coeffs["alpha_chol"] + (coeffs["beta_age_chol"] * age_c)) * chol_c
        total_lp += lp_chol

        # SBP contribution
        lp_sbp = (coeffs["alpha_sbp"] + (coeffs["beta_age_sbp"] * age_c)) * sbp_c
        total_lp += lp_sbp

        baseline_survival = coeffs["baseline_survival"]
        risk_score = 1 - (baseline_survival ** math.exp(total_lp))
        expected_risk_percent = risk_score * 100

        # Now verify calculator produces matching results
        calculator = SCORE2OPCalculator()
        input_data = {
            "age": 75,
            "sex": "male",
            "smoker": True,
            "systolic_bp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
            "region_risk_level": "moderate",
        }
        result = calculator.calculate(input_data)

        assert abs(result.metadata["linear_predictor"] - total_lp) < 0.001
        assert abs(result.metadata["risk_probability"] - risk_score) < 0.001
        assert abs(result.score - expected_risk_percent) < 0.01