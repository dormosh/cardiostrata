"""Tests for SCORE2-OP coronary risk calculator for older persons.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the arithmetic in `_compute`, including the `[0, 100]` guard, is
byte-for-byte what the module did before migration, so a mismatch here is a
migration bug rather than a test to update.

`score2_op` shares its measure key with `score2` but not its ladder: SCORE2-OP
applies to one age stratum (>=70), so it declares a single `BandLadder`
[7.5, 15.0] rather than a `ByInput(field="age")` pair, and no `ladder_selected`
assumption is recorded (design §6.4). The band slugs are the snake_case forms the
contract requires; the numbers beside them are unchanged.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.score2_op import (
    CVD_10Y,
    Score2OPCalculator,
    Score2OPInput,
    _SATURATION_WARNING_PCT,
    _saturation_disclosures,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.resolution import select_actions
from tests.helpers.envelope import (
    cites,
    assert_band,
    assert_headline,
    assert_value,
    assert_warning,
    get_measure,
)

KEY = "cvd_risk_10y"
LABEL = "10-year risk of fatal and non-fatal atherothrombotic CVD"

# The one ladder Table 5 prints for the >=70 stratum (design §6.3: both floors are
# inclusive, and both are the published values themselves on this measure's 2 dp grid).
THRESHOLDS = [7.5, 15.0]

# Design §9.4's shared saturation threshold, restated here so a change to the
# module's constant fails a test instead of quietly moving the goalposts.
SATURATION_PCT = 95.0


def patient(**overrides) -> dict:
    """The reference patient every test here starts from.

    A 75-year-old man, non-smoker, non-diabetic, SBP 140, total cholesterol 5.5,
    HDL 1.3, in a moderate-risk region: the `_valid_data` body the pre-envelope
    file used throughout its `TestInputModel` and `TestCalculate` classes, whose
    SCORE2-OP value is 17.09% and band `very_high`.
    """
    data = {
        "age": 75,
        "sex": "male",
        "diabetes": False,
        "smoking": False,
        "sbp": 140,
        "total_cholesterol": 5.5,
        "hdl_cholesterol": 1.3,
        "region": "moderate",
    }
    data.update(overrides)
    return data


# The two inputs whose reported value lands exactly on a ladder floor. Pre-migration
# both were banded from the unrounded percent and sat one rung lower than the number
# they printed; both now take the rung their own `value` says they are on.
ON_7_5_FLOOR = patient(sbp=60, total_cholesterol=5.2)
JUST_UNDER_7_5 = patient(sbp=60, total_cholesterol=5.19)
ON_15_FLOOR = patient(sbp=95, total_cholesterol=8.15)
JUST_UNDER_15 = patient(sbp=94, total_cholesterol=8.15)

# The two ends of the model's range: the corner that saturates the recalibrated
# equation, and the lowest-risk corner the input model accepts.
SATURATED_PATIENT = patient(
    age=70, diabetes=True, smoking=True, sbp=300,
    total_cholesterol=12.0, hdl_cholesterol=0.1, region="moderate",
)
LOWEST_CORNER = patient(
    age=70, sex="female", sbp=60, total_cholesterol=1.0,
    hdl_cholesterol=5.0, region="low",
)


@pytest.fixture
def calculator():
    return Score2OPCalculator()


class TestInputModel:
    """Tests for the Score2OPInput Pydantic model directly."""

    def _valid_data(self, overrides=None):
        return patient(**(overrides or {}))

    def test_valid_input(self):
        result = Score2OPInput.model_validate(self._valid_data())
        assert result.age == 75
        assert result.sex == "male"
        assert result.diabetes is False
        assert result.smoking is False

    def test_valid_input_diabetic_smoker(self):
        data = self._valid_data({"diabetes": True, "smoking": True})
        result = Score2OPInput.model_validate(data)
        assert result.diabetes is True
        assert result.smoking is True

    def test_sex_normalization(self):
        assert Score2OPInput.model_validate(self._valid_data({"sex": "MALE"})).sex == "male"
        assert Score2OPInput.model_validate(self._valid_data({"sex": "Female"})).sex == "female"
        assert Score2OPInput.model_validate(self._valid_data({"sex": "m"})).sex == "male"
        assert Score2OPInput.model_validate(self._valid_data({"sex": "f"})).sex == "female"

    def test_invalid_sex(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"sex": "other"}))

    def test_region_normalization(self):
        assert Score2OPInput.model_validate(self._valid_data({"region": "MODERATE"})).region == "moderate"
        assert Score2OPInput.model_validate(self._valid_data({"region": "Low"})).region == "low"
        assert Score2OPInput.model_validate(self._valid_data({"region": "very-high"})).region == "very_high"

    def test_invalid_region(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"region": "extreme"}))

    def test_age_too_low(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"age": 69}))

    def test_age_too_high(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"age": 101}))

    def test_age_boundary_min(self):
        assert Score2OPInput.model_validate(self._valid_data({"age": 70})).age == 70

    def test_hdl_cholesterol_required(self):
        data = self._valid_data()
        del data["hdl_cholesterol"]
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_hdl_below_min(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"hdl_cholesterol": 0.05}))

    def test_hdl_above_max(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"hdl_cholesterol": 5.5}))

    def test_diabetes_required(self):
        data = self._valid_data()
        del data["diabetes"]
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(data)

    def test_sbp_below_min(self):
        with pytest.raises(ValidationError):
            Score2OPInput.model_validate(self._valid_data({"sbp": 59}))


class TestCalculate:
    """Tests for SCORE2-OP score calculation."""

    def _valid_data(self, overrides=None):
        return patient(**(overrides or {}))

    def test_male_moderate_risk(self, calculator):
        input_data = self._valid_data({"smoking": True, "total_cholesterol": 6.3, "hdl_cholesterol": 1.4})
        result = calculator.calculate(input_data)
        assert isinstance(result, RiskResult)
        assert get_measure(result, KEY).value > 0
        assert result.scores[0].band in ("low_to_moderate", "high", "very_high")
        assert_value(result, KEY, 25.16)
        assert_band(result, KEY, "very_high", THRESHOLDS)

    def test_female_low_risk(self, calculator):
        input_data = self._valid_data({
            "age": 72, "sex": "female", "smoking": False, "sbp": 130,
            "total_cholesterol": 5.0, "hdl_cholesterol": 1.5, "region": "low",
        })
        result = calculator.calculate(input_data)
        assert get_measure(result, KEY).value >= 0
        assert_value(result, KEY, 6.49)
        assert_band(result, KEY, "low_to_moderate", THRESHOLDS)

    def test_male_high_risk(self, calculator):
        input_data = self._valid_data({
            "age": 85, "diabetes": True, "smoking": True, "sbp": 160,
            "total_cholesterol": 7.5, "hdl_cholesterol": 0.9, "region": "very_high",
        })
        result = calculator.calculate(input_data)
        assert get_measure(result, KEY).value > 0
        assert_value(result, KEY, 66.96)
        assert_band(result, KEY, "very_high", THRESHOLDS)

    def test_all_regions(self, calculator):
        """Test all four regions produce valid scores."""
        recorded = {
            "low": 13.34,
            "moderate": 17.09,
            "high": 20.54,
            "very_high": 33.59,
        }
        for region, expected in recorded.items():
            result = calculator.calculate(self._valid_data({"region": region}))
            assert get_measure(result, KEY).value >= 0
            assert_value(result, KEY, expected)

    def test_smoking_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(self._valid_data({"smoking": True})), KEY).value
            > get_measure(calculator.calculate(self._valid_data()), KEY).value
        )

    def test_diabetes_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(self._valid_data({"diabetes": True})), KEY).value
            > get_measure(calculator.calculate(self._valid_data()), KEY).value
        )

    def test_higher_age_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(self._valid_data({"age": 85})), KEY).value
            >= get_measure(calculator.calculate(self._valid_data({"age": 72})), KEY).value
        )

    def test_higher_sbp_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(self._valid_data({"sbp": 160})), KEY).value
            >= get_measure(calculator.calculate(self._valid_data({"sbp": 120})), KEY).value
        )

    def test_higher_hdl_decreases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(self._valid_data({"hdl_cholesterol": 1.8})), KEY).value
            <= get_measure(calculator.calculate(self._valid_data({"hdl_cholesterol": 0.9})), KEY).value
        )

    def test_boundary_age_70(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 70, "sbp": 120, "total_cholesterol": 5.0, "region": "low",
        }))
        assert get_measure(result, KEY).value >= 0
        assert_value(result, KEY, 7.02)
        assert_band(result, KEY, "low_to_moderate", THRESHOLDS)

    def test_risk_category_low_to_moderate(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 70, "sex": "female", "sbp": 120,
            "total_cholesterol": 4.5, "hdl_cholesterol": 1.5, "region": "low",
        }))
        assert get_measure(result, KEY).value < 7.5
        assert_band(result, KEY, "low_to_moderate", THRESHOLDS)
        assert_value(result, KEY, 4.72)

    def test_risk_category_high(self, calculator):
        result = calculator.calculate(self._valid_data({
            "age": 85, "diabetes": True, "smoking": True, "sbp": 160,
            "total_cholesterol": 7.0, "hdl_cholesterol": 1.0, "region": "very_high",
        }))
        assert result.scores[0].band in ("high", "very_high")
        assert_band(result, KEY, "very_high", THRESHOLDS)
        assert_value(result, KEY, 64.11)


class TestEnvelopeShape:
    """What the result contract adds on top of the number (design §4, §5.1, §6.3)."""

    def _valid_data(self, overrides=None):
        return patient(**(overrides or {}))

    def test_headline_names_the_cvd_measure(self, calculator):
        assert_headline(calculator.calculate(self._valid_data()), KEY)

    def test_measure_carries_its_own_unit_horizon_and_outcome(self, calculator):
        measure = get_measure(calculator.calculate(self._valid_data()), KEY)
        assert measure.label == LABEL
        assert measure.unit == "percent"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "10y"
        assert measure.outcome == "fatal_and_non_fatal_cvd"

    def test_one_measure_is_declared_and_it_is_the_headline(self):
        assert Score2OPCalculator.measures == (CVD_10Y,)
        assert Score2OPCalculator.headline == KEY

    def test_the_two_published_thresholds_are_declared_as_actions(self):
        """Task 29's action pass.

        `tbl_ehab484-T23` attaches treatment to these exact thresholds in its last
        two rows: "Treatment of ASCVD risk factors is recommended in apparently
        healthy people ... who are at very high CVD risk (... SCORE2-OP >=15% for
        age >=70 years)" (Class I, Level C) and "Treatment of ASCVD risk factors
        should be considered ... who are at high CVD risk (... SCORE2-OP 7.5 to <15%
        for age >=70 years)" (Class IIa, Level C). SCORE2-OP has one ladder, so both
        actions are declarable here — unlike `score2`, whose floors differ by age
        band.
        """
        assert [(a.at_least, a.action, a.source) for a in CVD_10Y.actions] == [
            (7.5, "treatment of ASCVD risk factors should be considered", "tbl_ehab484-T23"),
            (15.0, "treatment of ASCVD risk factors is recommended", "tbl_ehab484-T23"),
        ]
        result = Score2OPCalculator().calculate(patient())
        assert [a.at_least for a in get_measure(result, KEY).actions] == [7.5, 15.0]

    def test_the_measure_cannot_return_null(self, calculator):
        """Every input is required and the recalibration is defined for every linear
        predictor the input model accepts, so no `null_reason` is declared."""
        assert CVD_10Y.null_reason is None
        for patient_input in (self._valid_data(), SATURATED_PATIENT, LOWEST_CORNER):
            assert get_measure(calculator.calculate(patient_input), KEY).value is not None

    def test_the_ladder_is_not_age_stratified(self, calculator):
        """The difference from `score2`, pinned on the thresholds rather than the slug.

        SCORE2-OP is the >=70 instrument: Table 5 prints one row for it, so a
        70-year-old and a 100-year-old read the same [7.5, 15.0]. `score2` switches
        between two ladders at age 50 and records a `ladder_selected` assumption when
        it does (design §6.4); this calculator declares a plain `BandLadder` and
        records nothing.
        """
        for age, expected_value, expected_band in [
            (70, 11.82, "high"),
            (85, 34.05, "very_high"),
            (100, 74.78, "very_high"),
        ]:
            result = calculator.calculate(self._valid_data({"age": age}))
            assert_value(result, KEY, expected_value)
            assert_band(result, KEY, expected_band, THRESHOLDS)
            assert result.assumptions == []

    def test_a_value_on_a_rung_floor_takes_that_rung(self, calculator):
        """`at_least` is inclusive on the reported grid (design §6.3, §6.3.1).

        The base rounds before it bands, so the number a caller reads and the band
        it is told cannot disagree. The deleted `_get_risk_level` banded the
        *unrounded* percent while reporting the rounded one, and on these two inputs
        the two disagreed with each other and with Table 5: a raw 7.4973 was shown as
        7.5 and called `low to moderate` (Table 5: 7.5-<15% is high), and a raw
        14.9975 was shown as 15.0 and called `high` (Table 5: >=15% is very high).
        Both now take the higher rung. The reported values are identical before and
        after the migration; only the rung moves.
        """
        result = calculator.calculate(ON_7_5_FLOOR)
        assert_value(result, KEY, 7.5)
        assert_band(result, KEY, "high", THRESHOLDS)

        result = calculator.calculate(ON_15_FLOOR)
        assert_value(result, KEY, 15.0)
        assert_band(result, KEY, "very_high", THRESHOLDS)

    def test_a_value_one_grid_step_under_a_floor_stays_below_it(self, calculator):
        """The other side of the same boundary: 7.49 and 14.85 lose no rung."""
        result = calculator.calculate(JUST_UNDER_7_5)
        assert_value(result, KEY, 7.49)
        assert_band(result, KEY, "low_to_moderate", THRESHOLDS)

        result = calculator.calculate(JUST_UNDER_15)
        assert_value(result, KEY, 14.85)
        assert_band(result, KEY, "high", THRESHOLDS)

    def test_interpretation_is_the_generated_sentence(self, calculator):
        """Design §8.2's ladder template. 17.09 is 2.09 above the 15.0 floor and the
        adjacent `high` band is 7.5 wide, so the 0.75 tolerance is not reached and no
        proximity clause is appended (§8.3)."""
        measure = get_measure(calculator.calculate(self._valid_data()), KEY)
        assert measure.interpretation == (
            "10-year risk of fatal and non-fatal atherothrombotic CVD: "
            "17.09% — very_high. treatment of ASCVD risk factors should be "
            "considered; treatment of ASCVD risk factors is recommended."
        )

    def test_interpretation_carries_a_proximity_clause_near_a_floor(self, calculator):
        """7.51 sits 0.01 above the `high` floor, well inside 10% of the 7.5-wide
        `high` band, so the clause fires (design §8.3)."""
        measure = get_measure(calculator.calculate(patient(sbp=60, total_cholesterol=5.21)), KEY)
        assert measure.value == 7.51
        assert measure.interpretation == (
            "10-year risk of fatal and non-fatal atherothrombotic CVD: 7.51% — high. "
            "treatment of ASCVD risk factors should be considered. 7.51 sits just "
            "above the low_to_moderate threshold of 7.5."
        )

    def test_guideline_cites_the_band_and_recommendation_nodes(self, calculator):
        """Task 29 confirmed audit §3's row and added the definition node.

        Table 5 is the CVD risk categories table for both instruments and prints the
        >=70 row this ladder is built from ("<7.5% / 7.5 to <15% / >=15%"); Table 23
        carries the Class I, Level B recommendation (§19.3); `chk_019_05_4691d189`
        states what the SCORE2 family estimates.
        """
        guideline = calculator.calculate(self._valid_data()).guideline
        assert guideline.episode == "ehab484"
        assert guideline.definition == cites("chk_019_05_4691d189")
        assert guideline.bands == cites("tbl_ehab484-T5")
        assert guideline.recommendation == (
            f"{cites('tbl_ehab484-T23')} (Class I, Level B)"
        )

    def test_audit_is_null(self, calculator):
        """Design §18 decision 12: no per-item breakdown, so no audit payload."""
        assert calculator.calculate(self._valid_data()).audit is None

    def test_no_sentinel_band_string_survives(self, calculator):
        dumped = calculator.calculate(SATURATED_PATIENT).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped

    def test_no_assumption_is_recorded(self, calculator):
        """Nothing is selected, defaulted, imputed or capped on this calculator's way
        through the model: every input is required, the ladder is fixed, and the
        `[0, 100]` guard never bites (see TestClampIsInert)."""
        assert calculator.calculate(self._valid_data()).assumptions == []


class TestClampIsInert:
    """The `[0, 100]` guard stays, and never bites.

    `1 - exp(-exp(a))` with a finite `a` is confined to `[0, 1]`, so
    `max(0.0, min(100.0, risk))` can never change a number for an accepted input.
    The migration sweep counted 0 clamp bites in 87,808 accepted inputs; these pins
    keep the guard's two ends visible without re-running that sweep.
    """

    def test_the_highest_corner_reaches_100_without_being_clamped(self, calculator):
        result = calculator.calculate(SATURATED_PATIENT)
        assert_value(result, KEY, 100.0)
        assert_band(result, KEY, "very_high", THRESHOLDS)
        codes = [warning.code for warning in result.warnings]
        assert "result_clamped" not in codes

    def test_the_lowest_corner_stays_above_zero(self, calculator):
        """The floor of the scale is not reached: the lowest corner the input model
        accepts still reports 0.56%, so `max(0.0, ...)` had nothing to do."""
        result = calculator.calculate(LOWEST_CORNER)
        assert_value(result, KEY, 0.56)
        assert_band(result, KEY, "low_to_moderate", THRESHOLDS)
        codes = [warning.code for warning in result.warnings]
        assert "result_clamped" not in codes
        assert "saturation_risk" not in codes


class TestSaturationDisclosure:
    def test_the_module_threshold_and_the_test_constant_agree(self):
        assert _SATURATION_WARNING_PCT == SATURATION_PCT

    def test_a_saturated_value_is_named_by_saturation_risk(self, calculator):
        result = calculator.calculate(SATURATED_PATIENT)
        warnings = assert_warning(result, "saturation_risk")
        assert len(warnings) == 1
        assert KEY in warnings[0].message

    def test_a_saturated_value_is_not_also_reported_as_clamped(self, calculator):
        """Design §9.4: never both codes for the same key."""
        codes = [warning.code for warning in calculator.calculate(SATURATED_PATIENT).warnings]
        assert codes.count("saturation_risk") == 1
        assert "result_clamped" not in codes

    def test_a_value_just_under_the_threshold_is_not_disclosed(self, calculator):
        """95.27 is the first grid value above the threshold on the swept grid; the
        91.23 corner below it stays silent, so the disclosure tracks the value."""
        below = calculator.calculate(patient(
            age=100, diabetes=True, smoking=True, sbp=300,
            total_cholesterol=12.0, hdl_cholesterol=0.1, region="very_high",
        ))
        assert_value(below, KEY, 91.23)
        codes = [warning.code for warning in below.warnings]
        assert codes == []

        above = calculator.calculate(patient(
            age=70, sbp=300, total_cholesterol=11.0, hdl_cholesterol=0.1, region="moderate",
        ))
        assert get_measure(above, KEY).value >= SATURATION_PCT
        assert_warning(above, "saturation_risk")

    def test_the_trigger_reads_the_reported_value_not_the_raw_float(self):
        """A raw 94.9964 prints as 95.0, and the disclosure has to agree with the
        number beside it."""
        assert _saturation_disclosures(95.0, clamp_bit=False)
        assert not _saturation_disclosures(94.99, clamp_bit=False)

    def test_the_clamped_branch_exists_and_names_the_key(self):
        """The branch the guard would take if it ever bit, pinned directly because
        no accepted input can reach it (see TestClampIsInert)."""
        warnings = _saturation_disclosures(100.0, clamp_bit=True)
        assert [warning.code for warning in warnings] == ["result_clamped"]
        assert KEY in warnings[0].message


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "score2_op"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() == Score2OPInput

    def test_schema_lists_every_input_field(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert "diabetes" in properties
        assert "region" in properties


class TestReferenceVerification:
    """Manual verification against reference implementation."""

    def test_reference_male_moderate(self):
        """Verify male, moderate region calculation."""
        cage = 75 - 73  # = 2
        csbp = 140 - 150  # = -10
        ctchol = 6.3 - 6  # = 0.3
        chdl = 1.4 - 1.4  # = 0
        diabetes, smoking = 0, 1

        x = (
            0.0634 * cage + 0.4245 * diabetes + 0.3524 * smoking + 0.0094 * csbp
            + 0.0850 * ctchol + (-0.3564) * chdl
            + (-0.0174) * diabetes * cage + (-0.0247) * smoking * cage
            + (-0.0005) * csbp * cage + 0.0073 * ctchol * cage + 0.0091 * chdl * cage
        )

        uncalibrated_risk = 1.0 - (0.7576 ** math.exp(x - 0.0929))
        ln_term = math.log(-math.log(1.0 - uncalibrated_risk))
        calibrated_risk_percent = (1.0 - math.exp(-math.exp(0.01 + 1.25 * ln_term))) * 100.0

        result = Score2OPCalculator().calculate({
            "age": 75, "sex": "male", "diabetes": False, "smoking": True,
            "sbp": 140, "total_cholesterol": 6.3, "hdl_cholesterol": 1.4, "region": "moderate",
        })
        assert abs(get_measure(result, KEY).value - calibrated_risk_percent) < 0.1

    def test_reference_female_low(self):
        """Verify female, low region calculation."""
        cage = 72 - 73
        csbp = 130 - 150
        ctchol = 5.0 - 6
        chdl = 1.5 - 1.4
        diabetes, smoking = 0, 0

        x = (
            0.0789 * cage + 0.6010 * diabetes + 0.4921 * smoking + 0.0102 * csbp
            + 0.0605 * ctchol + (-0.3040) * chdl
            + (-0.0107) * diabetes * cage + (-0.0255) * smoking * cage
            + (-0.0004) * csbp * cage + (-0.0009) * ctchol * cage + 0.0154 * chdl * cage
        )

        uncalibrated_risk = 1.0 - (0.8082 ** math.exp(x - 0.2290))
        ln_term = math.log(-math.log(1.0 - uncalibrated_risk))
        calibrated_risk_percent = (1.0 - math.exp(-math.exp(-0.52 + 1.01 * ln_term))) * 100.0

        result = Score2OPCalculator().calculate({
            "age": 72, "sex": "female", "diabetes": False, "smoking": False,
            "sbp": 130, "total_cholesterol": 5.0, "hdl_cholesterol": 1.5, "region": "low",
        })
        assert abs(get_measure(result, KEY).value - calibrated_risk_percent) < 0.1

    def test_reference_diabetic_male_high(self):
        """Verify diabetic male in high risk region."""
        cage = 80 - 73
        csbp = 155 - 150
        ctchol = 5.8 - 6
        chdl = 1.1 - 1.4
        diabetes, smoking = 1, 0

        x = (
            0.0634 * cage + 0.4245 * diabetes + 0.3524 * smoking + 0.0094 * csbp
            + 0.0850 * ctchol + (-0.3564) * chdl
            + (-0.0174) * diabetes * cage + (-0.0247) * smoking * cage
            + (-0.0005) * csbp * cage + 0.0073 * ctchol * cage + 0.0091 * chdl * cage
        )

        uncalibrated_risk = 1.0 - (0.7576 ** math.exp(x - 0.0929))
        ln_term = math.log(-math.log(1.0 - uncalibrated_risk))
        calibrated_risk_percent = (1.0 - math.exp(-math.exp(0.08 + 1.15 * ln_term))) * 100.0

        result = Score2OPCalculator().calculate({
            "age": 80, "sex": "male", "diabetes": True, "smoking": False,
            "sbp": 155, "total_cholesterol": 5.8, "hdl_cholesterol": 1.1, "region": "high",
        })
        assert abs(get_measure(result, KEY).value - calibrated_risk_percent) < 0.1


class TestActionGrades:
    """Table 23 prints a class and a level beside each treatment threshold.

    >= 15% at age >= 70 is Class I, Level C; 7.5 to < 15% is Class IIa, Level C. The
    grade is copied from the printed cells, and `score2_op` is the corpus's cleanest
    band-plus-action pair, so the grade belongs on the action, not only in the
    `guideline.recommendation` prose.
    """

    def test_very_high_risk_carries_both_rungs_with_their_grades(self, calculator):
        measure = get_measure(
            calculator.calculate(
                {
                    "age": 75,
                    "sex": "female",
                    "diabetes": False,
                    "smoking": True,
                    "sbp": 180,
                    "total_cholesterol": 7.5,
                    "hdl_cholesterol": 0.9,
                    "region": "high",
                }
            ),
            KEY,
        )
        assert measure.band == "very_high"
        assert [(a.at_least, a.clazz, a.level) for a in measure.actions] == [
            (7.5, "IIa", "C"),
            (15.0, "I", "C"),
        ]

    def test_a_risk_between_the_two_floors_carries_only_the_two_a_rung(self):
        crossed = select_actions(9.0, CVD_10Y.actions)
        assert [(a.at_least, a.clazz, a.level) for a in crossed] == [(7.5, "IIa", "C")]
        assert select_actions(7.0, CVD_10Y.actions) == []
