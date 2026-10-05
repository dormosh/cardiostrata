"""Tests for the ESC/ERS three-strata baseline PAH risk calculator.

Thresholds are those of the 2022 ESC/ERS Guidelines for pulmonary hypertension,
Table 16 (corpus node `tbl_ehac237-T16`). Mean-score bands and the 1/2/3 point
methodology follow the Swedish PAH Registry (SPAHR) adaptation, as used by the
2022 ESC/ERS baseline risk calculator (pahriskcalculatoreu.com).
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.pah_risk_3strata import (
    MIN_GRADED_VARIABLES,
    PahRisk3StrataCalculator,
    PahRisk3StrataInput,
    PahRisk3StrataResult,
    PericardialEffusion,
    StratumGrade,
    VARIABLE_KEYS,
    _combine_sub_grades,
    _grade_bnp,
    _grade_cardiac_index,
    _grade_cath_svi,
    _grade_cmri_rvef,
    _grade_cmri_rvesvi,
    _grade_cmri_svi,
    _grade_nt_probnp,
    _grade_peak_vo2,
    _grade_peak_vo2_pct,
    _grade_pericardial_effusion,
    _grade_ra_area,
    _grade_rap,
    _grade_six_minute_walk,
    _grade_svo2,
    _grade_tapse_over_spap,
    _grade_ve_vco2_slope,
    _grade_who_fc,
    _round_half_up_2dp,
)


# ── Input validation tests ───────────────────────────────────────────────────

class TestPahRisk3StrataInput:
    """Tests for PahRisk3StrataInput validation."""

    def _valid_data(self, overrides=None):
        """Three graded key variables - the minimum viable input set."""
        data = {
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 600.0,
        }
        if overrides:
            data.update(overrides)
        return data

    def test_valid_input_minimum(self):
        """Three graded variables are accepted."""
        model = PahRisk3StrataInput.model_validate(self._valid_data())
        assert model.who_functional_class == 3
        assert model.six_minute_walk_distance_m == 380
        assert model.bnp_ng_l == 600.0

    def test_valid_input_all_variables(self):
        """All 10 Table 16 variables can be supplied at once."""
        data = self._valid_data({
            "signs_of_right_hf_grade": "intermediate",
            "progression_of_symptoms_grade": "intermediate",
            "syncope_grade": "low",
            "who_functional_class_grade": "intermediate",
            "peak_vo2_ml_kg_min": 12.0,
            "ve_vco2_slope": 40.0,
            "echo_ra_area_cm2": 22.0,
            "echo_tapse_over_spap_mm_mmhg": 0.25,
            "echo_pericardial_effusion": "none",
            "cmri_rvef_pct": 45.0,
            "cmri_svi_ml_m2": 33.0,
            "cmri_rvesvi_ml_m2": 48.0,
            "rap_mmhg": 10.0,
            "cardiac_index_l_min_m2": 2.2,
            "cath_svi_ml_m2": 34.0,
            "svo2_pct": 63.0,
        })
        model = PahRisk3StrataInput.model_validate(data)
        resolved = model.resolved_grades()
        assert all(resolved[key].effective is not None for key in VARIABLE_KEYS)

    def test_grade_normalization_case_insensitive(self):
        """Grades accept mixed case and surrounding whitespace."""
        model = PahRisk3StrataInput.model_validate(self._valid_data({
            "syncope_grade": "  HIGH  ",
            "progression_of_symptoms_grade": "Intermediate",
        }))
        assert model.syncope_grade == StratumGrade.HIGH
        assert model.progression_of_symptoms_grade == StratumGrade.INTERMEDIATE

    def test_grade_synonyms_and_point_values(self):
        """Grades accept 'low risk', 'int' and the numeric point values."""
        model = PahRisk3StrataInput.model_validate(self._valid_data({
            "syncope_grade": "low risk",
            "progression_of_symptoms_grade": "int",
            "signs_of_right_hf_grade": 3,
        }))
        assert model.syncope_grade == StratumGrade.LOW
        assert model.progression_of_symptoms_grade == StratumGrade.INTERMEDIATE
        assert model.signs_of_right_hf_grade == StratumGrade.HIGH

    def test_invalid_grade_raises(self):
        """An unrecognised grade string is rejected."""
        with pytest.raises(ValidationError, match="Invalid grade"):
            PahRisk3StrataInput.model_validate(self._valid_data({"syncope_grade": "sometimes"}))

    def test_pericardial_effusion_aliases(self):
        """Effusion accepts guideline wording ('moderate or large')."""
        model = PahRisk3StrataInput.model_validate(self._valid_data({
            "echo_pericardial_effusion": "moderate or large",
        }))
        assert model.echo_pericardial_effusion == PericardialEffusion.MODERATE_LARGE

    def test_invalid_pericardial_effusion_raises(self):
        """An unrecognised effusion value is rejected."""
        with pytest.raises(ValidationError, match="Invalid pericardial effusion"):
            PahRisk3StrataInput.model_validate(self._valid_data({
                "echo_pericardial_effusion": "trivial",
            }))

    def test_fewer_than_minimum_variables_raises(self):
        """Fewer than MIN_GRADED_VARIABLES graded variables is rejected."""
        with pytest.raises(ValidationError, match=f"At least {MIN_GRADED_VARIABLES}"):
            PahRisk3StrataInput.model_validate({
                "who_functional_class": 3,
                "bnp_ng_l": 600.0,
            })

    def test_minimum_error_lists_variables(self):
        """The minimum-variables error names the accepted variables."""
        with pytest.raises(ValidationError, match="haemodynamics"):
            PahRisk3StrataInput.model_validate({"who_functional_class": 3})

    def test_bnp_and_nt_probnp_mutual_exclusivity(self):
        """BNP and NT-proBNP cannot both be supplied (mirrors reveal2)."""
        with pytest.raises(ValidationError, match="Only one of bnp_ng_l"):
            PahRisk3StrataInput.model_validate({
                "who_functional_class": 3,
                "bnp_ng_l": 600.0,
                "nt_probnp_ng_l": 900.0,
            })

    def test_grade_measurement_conflict_raises(self):
        """A stated grade contradicting an unambiguous measurement is rejected."""
        with pytest.raises(ValidationError, match="conflicts with grade 'intermediate'"):
            PahRisk3StrataInput.model_validate({
                "who_functional_class": 3,
                "who_functional_class_grade": "low",
                "six_minute_walk_distance_m": 380,
                "bnp_ng_l": 600.0,
            })

    def test_six_minute_walk_distance_has_no_grade_override(self):
        """6MWD is graded strictly by its value; no override field exists."""
        assert "six_minute_walk_distance_grade" not in PahRisk3StrataInput.model_fields
        assert "six_minute_walk_distance_m" in PahRisk3StrataInput.model_fields

    def test_grade_measurement_agreement_allowed(self):
        """A stated grade that agrees with the measurement is accepted."""
        model = PahRisk3StrataInput.model_validate({
            "who_functional_class": 3,
            "who_functional_class_grade": "intermediate",
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 600.0,
        })
        assert model.resolved_grades()["who_functional_class"].effective == StratumGrade.INTERMEDIATE

    def test_who_functional_class_out_of_range(self):
        """WHO-FC must be 1-4."""
        with pytest.raises(ValidationError):
            PahRisk3StrataInput.model_validate(self._valid_data({"who_functional_class": 5}))

    def test_six_minute_walk_distance_out_of_range(self):
        """6MWD must be within 0-1000 m."""
        with pytest.raises(ValidationError):
            PahRisk3StrataInput.model_validate(self._valid_data({"six_minute_walk_distance_m": 1500}))

    def test_negative_rap_raises(self):
        """Right atrial pressure cannot be negative."""
        with pytest.raises(ValidationError):
            PahRisk3StrataInput.model_validate(self._valid_data({"rap_mmhg": -3.0}))

    def test_svo2_out_of_range_raises(self):
        """SvO2 above 100% is rejected."""
        with pytest.raises(ValidationError):
            PahRisk3StrataInput.model_validate(self._valid_data({"svo2_pct": 120.0}))


# ── Calculator metadata tests ────────────────────────────────────────────────

class TestCalculatorMetadata:
    """Tests for calculator identity and schema exposure."""

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    def test_calculator_name(self, calculator):
        assert calculator.name == "pah_risk_3strata"

    def test_calculator_description_mentions_bands_and_mortality(self, calculator):
        desc = calculator.description
        assert "1.0 to <1.5" in desc
        assert "5-20%" in desc
        assert "1-year mortality" in desc
        assert "At least 3 variables" in desc

    def test_score_unit_is_points(self, calculator):
        assert calculator.score_unit == "points"

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is PahRisk3StrataInput

    def test_get_input_schema_shape(self, calculator):
        schema = calculator.get_input_schema()
        assert schema["type"] == "object"
        props = schema["properties"]
        assert props["six_minute_walk_distance_m"]["description"]
        # Nothing is required: the model accepts any subset of >=3 variables.
        assert "required" not in schema or schema["required"] == []


# ── Single-measurement boundary tests (Table 16 cut-offs) ────────────────────

class TestSingleMeasurementGrading:
    """Boundary tests for every measurable Table 16 sub-criterion.

    Convention: where the guideline writes ">X" for low and "X-Y" for
    intermediate, the boundary value belongs to intermediate.
    """

    @pytest.mark.parametrize("value,expected", [
        (441, StratumGrade.LOW),
        (440, StratumGrade.INTERMEDIATE),
        (165, StratumGrade.INTERMEDIATE),
        (164, StratumGrade.HIGH),
    ])
    def test_six_minute_walk(self, value, expected):
        assert _grade_six_minute_walk(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (49, StratumGrade.LOW),
        (50, StratumGrade.INTERMEDIATE),
        (800, StratumGrade.INTERMEDIATE),
        (801, StratumGrade.HIGH),
    ])
    def test_bnp(self, value, expected):
        assert _grade_bnp(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (299, StratumGrade.LOW),
        (300, StratumGrade.INTERMEDIATE),
        (1100, StratumGrade.INTERMEDIATE),
        (1101, StratumGrade.HIGH),
    ])
    def test_nt_probnp(self, value, expected):
        assert _grade_nt_probnp(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (1, StratumGrade.LOW),
        (2, StratumGrade.LOW),
        (3, StratumGrade.INTERMEDIATE),
        (4, StratumGrade.HIGH),
    ])
    def test_who_functional_class(self, value, expected):
        assert _grade_who_fc(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (15.1, StratumGrade.LOW),
        (15, StratumGrade.INTERMEDIATE),
        (11, StratumGrade.INTERMEDIATE),
        (10.9, StratumGrade.HIGH),
    ])
    def test_peak_vo2(self, value, expected):
        assert _grade_peak_vo2(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (66, StratumGrade.LOW),
        (65, StratumGrade.INTERMEDIATE),
        (35, StratumGrade.INTERMEDIATE),
        (34, StratumGrade.HIGH),
    ])
    def test_peak_vo2_percent_predicted(self, value, expected):
        assert _grade_peak_vo2_pct(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (35, StratumGrade.LOW),
        (36, StratumGrade.INTERMEDIATE),
        (44, StratumGrade.INTERMEDIATE),
        (45, StratumGrade.HIGH),
    ])
    def test_ve_vco2_slope(self, value, expected):
        assert _grade_ve_vco2_slope(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (17, StratumGrade.LOW),
        (18, StratumGrade.INTERMEDIATE),
        (26, StratumGrade.INTERMEDIATE),
        (27, StratumGrade.HIGH),
    ])
    def test_ra_area(self, value, expected):
        assert _grade_ra_area(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (0.33, StratumGrade.LOW),
        (0.32, StratumGrade.INTERMEDIATE),
        (0.19, StratumGrade.INTERMEDIATE),
        (0.18, StratumGrade.HIGH),
    ])
    def test_tapse_over_spap(self, value, expected):
        assert _grade_tapse_over_spap(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (PericardialEffusion.NONE, StratumGrade.LOW),
        (PericardialEffusion.MINIMAL, StratumGrade.INTERMEDIATE),
        (PericardialEffusion.MODERATE_LARGE, StratumGrade.HIGH),
    ])
    def test_pericardial_effusion(self, value, expected):
        assert _grade_pericardial_effusion(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (55, StratumGrade.LOW),
        (54, StratumGrade.INTERMEDIATE),
        (37, StratumGrade.INTERMEDIATE),
        (36, StratumGrade.HIGH),
    ])
    def test_cmri_rvef(self, value, expected):
        assert _grade_cmri_rvef(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (41, StratumGrade.LOW),
        (40, StratumGrade.INTERMEDIATE),
        (26, StratumGrade.INTERMEDIATE),
        (25, StratumGrade.HIGH),
    ])
    def test_cmri_svi(self, value, expected):
        assert _grade_cmri_svi(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (41, StratumGrade.LOW),
        (42, StratumGrade.INTERMEDIATE),
        (54, StratumGrade.INTERMEDIATE),
        (55, StratumGrade.HIGH),
    ])
    def test_cmri_rvesvi(self, value, expected):
        assert _grade_cmri_rvesvi(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (7, StratumGrade.LOW),
        (8, StratumGrade.INTERMEDIATE),
        (14, StratumGrade.INTERMEDIATE),
        (15, StratumGrade.HIGH),
    ])
    def test_rap(self, value, expected):
        assert _grade_rap(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (2.5, StratumGrade.LOW),
        (2.45, StratumGrade.INTERMEDIATE),  # documented gap: treated as intermediate
        (2.0, StratumGrade.INTERMEDIATE),
        (1.9, StratumGrade.HIGH),
    ])
    def test_cardiac_index(self, value, expected):
        assert _grade_cardiac_index(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (39, StratumGrade.LOW),
        (38, StratumGrade.INTERMEDIATE),
        (31, StratumGrade.INTERMEDIATE),
        (30, StratumGrade.HIGH),
    ])
    def test_cath_svi(self, value, expected):
        assert _grade_cath_svi(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (66, StratumGrade.LOW),
        (65, StratumGrade.INTERMEDIATE),
        (60, StratumGrade.INTERMEDIATE),
        (59, StratumGrade.HIGH),
    ])
    def test_svo2(self, value, expected):
        assert _grade_svo2(value) == expected

    def test_cmri_svi_and_cath_svi_use_different_cut_offs(self):
        """SVI appears twice in Table 16 with different cut-offs."""
        assert _grade_cmri_svi(35) == StratumGrade.INTERMEDIATE
        assert _grade_cath_svi(35) == StratumGrade.INTERMEDIATE
        assert _grade_cmri_svi(39) == StratumGrade.INTERMEDIATE  # >40 is low for cMRI
        assert _grade_cath_svi(39) == StratumGrade.LOW           # >38 is low for cath


# ── Composite row tests ──────────────────────────────────────────────────────

class TestCompositeAgreement:
    """Composite rows combine sub-criteria by mean, rounded half-up."""

    def test_all_sub_criteria_agree(self):
        subs = {"a": StratumGrade.HIGH, "b": StratumGrade.HIGH, "c": StratumGrade.HIGH}
        assert _combine_sub_grades(subs) == StratumGrade.HIGH

    def test_mean_of_three_disagreeing_sub_criteria(self):
        """high(3) + intermediate(2) + low(1) -> mean 2 -> intermediate."""
        subs = {"a": StratumGrade.HIGH, "b": StratumGrade.INTERMEDIATE, "c": StratumGrade.LOW}
        assert _combine_sub_grades(subs) == StratumGrade.INTERMEDIATE

    def test_single_outlier_lifts_row_by_one_stratum(self):
        """One high sub-criterion among two lows -> mean 1.67 -> intermediate, not high."""
        subs = {"a": StratumGrade.HIGH, "b": StratumGrade.LOW, "c": StratumGrade.LOW}
        assert _combine_sub_grades(subs) == StratumGrade.INTERMEDIATE

    def test_ties_round_half_up_to_worse_grade(self):
        """high(3) + intermediate(2) -> mean 2.5 -> high."""
        subs = {"a": StratumGrade.HIGH, "b": StratumGrade.INTERMEDIATE}
        assert _combine_sub_grades(subs) == StratumGrade.HIGH

    def test_no_sub_criteria_returns_none(self):
        assert _combine_sub_grades({}) is None

    def test_partial_composite_uses_available_sub_criteria(self):
        """A composite row with one sub-criterion grades from that sub-criterion."""
        calc = PahRisk3StrataCalculator()
        result = calc.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "rap_mmhg": 16,
        })
        assert result.variable_grades["haemodynamics"] == 3

    def test_clinician_grade_overrides_composite_derivation(self):
        """An explicit composite row grade replaces the derived mean, with a note."""
        calc = PahRisk3StrataCalculator()
        result = calc.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "echo_ra_area_cm2": 30,
            "echo_tapse_over_spap_mm_mmhg": 0.30,
            "echo_pericardial_effusion": "none",
            "echocardiography_grade": "high",
        })
        assert result.variable_grades["echocardiography"] == 3
        assert any("overrides the grade" in w for w in result.warnings)

    def test_composite_override_does_not_raise(self):
        """Overriding a composite row is allowed: its derived grade is a convention."""
        calc = PahRisk3StrataCalculator()
        result = calc.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "rap_mmhg": 16,
            "haemodynamics_grade": "low",
        })
        assert result.variable_grades["haemodynamics"] == 1

    def test_composite_disagreement_produces_warning(self):
        """Disagreeing sub-criteria are reported, not hidden."""
        calc = PahRisk3StrataCalculator()
        result = calc.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "echo_ra_area_cm2": 30,
            "echo_tapse_over_spap_mm_mmhg": 0.30,
            "echo_pericardial_effusion": "none",
        })
        assert any("sub-criteria disagreed" in w and "echocardiography" in w for w in result.warnings)

    def test_composite_agreement_produces_no_warning(self):
        """Agreeing sub-criteria are silent."""
        calc = PahRisk3StrataCalculator()
        result = calc.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "rap_mmhg": 10,
            "cardiac_index_l_min_m2": 2.2,
        })
        assert not any("disagreed" in w for w in result.warnings)


class TestCpetPeakVo2SingleCriterion:
    """Peak VO2 is one Table 16 criterion written two ways, not two measurements."""

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    def test_absolute_peak_vo2_preferred_over_percent_predicted(self, calculator):
        """Both supplied: the absolute value decides the peak VO2 criterion."""
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "peak_vo2_ml_kg_min": 16,          # low
            "peak_vo2_pct_predicted": 30,      # high - must not be averaged in
            "ve_vco2_slope": 30,               # low
        })
        assert result.variable_grades["cpet"] == 1
        assert any("peak_vo2_pct_predicted was ignored" in w for w in result.warnings)

    def test_percent_predicted_used_when_absolute_absent(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "peak_vo2_pct_predicted": 30,
            "ve_vco2_slope": 30,
        })
        assert result.variable_grades["cpet"] == 2  # high + low -> mean 2

    def test_peak_vo2_not_double_weighted_against_slope(self, calculator):
        """CPET averages peak VO2 and the slope only - two criteria, not three."""
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "peak_vo2_ml_kg_min": 16,          # low
            "peak_vo2_pct_predicted": 30,      # ignored
            "ve_vco2_slope": 45,               # high
        })
        # low + high -> mean 2.0; had percent predicted counted too it would still
        # be 2.0, so the discriminating case is the one above.
        assert result.variable_grades["cpet"] == 2

    def test_concordant_peak_vo2_values_produce_no_warning(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "peak_vo2_ml_kg_min": 16,
            "peak_vo2_pct_predicted": 70,
            "ve_vco2_slope": 30,
        })
        assert result.variable_grades["cpet"] == 1
        assert not any("peak_vo2_pct_predicted was ignored" in w for w in result.warnings)


# ── Aggregation and band tests ───────────────────────────────────────────────

class TestAggregationAndBands:
    """Mean score, band assignment and result extras."""

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    def test_three_key_variables_all_intermediate(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 600,
        })
        assert result.total_points == 6
        assert result.variables_used == 3
        assert result.score == 2.0
        assert result.risk_level == "intermediate"
        assert result.estimated_one_year_mortality_pct == "5-20"

    def test_all_low_three_variables(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 1,
            "six_minute_walk_distance_m": 500,
            "nt_probnp_ng_l": 200,
        })
        assert result.score == 1.0
        assert result.risk_level == "low"
        assert result.estimated_one_year_mortality_pct == "<5"

    def test_all_high_three_variables(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 4,
            "six_minute_walk_distance_m": 100,
            "bnp_ng_l": 1200,
        })
        assert result.score == 3.0
        assert result.risk_level == "high"
        assert result.estimated_one_year_mortality_pct == ">20"

    def test_mean_1_33_is_low(self, calculator):
        result = calculator.calculate({
            "signs_of_right_hf_grade": "low",
            "syncope_grade": "low",
            "progression_of_symptoms_grade": "intermediate",
        })
        assert result.total_points == 4
        assert result.score == 1.33
        assert result.risk_level == "low"

    def test_mean_1_67_is_intermediate(self, calculator):
        result = calculator.calculate({
            "signs_of_right_hf_grade": "low",
            "syncope_grade": "intermediate",
            "progression_of_symptoms_grade": "intermediate",
        })
        assert result.score == 1.67
        assert result.risk_level == "intermediate"

    def test_mean_2_33_is_intermediate(self, calculator):
        result = calculator.calculate({
            "signs_of_right_hf_grade": "intermediate",
            "syncope_grade": "intermediate",
            "progression_of_symptoms_grade": "high",
        })
        assert result.score == 2.33
        assert result.risk_level == "intermediate"

    def test_mean_2_67_is_high(self, calculator):
        result = calculator.calculate({
            "signs_of_right_hf_grade": "intermediate",
            "syncope_grade": "high",
            "progression_of_symptoms_grade": "high",
        })
        assert result.score == 2.67
        assert result.risk_level == "high"

    def test_mean_1_25_is_low(self, calculator):
        """5 points over 4 variables stays below the 1.5 band edge."""
        result = calculator.calculate({
            "signs_of_right_hf_grade": "low",
            "syncope_grade": "low",
            "progression_of_symptoms_grade": "intermediate",
            "who_functional_class": 1,
        })
        assert result.total_points == 5
        assert result.variables_used == 4
        assert result.score == 1.25
        assert result.risk_level == "low"

    def test_exact_mean_1_5_from_six_variables(self, calculator):
        """9 points over 6 variables = 1.5 exactly -> intermediate."""
        result = calculator.calculate({
            "signs_of_right_hf_grade": "intermediate",
            "syncope_grade": "intermediate",
            "progression_of_symptoms_grade": "low",
            "who_functional_class": 1,
            "six_minute_walk_distance_m": 500,
            "bnp_ng_l": 60,
        })
        assert result.total_points == 9
        assert result.variables_used == 6
        assert result.score == 1.5
        assert result.risk_level == "intermediate"

    def test_exact_mean_2_5_is_high(self, calculator):
        """15 points over 6 variables = 2.5 exactly -> high."""
        result = calculator.calculate({
            "signs_of_right_hf_grade": "high",
            "syncope_grade": "high",
            "progression_of_symptoms_grade": "high",
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "bnp_ng_l": 60,
        })
        assert result.total_points == 15
        assert result.score == 2.5
        assert result.risk_level == "high"

    def test_all_ten_variables_graded(self, calculator):
        result = calculator.calculate({
            "signs_of_right_hf_grade": "intermediate",
            "progression_of_symptoms_grade": "intermediate",
            "syncope_grade": "low",
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 320,
            "peak_vo2_ml_kg_min": 12,
            "ve_vco2_slope": 40,
            "nt_probnp_ng_l": 800,
            "echo_ra_area_cm2": 22,
            "echo_tapse_over_spap_mm_mmhg": 0.25,
            "echo_pericardial_effusion": "minimal",
            "cmri_rvef_pct": 45,
            "cmri_svi_ml_m2": 33,
            "cmri_rvesvi_ml_m2": 48,
            "rap_mmhg": 10,
            "cardiac_index_l_min_m2": 2.2,
            "cath_svi_ml_m2": 34,
            "svo2_pct": 63,
        })
        assert result.variables_used == 10
        assert result.total_points == 19
        assert result.score == 1.9
        assert result.risk_level == "intermediate"

    def test_variable_grades_keys_are_canonical(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 600,
        })
        assert set(result.variable_grades) == {
            "who_functional_class", "six_minute_walk_distance", "biomarkers"
        }

    def test_result_is_calculator_result_subclass(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 600,
        })
        assert isinstance(result, PahRisk3StrataResult)
        dumped = result.model_dump()
        assert dumped["score_type"] == "points"
        assert dumped["variables_used"] == 3

    def test_rounding_is_half_up_two_decimals(self, calculator):
        """9/8 = 1.125 -> 1.13 (half-up, not banker's rounding)."""
        assert _round_half_up_2dp(9, 8) == 1.13
        assert _round_half_up_2dp(2, 3) == 0.67

    def test_missing_key_variable_warning(self, calculator):
        """Missing WHO-FC / 6MWD / biomarker is flagged, not fatal."""
        result = calculator.calculate({
            "signs_of_right_hf_grade": "low",
            "syncope_grade": "low",
            "progression_of_symptoms_grade": "low",
        })
        assert any("strongest prognostic predictors" in w for w in result.warnings)
        assert result.risk_level == "low"

    def test_cardiac_index_gap_warning(self, calculator):
        """CI between 2.4 and 2.5 is flagged and treated as intermediate."""
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "cardiac_index_l_min_m2": 2.45,
        })
        assert any("gap between the guideline" in w for w in result.warnings)
        assert result.variable_grades["haemodynamics"] == 2


