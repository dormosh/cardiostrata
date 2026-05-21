"""EuroSCORE II risk calculator implementation.

EuroSCORE II predicts the risk of in-hospital mortality after major cardiac surgery.
"""

import math
from typing import Any, Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
from cardiomcp.core.registry import register_calculator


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
    renal_impairment: Annotated[
        Literal["creatinine_clearance_50_85", "creatinine_clearance_lt_50", "dialysis"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "creatinine_clearance_50_85",
        description="Renal impairment status",
    )
    extracardiac_arteriopathy: bool = Field(
        False, description="Extracardiac arteriopathy"
    )
    poor_mobility: bool = Field(
        False, description="Poor mobility"
    )
    previous_cardiac_surgery: bool = Field(
        False, description="Previous cardiac surgery"
    )
    chronic_lung_disease: bool = Field(
        False, description="Chronic lung disease"
    )
    active_endocarditis: bool = Field(
        False, description="Active endocarditis"
    )
    critical_preoperative_state: bool = Field(
        False, description="Critical preoperative state"
    )
    diabetes_on_insulin: bool = Field(
        False, description="Diabetes on insulin"
    )
    nyha_class: int = Field(..., ge=1, le=4, description="NYHA functional class (1-4)"
    )
    ccs_class_4_angina: bool = Field(
        False, description="CCS Class IV angina"
    )
    lv_function: Annotated[
        Literal["normal", "moderate", "poor", "very_poor"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "normal",
        description="Left ventricular function (normal, moderate, poor, very_poor)",
    )
    recent_mi: bool = Field(
        False, description="Recent myocardial infarction"
    )
    pulmonary_hypertension: Annotated[
        Literal["none", "moderate", "severe"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "none",
        description="Pulmonary hypertension (none, moderate, severe)",
    )
    urgency: Annotated[
        Literal["elective", "urgent", "emergency", "salvage"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "elective",
        description="Urgency of surgery (elective, urgent, emergency, salvage)",
    )
    weight_of_intervention: Annotated[
        Literal["single_non_cabg", "two_procedures", "three_procedures"],
        BeforeValidator(_normalize_string),
    ] = Field(
        "single_non_cabg",
        description="Weight of intervention",
    )
    surgery_on_thoracic_aorta: bool = Field(
        False, description="Surgery on thoracic aorta"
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
        age = validated_input.age
        gender = validated_input.gender
        renal_impairment = validated_input.renal_impairment
        extracardiac_arteriopathy = validated_input.extracardiac_arteriopathy
        poor_mobility = validated_input.poor_mobility
        previous_cardiac_surgery = validated_input.previous_cardiac_surgery
        chronic_lung_disease = validated_input.chronic_lung_disease
        active_endocarditis = validated_input.active_endocarditis
        critical_preoperative_state = validated_input.critical_preoperative_state
        diabetes_on_insulin = validated_input.diabetes_on_insulin
        nyha_class = validated_input.nyha_class
        ccs_class_4_angina = validated_input.ccs_class_4_angina
        lv_function = validated_input.lv_function
        recent_mi = validated_input.recent_mi
        pulmonary_hypertension = validated_input.pulmonary_hypertension
        urgency = validated_input.urgency
        weight_of_intervention = validated_input.weight_of_intervention
        surgery_on_thoracic_aorta = validated_input.surgery_on_thoracic_aorta

        beta_0 = -5.324537

        age_factor = 0.0
        if age > 60:
            age_factor = (age - 60) * 0.0285181

        gender_factor = 0.2196434 if gender == "female" else 0.0

        renal_factor = 0.0
        if renal_impairment == "creatinine_clearance_50_85":
            renal_factor = 0.303553
        elif renal_impairment == "creatinine_clearance_lt_50":
            renal_factor = 0.8592256
        elif renal_impairment == "dialysis":
            renal_factor = 0.6421508

        arteriopathy_factor = 0.5360256 if extracardiac_arteriopathy else 0.0
        mobility_factor = 0.2407181 if poor_mobility else 0.0
        prev_surgery_factor = 1.118599 if previous_cardiac_surgery else 0.0
        lung_disease_factor = 0.1886564 if chronic_lung_disease else 0.0
        endocarditis_factor = 0.6194522 if active_endocarditis else 0.0
        critical_state_factor = 1.086517 if critical_preoperative_state else 0.0
        diabetes_factor = 0.3542749 if diabetes_on_insulin else 0.0

        nyha_factor = 0.0
        if nyha_class == 2:
            nyha_factor = 0.1070545
        elif nyha_class == 3:
            nyha_factor = 0.2958358
        elif nyha_class == 4:
            nyha_factor = 0.5597929

        ccs4_factor = 0.2226147 if ccs_class_4_angina else 0.0

        lv_factor = 0.0
        if lv_function == "moderate":
            lv_factor = 0.3150652
        elif lv_function == "poor":
            lv_factor = 0.8084096
        elif lv_function == "very_poor":
            lv_factor = 0.9346919

        recent_mi_factor = 0.1528943 if recent_mi else 0.0

        ph_factor = 0.0
        if pulmonary_hypertension == "moderate":
            ph_factor = 0.1788899
        elif pulmonary_hypertension == "severe":
            ph_factor = 0.3491475

        urgency_factor = 0.0
        if urgency == "urgent":
            urgency_factor = 0.3174673
        elif urgency == "emergency":
            urgency_factor = 0.7039121
        elif urgency == "salvage":
            urgency_factor = 1.362947

        weight_factor = 0.0
        if weight_of_intervention == "single_non_cabg":
            weight_factor = 0.0062118
        elif weight_of_intervention == "two_procedures":
            weight_factor = 0.5521478
        elif weight_of_intervention == "three_procedures":
            weight_factor = 0.9724533

        aorta_surgery_factor = 0.6527205 if surgery_on_thoracic_aorta else 0.0

        log_odds = (
            beta_0
            + age_factor
            + gender_factor
            + renal_factor
            + arteriopathy_factor
            + mobility_factor
            + prev_surgery_factor
            + lung_disease_factor
            + endocarditis_factor
            + critical_state_factor
            + diabetes_factor
            + nyha_factor
            + ccs4_factor
            + lv_factor
            + recent_mi_factor
            + ph_factor
            + urgency_factor
            + weight_factor
            + aorta_surgery_factor
        )

        predicted_mortality = math.exp(log_odds) / (1 + math.exp(log_odds))
        risk_percent = predicted_mortality * 100

        # Determine risk level (arbitrary thresholds as none were provided in R code)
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
                "renal_impairment": renal_impairment,
                "extracardiac_arteriopathy": extracardiac_arteriopathy,
                "poor_mobility": poor_mobility,
                "previous_cardiac_surgery": previous_cardiac_surgery,
                "chronic_lung_disease": chronic_lung_disease,
                "active_endocarditis": active_endocarditis,
                "critical_preoperative_state": critical_preoperative_state,
                "diabetes_on_insulin": diabetes_on_insulin,
                "nyha_class": nyha_class,
                "ccs_class_4_angina": ccs_class_4_angina,
                "lv_function": lv_function,
                "recent_mi": recent_mi,
                "pulmonary_hypertension": pulmonary_hypertension,
                "urgency": urgency,
                "weight_of_intervention": weight_of_intervention,
                "surgery_on_thoracic_aorta": surgery_on_thoracic_aorta,
            },
        )

    @staticmethod
    def _get_risk_level(risk_percent: float) -> str:
        """Determine risk level based on risk percentage."""
        if risk_percent >= 10.0:
            return "high"
        elif risk_percent >= 5.0:
            return "moderate"
        else:
            return "low"