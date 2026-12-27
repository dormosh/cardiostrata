"""LIFE-HF: prediction of survival and HF hospitalization-free survival in HFrEF.

Estimates the competing-risk-adjusted 1-, 2-, 5- and 10-year and lifetime risk
of cardiovascular death or first heart failure (HF) hospitalization, and of
all-cause death, in patients with established HFrEF (LVEF <= 40%), together
with the median age at which each prediction crosses 50%. Optionally applies
cause-specific trial hazard ratios to predict on-treatment risk and the benefit
of a proposed regimen.

Primary source (all coefficients, baseline survivals, E/O ratios and treatment
HRs below are transcribed from this paper and its Supplementary Material):
    Burger PM, Savarese G, Tromp J, Adamson C, Jhund PS, Benson L, Hage C,
    Tay WT, Solomon SD, Packer M, Rossello X, McEvoy JW, De Bacquer D,
    Timmis A, Vardas P, Graham IM, Di Angelantonio E, Visseren FLJ,
    McMurray JJV, Lam CSP, Lund LH, Koudstaal S, Dorresteijn JAN, Mosterd A;
    European Society of Cardiology's Cardiovascular Risk Collaboration.
    Personalized lifetime prediction of survival and treatment benefit in
    patients with heart failure with reduced ejection fraction: The LIFE-HF
    model.
    Eur J Heart Fail 2023;25(11):1962-1975. doi:10.1002/ejhf.3028.
    PMID 37691140. Supplementary Material (Wiley's supplement file
    ejhf3028-sup-0001-supinfo1.docx, published with doi:10.1002/ejhf.3028 and
    checked against the author's local copy; not redistributed: the article is
    not open access and publisher permission would be needed; see
    THIRD_PARTY_NOTICES.md):
    - Tables S12a / S12b / S12c - age-specific 3-month baseline survival for
      CV death, CV death or first HFH, and non-CV mortality, interval start
      ages 40.00-94.75, three model variants each. Only the CORE column of
      each belongs with the coefficients below.
    - Table S14 - the algorithms. Only the core model is implemented here.
    - Table S13 - regional expected-vs-observed ratios, already inside S14.
    - Table S18 - SwedeHF real-world E/O ratios, also inside S14.
    - Table S7 - suggested hazard ratios for risk-modifying therapies.
    - Table S6 - a worked example lifetable, and Figure S13 - three fully
      specified exemplar patients with published risks and life expectancies.
      Both are reproduced exactly by this module; see tests/test_life_hf.py.
    - Methods S5-S8 - geographic recalibration, lifetable arithmetic,
      individual treatment benefit, and how to recalibrate to a new region.

Guideline cross-reference:
    2026 ESC HF guidelines (ehag100), Sec 4.3 "Risk prediction in patients
    with established heart failure" (corpus node
    `sec_030_43_risk_prediction_in_patients_with_established_heart_failure`,
    chunk `chk_030_01_7dc0a3e4`):
        "Several risk scores have been developed to predict HFH and mortality
        among ambulatory patients with established HF, including e.g. the
        MAGGIC risk score, the Seattle Heart Failure Model, and the more
        recent ESC initiated LIFE-HF (HFrEF) and LIFE-Preserved (HFpEF). It
        should be noted that LIFE-HF included patients with LVEF <=40% ...
        Although pharmacological treatments are indicated in patients with
        established HF regardless of estimated risks ..., these risk scores
        may be helpful in identifying high-risk patients that may benefit from
        closer follow-up and to facilitate discussions around patient goals of
        care."
    No recommendation class is assigned to it, and no risk categories are
    published, so every risk measure is declared `NoBandsPublished` and the base
    emits the standing warning that no published risk categories exist.

This module is deliberately self-contained: its coefficients, tables and
numeric helpers live here rather than in a module shared with `life_preserved`,
`smart2_hf` or `score2_hf` (ADR-0003, the design record kept in git history at tag
v0.3.0). LIFE-HF is a different model from all three: it has one
coefficient set with a sex term rather than sex-specific models, its
non-CV mortality function is shared by both lifetables but recalibrated
differently for each, and it requires a region input.

Eight implementation details that are easy to get wrong:

1. It is a 3-month lifetable ending at age 95, not 90. Tables S12a-c give 220
   interval survivals per function, for interval start ages 40.00 ... 94.75.

2. Interval event-free survival is ADDITIVE: p = S1 + S2 - 1, i.e.
   1 - (1 - S1) - (1 - S2), not the product S1*S2. Table S6's printed columns
   only reconcile with the additive form. (The third-party R validation code
   in resplab/papercode uses the product in its mortality function; that is a
   deviation from the paper, not the paper's method.)

2b. The risk the paper REPORTS is the complement of cumulative event-free
   survival, 1 - prod(p_t), not the cause-specific cumulative incidence. Table
   S6's "Cumulative risk" column reconciles exactly with its "Cumulative
   survival probability" column, and Figure S13's y-axis is labelled "Risk of
   HF hospitalization or all-cause mortality". For patient B at 2 years the
   two definitions give 36.5% (published) and 32.4% (cumulative incidence).
   `hf_hosp_or_death_risk_<years>` uses the published definition;
   `cv_death_or_hfh_incidence_<years>` and `competing_non_cv_death_<years>`
   carry the incidence split, which adds up to it.

3. Region is a REQUIRED input, not a refinement. Table S14's algorithms are
   already region-recalibrated: ln(E/O) is SUBTRACTED from the linear
   predictor. The third-party R code adds it in the composite function, which
   moves a Western European patient's 1-year composite risk from 20.2% to
   24.2%. Do not copy that code.

4. Two different non-CV mortality linear predictors. The same Cox model is
   used in both lifetables, but with different real-world recalibration terms:
   -0.086 - ln(0.56) for overall survival and -0.166 - ln(0.71) for HF
   hospitalization-free survival. Using one for both silently corrupts the
   hospitalization-free numbers.

5. The real-world (SwedeHF) recalibration terms are optional in the paper -
   "Add when making real-world (i.e. outside-of-trial) estimates in clinical
   practice" - and are ON by default here, because that is the only
   configuration that reproduces Table S6 and Figure S13. `trial_context=True`
   removes them; for patient B that changes 1-year all-cause death risk from
   9.7% to 10.9% while the composite barely moves (20.2% to 20.0%).

6. The model's baseline hazard assumes the patient is ALREADY on an ACE
   inhibitor/ARB and a beta-blocker (derivation control arms received
   enalapril; 92.4% used a beta-blocker). A patient not on them is at higher
   risk than the raw algorithm says, and the adjustment is large: patient B's
   1-year composite risk goes 20.2% -> 31.4% when both are absent. Conversely,
   never add a hazard ratio for a therapy the patient already takes, and never
   apply any hazard ratio to the non-CV mortality function ("It is assumed
   that therapies have no effect on non-CV mortality").

7. "Life expectancy" in this paper is the MEDIAN event-free age, not the area
   under the survival curve. For patient B the published 75.0 years is the
   interpolated 50% crossing (75.03); integrating the curve gives 75.99. The
   measures `hf_hosp_free_median_age` and `all_cause_median_survival_age` are
   named to keep that unambiguous.

One published property to be aware of when reading results: the paper winsorized
continuous predictors at the 1st and 99th percentiles of the derivation cohort,
which it does not publish, so the input bounds below are permissive rather than
truncating. The polynomial terms therefore turn over outside the observed range
- in the composite function the hazard DECREASES with LVEF above ~17%, and the
non-CV mortality hazard peaks near NT-proBNP 9600 pg/mL. That is the published
model's shape, not an implementation artefact, and both are warned about.
"""

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field, model_validator

from cardiostrata.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardiostrata.core.declaration import (
    NOT_APPLICABLE,
    MeasureSpec,
    NoBandsPublished,
)
from cardiostrata.core.envelope import Assumption, Guideline, Warning


# ── Model constants ──────────────────────────────────────────────────────────

# Tables S12a-c cover 3-month intervals starting at ages 40.00-94.75, so the
# lifetable cannot run past age 95. The derivation cohorts (PARADIGM-HF,
# ATMOSPHERE) enrolled adults with HFrEF; the GUIDE-IT external validation
# restricted itself to ages 40-85 "as in the original LIFE-HF model
# development".
MIN_AGE = 40
MAX_AGE = 95
MAX_AGE_INPUT = 94
MAX_HORIZON_YEARS = 10
INTERVAL_YEARS = 0.25
INTERVALS_PER_YEAR = 4
N_INTERVALS = 220  # ages 40.00, 40.25, ..., 94.75

# Reference (centring) values used by all three linear predictors. Note that
# every continuous term is centred: writing c*x instead of c*(x - ref), or
# c*x**2 instead of c*(x**2 - ref**2), changes the intercept and shifts every
# prediction.
REF_LVEF = 30.0
REF_SBP = 130.0
REF_NT_PROBNP = 2500.0
REF_EGFR = 70.0

# Table S14, core model. CV death function (A) of the overall-survival model.
_CV_DEATH_COEFFICIENTS: dict[str, float] = {
    "male": 0.3123247621,
    "nyha_iii_iv": 0.3459859652,
    "prior_hf_hospitalization": 0.1227645420,
    "diabetes": 0.2315905352,
    "extracardiac_vascular_disease": 0.2517260476,
    "lvef": -0.01273914231,
    "systolic_bp": -0.008542434249,
    "ln_nt_probnp": 0.4896947058,
    "egfr": -0.02527514821,
    "egfr_squared": 0.0001647969484,
}

# Table S14, core model. CV death or first HFH function (A) of the
# HF hospitalization-free survival model. Note the LVEF term is linear PLUS a
# negative quadratic here, and its sign is the opposite of the CV death
# function's.
_COMPOSITE_COEFFICIENTS: dict[str, float] = {
    "male": 0.2681567185,
    "nyha_iii_iv": 0.3033248538,
    "prior_hf_hospitalization": 0.2818758328,
    "diabetes": 0.3818029337,
    "extracardiac_vascular_disease": 0.2634428328,
    "lvef": 0.02157247310,
    "lvef_squared": -0.0006450784105,
    "systolic_bp": -0.007091541811,
    "ln_nt_probnp": 0.4539493743,
    "egfr": -0.02323315518,
    "egfr_squared": 0.0001407886666,
}

# Table S14, core model. Non-CV mortality function (B). One Cox model, used by
# both lifetables with different recalibration terms (see _REAL_WORLD_*).
# NT-proBNP enters linearly AND squared here, not as a logarithm, and there is
# no eGFR squared term.
_NON_CV_DEATH_COEFFICIENTS: dict[str, float] = {
    "male": 0.4370839199,
    "nyha_iii_iv": 0.01772045687,
    "prior_hf_hospitalization": 0.1361649865,
    "diabetes": 0.2568244972,
    "extracardiac_vascular_disease": 0.2610828965,
    "lvef": -0.003730526991,
    "systolic_bp": 0.00009073923653,
    "nt_probnp": 0.0002166754707,
    "nt_probnp_squared": -0.00000001127338379,
    "egfr": 0.004111324465,
}

