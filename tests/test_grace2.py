"""Tests for the GRACE 2.0 ACS risk calculator (migrated to the result envelope).

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the arithmetic in `_compute` is the arithmetic this module had
before migration, and the base rounds to the same 2 dp this calculator used to
round itself. What changed is the shape of the result: one `score` for the
selected outcome becomes five measures — `death_risk_in_hospital`,
`death_risk_6m`, `death_risk_1y`, `death_risk_3y`, `death_or_mi_risk_1y` — and
`outcome` now moves only the `headline` pointer (design §5.2).

Two numbers in this calculator are disclosed rather than fixed, because design
§19.1 defers the decision until the GRACE 2.0 publication is checked: the
`× 80/91` correction inside `_calc_six_month_death` (`applied_factor`) and the
`if probability > 90: probability = 92` cap, whose comment and condition disagree
(`result_clamped`). Both are pinned here so the behaviour is visible while the
question stays open.

Review Focus 5 (plan) is pinned first: an unknown `outcome` string is a validation
error naming the five allowed outcomes, raised by the input model before any
arithmetic. `grace2` already rejected unknown outcomes pre-migration through a
hand-written `model_validator`, so this test also passed on the old module; what
the migration changes is that `Grace2Outcome` becomes the single source of the
allowed values and the validator goes away.
"""

from itertools import product

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.grace2 import (
    Grace2Calculator,
    Grace2Input,
    Grace2Outcome,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    cites,
    assert_band,
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)

# The five measure keys this calculator declares (plan Appendix A).
IN_HOSPITAL = "death_risk_in_hospital"
SIX_MONTH = "death_risk_6m"
ONE_YEAR = "death_risk_1y"
THREE_YEAR = "death_risk_3y"
DEATH_OR_MI = "death_or_mi_risk_1y"

MEASURE_KEYS = {IN_HOSPITAL, SIX_MONTH, ONE_YEAR, THREE_YEAR, DEATH_OR_MI}

# The selector vocabulary, in the order the module has always listed it.
ALLOWED_OUTCOMES = (
    "in_hospital_death",
    "six_month_death",
    "one_year_death",
    "three_year_death",
    "one_year_death_or_mi",
)

# outcome selector -> the measure it points at (design §5.1: the headline only).
HEADLINE_BY_OUTCOME = {
    "in_hospital_death": IN_HOSPITAL,
    "six_month_death": SIX_MONTH,
    "one_year_death": ONE_YEAR,
    "three_year_death": THREE_YEAR,
    "one_year_death_or_mi": DEATH_OR_MI,
}

# The two published ladders, stated on this measure's 2 dp grid (design §6.3):
# in-hospital `low <1% / 1-3% / >3%` and 6-month `low <3% / 3-8% / >8%`.
IN_HOSPITAL_BANDS = [1.0, 3.01]
SIX_MONTH_BANDS = [3.0, 8.01]

# The long-form 65-year-old every pre-migration `test_typical_patient` pinned.
TYPICAL = {
    "age": 65,
    "heart_rate": 75,
    "systolic_bp": 120,
    "creatinine": 1.2,
    "killip_class": 1,
    "cardiac_arrest": False,
    "elevated_cardiac_enzymes": True,
    "st_segment_deviation": False,
}

# The substituted-form variants the pre-migration tests pinned.
SUBSTITUTED_CLEAN = {
    "age": 65,
    "heart_rate": 75,
    "systolic_bp": 120,
    "cardiac_arrest": False,
    "elevated_cardiac_enzymes": True,
    "st_segment_deviation": False,
    "renal_failure": False,
    "diuretic_usage": False,
}
SUBSTITUTED_RENAL = {**SUBSTITUTED_CLEAN, "renal_failure": True}
SUBSTITUTED_DIURETIC = {**SUBSTITUTED_CLEAN, "diuretic_usage": True}

# The elderly high-risk variants: Killip 3 and 4, every finding present.
ELDERLY_KILLIP_3 = {
    "age": 85,
    "heart_rate": 120,
    "systolic_bp": 80,
    "creatinine": 3.0,
    "killip_class": 3,
    "cardiac_arrest": True,
    "elevated_cardiac_enzymes": True,
    "st_segment_deviation": True,
}
ELDERLY_KILLIP_4 = {**ELDERLY_KILLIP_3, "killip_class": 4}

# The young minimal-factor variants the pre-migration `test_young_low_risk` pinned.
YOUNG_LONG = {
    "age": 30,
    "heart_rate": 60,
    "systolic_bp": 130,
    "creatinine": 0.8,
    "killip_class": 1,
    "cardiac_arrest": False,
    "elevated_cardiac_enzymes": False,
    "st_segment_deviation": False,
}
YOUNG_35 = {**YOUNG_LONG, "age": 35, "heart_rate": 70}

