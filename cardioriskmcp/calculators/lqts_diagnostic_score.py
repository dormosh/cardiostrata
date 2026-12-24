"""Modified long QT syndrome (LQTS) diagnostic score.

A **diagnostic** score: the total expresses the probability that the patient
has LQTS, not their risk of sudden cardiac death. That distinguishes it from
the other inherited-cardiac ids in this repository (`hcm_risk_scd`,
`lmna_risk_vta`, `pln_risk`), which are prognostic.

Source of the criteria and every point value:
    2022 ESC Guidelines for the management of patients with ventricular
    arrhythmias and the prevention of sudden cardiac death, Sec 7.2.2 "Long QT
    syndrome (including acquired long QT syndrome)", Table 10 - "Modified long
    QT syndrome diagnostic score" (corpus node `tbl_ehac262-T10`).

Diagnostic rule, same section (chunk `chk_055_02_e97522ca`):
    "This panel of experts has confirmed the diagnostic criteria proposed in
    the previous version of the guidelines: a QTc >=480 ms or a LQTS risk
    score >3 (Table 10) for clinical diagnosis. In the presence of arrhythmic
    syncope or CA, a QTc >=460 ms is sufficient to consider a diagnosis of
    LQTS."

That chunk prints one number for this score - ">3" - and it is a
clinical-diagnosis rule, not a three-rung ladder. The probability bands the
measure is banded on (<=1 low, 1.5-3 intermediate, >=3.5 high) are the 1993
Schwartz scale the guideline adopted, and only the >3 end of them is ESC text;
`guideline.bands` states which floor is whose.

Primary literature: Schwartz PJ, Moss AJ, Vincent GM, Crampton RS. Diagnostic
criteria for the long QT syndrome. An update. Circulation 1993;88(2):782-4 -
PMID 8339437. The ESC "modified" version adds the pathogenic-mutation criterion
and drops congenital deafness from the 1993 list.

Three implementation decisions worth knowing:

1. The three resting-QTc rows are **alternatives, not additions**. Table 10
   lists them as separate rows, and summing them would inflate the score by up
   to 6.5 points. They are banded top-down and exactly one can score. The
   fourth QTc row (>=480 ms in the 4th minute of recovery from an exercise
   stress test) is a different measurement and *is* additive.
2. Syncope is a **three-state enum**, not two booleans: "with stress" (2.0)
   and "without stress" (1.0) describe the same historical event, and two
   booleans would let one syncope score 3.0.
3. **Three thresholds coexist** and are reported separately rather than
   collapsed: the Schwartz probability bands (<=1 low, 1.5-3 intermediate,
   >=3.5 high), which are the declared band ladder on the one measure; the ESC
   diagnostic rule (score >3, or QTc >=480 ms), which is three audit booleans;
   and the commonly used >=3.0 threshold for referring a patient for genetic
   testing, which is a fourth. They disagree at exactly 3.0, and the envelope
   keeps all four visible instead of collapsing them into one field.

The probability bands are declared data (`LQTS_DIAGNOSTIC_POINTS`), not a band
function: the base resolves the rung, so the deleted `_probability_band` and
`_get_risk_level` leave no second copy of the edges behind.
"""

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Action, Guideline, Warning


# ── Enums ────────────────────────────────────────────────────────────────────

class SyncopeCategory(StrEnum):
    """Syncope history, as Table 10 splits it by trigger.

    "with stress" and "without stress" are alternatives describing the same
    historical event, so they can never both score.
    """

    NONE = "none"
    WITH_STRESS = "with_stress"
    WITHOUT_STRESS = "without_stress"


def _normalize_syncope(v: Any) -> SyncopeCategory:
    """Normalize syncope category: case-insensitive, strip whitespace."""
    if isinstance(v, SyncopeCategory):
        return v
    if isinstance(v, str):
        lower = v.strip().lower()
        try:
            return SyncopeCategory(lower)
        except ValueError:
            pass
    valid = ", ".join(member.value for member in SyncopeCategory)
    raise ValueError(f"Invalid syncope category '{v}'. Must be one of: {valid}")


