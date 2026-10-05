"""Tests for the COMPERA 2.0 four-strata PAH risk calculator.

Thresholds are those of the 2022 ESC/ERS Guidelines for pulmonary hypertension,
Table 18 (corpus node `tbl_ehac237-T18`). The mean-score bands
(<1.5 / 1.5-2.49 / 2.5-3.49 / >=3.5) and the nearest-integer rounding rule come
from the derivation and validation papers:

- COMPERA 2.0 (Hoeper et al., Eur Respir J 2022) - PMID 34737226:
  "1=low risk, 2=intermediate-low risk, 3=intermediate-high risk and 4=high risk"
- FPHR validation (Boucly et al., Eur Respir J 2022) - PMID 34737227:
  "an average score of <1.5 classified a patient as low risk, a score of
  1.5-2.49 was intermediate-low risk, 2.5-3.49 was intermediate-high risk and
  >=3.5 was classified as high risk", the average being "rounded to the nearest
  integer".

There is no public web calculator for the four-strata tool
(pahriskcalculatoreu.com implements only the baseline three-strata model), so
verification here is (a) the reachable-score table derived from Table 18's own
arithmetic, (b) the exhaustive rounding-equivalence test, and (c) the
hand-computed cases in TestPublishedExamples.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.pah_risk_4strata import (
    MORTALITY_BY_LEVEL,
    REQUIRED_VARIABLE_COUNT,
    VARIABLE_KEYS,
    WHO_FUNCTIONAL_CLASS_POINTS,
    NT_PROBNP_DATA_DERIVED_CUTOFF_NG_L,
    Band,
    PahRisk4StrataCalculator,
    PahRisk4StrataInput,
    PahRisk4StrataResult,
    _BNP_BANDS,
    _NT_PROBNP_BANDS,
    _SIX_MINUTE_WALK_BANDS,
    _grade_bnp,
    _grade_by_bands,
    _grade_nt_probnp,
    _grade_six_minute_walk,
    _grade_who_fc,
    _mean_lt,
    _round_half_up_2dp,
    _round_half_up_int,
)


# The stratum each rounded score denotes, exactly as COMPERA 2.0 states it
# ("1=low risk, 2=intermediate-low risk, 3=intermediate-high risk and 4=high
# risk"). Deliberately written here rather than imported, so the equivalence
# test compares the implementation against the published definition.
EXPECTED_LEVEL_BY_SCORE = {
    1: "low",
    2: "intermediate_low",
    3: "intermediate_high",
    4: "high",
}

ALL_BAND_TABLES = [
    ("6MWD", _SIX_MINUTE_WALK_BANDS),
    ("BNP", _BNP_BANDS),
    ("NT-proBNP", _NT_PROBNP_BANDS),
]


# Representative values for each grade of each variable, used to build inputs
# with a chosen total. Grade 2 is unreachable for WHO-FC (Table 18 leaves the
# intermediate-low cell of the WHO-FC row empty).
WHO_FC_BY_GRADE = {1: 1, 2: 2, 3: 3, 4: 4}          # grade 2 supplied as FC II -> 1 point
WALK_BY_GRADE = {1: 500, 2: 380, 3: 250, 4: 100}
BNP_BY_GRADE = {1: 40.0, 2: 100.0, 3: 400.0, 4: 1000.0}


def _params(who_fc_grade: int, walk_grade: int, bnp_grade: int) -> dict:
    """Build a valid input whose three grades are the requested ones."""
    return {
        "who_functional_class": WHO_FC_BY_GRADE[who_fc_grade],
        "six_minute_walk_distance_m": WALK_BY_GRADE[walk_grade],
        "bnp_ng_l": BNP_BY_GRADE[bnp_grade],
    }


# ── Band tables and numeric helpers ──────────────────────────────────────────

class TestBandTables:
    """The Table 18 band tables and the arithmetic they are graded through.

    A typo in a cut-off would otherwise turn a gap that only exists in the
    printed guideline table into a real one, so the tables are swept directly.
    """

    @pytest.mark.parametrize("value,expected", [
        (5.0, False),
        (5.0001, True),
        (10.0, True),
        (10.0001, False),
    ])
    def test_band_interval_semantics(self, value, expected):
        band = Band(points=2, lower=5.0, upper=10.0, upper_inclusive=True)
        assert band.contains(value) is expected

    def test_unbounded_sides(self):
        band = Band(points=1)
        assert band.contains(-1e9) and band.contains(1e9)

    def test_first_matching_band_wins(self):
        bands = (Band(points=7, lower=0.0, lower_inclusive=True), Band(points=9))
        assert _grade_by_bands(5.0, bands, field="x") == 7

    def test_gap_raises_instead_of_grading_silently(self):
        bands = (Band(points=1, upper=10.0), Band(points=4, lower=20.0))
        with pytest.raises(ValueError, match="x=15.0 does not fall into any graded band"):
            _grade_by_bands(15.0, bands, field="x")

    @pytest.mark.parametrize("name,bands", ALL_BAND_TABLES)
    def test_tables_cover_their_domain_without_gaps(self, name, bands):
        """Every 0.1 step across each table's domain lands in exactly one band."""
        for tenth in range(0, 2001):
            value = tenth / 10.0
            matches = [band for band in bands if band.contains(value)]
            assert len(matches) == 1, (name, value, matches)

    @pytest.mark.parametrize("name,bands", ALL_BAND_TABLES)
    def test_points_are_ordered_from_best_to_worst(self, name, bands):
        assert [band.points for band in bands] == sorted(band.points for band in bands)
        assert bands[0].points == 1

    @pytest.mark.parametrize("total,n,num,den,expected", [
        (4, 3, 3, 2, True),     # 1.333 < 1.5
        (5, 3, 3, 2, False),    # 1.667 is not < 1.5
        (7, 3, 5, 2, True),     # 2.333 < 2.5
        (8, 3, 5, 2, False),    # 2.667 is not < 2.5
        (10, 3, 7, 2, True),    # 3.333 < 3.5
        (11, 3, 7, 2, False),   # 3.667 is not < 3.5
    ])
    def test_mean_lt(self, total, n, num, den, expected):
        assert _mean_lt(total, n, num, den) is expected


