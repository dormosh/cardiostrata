"""Tests for the SMART (original, pre-SMART2) secondary-prevention risk calculator.

Every expected number carries over verbatim (design §17.1). The pre-migration file
pinned its three patients only by bounds — `score > 0`, `score <= 100` — and never
by a value, so the numbers below are that same module's own output, read from
`git show HEAD:cardioriskmcp/calculators/smart.py` before the migration. The commit
body records a 342,436-call sweep of that module against this one: 0 value
mismatches on the reported payload, 0 band-only moves, 0 clamp bites.

What changed is the shape. `score` becomes the measure `ascvd_risk_10y` (plan
Appendix A: percent, 2 dp, horizon `10y`, `NO_BANDS_PUBLISHED`), and the
`"Not available"` risk level the deleted `_get_risk_level` returned for every input
becomes a null band triple plus the design §6.6 standing warning the base emits from
the declaration. `risk_level` was a string on every result before; asserting it is
replaced by `assert_no_band` plus the warning, because the contract retires both
sentinel strings (design §6.6).

Design §9.4 is the part with two branches. This module keeps its
`max(0.0, min(100.0, risk_percent))` guard, but the guard never bites —
`1 - 0.81066 ** e` with `e >= 0` is confined to `[0, 1]` — so `result_clamped` is
unreachable and a reported value at or above 95% is named by `saturation_risk`
instead. The trigger is the value, not the clamp: the pre-migration
`test_smart_high_risk_patient` already lands at 98.75%, which is the case that would
have shipped in silence under the earlier clamp-keyed rule.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.smart import (
    ASCVD_RISK_10Y,
    _NO_BANDS_REASON,
    _SATURATION_WARNING_PCT,
    SmartCalculator,
    SmartInput,
    _saturation_disclosures,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.registry import CalculatorRegistry
from cardioriskmcp.core.warning_codes import WARNING_CODES
from tests.helpers.envelope import (
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)

KEY = "ascvd_risk_10y"
LABEL = "10-year risk of a recurrent atherosclerotic cardiovascular event"

# Design §9.4's shared saturation threshold, restated here so a change to the
# module's constant fails a test instead of quietly moving the goalposts.
SATURATION_PCT = 95.0

# The three patients the pre-migration file ran, with the values that module returns
# for them. `HIGH_RISK_PATIENT` is the saturated one: 98.75%, which is why the
# §9.4 disclosure is triggered on the value rather than on the presence of a clamp.
SANITY_PATIENT = {
    "age": 65,
    "sex": "male",
    "diabetes": True,
    "current_smoking": False,
    "systolic_bp": 140,
    "total_cholesterol": 5.5,
    "hdl_cholesterol": 1.2,
    "hscrp": 0.5,
    "egfr": 72,
    "years_since_first_event": 5,
    "cad": True,
    "cevd": False,
    "pad": False,
    "aaa": False,
}
FEMALE_NONSMOKER_PATIENT = {
    "age": 55,
    "sex": "female",
    "diabetes": False,
    "current_smoking": False,
    "systolic_bp": 120,
    "total_cholesterol": 4.5,
    "hdl_cholesterol": 1.5,
    "hscrp": 0.3,
    "egfr": 90,
    "years_since_first_event": 2,
    "cad": False,
    "cevd": True,
    "pad": False,
    "aaa": False,
}
HIGH_RISK_PATIENT = {
    "age": 75,
    "sex": "male",
    "diabetes": True,
    "current_smoking": True,
    "systolic_bp": 160,
    "total_cholesterol": 6.5,
    "hdl_cholesterol": 0.9,
    "hscrp": 1.0,
    "egfr": 45,
    "years_since_first_event": 10,
    "cad": True,
    "cevd": True,
    "pad": True,
    "aaa": True,
}
SEX_BASE = {
    "age": 60,
    "diabetes": False,
    "current_smoking": False,
    "systolic_bp": 130,
    "total_cholesterol": 5.0,
    "hdl_cholesterol": 1.3,
    "hscrp": 0.4,
    "egfr": 80,
    "years_since_first_event": 3,
    "cad": True,
    "cevd": False,
    "pad": False,
    "aaa": False,
}

# The two ends of the model's range, which is what `TestClampIsInert` needs: the
# corner that saturates the survival complement, and the lowest-risk corner the
# input model accepts.
HIGHEST_CORNER = {
    "age": 100,
    "sex": "male",
    "diabetes": True,
    "current_smoking": True,
    "systolic_bp": 300,
    "total_cholesterol": 20.0,
    "hdl_cholesterol": 0.1,
    "hscrp": 50.0,
    "egfr": 10,
    "years_since_first_event": 40,
    "cad": True,
    "cevd": True,
    "pad": True,
    "aaa": True,
}
LOWEST_CORNER = {
    "age": 40,
    "sex": "female",
    "diabetes": False,
    "current_smoking": False,
    "systolic_bp": 50,
    "total_cholesterol": 0.1,
    "hdl_cholesterol": 10.0,
    "hscrp": 0.01,
    "egfr": 87,
    "years_since_first_event": 0,
    "cad": False,
    "cevd": False,
    "pad": False,
    "aaa": False,
}

# The pair straddling the disclosure threshold on the 2 dp grid the measure reports
# on. At 174.57 the raw value is 94.99436207484673 and reports 94.99; at 174.58 it is
# 94.99500511447188 and reports 95.0. The second one is BELOW 95 as a float and ABOVE
# it as a payload, which is the whole point of comparing on the reported grid.
NEAR_95_PATIENT = {
    "age": 75,
    "sex": "male",
    "diabetes": True,
    "current_smoking": True,
    "systolic_bp": 174.58,
    "total_cholesterol": 6.5,
    "hdl_cholesterol": 1.2,
    "hscrp": 1.0,
    "egfr": 60,
    "years_since_first_event": 10,
    "cad": True,
    "cevd": True,
    "pad": True,
    "aaa": True,
}


def patient(**overrides) -> dict:
    """The sanity patient with overrides applied."""
    return {**SANITY_PATIENT, **overrides}


@pytest.fixture
def calculator():
    return SmartCalculator()


class TestInputModel:
    """The input surface, pinned directly (design §9.1: nothing here is defaulted)."""

    @pytest.mark.parametrize(
        "missing_field",
        [
            "age", "sex", "diabetes", "current_smoking", "systolic_bp",
            "total_cholesterol", "hdl_cholesterol", "hscrp", "egfr",
            "years_since_first_event", "cad", "cevd", "aaa", "pad",
        ],
    )
    def test_every_predictor_is_required(self, missing_field):
        """No predictor is optional, so there is no imputed default to disclose."""
        data = {k: v for k, v in SANITY_PATIENT.items() if k != missing_field}
        with pytest.raises(ValidationError):
            SmartInput.model_validate(data)

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("age", 17),
            ("age", 101),
            ("systolic_bp", 49),
            ("systolic_bp", 301),
            ("total_cholesterol", 0.0),
            ("hdl_cholesterol", 10.1),
            ("hscrp", 0.0),
            ("egfr", 9),
            ("years_since_first_event", -1),
        ],
    )
    def test_predictor_domain_bounds(self, field, value):
        with pytest.raises(ValidationError):
            SmartInput.model_validate(patient(**{field: value}))

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [("M", "male"), ("m", "male"), ("MALE", "male"), ("female", "female"), (" F ", "female")],
    )
    def test_sex_normalization(self, raw, expected):
        assert SmartInput.model_validate(patient(sex=raw)).sex == expected

    def test_an_unknown_sex_is_a_validation_error(self):
        with pytest.raises(ValidationError):
            SmartInput.model_validate(patient(sex="invalid_sex"))


class TestCalculate:
    """The pre-migration goldens, carried over onto the measure (design §17.1)."""

    def test_sanity_patient(self, calculator):
        """`test_smart_calculation_sanity`: `score > 0` and `score <= 100` carried
        over verbatim, and pinned to the value that module returns."""
        result = calculator.calculate(SANITY_PATIENT)
        measure = get_measure(result, KEY)
        assert measure.value > 0
        assert measure.value <= 100
        assert_value(result, KEY, 17.62)

    def test_female_nonsmoker(self, calculator):
        """`test_smart_calculation_female_nonsmoker`."""
        result = calculator.calculate(FEMALE_NONSMOKER_PATIENT)
        measure = get_measure(result, KEY)
        assert measure.value > 0
        assert measure.value <= 100
        assert_value(result, KEY, 6.64)

    def test_high_risk_patient(self, calculator):
        """`test_smart_high_risk_patient` — and the case design §9.4 exists for:
        98.75% is the model saturating, not a measurement."""
        result = calculator.calculate(HIGH_RISK_PATIENT)
        measure = get_measure(result, KEY)
        assert measure.value > 0
        assert measure.value <= 100
        assert_value(result, KEY, 98.75)

    def test_sex_normalization_gives_the_same_values(self, calculator):
        """`test_smart_sex_normalization`: "M" == "male", "F" == "female", both > 0."""
        male = calculator.calculate({**SEX_BASE, "sex": "M"})
        male_spelled = calculator.calculate({**SEX_BASE, "sex": "male"})
        female = calculator.calculate({**SEX_BASE, "sex": "F"})
        female_spelled = calculator.calculate({**SEX_BASE, "sex": "female"})

        assert get_measure(male, KEY).value > 0
        assert get_measure(female, KEY).value > 0
        assert_value(male, KEY, get_measure(male_spelled, KEY).value)
        assert_value(female, KEY, get_measure(female_spelled, KEY).value)
        assert_value(male, KEY, 9.02)
        assert_value(female, KEY, 7.77)

    def test_invalid_input_raises_validation_error(self, calculator):
        """`test_smart_invalid_input`, carried over."""
        invalid_input = {
            "age": -5,
            "sex": "invalid_sex",
            "systolic_bp": 140,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.2,
            "hscrp": 0.5,
            "egfr": 72,
            "years_since_first_event": 5,
        }
        with pytest.raises(ValidationError):
            calculator.calculate(invalid_input)

    def test_risk_increases_with_each_risk_factor(self, calculator):
        """The monotone directions of the model, pinned as comparisons.

        `diabetes` is already on in this patient, so it is not in the list; the
        female non-smoker below carries the diabetes comparison.
        """
        base = get_measure(calculator.calculate(patient()), KEY).value
        for field, value in [
            ("current_smoking", True),
            ("systolic_bp", 200),
            ("total_cholesterol", 9.0),
            ("hscrp", 5.0),
            ("years_since_first_event", 15),
            ("cevd", True),
            ("aaa", True),
            ("cad", False),
        ]:
            moved = get_measure(calculator.calculate(patient(**{field: value})), KEY).value
            if field == "cad":
                assert moved < base, field
            else:
                assert moved > base, field

    def test_diabetes_and_smoking_raise_risk_in_a_low_risk_patient(self, calculator):
        """The two binary terms the sanity patient cannot exercise because one of them
        is already on: both raise the risk from 6.64%."""
        base = get_measure(calculator.calculate(FEMALE_NONSMOKER_PATIENT), KEY).value
        assert base == 6.64
        assert get_measure(
            calculator.calculate({**FEMALE_NONSMOKER_PATIENT, "diabetes": True}), KEY
        ).value > base
        assert get_measure(
            calculator.calculate({**FEMALE_NONSMOKER_PATIENT, "current_smoking": True}), KEY
        ).value > base

    def test_hdl_cholesterol_lowers_risk(self, calculator):
        """The model's one protective lipid term (`hdl_cholesterol: -0.426`)."""
        low = get_measure(calculator.calculate(patient(hdl_cholesterol=0.5)), KEY).value
        high = get_measure(calculator.calculate(patient(hdl_cholesterol=2.5)), KEY).value
        assert high < low