# ── Point tables (Table 10, verbatim) ────────────────────────────────────────

# Canonical criterion keys, in Table 10 order. Keys of
# LqtsDiagnosticScoreAudit.criteria_points.
CRITERION_KEYS: tuple[str, ...] = (
    "qtc_ge_480_ms",
    "qtc_460_to_479_ms",
    "qtc_450_to_459_ms_male",
    "qtc_ge_480_ms_fourth_minute_recovery",
    "torsade_de_pointes",
    "t_wave_alternans",
    "notched_t_wave_in_three_leads",
    "low_heart_rate_for_age",
    "syncope_with_stress",
    "syncope_without_stress",
    "family_member_with_definite_lqts",
    "unexplained_scd_first_degree_under_30",
    "pathogenic_mutation",
)

# Point value of every Table 10 row.
POINTS: dict[str, float] = {
    "qtc_ge_480_ms": 3.5,
    "qtc_460_to_479_ms": 2.0,
    "qtc_450_to_459_ms_male": 1.0,
    "qtc_ge_480_ms_fourth_minute_recovery": 1.0,
    "torsade_de_pointes": 2.0,
    "t_wave_alternans": 1.0,
    "notched_t_wave_in_three_leads": 1.0,
    "low_heart_rate_for_age": 0.5,
    "syncope_with_stress": 2.0,
    "syncope_without_stress": 1.0,
    "family_member_with_definite_lqts": 1.0,
    "unexplained_scd_first_degree_under_30": 0.5,
    "pathogenic_mutation": 3.5,
}

# Resting-QTc band edges. Half-open so a float QTc always lands in a band
# rather than in a printed gap (Table 10 writes "460-479" and "450-459").
QTC_SEVERE_MS = 480.0
QTC_MODERATE_LOWER_MS = 460.0
QTC_BORDERLINE_LOWER_MS = 450.0

# Boolean rows: {input field: criterion key}.
BOOLEAN_ROWS: dict[str, str] = {
    "qtc_ge_480_in_fourth_minute_of_recovery": "qtc_ge_480_ms_fourth_minute_recovery",
    "torsade_de_pointes": "torsade_de_pointes",
    "t_wave_alternans": "t_wave_alternans",
    "notched_t_wave_in_three_leads": "notched_t_wave_in_three_leads",
    "low_heart_rate_for_age": "low_heart_rate_for_age",
    "family_member_with_definite_lqts": "family_member_with_definite_lqts",
    "unexplained_scd_first_degree_under_30": "unexplained_scd_first_degree_under_30",
    "pathogenic_mutation": "pathogenic_mutation",
}

# Highest reachable total: every row scoring at once (see the plan §2).
MAX_SCORE = 16.0

# ESC 2022 Sec 7.2.2 diagnostic thresholds.
ESC_DIAGNOSTIC_SCORE_THRESHOLD = 3.0   # rule is strictly greater than this
ESC_DIAGNOSTIC_QTC_THRESHOLD_MS = 480.0

# Referral threshold for genetic testing used in the LQTS literature.
GENETIC_TESTING_SCORE_THRESHOLD = 3.0

# ── Graders ──────────────────────────────────────────────────────────────────

def _qtc_criterion_keys(qtc_ms: float, sex: str) -> tuple[str, ...]:
    """Return the single resting-QTc row that `qtc_ms` earns, or an empty tuple.

    The three rows are mutually exclusive and evaluated most-severe first. The
    450-459 ms row applies to males only, per Table 10.
    """
    if qtc_ms >= QTC_SEVERE_MS:
        return ("qtc_ge_480_ms",)
    if qtc_ms >= QTC_MODERATE_LOWER_MS:
        return ("qtc_460_to_479_ms",)
    if sex == "male" and qtc_ms >= QTC_BORDERLINE_LOWER_MS:
        return ("qtc_450_to_459_ms_male",)
    return ()


# ── Input model ──────────────────────────────────────────────────────────────

