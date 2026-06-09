"""HCM Risk-SCD calculator implementation.

Estimates the 5-year risk of sudden cardiac death in patients ≥16 years
of age with hypertrophic cardiomyopathy (HCM) after their initial evaluation.

Reference:
    Ojaha B, et al. A new algorithm for the prediction of sudden cardiac
    death in hypertrophic cardiomyopathy. Circulation. 2015;131:1232-1242.
"""

import math
from typing import Dict

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType

# Model coefficients from the published algorithm
_HCM_RISK_SCD_COEFFICIENTS: Dict[str, float] = {
    "max_wall_thickness": 0.15939858,
    "max_wall_thickness_sq": -0.00294271,
    "la_diameter": 0.0259082,
    "max_lvot_gradient": 0.00446131,
    "family_history_scd": 0.4583082,
    "nsvt": 0.82639195,
    "unexplained_syncope": 0.71650361,
    "age": -0.01799934,
}

# Baseline survival constant
_BASELINE_SURVIVAL = 0.998

# Maximum wall thickness cap used in the model
_MAX_WALL_THICKNESS_CAP = 35


class HcmRiskScdInput(CalculatorInput):
    """Input model for HCM Risk-SCD calculator.

    Valid for patients aged 16-115 years with hypertrophic cardiomyopathy.
    """

    age: int = Field(..., ge=16, le=115, description="Age at evaluation in years (16-115)")
    max_wall_thickness: float = Field(..., gt=0, description="Maximum wall thickness in mm")
    la_diameter: float = Field(..., gt=0, description="Left atrial diameter in mm")
    max_lvot_gradient: float = Field(..., ge=0, description="Maximal LVOT gradient in mmHg")
    family_history_scd: bool = Field(
        ...,
        description="Family history of SCD: >1 first-degree relative <40 years with SCD, "
                    "or SCD in any relative with confirmed HCM at any age"
    )
    nsvt: bool = Field(
        ...,
        description="Non-sustained ventricular tachycardia: ≥3 consecutive ventricular beats "
                    "at ≥120 bpm and <30s on Holter monitoring"
    )
    unexplained_syncope: bool = Field(
        ...,
        description="History of unexplained syncope at or prior to evaluation"
    )


class HcmRiskScdCalculator(BaseCalculator[HcmRiskScdInput]):
    """HCM Risk-SCD calculator for sudden cardiac death risk in hypertrophic cardiomyopathy.

    Estimates the 5-year risk of sudden cardiac death in patients ≥16 years
    of age with hypertrophic cardiomyopathy after their initial evaluation.
    """

    @property
    def name(self) -> str:
        return "hcm_risk_scd"

    @property
    def description(self) -> str:
        return (
            "HCM Risk-SCD estimates the 5-year risk of sudden cardiac death "
            "in patients aged 16-115 years with hypertrophic cardiomyopathy "
            "after their initial evaluation."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "percentage"

    def get_input_model(self) -> type[HcmRiskScdInput]:
        return HcmRiskScdInput

    def _calculate_from_validated(self, validated_input: HcmRiskScdInput) -> CalculatorResult:
        """Compute the HCM Risk-SCD 5-year risk from validated input."""
        # Cap max wall thickness at 35mm per the model specification
        mwt = min(validated_input.max_wall_thickness, _MAX_WALL_THICKNESS_CAP)

        # Calculate prognostic index
        c = _HCM_RISK_SCD_COEFFICIENTS
        prognostic_index = (
            c["max_wall_thickness"] * mwt
            + c["max_wall_thickness_sq"] * (mwt ** 2)
            + c["la_diameter"] * validated_input.la_diameter
            + c["max_lvot_gradient"] * validated_input.max_lvot_gradient
            + c["family_history_scd"] * int(validated_input.family_history_scd)
            + c["nsvt"] * int(validated_input.nsvt)
            + c["unexplained_syncope"] * int(validated_input.unexplained_syncope)
            + c["age"] * validated_input.age
        )

        # Calculate 5-year risk of SCD
        risk_scd_5yr = 1 - (_BASELINE_SURVIVAL ** math.exp(prognostic_index))
        risk_percentage = risk_scd_5yr * 100

        # Determine risk level
        risk_level = self._get_risk_level(risk_percentage, validated_input=validated_input)

        return CalculatorResult(
            score=round(risk_percentage, 2),
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(self, score: float, *, validated_input: HcmRiskScdInput | None = None) -> str:
        """Determine risk level based on 5-year SCD risk percentage.

        Risk categories:
        - Low risk (<4%): ICD generally not indicated
        - Intermediate risk (4-6%): ICD may be considered
        - High risk (≥6%): ICD should be considered
        """
        if score < 4.0:
            return "low"
        elif score < 6.0:
            return "intermediate"
        else:
            return "high"