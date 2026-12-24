"""CHA2DS2-VASc score calculator implementation.

Stroke risk score for non-valvular atrial fibrillation: seven items, 0-9 points
- congestive heart failure 1, hypertension 1, age 65-74 1 / >=75 2, diabetes 1,
prior stroke, TIA or thromboembolism 2, vascular disease 1, and the sex
criterion (female) 1.

Guideline standing (2020 AF, Table 29 `tbl_ehaa612-T29`, Class I, Level A): for
stroke risk assessment, a risk-factor-based approach is recommended, using the
CHA2DS2-VASc clinical stroke risk score. The 2024 AF update (episode `ehae176`)
supersedes it with the sex-neutral CHA2DS2-VA, which is the sibling calculator
`cha2ds2_va`; the sex criterion is what the two differ by, and it is what makes
this calculator's band ladder depend on the caller's `sex`.

The band ladder is therefore declared `ByInput(field="sex")` (design §6.4):
male `low`(0) / `moderate`(1) / `high`(>=2), female `low`(<=1) / `moderate`(2) /
`high`(>=3). A total of 2 is `high` for a man and `moderate` for a woman, so
`band_thresholds` is not decoration - it is how a consumer tells the two apart -
and the base records which bucket resolved it as a `ladder_selected` assumption.

The anticoagulation thresholds are declared as action ladders on each sex bucket
("OAC is recommended ... >=2 in men or >=3 in women", Class I, Level A; "OAC should
be considered ... 1 in men or 2 in women", Class IIa, Level B — both printed in
`tbl_ehaa612-T29`). Before the `ByInput` bucket carried its own action ladder these
had to stay undeclared: one flat list would have handed a woman at 2 points the
Class I sentence that belongs to her at 3.

The Class I/A negative row of the same table — patients at 0 points in men or 1 in
women "should not be offered antithrombotic therapy" — is a prohibition, and the
action ladder is escalation-only (ADR-0004 known gap 3). It is stated in
`description` instead, alongside the supersession that the standing
`instrument_superseded` warning carries on every result.
"""

from typing import Annotated, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import (
    Band,
    BandLadder,
    BucketLadder,
    ByInput,
    MeasureSpec,
)
from cardioriskmcp.core.envelope import Action, Guideline, Warning


