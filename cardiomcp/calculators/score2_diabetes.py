"""SCORE2-Diabetes risk calculator implementation.

Estimates 10-year cardiovascular risk in type 2 diabetes in Europe.
"""

from enum import StrEnum
import math
from typing import Any, Dict, Literal, Annotated, Optional
from pydantic import Field, BeforeValidator
from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
from cardiomcp.core.registry import register_calculator

class RegionRisk(StrEnum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    VERY_HIGH = "very_high"

def _normalize_region(value: str | RegionRisk) -> RegionRisk:
    if isinstance(value, RegionRisk):
        return value
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    return RegionRisk(normalized)

class Score2DiabetesInput(CalculatorInput):
    """Input model for SCORE2-Diabetes risk calculator.

    Estimates 10-year cardiovascular risk in type 2 diabetes in Europe.
    """

    age: float = Field(..., ge=18, le=120, description="Patient age in years")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female)",
    )
    smoking: bool = Field(..., description="Current smoking status")
    sbp: float = Field(..., ge=60, le=300, description="Systolic blood pressure in mmHg (60–300)")
    total_cholesterol: float = Field(..., ge=0.1, le=1000.0, description="Total cholesterol (mmol/L or mg/dL)")
    hdl_cholesterol: float = Field(..., ge=0.1, le=100.0, description="HDL cholesterol (mmol/L or mg/dL)")
    hba1c: float = Field(..., ge=2.0, le=300.0, description="HbA1c (mmol/mol or %)")
    egfr: float = Field(..., ge=10.0, le=200.0, description="eGFR (mL/min/1.73m²)")
    diabetes: bool = Field(..., description="Whether the patient has diabetes")
    age_diabetes_diagnosis: Optional[float] = Field(
        None, ge=18, le=120, description="Age at diabetes diagnosis. If None, patient is not considered diabetic."
    )
    region: Annotated[
        RegionRisk,
        BeforeValidator(_normalize_region),
    ] = Field(
        ...,
        description="European region cardiovascular risk category.",
        examples=["low", "moderate", "high", "very_high"],
    )
    cholesterol_units: Literal["mmol/L", "mg/dL"] = Field("mmol/L", description="Units for cholesterol")
    hba1c_units: Literal["mmol/mol", "per", "dcct"] = Field("mmol/mol", description="Units for HbA1c")


