"""Tests for PREVENT 10-year base cardiovascular risk calculator (migrated to the result envelope).

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1). The pre-migration file pinned ranges rather than goldens — `0 <=
result.score <= 100` for each outcome, five distinct scores, and membership in a
band tuple — so those ranges and that distinctness are kept here, and the exact
numbers the old code produced for the same inputs are pinned alongside them
(`9.2`, `14.7`, `31.7`, …). The arithmetic in `_compute` is the arithmetic the
module ran before, so a mismatch below is a migration bug, not a test to update.

What changed is the shape of the result. One `score` for the selected outcome
becomes five measures — `total_cvd_risk_10y`, `ascvd_risk_10y`,
`heart_failure_risk_10y`, `chd_risk_10y`, `stroke_risk_10y` — because the model
already computed all five and discarded four (audit defect 3, design §5.2).
`outcome` now moves only the `headline` pointer.

The band change is a correction, not a regression: the deleted `_get_risk_level`
re-scaled its argument (`prob_pct = score * 100`) and compared the unrounded
probability, while every other calculator banded the published percentage. The
base bands each measure's own percentage value, stated on the 2 dp grid (design
§6.2, §6.3). The commit body's 322,560-input sweep measured the effect: zero value
mismatches and zero band-only moves, because this model rounds the probability to
3 dp before the percentage is taken, so the published value was already on the
grid it is banded on.

The four outcomes that returned the `"Not available"` sentinel are declared
`NoBandsPublished` and the base emits the design §6.6 standing warning for them;
the sentinel string itself is asserted absent (design §17.2(10)).
"""

from itertools import product

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.prevent_cvd_base10y import (
    PreventCvdBase10yCalculator,
    PreventCvdBase10yInput,
    PreventOutcome,
)
from cardioriskmcp.core.envelope import RiskResult, Variable
from tests.helpers.envelope import (
    cites,
    assert_band,
    assert_headline,
    assert_no_band,
    assert_value,
    get_measure,
)

# The five measure keys this calculator declares (plan Appendix A).
TOTAL_CVD = "total_cvd_risk_10y"
ASCVD = "ascvd_risk_10y"
HEART_FAILURE = "heart_failure_risk_10y"
CHD = "chd_risk_10y"
STROKE = "stroke_risk_10y"

MEASURE_KEYS = {TOTAL_CVD, ASCVD, HEART_FAILURE, CHD, STROKE}

# The four keys with no published risk categories.
UNBANDED_KEYS = (TOTAL_CVD, HEART_FAILURE, CHD, STROKE)

# The selector vocabulary, in the order the enum has always listed it.
ALLOWED_OUTCOMES = ("total_cvd", "ascvd", "heart_failure", "chd", "stroke")

# outcome selector -> the measure it points at (design §5.1: the headline only).
HEADLINE_BY_OUTCOME = {
    "total_cvd": TOTAL_CVD,
    "ascvd": ASCVD,
    "heart_failure": HEART_FAILURE,
    "chd": CHD,
    "stroke": STROKE,
}

# The PREVENT-ASCVD ladder, stated on this measure's 2 dp grid (plan Appendix A):
# `low` <3% / `borderline` 3-<5% / `intermediate` 5-<10% / `high` >=10%.
ASCVD_BANDS = [3.0, 5.0, 10.0]
ASCVD_SCALE = ["low", "borderline", "intermediate", "high"]

# Shared base input data for outcome tests (unchanged from the pre-migration file).
_BASE_INPUT = {
    "age": 50,
    "sex": "female",
    "sbp": 160,
    "bp_tx": True,
    "total_c": 200,
    "hdl_c": 45,
    "statin": False,
    "dm": True,
    "smoking": False,
    "egfr": 90,
    "bmi": 35,
}

# The male multi-factor patient `test_male_high_risk_scenario` pinned.
_MALE_HIGH_INPUT = {
    "age": 65,
    "sex": "male",
    "sbp": 170,
    "bp_tx": True,
    "total_c": 240,
    "hdl_c": 35,
    "statin": True,
    "dm": True,
    "smoking": True,
    "egfr": 55,
    "bmi": 32,
}

