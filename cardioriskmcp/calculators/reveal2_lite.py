"""REVEAL Lite 2 Risk Score calculator for Pulmonary Arterial Hypertension.

Simplified version of REVEAL 2.0 that uses 7 variables to predict risk in
patients with pulmonary arterial hypertension (PAH).

Guideline anchor: the 2022 ESC/ERS PAH guidelines, Sec 6.2.7 - "Other
risk-stratification tools have been developed from the US REVEAL, including the
REVEAL 2.0 risk score calculator, and an abridged version (REVEAL Lite 2)."
That is node `chk_054_02_9a23d970`, which the design §16 pass recorded as both the
definition and the recommendation node. No recommendation class is assigned to it.
No node in the loaded corpus prints the Lite 2 strata, so `guideline.bands` stays
null and the unverified range is disclosed on every call by a `guideline_gap`
warning.

One measure, declared exactly as Appendix A fixes it: `pah_mortality_points`,
unit points, direction higher_is_worse, horizon 1y (design §5.3 canonicalizes
the guideline's "12-month mortality" to `1y`), precision 0, ladder
`low`(<=5) / `intermediate`(6-7) / `high`(>=8). Both floors are whole numbers on
the integer grid the total moves on, so the deleted `_get_risk_level`'s
`<= 5 / <= 7 / else` is reproduced rung for rung (design §6.3).

The same measure key as `reveal2`, with a different ladder: Lite 2 is a
different instrument with different published cut-offs, and one band per measure
is the envelope's rule.

Reachable totals are 1 to 14. The six scored items contribute a raw sum in
[-5, 8] and the model offsets it by +6, so this calculator **cannot** produce the
negative totals design §19.2 asks about for REVEAL 2.0 - an earlier draft of that
section said "both", which summing the item contributions disproves.
"""

from typing import Annotated, Optional

from pydantic import Field, BeforeValidator, model_validator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
)
from cardioriskmcp.core.declaration import (
    Band,
    BandLadder,
    MeasureSpec,
)
from cardioriskmcp.core.envelope import Guideline, Warning


class Reveal2LiteInput(CalculatorInput):
    """Input model for REVEAL Lite 2 risk score calculator.

    Simplified version of REVEAL 2.0 that uses 7 variables to predict
    risk in patients with pulmonary arterial hypertension (PAH).
    """

    bnp_level: Optional[float] = Field(
        None, ge=0, le=5000,
        title="BNP level",
        description="BNP level in pg/mL. Optional; mutually exclusive with nt_probnp_level",
        json_schema_extra={"units": "pg/mL"},
    )
    nt_probnp_level: Optional[float] = Field(
        None, ge=0, le=50000,
        title="NT-proBNP level",
        description="NT-proBNP level in pg/mL. Optional; mutually exclusive with bnp_level",
        json_schema_extra={"units": "pg/mL"},
    )
    six_minute_walk_distance: int = Field(
        ..., ge=0, le=1000, title="6-minute walk distance", description="6-minute walk distance in meters",
        json_schema_extra={"units": "metres"},
    )
    nyha_class: int = Field(
        ..., ge=1, le=4, title="NYHA/WHO functional class", description="NYHA/WHO functional class (1-4)",
    )
    systolic_bp: int = Field(
        ..., ge=50, le=250, title="Systolic blood pressure", description="Systolic blood pressure in mmHg",
        json_schema_extra={"units": "mmHg"},
    )
    heart_rate: int = Field(
        ..., ge=30, le=200, title="Heart rate", description="Heart rate in beats per minute",
        json_schema_extra={"units": "beats/min"},
    )
    renal_insufficiency: bool = Field(
        ...,
        title="Renal insufficiency",
        description="eGFR < 60 mL/min/1.73m2 or clinical renal insufficiency",
    )

    @model_validator(mode="after")
    def check_bnp_ntprobnp_mutual_exclusivity(self) -> "Reveal2LiteInput":
        """Ensure at most one of bnp_level or nt_probnp_level is provided."""
        if self.bnp_level is not None and self.nt_probnp_level is not None:
            raise ValueError(
                "Only one of bnp_level or nt_probnp_level may be provided, not both"
            )
        return self


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# Appendix A: `low`/None · `intermediate`/6 · `high`/8, precision 0. The
# guideline's "low <= 5" survives as the inclusive floor of the next rung, 6,
# which is a reachable value on this measure's integer grid (design §6.3), and
# the deleted `_get_risk_level` tested `<= 5` then `<= 7`, so no floor needed
# restating. `actions` stays null for a sharper reason than absence of a node:
# the one threshold-attached action in the episode, `tbl_ehac237-T20`'s "REVEAL
# risk score >7" and ">10", is stated on the REVEAL 2.0 point scale, and Lite 2's
# six-item scale is a different set of numbers. Borrowing those cut-offs would
# attach a threshold to a measure it was never stated on (design §7).
PAH_MORTALITY_POINTS = MeasureSpec(
    key="pah_mortality_points",
    label="REVEAL Lite 2 PAH risk points",
    unit="points",
    direction="higher_is_worse",
    horizon="1y",
    outcome="all_cause_mortality",
    precision=0,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=6),
            Band(slug="high", at_least=8),
        ]
    ),
)

