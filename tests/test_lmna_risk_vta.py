"""Tests for LMNA-Risk VTA, migrated to the standard result envelope.

Every expected number carries over verbatim from the pre-migration file (design
§17.1): `result.score` becomes `assert_value(result, KEY, ...)`. What used to be
`result.risk_level == "low"` is now `assert_no_band(result, KEY)`, because Task 5
decided this measure publishes no risk categories: the `low`/None ·
`intermediate`/5.0 · `high`/15.01 ladder no ESC source grounds is deleted, and the
band triple is null on every call.

Three things this calculator pins:

- **The unbanded declaration and its disclosure.** `TestNoPublishedCategories`
  asserts the measure is declared `NoBandsPublished` and that the base emits
  `no_published_risk_categories` naming `vta_risk_5y` on every call, with the
  source-specific reason beside it. The two boundary tests the old ladder carried
  are gone with it: there is no floor to probe on 15.0 or 15.01.
- **The threshold limitation on the result itself.** `TestThresholdGapDisclosure`
  pins the standing `guideline_gap` and requires it to name both numbers ESC
  weighs — 10% at 5 years, and the >=7% cut-off with its specificity 26% —
  and the guideline the 10% belongs to.
- **No action ladder** (design §7). `actions` is null, the claim that this
  guideline attaches no action to any threshold of this measure, which must not
  collapse into the empty list a declared ladder emits.

No arithmetic moved: every golden value here is the number the pre-migration tests
pinned. Nothing is defaulted, imputed, capped or clamped on any call, and the Cox
form is defined across the whole accepted input box.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.lmna_risk_vta import (
    LmnaRiskVtaCalculator,
    LmnaRiskVtaInput,
    VTA_RISK_5Y,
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

KEY = "vta_risk_5y"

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


def _valid_data(overrides=None):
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


def _minimal(**kw):
    return {"sex": "male", "non_missense_mutation": False, "av_block": "absent",
            "nsvt": False, "lvef": 55.0, **kw}


# `TestReferenceVerification::test_female_no_risk_factors_lvef_60`: 3.61%, the
# number the pre-migration `low` rung pinned, and the unbanded call that proves
# `actions: null` is not an empty list.
LOW_RISK_PATIENT = _valid_data({"sex": "female", "lvef": 60.0})

# `TestReferenceVerification::test_male_all_risk_factors_lvef_30` and the
# pre-migration `test_high_risk_patient`: 69.71%, the number the `high` rung
# pinned; it crosses no action because this measure declares none.
HIGH_RISK_PATIENT = _valid_data({
    "non_missense_mutation": True, "av_block": "high_degree", "nsvt": True,
    "lvef": 30.0,
})

# The two patients whose raw value falls between grid points, kept from the
# migration sweep; the raw value is in each comment. With no ladder left they pin
# one thing: the number beside the null band triple is the raw value rounded to the
# measure's declared 2 dp precision (design §10.1).

# raw 15.00387472514706 -> reported 15.0.
RAW_JUST_OVER_15 = _valid_data({
    "sex": "female", "non_missense_mutation": True, "av_block": "high_degree",
    "nsvt": False, "lvef": 66.5,
})

# raw 4.995206861894664 -> reported 5.0.
RAW_JUST_UNDER_5 = _valid_data({
    "non_missense_mutation": True, "av_block": "absent", "nsvt": False,
    "lvef": 98.25,
})


@pytest.fixture
def calculator():
    return LmnaRiskVtaCalculator()


class TestInputModel:
    """Tests for the LmnaRiskVtaInput Pydantic model directly."""

    def test_valid_input(self):
        result = LmnaRiskVtaInput.model_validate(_valid_data())
        assert result.sex == "male"
        assert result.av_block == "absent"

    def test_sex_normalization_male(self):
        for val in ("male", "Male", "MALE", "m", "M"):
            result = LmnaRiskVtaInput.model_validate(_minimal(sex=val))
            assert result.sex == "male"

    def test_sex_normalization_female(self):
        for val in ("female", "Female", "FEMALE", "f", "F"):
            result = LmnaRiskVtaInput.model_validate(_minimal(sex=val))
            assert result.sex == "female"

    def test_sex_invalid(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(_minimal(sex="other"))

    def test_av_block_normalization_absent(self):
        for val in ("absent", "Absent", "none", "no"):
            result = LmnaRiskVtaInput.model_validate(_minimal(av_block=val))
            assert result.av_block == "absent"

    def test_av_block_normalization_1st_degree(self):
        for val in ("1st_degree", "1st degree", "1st-degree", "first_degree", "1"):
            result = LmnaRiskVtaInput.model_validate(_minimal(av_block=val))
            assert result.av_block == "1st_degree"

    def test_av_block_normalization_high_degree(self):
        for val in ("high_degree", "high degree", "high-degree", "2nd_degree", "2"):
            result = LmnaRiskVtaInput.model_validate(_minimal(av_block=val))
            assert result.av_block == "high_degree"

    def test_av_block_invalid(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(_minimal(av_block="severe"))

    def test_lvef_boundary_min(self):
        result = LmnaRiskVtaInput.model_validate(_valid_data({"lvef": 0}))
        assert result.lvef == 0

    def test_lvef_boundary_max(self):
        result = LmnaRiskVtaInput.model_validate(_valid_data({"lvef": 100}))
        assert result.lvef == 100

    def test_lvef_negative_rejected(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(_valid_data({"lvef": -1}))

    def test_lvef_over_100_rejected(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(_valid_data({"lvef": 101}))

    def test_default_boolean_fields(self):
        result = LmnaRiskVtaInput.model_validate(_valid_data())
        assert result.non_missense_mutation is False
        assert result.nsvt is False


class TestCalculate:
    """Tests for LMNA Risk VTA score calculation."""

    def test_low_risk_patient(self, calculator):
        result = calculator.calculate(LOW_RISK_PATIENT)
        value = get_measure(result, KEY).value
        assert 0 <= value <= 100
        assert_value(result, KEY, 3.61)
        assert_no_band(result, KEY)
        assert_headline(result, KEY)

    def test_high_risk_patient(self, calculator):
        result = calculator.calculate(HIGH_RISK_PATIENT)
        assert get_measure(result, KEY).value > 0
        assert_value(result, KEY, 69.71)
        assert_no_band(result, KEY)

    def test_male_sex_increases_risk(self, calculator):
        base = _valid_data({"av_block": "absent", "lvef": 55.0})
        assert (
            get_measure(calculator.calculate({**base, "sex": "male"}), KEY).value
            > get_measure(calculator.calculate({**base, "sex": "female"}), KEY).value
        )

    def test_non_missense_mutation_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(_valid_data({"non_missense_mutation": True})), KEY).value
            > get_measure(calculator.calculate(_valid_data({"non_missense_mutation": False})), KEY).value
        )

    def test_av_block_risk_ordering(self, calculator):
        base = _valid_data({"lvef": 55.0})
        absent = get_measure(calculator.calculate({**base, "av_block": "absent"}), KEY).value
        first = get_measure(calculator.calculate({**base, "av_block": "1st_degree"}), KEY).value
        high = get_measure(calculator.calculate({**base, "av_block": "high_degree"}), KEY).value
        assert absent < first < high

    def test_higher_lvef_decreases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(_valid_data({"lvef": 65.0})), KEY).value
            < get_measure(calculator.calculate(_valid_data({"lvef": 35.0})), KEY).value
        )

    def test_lvef_zero_extreme_risk(self, calculator):
        result = calculator.calculate({
            "sex": "male", "non_missense_mutation": True,
            "av_block": "high_degree", "nsvt": True, "lvef": 0,
        })
        assert_value(result, KEY, 88.27)
        assert_no_band(result, KEY)

    def test_the_base_case_value(self, calculator):
        """The `_valid_data()` base: 6.56%, the number the middle rung pinned."""
        result = calculator.calculate(_valid_data())
        assert_value(result, KEY, 6.56)
        assert_no_band(result, KEY)


class TestNoPublishedCategories:
    """Task 5's decision: this measure publishes no risk categories.

    The `low`/None · `intermediate`/5.0 · `high`/15.01 ladder is deleted because
    nothing sources it. The grounding audit for this module (§4, kept in git history at
    tag v0.3.0) records "NOT GROUNDED in ESC" for both floors and notes
    that `pln_risk` carried the identical pair for an unrelated instrument; the
    numbers ESC does weigh beside this score are 10% at 5 years and a >=7% cut-off
    it reports as overestimating risk (`chk_068_05_0e064e24`). A ladder needs a
    source node behind it (design §6.1), so the band state is `NoBandsPublished`
    and the disclosure of that fact is the base's, emitted from the declaration.
    """

    def test_the_measure_is_declared_no_bands_published(self):
        assert isinstance(VTA_RISK_5Y.bands, NoBandsPublished)
        assert VTA_RISK_5Y.precision == 2

    def test_the_reason_names_the_thresholds_esc_weighs_instead(self):
        reason = VTA_RISK_5Y.bands.reason
        assert "10% 5-year risk" in reason
        assert ">=7% predicted 5-year risk" in reason
        assert "never publishes risk categories" in reason

    def test_the_standing_warning_names_this_measure_key(self, calculator):
        [warning] = assert_warning(
            calculator.calculate(HIGH_RISK_PATIENT), "no_published_risk_categories"
        )
        assert warning.message.startswith(f"No published risk categories exist for {KEY} — ")
        assert warning.message.endswith(
            "Do not assign a risk category; report the numeric value with its horizon."
        )

    def test_no_call_ever_reports_a_band(self, calculator):
        for patient in (LOW_RISK_PATIENT, _valid_data(), HIGH_RISK_PATIENT):
            assert_no_band(calculator.calculate(patient), KEY)


class TestThresholdGapDisclosure:
    """The limitation sits on every result, not only in the module docstring.

    `chk_068_05_0e064e24` puts two numbers beside this score and undercuts the
    lower of them: the 2022 VA/SCD guideline's 10%-at-5-years threshold, and "a
    recent study validating the LMNA-risk VTA calculator overestimated arrhythmic
    risk when using >=7% predicted 5-year risk as threshold (specificity 26%,
    C-statistic 0.85), despite a high sensitivity". Telling the caller only that no
    categories exist would leave them to reach for one of those two numbers and
    read a category off it, so the module carries a standing `guideline_gap`.
    """

    def test_every_call_carries_the_guideline_gap(self, calculator):
        for patient in (LOW_RISK_PATIENT, _valid_data(), HIGH_RISK_PATIENT):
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
        `ehad194`, and no node grades an action on this calculator's value."""
        [warning] = assert_warning(
            calculator.calculate(LOW_RISK_PATIENT), "guideline_gap"
        )
        assert cites("chk_049_06_73aaf57c") in warning.message
        assert "manifest cardiac phenotype" in warning.message
        assert "No node attaches a class-graded action to a threshold" in warning.message


