"""HAS-BLED score calculator implementation.

Estimates the risk of major bleeding for patients on anticoagulation, to assess
risk-benefit in atrial fibrillation care. Nine binary items, 1 point each, total
0-9: hypertension, abnormal renal function, abnormal liver function, prior stroke,
prior major bleeding, labile INR, elderly (>65), drug use (antiplatelets or NSAIDs)
and alcohol abuse.

The guideline standing of this score reversed, and the envelope discloses it rather
than hiding it:

- 2020 ESC AF guidelines, Table 29 `tbl_ehaa612-T29`, Class I, Level B: "For bleeding
  risk assessment, a formal structured risk-score-based bleeding risk assessment is
  recommended."
- 2024 ESC AF guidelines, ILT12 `tbl_ehae176-ILT12`, Class III, Level B: "Use of
  bleeding risk scores to decide on starting or withdrawing oral anticoagulation is
  not recommended in patients with AF to avoid under-use of anticoagulation."

The 2024 edition is the current one, so it is the `guideline.episode` anchor; both
citations and both classes stay in `guideline.recommendation`, and every call emits
a standing `recommendation_superseded` warning quoting the Class III. ADR-0002 keeps
that guidance in a warning rather than in control flow: the score still computes,
because it is still what identifies modifiable bleeding risk factors, but a consumer
must not read a high score as a reason to withhold anticoagulation.

One measure, banded on the rungs this module declares: `low`(<=1) / `moderate`(2) /
`high`(3-4) / `very_high`(>=5). No ESC node prints those three floors, and
`guideline.bands` says so while naming the one numeric HAS-BLED statement the corpus
does have (`ehaa612` `chk_052_03_c45101e7`, which calls HAS-BLED 0-2 low risk). That
statement disagrees with this ladder about where low risk ends — at 2 rather than at
1 — and the rungs are kept only because there is no ESC category ladder to put in
their place. Every result therefore carries a standing `scales_disagree` warning
naming both ladders, both sources and the boundary that differs.

`actions` stays null: the 2024 recommendation that
carries a class is a prohibition on using the score to decide anticoagulation
(`tbl_ehae176-ILT12`, Class III, Level B), not an action attached to a threshold, and
the 2020 Class I, Level B row in `tbl_ehaa612-T29` keys its "early and more frequent
clinical review" on "patients potentially at high risk of bleeding" without naming a
score cut-off. Design §7 admits an `Action` only where the guideline attaches one to
a threshold. Task 29 also found that no node publishes the 2 / 3 / 5 rungs; see the
note above the `guideline` block.
"""

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, Computation
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline, Warning

# The 2024 AF recommendation that withdraws the 2020 one, verbatim. It is the
# sentence a consumer most needs to see, so it is quoted rather than paraphrased.
_CLASS_III_2024_AF = (
    "Use of bleeding risk scores to decide on starting or withdrawing oral "
    "anticoagulation is not recommended in patients with AF to avoid "
    "under-use of anticoagulation."
)


