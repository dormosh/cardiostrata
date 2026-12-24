"""Tests for CHA2DS2-VA score calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `stroke_risk_points` measure and the
risk group is its band on the Appendix A ladder `low`/None · `moderate`/1 ·
`high`/2. The old `score_type` assertion becomes the measure's own `unit`.

The ladder is checked against `published_band`, written from the published
prose (0 / 1 / >=2) rather than imported from the calculator, so a floor moved
by one point fails here even though the arithmetic is unchanged.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.cha2ds2_va import (
    STROKE_RISK_POINTS,
    Cha2ds2VaCalculator,
    Cha2ds2VaInput,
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
POINTS_KEY = "stroke_risk_points"

# Appendix A: `low`/None · `moderate`/1 · `high`/2, stated on this measure's
# integer grid (design §6.3).
POINTS_BANDS = [1.0, 2.0]


def _input(**overrides) -> dict:
    """A zero-point patient, with the six scored items overridden as needed."""
    data = {
        "congestive_heart_failure": False,
        "hypertension": False,
        "age": 50,
        "diabetes": False,
        "stroke_tia_thromboembolism": False,
        "vascular_disease": False,
    }
    data.update(overrides)
    return data


def published_band(score: int) -> str:
    """The CHA2DS2-VA strata as the 2024 AF guideline states them: 0 / 1 / >=2.

    The oracle the declared ladder is checked against, written from the
    published prose rather than from the module: the deleted `_get_risk_level`
    used to hold this comparison, and design §6.2 keeps band logic out of the
    calculator.
    """
    if score == 0:
        return "low"
    if score == 1:
        return "moderate"
    return "high"


# One input per reachable total, 0-8. The items are C 1, H 1, age 65-74 1 /
# >=75 2, D 1, S2 2, V 1, so every integer 0-8 is reachable and 8 is the ceiling.
INPUT_BY_SCORE = {
    0: _input(),
    1: _input(age=70),
    2: _input(age=80),
    3: _input(age=70, congestive_heart_failure=True, hypertension=True),
    4: _input(age=80, congestive_heart_failure=True, hypertension=True),
    5: _input(
        age=80,
        congestive_heart_failure=True,
        hypertension=True,
        diabetes=True,
    ),
    6: _input(
        age=80,
        congestive_heart_failure=True,
        hypertension=True,
        diabetes=True,
        vascular_disease=True,
    ),
    7: _input(
        age=70,
        congestive_heart_failure=True,
        hypertension=True,
        diabetes=True,
        stroke_tia_thromboembolism=True,
        vascular_disease=True,
    ),
    8: _input(
        age=80,
        congestive_heart_failure=True,
        hypertension=True,
        diabetes=True,
        stroke_tia_thromboembolism=True,
        vascular_disease=True,
    ),
}


class TestInputModel:
    """Tests for the Cha2ds2VaInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = Cha2ds2VaInput.model_validate(data)
        assert result.congestive_heart_failure is True
        assert result.hypertension is False
        assert result.age == 70

    def test_boolean_string_normalization(self):
        data = {
            "congestive_heart_failure": "yes",
            "hypertension": "no",
            "age": 80,
            "diabetes": "1",
            "stroke_tia_thromboembolism": "0",
            "vascular_disease": "true",
        }
        result = Cha2ds2VaInput.model_validate(data)
        assert result.congestive_heart_failure is True
        assert result.hypertension is False
        assert result.diabetes is True
        assert result.stroke_tia_thromboembolism is False
        assert result.vascular_disease is True

    def test_no_sex_field(self):
        """Test that sex is not a required field."""
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = Cha2ds2VaInput.model_validate(data)
        assert result.age == 70

    def test_invalid_age_too_low(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 10,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError):
            Cha2ds2VaInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 150,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError):
            Cha2ds2VaInput.model_validate(data)

    def test_missing_required_field_age(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError) as exc_info:
            Cha2ds2VaInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_invalid_boolean_string(self):
        data = {
            "congestive_heart_failure": "maybe",
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError):
            Cha2ds2VaInput.model_validate(data)


