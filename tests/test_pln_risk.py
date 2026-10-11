"""Tests for PLN R14del Risk Calculator, migrated to the standard result envelope.

Every expected number carries over verbatim from the pre-migration file (design
§17.1): `result.score < 5.0` becomes `get_measure(result, KEY).value < 5.0`,
`result.risk_level == "low"` becomes `assert_band(result, KEY, "low",
[5.0, 15.01])`, and the five `_get_risk_level` probes (1.0, 4.9, 5.0, 10.0, 15.0,
15.1, 30.0) survive as probes of the declared ladder through the core resolver,
because the function they tested is deleted (design §6.2). `result.score_type ==
"percentage"` becomes the measure's own `unit == "percent"`: the envelope carries
the unit per measure, not per calculator.

The `high` floor is the point of this calculator's ladder: the guideline's top rung
is a strict `>15%` and the deleted `_get_risk_level` wrote `score <= 15.0 →
intermediate`, so the floor is declared `at_least=15.01` on the 2 dp grid (design
§6.3). `TestRoundThenBand` pins the two patients the migration sweep found on the
wrong side of a floor — one moving down from `high`, one moving up from `low` — and
the commit body carries the sweep count.

The ICD action ladder is escalation-only (design §7): the two closed rungs carry
their action, and a low-risk patient gets `actions: []` rather than `actions:
null`, which is the difference between "nothing is indicated for you" and "no
action ladder is published here at all".
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.pln_risk import (
    ARRHYTHMIC_EVENT_RISK_5Y,
    PlnRiskCalculator,
    PlnRiskInput,
    _MODEL_COEFFS,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.resolution import resolve_band
from tests.helpers.envelope import (
    assert_action,
    assert_band,
    assert_headline,
    assert_value,
    get_measure,
)

KEY = "arrhythmic_event_risk_5y"
THRESHOLDS = [5.0, 15.01]
ACTION_SOURCE = "ehad194"


@pytest.fixture
def calculator() -> PlnRiskCalculator:
    return PlnRiskCalculator()


# The three patients the pre-migration `TestPlnRiskCalculate` pinned by band, kept
# as the samples the contract suite runs first.
LOW_RISK_PATIENT = {
    "lvef": 60.0, "twi_count": 0, "low_amplitude_qrs": False, "pvc_burden": 50.0,
}
INTERMEDIATE_RISK_PATIENT = {
    "lvef": 45.0, "twi_count": 3, "low_amplitude_qrs": True, "pvc_burden": 200.0,
}
HIGH_RISK_PATIENT = {
    "lvef": 25.0, "twi_count": 8, "low_amplitude_qrs": True, "pvc_burden": 1000.0,
}

# The two patients the migration sweep found on the wrong side of a floor before
# round-then-band (design §6.3.1); the raw value is in each comment.

# raw 15.0029436773643 -> reported 15.0. Pre-migration this patient claimed `high`
# while the module's own rule was `<= 15.0 -> intermediate`; the declared floor is
# 15.01, so the corrected assignment puts it back on `intermediate`.
RAW_OVER_INTERMEDIATE_CEILING = {
    "lvef": 17.5, "twi_count": 4, "low_amplitude_qrs": True, "pvc_burden": 10.0,
}

# raw 4.999823811423088 -> reported 5.0, the `intermediate` floor.
RAW_UNDER_INTERMEDIATE_FLOOR = {
    "lvef": 36.0, "twi_count": 0, "low_amplitude_qrs": False, "pvc_burden": 50.0,
}


class TestPlnRiskCalculatorProperties:
    def test_name(self, calculator):
        assert calculator.name == "pln_risk"

    def test_description(self, calculator):
        assert "5-year risk" in calculator.description
        assert "PLN" in calculator.description
        assert "ventricular arrhythmia" in calculator.description

    def test_score_unit(self, calculator):
        assert calculator.score_unit == "percentage"

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is PlnRiskInput


class TestPlnRiskInputModel:
    def test_valid_input(self):
        input_data = PlnRiskInput(
            lvef=55.0,
            twi_count=2,
            low_amplitude_qrs=False,
            pvc_burden=100.0,
        )
        assert input_data.lvef == 55.0
        assert input_data.twi_count == 2
        assert input_data.low_amplitude_qrs is False
        assert input_data.pvc_burden == 100.0

    def test_valid_input_low_amplitude_true(self):
        input_data = PlnRiskInput(
            lvef=40.0,
            twi_count=4,
            low_amplitude_qrs=True,
            pvc_burden=500.0,
        )
        assert input_data.low_amplitude_qrs is True

    def test_lvef_below_minimum(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=5.0,
                twi_count=0,
                low_amplitude_qrs=False,
                pvc_burden=100.0,
            )

    def test_lvef_above_maximum(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=95.0,
                twi_count=0,
                low_amplitude_qrs=False,
                pvc_burden=100.0,
            )

    def test_lvef_at_minimum(self):
        input_data = PlnRiskInput(
            lvef=10.0,
            twi_count=0,
            low_amplitude_qrs=False,
            pvc_burden=100.0,
        )
        assert input_data.lvef == 10.0

    def test_lvef_at_maximum(self):
        input_data = PlnRiskInput(
            lvef=90.0,
            twi_count=0,
            low_amplitude_qrs=False,
            pvc_burden=100.0,
        )
        assert input_data.lvef == 90.0

    def test_twi_count_below_minimum(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=55.0,
                twi_count=-1,
                low_amplitude_qrs=False,
                pvc_burden=100.0,
            )

    def test_twi_count_above_maximum(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=55.0,
                twi_count=13,
                low_amplitude_qrs=False,
                pvc_burden=100.0,
            )

    def test_twi_count_at_maximum(self):
        input_data = PlnRiskInput(
            lvef=55.0,
            twi_count=12,
            low_amplitude_qrs=False,
            pvc_burden=100.0,
        )
        assert input_data.twi_count == 12

    def test_pvc_burden_zero(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=55.0,
                twi_count=0,
                low_amplitude_qrs=False,
                pvc_burden=0.0,
            )

    def test_pvc_burden_negative(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=55.0,
                twi_count=0,
                low_amplitude_qrs=False,
                pvc_burden=-10.0,
            )

    def test_missing_required_field_lvef(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                twi_count=0,
                low_amplitude_qrs=False,
                pvc_burden=100.0,
            )

    def test_missing_required_field_pvc_burden(self):
        with pytest.raises(ValidationError):
            PlnRiskInput(
                lvef=55.0,
                twi_count=0,
                low_amplitude_qrs=False,
            )

    def test_default_low_amplitude_qrs_false(self):
        input_data = PlnRiskInput(
            lvef=55.0,
            twi_count=0,
            low_amplitude_qrs=False,
            pvc_burden=100.0,
        )
        assert input_data.low_amplitude_qrs is False


class TestPlnRiskCalculate:
    def test_calculation_low_risk(self, calculator):
        """Test calculation with low-risk profile."""
        result = calculator.calculate(LOW_RISK_PATIENT)
        assert get_measure(result, KEY).unit == "percent"
        assert_value(result, KEY, 2.12)
        assert_band(result, KEY, "low", THRESHOLDS)
        assert get_measure(result, KEY).value < 5.0
        assert_headline(result, KEY)

    def test_calculation_high_risk(self, calculator):
        """Test calculation with high-risk profile."""
        result = calculator.calculate(HIGH_RISK_PATIENT)
        assert get_measure(result, KEY).unit == "percent"
        assert_value(result, KEY, 52.17)
        assert_band(result, KEY, "high", THRESHOLDS)
        assert get_measure(result, KEY).value > 15.0

    def test_calculation_intermediate_risk(self, calculator):
        """Test calculation with intermediate-risk profile."""
        result = calculator.calculate(INTERMEDIATE_RISK_PATIENT)
        assert get_measure(result, KEY).unit == "percent"
        assert_value(result, KEY, 12.86)
        assert_band(result, KEY, "intermediate", THRESHOLDS)

    def test_calculation_formula_correctness(self, calculator):
        """Verify the calculation matches the published formula."""
        lvef = 50.0
        twi = 2
        low_amp = False
        pvc = 100.0

        c = _MODEL_COEFFS
        expected_pi = (
            c["lvef"] * lvef
            + c["twi"] * twi
            + c["low_amp_qrs"] * int(low_amp)
            + c["pvc_burden_log"] * math.log(pvc)
            + c["intercept"]
        )
        expected_risk = (1 - (c["baseline_survival"] ** math.exp(expected_pi))) * 100

        result = calculator.calculate({
            "lvef": lvef,
            "twi_count": twi,
            "low_amplitude_qrs": low_amp,
            "pvc_burden": pvc,
        })

        assert abs(get_measure(result, KEY).value - round(expected_risk, 2)) < 0.01

    def test_higher_lvef_lower_risk(self, calculator):
        """Higher LVEF should result in lower risk (negative coefficient)."""
        result_low_lvef = calculator.calculate({
            "lvef": 30.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        })
        result_high_lvef = calculator.calculate({
            "lvef": 70.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        })
        assert (
            get_measure(result_high_lvef, KEY).value
            < get_measure(result_low_lvef, KEY).value
        )

    def test_higher_twi_higher_risk(self, calculator):
        """More T-wave inversions should increase risk."""
        result_low_twi = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        })
        result_high_twi = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 6,
            "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        })
        assert (
            get_measure(result_high_twi, KEY).value
            > get_measure(result_low_twi, KEY).value
        )

    def test_low_amplitude_qrs_increases_risk(self, calculator):
        """Low amplitude QRS should increase risk."""
        result_no_low_amp = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 2,
            "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        })
        result_with_low_amp = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 2,
            "low_amplitude_qrs": True,
            "pvc_burden": 100.0,
        })
        assert (
            get_measure(result_with_low_amp, KEY).value
            > get_measure(result_no_low_amp, KEY).value
        )

    def test_higher_pvc_burden_higher_risk(self, calculator):
        """Higher PVC burden should increase risk."""
        result_low_pvc = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 10.0,
        })
        result_high_pvc = calculator.calculate({
            "lvef": 55.0,
            "twi_count": 0,
            "low_amplitude_qrs": False,
            "pvc_burden": 5000.0,
        })
        assert (
            get_measure(result_high_pvc, KEY).value
            > get_measure(result_low_pvc, KEY).value
        )

    def test_validation_error_on_invalid_input(self, calculator):
        """Test that invalid input raises ValidationError."""
        with pytest.raises(ValidationError):
            calculator.calculate({
                "lvef": 100.0,
                "twi_count": 0,
                "pvc_burden": 100.0,
            })


class TestLadderBoundaries:
    """The pre-migration `_get_risk_level` probes, now probes of the ladder.

    `_get_risk_level` is deleted (design §6.2), so the same seven numbers are fed
    to the core resolver against the declared ladder and every expected band
    carries over verbatim — including 15.0 as `intermediate` and 15.1 as `high`,
    which is what the `at_least=15.01` floor exists to preserve (design §6.3).
    """

    def test_low_risk(self):
        assert resolve_band(1.0, ARRHYTHMIC_EVENT_RISK_5Y.bands)[0] == "low"
        assert resolve_band(4.9, ARRHYTHMIC_EVENT_RISK_5Y.bands)[0] == "low"

    def test_intermediate_risk(self):
        assert resolve_band(5.0, ARRHYTHMIC_EVENT_RISK_5Y.bands)[0] == "intermediate"
        assert resolve_band(10.0, ARRHYTHMIC_EVENT_RISK_5Y.bands)[0] == "intermediate"
        assert resolve_band(15.0, ARRHYTHMIC_EVENT_RISK_5Y.bands)[0] == "intermediate"

    def test_high_risk(self):
        assert resolve_band(15.1, ARRHYTHMIC_EVENT_RISK_5Y.bands)[0] == "high"
        assert resolve_band(30.0, ARRHYTHMIC_EVENT_RISK_5Y.bands)[0] == "high"

    def test_boundary_exact_5(self):
        assert resolve_band(5.0, ARRHYTHMIC_EVENT_RISK_5Y.bands)[0] == "intermediate"

    def test_boundary_exact_15(self):
        assert resolve_band(15.0, ARRHYTHMIC_EVENT_RISK_5Y.bands)[0] == "intermediate"

    def test_the_grid_points_around_both_floors(self):
        ladder = ARRHYTHMIC_EVENT_RISK_5Y.bands
        expected = {
            4.99: "low", 5.0: "intermediate", 5.01: "intermediate",
            15.0: "intermediate", 15.01: "high", 15.02: "high",
        }
        for value, band in expected.items():
            assert resolve_band(value, ladder)[0] == band

    def test_the_high_floor_is_the_grid_point_above_the_guideline_bound(self):
        floors = {band.slug: band.at_least for band in ARRHYTHMIC_EVENT_RISK_5Y.bands.bands}
        assert floors == {"low": None, "intermediate": 5.0, "high": 15.01}
        assert ARRHYTHMIC_EVENT_RISK_5Y.precision == 2


class TestRoundThenBand:
    """The band-only moves the correction of design §6.3.1 produces on this model.

    The `high` case runs DOWNWARD, which is why it is pinned: the deleted
    `_get_risk_level` compared the unrounded value with `<= 15.0`, so a raw
    15.0029 was `high` while the number beside it read 15.0.
    """

    def test_a_raw_value_just_over_15_reports_15_0_and_is_intermediate(self, calculator):
        result = calculator.calculate(RAW_OVER_INTERMEDIATE_CEILING)
        assert_value(result, KEY, 15.0)
        assert_band(result, KEY, "intermediate", THRESHOLDS)

    def test_a_raw_value_just_under_5_reports_5_0_and_is_intermediate(self, calculator):
        result = calculator.calculate(RAW_UNDER_INTERMEDIATE_FLOOR)
        assert_value(result, KEY, 5.0)
        assert_band(result, KEY, "intermediate", THRESHOLDS)


class TestActionLadder:
    """The ICD ladder as declared data (design §7).

    The plan fixes one action text per rung for all three ICD calculators, so this
    module's pre-migration prose ("ICD should be considered with stronger
    recommendation") is not carried into the declaration; Task 29's source check is
    what settles whether PLN's high rung really is recommended more strongly than
    HCM's and LMNA's.
    """

    def test_the_two_closed_rungs_declare_their_action(self):
        assert [(a.at_least, a.action, a.source) for a in ARRHYTHMIC_EVENT_RISK_5Y.actions] == [
            (5.0, "ICD may be considered", ACTION_SOURCE),
            (15.01, "ICD should be considered", ACTION_SOURCE),
        ]

    def test_a_low_risk_patient_crosses_no_action_but_still_has_a_ladder(self, calculator):
        measure = get_measure(calculator.calculate(LOW_RISK_PATIENT), KEY)
        assert measure.actions == []
        assert measure.actions is not None

    def test_the_intermediate_rung_crosses_one_action(self, calculator):
        result = calculator.calculate(INTERMEDIATE_RISK_PATIENT)
        action = assert_action(result, KEY, 5.0, ACTION_SOURCE)
        assert action.action == "ICD may be considered"
        assert [a.at_least for a in get_measure(result, KEY).actions] == [5.0]

    def test_the_high_rung_crosses_both_actions_in_ascending_order(self, calculator):
        result = calculator.calculate(HIGH_RISK_PATIENT)
        assert_action(result, KEY, 5.0, ACTION_SOURCE)
        assert_action(result, KEY, 15.01, ACTION_SOURCE)
        assert [a.at_least for a in get_measure(result, KEY).actions] == [5.0, 15.01]

    def test_the_action_clause_is_carried_into_the_interpretation(self, calculator):
        measure = get_measure(calculator.calculate(HIGH_RISK_PATIENT), KEY)
        assert measure.interpretation == (
            "5-year risk of sustained ventricular arrhythmia: 52.17% — high. "
            "ICD may be considered; ICD should be considered."
        )

    def test_the_low_rung_interpretation_claims_no_action(self, calculator):
        measure = get_measure(calculator.calculate(LOW_RISK_PATIENT), KEY)
        assert measure.interpretation == (
            "5-year risk of sustained ventricular arrhythmia: 2.12% — low."
        )
        assert "ICD" not in measure.interpretation


class TestMeasureDeclaration:
    def test_measure_identity_matches_appendix_a(self):
        spec = ARRHYTHMIC_EVENT_RISK_5Y
        assert spec.key == KEY
        assert spec.unit == "percent"
        assert spec.direction == "higher_is_worse"
        assert spec.horizon == "5y"
        assert spec.precision == 2

    def test_one_measure_is_declared_and_it_is_the_headline(self, calculator):
        assert len(calculator.measures) == 1
        assert calculator.headline == KEY

    def test_the_measure_cannot_return_null(self, calculator):
        """No `null_reason` is declared, and the ends of the input box prove it.

        Every field is required and `pvc_burden > 0` is enforced by the input model,
        so `math.log` is defined on every accepted call and the Cox form is defined
        for every prognostic index (design §5.4).
        """
        assert ARRHYTHMIC_EVENT_RISK_5Y.null_reason is None
        for patient in (
            {"lvef": 90.0, "twi_count": 0, "low_amplitude_qrs": False, "pvc_burden": 1.0},
            {"lvef": 10.0, "twi_count": 12, "low_amplitude_qrs": True, "pvc_burden": 5000.0},
        ):
            assert get_measure(calculator.calculate(patient), KEY).value is not None


class TestEnvelopeShape:
    def test_result_is_a_risk_result_with_one_measure(self, calculator):
        result = calculator.calculate(HIGH_RISK_PATIENT)
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "pln_risk"
        assert len(result.scores) == 1
        assert result.headline == KEY

    def test_audit_is_null(self, calculator):
        """Design §18 decision 12: no per-item breakdown is published for this score."""
        assert calculator.calculate(HIGH_RISK_PATIENT).audit is None

    def test_no_sentinel_band_string_survives(self, calculator):
        dumped = calculator.calculate(HIGH_RISK_PATIENT).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped

    def test_no_disclosure_is_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or clamped on any call.

        Every input field is required, the band ladder is published so the base's
        standing warning cannot fire, and the model never leaves (0, 100) inside the
        accepted box, so design §9.3 has no row for this calculator.
        """
        for patient in (LOW_RISK_PATIENT, HIGH_RISK_PATIENT, RAW_OVER_INTERMEDIATE_CEILING):
            result = calculator.calculate(patient)
            assert result.assumptions == []
            assert result.warnings == []

    def test_guideline_is_anchored_to_the_cardiomyopathy_episode(self, calculator):
        """Audit §3 records `ehad194` with the 5 / 15 cut-offs and Table 21 (Class
        IIa, Level C), all cited in repo prose but unconfirmed (📄), so `definition`
        and `bands` stay null until the design §16 pass (Task 29) reads the nodes."""
        guideline = calculator.calculate(HIGH_RISK_PATIENT).guideline
        assert guideline.episode == "ehad194"
        assert guideline.definition is None
        assert guideline.bands is None
        assert "Class IIa, Level C" in guideline.recommendation
