"""Tests for the modified long QT syndrome diagnostic score (2022 ESC Table 10).

Every point value comes from `tbl_ehac262-T10`. The diagnostic rule (QTc
>=480 ms or score >3) comes from the same section's prose, chunk
`chk_055_02_e97522ca`. The Schwartz probability bands (<=1 low, 1.5-3
intermediate, >=3.5 high) come from the 1993 primary paper
(Schwartz PJ et al., Circulation 1993;88:782-4, PMID 8339437).

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1). The total is the `lqts_diagnostic_points` measure and its
probability band is that measure's band; `lqts_probability` is deleted because
it was a verbatim duplicate of the band (audit defect 7). The per-row breakdown
and the four rule booleans are `LqtsDiagnosticScoreAudit` fields, and the five
free-prose notes are coded warnings (design §9.2).
"""

from itertools import product

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.lqts_diagnostic_score import (
    BOOLEAN_ROWS,
    CRITERION_KEYS,
    LQTS_DIAGNOSTIC_POINTS,
    MAX_SCORE,
    POINTS,
    SyncopeCategory,
    LqtsDiagnosticScoreAudit,
    LqtsDiagnosticScoreCalculator,
    LqtsDiagnosticScoreInput,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.warning_codes import WARNING_CODES
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_value,
    assert_warning,
    get_measure,
)

# The one measure this calculator declares (design §13), and the ladder floors
# Appendix A fixes for it: `low`/None · `intermediate`/1.5 · `high`/3.5, stated
# on this measure's 1 dp grid (design §6.3).
POINTS_KEY = "lqts_diagnostic_points"
BANDS = [1.5, 3.5]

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

    def test_description_does_not_promise_the_deleted_field(self, calculator):
        """`lqts_probability` is gone, so the discovery text cannot point at it.

        The band slugs stay in the description because they are still what the
        measure's `band` reports; only the field name is forbidden.
        """
        assert "lqts_probability" not in calculator.description
        assert "risk_level" not in calculator.description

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
        scored = [key for key in qtc_rows if result.audit.criteria_points[key] > 0]
        assert scored == ([] if expected_key is None else [expected_key])
        if expected_key is not None:
            assert result.audit.criteria_points[expected_key] == POINTS[expected_key]

    def test_qtc_rows_never_sum(self, calculator):
        """A common implementation error would add the rows: up to 6.5 points."""
        for qtc_ms, sex in product([455.0, 470.0, 490.0], ["male", "female"]):
            result = calculator.calculate(make_input(qtc_ms=qtc_ms, sex=sex))
            assert get_measure(result, POINTS_KEY).value <= POINTS["qtc_ge_480_ms"]

    def test_recovery_row_is_additive_to_resting_qtc(self, calculator):
        """The 4th-minute-of-recovery row is a different measurement."""
        result = calculator.calculate(
            make_input(qtc_ms=490.0, qtc_ge_480_in_fourth_minute_of_recovery=True)
        )
        assert result.audit.criteria_points["qtc_ge_480_ms"] == 3.5
        assert result.audit.criteria_points["qtc_ge_480_ms_fourth_minute_recovery"] == 1.0
        assert_value(result, POINTS_KEY, 4.5)