# Killip 4 in a 75-year-old: the `test_killip_class_4_extreme` input.
KILLIP_4_EXTREME = {
    "age": 75,
    "heart_rate": 110,
    "systolic_bp": 90,
    "creatinine": 2.5,
    "killip_class": 4,
    "cardiac_arrest": True,
    "elevated_cardiac_enzymes": True,
    "st_segment_deviation": True,
}


def make_input(**overrides) -> dict:
    """The typical long-form patient with overrides applied."""
    return {**TYPICAL, **overrides}


def risk(result: RiskResult, key: str) -> float:
    """One measure's value, for the range assertions the old file made."""
    value = get_measure(result, key).value
    assert value is not None, f"{key} unexpectedly has no value"
    return value


def _grid_inputs() -> list[dict]:
    """A reproducible input grid: 3 ages × 3 heart rates × 3 systolic BPs ×
    3 renal modes × 3 Killip modes × 8 finding combinations = 648 patients.

    The same shape as the commit body's 10800-patient sweep, one third the size
    per axis so the suite stays quick.
    """
    inputs = []
    for age, heart_rate, systolic_bp, renal, killip, findings in product(
        (30, 55, 80),
        (50, 90, 140),
        (85, 115, 160),
        ("long", "subst_no", "subst_yes"),
        ("long", "subst_no", "subst_yes"),
        product((False, True), repeat=3),
    ):
        data = {
            "age": age,
            "heart_rate": heart_rate,
            "systolic_bp": systolic_bp,
            "cardiac_arrest": findings[0],
            "elevated_cardiac_enzymes": findings[1],
            "st_segment_deviation": findings[2],
        }
        if renal == "long":
            data["creatinine"] = 1.2
        else:
            data["renal_failure"] = renal == "subst_yes"
        if killip == "long":
            data["killip_class"] = 2
        else:
            data["diuretic_usage"] = killip == "subst_yes"
        inputs.append(data)
    return inputs


GRID_INPUTS = _grid_inputs()


@pytest.fixture
def calculator() -> Grace2Calculator:
    return Grace2Calculator()


# ============================================================
# Review Focus 5: an unknown selector string
# ============================================================

class TestUnknownOutcomeSelector:
    """Plan Review Focus 5: a validation error naming the allowed values.

    The failure mode the review focus predicts is a `KeyError` from
    `_OUTCOME_CALCULATORS[outcome]` reaching the caller as an opaque "Unexpected
    error". That premise is stale: the pre-migration module carried a
    `validate_outcome` model_validator raising this same `ValidationError`, and
    the old test file pinned it as `test_invalid_outcome`. The contract either
    way is that the caller is told the five allowed outcomes and no arithmetic
    runs.

    Pinned on the calculator, not on `CalculatorRegistry.calculate`, for two
    reasons. The registry cannot be imported mid-migration — `registry.py:9`
    still names the deleted `CalculatorResult` — and Task 27 restores it. And
    the registry does not re-raise this error unchanged: `registry.py:116-117`
    catches `ValidationError` and raises `ValueError("Input validation error for
    calculator 'grace2': …")`, keeping the message and changing the type. The
    registry-level assertion therefore belongs to Task 27 and is a `ValueError`
    assertion; what is asserted here is the type actually raised at this layer.
    """

    @pytest.mark.parametrize(
        "unknown", ["five_year_death", "in_hospital", "one_year_mi", "5year", "MORTALITY"]
    )
    def test_an_unknown_outcome_is_a_validation_error_naming_the_five(
        self, calculator, unknown
    ):
        with pytest.raises(ValidationError) as exc_info:
            calculator.calculate(make_input(outcome=unknown))
        message = str(exc_info.value)
        for outcome in ALLOWED_OUTCOMES:
            assert outcome in message, f"{outcome} is not named in: {message}"

    def test_the_input_model_raises_it_before_any_arithmetic(self):
        """The error comes from validation, not from indexing the outcome table."""
        with pytest.raises(ValidationError, match="Invalid outcome"):
            Grace2Input.model_validate(make_input(outcome="five_year_death"))

    def test_the_enum_is_the_single_source_of_the_allowed_values(self):
        assert [member.value for member in Grace2Outcome] == list(ALLOWED_OUTCOMES)

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("one_year_death", Grace2Outcome.ONE_YEAR_DEATH),
            ("ONE_YEAR_DEATH", Grace2Outcome.ONE_YEAR_DEATH),
            ("  In_Hospital_Death ", Grace2Outcome.IN_HOSPITAL_DEATH),
            (Grace2Outcome.THREE_YEAR_DEATH, Grace2Outcome.THREE_YEAR_DEATH),
        ],
    )
    def test_allowed_outcomes_are_normalized_case_insensitively(self, raw, expected):
        assert Grace2Input.model_validate(make_input(outcome=raw)).outcome is expected

    def test_a_normalized_selector_still_moves_only_the_headline(self, calculator):
        result = calculator.calculate(make_input(outcome="IN_HOSPITAL_DEATH"))
        assert_headline(result, IN_HOSPITAL)
        assert {measure.key for measure in result.scores} == MEASURE_KEYS


# ============================================================
# Test Input Model
# ============================================================

class TestInputModel:
    def test_valid_long_form_input(self):
        """Valid long form input with all fields."""
        inp = Grace2Input(
            age=65,
            heart_rate=75,
            systolic_bp=120,
            creatinine=1.2,
            killip_class=1,
            cardiac_arrest=False,
            elevated_cardiac_enzymes=True,
            st_segment_deviation=False,
            outcome="one_year_death",
        )
        assert inp.age == 65
        assert inp.creatinine == 1.2
        assert inp.killip_class == 1
        assert inp.outcome == "one_year_death"

    def test_valid_substituted_input(self):
        """Valid substituted form input without creatinine and killip."""
        inp = Grace2Input(
            age=65,
            heart_rate=75,
            systolic_bp=120,
            cardiac_arrest=False,
            elevated_cardiac_enzymes=True,
            st_segment_deviation=False,
            renal_failure=True,
            diuretic_usage=True,
            outcome="one_year_death",
        )
        assert inp.creatinine is None
        assert inp.killip_class is None
        assert inp.renal_failure is True
        assert inp.diuretic_usage is True

    def test_default_outcome(self):
        """Default outcome should be one_year_death."""
        inp = Grace2Input(
            age=65,
            heart_rate=75,
            systolic_bp=120,
            cardiac_arrest=False,
            elevated_cardiac_enzymes=True,
            st_segment_deviation=False,
        )
        assert inp.outcome == "one_year_death"

    def test_invalid_outcome(self):
        """Invalid outcome raises ValidationError."""
        with pytest.raises(ValidationError, match="Invalid outcome"):
            Grace2Input(
                age=65,
                heart_rate=75,
                systolic_bp=120,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
                outcome="invalid_outcome",
            )

    def test_all_outcome_values(self):
        """All outcome values are accepted."""
        for outcome in ALLOWED_OUTCOMES:
            inp = Grace2Input(
                age=65,
                heart_rate=75,
                systolic_bp=120,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
                outcome=outcome,
            )
            assert inp.outcome == outcome

    def test_age_too_young(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=17,
                heart_rate=75,
                systolic_bp=120,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )

    def test_age_too_old(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=121,
                heart_rate=75,
                systolic_bp=120,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )

    def test_heart_rate_out_of_range(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=65,
                heart_rate=10,
                systolic_bp=120,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )

    def test_systolic_bp_out_of_range(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=65,
                heart_rate=75,
                systolic_bp=40,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )

    def test_creatinine_out_of_range(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=65,
                heart_rate=75,
                systolic_bp=120,
                creatinine=0.05,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )

    def test_killip_class_out_of_range(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=65,
                heart_rate=75,
                systolic_bp=120,
                killip_class=5,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )


# ============================================================
# All five outcomes are returned on every call (design §5.2)
# ============================================================

class TestAllFiveOutcomesReturned:
    """The selector no longer filters data; it only chooses the headline."""

    def test_every_call_returns_all_five_measures(self, calculator):
        result = calculator.calculate(make_input())
        assert {measure.key for measure in result.scores} == MEASURE_KEYS
        assert len(result.scores) == 5

    @pytest.mark.parametrize("outcome", ALLOWED_OUTCOMES)
    def test_the_selector_moves_the_headline_and_nothing_else(self, calculator, outcome):
        result = calculator.calculate(make_input(outcome=outcome))
        assert_headline(result, HEADLINE_BY_OUTCOME[outcome])
        assert {measure.key for measure in result.scores} == MEASURE_KEYS

    @pytest.mark.parametrize(
        ("key", "expected"),
        [
            (IN_HOSPITAL, 1.43),
            (SIX_MONTH, 5.27),
            (ONE_YEAR, 4.96),
            (THREE_YEAR, 14.21),
            (DEATH_OR_MI, 8.84),
        ],
    )
    def test_typical_long_form_patient_numbers(self, calculator, key, expected):
        """The five numbers the old per-outcome tests produced, now side by side."""
        assert_value(calculator.calculate(make_input()), key, expected)

    def test_the_defaulted_outcome_is_recorded(self, calculator):
        defaulted = [
            a
            for a in calculator.calculate(make_input()).assumptions
            if a.kind == "defaulted_selector"
        ]
        assert len(defaulted) == 1
        assert defaulted[0].field == "outcome"
        assert defaulted[0].value == "one_year_death"

    def test_an_explicit_outcome_is_not_recorded_as_a_default(self, calculator):
        result = calculator.calculate(make_input(outcome="one_year_death"))
        assert not [a for a in result.assumptions if a.kind == "defaulted_selector"]

    def test_death_or_mi_exceeds_death_only(self, calculator):
        """The pre-migration ordering assertion, now between two measures."""
        result = calculator.calculate(make_input())
        assert risk(result, DEATH_OR_MI) > risk(result, ONE_YEAR)

    def test_substituted_numbers_match_the_pre_migration_module(self, calculator):
        result = calculator.calculate(SUBSTITUTED_CLEAN)
        assert_value(result, ONE_YEAR, 4.13)
        assert_value(result, THREE_YEAR, 11.12)
        assert_value(result, DEATH_OR_MI, 7.81)
        assert_value(result, IN_HOSPITAL, 1.26)
        assert_value(result, SIX_MONTH, 4.4)

    def test_renal_failure_and_diuretic_substitutes_move_the_numbers(self, calculator):
        """The two substituted-form variants the old tests pinned, verbatim."""
        renal = calculator.calculate(SUBSTITUTED_RENAL)
        diuretic = calculator.calculate(SUBSTITUTED_DIURETIC)
        assert_value(renal, ONE_YEAR, 6.37)
        assert_value(renal, IN_HOSPITAL, 1.65)
        assert_value(diuretic, ONE_YEAR, 7.99)
        assert_value(diuretic, IN_HOSPITAL, 3.48)
        assert_band(diuretic, IN_HOSPITAL, "high", IN_HOSPITAL_BANDS)


class TestLongFormIgnoresSubstitutes:
    """Design §5: the long form discards the substitutes, and says so.

    With both `creatinine` and `killip_class` supplied every one of the five
    outcome models takes its long-form branch, so a supplied `renal_failure` or
    `diuretic_usage` changes nothing on any outcome. The base echoes every
    supplied field into the ledger, so the calculator must name the discard:
    the fields ledger as `ignored` and one `predictor_ignored` warning names
    both (they share one reason, design §6.6's grouping).
    """

    def test_renal_failure_supplied_in_long_form_is_ledged_as_ignored(self, calculator):
        result = calculator.calculate(
            {**TYPICAL, "renal_failure": True, "diuretic_usage": True}
        )
        for field in ("renal_failure", "diuretic_usage"):
            entry = next(v for v in result.variables if v.field == field)
            assert entry.state == "ignored"
            assert entry.value is True
            assert (entry.used_value, entry.used_unit) == (None, None)
            assert entry.derivation is not None

        records = assert_warning(result, "predictor_ignored")
        assert len(records) == 1
        assert "renal_failure" in records[0].message
        assert "diuretic_usage" in records[0].message
        assert records[0].message.endswith(
            next(v for v in result.variables if v.field == "renal_failure").derivation
        )

        # The discarded inputs change nothing: the five numbers are the pinned
        # long-form values of the same patient without them.
        for key, expected in (
            (IN_HOSPITAL, 1.43),
            (SIX_MONTH, 5.27),
            (ONE_YEAR, 4.96),
            (THREE_YEAR, 14.21),
            (DEATH_OR_MI, 8.84),
        ):
            assert_value(result, key, expected)

    def test_the_substituted_form_still_reads_both_substitutes(self, calculator):
        """The same two fields on the substituted branch are read, not ignored.

        The disclosure is per-call: `renal_failure` and `diuretic_usage` are
        the substituted form's predictors, so they ledger as `supplied` and no
        `predictor_ignored` warning fires.
        """
        result = calculator.calculate(SUBSTITUTED_RENAL)
        entry = next(v for v in result.variables if v.field == "renal_failure")
        assert entry.state == "supplied"
        assert not [w for w in result.warnings if w.code == "predictor_ignored"]


# ============================================================
# Test 1-Year Death Calculation
# ============================================================

