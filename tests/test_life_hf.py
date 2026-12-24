"""Tests for the LIFE-HF HFrEF risk calculator (migrated to the result envelope).

Verification strategy: every golden number in this file is transcribed from the
primary publication (Burger PM et al., Eur J Heart Fail 2023;25:1962-1975 —
PMID 37691140) and its Supplementary Material, not produced by the
implementation under test. Three independent anchors are pinned:

1. `TestPublishedLifetable` - the worked example lifetable in Supplementary
   Table S6, which is published *with* the patient profile that generated it
   (exemplar patient B, caption of the Table S6 excerpt). All 26 printed rows:
   interval CV-death risk, interval non-CV-death risk, interval overall
   survival probability, cumulative all-cause mortality and cumulative overall
   survival.
2. `TestFigureS13Exemplars` - all three Figure S13 exemplar patients, whose
   current and on-quadruple-therapy 2-/5-year risks, absolute risk reductions
   and median event-free ages are printed in the figure panels.
3. `TestTableS12BaselineSurvivals` - the 660 baseline survival values checked against
   `tests/fixtures/life_hf_s12.json`, the fixture that script produced (the extractor
   is in git history at tag v0.3.0: `git show v0.3.0:scripts/parse_life_hf_supplement.py`).
   Those same three core columns were
   independently cross-checked bit-for-bit against the third-party R arrays in
   resplab/papercode (LIFE-HF/Rcode_lifehf_val_guideit.R @ 935dcbf); see §0.1 of the
   design note, kept in git history at tag v0.3.0. That R code is NOT used as a golden
   source for behaviour: it adds the regional term instead of subtracting it
   and uses a multiplicative lifetable in its mortality function.

The remaining classes pin the therapy rules (Supplementary Table S7 and
Methods S7), the regional and real-world recalibration (Tables S13/S18), the
input guards, and the envelope contract itself.

Migration notes (plan 2026-10-10, Task 11). Every expected number carries over
verbatim from the pre-envelope assertions (design §17.1): `result.score` at
`years=Y` becomes `assert_value(result, "hf_hosp_or_death_risk_Yy", ...)`, and
the assertions whose old tolerance spanned a grid step (the paper subtracts two
rounded medians for `gained_event_free_years`; patient B's 5-year residual
prints 41.9% where the model gives 42.0%) keep their `pytest.approx` tolerance
verbatim through `get_measure(...).value`. What changed is the shape: the two
risk families now carry every published horizon (1-10 years and lifetime) as
measures on every call, and the `_on_proposed_regimen` family plus
`absolute_risk_reduction_pct` and `gained_event_free_years` is OMITTED when no
proposal was supplied — the old `None` fields become absent keys, matching that
family's pre-migration name (`test_proposal_fields_absent_by_default`).
"""

import json
import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.life_hf import (
    INTERVALS_PER_YEAR,
    INTERVAL_YEARS,
    MAX_AGE,
    MAX_AGE_INPUT,
    MIN_AGE,
    N_INTERVALS,
    _BASELINE_3M_SURVIVAL_CV_DEATH,
    _BASELINE_3M_SURVIVAL_CV_DEATH_OR_HFH,
    _BASELINE_3M_SURVIVAL_NON_CV_DEATH,
    _lifetable_null_reason,
    _linear_predictors,
    _NO_BANDS_REASON,
    _Regimen,
    _run_lifetable,
    AddOnTherapy,
    LifeHfCalculator,
    LifeHfInput,
    NyhaClass,
    RaasTherapy,
    Region,
)
from tests.helpers.envelope import (
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)


# ── The paper's three exemplar patients (Figure S13, all Western Europe) ─────

PATIENT_A = {
    "age": 55, "sex": "male", "nyha_class": "ii", "prior_hf_hospitalization": True,
    "diabetes": False, "extracardiac_vascular_disease": False, "lvef": 40,
    "systolic_bp": 120, "ntprobnp": 1000, "egfr": 80, "region": "western_europe",
}
PATIENT_B = {
    "age": 72, "sex": "male", "nyha_class": "iii", "prior_hf_hospitalization": True,
    "diabetes": False, "extracardiac_vascular_disease": False, "lvef": 30,
    "systolic_bp": 120, "ntprobnp": 3500, "egfr": 60, "region": "western_europe",
}
PATIENT_C = {
    "age": 80, "sex": "female", "nyha_class": "iii", "prior_hf_hospitalization": True,
    "diabetes": True, "extracardiac_vascular_disease": True, "lvef": 20,
    "systolic_bp": 100, "ntprobnp": 6000, "egfr": 40, "region": "western_europe",
}