@register_calculator("score2_diabetes")
class SCORE2DiabetesCalculator(BaseCalculator[Score2DiabetesInput]):
    """SCORE2-Diabetes risk calculator.

    Estimates 10-year cardiovascular risk in type 2 diabetes in Europe.
    Note: Full risk calculation requires specific regression coefficients.
    """

    @property
    def name(self) -> str:
        return "score2_diabetes"

    @property
    def description(self) -> str:
        return (
            "SCORE2-Diabetes estimates 10-year cardiovascular risk in type 2 diabetes in Europe. "
            "Requires age, sex, smoking, SBP, cholesterol, HbA1c, eGFR, and age of diabetes diagnosis."
        )

    def get_input_model(self) -> type[Score2DiabetesInput]:
        return Score2DiabetesInput

    def _calculate_from_validated(
        self, validated_input: Score2DiabetesInput
    ) -> CalculatorResult:
        sex = validated_input.sex
        region = validated_input.region
        diabetes = 1.0 if validated_input.diabetes else 0.0
        
        tc_val = validated_input.total_cholesterol
        hdl_val = validated_input.hdl_cholesterol
        
        if validated_input.cholesterol_units == "mg/dL":
            tc_val = tc_val / 38.67
            hdl_val = hdl_val / 38.67

        hba1c_val = validated_input.hba1c
        if validated_input.hba1c_units in ("per", "dcct"):
            hba1c_val = (validated_input.hba1c - 2.15) * 10.929

        diabetes_age = validated_input.age_diabetes_diagnosis if validated_input.diabetes else 0.0
        if diabetes_age is None:
            diabetes_age = 0.0
            
        diabetes_duration = validated_input.age - diabetes_age
        if diabetes_duration < 0:
            diabetes_duration = 0

        # Centered variables as used in the R code
        age_term = (validated_input.age - 60) / 5
        sbp_term = (validated_input.sbp - 120) / 20
        chol_term = (tc_val - 6) / 1
        hdl_term = (hdl_val - 1.3) / 0.5
        diabetes_age_term = (diabetes_age - 50) / 5
        hba1c_term = (hba1c_val - 31) / 9.34
        egfr_log_term = (math.log(validated_input.egfr) - 4.5) / 0.15
        smoker = 1.0 if validated_input.smoking else 0.0

        if sex == "male":
            linear_predictor = (
                (0.5368 * age_term) +
                (0.4774 * smoker) +
                (0.1322 * sbp_term) +
                (0.6457 * diabetes) +
                (0.1102 * chol_term) +
                (-0.1087 * hdl_term) +
                (-0.0672 * age_term * smoker) +
                (-0.0268 * age_term * sbp_term) +
                (-0.0983 * age_term * diabetes) +
                (-0.0181 * age_term * chol_term) +
                (0.0095 * age_term * hdl_term) +
                (-0.0998 * diabetes * diabetes_age_term) +
                (0.0955 * hba1c_term) +
                (-0.0591 * egfr_log_term) +
                (0.0058 * egfr_log_term * egfr_log_term) +
                (-0.0134 * hba1c_term * age_term) +
                (0.0115 * egfr_log_term * age_term)
            )
            uncalibrated_risk = 1 - 0.9605**math.exp(linear_predictor)
        else:  # female
            linear_predictor = (
                (0.6624 * age_term) +
                (0.6139 * smoker) +
                (0.1421 * sbp_term) +
                (0.8096 * diabetes) +
                (0.1127 * chol_term) +
                (-0.1568 * hdl_term) +
                (-0.1122 * age_term * smoker) +
                (-0.0167 * age_term * sbp_term) +
                (-0.1272 * age_term * diabetes) +
                (-0.0200 * age_term * chol_term) +
                (0.0186 * age_term * hdl_term) +
                (-0.118 * diabetes * diabetes_age_term) +
                (0.1173 * hba1c_term) +
                (-0.0640 * egfr_log_term) +
                (0.0062 * egfr_log_term * egfr_log_term) +
                (-0.0196 * hba1c_term * age_term) +
                (0.0169 * egfr_log_term * age_term)
            )
            uncalibrated_risk = 1 - 0.9776**math.exp(linear_predictor)

        # Calibration scales
        scales = {
            ("low", "male"): (-0.5699, 0.7476),
            ("moderate", "male"): (-0.1565, 0.8009),
            ("high", "male"): (0.3207, 0.9360),
            ("very_high", "male"): (0.5836, 0.8294),
            ("low", "female"): (-0.7380, 0.7019),
            ("moderate", "female"): (-0.3143, 0.7701),
            ("high", "female"): (0.5710, 0.9369),
            ("very_high", "female"): (0.9412, 0.8329),
        }
        
        scale1, scale2 = scales[(region.value, sex)]
        
        # Safety check for log(-log(1-uncalibrated_risk))
        # uncalibrated_risk = 1 - base^exp(lp)
        # 1 - uncalibrated_risk = base^exp(lp)
        # log(1 - uncalibrated_risk) = exp(lp) * log(base)
        # -log(1 - uncalibrated_risk) = -exp(lp) * log(base)
        # Since base < 1, log(base) < 0, so -log(base) > 0.
        
        inner_val = -math.log(1 - uncalibrated_risk)
        if inner_val <= 0:
            calibrated_risk = 0.0
        else:
            calibrated_risk = 1 - math.exp(-math.exp(scale1 + scale2 * math.log(inner_val)))

        ten_year_cvd_risk = calibrated_risk
        ten_year_cvd_risk_percentage = round(ten_year_cvd_risk * 100, 1)

        # Risk group classification
        risk_level = "Low risk"
        if 5 <= ten_year_cvd_risk_percentage < 10:
            risk_level = "Moderate risk"
        elif 10 <= ten_year_cvd_risk_percentage < 20:
            risk_level = "High risk"
        elif ten_year_cvd_risk_percentage >= 20:
            risk_level = "Very high risk"

        return CalculatorResult(
            score=ten_year_cvd_risk_percentage,
            risk_level=risk_level,
            metadata={
                "calculated_variables": {
                    "age_centered": round(age_term, 2),
                    "sbp_centered": round(sbp_term, 2),
                    "chol_centered": round(chol_term, 2),
                    "hdl_centered": round(hdl_term, 2),
                    "hba1c_centered": round(hba1c_term, 2),
                    "egfr_log_centered": round(egfr_log_term, 2),
                    "diabetes_age_centered": round(diabetes_age_term, 2),
                    "diabetes_duration_years": diabetes_duration,
                },
                "inputs": {
                    "sex": sex,
                    "age": validated_input.age,
                    "smoking": validated_input.smoking,
                    "sbp": validated_input.sbp,
                    "total_chol": validated_input.total_cholesterol,
                    "hdl_chol": validated_input.hdl_cholesterol,
                    "egfr": validated_input.egfr,
                    "hba1c": validated_input.hba1c,
                    "diabetes": validated_input.diabetes,
                    "age_diabetes_diagnosis": validated_input.age_diabetes_diagnosis,
                    "region": region.value,
                }
            },
        )
