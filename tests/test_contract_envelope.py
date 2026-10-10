"""The cross-calculator contract suite (design §17.2, §17.3).

Parametrized over `tests/contract/migration.py:MIGRATED_IDS`, so it covers exactly
the calculators that have been rewritten to the envelope contract while the rest of
the suite is red. With an empty `MIGRATED_IDS` the file collects and passes
trivially; each migration task grows its coverage by appending one id and its
sample inputs.

The 14 invariants of design §17.2 are pinned below, one test each. Invariant 13 is
the partial exception: the §9.3 catalogue rows are per-calculator, so the triggering
input lives in that calculator's own test file, and what the harness can assert for
every migrated calculator is that each disclosure record is non-empty and drawn from
a closed vocabulary.

Design §17.3's boundary tests are generated from the declarations: every
`BandLadder` a migrated calculator declares is walked rung by rung and probed at
`at_least`, one grid step below it and one grid step above it, where the grid step
is `10 ** -precision` (design §6.3). That covers all ~60 band edges from the
declarations alone, so no migration task writes them by hand.

The harness imports each calculator module by id rather than going through
`CalculatorRegistry`, because the registry instantiates all 33 calculators and the
unmigrated ones are abstract until their own task runs. Task 30 replaces this with
registry discovery.
"""

import importlib
import inspect
import math
import re
from typing import Any, NamedTuple

import pytest

from cardioriskmcp.core.base import BaseCalculator
from cardioriskmcp.core.declaration import (
    BandLadder,
    ByInput,
    MeasureSpec,
    NoBandsPublished,
    NotApplicable,
)
from cardioriskmcp.core.envelope import HORIZON_PATTERN, AssumptionKind, Measure, RiskResult
from cardioriskmcp.core.resolution import resolve_band
from cardioriskmcp.core.warning_codes import WARNING_CODES
from tests.contract.migration import MIGRATED_IDS, SAMPLE_INPUTS

# The two strings the contract replaces with a null band triple plus a warning
# (design §6.6); neither may appear anywhere in an emitted result.
_SENTINEL_BAND_STRINGS = ("Not available", "Not applicable")

# design §9.1: `AssumptionKind` is a closed Literal, so a calculator cannot invent
# one; reading the members back keeps this check honest if the Literal grows.
_ASSUMPTION_KINDS: frozenset[str] = frozenset(AssumptionKind.__args__)  # type: ignore[attr-defined]

_NUMERAL = re.compile(r"-?\d+(?:\.\d+)?")
_WORD = re.compile(r"[a-z][a-z0-9_]*")
_HORIZON_AMOUNT = re.compile(r"(\d+(?:\.\d+)?)(y|m|d)$")
_MONTHS_PER_YEAR = 12


class Case(NamedTuple):
    """One migrated calculator, one of its declared sample inputs, and the result."""

    calculator: BaseCalculator
    input_data: dict[str, Any]
    validated: Any
    result: RiskResult

    def specs(self) -> dict[str, MeasureSpec]:
        return {spec.key: spec for spec in self.calculator.measures}


def calculator_for(calc_id: str) -> BaseCalculator:
    """Instantiate the calculator class declared by `cardioriskmcp/calculators/<id>.py`."""
    module = importlib.import_module(f"cardioriskmcp.calculators.{calc_id}")
    for _, member in inspect.getmembers(module, inspect.isclass):
        if member.__module__ != module.__name__:
            continue
        if member is BaseCalculator or not issubclass(member, BaseCalculator):
            continue
        if inspect.isabstract(member):
            continue
        return member()
    raise LookupError(f"no concrete BaseCalculator subclass in cardioriskmcp.calculators.{calc_id}")


def _cases() -> list[Case]:
    cases: list[Case] = []
    for calc_id in MIGRATED_IDS:
        calculator = calculator_for(calc_id)
        for sample in SAMPLE_INPUTS[calc_id]:
            validated = calculator.get_input_model().model_validate(sample)
            cases.append(Case(calculator, sample, validated, calculator.calculate(sample)))
    return cases


_CASE_IDS = [
    f"{calc_id}[{index}]"
    for calc_id in MIGRATED_IDS
    for index in range(len(SAMPLE_INPUTS[calc_id]))
]


@pytest.fixture(params=_cases(), ids=_CASE_IDS)
def case(request) -> Case:
    return request.param