class TestMeasureDeclaration:
    """The Appendix A row for `smart`, pinned as data."""

    def test_one_measure_is_declared_and_it_is_the_headline(self):
        assert SmartCalculator.measures == (ASCVD_RISK_10Y,)
        assert SmartCalculator.headline == KEY

    def test_measure_identity(self):
        assert ASCVD_RISK_10Y.key == KEY
        assert ASCVD_RISK_10Y.label == LABEL
        assert ASCVD_RISK_10Y.unit == "percent"
        assert ASCVD_RISK_10Y.direction == "higher_is_worse"
        assert ASCVD_RISK_10Y.horizon == "10y"
        assert ASCVD_RISK_10Y.outcome == "recurrent_atherosclerotic_cardiovascular_event"
        assert ASCVD_RISK_10Y.precision == 2

    def test_the_measure_is_declared_no_bands_published(self):
        assert ASCVD_RISK_10Y.bands.reason == _NO_BANDS_REASON

    def test_the_measure_declares_no_actions(self, calculator):
        """Design §7: no source node attaches a clinical action to a SMART threshold,
        and Task 29 owns the action pass. `null`, not `[]`: no ladder is published."""
        assert ASCVD_RISK_10Y.actions is None
        assert get_measure(calculator.calculate(SANITY_PATIENT), KEY).actions is None

    def test_the_measure_cannot_return_null(self, calculator):
        """Every predictor is required and the survival complement is defined for
        every linear predictor the input model accepts, so no `null_reason` is
        declared and no call produces a null value."""
        assert ASCVD_RISK_10Y.null_reason is None
        for data in (SANITY_PATIENT, FEMALE_NONSMOKER_PATIENT, HIGH_RISK_PATIENT,
                     HIGHEST_CORNER, LOWEST_CORNER):
            assert get_measure(calculator.calculate(data), KEY).value is not None

    def test_headline_names_the_measure(self, calculator):
        assert_headline(calculator.calculate(SANITY_PATIENT), KEY)

    def test_guideline_is_anchored_to_the_prevention_episode(self, calculator):
        """Task 29 read `ehab484` and corrected a citation that pointed at a container.

        The section the field used to name,
        `sec_019_323_cardiovascular_disease_risk_classification`, never mentions
        SMART. The node that names and describes the score is the chunk
        `chk_019_22_ff92f56e` ("Risk stratification tools for secondary prevention
        include the SMART (Secondary Manifestations of Arterial Disease) risk score
        (available in the ESC CVD Risk app) for estimating 10-year residual CVD risk
        in patients with stable ASCVD"), which is prose with no class, so it serves
        as both the definition and the recommendation node. `bands` stays null: no
        node publishes categories for the original SMART score.
        """
        guideline = calculator.guideline
        assert guideline.episode == "ehab484"
        assert guideline.bands is None
        assert guideline.definition == "chk_019_22_ff92f56e"
        assert guideline.recommendation.startswith("chk_019_22_ff92f56e")
        assert "no recommendation class assigned" in guideline.recommendation
        # The 2026-12-24 citation pass replaced a title that belongs to no article
        # (it was the SMART2 paper's title with "SMART2" written as "SMART").
        assert "Dorresteijn JA" in guideline.primary_publication
        assert "PMID 23574971" in guideline.primary_publication