class TestRoundingAtDeclaredPrecision:
    """The two sweep patients, now pinning the number alone.

    They used to pin a band move (raw 15.0039 read `high` beside a printed 15.0,
    and round-then-band put it down a rung). With no ladder there is no rung to
    move, and what survives is the part that was never about bands: the base rounds
    to this measure's 2 dp precision, so these two raw values report 15.0 and 5.0.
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
    genotype, LVEF and additional risk factors ("An ICD should be considered in
    patients with NDLVC with a genotype associated with high SCD risk and LVEF >35%
    in the presence of additional risk factors (see Table 21)"), and
    `tbl_ehad194-T21` names this score as the gene-specific risk assessment without
    printing a cut-off. Design §7's rule — no action string without a source node
    behind it — therefore resolves to `actions: null`, the claim that this guideline
    attaches no action to any threshold of this measure. That is a different claim
    from the empty list a declared ladder emits, and the interpretation must not
    assert an action either.
    """

    def test_the_measure_declares_no_action_ladder(self):
        assert VTA_RISK_5Y.actions is None

    def test_a_high_risk_patient_gets_null_actions_not_an_empty_list(self, calculator):
        measure = get_measure(calculator.calculate(HIGH_RISK_PATIENT), KEY)
        assert measure.actions is None

    def test_the_interpretation_claims_no_action_or_category(self, calculator):
        """The §8.2 template for an unbanded measure: the number, then the sentence
        telling the caller not to invent a category for it."""
        measure = get_measure(calculator.calculate(HIGH_RISK_PATIENT), KEY)
        assert measure.interpretation == (
            "5-year risk of life-threatening ventricular tachyarrhythmias: "
            "69.71%. No published risk categories \u2014 do not categorise."
        )
        assert "ICD" not in measure.interpretation

    def test_the_low_value_interpretation_is_the_same_shape(self, calculator):
        measure = get_measure(calculator.calculate(LOW_RISK_PATIENT), KEY)
        assert measure.interpretation == (
            "5-year risk of life-threatening ventricular tachyarrhythmias: "
            "3.61%. No published risk categories \u2014 do not categorise."
        )
        assert "ICD" not in measure.interpretation


