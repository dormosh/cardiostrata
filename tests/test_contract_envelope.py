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
`at_least` and at the neighbouring points of that measure's own precision grid,
`10 ** -precision` (design §6.3). The above-floor probe is skipped where the next
rung's floor is already the next grid point, because no value exists between the two
floors; a floor that is not on its measure's grid is reported as the declaration
error it is. That covers all ~60 band edges from the declarations alone, so no
migration task writes them by hand.

The harness loads each calculator module by path instead of going through
`CalculatorRegistry`, which instantiates all 33 calculators and cannot work while the
unmigrated ones are abstract. Path loading also avoids the `calculators` package
`__init__`, whose 33 unmigrated imports would make this file uncollectable until Task
30. Task 30 replaces this with registry discovery.
"""

import importlib.util
import inspect
import math
import re
import sys
from pathlib import Path
from typing import Any, NamedTuple

import pytest

import cardioriskmcp
from cardioriskmcp.core.base import BaseCalculator
from cardioriskmcp.core.declaration import (
    BandLadder,
    ByInput,
    MeasureSpec,
    NoBandsPublished,
)
from cardioriskmcp.core.envelope import HORIZON_PATTERN, AssumptionKind, Measure, RiskResult
from cardioriskmcp.core.resolution import resolve_band
from cardioriskmcp.core.warning_codes import WARNING_CODES
from tests.contract.migration import MIGRATED_IDS, SAMPLE_INPUTS

# The two strings the contract replaces with a null band triple plus a warning
# (design §6.6); neither may appear anywhere in an emitted result.
_SENTINEL_BAND_STRINGS = ("Not available", "Not applicable")

# The standing warning the base emits from a `NoBandsPublished` declaration (§6.6).
# Spelled here rather than imported from `core/base.py` so invariant 12 checks the
# contract string, not the constant a refactor could rename.
_STANDING_WARNING_CODE = "no_published_risk_categories"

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
        """The measures THIS call emits, via the `measures_for` hook.

        Not the class attribute: `life_hf`, `life_preserved` and `smart2_hf` key
        some measure names on the selected horizon and add a counterfactual family
        only when the caller supplied one, so the per-call set is what the emitted
        `scores[]` must be checked against.
        """
        return {spec.key: spec for spec in self.calculator.measures_for(self.validated)}


def calculator_for(calc_id: str) -> BaseCalculator:
    """Instantiate the calculator class declared by `cardioriskmcp/calculators/<id>.py`.

    MIGRATION-ONLY DEVICE, deleted by Task 30 when this file re-parametrizes over the
    registry.

    The module is loaded by path, never by `importlib.import_module`: importing
    `cardioriskmcp.calculators.<id>` executes the package `__init__`, which re-exports
    all 33 calculators, and until Task 30 the unmigrated ones still name the deleted
    `CalculatorResult`. That would make this whole file an ImportError as soon as
    `MIGRATED_IDS` gains its first entry. Path loading bypasses the package `__init__`
    for the duration of the migration, which is what lets the harness cover one
    migrated calculator while the rest of the corpus is red.

    Known failure mode: a module loaded by path cannot use a relative import, because
    it has no resolved parent package. All 33 calculator modules import from
    `cardioriskmcp.core.*` absolutely (plan Global Constraints), so this is safe today;
    if a calculator ever switches to a relative import, the failure surfaces here as an
    `ImportError: attempted relative import with no known parent package`, and the fix
    is the absolute import, not this helper.
    """
    module_name = f"cardioriskmcp.calculators.{calc_id}"
    module = sys.modules.get(module_name)
    if module is None:
        path = Path(cardioriskmcp.__file__).parent / "calculators" / f"{calc_id}.py"
        if not path.exists():
            raise LookupError(f"no calculator module at {path}")
        spec = importlib.util.spec_from_file_location(module_name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
    for _, member in inspect.getmembers(module, inspect.isclass):
        if member.__module__ != module.__name__:
            continue
        if member is BaseCalculator or not issubclass(member, BaseCalculator):
            continue
        if inspect.isabstract(member):
            continue
        return member()
    raise LookupError(f"no concrete BaseCalculator subclass in cardioriskmcp.calculators.{calc_id}")


# `(id, index, sample)` triples, not assembled cases: the result is built inside the
# fixture so one migrated calculator whose assembly crashes fails its own cases
# rather than becoming a collection error for the whole file, which would hide every
# other migrated calculator's contract results and blur the per-calculator gate.
_CASE_PARAMS = [
    (calc_id, index, sample)
    for calc_id in MIGRATED_IDS
    for index, sample in enumerate(SAMPLE_INPUTS.get(calc_id, []))
]


@pytest.fixture(
    params=_CASE_PARAMS,
    ids=[f"{calc_id}[{index}]" for calc_id, index, _ in _CASE_PARAMS],
)
def case(request) -> Case:
    calc_id, _, sample = request.param
    calculator = calculator_for(calc_id)
    validated = calculator.get_input_model().model_validate(sample)
    return Case(calculator, sample, validated, calculator.calculate(sample))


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
    for spec in specs.values():
        for _, ladder in _declared_ladders(spec):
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
# Invariant 12: one standing warning per distinct reason, naming exactly the
# unbanded keys that share it; banded and not-applicable keys are named nowhere
# ---------------------------------------------------------------------------

def _keys_named_in(message: str, keys: list[str]) -> list[str]:
    """Which declared keys this warning message names, in declaration order.

    A plain substring test has a provable false negative: `hf_hosp_or_death_risk_1y`
    is a prefix of `hf_hosp_or_death_risk_1y_on_proposed_regimen` (design §13), so
    dropping the shorter key would still look like it was named. Keys are snake_case,
    so the neighbours that make a match a prefix rather than a naming are `_`, a digit
    or a letter.
    """
    return [
        key
        for key in keys
        if re.search(rf"(?<![a-z0-9_]){re.escape(key)}(?![a-z0-9_])", message) is not None
    ]


def test_12_standing_warnings_are_one_per_reason_naming_exactly_their_own_keys(case: Case):
    """§17.2(12) in its deduped form, not its presence form.

    "Every unbanded key appears in at least one warning" also passes when the base
    emits one warning per key, which design §6.6 forbids. What the corpus has to
    guarantee is the exact shape: one warning per distinct reason string, naming
    exactly the keys that share that reason, and no banded or not-applicable key
    named anywhere. The reason text is stripped before the key scan so a reason that
    happens to quote a measure key cannot be mistaken for a naming of it.
    """
    declared_keys = list(case.specs())
    expected: dict[str, list[str]] = {}
    for spec in case.calculator.measures_for(case.validated):
        state = _resolved_state(spec, case.validated)
        if isinstance(state, NoBandsPublished):
            expected.setdefault(state.reason, []).append(spec.key)

    emitted = [w for w in case.result.warnings if w.code == _STANDING_WARNING_CODE]
    assert len(emitted) == len(expected), (
        f"{len(emitted)} standing warning(s) for {len(expected)} distinct reason(s): "
        f"{[w.message for w in emitted]}"
    )
    for warning in emitted:
        candidates = [
            reason
            for reason, keys in expected.items()
            if reason in warning.message
            and sorted(_keys_named_in(warning.message.replace(reason, " "), declared_keys))
            == sorted(keys)
        ]
        assert len(candidates) == 1, (
            f"warning '{warning.message}' names no reason group exactly; expected "
            f"reason -> keys: {expected}"
        )
        expected.pop(candidates[0])
    assert not expected, f"no warning names this reason group: {expected}"


# ---------------------------------------------------------------------------
# Invariant 14: the value set matches the declared measure set
# ---------------------------------------------------------------------------

def test_14_scores_cover_the_measures_this_call_emits(case: Case):
    declared = set(case.specs())
    emitted = [measure.key for measure in case.result.scores]
    assert set(emitted) == declared
    assert len(emitted) == len(declared)


# ---------------------------------------------------------------------------
# design §17.3: one boundary test per declared band edge
# ---------------------------------------------------------------------------

class Edge(NamedTuple):
    """One declared band edge, plus the grid its measure's precision implies."""

    calc_id: str
    measure_key: str
    ladder_label: str
    ladder: BandLadder
    index: int
    precision: int
    step: float

    def case_id(self) -> str:
        return f"{self.calc_id}:{self.measure_key}:{self.ladder_label}:edge{self.index}"

    def describe(self) -> str:
        return f"{self.calc_id}.{self.measure_key} {self.ladder_label}"


