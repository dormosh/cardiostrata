"""PRECISE-DAPT Score calculator implementation."""

from typing import Dict

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType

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

    age: int = Field(..., ge=20, le=90, description="Patient age in years")
    hemoglobin: float = Field(
        ..., ge=5.0, le=20.0, description="Hemoglobin in g/dL"
    )
    wbc_count: float = Field(
        ..., ge=2.0, le=30.0, description="White blood cell count in x10^3/uL"
    )
    creatinine_clearance: float = Field(
        ..., ge=10.0, le=200.0, description="Creatinine clearance in mL/min"
    )
    prior_spontaneous_bleeding: bool = Field(
        ..., description="History of prior spontaneous bleeding"
    )


class PreciseDaptCalculator(BaseCalculator[PreciseDaptInput]):
    """PRECISE-DAPT Score to estimate out-of-hospital bleeding risk in patients treated with DAPT after PCI."""

    @property
    def name(self) -> str:
        return "precise_dapt"

    @property
    def description(self) -> str:
        return (
            "PRECISE-DAPT Score estimates out-of-hospital bleeding risk in patients treated with "
            "dual antiplatelet therapy (DAPT) after percutaneous coronary intervention (PCI). "
            "Score >= 25 indicates High Bleeding Risk (HBR)."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[PreciseDaptInput]:
        return PreciseDaptInput

    def _calculate_from_validated(self, validated_input: PreciseDaptInput) -> CalculatorResult:
        """Compute the PRECISE-DAPT Score from validated input."""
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

        risk_level = self._get_risk_level(score, validated_input=validated_input)

        return CalculatorResult(
            score=score,
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(self, score: float, *, validated_input: PreciseDaptInput | None = None) -> str:
        """Determine risk level based on PRECISE-DAPT Score."""
        if score >= 25:
            return "high_bleeding_risk"
        else:
            return "non_high_bleeding_risk"