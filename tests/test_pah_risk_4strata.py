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

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1). The stratum is the `mean_stratum_grade` measure value, the
unrounded mean and the grading breakdown are audit fields, and the observed
mortality range stays a string in the audit payload because Sec 6.2.7 prints a
range per stratum and the `estimated_1y_mortality_pct` measure has no number to
report (design §5.4).
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.pah_risk_4strata import (
    MORTALITY_BY_LEVEL,
    MORTALITY_RANGE_PCT,
    NT_PROBNP_DATA_DERIVED_CUTOFF_NG_L,
    REQUIRED_VARIABLE_COUNT,
    VARIABLE_KEYS,
    WHO_FUNCTIONAL_CLASS_POINTS,
    Band,
    ESTIMATED_1Y_MORTALITY_PCT,
    MEAN_STRATUM_GRADE,
    PahRisk4StrataAudit,
    PahRisk4StrataCalculator,
    PahRisk4StrataInput,
    _BNP_BANDS,
    _NT_PROBNP_BANDS,
    _SIX_MINUTE_WALK_BANDS,
    _grade_bnp,
    _grade_by_bands,
    _grade_nt_probnp,
    _grade_six_minute_walk,
    _grade_who_fc,
    _overlapping_mortality_levels,
    _round_half_up_2dp,
    _round_half_up_int,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.resolution import resolve_band
from cardioriskmcp.core.declaration import NOT_APPLICABLE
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

# The stratum ladder, stated on the integer grid of the value it bands: the
# guideline's mean ranges 1.5-2.49 / 2.5-3.49 / >=3.5 round to the floors 2 / 3 /
# 4 (design §6.3, Appendix A legend).
MEAN_THRESHOLDS = [2.0, 3.0, 4.0]

# The reason the mortality measure states when it returns no value. Spelled here
# rather than read from the declaration, so the prose a caller is handed is under
# test and not merely echoed.
_MORTALITY_NULL_REASON = (
    "COMPERA 2.0 and the 2022 ESC/ERS guidelines publish an observed 1-year "
    "mortality range per stratum, not a point estimate"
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

    @pytest.mark.parametrize("total,expected", [
        (4, "low"),                 # 1.333 < 1.5
        (5, "intermediate_low"),    # 1.667 is intermediate-low
        (7, "intermediate_low"),    # 2.333 < 2.5
        (8, "intermediate_high"),   # 2.667 is intermediate-high
        (10, "intermediate_high"),  # 3.333 < 3.5
        (11, "high"),               # 3.667 >= 3.5
    ])
    def test_exact_totals_band_as_the_published_mean_ranges_do(self, total, expected):
        """The six totals the deleted `_mean_lt` was pinned with, unchanged.

        They used to be checked against the exact fraction; the stratum is now
        resolved from the rounded integer through the declared ladder, and each
        total still lands in the stratum its published range states.
        """
        score = _round_half_up_int(total, 3)
        assert resolve_band(float(score), MEAN_STRATUM_GRADE.bands)[0] == expected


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
    """Stratum value, band assignment and audit extras.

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
        assert result.audit.total_points == total
        assert result.audit.variables_used == REQUIRED_VARIABLE_COUNT
        assert result.audit.mean_score == mean
        assert_value(result, MEAN_KEY, float(score))
        assert_band(result, MEAN_KEY, risk_level, MEAN_THRESHOLDS)
        assert result.audit.mortality_pct_range == MORTALITY_BY_LEVEL[risk_level]

    def test_all_low_uses_nt_probnp(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 1,
            "six_minute_walk_distance_m": 500,
            "nt_probnp_ng_l": 200,
        })
        assert result.audit.total_points == 3
        assert result.audit.mean_score == 1.0
        assert_value(result, MEAN_KEY, 1.0)
        assert_band(result, MEAN_KEY, "low", MEAN_THRESHOLDS)
        assert result.audit.mortality_pct_range == "0-3"

    def test_all_high(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 4,
            "six_minute_walk_distance_m": 120,
            "bnp_ng_l": 1200,
        })
        assert result.audit.total_points == 12
        assert_value(result, MEAN_KEY, 4.0)
        assert_band(result, MEAN_KEY, "high", MEAN_THRESHOLDS)
        assert result.audit.mortality_pct_range == ">20"

    def test_variable_grades_reported_per_variable(self, calculator):
        result = calculator.calculate({
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "nt_probnp_ng_l": 800,
        })
        assert result.audit.variable_grades == {
            "who_functional_class": 3,
            "six_minute_walk_distance": 2,
            "biomarkers": 3,
        }

    def test_audit_is_the_grading_breakdown(self, calculator):
        """The extras are the audit payload now (ADR-0002)."""
        result = calculator.calculate(_params(3, 2, 3))
        assert isinstance(result.audit, PahRisk4StrataAudit)
        assert result.audit.model_dump() == {
            "total_points": 8,
            "variables_used": 3,
            "mean_score": 2.67,
            "variable_grades": {
                "who_functional_class": 3,
                "six_minute_walk_distance": 2,
                "biomarkers": 3,
            },
            "mortality_pct_range": "9-19",
        }

    def test_score_is_integer_valued(self, calculator):
        """`mean_stratum_grade` is the rounded stratum, never a fractional mean."""
        for who_fc_grade in (1, 3, 4):
            for walk_grade in (1, 2, 3, 4):
                for bnp_grade in (1, 2, 3, 4):
                    result = calculator.calculate(_params(who_fc_grade, walk_grade, bnp_grade))
                    value = get_measure(result, MEAN_KEY).value
                    assert value == int(value)
                    assert 1 <= value <= 4
                    assert_band(
                        result, MEAN_KEY,
                        EXPECTED_LEVEL_BY_SCORE[int(value)], MEAN_THRESHOLDS,
                    )


# ── Rounding rule ────────────────────────────────────────────────────────────

class TestRoundingEquivalence:
    """Nearest-integer rounding and the published strata must agree.

    Table 18's footnote ("rounding to the next integer") reads like a ceiling,
    but the bands published by COMPERA 2.0 and the FPHR validation require
    rounding to the nearest integer. This test enumerates every combination of
    three grades (4^3 = 64) and checks the whole path: the value the envelope
    reports is the nearest-integer mean, and the band it carries is the stratum
    the source publishes for that integer.
    """

    @pytest.fixture
    def calculator(self):
        return PahRisk4StrataCalculator()

    def test_all_grade_combinations_agree(self, calculator):
        checked = 0
        for grade_a in (1, 2, 3, 4):
            for grade_b in (1, 2, 3, 4):
                for grade_c in (1, 2, 3, 4):
                    result = calculator.calculate(_params(grade_a, grade_b, grade_c))
                    expected_score = _round_half_up_int(result.audit.total_points, 3)
                    assert_value(result, MEAN_KEY, float(expected_score))
                    assert_band(
                        result, MEAN_KEY,
                        EXPECTED_LEVEL_BY_SCORE[expected_score], MEAN_THRESHOLDS,
                    )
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
        assert result.audit.total_points == 7
        assert result.audit.mean_score == 2.33
        assert_value(result, MEAN_KEY, 2.0)
        assert_band(result, MEAN_KEY, "intermediate_low", MEAN_THRESHOLDS)

    def test_round_half_up_int_ties_go_up(self):
        """Half-integers are unreachable with n=3 but the helper is defined."""
        assert _round_half_up_int(5, 2) == 3
        assert _round_half_up_int(3, 2) == 2
        assert _round_half_up_int(7, 2) == 4


# ── Stratum ladder ───────────────────────────────────────────────────────────

class TestStratumLadder:
    """The declared ladder replaces both deleted band functions.

    `pah_risk_4strata` used to carry `_get_risk_level(score)` and
    `_risk_level_from_mean(total, n)` (audit defect 8). Both are gone, and the
    ladder is stated on the grid of the value it bands: the measure value is the
    mean rounded to the nearest integer at precision 0, so the floors are 2 / 3 /
    4, not the guideline's 1.5 / 2.5 / 3.5 mean-band edges (design §6.3).
    """

    @pytest.mark.parametrize("mean,expected", [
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
    def test_every_published_mean_range_rounds_to_one_rung(self, mean, expected):
        """The ten rows the deleted `_get_risk_level` was pinned with, unchanged.

        Each published mean range rounds to exactly one integer, and that integer
        takes exactly one rung: 1.5-2.49 -> 2 -> intermediate_low, 2.5-3.49 -> 3 ->
        intermediate_high, >=3.5 -> 4 -> high, <1.5 -> 1 -> low. Same stratum,
        floors a caller can actually reach.
        """
        score = _round_half_up_int(round(mean * 100), 100)
        assert resolve_band(float(score), MEAN_STRATUM_GRADE.bands)[0] == expected

    def test_ladder_is_stated_on_the_measures_own_grid(self):
        """Every floor is a reachable value of a precision-0 measure."""
        assert MEAN_STRATUM_GRADE.precision == 0
        floors = [band.at_least for band in MEAN_STRATUM_GRADE.bands.bands]
        assert floors == [None, 2, 3, 4]
        for floor in floors:
            if floor is not None:
                assert round(floor, MEAN_STRATUM_GRADE.precision) == floor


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
        assert result.audit.variable_grades == expected_grades
        assert_value(result, MEAN_KEY, float(expected_score))
        assert_band(result, MEAN_KEY, expected_level, MEAN_THRESHOLDS)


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
        records = assert_warning(result, "cut_off_provenance")
        assert len(records) == 1
        assert "650 ng/L" in records[0].message
        assert "COMPERA" in records[0].message

    def test_away_from_data_derived_cutoff_is_silent(self, calculator):
        """1500 ng/L is far from 650, and `intermediate_high` has no range overlap."""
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


class TestMortalityRangeOverlap:
    """Sec 6.2.7 prints overlapping mortality ranges for two of the strata.

    "The observed 1-year mortality rates in the four risk strata were 0-3%, 2-7%,
    9-19%, and >20%, respectively." The first two intervals overlap, so the range
    attached to a low or intermediate-low patient cannot tell those strata apart.
    That is a gap in the source, and the envelope discloses it (design §9.2).
    """

    @pytest.fixture
    def calculator(self):
        return PahRisk4StrataCalculator()

    def test_only_low_and_intermediate_low_ranges_overlap(self):
        assert set(_overlapping_mortality_levels("low")) == {"intermediate_low"}
        assert set(_overlapping_mortality_levels("intermediate_low")) == {"low"}
        assert _overlapping_mortality_levels("intermediate_high") == []
        assert _overlapping_mortality_levels("high") == []

    def test_the_range_table_matches_the_printed_strings(self):
        """The bounds and the prose cannot drift apart."""
        assert MORTALITY_RANGE_PCT == {
            "low": (0.0, 3.0),
            "intermediate_low": (2.0, 7.0),
            "intermediate_high": (9.0, 19.0),
            "high": (20.0, None),
        }
        assert set(MORTALITY_RANGE_PCT) == set(MORTALITY_BY_LEVEL)

    def test_intermediate_low_discloses_the_overlap(self, calculator):
        result = calculator.calculate(_params(3, 2, 2))  # total 7 -> stratum 2
        assert_band(result, MEAN_KEY, "intermediate_low", MEAN_THRESHOLDS)
        records = assert_warning(result, "guideline_gap")
        assert len(records) == 1
        assert "0-3%" in records[0].message
        assert "2-7%" in records[0].message

    def test_high_and_intermediate_high_are_silent_about_the_overlap(self, calculator):
        for grades in ((4, 4, 4), (3, 2, 3)):
            result = calculator.calculate(_params(*grades))
            assert not [w for w in result.warnings if w.code == "guideline_gap"]


# ── Result envelope ──────────────────────────────────────────────────────────

class TestMeasureDeclarations:
    """What the base assembles from, pinned as data rather than as behaviour."""

    @pytest.fixture
    def calculator(self):
        return PahRisk4StrataCalculator()

    def test_both_measures_are_declared(self, calculator):
        assert calculator.measures == (MEAN_STRATUM_GRADE, ESTIMATED_1Y_MORTALITY_PCT)
        assert calculator.headline == MEAN_KEY

    def test_mean_measure_identity(self):
        assert MEAN_STRATUM_GRADE.unit == "points"
        assert MEAN_STRATUM_GRADE.direction == "higher_is_worse"
        assert MEAN_STRATUM_GRADE.horizon == "1y"
        assert MEAN_STRATUM_GRADE.outcome == "all_cause_mortality"
        assert MEAN_STRATUM_GRADE.precision == 0

    def test_mortality_measure_is_not_applicable_and_explains_its_null(self):
        """Design §5.4: a measure that cannot produce a number states why.

        The Task 8 ladder sweep, pinned so the search is not re-run: the four
        COMPERA 2.0 one-year rates are printed by exactly one `ehac237` node,
        the Sec 6.2.7 chunk `chk_054_04_17dd652d` - "The observed 1-year
        mortality rates in the four risk strata were 0-3%, 2-7%, 9-19%, and
        >20%, respectively." They are overlapping observed ranges (2.5% sits in
        the low and intermediate-low ranges; 8% in neither), not ascending
        floors, so they cannot band this measure; `tbl_ehac237-T18` prints no
        mortality column. Positive control: the three-strata table
        `tbl_ehac237-T16` does print clean cut-offs ("<5%", "5-20%", ">20%"),
        and `pah_risk_3strata` bands its mortality measure on them.
        """
        assert ESTIMATED_1Y_MORTALITY_PCT.unit == "percent"
        assert ESTIMATED_1Y_MORTALITY_PCT.precision == 1
        assert ESTIMATED_1Y_MORTALITY_PCT.bands is NOT_APPLICABLE
        assert ESTIMATED_1Y_MORTALITY_PCT.null_reason == _MORTALITY_NULL_REASON

    def test_only_the_banded_measure_declares_its_actions(self):
        """Task 29's action pass found two threshold-attached actions.

        `fig_ehac237-f9` at follow-up: "Risk (4 strata) (Table 18) — Low -> Continue
        initial therapy (Class I); Intermediate-low -> Add PRA (Class IIa) OR Switch
        from PDE5i to sGCs (Class IIb); Intermediate-high or high -> Add i.v. or s.c.
        PCA and/or evaluate for lung transplantation (Class IIa)". `tbl_ehac237-T20`
        lists "ESC/ERS high risk" under lung-transplant Listing. The Low and
        Intermediate-low rows are ranges or ceilings and have no `at_least` form
        (design §7). The mortality measure is `NOT_APPLICABLE` and declares none.
        """
        by_key = {measure.key: measure for measure in PahRisk4StrataCalculator.measures}
        assert [
            (a.at_least, a.source) for a in by_key["mean_stratum_grade"].actions
        ] == [(3, "fig_ehac237-f9"), (4, "tbl_ehac237-T20")]
        assert by_key["estimated_1y_mortality_pct"].actions is None

    def test_guideline_is_anchored_to_table_18(self, calculator):
        guideline = calculator.guideline
        assert guideline.episode == "ehac237"
        assert guideline.definition == "tbl_ehac237-T18"
        assert guideline.bands.startswith("tbl_ehac237-T18")
        # The 2026-12-24 verification put the two disclosures that matter into the
        # field a caller reads: the footnote's rounding wording (which this module
        # departs from, deliberately) and where the mortality ranges are printed.
        assert "rounding to the next integer" in guideline.bands
        assert "0-3%, 2-7%, 9-19%, >20%" in guideline.bands
        assert "chk_054_04_17dd652d" in guideline.bands
        # Task 29: T18 prints the points assigned per stratum and the rounding rule,
        # so it is both the definition and the bands node. No recommendation table
        # assigns a class to the score itself; the nodes attaching clinical actions to
        # these strata are `fig_ehac237-f9` and `tbl_ehac237-T20`.
        assert guideline.recommendation.startswith("fig_ehac237-f9")
        assert "no recommendation class assigned to the score itself" in guideline.recommendation


class TestEnvelopeShape:
    """The shape every migrated calculator must produce (design §17.2)."""

    PUBLISHED = {
        "who_functional_class": 3,
        "six_minute_walk_distance_m": 380,
        "nt_probnp_ng_l": 800,
    }

    @pytest.fixture
    def calculator(self):
        return PahRisk4StrataCalculator()

    def test_the_unused_biomarker_twin_is_not_ledged_and_nothing_else_is_absent(
        self, calculator
    ):
        """Design §6.2, decision H, pinned on the model with nothing to echo.

        All three Table 18 variables are required and `check_exactly_one_biomarker`
        takes exactly one of the pair, so on every valid call the only absent field
        is the twin the model did not use — the same shape as RCRI's creatinine
        pair, and excluded by the same ruling. `pah_risk_4strata` therefore declares
        no `considered_absent` candidates and its ledger carries no `not_supplied`
        row: there is no partial-input design in this model to disclose.
        """
        result = calculator.calculate(self.PUBLISHED)

        assert [v.field for v in result.variables] == [
            "who_functional_class",
            "six_minute_walk_distance_m",
            "nt_probnp_ng_l",
        ]
        assert {v.state for v in result.variables} == {"supplied"}

    def test_result_is_a_risk_result(self, calculator):
        result = calculator.calculate(self.PUBLISHED)
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "pah_risk_4strata"
        assert set(result.model_dump().keys()) == {
            "calculator_id", "provenance", "guideline", "headline", "scores",
            "variables", "audit", "assumptions", "warnings",
        }

    def test_headline_is_the_stratum_on_every_call(self, calculator):
        for grades in ((1, 1, 1), (3, 2, 3), (4, 4, 4)):
            assert_headline(calculator.calculate(_params(*grades)), MEAN_KEY)

    def test_both_measures_are_present_and_unique(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [measure.key for measure in calculator.calculate(self.PUBLISHED).scores]
        assert len(keys) == len(set(keys)) == 2
        assert set(keys) == {MEAN_KEY, MORTALITY_KEY}

    def test_mean_measure_carries_its_own_unit_horizon_and_outcome(self, calculator):
        measure = get_measure(calculator.calculate(self.PUBLISHED), MEAN_KEY)
        assert measure.label == MEAN_STRATUM_GRADE.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "1y"
        assert measure.outcome == "all_cause_mortality"

    def test_mortality_measure_is_always_null_with_its_reason(self, calculator):
        """Sec 6.2.7 reports a range per stratum, so there is no value to report.

        The band triple is null with the value, the interpretation names the
        reason (design §8.2), and the published range survives in the audit
        payload. The null measure never displaces the headline.
        """
        result = calculator.calculate(self.PUBLISHED)
        measure = get_measure(result, MORTALITY_KEY)
        assert_value(result, MORTALITY_KEY, None)
        assert_no_band(result, MORTALITY_KEY)
        assert measure.interpretation == (
            f"{measure.label}: not available — {_MORTALITY_NULL_REASON}."
        )
        assert result.audit.mortality_pct_range == "9-19"
        assert_headline(result, MEAN_KEY)
        assert get_measure(result, MEAN_KEY).value is not None

    def test_no_standing_warning_because_no_measure_is_unbanded_by_gap(self, calculator):
        """`NOT_APPLICABLE` is silent; only `NoBandsPublished` earns §6.6's warning."""
        result = calculator.calculate(_params(4, 4, 4))
        assert not [w for w in result.warnings if w.code == "no_published_risk_categories"]

    def test_the_unrounded_mean_stays_in_audit(self, calculator):
        """The measure value is the integer stratum; the fraction is audit copy."""
        result = calculator.calculate(_params(3, 2, 3))
        assert_value(result, MEAN_KEY, 3.0)
        assert result.audit.mean_score == _round_half_up_2dp(8, 3) == 2.67
