"""REVEAL 2.0 Registry Risk Score calculator for Pulmonary Arterial Hypertension.

Predicts 12-month survival in patients with recently diagnosed (<3 months ago)
WHO Group 1 pulmonary arterial hypertension (PAH).

Guideline anchor: the 2022 ESC/ERS PAH guidelines, Sec 6.2.7 - "Other
risk-stratification tools have been developed from the US REVEAL, including the
REVEAL 2.0 risk score calculator, and an abridged version (REVEAL Lite 2)."
That is node `chk_054_02_9a23d970`, which the design §16 pass recorded as both the
definition and the recommendation node. No recommendation class is assigned to it.
No node in the loaded corpus prints the REVEAL 2.0 strata or the 12-month mortality
rates quoted for them, so `guideline.bands` stays null and the unverified range is
disclosed on every call by a `guideline_gap` warning rather than quietly carried by
the module's prose. The one REVEAL threshold the corpus does print is a transplant
cut-off, `tbl_ehac237-T20`'s ">7" and ">10", and those are declared as actions on
the measure.

One measure, declared exactly as Appendix A fixes it: `pah_mortality_points`,
unit points, direction higher_is_worse, horizon 1y (design §5.3 canonicalizes
the guideline's "12-month mortality" to `1y`), precision 0, ladder
`low`(<=6) / `intermediate`(7-8) / `high`(>=9). Both floors are whole numbers on
the integer grid the total moves on, so the deleted `_get_risk_level`'s
`<= 6 / <= 8 / else` is reproduced rung for rung (design §6.3).

Reachable totals are -6 to 17, not the "-6 to +23" this module's docstring used
to claim: the item set implemented here cannot reach 23, and the floor comes
from the subtracting items (6MWD >= 440 and BNP < 50 / NT-proBNP < 300 at -2
each, NYHA I and PVR < 5 at -1 each). Negative totals are reported unclamped and
banded `low` - the ladder's bottom rung has no lower bound - because design
§19.2 defers the reject-versus-disclose decision to a source check of the
published REVEAL range. That check is what the standing `guideline_gap` records.
"""

from typing import Annotated, Any, Literal, Optional

from pydantic import Field, BeforeValidator, model_validator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import (
    Band,
    BandLadder,
    MeasureSpec,
)
from cardioriskmcp.core.envelope import Action, Guideline, Warning


def _normalize_who_subgroup(v: Any) -> str:
    """Normalize WHO Group 1 subgroup field: case-insensitive."""
    if isinstance(v, str):
        lower = v.strip().lower()
        valid = ("other", "ipah", "ctd", "familial", "heritable", "portopulmonary")
        if lower in valid:
            return lower
    raise ValueError(
        "Invalid WHO subgroup. Must be one of: other, ipah, ctd, familial, heritable, portopulmonary"
    )


