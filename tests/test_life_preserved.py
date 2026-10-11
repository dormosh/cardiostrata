"""Tests for the LIFE-Preserved HFpEF risk calculator (migrated to the result envelope).

Verification strategy: every golden number in this file is transcribed from the
primary publication (Reitsma et al., Eur Heart J 2026;47:4773-4788 — PMID
41810940), not produced by the implementation under test. Three independent
anchors are pinned:

1. `TestPublishedLifetable` - the worked individual lifetable in Supplementary
   Methods, "Lifetime prediction using lifetable method", which is published
   *with* the patient profile that generated it. All 17 printed interval rows
   plus the age-90 summary row: interval survivals, event-free survival,
   cumulative event-free survival, competing-risk-adjusted interval risks and
   cumulative risks.
2. `TestFigure3Examples` - both main-text Figure 3 example patients, whose
   2-year, 10-year and lifetime risks are published as stacked bars (residual
   risk + risk reduction) for the untreated and SGLT2-inhibitor-treated
   lifetable, together with the quoted +0.6 / +1.7 event-free years gained.
3. `TestTable2HazardRatios` - every published hazard ratio in Table 2,
   recovered from the coefficients by exponentiating the appropriate
   difference in the linear predictor.

The baseline survival tables are additionally cross-checked against an
independent third-party transcription (MediPrisma/mediprisma-app, commit
ccfcf50), which carries the same 800 numbers; see
`docs/plans/life-preserved-risk.md` Sec 0.1.

Migration notes (plan 2026-10-10, Task 14). Every expected number carries over
verbatim from the pre-envelope assertions (design §17.1): `result.score` at
`years=Y` becomes `assert_value(result, "hf_hosp_or_cv_death_risk_Yy", ...)`,
`risk_10y_pct` / `lifetime_risk_pct` become the 10-year and lifetime measures,
`competing_non_cv_death_pct` becomes `competing_non_cv_death_<years>`, and
`hf_hosp_free_life_expectancy_years` becomes `hf_hosp_free_life_expectancy`.
Assertions that compared against a published bar keep their `pytest.approx`
tolerance verbatim, read through `get_measure(...).value`.

Two shape changes, both ruled for this task:

- The risk family is expanded to every horizon the lifetable yields (1-10 years
  plus lifetime), not the three the old result model had fields for, because
  `years` selects the headline rather than filtering data (design §5.2).
- `treatment_hazard_ratio` is now always present and is 1.0 when no therapy was
  selected. The old payload said `null` for a factor the module had in fact
  computed and applied as 1.0, and `life_hf` has always reported its net hazard
  ratio; the number itself was never in dispute, since the same test pinned
  `_treatment_hazard_ratio(...) == 1.0`.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.life_preserved import (
    INTERVALS_PER_YEAR,
    MAX_AGE,
    MIN_AGE,
    N_INTERVALS,
    HfHospitalizationStatus,
    LifePreservedCalculator,
    LifePreservedInput,
    LifePreservedTherapy,
    NyhaClass,
    _BASELINE_3M_SURVIVAL_HF_CV_DEATH,
    _BASELINE_3M_SURVIVAL_NON_CV_DEATH,
    _DIABETES_AGE_INTERACTION,
    _FIRST_YEAR_ADJUSTMENT,
    _HF_CV_DEATH_COEFFICIENTS_FEMALE,
    _HF_CV_DEATH_COEFFICIENTS_MALE,
    _NON_CV_DEATH_COEFFICIENTS_FEMALE,
    _NON_CV_DEATH_COEFFICIENTS_MALE,
    _NO_BANDS_REASON,
    _QUARTER_AGES,
    _SEX_CENTERING_HF_CV_DEATH,
    _SEX_CENTERING_NON_CV_DEATH,
    _THERAPY_HAZARD_RATIOS,
    _centered_terms,
    _lifetable_null_reason,
    _linear_predictors,
    _run_lifetable,
    _treatment_hazard_ratio,
)
from tests.helpers.envelope import (
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)


# ── Reference profiles ───────────────────────────────────────────────────────

# The reference patient of Supplementary Tables S7a/S7b: all binary predictors
# 0, continuous predictors at their centring values.
REFERENCE = {
    "age": 40,
    "sex": "female",
    "lvef": 60,
    "diabetes": False,
    "current_smoking": False,
    "hf_hospitalization": "never",
    "copd": False,
    "atrial_fibrillation": False,
    "ischemic_heart_disease": False,
    "nyha_class": "i",
    "ntprobnp": 1250,
    "bmi": 25,
    "heart_rate": 80,
    "hemoglobin_mmol_l": 8.0,
    "egfr": 65,
}

# Supplementary Methods, "Lifetime prediction using lifetable method":
# "a 75-year-old woman with atrial fibrillation, BMI 30 kg/m2, haemoglobin
# 7.8 mmol/L, eGFR 55 mL/min/1.73 m2, heart rate 75 bpm, and NT-proBNP 2120
# pg/mL. She had a prior hospitalization for heart failure but none in the
# past 6 months, with no ischemic heart disease, COPD, or diabetes, was a
# non-smoker, and had NYHA class II symptoms."
PUBLISHED_PATIENT = {
    **REFERENCE,
    "age": 75,
    "diabetes": False,
    "current_smoking": False,
    "hf_hospitalization": "prior",
    "atrial_fibrillation": True,
    "nyha_class": "ii",
    "ntprobnp": 2120,
    "bmi": 30,
    "heart_rate": 75,
    "hemoglobin_mmol_l": 7.8,
    "egfr": 55,
}

# Main text, Figure 3, left panel: 75-year-old woman, NYHA III, BMI 26,
# heart rate 75, no smoking, NT-proBNP 2120, eGFR 35, Hb 7.8, no diabetes,
# no COPD, atrial fibrillation, prior HF hospitalization, no IHD.
FIGURE3_WOMAN = {
    **REFERENCE,
    "age": 75,
    "atrial_fibrillation": True,
    "hf_hospitalization": "prior",
    "nyha_class": "iii",
    "ntprobnp": 2120,
    "bmi": 26,
    "heart_rate": 75,
    "hemoglobin_mmol_l": 7.8,
    "egfr": 35,
}

# Main text, Figure 3, right panel: 55-year-old man, NYHA II, BMI 35, heart
# rate 72, no smoking, NT-proBNP 600, eGFR 70, Hb 8.1, diabetes, no COPD, no
# atrial fibrillation, no prior HF hospitalization, ischaemic heart disease.
FIGURE3_MAN = {
    **REFERENCE,
    "age": 55,
    "sex": "male",
    "diabetes": True,
    "ischemic_heart_disease": True,
    "nyha_class": "ii",
    "ntprobnp": 600,
    "bmi": 35,
    "heart_rate": 72,
    "hemoglobin_mmol_l": 8.1,
    "egfr": 70,
}


def _params(**overrides) -> dict:
    merged = dict(REFERENCE)
    merged.update(overrides)
    return merged


def _validated(**overrides) -> LifePreservedInput:
    return LifePreservedInput.model_validate(_params(**overrides))


def _lp(**overrides) -> tuple[float, float]:
    """(LP primary, LP competing) for one interval at the reference age."""
    p = _validated(**overrides)
    return _linear_predictors(p, _centered_terms(p), float(p.age), False, 0.0)


def _risk(result, years: int) -> float | None:
    """The N-year risk measure's value, for the `approx` comparisons the
    published Figure 3 bars need (a bar is read off a chart, so the published
    tolerance is not the envelope's 2 dp grid)."""
    return get_measure(result, f"hf_hosp_or_cv_death_risk_{years}y").value


def _messages(result, code: str) -> list[str]:
    """Every message emitted under `code`; fails if the code is absent."""
    return [warning.message for warning in assert_warning(result, code)]


# ── Golden test 1: the published lifetable ───────────────────────────────────

# (interval start age, S_H %, S_N %, S_interval %, cumEF at interval start %,
#  adjusted interval risk H %, adjusted interval risk N %,
#  cumulative risk H % at interval START, cumulative risk N % at interval START)
# The publication prints its two cumulative columns at the start of each
# interval, which is why its first row reads 0 / 0.
PUBLISHED_ROWS = [
    (75.00, 97.44, 99.44, 96.89, 100.00, 2.56, 0.56, 0.00, 0.00),
    (75.25, 97.45, 99.43, 96.88, 96.89, 2.47, 0.55, 2.56, 0.56),
    (75.50, 97.46, 99.42, 96.88, 93.86, 2.39, 0.54, 5.03, 1.11),
    (75.75, 97.46, 99.41, 96.87, 90.93, 2.31, 0.54, 7.41, 1.65),
    (76.00, 97.47, 99.40, 96.87, 88.09, 2.23, 0.53, 9.72, 2.19),
    (76.25, 97.48, 99.39, 96.87, 85.33, 2.15, 0.52, 11.95, 2.72),
    (76.50, 97.48, 99.38, 96.86, 82.66, 2.08, 0.51, 14.10, 3.24),
    (76.75, 97.49, 99.37, 96.85, 80.06, 2.01, 0.51, 16.18, 3.75),
    (77.00, 97.49, 99.36, 96.85, 77.54, 1.94, 0.50, 18.19, 4.26),
    (88.00, 97.44, 98.56, 96.00, 16.40, 0.42, 0.24, 63.25, 20.35),
    (88.25, 97.43, 98.53, 95.97, 15.74, 0.40, 0.23, 63.67, 20.59),
    (88.50, 97.43, 98.51, 95.93, 15.11, 0.39, 0.23, 64.08, 20.82),
    (88.75, 97.42, 98.48, 95.90, 14.49, 0.37, 0.22, 64.46, 21.04),
    (89.00, 97.41, 98.45, 95.86, 13.90, 0.36, 0.22, 64.84, 21.26),
    (89.25, 97.40, 98.42, 95.82, 13.32, 0.35, 0.21, 65.20, 21.48),
    (89.50, 97.39, 98.39, 95.78, 12.77, 0.33, 0.21, 65.54, 21.69),
    (89.75, 97.38, 98.36, 95.75, 12.23, 0.32, 0.20, 65.88, 21.89),
]


class TestPublishedLifetable:
    """Pins the Supplementary Methods worked lifetable row by row."""

    @pytest.fixture(scope="class")
    def lifetable(self):
        return _run_lifetable(_validated(**PUBLISHED_PATIENT), 0.0)

    def _row(self, lifetable, age: float):
        return next(iv for iv in lifetable.intervals if iv.age == age)

    @pytest.mark.parametrize("row", PUBLISHED_ROWS, ids=[str(r[0]) for r in PUBLISHED_ROWS])
    def test_interval_row_matches_publication(self, lifetable, row):
        """Tolerance is 0.01 pp: the publication prints 2 dp and its own rows are
        internally inconsistent at the 0.005 pp level (e.g. at age 75 it prints
        97.44 + 99.44 - 100 = 96.88 as 96.89)."""
        age, s_h, s_n, s_int, cum_ef, risk_h, risk_n, cum_h, cum_n = row
        iv = self._row(lifetable, age)
        assert iv.hf_cv_death_survival * 100 == pytest.approx(s_h, abs=1e-2)
        assert iv.non_cv_death_survival * 100 == pytest.approx(s_n, abs=1e-2)
        assert iv.event_free_survival * 100 == pytest.approx(s_int, abs=1e-2)
        assert iv.cumulative_event_free_start * 100 == pytest.approx(cum_ef, abs=1e-2)
        assert iv.hf_cv_death_incidence * 100 == pytest.approx(risk_h, abs=1e-2)
        assert iv.non_cv_death_incidence * 100 == pytest.approx(risk_n, abs=1e-2)
        # The publication's cumulative columns are printed at the interval start.
        previous = self._row(lifetable, age - 0.25) if age > 75.0 else None
        assert (previous.cumulative_hf_cv_death * 100 if previous else 0.0) == pytest.approx(
            cum_h, abs=1e-2
        )
        assert (previous.cumulative_non_cv_death * 100 if previous else 0.0) == pytest.approx(
            cum_n, abs=1e-2
        )

    def test_lifetable_starts_at_the_patient_age_with_cumulative_survival_one(self, lifetable):
        assert lifetable.intervals[0].age == 75.0
        assert lifetable.intervals[0].cumulative_event_free_start == 1.0

    def test_lifetable_covers_every_interval_to_age_90(self, lifetable):
        assert len(lifetable.intervals) == (MAX_AGE - 75) * INTERVALS_PER_YEAR
        assert lifetable.intervals[-1].age == 89.75

    def test_two_year_risk(self, lifetable):
        assert lifetable.risk_at_year(2) * 100 == pytest.approx(18.19, abs=5e-3)

    def test_lifetime_risk_of_hf_hospitalization_or_cv_death(self, lifetable):
        assert lifetable.hf_cv_death_risk * 100 == pytest.approx(66.2, abs=5e-3)

    def test_lifetime_risk_of_non_cv_death(self, lifetable):
        assert lifetable.non_cv_death_risk * 100 == pytest.approx(22.09, abs=5e-3)

    def test_cumulative_event_free_survival_at_90(self, lifetable):
        assert lifetable.event_free_survival * 100 == pytest.approx(11.71, abs=5e-3)

    def test_hf_hospitalization_free_life_expectancy(self, lifetable):
        assert lifetable.hf_hosp_free_life_expectancy == pytest.approx(80.4, abs=0.05)

    def test_relative_hazards_implied_by_the_published_survivals(self, lifetable):
        """exp(LP) backed out of the printed survivals matches the coefficients."""
        iv = self._row(lifetable, 75.0)
        s0_h = _BASELINE_3M_SURVIVAL_HF_CV_DEATH[75.0][0]
        s0_n = _BASELINE_3M_SURVIVAL_NON_CV_DEATH[75.0][0]
        assert math.log(iv.hf_cv_death_survival) / math.log(s0_h) == pytest.approx(
            10.789, abs=1e-3
        )
        assert math.log(iv.non_cv_death_survival) / math.log(s0_n) == pytest.approx(
            0.2673, abs=1e-4
        )

    def test_calculator_end_to_end_for_the_published_patient(self):
        calc = LifePreservedCalculator()
        result = calc.calculate({**PUBLISHED_PATIENT, "years": 2})
        assert_value(result, "hf_hosp_or_cv_death_risk_2y", 18.19)
        assert_value(result, "hf_hosp_or_cv_death_risk_10y", 56.8)
        assert_value(result, "hf_hosp_or_cv_death_risk_lifetime", 66.2)
        assert_value(result, "competing_non_cv_death_2y", 4.26)
        assert_value(result, "hf_hosp_free_life_expectancy", 80.4)
        # The applied factor is 1.0, not null: no therapy was selected, and the
        # module computed and applied 1.0 (see the migration notes above).
        assert_value(result, "treatment_hazard_ratio", 1.0)
        assert_headline(result, "hf_hosp_or_cv_death_risk_2y")


# ── Golden test 2: the two Figure 3 example patients ─────────────────────────

class TestFigure3Examples:
    """Pins both Figure 3 patients: untreated risk, on-treatment risk, ARR, gain.

    Figure 3 prints each horizon as a stacked bar: the lower segment is the
    residual (on-treatment) risk and the upper segment the risk reduction, so
    the untreated risk is their sum.
    """

    calc = LifePreservedCalculator()

    def _risk(self, profile, years, therapies=None):
        params = {**profile, "years": years}
        if therapies:
            params["therapies"] = therapies
        return _risk(self.calc.calculate(params), years)

    # 75-year-old woman: 2y 20.1 + 4.1, 10y 56.2 + 6.8, lifetime 62.4 + 6.1
    def test_woman_untreated_two_year_risk(self):
        assert self._risk(FIGURE3_WOMAN, 2) == pytest.approx(24.2, abs=0.06)

    def test_woman_untreated_ten_year_risk(self):
        assert self._risk(FIGURE3_WOMAN, 10) == pytest.approx(63.0, abs=0.06)

    def test_woman_untreated_lifetime_risk(self):
        result = self.calc.calculate({**FIGURE3_WOMAN, "years": 10})
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value == (
            pytest.approx(68.5, abs=0.06)
        )

    def test_woman_on_sglt2i_two_year_risk(self):
        assert self._risk(FIGURE3_WOMAN, 2, ["sglt2_inhibitor"]) == pytest.approx(20.1, abs=0.06)

    def test_woman_on_sglt2i_ten_year_risk(self):
        assert self._risk(FIGURE3_WOMAN, 10, ["sglt2_inhibitor"]) == pytest.approx(56.2, abs=0.06)

    def test_woman_on_sglt2i_lifetime_risk(self):
        result = self.calc.calculate(
            {**FIGURE3_WOMAN, "years": 10, "therapies": ["sglt2_inhibitor"]}
        )
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value == (
            pytest.approx(62.4, abs=0.06)
        )

    @pytest.mark.parametrize(
        "years, untreated, treated, reduction",
        [(2, 24.15, 20.08, 4.1), (10, 63.00, 56.18, 6.8)],
    )
    def test_woman_absolute_risk_reduction(self, years, untreated, treated, reduction):
        assert self._risk(FIGURE3_WOMAN, years) == pytest.approx(untreated, abs=0.06)
        assert self._risk(FIGURE3_WOMAN, years, ["sglt2_inhibitor"]) == pytest.approx(
            treated, abs=0.06
        )
        assert untreated - treated == pytest.approx(reduction, abs=0.06)

    def test_woman_event_free_years_gained(self):
        """Figure 3: "+ 0.6 event-free years gained from treatment"."""
        before = self.calc.calculate({**FIGURE3_WOMAN, "years": 10})
        after = self.calc.calculate(
            {**FIGURE3_WOMAN, "years": 10, "therapies": ["sglt2_inhibitor"]}
        )
        gain = (
            get_measure(after, "hf_hosp_free_life_expectancy").value
            - get_measure(before, "hf_hosp_free_life_expectancy").value
        )
        assert gain == pytest.approx(0.6, abs=0.05)

    # 55-year-old man: 2y 10.1 + 2.2, 10y 35.6 + 6.2, lifetime 53.8 + 7.1
    def test_man_untreated_two_year_risk(self):
        assert self._risk(FIGURE3_MAN, 2) == pytest.approx(12.3, abs=0.06)

    def test_man_untreated_ten_year_risk(self):
        assert self._risk(FIGURE3_MAN, 10) == pytest.approx(41.8, abs=0.06)

    def test_man_untreated_lifetime_risk(self):
        result = self.calc.calculate({**FIGURE3_MAN, "years": 10})
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value == (
            pytest.approx(60.9, abs=0.06)
        )

    def test_man_on_sglt2i_two_year_risk(self):
        assert self._risk(FIGURE3_MAN, 2, ["sglt2_inhibitor"]) == pytest.approx(10.1, abs=0.06)

    def test_man_on_sglt2i_ten_year_risk(self):
        assert self._risk(FIGURE3_MAN, 10, ["sglt2_inhibitor"]) == pytest.approx(35.6, abs=0.06)

    def test_man_on_sglt2i_lifetime_risk(self):
        result = self.calc.calculate(
            {**FIGURE3_MAN, "years": 10, "therapies": ["sglt2_inhibitor"]}
        )
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value == (
            pytest.approx(53.8, abs=0.06)
        )

    @pytest.mark.parametrize(
        "years, untreated, treated, reduction",
        [(2, 12.35, 10.13, 2.2), (10, 41.83, 35.59, 6.2)],
    )
    def test_man_absolute_risk_reduction(self, years, untreated, treated, reduction):
        assert self._risk(FIGURE3_MAN, years) == pytest.approx(untreated, abs=0.06)
        assert self._risk(FIGURE3_MAN, years, ["sglt2_inhibitor"]) == pytest.approx(
            treated, abs=0.06
        )
        assert untreated - treated == pytest.approx(reduction, abs=0.06)

    def test_man_event_free_years_gained(self):
        """Figure 3: "+ 1.7 event-free years gained from treatment"."""
        before = self.calc.calculate({**FIGURE3_MAN, "years": 10})
        after = self.calc.calculate(
            {**FIGURE3_MAN, "years": 10, "therapies": ["sglt2_inhibitor"]}
        )
        gain = (
            get_measure(after, "hf_hosp_free_life_expectancy").value
            - get_measure(before, "hf_hosp_free_life_expectancy").value
        )
        assert gain == pytest.approx(1.7, abs=0.05)

    def test_man_lifetime_risks_stay_below_one(self):
        result = self.calc.calculate({**FIGURE3_MAN, "years": 10})
        lifetime = get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value
        competing = get_measure(result, "competing_non_cv_death_10y").value
        assert lifetime == pytest.approx(60.91, abs=0.01)
        assert lifetime + competing < 100.0


# ── Golden test 3: Table 2 hazard ratios ─────────────────────────────────────

class TestTable2HazardRatios:
    """Every Table 2 HR recovered from the coefficients, to printed precision."""

    @pytest.mark.parametrize(
        "sex, outcome, key, expected",
        [
            ("female", "hf", "diabetes", 1.53),  # at age 70, with the interaction
            ("male", "hf", "diabetes", 1.39),
            ("female", "hf", "current_smoking", 1.16),
            ("male", "hf", "current_smoking", 1.19),
            ("female", "ncv", "current_smoking", 0.96),
            ("male", "ncv", "current_smoking", 1.30),
            ("female", "hf", "nyha_iii_iv", 1.24),
            ("male", "hf", "nyha_iii_iv", 1.34),
            ("female", "ncv", "nyha_iii_iv", 1.37),
            ("male", "ncv", "nyha_iii_iv", 1.29),
            ("female", "hf", "ischemic_heart_disease", 1.20),
            ("male", "hf", "ischemic_heart_disease", 1.15),
            ("female", "ncv", "ischemic_heart_disease", 0.86),
            ("male", "ncv", "ischemic_heart_disease", 0.86),
            ("female", "hf", "copd", 1.30),
            ("male", "hf", "copd", 1.33),
            ("female", "ncv", "copd", 2.05),
            ("male", "ncv", "copd", 1.76),
            ("female", "hf", "atrial_fibrillation", 1.21),
            ("male", "hf", "atrial_fibrillation", 1.16),
            ("female", "ncv", "atrial_fibrillation", 0.86),
            ("male", "ncv", "atrial_fibrillation", 0.90),
            ("female", "hf", "prior_hf_hospitalization", 1.38),
            ("male", "hf", "prior_hf_hospitalization", 1.38),
            ("female", "ncv", "prior_hf_hospitalization", 1.14),
            ("male", "ncv", "prior_hf_hospitalization", 1.23),
        ],
    )
    def test_binary_hazard_ratios(self, sex, outcome, key, expected):
        coefficients = {
            ("female", "hf"): _HF_CV_DEATH_COEFFICIENTS_FEMALE,
            ("male", "hf"): _HF_CV_DEATH_COEFFICIENTS_MALE,
            ("female", "ncv"): _NON_CV_DEATH_COEFFICIENTS_FEMALE,
            ("male", "ncv"): _NON_CV_DEATH_COEFFICIENTS_MALE,
        }[(sex, outcome)]
        assert coefficients[key] != 0.0
        if key == "nyha_iii_iv":
            overrides = {"sex": sex, "age": 70, "nyha_class": "iii"}
        elif key == "prior_hf_hospitalization":
            overrides = {"sex": sex, "age": 70, "hf_hospitalization": "prior"}
        else:
            overrides = {"sex": sex, "age": 70, key: True}
        base = _lp(sex=sex, age=70)
        with_term = _lp(**overrides)
        index = 0 if outcome == "hf" else 1
        assert math.exp(with_term[index] - base[index]) == pytest.approx(expected, abs=0.006)

    @pytest.mark.parametrize(
        "sex, outcome, overrides, expected",
        [
            # NT-proBNP 4000 vs 800 pg/mL (log transformation)
            ("female", "hf", {"ntprobnp": 4000}, 1.47),
            ("male", "hf", {"ntprobnp": 4000}, 1.50),
            ("female", "ncv", {"ntprobnp": 4000}, 1.44),
            ("male", "ncv", {"ntprobnp": 4000}, 1.33),
            # BMI 35 vs 25 kg/m2 (cubic transformation)
            ("female", "hf", {"bmi": 35}, 1.14),
            ("male", "hf", {"bmi": 35}, 1.24),
            ("female", "ncv", {"bmi": 35}, 0.88),
            ("male", "ncv", {"bmi": 35}, 0.94),
            # Haemoglobin 7 vs 8.5 mmol/L (squared transformation)
            ("female", "hf", {"hemoglobin_mmol_l": 7.0}, 1.10),
            ("male", "hf", {"hemoglobin_mmol_l": 7.0}, 1.13),
            ("female", "ncv", {"hemoglobin_mmol_l": 7.0}, 1.21),
            ("male", "ncv", {"hemoglobin_mmol_l": 7.0}, 1.28),
            # eGFR 35 vs 65 mL/min/1.73 m2 (squared transformation)
            ("female", "hf", {"egfr": 35}, 1.24),
            ("male", "hf", {"egfr": 35}, 1.17),
            ("female", "ncv", {"egfr": 35}, 1.29),
            ("male", "ncv", {"egfr": 35}, 1.12),
            # Heart rate 80 vs 60 b.p.m. (squared transformation)
            ("female", "hf", {"heart_rate": 80}, 1.06),
            ("male", "hf", {"heart_rate": 80}, 1.14),
            ("female", "ncv", {"heart_rate": 80}, 1.22),
            ("male", "ncv", {"heart_rate": 80}, 1.18),
        ],
    )
    def test_continuous_hazard_ratios(self, sex, outcome, overrides, expected):
        """Table 2 quotes each continuous HR against its own reference value."""
        # The comparison values Table 2 names: NT-proBNP 800, Hb 8.5, HR 60;
        # BMI 25 and eGFR 65 are already the model's centring values.
        reference = {"ntprobnp": 800, "hemoglobin_mmol_l": 8.5, "heart_rate": 60}
        base_overrides = {"sex": sex, "age": 70}
        base_overrides.update(reference)
        combined = dict(base_overrides)
        combined.update(overrides)
        base = _lp(**base_overrides)
        with_term = _lp(**combined)
        index = 0 if outcome == "hf" else 1
        assert math.exp(with_term[index] - base[index]) == pytest.approx(expected, abs=0.006)

    @pytest.mark.parametrize(
        "sex, outcome, expected",
        [("female", "hf", 1.61), ("male", "hf", 1.58), ("female", "ncv", 0.73), ("male", "ncv", 0.71)],
    )
    def test_age_hazard_ratio_per_ten_years(self, sex, outcome, expected):
        younger = _lp(sex=sex, age=60)
        older = _lp(sex=sex, age=70)
        index = 0 if outcome == "hf" else 1
        assert math.exp(older[index] - younger[index]) == pytest.approx(expected, abs=0.006)

    @pytest.mark.parametrize(
        "sex, expected",
        [
            ("female", 2.06),  # women, HF hospitalization or CV death
            ("male", 1.97),
        ],
    )
    def test_first_year_adjustment_hazard_ratio(self, sex, expected):
        """Table 2 row "HF hospitalization in past 6 months" is the first-year term."""
        adjustment = _FIRST_YEAR_ADJUSTMENT[sex]["hf_cv_death"]
        assert math.exp(adjustment) == pytest.approx(expected, abs=0.006)

    @pytest.mark.parametrize("sex", ["female", "male"])
    def test_first_year_adjustment_non_cv_hazard_ratio(self, sex):
        """Table 2: 1.26 for both sexes' competing outcome."""
        assert math.exp(_FIRST_YEAR_ADJUSTMENT[sex]["non_cv_death"]) == pytest.approx(
            1.26, abs=0.006
        )

    @pytest.mark.parametrize(
        "sex, expected", [("female", 1.53), ("male", 1.39)]
    )
    def test_diabetes_hazard_ratio_at_age_70(self, sex, expected):
        """Table 2 footnote a: the diabetes HR is quoted for age 70."""
        base = _lp(sex=sex, age=70)
        diabetic = _lp(sex=sex, age=70, diabetes=True)
        hr = math.exp(diabetic[0] - base[0])
        assert hr == pytest.approx(expected, abs=0.006)

    def test_diabetes_hazard_ratio_falls_with_age(self):
        """The age interaction makes the diabetes HR shrink as the patient ages."""
        for sex in ("female", "male"):
            hrs = []
            for age in (50, 70, 88):
                base = _lp(sex=sex, age=age)
                diabetic = _lp(sex=sex, age=age, diabetes=True)
                hrs.append(math.exp(diabetic[0] - base[0]))
            assert hrs[0] > hrs[1] > hrs[2]
            assert hrs[0] > 2.0

    def test_diabetes_hazard_ratio_is_one_near_the_crossover_age(self):
        """exp(dm - dm_age*age) crosses 1 around age 94 (women) / 86 (men)."""
        for sex, dm, slope in (
            ("female", 1.64364704252, _DIABETES_AGE_INTERACTION["female"]),
            ("male", 1.8095133714, _DIABETES_AGE_INTERACTION["male"]),
        ):
            crossover = -dm / slope
            assert 80 < crossover < 100


# ── Baseline survival tables ─────────────────────────────────────────────────

class TestBaselineSurvivalTables:
    """Transcription and shape of Supplementary Tables S7a / S7b."""

    @pytest.mark.parametrize(
        "table",
        [_BASELINE_3M_SURVIVAL_HF_CV_DEATH, _BASELINE_3M_SURVIVAL_NON_CV_DEATH],
        ids=["S7a", "S7b"],
    )
    def test_table_has_200_quarter_age_intervals(self, table):
        assert len(table) == N_INTERVALS == 200
        assert sorted(table) == _QUARTER_AGES
        assert min(table) == 40.0
        assert max(table) == 89.75

    @pytest.mark.parametrize(
        "table",
        [_BASELINE_3M_SURVIVAL_HF_CV_DEATH, _BASELINE_3M_SURVIVAL_NON_CV_DEATH],
        ids=["S7a", "S7b"],
    )
    def test_all_survivals_are_probabilities(self, table):
        for women, men in table.values():
            assert 0.0 < women < 1.0
            assert 0.0 < men < 1.0

    @pytest.mark.parametrize(
        "age, women, men",
        [
            (40.00, 0.991152, 0.993511),
            (40.25, 0.991332, 0.993579),
            (65.00, 0.99711, 0.996564),
            (75.00, 0.997602, 0.997077),
            (81.00, 0.997689, 0.997157),
            (89.50, 0.997554, 0.996894),
            (89.75, 0.997546, 0.99688),
        ],
    )
    def test_s7a_spot_values(self, age, women, men):
        assert _BASELINE_3M_SURVIVAL_HF_CV_DEATH[age] == (women, men)

    @pytest.mark.parametrize(
        "age, women, men",
        [
            (40.00, 0.998331, 0.998386),
            (40.25, 0.998301, 0.998351),
            (65.00, 0.98991, 0.986547),
            (75.00, 0.979276, 0.968584),
            (81.00, 0.968082, 0.947743),
            (89.50, 0.941153, 0.892543),
            (89.75, 0.940085, 0.890241),
        ],
    )
    def test_s7b_spot_values(self, age, women, men):
        assert _BASELINE_3M_SURVIVAL_NON_CV_DEATH[age] == (women, men)

    def test_s7a_is_not_monotone_and_peaks_near_age_81(self):
        """LOESS smoothing of a cohort with median age 80: real, not a typo."""
        women = [_BASELINE_3M_SURVIVAL_HF_CV_DEATH[a][0] for a in _QUARTER_AGES]
        assert women[0] < women[160]  # age 40 < age 80
        peak = max(range(len(women)), key=lambda i: women[i])
        assert _QUARTER_AGES[peak] == pytest.approx(81.0, abs=1.0)
        assert women[-1] < women[peak]

    def test_s7b_is_strictly_decreasing(self):
        """The competing outcome was smoothed with a monotone exponential fit."""
        for sex_index in (0, 1):
            series = [_BASELINE_3M_SURVIVAL_NON_CV_DEATH[a][sex_index] for a in _QUARTER_AGES]
            assert all(b < a for a, b in zip(series, series[1:]))

    def test_the_two_baseline_series_cross_once_near_age_51(self):
        """S7a's LOESS-smoothed survival starts BELOW S7b and crosses it once.

        Consequence of the smoothing: the reference patient's modelled hazard of
        HF hospitalization or CV death is highest at young ages (few SwedeHF
        patients there) and falls until about age 81. Real, not a typo - see the
        module docstring.
        """
        above = [
            _BASELINE_3M_SURVIVAL_HF_CV_DEATH[a][0] > _BASELINE_3M_SURVIVAL_NON_CV_DEATH[a][0]
            for a in _QUARTER_AGES
        ]
        assert above[0] is False and above[-1] is True
        assert sum(1 for x, y in zip(above, above[1:]) if x != y) == 1
        assert _QUARTER_AGES[above.index(True)] == pytest.approx(51.5, abs=0.5)


# ── Linear predictors ────────────────────────────────────────────────────────

class TestLinearPredictors:
    """Closed-form checks on each term of the four Table S8 linear predictors."""

    @pytest.mark.parametrize(
        "sex, outcome, centering",
        [
            ("female", "hf", _SEX_CENTERING_HF_CV_DEATH["female"]),
            ("female", "ncv", _SEX_CENTERING_NON_CV_DEATH["female"]),
            ("male", "hf", _SEX_CENTERING_HF_CV_DEATH["male"]),
            ("male", "ncv", _SEX_CENTERING_NON_CV_DEATH["male"]),
        ],
    )
    def test_reference_patient_lp_is_minus_ln_centering(self, sex, outcome, centering):
        """At every centring value, the LP collapses to -ln(sex centering factor)."""
        index = 0 if outcome == "hf" else 1
        assert _lp(sex=sex)[index] == pytest.approx(-math.log(centering), abs=1e-12)

    @pytest.mark.parametrize(
        "sex, outcome, key",
        [
            (sex, outcome, key)
            for sex in ("female", "male")
            for outcome in ("hf", "ncv")
            for key in (
                "current_smoking",
                "copd",
                "atrial_fibrillation",
                "ischemic_heart_disease",
            )
        ],
    )
    def test_binary_term_adds_its_coefficient(self, sex, outcome, key):
        coefficients = {
            ("female", "hf"): _HF_CV_DEATH_COEFFICIENTS_FEMALE,
            ("male", "hf"): _HF_CV_DEATH_COEFFICIENTS_MALE,
            ("female", "ncv"): _NON_CV_DEATH_COEFFICIENTS_FEMALE,
            ("male", "ncv"): _NON_CV_DEATH_COEFFICIENTS_MALE,
        }[(sex, outcome)]
        index = 0 if outcome == "hf" else 1
        base = _lp(sex=sex)
        with_term = _lp(sex=sex, **{key: True})
        assert with_term[index] - base[index] == pytest.approx(coefficients[key], abs=1e-12)

    @pytest.mark.parametrize("sex", ["female", "male"])
    def test_nyha_iii_and_iv_are_equivalent_and_i_ii_are_zero(self, sex):
        index = 0
        base = _lp(sex=sex, nyha_class="i")
        for high in ("iii", "iv"):
            assert (
                _lp(sex=sex, nyha_class=high)[index] - base[index]
                == pytest.approx(
                    (_HF_CV_DEATH_COEFFICIENTS_MALE if sex == "male"
                     else _HF_CV_DEATH_COEFFICIENTS_FEMALE)["nyha_iii_iv"],
                    abs=1e-12,
                )
            )
        for low in ("ii",):
            assert _lp(sex=sex, nyha_class=low)[index] == pytest.approx(base[index], abs=1e-15)

    @pytest.mark.parametrize("sex", ["female", "male"])
    def test_hf_hospitalization_states_grade_the_prior_term(self, sex):
        index = 0
        base = _lp(sex=sex, hf_hospitalization="never")
        prior = _lp(sex=sex, hf_hospitalization="prior")
        coefficients = (
            _HF_CV_DEATH_COEFFICIENTS_MALE if sex == "male"
            else _HF_CV_DEATH_COEFFICIENTS_FEMALE
        )
        assert prior[index] - base[index] == pytest.approx(
            coefficients["prior_hf_hospitalization"], abs=1e-12
        )
        # "recent" carries the prior term too; the extra first-year constant is
        # applied per interval, not in this interval-free helper.
        recent = _linear_predictors(
            _validated(sex=sex, hf_hospitalization="recent"),
            _centered_terms(_validated(sex=sex, hf_hospitalization="recent")),
            float(REFERENCE["age"]),
            False,
            0.0,
        )
        assert recent[index] == pytest.approx(prior[index], abs=1e-15)

    @pytest.mark.parametrize(
        "field, value, expected_term",
        [
            ("ntprobnp", 2500, math.log(2500) - math.log(1250)),
            ("ntprobnp", 1250, 0.0),
            ("bmi", 30.0, 5.0),
            ("heart_rate", 90.0, 10.0),
            ("egfr", 50.0, -15.0),
            ("hemoglobin_mmol_l", 7.0, -1.0),
        ],
    )
    def test_centred_transforms(self, field, value, expected_term):
        terms = _centered_terms(_validated(**{field: value}))
        key = {
            "ntprobnp": "ln_ntprobnp",
            "bmi": "bmi",
            "heart_rate": "heart_rate",
            "egfr": "egfr",
            "hemoglobin_mmol_l": "hemoglobin",
        }[field]
        assert terms[key] == pytest.approx(expected_term, abs=1e-12)

    @pytest.mark.parametrize(
        "field, value, expected",
        [
            ("bmi", 30.0, 30.0 ** 2 - 25.0 ** 2),
            ("heart_rate", 90.0, 90.0 ** 2 - 80.0 ** 2),
            ("egfr", 50.0, 50.0 ** 2 - 65.0 ** 2),
            ("hemoglobin_mmol_l", 7.0, 7.0 ** 2 - 8.0 ** 2),
        ],
    )
    def test_squared_terms_are_centred_not_raw(self, field, value, expected):
        terms = _centered_terms(_validated(**{field: value}))
        assert terms[f"{field if field != 'hemoglobin_mmol_l' else 'hemoglobin'}_squared"] == (
            pytest.approx(expected, abs=1e-12)
        )

    def test_bmi_cubic_term_is_centred(self):
        terms = _centered_terms(_validated(bmi=30.0))
        assert terms["bmi_cubed"] == pytest.approx(30.0 ** 3 - 25.0 ** 3, abs=1e-9)

    def test_age_term_uses_the_baseline_age(self):
        terms = _centered_terms(_validated(age=75))
        assert terms["age"] == 35.0

    def test_no_male_term_exists(self):
        """Sex selects a model; it is not a predictor inside one model."""
        for coefficients in (
            _HF_CV_DEATH_COEFFICIENTS_FEMALE,
            _HF_CV_DEATH_COEFFICIENTS_MALE,
            _NON_CV_DEATH_COEFFICIENTS_FEMALE,
            _NON_CV_DEATH_COEFFICIENTS_MALE,
        ):
            assert "male" not in coefficients
            assert "sex" not in coefficients

    def test_both_sexes_have_the_same_predictor_set(self):
        assert set(_HF_CV_DEATH_COEFFICIENTS_FEMALE) == set(_HF_CV_DEATH_COEFFICIENTS_MALE)
        assert set(_NON_CV_DEATH_COEFFICIENTS_FEMALE) == set(_NON_CV_DEATH_COEFFICIENTS_MALE)
        assert len(_HF_CV_DEATH_COEFFICIENTS_FEMALE) == 18

    def test_non_cv_model_has_no_age_interaction_coefficient(self):
        """Table 2's non-CV diabetes HRs are constant, unlike the primary ones."""
        for sex in ("female", "male"):
            base = _lp(sex=sex, age=50)
            far = _lp(sex=sex, age=85)
            diabetic_base = _lp(sex=sex, age=50, diabetes=True)
            diabetic_far = _lp(sex=sex, age=85, diabetes=True)
            assert (diabetic_far[1] - far[1]) - (diabetic_base[1] - base[1]) == pytest.approx(
                0.0, abs=1e-12
            )


# ── Time-varying terms ───────────────────────────────────────────────────────

class TestTimeVaryingTerms:
    """The two terms that make the linear predictor interval-dependent."""

    @staticmethod
    def _relative_hazards(table, sex: str) -> list[float]:
        """exp(LP) recovered interval by interval from the primary outcome."""
        sex_index = 1 if sex == "male" else 0
        return [
            math.log(iv.hf_cv_death_survival)
            / math.log(_BASELINE_3M_SURVIVAL_HF_CV_DEATH[iv.age][sex_index])
            for iv in table.intervals
        ]

    @pytest.mark.parametrize("sex", ["female", "male"])
    def test_first_year_adjustment_applies_to_exactly_four_intervals(self, sex):
        recent = _run_lifetable(_validated(sex=sex, hf_hospitalization="recent"), 0.0)
        prior = _run_lifetable(_validated(sex=sex, hf_hospitalization="prior"), 0.0)
        hazards_recent = self._relative_hazards(recent, sex)
        hazards_prior = self._relative_hazards(prior, sex)
        adjustment = _FIRST_YEAR_ADJUSTMENT[sex]["hf_cv_death"]
        assert hazards_prior == pytest.approx([hazards_prior[0]] * len(hazards_prior), rel=1e-12)
        assert hazards_recent[4:] == pytest.approx(hazards_prior[4:], rel=1e-12)
        assert hazards_recent[:4] == pytest.approx(
            [hazards_prior[0] * math.exp(adjustment)] * 4, rel=1e-9
        )

    @pytest.mark.parametrize("state", ["never", "prior"])
    def test_no_first_year_step_without_a_recent_hospitalization(self, state):
        table = _run_lifetable(_validated(hf_hospitalization=state), 0.0)
        hazards = self._relative_hazards(table, "female")
        assert hazards == pytest.approx([hazards[0]] * len(hazards), rel=1e-12)

    def test_recent_hospitalization_raises_short_horizon_risk_most(self):
        calc = LifePreservedCalculator()
        base = _risk(calc.calculate({**FIGURE3_WOMAN, "years": 2}), 2)
        recent = _risk(
            calc.calculate({**FIGURE3_WOMAN, "years": 2, "hf_hospitalization": "recent"}), 2
        )
        assert recent - base == pytest.approx(10.39, abs=0.02)

    def test_recent_hospitalization_effect_fades_over_a_long_horizon(self):
        calc = LifePreservedCalculator()
        base = _risk(calc.calculate({**FIGURE3_WOMAN, "years": 10}), 10)
        recent = _risk(
            calc.calculate({**FIGURE3_WOMAN, "years": 10, "hf_hospitalization": "recent"}), 10
        )
        assert recent - base < 5.0

    def test_diabetes_interaction_uses_the_interval_age(self):
        """The discriminating case: Figure 3's diabetic man.

        With the interaction evaluated at each interval's age his 10-year risk
        is 41.83% and his lifetime risk 60.91%; freezing it at the baseline age
        gives 44.85% and 67.91%, neither of which matches the published 35.6%
        residual + 6.2% reduction at 10 years.
        """
        p = _validated(**FIGURE3_MAN)
        table = _run_lifetable(p, 0.0)
        assert table.risk_at_year(10) * 100 == pytest.approx(41.83, abs=0.01)
        assert table.hf_cv_death_risk * 100 == pytest.approx(60.91, abs=0.01)

        terms = _centered_terms(p)
        assert _run_lifetable_with_frozen_diabetes_interaction(p, terms, 10) * 100 == (
            pytest.approx(44.85, abs=0.05)
        )
        assert _run_lifetable_with_frozen_diabetes_interaction(p, terms, None) * 100 == (
            pytest.approx(67.91, abs=0.05)
        )

    def test_diabetes_interaction_changes_the_lp_between_intervals(self):
        p = _validated(diabetes=True, age=60)
        terms = _centered_terms(p)
        lp_60 = _linear_predictors(p, terms, 60.0, False, 0.0)[0]
        lp_80 = _linear_predictors(p, terms, 80.0, False, 0.0)[0]
        assert lp_80 - lp_60 == pytest.approx(
            _DIABETES_AGE_INTERACTION["female"] * 20.0, abs=1e-12
        )

    def test_no_interval_lp_drift_without_diabetes(self):
        p = _validated(diabetes=False, age=60)
        terms = _centered_terms(p)
        assert _linear_predictors(p, terms, 60.0, False, 0.0)[0] == (
            _linear_predictors(p, terms, 85.0, False, 0.0)[0]
        )


def _run_lifetable_with_frozen_diabetes_interaction(
    p, terms, years: int | None
) -> float:
    """Alternative reading of Table S8, kept only to prove it is the wrong one."""
    from cardioriskmcp.calculators.life_preserved import (
        _BASELINE_3M_SURVIVAL_HF_CV_DEATH as S7A,
        _BASELINE_3M_SURVIVAL_NON_CV_DEATH as S7B,
    )

    sex_index = 1 if p.sex == "male" else 0
    start = round((p.age - MIN_AGE) * 4)
    stop = N_INTERVALS if years is None else start + years * INTERVALS_PER_YEAR
    cum_ef, cum_h = 1.0, 0.0
    for index in range(start, stop):
        age = _QUARTER_AGES[index]
        lp_h, lp_n = _linear_predictors(p, terms, float(p.age), False, 0.0)
        s_h = S7A[age][sex_index] ** math.exp(lp_h)
        s_n = S7B[age][sex_index] ** math.exp(lp_n)
        cum_h += cum_ef * (1 - s_h)
        cum_ef *= max(0.0, s_h + s_n - 1)
    return cum_h


# ── Horizons ─────────────────────────────────────────────────────────────────

class TestHorizonsAndMonotonicity:
    """Horizon arithmetic on a 3-month grid, and the age-90 ceiling."""

    calc = LifePreservedCalculator()

    @pytest.mark.parametrize("years", [2, 3, 4, 5, 6, 7, 8, 9, 10])
    def test_risk_is_non_decreasing_in_horizon(self, years):
        shorter = _risk(self.calc.calculate({**FIGURE3_MAN, "years": years - 1}), years - 1)
        longer = _risk(self.calc.calculate({**FIGURE3_MAN, "years": years}), years)
        assert longer >= shorter

    def test_lifetime_risk_is_at_least_any_horizon(self):
        result = self.calc.calculate({**FIGURE3_WOMAN, "years": 5})
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value >= (
            _risk(result, 5)
        )

    def test_one_year_risk_available_at_age_89(self):
        result = self.calc.calculate(_params(age=89, years=1))
        assert _risk(result, 1) == pytest.approx(9.36, abs=0.01)
        assert (
            get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value
            == _risk(result, 1)
        )

    def test_two_year_horizon_at_age_89_rejected(self):
        with pytest.raises(ValueError, match="age ceiling of 90"):
            self.calc.calculate(_params(age=89, years=2))

    def test_ten_year_horizon_at_age_81_rejected(self):
        with pytest.raises(ValueError, match="at most 9 years"):
            self.calc.calculate(_params(age=81, years=10))

    def test_headline_equals_the_ten_year_measure_when_the_horizon_is_ten_years(self):
        result = self.calc.calculate({**FIGURE3_WOMAN, "years": 10})
        assert_headline(result, "hf_hosp_or_cv_death_risk_10y")
        assert _risk(result, 10) == get_measure(result, "hf_hosp_or_cv_death_risk_10y").value

    def test_risk_10y_measure_is_null_above_age_80(self):
        result = self.calc.calculate({**FIGURE3_WOMAN, "age": 81, "years": 2})
        assert_value(result, "hf_hosp_or_cv_death_risk_10y", None)
        assert any(
            "No 10-year estimate" in message
            for message in _messages(result, "value_not_available")
        )

    def test_risk_10y_measure_is_present_at_age_80(self):
        result = self.calc.calculate({**FIGURE3_WOMAN, "age": 80, "years": 2})
        assert get_measure(result, "hf_hosp_or_cv_death_risk_10y").value is not None

    def test_a_null_horizon_states_its_reason_and_keeps_its_headline(self):
        """Design §5.4 / §8.2: a horizon past the table is null, not absent.

        Age 85 with the default 2-year selector: the selected horizon is inside
        the lifetable, so the headline stays numeric while the 6- to 10-year
        measures have no table left to read. No other measure is promoted into
        the headline slot, and a null headline is unreachable here because the
        `age + years <= 90` guard keeps the selected horizon inside Table S7.
        """
        result = self.calc.calculate(_params(age=85, years=2))
        assert_headline(result, "hf_hosp_or_cv_death_risk_2y")
        # 14.25 is the pre-migration `score` for this input, confirmed against
        # HEAD's module by the band-delta sweep in the commit body.
        assert_value(result, "hf_hosp_or_cv_death_risk_2y", 14.25)
        for years in (6, 7, 8, 9, 10):
            measure = get_measure(result, f"hf_hosp_or_cv_death_risk_{years}y")
            assert measure.value is None
            assert measure.band is None
            assert measure.band_scale is None
            assert measure.band_thresholds is None
            assert measure.interpretation == (
                f"{measure.label}: not available — "
                f"{_lifetable_null_reason(years)}."
            )
        for years in (1, 2, 3, 4, 5):
            assert get_measure(result, f"hf_hosp_or_cv_death_risk_{years}y").value is not None
        # The lifetime run always ends at 90, so it is never null.
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value is not None

    def test_default_horizon_is_two_years(self):
        model = self.calc.get_input_model()
        assert model.model_fields["years"].default == 2
        result = self.calc.calculate(FIGURE3_WOMAN)
        assert result.headline == "hf_hosp_or_cv_death_risk_2y"
        assert _risk(result, 2) == _risk(
            self.calc.calculate({**FIGURE3_WOMAN, "years": 2}), 2
        )

    @pytest.mark.parametrize("years", [0, 11])
    def test_years_outside_one_to_ten_rejected(self, years):
        with pytest.raises(ValidationError):
            self.calc.calculate(_params(years=years))

    def test_every_eligible_age_has_a_one_year_prediction(self):
        for age in range(MIN_AGE, MAX_AGE):
            result = self.calc.calculate(_params(age=age, years=1))
            assert 0.0 < _risk(result, 1) < 100.0

    def test_risk_increases_with_age_at_a_fixed_horizon(self):
        risks = [
            _risk(self.calc.calculate(_params(age=age, years=1)), 1)
            for age in (50, 60, 70, 80)
        ]
        assert risks == sorted(risks)
        assert risks[0] < risks[-1]

    def test_every_horizon_the_lifetable_yields_is_a_measure_on_every_call(self):
        """Design §5.2: the `years` selector does not filter data.

        One call at `years=2` carries all ten yearly horizons and the lifetime
        run, and they are the same numbers the same patient produces at each of
        those selectors — the selector moves the headline pointer and renames
        the competing-death key, nothing else.
        """
        result = self.calc.calculate({**FIGURE3_WOMAN, "years": 2})
        for years in range(1, 11):
            assert _risk(result, years) == _risk(
                self.calc.calculate({**FIGURE3_WOMAN, "years": years}), years
            )
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value == (
            get_measure(
                self.calc.calculate({**FIGURE3_WOMAN, "years": 10}),
                "hf_hosp_or_cv_death_risk_lifetime",
            ).value
        )


# ── Treatment hazard ratios ──────────────────────────────────────────────────

class TestTreatmentHazardRatios:
    """Table S5 hazard ratios and the on-treatment lifetable."""

    calc = LifePreservedCalculator()

    @pytest.mark.parametrize(
        "therapy, hr",
        [
            (LifePreservedTherapy.SGLT2_INHIBITOR, 0.81),
            (LifePreservedTherapy.FINERENONE, 0.84),
            (LifePreservedTherapy.SEMAGLUTIDE, 0.69),
            (LifePreservedTherapy.TIRZEPATIDE, 0.62),
        ],
    )
    def test_table_s5_values(self, therapy, hr):
        assert _THERAPY_HAZARD_RATIOS[therapy] == hr

    def test_no_therapies_means_no_adjustment(self):
        assert _treatment_hazard_ratio(_validated()) == 1.0
        # The measure reports what was applied: 1.0, not null (see the module's
        # `TREATMENT_HAZARD_RATIO` declaration and design §5.4).
        assert_value(self.calc.calculate(_params()), "treatment_hazard_ratio", 1.0)

    def test_combinations_multiply_their_hazard_ratios(self):
        p = _validated(therapies=["sglt2_inhibitor", "finerenone"])
        assert _treatment_hazard_ratio(p) == pytest.approx(0.81 * 0.84, abs=1e-12)

    def test_a_single_therapy_lowers_the_primary_risk(self):
        untreated = _risk(self.calc.calculate({**FIGURE3_WOMAN, "years": 2}), 2)
        treated = _risk(
            self.calc.calculate(
                {**FIGURE3_WOMAN, "years": 2, "therapies": ["sglt2_inhibitor"]}
            ),
            2,
        )
        assert treated < untreated

    def test_the_competing_lp_is_untouched_by_treatment(self):
        """Table S5: "Assumed no effect" on non-CV death."""
        p = _validated(**FIGURE3_WOMAN)
        terms = _centered_terms(p)
        base = _linear_predictors(p, terms, 75.0, False, 0.0)
        treated = _linear_predictors(p, terms, 75.0, False, math.log(0.81))
        assert base[1] == pytest.approx(treated[1], abs=1e-15)
        assert treated[0] - base[0] == pytest.approx(math.log(0.81), abs=1e-15)

    def test_treatment_lengthens_hf_hospitalization_free_life_expectancy(self):
        before = self.calc.calculate({**FIGURE3_MAN, "years": 10})
        after = self.calc.calculate(
            {**FIGURE3_MAN, "years": 10, "therapies": ["sglt2_inhibitor"]}
        )
        assert get_measure(after, "hf_hosp_free_life_expectancy").value > (
            get_measure(before, "hf_hosp_free_life_expectancy").value
        )

    @pytest.mark.parametrize(
        "alias", ["sglt2_inhibitor", "SGLT2i", "sglt2", "SGLT2-inhibitor", "empagliflozin"]
    )
    def test_therapy_aliases(self, alias):
        result = self.calc.calculate(_params(therapies=[alias]))
        assert_value(result, "treatment_hazard_ratio", 0.81)

    def test_therapy_as_a_bare_string_is_accepted(self):
        result = self.calc.calculate(_params(therapies="finerenone"))
        assert_value(result, "treatment_hazard_ratio", 0.84)

    def test_unknown_therapy_rejected(self):
        with pytest.raises(ValidationError):
            self.calc.calculate(_params(therapies=["viagra"]))

    def test_on_treatment_warning_names_the_hazard_ratio(self):
        result = self.calc.calculate(
            {**FIGURE3_WOMAN, "therapies": ["sglt2_inhibitor", "finerenone"]}
        )
        messages = _messages(result, "regimen_adjustment_applied")
        assert any("ON-TREATMENT" in message and "0.68" in message for message in messages)
        assert_value(result, "treatment_hazard_ratio", 0.6804)

    @pytest.mark.parametrize("therapy", ["semaglutide", "tirzepatide"])
    def test_incretin_below_bmi_27_warns(self, therapy):
        result = self.calc.calculate(_params(therapies=[therapy], bmi=25))
        assert any(
            "BMI above 27" in message
            for message in _messages(result, "therapy_evidence_gap")
        )

    @pytest.mark.parametrize("therapy", ["semaglutide", "tirzepatide"])
    def test_incretin_above_bmi_27_does_not_warn(self, therapy):
        result = self.calc.calculate(_params(therapies=[therapy], bmi=32))
        assert not any(
            "BMI above 27" in warning.message for warning in result.warnings
        )

    def test_table_s5_evidence_warning_always_accompanies_therapies(self):
        result = self.calc.calculate(_params(therapies=["sglt2_inhibitor"]))
        assert any(
            "illustrative" in message
            for message in _messages(result, "counterfactual_method")
        )

    def test_no_therapies_emits_no_treatment_warnings(self):
        result = self.calc.calculate(_params())
        codes = {warning.code for warning in result.warnings}
        assert {
            "regimen_adjustment_applied",
            "counterfactual_method",
            "therapy_evidence_gap",
        }.isdisjoint(codes)


# ── Input model ──────────────────────────────────────────────────────────────

class TestInputModel:
    """Validation, normalization and the eligibility guards."""

    def test_minimal_valid_input(self):
        p = LifePreservedInput.model_validate(_params())
        assert p.age == 40 and p.sex == "female"

    @pytest.mark.parametrize("raw,expected", [("F", "female"), ("MALE", "male"), (" Female ", "female")])
    def test_sex_normalization(self, raw, expected):
        assert LifePreservedInput.model_validate(_params(sex=raw)).sex == expected

    @pytest.mark.parametrize("raw", ["x", "other", ""])
    def test_invalid_sex_rejected(self, raw):
        with pytest.raises(ValidationError):
            LifePreservedInput.model_validate(_params(sex=raw))

    @pytest.mark.parametrize(
        "raw,expected",
        [("I", NyhaClass.I), ("2", NyhaClass.II), ("class III", NyhaClass.III),
         ("IV", NyhaClass.IV), ("nyha_4", NyhaClass.IV)],
    )
    def test_nyha_normalization(self, raw, expected):
        assert LifePreservedInput.model_validate(_params(nyha_class=raw)).nyha_class is expected

    def test_invalid_nyha_rejected(self):
        with pytest.raises(ValidationError):
            LifePreservedInput.model_validate(_params(nyha_class="v"))

    @pytest.mark.parametrize(
        "raw,expected",
        [("never", HfHospitalizationStatus.NEVER), ("no", HfHospitalizationStatus.NEVER),
         ("prior", HfHospitalizationStatus.PRIOR), ("yes", HfHospitalizationStatus.PRIOR),
         ("recent", HfHospitalizationStatus.RECENT),
         ("within_6_months", HfHospitalizationStatus.RECENT)],
    )
    def test_hf_hospitalization_normalization(self, raw, expected):
        assert (
            LifePreservedInput.model_validate(_params(hf_hospitalization=raw)).hf_hospitalization
            is expected
        )

    def test_invalid_hf_hospitalization_rejected(self):
        with pytest.raises(ValidationError):
            LifePreservedInput.model_validate(_params(hf_hospitalization="yesterday"))

    @pytest.mark.parametrize("lvef", [30, 45, 49.9])
    def test_reduced_ejection_fraction_rejected(self, lvef):
        with pytest.raises(ValueError, match="LVEF >= 50%"):
            LifePreservedCalculator().calculate(_params(lvef=lvef))

    @pytest.mark.parametrize("lvef", [50, 55, 65])
    def test_preserved_ejection_fraction_accepted(self, lvef):
        assert LifePreservedInput.model_validate(_params(lvef=lvef)).lvef == lvef

    def test_previously_reduced_lvef_rejected(self):
        with pytest.raises(ValueError, match="improved HF"):
            LifePreservedCalculator().calculate(_params(previously_reduced_lvef=True))

    @pytest.mark.parametrize("age", [39, 90, 120])
    def test_age_outside_40_to_89_rejected(self, age):
        with pytest.raises(ValidationError):
            LifePreservedInput.model_validate(_params(age=age))

    @pytest.mark.parametrize(
        "field, value",
        [
            ("ntprobnp", 10), ("ntprobnp", 40000), ("ntprobnp", -1),
            ("bmi", 14), ("bmi", 61),
            ("heart_rate", 25), ("heart_rate", 220),
            ("hemoglobin_mmol_l", 2), ("hemoglobin_mmol_l", 13),
            ("egfr", 10), ("egfr", 160),
            ("lvef", 0), ("lvef", 95),
        ],
    )
    def test_out_of_range_values_rejected(self, field, value):
        with pytest.raises(ValidationError):
            LifePreservedInput.model_validate(_params(**{field: value}))

    @pytest.mark.parametrize("field", list(REFERENCE))
    def test_every_reference_field_is_required(self, field):
        params = dict(_params())
        params.pop(field)
        with pytest.raises(ValidationError):
            LifePreservedInput.model_validate(params)

    def test_optional_fields_have_defaults(self):
        p = LifePreservedInput.model_validate(
            {k: v for k, v in _params().items() if k not in ("previously_reduced_lvef", "therapies", "years")}
        )
        assert p.previously_reduced_lvef is False
        assert p.therapies == []
        assert p.years == 2

    def test_haemoglobin_field_name_carries_the_unit(self):
        schema = LifePreservedCalculator().get_input_schema()
        assert "hemoglobin_mmol_l" in schema["properties"]
        assert "0.6206" in schema["properties"]["hemoglobin_mmol_l"]["description"]

    def test_the_horizon_guard_names_the_measure_that_replaces_it(self):
        """The error message points at a measure key, not a deleted result field."""
        with pytest.raises(ValueError, match="hf_hosp_or_cv_death_risk_lifetime"):
            LifePreservedInput.model_validate(_params(age=89, years=2))


# ── Metadata ─────────────────────────────────────────────────────────────────

class TestCalculatorMetadata:

    @pytest.fixture
    def calc(self):
        return LifePreservedCalculator()

    def test_name(self, calc):
        assert calc.name == "life_preserved"

    def test_score_unit(self, calc):
        assert calc.score_unit == "percentage"

    def test_input_model(self, calc):
        assert calc.get_input_model() is LifePreservedInput

    def test_description_names_the_population_and_endpoint(self, calc):
        d = calc.description.lower()
        for fragment in ("hfpef", "heart failure", "hospitalization", "cardiovascular death",
                         "lifetime", "nt-probnp", "haemoglobin"):
            assert fragment in d

    def test_description_distinguishes_it_from_the_incident_hf_models(self, calc):
        assert "score2_hf" in calc.description and "smart2_hf" in calc.description

    def test_guideline_anchor(self, calc):
        assert calc.guideline.episode == "ehag100"
        assert calc.guideline.bands is None
        assert "PMID 41810940" in calc.guideline.primary_publication

    def test_risk_measures_carry_no_band_and_the_base_warns(self, calc):
        """The deleted `_get_risk_level` returned "Not available"; the declaration
        plus the base's standing warning replace it (design §6.1, §6.6)."""
        result = calc.calculate({**FIGURE3_WOMAN, "years": 2})
        for years in range(1, 11):
            assert_no_band(result, f"hf_hosp_or_cv_death_risk_{years}y")
        assert_no_band(result, "hf_hosp_or_cv_death_risk_lifetime")
        warnings = assert_warning(result, "no_published_risk_categories")
        assert len(warnings) == 1
        message = warnings[0].message
        assert _NO_BANDS_REASON in message
        for years in range(1, 11):
            assert f"hf_hosp_or_cv_death_risk_{years}y" in message
        assert "hf_hosp_or_cv_death_risk_lifetime" in message
        # The three NOT_APPLICABLE keys are named nowhere.
        assert "competing_non_cv_death_2y" not in message
        assert "hf_hosp_free_life_expectancy" not in message
        assert "treatment_hazard_ratio" not in message

    def test_schema_required_fields_exclude_optionals(self, calc):
        required = set(calc.get_input_schema()["required"])
        assert required == set(REFERENCE)
        assert {"years", "therapies", "previously_reduced_lvef"}.isdisjoint(required)


# ── Warnings and edge cases ──────────────────────────────────────────────────

class TestSaturationAndWarnings:
    """Non-blocking guidance, saturation, and the censored life expectancy."""

    calc = LifePreservedCalculator()

    def test_standing_warnings_are_always_present(self):
        result = self.calc.calculate(_params())
        assert any(
            "No regional recalibration" in message
            for message in _messages(result, "external_validation_gap")
        )
        assert any(
            "Do not sum" in message
            for message in _messages(result, "do_not_sum_with_score2_cvd")
        )

    def test_no_local_recalibration_warning_names_the_overestimating_cohorts(self):
        result = self.calc.calculate(_params())
        warning = next(
            message
            for message in _messages(result, "external_validation_gap")
            if "No regional recalibration" in message
        )
        assert "EMPEROR-Preserved" in warning and "1.55" in warning

    def test_low_egfr_warns(self):
        result = self.calc.calculate(_params(egfr=25))
        assert any(
            "eGFR below 30" in message
            for message in _messages(result, "extrapolated_predictor")
        )

    def test_egfr_at_30_does_not_warn(self):
        result = self.calc.calculate(_params(egfr=30))
        assert not any("eGFR below 30" in warning.message for warning in result.warnings)

    def test_suspicious_haemoglobin_unit_warns(self):
        result = self.calc.calculate(_params(hemoglobin_mmol_l=12.0))
        assert any(
            "not g/dL" in message
            for message in _messages(result, "extrapolated_predictor")
        )

    def test_normal_haemoglobin_does_not_warn(self):
        result = self.calc.calculate(_params(hemoglobin_mmol_l=8.0))
        assert not any("not g/dL" in warning.message for warning in result.warnings)

    def test_censored_life_expectancy_at_89_warns(self):
        result = self.calc.calculate(_params(age=89, years=1))
        assert_value(result, "hf_hosp_free_life_expectancy", 90.0)
        assert any(
            "age ceiling (90.0)" in message
            for message in _messages(result, "median_age_censored")
        )

    def test_extreme_risk_saturates_instead_of_failing(self):
        result = self.calc.calculate(
            _params(
                age=85, sex="male", diabetes=True, current_smoking=True,
                hf_hospitalization="recent", copd=True, atrial_fibrillation=True,
                ischemic_heart_disease=True, nyha_class="iv", ntprobnp=8000,
                bmi=40, heart_rate=95, hemoglobin_mmol_l=6.5, egfr=25, years=1,
            )
        )
        assert _risk(result, 1) == pytest.approx(74.87, abs=0.01)
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value == (
            pytest.approx(76.36, abs=0.01)
        )
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value < 100.0

    def test_extreme_patient_saturates_without_exceeding_100(self):
        result = self.calc.calculate(
            _params(
                age=80, sex="male", diabetes=True, current_smoking=True,
                hf_hospitalization="recent", copd=True, atrial_fibrillation=True,
                ischemic_heart_disease=True, nyha_class="iv", ntprobnp=35000,
                bmi=60, heart_rate=200, hemoglobin_mmol_l=3, egfr=15, years=1,
            )
        )
        assert _risk(result, 1) < 100.0
        lifetime = get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value
        assert lifetime < 100.0
        assert lifetime > _risk(result, 1)

    def test_clamp_guard_is_defensive_not_routine(self):
        """Even the most extreme legal patient leaves event-free survival > 0.

        The clamp in _run_lifetable guards against a pathological linear
        predictor; it is not reachable through the validated input ranges.
        """
        table = _run_lifetable(
            _validated(
                age=89, sex="male", diabetes=True, current_smoking=True,
                hf_hospitalization="recent", copd=True, atrial_fibrillation=True,
                ischemic_heart_disease=True, nyha_class="iv", ntprobnp=35000,
                bmi=60, heart_rate=200, hemoglobin_mmol_l=3, egfr=15, years=1,
            ),
            0.0,
        )
        assert table.clamped_intervals == 0
        assert table.event_free_survival > 0.0

    def test_risks_and_competing_risk_never_exceed_100(self):
        result = self.calc.calculate(
            _params(
                age=89, sex="male", diabetes=True, current_smoking=True,
                hf_hospitalization="recent", copd=True, atrial_fibrillation=True,
                ischemic_heart_disease=True, nyha_class="iv", ntprobnp=35000,
                bmi=60, heart_rate=200, hemoglobin_mmol_l=3, egfr=15, years=1,
            )
        )
        assert _risk(result, 1) + get_measure(
            result, "competing_non_cv_death_1y"
        ).value <= 100.0

    def test_low_risk_patient_stays_low(self):
        result = self.calc.calculate(
            _params(age=45, ntprobnp=300, bmi=25, heart_rate=70,
                    hemoglobin_mmol_l=9.0, egfr=90, years=2)
        )
        assert _risk(result, 2) == pytest.approx(3.27, abs=0.01)
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value == (
            pytest.approx(26.82, abs=0.01)
        )

    def test_competing_risk_can_dominate_lifetime_risk_in_a_young_patient(self):
        result = self.calc.calculate(
            _params(age=45, ntprobnp=300, bmi=25, heart_rate=70,
                    hemoglobin_mmol_l=9.0, egfr=90, years=10)
        )
        assert get_measure(result, "hf_hosp_or_cv_death_risk_lifetime").value == (
            pytest.approx(26.82, abs=0.01)
        )
        assert get_measure(result, "competing_non_cv_death_10y").value < _risk(result, 10)
        table = _run_lifetable(
            _validated(age=45, ntprobnp=300, bmi=25, heart_rate=70,
                       hemoglobin_mmol_l=9.0, egfr=90),
            0.0,
        )
        assert table.non_cv_death_risk > table.hf_cv_death_risk


# ── Envelope contract (design §4, §6, §10) ───────────────────────────────────

class TestEnvelopeContract:
    """The fourteen measures one call emits, and the fields that describe them."""

    calc = LifePreservedCalculator()

    def test_default_call_emits_fourteen_measures(self):
        result = self.calc.calculate(_params())
        assert {measure.key for measure in result.scores} == {
            *[f"hf_hosp_or_cv_death_risk_{years}y" for years in range(1, 11)],
            "hf_hosp_or_cv_death_risk_lifetime",
            "competing_non_cv_death_2y",
            "hf_hosp_free_life_expectancy",
            "treatment_hazard_ratio",
        }
        assert result.audit is None

    def test_the_selector_renames_the_competing_death_key_only(self):
        result = self.calc.calculate(_params(years=5))
        keys = {measure.key for measure in result.scores}
        assert "competing_non_cv_death_5y" in keys
        assert "competing_non_cv_death_2y" not in keys
        assert_headline(result, "hf_hosp_or_cv_death_risk_5y")

    def test_the_default_years_selector_is_recorded(self):
        """Design §9.3: `years` defaults to 2, and a default is a record, not a
        warning (design §5.2 hides nothing)."""
        result = self.calc.calculate(_params())
        assert [(a.kind, a.field, a.value) for a in result.assumptions] == [
            ("defaulted_selector", "years", 2)
        ]
        assert not any(
            warning.code == "defaulted_selector" for warning in result.warnings
        )

    def test_a_supplied_selector_records_nothing(self):
        assert self.calc.calculate(_params(years=5)).assumptions == []

    def test_measure_metadata_comes_from_the_declaration(self):
        result = self.calc.calculate(_params(years=2))
        for years in range(1, 11):
            measure = get_measure(result, f"hf_hosp_or_cv_death_risk_{years}y")
            assert measure.unit == "percent"
            assert measure.direction == "higher_is_worse"
            assert measure.horizon == f"{years}y"
            assert measure.outcome == "hf_hosp_or_cv_death"
        lifetime = get_measure(result, "hf_hosp_or_cv_death_risk_lifetime")
        assert lifetime.horizon == "lifetime"
        competing = get_measure(result, "competing_non_cv_death_2y")
        assert (competing.unit, competing.horizon, competing.outcome) == (
            "percent",
            "2y",
            "non_cv_death",
        )
        expectancy = get_measure(result, "hf_hosp_free_life_expectancy")
        assert (expectancy.unit, expectancy.direction, expectancy.horizon) == (
            "years",
            "higher_is_better",
            "not_time_indexed",
        )
        hazard = get_measure(result, "treatment_hazard_ratio")
        assert (hazard.unit, hazard.direction, hazard.horizon) == (
            "ratio",
            "higher_is_worse",
            "not_time_indexed",
        )

    def test_no_measure_declares_a_clinical_action(self):
        """The guideline text this module quotes assigns no class and no
        threshold, so design §7 leaves every `actions` null."""
        result = self.calc.calculate(_params(therapies=["sglt2_inhibitor"]))
        assert all(measure.actions is None for measure in result.scores)

    def test_percentages_are_rounded_to_two_places_and_life_expectancy_to_one(self):
        result = self.calc.calculate({**FIGURE3_MAN, "years": 10})
        for years in (*range(1, 11),):
            value = get_measure(result, f"hf_hosp_or_cv_death_risk_{years}y").value
            assert round(value, 2) == value
        for key in ("hf_hosp_or_cv_death_risk_lifetime", "competing_non_cv_death_10y"):
            value = get_measure(result, key).value
            assert round(value, 2) == value
        assert round(get_measure(result, "hf_hosp_free_life_expectancy").value, 1) == (
            get_measure(result, "hf_hosp_free_life_expectancy").value
        )
        assert round(get_measure(result, "treatment_hazard_ratio").value, 4) == (
            get_measure(result, "treatment_hazard_ratio").value
        )

    def test_a_hazard_ratio_keeps_four_decimal_places(self):
        """0.81 * 0.84 = 0.6804: the 4 dp precision is declared per measure, so no
        module-level rounding survives to truncate it."""
        result = self.calc.calculate(_params(therapies=["sglt2_inhibitor", "finerenone"]))
        assert_value(result, "treatment_hazard_ratio", 0.6804)

    def test_risk_measures_carry_the_unbanded_interpretation(self):
        result = self.calc.calculate({**PUBLISHED_PATIENT, "years": 2})
        measure = get_measure(result, "hf_hosp_or_cv_death_risk_2y")
        assert measure.interpretation == (
            f"{measure.label}: 18.19%. No published risk categories — do not categorise."
        )

    def test_not_applicable_measures_carry_no_interpretation(self):
        """Design §8.1: a sentence for the hazard ratio or the median age would
        restate label and value."""
        result = self.calc.calculate(_params(therapies=["sglt2_inhibitor"]))
        for key in (
            "competing_non_cv_death_2y",
            "hf_hosp_free_life_expectancy",
            "treatment_hazard_ratio",
        ):
            assert get_measure(result, key).interpretation is None

    def test_no_sentinel_band_strings_survive(self):
        result = self.calc.calculate(_params(age=85, years=2))
        dumped = result.model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped
