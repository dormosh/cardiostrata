"""Abstract base class for cardiovascular risk calculators.

Design §10.1 makes the base the only place a result is built. A calculator declares
`guideline`, `measures` and `headline`, and implements `_compute`, which returns raw
values plus its per-call audit payload and disclosures. The base then validates the
input, asserts the returned value set matches the declared measure set, rounds each
value to the precision that measure declares, resolves the band triple from the
declared ladder (choosing a `ByInput` ladder from the validated input), selects the
actions the value has crossed, generates the interpretation sentence, emits the
design §6.6 standing warning that a `NoBandsPublished` declaration obliges, builds
the resolved-variable ledger from the validated model, the raw input dict and the
calculator's per-call `derivations`, `ignored_fields`, `imputed_fields`,
`defaulted_prose` and `considered_absent` (design §6.1, §6.3, §5; spec §3, §4.2, §6.2),
points `headline` at exactly one measure and validates the envelope.

There is no path by which a subclass returns a result model, and no `_get_risk_level`
for a calculator to drift: 33 implementations of band logic collapse into the one
resolver in `core/resolution.py`.

Failure phases are typed apart (design §11): a bad input raises `ValidationError` from
the validation step, and anything that goes wrong after it raises
`ResultContractError`. A caller can therefore tell "your data was wrong" from "this
calculator module is broken" without reading the message.
"""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Callable, Dict, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.fields import FieldInfo

from cardioriskmcp import __version__ as _PACKAGE_VERSION
from cardioriskmcp.core.declaration import (
    BandLadder,
    ByInput,
    MeasureSpec,
    NoBandsPublished,
    NotApplicable,
)
from cardioriskmcp.core.citations import (
    CORPUS_STAMP,
    guideline_edition,
    guideline_title,
    render_citation,
)
from cardioriskmcp.core.envelope import (
    CONTRACT_VERSION,
    Action,
    Assumption,
    Guideline,
    Measure,
    Provenance,
    ResultContractError,
    RiskResult,
    Unit,
    Variable,
    VariableState,
    Warning,
)
from cardioriskmcp.core.resolution import (
    generate_interpretation,
    resolve_band,
    select_actions,
)

# The design §6.6 standing warning is emitted by the base from the declaration, so
# the code lives here rather than in 33 modules. It is registered in
# `core/warning_codes.py`, and `tests/test_contract_envelope.py` invariant 11 keeps
# it registered.
_NO_BANDS_WARNING_CODE = "no_published_risk_categories"

# Design §5: a supplied input the model read on one branch and discarded on another
# is named by `Computation.ignored_fields`, and the base emits the
# `predictor_ignored` warning from those same entries — one per distinct reason, in
# the §6.6 grouping — so the ledger row and the warning cannot drift apart. It is
# registered in `core/warning_codes.py`.
_IGNORED_WARNING_CODE = "predictor_ignored"


def normalize_sex(v: Any) -> str:
    """Normalize sex field: case-insensitive, accepts 'm'/'f' short forms."""
    if isinstance(v, str):
        lower = v.strip().lower()
        if lower in ("m", "male"):
            return "male"
        if lower in ("f", "female"):
            return "female"
    raise ValueError("Invalid sex value. Must be 'male' or 'female' (or 'm'/'f')")


def _declared_units(field: FieldInfo) -> str | None:
    """The field's `json_schema_extra={"units": ...}` declaration, or None.

    Membership of `core/input_units.INPUT_UNITS` is the contract suite's check, not
    this one — the same division of labour as `Warning.code`. The base echoes what
    the model declares.
    """
    extra = field.json_schema_extra
    return extra.get("units") if isinstance(extra, dict) else None