# ── Input validation tests ───────────────────────────────────────────────────

class TestInputModel:
    """Tests for PahRisk4StrataInput validation."""

    def _valid_data(self, overrides=None):
        """The three required Table 18 variables."""
        data = {
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 400.0,
        }
        if overrides:
            data.update(overrides)
        return data

    def test_valid_input(self):
        model = PahRisk4StrataInput.model_validate(self._valid_data())
        assert model.who_functional_class == 3
        assert model.six_minute_walk_distance_m == 380
        assert model.bnp_ng_l == 400.0

    def test_missing_who_functional_class_rejected(self):
        data = self._valid_data()
        del data["who_functional_class"]
        with pytest.raises(ValidationError) as exc_info:
            PahRisk4StrataInput.model_validate(data)
        assert "who_functional_class" in str(exc_info.value)

    def test_missing_walk_distance_rejected(self):
        data = self._valid_data()
        del data["six_minute_walk_distance_m"]
        with pytest.raises(ValidationError) as exc_info:
            PahRisk4StrataInput.model_validate(data)
        assert "six_minute_walk_distance_m" in str(exc_info.value)

    def test_missing_biomarker_rejected_by_name(self):
        """No biomarker is a validation error naming both candidate fields."""
        data = self._valid_data()
        del data["bnp_ng_l"]
        with pytest.raises(ValidationError, match="bnp_ng_l or nt_probnp_ng_l"):
            PahRisk4StrataInput.model_validate(data)

    def test_both_biomarkers_rejected(self):
        with pytest.raises(ValidationError, match="Only one of bnp_ng_l or nt_probnp_ng_l"):
            PahRisk4StrataInput.model_validate(
                self._valid_data({"nt_probnp_ng_l": 800.0})
            )

    def test_nt_probnp_alone_is_accepted(self):
        model = PahRisk4StrataInput.model_validate(
            self._valid_data({"bnp_ng_l": None, "nt_probnp_ng_l": 800.0})
        )
        assert model.nt_probnp_ng_l == 800.0

    def test_who_functional_class_domain(self):
        for value in (0, 5):
            with pytest.raises(ValidationError):
                PahRisk4StrataInput.model_validate(
                    self._valid_data({"who_functional_class": value})
                )

    def test_walk_distance_range(self):
        for value in (-1, 1001):
            with pytest.raises(ValidationError):
                PahRisk4StrataInput.model_validate(
                    self._valid_data({"six_minute_walk_distance_m": value})
                )

    def test_biomarker_ranges(self):
        with pytest.raises(ValidationError):
            PahRisk4StrataInput.model_validate(self._valid_data({"bnp_ng_l": -1.0}))
        with pytest.raises(ValidationError):
            PahRisk4StrataInput.model_validate(self._valid_data({"bnp_ng_l": 5001.0}))
        with pytest.raises(ValidationError):
            PahRisk4StrataInput.model_validate(self._valid_data({"nt_probnp_ng_l": 50001.0}))

    def test_who_fc_two_is_accepted_and_graded_one(self):
        """WHO-FC II is a valid input but contributes 1 point, not 2."""
        model = PahRisk4StrataInput.model_validate(
            self._valid_data({"who_functional_class": 2})
        )
        assert model.variable_grades()["who_functional_class"] == 1

    def test_variable_grades_keys_are_canonical(self):
        model = PahRisk4StrataInput.model_validate(self._valid_data())
        assert tuple(model.variable_grades().keys()) == VARIABLE_KEYS


