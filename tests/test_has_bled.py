"""Tests for HAS-BLED score calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `major_bleeding_points` measure and the
risk group is its band on the Appendix A ladder `low`/None · `moderate`/2 ·
`high`/3 · `very_high`/5. The old `score_type` assertion becomes the measure's own
`unit`, and the old `TestGetRiskLevel` calls become band assertions on real inputs
carrying the same expected rungs.

HAS-BLED is the one calculator in the corpus whose guideline standing reversed, so
this file exists partly to pin the disclosure of that reversal: the 2020 AF
guideline recommended a structured bleeding risk score (Class I, Level B) and the
2024 AF update says using a bleeding risk score to decide on starting or
withdrawing anticoagulation is not recommended (Class III, Level B). The score
still computes; what changed is what it may be used for, and design §9.2 puts that
in a warning rather than in control flow. `guideline.recommendation` carries both
citations with their classes, and `TestSupersededRecommendationWarning` pins the
standing `recommendation_superseded` warning that quotes the Class III.

The second disclosure this file pins is about the ladder itself (plan Task 6): no ESC
node prints the 2 / 3 / 5 floors, and the corpus's only numeric HAS-BLED statement
puts the low-risk cut at 2, not 1. `guideline.bands` names that statement, and
`TestBandLadderProvenance` pins the standing `scales_disagree` warning that says
which boundary belongs to which source.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.has_bled import (
    MAJOR_BLEEDING_POINTS,
    HasBledCalculator,
    HasBledInput,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    cites,
    assert_band,
    assert_headline,
    assert_value,
    assert_warning,
    get_measure,
)

# The one measure this calculator declares (design §13).
POINTS_KEY = "major_bleeding_points"

# Appendix A: `low`/None · `moderate`/2 · `high`/3 · `very_high`/5, precision 0,
# on the integer grid the total moves on (design §6.3).
POINTS_BANDS = [2.0, 3.0, 5.0]

# The nine scored items, in the order the module scores them.
_ITEMS = [
    "hypertension",
    "abnormal_renal_function",
    "abnormal_liver_function",
    "stroke",
    "bleeding_history",
    "labile_inr",
    "elderly",
    "drug_usage",
    "alcohol_usage",
]

# The 2024 AF recommendation that supersedes the 2020 one, as the guideline prints
# it. Spelled out here so the prose a caller is handed is under test and not merely
# echoed from the module.
_CLASS_III_QUOTE = (
    "Use of bleeding risk scores to decide on starting or withdrawing oral "
    "anticoagulation is not recommended in patients with AF to avoid "
    "under-use of anticoagulation."
)


def _input(**overrides) -> dict:
    """A zero-point patient, with the nine scored items overridden as needed."""
    data = {name: False for name in _ITEMS}
    data.update(overrides)
    return data


def _items(points: int) -> dict:
    """Any `points` of the nine HAS-BLED items set True; each is worth 1."""
    assert 0 <= points <= len(_ITEMS)
    return {name: True for name in _ITEMS[:points]}


def published_band(score: int) -> str:
    """The HAS-BLED strata as the source states them: <=1 / 2 / 3-4 / >=5.

    Written from the published prose rather than from the module: the deleted
    `_get_risk_level` used to hold this comparison, and design §6.2 keeps band
    logic out of the calculator.
    """
    if score <= 1:
        return "low"
    if score == 2:
        return "moderate"
    if score <= 4:
        return "high"
    return "very_high"


class TestInputModel:
    """Tests for the HasBledInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "hypertension": True,
            "abnormal_renal_function": False,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": True,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        result = HasBledInput.model_validate(data)
        assert result.hypertension is True
        assert result.abnormal_renal_function is False
        assert result.elderly is True

    def test_boolean_string_normalization(self):
        data = {
            "hypertension": "yes",
            "abnormal_renal_function": "no",
            "abnormal_liver_function": "1",
            "stroke": "0",
            "bleeding_history": "true",
            "labile_inr": "false",
            "elderly": "1",
            "drug_usage": "0",
            "alcohol_usage": "no",
        }
        result = HasBledInput.model_validate(data)
        assert result.hypertension is True
        assert result.abnormal_renal_function is False
        assert result.abnormal_liver_function is True
        assert result.stroke is False
        assert result.bleeding_history is True
        assert result.labile_inr is False
        assert result.elderly is True
        assert result.drug_usage is False
        assert result.alcohol_usage is False

    def test_missing_required_field(self):
        data = {
            "hypertension": True,
            "abnormal_renal_function": False,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": True,
            "drug_usage": False,
            # missing alcohol_usage
        }
        with pytest.raises(ValidationError) as exc_info:
            HasBledInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "alcohol_usage" in field_errors

    def test_invalid_boolean_string(self):
        data = {
            "hypertension": "maybe",
            "abnormal_renal_function": False,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        }
        with pytest.raises(ValidationError):
            HasBledInput.model_validate(data)


