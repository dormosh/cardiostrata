"""SCORE2-Diabetes risk calculator implementation.

ESC 2021 guidelines extension for cardiovascular risk assessment in European
patients under 70 years of age with diabetes.

Formula:
    10-year risk = 1 - (baseline_survival) ^ exp(x)

    Calibrated 10-year risk, % = [1 - exp(-exp(scale1 + scale2 * ln(-ln(1 - risk))))] * 100

where x = Σ[β * (transformed variables)] including interaction terms.

Reference: SCORE2-Diabetes (ESC 2021)

=========================================================
SCORE2-DIABETES MODEL COEFFICIENTS (sex-specific)
=========================================================
Risk Factor                      Transformation           Male       Female
Age                              cage = (age - 60)/5      0.5368     0.6624
Smoking                          current = 1, other = 0   0.4774     0.6139
SBP                              csbp = (sbp - 120)/20    0.1322     0.1421
Diabetes                         yes = 1, no = 0          0.6457     0.8096
Total cholesterol                ctchol = tchol - 6       0.1102     0.1127
HDL cholesterol                  chdl = (hdl - 1.3)/0.5  -0.1087    -0.1568
Smoking * age interaction        smoking * cage           -0.0672    -0.1122
SBP * age interaction            csbp * cage              -0.0268    -0.0167
Diabetes * age interaction       diabetes * cage          -0.0983    -0.1272
Total chol * age interaction     ctchol * cage            -0.0181    -0.0200
HDL chol * age interaction       chdl * cage              0.0095     0.0186
Age at diabetes diagnosis        cagediab = diabetes*     -0.0998    -0.1180
                                 (agediab - 50)/5
HbA1c                            ca1c = (a1c - 31)/9.34    0.0955     0.1173
eGFR                             cegfr = (ln(egfr)-4.5)/  -0.0591    -0.0640
                                 0.15
eGFR²                            cegfr²                   0.0058     0.0062
HbA1c * age interaction          ca1c * cage              -0.0134    -0.0196
eGFR * age interaction           cegfr * cage             0.0115     0.0169
Baseline survival                                0.9605     0.9776
=========================================================

CALIBRATION SCALES (region + sex specific)
=========================================================
           Male Scale 1   Male Scale 2   Female Scale 1  Female Scale 2
Low        -0.5699        0.7476         -0.7380         0.7019
Moderate   -0.1565        0.8009         -0.3143         0.7701
High        0.3207        0.9360          0.5710         0.9369
Very high   0.5836        0.8294          0.9412         0.8329
=========================================================
"""

from enum import StrEnum
import math
from typing import Dict, Literal, Annotated

from pydantic import Field, BeforeValidator, model_validator

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType, normalize_sex
from cardiomcp.core.registry import register_calculator


# =========================================================
# SCORE2-Diabetes MODEL COEFFICIENTS (sex-specific)
# =========================================================

_MODEL_COEFFICIENTS: Dict[str, Dict[str, float]] = {
    "male": {
        "age": 0.5368,
        "smoking": 0.4774,
        "sbp": 0.1322,
        "diabetes": 0.6457,
        "tchol": 0.1102,
        "hdl": -0.1087,
        "smoking_age": -0.0672,
        "sbp_age": -0.0268,
        "diabetes_age": -0.0983,
        "tchol_age": -0.0181,
        "hdl_age": 0.0095,
        "ageatdiab": -0.0998,
        "hba1c": 0.0955,
        "egfr": -0.0591,
        "egfr2": 0.0058,
        "hba1c_age": -0.0134,
        "egfr_age": 0.0115,
        "baseline_survival": 0.9605,
    },
    "female": {
        "age": 0.6624,
        "smoking": 0.6139,
        "sbp": 0.1421,
        "diabetes": 0.8096,
        "tchol": 0.1127,
        "hdl": -0.1568,
        "smoking_age": -0.1122,
        "sbp_age": -0.0167,
        "diabetes_age": -0.1272,
        "tchol_age": -0.0200,
        "hdl_age": 0.0186,
        "ageatdiab": -0.1180,
        "hba1c": 0.1173,
        "egfr": -0.0640,
        "egfr2": 0.0062,
        "hba1c_age": -0.0196,
        "egfr_age": 0.0169,
        "baseline_survival": 0.9776,
    },
}

# =========================================================
# CALIBRATION SCALES (region + sex specific)
# =========================================================

_REGION_CALIBRATION: Dict[str, Dict[str, Dict[str, float]]] = {
    "low": {
        "male": {"scale1": -0.5699, "scale2": 0.7476},
        "female": {"scale1": -0.7380, "scale2": 0.7019},
    },
    "moderate": {
        "male": {"scale1": -0.1565, "scale2": 0.8009},
        "female": {"scale1": -0.3143, "scale2": 0.7701},
    },
    "high": {
        "male": {"scale1": 0.3207, "scale2": 0.9360},
        "female": {"scale1": 0.5710, "scale2": 0.9369},
    },
    "very_high": {
        "male": {"scale1": 0.5836, "scale2": 0.8294},
        "female": {"scale1": 0.9412, "scale2": 0.8329},
    },
}


# =========================================================
# Region risk level enum
# =========================================================

class RegionRisk(StrEnum):
    """European region cardiovascular risk category for SCORE2-Diabetes."""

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