# Table S13 regional expected-vs-observed ratios, already built into Table S14
# and subtracted as ln(E/O) from the two cause-specific linear predictors.
# For North America the paper advises using Western Europe's CV-death ratio
# because 124 CV deaths were too few for a stable estimate; both are 1.42, so
# the advice is a documentation point rather than a code branch.
_REGION_EO_CV_DEATH: dict[str, float] = {
    "north_america": 1.42,
    "latin_america": 0.80,
    "western_europe": 1.42,
    "central_eastern_europe": 0.92,
    "asia_pacific": 0.85,
}
_REGION_EO_COMPOSITE: dict[str, float] = {
    "north_america": 1.03,
    "latin_america": 0.96,
    "western_europe": 1.12,
    "central_eastern_europe": 0.98,
    "asia_pacific": 0.93,
}

# Table S14's real-world recalibration terms (SwedeHF E/O ratios, Table S18),
# printed in the paper as bare decimals plus explicit logarithms. Applied only
# when trial_context is False, which is the default and the configuration the
# paper's own examples use.
_REAL_WORLD_CV_DEATH = (0.086, 1.28)
_REAL_WORLD_NON_CV_OVERALL = (0.086, 0.56)
_REAL_WORLD_COMPOSITE = (0.010, None)
_REAL_WORLD_NON_CV_HOSP_FREE = (0.166, 0.71)

# Where the composite hazard stops falling with LVEF, and where the non-CV
# mortality hazard stops rising with NT-proBNP. Derived from the coefficients
# above (0.02157247310 / (2 * 0.0006450784105) and 0.0002166754707 /
# (2 * 1.127338379e-8)); used only for warnings.
_LVEF_HAZARD_TURNOVER = 16.7
_NT_PROBNP_HAZARD_TURNOVER = 9600.0


# ── Categorical inputs ───────────────────────────────────────────────────────

class Region(StrEnum):
    """Geographic region, used for the baseline-risk recalibration in Table S14.

    Required, not optional: the published algorithms are already
    region-recalibrated. Keyed by name because the third-party R validation
    code uses undocumented integer codes.
    """

    NORTH_AMERICA = "north_america"
    LATIN_AMERICA = "latin_america"
    WESTERN_EUROPE = "western_europe"
    CENTRAL_EASTERN_EUROPE = "central_eastern_europe"
    ASIA_PACIFIC = "asia_pacific"


_REGION_ALIASES = {
    "na": "north_america",
    "namerica": "north_america",
    "northamerica": "north_america",
    "usa": "north_america",
    "us": "north_america",
    "canada": "north_america",
    "la": "latin_america",
    "latinamerica": "latin_america",
    "south_america": "latin_america",
    "we": "western_europe",
    "westerneurope": "western_europe",
    "europe": "western_europe",
    "cee": "central_eastern_europe",
    "centraleastern_europe": "central_eastern_europe",
    "centraleastern": "central_eastern_europe",
    "eastern_europe": "central_eastern_europe",
    "ap": "asia_pacific",
    "asiapacific": "asia_pacific",
    "asia": "asia_pacific",
}


def _normalize_region(value: "str | Region") -> Region:
    """Normalize a region (case/separator/alias insensitive)."""
    if isinstance(value, Region):
        return value
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    normalized = _REGION_ALIASES.get(normalized, normalized)
    return Region(normalized)


class NyhaClass(StrEnum):
    """NYHA functional class. The model uses the single contrast III/IV vs I/II."""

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
    "nyha_i": "i",
    "nyha_ii": "ii",
    "nyha_iii": "iii",
    "nyha_iv": "iv",
    "class_i": "i",
    "class_ii": "ii",
    "class_iii": "iii",
    "class_iv": "iv",
}


def _normalize_nyha(value: "str | NyhaClass") -> NyhaClass:
    """Normalize a NYHA class (case/separator/alias insensitive)."""
    if isinstance(value, NyhaClass):
        return value
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    normalized = _NYHA_ALIASES.get(normalized, normalized)
    return NyhaClass(normalized)


class RaasTherapy(StrEnum):
    """RAAS-directed therapy, as one three-state field rather than a set.

    The model's baseline hazard assumes an ACE inhibitor or ARB, so the
    hazard-ratio bookkeeping is always relative to that state: `ACEI_OR_ARB`
    contributes nothing, `ARNI` contributes the PARADIGM-HF hazard ratio
    against enalapril (0.80), and `NONE` adds back the ACEi/ARB effect the
    patient is missing. A set-valued field would let a caller apply both the
    missing-ACEi penalty and an ARNI hazard ratio and double-count.
    """

    NONE = "none"
    ACEI_OR_ARB = "acei_or_arb"
    ARNI = "arni"


_RAAS_ALIASES = {
    "no_raas": "none",
    "none": "none",
    "no": "none",
    "false": "none",
    "0": "none",
    "acei": "acei_or_arb",
    "ace": "acei_or_arb",
    "ace_inhibitor": "acei_or_arb",
    "acei_or_arb": "acei_or_arb",
    "arb": "acei_or_arb",
    "enalapril": "acei_or_arb",
    "sacubitril": "arni",
    "sacubitril_valsartan": "arni",
    "entresto": "arni",
}


def _normalize_raas(value: "str | RaasTherapy") -> RaasTherapy:
    """Normalize a RAAS therapy value (case/separator/alias insensitive)."""
    if isinstance(value, RaasTherapy):
        return value
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    normalized = _RAAS_ALIASES.get(normalized, normalized)
    return RaasTherapy(normalized)


class AddOnTherapy(StrEnum):
    """Risk-modifying add-on therapies with a suggested HR in Table S7.

    These are layered on top of the RAAS and beta-blocker state. The hazard
    ratios are illustrative trial estimates and should be updated as new
    evidence appears.
    """

    MRA = "mra"
    SGLT2_INHIBITOR = "sglt2_inhibitor"
    DIGOXIN = "digoxin"
    IVABRADINE = "ivabradine"
    VERICIGUAT = "vericiguat"


_ADD_ON_ALIASES = {
    "mra": "mra",
    "aldosterone_antagonist": "mra",
    "spironolactone": "mra",
    "eplerenone": "mra",
    "sglt2": "sglt2_inhibitor",
    "sglt2i": "sglt2_inhibitor",
    "dapagliflozin": "sglt2_inhibitor",
    "empagliflozin": "sglt2_inhibitor",
    "dig": "digoxin",
    "iva": "ivabradine",
    "veric": "vericiguat",
}


def _normalize_add_on(value: "str | AddOnTherapy") -> AddOnTherapy:
    """Normalize one add-on therapy value."""
    if isinstance(value, AddOnTherapy):
        return value
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
    normalized = _ADD_ON_ALIASES.get(normalized, normalized)
    return AddOnTherapy(normalized)


def _normalize_add_ons(value) -> list:
    """Normalize a list (or single value) of add-on therapies, de-duplicated."""
    if value is None:
        return []
    if isinstance(value, (str, AddOnTherapy)):
        value = [value]
    normalized = [_normalize_add_on(item) for item in value]
    return list(dict.fromkeys(normalized))


# Table S7 suggested hazard ratios, as (CV death, CV death or first HFH).
# None means the paper reports no significant effect for that outcome, so the
# factor is 1.0 there. The ARNI entry is the PARADIGM-HF estimate against
# enalapril, i.e. the factor for SWITCHING a patient already on an ACEi/ARB;
# the putative-placebo estimates (0.67 / 0.59) are deliberately not offered,
# because "ARNI instead of nothing" is 0.59/0.74 = 0.80 for the composite and
# 0.67/0.84 = 0.80 for CV death - the same factor, reached without the risk of
# double-counting the ACEi effect.
_TREATMENT_HAZARD_RATIOS: dict[str, tuple[float | None, float | None]] = {
    "acei_or_arb": (0.84, 0.74),
    "beta_blocker": (0.76, 0.77),
    "arni_vs_acei": (0.80, 0.80),
    "mra": (0.72, 0.67),
    "sglt2_inhibitor": (0.86, 0.74),
    "digoxin": (None, 0.85),
    "ivabradine": (None, 0.82),
    "vericiguat": (None, 0.90),
}


# ── Baseline 3-month interval survivals (Supplementary Tables S12a-c) ────────
# Keyed by the age at the START of the 3-month interval; the value is the
# smoothed baseline survival of the reference patient for that interval, i.e.
# before any individual relative hazard is applied. Generated mechanically from
# the supplementary .docx (the extractor is in git history at tag v0.3.0: `git show
# v0.3.0:scripts/parse_life_hf_supplement.py`); the CORE
# column of each table, never the ten-predictor or extended columns.
#
# S12a and S12b are NOT monotone in age (they are smoothed); S12c is. Do not
# "correct" the wobble.