class TestCalculate:
    @pytest.fixture
    def calculator(self):
        return HasBledCalculator()

    def test_score_zero(self, calculator):
        input_data = _input()
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_score_one(self, calculator):
        input_data = _input(hypertension=True)
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 1)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_score_two(self, calculator):
        input_data = _input(hypertension=True, abnormal_renal_function=True)
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 2)
        assert_band(result, POINTS_KEY, "moderate", POINTS_BANDS)

    def test_score_three(self, calculator):
        input_data = _input(
            hypertension=True, abnormal_renal_function=True, abnormal_liver_function=True
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 3)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_score_four(self, calculator):
        input_data = _input(
            hypertension=True,
            abnormal_renal_function=True,
            abnormal_liver_function=True,
            stroke=True,
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 4)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_score_five(self, calculator):
        input_data = _input(
            hypertension=True,
            abnormal_renal_function=True,
            abnormal_liver_function=True,
            stroke=True,
            bleeding_history=True,
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 5)
        assert_band(result, POINTS_KEY, "very_high", POINTS_BANDS)

    def test_all_risk_factors(self, calculator):
        input_data = _input(**{name: True for name in _ITEMS})
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 9)
        assert_band(result, POINTS_KEY, "very_high", POINTS_BANDS)

    def test_score_six(self, calculator):
        input_data = _input(
            hypertension=True,
            abnormal_renal_function=True,
            abnormal_liver_function=True,
            stroke=True,
            bleeding_history=True,
            labile_inr=True,
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 6)
        assert_band(result, POINTS_KEY, "very_high", POINTS_BANDS)


class TestRiskLevelAtEachScore:
    """The rungs the pre-migration `_get_risk_level` was called with, unchanged.

    These were direct `_get_risk_level(0..9)` calls before the envelope; the band
    function is gone (design §6.2), so each expected rung is now pinned through a
    real input that reaches that total.
    """

    @pytest.fixture
    def calculator(self):
        return HasBledCalculator()

    @pytest.mark.parametrize("score", range(0, 10))
    def test_rung_at_each_reachable_total(self, calculator, score):
        result = calculator.calculate(_input(**_items(score)))
        assert_value(result, POINTS_KEY, score)
        assert_band(result, POINTS_KEY, published_band(score), POINTS_BANDS)


