"""LIFE-Preserved: prediction of HF hospitalization or CV death in HFpEF.

Estimates the competing-risk-adjusted 1-, 2-, 5- and 10-year and lifetime risk
of first heart failure (HF) hospitalization or cardiovascular (CV) death in
patients with established HFpEF (LVEF >= 50%), together with the competing risk
of non-CV death and HF hospitalization-free life expectancy. Optionally applies
cause-specific treatment hazard ratios to predict on-treatment risk.

Primary source (all coefficients, baseline survivals and treatment HRs below
are transcribed from this paper's Supplementary Material):
    Reitsma TH, Savarese G, Kuzma L, Deo SV, Pennells L, Hageman SHJ, et al;
    CVD-COVID-UK/COVID-IMPACT Consortium & the ESC Cardiovascular Risk
    Collaboration. Risk prediction in patients with heart failure with
    preserved ejection fraction: the LIFE-Preserved model.
    Eur Heart J 2026;47(34):4773-4788. doi:10.1093/eurheartj/ehag182.
    PMID 41810940, PMC13549728.
    - Supplementary Tables S7a / S7b - sex-specific 3-month interval baseline
      survival for both outcomes, interval start ages 40.00-89.75
    - Supplementary Table S8 - the four linear predictors
    - Supplementary Table S5 - suggested hazard ratios for risk-modifying
      therapies
    - Supplementary Methods, "Lifetime prediction using lifetable method" -
      the lifetable arithmetic and a worked example lifetable

Guideline cross-references:
    2026 ESC HF guidelines (ehag100), Sec 4.3 "Risk prediction in patients
    with established heart failure" (corpus node
    `sec_030_43_risk_prediction_in_patients_with_established_heart_failure`,
    chunk `chk_030_01_7dc0a3e4`):
        "Several risk scores have been developed to predict HFH and mortality
        among ambulatory patients with established HF, including e.g. the
        MAGGIC risk score, the Seattle Heart Failure Model, and the more
        recent ESC initiated LIFE-HF (HFrEF) and LIFE-Preserved (HFpEF). ...
        Although pharmacological treatments are indicated in patients with
        established HF regardless of estimated risks ..., these risk scores
        may be helpful in identifying high-risk patients that may benefit from
        closer follow-up and to facilitate discussions around patient goals of
        care."
    No recommendation class is assigned to it.
    2026 ESC/ERA CKD guidelines (ehag098), Sec 4.2.1, Table 4
    (`tbl_ehag098-T4`), which lists LIFE-Preserved among the scores that
    incorporate eGFR - "With pre-existing HFpEF", age >= 40, any diabetes
    status, outcome "Any-year or lifetime risk of HF hospitalization or CV
    death" - and footnotes:
        "Scores not for use in patients with kidney failure. Risk of ASCVD and
        HF from separate equations should not be summed as combined estimates
        could be inflated."

This module is deliberately self-contained: its coefficients, tables and
numeric helpers live here rather than in a module shared with `smart2_hf` or
`score2_hf`, even though all three run a lifetable (ADR-0003, the design record
kept in git history at tag v0.3.0). LIFE-Preserved is a
different model from both: it predicts a *recurrent* HF event in patients who
already have HFpEF, it is built from two entirely separate sex-specific models
rather than one model with sex interactions, and it steps in 3-month rather
than 1-year intervals.

Six implementation details that are easy to get wrong:

1. It is a 3-month lifetable, not an annual one. Table S7 gives 200 interval
   survivals per outcome per sex, for interval start ages 40.00, 40.25, ...
   89.75. An N-year risk is the sum of the first 4N interval incidences.
2. Interval event-free survival is ADDITIVE: S_interval = 1 - (1 - S_H) -
   (1 - S_N), i.e. S_H + S_N - 1, not the product of the two survivals. The
   published example lifetable matches the additive form exactly.
3. Interval incidence is weighted by the cumulative event-free survival at the
   START of the interval. The paper describes this as splitting the probability
   of "any event" between the two outcomes by their relative risk, which is
   algebraically identical because (1 - S_H) + (1 - S_N) = 1 - S_interval.
4. The linear predictor is NOT constant across the lifetable. Two terms vary
   by interval: the diabetes age interaction uses the age *at that interval*
   ("age_vector is a sequence of ages (in rounded 3-month intervals) from the
   patient's current age up to 89.75 years"), and the first-year adjustment
   after a recent HF hospitalization applies to the first four intervals only.
   Hoisting exp(LP) out of the interval loop - as `smart2_hf` correctly does -
   would silently mispredict every diabetic patient and every patient
   hospitalized in the last 6 months.
5. Every continuous term is centred: (BMI^2 - 25^2), (BMI^3 - 25^3),
   (HR^2 - 80^2), (eGFR^2 - 65^2), (Hb^2 - 8^2), ln(NT-proBNP) - ln(1250).
   Writing c*x^2 instead of c*(x^2 - ref^2) changes the intercept and shifts
   every prediction. Haemoglobin is in mmol/L (centred at 8), NOT g/dL.
6. There is no regional recalibration. Unlike SCORE2-HF and SMART2-HF,
   LIFE-Preserved publishes no region-specific factors for clinical use; the
   expected-observed ratios in Supplementary Table S11 are per-validation-
   cohort and per-horizon diagnostics, not user options. Predictions are
   Swedish HF Registry baseline hazards, and a standing warning says so.

Verification: three independent published anchors, all reproduced. (a) The
Supplementary worked lifetable - a 75-year-old woman with atrial fibrillation,
BMI 30, Hb 7.8, eGFR 55, heart rate 75, NT-proBNP 2120, prior HF
hospitalization but none in the past 6 months, NYHA II - reproduces all 17
printed interval rows to <= 1e-2 percentage points (the paper prints 2 dp and
is itself internally inconsistent at 5e-3: at age 75 it prints 97.44 + 99.44 -
100 = 96.88 as 96.89), along with its 2-year risk of 18.19%, its lifetime risks
of 66.20% (HF hospitalization or CV death) and 22.09% (non-CV death), its
cumulative event-free survival at 90 of 11.71% and its HF
hospitalization-free life expectancy of 80.4 years. (b) Both main-text Figure 3
example patients reproduce their published 2-year, 10-year and lifetime risks
untreated and on an SGLT2 inhibitor (HR 0.81), including the three absolute
risk reductions and the +0.6 / +1.7 event-free years gained. (c) Every
coefficient set reproduces the Table 2 hazard ratios to printed precision.
See `tests/test_life_preserved.py`.

One published property to be aware of when reading results: the paper truncated
continuous predictors at the 1st and 99th percentiles, which it does not
publish, so the input bounds below are permissive rather than truncating. The
quadratic and cubic terms therefore turn over outside the observed range - the
heart-rate hazard peaks near 107 b.p.m. in women and 87 in men, and above that
a higher heart rate estimates *less* risk. That is the published model's shape,
not an implementation artefact.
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

# Tables S7a/S7b cover 3-month intervals starting at ages 40.00-89.75, so the
# lifetable cannot run past age 90. The paper: "Patients aged 40-89 years were
# included in the external validation analyses, as the LIFE-Preserved model
# estimates risks up to age 90, allowing 1-year risk prediction for
# individuals aged 89 years."
MIN_AGE = 40
MAX_AGE = 90
MAX_HORIZON_YEARS = 10
INTERVAL_YEARS = 0.25
INTERVALS_PER_YEAR = 4
N_INTERVALS = 200  # ages 40.00, 40.25, ..., 89.75

# Reference (centring) values used by both linear predictors. The paper uses
# the same reference patient for both sexes: "all binary predictors at 0 and
# the following levels for continuous predictors: age at baseline 40 years,
# NT-proBNP 1250 pg/mL, BMI 25 kg/m2, heartrate 80 bpm, eGFR 65 mL/min/1.73m2,
# haemoglobin 8 mmol/L".
REF_AGE = 40.0
REF_NT_PROBNP = 1250.0
REF_BMI = 25.0
REF_HEART_RATE = 80.0
REF_EGFR = 65.0
REF_HEMOGLOBIN = 8.0

# Sex centering factors, Table S8 (subtracted as ln inside each LP).
_SEX_CENTERING_HF_CV_DEATH = {"female": 1.014965, "male": 1.002295}
_SEX_CENTERING_NON_CV_DEATH = {"female": 1.266831, "male": 1.232154}

# Table S8, first-year adjustment. Added to each LP for the first four
# 3-month intervals, and only for patients hospitalized for HF in the previous
# 6 months. Table 2 footnote b: "Time-varying effect, only applies to the
# first year of risk predictions and is on top of the effect of prior heart
# failure hospitalization at any time." The corresponding Table 2 HRs are
# 2.06 (women) / 1.97 (men) for HF hospitalization or CV death and 1.26 for
# both sexes' non-CV death.
_FIRST_YEAR_ADJUSTMENT = {
    "female": {"hf_cv_death": 0.72502722807, "non_cv_death": 0.2322771358},
    "male": {"hf_cv_death": 0.6767350532, "non_cv_death": 0.23080253030},
}

# Table S8, diabetes x age interaction on the HF hospitalization or CV death
# outcome only, multiplied by the age AT THE INTERVAL being evaluated (the
# "age_vector"). Applied only when diabetes is present. Table 2 footnote a
# quotes the resulting HR at age 70: 1.53 (women) / 1.39 (men).
_DIABETES_AGE_INTERACTION = {"female": -0.01744246329, "male": -0.0211031719}

# Table S5 - suggested cause-specific hazard ratios for risk-modifying
# therapies, applied as + ln(HR) to the HF hospitalization or CV death linear
# predictor. "Assumed no effect" on non-CV death. For combinations of
# treatments the HRs are multiplied (Supplementary Methods, "Individualized
# treatment benefit").
class LifePreservedTherapy(StrEnum):
    """Risk-modifying therapies with a suggested HR in Supplementary Table S5.

    The HRs are illustrative: "These should be updated as new treatments and
    trial results become available", and "all trials used in this population
    had additional in- and exclusion criteria".
    """

    SGLT2_INHIBITOR = "sglt2_inhibitor"
    FINERENONE = "finerenone"
    SEMAGLUTIDE = "semaglutide"
    TIRZEPATIDE = "tirzepatide"


_THERAPY_ALIASES = {
    "sglt2": "sglt2_inhibitor",
    "sglt2i": "sglt2_inhibitor",
    "sglt2_inhibitors": "sglt2_inhibitor",
    "sodium_glucose_cotransporter_2_inhibitor": "sglt2_inhibitor",
    "empagliflozin": "sglt2_inhibitor",
    "dapagliflozin": "sglt2_inhibitor",
    "nonsteroidal_mra": "finerenone",
    "ns_mra": "finerenone",
}

_THERAPY_HAZARD_RATIOS: dict[LifePreservedTherapy, float] = {
    # Meta-analysis (DELIVER + EMPEROR-Preserved)
    LifePreservedTherapy.SGLT2_INHIBITOR: 0.81,
    # FINEARTS-HF
    LifePreservedTherapy.FINERENONE: 0.84,
    # Pooled SELECT, FLOW, STEP-HFpEF and STEP-HFpEF DM; HFpEF with BMI > 27
    LifePreservedTherapy.SEMAGLUTIDE: 0.69,
    # SUMMIT; HFpEF with BMI > 27
    LifePreservedTherapy.TIRZEPATIDE: 0.62,
}

# Table S5 "Applies to" column: the two incretin trials enrolled HFpEF
# patients with BMI above 27 kg/m2.
_THERAPY_MIN_BMI: dict[LifePreservedTherapy, float] = {
    LifePreservedTherapy.SEMAGLUTIDE: 27.0,
    LifePreservedTherapy.TIRZEPATIDE: 27.0,
}


def _normalize_therapy(value: "str | LifePreservedTherapy") -> LifePreservedTherapy:
    """Normalize one therapy name (case/separator/alias insensitive)."""
    if isinstance(value, LifePreservedTherapy):
        return value
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    normalized = _THERAPY_ALIASES.get(normalized, normalized)
    return LifePreservedTherapy(normalized)


def _normalize_therapies(value) -> list:
    """Normalize a list (or single string) of therapies."""
    if isinstance(value, str) or isinstance(value, LifePreservedTherapy):
        value = [value]
    return [_normalize_therapy(v) for v in value]


class HfHospitalizationStatus(StrEnum):
    """Prior HF hospitalization, as the two Table 2 rows define it.

    Three states rather than two booleans, because a hospitalization within
    the past 6 months ("recent") is also a hospitalization at any time
    ("prior"): the first-year adjustment sits on top of the prior term, so the
    combination prior=false / recent=true does not exist.
    """

    NEVER = "never"
    PRIOR = "prior"
    RECENT = "recent"


_HF_HOSPITALIZATION_ALIASES = {
    "no": "never",
    "none": "never",
    "false": "never",
    "0": "never",
    "yes": "prior",
    "past": "prior",
    "earlier": "prior",
    "more_than_6_months": "prior",
    "beyond_6_months": "prior",
    "within_6_months": "recent",
    "past_6_months": "recent",
    "last_6_months": "recent",
}


def _normalize_hf_hospitalization(
    value: "str | HfHospitalizationStatus",
) -> HfHospitalizationStatus:
    """Normalize an HF hospitalization history value (case/alias insensitive)."""
    if isinstance(value, HfHospitalizationStatus):
        return value
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    normalized = _HF_HOSPITALIZATION_ALIASES.get(normalized, normalized)
    return HfHospitalizationStatus(normalized)


class NyhaClass(StrEnum):
    """NYHA functional class. The model contrasts III/IV against I/II."""

    I = "i"
    II = "ii"
    III = "iii"
    IV = "iv"


_NYHA_ALIASES = {
    "1": "i",
    "2": "ii",
    "3": "iii",
    "4": "iv",
    "nyha_1": "i",
    "nyha_2": "ii",
    "nyha_3": "iii",
    "nyha_4": "iv",
    "class_i": "i",
    "class_ii": "ii",
    "class_iii": "iii",
    "class_iv": "iv",
    "nyha_i": "i",
    "nyha_ii": "ii",
    "nyha_iii": "iii",
    "nyha_iv": "iv",
}


def _normalize_nyha(value: "str | NyhaClass") -> NyhaClass:
    """Normalize a NYHA class (case/separator/alias insensitive)."""
    if isinstance(value, NyhaClass):
        return value
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    normalized = _NYHA_ALIASES.get(normalized, normalized)
    return NyhaClass(normalized)


# ── Baseline 3-month interval survivals (Supplementary Tables S7a / S7b) ─────
# Keyed by the age at the START of the 3-month interval; value is
# (women, men). These are the smoothed baseline survivals of the reference
# patient, i.e. the probability of surviving that interval free of the
# respective outcome, before any individual relative hazard is applied.
#
# Two features of the published table are real and must not be "corrected":
#  - S7a is NOT monotone: smoothed with LOESS, primary-outcome survival rises
#    from age 40 to a maximum near age 81 and only then falls. SwedeHF's median
#    age at registration is 80, so the young-age intervals are thin.
#  - S7b IS strictly decreasing: smoothed with an exponential (non-linear
#    least squares) fit "to ensure survival probabilities remained below one".

# Table S7a - 3-month baseline survival for HF hospitalization or CV death.
# Smoothed with LOESS: note the rise from age 40 to a maximum near age 81.
_BASELINE_3M_SURVIVAL_HF_CV_DEATH: dict[float, tuple[float, float]] = {
    40.00: (0.991152, 0.993511), 40.25: (0.991332, 0.993579), 40.50: (0.991513, 0.993646),
    40.75: (0.991694, 0.993714), 41.00: (0.991873, 0.99378), 41.25: (0.99205, 0.993846),
    41.50: (0.992225, 0.993912), 41.75: (0.992396, 0.993976), 42.00: (0.992563, 0.994039),
    42.25: (0.992724, 0.994101), 42.50: (0.99288, 0.994162), 42.75: (0.993028, 0.994221),
    43.00: (0.993169, 0.994279), 43.25: (0.993305, 0.994335), 43.50: (0.993441, 0.994391),
    43.75: (0.993576, 0.994446), 44.00: (0.993708, 0.9945), 44.25: (0.993839, 0.994554),
    44.50: (0.993968, 0.994607), 44.75: (0.994093, 0.994659), 45.00: (0.994215, 0.99471),
    45.25: (0.994334, 0.994761), 45.50: (0.994448, 0.99481), 45.75: (0.994558, 0.994858),
    46.00: (0.994662, 0.994906), 46.25: (0.994763, 0.994952), 46.50: (0.994862, 0.994998),
    46.75: (0.99496, 0.995043), 47.00: (0.995054, 0.995087), 47.25: (0.995147, 0.99513),
    47.50: (0.995237, 0.995172), 47.75: (0.995324, 0.995214), 48.00: (0.995409, 0.995254),
    48.25: (0.995491, 0.995294), 48.50: (0.995569, 0.995334), 48.75: (0.995645, 0.995372),
    49.00: (0.995717, 0.99541), 49.25: (0.995786, 0.995448), 49.50: (0.995851, 0.995484),
    49.75: (0.995914, 0.99552), 50.00: (0.995973, 0.995555), 50.25: (0.99603, 0.995589),
    50.50: (0.996084, 0.995622), 50.75: (0.996135, 0.995655), 51.00: (0.996184, 0.995686),
    51.25: (0.99623, 0.995717), 51.50: (0.996274, 0.995747), 51.75: (0.996315, 0.995777),
    52.00: (0.996354, 0.995805), 52.25: (0.996391, 0.995834), 52.50: (0.996423, 0.99586),
    52.75: (0.996449, 0.995884), 53.00: (0.99647, 0.995907), 53.25: (0.996486, 0.995927),
    53.50: (0.996497, 0.995946), 53.75: (0.996506, 0.995963), 54.00: (0.996512, 0.99598),
    54.25: (0.996517, 0.995996), 54.50: (0.996521, 0.996011), 54.75: (0.996524, 0.996026),
    55.00: (0.996528, 0.996041), 55.25: (0.996534, 0.996057), 55.50: (0.996541, 0.996073),
    55.75: (0.996549, 0.996089), 56.00: (0.996556, 0.996104), 56.25: (0.996561, 0.996119),
    56.50: (0.996564, 0.996134), 56.75: (0.996568, 0.996148), 57.00: (0.99657, 0.996162),
    57.25: (0.996573, 0.996176), 57.50: (0.996576, 0.996189), 57.75: (0.99658, 0.996203),
    58.00: (0.996585, 0.996216), 58.25: (0.996591, 0.99623), 58.50: (0.996598, 0.996243),
    58.75: (0.996609, 0.996257), 59.00: (0.996623, 0.99627), 59.25: (0.99664, 0.996283),
    59.50: (0.996659, 0.996296), 59.75: (0.996681, 0.996309), 60.00: (0.996704, 0.996321),
    60.25: (0.996727, 0.996334), 60.50: (0.996751, 0.996346), 60.75: (0.996775, 0.996359),
    61.00: (0.996798, 0.996371), 61.25: (0.996819, 0.996383), 61.50: (0.996839, 0.996396),
    61.75: (0.996856, 0.996408), 62.00: (0.996873, 0.99642), 62.25: (0.996891, 0.996432),
    62.50: (0.996911, 0.996444), 62.75: (0.996931, 0.996456), 63.00: (0.996952, 0.996467),
    63.25: (0.996973, 0.996479), 63.50: (0.996994, 0.996491), 63.75: (0.997015, 0.996502),
    64.00: (0.997036, 0.996514), 64.25: (0.997056, 0.996526), 64.50: (0.997075, 0.996538),
    64.75: (0.997093, 0.996551), 65.00: (0.99711, 0.996564), 65.25: (0.997126, 0.996578),
    65.50: (0.997142, 0.996592), 65.75: (0.997158, 0.996608), 66.00: (0.997173, 0.996623),
    66.25: (0.997188, 0.996639), 66.50: (0.997203, 0.996655), 66.75: (0.997218, 0.996671),
    67.00: (0.997232, 0.996687), 67.25: (0.997246, 0.996702), 67.50: (0.99726, 0.996717),
    67.75: (0.997274, 0.996731), 68.00: (0.997288, 0.996744), 68.25: (0.997302, 0.996758),
    68.50: (0.997316, 0.996772), 68.75: (0.99733, 0.996786), 69.00: (0.997344, 0.996801),
    69.25: (0.997359, 0.996816), 69.50: (0.997373, 0.996831), 69.75: (0.997387, 0.996846),
    70.00: (0.997401, 0.996861), 70.25: (0.997414, 0.996875), 70.50: (0.997428, 0.996889),
    70.75: (0.99744, 0.996902), 71.00: (0.997452, 0.996914), 71.25: (0.997464, 0.996925),
    71.50: (0.997476, 0.996937), 71.75: (0.997487, 0.996949), 72.00: (0.997497, 0.99696),
    72.25: (0.997508, 0.996972), 72.50: (0.997518, 0.996984), 72.75: (0.997528, 0.996995),
    73.00: (0.997537, 0.997006), 73.25: (0.997546, 0.997016), 73.50: (0.997555, 0.997026),
    73.75: (0.997564, 0.997036), 74.00: (0.997572, 0.997045), 74.25: (0.99758, 0.997053),
    74.50: (0.997587, 0.997061), 74.75: (0.997595, 0.997069), 75.00: (0.997602, 0.997077),
    75.25: (0.997609, 0.997085), 75.50: (0.997616, 0.997093), 75.75: (0.997622, 0.997101),
    76.00: (0.997628, 0.997108), 76.25: (0.997634, 0.997115), 76.50: (0.997639, 0.997121),
    76.75: (0.997645, 0.997127), 77.00: (0.997649, 0.997132), 77.25: (0.997654, 0.997136),
    77.50: (0.997658, 0.99714), 77.75: (0.997662, 0.997143), 78.00: (0.997666, 0.997146),
    78.25: (0.997669, 0.997149), 78.50: (0.997672, 0.997152), 78.75: (0.997675, 0.997154),
    79.00: (0.997677, 0.997156), 79.25: (0.99768, 0.997157), 79.50: (0.997682, 0.997158),
    79.75: (0.997683, 0.997159), 80.00: (0.997685, 0.997159), 80.25: (0.997686, 0.997159),
    80.50: (0.997687, 0.997159), 80.75: (0.997688, 0.997158), 81.00: (0.997689, 0.997157),
    81.25: (0.997689, 0.997155), 81.50: (0.997689, 0.997153), 81.75: (0.997689, 0.997151),
    82.00: (0.997689, 0.997149), 82.25: (0.997688, 0.997146), 82.50: (0.997687, 0.997143),
    82.75: (0.997686, 0.997139), 83.00: (0.997685, 0.997135), 83.25: (0.997683, 0.99713),
    83.50: (0.997681, 0.997126), 83.75: (0.997679, 0.99712), 84.00: (0.997676, 0.997115),
    84.25: (0.997673, 0.997109), 84.50: (0.99767, 0.997102), 84.75: (0.997667, 0.997095),
    85.00: (0.997664, 0.997088), 85.25: (0.99766, 0.997081), 85.50: (0.997656, 0.997073),
    85.75: (0.997651, 0.997065), 86.00: (0.997647, 0.997056), 86.25: (0.997642, 0.997047),
    86.50: (0.997637, 0.997037), 86.75: (0.997631, 0.997028), 87.00: (0.997626, 0.997017),
    87.25: (0.99762, 0.997007), 87.50: (0.997614, 0.996996), 87.75: (0.997607, 0.996985),
    88.00: (0.9976, 0.996973), 88.25: (0.997593, 0.996961), 88.50: (0.997586, 0.996948),
    88.75: (0.997579, 0.996935), 89.00: (0.997571, 0.996922), 89.25: (0.997563, 0.996908),
    89.50: (0.997554, 0.996894), 89.75: (0.997546, 0.99688),
}

# Table S7b - 3-month baseline survival for the competing outcome, non-CV death.
# Smoothed with an exponential fit: strictly decreasing from age 40 onwards.
_BASELINE_3M_SURVIVAL_NON_CV_DEATH: dict[float, tuple[float, float]] = {
    40.00: (0.998331, 0.998386), 40.25: (0.998301, 0.998351), 40.50: (0.99827, 0.998316),
    40.75: (0.998238, 0.99828), 41.00: (0.998206, 0.998243), 41.25: (0.998174, 0.998205),
    41.50: (0.998141, 0.998167), 41.75: (0.998107, 0.998127), 42.00: (0.998073, 0.998087),
    42.25: (0.998038, 0.998046), 42.50: (0.998002, 0.998004), 42.75: (0.997966, 0.997962),
    43.00: (0.997929, 0.997918), 43.25: (0.997891, 0.997873), 43.50: (0.997853, 0.997828),
    43.75: (0.997814, 0.997781), 44.00: (0.997774, 0.997734), 44.25: (0.997734, 0.997685),
    44.50: (0.997693, 0.997636), 44.75: (0.997651, 0.997585), 45.00: (0.997608, 0.997533),
    45.25: (0.997565, 0.99748), 45.50: (0.99752, 0.997426), 45.75: (0.997475, 0.997371),
    46.00: (0.99743, 0.997315), 46.25: (0.997383, 0.997257), 46.50: (0.997335, 0.997198),
    46.75: (0.997287, 0.997138), 47.00: (0.997238, 0.997077), 47.25: (0.997188, 0.997014),
    47.50: (0.997137, 0.996951), 47.75: (0.997085, 0.996885), 48.00: (0.997032, 0.996818),
    48.25: (0.996978, 0.99675), 48.50: (0.996923, 0.996681), 48.75: (0.996867, 0.996609),
    49.00: (0.99681, 0.996537), 49.25: (0.996752, 0.996463), 49.50: (0.996693, 0.996387),
    49.75: (0.996633, 0.996309), 50.00: (0.996572, 0.99623), 50.25: (0.99651, 0.996149),
    50.50: (0.996446, 0.996067), 50.75: (0.996382, 0.995983), 51.00: (0.996316, 0.995897),
    51.25: (0.996249, 0.995809), 51.50: (0.996181, 0.995719), 51.75: (0.996112, 0.995627),
    52.00: (0.996041, 0.995533), 52.25: (0.995969, 0.995438), 52.50: (0.995896, 0.99534),
    52.75: (0.995822, 0.99524), 53.00: (0.995746, 0.995138), 53.25: (0.995669, 0.995034),
    53.50: (0.99559, 0.994927), 53.75: (0.99551, 0.994819), 54.00: (0.995428, 0.994708),
    54.25: (0.995345, 0.994594), 54.50: (0.995261, 0.994478), 54.75: (0.995175, 0.99436),
    55.00: (0.995087, 0.994239), 55.25: (0.994998, 0.994116), 55.50: (0.994907, 0.99399),
    55.75: (0.994815, 0.993861), 56.00: (0.994721, 0.993729), 56.25: (0.994625, 0.993595),
    56.50: (0.994527, 0.993458), 56.75: (0.994428, 0.993318), 57.00: (0.994327, 0.993174),
    57.25: (0.994224, 0.993028), 57.50: (0.994119, 0.992879), 57.75: (0.994012, 0.992726),
    58.00: (0.993903, 0.99257), 58.25: (0.993793, 0.992411), 58.50: (0.99368, 0.992248),
    58.75: (0.993565, 0.992082), 59.00: (0.993448, 0.991913), 59.25: (0.993329, 0.991739),
    59.50: (0.993208, 0.991562), 59.75: (0.993085, 0.991381), 60.00: (0.992959, 0.991197),
    60.25: (0.992832, 0.991008), 60.50: (0.992701, 0.990815), 60.75: (0.992569, 0.990619),
    61.00: (0.992434, 0.990417), 61.25: (0.992297, 0.990212), 61.50: (0.992157, 0.990002),
    61.75: (0.992014, 0.989788), 62.00: (0.991869, 0.989569), 62.25: (0.991722, 0.989346),
    62.50: (0.991571, 0.989117), 62.75: (0.991418, 0.988884), 63.00: (0.991263, 0.988646),
    63.25: (0.991104, 0.988403), 63.50: (0.990942, 0.988154), 63.75: (0.990778, 0.9879),
    64.00: (0.990611, 0.987641), 64.25: (0.99044, 0.987376), 64.50: (0.990266, 0.987106),
    64.75: (0.99009, 0.986829), 65.00: (0.98991, 0.986547), 65.25: (0.989727, 0.986259),
    65.50: (0.98954, 0.985964), 65.75: (0.98935, 0.985664), 66.00: (0.989157, 0.985356),
    66.25: (0.98896, 0.985043), 66.50: (0.988759, 0.984722), 66.75: (0.988555, 0.984395),
    67.00: (0.988348, 0.98406), 67.25: (0.988136, 0.983719), 67.50: (0.987921, 0.98337),
    67.75: (0.987701, 0.983013), 68.00: (0.987478, 0.982649), 68.25: (0.987251, 0.982278),
    68.50: (0.987019, 0.981898), 68.75: (0.986783, 0.98151), 69.00: (0.986543, 0.981114),
    69.25: (0.986299, 0.980709), 69.50: (0.98605, 0.980296), 69.75: (0.985797, 0.979873),
    70.00: (0.985539, 0.979442), 70.25: (0.985277, 0.979001), 70.50: (0.985009, 0.978551),
    70.75: (0.984737, 0.978092), 71.00: (0.98446, 0.977622), 71.25: (0.984178, 0.977143),
    71.50: (0.983891, 0.976653), 71.75: (0.983598, 0.976153), 72.00: (0.9833, 0.975642),
    72.25: (0.982997, 0.97512), 72.50: (0.982688, 0.974587), 72.75: (0.982374, 0.974042),
    73.00: (0.982054, 0.973486), 73.25: (0.981728, 0.972917), 73.50: (0.981397, 0.972337),
    73.75: (0.981059, 0.971744), 74.00: (0.980715, 0.971139), 74.25: (0.980365, 0.97052),
    74.50: (0.980008, 0.969889), 74.75: (0.979645, 0.969243), 75.00: (0.979276, 0.968584),
    75.25: (0.978899, 0.967911), 75.50: (0.978516, 0.967223), 75.75: (0.978126, 0.966521),
    76.00: (0.977729, 0.965804), 76.25: (0.977325, 0.965071), 76.50: (0.976913, 0.964322),
    76.75: (0.976494, 0.963558), 77.00: (0.976067, 0.962777), 77.25: (0.975632, 0.961979),
    77.50: (0.97519, 0.961164), 77.75: (0.97474, 0.960332), 78.00: (0.974281, 0.959482),
    78.25: (0.973814, 0.958614), 78.50: (0.973339, 0.957727), 78.75: (0.972854, 0.956821),
    79.00: (0.972362, 0.955896), 79.25: (0.97186, 0.954951), 79.50: (0.971349, 0.953985),
    79.75: (0.970829, 0.952999), 80.00: (0.970299, 0.951992), 80.25: (0.96976, 0.950963),
    80.50: (0.969211, 0.949912), 80.75: (0.968652, 0.948839), 81.00: (0.968082, 0.947743),
    81.25: (0.967503, 0.946623), 81.50: (0.966913, 0.945479), 81.75: (0.966312, 0.94431),
    82.00: (0.965701, 0.943117), 82.25: (0.965078, 0.941898), 82.50: (0.964444, 0.940653),
    82.75: (0.963798, 0.939381), 83.00: (0.963141, 0.938082), 83.25: (0.962472, 0.936755),
    83.50: (0.96179, 0.9354), 83.75: (0.961096, 0.934016), 84.00: (0.96039, 0.932602),
    84.25: (0.959671, 0.931157), 84.50: (0.958939, 0.929682), 84.75: (0.958193, 0.928175),
    85.00: (0.957434, 0.926636), 85.25: (0.956661, 0.925064), 85.50: (0.955874, 0.923458),
    85.75: (0.955073, 0.921818), 86.00: (0.954258, 0.920142), 86.25: (0.953427, 0.918431),
    86.50: (0.952581, 0.916683), 86.75: (0.95172, 0.914898), 87.00: (0.950844, 0.913074),
    87.25: (0.949951, 0.911211), 87.50: (0.949043, 0.909309), 87.75: (0.948117, 0.907365),
    88.00: (0.947175, 0.90538), 88.25: (0.946216, 0.903352), 88.50: (0.94524, 0.901281),
    88.75: (0.944246, 0.899166), 89.00: (0.943233, 0.897005), 89.25: (0.942203, 0.894798),
    89.50: (0.941153, 0.892543), 89.75: (0.940085, 0.890241),
}

_QUARTER_AGES: list[float] = [
    MIN_AGE + i * INTERVAL_YEARS for i in range(N_INTERVALS)
]


# ── Linear predictors (Supplementary Table S8) ───────────────────────────────

# Keys name the centred transform applied to the corresponding input (see
# _centered_terms). Women and men are separate models: there is no "male" term
# and no sex interaction, because "cause-specific Cox proportional hazards
# models were derived for men and women separately".

_HF_CV_DEATH_COEFFICIENTS_FEMALE = {
    "age": 0.04772439010,
    "diabetes": 1.64364704252,
    "current_smoking": 0.14672305231,
    "ln_ntprobnp": 0.23991524942,
    "bmi": -0.22020535287,
    "bmi_squared": 0.00642547860,
    "bmi_cubed": -0.00005586338,
    "heart_rate": 0.00852461199,
    "heart_rate_squared": -0.00004003875,
    "egfr": -0.01209077516,
    "egfr_squared": 0.00004952883,
    "hemoglobin": -0.62508756234,
    "hemoglobin_squared": 0.03637319680,
    "nyha_iii_iv": 0.21895731862,
    "copd": 0.26588488439,
    "prior_hf_hospitalization": 0.31854162088,
    "ischemic_heart_disease": 0.17906151258,
    "atrial_fibrillation": 0.18726322701,
}

_HF_CV_DEATH_COEFFICIENTS_MALE = {
    "age": 0.0457477942,
    "diabetes": 1.8095133714,
    "current_smoking": 0.1716017798,
    "ln_ntprobnp": 0.2512267882,
    "bmi": -0.3829380460,
    "bmi_squared": 0.0114835523,
    "bmi_cubed": -0.0001044225,
    "heart_rate": 0.0343981661,
    "heart_rate_squared": -0.0001983146,
    "egfr": -0.0215315853,
    "egfr_squared": 0.0001617259,
    "hemoglobin": -0.1787339966,
    "hemoglobin_squared": 0.0061575399,
    "nyha_iii_iv": 0.2893729126,
    "copd": 0.2815851231,
    "prior_hf_hospitalization": 0.3225854802,
    "ischemic_heart_disease": 0.1423570674,
    "atrial_fibrillation": 0.1507078243,
}

_NON_CV_DEATH_COEFFICIENTS_FEMALE = {
    "age": -0.0308672516,
    "diabetes": 0.2999288430,
    "current_smoking": -0.0395281553,
    "ln_ntprobnp": 0.2278187543,
    "bmi": -0.4714866682,
    "bmi_squared": 0.0128711280,
    "bmi_cubed": -0.0001148799,
    "heart_rate": 0.0253361734,
    "heart_rate_squared": -0.0001102053,
    "egfr": -0.0279838659,
    "egfr_squared": 0.0001939482,
    "hemoglobin": -2.0944659127,
    "hemoglobin_squared": 0.1269888188,
    "nyha_iii_iv": 0.3170897239,
    "copd": 0.7196992131,
    "prior_hf_hospitalization": 0.1343886560,
    "ischemic_heart_disease": -0.1464743725,
    "atrial_fibrillation": -0.1559688553,
}

_NON_CV_DEATH_COEFFICIENTS_MALE = {
    "age": -0.03468837243,
    "diabetes": 0.22736100293,
    "current_smoking": 0.25986173405,
    "ln_ntprobnp": 0.17940598574,
    "bmi": -0.74924785030,
    "bmi_squared": 0.02127465160,
    "bmi_cubed": -0.00019593651,
    "heart_rate": 0.02151364444,
    "heart_rate_squared": -0.00009378628,
    "egfr": -0.03923164143,
    "egfr_squared": 0.00035508272,
    "hemoglobin": -0.35862433394,
    "hemoglobin_squared": 0.01268086278,
    "nyha_iii_iv": 0.25793839765,
    "copd": 0.56385822436,
    "prior_hf_hospitalization": 0.20310848262,
    "ischemic_heart_disease": -0.15051652463,
    "atrial_fibrillation": -0.11082222298,
}


# ── Input model ──────────────────────────────────────────────────────────────

class LifePreservedInput(CalculatorInput):
    """Input model for the LIFE-Preserved HFpEF risk calculator.

    All 14 predictors are required. The paper imputed missing predictors by
    sex-specific multiple imputation for model derivation and cohort validation
    (NT-proBNP was missing in 45% of SwedeHF registrations, NYHA class in 39%,
    BMI in 36%, current smoking in 29%), but published no reduced model or
    single-patient imputation rule, so nothing here is optional.
    """

    age: int = Field(
        ...,
        ge=MIN_AGE,
        le=MAX_AGE - 1,
        title="Age at prediction",
        description=(
            "Age in completed years at the time of prediction. Eligible range "
            "40-89; the lifetable runs to age 90, so an 89-year-old still has "
            "a 1-year risk but no longer horizon."
        ),
        json_schema_extra={"units": "years"},
    )
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Biological sex",
        description=(
            "Biological sex. LIFE-Preserved is two entirely separate "
            "sex-specific models, not one model with sex interactions: sex "
            "selects the coefficient set and the baseline survival series."
        ),
    )
    lvef: float = Field(
        ...,
        ge=1,
        le=80,
        title="Left ventricular ejection fraction",
        description=(
            "Left ventricular ejection fraction in percent. Eligibility guard: "
            "LIFE-Preserved was derived in patients with LVEF >= 50% (HFpEF). "
            "Values below 50 are rejected - the HFrEF companion is LIFE-HF."
        ),
        json_schema_extra={"units": "percent"},
    )
    previously_reduced_lvef: bool = Field(
        False,
        title="Previously reduced left ventricular ejection fraction",
        description=(
            "Any previously documented LVEF < 50% ('improved HF'). Such "
            "patients were excluded from the derivation cohort, so True is "
            "rejected."
        ),
    )
    diabetes: bool = Field(
        ...,
        title="Diabetes mellitus",
        description=(
            "Diabetes mellitus. On the primary outcome it carries an "
            "age interaction evaluated at each interval's age, so its hazard "
            "ratio falls with age (1.53 women / 1.39 men at age 70)."
        ),
    )
    current_smoking: bool = Field(
        ..., title="Current smoker", description="Current smoker (vs never or former smoker)"
    )
    hf_hospitalization: Annotated[
        HfHospitalizationStatus, BeforeValidator(_normalize_hf_hospitalization)
    ] = Field(
        ...,
        title="Heart failure hospitalization",
        description=(
            "History of hospitalization for heart failure: 'never', 'prior' "
            "(at any time, but not within the past 6 months) or 'recent' "
            "(within the past 6 months, which also counts as prior and adds "
            "the time-varying first-year adjustment to the first four "
            "3-month intervals)."
        ),
        examples=["never", "prior", "recent"],
    )
    copd: bool = Field(
        ..., title="Chronic obstructive pulmonary disease", description="Chronic obstructive pulmonary disease present"
    )
    atrial_fibrillation: bool = Field(
        ...,
        title="Atrial fibrillation",
        description=(
            "Atrial fibrillation present. The one additional predictor the "
            "expert panel added to the core model, on C-statistic gain."
        ),
    )
    ischemic_heart_disease: bool = Field(
        ..., title="Ischaemic heart disease", description="Ischaemic heart disease present"
    )
    nyha_class: Annotated[NyhaClass, BeforeValidator(_normalize_nyha)] = Field(
        ...,
        title="NYHA functional class",
        description=(
            "NYHA functional class. The model uses the single contrast III/IV "
            "vs I/II, so all four classes are accepted and graded accordingly."
        ),
        examples=["i", "ii", "iii", "iv"],
    )
    ntprobnp: float = Field(
        ...,
        ge=20,
        le=35000,
        title="NT-proBNP",
        description=(
            "NT-proBNP in pg/mL. Enters both models as ln(NT-proBNP) - "
            "ln(1250). Derivation medians were 2120 pg/mL (women) and 1755 "
            "pg/mL (men)."
        ),
        json_schema_extra={"units": "pg/mL"},
    )
    bmi: float = Field(
        ...,
        ge=15,
        le=60,
        title="Body mass index",
        description=(
            "Body mass index in kg/m2. Enters both models as a cubic "
            "polynomial centred at 25 (BMI - 25, BMI^2 - 25^2, BMI^3 - 25^3)."
        ),
        json_schema_extra={"units": "kg/m2"},
    )
    heart_rate: float = Field(
        ...,
        ge=30,
        le=200,
        title="Heart rate",
        description=(
            "Heart rate in b.p.m. Enters both models as a squared term "
            "centred at 80 (heart rate - 80, heart rate^2 - 80^2)."
        ),
        json_schema_extra={"units": "beats/min"},
    )
    hemoglobin_mmol_l: float = Field(
        ...,
        ge=3,
        le=12,
        title="Haemoglobin",
        description=(
            "Haemoglobin in mmol/L (NOT g/dL) - the model's unit, centred at "
            "8 with a squared term. Convert g/dL to mmol/L by multiplying by "
            "0.6206 (i.e. dividing by 1.6113): 12 g/dL = 7.4 mmol/L. "
            "Derivation medians were 7.8 (women) and 8.2 (men) mmol/L."
        ),
        json_schema_extra={"units": "mmol/L"},
    )
    egfr: float = Field(
        ...,
        ge=15,
        le=150,
        title="Estimated glomerular filtration rate",
        description=(
            "Estimated GFR (CKD-EPI 2009) in mL/min/1.73 m2, squared and "
            "centred at 65. Lower bound 15: the 2026 ESC/ERA CKD Table 4 "
            "states these scores are not for use in patients with kidney "
            "failure."
        ),
        json_schema_extra={"units": "mL/min/1.73 m2"},
    )
    therapies: Annotated[
        list[LifePreservedTherapy], BeforeValidator(_normalize_therapies)
    ] = Field(
        default_factory=list,
        title="Risk-modifying therapies",
        description=(
            "Risk-modifying therapies to model as on-treatment risk. Each "
            "adds ln(its Table S5 hazard ratio) to the HF hospitalization or "
            "CV death linear predictor only (non-CV death is assumed "
            "unaffected); combinations multiply. SGLT2 inhibitor 0.81, "
            "finerenone 0.84, semaglutide 0.69, tirzepatide 0.62. Leave empty "
            "for the patient's current untreated risk."
        ),
        examples=[["sglt2_inhibitor"], ["sglt2_inhibitor", "finerenone"]],
    )
    years: int = Field(
        2,
        ge=1,
        le=MAX_HORIZON_YEARS,
        title="Prediction horizon",
        description=(
            "Prediction horizon in whole years (1-10). Default 2: the paper's "
            "primary validation horizon, and the longest horizon available at "
            "every eligible age. A 10-year horizon requires age <= 80. This "
            "selector only chooses which measure is the headline and which "
            "horizon the competing-death key names: every yearly horizon and the "
            "risk to age 90 are returned on every call, the unreachable ones as "
            "a null value that states why."
        ),
        json_schema_extra={"units": "years"},
    )

    @model_validator(mode="after")
    def _require_preserved_ejection_fraction(self) -> "LifePreservedInput":
        """LIFE-Preserved applies to HFpEF (LVEF >= 50%) only."""
        if self.lvef < 50:
            raise ValueError(
                "LIFE-Preserved was derived in patients with a documented "
                f"LVEF >= 50% (HFpEF); LVEF {self.lvef:g}% is outside the "
                "model. The ESC companion for HFrEF (LVEF <= 40%) is LIFE-HF, "
                "which is not implemented here; MAGGIC and the Seattle Heart "
                "Failure Model cover established HFrEF."
            )
        return self

    @model_validator(mode="after")
    def _reject_previously_reduced_lvef(self) -> "LifePreservedInput":
        """Patients with previously documented LVEF < 50% were excluded."""
        if self.previously_reduced_lvef:
            raise ValueError(
                "LIFE-Preserved excluded patients with any earlier "
                "documentation of LVEF < 50% ('improved HF'). Use an "
                "HFrEF-appropriate model for this patient."
            )
        return self

    @model_validator(mode="after")
    def _horizon_within_baseline_table(self) -> "LifePreservedInput":
        """The lifetable cannot run past age 90 (Table S7 ends at 89.75)."""
        if self.age + self.years > MAX_AGE:
            raise ValueError(
                f"Age {self.age} with a {self.years}-year horizon exceeds "
                f"the model's age ceiling of {MAX_AGE} years. Use a horizon of "
                f"at most {MAX_AGE - self.age} years, or read "
                "hf_hosp_or_cv_death_risk_lifetime from the result for the risk "
                "up to age 90."
            )
        return self


# ── Linear predictors ────────────────────────────────────────────────────────

def _centered_terms(p: LifePreservedInput) -> dict[str, float]:
    """Every centred transform used by either linear predictor.

    Binary predictors are 1.0 / 0.0. Continuous predictors appear only as
    centred differences from their reference values, including the logarithmic
    and polynomial transforms. `age` is the BASELINE age (the term is not
    interval-varying); the interval-varying terms are added separately in
    _linear_predictors.
    """
    return {
        "age": p.age - REF_AGE,
        "diabetes": 1.0 if p.diabetes else 0.0,
        "current_smoking": 1.0 if p.current_smoking else 0.0,
        "ln_ntprobnp": math.log(p.ntprobnp) - math.log(REF_NT_PROBNP),
        "bmi": p.bmi - REF_BMI,
        "bmi_squared": p.bmi ** 2 - REF_BMI ** 2,
        "bmi_cubed": p.bmi ** 3 - REF_BMI ** 3,
        "heart_rate": p.heart_rate - REF_HEART_RATE,
        "heart_rate_squared": p.heart_rate ** 2 - REF_HEART_RATE ** 2,
        "egfr": p.egfr - REF_EGFR,
        "egfr_squared": p.egfr ** 2 - REF_EGFR ** 2,
        "hemoglobin": p.hemoglobin_mmol_l - REF_HEMOGLOBIN,
        "hemoglobin_squared": p.hemoglobin_mmol_l ** 2 - REF_HEMOGLOBIN ** 2,
        "nyha_iii_iv": 1.0 if p.nyha_class in (NyhaClass.III, NyhaClass.IV) else 0.0,
        "copd": 1.0 if p.copd else 0.0,
        "prior_hf_hospitalization": (
            1.0 if p.hf_hospitalization is not HfHospitalizationStatus.NEVER else 0.0
        ),
        "ischemic_heart_disease": 1.0 if p.ischemic_heart_disease else 0.0,
        "atrial_fibrillation": 1.0 if p.atrial_fibrillation else 0.0,
    }


def _sum_coefficients(coefficients: dict[str, float], terms: dict[str, float]) -> float:
    return sum(coef * terms[key] for key, coef in coefficients.items())


def _linear_predictors(
    p: LifePreservedInput,
    terms: dict[str, float],
    interval_age: float,
    apply_first_year_adjustment: bool,
    ln_treatment_hr: float,
) -> tuple[float, float]:
    """Return (LP_HF_hospitalization_or_CV_death, LP_non_CV_death) for one interval.

    Each LP is: main effects - ln(sex centering factor), plus, per interval,
    the first-year adjustment (first four intervals only, and only when the HF
    hospitalization was recent) and, for diabetic patients, the diabetes x age
    interaction evaluated at THIS interval's age. The treatment log-hazard-
    ratio is added to the primary outcome only.
    """
    adjustments = _FIRST_YEAR_ADJUSTMENT[p.sex]
    first_year_hf = adjustments["hf_cv_death"] if apply_first_year_adjustment else 0.0
    first_year_non_cv = (
        adjustments["non_cv_death"] if apply_first_year_adjustment else 0.0
    )

    hf_coefficients = (
        _HF_CV_DEATH_COEFFICIENTS_MALE
        if p.sex == "male"
        else _HF_CV_DEATH_COEFFICIENTS_FEMALE
    )
    non_cv_coefficients = (
        _NON_CV_DEATH_COEFFICIENTS_MALE
        if p.sex == "male"
        else _NON_CV_DEATH_COEFFICIENTS_FEMALE
    )

    lp_hf_cv_death = (
        _sum_coefficients(hf_coefficients, terms)
        - math.log(_SEX_CENTERING_HF_CV_DEATH[p.sex])
        + first_year_hf
        + ln_treatment_hr
    )
    if p.diabetes:
        lp_hf_cv_death += _DIABETES_AGE_INTERACTION[p.sex] * interval_age

    lp_non_cv_death = (
        _sum_coefficients(non_cv_coefficients, terms)
        - math.log(_SEX_CENTERING_NON_CV_DEATH[p.sex])
        + first_year_non_cv
    )
    return lp_hf_cv_death, lp_non_cv_death


def _treatment_hazard_ratio(p: LifePreservedInput) -> float:
    """Product of the Table S5 hazard ratios of the selected therapies."""
    hr = 1.0
    for therapy in p.therapies:
        hr *= _THERAPY_HAZARD_RATIOS[therapy]
    return hr


# ── Lifetable ────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class _Interval:
    """One 3-month age interval of the individual lifetable."""

    age: float
    """Age at the start of the interval."""
    hf_cv_death_survival: float
    """Probability of remaining free of HF hospitalization or CV death."""
    non_cv_death_survival: float
    """Probability of remaining free of non-CV death."""
    event_free_survival: float
    """S_H + S_N - 1 (additive, as in the published lifetable)."""
    cumulative_event_free_start: float
    """Cumulative event-free survival at the START of the interval."""
    hf_cv_death_incidence: float
    """Competing-risk-adjusted interval incidence of HF hospitalization or CV death."""
    non_cv_death_incidence: float
    """Competing-risk-adjusted interval incidence of non-CV death."""
    cumulative_hf_cv_death: float
    """Cumulative risk of HF hospitalization or CV death through this interval."""
    cumulative_non_cv_death: float
    """Cumulative risk of non-CV death through this interval."""


@dataclass(frozen=True)
class _Lifetable:
    """Result of running the individual lifetable from the patient's age to 90."""

    hf_cv_death_risk: float
    non_cv_death_risk: float
    event_free_survival: float
    hf_hosp_free_life_expectancy: float
    """Age at which cumulative event-free survival drops below 50%.

    `MAX_AGE` when it never does within the model's age range, in which case
    `life_expectancy_censored` is True.
    """
    life_expectancy_censored: bool
    clamped_intervals: int
    """Intervals where S_H + S_N - 1 fell to 0 or below and was clamped."""
    intervals: tuple[_Interval, ...]

    def risk_at_year(self, years: int) -> float | None:
        """Cumulative risk of HF hospitalization or CV death after `years`.

        None when the horizon would run past age 90.
        """
        index = years * INTERVALS_PER_YEAR - 1
        if index >= len(self.intervals):
            return None
        return self.intervals[index].cumulative_hf_cv_death

    def non_cv_death_risk_at_year(self, years: int) -> float | None:
        """Cumulative competing non-CV death risk after `years`, or None."""
        index = years * INTERVALS_PER_YEAR - 1
        if index >= len(self.intervals):
            return None
        return self.intervals[index].cumulative_non_cv_death