class HasBledInput(CalculatorInput):
    """Input model for HAS-BLED score calculator.

    Estimates risk of major bleeding for patients on anticoagulation
    to assess risk-benefit in atrial fibrillation care.
    All clinical risk factors are required.
    """

    hypertension: bool = Field(
        ...,
        title="Hypertension",
        description="History of hypertension (systolic BP >160 mmHg or treated hypertension)",
    )
    abnormal_renal_function: bool = Field(
        ...,
        title="Abnormal renal function",
        description="Abnormal renal function (dialysis, transplant, or creatinine >200 µmol/L)",
    )
    abnormal_liver_function: bool = Field(
        ...,
        title="Abnormal liver function",
        description="Abnormal liver function (cirrhosis or bilirubin >2× normal with transaminases >3× normal)",
    )
    stroke: bool = Field(
        ...,
        title="Stroke",
        description="History of stroke",
    )
    bleeding_history: bool = Field(
        ...,
        title="Prior major bleeding",
        description="Prior major bleeding",
    )
    labile_inr: bool = Field(
        ...,
        title="Labile INR",
        description="Unstable or high INR (time in therapeutic range <60%)",
    )
    elderly: bool = Field(
        ...,
        title="Elderly",
        description="Elderly (age >65 years)",
    )
    drug_usage: bool = Field(
        ...,
        title="Antiplatelet agent or NSAID use",
        description="Concurrent use of antiplatelet agents or NSAIDs",
    )
    alcohol_usage: bool = Field(
        ...,
        title="Alcohol abuse",
        description="Alcohol abuse (≥8 drinks per week)",
    )


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# Appendix A: `low`/None · `moderate`/2 · `high`/3 · `very_high`/5, precision 0.
# The floors are reachable values on the integer grid the total moves on (design
# §6.3), and they reproduce the deleted `_get_risk_level` exactly: `score <= 1`
# was low, `score == 2` moderate, `score <= 4` high, otherwise very_high, so
# `high` starts at 3 and `very_high` at 5 with no rung renamed and no band
# changing hands.
#
# No ESC node prints these floors as a category ladder. What the corpus does print:
# the 2020 AF guideline puts the low-risk cut at 2 (`chk_052_03_c45101e7`, wider than
# this `low`), and two other episodes print "HAS-BLED >=3" as an ungraded
# high-bleeding-risk cut (`ehx419` `chk_032_03_c9a81162`, `ehy339`
# `chk_125_03_c866eb74`) - the same point this ladder's `high` starts at. All three
# citations are in `guideline.bands`; the ladder itself is this module's, so
# `_compute` discloses the disagreement.
MAJOR_BLEEDING_POINTS = MeasureSpec(
    key="major_bleeding_points",
    label="HAS-BLED major bleeding points",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="major_bleeding",
    precision=0,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="moderate", at_least=2),
            Band(slug="high", at_least=3),
            Band(slug="very_high", at_least=5),
        ]
    ),
)


def _scales_disagree_warning() -> Warning:
    """The standing disclosure that the corpus and this ladder band 0-2 differently.

    The registered `scales_disagree` code, used here as it is used in `geneva`: two
    published ways of reading one total give different categories. This calculator
    bands 0-1 low, 2 moderate, 3-4 high, >=5 very high; `ehaa612` Sec 10.1.2 calls
    "HAS-BLED 0 - 2" low risk of bleeding. Both are ESC texts about the same
    instrument, so the result must say which boundary is whose rather than let
    `band` read as the guideline's own category. The rungs stay because no ESC node
    prints a category ladder for HAS-BLED at all (Sec 6.7.1 of the 2024 guideline
    recommends no specific bleeding score), even though two episodes print ≥3 as a
    high-bleeding-risk cut without a class (`ehx419` `chk_032_03_c9a81162`,
    `ehy339` `chk_125_03_c866eb74`).
    """
    return Warning(
        code="scales_disagree",
        message=(
            "Two different bandings of this same total are in play. This "
            "calculator's ladder calls 0-1 low, 2 moderate, 3-4 high and >=5 very "
            "high. The corpus's statement of a low band (chk_052_03_c45101e7) calls "
            "'HAS-BLED 0 - 2' low risk of bleeding, so the boundary that differs is "
            "2: a score of 2 is 'moderate' here and 'low risk' there. No ESC node "
            "prints the 2 / 3 / 5 floors as categories - the >=3 it does print is a "
            "high-bleeding-risk cut carrying no class (chk_032_03_c9a81162, "
            "chk_125_03_c866eb74), and the 2024 guideline recommends no specific "
            "bleeding risk score at all (chk_045_02_22634bdf) - so report the total "
            "and say which ladder a category came from."
        ),
    )


