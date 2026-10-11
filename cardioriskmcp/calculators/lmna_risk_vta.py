"""LMNA-Risk VTA calculator implementation.

Estimates the 5-year risk of life-threatening ventricular tachyarrhythmias
(VTA) in patients with LMNA gene mutations (laminopathies).

One measure is returned: `vta_risk_5y`, the 5-year VTA risk in percent at 2 dp,
banded `low` (<5%) / `intermediate` (5-15%) / `high` (>15%). The guideline states
the top rung as a strict `>15%` and the module implemented it as `score <= 15.0 →
intermediate`, so on the measure's 2 dp grid the `high` floor is `at_least=15.01`,
not 15.0 (design §6.3). The deleted `_get_risk_level` banded the unrounded value,
so a raw 15.0039% printed `15.0` and claimed `high` while its own threshold list
said otherwise; round-then-band moves that patient down to `intermediate`.

The ICD guidance is escalation-only in this contract (design §7), so the two
closed rungs carry their action and the open `low` rung carries none; a low-risk
patient gets `actions: []`, meaning "this measure has an action ladder and this
value crossed none of it", which is not the same claim as `actions: null`. "ICD
generally not indicated" stays in the calculator description.

Reference:
    Wahbi et al. Development and Validation of a New Risk Prediction Score
    for Life-Threatening Ventricular Tachyarrhythmias in Laminopathies.
    Circulation. 2019 Jul 23;140(4):293-302.
"""

import math
from typing import Annotated, Dict, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Action, Guideline

# Model coefficients extracted from the official calculator
# https://lmna-risk-vta.fr/

_LMNA_RISK_VTA_COEFFICIENTS: Dict[str, float] = {
    "sex_male": 0.51573542,
    "non_missense_mutation": 0.56318475,
    "avblock_1st_degree": 0.85513823,
    "avblock_high_degree": 1.05127326,
    "nsvt": 0.76692653,
    "lvef": 0.01949484,
    "baseline_survival_5yr": 0.8884505,
}

_AVBLOCK_VALUES = ("absent", "1st_degree", "high_degree")


# ── Measure declaration (design §6.1, §7, §10.2; plan Appendix A) ────────────

# Appendix A: `low`/None · `intermediate`/5.0 · `high`/15.01, precision 2, horizon
# `5y`. The 15.01 floor is the guideline's strict `>15%` stated on the 2 dp grid
# the measure is reported on (design §6.3); it is not a typo for 15.0, and it
# reproduces the deleted `_get_risk_level`'s `score <= 15.0 → intermediate`.
# The two actions sit on those floors; the open `low` rung declares none, because
# `select_actions` is cumulative and an `at_least=0.0` "ICD generally not
# indicated" would be crossed by every patient (design §7).
VTA_RISK_5Y = MeasureSpec(
    key="vta_risk_5y",
    label="5-year risk of life-threatening ventricular tachyarrhythmias",
    unit="percent",
    direction="higher_is_worse",
    horizon="5y",
    outcome="life_threatening_ventricular_tachyarrhythmia",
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



def _normalize_av_block(v: str) -> str:
    """Normalize AV block field to one of the valid categories."""
    if isinstance(v, str):
        lower = v.strip().lower()
        if lower in ("absent", "none", "no"):
            return "absent"
        if lower in ("1st_degree", "1st degree", "1st-degree", "first_degree", "first degree", "1"):
            return "1st_degree"
        if lower in ("high_degree", "high degree", "high-degree", "2nd_degree", "3rd_degree", "2nd/3rd", "advanced", "2"):
            return "high_degree"
    raise ValueError(
        f"Invalid AV block value: {v!r}. "
        f"Must be one of: {_AVBLOCK_VALUES}"
    )


class LmnaRiskVtaInput(CalculatorInput):
    """Input model for LMNA-Risk VTA calculator.

    Valid for patients with pathogenic or likely pathogenic LMNA variants
    without prior sustained ventricular arrhythmias.
    """

    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Genetic sex: 'male' or 'female'. Accepts: male, female, m, f (case-insensitive)",
    )
    non_missense_mutation: bool = Field(
        ...,
        description=(
            "Non-missense LMNA mutation: insertions, deletions, truncating "
            "mutations, or mutations affecting splicing"
        ),
    )
    av_block: Annotated[
        Literal["absent", "1st_degree", "high_degree"],
        BeforeValidator(_normalize_av_block),
    ] = Field(
        ...,
        description=(
            "Atrioventricular block severity: 'absent', '1st_degree' "
            "(>=0.20s PR interval), or 'high_degree' (type II 2nd or 3rd degree)"
        ),
    )
    nsvt: bool = Field(
        ...,
        description=(
            "Non-sustained ventricular tachycardia: >=3 consecutive ventricular "
            "complexes at >=120 bpm on 24h Holter monitoring"
        ),
    )
    lvef: float = Field(
        ...,
        ge=0,
        le=100,
        description="Left ventricular ejection fraction in percent (0-100)",
    )


