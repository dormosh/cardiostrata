"""Framingham Risk Score (Hard Coronary Heart Disease) calculator implementation.

Uses the direct log-linear regression formula with β coefficients.

One measure is returned: `hard_chd_risk_10y`, the 10-year risk of a hard coronary
heart disease event in percent at 2 dp, banded `low` / `moderate` / `high` against
the 10% and 20% thresholds the score has always been read against. Those thresholds
have no ESC corpus node — the audit records no ESC anchor for this score — so the
`Guideline` carries `episode: null` plus the primary publication and every result
emits a `no_esc_anchor` warning (design §16 step 4). `guideline.bands` states where
the ladder comes from anyway: the NCEP ATP III 10-year categories, with the two
corpus passages that mention the score named as mentions and neither offered as a
band source.

The module keeps its `max(0.0, min(1.0, risk_probability))` guard untouched, but the
guard is inert for every input the model accepts: `1 - S ** exp(L)` with `0 < S < 1`
and `exp(L) > 0` is confined to `(0, 1]`, so it can never change a number. Design
§9.4 triggers the disclosure on the value rather than on the presence of a clamp,
so a reported value at or above 95% is named by a `saturation_risk` warning, and
`result_clamped` would appear only on the branch where the guard actually bites —
which the migration sweep found in 0 of 302,400 accepted inputs.

Reference: D'Agostino et al. Circulation 2008;117:743-753
"""

import math
from typing import Any, Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline, Warning


# =========================================================
# FRAMINGHAM HARD CHD MODEL COEFFICIENTS
# =========================================================
# β coefficients for the log-linear regression model.
#
# Men:
#   L = β·ln(Age) + β·ln(TC) + β·ln(HDL) + β·ln(SBP) + β·BP_treated
#       + β·Smoker + β·ln(Age)×ln(TC) + β·ln(Age)×Smoker
#       + β·ln(Age)×ln(Age) + intercept
#   P = 1 - 0.9402 ** exp(L)
#
# Women:
#   L = β·ln(Age) + β·ln(TC) + β·ln(HDL) + β·ln(SBP) + β·BP_treated
#       + β·Smoker + β·ln(Age)×ln(TC) + β·ln(Age)×Smoker + intercept
#   P = 1 - 0.98767 ** exp(L)
#
# Note: For the ln(Age)×Smoker interaction:
#   Men:   if age > 70, use ln(70) × Smoker
#   Women: if age > 78, use ln(78) × Smoker

_FRAMINGHAM_COEFFICIENTS: Dict[str, Dict[str, float]] = {
    "male": {
        "ln_age": 52.00961,
        "ln_tc": 20.014077,
        "ln_hdl": -0.905964,
        "ln_sbp": 1.305784,
        "bp_treated": 0.241549,
        "smoker": 12.096316,
        "ln_age_ln_tc": -4.605038,
        "ln_age_smoker": -2.84367,
        "ln_age_ln_age": -2.93323,
        "intercept": -172.300168,
        "baseline_survival": 0.9402,
    },
    "female": {
        "ln_age": 31.764001,
        "ln_tc": 22.465206,
        "ln_hdl": -1.187731,
        "ln_sbp": 2.552905,
        "bp_treated": 0.420251,
        "smoker": 13.07543,
        "ln_age_ln_tc": -5.060998,
        "ln_age_smoker": -2.996945,
        "intercept": -146.5933061,
        "baseline_survival": 0.98767,
    },
}

# Age caps for the ln(Age) × Smoker interaction
_SMOKER_AGE_CAP: Dict[str, int] = {
    "male": 70,
    "female": 78,
}


# =========================================================
# FRAMINGHAM HARD CHD INPUT MODEL
# =========================================================

class FraminghamHardCHDInput(CalculatorInput):
    """Input model for Framingham Hard CHD score calculator.

    Validated for ages 20-79.
    """

    age: int = Field(..., ge=20, le=79, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
    smoker: bool = Field(..., title="Current smoking", description="Current smoking status")
    total_cholesterol: float = Field(
        ...,
        ge=100,
        le=500,
        title="Total cholesterol",
        description="Total cholesterol in mg/dL",
        json_schema_extra={"units": "mg/dL"},
    )
    hdl_cholesterol: float = Field(
        ...,
        ge=1,
        le=150,
        title="HDL cholesterol",
        description="HDL cholesterol in mg/dL",
        json_schema_extra={"units": "mg/dL"},
    )
    systolic_bp: float = Field(
        ...,
        ge=70,
        le=250,
        title="Systolic blood pressure",
        description="Systolic blood pressure in mmHg",
        json_schema_extra={"units": "mmHg"},
    )
    bp_medication: bool = Field(..., title="Blood pressure medication", description="Whether the patient is on blood pressure medication")


# =========================================================
# FRAMINGHAM HARD CHD CALCULATOR
# =========================================================

# Appendix A fixes the key (`hard_chd_risk_10y`), the horizon (`10y`), the 2 dp
# precision and the ladder `low`/None - `moderate`/10.0 - `high`/20.0. Both floors
# are inclusive, which is what the deleted `_get_risk_level` already did (`>= 10.0`,
# `>= 20.0`), so no floor needed restating on the grid (design §6.3).
HARD_CHD_RISK_10Y = MeasureSpec(
    key="hard_chd_risk_10y",
    label="10-year risk of hard coronary heart disease",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="hard_coronary_heart_disease",
    precision=2,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="moderate", at_least=10.0),
            Band(slug="high", at_least=20.0),
        ]
    ),
)


