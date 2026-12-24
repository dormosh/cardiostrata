"""SMART2-HF: prediction of incident heart failure in established ASCVD.

Estimates the competing-risk-adjusted 1-, 5-, 10-year and lifetime risk of
incident heart failure (HF hospitalisation or HF-related death) in patients
with established atherosclerotic cardiovascular disease (CAD, CeVD, PAD or
AAA) who are free of HF at baseline, together with the competing risk of
non-HF death and HF-free life expectancy.

Primary source (all coefficients, baseline survivals and recalibration factors
below are transcribed from this paper's Supplementary Material):
    Reitsma TH, Lim CE, Gynnild MN, Kaptoge S, Loo L, Holtrop J, et al;
    UCC-SMART study group & the ESC Cardiovascular Risk Collaboration.
    Prediction of incident heart failure in established atherosclerotic
    cardiovascular disease: the SMART2-HF model.
    Eur Heart J 2026;47(34):4743-4757. doi:10.1093/eurheartj/ehag153.
    PMID 41810961, PMC13549727.
    - Supplementary Table S7 - interval-specific 1-year baseline survival
    - Supplementary Table S8 - the two linear predictors
    - Supplementary Table S10 - sex-specific regional EO recalibration factors
    - Supplementary Methods, "Lifetime prediction using lifetable method" -
      the lifetable arithmetic and a worked example lifetable

Guideline cross-references:
    2026 ESC HF guidelines (ehag100), Sec 4.1.2 "Risk scores for individuals
    without heart failure" (corpus node
    `sec_024_412_risk_scores_for_individuals_without_heart_failure`):
        "The ESC SMART2-HF risk score was derived to estimate 10-year risk of
        HF in people with pre-existing ASCVD."
    No recommendation class is assigned to it.
    2026 ESC/ERA CKD guidelines (ehag098), Sec 4.2.1, Table 4
    (`tbl_ehag098-T4`), footnote:
        "Scores not for use in patients with kidney failure. Risk of ASCVD and
        HF from separate equations should not be summed as combined estimates
        could be inflated."

This module is deliberately self-contained: its coefficients, tables and
numeric helpers live here rather than in a module shared with `smart2`, even
though the two calculators share 12 input field names (see
`docs/adr/0003-self-contained-calculator-modules.md`). SMART2-HF is **not** a
variant of SMART2: different endpoint, two cause-specific models instead of
one, no aspirin term, and European regional factors instead of SMART2's nine
world regions.

Five implementation details that are easy to get wrong:

1. It is a lifetable, not a single-hazard score. Each 1-year age interval from
   the patient's age up to age 90 gets its own baseline survival (Table S7),
   scaled by exp(LP). The N-year risk is the sum of the interval incidences
   over the N intervals starting at the patient's age.
2. Interval event-free survival is ADDITIVE: EF = S_HF + S_nonHF - 1, not the
   product of the two survivals. The published example lifetable matches the
   additive form exactly and not the product form.
3. Interval incidence is weighted by the cumulative event-free survival at the
   START of the interval - that is what makes the reported HF risk a
   competing-risk cumulative incidence rather than a naive sum.
4. Every continuous term is centred: (SBP^2 - 120^2), (eGFR^2 - 80^2),
   (BMI^2 - 25^2), (BMI^3 - 25^3), (sqrt(CRP) - sqrt(2)),
   (sqrt(years) - sqrt(1)). Writing c*x^2 instead of c*(x^2 - ref^2) changes
   the intercept and shifts every prediction. CRP enters linearly for incident
   HF but as sqrt(CRP) for non-HF death, and the male interaction follows each
   outcome's own transform.
5. The regional factor is subtracted as a natural log inside the LP
   (LP - ln(EO)), so an EO below 1 RAISES predicted risk - the same convention
   as `_REGION_RATIOS` in `smart2.py`. For women the moderate-risk (0.457197)
   and high-risk (0.531005) incident-HF factors are not monotonic; that is
   real (the high-risk region was recalibrated on ASCVD-Particles, n=1456),
   not a transcription error.

Published typo: Table S8 prints the male incident-HF interaction for non-HDL
cholesterol as "- 0. 01243996683" (stray space). The coefficient is
-0.01243996683, confirmed by Table S6 (male x non-HDL HR 0.99 =
exp(-0.01244)).

Verification: the supplementary material publishes a worked lifetable with its
patient profile ("a 60-year-old woman from low-risk region, CAD = 1, CeVD = 0,
PAD = 0, AAA = 0, Diabetes = 0, Atrial fibrillation = 1, Current smoker = 0,
BMI = 30 kg/m2, SBP = 150 mmHg, CRP = 5 mg/L, eGFR = 70 mL/min/1.73 m2,
non-HDL = 2.0 mmol/L, yearsSinceFirstDiagnosis = 2 years"). This
implementation reproduces all 30 of its rows to within 2e-5 percentage points,
its 10-year risk of 17.001%, its lifetime risks of 69.5924% (HF) and 29.7431%
(non-HF death), and its cumulative event-free survival at age 90 of 0.664501%.
See `tests/test_smart2_hf.py::TestPublishedLifetable`.
"""

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, model_validator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import (
    NOT_APPLICABLE,
    MeasureSpec,
    NoBandsPublished,
)
from cardioriskmcp.core.envelope import Assumption, Guideline, Warning


