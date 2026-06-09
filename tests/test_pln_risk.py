"""Tests for PLN R14del Risk Calculator."""

import math
from typing import Any, Dict

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.pln_risk import (
    PlnRiskCalculator,
    PlnRiskInput,
    _MODEL_COEFFS,
)


@pytest.fixture
def calculator() -> PlnRiskCalculator:
    return PlnRiskCalculator()


class TestPlnRiskCalculatorProperties:
    def test_name(self, calculator):
        assert calculator.name == "pln_risk"

    def test_description(self, calculator):
        assert "5-year risk" in calculator.description
        assert "PLN" in calculator.description
        assert "ventricular arrhythmia" in calculator.description

    def test_score_unit(self, calculator):
        assert calculator.score_unit == "percentage"

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is PlnRiskInput


class TestPlnRiskInputModel:
    def test_valid_input(self):
        input_data = PlnRiskInput(
            lvef=55.0,
            twi_count=2,
            low_amplitude_qrs=False,
            pvc_burden=100.0,
        )
        assert input_data.lvef == 55.0
        assert input_data.twi_count == 2
        assert input_data.low_amplitude_qrs is False
        assert input_data.pvc_burden == 100.0

    def test_valid_input_low_amplitude_true(self):
        input_data = PlnRiskInput(
            lvef=40.0,
            twi_count=4,
            low_amplitude_qrs=True,
            pvc_burden=500.0,
        )
        assert input_data.low_amplitude_qrs is True

    def test_lvef_below_minimum(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=5.0,
                twi_count=0,
                low_amplitude_qrs=False,
                pvc_burden=100.0,
            )

    def test_lvef_above_maximum(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=95.0,
                twi_count=0,
                low_amplitude_qrs=False,
                pvc_burden=100.0,
            )

    def test_lvef_at_minimum(self):
        input_data = PlnRiskInput(
            lvef=10.0,
            twi_count=0,
            low_amplitude_qrs=False,
            pvc_burden=100.0,
        )
        assert input_data.lvef == 10.0

    def test_lvef_at_maximum(self):
        input_data = PlnRiskInput(
            lvef=90.0,
            twi_count=0,
            low_amplitude_qrs=False,
            pvc_burden=100.0,
        )
        assert input_data.lvef == 90.0

    def test_twi_count_below_minimum(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=55.0,
                twi_count=-1,
                low_amplitude_qrs=False,
                pvc_burden=100.0,
            )

    def test_twi_count_above_maximum(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=55.0,
                twi_count=13,
                low_amplitude_qrs=False,
                pvc_burden=100.0,
            )

    def test_twi_count_at_maximum(self):
        input_data = PlnRiskInput(
            lvef=55.0,
            twi_count=12,
            low_amplitude_qrs=False,
            pvc_burden=100.0,
        )
        assert input_data.twi_count == 12

    def test_pvc_burden_zero(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=55.0,
                twi_count=0,
                low_amplitude_qrs=False,
                pvc_burden=0.0,
            )

    def test_pvc_burden_negative(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=55.0,
                twi_count=0,
                low_amplitude_qrs=False,
                pvc_burden=-10.0,
            )

    def test_missing_required_field_lvef(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                twi_count=0,
                low_amplitude_qrs=False,
                pvc_burden=100.0,
            )

    def test_missing_required_field_pvc_burden(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=55.0,
                twi_count=0,
                low_amplitude_qrs=False,
            )

    def test_default_low_amplitude_qrs_false(self):
        input_data = PlnRiskInput(
            lvef=55.0,
            twi_count=0,
            low_amplitude_qrs=False,
            pvc_burden=100.0,
        )
        assert input_data.low_amplitude_qrs is False


