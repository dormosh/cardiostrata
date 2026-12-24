"""Tests for the SCORE2-HF incident heart failure risk calculator, migrated to
the result envelope.

The reference values come from three places, in decreasing order of authority:

1. The cached cells of the official Appendix S1 workbook
   (`docs/SCORE2-HF_calculator.xlsm`, sheet `values`), which reproduce
   Supplementary Methods Table 1 exactly. `TestOfficialExcelParity` asserts
   bit-for-bit agreement (`==`) for 19 of its 20 golden values; the male linear
   predictor alone differs by 1 ULP, as documented in that class.
2. The published model constants themselves (Supplementary Methods Table 1),
   which `TestLinearPredictorTerms` pins one coefficient at a time.
3. The paper's narrative risk examples and the derived properties of the
   published parameters (region ordering, the 30-year horizon rule, the
   non-monotonicity noted in §1.3 of the design note, kept in git history at tag
   v0.3.0).

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): `result.score` becomes `hf_risk_10y` and `result.risk_30y_pct`
becomes `hf_risk_30y`, both read through `get_measure`, at the same 2 dp the old
`round(..., 2)` produced. The arithmetic in `_compute` is the arithmetic the
module ran before, so a mismatch below is a migration bug, not a test to update.

What changed is the shape. `risk_level == "Not available"` becomes a null band
triple on both measures plus the design §6.6 standing warning the base emits from
the shared `NoBandsPublished` reason; the two imputed type 2 diabetes predictors
become `state="imputed"` rows of the resolved-variable ledger (spec §3, §4.3) —
the `imputed_input` Assumption and warning are retired, and the clinical guidance
that warning carried now rides in each row's `derivation`; the free-text notes
become warnings with registered codes. `hf_risk_30y` is the corpus's second
genuine `value: null` (design §5.4) and is never the headline,
which is what keeps a null headline unreachable here.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.score2_hf import (
    HF_RISK_10Y,
    HF_RISK_30Y,
    Score2HfCalculator,
    Score2HfInput,
    _BASELINE_SURVIVAL,
    _MODEL_COEFFICIENTS,
    _NO_BANDS_REASON,
    _NULL_30Y_REASON,
    _REGION_CALIBRATION,
    _calibrated_risk,
    _linear_predictor,
    _resolve_t2dm_predictors,
    _uncalibrated_risk,
)
from cardioriskmcp.core.envelope import RiskResult, Variable
from tests.helpers.envelope import (
    cites,
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)

# The two measure keys this calculator declares (plan Appendix A, Task 12).
HF_10Y = "hf_risk_10y"
HF_30Y = "hf_risk_30y"
MEASURE_KEYS = (HF_10Y, HF_30Y)


# ── Reference profiles ───────────────────────────────────────────────────────

# Every centring value at once: cage = csbp = cbmi = clnegfr = 0, all binaries
# off, so the linear predictor is exactly 0. exp(4.5) = 90.0171... is the eGFR
# that makes clnegfr zero.
EGFR_ZERO = math.exp(4.5)

REFERENCE = {
    "sex": "male",
    "age": 60.0,
    "systolic_bp": 120.0,
    "bmi": 25.0,
    "current_smoking": False,
    "antihypertensive_medication": False,
    "egfr": EGFR_ZERO,
    "diabetes": False,
    "age_at_diabetes_diagnosis": None,
    "hba1c": None,
}


def lp(**overrides) -> float:
    """Linear predictor at the all-centred reference profile plus overrides."""
    return _linear_predictor(**{**REFERENCE, **overrides})


# The official workbook's default patient: 55-year-old man, low-risk region,
# SBP 120, BMI 25, current smoker, no type 2 diabetes, no antihypertensive
# medication, eGFR 90.
EXCEL_PATIENT = {
    "age": 55,
    "sex": "male",
    "systolic_bp": 120,
    "bmi": 25,
    "current_smoking": True,
    "antihypertensive_medication": False,
    "egfr": 90,
    "diabetes": False,
}

# values!D14:D17 (men) and J14:J17 (women) - calibrated 10-year risk, percent.
EXCEL_10Y = {
    "male": {
        "low": 2.7133789347180803,
        "moderate": 3.8167051356826076,
        "high": 7.9220618038101431,
        "very_high": 14.34766594962953,
    },
    "female": {
        "low": 2.2844178328982112,
        "moderate": 2.8611280995012534,
        "high": 5.9025389400244155,
        "very_high": 10.994013819316905,
    },
}

# values!D19:D22 (men) and J19:J22 (women) - calibrated 30-year risk, percent.
EXCEL_30Y = {
    "male": {
        "low": 15.904201381912975,
        "moderate": 20.853690519384816,
        "high": 31.555198869340828,
        "very_high": 46.718531348474855,
    },
    "female": {
        "low": 17.124593991233329,
        "moderate": 21.507114839861387,
        "high": 33.373071572631019,
        "very_high": 50.156256265364682,
    },
}


@pytest.fixture
def calculator():
    return Score2HfCalculator()


def as_input(overrides=None):
    data = dict(EXCEL_PATIENT)
    data["region"] = "low"
    if overrides:
        data.update(overrides)
    return Score2HfInput.model_validate(data)


def ledger_entry(result: RiskResult, field: str) -> Variable:
    """The ledger entry for `field`, or a failure listing the fields it has."""
    for variable in result.variables:
        if variable.field == field:
            return variable
    raise AssertionError(
        f"'{result.calculator_id}' has no ledger entry for '{field}'. "
        f"variables[] fields: {', '.join(v.field for v in result.variables)}"
    )


def value_of(result: RiskResult, key: str) -> float | None:
    """The measure's value, for range and ordering assertions.

    Exact numbers are pinned with `assert_value`; this is for the comparisons the
    pre-migration file wrote against `result.score` / `result.risk_30y_pct` and
    that have no single expected literal (`0 < score <= 100`, monotone in age).
    """
    return get_measure(result, key).value


# ── Golden test: bit-for-bit parity with the official Appendix S1 workbook ───

class TestOfficialExcelParity:
    """Every published output of the official Excel calculator, exactly.

    These are the cached values in the hidden `values` sheet of
    `docs/SCORE2-HF_calculator.xlsm`, which is byte-identical to the published
    Supplementary Appendix S1. Matching all of them pins every coefficient,
    both baseline survivals, all 16 recalibration scale pairs, the
    power-not-product rule, the fraction-not-percentage rule, and the fact
    that the 30-year risk is calibrated from the uncalibrated 10-year risk.
    """

    def test_linear_predictor_men(self):
        # The one golden value that is NOT bit-identical: the workbook's cached
        # cell holds one fewer significant digit than a double does, so the two
        # differ by 1 ULP (4e-17 absolute, 4e-16 relative). Every other value in
        # this class is asserted with ==.
        assert lp(sex="male", age=55, current_smoking=True, egfr=90) == pytest.approx(
            0.1002417530469735, abs=1e-16
        )

    def test_linear_predictor_women(self):
        assert lp(sex="female", age=55, current_smoking=True, egfr=90) == (
            0.29857131742800397
        )

    def test_uncalibrated_risk_men(self):
        uncalibrated = _uncalibrated_risk("male", lp(sex="male", age=55, current_smoking=True, egfr=90))
        assert uncalibrated == 1.2704804686102467e-02

    def test_uncalibrated_risk_women(self):
        uncalibrated = _uncalibrated_risk("female", lp(sex="female", age=55, current_smoking=True, egfr=90))
        assert uncalibrated == 1.0230713831270721e-02

    @pytest.mark.parametrize("region", ["low", "moderate", "high", "very_high"])
    @pytest.mark.parametrize("sex", ["male", "female"])
    def test_calibrated_10_year_risk_matches_workbook(self, sex, region):
        uncalibrated = _uncalibrated_risk(
            sex, lp(sex=sex, age=55, current_smoking=True, egfr=90)
        )
        got = _calibrated_risk(uncalibrated, region=region, sex=sex, horizon="10") * 100
        assert got == EXCEL_10Y[sex][region]

    @pytest.mark.parametrize("region", ["low", "moderate", "high", "very_high"])
    @pytest.mark.parametrize("sex", ["male", "female"])
    def test_calibrated_30_year_risk_matches_workbook(self, sex, region):
        uncalibrated = _uncalibrated_risk(
            sex, lp(sex=sex, age=55, current_smoking=True, egfr=90)
        )
        got = _calibrated_risk(uncalibrated, region=region, sex=sex, horizon="30") * 100
        assert got == EXCEL_30Y[sex][region]

    def test_workbook_transformed_variables(self):
        """Spot-check the workbook's own intermediate cells (values!C, D6, D9)."""
        cage = (55 - 60) / 5
        assert cage == pytest.approx(-1.0)
        # values!D6 = smoking main + smoking x age = 0.4956 + (-1)(-0.0624)
        assert 0.4956 + cage * (-0.0624) == pytest.approx(0.55799999999999994, rel=1e-13)
        # values!C9 = (LN(90) - 4.5) / 0.15
        assert (math.log(90) - 4.5) / 0.15 == pytest.approx(
            -1.2688644648998586e-03, rel=1e-13
        )

    @pytest.mark.parametrize("region", ["low", "moderate", "high", "very_high"])
    def test_calculator_end_to_end_matches_workbook(self, calculator, region):
        """The public result matches the workbook to its reported precision."""
        result = calculator.calculate({**EXCEL_PATIENT, "region": region})
        assert value_of(result, HF_10Y) == pytest.approx(EXCEL_10Y["male"][region], abs=0.005)
        assert value_of(result, HF_30Y) == pytest.approx(EXCEL_30Y["male"][region], abs=0.005)


