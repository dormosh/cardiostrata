"""Tests for the `BaseCalculator` template method in `cardioriskmcp/core/base.py`.

Design §10.1 moves envelope assembly, precision rounding, band resolution, action
selection, interpretation generation, headline resolution and envelope
self-validation into the base; a calculator declares `MeasureSpec`s and returns a
`Computation` of raw values. Everything pinned here is the base's behaviour,
exercised on a `DummyCalculator` defined in this file rather than on a real
calculator — the migration tasks own the real ones.

The five cases the plan names for Task 5 Step 1 are: a missing measure key, an
extra measure key, rounding to the declared precision, a `ByInput` ladder
selecting on the validated input and recording the bucket, and the key-set check
raising before any result is built. The rest of the file pins the assembly the
later tasks call by: band triples, action crossing, the four interpretation
templates (design §8.2), the `no_published_risk_categories` warning the base emits
from a `NoBandsPublished(reason=...)` declaration and the same code a calculator may
not write by hand, the `null_reason` a measure able to return null must declare, and
headline resolution from a string or a callable.

The last section is Task 6: the shared envelope assertions in
`tests/helpers/envelope.py`, exercised against the same `DummyCalculator` result.
Every migration task rewrites its calculator's assertions onto those helpers, so
their pass paths and their failure messages are pinned here rather than 33 times
over.

Task 27 adds the phase split: input validation raises `ValidationError`, and every
failure of the assembly phase raises `ResultContractError` with the pydantic cause
preserved, which is what lets the registry label the two differently (design §11).
The contract-check assertions therefore name `ResultContractError`, the type raised
at this layer.

The resolved-variable ledger section breaks the dummy-only rule once, on purpose:
the claim that the ledger lists every supplied field in input-model declaration
order is a claim about a real input model, so it is pinned against `cha2ds2_vasc`
— all-required, seven fields, nothing absent to reason about. The state rules that
the dummy's own model can express stay on the dummy.

Variants subclass `DummyCalculator` and override only the declaration or the
values they are about.
"""

from typing import Annotated

import pytest
from pydantic import BaseModel, BeforeValidator, Field, ValidationError

from tests.helpers.envelope import (
    assert_action,
    assert_band,
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)

from cardioriskmcp.calculators.cha2ds2_vasc import (
    Cha2ds2VascCalculator,
    Cha2ds2VascInput,
)
from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    Derivation,
    IgnoredField,
    ImputedField,
    normalize_sex,
)
from cardioriskmcp.core.declaration import (
    NOT_APPLICABLE,
    Band,
    BandLadder,
    BucketLadder,
    ByInput,
    MeasureSpec,
    NoBandsPublished,
)
from cardioriskmcp.core.envelope import (
    Action,
    Assumption,
    Guideline,
    Measure,
    ResultContractError,
    RiskResult,
    Variable,
    Warning,
)

# ---------------------------------------------------------------------------
# Declarations the DummyCalculator assembles from
# ---------------------------------------------------------------------------

POINTS_LADDER = BandLadder(bands=[Band(slug="low", at_least=None), Band(slug="high", at_least=2)])

# design §6.4's context-keyed ladder, stated the way `score2` declares it.
AGE_LADDER = ByInput(
    field="age",
    bucket=lambda age: "under_50" if age < 50 else "age_50_69",
    ladders={
        "under_50": BucketLadder(
            band=BandLadder(
                bands=[
                    Band(slug="low_to_moderate", at_least=None),
                    Band(slug="high", at_least=2.5),
                    Band(slug="very_high", at_least=7.5),
                ]
            )
        ),
        "age_50_69": BucketLadder(
            band=BandLadder(
                bands=[
                    Band(slug="low_to_moderate", at_least=None),
                    Band(slug="high", at_least=5.0),
                    Band(slug="very_high", at_least=10.0),
                ]
            )
        ),
    },
)

UNBANDED_REASON = "the test source publishes an event rate, not named strata"
OTHER_UNBANDED_REASON = "a different published gap"


class DummyInput(CalculatorInput):
    age: int
    sex: str = "male"


class DummyAudit(BaseModel):
    item_points: dict[str, int]


def measure_spec(key: str, **overrides) -> MeasureSpec:
    """A minimal valid declaration for `key`: percent, 2 dp, banded, no outcome."""
    fields = dict(
        key=key,
        label=key.replace("_", " "),
        unit="percent",
        direction="higher_is_worse",
        horizon="10y",
        precision=2,
        bands=POINTS_LADDER,
    )
    fields.update(overrides)
    return MeasureSpec(**fields)


class DummyCalculator(BaseCalculator[DummyInput]):
    """One measure per band state, plus actions, audit and a headline pointer."""

    guideline = Guideline(episode="ep_dummy", bands="tbl_dummy")
    measures = (
        measure_spec("risk_percent", label="Risk percent", outcome="death", bands=AGE_LADDER),
        measure_spec(
            "total_points",
            label="Total points",
            unit="points",
            horizon="not_time_indexed",
            precision=0,
            actions=[Action(at_least=2, action="treat", source="tbl_dummy")],
        ),
        measure_spec(
            "hazard_ratio",
            label="Hazard ratio",
            unit="ratio",
            direction="higher_is_better",
            horizon="not_time_indexed",
            precision=4,
            bands=NOT_APPLICABLE,
        ),
        measure_spec(
            "unbanded_risk",
            label="Unbanded risk",
            horizon="5y",
            precision=1,
            bands=NoBandsPublished(reason=UNBANDED_REASON),
        ),
    )
    headline = "risk_percent"
    computed_values: dict[str, float | None] = {
        "risk_percent": 4.5678,
        "total_points": 2.4,
        "hazard_ratio": 0.876543,
        "unbanded_risk": 12.345,
    }

    @property
    def name(self) -> str:
        return "dummy"

    @property
    def description(self) -> str:
        return "A dummy calculator for base-class tests."

    def get_input_model(self) -> type[DummyInput]:
        return DummyInput

    def _compute(self, p: DummyInput) -> Computation:
        return Computation(
            values=dict(self.computed_values),
            audit=DummyAudit(item_points={"a": 1}),
        )


@pytest.fixture
def dummy() -> DummyCalculator:
    return DummyCalculator()


@pytest.fixture
def result(dummy: DummyCalculator) -> RiskResult:
    return dummy.calculate({"age": 49})


def scores_of(result: RiskResult) -> dict[str, Measure]:
    """Measures by key: array position carries no meaning in this contract (design §5.1)."""
    return {measure.key: measure for measure in result.scores}


# ---------------------------------------------------------------------------
# Step 1: the measure-key set is asserted before anything is assembled
# ---------------------------------------------------------------------------

def test_a_missing_measure_key_raises_naming_it():
    class MissingKeyCalculator(DummyCalculator):
        computed_values = {
            "total_points": 1.0,
            "hazard_ratio": 1.0,
            "unbanded_risk": 1.0,
        }

    with pytest.raises(ResultContractError) as excinfo:
        MissingKeyCalculator().calculate({"age": 50})
    assert "risk_percent" in str(excinfo.value)


def test_an_extra_measure_key_raises_naming_it():
    class ExtraKeyCalculator(DummyCalculator):
        computed_values = dict(
            DummyCalculator.computed_values, invented_measure=1.0
        )

    with pytest.raises(ResultContractError) as excinfo:
        ExtraKeyCalculator().calculate({"age": 50})
    assert "invented_measure" in str(excinfo.value)