def _resolved_state(spec: MeasureSpec, validated: Any) -> BandLadder | NoBandsPublished:
    """The band state this declaration selects for this call.

    A `ByInput` declaration chooses per call (design §6.4), so the contract suite
    has to resolve it the same way the base did rather than assume a bucket.
    """
    if isinstance(spec.bands, ByInput):
        return spec.bands.ladder_for(getattr(validated, spec.bands.field))
    return spec.bands


# ---------------------------------------------------------------------------
# Harness hygiene: the guard and the samples cannot drift apart
# ---------------------------------------------------------------------------

def test_every_migrated_id_declares_at_least_one_sample_input():
    assert set(MIGRATED_IDS) == set(SAMPLE_INPUTS)
    for calc_id, samples in SAMPLE_INPUTS.items():
        assert samples, f"{calc_id} is migrated but has no sample input"


# ---------------------------------------------------------------------------
# Invariant 1: mandatory fields, non-empty scores, unique keys
# ---------------------------------------------------------------------------

def test_1_every_mandatory_field_is_present_and_scores_is_non_empty_with_unique_keys(case: Case):
    result = case.result
    for field in ("calculator_id", "guideline", "headline", "scores", "assumptions", "warnings"):
        assert getattr(result, field) is not None, f"{field} is missing"
    assert result.calculator_id == case.calculator.name
    assert result.scores
    keys = [measure.key for measure in result.scores]
    assert len(keys) == len(set(keys))


# ---------------------------------------------------------------------------
# Invariant 2: headline names exactly one measure
# ---------------------------------------------------------------------------

def test_2_headline_names_exactly_one_measure(case: Case):
    named = [measure for measure in case.result.scores if measure.key == case.result.headline]
    assert len(named) == 1


# ---------------------------------------------------------------------------
# Invariants 3 and 4: the band triple is coherent
# ---------------------------------------------------------------------------

def test_3_band_presence_is_all_or_nothing(case: Case):
    for measure in case.result.scores:
        if measure.band is not None:
            assert measure.band_scale is not None
            assert measure.band in measure.band_scale
        else:
            assert measure.band_scale is None
            assert measure.band_thresholds is None


def test_4_band_thresholds_are_one_per_rung_above_the_lowest_and_ascending(case: Case):
    for measure in case.result.scores:
        if measure.band_scale is None:
            continue
        thresholds = measure.band_thresholds
        assert thresholds is not None
        assert len(thresholds) == len(measure.band_scale) - 1
        assert all(later > earlier for earlier, later in zip(thresholds, thresholds[1:]))


# ---------------------------------------------------------------------------
# Invariants 5 and 6: precision, unit and identity come from the declaration
# ---------------------------------------------------------------------------

def test_5_value_equals_itself_rounded_to_the_declared_precision(case: Case):
    specs = case.specs()
    for measure in case.result.scores:
        if measure.value is None:
            continue
        assert measure.value == round(measure.value, specs[measure.key].precision)


def test_6_unit_matches_the_declared_unit(case: Case):
    specs = case.specs()
    for measure in case.result.scores:
        spec = specs[measure.key]
        assert measure.unit == spec.unit
        assert measure.direction == spec.direction
        assert measure.horizon == spec.horizon
        assert measure.label == spec.label
        assert measure.outcome == spec.outcome


# ---------------------------------------------------------------------------
# Invariant 7: horizon syntax and horizon canonicalization, never one without the
# other (design §5.3)
# ---------------------------------------------------------------------------

def test_7_horizon_matches_the_canonical_pattern(case: Case):
    for measure in case.result.scores:
        assert re.match(HORIZON_PATTERN, measure.horizon), measure.horizon


def test_7_horizon_is_canonical_no_month_count_of_twelve_or_more(case: Case):
    """The pattern alone accepts `12m`; only this check rejects it (design §5.3)."""
    for measure in case.result.scores:
        amount_and_unit = _HORIZON_AMOUNT.search(measure.horizon)
        if amount_and_unit is None:
            continue
        amount, unit = float(amount_and_unit.group(1)), amount_and_unit.group(2)
        assert not (unit == "m" and amount >= _MONTHS_PER_YEAR), (
            f"'{measure.horizon}' is not canonical: use {amount / _MONTHS_PER_YEAR:g}y"
        )