class TestCriteria:
    """Each Table 10 row alone yields exactly its published point value."""

    @pytest.mark.parametrize("field", _BOOLEAN_FIELDS)
    def test_boolean_row_alone(self, calculator, field):
        result = calculator.calculate(make_input(**{field: True}))
        key = BOOLEAN_ROWS[field]
        assert_value(result, POINTS_KEY, POINTS[key])
        nonzero = [k for k, v in result.audit.criteria_points.items() if v > 0]
        assert nonzero == [key]

    def test_syncope_with_stress_alone(self, calculator):
        result = calculator.calculate(make_input(syncope="with_stress"))
        assert_value(result, POINTS_KEY, 2.0)
        assert result.audit.criteria_points["syncope_with_stress"] == 2.0
        assert result.audit.criteria_points["syncope_without_stress"] == 0.0

    def test_syncope_without_stress_alone(self, calculator):
        result = calculator.calculate(make_input(syncope="without_stress"))
        assert_value(result, POINTS_KEY, 1.0)
        assert result.audit.criteria_points["syncope_without_stress"] == 1.0
        assert result.audit.criteria_points["syncope_with_stress"] == 0.0

    def test_syncope_states_are_mutually_exclusive(self, calculator):
        """One syncope can never score 3.0."""
        for syncope in ("none", "with_stress", "without_stress"):
            result = calculator.calculate(make_input(syncope=syncope))
            assert get_measure(result, POINTS_KEY).value <= 2.0

    def test_every_row_at_once_reaches_the_maximum(self, calculator):
        data = make_input(
            {"qtc_ms": 520.0, "syncope": "with_stress"},
            **{field: True for field in _BOOLEAN_FIELDS},
        )
        result = calculator.calculate(data)
        assert get_measure(result, POINTS_KEY).value == MAX_SCORE == 16.0

    def test_criteria_keys_are_in_table_order(self, calculator):
        result = calculator.calculate(make_input())
        assert tuple(result.audit.criteria_points.keys()) == CRITERION_KEYS
        assert len(CRITERION_KEYS) == 13

    def test_no_row_is_unaccounted_for(self, calculator):
        """Every Table 10 row has a point value, and every value is a multiple of 0.5."""
        assert set(POINTS) == set(CRITERION_KEYS)
        for value in POINTS.values():
            assert (value * 2) == int(value * 2)


class TestProbabilityBands:
    """Schwartz bands: <=1 low, 1.5-3 intermediate, >=3.5 high.

    The deleted `lqts_probability` field and the deleted `_get_risk_level` are
    now the band of the one measure, so every case pins the band and the ladder
    that produced it (design §17.1).
    """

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
        assert_band(result, POINTS_KEY, expected, BANDS)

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
        assert_value(result, POINTS_KEY, score)
        assert_band(result, POINTS_KEY, expected, BANDS)

    def test_a_value_on_a_rung_floor_takes_that_rung(self, calculator):
        """`at_least` is inclusive on the 1 dp grid (design §6.3, Review Focus 2).

        1.5 is `intermediate` and 3.5 is `high`, and the grid point below each
        floor stays on the rung under it. The reachable totals are multiples of
        0.5, so 1.0 / 1.5 and 3.0 / 3.5 are the real neighbours here - the
        generated boundary test steps the declared 0.1 grid as well.
        """
        on_the_floor = make_input(
            notched_t_wave_in_three_leads=True, low_heart_rate_for_age=True
        )
        under_it = make_input(notched_t_wave_in_three_leads=True)
        assert_band(calculator.calculate(on_the_floor), POINTS_KEY, "intermediate", BANDS)
        assert_band(calculator.calculate(under_it), POINTS_KEY, "low", BANDS)

        at_high = make_input(pathogenic_mutation=True)
        under_high = make_input(qtc_ms=470.0, syncope="without_stress")
        assert_band(calculator.calculate(at_high), POINTS_KEY, "high", BANDS)
        assert_band(calculator.calculate(under_high), POINTS_KEY, "intermediate", BANDS)


