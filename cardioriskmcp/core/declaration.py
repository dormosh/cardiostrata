"""The input contract a calculator declares (design §6, §10.2).

A calculator no longer builds a result or writes a band function; it declares
`MeasureSpec`s, and `BaseCalculator` assembles the envelope from them. This module
states what may be declared and rejects the declarations that would make assembly
ambiguous — a ladder that is not ordered or has no open bottom rung, a
context-keyed ladder with a missing bucket, a precision outside the range the
contract can express.

Nothing here resolves a value to a band; that is `core/resolution.py`. The types
here are inert data, so they are frozen: a module-level ladder such as `CVD_10Y`
is shared by every call to its calculator, and `frozen=True` is what stops a
calculator rebinding one of its fields. `bands` stays a `list` because the plan
fixes that signature, so a shared ladder must also not be mutated in place.
"""

import math
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cardioriskmcp.core.envelope import Action, Direction, Unit

# Band slugs are snake_case (plan: Global Constraints).
BAND_SLUG_PATTERN = r"^[a-z][a-z0-9_]*$"

# Measure keys are snake_case too, but a key may end in a dotted horizon suffix —
# `estimated_vte_risk_2.5m` (Appendix A, Task 18) — so a dot may separate segments.
MEASURE_KEY_PATTERN = r"^[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*$"

# Every measure declares the decimal grid its value is reported on, and design
# §6.3 asks that band thresholds be stated on that same grid. What is checked
# here is the range of the declaration only: a `precision`/threshold cross-check
# cannot be added until the plan resolves Appendix A's `pah_risk_4strata` row
# (precision 0 against a ladder cut at 1.5/2.5/3.5), which §6.3 would reject.
# Four decimals covers the corpus's finest measure (a hazard ratio at 4 dp).
PRECISION_MIN = 0
PRECISION_MAX = 4


class Band(BaseModel):
    """One rung of a published ladder (design §6.1).

    `at_least` is an inclusive lower bound stated on the measure's precision grid,
    which is how a guideline's strict inequality survives: `>8%` becomes
    `at_least=8.01` on a 2 dp grid (design §6.3). `None` is allowed only for the
    lowest rung, where it means "no lower bound".
    """

    model_config = ConfigDict(frozen=True)

    slug: str = Field(pattern=BAND_SLUG_PATTERN)
    at_least: float | None


class BandLadder(BaseModel):
    """A published ladder, ordered by ascending value (design §6.1, §6.5).

    Ascending *value*, not ascending severity: `duke_treadmill`'s ladder runs
    `high`, `moderate`, `low` because its thresholds are -10.0 and 5.0. The
    measure's `direction` says whether ascending value is worse or better.

    Exactly one rung is open (`at_least=None`) and it is the first: design §6.2's
    resolver has no default below the lowest cut, so a closed-bottom ladder would
    leave every value under that cut unresolvable.
    """

    model_config = ConfigDict(frozen=True)

    bands: list[Band] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_one_open_rung_and_ascending_order(self) -> "BandLadder":
        open_rungs = [band.slug for band in self.bands if band.at_least is None]
        # `None` sorts as -inf, so a single open rung must be the first element;
        # a one-rung ladder degenerates to zero thresholds (Review Focus 3) and
        # has no pair to compare.
        floors = [
            -math.inf if band.at_least is None else band.at_least for band in self.bands
        ]
        if len(open_rungs) > 1:
            raise ValueError(
                "only the lowest band may have at_least=None; "
                f"{len(open_rungs)} bands have no lower bound: {', '.join(open_rungs)}"
            )
        if not open_rungs:
            raise ValueError(
                "a ladder needs one open-bottom rung: the lowest band must state "
                f"at_least=None, or a value below {min(floors)} resolves to no band"
            )
        for index in range(1, len(floors)):
            if floors[index] <= floors[index - 1]:
                earlier, later = self.bands[index - 1], self.bands[index]
                raise ValueError(
                    "bands must be listed in ascending at_least order with no repeated "
                    f"threshold: '{later.slug}' (at_least={later.at_least}) follows "
                    f"'{earlier.slug}' (at_least={earlier.at_least})"
                )
        return self


class _NullBandState:
    """Shared behaviour for the two band states that publish no ladder.

    Both emit a null `band`/`band_scale`/`band_thresholds` triple; only the
    disclosure differs (`NoBandsPublished` carries the design §6.6 standing warning,
    `NotApplicable` is silent). They stay plain classes rather than pydantic models
    so `MeasureSpec.bands` accepts them by `isinstance` alone: as models, a bare `{}`
    would coerce into a band state nobody declared.
    """

    def band_triple(self) -> tuple[None, None, None]:
        """The three band fields as the envelope receives them: all null."""
        return (None, None, None)


class NoBandsPublished(_NullBandState):
    """The guideline defines no risk categories for this measure (design §6.1).

    Distinct from `NotApplicable`: the number is a risk, it simply has no
    published strata. The distinction is why one warns and the other does not,
    so it is carried by two types rather than by a string flag.

    The reason is part of the declaration, not of the call: it is the
    source-specific half of the design §6.6 warning text, and `BaseCalculator`
    emits that warning from it, so a calculator cannot publish an unbanded measure
    and forget to say so. One instance per measure key, because `grace2` and
    `prevent_cvd_base10y` carry banded and unbanded measures in one response.
    """

    def __init__(self, reason: str | None = None) -> None:
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError(
                "NoBandsPublished requires a reason: it is the source-specific half "
                "of the design §6.6 standing warning the base emits for this measure"
            )
        self.reason = reason


