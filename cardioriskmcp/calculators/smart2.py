"""SMART2 (Secondary Manifestations of ARTerial disease) risk calculator implementation.

Estimates risk of secondary manifestations of arterial disease over a specified horizon, defaulting to 10 years.

The model is one linear predictor and one baseline-risk table keyed 1..10, so all
ten yearly horizons come from the same arithmetic at the cost of nine `math.pow`
calls (design §5.2). Every call therefore returns ten measures,
`ascvd_risk_1y` … `ascvd_risk_10y`, and the `years` selector only moves the
`headline` pointer (design §5.1). No risk categories are published for this
score, so all ten measures are declared `NoBandsPublished` and the base emits the
design §6.6 standing warning for them; the deleted `_get_risk_level` returned the
`"Not available"` sentinel for every input.

This module contains no `[0, 100]` clamp and needs none: `1 - (1 - b) ** e` with
`0 < b < 1` and `e > 0` is confined to `(0, 100)` for every accepted input. That
is not a reason to stay silent about a saturated number, so design §9.4's
saturation rule is triggered on the value rather than on the presence of a clamp:
every measure reporting 95% or more is named by one `saturation_risk` warning.

Estimation of recurrent atherosclerotic cardiovascular event risk in patients with established cardiovascular disease: the updated SMART2 algorithm
European Heart Journal, Volume 43, Issue 18, 7 May 2022, Pages 1715–1727, https://doi.org/10.1093/eurheartj/ehac056
"""

import math
from enum import StrEnum
from typing import Annotated, Callable, Dict, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import MeasureSpec, NoBandsPublished
from cardioriskmcp.core.envelope import Assumption, Guideline, Warning


# =========================================================
# SMART2 MODEL COEFFICIENTS
# =========================================================

# Supplementary Table 2: Model parameters and prediction algorithm
_SMART2_COEFFICIENTS: Dict[str, float] = {
    "aaa": 0.330356631,
    "age": -0.03496022,
    "age_sq": 0.000551072,
    "aspirin": -0.21072103,
    "cad": 0.294701954,
    "egfr": -0.03967521,
    "egfr_sq": 0.000218613,
    "log_hscrp": 0.151760173,
    "smoking": 0.345583271,
    "cevd": 0.34831786,
    "diabetes": 0.318170659,
    "log_non_hdl": 0.540364249,
    "pad": 0.22446658,
    "sbp": 0.018913154,
    "male": 0.287658743,
    "years_since_ascvd": 0.047699585,
    "years_since_ascvd_sq": -0.00164973,
}

_BASELINE_RISK = {
    1: 0.020867965,
    2: 0.03481669,
    3: 0.047574783,
    4: 0.06257936,
    5: 0.07887031,
    6: 0.094891922,
    7: 0.112217969,
    8: 0.129898521,
    9: 0.149001544,
    10: 0.165822797,
}

_REGION_RATIOS = {
    "europe_low": 0.81590,
    "europe_moderate": 0.6973285,
    "europe_high": 0.5085825,
    "europe_very_high": 0.2285371,
    "asia": 0.4043255,
    "australia": 1.0040808,
    "japan": 0.8825678,
    "north_america": 0.4714961,
    "latin_america": 0.5075670,
}

_MEAN_LP = -0.0463729

# At or above this reported percent the proportional-hazards equation has reached
# the ceiling of the probability scale, and the number is an artifact of the model
# rather than a measurement. Design §9.4 takes this threshold from `score2_hf`,
# which has used it since before the migration.
_SATURATION_WARNING_PCT = 95.0


class RegionRisk(StrEnum):
    EUROPE_LOW = "europe_low"
    EUROPE_MODERATE = "europe_moderate"
    EUROPE_HIGH = "europe_high"
    EUROPE_VERY_HIGH = "europe_very_high"
    ASIA = "asia"
    AUSTRALIA = "australia"
    JAPAN = "japan"
    NORTH_AMERICA = "north_america"
    LATIN_AMERICA = "latin_america"


def _normalize_region(value: str | RegionRisk) -> RegionRisk:
    """Normalize incoming region values."""
    if isinstance(value, RegionRisk):
        return value

    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    return RegionRisk(normalized)


# =========================================================
# SMART2 INPUT MODEL
# =========================================================