# ── Calculator metadata ──────────────────────────────────────────────────────

class TestCalculatorMetadata:
    """Tests for calculator identity and schema exposure."""

    @pytest.fixture
    def calculator(self):
        return PahRisk4StrataCalculator()

    def test_calculator_name(self, calculator):
        assert calculator.name == "pah_risk_4strata"

    def test_calculator_description_mentions_bands_and_mortality(self, calculator):
        desc = calculator.description
        for fragment in (
            "1=low (<1.5, 0-3% 1-year mortality)",
            "2=intermediate-low (1.5-2.49, 2-7%)",
            "3=intermediate-high (2.5-3.49, 9-19%)",
            "4=high (>=3.5, >20%)",
            "All three variables are required",
            "follow-up",
            "pah_risk_3strata",
        ):
            assert fragment in desc

    def test_score_unit_is_points(self, calculator):
        assert calculator.score_unit == "points"

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is PahRisk4StrataInput

    def test_get_input_schema_shape(self, calculator):
        schema = calculator.get_input_schema()
        assert schema["type"] == "object"
        props = schema["properties"]
        assert props["six_minute_walk_distance_m"]["description"]
        assert set(schema["required"]) == {
            "who_functional_class",
            "six_minute_walk_distance_m",
        }


# ── Variable grading (Table 18 cut-offs) ─────────────────────────────────────

