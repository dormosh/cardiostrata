"""Revised Geneva clinical prediction rule for pulmonary embolism.

Estimates the **pre-test probability** of pulmonary embolism in a patient with
suspected PE. It is a *diagnostic* rule, not a prognostic one: `pesi` and
`spesi` (already implemented) stratify severity once PE is confirmed; Geneva
decides how likely PE is before imaging, and the 2019 ESC guideline keys the
D-dimer and CTPA thresholds to that classification.

Source of the item list, both point scales and all classification bands:
    2019 ESC Guidelines for the diagnosis and management of acute pulmonary
    embolism, Sec 4.2 "Assessment of clinical (pre-test) probability",
    Table 5 - "The revised Geneva clinical prediction rule for pulmonary
    embolism" (corpus node `tbl_ehz405-T5`).

Guideline standing (2019 PE, Sec 4.11 Table 17 `tbl_ehz405-T17`, Class I,
Level A):
    "It is recommended that the diagnostic strategy be based on clinical
    probability, assessed either by clinical judgement or by a validated
    prediction rule."

Primary literature: Muñoz A et al. Arch Intern Med 2006 (revised rule);
Roy PM et al. Lancet 2005 (original Geneva score); Gibson GC et al. Thromb
Haemost 2009 and Ye K et al. J Thromb Haemost 2016 (simplified version and its
external validation).

Both published versions live in one calculator. Unlike the other variant pairs
in this repository (`score2`/`score2_op`, `reveal2`/`reveal2_lite`), the
original and simplified rules take **exactly the same nine items** - Table 5
prints them as two columns of one table - so a single input model is the
honest shape, and `pe_points_other_scale` always reports the other scale's
total alongside the selected one.

Three implementation decisions worth knowing:

1. Age is **>65**, not >=65. Table 5 says "Age >65 years", so a 65-year-old
   scores nothing for that item. Several teaching sources print ">=65"; a
   warning fires at exactly 65.
2. The deep-venous item is a **conjunction**. Table 5 reads "Pain on
   lower-limb deep venous palpation and unilateral oedema", and the primary
   sources agree, so the point is awarded only when both findings are present.
   Some secondary sources render it as "or"; if exactly one finding is present
   the item is not awarded and a warning names the alternative convention.
3. The three-level and two-level classifications can **disagree**. An original
   score of 4 or 5 (or a simplified score of 2) is "intermediate" probability
   but "PE-unlikely". Those patients are managed by different rows of the
   guideline's diagnostic table, so the disagreement is flagged rather than
   resolved. Both classifications are reported as their own measures
   (`pe_points` and `pe_points_two_level`) because the envelope carries one
   band per measure; the `scales_disagree` warning is what states that the two
   bands point at different rows of the diagnostic algorithm.
"""

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
)
from cardioriskmcp.core.declaration import (
    BucketLadder,
    NOT_APPLICABLE,
    Band,
    BandLadder,
    ByInput,
    MeasureSpec,
)
from cardioriskmcp.core.envelope import Action, Assumption, Guideline, Warning
from cardioriskmcp.core.resolution import resolve_band


# ── Version enum ─────────────────────────────────────────────────────────────

class GenevaVersion(StrEnum):
    """Which point scale of Table 5 to apply.

    The two scales grade the same nine items; only the weights and the
    classification bands differ.
    """

    ORIGINAL = "original"
    SIMPLIFIED = "simplified"


def _normalize_version(v: Any) -> GenevaVersion:
    """Normalize version: case-insensitive, strip whitespace, map to enum."""
    if isinstance(v, GenevaVersion):
        return v
    if isinstance(v, str):
        lower = v.strip().lower()
        try:
            return GenevaVersion(lower)
        except ValueError:
            pass
    valid = ", ".join(member.value for member in GenevaVersion)
    raise ValueError(f"Invalid Geneva version '{v}'. Must be one of: {valid}")


def _other_version(version: GenevaVersion) -> GenevaVersion:
    """The Table 5 column this call did not select."""
    return (
        GenevaVersion.SIMPLIFIED
        if version is GenevaVersion.ORIGINAL
        else GenevaVersion.ORIGINAL
    )


# ── Point tables (Table 5, verbatim) ─────────────────────────────────────────

