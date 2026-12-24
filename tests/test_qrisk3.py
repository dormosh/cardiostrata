"""Tests for the QRISK3 calculator, migrated to the standard result envelope.

Every expected number carries over verbatim (design §17.1). The pre-migration file
pinned the calculation cases by bounds (`score > 0`, `score > 10`,
`risk_level in ("low", "moderate")`) rather than by exact values, so the exact
numbers below are the pre-migration module's own output for those same inputs, read
from `git show HEAD:cardioriskmcp/calculators/qrisk3.py`; the migration commit body
records the sweep that backs the carry-over.

What changed is the shape. One `score` plus a `risk_level` string becomes one
measure, `cvd_risk_10y`, carrying its label, unit, horizon, direction and the ladder
that produced its band. Two disclosures are new: QRISK3 has no ESC anchor, so
`guideline.episode` is null and every result carries a `no_esc_anchor` warning
naming NICE as the origin of the 5% / 10% thresholds (design §16 step 4); and a
value at or above 95% is named by `saturation_risk`, because the module's
`[0, 100]` guard is present but inert for every accepted input, so design §9.4's
`result_clamped` branch never fires here.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.qrisk3 import (
    CVD_RISK_10Y,
    QRISK3Calculator,
    QRISK3Input,
    _SATURATION_WARNING_PCT,
    _saturation_disclosures,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.resolution import resolve_band
from tests.helpers.envelope import (
    cites,
    assert_band,
    assert_headline,
    assert_value,
    assert_warning,
    get_measure,
)

KEY = "cvd_risk_10y"
THRESHOLDS = [5.0, 10.0]

# Design §9.4's shared saturation threshold, restated here so a change to the
# module's constant fails a test instead of quietly moving the goalposts.
SATURATION_PCT = 95.0


def _base_input(overrides=None):
    """The 21-field input every pre-migration test case was built from."""
    data = {
        "age": 60,
        "sex": "male",
        "bmi": 25.0,
        "cholesterol_hdl_ratio": 4.5,
        "systolic_bp": 140,
        "systolic_bp_std": 9.0,
        "townsend_score": 0.0,
        "smoking_status": "non_smoker",
        "ethnicity": "white",
        "atrial_fibrillation": False,
        "atypical_antipsychotic": False,
        "corticosteroids": False,
        "chronic_kidney_disease": False,
        "erectile_dysfunction": False,
        "family_history_cvd": False,
        "migraine": False,
        "rheumatoid_arthritis": False,
        "severe_mental_illness": False,
        "systemic_lupus_erythematosus": False,
        "treated_hypertension": False,
    }
    if overrides:
        data.update(overrides)
    return data


# ── Patients sitting on the two ladder edges ────────────────────────────────
# Found by scanning the input space; the raw (unrounded) value is in each comment
# because the last two are the round-then-band correction (design §6.3.1).

BELOW_MODERATE_FLOOR = _base_input({
    "age": 40.0, "bmi": 18.0, "cholesterol_hdl_ratio": 6.0, "systolic_bp": 185,
})  # raw 4.9889593250899145 -> 4.99, `low`
RAW_JUST_BELOW_MODERATE_FLOOR = _base_input({
    "age": 40.1, "bmi": 30.0, "cholesterol_hdl_ratio": 7.0, "systolic_bp": 170,
})  # raw 4.996095342723694: the old code banded the unrounded value and said
   # `low` while printing 5.0; round-then-band says `moderate`
ON_MODERATE_FLOOR = _base_input({
    "age": 41.0, "bmi": 22.0, "cholesterol_hdl_ratio": 6.0, "systolic_bp": 185,
})  # raw 5.004995170731186 -> 5.0, `moderate`
ABOVE_MODERATE_FLOOR = _base_input({
    "age": 40.0, "bmi": 30.0, "cholesterol_hdl_ratio": 4.0, "systolic_bp": 210,
})  # raw 5.013556472437807 -> 5.01, `moderate`
BELOW_HIGH_FLOOR = _base_input({
    "age": 46.0, "bmi": 30.0, "cholesterol_hdl_ratio": 5.0, "systolic_bp": 210,
})  # raw 9.98739570043865 -> 9.99, `moderate`
RAW_JUST_BELOW_HIGH_FLOOR = _base_input({
    "age": 40.2, "bmi": 20.0, "cholesterol_hdl_ratio": 8.0, "systolic_bp": 218,
})  # raw 9.99594187446018 -> 10.0, `high` for the same reason
ON_HIGH_FLOOR = _base_input({
    "age": 42.5, "bmi": 30.0, "cholesterol_hdl_ratio": 6.0, "systolic_bp": 220,
})  # raw 10.004465585412802 -> 10.0, `high`

# Every risk factor on, at the top corner of the accepted input box: the linear
# predictor is 7.9211, so `0.977268040180206 ** exp(a)` is 3.09e-28 — not zero, no
# underflow — and `1 -` that rounds to exactly 1.0 in binary64, so the reported
# value is exactly 100.0.
SATURATED_PATIENT = _base_input({
    "age": 84.0, "bmi": 60.0, "cholesterol_hdl_ratio": 15.0, "systolic_bp": 220,
    "systolic_bp_std": 30.0, "townsend_score": 15.0, "smoking_status": "heavy_smoker",
    "ethnicity": "pakistani", "diabetes_status": "type2",
    "atrial_fibrillation": True, "atypical_antipsychotic": True,
    "corticosteroids": True, "chronic_kidney_disease": True,
    "erectile_dysfunction": True, "family_history_cvd": True, "migraine": True,
    "rheumatoid_arthritis": True, "severe_mental_illness": True,
    "systemic_lupus_erythematosus": True, "treated_hypertension": True,
})

# The bottom corner of the same box.
LOWEST_CORNER = _base_input({
    "age": 40.0, "bmi": 15.0, "cholesterol_hdl_ratio": 1.0, "systolic_bp": 80,
    "systolic_bp_std": 0.0, "townsend_score": -15.0, "smoking_status": "non_smoker",
    "ethnicity": "chinese",
})


@pytest.fixture
def calculator():
    return QRISK3Calculator()


class TestGridBoundary:
    """`at_least` is inclusive on the measure's 2 dp grid (design §6.3)."""

    def test_the_grid_points_around_the_moderate_floor(self, calculator):
        assert_value(calculator.calculate(BELOW_MODERATE_FLOOR), KEY, 4.99)
        assert_band(calculator.calculate(BELOW_MODERATE_FLOOR), KEY, "low", THRESHOLDS)
        assert_value(calculator.calculate(ON_MODERATE_FLOOR), KEY, 5.0)
        assert_band(calculator.calculate(ON_MODERATE_FLOOR), KEY, "moderate", THRESHOLDS)
        assert_value(calculator.calculate(ABOVE_MODERATE_FLOOR), KEY, 5.01)
        assert_band(calculator.calculate(ABOVE_MODERATE_FLOOR), KEY, "moderate", THRESHOLDS)

    def test_the_grid_points_around_the_high_floor(self, calculator):
        assert_value(calculator.calculate(BELOW_HIGH_FLOOR), KEY, 9.99)
        assert_band(calculator.calculate(BELOW_HIGH_FLOOR), KEY, "moderate", THRESHOLDS)
        assert_value(calculator.calculate(ON_HIGH_FLOOR), KEY, 10.0)
        assert_band(calculator.calculate(ON_HIGH_FLOOR), KEY, "high", THRESHOLDS)

    def test_a_raw_value_just_under_a_floor_reports_the_floor_and_bands_above_it(
        self, calculator
    ):
        """The round-then-band correction, in the upward direction (design §6.3.1).

        Pre-migration these two patients printed `5.0` / `10.0` and reported the
        lower band, because the deleted `_get_risk_level` compared the unrounded
        value. Each payload contradicted its own `band_thresholds`.
        """
        lower = calculator.calculate(RAW_JUST_BELOW_MODERATE_FLOOR)
        assert_value(lower, KEY, 5.0)
        assert_band(lower, KEY, "moderate", THRESHOLDS)

        upper = calculator.calculate(RAW_JUST_BELOW_HIGH_FLOOR)
        assert_value(upper, KEY, 10.0)
        assert_band(upper, KEY, "high", THRESHOLDS)

    def test_the_declared_ladder_bands_the_grid_points_around_both_floors(self):
        ladder = CVD_RISK_10Y.bands
        expected = {
            4.99: "low", 5.0: "moderate", 5.01: "moderate",
            9.99: "moderate", 10.0: "high", 10.01: "high",
        }
        for value, band in expected.items():
            assert resolve_band(value, ladder)[0] == band

    def test_both_floors_are_the_nice_values_themselves(self):
        """NICE's thresholds are `>=5%` and `>=10%`, so they are stated as 5.0 and
        10.0 rather than as the grid point above (design §6.3)."""
        floors = {band.slug: band.at_least for band in CVD_RISK_10Y.bands.bands}
        assert floors == {"low": None, "moderate": 5.0, "high": 10.0}


