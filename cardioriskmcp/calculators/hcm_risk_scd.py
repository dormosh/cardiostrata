"""HCM Risk-SCD calculator implementation.

Estimates the 5-year risk of sudden cardiac death in patients ≥16 years
of age with hypertrophic cardiomyopathy (HCM) after their initial evaluation.

One measure is returned: `scd_risk_5y`, the 5-year SCD risk in percent at 2 dp,
banded `low` (<4%) / `intermediate` (4-<6%) / `high` (≥6%). The deleted
`_get_risk_level` banded the **unrounded** value while displaying
`round(risk_percentage, 2)`, so a raw 3.9988% printed `4.0` and reported `low` —
a payload contradicting its own `band_thresholds`. The base rounds first and then
bands, which is the correction design §6.3.1; the migration sweep found 87 such
band-only moves on a 126,720-call grid, all of them upward.

The ICD guidance this score feeds is stated per band, and the envelope's action
ladder is escalation-only (design §7: `Measure.actions` lists the actions whose
threshold the value has crossed). So the two closed rungs carry their action —
`at_least=4.0` "ICD may be considered" and `at_least=6.0` "ICD should be
considered" — and the open `low` rung carries none, because a floor of 0.0 for
"ICD generally not indicated" would be crossed by every patient and would put
that sentence in front of a high-risk patient's "ICD should be considered". A
low-risk patient therefore gets `actions: []`: this measure has an action ladder
and this value crossed none of it, which is a different claim from `actions:
null` (no ladder published at all). "ICD generally not indicated" stays in the
calculator description, where static guidance belongs.

Reference:
    O'Mahony C, Jichi F, Pavlou M, Monserrat L, Anastasakis A, Rapezzi C,
    Biagini E, Gimeno JR, Limongelli G, McKenna WJ, Omar RZ, Elliott PM, on
    behalf of the ESC Working Group on Myocardial and Pericardial Diseases.
    A novel clinical risk prediction model for sudden cardiac death in
    hypertrophic cardiomyopathy (HCM Risk-SCD). Eur Heart J
    2014;35(30):2010-2020. doi:10.1093/eurheartj/eht439. PMID 24126876.
    (Corrected 2026-12-24: the model is the ESC working group's, published in
    the European Heart Journal; an earlier draft of this docstring named a
    different author and journal, which is not what the coefficients come from.)
"""

import math
from typing import Dict

from pydantic import Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    Derivation,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Action, Guideline

# Model coefficients from the published algorithm
_HCM_RISK_SCD_COEFFICIENTS: Dict[str, float] = {
    "max_wall_thickness": 0.15939858,
    "max_wall_thickness_sq": -0.00294271,
    "la_diameter": 0.0259082,
    "max_lvot_gradient": 0.00446131,
    "family_history_scd": 0.4583082,
    "nsvt": 0.82639195,
    "unexplained_syncope": 0.71650361,
    "age": -0.01799934,
}

# Baseline survival constant
_BASELINE_SURVIVAL = 0.998

# Maximum wall thickness cap used in the model
_MAX_WALL_THICKNESS_CAP = 35


class HcmRiskScdInput(CalculatorInput):
    """Input model for HCM Risk-SCD calculator.

    Valid for patients aged 16-115 years with hypertrophic cardiomyopathy.
    """

    age: int = Field(
        ...,
        ge=16,
        le=115,
        title="Age at evaluation",
        description="Age at evaluation in years (16-115)",
        json_schema_extra={"units": "years"},
    )
    max_wall_thickness: float = Field(
        ...,
        gt=0,
        title="Maximum wall thickness",
        description="Maximum wall thickness in mm",
        json_schema_extra={"units": "mm"},
    )
    la_diameter: float = Field(..., gt=0, title="Left atrial diameter", description="Left atrial diameter in mm", json_schema_extra={"units": "mm"})
    max_lvot_gradient: float = Field(
        ...,
        ge=0,
        title="Maximal LVOT gradient",
        description="Maximal LVOT gradient in mmHg",
        json_schema_extra={"units": "mmHg"},
    )
    family_history_scd: bool = Field(
        ...,
        title="Family history of sudden cardiac death",
        description="Family history of SCD: >1 first-degree relative <40 years with SCD, "
                    "or SCD in any relative with confirmed HCM at any age"
    )
    nsvt: bool = Field(
        ...,
        title="Non-sustained ventricular tachycardia",
        description="Non-sustained ventricular tachycardia: ≥3 consecutive ventricular beats "
                    "at ≥120 bpm and <30s on Holter monitoring"
    )
    unexplained_syncope: bool = Field(
        ...,
        title="Unexplained syncope",
        description="History of unexplained syncope at or prior to evaluation"
    )


# ── Measure declaration (design §6.1, §7, §10.2; plan Appendix A) ────────────

