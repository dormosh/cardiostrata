"""The cross-calculator contract suite (design §17.2, §17.3).

Parametrized over the real registry: the ids come from
`CalculatorRegistry.describe_all()`, so the suite covers every calculator the server
can reach and there is no list in this file to keep in step. A calculator added to
`cardioriskmcp/calculators/` joins the suite automatically, and
`test_harness_covers_every_registered_calculator` fails if its sample inputs are
missing, because a harness that quietly covers 33 of 34 ids is coverage that asserts
nothing.

The 14 invariants of design §17.2 are pinned below, one test each. Invariant 13 is
the partial exception: the §9.3 catalogue rows are per-calculator, so the triggering
input lives in that calculator's own test file, and what the harness can assert for
every registered calculator is that each disclosure record is non-empty and drawn
from a closed vocabulary.

The resolved-variable ledger's invariants (spec §8) follow them as `test_15` to
`test_22`, one test per spec item. They are the enforcement layer for §8's claim
that the ledger's completeness is structural: `_build_variables` builds the list from
the validated model, so a calculator cannot produce a hole, and these are the
cross-calculator checks that keep that true as calculators are added. There is no
`test_20`: spec §8.6, "every input field carries a `title`", is the assertion
`test_every_input_field_carries_a_title` has made since Task 3, and duplicating it
here would be two places to keep in step.

Design §17.3's boundary tests are generated from the declarations: every
`BandLadder` a calculator declares is walked rung by rung and probed at
`at_least` and at the neighbouring points of that measure's own precision grid,
`10 ** -precision` (design §6.3). The above-floor probe is skipped where the next
rung's floor is already the next grid point, because no value exists between the two
floors; a floor that is not on its measure's grid is reported as the declaration
error it is. That covers every band edge in the corpus from the declarations alone.

The design §12 input-side checks (Task 28) are parametrized over the same ids but
walk the input JSON schema rather than a result: an input field that states a unit
in prose must declare it machine-readably, the declaration must be in the closed
`INPUT_UNITS` vocabulary, it must never sit on a field that is not a quantity, and
it must agree with the prose it is supposed to mirror.

The sample inputs live in `tests/contract/samples.py` — data only, imported here and
by `tests/test_registry.py`. The path-loading device and the `MIGRATED_IDS` guard
that held them during the migration are gone: importing any calculator submodule now
runs `calculators/__init__.py` cleanly, so the harness resolves instances from the
same modules the registry discovers.
"""

import ast
import inspect
import io
import math
import re
import tokenize
from pathlib import Path
from typing import Any, NamedTuple

import pytest

import cardioriskmcp
from cardioriskmcp.core.base import BaseCalculator, Computation
from cardioriskmcp.core.citations import render_citation
from cardioriskmcp.core.declaration import (
    BandLadder,
    ByInput,
    MeasureSpec,
    NoBandsPublished,
)
from cardioriskmcp.core.envelope import HORIZON_PATTERN, AssumptionKind, Measure, RiskResult
from cardioriskmcp.core.input_units import INPUT_UNITS
from cardioriskmcp.core.resolution import resolve_band
from cardioriskmcp.core.registry import CalculatorRegistry, discover_calculator_modules
from cardioriskmcp.core.warning_codes import WARNING_CODES
from tests.contract.samples import SAMPLE_INPUTS

# The two strings the contract replaces with a null band triple plus a warning
# (design §6.6); neither may appear anywhere in an emitted result.
_SENTINEL_BAND_STRINGS = ("Not available", "Not applicable")

# The standing warning the base emits from a `NoBandsPublished` declaration (§6.6).
# Spelled here rather than imported from `core/base.py` so invariant 12 checks the
# contract string, not the constant a refactor could rename.
_STANDING_WARNING_CODE = "no_published_risk_categories"

# The standing warning the base emits from `Computation.ignored_fields` (design §5),
# spelled the same way for the same reason: invariant 22 checks the contract string.
_IGNORED_WARNING_CODE = "predictor_ignored"

# The three disclosure names the resolved-variable ledger replaces (spec §2, §8.7):
# each fact now lives in the `variables[]` row for the input it is about. Spelled as
# a set, in the style of `_SENTINEL_BAND_STRINGS`, because the claim is absence.
_RETIRED_DISCLOSURE_NAMES = frozenset(
    {"imputed_input", "unit_interpreted", "model_capped_value"}
)