class LmnaRiskVtaCalculator(BaseCalculator[LmnaRiskVtaInput]):
    """LMNA-Risk VTA calculator for life-threatening VTA risk in laminopathies.

    Estimates the 5-year risk of life-threatening ventricular tachyarrhythmias
    in patients with LMNA gene mutations. Life-threatening VTA is defined as:
    1) sudden cardiac death, 2) appropriate ICD therapy (shock to terminate VTA),
    or 3) other manifestations of hemodynamically unstable VTA.

    Returns one measure, `vta_risk_5y`. Risk categories and the ICD guidance each
    one feeds (2023 ESC cardiomyopathy guideline, episode `ehad194`):
    - Low risk (<5%): ICD generally not indicated
    - Intermediate risk (5-15%): ICD may be considered
    - High risk (>15%): ICD should be considered
    """

    # Audit §3 records `ehad194` with the 5 / 15 cut-offs (📄: cited in repo prose,
    # not yet confirmed against the corpus) and Table 21, Class IIa, Level C, as
    # the recommendation. `definition` and `bands` stay null until the design §16
    # pass (Task 29) reads the nodes.
    guideline = Guideline(
        episode="ehad194",
        recommendation=(
            "ehad194-T21 (Class IIa, Level C): an ICD should be considered in "
            "patients with NDLVC with a genotype associated with high SCD risk "
            "and LVEF >35% in the presence of additional risk factors; LMNA-Risk "
            "VTA is listed among the SCD predictors for high-risk genotypes."
        ),
    )
    measures = (VTA_RISK_5Y,)
    headline = "vta_risk_5y"

    @property
    def name(self) -> str:
        return "lmna_risk_vta"

    @property
    def description(self) -> str:
        return (
            "LMNA-Risk VTA estimates the 5-year risk of life-threatening "
            "ventricular tachyarrhythmias in patients with LMNA gene mutations "
            "(laminopathies). The result is one measure, vta_risk_5y, banded "
            "low (<5%) / intermediate (5-15%) / high (>15%), and the ICD "
            "guidance that goes with the two upper bands is reported as actions "
            "on that measure: below 5% an ICD is generally not indicated, at "
            "5-15% it may be considered, and above 15% it should be considered."
        )

    @property
    def score_unit(self) -> Literal["points", "percentage"]:
        return "percentage"

    def get_input_model(self) -> type[LmnaRiskVtaInput]:
        return LmnaRiskVtaInput

    def _compute(self, validated_input: LmnaRiskVtaInput) -> Computation:
        """Compute the LMNA-Risk VTA 5-year risk from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same coefficient table, the same prognostic-index sum, the same Cox form
        `1 - 0.8884505 ** exp(index)` and the same `* 100.0`. What leaves is the
        `round(risk_percentage, 2)` and `_get_risk_level`, because the base rounds
        to this measure's declared 2 dp precision and bands the rounded value
        (design §10.1, §6.3.1). No disclosure is recorded: every input field is
        required, nothing is defaulted, imputed, capped or clamped here.
        """

        # Calculate prognostic index
        c = _LMNA_RISK_VTA_COEFFICIENTS
        prognostic_index = (
            c["sex_male"] if validated_input.sex == "male" else 0.0
        ) + (
            c["non_missense_mutation"] if validated_input.non_missense_mutation else 0.0
        ) + {
            "absent": 0.0,
            "1st_degree": c["avblock_1st_degree"],
            "high_degree": c["avblock_high_degree"],
        }.get(validated_input.av_block, 0.0) + (
            c["nsvt"] if validated_input.nsvt else 0.0
        ) - c["lvef"] * validated_input.lvef

        # Calculate 5-year risk using Cox model:
        # risk = 1 - S_0(t)^exp(prognostic_index)
        # where S_0(5yr) = 0.8884505
        risk_5yr = 1.0 - (c["baseline_survival_5yr"] ** math.exp(prognostic_index))
        risk_percentage = risk_5yr * 100.0

        return Computation(values={"vta_risk_5y": risk_percentage})