class Score2DiabetesInput(CalculatorInput):
    """Input model for SCORE2-Diabetes risk calculator.

    Valid for ages 18-69 years. All clinical risk factors are required
    per the SCORE2-Diabetes reference formula. Cholesterol values must
    be in mmol/L and HbA1c in mmol/mol.
    """

    age: float = Field(..., ge=18, le=69, description="Patient age in years (18–69)")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female)",
    )
    diabetes: bool = Field(
        ...,
        description="Diabetes status (True if diabetic, False otherwise)",
    )
    smoking: bool = Field(
        ...,
        description="Current smoking status (True if current smoker, False otherwise)",
    )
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
    hba1c: float = Field(
        ..., ge=20, le=200,
        description="HbA1c in mmol/mol (20–200)",
    )
    egfr: float = Field(
        ..., ge=10, le=200,
        description="Estimated glomerular filtration rate in mL/min/1.73m² (10–200)",
    )
    age_diabetes_diagnosis: float | None = Field(
        None, ge=18, le=69,
        description="Age at diabetes diagnosis in years (required if diabetes is True)",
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

    @model_validator(mode="after")
    def validate_age_diabetes_diagnosis(self) -> "Score2DiabetesInput":
        """Require age_diabetes_diagnosis when diabetes is True."""
        if self.diabetes and self.age_diabetes_diagnosis is None:
            raise ValueError(
                "age_diabetes_diagnosis is required when diabetes is True"
            )
        return self


# =========================================================
# Calculator
# =========================================================

@register_calculator("score2_diabetes")
class SCORE2DiabetesCalculator(BaseCalculator[Score2DiabetesInput]):
    """SCORE2-Diabetes cardiovascular risk calculator for patients with diabetes.

    Estimates 10-year risk of fatal and non-fatal cardiovascular events for
    European patients aged 18-69 years with diabetes based on sex, age, smoking,
    blood pressure, cholesterol, HbA1c, eGFR, and age at diabetes diagnosis,
    with region-specific recalibration.
    """

    @property
    def name(self) -> str:
        return "score2_diabetes"

    @property
    def description(self) -> str:
        return (
            "SCORE2-Diabetes estimates 10-year cardiovascular risk per ESC 2021 "
            "guidelines for European patients aged 18-69 with diabetes."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "percentage"

    def get_input_model(self) -> type[Score2DiabetesInput]:
        return Score2DiabetesInput

    def _calculate_from_validated(
        self, validated_input: Score2DiabetesInput
    ) -> CalculatorResult:
        """Compute the SCORE2-Diabetes risk from validated input.

        Steps:
        1. Compute centered variables (cage, csbp, ctchol, chdl, ca1c, cegfr, cagediab)
        2. Compute linear predictor x = Σ[β * transformed]
        3. Compute uncalibrated 10-year risk = 1 - baseline_survival ^ exp(x)
        4. Apply region/sex calibration scales
        """
        sex = validated_input.sex
        region = validated_input.region
        c = _MODEL_COEFFICIENTS[sex]

        # --- Step 1: Centered variables ---
        cage = (validated_input.age - 60) / 5.0
        csbp = (validated_input.sbp - 120) / 20.0
        ctchol = validated_input.total_cholesterol - 6.0
        chdl = (validated_input.hdl_cholesterol - 1.3) / 0.5
        ca1c = (validated_input.hba1c - 31) / 9.34
        cegfr = (math.log(validated_input.egfr) - 4.5) / 0.15

        diabetes = 1 if validated_input.diabetes else 0
        smoking = 1 if validated_input.smoking else 0

        # Age at diabetes diagnosis term: cagediab = diabetes * (agediab - 50) / 5
        if diabetes and validated_input.age_diabetes_diagnosis is not None:
            cagediab = (validated_input.age_diabetes_diagnosis - 50) / 5.0
        else:
            cagediab = 0.0

        # --- Step 2: Linear predictor ---
        lp = (
            c["age"] * cage
            + c["smoking"] * smoking
            + c["sbp"] * csbp
            + c["diabetes"] * diabetes
            + c["tchol"] * ctchol
            + c["hdl"] * chdl
            + c["smoking_age"] * smoking * cage
            + c["sbp_age"] * csbp * cage
            + c["diabetes_age"] * diabetes * cage
            + c["tchol_age"] * ctchol * cage
            + c["hdl_age"] * chdl * cage
            + c["ageatdiab"] * diabetes * cagediab
            + c["hba1c"] * ca1c
            + c["egfr"] * cegfr
            + c["egfr2"] * cegfr * cegfr
            + c["hba1c_age"] * ca1c * cage
            + c["egfr_age"] * cegfr * cage
        )

        # --- Step 3: Uncalibrated risk ---
        baseline_survival = c["baseline_survival"]
        uncalibrated_risk = 1.0 - (baseline_survival ** math.exp(lp))

        # --- Step 4: Calibration ---
        scales = _REGION_CALIBRATION[region][sex]
        scale1 = scales["scale1"]
        scale2 = scales["scale2"]

        inner_val = -math.log(1.0 - uncalibrated_risk)
        if inner_val <= 0:
            calibrated_risk_percent = 0.0
        else:
            recalibrated_lp = scale1 + scale2 * math.log(inner_val)
            calibrated_risk_percent = (1.0 - math.exp(-math.exp(recalibrated_lp))) * 100.0

        # Clamp to [0, 100]
        calibrated_risk_percent = max(0.0, min(100.0, calibrated_risk_percent))

        # --- Risk category ---
        risk_level = self._get_risk_level(calibrated_risk_percent)

        return CalculatorResult(
            score=round(calibrated_risk_percent, 2),
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    @staticmethod
    def _get_risk_level(risk_percent: float) -> str:
        """Determine risk level based on SCORE2-Diabetes risk percentage.

        Risk categories per ESC 2021 guidelines:
        - Low risk: <5%
        - Moderate risk: 5% to <10%
        - High risk: 10% to <20%
        - Very high risk: >=20%
        """
        if risk_percent >= 20.0:
            return "very high"
        elif risk_percent >= 10.0:
            return "high"
        elif risk_percent >= 5.0:
            return "moderate"
        else:
            return "low"