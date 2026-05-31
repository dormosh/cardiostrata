"""Tests for HCM Risk-SCD calculator."""

import math
import pytest
from pydantic import ValidationError
from cardiomcp.calculators.hcm_risk_scd import HcmRiskScdCalculator, HcmRiskScdInput
from cardiomcp.core.base import CalculatorResult

# Model coefficients for manual verification
_COEFF_MAX_WALL_THICKNESS = 0.15939858
_COEFF_MAX_WALL_THICKNESS_SQ = -0.00294271
_COEFF_LA_DIAMETER = 0.0259082
_COEFF_MAX_LVOT_GRADIENT = 0.00446131
_COEFF_FAMILY_HISTORY_SCD = 0.4583082
_COEFF_NSVT = 0.82639195
_COEFF_UNEXPLAINED_SYNOPE = 0.71650361
_COEFF_AGE = -0.01799934
_BASELINE_SURVIVAL = 0.998
_MAX_WALL_THICKNESS_CAP = 35


@pytest.fixture
def calculator():
    return HcmRiskScdCalculator()


# =========================================================
# Calculator metadata
# =========================================================

class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "hcm_risk_scd"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0

    def test_score_unit_is_percentage(self, calculator):
        assert calculator.score_unit == "percentage"


# =========================================================
# HcmRiskScdInput model validation
# =========================================================

class TestInputModel:
    def test_valid_input_all_fields(self):
        data = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }
        result = HcmRiskScdInput.model_validate(data)
        assert result.age == 30
        assert result.max_wall_thickness == 20.0
        assert result.la_diameter == 40.0
        assert result.max_lvot_gradient == 30.0
        assert result.family_history_scd is False
        assert result.nsvt is False
        assert result.unexplained_syncope is False

    def test_valid_input_all_risk_factors_positive(self):
        data = {
            "age": 25,
            "max_wall_thickness": 25.0,
            "la_diameter": 45.0,
            "max_lvot_gradient": 50.0,
            "family_history_scd": True,
            "nsvt": True,
            "unexplained_syncope": True,
        }
        result = HcmRiskScdInput.model_validate(data)
        assert result.family_history_scd is True
        assert result.nsvt is True
        assert result.unexplained_syncope is True

    def test_default_boolean_fields(self):
        """Boolean risk factor fields default to False."""
        data = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
        }
        result = HcmRiskScdInput.model_validate(data)
        assert result.family_history_scd is False
        assert result.nsvt is False
        assert result.unexplained_syncope is False

    def test_age_too_low(self):
        data = {
            "age": 15,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
        }
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(data)

    def test_age_too_high(self):
        data = {
            "age": 116,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
        }
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(data)

    def test_age_boundary_min(self):
        """Age 16 is the minimum valid age."""
        data = {
            "age": 16,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
        }
        result = HcmRiskScdInput.model_validate(data)
        assert result.age == 16

    def test_age_boundary_max(self):
        """Age 115 is the maximum valid age."""
        data = {
            "age": 115,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
        }
        result = HcmRiskScdInput.model_validate(data)
        assert result.age == 115

    def test_max_wall_thickness_must_be_positive(self):
        data = {
            "age": 30,
            "max_wall_thickness": 0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
        }
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(data)

    def test_la_diameter_must_be_positive(self):
        data = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 0,
            "max_lvot_gradient": 30.0,
        }
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(data)

    def test_max_lvot_gradient_can_be_zero(self):
        """LVOT gradient can be zero (no obstruction)."""
        data = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 0,
        }
        result = HcmRiskScdInput.model_validate(data)
        assert result.max_lvot_gradient == 0

    def test_negative_lvot_gradient_rejected(self):
        data = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": -1.0,
        }
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(data)


# =========================================================
# Calculator output tests
# =========================================================

