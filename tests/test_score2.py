"""Tests for SCORE2 coronary risk calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the arithmetic in `_compute` is byte-for-byte what the module did
before migration, so a mismatch here is a migration bug, not a test to update. The
exact `assert_value` pins record what the module produced before the envelope
landed, which is what makes "no computed value changes" checkable rather than
asserted in prose.

`score2` is the corpus's context-keyed ladder (design §6.4): the same value bands
differently at 49 and at 50, so every band assertion pins the thresholds as well as
the slug — `assert_band` cannot tell the two ladders apart otherwise.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.score2 import (
    CVD_10Y,
    Score2Calculator,
    Score2Input,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.resolution import select_actions
from tests.helpers.envelope import (
    cites,
    assert_band,
    assert_headline,
    assert_value,
    get_measure,
)

CVD_KEY = "cvd_risk_10y"
CVD_LABEL = "10-year risk of fatal and non-fatal atherothrombotic CVD"

# The two ladders of the `ByInput(field="age")` declaration (design §6.4).
UNDER_50_THRESHOLDS = [2.5, 7.5]
AGE_50_69_THRESHOLDS = [5.0, 10.0]


def patient(**overrides) -> dict:
    """The reference patient every test here starts from.

    A 50-year-old man, non-smoker, SBP 130, total cholesterol 5.5, HDL 1.3, in a
    moderate-risk region: the input the pre-envelope file already pinned, whose
    SCORE2 value is 3.7% on the 50-69 ladder.
    """
    data = {
        "age": 50,
        "sex": "male",
        "smoking": False,
        "sbp": 130,
        "total_cholesterol": 5.5,
        "hdl_cholesterol": 1.3,
        "region": "moderate",
    }
    data.update(overrides)
    return data


@pytest.fixture
def calculator():
    return Score2Calculator()


class TestInputModel:
    """Tests for the Score2Input Pydantic model directly."""

    def _valid_data(self, overrides=None):
        return patient(**(overrides or {}))

    def test_valid_input(self):
        result = Score2Input.model_validate(self._valid_data())
        assert result.age == 50
        assert result.sex == "male"
        assert result.smoking is False
        assert result.sbp == 130
        assert result.total_cholesterol == 5.5
        assert result.hdl_cholesterol == 1.3
        assert result.region == "moderate"

    def test_sex_normalization(self):
        result = Score2Input.model_validate(self._valid_data({"sex": "MALE"}))
        assert result.sex == "male"

        result = Score2Input.model_validate(self._valid_data({"sex": "Female"}))
        assert result.sex == "female"

    def test_invalid_sex(self):
        with pytest.raises(ValidationError):
            Score2Input.model_validate(self._valid_data({"sex": "other"}))

    def test_region_normalization(self):
        result = Score2Input.model_validate(self._valid_data({"region": "MODERATE"}))
        assert result.region == "moderate"

        result = Score2Input.model_validate(self._valid_data({"region": "Low"}))
        assert result.region == "low"

    def test_invalid_region(self):
        with pytest.raises(ValidationError):
            Score2Input.model_validate(self._valid_data({"region": "extreme"}))

    def test_age_too_low(self):
        with pytest.raises(ValidationError):
            Score2Input.model_validate(self._valid_data({"age": 39}))

    def test_age_too_high(self):
        with pytest.raises(ValidationError):
            Score2Input.model_validate(self._valid_data({"age": 70}))

    def test_age_boundary_min(self):
        result = Score2Input.model_validate(self._valid_data({"age": 40}))
        assert result.age == 40

    def test_age_boundary_max(self):
        result = Score2Input.model_validate(self._valid_data({"age": 69}))
        assert result.age == 69


class TestCalculate:
    """Tests for SCORE2 score calculation."""

    def _valid_data(self, overrides=None):
        return patient(**(overrides or {}))

    def test_male_moderate_risk_example(self, calculator):
        """Test the example from the Python reference implementation."""
        input_data = self._valid_data({
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
        })
        result = calculator.calculate(input_data)
        assert isinstance(result, RiskResult)
        assert_value(result, CVD_KEY, 8.11)
        assert_band(result, CVD_KEY, "high", AGE_50_69_THRESHOLDS)

    def test_female_low_risk(self, calculator):
        input_data = self._valid_data({
            "age": 45,
            "sex": "female",
            "smoking": False,
            "sbp": 120,
            "total_cholesterol": 5.0,
            "hdl_cholesterol": 1.5,
            "region": "low",
        })
        result = calculator.calculate(input_data)
        assert_value(result, CVD_KEY, 0.98)
        assert_band(result, CVD_KEY, "low_to_moderate", UNDER_50_THRESHOLDS)

    def test_male_high_risk(self, calculator):
        input_data = self._valid_data({
            "age": 65,
            "smoking": True,
            "sbp": 160,
            "total_cholesterol": 7.5,
            "hdl_cholesterol": 0.9,
            "region": "high",
        })
        result = calculator.calculate(input_data)
        assert_value(result, CVD_KEY, 29.89)
        assert_band(result, CVD_KEY, "very_high", AGE_50_69_THRESHOLDS)

    def test_risk_score_non_negative(self, calculator):
        result = calculator.calculate(self._valid_data())
        value = get_measure(result, CVD_KEY).value
        assert 0 <= value <= 100
        assert_value(result, CVD_KEY, 3.7)

    def test_all_regions(self, calculator):
        """Test all four regions produce valid scores."""
        recorded = {
            "low": 3.03,
            "moderate": 3.7,
            "high": 3.53,
            "very_high": 6.83,
        }
        for region, expected in recorded.items():
            result = calculator.calculate(self._valid_data({"region": region}))
            assert get_measure(result, CVD_KEY).value >= 0
            assert_value(result, CVD_KEY, expected)

    def test_smoking_increases_risk(self, calculator):
        non_smoker = self._valid_data()
        smoker = self._valid_data({"smoking": True})
        assert (
            get_measure(calculator.calculate(smoker), CVD_KEY).value
            > get_measure(calculator.calculate(non_smoker), CVD_KEY).value
        )

    def test_higher_age_increases_risk(self, calculator):
        young = self._valid_data({"age": 45})
        older = self._valid_data({"age": 65})
        assert (
            get_measure(calculator.calculate(older), CVD_KEY).value
            >= get_measure(calculator.calculate(young), CVD_KEY).value
        )

    def test_higher_sbp_increases_risk(self, calculator):
        low = self._valid_data({"sbp": 120})
        high = self._valid_data({"sbp": 160})
        assert (
            get_measure(calculator.calculate(high), CVD_KEY).value
            >= get_measure(calculator.calculate(low), CVD_KEY).value
        )

    def test_higher_hdl_decreases_risk(self, calculator):
        low_hdl = self._valid_data({"hdl_cholesterol": 0.9})
        high_hdl = self._valid_data({"hdl_cholesterol": 1.8})
        assert (
            get_measure(calculator.calculate(high_hdl), CVD_KEY).value
            <= get_measure(calculator.calculate(low_hdl), CVD_KEY).value
        )

    def test_boundary_age_40(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 40, "sbp": 120, "total_cholesterol": 5.0, "region": "low",
        }))
        assert_value(result, CVD_KEY, 1.37)
        assert get_measure(result, CVD_KEY).value >= 0

    def test_boundary_age_69(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 69, "sbp": 120, "total_cholesterol": 5.0, "region": "low",
        }))
        assert_value(result, CVD_KEY, 7.6)
        assert_band(result, CVD_KEY, "high", AGE_50_69_THRESHOLDS)
        assert get_measure(result, CVD_KEY).value >= 0


class TestEnvelopeShape:
    """What the result contract adds on top of the number (design §4, §5.1, §6.4)."""

    def _valid_data(self, overrides=None):
        return patient(**(overrides or {}))

    def test_headline_names_the_cvd_measure(self, calculator):
        assert_headline(calculator.calculate(self._valid_data()), CVD_KEY)

    def test_measure_carries_its_own_unit_horizon_and_outcome(self, calculator):
        measure = get_measure(calculator.calculate(self._valid_data()), CVD_KEY)
        assert measure.label == CVD_LABEL
        assert measure.unit == "percent"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "10y"
        assert measure.outcome == "fatal_and_non_fatal_cvd"

    def test_under_50_ladder_is_selected_at_49(self, calculator):
        result = calculator.calculate(self._valid_data({"age": 49}))
        assert_value(result, CVD_KEY, 3.49)
        assert_band(result, CVD_KEY, "high", UNDER_50_THRESHOLDS)

    def test_age_50_69_ladder_is_selected_at_50(self, calculator):
        result = calculator.calculate(self._valid_data({"age": 50}))
        assert_value(result, CVD_KEY, 3.7)
        assert_band(result, CVD_KEY, "low_to_moderate", AGE_50_69_THRESHOLDS)

    def test_same_value_bands_differently_across_the_age_boundary(self, calculator):
        """The reason `assert_band` pins thresholds: the slug alone cannot show it.

        3.49 at 49 is `high`; 3.7 at 50 is `low_to_moderate`. The two ladders are
        the whole difference, and both calls report a `band` that is a valid slug
        in each (design §6.4).
        """
        at_49 = get_measure(calculator.calculate(self._valid_data({"age": 49})), CVD_KEY)
        at_50 = get_measure(calculator.calculate(self._valid_data({"age": 50})), CVD_KEY)
        assert at_49.band_thresholds == UNDER_50_THRESHOLDS
        assert at_50.band_thresholds == AGE_50_69_THRESHOLDS
        assert at_49.band == "high"
        assert at_50.band == "low_to_moderate"

    def test_ladder_selection_is_recorded_as_an_assumption(self, calculator):
        """`ladder_selected`, never `defaulted_selector`: `age` is required (§9.1)."""
        for age, bucket in [(49, "under_50"), (50, "age_50_69")]:
            result = calculator.calculate(self._valid_data({"age": age}))
            records = [a for a in result.assumptions if a.kind == "ladder_selected"]
            assert len(records) == 1, f"age {age}: {result.assumptions}"
            assert records[0].field == "age"
            assert records[0].value == bucket
            assert not [a for a in result.assumptions if a.kind == "defaulted_selector"]

    def test_a_value_on_a_rung_floor_takes_that_rung(self, calculator):
        """`at_least` is inclusive on the reported grid (design §6.3, Review Focus 2).

        The base rounds before it bands, so the number a caller reads and the band
        it is told cannot disagree. The deleted `_get_risk_level` banded the
        *unrounded* percent while reporting the rounded one, and on these two inputs
        the two disagreed with each other and with Table 5: raw 7.499982 was shown
        as 7.5 and called `high` (Table 5: >=7.5% is very high), and raw 2.495326 was
        shown as 2.5 and called `low to moderate` (Table 5: 2.5-<7.5% is high). Both
        now take the higher rung. The reported values are identical before and after
        the migration; only the rung moves.
        """
        on_a_floor = [
            (
                {"age": 40, "smoking": True, "sbp": 140, "total_cholesterol": 9.0,
                 "hdl_cholesterol": 1.3, "region": "low"},
                7.5,
                "very_high",
            ),
            (
                {"age": 41, "smoking": True, "sbp": 120, "total_cholesterol": 3.0,
                 "hdl_cholesterol": 0.9, "region": "low"},
                2.5,
                "high",
            ),
        ]
        for overrides, expected_value, expected_band in on_a_floor:
            result = calculator.calculate(self._valid_data(overrides))
            assert_value(result, CVD_KEY, expected_value)
            assert_band(result, CVD_KEY, expected_band, UNDER_50_THRESHOLDS)

    def test_interpretation_is_the_generated_sentence(self, calculator):
        """Design §8.2's ladder template, with no proximity clause at 3.7 (§8.3)."""
        measure = get_measure(calculator.calculate(self._valid_data()), CVD_KEY)
        assert measure.interpretation == (
            "10-year risk of fatal and non-fatal atherothrombotic CVD: "
            "3.7% — low_to_moderate."
        )

    def test_guideline_cites_the_band_and_recommendation_nodes(self, calculator):
        """The bands come from Table 5, the recommendation from Table 23 (§19.3)."""
        guideline = calculator.calculate(self._valid_data()).guideline
        assert guideline.bands == cites("tbl_ehab484-T5")
        assert guideline.episode == "ehab484"
        assert guideline.recommendation == (
            f"{cites('tbl_ehab484-T23')} (Class I, Level B)"
        )