class TestCalculate:
    @pytest.fixture
    def calculator(self):
        return Cha2ds2VaCalculator()

    def test_zero_risk_factors(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 50,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_one_risk_factor_age_70(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 1)
        assert_band(result, POINTS_KEY, "moderate", POINTS_BANDS)

    def test_age_80(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 80,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_all_risk_factors(self, calculator):
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 80,
            "diabetes": True,
            "stroke_tia_thromboembolism": True,
            "vascular_disease": True,
        }
        result = calculator.calculate(input_data)
        # C=1, H=1, A2=2, D=1, S2=2, V=1 = 8
        assert_value(result, POINTS_KEY, 8)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_score_breakdown(self, calculator):
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        # C=1, H=1, A=1 = 3
        assert_value(result, POINTS_KEY, 3)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_sex_neutral_same_score_male(self, calculator):
        """Test that score is the same regardless of sex (using same clinical data)."""
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 60,
            "diabetes": True,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        # C=1, D=1 = 2
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_sex_neutral_same_score_female(self, calculator):
        """Test that score is the same regardless of sex (using same clinical data)."""
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 60,
            "diabetes": True,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        # C=1, D=1 = 2
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_unified_thresholds_low(self, calculator):
        """Score 0 → low risk (no anticoagulation)."""
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_unified_thresholds_moderate(self, calculator):
        """Score 1 → moderate risk (consider anticoagulation)."""
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 1)
        assert_band(result, POINTS_KEY, "moderate", POINTS_BANDS)

    def test_unified_thresholds_high(self, calculator):
        """Score >= 2 → high risk (start anticoagulation)."""
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_minimal_input_all_risk_factors_false(self, calculator):
        input_data = {
            "age": 70,
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 1)  # Age 65-74 = 1 point
        assert_band(result, POINTS_KEY, "moderate", POINTS_BANDS)

    def test_stroke_tia_two_points(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 50,
            "diabetes": False,
            "stroke_tia_thromboembolism": True,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)