# Appendix A: `low`/None · `intermediate`/4.0 · `high`/6.0, precision 2, horizon
# `5y`. Both floors are reachable values on the 2 dp grid, so the generated
# boundary probes land on them (design §6.3). The guideline states the rungs as
# <4 / 4-6 / ≥6, and `at_least` is inclusive, so `intermediate` runs 4.0 up to
# but not including 6.0 and `high` starts at 6.0 — the same partition the deleted
# `_get_risk_level` implemented, now applied to the rounded value (§6.3.1).
#
# The two actions sit on the two closed band floors. The open `low` rung gets no
# action: `select_actions` is cumulative, so an `at_least=0.0` "ICD generally not
# indicated" would be crossed by every patient in the corpus (§7). Task 29
# confirmed both floors and both classes against `fig_ehad194-f16`, the ICD flow
# chart for HCM: "Low risk (5-year risk <4%) — If >=1 clinical risk factors -> ICD
# (Class IIb)", "Intermediate risk (5-year risk >=4 to <6%) -> ICD (Class IIb)",
# "High risk (5-year risk >=6%) -> ICD (Class IIa) (shared decision making)". The
# low rung's own action is conditional on a clinical risk factor (extensive LGE
# >15% on CMR; LVEF <50%), not on this measure's value, so it cannot hang off an
# `at_least` floor either.
SCD_RISK_5Y = MeasureSpec(
    key="scd_risk_5y",
    label="5-year risk of sudden cardiac death",
    unit="percent",
    direction="higher_is_worse",
    horizon="5y",
    outcome="sudden_cardiac_death",
    precision=2,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=4.0),
            Band(slug="high", at_least=6.0),
        ]
    ),
    actions=[
        Action(
            at_least=4.0,
            action="ICD may be considered",
            source="fig_ehad194-f16",
            # Figure 16 prints "ICD (Class IIb)" in the >=4% to <6% box and
            # "(Class IIa)" at >=6%, with no level of evidence anywhere on the
            # flow chart. The class is copied; the level is left unset rather
            # than completed from a table that does not grade this branch.
            clazz="IIb",
        ),
        Action(
            at_least=6.0,
            action="ICD should be considered",
            source="fig_ehad194-f16",
            clazz="IIa",
        ),
    ],
)


