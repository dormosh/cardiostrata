"""ESC/ERS three-strata baseline risk model for pulmonary arterial hypertension (PAH).

Predicts estimated 1-year mortality in treatment-naive patients with WHO Group 1
pulmonary arterial hypertension (risk assessment at diagnosis / baseline).

Source of the variable table and all cut-offs:
    2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary
    hypertension, Table 16 - "Comprehensive risk assessment in pulmonary
    arterial hypertension (three-strata model)" (corpus node `tbl_ehac237-T16`).

Source of the scoring methodology (1 = low, 2 = intermediate, 3 = high point
value per variable, mean of graded variables, bands 1 to <1.5 / 1.5 to <2.5 /
2.5 to 3): the Swedish PAH Registry (SPAHR) adaptation of Table 16
(Duner et al., Lancet Respir Med 2018; Spriet et al., 2019), as operationalised
by the 2022 ESC/ERS baseline risk calculator.

Guideline context (2022 ESC/ERS, Sec 6.2.7):
    "For risk stratification at diagnosis, use of the three-strata model is
    recommended taking into account as many factors as possible (Table 16),
    with a strong emphasis on disease type, WHO-FC, 6MWD, BNP/NT-proBNP, and
    haemodynamics."

Use this calculator at BASELINE (at diagnosis). For follow-up assessment on
PAH-targeted therapy the guidelines recommend the simplified four-strata tool
(Table 18), which is a separate calculator.
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum
from typing import Annotated, Any, Optional

from pydantic import BaseModel, BeforeValidator, Field, model_validator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    IgnoredField,
)
from cardioriskmcp.core.declaration import (
    Band,
    BandLadder,
    MeasureSpec,
)
from cardioriskmcp.core.envelope import Action, Guideline, Warning
from cardioriskmcp.core.resolution import resolve_band


# ── Enums ────────────────────────────────────────────────────────────────────

class StratumGrade(StrEnum):
    """Risk grade of a single Table 16 variable.

    LOW = 1 point, INTERMEDIATE = 2 points, HIGH = 3 points.
    """

    LOW = "low"
    INTERMEDIATE = "intermediate"
    HIGH = "high"


class PericardialEffusion(StrEnum):
    """Pericardial effusion extent on echocardiography (Table 16, echocardiography row)."""

    NONE = "none"
    MINIMAL = "minimal"
    MODERATE_LARGE = "moderate_large"


_GRADE_POINTS: dict[StratumGrade, int] = {
    StratumGrade.LOW: 1,
    StratumGrade.INTERMEDIATE: 2,
    StratumGrade.HIGH: 3,
}

# Canonical variable keys, in Table 16 order. Used as keys of
# PahRisk3StrataAudit.variable_grades.
VARIABLE_KEYS: tuple[str, ...] = (
    "signs_of_right_hf",
    "progression_of_symptoms",
    "syncope",
    "who_functional_class",
    "six_minute_walk_distance",
    "cpet",
    "biomarkers",
    "echocardiography",
    "cmri",
    "haemodynamics",
)

# The three variables the guidelines single out as the strongest prognostic
# predictors (2022 ESC/ERS Sec 6.2.7 / Table 18).
KEY_VARIABLES: tuple[str, ...] = (
    "who_functional_class",
    "six_minute_walk_distance",
    "biomarkers",
)

# The reference ESC/ERS baseline calculator requires at least 3 variables to be
# graded before it produces a mean score.
MIN_GRADED_VARIABLES = 3

# Estimated 1-year mortality per stratum (2022 ESC/ERS Table 16 column headers).
_MORTALITY_BY_LEVEL: dict[str, str] = {
    "low": "<5",
    "intermediate": "5-20",
    "high": ">20",
}


# ── Normalizers ──────────────────────────────────────────────────────────────

def _normalize_stratum_grade(v: Any) -> StratumGrade:
    """Normalize a grade: case-insensitive, accepts common synonyms and point values."""
    if isinstance(v, StratumGrade):
        return v
    if isinstance(v, bool):
        raise ValueError("Invalid grade. Must be 'low', 'intermediate' or 'high'")
    if isinstance(v, (int, float)) and float(v).is_integer():
        v = str(int(v))
    if isinstance(v, str):
        key = v.strip().lower().replace(" ", "_").replace("-", "_")
        aliases = {
            "low": StratumGrade.LOW,
            "low_risk": StratumGrade.LOW,
            "1": StratumGrade.LOW,
            "intermediate": StratumGrade.INTERMEDIATE,
            "intermediate_risk": StratumGrade.INTERMEDIATE,
            "interm": StratumGrade.INTERMEDIATE,
            "int": StratumGrade.INTERMEDIATE,
            "2": StratumGrade.INTERMEDIATE,
            "high": StratumGrade.HIGH,
            "high_risk": StratumGrade.HIGH,
            "3": StratumGrade.HIGH,
        }
        if key in aliases:
            return aliases[key]
    raise ValueError(
        f"Invalid grade '{v}'. Must be one of: low, intermediate, high"
    )


def _normalize_pericardial_effusion(v: Any) -> PericardialEffusion:
    """Normalize pericardial effusion extent: case-insensitive, accepts synonyms."""
    if isinstance(v, PericardialEffusion):
        return v
    if isinstance(v, str):
        key = v.strip().lower().replace(" ", "_").replace("-", "_")
        aliases = {
            "none": PericardialEffusion.NONE,
            "no": PericardialEffusion.NONE,
            "absent": PericardialEffusion.NONE,
            "minimal": PericardialEffusion.MINIMAL,
            "small": PericardialEffusion.MINIMAL,
            "moderate": PericardialEffusion.MODERATE_LARGE,
            "large": PericardialEffusion.MODERATE_LARGE,
            "moderate_large": PericardialEffusion.MODERATE_LARGE,
            "moderate_or_large": PericardialEffusion.MODERATE_LARGE,
        }
        if key in aliases:
            return aliases[key]
    raise ValueError(
        f"Invalid pericardial effusion '{v}'. "
        "Must be one of: none, minimal, moderate_large"
    )


# ── Single-measurement graders (Table 16 cut-offs) ───────────────────────────
#
# Boundary convention, taken from the wording of Table 16: where the guideline
# writes ">X" for low risk and "X-Y" for intermediate risk, the boundary value
# belongs to the INTERMEDIATE column; likewise "<X" for high risk vs "X-Y".

def _grade_six_minute_walk(distance_m: float) -> StratumGrade:
    """6MWD: >440 m low, 165-440 m intermediate, <165 m high."""
    if distance_m > 440:
        return StratumGrade.LOW
    if distance_m < 165:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_bnp(bnp_ng_l: float) -> StratumGrade:
    """BNP: <50 ng/L low, 50-800 intermediate, >800 high (2022 cut-offs)."""
    if bnp_ng_l < 50:
        return StratumGrade.LOW
    if bnp_ng_l > 800:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_nt_probnp(nt_probnp_ng_l: float) -> StratumGrade:
    """NT-proBNP: <300 ng/L low, 300-1100 intermediate, >1100 high (2022 cut-offs)."""
    if nt_probnp_ng_l < 300:
        return StratumGrade.LOW
    if nt_probnp_ng_l > 1100:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_who_fc(who_fc: int) -> StratumGrade:
    """WHO functional class: I/II low, III intermediate, IV high."""
    if who_fc in (1, 2):
        return StratumGrade.LOW
    if who_fc == 3:
        return StratumGrade.INTERMEDIATE
    return StratumGrade.HIGH


def _grade_peak_vo2(peak_vo2_ml_kg_min: float) -> StratumGrade:
    """CPET peak VO2: >15 mL/min/kg low, 11-15 intermediate, <11 high."""
    if peak_vo2_ml_kg_min > 15:
        return StratumGrade.LOW
    if peak_vo2_ml_kg_min < 11:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_peak_vo2_pct(peak_vo2_pct_predicted: float) -> StratumGrade:
    """CPET peak VO2 percent predicted: >65% low, 35-65% intermediate, <35% high."""
    if peak_vo2_pct_predicted > 65:
        return StratumGrade.LOW
    if peak_vo2_pct_predicted < 35:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_ve_vco2_slope(slope: float) -> StratumGrade:
    """CPET VE/VCO2 slope: <36 low, 36-44 intermediate, >44 high."""
    if slope < 36:
        return StratumGrade.LOW
    if slope > 44:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_ra_area(ra_area_cm2: float) -> StratumGrade:
    """Echo RA area: <18 cm2 low, 18-26 intermediate, >26 high."""
    if ra_area_cm2 < 18:
        return StratumGrade.LOW
    if ra_area_cm2 > 26:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_tapse_over_spap(ratio: float) -> StratumGrade:
    """Echo TAPSE/sPAP: >0.32 mm/mmHg low, 0.19-0.32 intermediate, <0.19 high."""
    if ratio > 0.32:
        return StratumGrade.LOW
    if ratio < 0.19:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_pericardial_effusion(effusion: PericardialEffusion) -> StratumGrade:
    """Echo pericardial effusion: none low, minimal intermediate, moderate/large high."""
    if effusion == PericardialEffusion.NONE:
        return StratumGrade.LOW
    if effusion == PericardialEffusion.MINIMAL:
        return StratumGrade.INTERMEDIATE
    return StratumGrade.HIGH


def _grade_cmri_rvef(rvef_pct: float) -> StratumGrade:
    """cMRI RVEF: >54% low, 37-54% intermediate, <37% high."""
    if rvef_pct > 54:
        return StratumGrade.LOW
    if rvef_pct < 37:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_cmri_svi(svi_ml_m2: float) -> StratumGrade:
    """cMRI stroke volume index: >40 low, 26-40 intermediate, <26 high.

    Note: different cut-offs from the catheter SVI used in the haemodynamics row.
    """
    if svi_ml_m2 > 40:
        return StratumGrade.LOW
    if svi_ml_m2 < 26:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_cmri_rvesvi(rvesvi_ml_m2: float) -> StratumGrade:
    """cMRI RV end-systolic volume index: <42 low, 42-54 intermediate, >54 high."""
    if rvesvi_ml_m2 < 42:
        return StratumGrade.LOW
    if rvesvi_ml_m2 > 54:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_rap(rap_mmhg: float) -> StratumGrade:
    """RAP: <8 mmHg low, 8-14 intermediate, >14 high."""
    if rap_mmhg < 8:
        return StratumGrade.LOW
    if rap_mmhg > 14:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_cardiac_index(ci_l_min_m2: float) -> StratumGrade:
    """Cardiac index: >=2.5 low, 2.0-2.4 intermediate, <2.0 high.

    Table 16 leaves values strictly between 2.4 and 2.5 unclassified; they are
    treated as intermediate, a stated convention of this module and not a printed
    band. `bands` says the same in the payload.
    """
    if ci_l_min_m2 >= 2.5:
        return StratumGrade.LOW
    if ci_l_min_m2 < 2.0:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_cath_svi(svi_ml_m2: float) -> StratumGrade:
    """Catheter stroke volume index: >38 low, 31-38 intermediate, <31 high.

    Note: different cut-offs from the cMRI SVI used in the cMRI row.
    """
    if svi_ml_m2 > 38:
        return StratumGrade.LOW
    if svi_ml_m2 < 31:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


def _grade_svo2(svo2_pct: float) -> StratumGrade:
    """Mixed venous oxygen saturation: >65% low, 60-65% intermediate, <60% high."""
    if svo2_pct > 65:
        return StratumGrade.LOW
    if svo2_pct < 60:
        return StratumGrade.HIGH
    return StratumGrade.INTERMEDIATE


# ── Composite rows ───────────────────────────────────────────────────────────

def _combine_sub_grades(sub_grades: dict[str, StratumGrade]) -> Optional[StratumGrade]:
    """Combine the sub-criteria of one composite Table 16 row into a single grade.

    Table 16 lists several sub-criteria per row (e.g. RA area, TAPSE/sPAP and
    pericardial effusion for echocardiography) and leaves disagreements to
    "a clinician's best judgment". Implementation convention: average the
    available sub-criteria point values and round half-up (ties to the worse
    grade). A clinician can always override the row with its `*_grade` field.

    Returns None when no sub-criterion is available.
    """
    if not sub_grades:
        return None
    points = [_GRADE_POINTS[g] for g in sub_grades.values()]
    total = sum(points)
    n = len(points)
    # Integer round-half-up of total / n, avoiding float error.
    combined = (2 * total + n) // (2 * n)
    return {1: StratumGrade.LOW, 2: StratumGrade.INTERMEDIATE, 3: StratumGrade.HIGH}[combined]


@dataclass(frozen=True)
class _VariableGrades:
    """Resolved grading of one Table 16 variable.

    Attributes:
        supplied: grade stated by the caller (clinician judgment).
        derived: grade computed from supplied measurements (None if no measurement).
        sub_grades: per-sub-criterion grades for composite rows (empty otherwise).
        strict: True when the derived grade follows from unambiguous single
            cut-offs (WHO-FC, 6MWD, BNP/NT-proBNP), so a stated grade that
            contradicts it is a caller error. False for composite rows, where
            the derived grade is our averaging convention and an explicit
            `*_grade` is a legitimate clinician override.
        note: per-variable explanation of a grading decision. The one this model
            raises names a measurement that was ignored, and `_compute` carries it
            to the base as an `IgnoredField` reason — the single source for both the
            `ignored` ledger row and the `predictor_ignored` warning (design §5).
    """

    supplied: Optional[StratumGrade] = None
    derived: Optional[StratumGrade] = None
    sub_grades: Optional[dict[str, StratumGrade]] = None
    strict: bool = True
    note: Optional[str] = None

    @property
    def effective(self) -> Optional[StratumGrade]:
        """Grade actually used: the supplied grade wins over the derived one."""
        if self.supplied is not None:
            return self.supplied
        return self.derived


# ── Input model ──────────────────────────────────────────────────────────────

GradeField = Annotated[StratumGrade, BeforeValidator(_normalize_stratum_grade)]


class PahRisk3StrataInput(CalculatorInput):
    """Input model for the ESC/ERS three-strata baseline PAH risk model.

    Every Table 16 variable is optional. Each variable can be supplied either as
    a grade (`*_grade`, clinician judgment) or - where Table 16 gives unambiguous
    cut-offs - as raw measurements, from which the grade is derived. Supplying
    both is allowed only when they agree. At least 3 variables must be graded.
    """

    # 1. Clinical observations (no measurable form in Table 16)
    signs_of_right_hf_grade: Optional[GradeField] = Field(
        None,
        title="Clinical signs of right heart failure",
        description=(
            "Clinical signs of right heart failure. Table 16 lists 'absent' for BOTH "
            "low and intermediate risk, and 'present' for high risk, so choose 'low' "
            "or 'intermediate' by clinical judgment when signs are absent. "
            "Values: low, intermediate, high."
        ),
    )
    progression_of_symptoms_grade: Optional[GradeField] = Field(
        None,
        title="Progression of symptoms",
        description=(
            "Progression of symptoms and clinical manifestations. "
            "low = no progression, intermediate = slow progression, high = rapid progression. "
            "Values: low, intermediate, high."
        ),
    )
    syncope_grade: Optional[GradeField] = Field(
        None,
        title="Syncope",
        description=(
            "Syncope. low = none, intermediate = occasional syncope during heavy exercise "
            "or occasional orthostatic syncope in a stable patient, "
            "high = repeated syncope even with little or regular physical activity. "
            "Values: low, intermediate, high."
        ),
    )

    # 2. Functional / exercise variables
    who_functional_class: Optional[int] = Field(
        None, ge=1, le=4,
        title="WHO functional class",
        description=(
            "WHO functional class as a number (1, 2, 3 or 4). "
            "Graded automatically: I or II = low, III = intermediate, IV = high."
        ),
    )
    who_functional_class_grade: Optional[GradeField] = Field(
        None,
        title="WHO functional class grade override",
        description=(
            "Optional grade override for WHO-FC. Must agree with who_functional_class "
            "if both are given. Values: low, intermediate, high."
        ),
    )
    six_minute_walk_distance_m: Optional[int] = Field(
        None, ge=0, le=1000,
        title="6-minute walk distance",
        description=(
            "6-minute walk distance in metres. Graded strictly by value: "
            ">440 m = low, 165-440 m = intermediate, <165 m = high. "
            "There is no grade override for this variable."
        ),
        json_schema_extra={"units": "metres"},
    )

    # 3. Cardiopulmonary exercise testing (composite)
    peak_vo2_ml_kg_min: Optional[float] = Field(
        None, ge=1, le=50,
        title="CPET peak VO2",
        description=(
            "CPET peak VO2 in mL/min/kg. Graded automatically: "
            ">15 = low, 11-15 = intermediate, <11 = high."
        ),
        json_schema_extra={"units": "mL/min/kg"},
    )
    peak_vo2_pct_predicted: Optional[float] = Field(
        None, ge=5, le=150,
        title="CPET peak VO2 percent predicted",
        description=(
            "CPET peak VO2 as percent predicted. Used only when peak_vo2_ml_kg_min is "
            "absent: Table 16 lists peak VO2 as one criterion written two ways. "
            "Graded automatically: >65% = low, 35-65% = intermediate, <35% = high."
        ),
        json_schema_extra={"units": "percent"},
    )
    ve_vco2_slope: Optional[float] = Field(
        None, ge=5, le=100,
        title="CPET VE/VCO2 slope",
        description=(
            "CPET VE/VCO2 slope. Graded automatically: "
            "<36 = low, 36-44 = intermediate, >44 = high."
        ),
    )
    cpet_grade: Optional[GradeField] = Field(
        None,
        title="CPET grade override",
        description=(
            "Optional grade override for the whole CPET row when its sub-criteria "
            "disagree and clinical judgment decides. Values: low, intermediate, high."
        ),
    )

    # 4. Biomarkers
    bnp_ng_l: Optional[float] = Field(
        None, ge=0, le=5000,
        title="BNP",
        description=(
            "BNP in ng/L (numerically identical to pg/mL). Graded automatically: "
            "<50 = low, 50-800 = intermediate, >800 = high. "
            "Mutually exclusive with nt_probnp_ng_l."
        ),
        json_schema_extra={"units": "ng/L"},
    )
    nt_probnp_ng_l: Optional[float] = Field(
        None, ge=0, le=50000,
        title="NT-proBNP",
        description=(
            "NT-proBNP in ng/L (numerically identical to pg/mL). Graded automatically: "
            "<300 = low, 300-1100 = intermediate, >1100 = high. "
            "Mutually exclusive with bnp_ng_l."
        ),
        json_schema_extra={"units": "ng/L"},
    )
    biomarkers_grade: Optional[GradeField] = Field(
        None,
        title="Biomarker grade override",
        description=(
            "Optional grade override for the biomarker row. Must agree with "
            "bnp_ng_l / nt_probnp_ng_l if both are given. Values: low, intermediate, high."
        ),
    )

    # 5. Echocardiography (composite)
    echo_ra_area_cm2: Optional[float] = Field(
        None, ge=5, le=100,
        title="Right atrial area",
        description=(
            "Right atrial area in cm2. Graded automatically: "
            "<18 = low, 18-26 = intermediate, >26 = high."
        ),
        json_schema_extra={"units": "cm2"},
    )
    echo_tapse_over_spap_mm_mmhg: Optional[float] = Field(
        None, ge=0, le=5,
        title="TAPSE/sPAP ratio",
        description=(
            "TAPSE/sPAP ratio in mm/mmHg. Graded automatically: "
            ">0.32 = low, 0.19-0.32 = intermediate, <0.19 = high."
        ),
        json_schema_extra={"units": "mm/mmHg"},
    )
    echo_pericardial_effusion: Optional[Annotated[PericardialEffusion, BeforeValidator(_normalize_pericardial_effusion)]] = Field(
        None,
        title="Pericardial effusion",
        description=(
            "Pericardial effusion on echocardiography. "
            "Values: none (low), minimal (intermediate), moderate_large (high). "
            "Accepts 'none', 'no', 'absent', 'minimal', 'small', 'moderate', 'large', "
            "'moderate_large' (case-insensitive)."
        ),
    )
    echocardiography_grade: Optional[GradeField] = Field(
        None,
        title="Echocardiography grade override",
        description=(
            "Optional grade override for the whole echocardiography row when its "
            "sub-criteria disagree and clinical judgment decides. Values: low, intermediate, high."
        ),
    )

    # 6. Cardiac MRI (composite)
    cmri_rvef_pct: Optional[float] = Field(
        None, ge=0, le=80,
        title="cMRI right ventricular ejection fraction",
        description=(
            "cMRI right ventricular ejection fraction in %. Graded automatically: "
            ">54 = low, 37-54 = intermediate, <37 = high."
        ),
        json_schema_extra={"units": "percent"},
    )
    cmri_svi_ml_m2: Optional[float] = Field(
        None, ge=1, le=200,
        title="cMRI stroke volume index",
        description=(
            "cMRI stroke volume index in mL/m2. Graded automatically: "
            ">40 = low, 26-40 = intermediate, <26 = high. "
            "Different cut-offs from catheter SVI (cath_svi_ml_m2)."
        ),
        json_schema_extra={"units": "mL/m2"},
    )
    cmri_rvesvi_ml_m2: Optional[float] = Field(
        None, ge=1, le=200,
        title="cMRI right ventricular end-systolic volume index",
        description=(
            "cMRI right ventricular end-systolic volume index in mL/m2. "
            "Graded automatically: <42 = low, 42-54 = intermediate, >54 = high."
        ),
        json_schema_extra={"units": "mL/m2"},
    )
    cmri_grade: Optional[GradeField] = Field(
        None,
        title="cMRI grade override",
        description=(
            "Optional grade override for the whole cMRI row when its sub-criteria "
            "disagree and clinical judgment decides. Values: low, intermediate, high."
        ),
    )

    # 7. Haemodynamics (composite, right heart catheterization)
    rap_mmhg: Optional[float] = Field(
        None, ge=0, le=60,
        title="Right atrial pressure",
        description=(
            "Right atrial pressure in mmHg. Graded automatically: "
            "<8 = low, 8-14 = intermediate, >14 = high."
        ),
        json_schema_extra={"units": "mmHg"},
    )
    cardiac_index_l_min_m2: Optional[float] = Field(
        None, ge=0.5, le=10,
        title="Cardiac index",
        description=(
            "Cardiac index in L/min/m2. Graded automatically: "
            ">=2.5 = low, 2.0-2.4 = intermediate, <2.0 = high."
        ),
        json_schema_extra={"units": "L/min/m2"},
    )
    cath_svi_ml_m2: Optional[float] = Field(
        None, ge=1, le=200,
        title="Catheter stroke volume index",
        description=(
            "Catheter stroke volume index in mL/m2. Graded automatically: "
            ">38 = low, 31-38 = intermediate, <31 = high. "
            "Different cut-offs from cMRI SVI (cmri_svi_ml_m2)."
        ),
        json_schema_extra={"units": "mL/m2"},
    )
    svo2_pct: Optional[float] = Field(
        None, ge=20, le=100,
        title="Mixed venous oxygen saturation",
        description=(
            "Mixed venous oxygen saturation in %. Graded automatically: "
            ">65 = low, 60-65 = intermediate, <60 = high."
        ),
        json_schema_extra={"units": "percent"},
    )
    haemodynamics_grade: Optional[GradeField] = Field(
        None,
        title="Haemodynamics grade override",
        description=(
            "Optional grade override for the whole haemodynamics row when its "
            "sub-criteria disagree and clinical judgment decides. Values: low, intermediate, high."
        ),
    )

    # ── Derived grading ──────────────────────────────────────────────────────

    def resolved_grades(self) -> dict[str, _VariableGrades]:
        """Resolve every Table 16 variable to supplied / derived / effective grades."""
        return {
            "signs_of_right_hf": _VariableGrades(
                supplied=self.signs_of_right_hf_grade,
            ),
            "progression_of_symptoms": _VariableGrades(
                supplied=self.progression_of_symptoms_grade,
            ),
            "syncope": _VariableGrades(
                supplied=self.syncope_grade,
            ),
            "who_functional_class": _VariableGrades(
                supplied=self.who_functional_class_grade,
                derived=(
                    _grade_who_fc(self.who_functional_class)
                    if self.who_functional_class is not None else None
                ),
            ),
            "six_minute_walk_distance": _VariableGrades(
                derived=(
                    _grade_six_minute_walk(self.six_minute_walk_distance_m)
                    if self.six_minute_walk_distance_m is not None else None
                ),
            ),
            "cpet": self._resolve_cpet(),
            "biomarkers": self._resolve_biomarkers(),
            "echocardiography": self._resolve_echo(),
            "cmri": self._resolve_cmri(),
            "haemodynamics": self._resolve_haemodynamics(),
        }

    def _resolve_cpet(self) -> _VariableGrades:
        subs: dict[str, StratumGrade] = {}
        note: Optional[str] = None
        # Table 16 lists peak VO2 as ONE criterion written two ways
        # ("Peak VO2 >15 mL/min/kg (>65% pred.)"), so the two fields must not be
        # averaged as separate sub-criteria. The absolute value takes precedence;
        # percent predicted is used only when the absolute value is absent.
        if self.peak_vo2_ml_kg_min is not None:
            absolute = _grade_peak_vo2(self.peak_vo2_ml_kg_min)
            subs["peak_vo2"] = absolute
            if self.peak_vo2_pct_predicted is not None and self.cpet_grade is None:
                percent = _grade_peak_vo2_pct(self.peak_vo2_pct_predicted)
                # The note is an `IgnoredField` reason, so it fires whenever the
                # percent-predicted value is superseded — not only when the two
                # grades disagree. A discarded input is disclosed (design §5), and
                # the note states both grades, which is the useful fact either way.
                # When `cpet_grade` overrides the whole row, `_COMPOSITE_OVERRIDES`
                # names `peak_vo2_pct_predicted` as one of the row's discarded
                # measurements, and a field is named by exactly one entry per call
                # (the base emits one warning per entry), so the note stays silent.
                note = (
                    "peak_vo2_pct_predicted was ignored: peak VO2 is a single Table 16 "
                    f"criterion and peak_vo2_ml_kg_min takes precedence "
                    f"(absolute -> '{absolute}', percent predicted -> '{percent}')."
                )
        elif self.peak_vo2_pct_predicted is not None:
            subs["peak_vo2"] = _grade_peak_vo2_pct(self.peak_vo2_pct_predicted)
        if self.ve_vco2_slope is not None:
            subs["ve_vco2_slope"] = _grade_ve_vco2_slope(self.ve_vco2_slope)
        return _VariableGrades(
            supplied=self.cpet_grade,
            derived=_combine_sub_grades(subs),
            sub_grades=subs or None,
            strict=False,
            note=note,
        )

    def _resolve_biomarkers(self) -> _VariableGrades:
        subs: dict[str, StratumGrade] = {}
        if self.bnp_ng_l is not None:
            subs["bnp_ng_l"] = _grade_bnp(self.bnp_ng_l)
        if self.nt_probnp_ng_l is not None:
            subs["nt_probnp_ng_l"] = _grade_nt_probnp(self.nt_probnp_ng_l)
        return _VariableGrades(
            supplied=self.biomarkers_grade,
            derived=_combine_sub_grades(subs),
            sub_grades=subs or None,
        )

    def _resolve_echo(self) -> _VariableGrades:
        subs: dict[str, StratumGrade] = {}
        if self.echo_ra_area_cm2 is not None:
            subs["echo_ra_area_cm2"] = _grade_ra_area(self.echo_ra_area_cm2)
        if self.echo_tapse_over_spap_mm_mmhg is not None:
            subs["echo_tapse_over_spap_mm_mmhg"] = _grade_tapse_over_spap(self.echo_tapse_over_spap_mm_mmhg)
        if self.echo_pericardial_effusion is not None:
            subs["echo_pericardial_effusion"] = _grade_pericardial_effusion(self.echo_pericardial_effusion)
        return _VariableGrades(
            supplied=self.echocardiography_grade,
            derived=_combine_sub_grades(subs),
            sub_grades=subs or None,
            strict=False,
        )

    def _resolve_cmri(self) -> _VariableGrades:
        subs: dict[str, StratumGrade] = {}
        if self.cmri_rvef_pct is not None:
            subs["cmri_rvef_pct"] = _grade_cmri_rvef(self.cmri_rvef_pct)
        if self.cmri_svi_ml_m2 is not None:
            subs["cmri_svi_ml_m2"] = _grade_cmri_svi(self.cmri_svi_ml_m2)
        if self.cmri_rvesvi_ml_m2 is not None:
            subs["cmri_rvesvi_ml_m2"] = _grade_cmri_rvesvi(self.cmri_rvesvi_ml_m2)
        return _VariableGrades(
            supplied=self.cmri_grade,
            derived=_combine_sub_grades(subs),
            sub_grades=subs or None,
            strict=False,
        )

    def _resolve_haemodynamics(self) -> _VariableGrades:
        subs: dict[str, StratumGrade] = {}
        if self.rap_mmhg is not None:
            subs["rap_mmhg"] = _grade_rap(self.rap_mmhg)
        if self.cardiac_index_l_min_m2 is not None:
            subs["cardiac_index_l_min_m2"] = _grade_cardiac_index(self.cardiac_index_l_min_m2)
        if self.cath_svi_ml_m2 is not None:
            subs["cath_svi_ml_m2"] = _grade_cath_svi(self.cath_svi_ml_m2)
        if self.svo2_pct is not None:
            subs["svo2_pct"] = _grade_svo2(self.svo2_pct)
        return _VariableGrades(
            supplied=self.haemodynamics_grade,
            derived=_combine_sub_grades(subs),
            sub_grades=subs or None,
            strict=False,
        )

    # ── Validation ───────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def check_bnp_nt_probnp_mutual_exclusivity(self) -> "PahRisk3StrataInput":
        """Ensure at most one of bnp_ng_l or nt_probnp_ng_l is provided."""
        if self.bnp_ng_l is not None and self.nt_probnp_ng_l is not None:
            raise ValueError(
                "Only one of bnp_ng_l or nt_probnp_ng_l may be provided, not both"
            )
        return self

    @model_validator(mode="after")
    def check_grade_measurement_conflicts(self) -> "PahRisk3StrataInput":
        """Reject a stated grade that contradicts an unambiguous measurement.

        Applies to the single-criterion variables (WHO-FC, 6MWD, BNP/NT-proBNP),
        where Table 16 gives one cut-off set and a silent disagreement between a
        stated grade and the supplied measurement would be unsafe. Composite rows
        (CPET, echocardiography, cMRI, haemodynamics) accept an explicit
        `*_grade` as a clinician override of our averaging convention.
        """
        conflicts = []
        for key, resolved in self.resolved_grades().items():
            if (
                resolved.strict
                and resolved.supplied is not None
                and resolved.derived is not None
                and resolved.supplied != resolved.derived
            ):
                conflicts.append(
                    f"{key}: stated grade '{resolved.supplied}' conflicts with grade "
                    f"'{resolved.derived}' derived from the supplied measurements"
                )
        if conflicts:
            raise ValueError("; ".join(conflicts))
        return self

    @model_validator(mode="after")
    def check_minimum_graded_variables(self) -> "PahRisk3StrataInput":
        """Require at least MIN_GRADED_VARIABLES graded Table 16 variables."""
        graded = sum(1 for r in self.resolved_grades().values() if r.effective is not None)
        if graded < MIN_GRADED_VARIABLES:
            raise ValueError(
                f"At least {MIN_GRADED_VARIABLES} Table 16 variables must be provided "
                f"(as a *_grade value or as measurements), got {graded}. Available variables: "
                "signs_of_right_hf, progression_of_symptoms, syncope, who_functional_class, "
                "six_minute_walk_distance, cpet, biomarkers, echocardiography, cmri, haemodynamics"
            )
        return self


# ── Composite-row disclosures ───────────────────────────────────────────────

# Design §5: a composite row's `*_grade` wins over its sub-criteria
# (`_VariableGrades.effective`), so on an overridden row the supplied
# measurements are graded for the disagreement check and the `clinician_override`
# warning and then change nothing. Each row's supplied measurements are named in
# `Computation.ignored_fields` under one shared reason, which is what makes the
# ledger say `ignored` and the base emit one `predictor_ignored` warning naming
# the whole row (design §6.6's grouping). The strict rows (WHO-FC, biomarkers)
# are absent by design: a disagreement raises, so on every successful call their
# measurement's derived grade IS the grade used.
_COMPOSITE_OVERRIDES: tuple[tuple[str, str, tuple[str, ...], str], ...] = (
    (
        "cpet",
        "cpet_grade",
        ("peak_vo2_ml_kg_min", "peak_vo2_pct_predicted", "ve_vco2_slope"),
        "a CPET grade override was supplied, so the CPET row was graded by "
        "clinical judgment and the supplied CPET measurements were not read",
    ),
    (
        "echocardiography",
        "echocardiography_grade",
        (
            "echo_ra_area_cm2",
            "echo_tapse_over_spap_mm_mmhg",
            "echo_pericardial_effusion",
        ),
        "an echocardiography grade override was supplied, so the "
        "echocardiography row was graded by clinical judgment and the supplied "
        "echocardiography measurements were not read",
    ),
    (
        "cmri",
        "cmri_grade",
        ("cmri_rvef_pct", "cmri_svi_ml_m2", "cmri_rvesvi_ml_m2"),
        "a cMRI grade override was supplied, so the cMRI row was graded by "
        "clinical judgment and the supplied cMRI measurements were not read",
    ),
    (
        "haemodynamics",
        "haemodynamics_grade",
        (
            "rap_mmhg",
            "cardiac_index_l_min_m2",
            "cath_svi_ml_m2",
            "svo2_pct",
        ),
        "a haemodynamics grade override was supplied, so the haemodynamics row "
        "was graded by clinical judgment and the supplied haemodynamics "
        "measurements were not read",
    ),
)


# ── Absent-variable candidacy (design §6.2, decision H) ─────────────────────

# The three-strata model averages the Table 16 variables it got, so which variables
# were missing is part of what grounds the number and the ledger echoes them. The
# bound is the 10 variables, not the 26 input fields: each row names the field that
# represents it when the call did not grade it — the `*_grade` field where that is
# the row's only supply path, otherwise its primary measurement, in the order Table
# 16 prints them — and, when the call did grade it, the measurement fields whose
# absence the row's mean hid.
_ROW_REPRESENTATIVES: dict[str, str] = {
    "signs_of_right_hf": "signs_of_right_hf_grade",
    "progression_of_symptoms": "progression_of_symptoms_grade",
    "syncope": "syncope_grade",
    "who_functional_class": "who_functional_class",
    "six_minute_walk_distance": "six_minute_walk_distance_m",
    "cpet": "peak_vo2_ml_kg_min",
    "biomarkers": "bnp_ng_l",
    "echocardiography": "echo_ra_area_cm2",
    "cmri": "cmri_rvef_pct",
    "haemodynamics": "rap_mmhg",
}

# The composite rows, whose published grade is a mean over several sub-criteria.
# The strict rows are absent here: WHO-FC and 6MWD are one criterion each, so a
# graded one has no sub-criterion left to miss.
_ROW_SUB_CRITERIA: dict[str, tuple[str, ...]] = {
    "cpet": ("peak_vo2_ml_kg_min", "peak_vo2_pct_predicted", "ve_vco2_slope"),
    "biomarkers": ("bnp_ng_l", "nt_probnp_ng_l"),
    "echocardiography": (
        "echo_ra_area_cm2",
        "echo_tapse_over_spap_mm_mmhg",
        "echo_pericardial_effusion",
    ),
    "cmri": ("cmri_rvef_pct", "cmri_svi_ml_m2", "cmri_rvesvi_ml_m2"),
    "haemodynamics": (
        "rap_mmhg",
        "cardiac_index_l_min_m2",
        "cath_svi_ml_m2",
        "svo2_pct",
    ),
}

# Table 16 writes two of its criteria in two forms each: peak VO2 as mL/min/kg or
# as percent predicted, and the biomarker as BNP or NT-proBNP. Supplying one form
# assesses the criterion, so the other form is not a candidate — the ruling that
# keeps RCRI's unused creatinine twin out of the ledger (design decision H), applied
# inside a row.
_CRITERION_TWIN: dict[str, str] = {
    "peak_vo2_ml_kg_min": "peak_vo2_pct_predicted",
    "peak_vo2_pct_predicted": "peak_vo2_ml_kg_min",
    "bnp_ng_l": "nt_probnp_ng_l",
    "nt_probnp_ng_l": "bnp_ng_l",
}


def _considered_absent(
    validated_input: PahRisk3StrataInput,
    graded: dict[str, int],
    ignored: set[str],
) -> dict[str, str]:
    """The absent fields this call would have read, each with the prose saying what it did without it.

    `ignored` is the call's `Computation.ignored_fields` names. A row's mean is
    taken over the sub-criteria it *read*, so a field the ledger already marks
    `ignored` is excluded from that set: naming it in a `not_supplied` derivation
    would describe the score as resting on a value the same response discards.

    Candidacy is per call, which is why it is computed here from the resolved
    grades and not declared on the input model (design §6.2):

    - a row the call did not grade contributes its representative field, naming the
      rows the call *did* grade — the denominator the published mean hides;
    - a row the call graded from its measurements contributes its absent
      sub-criteria, because the row's mean was taken over less than the published
      set;
    - a row graded by its `*_grade` override contributes nothing, because the
      override assessed the row outright and an absent measurement would only have
      been read for the disagreement check and discarded;
    - a field whose criterion an alternative form already assessed contributes
      nothing, for the reason decision H gives for RCRI's creatinine twin.

    The prose is calculator-authored because the base cannot know which row was
    graded from what; Ruling 13 is the record type that carries it.
    """
    supplied = {
        name
        for name in type(validated_input).model_fields
        if name in validated_input.model_fields_set
        and getattr(validated_input, name) is not None
    }
    graded_rows = [key for key in VARIABLE_KEYS if key in graded]
    absent: dict[str, str] = {}

    for row in VARIABLE_KEYS:
        if row not in graded:
            representative = _ROW_REPRESENTATIVES[row]
            if representative not in supplied:
                absent[representative] = (
                    f"not supplied; the model averaged the {len(graded_rows)} Table 16 "
                    f"variables this call graded ({', '.join(graded_rows)}), so "
                    f"{row} contributed nothing"
                )
            continue

        read = [
            f
            for f in _ROW_SUB_CRITERIA.get(row, ())
            if f in supplied and f not in ignored
        ]
        if not read:
            continue
        for field in _ROW_SUB_CRITERIA.get(row, ()):
            if field in supplied:
                continue
            twin = _CRITERION_TWIN.get(field)
            if twin is not None and twin in supplied:
                continue
            absent[field] = (
                f"not supplied; the {row} row was graded from {', '.join(read)} "
                "alone, so this sub-criterion did not enter the row's mean"
            )

    return absent


# ── Audit payload ────────────────────────────────────────────────────────────

class PahRisk3StrataAudit(BaseModel):
    """The per-variable breakdown the envelope cannot express (ADR-0002).

    `PahRisk3StrataResult` carried six extra fields. The mean and its band are
    measures now, and its warnings are coded records, so the audit keeps only what
    no measure can hold: which Table 16 variables were graded and at what value,
    the SPAHR sub-stratum inside intermediate, and the mortality range Table 16
    prints for the stratum. That last one stays a string because the source prints
    a range, not a number - see `ESTIMATED_1Y_MORTALITY_PCT`.
    """

    """Sum of the point values of all graded variables (3-30)."""
    total_points: int
    """Number of Table 16 variables that were graded."""
    variables_used: int
    """Point value per graded variable, keyed by canonical Table 16 variable name."""
    variable_grades: dict[str, int]
    """Estimated 1-year mortality range in percent for the computed stratum, as Table 16 prints it."""
    mortality_pct_range: str
    """SPAHR modified-mean sub-stratum ('intermediate_low' / 'intermediate_high'), only when the mean is in the intermediate rung."""
    intermediate_substratum: Optional[str] = None


# ── Measure declarations (design §6, §10.2) ──────────────────────────────────

# The composite floors 1.5 and 2.5 are NOT printed by Table 16. `tbl_ehac237-T16`
# gives the three strata, their estimated 1-year mortality columns (Low <5%,
# Intermediate 5-20%, High >20%) and qualitative per-variable cells; it has no
# points row, no derivation footnote and no composite score, and ESC never scores
# it. The mean-of-grades construction and its 1.0-to-<1.5 / 1.5-to-<2.5 /
# 2.5-to-3.0 bands are the Swedish PAH Registry (SPAHR) adaptation, as the class
# docstring and `description` already say. `intermediate` therefore starts at 1.5
# and `high` at 2.5 - both reachable values on this measure's 2 dp grid, which is
# the grid the ladder is stated on (design §6.3). The deleted `_risk_level_from_mean`
# compared the exact fraction while the reported score was its 2 dp rounding; the two
# provably agree for every reachable mean of 3-10 integer grades, so banding the
# reported value moves nothing.
MEAN_STRATUM_GRADE = MeasureSpec(
    key="mean_stratum_grade",
    label="Mean grade of the graded Table 16 variables",
    unit="points",
    direction="higher_is_worse",
    horizon="1y",
    outcome="all_cause_mortality",
    precision=2,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=1.5),
            Band(slug="high", at_least=2.5),
        ]
    ),
    # Task 29 action pass. `fig_ehac237-f9`, the evidence-based PAH treatment
    # algorithm, keys initial therapy to the three strata of Table 16: "Risk (3
    # strata) (Table 16) — Low or intermediate -> Initial ERA + PDE5i therapy
    # (the scraped figure markdown prints this as "(Table I6)", a glyph artefact of
    # the Roman numeral; the guideline's own table is Table 16)
    # (Class I); High -> Initial ERA + PDE5i and i.v./s.c. PCA (Class IIa)". Only
    # the high rung is expressible as an `at_least` floor; the "low or
    # intermediate" row is a range, and the escalation-only ladder (design §7) has
    # no range form. Note that Figure 9 conditions the Class IIa branch on the
    # High *stratum*, not on a mean of 2.5: the threshold is a derived proxy for
    # that stratum under the SPAHR scoring, not a published cut-off.
    actions=[
        Action(
            at_least=2.5,
            action=(
                "initial endothelin receptor antagonist plus phosphodiesterase-5 "
                "inhibitor and intravenous/subcutaneous prostacyclin analogue"
            ),
            source="fig_ehac237-f9",
            # The algorithm figure prints "(Class IIa)" with no level of evidence;
            # completing one would attribute an evidence grade the guideline did
            # not give, so `level` stays null (design §7).
            clazz="IIa",
        ),
    ],
)

# The high floor of the composite ladder below is an SPAHR adaptation and is
# printed nowhere: §6.2.7's printed mean-score cut-offs are 1.5-1.99 (low to
# intermediate) and 2.0-2.49 (high to intermediate), used there to sub-stratify the
# intermediate group, and Table 16 prints no points column at all. The 2.5 floor is
# this module's reading of "high risk", disclosed by the `_COMPOSITE_*` note beside
# the declaration.
#
# The mortality ladder is the one the guideline itself prints. `tbl_ehac237-T16`'s header
# row names each stratum by its estimated 1-year mortality: "Determinants of
# prognosis (estimated 1-year mortality) | Low risk (<5%) | Intermediate risk
# (5-20%) | High risk (>20%)". The slugs reuse the guideline's own words. On this
# measure's 1 dp grid the printed range "5-20%" bounds the intermediate rung at
# both ends, so `intermediate` starts at 5.0, 20.0 stays intermediate, and the
# top rung, printed ">20%", starts at the next grid value, 20.1 (design §6.3).
# Unlike the four-strata tool - whose Sec 6.2.7 rates are overlapping observed
# ranges and cannot form a ladder (see `pah_risk_4strata`) - these columns are
# stated as cut-offs ON the mortality rate. Table 16's footnotes qualify the
# per-variable cells (syncope, 6MWD, biomarker and cMRI cut-offs), never the
# mortality columns, so nothing narrows what the headers band.
# The model still produces no value here: the columns publish an observed range
# per stratum, not a point estimate, so the measure stays null with the reason
# stated (design §5.4) and the published range stays in the audit payload.
ESTIMATED_1Y_MORTALITY_PCT = MeasureSpec(
    key="estimated_1y_mortality_pct",
    label="Estimated 1-year mortality",
    unit="percent",
    direction="higher_is_worse",
    horizon="1y",
    outcome="all_cause_mortality",
    precision=1,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=5.0),
            Band(slug="high", at_least=20.1),
        ]
    ),
    null_reason=(
        "the 2022 ESC/ERS three-strata table publishes an observed 1-year "
        "mortality range per stratum, not a point estimate"
    ),
)


# ── Calculator ───────────────────────────────────────────────────────────────

class PahRisk3StrataCalculator(BaseCalculator[PahRisk3StrataInput]):
    """ESC/ERS three-strata baseline risk model for pulmonary arterial hypertension.

    Grades up to 10 Table 16 variables as 1 (low), 2 (intermediate) or 3 (high)
    and reports the mean of the graded variables. At least 3 variables must be
    graded. Score range 1.0-3.0 (fractional, unlike integer point scores).

    Reference: 2022 ESC/ERS Guidelines for the diagnosis and treatment of
    pulmonary hypertension, Table 16; scoring methodology adapted from the
    Swedish PAH Registry (SPAHR).
    """

    # Task 29 confirmed the two citations and added the recommendation node. The
    # 2026-10-15 verification pass split the bands citation: `tbl_ehac237-T16`
    # ("Comprehensive risk assessment in pulmonary arterial hypertension
    # (three-strata model)") prints the strata and their estimated 1-year mortality
    # columns (low <5%, intermediate 5-20%, high >20%), but it prints no composite
    # score and no 1.5 / 2.5 floors - those, and the mean-of-grades method, are the
    # SPAHR adaptation. No recommendation table assigns a class to the score itself;
    # the node that attaches clinical actions to these strata is the treatment
    # algorithm `fig_ehac237-f9`.
    guideline = Guideline(
        episode="ehac237",
        definition="tbl_ehac237-T16",
        bands=(
            "tbl_ehac237-T16 (strata and their estimated 1-year mortality "
            "columns: low <5%, intermediate 5-20%, high >20%); the composite "
            "mean-of-grades ladder and its 1.5 / 2.5 floors are the SPAHR "
            "adaptation, not Table 16"
        ),
        recommendation=(
            "fig_ehac237-f9 (Class I initial ERA + PDE5i for low or intermediate "
            "risk; Class IIa adds i.v./s.c. prostacyclin analogue at high risk; no "
            "recommendation class assigned to the score itself)"
        ),
        # The mean-of-grades arithmetic this module implements is SPAHR's, derived
        # below. Table 16 itself is a guideline consensus grid with no derivation
        # paper behind it, which is why the composite is disclosed as an adaptation.
        primary_publication=(
            "Kylhammar D, Kjellström B, Hjalmarsson C, et al. A comprehensive risk "
            "stratification at early follow-up determines prognosis in pulmonary "
            "arterial hypertension. Eur Heart J 2018;39(47):4175-4181. "
            "doi:10.1093/eurheartj/ehx257. PMID 28575277."
        ),
    )
    measures = (MEAN_STRATUM_GRADE, ESTIMATED_1Y_MORTALITY_PCT)
    headline = "mean_stratum_grade"

    @property
    def name(self) -> str:
        return "pah_risk_3strata"

    @property
    def description(self) -> str:
        return (
            "ESC/ERS three-strata baseline risk model estimates 1-year mortality "
            "risk in treatment-naive WHO Group 1 pulmonary arterial hypertension "
            "(PAH) using up to 10 guideline variables (2022 ESC/ERS Table 16). "
            "Each graded variable scores 1 (low), 2 (intermediate) or 3 (high); "
            "the score is the mean of the graded variables and ranges 1.0-3.0. "
            "At least 3 variables must be graded. "
            "Low: 1.0 to <1.5 (<5% 1-year mortality), Intermediate: 1.5 to <2.5 "
            "(5-20%), High: 2.5 to 3.0 (>20%). Use at diagnosis; for follow-up on "
            "PAH-targeted therapy use the four-strata tool instead."
        )

    def get_input_model(self) -> type[PahRisk3StrataInput]:
        return PahRisk3StrataInput

    def _compute(self, validated_input: PahRisk3StrataInput) -> Computation:
        """Compute the three-strata mean score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same grading loop, the same `_round_half_up_2dp`, the same exact-integer
        sub-stratum test. What leaves is the result model and both band functions,
        because the base bands the value from the declared ladder (design §10.1).

        The mean is handed over already rounded half up to 2 dp, which is this
        score's published rounding rule and is pinned on its own by
        `tests/test_pah_risk_3strata.py::test_rounding_is_half_up_two_decimals`
        (9/8 is 1.13). The base's `round()` is ties-to-even and would report 1.12
        for the four reachable n=8 means 9/8, 13/8, 17/8 and 21/8, so passing the
        raw fraction here would change published values. Rounding an on-grid float
        again in the base is a no-op, so nothing is rounded twice.
        """
        resolved = validated_input.resolved_grades()

        grades: dict[str, int] = {}
        warnings: list[Warning] = []
        ignored_fields: list[IgnoredField] = []

        for key in VARIABLE_KEYS:
            entry = resolved[key]
            grade = entry.effective
            if grade is None:
                continue
            grades[key] = _GRADE_POINTS[grade]

            if (
                entry.sub_grades
                and entry.supplied is not None
                and entry.derived is not None
                and entry.supplied != entry.derived
            ):
                warnings.append(
                    Warning(
                        code="clinician_override",
                        message=(
                            f"{key}: clinician grade '{entry.supplied}' overrides the "
                            f"grade '{entry.derived}' derived from its sub-criteria."
                        ),
                    )
                )
            elif (
                entry.sub_grades
                and entry.supplied is None
                and len(set(entry.sub_grades.values())) > 1
            ):
                # The mean only decided the row when no `*_grade` was supplied. On
                # an overridden row the sub-criteria were graded for the
                # disagreement check and then discarded, so a note saying the row
                # was "graded ... as the mean of sub-criteria" asserts a clinical
                # fact the same response contradicts: its measurements ledger
                # `ignored` with a null `used_value`, and `predictor_ignored`
                # says they were not read. The same gate the `guideline_gap` note
                # carries below (design §5).
                detail = ", ".join(f"{name}={value}" for name, value in entry.sub_grades.items())
                warnings.append(
                    Warning(
                        code="sub_criteria_disagreed",
                        message=(
                            f"{key} sub-criteria disagreed ({detail}); graded '{grade}' "
                            f"as the mean of sub-criteria. Override with {key}_grade if "
                            "clinical judgment differs."
                        ),
                    )
                )

            if entry.note:
                # The only note this model raises is the ignored
                # `peak_vo2_pct_predicted`, a predictor the model cannot use
                # because Table 16 writes peak VO2 once. Naming it here gives the
                # base one source for the `ignored` ledger row and the
                # `predictor_ignored` warning (design §5). It is silent whenever
                # `cpet_grade` overrides the row, so the field is named exactly
                # once per call (see `_COMPOSITE_OVERRIDES`).
                ignored_fields.append(
                    IgnoredField(field="peak_vo2_pct_predicted", reason=entry.note)
                )

        for _row, override_field, measurement_fields, reason in _COMPOSITE_OVERRIDES:
            if getattr(validated_input, override_field) is not None:
                # The override won the row, so every supplied measurement of it
                # was read for the disagreement check and discarded. Naming the
                # whole family is safe: the base drops the names of fields that
                # were never supplied (design §5).
                ignored_fields.extend(
                    IgnoredField(field=field, reason=reason)
                    for field in measurement_fields
                )

        total = sum(grades.values())
        n = len(grades)

        # The gap note grades the cardiac index itself, so it speaks only when the
        # haemodynamics row was graded from that number. With `haemodynamics_grade`
        # supplied the row is overridden and the index is ledged `ignored` with a
        # null `used_value`; a note calling it "treated as intermediate" would
        # assert a clinical fact the same response contradicts (design §5).
        if (
            validated_input.cardiac_index_l_min_m2 is not None
            and validated_input.haemodynamics_grade is None
        ):
            ci = validated_input.cardiac_index_l_min_m2
            if 2.4 < ci < 2.5:
                warnings.append(
                    Warning(
                        code="guideline_gap",
                        message=(
                            f"cardiac_index_l_min_m2={ci} falls in the gap between the "
                            "guideline's intermediate (2.0-2.4) and low (>=2.5) ranges; "
                            "treated as intermediate."
                        ),
                    )
                )

        missing_key = [k for k in KEY_VARIABLES if k not in grades]
        if missing_key:
            warnings.append(
                Warning(
                    code="key_variables_not_graded",
                    message=(
                        "WHO-FC, 6MWD and BNP/NT-proBNP are the strongest prognostic "
                        "predictors; not graded: " + ", ".join(missing_key)
                    ),
                )
            )

        score = _round_half_up_2dp(total, n)
        # The stratum is resolved by the core resolver against the declared ladder,
        # the same declaration the base bands with, so the module keeps no band
        # edges of its own while still being able to look up the mortality range
        # Table 16 prints for that stratum (design §6.2).
        stratum, _, _ = resolve_band(score, MEAN_STRATUM_GRADE.bands)

        return Computation(
            values={
                "mean_stratum_grade": score,
                "estimated_1y_mortality_pct": None,
            },
            audit=PahRisk3StrataAudit(
                total_points=total,
                variables_used=n,
                variable_grades=grades,
                mortality_pct_range=_MORTALITY_BY_LEVEL[stratum],
                intermediate_substratum=self._intermediate_substratum(total, n, stratum),
            ),
            warnings=warnings,
            ignored_fields=ignored_fields,
            considered_absent=_considered_absent(
                validated_input, grades, {f.field for f in ignored_fields}
            ),
        )

    @staticmethod
    def _intermediate_substratum(total: int, n: int, stratum: str) -> Optional[str]:
        """The SPAHR modified-mean sub-stratum, inside the intermediate rung only.

        The split at 2.0 is published (intermediate_low 1.5-1.99, intermediate_high
        2.0-2.49) and is still tested on the exact fraction with integer
        arithmetic. Which rung counts as intermediate comes from the declared
        ladder through the resolver, so the deleted `_risk_level_from_mean` leaves
        no second copy of the band edges behind.
        """
        if stratum != "intermediate":
            return None
        # SPAHR modified mean: low-intermediate 1.5-1.99, high-intermediate 2.0-2.49.
        return "intermediate_low" if _mean_lt(total, n, 2, 1) else "intermediate_high"


# ── Numeric helpers ──────────────────────────────────────────────────────────

def _mean_lt(total: int, n: int, num: int, den: int) -> bool:
    """Return True when total / n < num / den, using exact integer arithmetic."""
    return total * den < num * n


def _round_half_up_2dp(total: int, n: int) -> float:
    """Round total / n to 2 decimal places, half up (no banker's rounding)."""
    value = Decimal(total) / Decimal(n)
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