# The same three as a search pattern, for the code-scoped gate beside `test_21`.
_RETIRED_DISCLOSURE_PATTERN = re.compile("|".join(sorted(_RETIRED_DISCLOSURE_NAMES)))

# design §9.1: `AssumptionKind` is a closed Literal, so a calculator cannot invent
# one; reading the members back keeps this check honest if the Literal grows.
_ASSUMPTION_KINDS: frozenset[str] = frozenset(AssumptionKind.__args__)  # type: ignore[attr-defined]

_NUMERAL = re.compile(r"-?\d+(?:\.\d+)?")
_WORD = re.compile(r"[a-z][a-z0-9_]*")
_HORIZON_AMOUNT = re.compile(r"(\d+(?:\.\d+)?)(y|m|d)$")
_MONTHS_PER_YEAR = 12


# ---------------------------------------------------------------------------
# Discovery: the corpus is the registry's, not a list maintained here.
#
# The registry owns discovery and keeps its instances private; its public surface is
# descriptions, `calculate` and `has_calculator` (ADR-0001). The invariants below
# read a calculator's declarations — `measures_for`, `guideline`, the input model,
# the declared ladders — which no description carries, so the harness resolves the
# instance from the modules the registry itself imports
# (`core.registry.discover_calculator_modules`) instead of maintaining an import
# list of its own. `test_harness_covers_every_registered_calculator` pins the three
# id sets — registry, this scan, and the samples — together, so a module the registry
# cannot reach fails here rather than silently shrinking the suite.
# ---------------------------------------------------------------------------

CALCULATOR_IDS: tuple[str, ...] = tuple(
    description.id for description in CalculatorRegistry().describe_all()
)


def _instances() -> dict[str, BaseCalculator]:
    """Every concrete calculator the registry's modules declare, keyed by `name`."""
    found: dict[str, BaseCalculator] = {}
    for module in discover_calculator_modules():
        for _, member in inspect.getmembers(module, inspect.isclass):
            if member.__module__ != module.__name__:
                continue
            if member is BaseCalculator or not issubclass(member, BaseCalculator):
                continue
            if inspect.isabstract(member):
                continue
            calculator = member()
            found[calculator.name] = calculator
    return found


_INSTANCES: dict[str, BaseCalculator] | None = None


def calculator_for(calc_id: str) -> BaseCalculator:
    """The instance behind one registered id, resolved once per process."""
    global _INSTANCES
    if _INSTANCES is None:
        _INSTANCES = _instances()
    if calc_id not in _INSTANCES:
        raise LookupError(f"no calculator instance for registered id '{calc_id}'")
    return _INSTANCES[calc_id]


class Case(NamedTuple):
    """One registered calculator, one of its declared sample inputs, and the result."""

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

    def computation(self) -> Computation:
        """The per-call audit payload for this input, rebuilt as `_assemble` builds it.

        The ledger invariants read the calculator's five override dicts —
        `derivations`, `ignored_fields`, `imputed_fields`, `defaulted_prose`,
        `considered_absent` — and `RiskResult` deliberately does not carry them: they
        are `_build_variables`'s input, not part of the published envelope. So the
        harness calls `_compute` on the already-validated model, which is exactly
        what the assembly does.
        """
        return self.calculator._compute(self.validated)


