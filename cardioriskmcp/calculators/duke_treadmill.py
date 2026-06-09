"""Duke Treadmill Score calculator implementation."""

from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType


def _normalize_angina_index(v: Any) -> int:
    """Normalize angina index: must be 0, 1, or 2."""
    if isinstance(v, (int, float)):
        val = int(v)
        if val in (0, 1, 2):
            return val
    raise ValueError("Invalid Angina Index. Must be 0 (None), 1 (Non-limiting), or 2 (Limiting).")


class DukeTreadmillInput(CalculatorInput):
    """Input model for Duke Treadmill Score calculator."""

    exercise_time: float = Field(
        ..., ge=0, description="Exercise time on treadmill in minutes"
    )
    max_st_depression: float = Field(
        ..., ge=0, description="Maximum ST-segment depression during exercise in mm"
    )
    angina_index: Annotated[Literal[0, 1, 2], BeforeValidator(_normalize_angina_index)] = Field(
        ...,
        description="Angina index: 0 = None, 1 = Non-limiting, 2 = Limiting",
    )


class DukeTreadmillCalculator(BaseCalculator[DukeTreadmillInput]):
    """Duke Treadmill Score for diagnosing and prognosing suspected CAD based on treadmill exercise test."""

    @property
    def name(self) -> str:
        return "duke_treadmill"

    @property
    def description(self) -> str:
        return (
            "Duke Treadmill Score diagnoses and prognoses suspected coronary artery disease "
            "(CAD) based on the treadmill exercise test. Higher scores indicate lower risk. "
            "Score >= 5: Low Risk, -10 to 4: Moderate Risk, < -10: High Risk."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[DukeTreadmillInput]:
        return DukeTreadmillInput

    def _calculate_from_validated(self, validated_input: DukeTreadmillInput) -> CalculatorResult:
        """Compute the Duke Treadmill Score from validated input."""
        score = (
            validated_input.exercise_time
            - (5 * validated_input.max_st_depression)
            - (4 * validated_input.angina_index)
        )
        score = round(score, 1)

        risk_level = self._get_risk_level(score, validated_input=validated_input)

        return CalculatorResult(
            score=score,
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(self, score: float, *, validated_input: DukeTreadmillInput | None = None) -> str:
        """Determine risk level based on Duke Treadmill Score."""
        if score >= 5:
            return "low"
        elif score >= -10:
            return "moderate"
        else:
            return "high"