class TestMeasureDeclaration:
    def test_measure_identity_matches_appendix_a(self):
        spec = VTA_RISK_5Y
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

        Every field is required, and `1 - 0.8884505 ** exp(index)` is defined for
        every prognostic index the model accepts, so this measure's published domain
        has no gap (design §5.4).
        """
        assert VTA_RISK_5Y.null_reason is None
        for patient in (LOW_RISK_PATIENT, _valid_data({"lvef": 0})):
            assert get_measure(calculator.calculate(patient), KEY).value is not None


class TestEnvelopeShape:
    def test_result_is_a_risk_result_with_one_measure(self, calculator):
        result = calculator.calculate(HIGH_RISK_PATIENT)
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "lmna_risk_vta"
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

        Every input field is required and the Cox form never leaves (0, 100) inside
        the accepted box, so design §9.3 has no row for this calculator. What every
        call carries instead is the pair of standing disclosures: the base's
        `no_published_risk_categories`, emitted from the `NoBandsPublished`
        declaration, and this module's `guideline_gap` about the competing ESC
        thresholds - in that order, and never a third warning.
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
        `tbl_ehad194-T21` names the LMNA risk score and states what it estimates, and
        the Class IIa, Level C row belongs to `tbl_ehad194-ILT26`, not to T21.
        `chk_074_02_2ac60757` is the endorsement of using the score, with no class,
        and `chk_068_05_0e064e24` the threshold discussion. `bands` is null: the
        ladder it used to cite came from the score's own publication, and a PubMed
        string in a node-id field names nothing, so the publication stays in
        `primary_publication` and the categories go unpublished with it."""
        guideline = calculator.calculate(HIGH_RISK_PATIENT).guideline
        assert guideline.episode == "ehad194"
        assert guideline.definition == cites("tbl_ehad194-T21")
        assert guideline.bands is None
        assert "Wahbi" in guideline.primary_publication
        assert cites("tbl_ehad194-ILT26") in guideline.recommendation
        assert "Class IIa, Level C" in guideline.recommendation
        assert cites("tbl_ehad194-T21") in guideline.recommendation
        assert cites("chk_074_02_2ac60757") in guideline.recommendation
        assert "should be used to guide primary prevention ICD implantation" in (
            guideline.recommendation
        )
        assert "no class or level attached" in guideline.recommendation
        assert cites("chk_068_05_0e064e24") in guideline.recommendation
        assert "10% risk at 5 years" in guideline.recommendation
        assert "specificity 26%" in guideline.recommendation
        assert cites("chk_049_06_73aaf57c") in guideline.recommendation


