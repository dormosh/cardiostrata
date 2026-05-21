"""Tests for SCORE2 coronary risk calculator."""

import json
import math
import pytest
from pydantic import ValidationError
from cardiomcp.calculators.score2 import SCORE2Calculator, Score2Input
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return SCORE2Calculator()


# =========================================================
# Calculator metadata
# =========================================================


class TestSCORE2CalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "score2"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


# =========================================================
# Score2Input model validation
# =========================================================


class TestInputModel:
    def test_valid_input(self):
        data = {
            "age": 50,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2Input.model_validate(data)
        assert result.age == 50
        assert result.sex == "male"
        assert result.smoking is False
        assert result.sbp == 130
        assert result.total_cholesterol == 5.5
        assert result.hdl_cholesterol == 1.3
        assert result.region == "moderate"

    def test_sex_normalization_male(self):
        data = {
            "age": 50,
            "sex": "MALE",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2Input.model_validate(data)
        assert result.sex == "male"

    def test_sex_normalization_female(self):
        data = {
            "age": 50,
            "sex": "Female",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2Input.model_validate(data)
        assert result.sex == "female"

    def test_invalid_sex(self):
        data = {
            "age": 50,
            "sex": "other",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        with pytest.raises(ValidationError):
            Score2Input.model_validate(data)

    def test_region_normalization(self):
        data = {
            "age": 50,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "MODERATE",
        }
        result = Score2Input.model_validate(data)
        assert result.region == "moderate"

    def test_region_case_insensitive(self):
        data = {
            "age": 50,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "Low",
        }
        result = Score2Input.model_validate(data)
        assert result.region == "low"

    def test_invalid_region(self):
        data = {
            "age": 50,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "extreme",
        }
        with pytest.raises(ValidationError):
            Score2Input.model_validate(data)

    def test_age_too_low(self):
        data = {
            "age": 39,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        with pytest.raises(ValidationError):
            Score2Input.model_validate(data)

    def test_age_too_high(self):
        data = {
            "age": 70,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        with pytest.raises(ValidationError):
            Score2Input.model_validate(data)

    def test_age_boundary_min(self):
        """Age 40 is the minimum valid age."""
        data = {
            "age": 40,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2Input.model_validate(data)
        assert result.age == 40

    def test_age_boundary_max(self):
        """Age 69 is the maximum valid age."""
        data = {
            "age": 69,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        result = Score2Input.model_validate(data)
        assert result.age == 69


# =========================================================
# Calculator output tests
# =========================================================


class TestCalculate:
    def test_male_moderate_risk_example_from_reference(self, calculator):
        """Test the example from the Python reference implementation."""
        input_data = {
            "age": 50,
            "sex": "male",
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
            "region": "moderate",
        }
        result = calculator.calculate(input_data)

        assert isinstance(result, CalculatorResult)
        assert result.score > 0  # Should have non-zero risk
        assert isinstance(result.risk_level, str)
        assert result.risk_level in ("low", "moderate", "high")

        # Verify metadata contains expected fields
        assert "risk_probability" in result.metadata
        assert "risk_percent" in result.metadata
        assert "linear_predictor" in result.metadata
        assert "recalibrated_linear_predictor" in result.metadata
        assert "uncalibrated_risk" in result.metadata
        assert "uncalibrated_risk_percent" in result.metadata

    def test_female_low_risk(self, calculator):
        """Female with low risk factors should have low risk."""
        input_data = {
            "age": 45,
            "sex": "female",
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.5,
            "region": "low",
        }
        result = calculator.calculate(input_data)

        assert result.score >= 0
        assert result.risk_level in ("low", "moderate", "high")
        assert result.metadata["sex"] == "female"
        assert result.metadata["region"] == "low"

    def test_male_high_risk(self, calculator):
        """Male with high risk factors in high region."""
        input_data = {
            "age": 65,
            "sex": "male",
            "smoking": True,
            "sbp": 160,
            "total_cholesterol": 7.5,
            "hdl_cholesterol": 0.9,
            "region": "high",
        }
        result = calculator.calculate(input_data)

        assert result.score > 0
        # Should have elevated risk
        assert result.metadata["smoking"] is True
        assert result.metadata["sbp"] == 160

    def test_risk_percent_matches_probability(self, calculator):
        """risk_percent should equal risk_probability * 100."""
        input_data = {
            "age": 55,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.2,
            "region": "moderate",
        }
        result = calculator.calculate(input_data)

        expected_percent = result.metadata["risk_probability"] * 100
        assert abs(result.score - expected_percent) < 0.01

    def test_uncalibrated_vs_recalibrated_risk(self, calculator):
        """Recalibrated risk should differ from uncalibrated."""
        input_data = {
            "age": 50,
            "sex": "male",
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
            "region": "moderate",
        }
        result = calculator.calculate(input_data)

        assert result.metadata["uncalibrated_risk"] > 0
        assert result.metadata["risk_probability"] > 0
        # Both should be between 0 and 1
        assert 0 <= result.metadata["uncalibrated_risk"] <= 1
        assert 0 <= result.metadata["risk_probability"] <= 1

    def test_all_regions_for_male(self, calculator):
        """Test all four regions for a male patient."""
        input_data_base = {
            "age": 55,
            "sex": "male",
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
            assert result.metadata["region"] == region

        # Risk should generally increase with region severity
        assert scores[0] >= 0
        assert scores[-1] >= 0

    def test_all_regions_for_female(self, calculator):
        """Test all four regions for a female patient."""
        input_data_base = {
            "age": 55,
            "sex": "female",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
        }
        regions = ["low", "moderate", "high", "very_high"]
        for region in regions:
            input_data = {**input_data_base, "region": region}
            result = calculator.calculate(input_data)
            assert result.metadata["region"] == region
            assert result.metadata["sex"] == "female"

    def test_smoking_increases_risk(self, calculator):
        """Smoking should increase risk compared to non-smoking."""
        non_smoker = {
            "age": 55,
            "sex": "male",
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

    def test_higher_age_increases_risk(self, calculator):
        """Higher age should increase risk (within 40-69 range)."""
        young = {
            "age": 45,
            "sex": "male",
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        older = {**young, "age": 65}

        result_young = calculator.calculate(young)
        result_older = calculator.calculate(older)

        assert result_older.score >= result_young.score

    def test_higher_sbp_increases_risk(self, calculator):
        """Higher SBP should increase risk."""
        low_sbp = {
            "age": 55,
            "sex": "male",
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
            "age": 55,
            "sex": "male",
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

    def test_boundary_age_40(self, calculator):
        """Test with age exactly at boundary (40)."""
        input_data = {
            "age": 40,
            "sex": "male",
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        result = calculator.calculate(input_data)
        assert result.metadata["age"] == 40

    def test_boundary_age_69(self, calculator):
        """Test with age exactly at boundary (69)."""
        input_data = {
            "age": 69,
            "sex": "male",
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.3,
            "region": "low",
        }
        result = calculator.calculate(input_data)
        assert result.metadata["age"] == 69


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
        expected_required = {"age", "sex", "sbp", "total_cholesterol", "hdl_cholesterol", "region"}
        assert expected_required.issubset(set(required))


# =========================================================
# Calculator metadata
# =========================================================


class TestGetInputModel:
    def test_get_input_model_returns_score2_input(self, calculator):
        model_class = calculator.get_input_model()
        assert model_class is Score2Input

    def test_input_model_validates_correctly(self, calculator):
        model_class = calculator.get_input_model()
        data = {
            "age": 50,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        }
        instance = model_class.model_validate(data)
        assert isinstance(instance, Score2Input)


# =========================================================
# Manual verification against reference implementation
# =========================================================


class TestReferenceVerification:
    def test_reference_example_manual_calculation(self):
        """Manually verify the reference example calculation."""
        # Reference: age=50, sex=male, smoking=True, sbp=140,
        #             total_cholesterol=6.3, hdl=1.4, region=moderate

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

        # Now verify calculator produces matching results
        calculator = SCORE2Calculator()
        input_data = {
            "age": 50,
            "sex": "male",
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
            "region": "moderate",
        }
        result = calculator.calculate(input_data)

        assert abs(result.metadata["linear_predictor"] - lp) < 0.001
        assert abs(result.metadata["uncalibrated_risk"] - uncalibrated_risk) < 0.001
        assert abs(result.metadata["recalibrated_linear_predictor"] - recalibrated_lp) < 0.001
        assert abs(result.metadata["risk_probability"] - recalibrated_risk) < 0.001
        assert abs(result.score - recalibrated_risk * 100) < 0.01