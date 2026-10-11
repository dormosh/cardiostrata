"""Tests for CHA2DS2-VASc score calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `stroke_risk_points` measure and the
risk group is its band. The old `score_type` assertion becomes the measure's own
`unit`.

This is the corpus's second context-keyed ladder (design §6.4) after `score2`:
`cha2ds2_vasc` selects on `sex`, so the same total can sit on two different
rungs. `TestSexSelectedLadder` pins the plan's requirement for this calculator —
the two different `band_thresholds` arrays for the same score — and the
`ladder_selected` record the base owes the caller for each bucket.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.cha2ds2_vasc import (
    STROKE_RISK_POINTS,
    Cha2ds2VascCalculator,
    Cha2ds2VascInput,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_value,
    get_measure,
)

# The one measure this calculator declares (design §13).
POINTS_KEY = "stroke_risk_points"

# Appendix A, ByInput `sex`: male `low`/None · `moderate`/1 · `high`/2; female
# `low`/None · `moderate`/2 · `high`/3. Stated on the integer grid this measure
# moves on (design §6.3).
MALE_BANDS = [1.0, 2.0]
FEMALE_BANDS = [2.0, 3.0]


def _input(**overrides) -> dict:
    """A 50-year-old man with no findings, with the seven scored items overridden."""
    data = {
        "congestive_heart_failure": False,
        "hypertension": False,
        "age": 50,
        "diabetes": False,
        "stroke_tia_thromboembolism": False,
        "vascular_disease": False,
        "sex": "male",
    }
    data.update(overrides)
    return data


def published_band(score: int, sex: str) -> str:
    """The CHA2DS2-VASc strata as the 2020 AF guideline states them.

    Male: 0 low, 1 moderate, >=2 high. Female: <=1 low (the sex criterion makes
    1 the floor), 2 moderate, >=3 high. Written from the published prose, not
    from the module: the deleted `_get_risk_level` used to hold this
    comparison, and design §6.2 keeps band logic out of the calculator.
    """
    if sex == "male":
        if score == 0:
            return "low"
        if score == 1:
            return "moderate"
        return "high"
    if score <= 1:
        return "low"
    if score == 2:
        return "moderate"
    return "high"


# One input per reachable total for each sex. The items are C 1, H 1, age 65-74
# 1 / >=75 2, D 1, S2 2, V 1, Sc (female) 1, so male reaches 0-8 and female 1-9.
_ALL_ITEMS = {
    "congestive_heart_failure": True,
    "hypertension": True,
    "diabetes": True,
    "stroke_tia_thromboembolism": True,
    "vascular_disease": True,
}

# The same five items without the two-point stroke criterion: 4 points.
_ITEMS_WITHOUT_STROKE = {
    "congestive_heart_failure": True,
    "hypertension": True,
    "diabetes": True,
    "vascular_disease": True,
}

INPUT_BY_SCORE = {
    "male": {
        0: _input(),
        1: _input(age=70),
        2: _input(age=80),
        3: _input(age=70, congestive_heart_failure=True, hypertension=True),
        4: _input(age=80, congestive_heart_failure=True, hypertension=True),
        5: _input(age=80, congestive_heart_failure=True, hypertension=True, diabetes=True),
        6: _input(age=80, **_ITEMS_WITHOUT_STROKE),
        7: _input(age=70, **_ALL_ITEMS),
        8: _input(age=80, **_ALL_ITEMS),
    },
    "female": {
        1: _input(sex="female"),
        2: _input(sex="female", congestive_heart_failure=True),
        3: _input(sex="female", age=80),
        4: _input(sex="female", age=70, congestive_heart_failure=True, hypertension=True),
        5: _input(sex="female", age=80, congestive_heart_failure=True, hypertension=True),
        6: _input(
            sex="female",
            age=80,
            congestive_heart_failure=True,
            hypertension=True,
            diabetes=True,
        ),
        7: _input(sex="female", age=80, **_ITEMS_WITHOUT_STROKE),
        8: _input(sex="female", age=70, **_ALL_ITEMS),
        9: _input(sex="female", age=80, **_ALL_ITEMS),
    },
}


class TestInputModel:
    """Tests for the Cha2ds2VascInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        result = Cha2ds2VascInput.model_validate(data)
        assert result.congestive_heart_failure is True
        assert result.hypertension is False
        assert result.age == 70
        assert result.sex == "male"

    def test_boolean_string_normalization(self):
        data = {
            "congestive_heart_failure": "yes",
            "hypertension": "no",
            "age": 80,
            "diabetes": "1",
            "stroke_tia_thromboembolism": "0",
            "vascular_disease": "true",
            "sex": "female",
        }
        result = Cha2ds2VascInput.model_validate(data)
        assert result.congestive_heart_failure is True
        assert result.hypertension is False
        assert result.diabetes is True
        assert result.stroke_tia_thromboembolism is False
        assert result.vascular_disease is True

    def test_invalid_age_too_low(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 10,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        with pytest.raises(ValidationError):
            Cha2ds2VascInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 150,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        with pytest.raises(ValidationError):
            Cha2ds2VascInput.model_validate(data)

    def test_missing_required_field_age(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        with pytest.raises(ValidationError) as exc_info:
            Cha2ds2VascInput.model_validate(data)
        # Check that 'age' is in the error details
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_missing_required_field_sex(self):
        data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError) as exc_info:
            Cha2ds2VascInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "sex" in field_errors

    def test_sex_normalization_male(self):
        """Test that 'm' is normalized to 'male'."""
        data = {
            "age": 70,
            "sex": "m",
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = Cha2ds2VascInput.model_validate(data)
        assert result.sex == "male"

    def test_sex_normalization_female(self):
        """Test that 'f' is normalized to 'female'."""
        data = {
            "age": 70,
            "sex": "f",
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = Cha2ds2VascInput.model_validate(data)
        assert result.sex == "female"

    def test_sex_case_insensitive(self):
        """Test that sex is case-insensitive."""
        data = {
            "age": 70,
            "sex": "MALE",
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = Cha2ds2VascInput.model_validate(data)
        assert result.sex == "male"

    def test_invalid_sex(self):
        """Test that invalid sex raises ValidationError."""
        data = {
            "age": 70,
            "sex": "other",
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        with pytest.raises(ValidationError):
            Cha2ds2VascInput.model_validate(data)

    def test_invalid_boolean_string(self):
        """Test that invalid boolean strings raise ValidationError."""
        data = {
            "congestive_heart_failure": "maybe",
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        with pytest.raises(ValidationError):
            Cha2ds2VascInput.model_validate(data)


class TestCalculate:
    @pytest.fixture
    def calculator(self):
        return Cha2ds2VascCalculator()

    def test_male_zero_risk_factors(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 50,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 0)
        assert_band(result, POINTS_KEY, "low", MALE_BANDS)

    def test_male_one_risk_factor_age_70(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 1)
        assert_band(result, POINTS_KEY, "moderate", MALE_BANDS)

    def test_male_age_80(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 80,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", MALE_BANDS)

    def test_female_age_80_all_risk_factors(self, calculator):
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 80,
            "diabetes": True,
            "stroke_tia_thromboembolism": True,
            "vascular_disease": True,
            "sex": "female",
        }
        result = calculator.calculate(input_data)
        # C=1, H=1, A2=2, D=1, S2=2, V=1, Sc=1 = 9
        assert_value(result, POINTS_KEY, 9)
        assert_band(result, POINTS_KEY, "high", FEMALE_BANDS)

    def test_female_score_1(self, calculator):
        input_data = {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "female",
        }
        result = calculator.calculate(input_data)
        # Sc=1
        assert_value(result, POINTS_KEY, 1)
        assert_band(result, POINTS_KEY, "low", FEMALE_BANDS)

    def test_female_score_2(self, calculator):
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "female",
        }
        result = calculator.calculate(input_data)
        # C=1, Sc=1 = 2
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "moderate", FEMALE_BANDS)

    def test_score_breakdown(self, calculator):
        input_data = {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        }
        result = calculator.calculate(input_data)
        # C=1, H=1, A=1 = 3
        assert_value(result, POINTS_KEY, 3)
        assert_band(result, POINTS_KEY, "high", MALE_BANDS)

    def test_minimal_input_all_risk_factors_false(self, calculator):
        """Test calculation with all risk factors explicitly set to False."""
        input_data = {
            "age": 70,
            "sex": "male",
            "congestive_heart_failure": False,
            "hypertension": False,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        }
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 1)  # Age 65-74 = 1 point
        assert_band(result, POINTS_KEY, "moderate", MALE_BANDS)


class TestCalculatorMetadata:
    """Tests for Cha2ds2VascCalculator metadata."""

    @pytest.fixture
    def calculator(self):
        return Cha2ds2VascCalculator()

    def test_calculator_name(self, calculator):
        assert calculator.name == "cha2ds2_vasc"

    def test_calculator_description(self, calculator):
        assert "stroke risk" in calculator.description.lower()

    def test_score_unit_is_points(self, calculator):
        assert calculator.score_unit == "points"

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is Cha2ds2VascInput

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` is deleted, not shimmed (design §6.2).

        The sex branch it held is now two declared ladders behind one `ByInput`,
        so the module keeps no comparison of its own.
        """
        assert not hasattr(Cha2ds2VascCalculator, "_get_risk_level")
        assert not hasattr(Cha2ds2VascCalculator, "_calculate_from_validated")


class TestSexSelectedLadder:
    """The plan's requirement for this calculator: two threshold arrays, one score.

    `ByInput(field="sex")` (design §6.4) means `band` alone cannot describe the
    result: a total of 2 is `high` for a man and `moderate` for a woman. The
    thresholds say which ladder resolved, and the `ladder_selected` record says
    which input field chose it.
    """

    @pytest.fixture
    def calculator(self):
        return Cha2ds2VascCalculator()

    @pytest.mark.parametrize("score", [1, 2, 3])
    def test_the_same_score_carries_different_thresholds_per_sex(self, calculator, score):
        male = calculator.calculate(INPUT_BY_SCORE["male"][score])
        female = calculator.calculate(INPUT_BY_SCORE["female"][score])
        assert_value(male, POINTS_KEY, score)
        assert_value(female, POINTS_KEY, score)
        assert get_measure(male, POINTS_KEY).band_thresholds == MALE_BANDS
        assert get_measure(female, POINTS_KEY).band_thresholds == FEMALE_BANDS
        assert get_measure(male, POINTS_KEY).band_thresholds != get_measure(
            female, POINTS_KEY
        ).band_thresholds

    def test_a_total_of_two_is_high_for_a_man_and_moderate_for_a_woman(self, calculator):
        """The discriminating case: same value, same key, different rung."""
        male = calculator.calculate(INPUT_BY_SCORE["male"][2])
        female = calculator.calculate(INPUT_BY_SCORE["female"][2])
        assert_band(male, POINTS_KEY, "high", MALE_BANDS)
        assert_band(female, POINTS_KEY, "moderate", FEMALE_BANDS)

    def test_a_total_of_one_is_moderate_for_a_man_and_low_for_a_woman(self, calculator):
        male = calculator.calculate(INPUT_BY_SCORE["male"][1])
        female = calculator.calculate(INPUT_BY_SCORE["female"][1])
        assert_band(male, POINTS_KEY, "moderate", MALE_BANDS)
        assert_band(female, POINTS_KEY, "low", FEMALE_BANDS)

    @pytest.mark.parametrize("sex", ["male", "female"])
    def test_the_bucket_is_recorded_as_ladder_selected(self, calculator, sex):
        """`ladder_selected`, never `defaulted_selector`: `sex` is required (design §9.1)."""
        result = calculator.calculate(INPUT_BY_SCORE[sex][2])
        assert len(result.assumptions) == 1
        assumption = result.assumptions[0]
        assert assumption.kind == "ladder_selected"
        assert assumption.field == "sex"
        assert assumption.value == sex
        assert assumption.reason == (
            f"band ladder for '{POINTS_KEY}' selected by bucket '{sex}' of input field 'sex'"
        )

    def test_both_ladders_are_declared_and_stated_on_the_integer_grid(self):
        """Precision 0 means the base rounds to whole points before banding.

        A floor between two integers would be unreachable and the generated
        boundary probes would step across it (design §6.3).
        """
        assert STROKE_RISK_POINTS.precision == 0
        assert STROKE_RISK_POINTS.bands.field == "sex"
        assert sorted(STROKE_RISK_POINTS.bands.ladders) == ["female", "male"]
        for ladder in STROKE_RISK_POINTS.bands.ladders.values():
            floors = [
                band.at_least for band in ladder.bands if band.at_least is not None
            ]
            assert all(floor == round(floor) for floor in floors)
        assert [
            band.at_least for band in STROKE_RISK_POINTS.bands.ladders["male"].bands
        ] == [None, 1.0, 2.0]
        assert [
            band.at_least for band in STROKE_RISK_POINTS.bands.ladders["female"].bands
        ] == [None, 2.0, 3.0]


class TestPublishedBandLadder:
    """The declared ladders must reproduce the guideline's strata for both sexes.

    Checked against `published_band`, written from the published prose rather
    than from the module, over every reachable total — male 0-8, female 1-9 — so
    a floor moved by one point fails here even though the arithmetic is
    unchanged.
    """

    @pytest.fixture
    def calculator(self):
        return Cha2ds2VascCalculator()

    @pytest.mark.parametrize(
        "sex,score",
        [
            (sex, score)
            for sex in sorted(INPUT_BY_SCORE)
            for score in sorted(INPUT_BY_SCORE[sex])
        ],
    )
    def test_every_reachable_score_takes_the_published_band(self, calculator, sex, score):
        result = calculator.calculate(INPUT_BY_SCORE[sex][score])
        assert_value(result, POINTS_KEY, score)
        thresholds = MALE_BANDS if sex == "male" else FEMALE_BANDS
        assert_band(result, POINTS_KEY, published_band(score, sex), thresholds)


class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return Cha2ds2VascCalculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(INPUT_BY_SCORE["male"][0]), RiskResult)

    def test_headline_is_the_points_measure(self, calculator):
        for sex, by_score in INPUT_BY_SCORE.items():
            for score, params in by_score.items():
                result = calculator.calculate(params)
                assert_headline(result, POINTS_KEY)
                assert get_measure(result, POINTS_KEY).value == score

    def test_one_measure_only(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [
            measure.key
            for measure in calculator.calculate(INPUT_BY_SCORE["female"][3]).scores
        ]
        assert keys == [POINTS_KEY]

    def test_measure_carries_its_own_unit_horizon_and_selected_ladder(self, calculator):
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE["female"][3]), POINTS_KEY)
        assert measure.label == STROKE_RISK_POINTS.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "not_time_indexed"
        assert measure.band_scale == ["low", "moderate", "high"]

    def test_interpretation_is_the_banded_template(self, calculator):
        """No proximity clause: on an integer ladder a value is either exactly on a
        closed edge (suppressed) or a whole point away from it (design §8.3)."""
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE["female"][3]), POINTS_KEY)
        assert measure.interpretation == f"{measure.label}: 3.0 points — high."

    def test_no_warnings_are_recorded(self, calculator):
        """The measure is banded under both ladders, so the base emits no standing
        warning, and nothing else is defaulted, imputed or capped."""
        result = calculator.calculate(INPUT_BY_SCORE["male"][2])
        assert result.warnings == []
