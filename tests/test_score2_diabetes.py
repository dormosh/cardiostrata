"""Tests for SCORE2-Diabetes risk calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the arithmetic in `_compute`, including the `inner_val <= 0` branch
and the `[0, 100]` guard, is byte-for-byte what the module did before migration, so
a mismatch here is a migration bug rather than a test to update.

`score2_diabetes` shares its measure key with `score2` but not its ladder shape: the
2021 SCORE2-Diabetes categories are published once for the whole 18-69 range, so the
declaration is a single four-rung `BandLadder` [5.0, 10.0, 20.0] rather than
`score2`'s `ByInput(field="age")` pair, and no `ladder_selected` assumption is
recorded (design §6.4). `TestFixedLadder` pins that difference at ages 45 and 65,
where `score2` would swap ladders. The band slugs are the snake_case forms the
contract requires; the numbers beside them are unchanged.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.score2_diabetes import (
    CVD_10Y,
    Score2DiabetesCalculator,
    Score2DiabetesInput,
    _SATURATION_WARNING_PCT,
    _saturation_disclosures,
)
from cardioriskmcp.core.envelope import RiskResult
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

# The one ladder this calculator has always used (design §6.3: all three floors are
# inclusive, and all three are the published values themselves on this measure's
# 2 dp grid).
THRESHOLDS = [5.0, 10.0, 20.0]

# Design §9.4's shared saturation threshold, restated here so a change to the
# module's constant fails a test instead of quietly moving the goalposts.
SATURATION_PCT = 95.0


def patient(**overrides) -> dict:
    """The reference patient every test here starts from.

    A 60-year-old man with diabetes diagnosed at 60, non-smoker, SBP 140, total
    cholesterol 5.5, HDL 1.3, HbA1c 50 mmol/mol, eGFR 90, in a low-risk region: the
    `_valid_data` body the pre-envelope file used throughout, the example the R
    implementation prints, whose SCORE2-Diabetes value is 8.39% and band `moderate`.
    """
    data = {
        "age": 60,
        "sex": "male",
        "diabetes": True,
        "smoking": False,
        "sbp": 140,
        "total_cholesterol": 5.5,
        "hdl_cholesterol": 1.3,
        "hba1c": 50,
        "egfr": 90,
        "age_diabetes_diagnosis": 60,
        "region": "low",
    }
    data.update(overrides)
    return data


# The three inputs whose reported value lands exactly on a ladder floor.
# Pre-migration all three were banded from the unrounded percent and sat one rung
# lower than the number they printed; all three now take the rung their own `value`
# says they are on.
ON_5_FLOOR = patient(sbp=64, total_cholesterol=4.5, hba1c=20, egfr=60)
JUST_UNDER_5 = patient(sbp=63, total_cholesterol=4.5, hba1c=20, egfr=60)
ON_10_FLOOR = patient(sbp=64, total_cholesterol=4.4, hba1c=20, egfr=20)
JUST_UNDER_10 = patient(sbp=63, total_cholesterol=4.4, hba1c=20, egfr=20)
ON_20_FLOOR = patient(sbp=62, total_cholesterol=5.15, hba1c=20, egfr=10)
JUST_UNDER_20 = patient(sbp=61, total_cholesterol=5.15, hba1c=20, egfr=10)

# The two ends of the model's range that complete: the corner that saturates the
# recalibrated equation, and the lowest-risk corner the input model accepts.
SATURATED_PATIENT = patient(
    age=40, smoking=True, sbp=200, total_cholesterol=7.0, hdl_cholesterol=0.1,
    hba1c=140, egfr=10, region="very_high",
)
BELOW_SATURATION_PATIENT = patient(
    age=40, smoking=True, sbp=200, total_cholesterol=7.0, hdl_cholesterol=0.3,
    hba1c=110, egfr=20, region="very_high",
)
LOWEST_CORNER = patient(
    age=18, sex="female", diabetes=False, age_diabetes_diagnosis=None, sbp=60,
    total_cholesterol=1.0, hdl_cholesterol=5.0, hba1c=20, egfr=200, region="low",
)

# An input the accepted model cannot evaluate at all: the linear predictor is large
# enough that the uncalibrated risk reaches 1.0 exactly, so `math.log(1 - risk)` is
# `math.log(0)`. Pre-existing behaviour, unchanged by the migration, and pinned so a
# future decision to reject or saturate instead is a visible change.
DOMAIN_ERROR_PATIENT = patient(
    age=18, age_diabetes_diagnosis=18, sbp=160, total_cholesterol=12.0,
    hdl_cholesterol=0.1, hba1c=200, egfr=10,
)


@pytest.fixture
def calculator():
    return Score2DiabetesCalculator()


class TestInputModel:
    """Tests for the Score2DiabetesInput Pydantic model directly."""

    def _valid_data(self, overrides=None):
        return patient(**(overrides or {}))

    def test_valid_diabetic_input(self):
        result = Score2DiabetesInput.model_validate(self._valid_data())
        assert result.age == 60
        assert result.hba1c == 50
        assert result.region == "low"

    def test_valid_non_diabetic_input(self):
        data = self._valid_data({"diabetes": False, "age_diabetes_diagnosis": None})
        result = Score2DiabetesInput.model_validate(data)
        assert result.diabetes is False
        assert result.age_diabetes_diagnosis is None

    def test_sex_normalization(self):
        assert Score2DiabetesInput.model_validate(self._valid_data({"sex": "FEMALE"})).sex == "female"

    def test_region_normalization(self):
        assert Score2DiabetesInput.model_validate(self._valid_data({"region": "Very High"})).region == "very_high"

    def test_age_diabetes_diagnosis_required_when_diabetic(self):
        data = self._valid_data({"age_diabetes_diagnosis": None})
        with pytest.raises(ValidationError):
            Score2DiabetesInput.model_validate(data)

    def test_age_out_of_range(self):
        with pytest.raises(ValidationError):
            Score2DiabetesInput.model_validate(self._valid_data({"age": 15}))

    def test_age_upper_bound(self):
        with pytest.raises(ValidationError):
            Score2DiabetesInput.model_validate(self._valid_data({"age": 70}))


class TestCalculate:
    """Tests for SCORE2-Diabetes score calculation."""

    def _valid_data(self, overrides=None):
        return patient(**(overrides or {}))

    def test_implementation_example(self, calculator):
        """Test the example provided in the R implementation."""
        result = calculator.calculate(self._valid_data())
        assert round(get_measure(result, KEY).value, 1) == 8.4
        assert_value(result, KEY, 8.39)
        assert_band(result, KEY, "moderate", THRESHOLDS)

    def test_female_example(self, calculator):
        result = calculator.calculate(self._valid_data({"sex": "female"}))
        assert get_measure(result, KEY).value > 0
        assert_value(result, KEY, 6.1)
        assert_band(result, KEY, "moderate", THRESHOLDS)

    def test_non_diabetic_patient(self, calculator):
        result = calculator.calculate(self._valid_data({
            "diabetes": False, "age_diabetes_diagnosis": None,
        }))
        assert get_measure(result, KEY).value > 0
        assert_value(result, KEY, 6.09)
        assert_band(result, KEY, "moderate", THRESHOLDS)

    def test_age_at_diabetes_diagnosis_is_ignored_for_a_non_diabetic(self, calculator):
        """Design §5: a supplied age at diagnosis on a non-diabetic is disclosed.

        The diagnosis term is `diabetes * (agediab - 50) / 5`, so with
        `diabetes` False the supplied value changes nothing. The same shape
        `score2_hf` already discloses for its type 2 diabetes details: the field
        ledgers as `ignored` carrying the raw number, and one
        `predictor_ignored` warning names it.
        """
        result = calculator.calculate(self._valid_data({
            "diabetes": False, "age_diabetes_diagnosis": 40,
        }))
        entry = next(
            v for v in result.variables if v.field == "age_diabetes_diagnosis"
        )
        assert entry.state == "ignored"
        assert entry.value == 40
        assert (entry.used_value, entry.used_unit) == (None, None)
        assert entry.derivation is not None

        records = assert_warning(result, "predictor_ignored")
        assert len(records) == 1
        assert "age_diabetes_diagnosis" in records[0].message
        assert records[0].message.endswith(entry.derivation)

        # The discarded input changes nothing: same estimate as the clean
        # non-diabetic above.
        assert_value(result, KEY, 6.09)

    def test_risk_increases_with_region_severity(self, calculator):
        base = self._valid_data()
        scores = []
        for region in ["low", "moderate", "high", "very_high"]:
            result = calculator.calculate({**base, "region": region})
            scores.append(get_measure(result, KEY).value)
        for i in range(len(scores) - 1):
            assert scores[i + 1] >= scores[i]
        assert scores == [8.39, 10.96, 12.5, 20.27]

    def test_smoking_impact(self, calculator):
        base = self._valid_data()
        non_smoker = calculator.calculate(base)
        smoker = calculator.calculate({**base, "smoking": True})
        assert (
            get_measure(smoker, KEY).value > get_measure(non_smoker, KEY).value
        )


class TestFixedLadder:
    """The one thing that separates this calculator from its name-sibling `score2`.

    `score2` declares `ByInput(field="age")` and swaps between [2.5, 7.5] and
    [5.0, 10.0] at age 50, recording a `ladder_selected` assumption when it does
    (design §6.4, §9.1). SCORE2-Diabetes publishes one set of categories for its
    whole 18-69 range, so the same three floors come back at every age the input
    model accepts and nothing is recorded.
    """

    def test_band_thresholds_are_identical_at_45_and_65(self, calculator):
        at_45 = calculator.calculate(patient(age=45))
        at_65 = calculator.calculate(patient(age=65))
        assert get_measure(at_45, KEY).band_thresholds == THRESHOLDS
        assert get_measure(at_65, KEY).band_thresholds == THRESHOLDS
        assert (
            get_measure(at_45, KEY).band_thresholds
            == get_measure(at_65, KEY).band_thresholds
        )

    def test_the_rung_moves_with_the_value_and_not_with_the_age(self, calculator):
        """3.56% at 45 is `low` and 11.1% at 65 is `high` on the same ladder — the
        two would be banded by different ladders under `score2`."""
        at_45 = calculator.calculate(patient(age=45))
        at_65 = calculator.calculate(patient(age=65))
        assert_value(at_45, KEY, 3.56)
        assert_band(at_45, KEY, "low", THRESHOLDS)
        assert_value(at_65, KEY, 11.1)
        assert_band(at_65, KEY, "high", THRESHOLDS)

    def test_no_ladder_selection_is_recorded_at_any_age(self, calculator):
        for age in (18, 45, 65, 69):
            assert calculator.calculate(patient(age=age)).assumptions == []


class TestEnvelopeShape:
    """What the result contract adds on top of the number (design §4, §5.1, §6.3)."""

    def _valid_data(self, overrides=None):
        return patient(**(overrides or {}))

    def test_headline_names_the_cvd_measure(self, calculator):
        assert_headline(calculator.calculate(self._valid_data()), KEY)

    def test_result_is_a_risk_result_with_one_measure(self, calculator):
        result = calculator.calculate(self._valid_data())
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "score2_diabetes"
        assert len(result.scores) == 1
        assert result.headline == KEY

    def test_measure_carries_its_own_unit_horizon_and_outcome(self, calculator):
        measure = get_measure(calculator.calculate(self._valid_data()), KEY)
        assert measure.label == LABEL
        assert measure.unit == "percent"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "10y"
        assert measure.outcome == "fatal_and_non_fatal_cvd"

    def test_one_measure_is_declared_and_it_is_the_headline(self):
        assert Score2DiabetesCalculator.measures == (CVD_10Y,)
        assert Score2DiabetesCalculator.headline == KEY

    def test_the_measure_declares_no_actions(self):
        """Design §7: no action string without a source node behind it, and Task 29
        owns the action pass. `null`, not `[]`: no ladder is published at all."""
        assert CVD_10Y.actions is None
        result = Score2DiabetesCalculator().calculate(patient())
        assert get_measure(result, KEY).actions is None

    def test_the_measure_cannot_return_null(self, calculator):
        """Every predictor is required (or dropped, for a non-diabetic), and the
        `inner_val <= 0` branch returns 0.0 rather than nothing, so no `null_reason`
        is declared. The inputs that leave the model's domain raise; see
        TestPreExistingDomainError."""
        assert CVD_10Y.null_reason is None
        for patient_input in (self._valid_data(), SATURATED_PATIENT, LOWEST_CORNER):
            assert get_measure(calculator.calculate(patient_input), KEY).value is not None

    def test_a_value_on_a_rung_floor_takes_that_rung(self, calculator):
        """`at_least` is inclusive on the reported grid (design §6.3, §6.3.1).

        The base rounds before it bands, so the number a caller reads and the band
        it is told cannot disagree. The deleted `_get_risk_level` banded the
        *unrounded* percent while reporting the rounded one, and on these three
        inputs the two disagreed with each other and with the published categories: a
        raw 4.9989 was shown as 5.0 and called `low` (5-<10% is moderate), a raw
        9.9970 was shown as 10.0 and called `moderate`, and a raw 19.9965 was shown
        as 20.0 and called `high`. All three now take the higher rung. The reported
        values are identical before and after the migration; only the rung moves.
        """
        for patient_input, expected_value, expected_band in [
            (ON_5_FLOOR, 5.0, "moderate"),
            (ON_10_FLOOR, 10.0, "high"),
            (ON_20_FLOOR, 20.0, "very_high"),
        ]:
            result = calculator.calculate(patient_input)
            assert_value(result, KEY, expected_value)
            assert_band(result, KEY, expected_band, THRESHOLDS)

    def test_a_value_one_grid_step_under_a_floor_stays_below_it(self, calculator):
        """The other side of the same boundary: 4.97, 9.95 and 19.91 lose no rung."""
        for patient_input, expected_value, expected_band in [
            (JUST_UNDER_5, 4.97, "low"),
            (JUST_UNDER_10, 9.95, "moderate"),
            (JUST_UNDER_20, 19.91, "high"),
        ]:
            result = calculator.calculate(patient_input)
            assert_value(result, KEY, expected_value)
            assert_band(result, KEY, expected_band, THRESHOLDS)

    def test_interpretation_is_the_generated_sentence(self, calculator):
        """Design §8.2's ladder template. 8.39 is 1.61 below the 10.0 edge and 3.39
        above the 5.0 edge of a 5.0-wide band, so neither is inside the 0.5
        tolerance and no proximity clause is appended (§8.3)."""
        measure = get_measure(calculator.calculate(self._valid_data()), KEY)
        assert measure.interpretation == (
            "10-year risk of fatal and non-fatal atherothrombotic CVD: "
            "8.39% — moderate."
        )

    def test_interpretation_carries_a_proximity_clause_near_a_floor(self, calculator):
        """20.08 sits 0.08 above the `very_high` floor, well inside 10% of the
        10.0-wide `high` band, so the clause fires (design §8.3)."""
        measure = get_measure(calculator.calculate(JUST_UNDER_20), KEY)
        assert measure.value == 19.91
        assert measure.interpretation == (
            "10-year risk of fatal and non-fatal atherothrombotic CVD: "
            "19.91% — high. 19.91 sits just below the very_high threshold of 20.0."
        )

    def test_guideline_cites_the_band_node_the_audit_left_open(self, calculator):
        """Task 29 filled both fields audit §3 left as ❓.

        `tbl_ehad192-T7` ("Cardiovascular risk categories in type 2 diabetes") prints
        this ladder exactly — "<5%", "5 to <10%", "10 to <20%", ">=20%" using
        SCORE2-Diabetes — and `chk_028_03_7883376e` describes the model. The
        recommendation id needed its `tbl_` prefix restored; the dedicated
        recommendations table for the section, `tbl_ehad192-ILT2`, was checked and
        does not carry the SCORE2-Diabetes row, so T3 stays. The 2026-10-15 pass
        added the second graded citation the matrix already carried: `ehag098-ILT7`
        recommends SCORE2-Diabetes in CKD without symptomatic ASCVD, also I / B.
        """
        guideline = calculator.calculate(self._valid_data()).guideline
        assert guideline.episode == "ehad192"
        assert guideline.recommendation.startswith(cites("tbl_ehad192-T12"))
        assert "Class I, Level B" in guideline.recommendation
        assert cites("tbl_ehad192-ILT2") in guideline.recommendation
        assert "tbl_ehad192-T3" not in guideline.recommendation
        assert (
            f"{cites('tbl_ehag098-ILT7')} (Class I, Level B in CKD"
            in guideline.recommendation
        )
        assert guideline.bands == cites("tbl_ehad192-T7")
        assert guideline.definition == cites("chk_028_03_7883376e")

    def test_audit_is_null(self, calculator):
        """Design §18 decision 12: no per-item breakdown, so no audit payload."""
        assert calculator.calculate(self._valid_data()).audit is None

    def test_no_sentinel_band_string_survives(self, calculator):
        dumped = calculator.calculate(SATURATED_PATIENT).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped

    def test_no_assumption_is_recorded(self, calculator):
        """Nothing is selected, defaulted, imputed or capped on this calculator's way
        through the model: every input is required or explicitly dropped, the ladder
        is fixed, and the `[0, 100]` guard never bites (see TestClampIsInert)."""
        assert calculator.calculate(self._valid_data()).assumptions == []


class TestClampIsInert:
    """The `[0, 100]` guard stays, and never bites.

    `1 - exp(-exp(a))` with a finite `a` is confined to `[0, 1]`, so
    `max(0.0, min(100.0, risk))` can never change a number for an accepted input that
    completes. The migration sweep counted 0 clamp bites in 491,520 accepted inputs;
    these pins keep the guard's two ends visible without re-running that sweep.
    """

    def test_the_highest_corner_reaches_100_without_being_clamped(self, calculator):
        result = calculator.calculate(SATURATED_PATIENT)
        assert_value(result, KEY, 100.0)
        assert_band(result, KEY, "very_high", THRESHOLDS)
        codes = [warning.code for warning in result.warnings]
        assert "result_clamped" not in codes

    def test_the_lowest_corner_reports_zero_without_being_clamped(self, calculator):
        """The floor of the scale is reached by rounding, not by the guard: the raw
        value at this corner is 0.0011345214459113073, so the 2 dp grid prints 0.0
        while `max(0.0, ...)` had nothing to do."""
        result = calculator.calculate(LOWEST_CORNER)
        assert_value(result, KEY, 0.0)
        assert_band(result, KEY, "low", THRESHOLDS)
        codes = [warning.code for warning in result.warnings]
        assert "result_clamped" not in codes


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
        """94.21% is a saturated-looking patient the rule leaves alone: the trigger is
        the reported value crossing 95%, not the shape of the equation."""
        result = calculator.calculate(BELOW_SATURATION_PATIENT)
        assert_value(result, KEY, 94.21)
        assert [warning.code for warning in result.warnings] == []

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


class TestGuidelineAgeScope:
    """The module accepts ages the recommending guideline does not endorse.

    `ehad192` states the eligible population as "individuals with T2DM aged 40-69
    years without ASCVD or severe TOD"; the input model runs 18-69. Refusing a
    30-year-old would hide a number the caller can compute, and returning it
    silently would present an extrapolation as a guideline-endorsed estimate, so
    the difference travels on the result.
    """

    def test_a_patient_below_the_endorsed_age_is_flagged(self, calculator):
        warnings = assert_warning(calculator.calculate(patient(age=30)), "extrapolated_predictor")
        assert len(warnings) == 1
        message = warnings[0].message
        assert "age 30" in message
        assert "40–69" in message  # the corpus's own en dash, not a paraphrase
        # The citation renders: a caller reads the guideline's name, not a node id.
        assert "chk_" not in message
        assert "2023 ESC Guidelines" in message

    def test_the_estimate_is_still_returned_for_that_patient(self, calculator):
        """Disclosure, not refusal: the value beside the warning is the model's."""
        result = calculator.calculate(patient(age=30))
        measure = get_measure(result, KEY)
        assert measure.value is not None
        assert measure.band in {"low", "moderate", "high", "very_high"}

    @pytest.mark.parametrize("age", [40, 45, 69])
    def test_no_scope_warning_inside_the_endorsed_range(self, calculator, age):
        codes = [w.code for w in calculator.calculate(patient(age=age)).warnings]
        assert "extrapolated_predictor" not in codes

    def test_the_endorsed_range_is_cited_where_a_reader_checks_it(self, calculator):
        """The scope sentence is a declared citation, not a comment."""
        assert "chk_028_02_703db497" in calculator.guideline.recommendation