class TestVariableGrading:
    """Boundary tests for every Table 18 variable.

    Convention: where the guideline writes ">X" for the better stratum and
    "X-Y" for the next one, the boundary value belongs to the worse stratum.
    """

    @pytest.mark.parametrize("who_fc,points", [
        (1, 1),
        (2, 1),
        (3, 3),
        (4, 4),
    ])
    def test_who_functional_class(self, who_fc, points):
        assert _grade_who_fc(who_fc) == points

    def test_who_functional_class_never_scores_two(self):
        """Table 18 leaves the intermediate-low WHO-FC cell empty."""
        assert 2 not in WHO_FUNCTIONAL_CLASS_POINTS.values()
        assert set(WHO_FUNCTIONAL_CLASS_POINTS.values()) == {1, 3, 4}

    @pytest.mark.parametrize("distance_m,points", [
        (1000, 1),
        (441, 1),
        (440, 2),   # boundary belongs to the worse stratum
        (420, 2),
        (320, 2),
        (319, 3),
        (200, 3),
        (165, 3),
        (164, 4),
        (0, 4),
    ])
    def test_six_minute_walk_distance(self, distance_m, points):
        assert _grade_six_minute_walk(distance_m) == points

    @pytest.mark.parametrize("bnp_ng_l,points", [
        (0.0, 1),
        (49.0, 1),
        (50.0, 2),  # boundary belongs to the worse stratum
        (100.0, 2),
        (199.0, 2),
        (199.9, 2),  # documented half-open band closes the printed 199-200 gap
        (200.0, 3),
        (400.0, 3),
        (800.0, 3),
        (800.1, 4),
        (801.0, 4),
        (5000.0, 4),
    ])
    def test_bnp(self, bnp_ng_l, points):
        assert _grade_bnp(bnp_ng_l) == points

    @pytest.mark.parametrize("nt_probnp_ng_l,points", [
        (0.0, 1),
        (299.0, 1),
        (300.0, 2),  # boundary belongs to the worse stratum
        (600.0, 2),
        (649.0, 2),
        (649.5, 2),  # documented half-open band closes the printed 649-650 gap
        (650.0, 3),
        (900.0, 3),
        (1100.0, 3),
        (1100.1, 4),
        (1101.0, 4),
        (50000.0, 4),
    ])
    def test_nt_probnp(self, nt_probnp_ng_l, points):
        assert _grade_nt_probnp(nt_probnp_ng_l) == points


# ── Aggregation, rounding and bands ──────────────────────────────────────────

class TestAggregationAndBands:
    """Mean score, rounded score, band assignment and result extras.

    With three required variables graded 1-4 each, total is in [3, 12] and only
    ten means are reachable. This table is the specification of Table 18's own
    arithmetic (sum of grades / 3, rounded to the nearest integer).
    """

    @pytest.fixture
    def calculator(self):
        return PahRisk4StrataCalculator()

    @pytest.mark.parametrize("grades,total,mean,score,risk_level", [
        ((1, 1, 1), 3, 1.00, 1, "low"),
        ((1, 1, 2), 4, 1.33, 1, "low"),
        ((1, 1, 3), 5, 1.67, 2, "intermediate_low"),
        ((1, 1, 4), 6, 2.00, 2, "intermediate_low"),
        ((1, 2, 4), 7, 2.33, 2, "intermediate_low"),
        ((3, 2, 3), 8, 2.67, 3, "intermediate_high"),
        ((3, 2, 4), 9, 3.00, 3, "intermediate_high"),
        ((3, 3, 4), 10, 3.33, 3, "intermediate_high"),
        ((4, 3, 4), 11, 3.67, 4, "high"),
        ((4, 4, 4), 12, 4.00, 4, "high"),
    ])
    def test_reachable_means(self, calculator, grades, total, mean, score, risk_level):
        result = calculator.calculate(_params(*grades))
        assert result.total_points == total
        assert result.variables_used == REQUIRED_VARIABLE_COUNT
        assert result.mean_score == mean
        assert result.score == float(score)
        assert result.risk_level == risk_level
        assert result.estimated_one_year_mortality_pct == MORTALITY_BY_LEVEL[risk_level]

    def test_all_low_uses_nt_probnp(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 1,
            "six_minute_walk_distance_m": 500,
            "nt_probnp_ng_l": 200,
        })
        assert result.total_points == 3
        assert result.mean_score == 1.0
        assert result.score == 1.0
        assert result.risk_level == "low"
        assert result.estimated_one_year_mortality_pct == "0-3"

    def test_all_high(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 4,
            "six_minute_walk_distance_m": 120,
            "bnp_ng_l": 1200,
        })
        assert result.total_points == 12
        assert result.score == 4.0
        assert result.risk_level == "high"
        assert result.estimated_one_year_mortality_pct == ">20"

    def test_variable_grades_reported_per_variable(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "nt_probnp_ng_l": 800,
        })
        assert result.variable_grades == {
            "who_functional_class": 3,
            "six_minute_walk_distance": 2,
            "biomarkers": 3,
        }

    def test_result_type(self, calculator):
        result = calculator.calculate(_params(3, 2, 3))
        assert isinstance(result, PahRisk4StrataResult)

    def test_score_is_integer_valued(self, calculator):
        """`score` is the rounded stratum, never a fractional mean."""
        for who_fc_grade in (1, 3, 4):
            for walk_grade in (1, 2, 3, 4):
                for bnp_grade in (1, 2, 3, 4):
                    result = calculator.calculate(_params(who_fc_grade, walk_grade, bnp_grade))
                    assert result.score == int(result.score)
                    assert 1 <= result.score <= 4
                    assert result.risk_level == EXPECTED_LEVEL_BY_SCORE[int(result.score)]