class TestOneYearDeath:
    def test_long_form_typical_patient(self, calculator):
        """Typical 65yo patient with long form."""
        result = calculator.calculate(make_input(outcome="one_year_death"))
        assert 0 < risk(result, ONE_YEAR) < 100
        # one_year_death publishes no risk categories (design §6.1).
        assert_no_band(result, ONE_YEAR)

    def test_long_form_young_low_risk(self, calculator):
        """Young patient with minimal risk factors."""
        result = calculator.calculate({**YOUNG_LONG, "outcome": "one_year_death"})
        assert risk(result, ONE_YEAR) < 5
        assert_no_band(result, ONE_YEAR)

    def test_long_form_elderly_high_risk(self, calculator):
        """Elderly patient with many risk factors."""
        result = calculator.calculate({**ELDERLY_KILLIP_3, "outcome": "one_year_death"})
        assert risk(result, ONE_YEAR) > 10
        assert_no_band(result, ONE_YEAR)

    def test_substituted_form(self, calculator):
        """Substituted form without creatinine and killip."""
        result = calculator.calculate({**SUBSTITUTED_CLEAN, "outcome": "one_year_death"})
        assert 0 < risk(result, ONE_YEAR) < 100

    def test_substituted_with_renal_failure(self, calculator):
        """Substituted form with renal failure."""
        result = calculator.calculate({**SUBSTITUTED_RENAL, "outcome": "one_year_death"})
        assert risk(result, ONE_YEAR) > 0

    def test_substituted_with_diuretic(self, calculator):
        """Substituted form with diuretic usage."""
        result = calculator.calculate({**SUBSTITUTED_DIURETIC, "outcome": "one_year_death"})
        assert risk(result, ONE_YEAR) > 0

    def test_cardiac_arrest_impact(self, calculator):
        """Cardiac arrest should increase risk."""
        base = calculator.calculate(make_input(outcome="one_year_death"))
        with_arrest = calculator.calculate(
            make_input(cardiac_arrest=True, outcome="one_year_death")
        )
        assert risk(with_arrest, ONE_YEAR) > risk(base, ONE_YEAR)

    def test_killip_class_4_extreme(self, calculator):
        """Killip class 4 should produce high risk."""
        result = calculator.calculate({**KILLIP_4_EXTREME, "outcome": "one_year_death"})
        assert risk(result, ONE_YEAR) > 10
        assert_no_band(result, ONE_YEAR)


# ============================================================
# Test In-Hospital Death
# ============================================================

class TestInHospitalDeath:
    def test_typical_patient(self, calculator):
        result = calculator.calculate(make_input(outcome="in_hospital_death"))
        assert 0 < risk(result, IN_HOSPITAL) < 100
        assert_band(result, IN_HOSPITAL, "intermediate", IN_HOSPITAL_BANDS)

    def test_young_low_risk(self, calculator):
        result = calculator.calculate({**YOUNG_35, "outcome": "in_hospital_death"})
        assert risk(result, IN_HOSPITAL) < 2
        assert_band(result, IN_HOSPITAL, "low", IN_HOSPITAL_BANDS)

    def test_elderly_high_risk(self, calculator):
        result = calculator.calculate({**ELDERLY_KILLIP_4, "outcome": "in_hospital_death"})
        assert risk(result, IN_HOSPITAL) > 5
        assert_band(result, IN_HOSPITAL, "high", IN_HOSPITAL_BANDS)

    def test_substituted_form(self, calculator):
        result = calculator.calculate({**SUBSTITUTED_CLEAN, "outcome": "in_hospital_death"})
        assert risk(result, IN_HOSPITAL) > 0

    def test_the_ladder_is_stated_on_the_two_decimal_grid(self, calculator):
        """`>3%` becomes `at_least=3.01`, so a reported 3.00 stays `intermediate`."""
        measure = get_measure(calculator.calculate(make_input()), IN_HOSPITAL)
        assert measure.band_scale == ["low", "intermediate", "high"]
        assert measure.band_thresholds == IN_HOSPITAL_BANDS
        assert measure.horizon == "in_hospital"
        assert measure.unit == "percent"
        assert measure.direction == "higher_is_worse"


# ============================================================
# Test 6-Month Death
# ============================================================

class TestSixMonthDeath:
    def test_typical_patient(self, calculator):
        result = calculator.calculate(make_input(outcome="six_month_death"))
        assert 0 < risk(result, SIX_MONTH) < 100
        assert_band(result, SIX_MONTH, "intermediate", SIX_MONTH_BANDS)

    def test_young_low_risk(self, calculator):
        result = calculator.calculate({**YOUNG_35, "outcome": "six_month_death"})
        assert risk(result, SIX_MONTH) < 3
        assert_band(result, SIX_MONTH, "low", SIX_MONTH_BANDS)

    def test_elderly_high_risk(self, calculator):
        result = calculator.calculate({**ELDERLY_KILLIP_4, "outcome": "six_month_death"})
        assert risk(result, SIX_MONTH) > 10
        assert_band(result, SIX_MONTH, "high", SIX_MONTH_BANDS)

    def test_the_horizon_is_six_months(self, calculator):
        """design §5.3: a month count below a year is canonical as written."""
        measure = get_measure(calculator.calculate(make_input()), SIX_MONTH)
        assert measure.horizon == "6m"
        assert measure.band_scale == ["low", "intermediate", "high"]
        assert measure.band_thresholds == SIX_MONTH_BANDS


# ============================================================
# Test 3-Year Death
# ============================================================

class TestThreeYearDeath:
    def test_typical_patient(self, calculator):
        result = calculator.calculate(make_input(outcome="three_year_death"))
        assert 0 < risk(result, THREE_YEAR) < 100
        assert_no_band(result, THREE_YEAR)

    def test_young_low_risk(self, calculator):
        result = calculator.calculate({**YOUNG_35, "outcome": "three_year_death"})
        assert risk(result, THREE_YEAR) < 5
        assert_no_band(result, THREE_YEAR)

    def test_elderly_high_risk(self, calculator):
        result = calculator.calculate({**ELDERLY_KILLIP_4, "outcome": "three_year_death"})
        assert risk(result, THREE_YEAR) > 15
        assert_no_band(result, THREE_YEAR)

    def test_substituted_form(self, calculator):
        result = calculator.calculate({**SUBSTITUTED_CLEAN, "outcome": "three_year_death"})
        assert risk(result, THREE_YEAR) > 0


