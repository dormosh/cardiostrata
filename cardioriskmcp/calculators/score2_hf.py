"""SCORE2-HF: prediction of incident heart failure in primary prevention.

Estimates the calibrated 10-year risk of incident heart failure (fatal or
non-fatal, any ejection-fraction phenotype) in adults aged 40-84 **without
previous cardiovascular disease or heart failure**, plus the 30-year risk for
those aged 40-59. Derived, recalibrated and validated for four European risk
regions.

Primary source (every coefficient, baseline survival and recalibration factor
below is transcribed from this paper's Supplementary Material):
    SCORE2-HF Writing Group and European Society of Cardiology's
    Cardiovascular Risk Collaboration (CRC) Unit.
    Prediction of incident heart failure in individuals without prior
    cardiovascular disease: the SCORE2-HF risk model.
    Eur Heart J 2026;47(34):4758-4772. doi:10.1093/eurheartj/ehag154.
    PMID 41810943, PMC13549722.
    - Supplementary Methods Table 1 - the 19 sex-specific log subdistribution
      hazard ratios, both baseline survivals, and all 16 regional
      (scale1, scale2) recalibration pairs
    - Supplementary Table 5 - the four European risk regions by country
    - Supplementary Table 8 - the recalibration factors
    - Supplementary Appendix S1 - the official Excel calculator, supplied in
      this repository as ``docs/SCORE2-HF_calculator.xlsm`` (byte-identical to
      the published file, md5 2667a503e50ce8cea51a2cae8aa30866)

Guideline cross-references:
    2026 ESC HF guidelines (ehag100), Sec 4.1.2 "Risk scores for individuals
    without heart failure" (corpus node
    `sec_024_412_risk_scores_for_individuals_without_heart_failure`):
        "To assist in more individualized HF risk estimation, the use of risk
        scores may be considered... The ESC SCORE2-HF [was] derived to estimate
        risk in people without pre-existing HF over a 10-and 30-year horizon.
        The ESC risk scores have been calibrated for low-, moderate-, high-,
        and very high-risk countries to fit the European population."
    No recommendation class is assigned to it (2026 HF Table ILT1 contains no
    risk-score row).
    2026 ESC/ERA CKD guidelines (ehag098), Sec 4.2.1, Table 4
    (`tbl_ehag098-T4`): lists SCORE2-HF among the scores that incorporate eGFR,
    for individuals without pre-existing ASCVD, age >=40, any diabetes status,
    outcome "Incident HF". Table 4's footnote governs how the output is used:
        "Scores not for use in patients with kidney failure. Risk of ASCVD and
        HF from separate equations should not be summed as combined estimates
        could be inflated."

This module is deliberately self-contained: its coefficients, calibration
tables and numeric helpers live here rather than in a module shared with
`score2`, even though the two share the region vocabulary and the recalibration
algebra (see `docs/adr/0003-self-contained-calculator-modules.md`). SCORE2-HF
is not a variant of SCORE2: different endpoint (heart failure, not atherothro-
botic CVD), different predictors (eGFR, BMI and antihypertensive use in place
of total and HDL cholesterol), and a second, 30-year calibration.

Five implementation details that are easy to get wrong:

1. The baseline-survival step is a POWER, not a product:
   ``uncalibrated = 1 - baseline_survival ** exp(LP)``. The official workbook
   cell is unambiguous: ``D13 = 1-0.9885^EXP(D12)``.
2. The regional calibration consumes a PROBABILITY, not a percentage:
   ``ln(-ln(1 - uncalibrated))``. The x100 happens only at the very end.
3. The 30-year risk is calibrated from the **uncalibrated 10-year risk**. There
   is no 30-year baseline survival and no 30-year uncalibrated risk. In the
   workbook, cells D19:D22 reference D13 - the same cell as D14:D17.
4. eGFR enters as a centred natural logarithm, ``(ln(egfr) - 4.5) / 0.15``,
   together with its square; BMI enters centred AND with a quadratic whose sign
   flips by sex (+0.0027 men, -0.0058 women).
5. The high- and very-high-risk 30-year slopes are much flatter than the
   moderate-risk one, so for sufficiently high risk the high region yields a
   LOWER 30-year estimate than the moderate region (crossing at an uncalibrated
   10-year risk of 6.8% in men and 10.4% in women). That is in the publication;
   it is not a transcription error and must not be "corrected".

Verification: this arithmetic reproduces all 16 region x sex x horizon outputs
cached in the official Appendix S1 workbook, plus its linear predictors and
uncalibrated risks. Nineteen of those 20 golden values match bit-for-bit
(`==`); the male linear predictor differs by one unit in the last place
(4e-17 absolute), because the workbook's cached cell carries one fewer
significant digit than IEEE-754 double precision holds. See
``tests/test_score2_hf.py::TestOfficialExcelParity`` and
``docs/plans/score2-hf-risk.md`` Sec 1.5.
"""

