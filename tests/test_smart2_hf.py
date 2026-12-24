"""Tests for the SMART2-HF incident heart failure risk calculator, migrated to
the result envelope.

All coefficients, baseline survivals and recalibration factors are those of
Supplementary Tables S7, S8 and S10 of:

    Reitsma TH et al. Prediction of incident heart failure in established
    atherosclerotic cardiovascular disease: the SMART2-HF model.
    Eur Heart J 2026;47(34):4743-4757. PMID 41810961, PMC13549727.

Verification strategy. Unlike the PAH four-strata tool, SMART2-HF *does* ship
a published worked example: the Supplementary Methods include a 30-row
individual lifetable together with the patient profile that generated it ("a
60-year-old woman from low-risk region, CAD = 1, CeVD = 0, PAD = 0, AAA = 0,
Diabetes = 0, Atrial fibrillation = 1, Current smoker = 0, BMI = 30 kg/m2,
SBP = 150 mmHg, CRP = 5 mg/L, eGFR = 70 mL/min/1.73 m2, non-HDL = 2.0 mmol/L,
yearsSinceFirstDiagnosis = 2 years"). `TestPublishedLifetable` reproduces every
row of it, which pins Table S7 transcription, both linear predictors, the sex
centering and regional EO factors, the additive event-free-survival rule and the
competing-risk weighting of interval incidences all at once.

The official reference implementation (https://tessa-r.shinyapps.io/smart2-hfapp/)
computes server-side in R and self-describes as "a place holder ... not
intended for clinical use", so no automated parity against it is available.
Note also that the medxy.ai page for this score publishes a single-hazard
10-year formula, regional factors of 0.88/1.05/1.35 and risk tiers of
<5/5-10/10-20/>20%; none of those three come from the paper and none are
implemented here.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): `result.score` becomes `hf_risk_<years>`,
`result.lifetime_risk_pct` becomes `hf_risk_lifetime`,
`result.competing_non_hf_death_pct` becomes `competing_non_hf_death_<years>`,
and `result.hf_free_life_expectancy_years` becomes `hf_free_life_expectancy` —
each read through `get_measure` at the same 2 dp / 1 dp the old `round()` calls
produced. The arithmetic in `_compute` is the arithmetic the module ran before,
so a mismatch below is a migration bug, not a test to update.

What changed is the shape. `risk_level == "Not available"` becomes a null band
triple on all four measures plus the design §6.6 standing warning the base emits
from the two shared `NoBandsPublished` declarations; the six free-text notes
become warnings with registered codes; the `years` default becomes a
`defaulted_selector` assumption (design §9.3); and the hsCRP centring default
becomes a `state="defaulted"` ledger row naming the centring value (spec §3, §4.3)
— the `imputed_input` Assumption and warning that stated it are retired.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.smart2_hf import (
    CRP_DEFAULT_MG_L,
    _BASELINE_1Y_SURVIVAL,
    _NO_BANDS_REASON,
    _linear_predictors,
    _measures_for_years,
    _run_lifetable,
    Smart2HfCalculator,
    Smart2HfInput,
    Smart2HfRegion,
)
from cardioriskmcp.core.declaration import NOT_APPLICABLE, NoBandsPublished
from cardioriskmcp.core.envelope import RiskResult, Variable
from tests.helpers.envelope import (
    cites,
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)


# ── The measure keys this calculator declares (plan Appendix A, Task 13) ──────

LIFETIME_KEY = "hf_risk_lifetime"
EXPECTANCY_KEY = "hf_free_life_expectancy"


def hf_key(years: int) -> str:
    """The incident-HF risk measure at the selected horizon (the headline)."""
    return f"hf_risk_{years}y"


def competing_key(years: int) -> str:
    """The competing non-HF death measure over the SAME horizon as the headline."""
    return f"competing_non_hf_death_{years}y"


def measure_keys(years: int) -> tuple[str, ...]:
    """All four keys one call emits."""
    return (hf_key(years), LIFETIME_KEY, competing_key(years), EXPECTANCY_KEY)


# ── The published worked example (Supplementary Methods) ─────────────────────

PUBLISHED_PATIENT = {
    "age": 60,
    "sex": "female",
    "years_since_ascvd": 2,
    "cad": True,
    "cevd": False,
    "pad": False,
    "aaa": False,
    "atrial_fibrillation": True,
    "diabetes": False,
    "current_smoking": False,
    "systolic_bp": 150,
    "bmi": 30,
    "hscrp": 5,
    "egfr": 70,
    "non_hdl_c": 2.0,
    "region": "europe_low",
}

# Rows exactly as printed in the supplementary lifetable, in percent:
# (age, interval survival HF, interval survival non-HF death, interval
#  event-free survival, cumulative event-free survival at the START of the
#  interval, interval HF incidence, interval non-HF-death incidence,
#  cumulative HF, cumulative non-HF death - the last two also reported at the
#  START of the interval, which is why they are 0 in the patient's own row).
PUBLISHED_LIFETABLE = [
    (60, 98.94723, 99.72395, 98.67118, 100, 1.052766, 0.276053, 0, 0),
    (61, 98.81535, 99.68043, 98.49579, 98.67118, 1.168905, 0.315321, 1.0528, 0.2761),
    (62, 98.66702, 99.63004, 98.29706, 97.18696, 1.29548, 0.359553, 2.2217, 0.5914),
    (63, 98.50021, 99.57168, 98.07189, 95.53192, 1.432777, 0.409187, 3.5172, 0.9509),
    (64, 98.31264, 99.50407, 97.81671, 93.68996, 1.580888, 0.464638, 4.9499, 1.3601),
    (65, 98.10175, 99.42574, 97.5275, 91.64443, 1.739639, 0.526273, 6.5308, 1.8248),
    (66, 97.86469, 99.33499, 97.19968, 89.37852, 1.908506, 0.594378, 8.2705, 2.351),
    (67, 97.59826, 99.2298, 96.82807, 86.87564, 2.086526, 0.669112, 10.179, 2.9454),
    (68, 97.29888, 99.10787, 96.40675, 84.12, 2.27218, 0.750458, 12.2655, 3.6145),
    (69, 96.96256, 98.96649, 95.92904, 81.09736, 2.463285, 0.838153, 14.5377, 4.365),
    (70, 96.58483, 98.80249, 95.38732, 77.79592, 2.656861, 0.931617, 17.001, 5.2031),
    (71, 96.16073, 98.61219, 94.77292, 74.20745, 2.849021, 1.029861, 19.6578, 6.1347),
    (72, 95.68473, 98.39127, 94.07601, 70.32856, 3.034866, 1.131394, 22.5068, 7.1646),
    (73, 95.15068, 98.13469, 93.28537, 66.16231, 3.208424, 1.234131, 25.5417, 8.296),
    (74, 94.55175, 97.8365, 92.38825, 61.71975, 3.362647, 1.335305, 28.7501, 9.5301),
    (75, 93.88039, 97.48971, 91.37011, 57.0218, 3.48951, 1.43141, 32.1128, 10.8654),
    (76, 93.12827, 97.08607, 90.21434, 52.10088, 3.580233, 1.518181, 35.6023, 12.2968),
    (77, 92.28618, 96.6158, 88.90199, 47.00247, 3.625684, 1.590656, 39.1825, 13.815),
    (78, 91.34405, 96.06727, 87.41131, 41.78612, 3.616988, 1.643337, 42.8082, 15.4057),
    (79, 90.29081, 95.42656, 85.71737, 36.5258, 3.546358, 1.670485, 46.4252, 17.049),
    (80, 89.11446, 94.67697, 83.79143, 31.30896, 3.408149, 1.666585, 49.9715, 18.7195),
    (81, 87.80195, 93.79827, 81.60021, 26.23422, 3.200064, 1.626977, 53.3797, 20.3861),
    (82, 86.33924, 92.76575, 79.10499, 21.40718, 2.924383, 1.548649, 56.5798, 22.0131),
    (83, 84.71134, 91.54898, 76.26031, 16.93415, 2.589005, 1.431109, 59.5041, 23.5617),
    (84, 82.90234, 90.10994, 73.01228, 12.91404, 2.207997, 1.277206, 62.0931, 24.9928),
    (85, 80.89562, 88.40046, 69.29608, 9.428832, 1.80132, 1.093701, 64.3011, 26.27),
    (86, 78.674, 86.35826, 65.03226, 6.533811, 1.3934, 0.891325, 66.1025, 27.3637),
    (87, 76.2201, 83.90084, 60.12095, 4.249085, 1.010428, 0.684067, 67.4959, 28.2551),
    (88, 73.51678, 80.91531, 54.43209, 2.55459, 0.676538, 0.487536, 68.5063, 28.9391),
    (89, 70.54773, 77.24033, 47.78807, 1.390517, 0.409539, 0.316477, 69.1828, 29.4267),
]

# The table's terminal row (age 90) prints only the cumulative quantities.
PUBLISHED_AT_AGE_90 = {"cumulative_event_free": 0.664501, "cumulative_hf": 69.5924, "cumulative_non_hf_death": 29.7431}

# Headline numbers quoted for this patient by the publication.
PUBLISHED_TEN_YEAR_HF_RISK = 17.001
PUBLISHED_LIFETIME_HF_RISK = 69.5924
PUBLISHED_LIFETIME_NON_HF_DEATH = 29.7431


# ── Reference patient for linear-predictor tests ─────────────────────────────
# 40-year-old woman, CAD only, every continuous predictor at the model's
# reference value, 1 year since diagnosis, low-risk region. In this state both
# LPs reduce to a handful of published constants, so the expected values below
# are arithmetic a reviewer can check against Tables S8 and S10 by eye.
REFERENCE = {
    "age": 40,
    "sex": "female",
    "years_since_ascvd": 1,
    "cad": True,
    "cevd": False,
    "pad": False,
    "aaa": False,
    "atrial_fibrillation": False,
    "diabetes": False,
    "current_smoking": False,
    "systolic_bp": 120,
    "bmi": 25,
    "hscrp": 2,
    "egfr": 80,
    "non_hdl_c": 2.5,
    "region": "europe_low",
}

# LP_HF = 0.36888923233 (CAD) - ln(1.058760) (women's sex centering)
#                   - ln(0.693124) (women's low-risk incident-HF EO)
REFERENCE_LP_HF = 0.6783371839
# LP_nHFD = 0.1494150141 (CAD) - ln(1.239799) - ln(0.937189)
REFERENCE_LP_NON_HF_DEATH = -0.0006639461
# Same patient as a man: + 0.43965640220 (male intercept) - 0.08498086557
# (male x CAD interaction) - ln(1.162733) - ln(0.673257)
REFERENCE_MALE_LP_HF = 0.9684196505
# + (-0.4194928407) (male intercept) - 0.2611792281 (male x CAD)
# - ln(0.527330) - ln(0.927437)
REFERENCE_MALE_LP_NON_HF_DEATH = 0.1840020971


def _params(**overrides) -> dict:
    """A valid SMART2-HF input, with the given fields overridden."""
    merged = dict(REFERENCE)
    merged.update(overrides)
    return merged


def _lps(**overrides) -> tuple[float, float]:
    """(LP_HF, LP_non_HF_death) for the reference patient with overrides."""
    return _linear_predictors(Smart2HfInput.model_validate(_params(**overrides)))


def ledger_entry(result: RiskResult, field: str) -> Variable:
    """The ledger entry for `field`, or a failure listing the fields it has."""
    for variable in result.variables:
        if variable.field == field:
            return variable
    raise AssertionError(
        f"'{result.calculator_id}' has no ledger entry for '{field}'. "
        f"variables[] fields: {', '.join(v.field for v in result.variables)}"
    )


# ── Golden test: the published lifetable ─────────────────────────────────────

class TestPublishedLifetable:
    """Every row of the supplementary example lifetable, reproduced.

    This one test pins: the Table S7 transcription (all 30 intervals used),
    both linear predictors including the sex centering and the women's
    low-risk EO factors, the additive event-free survival rule, and the
    weighting of interval incidences by cumulative event-free survival.
    """

    @pytest.fixture(scope="class")
    def lifetable(self):
        lp_hf, lp_non_hf_death = _linear_predictors(
            Smart2HfInput.model_validate(PUBLISHED_PATIENT)
        )
        return _run_lifetable(60, math.exp(lp_hf), math.exp(lp_non_hf_death), None)

    def test_table_covers_the_published_rows(self, lifetable):
        assert len(lifetable.intervals) == 30
        assert [i.age for i in lifetable.intervals] == list(range(60, 90))

    @pytest.mark.parametrize("published", PUBLISHED_LIFETABLE, ids=[str(r[0]) for r in PUBLISHED_LIFETABLE])
    def test_interval_row_matches_publication(self, lifetable, published):
        age, s_hf, s_non_hf, ef, cum_ef, a_t, b_t, cum_hf_start, cum_non_hf_start = published
        row = lifetable.intervals[age - 60]
        assert row.hf_survival * 100 == pytest.approx(s_hf, abs=1e-3)
        assert row.non_hf_death_survival * 100 == pytest.approx(s_non_hf, abs=1e-3)
        assert row.event_free_survival * 100 == pytest.approx(ef, abs=1e-3)
        assert row.cumulative_event_free_start * 100 == pytest.approx(cum_ef, abs=1e-3)
        assert row.hf_incidence * 100 == pytest.approx(a_t, abs=1e-3)
        assert row.non_hf_death_incidence * 100 == pytest.approx(b_t, abs=1e-3)
        # The published cumulative columns sit at the START of the interval.
        previous = lifetable.intervals[age - 61] if age > 60 else None
        assert (previous.cumulative_hf if previous else 0.0) * 100 == pytest.approx(
            cum_hf_start, abs=1e-3
        )
        assert (previous.cumulative_non_hf_death if previous else 0.0) * 100 == pytest.approx(
            cum_non_hf_start, abs=1e-3
        )

    def test_terminal_row_at_age_90(self, lifetable):
        last = lifetable.intervals[-1]
        assert last.cumulative_hf * 100 == pytest.approx(
            PUBLISHED_AT_AGE_90["cumulative_hf"], abs=1e-3
        )
        assert last.cumulative_non_hf_death * 100 == pytest.approx(
            PUBLISHED_AT_AGE_90["cumulative_non_hf_death"], abs=1e-3
        )
        assert lifetable.event_free_survival * 100 == pytest.approx(
            PUBLISHED_AT_AGE_90["cumulative_event_free"], abs=1e-3
        )

    def test_headline_risks(self, lifetable):
        assert lifetable.intervals[9].cumulative_hf * 100 == pytest.approx(
            PUBLISHED_TEN_YEAR_HF_RISK, abs=1e-3
        )
        assert lifetable.hf_risk * 100 == pytest.approx(PUBLISHED_LIFETIME_HF_RISK, abs=1e-3)
        assert lifetable.non_hf_death_risk * 100 == pytest.approx(
            PUBLISHED_LIFETIME_NON_HF_DEATH, abs=1e-3
        )

    def test_hf_free_life_expectancy_crosses_half_between_76_and_77(self, lifetable):
        # Cumulative event-free survival is 52.10088% at age 76 and 47.00247%
        # at age 77 in the published table.
        assert lifetable.intervals[16].cumulative_event_free_start * 100 == pytest.approx(
            52.10088, abs=1e-3
        )
        assert 76.0 < lifetable.hf_free_life_expectancy < 77.0

    def test_calculator_end_to_end_for_the_published_patient(self):
        """The published patient, end to end, as four measures.

        `years` is omitted, so the default 10-year horizon is the one pinned
        here — the same default the pre-migration `score` carried.
        """
        result = Smart2HfCalculator().calculate(PUBLISHED_PATIENT)
        assert_headline(result, hf_key(10))
        assert_value(result, hf_key(10), 17.0)
        assert_value(result, LIFETIME_KEY, 69.59)
        assert_value(result, competing_key(10), 5.2)
        assert_value(result, EXPECTANCY_KEY, 76.4)
        assert_value(
            Smart2HfCalculator().calculate({**PUBLISHED_PATIENT, "years": 1}),
            hf_key(1),
            1.05,
        )
        assert_value(
            Smart2HfCalculator().calculate({**PUBLISHED_PATIENT, "years": 5}),
            hf_key(5),
            6.53,
        )


# ── Table S7 ─────────────────────────────────────────────────────────────────

class TestBaselineSurvivalTable:
    """Table S7 - interval-specific 1-year baseline survival, ages 40-89."""

    def test_covers_every_age_interval(self):
        assert sorted(_BASELINE_1Y_SURVIVAL) == list(range(40, 90))
        assert len(_BASELINE_1Y_SURVIVAL) == 50

    def test_survival_decreases_with_age_for_both_outcomes(self):
        for age in range(40, 89):
            assert _BASELINE_1Y_SURVIVAL[age][0] > _BASELINE_1Y_SURVIVAL[age + 1][0]
            assert _BASELINE_1Y_SURVIVAL[age][1] > _BASELINE_1Y_SURVIVAL[age + 1][1]

    def test_hf_survival_exceeds_non_hf_death_survival_at_every_age(self):
        for hf, non_hf_death in _BASELINE_1Y_SURVIVAL.values():
            assert hf > non_hf_death

    @pytest.mark.parametrize(
        "age,expected",
        [
            (40, (0.999642976, 0.999629396)),
            (60, (0.996184712, 0.993121729)),
            (75, (0.977449839, 0.938495606)),
            (89, (0.881605791, 0.524769233)),
        ],
    )
    def test_spot_values_transcribed_from_table_s7(self, age, expected):
        assert _BASELINE_1Y_SURVIVAL[age] == expected


# ── Linear predictors (Table S8) ─────────────────────────────────────────────

class TestLinearPredictors:
    """Each term of Table S8, checked against hand-computed closed forms."""

    def test_reference_patient_woman(self):
        lp_hf, lp_non_hf_death = _lps()
        assert lp_hf == pytest.approx(REFERENCE_LP_HF, abs=1e-9)
        assert lp_non_hf_death == pytest.approx(REFERENCE_LP_NON_HF_DEATH, abs=1e-9)

    def test_reference_patient_man(self):
        lp_hf, lp_non_hf_death = _lps(sex="male")
        assert lp_hf == pytest.approx(REFERENCE_MALE_LP_HF, abs=1e-9)
        assert lp_non_hf_death == pytest.approx(REFERENCE_MALE_LP_NON_HF_DEATH, abs=1e-9)

    @pytest.mark.parametrize(
        "overrides,expected_hf_delta,expected_non_hf_delta",
        [
            # Binary main effects: the coefficient is the whole delta.
            ({"cevd": True}, 0.15046794864, 0.3266254671),
            ({"pad": True}, 0.27903012081, 0.5086732620),
            ({"aaa": True}, 0.29251233672, 0.2868356598),
            ({"atrial_fibrillation": True}, 0.86324307854, 0.2267524307),
            ({"diabetes": True}, 0.60476976686, 0.5760046495),
            ({"current_smoking": True}, 0.32300574635, 0.5921479032),
            # Baseline age, centred on 40.
            ({"age": 50}, -0.05977633228 * 10, -0.0653838402 * 10),
            # SBP: linear plus squared, both centred.
            (
                {"systolic_bp": 150},
                -0.00868589824 * 30 + 0.00005578538 * (150 ** 2 - 120 ** 2),
                0.0002715753 * 30,
            ),
            # BMI: linear for HF; linear + squared + cubed for non-HF death.
            (
                {"bmi": 30},
                0.04112123662 * 5,
                -1.1446257638 * 5
                + 0.0336027308 * (30 ** 2 - 25 ** 2)
                - 0.0003179087 * (30 ** 3 - 25 ** 3),
            ),
            # CRP: linear for HF, square root for non-HF death.
            (
                {"hscrp": 8},
                0.05780473151 * 6,
                0.2350109386 * (math.sqrt(8) - math.sqrt(2)),
            ),
            # eGFR: linear plus squared, both centred on 80.
            (
                {"egfr": 60},
                -0.02571108205 * (-20) + 0.00014837565 * (60 ** 2 - 80 ** 2),
                -0.0732018151 * (-20) + 0.0004918357 * (60 ** 2 - 80 ** 2),
            ),
            ({"non_hdl_c": 4.5}, -0.02897085577 * 2, -0.0683972921 * 2),
            # Years since first ASCVD diagnosis enters as a square root.
            ({"years_since_ascvd": 9}, 0.12789339933 * 2, 0.0854840849 * 2),
            ({"years_since_ascvd": 0}, -0.12789339933, -0.0854840849),
        ],
    )
    def test_woman_main_effects(self, overrides, expected_hf_delta, expected_non_hf_delta):
        base_hf, base_non_hf = _lps()
        hf, non_hf = _lps(**overrides)
        assert hf - base_hf == pytest.approx(expected_hf_delta, abs=1e-9)
        assert non_hf - base_non_hf == pytest.approx(expected_non_hf_delta, abs=1e-9)

    @pytest.mark.parametrize(
        "overrides,expected_hf_delta,expected_non_hf_delta",
        [
            # Male interactions add to the main effect for the same variable.
            ({"cevd": True}, 0.15046794864 + 0.07033136995, 0.3266254671 - 0.1398162872),
            ({"pad": True}, 0.27903012081 + 0.07687946225, 0.5086732620 - 0.2846371406),
            ({"aaa": True}, 0.29251233672 - 0.10635499929, 0.2868356598 - 0.0774947410),
            (
                {"atrial_fibrillation": True},
                0.86324307854 - 0.14896318158,
                0.2267524307 + 0.0065394527,
            ),
            ({"diabetes": True}, 0.60476976686 - 0.15063739850, 0.5760046495 - 0.1856422608),
            ({"current_smoking": True}, 0.32300574635 + 0.00818554029, 0.5921479032 - 0.1032600497),
            ({"age": 50}, (-0.05977633228 - 0.00310421359) * 10, (-0.0653838402 + 0.0036795060) * 10),
            # No interaction on the squared terms: only the linear SBP part moves.
            (
                {"systolic_bp": 150},
                (-0.00868589824 - 0.00057490554) * 30 + 0.00005578538 * (150 ** 2 - 120 ** 2),
                (0.0002715753 + 0.0028484465) * 30,
            ),
            # No interaction on the BMI polynomials either.
            (
                {"bmi": 30},
                (0.04112123662 + 0.00421634986) * 5,
                (-1.1446257638 + 0.0161118750) * 5
                + 0.0336027308 * (30 ** 2 - 25 ** 2)
                - 0.0003179087 * (30 ** 3 - 25 ** 3),
            ),
            # The non-HF-death CRP interaction follows the sqrt transform.
            (
                {"hscrp": 8},
                (0.05780473151 - 0.00384110953) * 6,
                (0.2350109386 - 0.0526413602) * (math.sqrt(8) - math.sqrt(2)),
            ),
            (
                {"egfr": 60},
                (-0.02571108205 + 0.00078783337) * (-20) + 0.00014837565 * (60 ** 2 - 80 ** 2),
                (-0.0732018151 - 0.0014473590) * (-20) + 0.0004918357 * (60 ** 2 - 80 ** 2),
            ),
            # Guards the Table S8 typo "- 0. 01243996683" -> -0.01243996683.
            (
                {"non_hdl_c": 3.5},
                -0.02897085577 - 0.01243996683,
                -0.0683972921 + 0.0342276690,
            ),
            (
                {"years_since_ascvd": 5},
                (0.12789339933 + 0.03886565647) * (math.sqrt(5) - 1),
                (0.0854840849 + 0.0121230631) * (math.sqrt(5) - 1),
            ),
        ],
    )
    def test_man_main_plus_interaction_effects(
        self, overrides, expected_hf_delta, expected_non_hf_delta
    ):
        base_hf, base_non_hf = _lps(sex="male")
        hf, non_hf = _lps(sex="male", **overrides)
        assert hf - base_hf == pytest.approx(expected_hf_delta, abs=1e-9)
        assert non_hf - base_non_hf == pytest.approx(expected_non_hf_delta, abs=1e-9)

    def test_sex_interactions_are_not_applied_to_women(self):
        # If the male interaction leaked into women, these two deltas would differ.
        woman = _lps(aaa=True)[0] - _lps()[0]
        assert woman == pytest.approx(0.29251233672, abs=1e-9)

    def test_regional_factor_is_subtracted_as_a_log_and_raises_risk_when_below_one(self):
        # ln(0.693124) for the low-risk region vs ln(0.456008) for high-risk men.
        low = _lps(sex="male", region="europe_low")[0]
        high = _lps(sex="male", region="europe_high")[0]
        assert high - low == pytest.approx(
            math.log(0.673257) - math.log(0.456008), abs=1e-9
        )
        assert high > low

    def test_very_high_region_reuses_the_high_region_factors(self):
        assert _lps(sex="male", region="europe_very_high") == _lps(
            sex="male", region="europe_high"
        )
        assert _lps(sex="female", region="europe_very_high") == _lps(
            sex="female", region="europe_high"
        )

    def test_womens_moderate_and_high_incident_hf_factors_are_not_monotonic(self):
        """Real in the publication (high-risk region recalibrated on n=1456)."""
        moderate = _lps(region="europe_moderate")[0]
        high = _lps(region="europe_high")[0]
        assert moderate > high


# ── Input model ──────────────────────────────────────────────────────────────

class TestInputModel:
    """Validation, normalisation and the two SMART2-HF-specific constraints."""

    def test_minimal_valid_input_needs_one_ascvd_bed(self):
        model = Smart2HfInput.model_validate(_params())
        assert model.cad and not (model.cevd or model.pad or model.aaa)
        assert model.years == 10

    @pytest.mark.parametrize("bed", ["cad", "cevd", "pad", "aaa"])
    def test_any_single_bed_is_enough(self, bed):
        overrides = {b: (b == bed) for b in ("cad", "cevd", "pad", "aaa")}
        Smart2HfInput.model_validate(_params(**overrides))

    def test_no_ascvd_bed_is_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            Smart2HfInput.model_validate(
                _params(cad=False, cevd=False, pad=False, aaa=False)
            )
        assert "established ASCVD" in str(exc_info.value)

    @pytest.mark.parametrize("age,years", [(85, 10), (81, 10), (90, 1), (88, 5)])
    def test_horizon_must_fit_within_age_90(self, age, years):
        with pytest.raises(ValidationError) as exc_info:
            Smart2HfInput.model_validate(_params(age=age, years=years))
        assert "age ceiling" in str(exc_info.value)

    @pytest.mark.parametrize("age,years", [(80, 10), (85, 5), (89, 1)])
    def test_horizon_that_reaches_exactly_age_90_is_allowed(self, age, years):
        Smart2HfInput.model_validate(_params(age=age, years=years))

    @pytest.mark.parametrize("age", [39, 91, 0, -5])
    def test_age_outside_40_to_90_rejected(self, age):
        with pytest.raises(ValidationError):
            Smart2HfInput.model_validate(_params(age=age))

    @pytest.mark.parametrize(
        "field,value",
        [
            ("systolic_bp", 89),
            ("systolic_bp", 201),
            ("bmi", 14),
            ("bmi", 61),
            ("hscrp", 0.05),
            ("hscrp", 101),
            ("egfr", 14),
            ("egfr", 151),
            ("non_hdl_c", 0.05),
            ("years_since_ascvd", -1),
            ("years_since_ascvd", 51),
            ("years", 0),
            ("years", 11),
        ],
    )
    def test_out_of_range_values_rejected(self, field, value):
        with pytest.raises(ValidationError):
            Smart2HfInput.model_validate(_params(**{field: value}))

    @pytest.mark.parametrize("sex,expected", [("M", "male"), ("f", "female"), ("Female", "female")])
    def test_sex_normalization(self, sex, expected):
        assert Smart2HfInput.model_validate(_params(sex=sex)).sex == expected

    @pytest.mark.parametrize(
        "region,expected",
        [
            ("EUROPE-LOW", Smart2HfRegion.EUROPE_LOW),
            ("europe moderate", Smart2HfRegion.EUROPE_MODERATE),
            ("Europe_High", Smart2HfRegion.EUROPE_HIGH),
            ("low", Smart2HfRegion.EUROPE_LOW),
            ("very high", Smart2HfRegion.EUROPE_VERY_HIGH),
        ],
    )
    def test_region_normalization_and_aliases(self, region, expected):
        assert Smart2HfInput.model_validate(_params(region=region)).region == expected

    def test_unknown_region_rejected(self):
        with pytest.raises(ValidationError):
            Smart2HfInput.model_validate(_params(region="asia"))

    def test_hscrp_defaults_to_the_model_centring_value(self):
        params = _params()
        del params["hscrp"]
        model = Smart2HfInput.model_validate(params)
        assert model.hscrp == CRP_DEFAULT_MG_L

    def test_non_integer_age_uses_completed_years(self):
        assert Smart2HfInput.model_validate(_params(age=62.7)).age == 62.7
        assert _lps(age=62.7)[0] == _lps(age=62)[0]

    def test_age_guard_keeps_the_headline_non_null(self):
        """Design §5.4: a null headline is unreachable, and this guard is why.

        `age + years <= 90` means the selected horizon always has lifetable
        intervals left to read, so `hf_risk_<years>` — the headline — is never
        null. The guard must not be relaxed to produce a null headline case.
        """
        for years in range(1, 11):
            result = Smart2HfCalculator().calculate(_params(age=90 - years, years=years))
            assert get_measure(result, hf_key(years)).value is not None
            assert_headline(result, hf_key(years))


# ── Calculator metadata ──────────────────────────────────────────────────────

class TestCalculatorMetadata:

    @pytest.fixture
    def calc(self):
        return Smart2HfCalculator()

    def test_name(self, calc):
        assert calc.name == "smart2_hf"

    def test_input_model(self, calc):
        assert calc.get_input_model() is Smart2HfInput

    def test_description_names_the_endpoint_and_the_companion_score(self, calc):
        description = calc.description
        for fragment in (
            "incident heart failure",
            "established ASCVD",
            "atrial fibrillation",
            "aspirin",
            "smart2",
            "competing non-HF",
        ):
            assert fragment in description, fragment

    def test_schema_required_fields(self, calc):
        schema = calc.get_input_schema()
        required = set(schema["properties"]) - {"hscrp", "years"}
        assert {
            "age",
            "sex",
            "years_since_ascvd",
            "cad",
            "cevd",
            "pad",
            "aaa",
            "atrial_fibrillation",
            "diabetes",
            "current_smoking",
            "systolic_bp",
            "bmi",
            "egfr",
            "non_hdl_c",
            "region",
        } == required

    def test_guideline_records_the_esc_anchor_and_the_publication(self, calc):
        """Task 29 read `ehag100` and split the one citation the field carried.

        `tbl_ehag098-T4` is a scores table, not a recommendations table: it states the
        population, age criteria and outcome, so it is the definition node and carries
        no class. The prose that discusses the score is `ehag100` Sec 4.1.2
        (`chk_024_01_5845df18`), and 2026 HF Table ILT1 contains no row about risk
        scores at all, which is why no class is assigned. `bands` stays null because no
        guideline table publishes risk categories for this score; the primary
        publication carries the model's own source.
        """
        guideline = calc.calculate(_params(age=60)).guideline
        assert guideline.episode == "ehag100"
        assert guideline.definition.startswith(cites("chk_024_01_5845df18"))
        assert guideline.bands is None
        assert guideline.recommendation.startswith(cites("chk_024_01_5845df18"))
        assert "PMID 41810961" in guideline.primary_publication


# ── Measure declarations (plan Appendix A, Task 13) ─────────────────────────

class TestMeasureDeclarations:
    """What the base assembles from, pinned as data rather than as behaviour."""

    @pytest.fixture
    def calc(self):
        return Smart2HfCalculator()

    def test_measures_names_the_default_horizon(self, calc):
        """`measures` is the declaration; `measures_for` is what one call emits."""
        assert tuple(spec.key for spec in calc.measures) == measure_keys(10)

    @pytest.mark.parametrize("years", [1, 2, 5, 10])
    def test_measures_for_resolves_the_horizon_keyed_pair(self, calc, years):
        validated = Smart2HfInput.model_validate(_params(years=years))
        assert tuple(spec.key for spec in calc.measures_for(validated)) == measure_keys(
            years
        )

    def test_headline_is_the_selected_horizon(self, calc):
        for years in (1, 4, 10):
            validated = Smart2HfInput.model_validate(_params(years=years))
            assert calc.headline(validated) == hf_key(years)

    def test_keys_horizons_units_directions_and_precisions(self, calc):
        declared = {spec.key: spec for spec in calc.measures_for(
            Smart2HfInput.model_validate(_params(years=10))
        )}
        assert set(declared) == set(measure_keys(10))
        assert declared[hf_key(10)].horizon == "10y"
        assert declared[competing_key(10)].horizon == "10y"
        assert declared[LIFETIME_KEY].horizon == "lifetime"
        # Appendix A: `hf_free_life_expectancy` is the one non-percent measure,
        # on the 1 dp grid the deleted `round(..., 1)` used.
        assert declared[EXPECTANCY_KEY].horizon == "not_time_indexed"
        assert declared[EXPECTANCY_KEY].unit == "years"
        assert declared[EXPECTANCY_KEY].direction == "higher_is_better"
        assert declared[EXPECTANCY_KEY].precision == 1
        for key in (hf_key(10), LIFETIME_KEY, competing_key(10)):
            assert declared[key].unit == "percent"
            assert declared[key].direction == "higher_is_worse"
            # Appendix A: percent measures are 2 dp unless stated, and the old
            # code rounded all three percentages to 2 dp, so nothing moves.
            assert declared[key].precision == 2
        assert declared[hf_key(10)].outcome == "incident_heart_failure"
        assert declared[LIFETIME_KEY].outcome == "incident_heart_failure"
        assert declared[competing_key(10)].outcome == "non_hf_death"

    def test_the_two_hf_measures_publish_no_bands_and_share_one_reason(self, calc):
        """One shared reason, so the base emits ONE §6.6 warning naming both keys."""
        specs = {spec.key: spec for spec in self._specs(calc)}
        unbanded = [key for key, spec in specs.items() if isinstance(spec.bands, NoBandsPublished)]
        assert unbanded == [hf_key(10), LIFETIME_KEY]
        assert {specs[key].bands.reason for key in unbanded} == {_NO_BANDS_REASON}

    def test_competing_death_and_life_expectancy_are_not_applicable(self, calc):
        """Not risk strata, so no standing warning may name them (design §6.1)."""
        specs = {spec.key: spec for spec in self._specs(calc)}
        assert specs[competing_key(10)].bands is NOT_APPLICABLE
        assert specs[EXPECTANCY_KEY].bands is NOT_APPLICABLE

    @staticmethod
    def _specs(calc, years: int = 10):
        """The measures a `years=` call declares."""
        return calc.measures_for(Smart2HfInput.model_validate(_params(years=years)))

    def test_no_measure_declares_actions(self, calc):
        """Design §7: no source node attaches an action to a SMART2-HF threshold.

        The paper's decision curve shows net benefit of individualised treatment
        at decision thresholds of 15-30%, which is not a recommendation, so no
        `Action` may be written for it.
        """
        for spec in self._specs(calc):
            assert spec.actions is None

    def test_no_measure_declares_a_null_reason(self, calc):
        """Every measure is a number on every accepted call (design §5.4).

        The `age + years <= 90` guard keeps the selected horizon inside Table S7
        and the lifetime run ends at age 90, so SMART2-HF has no model gap to
        state a reason for.
        """
        for spec in _measures_for_years(10):
            assert spec.null_reason is None


# ── Horizons, monotonicity, region ordering ──────────────────────────────────

class TestHorizonsAndMonotonicity:
    """Expected values computed from the published model, plus sanity checks."""

    @pytest.fixture
    def calc(self):
        return Smart2HfCalculator()

    @pytest.mark.parametrize(
        "overrides,years,expected_hf,expected_non_hf_death",
        [
            # 65-year-old man, low-risk region, CAD + diabetes, no AF.
            (dict(sex="male", age=65, region="europe_low", diabetes=True, systolic_bp=140,
                  bmi=27, hscrp=2.1, egfr=72, non_hdl_c=3.8, years_since_ascvd=5), 1, 0.86, 0.60),
            (dict(sex="male", age=65, region="europe_low", diabetes=True, systolic_bp=140,
                  bmi=27, hscrp=2.1, egfr=72, non_hdl_c=3.8, years_since_ascvd=5), 5, 5.33, 3.93),
            (dict(sex="male", age=65, region="europe_low", diabetes=True, systolic_bp=140,
                  bmi=27, hscrp=2.1, egfr=72, non_hdl_c=3.8, years_since_ascvd=5), 10, 13.76, 11.13),
            # 45-year-old man, moderate-risk region, CAD only, all reference values.
            (dict(sex="male", age=45, region="europe_moderate", years_since_ascvd=1), 1, 0.16, 0.06),
            (dict(sex="male", age=45, region="europe_moderate", years_since_ascvd=1), 10, 2.76, 1.33),
            # 85-year-old man, moderate-risk region; only 5 intervals remain.
            (dict(sex="male", age=85, region="europe_moderate", systolic_bp=130, bmi=27,
                  egfr=70, non_hdl_c=3.0, years_since_ascvd=5), 1, 2.10, 2.37),
            (dict(sex="male", age=85, region="europe_moderate", systolic_bp=130, bmi=27,
                  egfr=70, non_hdl_c=3.0, years_since_ascvd=5), 5, 12.10, 15.42),
        ],
    )
    def test_expected_values(self, calc, overrides, years, expected_hf, expected_non_hf_death):
        result = calc.calculate(_params(**overrides, years=years))
        assert get_measure(result, hf_key(years)).value == pytest.approx(
            expected_hf, abs=0.01
        )
        assert get_measure(result, competing_key(years)).value == pytest.approx(
            expected_non_hf_death, abs=0.01
        )

    def test_risk_is_non_decreasing_in_horizon(self, calc):
        overrides = dict(sex="male", age=55, region="europe_moderate", atrial_fibrillation=True)
        scores = [
            get_measure(calc.calculate(_params(**overrides, years=y)), hf_key(y)).value
            for y in (1, 3, 5, 10)
        ]
        assert scores == sorted(scores)
        assert scores[0] < scores[-1]

    def test_lifetime_risk_is_at_least_the_horizon_risk(self, calc):
        result = calc.calculate(_params(sex="male", age=45, region="europe_moderate"))
        assert get_measure(result, LIFETIME_KEY).value >= get_measure(
            result, hf_key(10)
        ).value

    @pytest.mark.parametrize(
        "overrides",
        [
            {"atrial_fibrillation": True},
            {"diabetes": True},
            {"current_smoking": True},
            {"cevd": True},
            {"pad": True},
            {"aaa": True},
            {"bmi": 35},
            {"hscrp": 10},
            {"systolic_bp": 170},
            {"years_since_ascvd": 20},
        ],
    )
    def test_risk_rises_with_each_adverse_predictor(self, calc, overrides):
        low = get_measure(
            calc.calculate(_params(age=60, region="europe_moderate")), hf_key(10)
        ).value
        high = get_measure(
            calc.calculate(_params(age=60, region="europe_moderate", **overrides)),
            hf_key(10),
        ).value
        assert high > low

    def test_egfr_is_u_shaped_with_a_minimum_near_87(self, calc):
        """HF eGFR terms: -0.02571108205*(eGFR-80) + 0.00014837565*(eGFR^2-80^2)."""
        risks = {
            e: get_measure(
                calc.calculate(_params(age=60, region="europe_moderate", egfr=e)),
                hf_key(10),
            ).value
            for e in (15, 45, 70, 86, 87, 100, 130, 150)
        }
        assert risks[15] > risks[70] > risks[86]
        assert risks[87] < risks[150]
        assert min(risks, key=risks.get) in (86, 87)

    def test_sbp_is_monotonic_over_the_input_range(self, calc):
        # The SBP turning point is at ~78 mmHg, below the 90-200 domain.
        risks = [
            get_measure(
                calc.calculate(_params(age=60, region="europe_moderate", systolic_bp=s)),
                hf_key(10),
            ).value
            for s in (90, 110, 130, 150, 170, 190)
        ]
        assert risks == sorted(risks)

    def test_men_have_higher_competing_non_hf_mortality_than_women(self, calc):
        params = _params(age=65, region="europe_moderate")
        man = calc.calculate({**params, "sex": "male"})
        woman = calc.calculate({**params, "sex": "female"})
        assert get_measure(man, competing_key(10)).value > get_measure(
            woman, competing_key(10)
        ).value

    def test_regional_ordering_for_men_is_monotonic(self, calc):
        params = _params(sex="male", age=65, region="europe_low", diabetes=True,
                         systolic_bp=140, bmi=27, hscrp=2.1, egfr=72, non_hdl_c=3.8,
                         years_since_ascvd=5)
        risks = {
            region: get_measure(
                calc.calculate({**params, "region": region}), hf_key(10)
            ).value
            for region in ("europe_low", "europe_moderate", "europe_high", "europe_very_high")
        }
        assert risks["europe_low"] < risks["europe_moderate"] < risks["europe_high"]
        assert risks["europe_very_high"] == risks["europe_high"]
        assert (
            risks["europe_low"],
            risks["europe_moderate"],
            risks["europe_high"],
        ) == (13.76, 17.02, 19.10)


# ── Clamping and warnings ────────────────────────────────────────────────────

EXTREME = dict(
    sex="female", age=80, region="europe_high", cad=True, cevd=True, pad=True, aaa=True,
    atrial_fibrillation=True, diabetes=True, current_smoking=True, systolic_bp=180,
    bmi=35, hscrp=20, egfr=45, non_hdl_c=5, years_since_ascvd=15,
)


class TestClampingAndWarnings:

    @pytest.fixture
    def calc(self):
        return Smart2HfCalculator()

    def test_extreme_risk_saturates_across_horizons(self, calc):
        """Event-free survival is exhausted in the first interval at age 80."""
        scores = [
            get_measure(calc.calculate(_params(**EXTREME, years=y)), hf_key(y)).value
            for y in (1, 5, 10)
        ]
        assert scores == [76.43, 76.43, 76.43]

    def test_clamped_interval_warns(self, calc):
        result = calc.calculate(_params(**EXTREME, years=1))
        [warning] = assert_warning(result, "lifetable_interval_clamped")
        assert "no event-free survival" in warning.message

    def test_smart2_hf_hscrp_default_is_ledged_as_defaulted_naming_the_centring_value(self, calc):
        """Spec §4.3: the centring default is a ledger row, not an Assumption.

        The default *is* the model's centring value, so the CRP term contributes
        exactly zero — the fact the retired `imputed_input` warning carried in
        prose. The state is `defaulted` and never `ignored`: the field was read,
        it just landed on nothing (spec §5).
        """
        params = _params(age=60)
        del params["hscrp"]
        result = calc.calculate(params)
        entry = ledger_entry(result, "hscrp")

        assert entry.state == "defaulted"
        assert entry.value is None
        assert entry.used_value == CRP_DEFAULT_MG_L
        assert (entry.unit, entry.used_unit) == ("mg/L", "mg/L")
        assert entry.derivation == (
            "not supplied; defaulted to 2.0 mg/L, the model's own centring value "
            "(derivation-cohort median 1.8-2.1 mg/L), so the CRP term contributes "
            "zero to the linear predictor"
        )

    def test_the_defaulted_years_assumption_and_the_ledger_row_agree(self, calc):
        """Spec §3: the selector is disclosed twice, so the two must say one value.

        `years` is a result-level decision, so it keeps its `defaulted_selector`
        Assumption, and it is also an input the model defaulted, so the base gives
        it a `defaulted` ledger row. The split is deliberate; the two statements
        are free to disagree in format and must not disagree in value.
        """
        result = calc.calculate(_params(age=60))
        [assumption] = [
            a for a in result.assumptions if a.kind == "defaulted_selector"
        ]
        entry = ledger_entry(result, "years")

        assert assumption.field == "years"
        assert entry.state == "defaulted"
        assert assumption.value == entry.used_value

    def test_no_imputed_input_assumption_or_warning_is_emitted(self, calc):
        """Spec §3: the kind and the code are retired, and the ledger says it once.

        The `defaulted_selector` record for `years` is not retired — a selector
        that moves the headline is a result-level decision, not an input's
        provenance — and it is the only Assumption this call makes.
        """
        params = _params(age=60)
        del params["hscrp"]
        result = calc.calculate(params)

        assert not [a for a in result.assumptions if a.kind == "imputed_input"]
        assert "imputed_input" not in {w.code for w in result.warnings}
        assert [(a.field, a.value) for a in result.assumptions] == [("years", 10)]

    def test_supplied_crp_does_not_warn(self, calc):
        result = calc.calculate(_params(age=60, hscrp=12))
        assert not any("CRP was not supplied" in w.message for w in result.warnings)
        assert not [a for a in result.assumptions if a.kind == "imputed_input"]
        assert ledger_entry(result, "hscrp").state == "supplied"

    def test_age_above_eighty_warns(self, calc):
        result = calc.calculate(_params(age=82, years=8))
        warnings = assert_warning(result, "extrapolated_predictor")
        assert any("external validation" in w.message for w in warnings)

    def test_low_egfr_warns(self, calc):
        result = calc.calculate(_params(age=60, egfr=25))
        warnings = assert_warning(result, "extrapolated_predictor")
        assert any("kidney failure" in w.message for w in warnings)

    def test_censored_life_expectancy_warns(self, calc):
        result = calc.calculate(_params(sex="male", age=85, region="europe_moderate", years=5))
        assert_value(result, EXPECTANCY_KEY, 90.0)
        [warning] = assert_warning(result, "median_age_censored")
        assert "age ceiling" in warning.message

    def test_do_not_sum_with_smart2_warning_is_always_present(self, calc):
        result = calc.calculate(_params(age=60))
        [warning] = assert_warning(result, "do_not_sum_with_score2_cvd")
        assert "Do not sum this risk with smart2" in warning.message

    def test_event_free_survival_never_goes_negative_and_accounts_for_everything(self, calc):
        for overrides in (dict(age=60), EXTREME, dict(sex="male", age=45, region="europe_low")):
            years = 10 if int(overrides.get("age", 45)) <= 80 else 5
            result = calc.calculate(_params(**overrides, years=years))
            assert 0.0 <= get_measure(result, hf_key(years)).value <= 100.0
            assert 0.0 <= get_measure(result, competing_key(years)).value <= 100.0


# ── Result envelope ──────────────────────────────────────────────────────────

class TestEnvelopeShape:
    """The shape every migrated calculator must produce (design §17.2)."""

    @pytest.fixture
    def calc(self):
        return Smart2HfCalculator()

    def test_result_is_a_risk_result(self, calc):
        result = calc.calculate(_params(age=60))
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "smart2_hf"

    def test_dumped_keys_are_the_envelope(self, calc):
        result = calc.calculate(_params(age=60))
        assert set(result.model_dump().keys()) == {
            "calculator_id", "provenance", "guideline", "headline", "scores",
            "variables", "audit", "assumptions", "warnings",
        }

    def test_audit_is_null(self, calc):
        """Design §13/§18 decision 12: SMART2-HF has no per-item breakdown.

        The four extras the old `Smart2HfResult` carried are measures now, so
        there is nothing left for an audit model to hold.
        """
        assert calc.calculate(_params(age=60)).audit is None

    def test_four_measures_on_every_call(self, calc):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        for years in (1, 2, 7, 10):
            keys = [measure.key for measure in calc.calculate(_params(years=years)).scores]
            assert len(keys) == len(set(keys)) == 4
            assert set(keys) == set(measure_keys(years))

    def test_years_selector_moves_the_headline_and_two_key_names_only(self, calc):
        two = calc.calculate(_params(age=60, years=2))
        five = calc.calculate(_params(age=60, years=5))
        assert_headline(two, hf_key(2))
        assert_headline(five, hf_key(5))
        # The fixed-horizon measures are identical whatever `years` says.
        assert get_measure(two, LIFETIME_KEY).value == get_measure(
            five, LIFETIME_KEY
        ).value
        assert get_measure(two, EXPECTANCY_KEY).value == get_measure(
            five, EXPECTANCY_KEY
        ).value
        # The competing measure follows the headline's horizon, not its own.
        assert get_measure(two, competing_key(2)).value is not None
        assert get_measure(five, competing_key(5)).value is not None

    def test_competing_mortality_shares_the_horizon_of_the_headline(self, calc):
        """5-year competing death (3.93%) is far below the lifetime figure (49.34%)."""
        result = calc.calculate(
            _params(sex="male", age=65, region="europe_low", diabetes=True, systolic_bp=140,
                    bmi=27, hscrp=2.1, egfr=72, non_hdl_c=3.8, years_since_ascvd=5, years=5)
        )
        assert get_measure(result, competing_key(5)).value == pytest.approx(3.93, abs=0.01)
        assert get_measure(result, hf_key(5)).value == pytest.approx(5.33, abs=0.01)
        assert get_measure(result, competing_key(5)).value < get_measure(
            result, LIFETIME_KEY
        ).value

    def test_no_measure_is_ever_banded(self, calc):
        for years in (1, 10):
            result = calc.calculate(_params(age=60, years=years))
            for key in measure_keys(years):
                assert_no_band(result, key)

    def test_one_standing_warning_names_both_hf_measures_only(self, calc):
        """design §6.6: one warning per distinct reason, naming every key that shares it."""
        result = calc.calculate(_params(age=60, years=2))
        warnings = assert_warning(result, "no_published_risk_categories")
        assert len(warnings) == 1
        message = warnings[0].message
        assert _NO_BANDS_REASON in message
        assert hf_key(2) in message
        assert LIFETIME_KEY in message
        assert "Do not assign a risk category" in message
        # NOT_APPLICABLE measures are named nowhere (design §17.2(12)).
        assert competing_key(2) not in message
        assert EXPECTANCY_KEY not in message

    def test_the_hf_measures_use_the_no_categories_template(self, calc):
        """design §8.2: label, value in the measure's own unit, then the fixed clause."""
        result = calc.calculate(PUBLISHED_PATIENT)
        assert get_measure(result, hf_key(10)).interpretation == (
            "10-year risk of incident heart failure: 17.0%. No published risk "
            "categories — do not categorise."
        )
        assert get_measure(result, LIFETIME_KEY).interpretation == (
            "Lifetime risk of incident heart failure, to age 90: 69.59%. No "
            "published risk categories — do not categorise."
        )

    def test_not_applicable_measures_carry_no_interpretation(self, calc):
        """design §8.1: a sentence for a competing risk or a life expectancy would
        restate the label and the value."""
        result = calc.calculate(PUBLISHED_PATIENT)
        assert get_measure(result, competing_key(10)).interpretation is None
        assert get_measure(result, EXPECTANCY_KEY).interpretation is None

    def test_values_are_reported_on_the_declared_grid(self, calc):
        """The base rounds to 2 dp / 1 dp, which is what the deleted `round()`s did."""
        result = calc.calculate(PUBLISHED_PATIENT)
        assert_value(result, hf_key(10), 17.0)
        assert_value(result, LIFETIME_KEY, 69.59)
        assert_value(result, competing_key(10), 5.2)
        assert_value(result, EXPECTANCY_KEY, 76.4)

    def test_defaulted_years_is_disclosed(self, calc):
        """Design §9.3: `years` defaults to 10, moving the headline pointer."""
        defaulted = calc.calculate(_params(age=60))
        records = [a for a in defaulted.assumptions if a.kind == "defaulted_selector"]
        assert [(a.field, a.value) for a in records] == [("years", 10)]
        assert "headline" in records[0].reason

        supplied = calc.calculate(_params(age=60, years=10))
        assert not [a for a in supplied.assumptions if a.kind == "defaulted_selector"]

    def test_result_is_frozen(self, calc):
        result = calc.calculate(_params(age=60))
        with pytest.raises(Exception):
            result.headline = hf_key(1)

    def test_no_sentinel_band_string_survives(self, calc):
        """The old `_get_risk_level` returned "Not available" for every input."""
        dumped = calc.calculate(_params(age=60)).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped
