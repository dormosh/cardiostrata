"""Pulmonary Embolism Severity Index (PESI) calculator implementation.

Risk-stratifies patients with **confirmed** acute pulmonary embolism into five
published classes from ten clinical variables. Higher points mean greater 30-day
mortality risk.

Source of the items, the weights and the five classes:
    2019 ESC Guidelines for the diagnosis and management of acute pulmonary
    embolism, Table 7 - "Original and simplified Pulmonary Embolism Severity
    Index" (corpus node `tbl_ehz405-T7`). Task 29's design §16 pass moved this
    citation: the 2026-10 result-contract audit §3 recorded Table 18 as the
    band source, but `tbl_ehz405-T18` is the *Recommendations for prognostic
    assessment* table and prints no classes. Table 7 is where the guideline states
    "Class I: <=65 points very low 30 day mortality risk (0-1.6%)" through "Class
    V: >125 points very high mortality risk (10.0-24.5%)".

Guideline standing (2019 PE, Table 18 `tbl_ehz405-T18`, Class IIa, Level B):
    "Use of clinical prediction rules integrating PE severity and comorbidity,
    preferably the PESI or sPESI, should be considered for risk assessment in
    the acute phase of PE."

One measure, banded on the published five-class ladder. Its horizon is `30d`,
not `not_time_indexed`: PESI is a 30-day mortality score and design §5.3 names
`30d` as the guideline's own phrase for `rcri`, `pesi` and `spesi`, refusing to
coerce it into `1m` because one month is not 30 days.

The classes carry two names. Table 7 prints a Roman numeral beside a point range
and a mortality phrase — `Class IV: 106–125 points high mortality risk
(4.0–11.4%)` — while the score's own publications name the same rung by its
severity words ("high risk"), which is also what the band slugs follow
(`very_low` … `very_high`). The envelope's band slug is the severity word, and
the class string is not thrown away — audit defect 9 was that
`_get_risk_class` computed "Class IV (High Risk)" and `_PESI_RISK_LEVEL_MAP`
reduced it to `high`, so the label the guideline prints never reached the
caller. It now travels in `PesiAudit.published_class`, keyed off the band slug
by `PESI_PUBLISHED_CLASS` so the two names cannot drift apart.

`actions` stays null: the one action the episode attaches to a PESI category is at
the low-risk end — `tbl_ehz405-T23`, "Carefully selected patients with low-risk PE
should be considered for early discharge and continuation of treatment at home"
(Class IIa, Level A) — and a ceiling has no `at_least` form (design §7).
"""

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline
from cardioriskmcp.core.resolution import resolve_band

# PESI point coefficients
_PESI_COEFFS = {
    "male": 10,
    "cancer_history": 30,
    "heart_failure_history": 10,
    "chronic_lung_disease": 10,
    "heart_rate_ge_110": 20,
    "systolic_bp_lt_100": 30,
    # Table 7 prints "Respiratory rate >30 breaths per min" - strict, unlike the
    # pulse row's ">=110 b.p.m.". The pre-envelope module tested `>= 30`, awarding
    # the point at exactly 30; corrected on the 2026-12-24 grounding pass, with the
    # affected band moves swept and reported in that commit.
    "respiratory_rate_gt_30": 20,
    "temperature_lt_36": 20,
    "altered_mental_status": 60,
    "oxygen_saturation_lt_90": 20,
}