def _run_lifetable(p: LifePreservedInput, ln_treatment_hr: float) -> _Lifetable:
    """Run the individual lifetable from the patient's age up to age 90.

    Per 3-month interval t (Supplementary Methods, "Lifetime prediction using
    lifetable method"):

        S_H(t)     = baseline_S7a(t) ** exp(LP_H(t))
        S_N(t)     = baseline_S7b(t) ** exp(LP_N(t))
        S_int(t)   = 1 - (1 - S_H(t)) - (1 - S_N(t))
        risk_H(t)  = cumulative S_int at the START of t * (1 - S_H(t))
        risk_N(t)  = cumulative S_int at the START of t * (1 - S_N(t))

    LP_H and LP_N are recomputed every interval, because the diabetes age
    interaction and the first-year adjustment are interval-dependent.
    """
    start_index = round((p.age - MIN_AGE) / INTERVAL_YEARS)

    cumulative_event_free = 1.0
    cumulative_hf_cv_death = 0.0
    cumulative_non_cv_death = 0.0
    terms = _centered_terms(p)
    intervals: list[_Interval] = []
    clamped = 0
    life_expectancy: float | None = None
    censored = False

    recent_hf_hospitalization = p.hf_hospitalization is HfHospitalizationStatus.RECENT

    for index in range(start_index, N_INTERVALS):
        age = _QUARTER_AGES[index]
        # Table S8 footnote a: the first-year adjustment covers "the first four
        # time intervals (3 months * 4 = 1 year)" and applies only to patients
        # with a recent HF hospitalization (within the previous six months).
        apply_first_year_adjustment = recent_hf_hospitalization and (
            index - start_index < INTERVALS_PER_YEAR
        )
        lp_hf, lp_non_cv = _linear_predictors(
            p, terms, age, apply_first_year_adjustment, ln_treatment_hr
        )
        baseline_hf, baseline_non_cv = (
            _BASELINE_3M_SURVIVAL_HF_CV_DEATH[age],
            _BASELINE_3M_SURVIVAL_NON_CV_DEATH[age],
        )
        sex_index = 1 if p.sex == "male" else 0
        s_hf = baseline_hf[sex_index] ** math.exp(lp_hf)
        s_non_cv = baseline_non_cv[sex_index] ** math.exp(lp_non_cv)

        event_free = 1.0 - (1.0 - s_hf) - (1.0 - s_non_cv)
        if event_free < 0.0:
            event_free = 0.0
            clamped += 1

        hf_incidence = cumulative_event_free * (1.0 - s_hf)
        non_cv_incidence = cumulative_event_free * (1.0 - s_non_cv)
        cumulative_hf_cv_death += hf_incidence
        cumulative_non_cv_death += non_cv_incidence

        survival_at_interval_start = cumulative_event_free
        cumulative_event_free *= event_free

        if life_expectancy is None and cumulative_event_free < 0.5:
            # Linear interpolation across the interval in which the 50%
            # threshold is crossed.
            span = survival_at_interval_start - cumulative_event_free
            life_expectancy = (
                age + INTERVAL_YEARS * (survival_at_interval_start - 0.5) / span
                if span > 0
                else age + INTERVAL_YEARS
            )

        intervals.append(
            _Interval(
                age=age,
                hf_cv_death_survival=s_hf,
                non_cv_death_survival=s_non_cv,
                event_free_survival=event_free,
                cumulative_event_free_start=survival_at_interval_start,
                hf_cv_death_incidence=hf_incidence,
                non_cv_death_incidence=non_cv_incidence,
                cumulative_hf_cv_death=cumulative_hf_cv_death,
                cumulative_non_cv_death=cumulative_non_cv_death,
            )
        )

    if life_expectancy is None:
        if cumulative_event_free >= 0.5:
            censored = True
            life_expectancy = float(MAX_AGE)
        else:
            life_expectancy = float(p.age)

    return _Lifetable(
        hf_cv_death_risk=cumulative_hf_cv_death,
        non_cv_death_risk=cumulative_non_cv_death,
        event_free_survival=cumulative_event_free,
        hf_hosp_free_life_expectancy=life_expectancy,
        life_expectancy_censored=censored,
        clamped_intervals=clamped,
        intervals=tuple(intervals),
    )


