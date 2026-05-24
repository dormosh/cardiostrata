"""Framingham Risk Score (Hard Coronary Heart Disease) calculator implementation.

Uses the direct log-linear regression formula with β coefficients.
Reference: D'Agostino et al. Circulation 2008;117:743-753
"""

import math
from typing import Any, Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
from cardiomcp.core.registry import register_calculator


# =========================================================
# FRAMINGHAM HARD CHD MODEL COEFFICIENTS
# =========================================================
# β coefficients for the log-linear regression model.
#
# Men:
#   L = β·ln(Age) + β·ln(TC) + β·ln(HDL) + β·ln(SBP) + β·BP_treated
#       + β·Smoker + β·ln(Age)×ln(TC) + β·ln(Age)×Smoker
#       + β·ln(Age)×ln(Age) + intercept
#   P = 1 - 0.9402 ** exp(L)
#
# Women:
#   L = β·ln(Age) + β·ln(TC) + β·ln(HDL) + β·ln(SBP) + β·BP_treated
#       + β·Smoker + β·ln(Age)×ln(TC) + β·ln(Age)×Smoker + intercept
#   P = 1 - 0.98767 ** exp(L)
#
# Note: For the ln(Age)×Smoker interaction:
#   Men:   if age > 70, use ln(70) × Smoker
#   Women: if age > 78, use ln(78) × Smoker

_FRAMINGHAM_COEFFICIENTS: Dict[str, Dict[str, float]] = {
    "male": {
        "ln_age": 52.00961,
        "ln_tc": 20.014077,
        "ln_hdl": -0.905964,
        "ln_sbp": 1.305784,
        "bp_treated": 0.241549,
        "smoker": 12.096316,
        "ln_age_ln_tc": -4.605038,
        "ln_age_smoker": -2.84367,
        "ln_age_ln_age": -2.93323,
        "intercept": -172.300168,
        "baseline_survival": 0.9402,
    },
    "female": {
        "ln_age": 31.764001,
        "ln_tc": 22.465206,
        "ln_hdl": -1.187731,
        "ln_sbp": 2.552905,
        "bp_treated": 0.420251,
        "smoker": 13.07543,
        "ln_age_ln_tc": -5.060998,
        "ln_age_smoker": -2.996945,
        "intercept": -146.5933061,
        "baseline_survival": 0.98767,
    },
}

# Age caps for the ln(Age) × Smoker interaction
_SMOKER_AGE_CAP: Dict[str, int] = {
    "male": 70,
    "female": 78,
}


# =========================================================
# FRAMINGHAM HARD CHD INPUT MODEL
# =========================================================

class FraminghamHardCHDInput(CalculatorInput):
    """Input model for Framingham Hard CHD score calculator.

    Validated for ages 20-79.
    """

    age: int = Field(..., ge=20, le=79, description="Patient age in years")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
    smoker: bool = Field(..., description="Current smoking status")
    total_cholesterol: float = Field(..., ge=100, le=500, description="Total cholesterol in mg/dL")
    hdl_cholesterol: float = Field(..., ge=1, le=150, description="HDL cholesterol in mg/dL")
    systolic_bp: float = Field(..., ge=70, le=250, description="Systolic blood pressure in mmHg")
    bp_medication: bool = Field(..., description="Whether the patient is on blood pressure medication")


# =========================================================
# FRAMINGHAM HARD CHD CALCULATOR
# =========================================================

@register_calculator("framingham_hard_chd")
class FraminghamHardCHDCalculator(BaseCalculator[FraminghamHardCHDInput]):
    """Framingham Risk Score for hard coronary heart disease.

    Uses the direct log-linear regression formula with β coefficients
    to estimate 10-year risk of hard coronary heart disease events.
    """

    @property
    def name(self) -> str:
        return "framingham_hard_chd"

    @property
    def description(self) -> str:
        return (
            "Framingham Risk Score calculates the 10-year risk of hard coronary heart disease "
            "using a log-linear regression model. Validated for ages 20-79."
        )

    def get_input_model(self) -> type[FraminghamHardCHDInput]:
        return FraminghamHardCHDInput

    def _calculate_from_validated(
        self, validated_input: FraminghamHardCHDInput
    ) -> CalculatorResult:
        """Compute the Framingham Hard CHD 10-year risk from validated input."""
        sex = validated_input.sex
        c = _FRAMINGHAM_COEFFICIENTS[sex]

        age = validated_input.age
        total_cholesterol = validated_input.total_cholesterol
        hdl_cholesterol = validated_input.hdl_cholesterol
        systolic_bp = validated_input.systolic_bp
        bp_treated = 1 if validated_input.bp_medication else 0
        smoker = 1 if validated_input.smoker else 0

        # Log-transformed variables
        ln_age = math.log(age)
        ln_tc = math.log(total_cholesterol)
        ln_hdl = math.log(hdl_cholesterol)
        ln_sbp = math.log(systolic_bp)

        # Age-capped ln(Age) for smoker interaction
        age_cap = _SMOKER_AGE_CAP[sex]
        ln_age_for_smoker = math.log(min(age, age_cap)) if smoker else ln_age

        # Build linear predictor L
        L = (
            c["ln_age"] * ln_age
            + c["ln_tc"] * ln_tc
            + c["ln_hdl"] * ln_hdl
            + c["ln_sbp"] * ln_sbp
            + c["bp_treated"] * bp_treated
            + c["smoker"] * smoker
            + c["ln_age_ln_tc"] * ln_age * ln_tc
            + c["ln_age_smoker"] * ln_age_for_smoker * smoker
            + c["intercept"]
        )

        # Add ln(Age)×ln(Age) term for men only
        if sex == "male":
            L += c["ln_age_ln_age"] * ln_age * ln_age

        # Compute 10-year risk probability
        # P = 1 - baseline_survival ** exp(L)
        baseline_survival = c["baseline_survival"]
        risk_probability = 1.0 - baseline_survival ** math.exp(L)

        # Clamp to [0, 1] to guard against numerical edge cases
        risk_probability = max(0.0, min(1.0, risk_probability))
        risk_percent = risk_probability * 100.0

        # Determine risk level
        risk_level = self._get_risk_level(risk_percent)

        return CalculatorResult(
            score=round(risk_percent, 2),
            risk_level=risk_level,
            metadata={
                "risk_percent": round(risk_percent, 2),
                "risk_probability": round(risk_probability, 6),
                "linear_predictor": round(L, 6),
                "age": age,
                "sex": sex,
                "smoker": validated_input.smoker,
                "total_cholesterol": total_cholesterol,
                "hdl_cholesterol": hdl_cholesterol,
                "systolic_bp": systolic_bp,
                "bp_medication": validated_input.bp_medication,
            },
        )

    @staticmethod
    def _get_risk_level(risk_percent: float) -> str:
        """Determine risk level based on Framingham 10-year hard CHD risk percentage inaccordance with the NCEP ATP III guidelines.

        Thresholds:
            - Low: < 10%
            - Moderate: 10-20%
            - High: >= 20%
        """
        if risk_percent >= 20.0:
            return "high"
        elif risk_percent >= 10.0:
            return "moderate"
        else:
            return "low"