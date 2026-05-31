"""Tests for SCORE2-OP coronary risk calculator for older persons."""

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
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.age == 75
        assert result.sex == "male"
        assert result.diabetes is False
        assert result.smoking is False
        assert result.sbp == 140
        assert result.total_cholesterol == 5.5
        assert result.hdl_cholesterol == 1.3
        assert result.region == "moderate"

    def test_valid_input_diabetic_smoker(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": True,
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.diabetes is True
        assert result.smoking is True

    def test_sex_normalization_male(self):
        data = {
            "age": 75,
            "sex": "MALE",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.sex == "male"

    def test_sex_normalization_female(self):
        data = {
            "age": 75,
            "sex": "Female",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.sex == "female"

    def test_sex_normalization_male_short(self):
        data = {
            "age": 75,
            "sex": "m",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.sex == "male"

    def test_sex_normalization_female_short(self):
        data = {
            "age": 75,
            "sex": "f",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2OPInput.model_validate(data)
        assert result.sex == "female"

    def test_invalid_sex(self):
        data = {
            "age": 75,
            "sex": "other",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_region_normalization(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "MODERATE",
        }
        result = Score2OPInput.model_validate(data)
        assert result.region == "moderate"

    def test_region_case_insensitive(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "Low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.region == "low"

    def test_region_hyphen_normalization(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "very-high",
        }
        result = Score2OPInput.model_validate(data)
        assert result.region == "very_high"

    def test_invalid_region(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "extreme",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_age_boundary_min(self):
        """Age 70 is the minimum valid age."""
        data = {
            "age": 70,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.age == 70

    def test_age_below_minimum(self):
        """Age below 70 should raise validation error."""
        data = {
            "age": 69,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_age_above_maximum(self):
        """Age above 100 should raise validation error."""
        data = {
            "age": 101,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_sbp_boundary_min(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 60,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.sbp == 60

    def test_sbp_boundary_max(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 300,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.sbp == 300

    def test_sbp_below_min(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 59,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_total_cholesterol_boundary_min(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 1.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.total_cholesterol == 1.0

    def test_total_cholesterol_boundary_max(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 12.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.total_cholesterol == 12.0

    def test_hdl_cholesterol_required(self):
        """HDL cholesterol is required."""
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "region": "low",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_hdl_cholesterol_validation(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        result = Score2OPInput.model_validate(data)
        assert result.hdl_cholesterol == 1.3

    def test_hdl_cholesterol_below_min(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 0.05,
            "region": "low",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_hdl_cholesterol_above_max(self):
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 5.5,
            "region": "low",
        }
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_diabetes_required(self):
        """Diabetes field is required."""
        data = {
            "age": 75,
            "sex": "male",
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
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
            "diabetes": False,
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
            "region": "moderate",
        }
        result = calculator.calculate(input_data)

        assert isinstance(result, CalculatorResult)
        assert result.score > 0
        assert isinstance(result.risk_level, str)
        assert result.risk_level in ("low to moderate", "high", "very high")

    def test_female_low_risk(self, calculator):
        """Female with low risk factors should have lower risk."""
        input_data = {
            "age": 72,
            "sex": "female",
            "diabetes": False,
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.5,
            "region": "low",
        }
        result = calculator.calculate(input_data)

        assert result.score >= 0
        assert result.risk_level in ("low to moderate", "high", "very high")

    def test_male_high_risk(self, calculator):
        """Male with high risk factors in very_high region."""
        input_data = {
            "age": 85,
            "sex": "male",
            "diabetes": True,
            "smoking": True,
            "sbp": 160,
            "total_cholesterol": 7.5,
            "hdl_cholesterol": 0.9,
            "region": "very_high",
        }
        result = calculator.calculate(input_data)

        assert result.score > 0

    def test_all_regions_for_male(self, calculator):
        """Test all four regions for a male patient."""
        input_data_base = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
        }
        regions = ["low", "moderate", "high", "very_high"]
        scores = []
        for region in regions:
            input_data = {**input_data_base, "region": region}
            result = calculator.calculate(input_data)
            scores.append(result.score)
            assert result.score >= 0

        assert all(s >= 0 for s in scores)

    def test_all_regions_for_female(self, calculator):
        """Test all four regions for a female patient."""
        input_data_base = {
            "age": 75,
            "sex": "female",
            "diabetes": False,
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
        }
        regions = ["low", "moderate", "high", "very_high"]
        for region in regions:
            input_data = {**input_data_base, "region": region}
            result = calculator.calculate(input_data)
            assert result.score >= 0

    def test_smoking_increases_risk(self, calculator):
        """Smoking should increase risk compared to non-smoking."""
        non_smoker = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        smoker = {**non_smoker, "smoking": True}

        result_non_smoker = calculator.calculate(non_smoker)
        result_smoker = calculator.calculate(smoker)

        assert result_smoker.score > result_non_smoker.score

    def test_diabetes_increases_risk(self, calculator):
        """Diabetes should increase risk compared to no diabetes."""
        no_diabetes = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        diabetic = {**no_diabetes, "diabetes": True}

        result_no_diabetes = calculator.calculate(no_diabetes)
        result_diabetic = calculator.calculate(diabetic)

        assert result_diabetic.score > result_no_diabetes.score

    def test_age_affects_risk(self, calculator):
        """Older age should generally increase risk."""
        younger = {
            "age": 72,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        older = {**younger, "age": 85}

        result_younger = calculator.calculate(younger)
        result_older = calculator.calculate(older)

        assert result_older.score >= result_younger.score

    def test_higher_sbp_increases_risk(self, calculator):
        """Higher SBP should increase risk."""
        low_sbp = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        high_sbp = {**low_sbp, "sbp": 160}

        result_low = calculator.calculate(low_sbp)
        result_high = calculator.calculate(high_sbp)

        assert result_high.score >= result_low.score

    def test_higher_hdl_decreases_risk(self, calculator):
        """Higher HDL should decrease risk (protective)."""
        low_hdl = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 0.9,
            "region": "moderate",
        }
        high_hdl = {**low_hdl, "hdl_cholesterol": 1.8}

        result_low_hdl = calculator.calculate(low_hdl)
        result_high_hdl = calculator.calculate(high_hdl)

        assert result_high_hdl.score <= result_low_hdl.score

    def test_boundary_age_70(self, calculator):
        """Test with age exactly at boundary (70)."""
        input_data = {
            "age": 70,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        result = calculator.calculate(input_data)
        assert result.score >= 0

    def test_risk_category_low_to_moderate(self, calculator):
        """Test that low risk produces 'low to moderate' category."""
        input_data = {
            "age": 70,
            "sex": "female",
            "diabetes": False,
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 4.5,
            "hdl_cholesterol": 1.5,
            "region": "low",
        }
        result = calculator.calculate(input_data)
        assert result.score < 7.5
        assert result.risk_level == "low to moderate"

    def test_risk_category_high(self, calculator):
        """Test that high risk produces 'high' or 'very high' category."""
        input_data = {
            "age": 85,
            "sex": "male",
            "diabetes": True,
            "smoking": True,
            "sbp": 160,
            "total_cholesterol": 7.0,
            "hdl_cholesterol": 1.0,
            "region": "very_high",
        }
        result = calculator.calculate(input_data)
        assert result.risk_level in ("high", "very high")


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
            "diabetes",
            "smoking",
            "sbp",
            "total_cholesterol",
            "hdl_cholesterol",
            "region",
        }
        assert expected_fields.issubset(properties.keys())

    def test_schema_has_required_fields(self, calculator):
        schema = calculator.get_input_schema()
        required = schema.get("required", [])
        expected_required = {
            "age",
            "sex",
            "diabetes",
            "smoking",
            "sbp",
            "total_cholesterol",
            "hdl_cholesterol",
            "region",
        }
        assert expected_required.issubset(set(required))


# =========================================================
# Calculator registration tests
# =========================================================


class TestCalculatorRegistration:
    def test_calculator_is_registered(self):
        from cardiomcp.core.registry import CalculatorRegistry

        registry = CalculatorRegistry()
        assert registry.has_calculator("score2_op")

    def test_get_input_model_returns_score2_op_input(self, calculator):
        model_class = calculator.get_input_model()
        assert model_class is Score2OPInput

    def test_input_model_validates_correctly(self, calculator):
        model_class = calculator.get_input_model()
        data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        instance = model_class.model_validate(data)
        assert isinstance(instance, Score2OPInput)


# =========================================================
# Manual verification against reference implementation
# =========================================================


class TestReferenceVerification:
    def test_reference_example_male_moderate(self):
        """Manually verify calculation against the reference formula.

        Reference formula for male, moderate region:
        - age=75, sex=male, diabetes=False, smoking=True
        - sbp=140, tchol=6.3, hdl=1.4, region=moderate

        Centered variables:
          cage = 75 - 73 = 2
          csbp = 140 - 150 = -10
          ctchol = 6.3 - 6 = 0.3
          chdl = 1.4 - 1.4 = 0

        Linear predictor (male, no diabetes, smoker):
          x = 0.0634*2 + 0.4245*0 + 0.3524*1 + 0.0094*(-10)
            + 0.0850*0.3 + (-0.3564)*0
            + (-0.0174)*0*2 + (-0.0247)*1*2
            + (-0.0005)*(-10)*2 + 0.0073*0.3*2
            + 0.0091*0*2
        """
        # Centered variables
        cage = 75 - 73  # = 2
        csbp = 140 - 150  # = -10
        ctchol = 6.3 - 6  # = 0.3
        chdl = 1.4 - 1.4  # = 0
        diabetes = 0
        smoking = 1

        # Male coefficients
        x = (
            0.0634 * cage
            + 0.4245 * diabetes
            + 0.3524 * smoking
            + 0.0094 * csbp
            + 0.0850 * ctchol
            + (-0.3564) * chdl
            + (-0.0174) * diabetes * cage
            + (-0.0247) * smoking * cage
            + (-0.0005) * csbp * cage
            + 0.0073 * ctchol * cage
            + 0.0091 * chdl * cage
        )

        # Uncalibrated risk
        baseline_survival = 0.7576
        mlp = 0.0929
        uncalibrated_risk = 1.0 - (baseline_survival ** math.exp(x - mlp))

        # Calibration (moderate, male: scale1=0.01, scale2=1.25)
        scale1 = 0.01
        scale2 = 1.25
        ln_term = math.log(-math.log(1.0 - uncalibrated_risk))
        calibrated_risk_percent = (1.0 - math.exp(-math.exp(scale1 + scale2 * ln_term))) * 100.0

        # Verify calculator produces matching results
        calculator = SCORE2OPCalculator()
        input_data = {
            "age": 75,
            "sex": "male",
            "diabetes": False,
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
            "region": "moderate",
        }
        result = calculator.calculate(input_data)

        assert abs(result.score - calibrated_risk_percent) < 0.1

    def test_reference_example_female_low(self):
        """Verify female, low region calculation."""
        # Centered variables
        cage = 72 - 73  # = -1
        csbp = 130 - 150  # = -20
        ctchol = 5.0 - 6  # = -1.0
        chdl = 1.5 - 1.4  # = 0.1
        diabetes = 0
        smoking = 0

        # Female coefficients
        x = (
            0.0789 * cage
            + 0.6010 * diabetes
            + 0.4921 * smoking
            + 0.0102 * csbp
            + 0.0605 * ctchol
            + (-0.3040) * chdl
            + (-0.0107) * diabetes * cage
            + (-0.0255) * smoking * cage
            + (-0.0004) * csbp * cage
            + (-0.0009) * ctchol * cage
            + 0.0154 * chdl * cage
        )

        # Uncalibrated risk
        baseline_survival = 0.8082
        mlp = 0.2290
        uncalibrated_risk = 1.0 - (baseline_survival ** math.exp(x - mlp))

        # Calibration (low, female: scale1=-0.52, scale2=1.01)
        scale1 = -0.52
        scale2 = 1.01
        ln_term = math.log(-math.log(1.0 - uncalibrated_risk))
        calibrated_risk_percent = (1.0 - math.exp(-math.exp(scale1 + scale2 * ln_term))) * 100.0

        calculator = SCORE2OPCalculator()
        input_data = {
            "age": 72,
            "sex": "female",
            "diabetes": False,
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.5,
            "region": "low",
        }
        result = calculator.calculate(input_data)

        assert abs(result.score - calibrated_risk_percent) < 0.1

    def test_reference_example_diabetic_male_high(self):
        """Verify diabetic male in high risk region."""
        # Centered variables
        cage = 80 - 73  # = 7
        csbp = 155 - 150  # = 5
        ctchol = 5.8 - 6  # = -0.2
        chdl = 1.1 - 1.4  # = -0.3
        diabetes = 1
        smoking = 0

        # Male coefficients
        x = (
            0.0634 * cage
            + 0.4245 * diabetes
            + 0.3524 * smoking
            + 0.0094 * csbp
            + 0.0850 * ctchol
            + (-0.3564) * chdl
            + (-0.0174) * diabetes * cage
            + (-0.0247) * smoking * cage
            + (-0.0005) * csbp * cage
            + 0.0073 * ctchol * cage
            + 0.0091 * chdl * cage
        )

        baseline_survival = 0.7576
        mlp = 0.0929
        uncalibrated_risk = 1.0 - (baseline_survival ** math.exp(x - mlp))

        # Calibration (high, male: scale1=0.08, scale2=1.15)
        scale1 = 0.08
        scale2 = 1.15
        ln_term = math.log(-math.log(1.0 - uncalibrated_risk))
        calibrated_risk_percent = (1.0 - math.exp(-math.exp(scale1 + scale2 * ln_term))) * 100.0

        calculator = SCORE2OPCalculator()
        input_data = {
            "age": 80,
            "sex": "male",
            "diabetes": True,
            "smoking": False,
            "sbp": 155,
            "total_cholesterol": 5.8,
            "hdl_cholesterol": 1.1,
            "region": "high",
        }
        result = calculator.calculate(input_data)

        assert abs(result.score - calibrated_risk_percent) < 0.1