# ── One test per published coefficient ───────────────────────────────────────

class TestLinearPredictorTerms:
    """Each coefficient in isolation, against Supplementary Methods Table 1."""

    def test_all_centred_reference_gives_zero(self):
        assert lp() == pytest.approx(0.0, abs=1e-15)

    @pytest.mark.parametrize("sex", ["male", "female"])
    def test_reference_is_zero_for_both_sexes(self, sex):
        assert lp(sex=sex) == pytest.approx(0.0, abs=1e-15)

    def test_age_main_effect(self):
        assert lp(age=65) - lp() == pytest.approx(0.4578)

    def test_smoking_main_effect(self):
        assert lp(current_smoking=True) - lp() == pytest.approx(0.4956)

    def test_antihypertensive_main_effect(self):
        assert lp(antihypertensive_medication=True) - lp() == pytest.approx(0.4629)

    def test_sbp_main_effect(self):
        # csbp = (140 - 120)/20 = 1
        assert lp(systolic_bp=140) - lp() == pytest.approx(0.1456)

    def test_bmi_main_and_quadratic_together_at_plus_one(self):
        # cbmi = 1, so BMI and BMI^2 both contribute their coefficient.
        assert lp(bmi=30) - lp() == pytest.approx(0.3065 + 0.0027)

    def test_bmi_quadratic_is_symmetric_and_men_positive(self):
        # cbmi = -1 gives the same quadratic term, so the difference between
        # +/-1 isolates the linear part.
        assert (lp(bmi=30) - lp(bmi=20)) == pytest.approx(2 * 0.3065)

    def test_bmi_quadratic_sign_flips_in_women(self):
        assert lp(sex="female", bmi=30) - lp(sex="female") == pytest.approx(
            0.3100 + (-0.0058)
        )

    def test_diabetes_main_effect(self):
        assert lp(diabetes=True) - lp() == pytest.approx(0.1493)

    def test_ln_egfr_main_and_quadratic(self):
        # clnegfr = 1 requires eGFR = exp(4.5 + 0.15)
        egfr = math.exp(4.5 + 0.15)
        assert lp(egfr=egfr) - lp() == pytest.approx(-0.0298 + 0.0046)

    def test_egfr_enters_as_natural_log_not_linear(self):
        # eGFR 90 is close to the centring value exp(4.5) = 90.017, so the
        # transformed term is near zero; a linear (90-80)/x term would not be.
        assert lp(egfr=90) - lp() == pytest.approx(0.0, abs=1e-4)

    def test_antihypertensive_x_sbp_interaction(self):
        got = lp(antihypertensive_medication=True, systolic_bp=140) - lp()
        assert got == pytest.approx(0.4629 + 0.1456 + (-0.0443))

    def test_smoking_x_age_interaction(self):
        got = lp(current_smoking=True, age=65) - lp(age=65)
        assert got == pytest.approx(0.4956 + (-0.0624))

    def test_sbp_x_age_interaction(self):
        got = lp(systolic_bp=140, age=65) - lp(systolic_bp=140) - lp(age=65) + lp()
        assert got == pytest.approx(-0.0227)

    def test_diabetes_x_age_interaction(self):
        got = lp(diabetes=True, age=65) - lp(diabetes=True) - lp(age=65) + lp()
        assert got == pytest.approx(0.0342)

    def test_antihypertensive_x_age_interaction(self):
        got = (
            lp(antihypertensive_medication=True, age=65)
            - lp(antihypertensive_medication=True)
            - lp(age=65)
            + lp()
        )
        assert got == pytest.approx(-0.0333)

    def test_bmi_x_age_interaction(self):
        got = lp(bmi=30, age=65) - lp(bmi=30) - lp(age=65) + lp()
        assert got == pytest.approx(-0.0154)

    def test_ln_egfr_x_age_interaction(self):
        egfr = math.exp(4.5 + 0.15)
        got = lp(egfr=egfr, age=65) - lp(egfr=egfr) - lp(age=65) + lp()
        assert got == pytest.approx(0.0031)

    def test_diabetes_age_at_diagnosis_term(self):
        # cagediab = (55 - 50)/5 = 1; HbA1c at its centring value contributes 0.
        got = lp(diabetes=True, age_at_diabetes_diagnosis=55, hba1c=31.0) - lp(diabetes=True)
        assert got == pytest.approx(-0.0258)

    def test_hba1c_term(self):
        # chba1c = (40.34 - 31)/9.34 = 1; age at diagnosis at its centring value.
        got = lp(diabetes=True, age_at_diabetes_diagnosis=50, hba1c=40.34) - lp(diabetes=True)
        assert got == pytest.approx(0.1058)

    def test_hba1c_x_age_interaction(self):
        got = (
            lp(age=65, diabetes=True, age_at_diabetes_diagnosis=50, hba1c=40.34)
            - lp(age=65, diabetes=True)
            - lp(diabetes=True, age_at_diabetes_diagnosis=50, hba1c=40.34)
            + lp(diabetes=True)
        )
        assert got == pytest.approx(-0.0175)

    def test_diabetes_only_terms_require_diabetes_true(self):
        """Supplementary Methods Table 1 footnote: "* if hxdiabbin=1, else 0"."""
        with_fields = lp(
            diabetes=False, age_at_diabetes_diagnosis=25, hba1c=200.0
        )
        assert with_fields == pytest.approx(lp(), abs=1e-15)

    def test_women_diabetes_only_coefficients(self):
        got = (
            lp(sex="female", diabetes=True, age_at_diabetes_diagnosis=55, hba1c=40.34)
            - lp(sex="female", diabetes=True)
        )
        assert got == pytest.approx(-0.0921 + 0.1182)

    def test_smoking_interaction_larger_in_women(self):
        male_delta = lp(current_smoking=True, age=65) - lp(age=65)
        female_delta = (
            lp(sex="female", current_smoking=True, age=65) - lp(sex="female", age=65)
        )
        assert female_delta > male_delta

    def test_every_coefficient_key_exists_for_both_sexes(self):
        assert set(_MODEL_COEFFICIENTS["male"]) == set(_MODEL_COEFFICIENTS["female"])
        assert len(_MODEL_COEFFICIENTS["male"]) == 19