class Cha2ds2VascInput(CalculatorInput):
    """Input model for CHA2DS2-VASc score calculator.

    """

    age: int = Field(..., ge=18, le=120, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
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


# ── Measure declaration (design §6.4, §10.2) ─────────────────────────────────

def _sex_bucket(sex: str) -> str:
    """The ladder this patient's sex selects.

    `sex` is required and already normalized to 'male'/'female' by the input
    model, so the bucket is the field value itself; an unnormalized value cannot
    reach here.
    """
    return sex


# Appendix A: ByInput `sex` - male `low`/None · `moderate`/1 · `high`/2; female
# `low`/None · `moderate`/2 · `high`/3. Both ladders sit on the integer grid this
# measure's precision 0 rounds to (design §6.3), and both reproduce the deleted
# `_get_risk_level` exactly: for a man `score == 0` low, `score == 1` moderate,
# otherwise high; for a woman `score <= 1` low, `score == 2` moderate, otherwise
# high. No floor moves and no band changes hands (design §6.3.1).
#
# `actions` stays null: the anticoagulation wording in the guideline tables is
# repo prose here, and design §7 admits an `Action` only once the §16 pass has
# sourced it to a node id (Task 29).
STROKE_RISK_POINTS = MeasureSpec(
    key="stroke_risk_points",
    label="CHA2DS2-VASc stroke risk points",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="stroke_or_systemic_embolism",
    precision=0,
    bands=ByInput(
        field="sex",
        bucket=_sex_bucket,
        ladders={
            "male": BucketLadder(
                band=BandLadder(
                    bands=[
                        Band(slug="low", at_least=None),
                        Band(slug="moderate", at_least=1),
                        Band(slug="high", at_least=2),
                    ]
                ),
                actions=[
                    Action(
                        at_least=1,
                        action=(
                            "oral anticoagulation should be considered to prevent "
                            "thrombo-embolic events"
                        ),
                        source="tbl_ehaa612-T29",
                        clazz="IIa",
                        level="B",
                    ),
                    Action(
                        at_least=2,
                        action=(
                            "oral anticoagulation is recommended to prevent "
                            "thrombo-embolic events"
                        ),
                        source="tbl_ehaa612-T29",
                        clazz="I",
                        level="A",
                    ),
                ],
            ),
            "female": BucketLadder(
                band=BandLadder(
                    bands=[
                        Band(slug="low", at_least=None),
                        Band(slug="moderate", at_least=2),
                        Band(slug="high", at_least=3),
                    ]
                ),
                actions=[
                    Action(
                        at_least=2,
                        action=(
                            "oral anticoagulation should be considered to prevent "
                            "thrombo-embolic events"
                        ),
                        source="tbl_ehaa612-T29",
                        clazz="IIa",
                        level="B",
                    ),
                    Action(
                        at_least=3,
                        action=(
                            "oral anticoagulation is recommended to prevent "
                            "thrombo-embolic events"
                        ),
                        source="tbl_ehaa612-T29",
                        clazz="I",
                        level="A",
                    ),
                ],
            ),
        },
    ),
)


class Cha2ds2VascCalculator(BaseCalculator[Cha2ds2VascInput]):
    """CHA2DS2-VASc stroke risk calculator for non-valvular atrial fibrillation."""

    # Task 29 confirmed the nodes and restored the `tbl_` prefix: bare
    # `ehaa612-T29` is not a node id in the graph. `tbl_ehaa612-T8` is
    # "CHA2DS2-VASc score" (the components and points), `tbl_ehaa612-T29` is
    # "Recommendations for the prevention of thrombo-embolic events in AF", the
    # table that prints the sex-specific score thresholds this ladder is built
    # from, and the same table is the source of both action rungs.
    guideline = Guideline(
        episode="ehaa612",
        definition="tbl_ehaa612-T8",
        bands="tbl_ehaa612-T29",
        recommendation=(
            "tbl_ehaa612-T29 (Class I, Level A at >=2 in men / >=3 in women; "
            "Class IIa, Level B at 1 in men / 2 in women; Class I, Level A at 0 in "
            "men / 1 in women: a low stroke risk is identified, for whom no "
            "antithrombotic therapy should be offered)"
        ),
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
        return "cha2ds2_vasc"

    # The 2020 guideline's negative rule, quoted because the action ladder cannot
    # carry a "do not" (ADR-0004 known gap 3); it is the sentence a caller reading
    # only a `low` band would otherwise have to guess at.
    _NO_ANTITHROMBOTIC_RULE = (
        "Patients at 0 points (men) or 1 point (women) are at low thrombo-embolic "
        "risk: the 2020 AF guideline recommends that they are not offered "
        "antithrombotic therapy (Class I, Level A) - a negative recommendation, so "
        "it is stated here rather than as an action ladder."
    )

    @property
    def description(self) -> str:
        return (
            "CHA2DS2-VASc score calculates stroke risk in patients with "
            "non-valvular atrial fibrillation. Score ranges from 0 to 9. "
            "Higher scores indicate higher stroke risk. The risk categories "
            "are sex-specific: for men low 0, moderate 1, high >=2; for women "
            "low <=1, moderate 2, high >=3. "
            + self._NO_ANTITHROMBOTIC_RULE
            + " The 2024 ESC AF guidelines supersede this score with the "
            "sex-neutral CHA2DS2-VA; use the `cha2ds2_va` calculator for the "
            "current instrument."
        )

    @property
    def _supersession_warning(self) -> Warning:
        """The standing disclosure that this instrument is the retired edition."""
        return Warning(
            code="instrument_superseded",
            message=(
                "CHA2DS2-VASc is the 2020 AF guideline's instrument. The 2024 AF "
                "guideline replaced it with the sex-neutral CHA2DS2-VA, dropping "
                "the sex category, so a score of 1 means the same thing for a man "
                "and a woman there while this calculator's bands still split by "
                "sex. Nothing in this result is wrong as 2020 text; it is not the "
                "current instrument. The sibling calculator `cha2ds2_va` "
                "implements the 2024 score."
            ),
        )

    def get_input_model(self) -> type[Cha2ds2VascInput]:
        return Cha2ds2VascInput

    def _compute(self, validated_input: Cha2ds2VascInput) -> Computation:
        """Compute the CHA2DS2-VASc score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same seven item tests, the same age branch and the same sex point. What
        leaves is the result model and the sex-branched `_get_risk_level`, whose
        two branches become the two declared ladders behind `ByInput` (design
        §6.4, §10.1).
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

        # Sc: Sex category female (1 point)
        if validated_input.sex == "female":
            score += 1

        return Computation(
            values={"stroke_risk_points": score},
            warnings=[self._supersession_warning],
        )
