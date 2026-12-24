"""Tests for HCM Risk-SCD, migrated to the standard result envelope.

Every expected number carries over verbatim from the pre-migration file (design
§17.1): `result.score == 7.86` becomes `assert_value(result, KEY, 7.86)` and
`result.risk_level == "low"` becomes `assert_band(result, KEY, "low", [4.0, 6.0])`,
which pins the ladder that produced the band as well as the band. The four
`_get_risk_level` probes (3.99, 4.0, 6.0, 30.0) survive as probes of the declared
ladder through the core resolver, because the function they tested is deleted.

Two things this calculator is the corpus's case for:

- **Round-then-band moves** (design §6.3.1). The deleted `_get_risk_level` banded
  the unrounded value while displaying `round(raw, 2)`, so a raw 3.9988% printed
  `4.0` and reported `low`. `TestRoundThenBand` pins both moved patients the sweep
  found, and the commit body carries the sweep count.
- **The empty action list** (design §7, as ruled for this task). The ICD ladder is
  exclusive per band, but `Measure.actions` is escalation-only, so only the two
  closed rungs carry an action. `actions: []` on a low-risk patient means "this
  measure has an action ladder and this value crossed none of it"; `actions: null`
  would mean "no ladder is published for this measure at all". Those two must not
  collapse, and `TestActionLadder` pins both ends.

This is also the corpus's input-cap case (spec §2 decision C): the 35 mm
wall-thickness cap is part of the published model, so it stays a clamp and is
ledged as a `Derivation` on `max_wall_thickness` — the cap is on an input, so
`used_value` is the capped number and no `model_capped_value` Assumption sits
beside it.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.hcm_risk_scd import (
    HcmRiskScdCalculator,
    HcmRiskScdInput,
    SCD_RISK_5Y,
    _MAX_WALL_THICKNESS_CAP,
)
from cardioriskmcp.core.envelope import RiskResult, Variable
from cardioriskmcp.core.resolution import resolve_band
from tests.helpers.envelope import (
    cites,
    assert_action,
    assert_band,
    assert_headline,
    assert_value,
    get_measure,
)

KEY = "scd_risk_5y"
THRESHOLDS = [4.0, 6.0]
ACTION_SOURCE = "fig_ehad194-f16"

# Model coefficients for manual verification
_COEFF_MAX_WALL_THICKNESS = 0.15939858
_COEFF_MAX_WALL_THICKNESS_SQ = -0.00294271
_COEFF_LA_DIAMETER = 0.0259082
_COEFF_MAX_LVOT_GRADIENT = 0.00446131
_COEFF_FAMILY_HISTORY_SCD = 0.4583082
_COEFF_NSVT = 0.82639195
_COEFF_UNEXPLAINED_SYNOPE = 0.71650361
_COEFF_AGE = -0.01799934
_BASELINE_SURVIVAL = 0.998


def _valid_data(overrides=None):
    data = {
        "age": 30,
        "max_wall_thickness": 20.0,
        "la_diameter": 40.0,
        "max_lvot_gradient": 30.0,
        "family_history_scd": False,
        "nsvt": False,
        "unexplained_syncope": False,
    }
    if overrides:
        data.update(overrides)
    return data


# The reference patient `test_reference_example_moderate_risk` pins by hand: 7.86%,
# `high`, both ICD actions crossed.
REFERENCE_PATIENT = _valid_data({
    "age": 30, "max_wall_thickness": 25.0, "la_diameter": 45.0,
    "max_lvot_gradient": 50.0, "unexplained_syncope": True,
})

# The two patients the migration sweep found on the wrong side of a floor before
# the correction. The raw value is in the comment because the difference between
# the old band and the new one is decided by it (design §6.3.1).

# raw 3.9987946711162903 -> reported 4.0. Pre-migration this patient reported
# `low` beside a displayed 4.0; round-then-band puts it on the `intermediate` floor.
RAW_UNDER_INTERMEDIATE_FLOOR = {
    "age": 16, "max_wall_thickness": 1.0, "la_diameter": 55.0,
    "max_lvot_gradient": 40.0, "family_history_scd": False, "nsvt": True,
    "unexplained_syncope": True,
}

# raw 5.997683103449547 -> reported 6.0, the `high` floor.
RAW_UNDER_HIGH_FLOOR = {
    "age": 16, "max_wall_thickness": 10.0, "la_diameter": 30.0,
    "max_lvot_gradient": 80.0, "family_history_scd": True, "nsvt": True,
    "unexplained_syncope": False,
}

# The pre-migration `test_low_risk_patient`: 1.24%, the open `low` rung, and the
# call that proves `actions: []` is not `actions: null`.
LOW_RISK_PATIENT = _valid_data({
    "age": 40, "max_wall_thickness": 15.0, "la_diameter": 30.0,
    "max_lvot_gradient": 10.0,
})

# The pre-migration `test_wall_thickness_cap_applied` 50 mm case: the cap bites, so
# the ledger's `max_wall_thickness` row carries `used_value` 35 and the prose.
CAPPED_PATIENT = _valid_data({"max_wall_thickness": 50.0})


@pytest.fixture
def calculator():
    return HcmRiskScdCalculator()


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
    """Tests for the HcmRiskScdInput Pydantic model directly."""

    def test_valid_input_all_fields(self):
        result = HcmRiskScdInput.model_validate(_valid_data())
        assert result.age == 30
        assert result.max_wall_thickness == 20.0
        assert result.family_history_scd is False

    def test_valid_input_all_risk_factors_positive(self):
        data = _valid_data({
            "age": 25, "max_wall_thickness": 25.0, "la_diameter": 45.0,
            "max_lvot_gradient": 50.0, "family_history_scd": True,
            "nsvt": True, "unexplained_syncope": True,
        })
        result = HcmRiskScdInput.model_validate(data)
        assert result.family_history_scd is True
        assert result.nsvt is True

    def test_required_boolean_fields(self):
        """Boolean risk factor fields are required."""
        data = _valid_data()
        del data["family_history_scd"]
        del data["nsvt"]
        del data["unexplained_syncope"]
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(data)

    def test_age_too_low(self):
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(_valid_data({"age": 15}))

    def test_age_too_high(self):
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(_valid_data({"age": 116}))

    def test_age_boundary_min(self):
        assert HcmRiskScdInput.model_validate(_valid_data({"age": 16})).age == 16

    def test_max_wall_thickness_must_be_positive(self):
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(_valid_data({"max_wall_thickness": 0}))

    def test_la_diameter_must_be_positive(self):
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(_valid_data({"la_diameter": 0}))

    def test_max_lvot_gradient_can_be_zero(self):
        """LVOT gradient can be zero (no obstruction)."""
        assert HcmRiskScdInput.model_validate(_valid_data({"max_lvot_gradient": 0})).max_lvot_gradient == 0

    def test_negative_lvot_gradient_rejected(self):
        with pytest.raises(ValidationError):
            HcmRiskScdInput.model_validate(_valid_data({"max_lvot_gradient": -1.0}))


class TestCalculate:
    """Tests for HCM Risk-SCD score calculation."""

    def test_low_risk_patient(self, calculator):
        result = calculator.calculate(LOW_RISK_PATIENT)
        value = get_measure(result, KEY).value
        assert 0 <= value <= 100
        assert_value(result, KEY, 1.24)
        assert_band(result, KEY, "low", THRESHOLDS)
        assert_headline(result, KEY)

    def test_high_risk_patient(self, calculator):
        result = calculator.calculate(_valid_data({
            "age": 20, "max_wall_thickness": 35.0, "la_diameter": 55.0,
            "max_lvot_gradient": 100.0, "family_history_scd": True,
            "nsvt": True, "unexplained_syncope": True,
        }))
        assert get_measure(result, KEY).value > 0
        assert_value(result, KEY, 38.32)
        assert_band(result, KEY, "high", THRESHOLDS)

    def test_wall_thickness_cap_applied(self, calculator):
        """Wall thickness > 35mm is capped at 35mm."""
        result_35 = calculator.calculate(_valid_data({"max_wall_thickness": 35.0}))
        result_50 = calculator.calculate(_valid_data({"max_wall_thickness": 50.0}))
        assert get_measure(result_35, KEY).value == get_measure(result_50, KEY).value

    def test_higher_wall_thickness_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(_valid_data({"max_wall_thickness": 30.0})), KEY).value
            > get_measure(calculator.calculate(_valid_data({"max_wall_thickness": 15.0})), KEY).value
        )

    def test_family_history_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(_valid_data({"family_history_scd": True})), KEY).value
            > get_measure(calculator.calculate(_valid_data({"family_history_scd": False})), KEY).value
        )

    def test_nsvt_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(_valid_data({"nsvt": True})), KEY).value
            > get_measure(calculator.calculate(_valid_data({"nsvt": False})), KEY).value
        )

    def test_unexplained_syncope_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(_valid_data({"unexplained_syncope": True})), KEY).value
            > get_measure(calculator.calculate(_valid_data({"unexplained_syncope": False})), KEY).value
        )

    def test_higher_la_diameter_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(_valid_data({"la_diameter": 55.0})), KEY).value
            > get_measure(calculator.calculate(_valid_data({"la_diameter": 30.0})), KEY).value
        )

    def test_higher_lvot_gradient_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(_valid_data({"max_lvot_gradient": 80.0})), KEY).value
            > get_measure(calculator.calculate(_valid_data({"max_lvot_gradient": 10.0})), KEY).value
        )

    def test_older_age_decreases_risk(self, calculator):
        """Older age has a negative coefficient, decreasing risk."""
        assert (
            get_measure(calculator.calculate(_valid_data({"age": 80})), KEY).value
            < get_measure(calculator.calculate(_valid_data({"age": 20})), KEY).value
        )

    def test_boundary_age_16(self, calculator):
        result = calculator.calculate(_valid_data({
            "age": 16, "max_wall_thickness": 15.0, "la_diameter": 30.0, "max_lvot_gradient": 10.0,
        }))
        assert get_measure(result, KEY).value >= 0

    def test_boundary_age_115(self, calculator):
        result = calculator.calculate(_valid_data({
            "age": 115, "max_wall_thickness": 15.0, "la_diameter": 30.0, "max_lvot_gradient": 10.0,
        }))
        assert get_measure(result, KEY).value >= 0


class TestLadderBoundaries:
    """The four pre-migration `_get_risk_level` probes, now probes of the ladder.

    `_get_risk_level` is deleted (design §6.2), so the same four numbers are fed to
    the core resolver against the declared ladder: the expected numbers carry over
    verbatim, and what is pinned is the declaration rather than a private method.
    """

    def test_low_risk_boundary(self):
        assert resolve_band(3.99, SCD_RISK_5Y.bands)[0] == "low"

    def test_intermediate_at_4(self):
        assert resolve_band(4.0, SCD_RISK_5Y.bands)[0] == "intermediate"

    def test_high_at_6(self):
        assert resolve_band(6.0, SCD_RISK_5Y.bands)[0] == "high"

    def test_high_elevated(self):
        assert resolve_band(30.0, SCD_RISK_5Y.bands)[0] == "high"

    def test_the_grid_points_around_both_floors(self):
        """`at_least` is inclusive on the 2 dp grid this measure reports (design §6.3)."""
        ladder = SCD_RISK_5Y.bands
        expected = {
            3.99: "low", 4.0: "intermediate", 4.01: "intermediate",
            5.99: "intermediate", 6.0: "high", 6.01: "high",
        }
        for value, band in expected.items():
            assert resolve_band(value, ladder)[0] == band

    def test_the_ladder_floors_match_the_guideline_cut_offs(self):
        floors = {band.slug: band.at_least for band in SCD_RISK_5Y.bands.bands}
        assert floors == {"low": None, "intermediate": 4.0, "high": 6.0}
        assert SCD_RISK_5Y.precision == 2


class TestRoundThenBand:
    """The band-only moves the correction of design §6.3.1 produces on this model.

    Both patients are real points in the input space found by the migration sweep;
    their raw values are in the comments. Nothing about the arithmetic changed — the
    reported number is the same one the pre-migration module displayed, and only the
    band beside it moved.
    """

    def test_a_raw_value_just_under_4_reports_4_0_and_is_intermediate(self, calculator):
        result = calculator.calculate(RAW_UNDER_INTERMEDIATE_FLOOR)
        assert_value(result, KEY, 4.0)
        assert_band(result, KEY, "intermediate", THRESHOLDS)

    def test_a_raw_value_just_under_6_reports_6_0_and_is_high(self, calculator):
        result = calculator.calculate(RAW_UNDER_HIGH_FLOOR)
        assert_value(result, KEY, 6.0)
        assert_band(result, KEY, "high", THRESHOLDS)


class TestActionLadder:
    """The ICD ladder as declared data (design §7).

    The guideline states one sentence per band, but `Measure.actions` lists the
    actions whose threshold the value has crossed, so a sentence attached to the
    open `low` rung would need a floor of 0.0 and would then be crossed by every
    patient in the corpus. Only the two closed rungs carry an action, and the
    low-risk patient's empty list is what distinguishes "nothing is indicated for
    you" from "no action ladder is published here at all".
    """

    def test_the_two_closed_rungs_declare_their_action(self):
        assert [(a.at_least, a.action, a.source) for a in SCD_RISK_5Y.actions] == [
            (4.0, "ICD may be considered", ACTION_SOURCE),
            (6.0, "ICD should be considered", ACTION_SOURCE),
        ]

    def test_a_low_risk_patient_crosses_no_action_but_still_has_a_ladder(self, calculator):
        """`actions: []`, never `actions: null`, on a measure that declares a ladder."""
        measure = get_measure(calculator.calculate(LOW_RISK_PATIENT), KEY)
        assert measure.actions == []
        assert measure.actions is not None

    def test_the_intermediate_rung_crosses_one_action(self, calculator):
        result = calculator.calculate(RAW_UNDER_INTERMEDIATE_FLOOR)
        action = assert_action(result, KEY, 4.0, ACTION_SOURCE)
        assert action.action == "ICD may be considered"
        assert [a.at_least for a in get_measure(result, KEY).actions] == [4.0]

    def test_each_action_carries_the_class_the_flow_chart_prints(self, calculator):
        """Figure 16 grades its boxes: "(Class IIb)" at 4 to <6%, "(Class IIa)" at >=6%.

        It prints no level of evidence anywhere, so `level` stays null: the grade is
        copied from the figure, not completed from a recommendation table that does
        not grade this branch.
        """
        by_floor = {
            action.at_least: action
            for action in get_measure(
                calculator.calculate(REFERENCE_PATIENT), KEY
            ).actions
        }
        assert (by_floor[4.0].clazz, by_floor[4.0].level) == ("IIb", None)
        assert (by_floor[6.0].clazz, by_floor[6.0].level) == ("IIa", None)

    def test_the_high_rung_crosses_both_actions_in_ascending_order(self, calculator):
        result = calculator.calculate(REFERENCE_PATIENT)
        assert_action(result, KEY, 4.0, ACTION_SOURCE)
        assert_action(result, KEY, 6.0, ACTION_SOURCE)
        assert [a.at_least for a in get_measure(result, KEY).actions] == [4.0, 6.0]

    def test_the_action_clause_is_carried_into_the_interpretation(self, calculator):
        measure = get_measure(calculator.calculate(REFERENCE_PATIENT), KEY)
        assert measure.interpretation == (
            "5-year risk of sudden cardiac death: 7.86% — high. "
            "ICD may be considered; ICD should be considered."
        )

    def test_the_low_rung_interpretation_claims_no_action(self, calculator):
        measure = get_measure(calculator.calculate(LOW_RISK_PATIENT), KEY)
        assert measure.interpretation == (
            "5-year risk of sudden cardiac death: 1.24% — low."
        )
        assert "ICD" not in measure.interpretation


class TestWallThicknessCapDisclosure:
    """Spec §2 C: the cap is on an input, so the ledger states it once.

    The 35 mm cap is part of the published model, so it stays a clamp rather than
    a validation error. `model_capped_value` is retired with it: the capped number
    is the `used_value` of the `max_wall_thickness` row, and the derivation prose
    carries the clinical reason. An Assumption beside that row would state one
    fact twice.
    """

    def test_the_module_cap_is_35_mm(self):
        """The test's manual recomputation and the module must cap at the same number."""
        assert _MAX_WALL_THICKNESS_CAP == 35

    def test_max_wall_thickness_above_the_cap_is_ledged_at_the_capped_value(self, calculator):
        result = calculator.calculate(_valid_data({"max_wall_thickness": 45.0}))
        entry = ledger_entry(result, "max_wall_thickness")

        assert entry.state == "supplied"
        assert entry.value == 45.0
        assert entry.unit == "mm"
        assert entry.used_value == 35.0
        assert entry.used_unit == "mm"
        assert "45 mm" in entry.derivation
        assert "35 mm" in entry.derivation
        assert "published HCM Risk-SCD model" in entry.derivation
        assert "does not raise the reported risk" in entry.derivation

    def test_no_model_capped_value_assumption_is_emitted(self, calculator):
        result = calculator.calculate(CAPPED_PATIENT)
        assert not [a for a in result.assumptions if a.kind == "model_capped_value"]

    def test_a_thickness_at_or_below_the_cap_is_ledged_unchanged(self, calculator):
        for thickness in (15.0, 35.0):
            entry = ledger_entry(
                calculator.calculate(_valid_data({"max_wall_thickness": thickness})),
                "max_wall_thickness",
            )
            assert entry.value == thickness
            assert entry.used_value == thickness
            assert entry.derivation is None

    def test_the_cap_does_not_change_the_reported_risk(self, calculator):
        """50 mm and 35 mm are the same patient to this model, and the value says so."""
        assert_value(calculator.calculate(CAPPED_PATIENT), KEY, 2.67)
        assert_value(
            calculator.calculate(_valid_data({"max_wall_thickness": 35.0})), KEY, 2.67
        )


