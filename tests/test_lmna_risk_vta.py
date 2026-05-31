"""Tests for LMNA-Risk VTA calculator."""

import math
import pytest
from pydantic import ValidationError
from cardiomcp.calculators.lmna_risk_vta import LmnaRiskVtaCalculator, LmnaRiskVtaInput
from cardiomcp.core.base import CalculatorResult

# Model coefficients for manual verification (consistent with calculator module)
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


# =========================================================
# Calculator metadata
# =========================================================

class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "lmna_risk_vta"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0

    def test_score_unit_is_percentage(self, calculator):
        assert calculator.score_unit == "percentage"


# =========================================================
# LmnaRiskVtaInput model validation
# =========================================================

class TestInputModel:
    def test_valid_input_all_fields(self):
        data = {
            "sex": "male",
            "non_missense_mutation": True,
            "av_block": "absent",
            "nsvt": True,
            "lvef": 55.0,
        }
        result = LmnaRiskVtaInput.model_validate(data)
        assert result.sex == "male"
        assert result.non_missense_mutation is True
        assert result.av_block == "absent"
        assert result.nsvt is True
        assert result.lvef == 55.0

    def test_valid_input_female_no_risk_factors(self):
        data = {
            "sex": "female",
            "av_block": "absent",
            "lvef": 60.0,
        }
        result = LmnaRiskVtaInput.model_validate(data)
        assert result.sex == "female"
        assert result.non_missense_mutation is False
        assert result.nsvt is False

    def test_default_boolean_fields(self):
        """Boolean risk factor fields default to False."""
        data = {
            "sex": "male",
            "av_block": "absent",
            "lvef": 55.0,
        }
        result = LmnaRiskVtaInput.model_validate(data)
        assert result.non_missense_mutation is False
        assert result.nsvt is False

    def test_sex_normalization_male(self):
        for val in ("male", "Male", "MALE", "m", "M"):
            result = LmnaRiskVtaInput.model_validate(
                {"sex": val, "av_block": "absent", "lvef": 55.0}
            )
            assert result.sex == "male"

    def test_sex_normalization_female(self):
        for val in ("female", "Female", "FEMALE", "f", "F"):
            result = LmnaRiskVtaInput.model_validate(
                {"sex": val, "av_block": "absent", "lvef": 55.0}
            )
            assert result.sex == "female"

    def test_sex_invalid(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(
                {"sex": "other", "av_block": "absent", "lvef": 55.0}
            )

    def test_av_block_normalization_absent(self):
        for val in ("absent", "Absent", "none", "no"):
            result = LmnaRiskVtaInput.model_validate(
                {"sex": "male", "av_block": val, "lvef": 55.0}
            )
            assert result.av_block == "absent"

    def test_av_block_normalization_1st_degree(self):
        for val in ("1st_degree", "1st degree", "1st-degree", "first_degree", "1"):
            result = LmnaRiskVtaInput.model_validate(
                {"sex": "male", "av_block": val, "lvef": 55.0}
            )
            assert result.av_block == "1st_degree"

    def test_av_block_normalization_high_degree(self):
        for val in ("high_degree", "high degree", "high-degree", "2nd_degree", "2"):
            result = LmnaRiskVtaInput.model_validate(
                {"sex": "male", "av_block": val, "lvef": 55.0}
            )
            assert result.av_block == "high_degree"

    def test_av_block_invalid(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(
                {"sex": "male", "av_block": "severe", "lvef": 55.0}
            )

    def test_lvef_boundary_min(self):
        """LVEF 0 is valid (severe dysfunction)."""
        result = LmnaRiskVtaInput.model_validate(
            {"sex": "male", "av_block": "absent", "lvef": 0}
        )
        assert result.lvef == 0

    def test_lvef_boundary_max(self):
        """LVEF 100 is valid."""
        result = LmnaRiskVtaInput.model_validate(
            {"sex": "male", "av_block": "absent", "lvef": 100}
        )
        assert result.lvef == 100

    def test_lvef_negative_rejected(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(
                {"sex": "male", "av_block": "absent", "lvef": -1}
            )

    def test_lvef_over_100_rejected(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(
                {"sex": "male", "av_block": "absent", "lvef": 101}
            )

    def test_missing_required_sex(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(
                {"av_block": "absent", "lvef": 55.0}
            )

    def test_missing_required_av_block(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(
                {"sex": "male", "lvef": 55.0}
            )

    def test_missing_required_lvef(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(
                {"sex": "male", "av_block": "absent"}
            )


# =========================================================
# Calculator output tests
# =========================================================

class TestCalculate:
    def test_low_risk_patient(self, calculator):
        """Female, no risk factors, good LVEF should have low risk."""
        input_data = {
            "sex": "female",
            "non_missense_mutation": False,
            "av_block": "absent",
            "nsvt": False,
            "lvef": 60.0,
        }
        result = calculator.calculate(input_data)

        assert isinstance(result, CalculatorResult)
        assert result.score >= 0
        assert result.score <= 100
        assert result.risk_level == "low"

    def test_high_risk_patient(self, calculator):
        """Male with all risk factors and low LVEF should have high risk."""
        input_data = {
            "sex": "male",
            "non_missense_mutation": True,
            "av_block": "high_degree",
            "nsvt": True,
            "lvef": 30.0,
        }
        result = calculator.calculate(input_data)

        assert result.score > 0
        assert result.risk_level in ("intermediate", "high")

    def test_male_sex_increases_risk(self, calculator):
        """Male sex should increase risk compared to female."""
        base = {
            "non_missense_mutation": False,
            "av_block": "absent",
            "nsvt": False,
            "lvef": 55.0,
        }
        result_female = calculator.calculate({**base, "sex": "female"})
        result_male = calculator.calculate({**base, "sex": "male"})

        assert result_male.score > result_female.score

    def test_non_missense_mutation_increases_risk(self, calculator):
        """Non-missense mutation should increase risk."""
        base = {
            "sex": "male",
            "av_block": "absent",
            "nsvt": False,
            "lvef": 55.0,
        }
        result_no = calculator.calculate({**base, "non_missense_mutation": False})
        result_yes = calculator.calculate({**base, "non_missense_mutation": True})

        assert result_yes.score > result_no.score

    def test_av_block_1st_degree_increases_risk(self, calculator):
        """1st degree AV block should increase risk vs absent."""
        base = {
            "sex": "male",
            "non_missense_mutation": False,
            "nsvt": False,
            "lvef": 55.0,
        }
        result_absent = calculator.calculate({**base, "av_block": "absent"})
        result_1st = calculator.calculate({**base, "av_block": "1st_degree"})

        assert result_1st.score > result_absent.score

    def test_av_block_high_degree_greatest_risk(self, calculator):
        """High degree AV block should produce highest risk."""
        base = {
            "sex": "male",
            "non_missense_mutation": False,
            "nsvt": False,
            "lvef": 55.0,
        }
        result_absent = calculator.calculate({**base, "av_block": "absent"})
        result_1st = calculator.calculate({**base, "av_block": "1st_degree"})
        result_high = calculator.calculate({**base, "av_block": "high_degree"})

        assert result_absent.score < result_1st.score < result_high.score

    def test_nsvt_increases_risk(self, calculator):
        """NSVT should increase risk."""
        base = {
            "sex": "male",
            "non_missense_mutation": False,
            "av_block": "absent",
            "lvef": 55.0,
        }
        result_no = calculator.calculate({**base, "nsvt": False})
        result_yes = calculator.calculate({**base, "nsvt": True})

        assert result_yes.score > result_no.score

    def test_higher_lvef_decreases_risk(self, calculator):
        """Higher LVEF should decrease risk (protective effect)."""
        base = {
            "sex": "male",
            "non_missense_mutation": False,
            "av_block": "absent",
            "nsvt": False,
        }
        result_low_lvef = calculator.calculate({**base, "lvef": 35.0})
        result_high_lvef = calculator.calculate({**base, "lvef": 65.0})

        assert result_high_lvef.score < result_low_lvef.score

    def test_risk_score_is_non_negative(self, calculator):
        """Score should be a non-negative percentage."""
        input_data = {
            "sex": "male",
            "non_missense_mutation": False,
            "av_block": "absent",
            "nsvt": False,
            "lvef": 55.0,
        }
        result = calculator.calculate(input_data)

        assert result.score >= 0
        assert result.score <= 100

    def test_all_risk_factors_combined(self, calculator):
        """All risk factors combined should produce highest risk."""
        result_minimal = calculator.calculate({
            "sex": "female",
            "non_missense_mutation": False,
            "av_block": "absent",
            "nsvt": False,
            "lvef": 60.0,
        })
        result_maximal = calculator.calculate({
            "sex": "male",
            "non_missense_mutation": True,
            "av_block": "high_degree",
            "nsvt": True,
            "lvef": 30.0,
        })

        assert result_maximal.score > result_minimal.score

    def test_lvef_zero_extreme_risk(self, calculator):
        """LVEF at 0 should produce very high risk with other factors."""
        result = calculator.calculate({
            "sex": "male",
            "non_missense_mutation": True,
            "av_block": "high_degree",
            "nsvt": True,
            "lvef": 0,
        })

        assert result.score > 0
        assert result.risk_level == "high"

    def test_lvef_100_protective(self, calculator):
        """LVEF at 100 should produce lower risk."""
        result = calculator.calculate({
            "sex": "male",
            "non_missense_mutation": True,
            "av_block": "high_degree",
            "nsvt": True,
            "lvef": 100,
        })

        assert result.score >= 0
        assert result.score <= 100


# =========================================================
# Risk level boundary tests
# =========================================================

class TestGetRiskLevel:
    def test_low_risk_below_5(self):
        """Risk just below 5% is low."""
        assert LmnaRiskVtaCalculator._get_risk_level(4.99) == "low"

    def test_low_risk_zero(self):
        """Risk of 0% is low."""
        assert LmnaRiskVtaCalculator._get_risk_level(0.0) == "low"

    def test_intermediate_risk_at_5(self):
        """Risk at exactly 5% is intermediate."""
        assert LmnaRiskVtaCalculator._get_risk_level(5.0) == "intermediate"

    def test_intermediate_risk_at_15(self):
        """Risk at exactly 15% is intermediate."""
        assert LmnaRiskVtaCalculator._get_risk_level(15.0) == "intermediate"

    def test_intermediate_risk_at_10(self):
        """Risk at 10% is intermediate."""
        assert LmnaRiskVtaCalculator._get_risk_level(10.0) == "intermediate"

    def test_high_risk_above_15(self):
        """Risk above 15% is high."""
        assert LmnaRiskVtaCalculator._get_risk_level(15.01) == "high"
        assert LmnaRiskVtaCalculator._get_risk_level(30.0) == "high"
        assert LmnaRiskVtaCalculator._get_risk_level(50.0) == "high"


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
            "sex",
            "non_missense_mutation",
            "av_block",
            "nsvt",
            "lvef",
        }
        assert expected_fields.issubset(properties.keys())

    def test_schema_has_required_fields(self, calculator):
        schema = calculator.get_input_schema()
        required = schema.get("required", [])
        expected_required = {
            "sex",
            "av_block",
            "lvef",
        }
        assert expected_required.issubset(set(required))

    def test_boolean_fields_not_required(self, calculator):
        """Boolean fields have defaults and should not be in required."""
        schema = calculator.get_input_schema()
        required = schema.get("required", [])
        assert "non_missense_mutation" not in required
        assert "nsvt" not in required


# =========================================================
# Calculator registration tests
# =========================================================

class TestGetInputModel:
    def test_get_input_model_returns_lmna_risk_vta_input(self, calculator):
        model_class = calculator.get_input_model()
        assert model_class is LmnaRiskVtaInput

    def test_input_model_validates_correctly(self, calculator):
        model_class = calculator.get_input_model()
        data = {
            "sex": "male",
            "non_missense_mutation": True,
            "av_block": "1st_degree",
            "nsvt": False,
            "lvef": 50.0,
        }
        instance = model_class.model_validate(data)
        assert isinstance(instance, LmnaRiskVtaInput)


# =========================================================
# Manual verification against reference implementation
# =========================================================

class TestReferenceVerification:
    def test_female_no_risk_factors_lvef_60(self):
        """Verify calculation for female, no risk factors, LVEF 60.

        prognostic_index = 0 + 0 + 0 + 0 - 0.01949484 * 60 = -1.1696904
        risk = 1 - 0.8884505^exp(-1.1696904)
        """
        pi = 0.0 + 0.0 + 0.0 + 0.0 - _COEFFS["lvef"] * 60.0
        expected_risk = (1.0 - (_COEFFS["baseline_survival_5yr"] ** math.exp(pi))) * 100.0

        calculator = LmnaRiskVtaCalculator()
        result = calculator.calculate({
            "sex": "female",
            "non_missense_mutation": False,
            "av_block": "absent",
            "nsvt": False,
            "lvef": 60.0,
        })

        assert abs(result.score - expected_risk) < 0.01

    def test_male_all_risk_factors_lvef_30(self):
        """Verify calculation for male with all risk factors, LVEF 30.

        prognostic_index = 0.51573542 + 0.56318475 + 1.05127326 + 0.76692653 - 0.01949484 * 30
                         = 2.897120 - 0.5848452 = 2.3122748
        risk = 1 - 0.8884505^exp(2.3122748)
        """
        pi = (_COEFFS["sex_male"]
              + _COEFFS["non_missense_mutation"]
              + _COEFFS["avblock_high_degree"]
              + _COEFFS["nsvt"]
              - _COEFFS["lvef"] * 30.0)
        expected_risk = (1.0 - (_COEFFS["baseline_survival_5yr"] ** math.exp(pi))) * 100.0

        calculator = LmnaRiskVtaCalculator()
        result = calculator.calculate({
            "sex": "male",
            "non_missense_mutation": True,
            "av_block": "high_degree",
            "nsvt": True,
            "lvef": 30.0,
        })

        assert abs(result.score - expected_risk) < 0.01

    def test_male_1st_degree_av_block_nsvt_lvef_45(self):
        """Verify calculation for male with 1st degree AV block, NSVT, LVEF 45.

        prognostic_index = 0.51573542 + 0 + 0.85513823 + 0.76692653 - 0.01949484 * 45
                         = 2.13779988 - 0.8772678 = 1.26053208
        """
        pi = (_COEFFS["sex_male"]
              + 0.0  # no non-missense mutation
              + _COEFFS["avblock_1st_degree"]
              + _COEFFS["nsvt"]
              - _COEFFS["lvef"] * 45.0)
        expected_risk = (1.0 - (_COEFFS["baseline_survival_5yr"] ** math.exp(pi))) * 100.0

        calculator = LmnaRiskVtaCalculator()
        result = calculator.calculate({
            "sex": "male",
            "non_missense_mutation": False,
            "av_block": "1st_degree",
            "nsvt": True,
            "lvef": 45.0,
        })

        assert abs(result.score - expected_risk) < 0.01

    def test_lvef_effect_on_risk(self):
        """Higher LVEF should produce lower risk (negative coefficient)."""
        base_input = {
            "sex": "male",
            "non_missense_mutation": False,
            "av_block": "absent",
            "nsvt": False,
        }

        calculator = LmnaRiskVtaCalculator()

        # LVEF 30
        pi_30 = _COEFFS["sex_male"] - _COEFFS["lvef"] * 30.0
        expected_30 = (1.0 - (_COEFFS["baseline_survival_5yr"] ** math.exp(pi_30))) * 100.0
        result_30 = calculator.calculate({**base_input, "lvef": 30.0})
        assert abs(result_30.score - expected_30) < 0.01

        # LVEF 70
        pi_70 = _COEFFS["sex_male"] - _COEFFS["lvef"] * 70.0
        expected_70 = (1.0 - (_COEFFS["baseline_survival_5yr"] ** math.exp(pi_70))) * 100.0
        result_70 = calculator.calculate({**base_input, "lvef": 70.0})
        assert abs(result_70.score - expected_70) < 0.01

        # Verify higher LVEF = lower risk
        assert result_70.score < result_30.score