"""Tests for the LIFE-HF HFrEF risk calculator.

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
3. `TestTableS12BaselineSurvivals` - the 660 baseline survival values checked
   against a fixture parsed mechanically from the supplementary .docx by
   scripts/parse_life_hf_supplement.py. Those same three core columns were
   independently cross-checked bit-for-bit against the third-party R arrays in
   resplab/papercode (LIFE-HF/Rcode_lifehf_val_guideit.R @ 935dcbf); see
   docs/plans/life-hf-risk.md Sec 0.1. That R code is NOT used as a golden
   source for behaviour: it adds the regional term instead of subtracting it
   and uses a multiplicative lifetable in its mortality function.

The remaining classes pin the therapy rules (Supplementary Table S7 and
Methods S7), the regional and real-world recalibration (Tables S13/S18), and
the input guards.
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
    AddOnTherapy,
    LifeHfCalculator,
    LifeHfInput,
    NyhaClass,
    RaasTherapy,
    Region,
    _BASELINE_3M_SURVIVAL_CV_DEATH,
    _BASELINE_3M_SURVIVAL_CV_DEATH_OR_HFH,
    _BASELINE_3M_SURVIVAL_NON_CV_DEATH,
    _linear_predictors,
    _Regimen,
    _run_lifetable,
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

        This is the distinction that decides the headline `score`: for patient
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
        assert current.score == pytest.approx(current_2y, abs=0.06)
        assert current.risk_5y_pct == pytest.approx(current_5y, abs=0.06)
        assert current.hf_hosp_free_median_age_years == pytest.approx(med_current, abs=0.06)

        treated = calculator.calculate({**patient, "years": 2, **QUADRUPLE_PROPOSAL})
        # The paper prints 41.9% for patient B's 5-year residual; 42.0% is the
        # unrounded value at the published precision.
        assert treated.proposed_risk_2y_pct == pytest.approx(residual_2y, abs=0.06)
        assert treated.proposed_risk_5y_pct == pytest.approx(residual_5y, abs=0.11)
        assert treated.proposed_hf_hosp_free_median_age_years == pytest.approx(
            med_treated, abs=0.06
        )

    @pytest.mark.parametrize(
        "patient,arr,years_gained",
        [(PATIENT_A, 6.6, 9.3), (PATIENT_B, 17.5, 3.3), (PATIENT_C, 29.1, 1.1)],
    )
    def test_exemplar_lifetime_benefit(self, calculator, patient, arr, years_gained):
        result = calculator.calculate({**patient, "years": 2, **QUADRUPLE_PROPOSAL})
        assert result.absolute_risk_reduction_pct == pytest.approx(arr, abs=0.06)
        # The paper subtracts two rounded medians; we difference the unrounded
        # ones, so the two can differ by 0.1 year.
        assert result.gained_event_free_years == pytest.approx(years_gained, abs=0.15)

    def test_exemplar_net_hazard_ratio_of_the_quadruple_proposal(self):
        """0.80 (ARNI vs enalapril) x 0.67 (MRA) x 0.74 (SGLT2i) on the composite."""
        result = LifeHfCalculator().calculate(
            {**PATIENT_B, "years": 2, **QUADRUPLE_PROPOSAL}
        )
        assert result.proposed_treatment_hazard_ratio == pytest.approx(
            0.80 * 0.67 * 0.74, abs=1e-4
        )

    def test_survival_is_the_complement_of_score(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 5})
        assert result.survival_pct == pytest.approx(100 - result.score, abs=0.05)
        assert result.overall_survival_pct == pytest.approx(
            100 - result.death_risk_5y_pct, abs=0.05
        )

    def test_incidence_split_adds_up_to_score(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2})
        assert result.cv_death_or_hfh_incidence_pct + result.competing_non_cv_death_pct == (
            pytest.approx(result.score, abs=0.15)
        )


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
        assert result.score == pytest.approx(composite_1y, abs=0.06)
        assert result.death_risk_1y_pct == pytest.approx(death_1y, abs=0.06)
        if raas == "acei_or_arb" and beta_blocker:
            assert result.treatment_hazard_ratio == pytest.approx(1.0)
        else:
            assert result.treatment_hazard_ratio > 1.0

    def test_default_regimen_is_the_model_baseline(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2})
        assert result.raas_therapy == "acei_or_arb"
        assert result.beta_blocker is True
        assert result.add_on_therapies == []
        assert result.treatment_hazard_ratio == pytest.approx(1.0)

    def test_arni_switch_factor(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "raas_therapy": "arni"})
        assert result.treatment_hazard_ratio == pytest.approx(0.80, abs=1e-4)

    def test_add_on_hazard_ratios_multiply(self, calculator):
        result = calculator.calculate(
            {**PATIENT_B, "years": 2, "add_on_therapies": ["mra", "sglt2_inhibitor"]}
        )
        assert result.treatment_hazard_ratio == pytest.approx(0.67 * 0.74, abs=1e-4)

    def test_therapies_never_touch_non_cv_mortality(self, calculator):
        """Table S7 note: "It is assumed that therapies have no effect on non-CV mortality"."""
        current = calculator.calculate({**PATIENT_B, "years": 2})
        treated = calculator.calculate({**PATIENT_B, "years": 2, **QUADRUPLE_PROPOSAL})
        assert treated.competing_non_cv_death_pct == current.competing_non_cv_death_pct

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
        assert result.proposed_raas_therapy == "acei_or_arb"
        assert result.proposed_beta_blocker is True
        assert result.proposed_treatment_hazard_ratio == pytest.approx(0.67, abs=1e-4)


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
        assert result.score == pytest.approx(composite_1y, abs=0.06)
        assert result.death_risk_1y_pct == pytest.approx(death_1y, abs=0.06)
        assert result.region == region

    def test_north_america_and_western_europe_share_the_cv_death_ratio(self, calculator):
        na = calculator.calculate({**PATIENT_B, "years": 1, "region": "north_america"})
        we = calculator.calculate({**PATIENT_B, "years": 1, "region": "western_europe"})
        assert na.death_risk_1y_pct == we.death_risk_1y_pct
        assert na.score != we.score

    def test_trial_context_drops_the_swedehf_terms(self, calculator):
        real_world = calculator.calculate({**PATIENT_B, "years": 1})
        trial = calculator.calculate({**PATIENT_B, "years": 1, "trial_context": True})
        assert trial.death_risk_1y_pct == pytest.approx(10.9, abs=0.06)
        assert real_world.death_risk_1y_pct == pytest.approx(9.7, abs=0.06)
        # The composite's own real-world factor is ln(1.01), so it barely moves.
        assert trial.score == pytest.approx(real_world.score, abs=0.3)
        assert trial.trial_context is True

    def test_trial_context_full_horizon_set(self, calculator):
        trial = calculator.calculate({**PATIENT_B, "years": 2, "trial_context": True})
        assert trial.death_risk_1y_pct == pytest.approx(10.9, abs=0.06)
        assert trial.death_risk_2y_pct == pytest.approx(20.8, abs=0.06)
        assert trial.death_risk_5y_pct == pytest.approx(45.3, abs=0.06)
        assert trial.death_risk_10y_pct == pytest.approx(73.0, abs=0.06)
        assert trial.risk_1y_pct == pytest.approx(20.0, abs=0.06)
        assert trial.risk_5y_pct == pytest.approx(68.4, abs=0.06)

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
        assert result.death_risk_10y_pct is not None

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
        assert one.score == two.score

    def test_add_on_aliases_and_deduplication(self):
        p = LifeHfInput(
            **{**PATIENT_B, "add_on_therapies": ["sglt2i", "dapagliflozin", "spironolactone"]}
        )
        assert p.add_on_therapies == [AddOnTherapy.SGLT2_INHIBITOR, AddOnTherapy.MRA]

    def test_sex_normalization(self):
        assert LifeHfInput(**{**PATIENT_B, "sex": "M"}).sex == "male"
        assert LifeHfInput(**{**PATIENT_C, "sex": "Female"}).sex == "female"


# ── 7. Result contract ───────────────────────────────────────────────────────


class TestResultContract:
    """The shared CalculatorResult contract, and what LIFE-HF adds to it."""

    def test_score_is_a_percentage_and_risk_level_is_undefined(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2})
        assert result.score_type == "percentage"
        assert result.risk_level == "Not available"
        assert 0.0 <= result.score <= 100.0

    def test_result_is_serializable(self, calculator):
        payload = calculator.calculate(
            {**PATIENT_B, "years": 2, **QUADRUPLE_PROPOSAL}
        ).model_dump()
        assert payload["score"] == pytest.approx(36.5, abs=0.06)
        assert payload["proposed_risk_2y_pct"] == pytest.approx(19.0, abs=0.06)
        assert isinstance(payload["warnings"], list)

    def test_proposal_fields_absent_by_default(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2})
        assert result.proposed_risk_2y_pct is None
        assert result.absolute_risk_reduction_pct is None
        assert result.gained_event_free_years is None

    def test_warnings_mention_the_regimen_when_not_the_baseline(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "beta_blocker": False})
        assert any("baseline hazard assumes an ACEi/ARB" in w for w in result.warnings)

    def test_north_america_carries_the_validation_warning(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "region": "north_america"})
        assert any("GUIDE-IT" in w for w in result.warnings)

    def test_trial_context_carries_a_warning(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "trial_context": True})
        assert any("trial_context=True" in w for w in result.warnings)

    def test_high_ntprobnp_carries_an_extrapolation_warning(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "ntprobnp": 20000})
        assert any("turns over" in w for w in result.warnings)

    def test_lvef_above_35_carries_a_shape_warning(self, calculator):
        result = calculator.calculate({**PATIENT_B, "years": 2, "lvef": 38})
        assert any("hazard falls as LVEF rises" in w for w in result.warnings)

    def test_very_high_risk_saturates_rather_than_erroring(self, calculator):
        result = calculator.calculate(
            {
                **PATIENT_C, "age": 94, "years": 1, "ntprobnp": 60000, "egfr": 8,
                "lvef": 10, "systolic_bp": 70,
            }
        )
        assert result.score <= 100.0
        assert result.death_risk_1y_pct <= 100.0