class TestEscDiagnosticRule:
    """2022 ESC Sec 7.2.2: QTc >=480 ms OR score >3 supports a clinical diagnosis.

    The four rule booleans are audit fields now: they are judgements on the
    total under rules that are not the probability ladder, so the envelope has
    no band for them (design §13).
    """

    def test_qtc_route_only(self, calculator):
        """QTc 480 alone is 3.5 points, so both routes happen to hold."""
        result = calculator.calculate(make_input(qtc_ms=480.0))
        assert result.audit.meets_qtc_criterion is True
        assert result.audit.meets_score_criterion is True
        assert result.audit.clinical_diagnosis_supported is True

    def test_score_route_without_qtc(self, calculator):
        """A pathogenic mutation carries the diagnosis independent of QT duration."""
        result = calculator.calculate(make_input(pathogenic_mutation=True))
        assert result.audit.meets_qtc_criterion is False
        assert result.audit.meets_score_criterion is True
        assert result.audit.clinical_diagnosis_supported is True

    def test_score_exactly_three_does_not_meet_the_rule(self, calculator):
        """The rule is strictly >3."""
        result = calculator.calculate(make_input(qtc_ms=470.0, syncope="without_stress"))
        assert_value(result, POINTS_KEY, 3.0)
        assert result.audit.meets_score_criterion is False
        assert result.audit.genetic_testing_indicated is True
        assert result.audit.clinical_diagnosis_supported is False

    def test_neither_route(self, calculator):
        result = calculator.calculate(make_input(qtc_ms=470.0))
        assert_value(result, POINTS_KEY, 2.0)
        assert result.audit.meets_score_criterion is False
        assert result.audit.meets_qtc_criterion is False
        assert result.audit.clinical_diagnosis_supported is False
        assert result.audit.genetic_testing_indicated is False

    def test_genetic_testing_threshold_is_inclusive(self, calculator):
        result = calculator.calculate(make_input(torsade_de_pointes=True, low_heart_rate_for_age=True))
        assert_value(result, POINTS_KEY, 2.5)
        assert result.audit.genetic_testing_indicated is False

    def test_the_band_does_not_encode_the_diagnostic_rule(self, calculator):
        """A total of 3.0 is `intermediate` probability and fails the ESC rule.

        The band and the rule are different questions, which is why the rule
        stays in audit rather than being folded into the rung.
        """
        result = calculator.calculate(make_input(qtc_ms=470.0, syncope="without_stress"))
        assert_band(result, POINTS_KEY, "intermediate", BANDS)
        assert result.audit.clinical_diagnosis_supported is False


class TestExhaustiveEnumeration:
    """The reachable grid: every multiple of 0.5 from 0 to 16, no gaps."""

    def test_reachable_set_is_every_half_point_0_to_16(self, calculator):
        seen = {
            get_measure(calculator.calculate(data), POINTS_KEY).value
            for data in all_inputs()
        }
        assert seen == {round(0.5 * i, 1) for i in range(0, 33)}

    def test_criteria_points_sum_to_score_and_bands_are_exhaustive(self, calculator):
        for data in all_inputs():
            result = calculator.calculate(data)
            score = get_measure(result, POINTS_KEY).value
            assert round(sum(result.audit.criteria_points.values()), 1) == score
            assert 0.0 <= score <= MAX_SCORE
            assert get_measure(result, POINTS_KEY).band in ("low", "intermediate", "high")
            assert get_measure(result, POINTS_KEY).band_thresholds == BANDS

    def test_probability_band_matches_the_numeric_bands(self, calculator):
        for data in all_inputs():
            result = calculator.calculate(data)
            score = get_measure(result, POINTS_KEY).value
            if score <= 1.0:
                expected = "low"
            elif score <= 3.0:
                expected = "intermediate"
            else:
                expected = "high"
            assert get_measure(result, POINTS_KEY).band == expected


