"""Pulmonary Embolism Severity Index (PESI) calculator implementation."""

from typing import Annotated, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType, normalize_sex

# PESI point coefficients
_PESI_COEFFS = {
    "male": 10,
    "cancer_history": 30,
    "heart_failure_history": 10,
    "chronic_lung_disease": 10,
    "heart_rate_ge_110": 20,
    "systolic_bp_lt_100": 30,
    "respiratory_rate_ge_30": 20,
    "temperature_lt_36": 20,
    "altered_mental_status": 60,
    "oxygen_saturation_lt_90": 20,
}

# PESI risk class thresholds and labels
_PESI_RISK_CLASSES = [
    (65, "Class I (Very Low Risk)"),
    (85, "Class II (Low Risk)"),
    (105, "Class III (Moderate Risk)"),
    (125, "Class IV (High Risk)"),
]

_PESI_RISK_LEVEL_MAP = {
    "Class I (Very Low Risk)": "very_low",
    "Class II (Low Risk)": "low",
    "Class III (Moderate Risk)": "moderate",
    "Class IV (High Risk)": "high",
    "Class V (Very High Risk)": "very_high",
}


class PesiInput(CalculatorInput):
    """Input model for Pulmonary Embolism Severity Index (PESI) score calculator."""

    age: int = Field(..., ge=18, le=120, description="Patient age in years")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
    cancer_history: bool = Field(..., description="Active malignant neoplasm (treated within 6 months or palliative)")
    heart_failure_history: bool = Field(
        ..., description="History of heart failure (clinical or radiographic evidence)"
    )
    chronic_lung_disease: bool = Field(
        ..., description="History of chronic lung disease (e.g., COPD, cystic fibrosis)"
    )
    heart_rate: int = Field(..., ge=30, le=300, description="Heart rate in beats per minute")
    systolic_bp: int = Field(..., ge=50, le=300, description="Systolic blood pressure in mmHg")
    respiratory_rate: int = Field(..., ge=5, le=100, description="Respiratory rate in breaths per minute")
    temperature: float = Field(..., ge=30.0, le=45.0, description="Body temperature in degrees Celsius")
    altered_mental_status: bool = Field(..., description="Altered mental status compared to baseline")
    oxygen_saturation: float = Field(
        ..., ge=50.0, le=100.0, description="Arterial oxygen saturation percentage"
    )


class PesiCalculator(BaseCalculator[PesiInput]):
    """Pulmonary Embolism Severity Index (PESI) calculator for risk-stratifying acute PE."""

    @property
    def name(self) -> str:
        return "pesi"

    @property
    def description(self) -> str:
        return (
            "Pulmonary Embolism Severity Index (PESI) risk-stratifies patients with "
            "acute pulmonary embolism into five classes. Higher scores indicate greater "
            "30-day mortality risk. Score ranges from 0 to 220."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[PesiInput]:
        return PesiInput

    def _calculate_from_validated(self, validated_input: PesiInput) -> CalculatorResult:
        """Compute the PESI score from validated input."""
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

        # Respiratory rate >= 30: +20
        if validated_input.respiratory_rate >= 30:
            score += _PESI_COEFFS["respiratory_rate_ge_30"]

        # Temperature < 36.0: +20
        if validated_input.temperature < 36.0:
            score += _PESI_COEFFS["temperature_lt_36"]

        # Altered mental status: +60
        if validated_input.altered_mental_status:
            score += _PESI_COEFFS["altered_mental_status"]

        # Oxygen saturation < 90: +20
        if validated_input.oxygen_saturation < 90:
            score += _PESI_COEFFS["oxygen_saturation_lt_90"]

        risk_class = self._get_risk_class(score)
        risk_level = _PESI_RISK_LEVEL_MAP[risk_class]

        return CalculatorResult(
            score=score,
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(self, score: float, *, validated_input: PesiInput | None = None) -> str:
        """Determine risk level based on PESI score via risk class mapping."""
        risk_class = self._get_risk_class(score)
        return _PESI_RISK_LEVEL_MAP[risk_class]

    @staticmethod
    def _get_risk_class(score: float) -> str:
        """Determine PESI risk class based on score."""
        for threshold, class_name in _PESI_RISK_CLASSES:
            if score <= threshold:
                return class_name
        return "Class V (Very High Risk)"