import math
from enum import StrEnum
from typing import Annotated, Dict, Literal

from pydantic import BeforeValidator, Field, model_validator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    CalculatorResult,
    ScoreType,
    normalize_sex,
)


# =========================================================
# SCORE2-HF MODEL COEFFICIENTS
# Supplementary Methods Table 1 (log subdistribution hazard ratios)
# =========================================================

_MODEL_COEFFICIENTS: Dict[str, Dict[str, float]] = {
    "male": {
        "age": 0.4578,
        "smoking": 0.4956,
        "antihypertensive": 0.4629,
        "sbp": 0.1456,
        "bmi": 0.3065,
        "bmi_sq": 0.0027,
        "diabetes": 0.1493,
        "ln_egfr": -0.0298,
        "ln_egfr_sq": 0.0046,
        "sbp_x_antihypertensive": -0.0443,
        "smoking_x_age": -0.0624,
        "sbp_x_age": -0.0227,
        "diabetes_x_age": 0.0342,
        "antihypertensive_x_age": -0.0333,
        "bmi_x_age": -0.0154,
        "ln_egfr_x_age": 0.0031,
        # Applied only in individuals with type 2 diabetes
        "diabetes_age_at_diagnosis": -0.0258,
        "hba1c": 0.1058,
        "hba1c_x_age": -0.0175,
    },
    "female": {
        "age": 0.5298,
        "smoking": 0.7219,
        "antihypertensive": 0.5420,
        "sbp": 0.1460,
        "bmi": 0.3100,
        "bmi_sq": -0.0058,
        "diabetes": 0.2690,
        "ln_egfr": -0.0528,
        "ln_egfr_sq": 0.0045,
        "sbp_x_antihypertensive": -0.0511,
        "smoking_x_age": -0.1064,
        "sbp_x_age": -0.0096,
        "diabetes_x_age": 0.0149,
        "antihypertensive_x_age": -0.0514,
        "bmi_x_age": -0.0257,
        "ln_egfr_x_age": 0.0034,
        # Applied only in individuals with type 2 diabetes
        "diabetes_age_at_diagnosis": -0.0921,
        "hba1c": 0.1182,
        "hba1c_x_age": -0.0113,
    },
}

# 10-year baseline survival of the uncalibrated core UKB/ERFC model,
# Supplementary Methods Table 1 section 2.
_BASELINE_SURVIVAL: Dict[str, float] = {
    "male": 0.9885,
    "female": 0.9924,
}

# =========================================================
# REGIONAL RECALIBRATION
# Supplementary Methods Table 1 section 3 / Supplementary Table 8.
# Both horizons consume the SAME uncalibrated 10-year risk.
# =========================================================