class PesiInput(CalculatorInput):
    """Input model for Pulmonary Embolism Severity Index (PESI) score calculator."""

    age: int = Field(..., ge=18, le=120, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
    cancer_history: bool = Field(..., title="Active malignant neoplasm", description="Active malignant neoplasm (treated within 6 months or palliative)")
    heart_failure_history: bool = Field(
        ..., title="History of heart failure", description="History of heart failure (clinical or radiographic evidence)"
    )
    chronic_lung_disease: bool = Field(
        ..., title="History of chronic lung disease", description="History of chronic lung disease (e.g., COPD, cystic fibrosis)"
    )
    heart_rate: int = Field(
        ...,
        ge=30,
        le=300,
        title="Heart rate",
        description="Heart rate in beats per minute",
        json_schema_extra={"units": "beats/min"},
    )
    systolic_bp: int = Field(
        ...,
        ge=50,
        le=300,
        title="Systolic blood pressure",
        description="Systolic blood pressure in mmHg",
        json_schema_extra={"units": "mmHg"},
    )
    respiratory_rate: int = Field(
        ...,
        ge=5,
        le=100,
        title="Respiratory rate",
        description="Respiratory rate in breaths per minute",
        json_schema_extra={"units": "breaths/min"},
    )
    temperature: float = Field(
        ...,
        ge=30.0,
        le=45.0,
        title="Body temperature",
        description="Body temperature in degrees Celsius",
        json_schema_extra={"units": "degrees_celsius"},
    )
    altered_mental_status: bool = Field(..., title="Altered mental status", description="Altered mental status compared to baseline")
    oxygen_saturation: float = Field(
        ..., ge=50.0, le=100.0, title="Arterial oxygen saturation", description="Arterial oxygen saturation percentage",
        json_schema_extra={"units": "percent"},
    )


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# Appendix A: `very_low`/None · `low`/66 · `moderate`/86 · `high`/106 ·
# `very_high`/126, precision 0, horizon `30d`. The published classes are
# "<=65 / 66-85 / 86-105 / 106-125 / >125", so each floor is the first integer
# of its class on the integer grid the total actually moves on (age is an
# integer and every coefficient is an integer) — design §6.3's exact
# transcription of a strict upper bound, and the same restatement `reveal2`
# uses for its "<=6" row. It reproduces the deleted `_get_risk_class`
# (`score <= 65`, `<= 85`, `<= 105`, `<= 125`, else Class V) rung for rung.
PESI_LADDER = BandLadder(
    bands=[
        Band(slug="very_low", at_least=None),
        Band(slug="low", at_least=66),
        Band(slug="moderate", at_least=86),
        Band(slug="high", at_least=106),
        Band(slug="very_high", at_least=126),
    ]
)

PESI_POINTS = MeasureSpec(
    key="pesi_points",
    label="PESI severity points",
    unit="points",
    direction="higher_is_worse",
    horizon="30d",
    outcome="all_cause_mortality",
    precision=0,
    bands=PESI_LADDER,
)

# The class name carried for each rung, keyed by the band slug the ladder
# resolves so the published name cannot be re-derived wrongly. This is a
# normalisation, not a quotation: Table 7 prints `Class IV: 106–125 points high
# mortality risk (4.0–11.4%)`, so the numeral is the guideline's and the
# parenthesised severity words are the score's own class name joined to it. It
# replaces `_PESI_RISK_LEVEL_MAP`, which mapped the class string *down* to a slug
# and then discarded the string (audit defect 9).
PESI_PUBLISHED_CLASS: dict[str, str] = {
    "very_low": "Class I (Very Low Risk)",
    "low": "Class II (Low Risk)",
    "moderate": "Class III (Moderate Risk)",
    "high": "Class IV (High Risk)",
    "very_high": "Class V (Very High Risk)",
}


class PesiAudit(BaseModel):
    """The published class name the band slug resolves to (ADR-0002).

    `published_class` is not a second band: the envelope carries one band per
    measure, and `band` already holds the severity word. What the audit carries
    is the published class name for that rung, which no measure field can express
    and which the pre-migration module computed and threw away.
    """

    published_class: str


class PesiCalculator(BaseCalculator[PesiInput]):
    """Pulmonary Embolism Severity Index (PESI) calculator for risk-stratifying acute PE."""

    # Task 29 split the one node this pair used to cite. `tbl_ehz405-T7` prints
    # the items, the weights and the five classes, so it is the definition node and
    # the bands node; `tbl_ehz405-T18` is the recommendations table and carries the
    # Class IIa, Level B row quoted in the docstring. `actions` stays null: the only
    # action the episode attaches to a PESI category is the low-risk end -
    # `tbl_ehz405-T23`, "Carefully selected patients with low-risk PE should be
    # considered for early discharge and continuation of treatment at home" (Class
    # IIa, Level A) - and a ceiling has no `at_least` form (design §7).
    guideline = Guideline(
        episode="ehz405",
        definition="tbl_ehz405-T7",
        bands="tbl_ehz405-T7",
        recommendation="tbl_ehz405-T18 (Class IIa, Level B)",
        primary_publication=(
            "Aujesky D, Obrosky DS, Stone RA, et al. Derivation and validation of a "
            "prognostic model for pulmonary embolism. Am J Respir Crit Care Med "
            "2005;172(8):1041-1046. doi:10.1164/RCCM.200506-862OC. PMID 16020800."
        ),
    )
    measures = (PESI_POINTS,)
    headline = "pesi_points"

    @property
    def name(self) -> str:
        return "pesi"

    @property
    def description(self) -> str:
        return (
            "Pulmonary Embolism Severity Index (PESI) risk-stratifies patients with "
            "acute pulmonary embolism into five classes. Higher scores indicate greater "
            "30-day mortality risk. The accepted inputs produce 18 to 350 points "
            "(age 18-120 plus at most 230 points of sex, comorbidity and "
            "vital-sign criteria). Two rules hang off "
            "the low end and so cannot be declared as actions: carefully selected "
            "patients with low-risk PE should be considered for early discharge and "
            "treatment at home (Class IIa, Level A), and right ventricular "
            "assessment should be considered even at a low PESI (Class IIa, Level B). "
            "The five classes are severity classes; they are not classes of "
            "recommendation."
        )

    def get_input_model(self) -> type[PesiInput]:
        return PesiInput

    def _compute(self, validated_input: PesiInput) -> Computation:
        """Compute the PESI score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did:
        age as the base, then the same ten coefficient tests in the same order,
        with the boundaries as Table 7 prints them: inclusive `>= 110`, strict
        `< 100` / `< 36.0` / `< 90`, and strict `> 30` for the respiratory rate
        (the one place the pre-envelope module read the printed `>30 breaths per
        min` as `>= 30`, corrected 2026-12-24). What leaves is `_get_risk_class`,
        `_PESI_RISK_LEVEL_MAP` and the result model, because the base owns the
        band triple (design §10.1).
        """
        score = float(validated_input.age)

        # Sex: male adds 10 points
        if validated_input.sex == "male":
            score += _PESI_COEFFS["male"]

        # Cancer history: +30
        if validated_input.cancer_history:
            score += _PESI_COEFFS["cancer_history"]

        # Heart failure history: +10
        if validated_input.heart_failure_history:
            score += _PESI_COEFFS["heart_failure_history"]

        # Chronic lung disease: +10
        if validated_input.chronic_lung_disease:
            score += _PESI_COEFFS["chronic_lung_disease"]

        # Heart rate >= 110: +20
        if validated_input.heart_rate >= 110:
            score += _PESI_COEFFS["heart_rate_ge_110"]

        # Systolic BP < 100: +30
        if validated_input.systolic_bp < 100:
            score += _PESI_COEFFS["systolic_bp_lt_100"]

        # Respiratory rate > 30: +20 (the table's comparator is strict)
        if validated_input.respiratory_rate > 30:
            score += _PESI_COEFFS["respiratory_rate_gt_30"]

        # Temperature < 36.0: +20
        if validated_input.temperature < 36.0:
            score += _PESI_COEFFS["temperature_lt_36"]

        # Altered mental status: +60
        if validated_input.altered_mental_status:
            score += _PESI_COEFFS["altered_mental_status"]

        # Oxygen saturation < 90: +20
        if validated_input.oxygen_saturation < 90:
            score += _PESI_COEFFS["oxygen_saturation_lt_90"]

        # The published class name hangs off the class the total falls in, so the
        # class has to be resolved to look it up. It is resolved by the core
        # resolver against the same ladder the base bands `pesi_points` with, so
        # the module keeps one definition of the boundaries and still has no band
        # function of its own (design §6.2) — the `geneva` prevalence lookup uses
        # the same device.
        slug, _, _ = resolve_band(score, PESI_LADDER)

        return Computation(
            values={"pesi_points": score},
            audit=PesiAudit(published_class=PESI_PUBLISHED_CLASS[slug]),
        )
