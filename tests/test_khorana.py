"""Tests for the Khorana Risk Score calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `vte_risk_points` measure, and the
risk group is its band on the Appendix A ladder `low`/None · `intermediate`/1 ·
`high`/3. The old `score_type` assertion becomes the measure's own `unit`.

Two things this file exists to pin beyond the arithmetic.

- **Actions are a ladder of their own** (design §7, plan Review Focus 4). The
  2022 ESC Cardio-Oncology chunk `chk_072_07_856b54d0` supports apixaban
  thromboprophylaxis at Khorana >= 2, while 2 is still `intermediate` in the
  band ladder. `TestActionsAreSeparateFromBands` pins both halves of that at a
  score of exactly 2: band `intermediate` **and** a non-empty `actions` list.
- **A published range is not a point estimate** (design §5.4). The 2.5-month VTE
  rates (0.3-0.8 / 1.8-2.0 / 6.7-7.1%) are observed ranges per risk group and no
  source prints a point, so `estimated_vte_risk_2.5m` is always null with its
  reason stated and the range string stays in `KhoranaAudit`.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.khorana import (
    ESTIMATED_VTE_RISK_2_5M,
    HIGH_RISK_CANCERS,
    VTE_PCT_RANGE_BY_BAND,
    VTE_RISK_POINTS,
    CancerType,
    KhoranaAudit,
    KhoranaCalculator,
    KhoranaInput,
    VERY_HIGH_RISK_CANCERS,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    assert_action,
    assert_band,
    assert_headline,
    assert_no_band,
    assert_value,
    get_measure,
)

# The two measure keys this calculator declares (design §13).
POINTS_KEY = "vte_risk_points"
RATE_KEY = "estimated_vte_risk_2.5m"

# Appendix A: `low`/None · `intermediate`/1 · `high`/3, stated on this measure's
# integer grid (design §6.3).
POINTS_BANDS = [1.0, 3.0]

# The one guideline action this score carries, and the threshold it hangs on —
# inside the `intermediate` rung, which is the point of declaring it separately.
ACTION_SOURCE = "ehac244 / chk_072_07_856b54d0"
ACTION_TEXT = "consider thromboprophylaxis with apixaban 2.5 mg twice daily"

# The reason the rate measure states when it returns no value. Spelled here
# rather than read from the declaration, so the prose a caller is handed is
# under test and not merely echoed.
_RATE_NULL_REASON = (
    "the Khorana literature reports an observed 2.5-month VTE rate range "
    "per risk group, not a point estimate"
)


def published_band(score: int) -> str:
    """The Khorana risk groups as the source states them: 0 / 1-2 / >=3.

    The oracle the declared ladder is checked against, written from the
    published prose rather than imported from the calculator: the deleted
    `_get_risk_level` used to hold this comparison, and design §6.2 keeps band
    logic out of the module.
    """
    if score == 0:
        return "low"
    if score <= 2:
        return "intermediate"
    return "high"


# One input per reachable score, each built from the same item thresholds the
# scoring tests above pin, so the band oracle and the action ladder are
# exercised across the whole 0-6 range.
INPUT_BY_SCORE = {
    0: {
        "cancer_type": "other",
        "platelet_count_x10e9_per_l": 200,
        "hemoglobin_g_dl": 13,
        "leukocyte_count_x10e9_per_l": 7,
        "bmi_kg_m2": 22,
        "receiving_erythropoiesis_stimulating_agent": False,
    },
    1: {
        "cancer_type": "lung",
        "platelet_count_x10e9_per_l": 200,
        "hemoglobin_g_dl": 13,
        "leukocyte_count_x10e9_per_l": 7,
        "bmi_kg_m2": 22,
        "receiving_erythropoiesis_stimulating_agent": False,
    },
    2: {
        "cancer_type": "stomach",
        "platelet_count_x10e9_per_l": 200,
        "hemoglobin_g_dl": 13,
        "leukocyte_count_x10e9_per_l": 7,
        "bmi_kg_m2": 22,
        "receiving_erythropoiesis_stimulating_agent": False,
    },
    3: {
        "cancer_type": "pancreas",
        "platelet_count_x10e9_per_l": 400,
        "hemoglobin_g_dl": 13,
        "leukocyte_count_x10e9_per_l": 7,
        "bmi_kg_m2": 22,
        "receiving_erythropoiesis_stimulating_agent": False,
    },
    4: {
        "cancer_type": "lung",
        "platelet_count_x10e9_per_l": 400,
        "hemoglobin_g_dl": 9,
        "leukocyte_count_x10e9_per_l": 12,
        "bmi_kg_m2": 22,
        "receiving_erythropoiesis_stimulating_agent": False,
    },
    5: {
        "cancer_type": "stomach",
        "platelet_count_x10e9_per_l": 400,
        "hemoglobin_g_dl": 9,
        "leukocyte_count_x10e9_per_l": 12,
        "bmi_kg_m2": 22,
        "receiving_erythropoiesis_stimulating_agent": False,
    },
    6: {
        "cancer_type": "stomach",
        "platelet_count_x10e9_per_l": 400,
        "hemoglobin_g_dl": 9,
        "leukocyte_count_x10e9_per_l": 12,
        "bmi_kg_m2": 38,
        "receiving_erythropoiesis_stimulating_agent": False,
    },
}


# ── Input validation tests ───────────────────────────────────────────────────

class TestKhoranaInput:
    """Tests for KhoranaInput validation."""

    def test_valid_input_minimal(self):
        """Test valid input with only required fields."""
        input_data = KhoranaInput(
            cancer_type="stomach",
            platelet_count_x10e9_per_l=250,
            hemoglobin_g_dl=12,
            leukocyte_count_x10e9_per_l=8,
            bmi_kg_m2=25,
            receiving_erythropoiesis_stimulating_agent=False,
        )
        assert input_data.cancer_type == CancerType.STOMACH
        assert input_data.receiving_erythropoiesis_stimulating_agent is False

    def test_valid_input_all_fields(self):
        """Test valid input with all fields including ESA."""
        input_data = KhoranaInput(
            cancer_type="pancreas",
            platelet_count_x10e9_per_l=400,
            hemoglobin_g_dl=9,
            leukocyte_count_x10e9_per_l=12,
            bmi_kg_m2=38,
            receiving_erythropoiesis_stimulating_agent=True,
        )
        assert input_data.cancer_type == CancerType.PANCREAS
        assert input_data.receiving_erythropoiesis_stimulating_agent is True

    def test_cancer_type_case_insensitive(self):
        """Test that cancer type is case-insensitive."""
        input_data = KhoranaInput(
            cancer_type="Lung",
            platelet_count_x10e9_per_l=200,
            hemoglobin_g_dl=13,
            leukocyte_count_x10e9_per_l=7,
            bmi_kg_m2=22,
            receiving_erythropoiesis_stimulating_agent=False,
        )
        assert input_data.cancer_type == CancerType.LUNG

    def test_cancer_type_uppercase(self):
        """Test that uppercase cancer type is normalized."""
        input_data = KhoranaInput(
            cancer_type="BLADDER",
            platelet_count_x10e9_per_l=200,
            hemoglobin_g_dl=13,
            leukocyte_count_x10e9_per_l=7,
            bmi_kg_m2=22,
            receiving_erythropoiesis_stimulating_agent=False,
        )
        assert input_data.cancer_type == CancerType.BLADDER

    def test_cancer_type_with_whitespace(self):
        """Test that cancer type with whitespace is normalized."""
        input_data = KhoranaInput(
            cancer_type="  lymphoma  ",
            platelet_count_x10e9_per_l=200,
            hemoglobin_g_dl=13,
            leukocyte_count_x10e9_per_l=7,
            bmi_kg_m2=22,
            receiving_erythropoiesis_stimulating_agent=False,
        )
        assert input_data.cancer_type == CancerType.LYMPHOMA

    def test_cancer_type_enum_direct(self):
        """Test passing CancerType enum directly."""
        input_data = KhoranaInput(
            cancer_type=CancerType.GYNECOLOGIC,
            platelet_count_x10e9_per_l=200,
            hemoglobin_g_dl=13,
            leukocyte_count_x10e9_per_l=7,
            bmi_kg_m2=22,
            receiving_erythropoiesis_stimulating_agent=False,
        )
        assert input_data.cancer_type == CancerType.GYNECOLOGIC

    def test_invalid_cancer_type_raises_error(self):
        """Test that an invalid cancer type raises ValidationError."""
        with pytest.raises(ValidationError):
            KhoranaInput(
                cancer_type="melanoma",
                platelet_count_x10e9_per_l=200,
                hemoglobin_g_dl=13,
                leukocyte_count_x10e9_per_l=7,
                bmi_kg_m2=22,
                receiving_erythropoiesis_stimulating_agent=False,
            )

    def test_negative_platelet_count_raises_error(self):
        """Test that negative platelet count raises ValidationError."""
        with pytest.raises(ValidationError):
            KhoranaInput(
                cancer_type="other",
                platelet_count_x10e9_per_l=-10,
                hemoglobin_g_dl=13,
                leukocyte_count_x10e9_per_l=7,
                bmi_kg_m2=22,
                receiving_erythropoiesis_stimulating_agent=False,
            )

    def test_negative_hemoglobin_raises_error(self):
        """Test that negative hemoglobin raises ValidationError."""
        with pytest.raises(ValidationError):
            KhoranaInput(
                cancer_type="other",
                platelet_count_x10e9_per_l=200,
                hemoglobin_g_dl=-5,
                leukocyte_count_x10e9_per_l=7,
                bmi_kg_m2=22,
                receiving_erythropoiesis_stimulating_agent=False,
            )

    def test_negative_leukocyte_count_raises_error(self):
        """Test that negative leukocyte count raises ValidationError."""
        with pytest.raises(ValidationError):
            KhoranaInput(
                cancer_type="other",
                platelet_count_x10e9_per_l=200,
                hemoglobin_g_dl=13,
                leukocyte_count_x10e9_per_l=-3,
                bmi_kg_m2=22,
                receiving_erythropoiesis_stimulating_agent=False,
            )

    def test_negative_bmi_raises_error(self):
        """Test that negative BMI raises ValidationError."""
        with pytest.raises(ValidationError):
            KhoranaInput(
                cancer_type="other",
                platelet_count_x10e9_per_l=200,
                hemoglobin_g_dl=13,
                leukocyte_count_x10e9_per_l=7,
                bmi_kg_m2=-20,
                receiving_erythropoiesis_stimulating_agent=False,
            )

    def test_missing_required_field_raises_error(self):
        """Test that missing required fields raise ValidationError."""
        with pytest.raises(ValidationError):
            KhoranaInput(
                cancer_type="lung",
                platelet_count_x10e9_per_l=200,
            )


# ── Calculator metadata tests ────────────────────────────────────────────────

class TestKhoranaCalculatorMetadata:
    """Tests for KhoranaCalculator metadata."""

    @pytest.fixture
    def calculator(self):
        """Create a KhoranaCalculator instance."""
        return KhoranaCalculator()

    def test_calculator_name(self, calculator):
        """Test calculator name."""
        assert calculator.name == "khorana"

    def test_calculator_description(self, calculator):
        """Test calculator description mentions VTE."""
        assert "venous thromboembolism" in calculator.description.lower()

    def test_score_unit_is_points(self, calculator):
        """Test that score unit is 'points'."""
        assert calculator.score_unit == "points"

    def test_get_input_model(self, calculator):
        """Test that get_input_model returns KhoranaInput."""
        assert calculator.get_input_model() is KhoranaInput

    def test_get_input_schema(self, calculator):
        """Test that get_input_schema returns a valid JSON schema."""
        schema = calculator.get_input_schema()
        assert "properties" in schema
        assert "cancer_type" in schema["properties"]
        assert "platelet_count_x10e9_per_l" in schema["properties"]
        assert "hemoglobin_g_dl" in schema["properties"]
        assert "leukocyte_count_x10e9_per_l" in schema["properties"]
        assert "bmi_kg_m2" in schema["properties"]
        assert "receiving_erythropoiesis_stimulating_agent" in schema["properties"]

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` is deleted, not shimmed (design §6.2).

        The only band code in the project is `core/resolution.resolve_band`; a
        calculator holding its own comparison is how the corpus drifted in the
        first place.
        """
        assert not hasattr(KhoranaCalculator, "_get_risk_level")
        assert not hasattr(KhoranaCalculator, "_calculate_from_validated")


