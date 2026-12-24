"""DAPT (Dual Antiplatelet Therapy) Score calculator implementation.

Predicts which patients will benefit from prolonged dual antiplatelet therapy
(>12 months) after coronary stent placement. Nine items: age 65-74 -1, age >=75
-2, and eight positive features - current smoker, diabetes, myocardial
infarction as the presenting syndrome, prior PCI or MI, paclitaxel-eluting
stent, stent diameter <3 mm (1 point each), congestive heart failure or LVEF
<30%, and vein-graft stent (2 points each). Total range -2 to 10.

Guideline standing (2017 ESC/EACTS focused update on DAPT, Sec 3.5 Table 7
`tbl_ehx419-T7`, Class IIb, Level A): the use of risk scores designed to evaluate
the benefits and risks of different DAPT durations may be considered. The score
is also referenced in the 2023 ESC ACS guidelines (Sec 8.2.2). The design §16 pass
confirmed the ids - the repo had written them without the `tbl_` prefix the graph
uses - and found that the >=2 cut-off is printed by prose, not by a table:
`chk_017_02_a44dfbb3`.

One measure, banded on the published single cut: `low`(<2) / `high`(>=2), which
is the guideline's own rule - score >=2 favors prolonged DAPT, score <2 favors
standard 12-month DAPT. The age terms are negative, so the total can be -2 or
-1; the ladder's open bottom rung covers those, because `at_least=None` means
"no lower bound", not "zero". `actions` stays null: `chk_017_02_a44dfbb3` says a
score >=2 *selected* patients who benefited from prolonged DAPT in the DAPT trial,
which is a report of trial results, and `tbl_ehx419-T7` attaches its Class IIb to
using a risk score at all rather than to a threshold of this one. Design §7 admits
an `Action` only where the guideline attaches one to a threshold.
"""

from typing import Dict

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

    age: int = Field(..., ge=18, le=120, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    current_smoker: bool = Field(
        ..., title="Current smoker", description="Current smoker (yes/no)"
    )
    diabetes: bool = Field(
        ..., title="Diabetes mellitus", description="History of diabetes mellitus"
    )
    mi_presentation: bool = Field(
        ..., title="Myocardial infarction as the presenting syndrome", description="Myocardial infarction as the presenting syndrome"
    )
    prior_pci_or_mi: bool = Field(
        ..., title="Prior PCI or myocardial infarction", description="History of prior PCI or myocardial infarction"
    )
    paclitaxel_eluting_stent: bool = Field(
        ..., title="Paclitaxel-eluting stent", description="Paclitaxel-eluting stent used"
    )
    stent_diameter_lt_3mm: bool = Field(
        ..., title="Stent diameter less than 3 mm", description="Stent diameter less than 3 mm"
    )
    chf_lvef_lt_30: bool = Field(
        ..., title="Congestive heart failure with LVEF less than 30%", description="Congestive heart failure with LVEF < 30%"
    )
    vein_graft_stent: bool = Field(
        ..., title="Stent placed in a vein graft", description="Stent placed in a vein graft"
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

    # Task 29 read the nodes. The band cut-off is not printed by any table:
    # `tbl_ehx419-T3` ("Risk scores validated for dual antiplatelet therapy
    # duration decision-making") lost its DAPT-score column in the corpus, so
    # the only node that prints the >=2 / <2 split is the prose chunk
    # `chk_017_02_a44dfbb3` - "a high-risk score (i.e. a score >=2) selected
    # patients who showed a reduction in MI/stent thrombosis ... after a
    # prolonged, 30-month DAPT ... a low-risk score (<2) selected patients ...
    # who did not derive any reduction of ischaemic events from prolonging
    # DAPT". That chunk also states the nine factors and the -2 to +10 range, so
    # it is the definition node too. `tbl_ehx419-T7` is the recommendation
    # ("The use of risk scores designed to evaluate the benefits and risks of
    # different DAPT durations may be considered", Class IIb, Level A); it
    # attaches no action to a score threshold, so `actions` stays null.
    # `chk_017_02_a44dfbb3` is the band source, not a fallback: Table 3, the
    # guideline's own "risk scores validated for DAPT duration" table, prints a
    # PRECISE-DAPT column and a DAPT score header with no cut-off row, so the
    # only node that states "a high-risk score (i.e. >= 2)" is the prose. Citing
    # the table for this ladder would attribute a number it does not print.
    guideline = Guideline(
        episode="ehx419",
        definition="chk_017_02_a44dfbb3",
        bands=(
            "chk_017_02_a44dfbb3 (prose: a high-risk score is >= 2 and a "
            "low-risk score < 2). tbl_ehx419-T3 is the risk-score table beside it: "
            "its header row names both instruments ('PRECISE-DAPT score | DAPT "
            "score'), but the extracted rows carry only the PRECISE-DAPT column - "
            "including its own >= 25 / < 25 decision cut-off - and the DAPT score "
            "column's cells are not machine-readable in this corpus, so the prose "
            "node remains the only citable source of this ladder's split"
        ),
        recommendation="tbl_ehx419-T7 (Class IIb, Level A)",
        primary_publication=(
            "Yeh RW, Secemsky EA, Kereiakes DJ, et al. Development and validation of "
            "a prediction rule for benefit and harm of dual antiplatelet therapy "
            "beyond 1 year after percutaneous coronary intervention. JAMA "
            "2016;315(16):1735-1749. doi:10.1001/jama.2016.3775. PMID 27022822."
        ),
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
            "score < 2 favors standard 12-month DAPT. Both halves come from the "
            "trial results the guideline reports, not from a graded recommendation: "
            "at >= 2 a prolonged 30-month DAPT reduced ischaemic events (NNT for "
            "benefit 34) with only a modest increase in bleeding (NNT for harm 272), "
            "while below 2 prolongation gave no reduction in ischaemic events and a "
            "significant increase in moderate/major bleeding (NNT for harm 64). The "
            "harm below 2 is the half an escalation-only action ladder cannot state, "
            "so it is spelled out here."
        )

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