# Canonical item keys, in Table 5 order. Used as keys of
# GenevaAudit.item_points. "heart_rate" and "deep_venous_signs" are composite
# items graded below rather than plain booleans.
ITEM_KEYS: tuple[str, ...] = (
    "previous_pe_or_dvt",
    "heart_rate",
    "surgery_or_fracture_within_past_month",
    "haemoptysis",
    "active_cancer",
    "unilateral_lower_limb_pain",
    "deep_venous_signs",
    "age_over_65",
)

# Boolean items: {item key: (original points, simplified points)}.
BOOLEAN_ITEM_POINTS: dict[str, tuple[int, int]] = {
    "previous_pe_or_dvt": (3, 1),
    "surgery_or_fracture_within_past_month": (2, 1),
    "haemoptysis": (2, 1),
    "active_cancer": (2, 1),
    "unilateral_lower_limb_pain": (3, 1),
    "deep_venous_signs": (4, 1),
    "age_over_65": (1, 1),
}

# Heart rate is one item with three states; the two abnormal bands are
# mutually exclusive.
HEART_RATE_POINTS: dict[str, tuple[int, int]] = {
    "below_75": (0, 0),
    "75_to_94": (3, 1),
    "95_or_more": (5, 2),
}

# Classification bands, Table 5 lower half, declared as ladders (design §6.1).
# Every floor is an inclusive lower bound on this measure's integer grid
# (precision 0), which reproduces the published boundaries without moving one:
# Table 5's "0-3" and "4-10" become `intermediate.at_least = 4` and
# `high.at_least = 11`; "0-1" and "2-4" become 2 and 5; the two-level "0-5" and
# "0-2" become `pe_likely.at_least = 6` and `3` (design §6.3).
THREE_LEVEL_BANDS: dict[GenevaVersion, BandLadder] = {
    GenevaVersion.ORIGINAL: BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=4),
            Band(slug="high", at_least=11),
        ]
    ),
    GenevaVersion.SIMPLIFIED: BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=2),
            Band(slug="high", at_least=5),
        ]
    ),
}

TWO_LEVEL_BANDS: dict[GenevaVersion, BandLadder] = {
    GenevaVersion.ORIGINAL: BandLadder(
        bands=[
            Band(slug="pe_unlikely", at_least=None),
            Band(slug="pe_likely", at_least=6),
        ]
    ),
    GenevaVersion.SIMPLIFIED: BandLadder(
        bands=[
            Band(slug="pe_unlikely", at_least=None),
            Band(slug="pe_likely", at_least=3),
        ]
    ),
}

# The one action Table 17 conditions on this rule's output: "Initiation of
# anticoagulation is recommended without delay in patients with high or
# intermediate clinical probability of PE while diagnostic workup is in progress"
# (Class I, Level C). High or intermediate is the floor of the `intermediate` rung,
# which Table 5 prints in points for each scale, so the action ladder is keyed to
# the same `version` bucket as the band ladder: 4 original, 2 simplified.
# Table 17's other two rows cannot be declared here: D-dimer measurement is
# recommended at LOW or intermediate probability (Class I, Level A) and is "not
# recommended" at high probability (Class III, Level A) — a ceiling and a
# prohibition, and the action ladder is escalation-only (ADR-0004 known gap 3).
# Both are stated in `description` instead.
ANTICOAGULATION_ACTIONS: dict[GenevaVersion, list[Action]] = {
    GenevaVersion.ORIGINAL: [
        Action(
            at_least=4,
            action=(
                "initiate anticoagulation without delay while the diagnostic "
                "workup is in progress"
            ),
            source="tbl_ehz405-T17",
            clazz="I",
            level="C",
        )
    ],
    GenevaVersion.SIMPLIFIED: [
        Action(
            at_least=2,
            action=(
                "initiate anticoagulation without delay while the diagnostic "
                "workup is in progress"
            ),
            source="tbl_ehz405-T17",
            clazz="I",
            level="C",
        )
    ],
}

