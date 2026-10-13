"""PLN R14del Risk Calculator implementation.

Estimates the 5-year risk of sustained ventricular arrhythmias in patients
without prior sustained VA who carry the pathogenic PLN (Phospholamban)
p.Arg14del founder variant.

One measure is returned: `arrhythmic_event_risk_5y`, the 5-year sustained-VA risk
in percent at 2 dp, banded `low` (<5%) / `intermediate` (5-15%) / `high` (>15%).
The published top rung is a strict `>15%` and the module implemented it as
`score <= 15.0 → intermediate`, so on this measure's 2 dp grid the `high` floor is
`at_least=15.01`, not 15.0 (design §6.3). The deleted `_get_risk_level` banded the
unrounded value, so a raw 15.0029% printed `15.0` and claimed `high` against its
own threshold list; round-then-band moves that patient down to `intermediate`.

Task 29's action pass found no ICD action attached to a score threshold anywhere
in the ESC corpus for this score, so `actions` is null: `tbl_ehad194-ILT26` keys
its ICD recommendations on genotype, LVEF and additional risk factors ("An ICD
should be considered in patients with NDLVC with a genotype associated with high
SCD risk and LVEF >35% in the presence of additional risk factors (see Table 21)",
Class IIa, Level C), and `tbl_ehad194-T21` names this score as the gene-specific
risk assessment without printing a cut-off. The `<5 / 5-15 / >15` categories come
from the score's own publication, which `guideline.bands` and `primary_publication`
both cite; no ESC node prints them.

Task 29 Step 3b also checked this module's pre-migration claim that PLN's high rung
carries a "stronger recommendation" than HCM's and LMNA's. The corpus does not
support it. `chk_074_02_2ac60757` puts both genes in one sentence - "For some
high-risk genotypes (e.g. LMNA [https://lmna-risk-vta.fr]), gene-specific (or, in
the case of the PLN p.Arg14del variant, variant-specific
[https://plnriskcalculator.shinyapps.io/final_shiny]) risk-prediction scores have
been developed ... Where such scores are available, they should be used to guide
primary prevention ICD implantation" - both are rows of the same `tbl_ehad194-T21`
under the same `tbl_ehad194-ILT26` Class IIa, Level C row, and T21 in fact gives
LMNA a higher annual SCD rate (5-10%) than PLN (3-5%). The distinction was deleted,
not softened.

Reference:
    Verstraelen TE, et al. Prediction of ventricular arrhythmia in
    phospholamban p.Arg14del mutation carriers–reaching the frontiers of
    individual risk prediction. Eur Heart J. 2021;42:2047-2059.
"""

import math
from typing import Any, Dict

from pydantic import Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline

# Model coefficients from the published risk formula
_MODEL_COEFFS: Dict[str, float] = {
    "lvef": -0.0364,
    "twi": 0.0906,
    "low_amp_qrs": 0.615,
    "pvc_burden_log": 0.309,
    "intercept": 0.466,
    "baseline_survival": 0.965,
}


class PlnRiskInput(CalculatorInput):
    """Input model for PLN R14del Risk Calculator.

    Valid for patients ≥16 years without prior sustained VA who carry the
    pathogenic PLN p.Arg14del founder variant.
    """

    lvef: float = Field(
        ...,
        ge=10,
        le=90,
        title="Left ventricular ejection fraction",
        description="Left ventricular ejection fraction in percentage (10-90%)",
        json_schema_extra={"units": "percent"},
    )
    twi_count: int = Field(
        ...,
        ge=0,
        le=12,
        title="Number of leads with T-wave inversions",
        description="Number of leads with T-wave inversions (anterior + inferior leads, 0-12)",
    )
    low_amplitude_qrs: bool = Field(
        ...,
        title="Low amplitude QRS",
        description="Low amplitude QRS on ECG",
    )
    pvc_burden: float = Field(
        ...,
        gt=0,
        title="24-hour PVC count",
        description="24-hour PVC count on ambulatory monitoring (must be >0)",
    )


# ── Measure declaration (design §6.1, §7, §10.2; plan Appendix A) ────────────

# Appendix A: `low`/None · `intermediate`/5.0 · `high`/15.01, precision 2, horizon
# `5y`. The 15.01 floor is the guideline's strict `>15%` on the 2 dp grid the
# measure is reported on (design §6.3), which is the partition the deleted
# `_get_risk_level` already implemented as `score <= 15.0 → intermediate`. The two
# floors come from the score's own publication; no ESC node prints them. `actions`
# is omitted (null) because Task 29 searched `ehad194` and found no clinical action
# attached to a threshold of this measure; design §7 admits an `Action` only with a
# source node behind it. See the module docstring.
ARRHYTHMIC_EVENT_RISK_5Y = MeasureSpec(
    key="arrhythmic_event_risk_5y",
    label="5-year risk of sustained ventricular arrhythmia",
    unit="percent",
    direction="higher_is_worse",
    horizon="5y",
    outcome="sustained_ventricular_arrhythmia",
    precision=2,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=5.0),
            Band(slug="high", at_least=15.01),
        ]
    ),
)


