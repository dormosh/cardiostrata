"""EuroSCORE II risk calculator implementation.

EuroSCORE II predicts the risk of in-hospital mortality after major cardiac surgery.
"""

import math
from typing import Any, Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
from cardiomcp.core.registry import register_calculator


# =========================================================
# EUROSCORE II MODEL COEFFICIENTS
# =========================================================
# Coefficients from Nashef et al. (EuroSCORE II, Eur J Cardiothorac Surg 2012)
# Each coefficient is the beta value added to the linear predictor (log odds).
# Reference categories (no coefficient added) are:
#   - gender: male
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

    # Gender (male = reference, 0)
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

    All clinical risk factors default to False (assume absent if not provided).
    """

    age: float = Field(..., ge=0, description="Patient age in years")
    gender: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female)",
    )
    nyha_class: int = Field(
        ..., ge=1, le=4,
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
        description="CCS class 4 angina (inability to perform any activity without angina or angina at rest)",
    )
    iddm: bool = Field(
        ...,
        description="Insulin-dependent diabetes mellitus",
    )
    extracardiac_arteriopathy: bool = Field(
        ...,
        description=(
            "One or more of: claudication; carotid occlusion or >50% stenosis "
            "(NASCE criteria); amputation for arterial disease; "
            "previous or planned intervention on abdominal aorta, limb arteries or carotids"
        ),
    )
    poor_mobility: bool = Field(
        ...,
        description="Severe impairment of mobility secondary to musculoskeletal or neurological dysfunction",
    )
    previous_cardiac_surgery: bool = Field(
        ...,
        description="One or more previous major cardiac operation involving opening the pericardium",
    )
    chronic_lung_disease: bool = Field(
        ...,
        description="Chronic pulmonary disease",
    )
    active_endocarditis: bool = Field(
        ...,
        description="Patients still on antibiotic treatment for endocarditis at the time of surgery",
    )
    critical_preoperative_state: bool = Field(
        ...,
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
        description=(
            "Left ventricular function: "
            "good (LVEF >=51%), moderate (LVEF 31-50%), "
            "poor (LVEF 21-30%), very_poor (LVEF <=20%)"
        ),
    )
    recent_mi: bool = Field(
        ...,
        description="Myocardial infarction within 90 days before operation",
    )
    pulmonary_hypertension: Annotated[
        Literal["none", "moderate", "severe"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "none",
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
        description=(
            "Extent of intervention relative to isolated CABG baseline: "
            "isolated_non_cabg (single non-CABG major procedure), "
            "two_major (e.g. CABG+AVR, CABG+MVR), "
            "three_or_more (e.g. AVR+MVR+CABG, aortic root replacement with AVR+coronary reimplantation)"
        ),
    )
    surgery_on_thoracic_aorta: bool = Field(
        ...,
        description="Surgery on the thoracic aorta",
    )


# =========================================================
# EUROSCORE II CALCULATOR
# =========================================================

@register_calculator("euroscore_ii")
class EuroscoreIICalculator(BaseCalculator[EuroscoreIIInput]):
    """EuroSCORE II risk calculator.

    Predicts risk of in-hospital mortality after major cardiac surgery.
    """

    @property
    def name(self) -> str:
        return "euroscore_ii"

    @property
    def description(self) -> str:
        return (
            "EuroSCORE II predicts the risk of in-hospital mortality after major "
            "cardiac surgery based on various clinical and surgical factors."
        )

    def get_input_model(self) -> type[EuroscoreIIInput]:
        return EuroscoreIIInput

    def _calculate_from_validated(
        self, validated_input: EuroscoreIIInput
    ) -> CalculatorResult:
        """Compute the EuroSCORE II risk from validated input."""
        c = _EUROSCORE_II_COEFFICIENTS

        age = validated_input.age
        gender = validated_input.gender
        nyha_class = validated_input.nyha_class
        ccs_class_4 = validated_input.ccs_class_4
        iddm = validated_input.iddm
        extracardiac_arteriopathy = validated_input.extracardiac_arteriopathy
        poor_mobility = validated_input.poor_mobility
        previous_cardiac_surgery = validated_input.previous_cardiac_surgery
        chronic_lung_disease = validated_input.chronic_lung_disease
        active_endocarditis = validated_input.active_endocarditis
        critical_preoperative_state = validated_input.critical_preoperative_state
        renal_dysfunction = validated_input.renal_dysfunction
        lv_function = validated_input.lv_function
        recent_mi = validated_input.recent_mi
        pulmonary_hypertension = validated_input.pulmonary_hypertension
        urgency_of_procedure = validated_input.urgency_of_procedure
        weight_of_procedure = validated_input.weight_of_procedure
        surgery_on_thoracic_aorta = validated_input.surgery_on_thoracic_aorta

        # Age: coefficient applied per year above 60
        age_factor = max(1, int(age) - 59) * c["age_per_year_above_60"]

        # Gender (male = reference)
        gender_factor = c["female_sex"] if gender == "female" else 0.0

        # NYHA class (1 = reference)
        nyha_factor = {
            2: c["nyha_2"],
            3: c["nyha_3"],
            4: c["nyha_4"],
        }.get(nyha_class, 0.0)

        # Binary risk factors
        ccs4_factor = c["ccs_class_4"] if ccs_class_4 else 0.0
        diabetes_factor = c["iddm"] if iddm else 0.0
        arteriopathy_factor = c["extracardiac_arteriopathy"] if extracardiac_arteriopathy else 0.0
        mobility_factor = c["poor_mobility"] if poor_mobility else 0.0
        prev_surgery_factor = c["previous_cardiac_surgery"] if previous_cardiac_surgery else 0.0
        lung_disease_factor = c["chronic_lung_disease"] if chronic_lung_disease else 0.0
        endocarditis_factor = c["active_endocarditis"] if active_endocarditis else 0.0
        critical_state_factor = c["critical_preoperative_state"] if critical_preoperative_state else 0.0
        recent_mi_factor = c["recent_mi"] if recent_mi else 0.0
        aorta_surgery_factor = c["surgery_thoracic_aorta"] if surgery_on_thoracic_aorta else 0.0

        # Renal dysfunction (cc_gt_85 = reference)
        renal_factor = {
            "cc_51_85": c["renal_cc_51_85"],
            "cc_le_50": c["renal_cc_le_50"],
            "dialysis": c["renal_dialysis"],
        }.get(renal_dysfunction, 0.0)

        # LV function (good = reference)
        lv_factor = {
            "moderate": c["lv_moderate"],
            "poor": c["lv_poor"],
            "very_poor": c["lv_very_poor"],
        }.get(lv_function, 0.0)

        # Pulmonary hypertension (none = reference)
        ph_factor = {
            "moderate": c["ph_moderate"],
            "severe": c["ph_severe"],
        }.get(pulmonary_hypertension, 0.0)

        # Urgency of procedure (elective = reference)
        urgency_factor = {
            "urgent": c["urgency_urgent"],
            "emergency": c["urgency_emergency"],
            "salvage": c["urgency_salvage"],
        }.get(urgency_of_procedure, 0.0)

        # Weight of procedure
        weight_factor = {
            "isolated_non_cabg": c["weight_isolated_non_cabg"],
            "two_major": c["weight_two_major"],
            "three_or_more": c["weight_three_or_more"],
        }.get(weight_of_procedure, 0.0)

        # Compute log odds (linear predictor)
        log_odds = (
            c["beta_0"]
            + age_factor
            + gender_factor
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

        # Determine risk level
        risk_level = self._get_risk_level(risk_percent)

        return CalculatorResult(
            score=round(risk_percent, 2),
            risk_level=risk_level,
            metadata={
                "risk_percent": round(risk_percent, 2),
                "risk_probability": round(predicted_mortality, 6),
                "log_odds": round(log_odds, 6),
                "age": age,
                "gender": gender,
                "nyha_class": nyha_class,
                "ccs_class_4": ccs_class_4,
                "iddm": iddm,
                "extracardiac_arteriopathy": extracardiac_arteriopathy,
                "poor_mobility": poor_mobility,
                "previous_cardiac_surgery": previous_cardiac_surgery,
                "chronic_lung_disease": chronic_lung_disease,
                "active_endocarditis": active_endocarditis,
                "critical_preoperative_state": critical_preoperative_state,
                "renal_dysfunction": renal_dysfunction,
                "lv_function": lv_function,
                "recent_mi": recent_mi,
                "pulmonary_hypertension": pulmonary_hypertension,
                "urgency_of_procedure": urgency_of_procedure,
                "weight_of_procedure": weight_of_procedure,
                "surgery_on_thoracic_aorta": surgery_on_thoracic_aorta,
            },
        )

    @staticmethod
    def _get_risk_level(risk_percent: float) -> str:
        """Determine risk level and return a patient-friendly description.

        Returns a string such as:
        "Based on the information you have provided, if 100 people with a similar
        condition had a similar operation, 4 to 5 may be expected to die, whereas
        95 to 96 would be expected to survive. Your EuroSCORE is 4.83%.
        Risk level: low."
        """
        # Determine risk category
        if risk_percent >= 10.0:
            level = "high"
        elif risk_percent >= 5.0:
            level = "moderate"
        else:
            level = "low"

        # Compute expected deaths/survivors out of 100
        deaths_low = max(0, int(math.floor(risk_percent)))
        deaths_high = min(100, int(math.ceil(risk_percent)))
        survivors_high = 100 - deaths_low
        survivors_low = 100 - deaths_high

        # Build human-readable ranges (avoid "4 to 4" when risk is a whole number)
        if deaths_low == deaths_high:
            deaths_str = str(deaths_low)
            survivors_str = str(survivors_high)
        else:
            deaths_str = f"{deaths_low} to {deaths_high}"
            survivors_str = f"{survivors_low} to {survivors_high}"

        return (
            f"Based on the information you have provided, if 100 people with a similar "
            f"condition had a similar operation, {deaths_str} may be expected to die, "
            f"whereas {survivors_str} would be expected to survive. "
            f"Your EuroSCORE is {risk_percent:.2f}%. "
            f"Risk level: {level}."
        )
