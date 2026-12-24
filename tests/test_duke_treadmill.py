"""Tests for Duke Treadmill Score calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the score is the `duke_treadmill_score` measure and the risk
category is its band on the Appendix A ladder `high`/None · `moderate`/-10.0 ·
`low`/5.0. The old `score_type` assertion becomes the measure's own `unit`.

Duke is the corpus's only banded calculator with `direction: higher_is_better`,
and it is the reason `band_scale` is ordered by ascending **value** rather than by
severity (design §6.5): `band_scale` is `["high", "moderate", "low"]` and
`band_thresholds` is `[-10.0, 5.0]`, so `band_thresholds[i]` stays the inclusive
floor of `band_scale[i + 1]`. The direction is a structured field on the measure;
the interpretation says nothing about it, and the exact interpretation strings
pinned below are what keep it that way.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.duke_treadmill import (
    DUKE_LADDER,
    DUKE_TREADMILL_SCORE,
    DukeTreadmillCalculator,
    DukeTreadmillInput,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    assert_band,
    cites,
    assert_headline,
    assert_value,
    get_measure,
)

# The one measure this calculator declares (design §13).
SCORE_KEY = "duke_treadmill_score"

# Appendix A: two floors, stated on the 0.1 dp grid the reported value moves on.
SCORE_BANDS = [-10.0, 5.0]


def _input(exercise_time: float, max_st_depression: float, angina_index: int) -> dict:
    return {
        "exercise_time": exercise_time,
        "max_st_depression": max_st_depression,
        "angina_index": angina_index,
    }


def published_score(exercise_time: float, st_depression: float, angina_index: int) -> float:
    """The published Duke Treadmill arithmetic, written out independently.

    `exercise time - 5 x ST depression - 4 x angina index`, reported at 1 dp —
    the same expression the module holds, restated here so the parity grid below
    checks the arithmetic against the formula rather than against itself.
    """
    return round(
        exercise_time - (5 * st_depression) - (4 * angina_index), 1
    )


def published_band(score: float) -> str:
    """The published category: >= 5 low, -10 to 4 moderate, < -10 high.

    Written from the guideline's own wording (`tbl_ehae177-ILT14` prints
    "Duke Treadmill Score < -10" for high risk), not from the module: the deleted
    `_get_risk_level` held this comparison, and design §6.2 keeps band logic out
    of the calculator.
    """
    if score >= 5:
        return "low"
    if score >= -10:
        return "moderate"
    return "high"


# A parity grid spanning all three categories and both floors, including the
# fractional ST-depression values that make the 1 dp declaration matter.
GRID = [
    (time, st, index)
    for time in (0.0, 1.0, 2.5, 5.0, 7.5, 10.0, 12.5, 15.0)
    for st in (0.0, 0.5, 1.0, 2.0, 2.2, 3.0, 4.0)
    for index in (0, 1, 2)
]


class TestInputModel:
    """Tests for the DukeTreadmillInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "exercise_time": 10.0,
            "max_st_depression": 1.0,
            "angina_index": 0,
        }
        result = DukeTreadmillInput.model_validate(data)
        assert result.exercise_time == 10.0
        assert result.max_st_depression == 1.0
        assert result.angina_index == 0

    def test_invalid_angina_index(self):
        data = {
            "exercise_time": 10.0,
            "max_st_depression": 1.0,
            "angina_index": 3,
        }
        with pytest.raises(ValidationError):
            DukeTreadmillInput.model_validate(data)

    def test_negative_exercise_time(self):
        data = {
            "exercise_time": -1.0,
            "max_st_depression": 1.0,
            "angina_index": 0,
        }
        with pytest.raises(ValidationError):
            DukeTreadmillInput.model_validate(data)

    def test_negative_st_depression(self):
        data = {
            "exercise_time": 10.0,
            "max_st_depression": -1.0,
            "angina_index": 0,
        }
        with pytest.raises(ValidationError):
            DukeTreadmillInput.model_validate(data)

    def test_missing_required_field(self):
        data = {
            "exercise_time": 10.0,
            "max_st_depression": 1.0,
        }
        with pytest.raises(ValidationError) as exc_info:
            DukeTreadmillInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "angina_index" in field_errors