# ---------------------------------------------------------------------------
# Invariants 8 and 9: the interpretation quotes only this measure
# ---------------------------------------------------------------------------

def _composed_text(measure: Measure, spec: MeasureSpec) -> str:
    """The interpretation with its three verbatim-echo regions removed (design §8.4).

    `label`, each included `Action.action` and the null-value reason are copies of
    declared data, so a numeral inside them belongs to the guideline, not to the
    generator. The exemption is closed: nothing else is stripped.
    """
    if measure.interpretation is None:
        return ""
    text = measure.interpretation
    echoes = [measure.label] + [action.action for action in measure.actions or []]
    if measure.value is None and spec.null_reason:
        echoes.append(spec.null_reason)
    for echo in echoes:
        text = text.replace(echo, " ")
    return text


def test_8_every_composed_numeral_is_a_field_value_of_that_measure(case: Case):
    specs = case.specs()
    for measure in case.result.scores:
        allowed = set(measure.band_thresholds or [])
        if measure.value is not None:
            allowed.add(measure.value)
        for numeral in _NUMERAL.findall(_composed_text(measure, specs[measure.key])):
            assert float(numeral) in allowed, (
                f"{measure.key}: '{numeral}' is composed into the interpretation but is "
                f"not a field value of that measure (allowed: {sorted(allowed)})"
            )


def test_9_no_foreign_slug_or_action_text(case: Case):
    """Every slug and action this calculator declares is on the measure that uses it.

    The vocabulary is the calculator's own declarations, so a rung or an action
    leaking from one measure into another measure's sentence is caught, while the
    generator's connective prose is not mistaken for a slug.
    """
    specs = case.specs()
    all_slugs: set[str] = set()
    all_actions: set[str] = set()
    for spec in case.calculator.measures:
        for _, ladder in _declared_ladders(case.calculator.name, spec):
            all_slugs.update(band.slug for band in ladder.bands)
        all_actions.update(action.action for action in spec.actions or [])

    for measure in case.result.scores:
        text = _composed_text(measure, specs[measure.key])
        own_slugs = set(measure.band_scale or [])
        for word in _WORD.findall(text):
            if word in all_slugs:
                assert word in own_slugs, (
                    f"{measure.key}: '{word}' is a band slug of another measure"
                )
        for action in all_actions - {a.action for a in measure.actions or []}:
            assert action not in text, f"{measure.key}: undeclared action text '{action}'"


# ---------------------------------------------------------------------------
# Invariant 10: no sentinel band string survives anywhere in the result
# ---------------------------------------------------------------------------

def test_10_no_sentinel_band_strings(case: Case):
    for measure in case.result.scores:
        assert measure.band not in _SENTINEL_BAND_STRINGS
        assert not any(slug in _SENTINEL_BAND_STRINGS for slug in measure.band_scale or [])
    dumped = case.result.model_dump_json()
    for sentinel in _SENTINEL_BAND_STRINGS:
        assert sentinel not in dumped


# ---------------------------------------------------------------------------
# Invariants 11 and 13: the disclosure vocabularies are closed
# ---------------------------------------------------------------------------

def test_11_every_warning_code_is_registered(case: Case):
    for warning in case.result.warnings:
        assert warning.code in WARNING_CODES, f"{warning.code} is not in core/warning_codes.py"
        assert warning.message


def test_13_every_assumption_is_well_formed_and_from_the_closed_vocabulary(case: Case):
    """The §9.3 rows themselves are triggered in each calculator's own test file.

    What the harness can assert for every migrated calculator is that a disclosure
    record is never empty and never invents a kind.
    """
    for assumption in case.result.assumptions:
        assert assumption.kind in _ASSUMPTION_KINDS
        assert assumption.field
        assert assumption.reason


# ---------------------------------------------------------------------------
# Invariant 12: unbanded measures warn, banded and not-applicable measures do not
# ---------------------------------------------------------------------------

def test_12_every_unbanded_measure_key_appears_in_a_standing_warning(case: Case):
    warning_text = " ".join(
        warning.message
        for warning in case.result.warnings
        if warning.code == "no_published_risk_categories"
    )
    specs = case.specs()
    for measure in case.result.scores:
        spec = specs[measure.key]
        unbanded = isinstance(_resolved_state(spec, case.validated), NoBandsPublished)
        if unbanded:
            assert spec.key in warning_text, f"{spec.key} is unbanded but never warned"
        else:
            assert spec.key not in warning_text, (
                f"{spec.key} is {'not applicable' if isinstance(spec.bands, NotApplicable) else 'banded'}"
                " but a standing warning names it"
            )