# ── Calibration behaviour ────────────────────────────────────────────────────

class TestCalibration:
    """Region and horizon behaviour implied by the published scale pairs."""

    def test_baseline_survivals(self):
        assert _BASELINE_SURVIVAL == {"male": 0.9885, "female": 0.9924}

    def test_all_sixteen_scale_pairs_present(self):
        for region in _REGION_CALIBRATION:
            for sex in ("male", "female"):
                assert set(_REGION_CALIBRATION[region][sex]) == {"10", "30"}
                for horizon in ("10", "30"):
                    assert set(_REGION_CALIBRATION[region][sex][horizon]) == {
                        "scale1",
                        "scale2",
                    }

    def test_scale_pairs_match_supplementary_table_8(self):
        expected = {
            ("low", "male", "10"): (0.2247, 0.8758),
            ("low", "male", "30"): (1.2857, 0.6971),
            ("low", "female", "10"): (-0.0229, 0.8181),
            ("low", "female", "30"): (1.6742, 0.7311),
            ("moderate", "male", "10"): (0.5441, 0.8695),
            ("moderate", "male", "30"): (1.5053, 0.6786),
            ("moderate", "female", "10"): (0.3562, 0.8511),
            ("moderate", "female", "30"): (2.1173, 0.7724),
            ("high", "male", "10"): (0.7070, 0.7344),
            ("high", "male", "30"): (0.7495, 0.3944),
            ("high", "female", "10"): (0.7611, 0.7779),
            ("high", "female", "30"): (1.6327, 0.5536),
            ("very_high", "male", "10"): (1.0927, 0.6785),
            ("very_high", "male", "30"): (0.9650, 0.3275),
            ("very_high", "female", "10"): (1.2640, 0.7459),
            ("very_high", "female", "30"): (1.7426, 0.4598),
        }
        for (region, sex, horizon), (s1, s2) in expected.items():
            pair = _REGION_CALIBRATION[region][sex][horizon]
            assert (pair["scale1"], pair["scale2"]) == (s1, s2)

    def test_calibration_takes_a_probability_not_a_percentage(self):
        """Feeding the percentage in would be a 100x error inside the logs."""
        uncalibrated = 0.012704804686102467
        as_fraction = _calibrated_risk(uncalibrated, region="low", sex="male", horizon="10")
        assert as_fraction == pytest.approx(0.027133789347180803, rel=1e-9)

    def test_risk_is_monotone_in_region_for_10_year_across_the_age_range(self):
        for sex in ("male", "female"):
            for age in range(40, 85):
                uncalibrated = _uncalibrated_risk(
                    sex, lp(sex=sex, age=float(age))
                )
                seq = [
                    _calibrated_risk(uncalibrated, region=r, sex=sex, horizon="10")
                    for r in ("low", "moderate", "high", "very_high")
                ]
                assert seq == sorted(seq), f"region ordering broken: {sex} {age}"

    def test_30_year_risk_at_least_10_year_risk_for_eligible_ages(self):
        for sex in ("male", "female"):
            for age in range(40, 60):
                uncalibrated = _uncalibrated_risk(
                    sex, lp(sex=sex, age=float(age), systolic_bp=130, bmi=27, egfr=85)
                )
                for region in ("low", "moderate", "high", "very_high"):
                    r10 = _calibrated_risk(uncalibrated, region=region, sex=sex, horizon="10")
                    r30 = _calibrated_risk(uncalibrated, region=region, sex=sex, horizon="30")
                    assert r30 >= r10, f"{sex} {age} {region}: {r30} < {r10}"

    def test_high_region_30_year_can_fall_below_moderate(self):
        """Published-parameter artefact, not a bug - see plan Sec 1.3.

        The high-risk 30-year slope (0.3944 men, 0.5536 women) is much flatter
        than the moderate-risk one, so past an uncalibrated 10-year risk of
        about 6.8% (men) / 10.4% (women) the high region estimates LESS.
        """
        uncalibrated = 0.1108140513  # E3 below
        moderate = _calibrated_risk(uncalibrated, region="moderate", sex="female", horizon="30")
        high = _calibrated_risk(uncalibrated, region="high", sex="female", horizon="30")
        assert high < moderate

    def test_e3_non_monotonicity_witness_end_to_end(self, calculator):
        """The plan Sec 6 witness, pinned through the public API.

        E3 (58 F, SBP 150, BMI 32, smoker, T2DM dx 45 with HbA1c 69, antihyp,
        eGFR 60) has an uncalibrated 10-year risk of 0.1108141, past the female
        crossing point of 10.4%. The published row gives moderate 30-year
        79.5840 against high 30-year 79.0631 - the moderate region estimates
        MORE at 30 years for the same patient, while the 10-year ordering stays
        normal (20.6021 < 33.2726). Derived from the patient, not from a
        hardcoded linear predictor, so a regression in the T2DM block or the
        calibration would be caught here.
        """
        moderate = calculator.calculate({**E3_PATIENT, "region": "moderate"})
        high = calculator.calculate({**E3_PATIENT, "region": "high"})
        assert value_of(moderate, HF_10Y) == pytest.approx(20.6021, abs=0.005)
        assert value_of(high, HF_10Y) == pytest.approx(33.2726, abs=0.005)
        assert value_of(moderate, HF_10Y) < value_of(high, HF_10Y), (
            "10-year region ordering must hold"
        )
        assert value_of(moderate, HF_30Y) == pytest.approx(79.5840, abs=0.005)
        assert value_of(high, HF_30Y) == pytest.approx(79.0631, abs=0.005)
        assert value_of(moderate, HF_30Y) > value_of(high, HF_30Y), (
            "published 30-year inversion: moderate must exceed high for E3"
        )

    def test_scores_are_probabilities_in_the_open_unit_interval(self):
        for sex in ("male", "female"):
            for age in (40, 60, 84):
                uncalibrated = _uncalibrated_risk(sex, lp(sex=sex, age=float(age)))
                for region in ("low", "moderate", "high", "very_high"):
                    for horizon in ("10", "30"):
                        value = _calibrated_risk(
                            uncalibrated, region=region, sex=sex, horizon=horizon
                        )
                        assert 0.0 < value < 1.0