def test_the_key_set_is_checked_before_any_result_is_built():
    """The key error wins over every other assembly error.

    The returned values are wrong twice over — `alpha` is missing and `beta` is
    undeclared — and `beta` is null with no `null_reason` declared, which would
    also raise. Naming both declared and undeclared keys proves the set check
    runs first, so a calculator cannot get a half-built envelope out of a
    mismatched `_compute`.
    """

    class MismatchedCalculator(DummyCalculator):
        measures = (measure_spec("alpha"),)
        headline = "alpha"
        computed_values = {"beta": None}

    with pytest.raises(ResultContractError) as excinfo:
        MismatchedCalculator().calculate({"age": 50})
    assert "alpha" in str(excinfo.value)
    assert "beta" in str(excinfo.value)


# ---------------------------------------------------------------------------
# Precision rounding (design §10.1)
# ---------------------------------------------------------------------------

def test_each_value_is_rounded_to_its_own_declared_precision(result: RiskResult):
    scores = scores_of(result)
    assert scores["risk_percent"].value == 4.57
    assert scores["total_points"].value == 2.0
    assert scores["hazard_ratio"].value == 0.8765
    assert scores["unbanded_risk"].value == 12.3


def test_rounding_happens_before_the_band_is_resolved():
    """A value that rounds onto a rung floor takes that rung (design §6.3)."""

    class RoundingCalculator(DummyCalculator):
        measures = (
            measure_spec("total_points", unit="points", precision=0, bands=POINTS_LADDER),
        )
        headline = "total_points"
        computed_values = {"total_points": 1.6}

    measure = RoundingCalculator().calculate({"age": 50}).scores[0]
    assert measure.value == 2.0
    assert measure.band == "high"


# ---------------------------------------------------------------------------
# Context-keyed ladders (design §6.4)
# ---------------------------------------------------------------------------

def test_a_by_input_ladder_selects_on_the_validated_input(dummy: DummyCalculator):
    under_50 = scores_of(dummy.calculate({"age": 49}))["risk_percent"]
    at_50 = scores_of(dummy.calculate({"age": 50}))["risk_percent"]
    assert under_50.band_thresholds == [2.5, 7.5]
    assert at_50.band_thresholds == [5.0, 10.0]
    # The same value lands on different rungs because the two ladders differ, which
    # is the whole reason the bucket is disclosed (design §6.4).
    assert under_50.band == "high"
    assert at_50.band == "low_to_moderate"


def test_a_by_input_ladder_records_the_bucket_in_assumptions(dummy: DummyCalculator):
    ladders = [a for a in dummy.calculate({"age": 49}).assumptions if a.kind == "ladder_selected"]
    assert [(a.field, a.value) for a in ladders] == [("age", "under_50")]
    assert "risk_percent" in ladders[0].reason


def test_a_by_input_ladder_resolving_to_no_bands_still_records_the_bucket():
    """`grace2` and `prevent_cvd_base10y` key band *state* by `outcome` (design §6.4)."""

    class SexKeyedCalculator(DummyCalculator):
        measures = (
            measure_spec(
                "risk_percent",
                bands=ByInput(
                    field="sex",
                    bucket=lambda sex: sex,
                    ladders={
                        "male": BucketLadder(band=NoBandsPublished(reason=UNBANDED_REASON))
                    },
                ),
            ),
        )
        computed_values = {"risk_percent": 3.0}

    result = SexKeyedCalculator().calculate({"age": 50})
    assert [a.kind for a in result.assumptions] == ["ladder_selected"]
    assert result.assumptions[0].value == "male"
    assert result.scores[0].band is None
    assert [w.code for w in result.warnings] == ["no_published_risk_categories"]


# ---------------------------------------------------------------------------
# Band triples, actions and the four interpretation templates (design §6, §7, §8)
# ---------------------------------------------------------------------------

def test_a_banded_measure_carries_its_resolved_triple(result: RiskResult):
    measure = scores_of(result)["total_points"]
    assert (measure.band, measure.band_scale, measure.band_thresholds) == (
        "high",
        ["low", "high"],
        [2.0],
    )


def test_crossed_actions_are_listed_on_the_measure(result: RiskResult):
    measure = scores_of(result)["total_points"]
    assert [action.action for action in measure.actions] == ["treat"]


def test_uncrossed_actions_leave_the_list_empty_not_null():
    class LowCalculator(DummyCalculator):
        measures = (
            measure_spec(
                "total_points",
                unit="points",
                precision=0,
                bands=POINTS_LADDER,
                actions=[Action(at_least=2, action="treat", source="tbl_dummy")],
            ),
        )
        headline = "total_points"
        computed_values = {"total_points": 1.0}

    measure = LowCalculator().calculate({"age": 50}).scores[0]
    assert measure.actions == []
    assert measure.interpretation == "total points: 1.0 points — low."


def test_measures_with_no_declared_actions_carry_null(result: RiskResult):
    assert scores_of(result)["risk_percent"].actions is None


def test_the_banded_template_is_the_design_8_2_sentence(result: RiskResult):
    assert scores_of(result)["risk_percent"].interpretation == "Risk percent: 4.57% — high."


def test_the_action_clause_follows_the_band_clause(result: RiskResult):
    assert (
        scores_of(result)["total_points"].interpretation
        == "Total points: 2.0 points — high. treat."
    )


def test_the_no_bands_template_is_the_design_8_2_sentence(result: RiskResult):
    assert scores_of(result)["unbanded_risk"].interpretation == (
        "Unbanded risk: 12.3%. No published risk categories — do not categorise."
    )


def test_a_not_applicable_measure_gets_no_interpretation(result: RiskResult):
    """design §8.1: a hazard ratio's sentence would only restate label and value."""
    measure = scores_of(result)["hazard_ratio"]
    assert (measure.band, measure.band_scale, measure.band_thresholds) == (None, None, None)
    assert measure.interpretation is None


def test_a_not_applicable_measure_that_declares_actions_gets_the_sentence():
    """design §8.1 omits the sentence only for a NOT_APPLICABLE measure with no actions.

    A crossed action on a ratio still has to reach the caller, and the template is the
    ladder one minus the band clause, so nothing here is invented copy. Synthetic on
    purpose: no Appendix A row declares an action on a not-applicable measure.
    """

    class RatioWithActionCalculator(DummyCalculator):
        measures = (
            measure_spec(
                "hazard_ratio",
                label="Hazard ratio",
                unit="ratio",
                direction="higher_is_better",
                horizon="not_time_indexed",
                precision=4,
                bands=NOT_APPLICABLE,
                actions=[
                    Action(
                        at_least=1.0,
                        action="reconsider the regimen",
                        source="synthetic_node",
                    )
                ],
            ),
        )
        headline = "hazard_ratio"
        computed_values = {"hazard_ratio": 1.4}

    measure = RatioWithActionCalculator().calculate({"age": 50}).scores[0]
    assert (measure.band, measure.band_scale, measure.band_thresholds) == (None, None, None)
    assert [action.action for action in measure.actions] == ["reconsider the regimen"]
    assert measure.interpretation == "Hazard ratio: 1.4. reconsider the regimen."


# ---------------------------------------------------------------------------
# The standing warning the base emits from a NoBandsPublished declaration (§6.6)
# ---------------------------------------------------------------------------

def test_an_unbanded_measure_emits_the_standing_warning(result: RiskResult):
    [warning] = result.warnings
    assert warning.code == "no_published_risk_categories"
    assert "unbanded_risk" in warning.message
    assert UNBANDED_REASON in warning.message
    assert "Do not assign a risk category" in warning.message


def test_a_banded_measure_never_emits_the_standing_warning(result: RiskResult):
    for warning in result.warnings:
        for key in ("risk_percent", "total_points", "hazard_ratio"):
            assert key not in warning.message