# ── Measure declarations ─────────────────────────────────────────────────────

# The reason the base writes into the design §6.6 standing warning. All eleven
# risk measures share it, so the base emits ONE warning naming all eleven keys
# rather than eleven saying the same thing. The wording is the prose this module
# has always carried in its deleted band function: "No risk categories are
# defined for LIFE-Preserved. Neither the publication nor the 2026 ESC HF / CKD
# guidelines define cut-offs."
_NO_BANDS_REASON = (
    "neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD "
    "guidelines define cut-offs"
)

# The published yearly horizons of the risk family (design §5.2, Appendix A as
# ruled for Task 14). `years` is bounded 1-10 by the input model and the 3-month
# lifetable yields `risk_at_year` for every one of them at no extra cost, which
# is the same reasoning that expanded `life_hf` and `smart2`: the selector moves
# the headline pointer, it does not filter data.
_HORIZONS = tuple(range(1, MAX_HORIZON_YEARS + 1))


def _lifetable_null_reason(years: int) -> str:
    """Why an N-year risk measure can be null — declared per measure (§5.4).

    The input model keeps the SELECTED horizon inside the lifetable, but every
    published horizon is returned on every call, so an 81-year-old's 10-year
    measure has no table left to read. `1y` is never null: the input model caps
    age at 89 and Table S7 runs to 89.75, so one year is always available.
    """
    return (
        f"the patient's age plus {years} years exceeds the model's lifetable "
        "ceiling of age 90"
    )