# ── Sub-stratum tests ────────────────────────────────────────────────────────

class TestIntermediateSubstratum:
    """SPAHR modified-mean sub-stratification of the intermediate band."""

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    def test_intermediate_low_1_5_to_1_99(self, calculator):
        """7 points over 4 variables = 1.75 -> low-intermediate (SPAHR 1.5-1.99)."""
        result = calculator.calculate({
            "signs_of_right_hf_grade": "low",
            "syncope_grade": "intermediate",
            "progression_of_symptoms_grade": "intermediate",
            "who_functional_class": 3,
        })
        assert result.score == 1.75
        assert result.risk_level == "intermediate"
        assert result.intermediate_substratum == "intermediate_low"

    def test_intermediate_high_2_0_to_2_49(self, calculator):
        """8 points over 4 variables = 2.0 -> high-intermediate (SPAHR 2.0-2.49)."""
        result = calculator.calculate({
            "signs_of_right_hf_grade": "intermediate",
            "syncope_grade": "intermediate",
            "progression_of_symptoms_grade": "intermediate",
            "who_functional_class": 3,
        })
        assert result.score == 2.0
        assert result.risk_level == "intermediate"
        assert result.intermediate_substratum == "intermediate_high"

    def test_low_risk_has_no_substratum(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 1,
            "six_minute_walk_distance_m": 500,
            "bnp_ng_l": 20,
        })
        assert result.intermediate_substratum is None

    def test_high_risk_has_no_substratum(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 4,
            "six_minute_walk_distance_m": 100,
            "bnp_ng_l": 1200,
        })
        assert result.intermediate_substratum is None


