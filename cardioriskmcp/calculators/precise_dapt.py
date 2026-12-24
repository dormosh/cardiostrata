"""PRECISE-DAPT Score calculator implementation.

Estimates out-of-hospital bleeding risk in patients treated with dual antiplatelet
therapy after PCI. Five components: age (1 point per year above 20, capped at 30),
haemoglobin (<13 / <12 / <11 / <10 g/dL for 6 / 9 / 12 / 15 points), white cell
count (>=10 / >=15 / >=20 x10^3/uL for 5 / 10 / 15 points), creatinine clearance
(<90 / <60 / <30 mL/min for 10 / 15 / 25 points) and prior spontaneous bleeding
(26 points). Total range 0-111.

Guideline standing (2017 ESC/EACTS focused update on DAPT, Table 7
`tbl_ehx419-T7`, Class IIb, Level A): the use of risk scores designed to evaluate
the benefits and risks of different DAPT durations may be considered. Table 3 of
the same update (`tbl_ehx419-T3`) lists PRECISE-DAPT as validated for DAPT duration
decision-making with the cut-off >=25, and the 2023 ESC ACS guidelines
(`fig_ehad191-f12`) print the same threshold: "patients with a PRECISE-DAPT score of
>=25 are regarded as high bleeding risk". The design §16 pass confirmed the ids -
the repo had written both without the `tbl_` prefix the graph uses.

One measure, banded on the published single cut: `non_high_bleeding_risk`(<25) /
`high_bleeding_risk`(>=25). The action comes from `tbl_ehx419-T3`'s own decision
row, "Score >=25 -> Short DAPT; Score <25 -> Standard/long DAPT", so the >=25 rung
carries "short DAPT (3-6 months)" with that node as its source (design §7).
"""

from typing import Dict

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, Computation
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Action, Guideline

# Hemoglobin coefficient mapping: threshold (g/dL) -> points
_HEMOGLOBIN_COEFFS: Dict[float, int] = {
    10: 15,  # < 10 g/dL
    11: 12,  # < 11 g/dL
    12: 9,   # < 12 g/dL
    13: 6,   # < 13 g/dL
}

# White Blood Cell coefficient mapping: threshold (x10^3/uL) -> points
_WBC_COEFFS: Dict[float, int] = {
    20: 15,  # >= 20
    15: 10,  # >= 15
    10: 5,   # >= 10
}

# Creatinine Clearance coefficient mapping: threshold (mL/min) -> points
_CRCL_COEFFS: Dict[float, int] = {
    30: 25,  # < 30
    60: 15,  # < 60
    90: 10,  # < 90
}

# Prior spontaneous bleeding points
_PRIOR_BLEEDING_POINTS: int = 26

# Max age points (age 90 - 20 = 70, but capped at 30)
_MAX_AGE_POINTS: int = 30
_MIN_AGE: int = 20


