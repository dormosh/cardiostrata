"""DAPT (Dual Antiplatelet Therapy) Score calculator implementation.

Predicts which patients will benefit from prolonged dual antiplatelet therapy
(>12 months) after coronary stent placement. Nine items: age 65-74 -1, age >=75
-2, and eight positive features - current smoker, diabetes, myocardial
infarction as the presenting syndrome, prior PCI or MI, paclitaxel-eluting
stent, stent diameter <3 mm (1 point each), congestive heart failure or LVEF
<30%, and vein-graft stent (2 points each). Total range -2 to 10.

Guideline standing (2017 ESC/EACTS focused update on DAPT, Sec 3.5 Table 7
`ehx419-T7`, Class IIb, Level A): the use of risk scores designed to evaluate
the benefits and risks of different DAPT durations may be considered. The score
is also referenced in the 2023 ESC ACS guidelines (Sec 8.2.2). The repo docs
cite T7 for both the categories and the class, and the design §16 pass (Task 29)
confirms the node id.

One measure, banded on the published single cut: `low`(<2) / `high`(>=2), which
is the guideline's own rule - score >=2 favors prolonged DAPT, score <2 favors
standard 12-month DAPT. The age terms are negative, so the total can be -2 or
-1; the ladder's open bottom rung covers those, because `at_least=None` means
"no lower bound", not "zero". `actions` stays null: the prolonged-versus-standard
wording above is repo prose, and design §7 admits an `Action` only once the §16
pass has sourced it to a node id (Task 29).
"""

from typing import Dict, Literal

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, Computation
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline

# Age coefficient mapping: age_range -> points
_AGE_COEFFS: Dict[str, int] = {
    "ge_75": -2,
    "ge_65_lt_75": -1,
    "lt_65": 0,
}

# Boolean coefficient mapping: feature -> points
_FEATURE_COEFFS: Dict[str, int] = {
    "current_smoker": 1,
    "diabetes": 1,
    "mi_presentation": 1,
    "prior_pci_or_mi": 1,
    "paclitaxel_eluting_stent": 1,
    "stent_diameter_lt_3mm": 1,
    "chf_lvef_lt_30": 2,
    "vein_graft_stent": 2,
}


class DaptInput(CalculatorInput):
    """Input model for DAPT Score calculator."""

    age: int = Field(..., ge=18, le=120, description="Patient age in years")
    current_smoker: bool = Field(
        ..., description="Current smoker (yes/no)"
    )
    diabetes: bool = Field(
        ..., description="History of diabetes mellitus"
    )
    mi_presentation: bool = Field(
        ..., description="Myocardial infarction as the presenting syndrome"
    )
    prior_pci_or_mi: bool = Field(
        ..., description="History of prior PCI or myocardial infarction"
    )
    paclitaxel_eluting_stent: bool = Field(
        ..., description="Paclitaxel-eluting stent used"
    )
    stent_diameter_lt_3mm: bool = Field(
        ..., description="Stent diameter less than 3 mm"
    )
    chf_lvef_lt_30: bool = Field(
        ..., description="Congestive heart failure with LVEF < 30%"
    )
    vein_graft_stent: bool = Field(
        ..., description="Stent placed in a vein graft"
    )


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# Appendix A: `low`/None · `high`/2, precision 0. The floor is a reachable value
# on the integer grid the total moves on (design §6.3), and it reproduces the
# deleted `_get_risk_level` exactly - that function already tested `score >= 2` -
# so no floor moves and no band changes hands.
#
# `outcome` is deliberately null. Design §4 uses it as the endpoint id where a
# calculator has several, and this score has one measure whose published endpoint
# is a net-clinical-benefit composite (ischaemic events and bleeding together)
# that no source in the corpus prints as a single named endpoint. Naming one here
# would be an invention.
DAPT_POINTS = MeasureSpec(
    key="dapt_points",
    label="DAPT score points",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    precision=0,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="high", at_least=2),
        ]
    ),
)


class DaptCalculator(BaseCalculator[DaptInput]):
    """DAPT Score to predict which patients will benefit from prolonged DAPT after coronary stent placement."""

    guideline = Guideline(
        episode="ehx419",
        bands="ehx419-T7",
        recommendation="ehx419-T7 (Class IIb, Level A)",
    )
    measures = (DAPT_POINTS,)
    headline = "dapt_points"

    @property
    def name(self) -> str:
        return "dapt"

    @property
    def description(self) -> str:
        return (
            "DAPT Score predicts which patients will benefit from prolonged dual antiplatelet therapy "
            "(>12 months) after coronary stent placement. Score >= 2 favors prolonged DAPT; "
            "score < 2 favors standard 12-month DAPT."
        )

    @property
    def score_unit(self) -> Literal["points", "percentage"]:
        return "points"

    def get_input_model(self) -> type[DaptInput]:
        return DaptInput

    def _compute(self, validated_input: DaptInput) -> Computation:
        """Compute the DAPT Score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same three age branches against `_AGE_COEFFS` (which carry the negative
        age terms) and the same eight feature tests against `_FEATURE_COEFFS`.
        What leaves is the result model and `_get_risk_level`, because the base
        owns the band triple and the interpretation (design §10.1).
        """
        score = 0.0

        # Age scoring
        if validated_input.age >= 75:
            score += _AGE_COEFFS["ge_75"]
        elif validated_input.age >= 65:
            score += _AGE_COEFFS["ge_65_lt_75"]
        # else: _AGE_COEFFS["lt_65"] = 0, no addition

        # Boolean feature scoring
        if validated_input.current_smoker:
            score += _FEATURE_COEFFS["current_smoker"]
        if validated_input.diabetes:
            score += _FEATURE_COEFFS["diabetes"]
        if validated_input.mi_presentation:
            score += _FEATURE_COEFFS["mi_presentation"]
        if validated_input.prior_pci_or_mi:
            score += _FEATURE_COEFFS["prior_pci_or_mi"]
        if validated_input.paclitaxel_eluting_stent:
            score += _FEATURE_COEFFS["paclitaxel_eluting_stent"]
        if validated_input.stent_diameter_lt_3mm:
            score += _FEATURE_COEFFS["stent_diameter_lt_3mm"]
        if validated_input.chf_lvef_lt_30:
            score += _FEATURE_COEFFS["chf_lvef_lt_30"]
        if validated_input.vein_graft_stent:
            score += _FEATURE_COEFFS["vein_graft_stent"]

        return Computation(values={"dapt_points": score})
