"""REVEAL Lite 2 Risk Score calculator for Pulmonary Arterial Hypertension."""

from typing import Any, Dict, Literal, Annotated, Optional

from pydantic import Field, BeforeValidator, model_validator

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, ScoreType


class Reveal2LiteInput(CalculatorInput):
    """Input model for REVEAL Lite 2 risk score calculator.

    Simplified version of REVEAL 2.0 that uses 7 variables to predict
    risk in patients with pulmonary arterial hypertension (PAH).
    """

    bnp_level: Optional[float] = Field(
        None, ge=0, le=5000,
        description="BNP level in pg/mL. Optional; mutually exclusive with nt_probnp_level",
    )
    nt_probnp_level: Optional[float] = Field(
        None, ge=0, le=50000,
        description="NT-proBNP level in pg/mL. Optional; mutually exclusive with bnp_level",
    )
    six_minute_walk_distance: int = Field(
        ..., ge=0, le=1000, description="6-minute walk distance in meters",
    )
    nyha_class: int = Field(
        ..., ge=1, le=4, description="NYHA/WHO functional class (1-4)",
    )
    systolic_bp: int = Field(
        ..., ge=50, le=250, description="Systolic blood pressure in mmHg",
    )
    heart_rate: int = Field(
        ..., ge=30, le=200, description="Heart rate in beats per minute",
    )
    renal_insufficiency: bool = Field(
        ...,
        description="eGFR < 60 mL/min/1.73m2 or clinical renal insufficiency",
    )

    @model_validator(mode="after")
    def check_bnp_ntprobnp_mutual_exclusivity(self) -> "Reveal2LiteInput":
        """Ensure at most one of bnp_level or nt_probnp_level is provided."""
        if self.bnp_level is not None and self.nt_probnp_level is not None:
            raise ValueError(
                "Only one of bnp_level or nt_probnp_level may be provided, not both"
            )
        return self


class Reveal2LiteCalculator(BaseCalculator[Reveal2LiteInput]):
    """REVEAL Lite 2 risk score calculator for pulmonary arterial hypertension.

    Simplified version of REVEAL 2.0 using 7 variables. Score is computed
    as raw sum + 6. Higher scores indicate higher risk.

    Reference: Benza RL, et al. Chest. 2021;159(1):337-346.
    """

    @property
    def name(self) -> str:
        return "reveal2_lite"

    @property
    def description(self) -> str:
        return (
            "REVEAL Lite 2 Risk Score predicts mortality risk in patients with "
            "pulmonary arterial hypertension (PAH) using 7 variables. "
            "Score = raw sum + 6. Low risk: <=5, Intermediate: 6-7, High: >=8."
        )

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[Reveal2LiteInput]:
        return Reveal2LiteInput

    def _calculate_from_validated(self, validated_input: Reveal2LiteInput) -> CalculatorResult:
        """Compute the REVEAL Lite 2 score from validated input."""
        raw_score = 0.0

        # BNP or NT-proBNP (NT-proBNP takes precedence if provided)
        if validated_input.nt_probnp_level is not None:
            ntn = validated_input.nt_probnp_level
            if ntn < 300:
                raw_score -= 2
            elif ntn >= 1100:
                raw_score += 2
            # else: 300-1099 = 0
        elif validated_input.bnp_level is not None:
            bnp = validated_input.bnp_level
            if bnp < 50:
                raw_score -= 2
            elif bnp >= 800:
                raw_score += 2
            elif bnp >= 200:
                raw_score += 1
            # else: 50-199 = 0

        # 6-minute walk distance
        walk = validated_input.six_minute_walk_distance
        if walk >= 440:
            raw_score -= 2
        elif walk >= 320:
            raw_score -= 1
        elif walk < 165:
            raw_score += 1
        # else: 165-319 = 0

        # NYHA functional class
        nyha = validated_input.nyha_class
        if nyha == 1:
            raw_score -= 1
        elif nyha == 3:
            raw_score += 1
        elif nyha == 4:
            raw_score += 2
        # else: class 2 = 0

        # Systolic BP < 110
        if validated_input.systolic_bp < 110:
            raw_score += 1

        # Heart rate > 96
        if validated_input.heart_rate > 96:
            raw_score += 1

        # Renal insufficiency
        if validated_input.renal_insufficiency:
            raw_score += 1

        # Final score = raw sum + 6
        score = raw_score + 6

        risk_level = self._get_risk_level(score, validated_input=validated_input)

        return CalculatorResult(
            score=score,
            score_type=self.score_unit,
            risk_level=risk_level,
        )

    def _get_risk_level(self, score: float, *, validated_input: Reveal2LiteInput | None = None) -> str:
        """Determine risk level based on REVEAL Lite 2 score.

        Low risk: <= 5
        Intermediate risk: 6-7
        High risk: >= 8
        """
        if score <= 5:
            return "low"
        elif score <= 7:
            return "intermediate"
        else:
            return "high"