class Smart2Input(CalculatorInput):
    """Input model for SMART2 risk calculator.
    All fields are required except for 'years' which defaults to 10 year prediction horizon.
    """

    age: float = Field(..., ge=0, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female)",
    )
    aspirin: bool = Field(..., title="Aspirin or equivalent use", description="Aspirin or equivalent use")
    current_smoking: bool = Field(..., title="Current smoking", description="Current smoking status")
    diabetes: bool = Field(..., title="Diabetes mellitus", description="Diabetes mellitus diagnosis")
    systolic_bp: float = Field(
        ...,
        ge=50,
        le=300,
        title="Systolic blood pressure",
        description="Systolic blood pressure in mmHg",
        json_schema_extra={"units": "mmHg"},
    )
    non_hdl_c: float = Field(
        ...,
        ge=0.1,
        le=20.0,
        title="Non-HDL cholesterol",
        description="Non-HDL cholesterol in mmol/L",
        json_schema_extra={"units": "mmol/L"},
    )
    egfr: float = Field(
        ...,
        ge=10,
        le=150,
        title="eGFR",
        description="eGFR (CKD-EPI) in mL/min/1.73m2",
        json_schema_extra={"units": "mL/min/1.73 m2"},
    )
    hscrp: float = Field(..., ge=0.01, le=50.0, title="hs-CRP", description="hsCRP in mg/L", json_schema_extra={"units": "mg/L"})
    years_since_ascvd: float = Field(
        ...,
        ge=0,
        title="Years since first ASCVD diagnosis",
        description="Years since first ASCVD diagnosis",
        json_schema_extra={"units": "years"},
    )
    cad: bool = Field(..., title="Coronary artery disease", description="Coronary artery disease diagnosis")
    cevd: bool = Field(..., title="Cerebrovascular disease", description="Cerebrovascular disease diagnosis")
    pad: bool = Field(..., title="Peripheral arterial disease", description="Peripheral artery disease diagnosis")
    aaa: bool = Field(..., title="Abdominal aortic aneurysm", description="Abdominal aortic aneurysm diagnosis")
    years: int = Field(
        10,
        ge=1, le=10,
        title="Prediction horizon",
        description=(
            "Which horizon is the headline measure. All ten yearly horizons "
            "(1-10 years) are returned on every call, so this selector chooses "
            "which one the caller reads first rather than which one is computed. "
            "Default is 10 years."
        ),
        json_schema_extra={"units": "years"},
    )
    region: Annotated[
        RegionRisk,
        BeforeValidator(_normalize_region),
    ] = Field(
        ...,
        title="Geographic region",
        description="Geographic region for recalibration",
        examples=["europe_low", "asia", "north_america"],
    )


# =========================================================
# MEASURE DECLARATIONS (design §6.1, §10.2; plan Appendix A)
# =========================================================

# The reason the deleted `_get_risk_level` encoded by returning an
# unavailable-category sentinel for every input: SMART2 publishes no strata, and
# the paper's decision curve analysis quotes treatment decision thresholds
# (15-30%) without turning them into risk categories. One reason string for all
# ten measures, so the base emits one §6.6 warning naming all ten rather than ten
# warnings.
_NO_BANDS_REASON = (
    "neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines "
    "risk categories for this score; the paper reports decision-curve net benefit "
    "at treatment decision thresholds of 15-30% but publishes no strata"
)


def _ascvd_risk_measure(years: int) -> MeasureSpec:
    """One horizon of the SMART2 ASCVD risk family.

    The family is generated rather than written out ten times because the ten
    measures differ only in the horizon their key names, exactly like the
    `hf_hosp_or_death_risk_*` family in `life_hf`. Appendix A fixes the key
    (`ascvd_risk_1y` … `ascvd_risk_10y`), the horizon, the 2 dp precision and
    `NO_BANDS_PUBLISHED`; the label and outcome strings come from this module's
    own endpoint prose ("recurrent atherosclerotic cardiovascular event").
    """
    return MeasureSpec(
        key=f"ascvd_risk_{years}y",
        label=f"{years}-year risk of a recurrent atherosclerotic cardiovascular event",
        unit="percent",
        direction="higher_is_worse",
        horizon=f"{years}y",
        outcome="recurrent_atherosclerotic_cardiovascular_event",
        precision=2,
        bands=NoBandsPublished(_NO_BANDS_REASON),
    )


# 1y through 10y, in horizon order. `_BASELINE_RISK` has exactly these ten keys,
# which is why the calculator can emit the whole family on every call.
ASCVD_RISK_MEASURES: tuple[MeasureSpec, ...] = tuple(
    _ascvd_risk_measure(years) for years in _BASELINE_RISK
)


def _headline_for(p: Smart2Input) -> str:
    """The measure the `years` selector points at; the other nine stay in scores[]."""
    return f"ascvd_risk_{p.years}y"


# =========================================================
# SATURATION DISCLOSURE (design §9.4)
# =========================================================