def _risk_family() -> tuple[MeasureSpec, ...]:
    """The eleven risk measures: every yearly horizon and the run to age 90.

    All of them are fixed keys, declared once, because none of them depends on
    the call — unlike the competing-death measure below. A horizon the lifetable
    cannot reach is `value: null` with its reason, not a missing key.
    """
    specs: list[MeasureSpec] = [
        MeasureSpec(
            key=f"hf_hosp_or_cv_death_risk_{years}y",
            label=(
                f"{years}-year risk of heart failure hospitalization or "
                "cardiovascular death"
            ),
            unit="percent",
            direction="higher_is_worse",
            horizon=f"{years}y",
            outcome="hf_hosp_or_cv_death",
            precision=2,
            bands=NoBandsPublished(_NO_BANDS_REASON),
            null_reason=None if years == 1 else _lifetable_null_reason(years),
        )
        for years in _HORIZONS
    ]
    specs.append(
        MeasureSpec(
            key="hf_hosp_or_cv_death_risk_lifetime",
            label=(
                "Lifetime risk of heart failure hospitalization or "
                "cardiovascular death, to age 90"
            ),
            unit="percent",
            direction="higher_is_worse",
            horizon="lifetime",
            outcome="hf_hosp_or_cv_death",
            precision=2,
            bands=NoBandsPublished(_NO_BANDS_REASON),
        )
    )
    return tuple(specs)