# ── Model constants ──────────────────────────────────────────────────────────

# Table S7 covers 1-year age intervals 40-89; the lifetable therefore cannot
# run past age 90. The paper: "only patients aged 80 years or younger have a
# 10-year predicted risk".
MIN_AGE = 40
MAX_AGE = 90
MAX_HORIZON_YEARS = 10

# Reference (centring) values used by every term of both linear predictors.
REF_AGE = 40.0
REF_SBP = 120.0
REF_BMI = 25.0
REF_CRP = 2.0
REF_EGFR = 80.0
REF_NON_HDL = 2.5
REF_YEARS_SINCE_DIAGNOSIS = 1.0

# hsCRP default when the caller has no value: the model's own centring value,
# so the CRP term contributes exactly zero. The derivation-cohort medians were
# 2.1 mg/L (women) and 1.8 mg/L (men) - paper Table 1.
CRP_DEFAULT_MG_L = 2.0

# Sex centering factors, Table S8 (subtracted as ln inside each LP).
_SEX_CENTERING_HF = {"female": 1.058760, "male": 1.162733}
_SEX_CENTERING_NON_HF_DEATH = {"female": 1.239799, "male": 0.527330}


class Smart2HfRegion(StrEnum):
    """European cardiovascular risk regions used for regional recalibration.

    The very-high-risk region has no EO factors of its own; the paper reuses
    the high-risk factors for it.
    """

    EUROPE_LOW = "europe_low"
    EUROPE_MODERATE = "europe_moderate"
    EUROPE_HIGH = "europe_high"
    EUROPE_VERY_HIGH = "europe_very_high"


_REGION_ALIASES = {
    "low": "europe_low",
    "moderate": "europe_moderate",
    "mod": "europe_moderate",
    "high": "europe_high",
    "very_high": "europe_very_high",
    "veryhigh": "europe_very_high",
}


def _normalize_region(value: "str | Smart2HfRegion") -> Smart2HfRegion:
    """Normalize a region name (case/separator/alias insensitive)."""
    if isinstance(value, Smart2HfRegion):
        return value
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    normalized = _REGION_ALIASES.get(normalized, normalized)
    return Smart2HfRegion(normalized)


# Table S10 - sex-specific expected-observed (EO) recalibration factors.
# Subtracted as ln(EO) inside the corresponding linear predictor.
_REGIONAL_EO_FACTORS: dict[Smart2HfRegion, dict[str, dict[str, float]]] = {
    Smart2HfRegion.EUROPE_LOW: {
        "hf": {"female": 0.693124, "male": 0.673257},
        "non_hf_death": {"female": 0.937189, "male": 0.927437},
    },
    Smart2HfRegion.EUROPE_MODERATE: {
        "hf": {"female": 0.457197, "male": 0.535317},
        "non_hf_death": {"female": 0.896024, "male": 0.974604},
    },
    Smart2HfRegion.EUROPE_HIGH: {
        "hf": {"female": 0.531005, "male": 0.456008},
        "non_hf_death": {"female": 0.726944, "male": 0.614254},
    },
    # "the recalibration factors from the high-risk region were used for the
    # very high-risk region as well" (Methods, Regional recalibration).
    Smart2HfRegion.EUROPE_VERY_HIGH: {
        "hf": {"female": 0.531005, "male": 0.456008},
        "non_hf_death": {"female": 0.726944, "male": 0.614254},
    },
}

# Table S8, incident HF, main effects. Keys name the centred transform applied
# to the corresponding input (see _centered_terms).
_HF_COEFFICIENTS = {
    "age": -0.05977633228,
    "male": 0.43965640220,
    "cad": 0.36888923233,
    "cevd": 0.15046794864,
    "aaa": 0.29251233672,
    "pad": 0.27903012081,
    "atrial_fibrillation": 0.86324307854,
    "diabetes": 0.60476976686,
    "current_smoking": 0.32300574635,
    "sbp": -0.00868589824,
    "sbp_squared": 0.00005578538,
    "bmi": 0.04112123662,
    "crp": 0.05780473151,
    "egfr": -0.02571108205,
    "egfr_squared": 0.00014837565,
    "non_hdl": -0.02897085577,
    "years_since_ascvd_sqrt": 0.12789339933,
}

# Table S8, incident HF, sex-interaction effects - applied only for men.
# Note there is no interaction for the polynomial terms (sbp_squared,
# egfr_squared): the interaction carries the linear SBP and eGFR terms only.
_HF_MALE_INTERACTION_COEFFICIENTS = {
    "age": -0.00310421359,
    "cad": -0.08498086557,
    "cevd": 0.07033136995,
    "aaa": -0.10635499929,
    "pad": 0.07687946225,
    "atrial_fibrillation": -0.14896318158,
    "diabetes": -0.15063739850,
    "current_smoking": 0.00818554029,
    "sbp": -0.00057490554,
    "bmi": 0.00421634986,
    "crp": -0.00384110953,
    "egfr": 0.00078783337,
    "non_hdl": -0.01243996683,
    "years_since_ascvd_sqrt": 0.03886565647,
}