def test_one_warning_per_distinct_reason_naming_every_affected_key():
    """`grace2` has three unbanded measures sharing one reason (design §6.6)."""

    class UnbandedPairCalculator(DummyCalculator):
        measures = (
            measure_spec(
                "first_unbanded", horizon="1y", bands=NoBandsPublished(reason=UNBANDED_REASON)
            ),
            measure_spec(
                "second_unbanded", horizon="3y", bands=NoBandsPublished(reason=UNBANDED_REASON)
            ),
            measure_spec(
                "other_unbanded", horizon="5y", bands=NoBandsPublished(reason=OTHER_UNBANDED_REASON)
            ),
        )
        headline = "first_unbanded"
        computed_values = {
            "first_unbanded": 1.0,
            "second_unbanded": 2.0,
            "other_unbanded": 3.0,
        }

    warnings = UnbandedPairCalculator().calculate({"age": 50}).warnings
    assert [w.code for w in warnings] == ["no_published_risk_categories"] * 2
    assert warnings[0].message.count(UNBANDED_REASON) == 1
    assert "first_unbanded" in warnings[0].message
    assert "second_unbanded" in warnings[0].message
    assert "other_unbanded" not in warnings[0].message
    assert "other_unbanded" in warnings[1].message


def test_a_calculator_cannot_write_the_base_s_standing_warning_itself():
    """Plan Global Constraint: a calculator never emits `no_published_risk_categories`.

    `DummyCalculator` declares one `NoBandsPublished` measure, so a hand-written copy
    of the code would put two standing warnings about `unbanded_risk` in one response.
    Invariant 12's exact form can see that shape, but the plan's constraint belongs at
    the mistake rather than in a later suite run. Other codes stay the calculator's
    channel (see `test_computation_assumptions_and_warnings_carry_through`).
    """

    class HandwrittenWarningCalculator(DummyCalculator):
        def _compute(self, p: DummyInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                warnings=[
                    Warning(
                        code="no_published_risk_categories",
                        message="No published risk categories exist for unbanded_risk.",
                    )
                ],
            )

    with pytest.raises(ResultContractError) as excinfo:
        HandwrittenWarningCalculator().calculate({"age": 50})
    assert "no_published_risk_categories" in str(excinfo.value)
    assert "NoBandsPublished" in str(excinfo.value)


# ---------------------------------------------------------------------------
# Null values (design §5.4, §8.2)
# ---------------------------------------------------------------------------

class NullWithoutReasonCalculator(DummyCalculator):
    """A measure that can return null but never says why: design §5.4 forbids it."""

    measures = (measure_spec("risk_percent", bands=POINTS_LADDER),)
    computed_values = {"risk_percent": None}


class NullWithReasonCalculator(NullWithoutReasonCalculator):
    measures = (
        measure_spec(
            "risk_percent",
            bands=POINTS_LADDER,
            null_reason="the calibration is published only for ages 40-59",
        ),
    )


def test_a_null_value_uses_the_declared_null_reason():
    measure = NullWithReasonCalculator().calculate({"age": 70}).scores[0]
    assert measure.value is None
    assert (measure.band, measure.band_scale, measure.band_thresholds) == (None, None, None)
    assert measure.interpretation == (
        "risk percent: not available — the calibration is published only for ages 40-59."
    )


def test_a_null_value_without_a_declared_reason_raises_naming_the_key():
    with pytest.raises(ResultContractError) as excinfo:
        NullWithoutReasonCalculator().calculate({"age": 70})
    assert "risk_percent" in str(excinfo.value)
    assert "null_reason" in str(excinfo.value)


# ---------------------------------------------------------------------------
# Headline resolution (design §5.1, §10.2)
# ---------------------------------------------------------------------------

def test_the_headline_is_the_declared_key(result: RiskResult):
    assert result.headline == "risk_percent"


def test_a_callable_headline_receives_the_validated_input():
    class SelectorCalculator(DummyCalculator):
        headline = staticmethod(lambda p: "total_points" if p.age >= 50 else "risk_percent")

    assert SelectorCalculator().calculate({"age": 50}).headline == "total_points"
    assert SelectorCalculator().calculate({"age": 49}).headline == "risk_percent"


def test_a_headline_naming_an_undeclared_key_is_rejected_by_the_envelope():
    """The envelope rejects it, and the base reports it as a contract failure.

    `RiskResult` raises a `ValidationError`, but the input already validated, so the
    base translates it to `ResultContractError` — the only way the registry can tell
    a caller's mistake from a calculator's defect (design §11).
    """

    class BadHeadlineCalculator(DummyCalculator):
        headline = "not_a_measure"

    with pytest.raises(ResultContractError) as excinfo:
        BadHeadlineCalculator().calculate({"age": 50})
    assert isinstance(excinfo.value.__cause__, ValidationError)
    assert "not_a_measure" in str(excinfo.value)


# ---------------------------------------------------------------------------
# The rest of the envelope
# ---------------------------------------------------------------------------

def test_calculator_id_guideline_and_audit_are_copied_onto_the_result(result: RiskResult):
    assert result.calculator_id == "dummy"
    assert result.guideline.episode == "ep_dummy"
    assert isinstance(result.audit, DummyAudit)
    assert result.audit.item_points == {"a": 1}
    assert result.model_dump()["audit"]["item_points"] == {"a": 1}


def test_computation_assumptions_and_warnings_carry_through():
    class DisclosingCalculator(DummyCalculator):
        measures = (measure_spec("risk_percent", label="Risk percent", bands=AGE_LADDER),)
        computed_values = {"risk_percent": 4.7}

        def _compute(self, p: DummyInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                assumptions=[
                    Assumption(
                        kind="defaulted_selector",
                        field="sex",
                        value="male",
                        reason="sex was not supplied",
                    )
                ],
                warnings=[Warning(code="guideline_gap", message="the source is silent here")],
            )

    result = DisclosingCalculator().calculate({"age": 55})
    assert [a.kind for a in result.assumptions] == ["defaulted_selector", "ladder_selected"]
    assert [w.code for w in result.warnings] == ["guideline_gap"]
    assert result.scores[0].interpretation.endswith(
        "4.7 sits just below the high threshold of 5.0."
    )


# ---------------------------------------------------------------------------
# Per-call measure sets: the `measures_for` hook (Task 11 ruling)
# ---------------------------------------------------------------------------


def test_measures_for_defaults_to_the_declared_tuple(dummy: DummyCalculator):
    assert dummy.measures_for(DummyInput(age=50)) is DummyCalculator.measures


def test_a_per_call_measure_set_drives_the_key_set_check():
    """The key-set assertion compares against the RESOLVED set, not the class tuple.

    `life_hf` declares `_on_proposed_regimen` twins that only exist for a call that
    supplied a proposal: for every other call those keys are absent from
    `measures_for`, and `_compute` correctly omits their values. A check against
    the class attribute would raise on the honest call.
    """

    class HorizonKeyedCalculator(DummyCalculator):
        base_specs = (
            measure_spec("risk_percent", label="Risk percent", bands=AGE_LADDER),
        )
        twin_spec = measure_spec("risk_percent_twin", label="Risk percent twin")
        measures = base_specs + (twin_spec,)
        headline = "risk_percent"

        def measures_for(self, p: DummyInput):
            return self.base_specs if p.age < 50 else self.measures

        def _compute(self, p: DummyInput) -> Computation:
            values = {"risk_percent": 4.5678}
            if p.age >= 50:
                values["risk_percent_twin"] = 1.0
            return Computation(values=values)

    under = HorizonKeyedCalculator().calculate({"age": 49})
    assert [m.key for m in under.scores] == ["risk_percent"]
    at_50 = HorizonKeyedCalculator().calculate({"age": 50})
    assert [m.key for m in at_50.scores] == ["risk_percent", "risk_percent_twin"]


