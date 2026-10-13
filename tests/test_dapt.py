"""Tests for DAPT Score calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `dapt_points` measure and the risk group
is its band on the Appendix A ladder `low`/None · `high`/2. The old `score_type`
assertion becomes the measure's own `unit`.

The DAPT score is the corpus's only points total that can go negative: age >=75
subtracts 2 and age 65-74 subtracts 1, so a patient with no other feature scores
-2 or -1. The ladder's open bottom rung absorbs that — `low` is "no lower
bound", not "zero" — and the published rule is a single cut at 2, so the binary
ladder never emits a proximity clause (design §8.3).
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.dapt import (
    DAPT_POINTS,
    DaptCalculator,
    DaptInput,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_value,
    get_measure,
)

# The one measure this calculator declares (design §13).
POINTS_KEY = "dapt_points"

# Appendix A: `low`/None · `high`/2, precision 0, on the integer grid the total
# moves on (design §6.3).
POINTS_BANDS = [2.0]

# The age rungs and their point values, as the module scores them.
AGE_POINTS = {55: 0, 70: -1, 80: -2}


def _base_input(**overrides) -> dict:
    """Return a base valid input with optional overrides."""
    base = {
        "age": 55,
        "current_smoker": False,
        "diabetes": False,
        "mi_presentation": False,
        "prior_pci_or_mi": False,
        "paclitaxel_eluting_stent": False,
        "stent_diameter_lt_3mm": False,
        "chf_lvef_lt_30": False,
        "vein_graft_stent": False,
    }
    base.update(overrides)
    return base


def _features(points: int) -> dict:
    """Some combination of the eight DAPT features summing to exactly `points`.

    The weights are six 1-point features and two 2-point features, so every
    integer 0-10 is reachable; taking the 2-point features first keeps the
    construction mechanical.
    """
    remaining = points
    flags = {}
    for name, weight in (
        ("chf_lvef_lt_30", 2),
        ("vein_graft_stent", 2),
        ("current_smoker", 1),
        ("diabetes", 1),
        ("mi_presentation", 1),
        ("prior_pci_or_mi", 1),
        ("paclitaxel_eluting_stent", 1),
        ("stent_diameter_lt_3mm", 1),
    ):
        take = weight if remaining >= weight else 0
        flags[name] = bool(take)
        remaining -= take
    assert remaining == 0, f"{points} is not reachable from the DAPT feature weights"
    return flags


def published_band(score: int) -> str:
    """The DAPT score's published rule: >=2 favors prolonged DAPT, <2 does not.

    Written from the published prose rather than from the module: the deleted
    `_get_risk_level` used to hold this comparison, and design §6.2 keeps band
    logic out of the calculator.
    """
    return "high" if score >= 2 else "low"


# (age, feature points) pairs covering every reachable total, -2 through 10.
TOTALS = [
    (age, features)
    for age in sorted(AGE_POINTS)
    for features in range(0, 11)
]


class TestInputModel:
    """Tests for the DaptInput Pydantic model directly."""

    def test_valid_input(self):
        data = _base_input()
        result = DaptInput.model_validate(data)
        assert result.age == 55
        assert result.current_smoker is False

    def test_invalid_age_too_low(self):
        data = _base_input(age=10)
        with pytest.raises(ValidationError):
            DaptInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = _base_input(age=150)
        with pytest.raises(ValidationError):
            DaptInput.model_validate(data)

    def test_missing_required_field(self):
        data = _base_input()
        del data["age"]
        with pytest.raises(ValidationError) as exc_info:
            DaptInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors


class TestCalculate:
    @pytest.fixture
    def calculator(self):
        return DaptCalculator()

    def test_zero_score_all_false_young(self, calculator):
        """Age 55, all booleans False => score = 0 (low)."""
        input_data = _base_input(age=55)
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_age_80_negative_score(self, calculator):
        """Age 80, all booleans False => score = -2 (low)."""
        input_data = _base_input(age=80)
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, -2)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_age_70_negative_one(self, calculator):
        """Age 70, all booleans False => score = -1 (low)."""
        input_data = _base_input(age=70)
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, -1)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_single_positive_feature(self, calculator):
        """Age 55, smoker only => score = 1 (low)."""
        input_data = _base_input(current_smoker=True)
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 1)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_two_positive_features_high(self, calculator):
        """Age 55, smoker + diabetes => score = 2 (high)."""
        input_data = _base_input(current_smoker=True, diabetes=True)
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_chf_lvef_adds_2(self, calculator):
        """Age 55, CHF LVEF < 30% only => score = 2 (high)."""
        input_data = _base_input(chf_lvef_lt_30=True)
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_vein_graft_adds_2(self, calculator):
        """Age 55, vein graft only => score = 2 (high)."""
        input_data = _base_input(vein_graft_stent=True)
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_all_features_true(self, calculator):
        """Age 55, all booleans True => 0 + 1+1+1+1+1+1+2+2 = 10 (high)."""
        input_data = _base_input(
            current_smoker=True,
            diabetes=True,
            mi_presentation=True,
            prior_pci_or_mi=True,
            paclitaxel_eluting_stent=True,
            stent_diameter_lt_3mm=True,
            chf_lvef_lt_30=True,
            vein_graft_stent=True,
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 10)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_age_80_with_all_features(self, calculator):
        """Age 80 (-2) + all features (10) => score = 8 (high)."""
        input_data = _base_input(
            age=80,
            current_smoker=True,
            diabetes=True,
            mi_presentation=True,
            prior_pci_or_mi=True,
            paclitaxel_eluting_stent=True,
            stent_diameter_lt_3mm=True,
            chf_lvef_lt_30=True,
            vein_graft_stent=True,
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 8)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_age_80_no_features(self, calculator):
        """Age 80 (-2), no features => score = -2 (low)."""
        input_data = _base_input(age=80)
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, -2)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_score_exactly_two_is_high(self, calculator):
        """The published cut is >=2, so 2 itself is `high` (design §6.3)."""
        result = calculator.calculate(_base_input(age=70, **_features(3)))
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_score_one_is_low(self, calculator):
        """One below the cut stays `low`."""
        result = calculator.calculate(_base_input(age=70, **_features(2)))
        assert_value(result, POINTS_KEY, 1)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)


class TestCalculatorMetadata:
    """Tests for DaptCalculator metadata."""

    @pytest.fixture
    def calculator(self):
        return DaptCalculator()

    def test_calculator_name(self, calculator):
        assert calculator.name == "dapt"

    def test_calculator_description(self, calculator):
        assert "prolonged dual antiplatelet therapy" in calculator.description.lower()

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is DaptInput

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` is deleted, not shimmed (design §6.2)."""
        assert not hasattr(DaptCalculator, "_get_risk_level")
        assert not hasattr(DaptCalculator, "_calculate_from_validated")

    def test_chf_lvef_title_carries_its_threshold(self, calculator):
        """A boolean whose name is a cut-off keeps the cut-off in its title.

        `chf_lvef_lt_30` is a required boolean, so a `units` declaration is
        forbidden on it and the `title` is the only clinician-facing name its
        ledger row has. "Congestive heart failure with reduced ejection fraction"
        labels a measurement and hides the 30%, so every response ledged the
        finding without the threshold that defines it; spec §6.4's boolean
        exception (Ruling 8) puts the threshold in the title, as the field's own
        description words it.
        """
        title = DaptInput.model_fields["chf_lvef_lt_30"].title
        assert title == "Congestive heart failure with LVEF less than 30%"
        result = calculator.calculate(_base_input(age=55, chf_lvef_lt_30=True))
        row = next(v for v in result.variables if v.field == "chf_lvef_lt_30")
        assert row.label == title
        assert row.value is True