class Reveal2Input(CalculatorInput):
    """Input model for REVEAL 2.0 risk score calculator.

    Predicts 12-month survival in patients with recently diagnosed
    (<3 months ago) WHO Group 1 pulmonary arterial hypertension (PAH).
    """

    who_group1_subgroup: Annotated[
        Literal["other", "ipah", "ctd", "familial", "heritable", "portopulmonary"],
        BeforeValidator(_normalize_who_subgroup),
    ] = Field(
        ...,
        title="WHO Group 1 PAH subgroup",
        description=(
            "WHO Group 1 PAH subgroup. 'other' or 'ipah' = idiopathic/drug-toxin/CHD/HIV (0 pts), "
            "'ctd' = connective tissue disease (+1), 'familial' or 'heritable' (+2), "
            "'portopulmonary' (+3). Accepts values case-insensitively."
        ),
    )
    age: int = Field(..., ge=18, le=120, title="Patient age", description="Patient age in years", json_schema_extra={"units": "years"})
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
    renal_insufficiency: bool = Field(
        ...,
        title="Renal insufficiency",
        description="eGFR < 60 mL/min/1.73m2 or clinical renal insufficiency",
    )
    nyha_class: int = Field(
        ..., ge=1, le=4, title="NYHA/WHO functional class", description="NYHA/WHO functional class (1-4)"
    )
    systolic_bp: int = Field(
        ..., ge=50, le=250, title="Systolic blood pressure", description="Systolic blood pressure in mmHg",
        json_schema_extra={"units": "mmHg"},
    )
    heart_rate: int = Field(
        ..., ge=30, le=200, title="Heart rate", description="Heart rate in beats per minute",
        json_schema_extra={"units": "beats/min"},
    )
    hospitalization_in_6mo: bool = Field(
        ...,
        title="All-cause hospitalization within the last 6 months",
        description="Any all-cause hospitalization within the last 6 months",
    )
    six_minute_walk_distance: int = Field(
        ..., ge=0, le=1000, title="6-minute walk distance", description="6-minute walk distance in meters",
        json_schema_extra={"units": "metres"},
    )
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
    pericardial_effusion: bool = Field(
        ...,
        title="Pericardial effusion",
        description="Presence of pericardial effusion on echocardiogram",
    )
    dlco_predicted: float = Field(
        ..., ge=0, le=100,
        title="DLCO percent predicted",
        description="DLCO percent predicted on pulmonary function test",
        json_schema_extra={"units": "percent"},
    )
    mrap_gt_20: bool = Field(
        ...,
        title="Mean right atrial pressure greater than 20 mmHg",
        description="Mean right atrial pressure > 20 mmHg on RHC within 1 year",
    )
    pvr_lt_5: bool = Field(
        ...,
        title="Pulmonary vascular resistance less than 5 Wood units",
        description="Pulmonary vascular resistance < 5 Wood units on RHC",
    )

    @model_validator(mode="after")
    def check_bnp_ntprobnp_mutual_exclusivity(self) -> "Reveal2Input":
        """Ensure at most one of bnp_level or nt_probnp_level is provided."""
        if self.bnp_level is not None and self.nt_probnp_level is not None:
            raise ValueError(
                "Only one of bnp_level or nt_probnp_level may be provided, not both"
            )
        return self


# ── Measure declaration (design §6, §10.2) ───────────────────────────────────

# Appendix A: `low`/None · `intermediate`/7 · `high`/9, precision 0. The
# guideline's "low <= 6" survives as the inclusive floor of the next rung, 7,
# which is a reachable value on this measure's integer grid (design §6.3), and
# the deleted `_get_risk_level` tested `<= 6` then `<= 8`, so no floor needed
# restating. Actions come from `tbl_ehac237-T20` ("Criteria for lung
# transplantation and listing in patients with pulmonary arterial hypertension"),
# the only node in the corpus that attaches a clinical action to a REVEAL score
# threshold; its ">7" and ">10" are transplant referral and listing, not this
# ladder's band floors.
PAH_MORTALITY_POINTS = MeasureSpec(
    key="pah_mortality_points",
    label="REVEAL 2.0 PAH risk points",
    unit="points",
    direction="higher_is_worse",
    horizon="1y",
    outcome="all_cause_mortality",
    precision=0,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=7),
            Band(slug="high", at_least=9),
        ]
    ),
    # Task 29 action pass. `tbl_ehac237-T20` ("Criteria for lung transplantation
    # and listing in patients with pulmonary arterial hypertension") is the only
    # node in the corpus that attaches a clinical action to a REVEAL score
    # threshold: Referral — "ESC/ERS intermediate-high or high risk or REVEAL risk
    # score >7 on appropriate PAH medication"; Listing — "ESC/ERS high risk or
    # REVEAL risk score >10 on appropriate PAH medication, usually including i.v.
    # or s.c. prostacyclin analogues". Both are strict, so on this integer grid
    # `>7` is `at_least=8` and `>10` is `at_least=11` (design §6.3). Note that
    # these are transplant thresholds, not this ladder's band floors: the 7 / 9
    # category boundaries are printed by no node in the corpus.
    #
    # "REVEAL risk score >7 / >10" is read as **points**, not as per-cent
    # probability. The corpus never says which, so this is a stated reading and not
    # a quote: the measure these actions sit on is an integer point total, and the
    # strata published with it (`primary_publication`; the `BandLadder` above) are
    # low <= 6, intermediate 7-8, high >= 9 points. A probability reading would put
    # the referral threshold at 7%, inside the low band's <2.6%-to-6.2% range, which
    # is how the same paper states its own categories - so points is the only
    # coherent unit here, and the 12-month mortality rates stay in `audit`, where a
    # percentage cannot be confused with a score.
    actions=[
        Action(
            at_least=8,
            action="referral for lung transplantation",
            source="tbl_ehac237-T20",
        ),
        Action(
            at_least=11,
            action="listing for lung transplantation",
            source="tbl_ehac237-T20",
        ),
    ],
)

