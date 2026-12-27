"""The output contract shared by every calculator (design §4).

A calculator returns one `RiskResult`: a flat `scores[]` array of self-describing
`Measure`s plus the guideline source, the headline pointer, a typed audit payload,
the resolved-variable ledger and the disclosure lists. Nothing in this module
computes anything; it only states what a result is allowed to look like.
"""

import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, SerializeAsAny, model_validator

Unit = Literal["percent", "points", "years", "ratio"]
Direction = Literal["higher_is_worse", "higher_is_better"]

# The envelope contract's own version. It moves when a field is added or when the
# meaning of one changes, so a consumer that pinned a field can tell when to re-read
# rather than discovering it from a wrong number. A payload without this field (any
# release before 0.3.0) predates the stamping and should be read as version 0.
CONTRACT_VERSION = "1.0.0"


class ResultContractError(ValueError):
    """A calculator produced a result that breaks the envelope contract.

    This is a defect in the calculator module, never a problem with the caller's
    input, and the type exists so the distinction is structural: `BaseCalculator`
    raises it for every failure in the assembly phase, so the registry can label
    input-validation failures as input-validation failures without guessing (design
    §11). It subclasses `ValueError` because that is what the contract-violation
    checks already raised; callers catching `ValueError` keep working.
    """


# Assumption kinds are closed: a calculator may not invent one (design §9.1).
# `defaulted_selector` means a selector was not supplied and its default moved
# something; `ladder_selected` means a context-keyed ladder chose a bucket from a
# field the caller did supply (design §6.4). They are not interchangeable: the
# `score2.age` bucket that picks the band ladder is never a default.
# Three kinds are retired because the resolved-variable ledger states the same fact
# once, in the row for the input it is about:
# - `unit_interpreted`: the ledger states the scale a converted input was supplied
#   in, the scale the equations consumed and the factor (design §6.3).
# - `imputed_input`: a value the model chose for an absent input is that field's
#   `state="imputed"` row, with the prose naming the cohort it came from (spec §3,
#   §4.2). `defaulted_selector` keeps its honest meaning of "a selector was not
#   supplied": a default that moves the headline is a result-level decision, not an
#   input's provenance, and `smart2_hf.years` stays an Assumption.
# - `model_capped_value`: a cap on an input is a scale fact about that input, so
#   the row's `used_value` is the capped number and the derivation prose says why
#   (spec §2 decision C). `result_clamped` and `applied_factor` stay: they are
#   facts about a measure, not about an input.
AssumptionKind = Literal[
    "defaulted_selector",
    "result_clamped",
    "applied_factor",
    "ladder_selected",
]

# Horizon spellings allowed by the contract (design §5.3). This pattern is the
# syntactic floor only; the canonicalization rule that rejects `12m` lives in
# `_non_canonical_horizon`, because a regex cannot express "not expressible in a
# larger unit".
HORIZON_PATTERN = r"^(in_hospital|lifetime|not_time_indexed|\d+(\.\d+)?(y|m|d))$"

_MONTHS_PER_YEAR = 12
_HORIZON_AMOUNT = re.compile(r"(\d+(?:\.\d+)?)(y|m|d)$")


def _non_canonical_horizon(horizon: str) -> str | None:
    """Return an error message if `horizon` has a spelling in a larger unit, else None.

    The field's `pattern=` is only the syntactic floor: it accepts `12m`, which
    design §5.3 forbids because one duration must never have two spellings. Only
    the month rule is enforced — days have no competing spelling in this corpus,
    and `30d` is the guidelines' own phrase, so it is not coerced to `1m`.
    """
    match = _HORIZON_AMOUNT.search(horizon)
    if match is None:
        return None
    amount, unit = float(match.group(1)), match.group(2)
    if unit == "m" and amount >= _MONTHS_PER_YEAR:
        return (
            f"horizon '{horizon}' is not canonical: months are only used below one year. "
            f"Use '{amount / _MONTHS_PER_YEAR:g}y' instead."
        )
    return None


# ESC prints a grade as a pair: a class of recommendation and a level of evidence,
# both defined in the guideline's own front tables. They are closed vocabularies
# (ADR-0005) for the same reason the units are: an invented class is not a typo, it
# is a fabricated grade of a clinical recommendation.
ClassOfRecommendation = Literal["I", "IIa", "IIb", "III"]
LevelOfEvidence = Literal["A", "B", "C"]


