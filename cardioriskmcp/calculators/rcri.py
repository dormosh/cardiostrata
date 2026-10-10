"""Revised Cardiac Risk Index (RCRI) for pre-operative risk after non-cardiac surgery.

Estimates the 30-day risk of the composite of myocardial infarction, cardiac
arrest, or death in patients undergoing non-cardiac surgery. Six binary
criteria, one point each.

Source of the criteria, the point rule and the per-score event rates:
    2022 ESC Guidelines on cardiovascular assessment and management of
    patients undergoing non-cardiac surgery, Sec 4.1.1 "General risk
    calculators", Table 6 - "Risk score calculators", row "Revised Cardiac
    Risk Index (RCRI) (1999)" (corpus node `tbl_ehac270-T6`).

Guideline standing: pre-operative risk assessment before non-cardiac surgery
is Class I, Level B (Sec 3.3.1, Table 2 `tbl_ehac270-ILT2`). The RCRI itself is
not given a class; the guideline recommends it on accessibility grounds
(Sec 4.1.1): "The RCRI can be used without a web connection, whereas the ACS
NSQIP is procedure-specific and is only available on the web."

Primary literature: Lee TH, Marcantonio ER, Dumont MC, et al. Correction of
the Cardiac Risk Index for Preoperative Risk. JAMA 1999;282(17):1663 - the
derivation cohort of 1422 patients is the n printed in Table 6.

Three implementation decisions worth knowing:

1. Serum creatinine is taken as a **number**, in mg/dL or umol/L, and the
   threshold is applied here. Table 6 says ">=2 mg/dL"; Lee 1999 and MDCalc
   say ">2 mg/dL (177 umol/L)". We follow the guideline and warn when a value
   sits exactly on the threshold, because that is where the two disagree.
2. "High-risk surgery" is an **enum carrying its own definition**. In the RCRI
   it means intraperitoneal, intrathoracic or suprainguinal vascular surgery.
   That is not the same list as the same guideline's Table 5 "high surgical
   risk (>5%)" column, so a boolean named high_risk_surgery would invite the
   wrong one.
3. **No named risk categories exist.** Table 6 gives an event rate per score,
   not strata, so `risk_level` is "Not available" and the interpretation lives
   in `estimated_mace_risk_pct` - the same treatment given to `score2_hf`,
   `smart2_hf`, `life_hf` and `life_preserved`.
"""

from enum import StrEnum
from typing import Annotated, Any, Optional

from pydantic import BeforeValidator, Field, model_validator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    CalculatorResult,
    ScoreType,
)


# ── Surgery enum ─────────────────────────────────────────────────────────────

class SurgeryCategory(StrEnum):
    """Surgery type, graded by the RCRI's own definition of high-risk surgery.

    Intraperitoneal, intrathoracic and suprainguinal vascular surgery score 1
    point; everything else scores 0.
    """

    INTRAPERITONEAL = "intraperitoneal"
    INTRATHORACIC = "intrathoracic"
    SUPRAINGUINAL_VASCULAR = "suprainguinal_vascular"
    OTHER = "other"


def _normalize_surgery_category(v: Any) -> SurgeryCategory:
    """Normalize surgery category: case-insensitive, strip whitespace."""
    if isinstance(v, SurgeryCategory):
        return v
    if isinstance(v, str):
        lower = v.strip().lower()
        try:
            return SurgeryCategory(lower)
        except ValueError:
            pass
    valid = ", ".join(member.value for member in SurgeryCategory)
    raise ValueError(f"Invalid surgery category '{v}'. Must be one of: {valid}")


# ── Constants ────────────────────────────────────────────────────────────────

# Canonical criterion keys, in Table 6 order. Keys of RcriResult.criteria_present.
CRITERION_KEYS: tuple[str, ...] = (
    "ischaemic_heart_disease",
    "cerebrovascular_disease",
    "congestive_heart_failure",
    "insulin_treated_diabetes",
    "creatinine_threshold_met",
    "high_risk_surgery",
)

# Table 6: "each assigned 1 point".
POINTS_PER_CRITERION = 1

# Table 6 renal threshold. 2.0 mg/dL x 88.4 = 176.8 umol/L, the conversion
# MDCalc prints; Lee 1999 rounds it to 177 umol/L.
CREATININE_THRESHOLD_MG_DL = 2.0
CREATININE_THRESHOLD_UMOL_L = 176.8

