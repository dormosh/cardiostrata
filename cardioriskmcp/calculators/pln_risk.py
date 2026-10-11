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

The ICD guidance is escalation-only in this contract (design §7), so the two
closed rungs carry their action and the open `low` rung carries none; a low-risk
patient gets `actions: []`, which is not the same claim as `actions: null`. This
module's pre-migration prose said "ICD should be considered with stronger
recommendation" for the high rung; the plan fixes one text for all three ICD
calculators, so that distinction is deferred to Task 29's source check rather than
invented here.

Reference:
    Verstraelen TE, et al. Prediction of ventricular arrhythmia in
    phospholamban p.Arg14del mutation carriers–reaching the frontiers of
    individual risk prediction. Eur Heart J. 2021;42:2047-2059.
"""

import math
from typing import Any, Dict, Literal

from pydantic import Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Action, Guideline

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
        description="Left ventricular ejection fraction in percentage (10-90%)",
    )
    twi_count: int = Field(
        ...,
        ge=0,
        le=12,
        description="Number of leads with T-wave inversions (anterior + inferior leads, 0-12)",
    )
    low_amplitude_qrs: bool = Field(
        ...,
        description="Low amplitude QRS on ECG",
    )
    pvc_burden: float = Field(
        ...,
        gt=0,
        description="24-hour PVC count on ambulatory monitoring (must be >0)",
    )


# ── Measure declaration (design §6.1, §7, §10.2; plan Appendix A) ────────────

# Appendix A: `low`/None · `intermediate`/5.0 · `high`/15.01, precision 2, horizon
# `5y`. The 15.01 floor is the guideline's strict `>15%` on the 2 dp grid the
# measure is reported on (design §6.3), reproducing the deleted
# `_get_risk_level`'s `score <= 15.0 → intermediate`. The two actions sit on those
# floors; the open `low` rung declares none, because `select_actions` is
# cumulative and an `at_least=0.0` "ICD generally not indicated" would be crossed
# by every patient (design §7).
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
    actions=[
        Action(at_least=5.0, action="ICD may be considered", source="ehad194"),
        Action(at_least=15.01, action="ICD should be considered", source="ehad194"),
    ],
)


class PlnRiskCalculator(BaseCalculator[PlnRiskInput]):
    """PLN R14del Risk Calculator for sustained ventricular arrhythmia risk.

    Estimates the 5-year risk of sustained ventricular arrhythmias in patients
    without prior sustained VA who carry the pathogenic PLN p.Arg14del
    founder variant, and returns it as one measure, `arrhythmic_event_risk_5y`.

    Risk categories based on clinical recommendations from the paper (2023 ESC
    cardiomyopathy guideline, episode `ehad194`):
    - Low risk (<5%): ICD generally not indicated
    - Intermediate risk (5-15%): ICD may be considered
    - High risk (>15%): ICD should be considered
    """

    # Audit §3 records `ehad194` with the 5 / 15 cut-offs (📄: cited in repo prose,
    # not yet confirmed against the corpus) and Table 21, Class IIa, Level C, as
    # the recommendation. `definition` and `bands` stay null until the design §16
    # pass (Task 29) reads the nodes, and that pass also settles whether PLN's high
    # rung really carries a stronger ICD recommendation than HCM's and LMNA's.
    guideline = Guideline(
        episode="ehad194",
        recommendation=(
            "ehad194-T21 (Class IIa, Level C): an ICD should be considered in "
            "patients with NDLVC with a genotype associated with high SCD risk "
            "and LVEF >35% in the presence of additional risk factors; PLN "
            "p.Arg14del is listed among the high-risk genotypes."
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
            "intermediate (5-15%) / high (>15%), and the ICD guidance that goes "
            "with the two upper bands is reported as actions on that measure: "
            "below 5% an ICD is generally not indicated, at 5-15% it may be "
            "considered, and above 15% it should be considered."
        )

    @property
    def score_unit(self) -> Literal["points", "percentage"]:
        return "percentage"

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