def test_a_resolved_set_that_omits_a_produced_value_still_raises():
    """The hook is not an escape hatch: extra values are still named and rejected."""

    class StaleCalculator(DummyCalculator):
        measures = (measure_spec("alpha"), measure_spec("beta"))
        headline = "alpha"

        def measures_for(self, p: DummyInput):
            return (self.measures[0],)

        def _compute(self, p: DummyInput) -> Computation:
            return Computation(values={"alpha": 1.0, "beta": 2.0})

    with pytest.raises(ResultContractError) as excinfo:
        StaleCalculator().calculate({"age": 50})
    assert "beta" in str(excinfo.value)


def test_a_standing_warning_covers_only_the_measures_this_call_emits():
    """Invariant 12's grouping runs on the resolved set (design §6.6)."""

    class ConditionalUnbandedCalculator(DummyCalculator):
        measures = (
            measure_spec("risk_percent", label="Risk percent", bands=AGE_LADDER),
            measure_spec(
                "unbanded_risk",
                label="Unbanded risk",
                horizon="5y",
                precision=1,
                bands=NoBandsPublished(reason=UNBANDED_REASON),
            ),
        )
        headline = "risk_percent"

        def measures_for(self, p: DummyInput):
            return (
                (self.measures[0],) if p.age < 50 else self.measures
            )

        def _compute(self, p: DummyInput) -> Computation:
            values = {"risk_percent": 4.5678}
            if p.age >= 50:
                values["unbanded_risk"] = 12.345
            return Computation(values=values)

    under = ConditionalUnbandedCalculator().calculate({"age": 49})
    assert under.warnings == []
    at_50 = ConditionalUnbandedCalculator().calculate({"age": 50})
    assert [w.code for w in at_50.warnings] == ["no_published_risk_categories"]
    assert "unbanded_risk" in at_50.warnings[0].message


# ---------------------------------------------------------------------------
# Input validation is the base's first step
# ---------------------------------------------------------------------------

def test_input_validation_runs_before_compute(dummy: DummyCalculator):
    with pytest.raises(ValidationError):
        dummy.calculate({})


def test_a_bad_input_is_never_labelled_a_contract_error(dummy: DummyCalculator):
    """The translation covers assembly only.

    A `ValidationError` from `model_validate` escapes unchanged, so "input
    validation error" stays a true statement at the registry layer (design §11).
    """

    class ExplodingOnCompute(DummyCalculator):
        def _compute(self, p: DummyInput) -> Computation:
            raise ZeroDivisionError("never reached: the input is invalid")

    with pytest.raises(ValidationError):
        ExplodingOnCompute().calculate({"age": "not an age"})


def test_a_contract_error_is_still_a_valueerror():
    """Callers that caught `ValueError` for these failures keep catching them."""
    assert issubclass(ResultContractError, ValueError)


def test_normalize_sex_still_normalizes_for_input_models():
    """`normalize_sex` is unchanged by this task: input models wire it in as a
    `BeforeValidator`, which is how every migrated calculator will read `sex`."""

    class SexInput(CalculatorInput):
        sex: Annotated[str, BeforeValidator(normalize_sex)]

    assert SexInput(sex=" M ").sex == "male"
    assert SexInput.model_validate({"sex": " F "}).sex == "female"
    assert normalize_sex("MALE") == "male"
    with pytest.raises(ValidationError):
        SexInput(sex="other")


# ---------------------------------------------------------------------------
# The resolved-variable ledger (design §4.2, §6.1, §8)
# ---------------------------------------------------------------------------


class LedgerInput(CalculatorInput):
    """The field shapes `_build_variables` must tell apart.

    `age` is required and supplied and declares a unit; `sex` is unset and has a
    model default; `creatinine_umol_l` is handed an explicit null and has no default
    of its own. Only `age` and `sex` get ledger entries in that call: design §4.2
    counts an explicit null as not supplied and §6.2 makes "no absent entries" the
    default.

    `hscrp_mg_l` is the nullable-over-a-non-null-default shape: omitting it is a
    genuine `defaulted` row, but sending an explicit null stores that null, so the
    model default was not used and there is no value to name (§4.2, §8.5).
    """

    age: int = Field(
        ..., description="Patient age in years", json_schema_extra={"units": "years"}
    )
    sex: str = Field("male", description="Sex category")
    creatinine_umol_l: float | None = Field(
        None,
        description="Serum creatinine in umol/L",
        json_schema_extra={"units": "umol/L"},
    )
    hscrp_mg_l: float | None = Field(
        2.0,
        description="High-sensitivity CRP",
        json_schema_extra={"units": "mg/L"},
    )


class LedgerCalculator(DummyCalculator):
    """The dummy with units metadata, a defaulted field and an optional one."""

    def get_input_model(self) -> type[LedgerInput]:
        return LedgerInput


# All-required, so the ledger's field set is exactly the model's, with nothing
# absent to reason about.
CHA2DS2_VASC_ALL_SUPPLIED = {
    "age": 67,
    "sex": "female",
    "congestive_heart_failure": True,
    "hypertension": True,
    "diabetes": False,
    "stroke_tia_thromboembolism": False,
    "vascular_disease": True,
}


def ledger_entry(result: RiskResult, field: str) -> Variable:
    """The ledger entry for `field`, or a failure listing the fields it has."""
    for variable in result.variables:
        if variable.field == field:
            return variable
    raise AssertionError(
        f"'{result.calculator_id}' has no ledger entry for '{field}'. "
        f"variables[] fields: {', '.join(v.field for v in result.variables)}"
    )


def test_the_ledger_lists_every_supplied_field_in_declaration_order():
    """Completeness is structural, not a per-calculator promise (design §8).

    `cha2ds2_vasc` is the witness: every field is required, so a call that supplies
    all seven must produce seven entries in declaration order, each `supplied`, each
    with `used_value` repeating `value` and no prose to explain (design §4.2 rule 1).
    """
    result = Cha2ds2VascCalculator().calculate(CHA2DS2_VASC_ALL_SUPPLIED)

    assert [v.field for v in result.variables] == list(Cha2ds2VascInput.model_fields)
    assert all(v.state == "supplied" for v in result.variables)
    assert all(v.used_value == v.value for v in result.variables)
    assert all(v.derivation is None for v in result.variables)


def test_a_field_the_caller_omitted_is_defaulted_not_supplied():
    """A model default is a decision the calculator made, so it is ledged (design §4.2)."""
    entry = ledger_entry(LedgerCalculator().calculate({"age": 50}), "sex")

    assert entry.state == "defaulted"
    assert entry.value is None
    assert entry.used_value == "male"
    assert entry.derivation == "not supplied; the model default 'male' was used"


def test_value_is_the_raw_input_and_used_value_is_the_validated_one():
    """The ledger shows what the agent actually sent (design §4.2, decision E).

    Case and enum coercion do not change meaning, so `"F"` stays `"F"` in `value`
    and the normalisation gets no derivation prose.
    """
    result = Cha2ds2VascCalculator().calculate({**CHA2DS2_VASC_ALL_SUPPLIED, "sex": "F"})
    entry = ledger_entry(result, "sex")

    assert (entry.state, entry.value, entry.used_value) == ("supplied", "F", "female")
    assert entry.derivation is None


def test_an_explicit_null_for_an_optional_field_is_omitted_from_the_ledger():
    """An explicit null reads as not supplied (design §4.2), and an unsupplied field
    with no model default to name gets no entry at all (§6.2). The call must still
    assemble: `{"age_diabetes_diagnosis": null}` is an already-tested call shape.
    """
    result = LedgerCalculator().calculate({"age": 50, "creatinine_umol_l": None})

    assert "creatinine_umol_l" not in [v.field for v in result.variables]


