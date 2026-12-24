"""Tests for the Framingham Hard CHD calculator, migrated to the result envelope.

Every expected number carries over verbatim (design §17.1). The hand-run
`_compute_expected_risk` helper is the pre-migration one, unchanged, including its
`max(0.0, min(1.0, risk)) * 100.0` tail, so the re-derivation still pins the same
arithmetic the module performs.

What changed is the shape: one `score` plus a `risk_level` string becomes one
measure, `hard_chd_risk_10y`, carrying its label, unit, horizon, direction and the
ladder that produced its band. Two disclosures are new. The score has no ESC
anchor, so `guideline.episode` is null and every result carries a `no_esc_anchor`
warning naming the NCEP ATP III origin of the 10% / 20% thresholds (design §16 step
4); `guideline.bands` states the same provenance and names the two corpus passages
that mention the score. And a value at or above 95% is named by a `saturation_risk`
warning: the module
keeps its `[0, 1]` guard, but that guard is inert for every accepted input, so
design §9.4's `result_clamped` branch never fires here and the value branch does.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.framingham_hard_chd import (
    HARD_CHD_RISK_10Y,
    _SATURATION_WARNING_PCT,
    FraminghamHardCHDCalculator,
    FraminghamHardCHDInput,
    _FRAMINGHAM_COEFFICIENTS,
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

KEY = "hard_chd_risk_10y"
THRESHOLDS = [10.0, 20.0]

# Design §9.4's shared saturation threshold, restated here so a change to the
# module's constant fails a test instead of quietly moving the goalposts.
SATURATION_PCT = 95.0


def _valid_data(overrides=None):
    data = {
        "age": 45,
        "sex": "male",
        "smoker": True,
        "total_cholesterol": 200,
        "hdl_cholesterol": 45,
        "systolic_bp": 130,
        "bp_medication": False,
    }
    if overrides:
        data.update(overrides)
    return data


def _compute_expected_risk(sex: str, age: int, tc: float, hdl: float,
                           sbp: float, bp_treated: bool, smoker: bool) -> float:
    """Manually compute expected Framingham risk using the formula."""
    c = _FRAMINGHAM_COEFFICIENTS[sex]
    ln_age = math.log(age)
    ln_tc = math.log(tc)
    ln_hdl = math.log(hdl)
    ln_sbp = math.log(sbp)
    bp_val = 1 if bp_treated else 0
    smoke_val = 1 if smoker else 0

    age_cap = 70 if sex == "male" else 78
    ln_age_for_smoker = math.log(min(age, age_cap)) if smoker else ln_age

    L = (
        c["ln_age"] * ln_age
        + c["ln_tc"] * ln_tc
        + c["ln_hdl"] * ln_hdl
        + c["ln_sbp"] * ln_sbp
        + c["bp_treated"] * bp_val
        + c["smoker"] * smoke_val
        + c["ln_age_ln_tc"] * ln_age * ln_tc
        + c["ln_age_smoker"] * ln_age_for_smoker * smoke_val
        + c["intercept"]
    )

    if sex == "male":
        L += c["ln_age_ln_age"] * ln_age * ln_age

    baseline = c["baseline_survival"]
    risk = 1.0 - baseline ** math.exp(L)
    return max(0.0, min(1.0, risk)) * 100.0


# ── Patients sitting on the two ladder edges ────────────────────────────────
# Found by scanning the input space; the raw (unrounded) value is recorded in each
# comment because the last one is the round-then-band correction (design §6.3.1).

BELOW_MODERATE_FLOOR = _valid_data({
    "age": 20, "smoker": True, "total_cholesterol": 340, "hdl_cholesterol": 55,
    "systolic_bp": 240, "bp_medication": False,
})  # raw 9.985061376513727 -> 9.99, `low`
ON_MODERATE_FLOOR = _valid_data({
    "age": 20, "smoker": True, "total_cholesterol": 310, "hdl_cholesterol": 30,
    "systolic_bp": 245, "bp_medication": False,
})  # raw 10.000482032923951 -> 10.0, `moderate`
ABOVE_MODERATE_FLOOR = _valid_data({
    "age": 20, "smoker": True, "total_cholesterol": 305, "hdl_cholesterol": 20,
    "systolic_bp": 200, "bp_medication": False,
})  # raw 10.01207595408392 -> 10.01, `moderate`
BELOW_HIGH_FLOOR = _valid_data({
    "age": 20, "smoker": True, "total_cholesterol": 380, "hdl_cholesterol": 30,
    "systolic_bp": 165, "bp_medication": False,
})  # raw 19.991685842509753 -> 19.99, `moderate`
RAW_JUST_BELOW_HIGH_FLOOR = _valid_data({
    "age": 20, "smoker": True, "total_cholesterol": 410, "hdl_cholesterol": 55,
    "systolic_bp": 175, "bp_medication": False,
})  # raw 19.995664672375003: the old code banded the unrounded value and said
   # `moderate` while printing 20.0; round-then-band says `high`
ON_HIGH_FLOOR = _valid_data({
    "age": 20, "smoker": True, "total_cholesterol": 365, "hdl_cholesterol": 30,
    "systolic_bp": 200, "bp_medication": False,
})  # raw 20.00504180336764 -> 20.01, `high`

# The maximum-risk corner of the accepted input box: the linear predictor is
# 6.4288, so `0.9402 ** exp(L)` is 2.58e-17 — not zero, no underflow — and `1 -`
# that rounds to exactly 1.0 in binary64, so the probability reaches exactly 1.0 and
# the reported value is 100.0.
SATURATED_PATIENT = _valid_data({
    "age": 20, "smoker": True, "total_cholesterol": 500, "hdl_cholesterol": 1,
    "systolic_bp": 180, "bp_medication": True,
})


@pytest.fixture
def calculator():
    return FraminghamHardCHDCalculator()


class TestGridBoundary:
    """`at_least` is inclusive on the measure's 2 dp grid (design §6.3)."""

    def test_the_grid_points_around_the_moderate_floor(self, calculator):
        assert_value(calculator.calculate(BELOW_MODERATE_FLOOR), KEY, 9.99)
        assert_band(calculator.calculate(BELOW_MODERATE_FLOOR), KEY, "low", THRESHOLDS)
        assert_value(calculator.calculate(ON_MODERATE_FLOOR), KEY, 10.0)
        assert_band(calculator.calculate(ON_MODERATE_FLOOR), KEY, "moderate", THRESHOLDS)
        assert_value(calculator.calculate(ABOVE_MODERATE_FLOOR), KEY, 10.01)
        assert_band(calculator.calculate(ABOVE_MODERATE_FLOOR), KEY, "moderate", THRESHOLDS)

    def test_the_grid_points_around_the_high_floor(self, calculator):
        assert_value(calculator.calculate(BELOW_HIGH_FLOOR), KEY, 19.99)
        assert_band(calculator.calculate(BELOW_HIGH_FLOOR), KEY, "moderate", THRESHOLDS)
        assert_value(calculator.calculate(ON_HIGH_FLOOR), KEY, 20.01)
        assert_band(calculator.calculate(ON_HIGH_FLOOR), KEY, "high", THRESHOLDS)

    def test_a_raw_value_just_under_20_reports_20_and_bands_high(self, calculator):
        """The round-then-band correction, in the upward direction (design §6.3.1).

        Pre-migration this patient printed `20.0` with `risk_level: "moderate"`,
        because the deleted `_get_risk_level` compared the unrounded 19.9957 against
        `>= 20.0`. The payload contradicted its own `band_thresholds`.
        """
        result = calculator.calculate(RAW_JUST_BELOW_HIGH_FLOOR)
        assert_value(result, KEY, 20.0)
        assert_band(result, KEY, "high", THRESHOLDS)

    def test_the_declared_ladder_bands_the_grid_points_around_both_floors(self):
        ladder = HARD_CHD_RISK_10Y.bands
        expected = {
            9.99: "low", 10.0: "moderate", 10.01: "moderate",
            19.99: "moderate", 20.0: "high", 20.01: "high",
        }
        for value, band in expected.items():
            assert resolve_band(value, ladder)[0] == band

    def test_both_floors_are_the_guideline_values_themselves(self):
        """Unlike `euroscore_ii`, these thresholds were already inclusive, so they
        are stated as 10.0 and 20.0 rather than as the grid point above."""
        floors = {band.slug: band.at_least for band in HARD_CHD_RISK_10Y.bands.bands}
        assert floors == {"low": None, "moderate": 10.0, "high": 20.0}