# The regimen every exemplar is stated to be on, which is also the model's
# assumed background, so the defaults must reproduce the published numbers.
QUADRUPLE_PROPOSAL = {
    "proposed_raas_therapy": "arni",
    "proposed_add_on_therapies": ["mra", "sglt2_inhibitor"],
}

# Supplementary Table S6: (interval start age, interval CV-death risk %,
# interval non-CV-death risk %, interval overall survival probability,
# cumulative all-cause mortality %, cumulative overall survival probability).
# Rows are printed at 2 dp for the interval risks and 1 dp for the cumulative
# mortality; the ellipsis rows the paper omits are simply absent here.
TABLE_S6_ROWS = [
    (72.00, 1.65, 0.84, 0.975, 0.0, 1.0),
    (72.25, 1.66, 0.84, 0.975, 2.5, 0.975),
    (72.75, 1.68, 0.86, 0.975, 7.3, 0.927),
    (73.00, 1.69, 0.87, 0.974, 9.7, 0.903),
    (73.25, 1.70, 0.87, 0.974, 12.0, 0.880),
    (73.75, 1.72, 0.89, 0.974, 16.5, 0.835),
    (74.00, 1.73, 0.90, 0.974, 18.7, 0.813),
    (74.25, 1.73, 0.91, 0.974, 20.8, 0.792),
    (74.75, 1.75, 0.93, 0.973, 24.9, 0.751),
    (75.00, 1.75, 0.94, 0.973, 27.0, 0.731),
    (75.25, 1.76, 0.95, 0.973, 28.9, 0.711),
    (75.75, 1.77, 0.98, 0.973, 32.7, 0.673),
    (76.00, 1.77, 0.99, 0.972, 34.6, 0.654),
    (76.25, 1.78, 1.01, 0.972, 36.4, 0.636),
    (76.75, 1.79, 1.05, 0.972, 39.9, 0.601),
    (77.00, 1.79, 1.06, 0.971, 41.6, 0.584),
    (77.25, 1.80, 1.08, 0.971, 43.3, 0.567),
    (77.75, 1.81, 1.12, 0.971, 46.5, 0.535),
    (78.00, 1.82, 1.14, 0.970, 48.1, 0.519),
    (78.25, 1.83, 1.17, 0.970, 49.6, 0.504),
    (93.00, 4.77, 3.89, 0.913, 97.8, 0.022),
    (93.25, 4.85, 3.96, 0.912, 98.0, 0.020),
    (93.75, 5.03, 4.11, 0.909, 98.3, 0.017),
    (94.00, 5.13, 4.18, 0.907, 98.5, 0.015),
    (94.25, 5.22, 4.26, 0.905, 98.6, 0.014),
    (94.75, 5.41, 4.42, 0.902, 98.9, 0.011),
]


@pytest.fixture
def calculator() -> LifeHfCalculator:
    return LifeHfCalculator()


def _patient_b_lifetable():
    """The overall-survival lifetable for exemplar patient B, unprefixed."""
    p = LifeHfInput(**PATIENT_B)
    predictors = _linear_predictors(p, _Regimen(p.raas_therapy, p.beta_blocker, []))
    cv_death_lp, non_cv_lp = predictors["overall_survival"]
    return _run_lifetable(
        p.age, cv_death_lp, non_cv_lp,
        _BASELINE_3M_SURVIVAL_CV_DEATH, _BASELINE_3M_SURVIVAL_NON_CV_DEATH,
    )


# ── 1. The published lifetable ───────────────────────────────────────────────


