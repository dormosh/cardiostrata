"""Tests for EuroSCORE II, migrated to the standard result envelope.

Every expected number carries over verbatim from the pre-migration file (design
§17.1): `result.score == 0.8` becomes `assert_value(result, KEY, 0.8)`, and
`result.risk_level == "low"` becomes `assert_band(result, KEY, "low", [4.0, 8.01])`,
which pins the ladder that produced the band as well as the band.

The grid-boundary tests come first because this calculator is the corpus's
reference case for design §6.3: the guideline says high is **>8%**, the measure is
reported at 2 dp, so the `high` rung is declared `at_least=8.01` and a value of
exactly 8.0 stays `moderate`. It is also the one calculator whose band assignment
moves DOWNWARD under round-then-band (design §6.3.1): the deleted
`_get_risk_level` compared the unrounded value to `> 8`, so a raw 8.0037 printed
`8.0` and claimed `high` — a payload contradicting its own threshold list.
`TestGridBoundary` pins both directions on real patients found in the input space,
and the migration commit body records the sweep count.

Three disclosures are pinned here. Design §9.4's saturation rule is value-triggered,
not clamp-triggered, and this module has no clamp: `exp(L) / (1 + exp(L))` is
confined to (0, 1), so the only reachable branch is `saturation_risk`, and the
salvage patient at 99.49% is where it fires. The band-ladder provenance warning
(plan Task 6) is standing rather than value-triggered: ESC prints one EuroSCORE II
cut-off and it is a <4% ceiling, so `TestBandLadderGapDisclosure` pins that every
result says the middle and high rungs are this module's triage. And no `assumptions`
record is produced, because the five defaulted categorical inputs are the model's
published reference categories rather than selectors the calculator picked between
(§9.1).

`sex` is the input field name. It used to be `gender` — the only calculator in the
corpus that spelled it that way — and Task 28 renamed it to match the rest of the
corpus and the shared `normalize_sex` validator. This is a breaking input change and
design §12 sanctions it: there is no `gender` alias, so an old caller gets a
validation error naming `sex`. `age` also carries `units: "years"` in the input
schema, the machine-readable declaration design §12 adds so a caller can convert a
value before sending it; the corpus-wide invariant is pinned in
`tests/test_contract_envelope.py`.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.euroscore_ii import (
    IN_HOSPITAL_MORTALITY_PCT,
    _SATURATION_WARNING_PCT,
    EuroscoreIICalculator,
    EuroscoreIIInput,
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

KEY = "in_hospital_mortality_pct"
THRESHOLDS = [4.0, 8.01]

# Design §9.4's shared saturation threshold, restated here so a change to the
# module's constant fails a test instead of quietly moving the goalposts.
SATURATION_PCT = 95.0


# ── Patients sitting on the two ladder edges ────────────────────────────────
# Found by scanning the input space for the four grid points around the floors;
# the raw (unrounded) value is recorded in each comment because the difference
# between the old band and the new one is decided by it.

# raw 8.003717848849288 -> reported 8.0. Pre-migration this patient printed 8.0
# with `risk_level: "high"`, because the old comparison was against the unrounded
# value. Under round-then-band it is `moderate`: the correction design §6.3.1.
ON_RAW_HIGH_EDGE = {
    "age": 40, "sex": "male", "nyha_class": 1, "renal_dysfunction": "cc_gt_85",
    "lv_function": "good", "pulmonary_hypertension": "none",
    "urgency_of_procedure": "urgent", "weight_of_procedure": "three_or_more",
    "ccs_class_4": True, "iddm": False, "extracardiac_arteriopathy": True,
    "poor_mobility": False, "previous_cardiac_surgery": False,
    "chronic_lung_disease": False, "active_endocarditis": False,
    "critical_preoperative_state": False, "recent_mi": True,
    "surgery_on_thoracic_aorta": True,
}

# raw 8.013839144865743 -> reported 8.01, the first reachable grid point that is
# high under the guideline's ">8%".
ON_HIGH_FLOOR = {
    "age": 40, "sex": "male", "nyha_class": 1, "renal_dysfunction": "cc_gt_85",
    "lv_function": "good", "pulmonary_hypertension": "none",
    "urgency_of_procedure": "elective", "weight_of_procedure": "two_major",
    "ccs_class_4": True, "iddm": False, "extracardiac_arteriopathy": False,
    "poor_mobility": False, "previous_cardiac_surgery": False,
    "chronic_lung_disease": True, "active_endocarditis": False,
    "critical_preoperative_state": True, "recent_mi": True,
    "surgery_on_thoracic_aorta": True,
}

# raw 3.997556671966497 -> reported 4.0, so the `moderate` floor is reached even
# though the unrounded value was below it. The opposite move to the one above.
ON_RAW_MODERATE_EDGE = {
    "age": 40, "sex": "male", "nyha_class": 1, "renal_dysfunction": "cc_gt_85",
    "lv_function": "good", "pulmonary_hypertension": "none",
    "urgency_of_procedure": "urgent", "weight_of_procedure": "two_major",
    "ccs_class_4": False, "iddm": True, "extracardiac_arteriopathy": False,
    "poor_mobility": True, "previous_cardiac_surgery": False,
    "chronic_lung_disease": False, "active_endocarditis": False,
    "critical_preoperative_state": False, "recent_mi": False,
    "surgery_on_thoracic_aorta": True,
}

# raw 3.99401017871981 -> reported 3.99, the grid point below the `moderate` floor.
BELOW_MODERATE_FLOOR = {
    "age": 40, "sex": "male", "nyha_class": 1, "renal_dysfunction": "cc_gt_85",
    "lv_function": "good", "pulmonary_hypertension": "none",
    "urgency_of_procedure": "elective", "weight_of_procedure": "two_major",
    "ccs_class_4": True, "iddm": False, "extracardiac_arteriopathy": True,
    "poor_mobility": False, "previous_cardiac_surgery": False,
    "chronic_lung_disease": False, "active_endocarditis": False,
    "critical_preoperative_state": False, "recent_mi": True,
    "surgery_on_thoracic_aorta": True,
}

# The pre-migration `TestHighRiskPatient`: every risk factor on, at the top of the
# input space. Raw log odds 5.2683 -> 99.4868%, reported 99.49. This is the corner
# where design §9.4's saturation disclosure fires, and the reachable maximum on the
# swept grid (99.75) is barely above it.
SALVAGE_PATIENT = {
    "age": 80,
    "sex": "male",
    "renal_dysfunction": "dialysis",
    "extracardiac_arteriopathy": True,
    "poor_mobility": True,
    "previous_cardiac_surgery": True,
    "chronic_lung_disease": True,
    "active_endocarditis": True,
    "critical_preoperative_state": True,
    "iddm": True,
    "nyha_class": 4,
    "ccs_class_4": True,
    "lv_function": "very_poor",
    "recent_mi": True,
    "pulmonary_hypertension": "severe",
    "urgency_of_procedure": "salvage",
    "weight_of_procedure": "three_or_more",
    "surgery_on_thoracic_aorta": True,
}

# Every required field set and the five defaulted categorical inputs (renal
# function, LV function, pulmonary hypertension, urgency, weight of procedure)
# left at their published reference categories. This is the input that shows
# whether a default produces an `assumptions` record.
MINIMAL_INPUT = {
    "age": 40,
    "sex": "male",
    "nyha_class": 1,
    "ccs_class_4": False,
    "iddm": False,
    "extracardiac_arteriopathy": False,
    "poor_mobility": False,
    "previous_cardiac_surgery": False,
    "chronic_lung_disease": False,
    "active_endocarditis": False,
    "critical_preoperative_state": False,
    "recent_mi": False,
    "surgery_on_thoracic_aorta": False,
}


@pytest.fixture
def calculator():
    return EuroscoreIICalculator()


class TestGridBoundary:
    """The precision-grid convention of design §6.3, on this calculator's own ladder.

    `8.0 -> moderate` and `8.01 -> high` are the pair the plan names; the other two
    pins are the same rule at the `moderate` floor.
    """

    def test_a_value_of_exactly_8_0_is_moderate(self, calculator):
        result = calculator.calculate(ON_RAW_HIGH_EDGE)
        assert_value(result, KEY, 8.0)
        assert_band(result, KEY, "moderate", THRESHOLDS)

    def test_a_value_of_8_01_is_high(self, calculator):
        result = calculator.calculate(ON_HIGH_FLOOR)
        assert_value(result, KEY, 8.01)
        assert_band(result, KEY, "high", THRESHOLDS)

    def test_a_value_of_exactly_4_0_is_moderate(self, calculator):
        result = calculator.calculate(ON_RAW_MODERATE_EDGE)
        assert_value(result, KEY, 4.0)
        assert_band(result, KEY, "moderate", THRESHOLDS)

    def test_a_value_of_3_99_is_low(self, calculator):
        result = calculator.calculate(BELOW_MODERATE_FLOOR)
        assert_value(result, KEY, 3.99)
        assert_band(result, KEY, "low", THRESHOLDS)

    def test_the_declared_ladder_bands_the_grid_points_around_both_floors(self):
        """The same rule read off the declaration, without a patient in the way."""
        ladder = IN_HOSPITAL_MORTALITY_PCT.bands
        expected = {
            3.99: "low", 4.0: "moderate", 4.01: "moderate",
            8.0: "moderate", 8.01: "high", 8.02: "high",
        }
        for value, band in expected.items():
            assert resolve_band(value, ladder)[0] == band

    def test_the_high_floor_is_the_grid_point_above_the_guideline_bound(self):
        """`>8%` on a 2 dp grid is `at_least=8.01`, never `8.0` (design §6.3)."""
        floors = {band.slug: band.at_least for band in IN_HOSPITAL_MORTALITY_PCT.bands.bands}
        assert floors == {"low": None, "moderate": 4.0, "high": 8.01}
        assert IN_HOSPITAL_MORTALITY_PCT.precision == 2


class TestLowRiskPatient:
    """The pre-migration `test_euroscore_ii_calculation`, number and band verbatim."""

    def test_low_risk_patient(self, calculator):
        input_data = {
            "age": 65,
            "sex": "female",
            "renal_dysfunction": "cc_gt_85",
            "extracardiac_arteriopathy": False,
            "poor_mobility": False,
            "previous_cardiac_surgery": False,
            "chronic_lung_disease": False,
            "active_endocarditis": False,
            "critical_preoperative_state": False,
            "iddm": False,
            "nyha_class": 2,
            "ccs_class_4": False,
            "lv_function": "good",
            "recent_mi": False,
            "pulmonary_hypertension": "none",
            "urgency_of_procedure": "elective",
            "weight_of_procedure": "isolated_non_cabg",
            "surgery_on_thoracic_aorta": False,
        }
        result = calculator.calculate(input_data)
        # Expected risk_percent is ~0.80 (no renal factor with cc_gt_85 default)
        assert_value(result, KEY, 0.8)
        assert_band(result, KEY, "low", THRESHOLDS)
        assert_headline(result, KEY)


class TestHighRiskPatient:
    def test_high_risk_patient_with_many_risk_factors(self, calculator):
        result = calculator.calculate(SALVAGE_PATIENT)
        assert get_measure(result, KEY).value > 10.0
        assert_band(result, KEY, "high", THRESHOLDS)


class TestModerateRiskPatient:
    def test_moderate_risk_patient(self, calculator):
        input_data = {
            "age": 72,
            "sex": "male",
            "renal_dysfunction": "cc_gt_85",
            "extracardiac_arteriopathy": True,
            "poor_mobility": False,
            "previous_cardiac_surgery": False,
            "chronic_lung_disease": True,
            "active_endocarditis": False,
            "critical_preoperative_state": False,
            "iddm": True,
            "nyha_class": 2,
            "ccs_class_4": False,
            "lv_function": "moderate",
            "recent_mi": False,
            "pulmonary_hypertension": "none",
            "urgency_of_procedure": "elective",
            "weight_of_procedure": "two_major",
            "surgery_on_thoracic_aorta": False,
        }
        result = calculator.calculate(input_data)
        assert 5.0 <= get_measure(result, KEY).value < 10.0
        assert_band(result, KEY, "moderate", THRESHOLDS)


class TestAgeAndRenalTerms:
    def test_patient_under_60_is_low(self, calculator):
        """The pre-migration `test_euroscore_ii_age_under_60`."""
        result = calculator.calculate(MINIMAL_INPUT)
        # Very low risk since only age=40, male, nyha=1 (all reference values)
        assert_band(result, KEY, "low", THRESHOLDS)

    def test_cc_51_85_scores_more_than_cc_gt_85(self, calculator):
        """The pre-migration `test_euroscore_ii_cc_gt_85_no_factor`.

        cc_gt_85 is the reference category and adds no renal factor, so the mild
        patient must come out higher. The comparison is on the reported value.
        """
        base = {
            "age": 50,
            "sex": "male",
            "nyha_class": 1,
            "ccs_class_4": False,
            "iddm": False,
            "extracardiac_arteriopathy": False,
            "poor_mobility": False,
            "previous_cardiac_surgery": False,
            "chronic_lung_disease": False,
            "active_endocarditis": False,
            "critical_preoperative_state": False,
            "recent_mi": False,
            "surgery_on_thoracic_aorta": False,
        }
        result_normal = calculator.calculate({**base, "renal_dysfunction": "cc_gt_85"})
        result_mild = calculator.calculate({**base, "renal_dysfunction": "cc_51_85"})
        assert get_measure(result_mild, KEY).value > get_measure(result_normal, KEY).value


class TestStringNormalization:
    def test_hyphenated_and_mixed_case_values_are_accepted(self, calculator):
        input_data = {
            "age": 65,
            "sex": "Male",
            "nyha_class": 2,
            "ccs_class_4": False,
            "iddm": False,
            "extracardiac_arteriopathy": False,
            "poor_mobility": False,
            "previous_cardiac_surgery": False,
            "chronic_lung_disease": False,
            "active_endocarditis": False,
            "critical_preoperative_state": False,
            "recent_mi": False,
            "surgery_on_thoracic_aorta": False,
            "renal_dysfunction": "CC-GT-85",
            "lv_function": "Good",
            "pulmonary_hypertension": "None",
            "urgency_of_procedure": "Elective",
            "weight_of_procedure": "Isolated-Non-CABG",
        }
        result = calculator.calculate(input_data)
        assert get_measure(result, KEY).value > 0
        assert_band(result, KEY, "low", THRESHOLDS)


class TestValidationErrors:
    def test_invalid_inputs_raise_validation_error(self, calculator):
        """The pre-migration `test_euroscore_ii_validation_errors`, unchanged."""
        with pytest.raises(ValidationError):
            calculator.calculate({"age": -1, "sex": "male"})
        with pytest.raises(ValidationError):
            calculator.calculate({"age": 50, "sex": "unknown"})
        with pytest.raises(ValidationError):
            calculator.calculate({"age": 50, "sex": "male", "nyha_class": 5})


class TestMeasureDeclaration:
    def test_measure_identity_matches_appendix_a(self):
        spec = IN_HOSPITAL_MORTALITY_PCT
        assert spec.key == KEY
        assert spec.unit == "percent"
        assert spec.direction == "higher_is_worse"
        assert spec.horizon == "in_hospital"
        assert spec.precision == 2

    def test_one_measure_is_declared_and_it_is_the_headline(self, calculator):
        assert len(calculator.measures) == 1
        assert calculator.headline == KEY

    def test_no_action_is_declared_on_the_high_rung(self):
        """The `>8% -> TAVI` action is withdrawn text, so it is not declared.

        `tbl_ehaf194-T4` is the 2025 guideline's *"Revised recommendations"* change
        table. The sentence this action used to quote — "TAVI is recommended in
        older patients (>=75 years), or in those who are high risk (STS-PROM/
        EuroSCORE II >8%) or unsuitable for surgery" (Class I, Level A) — sits in
        that table's **2021** column. The 2025 column replaces it with "TAVI is
        recommended in patients >=70 years of age with tricuspid AV stenosis, if the
        anatomy is suitable" (Class I, Level A): age, valve morphology and anatomy,
        and no surgical-risk percentage anywhere. A payload that fires "TAVI is
        recommended" at 8.01% is asserting a recommendation the current guideline
        removed, so the rung keeps its band and loses its action.

        The mirror row, "SAVR is recommended in patients <70 years of age, if the
        surgical risk is low" (Class I, Level B, with footnote ᴅ defining low risk
        as STS-PROM *and* EuroSCORE II <4%), is a ceiling and still has no
        `at_least` form (design §7).

        The declaration states no `actions` at all rather than an empty list:
        `cardioriskmcp/core/base.py` keeps `null` meaning "this measure declares
        none", and an empty list would claim a ladder with nothing crossed.
        """
        assert IN_HOSPITAL_MORTALITY_PCT.actions is None

    def test_the_measure_cannot_return_null(self, calculator):
        """The declaration states no `null_reason`, and the call proves it.

        Every input is either required or defaulted and the logistic function is
        defined for every linear predictor, so the measure's domain has no gap. The
        half of that claim that can fail for a behavioural reason is the call: a
        null `value` would null the band triple and the interpretation, so both
        ends of the scale are asserted.
        """
        assert IN_HOSPITAL_MORTALITY_PCT.null_reason is None
        for patient in (BELOW_MODERATE_FLOOR, SALVAGE_PATIENT):
            assert get_measure(calculator.calculate(patient), KEY).value is not None


class TestSaturationDisclosure:
    """Design §9.4 on a calculator that has no clamp: only the value branch exists.

    The rule triggers on the number the caller is shown, not on the presence of a
    `min`/`max`, so `euroscore_ii` is not exempt for never clamping — the logistic
    form simply cannot leave (0, 100). `result_clamped` is unreachable here and
    pinned as absent rather than probed through a helper, because there is no guard
    whose biting branch could be exercised.
    """

    def test_the_module_threshold_and_the_test_constant_agree(self):
        assert _SATURATION_WARNING_PCT == SATURATION_PCT

    def test_the_saturated_corner_reports_99_49_and_is_named(self, calculator):
        result = calculator.calculate(SALVAGE_PATIENT)
        assert_value(result, KEY, 99.49)
        warnings = assert_warning(result, "saturation_risk")
        assert len(warnings) == 1
        assert KEY in warnings[0].message

    def test_the_disclosure_does_not_claim_a_limit_was_applied(self, calculator):
        """The wording is pinned because the two readings differ clinically: "the
        software capped my number" and "the software cannot measure this high" are
        not the same disclosure, and only the second is true of this model."""
        result = calculator.calculate(SALVAGE_PATIENT)
        codes = [warning.code for warning in result.warnings]
        assert codes.count("saturation_risk") == 1
        assert "result_clamped" not in codes
        assert "No limit was applied" in assert_warning(result, "saturation_risk")[0].message

    def test_an_unsaturated_value_emits_no_saturation_warning(self, calculator):
        for patient in (ON_RAW_HIGH_EDGE, ON_HIGH_FLOOR, BELOW_MODERATE_FLOOR):
            codes = [warning.code for warning in calculator.calculate(patient).warnings]
            assert "saturation_risk" not in codes
            assert "result_clamped" not in codes

    def test_the_trigger_reads_the_reported_value_not_the_raw_float(self):
        """A raw 94.9964 prints as 95.0, and the disclosure has to agree with the
        number beside it."""
        assert _saturation_disclosures(95.0)
        assert not _saturation_disclosures(94.99)


class TestBandLadderGapDisclosure:
    """The rungs ESC does not print are disclosed, not quietly kept (plan Task 6).

    `ehaf194` prints one EuroSCORE II number and it is a <4% ceiling. `ehy394`
    Sec 5.3.1 states there are no established cut-offs for this score at all, and
    the <4% / 4-8% / >8% tiers belong to STS-PROM. The ladder is kept because a
    caller still needs a triage of surgical risk, so the gap travels with every
    result as a standing `guideline_gap` warning.
    """

    @pytest.mark.parametrize("patient", [
        BELOW_MODERATE_FLOOR, ON_RAW_HIGH_EDGE, ON_HIGH_FLOOR, SALVAGE_PATIENT,
    ])
    def test_the_gap_is_standing_not_rung_dependent(self, calculator, patient):
        warnings = assert_warning(calculator.calculate(patient), "guideline_gap")
        assert len(warnings) == 1

    def test_the_message_says_which_score_prints_the_tiers(self, calculator):
        message = assert_warning(
            calculator.calculate(ON_HIGH_FLOOR), "guideline_gap"
        )[0].message
        assert cites("chk_030_02_01178252") in message
        assert (
            "There are no established cut-offs for low predicted surgical mortality "
            "based on the EuroSCORE II or STS score" in message
        )
        assert (
            "4-8% intermediate tier this ladder resembles is printed for STS-PROM "
            "alone" in message
        )
        assert "'STS-PROM/EuroSCORE II' together in the 2021 editions" in message
        assert cites("chk_050_01_7bf4125b") in message
        assert cites("chk_103_02_92555a7c") in message
        assert cites("fig_ehab395-f4") in message
        # The population where a >8% reading was ever used, and the caveat on it.
        assert "overestimate risk in patients considered for TAVI" in message
        assert cites("chk_023_01_1a65491a") in message
        # Whether the caller sees an id is pinned globally by
        # tests/test_core_citations.py::test_no_payload_string_carries_a_raw_node_id.


class TestEnvelopeShape:
    def test_result_is_a_risk_result_with_one_measure(self, calculator):
        result = calculator.calculate(ON_HIGH_FLOOR)
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "euroscore_ii"
        assert len(result.scores) == 1
        assert result.headline == KEY

    def test_audit_is_null(self, calculator):
        """Design §18 decision 12: the per-item coefficient breakdown is a separate
        enhancement, so this calculator ships no audit payload."""
        assert calculator.calculate(ON_HIGH_FLOOR).audit is None

    def test_a_high_rung_result_carries_no_action(self, calculator):
        """8.01% is still `high` on the ladder, and still emits no action.

        The band is a description of the number; the action was a clinical claim
        about what to do with the patient, and only the second one was withdrawn.
        """
        measure = get_measure(calculator.calculate(ON_HIGH_FLOOR), KEY)
        assert measure.band == "high"
        assert measure.actions is None

    def test_no_sentinel_band_string_survives(self, calculator):
        dumped = calculator.calculate(ON_HIGH_FLOOR).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped

    def test_no_assumption_is_recorded(self, calculator):
        """The five defaulted categorical inputs produce no record.

        They are the model's published reference categories — `cc_gt_85`, `good`,
        `none`, `elective`, `isolated_non_cabg` — not selectors the calculator
        picked between, and design §9.3 lists no disclosure for this calculator.
        Pinned so that a later change in how defaulted inputs are disclosed is a
        ruling rather than drift; `framingham_hard_chd` and `qrisk3` pin the same
        fact for their own inputs.
        """
        assert calculator.calculate(MINIMAL_INPUT).assumptions == []

    def test_interpretation_states_the_band_and_the_value(self, calculator):
        measure = get_measure(calculator.calculate(ON_HIGH_FLOOR), KEY)
        assert measure.interpretation.startswith(
            f"{measure.label}: 8.01% — high."
        )

    def test_guideline_is_anchored_to_the_2025_vhd_episode(self, calculator):
        """The live band source is ILT4's footnote, not the change table.

        `tbl_ehaf194-ILT4` footnote ᴅ defines low surgical risk as "STS-PROM ... and
        EuroSCORE II ... <4%", so it is the bands node. `tbl_ehaf194-T4` is the
        "Revised recommendations" change table and is cited, when at all, only with
        the column named — its `>8%` TAVI row is 2021 text, superseded in 2025.
        `chk_023_01_1a65491a` states what the score is and where it lives; no node
        lists its coefficients, so `primary_publication` still carries Nashef 2012.
        """
        guideline = calculator.calculate(ON_HIGH_FLOOR).guideline
        assert guideline.episode == "ehaf194"
        bands = guideline.bands
        # Task 6: the payload names which rung the footnote prints and which does
        # not come from EuroSCORE II text at all.
        assert bands.startswith(cites("tbl_ehaf194-ILT4"))
        assert "prints one EuroSCORE II number, a ceiling" in bands
        # Scope, not silence: the 2021 editions do print >8% and <4% for
        # "STS-PROM/EuroSCORE II" jointly; what no node prints is this ladder's 8.01,
        # and what the 2025 guideline prints is only the <4% ceiling.
        assert "No 2025 text prints an 8% EuroSCORE II cut-off" in bands
        assert "no node prints this ladder's 8.01" in bands
        assert "The 2021 editions print the outer pair for both scores at once" in bands
        # Only the intermediate tier is STS-PROM's alone.
        assert "The intermediate 4-8% tier is printed for STS-PROM alone" in bands
        assert cites("chk_050_01_7bf4125b") in bands
        assert cites("chk_103_02_92555a7c") in bands
        assert cites("fig_ehab395-f4") in bands
        assert cites("chk_030_02_01178252") in bands
        # Each cross-episode node is attributed to its own guideline section.
        assert "ehae177 Sec 4.4.4" in bands
        assert "ehab368 Sec 12.3.1" in bands
        assert "ehab395" in bands
        assert "ehy394 Sec" in bands
        assert "2021" in guideline.recommendation
        assert "superseded" in guideline.recommendation
        assert "Class I, Level B" in guideline.recommendation
        assert guideline.definition == cites("chk_023_01_1a65491a")
        assert "Nashef" in guideline.primary_publication


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "euroscore_ii"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() == EuroscoreIIInput

    def test_schema_lists_the_input_fields(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert "sex" in properties
        assert "urgency_of_procedure" in properties


class TestInputFieldNamesAndUnits:
    """Task 28: the `gender` -> `sex` rename, and the `units` declaration.

    The rename is the breaking half of design §12 and is deliberately clean: no
    alias, no accepted `gender`, so a caller still sending the old name is told what
    the model wants instead of being silently defaulted.
    """

    BASE = MINIMAL_INPUT

    def test_gender_is_gone_from_the_input_schema(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert "gender" not in properties
        assert "gender" not in EuroscoreIIInput.model_fields

    def test_an_input_naming_only_gender_is_rejected_naming_sex(self, calculator):
        without_sex = {k: v for k, v in self.BASE.items() if k != "sex"}
        with pytest.raises(ValidationError) as exc_info:
            calculator.calculate({**without_sex, "gender": "female"})
        assert "sex" in [error["loc"][0] for error in exc_info.value.errors()]

    def test_sex_takes_the_same_spellings_as_the_rest_of_the_corpus(self, calculator):
        """`normalize_sex` is shared, so euroscore_ii accepts what every other
        calculator accepts: `m`/`f`, any case, and the full words."""
        female_values = {
            get_measure(calculator.calculate({**self.BASE, "sex": spelling}), KEY).value
            for spelling in ("female", "f", "Female", " FEMALE ")
        }
        assert len(female_values) == 1
        # And the one value is the female one: `female_sex` is a positive
        # coefficient over the male reference category, so the same patient read as
        # female scores above the same patient read as male.
        male_value = get_measure(calculator.calculate(self.BASE), KEY).value
        assert female_values.pop() > male_value

    def test_the_model_exposes_sex_and_not_gender(self):
        """The rename reaches the arithmetic: `_compute` reads `validated_input.sex`."""
        female = EuroscoreIIInput.model_validate({**self.BASE, "sex": "female"})
        assert female.sex == "female"
        assert not hasattr(female, "gender")

    def test_age_declares_the_unit_its_description_states(self, calculator):
        age = calculator.get_input_schema()["properties"]["age"]
        assert age["units"] == "years"
        assert "in years" in age["description"]
