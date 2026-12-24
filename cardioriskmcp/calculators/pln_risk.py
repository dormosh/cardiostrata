"""PLN R14del Risk Calculator implementation.

Estimates the 5-year risk of sustained ventricular arrhythmias in patients
without prior sustained VA who carry the pathogenic PLN (Phospholamban)
p.Arg14del founder variant.

One measure is returned: `arrhythmic_event_risk_5y`, the 5-year sustained-VA risk
in percent at 2 dp, with no published risk categories. It is declared
`NoBandsPublished`, so the base emits the design §6.6 standing warning on every
call, and the module adds its own standing `guideline_gap`. The
`low` / `intermediate` / `high` `BandLadder` this module carried, with its 5%
and 15% floors, is deleted: no node in any ESC episode prints those floors, and
they are not the numbers the corpus weighs for any variant-specific score. The
decisive evidence is the coincidence itself - `lmna_risk_vta` carried the
identical pair for a different instrument from a different paper, which the 2026-10
grounding audit for this module (§4 and §6.2, kept in git history at tag v0.3.0) reads
as copying rather than
as two publications agreeing. What ESC does put numbers against is the sibling
LMNA score: `ehad194` `chk_068_05_0e064e24` weighs "a higher threshold of 10% risk
at 5 years to guide primary prevention ICD implantation in patients with DCM and
LMNA variants" and reports that "a recent study validating the LMNA-risk VTA
calculator overestimated arrhythmic risk when using >=7% predicted 5-year risk as
threshold (specificity 26%, C-statistic 0.85), despite a high sensitivity". A
threshold that ESC cites as overestimating risk is not a category boundary, and
for PLN nothing comparable exists.

ESC's statement about this calculator is an endorsement of using it, not a
stratification of it, and it is the same sentence that endorses LMNA:
`chk_074_02_2ac60757` names `https://plnriskcalculator.shinyapps.io/final_shiny`
as the variant-specific score and says "Where such scores are available, they
should be used to guide primary prevention ICD implantation", with no class
attached. The class-graded ICD rule in this episode, `tbl_ehad194-ILT26` (Class
IIa, Level C), keys on genotype, LVEF >35% and additional risk factors, and
`tbl_ehad194-T21` names the score without printing a cut-off, so `actions` stays
null: no node attaches a class-graded action to a threshold of this calculator's
output. The only corpus statement that conditions an ICD on a predicted 5-year
risk belongs to another guideline - `ehac262` `chk_049_06_73aaf57c`, "In patients
with a 5-year estimated risk >=10% and a manifest cardiac phenotype (NSVT, LVEF <
50%, or AV conduction delay), a primary prevention ICD implantation should be
considered" - and it is about LMNA, so its 10% is not a PLN boundary.

`chk_074_02_2ac60757` closes with the in-text cross-reference `(ehad194-F12)`. The
figure node carrying the cited caption is `fig_ehad194-f17`, the DCM/NDLVC ICD
implantation flowchart, which routes a "High-risk gene" through "Gene specific
risk assessment" (its footnote: "See Table 21") to "ICD (Class IIa/IIb)" under
"Strength of recommendation depends on gene and context"; `fig_ehad194-f12` is the
left ventricular outflow tract obstruction protocol and says nothing about this
score. The declaration cites f17, the figure the sentence points at.

The arithmetic is untouched; only `_get_risk_level` and its band triple are gone.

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
from cardioriskmcp.core.declaration import MeasureSpec, NoBandsPublished
from cardioriskmcp.core.envelope import Guideline, Warning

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


# ── Measure declaration (design §6.1, §6.6, §7, §10.2) ───────────────────────

# The source-specific half of the design §6.6 standing warning the base emits for
# this measure. ESC names this calculator and its URL, endorses using such scores,
# and nowhere sorts variant-specific scores into strata; the only thresholds it
# weighs for the family are LMNA's - a 10% 5-year risk and a >=7% cut-off
# validation found overestimating - and neither is a published PLN category.
_NO_BANDS_REASON = (
    "the 2023 ESC cardiomyopathy guideline names this calculator and says such "
    "scores should be used to guide primary prevention ICD implantation, and "
    "discusses thresholds for the sibling LMNA score - a 10% 5-year risk and a "
    ">=7% predicted 5-year risk that validation found overestimating arrhythmic "
    "risk - but never publishes risk categories for PLN"
)

# The competing thresholds and the overestimation finding, on every result: a
# limitation of how a variant-specific percentage may be read, not a fact about
# this patient, so it is a standing disclosure (the shape `reveal2`,
# `reveal2_lite` and `rcri` use). Node ids render into printed names in the
# payload (design §16).
_THRESHOLD_GAP = (
    "the corpus publishes no threshold for this score at all, and the only "
    "numeric cut-offs it weighs for a variant-specific cardiomyopathy score are "
    "LMNA's. chk_068_05_0e064e24 records that the 2022 VA/SCD guideline "
    "'suggested a higher threshold of 10% risk at 5 years to guide primary "
    "prevention ICD implantation in patients with DCM and LMNA variants' and that "
    "'a recent study validating the LMNA-risk VTA calculator overestimated "
    "arrhythmic risk when using >=7% predicted 5-year risk as threshold "
    "(specificity 26%, C-statistic 0.85), despite a high sensitivity'. The 2022 "
    "guideline itself (episode ehac262, not the declared ehad194) states in "
    "chk_049_06_73aaf57c that 'In patients with a 5-year estimated risk >=10% and "
    "a manifest cardiac phenotype (NSVT, LVEF < 50%, or AV conduction delay), a "
    "primary prevention ICD implantation should be considered'. Those two "
    "thresholds compete, the lower one overestimates risk, and neither is a PLN "
    "boundary: report the value with its horizon and read no category off it."
)

# Precision 2 and horizon `5y` stay as Appendix A sets them. `bands` is
# `NoBandsPublished` because no ESC node prints strata for this score (see the
# module docstring); `actions` is omitted (null) because no node attaches a
# clinical action to a threshold of this measure either, and design §7 admits an
# `Action` only with a source node behind it.
ARRHYTHMIC_EVENT_RISK_5Y = MeasureSpec(
    key="arrhythmic_event_risk_5y",
    label="5-year risk of sustained ventricular arrhythmia",
    unit="percent",
    direction="higher_is_worse",
    horizon="5y",
    outcome="sustained_ventricular_arrhythmia",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)


class PlnRiskCalculator(BaseCalculator[PlnRiskInput]):
    """PLN R14del Risk Calculator for sustained ventricular arrhythmia risk.

    Estimates the 5-year risk of sustained ventricular arrhythmias in patients
    without prior sustained VA who carry the pathogenic PLN p.Arg14del
    founder variant, and returns it as one measure, `arrhythmic_event_risk_5y`,
    as a number with no published risk categories.

    ESC names this calculator and says such scores should be used to guide
    primary prevention ICD implantation, but publishes no strata for it and
    attaches no ICD action to a threshold of its output; the only thresholds the
    corpus weighs for a variant-specific score are LMNA's, a 10% 5-year risk and
    a >=7% cut-off that validation found overestimating risk. Every call
    therefore carries the base's standing warning against assigning a category
    and this module's standing `guideline_gap` naming those thresholds; see the
    module docstring.
    """

    # Task 29 ran the design §16 procedure over `ehad194`, and Task 5 decided what
    # to do with its finding. `tbl_ehad194-T21` is still the definition node: its
    # PLN row states what this score produces - "Estimated 5-year risk of
    # life-threatening arrhythmia using PLN risk score
    # (https://plnriskcalculator.shinyapps.io/final_shiny)". `bands` is now null
    # rather than a PubMed string: that string named no node, and the floors
    # behind it are published by the score's own paper, which `primary_publication`
    # carries. `recommendation` gained the sentence that endorses using the score
    # and the threshold discussion that shows what ESC does and does not settle.
    guideline = Guideline(
        episode="ehad194",
        definition="tbl_ehad194-T21",
        recommendation=(
            "tbl_ehad194-ILT26 (Class IIa, Level C): an ICD should be considered "
            "in patients with NDLVC with a genotype associated with high SCD risk "
            "and LVEF >35% in the presence of additional risk factors (see Table "
            "21); tbl_ehad194-T21 lists the PLN risk score among the predictors, "
            "with no threshold and no class of its own. The guideline's own "
            "instruction about this score is chk_074_02_2ac60757, which puts PLN "
            "and LMNA in one sentence: 'For some high-risk genotypes (e.g. LMNA "
            "[https://lmna-risk-vta.fr]), gene-specific (or, in the case of the "
            "PLN p.Arg14del variant, variant-specific "
            "[https://plnriskcalculator.shinyapps.io/final_shiny]) risk-prediction "
            "scores have been developed that consider genotype characteristics and "
            "additional phenotypic features. Where such scores are available, they "
            "should be used to guide primary prevention ICD implantation' - an "
            "endorsement of using the score, with no class or level attached, "
            "pointing at fig_ehad194-f17, whose flowchart routes a high-risk gene "
            "through 'Gene specific risk assessment' (footnote: 'See Table 21') to "
            "'ICD (Class IIa/IIb)' under 'Strength of recommendation depends on "
            "gene and context'. chk_068_05_0e064e24 shows what ESC settles with "
            "numbers, and it is about the sibling LMNA score, not this one: the "
            "2022 VA/SCD guideline 'suggested a higher threshold of 10% risk at 5 "
            "years to guide primary prevention ICD implantation in patients with "
            "DCM and LMNA variants', and 'a recent study validating the LMNA-risk "
            "VTA calculator overestimated arrhythmic risk when using >=7% "
            "predicted 5-year risk as threshold (specificity 26%, C-statistic "
            "0.85), despite a high sensitivity'. No ehad194 node attaches a "
            "class-graded action to a threshold of this calculator's output. The "
            "episode does condition ICDs on a predicted 5-year risk - "
            "fig_ehad194-f16 routes an HCM patient at >=4 to <6% to 'ICD (Class "
            "IIb)' and at >=6% to 'ICD (Class IIa)' - but those numbers are HCM "
            "Risk-SCD's, not this score's. The only recommendation-grade statement "
            "keyed to a threshold of a genetic calculator's own output belongs to "
            "the 2022 VA/SCD guideline, episode ehac262, not to the declared "
            "ehad194: chk_049_06_73aaf57c, 'In patients with a 5-year "
            "estimated risk >=10% and a manifest cardiac phenotype (NSVT, LVEF < "
            "50%, or AV conduction delay), a primary prevention ICD implantation "
            "should be considered' - an LMNA statement, with no PLN equivalent "
            "anywhere in the corpus"
        ),
        primary_publication=(
            "Verstraelen TE, van Lint FHM, Bosman LP, et al. Prediction of ventricular "
            "arrhythmia in phospholamban p.Arg14del mutation carriers: reaching the "
            "frontiers of individual risk prediction. Eur Heart J 2021;42(29):2842-"
            "2850. doi:10.1093/eurheartj/ehab294. PMID 34113975."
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
            "is one measure, arrhythmic_event_risk_5y, a percentage with no "
            "published risk categories: the 2023 ESC cardiomyopathy guideline "
            "names the calculator and says such scores should be used to guide "
            "primary prevention ICD implantation, but publishes no strata for it "
            "and attaches no ICD action to a threshold of its output, so no bands "
            "and no actions are reported. Each result carries a guideline_gap "
            "disclosure that the only thresholds ESC weighs for a "
            "variant-specific score are LMNA's - 10% at 5 years, and a >=7% "
            "cut-off that validation found overestimating risk."
        )

    def get_input_model(self) -> type[PlnRiskInput]:
        return PlnRiskInput

    def _compute(self, validated_input: PlnRiskInput) -> Computation:
        """Compute the PLN R14del 5-year VA risk from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same coefficient table, the same `math.log(pvc_burden)` term, the same
        intercept, the same Cox form `1 - 0.965 ** exp(index)` and the same
        `* 100`. Not handed over are the `round(risk_percentage, 2)`, which the
        base applies at this measure's declared 2 dp precision (design §10.1), and
        `_get_risk_level` with the band triple it produced, deleted because no
        categories are published for this score. The only warning recorded is the
        standing `guideline_gap` about the thresholds ESC does discuss; every field
        is required, `pvc_burden > 0` is enforced by the input model so the
        logarithm is defined, and nothing is defaulted, imputed, capped or clamped
        here.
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

        return Computation(
            values={"arrhythmic_event_risk_5y": risk_percentage},
            warnings=[Warning(code="guideline_gap", message=_THRESHOLD_GAP)],
        )