class TestCalculate:
    """The pre-migration `TestCalculate` cases, numbers verbatim."""

    def test_male_low_risk(self, calculator):
        input_data = _valid_data({
            "age": 42, "sex": "male", "smoker": False,
            "total_cholesterol": 150, "hdl_cholesterol": 65,
            "systolic_bp": 110, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("male", 42, 150, 65, 110, False, False)
        assert abs(get_measure(result, KEY).value - round(expected, 2)) < 0.01
        assert_band(result, KEY, "low", THRESHOLDS)

    def test_male_high_risk(self, calculator):
        input_data = _valid_data({
            "age": 67, "smoker": True,
            "total_cholesterol": 250, "hdl_cholesterol": 30,
            "systolic_bp": 170, "bp_medication": True,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("male", 67, 250, 30, 170, True, True)
        assert abs(get_measure(result, KEY).value - round(expected, 2)) < 0.01
        assert get_measure(result, KEY).band in ("moderate", "high")

    def test_female_low_risk(self, calculator):
        input_data = _valid_data({
            "age": 42, "sex": "female", "smoker": False,
            "total_cholesterol": 150, "hdl_cholesterol": 65,
            "systolic_bp": 110, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("female", 42, 150, 65, 110, False, False)
        assert abs(get_measure(result, KEY).value - round(expected, 2)) < 0.01
        assert_band(result, KEY, "low", THRESHOLDS)

    def test_female_high_risk(self, calculator):
        input_data = _valid_data({
            "age": 77, "sex": "female", "smoker": True,
            "total_cholesterol": 300, "hdl_cholesterol": 30,
            "systolic_bp": 170, "bp_medication": True,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("female", 77, 300, 30, 170, True, True)
        assert abs(get_measure(result, KEY).value - round(expected, 2)) < 0.01
        assert get_measure(result, KEY).band in ("moderate", "high")

    def test_male_age_cap_for_smoker(self, calculator):
        """Age > 70 for men caps ln(Age) in smoker interaction."""
        input_data = _valid_data({
            "age": 72, "smoker": True,
            "total_cholesterol": 200, "hdl_cholesterol": 45,
            "systolic_bp": 130, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("male", 72, 200, 45, 130, False, True)
        assert abs(get_measure(result, KEY).value - round(expected, 2)) < 0.01

    def test_female_age_cap_for_smoker(self, calculator):
        """Age > 78 for women caps ln(Age) in smoker interaction."""
        input_data = _valid_data({
            "age": 79, "sex": "female", "smoker": True,
            "total_cholesterol": 200, "hdl_cholesterol": 45,
            "systolic_bp": 130, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        expected = _compute_expected_risk("female", 79, 200, 45, 130, False, True)
        assert abs(get_measure(result, KEY).value - round(expected, 2)) < 0.01

    def test_risk_level_low(self, calculator):
        input_data = _valid_data({
            "age": 25, "smoker": False,
            "total_cholesterol": 150, "hdl_cholesterol": 60,
            "systolic_bp": 110, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        assert_band(result, KEY, "low", THRESHOLDS)
        assert get_measure(result, KEY).value < 10.0

    def test_score_is_percentage(self, calculator):
        """Score should be a percentage between 0 and 100."""
        input_data = _valid_data({
            "age": 55, "sex": "female", "smoker": False,
            "total_cholesterol": 180, "hdl_cholesterol": 55,
            "systolic_bp": 120, "bp_medication": False,
        })
        value = get_measure(calculator.calculate(input_data), KEY).value
        assert 0 <= value <= 100


class TestInputModel:
    """The pre-migration `TestInputModel` cases, unchanged."""

    def test_valid_input(self):
        result = FraminghamHardCHDInput.model_validate(_valid_data())
        assert result.age == 45
        assert result.sex == "male"
        assert result.smoker is True

    def test_sex_normalization(self):
        assert FraminghamHardCHDInput.model_validate(_valid_data({"sex": "M"})).sex == "male"
        assert FraminghamHardCHDInput.model_validate(_valid_data({"sex": "f"})).sex == "female"

    def test_invalid_age_too_low(self):
        with pytest.raises(ValidationError):
            FraminghamHardCHDInput.model_validate(_valid_data({"age": 19}))

    def test_invalid_age_too_high(self):
        with pytest.raises(ValidationError):
            FraminghamHardCHDInput.model_validate(_valid_data({"age": 80}))


class TestMeasureDeclaration:
    def test_measure_identity_matches_appendix_a(self):
        spec = HARD_CHD_RISK_10Y
        assert spec.key == KEY
        assert spec.unit == "percent"
        assert spec.direction == "higher_is_worse"
        assert spec.horizon == "10y"
        assert spec.precision == 2

    def test_one_measure_is_declared_and_it_is_the_headline(self, calculator):
        assert len(calculator.measures) == 1
        assert calculator.headline == KEY
        assert_headline(calculator.calculate(_valid_data()), KEY)

    def test_the_measure_declares_no_actions(self):
        """Design §7: no action without a source, and this score has no ESC node to
        source one to. Task 29 runs the action pass."""
        assert HARD_CHD_RISK_10Y.actions is None

    def test_the_measure_cannot_return_null(self, calculator):
        """The declaration states no `null_reason`, and the call proves it.

        Every input is required and the survival complement is defined for all of
        them. The half of the claim that can fail for a behavioural reason is the
        call, so both ends of the model's range are asserted.
        """
        assert HARD_CHD_RISK_10Y.null_reason is None
        for patient in (BELOW_MODERATE_FLOOR, SATURATED_PATIENT):
            assert get_measure(calculator.calculate(patient), KEY).value is not None


class TestNoEscAnchor:
    def test_guideline_has_no_episode_and_carries_the_publication(self, calculator):
        """Design §16 step 4, as audit §3 records it: episode `—`, definition, band
        and recommendation all ❓. Task 29 re-runs the procedure and records the
        PMID; nothing here invents a node id. Task 6 fills `bands`, and the node ids
        in it are the corpus mentions Task 29 found, not sources for the cut-offs."""
        guideline = calculator.calculate(_valid_data()).guideline
        assert guideline.episode is None
        assert guideline.definition is None
        assert guideline.recommendation is None
        assert "D'Agostino" in guideline.primary_publication

    def test_bands_name_the_ladder_source_and_the_only_corpus_number(self, calculator):
        """The 10% / 20% floors belong to NCEP ATP III, and the payload says so.

        The one number the corpus puts beside a Framingham score is a >20%
        association with resistant hypertension (`ehy339` Sec 8.1.2) - a different
        outcome and no category for this measure - so naming it must not read as
        citing the ladder.
        """
        bands = calculator.calculate(_valid_data()).guideline.bands
        assert "no ESC node bands this score" in bands
        assert cites("chk_079_03_c94b0083") in bands
        assert "Framingham 10 year coronary risk score >20%" in bands
        assert cites("chk_013_01_e42cf959") in bands
        assert "NCEP ATP III 10-year category scheme" in bands
        assert "not an ESC threshold" in bands

    def test_every_result_warns_that_there_is_no_esc_anchor(self, calculator):
        warnings = assert_warning(calculator.calculate(_valid_data()), "no_esc_anchor")
        assert len(warnings) == 1
        assert "NCEP ATP III" in warnings[0].message

    def test_the_anchor_warning_does_not_depend_on_the_value(self, calculator):
        assert_warning(calculator.calculate(SATURATED_PATIENT), "no_esc_anchor")


class TestClampIsInert:
    """The `[0, 1]` guard stays, and never bites.

    `1 - S ** exp(L)` with `0 < S < 1` and `exp(L) > 0` is confined to `(0, 1]`, so
    `max(0.0, min(1.0, p))` can never change a number for an accepted input. The
    migration sweep counted 0 clamp bites in 302,400 accepted inputs; these pins
    keep the guard's two ends visible without re-running that sweep.
    """

    def test_the_highest_corner_reaches_100_without_being_clamped(self, calculator):
        result = calculator.calculate(SATURATED_PATIENT)
        assert_value(result, KEY, 100.0)
        assert_band(result, KEY, "high", THRESHOLDS)
        codes = [warning.code for warning in result.warnings]
        assert "result_clamped" not in codes

    def test_the_lowest_corner_reports_zero_without_being_clamped(self, calculator):
        """The floor of the scale is reached by rounding, not by the guard.

        The raw probability at this corner is 3.07807634936097e-08, so the 2 dp
        grid prints 0.0 while `max(0.0, ...)` had nothing to do.
        """
        input_data = _valid_data({
            "age": 20, "sex": "female", "smoker": False,
            "total_cholesterol": 100, "hdl_cholesterol": 150,
            "systolic_bp": 70, "bp_medication": False,
        })
        result = calculator.calculate(input_data)
        assert_value(result, KEY, 0.0)
        assert_band(result, KEY, "low", THRESHOLDS)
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
        codes = [warning.code for warning in calculator.calculate(_valid_data()).warnings]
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
        result = calculator.calculate(_valid_data())
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "framingham_hard_chd"
        assert len(result.scores) == 1
        assert result.headline == KEY

    def test_audit_is_null(self, calculator):
        """Design §18 decision 12: no per-item breakdown, so no audit payload."""
        assert calculator.calculate(_valid_data()).audit is None

    def test_no_sentinel_band_string_survives(self, calculator):
        dumped = calculator.calculate(_valid_data()).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped

    def test_interpretation_states_the_value_and_the_band(self, calculator):
        measure = get_measure(calculator.calculate(ON_HIGH_FLOOR), KEY)
        assert measure.interpretation.startswith(f"{measure.label}: 20.01% — high.")

    def test_no_assumption_is_recorded(self, calculator):
        """Nothing is selected, defaulted, imputed or capped on this calculator's
        way through the model: every input is required and the guard never bites."""
        assert calculator.calculate(_valid_data()).assumptions == []


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "framingham_hard_chd"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() == FraminghamHardCHDInput

    def test_schema_lists_every_input_field(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert "bp_medication" in properties
        assert "total_cholesterol" in properties