# ── Rounding rule ────────────────────────────────────────────────────────────

class TestRoundingEquivalence:
    """Nearest-integer rounding and the published mean bands must agree.

    Table 18's footnote ("rounding to the next integer") reads like a ceiling,
    but the bands published by COMPERA 2.0 and the FPHR validation require
    rounding to the nearest integer. This test enumerates every combination of
    three grades (4^3 = 64) and checks that the rounded-integer path, the exact
    mean-band path and the float-band path produce the same stratum.
    """

    @pytest.fixture
    def calculator(self):
        return PahRisk4StrataCalculator()

    def test_all_grade_combinations_agree(self, calculator):
        checked = 0
        for grade_a in (1, 2, 3, 4):
            for grade_b in (1, 2, 3, 4):
                for grade_c in (1, 2, 3, 4):
                    total = grade_a + grade_b + grade_c
                    rounded = EXPECTED_LEVEL_BY_SCORE[_round_half_up_int(total, 3)]
                    exact = PahRisk4StrataCalculator._risk_level_from_mean(total, 3)
                    from_float = calculator._get_risk_level(_round_half_up_2dp(total, 3))
                    assert rounded == exact == from_float, (total, rounded, exact, from_float)
                    checked += 1
        assert checked == 64

    def test_ceiling_rule_would_disagree(self, calculator):
        """A ceiling implementation would move this patient up a whole stratum.

        WHO-FC III (3) + 6MWD 440 m (2) + BNP 50 ng/L (2) = 7 / 3 = 2.33,
        which rounds to 2 (intermediate-low); ceiling would give 3
        (intermediate-high), contradicting the published 1.5-2.49 band.
        """
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 440,
            "bnp_ng_l": 50.0,
        })
        assert result.total_points == 7
        assert result.mean_score == 2.33
        assert result.score == 2.0
        assert result.risk_level == "intermediate_low"

    def test_round_half_up_int_ties_go_up(self):
        """Half-integers are unreachable with n=3 but the helper is defined."""
        assert _round_half_up_int(5, 2) == 3
        assert _round_half_up_int(3, 2) == 2
        assert _round_half_up_int(7, 2) == 4


# ── Risk level classification ────────────────────────────────────────────────

class TestGetRiskLevel:
    """Tests for stratum classification from a mean score."""

    @pytest.fixture
    def calc(self):
        return PahRisk4StrataCalculator()

    @pytest.mark.parametrize("score,expected", [
        (1.0, "low"),
        (1.49, "low"),
        (1.5, "intermediate_low"),
        (2.0, "intermediate_low"),
        (2.49, "intermediate_low"),
        (2.5, "intermediate_high"),
        (3.0, "intermediate_high"),
        (3.49, "intermediate_high"),
        (3.5, "high"),
        (4.0, "high"),
    ])
    def test_bands(self, calc, score, expected):
        assert calc._get_risk_level(score) == expected


