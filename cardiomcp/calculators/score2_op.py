"""SCORE2-OP (Systematic COronary Risk Evaluation 2 for Older Persons) risk calculator implementation.

ESC 2021 guidelines extension for cardiovascular risk assessment in adults
aged 70 years and older.

Formula:
    10-year risk = 1 - (baseline_survival) ^ exp(x - MLP)

    Calibrated 10-year risk, % = [1 - exp(-exp(scale1 + scale2 * ln(-ln(1 - risk))))] * 100

where x = Σ[β * (transformed variables)] including interaction terms.
"""

from enum import StrEnum
import math
from typing import Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType, normalize_sex
from cardiomcp.core.registry import register_calculator


# =========================================================
# SCORE2-OP MODEL COEFFICIENTS (sex-specific)
# =========================================================
# Reference: ESC 2021 SCORE2-OP
#
# Risk Factor              Transformation       Male       Female
# Age                      cage = age - 73      0.0634     0.0789
# Diabetes                 yes=1, no=0          0.4245     0.6010
# Smoking                  current=1, other=0   0.3524     0.4921
# SBP                      csbp = sbp - 150     0.0094     0.0102
# Total cholesterol        ctchol = tchol - 6   0.0850     0.0605
# HDL cholesterol          chdl = hdl - 1.4    -0.3564    -0.3040
# Diabetes*age interaction diabetes*cage       -0.0174    -0.0107
# Smoking*age interaction  smoking*cage        -0.0247    -0.0255
# SBP*age interaction      csbp*cage           -0.0005    -0.0004
# Total chol*age interaction ctchol*cage       0.0073     -0.0009
# HDL chol*age interaction chdl*cage           0.0091     0.0154
# Baseline survival                    0.7576     0.8082
# Mean linear predictor (MLP)          0.0929     0.2290
# =========================================================

_MODEL_COEFFICIENTS: Dict[str, Dict[str, float]] = {
    "male": {
        "age": 0.0634,
        "diabetes": 0.4245,
        "smoking": 0.3524,
        "sbp": 0.0094,
        "tchol": 0.0850,
        "hdl": -0.3564,
        "diabetes_age": -0.0174,
        "smoking_age": -0.0247,
        "sbp_age": -0.0005,
        "tchol_age": 0.0073,
        "hdl_age": 0.0091,
        "baseline_survival": 0.7576,
        "mlp": 0.0929,
    },
    "female": {
        "age": 0.0789,
        "diabetes": 0.6010,
        "smoking": 0.4921,
        "sbp": 0.0102,
        "tchol": 0.0605,
        "hdl": -0.3040,
        "diabetes_age": -0.0107,
        "smoking_age": -0.0255,
        "sbp_age": -0.0004,
        "tchol_age": -0.0009,
        "hdl_age": 0.0154,
        "baseline_survival": 0.8082,
        "mlp": 0.2290,
    },
}

# =========================================================
# CALIBRATION SCALES (region + sex specific)
# =========================================================
#           Scale 1   Scale 2    Scale 1   Scale 2
# Low       -0.34     1.19       -0.52     1.01
# Moderate   0.01     1.25       -0.10     1.10
# High       0.08     1.15        0.38     1.09
# Very high  0.05     0.70        0.38     0.69
# =========================================================

_REGION_CALIBRATION: Dict[str, Dict[str, Dict[str, float]]] = {
    "low": {
        "male": {"scale1": -0.34, "scale2": 1.19},
        "female": {"scale1": -0.52, "scale2": 1.01},
    },
    "moderate": {
        "male": {"scale1": 0.01, "scale2": 1.25},
        "female": {"scale1": -0.10, "scale2": 1.10},
    },
    "high": {
        "male": {"scale1": 0.08, "scale2": 1.15},
        "female": {"scale1": 0.38, "scale2": 1.09},
    },
    "very_high": {
        "male": {"scale1": 0.05, "scale2": 0.70},
        "female": {"scale1": 0.38, "scale2": 0.69},
    },
}


# =========================================================
# Region risk level enum
# =========================================================

