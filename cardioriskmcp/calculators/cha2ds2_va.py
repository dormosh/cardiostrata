"""CHA2DS2-VA score calculator implementation."""

from typing import Any, Dict

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType


class Cha2ds2VaInput(CalculatorInput):
    """Input model for CHA2DS2-VA score calculator.

    CHA2DS2-VA is the sex-neutral version of CHA2DS2-VASc endorsed by the
    2024 ESC guidelines for the management of atrial fibrillation.
    """

    age: int = Field(..., ge=18, le=120, description="Patient age in years")
    congestive_heart_failure: bool = Field(...,
        description="History of congestive heart failure or left ventricular dysfunction",
    )
    hypertension: bool = Field(...,
        description="History of hypertension (systolic BP >160 mmHg or treated hypertension)",
    )
    diabetes: bool = Field(...,
        description="History of diabetes mellitus",
    )
    stroke_tia_thromboembolism: bool = Field(...,
        description="History of stroke, TIA, or thromboembolism",
    )
    vascular_disease: bool = Field(...,
        description="History of prior myocardial infarction, peripheral artery disease, or aortic plaque",
    )


class Cha2ds2VaCalculator(BaseCalculator[Cha2ds2VaInput]):
    """CHA2DS2-VA stroke risk calculator for non-valvular atrial fibrillation.

    Sex-neutral version of CHA2DS2-VASc endorsed by the 2024 ESC AF guidelines.
    Unifies anticoagulation thresholds across sexes: no anticoagulation for
    score 0, consider for score 1, start for scores >= 2.
    """

    @property
    def name(self) -> str:
        return "cha2ds2_va"

    @property
    def description(self) -> str:
        return (
            "CHA2DS2-VA score calculates stroke risk in patients with "
            "non-valvular atrial fibrillation. Sex-neutral version of "
            "CHA2DS2-VASc endorsed by 2024 ESC AF guidelines. Score ranges "
            "from 0 to 8. Unified thresholds: 0 (no anticoagulation), "
            "1 (consider anticoagulation), >= 2 (start anticoagulation)."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[Cha2ds2VaInput]:
        return Cha2ds2VaInput

    def _calculate_from_validated(self, validated_input: Cha2ds2VaInput) -> CalculatorResult:
        """Compute the CHA2DS2-VA score from validated input."""
        score = 0.0

        # C: Congestive heart failure (1 point)
        if validated_input.congestive_heart_failure:
            score += 1

        # H: Hypertension (1 point)
        if validated_input.hypertension:
            score += 1

        # A2: Age >= 75 (2 points)
        age_points = 0
        if validated_input.age >= 75:
            age_points = 2
        # A: Age 65-74 (1 point)
        elif validated_input.age >= 65:
            age_points = 1

        score += age_points

        # D: Diabetes (1 point)
        if validated_input.diabetes:
            score += 1

        # S2: Stroke/TIA/TE (2 points)
        if validated_input.stroke_tia_thromboembolism:
            score += 2

        # V: Vascular disease (1 point)
        if validated_input.vascular_disease:
            score += 1

        # Determine risk level and recommendation
        risk_level = self._get_risk_level(score)

        return CalculatorResult(
            score=score,
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(
        self, score: float, *, validated_input: Cha2ds2VaInput | None = None
    ) -> str:
        """Determine risk level based on score (sex-neutral thresholds)."""
        if score == 0:
            return "low"
        elif score == 1:
            return "moderate"
        else:
            return "high"