class TestPublishedLifetable:
    """Supplementary Table S6, printed with the profile that generated it."""

    def test_interval_count_and_span(self):
        table = _patient_b_lifetable()
        # 72 -> 95 is 23 years of 3-month intervals.
        assert len(table.intervals) == 92
        assert table.intervals[0].age == pytest.approx(72.25)
        assert table.intervals[-1].age == pytest.approx(95.0)

    @pytest.mark.parametrize(
        "start_age,cv_pct,non_cv_pct,interval_survival,cum_mortality_pct,cum_survival",
        TABLE_S6_ROWS,
    )
    def test_every_printed_row(
        self, start_age, cv_pct, non_cv_pct, interval_survival,
        cum_mortality_pct, cum_survival,
    ):
        """Table S6 keys a row by the age at the START of an interval.

        The module keys an interval by its END age and reports cumulative
        figures AFTER that interval closed, so the printed interval risks at
        row `a` are the module interval ending at `a + 0.25`, while the printed
        cumulative figures at row `a` are the module interval ending at `a`
        (or the lifetable's opening state, when `a` is the patient's age).
        """
        table = _patient_b_lifetable()
        by_end = {round(iv.age, 2): iv for iv in table.intervals}

        interval = by_end[round(start_age + 0.25, 2)]
        assert interval.cause_risk * 100 == pytest.approx(cv_pct, abs=0.006)
        assert interval.non_cv_death_risk * 100 == pytest.approx(non_cv_pct, abs=0.006)
        assert interval.interval_event_free == pytest.approx(interval_survival, abs=0.0006)

        if start_age == float(PATIENT_B["age"]):
            cumulative_event_free, cumulative_incidences = 1.0, 0.0
        else:
            closed = by_end[round(start_age, 2)]
            cumulative_event_free = closed.cumulative_event_free
            cumulative_incidences = (
                closed.cumulative_cause_incidence + closed.cumulative_non_cv_incidence
            )
        assert 100 * (1.0 - cumulative_event_free) == pytest.approx(
            cum_mortality_pct, abs=0.06
        )
        assert 100 * cumulative_incidences == pytest.approx(cum_mortality_pct, abs=0.06)
        assert cumulative_event_free == pytest.approx(cum_survival, abs=0.0006)

    def test_cumulative_mortality_column_is_one_minus_survival(self):
        """The paper's cumulative risk column is 1 - prod(p_t), not an incidence.

        This is the distinction that decides the headline measure: for patient
        B at 2 years the complement of event-free survival is 36.5% (published,
        Figure S13) while the cause-specific cumulative incidence is 32.4%.
        """
        table = _patient_b_lifetable()
        for interval in table.intervals:
            assert 1.0 - interval.cumulative_event_free == pytest.approx(
                interval.cumulative_cause_incidence + interval.cumulative_non_cv_incidence,
                abs=1e-12,
            )

    def test_lifetime_all_cause_mortality(self):
        table = _patient_b_lifetable()
        # Table S6's last printed row: 98.9% before the final interval.
        assert table.event_free_risk * 100 == pytest.approx(99.0, abs=0.1)


# ── 2. The three Figure S13 exemplars ────────────────────────────────────────


class TestFigureS13Exemplars:
    """Current and on-quadruple-therapy risks, ARRs and median event-free ages."""

    @pytest.mark.parametrize(
        "patient,current_2y,current_5y,residual_2y,residual_5y,med_current,med_treated",
        [
            (PATIENT_A, 12.9, 29.2, 6.3, 15.1, 64.9, 74.2),
            (PATIENT_B, 36.5, 68.8, 19.0, 41.9, 75.0, 78.3),
            (PATIENT_C, 76.8, 97.8, 47.7, 82.0, 81.0, 82.1),
        ],
    )
    def test_exemplar_panel(
        self, calculator, patient, current_2y, current_5y, residual_2y,
        residual_5y, med_current, med_treated,
    ):
        current = calculator.calculate({**patient, "years": 2})
        assert_headline(current, "hf_hosp_or_death_risk_2y")
        assert_value(current, "hf_hosp_or_death_risk_2y", current_2y)
        assert_value(current, "hf_hosp_or_death_risk_5y", current_5y)
        assert_value(current, "hf_hosp_free_median_age", med_current)

        treated = calculator.calculate({**patient, "years": 2, **QUADRUPLE_PROPOSAL})
        assert_value(treated, "hf_hosp_or_death_risk_2y_on_proposed_regimen", residual_2y)
        # The paper prints 41.9% for patient B's 5-year residual; 42.0% is the
        # unrounded value at the published precision.
        assert get_measure(
            treated, "hf_hosp_or_death_risk_5y_on_proposed_regimen"
        ).value == pytest.approx(residual_5y, abs=0.11)
        assert_value(
            treated, "hf_hosp_free_median_age_on_proposed_regimen", med_treated
        )

    @pytest.mark.parametrize(
        "patient,arr,years_gained",
        [(PATIENT_A, 6.6, 9.3), (PATIENT_B, 17.5, 3.3), (PATIENT_C, 29.1, 1.1)],
    )
    def test_exemplar_lifetime_benefit(self, calculator, patient, arr, years_gained):
        result = calculator.calculate({**patient, "years": 2, **QUADRUPLE_PROPOSAL})
        assert_value(result, "absolute_risk_reduction_pct", arr)
        # The paper subtracts two rounded medians; we difference the unrounded
        # ones, so the two can differ by 0.1 year.
        assert get_measure(result, "gained_event_free_years").value == pytest.approx(
            years_gained, abs=0.15
        )

    def test_exemplar_net_hazard_ratio_of_the_quadruple_proposal(self):
        """0.80 (ARNI vs enalapril) x 0.67 (MRA) x 0.74 (SGLT2i) on the composite."""
        result = LifeHfCalculator().calculate(
            {**PATIENT_B, "years": 2, **QUADRUPLE_PROPOSAL}
        )
        assert get_measure(
            result, "treatment_hazard_ratio_on_proposed_regimen"
        ).value == pytest.approx(0.80 * 0.67 * 0.74, abs=1e-4)

    def test_survival_is_the_complement_of_the_headline_risk(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 5})
        assert_headline(result, "hf_hosp_or_death_risk_5y")
        score = get_measure(result, "hf_hosp_or_death_risk_5y").value
        assert get_measure(result, "hf_hosp_or_death_free_survival_5y").value == (
            pytest.approx(100 - score, abs=0.05)
        )
        death = get_measure(result, "all_cause_death_risk_5y").value
        assert get_measure(result, "overall_survival_5y").value == pytest.approx(
            100 - death, abs=0.05
        )

    def test_incidence_split_adds_up_to_the_headline_risk(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2})
        assert (
            get_measure(result, "cv_death_or_hfh_incidence_2y").value
            + get_measure(result, "competing_non_cv_death_2y").value
        ) == pytest.approx(get_measure(result, "hf_hosp_or_death_risk_2y").value, abs=0.15)