class TestMeasureDeclaration:
    def test_measure_identity_matches_appendix_a(self):
        spec = SCD_RISK_5Y
        assert spec.key == KEY
        assert spec.unit == "percent"
        assert spec.direction == "higher_is_worse"
        assert spec.horizon == "5y"
        assert spec.precision == 2

    def test_one_measure_is_declared_and_it_is_the_headline(self, calculator):
        assert len(calculator.measures) == 1
        assert calculator.headline == KEY

    def test_the_measure_cannot_return_null(self, calculator):
        """No `null_reason` is declared, and the ends of the input space prove it.

        Every field is required, the coefficients are finite and the survival
        complement is defined for every prognostic index the input model accepts, so
        this measure's published domain has no gap (design §5.4).
        """
        assert SCD_RISK_5Y.null_reason is None
        youngest = _valid_data({"age": 115, "max_wall_thickness": 15.0,
                                "la_diameter": 30.0, "max_lvot_gradient": 10.0})
        for patient in (youngest, REFERENCE_PATIENT):
            assert get_measure(calculator.calculate(patient), KEY).value is not None


class TestEnvelopeShape:
    def test_result_is_a_risk_result_with_one_measure(self, calculator):
        result = calculator.calculate(REFERENCE_PATIENT)
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "hcm_risk_scd"
        assert len(result.scores) == 1
        assert result.headline == KEY

    def test_audit_is_null(self, calculator):
        """Design §18 decision 12: no per-item breakdown is published for this score."""
        assert calculator.calculate(REFERENCE_PATIENT).audit is None

    def test_no_sentinel_band_string_survives(self, calculator):
        dumped = calculator.calculate(REFERENCE_PATIENT).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped

    def test_no_warning_is_emitted(self, calculator):
        """The band ladder is published, so the base's standing warning cannot fire."""
        for patient in (LOW_RISK_PATIENT, REFERENCE_PATIENT, CAPPED_PATIENT):
            assert calculator.calculate(patient).warnings == []

    def test_guideline_is_anchored_to_the_cardiomyopathy_episode(self, calculator):
        """Task 29 read `ehad194`: `fig_ehad194-f16` is the node that prints the
        <4 / >=4 to <6 / >=6 categories with the ICD class attached to each, so it
        is both the bands node and the recommendation node, and
        `chk_062_13_d51a88dc` is where the score is named and described."""
        guideline = calculator.calculate(REFERENCE_PATIENT).guideline
        assert guideline.episode == "ehad194"
        assert guideline.definition == cites("chk_062_13_d51a88dc")
        assert guideline.bands == cites("fig_ehad194-f16")
        assert cites("fig_ehad194-f16") in guideline.recommendation
        assert cites("tbl_ehad194-ILT23") in guideline.recommendation