# Surgery categories that earn the RCRI's high-risk-surgery point.
HIGH_RISK_SURGERY_CATEGORIES: frozenset[SurgeryCategory] = frozenset({
    SurgeryCategory.INTRAPERITONEAL,
    SurgeryCategory.INTRATHORACIC,
    SurgeryCategory.SUPRAINGUINAL_VASCULAR,
})

# 30-day risk of MI / cardiac arrest / death per score.
# Scores 1, 2 and >=3 come from Table 6 with their confidence intervals.
# Score 0 comes only from the Sec 4.1.1 prose (chunk `chk_028_02_d096a019`):
# "A score of 0 indicates a 4% risk of 30 day mortality, MI, or cardiac
# arrest" - Table 6 prints no score-0 row, hence ci=None and a warning.
RISK_BY_SCORE: dict[int, tuple[float, Optional[str]]] = {
    0: (4.0, None),
    1: (6.0, "4.9-7.4"),
    2: (10.1, "8.1-10.6"),
    3: (15.0, "11.1-20.0"),
    4: (15.0, "11.1-20.0"),
    5: (15.0, "11.1-20.0"),
    6: (15.0, "11.1-20.0"),
}

# Table 6, "Model performance (AUC)" column.
MODEL_AUC = "0.68-0.76"

# Table 6, "Outcome" column.
OUTCOME_DEFINITION = "30-day myocardial infarction, cardiac arrest, or death"

# Highest possible score.
MAX_SCORE = 6


# ── Input model ──────────────────────────────────────────────────────────────

class RcriInput(CalculatorInput):
    """Input model for the Revised Cardiac Risk Index.

    Six criteria in six fields: four history booleans, one laboratory threshold
    supplied in mg/dL or umol/L (exactly one unit), and one surgery category.
    """

    history_of_ischaemic_heart_disease: bool = Field(
        ...,
        description=(
            "History of ischaemic heart disease: prior myocardial infarction, "
            "a positive exercise test, current chest pain considered due to "
            "myocardial ischaemia, use of nitrate therapy, or pathological Q "
            "waves on ECG. Scores 1 point."
        ),
    )

    history_of_congestive_heart_failure: bool = Field(
        ...,
        description=(
            "History of congestive heart failure: pulmonary oedema, bilateral "
            "rales or S3 gallop, paroxysmal nocturnal dyspnoea, or chest "
            "radiograph showing pulmonary vascular redistribution. Scores 1 "
            "point."
        ),
    )

    history_of_cerebrovascular_disease: bool = Field(
        ...,
        description=(
            "History of cerebrovascular disease: prior transient ischaemic "
            "attack or stroke. Scores 1 point."
        ),
    )

    insulin_treated_diabetes: bool = Field(
        ...,
        description=(
            "Diabetes treated with insulin pre-operatively. Insulin only - a "
            "patient on metformin or diet alone scores 0. Scores 1 point."
        ),
    )

    serum_creatinine_mg_dl: Optional[float] = Field(
        None, gt=0, le=20,
        description=(
            "Pre-operative serum creatinine in mg/dL. Scores 1 point at "
            ">=2.0 mg/dL. Provide exactly one of serum_creatinine_mg_dl or "
            "serum_creatinine_umol_l."
        ),
    )

    serum_creatinine_umol_l: Optional[float] = Field(
        None, gt=0, le=2000,
        description=(
            "Pre-operative serum creatinine in umol/L. Scores 1 point at "
            ">=176.8 umol/L (= 2.0 mg/dL). Provide exactly one of "
            "serum_creatinine_mg_dl or serum_creatinine_umol_l."
        ),
    )

    surgery_category: Annotated[SurgeryCategory, BeforeValidator(_normalize_surgery_category)] = Field(
        ...,
        description=(
            "Type of non-cardiac surgery. 'intraperitoneal', 'intrathoracic' "
            "and 'suprainguinal_vascular' score 1 point; 'other' scores 0. "
            "This is the RCRI's own definition of high-risk surgery, which is "
            "narrower than the 2022 ESC Table 5 'high surgical risk (>5%)' "
            "list."
        ),
    )

    # ── Grading ──────────────────────────────────────────────────────────────

    def creatinine_threshold_met(self) -> bool:
        """True when pre-operative serum creatinine reaches the Table 6 threshold."""
        if self.serum_creatinine_mg_dl is not None:
            return self.serum_creatinine_mg_dl >= CREATININE_THRESHOLD_MG_DL
        return self.serum_creatinine_umol_l >= CREATININE_THRESHOLD_UMOL_L

    def criteria_present(self) -> dict[str, int]:
        """Grade the six Table 6 criteria as 0/1, in table order."""
        return {
            "ischaemic_heart_disease": self.history_of_ischaemic_heart_disease * POINTS_PER_CRITERION,
            "cerebrovascular_disease": self.history_of_cerebrovascular_disease * POINTS_PER_CRITERION,
            "congestive_heart_failure": self.history_of_congestive_heart_failure * POINTS_PER_CRITERION,
            "insulin_treated_diabetes": self.insulin_treated_diabetes * POINTS_PER_CRITERION,
            "creatinine_threshold_met": self.creatinine_threshold_met() * POINTS_PER_CRITERION,
            "high_risk_surgery": (
                self.surgery_category in HIGH_RISK_SURGERY_CATEGORIES
            ) * POINTS_PER_CRITERION,
        }

    # ── Validation ───────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def check_exactly_one_creatinine_unit(self) -> "RcriInput":
        """Require exactly one of serum_creatinine_mg_dl / serum_creatinine_umol_l.

        The renal criterion is one of six and cannot be skipped: a missing
        creatinine would silently produce a score that is not the RCRI.
        """
        if self.serum_creatinine_mg_dl is None and self.serum_creatinine_umol_l is None:
            raise ValueError(
                "A serum creatinine is required: provide serum_creatinine_mg_dl "
                "or serum_creatinine_umol_l. The RCRI counts pre-operative "
                "creatinine >=2 mg/dL as one of its six criteria."
            )
        if (
            self.serum_creatinine_mg_dl is not None
            and self.serum_creatinine_umol_l is not None
        ):
            raise ValueError(
                "Only one of serum_creatinine_mg_dl or serum_creatinine_umol_l "
                "may be provided, not both"
            )
        return self


