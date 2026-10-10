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
   >=3.5 high), the ESC diagnostic rule (score >3, or QTc >=480 ms), and the
   commonly used >=3.0 threshold for referring a patient for genetic testing.
   They disagree at exactly 3.0.
"""

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    CalculatorResult,
    ScoreType,
    normalize_sex,
)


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
# LqtsDiagnosticScoreResult.criteria_points.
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

# Schwartz (1993) probability bands, on the reachable 0.5-point grid:
# <=1 low, 1.5-3 intermediate, >=3.5 high.
PROBABILITY_BANDS: tuple[tuple[str, float, float | None], ...] = (
    ("low", 0.0, 1.0),
    ("intermediate", 1.5, 3.0),
    ("high", 3.5, None),
)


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


def _probability_band(score: float) -> str:
    """Schwartz probability band containing `score`."""
    for label, lower, upper in PROBABILITY_BANDS:
        if score >= lower and (upper is None or score <= upper):
            return label
    raise ValueError(f"score {score} falls outside every probability band")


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
        description=(
            "Sex (male or female; accepts m/f, case-insensitive). Required "
            "because the 450-459 ms QTc row applies to males only. Accepts: "
            "male, female, m, f."
        ),
    )

    qtc_ms: float = Field(
        ..., ge=200, le=800,
        description=(
            "Resting QTc in milliseconds, Bazett-corrected. >=480 scores 3.5; "
            "460-479 scores 2.0; 450-459 scores 1.0 in males only; below 450 "
            "scores 0. These three rows are alternatives - only one can score."
        ),
    )

    qtc_ge_480_in_fourth_minute_of_recovery: bool = Field(
        ...,
        description=(
            "QTc >=480 ms during the 4th minute of recovery from an exercise "
            "stress test. Additive to the resting QTc row - it is a different "
            "measurement. Scores 1.0."
        ),
    )

    torsade_de_pointes: bool = Field(
        ..., description="Polymorphic ventricular tachycardia consistent with torsade de pointes. Scores 2.0."
    )

    t_wave_alternans: bool = Field(
        ..., description="T wave alternans (beat-to-beat variation in T wave morphology or amplitude). Scores 1.0."
    )

    notched_t_wave_in_three_leads: bool = Field(
        ..., description="Notched T wave in three leads. Scores 1.0."
    )

    low_heart_rate_for_age: bool = Field(
        ..., description="Low heart rate for age. Scores 0.5."
    )

    syncope: Annotated[SyncopeCategory, BeforeValidator(_normalize_syncope)] = Field(
        ...,
        description=(
            "Syncope history: 'none' (0), 'with_stress' (2.0) or "
            "'without_stress' (1.0). The two syncope states are alternatives "
            "for the same event and never both score."
        ),
    )

    family_member_with_definite_lqts: bool = Field(
        ..., description="Family member(s) with definite long QT syndrome. Scores 1.0."
    )

    unexplained_scd_first_degree_under_30: bool = Field(
        ...,
        description=(
            "Unexplained sudden cardiac death at age <30 years in a "
            "first-degree relative. Scores 0.5."
        ),
    )

    pathogenic_mutation: bool = Field(
        ...,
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


# ── Result model ─────────────────────────────────────────────────────────────

class LqtsDiagnosticScoreResult(CalculatorResult):
    """Result of the modified long QT syndrome diagnostic score.

    Extends the shared CalculatorResult with the per-row breakdown and the
    three published interpretation rules, because a diagnostic score answers a
    different question from a risk score and the rules do not always agree.
    """

    """Point value of every Table 10 row, 0.0 or its published value."""
    criteria_points: dict[str, float]
    """Schwartz probability of LQTS: low (<=1) | intermediate (1.5-3) | high (>=3.5)."""
    lqts_probability: str
    """True when the total exceeds the ESC 2022 diagnostic threshold of 3."""
    meets_score_criterion: bool
    """True when resting QTc reaches 480 ms, the other ESC diagnostic route."""
    meets_qtc_criterion: bool
    """True when either ESC diagnostic route is satisfied - LQTS can be diagnosed clinically."""
    clinical_diagnosis_supported: bool
    """True at a total >=3, the threshold commonly used to refer for genetic testing."""
    genetic_testing_indicated: bool
    """Non-blocking notes about measurement assumptions and threshold disagreements."""
    warnings: list[str] = []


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

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[LqtsDiagnosticScoreInput]:
        return LqtsDiagnosticScoreInput

    def _calculate_from_validated(
        self, validated_input: LqtsDiagnosticScoreInput
    ) -> LqtsDiagnosticScoreResult:
        """Compute the LQTS diagnostic score and all three interpretations."""
        points = validated_input.criteria_points()
        # Every point value is a multiple of 0.5, so this sum is exact in
        # binary floating point; the round() only normalises the JSON output.
        score = round(sum(points.values()), 1)

        probability = _probability_band(score)
        meets_score = score > ESC_DIAGNOSTIC_SCORE_THRESHOLD
        meets_qtc = validated_input.qtc_ms >= ESC_DIAGNOSTIC_QTC_THRESHOLD_MS

        return LqtsDiagnosticScoreResult(
            score=score,
            score_type=self.score_unit,
            risk_level=probability,
            criteria_points=points,
            lqts_probability=probability,
            meets_score_criterion=meets_score,
            meets_qtc_criterion=meets_qtc,
            clinical_diagnosis_supported=meets_score or meets_qtc,
            genetic_testing_indicated=score >= GENETIC_TESTING_SCORE_THRESHOLD,
            warnings=self._warnings(validated_input, score, meets_score, meets_qtc),
        )

    def _get_risk_level(
        self, score: float, *, validated_input: LqtsDiagnosticScoreInput | None = None
    ) -> str:
        """Probability of LQTS for `score`: low (<=1), intermediate (1.5-3), high (>=3.5)."""
        return _probability_band(score)

    @staticmethod
    def _warnings(
        validated_input: LqtsDiagnosticScoreInput,
        score: float,
        meets_score: bool,
        meets_qtc: bool,
    ) -> list[str]:
        """Flag measurement assumptions and the places where the thresholds disagree."""
        warnings: list[str] = [
            "QTc is assumed Bazett-corrected, which is what the Table 10 "
            "cut-offs are based on; Bazett over-corrects above ~90 bpm and "
            "under-corrects below ~50. Before the score is read as congenital "
            "LQTS, secondary causes of QT prolongation (QT-prolonging drugs, "
            "electrolyte disturbance, acquired cardiac conditions) must be "
            "excluded - the same guideline section covers acquired LQTS."
        ]

        if validated_input.sex == "female" and QTC_BORDERLINE_LOWER_MS <= validated_input.qtc_ms < QTC_MODERATE_LOWER_MS:
            warnings.append(
                f"QTc {validated_input.qtc_ms:.0f} ms scores nothing: the "
                "450-459 ms row of Table 10 is specified 'in males' only. A "
                "male with the same QTc would score 1.0."
            )

        if score == ESC_DIAGNOSTIC_SCORE_THRESHOLD:
            warnings.append(
                "A total of exactly 3.0 sits on a disagreement between the "
                "rules: the ESC diagnostic criterion is score >3, so 3.0 does "
                "not meet it, while 3.0 is the threshold commonly used to "
                "refer a patient for genetic testing, and the Schwartz band "
                "for 3.0 is still 'intermediate' probability."
            )

        if meets_score and not meets_qtc:
            warnings.append(
                "The score exceeds 3 while resting QTc is below 480 ms, so the "
                "diagnosis rests on the score alone. That is legitimate under "
                "the 2022 ESC guideline - a pathogenic mutation carries the "
                "diagnosis independent of QT duration, and 20-25% of "
                "gene-confirmed LQTS has a normal resting QTc - but it is the "
                "counter-intuitive branch and should be reported as such."
            )

        if validated_input.pathogenic_mutation:
            warnings.append(
                "A pathogenic mutation is present (3.5 points). Per the 2022 "
                "ESC guideline, relatives who carry a mutation without QT "
                "prolongation still receive a diagnosis of LQTS, though they "
                "are at lower risk than phenotype-positive carriers."
            )

        return warnings