def test_an_explicit_null_over_a_non_null_default_is_omitted_not_defaulted():
    """The `defaulted` arm may not claim a default was used when the caller's null won.

    Omitting `hscrp_mg_l` is the honest `defaulted` row. Sending it as null stores
    null, so the prose "the model default '2.0' was used" would be a lie in a
    clinician-facing audit string, and an entry with no value to name is not
    allowed (§4.2, §8.5). Such a field falls through to omission.
    """
    omitted = LedgerCalculator().calculate({"age": 50})
    defaulted = ledger_entry(omitted, "hscrp_mg_l")
    assert defaulted.state == "defaulted"
    assert defaulted.used_value == 2.0
    assert defaulted.derivation == "not supplied; the model default 2.0 was used"

    nulled = LedgerCalculator().calculate({"age": 50, "hscrp_mg_l": None})

    assert "hscrp_mg_l" not in [v.field for v in nulled.variables]


def test_no_ledger_entry_is_ever_state_not_supplied_yet():
    """`not_supplied` is reachable only through `Computation.considered_absent`
    (design §6.2): candidacy is a per-call declaration the base cannot invent from
    the model alone, so a calculator that names nothing emits no absent rows.
    """
    states = {v.state for v in LedgerCalculator().calculate({"age": 50}).variables}

    assert states == {"supplied", "defaulted"}


# ---------------------------------------------------------------------------
# Calculator-declared absent candidates (design §6.2, decision H)
# ---------------------------------------------------------------------------


class AbsentCalculator(LedgerCalculator):
    """The dummy that declares the absent fields this call would have read.

    `considered_absent` is keyed by field name and carries the prose, exactly as
    `defaulted_prose` does: what the model did without the field is calculator
    knowledge, and a base-generated sentence would be the disclosure the ledger
    exists to prevent (Ruling 13).
    """

    def _compute(self, p: LedgerInput) -> Computation:
        return Computation(
            values=dict(self.computed_values),
            considered_absent={
                "creatinine_umol_l": (
                    "not supplied; the model read no renal term, so the score is "
                    "the sum of the fields this call received"
                )
            },
        )


def test_a_declared_absent_field_is_ledged_as_not_supplied_with_the_calculators_prose():
    """Design §6.2, Ruling 5: the absent row states no value and explains the absence.

    `value`, `used_value` and `used_unit` are null — the caller sent nothing and the
    model consumed nothing — while `unit` stays the field's declared scale, because
    the scale a caller *would* have sent in is a fact the input model owns.
    """
    result = AbsentCalculator().calculate({"age": 50})
    entry = ledger_entry(result, "creatinine_umol_l")

    assert entry.state == "not_supplied"
    assert (entry.value, entry.used_value, entry.used_unit) == (None, None, None)
    assert entry.unit == "umol/L"
    assert entry.derivation == (
        "not supplied; the model read no renal term, so the score is the sum of "
        "the fields this call received"
    )


def test_the_declared_absent_rows_come_after_the_declaration_order_rows():
    """The absent rows are appended, never interleaved (design §6.2).

    The supplied rows keep the model's declaration order, so a caller can read the
    ledger in the order the input model documents; the echo of what did not arrive
    goes at the end, where it cannot break that order.
    """
    result = AbsentCalculator().calculate({"age": 50, "creatinine_umol_l": None})

    assert [v.field for v in result.variables] == [
        "age",
        "sex",
        "hscrp_mg_l",
        "creatinine_umol_l",
    ]
    assert [v.state for v in result.variables][-1] == "not_supplied"


def test_an_explicit_null_the_calculator_declares_a_candidate_is_ledged_not_supplied():
    """Design §4.2 counts an explicit null as not supplied, and §8.1 makes it
    absent *unless* the calculator declares the field a candidate. The declaration
    is what turns the omission into a row.
    """
    result = AbsentCalculator().calculate({"age": 50, "creatinine_umol_l": None})

    assert ledger_entry(result, "creatinine_umol_l").state == "not_supplied"


def test_a_declared_absent_field_that_already_has_a_row_keeps_that_row():
    """A field is ledged once. `defaulted` says the model fell back to a default,
    which is strictly more informative than `not_supplied`, so the candidate
    declaration adds no second row for it.
    """
    class DefaultedAbsentCalculator(AbsentCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            computation = super()._compute(p)
            computation.considered_absent["hscrp_mg_l"] = "a declared candidate"
            return computation

    result = DefaultedAbsentCalculator().calculate({"age": 50})

    assert [v.field for v in result.variables].count("hscrp_mg_l") == 1
    assert ledger_entry(result, "hscrp_mg_l").state == "defaulted"


def test_a_considered_absent_name_naming_no_input_field_raises_naming_it():
    """The `considered_absent` twin of `_check_derivation_keys`: a name matching no
    input field is a disclosure that discloses nothing, so it is a calculator
    defect named at the mistake (design §6.2, §6.3).
    """

    class TypoAbsentCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                considered_absent={"creatnin_umol_l": "a typo"},
            )

    with pytest.raises(ResultContractError) as excinfo:
        TypoAbsentCalculator().calculate({"age": 50})

    assert "creatnin_umol_l" in str(excinfo.value)


def test_a_considered_absent_name_the_caller_supplied_raises_naming_it():
    """A field cannot be both supplied and absent.

    The row a supplied field gets carries the caller's own number; a second row
    saying the caller sent nothing would put two contradictions in one ledger, so
    the base rejects the declaration rather than choosing between them.
    """

    class ContradictingCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                considered_absent={"creatinine_umol_l": "claims the caller sent nothing"},
            )

    with pytest.raises(ResultContractError) as excinfo:
        ContradictingCalculator().calculate({"age": 50, "creatinine_umol_l": 88.4})

    assert "creatinine_umol_l" in str(excinfo.value)


def test_a_by_input_field_driving_several_measures_appears_once():
    """The ledger is per input field, not per measure (design §4.2).

    `age` resolves two `ByInput` ladders here and still gets exactly one entry, even
    though the base records one `ladder_selected` assumption per measure.
    """

    class TwoLadderCalculator(DummyCalculator):
        measures = (
            measure_spec("risk_percent", bands=AGE_LADDER),
            measure_spec(
                "total_points",
                unit="points",
                horizon="not_time_indexed",
                precision=0,
                bands=AGE_LADDER,
            ),
        )
        headline = "risk_percent"
        computed_values = {"risk_percent": 4.5, "total_points": 2.0}

    result = TwoLadderCalculator().calculate({"age": 50})

    assert [v.field for v in result.variables] == list(DummyInput.model_fields)
    assert ledger_entry(result, "age").state == "supplied"


def test_the_ledger_carries_the_field_units_metadata_as_unit_and_used_unit():
    """The scale the caller sent in is the point of the feature (design §1)."""
    entry = ledger_entry(LedgerCalculator().calculate({"age": 50}), "age")

    assert (entry.unit, entry.used_unit) == ("years", "years")


def test_a_field_without_units_metadata_has_a_null_unit_in_the_ledger():
    """A selector or boolean is not a quantity, so both unit slots stay null (§4.2)."""
    entry = ledger_entry(LedgerCalculator().calculate({"age": 50}), "sex")

    assert (entry.unit, entry.used_unit) == (None, None)


def test_the_label_falls_back_to_the_field_name_until_titles_land():
    """Task 3 gives every input field a pydantic `title`; until then `label` is the
    field name, so the ledger never lacks its human string (§6.4).
    """
    entry = ledger_entry(LedgerCalculator().calculate({"age": 50}), "age")

    assert entry.label == "age"