# ── Input model ──────────────────────────────────────────────────────────────

class TestInputModel:
    """Tests for the Score2HfInput Pydantic model directly."""

    def _valid_data(self, overrides=None):
        data = dict(EXCEL_PATIENT)
        data["region"] = "low"
        if overrides:
            data.update(overrides)
        return data

    def test_valid_input(self):
        model = Score2HfInput.model_validate(self._valid_data())
        assert model.age == 55
        assert model.sex == "male"
        assert model.current_smoking is True
        assert model.diabetes is False
        assert model.region == "low"
        assert model.age_at_diabetes_diagnosis is None
        assert model.hba1c is None

    def test_sex_normalization(self):
        assert Score2HfInput.model_validate(self._valid_data({"sex": "M"})).sex == "male"
        assert Score2HfInput.model_validate(self._valid_data({"sex": "Female"})).sex == "female"

    def test_invalid_sex(self):
        with pytest.raises(ValidationError):
            Score2HfInput.model_validate(self._valid_data({"sex": "other"}))

    def test_region_normalization(self):
        for raw, expected in (
            ("LOW", "low"),
            ("Very High", "very_high"),
            ("very-high", "very_high"),
            ("VERY_HIGH", "very_high"),
            ("moderate", "moderate"),
        ):
            assert Score2HfInput.model_validate(self._valid_data({"region": raw})).region == expected

    def test_invalid_region(self):
        with pytest.raises(ValidationError):
            Score2HfInput.model_validate(self._valid_data({"region": "extreme"}))

    @pytest.mark.parametrize("age,valid", [(39, False), (40, True), (84, True), (85, False)])
    def test_age_bounds_are_the_official_calculators(self, age, valid):
        if valid:
            assert Score2HfInput.model_validate(self._valid_data({"age": age})).age == age
        else:
            with pytest.raises(ValidationError):
                Score2HfInput.model_validate(self._valid_data({"age": age}))

    @pytest.mark.parametrize("value,valid", [(99, False), (100, True), (200, True), (201, False)])
    def test_sbp_bounds(self, value, valid):
        if valid:
            assert Score2HfInput.model_validate(self._valid_data({"systolic_bp": value})).systolic_bp == value
        else:
            with pytest.raises(ValidationError):
                Score2HfInput.model_validate(self._valid_data({"systolic_bp": value}))

    @pytest.mark.parametrize("value,valid", [(14, False), (15, True), (65, True), (66, False)])
    def test_bmi_bounds(self, value, valid):
        if valid:
            assert Score2HfInput.model_validate(self._valid_data({"bmi": value})).bmi == value
        else:
            with pytest.raises(ValidationError):
                Score2HfInput.model_validate(self._valid_data({"bmi": value}))

    @pytest.mark.parametrize("value,valid", [(29, False), (30, True), (150, True), (151, False)])
    def test_egfr_bounds_exclude_kidney_failure(self, value, valid):
        if valid:
            assert Score2HfInput.model_validate(self._valid_data({"egfr": value})).egfr == value
        else:
            with pytest.raises(ValidationError):
                Score2HfInput.model_validate(self._valid_data({"egfr": value}))

    @pytest.mark.parametrize("value,valid", [(9, False), (10, True), (250, True), (251, False)])
    def test_hba1c_bounds(self, value, valid):
        data = self._valid_data({"diabetes": True, "hba1c": value, "age_at_diabetes_diagnosis": 50})
        if valid:
            assert Score2HfInput.model_validate(data).hba1c == value
        else:
            with pytest.raises(ValidationError):
                Score2HfInput.model_validate(data)

    def test_age_at_diagnosis_below_20_rejected(self):
        with pytest.raises(ValidationError):
            Score2HfInput.model_validate(
                self._valid_data({"diabetes": True, "age_at_diabetes_diagnosis": 19})
            )

    def test_age_at_diagnosis_after_current_age_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            Score2HfInput.model_validate(
                self._valid_data({"diabetes": True, "age_at_diabetes_diagnosis": 60})
            )
        assert "cannot be greater than age" in str(exc_info.value)

    def test_age_at_diagnosis_after_age_allowed_for_non_diabetic(self):
        """Plan Sec 2: corrected rather than blocked.

        The T2DM fields cannot contribute when diabetes is False, so an
        impossible age at diagnosis attached to a non-diabetic is not a reason
        to refuse the estimate.
        """
        model = Score2HfInput.model_validate(
            self._valid_data({"diabetes": False, "age_at_diabetes_diagnosis": 70})
        )
        assert model.age_at_diabetes_diagnosis == 70.0

    def test_diabetes_without_details_is_valid_reduced_mode(self):
        model = Score2HfInput.model_validate(self._valid_data({"diabetes": True}))
        assert model.diabetes is True
        assert model.hba1c is None
        assert model.age_at_diabetes_diagnosis is None

    def test_unknown_fields_are_refused(self, calculator):
        """Repo-wide behaviour: `CalculatorInput` forbids extras.

        A caller that reuses a `score2` parameter bag for SCORE2-HF used to have its
        cholesterol values quietly dropped, and would receive a score with no sign
        that the fields were not read. In a clinical API the miss is the dangerous
        part: an agent that believes it supplied a variable will reason from the
        result as if it had. The model now refuses the call and names the fields.
        """
        from pydantic import ValidationError

        with pytest.raises(ValidationError) as exc_info:
            calculator.calculate(
                {**self._valid_data(), "total_cholesterol": 5.5, "hdl_cholesterol": 1.2}
            )
        fields = sorted(item["loc"][0] for item in exc_info.value.errors())
        assert fields == ["hdl_cholesterol", "total_cholesterol"]

    def test_no_cholesterol_or_af_fields(self):
        fields = set(Score2HfInput.model_fields)
        assert "total_cholesterol" not in fields
        assert "hdl_cholesterol" not in fields
        assert "non_hdl_c" not in fields
        assert "atrial_fibrillation" not in fields
        assert "aspirin" not in fields