# Table S8, non-HF death, main effects.
_NON_HF_DEATH_COEFFICIENTS = {
    "age": -0.0653838402,
    "male": -0.4194928407,
    "cad": 0.1494150141,
    "cevd": 0.3266254671,
    "aaa": 0.2868356598,
    "pad": 0.5086732620,
    "atrial_fibrillation": 0.2267524307,
    "diabetes": 0.5760046495,
    "current_smoking": 0.5921479032,
    "sbp": 0.0002715753,
    "bmi": -1.1446257638,
    "bmi_squared": 0.0336027308,
    "bmi_cubed": -0.0003179087,
    "crp_sqrt": 0.2350109386,
    "egfr": -0.0732018151,
    "egfr_squared": 0.0004918357,
    "non_hdl": -0.0683972921,
    "years_since_ascvd_sqrt": 0.0854840849,
}

# Table S8, non-HF death, sex-interaction effects - applied only for men.
# CRP follows this outcome's transform, i.e. the sqrt term.
_NON_HF_DEATH_MALE_INTERACTION_COEFFICIENTS = {
    "age": 0.0036795060,
    "cad": -0.2611792281,
    "cevd": -0.1398162872,
    "aaa": -0.0774947410,
    "pad": -0.2846371406,
    "atrial_fibrillation": 0.0065394527,
    "diabetes": -0.1856422608,
    "current_smoking": -0.1032600497,
    "sbp": 0.0028484465,
    "bmi": 0.0161118750,
    "crp_sqrt": -0.0526413602,
    "egfr": -0.0014473590,
    "non_hdl": 0.0342276690,
    "years_since_ascvd_sqrt": 0.0121230631,
}

# Table S7 - interval-specific 1-year baseline survival for both outcomes,
# for each age interval 40-89, as (incident HF, non-HF death). These are the
# probability of surviving the 1-year interval without experiencing the
# respective outcome, not accounting for the other outcome, for a reference
# patient: woman, all binary predictors 0, and continuous predictors at their
# reference values (age 40, BMI 25, eGFR 80, CRP 2, non-HDL 2.5, SBP 120,
# years since first ASCVD diagnosis 1).
_BASELINE_1Y_SURVIVAL: dict[int, tuple[float, float]] = {
    40: (0.999642976, 0.999629396),
    41: (0.999598081, 0.999571117),
    42: (0.99954754, 0.999503674),
    43: (0.999490643, 0.999425625),
    44: (0.999426592, 0.999335303),
    45: (0.999354487, 0.999230777),
    46: (0.999273314, 0.999109814),
    47: (0.999181935, 0.998969829),
    48: (0.999079064, 0.998807831),
    49: (0.998963257, 0.998620359),
    50: (0.998832888, 0.998403405),
    51: (0.998686125, 0.998152335),
    52: (0.998520907, 0.997861784),
    53: (0.998334913, 0.997525542),
    54: (0.99812553, 0.997136425),
    55: (0.997889818, 0.996686118),
    56: (0.997624465, 0.996164999),
    57: (0.997325745, 0.995561932),
    58: (0.99698946, 0.994864031),
    59: (0.996610888, 0.994056383),
    60: (0.996184712, 0.993121729),
    61: (0.995704944, 0.992040098),
    62: (0.995164846, 0.990788376),
    63: (0.994556831, 0.989339817),
    64: (0.993872359, 0.987663467),
    65: (0.993101816, 0.985723506),
    66: (0.992234377, 0.983478479),
    67: (0.99125786, 0.980880414),
    68: (0.990158546, 0.977873794),
    69: (0.988920996, 0.974394374),
    70: (0.987527824, 0.970367803),
    71: (0.985959463, 0.965708039),
    72: (0.984193883, 0.960315513),
    73: (0.982206283, 0.954074993),
    74: (0.979968745, 0.946853131),
    75: (0.977449839, 0.938495606),
    76: (0.974614183, 0.928823832),
    77: (0.971421948, 0.917631139),
    78: (0.967828292, 0.904678357),
    79: (0.963782739, 0.889688707),
    80: (0.959228463, 0.872341883),
    81: (0.954101492, 0.852267213),
    82: (0.94832981, 0.829035733),
    83: (0.941832347, 0.802151025),
    84: (0.934517835, 0.771038605),
    85: (0.926283533, 0.735033652),
    86: (0.917013777, 0.693366799),
    87: (0.90657836, 0.645147692),
    88: (0.894830702, 0.589345967),
    89: (0.881605791, 0.524769233),
}


# ── Input model ──────────────────────────────────────────────────────────────

