"""SCORE2-Diabetes risk calculator implementation.

The 2023 ESC Guidelines for the management of cardiovascular disease in patients
with diabetes (`ehad192`) recommend this model for adults with type 2 diabetes
aged 40-69 without ASCVD or severe target-organ damage.

Formula:
    10-year risk = 1 - (baseline_survival) ^ exp(x)

    Calibrated 10-year risk, % = [1 - exp(-exp(scale1 + scale2 * ln(-ln(1 - risk))))] * 100

where x = Σ[β * (transformed variables)] including interaction terms.

Reference: SCORE2-Diabetes (ESC 2023, `ehad192`)

One measure is returned: `cvd_risk_10y`, the 10-year risk of fatal and non-fatal
CVD in percent at 2 dp, banded `low` / `moderate` / `high` / `very_high` against the
5 / 10 / 20 cut-offs this calculator has always used. The ladder is not age-
stratified, unlike `score2`: one ladder covers the whole accepted 18-69 range.
That range is wider than the guideline's: `ehad192` recommends the model for ages
40-69, so a call for someone under 40 is answered with the estimate plus an
`extrapolated_predictor` warning naming the guideline's range rather than a quiet
number.

The module keeps its `max(0.0, min(100.0, risk))` guard untouched, but the guard is
inert for every input the model accepts that completes at all: `1 - exp(-exp(a))` is
confined to `[0, 1]` for every finite `a`, so it can never change a number. Design
§9.4 triggers the disclosure on the value rather than on the presence of a clamp, so
a reported value at or above 95% is named by a `saturation_risk` warning, and
`result_clamped` would appear only on the branch where the guard actually bites —
which the migration sweep found in 0 of 491,520 accepted inputs. (5,336 of those
inputs raise `ValueError: math domain error` before the guard is reached, because
`math.log(1 - uncalibrated_risk)` is undefined once the uncalibrated risk reaches 1.0
exactly in binary64. That is pre-existing behaviour, unchanged by this migration, and
pinned by tests/test_score2_diabetes.py::TestPreExistingDomainError.)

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

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    IgnoredField,
    normalize_sex,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline, Warning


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

    Accepts ages 18-69; the guideline that recommends this model (`ehad192`)
    states the endorsed range as 40-69, and a caller below 40 gets an
    `extrapolated_predictor` warning. All clinical risk factors are required
    per the SCORE2-Diabetes reference formula. Cholesterol values must
    be in mmol/L and HbA1c in mmol/mol.
    """

    age: float = Field(
        ...,
        ge=18,
        le=69,
        title="Patient age",
        description="Patient age in years (18–69)",
        json_schema_extra={"units": "years"},
    )
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female)",
    )
    diabetes: bool = Field(
        ...,
        title="Diabetes",
        description="Diabetes status (True if diabetic, False otherwise)",
    )
    smoking: bool = Field(
        ...,
        title="Current smoking",
        description="Current smoking status (True if current smoker, False otherwise)",
    )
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
    hba1c: float = Field(
        ..., ge=20, le=200,
        title="HbA1c",
        description="HbA1c in mmol/mol (20–200)",
        json_schema_extra={"units": "mmol/mol"},
    )
    egfr: float = Field(
        ..., ge=10, le=200,
        title="Estimated glomerular filtration rate",
        description="Estimated glomerular filtration rate in mL/min/1.73m² (10–200)",
        json_schema_extra={"units": "mL/min/1.73 m2"},
    )
    age_diabetes_diagnosis: float | None = Field(
        None, ge=18, le=69,
        title="Age at diabetes diagnosis",
        description="Age at diabetes diagnosis in years (required if diabetes is True)",
        json_schema_extra={"units": "years"},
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

    @model_validator(mode="after")
    def validate_age_diabetes_diagnosis(self) -> "Score2DiabetesInput":
        """Require age_diabetes_diagnosis when diabetes is True."""
        if self.diabetes and self.age_diabetes_diagnosis is None:
            raise ValueError(
                "age_diabetes_diagnosis is required when diabetes is True"
            )
        return self


# Design §5: the diagnosis term of the linear predictor is
# `diabetes * (agediab - 50) / 5`, so with `diabetes` False a supplied
# `age_diabetes_diagnosis` changes nothing. Naming it in
# `Computation.ignored_fields` is what makes the ledger say `ignored` and the
# base emit the `predictor_ignored` warning — the same disclosure `score2_hf`
# carries for its type 2 diabetes details.
_AGE_AT_DIAGNOSIS_IGNORED_REASON = (
    "diabetes is False, so the supplied age at diabetes diagnosis was not read"
)


# =========================================================
# MEASURE DECLARATION (design §6.1, §6.3, plan Appendix A)
# =========================================================

# Appendix A fixes the key (`cvd_risk_10y`), the horizon (`10y`), the 2 dp precision
# and the ladder `low`/None - `moderate`/5.0 - `high`/10.0 - `very_high`/20.0. All
# three floors are inclusive, which is what the deleted `_get_risk_level` already
# did (`>= 5.0`, `>= 10.0`, `>= 20.0`), so none needed restating on the 2 dp grid
# (design §6.3): they are the published values themselves.
#
# The ladder is deliberately not `ByInput(field="age")` even though this calculator
# shares its measure key with `score2`. SCORE2-Diabetes publishes one set of
# categories for its whole 18-69 age range, so a 45-year-old and a 65-year-old read
# the same `[5.0, 10.0, 20.0]`; `score2` switches ladders at 50. That difference is
# pinned by tests/test_score2_diabetes.py::TestFixedLadder, and it is why there is no
# `ladder_selected` assumption on this calculator (design §6.4, §9.1).
#
# What does move is which number the floor is compared against. The base bands the
# value rounded to this measure's precision, so the band always agrees with the
# `value` and `band_thresholds` in the same payload. Pre-migration the comparison
# used the unrounded percent while the reported score was rounded, so a raw 4.9989
# displayed as 5.0 and was called `low` against a table that says 5-<10% is
# moderate. That is corrected here, upward, at all three floors.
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
            Band(slug="low", at_least=None),
            Band(slug="moderate", at_least=5.0),
            Band(slug="high", at_least=10.0),
            Band(slug="very_high", at_least=20.0),
        ]
    ),
)