class TestNoBandsPublished:
    def test_the_measure_is_never_banded(self, calculator):
        """Replaces the pre-migration `isinstance(result.risk_level, str)`, which
        only ever checked that the `"Not available"` sentinel was there (design §6.6
        retires both sentinel strings, so the band triple is null instead)."""
        for data in (SANITY_PATIENT, FEMALE_NONSMOKER_PATIENT, HIGH_RISK_PATIENT,
                     HIGHEST_CORNER, LOWEST_CORNER):
            assert_no_band(calculator.calculate(data), KEY)

    def test_one_standing_warning_naming_the_key(self, calculator):
        """The base emits it from the declaration; the module never writes it."""
        result = calculator.calculate(SANITY_PATIENT)
        warnings = assert_warning(result, "no_published_risk_categories")
        assert len(warnings) == 1
        assert _NO_BANDS_REASON in warnings[0].message
        assert KEY in warnings[0].message

    def test_the_standing_warning_is_the_only_warning_below_the_threshold(self, calculator):
        codes = {w.code for w in calculator.calculate(SANITY_PATIENT).warnings}
        assert codes == {"no_published_risk_categories"}
        assert codes <= WARNING_CODES

    def test_no_sentinel_band_string_survives(self, calculator):
        for data in (SANITY_PATIENT, HIGH_RISK_PATIENT, LOWEST_CORNER):
            dumped = calculator.calculate(data).model_dump_json()
            for sentinel in ("Not available", "Not applicable"):
                assert sentinel not in dumped