# ============================================================
# Test 1-Year Death or MI
# ============================================================

class TestOneYearDeathOrMI:
    def test_typical_patient(self, calculator):
        result = calculator.calculate(make_input(outcome="one_year_death_or_mi"))
        assert 0 < risk(result, DEATH_OR_MI) < 100
        assert_no_band(result, DEATH_OR_MI)

    def test_death_or_mi_higher_than_death_only(self, calculator):
        """Death/MI combined should be higher than death only."""
        result = calculator.calculate(make_input())
        assert risk(result, DEATH_OR_MI) > risk(result, ONE_YEAR)

    def test_substituted_form(self, calculator):
        result = calculator.calculate(
            {**SUBSTITUTED_CLEAN, "outcome": "one_year_death_or_mi"}
        )
        assert risk(result, DEATH_OR_MI) > 0


# ============================================================
# Bands: the declared ladders reproduce the old thresholds exactly
# ============================================================

def legacy_band(outcome: str, value: float) -> str | None:
    """The band `_get_risk_level` assigned pre-migration, transcribed verbatim.

    `_RISK_LEVEL_THRESHOLDS` was `in_hospital_death: (1.0, 3.0)` and
    `six_month_death: (3.0, 8.0)`, applied as `score < low -> low`,
    `score <= high -> intermediate`, else `high`; every other outcome returned
    the `"Not applicable"` sentinel. As an oracle it pins one thing only: the
    declared ladder floors equal those thresholds on this measure's 2 dp grid.
    It is fed `measure.value`, which the base has already rounded, so it cannot
    detect round-then-band movement in either direction. The evidence that no
    band moved for this module is the commit body's sweep against the
    pre-migration source, which rounded to 2 dp before calling `_get_risk_level`.
    """
    thresholds = {"in_hospital_death": (1.0, 3.0), "six_month_death": (3.0, 8.0)}
    if outcome not in thresholds:
        return None
    low, high = thresholds[outcome]
    if value < low:
        return "low"
    if value <= high:
        return "intermediate"
    return "high"


class TestBandParityWithTheOldThresholds:
    """The deleted banding rule, re-checked over a grid inside the suite.

    Not the commit body's sweep: this is the 648-patient grid from `_grid_inputs`
    asserting that the declared ladders agree with the deleted thresholds on the
    values the base publishes. `grace2` already rounded to 2 dp before banding
    pre-migration, so round-then-band (design §6.3.1) moves nothing for it — a
    fact measured against the pre-migration source, and the kind of claim only a
    sweep can settle.
    """

    @pytest.mark.parametrize("outcome", ALLOWED_OUTCOMES)
    def test_every_grid_value_keeps_its_old_band(self, calculator, outcome):
        key = HEADLINE_BY_OUTCOME[outcome]
        for data in GRID_INPUTS:
            measure = get_measure(calculator.calculate(data), key)
            assert measure.band == legacy_band(outcome, measure.value), data

    def test_the_three_unbanded_measures_are_never_banded(self, calculator):
        result = calculator.calculate(ELDERLY_KILLIP_4)
        for key in (ONE_YEAR, THREE_YEAR, DEATH_OR_MI):
            assert_no_band(result, key)

    def test_no_grid_value_is_outside_its_own_ladder(self, calculator):
        """The band always agrees with the number and thresholds in the payload."""
        for data in GRID_INPUTS:
            result = calculator.calculate(data)
            for key, thresholds in (
                (IN_HOSPITAL, IN_HOSPITAL_BANDS),
                (SIX_MONTH, SIX_MONTH_BANDS),
            ):
                measure = get_measure(result, key)
                assert measure.band_thresholds == thresholds
                rung = measure.band_scale.index(measure.band)
                floor = thresholds[rung - 1] if rung else None
                ceiling = thresholds[rung] if rung < len(thresholds) else None
                assert floor is None or measure.value >= floor
                assert ceiling is None or measure.value < ceiling


# ============================================================
# Disclosure: the factor and the cap design §19.1 defers
# ============================================================