class TestReferenceVerification:
    """Manual verification against reference implementation."""

    def test_reference_example_manual_calculation(self):
        """Manually verify the reference example calculation."""
        c = {
            "age": 0.3742,
            "smoking": 0.6012,
            "sbp": 0.2777,
            "tchol": 0.1458,
            "hdl": -0.2698,
            "age_smoking": -0.0755,
            "age_sbp": -0.0255,
            "age_tchol": -0.0281,
            "age_hdl": 0.0426,
            "baseline_survival": 0.9605,
        }

        cage = (50 - 60) / 5  # = -2.0
        csbp = (140 - 120) / 20  # = 1.0
        ctchol = (6.3 - 6) / 1  # = 0.3
        chdl = (1.4 - 1.3) / 0.5  # = 0.2
        smoke = 1

        lp = (
            c["age"] * cage
            + c["smoking"] * smoke
            + c["sbp"] * csbp
            + c["tchol"] * ctchol
            + c["hdl"] * chdl
            + c["age_smoking"] * cage * smoke
            + c["age_sbp"] * cage * csbp
            + c["age_tchol"] * cage * ctchol
            + c["age_hdl"] * cage * chdl
        )

        baseline_survival = c["baseline_survival"]
        uncalibrated_risk = 1 - (baseline_survival ** math.exp(lp))

        scales = {"scale1": -0.1565, "scale2": 0.8009}  # moderate, male
        recalibrated_lp = (
            scales["scale1"]
            + scales["scale2"] * math.log(-math.log(1 - uncalibrated_risk))
        )
        recalibrated_risk = 1 - math.exp(-math.exp(recalibrated_lp))

        calculator = Score2Calculator()
        result = calculator.calculate({
            "age": 50,
            "sex": "male",
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
            "region": "moderate",
        })

        assert abs(get_measure(result, CVD_KEY).value - recalibrated_risk * 100) < 0.01