def _declared_ladders(spec: MeasureSpec) -> list[tuple[str, BandLadder]]:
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
    """Every declared edge, enumerated per sample input through `measures_for`.

    A per-call enumeration, not a walk of the class attribute: for the three
    calculators with horizon-keyed measures the class tuple is only one call's
    set. Every measure those calculators can emit is `NoBandsPublished` or
    `NOT_APPLICABLE`, so the enumeration contributes no edges and the harness
    stays exactly as strong for every calculator that does declare ladders.
    """
    edges: list[Edge] = []
    seen: set[str] = set()
    for calc_id in MIGRATED_IDS:
        calculator = calculator_for(calc_id)
        for sample in SAMPLE_INPUTS.get(calc_id, []):
            validated = calculator.get_input_model().model_validate(sample)
            for spec in calculator.measures_for(validated):
                for label, ladder in _declared_ladders(spec):
                    rungs = _sorted_rungs(ladder)
                    # Rung 0 is the open bottom; every other rung states a floor to probe.
                    for index in range(1, len(rungs)):
                        edge = Edge(
                            calc_id=calc_id,
                            measure_key=spec.key,
                            ladder_label=label,
                            ladder=ladder,
                            index=index,
                            precision=spec.precision,
                            step=10.0 ** -spec.precision,
                        )
                        if edge.case_id() in seen:
                            continue
                        seen.add(edge.case_id())
                        edges.append(edge)
    return edges