class TestClampIsInert:
    """The `[0, 100]` guard stays, and never bites.

    `1 - 0.81066 ** e` with `e >= 0` is confined to `[0, 1]`: the power term cannot
    go negative and cannot exceed 1, so `max(0.0, min(100.0, risk_percent))` can
    only ever be the identity. The migration sweep counted 0 clamp bites in 342,436
    accepted inputs. The top corner reaches 100.0 because `math.pow` underflows to
    `0.0`, which makes the risk exactly 1.0 — a value the guard leaves alone.

    One honest limit on the claim: `years_since_first_event` is bounded below by 0
    and not above, so an absurd value (40,000 years) raises `OverflowError` inside
    `math.exp` before the guard is reached. That is pre-existing behaviour, unchanged
    by the migration, and pinned here so "the guard never bites" is not read as
    "every input produces a number".
    """

    def test_the_highest_corner_reaches_100_without_being_clamped(self, calculator):
        result = calculator.calculate(HIGHEST_CORNER)
        assert_value(result, KEY, 100.0)
        codes = [w.code for w in result.warnings]
        assert "result_clamped" not in codes
        assert not [a for a in result.assumptions if a.kind == "result_clamped"]

    def test_the_lowest_corner_stays_above_zero(self, calculator):
        """The floor of the scale is not reached either: the lowest corner the input
        model accepts still reports 0.03%, so `max(0.0, ...)` had nothing to do."""
        result = calculator.calculate(LOWEST_CORNER)
        assert_value(result, KEY, 0.03)
        codes = [w.code for w in result.warnings]
        assert codes == ["no_published_risk_categories"]

    def test_an_absurd_time_since_event_raises_before_any_guard_runs(self, calculator):
        """`math.exp` overflows; no clamp is reached and no value is invented."""
        with pytest.raises(OverflowError):
            calculator.calculate({**HIGHEST_CORNER, "years_since_first_event": 40000})

    def test_no_reported_value_leaves_the_scale(self, calculator):
        for data in (SANITY_PATIENT, FEMALE_NONSMOKER_PATIENT, HIGH_RISK_PATIENT,
                     HIGHEST_CORNER, LOWEST_CORNER):
            value = get_measure(calculator.calculate(data), KEY).value
            assert 0.0 <= value <= 100.0


