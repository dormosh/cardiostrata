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

Task 29's action pass found no ICD action attached to a score threshold anywhere
in the ESC corpus for this score, so `actions` is null: `tbl_ehad194-ILT26` keys
its ICD recommendations on genotype, LVEF and additional risk factors ("An ICD
should be considered in patients with NDLVC with a genotype associated with high
SCD risk and LVEF >35% in the presence of additional risk factors (see Table 21)",
Class IIa, Level C), and `tbl_ehad194-T21` names this score as the gene-specific
risk assessment without printing a cut-off. The only numeric score threshold in the
corpus is a different guideline with a different cut-off - `ehac262`
`chk_049_06_73aaf57c` and `fig_ehac262-f19`, "5-year risk of VA >=10%" - so it is
not this ladder's. The `<5 / 5-15 / >15` categories come from the score's own
publication, which `guideline.bands` and `primary_publication` both cite; no ESC
node prints them.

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
from cardioriskmcp.core.envelope import Guideline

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
# `actions` is omitted (null) because Task 29 searched `ehad194` and found no
# clinical action attached to a threshold of this measure; design §7 admits an
# `Action` only with a source node behind it. See the module docstring.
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
        title="Sex",
        description="Genetic sex: 'male' or 'female'. Accepts: male, female, m, f (case-insensitive)",
    )
    non_missense_mutation: bool = Field(
        ...,
        title="Non-missense LMNA mutation",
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
        title="Atrioventricular block severity",
        description=(
            "Atrioventricular block severity: 'absent', '1st_degree' "
            "(>=0.20s PR interval), or 'high_degree' (type II 2nd or 3rd degree)"
        ),
    )
    nsvt: bool = Field(
        ...,
        title="Non-sustained ventricular tachycardia",
        description=(
            "Non-sustained ventricular tachycardia: >=3 consecutive ventricular "
            "complexes at >=120 bpm on 24h Holter monitoring"
        ),
    )
    lvef: float = Field(
        ...,
        ge=0,
        le=100,
        title="Left ventricular ejection fraction",
        description="Left ventricular ejection fraction in percent (0-100)",
        json_schema_extra={"units": "percent"},
    )


class LmnaRiskVtaCalculator(BaseCalculator[LmnaRiskVtaInput]):
    """LMNA-Risk VTA calculator for life-threatening VTA risk in laminopathies.

    Estimates the 5-year risk of life-threatening ventricular tachyarrhythmias
    in patients with LMNA gene mutations. Life-threatening VTA is defined as:
    1) sudden cardiac death, 2) appropriate ICD therapy (shock to terminate VTA),
    or 3) other manifestations of hemodynamically unstable VTA.

    Returns one measure, `vta_risk_5y`. Risk categories (from the score's own
    publication, not from an ESC node): low <5%, intermediate 5-15%, high >15%.
    The 2023 ESC cardiomyopathy guideline (episode `ehad194`) recommends using
    gene-specific risk scores to guide primary prevention ICD implantation in
    non-dilated left ventricular cardiomyopathy, but attaches no ICD action to a
    threshold of this score; see the module docstring for what the corpus does
    and does not say.
    """

    # Task 29 ran the design §16 procedure over `ehad194`. `tbl_ehad194-T21`
    # ("High-risk genotypes and associated predictors of sudden cardiac death") is
    # the node that names this score and states what it produces - LMNA row:
    # "Estimated 5-year risk of life-threatening arrhythmia using LMNA risk score
    # (https://lmna-risk-vta.fr)" - so it is the definition node. `bands` cites the
    # score's publication rather than an ESC node, because no node in any episode
    # prints the <5 / 5-15 / >15 categories: a node id would be a fabrication and a
    # null would hide a real, sourced ladder. `recommendation` is corrected from
    # "T21 (Class IIa, Level C)": T21 carries no class, the class belongs to
    # `tbl_ehad194-ILT26`, and the id needed its `tbl_` prefix.
    guideline = Guideline(
        episode="ehad194",
        definition="tbl_ehad194-T21",
        bands=(
            "Wahbi et al. Development and Validation of a New Risk Prediction "
            "Score for Life-Threatening Ventricular Tachyarrhythmias in "
            "Laminopathies. Circulation. 2019 Jul 23;140(4):293-302."
        ),
        recommendation=(
            "tbl_ehad194-ILT26 (Class IIa, Level C): an ICD should be considered "
            "in patients with NDLVC with a genotype associated with high SCD risk "
            "and LVEF >35% in the presence of additional risk factors (see Table "
            "21); tbl_ehad194-T21 lists the LMNA risk score among the predictors, "
            "with no threshold and no class of its own"
        ),
        primary_publication=(
            "Wahbi et al. Development and Validation of a New Risk Prediction "
            "Score for Life-Threatening Ventricular Tachyarrhythmias in "
            "Laminopathies. Circulation. 2019 Jul 23;140(4):293-302."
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
            "low (<5%) / intermediate (5-15%) / high (>15%). The 2023 ESC "
            "cardiomyopathy guideline recommends gene-specific risk scores when "
            "considering primary prevention ICD implantation, but attaches no "
            "ICD action to a threshold of this score, so no actions are "
            "reported on the measure."
        )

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