class PlnRiskCalculator(BaseCalculator[PlnRiskInput]):
    """PLN R14del Risk Calculator for sustained ventricular arrhythmia risk.

    Estimates the 5-year risk of sustained ventricular arrhythmias in patients
    without prior sustained VA who carry the pathogenic PLN p.Arg14del
    founder variant, and returns it as one measure, `arrhythmic_event_risk_5y`.

    Risk categories (from the score's own publication, not from an ESC node):
    low <5%, intermediate 5-15%, high >15%. The 2023 ESC cardiomyopathy guideline
    (episode `ehad194`) recommends using gene-specific risk scores to guide primary
    prevention ICD implantation in non-dilated left ventricular cardiomyopathy, but
    attaches no ICD action to a threshold of this score, and treats PLN and LMNA
    identically; see the module docstring.
    """

    # Task 29 ran the design §16 procedure over `ehad194`. `tbl_ehad194-T21`
    # ("High-risk genotypes and associated predictors of sudden cardiac death") is
    # the node that names this score and states what it produces - PLN row:
    # "Estimated 5-year risk of life-threatening arrhythmia using PLN risk score
    # (https://plnriskcalculator.shinyapps.io/final_shiny)" - so it is the
    # definition node. `bands` cites the score's publication rather than an ESC
    # node, because no node in any episode prints the <5 / 5-15 / >15 categories.
    # `recommendation` is corrected from "T21 (Class IIa, Level C)": T21 carries no
    # class, the class belongs to `tbl_ehad194-ILT26`, and the id needed its `tbl_`
    # prefix.
    guideline = Guideline(
        episode="ehad194",
        definition="tbl_ehad194-T21",
        bands=(
            "Verstraelen TE, et al. Prediction of ventricular arrhythmia in "
            "phospholamban p.Arg14del mutation carriers - reaching the frontiers "
            "of individual risk prediction. Eur Heart J. 2021;42:2047-2059."
        ),
        recommendation=(
            "tbl_ehad194-ILT26 (Class IIa, Level C): an ICD should be considered "
            "in patients with NDLVC with a genotype associated with high SCD risk "
            "and LVEF >35% in the presence of additional risk factors (see Table "
            "21); tbl_ehad194-T21 lists the PLN risk score among the predictors, "
            "with no threshold and no class of its own"
        ),
        primary_publication=(
            "Verstraelen TE, et al. Prediction of ventricular arrhythmia in "
            "phospholamban p.Arg14del mutation carriers - reaching the frontiers "
            "of individual risk prediction. Eur Heart J. 2021;42:2047-2059."
        ),
    )
    measures = (ARRHYTHMIC_EVENT_RISK_5Y,)
    headline = "arrhythmic_event_risk_5y"

    @property
    def name(self) -> str:
        return "pln_risk"

    @property
    def description(self) -> str:
        return (
            "PLN R14del Risk Calculator estimates the 5-year risk of sustained "
            "ventricular arrhythmias in patients without prior sustained VA "
            "who carry the pathogenic PLN p.Arg14del founder variant. The result "
            "is one measure, arrhythmic_event_risk_5y, banded low (<5%) / "
            "intermediate (5-15%) / high (>15%). The 2023 ESC cardiomyopathy "
            "guideline recommends gene-specific risk scores when considering "
            "primary prevention ICD implantation, but attaches no ICD action to a "
            "threshold of this score, so no actions are reported on the measure."
        )

    def get_input_model(self) -> type[PlnRiskInput]:
        return PlnRiskInput

    def _compute(self, validated_input: PlnRiskInput) -> Computation:
        """Compute the PLN R14del 5-year VA risk from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same coefficient table, the same `math.log(pvc_burden)` term, the same
        intercept, the same Cox form `1 - 0.965 ** exp(index)` and the same
        `* 100`. What leaves is the `round(risk_percentage, 2)` and
        `_get_risk_level`, because the base rounds to this measure's declared 2 dp
        precision and bands the rounded value (design §10.1, §6.3.1). No
        disclosure is recorded: every field is required, `pvc_burden > 0` is
        enforced by the input model so the logarithm is defined, and nothing is
        defaulted, imputed, capped or clamped here.
        """
        c = _MODEL_COEFFS

        # Calculate prognostic index
        prognostic_index = (
            c["lvef"] * validated_input.lvef
            + c["twi"] * validated_input.twi_count
            + c["low_amp_qrs"] * int(validated_input.low_amplitude_qrs)
            + c["pvc_burden_log"] * math.log(validated_input.pvc_burden)
            + c["intercept"]
        )

        # Calculate 5-year risk of sustained VA
        risk_5yr = 1 - (c["baseline_survival"] ** math.exp(prognostic_index))
        risk_percentage = risk_5yr * 100

        return Computation(values={"arrhythmic_event_risk_5y": risk_percentage})