"""Tests for the Khorana Risk Score calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `vte_risk_points` measure, and the risk
group is its band on the ladder `low`/None · `intermediate`/1 · `high`/2. The
old `score_type` assertion becomes the measure's own `unit`.

Three things this file exists to pin beyond the arithmetic.

- **The band names the risk group the guideline names.** `chk_072_07_856b54d0`
  speaks of "high-risk ambulatory patients receiving systemic cancer therapy
  (Khorana score >= 2)", so `high` starts at 2 and a patient who earns the
  apixaban action is never labelled a milder group.
  `TestBandAndActionAgreeAtTheGuidelineThreshold` pins band plus action at a
  score of exactly 2, and `test_no_value_at_or_above_an_action_floor_is_banded_below_it`
  pins the rule in general so the old contradiction cannot come back.
- **Actions are still a ladder of their own** (design §7, plan Review Focus 4).
  The action list is non-empty because the declared threshold was crossed, not
  because a band says so; below 2 the measure declares actions and crosses none,
  which is an empty list and not null.
- **A published range is not a point estimate** (design §5.4). The 2.5-month VTE
  rates (0.3-0.8 / 1.8-2.0 / 6.7-7.1%) are observed ranges per tertile of the
  primary publication and no source prints a point, so `estimated_vte_risk_2.5m`
  is always null with its reason stated and the range string stays in
  `KhoranaAudit` — keyed by the points total, so moving a band floor can never
  move an incidence figure with it.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.khorana import (
    ESTIMATED_VTE_RISK_2_5M,
    HIGH_RISK_CANCERS,
    VTE_RISK_POINTS,
    CancerType,
    KhoranaAudit,
    KhoranaCalculator,
    KhoranaInput,
    VERY_HIGH_RISK_CANCERS,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.resolution import resolve_band
from tests.helpers.envelope import (
    assert_action,
    cites,
    assert_band,
    assert_headline,
    assert_no_band,
    assert_value,
    get_measure,
)

# The two measure keys this calculator declares (design §13).
POINTS_KEY = "vte_risk_points"
RATE_KEY = "estimated_vte_risk_2.5m"

# `low`/None · `intermediate`/1 · `high`/2, stated on this measure's integer grid
# (design §6.3). `high` is at 2 because `chk_072_07_856b54d0` calls a Khorana of
# 2 high risk; the 2008 publication's own high tertile (>= 3) is what the audit
# incidence table follows, not the ladder.
POINTS_BANDS = [1.0, 2.0]

# The one guideline action this score carries, and the threshold it hangs on —
# the same point where `high` begins, which is the agreement the guideline
# states and this ladder now keeps.
ACTION_SOURCE = "chk_072_07_856b54d0"
ACTION_FLOOR = 2.0
ACTION_TEXT = (
    "consider thromboprophylaxis with apixaban 2.5 mg twice daily "
    "(over 180 days this lowered the rate of VTE, though major "
    "bleeding was more frequent than with placebo); the rivaroxaban "
    "10 mg once-a-day arm printed beside it did not reach significance, "
    "and the guideline adds that further data are warranted and that "
    "the decision should follow a discussion of the relative benefits "
    "and risks with the patient"
)

# The reason the rate measure states when it returns no value. Spelled here
# rather than read from the declaration, so the prose a caller is handed is
# under test and not merely echoed.
_RATE_NULL_REASON = (
    "the Khorana literature reports an observed 2.5-month VTE rate range "
    "per risk group, not a point estimate"
)


def esc_band(score: int) -> str:
    """The risk groups as ESC uses them: 0 low · 1 intermediate · >=2 high.

    The oracle the declared ladder is checked against, written from
    `chk_072_07_856b54d0` ("high-risk ambulatory patients receiving systemic
    cancer therapy (Khorana score >= 2)") rather than imported from the
    calculator: the deleted `_get_risk_level` used to hold this comparison, and
    design §6.2 keeps band logic out of the module.
    """
    if score == 0:
        return "low"
    if score == 1:
        return "intermediate"
    return "high"


def published_tertile_range(score: int) -> str:
    """The observed 2.5-month rate range for the primary publication's tertile.

    The 2008 paper groups its incidence at 0 / 1-2 / >=3, which is not this
    module's band ladder. The audit payload keeps the paper's grouping so a
    2-point patient is still quoted the rate measured in patients who scored 2.
    """
    if score == 0:
        return "0.3-0.8"
    if score <= 2:
        return "1.8-2.0"
    return "6.7-7.1"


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
        """Score 2: stomach cancer (very high risk) alone → high."""
        result = calculator.calculate({
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_score_2_pancreas_cancer_only(self, calculator):
        """Score 2: pancreas cancer (very high risk) alone → high."""
        result = calculator.calculate({
            "cancer_type": "pancreas",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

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

    # -- Intermediate risk (score 1) --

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
        """Score 2: high-risk cancer + one factor → high."""
        result = calculator.calculate({
            "cancer_type": "lung",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    # -- High risk (score >= 2) --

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

    def test_band_high_at_2(self, calculator):
        """Band is `high` at score 2: ESC names ≥2 high risk, so the ladder does too."""
        result = calculator.calculate({
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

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


# ── Band ladder against ESC's own usage of the score ─────────────────────────

class TestEscBandLadder:
    """The declared ladder must reproduce the risk groups ESC itself uses.

    Checked against `esc_band`, written from `chk_072_07_856b54d0`'s "high-risk
    … (Khorana score ≥ 2)" rather than from the module, over every reachable
    score — so a floor moved by one point fails here even though the arithmetic
    is unchanged. The primary publication's ≥ 3 tertile is not the ladder; it is
    what the audit incidence table is keyed to, and
    `TestEstimatedVteRiskMeasure` pins it separately.
    """

    @pytest.fixture
    def calculator(self):
        return KhoranaCalculator()

    @pytest.mark.parametrize("score", sorted(INPUT_BY_SCORE))
    def test_every_reachable_score_takes_the_esc_band(self, calculator, score):
        result = calculator.calculate(INPUT_BY_SCORE[score])
        assert_value(result, POINTS_KEY, score)
        assert_band(result, POINTS_KEY, esc_band(score), POINTS_BANDS)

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
        assert floors == [1.0, 2.0]
        assert all(floor == round(floor) for floor in floors)

    def test_the_high_band_starts_where_esc_puts_it(self, calculator):
        """Floors `low`/None · `intermediate`/1 · `high`/2, and 2 is treated as high.

        The single assertion that ties the ladder to the guideline: at exactly 2
        the patient is banded `high` **and** carries the apixaban action, because
        `chk_072_07_856b54d0` defines that population as the high-risk one.
        """
        assert [band.at_least for band in VTE_RISK_POINTS.bands.bands] == [None, 1.0, 2.0]
        assert_band(calculator.calculate(INPUT_BY_SCORE[2]), POINTS_KEY, "high", POINTS_BANDS)
        assert get_measure(calculator.calculate(INPUT_BY_SCORE[2]), POINTS_KEY).actions
        assert_band(calculator.calculate(INPUT_BY_SCORE[1]), POINTS_KEY, "intermediate", POINTS_BANDS)
        assert get_measure(calculator.calculate(INPUT_BY_SCORE[1]), POINTS_KEY).actions == []

    def test_no_value_at_or_above_an_action_floor_is_banded_below_it(self):
        """The guard that would have failed the old ladder.

        `high` used to sit at 3 while `chk_072_07_856b54d0` fired its apixaban
        action at 2, so a treated patient was labelled a milder group in the same
        payload. A value at or above a declared action floor must land in the band
        that floor itself lands in — here the top rung, because the only
        recommendation this score carries is addressed to ESC's high-risk group.
        """
        ladder = VTE_RISK_POINTS.bands
        lowest_floor = min(action.at_least for action in VTE_RISK_POINTS.actions)
        action_band, _, _ = resolve_band(lowest_floor, ladder)
        assert action_band == "high", (
            "the band the action threshold falls in is the risk group the "
            "guideline names for that threshold"
        )
        for points in range(0, 10):
            band, _, _ = resolve_band(float(points), ladder)
            if points >= lowest_floor:
                assert band == action_band, (
                    f"a {points}-point patient crosses the {lowest_floor:g} "
                    f"threshold but is banded '{band}'"
                )


# ── The action and the band now name the same threshold (design §7) ──────────

class TestBandAndActionAgreeAtTheGuidelineThreshold:
    """The plan's Review Focus 4 reference case, as the guideline states it.

    `chk_072_07_856b54d0` supports apixaban thromboprophylaxis at Khorana >= 2
    and calls that same population high-risk, so at exactly 2 the band ladder and
    the action ladder must both say so: band `high` **and** a non-empty `actions`
    list. They stay two declarations — the action is reported because its
    threshold was crossed, and `below_the_action_threshold_crosses_nothing` shows
    a declared-but-uncrossed action still reports an empty list rather than null —
    but they no longer disagree about the patient in front of them.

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

    def test_score_two_is_high_and_carries_the_action(self, calculator):
        """Score exactly 2: band `high` AND a non-empty actions list."""
        result = calculator.calculate(INPUT_BY_SCORE[2])
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)
        measure = get_measure(result, POINTS_KEY)
        assert measure.actions, (
            "a Khorana 2 is the high-risk population the guideline names, and "
            "the apixaban recommendation hangs on the same number"
        )
        action = assert_action(result, POINTS_KEY, ACTION_FLOOR, ACTION_SOURCE)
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
        assert [(a.at_least, a.source) for a in measure.actions] == [
            (ACTION_FLOOR, cites(ACTION_SOURCE))
        ]

    def test_interpretation_carries_band_then_action(self, calculator):
        """One sentence for the band, one for the crossed action (design §8.2).

        The band word is the one the guideline uses for this threshold, and the
        action text is declared copy — the only generator-composed numeral is the
        value itself, and the 2.5 mg inside the action is declared copy and
        exempt (design §8.4).
        """
        result = calculator.calculate(INPUT_BY_SCORE[2])
        assert get_measure(result, POINTS_KEY).interpretation == (
            "Khorana VTE risk points: 2.0 points — high. "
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
            "Observed 2.5-month VTE rate range for the score tertile this "
            "patient falls into (0 / 1-2 / >=3 in the primary publication)."
        )

    def test_audit_range_follows_the_published_tertile_not_the_band(self, calculator):
        """The incidence figure is keyed to the points total, not to the band slug.

        The two groupings really do differ here: a 2-point patient is `high` on
        ESC's ladder and sits in the 1-2 tertile the primary publication measured
        at 1.8-2.0%. Keying the table by band would have rewritten that number as
        a side effect of moving the floor, so this pins both halves — the range
        the audit reports, and the fact that the band does not decide it.
        """
        for score, params in INPUT_BY_SCORE.items():
            result = calculator.calculate(params)
            assert result.audit.vte_risk_pct_range == published_tertile_range(score)
        at_two = calculator.calculate(INPUT_BY_SCORE[2])
        assert get_measure(at_two, POINTS_KEY).band == "high"
        assert at_two.audit.vte_risk_pct_range == "1.8-2.0"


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
