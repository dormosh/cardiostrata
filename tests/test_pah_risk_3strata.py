"""Tests for the ESC/ERS three-strata baseline PAH risk calculator.

Thresholds are those of the 2022 ESC/ERS Guidelines for pulmonary hypertension,
Table 16 (corpus node `tbl_ehac237-T16`). Mean-score bands and the 1/2/3 point
methodology follow the Swedish PAH Registry (SPAHR) adaptation, as used by the
2022 ESC/ERS baseline risk calculator (pahriskcalculatoreu.com).

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the mean, the total, the variable count, the per-variable grades,
the sub-stratum and the mortality range are the same values, reached through
`assert_value` / `assert_band` and the audit payload instead of result-model
fields. The mortality range stays a string because Table 16 prints a range per
stratum, not a number; the `estimated_1y_mortality_pct` measure is null and says
so (design §5.4).
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.pah_risk_3strata import (
    ESTIMATED_1Y_MORTALITY_PCT,
    MEAN_STRATUM_GRADE,
    MIN_GRADED_VARIABLES,
    PahRisk3StrataAudit,
    PahRisk3StrataCalculator,
    PahRisk3StrataInput,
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
    _mean_lt,
    _round_half_up_2dp,
)
from cardioriskmcp.core.envelope import RiskResult, Variable
from cardioriskmcp.core.resolution import resolve_band
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)

# The two measure keys this calculator declares (design §13).
MEAN_KEY = "mean_stratum_grade"
MORTALITY_KEY = "estimated_1y_mortality_pct"

# Table 16's mean-score bands, stated on this measure's 2 dp grid (design §6.3):
# 1.0 to <1.5 low, 1.5 to <2.5 intermediate, 2.5 to 3.0 high.
MEAN_THRESHOLDS = [1.5, 2.5]

# The reason the mortality measure states when it returns no value. Spelled here
# rather than read from the declaration, so the prose a caller is handed is under
# test and not merely echoed.
_MORTALITY_NULL_REASON = (
    "the 2022 ESC/ERS three-strata table publishes an observed 1-year "
    "mortality range per stratum, not a point estimate"
)


def published_stratum(total: int, n: int) -> str:
    """The SPAHR-adapted bands, applied to the exact mean.

    The oracle the declaration is checked against, using the module's exact
    integer comparison so no float rounding can hide a boundary. It is written
    from the SPAHR-adapted prose (1.0 to <1.5 / 1.5 to <2.5 / 2.5 to 3.0), not
    imported from the calculator: the deleted `_risk_level_from_mean` used to hold
    this in the module, and design §6.2 keeps band logic out of it. Table 16 itself
    prints no composite floors — see
    `TestMeasureDeclarations::test_the_composite_ladder_is_attributed_to_spahr`.
    """
    if _mean_lt(total, n, 3, 2):
        return "low"
    if _mean_lt(total, n, 5, 2):
        return "intermediate"
    return "high"


def ledger_entry(result: RiskResult, field: str) -> Variable:
    """The ledger entry for `field`, or a failure listing the fields it has."""
    for variable in result.variables:
        if variable.field == field:
            return variable
    raise AssertionError(
        f"'{result.calculator_id}' has no ledger entry for '{field}'. "
        f"variables[] fields: {', '.join(v.field for v in result.variables)}"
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
        assert result.audit.variable_grades["haemodynamics"] == 3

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
        assert result.audit.variable_grades["echocardiography"] == 3
        records = assert_warning(result, "clinician_override")
        assert any("overrides the grade" in w.message for w in records)

    def test_composite_override_does_not_raise(self):
        """Overriding a composite row is allowed: its derived grade is a convention."""
        calc = PahRisk3StrataCalculator()
        result = calc.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "rap_mmhg": 16,
            "haemodynamics_grade": "low",
        })
        assert result.audit.variable_grades["haemodynamics"] == 1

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
        records = assert_warning(result, "sub_criteria_disagreed")
        assert any("echocardiography" in w.message for w in records)

    def test_composite_agreement_produces_no_warning(self):
        """Agreeing sub-criteria are silent."""
        calc = PahRisk3StrataCalculator()
        result = calc.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "rap_mmhg": 10,
            "cardiac_index_l_min_m2": 2.2,
        })
        assert not [w for w in result.warnings if w.code == "sub_criteria_disagreed"]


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
        assert result.audit.variable_grades["cpet"] == 1
        records = assert_warning(result, "predictor_ignored")
        assert any("peak_vo2_pct_predicted was ignored" in w.message for w in records)

    def test_percent_predicted_used_when_absolute_absent(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "peak_vo2_pct_predicted": 30,
            "ve_vco2_slope": 30,
        })
        assert result.audit.variable_grades["cpet"] == 2  # high + low -> mean 2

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
        assert result.audit.variable_grades["cpet"] == 2

    def test_concordant_peak_vo2_values_are_still_disclosed_as_ignored(self, calculator):
        """A superseded input is disclosed whether or not the two grades agree.

        Before the ledger, the note — and with it the `predictor_ignored` warning —
        fired only when the absolute and percent-predicted grades differed. Design §5
        makes the `IgnoredField` entry the source, so a discarded input is disclosed
        whenever `peak_vo2_ml_kg_min` supersedes it, and the ledger carries the
        discarded number.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "peak_vo2_ml_kg_min": 16,
            "peak_vo2_pct_predicted": 70,
            "ve_vco2_slope": 30,
        })
        assert result.audit.variable_grades["cpet"] == 1

        records = assert_warning(result, "predictor_ignored")
        assert len(records) == 1
        assert "peak_vo2_pct_predicted was ignored" in records[0].message
        assert "absolute -> 'low', percent predicted -> 'low'" in records[0].message

        entry = ledger_entry(result, "peak_vo2_pct_predicted")
        assert entry.state == "ignored"
        assert entry.value == 70
        assert (entry.used_value, entry.used_unit) == (None, None)
        assert entry.derivation is not None
        assert records[0].message.endswith(entry.derivation)


