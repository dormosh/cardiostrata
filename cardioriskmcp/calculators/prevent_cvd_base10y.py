"""PREVENT 10-year cardiovascular risk score calculator (base model).

The American Heart Association PREVENT (Prediction for Risk Evaluation and
Vascular Event Tracking) calculator estimates the 10-year risk of multiple
cardiovascular events using the base model.

All five outcome risks — total CVD, ASCVD, heart failure, CHD and stroke — are
returned as measures on every call. The base model already computes all five from
one set of predictor transformations; pre-migration four of them were thrown away
after `outcome` picked one (audit defect 3). `outcome` now moves only the
`headline` pointer (design §5.2).

Risk categories exist for ASCVD only: `low` <3% / `borderline` 3-<5% /
`intermediate` 5-<10% / `high` >=10%. The other four outcomes had no band to
return and reported an unavailable-category sentinel; they are now declared
`NoBandsPublished` and the base emits the design §6.6 standing warning for them.

Those four ASCVD rungs are the band scheme in this repository with no corroborating
source of any kind: they come from the AHA PREVENT paper and appear nowhere in the 42
ESC episodes. `guideline.bands` says that, and cites the single near-miss the corpus
holds - `ehag100` Sec 4.1.2 names the AHA **PREVENT-HF** heart-failure score beside
SCORE2-HF, which is a different instrument and prints no cut-off for these equations.

Two decisions are disclosed rather than hidden (design §9.3): `chol_unit` defaults
to `mg/dl`, so cholesterol values are read on that scale and divided by 38.67 on
the way into the equations — the per-call scale of `total_c` and `hdl_c` is ledged
in `variables[]` (design §6.3) — and `outcome` defaults to `total_cvd`, which
chooses the headline (`defaulted_selector`).

References:
    - PREVENT equations for total CVD, ASCVD, heart failure, CHD, and stroke.
      Khan, Sadiya S., et al. "Development and validation of the American Heart Association’s PREVENT equations." Circulation 149.6 (2024): 430-449.
    - Published coefficients from the original PREVENT study.
"""

import math
from enum import StrEnum
from typing import Annotated, Any, Callable, Dict, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    Derivation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import (
    Band,
    BandLadder,
    MeasureSpec,
    NoBandsPublished,
)
from cardioriskmcp.core.envelope import Assumption, Guideline, Warning


# =========================================================
# PREVENT 10-year coefficients from the published table
# =========================================================

