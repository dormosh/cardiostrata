"""SCORE2-OP (Systematic COronary Risk Evaluation 2 for Older Persons) risk calculator implementation.

ESC 2021 guidelines extension for cardiovascular risk assessment in adults
aged 70 years and older.
"""

from enum import StrEnum
import math
from typing import Any, Dict, Literal, Annotated, Optional
from pydantic import Field, BeforeValidator
from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
from cardiomcp.core.registry import register_calculator


# =========================================================
# SCORE2-OP MODEL COEFFICIENTS (for older persons ≥70 years)
# =========================================================

_SCORE2OP_COEFFICIENTS: Dict[str, Dict[str, Dict[str, float]]] = {
    "low": {
        "male": {
            "alpha_smoker": 0.38359,
            "alpha_chol": 0.43593,
            "alpha_sbp": 0.49321,
            "beta_age": 0.46819,
            "beta_age_smoker": -0.05459,
            "beta_age_chol": -0.06655,
            "beta_age_sbp": -0.08215,
            "beta_age_sbp2": -0.11487,
            "beta_sbp2": -0.13232,
            "baseline_survival": 0.9605,
            "beta_age_centered": 0.02621,
            "beta_age_squared": 0.03103,
        },
        "female": {
            "alpha_smoker": 0.53232,
            "alpha_chol": 0.56448,
            "alpha_sbp": 0.58892,
            "beta_age": 0.53273,
            "beta_age_smoker": -0.05825,
            "beta_age_chol": -0.07237,
            "beta_age_sbp": -0.08225,
            "beta_age_sbp2": -0.09785,
            "beta_sbp2": -0.09945,
            "baseline_survival": 0.9776,
            "beta_age_centered": 0.02621,
            "beta_age_squared": 0.03103,
        },
    },
    "moderate": {
        "male": {
            "alpha_smoker": 0.43770,
            "alpha_chol": 0.48458,
            "alpha_sbp": 0.53434,
            "beta_age": 0.50922,
            "beta_age_smoker": -0.05459,
            "beta_age_chol": -0.06655,
            "beta_age_sbp": -0.08215,
            "beta_age_sbp2": -0.11487,
            "beta_sbp2": -0.13232,
            "baseline_survival": 0.9465,
            "beta_age_centered": 0.02621,
            "beta_age_squared": 0.03103,
        },
        "female": {
            "alpha_smoker": 0.60474,
            "alpha_chol": 0.63332,
            "alpha_sbp": 0.65066,
            "beta_age": 0.59825,
            "beta_age_smoker": -0.05825,
            "beta_age_chol": -0.07237,
            "beta_age_sbp": -0.08225,
            "beta_age_sbp2": -0.09785,
            "beta_sbp2": -0.09945,
            "baseline_survival": 0.9707,
            "beta_age_centered": 0.02621,
            "beta_age_squared": 0.03103,
        },
    },
    "high": {
        "male": {
            "alpha_smoker": 0.49178,
            "alpha_chol": 0.53323,
            "alpha_sbp": 0.57547,
            "beta_age": 0.55025,
            "beta_age_smoker": -0.05459,
            "beta_age_chol": -0.06655,
            "beta_age_sbp": -0.08215,
            "beta_age_sbp2": -0.11487,
            "beta_sbp2": -0.13232,
            "baseline_survival": 0.9325,
            "beta_age_centered": 0.02621,
            "beta_age_squared": 0.03103,
        },
        "female": {
            "alpha_smoker": 0.67716,
            "alpha_chol": 0.70214,
            "alpha_sbp": 0.71239,
            "beta_age": 0.66377,
            "beta_age_smoker": -0.05825,
            "beta_age_chol": -0.07237,
            "beta_age_sbp": -0.08225,
            "beta_age_sbp2": -0.09785,
            "beta_sbp2": -0.09945,
            "baseline_survival": 0.9638,
            "beta_age_centered": 0.02621,
            "beta_age_squared": 0.03103,
        },
    },
    "very_high": {
        "male": {
            "alpha_smoker": 0.54586,
            "alpha_chol": 0.58188,
            "alpha_sbp": 0.61660,
            "beta_age": 0.59128,
            "beta_age_smoker": -0.05459,
            "beta_age_chol": -0.06655,
            "beta_age_sbp": -0.08215,
            "beta_age_sbp2": -0.11487,
            "beta_sbp2": -0.13232,
            "baseline_survival": 0.9185,
            "beta_age_centered": 0.02621,
            "beta_age_squared": 0.03103,
        },
        "female": {
            "alpha_smoker": 0.74960,
            "alpha_chol": 0.77096,
            "alpha_sbp": 0.77412,
            "beta_age": 0.72930,
            "beta_age_smoker": -0.05825,
            "beta_age_chol": -0.07237,
            "beta_age_sbp": -0.08225,
            "beta_age_sbp2": -0.09785,
            "beta_sbp2": -0.09945,
            "baseline_survival": 0.9569,
            "beta_age_centered": 0.02621,
            "beta_age_squared": 0.03103,
        },
    },
}