class TestCompositeGradeOverrideDisclosure:
    """Design §5: a composite row's `*_grade` override discards its measurements.

    `_VariableGrades.effective` lets a supplied row grade win, so on an
    overridden row the measurements are graded for the disagreement check and
    then change nothing. Each supplied measurement must ledger as `ignored`
    and be named by exactly one `predictor_ignored` warning; the row's fields
    share one reason, so design §6.6's grouping names them in one sentence.
    """

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    def test_echo_row_override_discloses_its_measurements(self, calculator):
        """The echocardiography override ledges its three discarded measurements.

        Same input as `test_clinician_grade_overrides_composite_derivation`: the
        override wins (3 points), and the three supplied echo measurements are
        disclosed as ignored under one shared reason.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "echo_ra_area_cm2": 30,
            "echo_tapse_over_spap_mm_mmhg": 0.30,
            "echo_pericardial_effusion": "none",
            "echocardiography_grade": "high",
        })
        assert result.audit.variable_grades["echocardiography"] == 3

        records = assert_warning(result, "predictor_ignored")
        assert len(records) == 1
        for field in (
            "echo_ra_area_cm2",
            "echo_tapse_over_spap_mm_mmhg",
            "echo_pericardial_effusion",
        ):
            assert field in records[0].message
            entry = ledger_entry(result, field)
            assert entry.state == "ignored"
            assert (entry.used_value, entry.used_unit) == (None, None)
            assert entry.derivation is not None
            assert records[0].message.endswith(entry.derivation)
        assert ledger_entry(result, "echo_ra_area_cm2").value == 30

    def test_cpet_row_override_names_peak_vo2_pct_predicted_once(self, calculator):
        """A whole-row CPET override silences the peak-VO2 precedence note.

        With `cpet_grade` supplied, `peak_vo2_pct_predicted` is discarded by the
        row override, so the precedence note (which names the same field) must
        go silent: the base emits one warning, and the field is named exactly
        once.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "peak_vo2_ml_kg_min": 16,
            "peak_vo2_pct_predicted": 30,
            "ve_vco2_slope": 30,
            "cpet_grade": "high",
        })
        assert result.audit.variable_grades["cpet"] == 3

        records = assert_warning(result, "predictor_ignored")
        assert len(records) == 1
        assert records[0].message.count("peak_vo2_pct_predicted") == 1
        assert "peak VO2 is a single Table 16 criterion" not in records[0].message
        for field in (
            "peak_vo2_ml_kg_min",
            "peak_vo2_pct_predicted",
            "ve_vco2_slope",
        ):
            assert field in records[0].message
            assert ledger_entry(result, field).state == "ignored"

    def test_haemodynamics_and_cmri_overrides_share_one_warning_per_row(
        self, calculator
    ):
        """Two overridden rows produce two warnings, one per distinct reason."""
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "rap_mmhg": 10,
            "cardiac_index_l_min_m2": 2.2,
            "cath_svi_ml_m2": 34,
            "svo2_pct": 63,
            "haemodynamics_grade": "high",
            "cmri_rvef_pct": 45,
            "cmri_svi_ml_m2": 33,
            "cmri_rvesvi_ml_m2": 48,
            "cmri_grade": "high",
        })
        records = assert_warning(result, "predictor_ignored")
        assert len(records) == 2
        haemo = [w for w in records if "rap_mmhg" in w.message]
        assert len(haemo) == 1
        for field in (
            "rap_mmhg",
            "cardiac_index_l_min_m2",
            "cath_svi_ml_m2",
            "svo2_pct",
            "cmri_rvef_pct",
            "cmri_svi_ml_m2",
            "cmri_rvesvi_ml_m2",
        ):
            assert ledger_entry(result, field).state == "ignored"

    def test_concordant_override_still_discloses_its_measurements(self, calculator):
        """An override that agrees with the derived grade still discards them.

        `rap_mmhg`=16 derives `high`; the stated `high` agrees, so no
        `clinician_override` warning fires — but the measurement decided
        nothing on this branch, so it is an ignored input all the same.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "rap_mmhg": 16,
            "haemodynamics_grade": "high",
        })
        assert result.audit.variable_grades["haemodynamics"] == 3
        assert not [w for w in result.warnings if w.code == "clinician_override"]
        records = assert_warning(result, "predictor_ignored")
        assert len(records) == 1
        assert "rap_mmhg" in records[0].message
        assert ledger_entry(result, "rap_mmhg").state == "ignored"

    def test_haemodynamics_override_silences_the_cardiac_index_gap_note(self, calculator):
        """A gap note on a discarded measurement contradicts the ledger row.

        `haemodynamics` is `strict=False`, so a supplied `haemodynamics_grade` wins
        the row and `cardiac_index_l_min_m2` is ledged `ignored` with a null
        `used_value`. The 2.4-2.5 gap note claims the value was "treated as
        intermediate", a clinical fact the same response denies, so the note must
        go silent whenever the row is overridden.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "haemodynamics_grade": "high",
            "cardiac_index_l_min_m2": 2.45,
        })
        entry = ledger_entry(result, "cardiac_index_l_min_m2")
        assert entry.state == "ignored"
        assert entry.used_value is None
        assert not [w for w in result.warnings if w.code == "guideline_gap"]

    def test_concordant_override_does_not_claim_sub_criteria_disagreed(self, calculator):
        """A concordant override must not report the mean it never took.

        `rap_mmhg`=10 is `intermediate` and `cardiac_index_l_min_m2`=3.0 is `low`,
        so the sub-criteria disagree and their mean is `intermediate`; the stated
        `intermediate` agrees with it, so the `clinician_override` branch is
        skipped. The row was graded by the override all the same, and the same
        response leads both measurements `ignored` with a null `used_value` and
        says the supplied haemodynamics measurements "were not read". A
        `sub_criteria_disagreed` note claiming the row was "graded 'intermediate'
        as the mean of sub-criteria" states a clinical fact the response denies,
        and advises overriding with the grade already supplied.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "rap_mmhg": 10,
            "cardiac_index_l_min_m2": 3.0,
            "haemodynamics_grade": "intermediate",
        })
        assert result.audit.variable_grades["haemodynamics"] == 2
        assert ledger_entry(result, "rap_mmhg").state == "ignored"
        assert ledger_entry(result, "cardiac_index_l_min_m2").state == "ignored"
        assert not [w for w in result.warnings if w.code == "sub_criteria_disagreed"]

    def test_override_without_measurements_discloses_nothing(self, calculator):
        """A grade-only call has no discarded input to name.

        The base drops the name of a field that was never supplied, and the
        calculator names only supplied measurements; either way this call must
        carry no `predictor_ignored` warning.
        """
        result = calculator.calculate({
            "who_functional_class_grade": "low",
            "cpet_grade": "low",
            "biomarkers_grade": "low",
            "six_minute_walk_distance_m": 500,
        })
        assert not [w for w in result.warnings if w.code == "predictor_ignored"]

    def test_strict_rows_are_not_disclosed_on_agreement(self, calculator):
        """WHO-FC and biomarker measurements are read, not discarded, on agreement.

        Those rows are `strict=True`: a contradicting grade raises, so on every
        successful call the measurement's derived grade IS the grade used. The
        measurements are not a discard and must not be named.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "who_functional_class_grade": "intermediate",
            "six_minute_walk_distance_m": 300,
            "bnp_ng_l": 600,
            "biomarkers_grade": "intermediate",
        })
        assert result.audit.variable_grades["who_functional_class"] == 2
        assert result.audit.variable_grades["biomarkers"] == 2
        assert not [w for w in result.warnings if w.code == "predictor_ignored"]


# ── Absent-variable candidacy (design §6.2, decision H) ──────────────────────


class TestAbsentVariableCandidacy:
    """The three-strata model averages the variables it got, so the absent ones are
    part of what grounds the number (design §6.2).

    Candidacy is bounded at the 10 Table 16 variables, not the 26 input fields: an
    ungraded row contributes its representation, a graded composite row contributes
    its absent sub-criteria, and a field whose criterion an alternative already
    assessed contributes nothing (decision H). The calculator authors the prose,
    because which row was graded and from what is calculator knowledge (Ruling 13).
    """

    MINIMUM = {
        "who_functional_class": 3,
        "six_minute_walk_distance_m": 380,
        "bnp_ng_l": 600.0,
    }

    # The 7 Table 16 variables the minimum call does not grade, each represented by
    # the field the model would have read had the call received it.
    UNGRADED_REPRESENTATIVES = (
        "signs_of_right_hf_grade",
        "progression_of_symptoms_grade",
        "syncope_grade",
        "peak_vo2_ml_kg_min",
        "echo_ra_area_cm2",
        "cmri_rvef_pct",
        "rap_mmhg",
    )

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    def absent_fields(self, result: RiskResult) -> list[str]:
        """The ledged fields in `not_supplied` state, in ledger order."""
        return [v.field for v in result.variables if v.state == "not_supplied"]

    def test_the_table_16_variables_the_call_omitted_are_ledged_as_not_supplied(
        self, calculator
    ):
        """A 3-variable call ledges the other 7 variables, with nothing to echo but
        the absence and its reason: `value`, `used_value` and `used_unit` are null
        (design §4.2, §6.2).
        """
        result = calculator.calculate(self.MINIMUM)

        assert set(self.absent_fields(result)) == set(self.UNGRADED_REPRESENTATIVES)
        for field in self.UNGRADED_REPRESENTATIVES:
            entry = ledger_entry(result, field)
            assert entry.state == "not_supplied"
            assert (entry.value, entry.used_value, entry.used_unit) == (None, None, None)
            assert entry.derivation is not None

    def test_the_absent_rows_are_appended_after_the_graded_variables(self, calculator):
        """Design §6.2: the absent rows never interleave the declaration-order rows,
        so the graded part of the ledger still reads in the input model's order.
        """
        result = calculator.calculate(self.MINIMUM)
        states = [v.state for v in result.variables]

        assert states == ["supplied"] * 3 + ["not_supplied"] * 7

    def test_the_derivation_names_the_variables_this_call_graded(self, calculator):
        """Ruling 5: the prose says what the model did without the field, which for
        this model is the mean over the rows it actually graded — so those rows are
        named, and the caller can see the denominator the score rests on.
        """
        result = calculator.calculate(self.MINIMUM)
        entry = ledger_entry(result, "syncope_grade")

        assert entry.derivation == (
            "not supplied; the model averaged the 3 Table 16 variables this call "
            "graded (who_functional_class, six_minute_walk_distance, biomarkers), "
            "so syncope contributed nothing"
        )

    def test_the_candidacy_stays_at_the_variables_and_not_the_input_fields(
        self, calculator
    ):
        """Design §7 counts the token cost, and §6.2 forbids echoing every absent
    field: 26 input fields across 10 variables must not become 23 absent rows on a
    3-variable call.
        """
        result = calculator.calculate(self.MINIMUM)

        assert len(result.variables) <= 11
        assert len(self.absent_fields(result)) == 7

    def test_grade_override_fields_are_not_candidates_when_the_row_was_not_graded(
        self, calculator
    ):
        """A `*_grade` field is a clinician's judgment, not a measurement.

        On a row the call did not grade, the informative absence is the measurement
        the model would have graded; echoing the override as well would state the
        same missing variable twice.
        """
        result = calculator.calculate(self.MINIMUM)
        fields = [v.field for v in result.variables]

        for override in (
            "cpet_grade",
            "echocardiography_grade",
            "cmri_grade",
            "haemodynamics_grade",
            "biomarkers_grade",
            "who_functional_class_grade",
        ):
            assert override not in fields

    def test_a_graded_composite_row_ledges_its_absent_sub_criteria(self, calculator):
        """Design §6.2: the sub-criteria of a row the call *did* grade are candidates,
        because the caller can see the row was graded on less than the published set.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "echo_ra_area_cm2": 22.0,
        })

        assert result.audit.variable_grades["echocardiography"] == 2
        for field in ("echo_tapse_over_spap_mm_mmhg", "echo_pericardial_effusion"):
            entry = ledger_entry(result, field)
            assert entry.state == "not_supplied"
            assert entry.derivation == (
                "not supplied; the echocardiography row was graded from "
                "echo_ra_area_cm2 alone, so this sub-criterion did not enter the "
                "row's mean"
            )

    def test_the_biomarker_twin_the_call_did_not_use_is_not_a_candidate(
        self, calculator
    ):
        """Decision H inside PAH: BNP and NT-proBNP are one criterion written two
        ways, so a call that supplied BNP assessed the biomarker row and the absent
        twin is not missing clinical data.
        """
        result = calculator.calculate(self.MINIMUM)

        assert "nt_probnp_ng_l" not in [v.field for v in result.variables]

    def test_the_peak_vo2_twin_the_call_did_not_use_is_not_a_candidate(
        self, calculator
    ):
        """The same rule on the CPET row: Table 16 counts peak VO2 once, so the
        percent-predicted form is not a candidate when the absolute value graded it.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "peak_vo2_ml_kg_min": 12.0,
            "ve_vco2_slope": 40.0,
        })

        assert "peak_vo2_pct_predicted" not in [v.field for v in result.variables]
        assert "ve_vco2_slope" not in self.absent_fields(result)

    def test_a_row_graded_by_a_grade_override_ledges_no_measurements(self, calculator):
        """An override assessed the row, so its absent measurements are not
        candidates: they would have been read for the disagreement check and then
        discarded, which is the `ignored` story for a supplied value, not an
        absence.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "echocardiography_grade": "high",
        })

        fields = [v.field for v in result.variables]
        for field in (
            "echo_ra_area_cm2",
            "echo_tapse_over_spap_mm_mmhg",
            "echo_pericardial_effusion",
        ):
            assert field not in fields

    def test_an_override_plus_a_measurement_ledges_no_absent_sub_criteria(
        self, calculator
    ):
        """The override case with a measurement present, which is reachable because
        the composite rows accept a `*_grade` alongside their measurements.

        The supplied measurement is graded for the disagreement check and then
        discarded, so the ledger marks it `ignored` and says it was not read. An
        absent sibling must not then be described as missing from a mean over that
        field: the row was overridden, so it took no mean (design §6.2 rule 3).
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "echocardiography_grade": "high",
            "echo_ra_area_cm2": 22.0,
        })

        assert ledger_entry(result, "echo_ra_area_cm2").state == "ignored"
        assert "echo_ra_area_cm2" not in self.absent_fields(result)
        for field in ("echo_tapse_over_spap_mm_mmhg", "echo_pericardial_effusion"):
            assert field not in self.absent_fields(result)

    def test_both_peak_vo2_forms_supplied_names_only_the_read_form_as_a_denominator(
        self, calculator
    ):
        """Spec §4.3's worked example: both peak VO2 forms supplied.

        `peak_vo2_pct_predicted` is ledged `ignored`, so the absent `ve_vco2_slope`
        cannot be explained as a mean over it — the prose naming a field the same
        ledger discards is the contradiction the ledger exists to prevent.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "peak_vo2_ml_kg_min": 12.0,
            "peak_vo2_pct_predicted": 60.0,
        })

        assert ledger_entry(result, "peak_vo2_pct_predicted").state == "ignored"
        entry = ledger_entry(result, "ve_vco2_slope")
        assert entry.state == "not_supplied"
        assert entry.derivation == (
            "not supplied; the cpet row was graded from peak_vo2_ml_kg_min alone, "
            "so this sub-criterion did not enter the row's mean"
        )

    def test_a_call_grading_every_variable_has_no_absent_rows(self, calculator):
        """The candidacy declaration is per call: with all 10 variables graded, the
        ledger carries no `not_supplied` row at all.
        """
        result = calculator.calculate({
            "signs_of_right_hf_grade": "intermediate",
            "progression_of_symptoms_grade": "intermediate",
            "syncope_grade": "low",
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "peak_vo2_ml_kg_min": 12.0,
            "ve_vco2_slope": 40.0,
            "bnp_ng_l": 600.0,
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

        assert self.absent_fields(result) == []


# ── Aggregation and band tests ───────────────────────────────────────────────

class TestAggregationAndBands:
    """Mean score, band assignment and audit extras."""

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    def test_three_key_variables_all_intermediate(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 600,
        })
        assert result.audit.total_points == 6
        assert result.audit.variables_used == 3
        assert_value(result, MEAN_KEY, 2.0)
        assert_band(result, MEAN_KEY, "intermediate", MEAN_THRESHOLDS)
        assert result.audit.mortality_pct_range == "5-20"

    def test_all_low_three_variables(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 1,
            "six_minute_walk_distance_m": 500,
            "nt_probnp_ng_l": 200,
        })
        assert_value(result, MEAN_KEY, 1.0)
        assert_band(result, MEAN_KEY, "low", MEAN_THRESHOLDS)
        assert result.audit.mortality_pct_range == "<5"

    def test_all_high_three_variables(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 4,
            "six_minute_walk_distance_m": 100,
            "bnp_ng_l": 1200,
        })
        assert_value(result, MEAN_KEY, 3.0)
        assert_band(result, MEAN_KEY, "high", MEAN_THRESHOLDS)
        assert result.audit.mortality_pct_range == ">20"

    def test_mean_1_33_is_low(self, calculator):
        result = calculator.calculate({
            "signs_of_right_hf_grade": "low",
            "syncope_grade": "low",
            "progression_of_symptoms_grade": "intermediate",
        })
        assert result.audit.total_points == 4
        assert_value(result, MEAN_KEY, 1.33)
        assert_band(result, MEAN_KEY, "low", MEAN_THRESHOLDS)

    def test_mean_1_67_is_intermediate(self, calculator):
        result = calculator.calculate({
            "signs_of_right_hf_grade": "low",
            "syncope_grade": "intermediate",
            "progression_of_symptoms_grade": "intermediate",
        })
        assert_value(result, MEAN_KEY, 1.67)
        assert_band(result, MEAN_KEY, "intermediate", MEAN_THRESHOLDS)

    def test_mean_2_33_is_intermediate(self, calculator):
        result = calculator.calculate({
            "signs_of_right_hf_grade": "intermediate",
            "syncope_grade": "intermediate",
            "progression_of_symptoms_grade": "high",
        })
        assert_value(result, MEAN_KEY, 2.33)
        assert_band(result, MEAN_KEY, "intermediate", MEAN_THRESHOLDS)

    def test_mean_2_67_is_high(self, calculator):
        result = calculator.calculate({
            "signs_of_right_hf_grade": "intermediate",
            "syncope_grade": "high",
            "progression_of_symptoms_grade": "high",
        })
        assert_value(result, MEAN_KEY, 2.67)
        assert_band(result, MEAN_KEY, "high", MEAN_THRESHOLDS)

    def test_mean_1_25_is_low(self, calculator):
        """5 points over 4 variables stays below the 1.5 band edge."""
        result = calculator.calculate({
            "signs_of_right_hf_grade": "low",
            "syncope_grade": "low",
            "progression_of_symptoms_grade": "intermediate",
            "who_functional_class": 1,
        })
        assert result.audit.total_points == 5
        assert result.audit.variables_used == 4
        assert_value(result, MEAN_KEY, 1.25)
        assert_band(result, MEAN_KEY, "low", MEAN_THRESHOLDS)

    def test_exact_mean_1_5_from_six_variables(self, calculator):
        """9 points over 6 variables = 1.5 exactly -> intermediate.

        Review Focus 2: a value exactly on a rung's lower bound takes that rung,
        because `at_least` is inclusive (design §6.3).
        """
        result = calculator.calculate({
            "signs_of_right_hf_grade": "intermediate",
            "syncope_grade": "intermediate",
            "progression_of_symptoms_grade": "low",
            "who_functional_class": 1,
            "six_minute_walk_distance_m": 500,
            "bnp_ng_l": 60,
        })
        assert result.audit.total_points == 9
        assert result.audit.variables_used == 6
        assert_value(result, MEAN_KEY, 1.5)
        assert_band(result, MEAN_KEY, "intermediate", MEAN_THRESHOLDS)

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
        assert result.audit.total_points == 15
        assert_value(result, MEAN_KEY, 2.5)
        assert_band(result, MEAN_KEY, "high", MEAN_THRESHOLDS)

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
        assert result.audit.variables_used == 10
        assert result.audit.total_points == 19
        assert_value(result, MEAN_KEY, 1.9)
        assert_band(result, MEAN_KEY, "intermediate", MEAN_THRESHOLDS)

    def test_variable_grades_keys_are_canonical(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 600,
        })
        assert set(result.audit.variable_grades) == {
            "who_functional_class", "six_minute_walk_distance", "biomarkers"
        }

    def test_audit_is_the_grading_breakdown(self, calculator):
        """The five extras are the audit payload now (ADR-0002)."""
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 600,
        })
        assert isinstance(result.audit, PahRisk3StrataAudit)
        dumped = result.audit.model_dump()
        assert dumped["variables_used"] == 3
        assert dumped["total_points"] == 6
        assert dumped["mortality_pct_range"] == "5-20"
        assert dumped["intermediate_substratum"] == "intermediate_high"

    def test_rounding_is_half_up_two_decimals(self, calculator):
        """9/8 = 1.125 -> 1.13 (half-up, not banker's rounding).

        This is why `_compute` hands the base an already-rounded mean: the base's
        `round()` is ties-to-even and would report 1.12, changing a published
        value for a reachable 8-variable patient.
        """
        assert _round_half_up_2dp(9, 8) == 1.13
        assert _round_half_up_2dp(2, 3) == 0.67

    def test_missing_key_variable_warning(self, calculator):
        """Missing WHO-FC / 6MWD / biomarker is flagged, not fatal."""
        result = calculator.calculate({
            "signs_of_right_hf_grade": "low",
            "syncope_grade": "low",
            "progression_of_symptoms_grade": "low",
        })
        assert_warning(result, "key_variables_not_graded")
        assert_band(result, MEAN_KEY, "low", MEAN_THRESHOLDS)

    def test_cardiac_index_gap_warning(self, calculator):
        """CI between 2.4 and 2.5 is flagged and treated as intermediate."""
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "cardiac_index_l_min_m2": 2.45,
        })
        records = assert_warning(result, "guideline_gap")
        assert any("gap between the guideline" in w.message for w in records)
        assert result.audit.variable_grades["haemodynamics"] == 2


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
        assert_value(result, MEAN_KEY, 1.75)
        assert_band(result, MEAN_KEY, "intermediate", MEAN_THRESHOLDS)
        assert result.audit.intermediate_substratum == "intermediate_low"

    def test_intermediate_high_2_0_to_2_49(self, calculator):
        """8 points over 4 variables = 2.0 -> high-intermediate (SPAHR 2.0-2.49)."""
        result = calculator.calculate({
            "signs_of_right_hf_grade": "intermediate",
            "syncope_grade": "intermediate",
            "progression_of_symptoms_grade": "intermediate",
            "who_functional_class": 3,
        })
        assert_value(result, MEAN_KEY, 2.0)
        assert_band(result, MEAN_KEY, "intermediate", MEAN_THRESHOLDS)
        assert result.audit.intermediate_substratum == "intermediate_high"

    def test_low_risk_has_no_substratum(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 1,
            "six_minute_walk_distance_m": 500,
            "bnp_ng_l": 20,
        })
        assert result.audit.intermediate_substratum is None

    def test_high_risk_has_no_substratum(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 4,
            "six_minute_walk_distance_m": 100,
            "bnp_ng_l": 1200,
        })
        assert result.audit.intermediate_substratum is None


# ── Band ladder tests ────────────────────────────────────────────────────────

class TestMeanBandLadder:
    """The declared ladder replaces both deleted band functions.

    `pah_risk_3strata` used to carry `_get_risk_level(score)` and
    `_risk_level_from_mean(total, n)` (audit defect 8). Both are gone, so the same
    boundaries are pinned against the declaration through the core resolver, and
    the exact-mean/rounded-mean equivalence is pinned over the whole reachable
    domain rather than asserted in a docstring.
    """

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    @pytest.mark.parametrize("score,expected", [
        (1.0, "low"),
        (1.49, "low"),
        (1.5, "intermediate"),
        (2.49, "intermediate"),
        (2.5, "high"),
        (3.0, "high"),
    ])
    def test_ladder_boundaries(self, score, expected):
        assert resolve_band(score, MEAN_STRATUM_GRADE.bands)[0] == expected

    def test_ladder_is_stated_on_the_measures_own_grid(self):
        """Every floor is a reachable value of a 2 dp mean (Appendix A legend)."""
        assert MEAN_STRATUM_GRADE.precision == 2
        floors = [
            band.at_least for band in MEAN_STRATUM_GRADE.bands.bands if band.at_least is not None
        ]
        assert floors == [1.5, 2.5]
        for floor in floors:
            assert round(floor, MEAN_STRATUM_GRADE.precision) == floor

    def test_every_reachable_mean_bands_as_table_16_states(self, calculator):
        """For every reachable mean of 3-10 integer grades, the envelope agrees.

        The same domain the deleted `_risk_level_from_mean` was checked over: n
        from 3 to 10 graded variables, total from n to 3n. The expected stratum
        comes from the published bands on the exact fraction; the reported band
        comes from a real call, so value and band are the ones a caller sees.
        """
        checked = 0
        for n in range(3, 11):
            for total in range(n, 3 * n + 1):
                expected = published_stratum(total, n)
                result = calculator.calculate(_graded_input(n, total))
                assert_value(result, MEAN_KEY, _round_half_up_2dp(total, n))
                assert_band(result, MEAN_KEY, expected, MEAN_THRESHOLDS)
                checked += 1
        assert checked == 112


# The nine Table 16 variables that can be graded without a measurement, in a
# fixed order, plus 6MWD as the tenth.
_GRADE_ONLY_FIELDS = (
    "signs_of_right_hf_grade",
    "progression_of_symptoms_grade",
    "syncope_grade",
    "who_functional_class_grade",
    "cpet_grade",
    "biomarkers_grade",
    "echocardiography_grade",
    "cmri_grade",
    "haemodynamics_grade",
)
_GRADE_WORD = {1: "low", 2: "intermediate", 3: "high"}
_WALK_BY_POINTS = {1: 500, 2: 380, 3: 100}


def _graded_input(n: int, total: int) -> dict:
    """An input grading exactly `n` Table 16 variables with a total of `total`.

    Every (n, total) pair with n in 3..10 and total in n..3n is reachable: start
    all graded variables at low (1 point each) and raise them one step at a time.
    """
    points = [1] * n
    remaining = total - n
    for index in range(n):
        raise_by = min(2, remaining)
        points[index] += raise_by
        remaining -= raise_by
        if remaining == 0:
            break
    params: dict = {}
    for index, value in enumerate(points):
        if n == 10 and index == 9:
            params["six_minute_walk_distance_m"] = _WALK_BY_POINTS[value]
        else:
            params[_GRADE_ONLY_FIELDS[index]] = _GRADE_WORD[value]
    return params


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
        assert_value(result, MEAN_KEY, expected_score)
        assert_band(result, MEAN_KEY, expected_level, MEAN_THRESHOLDS)


# ── Result envelope ──────────────────────────────────────────────────────────

class TestMeasureDeclarations:
    """What the base assembles from, pinned as data rather than as behaviour."""

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    def test_both_measures_are_declared(self, calculator):
        assert calculator.measures == (MEAN_STRATUM_GRADE, ESTIMATED_1Y_MORTALITY_PCT)
        assert calculator.headline == MEAN_KEY

    def test_mean_measure_identity(self):
        assert MEAN_STRATUM_GRADE.unit == "points"
        assert MEAN_STRATUM_GRADE.direction == "higher_is_worse"
        assert MEAN_STRATUM_GRADE.horizon == "1y"
        assert MEAN_STRATUM_GRADE.outcome == "all_cause_mortality"
        assert MEAN_STRATUM_GRADE.precision == 2

    def test_mortality_measure_bands_on_the_strata_table_16_prints(self):
        """Design §6.1: the ladder is printed by the guideline, not built here.

        `tbl_ehac237-T16` heads its columns "Low risk (<5%) | Intermediate risk
        (5-20%) | High risk (>20%)" - slugs and cut-offs straight from the header
        row. The value is still null and states why: the columns give an observed
        range per stratum, not a point estimate (design §5.4).
        """
        assert ESTIMATED_1Y_MORTALITY_PCT.unit == "percent"
        assert ESTIMATED_1Y_MORTALITY_PCT.precision == 1
        assert [
            (band.slug, band.at_least)
            for band in ESTIMATED_1Y_MORTALITY_PCT.bands.bands
        ] == [("low", None), ("intermediate", 5.0), ("high", 20.1)]
        assert ESTIMATED_1Y_MORTALITY_PCT.null_reason == _MORTALITY_NULL_REASON

    def test_mortality_ladder_edges_are_the_boundaries_the_table_prints(self):
        """4.9/5.0 straddle "<5%" and "5-20%"; 20.0/20.1 straddle "5-20%" and ">20%".

        All four values sit on this measure's own 1 dp grid (design §6.3). The
        printed range "5-20%" includes both ends, so 5.0 and 20.0 are
        intermediate, and the rung printed ">20%" starts at the next grid value,
        20.1.
        """
        ladder = ESTIMATED_1Y_MORTALITY_PCT.bands
        scale = thresholds = None
        for value, expected in [
            (4.9, "low"),
            (5.0, "intermediate"),
            (20.0, "intermediate"),
            (20.1, "high"),
        ]:
            band, scale, thresholds = resolve_band(value, ladder)
            assert band == expected, value
        assert (scale, thresholds) == (["low", "intermediate", "high"], [5.0, 20.1])

    def test_only_the_mean_measure_declares_an_action(self):
        """Task 29's action pass found one threshold-attached action.

        `fig_ehac237-f9`, the evidence-based PAH treatment algorithm, keys initial
        therapy to the Table 16 strata: "Risk (3 strata) (Table 16) — Low or
        intermediate -> Initial ERA + PDE5i therapy (Class I); High -> Initial ERA +
        PDE5i and i.v./s.c. PCA (Class IIa)". Only the high rung is expressible as an
        `at_least` floor; the "low or intermediate" row is a range and the ladder has
        no range form (design §7). The mortality measure declares no actions.
        """
        by_key = {measure.key: measure for measure in PahRisk3StrataCalculator.measures}
        assert [
            (a.at_least, a.source) for a in by_key["mean_stratum_grade"].actions
        ] == [(2.5, "fig_ehac237-f9")]
        assert by_key["estimated_1y_mortality_pct"].actions is None

    def test_guideline_is_anchored_to_table_16(self, calculator):
        guideline = calculator.guideline
        assert guideline.episode == "ehac237"
        assert guideline.definition == "tbl_ehac237-T16"
        assert guideline.bands.startswith("tbl_ehac237-T16")
        # Task 29: T16 prints the three strata and their estimated 1-year mortality
        # columns, so it is both the definition and the bands node. No recommendation
        # table assigns a class to the score itself; the node that attaches clinical
        # actions to these strata is the treatment algorithm `fig_ehac237-f9`.
        assert guideline.recommendation.startswith("fig_ehac237-f9")
        assert "no recommendation class assigned to the score itself" in guideline.recommendation

    def test_the_composite_ladder_is_attributed_to_spahr(self, calculator):
        """Table 16 prints strata and mortality ranges, not composite floors.

        `tbl_ehac237-T16` has no points row, no derivation footnote and no 1.5 / 2.5
        cut-offs: its headers are Low <5%, Intermediate 5-20%, High >20% over
        qualitative per-variable cells, and ESC never scores the table. The
        mean-of-grades construction and its band floors are the Swedish PAH Registry
        (SPAHR) adaptation, so the bands citation must name both sources. By
        contrast `tbl_ehac237-T18` (four strata) does publish points and the
        divide-and-round rule, which is why `pah_risk_4strata` can cite its table
        alone.
        """
        bands = calculator.guideline.bands
        assert "SPAHR" in bands
        assert "1.5" in bands and "2.5" in bands
        assert "mortality" in bands.lower()


class TestEnvelopeShape:
    """The shape every migrated calculator must produce (design §17.2)."""

    MINIMUM = {
        "who_functional_class": 3,
        "six_minute_walk_distance_m": 380,
        "bnp_ng_l": 600.0,
    }

    @pytest.fixture
    def calculator(self):
        return PahRisk3StrataCalculator()

    def test_result_is_a_risk_result(self, calculator):
        result = calculator.calculate(self.MINIMUM)
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "pah_risk_3strata"
        assert set(result.model_dump().keys()) == {
            "calculator_id", "provenance", "guideline", "headline", "scores",
            "variables", "audit", "assumptions", "warnings",
        }

    def test_headline_is_the_mean_grade_whatever_the_variables(self, calculator):
        for params in (
            self.MINIMUM,
            {"who_functional_class": 4, "six_minute_walk_distance_m": 100, "bnp_ng_l": 1200},
            {"signs_of_right_hf_grade": "low", "syncope_grade": "low",
             "progression_of_symptoms_grade": "low"},
        ):
            assert_headline(calculator.calculate(params), MEAN_KEY)

    def test_both_measures_are_present_and_unique(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [measure.key for measure in calculator.calculate(self.MINIMUM).scores]
        assert len(keys) == len(set(keys)) == 2
        assert set(keys) == {MEAN_KEY, MORTALITY_KEY}

    def test_mean_measure_carries_its_own_unit_horizon_and_outcome(self, calculator):
        measure = get_measure(calculator.calculate(self.MINIMUM), MEAN_KEY)
        assert measure.label == MEAN_STRATUM_GRADE.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "1y"
        assert measure.outcome == "all_cause_mortality"

    def test_mortality_measure_is_always_null_with_its_reason(self, calculator):
        """Table 16 publishes a range per stratum, so there is no value to report.

        The band triple is null with the value, and the interpretation names the
        reason (design §8.2). The published range is not lost: it is in the audit
        payload, which is where the guideline copy belongs.
        """
        result = calculator.calculate(self.MINIMUM)
        measure = get_measure(result, MORTALITY_KEY)
        assert_value(result, MORTALITY_KEY, None)
        assert_no_band(result, MORTALITY_KEY)
        assert measure.interpretation == (
            f"{measure.label}: not available — {_MORTALITY_NULL_REASON}."
        )
        assert result.audit.mortality_pct_range == "5-20"

    def test_mean_measure_is_banded_on_every_stratum(self, calculator):
        for params, expected_band in [
            ({"who_functional_class": 1, "six_minute_walk_distance_m": 500,
              "nt_probnp_ng_l": 200}, "low"),
            (self.MINIMUM, "intermediate"),
            ({"who_functional_class": 4, "six_minute_walk_distance_m": 100,
              "bnp_ng_l": 1200}, "high"),
        ]:
            assert_band(calculator.calculate(params), MEAN_KEY, expected_band, MEAN_THRESHOLDS)

    def test_no_standing_warning_because_no_measure_is_unbanded_by_gap(self, calculator):
        """Both measures carry ladders, so §6.6's warning has nothing to fire on."""
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 300,
            "rap_mmhg": 16,
        })
        assert not [w for w in result.warnings if w.code == "no_published_risk_categories"]

    def test_a_null_measure_does_not_move_the_headline(self, calculator):
        """The null mortality measure never becomes the headline (design §5.1)."""
        result = calculator.calculate(self.MINIMUM)
        assert get_measure(result, MORTALITY_KEY).value is None
        assert_headline(result, MEAN_KEY)
        assert get_measure(result, MEAN_KEY).value is not None
