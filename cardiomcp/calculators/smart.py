"""SMART (Secondary Manifestations of ARTerial disease) risk calculator implementation.

Estimates 10-year cardiovascular disease risk for patients with established vascular disease.
The SMART score is the original (pre-SMART2) model that uses HDL-cholesterol and total
cholesterol directly (no log transform), with no aspirin or region recalibration terms.

Estimation of recurrent atherosclerotic cardiovascular event risk in patients with established
cardiovascular disease: the SMART risk score algorithm.
"""

import math
from typing import Any, Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType, normalize_sex
from cardiomcp.core.registry import register_calculator


# =========================================================
# SMART MODEL COEFFICIENTS (Model A)
# =========================================================

# Table 2: Model coefficients from the SMART paper
_SMART_COEFFICIENTS: Dict[str, float] = {
    "age": -0.0850,
    "age_sq": 0.00105,
    "male": 0.156,
    "diabetes": 0.223,
    "current_smoking": 0.262,
    "sbp_per_10": 0.00429,
    "total_cholesterol": 0.0959,
    "hdl_cholesterol": -0.426,
    "log_hscrp": 0.139,
    "egfr": -0.0532,
    "egfr_sq": 0.000306,
    "years_since_event": 0.0229,
    "cevd": 0.406,
    "cad": 0.140,
    "aaa": 0.558,
    "pad": 0.283,
}

# Risk formula constants
# 10-year CVD risk (%) = (1 - 0.81066 ^ exp[A + 2.099]) × 100%
_BASELINE_SURVIVAL = 0.81066
_MEAN_LP_OFFSET = 2.099


# =========================================================
# SMART INPUT MODEL
# =========================================================

class SmartInput(CalculatorInput):
    """Input model for SMART risk calculator.

    All fields are required. The SMART model estimates 10-year cardiovascular
    disease risk for patients with established vascular disease.
    """

    age: float = Field(..., ge=18, le=100, description="Patient age in years")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female)",
    )
    diabetes: bool = Field(..., description="Diabetes mellitus diagnosis")
    current_smoking: bool = Field(..., description="Current smoking status")
    systolic_bp: float = Field(..., ge=50, le=300, description="Systolic blood pressure in mmHg")
    total_cholesterol: float = Field(..., ge=0.1, le=20.0, description="Total cholesterol in mmol/L")
    hdl_cholesterol: float = Field(..., ge=0.1, le=10.0, description="HDL-cholesterol in mmol/L")
    hscrp: float = Field(..., ge=0.01, le=50.0, description="hs-CRP in mg/dL")
    egfr: float = Field(..., ge=10, le=150, description="eGFR (CKD-EPI) in mL/min/1.73m²")
    years_since_first_event: float = Field(..., ge=0, description="Years since first diagnosis of vascular disease")
    cad: bool = Field(..., description="History of coronary artery disease")
    cevd: bool = Field(..., description="History of cerebrovascular disease")
    aaa: bool = Field(..., description="History of abdominal aortic aneurysm")
    pad: bool = Field(..., description="History of peripheral arterial disease")


# =========================================================
# SMART CALCULATOR
# =========================================================

@register_calculator("smart")
class SmartCalculator(BaseCalculator[SmartInput]):
    """SMART (Secondary Manifestations of ARTerial disease) risk calculator.

    Estimates 10-year cardiovascular disease risk for patients with established
    vascular disease using the original SMART algorithm.
    """

    @property
    def name(self) -> str:
        return "smart"

    @property
    def description(self) -> str:
        return (
            "Calculates the SMART risk score to estimate the 10-year absolute risk of "
            "cardiovascular disease events (heart attack, stroke, vascular death) for "
            "patients with established cardiovascular disease."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "percentage"

    def get_input_model(self) -> type[SmartInput]:
        return SmartInput

    def _calculate_from_validated(self, validated_input: SmartInput) -> CalculatorResult:
        """Compute the SMART risk from validated input."""
        p = validated_input

        # =====================================================
        # LINEAR PREDICTOR (A)
        # =====================================================
        a = 0.0

        # Age terms
        a += _SMART_COEFFICIENTS["age"] * p.age
        a += _SMART_COEFFICIENTS["age_sq"] * (p.age ** 2)

        # Sex
        a += _SMART_COEFFICIENTS["male"] * (1 if p.sex == "male" else 0)

        # Lifestyle
        a += _SMART_COEFFICIENTS["current_smoking"] * (1 if p.current_smoking else 0)

        # Clinical measurements
        a += _SMART_COEFFICIENTS["sbp_per_10"] * p.systolic_bp
        a += _SMART_COEFFICIENTS["total_cholesterol"] * p.total_cholesterol
        a += _SMART_COEFFICIENTS["hdl_cholesterol"] * p.hdl_cholesterol

        # hs-CRP (log transformed, in mg/dL)
        a += _SMART_COEFFICIENTS["log_hscrp"] * math.log(p.hscrp)

        # eGFR terms
        a += _SMART_COEFFICIENTS["egfr"] * p.egfr
        a += _SMART_COEFFICIENTS["egfr_sq"] * (p.egfr ** 2)

        # Disease history
        a += _SMART_COEFFICIENTS["years_since_event"] * p.years_since_first_event
        a += _SMART_COEFFICIENTS["cevd"] * (1 if p.cevd else 0)
        a += _SMART_COEFFICIENTS["cad"] * (1 if p.cad else 0)
        a += _SMART_COEFFICIENTS["aaa"] * (1 if p.aaa else 0)
        a += _SMART_COEFFICIENTS["pad"] * (1 if p.pad else 0)

        # Diabetes
        a += _SMART_COEFFICIENTS["diabetes"] * (1 if p.diabetes else 0)

        # =====================================================
        # RISK CALCULATION
        # 10-year CVD risk (%) = (1 - 0.81066 ^ exp[A + 2.099]) × 100%
        # =====================================================
        exponent = math.exp(a + _MEAN_LP_OFFSET)
        risk = 1 - math.pow(_BASELINE_SURVIVAL, exponent)
        risk_percent = risk * 100

        # Clamp to valid range
        risk_percent = max(0.0, min(100.0, risk_percent))

        risk_level = self._get_risk_level(risk_percent)

        return CalculatorResult(
            score=round(risk_percent, 2),
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    @staticmethod
    def _get_risk_level(risk_percent: float) -> str:
        """Determine risk level based on risk percentage.

        Note: Thresholds for SMART were not provided in the original publication.
        """
        return "Implement thresholds based on clinical guidelines or data distribution."