# The two-level classification on the same table. The anticoagulation row is NOT
# available here: it is worded "in patients with high or intermediate clinical
# probability", which are the three-level terms, and no PE-likely row grants it.
# What Table 17 does print for a PE-likely patient is the CTPA row below, so that
# is the action this ladder carries - a narrower claim than the three-level
# ladder's, because the guideline's own wording is narrower.
CTPA_ACTIONS_TWO_LEVEL: dict[GenevaVersion, list[Action]] = {
    GenevaVersion.ORIGINAL: [
        Action(
            at_least=6,
            action=(
                "it should be considered to reject the diagnosis of PE (without "
                "further testing) if CTPA is normal in a patient who is PE-likely"
            ),
            source="tbl_ehz405-T17",
            clazz="IIa",
            level="B",
        )
    ],
    GenevaVersion.SIMPLIFIED: [
        Action(
            at_least=3,
            action=(
                "it should be considered to reject the diagnosis of PE (without "
                "further testing) if CTPA is normal in a patient who is PE-likely"
            ),
            source="tbl_ehz405-T17",
            clazz="IIa",
            level="B",
        )
    ],
}

# Highest reachable total per version, from enumerating every combination of
# the nine items (the enumeration is §3 of the design note kept in git history
# at tag v0.3.0).
MAX_POINTS: dict[GenevaVersion, int] = {
    GenevaVersion.ORIGINAL: 22,
    GenevaVersion.SIMPLIFIED: 9,
}

# Proportion of patients with confirmed PE per category, identical for both
# rules (2019 PE Sec 4.2, chunk `chk_021_03_649a7d7a`): "the proportion of
# patients with confirmed PE can be expected to be ~10% in the low-probability
# category, 30% in the moderate-probability category, and 65% in the
# high-probability category ... ~12% in the PE-unlikely category and 30% in
# the PE-likely category."
#
# The guideline writes the low and the two-level-unlikely figures with a "~";
# the measure carries the number, and the approximation is the guideline's
# phrasing rather than a value the contract can express. Keyed by the band slug
# the matching ladder resolves, so the rate cannot drift from its category.
PE_PREVALENCE_THREE_LEVEL: dict[str, float] = {
    "low": 10.0,
    "intermediate": 30.0,
    "high": 65.0,
}
PE_PREVALENCE_TWO_LEVEL: dict[str, float] = {
    "pe_unlikely": 12.0,
    "pe_likely": 30.0,
}

# Scores that are "intermediate" on the three-level scale yet "PE-unlikely" on
# the two-level scale - original 4-5, simplified 2.
DISAGREEMENT_WINDOW: dict[GenevaVersion, tuple[int, int]] = {
    GenevaVersion.ORIGINAL: (4, 5),
    GenevaVersion.SIMPLIFIED: (2, 2),
}


# ── Graders ──────────────────────────────────────────────────────────────────

def _heart_rate_band(heart_rate: int) -> str:
    """Map a heart rate to one of the three Table 5 heart-rate bands."""
    if heart_rate >= 95:
        return "95_or_more"
    if heart_rate >= 75:
        return "75_to_94"
    return "below_75"


# ── Input model ──────────────────────────────────────────────────────────────