class TestCalculate:
    def test_low_risk_patient(self, calculator):
        """Young patient with minimal risk factors should have low risk."""
        input_data = {
            "age": 40,
            "max_wall_thickness": 15.0,
            "la_diameter": 30.0,
            "max_lvot_gradient": 10.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }
        result = calculator.calculate(input_data)

        assert isinstance(result, CalculatorResult)
        assert result.score >= 0
        assert result.score <= 100
        assert result.risk_level == "low"

    def test_high_risk_patient(self, calculator):
        """Patient with all risk factors should have high risk."""
        input_data = {
            "age": 20,
            "max_wall_thickness": 35.0,
            "la_diameter": 55.0,
            "max_lvot_gradient": 100.0,
            "family_history_scd": True,
            "nsvt": True,
            "unexplained_syncope": True,
        }
        result = calculator.calculate(input_data)

        assert result.score > 0
        assert result.risk_level in ("intermediate", "high")

    def test_wall_thickness_cap_applied(self, calculator):
        """Wall thickness above 35mm should be capped at 35mm in calculation."""
        input_base = {
            "age": 30,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }

        result_35 = calculator.calculate({**input_base, "max_wall_thickness": 35.0})
        result_50 = calculator.calculate({**input_base, "max_wall_thickness": 50.0})

        # Both should produce the same score since 50 is capped to 35
        assert result_35.score == result_50.score

    def test_higher_wall_thickness_increases_risk(self, calculator):
        """Higher wall thickness (below cap) should increase risk."""
        input_base = {
            "age": 30,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }

        result_thin = calculator.calculate({**input_base, "max_wall_thickness": 15.0})
        result_thick = calculator.calculate({**input_base, "max_wall_thickness": 30.0})

        assert result_thick.score > result_thin.score

    def test_family_history_increases_risk(self, calculator):
        """Family history of SCD should increase risk."""
        input_base = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "nsvt": False,
            "unexplained_syncope": False,
        }

        result_no_fh = calculator.calculate({**input_base, "family_history_scd": False})
        result_fh = calculator.calculate({**input_base, "family_history_scd": True})

        assert result_fh.score > result_no_fh.score

    def test_nsvt_increases_risk(self, calculator):
        """NSVT should increase risk."""
        input_base = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "unexplained_syncope": False,
        }

        result_no_nsvt = calculator.calculate({**input_base, "nsvt": False})
        result_nsvt = calculator.calculate({**input_base, "nsvt": True})

        assert result_nsvt.score > result_no_nsvt.score

    def test_unexplained_syncope_increases_risk(self, calculator):
        """Unexplained syncope should increase risk."""
        input_base = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "nsvt": False,
        }

        result_no_syncope = calculator.calculate({**input_base, "unexplained_syncope": False})
        result_syncope = calculator.calculate({**input_base, "unexplained_syncope": True})

        assert result_syncope.score > result_no_syncope.score

    def test_higher_la_diameter_increases_risk(self, calculator):
        """Higher LA diameter should increase risk."""
        input_base = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }

        result_small_la = calculator.calculate({**input_base, "la_diameter": 30.0})
        result_large_la = calculator.calculate({**input_base, "la_diameter": 55.0})

        assert result_large_la.score > result_small_la.score

    def test_higher_lvot_gradient_increases_risk(self, calculator):
        """Higher LVOT gradient should increase risk."""
        input_base = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }

        result_low_grad = calculator.calculate({**input_base, "max_lvot_gradient": 10.0})
        result_high_grad = calculator.calculate({**input_base, "max_lvot_gradient": 80.0})

        assert result_high_grad.score > result_low_grad.score

    def test_older_age_decreases_risk(self, calculator):
        """Older age has a negative coefficient, decreasing risk."""
        input_base = {
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }

        result_young = calculator.calculate({**input_base, "age": 20})
        result_old = calculator.calculate({**input_base, "age": 80})

        assert result_old.score < result_young.score

    def test_risk_score_is_non_negative(self, calculator):
        """Score should be a non-negative percentage."""
        input_data = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }
        result = calculator.calculate(input_data)

        assert result.score >= 0
        assert result.score <= 100

    def test_boundary_age_16(self, calculator):
        """Test with age exactly at minimum boundary."""
        input_data = {
            "age": 16,
            "max_wall_thickness": 15.0,
            "la_diameter": 30.0,
            "max_lvot_gradient": 10.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }
        result = calculator.calculate(input_data)
        assert result.score >= 0

    def test_boundary_age_115(self, calculator):
        """Test with age exactly at maximum boundary."""
        input_data = {
            "age": 115,
            "max_wall_thickness": 15.0,
            "la_diameter": 30.0,
            "max_lvot_gradient": 10.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }
        result = calculator.calculate(input_data)
        assert result.score >= 0


# =========================================================
# Risk level boundary tests
# =========================================================

class TestGetRiskLevel:
    def test_low_risk_boundary(self):
        """Risk just below 4% is low."""
        assert HcmRiskScdCalculator._get_risk_level(3.99) == "low"

    def test_low_risk_zero(self):
        """Risk of 0% is low."""
        assert HcmRiskScdCalculator._get_risk_level(0.0) == "low"

    def test_intermediate_risk_at_4(self):
        """Risk at exactly 4% is intermediate."""
        assert HcmRiskScdCalculator._get_risk_level(4.0) == "intermediate"

    def test_intermediate_risk_at_5_99(self):
        """Risk at 5.99% is intermediate."""
        assert HcmRiskScdCalculator._get_risk_level(5.99) == "intermediate"

    def test_high_risk_at_6(self):
        """Risk at exactly 6% is high."""
        assert HcmRiskScdCalculator._get_risk_level(6.0) == "high"

    def test_high_risk_elevated(self):
        """High risk at elevated percentages."""
        assert HcmRiskScdCalculator._get_risk_level(15.0) == "high"
        assert HcmRiskScdCalculator._get_risk_level(30.0) == "high"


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
            "max_wall_thickness",
            "la_diameter",
            "max_lvot_gradient",
            "family_history_scd",
            "nsvt",
            "unexplained_syncope",
        }
        assert expected_fields.issubset(properties.keys())

    def test_schema_has_required_fields(self, calculator):
        schema = calculator.get_input_schema()
        required = schema.get("required", [])
        expected_required = {
            "age",
            "max_wall_thickness",
            "la_diameter",
            "max_lvot_gradient",
        }
        assert expected_required.issubset(set(required))

    def test_boolean_fields_not_required(self, calculator):
        """Boolean fields have defaults and should not be in required."""
        schema = calculator.get_input_schema()
        required = schema.get("required", [])
        assert "family_history_scd" not in required
        assert "nsvt" not in required
        assert "unexplained_syncope" not in required