# Design §9.4's shared saturation threshold: a recalibrated survival complement at
# or above this value marks an input combination outside the range the model was
# fitted to, not a measurable difference from a lower-risk patient. The top rung of
# this ladder opens at 20.0% and has no ceiling, so a reported 95% cannot be
# discriminated by the published categories.
_SATURATION_WARNING_PCT = 95.0


# The age range the recommending guideline states for this model. The input model
# is wider (18-69), because the calculator's own domain is not the guideline's
# endorsement, so the difference is disclosed on the call rather than hidden by
# refusing the input or by reporting the number silently.
_GUIDELINE_AGE_RANGE = (40, 69)


def _age_scope_warning(age: float) -> list[Warning]:
    """`extrapolated_predictor` below the age the guideline recommends the model for."""
    if age >= _GUIDELINE_AGE_RANGE[0]:
        return []
    return [
        Warning(
            code="extrapolated_predictor",
            message=(
                f"age {age:g} is below the range the recommending guideline states "
                f"for this model: chk_028_02_703db497 recommends SCORE2-Diabetes "
                f"'in individuals with T2DM aged 40–69 years without ASCVD or "
                f"severe TOD'. The estimate is returned unchanged; no ESC node "
                f"endorses the model below 40, so the number is an extrapolation "
                f"of a model fitted in middle age."
            ),
        )
    ]