_BASELINE_3M_SURVIVAL_CV_DEATH: dict[float, float] = {
    40.00: 0.9893391, 40.25: 0.9893087, 40.50: 0.9892796, 40.75: 0.9892518,
    41.00: 0.9892254, 41.25: 0.9892004, 41.50: 0.9891768, 41.75: 0.9891547,
    42.00: 0.9891339, 42.25: 0.9891144, 42.50: 0.9890963, 42.75: 0.9890794,
    43.00: 0.9890638, 43.25: 0.9890495, 43.50: 0.9890364, 43.75: 0.9890246,
    44.00: 0.9890139, 44.25: 0.9890044, 44.50: 0.988996, 44.75: 0.9889886,
    45.00: 0.9889821, 45.25: 0.9889765, 45.50: 0.9889715, 45.75: 0.9889673,
    46.00: 0.9889636, 46.25: 0.9889605, 46.50: 0.9889577, 46.75: 0.9889552,
    47.00: 0.988953, 47.25: 0.9889511, 47.50: 0.9889494, 47.75: 0.988948,
    48.00: 0.988947, 48.25: 0.9889465, 48.50: 0.9889466, 48.75: 0.9889476,
    49.00: 0.9889496, 49.25: 0.9889532, 49.50: 0.9889587, 49.75: 0.9889669,
    50.00: 0.9889785, 50.25: 0.9889946, 50.50: 0.989016, 50.75: 0.9890428,
    51.00: 0.9890749, 51.25: 0.9891063, 51.50: 0.9891359, 51.75: 0.9891618,
    52.00: 0.9891834, 52.25: 0.9892013, 52.50: 0.9892165, 52.75: 0.98923,
    53.00: 0.9892423, 53.25: 0.9892537, 53.50: 0.9892635, 53.75: 0.9892712,
    54.00: 0.9892767, 54.25: 0.9892807, 54.50: 0.9892843, 54.75: 0.9892881,
    55.00: 0.9892925, 55.25: 0.9892974, 55.50: 0.9893031, 55.75: 0.9893103,
    56.00: 0.9893195, 56.25: 0.9893306, 56.50: 0.989343, 56.75: 0.9893558,
    57.00: 0.9893683, 57.25: 0.9893797, 57.50: 0.9893899, 57.75: 0.9893992,
    58.00: 0.9894085, 58.25: 0.9894184, 58.50: 0.9894291, 58.75: 0.9894404,
    59.00: 0.9894523, 59.25: 0.989465, 59.50: 0.9894792, 59.75: 0.9894955,
    60.00: 0.9895145, 60.25: 0.9895363, 60.50: 0.9895608, 60.75: 0.9895873,
    61.00: 0.9896152, 61.25: 0.9896436, 61.50: 0.9896724, 61.75: 0.9897011,
    62.00: 0.9897296, 62.25: 0.9897576, 62.50: 0.989785, 62.75: 0.9898108,
    63.00: 0.9898342, 63.25: 0.9898546, 63.50: 0.9898714, 63.75: 0.9898842,
    64.00: 0.9898927, 64.25: 0.9898975, 64.50: 0.9898989, 64.75: 0.9898972,
    65.00: 0.989893, 65.25: 0.9898864, 65.50: 0.9898777, 65.75: 0.9898666,
    66.00: 0.9898531, 66.25: 0.9898371, 66.50: 0.9898182, 66.75: 0.9897962,
    67.00: 0.9897706, 67.25: 0.9897415, 67.50: 0.9897087, 67.75: 0.9896721,
    68.00: 0.9896318, 68.25: 0.9895879, 68.50: 0.9895403, 68.75: 0.9894896,
    69.00: 0.9894365, 69.25: 0.9893824, 69.50: 0.989328, 69.75: 0.9892736,
    70.00: 0.9892189, 70.25: 0.9891632, 70.50: 0.9891064, 70.75: 0.9890481,
    71.00: 0.988988, 71.25: 0.9889257, 71.50: 0.9888617, 71.75: 0.9887961,
    72.00: 0.9887295, 72.25: 0.9886624, 72.50: 0.9885952, 72.75: 0.9885287,
    73.00: 0.9884636, 73.25: 0.9884008, 73.50: 0.9883409, 73.75: 0.9882836,
    74.00: 0.9882289, 74.25: 0.9881766, 74.50: 0.9881272, 74.75: 0.9880811,
    75.00: 0.988039, 75.25: 0.9880014, 75.50: 0.987968, 75.75: 0.9879378,
    76.00: 0.9879093, 76.25: 0.9878811, 76.50: 0.9878519, 76.75: 0.987821,
    77.00: 0.9877871, 77.25: 0.9877488, 77.50: 0.987704, 77.75: 0.9876516,
    78.00: 0.9875915, 78.25: 0.9875098, 78.50: 0.9874184, 78.75: 0.9873169,
    79.00: 0.9872054, 79.25: 0.9870844, 79.50: 0.986954, 79.75: 0.9868147,
    80.00: 0.9866668, 80.25: 0.9865105, 80.50: 0.9863461, 80.75: 0.9861737,
    81.00: 0.9859935, 81.25: 0.9858053, 81.50: 0.9856093, 81.75: 0.9854055,
    82.00: 0.9851938, 82.25: 0.9849743, 82.50: 0.9847467, 82.75: 0.9845112,
    83.00: 0.9842677, 83.25: 0.9840162, 83.50: 0.9837565, 83.75: 0.9834888,
    84.00: 0.9832128, 84.25: 0.9829285, 84.50: 0.9826359, 84.75: 0.9823348,
    85.00: 0.9820251, 85.25: 0.9817067, 85.50: 0.9813796, 85.75: 0.9810436,
    86.00: 0.9806987, 86.25: 0.9803449, 86.50: 0.9799823, 86.75: 0.9796107,
    87.00: 0.97923, 87.25: 0.9788403, 87.50: 0.9784415, 87.75: 0.9780335,
    88.00: 0.9776164, 88.25: 0.9771901, 88.50: 0.9767547, 88.75: 0.9763101,
    89.00: 0.9758563, 89.25: 0.9753935, 89.50: 0.9749214, 89.75: 0.9744403,
    90.00: 0.97395, 90.25: 0.9734505, 90.50: 0.9729419, 90.75: 0.9724241,
    91.00: 0.9718972, 91.25: 0.9713611, 91.50: 0.9708158, 91.75: 0.9702614,
    92.00: 0.9696978, 92.25: 0.9691251, 92.50: 0.9685432, 92.75: 0.9679521,
    93.00: 0.9673519, 93.25: 0.9667425, 93.50: 0.966124, 93.75: 0.9654963,
    94.00: 0.9648595, 94.25: 0.9642135, 94.50: 0.9635584, 94.75: 0.9628941,
}

_BASELINE_3M_SURVIVAL_CV_DEATH_OR_HFH: dict[float, float] = {
    40.00: 0.9812845, 40.25: 0.9813015, 40.50: 0.9813184, 40.75: 0.9813352,
    41.00: 0.981352, 41.25: 0.9813688, 41.50: 0.9813854, 41.75: 0.981402,
    42.00: 0.9814185, 42.25: 0.981435, 42.50: 0.9814514, 42.75: 0.9814676,
    43.00: 0.9814839, 43.25: 0.9815, 43.50: 0.9815161, 43.75: 0.9815321,
    44.00: 0.981548, 44.25: 0.9815639, 44.50: 0.9815797, 44.75: 0.9815955,
    45.00: 0.9816112, 45.25: 0.9816268, 45.50: 0.9816423, 45.75: 0.9816578,
    46.00: 0.9816732, 46.25: 0.9816885, 46.50: 0.9817037, 46.75: 0.9817188,
    47.00: 0.9817338, 47.25: 0.9817488, 47.50: 0.9817637, 47.75: 0.9817785,
    48.00: 0.9817932, 48.25: 0.9818078, 48.50: 0.9818224, 48.75: 0.9818369,
    49.00: 0.9818513, 49.25: 0.9818656, 49.50: 0.9818798, 49.75: 0.9818939,
    50.00: 0.9819079, 50.25: 0.9819219, 50.50: 0.9819357, 50.75: 0.9819495,
    51.00: 0.9819631, 51.25: 0.9819767, 51.50: 0.9819902, 51.75: 0.9820035,
    52.00: 0.9820168, 52.25: 0.98203, 52.50: 0.9820431, 52.75: 0.982056,
    53.00: 0.9820688, 53.25: 0.9820815, 53.50: 0.982094, 53.75: 0.9821064,
    54.00: 0.9821185, 54.25: 0.9821305, 54.50: 0.9821423, 54.75: 0.9821538,
    55.00: 0.9821652, 55.25: 0.9821763, 55.50: 0.9821872, 55.75: 0.9821979,
    56.00: 0.9822083, 56.25: 0.9822185, 56.50: 0.9822285, 56.75: 0.9822382,
    57.00: 0.9822478, 57.25: 0.9822571, 57.50: 0.9822661, 57.75: 0.982275,
    58.00: 0.9822835, 58.25: 0.9822919, 58.50: 0.9823, 58.75: 0.9823078,
    59.00: 0.9823153, 59.25: 0.9823226, 59.50: 0.9823296, 59.75: 0.9823363,
    60.00: 0.9823428, 60.25: 0.982349, 60.50: 0.9823549, 60.75: 0.9823605,
    61.00: 0.9823658, 61.25: 0.9823709, 61.50: 0.9823758, 61.75: 0.9823805,
    62.00: 0.9823852, 62.25: 0.9823897, 62.50: 0.982394, 62.75: 0.9823982,
    63.00: 0.9824023, 63.25: 0.9824061, 63.50: 0.9824098, 63.75: 0.9824133,
    64.00: 0.9824165, 64.25: 0.9824195, 64.50: 0.9824223, 64.75: 0.9824249,
    65.00: 0.9824272, 65.25: 0.9824293, 65.50: 0.982431, 65.75: 0.9824323,
    66.00: 0.9824331, 66.25: 0.9824332, 66.50: 0.9824326, 66.75: 0.982431,
    67.00: 0.9824283, 67.25: 0.9824242, 67.50: 0.9824187, 67.75: 0.9824118,
    68.00: 0.9824033, 68.25: 0.9823891, 68.50: 0.9823732, 68.75: 0.9823557,
    69.00: 0.9823365, 69.25: 0.9823155, 69.50: 0.9822927, 69.75: 0.9822681,
    70.00: 0.9822415, 70.25: 0.9822128, 70.50: 0.9821821, 70.75: 0.9821493,
    71.00: 0.9821144, 71.25: 0.9820773, 71.50: 0.9820381, 71.75: 0.9819967,
    72.00: 0.9819531, 72.25: 0.9819074, 72.50: 0.9818596, 72.75: 0.9818096,
    73.00: 0.9817574, 73.25: 0.9817032, 73.50: 0.9816468, 73.75: 0.9815884,
    74.00: 0.9815279, 74.25: 0.9814653, 74.50: 0.9814007, 74.75: 0.9813341,
    75.00: 0.9812654, 75.25: 0.9811948, 75.50: 0.9811221, 75.75: 0.9810475,
    76.00: 0.9809709, 76.25: 0.9808923, 76.50: 0.9808117, 76.75: 0.9807291,
    77.00: 0.9806446, 77.25: 0.9805581, 77.50: 0.9804697, 77.75: 0.9803792,
    78.00: 0.9802868, 78.25: 0.9801925, 78.50: 0.9800961, 78.75: 0.9799978,
    79.00: 0.9798974, 79.25: 0.9797951, 79.50: 0.9796908, 79.75: 0.9795845,
    80.00: 0.9794762, 80.25: 0.9793659, 80.50: 0.9792536, 80.75: 0.9791393,
    81.00: 0.979023, 81.25: 0.9789046, 81.50: 0.9787843, 81.75: 0.9786619,
    82.00: 0.9785374, 82.25: 0.978411, 82.50: 0.9782825, 82.75: 0.9781519,
    83.00: 0.9780193, 83.25: 0.9778846, 83.50: 0.9777479, 83.75: 0.9776091,
    84.00: 0.9774683, 84.25: 0.9773253, 84.50: 0.9771803, 84.75: 0.9770332,
    85.00: 0.976884, 85.25: 0.9767327, 85.50: 0.9765794, 85.75: 0.9764239,
    86.00: 0.9762663, 86.25: 0.9761065, 86.50: 0.9759447, 86.75: 0.9757807,
    87.00: 0.9756146, 87.25: 0.9754463, 87.50: 0.9752758, 87.75: 0.9751032,
    88.00: 0.9749283, 88.25: 0.9747513, 88.50: 0.974572, 88.75: 0.9743905,
    89.00: 0.9742068, 89.25: 0.9740209, 89.50: 0.9738328, 89.75: 0.9736424,
    90.00: 0.9734498, 90.25: 0.9732549, 90.50: 0.9730578, 90.75: 0.9728585,
    91.00: 0.9726569, 91.25: 0.972453, 91.50: 0.9722469, 91.75: 0.9720385,
    92.00: 0.9718279, 92.25: 0.971615, 92.50: 0.9713998, 92.75: 0.9711823,
    93.00: 0.9709625, 93.25: 0.9707405, 93.50: 0.9705162, 93.75: 0.9702896,
    94.00: 0.9700607, 94.25: 0.9698295, 94.50: 0.969596, 94.75: 0.9693602,
}