class LqtsDiagnosticScoreInput(CalculatorInput):
    """Input model for the modified long QT syndrome diagnostic score.

    All thirteen Table 10 rows are covered by eleven fields: the three resting
    QTc rows share `qtc_ms`, and the two syncope rows share the `syncope`
    enum. Every field is required - the score has no missing-data variant, and
    silently omitting a positive finding under-states the probability of LQTS
    in exactly the patient the score exists to catch.
    """

    sex: Annotated[str, BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description=(
            "Sex (male or female; accepts m/f, case-insensitive). Required "
            "because the 450-459 ms QTc row applies to males only. Accepts: "
            "male, female, m, f."
        ),
    )

    qtc_ms: float = Field(
        ..., ge=200, le=800,
        title="Resting QTc",
        description=(
            "Resting QTc in milliseconds, Bazett-corrected. >=480 scores 3.5; "
            "460-479 scores 2.0; 450-459 scores 1.0 in males only; below 450 "
            "scores 0. These three rows are alternatives - only one can score."
        ),
        json_schema_extra={"units": "ms"},
    )

    qtc_ge_480_in_fourth_minute_of_recovery: bool = Field(
        ...,
        title="QTc at least 480 ms in the fourth minute of recovery",
        description=(
            "QTc >=480 ms during the 4th minute of recovery from an exercise "
            "stress test. Additive to the resting QTc row - it is a different "
            "measurement. Scores 1.0."
        ),
    )

    torsade_de_pointes: bool = Field(
        ..., title="Torsade de pointes", description="Polymorphic ventricular tachycardia consistent with torsade de pointes. Scores 2.0."
    )

    t_wave_alternans: bool = Field(
        ..., title="T wave alternans", description="T wave alternans (beat-to-beat variation in T wave morphology or amplitude). Scores 1.0."
    )

    notched_t_wave_in_three_leads: bool = Field(
        ..., title="Notched T wave in three leads", description="Notched T wave in three leads. Scores 1.0."
    )

    low_heart_rate_for_age: bool = Field(
        ..., title="Low heart rate for age", description="Low heart rate for age. Scores 0.5."
    )

    syncope: Annotated[SyncopeCategory, BeforeValidator(_normalize_syncope)] = Field(
        ...,
        title="Syncope history",
        description=(
            "Syncope history: 'none' (0), 'with_stress' (2.0) or "
            "'without_stress' (1.0). The two syncope states are alternatives "
            "for the same event and never both score."
        ),
    )

    family_member_with_definite_lqts: bool = Field(
        ..., title="Family member with definite long QT syndrome", description="Family member(s) with definite long QT syndrome. Scores 1.0."
    )

    unexplained_scd_first_degree_under_30: bool = Field(
        ...,
        title="Unexplained sudden cardiac death in a first-degree relative",
        description=(
            "Unexplained sudden cardiac death at age <30 years in a "
            "first-degree relative. Scores 0.5."
        ),
    )

    pathogenic_mutation: bool = Field(
        ...,
        title="Pathogenic mutation in a long QT syndrome gene",
        description=(
            "Pathogenic mutation in a gene associated with long QT syndrome. "
            "Scores 3.5 - the criterion the 2022 ESC guideline added to the "
            "1993 score."
        ),
    )

    # ── Grading ──────────────────────────────────────────────────────────────

    def criteria_points(self) -> dict[str, float]:
        """Score every Table 10 row, in table order.

        Rows that do not apply hold 0.0, so the dict is a complete audit trail
        against the guideline table and its values sum to the score.
        """
        points = {key: 0.0 for key in CRITERION_KEYS}

        for key in _qtc_criterion_keys(self.qtc_ms, self.sex):
            points[key] = POINTS[key]

        for field_name, key in BOOLEAN_ROWS.items():
            if getattr(self, field_name):
                points[key] = POINTS[key]

        if self.syncope is SyncopeCategory.WITH_STRESS:
            points["syncope_with_stress"] = POINTS["syncope_with_stress"]
        elif self.syncope is SyncopeCategory.WITHOUT_STRESS:
            points["syncope_without_stress"] = POINTS["syncope_without_stress"]

        return {key: points[key] for key in CRITERION_KEYS}


