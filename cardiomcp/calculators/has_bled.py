"""HAS-BLED score calculator implementation."""

from typing import Any, Dict

from pydantic import Field

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType
from cardiomcp.core.registry import register_calculator


class HasBledInput(CalculatorInput):
    """Input model for HAS-BLED score calculator.

    Estimates risk of major bleeding for patients on anticoagulation
    to assess risk-benefit in atrial fibrillation care.
    All clinical risk factors are required.
    """

    hypertension: bool = Field(
        ...,
        description="History of hypertension (systolic BP >160 mmHg or treated hypertension)",
    )
    abnormal_renal_function: bool = Field(
        ...,
        description="Abnormal renal function (dialysis, transplant, or creatinine >200 µmol/L)",
    )
    abnormal_liver_function: bool = Field(
        ...,
        description="Abnormal liver function (cirrhosis or bilirubin >2× normal with transaminases >3× normal)",
    )
    stroke: bool = Field(
        ...,
        description="History of stroke",
    )
    bleeding_history: bool = Field(
        ...,
        description="Prior major bleeding",
    )
    labile_inr: bool = Field(
        ...,
        description="Unstable or high INR (time in therapeutic range <60%)",
    )
    elderly: bool = Field(
        ...,
        description="Elderly (age >65 years)",
    )
    drug_usage: bool = Field(
        ...,
        description="Concurrent use of antiplatelet agents or NSAIDs",
    )
    alcohol_usage: bool = Field(
        ...,
        description="Alcohol abuse (≥8 drinks per week)",
    )


@register_calculator("has_bled")
class HasBledCalculator(BaseCalculator[HasBledInput]):
    """HAS-BLED major bleeding risk calculator for patients on anticoagulation."""

    @property
    def name(self) -> str:
        return "has_bled"

    @property
    def description(self) -> str:
        return (
            "HAS-BLED score estimates the risk of major bleeding in patients with "
            "atrial fibrillation on anticoagulation. Score ranges from 0 to 9. "
            "Higher scores indicate higher bleeding risk."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[HasBledInput]:
        return HasBledInput

    def _calculate_from_validated(self, validated_input: HasBledInput) -> CalculatorResult:
        """Compute the HAS-BLED score from validated input."""
        score = 0.0

        # H: Hypertension (1 point)
        if validated_input.hypertension:
            score += 1

        # A: Abnormal renal function (1 point)
        if validated_input.abnormal_renal_function:
            score += 1

        # A: Abnormal liver function (1 point)
        if validated_input.abnormal_liver_function:
            score += 1

        # S: Stroke (1 point)
        if validated_input.stroke:
            score += 1

        # B: Bleeding history (1 point)
        if validated_input.bleeding_history:
            score += 1

        # L: Labile INR (1 point)
        if validated_input.labile_inr:
            score += 1

        # E: Elderly (age >65) (1 point)
        if validated_input.elderly:
            score += 1

        # D: Drug usage (antiplatelets/NSAIDs) (1 point)
        if validated_input.drug_usage:
            score += 1

        # L: Alcohol usage (1 point)
        if validated_input.alcohol_usage:
            score += 1

        # Determine risk level
        risk_level = self._get_risk_level(score)

        return CalculatorResult(
            score=score,
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    @staticmethod
    def _get_risk_level(score: float) -> str:
        """Determine bleeding risk level based on HAS-BLED score."""
        if score <= 1:
            return "low"
        elif score == 2:
            return "moderate"
        elif score <= 4:
            return "high"
        else:
            return "very_high"