class Action(BaseModel):
    """A clinical action attached to a threshold, never to a band (design §7).

    `source` is a guideline node id, or a PMID when there is no ESC anchor; an
    action string without a source is not allowed by convention, and the contract
    suite checks it. The result assembly renders the id into the name the guideline
    prints for that node, so a caller reads "Recommendation Table 6 of the 2024 ESC
    Guidelines for the management of atrial fibrillation".

    `clazz` and `level` carry the grade the same node prints beside the sentence.
    They are optional because not every actionable statement is graded: the Khorana
    thromboprophylaxis support sits in body prose with no class or level printed,
    and inventing one would upgrade the guideline's own evidence claim. A
    recommendation table prints both, so a `level` with no `clazz` is a grade copied
    wrong; an algorithm **figure** prints a class alone — Figure 9 of the 2022
    ESC/ERS pulmonary hypertension guidelines says "(Class IIa)" and no level — so a
    bare `clazz` is exactly what the source states and is allowed. Copy the printed
    cells; never complete a grade the guideline left open.
    """

    at_least: float
    action: str
    source: str
    clazz: ClassOfRecommendation | None = None
    level: LevelOfEvidence | None = None

    @model_validator(mode="after")
    def _grade_is_copied_from_the_printed_cells(self) -> "Action":
        if self.clazz is None and self.level is not None:
            raise ValueError(
                f"an action has a level of evidence with no class of recommendation: "
                f"clazz={self.clazz!r} level={self.level!r}. Copy the grade from the "
                "printed cells of the cited node; a recommendation table prints both."
            )
        return self


class Assumption(BaseModel):
    """Something the calculator decided on the caller's behalf (design §9.1)."""

    kind: AssumptionKind
    field: str
    value: Any
    reason: str


# The ledger states what went into a score, not only what came out (design §4.2).
# The vocabulary is closed for the same reason `AssumptionKind` is: a state word
# that meant something different per calculator would break the uniformity the
# ledger exists for.
VariableState = Literal["supplied", "defaulted", "imputed", "not_supplied", "ignored"]


class Variable(BaseModel):
    """One input's record in the resolved-variable ledger (design §4.2).

    `value` is the raw caller input, before meaning-preserving normalisation;
    `used_value` is the same quantity expressed in the scale the model's equations
    consume it in, so an unconverted field repeats `value`. `unit` and `used_unit`
    are members of `core/input_units.INPUT_UNITS`, or null for a field that is not
    a quantity — never the output `Unit` Literal above, because the two
    vocabularies describe different things. Membership is the contract suite's
    check, following the `Warning.code` precedent.
    """

    field: str
    label: str
    state: VariableState
    value: Any
    unit: str | None
    used_value: Any
    used_unit: str | None
    derivation: str | None

    @model_validator(mode="after")
    def _check_state_and_values(self) -> "Variable":
        if self.state == "ignored":
            if self.value is None:
                raise ValueError(
                    "an ignored entry requires a non-null value: "
                    "the discarded number is the point (design §5)"
                )
            if self.used_value is not None:
                raise ValueError(
                    f"an ignored entry requires a null used_value, got {self.used_value!r}: "
                    "a field the model discarded contributed nothing (design §5)"
                )
        if self.state == "not_supplied" and self.value is not None:
            raise ValueError(
                f"a not_supplied entry requires a null value, got {self.value!r}: "
                "the caller did not supply this field (design §6.2)"
            )
        return self


class Warning(BaseModel):
    """Guidance about how the result may be used (design §9.2).

    The code vocabulary is registered in `core/warning_codes.py`, but the model
    does not police it: the contract suite asserts that emitted codes are
    registered, so the vocabulary can grow without changing this module.
    """

    code: str
    message: str


class Provenance(BaseModel):
    """Which contract, which release, which guideline text produced this payload.

    Without it a stored result cannot be re-interpreted: the meaning of a band or a
    grade moves when a guideline edition is re-read or a module is corrected, and
    `guideline.edition` names the edition a *citation* belongs to, not the snapshot
    that citation resolved against. `corpus_stamp` is the digest of that snapshot, taken
    from `citation_index.SNAPSHOT` — that table is the record, and the release that first
    moved the stamp is named in its release notes.
    """

    model_config = ConfigDict(frozen=True)

    contract_version: str
    package_version: str
    corpus_stamp: str