# ── 3. The baseline survival tables ──────────────────────────────────────────


class TestTableS12BaselineSurvivals:
    """660 values, checked against a fixture parsed from the supplementary .docx."""

    FIXTURE = Path(__file__).parent / "fixtures" / "life_hf_s12.json"

    @pytest.mark.parametrize(
        "table_name,module_table",
        [
            ("s12a", _BASELINE_3M_SURVIVAL_CV_DEATH),
            ("s12b", _BASELINE_3M_SURVIVAL_CV_DEATH_OR_HFH),
            ("s12c", _BASELINE_3M_SURVIVAL_NON_CV_DEATH),
        ],
    )
    def test_matches_parsed_docx_fixture(self, table_name, module_table):
        fixture = json.loads(self.FIXTURE.read_text())[table_name]
        assert len(module_table) == N_INTERVALS == len(fixture)
        for age_text, columns in fixture.items():
            # Column 0 is the CORE model; the other two belong to the
            # ten-strongest-predictor and extended variants, which are not
            # implemented here.
            assert module_table[float(age_text)] == pytest.approx(columns[0], abs=1e-12)

    @pytest.mark.parametrize(
        "module_table",
        [
            _BASELINE_3M_SURVIVAL_CV_DEATH,
            _BASELINE_3M_SURVIVAL_CV_DEATH_OR_HFH,
            _BASELINE_3M_SURVIVAL_NON_CV_DEATH,
        ],
    )
    def test_age_grid(self, module_table):
        ages = sorted(module_table)
        assert ages[0] == float(MIN_AGE)
        assert ages[-1] == 94.75
        assert all(
            round(b - a, 4) == INTERVAL_YEARS and MIN_AGE <= a < MAX_AGE
            for a, b in zip(ages, ages[1:])
        )

    def test_non_cv_survival_is_monotone_but_the_cardiovascular_ones_are_not(self):
        """S12c is smoothed to be decreasing; S12a/S12b are not monotone."""
        cv = [_BASELINE_3M_SURVIVAL_CV_DEATH[a] for a in sorted(_BASELINE_3M_SURVIVAL_CV_DEATH)]
        non_cv = [
            _BASELINE_3M_SURVIVAL_NON_CV_DEATH[a]
            for a in sorted(_BASELINE_3M_SURVIVAL_NON_CV_DEATH)
        ]
        assert all(b <= a for a, b in zip(non_cv, non_cv[1:]))
        assert any(b > a for a, b in zip(cv, cv[1:]))


# ── 4. Therapy rules (Table S7, Methods S7) ──────────────────────────────────


