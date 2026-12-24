"""SCORE2 (Systematic COronary Risk Evaluation 2) risk calculator implementation.

ESC 2021 guidelines for coronary heart disease risk assessment in adults
aged 40-69 years.
"""

from enum import StrEnum
import math
from typing import Annotated, Dict, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import (
    Band,
    BandLadder,
    BucketLadder,
    ByInput,
    MeasureSpec,
)
from cardioriskmcp.core.envelope import Action, Guideline



# =========================================================
# SCORE2 MODEL COEFFICIENTS (ESC 2021)
# =========================================================

_MODEL_COEFFICIENTS: Dict[str, Dict[str, float]] = {
    "male": {
        "age": 0.3742,
        "smoking": 0.6012,
        "sbp": 0.2777,
        "tchol": 0.1458,
        "hdl": -0.2698,
        "age_smoking": -0.0755,
        "age_sbp": -0.0255,
        "age_tchol": -0.0281,
        "age_hdl": 0.0426,
        "baseline_survival": 0.9605,
    },
    "female": {
        "age": 0.4648,
        "smoking": 0.7744,
        "sbp": 0.3131,
        "tchol": 0.1002,
        "hdl": -0.2606,
        "age_smoking": -0.1088,
        "age_sbp": -0.0277,
        "age_tchol": -0.0226,
        "age_hdl": 0.0613,
        "baseline_survival": 0.9776,
    },
}

# Region recalibration constants: scale1 (intercept), scale2 (slope)
_REGION_CALIBRATION: Dict[str, Dict[str, Dict[str, float]]] = {
    "low": {
        "male":   {"scale1": -0.5699, "scale2": 0.7476},
        "female": {"scale1": -0.7380, "scale2": 0.7019},
    },
    "moderate": {
        "male":   {"scale1": -0.1565, "scale2": 0.8009},
        "female": {"scale1": -0.3143, "scale2": 0.7701},
    },
    "high": {
        "male":   {"scale1": 0.3207, "scale2": 0.9360},
        "female": {"scale1": 0.5710, "scale2": 0.9369},
    },
    "very_high": {
        "male":   {"scale1": 0.5836, "scale2": 0.8294},
        "female": {"scale1": 0.9412, "scale2": 0.8329},
    },
}

class RegionRisk(StrEnum):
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

