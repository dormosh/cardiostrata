"""SMART (Secondary Manifestations of ARTerial disease) risk calculator implementation.

Estimates 10-year cardiovascular disease risk for patients with established vascular disease.
The SMART score is the original (pre-SMART2) model that uses HDL-cholesterol and total
cholesterol directly (no log transform), with no aspirin or region recalibration terms.

Estimation of recurrent atherosclerotic cardiovascular event risk in patients with established
cardiovascular disease: the SMART risk score algorithm.

One measure is returned: `ascvd_risk_10y`, the 10-year risk in percent at 2 dp. No risk
categories are published for this score, so it is declared `NoBandsPublished` and the base
emits the design §6.6 standing warning from that declaration; the deleted `_get_risk_level`
said the same thing by returning the `"Not available"` sentinel for every input, and its own
docstring was the evidence — "Thresholds for SMART were not provided in the original
publication."

The module keeps its `max(0.0, min(100.0, risk_percent))` guard untouched, but the guard is
inert for every input the model turns into a number: `1 - 0.81066 ** e` with `e >= 0` is
confined to `[0, 1]`, so the guard can never change a value and design §9.4's
`result_clamped` branch is unreachable here. That is not a reason to stay silent about a
saturated number: §9.4 triggers the disclosure on the reported value rather than on the
presence of a clamp, so every call reporting 95% or more carries one `saturation_risk`
warning naming the measure.
"""

import math
from typing import Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import MeasureSpec, NoBandsPublished
from cardioriskmcp.core.envelope import Guideline, Warning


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

    age: float = Field(..., ge=18, le=100, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female)",
    )
    diabetes: bool = Field(..., title="Diabetes mellitus", description="Diabetes mellitus diagnosis")
    current_smoking: bool = Field(..., title="Current smoking", description="Current smoking status")
    systolic_bp: float = Field(
        ...,
        ge=50,
        le=300,
        title="Systolic blood pressure",
        description="Systolic blood pressure in mmHg",
        json_schema_extra={"units": "mmHg"},
    )
    total_cholesterol: float = Field(
        ...,
        ge=0.1,
        le=20.0,
        title="Total cholesterol",
        description="Total cholesterol in mmol/L",
        json_schema_extra={"units": "mmol/L"},
    )
    hdl_cholesterol: float = Field(
        ...,
        ge=0.1,
        le=10.0,
        title="HDL cholesterol",
        description="HDL-cholesterol in mmol/L",
        json_schema_extra={"units": "mmol/L"},
    )
    hscrp: float = Field(..., ge=0.01, le=50.0, title="hs-CRP", description="hs-CRP in mg/dL", json_schema_extra={"units": "mg/dL"})
    egfr: float = Field(
        ...,
        ge=10,
        le=150,
        title="eGFR",
        description="eGFR (CKD-EPI) in mL/min/1.73m²",
        json_schema_extra={"units": "mL/min/1.73 m2"},
    )
    years_since_first_event: float = Field(
        ...,
        ge=0,
        title="Years since first diagnosis of vascular disease",
        description="Years since first diagnosis of vascular disease",
        json_schema_extra={"units": "years"},
    )
    cad: bool = Field(..., title="Coronary artery disease", description="History of coronary artery disease")
    cevd: bool = Field(..., title="Cerebrovascular disease", description="History of cerebrovascular disease")
    aaa: bool = Field(..., title="Abdominal aortic aneurysm", description="History of abdominal aortic aneurysm")
    pad: bool = Field(..., title="Peripheral arterial disease", description="History of peripheral arterial disease")


# =========================================================
# MEASURE DECLARATION (design §6.1, §10.2; plan Appendix A)
# =========================================================

# The reason the deleted `_get_risk_level` encoded by returning an
# unavailable-category sentinel for every input. The audit's guideline table puts
# `smart`'s band source as "none published", and the 2021 ESC prevention guideline
# names the score in Sec 3.2.3 without sorting patients into categories built on it.
_NO_BANDS_REASON = (
    "the original SMART publication provides no risk-category thresholds, and the "
    "2021 ESC CVD prevention guideline references the score without stratifying it"
)

# Appendix A fixes the key (`ascvd_risk_10y`), the horizon (`10y`), the 2 dp
# precision and `NO_BANDS_PUBLISHED`; percent and `higher_is_worse` are that
# table's defaults for a risk measure. The label and outcome strings come from
# this module's own endpoint prose — "10-year absolute risk of cardiovascular
# disease events (heart attack, stroke, vascular death)" in patients with
# established disease — which is the same endpoint the key names.
ASCVD_RISK_10Y = MeasureSpec(
    key="ascvd_risk_10y",
    label="10-year risk of a recurrent atherosclerotic cardiovascular event",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="recurrent_atherosclerotic_cardiovascular_event",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)


# =========================================================
# SATURATION DISCLOSURE (design §9.4)
# =========================================================

# Design §9.4's shared threshold, taken from `score2_hf`, which has used it since
# before the migration: at or above this reported percent the survival complement
# has reached the ceiling of the probability scale, and the number is an artifact
# of the model rather than a measurement.
_SATURATION_WARNING_PCT = 95.0