class TestWarnings:
    """The five notes, now coded records rather than free prose (design §9.2)."""

    def test_bazett_warning_always_present(self, calculator):
        for data in list(all_inputs())[:20]:
            warnings = assert_warning(calculator.calculate(data), "measurement_convention_assumed")
            assert any("Bazett" in warning.message for warning in warnings)

    def test_female_borderline_qtc_warns(self, calculator):
        result = calculator.calculate(make_input(sex="female", qtc_ms=455.0))
        warnings = assert_warning(result, "criterion_limited_by_input")
        assert any("'in males' only" in warning.message for warning in warnings)

    def test_male_borderline_qtc_does_not_warn(self, calculator):
        result = calculator.calculate(make_input(sex="male", qtc_ms=455.0))
        assert not any(
            "'in males' only" in warning.message for warning in result.warnings
        )

    def test_female_non_borderline_qtc_does_not_warn(self, calculator):
        result = calculator.calculate(make_input(sex="female", qtc_ms=470.0))
        assert not any(
            "'in males' only" in warning.message for warning in result.warnings
        )

    def test_score_exactly_three_warns_about_the_threshold_split(self, calculator):
        result = calculator.calculate(make_input(qtc_ms=470.0, syncope="without_stress"))
        warnings = assert_warning(result, "boundary_is_exclusive")
        assert any("exactly 3.0" in warning.message for warning in warnings)

    def test_score_above_three_without_qtc_warns(self, calculator):
        result = calculator.calculate(make_input(pathogenic_mutation=True))
        warnings = assert_warning(result, "diagnosis_without_confirming_measurement")
        assert any("resting QTc is below 480 ms" in warning.message for warning in warnings)

    def test_mutation_carries_its_own_note(self, calculator):
        result = calculator.calculate(make_input(pathogenic_mutation=True))
        warnings = assert_warning(result, "genetic_finding_implications")
        assert any(
            "A pathogenic mutation is present (3.5 points)" in warning.message
            for warning in warnings
        )

    def test_clean_patient_has_only_the_bazett_warning(self, calculator):
        result = calculator.calculate(make_input())
        assert len(result.warnings) == 1
        assert_warning(result, "measurement_convention_assumed")

    def test_every_warning_is_a_registered_code_and_message_pair(self, calculator):
        for data in (
            make_input(),
            make_input(qtc_ms=470.0, syncope="without_stress"),
            make_input(sex="female", qtc_ms=455.0),
            make_input(pathogenic_mutation=True),
        ):
            result = calculator.calculate(data)
            assert all(warning.code and warning.message for warning in result.warnings)
            assert {warning.code for warning in result.warnings} <= WARNING_CODES
        assert {w.code for w in calculator.calculate(make_input()).warnings} == {
            "measurement_convention_assumed"
        }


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
        assert_value(result, POINTS_KEY, 8.0)
        assert_band(result, POINTS_KEY, "high", BANDS)
        assert result.audit.meets_score_criterion is True
        assert result.audit.meets_qtc_criterion is True
        assert result.audit.clinical_diagnosis_supported is True
        assert result.audit.genetic_testing_indicated is True