class TestSixMonthDisclosure:
    """§9.3: `× 80/91` is an `applied_factor`, `>90 -> 92` is a `result_clamped`.

    Both are disclosed as-is. Design §19.1 keeps the decision open — the comment
    says "Cap at 92%" while the condition triggers at 90 — so these tests pin the
    current behaviour rather than endorse it.
    """

    def test_the_factor_is_disclosed_on_every_call(self, calculator):
        factors = [
            a
            for a in calculator.calculate(make_input()).assumptions
            if a.kind == "applied_factor"
        ]
        assert len(factors) == 1
        assert factors[0].field == SIX_MONTH
        assert "80/91" in factors[0].reason

    def test_the_factor_is_disclosed_even_when_six_month_is_not_selected(self, calculator):
        """All five measures come back, so the factor is never invisible (§5.2)."""
        result = calculator.calculate(make_input(outcome="one_year_death"))
        assert any(a.kind == "applied_factor" for a in result.assumptions)

    def test_the_cap_fires_above_ninety_and_is_disclosed(self, calculator):
        result = calculator.calculate(ELDERLY_KILLIP_4)
        assert_value(result, SIX_MONTH, 92.0)
        clamped = [
            a
            for a in result.assumptions
            if a.kind == "result_clamped" and a.field == SIX_MONTH
        ]
        assert len(clamped) == 1
        assert clamped[0].value == 92.0
        assert "90" in clamped[0].reason and "92" in clamped[0].reason

    def test_a_value_below_ninety_is_not_reported_as_clamped(self, calculator):
        result = calculator.calculate(make_input())
        assert_value(result, SIX_MONTH, 5.27)
        assert not [a for a in result.assumptions if a.kind == "result_clamped"]

    def test_the_cap_makes_six_month_read_below_one_year_for_the_same_patient(
        self, calculator
    ):
        """The visible oddity §19.1 has to settle: 92 is a cap, not a probability."""
        result = calculator.calculate(ELDERLY_KILLIP_4)
        assert_value(result, SIX_MONTH, 92.0)
        assert_value(result, ONE_YEAR, 100.0)

    def test_the_zero_floor_clamp_is_retained_but_unreachable(self, calculator):
        """`max(0.0, risk_percent)` survives; no reachable input needs it.

        Every GRACE 2.0 path is a logistic or a `1 - S(t)` survival complement, so
        no input in the validated domain produces a negative percent. The clamp
        stays because the arithmetic is untouched, and it discloses nothing
        because it never bites.
        """
        for data in GRID_INPUTS[:120]:
            result = calculator.calculate(data)
            for measure in result.scores:
                assert measure.value is not None and measure.value >= 0.0
            assert not [
                a
                for a in result.assumptions
                if a.kind == "result_clamped" and a.field != SIX_MONTH
            ]


# ============================================================
# No published categories for the three longer horizons (§6.1, §6.6)
# ============================================================

class TestNoPublishedCategories:
    def test_one_warning_names_all_three_unbanded_keys(self, calculator):
        """design §6.6: one warning per distinct reason, not one per measure."""
        warnings = [
            w
            for w in calculator.calculate(make_input()).warnings
            if w.code == "no_published_risk_categories"
        ]
        assert len(warnings) == 1
        message = warnings[0].message
        for key in (ONE_YEAR, THREE_YEAR, DEATH_OR_MI):
            assert key in message
        for key in (IN_HOSPITAL, SIX_MONTH):
            assert key not in message
        assert "Do not assign a risk category" in message

    def test_the_banded_measures_are_not_named_in_the_warning(self, calculator):
        result = calculator.calculate(ELDERLY_KILLIP_4)
        for warning in result.warnings:
            if warning.code == "no_published_risk_categories":
                assert IN_HOSPITAL not in warning.message
                assert SIX_MONTH not in warning.message

    def test_the_unbanded_measures_state_their_horizons(self, calculator):
        result = calculator.calculate(make_input())
        horizons = {
            key: get_measure(result, key).horizon
            for key in (ONE_YEAR, THREE_YEAR, DEATH_OR_MI)
        }
        assert horizons == {ONE_YEAR: "1y", THREE_YEAR: "3y", DEATH_OR_MI: "1y"}


# ============================================================
# Test Result Structure
# ============================================================

class TestResultStructure:
    def test_result_has_required_fields(self, calculator):
        result = calculator.calculate(make_input(outcome="in_hospital_death"))
        assert isinstance(result, RiskResult)
        measure = get_measure(result, IN_HOSPITAL)
        assert measure.value is not None
        assert measure.unit == "percent"
        assert measure.direction == "higher_is_worse"
        assert measure.band in ("low", "intermediate", "high")

    def test_result_non_negative(self, calculator):
        result = calculator.calculate({**YOUNG_LONG, "outcome": "one_year_death"})
        assert risk(result, ONE_YEAR) >= 0

    def test_no_pre_envelope_field_or_sentinel_survives(self, calculator):
        result = calculator.calculate(make_input())
        for retired in ("score", "score_type", "risk_level"):
            assert retired not in result.model_dump()
        dumped = result.model_dump_json()
        for sentinel in ("Not applicable", "Not available"):
            assert sentinel not in dumped

    def test_audit_is_empty_for_this_calculator(self, calculator):
        """design §18 decision 12: GRACE 2.0 has no per-item breakdown to carry."""
        assert calculator.calculate(make_input()).audit is None


