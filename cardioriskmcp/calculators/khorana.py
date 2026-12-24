"""Khorana Risk Score for Venous Thromboembolism in Cancer Patients.

Predicts the risk of cancer-associated venous thromboembolism (VTE) in
ambulatory patients receiving chemotherapy. Five items, 0-6 points.

Source of the criteria and the point rule:
    Khorana AA, et al. J Clin Oncol. 2008;26(16):2755-2756, as quoted below.

The band ladder follows ESC's own use of the score. `ehac244` §6.6.4 chunk
`chk_072_07_856b54d0` speaks of "high-risk ambulatory patients receiving
systemic cancer therapy (Khorana score ≥ 2)", so `high` starts at 2 - the same
point the apixaban `Action(at_least=2, ...)` fires at. The 2008 publication's
own high tertile is ≥ 3, and no node in the loaded corpus prints a Khorana
category table, so `guideline.bands` stays null: the ≥ 2 rung is a guideline
sentence, not a published strata table. `guideline.definition` and
`guideline.recommendation` carry the two prose nodes that do exist -
`chk_072_07_856b54d0` and `chk_072_06_e8525f19`, which endorses determining
VTE risk with "proposed scores such as the Khorana or the COMPASS-CAT ...
score".

Design §7 keeps actions on a ladder of their own, and the two ladders are still
declared separately. What §7 cannot mean is labelling a patient milder than the
risk group the guideline is treating: this module used to band 2 `intermediate`
while handing out the high-risk action, and that contradiction is what the
floors below are now arranged to prevent.

Two measures, and only one of them is a number this model can produce:

- `vte_risk_points` - the points total, banded `low`(0) / `intermediate`(1) /
  `high`(≥2) on the integer grid.
- `estimated_vte_risk_2.5m` - always null. The published 2.5-month VTE rates
  are observed **ranges** per risk group (0.3-0.8% / 1.8-2.0% / 6.7-7.1%), not
  point estimates, and no source in the corpus prints a point. Putting a number
  in `value` would mean inventing one, and the tempting candidate - the lower
  bound of the range - is what design §5.4 forbids. Those ranges are the 2008
  publication's tertiles (0 / 1-2 / ≥3), so the table holding them is keyed by
  the points total and not by the band: moving `high` down to 2 must not drag
  the ≥3 group's incidence onto a 2-point patient. The range the literature does
  print stays in `KhoranaAudit.vte_risk_pct_range`, the same treatment the PAH
  mortality measures get.
"""

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
)
from cardioriskmcp.core.declaration import (
    Band,
    BandLadder,
    MeasureSpec,
    NOT_APPLICABLE,
)
from cardioriskmcp.core.envelope import Action, Guideline


# ── Cancer type enum ─────────────────────────────────────────────────────────

class CancerType(StrEnum):
    """Primary cancer types used in the Khorana Risk Score.

    Stomach and pancreas score 2 points (very high VTE risk).
    Lung, lymphoma, gynecologic, bladder, and testicular score 1 point (high VTE risk).
    All other cancers score 0 points.
    """

    STOMACH = "stomach"
    PANCREAS = "pancreas"
    LUNG = "lung"
    LYMPHOMA = "lymphoma"
    GYNECOLOGIC = "gynecologic"
    BLADDER = "bladder"
    TESTICULAR = "testicular"
    OTHER = "other"


def _normalize_cancer_type(v: Any) -> CancerType:
    """Normalize cancer type: case-insensitive, strip whitespace, map to enum."""
    if isinstance(v, CancerType):
        return v
    if isinstance(v, str):
        lower = v.strip().lower()
        try:
            return CancerType(lower)
        except ValueError:
            pass
    valid = ", ".join(member.value for member in CancerType)
    raise ValueError(
        f"Invalid cancer type '{v}'. Must be one of: {valid}"
    )


# ── Coefficient constants ────────────────────────────────────────────────────

VERY_HIGH_RISK_CANCERS: set[CancerType] = {
    CancerType.STOMACH,
    CancerType.PANCREAS,
}

HIGH_RISK_CANCERS: set[CancerType] = {
    CancerType.LUNG,
    CancerType.LYMPHOMA,
    CancerType.GYNECOLOGIC,
    CancerType.BLADDER,
    CancerType.TESTICULAR,
}