_REGION_CALIBRATION: Dict[str, Dict[str, Dict[str, Dict[str, float]]]] = {
    "low": {
        "male": {
            "10": {"scale1": 0.2247, "scale2": 0.8758},
            "30": {"scale1": 1.2857, "scale2": 0.6971},
        },
        "female": {
            "10": {"scale1": -0.0229, "scale2": 0.8181},
            "30": {"scale1": 1.6742, "scale2": 0.7311},
        },
    },
    "moderate": {
        "male": {
            "10": {"scale1": 0.5441, "scale2": 0.8695},
            "30": {"scale1": 1.5053, "scale2": 0.6786},
        },
        "female": {
            "10": {"scale1": 0.3562, "scale2": 0.8511},
            "30": {"scale1": 2.1173, "scale2": 0.7724},
        },
    },
    "high": {
        "male": {
            "10": {"scale1": 0.7070, "scale2": 0.7344},
            "30": {"scale1": 0.7495, "scale2": 0.3944},
        },
        "female": {
            "10": {"scale1": 0.7611, "scale2": 0.7779},
            "30": {"scale1": 1.6327, "scale2": 0.5536},
        },
    },
    "very_high": {
        "male": {
            "10": {"scale1": 1.0927, "scale2": 0.6785},
            "30": {"scale1": 0.9650, "scale2": 0.3275},
        },
        "female": {
            "10": {"scale1": 1.2640, "scale2": 0.7459},
            "30": {"scale1": 1.7426, "scale2": 0.4598},
        },
    },
}

# =========================================================
# CENTRING CONSTANTS (part of the model, not cosmetic)
# =========================================================

_AGE_CENTER = 60.0
_AGE_SCALE = 5.0
_SBP_CENTER = 120.0
_SBP_SCALE = 20.0
_BMI_CENTER = 25.0
_BMI_SCALE = 5.0
_LN_EGFR_CENTER = 4.5
_LN_EGFR_SCALE = 0.15
_DIABETES_AGE_CENTER = 50.0
_DIABETES_AGE_SCALE = 5.0
_HBA1C_CENTER = 31.0
_HBA1C_SCALE = 9.34

# Derivation-cohort medians for the two T2DM-only predictors, used when a
# diabetic patient's details are unavailable (paper Table 1). Imputing at the
# model's centring values instead (HbA1c 31 mmol/mol, diagnosis at age 50)
# would understate 10-year risk by 0.6-1.3 percentage points, because 31
# mmol/mol is a non-diabetic HbA1c.
_T2DM_MEDIANS: Dict[str, Dict[str, float]] = {
    "male": {"hba1c": 51.0, "age_at_diabetes_diagnosis": 54.0},
    "female": {"hba1c": 52.0, "age_at_diabetes_diagnosis": 55.0},
}

# Model domain, taken from the official Appendix S1 workbook's own input
# validation (age 40-84, SBP 100-200, BMI 15-65, eGFR 30-150, HbA1c 10-250,
# age at diagnosis 20 to current age).
MIN_AGE = 40.0
MAX_AGE = 84.0
MAX_AGE_30Y = 59.0
MIN_EGFR = 30.0
MAX_EGFR = 150.0

# Above this, the calibrated risk has effectively saturated and the input
# profile is outside anything the model was fitted to.
_SATURATION_WARNING_PCT = 95.0


class RegionRisk(StrEnum):
    """European cardiovascular risk region (SCORE2 definition)."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    VERY_HIGH = "very_high"


def _normalize_region(value: str | RegionRisk) -> RegionRisk:
    """Normalize incoming region values.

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

