"""Simplified Pulmonary Embolism Severity Index (sPESI) calculator implementation.

Risk-stratifies patients with acute pulmonary embolism into low risk (score 0) and
high risk (score >0). Six criteria, 1 point each: age >80, active cancer, chronic
cardiopulmonary disease, heart rate >=110 bpm, systolic BP <100 mmHg and oxygen
saturation <90%. Total 0-6.

Guideline standing (2019 ESC PE, Table 18 `tbl_ehz405-T18`, Class IIa, Level B):
use of clinical prediction rules integrating PE severity and comorbidity,
preferably the PESI or sPESI, should be considered for risk assessment in the acute
phase of PE. Task 29's design §16 pass split the two citations the repo carried as
one: `tbl_ehz405-T18` is the recommendations table that carries that class, while
the items, the weights and the 0 / >=1 split with their observed 30-day mortality
(1.0% at 0 points, 10.9% at >=1) are printed by `tbl_ehz405-T7`, "Original and
simplified Pulmonary Embolism Severity Index".

One measure, banded on the published split: `low`(0) / `high`(>0). Its horizon is
`30d`, not `not_time_indexed`: sPESI is a 30-day mortality score, and design §5.3
names `30d` as the guideline's own phrase for `rcri`, `pesi` and `spesi` and refuses
to coerce it into `1m`, because one month is not 30 days. `actions` stays null: the
one action the episode attaches to an sPESI category is at the low-risk end -
`tbl_ehz405-T23`, "Carefully selected patients with low-risk PE should be considered
for early discharge and continuation of treatment at home" (Class IIa, Level A) -
and a ceiling has no `at_least` form (design §7).
"""

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, Computation
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline

# sPESI point coefficients (each criterion adds 1 point)
_SPESI_COEFFS = {
    "age_gt_80": 1,
    "cancer_history": 1,
    "chronic_cardiopulmonary_disease": 1,
    "heart_rate_ge_110": 1,
    "systolic_bp_lt_100": 1,
    "oxygen_saturation_lt_90": 1,
}


class SpesiInput(CalculatorInput):
    """Input model for Simplified Pulmonary Embolism Severity Index (sPESI) score calculator."""

    age: int = Field(..., ge=18, le=120, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    cancer_history: bool = Field(..., title="Active malignant neoplasm", description="Active malignant neoplasm (treated within 6 months or palliative)")
    chronic_cardiopulmonary_disease: bool = Field(
        ..., title="History of chronic cardiopulmonary disease", description="History of chronic cardiopulmonary disease (heart failure or chronic lung disease)"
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
    oxygen_saturation: float = Field(
        ..., ge=50.0, le=100.0, title="Arterial oxygen saturation", description="Arterial oxygen saturation percentage",
        json_schema_extra={"units": "percent"},
    )


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# Appendix A: `low`/None · `high`/1, precision 0, horizon `30d`. The floor is a
# reachable value on the integer grid the total moves on (design §6.3), and it
# reproduces the deleted `_get_risk_level` exactly - that function already returned
# `low` only for a total of 0 - so no floor moves and no band changes hands.
SPESI_POINTS = MeasureSpec(
    key="spesi_points",
    label="sPESI severity points",
    unit="points",
    direction="higher_is_worse",
    horizon="30d",
    outcome="all_cause_mortality",
    precision=0,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="high", at_least=1),
        ]
    ),
)


class SpesiCalculator(BaseCalculator[SpesiInput]):
    """Simplified Pulmonary Embolism Severity Index (sPESI) calculator for risk-stratifying acute PE."""

    # Task 29 split the one node this pair used to cite. `tbl_ehz405-T7` prints
    # the six items, the weights and the 0 / >=1 split, so it is the definition node
    # and the bands node; `tbl_ehz405-T18` is the recommendations table carrying the
    # Class IIa, Level B row quoted in the docstring.
    guideline = Guideline(
        episode="ehz405",
        definition="tbl_ehz405-T7",
        bands="tbl_ehz405-T7",
        recommendation="tbl_ehz405-T18 (Class IIa, Level B)",
        primary_publication=(
            "Jiménez D, Aujesky D, Moores L, et al. Simplification of the pulmonary "
            "embolism severity index for prognosticating patients with confirmed "
            "pulmonary embolism. Arch Intern Med 2010;170(15):1383-1389. "
            "doi:10.1001/ARCHINTERNMED.2010.199. PMID 20696966."
        ),
    )
    measures = (SPESI_POINTS,)
    headline = "spesi_points"

    @property
    def name(self) -> str:
        return "spesi"

    @property
    def description(self) -> str:
        return (
            "Simplified Pulmonary Embolism Severity Index (sPESI) risk-stratifies patients "
            "with acute pulmonary embolism into low-risk (score 0) and high-risk (score >0) groups. "
            "Each of the 6 criteria contributes 1 point. Higher scores indicate greater 30-day mortality risk. "
            "Three limits belong on the result, not on the number: early discharge and "
            "treatment at home is for carefully selected low-risk patients (Class IIa, "
            "Level A) and is a ceiling the action ladder cannot express; right "
            "ventricular assessment should still be considered at sPESI 0 (Class IIa, "
            "Level B); and a score of 0 does not carry the same meaning as in the "
            "original PESI - sPESI classifies cancer patients as non-low-risk, and it "
            "has not been prospectively used to guide management."
        )

    def get_input_model(self) -> type[SpesiInput]:
        return SpesiInput

    def _compute(self, validated_input: SpesiInput) -> Computation:
        """Compute the sPESI score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same six criterion tests against `_SPESI_COEFFS`, including the strict
        `age > 80` and `systolic_bp < 100` and the inclusive `heart_rate >= 110`.
        What leaves is the result model and `_get_risk_level`, because the base
        owns the band triple and the interpretation (design §10.1).
        """
        score = 0.0

        # Age > 80: +1
        if validated_input.age > 80:
            score += _SPESI_COEFFS["age_gt_80"]

        # Cancer history: +1
        if validated_input.cancer_history:
            score += _SPESI_COEFFS["cancer_history"]

        # Chronic cardiopulmonary disease: +1
        if validated_input.chronic_cardiopulmonary_disease:
            score += _SPESI_COEFFS["chronic_cardiopulmonary_disease"]

        # Heart rate >= 110: +1
        if validated_input.heart_rate >= 110:
            score += _SPESI_COEFFS["heart_rate_ge_110"]

        # Systolic BP < 100: +1
        if validated_input.systolic_bp < 100:
            score += _SPESI_COEFFS["systolic_bp_lt_100"]

        # Oxygen saturation < 90: +1
        if validated_input.oxygen_saturation < 90:
            score += _SPESI_COEFFS["oxygen_saturation_lt_90"]

        return Computation(values={"spesi_points": score})
