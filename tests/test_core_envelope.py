"""Contract tests for the output envelope types in `cardioriskmcp.core.envelope`.

Every case named in the plan's Task 1 Step 1 is pinned here, plus the cross-field
rules the spec states directly (design §4, §5.3, §5.4, §6.5, §17.2(1-4)).
"""

import pytest
from pydantic import BaseModel, ValidationError

from cardioriskmcp.core.envelope import (
    CONTRACT_VERSION,
    Action,
    Assumption,
    AssumptionKind,
    Guideline,
    Measure,
    Provenance,
    RiskResult,
    Variable,
    Warning,
)
from cardioriskmcp.core.warning_codes import WARNING_CODES


class DummyAudit(BaseModel):
    """Stand-in for a calculator's typed audit model (spec §13)."""

    item_points: dict[str, int]


def make_measure(**overrides) -> Measure:
    """A minimal valid measure: unbanded, no actions, no interpretation."""
    fields = dict(
        key="cvd_risk_10y",
        label="10-year risk of fatal and non-fatal atherothrombotic CVD",
        value=3.7,
        unit="percent",
        direction="higher_is_worse",
        horizon="10y",
    )
    fields.update(overrides)
    return Measure(**fields)


def _variable(**overrides) -> dict:
    """A minimal valid ledger entry: a supplied scalar, nothing rescaled (design §4.2)."""
    entry = dict(
        field="age",
        label="Age",
        state="supplied",
        value=67,
        unit=None,
        used_value=67,
        used_unit=None,
        derivation=None,
    )
    entry.update(overrides)
    return entry


def _provenance() -> Provenance:
    return Provenance(
        # The real constant, not a literal: a test that re-typed the version would
        # pin the test, not the contract.
        contract_version=CONTRACT_VERSION,
        package_version="test",
        corpus_stamp="esc-index/0000000000",
    )


def make_result(**overrides) -> RiskResult:
    """A minimal valid envelope: one measure, one ledger entry, no audit, no disclosure."""
    fields = dict(
        calculator_id="score2",
        provenance=_provenance(),
        guideline=Guideline(episode="ehab484", bands="tbl_ehab484-T5"),
        headline="cvd_risk_10y",
        scores=[make_measure()],
        variables=[_variable()],
    )
    fields.update(overrides)
    return RiskResult(**fields)


# --------------------------------------------------------------------------
# Step 1: minimal round trip
# --------------------------------------------------------------------------

def test_minimal_result_round_trips_through_model_dump():
    result = make_result()
    dumped = result.model_dump()

    assert dumped["calculator_id"] == "score2"
    assert dumped["headline"] == "cvd_risk_10y"
    assert dumped["guideline"] == {
        "episode": "ehab484",
        "definition": None,
        "bands": "tbl_ehab484-T5",
        "recommendation": None,
        "primary_publication": None,
        # `title` and `edition` are filled by the result assembly, not by a
        # hand-written declaration: a directly-constructed `Guideline` has neither.
        "title": None,
        "edition": None,
    }
    assert dumped["audit"] is None
    assert dumped["assumptions"] == []
    assert dumped["warnings"] == []
    assert dumped["scores"][0]["key"] == "cvd_risk_10y"
    assert dumped["variables"][0]["field"] == "age"

    assert RiskResult.model_validate(dumped) == result


def test_audit_keeps_its_subclass_fields_through_model_dump():
    audit = DummyAudit(item_points={"age": 1, "sbp": 2})
    result = make_result(audit=audit)

    assert result.audit is audit or result.audit.item_points == {"age": 1, "sbp": 2}
    assert result.model_dump()["audit"] == {"item_points": {"age": 1, "sbp": 2}}


def test_measure_carries_its_optional_fields_when_set():
    measure = make_measure(
        outcome="fatal_and_non_fatal_cvd",
        band="low_to_moderate",
        band_scale=["low_to_moderate", "high", "very_high"],
        band_thresholds=[2.5, 7.5],
        actions=[
            Action(
                at_least=5.0,
                action="consider blood pressure lowering treatment",
                source="tbl_ehab484-T23",
                clazz="IIa",
                level="C",
            ),
            Action(
                at_least=7.5,
                action="blood pressure lowering treatment is recommended",
                source="tbl_ehx419-T3",
            ),
        ],
        interpretation="10-year risk of fatal and non-fatal atherothrombotic CVD: 3.7%.",
    )

    assert measure.model_dump()["band_scale"] == ["low_to_moderate", "high", "very_high"]
    assert measure.model_dump()["band_thresholds"] == [2.5, 7.5]
    # A graded action carries `clazz`/`level`; an ungraded one carries both as null
    # rather than dropping the keys, so a consumer reads one shape.
    assert measure.model_dump()["actions"] == [
        {
            "at_least": 5.0,
            "action": "consider blood pressure lowering treatment",
            "source": "tbl_ehab484-T23",
            "clazz": "IIa",
            "level": "C",
        },
        {
            "at_least": 7.5,
            "action": "blood pressure lowering treatment is recommended",
            "source": "tbl_ehx419-T3",
            "clazz": None,
            "level": None,
        },
    ]


def test_an_action_may_carry_a_class_that_the_source_prints_alone():
    """Figure 9 of the 2022 ESC/ERS PH guidelines prints "(Class IIa)", no level.

    Completing the level from elsewhere would attribute an evidence grade the
    guideline did not give, so the shape that ships is the shape that is printed.
    """
    action = Action(
        at_least=2.5,
        action="add an intravenous prostacyclin analogue",
        source="fig_ehac237-f9",
        clazz="IIa",
    )
    assert action.level is None


def test_a_level_never_travels_without_its_class():
    with pytest.raises(ValidationError):
        Action(
            at_least=2.5,
            action="add an intravenous prostacyclin analogue",
            source="fig_ehac237-f9",
            level="C",
        )


def test_guideline_fields_are_all_optional():
    assert Guideline().model_dump() == {
        "episode": None,
        "definition": None,
        "bands": None,
        "recommendation": None,
        "primary_publication": None,
        "title": None,
        "edition": None,
    }


def test_result_is_frozen():
    result = make_result()
    with pytest.raises(ValidationError):
        result.calculator_id = "other"
    with pytest.raises(ValidationError):
        result.headline = "hf_risk_10y"


# --------------------------------------------------------------------------
# Step 1: scores[] invariants
# --------------------------------------------------------------------------

def test_scores_rejects_an_empty_list():
    with pytest.raises(ValidationError):
        make_result(scores=[])


def test_duplicate_measure_keys_are_rejected():
    with pytest.raises(ValidationError):
        make_result(scores=[make_measure(), make_measure()])


def test_variables_rejects_an_empty_list():
    """An empty ledger means the base failed: every calculator has an input field (§10 K)."""
    with pytest.raises(ValidationError):
        make_result(variables=[])


def test_a_result_without_a_ledger_is_rejected():
    """`variables` is required, not optional and not behind a flag (design §4.1)."""
    with pytest.raises(ValidationError):
        RiskResult(
            calculator_id="score2",
            provenance=_provenance(),
            guideline=Guideline(episode="ehab484", bands="tbl_ehab484-T5"),
            headline="cvd_risk_10y",
            scores=[make_measure()],
        )


def test_headline_must_name_a_measure_key():
    with pytest.raises(ValidationError):
        make_result(headline="hf_risk_10y")


def test_headline_is_accepted_when_it_names_a_key():
    two = [make_measure(), make_measure(key="hf_risk_10y", horizon="10y")]
    assert make_result(scores=two, headline="hf_risk_10y").headline == "hf_risk_10y"


# --------------------------------------------------------------------------
# Step 1: band triple invariants (spec §6.5, §17.2(3-4))
# --------------------------------------------------------------------------