# ── Scoring tests ────────────────────────────────────────────────────────────

class TestKhoranaScoring:
    """Tests for KhoranaCalculator scoring accuracy."""

    @pytest.fixture
    def calculator(self):
        """Create a KhoranaCalculator instance."""
        return KhoranaCalculator()

    # -- Low risk (score = 0) --

    def test_score_0_other_cancer_no_factors(self, calculator):
        """Score 0: other cancer, no risk factors → low."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)
        assert get_measure(result, POINTS_KEY).unit == "points"

    def test_score_1_testicular_cancer_no_factors(self, calculator):
        """Score 1: testicular cancer (high risk per Khorana), no other factors."""
        result = calculator.calculate({
            "cancer_type": "testicular",
            "platelet_count_x10e9_per_l": 250,
            "hemoglobin_g_dl": 14,
            "leukocyte_count_x10e9_per_l": 8,
            "bmi_kg_m2": 25,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 1)
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    # -- Cancer site scoring --

    def test_score_2_stomach_cancer_only(self, calculator):
        """Score 2: stomach cancer (very high risk) alone."""
        result = calculator.calculate({
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    def test_score_2_pancreas_cancer_only(self, calculator):
        """Score 2: pancreas cancer (very high risk) alone."""
        result = calculator.calculate({
            "cancer_type": "pancreas",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    def test_score_1_lung_cancer_only(self, calculator):
        """Score 1: lung cancer (high risk) alone."""
        result = calculator.calculate({
            "cancer_type": "lung",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 1)
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    def test_all_very_high_risk_cancers_score_2(self, calculator):
        """Verify all very high risk cancers give 2 points."""
        for cancer in VERY_HIGH_RISK_CANCERS:
            result = calculator.calculate({
                "cancer_type": cancer.value,
                "platelet_count_x10e9_per_l": 200,
                "hemoglobin_g_dl": 13,
                "leukocyte_count_x10e9_per_l": 7,
                "bmi_kg_m2": 22,
                "receiving_erythropoiesis_stimulating_agent": False,
            })
            assert_value(result, POINTS_KEY, 2)

    def test_all_high_risk_cancers_score_1(self, calculator):
        """Verify all high risk cancers give 1 point."""
        for cancer in HIGH_RISK_CANCERS:
            result = calculator.calculate({
                "cancer_type": cancer.value,
                "platelet_count_x10e9_per_l": 200,
                "hemoglobin_g_dl": 13,
                "leukocyte_count_x10e9_per_l": 7,
                "bmi_kg_m2": 22,
                "receiving_erythropoiesis_stimulating_agent": False,
            })
            assert_value(result, POINTS_KEY, 1)

    # -- Individual risk factor threshold tests --

    def test_platelet_threshold_at_350(self, calculator):
        """Platelets exactly at 350 → 1 point."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 350,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 1)

    def test_platelet_below_threshold(self, calculator):
        """Platelets at 349 → 0 points."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 349,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 0)

    def test_hemoglobin_threshold_below_10(self, calculator):
        """Hemoglobin at 9.9 → 1 point."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 9.9,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 1)

    def test_hemoglobin_at_10_no_point(self, calculator):
        """Hemoglobin exactly at 10 → 0 points (not below)."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 10,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 0)

    def test_leukocyte_threshold_above_11(self, calculator):
        """Leukocytes at 11.1 → 1 point."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 11.1,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 1)

    def test_leukocyte_at_11_no_point(self, calculator):
        """Leukocytes exactly at 11 → 0 points (not above)."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 11,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 0)

    def test_bmi_threshold_at_35(self, calculator):
        """BMI exactly at 35 → 1 point."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 35,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 1)

    def test_bmi_below_threshold(self, calculator):
        """BMI at 34.9 → 0 points."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 34.9,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 0)

    # -- ESA tests --

    def test_esa_true_scores_point(self, calculator):
        """ESA = True with normal hemoglobin → 1 point."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": True,
        })
        assert_value(result, POINTS_KEY, 1)

    def test_esa_false_no_point(self, calculator):
        """ESA = False with normal hemoglobin → 0 points."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 0)

    def test_esa_with_low_hemoglobin_single_point(self, calculator):
        """Both ESA=True and low Hgb → still only 1 point (single criterion)."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 9,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": True,
        })
        assert_value(result, POINTS_KEY, 1)

    # -- Intermediate risk (score 1-2) --

    def test_score_1_single_factor(self, calculator):
        """Score 1: other cancer + one risk factor → intermediate."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 1)
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    def test_score_2_high_cancer_plus_factor(self, calculator):
        """Score 2: high-risk cancer + one factor → intermediate."""
        result = calculator.calculate({
            "cancer_type": "lung",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    # -- High risk (score >= 3) --

    def test_score_3_high_risk(self, calculator):
        """Score 3: very high-risk cancer + one factor → high."""
        result = calculator.calculate({
            "cancer_type": "pancreas",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 3)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_score_3_high_cancer_plus_two_factors(self, calculator):
        """Score 3: high-risk cancer + two factors → high.

        Named for the total it actually pins. The pre-migration name said 4
        while its own docstring and assertion said 3; `INPUT_BY_SCORE[4]` is the
        genuine four-point case.
        """
        result = calculator.calculate({
            "cancer_type": "lung",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 9,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 3)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_score_5_high_risk(self, calculator):
        """Score 5: very high-risk cancer(2) + platelets(1) + hgb(1) + leukocytes(1) → high."""
        result = calculator.calculate({
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 9,
            "leukocyte_count_x10e9_per_l": 12,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 5)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_score_6_max(self, calculator):
        """Score 6: very high-risk cancer(2) + all four factors(4) → high (max)."""
        result = calculator.calculate({
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 9,
            "leukocyte_count_x10e9_per_l": 12,
            "bmi_kg_m2": 38,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 6)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_score_6_max_with_esa(self, calculator):
        """Score 6: very high-risk cancer(2) + ESA(1) + platelets(1) + leukocytes(1) + bmi(1)."""
        result = calculator.calculate({
            "cancer_type": "pancreas",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 12,
            "bmi_kg_m2": 38,
            "receiving_erythropoiesis_stimulating_agent": True,
        })
        assert_value(result, POINTS_KEY, 6)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    # -- Band boundary tests --

    def test_band_low_at_0(self, calculator):
        """Band is `low` at score 0."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_band_intermediate_at_1(self, calculator):
        """Band is `intermediate` at score 1."""
        result = calculator.calculate({
            "cancer_type": "lung",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    def test_band_intermediate_at_2(self, calculator):
        """Band is `intermediate` at score 2."""
        result = calculator.calculate({
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    def test_band_high_at_3(self, calculator):
        """Band is `high` at score 3."""
        result = calculator.calculate({
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)


# ── Band ladder against the published prose ──────────────────────────────────

class TestPublishedBandLadder:
    """The declared ladder must reproduce the guideline's 0 / 1-2 / >=3 groups.

    Checked against `published_band`, written from the published prose rather
    than from the module, over every reachable score — so a floor moved by one
    point fails here even though the arithmetic is unchanged.
    """

    @pytest.fixture
    def calculator(self):
        return KhoranaCalculator()

    @pytest.mark.parametrize("score", sorted(INPUT_BY_SCORE))
    def test_every_reachable_score_takes_the_published_band(self, calculator, score):
        result = calculator.calculate(INPUT_BY_SCORE[score])
        assert_value(result, POINTS_KEY, score)
        assert_band(result, POINTS_KEY, published_band(score), POINTS_BANDS)

    def test_ladder_is_stated_on_the_integer_grid_it_bands(self):
        """Precision 0 means the base rounds to whole points before banding.

        A floor between two integers would be unreachable and the generated
        boundary probes would step across it (design §6.3).
        """
        assert VTE_RISK_POINTS.precision == 0
        floors = [
            band.at_least for band in VTE_RISK_POINTS.bands.bands
            if band.at_least is not None
        ]
        assert floors == [1.0, 3.0]
        assert all(floor == round(floor) for floor in floors)


# ── Actions are a separate ladder from the bands (design §7) ────────────────

class TestActionsAreSeparateFromBands:
    """The plan's Review Focus 4 reference case.

    `chk_072_07_856b54d0` supports apixaban thromboprophylaxis at Khorana >= 2,
    and 2 is still `intermediate` in the band ladder. If actions hung off bands
    the guideline's only recommendation for this score would be invisible to a
    patient who needs it most.

    This is the band-plus-actions half of Review Focus 4 only. The third clause,
    the proximity trigger, cannot occur on this measure: on an integer grid the
    distance to a closed edge is either 0 (suppressed by the resolver) or at
    least 1.0, and 0.1 x W is 0.2. All three clauses together are pinned on a
    synthetic measure in `tests/test_core_resolution.py` (Task 4), which is where
    the plan requires them.
    """

    @pytest.fixture
    def calculator(self):
        return KhoranaCalculator()

    def test_score_two_is_intermediate_and_carries_the_action(self, calculator):
        """Score exactly 2: band `intermediate` AND a non-empty actions list."""
        result = calculator.calculate(INPUT_BY_SCORE[2])
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)
        measure = get_measure(result, POINTS_KEY)
        assert measure.actions, (
            "a Khorana 2 is intermediate but the guideline says treat: the "
            "action must be reported even though no band boundary was crossed"
        )
        action = assert_action(result, POINTS_KEY, 2.0, ACTION_SOURCE)
        assert action.action == ACTION_TEXT

    @pytest.mark.parametrize("score", [0, 1])
    def test_below_the_action_threshold_crosses_nothing(self, calculator, score):
        """Below 2 the measure declares actions but this value crosses none.

        An empty list, not null: null means "this measure declares no actions
        at all", and that difference is what lets a consumer tell "not
        indicated yet" from "this score has no recommendation attached".
        """
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE[score]), POINTS_KEY)
        assert measure.actions == []

    @pytest.mark.parametrize("score", [3, 4, 5, 6])
    def test_at_and_above_the_threshold_the_action_is_crossed(self, calculator, score):
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE[score]), POINTS_KEY)
        assert [(a.at_least, a.source) for a in measure.actions] == [(2.0, ACTION_SOURCE)]

    def test_interpretation_carries_band_then_action(self, calculator):
        """One sentence for the band, one for the crossed action (design §8.2).

        The action text is the guideline's own wording, verbatim, and the only
        generator-composed numeral is the value itself — the 2.5 mg inside the
        action is declared copy and exempt (design §8.4).
        """
        result = calculator.calculate(INPUT_BY_SCORE[2])
        assert get_measure(result, POINTS_KEY).interpretation == (
            "Khorana VTE risk points: 2.0 points — intermediate. "
            f"{ACTION_TEXT}."
        )

    def test_the_rate_measure_never_inherits_the_points_action(self, calculator):
        """Actions belong to the measure whose threshold the source names."""
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE[6]), RATE_KEY)
        assert measure.actions is None


