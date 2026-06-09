"""Tests for the Khorana Risk Score calculator."""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.khorana import (
    CancerType,
    HIGH_RISK_CANCERS,
    KhoranaCalculator,
    KhoranaInput,
    VERY_HIGH_RISK_CANCERS,
)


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
        assert result.score == 0
        assert result.risk_level == "low"
        assert result.score_type == "points"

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
        assert result.score == 1
        assert result.risk_level == "intermediate"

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
        assert result.score == 2
        assert result.risk_level == "intermediate"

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
        assert result.score == 2
        assert result.risk_level == "intermediate"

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
        assert result.score == 1
        assert result.risk_level == "intermediate"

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
            assert result.score == 2, f"Expected 2 for {cancer.value}, got {result.score}"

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
            assert result.score == 1, f"Expected 1 for {cancer.value}, got {result.score}"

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
        assert result.score == 1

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
        assert result.score == 0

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
        assert result.score == 1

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
        assert result.score == 0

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
        assert result.score == 1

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
        assert result.score == 0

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
        assert result.score == 1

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
        assert result.score == 0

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
        assert result.score == 1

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
        assert result.score == 0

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
        assert result.score == 1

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
        assert result.score == 1
        assert result.risk_level == "intermediate"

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
        assert result.score == 2
        assert result.risk_level == "intermediate"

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
        assert result.score == 3
        assert result.risk_level == "high"

    def test_score_4_high_risk(self, calculator):
        """Score 3: high-risk cancer + two factors → high."""
        result = calculator.calculate({
            "cancer_type": "lung",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 9,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert result.score == 3
        assert result.risk_level == "high"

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
        assert result.score == 5
        assert result.risk_level == "high"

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
        assert result.score == 6
        assert result.risk_level == "high"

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
        assert result.score == 6
        assert result.risk_level == "high"

    # -- Risk level boundary tests --

    def test_risk_level_low_at_0(self, calculator):
        """Risk level is 'low' at score 0."""
        result = calculator.calculate({
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert result.risk_level == "low"

    def test_risk_level_intermediate_at_1(self, calculator):
        """Risk level is 'intermediate' at score 1."""
        result = calculator.calculate({
            "cancer_type": "lung",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert result.risk_level == "intermediate"

    def test_risk_level_intermediate_at_2(self, calculator):
        """Risk level is 'intermediate' at score 2."""
        result = calculator.calculate({
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert result.risk_level == "intermediate"

    def test_risk_level_high_at_3(self, calculator):
        """Risk level is 'high' at score 3."""
        result = calculator.calculate({
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        })
        assert result.risk_level == "high"