# ── Risk level classification tests ──────────────────────────────────────────

class TestGetRiskLevel:
    """Tests for risk level classification from a mean score."""

    @pytest.fixture
    def calc(self):
        return PahRisk3StrataCalculator()

    def test_low_at_1_0(self, calc):
        assert calc._get_risk_level(1.0) == "low"

    def test_low_just_below_1_5(self, calc):
        assert calc._get_risk_level(1.49) == "low"

    def test_intermediate_at_1_5(self, calc):
        assert calc._get_risk_level(1.5) == "intermediate"

    def test_intermediate_just_below_2_5(self, calc):
        assert calc._get_risk_level(2.49) == "intermediate"

    def test_high_at_2_5(self, calc):
        assert calc._get_risk_level(2.5) == "high"

    def test_high_at_3_0(self, calc):
        assert calc._get_risk_level(3.0) == "high"

    def test_exact_and_rounded_classification_agree(self, calc):
        """For every reachable mean of 3-10 integer grades, both paths agree."""
        for n in range(3, 11):
            for total in range(n, 3 * n + 1):
                exact = PahRisk3StrataCalculator._risk_level_from_mean(total, n)
                rounded = calc._get_risk_level(_round_half_up_2dp(total, n))
                assert exact == rounded, (total, n, exact, rounded)