class GenevaInput(CalculatorInput):
    """Input model for the revised Geneva clinical prediction rule.

    All nine Table 5 items are required. The rule has no missing-data variant:
    every item is either present or absent, and an unknown item is assumed
    absent by the primary studies, which would silently lower the probability.
    """

    version: Annotated[GenevaVersion, BeforeValidator(_normalize_version)] = Field(
        GenevaVersion.ORIGINAL,
        title="Point scale version",
        description=(
            "Which Table 5 point scale to use: 'original' (default) or "
            "'simplified'. Both grade the same nine items. The result always "
            "reports both totals: 'pe_points' for the selected scale and "
            "'pe_points_other_scale' for the other one."
        ),
    )

    age: int = Field(
        ..., ge=18, le=120,
        title="Patient age",
        description="Patient age in years. Scores 1 point when strictly >65 (age 65 scores 0).",
        json_schema_extra={"units": "years"},
    )

    heart_rate: int = Field(
        ..., ge=20, le=250,
        title="Heart rate",
        description=(
            "Heart rate in beats per minute. 75-94 scores 3 (original) / 1 "
            "(simplified); >=95 scores 5 / 2; below 75 scores 0."
        ),
        json_schema_extra={"units": "beats/min"},
    )

    previous_pe_or_dvt: bool = Field(
        ...,
        title="Previous pulmonary embolism or deep vein thrombosis",
        description="Previous objectively diagnosed pulmonary embolism or deep vein thrombosis.",
    )

    surgery_or_fracture_within_past_month: bool = Field(
        ...,
        title="Surgery or bone fracture within the past month",
        description=(
            "Surgery or bone fracture within the past month. General or "
            "regional anaesthesia counts; the primary sources specify a "
            "surgery or trauma requiring anaesthesia within 1 month."
        ),
    )

    haemoptysis: bool = Field(
        ..., title="Haemoptysis", description="Haemoptysis (coughing up blood)."
    )

    active_cancer: bool = Field(
        ...,
        title="Active cancer",
        description=(
            "Active cancer, i.e. currently under treatment or treated within "
            "the last year."
        ),
    )

    unilateral_lower_limb_pain: bool = Field(
        ..., title="Unilateral lower-limb pain", description="Unilateral lower-limb pain."
    )

    pain_on_deep_venous_palpation: bool = Field(
        ...,
        title="Pain on lower-limb deep venous palpation",
        description=(
            "Pain on lower-limb deep venous palpation at clinical examination. "
            "Table 5 awards its item only when this AND unilateral lower-limb "
            "oedema are both present."
        ),
    )

    unilateral_lower_limb_oedema: bool = Field(
        ...,
        title="Unilateral lower-limb oedema",
        description=(
            "Unilateral lower-limb oedema at clinical examination. See "
            "pain_on_deep_venous_palpation - the item is a conjunction."
        ),
    )

    # ── Grading ──────────────────────────────────────────────────────────────

    def item_points(self, version: GenevaVersion) -> dict[str, int]:
        """Score every Table 5 item under `version`.

        Returns the per-item contribution in Table 5 order, so a reviewer can
        check one patient against the guideline table line by line.
        """
        idx = 0 if version is GenevaVersion.ORIGINAL else 1
        points = {
            "previous_pe_or_dvt": BOOLEAN_ITEM_POINTS["previous_pe_or_dvt"][idx]
            if self.previous_pe_or_dvt else 0,
            "heart_rate": HEART_RATE_POINTS[_heart_rate_band(self.heart_rate)][idx],
            "surgery_or_fracture_within_past_month":
                BOOLEAN_ITEM_POINTS["surgery_or_fracture_within_past_month"][idx]
                if self.surgery_or_fracture_within_past_month else 0,
            "haemoptysis": BOOLEAN_ITEM_POINTS["haemoptysis"][idx] if self.haemoptysis else 0,
            "active_cancer": BOOLEAN_ITEM_POINTS["active_cancer"][idx] if self.active_cancer else 0,
            "unilateral_lower_limb_pain":
                BOOLEAN_ITEM_POINTS["unilateral_lower_limb_pain"][idx]
                if self.unilateral_lower_limb_pain else 0,
            # Table 5: "Pain on lower-limb deep venous palpation and unilateral
            # oedema" - both findings, one item.
            "deep_venous_signs": BOOLEAN_ITEM_POINTS["deep_venous_signs"][idx]
            if (self.pain_on_deep_venous_palpation and self.unilateral_lower_limb_oedema) else 0,
            "age_over_65": BOOLEAN_ITEM_POINTS["age_over_65"][idx] if self.age > 65 else 0,
        }
        return {key: points[key] for key in ITEM_KEYS}

    def total(self, version: GenevaVersion) -> int:
        """Total Geneva points under `version`."""
        return sum(self.item_points(version).values())

    # Every field is required and range-checked by Pydantic, and the items are
    # independent of one another, so there is no cross-field rule to enforce.


# ── Audit payload ────────────────────────────────────────────────────────────

class GenevaAudit(BaseModel):
    """The per-item breakdown behind the selected scale's total (ADR-0002).

    `GenevaResult` used to carry eight extra fields; six of them are now
    measures or assumptions, so the audit keeps only what no measure can
    express: which Table 5 row contributed what, in table order.
    """

    item_points: dict[str, int]


# ── Measure declarations (design §6, §10.2) ──────────────────────────────────

def _version_bucket(version: Any) -> str:
    """The `ByInput` bucket a validated `GenevaVersion` selects: its own spelling."""
    return GenevaVersion(version).value


def _ladders_by_bucket(
    bands: dict[GenevaVersion, BandLadder], actions: dict[GenevaVersion, list[Action]]
) -> dict[str, BucketLadder]:
    """Band and action ladders of one bucket, keyed by bucket name, for `ByInput`.

    Table 17's anticoagulation row is graded on clinical probability, and Table 5
    prints that probability in points for BOTH scales: `>= 4` original, `>= 2`
    simplified. One flat action list would apply one scale's threshold to the other
    scale's patients, so the action ladder travels with the band ladder.
    """
    return {
        version.value: BucketLadder(band=ladder, actions=actions[version])
        for version, ladder in bands.items()
    }