class RegionRisk(StrEnum):
    """European region cardiovascular risk category for SCORE2-OP."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    VERY_HIGH = "very_high"


def _normalize_region(value: str | RegionRisk) -> RegionRisk:
    """
    Normalize incoming region values.

    Examples:
    - "LOW" -> RegionRisk.LOW
    - "very high" -> RegionRisk.VERY_HIGH
    - "very-high" -> RegionRisk.VERY_HIGH
    """
    if isinstance(value, RegionRisk):
        return value

    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    return RegionRisk(normalized)


# =========================================================
# Input model
# =========================================================

class Score2OPInput(CalculatorInput):
    """Input model for SCORE2-OP risk calculator.

    Valid for ages 70 years and older. All clinical risk factors are required
    per the SCORE2-OP reference formula.
    """

    age: float = Field(..., ge=70, le=100, description="Patient age in years (70–100)")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female)",
    )
    diabetes: bool = Field(..., description="Diabetes status (True if diabetic, False otherwise)")
    smoking: bool = Field(..., description="Current smoking status (True if current smoker, False otherwise)")
    sbp: float = Field(
        ..., ge=60, le=300,
        description="Systolic blood pressure in mmHg (60–300)",
    )
    total_cholesterol: float = Field(
        ..., ge=1.0, le=12.0,
        description="Total cholesterol in mmol/L (1.0–12.0)",
    )
    hdl_cholesterol: float = Field(
        ..., ge=0.1, le=5.0,
        description="HDL cholesterol in mmol/L (0.1–5.0)",
    )
    region: Annotated[
        RegionRisk,
        BeforeValidator(_normalize_region),
    ] = Field(
        ...,
        description=(
            "European region cardiovascular risk category used for recalibration.\n\n"
            "Allowed values:\n"
            "- low\n"
            "- moderate\n"
            "- high\n"
            "- very_high\n\n"
            "Low risk countries: Belgium, Denmark, France, Israel, "
            "Luxembourg, Netherlands, Norway, Spain, Switzerland, "
            "United Kingdom.\n\n"
            "Moderate risk countries: Austria, Cyprus, Finland, Germany, "
            "Greece, Iceland, Ireland, Italy, Malta, Portugal, "
            "San Marino, Slovenia, Sweden.\n\n"
            "High risk countries: Albania, Bosnia and Herzegovina, "
            "Croatia, Czechia, Estonia, Hungary, Kazakhstan, Poland, "
            "Slovakia, Turkey.\n\n"
            "Very high risk countries: Algeria, Armenia, Azerbaijan, "
            "Belarus, Bulgaria, Egypt, Georgia, Kyrgyzstan, Latvia, "
            "Lebanon, Libya, Lithuania, Montenegro, Morocco, "
            "North Macedonia, Republic of Moldova, Romania, "
            "Russian Federation, Serbia, Syrian Arab Republic, "
            "Tunisia, Ukraine, Uzbekistan."
        ),
        examples=["low", "moderate", "high", "very_high"],
    )


# =========================================================
# Calculator
# =========================================================

@register_calculator("score2_op")
class SCORE2OPCalculator(BaseCalculator[Score2OPInput]):
    """SCORE2-OP cardiovascular risk calculator for older persons (≥70 years).

    Estimates 10-year risk of fatal and non-fatal cardiovascular events for
    adults aged 70 years and older based on sex, age, diabetes, smoking,
    blood pressure, and cholesterol levels, with region-specific recalibration.

    """

    @property
    def name(self) -> str:
        return "score2_op"

    @property
    def description(self) -> str:
        return (
            "SCORE2-OP (Systematic COronary Risk Evaluation 2 for Older Persons) "
            "estimates 10-year cardiovascular risk per ESC 2021 guidelines. Valid for "
            "ages 70 and older."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "percentage"

    def get_input_model(self) -> type[Score2OPInput]:
        return Score2OPInput

    def _calculate_from_validated(
        self, validated_input: Score2OPInput
    ) -> CalculatorResult:
        """Compute the SCORE2-OP risk from validated input.

        Steps:
        1. Compute centered variables (cage, csbp, ctchol, chdl)
        2. Compute linear predictor x = Σ[β * transformed]
        3. Compute uncalibrated 10-year risk = 1 - baseline_survival ^ exp(x - MLP)
        4. Apply region/sex calibration scales
        """
        sex = validated_input.sex
        region = validated_input.region
        c = _MODEL_COEFFICIENTS[sex]

        # --- Step 1: Centered variables ---
        cage = validated_input.age - 73
        csbp = validated_input.sbp - 150
        ctchol = validated_input.total_cholesterol - 6
        chdl = validated_input.hdl_cholesterol - 1.4

        diabetes = 1 if validated_input.diabetes else 0
        smoking = 1 if validated_input.smoking else 0

        # --- Step 2: Linear predictor ---
        lp = (
            c["age"] * cage
            + c["diabetes"] * diabetes
            + c["smoking"] * smoking
            + c["sbp"] * csbp
            + c["tchol"] * ctchol
            + c["hdl"] * chdl
            + c["diabetes_age"] * diabetes * cage
            + c["smoking_age"] * smoking * cage
            + c["sbp_age"] * csbp * cage
            + c["tchol_age"] * ctchol * cage
            + c["hdl_age"] * chdl * cage
        )

        # --- Step 3: Uncalibrated risk ---
        baseline_survival = c["baseline_survival"]
        mlp = c["mlp"]
        uncalibrated_risk = 1.0 - (baseline_survival ** math.exp(lp - mlp))

        # --- Step 4: Calibration ---
        scales = _REGION_CALIBRATION[region][sex]
        scale1 = scales["scale1"]
        scale2 = scales["scale2"]

        recalibrated_lp = scale1 + scale2 * math.log(-math.log(1.0 - uncalibrated_risk))
        calibrated_risk_percent = (1.0 - math.exp(-math.exp(recalibrated_lp))) * 100.0

        # Clamp to [0, 100]
        calibrated_risk_percent = max(0.0, min(100.0, calibrated_risk_percent))
        risk_level = self._get_risk_level(calibrated_risk_percent)

        # --- Risk category ---
        if calibrated_risk_percent < 7.5:
            risk_category = "low to moderate"
        elif calibrated_risk_percent < 15.0:
            risk_category = "high"
        else:
            risk_category = "very high"

        return CalculatorResult(
            score=round(calibrated_risk_percent, 2),
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    @staticmethod
    def _get_risk_level(
        risk_percent: float,
    ) -> str:
        """Determine risk level based on patient age and SCORE2-OP risk percentage.

        Risk categories per ESC 2021 guidelines:
        Patients >= 70 years old:
        - Low-moderate risk: <7.5%
        - High risk: 7.5% to <15%
        - Very High risk: ≥15%
        """
        if risk_percent >= 15.0:
            return "very high"
        elif risk_percent >= 7.5:
            return "high"
        else:
            return "low to moderate"