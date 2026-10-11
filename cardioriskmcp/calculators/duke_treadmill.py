"""Duke Treadmill Score calculator implementation.

Diagnoses and prognoses suspected coronary artery disease (CAD) from the
treadmill exercise test: exercise time, maximum ST-segment depression and the
angina index combine into one number whose **higher values are better**.

Source of the three inputs, the arithmetic and the categories:
    2024 ESC Guidelines for the management of chronic coronary syndromes,
    Table ILT14 (corpus node `tbl_ehae177-ILT14`), which prints the score's
    high-risk cut directly:
    "The use of one or more of the following test results is recommended to
    identify individuals at high risk of adverse events: … exercise ECG: Duke
    Treadmill Score < -10".

Guideline standing (2024 CCS, Table ILT14 `tbl_ehae177-ILT14`, Class I,
Level B). The 2019 ESC CCS guidelines (superseded) defined high event risk as
"Cardiovascular mortality >3% per year according to Duke Treadmill Score",
which is where the reported outcome comes from.

One measure, `duke_treadmill_score`, on the published three-category ladder.
This is the corpus's only banded calculator with `direction: higher_is_better`,
and it is the reason `band_scale` is ordered by **ascending value** rather than
by severity (design §6.5): the ladder runs `high` (no lower bound) · `moderate`
(-10.0) · `low` (5.0), so `band_scale` is `["high", "moderate", "low"]` and
`band_thresholds` is `[-10.0, 5.0]`. That reads against intuition and keeps one
mechanical invariant true everywhere: `band_thresholds[i]` is the inclusive
floor of `band_scale[i + 1]`. The direction lives on the measure as a
structured field; the interpretation says nothing about it, because prose that
restates a field can disagree with it.

`actions` stays null. `chk_021_03_6bfde87d` attaches guidance to the **low-risk**
band ("good prognosis with limited need for downstream testing"), which only
makes sense because the score is inverted, and design §7's action ladder is
escalation-only: an `at_least` threshold on a `higher_is_better` measure would
be crossed by every patient above it, so a floor-band recommendation belongs in
the calculator description until Task 29 rules on the node.
"""

from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, Computation
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline


def _normalize_angina_index(v: Any) -> int:
    """Normalize angina index: must be 0, 1, or 2."""
    if isinstance(v, (int, float)):
        val = int(v)
        if val in (0, 1, 2):
            return val
    raise ValueError("Invalid Angina Index. Must be 0 (None), 1 (Non-limiting), or 2 (Limiting).")


class DukeTreadmillInput(CalculatorInput):
    """Input model for Duke Treadmill Score calculator."""

    exercise_time: float = Field(
        ..., ge=0, description="Exercise time on treadmill in minutes"
    )
    max_st_depression: float = Field(
        ..., ge=0, description="Maximum ST-segment depression during exercise in mm"
    )
    angina_index: Annotated[Literal[0, 1, 2], BeforeValidator(_normalize_angina_index)] = Field(
        ...,
        description="Angina index: 0 = None, 1 = Non-limiting, 2 = Limiting",
    )


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# Appendix A: `high`/None · `moderate`/-10.0 · `low`/5.0, precision 1, listed in
# ascending value order even though severity runs the other way (design §6.5).
# The published categories are "< -10", "-10 to 4" and ">= 5"; both floors are
# already inclusive lower bounds on the 0.1 dp grid the reported value moves on,
# so nothing is restated and the deleted `_get_risk_level` (`>= 5` then `>= -10`)
# is reproduced exactly (design §6.3).
DUKE_LADDER = BandLadder(
    bands=[
        Band(slug="high", at_least=None),
        Band(slug="moderate", at_least=-10.0),
        Band(slug="low", at_least=5.0),
    ]
)

DUKE_TREADMILL_SCORE = MeasureSpec(
    key="duke_treadmill_score",
    label="Duke Treadmill Score",
    unit="points",
    direction="higher_is_better",
    horizon="not_time_indexed",
    outcome="cardiovascular_mortality",
    precision=1,
    bands=DUKE_LADDER,
)


class DukeTreadmillCalculator(BaseCalculator[DukeTreadmillInput]):
    """Duke Treadmill Score for diagnosing and prognosing suspected CAD based on treadmill exercise test."""

    guideline = Guideline(
        episode="ehae177",
        bands="tbl_ehae177-ILT14",
        recommendation="tbl_ehae177-ILT14 (Class I, Level B)",
    )
    measures = (DUKE_TREADMILL_SCORE,)
    headline = "duke_treadmill_score"

    @property
    def name(self) -> str:
        return "duke_treadmill"

    @property
    def description(self) -> str:
        return (
            "Duke Treadmill Score diagnoses and prognoses suspected coronary artery disease "
            "(CAD) based on the treadmill exercise test. Higher scores indicate lower risk. "
            "Score >= 5: Low Risk, -10 to 4: Moderate Risk, < -10: High Risk."
        )

    @property
    def score_unit(self) -> Literal["points", "percentage"]:
        return "points"

    def get_input_model(self) -> type[DukeTreadmillInput]:
        return DukeTreadmillInput

    def _compute(self, validated_input: DukeTreadmillInput) -> Computation:
        """Compute the Duke Treadmill Score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did:
        the same `exercise_time - 5 * max_st_depression - 4 * angina_index`.
        The module-level `round(score, 1)` is gone rather than duplicated,
        because the base rounds to the measure's declared precision before it
        bands (design §6.3.1) and the declared precision is the same 1 dp the
        module used, so no value and no band moves.
        """
        score = (
            validated_input.exercise_time
            - (5 * validated_input.max_st_depression)
            - (4 * validated_input.angina_index)
        )

        return Computation(values={"duke_treadmill_score": score})