# `(id, index, sample)` triples, not assembled cases: the result is built inside the
# fixture so one calculator whose assembly crashes fails its own cases rather than
# becoming a collection error for the whole file, which would hide every other
# calculator's contract results.
_CASE_PARAMS = [
    (calc_id, index, sample)
    for calc_id in CALCULATOR_IDS
    for index, sample in enumerate(SAMPLE_INPUTS[calc_id])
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
# Harness hygiene: the registry, the harness's own discovery and the samples cannot
# drift apart
# ---------------------------------------------------------------------------

def test_harness_covers_every_registered_calculator():
    """Three id sets, one fact: the suite covers the corpus the server exposes.

    The registry's ids, the instances this harness resolves from the same modules,
    and the keys of `tests/contract/samples.py` must be equal. Without the second
    and third comparisons a new calculator would join `CALCULATOR_IDS` and be
    parametrized over an empty sample list, which is coverage that asserts nothing —
    the failure mode the migration guard's `MIGRATED_IDS` list used to make visible.
    """
    registry_ids = set(CALCULATOR_IDS)
    assert set(_instances()) == registry_ids
    assert set(SAMPLE_INPUTS) == registry_ids
    for calc_id, samples in SAMPLE_INPUTS.items():
        assert samples, f"{calc_id} is registered but has no sample input"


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
    # Longest first: a guideline sentence may quote the measure's own label (Duke's
    # "…and a low-risk Duke Treadmill Score…"), and removing the label before the
    # longer action text would corrupt the action and leave its numerals in scope.
    for echo in sorted(echoes, key=len, reverse=True):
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
# Task 30 step 3, as amended: the residue gate is code-scoped.
#
# design §17.2(10) asks that the deleted three-field surface — `risk_level`,
# `score_type`, `score_unit` and the `"Not available"` / `"Not applicable"`
# sentinels — be gone from the package. It is gone from live code, and this test is
# what keeps it gone: every module is parsed, its comments and docstrings blanked,
# and the remaining lines searched.
#
# The gate deliberately does NOT cover comments and docstrings. The calculator
# modules name the deleted `_get_risk_level` and `_risk_level_from_mean` on purpose:
# those sentences are the evidence for the band-delta sweeps (design §6.3.1), for
# which ladder floors were reproduced unchanged and which were restated on the grid,
# and for where each §6.6 reason string came from. Rewording ~60 of them so a grep
# reads zero would delete the reasoning a future reviewer needs, so the check asks
# the prose for tense instead: a mention of a dead symbol must read as history and
# must name the mechanism that replaced it. Widen this test back to comments only
# with a ruling that accepts losing that narrative.
# ---------------------------------------------------------------------------

_DELETED_SURFACE = re.compile(r"risk_level|score_type|score_unit|Not available|Not applicable")


def _live_code(source: str) -> str:
    """The source with every comment and every docstring blanked out.

    String literals that are not docstrings survive the blanking: a calculator that
    still built a message containing `risk_level` would be live residue, and that is
    the case the gate exists for.
    """
    lines = source.splitlines()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            continue
        statement = node.body[0] if node.body else None
        if not (
            isinstance(statement, ast.Expr)
            and isinstance(statement.value, ast.Constant)
            and isinstance(statement.value.value, str)
        ):
            continue
        for row in range(statement.lineno, statement.end_lineno + 1):
            start = statement.col_offset if row == statement.lineno else 0
            end = (
                statement.end_col_offset if row == statement.end_lineno else len(lines[row - 1])
            )
            lines[row - 1] = (
                f"{lines[row - 1][:start]}{' ' * (end - start)}{lines[row - 1][end:]}"
            )
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT:
            row = token.start[0]
            lines[row - 1] = lines[row - 1][: token.start[1]]
    return "\n".join(lines)


def test_no_live_code_in_the_package_names_the_deleted_result_surface():
    package_dir = Path(cardioriskmcp.__file__).parent
    offenders: list[str] = []
    for path in sorted(package_dir.rglob("*.py")):
        for number, line in enumerate(_live_code(path.read_text(encoding="utf-8")).splitlines(), 1):
            match = _DELETED_SURFACE.search(line)
            if match:
                offenders.append(f"{path.relative_to(package_dir)}:{number}: '{match.group()}'")
    assert not offenders, (
        "the deleted result surface is still named in live code: " + "; ".join(offenders)
    )


# ---------------------------------------------------------------------------
# Invariants 11 and 13: the disclosure vocabularies are closed
# ---------------------------------------------------------------------------

def test_11_every_warning_code_is_registered(case: Case):
    for warning in case.result.warnings:
        assert warning.code in WARNING_CODES, f"{warning.code} is not in core/warning_codes.py"
        assert warning.message


def test_13_every_assumption_is_well_formed_and_from_the_closed_vocabulary(case: Case):
    """The §9.3 rows themselves are triggered in each calculator's own test file.

    What the harness can assert for every registered calculator is that a disclosure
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

    The comparison renders first: a `NoBandsPublished` reason may name the node behind
    it (`rcri` cites `ehac270 chk_028_02_d096a019` so the calibration rates it quotes
    are not authorless), and the base renders every warning message, so the raw
    declaration and the emitted prose differ by exactly that substitution.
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
        candidates = []
        for reason, keys in expected.items():
            rendered = render_citation(reason)
            if rendered in warning.message and sorted(
                _keys_named_in(warning.message.replace(rendered, " "), declared_keys)
            ) == sorted(keys):
                candidates.append(reason)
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
# Spec §8 (Task 10): the resolved-variable ledger invariants, numbered 15-22.
#
# Spec §8's claim is that completeness is structural: `_build_variables` walks
# `model_fields`, so a calculator cannot produce a hole. These are the
# cross-calculator checks that keep it true as calculators are added, parametrized
# over the same registry ids and samples as the fourteen above.
#
# The numbering follows spec §8's items 1-8 as `test_15`-`test_22`, and there is no
# `test_20`: §8.6, "every input field carries a `title`", is the same assertion
# `test_every_input_field_carries_a_title` above has made since Task 3 (Ruling 3).
# The gap is intentional and maps to the spec item it stands under.
#
# One test here carries no number: the package-wide scan beside `test_21` that
# keeps the retired names out of live code. It asserts no per-case property, so it
# is named after the invariant 10 gate above it rather than after a spec item.
# ---------------------------------------------------------------------------


def test_15_every_supplied_field_is_ledged(case: Case):
    """Spec §8.1, in the wording Ruling 6 amended it to.

    Every field the caller put in the dict with a non-null value has a row. The
    quantifier runs over the raw values, not over `model_fields_set` alone, because
    an explicit `null` is not supplied (design §4.2) and is deliberately absent from
    the ledger unless the calculator names the field a candidate (§6.2) — a check on
    `model_fields_set` alone would demand rows for those omissions and fail.
    """
    ledged = {variable.field for variable in case.result.variables}
    supplied = {
        name
        for name in case.validated.model_fields_set
        if case.input_data.get(name) is not None
    }
    missing = sorted(supplied - ledged)
    assert not missing, (
        f"{case.calculator.name}: supplied field(s) with no ledger row: "
        f"{', '.join(missing)}"
    )


def test_16_ledger_and_computation_keys_name_real_input_fields(case: Case):
    """Spec §8.2: every name the ledger and the five overrides use is a model field.

    The overrides are read by field name, so a key matching no field is a disclosure
    that discloses nothing. Each has its own `ResultContractError` check in the base
    (`_check_derivation_keys` and its four twins), and this is the corpus-wide
    statement of the rule — including `variables[].field`, which no base check owns,
    and which is the half that fails when a ledger row is built from a name the
    model does not have.
    """
    fields = set(type(case.validated).model_fields)
    computation = case.computation()
    named = (
        {variable.field for variable in case.result.variables}
        | set(computation.derivations)
        | set(computation.imputed_fields)
        | set(computation.defaulted_prose)
        | set(computation.considered_absent)
        | {entry.field for entry in computation.ignored_fields}
    )
    unknown = sorted(named - fields)
    assert not unknown, (
        f"{case.calculator.name}: ledger or override name(s) that are not input "
        f"field(s): {', '.join(unknown)}"
    )


def test_17_ledger_units_are_registered_or_null(case: Case):
    """Spec §8.3: both unit slots speak the closed `INPUT_UNITS` vocabulary.

    Load-bearing, not tidy. Task 4 opened a path where a calculator writes a
    per-call `unit` on a `Derivation` for a field whose input model declares no
    static `units` at all — PREVENT's cholesterol, whose scale `chol_unit` selects —
    so none of the §12 schema checks above ever sees that string. This is the only
    check that does, and it is the reason `Derivation.unit` is a contract surface
    rather than a private detail.
    """
    for variable in case.result.variables:
        for slot in ("unit", "used_unit"):
            stated = getattr(variable, slot)
            assert stated is None or stated in INPUT_UNITS, (
                f"{case.calculator.name}.{variable.field}: {slot} '{stated}' is not "
                f"in core/input_units.py; registered units are {sorted(INPUT_UNITS)}"
            )


def test_18_state_and_value_presence_agree(case: Case):
    """Spec §8.4: the state word and the two value slots tell the same story.

    `Variable` validates two of these rules itself (an `ignored` row requires a
    non-null `value` and a null `used_value`; `not_supplied` requires a null
    `value`), and those are the model's guard. What only a corpus-wide check can
    say is that `supplied` never carries a null, that the three states naming an
    absent input never echo a value into `value`, and that an `imputed` row — the
    one state where the model chose the number — always has a `used_value` to show
    for it.
    """
    for variable in case.result.variables:
        where = f"{case.calculator.name}.{variable.field} ({variable.state})"
        if variable.state in ("not_supplied", "imputed", "defaulted"):
            assert variable.value is None, (
                f"{where}: value {variable.value!r} claims the caller sent a value"
            )
        if variable.state == "supplied":
            assert variable.value is not None, f"{where}: a supplied row has a null value"
        if variable.state == "ignored":
            assert variable.value is not None, (
                f"{where}: the discarded number is the point, and it is null"
            )
            assert variable.used_value is None, (
                f"{where}: a field the model discarded has used_value "
                f"{variable.used_value!r}"
            )
        if variable.state == "imputed":
            assert variable.used_value is not None, (
                f"{where}: an imputed row states no value the model chose"
            )


def test_19_a_null_derivation_means_the_value_was_not_rescaled(case: Case):
    """Spec §8.5: a row that explains nothing must be a row that changed nothing.

    Three clauses, and all three are needed.

    `state == "supplied"`: the other four states each record a decision the
    calculator made, so their prose is never null (Ruling 5).

    `used_value` equals the **validated** value of the field — compared as objects,
    not against a JSON rendering, because a `StrEnum` member survives `model_dump()`
    in python mode and a string comparison would pass for the wrong reason (the note
    Task 2's review carried). Normalisation is allowed (`"F"` to `"female"`); a
    changed number with no stated reason is not.

    `used_unit == unit`: a `Derivation` may legitimately carry only a per-call scale
    fact with null prose (Ruling 9 — PREVENT's mmol/L call states the scale and has
    no conversion to explain), and that is exactly the legal case in which the two
    slots must agree. A row naming two scales and explaining neither is the failure
    `Derivation`'s docstring promises this check owns.
    """
    for variable in case.result.variables:
        if variable.derivation is not None:
            continue
        where = f"{case.calculator.name}.{variable.field}"
        assert variable.state == "supplied", (
            f"{where}: state '{variable.state}' carries no derivation prose, so the "
            "row states a decision with no reason (spec §8.5)"
        )
        assert variable.used_value == getattr(case.validated, variable.field), (
            f"{where}: used_value {variable.used_value!r} is not the validated value "
            f"{getattr(case.validated, variable.field)!r}, and the row states no "
            "derivation to explain the difference"
        )
        assert variable.used_unit == variable.unit, (
            f"{where}: unit {variable.unit!r} and used_unit {variable.used_unit!r} "
            "name different scales with no derivation prose to state the conversion"
        )


def test_21_the_retired_disclosure_names_are_absent(case: Case):
    """Spec §8.7: the three retired names are gone, in the style of invariant 10.

    `imputed_input`, `unit_interpreted` and `model_capped_value` each described a
    fact the ledger now states in the row for the input it is about. The vocabulary
    half is the load-bearing one: `AssumptionKind` is a closed Literal and
    `WARNING_CODES` is the registry invariant 11 reads, so re-adding a name there is
    the only way a calculator can emit it. The record half is the tripwire that
    fires the moment either vocabulary grows back, and the JSON sweep catches a
    retired name reappearing in prose, which is how `unit_interpreted` used to
    travel.
    """
    assert not _RETIRED_DISCLOSURE_NAMES & _ASSUMPTION_KINDS, (
        "retired name(s) in AssumptionKind: "
        f"{sorted(_RETIRED_DISCLOSURE_NAMES & _ASSUMPTION_KINDS)}"
    )
    assert not _RETIRED_DISCLOSURE_NAMES & WARNING_CODES, (
        "retired name(s) in WARNING_CODES: "
        f"{sorted(_RETIRED_DISCLOSURE_NAMES & WARNING_CODES)}"
    )
    for assumption in case.result.assumptions:
        assert assumption.kind not in _RETIRED_DISCLOSURE_NAMES, (
            f"{case.calculator.name}: assumption kind '{assumption.kind}' is retired"
        )
    for warning in case.result.warnings:
        assert warning.code not in _RETIRED_DISCLOSURE_NAMES, (
            f"{case.calculator.name}: warning code '{warning.code}' is retired"
        )
    dumped = case.result.model_dump_json()
    for name in sorted(_RETIRED_DISCLOSURE_NAMES):
        assert name not in dumped, f"{case.calculator.name}: '{name}' is in the result"


def test_no_live_code_in_the_package_names_the_retired_disclosure_names():
    """Spec §8.7's code half, in the style of the invariant 10 gate above.

    `test_21` is the runtime half: it reads the two vocabularies and every emitted
    record. Its reach is the sampled calls, and `Warning.code` is a plain `str`, so a
    retired name in live code on a path no sample takes — a warning assembled from a
    local string, a constant in a module the samples never call — reaches no result
    and trips nothing there. This is the static half of the same claim: every module
    is parsed, its comments and docstrings blanked by `_live_code`, and the remaining
    lines searched.

    The gate is code-scoped for the reason invariant 10 states, and here the prose
    it must not silence is specific: `core/envelope.py`'s §9.1 block, the
    `core/warning_codes.py` header and the `hcm_risk_scd`, `score2_hf` and
    `smart2_hf` docstrings name the retired kinds to record which ledger row
    replaced each of them. A plain `grep -rn` over the package matches those
    sentences and so fails on correct code; this check asks the prose for tense
    instead of demanding it disappear.
    """
    package_dir = Path(cardioriskmcp.__file__).parent
    offenders: list[str] = []
    for path in sorted(package_dir.rglob("*.py")):
        for number, line in enumerate(_live_code(path.read_text(encoding="utf-8")).splitlines(), 1):
            match = _RETIRED_DISCLOSURE_PATTERN.search(line)
            if match:
                offenders.append(f"{path.relative_to(package_dir)}:{number}: '{match.group()}'")
    assert not offenders, (
        "a retired disclosure name is still present in live code: " + "; ".join(offenders)
    )


def test_22_ignored_entries_and_predictor_ignored_warnings_agree(case: Case):
    """Spec §8.8: the ledger's `ignored` rows and the warnings naming them are one list.

    Both directions. Every `ignored` row is named by exactly one `predictor_ignored`
    warning, and every such warning names only `ignored` rows. The second direction
    has the live failure mode: the base builds both from `_ignored_reasons`, the
    mapping filtered to fields with a raw value, so a calculator can name a whole
    family of conditional predictors at once (`score2_hf` names both type 2 diabetes
    details whenever either is supplied). Emit the warnings from the unfiltered
    `computation.ignored_fields` instead and a warning names a field the ledger
    marks `defaulted` — two disclosures about one input that disagree, which is what
    §8.8 forbids.

    The reason prose is stripped before the scan, as invariant 12 strips it, so a
    reason that quotes a field in English ("the supplied age at diabetes
    diagnosis") is not read as a naming of the field it is not.
    """
    fields = sorted(type(case.validated).model_fields)
    ignored = {v.field for v in case.result.variables if v.state == "ignored"}
    warnings = [w for w in case.result.warnings if w.code == _IGNORED_WARNING_CODE]
    reasons = [entry.reason for entry in case.computation().ignored_fields]

    for field in sorted(ignored):
        naming = [w for w in warnings if _keys_named_in(w.message, [field])]
        assert len(naming) == 1, (
            f"{case.calculator.name}: {len(naming)} '{_IGNORED_WARNING_CODE}' "
            f"warning(s) name the ignored row '{field}'"
        )

    for warning in warnings:
        prose = warning.message
        for reason in reasons:
            prose = prose.replace(reason, " ")
        named = _keys_named_in(prose, fields)
        assert named, (
            f"{case.calculator.name}: a '{_IGNORED_WARNING_CODE}' warning names no "
            f"input field: {warning.message!r}"
        )
        strays = sorted(set(named) - ignored)
        assert not strays, (
            f"{case.calculator.name}: '{_IGNORED_WARNING_CODE}' names {strays}, which "
            f"has no 'ignored' ledger row (ignored rows: {sorted(ignored)})"
        )


# ---------------------------------------------------------------------------
# Task 29 Step 2: the guideline block names a source, or says why it cannot.
#
# Every `Guideline` field is optional, so `Guideline()` is a valid model and a
# calculator can pass all fourteen invariants with no provenance at all. The
# design §16 procedure is what fills those fields, and step 4 is the one honest
# way to leave them empty: a score with no ESC anchor keeps `episode` null, puts
# its publication in `primary_publication`, and says so on every result with a
# `no_esc_anchor` warning. This test pins both halves of that — at least one
# source is named, and the no-anchor case is announced rather than silent —
# because a null that means "checked and absent" and a null that means "nobody
# looked" are indistinguishable in the payload.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("calc_id", CALCULATOR_IDS)
def test_guideline_names_at_least_one_source(calc_id: str):
    guideline = calculator_for(calc_id).guideline
    named = [
        field
        for field, value in (
            ("episode", guideline.episode),
            ("definition", guideline.definition),
            ("bands", guideline.bands),
            ("recommendation", guideline.recommendation),
            ("primary_publication", guideline.primary_publication),
        )
        if value
    ]
    assert named, (
        f"{calc_id}: `guideline` names no source in any field, so the result carries "
        "numbers with no provenance (design §16)"
    )


@pytest.mark.parametrize("calc_id", CALCULATOR_IDS)
def test_a_calculator_without_an_esc_anchor_says_so(calc_id: str):
    """The §16 step 4 escape hatch must be announced, not merely present.

    Only checked where it applies: a calculator with an ESC episode has nothing to
    announce, and asserting `no_esc_anchor` is absent everywhere else would make the
    warning code's meaning depend on the other fields rather than on the missing
    anchor.
    """
    calculator = calculator_for(calc_id)
    guideline = calculator.guideline
    if guideline.episode is not None:
        return
    assert guideline.primary_publication, (
        f"{calc_id}: `episode` is null, so design §16 step 4 requires the score's "
        "own publication in `primary_publication`"
    )
    for sample in SAMPLE_INPUTS[calc_id]:
        codes = {warning.code for warning in calculator.calculate(sample).warnings}
        assert "no_esc_anchor" in codes, (
            f"{calc_id}: `episode` is null but this result carries no `no_esc_anchor` "
            "warning, so a caller cannot tell a checked null from an unsearched one"
        )


# ---------------------------------------------------------------------------
# design §12 (Task 28): the input side. An input field that takes a physical
# quantity states its unit twice — once in prose a human reads, once as
# `json_schema_extra={"units": ...}` an agent can act on. The four units checks
# below are what keep the two copies from drifting apart, and what keeps the
# machine-readable copy inside a closed vocabulary; the check after them pins the
# one input rename design §12 puts in scope.
#
# The prose is matched literally and case-insensitively ("Years since first ASCVD
# diagnosis" states years); the declared value is not matched at all, it is looked
# up in `INPUT_UNITS`. That asymmetry is deliberate: prose is English and a
# description may say the same unit several ways, but a units declaration is data,
# and data checked by fuzzy string matching is not checked.
# ---------------------------------------------------------------------------

# Canonical spelling in `core/input_units.py` -> the prose spellings that count as
# stating it. This table is the audit trail: registering a unit means saying here
# how the corpus writes it, and a declaration whose description uses none of the
# listed spellings fails the last check.
_UNIT_PROSE: dict[str, tuple[str, ...]] = {
    "years": ("years",),
    "minutes": ("in minutes",),
    "mmHg": ("mmHg",),
    "mm": ("in mm",),
    "mm/mmHg": ("mm/mmHg",),
    "metres": ("in metres", "in meters"),
    "beats/min": ("beats per minute", "b.p.m."),
    "breaths/min": ("breaths per minute",),
    "degrees_celsius": ("degrees Celsius",),
    "ms": ("milliseconds",),
    "mg/dL": ("mg/dL",),
    "mg/L": ("mg/L",),
    "g/dL": ("g/dL",),
    "mmol/L": ("mmol/L",),
    "mmol/mol": ("mmol/mol",),
    "umol/L": ("umol/L",),
    "pg/mL": ("pg/mL",),
    "ng/L": ("ng/L",),
    "x10^9/L": ("×10^9/L",),
    "x10^3/uL": ("x10^3/uL",),
    "cm2": ("cm2",),
    "kg/m2": ("kg/m2", "kg/m²"),
    "mL/min": ("mL/min",),
    "mL/min/1.73 m2": ("mL/min/1.73 m2", "mL/min/1.73m2", "mL/min/1.73m²"),
    "mL/m2": ("mL/m2",),
    "L/min/m2": ("L/min/m2",),
    "mL/min/kg": ("mL/min/kg",),
    "percent": ("in percent", "in percentage", "in %", "percent predicted", "percentage"),
}


def _json_types(prop: dict) -> set[str]:
    """The JSON types a property accepts, looking through `anyOf`/`oneOf`.

    An optional field is `{anyOf: [{type: number}, {type: null}]}`, so reading
    `prop["type"]` alone would let a nullable `egfr` escape the units invariant.
    """
    types = {prop["type"]} if "type" in prop else set()
    for sub in prop.get("anyOf", []) + prop.get("oneOf", []):
        types |= _json_types(sub)
    return types


def _stated_units(description: str) -> set[str]:
    """Which registered units this description states, by literal spelling."""
    lowered = description.lower()
    return {
        unit
        for unit, spellings in _UNIT_PROSE.items()
        if any(spelling.lower() in lowered for spelling in spellings)
    }


# One pass per calculator: `calculator_for` memoizes the instances, but building an
# input JSON schema is not free and four checks would otherwise pay for it each.
_INPUT_PROPERTIES: dict[str, dict] = {
    calc_id: calculator_for(calc_id).get_input_model().model_json_schema()["properties"]
    for calc_id in CALCULATOR_IDS
}


def _fields(calc_id: str):
    """`(field, property, description)` for one calculator's input schema."""
    return [
        (name, prop, prop.get("description", ""))
        for name, prop in _INPUT_PROPERTIES[calc_id].items()
    ]


@pytest.mark.parametrize("calc_id", CALCULATOR_IDS)
def test_input_units_are_declared_wherever_the_description_states_a_unit(calc_id: str):
    """§12's point: an agent must be able to convert a value before calling.

    A description that says `in mmHg` without a `units` entry is the failure this
    catches — the prose promises a unit the machine-readable contract does not carry.
    """
    for name, prop, description in _fields(calc_id):
        if not _json_types(prop) & {"number", "integer"}:
            continue
        stated = _stated_units(description)
        if stated and "units" not in prop:
            raise AssertionError(
                f"{calc_id}.{name}: description states {sorted(stated)} but declares no "
                "`units`; add json_schema_extra={\"units\": ...} to the field"
            )


@pytest.mark.parametrize("calc_id", CALCULATOR_IDS)
def test_every_declared_input_unit_is_in_the_registered_vocabulary(calc_id: str):
    """A units value outside `INPUT_UNITS` is a contract failure, naming both."""
    for name, prop, _ in _fields(calc_id):
        units = prop.get("units")
        if units is not None and units not in INPUT_UNITS:
            raise AssertionError(
                f"{calc_id}.{name}: units '{units}' is not in core/input_units.py; "
                f"registered units are {sorted(INPUT_UNITS)}"
            )


@pytest.mark.parametrize("calc_id", CALCULATOR_IDS)
def test_input_units_never_appear_on_a_field_that_is_not_a_quantity(calc_id: str):
    """`units` means "this field takes a physical quantity in this unit".

    A bool, string or enum that mentions a unit in its prose — `prevent_cvd_base10y`'s
    `chol_unit` selector, `reveal2`'s `mrap_gt_20` flag — does not take a value in
    that unit, and a `units` entry on it would tell an agent to convert something
    there is nothing to convert.
    """
    for name, prop, _ in _fields(calc_id):
        if "units" in prop and not _json_types(prop) & {"number", "integer"}:
            raise AssertionError(
                f"{calc_id}.{name}: declares units '{prop['units']}' on a field of JSON "
                f"type {sorted(_json_types(prop))}"
            )


@pytest.mark.parametrize("calc_id", CALCULATOR_IDS)
def test_a_declared_input_unit_is_the_unit_its_description_states(calc_id: str):
    """The two copies must agree, not merely both exist.

    `systolic_bp` declaring `mm` while its description says `mmHg` is exactly the
    drift a second representation invites, and it is the one an agent acts on.
    """
    for name, prop, description in _fields(calc_id):
        units = prop.get("units")
        if units is None:
            continue
        assert units in _UNIT_PROSE, f"{calc_id}.{name}: '{units}' has no prose spelling"
        stated = _stated_units(description)
        if units not in stated:
            raise AssertionError(
                f"{calc_id}.{name}: declares units '{units}' but the description states "
                f"{sorted(stated)}: {description!r}"
            )


@pytest.mark.parametrize("calc_id", CALCULATOR_IDS)
def test_no_input_model_names_the_field_gender(calc_id: str):
    """The corpus spells it `sex`; Task 28 removed the last `gender`.

    Pinned corpus-wide rather than only in `test_euroscore_ii.py` because the point
    of the rename is one name across the corpus, and a new calculator could
    reintroduce the old one.
    """
    assert "gender" not in _INPUT_PROPERTIES[calc_id]


@pytest.mark.parametrize("calc_id", CALCULATOR_IDS)
def test_every_input_field_carries_a_title(calc_id: str):
    """The resolved-variable ledger's label falls back to the snake_case field
    name when the input field has no pydantic `title` (spec §6.4), so an
    untitled field makes the ledger read like code to an agent extracting
    values from a ward note. Every input field carries one.
    """
    untitled = [
        name
        for name, field in calculator_for(calc_id).get_input_model().model_fields.items()
        if not field.title
    ]
    assert not untitled, f"{calc_id}: input field(s) without a title: {', '.join(untitled)}"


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
    for calc_id in CALCULATOR_IDS:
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