# The selected scale's total, banded on the three-level ladder that moves with
# `version` (design §6.4): [4, 11] for original, [2, 5] for simplified.
PE_POINTS = MeasureSpec(
    key="pe_points",
    label="Geneva points, three-level clinical probability",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="confirmed_pe",
    precision=0,
    bands=ByInput(
        field="version",
        bucket=_version_bucket,
        ladders=_ladders_by_bucket(THREE_LEVEL_BANDS, ANTICOAGULATION_ACTIONS),
    ),
)

# The other scale's total, banded on the *other* scale's ladder: an original
# call reports the simplified total against the simplified cut-offs, so both
# numbers in this response are readable against their own column of Table 5.
PE_POINTS_OTHER_SCALE = MeasureSpec(
    key="pe_points_other_scale",
    label="Geneva points on the other scale, three-level clinical probability",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="confirmed_pe",
    precision=0,
    bands=ByInput(
        field="version",
        bucket=_version_bucket,
        # No actions: this measure reports what the OTHER scale's total would be,
        # so attaching the anticoagulation ladder here would state the same advice
        # twice in one response, on a number that is not the one being acted on.
        ladders={
            GenevaVersion.ORIGINAL.value: BucketLadder(
                band=THREE_LEVEL_BANDS[GenevaVersion.SIMPLIFIED]
            ),
            GenevaVersion.SIMPLIFIED.value: BucketLadder(
                band=THREE_LEVEL_BANDS[GenevaVersion.ORIGINAL]
            ),
        },
    ),
)

# The same points total under the second published classification. Table 5
# prints both granularities and Sec 4.2 says they point at different rows of
# the diagnostic algorithm, so they are two measures rather than two fields:
# the envelope carries one band per measure (design §6.1).
PE_POINTS_TWO_LEVEL = MeasureSpec(
    key="pe_points_two_level",
    label="Geneva points, two-level PE-unlikely / PE-likely split",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="confirmed_pe",
    precision=0,
    bands=ByInput(
        field="version",
        bucket=_version_bucket,
        ladders=_ladders_by_bucket(TWO_LEVEL_BANDS, CTPA_ACTIONS_TWO_LEVEL),
    ),
)

# The observed prevalence published for the category the points total falls in
# (`chk_021_03_649a7d7a`). `NOT_APPLICABLE`, not `NoBandsPublished`: the
# guideline publishes a rate per category, never a threshold on the rate, and
# this measure is the output of a categorisation rather than a candidate for
# one. Banding it would mean inventing floors between 10 and 30 and between 30
# and 65, which Table 5 and Sec 4.2 do not state.
ESTIMATED_PE_PREVALENCE_PCT = MeasureSpec(
    key="estimated_pe_prevalence_pct",
    label="Observed PE prevalence for the three-level clinical probability category",
    unit="percent",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="confirmed_pe",
    precision=0,
    bands=NOT_APPLICABLE,
)

ESTIMATED_PE_PREVALENCE_TWO_LEVEL_PCT = MeasureSpec(
    key="estimated_pe_prevalence_two_level_pct",
    label="Observed PE prevalence for the two-level PE-likely classification",
    unit="percent",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="confirmed_pe",
    precision=0,
    bands=NOT_APPLICABLE,
)


# ── Calculator ───────────────────────────────────────────────────────────────