# ── Audit payload ────────────────────────────────────────────────────────────

class LqtsDiagnosticScoreAudit(BaseModel):
    """The per-row breakdown and the diagnostic rules a band cannot carry.

    `LqtsDiagnosticScoreResult` carried seven extra fields. The score and its
    probability band are one measure now, and `lqts_probability` - a verbatim
    duplicate of the band (audit defect 7) - is deleted with it. What stays is
    what no measure can hold: the point value of every Table 10 row, and the
    two published rules that are not the probability ladder. The ESC rule is a
    disjunction, so it is reported as its two routes plus their conclusion, and
    the genetic-testing referral threshold is a separate judgement on the same
    total. A diagnostic score answers a different question from a risk score,
    and these four booleans are where that difference shows (ADR-0002, design
    §13).
    """

    """Point value of every Table 10 row, 0.0 or its published value."""
    criteria_points: dict[str, float]
    """True when the total exceeds the ESC 2022 diagnostic threshold of 3."""
    meets_score_criterion: bool
    """True when resting QTc reaches 480 ms, the other ESC diagnostic route."""
    meets_qtc_criterion: bool
    """True when either ESC diagnostic route is satisfied - LQTS can be diagnosed clinically."""
    clinical_diagnosis_supported: bool
    """True at a total >=3, the threshold commonly used to refer for genetic testing."""
    genetic_testing_indicated: bool


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# The Schwartz (1993) probability bands - <=1 low, 1.5-3 intermediate, >=3.5
# high - as a ladder on the grid this measure reports (precision 1, Appendix A).
# The published scale moves in 0.5 steps, so both floors are reachable values
# and the generated boundary test can step across each one (design §6.3, §17.3).
#
# The floors reproduce the old `_probability_band` exactly on every reachable
# total: 1.0 and below take `low`, 1.5 to 3.0 take `intermediate`, 3.5 and above
# take `high`. The old function also raised for a total in one of the printed
# gaps (1.1-1.4, 3.1-3.4); no sum of Table 10 rows can land there, and the
# resolver's `at_least` rule is what replaces its upper bounds.
LQTS_DIAGNOSTIC_POINTS = MeasureSpec(
    key="lqts_diagnostic_points",
    label="Modified long QT syndrome diagnostic score",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="long_qt_syndrome",
    precision=1,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=1.5),
            Band(slug="high", at_least=3.5),
        ]
    ),
    actions=[
        Action(
            # The guideline's threshold is ">3"; every scored item in Table 10 moves
            # in steps of 0.5, so 3.5 is the lowest value this score can take that
            # satisfies it. The floor is stated on the ladder's own grid.
            at_least=3.5,
            action=(
                "LQTS is diagnosed - no further scoring is needed to call the "
                "diagnosis - when the score exceeds 3"
            ),
            source="tbl_ehac262-ILT41",
            clazz="I",
            level="C",
        )
    ],
)


# ── Calculator ───────────────────────────────────────────────────────────────

