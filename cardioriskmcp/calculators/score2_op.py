"""SCORE2-OP (Systematic COronary Risk Evaluation 2 for Older Persons) risk calculator implementation.

ESC 2021 guidelines extension for cardiovascular risk assessment in adults
aged 70 years and older.

Formula:
    10-year risk = 1 - (baseline_survival) ^ exp(x - MLP)

    Calibrated 10-year risk, % = [1 - exp(-exp(scale1 + scale2 * ln(-ln(1 - risk))))] * 100

where x = Σ[β * (transformed variables)] including interaction terms.

One measure is returned: `cvd_risk_10y`, the 10-year risk of fatal and non-fatal
CVD in percent at 2 dp, banded `low_to_moderate` / `high` / `very_high` against the
7.5% and 15.0% cut-offs ESC Table 5 publishes for the ≥70 age stratum. Unlike
`score2`, this ladder is not `ByInput`: SCORE2-OP applies to one age stratum (≥70),
so there is one ladder and no bucket to select or record (design §6.4).

The module keeps its `max(0.0, min(100.0, risk))` guard untouched, but the guard is
inert for every input the model accepts: `1 - exp(-exp(a))` is confined to `[0, 1]`
for every finite `a`, so it can never change a number. Design §9.4 triggers the
disclosure on the value rather than on the presence of a clamp, so a reported value
at or above 95% is named by a `saturation_risk` warning, and `result_clamped` would
appear only on the branch where the guard actually bites — which the migration sweep
found in 0 of 87,808 accepted inputs.
"""