class GenevaCalculator(BaseCalculator[GenevaInput]):
    """Revised Geneva clinical prediction rule for pulmonary embolism.

    Grades nine clinical items and classifies the total into a pre-test
    probability of PE. Both the original and the simplified point scales of
    2019 ESC Table 5 are implemented, selected by the `version` input, and
    both totals are always reported - one per scale, each banded on its own
    scale's ladder.

    Reference: 2019 ESC Guidelines on acute pulmonary embolism, Sec 4.2,
    Table 5. Diagnostic strategy based on clinical probability is Class I,
    Level A (Sec 4.11, Table 17).
    """

    # Task 29 confirmed all three nodes: `tbl_ehz405-T5` ("The revised Geneva
    # clinical prediction rule for pulmonary embolism") prints both point scales
    # and both classifications - three-level low 0-3 / intermediate 4-10 / high
    # >=11 (original) and 0-1 / 2-4 / >=5 (simplified), two-level PE-unlikely
    # 0-5 / PE-likely >=6 and 0-2 / >=3 - so it is the definition node and the
    # bands node. `tbl_ehz405-T17` is the diagnosis recommendations table.
    #
    # The action ladder is declared per version bucket (`_ladders_by_bucket`),
    # because `tbl_ehz405-T17` attaches an action to clinical probability and the
    # probability bands differ between the original and the simplified scale.
    # A flat `MeasureSpec.actions` alongside a `ByInput` ladder is refused at
    # declaration (ADR-0004 known gap 2, closed 2026-12-24). The legacy comment
    # below is kept only to explain why the class is carried per rung:
    # clinical probability - "Initiation of anticoagulation is recommended
    # without delay in patients with high or intermediate clinical probability of
    # PE while diagnostic workup is in progress" (Class I, Level C). The point
    # threshold behind "intermediate" is 4 on the original scale and 2 on the
    # simplified one, and `MeasureSpec.actions` is one flat ladder while only
    # `bands` is `ByInput` (`core/declaration.py`), so one action list would
    # attach one version's threshold to the other version's patients. Recorded as a
    # declaration-surface gap in the 0.3.0 changelog.
    guideline = Guideline(
        episode="ehz405",
        definition="tbl_ehz405-T5",
        bands="tbl_ehz405-T5",
        recommendation=(
            "tbl_ehz405-T17 (Class I, Level A: the diagnostic strategy is based on "
            "clinical probability assessed by a validated prediction rule; Class I, "
            "Level C: anticoagulation without delay at high or intermediate "
            "probability, declared as the three-level action ladder - the row is "
            "worded for those terms only, so the two-level ladder carries Table 17's "
            "PE-likely CTPA row (Class IIa, Level B) instead; Class III, Level A: "
            "D-dimer is not recommended at high clinical probability, a prohibition "
            "the escalation-only action ladder cannot carry)"
        ),
        # The default scale is the revised Geneva score; the `simplified` bucket is
        # Klok's simplification of it (Arch Intern Med 2008;168(19):2131-2136,
        # PMID 18955643). The original Geneva rule (Wicki/Perrier 2001) is not
        # implemented here.
        primary_publication=(
            "Le Gal G, Righini M, Roy PM, et al. Prediction of pulmonary embolism in "
            "the emergency department: the revised Geneva score. Ann Intern Med "
            "2006;144(3):165-171. doi:10.7326/0003-4819-144-3-200602070-00004. "
            "PMID 16461960."
        ),
    )
    measures = (
        PE_POINTS,
        PE_POINTS_OTHER_SCALE,
        PE_POINTS_TWO_LEVEL,
        ESTIMATED_PE_PREVALENCE_PCT,
        ESTIMATED_PE_PREVALENCE_TWO_LEVEL_PCT,
    )
    headline = "pe_points"

    @property
    def name(self) -> str:
        return "geneva"

    @property
    def description(self) -> str:
        return (
            "The revised Geneva clinical prediction rule estimates the "
            "pre-test probability of pulmonary embolism in suspected PE from "
            "nine clinical items (previous PE/DVT, heart rate, recent surgery "
            "or fracture, haemoptysis, active cancer, unilateral lower-limb "
            "pain, pain on deep venous palpation with unilateral oedema, age "
            ">65; 2019 ESC PE Table 5). This is a DIAGNOSTIC rule, not a "
            "severity score - use pesi or spesi once PE is confirmed. "
            "version='original' (default) scores 0-22: low 0-3, intermediate "
            "4-10, high >=11, PE-unlikely 0-5, PE-likely >=6. "
            "version='simplified' scores 0-9: low 0-1, intermediate 2-4, high "
            ">=5, PE-unlikely 0-2, PE-likely >=3. Confirmed PE is found in "
            "~10%/~30%/~65% of low/intermediate/high patients regardless of "
            "which scale is used."
        )

    def get_input_model(self) -> type[GenevaInput]:
        return GenevaInput

    def _compute(self, p: GenevaInput) -> Computation:
        """Grade the nine items under both Table 5 columns and look up the rates.

        The arithmetic is untouched by the migration: the same `item_points` /
        `total` calls, the same maxima, the same prevalence table. What is gone
        is the result model, the `_get_risk_level` branch and the string
        prevalence fields, because the base owns the band triple (design §10.1).
        """
        version = p.version
        total = p.total(version)
        other_total = p.total(_other_version(version))

        # The published prevalence is a rate per category, so the category has to
        # be resolved to look it up. It is resolved by the core resolver against
        # the same declared ladder the base bands `pe_points` and
        # `pe_points_two_level` with, so the module holds one definition of the
        # boundaries and still has no band function of its own.
        three_level, _, _ = resolve_band(float(total), THREE_LEVEL_BANDS[version])
        two_level, _, _ = resolve_band(float(total), TWO_LEVEL_BANDS[version])

        return Computation(
            values={
                "pe_points": float(total),
                "pe_points_other_scale": float(other_total),
                "pe_points_two_level": float(total),
                "estimated_pe_prevalence_pct": PE_PREVALENCE_THREE_LEVEL[three_level],
                "estimated_pe_prevalence_two_level_pct": PE_PREVALENCE_TWO_LEVEL[two_level],
            },
            audit=GenevaAudit(item_points=p.item_points(version)),
            assumptions=self._version_assumption(p),
            warnings=self._warnings(p, total, three_level, two_level),
        )

    @staticmethod
    def _version_assumption(p: GenevaInput) -> list[Assumption]:
        """Record that the caller did not choose a scale (design §9.3).

        `version` keeps its default, so nothing is hidden - both totals are
        measures - but the default moves the band thresholds, and a caller
        reading `pe_points.band_thresholds` is owed the fact that they came from
        the column Table 5 prints first.
        """
        if "version" in p.model_fields_set:
            return []
        return [
            Assumption(
                kind="defaulted_selector",
                field="version",
                value=p.version.value,
                reason=(
                    "'version' was not supplied, so the original Table 5 column "
                    "was scored; it moves the band thresholds to [4, 11] "
                    "(the simplified column uses [2, 5])."
                ),
            )
        ]

    @staticmethod
    def _warnings(
        p: GenevaInput,
        total: int,
        three_level: str,
        two_level: str,
    ) -> list[Warning]:
        """Flag the three boundary traps in Table 5."""
        warnings: list[Warning] = []

        if p.age == 65:
            warnings.append(
                Warning(
                    code="boundary_is_exclusive",
                    message=(
                        "age=65 scores nothing for the age item: Table 5 specifies "
                        "'Age >65 years', so the criterion starts at 66. Some teaching "
                        "sources print '>=65'; if that is the convention in use, add 1 "
                        "point and re-check the band."
                    ),
                )
            )

        if (
            p.pain_on_deep_venous_palpation
            or p.unilateral_lower_limb_oedema
        ) and not (
            p.pain_on_deep_venous_palpation
            and p.unilateral_lower_limb_oedema
        ):
            warnings.append(
                Warning(
                    code="conjunction_not_satisfied",
                    message=(
                        "Only one of pain_on_deep_venous_palpation / "
                        "unilateral_lower_limb_oedema is present, so the largest item "
                        "in Table 5 (4 points original / 1 simplified) was NOT "
                        "awarded: the guideline wording is 'Pain on lower-limb deep "
                        "venous palpation AND unilateral oedema'. Some secondary "
                        "sources score either finding on its own, which would raise "
                        "this score."
                    ),
                )
            )

        low_edge, high_edge = DISAGREEMENT_WINDOW[p.version]
        if low_edge <= total <= high_edge:
            warnings.append(
                Warning(
                    code="scales_disagree",
                    message=(
                        f"A {p.version.value} score of {total} is "
                        f"'{three_level}' on the three-level scale but "
                        f"'{two_level}' on the two-level scale. The 2019 ESC "
                        "diagnostic algorithm keys D-dimer and CTPA thresholds to the "
                        "two-level split and anticoagulation-before-imaging to the "
                        "three-level one, so report both rather than one."
                    ),
                )
            )

        return warnings


# ── Reachable-score reference ────────────────────────────────────────────────
# Enumerating every combination of the nine items (tests/test_geneva.py
# repeats this and asserts it) gives no gaps:
#   original   0..22 inclusive, 23 values
#   simplified 0..9 inclusive, 10 values