# The mmol/L patient `test_mmol_l_cholesterol_unit` pinned: the same patient as
# `_BASE_INPUT` stated in mmol/L (200 mg/dL / 38.67 = 5.17, 45 / 38.67 = 1.16).
_MMOL_INPUT = {
    "age": 50,
    "sex": "female",
    "sbp": 160,
    "bp_tx": True,
    "total_c": 5.17,
    "hdl_c": 1.16,
    "statin": False,
    "dm": True,
    "smoking": False,
    "egfr": 90,
    "bmi": 35,
    "chol_unit": "mmol/l",
}

# A low-risk patient: every ASCVD floor is clear of the value.
_LOW_INPUT = {
    "age": 35,
    "sex": "female",
    "sbp": 105,
    "bp_tx": False,
    "total_c": 170,
    "hdl_c": 65,
    "statin": False,
    "dm": False,
    "smoking": False,
    "egfr": 100,
    "bmi": 22,
}

# One patient per ASCVD floor, found by sweeping the model for inputs whose
# published `ascvd_risk_10y` value lands exactly on 3.0, 5.0 and 10.0.
_ON_BORDERLINE_FLOOR = {
    "age": 50,
    "sex": "male",
    "sbp": 110,
    "bp_tx": False,
    "total_c": 180,
    "hdl_c": 30,
    "statin": False,
    "dm": False,
    "smoking": False,
    "egfr": 45,
    "bmi": 22,
}
_ON_INTERMEDIATE_FLOOR = {
    "age": 50,
    "sex": "male",
    "sbp": 110,
    "bp_tx": False,
    "total_c": 240,
    "hdl_c": 60,
    "statin": False,
    "dm": False,
    "smoking": False,
    "egfr": 20,
    "bmi": 22,
}
_ON_HIGH_FLOOR = {
    "age": 60,
    "sex": "male",
    "sbp": 130,
    "bp_tx": False,
    "total_c": 240,
    "hdl_c": 60,
    "statin": False,
    "dm": False,
    "smoking": False,
    "egfr": 20,
    "bmi": 22,
}


def _grid_inputs() -> list[dict]:
    """A reproducible input grid: 3 ages x 2 sexes x 3 systolic BPs x 2 total
    cholesterols x 2 HDLs x 2 eGFRs x 2 BMIs x 16 treatment/risk-factor
    combinations = 4,608 patients.

    A tenth-scale version of the sweep in the commit body, small enough to run
    inside the suite.
    """
    inputs = []
    for age, sex, sbp, total_c, hdl_c, egfr, bmi, flags in product(
        (30, 50, 79),
        ("male", "female"),
        (90, 130, 180),
        (130, 240),
        (30, 60),
        (20, 90),
        (22, 35),
        product((False, True), repeat=4),
    ):
        bp_tx, statin, dm, smoking = flags
        inputs.append(
            {
                "age": age,
                "sex": sex,
                "sbp": sbp,
                "bp_tx": bp_tx,
                "total_c": total_c,
                "hdl_c": hdl_c,
                "statin": statin,
                "dm": dm,
                "smoking": smoking,
                "egfr": egfr,
                "bmi": bmi,
            }
        )
    return inputs


GRID_INPUTS = _grid_inputs()


@pytest.fixture
def calculator() -> PreventCvdBase10yCalculator:
    return PreventCvdBase10yCalculator()


def percent(result: RiskResult, key: str) -> float:
    """One measure's value, for the range assertions the old file made."""
    value = get_measure(result, key).value
    assert value is not None, f"{key} unexpectedly has no value"
    return value


def ledger_entry(result: RiskResult, field: str) -> Variable:
    """The ledger entry for `field`, or a failure listing the fields it has."""
    for variable in result.variables:
        if variable.field == field:
            return variable
    raise AssertionError(
        f"'{result.calculator_id}' has no ledger entry for '{field}'. "
        f"variables[] fields: {', '.join(v.field for v in result.variables)}"
    )