class LqtsDiagnosticScoreCalculator(BaseCalculator[LqtsDiagnosticScoreInput]):
    """Modified long QT syndrome diagnostic score.

    Sums the thirteen Table 10 criteria (ECG findings, syncope history, family
    history, and a pathogenic mutation) into a score whose total expresses the
    probability of LQTS. Reports the Schwartz probability bands and the 2022
    ESC clinical-diagnosis rule (QTc >=480 ms or score >3) separately.

    Reference: 2022 ESC Guidelines on ventricular arrhythmias and prevention of
    sudden cardiac death, Sec 7.2.2, Table 10; original score Schwartz PJ et
    al., Circulation 1993.
    """

    # Task 29 read the episode and split the two floors. `tbl_ehac262-T10`
    # ("Modified long QT syndrome diagnostic score") publishes the items and their
    # point values — and nothing else: the score-interpretation rows (<1 low risk,
    # 1.5-3 intermediate, >3 high) are not in the node, so it is the definition
    # node only. Of the two ladder floors, the upper one IS stated by the guideline:
    # `chk_055_02_e97522ca` — "a QTc >=480 ms or a LQTS risk score >3 (ehac262-T10)
    # for clinical diagnosis" — which is the `high` rung at `at_least=3.5` on this
    # measure's 0.5 grid. The `intermediate` floor at 1.5 is printed by no node in
    # `ehac262`; it comes from the 1993 Schwartz paper, which is why
    # `primary_publication` carries that source (design §16 step 5).
    # `bands` says the same split in the payload, not only
    # here, so a caller reading `band_thresholds: [1.5, 3.5]` can tell which floor
    # the guideline printed.
    guideline = Guideline(
        episode="ehac262",
        definition="tbl_ehac262-T10",
        bands=(
            "chk_055_02_e97522ca prints one number for this score - 'a LQTS risk "
            "score >3' for clinical diagnosis - which is where this ladder's "
            "`high` rung starts (3.5, the next reachable value above 3 on the "
            "score's 0.5 grid). The `intermediate` floor at 1.5 is printed by no "
            "node in ehac262: the <=1 / 1.5-3 / >=3.5 probability bands are the "
            "1993 modified Schwartz scale carried in `primary_publication`, which "
            "the guideline adopted without re-stating its middle rung. The graded "
            "form of the >3 rule is tbl_ehac262-ILT41 (Class I, Level C)"
        ),
        # The score's use IS graded: Recommendation Table 41 puts a class on the
        # diagnostic criterion this ladder exists to apply. `chk_055_02_e97522ca`
        # states the same rule in section prose without a class.
        recommendation="tbl_ehac262-ILT41 (Class I, Level C: 'LQTS is diagnosed "
                       "with either QTc >=480 ms in the presence of uncertain "
                       "symptoms or an LQTS diagnostic score >3') / "
                       "chk_055_02_e97522ca (the same criterion in prose, ungraded)",
        primary_publication=(
            "Schwartz PJ, Moss AJ, Vincent GM, Crampton RS. Diagnostic criteria "
            "for the long QT syndrome. An update. Circulation 1993;88(2):782-4. "
            "PMID 8339437."
        ),
    )
    measures = (LQTS_DIAGNOSTIC_POINTS,)
    headline = "lqts_diagnostic_points"

    @property
    def name(self) -> str:
        return "lqts_diagnostic_score"

    @property
    def description(self) -> str:
        return (
            "The modified long QT syndrome diagnostic score is a DIAGNOSTIC "
            "score: its total expresses the probability that a patient has "
            "LQTS, not their risk of sudden cardiac death. It sums thirteen "
            "criteria from ECG, syncope and family history plus a pathogenic "
            "mutation (2022 ESC ventricular arrhythmia/SCD Table 10; the "
            "genetic row is the ESC modification of the 1993 Schwartz score). "
            "Range 0-16 in 0.5 steps. Probability: <=1 low, 1.5-3 "
            "intermediate, >=3.5 high. The 2022 ESC guideline supports a "
            "clinical diagnosis at QTc >=480 ms OR score >3. The three resting "
            "QTc rows are alternatives and only one scores; syncope with and "
            "without stress are alternatives. QTc is assumed Bazett-corrected, "
            "and secondary causes of QT prolongation must be excluded."
        )

    def get_input_model(self) -> type[LqtsDiagnosticScoreInput]:
        return LqtsDiagnosticScoreInput

    def _compute(self, validated_input: LqtsDiagnosticScoreInput) -> Computation:
        """Score the thirteen Table 10 rows and apply the two published rules.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same `criteria_points()` call, the same sum, the same two threshold
        comparisons. What leaves is the result model, `_get_risk_level` and
        `_probability_band`, because the base bands the value from the declared
        ladder (design §10.1).

        The total is handed over unrounded. Every Table 10 point value is a
        multiple of 0.5, so the sum is exact in binary floating point and the
        base's round to this measure's 1 dp precision reproduces the deleted
        `round(sum(points.values()), 1)` exactly - no value moves (see the band-
        delta sweep in the migration commit). The two rule comparisons below are
        made on that same exact total, as they were before.
        """
        points = validated_input.criteria_points()
        score = sum(points.values())

        meets_score = score > ESC_DIAGNOSTIC_SCORE_THRESHOLD
        meets_qtc = validated_input.qtc_ms >= ESC_DIAGNOSTIC_QTC_THRESHOLD_MS

        return Computation(
            values={"lqts_diagnostic_points": score},
            audit=LqtsDiagnosticScoreAudit(
                criteria_points=points,
                meets_score_criterion=meets_score,
                meets_qtc_criterion=meets_qtc,
                clinical_diagnosis_supported=meets_score or meets_qtc,
                genetic_testing_indicated=score >= GENETIC_TESTING_SCORE_THRESHOLD,
            ),
            warnings=self._warnings(validated_input, score, meets_score, meets_qtc),
        )

    @staticmethod
    def _warnings(
        validated_input: LqtsDiagnosticScoreInput,
        score: float,
        meets_score: bool,
        meets_qtc: bool,
    ) -> list[Warning]:
        """Flag measurement assumptions and the places where the thresholds disagree.

        The prose is unchanged from the pre-migration `list[str]`; only the
        container is coded, so the contract suite can assert each note by code
        instead of matching sentences (design §9.2).
        """
        warnings: list[Warning] = [
            Warning(
                code="measurement_convention_assumed",
                message=(
                    "QTc is assumed Bazett-corrected, which is what the Table 10 "
                    "cut-offs are based on; Bazett over-corrects above ~90 bpm and "
                    "under-corrects below ~50. Before the score is read as congenital "
                    "LQTS, secondary causes of QT prolongation (QT-prolonging drugs, "
                    "electrolyte disturbance, acquired cardiac conditions) must be "
                    "excluded - the same guideline section covers acquired LQTS."
                ),
            )
        ]

        if validated_input.sex == "female" and QTC_BORDERLINE_LOWER_MS <= validated_input.qtc_ms < QTC_MODERATE_LOWER_MS:
            warnings.append(
                Warning(
                    code="criterion_limited_by_input",
                    message=(
                        f"QTc {validated_input.qtc_ms:.0f} ms scores nothing: the "
                        "450-459 ms row of Table 10 is specified 'in males' only. A "
                        "male with the same QTc would score 1.0."
                    ),
                )
            )

        if score == ESC_DIAGNOSTIC_SCORE_THRESHOLD:
            warnings.append(
                Warning(
                    code="boundary_is_exclusive",
                    message=(
                        "A total of exactly 3.0 sits on a disagreement between the "
                        "rules: the ESC diagnostic criterion is score >3, so 3.0 does "
                        "not meet it, while 3.0 is the threshold commonly used to "
                        "refer a patient for genetic testing, and the Schwartz band "
                        "for 3.0 is still 'intermediate' probability."
                    ),
                )
            )

        if meets_score and not meets_qtc:
            warnings.append(
                Warning(
                    code="diagnosis_without_confirming_measurement",
                    message=(
                        "The score exceeds 3 while resting QTc is below 480 ms, so the "
                        "diagnosis rests on the score alone. That is legitimate under "
                        "the 2022 ESC guideline - a pathogenic mutation carries the "
                        "diagnosis independent of QT duration, and 20-25% of "
                        "gene-confirmed LQTS has a normal resting QTc - but it is the "
                        "counter-intuitive branch and should be reported as such."
                    ),
                )
            )

        if validated_input.pathogenic_mutation:
            warnings.append(
                Warning(
                    code="genetic_finding_implications",
                    message=(
                        "A pathogenic mutation is present (3.5 points). Per the 2022 "
                        "ESC guideline, relatives who carry a mutation without QT "
                        "prolongation still receive a diagnosis of LQTS, though they "
                        "are at lower risk than phenotype-positive carriers."
                    ),
                )
            )

        return warnings
