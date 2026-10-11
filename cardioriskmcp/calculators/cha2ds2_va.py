"""CHA2DS2-VA score calculator implementation.

Sex-neutral version of CHA2DS2-VASc endorsed by the 2024 ESC guidelines for the
management of atrial fibrillation (episode `ehae176`). Six items, 0-8 points:
congestive heart failure 1, hypertension 1, age 65-74 1 / >=75 2, diabetes 1,
prior stroke, TIA or thromboembolism 2, vascular disease 1. The sex criterion
of CHA2DS2-VASc is dropped, which is what makes the thresholds the same for
both sexes.

Guideline standing (2024 AF, ILT6): a score of 2 or more is recommended as an
indicator of elevated thromboembolic risk for decisions on initiating oral
anticoagulation (Class I, Level C); score 1 is Class IIa. The repo docs cite
ILT6 for both the categories and the class, and the design §16 pass (Task 29)
confirms the node id.

One measure, banded on the integer grid the points total moves on:
`low`(0) / `moderate`(1) / `high`(>=2). `actions` stays null: the
anticoagulation wording above is repo prose, and design §7 admits an action
only once the §16 pass has sourced it to a node id (Task 29).
"""

from typing import Literal

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, Computation
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline


class Cha2ds2VaInput(CalculatorInput):
    """Input model for CHA2DS2-VA score calculator.

    CHA2DS2-VA is the sex-neutral version of CHA2DS2-VASc endorsed by the
    2024 ESC guidelines for the management of atrial fibrillation.
    """

    age: int = Field(..., ge=18, le=120, description="Patient age in years")
    congestive_heart_failure: bool = Field(...,
        description="History of congestive heart failure or left ventricular dysfunction",
    )
    hypertension: bool = Field(...,
        description="History of hypertension (systolic BP >160 mmHg or treated hypertension)",
    )
    diabetes: bool = Field(...,
        description="History of diabetes mellitus",
    )
    stroke_tia_thromboembolism: bool = Field(...,
        description="History of stroke, TIA, or thromboembolism",
    )
    vascular_disease: bool = Field(...,
        description="History of prior myocardial infarction, peripheral artery disease, or aortic plaque",
    )


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# Appendix A: `low`/None · `moderate`/1 · `high`/2, precision 0. The floors are
# reachable values of this measure, so they sit on the grid the base rounds to
# (design §6.3). This reproduces the deleted `_get_risk_level` exactly: `score
# == 0` was low, `score == 1` moderate, otherwise high, so no floor moves and no
# band changes hands - the total is a whole number and the base's round to
# precision 0 is a no-op on it (design §6.3.1).
STROKE_RISK_POINTS = MeasureSpec(
    key="stroke_risk_points",
    label="CHA2DS2-VA stroke risk points",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="stroke_or_systemic_embolism",
    precision=0,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="moderate", at_least=1),
            Band(slug="high", at_least=2),
        ]
    ),
)


class Cha2ds2VaCalculator(BaseCalculator[Cha2ds2VaInput]):
    """CHA2DS2-VA stroke risk calculator for non-valvular atrial fibrillation.

    Sex-neutral version of CHA2DS2-VASc endorsed by the 2024 ESC AF guidelines.
    Unifies anticoagulation thresholds across sexes: no anticoagulation for
    score 0, consider for score 1, start for scores >= 2.
    """

    guideline = Guideline(
        episode="ehae176",
        bands="ehae176-ILT6",
        recommendation=(
            "ehae176-ILT6 (Class I, Level C at score >=2; score 1 is Class IIa)"
        ),
    )
    measures = (STROKE_RISK_POINTS,)
    headline = "stroke_risk_points"

    @property
    def name(self) -> str:
        return "cha2ds2_va"

    @property
    def description(self) -> str:
        return (
            "CHA2DS2-VA score calculates stroke risk in patients with "
            "non-valvular atrial fibrillation. Sex-neutral version of "
            "CHA2DS2-VASc endorsed by 2024 ESC AF guidelines. Score ranges "
            "from 0 to 8. Unified thresholds: 0 (no anticoagulation), "
            "1 (consider anticoagulation), >= 2 (start anticoagulation)."
        )

    @property
    def score_unit(self) -> Literal["points", "percentage"]:
        return "points"

    def get_input_model(self) -> type[Cha2ds2VaInput]:
        return Cha2ds2VaInput

    def _compute(self, validated_input: Cha2ds2VaInput) -> Computation:
        """Compute the CHA2DS2-VA score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did:
        the same six item tests and the same age branch. What leaves is the
        result model and `_get_risk_level`, because the base owns the band
        triple and the interpretation (design §10.1).
        """
        score = 0.0

        # C: Congestive heart failure (1 point)
        if validated_input.congestive_heart_failure:
            score += 1

        # H: Hypertension (1 point)
        if validated_input.hypertension:
            score += 1

        # A2: Age >= 75 (2 points)
        age_points = 0
        if validated_input.age >= 75:
            age_points = 2
        # A: Age 65-74 (1 point)
        elif validated_input.age >= 65:
            age_points = 1

        score += age_points

        # D: Diabetes (1 point)
        if validated_input.diabetes:
            score += 1

        # S2: Stroke/TIA/TE (2 points)
        if validated_input.stroke_tia_thromboembolism:
            score += 2

        # V: Vascular disease (1 point)
        if validated_input.vascular_disease:
            score += 1

        return Computation(values={"stroke_risk_points": score})
