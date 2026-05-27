"""Tests for PREVENT 10-year base cardiovascular risk calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.prevent_base10y import (
    PreventBase10yCalculator,
    PreventBase10yInput,
    PreventOutcome,
)
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return PreventBase10yCalculator()


class TestPreventBase10yCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "prevent_cvd_base10y"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


class TestPreventBase10yInput:
    """Tests for the PreventBase10yInput Pydantic model directly."""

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
        result = PreventBase10yInput.model_validate(data)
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
        result = PreventBase10yInput.model_validate(data)
        assert result.sex == "male"

        data["sex"] = "f"
        result = PreventBase10yInput.model_validate(data)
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
        result = PreventBase10yInput.model_validate(data)
        assert result.chol_unit == "mg/dl"

        data["chol_unit"] = "mmol/L"
        result = PreventBase10yInput.model_validate(data)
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
        result = PreventBase10yInput.model_validate(data)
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
            PreventBase10yInput.model_validate(data)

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
            PreventBase10yInput.model_validate(data)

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
            PreventBase10yInput.model_validate(data)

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
            PreventBase10yInput.model_validate(data)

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
            PreventBase10yInput.model_validate(data)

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
            PreventBase10yInput.model_validate(data)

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
            PreventBase10yInput.model_validate(data)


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
            "outcome": "ascvd",
        }
        result = calculator.calculate(input_data)

        # Verify result type
        assert isinstance(result, CalculatorResult)

        # Verify score is a probability (0-100)
        assert 0 <= result.score <= 100

        # Verify risk level is set
        assert result.risk_level in ("low", "intermediate", "moderate", "high")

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
            "outcome": "ascvd",
        }
        result = calculator.calculate(input_data)

        assert isinstance(result, CalculatorResult)
        assert 0 <= result.score <= 100
        assert result.risk_level in ("moderate", "high")



# Shared base input data for outcome tests
_BASE_INPUT = {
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


class TestPreventOutcomeField:
    """Tests for the PreventOutcome enum and input validation."""

    def test_default_outcome_is_total_cvd(self):
        """When outcome is not specified, it defaults to total_cvd."""
        result = PreventBase10yInput.model_validate(_BASE_INPUT)
        assert result.outcome == PreventOutcome.TOTAL_CVD
        assert result.outcome == "total_cvd"

    def test_each_outcome_value(self):
        """All 5 enum values are accepted."""
        for outcome in PreventOutcome:
            data = {**_BASE_INPUT, "outcome": outcome}
            result = PreventBase10yInput.model_validate(data)
            assert result.outcome == outcome

    def test_outcome_string_value(self):
        """String outcome values are accepted."""
        for outcome in PreventOutcome:
            data = {**_BASE_INPUT, "outcome": outcome.value}
            result = PreventBase10yInput.model_validate(data)
            assert result.outcome == outcome

    def test_outcome_case_insensitive(self):
        """Outcome values are case-insensitive."""
        data = {**_BASE_INPUT, "outcome": "ASCVD"}
        result = PreventBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.ASCVD

        data = {**_BASE_INPUT, "outcome": "Stroke"}
        result = PreventBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.STROKE

    def test_outcome_snake_case(self):
        """Snake case outcome values are accepted."""
        data = {**_BASE_INPUT, "outcome": "heart_failure"}
        result = PreventBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.HEART_FAILURE

        data = {**_BASE_INPUT, "outcome": "total_cvd"}
        result = PreventBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.TOTAL_CVD

    def test_outcome_hyphen_case(self):
        """Hyphen-separated outcome values are normalized to snake_case."""
        data = {**_BASE_INPUT, "outcome": "heart-failure"}
        result = PreventBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.HEART_FAILURE

    def test_outcome_space_separated(self):
        """Space-separated outcome values are normalized to snake_case."""
        data = {**_BASE_INPUT, "outcome": "heart failure"}
        result = PreventBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.HEART_FAILURE

    def test_invalid_outcome_raises(self):
        """Invalid outcome values raise ValidationError."""
        data = {**_BASE_INPUT, "outcome": "diabetes"}
        with pytest.raises(ValidationError):
            PreventBase10yInput.model_validate(data)

        data = {**_BASE_INPUT, "outcome": "all"}
        with pytest.raises(ValidationError):
            PreventBase10yInput.model_validate(data)


class TestPreventCalculateByOutcome:
    """Tests that each outcome returns a valid score."""

    def test_ascvd_outcome(self, calculator):
        """ASCVD outcome returns a different score from total_cvd."""
        total_cvd_result = calculator.calculate({**_BASE_INPUT})
        ascvd_result = calculator.calculate({**_BASE_INPUT, "outcome": "ascvd"})

        assert isinstance(ascvd_result, CalculatorResult)
        assert 0 <= ascvd_result.score <= 100
        # ASCVD and total CVD should differ for this input
        assert ascvd_result.score != total_cvd_result.score

    def test_stroke_outcome(self, calculator):
        """Stroke outcome returns a valid probability."""
        result = calculator.calculate({**_BASE_INPUT, "outcome": "stroke"})
        assert isinstance(result, CalculatorResult)
        assert 0 <= result.score <= 100

    def test_heart_failure_outcome(self, calculator):
        """Heart failure outcome returns a valid probability."""
        result = calculator.calculate({**_BASE_INPUT, "outcome": "heart_failure"})
        assert isinstance(result, CalculatorResult)
        assert 0 <= result.score <= 100

    def test_chd_outcome(self, calculator):
        """CHD outcome returns a valid probability."""
        result = calculator.calculate({**_BASE_INPUT, "outcome": "chd"})
        assert isinstance(result, CalculatorResult)
        assert 0 <= result.score <= 100

    def test_all_outcomes_valid_range(self, calculator):
        """All outcomes return probabilities in [0, 1]."""
        for outcome in PreventOutcome:
            result = calculator.calculate({**_BASE_INPUT, "outcome": outcome})
            assert 0 <= result.score <= 100, f"Score out of range for {outcome}"

    def test_all_outcomes_produce_different_scores(self, calculator):
        """Each outcome produces a distinct score (different equations)."""
        scores = {}
        for outcome in PreventOutcome:
            result = calculator.calculate({**_BASE_INPUT, "outcome": outcome})
            scores[outcome] = result.score

        # All 5 scores should be different (they use different coefficient sets)
        assert len(set(scores.values())) == 5, (
            f"Expected 5 distinct scores, got: {scores}"
        )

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
        assert 0 <= result.score <= 100


    def test_input_model_returns_correct_type(self, calculator):
        """Test that get_input_model returns the correct type."""
        input_model = calculator.get_input_model()
        assert input_model is PreventBase10yInput

    def test_json_schema_accessible(self, calculator):
        """Test that JSON schema is accessible."""
        schema = calculator.get_input_schema()
        assert isinstance(schema, dict)
        assert "properties" in schema
        assert "age" in schema["properties"]
        assert "sex" in schema["properties"]