# ── Reduced-input mode (T2DM imputation) ─────────────────────────────────────

class TestReducedMode:
    """The T2DM-only predictors are optional and imputed at cohort medians."""

    def test_men_use_male_medians(self):
        model = as_input({"diabetes": True})
        age_at_diagnosis, hba1c, imputed = _resolve_t2dm_predictors(model)
        assert (age_at_diagnosis, hba1c) == (54.0, 51.0)
        assert imputed == {"age_at_diabetes_diagnosis": 54.0, "hba1c": 51.0}

    def test_women_use_female_medians(self):
        model = as_input({"sex": "female", "diabetes": True})
        age_at_diagnosis, hba1c, imputed = _resolve_t2dm_predictors(model)
        assert (age_at_diagnosis, hba1c) == (55.0, 52.0)
        assert imputed == {"age_at_diabetes_diagnosis": 55.0, "hba1c": 52.0}

    def test_partial_imputation_names_only_what_was_imputed(self):
        model = as_input({"diabetes": True, "hba1c": 69.0})
        age_at_diagnosis, hba1c, imputed = _resolve_t2dm_predictors(model)
        assert hba1c == 69.0
        assert age_at_diagnosis == 54.0
        assert imputed == {"age_at_diabetes_diagnosis": 54.0}

        model = as_input({"diabetes": True, "age_at_diabetes_diagnosis": 45.0})
        age_at_diagnosis, hba1c, imputed = _resolve_t2dm_predictors(model)
        assert age_at_diagnosis == 45.0
        assert hba1c == 51.0
        assert imputed == {"hba1c": 51.0}

    def test_full_mode_imputes_nothing(self):
        model = as_input({"diabetes": True, "age_at_diabetes_diagnosis": 45.0, "hba1c": 69.0})
        _, _, imputed = _resolve_t2dm_predictors(model)
        assert imputed == {}

    def test_non_diabetic_details_are_dropped(self):
        model = as_input({"diabetes": False, "age_at_diabetes_diagnosis": 45.0, "hba1c": 69.0})
        age_at_diagnosis, hba1c, imputed = _resolve_t2dm_predictors(model)
        assert (age_at_diagnosis, hba1c) == (None, None)
        assert imputed == {}

    def test_median_imputation_never_exceeds_patient_age(self):
        model = as_input({"diabetes": True, "age": 41})
        age_at_diagnosis, _, _ = _resolve_t2dm_predictors(model)
        assert age_at_diagnosis <= 41

    def test_hba1c_is_ledged_as_imputed_at_the_cohort_median_for_men(self, calculator):
        """Spec §4.3: the imputed number is a ledger row, not an Assumption.

        `value` stays null — the caller sent nothing — and `used_value` is the
        derivation-cohort median the model chose. The prose names the cohort, the
        sex the median was taken for and the value used, and keeps the clinical
        guidance the retired `imputed_input` warning carried, because a migration
        that dropped it would be a disclosure regression.
        """
        result = calculator.calculate({**EXCEL_PATIENT, "diabetes": True, "region": "low"})
        entry = ledger_entry(result, "hba1c")

        assert entry.state == "imputed"
        assert entry.value is None
        assert entry.used_value == 51.0
        assert (entry.unit, entry.used_unit) == ("mmol/mol", "mmol/mol")
        assert "derivation-cohort median for men" in entry.derivation
        assert "51 mmol/mol" in entry.derivation
        assert (
            "imputation can understate risk by several percentage points in "
            "long-duration or poorly controlled diabetes" in entry.derivation
        )

        # The medians are sex-dependent, so the prose cannot be one string.
        woman = calculator.calculate(
            {**EXCEL_PATIENT, "sex": "female", "diabetes": True, "region": "low"}
        )
        female_entry = ledger_entry(woman, "hba1c")
        assert female_entry.used_value == 52.0
        assert "derivation-cohort median for women" in female_entry.derivation

    def test_age_at_diabetes_diagnosis_is_ledged_as_imputed_and_capped_at_age(self, calculator):
        """The imputed median never exceeds the patient's age, and the row says so.

        At 41 the male median (54) is capped, so the row must state the value the
        model actually used and that it was capped — the reason the retired
        Assumption recorded the used value rather than the median (design §9.3).
        """
        result = calculator.calculate(
            {**EXCEL_PATIENT, "age": 41, "diabetes": True, "region": "low"}
        )
        entry = ledger_entry(result, "age_at_diabetes_diagnosis")

        assert entry.state == "imputed"
        assert entry.value is None
        assert entry.used_value == 41.0
        assert (entry.unit, entry.used_unit) == ("years", "years")
        assert "derivation-cohort median for men (54 years)" in entry.derivation
        assert "capped at the patient's age of 41 years" in entry.derivation
        assert (
            "imputation can understate risk by several percentage points in "
            "long-duration or poorly controlled diabetes" in entry.derivation
        )

    def test_no_imputed_input_assumption_or_warning_is_emitted(self, calculator):
        """Spec §3: the kind and the code are retired, and the ledger states the
        numbers once. This call imputes both predictors and discloses nothing else,
        so `assumptions[]` is empty by construction — `score2_hf` declares no
        `ByInput` ladder.
        """
        result = calculator.calculate({**EXCEL_PATIENT, "diabetes": True, "region": "low"})

        assert not [a for a in result.assumptions if a.kind == "imputed_input"]
        assert result.assumptions == []
        assert "imputed_input" not in {w.code for w in result.warnings}
        assert ["imputed", "imputed"] == [
            ledger_entry(result, field).state
            for field in ("age_at_diabetes_diagnosis", "hba1c")
        ]

    def test_ignored_details_warning_for_non_diabetic(self, calculator):
        result = calculator.calculate(
            {**EXCEL_PATIENT, "diabetes": False, "hba1c": 60.0, "region": "low"}
        )
        warnings = assert_warning(result, "predictor_ignored")
        assert len(warnings) == 1
        assert "were ignored" in warnings[0].message
        assert not [a for a in result.assumptions if a.kind == "imputed_input"]

    def test_impossible_t2dm_details_do_not_block_a_non_diabetic(self, calculator):
        """A stray, impossible age at diagnosis on a non-diabetic is dropped.

        Same estimate as the clean patient, no imputation reported, and the
        existing "were ignored" warning carries the note.
        """
        stray = {
            **EXCEL_PATIENT,
            "diabetes": False,
            "age_at_diabetes_diagnosis": 70.0,  # > age 55
            "hba1c": 60.0,
            "region": "low",
        }
        clean = {
            k: v for k, v in stray.items()
            if k not in ("age_at_diabetes_diagnosis", "hba1c")
        }
        result = calculator.calculate(stray)
        clean_result = calculator.calculate(clean)
        for key in MEASURE_KEYS:
            assert value_of(result, key) == value_of(clean_result, key)
        assert not [a for a in result.assumptions if a.kind == "imputed_input"]
        assert_warning(result, "predictor_ignored")

    def test_reduced_mode_understates_a_severe_diabetic_profile(self, calculator):
        """Plan Sec 5: E3 loses about 7.8 pp of 10-year risk under imputation."""
        e3 = dict(
            age=58, sex="female", systolic_bp=150, bmi=32, current_smoking=True,
            antihypertensive_medication=True, egfr=60, diabetes=True, region="high",
        )
        full = calculator.calculate({**e3, "age_at_diabetes_diagnosis": 45, "hba1c": 69})
        reduced = calculator.calculate(e3)
        assert value_of(full, HF_10Y) == pytest.approx(33.27, abs=0.01)
        assert value_of(reduced, HF_10Y) == pytest.approx(25.52, abs=0.01)

    def test_zero_contribution_would_be_lower_than_median_imputation(self, calculator):
        """The documented reason medians beat centring values (plan Sec 0.5)."""
        base = dict(
            age=65, sex="male", systolic_bp=140, bmi=29, current_smoking=False,
            antihypertensive_medication=True, egfr=72, diabetes=True, region="low",
        )
        medians = calculator.calculate(base)
        centred = calculator.calculate(
            {**base, "age_at_diabetes_diagnosis": 50, "hba1c": 31}
        )
        assert value_of(medians, HF_10Y) == pytest.approx(9.75, abs=0.01)
        assert value_of(centred, HF_10Y) == pytest.approx(8.47, abs=0.01)