class TestInputModel:
    """Tests for the PreventCvdBase10yInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "age": 50,
            "sex": "female",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        result = PreventCvdBase10yInput.model_validate(data)
        assert result.age == 50
        assert result.sex == "female"
        assert result.sbp == 160
        assert result.bp_tx is True
        assert result.total_c == 200
        assert result.hdl_c == 45
        assert result.statin is False
        assert result.dm is True
        assert result.smoking is False
        assert result.egfr == 90
        assert result.bmi == 35

    def test_default_chol_unit(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        result = PreventCvdBase10yInput.model_validate(data)
        assert result.chol_unit == "mg/dl"

    def test_invalid_age_too_low(self):
        data = {
            "age": 29,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        with pytest.raises(ValidationError):
            PreventCvdBase10yInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = {
            "age": 80,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        with pytest.raises(ValidationError):
            PreventCvdBase10yInput.model_validate(data)

    def test_invalid_sbp_too_low(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 89,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        with pytest.raises(ValidationError):
            PreventCvdBase10yInput.model_validate(data)

    def test_invalid_sbp_too_high(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 181,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        }
        with pytest.raises(ValidationError):
            PreventCvdBase10yInput.model_validate(data)

    def test_invalid_egfr_too_low(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 14,
            "bmi": 35,
        }
        with pytest.raises(ValidationError):
            PreventCvdBase10yInput.model_validate(data)

    def test_invalid_bmi_too_low(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 18.4,
        }
        with pytest.raises(ValidationError):
            PreventCvdBase10yInput.model_validate(data)

    def test_invalid_bmi_too_high(self):
        data = {
            "age": 50,
            "sex": "male",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 40.0,
        }
        with pytest.raises(ValidationError):
            PreventCvdBase10yInput.model_validate(data)


class TestOutcomeField:
    """Tests for the PreventOutcome enum and input validation."""

    def test_default_outcome_is_total_cvd(self):
        """When outcome is not specified, it defaults to total_cvd."""
        result = PreventCvdBase10yInput.model_validate(_BASE_INPUT)
        assert result.outcome == PreventOutcome.TOTAL_CVD

    def test_each_outcome_value(self):
        """All 5 enum values are accepted."""
        for outcome in PreventOutcome:
            data = {**_BASE_INPUT, "outcome": outcome}
            result = PreventCvdBase10yInput.model_validate(data)
            assert result.outcome == outcome

    def test_outcome_string_value(self):
        """String outcome values are accepted."""
        for outcome in PreventOutcome:
            data = {**_BASE_INPUT, "outcome": outcome.value}
            result = PreventCvdBase10yInput.model_validate(data)
            assert result.outcome == outcome

    def test_outcome_case_insensitive(self):
        """Outcome values are case-insensitive."""
        data = {**_BASE_INPUT, "outcome": "ASCVD"}
        result = PreventCvdBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.ASCVD

        data = {**_BASE_INPUT, "outcome": "Stroke"}
        result = PreventCvdBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.STROKE

    def test_outcome_snake_case(self):
        """Snake case outcome values are accepted."""
        data = {**_BASE_INPUT, "outcome": "heart_failure"}
        result = PreventCvdBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.HEART_FAILURE

        data = {**_BASE_INPUT, "outcome": "total_cvd"}
        result = PreventCvdBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.TOTAL_CVD

    def test_outcome_hyphen_case(self):
        """Hyphen-separated outcome values are normalized to snake_case."""
        data = {**_BASE_INPUT, "outcome": "heart-failure"}
        result = PreventCvdBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.HEART_FAILURE

    def test_outcome_space_separated(self):
        """Space-separated outcome values are normalized to snake_case."""
        data = {**_BASE_INPUT, "outcome": "heart failure"}
        result = PreventCvdBase10yInput.model_validate(data)
        assert result.outcome == PreventOutcome.HEART_FAILURE

    def test_invalid_outcome_raises(self):
        """Invalid outcome values raise ValidationError."""
        data = {**_BASE_INPUT, "outcome": "diabetes"}
        with pytest.raises(ValidationError):
            PreventCvdBase10yInput.model_validate(data)

        data = {**_BASE_INPUT, "outcome": "all"}
        with pytest.raises(ValidationError):
            PreventCvdBase10yInput.model_validate(data)


class TestAllFiveOutcomesReturned:
    """The selector no longer filters data; it only chooses the headline (§5.2)."""

    def test_every_call_returns_all_five_measures(self, calculator):
        result = calculator.calculate(_BASE_INPUT)
        assert {measure.key for measure in result.scores} == MEASURE_KEYS
        assert len(result.scores) == 5

    @pytest.mark.parametrize("outcome", ALLOWED_OUTCOMES)
    def test_the_selector_moves_the_headline_and_nothing_else(
        self, calculator, outcome
    ):
        result = calculator.calculate({**_BASE_INPUT, "outcome": outcome})
        assert_headline(result, HEADLINE_BY_OUTCOME[outcome])
        assert {measure.key for measure in result.scores} == MEASURE_KEYS

    def test_the_default_outcome_makes_total_cvd_the_headline(self, calculator):
        result = calculator.calculate(_BASE_INPUT)
        assert_headline(result, TOTAL_CVD)

    @pytest.mark.parametrize(
        ("key", "expected"),
        [
            (TOTAL_CVD, 14.7),
            (ASCVD, 9.2),
            (HEART_FAILURE, 8.1),
            (CHD, 4.4),
            (STROKE, 5.4),
        ],
    )
    def test_the_base_patient_numbers(self, calculator, key, expected):
        """The five numbers `_BASE_INPUT` produces, now side by side.

        The pre-migration file pinned only `0 <= score <= 100` and "five distinct
        scores" for this patient; these goldens were read off the pre-migration
        module before it was rewritten, so they are the same numbers, not new ones.
        """
        assert_value(calculator.calculate(_BASE_INPUT), key, expected)


class TestCalculate:
    """The pre-migration `TestCalculate` cases, carried over onto the envelope."""

    def test_female_intermediate_risk_scenario(self, calculator):
        """Test case from the original Python reference code."""
        result = calculator.calculate({**_BASE_INPUT, "outcome": "ascvd"})

        assert isinstance(result, RiskResult)
        assert 0 <= percent(result, ASCVD) <= 100
        # The old assertion was `risk_level in ("low", "intermediate", "moderate",
        # "high")`; "moderate" is not a PREVENT category, so the exact band replaces
        # the membership test rather than restating it.
        assert_band(result, ASCVD, "intermediate", ASCVD_BANDS)

    def test_male_high_risk_scenario(self, calculator):
        """Test male with multiple risk factors."""
        result = calculator.calculate({**_MALE_HIGH_INPUT, "outcome": "ascvd"})

        assert 0 <= percent(result, ASCVD) <= 100
        assert_value(result, ASCVD, 31.7)
        assert_band(result, ASCVD, "high", ASCVD_BANDS)

    def test_ascvd_outcome(self, calculator):
        """ASCVD outcome returns a different score from total_cvd."""
        result = calculator.calculate(_BASE_INPUT)

        assert 0 <= percent(result, ASCVD) <= 100
        assert 0 <= percent(result, TOTAL_CVD) <= 100
        # ASCVD and total CVD should differ for this input
        assert percent(result, ASCVD) != percent(result, TOTAL_CVD)

    def test_stroke_outcome(self, calculator):
        """Stroke outcome returns a valid probability."""
        result = calculator.calculate({**_BASE_INPUT, "outcome": "stroke"})
        assert 0 <= percent(result, STROKE) <= 100
        assert_headline(result, STROKE)

    def test_heart_failure_outcome(self, calculator):
        """Heart failure outcome returns a valid probability."""
        result = calculator.calculate({**_BASE_INPUT, "outcome": "heart_failure"})
        assert 0 <= percent(result, HEART_FAILURE) <= 100
        assert_headline(result, HEART_FAILURE)

    def test_chd_outcome(self, calculator):
        """CHD outcome returns a valid probability."""
        result = calculator.calculate({**_BASE_INPUT, "outcome": "chd"})
        assert 0 <= percent(result, CHD) <= 100
        assert_headline(result, CHD)

    def test_all_outcomes_valid_range(self, calculator):
        """All outcomes return probabilities in [0, 100]."""
        result = calculator.calculate(_BASE_INPUT)
        for key in MEASURE_KEYS:
            assert 0 <= percent(result, key) <= 100, f"Value out of range for {key}"

    def test_all_outcomes_produce_different_scores(self, calculator):
        """Each outcome produces a distinct value (different equations)."""
        result = calculator.calculate(_BASE_INPUT)
        values = {key: percent(result, key) for key in MEASURE_KEYS}

        # All 5 values should be different (they use different coefficient sets)
        assert len(set(values.values())) == 5, f"Expected 5 distinct values, got: {values}"

    def test_mmol_l_cholesterol_unit(self, calculator):
        """Test with cholesterol in mmol/L units."""
        result = calculator.calculate(_MMOL_INPUT)

        assert 0 <= percent(result, ASCVD) <= 100
        # The same patient stated in mmol/L: the conversion is the only difference,
        # so every measure matches the mg/dL call.
        mgdl = calculator.calculate(_BASE_INPUT)
        for key in MEASURE_KEYS:
            assert percent(result, key) == percent(mgdl, key)


class TestAscvdBand:
    """`ascvd_risk_10y` is the only measure with published risk categories."""

    def test_the_ladder_is_stated_on_the_two_decimal_grid(self, calculator):
        result = calculator.calculate(_BASE_INPUT)
        measure = get_measure(result, ASCVD)
        assert measure.band_scale == ASCVD_SCALE
        assert measure.band_thresholds == ASCVD_BANDS
        assert measure.horizon == "10y"
        assert measure.unit == "percent"
        assert measure.direction == "higher_is_worse"

    def test_a_low_risk_patient_is_low(self, calculator):
        result = calculator.calculate(_LOW_INPUT)
        assert_value(result, ASCVD, 0.2)
        assert_band(result, ASCVD, "low", ASCVD_BANDS)

    @pytest.mark.parametrize(
        ("input_data", "value", "band"),
        [
            (_ON_BORDERLINE_FLOOR, 3.0, "borderline"),
            (_ON_INTERMEDIATE_FLOOR, 5.0, "intermediate"),
            (_ON_HIGH_FLOOR, 10.0, "high"),
        ],
    )
    def test_a_value_on_a_rung_floor_takes_that_rung(
        self, calculator, input_data, value, band
    ):
        """`at_least` is inclusive (design §6.3), as the deleted `>=` tests were."""
        result = calculator.calculate(input_data)
        assert_value(result, ASCVD, value)
        assert_band(result, ASCVD, band, ASCVD_BANDS)

    def test_the_other_four_measures_are_never_banded(self, calculator):
        for data in (_BASE_INPUT, _MALE_HIGH_INPUT, _LOW_INPUT):
            result = calculator.calculate(data)
            for key in UNBANDED_KEYS:
                assert_no_band(result, key)


def legacy_ascvd_band(value: float) -> str:
    """The band `_get_risk_level` assigned to ASCVD, transcribed verbatim.

    The deleted function compared `prob_pct = score * 100` — the probability
    rounded to 3 dp, re-scaled, not the published 2 dp percentage — against
    `>= 10.0` high, `>= 5.0` intermediate, `>= 3.0` borderline, else low; every
    other outcome returned the `"Not available"` sentinel. As an oracle fed
    `measure.value` it pins one thing only: the declared ladder floors equal those
    thresholds. It cannot detect a round-then-band move (design §6.3.1), because
    it is handed the rounded value; the evidence that nothing moved is the commit
    body's sweep against the pre-migration source.
    """
    if value >= 10.0:
        return "high"
    if value >= 5.0:
        return "intermediate"
    if value >= 3.0:
        return "borderline"
    return "low"


class TestBandParityWithTheOldThresholds:
    """The deleted banding rule, re-checked over a grid inside the suite."""

    def test_every_grid_value_keeps_its_old_band(self, calculator):
        for input_data in GRID_INPUTS:
            measure = get_measure(calculator.calculate(input_data), ASCVD)
            assert measure.band == legacy_ascvd_band(measure.value), input_data

    def test_no_grid_value_is_outside_its_own_ladder(self, calculator):
        """The band always agrees with the number and thresholds in the payload."""
        for input_data in GRID_INPUTS:
            measure = get_measure(calculator.calculate(input_data), ASCVD)
            assert measure.band_thresholds == ASCVD_BANDS
            rung = measure.band_scale.index(measure.band)
            floor = ASCVD_BANDS[rung - 1] if rung else None
            ceiling = ASCVD_BANDS[rung] if rung < len(ASCVD_BANDS) else None
            assert floor is None or measure.value >= floor
            assert ceiling is None or measure.value < ceiling


class TestNoPublishedCategories:
    """The four unbanded outcomes: null band triple plus the §6.6 warning."""

    def test_one_warning_names_all_four_unbanded_keys(self, calculator):
        """design §6.6: one warning per distinct reason, not one per measure."""
        warnings = [
            warning
            for warning in calculator.calculate(_BASE_INPUT).warnings
            if warning.code == "no_published_risk_categories"
        ]
        assert len(warnings) == 1
        message = warnings[0].message
        for key in UNBANDED_KEYS:
            assert key in message
        assert ASCVD not in message
        assert "Do not assign a risk category" in message

    def test_the_banded_measure_is_never_named_in_the_warning(self, calculator):
        for data in (_BASE_INPUT, _MALE_HIGH_INPUT, _LOW_INPUT):
            for warning in calculator.calculate(data).warnings:
                if warning.code == "no_published_risk_categories":
                    assert ASCVD not in warning.message

    def test_the_unbanded_measures_state_their_horizons(self, calculator):
        result = calculator.calculate(_BASE_INPUT)
        horizons = {key: get_measure(result, key).horizon for key in MEASURE_KEYS}
        assert horizons == dict.fromkeys(MEASURE_KEYS, "10y")


class TestDisclosure:
    """§9.3 + spec §6.3: the cholesterol scale is ledged, the `outcome` default recorded.

    The cholesterol assertions are ledger assertions now: `unit_interpreted` was
    retired because `variables[]` states the supply scale, the used scale and the
    factor for each of `total_c` and `hdl_c` per call (Ruling 9).
    """

    def test_total_c_is_ledged_in_mmol_l_when_chol_unit_defaults_to_mg_dl(self, calculator):
        result = calculator.calculate({**_BASE_INPUT, "total_c": 220})
        entry = ledger_entry(result, "total_c")

        assert entry.state == "supplied"
        assert entry.value == 220
        assert entry.unit == "mg/dL"
        assert entry.used_value == 5.689
        assert entry.used_unit == "mmol/L"
        assert "38.67" in entry.derivation

    def test_explicit_mg_dl_states_the_scale_without_claiming_a_default(self, calculator):
        """The mg/dL prose is true on every mg/dL path (design §4.3).

        The conversion branch keys on the selector's *value*, not on
        `model_fields_set`, so an explicit `"chol_unit": "mg/dl"` takes the same
        prose as an omitted one — and `_normalize_chol_unit` maps an unrecognised
        string to `mg/dl` too. Prose naming the selector's default would report a
        scale inferred on the caller's behalf for a scale they asked for by name.
        """
        result = calculator.calculate(
            {**_BASE_INPUT, "total_c": 220, "chol_unit": "mg/dl"}
        )
        entry = ledger_entry(result, "total_c")

        assert (entry.unit, entry.used_value, entry.used_unit) == (
            "mg/dL",
            5.689,
            "mmol/L",
        )
        assert "38.67" in entry.derivation
        assert "default" not in entry.derivation

    def test_total_c_is_ledged_unchanged_when_the_caller_states_mmol_l(self, calculator):
        result = calculator.calculate(
            {**_BASE_INPUT, "total_c": 5.7, "chol_unit": "mmol/l"}
        )
        entry = ledger_entry(result, "total_c")

        assert entry.state == "supplied"
        assert entry.value == 5.7
        assert entry.unit == "mmol/L"
        assert entry.used_value == 5.7
        assert entry.used_unit == "mmol/L"
        assert entry.derivation is None

    def test_the_unconverted_mmol_l_row_is_not_rounded(self, calculator):
        """A null `derivation` row repeats the validated value exactly (design §8.5
        rule 5, §4.2).

        The base rounds a derivation's `used_value` because §4.2 rounds *a converted
        quantity* and its prose states the factor. The mmol/L branch converts nothing
        and carries no prose, so rounding it would report `1.164` beside a validated
        `1.1645` with no stated reason — the changed number without a reason that
        §8.5 forbids. `total_c` is bounded only by `gt=0`, so 4 dp is a legal call.
        """
        result = calculator.calculate(
            {**_BASE_INPUT, "total_c": 1.1645, "chol_unit": "mmol/l"}
        )
        entry = ledger_entry(result, "total_c")

        assert entry.derivation is None
        assert entry.value == 1.1645
        assert entry.used_value == 1.1645

    def test_hdl_c_carries_its_own_conversion_entry(self, calculator):
        result = calculator.calculate({**_BASE_INPUT, "total_c": 220, "hdl_c": 45})
        entry = ledger_entry(result, "hdl_c")

        assert entry.state == "supplied"
        assert entry.value == 45
        assert entry.unit == "mg/dL"
        assert entry.used_value == 1.164
        assert entry.used_unit == "mmol/L"
        assert "38.67" in entry.derivation

    def test_the_unit_interpreted_assumption_is_gone(self, calculator):
        for data in (_BASE_INPUT, {**_BASE_INPUT, "chol_unit": "mmol/l"}):
            result = calculator.calculate(data)
            assert not [a for a in result.assumptions if a.kind == "unit_interpreted"]

    def test_the_defaulted_outcome_is_recorded(self, calculator):
        defaulted = [
            a
            for a in calculator.calculate(_BASE_INPUT).assumptions
            if a.kind == "defaulted_selector"
        ]
        assert len(defaulted) == 1
        assert defaulted[0].field == "outcome"
        assert defaulted[0].value == "total_cvd"

    def test_the_defaulted_outcome_assumption_and_the_ledger_row_agree(self, calculator):
        """Spec §3: the selector is disclosed twice, so the two must say one value.

        `outcome` keeps its result-level `defaulted_selector` Assumption and also
        gets a base-generated `defaulted` ledger row as an input the model
        defaulted. The split is deliberate; the value must not drift between them.
        """
        result = calculator.calculate(_BASE_INPUT)
        [assumption] = [
            a for a in result.assumptions if a.kind == "defaulted_selector"
        ]
        entry = ledger_entry(result, "outcome")

        assert assumption.field == "outcome"
        assert entry.state == "defaulted"
        assert assumption.value == entry.used_value

    @pytest.mark.parametrize("outcome", ALLOWED_OUTCOMES)
    def test_a_supplied_outcome_is_not_recorded_as_a_default(self, calculator, outcome):
        result = calculator.calculate({**_BASE_INPUT, "outcome": outcome})
        assert not [a for a in result.assumptions if a.kind == "defaulted_selector"]

    def test_no_ladder_selection_is_recorded(self, calculator):
        """design §6.4: each measure's ladder is fixed, so there is no bucket.

        `outcome` does not key a ladder — it keys the headline — so nothing here is
        a `ladder_selected` record.
        """
        result = calculator.calculate(_BASE_INPUT)
        assert not [a for a in result.assumptions if a.kind == "ladder_selected"]


class TestInterpretation:
    """One sentence per measure, from the design §8.2 templates."""

    def test_the_banded_measure_uses_the_ladder_template(self, calculator):
        result = calculator.calculate({**_BASE_INPUT, "outcome": "ascvd"})
        assert get_measure(result, ASCVD).interpretation == (
            "10-year risk of atherosclerotic cardiovascular disease: 9.2% — "
            "intermediate."
        )

    def test_the_unbanded_measures_use_the_no_categories_template(self, calculator):
        result = calculator.calculate(_BASE_INPUT)
        assert get_measure(result, TOTAL_CVD).interpretation == (
            "10-year risk of total cardiovascular disease: 14.7%. No published "
            "risk categories — do not categorise."
        )
        assert get_measure(result, HEART_FAILURE).interpretation == (
            "10-year risk of heart failure: 8.1%. No published risk categories "
            "— do not categorise."
        )


class TestResultStructure:
    def test_result_has_required_fields(self, calculator):
        result = calculator.calculate({**_BASE_INPUT, "outcome": "ascvd"})
        assert isinstance(result, RiskResult)
        measure = get_measure(result, ASCVD)
        assert measure.value is not None
        assert measure.unit == "percent"
        assert measure.direction == "higher_is_worse"
        assert measure.band in ASCVD_SCALE

    def test_result_non_negative(self, calculator):
        result = calculator.calculate(_LOW_INPUT)
        for key in MEASURE_KEYS:
            assert percent(result, key) >= 0

    def test_no_pre_envelope_field_or_sentinel_survives(self, calculator):
        result = calculator.calculate(_BASE_INPUT)
        for retired in ("score", "score_type", "risk_level"):
            assert retired not in result.model_dump()
        dumped = result.model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped

    def test_audit_is_empty_for_this_calculator(self, calculator):
        """design §18 decision 12: PREVENT has no per-item breakdown to carry."""
        assert calculator.calculate(_BASE_INPUT).audit is None


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "prevent_cvd_base10y"

    def test_description(self, calculator):
        assert "10-year" in calculator.description
        assert "ASCVD" in calculator.description

    def test_input_model(self, calculator):
        assert calculator.get_input_model() == PreventCvdBase10yInput

    def test_schema(self, calculator):
        schema = calculator.get_input_schema()
        assert "properties" in schema
        assert "outcome" in schema["properties"]
        assert "chol_unit" in schema["properties"]

    def test_guideline_has_no_esc_anchor(self, calculator):
        """PREVENT is an AHA/ACC model: audit §3 records episode `—`, and design
        §16 step 4 says a score with no corpus node gets `episode: null` plus a
        `primary_publication`. Task 29 runs that procedure over every calculator
        and records the PMID; the citation here is the one this module's docstring
        has always carried.
        """
        guideline = calculator.calculate(_BASE_INPUT).guideline
        assert guideline.episode is None
        assert "PREVENT" in guideline.primary_publication

    def test_bands_say_the_ladder_has_no_corroborating_source(self, calculator):
        """Task 6: the one band scheme in the corpus nothing else corroborates.

        `ehag100` names a PREVENT score once - the AHA PREVENT-HF heart-failure
        model, a different instrument - so the citation in `bands` is a near-miss
        record, and the 3% / 5% / 10% rungs stay attributed to the AHA paper alone.
        """
        bands = calculator.calculate(_BASE_INPUT).guideline.bands
        assert "no corpus node corroborates this ladder" in bands
        assert cites("chk_024_01_5845df18") in bands
        assert "PREVENT-HF heart-failure model" in bands
        assert "AHA PREVENT publication alone" in bands

    def test_recommendation_calls_the_prevent_hf_mention_a_mention(self, calculator):
        rec = calculator.calculate(_BASE_INPUT).guideline.recommendation
        assert cites("chk_024_01_5845df18") in rec
        assert "a mention of a different PREVENT instrument, not an endorsement" in rec
        assert "no ESC guideline assigns this calculator a class" in rec