# ---------------------------------------------------------------------------
# Calculator-supplied derivations (design §6.3)
# ---------------------------------------------------------------------------


def test_a_derivation_entry_overrides_the_supplied_row():
    """A named field takes `unit`, `used_value`, `used_unit` and `derivation` from
    the entry (design §6.3): the supply scale is a per-call fact, so a present
    `unit` overrides the field's static declaration.
    """

    class ConvertingCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                derivations={
                    "creatinine_umol_l": Derivation(
                        unit="mg/dL",
                        used_value=p.creatinine_umol_l / 88.4,
                        used_unit="mg/dL",
                        derivation="umol/L divided by 88.4 to reach the mg/dL scale the model uses",
                    )
                },
            )

    entry = ledger_entry(
        ConvertingCalculator().calculate({"age": 50, "creatinine_umol_l": 88.4}),
        "creatinine_umol_l",
    )

    assert (entry.state, entry.value, entry.unit) == ("supplied", 88.4, "mg/dL")
    assert (entry.used_value, entry.used_unit) == (1.0, "mg/dL")
    assert entry.derivation == (
        "umol/L divided by 88.4 to reach the mg/dL scale the model uses"
    )


def test_a_numeric_derivation_used_value_is_rounded_to_three_decimal_places():
    """Design §4.2: the base rounds, so a calculator's arithmetic never leaks
    seventeen digits into a clinician-facing ledger. A null `unit` is no override:
    the declared scale stays.
    """

    class LongDecimalCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                derivations={
                    "creatinine_umol_l": Derivation(
                        used_value=p.creatinine_umol_l / 3,
                        used_unit="umol/L",
                        derivation="divided by 3 to halve the scale, in prose",
                    )
                },
            )

    entry = ledger_entry(
        LongDecimalCalculator().calculate({"age": 50, "creatinine_umol_l": 100.0}),
        "creatinine_umol_l",
    )

    assert entry.used_value == 33.333
    assert entry.unit == "umol/L"


def test_a_derivation_key_naming_no_input_field_raises_naming_it():
    """Design §6.3: the base reads the dict by field name, so a key that matches no
    field is a disclosure that discards nothing — a calculator defect, named.
    """

    class TypoCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                derivations={
                    "creatnin_umol_l": Derivation(used_value=1.0, derivation="typo")
                },
            )

    with pytest.raises(ResultContractError) as excinfo:
        TypoCalculator().calculate({"age": 50, "creatinine_umol_l": 88.4})

    assert "creatnin_umol_l" in str(excinfo.value)


# ---------------------------------------------------------------------------
# Calculator-supplied ignored fields (design §5)
# ---------------------------------------------------------------------------


def test_an_ignored_field_is_ledged_with_state_ignored_and_a_null_used_value():
    """Design §5: the discarded number stays structured data, not only prose.

    `value` is the raw input the caller sent, `used_value` and `used_unit` are null
    because the model never consumed the field, and `derivation` is the entry's
    reason. `unit` stays the field's declared scale: the discarded number is still
    a number in that scale. The same entry produces the warning, so the two cannot
    drift apart.
    """

    class IgnoringCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                ignored_fields=[
                    IgnoredField(
                        field="creatinine_umol_l",
                        reason="the model reads eGFR, not creatinine",
                    )
                ],
            )

    result = IgnoringCalculator().calculate({"age": 50, "creatinine_umol_l": 88.4})
    entry = ledger_entry(result, "creatinine_umol_l")

    assert entry.state == "ignored"
    assert entry.value == 88.4
    assert (entry.used_value, entry.used_unit) == (None, None)
    assert entry.unit == "umol/L"
    assert entry.derivation == "the model reads eGFR, not creatinine"

    warnings = assert_warning(result, "predictor_ignored")
    assert len(warnings) == 1
    assert "creatinine_umol_l" in warnings[0].message


def test_ignored_fields_sharing_a_reason_produce_one_predictor_ignored_warning():
    """Design §5, decision B: one warning per distinct reason, naming every field.

    This is the §6.6 grouping rule the base already applies to
    `no_published_risk_categories`, and it is what keeps `score2_hf`'s single
    warning naming both type 2 diabetes details — and the golden test that asserts
    exactly one — passing.
    """
    reason = "diabetes is False, so the supplied type 2 diabetes details were not read"

    class SharedReasonCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                ignored_fields=[
                    IgnoredField(field="creatinine_umol_l", reason=reason),
                    IgnoredField(field="hscrp_mg_l", reason=reason),
                ],
            )

    result = SharedReasonCalculator().calculate(
        {"age": 50, "creatinine_umol_l": 88.4, "hscrp_mg_l": 3.0}
    )
    warnings = assert_warning(result, "predictor_ignored")

    assert len(warnings) == 1
    assert "creatinine_umol_l" in warnings[0].message
    assert "hscrp_mg_l" in warnings[0].message
    assert warnings[0].message.count(reason) == 1
    assert [
        entry.state
        for entry in result.variables
        if entry.field in ("creatinine_umol_l", "hscrp_mg_l")
    ] == ["ignored", "ignored"]


def test_ignored_fields_with_different_reasons_produce_one_warning_each():
    """Grouping is per reason, not per call: two reasons are two disclosures.

    The warnings follow the entries' first-appearance order, so the prose a caller
    reads is stable for a given `_compute`.
    """

    class TwoReasonCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                ignored_fields=[
                    IgnoredField(field="creatinine_umol_l", reason="the model reads eGFR"),
                    IgnoredField(field="hscrp_mg_l", reason="this model has no CRP term"),
                ],
            )

    result = TwoReasonCalculator().calculate(
        {"age": 50, "creatinine_umol_l": 88.4, "hscrp_mg_l": 3.0}
    )
    warnings = assert_warning(result, "predictor_ignored")

    assert len(warnings) == 2
    assert "creatinine_umol_l" in warnings[0].message
    assert "the model reads eGFR" in warnings[0].message
    assert "hscrp_mg_l" in warnings[1].message
    assert "this model has no CRP term" in warnings[1].message


def test_a_calculator_that_names_an_unknown_field_as_ignored_raises_result_contract_error():
    """The `ignored_fields` twin of `_check_derivation_keys`: a name matching no
    input field is a disclosure that discards nothing, so it is a calculator defect
    named at the mistake (design §5, §6.3).
    """

    class TypoIgnoredCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                ignored_fields=[
                    IgnoredField(field="creatnin_umol_l", reason="a typo")
                ],
            )

    with pytest.raises(ResultContractError) as excinfo:
        TypoIgnoredCalculator().calculate({"age": 50, "creatinine_umol_l": 88.4})

    assert "creatnin_umol_l" in str(excinfo.value)


def test_an_ignored_field_the_caller_never_supplied_produces_no_row_and_no_warning():
    """Spec §8 invariant 8: a `predictor_ignored` warning names only `ignored` rows.

    `score2_hf` names both of its type 2 diabetes details whenever either one is
    supplied, so the base must drop the entry with no raw value: there is no
    discarded number to disclose, and an `ignored` row requires a non-null `value`
    (design §5). The dropped field keeps the row its own state gives it.
    """

    class BothDetailsCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                ignored_fields=[
                    IgnoredField(field="creatinine_umol_l", reason="not read on this branch"),
                    IgnoredField(field="hscrp_mg_l", reason="not read on this branch"),
                ],
            )

    result = BothDetailsCalculator().calculate({"age": 50, "creatinine_umol_l": 88.4})

    assert ledger_entry(result, "creatinine_umol_l").state == "ignored"
    assert ledger_entry(result, "hscrp_mg_l").state == "defaulted"
    warnings = assert_warning(result, "predictor_ignored")
    assert len(warnings) == 1
    assert "creatinine_umol_l" in warnings[0].message
    assert "hscrp_mg_l" not in warnings[0].message