# ── 30-year horizon availability ─────────────────────────────────────────────

class TestHorizonAvailability:
    """30-year risk exists only for ages 40-59 (Appendix S1 prints "NA")."""

    @pytest.mark.parametrize("age", [40, 45, 55, 59])
    def test_available_up_to_59(self, calculator, age):
        result = calculator.calculate({**EXCEL_PATIENT, "age": age, "region": "low"})
        assert value_of(result, HF_30Y) is not None

    @pytest.mark.parametrize("age", [60, 70, 84])
    def test_none_above_59_with_warning(self, calculator, age):
        result = calculator.calculate({**EXCEL_PATIENT, "age": age, "region": "low"})
        assert_value(result, HF_30Y, None)
        warnings = assert_warning(result, "value_not_available")
        assert len(warnings) == 1
        assert "40-59" in warnings[0].message

    def test_a_null_measure_is_unbanded_and_states_its_declared_reason(self, calculator):
        """design §5.4 and §8.2, and the `score2_hf` half of Review Focus 1.

        The null measure keeps a null band triple and renders the reason declared
        on its `MeasureSpec`; the 10-year measure stays numeric and stays the
        headline, because `score2_hf`'s nullable measure is never the headline and
        no other measure is promoted into that slot.
        """
        result = calculator.calculate({**EXCEL_PATIENT, "age": 70, "region": "low"})
        assert_headline(result, HF_10Y)

        measure = get_measure(result, HF_30Y)
        assert measure.value is None
        assert (measure.band, measure.band_scale, measure.band_thresholds) == (
            None,
            None,
            None,
        )
        assert measure.interpretation == (
            f"{measure.label}: not available — {_NULL_30Y_REASON}."
        )
        assert value_of(result, HF_10Y) is not None
        assert_headline(result, HF_10Y)

    def test_ten_year_always_present(self, calculator):
        for age in (40, 59, 60, 84):
            result = calculator.calculate({**EXCEL_PATIENT, "age": age, "region": "moderate"})
            score = value_of(result, HF_10Y)
            assert score is not None and score > 0

    def test_risk_increases_with_age(self, calculator):
        previous = 0.0
        for age in range(40, 85):
            score = value_of(
                calculator.calculate({**EXCEL_PATIENT, "age": age, "region": "low"}),
                HF_10Y,
            )
            assert score > previous
            previous = score


# ── Extreme inputs ───────────────────────────────────────────────────────────

class TestSaturation:
    """No crash and no out-of-range output anywhere in the input box."""

    def test_all_corners_of_the_input_box(self, calculator):
        corners = []
        for sex in ("male", "female"):
            for age in (40, 84):
                for sbp in (100, 200):
                    for bmi in (15, 65):
                        for egfr in (30, 150):
                            for binaries in ((False, False, False), (True, True, True)):
                                smoking, antihyp, diabetes = binaries
                                corners.append(
                                    {
                                        "sex": sex, "age": age, "systolic_bp": sbp,
                                        "bmi": bmi, "egfr": egfr,
                                        "current_smoking": smoking,
                                        "antihypertensive_medication": antihyp,
                                        "diabetes": diabetes,
                                        "region": "very_high",
                                    }
                                )
        assert len(corners) == 64
        for case in corners:
            result = calculator.calculate(case)
            assert 0.0 < value_of(result, HF_10Y) <= 100.0, case
            risk_30y = value_of(result, HF_30Y)
            if risk_30y is not None:
                assert 0.0 < risk_30y <= 100.0, case

    def test_most_extreme_profile_saturates_and_warns(self, calculator):
        result = calculator.calculate(
            {
                "age": 84, "sex": "female", "systolic_bp": 200, "bmi": 65,
                "current_smoking": True, "antihypertensive_medication": True,
                "egfr": 30, "diabetes": True,
                "age_at_diabetes_diagnosis": 20, "hba1c": 250, "region": "low",
            }
        )
        assert value_of(result, HF_10Y) > 99.0
        warnings = assert_warning(result, "saturation_risk")
        assert len(warnings) == 1
        assert "ceiling of the scale" in warnings[0].message

    def test_lowest_risk_profile_is_numerically_safe(self, calculator):
        result = calculator.calculate(
            {
                "age": 40, "sex": "female", "systolic_bp": 100, "bmi": 15,
                "current_smoking": False, "antihypertensive_medication": False,
                "egfr": 150, "diabetes": False, "region": "low",
            }
        )
        assert 0.0 < value_of(result, HF_10Y) < 0.2
        risk_30y = value_of(result, HF_30Y)
        assert risk_30y is not None and risk_30y < 2.0


# ── Published expected values ────────────────────────────────────────────────

# E3 of plan Sec 5: the profile that demonstrates the published 30-year region
# inversion, so it is referenced by name rather than re-typed per test.
E3_PATIENT = dict(
    sex="female", age=58, systolic_bp=150, bmi=32, current_smoking=True,
    antihypertensive_medication=True, egfr=60, diabetes=True,
    age_at_diabetes_diagnosis=45, hba1c=69,
)