def _saturation_disclosures(reported_value: float, clamp_bit: bool) -> list[Warning]:
    """The §9.4 disclosure for a saturated value, or none below the threshold.

    Two branches, never both for the same key: `result_clamped` where the module's
    `[0, 100]` guard changed the number, `saturation_risk` where it did not. The
    trigger is the value the caller is shown, not the presence of a `min`/`max` in
    the source. For this recalibration only the second branch is reachable:
    `1 - exp(-exp(a))` lies in `[0, 1]` for every finite `a`, which the migration
    sweep confirms over every accepted input that completes, and `TestClampIsInert`
    pins it.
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
                "than a measurable difference from a patient at 90%. The published "
                "categories stop discriminating above 20%. Do not read it as a "
                "treatment decision threshold."
            ),
        )
    ]


# =========================================================
# Calculator
# =========================================================

class Score2DiabetesCalculator(BaseCalculator[Score2DiabetesInput]):
    """SCORE2-Diabetes cardiovascular risk calculator for patients with diabetes.

    Estimates 10-year risk of fatal and non-fatal cardiovascular events for
    patients with diabetes based on sex, age, smoking, blood pressure,
    cholesterol, HbA1c, eGFR, and age at diabetes diagnosis, with
    region-specific recalibration. The inputs accept ages 18-69; the guideline
    recommends the model for 40-69 (`chk_028_02_703db497`).

    The result is one measure, `cvd_risk_10y`, in percent.
    """

    # Task 29 ran the design §16 procedure over `ehad192` and filled both fields
    # the audit left open. `tbl_ehad192-T7` ("Cardiovascular risk categories in
    # type 2 diabetes") prints this ladder exactly: "Low CV risk ... 10-year CVD
    # risk <5% using SCORE2-Diabetes", "Moderate ... 5 to <10%", "High ... 10 to
    # <20%", "Very high ... >=20%". `chk_028_03_7883376e` (Sec 4.1.2) is where the
    # model is described — "SCORE2-Diabetes integrates information on conventional
    # CVD risk factors (i.e. age, smoking status, systolic blood pressure [SBP], and
    # total and high-density lipoprotein [HDL]-cholesterol) with diabetes-specific
    # information" — so it is the definition node. The Class I, Level B row ("In
    # patients with T2DM without symptomatic ASCVD or severe TOD, it is recommended
    # to estimate 10-year CVD risk via SCORE2-Diabetes") was cited from
    # `tbl_ehad192-T3`, which is the guideline's "New recommendations" change table:
    # a change table records what moved between editions, it is not a live
    # recommendation. The same row is printed in the 'What to do' table
    # (`tbl_ehad192-T12`), and that is what is declared now. The section's own
    # recommendations table, `tbl_ehad192-ILT2`, was checked and does not carry the
    # SCORE2-Diabetes row, which is why T12 is cited rather than ILT2.
    # `actions` stays null: the treatment rows in this episode are
    # keyed to the CV risk categories, which severe target-organ damage or
    # established ASCVD also satisfy on their own, so no action is conditional on
    # these score thresholds alone.
    guideline = Guideline(
        episode="ehad192",
        definition="chk_028_03_7883376e",
        bands="tbl_ehad192-T7",
        # `tbl_ehad192-T3` is the 2023 guideline's "New recommendations" change
        # table: the row is real, but a change table is commentary, and the same
        # row is printed live in the 'What to do' table (T12). Recommendation
        # Table 2 — the section's own recommendations table — omits it, which is
        # why T12 is cited and not ILT2.
        recommendation=(
            "tbl_ehad192-T12 (Class I, Level B: estimate 10-year CVD risk via "
            "SCORE2-Diabetes in T2DM without symptomatic ASCVD or severe TOD; "
            "the row is absent from tbl_ehad192-ILT2); tbl_ehag098-ILT7 "
            "(Class I, Level B in CKD without symptomatic ASCVD); "
            "chk_028_02_703db497 (the guideline's own scope sentence: use of the "
            "model 'in individuals with T2DM aged 40–69 years without ASCVD or "
            "severe TOD')"
        ),
        primary_publication=(
            "SCORE2-Diabetes Working Group and the ESC Cardiovascular Risk "
            "Collaboration. SCORE2-Diabetes: 10-year cardiovascular risk estimation "
            "in type 2 diabetes: a co-authored clinical practice guideline of the "
            "ESC and the EASD. Eur Heart J 2023;44(28):2544-2556. "
            "doi:10.1093/eurheartj/ehad260. PMID 37247330."
        ),
    )
    measures = (CVD_10Y,)
    headline = "cvd_risk_10y"

    @property
    def name(self) -> str:
        return "score2_diabetes"

    @property
    def description(self) -> str:
        return (
            "SCORE2-Diabetes estimates 10-year cardiovascular risk in people with "
            "type 2 diabetes, as recommended by the 2023 ESC diabetes guideline, "
            "which states the eligible population as adults aged 40-69 without "
            "ASCVD or severe target-organ damage. This calculator also accepts "
            "ages 18-39, where no ESC guideline recommends the model: the estimate "
            "is still returned and carries an `extrapolated_predictor` warning."
        )

    def get_input_model(self) -> type[Score2DiabetesInput]:
        return Score2DiabetesInput

    def _compute(self, validated_input: Score2DiabetesInput) -> Computation:
        """Compute the SCORE2-Diabetes risk from validated input.

        Steps:
        1. Compute centered variables (cage, csbp, ctchol, chdl, ca1c, cegfr, cagediab)
        2. Compute linear predictor x = Σ[β * transformed]
        3. Compute uncalibrated 10-year risk = 1 - baseline_survival ^ exp(x)
        4. Apply region/sex calibration scales

        The arithmetic is untouched by the migration: the same centered variables,
        the same linear predictor, the same `inner_val <= 0` guard, the same
        recalibration and the same `[0, 100]` guard. What leaves is the
        `round(..., 2)` and the `_get_risk_level` branch, because the base rounds to
        the declared 2 dp precision and bands the rounded value (design §10.1,
        §6.3.1). The guard's result is compared with the value before it so the
        design §9.4 disclosure can say which branch applies.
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

        # Clamp to [0, 100] — kept byte-for-byte. The comparison only records
        # whether the guard changed anything, which is what tells design §9.4 which
        # of its two disclosures applies to this call.
        clamped_percent = max(0.0, min(100.0, calibrated_risk_percent))
        clamp_bit = clamped_percent != calibrated_risk_percent
        calibrated_risk_percent = clamped_percent

        return Computation(
            values={"cvd_risk_10y": calibrated_risk_percent},
            warnings=[
                *_age_scope_warning(validated_input.age),
                *_saturation_disclosures(
                    round(calibrated_risk_percent, CVD_10Y.precision), clamp_bit
                ),
            ],
            ignored_fields=(
                []
                if validated_input.diabetes
                else [
                    IgnoredField(
                        field="age_diabetes_diagnosis",
                        reason=_AGE_AT_DIAGNOSIS_IGNORED_REASON,
                    )
                ]
            ),
        )
