"""The output contract shared by every calculator (design §4).

A calculator returns one `RiskResult`: a flat `scores[]` array of self-describing
`Measure`s plus the guideline source, the headline pointer, a typed audit payload
and the disclosure lists. Nothing in this module computes anything; it only states
what a result is allowed to look like.
"""

import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, SerializeAsAny, model_validator

Unit = Literal["percent", "points", "years", "ratio"]
Direction = Literal["higher_is_worse", "higher_is_better"]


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
AssumptionKind = Literal[
    "defaulted_selector",
    "imputed_input",
    "model_capped_value",
    "result_clamped",
    "applied_factor",
    "unit_interpreted",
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


class Action(BaseModel):
    """A clinical action attached to a threshold, never to a band (design §7).

    `source` is a guideline node id, or a PMID when there is no ESC anchor; an
    action string without a source is not allowed by convention, and the contract
    suite checks it.
    """

    at_least: float
    action: str
    source: str


class Assumption(BaseModel):
    """Something the calculator decided on the caller's behalf (design §9.1)."""

    kind: AssumptionKind
    field: str
    value: Any
    reason: str


class Warning(BaseModel):
    """Guidance about how the result may be used (design §9.2).

    The code vocabulary is registered in `core/warning_codes.py`, but the model
    does not police it: the contract suite asserts that emitted codes are
    registered, so the vocabulary can grow without changing this module.
    """

    code: str
    message: str


class Guideline(BaseModel):
    """Where the calculator's definitions, bands and recommendations come from.

    Every field is optional because not every score has an ESC anchor; a null
    `episode` is paired with `primary_publication` and a `no_esc_anchor` warning.
    """

    episode: str | None = None
    definition: str | None = None
    bands: str | None = None
    recommendation: str | None = None
    primary_publication: str | None = None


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
    meaning. `audit` is a calculator-specific typed payload, serialized with its
    own fields (`SerializeAsAny`) rather than as an empty base model.
    """

    model_config = ConfigDict(frozen=True)

    calculator_id: str
    guideline: Guideline
    headline: str
    scores: list[Measure] = Field(min_length=1)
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
