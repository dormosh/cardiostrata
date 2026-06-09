"""Tests for QRISK3 cardiovascular risk calculator."""

import pytest
from pydantic import ValidationError
from cardioriskmcp.calculators.qrisk3 import QRISK3Calculator, QRISK3Input
from cardioriskmcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return QRISK3Calculator()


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
            "atrial_fibrillation": False,
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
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
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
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
            "atrial_fibrillation": False,
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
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
            "atrial_fibrillation": False,
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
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
            "atrial_fibrillation": False,
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
        }
        with pytest.raises(ValidationError) as exc_info:
            QRISK3Input.model_validate(data)
        field_errors = [e["loc"][0] for e in exc_info.value.errors()]
        assert "age" in field_errors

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
            "atrial_fibrillation": False,
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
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
            "atrial_fibrillation": False,
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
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
            "atrial_fibrillation": False,
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
        }
        result = QRISK3Input.model_validate(data)
        assert result.diabetes_status == "type1"

    def test_required_boolean_fields(self):
        """Test that all 11 boolean risk factor fields are required."""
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
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
        }
        with pytest.raises(ValidationError):
            QRISK3Input.model_validate(data)

        data_missing_all = {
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
        with pytest.raises(ValidationError) as exc_info:
            QRISK3Input.model_validate(data_missing_all)
        field_errors = {e["loc"][0] for e in exc_info.value.errors()}
        required_booleans = {
            "atrial_fibrillation", "atypical_antipsychotic", "corticosteroids",
            "chronic_kidney_disease", "erectile_dysfunction", "family_history_cvd",
            "migraine", "rheumatoid_arthritis", "severe_mental_illness",
            "systemic_lupus_erythematosus", "treated_hypertension",
        }
        assert required_booleans.issubset(field_errors)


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
            "atrial_fibrillation": False,
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
        }
        result = calculator.calculate(input_data)
        assert result.score > 0
        assert result.risk_level in ("low", "moderate")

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
            "atrial_fibrillation": False,
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": False,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
        }
        result = calculator.calculate(input_data)
        assert result.score > 0
        assert result.risk_level in ("low", "moderate")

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
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": True,
            "diabetes_status": "type2",
            "erectile_dysfunction": True,
            "family_history_cvd": True,
            "migraine": False,
            "rheumatoid_arthritis": True,
            "severe_mental_illness": True,
            "systemic_lupus_erythematosus": False,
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
            "atrial_fibrillation": False,
            "atypical_antipsychotic": False,
            "corticosteroids": False,
            "chronic_kidney_disease": False,
            "erectile_dysfunction": False,
            "family_history_cvd": False,
            "migraine": True,
            "rheumatoid_arthritis": False,
            "severe_mental_illness": False,
            "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
        }
        result = calculator.calculate(input_data)
        assert result.score > 0
 