class TestCalculate:
    @pytest.fixture
    def calculator(self):
        return DukeTreadmillCalculator()

    def test_low_risk_score(self, calculator):
        """Exercise time 10, ST dep 0, angina 0 => score = 10 - 0 - 0 = 10 (low risk)."""
        result = calculator.calculate(_input(10.0, 0.0, 0))
        assert_value(result, SCORE_KEY, 10.0)
        assert_band(result, SCORE_KEY, "low", SCORE_BANDS)

    def test_moderate_risk_score(self, calculator):
        """Exercise time 5, ST dep 2, angina 0 => score = 5 - 10 - 0 = -5 (moderate risk)."""
        result = calculator.calculate(_input(5.0, 2.0, 0))
        assert_value(result, SCORE_KEY, -5.0)
        assert_band(result, SCORE_KEY, "moderate", SCORE_BANDS)

    def test_high_risk_score(self, calculator):
        """Exercise time 2, ST dep 3, angina 2 => score = 2 - 15 - 8 = -21 (high risk)."""
        result = calculator.calculate(_input(2.0, 3.0, 2))
        assert_value(result, SCORE_KEY, -21.0)
        assert_band(result, SCORE_KEY, "high", SCORE_BANDS)

    def test_boundary_low_moderate(self, calculator):
        """Score exactly 5 => low risk."""
        result = calculator.calculate(_input(5.0, 0.0, 0))
        assert_value(result, SCORE_KEY, 5.0)
        assert_band(result, SCORE_KEY, "low", SCORE_BANDS)

    def test_boundary_moderate_high(self, calculator):
        """Score exactly -10 => moderate risk."""
        result = calculator.calculate(_input(0.0, 2.0, 0))
        assert_value(result, SCORE_KEY, -10.0)
        assert_band(result, SCORE_KEY, "moderate", SCORE_BANDS)

    def test_score_just_below_boundary(self, calculator):
        """Raw -10.000000000000002 => reported -10.0, and `moderate`.

        The pre-migration docstring said "Score -10.5"; the arithmetic this input
        actually produces is what is pinned here, and it is the case that shows the
        base's round-then-band ordering is the one the module already used
        (design §6.3.1).
        """
        result = calculator.calculate(_input(1.0, 2.2, 0))
        assert_value(result, SCORE_KEY, -10.0)
        assert_band(result, SCORE_KEY, "moderate", SCORE_BANDS)

    def test_all_factors_present(self, calculator):
        """Exercise 7, ST dep 1.5, angina 1 => 7 - 7.5 - 4 = -4.5 (moderate)."""
        result = calculator.calculate(_input(7.0, 1.5, 1))
        assert_value(result, SCORE_KEY, -4.5)
        assert_band(result, SCORE_KEY, "moderate", SCORE_BANDS)