class TestInputModel:
    """The pre-migration `TestInputModel` cases, unchanged."""

    def test_valid_input(self):
        result = QRISK3Input.model_validate(_base_input())
        assert result.age == 60
        assert result.sex == "male"
        assert result.bmi == 25.0
        assert result.smoking_status == "non_smoker"
        assert result.ethnicity == "white"
        assert result.atrial_fibrillation is False
        assert result.diabetes_status == "none"

    def test_boolean_string_normalization(self):
        result = QRISK3Input.model_validate(_base_input({
            "atrial_fibrillation": "yes",
            "diabetes_status": "type2",
            "family_history_cvd": "1",
            "chronic_kidney_disease": "true",
            "erectile_dysfunction": "0",
        }))
        assert result.atrial_fibrillation is True
        assert result.diabetes_status == "type2"
        assert result.family_history_cvd is True
        assert result.chronic_kidney_disease is True
        assert result.erectile_dysfunction is False

    def test_invalid_age_too_low(self):
        with pytest.raises(ValidationError):
            QRISK3Input.model_validate(_base_input({"age": 30}))

    def test_invalid_age_too_high(self):
        with pytest.raises(ValidationError):
            QRISK3Input.model_validate(_base_input({"age": 90}))

    def test_missing_required_field_age(self):
        data = _base_input()
        del data["age"]
        with pytest.raises(ValidationError) as exc_info:
            QRISK3Input.model_validate(data)
        field_errors = [e["loc"][0] for e in exc_info.value.errors()]
        assert "age" in field_errors

    def test_smoking_status_normalization(self):
        """Test that smoking status is normalized correctly."""
        result = QRISK3Input.model_validate(_base_input({"smoking_status": "Non Smoker"}))
        assert result.smoking_status == "non_smoker"

    def test_ethnicity_normalization(self):
        """Test that ethnicity is normalized correctly."""
        result = QRISK3Input.model_validate(_base_input({"ethnicity": "Black Caribbean"}))
        assert result.ethnicity == "black_caribbean"

    def test_diabetes_status_normalization(self):
        """Test that diabetes status is normalized correctly."""
        result = QRISK3Input.model_validate(_base_input({"diabetes_status": "Type1"}))
        assert result.diabetes_status == "type1"

    def test_required_boolean_fields(self):
        """Test that all 11 boolean risk factor fields are required."""
        data = _base_input()
        del data["atrial_fibrillation"]
        with pytest.raises(ValidationError):
            QRISK3Input.model_validate(data)

        data_missing_all = {
            "age": 60,
            "sex": "male",
            "bmi": 25.0,
            "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140,
            "systolic_bp_std": 9.0,
            "townsend_score": 0.0,
            "smoking_status": "non_smoker",
            "ethnicity": "white",
        }
        with pytest.raises(ValidationError) as exc_info:
            QRISK3Input.model_validate(data_missing_all)
        field_errors = {e["loc"][0] for e in exc_info.value.errors()}
        required_booleans = {
            "atrial_fibrillation", "atypical_antipsychotic", "corticosteroids",
            "chronic_kidney_disease", "erectile_dysfunction", "family_history_cvd",
            "migraine", "rheumatoid_arthritis", "severe_mental_illness",
            "systemic_lupus_erythematosus", "treated_hypertension",
        }
        assert required_booleans.issubset(field_errors)