_PREVENT_COEFFS: Dict[str, Dict[str, Dict[str, float]]] = {
    'female': {
        'total_cvd': {
            'age': 0.7939329, 'non_hdl_c': 0.0305239, 'hdl_c': -0.1606857,
            'sbp_lt_110': -0.2394003, 'sbp_gte_110': 0.3600781, 'dm': 0.8667604,
            'smoking': 0.5360739, 'egfr_lt_60': 0.6045917, 'egfr_gte_60': 0.0433769,
            'bp_tx': 0.3151672, 'statin': -0.1477655, 'bp_tx_sbp_gte_110': -0.0663612,
            'statin_non_hdl_c': 0.1197879, 'age_non_hdl_c': -0.0819715, 'age_hdl_c': 0.0306769,
            'age_sbp_gte_110': -0.0946348, 'age_dm': -0.27057, 'age_smoking': -0.078715,
            'age_egfr_lt_60': -0.1637806, 'constant': -3.307728,
        },
        'ascvd': {
            'age': 0.719883, 'non_hdl_c': 0.1176967, 'hdl_c': -0.151185,
            'sbp_lt_110': -0.0835358, 'sbp_gte_110': 0.3592852, 'dm': 0.8348585,
            'smoking': 0.4831078, 'egfr_lt_60': 0.4864619, 'egfr_gte_60': 0.0397779,
            'bp_tx': 0.2265309, 'statin': -0.0592374, 'bp_tx_sbp_gte_110': -0.0395762,
            'statin_non_hdl_c': 0.0844423, 'age_non_hdl_c': -0.0567839, 'age_hdl_c': 0.0325692,
            'age_sbp_gte_110': -0.1035985, 'age_dm': -0.2417542, 'age_smoking': -0.0791142,
            'age_egfr_lt_60': -0.1671492, 'constant': -3.819975,
        },
        'heart_failure': {
            'age': 0.8998235, 'sbp_lt_110': -0.4559771, 'sbp_gte_110': 0.3576505,
            'dm': 1.038346, 'smoking': 0.583916, 'bmi_lt_30': -0.0072294, 'bmi_gte_30': 0.2997706,
            'egfr_lt_60': 0.7451638, 'egfr_gte_60': 0.0557087, 'bp_tx': 0.3534442,
            'bp_tx_sbp_gte_110': -0.0981511, 'age_sbp_gte_110': -0.0946663, 'age_dm': -0.3581041,
            'age_smoking': -0.1159453, 'age_bmi_gte_30': -0.003878, 'age_egfr_lt_60': -0.1884289,
            'constant': -4.310409,
        },
        'chd': {
            'age': 0.7587146, 'non_hdl_c': 0.1810949, 'hdl_c': -0.2014507,
            'sbp_lt_110': -0.0881827, 'sbp_gte_110': 0.3547731, 'dm': 0.9045358,
            'smoking': 0.5410917, 'egfr_lt_60': 0.5198725, 'egfr_gte_60': 0.0325935,
            'bp_tx': 0.2010642, 'statin': -0.036195, 'bp_tx_sbp_gte_110': -0.0891238,
            'statin_non_hdl_c': 0.0750716, 'age_non_hdl_c': -0.0683256, 'age_hdl_c': 0.0484755,
            'age_sbp_gte_110': -0.0898086, 'age_dm': -0.2569041, 'age_smoking': -0.0786607,
            'age_egfr_lt_60': -0.1597513, 'constant': -4.608751,
        },
        'stroke': {
            'age': 0.6907849, 'non_hdl_c': 0.0534279, 'hdl_c': -0.1055109,
            'sbp_lt_110': -0.113078, 'sbp_gte_110': 0.3665217, 'dm': 0.8013721,
            'smoking': 0.4187039, 'egfr_lt_60': 0.4539767, 'egfr_gte_60': 0.0515087,
            'bp_tx': 0.2494624, 'statin': -0.0798829, 'bp_tx_sbp_gte_110': -0.0079039,
            'statin_non_hdl_c': 0.0833101, 'age_non_hdl_c': -0.0409242, 'age_hdl_c': 0.016994,
            'age_sbp_gte_110': -0.1191213, 'age_dm': -0.2480549, 'age_smoking': -0.0998063,
            'age_egfr_lt_60': -0.1759075, 'constant': -4.409199,
        },
    },
    'male': {
        'total_cvd': {
            'age': 0.7688528, 'non_hdl_c': 0.0736174, 'hdl_c': -0.0954431,
            'sbp_lt_110': -0.4347345, 'sbp_gte_110': 0.3362658, 'dm': 0.7692857,
            'smoking': 0.4386871, 'egfr_lt_60': 0.5378979, 'egfr_gte_60': 0.0164827,
            'bp_tx': 0.288879, 'statin': -0.1337349, 'bp_tx_sbp_gte_110': -0.0475924,
            'statin_non_hdl_c': 0.150273, 'age_non_hdl_c': -0.0517874, 'age_hdl_c': 0.0191169,
            'age_sbp_gte_110': -0.1049477, 'age_dm': -0.2251948, 'age_smoking': -0.0895067,
            'age_egfr_lt_60': -0.1543702, 'constant': -3.031168,
        },
        'ascvd': {
            'age': 0.7099847, 'non_hdl_c': 0.1658663, 'hdl_c': -0.1144285,
            'sbp_lt_110': -0.2837212, 'sbp_gte_110': 0.3239977, 'dm': 0.7189597,
            'smoking': 0.3956973, 'egfr_lt_60': 0.3690075, 'egfr_gte_60': 0.0203619,
            'bp_tx': 0.2036522, 'statin': -0.0865581, 'bp_tx_sbp_gte_110': -0.0322916,
            'statin_non_hdl_c': 0.114563, 'age_non_hdl_c': -0.0300005, 'age_hdl_c': 0.0232747,
            'age_sbp_gte_110': -0.0927024, 'age_dm': -0.2018525, 'age_smoking': -0.0970527,
            'age_egfr_lt_60': -0.1217081, 'constant': -3.500655,
        },
        'heart_failure': {
            'age': 0.8972642, 'sbp_lt_110': -0.6811466, 'sbp_gte_110': 0.3634461,
            'dm': 0.923776, 'smoking': 0.5023736, 'bmi_lt_30': -0.0485841, 'bmi_gte_30': 0.3726929,
            'egfr_lt_60': 0.6926917, 'egfr_gte_60': 0.0251827, 'bp_tx': 0.2980922,
            'bp_tx_sbp_gte_110': -0.0497731, 'age_sbp_gte_110': -0.1289201, 'age_dm': -0.3040924,
            'age_smoking': -0.1401688, 'age_bmi_gte_30': 0.0068126, 'age_egfr_lt_60': -0.1797778,
            'constant': -3.946391,
        },
        'chd': {
            'age': 0.7423283, 'non_hdl_c': 0.2572109, 'hdl_c': -0.1820374,
            'sbp_lt_110': -0.3174515, 'sbp_gte_110': 0.312778, 'dm': 0.7485249,
            'smoking': 0.3912047, 'egfr_lt_60': 0.376487, 'egfr_gte_60': 0.0193687,
            'bp_tx': 0.1588199, 'statin': -0.0494555, 'bp_tx_sbp_gte_110': -0.0577851,
            'statin_non_hdl_c': 0.0809765, 'age_non_hdl_c': -0.0517872, 'age_hdl_c': 0.0489033,
            'age_sbp_gte_110': -0.0850404, 'age_dm': -0.2107552, 'age_smoking': -0.1206397,
            'age_egfr_lt_60': -0.07795, 'constant': -4.156753,
        },
        'stroke': {
            'age': 0.722513, 'non_hdl_c': 0.0263348, 'hdl_c': -0.0248959,
            'sbp_lt_110': -0.268104, 'sbp_gte_110': 0.3474634, 'dm': 0.684699,
            'smoking': 0.3874844, 'egfr_lt_60': 0.3877827, 'egfr_gte_60': 0.0201965,
            'bp_tx': 0.232963, 'statin': -0.1178935, 'bp_tx_sbp_gte_110': 0.0120926,
            'statin_non_hdl_c': 0.155739, 'age_non_hdl_c': 0.0141928, 'age_hdl_c': -0.0111745,
            'age_sbp_gte_110': -0.1155391, 'age_dm': -0.2123743, 'age_smoking': -0.0824133,
            'age_egfr_lt_60': -0.180789, 'constant': -4.20881,
        },
    },
}