# The disclosure design §9.4 defers to §19.2, scoped to this instrument: what is
# unverified here is the strata themselves and the floor the +6 offset implies,
# not a negative total - Lite 2 cannot produce one (reachable range 1 to 14).
_PUBLISHED_RANGE_GAP = (
    "The published REVEAL Lite 2 score range is unverified. No node in the "
    "loaded 2022 ESC/ERS corpus prints the Lite 2 strata (low <=5 / "
    "intermediate 6-7 / high >=8); they are carried here from the calculator's "
    "own prose. The six items this module implements contribute a raw sum of "
    "-5 to 8 and the score offsets it by +6, so totals run 1 to 14 and the "
    "negative totals REVEAL 2.0 can produce cannot arise here; what stays "
    "unverified is whether the published tool starts where that offset puts "
    "it."
)


# ── Calculator ───────────────────────────────────────────────────────────────

class Reveal2LiteCalculator(BaseCalculator[Reveal2LiteInput]):
    """REVEAL Lite 2 risk score calculator for pulmonary arterial hypertension.

    Simplified version of REVEAL 2.0 using 7 variables. Score is computed
    as raw sum + 6, so the reachable range is 1 to 14 and no total is negative.
    Higher scores indicate higher risk.

    Risk strata:
        - Low: <= 5
        - Intermediate: 6-7
        - High: >= 8

    Reference: Benza RL, Kanwar MK, Raina A, et al. Development and validation of
    an abridged version of the REVEAL 2.0 risk score calculator, REVEAL Lite 2, for
    use in patients with pulmonary arterial hypertension. Chest 2021;159(1):337-346.
    PMID 32882243.
    """

    # Task 29 ran the design §16 procedure over `ehac237`. The node that names the
    # tool is `chk_054_02_9a23d970` (Sec 6.2.7): "Other risk-stratification tools
    # have been developed from the US REVEAL, including the REVEAL 2.0 risk score
    # calculator, and an abridged version (REVEAL Lite 2)"; `chk_054_05_bd5610e8`
    # adds its limitation — "REVEAL Lite 2 provides accurate prediction when one
    # key variable (WHO-FC, 6MWD, or BNP/NT-proBNP) is unavailable, but is no
    # longer accurate when two of these variables are missing". Both are prose with
    # no class. `bands` stays null as a checked result: no node prints the <=5 / 6-7
    # / >=8 categories. `actions` stays null for a sharper reason than absence — the
    # one threshold-attached action in the episode, `tbl_ehac237-T20`'s "REVEAL risk
    # score >7" and ">10", is stated on the REVEAL 2.0 point scale, and Lite 2's
    # six-item scale is a different set of numbers. Borrowing those cut-offs would
    # attach a threshold to a measure it was never stated on.
    guideline = Guideline(
        episode="ehac237",
        definition="chk_054_02_9a23d970",
        recommendation=(
            "chk_054_02_9a23d970 (ehac237 Sec 6.2.7 names REVEAL Lite 2 as the "
            "abridged version) and chk_054_05_bd5610e8 (its reported accuracy), both "
            "ungraded prose. Table 20's '>7' / '>10' numbers say only 'REVEAL risk "
            "score' and must not be read as Lite 2 thresholds; this module's 6 / 8 "
            "split comes from the tool's own publication."
        ),
        # The pre-migration docstring carried this citation with the title missing;
        # the full record was resolved on 2026-12-24.
        primary_publication=(
            "Benza RL, Kanwar MK, Raina A, et al. Development and validation of an "
            "abridged version of the REVEAL 2.0 risk score calculator, REVEAL Lite 2, "
            "for use in patients with pulmonary arterial hypertension. Chest "
            "2021;159(1):337-346. doi:10.1016/j.chest.2020.08.2069. PMID 32882243."
        ),
    )
    measures = (PAH_MORTALITY_POINTS,)
    headline = "pah_mortality_points"

    @property
    def name(self) -> str:
        return "reveal2_lite"

    @property
    def description(self) -> str:
        return (
            "REVEAL Lite 2 Risk Score predicts mortality risk in patients with "
            "pulmonary arterial hypertension (PAH) using 7 variables. "
            "Score = raw sum + 6, so its items yield a reachable range of 1 to "
            "14. Low risk: <=5, Intermediate: 6-7, High: >=8."
        )

    def get_input_model(self) -> type[Reveal2LiteInput]:
        return Reveal2LiteInput

    def _compute(self, validated_input: Reveal2LiteInput) -> Computation:
        """Compute the REVEAL Lite 2 score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same item order, the same comparisons, the same `raw_score = 0.0`
        accumulator and the same `+ 6` offset. What leaves is the
        `CalculatorResult` construction and `_get_risk_level`, because the base
        bands the value from the declared ladder (design §10.1). The total is a
        whole number, so the base's round to this measure's precision 0 is a
        no-op and no band moves (design §6.3.1).
        """
        raw_score = 0.0

        # BNP or NT-proBNP (NT-proBNP takes precedence if provided)
        if validated_input.nt_probnp_level is not None:
            ntn = validated_input.nt_probnp_level
            if ntn < 300:
                raw_score -= 2
            elif ntn >= 1100:
                raw_score += 2
            # else: 300-1099 = 0
        elif validated_input.bnp_level is not None:
            bnp = validated_input.bnp_level
            if bnp < 50:
                raw_score -= 2
            elif bnp >= 800:
                raw_score += 2
            elif bnp >= 200:
                raw_score += 1
            # else: 50-199 = 0

        # 6-minute walk distance
        walk = validated_input.six_minute_walk_distance
        if walk >= 440:
            raw_score -= 2
        elif walk >= 320:
            raw_score -= 1
        elif walk < 165:
            raw_score += 1
        # else: 165-319 = 0

        # NYHA functional class
        nyha = validated_input.nyha_class
        if nyha == 1:
            raw_score -= 1
        elif nyha == 3:
            raw_score += 1
        elif nyha == 4:
            raw_score += 2
        # else: class 2 = 0

        # Systolic BP < 110
        if validated_input.systolic_bp < 110:
            raw_score += 1

        # Heart rate > 96
        if validated_input.heart_rate > 96:
            raw_score += 1

        # Renal insufficiency
        if validated_input.renal_insufficiency:
            raw_score += 1

        # Final score = raw sum + 6
        score = raw_score + 6

        return Computation(
            values={"pah_mortality_points": score},
            warnings=[Warning(code="guideline_gap", message=_PUBLISHED_RANGE_GAP)],
        )