class TestCalculate:
    """The pre-migration `TestCalculate` cases, bounds and bands verbatim."""

    def test_male_low_risk_baseline(self, calculator):
        """Test a male with low risk factors."""
        input_data = _base_input({
            "age": 50, "bmi": 24.0, "cholesterol_hdl_ratio": 4.0, "systolic_bp": 120,
            "systolic_bp_std": 8.0, "townsend_score": -2.0,
        })
        result = calculator.calculate(input_data)
        assert get_measure(result, KEY).value > 0
        assert get_measure(result, KEY).band in ("low", "moderate")

    def test_female_low_risk_baseline(self, calculator):
        """Test a female with low risk factors."""
        input_data = _base_input({
            "age": 50, "sex": "female", "bmi": 24.0, "cholesterol_hdl_ratio": 4.0,
            "systolic_bp": 120, "systolic_bp_std": 8.0, "townsend_score": -2.0,
        })
        result = calculator.calculate(input_data)
        assert get_measure(result, KEY).value > 0
        assert get_measure(result, KEY).band in ("low", "moderate")

    def test_male_high_risk_all_factors(self, calculator):
        """Test a male with many risk factors. The pre-migration file pinned
        `score > 10` and `risk_level == "high"`; the value it printed for this
        patient was 99.87, which is why the same input also carries a
        `saturation_risk` warning now."""
        input_data = _base_input({
            "age": 70, "bmi": 32.0, "cholesterol_hdl_ratio": 6.0, "systolic_bp": 160,
            "systolic_bp_std": 12.0, "townsend_score": 5.0,
            "smoking_status": "heavy_smoker", "ethnicity": "pakistani",
            "atrial_fibrillation": True, "chronic_kidney_disease": True,
            "diabetes_status": "type2", "erectile_dysfunction": True,
            "family_history_cvd": True, "rheumatoid_arthritis": True,
            "severe_mental_illness": True, "treated_hypertension": True,
        })
        result = calculator.calculate(input_data)
        assert get_measure(result, KEY).value > 10
        assert_band(result, KEY, "high", THRESHOLDS)

    def test_female_with_migraine(self, calculator):
        """Test a female with migraine (additional risk factor for females)."""
        input_data = _base_input({
            "age": 55, "sex": "female", "bmi": 26.0, "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 130, "systolic_bp_std": 9.0, "townsend_score": 1.0,
            "smoking_status": "light_smoker", "migraine": True,
        })
        result = calculator.calculate(input_data)
        assert get_measure(result, KEY).value > 0