# The disclosure design §9.4 defers to §19.2: the published REVEAL 2.0 range has
# never been checked against a source, so the calculator cannot know whether a
# total below 0 is a low-risk patient or an out-of-domain number. It is a
# property of the declaration rather than of the call, so the warning is standing
# and every call carries it.
_PUBLISHED_RANGE_GAP = (
    "The published REVEAL 2.0 score range is unverified. No node in the loaded "
    "2022 ESC/ERS corpus prints the REVEAL 2.0 strata or the 12-month mortality "
    "rates quoted for them (<2.6% / 6.2-7.0% / >10.7%); they are carried here "
    "from the calculator's own prose. The items this module implements yield "
    "totals from -6 to 17, and whether a total below 0 is inside the published "
    "REVEAL range is an open source check against the REVEAL publications, so a "
    "negative total is reported unclamped and banded 'low' rather than rejected."
)


# ── Calculator ───────────────────────────────────────────────────────────────

class Reveal2Calculator(BaseCalculator[Reveal2Input]):
    """REVEAL 2.0 risk score calculator for pulmonary arterial hypertension.

    Predicts 12-month survival in patients with recently diagnosed
    (<3 months ago) WHO Group 1 pulmonary arterial hypertension (PAH). The
    items implemented here sum to a reachable range of -6 to +17; an earlier
    docstring claimed up to +23, which this item set cannot produce. Higher
    scores indicate higher mortality risk.

    Risk strata (12-month mortality):
        - Low: <= 6 (<2.6%)
        - Intermediate: 7-8 (6.2-7.0%)
        - High: >= 9 (>10.7%)

    Those mortality rates are unverified against a source node, which is why
    every call carries a `guideline_gap` warning; see `_PUBLISHED_RANGE_GAP`.
    """

    # Task 29 ran the design §16 procedure over `ehac237`. The node that names the
    # calculator is `chk_054_02_9a23d970` (Sec 6.2.7): "Other risk-stratification
    # tools have been developed from the US REVEAL, including the REVEAL 2.0 risk
    # score calculator, and an abridged version (REVEAL Lite 2)" — prose with no
    # class, so it is both the definition node and the recommendation node.
    # `bands` stays null as a checked result: no node in the corpus prints the
    # <=6 / 7-8 / >=9 categories, and the only REVEAL thresholds the episode does
    # print are the transplant cut-offs in `tbl_ehac237-T20` (>7 and >10), which
    # are actions rather than band floors. Those are declared on the measure.
    guideline = Guideline(
        episode="ehac237",
        definition="chk_054_02_9a23d970",
        recommendation=(
            "chk_054_02_9a23d970 (ehac237 Sec 6.2.7 names the REVEAL 2.0 risk score "
            "calculator and its abridged version, ungraded) and tbl_ehac237-T20, "
            "which prints the instrument with two numeric act thresholds - 'REVEAL "
            "risk score >7' for referral and 'REVEAL risk score >10' for listing. "
            "Table 20 has no class or level columns, and the 7 / 9 category "
            "boundaries this module bands on are the score's own published "
            "categories, not ESC text."
        ),
        # The strata and the <2.6% / 6.2-7.0% / >10.7% rates this module carries
        # are the calculator's own, not the corpus's (see `_PUBLISHED_RANGE_GAP`),
        # so the publication behind them is declared rather than left implicit.
        primary_publication=(
            "Benza RL, et al. Predicting survival in patients with pulmonary "
            "arterial hypertension: the REVEAL risk score calculator 2.0. "
            "Chest 2019;156(2):323-337. PMID 30772387."
        ),
    )
    measures = (PAH_MORTALITY_POINTS,)
    headline = "pah_mortality_points"

    @property
    def name(self) -> str:
        return "reveal2"

    @property
    def description(self) -> str:
        return (
            "REVEAL 2.0 Registry Risk Score predicts 12-month survival in patients "
            "with recently diagnosed (<3 months) WHO Group 1 pulmonary arterial "
            "hypertension (PAH). Its items sum to a reachable range of -6 to +17. "
            "Low risk: <=6 (<2.6% mortality), Intermediate: 7-8 (6.2-7.0%), "
            "High: >=9 (>10.7%)."
        )

    def get_input_model(self) -> type[Reveal2Input]:
        return Reveal2Input

    def _compute(self, validated_input: Reveal2Input) -> Computation:
        """Compute the REVEAL 2.0 score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same item order, the same comparisons, the same `score = 0.0` accumulator
        and the same `-= 2` paths. What leaves is the `CalculatorResult`
        construction and `_get_risk_level`, because the base bands the value from
        the declared ladder (design §10.1). The total is a whole number, so the
        base's round to this measure's precision 0 is a no-op and no band moves
        (design §6.3.1).
        """
        score = 0.0

        # WHO Group 1 subgroup
        subgroup = validated_input.who_group1_subgroup
        if subgroup == "portopulmonary":
            score += 3
        elif subgroup in ("familial", "heritable"):
            score += 2
        elif subgroup == "ctd":
            score += 1
        # else: other/ipah = 0

        # Male AND age > 60
        if validated_input.sex == "male" and validated_input.age > 60:
            score += 2

        # Renal insufficiency
        if validated_input.renal_insufficiency:
            score += 1

        # NYHA functional class
        nyha = validated_input.nyha_class
        if nyha == 1:
            score -= 1
        elif nyha == 3:
            score += 1
        elif nyha == 4:
            score += 2
        # else: class 2 = 0

        # Systolic BP < 110
        if validated_input.systolic_bp < 110:
            score += 1

        # Heart rate > 96
        if validated_input.heart_rate > 96:
            score += 1

        # Hospitalization in last 6 months
        if validated_input.hospitalization_in_6mo:
            score += 1

        # 6-minute walk distance
        walk = validated_input.six_minute_walk_distance
        if walk >= 440:
            score -= 2
        elif walk >= 320:
            score -= 1
        elif walk < 165:
            score += 1
        # else: 165-319 = 0

        # BNP or NT-proBNP (NT-proBNP takes precedence if provided)
        if validated_input.nt_probnp_level is not None:
            ntn = validated_input.nt_probnp_level
            if ntn < 300:
                score -= 2
            elif ntn >= 1100:
                score += 2
            # else: 300-1099 = 0
        elif validated_input.bnp_level is not None:
            bnp = validated_input.bnp_level
            if bnp < 50:
                score -= 2
            elif bnp >= 800:
                score += 2
            elif bnp >= 200:
                score += 1
            # else: 50-199 = 0

        # Pericardial effusion
        if validated_input.pericardial_effusion:
            score += 1

        # DLCO < 40% predicted
        if validated_input.dlco_predicted < 40:
            score += 1

        # mRAP > 20 mmHg
        if validated_input.mrap_gt_20:
            score += 1

        # PVR < 5 Wood units
        if validated_input.pvr_lt_5:
            score -= 1

        return Computation(
            values={"pah_mortality_points": score},
            warnings=[Warning(code="guideline_gap", message=_PUBLISHED_RANGE_GAP)],
        )
