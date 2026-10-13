"""Khorana Risk Score for Venous Thromboembolism in Cancer Patients.

Predicts the risk of cancer-associated venous thromboembolism (VTE) in
ambulatory patients receiving chemotherapy. Five items, 0-6 points.

Source of the criteria and the point rule:
    Khorana AA, et al. J Clin Oncol. 2008;26(16):2755-2756, as quoted below.
    The 2022 ESC Cardio-Oncology guidelines (episode `ehac244`) mention the
    score among proposed VTE risk models in ambulatory cancer patients but
    assign it no recommendation class, and no node in the loaded corpus prints
    a Khorana risk-category table. The band source is therefore unconfirmed
    pending the design §16 pass, and `guideline.definition` / `guideline.bands`
    stay null rather than citing a node nobody has read.

The one guideline anchor this score does have is an action, not a category:
chunk `chk_072_07_856b54d0` supports apixaban thromboprophylaxis at **Khorana
>= 2**. That threshold sits inside the `intermediate` rung (1-2), which is why
it is declared as an `Action` on its own ladder rather than folded into the
bands (design §7). A score of 2 is `intermediate` **and** carries the action.

Two measures, and only one of them is a number this model can produce:

- `vte_risk_points` - the points total, banded `low`(0) / `intermediate`(1-2) /
  `high`(>=3) on the integer grid.
- `estimated_vte_risk_2.5m` - always null. The published 2.5-month VTE rates
  are observed **ranges** per risk group (0.3-0.8% / 1.8-2.0% / 6.7-7.1%), not
  point estimates, and no source in the corpus prints a point. Putting a number
  in `value` would mean inventing one, and the tempting candidate - the lower
  bound of the range - is what design §5.4 forbids. The range the guideline
  literature does print stays in `KhoranaAudit.vte_risk_pct_range`, the same
  treatment the PAH mortality measures get.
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
from cardioriskmcp.core.resolution import resolve_band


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
# group, keyed by this calculator's band slug. Ranges, not points, which is why
# they live in the audit payload beside the null `estimated_vte_risk_2.5m`
# measure rather than in its `value` (design §5.4).
VTE_PCT_RANGE_BY_BAND: dict[str, str] = {
    "low": "0.3-0.8",
    "intermediate": "1.8-2.0",
    "high": "6.7-7.1",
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
    """The published incidence range that belongs to this patient's risk group.

    The 2.5-month VTE rate is an interval in the source, so it cannot be a
    measure `value` (design §5.4); it is carried here as the string the
    literature prints, next to the null measure it qualifies. ADR-0002 keeps
    `audit` for what is neither a number to band nor a disclosure.
    """

    # `Field(description=...)`, not a bare string literal above the annotation:
    # a second expression statement after the class docstring is evaluated and
    # discarded, so the description would never reach `model_json_schema()`.
    vte_risk_pct_range: str = Field(
        description="Observed 2.5-month VTE rate range for the band this patient scored into."
    )


# ── Measure declarations (design §6, §7, §10.2) ──────────────────────────────

# Appendix A: `low`/None · `intermediate`/1 · `high`/3, precision 0. The floors
# are on the integer grid the points total actually moves on, so they are
# reachable values (design §6.3). This reproduces the deleted `_get_risk_level`
# exactly: `score == 0` was low, `score <= 2` intermediate, otherwise high, so
# 1 and 2 stay `intermediate` and 3 stays `high` with no floor moved.
#
# The action is a second, independent ladder. `chk_072_07_856b54d0` supports
# apixaban thromboprophylaxis at Khorana >= 2, and 2 is still `intermediate` in
# the band ladder, so banding alone would hide the one guideline recommendation
# this score carries (design §7).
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
            Band(slug="high", at_least=3),
        ]
    ),
    actions=[
        Action(
            at_least=2,
            action="consider thromboprophylaxis with apixaban 2.5 mg twice daily",
            source="chk_072_07_856b54d0",
        )
    ],
)

# The 2.5-month incidence the risk groups are associated with. Declared so the
# concept stays visible in `scores[]` with its own horizon, but never valued:
# the source prints an observed range per group (0.3-0.8 / 1.8-2.0 / 6.7-7.1)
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

    Risk Groups (observed 2.5-month VTE rate per group):
        - Low: Score 0 (0.3-0.8%)
        - Intermediate: Score 1-2 (1.8-2.0%)
        - High: Score >=3 (6.7-7.1%)

    The rates are ranges in the source, so they are reported in the audit
    payload rather than as a measure value; see `ESTIMATED_VTE_RISK_2_5M`.

    Reference: Khorana AA, et al. Development of a predictive model for thrombosis
    in cancer patients. J Clin Oncol. 2008;26(16):2755-2756.
    """

    # Task 29 ran the design §16 procedure on `ehac244` and both fields stay null
    # as a checked result, not as an unsearched one: no node in the episode lists
    # the Khorana components (only `tbl_ehac244-T6`/`-T10` style tables for other
    # scores exist), and no node publishes the 0 / 1-2 / >=3 risk groups. The
    # score is named twice in prose — `chk_072_06_e8525f19` ("VTE risk should be
    # individually determined and proposed scores such as the Khorana or the
    # COMPASS-CAT ... score may be useful") and `chk_072_07_856b54d0` ("... for
    # prevention of VTE in high-risk ambulatory patients receiving systemic cancer
    # therapy (Khorana score >= 2)") — and neither defines it. The ladders and the
    # observed rates therefore rest on the primary publication, and
    # `recommendation` is the one confirmed anchor in the episode.
    guideline = Guideline(
        episode="ehac244",
        recommendation=(
            "chk_072_07_856b54d0 (apixaban thromboprophylaxis supported at "
            "Khorana >= 2; no recommendation class assigned to the score itself)"
        ),
        primary_publication=(
            "Khorana AA, et al. Development of a predictive model for "
            "thrombosis in cancer patients. J Clin Oncol 2008;26(16):2755-6."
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
            "Low risk: 0, Intermediate risk: 1-2, High risk: >=3. "
            "The 2022 ESC Cardio-Oncology guidelines support apixaban "
            "thromboprophylaxis at a score of 2 or more, which sits inside the "
            "intermediate band, so the action is reported separately from the "
            "band. The observed 2.5-month VTE rate for the resulting risk group "
            "is a published range (0.3-0.8 / 1.8-2.0 / 6.7-7.1%) and is "
            "reported in the audit payload."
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

        # The band slug is needed here only to pick the published rate range that
        # belongs to it. It comes from the core resolver applied to the declared
        # ladder, so deleting `_get_risk_level` leaves no second copy of the band
        # edges in this module (design §6.2).
        band, _, _ = resolve_band(float(score), VTE_RISK_POINTS.bands)

        return Computation(
            values={
                "vte_risk_points": float(score),
                "estimated_vte_risk_2.5m": None,
            },
            audit=KhoranaAudit(
                vte_risk_pct_range=VTE_PCT_RANGE_BY_BAND[band],
            ),
        )