class PreciseDaptInput(CalculatorInput):
    """Input model for PRECISE-DAPT Score calculator."""

    age: int = Field(..., ge=20, le=90, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    hemoglobin: float = Field(
        ..., ge=5.0, le=20.0, title="Hemoglobin", description="Hemoglobin in g/dL",
        json_schema_extra={"units": "g/dL"},
    )
    wbc_count: float = Field(
        ..., ge=2.0, le=30.0, title="White blood cell count", description="White blood cell count in x10^3/uL",
        json_schema_extra={"units": "x10^3/uL"},
    )
    creatinine_clearance: float = Field(
        ..., ge=10.0, le=200.0, title="Creatinine clearance", description="Creatinine clearance in mL/min",
        json_schema_extra={"units": "mL/min"},
    )
    prior_spontaneous_bleeding: bool = Field(
        ..., title="Prior spontaneous bleeding", description="History of prior spontaneous bleeding"
    )


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# Appendix A: `non_high_bleeding_risk`/None · `high_bleeding_risk`/25, precision
# 0. The floor is a reachable value on the integer grid the total moves on
# (design §6.3), and it reproduces the deleted `_get_risk_level` exactly - that
# function already tested `score >= 25` - so no floor moves and no band changes
# hands. The slugs are the published ones: the guideline sorts patients into high
# bleeding risk and not-high bleeding risk, and does not name a "moderate" rung.
PRECISE_DAPT_POINTS = MeasureSpec(
    key="precise_dapt_points",
    label="PRECISE-DAPT bleeding risk points",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="out_of_hospital_bleeding",
    precision=0,
    bands=BandLadder(
        bands=[
            Band(slug="non_high_bleeding_risk", at_least=None),
            Band(slug="high_bleeding_risk", at_least=25),
        ]
    ),
    # Task 29 action pass. `tbl_ehx419-T3` states the decision, not just the
    # boundary: "Decision making cut-off suggested | Score >=25 -> Short DAPT;
    # Score <25 -> Standard/long DAPT", with "DAPT duration strategies assessed |
    # Short DAPT (3-6 months) vs. Standard/long DAPT (12-24 months)". The
    # `at_least=25` rung therefore carries the short-DAPT action; the `<25` arm is
    # a ceiling and has no `at_least` form (design §7).
    actions=[
        Action(
            at_least=25,
            action="short DAPT (3-6 months)",
            source="tbl_ehx419-T3",
        ),
    ],
)


class PreciseDaptCalculator(BaseCalculator[PreciseDaptInput]):
    """PRECISE-DAPT Score to estimate out-of-hospital bleeding risk in patients treated with DAPT after PCI."""

    # Task 29 confirmed the nodes and restored the `tbl_` prefix both ids were
    # written without: bare `ehx419-T3` and `ehx419-T7` are not node ids in the
    # graph. `tbl_ehx419-T3` ("Risk scores validated for dual antiplatelet therapy
    # duration decision-making") lists the PRECISE-DAPT variables, the 0-100 range
    # and the >=25 cut-off, so it is both the definition node and the bands node.
    # `tbl_ehx419-T7` is the recommendation: "The use of risk scores designed to
    # evaluate the benefits and risks of different DAPT durations may be
    # considered" (Class IIb, Level A).
    guideline = Guideline(
        episode="ehx419",
        definition="tbl_ehx419-T3",
        bands="tbl_ehx419-T3",
        recommendation="tbl_ehx419-T7 (Class IIb, Level A)",
        primary_publication=(
            "Costa F, van Klaveren D, James S, et al. Derivation and validation of "
            "the predicting bleeding complications in patients undergoing stent "
            "implantation and subsequent dual antiplatelet therapy (PRECISE-DAPT) "
            "score: a pooled analysis of individual-patient datasets from clinical "
            "trials. Lancet 2017;389(10073):1025-1034. "
            "doi:10.1016/S0140-6736(17)30397-5. PMID 28290994."
        ),
    )
    measures = (PRECISE_DAPT_POINTS,)
    headline = "precise_dapt_points"

    @property
    def name(self) -> str:
        return "precise_dapt"

    @property
    def description(self) -> str:
        return (
            "PRECISE-DAPT Score estimates out-of-hospital bleeding risk in patients treated with "
            "dual antiplatelet therapy (DAPT) after percutaneous coronary intervention (PCI). "
            "Score >= 25 indicates High Bleeding Risk (HBR). The guideline's "
            "risk-score table reads the cut-off in both directions: >= 25 points to "
            "short DAPT (3-6 months), < 25 to standard/long DAPT (12-24 months). "
            "Only the >= 25 side can be an action here - the other is a floor-band "
            "statement, and the escalation-only ladder has no ceiling form."
        )

    def get_input_model(self) -> type[PreciseDaptInput]:
        return PreciseDaptInput

    def _compute(self, validated_input: PreciseDaptInput) -> Computation:
        """Compute the PRECISE-DAPT Score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same `min(max(age - _MIN_AGE, 0), _MAX_AGE_POINTS)` age term, the same
        four haemoglobin tiers, the same three WBC and creatinine-clearance
        tiers, and the same prior-bleeding constant. What leaves is the result
        model and `_get_risk_level`, because the base owns the band triple and
        the interpretation (design §10.1).

        The 30-point age cap is the published model's own definition, not a clamp
        applied to an out-of-domain result, so it earns no design §9.4
        `result_clamped` disclosure; the input model's bounds on haemoglobin, WBC
        and creatinine clearance are the derivation range, likewise.
        """
        score = 0.0

        # Age: 1 point per year starting from 20, max 30 points
        age_points = min(max(validated_input.age - _MIN_AGE, 0), _MAX_AGE_POINTS)
        score += age_points

        # Hemoglobin: lower hemoglobin = higher risk
        if validated_input.hemoglobin < 10:
            score += _HEMOGLOBIN_COEFFS[10]
        elif validated_input.hemoglobin < 11:
            score += _HEMOGLOBIN_COEFFS[11]
        elif validated_input.hemoglobin < 12:
            score += _HEMOGLOBIN_COEFFS[12]
        elif validated_input.hemoglobin < 13:
            score += _HEMOGLOBIN_COEFFS[13]

        # White Blood Cell count: higher WBC = higher risk
        if validated_input.wbc_count >= 20:
            score += _WBC_COEFFS[20]
        elif validated_input.wbc_count >= 15:
            score += _WBC_COEFFS[15]
        elif validated_input.wbc_count >= 10:
            score += _WBC_COEFFS[10]

        # Creatinine Clearance: lower CrCl = higher risk
        if validated_input.creatinine_clearance < 30:
            score += _CRCL_COEFFS[30]
        elif validated_input.creatinine_clearance < 60:
            score += _CRCL_COEFFS[60]
        elif validated_input.creatinine_clearance < 90:
            score += _CRCL_COEFFS[90]

        # Prior spontaneous bleeding
        if validated_input.prior_spontaneous_bleeding:
            score += _PRIOR_BLEEDING_POINTS

        return Computation(values={"precise_dapt_points": score})