class TestMeasureDeclaration:
    def test_measure_identity_matches_appendix_a(self):
        spec = CVD_RISK_10Y
        assert spec.key == KEY
        assert spec.unit == "percent"
        assert spec.direction == "higher_is_worse"
        assert spec.horizon == "10y"
        assert spec.precision == 2

    def test_one_measure_is_declared_and_it_is_the_headline(self, calculator):
        assert len(calculator.measures) == 1
        assert calculator.headline == KEY
        assert_headline(calculator.calculate(_base_input()), KEY)

    def test_the_measure_declares_no_actions(self):
        """Design §7: an action needs a source node, and this score has no ESC node
        to source one to. NICE's >=10% statin threshold is not an ESC recommendation
        and Task 29 does not reach non-ESC sources."""
        assert CVD_RISK_10Y.actions is None

    def test_the_measure_cannot_return_null(self, calculator):
        """The declaration states no `null_reason`, and the call proves it.

        Every predictor is required except `diabetes_status`, and the
        proportional-hazards form is defined for all of them. The half of the claim
        that can fail for a behavioural reason is the call, so both ends of the
        model's range are asserted.
        """
        assert CVD_RISK_10Y.null_reason is None
        for patient in (LOWEST_CORNER, SATURATED_PATIENT):
            assert get_measure(calculator.calculate(patient), KEY).value is not None


class TestNoEscAnchor:
    def test_guideline_has_no_episode_and_carries_the_publication(self, calculator):
        """Design §16 step 4, as audit §3 records it: episode `—`, definition
        ❓ QRISK3, bands ❓ NICE, recommendation ❓ no ESC anchor. Task 6 fills the
        two citation strings with what the corpus actually says, not with a
        cut-off it never printed."""
        guideline = calculator.calculate(_base_input()).guideline
        assert guideline.episode is None
        assert guideline.definition is None
        assert "Hippisley-Cox" in guideline.primary_publication

    def test_bands_name_the_mention_and_flag_the_score2_coincidence(self, calculator):
        """5% and 10% are ESC numbers - for SCORE2, in another instrument's table.

        `ehab484` Table 5 prints 5.0 / 10.0 as the SCORE2 50-69 year boundaries.
        A caller holding a QRISK3 total and an ESC table can match those two
        numbers, so the payload says they are a coincidence, not a shared ladder.
        """
        bands = calculator.calculate(_base_input()).guideline.bands
        assert "no ESC node bands this score" in bands
        assert cites("chk_023_01_af86d4a3") in bands
        assert "QRISK3's own publication" in bands
        assert cites("tbl_ehab484-T5") in bands
        assert "SCORE2 boundaries for ages 50-69" in bands
        assert "different instrument and different outcome" in bands

    def test_recommendation_calls_the_only_mention_a_mention(self, calculator):
        rec = calculator.calculate(_base_input()).guideline.recommendation
        assert cites("chk_023_01_af86d4a3") in rec
        assert "QRISK3 findings in the UK" in rec
        assert "as a mention rather than an endorsement" in rec
        assert "no ESC guideline assigns QRISK3 a class" in rec

    def test_every_result_warns_that_there_is_no_esc_anchor(self, calculator):
        warnings = assert_warning(calculator.calculate(_base_input()), "no_esc_anchor")
        assert len(warnings) == 1
        assert "NICE" in warnings[0].message

    def test_the_anchor_warning_does_not_depend_on_the_value(self, calculator):
        assert_warning(calculator.calculate(SATURATED_PATIENT), "no_esc_anchor")


