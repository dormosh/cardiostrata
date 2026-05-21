"""SMART2 (Secondary Manifestations of ARTerial disease) risk calculator implementation.

Estimates risk of secondary manifestations of arterial disease over a specified horizon.

Estimation of recurrent atherosclerotic cardiovascular event risk in patients with established cardiovascular disease: the updated SMART2 algorithm
European Heart Journal, Volume 43, Issue 18, 7 May 2022, Pages 1715–1727, https://doi.org/10.1093/eurheartj/ehac056
"""

import math
from enum import StrEnum
from typing import Any, Dict, Literal, Annotated

from pydantic import Field, BeforeValidator
from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
from cardiomcp.core.registry import register_calculator


# =========================================================
# SMART2 MODEL COEFFICIENTS
# =========================================================

_BETA = {
    "aaa": 0.330356631,
    "age": -0.03496022,
    "age_sq": 0.000551072,
    "aspirin": -0.21072103,
    "cad": 0.294701954,
    "egfr": -0.03967521,
    "egfr_sq": 0.000218613,
    "log_hscrp": 0.151760173,
    "smoking": 0.345583271,
    "cevd": 0.34831786,
    "diabetes": 0.318170659,
    "log_non_hdl": 0.540364249,
    "pad": 0.22446658,
    "sbp": 0.018913154,
    "male": 0.287658743,
    "years_since_ascvd": 0.047699585,
    "years_since_ascvd_sq": -0.00164973,
}

_BASELINE_RISK = {
    1: 0.020867965,
    2: 0.03481669,
    3: 0.047574783,
    4: 0.06257936,
    5: 0.07887031,
    6: 0.094891922,
    7: 0.112217969,
    8: 0.129898521,
    9: 0.149001544,
    10: 0.165822797,
}

_REGION_RATIOS = {
    "europe_low": 0.81590,
    "europe_moderate": 0.6973285,
    "europe_high": 0.5085825,
    "europe_very_high": 0.2285371,
    "asia": 0.4043255,
    "australia": 1.0040808,
    "japan": 0.8825678,
    "north_america": 0.4714961,
    "latin_america": 0.5075670,
}

_MEAN_LP = -0.0463729


class RegionRisk(StrEnum):
    EUROPE_LOW = "europe_low"
    EUROPE_MODERATE = "europe_moderate"
    EUROPE_HIGH = "europe_high"
    EUROPE_VERY_HIGH = "europe_very_high"
    ASIA = "asia"
    AUSTRALIA = "australia"
    JAPAN = "japan"
    NORTH_AMERICA = "north_america"
    LATIN_AMERICA = "latin_america"


def _normalize_region(value: str | RegionRisk) -> RegionRisk:
    """Normalize incoming region values."""
    if isinstance(value, RegionRisk):
        return value

    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    return RegionRisk(normalized)


# =========================================================
# SMART2 INPUT MODEL
# =========================================================

class Smart2Input(CalculatorInput):
    """Input model for SMART2 risk calculator.

    All clinical risk factors default to False (assume absent if not provided).
    """

    age: float = Field(..., ge=0, description="Patient age in years")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female)",
    )
    aspirin: bool = Field(False, description="Aspirin or equivalent use")
    current_smoking: bool = Field(False, description="Current smoking status")
    diabetes: bool = Field(False, description="Diabetes mellitus diagnosis")
    systolic_bp: float = Field(..., ge=50, le=300, description="Systolic blood pressure in mmHg")
    non_hdl_c: float = Field(..., ge=0.1, le=20.0, description="Non-HDL cholesterol in mmol/L")
    egfr: float = Field(..., ge=10, le=150, description="eGFR (CKD-EPI) in mL/min/1.73m2")
    hscrp: float = Field(..., ge=0.01, le=50.0, description="hsCRP in mg/L")
    years_since_ascvd: float = Field(..., ge=0, description="Years since first ASCVD diagnosis")
    cad: bool = Field(False, description="Coronary artery disease diagnosis")
    cevd: bool = Field(False, description="Cerebrovascular disease diagnosis")
    pad: bool = Field(False, description="Peripheral artery disease diagnosis")
    aaa: bool = Field(False, description="Abdominal aortic aneurysm diagnosis")
    years: int = Field(10, ge=1, le=10, description="Prediction horizon in years")
    region: Annotated[
        RegionRisk,
        BeforeValidator(_normalize_region),
    ] = Field(
        ...,
        description="Geographic region for recalibration",
        examples=["europe_low", "asia", "north_america"],
    )