class TestTreatmentRules:
    """The model's baseline assumes an ACEi/ARB and a beta-blocker."""

    @pytest.mark.parametrize(
        "raas,beta_blocker,composite_1y,death_1y",
        [
            ("acei_or_arb", True, 20.2, 9.7),   # the model's baseline
            ("none", True, 25.6, 10.9),         # missing ACEi/ARB
            ("acei_or_arb", False, 24.8, 11.6),  # missing beta-blocker
            ("none", False, 31.4, 13.1),        # missing both
        ],
    )
    def test_missing_background_therapy_raises_risk(
        self, calculator, raas, beta_blocker, composite_1y, death_1y
    ):
        result = calculator.calculate(
            {**PATIENT_B, "years": 1, "raas_therapy": raas, "beta_blocker": beta_blocker}
        )
        assert_value(result, "hf_hosp_or_death_risk_1y", composite_1y)
        assert_value(result, "all_cause_death_risk_1y", death_1y)
        hazard_ratio = get_measure(result, "treatment_hazard_ratio").value
        if raas == "acei_or_arb" and beta_blocker:
            assert hazard_ratio == pytest.approx(1.0)
        else:
            assert hazard_ratio > 1.0

    def test_default_regimen_is_the_model_baseline(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2})
        assert result.audit.raas_therapy == "acei_or_arb"
        assert result.audit.beta_blocker is True
        assert result.audit.add_on_therapies == []
        assert get_measure(result, "treatment_hazard_ratio").value == pytest.approx(1.0)

    def test_arni_switch_factor(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "raas_therapy": "arni"})
        assert get_measure(result, "treatment_hazard_ratio").value == pytest.approx(
            0.80, abs=1e-4
        )

    def test_add_on_hazard_ratios_multiply(self, calculator):
        result = calculator.calculate(
            {**PATIENT_B, "years": 2, "add_on_therapies": ["mra", "sglt2_inhibitor"]}
        )
        assert get_measure(result, "treatment_hazard_ratio").value == pytest.approx(
            0.67 * 0.74, abs=1e-4
        )

    def test_therapies_never_touch_non_cv_mortality(self, calculator):
        """Table S7 note: "It is assumed that therapies have no effect on non-CV mortality".

        The current-regimen measures are identical whether or not a proposal was
        supplied; the proposed twin is a read of the PROPOSED lifetable, whose
        incidence split re-weights by the proposed composite hazard, so the
        pre-migration comparison is the same measure across the two calls.
        """
        current = calculator.calculate({**PATIENT_B, "years": 2})
        treated = calculator.calculate({**PATIENT_B, "years": 2, **QUADRUPLE_PROPOSAL})
        assert get_measure(
            treated, "competing_non_cv_death_2y"
        ).value == get_measure(current, "competing_non_cv_death_2y").value

    def test_cv_death_and_composite_factors_differ(self):
        """MRA and SGLT2i have different HRs per outcome (Table S7)."""
        regimen = _Regimen(RaasTherapy.ACEI_OR_ARB, True, [AddOnTherapy.MRA])
        ln_cv_death, ln_composite = regimen.log_hazard_ratios()
        assert ln_cv_death == pytest.approx(math.log(0.72))
        assert ln_composite == pytest.approx(math.log(0.67))

    def test_digoxin_ivabradine_vericiguat_have_no_cv_death_effect(self):
        for therapy, composite_hr in [
            (AddOnTherapy.DIGOXIN, 0.85),
            (AddOnTherapy.IVABRADINE, 0.82),
            (AddOnTherapy.VERICIGUAT, 0.90),
        ]:
            ln_cv_death, ln_composite = _Regimen(
                RaasTherapy.ACEI_OR_ARB, True, [therapy]
            ).log_hazard_ratios()
            assert ln_cv_death == pytest.approx(0.0)
            assert ln_composite == pytest.approx(math.log(composite_hr))

    def test_proposal_inherits_unstated_fields(self, calculator):
        result = calculator.calculate(
            {**PATIENT_B, "years": 2, "proposed_add_on_therapies": ["mra"]}
        )
        assert result.audit.proposed_raas_therapy == "acei_or_arb"
        assert result.audit.proposed_beta_blocker is True
        assert get_measure(
            result, "treatment_hazard_ratio_on_proposed_regimen"
        ).value == pytest.approx(0.67, abs=1e-4)


# ── 5. Regional and real-world recalibration ─────────────────────────────────