class TestSaturationDisclosure:
    """Design §9.4: value at or above 95% and no clamp bit, so `saturation_risk`."""

    def test_the_module_threshold_and_the_test_constant_agree(self):
        assert _SATURATION_WARNING_PCT == SATURATION_PCT

    def test_the_high_risk_patient_is_named_by_exactly_one_warning(self, calculator):
        result = calculator.calculate(HIGH_RISK_PATIENT)
        warnings = assert_warning(result, "saturation_risk")
        assert len(warnings) == 1
        assert KEY in warnings[0].message
        assert [w.code for w in result.warnings].count("saturation_risk") == 1

    def test_a_saturated_value_is_not_also_reported_as_clamped(self, calculator):
        """Design §9.4: never both codes for the same key."""
        codes = [w.code for w in calculator.calculate(HIGH_RISK_PATIENT).warnings]
        assert sorted(codes) == ["no_published_risk_categories", "saturation_risk"]

    def test_a_value_just_under_the_threshold_is_not_disclosed(self, calculator):
        """174.57 and 174.58 mmHg: 94.99 silent, 95.0 disclosed. The disclosure
        tracks the reported value, not the raw float — the raw value at 174.58 is
        94.99500511447188, below the threshold as a float and above it as a payload."""
        below = calculator.calculate({**NEAR_95_PATIENT, "systolic_bp": 174.57})
        assert_value(below, KEY, 94.99)
        codes = [w.code for w in below.warnings]
        assert codes == ["no_published_risk_categories"]

        above = calculator.calculate(NEAR_95_PATIENT)
        assert_value(above, KEY, 95.0)
        assert_warning(above, "saturation_risk")

    def test_the_trigger_reads_the_reported_value_not_the_raw_float(self):
        assert _saturation_disclosures(95.0, clamp_bit=False)
        assert not _saturation_disclosures(94.99, clamp_bit=False)

    def test_the_clamped_branch_exists_and_names_the_key(self):
        """The branch the guard would take if it ever bit, pinned directly because
        no accepted input can reach it (see TestClampIsInert)."""
        warnings = _saturation_disclosures(100.0, clamp_bit=True)
        assert [w.code for w in warnings] == ["result_clamped"]
        assert KEY in warnings[0].message

    def test_the_warning_says_what_the_number_is(self, calculator):
        """A saturated value is an artifact of the equation, not a measurement, and
        the message has to say so — plus that it is not a decision threshold."""
        message = next(
            w.message for w in calculator.calculate(HIGH_RISK_PATIENT).warnings
            if w.code == "saturation_risk"
        )
        for fragment in (
            "saturates", "95%", "outside the range the model was fitted to",
            "did not change this number",
        ):
            assert fragment in message, f"{fragment!r} missing from the disclosure"


