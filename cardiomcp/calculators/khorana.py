"""Khorana Risk Score for Venous Thromboembolism in Cancer Patients."""

from enum import StrEnum
from typing import Annotated, Any, Dict, Literal

from pydantic import BeforeValidator, Field

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType


# ── Cancer type enum ─────────────────────────────────────────────────────────

class CancerType(StrEnum):
    """Primary cancer types used in the Khorana Risk Score.

    Stomach and pancreas score 2 points (very high VTE risk).
    Lung, lymphoma, gynecologic, bladder, and testicular score 1 point (high VTE risk).
    All other cancers score 0 points.
    """

    STOMACH = "stomach"
    PANCREAS = "pancreas"
    LUNG = "lung"
    LYMPHOMA = "lymphoma"
    GYNECOLOGIC = "gynecologic"
    BLADDER = "bladder"
    TESTICULAR = "testicular"
    OTHER = "other"


def _normalize_cancer_type(v: Any) -> CancerType:
    """Normalize cancer type: case-insensitive, strip whitespace, map to enum."""
    if isinstance(v, CancerType):
        return v
    if isinstance(v, str):
        lower = v.strip().lower()
        try:
            return CancerType(lower)
        except ValueError:
            pass
    valid = ", ".join(member.value for member in CancerType)
    raise ValueError(
        f"Invalid cancer type '{v}'. Must be one of: {valid}"
    )


# ── Coefficient constants ────────────────────────────────────────────────────

VERY_HIGH_RISK_CANCERS: set[CancerType] = {
    CancerType.STOMACH,
    CancerType.PANCREAS,
}

HIGH_RISK_CANCERS: set[CancerType] = {
    CancerType.LUNG,
    CancerType.LYMPHOMA,
    CancerType.GYNECOLOGIC,
    CancerType.BLADDER,
    CancerType.TESTICULAR,
}


# ── Input model ──────────────────────────────────────────────────────────────

class KhoranaInput(CalculatorInput):
    """Input model for Khorana Risk Score calculator.

    Predicts risk of cancer-associated venous thromboembolism (VTE)
    based on primary cancer type and laboratory/clinical factors.

    Reference: Khorana AA, et al. J Clin Oncol. 2008;26(16):2755-2756.
    """

    cancer_type: Annotated[CancerType, BeforeValidator(_normalize_cancer_type)] = Field(
        ...,
        description=(
            "Primary cancer type. "
            "Stomach and pancreas score 2 points. "
            "Lung, lymphoma, gynecologic, bladder, and testicular score 1 point. "
            "All other cancers score 0 points."
        ),
    )

    platelet_count_x10e9_per_l: float = Field(
        ...,
        ge=0,
        description="Pre-chemotherapy platelet count in ×10^9/L (≥ 350 scores 1 point).",
    )

    hemoglobin_g_dl: float = Field(
        ...,
        ge=0,
        description="Hemoglobin level in g/dL (< 10 scores 1 point).",
    )

    leukocyte_count_x10e9_per_l: float = Field(
        ...,
        ge=0,
        description="Pre-chemotherapy leukocyte (WBC) count in ×10^9/L (> 11 scores 1 point).",
    )

    bmi_kg_m2: float = Field(
        ...,
        ge=0,
        description="Body mass index in kg/m² (≥ 35 scores 1 point).",
    )

    receiving_erythropoiesis_stimulating_agent: bool = Field(
        default=False,
        description=(
            "True if patient is receiving erythropoiesis-stimulating agents "
            "(e.g. epoetin alfa, darbepoetin alfa). Scores 1 point."
        ),
    )


# ── Calculator ───────────────────────────────────────────────────────────────

class KhoranaCalculator(BaseCalculator[KhoranaInput]):
    """Khorana Risk Score calculator for VTE in cancer patients.

    Predicts the risk of venous thromboembolism for cancer patients
    depending on type of cancer and other laboratory and clinical factors.
    Score ranges from 0 to 6.

    Risk Groups:
        - Low: Score 0 (0.3-0.8% 2.5-month VTE rate)
        - Intermediate: Score 1-2 (1.8-2.0% 2.5-month VTE rate)
        - High: Score >=3 (6.7-7.1% 2.5-month VTE rate)

    Reference: Khorana AA, et al. Development of a predictive model for thrombosis
    in cancer patients. J Clin Oncol. 2008;26(16):2755-2756.
    """

    @property
    def name(self) -> str:
        return "khorana"

    @property
    def description(self) -> str:
        return (
            "Khorana Risk Score predicts the risk of cancer-associated "
            "venous thromboembolism (VTE). Score ranges from 0 to 6. "
            "Higher scores indicate higher VTE risk. "
            "Low risk: 0, Intermediate risk: 1-2, High risk: >=3."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[KhoranaInput]:
        return KhoranaInput

    def _calculate_from_validated(self, validated_input: KhoranaInput) -> CalculatorResult:
        """Compute the Khorana Risk Score from validated input."""

        # Cancer site points
        if validated_input.cancer_type in VERY_HIGH_RISK_CANCERS:
            cancer_site_points = 2
        elif validated_input.cancer_type in HIGH_RISK_CANCERS:
            cancer_site_points = 1
        else:
            cancer_site_points = 0

        # Platelet count >= 350 ×10^9/L → 1 point
        platelet_points = 1 if validated_input.platelet_count_x10e9_per_l >= 350 else 0

        # Hemoglobin < 10 g/dL OR receiving ESA → 1 point
        hgb_esa_points = 1 if (
            validated_input.hemoglobin_g_dl < 10
            or validated_input.receiving_erythropoiesis_stimulating_agent
        ) else 0

        # Leukocyte count > 11 ×10^9/L → 1 point
        leukocyte_points = 1 if validated_input.leukocyte_count_x10e9_per_l > 11 else 0

        # BMI >= 35 kg/m² → 1 point
        bmi_points = 1 if validated_input.bmi_kg_m2 >= 35 else 0

        score = cancer_site_points + platelet_points + hgb_esa_points + leukocyte_points + bmi_points

        return CalculatorResult(
            score=score,
            score_type=self.score_unit,
            risk_level=self._get_risk_level(score, validated_input=validated_input),
        )

    def _get_risk_level(self, score: float, *, validated_input: KhoranaInput | None = None) -> str:
        """Determine risk level based on Khorana score.

        Risk Groups:
        - Low: Score 0 (0.3-0.8% 2.5-month VTE rate)
        - Intermediate: Score 1-2 (1.8-2.0% 2.5-month VTE rate)
        - High: Score >=3 (6.7-7.1% 2.5-month VTE rate)
        """
        if score == 0:
            return "low"
        elif score <= 2:
            return "intermediate"
        else:
            return "high"