# ── Result model ─────────────────────────────────────────────────────────────

class RcriResult(CalculatorResult):
    """Result of the Revised Cardiac Risk Index.

    Extends the shared CalculatorResult with the criterion breakdown and the
    guideline's event rate for the computed score, because the RCRI has no
    named risk strata.
    """

    """0/1 per Table 6 criterion, keyed by canonical criterion name."""
    criteria_present: dict[str, int]
    """Guideline 30-day risk of MI / cardiac arrest / death in percent for this score."""
    estimated_mace_risk_pct: float
    """95% confidence interval printed beside that risk, None where the guideline gives none."""
    estimated_mace_risk_ci: Optional[str]
    """The composite outcome the estimate refers to."""
    outcome_definition: str
    """Discrimination of the RCRI across validation cohorts, as quoted by the guideline."""
    model_auc: str
    """Non-blocking notes about guideline boundaries and missing categories."""
    warnings: list[str] = []


# ── Calculator ───────────────────────────────────────────────────────────────

class RcriCalculator(BaseCalculator[RcriInput]):
    """Revised Cardiac Risk Index (RCRI) for non-cardiac surgery.

    Counts six binary criteria (ischaemic heart disease, cerebrovascular
    disease, history of congestive heart failure, insulin-treated diabetes,
    serum creatinine >=2 mg/dL, high-risk surgery) and reports the guideline's
    30-day risk of myocardial infarction, cardiac arrest or death for the
    resulting score.

    Reference: 2022 ESC Guidelines on non-cardiac surgery, Sec 4.1.1, Table 6;
    derived by Lee TH et al., JAMA 1999.
    """

    @property
    def name(self) -> str:
        return "rcri"

    @property
    def description(self) -> str:
        return (
            "The Revised Cardiac Risk Index (RCRI) estimates the 30-day risk "
            "of myocardial infarction, cardiac arrest or death after "
            "non-cardiac surgery from six binary criteria, 1 point each: "
            "ischaemic heart disease, cerebrovascular disease, history of "
            "congestive heart failure, insulin-treated diabetes, serum "
            "creatinine >=2 mg/dL (176.8 umol/L), and high-risk surgery "
            "(intraperitoneal, intrathoracic or suprainguinal vascular; 2022 "
            "ESC non-cardiac surgery Table 6). Score 0-6. Guideline event "
            "rates: score 0 ~4%, 1 = 6.0% (4.9-7.4), 2 = 10.1% (8.1-10.6), "
            ">=3 = 15% (11.1-20.0); AUC 0.68-0.76. No named risk categories "
            "are defined, so risk_level is 'Not available' and the estimate is "
            "in estimated_mace_risk_pct. For cardiac surgery use euroscore_ii."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[RcriInput]:
        return RcriInput

    def _calculate_from_validated(self, validated_input: RcriInput) -> RcriResult:
        """Compute the RCRI score and the guideline risk estimate."""
        criteria = validated_input.criteria_present()
        score = sum(criteria.values())
        risk_pct, risk_ci = RISK_BY_SCORE[score]

        return RcriResult(
            score=float(score),
            score_type=self.score_unit,
            risk_level=self._get_risk_level(score, validated_input=validated_input),
            criteria_present=criteria,
            estimated_mace_risk_pct=risk_pct,
            estimated_mace_risk_ci=risk_ci,
            outcome_definition=OUTCOME_DEFINITION,
            model_auc=MODEL_AUC,
            warnings=self._warnings(validated_input, score),
        )

    def _get_risk_level(self, score: float, *, validated_input: RcriInput | None = None) -> str:
        """Return "Not available": the guideline defines no RCRI risk categories.

        Table 6 reports an event rate per score, not named strata, and no
        recommendation in the 2022 non-cardiac surgery guideline is keyed to an
        RCRI band. Inventing low/moderate/high labels here would look like a
        guideline definition that does not exist; the interpretation is carried
        by `estimated_mace_risk_pct` instead. Same convention as `score2_hf`,
        `smart2_hf`, `life_hf` and `life_preserved`.
        """
        return "Not available"

    @staticmethod
    def _warnings(validated_input: RcriInput, score: int) -> list[str]:
        """Flag the boundaries where the guideline and the primary source differ."""
        warnings: list[str] = [
            "The 2022 ESC guideline assigns no named risk categories to RCRI "
            "scores, so risk_level is 'Not available'. Table 6 reports an "
            "event rate per score instead - see estimated_mace_risk_pct."
        ]

        if score == 0:
            warnings.append(
                "The 4% estimate for score 0 comes from the Sec 4.1.1 prose "
                "only; Table 6 prints no score-0 row. It sits unusually close "
                "to the 6.0% the same guideline gives for score 1, and is far "
                "above the rate usually quoted for patients with no RCRI "
                "criteria, so treat it as the least reliable number in the "
                "model."
            )

        creatinine_mg_dl = validated_input.serum_creatinine_mg_dl
        if creatinine_mg_dl is not None and creatinine_mg_dl == CREATININE_THRESHOLD_MG_DL:
            warnings.append(
                "serum_creatinine_mg_dl is exactly 2.0, the threshold. ESC "
                "Table 6 says '>=2 mg/dL' and the point was awarded, but Lee "
                "1999 and MDCalc define the criterion as '>2 mg/dL (177 "
                "umol/L)', which would not award it. One point either way."
            )
        umol = validated_input.serum_creatinine_umol_l
        if umol is not None and CREATININE_THRESHOLD_MG_DL * 88.4 - 0.5 <= umol <= CREATININE_THRESHOLD_MG_DL * 88.4 + 0.5:
            warnings.append(
                f"serum_creatinine_umol_l={umol} sits on the 176.8 umol/L "
                "threshold (2.0 mg/dL). ESC Table 6 says '>=2 mg/dL' and the "
                "point was awarded, but Lee 1999 and MDCalc say '>2 mg/dL "
                "(177 umol/L)'. Note also that 177 and 176.8 umol/L are the "
                "same threshold rounded differently."
            )

        if validated_input.surgery_category is SurgeryCategory.OTHER:
            warnings.append(
                "surgery_category='other' scores 0 for the surgery criterion. "
                "The RCRI counts only intraperitoneal, intrathoracic and "
                "suprainguinal vascular surgery as high-risk. That is not the "
                "same list as the 2022 ESC Table 5 'high surgical risk (>5%)' "
                "column, which also includes oesophagectomy, pneumonectomy, "
                "liver resection and symptomatic carotid stenting among "
                "others - a patient can be RCRI 0 and still be having >5% "
                "risk surgery."
            )

        return warnings
