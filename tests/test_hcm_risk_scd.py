"""Tests for HCM Risk-SCD calculator."""

import math
import pytest
from pydantic import ValidationError
from cardioriskmcp.calculators.hcm_risk_scd import HcmRiskScdCalculator, HcmRiskScdInput
from cardioriskmcp.core.base import CalculatorResult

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


class TestInputModel:
    """Tests for the HcmRiskScdInput Pydantic model directly."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }
        if overrides:
            data.update(overrides)
        return data

    def test_valid_input_all_fields(self):
        result = HcmRiskScdInput.model_validate(self._valid_data())
        assert result.age == 30
        assert result.max_wall_thickness == 20.0
        assert result.family_history_scd is False

    def test_valid_input_all_risk_factors_positive(self):
        data = self._valid_data({
            "age": 25, "max_wall_thickness": 25.0, "la_diameter": 45.0,
            "max_lvot_gradient": 50.0, "family_history_scd": True,
            "nsvt": True, "unexplained_syncope": True,
        })
        result = HcmRiskScdInput.model_validate(data)
        assert result.family_history_scd is True
        assert result.nsvt is True

    def test_required_boolean_fields(self):
        """Boolean risk factor fields are required."""
        data = self._valid_data()
        del data["family_history_scd"]
        del data["nsvt"]
        del data["unexplained_syncope"]
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(data)

    def test_age_too_low(self):
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(self._valid_data({"age": 15}))

    def test_age_too_high(self):
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(self._valid_data({"age": 116}))

    def test_age_boundary_min(self):
        assert HcmRiskScdInput.model_validate(self._valid_data({"age": 16})).age == 16

    def test_max_wall_thickness_must_be_positive(self):
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(self._valid_data({"max_wall_thickness": 0}))

    def test_la_diameter_must_be_positive(self):
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(self._valid_data({"la_diameter": 0}))

    def test_max_lvot_gradient_can_be_zero(self):
        """LVOT gradient can be zero (no obstruction)."""
        assert HcmRiskScdInput.model_validate(self._valid_data({"max_lvot_gradient": 0})).max_lvot_gradient == 0

    def test_negative_lvot_gradient_rejected(self):
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(self._valid_data({"max_lvot_gradient": -1.0}))


class TestCalculate:
    """Tests for HCM Risk-SCD score calculation."""

    def _valid_data(self, overrides=None):
        data = {
            "age": 30,
            "max_wall_thickness": 20.0,
            "la_diameter": 40.0,
            "max_lvot_gradient": 30.0,
            "family_history_scd": False,
            "nsvt": False,
            "unexplained_syncope": False,
        }
        if overrides:
            data.update(overrides)
        return data

    def test_low_risk_patient(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 40, "max_wall_thickness": 15.0, "la_diameter": 30.0,
            "max_lvot_gradient": 10.0,
        }))
        assert 0 <= result.score <= 100
        assert result.risk_level == "low"

    def test_high_risk_patient(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 20, "max_wall_thickness": 35.0, "la_diameter": 55.0,
            "max_lvot_gradient": 100.0, "family_history_scd": True,
            "nsvt": True, "unexplained_syncope": True,
        }))
        assert result.score > 0
        assert result.risk_level in ("intermediate", "high")

    def test_wall_thickness_cap_applied(self, calculator):
        """Wall thickness > 35mm is capped at 35mm."""
        base = self._valid_data()
        result_35 = calculator.calculate({**base, "max_wall_thickness": 35.0})
        result_50 = calculator.calculate({**base, "max_wall_thickness": 50.0})
        assert result_35.score == result_50.score

    def test_higher_wall_thickness_increases_risk(self, calculator):
        base = self._valid_data()
        assert calculator.calculate({**base, "max_wall_thickness": 30.0}).score > calculator.calculate({**base, "max_wall_thickness": 15.0}).score

    def test_family_history_increases_risk(self, calculator):
        base = self._valid_data()
        assert calculator.calculate({**base, "family_history_scd": True}).score > calculator.calculate({**base, "family_history_scd": False}).score

    def test_nsvt_increases_risk(self, calculator):
        base = self._valid_data()
        assert calculator.calculate({**base, "nsvt": True}).score > calculator.calculate({**base, "nsvt": False}).score

    def test_unexplained_syncope_increases_risk(self, calculator):
        base = self._valid_data()
        assert calculator.calculate({**base, "unexplained_syncope": True}).score > calculator.calculate({**base, "unexplained_syncope": False}).score

    def test_higher_la_diameter_increases_risk(self, calculator):
        base = self._valid_data()
        assert calculator.calculate({**base, "la_diameter": 55.0}).score > calculator.calculate({**base, "la_diameter": 30.0}).score

    def test_higher_lvot_gradient_increases_risk(self, calculator):
        base = self._valid_data()
        assert calculator.calculate({**base, "max_lvot_gradient": 80.0}).score > calculator.calculate({**base, "max_lvot_gradient": 10.0}).score

    def test_older_age_decreases_risk(self, calculator):
        """Older age has a negative coefficient, decreasing risk."""
        base = self._valid_data()
        assert calculator.calculate({**base, "age": 80}).score < calculator.calculate({**base, "age": 20}).score

    def test_boundary_age_16(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 16, "max_wall_thickness": 15.0, "la_diameter": 30.0, "max_lvot_gradient": 10.0,
        }))
        assert result.score >= 0

    def test_boundary_age_115(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 115, "max_wall_thickness": 15.0, "la_diameter": 30.0, "max_lvot_gradient": 10.0,
        }))
        assert result.score >= 0


class TestGetRiskLevel:
    """Tests for risk level classification."""

    @pytest.fixture
    def calc(self):
        return HcmRiskScdCalculator()

    def test_low_risk_boundary(self, calc):
        assert calc._get_risk_level(3.99, validated_input=None) == "low"

    def test_intermediate_at_4(self, calc):
        assert calc._get_risk_level(4.0, validated_input=None) == "intermediate"

    def test_high_at_6(self, calc):
        assert calc._get_risk_level(6.0, validated_input=None) == "high"

    def test_high_elevated(self, calc):
        assert calc._get_risk_level(30.0, validated_input=None) == "high"


class TestReferenceVerification:
    """Manual verification against reference implementation."""

    def _manual_risk(self, age, mwt, la, lvot, fh, nsvt, syncope):
        """Compute expected risk manually."""
        mwt = min(mwt, _MAX_WALL_THICKNESS_CAP)
        pi = (
            _COEFF_MAX_WALL_THICKNESS * mwt
            + _COEFF_MAX_WALL_THICKNESS_SQ * (mwt ** 2)
            + _COEFF_LA_DIAMETER * la
            + _COEFF_MAX_LVOT_GRADIENT * lvot
            + _COEFF_FAMILY_HISTORY_SCD * fh
            + _COEFF_NSVT * nsvt
            + _COEFF_UNEXPLAINED_SYNOPE * syncope
            + _COEFF_AGE * age
        )
        return (1 - _BASELINE_SURVIVAL ** math.exp(pi)) * 100

    def test_reference_example_moderate_risk(self):
        expected = self._manual_risk(30, 25, 45, 50, 0, 0, 1)
        result = HcmRiskScdCalculator().calculate({
            "age": 30, "max_wall_thickness": 25.0, "la_diameter": 45.0,
            "max_lvot_gradient": 50.0, "family_history_scd": False,
            "nsvt": False, "unexplained_syncope": True,
        })
        assert abs(result.score - expected) < 0.01

    def test_all_risk_factors_positive(self):
        expected = self._manual_risk(25, 30, 50, 80, 1, 1, 1)
        result = HcmRiskScdCalculator().calculate({
            "age": 25, "max_wall_thickness": 30.0, "la_diameter": 50.0,
            "max_lvot_gradient": 80.0, "family_history_scd": True,
            "nsvt": True, "unexplained_syncope": True,
        })
        assert abs(result.score - expected) < 0.01

    def test_wall_thickness_cap_verification(self):
        """Wall thickness > 35 is capped in manual calc too."""
        expected = self._manual_risk(30, 40, 40, 30, 0, 0, 0)
        result = HcmRiskScdCalculator().calculate({
            "age": 30, "max_wall_thickness": 40.0, "la_diameter": 40.0,
            "max_lvot_gradient": 30.0, "family_history_scd": False,
            "nsvt": False, "unexplained_syncope": False,
        })
        assert abs(result.score - expected) < 0.01