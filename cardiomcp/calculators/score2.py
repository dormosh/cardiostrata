"""SCORE2 (Systematic COronary Risk Evaluation 2) risk calculator implementation.

ESC 2021 guidelines for coronary heart disease risk assessment in adults
aged 40-69 years.
"""

from enum import StrEnum
import math
from typing import Any, Dict, Literal, Annotated
from pydantic import Field, BeforeValidator
from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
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


_LOW_RISK_COUNTRIES = {
    "Belgium",
    "Denmark",
    "France",
    "Israel",
    "Luxembourg",
    "Netherlands",
    "Norway",
    "Spain",
    "Switzerland",
    "United Kingdom",
    "United Kingdom of Great Britain and Northern Ireland",
}

_MODERATE_RISK_COUNTRIES = {
    "Austria",
    "Cyprus",
    "Finland",
    "Germany",
    "Greece",
    "Iceland",
    "Ireland",
    "Italy",
    "Malta",
    "Portugal",
    "San Marino",
    "Slovenia",
    "Sweden",
}

_HIGH_RISK_COUNTRIES = {
    "Albania",
    "Bosnia and Herzegovina",
    "Croatia",
    "Czechia",
    "Estonia",
    "Hungary",
    "Kazakhstan",
    "Poland",
    "Slovakia",
    "Turkey",
}

_VERY_HIGH_RISK_COUNTRIES = {
    "Algeria",
    "Armenia",
    "Azerbaijan",
    "Belarus",
    "Bulgaria",
    "Egypt",
    "Georgia",
    "Kyrgyzstan",
    "Latvia",
    "Lebanon",
    "Libya",
    "Lithuania",
    "Montenegro",
    "Morocco",
    "North Macedonia",
    "Republic of Moldova",
    "Romania",
    "Russian Federation",
    "Serbia",
    "Syrian Arab Republic",
    "Tunisia",
    "Ukraine",
    "Uzbekistan",
}


_COUNTRY_TO_REGION_RISK: dict[str, RegionRisk] = {}

_COUNTRY_TO_REGION_RISK.update({
    country: RegionRisk.LOW
    for country in _LOW_RISK_COUNTRIES
})

_COUNTRY_TO_REGION_RISK.update({
    country: RegionRisk.MODERATE
    for country in _MODERATE_RISK_COUNTRIES
})

_COUNTRY_TO_REGION_RISK.update({
    country: RegionRisk.HIGH
    for country in _HIGH_RISK_COUNTRIES
})

_COUNTRY_TO_REGION_RISK.update({
    country: RegionRisk.VERY_HIGH
    for country in _VERY_HIGH_RISK_COUNTRIES
})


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

    Valid for ages 40-69 years. All clinical risk factors default to False
    (assume absent if not provided).
    """

    age: float = Field(..., ge=40, le=69, description="Patient age in years (40-69)")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female)",
    )
    smoking: bool = Field(..., description="Current smoking status")
    sbp: float = Field(..., ge=60, le=300, description="Systolic blood pressure in mmHg (60–300)")
    total_cholesterol: float = Field(..., ge=1.0, le=20.0, description="Total cholesterol in mmol/L (1.0–20.0)")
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
            "coronary heart disease risk per ESC 2021 guidelines. Valid for ages "
            "40-69. Returns risk as a percentage and probability. Requires a "
            "European region risk category (low, moderate, high, very_high) for "
            "recalibration."
        )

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
        risk_level = self._get_risk_level(risk_percent, sex, region)

        return CalculatorResult(
            score=round(risk_percent, 2),
            risk_level=risk_level,
            metadata={
                "risk_probability": round(recalibrated_risk, 6),
                "risk_percent": round(risk_percent, 2),
                "linear_predictor": round(lp, 6),
                "recalibrated_linear_predictor": round(recalibrated_lp, 6),
                "uncalibrated_risk": round(uncalibrated_risk, 6),
                "uncalibrated_risk_percent": round(uncalibrated_risk * 100, 2),
                "age": validated_input.age,
                "sex": validated_input.sex,
                "smoking": validated_input.smoking,
                "sbp": validated_input.sbp,
                "total_cholesterol": validated_input.total_cholesterol,
                "hdl_cholesterol": validated_input.hdl_cholesterol,
                "region": validated_input.region,
            },
        )

    @staticmethod
    def _get_risk_level(
        risk_percent: float,
        sex: str,
        region: str,
    ) -> str:
        """Determine risk level based on SCORE2 risk percentage, sex, and region.

        Uses ESC 2021 threshold tables for clinical decision-making.
        High-risk thresholds vary by region and sex.
        """
        # Risk thresholds from ESC 2021 guidelines
        # High risk thresholds (above which treatment is recommended)
        if region in ("low", "moderate"):
            if sex == "male":
                high_threshold = 5.0
                intermediate_threshold = 2.5
            else:
                high_threshold = 4.0
                intermediate_threshold = 1.5
        elif region == "high":
            if sex == "male":
                high_threshold = 7.5
                intermediate_threshold = 5.0
            else:
                high_threshold = 5.0
                intermediate_threshold = 2.5
        else:  # very_high
            if sex == "male":
                high_threshold = 10.0
                intermediate_threshold = 7.5
            else:
                high_threshold = 7.5
                intermediate_threshold = 5.0

        if risk_percent >= high_threshold:
            return "high"
        elif risk_percent >= intermediate_threshold:
            return "moderate"
        else:
            return "low"