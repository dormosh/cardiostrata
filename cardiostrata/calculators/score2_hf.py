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
    - Supplementary Appendix S1 - the official Excel calculator
      SCORE2-HF_calculator.xlsm, published with ehag154 and checked against the
      author's local copy (byte-identical to the published file, md5
      2667a503e50ce8cea51a2cae8aa30866). Not
      redistributed: the workbook's origin is unestablished and ESC copyright
      materials may not be reproduced without written permission
      (THIRD_PARTY_NOTICES.md).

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
algebra (ADR-0003, the design record kept in git history at tag v0.3.0). SCORE2-HF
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
``tests/test_score2_hf.py::TestOfficialExcelParity`` and §1.5 of the design note kept
in git history at tag v0.3.0.
"""

import math
from enum import StrEnum
from typing import Annotated, Dict, Literal

from pydantic import BeforeValidator, Field, model_validator

from cardiostrata.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    IgnoredField,
    ImputedField,
    normalize_sex,
)
from cardiostrata.core.declaration import MeasureSpec, NoBandsPublished
from cardiostrata.core.envelope import Guideline, Warning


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

# The two predictors the linear predictor reads only on the diabetic branch, in
# declaration order, and the one reason they are discarded on the other branch.
# Design §5: naming them in `Computation.ignored_fields` is what makes the ledger
# say `ignored` and the base emit the `predictor_ignored` warning, and sharing one
# reason string is what makes that warning name both fields in one sentence
# (design §6.6's grouping).
_T2DM_DETAIL_FIELDS = ("age_at_diabetes_diagnosis", "hba1c")
_T2DM_IGNORED_REASON = (
    "diabetes is False, so the supplied type 2 diabetes details were not read"
)

# The cohort the medians come from, in the words a clinician reads: the paper's
# Table 1 medians are sex-specific, and so is the prose that names them.
_T2DM_COHORT_LABEL = {"male": "men", "female": "women"}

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
    median and stated as a `state="imputed"` entry of the resolved-variable
    ledger (spec §3, §4.3).

    There is deliberately no cholesterol field (SCORE2-HF uses neither total
    nor HDL cholesterol) and no atrial fibrillation field (that predictor
    belongs to SMART2-HF, the secondary-prevention model).
    """

    age: float = Field(
        ...,
        ge=MIN_AGE,
        le=MAX_AGE,
        title="Patient age",
        description=(
            "Age in years (40-84, the range of the official SCORE2-HF "
            "calculator). The 30-year estimate is only available at ages "
            "40-59."
        ),
        json_schema_extra={"units": "years"},
    )
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female); all coefficients are sex-specific.",
    )
    systolic_bp: float = Field(
        ...,
        ge=100,
        le=200,
        title="Systolic blood pressure",
        description=(
            "Systolic blood pressure in mmHg (100-200). Enters as "
            "(sbp - 120)/20, interacted with age and with antihypertensive "
            "use."
        ),
        json_schema_extra={"units": "mmHg"},
    )
    bmi: float = Field(
        ...,
        ge=15,
        le=65,
        title="Body mass index",
        description=(
            "Body mass index in kg/m2 (15-65). Enters as (bmi - 25)/5 with a "
            "quadratic term whose sign differs by sex."
        ),
        json_schema_extra={"units": "kg/m2"},
    )
    current_smoking: bool = Field(
        ...,
        title="Current smoking",
        description=(
            "Current smoker. The model contrasts current smoking against "
            "everything else, so former and never smokers are both False."
        ),
    )
    antihypertensive_medication: bool = Field(
        ...,
        title="Antihypertensive medication",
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
        title="Estimated glomerular filtration rate",
        description=(
            "Estimated GFR in mL/min/1.73 m2, calculated with the CKD-EPI 2021 "
            "creatinine-based equation (race-free). Note that SCORE2-Diabetes "
            "and SMART2-HF specify CKD-EPI 2009. Range 30-150: the 2026 "
            "ESC/ERA CKD guideline Table 4 states these scores are not for use "
            "in patients with kidney failure."
        ),
        json_schema_extra={"units": "mL/min/1.73 m2"},
    )
    diabetes: bool = Field(
        ...,
        title="Type 2 diabetes mellitus",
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
        title="Age at type 2 diabetes diagnosis",
        description=(
            "Age at type 2 diabetes diagnosis in years (20 to current age). "
            "Used only when diabetes is True; when it is missing for a "
            "diabetic patient it is imputed at the derivation-cohort median "
            "(54 years men, 55 years women) and stated as a `state=\"imputed\"` "
            "entry of the resolved-variable ledger. Longer duration of diabetes "
            "raises predicted HF risk."
        ),
        json_schema_extra={"units": "years"},
    )
    hba1c: float | None = Field(
        None,
        ge=10,
        le=250,
        title="HbA1c",
        description=(
            "Glycated haemoglobin in mmol/mol (IFCC units), range 10-250. "
            "Used only when diabetes is True; when it is missing for a "
            "diabetic patient it is imputed at the derivation-cohort median "
            "(51 mmol/mol men, 52 women) and stated as a `state=\"imputed\"` "
            "entry of the resolved-variable ledger."
        ),
        json_schema_extra={"units": "mmol/mol"},
    )
    region: Annotated[
        RegionRisk,
        BeforeValidator(_normalize_region),
    ] = Field(
        ...,
        title="European region cardiovascular risk category",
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
# MEASURE DECLARATIONS (design §6.1, plan Appendix A)
# =========================================================

# The reason the base writes into the design §6.6 standing warning. Both measures
# share it, so one warning names both keys rather than two warnings saying the
# same thing (design §6.6). The wording is the one spec §6.6 cites this module
# for, taken from the prose this module has always carried.
_NO_BANDS_REASON = (
    "neither the SCORE2-HF publication nor the 2026 ESC HF / CKD guidelines "
    "define cut-offs"
)

# Why `hf_risk_30y` can be null. Declared on the measure rather than carried per
# call because the published age domain is a property of the model, not of the
# patient in front of the calculator (design §5.4).
_NULL_30Y_REASON = "the 30-year calibration is published only for ages 40-59"

# Neither measure declares `actions`. 2026 HF Table ILT1 assigns no recommendation
# to HF risk scores, and the paper's >=10% 10-year HF figure is used descriptively
# when characterising populations, with no clinical action attached to it, so
# design §7's rule (no action string without a source node behind it) leaves
# `actions` null here.
HF_RISK_10Y = MeasureSpec(
    key="hf_risk_10y",
    label="10-year risk of incident heart failure",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="incident_heart_failure",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)

HF_RISK_30Y = MeasureSpec(
    key="hf_risk_30y",
    label="30-year risk of incident heart failure",
    unit="percent",
    direction="higher_is_worse",
    horizon="30y",
    outcome="incident_heart_failure",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
    null_reason=_NULL_30Y_REASON,
)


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
# Calculator
# =========================================================


class Score2HfCalculator(BaseCalculator[Score2HfInput]):
    """SCORE2-HF risk calculator for incident heart failure in primary prevention.

    Runs one sex-specific linear predictor per patient, converts it to an
    uncalibrated 10-year risk through the model's baseline survival, then
    applies the region- and horizon-specific recalibration. The competing risk
    of non-HF death is already handled inside the subdistribution coefficients
    and the recalibration, so no lifetable is needed at use time.

    Both published horizons are measures on every call (design §5.2). Only the
    10-year one is always a number: `hf_risk_30y` is null at ages 60 and above,
    because the 30-year calibration is published only for ages 40-59, and that
    reason is declared on the measure so the base can render it (design §5.4).
    Neither measure is banded; the `NoBandsPublished` declaration makes the base
    emit the design §6.6 standing warning, which retires the sentinel string this
    module used to write itself.
    """

    # Task 29 ran the design §16 procedure. `ehag100` Sec 4.1.2 names the score
    # in prose (`chk_024_01_5845df18`: "The American Heart Association (AHA)
    # PREVENT-HF risk score and the ESC SCORE2-HF were both derived to estimate
    # risk in people without pre-existing HF over a 10-and 30-year horizon") and
    # assigns it no class — 2026 HF Table ILT1, the prevention recommendations
    # table, contains no row about risk scores at all — so that chunk is the
    # recommendation node. The node that states what the score is for is
    # `tbl_ehag098-T4` (population "Without pre-existing ASCVD", age "≥40 years",
    # outcome "Incident HF"), so it is the definition node; it carries no class,
    # which is why the class-free note moved to the chunk that discusses the
    # score. Neither node publishes risk strata, so `bands` stays null and
    # `primary_publication` carries the model's own source. T4's footnote is the
    # source of the do-not-sum warning below.
    guideline = Guideline(
        episode="ehag100",
        # Both slots sit in the declared episode. `tbl_ehag098-T4` is a table of
        # the 2026 CKD guideline, so it is cited as what it is — the table that
        # states the population and the age criterion — never as this guideline's
        # definition of the score.
        definition=(
            "chk_024_01_5845df18 (ehag100 Sec 4.1.2 names SCORE2-HF and states "
            "what it estimates: individualized HF risk in people without HF)"
        ),
        recommendation=(
            "chk_024_01_5845df18 (ehag100 Sec 4.1.2: the use of risk scores 'may "
            "be considered'; no recommendation class assigned); population, age "
            "criterion and the do-not-sum footnote are tbl_ehag098-T4 (2026 "
            "CKD/ESC-ERA Table 4)"
        ),
        primary_publication=(
            "SCORE2-HF Writing Group and European Society of Cardiology's "
            "Cardiovascular Risk Collaboration. Prediction of incident heart "
            "failure in individuals without prior cardiovascular disease: the "
            "SCORE2-HF risk model. Eur Heart J 2026;47(34):4758-4772. "
            "doi:10.1093/eurheartj/ehag154. PMID 41810943, PMC13549722."
        ),
    )
    measures = (HF_RISK_10Y, HF_RISK_30Y)
    headline = "hf_risk_10y"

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
            "both measures carry a null band and a standing warning says so; "
            "the publication discusses a descriptive 10% 10-year HF risk "
            "threshold without attaching an action to it."
        )

    def get_input_model(self) -> type[Score2HfInput]:
        return Score2HfInput

    def _compute(self, p: Score2HfInput) -> Computation:
        """Compute both SCORE2-HF horizons from validated input.

        The arithmetic is untouched by the migration: the same linear
        predictor, the same power-not-product baseline-survival step, the same
        recalibration that consumes a probability, the same 30-year calibration
        taken from the uncalibrated 10-year risk, and the same `* 100`. Only
        the two `round(..., 2)` calls leave, because the base rounds each
        measure to its declared 2 dp precision (design §10.1).
        """
        age_at_diagnosis, hba1c, imputed = _resolve_t2dm_predictors(p)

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

        return Computation(
            values={"hf_risk_10y": risk_10y, "hf_risk_30y": risk_30y},
            imputed_fields=self._imputed_records(p, imputed),
            warnings=self._build_warnings(risk_10y, risk_30y),
            ignored_fields=self._ignored_t2dm_details(p),
        )

    @staticmethod
    def _ignored_t2dm_details(p: Score2HfInput) -> list[IgnoredField]:
        """The supplied type 2 diabetes details a non-diabetic profile does not read.

        The diabetes-specific terms of the linear predictor — age at diagnosis, HbA1c
        and their interaction — apply only when `diabetes` is True, so a supplied
        value of either on a non-diabetic is discarded. Naming them here gives the
        base one source for the `ignored` ledger row and the `predictor_ignored`
        warning (design §5); the base drops the name of a field that was never
        supplied, so both can be listed whenever either one is.
        """
        if p.diabetes or all(
            getattr(p, field) is None for field in _T2DM_DETAIL_FIELDS
        ):
            return []
        return [
            IgnoredField(field=field, reason=_T2DM_IGNORED_REASON)
            for field in _T2DM_DETAIL_FIELDS
        ]

    @staticmethod
    def _imputed_records(p: Score2HfInput, imputed: Dict[str, float]) -> Dict[str, ImputedField]:
        """One `imputed` ledger entry per predictor the model had to supply (spec §4.3).

        The prose is the disclosure, and the base cannot write it: it names the
        derivation-cohort median the value came from, the sex that median was taken
        for, and the number actually used — the age-at-diagnosis median is capped at
        the patient's current age, which is why the row states the used value rather
        than the median alone. It keeps the clinical guidance the retired
        `imputed_input` warning carried, because a migration that dropped the advice
        to supply the two details would be the disclosure regression this feature
        exists to prevent.
        """
        medians = _T2DM_MEDIANS[p.sex]
        cohort = _T2DM_COHORT_LABEL[p.sex]
        records: Dict[str, ImputedField] = {}

        for field, value in sorted(imputed.items()):
            median = medians[field]
            # The scale comes from the input model's own declaration, so the prose
            # cannot drift from it.
            unit = Score2HfInput.model_fields[field].json_schema_extra["units"]
            origin = f"the derivation-cohort median for {cohort} ({median:g} {unit})"
            if value < median:
                origin += f", capped at the patient's age of {p.age:g} years,"
            records[field] = ImputedField(
                value=value,
                derivation=(
                    f"not supplied for a patient with type 2 diabetes, so {origin} "
                    f"was imputed in its place. Supply {field} for a "
                    f"patient-specific estimate; imputation can understate risk by "
                    "several percentage points in long-duration or poorly controlled "
                    "diabetes."
                ),
            )
        return records

    def _build_warnings(self, risk_10y: float, risk_30y: float | None) -> list[Warning]:
        """Non-blocking notes about the prediction (never exceptions).

        The prose is the same as before the migration; only the container
        changes, from a bare string to a registered code plus that message, so
        the contract suite can assert a disclosure by code instead of matching
        text (design §9.2). The `no_published_risk_categories` warning is absent
        here on purpose: the base emits it from the two `NoBandsPublished`
        declarations. The `predictor_ignored` warning is absent for the same
        reason: the base emits it from the `Computation.ignored_fields` entries
        `_ignored_t2dm_details` returns (design §5). The imputation note is absent
        because both it and the matching Assumption are retired: the
        `state="imputed"` rows `_imputed_records` produces state the numbers and
        carry the clinical guidance (spec §3).
        """
        warnings: list[Warning] = []

        if risk_30y is None:
            warnings.append(
                Warning(
                    code="value_not_available",
                    message=(
                        "No 30-year estimate: SCORE2-HF reports 30-year heart failure "
                        "risk only for individuals aged 40-59."
                    ),
                )
            )

        if risk_10y >= _SATURATION_WARNING_PCT:
            warnings.append(
                Warning(
                    code="saturation_risk",
                    message=(
                        "Predicted 10-year risk is at or near the ceiling of the "
                        "scale, which indicates an input combination outside the "
                        "model's plausible range; at this level the 30-year estimate "
                        "can fall below the 10-year one and region ordering can "
                        "invert."
                    ),
                )
            )

        warnings.append(
            Warning(
                code="do_not_sum_with_score2_cvd",
                message=(
                    "Do not sum this heart failure risk with a SCORE2, SCORE2-OP or "
                    "SCORE2-Diabetes CVD risk: the 2026 ESC/ERA CKD guideline Table 4 "
                    "and the SCORE2-HF paper both warn that combined estimates from "
                    "separate equations could be inflated."
                ),
            )
        )
        return warnings