@pytest.mark.parametrize("edge", _edges(), ids=[edge.case_id() for edge in _edges()])
def test_band_edges_are_inclusive_on_the_declared_grid(edge: Edge):
    """`at_least` is an inclusive lower bound on the measure's precision grid.

    Two probes every edge must pass (design §6.3, §17.3): the floor itself takes the
    higher rung, and the grid point below it takes the rung under it. A third probe at
    the grid point above stays in the same rung whenever there is one, which is what
    pins `euroscore_ii`'s `8.0 -> moderate` / `8.01 -> high` and `grace2`'s `3.0 ->
    intermediate` without a special case. It is skipped, not failed, when the next
    rung's floor is already that grid point: an integer points ladder such as
    `cha2ds2_va`'s `low`/`moderate`/`high` at 1 and 2 has no value between those
    floors, and the next rung's own two probes pin its side of the boundary.

    A floor that is not on its measure's declared grid is a declaration error and is
    reported as one: the base rounds the value to `precision` before banding, so a
    finer cut-off can never be reached. The fix that error licenses is restating the
    threshold on the grid — never changing `precision` to match a published scale
    (design §6.3) and never moving a clinical boundary (plan Global Constraints).
    """
    rungs = _sorted_rungs(edge.ladder)
    floor = rungs[edge.index].at_least
    assert floor is not None
    lower_slug = rungs[edge.index - 1].slug
    this_slug = rungs[edge.index].slug

    if round(floor, edge.precision) != floor:
        pytest.fail(
            f"{edge.describe()}: threshold {floor} is not on the {edge.precision} dp grid "
            f"measure '{edge.measure_key}' declares (precision {edge.precision}), so a value "
            "rounded to that precision can never land on it. Restate the threshold on the "
            "grid, or get a ruling on the declaration first (design §6.3)."
        )

    # The probes are the grid neighbours of `floor`, rounded back onto the grid so
    # binary float drift cannot move a probe across a threshold.
    below = round(floor - edge.step, edge.precision)
    above = round(floor + edge.step, edge.precision)

    assert resolve_band(floor, edge.ladder)[0] == this_slug
    assert resolve_band(below, edge.ladder)[0] == lower_slug

    next_floor = rungs[edge.index + 1].at_least if edge.index + 1 < len(rungs) else None
    if next_floor is not None and above >= next_floor:
        return

    assert resolve_band(above, edge.ladder)[0] == this_slug