class HasBledCalculator(BaseCalculator[HasBledInput]):
    """HAS-BLED major bleeding risk calculator for patients on anticoagulation."""

    # `episode` is a single anchor, and it is the edition that speaks now. Task
    # 29 read both episodes and restored the `tbl_` prefix the ids were written
    # without: bare `ehaa612-T29` and `ehae176-ILT12` are not node ids in the
    # graph. `tbl_ehaa612-T10` ("Clinical risk factors in the HAS-BLED score") is
    # the definition node. `tbl_ehaa612-T29`'s last row carries the 2020 Class I,
    # Level B bleeding-risk recommendation and `tbl_ehae176-ILT12` the 2024 Class
    # III, Level B one ("Use of bleeding risk scores to decide on starting or
    # withdrawing oral anticoagulation is not recommended").
    #
    # `bands` names every numeric HAS-BLED statement the corpus carries, as a found
    # contradiction rather than an unfound citation. No node publishes this ladder as
    # categories: there is no 2-point and no 5-point band floor anywhere. Two numbers
    # do exist as cuts. `chk_052_03_c45101e7` (ehaa612 Sec 10.1.2): "... there was no
    # long-term advantage of ABC-bleeding over HAS-BLED score (Table ehaa612-T10),
    # whereas HAS-BLED was better in identifying patients at low risk of bleeding
    # (HAS-BLED 0 - 2)" — the guideline calls 0-2 LOW risk, where this calculator
    # puts `low` at 0-1 and sends 2 to `moderate`. And `ehx419`
    # `chk_032_03_c9a81162` ("a high risk of bleeding (e.g. HAS-BLED score ≥3) is not
    # a reason to withhold OAC") with `ehy339` `chk_125_03_c866eb74` ("particularly
    # high risk (e.g. HAS-BLED ≥3)") print >=3 as an ungraded high-risk cut, which is
    # exactly where this ladder's `high` begins. An earlier version of this comment
    # claimed the 2020 AF section was the corpus's *only* numeric HAS-BLED statement;
    # the 2026-12-24 verification pass narrowed that after a corpus-wide search found
    # the two ≥3 cuts - METHOD.md rule 10 is the lesson. Because the rungs are kept
    # (no ESC category ladder exists to substitute) and the corpus's 0-2 low
    # contradicts them, the disagreement is disclosed on every result by the
    # `scales_disagree` warning in `_compute`.
    # The component table is a 2020 node and no 2024 replacement exists: ehae176
    # Sec 6.7.1 (`chk_045_02_22634bdf`) sends the components to Supplementary
    # Table S5 and states that "this task force does not recommend a specific
    # bleeding risk score", so the 2020 components are the last ESC-published
    # definition of the instrument, and 2024 prints no categories either.
    # The declared episode is deliberately the 2024 AF guideline even though it
    # prints no HAS-BLED number at all: `guideline.edition` is the stance a caller
    # is being shown, and the current stance on bleeding scores is 2024's - no
    # specific score recommended, and a high score is no reason to withhold
    # anticoagulation (Recommendation Table 12, Class III, Level B). The 2020
    # episode supplies the component table and the 0-2 low-risk reading; every
    # numeric citation below names the episode it came from, so switching the
    # episode to 2020 would misreport which edition a result rests on.
    guideline = Guideline(
        episode="ehae176",
        definition=(
            "tbl_ehaa612-T10 (2020 AF; the 2024 AF guideline prints no HAS-BLED "
            "component table and recommends no specific bleeding score)"
        ),
        bands=(
            "no node prints this ladder as a category ladder: no ESC text gives a "
            "2-point or 5-point band floor, and chk_052_03_c45101e7 (ehaa612 Sec "
            "10.1.2) calls 'HAS-BLED 0 - 2' low risk of bleeding - one point "
            "wider than this ladder's `low`, and every result carries a "
            "`scales_disagree` warning naming both. The `high` rung's 3 is "
            "ESC-printed as a cut, not as a band: chk_032_03_c9a81162 (ehx419) "
            "states 'a high risk of bleeding (e.g. HAS-BLED score ≥3) is not a "
            "reason to withhold OAC' and chk_125_03_c866eb74 (ehy339) names "
            "'HAS-BLED ≥3' for 'more regular review and follow-up', neither with a "
            "class. chk_045_02_22634bdf (ehae176 Sec 6.7.1) recommends no specific "
            "bleeding score and sends its components to supplementary data, so the "
            "2024 guideline offers no category ladder to adopt in their place"
        ),
        recommendation=(
            "tbl_ehaa612-T29 (Class I, Level B, 2020 AF) / tbl_ehae176-ILT12 "
            "(Class III, Level B, 2024 AF: bleeding scores are not to be used to "
            "decide on starting or withdrawing anticoagulation)"
        ),
        primary_publication=(
            "Pisters R, Lane DA, Nieuwlaat R, de Vos CB, Crijns HJ, Lip GY. A novel "
            "user-friendly score (HAS-BLED) to assess 1-year risk of major bleeding "
            "in patients with atrial fibrillation: the Euro Heart Survey. Chest "
            "2010;138(5):1093-1100. doi:10.1378/chest.10-0134. PMID 20299623."
        ),
    )
    measures = (MAJOR_BLEEDING_POINTS,)
    headline = "major_bleeding_points"

    @property
    def name(self) -> str:
        return "has_bled"

    @property
    def description(self) -> str:
        return (
            "HAS-BLED score estimates the risk of major bleeding in patients with "
            "atrial fibrillation on anticoagulation. Score ranges from 0 to 9. "
            "Higher scores indicate higher bleeding risk. The 2024 ESC AF "
            "guidelines do not recommend using bleeding risk scores to decide on "
            "starting or withdrawing anticoagulation; use the score to identify "
            "modifiable risk factors."
        )

    def get_input_model(self) -> type[HasBledInput]:
        return HasBledInput

    def _compute(self, validated_input: HasBledInput) -> Computation:
        """Compute the HAS-BLED score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same nine item tests, each worth one point. What leaves is the result
        model and `_get_risk_level`, because the base owns the band triple and
        the interpretation (design §10.1). The supersession warning is added
        here because only this module knows the two guideline editions it is
        between; the base emits nothing on its own for a banded measure.
        """
        score = 0.0

        # H: Hypertension (1 point)
        if validated_input.hypertension:
            score += 1

        # A: Abnormal renal function (1 point)
        if validated_input.abnormal_renal_function:
            score += 1

        # A: Abnormal liver function (1 point)
        if validated_input.abnormal_liver_function:
            score += 1

        # S: Stroke (1 point)
        if validated_input.stroke:
            score += 1

        # B: Bleeding history (1 point)
        if validated_input.bleeding_history:
            score += 1

        # L: Labile INR (1 point)
        if validated_input.labile_inr:
            score += 1

        # E: Elderly (age >65) (1 point)
        if validated_input.elderly:
            score += 1

        # D: Drug usage (antiplatelets/NSAIDs) (1 point)
        if validated_input.drug_usage:
            score += 1

        # L: Alcohol usage (1 point)
        if validated_input.alcohol_usage:
            score += 1

        return Computation(
            values={"major_bleeding_points": score},
            warnings=[
                _scales_disagree_warning(),
                Warning(
                    code="recommendation_superseded",
                    message=(
                        "The 2020 ESC AF guidelines recommended this score for "
                        "bleeding risk assessment (tbl_ehaa612-T29, Class I, Level B). "
                        "The 2024 ESC AF guidelines supersede that: "
                        f"'{_CLASS_III_2024_AF}' (tbl_ehae176-ILT12, Class III, Level B). "
                        "The score is still computed and is still what identifies "
                        "modifiable bleeding risk factors, but a high score is not a "
                        "reason to withhold or stop anticoagulation."
                    ),
                )
            ],
        )