def _saturation_disclosures(reported_value: float, clamp_bit: bool) -> list[Warning]:
    """The §9.4 disclosure for a saturated value, or none below the threshold.

    Two branches, never both for the same key: `result_clamped` where the module's
    `[0, 100]` guard changed the number, `saturation_risk` where it did not. The
    trigger is the value the caller is shown, not the presence of a `min`/`max` in
    the source — which matters here, because this model's most extreme accepted
    patients land at 98-100% and the guard that looks like it should cover them
    never fires. For `smart` only the second branch is reachable:
    `1 - 0.81066 ** e` with `e >= 0` lies in `[0, 1]` for every finite exponent, so
    the guard has nothing to clamp. `TestClampIsInert` pins that, and the migration
    sweep counted 0 clamp bites.

    The comparison is made on the measure's declared precision grid, because that is
    the number printed beside the disclosure: the base rounds to `spec.precision`
    before assembly (design §10.1), so a raw 94.9964 reports `95.0`.
    """
    if reported_value < _SATURATION_WARNING_PCT:
        return []
    if clamp_bit:
        return [
            Warning(
                code="result_clamped",
                message=(
                    f"{ASCVD_RISK_10Y.key}: the model returned a risk outside "
                    "[0, 100] and the module's guard clamped it to the nearest bound. "
                    "The reported value is the clamp, not a measurement: the SMART "
                    "survival complement saturates at or above 95% for input "
                    "combinations outside the range the model was fitted to. Do not "
                    "read it as a treatment decision threshold."
                ),
            )
        ]
    return [
        Warning(
            code="saturation_risk",
            message=(
                f"{ASCVD_RISK_10Y.key}: predicted risk is at or above "
                f"{_SATURATION_WARNING_PCT:g}%. The module's [0, 100] guard did not "
                "change this number, but `1 - 0.81066 ** exp(a + 2.099)` saturates as "
                "the linear predictor grows, so a value this high marks an input "
                "combination outside the range the model was fitted to rather than a "
                "measurable difference from a patient at 90%. No risk categories are "
                "published for this score, so nothing here discriminates further. Do "
                "not read it as a treatment decision threshold."
            ),
        )
    ]


# =========================================================
# SMART CALCULATOR
# =========================================================

class SmartCalculator(BaseCalculator[SmartInput]):
    """SMART (Secondary Manifestations of ARTerial disease) risk calculator.

    Estimates 10-year cardiovascular disease risk for patients with established
    vascular disease using the original SMART algorithm, and reports it as one
    measure, `ascvd_risk_10y`, in percent at 2 dp. No guideline risk categories
    exist for this score, so the measure carries a null band triple and the base
    emits the standing warning that says so. A reported value at or above 95% is
    named by a `saturation_risk` warning: the model's survival complement has run
    out of dynamic range there, and its `[0, 100]` guard never fires to say so.
    """

    # Task 29 ran the design §16 procedure over `ehab484`. The section this field
    # used to cite, `sec_019_323_cardiovascular_disease_risk_classification`, does
    # not mention SMART anywhere in its text — the citation pointed at a container,
    # not at a source. The node that names and describes the score is the chunk
    # `chk_019_22_ff92f56e`: "Risk stratification tools for secondary prevention
    # include the SMART (Secondary Manifestations of Arterial Disease) risk score
    # (available in the ESC CVD Risk app) for estimating 10-year residual CVD risk
    # in patients with stable ASCVD, defined as CAD, PAD, or cerebrovascular
    # disease". It is prose with no class attached, so it serves as both the
    # definition node and the recommendation node. `bands` stays null: no node in
    # the episode publishes categories for the original SMART score.
    guideline = Guideline(
        episode="ehab484",
        definition="chk_019_22_ff92f56e",
        recommendation=(
            "chk_019_22_ff92f56e (referenced; no recommendation class assigned "
            "to the original SMART score)"
        ),
        # The title this field carried was the SMART2 paper's title with "SMART2"
        # written as "SMART", and belonged to no article. The coefficients in this
        # module are the original SMART score's (model A), derived below; the SMART2
        # update is a separate module (`smart2`).
        primary_publication=(
            "Dorresteijn JA, Visseren FL, Wassink AM, et al. Development and "
            "validation of a prediction rule for recurrent vascular events based on "
            "a cohort study of patients with arterial disease: the SMART risk score. "
            "Heart 2013;99(12):866-872. doi:10.1136/heartjnl-2013-303640. "
            "PMID 23574971."
        ),
    )
    measures = (ASCVD_RISK_10Y,)
    headline = "ascvd_risk_10y"

    @property
    def name(self) -> str:
        return "smart"

    @property
    def description(self) -> str:
        return (
            "Calculates the SMART risk score to estimate the 10-year absolute risk of "
            "cardiovascular disease events (heart attack, stroke, vascular death) for "
            "patients with established cardiovascular disease. The result is one "
            "measure, ascvd_risk_10y, in percent at two decimals. No risk categories "
            "are published for this score, so it carries no band."
        )

    def get_input_model(self) -> type[SmartInput]:
        return SmartInput

    def _compute(self, validated_input: SmartInput) -> Computation:
        """Compute the SMART risk from validated input.

        The arithmetic is untouched by the migration: the same linear predictor, the
        same `exponent = math.exp(a + 2.099)`, the same
        `1 - math.pow(0.81066, exponent)`, the same `* 100` and the same
        `max(0.0, min(100.0, ...))` guard. What leaves is the `round(..., 2)` and the
        `_get_risk_level` call, because the base rounds to the declared 2 dp
        precision and resolves the band state from the declaration (design §10.1).
        The guard's result is compared with the value before it so design §9.4 can
        say which of its two disclosures applies to this call; the comparison changes
        no number.
        """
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

        # Clamp to valid range — kept byte-for-byte. The comparison only records
        # whether the guard changed anything, which is what tells design §9.4 which
        # of its two disclosures applies to this call.
        clamped_percent = max(0.0, min(100.0, risk_percent))
        clamp_bit = clamped_percent != risk_percent
        risk_percent = clamped_percent

        return Computation(
            values={"ascvd_risk_10y": risk_percent},
            warnings=_saturation_disclosures(
                round(risk_percent, ASCVD_RISK_10Y.precision), clamp_bit
            ),
        )