_BASELINE_3M_SURVIVAL_NON_CV_DEATH: dict[float, float] = {
    40.00: 0.9991089, 40.25: 0.9991049, 40.50: 0.9991006, 40.75: 0.9990962,
    41.00: 0.9990916, 41.25: 0.9990868, 41.50: 0.9990818, 41.75: 0.9990766,
    42.00: 0.9990713, 42.25: 0.9990657, 42.50: 0.99906, 42.75: 0.9990542,
    43.00: 0.9990482, 43.25: 0.9990421, 43.50: 0.9990359, 43.75: 0.9990295,
    44.00: 0.9990231, 44.25: 0.9990165, 44.50: 0.9990098, 44.75: 0.9990031,
    45.00: 0.9989962, 45.25: 0.9989892, 45.50: 0.9989822, 45.75: 0.998975,
    46.00: 0.9989678, 46.25: 0.9989605, 46.50: 0.9989531, 46.75: 0.9989456,
    47.00: 0.9989381, 47.25: 0.9989305, 47.50: 0.9989229, 47.75: 0.9989152,
    48.00: 0.9989074, 48.25: 0.9988996, 48.50: 0.9988918, 48.75: 0.9988839,
    49.00: 0.998876, 49.25: 0.998868, 49.50: 0.99886, 49.75: 0.9988519,
    50.00: 0.9988437, 50.25: 0.9988355, 50.50: 0.9988271, 50.75: 0.9988186,
    51.00: 0.99881, 51.25: 0.9988013, 51.50: 0.9987924, 51.75: 0.9987833,
    52.00: 0.998774, 52.25: 0.9987645, 52.50: 0.9987548, 52.75: 0.9987449,
    53.00: 0.9987347, 53.25: 0.9987244, 53.50: 0.9987139, 53.75: 0.9987034,
    54.00: 0.9986932, 54.25: 0.9986885, 54.50: 0.9986841, 54.75: 0.9986797,
    55.00: 0.9986756, 55.25: 0.9986718, 55.50: 0.9986683, 55.75: 0.998665,
    56.00: 0.9986619, 56.25: 0.9986589, 56.50: 0.9986557, 56.75: 0.9986522,
    57.00: 0.9986484, 57.25: 0.998644, 57.50: 0.9986391, 57.75: 0.9986338,
    58.00: 0.9986281, 58.25: 0.998622, 58.50: 0.9986155, 58.75: 0.9986085,
    59.00: 0.9986007, 59.25: 0.9985921, 59.50: 0.9985825, 59.75: 0.998572,
    60.00: 0.9985606, 60.25: 0.9985482, 60.50: 0.998535, 60.75: 0.9985209,
    61.00: 0.9985061, 61.25: 0.9984904, 61.50: 0.9984738, 61.75: 0.9984562,
    62.00: 0.9984378, 62.25: 0.9984185, 62.50: 0.9983985, 62.75: 0.9983779,
    63.00: 0.9983567, 63.25: 0.9983349, 63.50: 0.9983125, 63.75: 0.9982895,
    64.00: 0.9982657, 64.25: 0.9982413, 64.50: 0.9982163, 64.75: 0.9981908,
    65.00: 0.9981648, 65.25: 0.9981385, 65.50: 0.9981119, 65.75: 0.9980852,
    66.00: 0.9980583, 66.25: 0.9980315, 66.50: 0.9980045, 66.75: 0.9979775,
    67.00: 0.9979505, 67.25: 0.9979236, 67.50: 0.9978968, 67.75: 0.9978701,
    68.00: 0.9978435, 68.25: 0.9978169, 68.50: 0.9977903, 68.75: 0.9977638,
    69.00: 0.9977374, 69.25: 0.9977111, 69.50: 0.9976852, 69.75: 0.9976597,
    70.00: 0.9976345, 70.25: 0.9976098, 70.50: 0.9975855, 70.75: 0.9975616,
    71.00: 0.9975382, 71.25: 0.9975151, 71.50: 0.9974924, 71.75: 0.9974701,
    72.00: 0.9974482, 72.25: 0.9974268, 72.50: 0.9974056, 72.75: 0.9973847,
    73.00: 0.997364, 73.25: 0.9973419, 73.50: 0.9973194, 73.75: 0.9972964,
    74.00: 0.9972693, 74.25: 0.9972399, 74.50: 0.9972083, 74.75: 0.9971742,
    75.00: 0.9971378, 75.25: 0.9970989, 75.50: 0.9970576, 75.75: 0.9970138,
    76.00: 0.9969675, 76.25: 0.9969187, 76.50: 0.9968675, 76.75: 0.9968139,
    77.00: 0.9967579, 77.25: 0.9966995, 77.50: 0.9966388, 77.75: 0.9965757,
    78.00: 0.9965102, 78.25: 0.9964425, 78.50: 0.9963724, 78.75: 0.9963,
    79.00: 0.9962253, 79.25: 0.9961483, 79.50: 0.996069, 79.75: 0.9959874,
    80.00: 0.9959034, 80.25: 0.9958172, 80.50: 0.9957287, 80.75: 0.9956379,
    81.00: 0.9955448, 81.25: 0.9954493, 81.50: 0.9953515, 81.75: 0.9952514,
    82.00: 0.9951489, 82.25: 0.9950441, 82.50: 0.9949368, 82.75: 0.9948271,
    83.00: 0.994715, 83.25: 0.9946005, 83.50: 0.9944835, 83.75: 0.994364,
    84.00: 0.994242, 84.25: 0.9941174, 84.50: 0.9939903, 84.75: 0.9938606,
    85.00: 0.9937284, 85.25: 0.9935934, 85.50: 0.9934559, 85.75: 0.9933156,
    86.00: 0.9931727, 86.25: 0.993027, 86.50: 0.9928787, 86.75: 0.9927277,
    87.00: 0.9925739, 87.25: 0.9924174, 87.50: 0.9922581, 87.75: 0.992096,
    88.00: 0.9919311, 88.25: 0.9917634, 88.50: 0.9915928, 88.75: 0.9914193,
    89.00: 0.991243, 89.25: 0.9910638, 89.50: 0.9908818, 89.75: 0.9906968,
    90.00: 0.9905089, 90.25: 0.9903181, 90.50: 0.9901244, 90.75: 0.9899278,
    91.00: 0.9897282, 91.25: 0.9895257, 91.50: 0.9893203, 91.75: 0.9891119,
    92.00: 0.9889005, 92.25: 0.9886862, 92.50: 0.9884689, 92.75: 0.9882487,
    93.00: 0.9880255, 93.25: 0.9877992, 93.50: 0.98757, 93.75: 0.9873378,
    94.00: 0.9871026, 94.25: 0.9868644, 94.50: 0.9866232, 94.75: 0.986379,
}

# ── Calculation ──────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class _Regimen:
    """One therapy state, resolved against the model's assumed background."""

    raas: RaasTherapy
    beta_blocker: bool
    add_ons: list[AddOnTherapy]

    def log_hazard_ratios(self) -> tuple[float, float]:
        """Return (ln HR for CV death, ln HR for CV death or first HFH).

        Both are relative to the model's baseline regimen (ACEi/ARB plus a
        beta-blocker), so the default state returns (0.0, 0.0). Missing
        background therapy contributes a POSITIVE term, which raises predicted
        risk; an add-on contributes a NEGATIVE term. Nothing is ever applied to
        the non-CV mortality function.
        """
        ratios = _TREATMENT_HAZARD_RATIOS
        ln_cv_death = 0.0
        ln_composite = 0.0

        if self.raas is RaasTherapy.NONE:
            ln_cv_death += -math.log(ratios["acei_or_arb"][0])
            ln_composite += -math.log(ratios["acei_or_arb"][1])
        elif self.raas is RaasTherapy.ARNI:
            ln_cv_death += math.log(ratios["arni_vs_acei"][0])
            ln_composite += math.log(ratios["arni_vs_acei"][1])

        if not self.beta_blocker:
            ln_cv_death += -math.log(ratios["beta_blocker"][0])
            ln_composite += -math.log(ratios["beta_blocker"][1])

        for therapy in self.add_ons:
            ln_cv_death_term, ln_composite_term = ratios[therapy.value]
            if ln_cv_death_term is not None:
                ln_cv_death += math.log(ln_cv_death_term)
            if ln_composite_term is not None:
                ln_composite += math.log(ln_composite_term)

        return ln_cv_death, ln_composite

    def hazard_ratio(self, outcome: str) -> float:
        """Net hazard ratio for one outcome, for reporting."""
        ln_cv_death, ln_composite = self.log_hazard_ratios()
        return math.exp(ln_cv_death if outcome == "cv_death" else ln_composite)


def _centered_terms(p: "LifeHfInput") -> dict[str, float]:
    """Build the shared centred predictor terms for all three LPs."""
    return {
        "male": 1.0 if p.sex == "male" else 0.0,
        "nyha_iii_iv": 1.0 if p.nyha_class in (NyhaClass.III, NyhaClass.IV) else 0.0,
        "prior_hf_hospitalization": 1.0 if p.prior_hf_hospitalization else 0.0,
        "diabetes": 1.0 if p.diabetes else 0.0,
        "extracardiac_vascular_disease": (
            1.0 if p.extracardiac_vascular_disease else 0.0
        ),
        "lvef": p.lvef - REF_LVEF,
        "lvef_squared": p.lvef**2 - REF_LVEF**2,
        "systolic_bp": p.systolic_bp - REF_SBP,
        "ln_nt_probnp": math.log(p.ntprobnp) - math.log(REF_NT_PROBNP),
        "nt_probnp": p.ntprobnp - REF_NT_PROBNP,
        "nt_probnp_squared": p.ntprobnp**2 - REF_NT_PROBNP**2,
        "egfr": p.egfr - REF_EGFR,
        "egfr_squared": p.egfr**2 - REF_EGFR**2,
    }


def _sum(coefficients: dict[str, float], terms: dict[str, float]) -> float:
    """Sum coefficient * term over the terms a function uses."""
    return sum(coefficient * terms[name] for name, coefficient in coefficients.items())