# ── Hand-computed cases a reviewer can check against Table 18 ───────────────

class TestPublishedExamples:
    """Worked examples, each annotated with its Table 18 grades.

    No public four-strata web calculator exists, so these are computed by hand
    from Table 18 and the bands in PMID 34737227.
    """

    @pytest.fixture
    def calculator(self):
        return PahRisk4StrataCalculator()

    @pytest.mark.parametrize("params,expected_grades,expected_score,expected_level", [
        # WHO-FC III (3) + 6MWD 380 m -> 320-440 (2) + NT-proBNP 800 -> 650-1100 (3)
        # sum 8, mean 2.67 -> 3 = intermediate-high (9-19%)
        ({"who_functional_class": 3, "six_minute_walk_distance_m": 380, "nt_probnp_ng_l": 800},
         {"who_functional_class": 3, "six_minute_walk_distance": 2, "biomarkers": 3}, 3, "intermediate_high"),
        # WHO-FC II (1) + 6MWD 330 m (2) + BNP 199 ng/L (2) = 5, mean 1.67 -> 2 = intermediate-low (2-7%)
        ({"who_functional_class": 2, "six_minute_walk_distance_m": 330, "bnp_ng_l": 199},
         {"who_functional_class": 1, "six_minute_walk_distance": 2, "biomarkers": 2}, 2, "intermediate_low"),
        # WHO-FC I (1) + 6MWD 460 m (1) + NT-proBNP 250 ng/L (1) = 3, mean 1.0 -> 1 = low (0-3%)
        ({"who_functional_class": 1, "six_minute_walk_distance_m": 460, "nt_probnp_ng_l": 250},
         {"who_functional_class": 1, "six_minute_walk_distance": 1, "biomarkers": 1}, 1, "low"),
        # WHO-FC IV (4) + 6MWD 150 m (4) + BNP 900 ng/L (4) = 12, mean 4.0 -> 4 = high (>20%)
        ({"who_functional_class": 4, "six_minute_walk_distance_m": 150, "bnp_ng_l": 900},
         {"who_functional_class": 4, "six_minute_walk_distance": 4, "biomarkers": 4}, 4, "high"),
        # WHO-FC III (3) + 6MWD 300 m (3) + NT-proBNP 400 ng/L (2) = 8, mean 2.67 -> 3
        ({"who_functional_class": 3, "six_minute_walk_distance_m": 300, "nt_probnp_ng_l": 400},
         {"who_functional_class": 3, "six_minute_walk_distance": 3, "biomarkers": 2}, 3, "intermediate_high"),
    ])
    def test_examples(self, calculator, params, expected_grades, expected_score, expected_level):
        result = calculator.calculate(params)
        assert result.variable_grades == expected_grades
        assert result.score == float(expected_score)
        assert result.risk_level == expected_level


# ── Warnings ─────────────────────────────────────────────────────────────────

class TestBoundaryWarning:
    """The NT-proBNP 650 ng/L cut-off was derived inside the COMPERA database."""

    @pytest.fixture
    def calculator(self):
        return PahRisk4StrataCalculator()

    def test_near_data_derived_cutoff_warns(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "nt_probnp_ng_l": NT_PROBNP_DATA_DERIVED_CUTOFF_NG_L - 20,
        })
        assert len(result.warnings) == 1
        assert "650 ng/L" in result.warnings[0]
        assert "COMPERA" in result.warnings[0]

    def test_away_from_data_derived_cutoff_is_silent(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "nt_probnp_ng_l": 1500,
        })
        assert result.warnings == []

    def test_bnp_never_warns_about_boundary(self, calculator):
        """BNP cut-offs were adopted from REVEAL, so no provenance warning."""
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 200.0,
        })
        assert result.warnings == []