class Smart2HfInput(CalculatorInput):
    """Input model for the SMART2-HF incident heart failure risk calculator.

    All predictors are required except `hscrp`, which defaults to 2.0 mg/L
    (the model's centring value; derivation-cohort medians were 1.8-2.1 mg/L).
    There is deliberately no aspirin field: SMART2-HF excluded treatment
    variables, because "the predictive value of treatment options is strongly
    influenced by clinician judgement and changing treatment patterns".
    """

    age: float = Field(
        ...,
        ge=MIN_AGE,
        le=MAX_AGE,
        title="Age at prediction",
        description=(
            "Age in completed years at the time of prediction. Eligible range "
            "40-90; a 10-year horizon requires age <= 80."
        ),
        json_schema_extra={"units": "years"},
    )
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Biological sex",
        description=(
            "Biological sex. Both linear predictors carry sex centering factors "
            "and, for men, a full set of sex-interaction terms."
        ),
    )
    years_since_ascvd: float = Field(
        ...,
        ge=0,
        le=50,
        title="Years since first ASCVD diagnosis",
        description=(
            "Years since first ASCVD diagnosis (CAD, CeVD, PAD or AAA). "
            "Enters both models as sqrt(years) - sqrt(1)."
        ),
        json_schema_extra={"units": "years"},
    )
    cad: bool = Field(..., title="Coronary artery disease", description="Coronary artery disease present")
    cevd: bool = Field(..., title="Cerebrovascular disease", description="Cerebrovascular disease present")
    pad: bool = Field(..., title="Peripheral arterial disease", description="Peripheral artery disease present")
    aaa: bool = Field(..., title="Abdominal aortic aneurysm", description="Abdominal aortic aneurysm present")
    atrial_fibrillation: bool = Field(
        ...,
        title="Atrial fibrillation",
        description=(
            "History of atrial fibrillation. Not part of SMART2; the strongest "
            "single HF-specific weight in this model (HR 2.37)."
        ),
    )
    diabetes: bool = Field(..., title="Diabetes mellitus", description="Diabetes mellitus present")
    current_smoking: bool = Field(..., title="Current smoker", description="Current smoker")
    systolic_bp: float = Field(
        ..., ge=90, le=200, title="Systolic blood pressure", description="Systolic blood pressure in mmHg",
        json_schema_extra={"units": "mmHg"},
    )
    bmi: float = Field(
        ...,
        ge=15,
        le=60,
        title="Body mass index",
        description=(
            "Body mass index in kg/m2. Not part of SMART2; added for HF "
            "prediction. Enters incident HF linearly and non-HF death as a "
            "quadratic/cubic polynomial."
        ),
        json_schema_extra={"units": "kg/m2"},
    )
    hscrp: float = Field(
        CRP_DEFAULT_MG_L,
        ge=0.1,
        le=100,
        title="C-reactive protein",
        description=(
            "C-reactive protein in mg/L. Optional: defaults to 2.0 mg/L, the "
            "model's centring value, when unmeasured (derivation-cohort median "
            "1.8-2.1 mg/L). Enters incident HF linearly and non-HF death as "
            "sqrt(CRP)."
        ),
        json_schema_extra={"units": "mg/L"},
    )
    egfr: float = Field(
        ...,
        ge=15,
        le=150,
        title="Estimated glomerular filtration rate",
        description=(
            "Estimated GFR (CKD-EPI 2009) in mL/min/1.73 m2. Lower bound 15: "
            "2026 ESC/ERA CKD Table 4 states these scores are not for use in "
            "patients with kidney failure."
        ),
        json_schema_extra={"units": "mL/min/1.73 m2"},
    )
    non_hdl_c: float = Field(
        ..., ge=0.1, le=20, title="Non-HDL cholesterol", description="Non-HDL cholesterol in mmol/L",
        json_schema_extra={"units": "mmol/L"},
    )
    region: Annotated[
        Smart2HfRegion, BeforeValidator(_normalize_region)
    ] = Field(
        ...,
        title="European cardiovascular risk region",
        description=(
            "European cardiovascular risk region for regional recalibration. "
            "Low (e.g. UK, Norway, Denmark, Switzerland), moderate (e.g. "
            "Sweden, Germany, Austria, Italy), high (e.g. Poland, Czechia, "
            "Baltic states) or very high (uses the high-risk factors). "
            "Recalibration outside Europe is not supported by the publication."
        ),
        examples=["europe_low", "europe_moderate", "europe_high"],
    )
    years: int = Field(
        10,
        ge=1,
        le=MAX_HORIZON_YEARS,
        title="Prediction horizon",
        description="Prediction horizon in years. Default is 10 years.",
        json_schema_extra={"units": "years"},
    )

    @model_validator(mode="after")
    def _require_established_ascvd(self) -> "Smart2HfInput":
        """SMART2-HF applies only to patients with established ASCVD."""
        if not (self.cad or self.cevd or self.pad or self.aaa):
            raise ValueError(
                "SMART2-HF applies to patients with established ASCVD: at least "
                "one of cad, cevd, pad or aaa must be present. For primary "
                "prevention (no ASCVD) use SCORE2 or prevent_cvd_base10y."
            )
        return self

    @model_validator(mode="after")
    def _horizon_within_baseline_table(self) -> "Smart2HfInput":
        """The lifetable cannot run past age 90 (Table S7 ends at interval 89)."""
        if int(self.age) + self.years > MAX_AGE:
            raise ValueError(
                f"Age {int(self.age)} with a {self.years}-year horizon exceeds "
                f"the model's age ceiling of {MAX_AGE} years. Use a horizon of "
                f"at most {MAX_AGE - int(self.age)} years, or read "
                "hf_risk_lifetime from the result for the risk up to age 90."
            )
        return self


# ── Measure declarations (design §6.1, plan Appendix A) ──────────────────────

# The reason the base writes into the design §6.6 standing warning. Both HF risk
# measures share it, so the base emits ONE warning naming both keys rather than
# two saying the same thing. The wording is the prose this module used to carry in
# its deleted banding helper, and the heading `docs/calculators.md` still carries
# under it: "No risk categories exist. Neither the paper nor either guideline
# defines cut-offs."
_NO_BANDS_REASON = (
    "neither the SMART2-HF publication nor the 2026 ESC HF / CKD guidelines "
    "define cut-offs"
)


