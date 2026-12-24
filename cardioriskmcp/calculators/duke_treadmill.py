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

Guideline standing (2024 CCS, Table ILT14 `tbl_ehae177-ILT14`, Class I, Level B).
What the categories mean as an outcome comes from the superseded 2019 CCS edition,
which is a loaded episode of its own (`ehz425`, Table 6 `tbl_ehz425-T6`, "Definitions
of high event risk for different test modalities"): under Exercise ECG it prints
"Cardiovascular mortality >3% per year according to Duke Treadmill Score". That is a
2019 text, declared as such beside the 2024 band citation, because `ehae177` prints
the -10 cut without defining the rate it stands for.

One measure, `duke_treadmill_score`, on the published three-category ladder.
This is the only calculator here that bands a `direction: higher_is_better` measure
(the other such measures - LIFE-HF's survivals and median ages, LIFE-Preserved's and
SMART2-HF's life expectancies - carry `NOT_APPLICABLE` band state),
and it is the reason `band_scale` is ordered by **ascending value** rather than
by severity (design §6.5): the ladder runs `high` (no lower bound) · `moderate`
(-10.0) · `low` (5.0), so `band_scale` is `["high", "moderate", "low"]` and
`band_thresholds` is `[-10.0, 5.0]`. That reads against intuition and keeps one
mechanical invariant true everywhere: `band_thresholds[i]` is the inclusive
floor of `band_scale[i + 1]`. The direction lives on the measure as a
structured field; the interpretation says nothing about it, because prose that
restates a field can disagree with it.

One action is declared, at the `low` rung: `chk_021_03_6bfde87d` attaches guidance
to the **low-risk** band ("Individuals exercising >10 metabolic equivalents with a
negative exercise ECG and a low-risk Duke Treadmill Score have a good prognosis with
limited need for downstream testing and revascularization"). Because the score is
inverted, ascending value means descending severity, so that floor-band guidance is
expressible as an ordinary `at_least=5.0` rung of the escalation-only ladder (design
§7) - the ladder walks up the value, and up is better here. The high-risk side is not
expressible: `tbl_ehae177-ILT14` prints "Duke Treadmill Score < -10", a ceiling, and
the ladder has no ceiling form.
"""

from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, Computation
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Action, Guideline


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
        ..., ge=0, title="Exercise time on treadmill", description="Exercise time on treadmill in minutes",
        json_schema_extra={"units": "minutes"},
    )
    max_st_depression: float = Field(
        ..., ge=0, title="Maximum ST-segment depression during exercise", description="Maximum ST-segment depression during exercise in mm",
        json_schema_extra={"units": "mm"},
    )
    angina_index: Annotated[Literal[0, 1, 2], BeforeValidator(_normalize_angina_index)] = Field(
        ...,
        title="Angina index",
        description="Angina index: 0 = None, 1 = Non-limiting, 2 = Limiting",
    )


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# Appendix A: `high`/None · `moderate`/-10.0 · `low`/5.0, precision 1, listed in
# ascending value order even though severity runs the other way (design §6.5).
# Task 29 checked both floors against `ehae177`: only "Duke Treadmill Score <
# -10" is printed by the guideline (`tbl_ehae177-ILT14`, and the same row in
# `tbl_ehae177-T3` and `tbl_ehae177-T10`). The `>= 5` boundary of the low-risk
# category is not printed anywhere in the episode - the guideline says only
# "a low-risk Duke Treadmill Score" - so that floor is unconfirmed, and `bands`
# says so in the payload rather than in a document. Both floors are already
# inclusive lower bounds on the
# 0.1 dp grid the reported value moves on, so nothing is restated and the
# deleted `_get_risk_level` (`>= 5` then `>= -10`) is reproduced exactly
# (design §6.3).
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
    # Task 29 action pass. `chk_021_03_6bfde87d` is the only node in `ehae177`
    # that attaches a clinical action to a Duke category: "Individuals exercising
    # >10 metabolic equivalents with a negative exercise ECG and a low-risk Duke
    # Treadmill Score have a good prognosis with limited need for downstream
    # testing and revascularization." It is expressible as an `at_least` floor
    # only because Duke is inverted - ascending value here means descending
    # severity, so the low-risk rung is the top of the ladder. The high-risk
    # side cannot be declared: `tbl_ehae177-ILT14` prints "Duke Treadmill Score
    # < -10", a ceiling, and the escalation-only ladder (design §7) has no
    # ceiling form.
    actions=[
        Action(
            at_least=5.0,
            action=(
                "individuals exercising >10 metabolic equivalents with a negative "
                "exercise ECG and a low-risk Duke Treadmill Score have a good "
                "prognosis with limited need for downstream testing and "
                "revascularization"
            ),
            source="chk_021_03_6bfde87d",
            # Ungraded prose, copied with its two co-conditions: the sentence is not
            # satisfied by the score alone, and the ceiling on the other side
            # ("Duke Treadmill Score < -10", Class I, Level B) has no `at_least` form.
        ),
    ],
)


class DukeTreadmillCalculator(BaseCalculator[DukeTreadmillInput]):
    """Duke Treadmill Score for diagnosing and prognosing suspected CAD based on treadmill exercise test."""

    # Task 29 confirmed the node: `tbl_ehae177-ILT14` ("Recommendations for
    # definition of high risk of adverse events") carries the Class I, Level B rows
    # and prints the -10 cut-off. The 2026-10-15 verification pass scoped the bands
    # citation: ILT14 prints exactly one Duke boundary, "Duke Treadmill Score < -10",
    # and says nothing about where moderate stops and low begins, so the +5 floor is
    # attributed to the Hayes convention rather than to ESC. `definition` stays null:
    # no node in `ehae177` gives the Duke Treadmill Score's formula or components.
    guideline = Guideline(
        episode="ehae177",
        bands=(
            "tbl_ehae177-ILT14 (prints only the -10 high-risk floor; the +5 "
            "moderate/low split is the Hayes convention, not ESC text). What that "
            "floor means as an outcome is defined in tbl_ehz425-T6 (ehz425, 2019 "
            "CCS, superseded): 'Cardiovascular mortality >3% per year according to "
            "Duke Treadmill Score' - cited as 2019 text, since the declared 2024 "
            "episode never states the rate"
        ),
        recommendation="tbl_ehae177-ILT14 (Class I, Level B)",
        # The paper that derived the score prints the arithmetic this module uses
        # ("duration of exercise in minutes - 5 x ST-segment deviation - 4 x angina
        # frequency") and the -10 / +5 cut-offs, so the moderate and low rungs have a
        # source even though no ESC node prints them.
        primary_publication=(
            "Mark DB, Shaw L, Harrell FE Jr, et al. Prognostic value of a treadmill "
            "exercise score in outpatients with suspected coronary artery disease. "
            "N Engl J Med 1991;325(12):849-853. doi:10.1056/NEJM199109193251204. "
            "PMID 1875969."
        ),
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