# =========================================================
# Helper functions
# =========================================================

def _round_half_up(n: float, decimals: int = 3) -> float:
    """Replicate R's round_half_up() behavior."""
    multiplier = 10 ** decimals
    return math.floor(n * multiplier + 0.5) / multiplier


def _normalize_chol_unit(v: Any) -> Literal["mg/dl", "mmol/l"]:
    """Normalize cholesterol unit field."""
    if isinstance(v, str):
        normalized = v.strip().lower().replace(" ", "_")
        if normalized in ("mg/dl", "mmol/l"):
            return normalized  # type: ignore
        # Default to mg/dl if unrecognized
        return "mg/dl"
    normalized = str(v).lower()
    if normalized in ("mg/dl", "mmol/l"):
        return normalized  # type: ignore
    return "mg/dl"


# =========================================================
# Prevent Outcome Enum
# =========================================================

class PreventOutcome(StrEnum):
    """Cardiovascular outcome types predicted by the PREVENT base model."""
    TOTAL_CVD = "total_cvd"
    ASCVD = "ascvd"
    HEART_FAILURE = "heart_failure"
    CHD = "chd"
    STROKE = "stroke"


def _normalize_outcome(value: str | PreventOutcome) -> PreventOutcome:
    """Normalize incoming outcome values."""
    if isinstance(value, PreventOutcome):
        return value
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    return PreventOutcome(normalized)


# =========================================================
# PREVENT Base Input Model
# =========================================================