class TestReferenceVerification:
    """Manual verification against reference implementation."""

    def _manual_risk(self, age, mwt, la, lvot, fh, nsvt, syncope):
        """Compute expected risk manually."""
        mwt = min(mwt, _MAX_WALL_THICKNESS_CAP)
        pi = (
            _COEFF_MAX_WALL_THICKNESS * mwt
            + _COEFF_MAX_WALL_THICKNESS_SQ * (mwt ** 2)
            + _COEFF_LA_DIAMETER * la
            + _COEFF_MAX_LVOT_GRADIENT * lvot
            + _COEFF_FAMILY_HISTORY_SCD * fh
            + _COEFF_NSVT * nsvt
            + _COEFF_UNEXPLAINED_SYNOPE * syncope
            + _COEFF_AGE * age
        )
        return (1 - _BASELINE_SURVIVAL ** math.exp(pi)) * 100

    def test_reference_example_moderate_risk(self):
        expected = self._manual_risk(30, 25, 45, 50, 0, 0, 1)
        result = HcmRiskScdCalculator().calculate(REFERENCE_PATIENT)
        assert abs(get_measure(result, KEY).value - expected) < 0.01

    def test_all_risk_factors_positive(self):
        expected = self._manual_risk(25, 30, 50, 80, 1, 1, 1)
        result = HcmRiskScdCalculator().calculate(_valid_data({
            "age": 25, "max_wall_thickness": 30.0, "la_diameter": 50.0,
            "max_lvot_gradient": 80.0, "family_history_scd": True,
            "nsvt": True, "unexplained_syncope": True,
        }))
        assert abs(get_measure(result, KEY).value - expected) < 0.01

    def test_wall_thickness_cap_verification(self):
        """Wall thickness > 35 is capped in manual calc too."""
        expected = self._manual_risk(30, 40, 40, 30, 0, 0, 0)
        result = HcmRiskScdCalculator().calculate(_valid_data({"max_wall_thickness": 40.0}))
        assert abs(get_measure(result, KEY).value - expected) < 0.01


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "hcm_risk_scd"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is HcmRiskScdInput

    def test_description_keeps_the_low_band_guidance(self, calculator):
        """"ICD generally not indicated" is guidance about the band, not an assertion
        about this patient, so it stays in the description rather than becoming an
        action every patient crosses - and it stays conditional.

        Figure 16 branches on clinical risk factors as well as on the percentage: a
        patient below 4% with >=1 risk factor is routed to "ICD (Class IIb)". A flat
        "below 4%: not indicated" would tell a caller the low band needs no ICD
        discussion at all, which is not what the cited figure prints.
        """
        assert "generally not indicated" in calculator.description
        assert "below 4% an ICD is generally not indicated" not in calculator.description
        assert "no clinical risk factor" in calculator.description

    def test_schema_lists_the_input_fields(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert "max_wall_thickness" in properties
        assert "unexplained_syncope" in properties
