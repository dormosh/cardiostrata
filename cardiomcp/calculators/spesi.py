"""Simplified Pulmonary Embolism Severity Index (sPESI) calculator implementation."""

from typing import Annotated, Literal

from pydantic import BeforeValidator, Field

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType, normalize_sex

# sPESI point coefficients (each criterion adds 1 point)
_SPESI_COEFFS = {
    "age_gt_80": 1,
    "cancer_history": 1,
    "chronic_cardiopulmonary_disease": 1,
    "heart_rate_ge_110": 1,
    "systolic_bp_lt_100": 1,
    "oxygen_saturation_lt_90": 1,
}


class SpesiiInput(CalculatorInput):
    """Input model for Simplified Pulmonary Embolism Severity Index (sPESI) score calculator."""

    age: int = Field(..., ge=18, le=120, description="Patient age in years")
    cancer_history: bool = Field(..., description="Active malignant neoplasm (treated within 6 months or palliative)")
    chronic_cardiopulmonary_disease: bool = Field(
        ..., description="History of chronic cardiopulmonary disease (heart failure or chronic lung disease)"
    )
    heart_rate: int = Field(..., ge=30, le=300, description="Heart rate in beats per minute")
    systolic_bp: int = Field(..., ge=50, le=300, description="Systolic blood pressure in mmHg")
    oxygen_saturation: float = Field(
        ..., ge=50.0, le=100.0, description="Arterial oxygen saturation percentage"
    )


class SpesiiCalculator(BaseCalculator[SpesiiInput]):
    """Simplified Pulmonary Embolism Severity Index (sPESI) calculator for risk-stratifying acute PE."""

    @property
    def name(self) -> str:
        return "spesi"

    @property
    def description(self) -> str:
        return (
            "Simplified Pulmonary Embolism Severity Index (sPESI) risk-stratifies patients "
            "with acute pulmonary embolism into low-risk (score 0) and high-risk (score >0) groups. "
            "Each of the 6 criteria contributes 1 point. Higher scores indicate greater 30-day mortality risk."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[SpesiiInput]:
        return SpesiiInput

    def _calculate_from_validated(self, validated_input: SpesiiInput) -> CalculatorResult:
        """Compute the sPESI score from validated input."""
        score = 0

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

        # Determine risk level
        risk_level = self._get_risk_level(score, validated_input=validated_input)

        return CalculatorResult(
            score=float(score),
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(self, score: float, *, validated_input: SpesiiInput | None = None) -> str:
        """Determine risk level based on sPESI score.

        sPESI: 0 = low risk, >=1 = high risk.
        """
        return "low" if score == 0 else "high"