def _competing_death_measure(years: int) -> MeasureSpec:
    """The competing non-CV death risk over the SAME horizon as the headline.

    `NOT_APPLICABLE`, not `NoBandsPublished`: this is the other arm of the
    competing-risk decomposition, not a stratum a category could be assigned to,
    so it must not drag the "do not assign a risk category" warning along with it
    (design §6.1). Its key names the selected horizon, which is why it is declared
    through `measures_for` rather than once on the class.
    """
    return MeasureSpec(
        key=f"competing_non_cv_death_{years}y",
        label=f"Competing non-cardiovascular death risk over {years} years",
        unit="percent",
        direction="higher_is_worse",
        horizon=f"{years}y",
        outcome="non_cv_death",
        precision=2,
        bands=NOT_APPLICABLE,
    )


# Not a percentage at all: an age. `higher_is_better` because a later
# hospitalization-free age is a better outcome, which is why `direction` lives on
# the measure rather than on the result (design §5.5). It is the MEDIAN
# event-free age, not the area under the survival curve — the same definition the
# paper prints 80.4 for in the worked lifetable.
HF_HOSP_FREE_LIFE_EXPECTANCY = MeasureSpec(
    key="hf_hosp_free_life_expectancy",
    label=(
        "Age at which predicted heart failure hospitalization-free survival "
        "falls below 50%"
    ),
    unit="years",
    direction="higher_is_better",
    horizon="not_time_indexed",
    outcome="hf_hosp_or_cv_death",
    precision=1,
    bands=NOT_APPLICABLE,
)