# =========================================================
# Calculator registration tests
# =========================================================

class TestGetInputModel:
    def test_get_input_model_returns_hcm_risk_scd_input(self, calculator):
        model_class = calculator.get_input_model()
        assert model_class is HcmRiskScdInput

    def test_input_model_validates_correctly(self, calculator):
        model_class = calculator.get_input_model()
        data = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }
        instance = model_class.model_validate(data)
        assert isinstance(instance, HcmRiskScdInput)


# =========================================================
# Manual verification against reference implementation
# =========================================================

class TestReferenceVerification:
    def test_reference_example_manual_calculation(self):
        """Manually verify calculation against the R code formula.

        Using a patient with moderate risk factors:
        age=30, mwt=25, la=45, lvot=50, fh=False, nsvt=False, syncope=True
        """
        age = 30
        mwt = min(25.0, _MAX_WALL_THICKNESS_CAP)
        la = 45.0
        lvot = 50.0
        fh = 0
        nsvt = 0
        syncope = 1

        # Manual calculation following R code
        prognostic_index = (
            _COEFF_MAX_WALL_THICKNESS * mwt
            + _COEFF_MAX_WALL_THICKNESS_SQ * (mwt ** 2)
            + _COEFF_LA_DIAMETER * la
            + _COEFF_MAX_LVOT_GRADIENT * lvot
            + _COEFF_FAMILY_HISTORY_SCD * fh
            + _COEFF_NSVT * nsvt
            + _COEFF_UNEXPLAINED_SYNOPE * syncope
            + _COEFF_AGE * age
        )

        risk_scd_5yr = 1 - (_BASELINE_SURVIVAL ** math.exp(prognostic_index))
        expected_risk = risk_scd_5yr * 100

        # Now verify calculator produces matching score
        calculator = HcmRiskScdCalculator()
        input_data = {
            "age": 30,
            "max_wall_thickness": 25.0,
            "la_diameter": 45.0,
            "max_lvot_gradient": 50.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": True,
        }
        result = calculator.calculate(input_data)

        assert abs(result.score - expected_risk) < 0.01

    def test_all_risk_factors_positive_manual(self):
        """Verify with all risk factors positive."""
        age = 25
        mwt = min(30.0, _MAX_WALL_THICKNESS_CAP)
        la = 50.0
        lvot = 80.0
        fh = 1
        nsvt = 1
        syncope = 1

        prognostic_index = (
            _COEFF_MAX_WALL_THICKNESS * mwt
            + _COEFF_MAX_WALL_THICKNESS_SQ * (mwt ** 2)
            + _COEFF_LA_DIAMETER * la
            + _COEFF_MAX_LVOT_GRADIENT * lvot
            + _COEFF_FAMILY_HISTORY_SCD * fh
            + _COEFF_NSVT * nsvt
            + _COEFF_UNEXPLAINED_SYNOPE * syncope
            + _COEFF_AGE * age
        )

        risk_scd_5yr = 1 - (_BASELINE_SURVIVAL ** math.exp(prognostic_index))
        expected_risk = risk_scd_5yr * 100

        calculator = HcmRiskScdCalculator()
        input_data = {
            "age": 25,
            "max_wall_thickness": 30.0,
            "la_diameter": 50.0,
            "max_lvot_gradient": 80.0,
            "family_history_scd": True,
            "nsvt": True,
            "unexplained_syncope": True,
        }
        result = calculator.calculate(input_data)

        assert abs(result.score - expected_risk) < 0.01

    def test_wall_thickness_cap_verification(self):
        """Verify the wall thickness cap is correctly applied."""
        # When wall thickness > 35, it should be capped
        age = 30
        mwt_raw = 40.0
        mwt_capped = min(mwt_raw, _MAX_WALL_THICKNESS_CAP)
        la = 40.0
        lvot = 30.0

        prognostic_index = (
            _COEFF_MAX_WALL_THICKNESS * mwt_capped
            + _COEFF_MAX_WALL_THICKNESS_SQ * (mwt_capped ** 2)
            + _COEFF_LA_DIAMETER * la
            + _COEFF_MAX_LVOT_GRADIENT * lvot
            + _COEFF_AGE * age
        )

        risk_scd_5yr = 1 - (_BASELINE_SURVIVAL ** math.exp(prognostic_index))
        expected_risk = risk_scd_5yr * 100

        calculator = HcmRiskScdCalculator()
        input_data = {
            "age": 30,
            "max_wall_thickness": 40.0,  # Above cap
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
        }
        result = calculator.calculate(input_data)

        assert abs(result.score - expected_risk) < 0.01