def _hf_risk_measure(years: int) -> MeasureSpec:
    """The incident-HF risk at the SELECTED horizon, which the headline points at.

    The key and the horizon name the call's `years`, which is why this cannot be
    one static declaration: a `_2y` measure is wrong for a `years=5` call
    (`measures_for`, design §10.2).
    """
    return MeasureSpec(
        key=f"hf_risk_{years}y",
        label=f"{years}-year risk of incident heart failure",
        unit="percent",
        direction="higher_is_worse",
        horizon=f"{years}y",
        outcome="incident_heart_failure",
        precision=2,
        bands=NoBandsPublished(_NO_BANDS_REASON),
    )


# The risk to age 90, the end of Table S7. `horizon="lifetime"` because it is not
# a fixed number of years: it is whatever intervals remain above the patient's
# age (design §5.3).
HF_RISK_LIFETIME = MeasureSpec(
    key="hf_risk_lifetime",
    label="Lifetime risk of incident heart failure, to age 90",
    unit="percent",
    direction="higher_is_worse",
    horizon="lifetime",
    outcome="incident_heart_failure",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)


def _competing_death_measure(years: int) -> MeasureSpec:
    """The competing non-HF death risk over the SAME horizon as the headline.

    `NOT_APPLICABLE`, not `NoBandsPublished`: this is the other arm of the
    competing-risk decomposition, not a risk stratum a category could be assigned
    to, so it must not drag the "do not assign a risk category" warning along
    with it (design §6.1, and the `geneva` prevalence precedent).
    """
    return MeasureSpec(
        key=f"competing_non_hf_death_{years}y",
        label=f"Competing non-HF death risk over {years} years",
        unit="percent",
        direction="higher_is_worse",
        horizon=f"{years}y",
        outcome="non_hf_death",
        precision=2,
        bands=NOT_APPLICABLE,
    )


# Not a percentage at all: an age. `higher_is_better` because a later median
# event-free age is a better outcome, which is exactly why `direction` lives on
# the measure rather than on the result (design §5.5).
HF_FREE_LIFE_EXPECTANCY = MeasureSpec(
    key="hf_free_life_expectancy",
    label=(
        "Age at which predicted heart failure-free survival falls below 50%"
    ),
    unit="years",
    direction="higher_is_better",
    horizon="not_time_indexed",
    outcome="incident_heart_failure",
    precision=1,
    bands=NOT_APPLICABLE,
)


def _measures_for_years(years: int) -> tuple[MeasureSpec, ...]:
    """The four measures one call emits, two of them named for `years`."""
    return (
        _hf_risk_measure(years),
        HF_RISK_LIFETIME,
        _competing_death_measure(years),
        HF_FREE_LIFE_EXPECTANCY,
    )


def _headline_for(p: Smart2HfInput) -> str:
    """The measure the `years` selector points at; the other three stay put."""
    return f"hf_risk_{p.years}y"


# ── Linear predictors ────────────────────────────────────────────────────────

def _centered_terms(p: Smart2HfInput) -> dict[str, float]:
    """Every centred transform used by either linear predictor.

    Binary predictors are 1.0 / 0.0. Continuous predictors appear only as
    centred differences from their reference values, including the polynomial
    and square-root transforms.
    """
    return {
        "age": int(p.age) - REF_AGE,
        "male": 1.0 if p.sex == "male" else 0.0,
        "cad": 1.0 if p.cad else 0.0,
        "cevd": 1.0 if p.cevd else 0.0,
        "pad": 1.0 if p.pad else 0.0,
        "aaa": 1.0 if p.aaa else 0.0,
        "atrial_fibrillation": 1.0 if p.atrial_fibrillation else 0.0,
        "diabetes": 1.0 if p.diabetes else 0.0,
        "current_smoking": 1.0 if p.current_smoking else 0.0,
        "sbp": p.systolic_bp - REF_SBP,
        "sbp_squared": p.systolic_bp ** 2 - REF_SBP ** 2,
        "bmi": p.bmi - REF_BMI,
        "bmi_squared": p.bmi ** 2 - REF_BMI ** 2,
        "bmi_cubed": p.bmi ** 3 - REF_BMI ** 3,
        "crp": p.hscrp - REF_CRP,
        "crp_sqrt": math.sqrt(p.hscrp) - math.sqrt(REF_CRP),
        "egfr": p.egfr - REF_EGFR,
        "egfr_squared": p.egfr ** 2 - REF_EGFR ** 2,
        "non_hdl": p.non_hdl_c - REF_NON_HDL,
        "years_since_ascvd_sqrt": math.sqrt(p.years_since_ascvd)
        - math.sqrt(REF_YEARS_SINCE_DIAGNOSIS),
    }


def _sum_coefficients(
    coefficients: dict[str, float], terms: dict[str, float]
) -> float:
    return sum(coef * terms[key] for key, coef in coefficients.items())