from enum import StrEnum
import math
from typing import Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Action, Guideline, Warning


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

    age: float = Field(
        ...,
        ge=70,
        le=100,
        title="Patient age",
        description="Patient age in years (70–100)",
        json_schema_extra={"units": "years"},
    )
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female)",
    )
    diabetes: bool = Field(..., title="Diabetes", description="Diabetes status (True if diabetic, False otherwise)")
    smoking: bool = Field(..., title="Current smoking", description="Current smoking status (True if current smoker, False otherwise)")
    sbp: float = Field(
        ..., ge=60, le=300,
        title="Systolic blood pressure",
        description="Systolic blood pressure in mmHg (60–300)",
        json_schema_extra={"units": "mmHg"},
    )
    total_cholesterol: float = Field(
        ..., ge=1.0, le=12.0,
        title="Total cholesterol",
        description="Total cholesterol in mmol/L (1.0–12.0)",
        json_schema_extra={"units": "mmol/L"},
    )
    hdl_cholesterol: float = Field(
        ..., ge=0.1, le=5.0,
        title="HDL cholesterol",
        description="HDL cholesterol in mmol/L (0.1–5.0)",
        json_schema_extra={"units": "mmol/L"},
    )
    region: Annotated[
        RegionRisk,
        BeforeValidator(_normalize_region),
    ] = Field(
        ...,
        title="European region cardiovascular risk category",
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
# MEASURE DECLARATION (design §6.1, §6.3, plan Appendix A)
# =========================================================

# Appendix A fixes the key (`cvd_risk_10y`), the horizon (`10y`), the 2 dp precision
# and the ladder `low_to_moderate`/None - `high`/7.5 - `very_high`/15.0. Both floors
# are inclusive, which is what the deleted `_get_risk_level` already did (`>= 7.5`,
# `>= 15.0`), so neither needed restating on the 2 dp grid (design §6.3): they are
# the Table 5 values themselves, and Table 5 states the ≥70 row without age
# stratification, which is why this declaration is a plain `BandLadder` and not the
# `ByInput(field="age")` ladder its sibling `score2` carries.
#
# What does move is which number the floor is compared against. The base bands the
# value rounded to this measure's precision, so the band always agrees with the
# `value` and `band_thresholds` in the same payload. Pre-migration the comparison
# used the unrounded percent while the reported score was rounded, so a raw 7.4973
# displayed as 7.5 and was called `low to moderate` against a table that says
# 7.5-<15% is high. That is corrected here, upward, at both floors; pinned by
# tests/test_score2_op.py::TestEnvelopeShape::test_a_value_on_a_rung_floor_takes_that_rung.
CVD_10Y = MeasureSpec(
    key="cvd_risk_10y",
    label="10-year risk of fatal and non-fatal atherothrombotic CVD",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="fatal_and_non_fatal_cvd",
    precision=2,
    bands=BandLadder(
        bands=[
            Band(slug="low_to_moderate", at_least=None),
            Band(slug="high", at_least=7.5),
            Band(slug="very_high", at_least=15.0),
        ]
    ),
    # Task 29 action pass. `tbl_ehab484-T23` attaches treatment to these two
    # thresholds verbatim, in its last two rows: "Treatment of ASCVD risk factors
    # is recommended in apparently healthy people ... who are at very high CVD risk
    # (... SCORE2-OP >=15% for age >=70 years)" (Class I, Level C) and "Treatment
    # of ASCVD risk factors should be considered in apparently healthy people ...
    # who are at high CVD risk (... SCORE2-OP 7.5 to <15% for age >=70 years)"
    # (Class IIa, Level C). SCORE2-OP has one ladder, not a `ByInput` pair, so both
    # actions can be declared here — unlike `score2`, where the floors differ by age
    # band and the flat action ladder cannot carry them.
    actions=[
        Action(
            at_least=7.5,
            action="treatment of ASCVD risk factors should be considered",
            source="tbl_ehab484-T23",
            clazz="IIa",
            level="C",
        ),
        Action(
            at_least=15.0,
            action="treatment of ASCVD risk factors is recommended",
            source="tbl_ehab484-T23",
            clazz="I",
            level="C",
        ),
    ],
)


# Design §9.4's shared saturation threshold: a recalibrated survival complement at
# or above this value marks an input combination outside the range the model was
# fitted to, not a measurable difference from a lower-risk patient. Table 5's top
# rung opens at 15.0%, so a reported 95% sits more than six times above the highest
# threshold the source publishes.
_SATURATION_WARNING_PCT = 95.0


def _saturation_disclosures(reported_value: float, clamp_bit: bool) -> list[Warning]:
    """The §9.4 disclosure for a saturated value, or none below the threshold.

    Two branches, never both for the same key: `result_clamped` where the module's
    `[0, 100]` guard changed the number, `saturation_risk` where it did not. The
    trigger is the value the caller is shown, not the presence of a `min`/`max` in
    the source. For this recalibration only the second branch is reachable:
    `1 - exp(-exp(a))` lies in `[0, 1]` for every finite `a`, which the migration
    sweep confirms over every accepted input, and `TestClampIsInert` pins it.
    """
    if reported_value < _SATURATION_WARNING_PCT:
        return []
    if clamp_bit:
        return [
            Warning(
                code="result_clamped",
                message=(
                    f"{CVD_10Y.key}: the model returned a risk outside "
                    "[0, 100] and the module's guard clamped it to the nearest bound. "
                    "The reported value is the clamp, not a measurement: the "
                    "recalibrated equation saturates at or above 95% for input "
                    "combinations outside the range the model was fitted to. Do not "
                    "read it as a treatment decision threshold."
                ),
            )
        ]
    return [
        Warning(
            code="saturation_risk",
            message=(
                f"{CVD_10Y.key}: predicted risk is at or above "
                f"{_SATURATION_WARNING_PCT:g}%. The module's [0, 100] guard did not "
                "change this number, but `1 - exp(-exp(a))` saturates as the "
                "recalibrated linear predictor grows, so a value this high marks an "
                "input combination outside the range the model was fitted to rather "
                "than a measurable difference from a patient at 90%. Table 5's top "
                "rung opens at 15.0% and carries no ceiling, so it cannot "
                "discriminate here. Do not read it as a treatment decision threshold."
            ),
        )
    ]


# =========================================================
# Calculator
# =========================================================

class Score2OPCalculator(BaseCalculator[Score2OPInput]):
    """SCORE2-OP cardiovascular risk calculator for older persons (≥70 years).

    Estimates 10-year risk of fatal and non-fatal cardiovascular events for
    adults aged 70 years and older based on sex, age, diabetes, smoking,
    blood pressure, and cholesterol levels, with region-specific recalibration.

    The result is one measure, `cvd_risk_10y`, in percent.
    """

    # Audit §3 puts `score2_op` on the same row as `score2`: episode `ehab484`,
    # band source `tbl_ehab484-T5` ("Cardiovascular disease risk categories based
    # on SCORE2 and SCORE2-OP in apparently healthy people according to age"),
    # which Task 29 confirmed prints the >=70 row this ladder is built from
    # ("<7.5% / 7.5 to <15% / >=15%"), and recommendation `tbl_ehab484-T23`
    # (Class I, Level B). `chk_019_05_4691d189` is the node that states what the
    # SCORE2 family estimates, so it is the definition node.
    guideline = Guideline(
        episode="ehab484",
        definition="chk_019_05_4691d189",
        bands="tbl_ehab484-T5",
        recommendation="tbl_ehab484-T23 (Class I, Level B)",
        primary_publication=(
            "SCORE2-OP Working Group and ESC Cardiovascular Risk Collaboration. "
            "SCORE2-OP risk prediction algorithms: estimating incident "
            "cardiovascular event risk in individuals aged 70-89 years in Europe. "
            "Eur Heart J 2021;42(25):2455-2467. doi:10.1093/eurheartj/ehab312. "
            "PMID 34120185."
        ),
    )
    measures = (CVD_10Y,)
    headline = "cvd_risk_10y"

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

    def get_input_model(self) -> type[Score2OPInput]:
        return Score2OPInput

    def _compute(self, validated_input: Score2OPInput) -> Computation:
        """Compute the SCORE2-OP risk from validated input.

        Steps:
        1. Compute centered variables (cage, csbp, ctchol, chdl)
        2. Compute linear predictor x = Σ[β * transformed]
        3. Compute uncalibrated 10-year risk = 1 - baseline_survival ^ exp(x - MLP)
        4. Apply region/sex calibration scales

        The arithmetic is untouched by the migration: the same centered variables,
        the same linear predictor, the same recalibration and the same `[0, 100]`
        guard. What leaves is the `round(..., 2)` and the `_get_risk_level` branch,
        because the base rounds to the declared 2 dp precision and bands the rounded
        value (design §10.1, §6.3.1). The guard's result is compared with the value
        before it so the design §9.4 disclosure can say which branch applies.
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

        # Clamp to [0, 100] — kept byte-for-byte. The comparison only records
        # whether the guard changed anything, which is what tells design §9.4 which
        # of its two disclosures applies to this call.
        clamped_percent = max(0.0, min(100.0, calibrated_risk_percent))
        clamp_bit = clamped_percent != calibrated_risk_percent
        calibrated_risk_percent = clamped_percent

        return Computation(
            values={"cvd_risk_10y": calibrated_risk_percent},
            warnings=_saturation_disclosures(
                round(calibrated_risk_percent, CVD_10Y.precision), clamp_bit
            ),
        )