def test_band_without_band_scale_is_rejected():
    with pytest.raises(ValidationError):
        make_measure(band="high")


def test_band_must_be_a_member_of_band_scale():
    with pytest.raises(ValidationError):
        make_measure(
            band="severe",
            band_scale=["low_to_moderate", "high", "very_high"],
            band_thresholds=[2.5, 7.5],
        )


def test_null_band_requires_null_band_scale():
    with pytest.raises(ValidationError):
        make_measure(band_scale=["low", "high"], band_thresholds=[1.0])


def test_band_thresholds_length_must_be_band_scale_length_minus_one():
    with pytest.raises(ValidationError):
        make_measure(
            band="high",
            band_scale=["low", "moderate", "high"],
            band_thresholds=[1.0],
        )
    with pytest.raises(ValidationError):
        make_measure(
            band="high",
            band_scale=["low", "moderate", "high"],
            band_thresholds=[1.0, 2.0, 3.0],
        )


def test_single_rung_ladder_has_no_thresholds():
    measure = make_measure(band="only", band_scale=["only"], band_thresholds=[])
    assert measure.band_thresholds == []


def test_band_triple_is_accepted_when_consistent():
    measure = make_measure(
        band="moderate",
        band_scale=["high", "moderate", "low"],
        band_thresholds=[-10.0, 5.0],
        direction="higher_is_better",
    )
    assert measure.band_scale == ["high", "moderate", "low"]
    assert measure.band_thresholds == [-10.0, 5.0]


# --------------------------------------------------------------------------
# Step 1: horizon pattern (spec §5.3)
# --------------------------------------------------------------------------

@pytest.mark.parametrize(
    "horizon",
    [
        "in_hospital",
        "lifetime",
        "not_time_indexed",
        "30d",
        "40d",
        "2.5m",
        "6m",
        "11.9m",
        "1y",
        "3y",
        "10y",
        "30y",
    ],
)
def test_canonical_horizons_are_accepted(horizon):
    assert make_measure(horizon=horizon).horizon == horizon


@pytest.mark.parametrize("horizon", ["10", "years", "10years", "10Y", "1y_extra", ""])
def test_horizons_outside_the_pattern_are_rejected(horizon):
    with pytest.raises(ValidationError):
        make_measure(horizon=horizon)


@pytest.mark.parametrize("horizon", ["12m", "18m", "100m"])
def test_horizons_expressible_in_years_are_rejected(horizon):
    """The pattern accepts these; the canonicalization rule does not (design §5.3)."""
    with pytest.raises(ValidationError):
        make_measure(horizon=horizon)


@pytest.mark.parametrize(
    "horizon,accepted_spelling",
    [("12m", "1y"), ("18m", "1.5y"), ("24m", "2y")],
)
def test_horizon_error_names_the_accepted_spelling(horizon, accepted_spelling):
    with pytest.raises(ValidationError) as excinfo:
        make_measure(horizon=horizon)
    assert horizon in str(excinfo.value)
    assert accepted_spelling in str(excinfo.value)


# --------------------------------------------------------------------------
# Step 1: value None requires an explanation (spec §5.4)
# --------------------------------------------------------------------------

def test_null_value_requires_an_interpretation():
    with pytest.raises(ValidationError):
        make_measure(value=None)


def test_null_value_with_a_reason_is_accepted():
    measure = make_measure(
        value=None,
        band=None,
        interpretation="10-year risk of fatal and non-fatal atherothrombotic CVD: not available — age outside the published lifetable.",
    )
    assert measure.value is None


# --------------------------------------------------------------------------
# Step 1: literal vocabularies and the warning-code boundary
# --------------------------------------------------------------------------

@pytest.mark.parametrize("unit", ["percent", "points", "years", "ratio"])
def test_declared_units_are_accepted(unit):
    assert make_measure(unit=unit).unit == unit