# ============================================================
# Interpretation sentences (design §8.2)
# ============================================================

class TestInterpretation:
    def test_banded_measures_use_the_ladder_template(self, calculator):
        result = calculator.calculate(make_input())
        assert get_measure(result, IN_HOSPITAL).interpretation == (
            "In-hospital mortality: 1.43% — intermediate."
        )
        assert get_measure(result, SIX_MONTH).interpretation == (
            "6-month mortality: 5.27% — intermediate."
        )

    def test_unbanded_measures_use_the_no_categories_template(self, calculator):
        result = calculator.calculate(make_input())
        assert get_measure(result, ONE_YEAR).interpretation == (
            "1-year mortality: 4.96%. No published risk categories — do not categorise."
        )
        assert get_measure(result, DEATH_OR_MI).interpretation == (
            "1-year mortality or MI: 8.84%. No published risk categories "
            "— do not categorise."
        )


# ============================================================
# Test Calculator Metadata
# ============================================================

class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "grace2"

    def test_description(self, calculator):
        assert "GRACE" in calculator.description
        assert "ACS" in calculator.description

    def test_input_model(self, calculator):
        assert calculator.get_input_model() == Grace2Input

    def test_schema(self, calculator):
        schema = calculator.get_input_schema()
        assert "properties" in schema
        assert "outcome" in schema["properties"]

    def test_guideline_names_the_acs_episode(self, calculator):
        """Task 29 read `ehad191` end to end and resolved the audit §3 placement.

        No node in the episode publishes the GRACE 2 percentage categories these
        ladders band on, so `definition` stays the ungraded endorsement and `bands`
        states where the ladders come from (pinned below). The only numeric GRACE
        threshold in the guideline is a score, not a risk — "An early invasive
        strategy within 24 h should be considered in patients with at least one of
        the following high-risk criteria: ... GRACE risk score >140" — and its class
        in the 2023 column of `tbl_ehad191-T5` is **IIa, Level A**, not the I, A of
        the 2017/2020 column that table prints beside it. The repo had quoted the
        superseded class.
        """
        guideline = calculator.calculate(make_input()).guideline
        assert guideline.episode == "ehad191"
        assert guideline.recommendation.startswith(cites("tbl_ehad191-T5"))
        assert "Class IIa, Level A" in guideline.recommendation
        assert "GRACE risk score is >140" in guideline.recommendation
        assert "2023 column" in guideline.recommendation
        assert cites("fig_ehad191-f8") in guideline.recommendation
        assert guideline.definition.startswith(cites("chk_084_02_b3e5296c"))
        assert "recommended for risk assessment" in guideline.definition

    def test_guideline_bands_names_the_ladder_source(self, calculator):
        """Task 7: two `BandLadder` measures may not float without a stated source.

        Audit §4 called this the worst citation state in the corpus — the ladders
        exist, their provenance does not. The 2026-12-24 pass scanned every node of
        all 42 episodes for `GRACE` and found no mortality percentage category
        anywhere, so `bands` records the negative, attributes both ladders to the
        GRACE publications, and points at the one numeric GRACE rule the guideline
        does grade: the score, `>140`, not a band.
        """
        guideline = calculator.calculate(make_input()).guideline
        assert (
            "No node in the loaded corpus publishes GRACE 2.0 risk categories"
            in guideline.bands
        )
        assert cites("tbl_ehad191-T5") in guideline.bands
        assert cites("fig_ehad191-f8") in guideline.bands
        # A change table is only usable when its column is named (METHOD rule 6).
        assert "2023 column" in guideline.bands
        assert "Class IIa, Level A" in guideline.bands
        assert "GRACE risk score >140" in guideline.bands
        assert "GRACE 2.0 publications named in primary_publication" in guideline.bands
        assert "GRACE score >140" in guideline.bands
        assert (
            "the live Recommendation Table 4 rows never name the score"
            in guideline.bands
        )
        # GRACE 2.0's own paper, not the hosting page: the field is bibliographic,
        # and the site's terms live in `core/usage_terms.py`.
        assert "PMID 24561498" in guideline.primary_publication

    def test_description_carries_the_score_rule_no_measure_can_hold(self, calculator):
        """The >140 rule cannot be an action, so the calculator description says it.

        An `Action` hangs off an `at_least` floor on one of this calculator's
        measures, and the only graded GRACE rule is keyed to the GRACE points score
        — which these five measures are not. The rule has to be visible where a
        caller reads it: the calculator's own description.
        """
        description = calculator.description
        assert "early invasive strategy within 24 h" in description
        assert "GRACE risk score exceeds 140" in description
        assert "Class IIa, Level A" in description