# ── The 2.5-month rate measure: a published range, not a point ──────────────

class TestEstimatedVteRiskMeasure:
    """`estimated_vte_risk_2.5m` is declared so the concept is visible, and is
    always null because the source prints an interval per risk group
    (design §5.4)."""

    @pytest.fixture
    def calculator(self):
        return KhoranaCalculator()

    def test_horizon_and_unit_come_from_the_declaration(self, calculator):
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE[2]), RATE_KEY)
        assert measure.label == ESTIMATED_VTE_RISK_2_5M.label
        assert measure.unit == "percent"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "2.5m"
        assert measure.outcome == "venous_thromboembolism"

    @pytest.mark.parametrize("score", sorted(INPUT_BY_SCORE))
    def test_value_is_null_with_its_reason_on_every_score(self, calculator, score):
        result = calculator.calculate(INPUT_BY_SCORE[score])
        measure = get_measure(result, RATE_KEY)
        assert_value(result, RATE_KEY, None)
        assert_no_band(result, RATE_KEY)
        assert measure.interpretation == (
            f"{measure.label}: not available — {_RATE_NULL_REASON}."
        )

    @pytest.mark.parametrize(
        "score,expected_range",
        [
            (0, "0.3-0.8"),
            (1, "1.8-2.0"),
            (2, "1.8-2.0"),
            (3, "6.7-7.1"),
            (6, "6.7-7.1"),
        ],
    )
    def test_the_published_range_is_carried_in_audit(self, calculator, score, expected_range):
        """The range is not lost, it just is not a `value`."""
        result = calculator.calculate(INPUT_BY_SCORE[score])
        assert isinstance(result.audit, KhoranaAudit)
        assert result.audit.vte_risk_pct_range == expected_range

    def test_audit_field_description_reaches_the_schema(self):
        """The audit field's description is `Field(description=...)`, not a bare literal.

        A string literal between the class docstring and the annotation is an
        unused expression statement: it reads as documentation and reaches
        nothing. The schema is what a caller reads, so the description has to be
        in it.
        """
        schema = KhoranaAudit.model_json_schema()
        assert schema["properties"]["vte_risk_pct_range"]["description"] == (
            "Observed 2.5-month VTE rate range for the band this patient scored into."
        )

    def test_audit_range_follows_the_declared_band_not_a_second_ladder(self, calculator):
        """The module looks the range up by the resolver's slug.

        If the declaration and this table ever disagreed about which band a
        score is in, the audit string would stop matching the band in the same
        payload — which is what this asserts against.
        """
        for score, params in INPUT_BY_SCORE.items():
            result = calculator.calculate(params)
            band = get_measure(result, POINTS_KEY).band
            assert result.audit.vte_risk_pct_range == VTE_PCT_RANGE_BY_BAND[band]