class Score2Input(CalculatorInput):
    """Input model for SCORE2 coronary risk calculator.

    Valid for ages 40-69 years..
    """

    age: float = Field(
        ...,
        ge=40,
        le=69,
        title="Patient age",
        description="Patient age in years (40-69)",
        json_schema_extra={"units": "years"},
    )
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female)",
    )
    smoking: bool = Field(..., title="Current smoking", description="Current smoking status")
    sbp: float = Field(
        ...,
        ge=60,
        le=300,
        title="Systolic blood pressure",
        description="Systolic blood pressure in mmHg (60–300)",
        json_schema_extra={"units": "mmHg"},
    )
    total_cholesterol: float = Field(
        ...,
        ge=3.0,
        le=12.0,
        title="Total cholesterol",
        description="Total cholesterol in mmol/L (3.0–12.0)",
        json_schema_extra={"units": "mmol/L"},
    )
    hdl_cholesterol: float = Field(
        ...,
        ge=0.1,
        le=5.0,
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
# MEASURE DECLARATION (design §6.4, §10.3)
# =========================================================

def _age_bucket(age: float) -> str:
    """The age stratum whose ladder applies; the same `<50` test as before."""
    return "under_50" if age < 50 else "age_50_69"


# SCORE2 publishes its risk categories per age stratum, not per score, so the
# ladder is context-keyed on the required `age` input. The cut-offs are 2021 ESC
# CVD prevention Table 5 (`tbl_ehab484-T5`): <50 years 2.5 / 7.5, 50-69 years
# 5.0 / 10.0. Each is an inclusive lower bound stated on this measure's 2 dp grid
# (design §6.3), which reproduces the published "<2.5 / 2.5-<7.5 / >=7.5" and
# "<5 / 5-<10 / >=10" boundaries exactly: the old `score >= 7.5` and `score >= 10`
# tests become `at_least=7.5` and `at_least=10.0` with no floor moved.
#
# What does move is which number the floor is compared against. The base bands the
# value rounded to this measure's precision, so the band always agrees with the
# `value` and `band_thresholds` in the same payload. Pre-migration the comparison
# used the unrounded percent while the reported score was rounded, so a raw
# 7.499982 displayed as 7.5 and was called `high` against a table that says >=7.5%
# is very high. That is corrected here, upward, at all four floors; pinned by
# tests/test_score2.py::TestEnvelopeShape::test_a_value_on_a_rung_floor_takes_that_rung.
CVD_10Y = MeasureSpec(
    key="cvd_risk_10y",
    label="10-year risk of fatal and non-fatal atherothrombotic CVD",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="fatal_and_non_fatal_cvd",
    precision=2,
    bands=ByInput(
        field="age",
        bucket=_age_bucket,
        ladders={
            "under_50": BucketLadder(
                band=BandLadder(
                    bands=[
                        Band(slug="low_to_moderate", at_least=None),
                        Band(slug="high", at_least=2.5),
                        Band(slug="very_high", at_least=7.5),
                    ]
                ),
                actions=[
                    Action(
                        at_least=2.5,
                        action=(
                            "treatment of ASCVD risk factors should be considered, "
                            "taking risk modifiers, lifetime risk, treatment benefit "
                            "and patient preferences into account"
                        ),
                        source="tbl_ehab484-T23",
                        clazz="IIa",
                        level="C",
                    ),
                    Action(
                        at_least=7.5,
                        action="treatment of ASCVD risk factors is recommended",
                        source="tbl_ehab484-T23",
                        clazz="I",
                        level="C",
                    ),
                ],
            ),
            "age_50_69": BucketLadder(
                band=BandLadder(
                    bands=[
                        Band(slug="low_to_moderate", at_least=None),
                        Band(slug="high", at_least=5.0),
                        Band(slug="very_high", at_least=10.0),
                    ]
                ),
                actions=[
                    Action(
                        at_least=5.0,
                        action=(
                            "treatment of ASCVD risk factors should be considered, "
                            "taking risk modifiers, lifetime risk, treatment benefit "
                            "and patient preferences into account"
                        ),
                        source="tbl_ehab484-T23",
                        clazz="IIa",
                        level="C",
                    ),
                    Action(
                        at_least=10.0,
                        action="treatment of ASCVD risk factors is recommended",
                        source="tbl_ehab484-T23",
                        clazz="I",
                        level="C",
                    ),
                ],
            ),
        },
    ),
)


class Score2Calculator(BaseCalculator[Score2Input]):
    """SCORE2 coronary heart disease risk calculator (ESC 2021).

    Estimates 10-year risk of fatal and non-fatal coronary events for
    adults aged 40-69 years based on sex, age, smoking, blood pressure,
    and cholesterol levels, with region-specific recalibration.
    """

    # Task 29 confirmed the two citations and added the definition node.
    # `chk_019_05_4691d189` is where the guideline states what SCORE2 is ("The
    # updated SCORE algorithm - SCORE2 - used in these guidelines ... estimates an
    # individual's 10-year risk of fatal and non-fatal CVD events (myocardial
    # infarction, stroke) in apparently healthy people aged 40-69 years"),
    # `tbl_ehab484-T5` prints the age-stratified category cut-offs this ladder uses
    # (<50 years: <2.5 / 2.5 to <7.5 / >=7.5; 50-69 years: <5 / 5 to <10 / >=10),
    # and `tbl_ehab484-T23` carries the Class I, Level B estimation recommendation.
    #
    # The treatment actions `tbl_ehab484-T23` attaches to these exact thresholds are
    # declared per age bucket, not as one flat ladder: "Treatment of ASCVD risk
    # factors is recommended ... very high CVD risk (SCORE2 >=7.5% for age under 50;
    # SCORE2 >=10% for age 50-69 ...)" (Class I, Level C) and "... should be
    # considered ... high CVD risk (SCORE2 2.5 to <7.5% for age under 50; SCORE2 5
    # to <10% for age 50-69 ...)" (Class IIa, Level C). Each `ByInput` bucket carries
    # its own `BucketLadder(band=..., actions=...)` (`core/declaration.py`), so a
    # 45-year-old is asked to cross 2.5 and 7.5 and a 55-year-old 5 and 10; a flat
    # list would attach one band's threshold to the other band's patients, which is
    # why declaring both views of a bucketed measure is refused at declaration
    # (ADR-0004 known gap 2, closed 2026-12-24).
    guideline = Guideline(
        episode="ehab484",
        definition="chk_019_05_4691d189",
        bands="tbl_ehab484-T5",
        recommendation="tbl_ehab484-T23 (Class I, Level B)",
        primary_publication=(
            "SCORE2 Working Group and ESC Cardiovascular Risk Collaboration. SCORE2 "
            "risk prediction algorithms: new models to estimate 10-year risk of "
            "cardiovascular disease in Europe. Eur Heart J 2021;42(25):2439-2454. "
            "doi:10.1093/eurheartj/ehab309. PMID 34120177."
        ),
    )
    measures = (CVD_10Y,)
    headline = "cvd_risk_10y"

    @property
    def name(self) -> str:
        return "score2"

    @property
    def description(self) -> str:
        return (
            "SCORE2 (Systematic COronary Risk Evaluation 2) estimates 10-year "
            "coronary heart disease risk for patients without established ASCVD, diabetes, CKD or genetic/rarer lipid or blood-pressure disorders. Valid for ages "
            "40-69. The risk categories are age-specific: under 50 the cut-offs "
            "are 2.5% and 7.5%, at 50-69 they are 5% and 10%. Treatment of ASCVD "
            "risk factors is recommended in the very-high band and should be "
            "considered in the high band (Class I, Level C and Class IIa, Level C), "
            "with risk modifiers, lifetime risk, treatment benefit and patient "
            "preferences taken into account. The bottom rung is what the guideline "
            "calls low-to-moderate CVD risk, where risk factor treatment is "
            "generally not recommended - a floor-band statement the action ladder "
            "cannot carry, so it is stated here."
        )

    def get_input_model(self) -> type[Score2Input]:
        return Score2Input

    def _compute(self, validated_input: Score2Input) -> Computation:
        """Compute the SCORE2 10-year CVD risk percent from validated input.

        The arithmetic is untouched by the migration; only the `round()`, the band
        branch and the result model leave, because the base owns all three
        (design §10.1). The raw percent is returned unrounded.
        """
        sex = validated_input.sex
        region = validated_input.region
        c = _MODEL_COEFFICIENTS[sex]

        # =====================================================
        # TRANSFORMED VARIABLES
        # =====================================================
        cage = (validated_input.age - 60) / 5
        csbp = (validated_input.sbp - 120) / 20
        ctchol = (validated_input.total_cholesterol - 6) / 1
        chdl = (validated_input.hdl_cholesterol - 1.3) / 0.5
        smoke = 1 if validated_input.smoking else 0

        # =====================================================
        # LINEAR PREDICTOR
        # =====================================================
        lp = (
            c["age"] * cage
            + c["smoking"] * smoke
            + c["sbp"] * csbp
            + c["tchol"] * ctchol
            + c["hdl"] * chdl
            + c["age_smoking"] * cage * smoke
            + c["age_sbp"] * cage * csbp
            + c["age_tchol"] * cage * ctchol
            + c["age_hdl"] * cage * chdl
        )

        # =====================================================
        # UNCALIBRATED RISK
        # =====================================================
        baseline_survival = c["baseline_survival"]
        uncalibrated_risk = 1 - (baseline_survival ** math.exp(lp))

        # =====================================================
        # RECALIBRATION
        # =====================================================
        scales = _REGION_CALIBRATION[region][sex]
        scale1 = scales["scale1"]
        scale2 = scales["scale2"]

        recalibrated_lp = (
            scale1
            + scale2 * math.log(-math.log(1 - uncalibrated_risk))
        )
        recalibrated_risk = 1 - math.exp(-math.exp(recalibrated_lp))

        # =====================================================
        # RISK PERCENT: the base rounds it to this measure's
        # declared precision and bands it against the age ladder
        # =====================================================
        risk_percent = recalibrated_risk * 100

        return Computation(values={"cvd_risk_10y": risk_percent})
