"""Tests for Simplified Pulmonary Embolism Severity Index (sPESI) calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `spesi_points` measure and the risk group
is its band on the Appendix A ladder `low`/None · `high`/1. The old `score_type`
assertion becomes the measure's own `unit`.

sPESI is a 30-day mortality score, so its measure carries `horizon="30d"` — the
guideline's own phrase, which design §5.3 refuses to coerce into `1m`. (The plan's
Task 20 prose said `not_time_indexed` for all six of its calculators; Appendix A,
spec §5.3 and the audit's "fixed (30-day)" row all say `30d`, and the parent ruled
in favour of `30d`.)
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.spesi import (
    SPESI_POINTS,
    SpesiCalculator,
    SpesiInput,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_value,
    get_measure,
)

# The one measure this calculator declares (design §13).
POINTS_KEY = "spesi_points"

# Appendix A: `low`/None · `high`/1, precision 0, on the integer grid the total
# moves on (design §6.3).
POINTS_BANDS = [1.0]


# The zero-point patient every pre-migration test started from.
_BASE = {
    "age": 55,
    "cancer_history": False,
    "chronic_cardiopulmonary_disease": False,
    "heart_rate": 80,
    "systolic_bp": 120,
    "oxygen_saturation": 98.0,
}


def _input(**overrides) -> dict:
    """The zero-point patient, with the six scored criteria overridden."""
    data = dict(_BASE)
    data.update(overrides)
    return data


def published_band(score: int) -> str:
    """The published sPESI rule: 0 is low risk, >0 is high risk.

    Written from the published prose rather than from the module: the deleted
    `_get_risk_level` used to hold this comparison, and design §6.2 keeps band
    logic out of the calculator.
    """
    return "low" if score == 0 else "high"


# One input per reachable total, 0-6: each of the six criteria is worth 1 point.
INPUT_BY_SCORE = {
    0: _input(),
    1: _input(cancer_history=True),
    2: _input(cancer_history=True, chronic_cardiopulmonary_disease=True),
    3: _input(
        cancer_history=True,
        chronic_cardiopulmonary_disease=True,
        heart_rate=120,
    ),
    4: _input(
        cancer_history=True,
        chronic_cardiopulmonary_disease=True,
        heart_rate=120,
        systolic_bp=85,
    ),
    5: _input(
        age=85,
        cancer_history=True,
        chronic_cardiopulmonary_disease=True,
        heart_rate=120,
        systolic_bp=85,
    ),
    6: _input(
        age=85,
        cancer_history=True,
        chronic_cardiopulmonary_disease=True,
        heart_rate=120,
        systolic_bp=85,
        oxygen_saturation=85.0,
    ),
}


class TestInputModel:
    """Tests for the SpesiInput Pydantic model directly."""

    def _valid_data(self, overrides=None):
        return _input(**(overrides or {}))

    def test_valid_input(self):
        result = SpesiInput.model_validate(self._valid_data())
        assert result.age == 55
        assert result.heart_rate == 80
        assert result.systolic_bp == 120

    def test_invalid_age_too_low(self):
        with pytest.raises(ValidationError):
            SpesiInput.model_validate(self._valid_data({"age": 10}))

    def test_invalid_age_too_high(self):
        with pytest.raises(ValidationError):
            SpesiInput.model_validate(self._valid_data({"age": 150}))

    def test_missing_required_field(self):
        data = self._valid_data()
        del data["age"]
        with pytest.raises(ValidationError) as exc_info:
            SpesiInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_invalid_heart_rate_too_low(self):
        with pytest.raises(ValidationError):
            SpesiInput.model_validate(self._valid_data({"heart_rate": 10}))

    def test_invalid_oxygen_saturation_above_100(self):
        with pytest.raises(ValidationError):
            SpesiInput.model_validate(self._valid_data({"oxygen_saturation": 101.0}))

    def test_invalid_systolic_bp_too_low(self):
        with pytest.raises(ValidationError):
            SpesiInput.model_validate(self._valid_data({"systolic_bp": 30}))

    def test_boolean_string_normalization(self):
        data = self._valid_data({
            "cancer_history": "1",
            "chronic_cardiopulmonary_disease": "true",
        })
        result = SpesiInput.model_validate(data)
        assert result.cancer_history is True
        assert result.chronic_cardiopulmonary_disease is True


class TestCalculate:
    @pytest.fixture
    def calculator(self):
        return SpesiCalculator()

    def _valid_data(self, overrides=None):
        return _input(**(overrides or {}))

    def test_young_patient_no_risk_factors(self, calculator):
        result = calculator.calculate(self._valid_data())
        assert_value(result, POINTS_KEY, 0.0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_all_criteria_met_score_six(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 85, "cancer_history": True, "chronic_cardiopulmonary_disease": True,
            "heart_rate": 120, "systolic_bp": 85, "oxygen_saturation": 85.0,
        }))
        assert_value(result, POINTS_KEY, 6.0)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_age_threshold_exactly_80(self, calculator):
        result = calculator.calculate(self._valid_data({"age": 80}))
        assert_value(result, POINTS_KEY, 0.0)

    def test_age_threshold_81(self, calculator):
        result = calculator.calculate(self._valid_data({"age": 81}))
        assert_value(result, POINTS_KEY, 1.0)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_heart_rate_at_threshold_110(self, calculator):
        result = calculator.calculate(self._valid_data({"heart_rate": 110}))
        assert_value(result, POINTS_KEY, 1.0)

    def test_heart_rate_below_threshold_109(self, calculator):
        result = calculator.calculate(self._valid_data({"heart_rate": 109}))
        assert_value(result, POINTS_KEY, 0.0)

    def test_systolic_bp_at_99(self, calculator):
        result = calculator.calculate(self._valid_data({"systolic_bp": 99}))
        assert_value(result, POINTS_KEY, 1.0)

    def test_systolic_bp_at_100(self, calculator):
        result = calculator.calculate(self._valid_data({"systolic_bp": 100}))
        assert_value(result, POINTS_KEY, 0.0)

    def test_oxygen_saturation_below_90(self, calculator):
        result = calculator.calculate(self._valid_data({"oxygen_saturation": 89.9}))
        assert_value(result, POINTS_KEY, 1.0)

    def test_oxygen_saturation_at_90(self, calculator):
        result = calculator.calculate(self._valid_data({"oxygen_saturation": 90.0}))
        assert_value(result, POINTS_KEY, 0.0)

    def test_cancer_history_only(self, calculator):
        result = calculator.calculate(self._valid_data({"cancer_history": True}))
        assert_value(result, POINTS_KEY, 1.0)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_chronic_cardiopulmonary_only(self, calculator):
        result = calculator.calculate(self._valid_data({"chronic_cardiopulmonary_disease": True}))
        assert_value(result, POINTS_KEY, 1.0)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)


class TestCalculatorMetadata:
    """Tests for SpesiCalculator metadata."""

    @pytest.fixture
    def calculator(self):
        return SpesiCalculator()

    def test_calculator_name(self, calculator):
        assert calculator.name == "spesi"

    def test_calculator_description(self, calculator):
        assert "pulmonary embolism" in calculator.description.lower()

    def test_score_unit_is_points(self, calculator):
        assert calculator.score_unit == "points"

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is SpesiInput

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` is deleted, not shimmed (design §6.2)."""
        assert not hasattr(SpesiCalculator, "_get_risk_level")
        assert not hasattr(SpesiCalculator, "_calculate_from_validated")