def _linear_predictors(
    p: "LifeHfInput", regimen: _Regimen
) -> dict[str, tuple[float, float]]:
    """Return (cv_death, composite, non_cv) linear predictors for both lifetables.

    The non-CV mortality Cox model is shared, but its real-world recalibration
    differs between the overall-survival and hospitalization-free contexts, so
    two variants are returned.
    """
    terms = _centered_terms(p)
    ln_cv_death, ln_composite = regimen.log_hazard_ratios()

    cv_death = _sum(_CV_DEATH_COEFFICIENTS, terms) - math.log(
        _REGION_EO_CV_DEATH[p.region.value]
    )
    composite = _sum(_COMPOSITE_COEFFICIENTS, terms) - math.log(
        _REGION_EO_COMPOSITE[p.region.value]
    )
    non_cv = _sum(_NON_CV_DEATH_COEFFICIENTS, terms)

    if not p.trial_context:
        constant, ratio = _REAL_WORLD_CV_DEATH
        cv_death -= constant + math.log(ratio)
        constant, ratio = _REAL_WORLD_COMPOSITE
        composite -= constant + (math.log(ratio) if ratio else 0.0)
        constant, ratio = _REAL_WORLD_NON_CV_OVERALL
        non_cv_overall = non_cv - constant - math.log(ratio)
        constant, ratio = _REAL_WORLD_NON_CV_HOSP_FREE
        non_cv_hosp_free = non_cv - constant - math.log(ratio)
    else:
        non_cv_overall = non_cv_hosp_free = non_cv

    return {
        "overall_survival": (cv_death + ln_cv_death, non_cv_overall),
        "hospitalization_free": (composite + ln_composite, non_cv_hosp_free),
    }


@dataclass(frozen=True)
class _Interval:
    """One 3-month lifetable interval, as Table S6 prints it."""

    age: float
    cause_risk: float
    non_cv_death_risk: float
    interval_event_free: float
    interval_cause_incidence: float
    interval_non_cv_incidence: float
    cumulative_event_free_start: float
    cumulative_event_free: float
    cumulative_cause_incidence: float
    cumulative_non_cv_incidence: float


@dataclass(frozen=True)
class _Lifetable:
    """The 3-month lifetable for one outcome context, run to age 95.

    Two different "risks" come out of a lifetable and the paper uses both:

    - the complement of cumulative event-free survival, 1 - prod(p_t). This is
      what Table S6 prints as "Cumulative risk of all-cause mortality" (it
      reconciles exactly with its "Cumulative overall survival probability"
      column) and what Figure S13 plots as "Risk of HF hospitalization or
      all-cause mortality". It is the headline number.
    - the cause-specific cumulative incidence, sum of (event-free survival at
      the start of the interval) x (that interval's cause-specific risk). The
      two cause-specific incidences add up to the headline number, which is
      why the paper describes the split as apportioning the probability of
      "any event" between the outcomes by their relative risk.
    """

    intervals: list[_Interval]
    event_free_risk: float
    cause_incidence: float
    non_cv_death_risk: float
    event_free_survival: float
    median_event_free_age: float
    median_event_free_censored: bool
    clamped_intervals: int

    def risk_at_year(self, years: int) -> float | None:
        """1 - cumulative event-free survival at `years`, or None past age 95.

        For the overall-survival lifetable this is the risk of death from any
        cause; for the hospitalization-free lifetable it is the risk of heart
        failure hospitalization or death from any cause.
        """
        index = years * INTERVALS_PER_YEAR - 1
        if index >= len(self.intervals):
            return None
        return 1.0 - self.intervals[index].cumulative_event_free

    def cause_incidence_at_year(self, years: int) -> float | None:
        """Cumulative incidence of the cause-specific event at `years`."""
        index = years * INTERVALS_PER_YEAR - 1
        if index >= len(self.intervals):
            return None
        return self.intervals[index].cumulative_cause_incidence

    def non_cv_death_risk_at_year(self, years: int) -> float | None:
        """Cumulative competing non-CV death risk at `years`, or None past 95."""
        index = years * INTERVALS_PER_YEAR - 1
        if index >= len(self.intervals):
            return None
        return self.intervals[index].cumulative_non_cv_incidence


def _run_lifetable(
    age: int,
    cause_lp: float,
    non_cv_lp: float,
    baseline_cause: dict[float, float],
    baseline_non_cv: dict[float, float],
) -> _Lifetable:
    """Run the 3-month lifetable from `age` to age 95 (Methods S6).

    Interval event-free survival is ADDITIVE: p = S_cause + S_non_cv - 1.
    Interval incidence is the cumulative event-free survival at the START of
    the interval times that interval's cause-specific risk, which is the
    paper's relative-risk split of the "any event" probability.
    """
    exp_cause = math.exp(cause_lp)
    exp_non_cv = math.exp(non_cv_lp)

    intervals: list[_Interval] = []
    cumulative_event_free = 1.0
    cumulative_cause_incidence = 0.0
    cumulative_non_cv_incidence = 0.0
    median_event_free_age = float(MAX_AGE)
    median_found = False
    clamped_intervals = 0

    previous_age = float(age)
    previous_event_free = 1.0
    age_cursor = float(age)

    while age_cursor < MAX_AGE - 1e-9:
        survival_cause = baseline_cause[age_cursor] ** exp_cause
        survival_non_cv = baseline_non_cv[age_cursor] ** exp_non_cv

        interval_event_free = survival_cause + survival_non_cv - 1.0
        if interval_event_free < 0.0:
            interval_event_free = 0.0
            clamped_intervals += 1

        start_event_free = cumulative_event_free
        cause_incidence = start_event_free * (1.0 - survival_cause)
        non_cv_incidence = start_event_free * (1.0 - survival_non_cv)

        cumulative_event_free *= interval_event_free
        cumulative_cause_incidence += cause_incidence
        cumulative_non_cv_incidence += non_cv_incidence

        end_age = round(age_cursor + INTERVAL_YEARS, 2)
        intervals.append(
            _Interval(
                age=end_age,
                cause_risk=1.0 - survival_cause,
                non_cv_death_risk=1.0 - survival_non_cv,
                interval_event_free=interval_event_free,
                interval_cause_incidence=cause_incidence,
                interval_non_cv_incidence=non_cv_incidence,
                cumulative_event_free_start=start_event_free,
                cumulative_event_free=cumulative_event_free,
                cumulative_cause_incidence=cumulative_cause_incidence,
                cumulative_non_cv_incidence=cumulative_non_cv_incidence,
            )
        )

        if not median_found and cumulative_event_free < 0.5:
            # The paper's "life expectancy" is the age at which event-free
            # survival crosses 50%, interpolated between interval ends.
            span = previous_event_free - cumulative_event_free
            fraction = (previous_event_free - 0.5) / span if span > 0 else 0.0
            median_event_free_age = previous_age + INTERVAL_YEARS * fraction
            median_found = True

        previous_age = end_age
        previous_event_free = cumulative_event_free
        age_cursor = end_age

    return _Lifetable(
        intervals=intervals,
        event_free_risk=1.0 - cumulative_event_free,
        cause_incidence=cumulative_cause_incidence,
        non_cv_death_risk=cumulative_non_cv_incidence,
        event_free_survival=cumulative_event_free,
        median_event_free_age=median_event_free_age,
        median_event_free_censored=not median_found,
        clamped_intervals=clamped_intervals,
    )


# ── Input model ──────────────────────────────────────────────────────────────