class TestCalculatorMetadata:
    """Tests for DukeTreadmillCalculator metadata."""

    @pytest.fixture
    def calculator(self):
        return DukeTreadmillCalculator()

    def test_calculator_name(self, calculator):
        assert calculator.name == "duke_treadmill"

    def test_calculator_description(self, calculator):
        assert "duke treadmill" in calculator.description.lower()
        assert "higher scores indicate lower risk" in calculator.description.lower()

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is DukeTreadmillInput

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` is deleted, not shimmed (design §6.2)."""
        assert not hasattr(DukeTreadmillCalculator, "_get_risk_level")
        assert not hasattr(DukeTreadmillCalculator, "_calculate_from_validated")


class TestPublishedBandLadder:
    """The declared ladder must reproduce the published three categories.

    Checked against `published_band` over the whole parity grid, so neither floor
    can drift, and checked on the grid the value is reported on (design §6.3).
    """

    @pytest.fixture
    def calculator(self):
        return DukeTreadmillCalculator()

    @pytest.mark.parametrize("case", GRID, ids=[str(case) for case in GRID])
    def test_every_grid_point_matches_the_published_formula_and_band(
        self, calculator, case
    ):
        time, st, index = case
        result = calculator.calculate(_input(time, st, index))
        expected = published_score(time, st, index)
        assert_value(result, SCORE_KEY, expected)
        assert_band(result, SCORE_KEY, published_band(expected), SCORE_BANDS)

    def test_the_grid_reaches_every_category_and_both_floors(self):
        """A grid that never crossed a floor would not pin it."""
        bands = {published_band(published_score(*case)) for case in GRID}
        assert bands == {"high", "moderate", "low"}
        floors = {
            band.at_least for band in DUKE_LADDER.bands if band.at_least is not None
        }
        assert {published_score(*case) for case in GRID} & floors == {-10.0, 5.0}

    def test_ladder_is_stated_on_the_one_decimal_grid_it_bands(self):
        """Precision 1 means the base rounds to 0.1 before banding.

        A floor finer than 0.1 could never be reached by a rounded value
        (design §6.3), and the published categories are whole numbers.
        """
        assert DUKE_TREADMILL_SCORE.precision == 1
        floors = [
            band.at_least for band in DUKE_LADDER.bands if band.at_least is not None
        ]
        assert floors == SCORE_BANDS
        assert all(round(floor, 1) == floor for floor in floors)

    def test_only_the_minus_ten_floor_is_attributed_to_esc(self, calculator):
        """`tbl_ehae177-ILT14` prints one Duke boundary; the other is external.

        ILT14 ("Recommendations for definition of high risk of adverse events")
        lists "exercise ECG: Duke Treadmill Score < -10" among the high-risk
        criteria at Class I, Level B. It says nothing about where moderate stops
        and low begins. The +5 split is the classic Hayes convention, so the bands
        citation must scope ILT14 to the -10 floor rather than let it cover the
        whole ladder.
        """
        bands = calculator.guideline.bands
        assert "tbl_ehae177-ILT14" in bands
        assert "-10" in bands
        assert "Hayes" in bands


class TestInvertedDirection:
    """Duke is the corpus's only banded `higher_is_better` calculator (design §5.5).

    `band_scale` is ordered by ascending value, not by severity, so the ladder
    reads `high`, `moderate`, `low` — against intuition, and the reason one
    mechanical invariant holds everywhere (design §6.5). The direction is carried
    by the structured field, never by prose.
    """

    @pytest.fixture
    def calculator(self):
        return DukeTreadmillCalculator()

    def test_band_scale_is_ascending_value_not_severity(self, calculator):
        measure = get_measure(calculator.calculate(_input(10.0, 0.0, 0)), SCORE_KEY)
        assert measure.band_scale == ["high", "moderate", "low"]
        assert measure.band_thresholds == [-10.0, 5.0]

    def test_direction_is_the_structured_field(self, calculator):
        measure = get_measure(calculator.calculate(_input(10.0, 0.0, 0)), SCORE_KEY)
        assert measure.direction == "higher_is_better"

    @pytest.mark.parametrize(
        "params,expected_band",
        [
            (_input(0.0, 2.0, 0), "moderate"),  # exactly -10.0
            (_input(5.0, 0.0, 0), "low"),       # exactly 5.0
        ],
    )
    def test_each_floor_is_inclusive(self, calculator, params, expected_band):
        """A value equal to `band_thresholds[i]` takes `band_scale[i + 1]` (design §6.3).

        Both floors are reachable exactly, so the generated boundary probes in the
        contract suite have a real call behind them here.
        """
        measure = get_measure(calculator.calculate(params), SCORE_KEY)
        assert measure.value in measure.band_thresholds
        assert measure.band == expected_band

    def test_a_higher_value_takes_the_lower_severity_rung(self, calculator):
        """Same patient, more exercise time: the band moves the other way."""
        worse = calculator.calculate(_input(2.0, 3.0, 2))
        better = calculator.calculate(_input(10.0, 0.0, 0))
        assert_value(worse, SCORE_KEY, -21.0)
        assert_value(better, SCORE_KEY, 10.0)
        assert_band(worse, SCORE_KEY, "high", SCORE_BANDS)
        assert_band(better, SCORE_KEY, "low", SCORE_BANDS)

    @pytest.mark.parametrize(
        "params,expected",
        [
            (_input(10.0, 0.0, 0), "Duke Treadmill Score: 10.0 points — low. individuals exercising >10 metabolic equivalents with a negative exercise ECG and a low-risk Duke Treadmill Score have a good prognosis with limited need for downstream testing and revascularization."),
            (_input(0.0, 2.0, 0), "Duke Treadmill Score: -10.0 points — moderate."),
            (_input(2.0, 3.0, 2), "Duke Treadmill Score: -21.0 points — high."),
        ],
    )
    def test_interpretation_carries_no_direction_clause(self, calculator, params, expected):
        """The sentence is band, value and label only (design §8.2).

        Nothing in it says which way is better, because `direction` already does
        and prose that restates a field can disagree with it.
        """
        measure = get_measure(calculator.calculate(params), SCORE_KEY)
        assert measure.interpretation == expected
        for wording in ("higher", "lower", "better", "worse"):
            assert wording not in measure.interpretation.lower()


class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return DukeTreadmillCalculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(_input(10.0, 0.0, 0)), RiskResult)

    def test_headline_is_the_score_measure(self, calculator):
        for case in [(10.0, 0.0, 0), (5.0, 2.0, 0), (2.0, 3.0, 2), (0.0, 2.0, 0)]:
            assert_headline(calculator.calculate(_input(*case)), SCORE_KEY)

    def test_one_measure_only(self, calculator):
        """Compared as a list of one: `scores[]` order carries no meaning (design §5.1)."""
        keys = [m.key for m in calculator.calculate(_input(5.0, 1.0, 1)).scores]
        assert keys == [SCORE_KEY]

    def test_measure_carries_its_own_unit_horizon_and_outcome(self, calculator):
        measure = get_measure(calculator.calculate(_input(5.0, 1.0, 1)), SCORE_KEY)
        assert measure.label == DUKE_TREADMILL_SCORE.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_better"
        assert measure.horizon == "not_time_indexed"
        assert measure.outcome == "cardiovascular_mortality"

    def test_the_low_rung_carries_the_one_published_action(self, calculator):
        """Task 29's action pass found one threshold-attached statement.

        `chk_021_03_6bfde87d`: "Individuals exercising >10 metabolic equivalents
        with a negative exercise ECG and a low-risk Duke Treadmill Score have a
        good prognosis with limited need for downstream testing and
        revascularization." Because Duke is inverted, the low-risk rung is the top
        of an ascending-value ladder, so this is expressible as an ordinary
        `at_least` rung. The high-risk side is not: `tbl_ehae177-ILT14` prints
        "Duke Treadmill Score < -10", a ceiling (design §7).
        """
        low = get_measure(calculator.calculate(_input(10.0, 0.0, 0)), SCORE_KEY)
        assert [(a.at_least, a.source) for a in low.actions] == [
            (5.0, cites("chk_021_03_6bfde87d"))
        ]
        moderate = get_measure(calculator.calculate(_input(0.0, 2.0, 0)), SCORE_KEY)
        assert moderate.actions == []
        high = get_measure(calculator.calculate(_input(0.0, 4.0, 2)), SCORE_KEY)
        assert high.actions == []

    def test_the_low_rung_action_reads_on_the_inverted_axis(self, calculator):
        """The +5 action is the *good-prognosis* sentence, not a revascularization one.

        Duke descends in severity as its value ascends, so an `at_least=5.0` rung
        fires for the best-prognosis group. `chk_021_03_6bfde87d` says that group
        "have a good prognosis with limited need for downstream testing and
        revascularization". ILT14's revascularization recommendation (Class I,
        Level A) is keyed to high risk, i.e. DTS < -10, and must not be attached to
        the top of an inverted ladder.
        """
        measure = get_measure(calculator.calculate(_input(10.0, 0.0, 0)), SCORE_KEY)
        # Copied with the sentence's two co-conditions: the guideline does not grant
        # this to a Duke total on its own.
        assert measure.actions[0].action == (
            "individuals exercising >10 metabolic equivalents with a negative "
            "exercise ECG and a low-risk Duke Treadmill Score have a good prognosis "
            "with limited need for downstream testing and revascularization"
        )
        assert measure.actions[0].clazz is None
        assert measure.actions[0].level is None

    def test_no_assumptions_and_no_warnings_are_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or bucketed, and the measure is
        banded, so the base emits no standing warning."""
        result = calculator.calculate(_input(10.0, 0.0, 0))
        assert result.assumptions == []
        assert result.warnings == []

    def test_audit_is_null(self, calculator):
        """No per-item breakdown exists: three inputs, one arithmetic step."""
        assert calculator.calculate(_input(10.0, 0.0, 0)).audit is None