class TestMeasureDeclarations:
    """What the base assembles from, pinned as data rather than as behaviour.

    The identity fields are the Appendix A row for `lqts_diagnostic_score`:
    `lqts_diagnostic_points`, `not_time_indexed`, precision 1, ladder
    `low`/None · `intermediate`/1.5 · `high`/3.5.
    """

    def test_the_one_measure_is_declared(self, calculator):
        assert calculator.measures == (LQTS_DIAGNOSTIC_POINTS,)
        assert calculator.headline == POINTS_KEY

    def test_measure_identity(self):
        assert LQTS_DIAGNOSTIC_POINTS.unit == "points"
        assert LQTS_DIAGNOSTIC_POINTS.direction == "higher_is_worse"
        assert LQTS_DIAGNOSTIC_POINTS.horizon == "not_time_indexed"
        assert LQTS_DIAGNOSTIC_POINTS.outcome == "long_qt_syndrome"
        assert LQTS_DIAGNOSTIC_POINTS.precision == 1

    def test_ladder_is_the_published_probability_bands(self):
        """Floors 1.5 and 3.5, on the grid the measure reports (design §6.3)."""
        rungs = LQTS_DIAGNOSTIC_POINTS.bands.bands
        assert [(band.slug, band.at_least) for band in rungs] == [
            ("low", None),
            ("intermediate", 1.5),
            ("high", 3.5),
        ]

    def test_the_diagnostic_threshold_is_a_graded_action(self):
        """The 2026-12-24 verification found the graded row this module had missed.

        Recommendation Table 41 (`tbl_ehac262-ILT41`, Class I, Level C) makes the
        score's own threshold a condition of a diagnosis, which is exactly what an
        `Action` carries: the guideline says the score >3 establishes LQTS. The
        genetic-testing referral threshold stays an audit boolean - no node keys it
        to a total of this score.
        """
        (action,) = LQTS_DIAGNOSTIC_POINTS.actions
        assert (action.at_least, action.clazz, action.level) == (3.5, "I", "C")
        assert action.source == "tbl_ehac262-ILT41"

    def test_measure_declares_no_null_reason(self, calculator):
        """Every input is required, so the total always exists."""
        assert LQTS_DIAGNOSTIC_POINTS.null_reason is None
        assert get_measure(calculator.calculate(make_input()), POINTS_KEY).value is not None

    def test_guideline_is_anchored_to_table_10(self, calculator):
        guideline = calculator.guideline
        assert guideline.episode == "ehac262"
        assert guideline.definition == "tbl_ehac262-T10"
        # Task 29 split the two floors. T10 publishes the criteria and their point
        # values only — the score-interpretation rows are not in the node — so it is
        # the definition node. The upper floor IS stated by the guideline:
        # `chk_055_02_e97522ca`, "a QTc >=480 ms or a LQTS risk score >3
        # (ehac262-T10) for clinical diagnosis", which is the `high` rung at 3.5 on
        # this measure's 0.5 grid. The `intermediate` floor at 1.5 is printed by no
        # node in the episode, so `primary_publication` carries the 1993 paper for
        # that half (design §16 step 5).
        bands = guideline.bands
        assert bands.startswith("chk_055_02_e97522ca")
        # Task 6: the payload states the split too - the ESC-printed rung and the
        # one that comes from the 1993 scale.
        assert "prints one number for this score" in bands
        assert "'a LQTS risk score >3'" in bands
        assert "The `intermediate` floor at 1.5 is printed by no node" in bands
        assert "modified Schwartz scale" in bands
        assert "The graded form of the >3 rule is tbl_ehac262-ILT41" in bands
        assert guideline.recommendation.startswith("tbl_ehac262-ILT41")
        assert "Class I, Level C" in guideline.recommendation
        assert "PMID 8339437" in guideline.primary_publication