class TestExpectedValues:
    """The pinned table from §5 of this module's design note (git history, tag v0.3.0)."""

    @pytest.mark.parametrize(
        "label,patient,region,expected_10y,expected_30y",
        [
            ("E1", dict(sex="male", age=55, systolic_bp=120, bmi=25, current_smoking=True,
                        antihypertensive_medication=False, egfr=90, diabetes=False),
             "low", 2.7134, 15.9042),
            ("E2", dict(sex="female", age=55, systolic_bp=120, bmi=25, current_smoking=True,
                        antihypertensive_medication=False, egfr=90, diabetes=False),
             "low", 2.2844, 17.1246),
            ("E3", E3_PATIENT, "high", 33.2726, 79.0631),
            ("E3", E3_PATIENT, "moderate", 20.6021, 79.5840),
            ("E4", dict(sex="male", age=45, systolic_bp=118, bmi=26, current_smoking=False,
                        antihypertensive_medication=False, egfr=100, diabetes=False),
             "moderate", 1.0974, 8.3741),
            ("E5", dict(sex="female", age=70, systolic_bp=160, bmi=33, current_smoking=True,
                        antihypertensive_medication=True, egfr=55, diabetes=True,
                        age_at_diabetes_diagnosis=55, hba1c=58),
             "very_high", 64.8498, None),
            ("E6", dict(sex="male", age=62, systolic_bp=125, bmi=27, current_smoking=False,
                        antihypertensive_medication=True, egfr=88, diabetes=False),
             "low", 4.8698, None),
        ],
    )
    def test_expected_values(self, calculator, label, patient, region, expected_10y, expected_30y):
        result = calculator.calculate({**patient, "region": region})
        assert value_of(result, HF_10Y) == pytest.approx(expected_10y, abs=0.005), label
        if expected_30y is None:
            assert value_of(result, HF_30Y) is None, label
        else:
            assert value_of(result, HF_30Y) == pytest.approx(expected_30y, abs=0.005), label

    @pytest.mark.parametrize(
        "region,expected",
        [("low", 2.7134), ("moderate", 3.8167), ("high", 7.9221), ("very_high", 14.3477)],
    )
    def test_e1_across_regions(self, calculator, region, expected):
        result = calculator.calculate({**EXCEL_PATIENT, "region": region})
        assert value_of(result, HF_10Y) == pytest.approx(expected, abs=0.005)

    def test_paper_narrative_seventy_year_old_reference_profile(self, calculator):
        """Results text: 70-year-olds, low region, no adverse factors ~8% M / 6% F.

        The paper's numbers are population averages over real risk-factor
        distributions, so a single reference profile lands somewhat below them;
        this pins the order of magnitude and the sex ordering.
        """
        profile = dict(systolic_bp=120, bmi=25, current_smoking=False,
                       antihypertensive_medication=False, egfr=90, diabetes=False, age=70)
        men = value_of(calculator.calculate({**profile, "sex": "male", "region": "low"}), HF_10Y)
        women = value_of(
            calculator.calculate({**profile, "sex": "female", "region": "low"}), HF_10Y
        )
        assert 4.0 < men < 10.0
        assert 3.0 < women < 8.0
        assert women < men

    def test_paper_narrative_four_adverse_risk_factors(self, calculator):
        """Results text: 70-year-olds, low region, four adverse factors ~24% M / 20% F."""
        profile = dict(systolic_bp=145, bmi=32, current_smoking=True,
                       antihypertensive_medication=True, egfr=90, diabetes=True,
                       age_at_diabetes_diagnosis=60, hba1c=51, age=70)
        men = value_of(
            calculator.calculate({**profile, "sex": "male", "region": "low"}), HF_10Y
        )
        assert 15.0 < men < 30.0

    def test_paper_narrative_very_high_region(self, calculator):
        """Results text: 70-year-olds, very high region, four adverse factors ~59%."""
        profile = dict(systolic_bp=145, bmi=32, current_smoking=True,
                       antihypertensive_medication=True, egfr=90, diabetes=True,
                       age_at_diabetes_diagnosis=60, hba1c=51, age=70)
        result = calculator.calculate({**profile, "sex": "male", "region": "very_high"})
        assert 45.0 < value_of(result, HF_10Y) < 65.0


# ── Metadata ─────────────────────────────────────────────────────────────────

class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "score2_hf"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is Score2HfInput

    def test_required_fields(self, calculator):
        schema = calculator.get_input_schema()
        assert set(schema["required"]) == {
            "age", "sex", "systolic_bp", "bmi", "current_smoking",
            "antihypertensive_medication", "egfr", "diabetes", "region",
        }

    def test_description_states_the_population_and_caveats(self, calculator):
        description = calculator.description
        for phrase in (
            "WITHOUT previous cardiovascular disease",
            "30-year",
            "smart2_hf",
            "CKD-EPI 2021",
            "antihypertensive",
            "No cholesterol input",
            "Do not sum",
            "No guideline risk categories exist",
        ):
            assert phrase in description, phrase

    def test_guideline_records_the_esc_anchor_and_the_publication(self, calculator):
        """Task 29 read `ehag100` and split the one citation the field carried.

        `tbl_ehag098-T4` is a scores table, not a recommendations table: it states the
        population, age criteria and outcome, so it is the definition node and carries
        no class. The prose that discusses the score is `ehag100` Sec 4.1.2
        (`chk_024_01_5845df18`), and 2026 HF Table ILT1 contains no row about risk
        scores at all, which is why no class is assigned. `bands` stays null because no
        guideline table publishes risk categories for this score; the primary
        publication carries the model's own source.
        """
        guideline = calculator.calculate({**EXCEL_PATIENT, "region": "low"}).guideline
        assert guideline.episode == "ehag100"
        assert guideline.definition.startswith(cites("chk_024_01_5845df18"))
        assert guideline.bands is None
        assert guideline.recommendation.startswith(cites("chk_024_01_5845df18"))
        assert "PMID 41810943" in guideline.primary_publication


# ── Measure declarations (plan Appendix A, Task 12) ──────────────────────────