def test_a_calculator_cannot_write_the_predictor_ignored_warning_itself():
    """Plan Global Constraint: the base emits it from `Computation.ignored_fields`.

    The same argument as `no_published_risk_categories`: a hand-written copy puts
    two disclosures about one discarded input in a single response, and the ledger
    row would have no entry behind it.
    """

    class HandwrittenIgnoredCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                warnings=[
                    Warning(code="predictor_ignored", message="hscrp_mg_l: not used")
                ],
            )

    with pytest.raises(ResultContractError) as excinfo:
        HandwrittenIgnoredCalculator().calculate({"age": 50})

    assert "predictor_ignored" in str(excinfo.value)
    assert "ignored_fields" in str(excinfo.value)


# ---------------------------------------------------------------------------
# Calculator-supplied imputations and centring defaults (spec §3, §4.3)
# ---------------------------------------------------------------------------


def test_an_imputed_field_is_ledged_with_state_imputed_and_the_model_chosen_value():
    """Spec §4.2: a value the model chose for an absent input is a ledger fact.

    `value` stays null — the caller sent nothing — and `used_value` is the entry's
    value, in the scale the input model declares. `derivation` is the entry's
    prose, and Ruling 5 makes it non-null: `imputed` is a state the model has
    something to explain.
    """

    class ImputingCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                imputed_fields={
                    "creatinine_umol_l": ImputedField(
                        value=95.0,
                        derivation="not supplied; imputed at the derivation-cohort median",
                    )
                },
            )

    entry = ledger_entry(ImputingCalculator().calculate({"age": 50}), "creatinine_umol_l")

    assert entry.state == "imputed"
    assert entry.value is None
    assert (entry.used_value, entry.unit, entry.used_unit) == (95.0, "umol/L", "umol/L")
    assert entry.derivation == "not supplied; imputed at the derivation-cohort median"


def test_a_supplied_field_named_imputed_stays_supplied():
    """An imputation is what happens to an absent input, never to a supplied one.

    The imputed arm sits behind the supplied arm, so a calculator that names a
    field the caller actually sent cannot overwrite the caller's number with the
    model's — the row keeps `value` and the null derivation §4.2 rule 1 requires.
    """

    class OverEagerImputer(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                imputed_fields={
                    "creatinine_umol_l": ImputedField(value=95.0, derivation="a median")
                },
            )

    entry = ledger_entry(
        OverEagerImputer().calculate({"age": 50, "creatinine_umol_l": 88.4}),
        "creatinine_umol_l",
    )

    assert entry.state == "supplied"
    assert (entry.value, entry.used_value) == (88.4, 88.4)
    assert entry.derivation is None


def test_an_imputed_key_naming_no_input_field_raises_naming_it():
    """The `imputed_fields` twin of `_check_derivation_keys`: a key that matches no
    field is a disclosure that imputes nothing, so it is a calculator defect named
    at the mistake (spec §3).
    """

    class TypoImputer(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                imputed_fields={"creatnin_umol_l": ImputedField(value=1.0, derivation="typo")},
            )

    with pytest.raises(ResultContractError) as excinfo:
        TypoImputer().calculate({"age": 50, "creatinine_umol_l": 88.4})

    assert "creatnin_umol_l" in str(excinfo.value)


def test_defaulted_prose_replaces_the_generated_default_sentence():
    """Spec §4.3: a `defaulted` row keeps its state and takes its prose from the
    calculator when it has something more specific to say than the default's name.

    SMART2-HF's hsCRP default *is* the model's centring value, so the row must
    state that the term contributes zero — a fact no generated sentence can know.
    """

    class CentringCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                defaulted_prose={
                    "hscrp_mg_l": "not supplied; defaulted to 2.0 mg/L, the model's "
                    "own centring value, so the CRP term contributes zero"
                },
            )

    entry = ledger_entry(CentringCalculator().calculate({"age": 50}), "hscrp_mg_l")

    assert entry.state == "defaulted"
    assert entry.value is None
    assert (entry.used_value, entry.unit, entry.used_unit) == (2.0, "mg/L", "mg/L")
    assert entry.derivation == (
        "not supplied; defaulted to 2.0 mg/L, the model's own centring value, "
        "so the CRP term contributes zero"
    )


def test_defaulted_prose_does_not_reach_a_supplied_field():
    """A supplied field has nothing defaulted to explain, so its derivation stays
    null (§4.2 rule 1) and the prose cannot rewrite a `supplied` row.
    """

    class CentringCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                defaulted_prose={"hscrp_mg_l": "prose about a default that was not used"},
            )

    entry = ledger_entry(
        CentringCalculator().calculate({"age": 50, "hscrp_mg_l": 12.0}), "hscrp_mg_l"
    )

    assert entry.state == "supplied"
    assert entry.derivation is None


def test_a_defaulted_prose_key_naming_no_input_field_raises_naming_it():
    """The `defaulted_prose` twin of `_check_derivation_keys`: a key that matches no
    field is prose that explains nothing (spec §3).
    """

    class TypoProseCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                defaulted_prose={"creatnin_umol_l": "prose about a field that does not exist"},
            )

    with pytest.raises(ResultContractError) as excinfo:
        TypoProseCalculator().calculate({"age": 50})

    assert "creatnin_umol_l" in str(excinfo.value)


# ---------------------------------------------------------------------------
# An override key must produce a row (spec §8, `_check_overrides_ledged`)
#
# The five per-field checks above ask only whether a key names a field of the input
# model. These ask the stronger question, because an arm can decline a real field,
# and an override that silently stopped applying reads as a clean ledger — which is
# the case that makes the contract suite's completeness invariants worth running.
# ---------------------------------------------------------------------------


def test_a_defaulted_prose_key_that_produces_no_row_raises_naming_it():
    """Prose about a default that was never reached explains nothing.

    `creatinine_umol_l` has no model default, so an omitted one gets no row at all
    (design §6.2) and the sentence has no ledger row to attach to. Before this check
    the key vanished silently, and the calculator looked like a clean ledger with a
    disclosure it had stopped making.
    """

    class ProseWithoutRowCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                defaulted_prose={
                    "creatinine_umol_l": "not supplied; defaulted to the cohort median"
                },
            )

    with pytest.raises(ResultContractError) as excinfo:
        ProseWithoutRowCalculator().calculate({"age": 50})

    assert "creatinine_umol_l" in str(excinfo.value)
    assert "defaulted_prose" in str(excinfo.value)


def test_a_derivation_key_for_a_field_the_caller_omitted_raises_naming_it():
    """A derivation is consulted only inside the supplied arm, so on an omitted
    field it is dropped (the finding Task 4's review carried forward).

    PREVENT and HCM are safe today only because their derived fields are required.
    The first calculator to cap or convert an optional field would lose the
    disclosure with no signal, and its ledger would read as an untouched value.
    """

    class CapWithoutRowCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                derivations={
                    "creatinine_umol_l": Derivation(
                        used_value=133.0, used_unit="umol/L", derivation="capped at 133"
                    )
                },
            )

    with pytest.raises(ResultContractError) as excinfo:
        CapWithoutRowCalculator().calculate({"age": 50})

    assert "creatinine_umol_l" in str(excinfo.value)
    assert "derivations" in str(excinfo.value)