# The observed 2.5-month VTE rate the Khorana literature reports for each risk
# group. Ranges, not points, which is why they live in the audit payload beside
# the null `estimated_vte_risk_2.5m` measure rather than in its `value`
# (design §5.4).
#
# Keyed by the points total, not by the band slug. These three ranges are the
# 2008 publication's own tertiles - 0, 1-2, and ≥3 - and the band ladder follows
# ESC's ≥ 2 boundary instead. Keying by band would silently report the ≥3 group's
# 6.7-7.1% for a patient the publication measured at 1.8-2.0%, so the incidence
# stays where the measurement was taken and only the label moves. Every reachable
# total 0-6 is present: the five items are bounded, so no lookup can miss.
VTE_PCT_RANGE_BY_POINTS: dict[int, str] = {
    0: "0.3-0.8",
    1: "1.8-2.0",
    2: "1.8-2.0",
    3: "6.7-7.1",
    4: "6.7-7.1",
    5: "6.7-7.1",
    6: "6.7-7.1",
}


# ── Input model ──────────────────────────────────────────────────────────────

class KhoranaInput(CalculatorInput):
    """Input model for Khorana Risk Score calculator.

    Predicts risk of cancer-associated venous thromboembolism (VTE)
    based on primary cancer type and laboratory/clinical factors.

    Reference: Khorana AA, et al. J Clin Oncol. 2008;26(16):2755-2756.
    """

    cancer_type: Annotated[CancerType, BeforeValidator(_normalize_cancer_type)] = Field(
        ...,
        title="Primary cancer type",
        description=(
            "Primary cancer type. "
            "Stomach and pancreas score 2 points. "
            "Lung, lymphoma, gynecologic, bladder, and testicular score 1 point. "
            "All other cancers score 0 points."
        ),
    )

    platelet_count_x10e9_per_l: float = Field(
        ...,
        ge=0,
        title="Pre-chemotherapy platelet count",
        description="Pre-chemotherapy platelet count in ×10^9/L (≥ 350 scores 1 point).",
        json_schema_extra={"units": "x10^9/L"},
    )

    hemoglobin_g_dl: float = Field(
        ...,
        ge=0,
        title="Hemoglobin level",
        description="Hemoglobin level in g/dL (< 10 scores 1 point).",
        json_schema_extra={"units": "g/dL"},
    )

    leukocyte_count_x10e9_per_l: float = Field(
        ...,
        ge=0,
        title="Pre-chemotherapy leukocyte count",
        description="Pre-chemotherapy leukocyte (WBC) count in ×10^9/L (> 11 scores 1 point).",
        json_schema_extra={"units": "x10^9/L"},
    )

    bmi_kg_m2: float = Field(
        ...,
        ge=0,
        title="Body mass index",
        description="Body mass index in kg/m² (≥ 35 scores 1 point).",
        json_schema_extra={"units": "kg/m2"},
    )

    receiving_erythropoiesis_stimulating_agent: bool = Field(
        ...,
        title="Receiving erythropoiesis-stimulating agent",
        description=(
            "True if patient is receiving erythropoiesis-stimulating agents "
            "(e.g. epoetin alfa, darbepoetin alfa). Scores 1 point."
        ),
    )


# ── Audit payload ────────────────────────────────────────────────────────────

class KhoranaAudit(BaseModel):
    """The published incidence range that belongs to this patient's score tertile.

    The 2.5-month VTE rate is an interval in the source, so it cannot be a
    measure `value` (design §5.4); it is carried here as the string the
    literature prints, next to the null measure it qualifies. ADR-0002 keeps
    `audit` for what is neither a number to band nor a disclosure.

    The tertile is the primary publication's (0 / 1-2 / ≥3), which is not this
    module's band ladder: ESC's ≥ 2 boundary changes the label a patient gets,
    not the incidence measured in patients who scored that number.
    """

    # `Field(description=...)`, not a bare string literal above the annotation:
    # a second expression statement after the class docstring is evaluated and
    # discarded, so the description would never reach `model_json_schema()`.
    vte_risk_pct_range: str = Field(
        description=(
            "Observed 2.5-month VTE rate range for the score tertile this "
            "patient falls into (0 / 1-2 / >=3 in the primary publication)."
        )
    )


# ── Measure declarations (design §6, §7, §10.2) ──────────────────────────────