class TestMeasureDeclarations:
    """What the base assembles from, pinned as data rather than as behaviour."""

    def test_both_measures_are_declared(self, calculator):
        assert calculator.measures == (HF_RISK_10Y, HF_RISK_30Y)
        assert calculator.headline == HF_10Y

    def test_keys_horizons_units_directions_and_precisions(self, calculator):
        declared = {spec.key: spec for spec in calculator.measures}
        assert set(declared) == set(MEASURE_KEYS)
        assert declared[HF_10Y].horizon == "10y"
        assert declared[HF_30Y].horizon == "30y"
        for measure in calculator.measures:
            assert measure.unit == "percent"
            assert measure.direction == "higher_is_worse"
            assert measure.outcome == "incident_heart_failure"
            # Appendix A: percent measures are 2 dp unless stated, and the old
            # code rounded both horizons to 2 dp, so nothing moves.
            assert measure.precision == 2

    def test_both_measures_publish_no_bands_and_share_one_reason(self, calculator):
        """One shared reason, so the base emits ONE §6.6 warning naming both keys."""
        reasons = {measure.bands.reason for measure in calculator.measures}
        assert reasons == {_NO_BANDS_REASON}

    def test_no_measure_declares_actions(self, calculator):
        """Design §7: no source node attaches an action to a SCORE2-HF threshold."""
        for measure in calculator.measures:
            assert measure.actions is None

    def test_only_the_thirty_year_measure_declares_a_null_reason(self, calculator):
        assert HF_RISK_30Y.null_reason == _NULL_30Y_REASON
        assert HF_RISK_10Y.null_reason is None


# ── Result envelope ──────────────────────────────────────────────────────────

class TestEnvelopeShape:
    """The shape every migrated calculator must produce (design §17.2)."""

    def test_result_is_a_risk_result(self, calculator):
        result = calculator.calculate({**EXCEL_PATIENT, "region": "low"})
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "score2_hf"

    def test_dumped_keys_are_the_envelope(self, calculator):
        result = calculator.calculate({**EXCEL_PATIENT, "region": "low"})
        assert set(result.model_dump().keys()) == {
            "calculator_id", "provenance", "guideline", "headline", "scores",
            "variables", "audit", "assumptions", "warnings",
        }

    def test_both_horizons_are_measures_on_every_call(self, calculator):
        """design §5.2: the null horizon is still a measure, with a null value.

        Compared as a set: `scores[]` position carries no meaning (design §5.1),
        so the contract cannot be pinned to an array order.
        """
        for age in (45, 75):
            keys = [
                measure.key
                for measure in calculator.calculate(
                    {**EXCEL_PATIENT, "age": age, "region": "low"}
                ).scores
            ]
            assert len(keys) == len(set(keys)) == 2
            assert set(keys) == set(MEASURE_KEYS)

    def test_headline_is_the_ten_year_estimate_whatever_the_age(self, calculator):
        """The headline never changes meaning, and never moves to the null measure."""
        for age in (40, 59, 60, 84):
            assert_headline(
                calculator.calculate({**EXCEL_PATIENT, "age": age, "region": "low"}),
                HF_10Y,
            )

    def test_hf_risk_10y_is_the_10_year_estimate(self, calculator):
        """Both calls report a 10-year risk, so they are comparable across ages."""
        young = calculator.calculate({**EXCEL_PATIENT, "age": 45, "region": "low"})
        old = calculator.calculate({**EXCEL_PATIENT, "age": 75, "region": "low"})
        assert value_of(young, HF_30Y) is not None and value_of(old, HF_30Y) is None
        assert value_of(old, HF_10Y) > value_of(young, HF_10Y)

    @pytest.mark.parametrize(
        "input_data",
        [
            {**EXCEL_PATIENT, "region": "low"},
            {**EXCEL_PATIENT, "age": 84, "region": "very_high"},
            {**E3_PATIENT, "region": "moderate"},
            {**EXCEL_PATIENT, "diabetes": True, "region": "high"},
        ],
    )
    def test_neither_measure_is_ever_banded(self, calculator, input_data):
        result = calculator.calculate(input_data)
        for key in MEASURE_KEYS:
            assert_no_band(result, key)

    def test_one_standing_warning_names_both_unbanded_keys(self, calculator):
        """design §6.6: one warning per distinct reason, naming every key that shares it."""
        warnings = assert_warning(calculator.calculate({**EXCEL_PATIENT, "region": "low"}),
                                  "no_published_risk_categories")
        assert len(warnings) == 1
        message = warnings[0].message
        assert _NO_BANDS_REASON in message
        for key in MEASURE_KEYS:
            assert key in message
        assert "Do not assign a risk category" in message

    def test_the_banded_template_is_the_no_categories_one(self, calculator):
        """design §8.2: label, value in the measure's own unit, then the fixed clause."""
        result = calculator.calculate({**EXCEL_PATIENT, "region": "low"})
        assert get_measure(result, HF_10Y).interpretation == (
            "10-year risk of incident heart failure: 2.71%. No published risk "
            "categories — do not categorise."
        )
        assert get_measure(result, HF_30Y).interpretation == (
            "30-year risk of incident heart failure: 15.9%. No published risk "
            "categories — do not categorise."
        )

    def test_values_are_reported_on_the_declared_grid(self, calculator):
        """The base rounds to 2 dp, which is what the deleted `round(..., 2)` did."""
        result = calculator.calculate({**EXCEL_PATIENT, "region": "low"})
        assert_value(result, HF_10Y, 2.71)
        assert_value(result, HF_30Y, 15.9)

    def test_do_not_sum_warning_is_always_present(self, calculator):
        for input_data in (
            {**EXCEL_PATIENT, "region": "low"},
            {**EXCEL_PATIENT, "age": 84, "region": "very_high"},
        ):
            warnings = assert_warning(calculator.calculate(input_data),
                                      "do_not_sum_with_score2_cvd")
            assert len(warnings) == 1
            assert "Do not sum" in warnings[0].message

    def test_warnings_are_code_and_message_pairs(self, calculator):
        result = calculator.calculate({**EXCEL_PATIENT, "region": "low"})
        assert all(warning.code and warning.message for warning in result.warnings)
        assert {warning.code for warning in result.warnings} == {
            "no_published_risk_categories",
            "do_not_sum_with_score2_cvd",
        }

    def test_no_selector_default_or_ladder_choice_is_recorded(self, calculator):
        """Every input is required and no ladder is context-keyed, so nothing to record.

        The only `assumptions` this calculator can produce are the T2DM
        imputations (design §9.3).
        """
        result = calculator.calculate({**EXCEL_PATIENT, "region": "low"})
        assert result.assumptions == []

    def test_audit_is_empty_for_this_calculator(self, calculator):
        """design §18 decision 12 / §13: SCORE2-HF has no per-item breakdown.

        The three fields `Score2HfResult` added were the second horizon (now a
        measure), the imputation record (now an `Assumption`) and the notes (now
        coded warnings), so nothing is left for an audit payload to carry.
        """
        assert calculator.calculate({**EXCEL_PATIENT, "region": "low"}).audit is None

    def test_no_pre_envelope_field_or_sentinel_survives(self, calculator):
        for age in (45, 75):
            result = calculator.calculate({**EXCEL_PATIENT, "age": age, "region": "low"})
            for retired in ("score", "score_type", "risk_level", "risk_30y_pct",
                            "imputed_fields"):
                assert retired not in result.model_dump()
            dumped = result.model_dump_json()
            for sentinel in ("Not available", "Not applicable"):
                assert sentinel not in dumped