class TestPublishedBandLadder:
    """The declared ladder must reproduce the published 0 / >0 split.

    Checked against `published_band` over every reachable total, 0-6, so the
    single floor at 1 cannot drift.
    """

    @pytest.fixture
    def calculator(self):
        return SpesiCalculator()

    @pytest.mark.parametrize("score", sorted(INPUT_BY_SCORE))
    def test_every_reachable_score_takes_the_published_band(self, calculator, score):
        result = calculator.calculate(INPUT_BY_SCORE[score])
        assert_value(result, POINTS_KEY, float(score))
        assert_band(result, POINTS_KEY, published_band(score), POINTS_BANDS)

    def test_ladder_is_stated_on_the_integer_grid_it_bands(self):
        """Precision 0 means the base rounds to whole points before banding.

        A floor between two integers would be unreachable and the generated
        boundary probes would step across it (design §6.3).
        """
        assert SPESI_POINTS.precision == 0
        floors = [
            band.at_least for band in SPESI_POINTS.bands.bands if band.at_least is not None
        ]
        assert floors == [1.0]
        assert all(floor == round(floor) for floor in floors)


class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return SpesiCalculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(INPUT_BY_SCORE[0]), RiskResult)

    def test_headline_is_the_points_measure(self, calculator):
        for score, params in INPUT_BY_SCORE.items():
            result = calculator.calculate(params)
            assert_headline(result, POINTS_KEY)
            assert get_measure(result, POINTS_KEY).value == float(score)

    def test_one_measure_only(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [measure.key for measure in calculator.calculate(INPUT_BY_SCORE[1]).scores]
        assert keys == [POINTS_KEY]

    def test_measure_carries_its_own_unit_horizon_and_ladder(self, calculator):
        """`horizon` is `30d`, the guideline's own phrase (design §5.3).

        It is not coerced to `1m`, and it is not `not_time_indexed`: the 30-day
        timeframe is the whole meaning of the instrument.
        """
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE[1]), POINTS_KEY)
        assert measure.label == SPESI_POINTS.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "30d"
        assert measure.outcome == "all_cause_mortality"
        assert measure.band_scale == ["low", "high"]

    def test_interpretation_is_the_banded_template(self, calculator):
        """No proximity clause: a binary ladder has two unbounded bands (design §8.3)."""
        measure = get_measure(calculator.calculate(INPUT_BY_SCORE[1]), POINTS_KEY)
        assert measure.interpretation == f"{measure.label}: 1.0 points — high."

    def test_no_assumptions_and_no_warnings_are_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or bucketed, and the measure is
        banded, so the base emits no standing warning."""
        result = calculator.calculate(INPUT_BY_SCORE[6])
        assert result.assumptions == []
        assert result.warnings == []
