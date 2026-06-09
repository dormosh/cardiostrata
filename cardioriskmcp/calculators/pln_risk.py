"""PLN R14del Risk Calculator implementation.

Estimates the 5-year risk of sustained ventricular arrhythmias in patients
without prior sustained VA who carry the pathogenic PLN (Phospholamban)
p.Arg14del founder variant.

Reference:
    Verstraelen TE, et al. Prediction of ventricular arrhythmia in
    phospholamban p.Arg14del mutation carriers–reaching the frontiers of
    individual risk prediction. Eur Heart J. 2021;42:2047-2059.
"""

import math
from typing import Any, Dict

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType

# Model coefficients from the published risk formula
_MODEL_COEFFS: Dict[str, float] = {
    "lvef": -0.0364,
    "twi": 0.0906,
    "low_amp_qrs": 0.615,
    "pvc_burden_log": 0.309,
    "intercept": 0.466,
    "baseline_survival": 0.965,
}


class PlnRiskInput(CalculatorInput):
    """Input model for PLN R14del Risk Calculator.

    Valid for patients ≥16 years without prior sustained VA who carry the
    pathogenic PLN p.Arg14del founder variant.
    """

    lvef: float = Field(
        ...,
        ge=10,
        le=90,
        description="Left ventricular ejection fraction in percentage (10-90%)",
    )
    twi_count: int = Field(
        ...,
        ge=0,
        le=12,
        description="Number of leads with T-wave inversions (anterior + inferior leads, 0-12)",
    )
    low_amplitude_qrs: bool = Field(
        ...,
        description="Low amplitude QRS on ECG",
    )
    pvc_burden: float = Field(
        ...,
        gt=0,
        description="24-hour PVC count on ambulatory monitoring (must be >0)",
    )


class PlnRiskCalculator(BaseCalculator[PlnRiskInput]):
    """PLN R14del Risk Calculator for sustained ventricular arrhythmia risk.

    Estimates the 5-year risk of sustained ventricular arrhythmias in patients
    without prior sustained VA who carry the pathogenic PLN p.Arg14del
    founder variant.
    """

    @property
    def name(self) -> str:
        return "pln_risk"

    @property
    def description(self) -> str:
        return (
            "PLN R14del Risk Calculator estimates the 5-year risk of sustained "
            "ventricular arrhythmias in patients without prior sustained VA "
            "who carry the pathogenic PLN p.Arg14del founder variant."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "percentage"

    def get_input_model(self) -> type[PlnRiskInput]:
        return PlnRiskInput

    def _calculate_from_validated(self, validated_input: PlnRiskInput) -> CalculatorResult:
        """Compute the PLN R14del 5-year VA risk from validated input."""
        c = _MODEL_COEFFS

        # Calculate prognostic index
        prognostic_index = (
            c["lvef"] * validated_input.lvef
            + c["twi"] * validated_input.twi_count
            + c["low_amp_qrs"] * int(validated_input.low_amplitude_qrs)
            + c["pvc_burden_log"] * math.log(validated_input.pvc_burden)
            + c["intercept"]
        )

        # Calculate 5-year risk of sustained VA
        risk_5yr = 1 - (c["baseline_survival"] ** math.exp(prognostic_index))
        risk_percentage = risk_5yr * 100

        # Determine risk level
        risk_level = self._get_risk_level(risk_percentage, validated_input=validated_input)

        return CalculatorResult(
            score=round(risk_percentage, 2),
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(self, score: float, *, validated_input: PlnRiskInput | None = None) -> str:
        """Determine risk level based on 5-year VA risk percentage.

        Risk categories based on clinical recommendations from the paper:
        - Low risk (<5%): ICD generally not indicated
        - Intermediate risk (5-15%): ICD may be considered
        - High risk (>15%): ICD should be considered with stronger recommendation
        """
        if score < 5.0:
            return "low"
        elif score <= 15.0:
            return "intermediate"
        else:
            return "high"