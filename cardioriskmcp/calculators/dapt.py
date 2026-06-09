"""DAPT (Dual Antiplatelet Therapy) Score calculator implementation."""

from typing import Dict

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType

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


class DaptCalculator(BaseCalculator[DaptInput]):
    """DAPT Score to predict which patients will benefit from prolonged DAPT after coronary stent placement."""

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
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[DaptInput]:
        return DaptInput

    def _calculate_from_validated(self, validated_input: DaptInput) -> CalculatorResult:
        """Compute the DAPT Score from validated input."""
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

        risk_level = self._get_risk_level(score, validated_input=validated_input)

        return CalculatorResult(
            score=score,
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(self, score: float, *, validated_input: DaptInput | None = None) -> str:
        """Determine risk level based on DAPT Score."""
        if score >= 2:
            return "high"
        else:
            return "low"