class TestRecalibration:
    """Tables S13 (region) and S18 (SwedeHF real-world) are inside the LPs."""

    @pytest.mark.parametrize(
        "region,composite_1y,death_1y",
        [
            ("western_europe", 20.2, 9.7),
            ("north_america", 21.6, 9.7),
            ("central_eastern_europe", 22.4, 13.0),
            ("latin_america", 22.8, 14.3),
            ("asia_pacific", 23.4, 13.7),
        ],
    )
    def test_region_changes_the_prediction(
        self, calculator, region, composite_1y, death_1y
    ):
        result = calculator.calculate({**PATIENT_B, "years": 1, "region": region})
        assert_value(result, "hf_hosp_or_death_risk_1y", composite_1y)
        assert_value(result, "all_cause_death_risk_1y", death_1y)
        assert result.audit.region == region

    def test_north_america_and_western_europe_share_the_cv_death_ratio(self, calculator):
        na = calculator.calculate({**PATIENT_B, "years": 1, "region": "north_america"})
        we = calculator.calculate({**PATIENT_B, "years": 1, "region": "western_europe"})
        assert get_measure(na, "all_cause_death_risk_1y").value == get_measure(
            we, "all_cause_death_risk_1y"
        ).value
        assert get_measure(na, "hf_hosp_or_death_risk_1y").value != get_measure(
            we, "hf_hosp_or_death_risk_1y"
        ).value

    def test_trial_context_drops_the_swedehf_terms(self, calculator):
        real_world = calculator.calculate({**PATIENT_B, "years": 1})
        trial = calculator.calculate({**PATIENT_B, "years": 1, "trial_context": True})
        assert_value(trial, "all_cause_death_risk_1y", 10.9)
        assert_value(real_world, "all_cause_death_risk_1y", 9.7)
        # The composite's own real-world factor is ln(1.01), so it barely moves.
        assert get_measure(trial, "hf_hosp_or_death_risk_1y").value == pytest.approx(
            get_measure(real_world, "hf_hosp_or_death_risk_1y").value, abs=0.3
        )
        assert trial.audit.trial_context is True

    def test_trial_context_full_horizon_set(self, calculator):
        trial = calculator.calculate({**PATIENT_B, "years": 2, "trial_context": True})
        assert_value(trial, "all_cause_death_risk_1y", 10.9)
        assert_value(trial, "all_cause_death_risk_2y", 20.8)
        assert_value(trial, "all_cause_death_risk_5y", 45.3)
        assert_value(trial, "all_cause_death_risk_10y", 73.0)
        assert_value(trial, "hf_hosp_or_death_risk_1y", 20.0)
        assert_value(trial, "hf_hosp_or_death_risk_5y", 68.4)

    def test_region_is_required(self, calculator):
        with pytest.raises(ValidationError) as exc:
            LifeHfInput(**{k: v for k, v in PATIENT_B.items() if k != "region"})
        assert "region" in str(exc.value)

    def test_region_aliases(self):
        assert LifeHfInput(**{**PATIENT_B, "region": "Western Europe"}).region is (
            Region.WESTERN_EUROPE
        )
        assert LifeHfInput(**{**PATIENT_B, "region": "usa"}).region is Region.NORTH_AMERICA


# ── 6. Input guards ──────────────────────────────────────────────────────────


class TestInputValidation:
    """Eligibility and range guards, mirroring the sibling calculators."""

    def test_rejects_preserved_ejection_fraction(self):
        with pytest.raises(ValidationError) as exc:
            LifeHfInput(**{**PATIENT_B, "lvef": 55})
        assert "LVEF <= 40%" in str(exc.value)
        assert "life_preserved" in str(exc.value)

    def test_rejects_age_below_the_baseline_table(self):
        with pytest.raises(ValidationError):
            LifeHfInput(**{**PATIENT_B, "age": 35})

    def test_rejects_age_above_the_baseline_table(self):
        with pytest.raises(ValidationError):
            LifeHfInput(**{**PATIENT_B, "age": MAX_AGE_INPUT + 1})

    def test_rejects_horizon_past_age_95(self):
        with pytest.raises(ValidationError) as exc:
            LifeHfInput(**{**PATIENT_B, "age": 90, "years": 10})
        assert "age ceiling of 95" in str(exc.value)

    def test_allows_the_longest_horizon_that_fits(self):
        result = LifeHfCalculator().calculate({**PATIENT_B, "age": 85, "years": 10})
        assert get_measure(result, "all_cause_death_risk_10y").value is not None

    def test_rejects_no_op_proposal(self):
        with pytest.raises(ValidationError) as exc:
            LifeHfInput(**{**PATIENT_B, "proposed_raas_therapy": "acei_or_arb"})
        assert "identical to the current regimen" in str(exc.value)

    def test_nyha_aliases_collapse_to_the_binary_contrast(self):
        assert LifeHfInput(**{**PATIENT_B, "nyha_class": "NYHA III"}).nyha_class is (
            NyhaClass.III
        )
        assert LifeHfInput(**{**PATIENT_B, "nyha_class": "2"}).nyha_class is NyhaClass.II
        # I and II are the same model state, so they must predict identically.
        calculator = LifeHfCalculator()
        one = calculator.calculate({**PATIENT_B, "nyha_class": "i", "years": 2})
        two = calculator.calculate({**PATIENT_B, "nyha_class": "ii", "years": 2})
        assert get_measure(one, "hf_hosp_or_death_risk_2y").value == get_measure(
            two, "hf_hosp_or_death_risk_2y"
        ).value

    def test_add_on_aliases_and_deduplication(self):
        p = LifeHfInput(
            **{**PATIENT_B, "add_on_therapies": ["sglt2i", "dapagliflozin", "spironolactone"]}
        )
        assert p.add_on_therapies == [AddOnTherapy.SGLT2_INHIBITOR, AddOnTherapy.MRA]

    def test_sex_normalization(self):
        assert LifeHfInput(**{**PATIENT_B, "sex": "M"}).sex == "male"
        assert LifeHfInput(**{**PATIENT_C, "sex": "Female"}).sex == "female"


# ── 7. The result envelope ───────────────────────────────────────────────────