@pytest.mark.parametrize("unit", ["mmHg", "mg/dl", "PERCENT", ""])
def test_undeclared_units_are_rejected(unit):
    with pytest.raises(ValidationError):
        make_measure(unit=unit)


@pytest.mark.parametrize("direction", ["higher_is_worse", "higher_is_better"])
def test_declared_directions_are_accepted(direction):
    assert make_measure(direction=direction).direction == direction


@pytest.mark.parametrize("direction", ["lower_is_worse", "worse"])
def test_undeclared_directions_are_rejected(direction):
    with pytest.raises(ValidationError):
        make_measure(direction=direction)


def test_warning_accepts_an_unregistered_code_at_the_model_level():
    """The registered-vocabulary check belongs to the contract suite (spec §17.2(11))."""
    warning = Warning(code="invented_code", message="something the model must not invent")
    assert warning.code == "invented_code"
    assert warning.message == "something the model must not invent"


def test_assumption_records_what_the_calculator_decided():
    assumption = Assumption(
        kind="defaulted_selector",
        field="years",
        value=10,
        reason="years not supplied; SMART2 default of 10 years used for the headline",
    )
    assert assumption.model_dump() == {
        "kind": "defaulted_selector",
        "field": "years",
        "value": 10,
        "reason": "years not supplied; SMART2 default of 10 years used for the headline",
    }


@pytest.mark.parametrize(
    "kind",
    [
        "defaulted_selector",
        "result_clamped",
        "applied_factor",
        "ladder_selected",
    ],
)
def test_declared_assumption_kinds_are_accepted(kind):
    assert Assumption(kind=kind, field="years", value=10, reason="defaulted").kind == kind


def test_unit_interpreted_is_retired_from_the_assumption_kinds():
    """Design §6.3: the ledger states the supply scale, the used scale and the factor,
    so the kind is deleted outright — no alias, no deprecated member (design §3)."""
    assert "unit_interpreted" not in AssumptionKind.__args__


def test_imputed_input_is_retired_from_the_assumption_kinds():
    """Spec §3: where an absent input's value came from is a ledger fact, so the
    kind is deleted outright — `state="imputed"` carries it (spec §4.2, §4.3)."""
    assert "imputed_input" not in AssumptionKind.__args__


def test_model_capped_value_is_retired_from_the_assumption_kinds():
    """Spec §2 decision C: a cap on an input is that row's `used_value` and
    derivation prose, so the kind is deleted outright — an Assumption beside the
    row would state one fact twice."""
    assert "model_capped_value" not in AssumptionKind.__args__


def test_undeclared_assumption_kind_is_rejected():
    with pytest.raises(ValidationError):
        Assumption(kind="invented_kind", field="years", value=10, reason="nope")


def test_ladder_selected_records_a_context_keyed_ladder_that_was_not_defaulted():
    """design §6.4: `score2.age` is required and never defaulted, so the record that
    says which ladder was chosen needs its own kind; `defaulted_selector` keeps its
    honest meaning of "a selector was not supplied and this default moved"."""
    assumption = Assumption(
        kind="ladder_selected",
        field="age",
        value="under_50",
        reason="band ladder for 'cvd_risk_10y' selected by bucket 'under_50' of input field 'age'",
    )
    assert assumption.value == "under_50"


# --------------------------------------------------------------------------
# The resolved-variable ledger entry (design §4.2)
# --------------------------------------------------------------------------

def test_variable_accepts_a_supplied_quantity():
    """The common case: nothing was rescaled, so `used_value` repeats `value`
    and `derivation` is null (design §4.2 rule 1)."""
    variable = Variable(**_variable(unit="years", used_unit="years"))

    assert variable.model_dump() == {
        "field": "age",
        "label": "Age",
        "state": "supplied",
        "value": 67,
        "unit": "years",
        "used_value": 67,
        "used_unit": "years",
        "derivation": None,
    }


