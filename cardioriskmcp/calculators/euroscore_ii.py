"""EuroSCORE II risk calculator implementation.

EuroSCORE II predicts the risk of in-hospital mortality after major cardiac surgery.

One measure is returned: `in_hospital_mortality_pct`, the in-hospital mortality risk
in percent at 2 dp. The deleted `_get_risk_level` compared the **unrounded** value
against `> 8`, so a raw 8.004% printed `8.0` and reported `high` — a payload whose
own `band_thresholds` said the opposite. The published rule is high **>8%**, the
measure is reported on a 2 dp grid, so the `high` rung is declared `at_least=8.01`
and the base bands the rounded value (design §6.3, §6.3.1). This is the corpus's
reference case for that convention, and the only calculator whose band assignment
moves downward as a result.

**Band provenance (plan Task 6).** One ESC node prints one EuroSCORE II number:
`ehaf194` Recommendation Table 4 footnote ᴅ defines "low surgical risk" as
"STS-PROM … and EuroSCORE II … <4%", so `moderate` starting at 4.0 is that ceiling
seen from below. No **2025** text prints an 8% EuroSCORE II cut-off, and no node prints the 8.01 floor
this ladder uses. The 2021 editions print the outer pair jointly: `ehaf194`
Recommendation Table 4's 2021 column carries "STS-PROM/EuroSCORE II >8%" for TAVI and
"<4%" for low surgical risk, as does `ehab395` Figure 4 (`fig_ehab395-f4`) and the
2021 heart failure guideline's TAVI threshold (`ehab368` Sec 12.3.1,
`chk_103_02_92555a7c`). All three are superseded by the 2025 age, morphology and
anatomy rule. The **intermediate** `4-8%` tier belongs to a different score:
`ehae177` Sec 4.4.4 (`chk_050_01_7bf4125b`) states it for STS-PROM alone, in a
guideline that prefers STS-PROM over EuroSCORE II. `ehy394` Sec 5.3.1 (`chk_030_02_01178252`) says outright
that "there are no established cut-offs for low predicted surgical mortality based on
the EuroSCORE II or STS score", and `ehaf194` Sec 5.2 (`chk_023_01_1a65491a`) that in
patients considered for TAVI these scores "tend to overestimate the risk of events" —
the population where a >8% reading was ever used. `guideline.bands` carries that split
and every result carries a standing `guideline_gap` warning saying the same, because
the ladder is kept for triage, not re-derived from a source that denies it.

This module contains no clamp, so design §9.4 leaves only the value branch of the
disclosure: a reported value at or above 95% is named by a `saturation_risk`
warning. The logistic form asymptotes toward 100, so a value in that region says
the linear predictor has left the fitted range, not that a limit was applied. The
migration sweep's top reported value is 99.75% and the salvage patient in the
migration guard's samples reports 99.49%.

References:
    - Nashef et al. EuroSCORE II. Eur J Cardiothorac Surg 2012;41(4):737-744.
    - Praz F, et al. 2025 ESC/EACTS Guidelines for the management of valvular heart
      disease. Eur Heart J - Valvular and Structural Heart Disease 2025;1(1):xwag001
      (Table ILT4: the <4% EuroSCORE II threshold for low surgical risk).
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
# EUROSCORE II MODEL COEFFICIENTS
# =========================================================
# Coefficients from Nashef et al. (EuroSCORE II, Eur J Cardiothorac Surg 2012)
# Each coefficient is the beta value added to the linear predictor (log odds).
# Reference categories (no coefficient added) are:
#   - sex: male
#   - nyha_class: 1
#   - renal_dysfunction: cc_gt_85 (normal)
#   - lv_function: good
#   - pulmonary_hypertension: none
#   - urgency_of_procedure: elective

_EUROSCORE_II_COEFFICIENTS: Dict[str, float] = {
    # Intercept
    "beta_0": -5.324537,

    # Age: applied per year above 60
    "age_per_year_above_60": 0.0285181,

    # Sex (male = reference, 0)
    "female_sex": 0.2196434,

    # NYHA class (1 = reference, 0)
    "nyha_2": 0.1070545,
    "nyha_3": 0.2958358,
    "nyha_4": 0.5597929,

    # Binary risk factors (0 if absent)
    "ccs_class_4": 0.2226147,
    "iddm": 0.3542749,
    "extracardiac_arteriopathy": 0.5360268,
    "poor_mobility": 0.2407181,
    "previous_cardiac_surgery": 1.118599,
    "chronic_lung_disease": 0.1886564,
    "active_endocarditis": 0.6194522,
    "critical_preoperative_state": 1.086517,
    "recent_mi": 0.1528943,
    "surgery_thoracic_aorta": 0.6527205,

    # Renal dysfunction (cc_gt_85 = reference, 0)
    "renal_cc_51_85": 0.303553,
    "renal_cc_le_50": 0.8592256,
    "renal_dialysis": 0.6421508,

    # LV function (good = reference, 0)
    "lv_moderate": 0.3150652,
    "lv_poor": 0.8084096,
    "lv_very_poor": 0.9346919,

    # Pulmonary hypertension (none = reference, 0)
    "ph_moderate": 0.1788899,
    "ph_severe": 0.3491475,

    # Urgency of procedure (elective = reference, 0)
    "urgency_urgent": 0.3174673,
    "urgency_emergency": 0.7039121,
    "urgency_salvage": 1.362947,

    # Weight of procedure
    "weight_isolated_non_cabg": 0.0062118,
    "weight_two_major": 0.5521478,
    "weight_three_or_more": 0.9724533,
}


# =========================================================
# NORMALIZERS
# =========================================================

def _normalize_string(v: Any) -> str:
    """Normalize string fields: case-insensitive, replaces spaces/hyphens with underscores."""
    if isinstance(v, str):
        return v.strip().lower().replace(" ", "_").replace("-", "_")
    return str(v).lower()


# =========================================================
# EUROSCORE II INPUT MODEL
# =========================================================

class EuroscoreIIInput(CalculatorInput):
    """Input model for EuroSCORE II risk calculator.

    """

    age: float = Field(..., ge=0, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
    nyha_class: int = Field(
        ..., ge=1, le=4,
        title="NYHA class",
        description=(
            "NYHA classification for dyspnoea: "
            "1 (no symptoms on moderate exertion), "
            "2 (symptoms on moderate exertion), "
            "3 (symptoms on light exertion), "
            "4 (symptoms at rest)"
        ),
    )
    ccs_class_4: bool = Field(
        ...,
        title="CCS class 4 angina",
        description="CCS class 4 angina (inability to perform any activity without angina or angina at rest)",
    )
    iddm: bool = Field(
        ...,
        title="Insulin-dependent diabetes mellitus",
        description="Insulin-dependent diabetes mellitus",
    )
    extracardiac_arteriopathy: bool = Field(
        ...,
        title="Extracardiac arteriopathy",
        description=(
            "One or more of: claudication; carotid occlusion or >50% stenosis "
            "(NASCE criteria); amputation for arterial disease; "
            "previous or planned intervention on abdominal aorta, limb arteries or carotids"
        ),
    )
    poor_mobility: bool = Field(
        ...,
        title="Severe impairment of mobility",
        description="Severe impairment of mobility secondary to musculoskeletal or neurological dysfunction",
    )
    previous_cardiac_surgery: bool = Field(
        ...,
        title="Previous cardiac surgery",
        description="One or more previous major cardiac operation involving opening the pericardium",
    )
    chronic_lung_disease: bool = Field(
        ...,
        title="Chronic pulmonary disease",
        description="Chronic pulmonary disease",
    )
    active_endocarditis: bool = Field(
        ...,
        title="Active endocarditis",
        description="Patients still on antibiotic treatment for endocarditis at the time of surgery",
    )
    critical_preoperative_state: bool = Field(
        ...,
        title="Critical preoperative state",
        description=(
            "Any of the following occurring preoperatively in the same hospital admission: "
            "VT/VF or aborted sudden death; cardiac massage; ventilation before arrival in OR; "
            "inotropes; IABP or ventricular-assist device before arrival in OR; "
            "acute renal failure (anuria or oliguria <10 ml/h)"
        ),
    )
    renal_dysfunction: Annotated[
        Literal["cc_gt_85", "cc_51_85", "cc_le_50", "dialysis"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "cc_gt_85",
        title="Renal function",
        description=(
            "Renal function assessed by creatinine clearance (Cockcroft-Gault): "
            "cc_gt_85 (CC >85 ml/min, normal), "
            "cc_51_85 (CC 51-85 ml/min, mild impairment), "
            "cc_le_50 (CC <=50 ml/min, significant impairment), "
            "dialysis (on dialysis regardless of serum creatinine)"
        ),
    )
    lv_function: Annotated[
        Literal["good", "moderate", "poor", "very_poor"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "good",
        title="Left ventricular function",
        description=(
            "Left ventricular function: "
            "good (LVEF >=51%), moderate (LVEF 31-50%), "
            "poor (LVEF 21-30%), very_poor (LVEF <=20%)"
        ),
    )
    recent_mi: bool = Field(
        ...,
        title="Recent myocardial infarction",
        description="Myocardial infarction within 90 days before operation",
    )
    pulmonary_hypertension: Annotated[
        Literal["none", "moderate", "severe"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "none",
        title="Pulmonary artery systolic pressure",
        description=(
            "Pulmonary artery systolic pressure: "
            "none (<31 mmHg), moderate (31-54 mmHg), severe (>=55 mmHg)"
        ),
    )
    urgency_of_procedure: Annotated[
        Literal["elective", "urgent", "emergency", "salvage"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "elective",
        title="Urgency of procedure",
        description=(
            "Urgency of procedure: "
            "elective (routine admission), "
            "urgent (not electively admitted but requires surgery on current admission), "
            "emergency (operation before next working day), "
            "salvage (CPR en route to OR or before induction of anaesthesia)"
        ),
    )
    weight_of_procedure: Annotated[
        Literal["isolated_non_cabg", "two_major", "three_or_more"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "isolated_non_cabg",
        title="Weight of procedure",
        description=(
            "Extent of intervention relative to isolated CABG baseline: "
            "isolated_non_cabg (single non-CABG major procedure), "
            "two_major (e.g. CABG+AVR, CABG+MVR), "
            "three_or_more (e.g. AVR+MVR+CABG, aortic root replacement with AVR+coronary reimplantation)"
        ),
    )
    surgery_on_thoracic_aorta: bool = Field(
        ...,
        title="Surgery on the thoracic aorta",
        description="Surgery on the thoracic aorta",
    )


# =========================================================
# MEASURE DECLARATION (design §6.1, §10.2; plan Appendix A)
# =========================================================

# Appendix A fixes the key (`in_hospital_mortality_pct`), the horizon
# (`in_hospital`), the 2 dp precision and the ladder `low`/None - `moderate`/4.0 -
# `high`/8.01. The 8.01 floor is the guideline's strict `>8%` stated on the 2 dp
# grid the measure is reported on (design §6.3); it is not a typo for 8.0.
IN_HOSPITAL_MORTALITY_PCT = MeasureSpec(
    key="in_hospital_mortality_pct",
    label="Risk of in-hospital mortality after major cardiac surgery",
    unit="percent",
    direction="higher_is_worse",
    horizon="in_hospital",
    outcome="in_hospital_mortality",
    precision=2,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="moderate", at_least=4.0),
            Band(slug="high", at_least=8.01),
        ]
    ),
    # No action is declared on this rung. The one candidate — "TAVI is recommended
    # in older patients (>=75 years), or in those who are high risk (STS-PROM/
    # EuroSCORE II >8%) or unsuitable for surgery" (Class I, Level A) — is quoted
    # from the **2021 column** of `tbl_ehaf194-T4`, the 2025 guideline's "Revised
    # recommendations" change table. The 2025 column replaces it with "TAVI is
    # recommended in patients >=70 years of age with tricuspid AV stenosis, if the
    # anatomy is suitable": age, valve morphology and anatomy, and no surgical-risk
    # percentage at all. Firing a clinical action off a recommendation the current
    # guideline withdrew is why this rung keeps its band and loses its action.
    # The mirror row, "SAVR is recommended in patients <70 years of age, if the
    # surgical risk is low" (Class I, Level B; footnote ᴅ defines low surgical risk
    # as STS-PROM *and* EuroSCORE II <4%), is a ceiling, and the escalation-only
    # ladder (design §7) has no ceiling form.
    #
    # `actions` is left unset rather than set to `[]`: base.py keeps `null` meaning
    # "this measure declares no action ladder", and an empty list would claim a
    # ladder whose thresholds this value happened not to cross.
    actions=None,
)


# Design §9.4's shared saturation threshold: a logistic estimate at or above this
# value marks an input combination outside the range the model was fitted to, not a
# measurable difference from a lower-risk patient.
_SATURATION_WARNING_PCT = 95.0


def _band_ladder_gap_warning() -> Warning:
    """The standing disclosure that this ladder is weaker than its three rungs look.

    A banded measure tells the caller the categories are published. For EuroSCORE II
    they are not: `ehy394` Sec 5.3.1 (`chk_030_02_01178252`) states that no
    established cut-offs exist for this score's predicted surgical mortality, and the
    one number the declared episode does print (`ehaf194` Recommendation Table 4
    footnote ᴅ) is a <4% ceiling, not a three-rung ladder. `guideline_gap` is the
    right code rather than `scales_disagree`: no two ESC sources disagree here, the
    corpus is simply silent about the middle and high rungs - and where it does
    speak about them (`ehab368` Sec 12.3.1), it is superseded text about a
    population the score measures worst, which `ehaf194` Sec 5.2
    (`chk_023_01_1a65491a`) records as overestimated by surgical risk scores.
    """
    return Warning(
        code="guideline_gap",
        message=(
            "Only one EuroSCORE II cut-off is printed by the live guideline, and it "
            "is a ceiling: tbl_ehaf194-ILT4 footnote \u1d05 defines low surgical "
            "risk as STS-PROM and EuroSCORE II <4%. chk_030_02_01178252 states that "
            "'There are no established cut-offs for low predicted surgical mortality "
            "based on the EuroSCORE II or STS score'. The 4-8% intermediate tier "
            "this ladder resembles is printed for STS-PROM alone "
            "(chk_050_01_7bf4125b); the <4% and >8% pair was printed for "
            "'STS-PROM/EuroSCORE II' together in the 2021 editions "
            "(tbl_ehaf194-T4's 2021 column, fig_ehab395-f4, chk_103_02_92555a7c), "
            "which the 2025 guideline superseded with an age/morphology/anatomy "
            "rule, and "
            "chk_023_01_1a65491a warns that surgical risk scores tend to "
            "overestimate risk in patients considered for TAVI - the population that "
            "reading was aimed at. Read `moderate` and `high` as this calculator's "
            "triage, not as ESC categories."
        ),
    )


def _saturation_disclosures(reported_value: float) -> list[Warning]:
    """The §9.4 disclosure for a saturated value, or none below the threshold.

    Only the value branch exists here. §9.4 keys the disclosure on the number the
    caller is shown rather than on the presence of a `min`/`max`, and this module
    has no clamp: `exp(L) / (1 + exp(L))` is confined to `(0, 1)` for every linear
    predictor, so there is no guard that could bite and no `result_clamped` to
    emit. The message says the equation has run out of dynamic range, not that a
    limit was applied — a reader who infers "the software capped my number" draws
    the wrong conclusion from one who is told "the software cannot measure this
    high".
    """
    if reported_value < _SATURATION_WARNING_PCT:
        return []
    return [
        Warning(
            code="saturation_risk",
            message=(
                f"{IN_HOSPITAL_MORTALITY_PCT.key}: predicted risk is at or above "
                f"{_SATURATION_WARNING_PCT:g}%. No limit was applied to this "
                "number: `exp(L) / (1 + exp(L))` is confined to (0, 1) and "
                "asymptotes toward 100 as the log-odds sum grows, so a value this "
                "high marks an input combination outside the range the model was "
                "fitted to rather than a measurable difference from a patient at "
                "90%. The published bands stop at 8%, so the figure carries no "
                "discriminating power beyond `high`. Do not read it as a treatment "
                "decision threshold."
            ),
        )
    ]


# =========================================================
# EUROSCORE II CALCULATOR
# =========================================================

class EuroscoreIICalculator(BaseCalculator[EuroscoreIIInput]):
    """EuroSCORE II risk calculator.

    Predicts risk of in-hospital mortality after major cardiac surgery and returns
    it as one measure, `in_hospital_mortality_pct`, banded `low` / `moderate` /
    `high` against the 4% and 8% thresholds the 2025 ESC/EACTS VHD guideline uses
    to define low surgical risk.
    """

    # Audit §3 records the episode as `ehab395` / `ehaf194`: the score is endorsed
    # in the 2021 VHD guideline (Sec 3.3.1) and in the 2025 edition (Sec 5.2).
    # `ehaf194` is the current edition, so it is the episode. Task 29 read the
    # nodes and split the two citations the old single node conflated:
    # `tbl_ehaf194-T4` ("Revised recommendations") is the only node that prints
    # both boundaries - `>8%` and `<4%` - so it is the bands node, and
    # `tbl_ehaf194-ILT4` ("Recommendations on indications for intervention in
    # symptomatic and asymptomatic severe aortic stenosis") is the recommendation
    # node, whose Class I, Level B row "SAVR is recommended in patients <70 years
    # of age, if the surgical risk is low" is defined by its footnote "Surgical
    # risk based on STS-PROM ... and EuroSCORE II ... <4%". Both ids were written
    # without their `tbl_` prefix; bare `ehaf194-ILT4` is not a node id in the
    # graph. `definition` names the node that states what the score is and where
    # it lives (`chk_023_01_1a65491a`: "The European System for Cardiac Operative
    # Risk Evaluation II (EuroSCORE II) (https://www.euroscore.org) ... are the
    # most commonly used scoring systems to estimate surgical risk"); no node
    # lists its variables, so the primary publication stays the Nashef 2012 paper
    # the coefficient table comes from.
    # Task 29 read `ehaf194` and split one citation into two; the verification pass
    # of 2026-10-15 moved the band citation again. `tbl_ehaf194-ILT4` footnote ᴅ is
    # the live definition of the `<4%` boundary. `tbl_ehaf194-T4` is the "Revised
    # recommendations" change table: it prints both the 2021 and the 2025 form of
    # the AS mode-of-intervention rows, and the `>8%` figure belongs to the 2021
    # column only, so it is named as superseded wherever it is cited. No node in
    # the episode assigns a class to *using* EuroSCORE II: `chk_023_01_1a65491a`
    # calls it "the most common" risk model, ungraded, and the Class I, Level B row
    # in ILT4 has SAVR as its subject, not the score.
    guideline = Guideline(
        episode="ehaf194",
        definition="chk_023_01_1a65491a",
        bands=(
            "tbl_ehaf194-ILT4 footnote \u1d05 prints one EuroSCORE II number, a "
            "ceiling: 'Surgical risk based on STS-PROM … and EuroSCORE II … <4% and "
            "Heart Team assessment' (the elisions are the two calculator URLs the "
            "footnote links); this ladder's `moderate` floor at 4.0 is that ceiling "
            "read from below. No 2025 text prints an 8% EuroSCORE II cut-off and no "
            "node prints this ladder's 8.01. The 2021 editions print the outer pair "
            "for both scores at once: tbl_ehaf194-T4's 2021 column 'STS-PROM/"
            "EuroSCORE II >8%' (TAVI) and '<4%' (low surgical risk), fig_ehab395-f4 "
            "(ehab395, 2021 ESC/EACTS VHD) and chk_103_02_92555a7c (ehab368 Sec "
            "12.3.1, 2021 heart failure) - all superseded by the 2025 "
            "age/morphology/anatomy rule. The intermediate 4-8% tier is printed for "
            "STS-PROM alone (chk_050_01_7bf4125b, ehae177 Sec 4.4.4), and "
            "chk_030_02_01178252 (ehy394 Sec 5.3.1) states there are no established "
            "EuroSCORE II cut-offs at all, so the middle and high rungs are this "
            "module's triage, disclosed by a standing guideline_gap warning"
        ),
        recommendation=(
            "tbl_ehaf194-ILT4 (Class I, Level B — the grade attaches to 'SAVR is "
            "recommended in patients <70 years of age, if the surgical risk is "
            "low', not to using the score; no node assigns a class to the score "
            "itself). The '>8%' TAVI threshold is tbl_ehaf194-T4's 2021 column, "
            "superseded in 2025 by an age/morphology/anatomy rule with no "
            "surgical-risk percentage"
        ),
        primary_publication=(
            "Nashef SA, Roques F, Sharples LD, Nilsson J, Smith C, Goldstone AR, "
            "Lockowandt U. EuroSCORE II. Eur J Cardiothorac Surg 2012;41(4):734-744; "
            "discussion 744-745. doi:10.1093/ejcts/ezs043. PMID 22378855."
        ),
    )
    measures = (IN_HOSPITAL_MORTALITY_PCT,)
    headline = "in_hospital_mortality_pct"

    @property
    def name(self) -> str:
        return "euroscore_ii"

    @property
    def description(self) -> str:
        return (
            "EuroSCORE II predicts the risk of in-hospital mortality after major "
            "cardiac surgery based on various clinical and surgical factors. The "
            "result is one measure, in_hospital_mortality_pct, banded low (<4%) / "
            "moderate (4-8%) / high (>8%)."
        )

    def get_input_model(self) -> type[EuroscoreIIInput]:
        return EuroscoreIIInput

    def _compute(self, validated_input: EuroscoreIIInput) -> Computation:
        """Compute the EuroSCORE II risk from validated input.

        The arithmetic is untouched by the migration: the same coefficient table,
        the same `max(1, int(age) - 59)` age term, the same log-odds sum and the
        same logistic function. What leaves is the `round(risk_percent, 2)` and the
        `_get_risk_level` branch, because the base rounds to the declared 2 dp
        precision and bands the rounded value (design §10.1, §6.3.1). Two warnings
        leave here: the standing disclosure that the middle and high rungs have no
        ESC source, and the §9.4 saturation disclosure, read off the value the
        caller is shown rather than off a clamp, because this module has no clamp.
        """
        c = _EUROSCORE_II_COEFFICIENTS

        # Age: coefficient applied per year above 60
        age_factor = max(1, int(validated_input.age) - 59) * c["age_per_year_above_60"]

        # Sex (male = reference)
        sex_factor = c["female_sex"] if validated_input.sex == "female" else 0.0

        # NYHA class (1 = reference)
        nyha_factor = {
            2: c["nyha_2"],
            3: c["nyha_3"],
            4: c["nyha_4"],
        }.get(validated_input.nyha_class, 0.0)

        # Binary risk factors
        ccs4_factor = c["ccs_class_4"] if validated_input.ccs_class_4 else 0.0
        diabetes_factor = c["iddm"] if validated_input.iddm else 0.0
        arteriopathy_factor = c["extracardiac_arteriopathy"] if validated_input.extracardiac_arteriopathy else 0.0
        mobility_factor = c["poor_mobility"] if validated_input.poor_mobility else 0.0
        prev_surgery_factor = c["previous_cardiac_surgery"] if validated_input.previous_cardiac_surgery else 0.0
        lung_disease_factor = c["chronic_lung_disease"] if validated_input.chronic_lung_disease else 0.0
        endocarditis_factor = c["active_endocarditis"] if validated_input.active_endocarditis else 0.0
        critical_state_factor = c["critical_preoperative_state"] if validated_input.critical_preoperative_state else 0.0
        recent_mi_factor = c["recent_mi"] if validated_input.recent_mi else 0.0
        aorta_surgery_factor = c["surgery_thoracic_aorta"] if validated_input.surgery_on_thoracic_aorta else 0.0

        # Renal dysfunction (cc_gt_85 = reference)
        renal_factor = {
            "cc_51_85": c["renal_cc_51_85"],
            "cc_le_50": c["renal_cc_le_50"],
            "dialysis": c["renal_dialysis"],
        }.get(validated_input.renal_dysfunction, 0.0)

        # LV function (good = reference)
        lv_factor = {
            "moderate": c["lv_moderate"],
            "poor": c["lv_poor"],
            "very_poor": c["lv_very_poor"],
        }.get(validated_input.lv_function, 0.0)

        # Pulmonary hypertension (none = reference)
        ph_factor = {
            "moderate": c["ph_moderate"],
            "severe": c["ph_severe"],
        }.get(validated_input.pulmonary_hypertension, 0.0)

        # Urgency of procedure (elective = reference)
        urgency_factor = {
            "urgent": c["urgency_urgent"],
            "emergency": c["urgency_emergency"],
            "salvage": c["urgency_salvage"],
        }.get(validated_input.urgency_of_procedure, 0.0)

        # Weight of procedure
        weight_factor = {
            "isolated_non_cabg": c["weight_isolated_non_cabg"],
            "two_major": c["weight_two_major"],
            "three_or_more": c["weight_three_or_more"],
        }.get(validated_input.weight_of_procedure, 0.0)

        # Compute log odds (linear predictor)
        log_odds = (
            c["beta_0"]
            + age_factor
            + sex_factor
            + nyha_factor
            + ccs4_factor
            + diabetes_factor
            + arteriopathy_factor
            + mobility_factor
            + prev_surgery_factor
            + lung_disease_factor
            + endocarditis_factor
            + critical_state_factor
            + renal_factor
            + lv_factor
            + recent_mi_factor
            + ph_factor
            + urgency_factor
            + weight_factor
            + aorta_surgery_factor
        )

        # Convert log odds to probability via logistic function
        predicted_mortality = math.exp(log_odds) / (1 + math.exp(log_odds))
        risk_percent = predicted_mortality * 100

        return Computation(
            values={"in_hospital_mortality_pct": risk_percent},
            warnings=[
                _band_ladder_gap_warning(),
                *_saturation_disclosures(
                    round(risk_percent, IN_HOSPITAL_MORTALITY_PCT.precision)
                ),
            ],
        )
        
