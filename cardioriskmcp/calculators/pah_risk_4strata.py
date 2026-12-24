"""COMPERA 2.0 simplified four-strata risk model for pulmonary arterial hypertension (PAH).

Estimates 1-year mortality in PAH, subdividing intermediate risk into
intermediate-low and intermediate-high. The 2022 ESC/ERS guidelines recommend
it as the basic risk-stratification tool **at follow-up** on PAH-targeted
therapy (three variables only); the three-strata model (Table 16) is retained
for the comprehensive assessment at diagnosis.

Source of the variable table and all cut-offs:
    2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary
    hypertension, Table 18 - "Variables used to calculate the simplified
    four-strata risk-assessment tool" (corpus node `tbl_ehac237-T18`).

Derivation of the model and its refined cut-offs:
    Hoeper MM et al. COMPERA 2.0: a refined four-stratum risk assessment model
    for pulmonary arterial hypertension. Eur Respir J 2022;60(1):2102311.
    PMID 34737226, PMC9260123.

External validation:
    Boucly A et al. External validation of a refined four-stratum risk
    assessment score from the French pulmonary hypertension registry.
    Eur Respir J 2022;59(6):2102419. PMID 34737227, PMC9245192.

Guideline context (2022 ESC/ERS, Sec 6.2.7):
    "At follow-up, the four-strata model (T18) is recommended as a basic
    risk-stratification tool, but additional variables should be considered as
    needed, especially right heart imaging and haemodynamics."

This module is deliberately self-contained: its cut-offs, graders and numeric
helpers live here rather than in a module shared with `pah_risk_3strata`, so
that reading one calculator is enough to audit it (ADR-0003, the design record kept in
git history at tag v0.3.0).

Three implementation decisions worth knowing:

1. WHO-FC III is worth 3 points, never 2. Table 18 leaves the intermediate-low
   cell for WHO-FC empty ("WHO-FC I and II are assigned 1 point as both are
   associated with good long-term survival"), so functional class can only
   contribute 1, 3 or 4 points.
2. The mean is rounded to the **nearest** integer, not up. Table 18's footnote
   says "rounding to the next integer", which reads like a ceiling, but the
   published bands require nearest-integer rounding: COMPERA 2.0 defines
   1=low, 2=intermediate-low, 3=intermediate-high, 4=high, and the FPHR
   validation states "an average score of <1.5 classified a patient as low
   risk, a score of 1.5-2.49 was intermediate-low risk, 2.5-3.49 was
   intermediate-high risk and >=3.5 was classified as high risk", with the
   average "rounded to the nearest integer".
3. Table 18 prints the biomarker columns as "50-199" / "200-800" and
   "300-649" / "650-1100", leaving (199, 200) and (649, 650) unclassified. The
   bands below close those gaps half-open: the printed intermediate-low upper
   bound is exclusive, the printed intermediate-high lower bound inclusive.
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Sequence

from pydantic import BaseModel, Field, model_validator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
)
from cardioriskmcp.core.declaration import (
    # Aliased: this module's own `Band` is a Table 18 value interval that awards
    # points, not a rung of a published ladder. The two live side by side here
    # because Table 18 needs both shapes.
    Band as BandRung,
    BandLadder,
    MeasureSpec,
    NOT_APPLICABLE,
)
from cardioriskmcp.core.envelope import Action, Guideline, Warning
from cardioriskmcp.core.resolution import resolve_band


# ── Tables and constants ─────────────────────────────────────────────────────

# Canonical variable keys, in Table 18 order. Used as keys of
# PahRisk4StrataAudit.variable_grades, and deliberately identical to the
# matching keys of PahRisk3StrataAudit.variable_grades.
VARIABLE_KEYS: tuple[str, ...] = (
    "who_functional_class",
    "six_minute_walk_distance",
    "biomarkers",
)

# Table 18, WHO-FC row: "I or II" under low risk (1 point), "-" under
# intermediate-low, "III" under intermediate-high, "IV" under high risk.
# There is therefore no functional class worth 2 points.
WHO_FUNCTIONAL_CLASS_POINTS: dict[int, int] = {1: 1, 2: 1, 3: 3, 4: 4}

# Observed 1-year mortality per stratum, as quoted by the 2022 ESC/ERS
# guidelines (Sec 6.2.7): "The observed 1-year mortality rates in the four risk
# strata were 0-3%, 2-7%, 9-19%, and >20%, respectively."
MORTALITY_BY_LEVEL: dict[str, str] = {
    "low": "0-3",
    "intermediate_low": "2-7",
    "intermediate_high": "9-19",
    "high": ">20",
}

# The same four ranges as bounds, a `None` upper bound being the source's own
# ">20". Kept next to the strings so the two cannot drift apart, and used to find
# which published ranges overlap: 0-3 and 2-7 do, so a patient's mortality range
# cannot tell those two strata apart. That is a gap in the source, not in the
# arithmetic, and it is disclosed as one.
MORTALITY_RANGE_PCT: dict[str, tuple[float, Optional[float]]] = {
    "low": (0.0, 3.0),
    "intermediate_low": (2.0, 7.0),
    "intermediate_high": (9.0, 19.0),
    "high": (20.0, None),
}


def _overlapping_mortality_levels(level: str) -> list[str]:
    """Other strata whose published mortality range overlaps `level`'s.

    Computed from `MORTALITY_RANGE_PCT` rather than hard-coded, so the warning
    cannot outlive the overlap it describes. Today only low (0-3) and
    intermediate_low (2-7) overlap.
    """
    lower, upper = MORTALITY_RANGE_PCT[level]
    upper_bound = float("inf") if upper is None else upper
    overlaps: list[str] = []
    for other, (other_lower, other_upper) in MORTALITY_RANGE_PCT.items():
        if other == level:
            continue
        other_upper_bound = float("inf") if other_upper is None else other_upper
        if lower <= other_upper_bound and other_lower <= upper_bound:
            overlaps.append(other)
    return overlaps


# The model was derived and validated with all three variables available.
REQUIRED_VARIABLE_COUNT = 3

# The NT-proBNP intermediate-low / intermediate-high boundary in Table 18 was
# not adopted from REVEAL (unlike the 6MWD and BNP cut-offs): COMPERA 2.0
# derived it inside its own database as the 50 ng/L step between 300 and
# 1100 ng/L with the lowest log-rank p-value (p=0.091 at 650 ng/L). It is the
# least externally robust cut-off in the table, so values within one step of it
# (inclusive) are flagged.
NT_PROBNP_DATA_DERIVED_CUTOFF_NG_L = 650.0
NT_PROBNP_BOUNDARY_WINDOW_NG_L = 50.0


# ── Band tables (Table 18 cut-offs) ──────────────────────────────────────────
#
# Boundary convention, taken from the wording of Table 18 and identical to the
# one used by Table 16: where the guideline writes ">X" for the better stratum
# and "X-Y" for the next one, the boundary value belongs to the WORSE stratum.
# Hence the lower bound of a ">X" band is exclusive and the bounds of the
# following "X-Y" band are inclusive.

@dataclass(frozen=True)
class Band:
    """One column of Table 18: the values of one variable that earn `points`.

    Attributes:
        points: point value awarded when a value falls in this band.
        lower: lower bound, None means unbounded below.
        upper: upper bound, None means unbounded above.
        lower_inclusive: whether `lower` itself belongs to this band.
        upper_inclusive: whether `upper` itself belongs to this band.
    """

    points: int
    lower: Optional[float] = None
    upper: Optional[float] = None
    lower_inclusive: bool = False
    upper_inclusive: bool = False

    def contains(self, value: float) -> bool:
        """Return True when `value` lies inside this band."""
        if self.lower is not None:
            if value < self.lower or (value == self.lower and not self.lower_inclusive):
                return False
        if self.upper is not None:
            if value > self.upper or (value == self.upper and not self.upper_inclusive):
                return False
        return True


_SIX_MINUTE_WALK_BANDS: tuple[Band, ...] = (
    Band(points=1, lower=440.0),                                    # >440 m
    Band(points=2, lower=320.0, upper=440.0, lower_inclusive=True, upper_inclusive=True),  # 320-440 m
    Band(points=3, lower=165.0, upper=320.0, lower_inclusive=True), # 165-319 m
    Band(points=4, upper=165.0),                                    # <165 m
)

_BNP_BANDS: tuple[Band, ...] = (
    Band(points=1, upper=50.0),                                     # <50 ng/L
    Band(points=2, lower=50.0, upper=200.0, lower_inclusive=True),  # 50-199
    Band(points=3, lower=200.0, upper=800.0, lower_inclusive=True, upper_inclusive=True),  # 200-800
    Band(points=4, lower=800.0),                                    # >800 ng/L
)

_NT_PROBNP_BANDS: tuple[Band, ...] = (
    Band(points=1, upper=300.0),                                     # <300 ng/L
    Band(points=2, lower=300.0, upper=650.0, lower_inclusive=True),  # 300-649
    Band(points=3, lower=650.0, upper=1100.0, lower_inclusive=True, upper_inclusive=True),  # 650-1100
    Band(points=4, lower=1100.0),                                    # >1100 ng/L
)


def _grade_by_bands(value: float, bands: Sequence[Band], *, field: str) -> int:
    """Return the point value of the first band containing `value`.

    `field` names the input field, for error text only. Bands are evaluated in
    the given order, so an overlap resolves to the first band listed. A value
    matching no band raises ValueError: that would mean a gap in the table, i.e.
    a bug here rather than a gap in the guideline.
    """
    for band in bands:
        if band.contains(value):
            return band.points
    raise ValueError(
        f"{field}={value} does not fall into any graded band of Table 18"
    )


# ── Graders (Table 18 cut-offs) ──────────────────────────────────────────────

def _grade_who_fc(who_fc: int) -> int:
    """WHO-FC: I or II = 1 point, III = 3 points, IV = 4 points (never 2)."""
    return WHO_FUNCTIONAL_CLASS_POINTS[who_fc]


def _grade_six_minute_walk(distance_m: float) -> int:
    """6MWD: >440 m = 1, 320-440 m = 2, 165-319 m = 3, <165 m = 4 points."""
    return _grade_by_bands(
        distance_m, _SIX_MINUTE_WALK_BANDS, field="six_minute_walk_distance_m"
    )


def _grade_bnp(bnp_ng_l: float) -> int:
    """BNP: <50 = 1, 50-199 = 2, 200-800 = 3, >800 ng/L = 4 points."""
    return _grade_by_bands(bnp_ng_l, _BNP_BANDS, field="bnp_ng_l")


def _grade_nt_probnp(nt_probnp_ng_l: float) -> int:
    """NT-proBNP: <300 = 1, 300-649 = 2, 650-1100 = 3, >1100 ng/L = 4 points."""
    return _grade_by_bands(nt_probnp_ng_l, _NT_PROBNP_BANDS, field="nt_probnp_ng_l")


# ── Input model ──────────────────────────────────────────────────────────────

class PahRisk4StrataInput(CalculatorInput):
    """Input model for the COMPERA 2.0 four-strata PAH risk model.

    All three Table 18 variables are required: WHO-FC, 6MWD and either BNP or
    NT-proBNP. Both the derivation (COMPERA 2.0 required "all three variables
    of interest ... available at baseline") and the external validation (FPHR
    excluded patients "missing data for WHO FC, 6MWD and/or NT-proBNP/BNP")
    used complete data only, and the guidelines state that the four-strata
    model "was developed and validated in patients for whom all three variables
    were available". There are no grade overrides: all three variables are
    measurable and Table 18 gives unambiguous cut-offs for each.
    """

    who_functional_class: int = Field(
        ..., ge=1, le=4,
        title="WHO functional class",
        description=(
            "WHO functional class as a number (1, 2, 3 or 4). Required. "
            "Graded by Table 18: I or II = 1 point, III = 3 points, IV = 4 points. "
            "Functional class can never contribute 2 points."
        ),
    )
    six_minute_walk_distance_m: int = Field(
        ..., ge=0, le=1000,
        title="6-minute walk distance",
        description=(
            "6-minute walk distance in metres. Required. Graded by Table 18: "
            ">440 m = 1, 320-440 m = 2, 165-319 m = 3, <165 m = 4 points."
        ),
        json_schema_extra={"units": "metres"},
    )
    bnp_ng_l: Optional[float] = Field(
        None, ge=0, le=5000,
        title="BNP",
        description=(
            "BNP in ng/L (numerically identical to pg/mL). Graded by Table 18: "
            "<50 = 1, 50-199 = 2, 200-800 = 3, >800 ng/L = 4 points. "
            "Provide exactly one of bnp_ng_l or nt_probnp_ng_l."
        ),
        json_schema_extra={"units": "ng/L"},
    )
    nt_probnp_ng_l: Optional[float] = Field(
        None, ge=0, le=50000,
        title="NT-proBNP",
        description=(
            "NT-proBNP in ng/L (numerically identical to pg/mL). Graded by Table 18: "
            "<300 = 1, 300-649 = 2, 650-1100 = 3, >1100 ng/L = 4 points. "
            "Provide exactly one of bnp_ng_l or nt_probnp_ng_l."
        ),
        json_schema_extra={"units": "ng/L"},
    )

    # ── Grading ──────────────────────────────────────────────────────────────

    def variable_grades(self) -> dict[str, int]:
        """Grade the three Table 18 variables as point values (1-4 each)."""
        return {
            "who_functional_class": _grade_who_fc(self.who_functional_class),
            "six_minute_walk_distance": _grade_six_minute_walk(
                self.six_minute_walk_distance_m
            ),
            "biomarkers": (
                _grade_bnp(self.bnp_ng_l)
                if self.bnp_ng_l is not None
                else _grade_nt_probnp(self.nt_probnp_ng_l)
            ),
        }

    # ── Validation ───────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def check_exactly_one_biomarker(self) -> "PahRisk4StrataInput":
        """Require exactly one of bnp_ng_l / nt_probnp_ng_l.

        A missing biomarker is rejected rather than averaged over two variables:
        the model was never validated on an incomplete variable set, and with
        n = 2 the published rounding becomes ambiguous (e.g. total 5 -> 2.5,
        exactly on a band edge).
        """
        if self.bnp_ng_l is None and self.nt_probnp_ng_l is None:
            raise ValueError(
                "A biomarker is required: provide bnp_ng_l or nt_probnp_ng_l. "
                "The four-strata model needs all three Table 18 variables "
                "(who_functional_class, six_minute_walk_distance_m and "
                "bnp_ng_l or nt_probnp_ng_l)."
            )
        if self.bnp_ng_l is not None and self.nt_probnp_ng_l is not None:
            raise ValueError(
                "Only one of bnp_ng_l or nt_probnp_ng_l may be provided, not both"
            )
        return self


# ── Audit payload ────────────────────────────────────────────────────────────

class PahRisk4StrataAudit(BaseModel):
    """The grading breakdown the envelope cannot express (ADR-0002).

    `PahRisk4StrataResult` carried five extra fields. The stratum and its band are
    measures now, and its notes are coded warnings, so the audit keeps the per-item
    breakdown, the unrounded mean (the measure value is the rounded integer, so the
    fraction a reviewer checks against Table 18 has no measure to live on), and the
    mortality range Sec 6.2.7 prints for the stratum - a range, not a number.
    """

    """Sum of the three variable grades (3-12)."""
    total_points: int
    """Number of Table 18 variables graded; always 3, since all are required."""
    variables_used: int
    """Unrounded mean of the three grades, to 2 decimal places (1.00-4.00)."""
    mean_score: float
    """Point value per variable, keyed by canonical Table 18 variable name."""
    variable_grades: dict[str, int]
    """Observed 1-year mortality range in percent for the computed stratum, as the source prints it."""
    mortality_pct_range: str


# ── Measure declarations (design §6, §10.2) ──────────────────────────────────

# The value this ladder bands is the mean of three integer grades rounded to the
# nearest integer, so the ladder is stated on the INTEGER grid (design §6.3). The
# source states its bands as mean ranges - low <1.5, intermediate-low 1.5-2.49,
# intermediate-high 2.5-3.49, high >=3.5 (PMID 34737227) - and each of those
# ranges rounds to exactly one integer: 1.5-2.49 -> 2, 2.5-3.49 -> 3, >=3.5 -> 4,
# <1.5 -> 1. Declaring the guideline's 1.5 / 2.5 / 3.5 against a precision-0
# measure would put the floors off the grid the value can take, and the generated
# boundary test would step past them.
MEAN_STRATUM_GRADE = MeasureSpec(
    key="mean_stratum_grade",
    label="Mean grade of the three Table 18 variables, rounded to the nearest integer",
    unit="points",
    direction="higher_is_worse",
    horizon="1y",
    outcome="all_cause_mortality",
    precision=0,
    bands=BandLadder(
        bands=[
            BandRung(slug="low", at_least=None),
            BandRung(slug="intermediate_low", at_least=2),
            BandRung(slug="intermediate_high", at_least=3),
            BandRung(slug="high", at_least=4),
        ]
    ),
    # Task 29 action pass. Two nodes attach actions to these rungs.
    # `fig_ehac237-f9` at follow-up: "Risk (4 strata) (Table 18) — Low -> Continue
    # (the scraped markdown prints "(Table I8)"; the guideline's table is Table 18)
    # initial therapy (Class I); Intermediate-low -> Add PRA (Class IIa) OR Switch
    # from PDE5i to sGCs (Class IIb); Intermediate-high or high -> Add i.v. or s.c.
    # PCA and/or evaluate for lung transplantation (Class IIa)". The
    # intermediate-high floor carries that action for both top rungs. And
    # `tbl_ehac237-T20` ("Criteria for lung transplantation and listing") lists
    # "ESC/ERS high risk" under Listing. The "Low" and "Intermediate-low" rows are
    # ranges/ceilings and have no `at_least` form (design §7).
    actions=[
        Action(
            at_least=3,
            action="add an intravenous or subcutaneous prostacyclin analogue and/or evaluate for lung transplantation",
            source="fig_ehac237-f9",
            # Figure 9 prints the class only: "Intermediate-high or high -> Add
            # i.v. or s.c. PCA and/or evaluate for lung transplantation (Class IIa)".
            clazz="IIa",
        ),
        Action(
            at_least=4,
            action="listing for lung transplantation",
            source="tbl_ehac237-T20",
        ),
    ],
)

# Ladder sweep for this measure (2026-12 plan, Task 8) - recorded so the search
# is not re-run: the four COMPERA 2.0 one-year mortality rates ARE printed inside
# `ehac237`, in one place only. Sec 6.2.7, chunk `chk_054_04_17dd652d`: "The
# observed 1-year mortality rates in the four risk strata were 0-3%, 2-7%, 9-19%,
# and >20%, respectively." Searched the episode for that phrasing and walked the
# whole Sec 6.2.7 subtree: chunks 01-06 plus `tbl_ehac237-T18`. T18 itself prints
# the points per stratum
# and the rounding rule but no mortality column, and no other node states rates.
# That sentence cannot be the ladder, though: those are OBSERVED mortality ranges
# reported per stratum, not cut-offs on a mortality value. "0-3" and "2-7"
# overlap (2.5% sits in two strata) and 7-9 is in none, so no set of ascending
# non-overlapping floors reproduces them (design §6.1, §6.3). Positive control:
# `tbl_ehac237-T16` does print rates as clean cut-offs ("<5%", "5-20%", ">20%")
# and `pah_risk_3strata` bands its mortality measure on them - the difference is
# the shape of the source, not of the search.
# So the measure stays unbanded: there is no number for this model to produce,
# it is always null with the reason stated (design §5.4), the published range
# stays in the audit payload, and `guideline_gap` discloses the overlap between
# the low and intermediate-low ranges.
ESTIMATED_1Y_MORTALITY_PCT = MeasureSpec(
    key="estimated_1y_mortality_pct",
    label="Estimated 1-year mortality",
    unit="percent",
    direction="higher_is_worse",
    horizon="1y",
    outcome="all_cause_mortality",
    precision=1,
    bands=NOT_APPLICABLE,
    null_reason=(
        "COMPERA 2.0 and the 2022 ESC/ERS guidelines publish an observed 1-year "
        "mortality range per stratum, not a point estimate"
    ),
)


# ── Calculator ───────────────────────────────────────────────────────────────

class PahRisk4StrataCalculator(BaseCalculator[PahRisk4StrataInput]):
    """COMPERA 2.0 simplified four-strata risk model for pulmonary arterial hypertension.

    Grades three Table 18 variables (WHO-FC, 6MWD, BNP or NT-proBNP) as 1-4
    points, averages them, and rounds to the nearest integer: 1 = low,
    2 = intermediate-low, 3 = intermediate-high, 4 = high. All three variables
    are required. Recommended at follow-up on PAH-targeted therapy; use
    `pah_risk_3strata` for the comprehensive assessment at diagnosis.

    Reference: 2022 ESC/ERS Guidelines for the diagnosis and treatment of
    pulmonary hypertension, Table 18; derived in COMPERA 2.0 (PMID 34737226),
    externally validated in the French PH registry (PMID 34737227).
    """

    # Task 29 confirmed the two citations and added the recommendation node.
    # `tbl_ehac237-T18` ("Variables used to calculate the simplified four-strata
    # risk-assessment tool") prints the points assigned per stratum (1 low, 2
    # intermediate-low, 3 intermediate-high, 4 high) and the rule "Risk is
    # calculated by dividing the sum of all grades by the number of variables and
    # rounding to the next integer", so it is both the definition node and the
    # bands node. No recommendation table assigns a class to the score itself; the
    # nodes that attach clinical actions to these strata are `fig_ehac237-f9` and
    # `tbl_ehac237-T20`.
    guideline = Guideline(
        episode="ehac237",
        definition="tbl_ehac237-T18",
        bands=(
            "tbl_ehac237-T18 — four strata with their point values (1 / 2 / 3 / 4) "
            "and the WHO-FC, 6MWD and BNP/NT-proBNP cells, and its footnote's "
            "rounding instruction, 'rounding to the next integer' (this module "
            "rounds half-up to the nearest integer, which the published bands "
            "require; see the note above `MEAN_STRATUM_GRADE`). Table 18 prints no "
            "mortality column: the observed 1-year mortality ranges per stratum "
            "(0-3%, 2-7%, 9-19%, >20%) are printed in the Sec 6.2.7 prose, "
            "chk_054_04_17dd652d, as overlapping observations rather than cut-offs"
        ),
        recommendation=(
            "fig_ehac237-f9 (follow-up assessment: Class I continue initial "
            "therapy at low risk; Class IIa add a prostacyclin receptor agonist "
            "at intermediate-low, or add i.v./s.c. prostacyclin and/or evaluate "
            "for lung transplantation at intermediate-high or high; Class IIb "
            "switch PDE5i to an sGC stimulator at intermediate-low; no "
            "recommendation class assigned to the score itself)"
        ),
        # The four-stratum tool of Table 18 (WHO-FC, 6MWD and BNP/NT-proBNP with
        # refined cut-offs) is COMPERA 2.0, derived in 1655 PAH patients and
        # external-validated in 1152; Table 18 prints its rows without a mortality
        # column.
        primary_publication=(
            "Hoeper MM, Pausch C, Olsson KM, et al. COMPERA 2.0: a refined "
            "four-stratum risk assessment model for pulmonary arterial hypertension. "
            "Eur Respir J 2022;60(1):2100711. doi:10.1183/13993003.02311-2021. "
            "PMID 34737226."
        ),
    )
    measures = (MEAN_STRATUM_GRADE, ESTIMATED_1Y_MORTALITY_PCT)
    headline = "mean_stratum_grade"

    @property
    def name(self) -> str:
        return "pah_risk_4strata"

    @property
    def description(self) -> str:
        return (
            "COMPERA 2.0 simplified four-strata risk model estimates 1-year "
            "mortality in WHO Group 1 pulmonary arterial hypertension (PAH) "
            "using three variables (WHO functional class, 6-minute walk "
            "distance, BNP or NT-proBNP; 2022 ESC/ERS Table 18). Each variable "
            "scores 1-4 points; the score is the mean of the three grades "
            "rounded to the nearest integer (1-4). All three variables are "
            "required. 1=low (<1.5, 0-3% 1-year mortality), 2=intermediate-low "
            "(1.5-2.49, 2-7%), 3=intermediate-high (2.5-3.49, 9-19%), "
            "4=high (>=3.5, >20%). Recommended at follow-up on PAH-targeted "
            "therapy; use pah_risk_3strata for baseline assessment at diagnosis."
        )

    def get_input_model(self) -> type[PahRisk4StrataInput]:
        return PahRisk4StrataInput

    def _compute(self, validated_input: PahRisk4StrataInput) -> Computation:
        """Compute the four-strata score from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same `variable_grades()` / `sum` / `_round_half_up_int` / `_round_half_up_2dp`
        calls. What leaves is the result model and both band functions (design
        §10.1).

        `mean_stratum_grade` is handed over as `_round_half_up_int(total, n)`, the
        nearest-integer rule the published bands require, rather than as the raw
        fraction. That helper is this score's arithmetic, not a formatting step: it
        is pinned on its own by
        `tests/test_pah_risk_4strata.py::TestRoundingEquivalence`, and the base's
        ties-to-even `round()` would disagree with it on a half-integer mean. None
        is reachable with three integer grades, so the two rules agree here; the
        helper stays because the tie rule is part of the published method.
        """
        grades = validated_input.variable_grades()
        total = sum(grades.values())
        n = len(grades)

        score = _round_half_up_int(total, n)
        # The stratum comes from the core resolver against the declared ladder - the
        # same declaration the base bands with - so the module keeps no band
        # function of its own and can still look up the mortality range the source
        # prints for that stratum (design §6.2).
        stratum, _, _ = resolve_band(float(score), MEAN_STRATUM_GRADE.bands)

        return Computation(
            values={
                "mean_stratum_grade": float(score),
                "estimated_1y_mortality_pct": None,
            },
            audit=PahRisk4StrataAudit(
                total_points=total,
                variables_used=n,
                mean_score=_round_half_up_2dp(total, n),
                variable_grades=grades,
                mortality_pct_range=MORTALITY_BY_LEVEL[stratum],
            ),
            warnings=[
                *self._boundary_warnings(validated_input),
                *self._mortality_range_warnings(stratum),
            ],
        )

    @staticmethod
    def _boundary_warnings(validated_input: PahRisk4StrataInput) -> list[Warning]:
        """Flag an NT-proBNP value sitting on the data-derived 650 ng/L boundary.

        The 6MWD and BNP cut-offs were adopted from REVEAL, but the NT-proBNP
        intermediate-low / intermediate-high split at 650 ng/L was chosen inside
        the COMPERA database (the 50 ng/L step between 300 and 1100 ng/L with the
        lowest log-rank p-value, p=0.091). It is the softest number in Table 18,
        so a value within one 50 ng/L step of it - boundaries included - is worth
        a note.
        """
        warnings: list[Warning] = []
        nt_probnp = validated_input.nt_probnp_ng_l
        if (
            nt_probnp is not None
            and abs(nt_probnp - NT_PROBNP_DATA_DERIVED_CUTOFF_NG_L)
            <= NT_PROBNP_BOUNDARY_WINDOW_NG_L
        ):
            warnings.append(
                Warning(
                    code="cut_off_provenance",
                    message=(
                        f"nt_probnp_ng_l={nt_probnp} is within "
                        f"{NT_PROBNP_BOUNDARY_WINDOW_NG_L:.0f} ng/L (inclusive) of the "
                        "650 ng/L intermediate-low/intermediate-high cut-off. Unlike the "
                        "other Table 18 cut-offs this one was derived inside the COMPERA "
                        "database rather than adopted from REVEAL, so the grade on either "
                        "side of it is the least robust part of the score."
                    ),
                )
            )
        return warnings

    @staticmethod
    def _mortality_range_warnings(stratum: str) -> list[Warning]:
        """Flag a stratum whose published mortality range overlaps another's.

        Sec 6.2.7 quotes the four observed 1-year mortality rates as "0-3%, 2-7%,
        9-19%, and >20%". The first two overlap, so the range attached to a low or
        intermediate-low patient cannot distinguish those strata; the stratum here
        comes from the rounded mean grade. The range is also open-ended at the top,
        which is why `estimated_1y_mortality_pct` carries no value at all.
        """
        overlaps = _overlapping_mortality_levels(stratum)
        if not overlaps:
            return []
        other_ranges = ", ".join(
            f"{other} ({MORTALITY_BY_LEVEL[other]}%)" for other in overlaps
        )
        return [
            Warning(
                code="guideline_gap",
                message=(
                    f"The published 1-year mortality range for '{stratum}' "
                    f"({MORTALITY_BY_LEVEL[stratum]}%) overlaps that of "
                    f"{other_ranges}. Sec 6.2.7 prints overlapping ranges for the low "
                    "and intermediate-low strata, so a mortality range cannot tell "
                    "those two strata apart; the stratum reported here comes from the "
                    "rounded mean grade, not from the range."
                ),
            )
        ]


# ── Numeric helpers ──────────────────────────────────────────────────────────

def _round_half_up_2dp(total: int, n: int) -> float:
    """Round total / n to 2 decimal places, half up (no banker's rounding)."""
    value = Decimal(total) / Decimal(n)
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _round_half_up_int(total: int, n: int) -> int:
    """Round total / n to the nearest integer, ties toward positive infinity.

    Integer arithmetic, so no float error: floor(total/n + 1/2) ==
    (2*total + n) // (2*n). A tie needs a half-integer mean, which cannot occur
    for a total of three integer grades (1.5 * 3 = 4.5 is not an integer).
    """
    return (2 * total + n) // (2 * n)