# ── Parity with the reference ESC/ERS baseline calculator ────────────────────

class TestReferenceParity:
    """Cases checked against pahriskcalculatoreu.com (2022 ESC/ERS baseline calculator).

    Each case lists the button sequence used on the reference tool; the tool
    displays the mean to 1 decimal place, so the stratum is the comparison point.
    """

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    @pytest.mark.parametrize("params,expected_score,expected_level", [
        # WHO-FC III (2) + 6MWD 165-440 (2) + BNP 50-800 (2) -> 2.0
        ({"who_functional_class": 3, "six_minute_walk_distance_m": 380, "bnp_ng_l": 600}, 2.0, "intermediate"),
        # WHO-FC I (1) + 6MWD >440 (1) + NT-proBNP <300 (1) -> 1.0
        ({"who_functional_class": 1, "six_minute_walk_distance_m": 500, "nt_probnp_ng_l": 200}, 1.0, "low"),
        # WHO-FC IV (3) + 6MWD <165 (3) + BNP >800 (3) -> 3.0
        ({"who_functional_class": 4, "six_minute_walk_distance_m": 120, "bnp_ng_l": 1000}, 3.0, "high"),
        # Signs absent-low (1) + progression none (1) + syncope none (1) + WHO II (1) + 6MWD >440 (1) -> 1.0
        ({"signs_of_right_hf_grade": "low", "progression_of_symptoms_grade": "low",
          "syncope_grade": "low", "who_functional_class": 2,
          "six_minute_walk_distance_m": 450}, 1.0, "low"),
        # Signs present (3) + progression rapid (3) + syncope none (1) + WHO II (1) + 6MWD >440 (1) -> 1.8
        ({"signs_of_right_hf_grade": "high", "progression_of_symptoms_grade": "high",
          "syncope_grade": "low", "who_functional_class": 2,
          "six_minute_walk_distance_m": 450}, 1.8, "intermediate"),
        # Echo row all intermediate (2) + WHO III (2) + 6MWD 165-440 (2) -> 2.0
        ({"who_functional_class": 3, "six_minute_walk_distance_m": 300,
          "echo_ra_area_cm2": 22, "echo_tapse_over_spap_mm_mmhg": 0.25,
          "echo_pericardial_effusion": "minimal"}, 2.0, "intermediate"),
    ])
    def test_parity_cases(self, calculator, params, expected_score, expected_level):
        result = calculator.calculate(params)
        assert result.score == expected_score
        assert result.risk_level == expected_level