def _round_used_value(value: Any) -> Any:
    """A numeric derivation `used_value` is rounded to 3 decimal places (design §4.2).

    Only numbers: a derivation on a boolean, string or enum field repeats the value.
    `bool` is an `int` subclass and is not a quantity, so it is excluded.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return value
    return round(value, 3)


class _Declared:
    """Type of the sentinel meaning "this unit slot takes the field's declaration"."""


_DECLARED_UNITS = _Declared()


def _ledger_entry(
    name: str,
    field: FieldInfo,
    *,
    state: VariableState,
    value: Any,
    used_value: Any,
    derivation: str | None,
    unit: str | None = None,
    used_unit: str | None | _Declared = _DECLARED_UNITS,
) -> Variable:
    """One `variables[]` row, built from the field's own declarations.

    Every state the base emits constructs its row here, because what never varies
    is the field's identity: `label` is its `title` and the scale it declares is
    the scale both unit slots default to (design §6.1, §6.4). A state overrides a
    unit slot only when it has a per-call fact to state — `Derivation.unit` for a
    conversion conditional on a selector (§6.3), an explicit null for a value the
    model never consumed (`ignored`, §5, and `not_supplied`, §6.2).
    """
    declared = _declared_units(field)
    return Variable(
        field=name,
        label=field.title or name,
        state=state,
        value=value,
        unit=declared if unit is None else unit,
        used_value=used_value,
        used_unit=declared if isinstance(used_unit, _Declared) else used_unit,
        derivation=derivation,
    )


def _model_default(field: FieldInfo) -> Any:
    """The value the model falls back to, or None when it has nothing to fall back to.

    A required field and a field whose default is literally `None` are one case for
    the ledger: there is no value to name in prose, so an unsupplied field of that
    shape gets no entry at all (design §6.2).
    """
    if field.is_required():
        return None
    if field.default_factory is not None:
        return field.default_factory()
    return field.default


def _default_text(default: Any) -> str:
    """The model default as the caller would have written it, for the derivation prose.

    An enum default is named by its value — `'original'`, not `GenevaVersion.ORIGINAL`
    — because that is the string the caller would have sent (design §4.2).
    """
    if isinstance(default, Enum):
        default = default.value
    if isinstance(default, str):
        return f"'{default}'"
    return repr(default)


# Stamped onto every result: the envelope contract this release emits, the release
# itself, and the guideline snapshot its citations resolved against. A stored payload
# can then be re-read years later without guessing which edition of which table its
# band came from.
PROVENANCE = Provenance(
    contract_version=CONTRACT_VERSION,
    package_version=_PACKAGE_VERSION,
    corpus_stamp=CORPUS_STAMP,
)


class CalculatorInput(BaseModel):
    """Base model for calculator input data.

    A field that takes a physical quantity states its unit twice: in the
    `description` a human reads, and as `json_schema_extra={"units": ...}` so an
    agent holding the value in another convention can convert it before calling
    (design §12). The declared value is a member of `INPUT_UNITS` in
    `core/input_units.py` — one canonical spelling per unit, because the corpus
    prose already drifts (`mmHg` against `mm Hg`, `kg/m2` against `kg/m²`).
    `tests/test_contract_envelope.py` checks all four ways the two copies can come
    apart: prose without a declaration, a declaration outside the vocabulary, a
    declaration on a field that is not a quantity, and a declaration that
    contradicts its own description.
    """
    # An unknown key is refused rather than ignored. A caller that mistypes
    # `systolic_pressure` next to a complete set of valid fields would otherwise get
    # a score computed without that variable and no sign of it - the one failure mode
    # a clinical tool cannot have.
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


I = TypeVar("I", bound=CalculatorInput)


class MeasureSummary(BaseModel):
    """One declared measure as the discovery surface shows it (design §11).

    `key`, `label`, `unit` and `horizon` only: enough for a caller to pick a
    calculator and read its numbers before calling it, and nothing that varies per
    call. There is no `headline` here — for the selector-driven calculators it is
    resolved per call, so a discovery-time value would be a guess — and no band
    fields, because those are results rather than declarations.
    """

    model_config = ConfigDict(frozen=True)

    key: str
    label: str
    unit: Unit
    horizon: str


class CalculatorDescription(BaseModel):
    """Metadata about a registered calculator (design §11).

    Nothing here is hand-written: `input_schema` comes from the calculator's input
    model, `output_schema` from the shared `RiskResult` type, and `measures` /
    `measure_keys` from its `MeasureSpec` declarations. `schema` was renamed to
    `input_schema` because it shadowed a `BaseModel` attribute and warned on every
    import.

    There is no per-calculator unit field. The unit field the old three-field result
    carried described its one score; the envelope has `scores[]`, each measure
    carrying its own unit, and 8 of the 33 calculators declare measures in more than
    one unit. A summary field would be a second, weaker statement of a fact the
    measures already state precisely.
    """

    model_config = ConfigDict(frozen=True, protected_namespaces=())

    id: str
    description: str
    measures: list[MeasureSummary]
    measure_keys: list[str]
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]


class Derivation(BaseModel):
    """What one call did to one input's value (design §6.3).

    Carried in `Computation.derivations`, keyed by input field name. `used_value`
    is the number this call consumed in place of the supplied one: the quantity
    expressed in the scale the model's equations consume it in — never an
    intermediate term of the equation (spec §2 N1) — and equally the published cap
    a model puts on a supplied value, which is how `hcm_risk_scd` ledges a wall
    thickness above 35 mm. The base rounds `used_value` to 3 decimal places when it
    is numeric and `derivation` explains the change. A numeric value with null
    prose passes through untouched: §8.5 rule 5 allows null prose only where
    `used_value` equals the validated value. `used_unit` is a member of
    `core/input_units.INPUT_UNITS`, never the output `Unit` Literal.

    `unit` overrides the field's static `units` declaration for this entry, because
    a conversion is genuinely conditional on a selector (PREVENT divides
    cholesterol by 38.67 only when `chol_unit` is `mg/dl`) and the supply scale is
    then a per-call fact no input model can state. A clamp leaves `unit` unset: the
    scale the caller sent and the scale the model consumed are the same one, and
    only the number moved. A present `derivation` prose states the arithmetic a
    clinician needs to redo the row — the factor for a conversion, the cap and what
    it does to the risk for a clamp; null prose is legal only where the entry states
    a scale and there is no conversion to explain (spec §8.5: a null derivation
    requires `used_unit == unit`).
    """

    unit: str | None = None
    used_value: Any
    used_unit: str | None = None
    derivation: str | None = None


class IgnoredField(BaseModel):
    """One supplied input this call read on one branch and discarded on another.

    Carried in `Computation.ignored_fields`. `field` names the input field and
    `reason` is the prose saying why the model did not use it. The reason is what
    the base groups by, so two fields discarded by one branch share one `reason`
    string and produce one warning naming both (design §5, decision B).

    The base does two things with one entry, and that is the point: it ledges the
    field with `state="ignored"`, `used_value=null` and `derivation` set to
    `reason`, and it emits the `predictor_ignored` warning. A calculator writes
    neither the row nor the warning.
    """

    field: str
    reason: str


class ImputedField(BaseModel):
    """One absent input the model chose a value for (spec §3, §4.2).

    Carried in `Computation.imputed_fields`, keyed by input field name. `value` is
    what the model used in the caller's place and `derivation` is the prose saying
    where it came from — the derivation-cohort median for this sex, the cap the
    patient's own age put on it, and the clinical consequence of the substitution.

    The prose is calculator-authored on purpose. Ruling 5 makes `derivation`
    non-null for an `imputed` row, and the base cannot know which cohort a value
    came from, so a generated sentence would be the disclosure regression this
    feature exists to prevent: SCORE2-HF's imputation understates risk in
    long-duration diabetes, and that sentence has to survive the retirement of the
    warning that used to carry it.

    There is no `used_unit`: the caller supplied no value, so the supply scale is
    nothing, and the scale the model consumed the imputed number in is the input
    field's own `units` declaration, which the base already reads. A
    calculator-authored unit would be a third source for a fact the input model owns.
    """

    value: Any
    derivation: str


class Computation(BaseModel):
    """What a calculator's `_compute` returns (design §10.2).

    `values` maps each declared measure key to the raw number the model produced, or
    `None` where the model cannot produce one (design §5.4) — the base rounds it to
    the declared precision, so a calculator must not round it here. `audit` is the
    calculator's own typed per-item breakdown, and `assumptions`/`warnings` are the
    disclosures only that calculator can know: which selector it defaulted, which
    factor it applied. The base appends its own records to these lists rather than
    replacing them. `derivations` is keyed by input field name and is read by
    `_build_variables`, which hands the named entry's scale to that field's ledger
    row (design §6.3). `ignored_fields` names the supplied inputs this call
    discarded: `_build_variables` ledges each one as `ignored` and `_ignored_warnings`
    emits the `predictor_ignored` warning from the same list (design §5).
    `imputed_fields` names the absent inputs the model chose a value for, and
    `defaulted_prose` replaces the generated default sentence on a `defaulted` row
    the calculator has something more specific to say about — `_build_variables`
    reads both (spec §3, §4.2, §4.3). `considered_absent` names the absent inputs
    this call *would have read*, keyed by field name and carrying the prose saying
    what the model did without them: `_build_variables` ledges each one as
    `not_supplied`, the only path that state has (spec §6.2, Ruling 13).
    """

    values: dict[str, float | None]
    audit: BaseModel | None = None
    assumptions: list[Assumption] = Field(default_factory=list)
    warnings: list[Warning] = Field(default_factory=list)
    derivations: dict[str, Derivation] = Field(default_factory=dict)
    ignored_fields: list[IgnoredField] = Field(default_factory=list)
    imputed_fields: dict[str, ImputedField] = Field(default_factory=dict)
    defaulted_prose: dict[str, str] = Field(default_factory=dict)
    considered_absent: dict[str, str] = Field(default_factory=dict)


class BaseCalculator(ABC, Generic[I]):
    """Abstract base class for all cardiovascular risk calculators.

    A subclass declares three class attributes and computes one `Computation`:

    - `guideline`: where its definitions, bands and recommendations come from.
    - `measures`: one `MeasureSpec` per numeric output, each stating its label, unit,
      direction, horizon, precision and band state (design §6.1, §10.2).
    - `headline`: the key of the measure the caller should read first, or a callable
      taking the validated input — a selector moves this pointer and nothing else
      (design §5.1, §5.2).
    - `measures_for(validated)`: the measures this call emits, when they vary with
      the input. The default returns `measures`; `life_hf`, `life_preserved` and
      `smart2_hf` key some measure names on the selected horizon and add a
      counterfactual family only when the caller asked for one.
    - `_compute(p)`: the arithmetic, returning raw values.

    `calculate()` is the assembly and is not overridden by subclasses.
    """

    guideline: Guideline
    measures: tuple[MeasureSpec, ...]
    headline: str | Callable[[I], str]

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the name of the calculator."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Return a description of the calculator."""
        ...

    def calculate(self, input_data: Dict[str, Any]) -> RiskResult:
        """Assemble this calculator's result envelope.

        Validates the input, calls `_compute`, and builds one `Measure` per declared
        `MeasureSpec`: round, band, cross actions, interpret. The measure-key set is
        checked before anything is assembled, so a `_compute` that drops or invents a
        measure cannot produce a partial result.

        Args:
            input_data: Raw input dictionary from the caller. It is kept alongside the
                validated model so the ledger can report the value as the caller sent
                it (design §4.2, §6.1).

        Returns:
            The `RiskResult` envelope for this call.

        Raises:
            pydantic.ValidationError: If input data fails validation. This is the
                only place a `ValidationError` escapes, so a caller can read one as
                "the input was wrong".
            ResultContractError: If assembly fails — a defect in this calculator,
                never in the caller's data. See `_assemble`.
        """
        validated = self.get_input_model().model_validate(input_data)
        try:
            return self._assemble(validated, input_data)
        except ValidationError as exc:
            raise ResultContractError(
                f"{self.name} assembled a result that fails the envelope contract: {exc}"
            ) from exc

    def _assemble(self, validated: I, raw: Dict[str, Any]) -> RiskResult:
        """Everything that happens after the input validated.

        Split out so the boundary between "the caller was wrong" and "this calculator
        is wrong" is a line of code rather than a convention: a `ValidationError`
        raised here can only come from building the envelope, or from a calculator's
        own model inside `_compute`, so `calculate` translates it to
        `ResultContractError`. Without that translation the registry cannot say
        "input validation error" truthfully, and a calculator that breaks the
        contract is reported as a caller mistake (design §11).

        `raw` is the unvalidated dict the caller handed `calculate`. It travels
        alongside `validated` because the ledger's `value` is what the agent actually
        sent, before meaning-preserving normalisation (design §4.2, decision E).
        """
        computation = self._compute(validated)
        specs = self.measures_for(validated)
        self._check_measure_keys(computation, specs)
        self._check_warning_ownership(computation)
        self._check_derivation_keys(computation)
        self._check_ignored_fields(computation)
        self._check_imputed_fields(computation)
        self._check_defaulted_prose(computation)
        self._check_considered_absent(computation, validated, raw)

        scores: list[Measure] = []
        ladder_assumptions: list[Assumption] = []
        # reason -> measure keys, in declaration order: design §6.6 warns once per
        # distinct reason rather than once per key, because `grace2` has three
        # unbanded measures that share one published gap.
        unbanded: dict[str, list[str]] = {}

        for spec in specs:
            ladder, unbanded_state, bucket, declared_actions = (
                self._resolve_band_declaration(spec, validated)
            )
            raw_value = computation.values[spec.key]
            value = None if raw_value is None else round(raw_value, spec.precision)
            scores.append(
                self._build_measure(
                    spec, value, ladder, unbanded_state, declared_actions
                )
            )
            if isinstance(spec.bands, ByInput):
                ladder_assumptions.append(
                    self._ladder_assumption(spec, spec.bands, bucket)
                )
            if isinstance(unbanded_state, NoBandsPublished):
                unbanded.setdefault(unbanded_state.reason, []).append(spec.key)

        return RiskResult(
            calculator_id=self.name,
            provenance=PROVENANCE,
            guideline=self._rendered_guideline(),
            headline=self._resolve_headline(validated),
            scores=scores,
            variables=self._build_variables(validated, raw, computation),
            audit=computation.audit,
            assumptions=[*computation.assumptions, *ladder_assumptions],
            warnings=[
                self._rendered_warning(warning)
                for warning in (
                    *computation.warnings,
                    *self._no_bands_warnings(unbanded),
                    *self._ignored_warnings(computation, raw),
                )
            ],
        )

    def _rendered_guideline(self) -> Guideline:
        """This calculator's `Guideline` as a caller should read it.

        The declaration is the machine layer: node ids, because the audit chain
        (`docs/audit/esc-grounding/`, the matrix's evidence index) resolves ids and
        a paraphrase resolves nothing. The payload is the human layer: what the
        guideline prints for that node, and which guideline it is. Both are derived
        from the same declaration, so neither can drift away from the other, and
        `tests/test_core_citations.py` fails if a raw id survives into a result.

        `title` and `edition` come from the episode code, so no calculator can
        state an edition its own cited nodes do not belong to.
        """
        def rendered(value: str | None) -> str | None:
            return None if value is None else render_citation(value)

        declared = self.guideline
        return declared.model_copy(
            update={
                "definition": rendered(declared.definition),
                "bands": rendered(declared.bands),
                "recommendation": rendered(declared.recommendation),
                "title": guideline_title(declared.episode),
                "edition": guideline_edition(declared.episode),
            }
        )

    @staticmethod
    def _rendered_warning(warning: Warning) -> Warning:
        """A disclosure whose message names the guideline node, not its id.

        The message is authored in the calculator (or by the base, for a standing
        warning) and may cite nodes; the id is the audit key, so it stays in the
        source and never reaches a caller.
        """
        return warning.model_copy(update={"message": render_citation(warning.message)})

    @staticmethod
    def _rendered_action(action: Action) -> Action:
        """The crossed action, with its source named as the guideline names it.

        `model_copy` rather than mutation: `spec.actions` is module-level data
        shared by every call, and `BandLadder`/`Action` are frozen for exactly that
        reason.
        """
        return action.model_copy(update={"source": render_citation(action.source)})

    def _build_variables(
        self, validated: I, raw: Dict[str, Any], computation: Computation
    ) -> list[Variable]:
        """One ledger entry per input field this call read, in declaration order.

        The base walks `model_fields` rather than asking the calculator to report,
        so completeness is structural: every supplied field is in `variables[]` by
        construction and a calculator cannot produce a hole (design §8). It reads the
        validated model for the field set, the `title` and the
        `json_schema_extra={"units": ...}` declaration, and the raw dict for `value`
        (§6.1).

        All five states are reachable from here:

        - `supplied` — the caller set the field to something non-null. `value` is the
          raw input, `used_value` the validated one, and `derivation` is null because
          nothing but meaning-preserving normalisation happened between them (§4.2).
          A field named in `computation.derivations` is the exception: the entry
          overrides `unit`, `used_value`, `used_unit` and `derivation` for this row,
          because a conversion conditional on a selector makes the supply scale a
          per-call fact the input model cannot declare (§6.3).
        - `ignored` — a field named in `computation.ignored_fields` (§5). It is
          reclassified out of the supplied arm: `value` is the raw number the caller
          sent, because the discarded value is the point, and `used_value` and
          `used_unit` are null because the model never consumed it. `derivation` is
          the entry's `reason`, and `_ignored_warnings` emits the matching
          `predictor_ignored` warning from the same entry.
        - `imputed` — a field named in `computation.imputed_fields` (spec §3, §4.2):
          the caller sent nothing and the model chose a value from published cohort
          statistics. `value` stays null, `used_value` is the entry's value, both unit
          slots are the field's declared scale — the model consumed the imputed number
          in the caller's own unit, so there is no second scale to state — and
          `derivation` is the entry's prose, which is calculator-authored because the
          base cannot know which cohort a value came from. The arm sits behind the
          supplied arm, so a calculator can never overwrite a number the caller sent.
        - `defaulted` — the caller did not supply it (or supplied an explicit null,
          which §4.2 counts as not supplied) and the model has a non-null default to
          fall back to. `value` is null and the derivation names that default: §8.5
          allows a null derivation only for a supplied field. A field named in
          `computation.defaulted_prose` keeps this state and takes its derivation from
          the dict instead, because a default that is also the model's centring value
          is a fact no generated sentence can state (spec §4.3). A nullable field with
          a non-null default that was handed an explicit null keeps the null, so the
          default was not used and there is no value to name: it falls through to
          omission with the rest.

        Everything else gets no entry: a field the caller did not supply and that has
        no default to name is omitted, which is §6.2's "the default is: no absent
        entries" and what keeps a 26-field model from echoing 20 rows of noise.

        - `not_supplied` — that omitted case, reached only when the calculator names
          the field in `computation.considered_absent` for this call (§6.2).
          `value`, `used_value` and `used_unit` are null, because the caller sent
          nothing and the model consumed nothing, while `unit` stays the field's
          declared scale: the scale a caller *would* have sent in is a fact the input
          model owns. `derivation` is the calculator's prose saying what it did
          without the field — which is why candidacy is a dict carrying prose and not
          a list of names (Ruling 13). These rows are appended after the
          declaration-order rows, so the echo of what did not arrive cannot interleave
          the record of what did, and a field that already has a row keeps it:
          `defaulted` and `imputed` each state a value the model used, which is
          strictly more than `not_supplied` can say.

        A `derivations` key naming no field of the model is rejected before this
        method runs, by `_check_derivation_keys`; an `ignored_fields`,
        `imputed_fields`, `defaulted_prose` or `considered_absent` name likewise, by
        `_check_ignored_fields`, `_check_imputed_fields`, `_check_defaulted_prose`
        and `_check_considered_absent`. Those checks ask only whether the key is a
        real field; `_check_overrides_ledged` runs after the rows exist and asks the
        stronger question, because an arm can decline a real field — a
        `defaulted_prose` key on an omitted field with no default, or a `derivations`
        key on a field the caller never sent — and prose that reaches no row is a
        disclosure nobody can read.

        An `ignored_fields` name is the one exception, and it is deliberate:
        `_ignored_reasons` drops a name with no raw value, which is what lets a
        calculator name a whole family of conditional predictors at once
        (`score2_hf`'s two type 2 diabetes details) and what keeps spec §8's
        invariant 8 true, that a `predictor_ignored` warning names only `ignored`
        rows.
        """
        fields_set = validated.model_fields_set
        derivations = computation.derivations
        ignored = self._ignored_reasons(computation, raw)
        imputed = computation.imputed_fields
        defaulted_prose = computation.defaulted_prose
        model_fields = type(validated).model_fields
        variables: list[Variable] = []

        for name, field in model_fields.items():
            if name in ignored:
                variables.append(
                    _ledger_entry(
                        name,
                        field,
                        state="ignored",
                        value=raw[name],
                        used_value=None,
                        used_unit=None,
                        derivation=ignored[name],
                    )
                )
                continue

            if name in fields_set and raw.get(name) is not None:
                supplied = derivations.get(name)
                if supplied is not None:
                    variables.append(
                        _ledger_entry(
                            name,
                            field,
                            state="supplied",
                            value=raw[name],
                            unit=supplied.unit,
                            # §4.2 rounds a *converted* quantity, and the prose is
                            # what makes the rounded number reproducible. With no
                            # prose there is no stated conversion, so §8.5 rule 5
                            # requires the value to pass through exactly.
                            used_value=(
                                supplied.used_value
                                if supplied.derivation is None
                                else _round_used_value(supplied.used_value)
                            ),
                            used_unit=supplied.used_unit,
                            derivation=supplied.derivation,
                        )
                    )
                    continue
                variables.append(
                    _ledger_entry(
                        name,
                        field,
                        state="supplied",
                        value=raw[name],
                        used_value=getattr(validated, name),
                        derivation=None,
                    )
                )
                continue

            entry = imputed.get(name)
            if entry is not None:
                variables.append(
                    _ledger_entry(
                        name,
                        field,
                        state="imputed",
                        value=None,
                        used_value=entry.value,
                        derivation=entry.derivation,
                    )
                )
                continue

            default = _model_default(field)
            used = getattr(validated, name)
            if default is None or used is None:
                continue

            derivation = defaulted_prose.get(name)
            if derivation is None:
                derivation = (
                    f"not supplied; the model default {_default_text(default)} was used"
                )
            variables.append(
                _ledger_entry(
                    name,
                    field,
                    state="defaulted",
                    value=None,
                    used_value=used,
                    derivation=derivation,
                )
            )

        ledged = {entry.field for entry in variables}
        for name, prose in computation.considered_absent.items():
            if name in ledged:
                continue
            variables.append(
                _ledger_entry(
                    name,
                    model_fields[name],
                    state="not_supplied",
                    value=None,
                    used_value=None,
                    used_unit=None,
                    derivation=prose,
                )
            )

        self._check_overrides_ledged(computation, variables)
        return variables

    def _check_overrides_ledged(
        self, computation: Computation, variables: list[Variable]
    ) -> None:
        """Reject an override key that produced no ledger row (design §8).

        The five `Computation` overrides are keyed by input field name, and the
        per-field checks (`_check_derivation_keys` and its four twins) ask only
        whether a key names a field of the model. That is not enough: an arm can
        decline a real field. A `defaulted_prose` key on a field the caller omitted
        and that has no default reaches no row, so the sentence explains nothing, and
        a `derivations` key on a field the caller never sent is consulted only inside
        the supplied arm and so vanishes — the drop Task 4's review carried forward,
        unreachable today only because PREVENT and HCM derive required fields. Each
        is a disclosure that discloses nothing, silently.

        Checking it after the rows exist is what makes the contract suite's
        completeness invariants (spec §8.1-§8.5) enforcement rather than observation:
        with a silent drop, an override that stopped applying reads as a clean ledger.

        `imputed_fields` and `considered_absent` are named for symmetry and are
        tripwires: an imputation reaches a row for any real field (the imputed arm is
        the fall-through for a field that is neither supplied nor ignored), and a
        candidacy declaration appends its own row. `ignored_fields` is excluded, and
        deliberately: `_ignored_reasons` drops a name with no raw value so a
        calculator can name a whole family of conditional predictors at once
        (`score2_hf`'s two type 2 diabetes details), and the dropped name keeps the
        row its own state gives it.
        """
        ledged = {entry.field for entry in variables}
        groups = (
            ("derivations", set(computation.derivations)),
            ("imputed_fields", set(computation.imputed_fields)),
            ("defaulted_prose", set(computation.defaulted_prose)),
            ("considered_absent", set(computation.considered_absent)),
        )
        problems = [
            f"{label}: {', '.join(sorted(keys - ledged))}"
            for label, keys in groups
            if keys - ledged
        ]
        if problems:
            raise ResultContractError(
                f"{self.name}._compute returned an override for an input field the "
                "ledger has no row for — " + "; ".join(problems) + ". A derivation, "
                "imputation, default sentence or absent candidacy that reaches no "
                "variables[] row is a disclosure nobody can see (design §8)"
            )

    def measures_for(self, validated: I) -> tuple[MeasureSpec, ...]:
        """The measures this call emits; the default is the declared tuple.

        Some calculators key measure names on a selected horizon
        (`hf_hosp_or_death_free_survival_<years>`) or own a family that exists only
        for a call that asked for it (the `_on_proposed_regimen` twins). Those sets
        are resolved from the validated input, exactly as `headline` already is —
        call-dependence is an accepted shape in this contract, not a new idea. The
        key-set assertion, the build loop and the standing-warning grouping all
        work from this resolved tuple, so `measures` remains the declaration and
        `measures_for` is what one call emits.
        """
        return self.measures

    @abstractmethod
    def _compute(self, p: I) -> Computation:
        """Run the model and return its raw values.

        Called with the validated input. No rounding, no banding, no result model:
        the base owns all three.
        """
        ...

    def _check_measure_keys(
        self, computation: Computation, specs: tuple[MeasureSpec, ...]
    ) -> None:
        """Assert `set(values) == {m.key for m in measures_for(validated)}` (§10.2).

        Both directions are named in one error: a dropped measure would silently
        shrink the contract, and an invented one would be unreachable by a caller
        reading the declared schema.
        """
        declared = {spec.key for spec in specs}
        produced = set(computation.values)
        missing = sorted(declared - produced)
        extra = sorted(produced - declared)
        if not missing and not extra:
            return
        problems = []
        if missing:
            problems.append(f"missing declared measure(s): {', '.join(missing)}")
        if extra:
            problems.append(f"values for undeclared measure(s): {', '.join(extra)}")
        raise ResultContractError(
            f"{self.name}._compute must return a value for every declared measure; "
            + "; ".join(problems)
        )

    def _check_derivation_keys(self, computation: Computation) -> None:
        """Assert every `derivations` key names a field of the input model (§6.3).

        The base reads the dict by field name, so a key that matches no field is a
        disclosure that discards nothing — a typo must be a `ResultContractError`
        naming the bad key, the same "the boundary between caller-wrong and
        calculator-wrong is a line of code" logic `_check_measure_keys` applies to
        measure keys.
        """
        unknown = sorted(
            set(computation.derivations) - set(self.get_input_model().model_fields)
        )
        if unknown:
            raise ResultContractError(
                f"{self.name}._compute returned derivations for undeclared input "
                f"field(s): {', '.join(unknown)}"
            )

    def _check_ignored_fields(self, computation: Computation) -> None:
        """Assert every `ignored_fields` name is a field of the input model (§5).

        The base reads the list by field name, so a name that matches no field is a
        disclosure that discards nothing. It is the same "the boundary between
        caller-wrong and calculator-wrong is a line of code" logic
        `_check_derivation_keys` applies to a `derivations` key, and it is what stops
        a renamed input field from quietly deleting an `ignored` row while its
        warning keeps naming the old name.
        """
        unknown = sorted(
            {entry.field for entry in computation.ignored_fields}
            - set(self.get_input_model().model_fields)
        )
        if unknown:
            raise ResultContractError(
                f"{self.name}._compute returned ignored_fields for undeclared input "
                f"field(s): {', '.join(unknown)}"
            )

    def _check_imputed_fields(self, computation: Computation) -> None:
        """Assert every `imputed_fields` key names a field of the input model (spec §3).

        The base reads the dict by field name, so a key that matches no field is an
        imputation nobody can see. It is the same "the boundary between caller-wrong
        and calculator-wrong is a line of code" logic `_check_derivation_keys` applies
        to a `derivations` key, and it is what stops a renamed input field from
        quietly deleting an `imputed` row whose prose carries clinical guidance.
        """
        unknown = sorted(
            set(computation.imputed_fields) - set(self.get_input_model().model_fields)
        )
        if unknown:
            raise ResultContractError(
                f"{self.name}._compute returned imputed_fields for undeclared input "
                f"field(s): {', '.join(unknown)}"
            )

    def _check_defaulted_prose(self, computation: Computation) -> None:
        """Assert every `defaulted_prose` key names a field of the input model (spec §4.3).

        The prose replaces the generated default sentence on that field's
        `defaulted` row, so a key matching no field is prose that explains nothing —
        the same calculator defect `_check_derivation_keys` names for a
        `derivations` key.
        """
        unknown = sorted(
            set(computation.defaulted_prose) - set(self.get_input_model().model_fields)
        )
        if unknown:
            raise ResultContractError(
                f"{self.name}._compute returned defaulted_prose for undeclared input "
                f"field(s): {', '.join(unknown)}"
            )

    def _check_considered_absent(
        self, computation: Computation, validated: I, raw: Dict[str, Any]
    ) -> None:
        """Assert every `considered_absent` name is an absent field of the model (§6.2).

        Two defects, each named. A key matching no input field is a candidacy
        declaration that declares nothing, the same failure
        `_check_derivation_keys` rejects for a `derivations` key. A key the caller
        did supply is the worse one: a field cannot be both supplied and absent, and
        the ledger would carry the caller's number in one row and state that it never
        arrived in the next. "Supplied" is the ledger's own test — in
        `model_fields_set` with a non-null raw value — so an explicit null stays
        absent and eligible, as §4.2 requires.
        """
        unknown = sorted(
            set(computation.considered_absent) - set(self.get_input_model().model_fields)
        )
        if unknown:
            raise ResultContractError(
                f"{self.name}._compute returned considered_absent for undeclared input "
                f"field(s): {', '.join(unknown)}"
            )
        supplied = sorted(
            name
            for name in computation.considered_absent
            if name in validated.model_fields_set and raw.get(name) is not None
        )
        if supplied:
            raise ResultContractError(
                f"{self.name}._compute returned considered_absent for input field(s) "
                f"the caller supplied: {', '.join(supplied)} — a field cannot be both "
                "supplied and absent (design §6.2)"
            )

    def _check_warning_ownership(self, computation: Computation) -> None:
        """Reject a calculator that writes one of the base's own standing warnings.

        `no_published_risk_categories` is emitted from the declaration and
        `predictor_ignored` from `Computation.ignored_fields`, each once per distinct
        reason (design §6.6, §5); that is the point of putting them in the base — a
        disclosure a calculator cannot forget, and cannot duplicate. A calculator
        adding either code to `Computation.warnings` would put two warnings about the
        same fact in one response, and for `predictor_ignored` the extra one would
        have no ledger row behind it, which spec §8's invariant 8 forbids. The plan's
        Global Constraints say a calculator never writes either warning itself; this is
        the check that makes it an error at the mistake.
        """
        owned = (
            (
                _NO_BANDS_WARNING_CODE,
                "the base emits it from each NoBandsPublished declaration, once per "
                "distinct reason (design §6.6). Declare that band state instead.",
            ),
            (
                _IGNORED_WARNING_CODE,
                "the base emits it from each Computation.ignored_fields entry, once "
                "per distinct reason (design §5). Name the discarded field there "
                "instead.",
            ),
        )
        for code, remedy in owned:
            handwritten = [
                warning.message
                for warning in computation.warnings
                if warning.code == code
            ]
            if handwritten:
                raise ResultContractError(
                    f"{self.name} must not emit the '{code}' warning itself: {remedy} "
                    f"Hand-written message(s): {handwritten}"
                )

    def _resolve_band_declaration(
        self, spec: MeasureSpec, validated: I
    ) -> tuple[
        BandLadder | None,
        NoBandsPublished | NotApplicable | None,
        str | None,
        list[Action] | None,
    ]:
        """The ladder, null band state, bucket and action ladder for this call.

        Returns `(ladder, unbanded_state, bucket, declared_actions)`; exactly one of
        the first two is non-None, `bucket` is non-None only for a `ByInput`
        declaration whose resolved bucket the caller is owed as an `Assumption`
        (design §6.4), and `declared_actions` is the action ladder to select from —
        the measure's flat list, or the selected bucket's own ladder when the bands
        are context-keyed (design §7). The bucket is resolved even when the value
        turns out to be null, because the ladder selection is a decision the
        calculator made either way.
        """
        bands = spec.bands
        bucket: str | None = None
        if isinstance(bands, ByInput):
            field_value = self._field_value(spec, bands, validated)
            bucket = bands.bucket_for(field_value)
            selected: BandLadder | NoBandsPublished | NotApplicable = bands.ladder_for(
                field_value
            )
            declared_actions = bands.actions_for(field_value)
        else:
            selected = bands
            declared_actions = spec.actions
        if isinstance(selected, BandLadder):
            return selected, None, bucket, declared_actions
        return None, selected, bucket, declared_actions

    def _field_value(self, spec: MeasureSpec, by_input: ByInput, validated: I) -> Any:
        """Read the input field a `ByInput` declaration buckets on."""
        try:
            return getattr(validated, by_input.field)
        except AttributeError:
            raise ResultContractError(
                f"measure '{spec.key}' declares a ByInput ladder on field "
                f"'{by_input.field}', which {type(validated).__name__} does not have"
            ) from None

    def _build_measure(
        self,
        spec: MeasureSpec,
        value: float | None,
        ladder: BandLadder | None,
        unbanded_state: NoBandsPublished | NotApplicable | None,
        declared_actions: list[Action] | None,
    ) -> Measure:
        """One resolved `Measure`: band triple, crossed actions, interpretation.

        A null value is never banded — there is nothing to place on the ladder — so
        all three band fields go null and the interpretation states the reason
        (design §5.4). Declared actions stay an empty list rather than null when
        none are crossed, so `null` keeps meaning "this measure declares none".
        `declared_actions` is the ladder selection was made against: the measure's
        own list, or the selected `ByInput` bucket's list.
        """
        band: str | None = None
        band_scale: list[str] | None = None
        band_thresholds: list[float] | None = None
        if value is not None and ladder is not None:
            band, band_scale, band_thresholds = resolve_band(value, ladder)

        actions: list[Action] | None = None
        if declared_actions is not None:
            crossed = (
                select_actions(value, declared_actions) if value is not None else []
            )
            actions = [self._rendered_action(action) for action in crossed]

        resolved = dict(
            key=spec.key,
            label=spec.label,
            value=value,
            unit=spec.unit,
            direction=spec.direction,
            horizon=spec.horizon,
            outcome=spec.outcome,
            band=band,
            band_scale=band_scale,
            band_thresholds=band_thresholds,
            actions=actions,
        )
        # The generator reads only resolved fields. `model_construct` skips
        # validation so a null value — invalid until its reason sentence exists —
        # can still be handed to it; the `Measure` returned here is validated.
        shell = Measure.model_construct(**resolved, interpretation=None)
        return Measure(
            **resolved,
            interpretation=self._interpretation(spec, shell, unbanded_state),
        )

    def _interpretation(
        self,
        spec: MeasureSpec,
        shell: Measure,
        unbanded_state: NoBandsPublished | NotApplicable | None,
    ) -> str | None:
        """The one sentence for this measure, or `None` when design §8.1 omits it.

        `NOT_APPLICABLE` measures — ratios, survival complements, life expectancy —
        get no sentence when they declare no actions: it would restate the label and
        the value. They cannot be told apart from `NO_BANDS_PUBLISHED` ones once the
        band triple is null, which is why the decision is made here, from the
        declaration, and not inside the generator. A `NOT_APPLICABLE` measure that
        does declare actions gets the ladder template without the band clause
        (design §8.1): the sentence is still pure declared data, and leaving it out
        would hide an action the value has crossed.
        """
        if shell.value is None:
            if spec.null_reason is None:
                raise ResultContractError(
                    f"measure '{spec.key}' returned no value but declares no null_reason: "
                    "design §5.4 requires a null value to state why, and design §8.2 "
                    "renders that reason into the measure's interpretation"
                )
            return generate_interpretation(shell, spec.null_reason)
        if isinstance(unbanded_state, NotApplicable):
            if not spec.actions:
                return None
            return generate_interpretation(shell, None, not_applicable=True)
        return generate_interpretation(shell, None)

    def _ladder_assumption(
        self, spec: MeasureSpec, by_input: ByInput, bucket: str | None
    ) -> Assumption:
        """Record which ladder a context-keyed declaration selected (design §6.4).

        `ladder_selected`, not `defaulted_selector`: `score2.age` is required and was
        supplied, so nothing was defaulted — the calculator chose a rung set from it.
        One record per measure, because each measure's ladder is a separate decision
        the caller can check against that measure's `band_thresholds`.
        """
        assert bucket is not None, "a ByInput declaration always resolves to a bucket"
        return Assumption(
            kind="ladder_selected",
            field=by_input.field,
            value=bucket,
            reason=(
                f"band ladder for '{spec.key}' selected by bucket '{bucket}' of input "
                f"field '{by_input.field}'"
            ),
        )

    def _no_bands_warnings(self, unbanded: dict[str, list[str]]) -> list[Warning]:
        """The design §6.6 text, one warning per distinct reason, naming its keys.

        The two sentences of §6.6 are joined into one message string: the message is
        a single prose field an agent may quote verbatim.
        """
        return [
            Warning(
                code=_NO_BANDS_WARNING_CODE,
                message=(
                    f"No published risk categories exist for {', '.join(keys)} — {reason}. "
                    "Do not assign a risk category; report the numeric value with its horizon."
                ),
            )
            for reason, keys in unbanded.items()
        ]

    @staticmethod
    def _ignored_reasons(
        computation: Computation, raw: Dict[str, Any]
    ) -> dict[str, str]:
        """field -> reason, for the entries naming a field this call actually received.

        An entry naming a field with no raw value discloses a discard that discarded
        nothing: there is no number to ledger — an `ignored` row requires a non-null
        `value` (design §5) — and spec §8's invariant 8 requires every
        `predictor_ignored` warning to name only `ignored` rows. So one filter feeds
        both, and a calculator may name a whole family of conditional predictors at
        once: `score2_hf` lists both type 2 diabetes details whenever either one is
        supplied, and the base drops the name with nothing behind it.

        Insertion order is the entries' first-appearance order, which is what
        `_ignored_warnings` groups by and what makes the emitted prose stable.
        """
        return {
            entry.field: entry.reason
            for entry in computation.ignored_fields
            if raw.get(entry.field) is not None
        }

    def _ignored_warnings(self, computation: Computation, raw: Dict[str, Any]) -> list[Warning]:
        """The design §5 disclosure, one warning per distinct reason, naming its fields.

        Grouping by `reason` in first-appearance order is the §6.6 rule the base
        already applies to `no_published_risk_categories`: `score2_hf`'s two type 2
        diabetes details share one reason and must produce one warning naming both,
        which is what that calculator's golden test pins. The fields come from
        `_ignored_reasons`, the same mapping `_build_variables` ledges, so a warning
        cannot name a field the ledger does not carry.
        """
        grouped: dict[str, list[str]] = {}
        for field, reason in self._ignored_reasons(computation, raw).items():
            grouped.setdefault(reason, []).append(field)

        return [
            Warning(
                code=_IGNORED_WARNING_CODE,
                message=(
                    f"The supplied values for {', '.join(fields)} were ignored — "
                    f"{reason}"
                ),
            )
            for reason, fields in grouped.items()
        ]

    def _resolve_headline(self, validated: I) -> str:
        """The key of the measure this call points at; `RiskResult` validates it."""
        headline = self.headline
        return headline(validated) if callable(headline) else headline

    def get_input_schema(self) -> Dict[str, Any]:
        """Return the JSON schema for this calculator's input.

        Useful for MCP tool registration.
        """
        input_model = self.get_input_model()
        return input_model.model_json_schema()

    @abstractmethod
    def get_input_model(self) -> type[I]:
        """Return the Pydantic model used for validation."""
        ...