# `low`/None · `intermediate`/1 · `high`/2, precision 0. The floors are on the
# integer grid the points total actually moves on, so they are reachable values
# (design §6.3).
#
# `high` sits at 2 because that is where the guideline puts it:
# `chk_072_07_856b54d0` names "high-risk ambulatory patients receiving systemic
# cancer therapy (Khorana score >= 2)" and the apixaban action hangs on the same
# number. The 2008 publication's own high tertile is >= 3, and it is the ladder
# this module used before; with `high` at 3, a score of exactly 2 - the patient
# the guideline and its two trials address - was labelled `intermediate` in the
# same payload that handed out the high-risk action. Design §7 declares the
# action separately from the bands, which keeps a recommendation visible when no
# band edge was crossed; it does not license a band that contradicts the
# guideline's own risk name for that threshold.
VTE_RISK_POINTS = MeasureSpec(
    key="vte_risk_points",
    label="Khorana VTE risk points",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="venous_thromboembolism",
    precision=0,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=1),
            Band(slug="high", at_least=2),
        ]
    ),
    actions=[
        Action(
            at_least=2,
            action=(
                "consider thromboprophylaxis with apixaban 2.5 mg twice daily "
                "(over 180 days this lowered the rate of VTE, though major "
                "bleeding was more frequent than with placebo); the rivaroxaban "
                "10 mg once-a-day arm printed beside it did not reach significance, "
                "and the guideline adds that further data are warranted and that "
                "the decision should follow a discussion of the relative benefits "
                "and risks with the patient"
            ),
            source="chk_072_07_856b54d0",
        )
    ],
)

# The 2.5-month incidence the risk groups are associated with. Declared so the
# concept stays visible in `scores[]` with its own horizon, but never valued:
# the source prints an observed range per tertile (0.3-0.8 / 1.8-2.0 / 6.7-7.1)
# and no point estimate exists in the corpus, so `value` is null with the
# reason stated and the range goes to the audit payload (design §5.4). The
# three ranges are disjoint, so this is not a guideline gap - only a measure
# whose source declines to print a number.
ESTIMATED_VTE_RISK_2_5M = MeasureSpec(
    key="estimated_vte_risk_2.5m",
    label="Estimated 2.5-month VTE risk",
    unit="percent",
    direction="higher_is_worse",
    horizon="2.5m",
    outcome="venous_thromboembolism",
    precision=1,
    bands=NOT_APPLICABLE,
    null_reason=(
        "the Khorana literature reports an observed 2.5-month VTE rate range "
        "per risk group, not a point estimate"
    ),
)


# ── Calculator ───────────────────────────────────────────────────────────────

