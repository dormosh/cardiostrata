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
honest shape, and `points_by_version` always reports both totals.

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
   resolved.
"""

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    CalculatorResult,
    ScoreType,
)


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


# ── Point tables (Table 5, verbatim) ─────────────────────────────────────────

# Canonical item keys, in Table 5 order. Used as keys of
# GenevaResult.item_points. "heart_rate" and "deep_venous_signs" are composite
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

# Classification bands, Table 5 lower half. Each entry is
# (label, inclusive_lower_bound, inclusive_upper_bound_or_None).
THREE_LEVEL_BANDS: dict[GenevaVersion, tuple[tuple[str, int, int | None], ...]] = {
    GenevaVersion.ORIGINAL: (
        ("low", 0, 3),
        ("intermediate", 4, 10),
        ("high", 11, None),
    ),
    GenevaVersion.SIMPLIFIED: (
        ("low", 0, 1),
        ("intermediate", 2, 4),
        ("high", 5, None),
    ),
}

TWO_LEVEL_BANDS: dict[GenevaVersion, tuple[tuple[str, int, int | None], ...]] = {
    GenevaVersion.ORIGINAL: (
        ("pe_unlikely", 0, 5),
        ("pe_likely", 6, None),
    ),
    GenevaVersion.SIMPLIFIED: (
        ("pe_unlikely", 0, 2),
        ("pe_likely", 3, None),
    ),
}

# Highest reachable total per version, from enumerating every combination of
# the nine items (see docs/plans/revised-geneva-risk.md §3).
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
PE_PREVALENCE_THREE_LEVEL: dict[str, str] = {
    "low": "~10",
    "intermediate": "~30",
    "high": "~65",
}
PE_PREVALENCE_TWO_LEVEL: dict[str, str] = {
    "pe_unlikely": "~12",
    "pe_likely": "~30",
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


def _band_label(score: int, bands: tuple[tuple[str, int, int | None], ...]) -> str:
    """Return the label of the first band containing `score`.

    Bands are listed in ascending order with inclusive bounds and `None` for
    "unbounded above", so every integer >= 0 matches exactly one band.
    """
    for label, lower, upper in bands:
        if score >= lower and (upper is None or score <= upper):
            return label
    raise ValueError(f"score {score} falls outside every classification band")


# ── Input model ──────────────────────────────────────────────────────────────

class GenevaInput(CalculatorInput):
    """Input model for the revised Geneva clinical prediction rule.

    All nine Table 5 items are required. The rule has no missing-data variant:
    every item is either present or absent, and an unknown item is assumed
    absent by the primary studies, which would silently lower the probability.
    """

    version: Annotated[GenevaVersion, BeforeValidator(_normalize_version)] = Field(
        GenevaVersion.ORIGINAL,
        description=(
            "Which Table 5 point scale to use: 'original' (default) or "
            "'simplified'. Both grade the same nine items. The result always "
            "reports both totals in points_by_version."
        ),
    )

    age: int = Field(
        ..., ge=18, le=120,
        description="Patient age in years. Scores 1 point when strictly >65 (age 65 scores 0).",
    )

    heart_rate: int = Field(
        ..., ge=20, le=250,
        description=(
            "Heart rate in beats per minute. 75-94 scores 3 (original) / 1 "
            "(simplified); >=95 scores 5 / 2; below 75 scores 0."
        ),
    )

    previous_pe_or_dvt: bool = Field(
        ...,
        description="Previous objectively diagnosed pulmonary embolism or deep vein thrombosis.",
    )

    surgery_or_fracture_within_past_month: bool = Field(
        ...,
        description=(
            "Surgery or bone fracture within the past month. General or "
            "regional anaesthesia counts; the primary sources specify a "
            "surgery or trauma requiring anaesthesia within 1 month."
        ),
    )

    haemoptysis: bool = Field(
        ..., description="Haemoptysis (coughing up blood)."
    )

    active_cancer: bool = Field(
        ...,
        description=(
            "Active cancer, i.e. currently under treatment or treated within "
            "the last year."
        ),
    )

    unilateral_lower_limb_pain: bool = Field(
        ..., description="Unilateral lower-limb pain."
    )

    pain_on_deep_venous_palpation: bool = Field(
        ...,
        description=(
            "Pain on lower-limb deep venous palpation at clinical examination. "
            "Table 5 awards its item only when this AND unilateral lower-limb "
            "oedema are both present."
        ),
    )

    unilateral_lower_limb_oedema: bool = Field(
        ...,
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
            # Table 5: "Pain on lower-limb deep venous palpation AND unilateral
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


# ── Result model ─────────────────────────────────────────────────────────────

class GenevaResult(CalculatorResult):
    """Result of the revised Geneva clinical prediction rule.

    Extends the shared CalculatorResult with both point scales and both
    classification granularities, because Table 5 defines both and they can
    disagree.
    """

    """Point scale that produced `score`."""
    version: str
    """Total under each Table 5 column, e.g. {"original": 7, "simplified": 3}."""
    points_by_version: dict[str, int]
    """Per-item contribution under the selected version, in Table 5 order."""
    item_points: dict[str, int]
    """Three-level classification: low | intermediate | high."""
    three_level_probability: str
    """Two-level classification: pe_unlikely | pe_likely."""
    two_level_classification: str
    """Expected proportion of confirmed PE (%) for the three-level category."""
    estimated_pe_prevalence_pct: str
    """Expected proportion of confirmed PE (%) for the two-level category."""
    estimated_pe_prevalence_two_level_pct: str
    """Non-blocking notes about guideline boundaries and band disagreement."""
    warnings: list[str] = []


# ── Calculator ───────────────────────────────────────────────────────────────

class GenevaCalculator(BaseCalculator[GenevaInput]):
    """Revised Geneva clinical prediction rule for pulmonary embolism.

    Grades nine clinical items and classifies the total into a pre-test
    probability of PE. Both the original and the simplified point scales of
    2019 ESC Table 5 are implemented, selected by the `version` input, and
    both totals are always reported.

    Reference: 2019 ESC Guidelines on acute pulmonary embolism, Sec 4.2,
    Table 5. Diagnostic strategy based on clinical probability is Class I,
    Level A (Sec 4.11, Table 17).
    """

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

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[GenevaInput]:
        return GenevaInput

    def _calculate_from_validated(self, validated_input: GenevaInput) -> GenevaResult:
        """Compute the Geneva score and both classifications from validated input."""
        version = validated_input.version
        score = validated_input.total(version)

        three_level = self._get_risk_level(score, validated_input=validated_input)
        two_level = _band_label(score, TWO_LEVEL_BANDS[version])

        return GenevaResult(
            score=float(score),
            score_type=self.score_unit,
            risk_level=three_level,
            version=version.value,
            points_by_version={
                "original": validated_input.total(GenevaVersion.ORIGINAL),
                "simplified": validated_input.total(GenevaVersion.SIMPLIFIED),
            },
            item_points=validated_input.item_points(version),
            three_level_probability=three_level,
            two_level_classification=two_level,
            estimated_pe_prevalence_pct=PE_PREVALENCE_THREE_LEVEL[three_level],
            estimated_pe_prevalence_two_level_pct=PE_PREVALENCE_TWO_LEVEL[two_level],
            warnings=self._warnings(validated_input, score, three_level, two_level),
        )

    def _get_risk_level(self, score: float, *, validated_input: GenevaInput | None = None) -> str:
        """Three-level clinical probability for `score`.

        The bands depend on the point scale, so the selected version is taken
        from `validated_input` when available; `original` (the default of the
        input model) is assumed otherwise.
        """
        version = validated_input.version if validated_input is not None else GenevaVersion.ORIGINAL
        return _band_label(int(score), THREE_LEVEL_BANDS[version])

    @staticmethod
    def _warnings(
        validated_input: GenevaInput,
        score: int,
        three_level: str,
        two_level: str,
    ) -> list[str]:
        """Flag the three boundary traps in Table 5."""
        warnings: list[str] = []

        if validated_input.age == 65:
            warnings.append(
                "age=65 scores nothing for the age item: Table 5 specifies "
                "'Age >65 years', so the criterion starts at 66. Some teaching "
                "sources print '>=65'; if that is the convention in use, add 1 "
                "point and re-check the band."
            )

        if (
            validated_input.pain_on_deep_venous_palpation
            or validated_input.unilateral_lower_limb_oedema
        ) and not (
            validated_input.pain_on_deep_venous_palpation
            and validated_input.unilateral_lower_limb_oedema
        ):
            warnings.append(
                "Only one of pain_on_deep_venous_palpation / "
                "unilateral_lower_limb_oedema is present, so the largest item "
                "in Table 5 (4 points original / 1 simplified) was NOT "
                "awarded: the guideline wording is 'Pain on lower-limb deep "
                "venous palpation AND unilateral oedema'. Some secondary "
                "sources score either finding on its own, which would raise "
                "this score."
            )

        low_edge, high_edge = DISAGREEMENT_WINDOW[validated_input.version]
        if low_edge <= score <= high_edge:
            warnings.append(
                f"A {validated_input.version.value} score of {score} is "
                f"'{three_level}' on the three-level scale but "
                f"'{two_level}' on the two-level scale. The 2019 ESC "
                "diagnostic algorithm keys D-dimer and CTPA thresholds to the "
                "two-level split and anticoagulation-before-imaging to the "
                "three-level one, so report both rather than one."
            )

        return warnings


# ── Reachable-score reference ────────────────────────────────────────────────
# Enumerating every combination of the nine items (tests/test_geneva.py
# repeats this and asserts it) gives no gaps:
#   original   0..22 inclusive, 23 values
#   simplified 0..9 inclusive, 10 values