# Design §9.4's shared saturation threshold: a survival-complement estimate at or
# above this value marks an input combination outside the range the model was
# fitted to, not a measurable difference from a lower-risk patient.
_SATURATION_WARNING_PCT = 95.0


def _no_esc_anchor_warning() -> Warning:
    """Say out loud that this score has no ESC anchor (design §16 step 4).

    `guideline.episode` is null, so the only source the envelope carries is the
    publication. The warning names where the band ladder comes from instead, since
    a caller reading `band_thresholds: [10.0, 20.0]` is owed the fact that no ESC
    corpus table states them.
    """
    return Warning(
        code="no_esc_anchor",
        message=(
            "framingham_hard_chd has no ESC guideline anchor: guideline.episode is "
            "null and guideline.primary_publication carries D'Agostino 2008. The "
            "10% / 20% band thresholds are the NCEP ATP III 10-year categories, not "
            "ESC-published cut-offs, and the score is superseded in Europe by the "
            "SCORE2 family."
        ),
    )


def _saturation_disclosures(reported_value: float, clamp_bit: bool) -> list[Warning]:
    """The §9.4 disclosure for a saturated value, or none below the threshold.

    Two branches, never both for the same key: `result_clamped` where the module's
    `[0, 1]` guard changed the number, `saturation_risk` where it did not. The
    trigger is the value the caller is shown, not the presence of a `min`/`max` in
    the source — the concern is a saturated equation being reported as a plain
    measurement. For this model only the second branch is reachable: `1 - S ** exp(L)`
    with `0 < S < 1` never leaves `(0, 1]`, which the migration sweep confirms over
    every accepted input, and `TestClampIsInert` pins it.
    """
    if reported_value < _SATURATION_WARNING_PCT:
        return []
    if clamp_bit:
        return [
            Warning(
                code="result_clamped",
                message=(
                    f"{HARD_CHD_RISK_10Y.key}: the model returned a probability "
                    "outside [0, 1] and the module's guard clamped it to the nearest "
                    "bound. The reported value is the clamp, not a measurement: the "
                    "log-linear equation saturates at or above 95% for input "
                    "combinations outside the range the model was fitted to. Do not "
                    "read it as a treatment decision threshold."
                ),
            )
        ]
    return [
        Warning(
            code="saturation_risk",
            message=(
                f"{HARD_CHD_RISK_10Y.key}: predicted risk is at or above "
                f"{_SATURATION_WARNING_PCT:g}%. The module's [0, 1] guard did not "
                "change this number, but `1 - S ** exp(L)` saturates as the linear "
                "predictor grows, so a value this high marks an input combination "
                "outside the range the model was fitted to rather than a measurable "
                "difference from a patient at 90%. Do not read it as a treatment "
                "decision threshold."
            ),
        )
    ]