# =========================================================
# SMART2 CALCULATOR
# =========================================================

@register_calculator("smart2")
class Smart2Calculator(BaseCalculator[Smart2Input]):
    """SMART2 (Secondary Manifestations of ARTerial disease) risk calculator.

    Estimates risk of secondary manifestations of arterial disease.
    """

    @property
    def name(self) -> str:
        return "smart2"

    @property
    def description(self) -> str:
        return (
            "SMART2 estimates the risk of secondary manifestations of arterial disease. "
            "Requires age, sex, blood pressure, non-HDL cholesterol, eGFR, hsCRP, "
            "years since ASCVD, and presence of specific vascular conditions, plus a geographic region."
        )

    def get_input_model(self) -> type[Smart2Input]:
        return Smart2Input

    def _calculate_from_validated(self, validated_input: Smart2Input) -> CalculatorResult:
        """Compute the SMART2 risk from validated input."""
        p = validated_input

        # =====================================================
        # LINEAR PREDICTOR
        # =====================================================
        lp = 0.0

        lp += _BETA["aaa"] * (1 if p.aaa else 0)
        lp += _BETA["age"] * p.age
        lp += _BETA["age_sq"] * (p.age ** 2)
        lp += _BETA["aspirin"] * (1 if p.aspirin else 0)
        lp += _BETA["cad"] * (1 if p.cad else 0)
        lp += _BETA["egfr"] * p.egfr
        lp += _BETA["egfr_sq"] * (p.egfr ** 2)
        lp += _BETA["log_hscrp"] * math.log(p.hscrp)
        lp += _BETA["smoking"] * (1 if p.current_smoking else 0)
        lp += _BETA["cevd"] * (1 if p.cevd else 0)
        lp += _BETA["diabetes"] * (1 if p.diabetes else 0)
        lp += _BETA["log_non_hdl"] * math.log(p.non_hdl_c)
        lp += _BETA["pad"] * (1 if p.pad else 0)
        lp += _BETA["sbp"] * p.systolic_bp
        lp += _BETA["male"] * (1 if p.sex == "male" else 0)
        lp += _BETA["years_since_ascvd"] * p.years_since_ascvd
        lp += _BETA["years_since_ascvd_sq"] * (p.years_since_ascvd ** 2)

        # =====================================================
        # RISK CALCULATION (Proportional Hazards)
        # =====================================================
        baseline_risk = _BASELINE_RISK[p.years]
        region_ratio = _REGION_RATIOS[p.region.value]

        # exponent = exp(lp - MEAN_LP - log(region_ratio))
        exponent = math.exp(lp - _MEAN_LP - math.log(region_ratio))

        # risk = 1 - (1 - baseline_risk) ** exponent
        risk = 1 - math.pow((1 - baseline_risk), exponent)
        risk_percent = risk * 100

        # Determine risk level (Placeholder as thresholds are not provided)
        risk_level = self._get_risk_level(risk_percent)

        return CalculatorResult(
            score=round(risk_percent, 2),
            risk_level=risk_level,
            metadata={
                "risk_probability": round(risk, 6),
                "risk_percent": round(risk_percent, 2),
                "linear_predictor": round(lp, 6),
                "centered_linear_predictor": round(lp - _MEAN_LP, 6),
                "region": p.region.value,
                "years": p.years,
                "age": p.age,
                "sex": p.sex,
                "systolic_bp": p.systolic_bp,
                "non_hdl_c": p.non_hdl_c,
                "egfr": p.egfr,
                "hscrp": p.hscrp,
                "years_since_ascvd": p.years_since_ascvd,
            },
        )

    @staticmethod
    def _get_risk_level(risk_percent: float) -> str:
        """Determine risk level based on risk percentage.
        
        Note: Thresholds for SMART2 were not provided in the specification.
        return SMART2 Paper (European Heart Journal)
        """
        return "Check the SMART2 Paper (European Heart Journal) to know what does this risk level mean."