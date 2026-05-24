"""CHA2DS2-VASc score calculator implementation."""

from typing import Any, Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
from cardiomcp.core.registry import register_calculator


class Cha2ds2VascInput(CalculatorInput):
    """Input model for CHA2DS2-VASc score calculator.

    All clinical risk factors default to False (assume absent if not provided).
    Age and sex are required as they are fundamental to the calculation.
    """

    age: int = Field(..., ge=18, le=120, description="Patient age in years")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
    congestive_heart_failure: bool = Field(default=False,
        description="History of congestive heart failure or left ventricular dysfunction",
    )
    hypertension: bool = Field(default=False,
        description="History of hypertension (systolic BP >160 mmHg or treated hypertension)",
    )
    diabetes: bool = Field(default=False,
        description="History of diabetes mellitus",
    )
    stroke_tia_thromboembolism: bool = Field(default=False,
        description="History of stroke, TIA, or thromboembolism",
    )
    vascular_disease: bool = Field(default=False,
        description="History of prior myocardial infarction, peripheral artery disease, or aortic plaque",
    )


@register_calculator("cha2ds2_vasc")
class Cha2ds2VascCalculator(BaseCalculator[Cha2ds2VascInput]):
    """CHA2DS2-VASc stroke risk calculator for non-valvular atrial fibrillation."""

    @property
    def name(self) -> str:
        return "cha2ds2_vasc"

    @property
    def description(self) -> str:
        return (
            "CHA2DS2-VASc score calculates stroke risk in patients with "
            "non-valvular atrial fibrillation. Score ranges from 0 to 9. "
            "Higher scores indicate higher stroke risk."
        )

    def get_input_model(self) -> type[Cha2ds2VascInput]:
        return Cha2ds2VascInput

    def _calculate_from_validated(self, validated_input: Cha2ds2VascInput) -> CalculatorResult:
        """Compute the CHA2DS2-VASc score from validated input."""
        score = 0.0
        details: Dict[str, Any] = {}

        # C: Congestive heart failure (1 point)
        if validated_input.congestive_heart_failure:
            score += 1
            details["congestive_heart_failure"] = 1

        # H: Hypertension (1 point)
        if validated_input.hypertension:
            score += 1
            details["hypertension"] = 1

        # A2: Age >= 75 (2 points)
        age_points = 0
        if validated_input.age >= 75:
            age_points = 2
        # A: Age 65-74 (1 point)
        elif validated_input.age >= 65:
            age_points = 1
        details["age"] = age_points
        score += age_points

        # D: Diabetes (1 point)
        if validated_input.diabetes:
            score += 1
            details["diabetes"] = 1

        # S2: Stroke/TIA/TE (2 points)
        if validated_input.stroke_tia_thromboembolism:
            score += 2
            details["stroke_tia_thromboembolism"] = 2

        # V: Vascular disease (1 point)
        if validated_input.vascular_disease:
            score += 1
            details["vascular_disease"] = 1

        # Sc: Sex category female (1 point)
        if validated_input.sex == "female":
            score += 1
            details["sex_category"] = 1

        # Determine risk level and recommendation
        risk_level, recommendation = self._get_risk_level(score, validated_input.sex)  # type: ignore[arg-type]

        return CalculatorResult(
            score=score,
            risk_level=risk_level,
            metadata={
                "details": details,
                "age": validated_input.age,
                "sex": validated_input.sex,
                "recommendation": recommendation,
            },
        )

    @staticmethod
    def _get_risk_level(score: float, sex: Literal["male", "female"]) -> tuple[str, str]:
        """Determine risk level and clinical recommendation based on score and sex."""
        if sex == "male":
            if score == 0:
                return "low", "No anticoagulation recommended"
            elif score == 1:
                return "moderate", "Anticoagulation may be considered"
            else:
                return "high", "Anticoagulation recommended"
        else:  # female
            if score <= 1:
                return "low", "No anticoagulation recommended"
            elif score == 2:
                return "moderate", "Anticoagulation may be considered"
            else:
                return "high", "Anticoagulation recommended"