def _linear_predictors(p: Smart2HfInput) -> tuple[float, float]:
    """Return (LP_HF, LP_non_HF_death) from Supplementary Table S8.

    Each LP is: main effects + (male sex-interaction effects if male)
    - ln(sex centering factor) - ln(regional EO factor).
    """
    terms = _centered_terms(p)
    male = p.sex == "male"
    factors = _REGIONAL_EO_FACTORS[p.region]

    lp_hf = (
        _sum_coefficients(_HF_COEFFICIENTS, terms)
        - math.log(_SEX_CENTERING_HF[p.sex])
        - math.log(factors["hf"][p.sex])
    )
    lp_non_hf_death = (
        _sum_coefficients(_NON_HF_DEATH_COEFFICIENTS, terms)
        - math.log(_SEX_CENTERING_NON_HF_DEATH[p.sex])
        - math.log(factors["non_hf_death"][p.sex])
    )

    if male:
        lp_hf += _sum_coefficients(_HF_MALE_INTERACTION_COEFFICIENTS, terms)
        lp_non_hf_death += _sum_coefficients(
            _NON_HF_DEATH_MALE_INTERACTION_COEFFICIENTS, terms
        )

    return lp_hf, lp_non_hf_death


# ── Lifetable ────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class _Interval:
    """One 1-year age interval of the individual lifetable."""

    age: int
    """Age at the start of the interval."""
    hf_survival: float
    """Probability of remaining free of incident HF across the interval."""
    non_hf_death_survival: float
    """Probability of remaining free of non-HF death across the interval."""
    event_free_survival: float
    """S_HF + S_nonHF - 1 (additive, as in the published lifetable)."""
    cumulative_event_free_start: float
    """Cumulative event-free survival at the START of the interval."""
    hf_incidence: float
    """Competing-risk-adjusted interval incidence of incident HF."""
    non_hf_death_incidence: float
    """Competing-risk-adjusted interval incidence of non-HF death."""
    cumulative_hf: float
    """Cumulative incident-HF risk through the end of this interval."""
    cumulative_non_hf_death: float
    """Cumulative non-HF-death risk through the end of this interval."""


@dataclass(frozen=True)
class _Lifetable:
    """Result of running the individual lifetable over a range of intervals."""

    hf_risk: float
    non_hf_death_risk: float
    event_free_survival: float
    hf_free_life_expectancy: float
    """Age at which cumulative event-free survival drops below 50%.

    `MAX_AGE` when it never does within the model's age range, in which case
    `life_expectancy_censored` is True.
    """
    life_expectancy_censored: bool
    clamped_intervals: int
    """Intervals where S_HF + S_nonHF - 1 fell to 0 or below and was clamped."""
    intervals: tuple[_Interval, ...]


def _run_lifetable(
    start_age: int,
    exp_lp_hf: float,
    exp_lp_non_hf_death: float,
    n_intervals: int | None,
) -> _Lifetable:
    """Run the individual lifetable from `start_age` for `n_intervals` years.

    `n_intervals=None` runs to age 90 (lifetime risk).

    Per 1-year interval t (Supplementary Methods, "Lifetime prediction using
    lifetable method"):

        S_HF(t)  = baseline_S7_HF(t)  ** exp(LP_HF)
        S_nHF(t) = baseline_S7_nHF(t) ** exp(LP_nHFD)
        EF(t)    = S_HF(t) + S_nHF(t) - 1
        a_t      = cumulative EF at the start of t * (1 - S_HF(t))
        b_t      = cumulative EF at the start of t * (1 - S_nHF(t))

    The cumulative columns of the published example table are reported at the
    start of each interval, which is why its cumulative risk at the patient's
    own age is 0.
    """
    end_age = MAX_AGE if n_intervals is None else min(start_age + n_intervals, MAX_AGE)

    cumulative_event_free = 1.0
    cumulative_hf = 0.0
    cumulative_non_hf_death = 0.0
    intervals: list[_Interval] = []
    clamped = 0
    life_expectancy: float | None = None
    censored = False

    for age in range(start_age, end_age):
        baseline_hf, baseline_non_hf_death = _BASELINE_1Y_SURVIVAL[age]
        s_hf = baseline_hf ** exp_lp_hf
        s_non_hf_death = baseline_non_hf_death ** exp_lp_non_hf_death

        event_free = s_hf + s_non_hf_death - 1.0
        if event_free < 0.0:
            event_free = 0.0
            clamped += 1

        hf_incidence = cumulative_event_free * (1.0 - s_hf)
        non_hf_incidence = cumulative_event_free * (1.0 - s_non_hf_death)
        cumulative_hf += hf_incidence
        cumulative_non_hf_death += non_hf_incidence

        survival_at_interval_start = cumulative_event_free
        cumulative_event_free *= event_free

        if life_expectancy is None and cumulative_event_free < 0.5:
            # Linear interpolation across the interval in which the 50%
            # threshold is crossed.
            span = survival_at_interval_start - cumulative_event_free
            life_expectancy = (
                age + (survival_at_interval_start - 0.5) / span
                if span > 0
                else float(age + 1)
            )

        intervals.append(
            _Interval(
                age=age,
                hf_survival=s_hf,
                non_hf_death_survival=s_non_hf_death,
                event_free_survival=event_free,
                cumulative_event_free_start=survival_at_interval_start,
                hf_incidence=hf_incidence,
                non_hf_death_incidence=non_hf_incidence,
                cumulative_hf=cumulative_hf,
                cumulative_non_hf_death=cumulative_non_hf_death,
            )
        )

    if life_expectancy is None:
        if cumulative_event_free >= 0.5:
            censored = True
            life_expectancy = float(MAX_AGE)
        else:
            life_expectancy = float(start_age)

    return _Lifetable(
        hf_risk=cumulative_hf,
        non_hf_death_risk=cumulative_non_hf_death,
        event_free_survival=cumulative_event_free,
        hf_free_life_expectancy=life_expectancy,
        life_expectancy_censored=censored,
        clamped_intervals=clamped,
        intervals=tuple(intervals),
    )


