"""Tests for CHA2DS2-VASc score calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.cha2ds2_vasc import Cha2ds2VascCalculator, Cha2ds2VascInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return Cha2ds2VascCalculator()


class TestCha2ds2VascCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "cha2ds2_vasc"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


class TestInputModel:
    """Tests for the Cha2ds2VascInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        result = Cha2ds2VascInput.model_validate(data)
        assert result.congestive_heart_failure is True
        assert result.hypertension is False
        assert result.age == 70
        assert result.sex == "male"

    def test_boolean_string_normalization(self):
        data = {
            "congestive_heart_failure": "yes",
            "hypertension": "no",
            "age": 80,
            "diabetes": "1",
            "stroke_tia_thromboembolism": "0",
            "vascular_disease": "true",
            "sex": "female",
        }
        result = Cha2ds2VascInput.model_validate(data)
        assert result.congestive_heart_failure is True
        assert result.hypertension is False
        assert result.diabetes is True
        assert result.stroke_tia_thromboembolism is False
        assert result.vascular_disease is True

    def test_invalid_age_too_low(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 10,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        with pytest.raises(ValidationError):
            Cha2ds2VascInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 150,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        with pytest.raises(ValidationError):
            Cha2ds2VascInput.model_validate(data)

    def test_missing_required_field_age(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        with pytest.raises(ValidationError) as exc_info:
            Cha2ds2VascInput.model_validate(data)
        # Check that 'age' is in the error details
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_missing_required_field_sex(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError) as exc_info:
            Cha2ds2VascInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "sex" in field_errors

    def test_defaults_all_false(self):
        """Test that all optional fields default to False."""
        data = {
            "age": 70,
            "sex": "male",
        }
        result = Cha2ds2VascInput.model_validate(data)
        assert result.congestive_heart_failure is False
        assert result.hypertension is False
        assert result.diabetes is False
        assert result.stroke_tia_thromboembolism is False
        assert result.vascular_disease is False

    def test_sex_normalization_male(self):
        """Test that 'm' is normalized to 'male'."""
        data = {"age": 70, "sex": "m"}
        result = Cha2ds2VascInput.model_validate(data)
        assert result.sex == "male"

    def test_sex_normalization_female(self):
        """Test that 'f' is normalized to 'female'."""
        data = {"age": 70, "sex": "f"}
        result = Cha2ds2VascInput.model_validate(data)
        assert result.sex == "female"

    def test_sex_case_insensitive(self):
        """Test that sex is case-insensitive."""
        data = {"age": 70, "sex": "MALE"}
        result = Cha2ds2VascInput.model_validate(data)
        assert result.sex == "male"

    def test_invalid_sex(self):
        """Test that invalid sex raises ValidationError."""
        data = {"age": 70, "sex": "other"}
        with pytest.raises(ValidationError):
            Cha2ds2VascInput.model_validate(data)

    def test_invalid_boolean_string(self):
        """Test that invalid boolean strings raise ValidationError."""
        data = {
            "congestive_heart_failure": "maybe",
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        with pytest.raises(ValidationError):
            Cha2ds2VascInput.model_validate(data)


class TestCalculate:
    def test_male_zero_risk_factors(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 50,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        result = calculator.calculate(input_data)
        assert result.score == 0
        assert result.risk_level == "low"
        assert "No anticoagulation recommended" in result.metadata["recommendation"]

    def test_male_one_risk_factor_age_70(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        result = calculator.calculate(input_data)
        assert result.score == 1
        assert result.risk_level == "moderate"

    def test_male_age_80(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 80,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        result = calculator.calculate(input_data)
        assert result.score == 2
        assert result.risk_level == "high"

    def test_female_age_80_all_risk_factors(self, calculator):
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 80,
            "diabetes": True,
            "stroke_tia_thromboembolism": True,
            "vascular_disease": True,
            "sex": "female",
        }
        result = calculator.calculate(input_data)
        # C=1, H=1, A2=2, D=1, S2=2, V=1, Sc=1 = 9
        assert result.score == 9
        assert result.risk_level == "high"

    def test_female_score_1(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "female",
        }
        result = calculator.calculate(input_data)
        # Sc=1
        assert result.score == 1
        assert result.risk_level == "low"

    def test_female_score_2(self, calculator):
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "female",
        }
        result = calculator.calculate(input_data)
        # C=1, Sc=1 = 2
        assert result.score == 2
        assert result.risk_level == "moderate"

    def test_score_breakdown_in_metadata(self, calculator):
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        result = calculator.calculate(input_data)
        assert result.metadata["details"]["congestive_heart_failure"] == 1
        assert result.metadata["details"]["hypertension"] == 1
        assert result.metadata["details"]["age"] == 1
        assert result.metadata["age"] == 70
        assert result.metadata["sex"] == "male"

    def test_minimal_input_with_defaults(self, calculator):
        """Test that omitting optional fields uses defaults."""
        input_data = {
            "age": 70,
            "sex": "male",
        }
        result = calculator.calculate(input_data)
        assert result.score == 1  # Age 65-74 = 1 point
        assert result.risk_level == "moderate"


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
            "congestive_heart_failure",
            "hypertension",
            "age",
            "diabetes",
            "stroke_tia_thromboembolism",
            "vascular_disease",
            "sex",
        }
        assert expected_fields.issubset(properties.keys())


class TestGetRiskLevel:
    def test_male_score_0(self):
        level, rec = Cha2ds2VascCalculator._get_risk_level(0, "male")
        assert level == "low"
        assert "No anticoagulation" in rec

    def test_male_score_1(self):
        level, rec = Cha2ds2VascCalculator._get_risk_level(1, "male")
        assert level == "moderate"
        assert "may be considered" in rec

    def test_male_score_2(self):
        level, rec = Cha2ds2VascCalculator._get_risk_level(2, "male")
        assert level == "high"
        assert "Anticoagulation recommended" in rec

    def test_female_score_0(self):
        level, rec = Cha2ds2VascCalculator._get_risk_level(0, "female")
        assert level == "low"

    def test_female_score_1(self):
        level, rec = Cha2ds2VascCalculator._get_risk_level(1, "female")
        assert level == "low"

    def test_female_score_2(self):
        level, rec = Cha2ds2VascCalculator._get_risk_level(2, "female")
        assert level == "moderate"

    def test_female_score_3(self):
        level, rec = Cha2ds2VascCalculator._get_risk_level(3, "female")
        assert level == "high"