class TestPlnRiskCalculate:
    def test_calculation_low_risk(self, calculator):
        """Test calculation with low-risk profile."""
        result = calculator.calculate({
            "lvef": 60.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 50.0,
        })
        assert result.score_type == "percentage"
        assert result.risk_level == "low"
        assert result.score < 5.0

    def test_calculation_high_risk(self, calculator):
        """Test calculation with high-risk profile."""
        result = calculator.calculate({
            "lvef": 25.0,
            "twi_count": 8,
            "low_amplitude_qrs": True,
            "pvc_burden": 1000.0,
        })
        assert result.score_type == "percentage"
        assert result.risk_level == "high"
        assert result.score > 15.0

    def test_calculation_intermediate_risk(self, calculator):
        """Test calculation with intermediate-risk profile."""
        result = calculator.calculate({
            "lvef": 45.0,
            "twi_count": 3,
            "low_amplitude_qrs": True,
            "pvc_burden": 200.0,
        })
        assert result.score_type == "percentage"
        assert result.risk_level == "intermediate"

    def test_calculation_formula_correctness(self, calculator):
        """Verify the calculation matches the published formula."""
        lvef = 50.0
        twi = 2
        low_amp = False
        pvc = 100.0

        c = _MODEL_COEFFS
        expected_pi = (
            c["lvef"] * lvef
            + c["twi"] * twi
            + c["low_amp_qrs"] * int(low_amp)
            + c["pvc_burden_log"] * math.log(pvc)
            + c["intercept"]
        )
        expected_risk = (1 - (c["baseline_survival"] ** math.exp(expected_pi))) * 100

        result = calculator.calculate({
            "lvef": lvef,
            "twi_count": twi,
            "low_amplitude_qrs": low_amp,
            "pvc_burden": pvc,
        })

        assert abs(result.score - round(expected_risk, 2)) < 0.01

    def test_higher_lvef_lower_risk(self, calculator):
        """Higher LVEF should result in lower risk (negative coefficient)."""
        result_low_lvef = calculator.calculate({
            "lvef": 30.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        })
        result_high_lvef = calculator.calculate({
            "lvef": 70.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        })
        assert result_high_lvef.score < result_low_lvef.score

    def test_higher_twi_higher_risk(self, calculator):
        """More T-wave inversions should increase risk."""
        result_low_twi = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        })
        result_high_twi = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 6,
            "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        })
        assert result_high_twi.score > result_low_twi.score

    def test_low_amplitude_qrs_increases_risk(self, calculator):
        """Low amplitude QRS should increase risk."""
        result_no_low_amp = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 2,
            "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        })
        result_with_low_amp = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 2,
            "low_amplitude_qrs": True,
            "pvc_burden": 100.0,
        })
        assert result_with_low_amp.score > result_no_low_amp.score

    def test_higher_pvc_burden_higher_risk(self, calculator):
        """Higher PVC burden should increase risk."""
        result_low_pvc = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 10.0,
        })
        result_high_pvc = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 5000.0,
        })
        assert result_high_pvc.score > result_low_pvc.score

    def test_validation_error_on_invalid_input(self, calculator):
        """Test that invalid input raises ValidationError."""
        with pytest.raises(ValidationError):
            calculator.calculate({
                "lvef": 100.0,
                "twi_count": 0,
                "pvc_burden": 100.0,
            })


class TestGetRiskLevel:
    def test_low_risk(self, calculator):
        assert calculator._get_risk_level(1.0, validated_input=None) == "low"
        assert calculator._get_risk_level(4.9, validated_input=None) == "low"

    def test_intermediate_risk(self, calculator):
        assert calculator._get_risk_level(5.0, validated_input=None) == "intermediate"
        assert calculator._get_risk_level(10.0, validated_input=None) == "intermediate"
        assert calculator._get_risk_level(15.0, validated_input=None) == "intermediate"

    def test_high_risk(self, calculator):
        assert calculator._get_risk_level(15.1, validated_input=None) == "high"
        assert calculator._get_risk_level(30.0, validated_input=None) == "high"

    def test_boundary_exact_5(self, calculator):
        assert calculator._get_risk_level(5.0, validated_input=None) == "intermediate"

    def test_boundary_exact_15(self, calculator):
        assert calculator._get_risk_level(15.0, validated_input=None) == "intermediate"