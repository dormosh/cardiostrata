"""SCORE2 (Systematic COronary Risk Evaluation 2) risk calculator implementation.

ESC 2021 guidelines for coronary heart disease risk assessment in adults
aged 40-69 years.
"""

from enum import StrEnum
import math
from typing import Any, Dict, Literal, Annotated
from pydantic import Field, BeforeValidator
from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType, normalize_sex
from cardiomcp.core.registry import register_calculator



# =========================================================
# SCORE2 MODEL COEFFICIENTS (ESC 2021)
# =========================================================

_MODEL_COEFFICIENTS: Dict[str, Dict[str, float]] = {
    "male": {
        "age": 0.3742,
        "smoking": 0.6012,
        "sbp": 0.2777,
        "tchol": 0.1458,
        "hdl": -0.2698,
        "age_smoking": -0.0755,
        "age_sbp": -0.0255,
        "age_tchol": -0.0281,
        "age_hdl": 0.0426,
        "baseline_survival": 0.9605,
    },
    "female": {
        "age": 0.4648,
        "smoking": 0.7744,
        "sbp": 0.3131,
        "tchol": 0.1002,
        "hdl": -0.2606,
        "age_smoking": -0.1088,
        "age_sbp": -0.0277,
        "age_tchol": -0.0226,
        "age_hdl": 0.0613,
        "baseline_survival": 0.9776,
    },
}

# Region recalibration constants: scale1 (intercept), scale2 (slope)
_REGION_CALIBRATION: Dict[str, Dict[str, Dict[str, float]]] = {
    "low": {
        "male":   {"scale1": -0.5699, "scale2": 0.7476},
        "female": {"scale1": -0.7380, "scale2": 0.7019},
    },
    "moderate": {
        "male":   {"scale1": -0.1565, "scale2": 0.8009},
        "female": {"scale1": -0.3143, "scale2": 0.7701},
    },
    "high": {
        "male":   {"scale1": 0.3207, "scale2": 0.9360},
        "female": {"scale1": 0.5710, "scale2": 0.9369},
    },
    "very_high": {
        "male":   {"scale1": 0.5836, "scale2": 0.8294},
        "female": {"scale1": 0.9412, "scale2": 0.8329},
    },
}

class RegionRisk(StrEnum):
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

class Score2Input(CalculatorInput):
    """Input model for SCORE2 coronary risk calculator.

    Valid for ages 40-69 years..
    """

    age: float = Field(..., ge=40, le=69, description="Patient age in years (40-69)")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female)",
    )
    smoking: bool = Field(..., description="Current smoking status")
    sbp: float = Field(..., ge=60, le=300, description="Systolic blood pressure in mmHg (60–300)")
    total_cholesterol: float = Field(..., ge=3.0, le=12.0, description="Total cholesterol in mmol/L (3.0–12.0)")
    hdl_cholesterol: float = Field(..., ge=0.1, le=5.0, description="HDL cholesterol in mmol/L (0.1–5.0)")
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


@register_calculator("score2")
class SCORE2Calculator(BaseCalculator[Score2Input]):
    """SCORE2 coronary heart disease risk calculator (ESC 2021).

    Estimates 10-year risk of fatal and non-fatal coronary events for
    adults aged 40-69 years based on sex, age, smoking, blood pressure,
    and cholesterol levels, with region-specific recalibration.
    """

    @property
    def name(self) -> str:
        return "score2"

    @property
    def description(self) -> str:
        return (
            "SCORE2 (Systematic COronary Risk Evaluation 2) estimates 10-year "
            "coronary heart disease risk for patients without prior CVD or diabetes. Valid for ages "
            "40-69."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "percentage"

    def get_input_model(self) -> type[Score2Input]:
        return Score2Input


    def _calculate_from_validated(
        self, validated_input: Score2Input
    ) -> CalculatorResult:
        """Compute the SCORE2 risk from validated input."""
        sex = validated_input.sex
        region = validated_input.region
        c = _MODEL_COEFFICIENTS[sex]

        # =====================================================
        # TRANSFORMED VARIABLES
        # =====================================================
        cage = (validated_input.age - 60) / 5
        csbp = (validated_input.sbp - 120) / 20
        ctchol = (validated_input.total_cholesterol - 6) / 1
        chdl = (validated_input.hdl_cholesterol - 1.3) / 0.5
        smoke = 1 if validated_input.smoking else 0

        # =====================================================
        # LINEAR PREDICTOR
        # =====================================================
        lp = (
            c["age"] * cage
            + c["smoking"] * smoke
            + c["sbp"] * csbp
            + c["tchol"] * ctchol
            + c["hdl"] * chdl
            + c["age_smoking"] * cage * smoke
            + c["age_sbp"] * cage * csbp
            + c["age_tchol"] * cage * ctchol
            + c["age_hdl"] * cage * chdl
        )

        # =====================================================
        # UNCALIBRATED RISK
        # =====================================================
        baseline_survival = c["baseline_survival"]
        uncalibrated_risk = 1 - (baseline_survival ** math.exp(lp))

        # =====================================================
        # RECALIBRATION
        # =====================================================
        scales = _REGION_CALIBRATION[region][sex]
        scale1 = scales["scale1"]
        scale2 = scales["scale2"]

        recalibrated_lp = (
            scale1
            + scale2 * math.log(-math.log(1 - uncalibrated_risk))
        )
        recalibrated_risk = 1 - math.exp(-math.exp(recalibrated_lp))

        # =====================================================
        # DETERMINE RISK LEVEL
        # =====================================================
        risk_percent = recalibrated_risk * 100
        risk_level = self._get_risk_level(validated_input.age, risk_percent)

        return CalculatorResult(
            score=round(risk_percent, 2),
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    @staticmethod
    def _get_risk_level(
        age: float,
        risk_percent: float,
    ) -> str:
        """Determine risk level based on patient age and SCORE2 risk percentage.

        Risk categories per ESC 2021 guidelines:

        Patients <50 years old:
        - Low to moderate risk: <2.5%
        - High risk: 2.5% to <7.5%
        - Very high risk: ≥7.5%

        Patients 50-69 years old:
        - Low to moderate risk: <5%
        - High risk: 5% to <10%
        - Very high risk: ≥10%
        """
        if age < 50:
            if risk_percent >= 7.5:
                return "very high"
            elif risk_percent >= 2.5:
                return "high"
            else:
                return "low to moderate"
        else:  # age 50-69
            if risk_percent >= 10.0:
                return "very high"
            elif risk_percent >= 5.0:
                return "high"
            else:
                return "low to moderate"