class Guideline(BaseModel):
    """Where the calculator's definitions, bands and recommendations come from.

    Every field is optional because not every score has an ESC anchor; a null
    `episode` is paired with `primary_publication` and a `no_esc_anchor` warning.

    `title` and `edition` are derived, never declared: the base fills both from
    `episode` through `core/citations.py`, which is why an agent reading a result
    sees "2017 ESC focused update on dual antiplatelet therapy in coronary artery
    disease" rather than only the scraper's episode code. It is also the answer to
    the currency question the 2026-10 audit recorded as §D5 — three calculators
    rest on a 2017 focused update and one on a superseded 2020 instrument, and
    nothing in the payload used to say so.

    `definition`, `bands` and `recommendation` are rendered the same way: a
    calculator declares the node id the audit chain resolves, and the caller is
    given the name the guideline prints for it (design §16).
    """

    episode: str | None = None
    definition: str | None = None
    bands: str | None = None
    recommendation: str | None = None
    primary_publication: str | None = None
    title: str | None = None
    edition: str | None = None


class Measure(BaseModel):
    """One numeric output, carrying its own meaning (design §4, §5, §6).

    `band`, `band_scale`, `band_thresholds` are the resolved band triple: all
    three non-null when the guideline publishes categories, all three null when
    it does not (`NO_BANDS_PUBLISHED`) or when banding does not apply
    (`NOT_APPLICABLE`). `band_scale` is ordered by ascending value, so
    `band_thresholds[i]` is the inclusive floor of `band_scale[i + 1]` and
    `direction` says whether ascending value is worse or better (design §6.5).
    """

    key: str
    label: str
    value: float | None
    unit: Unit
    direction: Direction
    horizon: str = Field(pattern=HORIZON_PATTERN)
    outcome: str | None = None
    band: str | None = None
    band_scale: list[str] | None = None
    band_thresholds: list[float] | None = None
    actions: list[Action] | None = None
    interpretation: str | None = None

    @model_validator(mode="after")
    def _check_band_triple_and_null_value(self) -> "Measure":
        non_canonical = _non_canonical_horizon(self.horizon)
        if non_canonical is not None:
            raise ValueError(non_canonical)
        if self.band_scale is None:
            if self.band is not None:
                raise ValueError("band requires band_scale: a band needs the ladder that produced it")
            if self.band_thresholds is not None:
                raise ValueError("band_thresholds requires band_scale")
        else:
            if self.band is None:
                raise ValueError("band_scale requires band: a published ladder always resolves to a band")
            if self.band not in self.band_scale:
                raise ValueError(f"band '{self.band}' is not in band_scale {self.band_scale}")
            if self.band_thresholds is None:
                raise ValueError("band_scale requires band_thresholds (empty for a single-rung ladder)")
            if len(self.band_thresholds) != len(self.band_scale) - 1:
                raise ValueError(
                    "band_thresholds must hold exactly one cut per rung above the lowest: "
                    f"len(band_thresholds)={len(self.band_thresholds)}, "
                    f"len(band_scale)={len(self.band_scale)}"
                )
        if self.value is None and self.interpretation is None:
            raise ValueError("a null value requires an interpretation stating why (design §5.4)")
        return self


class RiskResult(BaseModel):
    """The whole envelope one calculator returns (design §4).

    `headline` names exactly one key in `scores[]`; array position carries no
    meaning. `variables` is the resolved-variable ledger: one entry per input field
    this call read, required rather than opt-in, because the party deciding whether
    to ask for it may be the one that extracted the values wrongly (design §4.1).
    `audit` is a calculator-specific typed payload, serialized with its
    own fields (`SerializeAsAny`) rather than as an empty base model.
    """

    model_config = ConfigDict(frozen=True)

    calculator_id: str
    provenance: Provenance
    guideline: Guideline
    headline: str
    scores: list[Measure] = Field(min_length=1)
    variables: list[Variable] = Field(min_length=1)
    audit: Annotated[BaseModel | None, SerializeAsAny()] = None
    assumptions: list[Assumption] = Field(default_factory=list)
    warnings: list[Warning] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_measure_keys_and_headline(self) -> "RiskResult":
        keys = [measure.key for measure in self.scores]
        duplicates = sorted({key for key in keys if keys.count(key) > 1})
        if duplicates:
            raise ValueError(f"scores[] has duplicate measure key(s): {', '.join(duplicates)}")
        if self.headline not in keys:
            raise ValueError(
                f"headline '{self.headline}' does not name a key in scores[]: {', '.join(keys)}"
            )
        return self