class TestClampIsInert:
    """The `[0, 100]` guard stays, and never bites.

    `1 - S ** exp(a)` with `0 < S < 1` and `exp(a) > 0` is confined to `(0, 100]` —
    the top corner reaches 100.0 because `math.pow` there is 3.09e-28 and
    `1 - 3.09e-28` rounds to exactly 1.0 in binary64, not because the power
    underflows —
    so `max(0.0, min(100.0, risk_pct))` can never change a number for an accepted
    input. The migration sweep counted 0 clamp bites over 576,000 grid rows;
    these pins keep both ends of the scale visible without re-running it.
    """

    def test_the_highest_corner_reaches_100_without_being_clamped(self, calculator):
        result = calculator.calculate(SATURATED_PATIENT)
        assert_value(result, KEY, 100.0)
        assert_band(result, KEY, "high", THRESHOLDS)
        codes = [warning.code for warning in result.warnings]
        assert "result_clamped" not in codes

    def test_the_lowest_corner_stays_above_zero(self, calculator):
        result = calculator.calculate(LOWEST_CORNER)
        value = get_measure(result, KEY).value
        assert 0.0 < value < 1.0
        codes = [warning.code for warning in result.warnings]
        assert "result_clamped" not in codes


class TestSaturationDisclosure:
    def test_the_module_threshold_and_the_test_constant_agree(self):
        assert _SATURATION_WARNING_PCT == SATURATION_PCT

    def test_a_saturated_value_is_named_by_saturation_risk(self, calculator):
        result = calculator.calculate(SATURATED_PATIENT)
        warnings = assert_warning(result, "saturation_risk")
        assert len(warnings) == 1
        assert KEY in warnings[0].message

    def test_a_saturated_value_is_not_also_reported_as_clamped(self, calculator):
        """Design §9.4: never both codes for the same key."""
        codes = [warning.code for warning in calculator.calculate(SATURATED_PATIENT).warnings]
        assert codes.count("saturation_risk") == 1
        assert "result_clamped" not in codes

    def test_an_unsaturated_value_emits_no_saturation_warning(self, calculator):
        codes = [warning.code for warning in calculator.calculate(_base_input()).warnings]
        assert "saturation_risk" not in codes
        assert "result_clamped" not in codes

    def test_the_trigger_reads_the_reported_value_not_the_raw_float(self):
        """A raw 94.9964 prints as 95.0, and the disclosure has to agree with the
        number beside it."""
        assert _saturation_disclosures(95.0, clamp_bit=False)
        assert not _saturation_disclosures(94.99, clamp_bit=False)

    def test_the_clamped_branch_exists_and_names_the_key(self):
        """The branch the guard would take if it ever bit, pinned directly because
        no accepted input can reach it (see TestClampIsInert)."""
        warnings = _saturation_disclosures(100.0, clamp_bit=True)
        assert [warning.code for warning in warnings] == ["result_clamped"]
        assert KEY in warnings[0].message


class TestEnvelopeShape:
    def test_result_is_a_risk_result_with_one_measure(self, calculator):
        result = calculator.calculate(_base_input())
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "qrisk3"
        assert len(result.scores) == 1
        assert result.headline == KEY

    def test_audit_is_null(self, calculator):
        """Design §18 decision 12: the 23 predictor terms are not scored items, so
        this calculator ships no audit payload."""
        assert calculator.calculate(_base_input()).audit is None

    def test_no_sentinel_band_string_survives(self, calculator):
        dumped = calculator.calculate(_base_input()).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped

    def test_interpretation_states_the_value_and_the_band(self, calculator):
        measure = get_measure(calculator.calculate(ON_HIGH_FLOOR), KEY)
        assert measure.interpretation.startswith(f"{measure.label}: 10.0% — high.")

    def test_the_diabetes_default_records_no_assumption(self, calculator):
        """`diabetes_status` keeps its pre-migration default of `none`, and design
        §9.3 does not list it: it is a clinical assertion the caller makes by
        omission, not a selector that moves a pointer, so it is out of this task.
        The record belongs to whichever task rules on defaulted clinical inputs."""
        assert calculator.calculate(_base_input()).assumptions == []


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "qrisk3"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() == QRISK3Input

    def test_schema_lists_every_input_field(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert "townsend_score" in properties
        assert "diabetes_status" in properties