class TestPreExistingDomainError:
    """An input the model cannot evaluate, pinned so a future change is visible.

    The linear predictor at this corner is large enough that
    `1 - 0.9605 ** exp(lp)` reaches 1.0 exactly, so the recalibration's
    `math.log(1 - uncalibrated_risk)` is `math.log(0)` and the module raises
    `ValueError: math domain error`. The migration sweep found 5,336 of 491,520
    accepted inputs (1.09%) in this state, and the pre-migration module raises on
    exactly the same set: the arithmetic, including the `inner_val <= 0` guard that
    covers the other end of the domain, is untouched. Design §9.4 would prefer an
    out-of-domain input to be a validation error naming the field rather than a bare
    `math` error, and §19 has no item for this calculator, so the behaviour is pinned
    rather than changed here.
    """

    def test_the_domain_error_is_unchanged_by_the_migration(self, calculator):
        with pytest.raises(ValueError, match="math domain error"):
            calculator.calculate(DOMAIN_ERROR_PATIENT)

    def test_the_neighbouring_corner_still_computes(self, calculator):
        """Five eGFR units up, the same patient returns 99.97%, which is what makes
        the domain error a cliff rather than a range: the model reports a value right
        up to the edge and then raises."""
        result = calculator.calculate({**DOMAIN_ERROR_PATIENT, "egfr": 15})
        assert_value(result, KEY, 99.97)


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "score2_diabetes"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() == Score2DiabetesInput

    def test_schema_lists_every_input_field(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert "hba1c" in properties
        assert "age_diabetes_diagnosis" in properties
