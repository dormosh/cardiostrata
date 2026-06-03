"""REVEAL 2.0 Registry Risk Score calculator for Pulmonary Arterial Hypertension."""

from typing import Any, Dict, Literal, Annotated, Optional

from pydantic import Field, BeforeValidator, model_validator

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType, normalize_sex


def _normalize_who_subgroup(v: Any) -> str:
    """Normalize WHO Group 1 subgroup field: case-insensitive."""
    if isinstance(v, str):
        lower = v.strip().lower()
        valid = ("other", "ipah", "ctd", "familial", "heritable", "portopulmonary")
        if lower in valid:
            return lower
    raise ValueError(
        "Invalid WHO subgroup. Must be one of: other, ipah, ctd, familial, heritable, portopulmonary"
    )


class Reveal2Input(CalculatorInput):
    """Input model for REVEAL 2.0 risk score calculator.

    Predicts 12-month survival in patients with recently diagnosed
    (<3 months ago) WHO Group 1 pulmonary arterial hypertension (PAH).
    """

    who_group1_subgroup: Annotated[
        Literal["other", "ipah", "ctd", "familial", "heritable", "portopulmonary"],
        BeforeValidator(_normalize_who_subgroup),
    ] = Field(
        ...,
        description=(
            "WHO Group 1 PAH subgroup. 'other' or 'ipah' = idiopathic/drug-toxin/CHD/HIV (0 pts), "
            "'ctd' = connective tissue disease (+1), 'familial' or 'heritable' (+2), "
            "'portopulmonary' (+3). Accepts values case-insensitively."
        ),
    )
    age: int = Field(..., ge=18, le=120, description="Patient age in years")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
    renal_insufficiency: bool = Field(
        ...,
        description="eGFR < 60 mL/min/1.73m2 or clinical renal insufficiency",
    )
    nyha_class: int = Field(
        ..., ge=1, le=4, description="NYHA/WHO functional class (1-4)"
    )
    systolic_bp: int = Field(
        ..., ge=50, le=250, description="Systolic blood pressure in mmHg"
    )
    heart_rate: int = Field(
        ..., ge=30, le=200, description="Heart rate in beats per minute"
    )
    hospitalization_in_6mo: bool = Field(
        ...,
        description="Any all-cause hospitalization within the last 6 months",
    )
    six_minute_walk_distance: int = Field(
        ..., ge=0, le=1000, description="6-minute walk distance in meters"
    )
    bnp_level: Optional[float] = Field(
        None, ge=0, le=5000,
        description="BNP level in pg/mL. Optional; mutually exclusive with nt_probnp_level",
    )
    nt_probnp_level: Optional[float] = Field(
        None, ge=0, le=50000,
        description="NT-proBNP level in pg/mL. Optional; mutually exclusive with bnp_level",
    )
    pericardial_effusion: bool = Field(
        ...,
        description="Presence of pericardial effusion on echocardiogram",
    )
    dlco_predicted: float = Field(
        ..., ge=0, le=100,
        description="DLCO percent predicted on pulmonary function test",
    )
    mrap_gt_20: bool = Field(
        ...,
        description="Mean right atrial pressure > 20 mmHg on RHC within 1 year",
    )
    pvr_lt_5: bool = Field(
        ...,
        description="Pulmonary vascular resistance < 5 Wood units on RHC",
    )

    @model_validator(mode="after")
    def check_bnp_ntprobnp_mutual_exclusivity(self) -> "Reveal2Input":
        """Ensure at most one of bnp_level or nt_probnp_level is provided."""
        if self.bnp_level is not None and self.nt_probnp_level is not None:
            raise ValueError(
                "Only one of bnp_level or nt_probnp_level may be provided, not both"
            )
        return self


class Reveal2Calculator(BaseCalculator[Reveal2Input]):
    """REVEAL 2.0 risk score calculator for pulmonary arterial hypertension.

    Predicts 12-month survival in patients with recently diagnosed
    (<3 months ago) WHO Group 1 PAH. Score ranges from approximately
    -6 to +23. Higher scores indicate higher mortality risk.
    """

    @property
    def name(self) -> str:
        return "reveal2"

    @property
    def description(self) -> str:
        return (
            "REVEAL 2.0 Registry Risk Score predicts 12-month survival in patients "
            "with recently diagnosed (<3 months) WHO Group 1 pulmonary arterial "
            "hypertension (PAH). Score ranges from ~-6 to +23. "
            "Low risk: <=6 (<2.6% mortality), Intermediate: 7-8 (6.2-7.0%), "
            "High: >=9 (>10.7%)."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[Reveal2Input]:
        return Reveal2Input

    def _calculate_from_validated(self, validated_input: Reveal2Input) -> CalculatorResult:
        """Compute the REVEAL 2.0 score from validated input."""
        score = 0.0

        # WHO Group 1 subgroup
        subgroup = validated_input.who_group1_subgroup
        if subgroup == "portopulmonary":
            score += 3
        elif subgroup in ("familial", "heritable"):
            score += 2
        elif subgroup == "ctd":
            score += 1
        # else: other/ipah = 0

        # Male AND age > 60
        if validated_input.sex == "male" and validated_input.age > 60:
            score += 2

        # Renal insufficiency
        if validated_input.renal_insufficiency:
            score += 1

        # NYHA functional class
        nyha = validated_input.nyha_class
        if nyha == 1:
            score -= 1
        elif nyha == 3:
            score += 1
        elif nyha == 4:
            score += 2
        # else: class 2 = 0

        # Systolic BP < 110
        if validated_input.systolic_bp < 110:
            score += 1

        # Heart rate > 96
        if validated_input.heart_rate > 96:
            score += 1

        # Hospitalization in last 6 months
        if validated_input.hospitalization_in_6mo:
            score += 1

        # 6-minute walk distance
        walk = validated_input.six_minute_walk_distance
        if walk >= 440:
            score -= 2
        elif walk >= 320:
            score -= 1
        elif walk < 165:
            score += 1
        # else: 165-319 = 0

        # BNP or NT-proBNP (NT-proBNP takes precedence if provided)
        if validated_input.nt_probnp_level is not None:
            ntn = validated_input.nt_probnp_level
            if ntn < 300:
                score -= 2
            elif ntn >= 1100:
                score += 2
            # else: 300-1099 = 0
        elif validated_input.bnp_level is not None:
            bnp = validated_input.bnp_level
            if bnp < 50:
                score -= 2
            elif bnp >= 800:
                score += 2
            elif bnp >= 200:
                score += 1
            # else: 50-199 = 0

        # Pericardial effusion
        if validated_input.pericardial_effusion:
            score += 1

        # DLCO < 40% predicted
        if validated_input.dlco_predicted < 40:
            score += 1

        # mRAP > 20 mmHg
        if validated_input.mrap_gt_20:
            score += 1

        # PVR < 5 Wood units
        if validated_input.pvr_lt_5:
            score -= 1

        risk_level = self._get_risk_level(score, validated_input=validated_input)

        return CalculatorResult(
            score=score,
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(self, score: float, *, validated_input: Reveal2Input | None = None) -> str:
        """Determine risk level based on REVEAL 2.0 score.

        Low risk: <= 6 (12-month mortality < 2.6%)
        Intermediate risk: 7-8 (12-month mortality 6.2-7.0%)
        High risk: >= 9 (12-month mortality > 10.7%)
        """
        if score <= 6:
            return "low"
        elif score <= 8:
            return "intermediate"
        else:
            return "high"