# ---------------------------------------------------------------------------
# Invariant 14: the value set matches the declared measure set
# ---------------------------------------------------------------------------

def test_14_scores_cover_the_declared_measures_exactly(case: Case):
    declared = {spec.key for spec in case.calculator.measures}
    emitted = [measure.key for measure in case.result.scores]
    assert set(emitted) == declared
    assert len(emitted) == len(declared)


# ---------------------------------------------------------------------------
# design §17.3: one boundary test per declared band edge
# ---------------------------------------------------------------------------

class Edge(NamedTuple):
    """One declared band edge, plus the grid step the measure's precision implies."""

    calc_id: str
    measure_key: str
    ladder_label: str
    ladder: BandLadder
    index: int
    step: float

    def case_id(self) -> str:
        return f"{self.calc_id}:{self.measure_key}:{self.ladder_label}:edge{self.index}"


def _declared_ladders(calc_id: str, spec: MeasureSpec) -> list[tuple[str, BandLadder]]:
    """Every ladder a measure declares, as `(label, ladder)`.

    A context-keyed measure contributes one entry per declared bucket, so a
    `ByInput` declaration is boundary-tested on every ladder it can select, not
    only the one a sample happens to hit.
    """
    if isinstance(spec.bands, BandLadder):
        return [("ladder", spec.bands)]
    if isinstance(spec.bands, ByInput):
        return [
            (f"ladder[{bucket}]", ladder)
            for bucket, ladder in sorted(spec.bands.ladders.items())
            if isinstance(ladder, BandLadder)
        ]
    return []


def _sorted_rungs(ladder: BandLadder):
    """The rungs in ascending `at_least` order, which is how the resolver sees them."""
    return sorted(
        ladder.bands, key=lambda band: -math.inf if band.at_least is None else band.at_least
    )


def _edges() -> list[Edge]:
    edges: list[Edge] = []
    for calc_id in MIGRATED_IDS:
        for spec in calculator_for(calc_id).measures:
            for label, ladder in _declared_ladders(calc_id, spec):
                step = 10.0 ** -spec.precision
                rungs = _sorted_rungs(ladder)
                # Rung 0 is the open bottom; every other rung states a floor to probe.
                edges.extend(
                    Edge(calc_id, spec.key, label, ladder, index, step)
                    for index in range(1, len(rungs))
                )
    return edges


@pytest.mark.parametrize("edge", _edges(), ids=[edge.case_id() for edge in _edges()])
def test_band_edges_are_inclusive_on_the_declared_grid(edge: Edge):
    """`at_least` is an inclusive lower bound on the measure's precision grid.

    Three probes per edge (design §6.3, §17.3): the floor itself takes the higher
    rung, one grid step below takes the rung under it, and one grid step above
    stays in the same rung. That is what pins `euroscore_ii`'s `8.0 -> moderate` /
    `8.01 -> high` and `grace2`'s `3.0 -> intermediate` without a special case, and
    it is why a threshold finer than the declared precision is a declaration error
    rather than a skipped probe.
    """
    rungs = _sorted_rungs(edge.ladder)
    floor = rungs[edge.index].at_least
    assert floor is not None
    lower_slug = rungs[edge.index - 1].slug
    this_slug = rungs[edge.index].slug

    next_floor = rungs[edge.index + 1].at_least if edge.index + 1 < len(rungs) else None
    if next_floor is not None and next_floor <= floor + edge.step:
        pytest.fail(
            f"{edge.calc_id}.{edge.measure_key} {edge.ladder_label}: thresholds {floor} and "
            f"{next_floor} are less than one grid step ({edge.step}) apart, so the +step probe "
            "cannot name an expected rung: the ladder is finer than the measure's declared "
            "precision, which design §6.3 requires every threshold to be stated on."
        )

    assert resolve_band(floor, edge.ladder)[0] == this_slug
    assert resolve_band(floor - edge.step, edge.ladder)[0] == lower_slug
    assert resolve_band(floor + edge.step, edge.ladder)[0] == this_slug