# The Table S5 factor this call applied, always reported: with no therapy
# selected the applied factor is 1.0, which is a true value rather than an
# absent one, and `life_hf` reports its net hazard ratio the same way (design
# §5.4 forbids null-for-a-caller-choice). `higher_is_worse` because it is a
# hazard multiplier on the cardiovascular function.
TREATMENT_HAZARD_RATIO = MeasureSpec(
    key="treatment_hazard_ratio",
    label=(
        "Net hazard ratio applied to the heart failure hospitalization or "
        "cardiovascular death function"
    ),
    unit="ratio",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    precision=4,
    bands=NOT_APPLICABLE,
)


def _measures_for_years(years: int) -> tuple[MeasureSpec, ...]:
    """The fourteen measures one call emits, one of them named for `years`."""
    return (
        *_risk_family(),
        _competing_death_measure(years),
        HF_HOSP_FREE_LIFE_EXPECTANCY,
        TREATMENT_HAZARD_RATIO,
    )


def _headline_for(p: LifePreservedInput) -> str:
    """The measure the `years` selector points at; the other horizons stay put."""
    return f"hf_hosp_or_cv_death_risk_{p.years}y"


def _percent(value: float | None) -> float | None:
    """A lifetable probability as a percentage, unrounded — the base rounds (§10.2)."""
    return None if value is None else value * 100