# ── Calculator ───────────────────────────────────────────────────────────────

class Smart2HfCalculator(BaseCalculator[Smart2HfInput]):
    """SMART2-HF risk calculator for incident heart failure in established ASCVD.

    Runs two cause-specific linear predictors (incident HF and competing
    non-HF death) and combines them in a 1-year age lifetable, so the reported
    risk is a competing-risk cumulative incidence. Each call emits four
    measures: the incident-HF risk at the selected horizon (default 10 years),
    which is the headline, the risk to age 90, the competing non-HF death risk
    over the same horizon as the headline, and HF-free life expectancy. The two
    HF risk measures declare `NoBandsPublished`, so the base emits the design
    §6.6 standing warning; the competing-death and life-expectancy measures are
    `NOT_APPLICABLE` and stay silent.
    """

    # Task 29 ran the design §16 procedure. `ehag100` Sec 4.1.2 names the score
    # in prose (`chk_024_01_5845df18`: "The ESC SMART2-HF risk score was derived
    # to estimate 10-year risk of HF in people with pre-existing ASCVD") and
    # assigns it no class, so that chunk is the recommendation node. The node that
    # states what the score is for is `tbl_ehag098-T4` (population "With
    # pre-existing ASCVD and without HF", outcome "Incident HF"), so it is the
    # definition node; it carries no class, which is why the class-free note moved
    # to the chunk that discusses the score. Neither node publishes risk strata, so
    # `bands` stays null and `primary_publication` carries the model's own source.
    # T4's footnote is the source of the do-not-sum warning below.
    guideline = Guideline(
        episode="ehag100",
        # Both slots sit in the declared episode; the 2026 CKD table that lists
        # the score is cited as the source of the population and age criterion,
        # not as 2026 HF's definition of it.
        definition=(
            "chk_024_01_5845df18 (ehag100 Sec 4.1.2 names SMART2-HF and states "
            "what it estimates: incident HF in people with established ASCVD)"
        ),
        recommendation=(
            "chk_024_01_5845df18 (ehag100 Sec 4.1.2: the use of risk scores 'may "
            "be considered'; no recommendation class assigned); population, age "
            "criterion and the do-not-sum footnote are tbl_ehag098-T4 (2026 "
            "CKD/ESC-ERA Table 4)"
        ),
        primary_publication=(
            "Reitsma TH, Lim CE, Gynnild MN, Kaptoge S, Loo L, Holtrop J, et al; "
            "UCC-SMART study group & the ESC Cardiovascular Risk Collaboration. "
            "Prediction of incident heart failure in established atherosclerotic "
            "cardiovascular disease: the SMART2-HF model. Eur Heart J "
            "2026;47(34):4743-4757. doi:10.1093/eurheartj/ehag153. "
            "PMID 41810961, PMC13549727."
        ),
    )
    # What a DEFAULT call (years=10) declares; the per-call set is resolved by
    # `measures_for`, because two of the four keys name the selected horizon.
    measures = _measures_for_years(10)
    # `staticmethod` because a function stored on the class is a descriptor: the
    # base's `self.headline(validated)` would bind `self` and pass it first.
    headline = staticmethod(_headline_for)

    @property
    def name(self) -> str:
        return "smart2_hf"

    @property
    def description(self) -> str:
        return (
            "SMART2-HF estimates the 10-year (or 1-, 5-year) and lifetime risk "
            "of incident heart failure - HF hospitalisation or HF death - in "
            "patients aged 40-90 with established ASCVD (CAD, CeVD, PAD or "
            "AAA) who do NOT have heart failure. Use it alongside smart2, "
            "which predicts recurrent atherothrombotic events in the same "
            "population; do not sum the two risks. Takes 15 predictors: age, "
            "sex, years since first ASCVD diagnosis, the four vascular beds, "
            "atrial fibrillation, diabetes, current smoking, systolic blood "
            "pressure, BMI, CRP (optional, defaults to 2.0 mg/L), eGFR, "
            "non-HDL cholesterol and European risk region. There is no aspirin "
            "field. Risk is adjusted for competing non-HF mortality via a "
            "lifetable; the result also reports lifetime risk, competing "
            "non-HF death and HF-free life expectancy. No guideline risk "
            "categories exist for this score."
        )

    def get_input_model(self) -> type[Smart2HfInput]:
        return Smart2HfInput

    def measures_for(self, validated: Smart2HfInput) -> tuple[MeasureSpec, ...]:
        """The four measures this call emits, two of them named for `years`.

        `hf_risk_<years>` and `competing_non_hf_death_<years>` carry the selected
        horizon in their key, so that pair cannot be declared once on the class
        (design §10.2). The `years` selector moves the headline pointer and
        renames those two keys; nothing is hidden by its default, because the
        lifetime risk is emitted whatever `years` says (design §5.2).
        """
        return _measures_for_years(validated.years)

    def _compute(self, p: Smart2HfInput) -> Computation:
        """Compute the SMART2-HF lifetables from validated input.

        The arithmetic is untouched by the migration: the same two linear
        predictors, the same `exp()` of each, the same 1-year lifetable run
        twice (once for the selected horizon, once to age 90), and the same
        `* 100`. Only the three `round(..., 2)` calls and the one
        `round(..., 1)` leave, to become the measures' declared 2 dp / 1 dp
        precisions (design §10.1).
        """
        lp_hf, lp_non_hf_death = _linear_predictors(p)
        start_age = int(p.age)

        horizon = _run_lifetable(start_age, math.exp(lp_hf), math.exp(lp_non_hf_death), p.years)
        lifetime = _run_lifetable(start_age, math.exp(lp_hf), math.exp(lp_non_hf_death), None)

        return Computation(
            values={
                f"hf_risk_{p.years}y": horizon.hf_risk * 100,
                "hf_risk_lifetime": lifetime.hf_risk * 100,
                f"competing_non_hf_death_{p.years}y": horizon.non_hf_death_risk * 100,
                "hf_free_life_expectancy": lifetime.hf_free_life_expectancy,
            },
            assumptions=self._input_assumptions(p),
            defaulted_prose=self._hscrp_defaulted_prose(p),
            warnings=self._build_warnings(p, horizon, lifetime),
        )

    @staticmethod
    def _hscrp_defaulted_prose(p: Smart2HfInput) -> dict[str, str]:
        """The centring default stated as a fact, for the `defaulted` ledger row (spec §4.3).

        `hscrp`'s model default *is* the model's own centring value, so the CRP term
        contributes exactly zero to both linear predictors. The generated default
        sentence can only name the number; this row has to say what the number does,
        which is the fact the retired `imputed_input` warning and Assumption used to
        carry. The state stays `defaulted` and never `ignored`: the field was read, it
        just landed on nothing (spec §5).
        """
        if "hscrp" in p.model_fields_set:
            return {}
        return {
            "hscrp": (
                f"not supplied; defaulted to {CRP_DEFAULT_MG_L} mg/L, the model's own "
                "centring value (derivation-cohort median 1.8-2.1 mg/L), so the CRP "
                "term contributes zero to the linear predictor"
            )
        }

    @staticmethod
    def _input_assumptions(p: Smart2HfInput) -> list[Assumption]:
        """Disclose what the calculator decided on the caller's behalf (§9.1, §9.3).

        The input model has two defaults and only one of them is an Assumption.
        `years` is a selector: it moves the headline pointer and names the horizon of
        two measure keys, so it is a `defaulted_selector` record and never a warning —
        a result-level decision, not an input's provenance. `hscrp` is a predictor,
        and its value is now the ledger's to state: see `_hscrp_defaulted_prose`.
        """
        assumptions: list[Assumption] = []

        if "years" not in p.model_fields_set:
            assumptions.append(
                Assumption(
                    kind="defaulted_selector",
                    field="years",
                    value=p.years,
                    reason=(
                        "'years' was not supplied, so the headline and the two "
                        "measure keys that name the selected horizon use the "
                        "default 10-year horizon; the lifetime risk is reported "
                        "regardless."
                    ),
                )
            )
        return assumptions

    def _build_warnings(
        self, p: Smart2HfInput, horizon: _Lifetable, lifetime: _Lifetable
    ) -> list[Warning]:
        """Non-blocking notes about the prediction (never exceptions).

        The prose is the same as before the migration; only the container
        changes, from a bare string to a registered code plus that message, so
        the contract suite can assert a disclosure by code instead of matching
        text (design §9.2). The `no_published_risk_categories` warning is absent
        here on purpose: the base emits it from the two `NoBandsPublished`
        declarations. The CRP note is absent because both it and the matching
        Assumption are retired: the `defaulted` ledger row
        `_hscrp_defaulted_prose` states the centring value and what it contributes
        (spec §3). The paper's 15-30% decision-curve thresholds are not attached to
        any clinical action, so design §7 leaves `actions` null on every measure here.
        """
        warnings: list[Warning] = []

        if int(p.age) > 80:
            warnings.append(
                Warning(
                    code="extrapolated_predictor",
                    message=(
                        "Age above 80: external validation of 10-year predicted risk "
                        "covered patients up to age 80."
                    ),
                )
            )
        if p.egfr < 30:
            warnings.append(
                Warning(
                    code="extrapolated_predictor",
                    message=(
                        "eGFR below 30 mL/min/1.73 m2: the 2026 ESC/ERA CKD guideline "
                        "notes these scores are not for use in patients with kidney "
                        "failure (eGFR <15 is rejected outright)."
                    ),
                )
            )
        if horizon.clamped_intervals or lifetime.clamped_intervals:
            warnings.append(
                Warning(
                    code="lifetable_interval_clamped",
                    message=(
                        "Predicted risk is very high: at least one 1-year interval had "
                        "no event-free survival left, so longer horizons return the "
                        "same value."
                    ),
                )
            )
        if lifetime.life_expectancy_censored:
            warnings.append(
                Warning(
                    code="median_age_censored",
                    message=(
                        "HF-free survival stays above 50% to age 90, so HF-free life "
                        "expectancy is reported as the model's age ceiling (90.0) "
                        "rather than a median."
                    ),
                )
            )
        warnings.append(
            Warning(
                code="do_not_sum_with_score2_cvd",
                message=(
                    "Do not sum this risk with smart2: the 2026 ESC/ERA CKD guideline "
                    "warns that combined estimates from separate equations could be "
                    "inflated."
                ),
            )
        )
        return warnings