class FraminghamHardCHDCalculator(BaseCalculator[FraminghamHardCHDInput]):
    """Framingham Risk Score for hard coronary heart disease.

    Uses the direct log-linear regression formula with β coefficients
    to estimate 10-year risk of hard coronary heart disease events, returned
    as one measure banded against the 10% and 20% thresholds.
    """

    # No ESC corpus episode defines this score or its cut-offs (audit §3: episode
    # `—`, definition/band/recommendation all ❓). Design §16 step 4 therefore puts
    # the primary publication here and leaves `episode`, `definition` and
    # `recommendation` null; every result carries a `no_esc_anchor` warning saying
    # so. The 10% / 20% thresholds are the NCEP ATP III categories the deleted
    # `_get_risk_level` docstring cited, and they are named in that warning rather
    # than cited to a node that does not exist.
    #
    # Task 6 fills `bands` with that provenance rather than leaving it null, and
    # the node ids it names are corpus **mentions**, not sources for the ladder:
    # the only place the corpus puts a number beside the Framingham score is
    # `ehy339` Sec 8.1.2, which lists "a Framingham 10 year coronary risk score
    # >20%" among the features associated with resistant hypertension - another
    # outcome, another use, no band for this measure.
    #
    # Task 29 searched all 42 episodes. The Framingham score appears only as a
    # comparator, never as a definition or a threshold we implement: `ehae177`
    # `chk_029_06_0962e8f0` ("adding the Framingham Risk Score to the functional
    # test result improved its prognostic value"), `ehae177` `chk_084_02_d7a06f8e`,
    # `ehae179` `chk_013_01_e42cf959` (lists it among traditional risk-factor tools),
    # `ehy339` `chk_079_03_c94b0083` ("a Framingham 10 year coronary risk score
    # >20%" as a feature of pseudo-resistant hypertension — a different outcome, a
    # different use, and no action). The nulls are checked, not unsearched.
    guideline = Guideline(
        bands=(
            "no ESC node bands this score. The corpus's only numeric Framingham "
            "threshold is chk_079_03_c94b0083 (ehy339 Sec 8.1.2), which lists 'a "
            "Framingham 10 year coronary risk score >20%' among the features "
            "associated with resistant hypertension - a different outcome, a "
            "different use, and no category for this measure; "
            "chk_013_01_e42cf959 (ehae179 Sec 4.2) names Framingham only as one "
            "of the traditional risk-factor tools. The 10% / 20% ladder is the "
            "NCEP ATP III 10-year category scheme the score has always been read "
            "against, not an ESC threshold"
        ),
        primary_publication=(
            "D'Agostino RB Sr, Vasan RS, Pencina MJ, et al. General cardiovascular "
            "risk profile for use in primary care: the Framingham Heart Study. "
            "Circulation 2008;117(6):743-753. doi:10.1161/CIRCULATIONAHA.107.699579. "
            "PMID 18212285."
        ),
    )
    measures = (HARD_CHD_RISK_10Y,)
    headline = "hard_chd_risk_10y"

    @property
    def name(self) -> str:
        return "framingham_hard_chd"

    @property
    def description(self) -> str:
        return (
            "Framingham Risk Score calculates the 10-year risk of hard coronary heart disease "
            "using a log-linear regression model. Validated for ages 20-79. The result is one "
            "measure, hard_chd_risk_10y, banded low (<10%) / moderate (10-20%) / high (>=20%)."
        )

    def get_input_model(self) -> type[FraminghamHardCHDInput]:
        return FraminghamHardCHDInput

    def _compute(self, validated_input: FraminghamHardCHDInput) -> Computation:
        """Compute the Framingham Hard CHD 10-year risk from validated input.

        The arithmetic is untouched by the migration: the same coefficient table,
        the same age-capped `ln(Age) x Smoker` interaction, the same male-only
        `ln(Age)^2` term, the same `1 - baseline_survival ** exp(L)` and the same
        `max(0.0, min(1.0, risk_probability))` guard. What leaves is the
        `round(risk_percent, 2)` and the `_get_risk_level` branch, because the base
        rounds to the declared 2 dp precision and bands the rounded value (design
        §10.1, §6.3.1). The guard's result is compared to the value before it so the
        §9.4 disclosure can say whether the clamp bit.
        """
        sex = validated_input.sex
        c = _FRAMINGHAM_COEFFICIENTS[sex]

        age = validated_input.age
        total_cholesterol = validated_input.total_cholesterol
        hdl_cholesterol = validated_input.hdl_cholesterol
        systolic_bp = validated_input.systolic_bp
        bp_treated = 1 if validated_input.bp_medication else 0
        smoker = 1 if validated_input.smoker else 0

        # Log-transformed variables
        ln_age = math.log(age)
        ln_tc = math.log(total_cholesterol)
        ln_hdl = math.log(hdl_cholesterol)
        ln_sbp = math.log(systolic_bp)

        # Age-capped ln(Age) for smoker interaction
        age_cap = _SMOKER_AGE_CAP[sex]
        ln_age_for_smoker = math.log(min(age, age_cap)) if smoker else ln_age

        # Build linear predictor L
        L = (
            c["ln_age"] * ln_age
            + c["ln_tc"] * ln_tc
            + c["ln_hdl"] * ln_hdl
            + c["ln_sbp"] * ln_sbp
            + c["bp_treated"] * bp_treated
            + c["smoker"] * smoker
            + c["ln_age_ln_tc"] * ln_age * ln_tc
            + c["ln_age_smoker"] * ln_age_for_smoker * smoker
            + c["intercept"]
        )

        # Add ln(Age)×ln(Age) term for men only
        if sex == "male":
            L += c["ln_age_ln_age"] * ln_age * ln_age

        # Compute 10-year risk probability
        # P = 1 - baseline_survival ** exp(L)
        baseline_survival = c["baseline_survival"]
        risk_probability = 1.0 - baseline_survival ** math.exp(L)

        # Clamp to [0, 1] to guard against numerical edge cases
        clamped_probability = max(0.0, min(1.0, risk_probability))
        clamp_bit = clamped_probability != risk_probability
        risk_probability = clamped_probability
        risk_percent = risk_probability * 100.0

        return Computation(
            values={"hard_chd_risk_10y": risk_percent},
            warnings=[
                _no_esc_anchor_warning(),
                *_saturation_disclosures(
                    round(risk_percent, HARD_CHD_RISK_10Y.precision), clamp_bit
                ),
            ],
        )