class PreventCvdBase10yInput(CalculatorInput):
    """Input model for PREVENT 10-year base cardiovascular risk calculator.

    Valid for ages 30-79. Calculates 10-year risk for total CVD, ASCVD,
    heart failure, CHD, and stroke. Includes optional outcome selection (defaults to total CVD).
    """

    age: float = Field(
        ...,
        ge=30,
        le=79,
        title="Patient age",
        description="Patient age in years (30-79)",
        json_schema_extra={"units": "years"},
    )
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
    sbp: float = Field(
        ...,
        ge=90,
        le=180,
        title="Systolic blood pressure",
        description="Systolic blood pressure in mmHg (90-180)",
        json_schema_extra={"units": "mmHg"},
    )
    bp_tx: bool = Field(..., title="Blood pressure treatment", description="On blood pressure treatment")
    total_c: float = Field(..., gt=0, title="Total cholesterol", description="Total cholesterol")
    hdl_c: float = Field(..., gt=0, title="HDL cholesterol", description="HDL cholesterol")
    statin: bool = Field(..., title="Statin therapy", description="On statin therapy")
    dm: bool = Field(..., title="Diabetes mellitus", description="Has diabetes mellitus")
    smoking: bool = Field(..., title="Current smoking", description="Currently smoking")
    egfr: float = Field(
        ...,
        ge=15,
        le=140,
        title="eGFR",
        description="eGFR in mL/min/1.73m² (15-140)",
        json_schema_extra={"units": "mL/min/1.73 m2"},
    )
    bmi: float = Field(
        ...,
        ge=18.5,
        le=39.9,
        title="Body mass index",
        description="BMI in kg/m² (18.5-39.9)",
        json_schema_extra={"units": "kg/m2"},
    )
    chol_unit: Annotated[Literal["mg/dl", "mmol/l"], BeforeValidator(_normalize_chol_unit)] = Field(
        default="mg/dl",
        title="Cholesterol unit",
        description="Cholesterol unit: mg/dL or mmol/L",
    )
    outcome: Annotated[PreventOutcome, BeforeValidator(_normalize_outcome)] = Field(
        default=PreventOutcome.TOTAL_CVD,
        title="Cardiovascular outcome",
        description=(
            "Cardiovascular outcome to predict.\n\n"
            "Allowed values:\n"
            "- total_cvd: Total cardiovascular disease (primary composite endpoint)\n"
            "- ascvd: Atherosclerotic cardiovascular disease\n"
            "- heart_failure: Heart failure\n"
            "- chd: Coronary heart disease\n"
            "- stroke: Stroke\n\n"
            "Defaults to 'total_cvd' if not specified."
        ),
        examples=["total_cvd", "ascvd", "heart_failure", "chd", "stroke"],
    )


# =========================================================
# MEASURE DECLARATIONS (design §6.1, §10.2; plan Appendix A)
# =========================================================

# The four outcomes with no published strata share one reason, so the base emits
# one standing warning naming all four rather than four warnings (design §6.6).
# It states the fact the deleted `_get_risk_level` encoded by returning an
# unavailable-category sentinel for every outcome except ASCVD.
_NO_BANDS_REASON = (
    "the PREVENT base equations publish 10-year risk categories for ASCVD only; "
    "no categories are published for total CVD, heart failure, CHD or stroke"
)

TOTAL_CVD_RISK_10Y = MeasureSpec(
    key="total_cvd_risk_10y",
    label="10-year risk of total cardiovascular disease",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="total_cvd",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)

# The four PREVENT-ASCVD categories, stated on this measure's 2 dp grid (design
# §6.3). Every floor is an inclusive lower bound, which is how the deleted
# `_get_risk_level` already read them: `>= 10.0` high, `>= 5.0` intermediate,
# `>= 3.0` borderline, else low. No floor moves, and because the model rounds the
# probability to 3 dp before this percentage is taken, the value the base bands is
# already on the 2 dp grid — so round-then-band (design §6.3.1) moves nothing here.
ASCVD_RISK_10Y = MeasureSpec(
    key="ascvd_risk_10y",
    label="10-year risk of atherosclerotic cardiovascular disease",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="ascvd",
    precision=2,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="borderline", at_least=3.0),
            Band(slug="intermediate", at_least=5.0),
            Band(slug="high", at_least=10.0),
        ]
    ),
)

HEART_FAILURE_RISK_10Y = MeasureSpec(
    key="heart_failure_risk_10y",
    label="10-year risk of heart failure",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="heart_failure",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)

CHD_RISK_10Y = MeasureSpec(
    key="chd_risk_10y",
    label="10-year risk of coronary heart disease",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="chd",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)

STROKE_RISK_10Y = MeasureSpec(
    key="stroke_risk_10y",
    label="10-year risk of stroke",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="stroke",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)

# outcome selector -> that outcome's measure key. `_compute` walks it to produce a
# value for all five outcomes, and `_headline_for` uses it to move the headline
# pointer only (design §5.1, §5.2): the five outcomes are peers, so none of them is
# `primary`. The enum members are the `_PREVENT_COEFFS` event names, so the same
# mapping indexes the coefficient table.
_MEASURE_KEY_BY_OUTCOME: Dict[PreventOutcome, str] = {
    PreventOutcome.TOTAL_CVD: "total_cvd_risk_10y",
    PreventOutcome.ASCVD: "ascvd_risk_10y",
    PreventOutcome.HEART_FAILURE: "heart_failure_risk_10y",
    PreventOutcome.CHD: "chd_risk_10y",
    PreventOutcome.STROKE: "stroke_risk_10y",
}


