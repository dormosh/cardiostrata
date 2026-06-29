"""Tests for LMNA-Risk VTA calculator."""

import math
import pytest
from pydantic import ValidationError
from cardioriskmcp.calculators.lmna_risk_vta import LmnaRiskVtaCalculator, LmnaRiskVtaInput
from cardioriskmcp.core.base import CalculatorResult

# Model coefficients for manual verification
_COEFFS = {
    "sex_male": 0.51573542,
    "non_missense_mutation": 0.56318475,
    "avblock_1st_degree": 0.85513823,
    "avblock_high_degree": 1.05127326,
    "nsvt": 0.76692653,
    "lvef": 0.01949484,
    "baseline_survival_5yr": 0.8884505,
}


@pytest.fixture
def calculator():
    return LmnaRiskVtaCalculator()


class TestInputModel:
    """Tests for the LmnaRiskVtaInput Pydantic model directly."""

    def _valid_data(self, overrides=None):
        data = {
            "sex": "male",
            "non_missense_mutation": False,
            "av_block": "absent",
            "nsvt": False,
            "lvef": 55.0,
        }
        if overrides:
            data.update(overrides)
        return data

    def test_valid_input(self):
        result = LmnaRiskVtaInput.model_validate(self._valid_data())
        assert result.sex == "male"
        assert result.av_block == "absent"

    def _minimal(self, **kw):
        return {"sex": "male", "non_missense_mutation": False, "av_block": "absent", "nsvt": False, "lvef": 55.0, **kw}

    def test_sex_normalization_male(self):
        for val in ("male", "Male", "MALE", "m", "M"):
            result = LmnaRiskVtaInput.model_validate(self._minimal(sex=val))
            assert result.sex == "male"

    def test_sex_normalization_female(self):
        for val in ("female", "Female", "FEMALE", "f", "F"):
            result = LmnaRiskVtaInput.model_validate(self._minimal(sex=val))
            assert result.sex == "female"

    def test_sex_invalid(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(self._minimal(sex="other"))

    def test_av_block_normalization_absent(self):
        for val in ("absent", "Absent", "none", "no"):
            result = LmnaRiskVtaInput.model_validate(self._minimal(av_block=val))
            assert result.av_block == "absent"

    def test_av_block_normalization_1st_degree(self):
        for val in ("1st_degree", "1st degree", "1st-degree", "first_degree", "1"):
            result = LmnaRiskVtaInput.model_validate(self._minimal(av_block=val))
            assert result.av_block == "1st_degree"

    def test_av_block_normalization_high_degree(self):
        for val in ("high_degree", "high degree", "high-degree", "2nd_degree", "2"):
            result = LmnaRiskVtaInput.model_validate(self._minimal(av_block=val))
            assert result.av_block == "high_degree"

    def test_av_block_invalid(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(self._minimal(av_block="severe"))

    def test_lvef_boundary_min(self):
        result = LmnaRiskVtaInput.model_validate(self._valid_data({"lvef": 0}))
        assert result.lvef == 0

    def test_lvef_boundary_max(self):
        result = LmnaRiskVtaInput.model_validate(self._valid_data({"lvef": 100}))
        assert result.lvef == 100

    def test_lvef_negative_rejected(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(self._valid_data({"lvef": -1}))

    def test_lvef_over_100_rejected(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(self._valid_data({"lvef": 101}))

    def test_default_boolean_fields(self):
        data = self._valid_data()
        result = LmnaRiskVtaInput.model_validate(data)
        assert result.non_missense_mutation is False
        assert result.nsvt is False


class TestCalculate:
    """Tests for LMNA Risk VTA score calculation."""

    def _valid_data(self, overrides=None):
        data = {
            "sex": "male",
            "non_missense_mutation": False,
            "av_block": "absent",
            "nsvt": False,
            "lvef": 55.0,
        }
        if overrides:
            data.update(overrides)
        return data

    def test_low_risk_patient(self, calculator):
        result = calculator.calculate(self._valid_data({
            "sex": "female", "lvef": 60.0,
        }))
        assert 0 <= result.score <= 100
        assert result.risk_level == "low"

    def test_high_risk_patient(self, calculator):
        result = calculator.calculate(self._valid_data({
            "non_missense_mutation": True, "av_block": "high_degree",
            "nsvt": True, "lvef": 30.0,
        }))
        assert result.score > 0
        assert result.risk_level in ("intermediate", "high")

    def test_male_sex_increases_risk(self, calculator):
        base = self._valid_data({"av_block": "absent", "lvef": 55.0})
        assert calculator.calculate({**base, "sex": "male"}).score > calculator.calculate({**base, "sex": "female"}).score

    def test_non_missense_mutation_increases_risk(self, calculator):
        base = self._valid_data()
        assert calculator.calculate({**base, "non_missense_mutation": True}).score > calculator.calculate({**base, "non_missense_mutation": False}).score

    def test_av_block_risk_ordering(self, calculator):
        base = self._valid_data({"lvef": 55.0})
        absent = calculator.calculate({**base, "av_block": "absent"})
        first = calculator.calculate({**base, "av_block": "1st_degree"})
        high = calculator.calculate({**base, "av_block": "high_degree"})
        assert absent.score < first.score < high.score

    def test_higher_lvef_decreases_risk(self, calculator):
        base = self._valid_data()
        assert calculator.calculate({**base, "lvef": 65.0}).score < calculator.calculate({**base, "lvef": 35.0}).score

    def test_lvef_zero_extreme_risk(self, calculator):
        result = calculator.calculate({
            "sex": "male", "non_missense_mutation": True,
            "av_block": "high_degree", "nsvt": True, "lvef": 0,
        })
        assert result.risk_level == "high"


class TestReferenceVerification:
    """Manual verification against reference implementation."""

    def _expected_risk(self, pi):
        return (1.0 - _COEFFS["baseline_survival_5yr"] ** math.exp(pi)) * 100.0

    def test_female_no_risk_factors_lvef_60(self):
        pi = 0.0 - _COEFFS["lvef"] * 60.0
        expected = self._expected_risk(pi)
        result = LmnaRiskVtaCalculator().calculate({
            "sex": "female", "non_missense_mutation": False,
            "av_block": "absent", "nsvt": False, "lvef": 60.0,
        })
        assert abs(result.score - expected) < 0.01

    def test_male_all_risk_factors_lvef_30(self):
        pi = (_COEFFS["sex_male"] + _COEFFS["non_missense_mutation"]
              + _COEFFS["avblock_high_degree"] + _COEFFS["nsvt"]
              - _COEFFS["lvef"] * 30.0)
        expected = self._expected_risk(pi)
        result = LmnaRiskVtaCalculator().calculate({
            "sex": "male", "non_missense_mutation": True,
            "av_block": "high_degree", "nsvt": True, "lvef": 30.0,
        })
        assert abs(result.score - expected) < 0.01

    def test_male_1st_degree_av_block_nsvt_lvef_45(self):
        pi = (_COEFFS["sex_male"] + _COEFFS["avblock_1st_degree"]
              + _COEFFS["nsvt"] - _COEFFS["lvef"] * 45.0)
        expected = self._expected_risk(pi)
        result = LmnaRiskVtaCalculator().calculate({
            "sex": "male", "non_missense_mutation": False,
            "av_block": "1st_degree", "nsvt": True, "lvef": 45.0,
        })
        assert abs(result.score - expected) < 0.01