"""Tests for the modified long QT syndrome diagnostic score (2022 ESC Table 10).

Every point value comes from `tbl_ehac262-T10`. The diagnostic rule (QTc
>=480 ms or score >3) comes from the same section's prose, chunk
`chk_055_02_e97522ca`. The Schwartz probability bands (<=1 low, 1.5-3
intermediate, >=3.5 high) come from the 1993 primary paper
(Schwartz PJ et al., Circulation 1993;88:782-4, PMID 8339437).
"""

from itertools import product

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.lqts_diagnostic_score import (
    BOOLEAN_ROWS,
    CRITERION_KEYS,
    MAX_SCORE,
    POINTS,
    SyncopeCategory,
    LqtsDiagnosticScoreCalculator,
    LqtsDiagnosticScoreInput,
    LqtsDiagnosticScoreResult,
)
from cardioriskmcp.core.base import CalculatorResult


# A patient with nothing abnormal and a normal resting QTc.
BASELINE = {
    "sex": "male",
    "qtc_ms": 430.0,
    "qtc_ge_480_in_fourth_minute_of_recovery": False,
    "torsade_de_pointes": False,
    "t_wave_alternans": False,
    "notched_t_wave_in_three_leads": False,
    "low_heart_rate_for_age": False,
    "syncope": "none",
    "family_member_with_definite_lqts": False,
    "unexplained_scd_first_degree_under_30": False,
    "pathogenic_mutation": False,
}

# The eight plain boolean rows of Table 10.
_BOOLEAN_FIELDS = (
    "qtc_ge_480_in_fourth_minute_of_recovery",
    "torsade_de_pointes",
    "t_wave_alternans",
    "notched_t_wave_in_three_leads",
    "low_heart_rate_for_age",
    "family_member_with_definite_lqts",
    "unexplained_scd_first_degree_under_30",
    "pathogenic_mutation",
)


def make_input(overrides: dict | None = None, **extra_overrides) -> dict:
    """Baseline input with overrides applied."""
    return {**BASELINE, **(overrides or {}), **extra_overrides}


def all_inputs():
    """Every combination of the eight boolean rows, three syncope states, four
    resting-QTc bands and both sexes - 6144 patients."""
    for flags, syncope, qtc_ms, sex in product(
        product([False, True], repeat=len(_BOOLEAN_FIELDS)),
        ["none", "with_stress", "without_stress"],
        [430.0, 455.0, 470.0, 490.0],
        ["male", "female"],
    ):
        yield make_input(
            dict(zip(_BOOLEAN_FIELDS, flags)),
            syncope=syncope,
            qtc_ms=qtc_ms,
            sex=sex,
        )


@pytest.fixture
def calculator():
    return LqtsDiagnosticScoreCalculator()