class TestAgeKeyedActionLadder:
    """The 2021 prevention guideline grades treatment per age band.

    Table 23 treats risk factors at SCORE2 >=7.5% under 50 and >=10% at 50-69
    (Class I, Level C) and should be considered at 2.5-<7.5% / 5-<10% (Class IIa,
    Level C). One flat action list would read a 55-year-old's 8.11% against the
    under-50 threshold and report a Class I recommendation that guideline does not
    make for that patient — the failure ADR-0004 known gap 2 recorded and the
    `BucketLadder` shape removes.
    """

    HIGH_RISK_50Y = {
        "age": 50,
        "sex": "male",
        "smoking": True,
        "sbp": 140,
        "total_cholesterol": 6.3,
        "hdl_cholesterol": 1.4,
        "region": "moderate",
    }

    def test_each_age_band_declares_its_own_thresholds(self):
        assert [
            (action.at_least, action.clazz, action.level)
            for action in CVD_10Y.bands.ladders["under_50"].actions
        ] == [(2.5, "IIa", "C"), (7.5, "I", "C")]
        assert [
            (action.at_least, action.clazz, action.level)
            for action in CVD_10Y.bands.ladders["age_50_69"].actions
        ] == [(5.0, "IIa", "C"), (10.0, "I", "C")]

    def test_8_11_percent_at_age_50_crosses_only_the_high_rung(self, calculator):
        """8.11% is `high` on the 50-69 ladder, so only the IIa/C rung is crossed."""
        measure = get_measure(calculator.calculate(dict(self.HIGH_RISK_50Y)), CVD_KEY)
        assert measure.band == "high"
        assert [(a.at_least, a.clazz, a.level) for a in measure.actions] == [
            (5.0, "IIa", "C")
        ]

    def test_the_action_ladder_is_a_ladder_so_crossing_accumulates(self, calculator):
        """A 50-69 patient at or above 10% has crossed both rungs, in order.

        Checked against the resolver rather than a hand-built patient, because
        driving SCORE2 to exactly 10% needs a search over the input space while the
        fact under test is the selection rule, not the equation.
        """
        crossed = select_actions(12.0, CVD_10Y.bands.ladders["age_50_69"].actions)
        assert [a.at_least for a in crossed] == [5.0, 10.0]
        assert [a.clazz for a in crossed] == ["IIa", "I"]
        assert select_actions(4.0, CVD_10Y.bands.ladders["age_50_69"].actions) == []
