"""LMNA-Risk VTA calculator implementation.

Estimates the 5-year risk of life-threatening ventricular tachyarrhythmias
(VTA) in patients with LMNA gene mutations (laminopathies).

Reference:
    Wahbi et al. Development and Validation of a New Risk Prediction Score
    for Life-Threatening Ventricular Tachyarrhythmias in Laminopathies.
    Circulation. 2019 Jul 23;140(4):293-302.
"""

import math
from typing import Annotated, Dict, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    CalculatorResult,
    ScoreType,
    normalize_sex,
)

# Model coefficients extracted from the official calculator
# https://lmna-risk-vta.fr/

_LMNA_RISK_VTA_COEFFICIENTS: Dict[str, float] = {
    "sex_male": 0.51573542,
    "non_missense_mutation": 0.56318475,
    "avblock_1st_degree": 0.85513823,
    "avblock_high_degree": 1.05127326,
    "nsvt": 0.76692653,
    "lvef": 0.01949484,
    "baseline_survival_5yr": 0.8884505,
}

_AVBLOCK_VALUES = ("absent", "1st_degree", "high_degree")


def _normalize_av_block(v: str) -> str:
    """Normalize AV block field to one of the valid categories."""
    if isinstance(v, str):
        lower = v.strip().lower()
        if lower in ("absent", "none", "no"):
            return "absent"
        if lower in ("1st_degree", "1st degree", "1st-degree", "first_degree", "first degree", "1"):
            return "1st_degree"
        if lower in ("high_degree", "high degree", "high-degree", "2nd_degree", "3rd_degree", "2nd/3rd", "advanced", "2"):
            return "high_degree"
    raise ValueError(
        f"Invalid AV block value: {v!r}. "
        f"Must be one of: {_AVBLOCK_VALUES}"
    )


class LmnaRiskVtaInput(CalculatorInput):
    """Input model for LMNA-Risk VTA calculator.

    Valid for patients with pathogenic or likely pathogenic LMNA variants
    without prior sustained ventricular arrhythmias.
    """

    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Genetic sex: 'male' or 'female'. Accepts: male, female, m, f (case-insensitive)",
    )
    non_missense_mutation: bool = Field(
        False,
        description=(
            "Non-missense LMNA mutation: insertions, deletions, truncating "
            "mutations, or mutations affecting splicing"
        ),
    )
    av_block: Annotated[
        Literal["absent", "1st_degree", "high_degree"],
        BeforeValidator(_normalize_av_block),
    ] = Field(
        ...,
        description=(
            "Atrioventricular block severity: 'absent', '1st_degree' "
            "(>=0.20s PR interval), or 'high_degree' (type II 2nd or 3rd degree)"
        ),
    )
    nsvt: bool = Field(
        False,
        description=(
            "Non-sustained ventricular tachycardia: >=3 consecutive ventricular "
            "complexes at >=120 bpm on 24h Holter monitoring"
        ),
    )
    lvef: float = Field(
        ...,
        ge=0,
        le=100,
        description="Left ventricular ejection fraction in percent (0-100)",
    )


class LmnaRiskVtaCalculator(BaseCalculator[LmnaRiskVtaInput]):
    """LMNA-Risk VTA calculator for life-threatening VTA risk in laminopathies.

    Estimates the 5-year risk of life-threatening ventricular tachyarrhythmias
    in patients with LMNA gene mutations. Life-threatening VTA is defined as:
    1) sudden cardiac death, 2) appropriate ICD therapy (shock to terminate VTA),
    or 3) other manifestations of hemodynamically unstable VTA.
    """

    @property
    def name(self) -> str:
        return "lmna_risk_vta"

    @property
    def description(self) -> str:
        return (
            "LMNA-Risk VTA estimates the 5-year risk of life-threatening "
            "ventricular tachyarrhythmias in patients with LMNA gene mutations "
            "(laminopathies)."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "percentage"

    def get_input_model(self) -> type[LmnaRiskVtaInput]:
        return LmnaRiskVtaInput

    def _calculate_from_validated(self, validated_input: LmnaRiskVtaInput) -> CalculatorResult:
        """Compute the LMNA-Risk VTA 5-year risk from validated input."""

        # Calculate prognostic index
        c = _LMNA_RISK_VTA_COEFFICIENTS
        prognostic_index = (
            c["sex_male"] if validated_input.sex == "male" else 0.0
        ) + (
            c["non_missense_mutation"] if validated_input.non_missense_mutation else 0.0
        ) + {
            "absent": 0.0,
            "1st_degree": c["avblock_1st_degree"],
            "high_degree": c["avblock_high_degree"],
        }.get(validated_input.av_block, 0.0) + (
            c["nsvt"] if validated_input.nsvt else 0.0
        ) - c["lvef"] * validated_input.lvef

        # Calculate 5-year risk using Cox model:
        # risk = 1 - S_0(t)^exp(prognostic_index)
        # where S_0(5yr) = 0.8884505
        risk_5yr = 1.0 - (c["baseline_survival_5yr"] ** math.exp(prognostic_index))
        risk_percentage = risk_5yr * 100.0

        # Determine risk level
        risk_level = self._get_risk_level(risk_percentage, validated_input=validated_input)

        return CalculatorResult(
            score=round(risk_percentage, 2),
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(self, score: float, *, validated_input: LmnaRiskVtaInput | None = None) -> str:
        """Determine risk level based on 5-year VTA risk percentage.

        Risk categories for ICD implantation consideration in laminopathies:
        - Low risk (<5%): ICD generally not indicated
        - Intermediate risk (5-15%): ICD may be considered
        - High risk (>15%): ICD should be considered
        """
        if score < 5.0:
            return "low"
        elif score <= 15.0:
            return "intermediate"
        else:
            return "high"