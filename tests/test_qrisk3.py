"""Tests for QRISK3 cardiovascular risk calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.qrisk3 import QRISK3Calculator, QRISK3Input
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return QRISK3Calculator()


class TestQRISK3CalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "qrisk3"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


class TestInputModel:
    """Tests for the QRISK3Input Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "age": 60,
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        result = QRISK3Input.model_validate(data)
        assert result.age == 60
        assert result.sex == "male"
        assert result.bmi == 25.0
        assert result.smoking_status == "non_smoker"
        assert result.ethnicity == "white"
        assert result.atrial_fibrillation is False
        assert result.diabetes_status == "none"

    def test_boolean_string_normalization(self):
        data = {
            "age": 60,
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
            "atrial_fibrillation": "yes",
            "diabetes_status": "type2",
            "family_history_cvd": "1",
            "chronic_kidney_disease": "true",
            "erectile_dysfunction": "0",
        }
        result = QRISK3Input.model_validate(data)
        assert result.atrial_fibrillation is True
        assert result.diabetes_status == "type2"
        assert result.family_history_cvd is True
        assert result.chronic_kidney_disease is True
        assert result.erectile_dysfunction is False

    def test_invalid_age_too_low(self):
        data = {
            "age": 30,
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        with pytest.raises(ValidationError):
            QRISK3Input.model_validate(data)

    def test_invalid_age_too_high(self):
        data = {
            "age": 90,
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        with pytest.raises(ValidationError):
            QRISK3Input.model_validate(data)

    def test_missing_required_field_age(self):
        data = {
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        with pytest.raises(ValidationError) as exc_info:
            QRISK3Input.model_validate(data)
        field_errors = [e["loc"][0] for e in exc_info.value.errors()]
        assert "age" in field_errors

    def test_missing_required_field_sex(self):
        data = {
            "age": 60,
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        with pytest.raises(ValidationError) as exc_info:
            QRISK3Input.model_validate(data)
        field_errors = [e["loc"][0] for e in exc_info.value.errors()]
        assert "sex" in field_errors

    def test_sex_normalization_male(self):
        data = {
            "age": 60,
            "sex": "m",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        result = QRISK3Input.model_validate(data)
        assert result.sex == "male"

    def test_sex_normalization_female(self):
        data = {
            "age": 60,
            "sex": "f",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        result = QRISK3Input.model_validate(data)
        assert result.sex == "female"

    def test_sex_case_insensitive(self):
        data = {
            "age": 60,
            "sex": "MALE",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        result = QRISK3Input.model_validate(data)
        assert result.sex == "male"

    def test_invalid_sex(self):
        data = {
            "age": 60,
            "sex": "other",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        with pytest.raises(ValidationError):
            QRISK3Input.model_validate(data)

    def test_smoking_status_normalization(self):
        """Test that smoking status is normalized correctly."""
        data = {
            "age": 60,
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "Non Smoker",
            "ethnicity": "white",
        }
        result = QRISK3Input.model_validate(data)
        assert result.smoking_status == "non_smoker"

    def test_ethnicity_normalization(self):
        """Test that ethnicity is normalized correctly."""
        data = {
            "age": 60,
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "Black Caribbean",
        }
        result = QRISK3Input.model_validate(data)
        assert result.ethnicity == "black_caribbean"

    def test_diabetes_status_normalization(self):
        """Test that diabetes status is normalized correctly."""
        data = {
            "age": 60,
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
            "diabetes_status": "Type1",
        }
        result = QRISK3Input.model_validate(data)
        assert result.diabetes_status == "type1"

    def test_defaults_all_false(self):
        """Test that all optional fields default to False."""
        data = {
            "age": 60,
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        result = QRISK3Input.model_validate(data)
        assert result.atrial_fibrillation is False
        assert result.atypical_antipsychotic is False
        assert result.corticosteroids is False
        assert result.chronic_kidney_disease is False
        assert result.diabetes_status == "none"
        assert result.erectile_dysfunction is False
        assert result.family_history_cvd is False
        assert result.migraine is False
        assert result.rheumatoid_arthritis is False
        assert result.severe_mental_illness is False
        assert result.systemic_lupus_erythematosus is False
        assert result.treated_hypertension is False


class TestCalculate:
    def test_male_low_risk_baseline(self, calculator):
        """Test a male with low risk factors."""
        input_data = {
            "age": 50,
            "sex": "male",
            "bmi": 24.0,
            "cholesterol_hdl_ratio": 4.0,
            "systolic_bp": 120,
            "systolic_bp_std": 8.0,
            "townsend_score": -2.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        result = calculator.calculate(input_data)
        assert result.score > 0
        assert result.risk_level in ("low", "moderate")
        assert result.metadata["sex"] == "male"
        assert result.metadata["age"] == 50

    def test_female_low_risk_baseline(self, calculator):
        """Test a female with low risk factors."""
        input_data = {
            "age": 50,
            "sex": "female",
            "bmi": 24.0,
            "cholesterol_hdl_ratio": 4.0,
            "systolic_bp": 120,
            "systolic_bp_std": 8.0,
            "townsend_score": -2.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        result = calculator.calculate(input_data)
        assert result.score > 0
        assert result.risk_level in ("low", "moderate")
        assert result.metadata["sex"] == "female"

    def test_male_high_risk_all_factors(self, calculator):
        """Test a male with many risk factors."""
        input_data = {
            "age": 70,
            "sex": "male",
            "bmi": 32.0,
            "cholesterol_hdl_ratio": 6.0,
            "systolic_bp": 160,
            "systolic_bp_std": 12.0,
            "townsend_score": 5.0,
            "smoking_status": "heavy_smoker",
            "ethnicity": "pakistani",
            "atrial_fibrillation": True,
            "chronic_kidney_disease": True,
            "diabetes_status": "type2",
            "erectile_dysfunction": True,
            "family_history_cvd": True,
            "rheumatoid_arthritis": True,
            "severe_mental_illness": True,
            "treated_hypertension": True,
        }
        result = calculator.calculate(input_data)
        assert result.score > 10
        assert result.risk_level == "high"

    def test_female_with_migraine(self, calculator):
        """Test a female with migraine (additional risk factor for females)."""
        input_data = {
            "age": 55,
            "sex": "female",
            "bmi": 26.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 130,
            "systolic_bp_std": 9.0,
            "townsend_score": 1.0,
            "smoking_status": "light_smoker",
            "ethnicity": "white",
            "migraine": True,
        }
        result = calculator.calculate(input_data)
        assert result.score > 0
        assert result.metadata["migraine"] is True

    def test_score_breakdown_in_metadata(self, calculator):
        """Test that all input values are included in metadata."""
        input_data = {
            "age": 65,
            "sex": "female",
            "bmi": 28.0,
            "cholesterol_hdl_ratio": 5.0,
            "systolic_bp": 145,
            "systolic_bp_std": 10.0,
            "townsend_score": 2.0,
            "smoking_status": "ex_smoker",
            "ethnicity": "indian",
            "atrial_fibrillation": True,
            "diabetes_status": "type1",
            "family_history_cvd": True,
        }
        result = calculator.calculate(input_data)
        assert result.metadata["age"] == 65
        assert result.metadata["sex"] == "female"
        assert result.metadata["bmi"] == 28.0
        assert result.metadata["cholesterol_hdl_ratio"] == 5.0
        assert result.metadata["systolic_bp"] == 145
        assert result.metadata["smoking_status"] == "ex_smoker"
        assert result.metadata["ethnicity"] == "indian"
        assert result.metadata["atrial_fibrillation"] is True
        assert result.metadata["diabetes_status"] == "type1"
        assert result.metadata["family_history_cvd"] is True

    def test_minimal_input_with_defaults(self, calculator):
        """Test that omitting optional fields uses defaults."""
        input_data = {
            "age": 55,
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 130,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        result = calculator.calculate(input_data)
        assert result.score > 0
        assert result.risk_level in ("low", "moderate")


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
            "bmi",
            "cholesterol_hdl_ratio",
            "systolic_bp",
            "systolic_bp_std",
            "townsend_score",
            "smoking_status",
            "ethnicity",
            "atrial_fibrillation",
            "diabetes_status",
            "treated_hypertension",
        }
        assert expected_fields.issubset(properties.keys())

    def test_schema_age_has_bounds(self, calculator):
        schema = calculator.get_input_schema()
        age_props = schema["properties"]["age"]
        assert age_props.get("minimum") == 40
        assert age_props.get("maximum") == 84

    def test_schema_sex_is_literal(self, calculator):
        schema = calculator.get_input_schema()
        sex_enum = schema["properties"]["sex"]["enum"]
        assert "male" in sex_enum
        assert "female" in sex_enum


class TestGetRiskLevel:
    def test_low_risk(self):
        level = QRISK3Calculator._get_risk_level(3.0)
        assert level == "low"

    def test_moderate_risk(self):
        level = QRISK3Calculator._get_risk_level(7.5)
        assert level == "moderate"

    def test_high_risk(self):
        level = QRISK3Calculator._get_risk_level(15.0)
        assert level == "high"

    def test_boundary_moderate_low(self):
        level = QRISK3Calculator._get_risk_level(5.0)
        assert level == "moderate"

    def test_boundary_high_moderate(self):
        level = QRISK3Calculator._get_risk_level(10.0)
        assert level == "high"

    def test_very_low_risk(self):
        level = QRISK3Calculator._get_risk_level(0.5)
        assert level == "low"

    def test_zero_risk(self):
        level = QRISK3Calculator._get_risk_level(0.0)
        assert level == "low"