class TestCalculatorMetadata:
    """Tests for HasBledCalculator metadata."""

    @pytest.fixture
    def calculator(self):
        return HasBledCalculator()

    def test_calculator_name(self, calculator):
        assert calculator.name == "has_bled"

    def test_calculator_description(self, calculator):
        assert "major bleeding" in calculator.description.lower()

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is HasBledInput

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` is deleted, not shimmed (design §6.2)."""
        assert not hasattr(HasBledCalculator, "_get_risk_level")
        assert not hasattr(HasBledCalculator, "_calculate_from_validated")

    def test_guideline_carries_both_recommendations_with_their_classes(self, calculator):
        """One episode, two citations (plan Task 20 specifics).

        `episode` is a single anchor for the §16 node-id pass, so it names the
        current edition; the supersession story belongs to `recommendation`, which
        is free text and carries both classes side by side.
        """
        guideline = calculator.guideline
        assert guideline.episode == "ehae176"
        assert "ehaa612-T29 (Class I, Level B, 2020 AF)" in guideline.recommendation
        assert "ehae176-ILT12 (Class III, Level B, 2024 AF" in guideline.recommendation
        # The component table is named with the edition it belongs to: 2024 AF
        # prints no HAS-BLED component table of its own.
        assert "tbl_ehaa612-T10 (2020 AF" in guideline.definition


class TestBandLadderProvenance:
    """The declared ladder's floors are this module's, and the payload says so.

    Task 6 found no ESC node that prints 2 / 3 / 5 for HAS-BLED, and one that
    contradicts the low/moderate boundary: `ehaa612` Sec 10.1.2 calls "HAS-BLED
    0 - 2" low risk of bleeding, while this ladder calls 2 moderate. The rungs are
    kept because the corpus publishes no category ladder to put in their place, so
    the disclosure is `guideline.bands` plus a standing `scales_disagree` warning,
    never a silent category a caller reads as the guideline's own.
    """

    @pytest.fixture
    def calculator(self):
        return HasBledCalculator()

    def test_bands_names_the_numeric_statements_and_denies_the_category_ladder(
        self, calculator
    ):
        bands = calculator.guideline.bands
        assert "no ESC text gives a 2-point or 5-point band floor" in bands
        # The corpus statement that does exist, cited with the episode it lives in
        # so the cross-episode check can attribute it.
        assert "chk_052_03_c45101e7" in bands
        assert "ehaa612" in bands
        assert "chk_045_02_22634bdf" in bands
        # The `high` rung's 3 is ESC-printed - as a cut carrying no class, not as a
        # category ladder. An earlier reading of this citation ("the corpus's only
        # numeric HAS-BLED statement") denied that and was false.
        assert "chk_032_03_c9a81162" in bands and "ehx419" in bands
        assert "chk_125_03_c866eb74" in bands and "ehy339" in bands
        assert "'HAS-BLED 0 - 2' low risk of bleeding" in bands

    @pytest.mark.parametrize("score", [0, 1, 2, 3, 5, 9])
    def test_the_disagreement_is_standing_not_value_dependent(self, calculator, score):
        warnings = assert_warning(
            calculator.calculate(_input(**_items(score))), "scales_disagree"
        )
        assert len(warnings) == 1

    def test_the_message_names_both_ladders_both_sources_and_the_boundary(
        self, calculator
    ):
        message = assert_warning(
            calculator.calculate(_input(**_items(2))), "scales_disagree"
        )[0].message
        # This ladder, stated as its floors actually resolve: 3 is `high`, not
        # `moderate`, so no rung may claim the score twice.
        assert "0-1 low, 2 moderate, 3-4 high and >=5 very high" in message
        assert "2-3 moderate" not in message
        # The corpus's ladder, quoted and attributed by rendered name, not by id.
        assert cites("chk_052_03_c45101e7") in message
        assert "'HAS-BLED 0 - 2' low" in message
        # The boundary that differs, and which side of it disagrees.
        assert "the boundary that differs is 2" in message
        assert "'moderate' here and 'low risk' there" in message
        # The >=3 the corpus does print, marked as an ungraded cut.
        assert cites("chk_032_03_c9a81162") in message
        assert cites("chk_125_03_c866eb74") in message
        # The 2024 AF text that says the corpus has no ladder to substitute.
        assert cites("chk_045_02_22634bdf") in message
        assert "recommends no specific bleeding" in message
        # No raw id survives into what the caller is handed.
        assert "chk_" not in message


class TestPublishedBandLadder:
    """The declared ladder must reproduce the guideline's <=1 / 2 / 3-4 / >=5 rungs.

    Checked against `published_band` over every reachable total, 0-9, so a floor
    moved by one point fails here even though the arithmetic is unchanged.
    """

    @pytest.fixture
    def calculator(self):
        return HasBledCalculator()

    @pytest.mark.parametrize("score", range(0, 10))
    def test_every_reachable_score_takes_the_published_band(self, calculator, score):
        result = calculator.calculate(_input(**_items(score)))
        assert_value(result, POINTS_KEY, score)
        assert_band(result, POINTS_KEY, published_band(score), POINTS_BANDS)

    def test_ladder_is_stated_on_the_integer_grid_it_bands(self):
        """Precision 0 means the base rounds to whole points before banding.

        A floor between two integers would be unreachable and the generated
        boundary probes would step across it (design §6.3).
        """
        assert MAJOR_BLEEDING_POINTS.precision == 0
        floors = [
            band.at_least
            for band in MAJOR_BLEEDING_POINTS.bands.bands
            if band.at_least is not None
        ]
        assert floors == [2.0, 3.0, 5.0]
        assert all(floor == round(floor) for floor in floors)


class TestSupersededRecommendationWarning:
    """The standing disclosure that the guideline's own recommendation reversed.

    Not `guideline_gap`: the published source is not incomplete or ambiguous, the
    2024 edition supersedes the 2020 one. A consumer reading `Class I, Level B` in
    `guideline.recommendation` without this warning would act on a recommendation
    the current guideline withdraws (design §9.2, ADR-0002: guidance in warnings,
    never in control flow).
    """

    @pytest.fixture
    def calculator(self):
        return HasBledCalculator()

    @pytest.mark.parametrize("score", [0, 2, 5, 9])
    def test_the_warning_is_standing_not_value_dependent(self, calculator, score):
        warnings = assert_warning(calculator.calculate(_input(**_items(score))),
                                  "recommendation_superseded")
        assert len(warnings) == 1

    def test_the_message_quotes_the_class_iii_recommendation(self, calculator):
        warnings = assert_warning(
            calculator.calculate(_input(**_items(2))), "recommendation_superseded"
        )
        message = warnings[0].message
        assert _CLASS_III_QUOTE in message
        assert "Class III" in message
        assert "Class I" in message
        assert cites("ehaa612-T29") in message
        assert cites("ehae176-ILT12") in message

    def test_the_message_says_what_the_score_may_still_be_used_for(self, calculator):
        """The score still computes; only its use for OAC decisions is withdrawn."""
        warnings = assert_warning(
            calculator.calculate(_input(**_items(3))), "recommendation_superseded"
        )
        assert "modifiable" in warnings[0].message

    def test_only_the_two_standing_warnings_are_emitted(self, calculator):
        """The supersession and the band provenance, and nothing from the base.

        The measure declares a ladder, so the base emits no `§6.6`
        `no_published_risk_categories` warning; both disclosures here are
        written by this module and are standing, not value-dependent.
        """
        result = calculator.calculate(_input(**_items(4)))
        codes = [warning.code for warning in result.warnings]
        assert codes == ["scales_disagree", "recommendation_superseded"]


class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return HasBledCalculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(_input()), RiskResult)

    def test_headline_is_the_points_measure(self, calculator):
        for score in range(0, 10):
            result = calculator.calculate(_input(**_items(score)))
            assert_headline(result, POINTS_KEY)
            assert get_measure(result, POINTS_KEY).value == score

    def test_one_measure_only(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [measure.key for measure in calculator.calculate(_input()).scores]
        assert keys == [POINTS_KEY]

    def test_measure_carries_its_own_unit_horizon_and_ladder(self, calculator):
        measure = get_measure(calculator.calculate(_input(**_items(3))), POINTS_KEY)
        assert measure.label == MAJOR_BLEEDING_POINTS.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "not_time_indexed"
        assert measure.outcome == "major_bleeding"
        assert measure.band_scale == ["low", "moderate", "high", "very_high"]

    def test_interpretation_is_the_banded_template(self, calculator):
        """No proximity clause: on an integer ladder a value is either exactly on a
        closed edge (suppressed) or a whole point away from it (design §8.3)."""
        measure = get_measure(calculator.calculate(_input(**_items(4))), POINTS_KEY)
        assert measure.interpretation == f"{measure.label}: 4.0 points — high."

    def test_no_assumptions_are_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or bucketed on this input model."""
        assert calculator.calculate(_input(**_items(5))).assumptions == []