class TestPublishedBandLadder:
    """The declared ladder must reproduce the published rule: >=2 high, <2 low.

    Checked against `published_band` over every reachable total, -2 through 10,
    so a floor moved by one point fails here even though the arithmetic is
    unchanged.
    """

    @pytest.fixture
    def calculator(self):
        return DaptCalculator()

    @pytest.mark.parametrize("age,features", TOTALS)
    def test_every_reachable_total_takes_the_published_band(self, calculator, age, features):
        total = AGE_POINTS[age] + features
        result = calculator.calculate(_base_input(age=age, **_features(features)))
        assert_value(result, POINTS_KEY, total)
        assert_band(result, POINTS_KEY, published_band(total), POINTS_BANDS)

    def test_ladder_is_stated_on_the_integer_grid_it_bands(self):
        """Precision 0 means the base rounds to whole points before banding.

        A floor between two integers would be unreachable and the generated
        boundary probes would step across it (design §6.3).
        """
        assert DAPT_POINTS.precision == 0
        floors = [
            band.at_least for band in DAPT_POINTS.bands.bands if band.at_least is not None
        ]
        assert floors == [2.0]
        assert all(floor == round(floor) for floor in floors)


class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return DaptCalculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(_base_input()), RiskResult)

    def test_headline_is_the_points_measure(self, calculator):
        for age, features in TOTALS:
            result = calculator.calculate(_base_input(age=age, **_features(features)))
            assert_headline(result, POINTS_KEY)

    def test_one_measure_only(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [measure.key for measure in calculator.calculate(_base_input()).scores]
        assert keys == [POINTS_KEY]

    def test_measure_carries_its_own_unit_horizon_and_ladder(self, calculator):
        measure = get_measure(calculator.calculate(_base_input(age=80)), POINTS_KEY)
        assert measure.label == DAPT_POINTS.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "not_time_indexed"
        assert measure.band_scale == ["low", "high"]

    def test_a_negative_total_is_banded_low_and_interpreted(self, calculator):
        """The open bottom rung has no lower bound, so -2 is banded, not nulled."""
        measure = get_measure(calculator.calculate(_base_input(age=80)), POINTS_KEY)
        assert measure.value == -2
        assert measure.band == "low"
        assert measure.interpretation == f"{measure.label}: -2.0 points — low."

    def test_no_assumptions_and_no_warnings_are_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or bucketed, and the measure is
        banded, so the base emits no standing warning."""
        result = calculator.calculate(_base_input(age=80, **_features(10)))
        assert result.assumptions == []
        assert result.warnings == []