class RegionRiskOP(StrEnum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    VERY_HIGH = "very_high"


def _normalize_region_op(value: str | RegionRiskOP) -> RegionRiskOP:
    """Normalize incoming region values for SCORE2-OP."""
    if isinstance(value, RegionRiskOP):
        return value

    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    return RegionRiskOP(normalized)


class Score2OPInput(CalculatorInput):
    """Input model for SCORE2-OP risk calculator.

    Valid for ages 70 years and older. All clinical risk factors default to False
    (assume absent if not provided).
    """

    age: float = Field(..., ge=70, description="Patient age in years (70+)")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female)",
    )
    smoker: bool = Field(..., description="Current smoking status (True if current smoker)")
    systolic_bp: float = Field(..., ge=60, le=300, description="Systolic blood pressure in mmHg (60–300)")
    total_cholesterol: float = Field(..., ge=1.0, le=20.0, description="Total cholesterol in mmol/L (1.0–20.0)")
    hdl_cholesterol: Optional[float] = Field(None, ge=0.1, le=5.0, description="HDL cholesterol in mmol/L (0.1–5.0). If provided, non-HDL cholesterol will be calculated.")
    region_risk_level: Annotated[
        RegionRiskOP,
        BeforeValidator(_normalize_region_op),
    ] = Field(
        ...,
        description=(
            "Geographical risk region for recalibration.\n\n"
            "Allowed values:\n"
            "- low\n"
            "- moderate\n"
            "- high\n"
            "- very_high\n"
        ),
        examples=["low", "moderate", "high", "very_high"],
    )


@register_calculator("score2_op")
class SCORE2OPCalculator(BaseCalculator[Score2OPInput]):
    """SCORE2-OP cardiovascular risk calculator for older persons (≥70 years).

    Estimates 10-year risk of fatal and non-fatal cardiovascular events for
    adults aged 70 years and older based on sex, age, smoking, blood pressure,
    and cholesterol levels, with region-specific recalibration.
    """

    @property
    def name(self) -> str:
        return "score2_op"

    @property
    def description(self) -> str:
        return (
            "SCORE2-OP (Systematic COronary Risk Evaluation 2 for Older Persons) "
            "estimates 10-year cardiovascular risk per ESC 2021 guidelines. Valid for "
            "ages 70 and older. Returns risk as a percentage and probability. Requires "
            "a geographical region risk category (low, moderate, high, very_high) for "
            "recalibration."
        )

    def get_input_model(self) -> type[Score2OPInput]:
        return Score2OPInput

    def _calculate_from_validated(
        self, validated_input: Score2OPInput
    ) -> CalculatorResult:
        """Compute the SCORE2-OP risk from validated input."""
        sex = validated_input.sex
        region = validated_input.region_risk_level
        coeffs = _SCORE2OP_COEFFICIENTS[region][sex]

        # Non-HDL cholesterol calculation
        hdl = validated_input.hdl_cholesterol
        non_hdl_cholesterol = validated_input.total_cholesterol
        if hdl is not None:
            non_hdl_cholesterol = validated_input.total_cholesterol - hdl

        # Centered variables
        age_c = (validated_input.age - 60) / 5
        sbp_c = (validated_input.systolic_bp - 120) / 20
        chol_c = (non_hdl_cholesterol - 3.5) / 1.0

        # Smoking contribution
        smoke = 1 if validated_input.smoker else 0
        if smoke == 1:
            lp_smoker = coeffs["alpha_smoker"] + (coeffs["beta_age_smoker"] * age_c)
            total_risk_lp = lp_smoker
        else:
            total_risk_lp = 0.0

        # Cholesterol contribution
        lp_chol = (coeffs["alpha_chol"] + (coeffs["beta_age_chol"] * age_c)) * chol_c
        total_risk_lp += lp_chol

        # SBP contribution
        lp_sbp = (coeffs["alpha_sbp"] + (coeffs["beta_age_sbp"] * age_c)) * sbp_c
        total_risk_lp += lp_sbp

        # Baseline survival
        base_survival = coeffs["baseline_survival"]

        # Risk calculation
        risk_score = 1 - (base_survival ** math.exp(total_risk_lp))
        risk_percent = risk_score * 100

        # Determine risk category
        if risk_percent < 7.5:
            risk_category = "Low-to-Moderate Risk"
        elif risk_percent < 15:
            risk_category = "High Risk"
        else:
            risk_category = "Very High Risk"

        return CalculatorResult(
            score=round(risk_percent, 2),
            risk_level=risk_category,
            metadata={
                "risk_probability": round(risk_score, 6),
                "risk_percent": round(risk_percent, 2),
                "linear_predictor": round(total_risk_lp, 6),
                "age": validated_input.age,
                "sex": validated_input.sex,
                "smoker": validated_input.smoker,
                "systolic_bp": validated_input.systolic_bp,
                "total_cholesterol": validated_input.total_cholesterol,
                "hdl_cholesterol": validated_input.hdl_cholesterol,
                "non_hdl_cholesterol": round(non_hdl_cholesterol, 2),
                "region_risk_level": validated_input.region_risk_level,
            },
        )