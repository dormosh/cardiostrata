"""Tests for PREVENT 10-year base cardiovascular risk calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.prevent_base import PreventBaseCalculator, PreventBaseInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return PreventBaseCalculator()


class TestPreventBaseCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "prevent_cvd_base10y"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


class TestPreventBaseInput:
    """Tests for the PreventBaseInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "age": 50,
            "sex": "female",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        result = PreventBaseInput.model_validate(data)
        assert result.age == 50
        assert result.sex == "female"
        assert result.sbp == 160
        assert result.bp_tx is True
        assert result.total_c == 200
        assert result.hdl_c == 45
        assert result.statin is False
        assert result.dm is True
        assert result.smoking is False
        assert result.egfr == 90
        assert result.bmi == 35

    def test_sex_normalization(self):
        data = {
            "age": 50,
            "sex": "M",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        result = PreventBaseInput.model_validate(data)
        assert result.sex == "male"

        data["sex"] = "f"
        result = PreventBaseInput.model_validate(data)
        assert result.sex == "female"

    def test_chol_unit_normalization(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
            "chol_unit": "MG/dL",
        }
        result = PreventBaseInput.model_validate(data)
        assert result.chol_unit == "mg/dl"

        data["chol_unit"] = "mmol/L"
        result = PreventBaseInput.model_validate(data)
        assert result.chol_unit == "mmol/l"

    def test_default_chol_unit(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        result = PreventBaseInput.model_validate(data)
        assert result.chol_unit == "mg/dl"

    def test_invalid_age_too_low(self):
        data = {
            "age": 29,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        with pytest.raises(ValidationError):
            PreventBaseInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = {
            "age": 80,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        with pytest.raises(ValidationError):
            PreventBaseInput.model_validate(data)

    def test_invalid_sbp_too_low(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 89,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        with pytest.raises(ValidationError):
            PreventBaseInput.model_validate(data)

    def test_invalid_sbp_too_high(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 181,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        with pytest.raises(ValidationError):
            PreventBaseInput.model_validate(data)

    def test_invalid_egfr_too_low(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 14,
            "bmi": 35,
        }
        with pytest.raises(ValidationError):
            PreventBaseInput.model_validate(data)

    def test_invalid_bmi_too_low(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 18.4,
        }
        with pytest.raises(ValidationError):
            PreventBaseInput.model_validate(data)

    def test_invalid_bmi_too_high(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 40.0,
        }
        with pytest.raises(ValidationError):
            PreventBaseInput.model_validate(data)


class TestPreventBaseCalculate:
    def test_female_intermediate_risk_scenario(self, calculator):
        """Test case from the original Python reference code."""
        input_data = {
            "age": 50,
            "sex": "female",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        result = calculator.calculate(input_data)

        # Verify result type
        assert isinstance(result, CalculatorResult)

        # Verify score is a probability (0-1)
        assert 0 <= result.score <= 1

        # Verify metadata contains risk_scores
        assert "risk_scores" in result.metadata
        assert "total_cvd" in result.metadata["risk_scores"]
        assert "ascvd" in result.metadata["risk_scores"]
        assert "heart_failure" in result.metadata["risk_scores"]
        assert "chd" in result.metadata["risk_scores"]
        assert "stroke" in result.metadata["risk_scores"]

        # Verify model and over_years
        assert result.metadata["model"] == "base"
        assert result.metadata["over_years"] == 10

        # Verify all risk scores are probabilities (0-1)
        for event, prob in result.metadata["risk_scores"].items():
            assert 0 <= prob <= 1, f"{event} probability {prob} not in [0, 1]"

    def test_male_high_risk_scenario(self, calculator):
        """Test male with multiple risk factors."""
        input_data = {
            "age": 65,
            "sex": "male",
            "sbp": 170,
            "bp_tx": True,
            "total_c": 240,
            "hdl_c": 35,
            "statin": True,
            "dm": True,
            "smoking": True,
            "egfr": 55,
            "bmi": 32,
        }
        result = calculator.calculate(input_data)

        assert isinstance(result, CalculatorResult)
        assert 0 <= result.score <= 1
        assert result.metadata["age"] == 65
        assert result.metadata["sex"] == "male"

    def test_low_risk_young_female(self, calculator):
        """Test young female with no risk factors."""
        input_data = {
            "age": 40,
            "sex": "female",
            "sbp": 110,
            "bp_tx": False,
            "total_c": 160,
            "hdl_c": 60,
            "statin": False,
            "dm": False,
            "smoking": False,
            "egfr": 100,
            "bmi": 22,
        }
        result = calculator.calculate(input_data)

        assert isinstance(result, CalculatorResult)
        assert 0 <= result.score <= 1
        # Should be low risk
        assert result.risk_level == "low"

    def test_mmol_l_cholesterol_unit(self, calculator):
        """Test with cholesterol in mmol/L units."""
        # 200 mg/dL total_c, 45 mg/dL hdl_c
        # In mmol/L: 200/38.67 ≈ 5.17, 45/38.67 ≈ 1.16
        input_data = {
            "age": 50,
            "sex": "female",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 5.17,
            "hdl_c": 1.16,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
            "chol_unit": "mmol/l",
        }
        result = calculator.calculate(input_data)

        assert isinstance(result, CalculatorResult)
        assert 0 <= result.score <= 1
        assert result.metadata["chol_unit"] == "mmol/l"

    def test_metadata_completeness(self, calculator):
        """Test that all input values are preserved in metadata."""
        input_data = {
            "age": 55,
            "sex": "male",
            "sbp": 140,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 50,
            "statin": False,
            "dm": False,
            "smoking": True,
            "egfr": 85,
            "bmi": 28,
        }
        result = calculator.calculate(input_data)
        metadata = result.metadata

        assert "age" in metadata
        assert "sex" in metadata
        assert "sbp" in metadata
        assert "bp_tx" in metadata
        assert "total_c" in metadata
        assert "hdl_c" in metadata
        assert "statin" in metadata
        assert "dm" in metadata
        assert "smoking" in metadata
        assert "egfr" in metadata
        assert "bmi" in metadata
        assert "chol_unit" in metadata

    def test_risk_level_low(self, calculator):
        """Test low risk level assignment (< 3%)."""
        input_data = {
            "age": 35,
            "sex": "female",
            "sbp": 105,
            "bp_tx": False,
            "total_c": 150,
            "hdl_c": 65,
            "statin": False,
            "dm": False,
            "smoking": False,
            "egfr": 110,
            "bmi": 20,
        }
        result = calculator.calculate(input_data)
        assert result.risk_level == "low"

    def test_input_model_returns_correct_type(self, calculator):
        """Test that get_input_model returns the correct type."""
        input_model = calculator.get_input_model()
        assert input_model is PreventBaseInput

    def test_json_schema_accessible(self, calculator):
        """Test that JSON schema is accessible."""
        schema = calculator.get_input_schema()
        assert isinstance(schema, dict)
        assert "properties" in schema
        assert "age" in schema["properties"]
        assert "sex" in schema["properties"]