class Score2HfInput(CalculatorInput):
    """Input model for the SCORE2-HF incident heart failure risk calculator.

    Valid for ages 40-84 in individuals without previous cardiovascular
    disease or heart failure. All model predictors are required except the two
    that SCORE2-HF uses only in people with type 2 diabetes
    (`age_at_diabetes_diagnosis`, `hba1c`); when the patient has type 2
    diabetes and either is missing it is imputed at the derivation-cohort
    median and reported in `imputed_fields`.

    There is deliberately no cholesterol field (SCORE2-HF uses neither total
    nor HDL cholesterol) and no atrial fibrillation field (that predictor
    belongs to SMART2-HF, the secondary-prevention model).
    """

    age: float = Field(
        ...,
        ge=MIN_AGE,
        le=MAX_AGE,
        description=(
            "Age in years (40-84, the range of the official SCORE2-HF "
            "calculator). The 30-year estimate is only available at ages "
            "40-59."
        ),
    )
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female); all coefficients are sex-specific.",
    )
    systolic_bp: float = Field(
        ...,
        ge=100,
        le=200,
        description=(
            "Systolic blood pressure in mmHg (100-200). Enters as "
            "(sbp - 120)/20, interacted with age and with antihypertensive "
            "use."
        ),
    )
    bmi: float = Field(
        ...,
        ge=15,
        le=65,
        description=(
            "Body mass index in kg/m2 (15-65). Enters as (bmi - 25)/5 with a "
            "quadratic term whose sign differs by sex."
        ),
    )
    current_smoking: bool = Field(
        ...,
        description=(
            "Current smoker. The model contrasts current smoking against "
            "everything else, so former and never smokers are both False."
        ),
    )
    antihypertensive_medication: bool = Field(
        ...,
        description=(
            "Currently taking antihypertensive medication. This is medication "
            "use, NOT a diagnosis of hypertension: a patient with "
            "lifestyle-controlled hypertension who is not on treatment is "
            "False. Interacted with age and with systolic blood pressure."
        ),
    )
    egfr: float = Field(
        ...,
        ge=MIN_EGFR,
        le=MAX_EGFR,
        description=(
            "Estimated GFR in mL/min/1.73 m2, calculated with the CKD-EPI 2021 "
            "creatinine-based equation (race-free). Note that SCORE2-Diabetes "
            "and SMART2-HF specify CKD-EPI 2009. Range 30-150: the 2026 "
            "ESC/ERA CKD guideline Table 4 states these scores are not for use "
            "in patients with kidney failure."
        ),
    )
    diabetes: bool = Field(
        ...,
        description=(
            "History of type 2 diabetes mellitus (self-report and/or "
            "biochemistry/treatment). The model has no representation of type "
            "1 diabetes."
        ),
    )
    age_at_diabetes_diagnosis: float | None = Field(
        None,
        ge=20,
        le=MAX_AGE,
        description=(
            "Age at type 2 diabetes diagnosis in years (20 to current age). "
            "Used only when diabetes is True; when it is missing for a "
            "diabetic patient it is imputed at the derivation-cohort median "
            "(54 years men, 55 years women) and reported in imputed_fields. "
            "Longer duration of diabetes raises predicted HF risk."
        ),
    )
    hba1c: float | None = Field(
        None,
        ge=10,
        le=250,
        description=(
            "Glycated haemoglobin in mmol/mol (IFCC units), range 10-250. "
            "Used only when diabetes is True; when it is missing for a "
            "diabetic patient it is imputed at the derivation-cohort median "
            "(51 mmol/mol men, 52 women) and reported in imputed_fields."
        ),
    )
    region: Annotated[
        RegionRisk,
        BeforeValidator(_normalize_region),
    ] = Field(
        ...,
        description=(
            "European region cardiovascular risk category used for "
            "recalibration.\n\n"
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
    def validate_age_at_diagnosis_not_after_age(self) -> "Score2HfInput":
        """Age at type 2 diabetes diagnosis cannot exceed the patient's age.

        Mirrors the official calculator's VBA check, which raises "Current age
        cannot be less than age at diagnosis."

        Enforced only when ``diabetes`` is True. For a non-diabetic the two
        T2DM fields cannot contribute to the linear predictor at all -
        ``_resolve_t2dm_predictors`` drops them - so a stray value, even an
        impossible one, is dropped with a warning rather than blocking the
        estimate (plan Sec 2: "corrected rather than blocked"). Plan Sec 11.2,
        as amended by Sec 13.1, keeps the hard ValueError for actual diabetic
        patients.

        Note that the field's own ``ge=20``/``le=84`` bounds still reject an
        out-of-range value before this validator runs; those are the official
        calculator's input range and apply to every patient.
        """
        if (
            self.diabetes
            and self.age_at_diabetes_diagnosis is not None
            and self.age_at_diabetes_diagnosis > self.age
        ):
            raise ValueError(
                "age_at_diabetes_diagnosis cannot be greater than age "
                f"({self.age_at_diabetes_diagnosis} > {self.age})"
            )
        return self


# =========================================================
# Model arithmetic
# =========================================================

def _linear_predictor(
    *,
    sex: str,
    age: float,
    systolic_bp: float,
    bmi: float,
    current_smoking: bool,
    antihypertensive_medication: bool,
    egfr: float,
    diabetes: bool,
    age_at_diabetes_diagnosis: float | None,
    hba1c: float | None,
) -> float:
    """SCORE2-HF linear predictor: sum of (transformed risk factor x log SHR).

    Supplementary Methods Table 1, section 1. The two diabetes-specific terms
    (age at diagnosis, HbA1c and the HbA1c x age interaction) contribute only
    when the patient has type 2 diabetes.
    """
    c = _MODEL_COEFFICIENTS[sex]

    cage = (age - _AGE_CENTER) / _AGE_SCALE
    csbp = (systolic_bp - _SBP_CENTER) / _SBP_SCALE
    cbmi = (bmi - _BMI_CENTER) / _BMI_SCALE
    clnegfr = (math.log(egfr) - _LN_EGFR_CENTER) / _LN_EGFR_SCALE

    smallbin = 1.0 if current_smoking else 0.0
    hypdbin = 1.0 if antihypertensive_medication else 0.0
    hxdiabbin = 1.0 if diabetes else 0.0

    lp = (
        c["age"] * cage
        + c["smoking"] * smallbin
        + c["antihypertensive"] * hypdbin
        + c["sbp"] * csbp
        + c["bmi"] * cbmi
        + c["bmi_sq"] * cbmi * cbmi
        + c["diabetes"] * hxdiabbin
        + c["ln_egfr"] * clnegfr
        + c["ln_egfr_sq"] * clnegfr * clnegfr
        + c["sbp_x_antihypertensive"] * csbp * hypdbin
        + c["smoking_x_age"] * cage * smallbin
        + c["sbp_x_age"] * cage * csbp
        + c["diabetes_x_age"] * cage * hxdiabbin
        + c["antihypertensive_x_age"] * cage * hypdbin
        + c["bmi_x_age"] * cage * cbmi
        + c["ln_egfr_x_age"] * cage * clnegfr
    )

    if diabetes and age_at_diabetes_diagnosis is not None and hba1c is not None:
        cagediab = (age_at_diabetes_diagnosis - _DIABETES_AGE_CENTER) / _DIABETES_AGE_SCALE
        chba1c = (hba1c - _HBA1C_CENTER) / _HBA1C_SCALE
        lp += (
            c["diabetes_age_at_diagnosis"] * cagediab
            + c["hba1c"] * chba1c
            + c["hba1c_x_age"] * cage * chba1c
        )

    return lp


def _uncalibrated_risk(sex: str, linear_predictor: float) -> float:
    """Uncalibrated 10-year risk: 1 - baseline_survival ** exp(LP).

    A probability, not a percentage.
    """
    return 1.0 - _BASELINE_SURVIVAL[sex] ** math.exp(linear_predictor)


def _calibrated_risk(
    uncalibrated: float, *, region: str, sex: str, horizon: str
) -> float:
    """Region- and horizon-specific recalibration, as a probability.

    calibrated = 1 - exp(-exp(scale1 + scale2 * ln(-ln(1 - uncalibrated_10y))))

    `horizon` is "10" or "30"; both consume the same uncalibrated 10-year risk.
    """
    scales = _REGION_CALIBRATION[region][sex][horizon]
    transformed = math.log(-math.log(1.0 - uncalibrated))
    return 1.0 - math.exp(-math.exp(scales["scale1"] + scales["scale2"] * transformed))


def _resolve_t2dm_predictors(
    p: Score2HfInput,
) -> tuple[float | None, float | None, Dict[str, float]]:
    """Apply the T2DM imputation policy and report what was imputed.

    Returns (age_at_diabetes_diagnosis, hba1c, imputed_fields). For a
    non-diabetic patient the two fields are dropped even if supplied, so they
    cannot contribute to the linear predictor.
    """
    if not p.diabetes:
        return None, None, {}

    medians = _T2DM_MEDIANS[p.sex]
    imputed: Dict[str, float] = {}

    age_at_diagnosis = p.age_at_diabetes_diagnosis
    if age_at_diagnosis is None:
        # Never above the patient's current age.
        age_at_diagnosis = min(medians["age_at_diabetes_diagnosis"], p.age)
        imputed["age_at_diabetes_diagnosis"] = age_at_diagnosis

    hba1c = p.hba1c
    if hba1c is None:
        hba1c = medians["hba1c"]
        imputed["hba1c"] = hba1c

    return age_at_diagnosis, hba1c, imputed


# =========================================================
# Result model
# =========================================================

class Score2HfResult(CalculatorResult):
    """Result of the SCORE2-HF incident heart failure risk calculation.

    Extends the shared CalculatorResult with the two things a single `score`
    cannot carry: the second published horizon, and an explicit record of which
    type 2 diabetes predictors were assumed rather than measured.
    """

    """Calibrated 30-year incident HF risk in percent.

    None (with a warning) at age 60 and above: SCORE2-HF estimates 30-year
    risk only for individuals aged 40-59.
    """
    risk_30y_pct: float | None
    """T2DM-only predictors that were imputed, and the value used, e.g.
    {"hba1c": 52.0, "age_at_diabetes_diagnosis": 55.0}. Empty when nothing was
    imputed."""
    imputed_fields: Dict[str, float] = {}
    """Non-blocking notes: imputed T2DM details, T2DM details ignored for a
    non-diabetic, 30-year horizon unavailable at age >=60, implausibly high
    result, do-not-sum-with-SCORE2."""
    warnings: list[str] = []


# =========================================================
# Calculator
# =========================================================

class Score2HfCalculator(BaseCalculator[Score2HfInput]):
    """SCORE2-HF risk calculator for incident heart failure in primary prevention.

    Runs one sex-specific linear predictor per patient, converts it to an
    uncalibrated 10-year risk through the model's baseline survival, then
    applies the region- and horizon-specific recalibration. The competing risk
    of non-HF death is already handled inside the subdistribution coefficients
    and the recalibration, so no lifetable is needed at use time.
    """

    @property
    def name(self) -> str:
        return "score2_hf"

    @property
    def description(self) -> str:
        return (
            "SCORE2-HF estimates the 10-year risk of incident heart failure "
            "(fatal or non-fatal, any ejection fraction) in adults aged 40-84 "
            "WITHOUT previous cardiovascular disease or heart failure, and the "
            "30-year risk for those aged 40-59. Primary prevention companion "
            "to score2, score2_op and score2_diabetes, which predict "
            "atherothrombotic CVD, and distinct from smart2_hf, which predicts "
            "incident HF in people who already have ASCVD. Needs age, sex, "
            "systolic blood pressure, BMI, current smoking, antihypertensive "
            "medication use, eGFR (CKD-EPI 2021), type 2 diabetes status and "
            "European risk region; for diabetic patients, age at diabetes "
            "diagnosis and HbA1c are used when available and otherwise imputed "
            "at cohort medians. No cholesterol input. Do not sum the HF risk "
            "with a SCORE2 CVD risk. No guideline risk categories exist, so "
            "risk_level is 'Not available'; the publication discusses a "
            "descriptive 10% 10-year HF risk threshold without attaching an "
            "action to it."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "percentage"

    def get_input_model(self) -> type[Score2HfInput]:
        return Score2HfInput

    def _calculate_from_validated(
        self, validated_input: Score2HfInput
    ) -> Score2HfResult:
        """Compute the SCORE2-HF risk from validated input."""
        p = validated_input
        age_at_diagnosis, hba1c, imputed_fields = _resolve_t2dm_predictors(p)

        lp = _linear_predictor(
            sex=p.sex,
            age=p.age,
            systolic_bp=p.systolic_bp,
            bmi=p.bmi,
            current_smoking=p.current_smoking,
            antihypertensive_medication=p.antihypertensive_medication,
            egfr=p.egfr,
            diabetes=p.diabetes,
            age_at_diabetes_diagnosis=age_at_diagnosis,
            hba1c=hba1c,
        )
        uncalibrated = _uncalibrated_risk(p.sex, lp)

        risk_10y = _calibrated_risk(
            uncalibrated, region=str(p.region), sex=p.sex, horizon="10"
        ) * 100
        risk_30y: float | None = None
        if p.age <= MAX_AGE_30Y:
            risk_30y = _calibrated_risk(
                uncalibrated, region=str(p.region), sex=p.sex, horizon="30"
            ) * 100

        return Score2HfResult(
            score=round(risk_10y, 2),
            score_type=self.score_unit,
            risk_level=self._get_risk_level(risk_10y, validated_input=p),
            risk_30y_pct=round(risk_30y, 2) if risk_30y is not None else None,
            imputed_fields=imputed_fields,
            warnings=self._build_warnings(p, risk_10y, risk_30y, imputed_fields),
        )

    def _build_warnings(
        self,
        p: Score2HfInput,
        risk_10y: float,
        risk_30y: float | None,
        imputed_fields: Dict[str, float],
    ) -> list[str]:
        """Non-blocking notes about the prediction (never exceptions)."""
        warnings: list[str] = []

        if imputed_fields:
            details = ", ".join(
                f"{field.replace('_', ' ')} {value:g}"
                for field, value in sorted(imputed_fields.items())
            )
            warnings.append(
                f"Type 2 diabetes details were not supplied and were imputed "
                f"at derivation-cohort medians ({details}). Supply "
                f"age_at_diabetes_diagnosis and hba1c for a patient-specific "
                f"estimate; imputation can understate risk by several "
                f"percentage points in long-duration or poorly controlled "
                f"diabetes."
            )

        if not p.diabetes and (
            p.age_at_diabetes_diagnosis is not None or p.hba1c is not None
        ):
            warnings.append(
                "Diabetes is False, so the supplied type 2 diabetes details "
                "(age_at_diabetes_diagnosis, hba1c) were ignored."
            )

        if risk_30y is None:
            warnings.append(
                "No 30-year estimate: SCORE2-HF reports 30-year heart failure "
                "risk only for individuals aged 40-59."
            )

        if risk_10y >= _SATURATION_WARNING_PCT:
            warnings.append(
                "Predicted 10-year risk is at or near the ceiling of the "
                "scale, which indicates an input combination outside the "
                "model's plausible range; at this level the 30-year estimate "
                "can fall below the 10-year one and region ordering can "
                "invert."
            )

        warnings.append(
            "Do not sum this heart failure risk with a SCORE2, SCORE2-OP or "
            "SCORE2-Diabetes CVD risk: the 2026 ESC/ERA CKD guideline Table 4 "
            "and the SCORE2-HF paper both warn that combined estimates from "
            "separate equations could be inflated."
        )
        return warnings

    def _get_risk_level(
        self, score: float, *, validated_input: Score2HfInput | None = None
    ) -> str:
        """No risk categories are defined for SCORE2-HF.

        Neither the publication nor the 2026 ESC HF / CKD guidelines define
        cut-offs, and 2026 HF Table ILT1 assigns no recommendation to HF risk
        scores. The paper uses a >=10% 10-year HF risk descriptively when
        characterising populations, without attaching a clinical action to it.
        """
        return "Not available"