def _headline_for(p: PreventCvdBase10yInput) -> str:
    """The measure the `outcome` selector points at; the other four stay in scores[]."""
    return _MEASURE_KEY_BY_OUTCOME[p.outcome]


# =========================================================
# PREVENT Base Calculator
# =========================================================


def _no_esc_anchor_warning() -> Warning:
    """Say out loud that this score has no ESC anchor (design §16 step 4).

    Task 29's contract check is that a null `guideline.episode` is always
    announced: `framingham_hard_chd` and `qrisk3` already carried this warning,
    and PREVENT did not, so a caller reading `band_thresholds: [3.0, 5.0, 10.0]`
    could take the AHA/ACC categories for ESC ones. The 3 / 5 / 10% rungs are the
    PREVENT paper's ASCVD categories; the ESC equivalent for this population is the
    SCORE2 family.
    """
    return Warning(
        code="no_esc_anchor",
        message=(
            "prevent_cvd_base10y has no ESC guideline anchor: guideline.episode is "
            "null and guideline.primary_publication carries Khan 2024 (Circulation "
            "149:430-449). The 3% / 5% / 10% band thresholds are AHA/ACC PREVENT "
            "ASCVD categories, not ESC risk categories; the ESC equivalent for "
            "this population is the SCORE2 family."
        ),
    )