class KhoranaCalculator(BaseCalculator[KhoranaInput]):
    """Khorana Risk Score calculator for VTE in cancer patients.

    Predicts the risk of venous thromboembolism for cancer patients
    depending on type of cancer and other laboratory and clinical factors.
    Score ranges from 0 to 6.

    Band ladder (ESC's usage, `chk_072_07_856b54d0`):
        - Low: Score 0
        - Intermediate: Score 1
        - High: Score >=2

    Published 2.5-month VTE rate by Khorana tertile (observed range per group):
        - Score 0: 0.3-0.8%
        - Score 1-2: 1.8-2.0%
        - Score >=3: 6.7-7.1%

    The rates are ranges in the source, so they are reported in the audit
    payload rather than as a measure value; see `ESTIMATED_VTE_RISK_2_5M`. The
    tertiles behind those ranges are the primary publication's, not this band
    ladder's, so the audit lookup is keyed by points (see
    `VTE_PCT_RANGE_BY_POINTS`).

    Reference: Khorana AA, et al. Development of a predictive model for thrombosis
    in cancer patients. J Clin Oncol. 2008;26(16):2755-2756.
    """

    # Task 29 ran the design §16 procedure on `ehac244` and `bands` stays null as
    # a checked result, not as an unsearched one: no node in the episode lists the
    # Khorana components (only `tbl_ehac244-T6`/`-T10` style tables for other
    # scores exist), and no node publishes a Khorana risk-category table. The
    # score is named twice in prose — `chk_072_06_e8525f19` ("VTE risk should be
    # individually determined and proposed scores such as the Khorana or the
    # COMPASS-CAT ... score may be useful") and `chk_072_07_856b54d0` ("... for
    # prevention of VTE in high-risk ambulatory patients receiving systemic cancer
    # therapy (Khorana score ≥ 2)") — and neither defines its components, so the
    # five items and the observed rates rest on the primary publication.
    #
    # `definition` names `chk_072_07_856b54d0` because that is the node that
    # states what the score is used for: it picks out the high-risk ambulatory
    # patients on systemic cancer therapy whose VTE the guideline is trying to
    # prevent. What it does not do is list the criteria, which is why the
    # criteria stay with `primary_publication`.
    guideline = Guideline(
        episode="ehac244",
        definition=(
            "chk_072_07_856b54d0 (the score's use in the guideline: it names the "
            "'high-risk ambulatory patients receiving systemic cancer therapy "
            "(Khorana score ≥ 2)' for whom primary VTE prevention is being "
            "weighed; no node lists the five components, so the criteria come "
            "from primary_publication)"
        ),
        recommendation=(
            "chk_072_06_e8525f19 ('For ambulatory patients, VTE risk should be "
            "individually determined and proposed scores such as the Khorana or "
            "the COMPASS-CAT ... score may be useful' — an endorsement with no "
            "class attached) and chk_072_07_856b54d0 ('...prevention of VTE in "
            "high-risk ambulatory patients receiving systemic cancer therapy "
            "(Khorana score ≥ 2). Over a follow-up period of 180 days, apixaban "
            "(2.5 mg twice a day) therapy resulted in a significantly lower rate "
            "of VTE, although the rate of major bleeding episodes was higher than "
            "with placebo.'). Neither node prints a class or level, and no "
            "recommendation table in the episode attaches one to this score. The "
            "2008 publication's own high tertile is ≥ 3; this ladder follows "
            "ESC's usage of ≥ 2 as high risk, which is what makes the band and "
            "the apixaban action agree at 2 points."
        ),
        # Corrected on the 2026-12-24 publication-rights pass: the score's own
        # derivation paper is Blood 2008, not the JCO article previously cited
        # there. Attribution has to name the right paper, because every permission
        # below that allows reuse is conditioned on citing the source.
        primary_publication=(
            "Khorana AA, Kuderer NM, Culakova E, Lyman GH, Francis CW. Development "
            "and validation of a predictive model for chemotherapy-associated "
            "thrombosis. Blood 2008;111(10):4902-4907. "
            "doi:10.1182/blood-2007-10-116327. PMID 18216292."
        ),
    )
    measures = (VTE_RISK_POINTS, ESTIMATED_VTE_RISK_2_5M)
    headline = "vte_risk_points"

    @property
    def name(self) -> str:
        return "khorana"

    @property
    def description(self) -> str:
        return (
            "Khorana Risk Score predicts the risk of cancer-associated "
            "venous thromboembolism (VTE). Score ranges from 0 to 6. "
            "Higher scores indicate higher VTE risk. "
            "Low risk: 0, Intermediate risk: 1, High risk: ≥2 — the boundary the "
            "2022 ESC Cardio-Oncology guidelines use, since they call 'Khorana "
            "score ≥ 2' the high-risk ambulatory cancer population and support "
            "apixaban thromboprophylaxis for it at that same threshold. The "
            "observed 2.5-month VTE rate for the score's own tertiles "
            "(0 / 1-2 / ≥3) is a published range (0.3-0.8 / 1.8-2.0 / 6.7-7.1%) "
            "and is reported in the audit payload."
        )

    def get_input_model(self) -> type[KhoranaInput]:
        return KhoranaInput

    def _compute(self, validated_input: KhoranaInput) -> Computation:
        """Compute the Khorana Risk Score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did:
        the same five item comparisons and the same sum. What leaves is the
        `CalculatorResult` construction and `_get_risk_level`, because the base
        owns the band triple, the crossed actions and the interpretation
        (design §10.1). The points total is an integer, so the base's round to
        this measure's precision 0 is a no-op and no value moves (design §6.3).
        """
        # Cancer site points
        if validated_input.cancer_type in VERY_HIGH_RISK_CANCERS:
            cancer_site_points = 2
        elif validated_input.cancer_type in HIGH_RISK_CANCERS:
            cancer_site_points = 1
        else:
            cancer_site_points = 0

        # Platelet count >= 350 ×10^9/L → 1 point
        platelet_points = 1 if validated_input.platelet_count_x10e9_per_l >= 350 else 0

        # Hemoglobin < 10 g/dL OR receiving ESA → 1 point
        hgb_esa_points = 1 if (
            validated_input.hemoglobin_g_dl < 10
            or validated_input.receiving_erythropoiesis_stimulating_agent
        ) else 0

        # Leukocyte count > 11 ×10^9/L → 1 point
        leukocyte_points = 1 if validated_input.leukocyte_count_x10e9_per_l > 11 else 0

        # BMI >= 35 kg/m² → 1 point
        bmi_points = 1 if validated_input.bmi_kg_m2 >= 35 else 0

        score = cancer_site_points + platelet_points + hgb_esa_points + leukocyte_points + bmi_points

        # The published rate range is looked up by the points total, not by the
        # band: the ranges are the primary publication's tertile measurements
        # (0 / 1-2 / ≥3) while the band ladder follows ESC's ≥ 2 boundary, so
        # keying by band would move an incidence figure whenever a floor moved.
        # The base resolves the band triple from the declared ladder (design §6.2);
        # this module holds no band logic of its own.
        return Computation(
            values={
                "vte_risk_points": float(score),
                "estimated_vte_risk_2.5m": None,
            },
            audit=KhoranaAudit(
                vte_risk_pct_range=VTE_PCT_RANGE_BY_POINTS[score],
            ),
        )
