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
   not strata, so both measures are declared `NoBandsPublished` and the base
   emits the standing warning that says so - the same treatment given to
   `score2_hf`, `smart2_hf`, `life_hf` and `life_preserved`. The interpretation
   is carried by the `mace_risk_30d` measure, and the standing warning names
   `chk_028_02_d096a019` as the source of the rates, because that Sec 4.1.1
   chunk is the only place in the guideline that states the score-0 row.
"""

from enum import StrEnum
from typing import Annotated, Any, Optional

from pydantic import BaseModel, BeforeValidator, Field, model_validator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
)
from cardioriskmcp.core.declaration import MeasureSpec, NoBandsPublished
from cardioriskmcp.core.envelope import Guideline, Warning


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

# Canonical criterion keys, in Table 6 order. Keys of RcriAudit.criteria_present.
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
        title="History of ischaemic heart disease",
        description=(
            "History of ischaemic heart disease: prior myocardial infarction, "
            "a positive exercise test, current chest pain considered due to "
            "myocardial ischaemia, use of nitrate therapy, or pathological Q "
            "waves on ECG. Scores 1 point."
        ),
    )

    history_of_congestive_heart_failure: bool = Field(
        ...,
        title="History of congestive heart failure",
        description=(
            "History of congestive heart failure: pulmonary oedema, bilateral "
            "rales or S3 gallop, paroxysmal nocturnal dyspnoea, or chest "
            "radiograph showing pulmonary vascular redistribution. Scores 1 "
            "point."
        ),
    )

    history_of_cerebrovascular_disease: bool = Field(
        ...,
        title="History of cerebrovascular disease",
        description=(
            "History of cerebrovascular disease: prior transient ischaemic "
            "attack or stroke. Scores 1 point."
        ),
    )

    insulin_treated_diabetes: bool = Field(
        ...,
        title="Insulin-treated diabetes",
        description=(
            "Diabetes treated with insulin pre-operatively. Insulin only - a "
            "patient on metformin or diet alone scores 0. Scores 1 point."
        ),
    )

    serum_creatinine_mg_dl: Optional[float] = Field(
        None, gt=0, le=20,
        title="Pre-operative serum creatinine",
        description=(
            "Pre-operative serum creatinine in mg/dL. Scores 1 point at "
            ">=2.0 mg/dL. Provide exactly one of serum_creatinine_mg_dl or "
            "serum_creatinine_umol_l."
        ),
        json_schema_extra={"units": "mg/dL"},
    )

    serum_creatinine_umol_l: Optional[float] = Field(
        None, gt=0, le=2000,
        title="Pre-operative serum creatinine",
        description=(
            "Pre-operative serum creatinine in umol/L. Scores 1 point at "
            ">=176.8 umol/L (= 2.0 mg/dL). Provide exactly one of "
            "serum_creatinine_mg_dl or serum_creatinine_umol_l."
        ),
        json_schema_extra={"units": "umol/L"},
    )

    surgery_category: Annotated[SurgeryCategory, BeforeValidator(_normalize_surgery_category)] = Field(
        ...,
        title="Type of non-cardiac surgery",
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


# ── Audit payload ────────────────────────────────────────────────────────────

class RcriAudit(BaseModel):
    """The per-criterion breakdown and the guideline copy no measure can carry.

    `RcriResult` carried six extra fields. The score and the event rate are
    measures now and the notes are coded warnings, so the audit keeps only what
    is neither a number to band nor a disclosure: which of the six Table 6
    criteria were present, the confidence interval printed beside this score's
    event rate (an interval, not a point, so it stays a string next to the
    number it qualifies), and the outcome and AUC strings Table 6 prints once
    for the whole model rather than per patient (ADR-0002, design §13).
    """

    """0/1 per Table 6 criterion, keyed by canonical criterion name."""
    criteria_present: dict[str, int]
    """95% confidence interval printed beside the reported risk, None where the guideline gives none."""
    mace_risk_ci: Optional[str]
    """The composite outcome the estimate refers to."""
    outcome_definition: str
    """Discrimination of the RCRI across validation cohorts, as quoted by the guideline."""
    model_auc: str


# ── Measure declarations (design §6, §10.2) ──────────────────────────────────

# The reason the base puts into the design §6.6 standing warning, taken from the
# prose already in this module's docstring and quoted by design §6.6. Task 6 added
# the second half: the per-score rates this calculator returns are authorless
# without it. Table 6 prints score 1, 2 and >=3 with confidence intervals; score
# 0's 4% comes only from the Sec 4.1.1 prose, `chk_028_02_d096a019`, which states
# the whole ladder. Naming the node in the reason is what makes the standing
# warning say where the numbers come from while still refusing a category.
_NO_BANDS_REASON = (
    "the 2022 ESC non-cardiac surgery Table 6 reports an event rate per score, "
    "not named strata. The rates behind this measure are Table 6's (score 1: "
    "6.0%, score 2: 10.1%, score >=3: 15%, each with a confidence interval) plus "
    "the 4% for score 0, which only chk_028_02_d096a019 prints: 'A score of 0 "
    "indicates a 4% risk of 30 day mortality, MI, or cardiac arrest; a score of 1 "
    "indicates a 6% risk; a score of 2, 10%; and a score of ≥3, 15%'"
)

# The points total. `horizon="30d"` because the outcome Table 6 counts is the
# 30-day composite, not a time-free score (Appendix A); the guideline's own
# phrase, so it is not coerced to a month count (design §5.3).
RCRI_POINTS = MeasureSpec(
    key="rcri_points",
    label="Revised Cardiac Risk Index points",
    unit="points",
    direction="higher_is_worse",
    horizon="30d",
    outcome="mi_cardiac_arrest_or_death",
    precision=0,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)

# The event rate Table 6 prints for that score. A point estimate, unlike the
# PAH mortality measures (design §6.2.7), so the value carries it and the
# confidence interval stays in the audit payload.
MACE_RISK_30D = MeasureSpec(
    key="mace_risk_30d",
    label="30-day risk of myocardial infarction, cardiac arrest or death",
    unit="percent",
    direction="higher_is_worse",
    horizon="30d",
    outcome="mi_cardiac_arrest_or_death",
    precision=1,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)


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

    # `bands` is null: Table 6 publishes no categories to cite, so there is no node
    # to name as a ladder. Task 29 confirmed this against the corpus:
    # `tbl_ehac270-T6` ("Risk score calculators") gives the RCRI row as "Score 1;
    # risk 6.0% (4.9-7.4) / Score 2; risk 10.1% / Score >=3; risk 15%" - an event
    # rate per score, not a risk category with a boundary - which is why the
    # measures declare `NoBandsPublished`. The rates themselves are not authorless:
    # `_NO_BANDS_REASON` names `chk_028_02_d096a019` as their source, since that
    # chunk is where score 0's 4% exists at all. `definition` is that row, which
    # states the six criteria, the point rule and the event rates; `recommendation`
    # is the Class I, Level B for pre-operative risk assessment in
    # `tbl_ehac270-ILT2`, which the
    # guideline does not attach to the RCRI by name (Sec 4.1.1 recommends it on
    # accessibility grounds). No action is attached to an RCRI count anywhere.
    guideline = Guideline(
        episode="ehac270",
        definition="tbl_ehac270-T6",
        recommendation="tbl_ehac270-ILT2 (Class I, Level B, for pre-operative "
                       "risk assessment; no class assigned to the RCRI itself)",
        # The index this module implements is the 1999 derivation and prospective
        # validation. A correction to it exists (JAMA 1999;282:1663), but that letter
        # is not the source of the six items and their single point each.
        primary_publication=(
            "Lee TH, Marcantonio ER, Mangione CM, et al. Derivation and prospective "
            "validation of a simple index for prediction of cardiac risk of major "
            "noncardiac surgery. Circulation 1999;100(10):1043-1049. "
            "doi:10.1161/01.CIR.100.10.1043. PMID 10477528."
        ),
    )
    measures = (RCRI_POINTS, MACE_RISK_30D)
    headline = "rcri_points"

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
            "are defined, so both measures carry a null band and a standing "
            "warning says so; the estimate is the mace_risk_30d measure and "
            "its confidence interval is in the audit payload. For cardiac "
            "surgery use euroscore_ii."
        )

    def get_input_model(self) -> type[RcriInput]:
        return RcriInput

    def _compute(self, validated_input: RcriInput) -> Computation:
        """Grade the six criteria and look up the guideline event rate.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did:
        the same `criteria_present()` call, the same `sum`, the same
        `RISK_BY_SCORE[score]` lookup. What leaves is the result model and
        `_get_risk_level`, because the base owns the band triple and emits the
        standing warning from the `NoBandsPublished` declarations (design §10.1).

        `risk_pct` is handed over unrounded. Every published rate is already on
        this measure's 1 dp grid, so the base's round is a no-op and no value
        moves (design §6.3).
        """
        criteria = validated_input.criteria_present()
        score = sum(criteria.values())
        risk_pct, risk_ci = RISK_BY_SCORE[score]

        return Computation(
            values={
                "rcri_points": float(score),
                "mace_risk_30d": risk_pct,
            },
            audit=RcriAudit(
                criteria_present=criteria,
                mace_risk_ci=risk_ci,
                outcome_definition=OUTCOME_DEFINITION,
                model_auc=MODEL_AUC,
            ),
            warnings=self._warnings(validated_input, score),
        )

    @staticmethod
    def _warnings(validated_input: RcriInput, score: int) -> list[Warning]:
        """Flag the boundaries where the guideline and the primary source differ.

        The old first warning - "the guideline assigns no named risk categories,
        so risk_level is 'Not available'" - is gone: the base emits that
        disclosure from the two `NoBandsPublished` declarations, and a
        calculator that writes it itself is rejected outright (design §6.6).
        """
        warnings: list[Warning] = []

        if score == 0:
            warnings.append(
                Warning(
                    code="guideline_gap",
                    message=(
                        "The 4% estimate for score 0 comes from the Sec 4.1.1 prose "
                        "only (chk_028_02_d096a019); Table 6 prints no score-0 row. "
                        "It sits unusually close to the 6.0% the same guideline gives "
                        "for score 1, and is far "
                        "above the rate usually quoted for patients with no RCRI "
                        "criteria, so treat it as the least reliable number in the "
                        "model."
                    ),
                )
            )

        creatinine_mg_dl = validated_input.serum_creatinine_mg_dl
        if creatinine_mg_dl is not None and creatinine_mg_dl == CREATININE_THRESHOLD_MG_DL:
            warnings.append(
                Warning(
                    code="boundary_inclusiveness_disagrees",
                    message=(
                        "serum_creatinine_mg_dl is exactly 2.0, the threshold. ESC "
                        "Table 6 says '>=2 mg/dL' and the point was awarded, but Lee "
                        "1999 and MDCalc define the criterion as '>2 mg/dL (177 "
                        "umol/L)', which would not award it. One point either way."
                    ),
                )
            )
        umol = validated_input.serum_creatinine_umol_l
        if umol is not None and CREATININE_THRESHOLD_MG_DL * 88.4 - 0.5 <= umol <= CREATININE_THRESHOLD_MG_DL * 88.4 + 0.5:
            warnings.append(
                Warning(
                    code="boundary_inclusiveness_disagrees",
                    message=(
                        f"serum_creatinine_umol_l={umol} sits on the 176.8 umol/L "
                        "threshold (2.0 mg/dL). ESC Table 6 says '>=2 mg/dL' and the "
                        "point was awarded, but Lee 1999 and MDCalc say '>2 mg/dL "
                        "(177 umol/L)'. Note also that 177 and 176.8 umol/L are the "
                        "same threshold rounded differently."
                    ),
                )
            )

        if validated_input.surgery_category is SurgeryCategory.OTHER:
            warnings.append(
                Warning(
                    code="guideline_gap",
                    message=(
                        "surgery_category='other' scores 0 for the surgery criterion. "
                        "The RCRI counts only intraperitoneal, intrathoracic and "
                        "suprainguinal vascular surgery as high-risk. That is not the "
                        "same list as the 2022 ESC Table 5 'high surgical risk (>5%)' "
                        "column, which also includes oesophagectomy, pneumonectomy, "
                        "liver resection and symptomatic carotid stenting among "
                        "others - a patient can be RCRI 0 and still be having >5% "
                        "risk surgery."
                    ),
                )
            )

        return warnings