class LifeHfInput(CalculatorInput):
    """Input model for the LIFE-HF HFrEF risk calculator.

    The ten core predictors plus region are required. The paper's ten-strongest-
    predictor and extended variants need bilirubin, uric acid, LBBB, heart
    rate, BMI, sodium, potassium and haemoglobin; they are sensitivity analyses
    with identical discrimination (Table S15), so they are not modelled here
    and nothing may be imputed for them.
    """

    age: int = Field(
        ...,
        ge=MIN_AGE,
        le=MAX_AGE_INPUT,
        title="Age at prediction",
        description=(
            "Age in completed years at the time of prediction. Eligible range "
            "40-94; the lifetable runs to age 95, so an 86-year-old still has "
            "a 1-year risk but no 10-year horizon."
        ),
        json_schema_extra={"units": "years"},
    )
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Biological sex",
        description=(
            "Biological sex. LIFE-HF is one model with a sex term, not two "
            "sex-specific models as in LIFE-Preserved."
        ),
    )
    lvef: float = Field(
        ...,
        ge=5,
        le=75,
        title="Left ventricular ejection fraction",
        description=(
            "Left ventricular ejection fraction in percent. Eligibility guard: "
            "LIFE-HF was derived in patients with LVEF <= 40% (PARADIGM-HF "
            "<=40%, later <=35%; ATMOSPHERE <=35%). Values above 40 are "
            "rejected - the HFpEF companion is life_preserved, and the 2026 "
            "ESC HF guideline flags 40-49% as unvalidated for both."
        ),
        json_schema_extra={"units": "percent"},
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
    prior_hf_hospitalization: bool = Field(
        ...,
        title="Prior heart failure hospitalization",
        description=(
            "Hospitalized for heart failure at any time before the prediction "
            "moment. Unlike LIFE-Preserved there is no separate recent/"
            "first-year term in LIFE-HF."
        ),
    )
    diabetes: bool = Field(..., title="Diabetes mellitus", description="Diabetes mellitus present")
    extracardiac_vascular_disease: bool = Field(
        ...,
        title="Extracardiac vascular disease",
        description=(
            "Extracardiac vascular disease: prior stroke or peripheral artery "
            "disease, as the paper defines it."
        ),
    )
    systolic_bp: float = Field(
        ...,
        ge=60,
        le=250,
        title="Systolic blood pressure",
        description=(
            "Systolic blood pressure in mmHg, centred at 130 in all three "
            "functions."
        ),
        json_schema_extra={"units": "mmHg"},
    )
    ntprobnp: float = Field(
        ...,
        ge=20,
        le=70000,
        title="NT-proBNP",
        description=(
            "NT-proBNP in pg/mL. Enters the two cardiovascular functions as "
            "ln(NT-proBNP) - ln(2500) and the non-CV mortality function as a "
            "linear plus squared term centred at 2500."
        ),
        json_schema_extra={"units": "pg/mL"},
    )
    egfr: float = Field(
        ...,
        ge=5,
        le=150,
        title="Estimated glomerular filtration rate",
        description=(
            "Estimated glomerular filtration rate in mL/min/1.73 m2, centred "
            "at 70, with an additional squared term in both cardiovascular "
            "functions. Derived with MDRD in PARADIGM-HF and ATMOSPHERE; the "
            "GUIDE-IT validation used CKD-EPI 2021 and flagged the difference."
        ),
        json_schema_extra={"units": "mL/min/1.73 m2"},
    )
    region: Annotated[Region, BeforeValidator(_normalize_region)] = Field(
        ...,
        title="Geographic region",
        description=(
            "Geographic region. Required: the published algorithms are already "
            "recalibrated to regional baseline risk by subtracting ln(E/O) from "
            "each cardiovascular linear predictor (Table S13)."
        ),
        examples=["western_europe", "north_america", "asia_pacific"],
    )

    # Therapy state. Defaults reproduce the model's assumed background, so a
    # bare call returns the same numbers as the paper's published examples.
    raas_therapy: Annotated[RaasTherapy, BeforeValidator(_normalize_raas)] = Field(
        RaasTherapy.ACEI_OR_ARB,
        title="RAAS-directed therapy",
        description=(
            "RAAS-directed therapy the patient is on: 'none', 'acei_or_arb' "
            "(the default, and the state the model's baseline hazard assumes) "
            "or 'arni'. 'arni' applies the PARADIGM-HF hazard ratio against "
            "enalapril (0.80), i.e. it models switching."
        ),
        examples=["acei_or_arb", "arni", "none"],
    )
    beta_blocker: bool = Field(
        True,
        title="Beta-blocker therapy",
        description=(
            "Beta-blocker the patient is on. True is the model's assumed "
            "background; False raises predicted risk by the beta-blocker "
            "hazard ratio (0.76 CV death, 0.77 composite)."
        ),
    )
    add_on_therapies: Annotated[
        list[AddOnTherapy], BeforeValidator(_normalize_add_ons)
    ] = Field(
        default_factory=list,
        title="Add-on therapies",
        description=(
            "Additional therapies the patient is ALREADY on: mra, "
            "sglt2_inhibitor, digoxin, ivabradine, vericiguat. Their Table S7 "
            "hazard ratios are applied to the cardiovascular functions only."
        ),
        examples=[["mra", "sglt2_inhibitor"], []],
    )

    # Proposed regimen. Any field set here triggers a second lifetable; unset
    # fields inherit the current state.
    proposed_raas_therapy: Annotated[
        RaasTherapy | None, BeforeValidator(_normalize_raas)
    ] = Field(
        None,
        title="Proposed RAAS therapy",
        description=(
            "RAAS therapy to model as newly started or switched. Leave unset "
            "for no proposed-regimen comparison."
        ),
        examples=["arni", None],
    )
    proposed_beta_blocker: bool | None = Field(
        None, title="Proposed beta-blocker", description="Beta-blocker in the proposed regimen, if different."
    )
    proposed_add_on_therapies: Annotated[
        list[AddOnTherapy] | None, BeforeValidator(_normalize_add_ons)
    ] = Field(
        None,
        title="Proposed add-on therapies",
        description=(
            "Add-on therapies in the proposed regimen. Replaces, rather than "
            "extends, add_on_therapies when set."
        ),
        examples=[["mra", "sglt2_inhibitor"], None],
    )

    years: int = Field(
        2,
        ge=1,
        le=MAX_HORIZON_YEARS,
        title="Prediction horizon",
        description=(
            "Horizon in years for the headline measure and for the measures "
            "keyed on the selected horizon. LIFE-HF publishes "
            "1-, 2-, 5- and 10-year and lifetime (to age 95) estimates."
        ),
        json_schema_extra={"units": "years"},
    )
    trial_context: bool = Field(
        False,
        title="Trial context",
        description=(
            "Set True to drop the SwedeHF real-world recalibration terms that "
            "Table S14 labels 'add when making real-world (i.e. outside-of-"
            "trial) estimates in clinical practice'. Leave False (the default) "
            "for clinical use."
        ),
    )

    @model_validator(mode="after")
    def _require_reduced_ejection_fraction(self) -> "LifeHfInput":
        """Reject LVEF above 40%: LIFE-HF is the HFrEF model."""
        if self.lvef > 40:
            raise ValueError(
                "LIFE-HF was derived in patients with LVEF <= 40%. For LVEF "
                ">= 50% use life_preserved; the 2026 ESC HF guideline notes "
                "both ESC scores still need validation for LVEF >40%-49%."
            )
        return self

    @model_validator(mode="after")
    def _horizon_within_baseline_table(self) -> "LifeHfInput":
        """The lifetable cannot run past age 95 (Tables S12a-c end at 94.75)."""
        if self.age + self.years > MAX_AGE:
            raise ValueError(
                f"Age {self.age} with a {self.years}-year horizon exceeds "
                f"the model's age ceiling of {MAX_AGE} years. Use a horizon of "
                f"at most {MAX_AGE - self.age} years, or read the _lifetime "
                "measures from the result for the risk up to age 95."
            )
        return self

    @model_validator(mode="after")
    def _reject_no_op_proposal(self) -> "LifeHfInput":
        """Guard against a nonsensical proposed/current RAAS combination."""
        if (
            self.proposed_raas_therapy is not None
            and self.proposed_raas_therapy == self.raas_therapy
            and self.proposed_beta_blocker in (None, self.beta_blocker)
            and (
                self.proposed_add_on_therapies is None
                or sorted(self.proposed_add_on_therapies) == sorted(self.add_on_therapies)
            )
        ):
            raise ValueError(
                "proposed_* is identical to the current regimen; leave the "
                "proposed fields unset for a single prediction."
            )
        return self


# ── Audit payload and measure declarations ───────────────────────────────────


class LifeHfAudit(BaseModel):
    """Per-call context that no measure can carry itself (design §10.2).

    The therapy state the prediction was made for, the proposal if one was
    supplied, the region echo, and the lifetable's own clamp counts. Everything
    numeric and interpretable is a measure; this is the state those measures were
    computed under.
    """

    region: str
    raas_therapy: str
    beta_blocker: bool
    add_on_therapies: list[str]
    proposed_raas_therapy: str | None = None
    proposed_beta_blocker: bool | None = None
    proposed_add_on_therapies: list[str] | None = None
    trial_context: bool
    clamped_intervals: dict[str, int]


# One shared reason for every risk measure, current and proposed: the guideline
# cross-reference in the module docstring quotes the 2026 ESC HF text, which
# discusses LIFE-HF without assigning a class or strata to it, and the
# publication publishes no categories either. The base emits ONE design §6.6
# warning naming every key that shares this reason — 22 keys on a plain call,
# 44 when a proposal was supplied.
_NO_BANDS_REASON = (
    "neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk "
    "categories"
)

_PROPOSED_SUFFIX = "_on_proposed_regimen"

# The published horizons of the two risk families (design §5.2, Appendix A as
# ruled for Task 11): the lifetable yields `risk_at_year` for every year 1-10 at
# no extra cost, exactly as `smart2`'s baseline-risk table does, so all ten plus
# the lifetime value to age 95 are measures on every call.
_HORIZONS = tuple(range(1, MAX_HORIZON_YEARS + 1))


def _lifetable_null_reason(years: int) -> str:
    """Why an N-year risk measure can be null — declared per measure (§5.4).

    The input model keeps the SELECTED horizon inside the lifetable, but every
    published horizon is returned on every call, so an 86-year-old's 10-year
    measure has no table left to read. `1y` is never null: the input model caps
    age at 94 and the table runs to 95.
    """
    return (
        f"the patient's age plus {years} years exceeds the model's lifetable "
        "ceiling of age 95"
    )


def _risk_family(
    prefix: str, outcome: str, endpoint: str, suffix: str
) -> tuple[MeasureSpec, ...]:
    """The 1-10-year and lifetime risk measures for one lifetable.

    `endpoint` is the outcome in the publication's own words; `suffix` is empty
    for the current regimen and `_on_proposed_regimen` for the counterfactual
    twin (design §18 decision 13 — reads of the same lifetable, no new
    arithmetic).
    """
    twin = " on the proposed regimen" if suffix else ""
    specs: list[MeasureSpec] = []
    for years in _HORIZONS:
        specs.append(
            MeasureSpec(
                key=f"{prefix}_{years}y{suffix}",
                label=f"{years}-year risk of {endpoint}{twin}",
                unit="percent",
                direction="higher_is_worse",
                horizon=f"{years}y",
                outcome=outcome,
                precision=1,
                bands=NoBandsPublished(_NO_BANDS_REASON),
                null_reason=None if years == 1 else _lifetable_null_reason(years),
            )
        )
    specs.append(
        MeasureSpec(
            key=f"{prefix}_lifetime{suffix}",
            label=f"Lifetime risk of {endpoint}, to age 95{twin}",
            unit="percent",
            direction="higher_is_worse",
            horizon="lifetime",
            outcome=outcome,
            precision=1,
            bands=NoBandsPublished(_NO_BANDS_REASON),
        )
    )
    return tuple(specs)


def _context_family(years: int, suffix: str) -> tuple[MeasureSpec, ...]:
    """The seven measures keyed on the SELECTED horizon.

    Survival complements, the incidence split, the median ages and the net
    hazard ratio: none is a risk stratum, so all are `NOT_APPLICABLE` band state
    (design §6.1) and the base emits no interpretation for them (§8.1). The
    hazard ratio is `higher_is_worse`: it is the net multiplier applied to the
    cardiovascular functions, and a value above 1 means background therapy is
    missing and risk was raised accordingly.
    """
    twin = " on the proposed regimen" if suffix else ""
    return (
        MeasureSpec(
            key=f"hf_hosp_or_death_free_survival_{years}y{suffix}",
            label=(
                f"{years}-year probability of remaining free of heart failure "
                f"hospitalization and of death{twin}"
            ),
            unit="percent",
            direction="higher_is_better",
            horizon=f"{years}y",
            outcome="hf_hosp_or_death",
            precision=1,
            bands=NOT_APPLICABLE,
        ),
        MeasureSpec(
            key=f"overall_survival_{years}y{suffix}",
            label=f"Probability of being alive at {years} years{twin}",
            unit="percent",
            direction="higher_is_better",
            horizon=f"{years}y",
            outcome="all_cause_death",
            precision=1,
            bands=NOT_APPLICABLE,
        ),
        MeasureSpec(
            key=f"competing_non_cv_death_{years}y{suffix}",
            label=(
                f"Competing non-cardiovascular death risk over {years} years{twin}"
            ),
            unit="percent",
            direction="higher_is_worse",
            horizon=f"{years}y",
            outcome="non_cv_death",
            precision=1,
            bands=NOT_APPLICABLE,
        ),
        MeasureSpec(
            key=f"cv_death_or_hfh_incidence_{years}y{suffix}",
            label=(
                "Cumulative incidence of cardiovascular death or first heart "
                f"failure hospitalization over {years} years{twin}"
            ),
            unit="percent",
            direction="higher_is_worse",
            horizon=f"{years}y",
            outcome="cv_death_or_hfh",
            precision=1,
            bands=NOT_APPLICABLE,
        ),
        MeasureSpec(
            key=f"hf_hosp_free_median_age{suffix}",
            label=(
                "Median age at which predicted heart failure hospitalization-free "
                f"survival falls below 50%{twin}"
            ),
            unit="years",
            direction="higher_is_better",
            horizon="not_time_indexed",
            outcome="hf_hosp_or_death",
            precision=1,
            bands=NOT_APPLICABLE,
        ),
        MeasureSpec(
            key=f"all_cause_median_survival_age{suffix}",
            label=(
                f"Median age at which predicted overall survival falls below "
                f"50%{twin}"
            ),
            unit="years",
            direction="higher_is_better",
            horizon="not_time_indexed",
            outcome="all_cause_death",
            precision=1,
            bands=NOT_APPLICABLE,
        ),
        MeasureSpec(
            key=f"treatment_hazard_ratio{suffix}",
            label=f"Net hazard ratio applied to the cardiovascular functions{twin}",
            unit="ratio",
            direction="higher_is_worse",
            horizon="not_time_indexed",
            precision=4,
            bands=NOT_APPLICABLE,
        ),
    )


def _benefit_family(years: int) -> tuple[MeasureSpec, ...]:
    """The two proposed-regimen benefit measures, at the SELECTED horizon.

    `absolute_risk_reduction_pct` is current minus proposed, so a larger value
    is a larger benefit: `higher_is_better`.
    """
    return (
        MeasureSpec(
            key="absolute_risk_reduction_pct",
            label=(
                f"Absolute risk reduction in the {years}-year risk of heart "
                "failure hospitalization or death"
            ),
            unit="percent",
            direction="higher_is_better",
            horizon=f"{years}y",
            outcome="hf_hosp_or_death",
            precision=1,
            bands=NOT_APPLICABLE,
        ),
        MeasureSpec(
            key="gained_event_free_years",
            label="Gain in median heart failure hospitalization-free age from the proposed regimen",
            unit="years",
            direction="higher_is_better",
            horizon="not_time_indexed",
            outcome="hf_hosp_or_death",
            precision=1,
            bands=NOT_APPLICABLE,
        ),
    )


def _current_measures(years: int) -> tuple[MeasureSpec, ...]:
    """The 29 measures every call emits."""
    return (
        _risk_family(
            "hf_hosp_or_death_risk",
            "hf_hosp_or_death",
            "heart failure hospitalization or death from any cause",
            "",
        )
        + _risk_family("all_cause_death_risk", "all_cause_death", "death from any cause", "")
        + _context_family(years, "")
    )


def _proposed_measures(years: int) -> tuple[MeasureSpec, ...]:
    """The 31 counterfactual measures, emitted only when a proposal was supplied."""
    return (
        _risk_family(
            "hf_hosp_or_death_risk",
            "hf_hosp_or_death",
            "heart failure hospitalization or death from any cause",
            _PROPOSED_SUFFIX,
        )
        + _risk_family(
            "all_cause_death_risk",
            "all_cause_death",
            "death from any cause",
            _PROPOSED_SUFFIX,
        )
        + _context_family(years, _PROPOSED_SUFFIX)
        + _benefit_family(years)
    )


def _has_proposal(p: LifeHfInput) -> bool:
    """Whether the caller asked for the counterfactual — same test as pre-migration."""
    return (
        p.proposed_raas_therapy is not None
        or p.proposed_beta_blocker is not None
        or p.proposed_add_on_therapies is not None
    )


def _proposed_regimen(p: LifeHfInput) -> _Regimen:
    """Resolve the proposed therapy state; unset fields inherit the current one."""
    return _Regimen(
        p.proposed_raas_therapy or p.raas_therapy,
        p.beta_blocker if p.proposed_beta_blocker is None else p.proposed_beta_blocker,
        (
            list(p.proposed_add_on_therapies)
            if p.proposed_add_on_therapies is not None
            else list(p.add_on_therapies)
        ),
    )


def _headline_for(p: LifeHfInput) -> str:
    """The measure the `years` selector points at; every horizon stays in scores[]."""
    return f"hf_hosp_or_death_risk_{p.years}y"


def _percent(value: float | None) -> float | None:
    """A lifetable probability as a percentage, unrounded — the base rounds (§10.2)."""
    return None if value is None else value * 100


# ── Calculator ───────────────────────────────────────────────────────────────


class LifeHfCalculator(BaseCalculator[LifeHfInput]):
    """LIFE-HF risk calculator for established HFrEF.

    Runs three cause-specific linear predictors (CV death, CV death or first
    HFH, and non-CV mortality) and combines them in two 3-month age lifetables
    to age 95, so every reported risk is a competing-risk cumulative incidence.
    Every published horizon (1-10 years and lifetime) of both risk families is
    a measure on every call; the `years` selector moves only the headline
    pointer and names the horizon of the survival-complement family. When the
    caller supplies a `proposed_*` field, the 31-member `_on_proposed_regimen`
    family plus the two benefit measures join the response; otherwise they are
    absent, because "no counterfactual was requested" is not a model gap
    (design §5.4).
    """

    # Task 29 ran the design §16 procedure over `ehag100`. The guideline names
    # LIFE-HF in one place only — `chk_030_01_7dc0a3e4` (Sec 4.3), "Several risk
    # scores have been developed to predict HFH and mortality among ambulatory
    # patients with established HF, including ... the more recent ESC initiated
    # LIFE-HF (HFrEF) and LIFE-Preserved (HFpEF)" — and assigns it no class and no
    # risk strata, so that chunk is both the definition node and the
    # recommendation node, and `bands` stays null because there is no category
    # node to cite.
    guideline = Guideline(
        episode="ehag100",
        definition="chk_030_01_7dc0a3e4",
        recommendation=(
            "chk_030_01_7dc0a3e4 (Sec 4.3 names LIFE-HF and notes these scores "
            "'may be helpful in identifying high-risk patients that may benefit "
            "from closer follow-up'; no recommendation class is assigned)"
        ),
        primary_publication=(
            "Burger PM, Savarese G, Tromp J, et al. Personalized lifetime "
            "prediction of survival and treatment benefit in patients with "
            "heart failure with reduced ejection fraction: The LIFE-HF model. "
            "Eur J Heart Fail 2023;25:1962-1975. doi:10.1002/ejhf.3028. "
            "PMID 37691140."
        ),
    )
    # What a DEFAULT call (years=2, no proposal) declares; the per-call set is
    # resolved by `measures_for`, because four families carry the selected
    # horizon in their key and the proposed family appears only on demand.
    measures = _current_measures(2)
    # `staticmethod` because a function stored on the class is a descriptor: the
    # base's `self.headline(validated)` would bind `self` and pass it first.
    headline = staticmethod(_headline_for)

    @property
    def name(self) -> str:
        return "life_hf"

    @property
    def description(self) -> str:
        return (
            "LIFE-HF estimates the 1-, 2-, 5- or 10-year (default 2) and "
            "lifetime risk of cardiovascular death or first heart failure "
            "hospitalization, and of all-cause death, in patients aged 40-94 "
            "with ESTABLISHED heart failure with reduced ejection fraction "
            "(LVEF <= 40%). It is an ESC model for established HFrEF, not for "
            "primary prevention: use score2_hf or smart2_hf for incident HF, "
            "and life_preserved for HFpEF. Takes 11 inputs: age, sex, NYHA "
            "class, prior HF hospitalization, diabetes, extracardiac vascular "
            "disease, systolic blood pressure, LVEF, NT-proBNP, eGFR and "
            "region (required - the algorithms are region-recalibrated). "
            "Risks are competing-risk adjusted through a 3-month lifetable to "
            "age 95; the result also reports all-cause mortality, the "
            "competing non-CV death risk and the median event-free ages the "
            "paper calls life expectancy. Therapy defaults to the model's "
            "assumed background (ACEi/ARB plus beta-blocker); set "
            "raas_therapy/beta_blocker/add_on_therapies to the patient's real "
            "regimen, and proposed_* to estimate the benefit of starting or "
            "switching treatment. No guideline risk categories exist."
        )

    def get_input_model(self) -> type[LifeHfInput]:
        return LifeHfInput

    def measures_for(self, validated: LifeHfInput) -> tuple[MeasureSpec, ...]:
        """The measures this call emits: 29, plus 31 more when a proposal was given.

        The horizon-keyed families (`hf_hosp_or_death_free_survival_<years>`,
        `overall_survival_<years>`, `competing_non_cv_death_<years>`,
        `cv_death_or_hfh_incidence_<years>`, `absolute_risk_reduction_pct`) name
        the SELECTED horizon, and the whole `_on_proposed_regimen` family exists
        only for a call that asked for the counterfactual.
        """
        specs = _current_measures(validated.years)
        if _has_proposal(validated):
            specs += _proposed_measures(validated.years)
        return specs

    def _compute(self, p: LifeHfInput) -> Computation:
        """Compute both LIFE-HF lifetables and read every declared horizon.

        The arithmetic is untouched by the migration: the same linear
        predictors, the same additive 3-month lifetable, the same
        `hazard_ratio("composite")`, and the same `* 100` the old `pct()`
        helper applied — only its `round(value * 100, 1)` moves to the base,
        which rounds each measure to its declared 1 dp (or 4 dp for the hazard
        ratios) precision.
        """
        current = _Regimen(p.raas_therapy, p.beta_blocker, list(p.add_on_therapies))
        tables = self._lifetables(p, current)
        hosp_free = tables["hospitalization_free"]
        overall = tables["overall_survival"]

        values: dict[str, float | None] = {}
        for years in _HORIZONS:
            values[f"hf_hosp_or_death_risk_{years}y"] = _percent(
                hosp_free.risk_at_year(years)
            )
            values[f"all_cause_death_risk_{years}y"] = _percent(
                overall.risk_at_year(years)
            )
        values["hf_hosp_or_death_risk_lifetime"] = _percent(hosp_free.event_free_risk)
        values["all_cause_death_risk_lifetime"] = _percent(overall.event_free_risk)

        selected = p.years
        values[f"hf_hosp_or_death_free_survival_{selected}y"] = _percent(
            1.0 - hosp_free.risk_at_year(selected)
        )
        values[f"overall_survival_{selected}y"] = _percent(
            1.0 - overall.risk_at_year(selected)
        )
        values[f"competing_non_cv_death_{selected}y"] = _percent(
            hosp_free.non_cv_death_risk_at_year(selected)
        )
        values[f"cv_death_or_hfh_incidence_{selected}y"] = _percent(
            hosp_free.cause_incidence_at_year(selected)
        )
        values["hf_hosp_free_median_age"] = hosp_free.median_event_free_age
        values["all_cause_median_survival_age"] = overall.median_event_free_age
        values["treatment_hazard_ratio"] = current.hazard_ratio("composite")

        proposed = _proposed_regimen(p) if _has_proposal(p) else None
        if proposed is not None:
            proposed_tables = self._lifetables(p, proposed)
            proposed_hosp_free = proposed_tables["hospitalization_free"]
            proposed_overall = proposed_tables["overall_survival"]
            for years in _HORIZONS:
                values[f"hf_hosp_or_death_risk_{years}y{_PROPOSED_SUFFIX}"] = (
                    _percent(proposed_hosp_free.risk_at_year(years))
                )
                values[f"all_cause_death_risk_{years}y{_PROPOSED_SUFFIX}"] = (
                    _percent(proposed_overall.risk_at_year(years))
                )
            values[f"hf_hosp_or_death_risk_lifetime{_PROPOSED_SUFFIX}"] = _percent(
                proposed_hosp_free.event_free_risk
            )
            values[f"all_cause_death_risk_lifetime{_PROPOSED_SUFFIX}"] = _percent(
                proposed_overall.event_free_risk
            )
            values[
                f"hf_hosp_or_death_free_survival_{selected}y{_PROPOSED_SUFFIX}"
            ] = _percent(1.0 - proposed_hosp_free.risk_at_year(selected))
            values[f"overall_survival_{selected}y{_PROPOSED_SUFFIX}"] = _percent(
                1.0 - proposed_overall.risk_at_year(selected)
            )
            values[f"competing_non_cv_death_{selected}y{_PROPOSED_SUFFIX}"] = _percent(
                proposed_hosp_free.non_cv_death_risk_at_year(selected)
            )
            values[f"cv_death_or_hfh_incidence_{selected}y{_PROPOSED_SUFFIX}"] = (
                _percent(proposed_hosp_free.cause_incidence_at_year(selected))
            )
            values[f"hf_hosp_free_median_age{_PROPOSED_SUFFIX}"] = (
                proposed_hosp_free.median_event_free_age
            )
            values[f"all_cause_median_survival_age{_PROPOSED_SUFFIX}"] = (
                proposed_overall.median_event_free_age
            )
            values[f"treatment_hazard_ratio{_PROPOSED_SUFFIX}"] = (
                proposed.hazard_ratio("composite")
            )
            values["absolute_risk_reduction_pct"] = _percent(
                hosp_free.risk_at_year(selected)
                - proposed_hosp_free.risk_at_year(selected)
            )
            values["gained_event_free_years"] = (
                proposed_hosp_free.median_event_free_age
                - hosp_free.median_event_free_age
            )

        audit = LifeHfAudit(
            region=p.region.value,
            raas_therapy=p.raas_therapy.value,
            beta_blocker=p.beta_blocker,
            add_on_therapies=[therapy.value for therapy in p.add_on_therapies],
            proposed_raas_therapy=(
                (p.proposed_raas_therapy or p.raas_therapy).value
                if proposed is not None
                else None
            ),
            proposed_beta_blocker=(
                None
                if proposed is None
                else (
                    p.beta_blocker
                    if p.proposed_beta_blocker is None
                    else p.proposed_beta_blocker
                )
            ),
            proposed_add_on_therapies=(
                [
                    therapy.value
                    for therapy in (
                        p.proposed_add_on_therapies
                        if p.proposed_add_on_therapies is not None
                        else p.add_on_therapies
                    )
                ]
                if proposed is not None
                else None
            ),
            trial_context=p.trial_context,
            clamped_intervals={
                "hospitalization_free": hosp_free.clamped_intervals,
                "overall_survival": overall.clamped_intervals,
            },
        )
        return Computation(
            values=values,
            audit=audit,
            assumptions=self._years_assumptions(p),
            warnings=self._build_warnings(p, current, tables, proposed),
        )

    @staticmethod
    def _years_assumptions(p: LifeHfInput) -> list[Assumption]:
        """Disclose the defaulted `years` selector (design §9.3).

        A record only, never a warning: under design §5.2 a default hides
        nothing — every published horizon is in scores[] whatever `years` says.
        The default does move the headline pointer and name the horizon of the
        survival-complement family, so the caller is owed the record.
        """
        if "years" in p.model_fields_set:
            return []
        return [
            Assumption(
                kind="defaulted_selector",
                field="years",
                value=p.years,
                reason=(
                    "'years' was not supplied, so the headline and the measures "
                    "keyed on the selected horizon use the default 2-year "
                    "horizon; every published horizon is reported in scores[] "
                    "regardless."
                ),
            )
        ]

    def _lifetables(
        self, p: LifeHfInput, regimen: _Regimen
    ) -> dict[str, _Lifetable]:
        """Run both lifetables for one therapy state."""
        predictors = _linear_predictors(p, regimen)
        cv_death_lp, non_cv_os_lp = predictors["overall_survival"]
        composite_lp, non_cv_hfh_lp = predictors["hospitalization_free"]
        return {
            "overall_survival": _run_lifetable(
                p.age, cv_death_lp, non_cv_os_lp,
                _BASELINE_3M_SURVIVAL_CV_DEATH, _BASELINE_3M_SURVIVAL_NON_CV_DEATH,
            ),
            "hospitalization_free": _run_lifetable(
                p.age, composite_lp, non_cv_hfh_lp,
                _BASELINE_3M_SURVIVAL_CV_DEATH_OR_HFH, _BASELINE_3M_SURVIVAL_NON_CV_DEATH,
            ),
        }

    def _build_warnings(
        self,
        p: LifeHfInput,
        current: _Regimen,
        tables: dict[str, _Lifetable],
        proposed: _Regimen | None,
    ) -> list[Warning]:
        """Non-blocking notes about the prediction (never exceptions)."""
        warnings: list[Warning] = []
        hosp_free = tables["hospitalization_free"]
        overall = tables["overall_survival"]

        if p.lvef > 35:
            warnings.append(
                Warning(
                    code="extrapolated_predictor",
                    message=(
                        f"LVEF {p.lvef:g}%: in the composite function the published "
                        "hazard falls as LVEF rises above ~17%, so a higher ejection "
                        "fraction estimates LESS hospitalization or CV death risk. The "
                        "2026 ESC HF guideline also flags LVEF >40%-49% as unvalidated "
                        "for the ESC HF scores."
                    ),
                )
            )
        if p.ntprobnp > _NT_PROBNP_HAZARD_TURNOVER:
            warnings.append(
                Warning(
                    code="extrapolated_predictor",
                    message=(
                        f"NT-proBNP {p.ntprobnp:g} pg/mL is above the point (~9600 "
                        "pg/mL) where the non-CV mortality hazard turns over. The "
                        "paper winsorized predictors at derivation-cohort percentiles "
                        "it does not publish, so treat very high values as extrapolated."
                    ),
                )
            )
        if p.egfr < 30:
            warnings.append(
                Warning(
                    code="extrapolated_predictor",
                    message=(
                        f"eGFR {p.egfr:g} mL/min/1.73 m2: LIFE-HF was derived with "
                        "MDRD estimates and validated in patients with far fewer on "
                        "kidney-failure-range values; treat this as extrapolated."
                    ),
                )
            )
        if p.region is Region.NORTH_AMERICA:
            warnings.append(
                Warning(
                    code="external_validation_gap",
                    message=(
                        "North America: the paper's own CV-death recalibration there "
                        "rests on too few events (it advises Western Europe's ratio, "
                        "which is the same 1.42). The independent GUIDE-IT validation "
                        "(2026) found the core model UNDERPREDICTS 1-year risk in a "
                        "contemporary North American cohort (observed/expected 1.28 "
                        "for death, 1.40 for the composite)."
                    ),
                )
            )
        if p.trial_context:
            warnings.append(
                Warning(
                    code="trial_population_estimate",
                    message=(
                        "trial_context=True: the SwedeHF real-world recalibration "
                        "terms are NOT applied, so this is the trial-population "
                        "estimate. Table S14 labels them 'add when making real-world "
                        "(i.e. outside-of-trial) estimates in clinical practice'."
                    ),
                )
            )
        if not (
            p.raas_therapy is RaasTherapy.ACEI_OR_ARB
            and p.beta_blocker
            and not p.add_on_therapies
        ):
            warnings.append(
                Warning(
                    code="regimen_adjustment_applied",
                    message=(
                        f"Therapy state adjusted: RAAS={p.raas_therapy.value}, "
                        f"beta-blocker={str(p.beta_blocker).lower()}, add-ons="
                        f"{[t.value for t in p.add_on_therapies]}. "
                        "The model's baseline hazard assumes an ACEi/ARB and a "
                        "beta-blocker, so missing background therapy RAISES predicted "
                        f"risk (net hazard ratio {current.hazard_ratio('composite'):.3f} "
                        "on the composite outcome)."
                    ),
                )
            )
        if hosp_free.clamped_intervals:
            warnings.append(
                Warning(
                    code="lifetable_interval_clamped",
                    message=(
                        "Predicted risk is very high: at least one 3-month interval "
                        "had no event-free survival left, so longer horizons return the "
                        "same value."
                    ),
                )
            )
        if hosp_free.median_event_free_censored:
            warnings.append(
                Warning(
                    code="median_age_censored",
                    message=(
                        "HF hospitalization-free survival stays above 50% to age 95, so "
                        "the median event-free age is reported as the model's age "
                        "ceiling (95.0)."
                    ),
                )
            )
        if overall.median_event_free_censored:
            warnings.append(
                Warning(
                    code="median_age_censored",
                    message=(
                        "Overall survival stays above 50% to age 95, so the median "
                        "survival age is reported as the model's age ceiling (95.0)."
                    ),
                )
            )
        if hosp_free.risk_at_year(10) is None:
            warnings.append(
                Warning(
                    code="value_not_available",
                    message=(
                        f"No 10-year estimate: age {p.age} plus 10 years exceeds the "
                        "model's age ceiling of 95. The _lifetime measures are the "
                        "risk up to age 95."
                    ),
                )
            )
        if proposed is not None:
            warnings.append(
                Warning(
                    code="counterfactual_method",
                    message=(
                        "The _on_proposed_regimen measures apply Table S7 trial hazard "
                        "ratios to the cardiovascular functions only (non-CV death is "
                        "assumed unaffected), and never to therapy the patient already "
                        "takes. An ARNI proposal models SWITCHING from an ACEi/ARB "
                        "(PARADIGM-HF vs enalapril, HR 0.80); for a patient on no RAAS "
                        "therapy the equivalent factor is the putative-placebo HR "
                        "divided by the ACEi/ARB HR, which is the same 0.80."
                    ),
                )
            )
            warnings.append(
                Warning(
                    code="counterfactual_method",
                    message=(
                        "Table S7 hazard ratios are illustrative, drawn from trials "
                        "with additional eligibility criteria, and should be checked "
                        "against the latest evidence before use."
                    ),
                )
            )
        warnings.append(
            Warning(
                code="do_not_sum_with_score2_cvd",
                message=(
                    "Do not sum these risks with score2_hf, smart2_hf, SCORE2 or "
                    "SMART2 estimates: they are separate equations over overlapping "
                    "outcomes in patients who already have heart failure."
                ),
            )
        )
        return warnings
