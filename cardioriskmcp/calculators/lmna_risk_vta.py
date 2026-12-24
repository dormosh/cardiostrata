"""LMNA-Risk VTA calculator implementation.

Estimates the 5-year risk of life-threatening ventricular tachyarrhythmias
(VTA) in patients with LMNA gene mutations (laminopathies).

One measure is returned: `vta_risk_5y`, the 5-year VTA risk in percent at 2 dp,
with no published risk categories. It is declared `NoBandsPublished`, so the base
emits the design §6.6 standing warning on every call, and the module adds its own
standing `guideline_gap` naming the thresholds the corpus does weigh. The
`low` / `intermediate` / `high` `BandLadder` this module carried, with its 5%
and 15% floors, is deleted: no node in any ESC episode prints those floors, and
they are not the numbers ESC discusses for this score. `ehad194`
`chk_068_05_0e064e24` weighs "a higher threshold of 10% risk at 5 years to
guide primary prevention ICD implantation in patients with DCM and LMNA
variants" and then records that "a recent study validating the LMNA-risk VTA
calculator overestimated arrhythmic risk when using >=7% predicted 5-year risk
as threshold (specificity 26%, C-statistic 0.85), despite a high sensitivity".
Neither is a 5% or 15% boundary. The same pair
of floors also sat on `pln_risk`, an unrelated instrument from an unrelated paper,
which the 2026-10 grounding audits for the two modules (§4 here, §6.2 for `pln_risk`,
both kept in git history at tag v0.3.0) read as copying rather than as two
publications agreeing.

ESC's actual statement about this score is an endorsement of using it, not a
stratification of it: `chk_074_02_2ac60757` names `https://lmna-risk-vta.fr` and
says "Where such scores are available, they should be used to guide primary
prevention ICD implantation", with no class attached. The class-graded ICD rule in
this episode, `tbl_ehad194-ILT26` (Class IIa, Level C), keys on genotype, LVEF
>35% and additional risk factors, and `tbl_ehad194-T21` names the score as the
gene-specific risk assessment without printing a cut-off, so `actions` stays null:
no node attaches a class-graded action to a threshold of this calculator's output.
The one corpus statement that does condition an ICD on a predicted 5-year risk
belongs to another guideline - `ehac262` `chk_049_06_73aaf57c`, "In patients with
a 5-year estimated risk >=10% and a manifest cardiac phenotype (NSVT, LVEF < 50%,
or AV conduction delay), a primary prevention ICD implantation should be
considered" - so its 10% is a competing threshold, not this measure's ladder, and
it is what the standing `guideline_gap` puts beside the number.

`chk_074_02_2ac60757` closes with the in-text cross-reference `(ehad194-F12)`. The
figure node carrying the cited caption is `fig_ehad194-f17`, the DCM/NDLVC ICD
implantation flowchart, which routes a "High-risk gene" through "Gene specific
risk assessment" (its footnote: "See Table 21") to "ICD (Class IIa/IIb)" under
"Strength of recommendation depends on gene and context"; `fig_ehad194-f12` is the
left ventricular outflow tract obstruction protocol and says nothing about this
score. The declaration cites f17, the figure the sentence points at.

The arithmetic is untouched; only `_get_risk_level` and its band triple are gone.

Reference:
    Wahbi K, Ben Yaou R, Gandjbakhch E, et al. Development and Validation of a
    New Risk Prediction Score for Life-Threatening Ventricular Tachyarrhythmias
    in Laminopathies. Circulation 2019;140(4):293-302. PMID 31155932.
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
from cardioriskmcp.core.declaration import MeasureSpec, NoBandsPublished
from cardioriskmcp.core.envelope import Guideline, Warning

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


# ── Measure declaration (design §6.1, §6.6, §7, §10.2) ───────────────────────

# The source-specific half of the design §6.6 standing warning the base emits for
# this measure. It names what ESC does say - that the score exists and which
# thresholds it weighs (10% at 5 years; a >=7% cut-off validation found
# overestimating) - because that is the evidence there are no strata here, not an
# unexamined absence. The audit's §4 verdict on the old ladder is "NOT GROUNDED in
# ESC", and `pln_risk` carried the identical floors.
_NO_BANDS_REASON = (
    "the 2023 ESC cardiomyopathy guideline names this score and discusses ICD "
    "thresholds for LMNA carriers - a 10% 5-year risk and a >=7% predicted 5-year "
    "risk that validation found overestimating arrhythmic risk - but never "
    "publishes risk categories for the score"
)

# The two competing thresholds and the overestimation finding, on every result:
# they bear on how the number is read, not on this particular patient, so they are
# a standing disclosure rather than docstring prose (the shape `reveal2`,
# `reveal2_lite` and `rcri` use for the same kind of gap). Node ids render into
# printed names in the payload (design §16).
_THRESHOLD_GAP = (
    "chk_068_05_0e064e24 weighs two thresholds for this score and endorses "
    "neither outright: the 2022 VA/SCD guideline 'suggested a higher threshold of "
    "10% risk at 5 years to guide primary prevention ICD implantation in patients "
    "with DCM and LMNA variants', while 'a recent study validating the LMNA-risk "
    "VTA calculator overestimated arrhythmic risk when using >=7% predicted "
    "5-year risk as threshold (specificity 26%, C-statistic 0.85), despite a high "
    "sensitivity'. The 2022 guideline itself (episode ehac262, not the declared "
    "ehad194) states in chk_049_06_73aaf57c that 'In patients with a 5-year "
    "estimated risk >=10% and a manifest cardiac phenotype (NSVT, LVEF < 50%, or "
    "AV conduction delay), a primary prevention ICD implantation should be "
    "considered'. No node attaches a class-graded action to a threshold of this "
    "calculator's output, and the two thresholds are not the same number: report "
    "the value with its horizon and read no category off it."
)

# Precision 2 and horizon `5y` stay as Appendix A sets them. `bands` is
# `NoBandsPublished` because no ESC node prints strata for this score (see the
# module docstring); `actions` is omitted (null) because no node attaches a
# clinical action to a threshold of this measure either, and design §7 admits an
# `Action` only with a source node behind it.
VTA_RISK_5Y = MeasureSpec(
    key="vta_risk_5y",
    label="5-year risk of life-threatening ventricular tachyarrhythmias",
    unit="percent",
    direction="higher_is_worse",
    horizon="5y",
    outcome="life_threatening_ventricular_tachyarrhythmia",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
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

    Returns one measure, `vta_risk_5y`, as a number with no published risk
    categories: ESC names the score and instructs clinicians to use it, and
    discusses a 10%-at-5-years threshold and a >=7% cut-off that validation found
    overestimating risk, but never sorts patients into strata built on its output.
    Every call therefore carries the base's standing warning against assigning a
    category and this module's standing `guideline_gap` naming those two
    competing thresholds. No ICD action is attached to a threshold of this score
    either, so `actions` is null; see the module docstring.
    """

    # Task 29 ran the design §16 procedure over `ehad194`, and Task 5 decided what
    # to do with its finding. `tbl_ehad194-T21` ("High-risk genotypes and
    # associated predictors of sudden cardiac death") is still the definition node:
    # its LMNA row states what this score produces - "Estimated 5-year risk of
    # life-threatening arrhythmia using LMNA risk score
    # (https://lmna-risk-vta.fr)". `bands` is now null rather than a PubMed string:
    # that string named no node, and the floors behind it are published by the
    # score's own paper, which `primary_publication` carries. `recommendation`
    # gained the two nodes that state ESC's actual position - the instruction to
    # use the score and the threshold discussion - and says which guideline the 10%
    # belongs to.
    guideline = Guideline(
        episode="ehad194",
        definition="tbl_ehad194-T21",
        recommendation=(
            "tbl_ehad194-ILT26 (Class IIa, Level C): an ICD should be considered "
            "in patients with NDLVC with a genotype associated with high SCD risk "
            "and LVEF >35% in the presence of additional risk factors (see Table "
            "21); tbl_ehad194-T21 lists the LMNA risk score among the predictors, "
            "with no threshold and no class of its own. The 2022 VA/SCD guideline "
            "does grade a 5-year-risk threshold for this genotype - "
            "tbl_ehac262-ILT28, Class IIa, Level B: an ICD should be considered in "
            "patients with a 5-year estimated risk >=10% and a manifest cardiac "
            "phenotype - but that row is conditioned on the genotype and phenotype, "
            "not on this calculator's output, so it is not this measure's action "
            "ladder. The guideline's own "
            "instruction about this score is chk_074_02_2ac60757: 'For some "
            "high-risk genotypes (e.g. LMNA [https://lmna-risk-vta.fr]), "
            "gene-specific ... risk-prediction scores have been developed that "
            "consider genotype characteristics and additional phenotypic "
            "features. Where such scores are available, they should be used to "
            "guide primary prevention ICD implantation' - an endorsement of using "
            "the score, with no class or level attached, pointing at "
            "fig_ehad194-f17, whose flowchart routes a high-risk gene through "
            "'Gene specific risk assessment' (footnote: 'See Table 21') to 'ICD "
            "(Class IIa/IIb)' under 'Strength of recommendation depends on gene "
            "and context'. chk_068_05_0e064e24 is where this episode weighs "
            "numbers: the 2022 VA/SCD guideline 'suggested a higher threshold of "
            "10% risk at 5 years to guide primary prevention ICD implantation in "
            "patients with DCM and LMNA variants', and 'a recent study validating "
            "the LMNA-risk VTA calculator overestimated arrhythmic risk when "
            "using >=7% predicted 5-year risk as threshold (specificity 26%, "
            "C-statistic 0.85), despite a high sensitivity'. No ehad194 node "
            "attaches a class-graded action to a threshold of this calculator's "
            "output. The episode does condition ICDs on a predicted 5-year risk - "
            "fig_ehad194-f16 routes an HCM patient at >=4 to <6% to 'ICD (Class "
            "IIb)' and at >=6% to 'ICD (Class IIa)', and chk_068_05_0e064e24 "
            "restates the 10% rule inside ehad194 - but those numbers are HCM "
            "Risk-SCD's and a generic DCM threshold, not this score's output. The "
            "only recommendation-grade statement keyed to a threshold of a "
            "laminopathy calculator's own output belongs to the 2022 VA/SCD "
            "guideline, episode ehac262, not to the declared ehad194: "
            "chk_049_06_73aaf57c, 'In "
            "patients with a 5-year estimated risk >=10% and a manifest cardiac "
            "phenotype (NSVT, LVEF < 50%, or AV conduction delay), a primary "
            "prevention ICD implantation should be considered'"
        ),
        primary_publication=(
            "Wahbi K, Ben Yaou R, Gandjbakhch E, et al. Development and validation "
            "of a new risk prediction score for life-threatening ventricular "
            "tachyarrhythmias in laminopathies. Circulation 2019;140(4):293-302. "
            "doi:10.1161/CIRCULATIONAHA.118.039410. PMID 31155932."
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
            "(laminopathies). The result is one measure, vta_risk_5y, a "
            "percentage with no published risk categories: the 2023 ESC "
            "cardiomyopathy guideline names the score and says such scores "
            "should be used to guide primary prevention ICD implantation, but "
            "publishes no strata for it and attaches no ICD action to a "
            "threshold of its output, so no bands and no actions are reported. "
            "Each result carries a guideline_gap disclosure that the thresholds "
            "ESC does discuss - 10% at 5 years, and a >=7% cut-off that "
            "validation found overestimating risk - are not settled."
        )

    def get_input_model(self) -> type[LmnaRiskVtaInput]:
        return LmnaRiskVtaInput

    def _compute(self, validated_input: LmnaRiskVtaInput) -> Computation:
        """Compute the LMNA-Risk VTA 5-year risk from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same coefficient table, the same prognostic-index sum, the same Cox form
        `1 - 0.8884505 ** exp(index)` and the same `* 100.0`. Not handed over are
        the `round(risk_percentage, 2)`, which the base applies at this measure's
        declared 2 dp precision (design §10.1), and `_get_risk_level` with the
        band triple it produced, deleted because no categories are published for
        this score. The only warning recorded is the standing `guideline_gap`
        about the two competing ESC thresholds; every input field is required, so
        nothing is defaulted, imputed, capped or clamped here.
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

        return Computation(
            values={"vta_risk_5y": risk_percentage},
            warnings=[Warning(code="guideline_gap", message=_THRESHOLD_GAP)],
        )