def test_an_ignored_name_with_no_raw_value_is_not_a_contract_error():
    """`ignored_fields` is the deliberate exception to the produced-a-row rule.

    `_ignored_reasons` drops a name with no raw value so a calculator can name a
    whole family of conditional predictors at once — `score2_hf` names both type 2
    diabetes details whenever either is supplied — and the dropped name keeps the row
    its own state gives it. `_check_overrides_ledged` therefore does not read
    `ignored_fields`, and this is the pin that stops a future tightening from
    breaking that pattern.
    """

    class FamilyCalculator(LedgerCalculator):
        def _compute(self, p: LedgerInput) -> Computation:
            return Computation(
                values=dict(self.computed_values),
                ignored_fields=[
                    IgnoredField(field="creatinine_umol_l", reason="not read on this branch"),
                    IgnoredField(field="hscrp_mg_l", reason="not read on this branch"),
                ],
            )

    result = FamilyCalculator().calculate({"age": 50, "creatinine_umol_l": 88.4})

    assert ledger_entry(result, "creatinine_umol_l").state == "ignored"
    assert ledger_entry(result, "hscrp_mg_l").state == "defaulted"


# ---------------------------------------------------------------------------
# Task 6: the shared envelope assertions (design §17.1)
# ---------------------------------------------------------------------------


def test_get_measure_returns_the_measure_named_by_key(result: RiskResult):
    measure = get_measure(result, "total_points")
    assert (measure.key, measure.label, measure.unit) == (
        "total_points",
        "Total points",
        "points",
    )


def test_get_measure_names_the_keys_that_are_there_when_one_is_missing(result: RiskResult):
    """A typo in a measure key must say what the result actually holds."""
    with pytest.raises(AssertionError) as excinfo:
        get_measure(result, "risk_points")
    message = str(excinfo.value)
    assert "risk_points" in message
    assert "unbanded_risk" in message


def test_the_helpers_look_measures_up_by_key_not_position():
    """`scores[]` order carries no meaning (design §5.1), so neither do the helpers.

    Reordering the declaration must not move a single assertion: the same key still
    resolves to the same measure.
    """

    class ReorderedCalculator(DummyCalculator):
        measures = tuple(reversed(DummyCalculator.measures))

    reordered = ReorderedCalculator().calculate({"age": 49})
    assert [m.key for m in reordered.scores] == [
        "unbanded_risk",
        "hazard_ratio",
        "total_points",
        "risk_percent",
    ]
    assert get_measure(reordered, "total_points").unit == "points"
    assert_value(reordered, "risk_percent", 4.57)
    assert_band(reordered, "total_points", "high", [2.0])
    assert_headline(reordered, "risk_percent")


def test_assert_value_pins_the_value_as_the_base_rounded_it(result: RiskResult):
    assert_value(result, "risk_percent", 4.57)
    assert_value(result, "total_points", 2.0)
    assert_value(result, "hazard_ratio", 0.8765)


def test_assert_value_fails_on_a_number_one_grid_step_off(result: RiskResult):
    """Design §17.1: expected numbers carry over verbatim, so a mismatch is a bug."""
    with pytest.raises(AssertionError) as excinfo:
        assert_value(result, "risk_percent", 4.56)
    message = str(excinfo.value)
    assert "4.57" in message
    assert "4.56" in message


def test_assert_value_accepts_null_for_a_measure_that_declares_a_null_reason():
    """Design §5.4: `None` is a real value some measures produce."""
    assert_value(NullWithReasonCalculator().calculate({"age": 70}), "risk_percent", None)


def test_assert_band_pins_the_band_and_the_ladder_that_produced_it(dummy: DummyCalculator):
    under_50 = dummy.calculate({"age": 49})
    at_50 = dummy.calculate({"age": 50})
    assert_band(under_50, "risk_percent", "high", [2.5, 7.5])
    assert_band(at_50, "risk_percent", "low_to_moderate", [5.0, 10.0])


def test_assert_band_fails_loudly_when_the_thresholds_differ(dummy: DummyCalculator):
    """The plan's named case: right slug, wrong ladder.

    `high` is the correct band for 4.57 at age 49, but `[5.0, 10.0]` is the
    `age_50_69` ladder. A slug-only assertion would pass on a result that resolved
    the wrong `ByInput` bucket, which is exactly the drift §17.1 calls strictly
    stronger than the old `risk_level` check.
    """
    result = dummy.calculate({"age": 49})
    with pytest.raises(AssertionError) as excinfo:
        assert_band(result, "risk_percent", "high", [5.0, 10.0])
    message = str(excinfo.value)
    assert "[2.5, 7.5]" in message
    assert "[5.0, 10.0]" in message


def test_assert_band_fails_when_the_slug_differs(result: RiskResult):
    with pytest.raises(AssertionError) as excinfo:
        assert_band(result, "total_points", "low", [2.0])
    message = str(excinfo.value)
    assert "'high'" in message
    assert "'low'" in message


def test_assert_band_fails_on_an_unbanded_measure_and_says_which_helper_to_use(
    result: RiskResult,
):
    with pytest.raises(AssertionError) as excinfo:
        assert_band(result, "unbanded_risk", "high", [2.0])
    assert "assert_no_band" in str(excinfo.value)


def test_assert_no_band_covers_both_null_band_states(result: RiskResult):
    """`NOT_APPLICABLE` and `NoBandsPublished` resolve to the same null triple."""
    assert_no_band(result, "hazard_ratio")
    assert_no_band(result, "unbanded_risk")


def test_assert_no_band_fails_when_a_band_is_present(result: RiskResult):
    """The plan's other named case."""
    with pytest.raises(AssertionError) as excinfo:
        assert_no_band(result, "total_points")
    message = str(excinfo.value)
    assert "'high'" in message
    assert "[2.0]" in message


def test_assert_action_returns_the_crossed_action_so_its_text_can_be_pinned(
    result: RiskResult,
):
    action = assert_action(result, "total_points", 2, "tbl_dummy")
    assert action.action == "treat"


def test_assert_action_fails_when_that_threshold_is_not_crossed(result: RiskResult):
    with pytest.raises(AssertionError) as excinfo:
        assert_action(result, "total_points", 3, "tbl_dummy")
    message = str(excinfo.value)
    assert "at_least=3" in message
    assert "at_least=2.0" in message


def test_assert_action_fails_when_the_source_differs(result: RiskResult):
    with pytest.raises(AssertionError) as excinfo:
        assert_action(result, "total_points", 2, "tbl_invented")
    message = str(excinfo.value)
    assert "tbl_invented" in message
    assert "tbl_dummy" in message


def test_assert_action_fails_on_a_measure_that_declares_no_actions(result: RiskResult):
    with pytest.raises(AssertionError) as excinfo:
        assert_action(result, "risk_percent", 2, "tbl_dummy")
    assert "declares no actions" in str(excinfo.value)


def test_assert_warning_returns_the_standing_warning_by_code(result: RiskResult):
    [warning] = assert_warning(result, "no_published_risk_categories")
    assert UNBANDED_REASON in warning.message


def test_assert_warning_fails_when_the_code_was_not_emitted(result: RiskResult):
    with pytest.raises(AssertionError) as excinfo:
        assert_warning(result, "guideline_gap")
    message = str(excinfo.value)
    assert "guideline_gap" in message
    assert "no_published_risk_categories" in message


def test_assert_headline_pins_the_declared_pointer(result: RiskResult):
    assert_headline(result, "risk_percent")


def test_assert_headline_fails_when_a_selector_moves_it():
    """Design §5.2: a selector moves this pointer and nothing else, so each selector
    value needs its own assertion."""

    class SelectorCalculator(DummyCalculator):
        headline = staticmethod(lambda p: "total_points")

    result = SelectorCalculator().calculate({"age": 50})
    with pytest.raises(AssertionError) as excinfo:
        assert_headline(result, "risk_percent")
    message = str(excinfo.value)
    assert "total_points" in message
    assert "risk_percent" in message