# ── Calculator ───────────────────────────────────────────────────────────────

class LifePreservedCalculator(BaseCalculator[LifePreservedInput]):
    """LIFE-Preserved risk calculator for HFpEF.

    Runs two cause-specific, sex-specific linear predictors (HF hospitalization
    or CV death, and competing non-CV death) and combines them in a 3-month age
    lifetable up to age 90, so the reported risk is a competing-risk cumulative
    incidence. Every call emits fourteen measures: the risk at each of the ten
    yearly horizons and to age 90, the competing non-CV death risk over the
    selected horizon, HF hospitalization-free life expectancy, and the net Table
    S5 hazard ratio that was applied. The `years` selector moves the headline
    pointer and renames the competing-death key; it hides nothing (design §5.2).
    """

    # Task 29 ran the design §16 procedure. `ehag100` Sec 4.3 names the score in
    # prose (`chk_030_01_7dc0a3e4`) and assigns it no class, so that chunk is the
    # recommendation node. The one node that states what the score is for is
    # `tbl_ehag098-T4` ("Scores for estimating risk of cardiovascular disease
    # incorporating estimated glomerular filtration rate": population "With
    # pre-existing HFpEF", age "≥40 years", outcome "Any-year or lifetime risk of
    # HF hospitalization or CV death"), so it is the definition node; the node id
    # carries its own episode prefix, so citing it from an `ehag100` episode is
    # unambiguous. T4 is a scores table, not a recommendations table — it carries
    # no class, which is why the class-free note now sits on the chunk that
    # actually discusses the score. Neither node publishes risk strata, so `bands`
    # stays null and `primary_publication` carries the model's own source. T4's
    # footnote is the source of the do-not-sum warning below.
    guideline = Guideline(
        episode="ehag100",
        # Both slots sit in the declared episode; the 2026 CKD table that lists
        # the score is cited for the population and the kidney-failure footnote,
        # not as this guideline's definition of it.
        definition=(
            "chk_030_01_7dc0a3e4 (ehag100 Sec 4.3 names LIFE-Preserved and "
            "states what it estimates: HF hospitalization or CV death in "
            "established HFpEF)"
        ),
        recommendation=(
            "chk_030_01_7dc0a3e4 (ehag100 Sec 4.3: the scores 'may be helpful in "
            "identifying high-risk patients'; no recommendation class assigned); "
            "population, age criterion and the do-not-sum footnote are "
            "tbl_ehag098-T4 (2026 CKD/ESC-ERA Table 4)"
        ),
        primary_publication=(
            "Reitsma TH, Savarese G, Kuzma L, Deo SV, Pennells L, Hageman SHJ, "
            "et al; CVD-COVID-UK/COVID-IMPACT Consortium & the ESC "
            "Cardiovascular Risk Collaboration. Risk prediction in patients "
            "with heart failure with preserved ejection fraction: the "
            "LIFE-Preserved model. Eur Heart J 2026;47(34):4773-4788. "
            "doi:10.1093/eurheartj/ehag182. PMID 41810940, PMC13549728."
        ),
    )
    # What a DEFAULT call (years=2) declares; the per-call set is resolved by
    # `measures_for`, because the competing-death key names the selected horizon.
    measures = _measures_for_years(2)
    # `staticmethod` because a function stored on the class is a descriptor: the
    # base's `self.headline(validated)` would bind `self` and pass it first.
    headline = staticmethod(_headline_for)

    @property
    def name(self) -> str:
        return "life_preserved"

    @property
    def description(self) -> str:
        return (
            "LIFE-Preserved estimates the 1-, 2-, 5- or 10-year (default 2) "
            "and lifetime risk of first heart failure hospitalization or "
            "cardiovascular death in patients aged 40-89 with ESTABLISHED "
            "heart failure with preserved ejection fraction (LVEF >= 50%). It "
            "is an ESC model for established HFpEF, not for primary "
            "prevention: use score2_hf or smart2_hf to predict incident HF. "
            "Takes 14 predictors: age, sex, diabetes, current smoking, HF "
            "hospitalization history (never / prior / recent within 6 months), "
            "COPD, atrial fibrillation, ischaemic heart disease, NYHA class, "
            "NT-proBNP, BMI, heart rate, haemoglobin in mmol/L and eGFR. "
            "Risk is adjusted for competing non-CV mortality via a 3-month "
            "lifetable; every yearly horizon from 1 to 10 years, the risk to "
            "age 90, the competing non-CV death risk over the selected horizon "
            "and HF hospitalization-free life expectancy are returned on every "
            "call. Optional `therapies` applies the "
            "Supplementary Table S5 hazard ratios (SGLT2 inhibitor 0.81, "
            "finerenone 0.84, semaglutide 0.69, tirzepatide 0.62) to give "
            "on-treatment risk. No guideline risk categories exist for this "
            "score, and no regional recalibration is published."
        )

    def get_input_model(self) -> type[LifePreservedInput]:
        return LifePreservedInput

    def measures_for(self, validated: LifePreservedInput) -> tuple[MeasureSpec, ...]:
        """The measures this call emits: eleven fixed risk keys plus three.

        Only `competing_non_cv_death_<years>` carries the selected horizon in its
        key, so it cannot be declared once on the class (design §10.2). The risk
        family is fixed because every horizon the lifetable yields is a measure
        on every call; `years` renames the competing-death key and moves the
        headline pointer, nothing else.
        """
        return _measures_for_years(validated.years)

    def _compute(self, p: LifePreservedInput) -> Computation:
        """Run the lifetable once and read every declared horizon off it.

        The arithmetic is untouched by the migration: the same Table S5 hazard
        ratio and its `math.log`, the same single 3-month lifetable run, the same
        `risk_at_year` / `non_cv_death_risk_at_year` reads and the same `* 100`
        the old result construction applied. What leaves is the rounding: the
        three `round(..., 2)` calls, the one `round(..., 1)` and the
        `round(hr, 4)` become the declared precisions the base applies (§10.1).
        The horizons the table cannot reach return `None` from `risk_at_year`,
        which is exactly what the old `risk_10y_pct` ternary tested for.
        """
        hr = _treatment_hazard_ratio(p)
        ln_hr = math.log(hr) if p.therapies else 0.0

        table = _run_lifetable(p, ln_hr)

        values: dict[str, float | None] = {}
        for years in _HORIZONS:
            values[f"hf_hosp_or_cv_death_risk_{years}y"] = _percent(
                table.risk_at_year(years)
            )
        values["hf_hosp_or_cv_death_risk_lifetime"] = _percent(table.hf_cv_death_risk)
        values[f"competing_non_cv_death_{p.years}y"] = _percent(
            table.non_cv_death_risk_at_year(p.years)
        )
        values["hf_hosp_free_life_expectancy"] = table.hf_hosp_free_life_expectancy
        values["treatment_hazard_ratio"] = hr

        return Computation(
            values=values,
            assumptions=self._years_assumptions(p),
            warnings=self._build_warnings(p, table, hr),
        )

    @staticmethod
    def _years_assumptions(p: LifePreservedInput) -> list[Assumption]:
        """Disclose the defaulted `years` selector (design §9.3).

        A record only, never a warning: under design §5.2 a default hides no
        number — every horizon the lifetable yields is in scores[] whatever
        `years` says. It does move the headline pointer and name the horizon of
        the competing-death key, so the caller is owed the record.
        """
        if "years" in p.model_fields_set:
            return []
        return [
            Assumption(
                kind="defaulted_selector",
                field="years",
                value=p.years,
                reason=(
                    "'years' was not supplied, so the headline and the measure "
                    "key that names the selected horizon use the default 2-year "
                    "horizon; every published horizon is reported in scores[] "
                    "regardless."
                ),
            )
        ]

    def _build_warnings(
        self, p: LifePreservedInput, table: _Lifetable, treatment_hr: float
    ) -> list[Warning]:
        """Non-blocking notes about the prediction (never exceptions).

        The prose is the same as before the migration; only the container
        changes, from a bare string to a registered code plus that message, so
        the contract suite can assert a disclosure by code instead of matching
        text (design §9.2). The `no_published_risk_categories` warning is absent
        here on purpose: the base emits it from the eleven `NoBandsPublished`
        declarations. No measure here carries a clinical action: the guideline
        text this module quotes assigns no class and no threshold, so design §7
        leaves `actions` null.
        """
        warnings: list[Warning] = []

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
        if p.hemoglobin_mmol_l > 10:
            warnings.append(
                Warning(
                    code="extrapolated_predictor",
                    message=(
                        f"Haemoglobin of {p.hemoglobin_mmol_l:g} mmol/L is high for "
                        "this cohort: the field takes mmol/L, not g/dL. If the value "
                        "is in g/dL, divide by 1.6113 (12 g/dL = 7.4 mmol/L)."
                    ),
                )
            )
        if table.clamped_intervals:
            warnings.append(
                Warning(
                    code="lifetable_interval_clamped",
                    message=(
                        "Predicted risk is very high: at least one 3-month interval "
                        "had no event-free survival left, so longer horizons return "
                        "the same value."
                    ),
                )
            )
        if table.life_expectancy_censored:
            warnings.append(
                Warning(
                    code="median_age_censored",
                    message=(
                        "HF hospitalization-free survival stays above 50% to age 90, "
                        "so HF hospitalization-free life expectancy is reported as the "
                        "model's age ceiling (90.0) rather than a median."
                    ),
                )
            )
        if table.risk_at_year(10) is None:
            warnings.append(
                Warning(
                    code="value_not_available",
                    message=(
                        f"No 10-year estimate: age {p.age} plus 10 years exceeds the "
                        "model's age ceiling of 90. "
                        "hf_hosp_or_cv_death_risk_lifetime is the risk up to age 90."
                    ),
                )
            )
        if p.therapies:
            warnings.append(
                Warning(
                    code="regimen_adjustment_applied",
                    message=(
                        f"The result is ON-TREATMENT risk: the Table S5 hazard ratio "
                        f"{treatment_hr:g} was applied to the HF hospitalization or CV "
                        "death linear predictor only (non-CV death is assumed "
                        "unaffected). Call again with therapies=[] and subtract to "
                        "obtain the absolute risk reduction."
                    ),
                )
            )
            warnings.append(
                Warning(
                    code="counterfactual_method",
                    message=(
                        "Table S5 hazard ratios are illustrative, derived from trials "
                        "with additional eligibility criteria, and should be checked "
                        "against the latest evidence before use."
                    ),
                )
            )
            for therapy in p.therapies:
                min_bmi = _THERAPY_MIN_BMI.get(therapy)
                if min_bmi is not None and p.bmi <= min_bmi:
                    warnings.append(
                        Warning(
                            code="therapy_evidence_gap",
                            message=(
                                f"{therapy.value} was selected with BMI {p.bmi:g} "
                                f"kg/m2: its trial evidence in HFpEF enrolled patients "
                                f"with BMI above {min_bmi:g}."
                            ),
                        )
                    )
        warnings.append(
            Warning(
                code="external_validation_gap",
                message=(
                    "No regional recalibration is applied: these are Swedish HF "
                    "Registry baseline hazards. The paper observed overestimation in "
                    "EMPEROR-Preserved (EO 1.55 women / 1.31 men) and the NHS England "
                    "SDE (1.24 / 1.28) at 2 years."
                ),
            )
        )
        warnings.append(
            Warning(
                code="do_not_sum_with_score2_cvd",
                message=(
                    "Do not sum this risk with score2_hf, smart2_hf, smart2 or a "
                    "SCORE2 estimate: the 2026 ESC/ERA CKD guideline warns that "
                    "combined estimates from separate equations could be inflated."
                ),
            )
        )
        return warnings