def _saturated_keys(values: Dict[str, float]) -> list[str]:
    """The measures whose **reported** value is at or above `_SATURATION_WARNING_PCT`.

    Compared on the measure's declared precision grid, because that is the number
    the caller reads: the base rounds each raw value to `spec.precision` before
    assembly (design §10.1), so a raw float of 94.9964 prints as `95.0`. A
    comparison on the raw float would let that saturated payload through
    undisclosed, and a disclosure that disagrees with the value printed beside it
    is worse than none. The precision is read from the declaration rather than
    restated here, so the two cannot drift.

    Keys come back in declaration order, which is horizon order.
    """
    return [
        spec.key
        for spec in ASCVD_RISK_MEASURES
        if round(values[spec.key], spec.precision) >= _SATURATION_WARNING_PCT
    ]


def _saturation_warnings(values: Dict[str, float]) -> list[Warning]:
    """One `saturation_risk` warning naming every saturated horizon, or none.

    Design §9.4 as ruled: a value at or above 95% is disclosed as `result_clamped`
    where a clamp exists and bit, and as `saturation_risk` where none does. This
    module has no clamp, so only the second branch can fire and `result_clamped`
    never appears here. One warning per call rather than one per key, naming every
    affected key, because a ten-horizon response that qualifies one value and
    leaves nine silent cannot be read correctly.
    """
    saturated = _saturated_keys(values)
    if not saturated:
        return []
    return [
        Warning(
            code="saturation_risk",
            message=(
                f"Predicted risk reaches the ceiling of the scale for "
                f"{', '.join(saturated)}: the SMART2 proportional-hazards equation "
                "saturates near 100%, so a value at or above 95% marks an input "
                "combination outside the range the model was fitted to rather than "
                "a measurable difference from a patient at 90%. Do not read these "
                "values as a treatment decision threshold; horizons reported below "
                "95% are not affected."
            ),
        )
    ]


# =========================================================
# SMART2 CALCULATOR
# =========================================================