class TestCalculatorMetadata:
    """Tests for Cha2ds2VaCalculator metadata."""

    @pytest.fixture
    def calculator(self):
        return Cha2ds2VaCalculator()

    def test_calculator_name(self, calculator):
        assert calculator.name == "cha2ds2_va"

    def test_calculator_description(self, calculator):
        assert "stroke risk" in calculator.description.lower()

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is Cha2ds2VaInput

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` is deleted, not shimmed (design §6.2)."""
        assert not hasattr(Cha2ds2VaCalculator, "_get_risk_level")
        assert not hasattr(Cha2ds2VaCalculator, "_calculate_from_validated")


class TestPublishedBandLadder:
    """The declared ladder must reproduce the guideline's 0 / 1 / >=2 strata.

    Checked against `published_band` over every reachable total, so a floor
    moved by one point fails here even though the arithmetic is unchanged.
    """

    @pytest.fixture
    def calculator(self):
        return Cha2ds2VaCalculator()

    @pytest.mark.parametrize("score", sorted(INPUT_BY_SCORE))
    def test_every_reachable_score_takes_the_published_band(self, calculator, score):
        result = calculator.calculate(INPUT_BY_SCORE[score])
        assert_value(result, POINTS_KEY, score)
        assert_band(result, POINTS_KEY, published_band(score), POINTS_BANDS)

    def test_ladder_is_stated_on_the_integer_grid_it_bands(self):
        """Precision 0 means the base rounds to whole points before banding.

        A floor between two integers would be unreachable and the generated
        boundary probes would step across it (design §6.3).
        """
        assert STROKE_RISK_POINTS.precision == 0
        floors = [
            band.at_least
            for band in STROKE_RISK_POINTS.bands.bands
            if band.at_least is not None
        ]
        assert floors == [1.0, 2.0]
        assert all(floor == round(floor) for floor in floors)


class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return Cha2ds2VaCalculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(INPUT_BY_SCORE[0]), RiskResult)

    def test_headline_is_the_points_measure(self, calculator):
        for score, params in INPUT_BY_SCORE.items():
            result = calculator.calculate(params)
            assert_headline(result, POINTS_KEY)
            assert get_measure(result, POINTS_KEY).value == score

    def test_one_measure_only(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [measure.key for measure in calculator.calculate(INPUT_BY_SCORE[2]).scores]
        assert keys == [POINTS_KEY]

    def test_measure_carries_its_own_unit_horizon_and_ladder(self, calculator):
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE[2]), POINTS_KEY)
        assert measure.label == STROKE_RISK_POINTS.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "not_time_indexed"
        assert measure.band_scale == ["low", "moderate", "high"]

    def test_interpretation_is_the_banded_template(self, calculator):
        """No proximity clause: on an integer ladder a value is either exactly on
        a closed edge (suppressed) or a whole point away from it (design §8.3).

        The action clause is present because Task 29's action pass declared the
        anticoagulation ladder: `tbl_ehae176-ILT6` states "A CHA2DS2-VA score of 1
        should be considered an indicator of elevated thromboembolic risk for
        decisions on initiating oral anticoagulation" (Class IIa, Level C).
        """
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE[1]), POINTS_KEY)
        assert measure.interpretation == (
            f"{measure.label}: 1.0 points — moderate. a score of 1 should be "
            "considered an indicator of elevated thromboembolic risk for decisions "
            "on initiating oral anticoagulation."
        )

    def test_the_two_published_thresholds_are_declared_as_actions(self, calculator):
        """Both action floors come from the same recommendations table (design §7)."""
        at_one = get_measure(calculator.calculate(INPUT_BY_SCORE[1]), POINTS_KEY)
        source = cites("tbl_ehae176-ILT6")
        assert [(a.at_least, a.source) for a in at_one.actions] == [(1, source)]
        at_two = get_measure(calculator.calculate(INPUT_BY_SCORE[2]), POINTS_KEY)
        # Copied as the table words it: the graded rows make the score an indicator
        # for the anticoagulation decision; the anticoagulation act itself is a
        # separate Class I, Level A row keyed to elevated risk, not to a total.
        assert [(a.at_least, a.action, a.source) for a in at_two.actions] == [
            (
                1,
                "a score of 1 should be considered an indicator of elevated "
                "thromboembolic risk for decisions on initiating oral anticoagulation",
                source,
            ),
            (
                2,
                "a score of 2 or more is recommended as an indicator of elevated "
                "thromboembolic risk for decisions on initiating oral anticoagulation",
                source,
            ),
        ]
        at_zero = get_measure(calculator.calculate(INPUT_BY_SCORE[0]), POINTS_KEY)
        assert at_zero.actions == []

    def test_no_assumptions_and_no_warnings_are_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or bucketed on this input model,
        and the measure is banded, so the base emits no standing warning."""
        result = calculator.calculate(INPUT_BY_SCORE[2])
        assert result.assumptions == []
        assert result.warnings == []

    def test_each_action_carries_the_grade_the_table_prints(self, calculator):
        """Recommendation Table 6 prints I / C at score >= 2 and IIa / C at score 1.

        The grade used to live only inside `guideline.recommendation` prose, where a
        consumer could not read it as data. It now travels on the action itself,
        copied from the two rows of Recommendation Table 6 that name the score:
        "A CHA2DS2-VA score of 2 or more is recommended as an indicator of elevated
        thromboembolic risk" (I, C) and "A CHA2DS2-VA score of 1 should be considered
        an indicator of elevated thromboembolic risk" (IIa, C).
        """
        at_one = get_measure(calculator.calculate(INPUT_BY_SCORE[1]), POINTS_KEY)
        assert [(a.at_least, a.clazz, a.level) for a in at_one.actions] == [
            (1, "IIa", "C")
        ]
        at_two = get_measure(calculator.calculate(INPUT_BY_SCORE[2]), POINTS_KEY)
        assert [(a.at_least, a.clazz, a.level) for a in at_two.actions] == [
            (1, "IIa", "C"),
            (2, "I", "C"),
        ]
