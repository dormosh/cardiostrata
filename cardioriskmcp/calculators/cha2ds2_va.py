"""CHA2DS2-VA score calculator implementation.

Sex-neutral version of CHA2DS2-VASc endorsed by the 2024 ESC guidelines for the
management of atrial fibrillation (episode `ehae176`). Six items, 0-8 points:
congestive heart failure 1, hypertension 1, age 65-74 1 / >=75 2, diabetes 1,
prior stroke, TIA or thromboembolism 2, vascular disease 1. The sex criterion
of CHA2DS2-VASc is dropped, which is what makes the thresholds the same for
both sexes.

Guideline standing (2024 AF, ILT6 `tbl_ehae176-ILT6`): a score of 2 or more is
recommended as an indicator of elevated thromboembolic risk for decisions on
initiating oral anticoagulation (Class I, Level C); score 1 is Class IIa, Level C.
The design §16 pass confirmed the node ids - the repo had written them without the
`tbl_` prefix the graph uses - and found the score's components in
`tbl_ehae176-T10` ("Updated definitions for the CHA2DS2-VA score").

One measure, banded on the integer grid the points total moves on:
`low`(0) / `moderate`(1) / `high`(>=2). The two actions come from the same ILT6
rows quoted above, so each carries `tbl_ehae176-ILT6` as its source (design §7).
"""

from pydantic import Field

from cardioriskmcp.core.base import BaseCalculator, CalculatorInput, Computation
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Action, Guideline


class Cha2ds2VaInput(CalculatorInput):
    """Input model for CHA2DS2-VA score calculator.

    CHA2DS2-VA is the sex-neutral version of CHA2DS2-VASc endorsed by the
    2024 ESC guidelines for the management of atrial fibrillation.
    """

    age: int = Field(..., ge=18, le=120, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    congestive_heart_failure: bool = Field(...,
        title="Congestive heart failure",
        description="History of congestive heart failure or left ventricular dysfunction",
    )
    hypertension: bool = Field(...,
        title="Hypertension",
        description="History of hypertension (systolic BP >160 mmHg or treated hypertension)",
    )
    diabetes: bool = Field(...,
        title="Diabetes mellitus",
        description="History of diabetes mellitus",
    )
    stroke_tia_thromboembolism: bool = Field(...,
        title="Stroke, TIA, or thromboembolism",
        description="History of stroke, TIA, or thromboembolism",
    )
    vascular_disease: bool = Field(...,
        title="Vascular disease",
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
    # Task 29 action pass. `tbl_ehae176-ILT6` attaches oral anticoagulation to
    # the two score thresholds verbatim: "A CHA2DS2-VA score of 2 or more is
    # recommended as an indicator of elevated thromboembolic risk for decisions
    # on initiating oral anticoagulation" (Class I, Level C) and "A CHA2DS2-VA
    # score of 1 should be considered an indicator..." (Class IIa, Level C).
    actions=[
        Action(
            at_least=1,
            action=(
                "a score of 1 should be considered an indicator of elevated "
                "thromboembolic risk for decisions on initiating oral anticoagulation"
            ),
            source="tbl_ehae176-ILT6",
            clazz="IIa",
            level="C",
        ),
        Action(
            at_least=2,
            action=(
                "a score of 2 or more is recommended as an indicator of elevated "
                "thromboembolic risk for decisions on initiating oral anticoagulation"
            ),
            source="tbl_ehae176-ILT6",
            clazz="I",
            level="C",
        ),
    ],
)


class Cha2ds2VaCalculator(BaseCalculator[Cha2ds2VaInput]):
    """CHA2DS2-VA stroke risk calculator for non-valvular atrial fibrillation.

    Sex-neutral version of CHA2DS2-VASc endorsed by the 2024 ESC AF guidelines.
    Unifies anticoagulation thresholds across sexes: no anticoagulation for
    score 0, consider for score 1, start for scores >= 2.
    """

    # Task 29 confirmed all three nodes against the corpus and restored the
    # `tbl_` prefix the ids were written without: bare `ehae176-ILT6` is not a
    # node id in the graph. `tbl_ehae176-T10` is "Updated definitions for the
    # CHA2DS2-VA score"; `tbl_ehae176-ILT6` is the recommendations table that
    # prints both score thresholds, so it is the bands node and the
    # recommendation node.
    guideline = Guideline(
        episode="ehae176",
        definition="tbl_ehae176-T10",
        bands="tbl_ehae176-ILT6",
        recommendation=(
            "tbl_ehae176-ILT6: 'A CHA2DS2-VA score of 2 or more is recommended as "
            "an indicator of elevated thromboembolic risk for decisions on "
            "initiating oral anticoagulation' (Class I, Level C) and 'A CHA2DS2-VA "
            "score of 1 should be considered an indicator of elevated "
            "thromboembolic risk for decisions on initiating oral anticoagulation' "
            "(Class IIa, Level C). The anticoagulation act itself is graded "
            "separately in the same table - 'Oral anticoagulation is recommended in "
            "patients with clinical AF at elevated thromboembolic risk …' (Class I, "
            "Level A) - and is conditioned on elevated risk, not on a point total"
        ),
        # CHA2DS2-VA has no development paper of its own: it is the 2024 AF
        # guideline's sex-free relabelling of CHA2DS2-VASc (`ehae176` Table 10, which
        # prints the items with the sex category removed). The paper below derived
        # CHA2DS2-VASc, from which this instrument is taken.
        primary_publication=(
            "Lip GY, Nieuwlaat R, Pisters R, Lane DA, Crijns HJ. Refining clinical "
            "risk stratification for predicting stroke and thromboembolism in atrial "
            "fibrillation using a novel risk factor-based approach: the Euro heart "
            "survey on atrial fibrillation. Chest 2010;137(2):263-272. "
            "doi:10.1378/chest.09-1584. PMID 19762550."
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
            "from 0 to 8. The guideline's term is elevated thromboembolic "
            "risk: a score of 1 or more is an indicator of it (score 1 "
            "Class IIa, Level C; score 2 or more Class I, Level C), so the "
            "low/moderate/high band names here are this calculator's "
            "vocabulary, not the guideline's. A score of 0 is not a "
            "recommendation against anticoagulation - no graded row says "
            "that for CHA2DS2-VA. One exception sits outside the score "
            "altogether: anticoagulation is recommended in all patients "
            "with AF and hypertrophic cardiomyopathy or cardiac "
            "amyloidosis regardless of CHA2DS2-VA score (Class I, Level B)."
        )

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