class TestEnvelopeShape:
    """The shape every migrated calculator must produce (design §17.2)."""

    def test_result_is_a_risk_result(self, calculator):
        result = calculator.calculate(make_input())
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "lqts_diagnostic_score"
        assert set(result.model_dump().keys()) == {
            "calculator_id", "provenance", "guideline", "headline", "scores",
            "variables", "audit", "assumptions", "warnings",
        }

    def test_headline_is_the_points_measure_on_every_call(self, calculator):
        for score in (0.0, 3.0, 8.0, 16.0):
            assert_headline(calculator.calculate(_input_for_score(score)), POINTS_KEY)

    def test_exactly_one_measure_is_emitted(self, calculator):
        keys = [measure.key for measure in calculator.calculate(make_input()).scores]
        assert keys == [POINTS_KEY]

    def test_audit_is_the_row_breakdown_and_the_rule_booleans(self, calculator):
        result = calculator.calculate(make_input(pathogenic_mutation=True))
        assert isinstance(result.audit, LqtsDiagnosticScoreAudit)
        assert result.audit.model_dump() == {
            "criteria_points": {key: 0.0 for key in CRITERION_KEYS}
            | {"pathogenic_mutation": 3.5},
            "meets_score_criterion": True,
            "meets_qtc_criterion": False,
            "clinical_diagnosis_supported": True,
            "genetic_testing_indicated": True,
        }

    def test_no_deleted_field_survives_anywhere(self, calculator):
        """`lqts_probability` was a duplicate of the band (audit defect 7)."""
        dumped = calculator.calculate(make_input(qtc_ms=480.0)).model_dump()
        assert "lqts_probability" not in dumped
        assert "score" not in dumped
        assert "score_type" not in dumped
        assert "risk_level" not in dumped

    def test_interpretation_is_the_generated_sentence(self, calculator):
        """Design §8.2's ladder template; no proximity clause at 8.0 (§8.3)."""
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
        assert get_measure(result, POINTS_KEY).interpretation == (
            "Modified long QT syndrome diagnostic score: 8.0 points — high. LQTS is "
            "diagnosed - no further scoring is needed to call the diagnosis - when "
            "the score exceeds 3."
        )

    def test_value_on_a_rung_floor_emits_no_proximity_clause(self, calculator):
        """§8.3: 3.5 is exactly the `high` floor, so there is no "just
        above/below" to say; `band_thresholds` plus `band` carry the fact."""
        measure = get_measure(
            calculator.calculate(make_input(pathogenic_mutation=True)), POINTS_KEY
        )
        assert measure.interpretation == (
            "Modified long QT syndrome diagnostic score: 3.5 points — high. LQTS is "
            "diagnosed - no further scoring is needed to call the diagnosis - when "
            "the score exceeds 3."
        )

    def test_no_proximity_clause_is_reachable_on_the_half_point_grid(self, calculator):
        """Every reachable total is a multiple of 0.5 and every floor is a
        multiple of 0.5, so a value is either ON a floor or >= 0.5 away from it
        - further than the 0.1 x 2.0 proximity window (design §8.3)."""
        for data in all_inputs():
            measure = get_measure(calculator.calculate(data), POINTS_KEY)
            assert "sits just" not in measure.interpretation

    def test_no_assumptions_are_recorded(self, calculator):
        """Every input is required, nothing is defaulted or imputed, and no
        context-keyed ladder exists, so there is nothing to record (design §9.3)."""
        for data in (make_input(), make_input(pathogenic_mutation=True)):
            assert calculator.calculate(data).assumptions == []

    def test_values_are_reported_on_the_declared_grid(self, calculator):
        """The base rounds to 1 dp; every Table 10 total is already there."""
        for score in (0.5, 1.5, 3.5, 8.0):
            result = calculator.calculate(_input_for_score(score))
            assert get_measure(result, POINTS_KEY).value == score


# ── Helper: build an input that lands on a chosen total ──────────────────────

# Rows that can be switched on independently of each other, with the point
# value each adds: the eight boolean rows, the severe resting-QTc row (which
# excludes the other two QTc rows by construction) and the syncope enum.
_SCORE_ROWS: tuple[tuple[dict, float], ...] = tuple(
    ({field: True}, POINTS[BOOLEAN_ROWS[field]]) for field in _BOOLEAN_FIELDS
) + (
    ({"qtc_ms": 520.0}, POINTS["qtc_ge_480_ms"]),
    ({"syncope": "with_stress"}, POINTS["syncope_with_stress"]),
)


def _input_for_score(score: float) -> dict:
    """Input data whose LQTS diagnostic total is exactly `score`.

    Greedy over the row values, largest first. Every Table 10 value is a
    multiple of 0.5 and the two 0.5 rows make the half-point grid reachable, so
    every total from 0 to `MAX_SCORE` has a combination - which is what
    `test_reachable_set_is_every_half_point_0_to_16` proves independently.
    """
    assert 0.0 <= score <= MAX_SCORE
    assert round(score * 2) == score * 2

    remaining = score
    overrides: dict = {}
    for row, value in sorted(_SCORE_ROWS, key=lambda entry: -entry[1]):
        if value <= remaining + 1e-9:
            overrides.update(row)
            remaining = round(remaining - value, 1)
    if remaining > 1e-9:
        raise AssertionError(f"no row combination reaches {score}")
    return make_input(overrides)
