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
that reading one calculator is enough to audit it (see
`docs/adr/0003-self-contained-calculator-modules.md`).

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

from pydantic import Field, model_validator

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    CalculatorResult,
    ScoreType,
)


# ── Tables and constants ─────────────────────────────────────────────────────

# Canonical variable keys, in Table 18 order. Used as keys of
# PahRisk4StrataResult.variable_grades, and deliberately identical to the
# matching keys of PahRisk3StrataResult.variable_grades.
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
        description=(
            "WHO functional class as a number (1, 2, 3 or 4). Required. "
            "Graded by Table 18: I or II = 1 point, III = 3 points, IV = 4 points. "
            "Functional class can never contribute 2 points."
        ),
    )
    six_minute_walk_distance_m: int = Field(
        ..., ge=0, le=1000,
        description=(
            "6-minute walk distance in metres. Required. Graded by Table 18: "
            ">440 m = 1, 320-440 m = 2, 165-319 m = 3, <165 m = 4 points."
        ),
    )
    bnp_ng_l: Optional[float] = Field(
        None, ge=0, le=5000,
        description=(
            "BNP in ng/L (numerically identical to pg/mL). Graded by Table 18: "
            "<50 = 1, 50-199 = 2, 200-800 = 3, >800 ng/L = 4 points. "
            "Provide exactly one of bnp_ng_l or nt_probnp_ng_l."
        ),
    )
    nt_probnp_ng_l: Optional[float] = Field(
        None, ge=0, le=50000,
        description=(
            "NT-proBNP in ng/L (numerically identical to pg/mL). Graded by Table 18: "
            "<300 = 1, 300-649 = 2, 650-1100 = 3, >1100 ng/L = 4 points. "
            "Provide exactly one of bnp_ng_l or nt_probnp_ng_l."
        ),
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


# ── Result model ─────────────────────────────────────────────────────────────

class PahRisk4StrataResult(CalculatorResult):
    """Result of the COMPERA 2.0 four-strata PAH risk model.

    Extends the shared CalculatorResult with the grading breakdown and the
    unrounded mean, because `score` is the rounded stratum (1-4).
    """

    """Sum of the three variable grades (3-12)."""
    total_points: int
    """Number of Table 18 variables graded; always 3, since all are required."""
    variables_used: int
    """Unrounded mean of the three grades, to 2 decimal places (1.00-4.00)."""
    mean_score: float
    """Point value per variable, keyed by canonical Table 18 variable name."""
    variable_grades: dict[str, int]
    """Observed 1-year mortality band in percent for the computed stratum."""
    estimated_one_year_mortality_pct: str
    """Non-blocking notes about guideline-soft cut-offs."""
    warnings: list[str] = []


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

    @property
    def score_unit(self) -> ScoreType:
        return "points"

    def get_input_model(self) -> type[PahRisk4StrataInput]:
        return PahRisk4StrataInput

    def _calculate_from_validated(self, validated_input: PahRisk4StrataInput) -> PahRisk4StrataResult:
        """Compute the four-strata score from validated input."""
        grades = validated_input.variable_grades()
        total = sum(grades.values())
        n = len(grades)

        # The stratum is classified from the exact mean against the published
        # bands, and `score` is that same mean rounded to the nearest integer -
        # the value the guideline and both registries report. `mean_score`
        # keeps the unrounded mean. The tests assert that the two paths agree
        # for every reachable mean of three integer grades.
        risk_level = self._risk_level_from_mean(total, n)
        score = _round_half_up_int(total, n)

        return PahRisk4StrataResult(
            score=float(score),
            score_type=self.score_unit,
            risk_level=risk_level,
            total_points=total,
            variables_used=n,
            mean_score=_round_half_up_2dp(total, n),
            variable_grades=grades,
            estimated_one_year_mortality_pct=MORTALITY_BY_LEVEL[risk_level],
            warnings=self._boundary_warnings(validated_input),
        )

    @staticmethod
    def _boundary_warnings(validated_input: PahRisk4StrataInput) -> list[str]:
        """Flag an NT-proBNP value sitting on the data-derived 650 ng/L boundary.

        The 6MWD and BNP cut-offs were adopted from REVEAL, but the NT-proBNP
        intermediate-low / intermediate-high split at 650 ng/L was chosen inside
        the COMPERA database (the 50 ng/L step between 300 and 1100 ng/L with the
        lowest log-rank p-value, p=0.091). It is the softest number in Table 18,
        so a value within one 50 ng/L step of it - boundaries included - is worth
        a note.
        """
        warnings: list[str] = []
        nt_probnp = validated_input.nt_probnp_ng_l
        if (
            nt_probnp is not None
            and abs(nt_probnp - NT_PROBNP_DATA_DERIVED_CUTOFF_NG_L)
            <= NT_PROBNP_BOUNDARY_WINDOW_NG_L
        ):
            warnings.append(
                f"nt_probnp_ng_l={nt_probnp} is within "
                f"{NT_PROBNP_BOUNDARY_WINDOW_NG_L:.0f} ng/L (inclusive) of the "
                "650 ng/L intermediate-low/intermediate-high cut-off. Unlike the "
                "other Table 18 cut-offs this one was derived inside the COMPERA "
                "database rather than adopted from REVEAL, so the grade on either "
                "side of it is the least robust part of the score."
            )
        return warnings

    @staticmethod
    def _risk_level_from_mean(total: int, n: int) -> str:
        """Classify using exact integer arithmetic on total / n.

        Bands as published by the FPHR validation: low <1.5, intermediate-low
        1.5 to <2.5, intermediate-high 2.5 to <3.5, high >=3.5.
        """
        if _mean_lt(total, n, 3, 2):
            return "low"
        if _mean_lt(total, n, 5, 2):
            return "intermediate_low"
        if _mean_lt(total, n, 7, 2):
            return "intermediate_high"
        return "high"

    def _get_risk_level(self, score: float, *, validated_input: PahRisk4StrataInput | None = None) -> str:
        """Determine risk level from a mean score.

        Low <1.5 (0-3% observed 1-year mortality), intermediate-low 1.5-2.49
        (2-7%), intermediate-high 2.5-3.49 (9-19%), high >=3.5 (>20%).

        Equivalent to `_risk_level_from_mean` for every reachable mean of three
        integer grades, and to the stratum of the rounded `score` reported by
        `_calculate_from_validated`; the equivalence is asserted in the tests.
        """
        if score < 1.5:
            return "low"
        if score < 2.5:
            return "intermediate_low"
        if score < 3.5:
            return "intermediate_high"
        return "high"


# ── Numeric helpers ──────────────────────────────────────────────────────────

def _mean_lt(total: int, n: int, num: int, den: int) -> bool:
    """Return True when total / n < num / den, using exact integer arithmetic."""
    return total * den < num * n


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