class PreventCvdBase10yCalculator(BaseCalculator[PreventCvdBase10yInput]):
    """PREVENT 10-year base cardiovascular risk calculator.

    Calculates the 10-year risk of total cardiovascular disease, ASCVD,
    heart failure, coronary heart disease (CHD), and stroke using the
    American Heart Association PREVENT base model, and reports all five as
    measures.

    Valid for adults aged 30-79 years.
    """

    # PREVENT has no ESC anchor (audit §3: episode `—`, definition/band/recommendation
    # all ❓), so `episode` stays null and the publication is the AHA/ACC equation
    # paper this module's docstring already cites.
    #
    # Task 29 searched all 42 episodes and the near-miss is worth recording so no
    # one re-derives it: `ehag100` `chk_024_01_5845df18` names "The American Heart
    # Association (AHA) PREVENT-HF risk score", which is the AHA heart-failure
    # model, not the PREVENT base equations this calculator implements, and it
    # carries no definition and no ASCVD cut-off. The 3 / 5 / 10% ladder comes from
    # the AHA paper alone. The nulls are checked, not unsearched.
    #
    # Task 6 writes that finding into `bands` and `recommendation` rather than
    # leaving both null: this is the one band scheme in the corpus with no
    # corroborating source of any kind, and a caller reading
    # `band_thresholds: [3.0, 5.0, 10.0]` is owed that fact in the payload. The
    # `ehag100` node is cited as the near-miss it is - a mention of a different
    # AHA PREVENT instrument - never as a source for these rungs.
    guideline = Guideline(
        bands=(
            "no corpus node corroborates this ladder. The only PREVENT-named "
            "score in the 42 episodes is the AHA PREVENT-HF heart-failure model, "
            "mentioned in chk_024_01_5845df18 (ehag100 Sec 4.1.2) beside ESC "
            "SCORE2-HF for 10- and 30-year heart failure risk - a different "
            "instrument with no cut-off for these equations. The 3% / 5% / 10% "
            "ASCVD rungs come from the AHA PREVENT publication alone, carried in "
            "`primary_publication`; ESC bands this population with the SCORE2 "
            "family"
        ),
        recommendation=(
            "chk_024_01_5845df18 (ehag100 Sec 4.1.2 names 'The American Heart "
            "Association (AHA) PREVENT-HF risk score' when listing options for "
            "estimating heart failure risk in people without pre-existing HF - a "
            "mention of a different PREVENT instrument, not an endorsement of "
            "these CVD equations; no ESC guideline assigns this calculator a "
            "class)"
        ),
        primary_publication=(
            "Khan SS, Matsushita K, Sang Y, et al. Development and validation of the "
            "American Heart Association's PREVENT equations. Circulation "
            "2024;149(6):430-449. doi:10.1161/CIRCULATIONAHA.123.067626. "
            "PMID 37947085."
        ),
    )
    measures = (
        TOTAL_CVD_RISK_10Y,
        ASCVD_RISK_10Y,
        HEART_FAILURE_RISK_10Y,
        CHD_RISK_10Y,
        STROKE_RISK_10Y,
    )
    # `staticmethod` because a function stored on the class is a descriptor: the
    # base's `self.headline(validated)` would bind `self` and pass it first.
    headline: Callable[[PreventCvdBase10yInput], str] = staticmethod(_headline_for)

    @property
    def name(self) -> str:
        return "prevent_cvd_base10y"

    @property
    def description(self) -> str:
        return (
            "Predicts 10-year risk of CVD and CVD subtypes (ASCVD, heart failure, CHD, stroke) in patients aged 30-79 without known CVD."
        )

    def get_input_model(self) -> type[PreventCvdBase10yInput]:
        return PreventCvdBase10yInput

    def _compute(self, validated_input: PreventCvdBase10yInput) -> Computation:
        """Compute all five PREVENT 10-year outcome risks from validated input.

        The arithmetic is untouched by the migration: the same predictor
        transformations, the same coefficient dot products, the same
        `_round_half_up(prob, 3)` on the probability, and the same `* 100` that
        turns it into a percentage. What leaves is the `round(..., 2)` — the base
        rounds to each measure's declared 2 dp precision — the `risk_scores[outcome]`
        selection that discarded four numbers, and the `_get_risk_level` branch
        (design §10.1). The values are returned as percentages, so the band ladder
        for ASCVD is stated in percent like the measure it bands (audit defect 4).
        """
        sex = validated_input.sex
        age = validated_input.age
        sbp = validated_input.sbp
        bp_tx = validated_input.bp_tx
        total_c = validated_input.total_c
        hdl_c = validated_input.hdl_c
        statin = validated_input.statin
        dm = validated_input.dm
        smoking = validated_input.smoking
        egfr = validated_input.egfr
        bmi = validated_input.bmi
        chol_unit = validated_input.chol_unit

        # Calculate all risk scores (internal computation is negligible)
        risk_scores = self._calculate_risk_scores(
            age=age,
            sex=sex,
            sbp=sbp,
            bp_tx=bp_tx,
            total_c=total_c,
            hdl_c=hdl_c,
            statin=statin,
            dm=dm,
            smoking=smoking,
            egfr=egfr,
            bmi=bmi,
            chol_unit=chol_unit,
        )

        # Every outcome becomes a measure; `outcome` only picks the headline.
        values: Dict[str, float] = {
            key: risk_scores[outcome] * 100
            for outcome, key in _MEASURE_KEY_BY_OUTCOME.items()
        }
        return Computation(
            values=values,
            derivations=self._chol_derivations(validated_input),
            assumptions=self._outcome_assumptions(validated_input),
            warnings=[_no_esc_anchor_warning()],
        )

    @staticmethod
    def _chol_derivations(p: PreventCvdBase10yInput) -> dict[str, Derivation]:
        """Ledger the cholesterol scale this call read, per field (design §6.3).

        The PREVENT equations consume total and HDL cholesterol in mmol/L, and the
        `chol_unit` selector says which scale the caller supplied: `mg/dl` (the
        default) is divided by 38.67 on the way in, `mmol/l` is used as supplied.
        The supply scale is therefore a per-call fact the input model cannot
        declare statically, so each entry carries `unit` as an override. The
        mmol/L branch has a scale to state and no conversion to explain, so its
        `derivation` prose is null — legal under design §8.5 because there
        `used_unit == unit`.
        """
        if p.chol_unit == "mmol/l":
            return {
                name: Derivation(
                    unit="mmol/L", used_value=value, used_unit="mmol/L", derivation=None
                )
                for name, value in (("total_c", p.total_c), ("hdl_c", p.hdl_c))
            }
        prose = (
            "read as mg/dL and divided by 38.67 to reach the mmol/L scale the "
            "PREVENT equations use; the equations then centre and scale this term"
        )
        return {
            name: Derivation(
                unit="mg/dL",
                used_value=round(value / 38.67, 3),
                used_unit="mmol/L",
                derivation=prose,
            )
            for name, value in (("total_c", p.total_c), ("hdl_c", p.hdl_c))
        }

    @staticmethod
    def _outcome_assumptions(p: PreventCvdBase10yInput) -> list[Assumption]:
        """Disclose the defaulted `outcome` selector (§9.1, §9.3).

        A record only, never a warning: under design §5.2 a default hides nothing,
        because all five risks are in the response whatever the selector says.
        """
        if "outcome" in p.model_fields_set:
            return []
        return [
            Assumption(
                kind="defaulted_selector",
                field="outcome",
                value=p.outcome.value,
                reason=(
                    "'outcome' was not supplied, so 'total_cvd_risk_10y' is the "
                    "headline measure; the other four outcome risks are reported "
                    "in scores[] regardless."
                ),
            )
        ]

    @staticmethod
    def _calculate_risk_scores(
        age: float,
        sex: str,
        sbp: float,
        bp_tx: bool,
        total_c: float,
        hdl_c: float,
        statin: bool,
        dm: bool,
        smoking: bool,
        egfr: float,
        bmi: float,
        chol_unit: str,
    ) -> Dict[str, float]:
        """Calculate 10-year risk probabilities for all PREVENT events.

        Parameters:
            age: Age in years (30-79).
            sex: 'male' or 'female'.
            sbp: Systolic blood pressure in mmHg (90-180).
            bp_tx: On blood pressure treatment.
            total_c: Total cholesterol.
            hdl_c: HDL cholesterol.
            statin: On statin therapy.
            dm: Has diabetes.
            smoking: Currently smoking.
            egfr: eGFR in mL/min/1.73m² (15-140).
            bmi: BMI in kg/m² (18.5-39.9).
            chol_unit: 'mg/dL' or 'mmol/L'.

        Returns:
            Dictionary with risk probabilities for each event type.
        """
        # 1. Convert cholesterol to mmol/L if needed
        if chol_unit.lower() == "mg/dl":
            non_hdl_c_mmol = (total_c - hdl_c) / 38.67
            hdl_c_mmol = hdl_c / 38.67
        else:
            non_hdl_c_mmol = total_c - hdl_c
            hdl_c_mmol = hdl_c

        # 2. Predictor transformation (matches R's prep_terms)
        age_c = (age - 55) / 10

        non_hdl_c = non_hdl_c_mmol - 3.5
        hdl_c_scaled = (hdl_c_mmol - 1.3) / 0.3

        sbp_lt_110 = (min(sbp, 110) - 110) / 20
        sbp_gte_110 = (max(sbp, 110) - 130) / 20

        bmi_lt_30 = (min(bmi, 30) - 25) / 5
        bmi_gte_30 = (max(bmi, 30) - 30) / 5

        egfr_lt_60 = (min(egfr, 60) - 60) / -15
        egfr_gte_60 = (max(egfr, 60) - 90) / -15

        # 3. Build predictor values dictionary
        pred_vals: Dict[str, float] = {
            'age': age_c,
            'non_hdl_c': non_hdl_c,
            'hdl_c': hdl_c_scaled,
            'sbp_lt_110': sbp_lt_110,
            'sbp_gte_110': sbp_gte_110,
            'dm': float(dm),
            'smoking': float(smoking),
            'bmi_lt_30': bmi_lt_30,
            'bmi_gte_30': bmi_gte_30,
            'egfr_lt_60': egfr_lt_60,
            'egfr_gte_60': egfr_gte_60,
            'bp_tx': float(bp_tx),
            'statin': float(statin),
            'bp_tx_sbp_gte_110': float(bp_tx) * sbp_gte_110,
            'statin_non_hdl_c': float(statin) * non_hdl_c,
            'age_non_hdl_c': age_c * non_hdl_c,
            'age_hdl_c': age_c * hdl_c_scaled,
            'age_sbp_gte_110': age_c * sbp_gte_110,
            'age_dm': age_c * float(dm),
            'age_smoking': age_c * float(smoking),
            'age_bmi_gte_30': age_c * bmi_gte_30,
            'age_egfr_lt_60': age_c * egfr_lt_60,
            'constant': 1.0,
        }

        # 4. Compute log-odds and probability for each event
        results: Dict[str, float] = {}
        coeffs = _PREVENT_COEFFS[sex]

        for event_name, coefs in coeffs.items():
            log_odds = sum(coefs.get(k, 0) * v for k, v in pred_vals.items())
            prob = math.exp(log_odds) / (1 + math.exp(log_odds))
            results[event_name] = _round_half_up(prob, 3)

        return results