class HcmRiskScdCalculator(BaseCalculator[HcmRiskScdInput]):
    """HCM Risk-SCD calculator for sudden cardiac death risk in hypertrophic cardiomyopathy.

    Estimates the 5-year risk of sudden cardiac death in patients ≥16 years
    of age with hypertrophic cardiomyopathy after their initial evaluation, and
    returns it as one measure, `scd_risk_5y`.

    Risk categories and the ICD guidance each one feeds, from the 2023 ESC
    cardiomyopathy guideline (episode `ehad194`, flow chart `fig_ehad194-f16`):
    - Low risk (<4%): no ICD action from the score alone; the flow chart adds
      Class IIb when >=1 clinical risk factor (extensive LGE >15% on CMR, or
      LVEF <50%) is present
    - Intermediate risk (4 to <6%): ICD may be considered (Class IIb)
    - High risk (>=6%): ICD should be considered (Class IIa)

    The first line is guidance about the band, not an assertion about this
    patient, so it lives here rather than in `Measure.actions`; see the module
    docstring for why the envelope cannot carry it as an action.
    """

    # Task 29 read the episode. `fig_ehad194-f16` is the node that prints the
    # <4 / >=4 to <6 / >=6 categories and the ICD class attached to each, so it is
    # both the bands node and the recommendation node; `ehad194` has no
    # primary-prevention ICD recommendations table for HCM - `tbl_ehad194-ILT23`
    # carries secondary prevention only (Class I, Level B). `chk_062_13_d51a88dc`
    # is where the score itself is named and described ("The 2014 ESC Guidelines
    # ... recommended a risk-prediction model - HCM Risk-SCD
    # (https://qxmd.com/calculate/calculator_303/hcm-risk-scd) - that provides
    # individualized, quantitative risk estimates"), so it is the definition node.
    guideline = Guideline(
        episode="ehad194",
        definition="chk_062_13_d51a88dc",
        bands="fig_ehad194-f16",
        recommendation=(
            "fig_ehad194-f16 prints a class at each stratum (Class IIb at 5-year "
            "risk >=4 to <6%; Class IIa at >=6%; and Class IIb in the <4% box when "
            ">=1 clinical risk factor is present), with no level of evidence "
            "anywhere on the flow chart. The graded version of the same ladder, "
            "with levels, is in the 2022 VA/SCD guideline: tbl_ehac262-ILT30 "
            "(Class I, Level C: 'the 5-year risk of SCD is assessed at first "
            "evaluation and at 1-3-year intervals'; Class IIa, Level B at >=6%; "
            "Class IIb, Level B at >=4 to <6%). ehad194's only graded HCM row, "
            "tbl_ehad194-ILT23 (Class I, Level B), is secondary prevention. No node "
            "assigns a class to the act of using the score."
        ),
        # The coefficients are the ESC working group's own model, printed in the
        # article below and then reproduced in `ehad194`; the guideline names the
        # tool without re-printing its seven coefficients, so the paper is declared
        # as the source of the numbers this module implements.
        primary_publication=(
            "O'Mahony C, Jichi F, Pavlou M, et al, on behalf of the ESC Working "
            "Group on Myocardial and Pericardial Diseases. A novel clinical risk "
            "prediction model for sudden cardiac death in hypertrophic "
            "cardiomyopathy (HCM Risk-SCD). Eur Heart J 2014;35(30):2010-2020. "
            "doi:10.1093/eurheartj/eht439. PMID 24126876."
        ),
    )
    measures = (SCD_RISK_5Y,)
    headline = "scd_risk_5y"

    @property
    def name(self) -> str:
        return "hcm_risk_scd"

    @property
    def description(self) -> str:
        return (
            "HCM Risk-SCD estimates the 5-year risk of sudden cardiac death "
            "in patients aged 16-115 years with hypertrophic cardiomyopathy "
            "after their initial evaluation. The result is one measure, "
            "scd_risk_5y, banded low (<4%) / intermediate (4-6%) / high (>=6%), "
            "and the ICD guidance that goes with the two upper bands is reported "
            "as actions on that measure: at 4 to <6% an ICD may be considered "
            "(Class IIb, as Figure 16 prints it) and at >=6% it should be "
            "considered (Class IIa). Below 4% the figure splits on clinical risk "
            "factors, not on the percentage alone: a patient under 4% who still "
            "has >=1 clinical risk factor is routed to 'ICD (Class IIb)' too, so "
            "the low band carries no blanket statement here - an ICD is generally "
            "not indicated below 4% only when no clinical risk factor is present."
        )

    def get_input_model(self) -> type[HcmRiskScdInput]:
        return HcmRiskScdInput

    def _compute(self, validated_input: HcmRiskScdInput) -> Computation:
        """Compute the HCM Risk-SCD 5-year risk from validated input.

        The arithmetic is byte-for-byte what `_calculate_from_validated` did: the
        same wall-thickness cap, the same coefficient table, the same prognostic
        index sum, the same `1 - 0.998 ** exp(index)` survival complement and the
        same `* 100`. What leaves is the `round(risk_percentage, 2)` and
        `_get_risk_level`, because the base rounds to this measure's declared 2 dp
        precision and bands the rounded value (design §10.1, §6.3.1). The cap is
        the one disclosure this model carries, and it is ledged as a derivation on
        `max_wall_thickness` only when it bites (design §6.3, spec §2 decision C).
        """
        # Cap max wall thickness at 35mm per the model specification
        mwt = min(validated_input.max_wall_thickness, _MAX_WALL_THICKNESS_CAP)

        # Calculate prognostic index
        c = _HCM_RISK_SCD_COEFFICIENTS
        prognostic_index = (
            c["max_wall_thickness"] * mwt
            + c["max_wall_thickness_sq"] * (mwt ** 2)
            + c["la_diameter"] * validated_input.la_diameter
            + c["max_lvot_gradient"] * validated_input.max_lvot_gradient
            + c["family_history_scd"] * int(validated_input.family_history_scd)
            + c["nsvt"] * int(validated_input.nsvt)
            + c["unexplained_syncope"] * int(validated_input.unexplained_syncope)
            + c["age"] * validated_input.age
        )

        # Calculate 5-year risk of SCD
        risk_scd_5yr = 1 - (_BASELINE_SURVIVAL ** math.exp(prognostic_index))
        risk_percentage = risk_scd_5yr * 100

        return Computation(
            values={"scd_risk_5y": risk_percentage},
            derivations=self._wall_thickness_cap_derivation(validated_input),
        )

    @staticmethod
    def _wall_thickness_cap_derivation(
        validated_input: HcmRiskScdInput,
    ) -> dict[str, Derivation]:
        """Ledger the model's wall-thickness cap when it bites (design §6.3, spec §2 C).

        The cap is part of the published model, so it stays a clamp rather than a
        validation error, but a caller whose input was reduced must be able to see
        that the number came from 35 mm and not from their own value. The cap is on
        an *input*, so the ledger's `used_value` is the capped number and the
        derivation prose is the reason — a `model_capped_value` Assumption beside
        that row would state one fact twice. `unit` stays unset: the supply scale
        is the field's declared mm, only the quantity moved.
        """
        if validated_input.max_wall_thickness <= _MAX_WALL_THICKNESS_CAP:
            return {}
        return {
            "max_wall_thickness": Derivation(
                used_value=_MAX_WALL_THICKNESS_CAP,
                used_unit="mm",
                derivation=(
                    f"max_wall_thickness {validated_input.max_wall_thickness:g} mm "
                    f"was capped at {_MAX_WALL_THICKNESS_CAP} mm before the "
                    "prognostic index was computed, as the published HCM Risk-SCD "
                    "model specifies; a thickness above the cap does not raise the "
                    "reported risk."
                ),
            )
        }