class NotApplicable(_NullBandState):
    """Banding does not apply to this measure (design §6.1).

    Hazard ratios, survival complements, life expectancy and absolute risk
    reduction are not risk strata; they are reported silently without a band. That
    silence is why this state carries no reason and stays one shared instance.
    """


# `isinstance` is the discriminator the resolver uses (Task 2 Step 3), not object
# identity. `NOT_APPLICABLE` can be a shared instance because it holds no data; a
# `NoBandsPublished` cannot, because its reason is measure-specific.
NOT_APPLICABLE = NotApplicable()


class BucketLadder(BaseModel):
    """What one `ByInput` bucket publishes: its band ladder and its action ladder.

    The two travel together because the guideline thresholds that trigger an action
    are usually the boundaries of that bucket's bands: `tbl_ehab484-T23` treats
    SCORE2 >=7.5% as very high risk under 50 and >=10% at 50-69, so an action ladder
    keyed to anything other than the bucket's own ladder attaches one bucket's
    threshold to another bucket's patients. That is the failure ADR-0004 known gap 2
    recorded when `score2`, `cha2ds2_vasc` and `geneva` had to ship `actions: null`
    despite graded guidance in the text; one keyed record is the shape its follow-up
    plan fixed, chosen over a parallel `actions_by_input` field so the two ladders
    cannot drift apart.

    `actions` is `None` when the bucket declares none, which is different from an
    empty list: the envelope keeps that distinction (design §5.4).
    """

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    band: BandLadder | NoBandsPublished
    actions: list[Action] | None = None


class ByInput(BaseModel):
    """A ladder chosen from a validated input field (design §6.4).

    `bucket` maps the field's value to a declared bucket key; the resolved bucket
    goes into `assumptions` so the caller can see which ladder was used. The
    mapping is checked at declaration time, but a bucket the calculator never
    declared is caught at resolution by `ladder_for` rather than falling back to
    a default ladder.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True, frozen=True)

    field: str = Field(min_length=1)
    bucket: Callable[[Any], str]
    ladders: dict[str, BucketLadder] = Field(min_length=1)

    def bucket_for(self, value: Any) -> str:
        """The bucket key `value` selects."""
        bucket = self.bucket(value)
        if not isinstance(bucket, str):
            raise ValueError(
                f"bucket function for field '{self.field}' returned {bucket!r}; "
                "a bucket key must be a string"
            )
        return bucket

    def record_for(self, value: Any) -> BucketLadder:
        """The band-and-action record `value` selects.

        A `ValueError` names the declared buckets rather than falling back to a
        default ladder: an undeclared bucket is a declaration defect, and guessing a
        ladder for it is how a flat action ladder came to be misapplied across
        buckets in the first place.
        """
        bucket = self.bucket_for(value)
        try:
            return self.ladders[bucket]
        except KeyError:
            raise ValueError(
                f"field '{self.field}' bucketed as '{bucket}', which has no declared "
                f"ladder; declared buckets: {', '.join(sorted(self.ladders))}"
            ) from None

    def ladder_for(self, value: Any) -> BandLadder | NoBandsPublished:
        """The band ladder `value` selects."""
        return self.record_for(value).band

    def actions_for(self, value: Any) -> list[Action] | None:
        """The action ladder `value` selects, or `None` when the bucket has none."""
        return self.record_for(value).actions


BandState = BandLadder | ByInput | NoBandsPublished | NotApplicable


class MeasureSpec(BaseModel):
    """Everything one numeric output needs, declared before it is computed.

    `key`, `label`, `unit`, `direction`, `horizon` and `outcome` are copied onto
    the emitted `Measure`; `precision` fixes the rounding grid; `bands` declares
    exactly one of the four band states; `actions` are the thresholds this measure
    can cross (design §7). `null_reason` is the sentence the base renders when this
    measure can legitimately return no value: design §5.4 requires a stated reason,
    and both real cases (`score2_hf`'s age-limited 30-year calibration, `life_hf`'s
    lifetable end) are properties of the published domain rather than of the call,
    so they are declared here instead of threaded through `_compute`. A measure that
    cannot return null leaves it `None`, and the base raises if a null value arrives
    without one.

    `horizon` is not re-validated here — the syntax pattern and the `<n>m`
    canonicalization rule both live on `Measure` (design §5.3), and restating only
    the pattern here would split the two checks the spec insists stay together.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True, frozen=True)

    key: str = Field(pattern=MEASURE_KEY_PATTERN)
    label: str = Field(min_length=1)
    unit: Unit
    direction: Direction
    horizon: str
    outcome: str | None = None
    precision: int = Field(ge=PRECISION_MIN, le=PRECISION_MAX)
    bands: BandState
    actions: list[Action] | None = None
    null_reason: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def _bucketed_measures_declare_actions_per_bucket(self) -> "MeasureSpec":
        """One action ladder per band ladder, never one list across buckets.

        `score2`, `cha2ds2_vasc` and `geneva` band on `ByInput`, and the guideline
        thresholds that trigger their actions differ by bucket. A flat list here
        would be a second, weaker statement of that fact — and the weaker statement
        is the one the resolver would read.
        """
        if isinstance(self.bands, ByInput) and self.actions is not None:
            raise ValueError(
                f"measure '{self.key}' bands on ByInput but declares a flat action "
                "ladder: one list would attach one bucket's threshold to another "
                "bucket's patients. Declare `actions` on each bucket's BucketLadder."
            )
        return self