class TestEnvelopeShape:
    def test_result_is_a_risk_result(self, calculator):
        result = calculator.calculate(SANITY_PATIENT)
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "smart"
        assert set(result.model_dump().keys()) == {
            "calculator_id", "provenance", "guideline", "headline", "scores",
            "variables", "audit", "assumptions", "warnings",
        }

    def test_exactly_one_measure_is_emitted(self, calculator):
        result = calculator.calculate(SANITY_PATIENT)
        assert [m.key for m in result.scores] == [KEY]

    def test_audit_is_null(self, calculator):
        """Design §18 decision 12: the 16 coefficient terms are a regression
        equation, not scored items, so there is no per-item breakdown to carry."""
        assert calculator.calculate(SANITY_PATIENT).audit is None

    def test_no_assumption_is_recorded(self, calculator):
        """Nothing is selected, defaulted, imputed or capped: every input is
        required, there is no selector, and the `[0, 100]` guard never bites."""
        for data in (SANITY_PATIENT, HIGH_RISK_PATIENT, LOWEST_CORNER):
            assert calculator.calculate(data).assumptions == []

    def test_interpretation_is_the_generated_sentence(self, calculator):
        """Design §8.2's no-categories template: label, value in the measure's own
        unit, then the fixed clause. The reason for the gap lives in the warning."""
        assert get_measure(calculator.calculate(SANITY_PATIENT), KEY).interpretation == (
            f"{LABEL}: 17.62%. No published risk categories — do not categorise."
        )

    def test_value_is_on_the_declared_two_decimal_grid(self, calculator):
        for data in (SANITY_PATIENT, HIGH_RISK_PATIENT, HIGHEST_CORNER, LOWEST_CORNER):
            value = get_measure(calculator.calculate(data), KEY).value
            assert value == round(value, 2)


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "smart"

    def test_description(self, calculator):
        """The pre-migration assertions, plus the measure key the description now
        names and the absence of the retired `risk_level` promise."""
        description = calculator.description
        assert "10-year" in description
        assert "SMART" in description
        assert KEY in description
        for gone in ("risk_level", "Not available"):
            assert gone not in description

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is SmartInput

    def test_schema_lists_every_input_field(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert set(SANITY_PATIENT) == set(properties)

    def test_the_id_is_registered(self):
        """The pre-migration `test_smart_registration` asserted
        `CalculatorRegistry().has_calculator("smart")`.

        That assertion was parked during the migration because importing the registry
        ran `calculators/__init__.py`, which died on the first unmigrated sibling.
        The migration guard is gone, so it lives here again: the contract suite
        parametrizes over the registry's ids, and the class this module exports is
        the one behind the id it declares.
        """
        registry = CalculatorRegistry()
        assert registry.has_calculator("smart")
        assert registry.describe_one("smart").id == "smart"
        assert math.isfinite(
            get_measure(registry.calculate("smart", SANITY_PATIENT), KEY).value
        )
