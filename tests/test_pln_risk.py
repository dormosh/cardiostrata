"""Tests for PLN R14del Risk Calculator, migrated to the standard result envelope.

Every expected number carries over verbatim from the pre-migration file (design
§17.1): `result.score < 5.0` becomes `get_measure(result, KEY).value < 5.0`, and
`result.risk_level` becomes `assert_no_band(result, KEY)`: Task 5 decided this
measure publishes no risk categories, so the ladder and the seven
`_get_risk_level`-style probes of it are gone - there is no floor at 5.0 or 15.01
to probe, because no ESC node prints either for this score, and `unit ==
"percent"` still replaces the old `result.score_type`.

Three things this calculator pins:

- **The unbanded declaration and its disclosure.** `TestNoPublishedCategories`
  asserts the measure is declared `NoBandsPublished` and that the base emits
  `no_published_risk_categories` naming `arrhythmic_event_risk_5y`, with the
  source-specific reason beside it.
- **The threshold limitation on the result itself.** `TestThresholdGapDisclosure`
  pins the standing `guideline_gap` naming both numbers the corpus weighs for a
  variant-specific score (10% at 5 years; >=7%, specificity 26%) and the guideline
  they belong to.
- **No action ladder** (design §7): `actions` is null, not the empty list a
  declared ladder emits when nothing is crossed.

The two migration-sweep patients survive as `TestRoundingAtDeclaredPrecision`,
pinning the reported value (15.0, 5.0) without any band beside it.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.pln_risk import (
    ARRHYTHMIC_EVENT_RISK_5Y,
    PlnRiskCalculator,
    PlnRiskInput,
    _MODEL_COEFFS,
)
from cardioriskmcp.core.declaration import NoBandsPublished
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    cites,
    get_measure,
)

KEY = "arrhythmic_event_risk_5y"


@pytest.fixture
def calculator() -> PlnRiskCalculator:
    return PlnRiskCalculator()


# The three patients the pre-migration `TestPlnRiskCalculate` pinned by band, kept
# as the samples the contract suite runs first; their names describe the clinical
# profile, not a category the envelope no longer publishes.
LOW_RISK_PATIENT = {
    "lvef": 60.0, "twi_count": 0, "low_amplitude_qrs": False, "pvc_burden": 50.0,
}
INTERMEDIATE_RISK_PATIENT = {
    "lvef": 45.0, "twi_count": 3, "low_amplitude_qrs": True, "pvc_burden": 200.0,
}
HIGH_RISK_PATIENT = {
    "lvef": 25.0, "twi_count": 8, "low_amplitude_qrs": True, "pvc_burden": 1000.0,
}

# The two patients whose raw value falls between grid points, kept from the
# migration sweep; the raw value is in each comment. With no ladder left they pin
# one thing: the number beside the null band triple is the raw value rounded to the
# measure's declared 2 dp precision (design §10.1).

# raw 15.0029436773643 -> reported 15.0.
RAW_JUST_OVER_15 = {
    "lvef": 17.5, "twi_count": 4, "low_amplitude_qrs": True, "pvc_burden": 10.0,
}

# raw 4.999823811423088 -> reported 5.0.
RAW_JUST_UNDER_5 = {
    "lvef": 36.0, "twi_count": 0, "low_amplitude_qrs": False, "pvc_burden": 50.0,
}


class TestPlnRiskCalculatorProperties:
    def test_name(self, calculator):
        assert calculator.name == "pln_risk"

    def test_description(self, calculator):
        assert "5-year risk" in calculator.description
        assert "PLN" in calculator.description
        assert "ventricular arrhythmia" in calculator.description

    def test_description_does_not_promise_bands_the_measure_omits(self, calculator):
        """Task 5 deleted the ladder, so the description may not describe one: no
        `<5 / 5-15 / >15` prose survives, and it says why there are no categories."""
        description = calculator.description
        assert "no published risk categories" in description
        assert "5-15" not in description
        assert "15.01" not in description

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
        result = calculator.calculate(LOW_RISK_PATIENT)
        assert get_measure(result, KEY).unit == "percent"
        assert_value(result, KEY, 2.12)
        assert_no_band(result, KEY)
        assert get_measure(result, KEY).value < 5.0
        assert_headline(result, KEY)

    def test_calculation_high_risk(self, calculator):
        """Test calculation with high-risk profile."""
        result = calculator.calculate(HIGH_RISK_PATIENT)
        assert get_measure(result, KEY).unit == "percent"
        assert_value(result, KEY, 52.17)
        assert_no_band(result, KEY)
        assert get_measure(result, KEY).value > 15.0

    def test_calculation_intermediate_risk(self, calculator):
        """Test calculation with intermediate-risk profile."""
        result = calculator.calculate(INTERMEDIATE_RISK_PATIENT)
        assert get_measure(result, KEY).unit == "percent"
        assert_value(result, KEY, 12.86)
        assert_no_band(result, KEY)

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

        assert abs(get_measure(result, KEY).value - round(expected_risk, 2)) < 0.01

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
        assert (
            get_measure(result_high_lvef, KEY).value
            < get_measure(result_low_lvef, KEY).value
        )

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
        assert (
            get_measure(result_high_twi, KEY).value
            > get_measure(result_low_twi, KEY).value
        )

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
        assert (
            get_measure(result_with_low_amp, KEY).value
            > get_measure(result_no_low_amp, KEY).value
        )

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
        assert (
            get_measure(result_high_pvc, KEY).value
            > get_measure(result_low_pvc, KEY).value
        )

    def test_validation_error_on_invalid_input(self, calculator):
        """Test that invalid input raises ValidationError."""
        with pytest.raises(ValidationError):
            calculator.calculate({
                "lvef": 100.0,
                "twi_count": 0,
                "pvc_burden": 100.0,
            })


class TestNoPublishedCategories:
    """Task 5's decision: this measure publishes no risk categories.

    The `low`/None · `intermediate`/5.0 · `high`/15.01 ladder and the seven resolver
    probes that tested it are deleted. The grounding audit for this module (§4, kept in
    git history at tag v0.3.0) records both floors as "NOT GROUNDED
    in ESC" and §6.2 names the decisive evidence: `lmna_risk_vta` carried the
    identical pair for an unrelated instrument, so the floors were copied, not
    published. The numbers the corpus does weigh beside a variant-specific score are
    LMNA's - 10% at 5 years and a >=7% cut-off reported as overestimating risk
    (`chk_068_05_0e064e24`) - and design §6.1 admits a ladder only with a source
    behind it.
    """

    def test_the_measure_is_declared_no_bands_published(self):
        assert isinstance(ARRHYTHMIC_EVENT_RISK_5Y.bands, NoBandsPublished)
        assert ARRHYTHMIC_EVENT_RISK_5Y.precision == 2

    def test_the_reason_names_the_thresholds_esc_weighs_instead(self):
        reason = ARRHYTHMIC_EVENT_RISK_5Y.bands.reason
        assert "10% 5-year risk" in reason
        assert ">=7% predicted 5-year risk" in reason
        assert "never publishes risk categories for PLN" in reason

    def test_the_standing_warning_names_this_measure_key(self, calculator):
        [warning] = assert_warning(
            calculator.calculate(HIGH_RISK_PATIENT), "no_published_risk_categories"
        )
        assert warning.message.startswith(f"No published risk categories exist for {KEY} — ")
        assert warning.message.endswith(
            "Do not assign a risk category; report the numeric value with its horizon."
        )

    def test_no_call_ever_reports_a_band(self, calculator):
        for patient in (LOW_RISK_PATIENT, INTERMEDIATE_RISK_PATIENT, HIGH_RISK_PATIENT):
            assert_no_band(calculator.calculate(patient), KEY)


class TestThresholdGapDisclosure:
    """The limitation sits on every result, not only in the module docstring.

    `chk_068_05_0e064e24` weighs "a higher threshold of 10% risk at 5 years" and
    then reports that "a recent study validating the LMNA-risk VTA calculator
    overestimated arrhythmic risk when using >=7% predicted 5-year risk as threshold
    (specificity 26%, C-statistic 0.85), despite a high sensitivity". Both numbers
    are LMNA's; for PLN the corpus is silent, which is a wider gap. A caller told
    only "no categories" could still borrow one of those two thresholds, so the
    module states the whole position in a standing `guideline_gap`.
    """

    def test_every_call_carries_the_guideline_gap(self, calculator):
        for patient in (LOW_RISK_PATIENT, INTERMEDIATE_RISK_PATIENT, HIGH_RISK_PATIENT):
            assert_warning(calculator.calculate(patient), "guideline_gap")

    def test_the_message_names_both_thresholds_and_the_overestimation(self, calculator):
        [warning] = assert_warning(
            calculator.calculate(LOW_RISK_PATIENT), "guideline_gap"
        )
        assert "10% risk at 5 years" in warning.message
        assert ">=7% predicted 5-year risk" in warning.message
        assert "overestimated arrhythmic risk" in warning.message
        assert "specificity 26%" in warning.message

    def test_the_message_says_which_guideline_the_10_percent_rule_is_from(self, calculator):
        """The >=10% rule is quoted in the payload, so the payload must also say whose
        rule it is: the 2022 VA/SCD guideline (`ehac262`), not the declared
        `ehad194`, and it is an LMNA statement with no PLN equivalent."""
        [warning] = assert_warning(
            calculator.calculate(LOW_RISK_PATIENT), "guideline_gap"
        )
        assert cites("chk_049_06_73aaf57c") in warning.message
        assert "manifest cardiac phenotype" in warning.message
        assert "neither is a PLN boundary" in warning.message


class TestRoundingAtDeclaredPrecision:
    """The two sweep patients, now pinning the number alone.

    They used to pin a band move (raw 15.0029 read `high` beside a printed 15.0,
    and round-then-band put it down a rung; raw 4.9998 moved up). With no ladder
    there is no rung to move, and what survives is the part that was never about
    bands: the base rounds to this measure's 2 dp precision, so these two raw
    values report 15.0 and 5.0.
    """

    def test_a_raw_value_just_over_15_reports_15_0(self, calculator):
        result = calculator.calculate(RAW_JUST_OVER_15)
        assert_value(result, KEY, 15.0)
        assert_no_band(result, KEY)

    def test_a_raw_value_just_under_5_reports_5_0(self, calculator):
        result = calculator.calculate(RAW_JUST_UNDER_5)
        assert_value(result, KEY, 5.0)
        assert_no_band(result, KEY)


class TestNoActionLadder:
    """No ICD action is attached to a threshold of this measure (design §7).

    Task 29 searched `ehad194`: `tbl_ehad194-ILT26` keys its ICD recommendations on
    genotype, LVEF and additional risk factors, and `tbl_ehad194-T21` names the PLN
    risk score as the gene-specific risk assessment without printing a cut-off.
    Design §7's rule — no action string without a source node behind it — therefore
    resolves to `actions: null`.

    Step 3b of the same pass checked this module's pre-migration claim that PLN's
    high rung carries a "stronger recommendation" than HCM's and LMNA's. The corpus
    does not support it: `chk_074_02_2ac60757` puts LMNA and PLN in one sentence,
    both are rows of the same `tbl_ehad194-T21` under the same `tbl_ehad194-ILT26`
    Class IIa, Level C row, and T21 gives LMNA a higher annual SCD rate (5-10%) than
    PLN (3-5%). The claim was deleted from the module rather than carried forward.
    """

    def test_the_measure_declares_no_action_ladder(self):
        assert ARRHYTHMIC_EVENT_RISK_5Y.actions is None

    def test_a_high_risk_patient_gets_null_actions_not_an_empty_list(self, calculator):
        measure = get_measure(calculator.calculate(HIGH_RISK_PATIENT), KEY)
        assert measure.actions is None

    def test_the_interpretation_claims_no_action_or_category(self, calculator):
        """The §8.2 template for an unbanded measure: the number, then the sentence
        telling the caller not to invent a category for it."""
        measure = get_measure(calculator.calculate(HIGH_RISK_PATIENT), KEY)
        assert measure.interpretation == (
            "5-year risk of sustained ventricular arrhythmia: 52.17%. "
            "No published risk categories \u2014 do not categorise."
        )
        assert "ICD" not in measure.interpretation

    def test_the_low_value_interpretation_is_the_same_shape(self, calculator):
        measure = get_measure(calculator.calculate(LOW_RISK_PATIENT), KEY)
        assert measure.interpretation == (
            "5-year risk of sustained ventricular arrhythmia: 2.12%. "
            "No published risk categories \u2014 do not categorise."
        )
        assert "ICD" not in measure.interpretation


class TestMeasureDeclaration:
    def test_measure_identity_matches_appendix_a(self):
        spec = ARRHYTHMIC_EVENT_RISK_5Y
        assert spec.key == KEY
        assert spec.unit == "percent"
        assert spec.direction == "higher_is_worse"
        assert spec.horizon == "5y"
        assert spec.precision == 2

    def test_one_measure_is_declared_and_it_is_the_headline(self, calculator):
        assert len(calculator.measures) == 1
        assert calculator.headline == KEY

    def test_the_measure_cannot_return_null(self, calculator):
        """No `null_reason` is declared, and the ends of the input box prove it.

        Every field is required and `pvc_burden > 0` is enforced by the input model,
        so `math.log` is defined on every accepted call and the Cox form is defined
        for every prognostic index (design §5.4).
        """
        assert ARRHYTHMIC_EVENT_RISK_5Y.null_reason is None
        for patient in (
            {"lvef": 90.0, "twi_count": 0, "low_amplitude_qrs": False, "pvc_burden": 1.0},
            {"lvef": 10.0, "twi_count": 12, "low_amplitude_qrs": True, "pvc_burden": 5000.0},
        ):
            assert get_measure(calculator.calculate(patient), KEY).value is not None


class TestEnvelopeShape:
    def test_result_is_a_risk_result_with_one_measure(self, calculator):
        result = calculator.calculate(HIGH_RISK_PATIENT)
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "pln_risk"
        assert len(result.scores) == 1
        assert result.headline == KEY

    def test_audit_is_null(self, calculator):
        """Design §18 decision 12: no per-item breakdown is published for this score."""
        assert calculator.calculate(HIGH_RISK_PATIENT).audit is None

    def test_no_sentinel_band_string_survives(self, calculator):
        dumped = calculator.calculate(HIGH_RISK_PATIENT).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped

    def test_only_the_two_standing_disclosures_are_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or clamped on any call.

        Every input field is required, `pvc_burden > 0` is enforced by the input
        model, and the model never leaves (0, 100) inside the accepted box, so
        design §9.3 has no row for this calculator. What every call carries instead
        is the pair of standing disclosures: the base's
        `no_published_risk_categories`, emitted from the `NoBandsPublished`
        declaration, and this module's `guideline_gap` about the thresholds ESC does
        discuss - in that order, and never a third warning.
        """
        for patient in (LOW_RISK_PATIENT, HIGH_RISK_PATIENT, RAW_JUST_OVER_15):
            result = calculator.calculate(patient)
            assert result.assumptions == []
            assert [warning.code for warning in result.warnings] == [
                "guideline_gap",
                "no_published_risk_categories",
            ]

    def test_guideline_is_anchored_to_the_cardiomyopathy_episode(self, calculator):
        """Task 29 read `ehad194`; Task 5 put its findings in the declaration.
        `tbl_ehad194-T21` names the PLN risk score and states what it estimates, and
        the Class IIa, Level C row belongs to `tbl_ehad194-ILT26`, not to T21.
        `chk_074_02_2ac60757` is the sentence that endorses using the score, with no
        class attached, and it treats PLN and LMNA together; `chk_068_05_0e064e24`
        carries the threshold discussion, which is about LMNA. `bands` is null: the
        ladder it used to cite came from the score's own publication, and a PubMed
        string in a node-id field names nothing, so the publication stays in
        `primary_publication` and the categories go unpublished with it."""
        guideline = calculator.calculate(HIGH_RISK_PATIENT).guideline
        assert guideline.episode == "ehad194"
        assert guideline.definition == cites("tbl_ehad194-T21")
        assert guideline.bands is None
        assert "Verstraelen" in guideline.primary_publication
        assert cites("tbl_ehad194-ILT26") in guideline.recommendation
        assert "Class IIa, Level C" in guideline.recommendation
        assert cites("tbl_ehad194-T21") in guideline.recommendation
        assert cites("chk_074_02_2ac60757") in guideline.recommendation
        assert "variant-specific" in guideline.recommendation
        assert "should be used to guide primary prevention ICD implantation" in (
            guideline.recommendation
        )
        assert "no class or level attached" in guideline.recommendation
        assert cites("chk_068_05_0e064e24") in guideline.recommendation
        assert "10% risk at 5 years" in guideline.recommendation
        assert "specificity 26%" in guideline.recommendation
        assert cites("chk_049_06_73aaf57c") in guideline.recommendation