class TestInputModel:
    """Tests for the LqtsDiagnosticScoreInput Pydantic model directly."""

    def test_valid_minimal_input(self):
        validated = LqtsDiagnosticScoreInput.model_validate(BASELINE)
        assert validated.qtc_ms == 430.0
        assert validated.syncope is SyncopeCategory.NONE

    @pytest.mark.parametrize("missing_field", sorted(BASELINE.keys()))
    def test_every_row_is_required(self, missing_field):
        """An unassessed row entered as absent; silently omitting a positive
        finding under-states the probability in exactly the patient the score
        exists to catch."""
        data = {k: v for k, v in BASELINE.items() if k != missing_field}
        with pytest.raises(ValidationError):
            LqtsDiagnosticScoreInput.model_validate(data)

    @pytest.mark.parametrize("qtc_ms", [199, 150, 0, 801, 1200])
    def test_qtc_domain(self, qtc_ms):
        with pytest.raises(ValidationError):
            LqtsDiagnosticScoreInput.model_validate(make_input(qtc_ms=qtc_ms))

    @pytest.mark.parametrize("raw,expected", [("m", "male"), ("FEMALE", "female"), (" Male ", "male")])
    def test_sex_normalization(self, raw, expected):
        assert LqtsDiagnosticScoreInput.model_validate(make_input(sex=raw)).sex == expected

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("none", SyncopeCategory.NONE),
            ("with_stress", SyncopeCategory.WITH_STRESS),
            ("WITHOUT_STRESS", SyncopeCategory.WITHOUT_STRESS),
            ("  with_stress ", SyncopeCategory.WITH_STRESS),
            (SyncopeCategory.WITH_STRESS, SyncopeCategory.WITH_STRESS),
        ],
    )
    def test_syncope_normalization(self, raw, expected):
        assert LqtsDiagnosticScoreInput.model_validate(make_input(syncope=raw)).syncope is expected

    @pytest.mark.parametrize("raw", ["presyncope", "stress", "both", ""])
    def test_unknown_syncope_rejected_with_choices(self, raw):
        with pytest.raises(ValidationError) as exc_info:
            LqtsDiagnosticScoreInput.model_validate(make_input(syncope=raw))
        message = str(exc_info.value)
        assert "with_stress" in message and "without_stress" in message


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "lqts_diagnostic_score"

    def test_score_unit(self, calculator):
        assert calculator.score_unit == "points"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is LqtsDiagnosticScoreInput

    def test_description_states_it_is_diagnostic_not_prognostic(self, calculator):
        description = calculator.description
        assert "DIAGNOSTIC" in description
        assert "not their risk of sudden cardiac death" in description

    def test_description_states_both_esc_routes(self, calculator):
        description = calculator.description
        assert "QTc >=480 ms" in description
        assert "score >3" in description

    def test_schema_lists_every_row(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert set(BASELINE) <= set(properties)


class TestQtcBanding:
    """The three resting-QTc rows are alternatives; only one can score."""

    @pytest.mark.parametrize(
        ("qtc_ms", "sex", "expected_key"),
        [
            (200.0, "male", None),
            (449.0, "male", None),
            (449.9, "male", None),
            (450.0, "male", "qtc_450_to_459_ms_male"),
            (455.0, "male", "qtc_450_to_459_ms_male"),
            (459.0, "male", "qtc_450_to_459_ms_male"),
            (459.9, "male", "qtc_450_to_459_ms_male"),
            (460.0, "male", "qtc_460_to_479_ms"),
            (470.0, "male", "qtc_460_to_479_ms"),
            (479.0, "male", "qtc_460_to_479_ms"),
            (479.9, "male", "qtc_460_to_479_ms"),
            (480.0, "male", "qtc_ge_480_ms"),
            (600.0, "male", "qtc_ge_480_ms"),
            (450.0, "female", None),
            (455.0, "female", None),
            (459.9, "female", None),
            (460.0, "female", "qtc_460_to_479_ms"),
            (480.0, "female", "qtc_ge_480_ms"),
        ],
    )
    def test_single_qtc_row(self, calculator, qtc_ms, sex, expected_key):
        result = calculator.calculate(make_input(qtc_ms=qtc_ms, sex=sex))
        qtc_rows = [
            "qtc_ge_480_ms",
            "qtc_460_to_479_ms",
            "qtc_450_to_459_ms_male",
        ]
        scored = [key for key in qtc_rows if result.criteria_points[key] > 0]
        assert scored == ([] if expected_key is None else [expected_key])
        if expected_key is not None:
            assert result.criteria_points[expected_key] == POINTS[expected_key]

    def test_qtc_rows_never_sum(self, calculator):
        """A common implementation error would add the rows: up to 6.5 points."""
        for qtc_ms, sex in product([455.0, 470.0, 490.0], ["male", "female"]):
            result = calculator.calculate(make_input(qtc_ms=qtc_ms, sex=sex))
            assert result.score <= POINTS["qtc_ge_480_ms"]

    def test_recovery_row_is_additive_to_resting_qtc(self, calculator):
        """The 4th-minute-of-recovery row is a different measurement."""
        result = calculator.calculate(
            make_input(qtc_ms=490.0, qtc_ge_480_in_fourth_minute_of_recovery=True)
        )
        assert result.criteria_points["qtc_ge_480_ms"] == 3.5
        assert result.criteria_points["qtc_ge_480_ms_fourth_minute_recovery"] == 1.0
        assert result.score == 4.5


class TestCriteria:
    """Each Table 10 row alone yields exactly its published point value."""

    @pytest.mark.parametrize("field", _BOOLEAN_FIELDS)
    def test_boolean_row_alone(self, calculator, field):
        result = calculator.calculate(make_input(**{field: True}))
        key = BOOLEAN_ROWS[field]
        assert result.score == POINTS[key]
        nonzero = [k for k, v in result.criteria_points.items() if v > 0]
        assert nonzero == [key]

    def test_syncope_with_stress_alone(self, calculator):
        result = calculator.calculate(make_input(syncope="with_stress"))
        assert result.score == 2.0
        assert result.criteria_points["syncope_with_stress"] == 2.0
        assert result.criteria_points["syncope_without_stress"] == 0.0

    def test_syncope_without_stress_alone(self, calculator):
        result = calculator.calculate(make_input(syncope="without_stress"))
        assert result.score == 1.0
        assert result.criteria_points["syncope_without_stress"] == 1.0
        assert result.criteria_points["syncope_with_stress"] == 0.0

    def test_syncope_states_are_mutually_exclusive(self, calculator):
        """One syncope can never score 3.0."""
        for syncope in ("none", "with_stress", "without_stress"):
            result = calculator.calculate(make_input(syncope=syncope))
            assert result.score <= 2.0

    def test_every_row_at_once_reaches_the_maximum(self, calculator):
        data = make_input(
            {"qtc_ms": 520.0, "syncope": "with_stress"},
            **{field: True for field in _BOOLEAN_FIELDS},
        )
        result = calculator.calculate(data)
        assert result.score == MAX_SCORE == 16.0

    def test_criteria_keys_are_in_table_order(self, calculator):
        result = calculator.calculate(make_input())
        assert tuple(result.criteria_points.keys()) == CRITERION_KEYS
        assert len(CRITERION_KEYS) == 13

    def test_no_row_is_unaccounted_for(self, calculator):
        """Every Table 10 row has a point value, and every value is a multiple of 0.5."""
        assert set(POINTS) == set(CRITERION_KEYS)
        for value in POINTS.values():
            assert (value * 2) == int(value * 2)


class TestProbabilityBands:
    """Schwartz bands: <=1 low, 1.5-3 intermediate, >=3.5 high."""

    @pytest.mark.parametrize(
        ("data", "expected"),
        [
            ({}, "low"),
            ({"low_heart_rate_for_age": True}, "low"),  # 0.5
            ({"syncope": "without_stress"}, "low"),  # 1.0
            ({"qtc_ms": 455.0}, "low"),  # 1.0, male borderline row
            ({"t_wave_alternans": True}, "low"),  # 1.0
        ],
    )
    def test_low_and_boundary_values(self, calculator, data, expected):
        result = calculator.calculate(make_input(data))
        assert result.lqts_probability == expected
        assert result.risk_level == expected

    @pytest.mark.parametrize(
        ("overrides", "score", "expected"),
        [
            ({"notched_t_wave_in_three_leads": True, "low_heart_rate_for_age": True}, 1.5, "intermediate"),
            ({"torsade_de_pointes": True}, 2.0, "intermediate"),
            ({"qtc_ms": 470.0, "syncope": "without_stress"}, 3.0, "intermediate"),
            ({"qtc_ms": 480.0}, 3.5, "high"),
            ({"pathogenic_mutation": True}, 3.5, "high"),
            ({"qtc_ms": 520.0, "syncope": "with_stress"}, 5.5, "high"),
        ],
    )
    def test_band_boundaries(self, calculator, overrides, score, expected):
        result = calculator.calculate(make_input(overrides))
        assert result.score == score
        assert result.lqts_probability == expected
        assert result.risk_level == expected


class TestEscDiagnosticRule:
    """2022 ESC Sec 7.2.2: QTc >=480 ms OR score >3 supports a clinical diagnosis."""

    def test_qtc_route_only(self, calculator):
        """QTc 480 alone is 3.5 points, so both routes happen to hold."""
        result = calculator.calculate(make_input(qtc_ms=480.0))
        assert result.meets_qtc_criterion is True
        assert result.meets_score_criterion is True
        assert result.clinical_diagnosis_supported is True

    def test_score_route_without_qtc(self, calculator):
        """A pathogenic mutation carries the diagnosis independent of QT duration."""
        result = calculator.calculate(make_input(pathogenic_mutation=True))
        assert result.meets_qtc_criterion is False
        assert result.meets_score_criterion is True
        assert result.clinical_diagnosis_supported is True

    def test_score_exactly_three_does_not_meet_the_rule(self, calculator):
        """The rule is strictly >3."""
        result = calculator.calculate(make_input(qtc_ms=470.0, syncope="without_stress"))
        assert result.score == 3.0
        assert result.meets_score_criterion is False
        assert result.genetic_testing_indicated is True
        assert result.clinical_diagnosis_supported is False

    def test_neither_route(self, calculator):
        result = calculator.calculate(make_input(qtc_ms=470.0))
        assert result.score == 2.0
        assert result.meets_score_criterion is False
        assert result.meets_qtc_criterion is False
        assert result.clinical_diagnosis_supported is False
        assert result.genetic_testing_indicated is False

    def test_genetic_testing_threshold_is_inclusive(self, calculator):
        result = calculator.calculate(make_input(torsade_de_pointes=True, low_heart_rate_for_age=True))
        assert result.score == 2.5
        assert result.genetic_testing_indicated is False


class TestExhaustiveEnumeration:
    """The reachable grid: every multiple of 0.5 from 0 to 16, no gaps."""

    def test_reachable_set_is_every_half_point_0_to_16(self, calculator):
        seen = {calculator.calculate(data).score for data in all_inputs()}
        assert seen == {round(0.5 * i, 1) for i in range(0, 33)}

    def test_criteria_points_sum_to_score_and_bands_are_exhaustive(self, calculator):
        for data in all_inputs():
            result = calculator.calculate(data)
            assert round(sum(result.criteria_points.values()), 1) == result.score
            assert 0.0 <= result.score <= MAX_SCORE
            assert result.lqts_probability in ("low", "intermediate", "high")
            assert result.risk_level == result.lqts_probability

    def test_probability_band_matches_the_numeric_bands(self, calculator):
        for data in all_inputs():
            result = calculator.calculate(data)
            score = result.score
            if score <= 1.0:
                expected = "low"
            elif score <= 3.0:
                expected = "intermediate"
            else:
                expected = "high"
            assert result.lqts_probability == expected


class TestWarnings:
    def test_bazett_warning_always_present(self, calculator):
        for data in list(all_inputs())[:20]:
            result = calculator.calculate(data)
            assert any("Bazett" in w for w in result.warnings)

    def test_female_borderline_qtc_warns(self, calculator):
        result = calculator.calculate(make_input(sex="female", qtc_ms=455.0))
        assert any("'in males' only" in w for w in result.warnings)

    def test_male_borderline_qtc_does_not_warn(self, calculator):
        result = calculator.calculate(make_input(sex="male", qtc_ms=455.0))
        assert not any("'in males' only" in w for w in result.warnings)

    def test_female_non_borderline_qtc_does_not_warn(self, calculator):
        result = calculator.calculate(make_input(sex="female", qtc_ms=470.0))
        assert not any("'in males' only" in w for w in result.warnings)

    def test_score_exactly_three_warns_about_the_threshold_split(self, calculator):
        result = calculator.calculate(make_input(qtc_ms=470.0, syncope="without_stress"))
        assert any("exactly 3.0" in w for w in result.warnings)

    def test_score_above_three_without_qtc_warns(self, calculator):
        result = calculator.calculate(make_input(pathogenic_mutation=True))
        assert any("resting QTc is below 480 ms" in w for w in result.warnings)

    def test_mutation_carries_its_own_note(self, calculator):
        result = calculator.calculate(make_input(pathogenic_mutation=True))
        assert any("A pathogenic mutation is present (3.5 points)" in w for w in result.warnings)

    def test_clean_patient_has_only_the_bazett_warning(self, calculator):
        result = calculator.calculate(make_input())
        assert len(result.warnings) == 1


class TestPublishedWorkedExample:
    """A hand-checkable case against Table 10.

    24-year-old woman, QTc 495 ms, syncopal episode during a swimming race,
    T wave alternans, a daughter with a definite LQTS diagnosis and a brother
    who died suddenly at 27: 3.5 + 2.0 + 1.0 + 1.0 + 0.5 = 8.0 points - high
    probability, and both ESC diagnostic routes satisfied.
    """

    def test_eight_point_patient(self, calculator):
        result = calculator.calculate(
            make_input(
                sex="female",
                qtc_ms=495.0,
                t_wave_alternans=True,
                syncope="with_stress",
                family_member_with_definite_lqts=True,
                unexplained_scd_first_degree_under_30=True,
            )
        )
        assert result.score == 8.0
        assert result.lqts_probability == "high"
        assert result.meets_score_criterion is True
        assert result.meets_qtc_criterion is True
        assert result.clinical_diagnosis_supported is True
        assert result.genetic_testing_indicated is True


class TestResultShape:
    def test_result_is_a_calculator_result_subclass(self, calculator):
        result = calculator.calculate(make_input())
        assert isinstance(result, LqtsDiagnosticScoreResult)
        assert isinstance(result, CalculatorResult)

    def test_model_dump_keys(self, calculator):
        dumped = calculator.calculate(make_input()).model_dump()
        assert set(dumped) >= {
            "score",
            "score_type",
            "risk_level",
            "criteria_points",
            "lqts_probability",
            "meets_score_criterion",
            "meets_qtc_criterion",
            "clinical_diagnosis_supported",
            "genetic_testing_indicated",
            "warnings",
        }