class TestReferenceVerification:
    """Manual verification against reference implementation."""

    def _expected_risk(self, pi):
        return (1.0 - _COEFFS["baseline_survival_5yr"] ** math.exp(pi)) * 100.0

    def test_female_no_risk_factors_lvef_60(self):
        pi = 0.0 - _COEFFS["lvef"] * 60.0
        expected = self._expected_risk(pi)
        result = LmnaRiskVtaCalculator().calculate(LOW_RISK_PATIENT)
        assert abs(get_measure(result, KEY).value - expected) < 0.01

    def test_male_all_risk_factors_lvef_30(self):
        pi = (_COEFFS["sex_male"] + _COEFFS["non_missense_mutation"]
              + _COEFFS["avblock_high_degree"] + _COEFFS["nsvt"]
              - _COEFFS["lvef"] * 30.0)
        expected = self._expected_risk(pi)
        result = LmnaRiskVtaCalculator().calculate(HIGH_RISK_PATIENT)
        assert abs(get_measure(result, KEY).value - expected) < 0.01

    def test_male_1st_degree_av_block_nsvt_lvef_45(self):
        pi = (_COEFFS["sex_male"] + _COEFFS["avblock_1st_degree"]
              + _COEFFS["nsvt"] - _COEFFS["lvef"] * 45.0)
        expected = self._expected_risk(pi)
        result = LmnaRiskVtaCalculator().calculate({
            "sex": "male", "non_missense_mutation": False,
            "av_block": "1st_degree", "nsvt": True, "lvef": 45.0,
        })
        assert abs(get_measure(result, KEY).value - expected) < 0.01


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "lmna_risk_vta"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is LmnaRiskVtaInput

    def test_description_does_not_promise_actions_the_envelope_omits(self, calculator):
        """Task 29 found no ICD action attached to a threshold of this score, so the
        description states that no actions are reported instead of describing an ICD
        ladder the measure does not carry."""
        assert "attaches no ICD action to a threshold" in calculator.description

    def test_description_does_not_promise_bands_the_measure_omits(self, calculator):
        """Task 5 deleted the ladder, so the description may not describe one: no
        `<5 / 5-15 / >15` prose survives, and it says why there are no categories."""
        description = calculator.description
        assert "no published risk categories" in description
        assert "5-15" not in description
        assert "15.01" not in description

    def test_schema_lists_the_input_fields(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert "av_block" in properties
        assert "lvef" in properties