class Smart2Calculator(BaseCalculator[Smart2Input]):
    """SMART2 (Secondary Manifestations of ARTerial disease) risk calculator.

    Estimates the absolute risk of a recurrent atherosclerotic cardiovascular
    event in patients with established cardiovascular disease. One linear
    predictor drives all ten yearly horizons, so every call returns
    `ascvd_risk_1y` … `ascvd_risk_10y` and `years` selects only the headline.
    No guideline risk categories exist for this score, so all ten measures carry
    a null band triple and the base emits the standing warning that says so. Any
    horizon reporting 95% or more is named by a `saturation_risk` warning, because
    a number that close to 100% is the equation saturating, not a measurement.
    """

    # Task 29 ran the design §16 procedure over `ehag098`. `tbl_ehag098-T4`
    # ("Scores for estimating risk of cardiovascular disease incorporating
    # estimated glomerular filtration rate") is the node that states what the
    # score is for — population "With pre-existing ASCVD and without HF", outcome
    # "Recurrent vascular events" — so it is the definition node. `bands` is null
    # because no categories are published, so there is no band node to cite.
    # `recommendation` is the Class I / Level B for SMART2 in the same episode
    # (Table ILT7, "the use of the SMART2 risk score is recommended in patients who
    # have CKD and pre-existing atherosclerotic vascular disease to estimate the
    # risk of recurrent vascular events"), which is the Class I row the 2026-10
    # audit recorded; `primary_publication` is the SMART2 algorithm paper this
    # module's coefficients and baseline table come from.
    guideline = Guideline(
        episode="ehag098",
        definition="tbl_ehag098-T4",
        recommendation="tbl_ehag098-ILT7 (Class I, Level B)",
        primary_publication=(
            "Hageman SHJ, McKay AJ, Ueda P, et al. Estimation of recurrent "
            "atherosclerotic cardiovascular event risk in patients with established "
            "cardiovascular disease: the updated SMART2 algorithm. Eur Heart J "
            "2022;43(18):1715-1727. doi:10.1093/eurheartj/ehac056."
        ),
    )
    measures = ASCVD_RISK_MEASURES
    # `staticmethod` because a function stored on the class is a descriptor: the
    # base's `self.headline(validated)` would bind `self` and pass it first.
    headline: Callable[[Smart2Input], str] = staticmethod(_headline_for)

    @property
    def name(self) -> str:
        return "smart2"

    @property
    def description(self) -> str:
        return (
            "Calculates the SMART2 risk score to estimate the absolute risk of "
            "recurrent cardiovascular events (heart attack, stroke, vascular death) "
            "for patients with established cardiovascular disease. The one graded ESC "
            "row for it (`ehag098` Recommendation Table 7, Class I, Level B) is "
            "narrower: it addresses patients who have chronic kidney disease and "
            "pre-existing atherosclerotic vascular disease, and only 'when an "
            "accurate estimation of an individual's absolute risk is required'. Every call "
            "returns the risk at all ten yearly horizons, ascvd_risk_1y through "
            "ascvd_risk_10y; the years selector (default 10) only chooses which one "
            "is the headline. No guideline risk categories exist for this score."
        )

    def get_input_model(self) -> type[Smart2Input]:
        return Smart2Input

    def _compute(self, validated_input: Smart2Input) -> Computation:
        """Compute the SMART2 risk at all ten horizons from validated input.

        The arithmetic is untouched by the migration: the same linear predictor,
        the same `exponent = math.exp(lp - MEAN_LP - math.log(region_ratio))`, the
        same `1 - math.pow((1 - baseline_risk), exponent)` and the same `* 100`.
        Only the `round(risk_percent, 2)` and the `_get_risk_level` call leave, to
        become the measures' declared 2 dp precision and the base's band state
        (design §10.1). The exponent does not depend on the horizon, so it is
        evaluated once and the ten baseline risks are walked in table order.

        The saturation warning adds no arithmetic; it reads the values already
        computed and discloses them (design §9.4).
        """
        p = validated_input

        # =====================================================
        # LINEAR PREDICTOR
        # =====================================================
        lp = 0.0

        lp += _SMART2_COEFFICIENTS["aaa"] * (1 if p.aaa else 0)
        lp += _SMART2_COEFFICIENTS["age"] * p.age
        lp += _SMART2_COEFFICIENTS["age_sq"] * (p.age ** 2)
        lp += _SMART2_COEFFICIENTS["aspirin"] * (1 if p.aspirin else 0)
        lp += _SMART2_COEFFICIENTS["cad"] * (1 if p.cad else 0)
        lp += _SMART2_COEFFICIENTS["egfr"] * p.egfr
        lp += _SMART2_COEFFICIENTS["egfr_sq"] * (p.egfr ** 2)
        lp += _SMART2_COEFFICIENTS["log_hscrp"] * math.log(p.hscrp)
        lp += _SMART2_COEFFICIENTS["smoking"] * (1 if p.current_smoking else 0)
        lp += _SMART2_COEFFICIENTS["cevd"] * (1 if p.cevd else 0)
        lp += _SMART2_COEFFICIENTS["diabetes"] * (1 if p.diabetes else 0)
        lp += _SMART2_COEFFICIENTS["log_non_hdl"] * math.log(p.non_hdl_c)
        lp += _SMART2_COEFFICIENTS["pad"] * (1 if p.pad else 0)
        lp += _SMART2_COEFFICIENTS["sbp"] * p.systolic_bp
        lp += _SMART2_COEFFICIENTS["male"] * (1 if p.sex == "male" else 0)
        lp += _SMART2_COEFFICIENTS["years_since_ascvd"] * p.years_since_ascvd
        lp += _SMART2_COEFFICIENTS["years_since_ascvd_sq"] * (p.years_since_ascvd ** 2)

        # =====================================================
        # RISK CALCULATION (Proportional Hazards)
        # =====================================================
        # The exponent carries the patient's whole hazard and does not depend on
        # the horizon, so it is evaluated once and each of the ten published
        # baseline risks is raised to it. For the horizon the old code selected,
        # this is the identical expression on the identical floats.
        region_ratio = _REGION_RATIOS[p.region.value]

        # exponent = exp(lp - MEAN_LP - log(region_ratio))
        exponent = math.exp(lp - _MEAN_LP - math.log(region_ratio))

        values: Dict[str, float] = {}
        for horizon_years, baseline_risk in _BASELINE_RISK.items():
            # risk = 1 - (1 - baseline_risk) ** exponent
            risk = 1 - math.pow((1 - baseline_risk), exponent)
            risk_percent = risk * 100
            values[f"ascvd_risk_{horizon_years}y"] = risk_percent

        return Computation(
            values=values,
            assumptions=self._years_assumption(p),
            warnings=_saturation_warnings(values),
        )

    @staticmethod
    def _years_assumption(p: Smart2Input) -> list[Assumption]:
        """Record the `years` default when the caller did not choose (design §9.1, §9.3).

        A `defaulted_selector` record, never a warning: under design §5.2 a
        default hides nothing, because all ten horizons are in the response — the
        default only decides which of them `headline` points at.
        """
        if "years" in p.model_fields_set:
            return []
        return [
            Assumption(
                kind="defaulted_selector",
                field="years",
                value=p.years,
                reason=(
                    "'years' was not supplied, so the headline is the default "
                    "10-year measure 'ascvd_risk_10y'; the risk at each of the "
                    "other nine yearly horizons is reported regardless."
                ),
            )
        ]
