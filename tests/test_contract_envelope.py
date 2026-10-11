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

The design §12 input-side checks (Task 28) are parametrized over the same ids but
walk the input JSON schema rather than a result: an input field that states a unit
in prose must declare it machine-readably, the declaration must be in the closed
`INPUT_UNITS` vocabulary, it must never sit on a field that is not a quantity, and
it must agree with the prose it is supposed to mirror.

The harness loads each calculator module by path instead of going through
`CalculatorRegistry`, which instantiates all 33 calculators and cannot work while the
unmigrated ones are abstract. That loader lives in
`tests/contract/migration.py:load_calculator` and is called for every migrated id by
`tests/conftest.py` before collection starts, so a test module sorting before this
one can import its own calculator too. Task 30 replaces both with registry discovery.
"""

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
)
from cardioriskmcp.core.envelope import HORIZON_PATTERN, AssumptionKind, Measure, RiskResult
from cardioriskmcp.core.input_units import INPUT_UNITS
from cardioriskmcp.core.resolution import resolve_band
from cardioriskmcp.core.warning_codes import WARNING_CODES
from tests.contract.migration import (
    MIGRATED_IDS,
    PRELOADED_IDS,
    SAMPLE_INPUTS,
    load_calculator,
)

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
    calculator = load_calculator(calc_id)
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


def test_conftest_preloads_every_migrated_id():
    """The path-loading device must run at conftest time, not merely at harness time.

    `PRELOADED_IDS` is filled only by `preload_migrated()`, which `tests/conftest.py`
    calls before collection. A migrated calculator whose test file sorts before this
    one (`test_cha2ds2_va.py`, `test_cha2ds2_vasc.py`) imports its module during
    collection, and without that preload the import runs `calculators/__init__.py`,
    hits the first unmigrated sibling and leaves the file a collection error — so the
    migration gate's error count stops tracking the work. Asserting the preload set
    rather than `sys.modules` keeps the check about the ordering, which is the part
    that can rot silently.
    """
    assert set(MIGRATED_IDS) == PRELOADED_IDS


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

@pytest.mark.parametrize("calc_id", MIGRATED_IDS)
def test_guideline_names_at_least_one_source(calc_id: str):
    guideline = load_calculator(calc_id).guideline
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


@pytest.mark.parametrize("calc_id", MIGRATED_IDS)
def test_a_calculator_without_an_esc_anchor_says_so(calc_id: str):
    """The §16 step 4 escape hatch must be announced, not merely present.

    Only checked where it applies: a calculator with an ESC episode has nothing to
    announce, and asserting `no_esc_anchor` is absent everywhere else would make the
    warning code's meaning depend on the other fields rather than on the missing
    anchor.
    """
    calculator = load_calculator(calc_id)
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


# One pass per calculator: `load_calculator` memoizes on `sys.modules`, but the
# schema build is not free, and four checks would otherwise pay for it each.
_INPUT_PROPERTIES: dict[str, dict] = {
    calc_id: load_calculator(calc_id).get_input_model().model_json_schema()["properties"]
    for calc_id in MIGRATED_IDS
}


def _fields(calc_id: str):
    """`(field, property, description)` for one calculator's input schema."""
    return [
        (name, prop, prop.get("description", ""))
        for name, prop in _INPUT_PROPERTIES[calc_id].items()
    ]


@pytest.mark.parametrize("calc_id", MIGRATED_IDS)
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


@pytest.mark.parametrize("calc_id", MIGRATED_IDS)
def test_every_declared_input_unit_is_in_the_registered_vocabulary(calc_id: str):
    """A units value outside `INPUT_UNITS` is a contract failure, naming both."""
    for name, prop, _ in _fields(calc_id):
        units = prop.get("units")
        if units is not None and units not in INPUT_UNITS:
            raise AssertionError(
                f"{calc_id}.{name}: units '{units}' is not in core/input_units.py; "
                f"registered units are {sorted(INPUT_UNITS)}"
            )


@pytest.mark.parametrize("calc_id", MIGRATED_IDS)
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


@pytest.mark.parametrize("calc_id", MIGRATED_IDS)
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


@pytest.mark.parametrize("calc_id", MIGRATED_IDS)
def test_no_input_model_names_the_field_gender(calc_id: str):
    """The corpus spells it `sex`; Task 28 removed the last `gender`.

    Pinned corpus-wide rather than only in `test_euroscore_ii.py` because the point
    of the rename is one name across the corpus, and a new calculator could
    reintroduce the old one.
    """
    assert "gender" not in _INPUT_PROPERTIES[calc_id]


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
        calculator = load_calculator(calc_id)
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