# ── Envelope shape ───────────────────────────────────────────────────────────

class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return KhoranaCalculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(INPUT_BY_SCORE[0]), RiskResult)

    def test_headline_is_the_points_measure_at_every_score(self, calculator):
        """The null rate measure never becomes the headline (design §5.1)."""
        for score, params in INPUT_BY_SCORE.items():
            result = calculator.calculate(params)
            assert_headline(result, POINTS_KEY)
            assert get_measure(result, POINTS_KEY).value == score

    def test_both_measures_are_present_and_unique(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [measure.key for measure in calculator.calculate(INPUT_BY_SCORE[2]).scores]
        assert len(keys) == len(set(keys)) == 2
        assert set(keys) == {POINTS_KEY, RATE_KEY}

    def test_points_measure_carries_its_own_unit_horizon_and_outcome(self, calculator):
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE[2]), POINTS_KEY)
        assert measure.label == VTE_RISK_POINTS.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "not_time_indexed"
        assert measure.outcome == "venous_thromboembolism"
        assert measure.band_scale == ["low", "intermediate", "high"]

    def test_no_standing_warning_because_no_measure_is_unbanded_by_gap(self, calculator):
        """`NOT_APPLICABLE` is silent; only `NoBandsPublished` earns §6.6's warning.

        The rate measure is null because its source prints a range, not because
        a category system is missing, and the three ranges are disjoint — so
        there is no guideline gap to disclose either.
        """
        result = calculator.calculate(INPUT_BY_SCORE[2])
        codes = [warning.code for warning in result.warnings]
        assert "no_published_risk_categories" not in codes
        assert "guideline_gap" not in codes

    def test_no_assumptions_are_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or bucketed on this input model."""
        assert calculator.calculate(INPUT_BY_SCORE[2]).assumptions == []