class TestEnvelopeContract:
    """The shared envelope, and what LIFE-HF puts in it."""

    def test_review_focus_1_a_horizon_beyond_the_lifetable_is_null(self, calculator):
        """Plan Review Focus 1, re-pinned per the Task 11 ruling.

        The `age + years <= 95` input guard exists precisely to keep the
        SELECTED horizon inside the published lifetable, so the selector-
        resolved headline is never null for LIFE-HF. The reachable null case is
        a NON-headline horizon for an elderly patient: age 90 with `years=2` is
        a valid call, but the table ends at 95, so the 10-year measures have
        nothing to read. The envelope renders such a measure with `value:
        null`, all three band fields null, and the declared reason in the
        interpretation - and promotes nothing else into the headline slot.
        """
        result = calculator.calculate({**PATIENT_B, "age": 90, "years": 2})
        assert_headline(result, "hf_hosp_or_death_risk_2y")

        measure = get_measure(result, "hf_hosp_or_death_risk_10y")
        assert measure.value is None
        assert (measure.band, measure.band_scale, measure.band_thresholds) == (
            None,
            None,
            None,
        )
        assert measure.interpretation == (
            f"{measure.label}: not available — {_lifetable_null_reason(10)}."
        )
        assert get_measure(result, "all_cause_death_risk_10y").value is None

        # The horizons that still fit stay numeric, and the lifetime measures
        # are the risk to age 95; none of them moves into the headline slot.
        assert get_measure(result, "hf_hosp_or_death_risk_5y").value is not None
        assert get_measure(result, "hf_hosp_or_death_risk_lifetime").value is not None
        assert_headline(result, "hf_hosp_or_death_risk_2y")
        assert_warning(result, "value_not_available")

    def test_every_published_horizon_is_a_measure_on_every_call(self, calculator):
        """Design §5.2 as ruled for Task 11: the lifetable yields every year 1-10."""
        result = calculator.calculate({**PATIENT_B, "years": 2})
        for years in range(1, 11):
            assert get_measure(result, f"hf_hosp_or_death_risk_{years}y").value is not None
            assert get_measure(result, f"all_cause_death_risk_{years}y").value is not None
        assert get_measure(result, "hf_hosp_or_death_risk_lifetime").value is not None
        assert get_measure(result, "all_cause_death_risk_lifetime").value is not None

    def test_years_selector_moves_only_the_headline_and_horizon_keyed_names(
        self, calculator
    ):
        two = calculator.calculate({**PATIENT_B, "years": 2})
        three = calculator.calculate({**PATIENT_B, "years": 3})
        assert_headline(two, "hf_hosp_or_death_risk_2y")
        assert_headline(three, "hf_hosp_or_death_risk_3y")
        # Nothing else moves: the fixed-horizon measures are identical.
        assert get_measure(two, "hf_hosp_or_death_risk_5y").value == get_measure(
            three, "hf_hosp_or_death_risk_5y"
        ).value
        # The horizon-keyed family names the selected horizon on both calls.
        assert get_measure(two, "hf_hosp_or_death_free_survival_2y").value is not None
        assert get_measure(three, "hf_hosp_or_death_free_survival_3y").value is not None

    def test_measure_set_sizes_with_and_without_a_proposal(self, calculator):
        plain = calculator.calculate({**PATIENT_B, "years": 2})
        treated = calculator.calculate({**PATIENT_B, "years": 2, **QUADRUPLE_PROPOSAL})
        assert len(plain.scores) == 29
        assert len(treated.scores) == 60

    def test_proposed_family_appears_only_with_a_proposal(self, calculator):
        """The counterfactual family is OMITTED, not nulled, when not asked for.

        The pre-migration result carried `proposed_* = None` fields
        (`test_proposal_fields_absent_by_default`); under the envelope, "the
        caller did not ask for a counterfactual" is not a model gap (§5.4), so
        `measures_for` leaves the family out of the response entirely.
        """
        plain = calculator.calculate({**PATIENT_B, "years": 2})
        plain_keys = {measure.key for measure in plain.scores}
        assert not any(key.endswith("_on_proposed_regimen") for key in plain_keys)
        assert "absolute_risk_reduction_pct" not in plain_keys
        assert "gained_event_free_years" not in plain_keys

        treated = calculator.calculate({**PATIENT_B, "years": 2, **QUADRUPLE_PROPOSAL})
        treated_keys = {measure.key for measure in treated.scores}
        assert sum(key.endswith("_on_proposed_regimen") for key in treated_keys) == 29
        assert "absolute_risk_reduction_pct" in treated_keys
        assert "gained_event_free_years" in treated_keys

    def test_defaulted_years_is_disclosed(self, calculator):
        """Design §9.3: `years` defaults to 2, moving the headline pointer."""
        defaulted = calculator.calculate(dict(PATIENT_B))
        records = [a for a in defaulted.assumptions if a.kind == "defaulted_selector"]
        assert [(a.field, a.value) for a in records] == [("years", 2)]
        assert "headline" in records[0].reason

        supplied = calculator.calculate({**PATIENT_B, "years": 2})
        assert not [a for a in supplied.assumptions if a.kind == "defaulted_selector"]

    def test_risk_measures_are_unbanded_with_one_standing_warning(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2})
        assert_no_band(result, "hf_hosp_or_death_risk_2y")
        assert_no_band(result, "all_cause_death_risk_lifetime")
        assert_no_band(result, "hf_hosp_or_death_free_survival_2y")
        [warning] = assert_warning(result, "no_published_risk_categories")
        assert _NO_BANDS_REASON in warning.message
        assert "hf_hosp_or_death_risk_2y" in warning.message
        # NOT_APPLICABLE measures are named nowhere (design §17.2(12)).
        assert "hf_hosp_or_death_free_survival_2y" not in warning.message
        assert "treatment_hazard_ratio" not in warning.message

    def test_headline_and_not_applicable_measures_carry_the_right_interpretation(
        self, calculator
    ):
        result = calculator.calculate({**PATIENT_B, "years": 2})
        headline = get_measure(result, "hf_hosp_or_death_risk_2y")
        assert headline.interpretation == (
            f"{headline.label}: {headline.value}%. No published risk categories "
            "— do not categorise."
        )
        assert get_measure(result, "treatment_hazard_ratio").interpretation is None
        assert get_measure(result, "hf_hosp_free_median_age").interpretation is None

    def test_result_is_serializable(self, calculator):
        payload = calculator.calculate(
            {**PATIENT_B, "years": 2, **QUADRUPLE_PROPOSAL}
        ).model_dump()
        assert payload["calculator_id"] == "life_hf"
        assert payload["headline"] == "hf_hosp_or_death_risk_2y"
        by_key = {measure["key"]: measure for measure in payload["scores"]}
        assert by_key["hf_hosp_or_death_risk_2y"]["value"] == pytest.approx(
            36.5, abs=0.06
        )
        assert by_key["hf_hosp_or_death_risk_2y_on_proposed_regimen"]["value"] == (
            pytest.approx(19.0, abs=0.06)
        )
        assert isinstance(payload["warnings"], list)
        assert payload["audit"]["region"] == "western_europe"

    def test_warnings_mention_the_regimen_when_not_the_baseline(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "beta_blocker": False})
        warnings = assert_warning(result, "regimen_adjustment_applied")
        assert any("baseline hazard assumes an ACEi/ARB" in w.message for w in warnings)

    def test_north_america_carries_the_validation_warning(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "region": "north_america"})
        warnings = assert_warning(result, "external_validation_gap")
        assert any("GUIDE-IT" in w.message for w in warnings)

    def test_trial_context_carries_a_warning(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "trial_context": True})
        warnings = assert_warning(result, "trial_population_estimate")
        assert any("trial_context=True" in w.message for w in warnings)

    def test_high_ntprobnp_carries_an_extrapolation_warning(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "ntprobnp": 20000})
        warnings = assert_warning(result, "extrapolated_predictor")
        assert any("turns over" in w.message for w in warnings)

    def test_lvef_above_35_carries_a_shape_warning(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "lvef": 38})
        warnings = assert_warning(result, "extrapolated_predictor")
        assert any("hazard falls as LVEF rises" in w.message for w in warnings)

    def test_very_high_risk_saturates_rather_than_erroring(self, calculator):
        result = calculator.calculate(
            {
                **PATIENT_C, "age": 94, "years": 1, "ntprobnp": 60000, "egfr": 8,
                "lvef": 10, "systolic_bp": 70,
            }
        )
        assert get_measure(result, "hf_hosp_or_death_risk_1y").value <= 100.0
        assert get_measure(result, "all_cause_death_risk_1y").value <= 100.0
        assert_warning(result, "value_not_available")

    def test_counterfactual_method_warnings_accompany_a_proposal(self, calculator):
        plain = calculator.calculate({**PATIENT_B, "years": 2})
        assert not [w for w in plain.warnings if w.code == "counterfactual_method"]
        treated = calculator.calculate({**PATIENT_B, "years": 2, **QUADRUPLE_PROPOSAL})
        assert len(assert_warning(treated, "counterfactual_method")) == 2

    def test_do_not_sum_warning_is_always_present(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2})
        warnings = assert_warning(result, "do_not_sum_with_score2_cvd")
        assert any("Do not sum these risks" in w.message for w in warnings)