@pytest.mark.parametrize(
    "state,overrides",
    [
        ("supplied", {}),
        ("defaulted", {"value": None, "derivation": "not supplied; the model default was used"}),
        (
            "imputed",
            {"value": None, "used_value": 68, "derivation": "not supplied; imputed at the cohort median"},
        ),
        ("not_supplied", {"value": None, "used_value": None}),
        ("ignored", {"used_value": None, "derivation": "not used: another field satisfied the criterion"}),
    ],
)
def test_declared_variable_states_are_accepted(state, overrides):
    assert Variable(**_variable(state=state, **overrides)).state == state


@pytest.mark.parametrize("state", ["invented_state", "Supplied", "not-supplied", ""])
def test_variable_state_outside_the_closed_vocabulary_is_rejected(state):
    with pytest.raises(ValidationError):
        Variable(**_variable(state=state))


def test_ignored_state_requires_a_non_null_value_and_null_used_value():
    """design §5: the discarded number is the point, and the model used nothing."""
    with pytest.raises(ValidationError):
        Variable(**_variable(state="ignored", value=None, used_value=None, derivation="not used"))
    with pytest.raises(ValidationError):
        Variable(**_variable(state="ignored", used_value=67, derivation="not used"))

    ignored = Variable(
        **_variable(
            state="ignored", value=60, used_value=None, derivation="not used: another field counted it"
        )
    )
    assert (ignored.value, ignored.used_value, ignored.used_unit) == (60, None, None)


def test_not_supplied_state_requires_a_null_value():
    """design §6.2: an absent field has no raw value to echo."""
    with pytest.raises(ValidationError):
        Variable(**_variable(state="not_supplied", used_value=None))


# --------------------------------------------------------------------------
# Disclosure lists on the envelope
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# The registered warning-code vocabulary (core/warning_codes.py)
# --------------------------------------------------------------------------

SEEDED_WARNING_CODES = {
    "no_published_risk_categories",
    "result_clamped",
    "applied_factor",
    "defaulted_selector",
    "saturation_risk",
    "do_not_sum_with_score2_cvd",
    "scales_disagree",
    "sub_criteria_disagreed",
    "clinician_override",
    "guideline_gap",
    "value_not_available",
    "no_esc_anchor",
}


def test_unit_interpreted_is_retired_from_the_warning_codes():
    """The code retired with the kind it named (design §6.3): the vocabulary drops it."""
    assert "unit_interpreted" not in WARNING_CODES


def test_imputed_input_is_retired_from_the_warning_codes():
    """Spec §3, decision D: the ledger states the imputed numbers, so the code that
    named them in prose goes with the kind — no alias, no deprecated member."""
    assert "imputed_input" not in WARNING_CODES


def test_model_capped_value_is_retired_from_the_warning_codes():
    """Spec §2 decision C: the code retired with the kind it named — an input cap
    is a `Derivation` row, so the vocabulary drops the name outright."""
    assert "model_capped_value" not in WARNING_CODES


def test_warning_codes_is_a_frozenset_of_snake_case_codes():
    assert isinstance(WARNING_CODES, frozenset)
    assert all(code.islower() and " " not in code for code in WARNING_CODES)


def test_seeded_warning_codes_are_registered():
    """Tasks 7-26 add codes; the seed set from the plan must never disappear."""
    assert SEEDED_WARNING_CODES <= WARNING_CODES


def test_assumptions_and_warnings_are_carried_on_the_envelope():
    result = make_result(
        assumptions=[
            Assumption(kind="defaulted_selector", field="outcome", value="total_cvd", reason="default")
        ],
        warnings=[
            Warning(
                code="no_published_risk_categories",
                message="No published risk categories exist for cvd_risk_10y.",
            )
        ],
    )
    dumped = result.model_dump()
    assert dumped["assumptions"][0]["kind"] == "defaulted_selector"
    assert dumped["warnings"][0]["code"] == "no_published_risk_categories"
