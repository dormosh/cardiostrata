"""Tests for the revised Geneva clinical prediction rule (2019 ESC PE Table 5).

Every expected value is derived from `tbl_ehz405-T5` - the item weights, the
three-level and two-level bands, and the confirmed-PE proportions quoted in
Sec 4.2 (chunk `chk_021_03_649a7d7a`).

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1). The two prevalence proportions were strings ("~10", "~30",
"~65", "~12", "~30") and are now the same numbers as measure values; the two
classification strings were fields (`three_level_probability`,
`two_level_classification`) and are now the bands of two measures, because the
envelope carries one band per measure (design §6.1).
"""

from itertools import product

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.geneva import (
    ITEM_KEYS,
    MAX_POINTS,
    GenevaAudit,
    GenevaCalculator,
    GenevaInput,
    GenevaVersion,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    cites,
    assert_band,
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)

# The five measure keys this calculator declares.
PE_POINTS = "pe_points"
OTHER_SCALE = "pe_points_other_scale"
TWO_LEVEL = "pe_points_two_level"
PREVALENCE = "estimated_pe_prevalence_pct"
PREVALENCE_TWO_LEVEL = "estimated_pe_prevalence_two_level_pct"

# The two three-level ladders of the `ByInput(field="version")` declaration, and
# the two two-level ladders (design §6.4). Table 5's "0-3 / 4-10 / >=11" and
# "0-1 / 2-4 / >=5" become these floors; "0-5 / >=6" and "0-2 / >=3" become the
# one-rung cuts.
ORIGINAL_BANDS = [4.0, 11.0]
SIMPLIFIED_BANDS = [2.0, 5.0]
ORIGINAL_TWO_LEVEL_BANDS = [6.0]
SIMPLIFIED_TWO_LEVEL_BANDS = [3.0]

MEASURE_KEYS = {PE_POINTS, OTHER_SCALE, TWO_LEVEL, PREVALENCE, PREVALENCE_TWO_LEVEL}

# A patient with every item absent: age 40, HR 60, no findings.
BASELINE = {
    "age": 40,
    "heart_rate": 60,
    "previous_pe_or_dvt": False,
    "surgery_or_fracture_within_past_month": False,
    "haemoptysis": False,
    "active_cancer": False,
    "unilateral_lower_limb_pain": False,
    "pain_on_deep_venous_palpation": False,
    "unilateral_lower_limb_oedema": False,
}


def make_input(overrides: dict | None = None, **extra_overrides) -> dict:
    """Baseline input with overrides applied."""
    return {**BASELINE, **(overrides or {}), **extra_overrides}


@pytest.fixture
def calculator():
    return GenevaCalculator()


class TestInputModel:
    """Tests for the GenevaInput Pydantic model directly."""

    def test_valid_minimal_input(self):
        validated = GenevaInput.model_validate(BASELINE)
        assert validated.age == 40
        assert validated.heart_rate == 60
        # Table 5 prints the original scale first; it is the default.
        assert validated.version is GenevaVersion.ORIGINAL

    @pytest.mark.parametrize("missing_field", sorted(BASELINE.keys()))
    def test_every_item_is_required(self, missing_field):
        """No item may be skipped - an omitted finding would silently lower probability."""
        data = {k: v for k, v in BASELINE.items() if k != missing_field}
        with pytest.raises(ValidationError):
            GenevaInput.model_validate(data)

    @pytest.mark.parametrize("age", [17, 0, 121, 200])
    def test_age_domain(self, age):
        with pytest.raises(ValidationError):
            GenevaInput.model_validate(make_input(age=age))

    @pytest.mark.parametrize("age", [18, 65, 66, 120])
    def test_age_accepts_clinical_range(self, age):
        assert GenevaInput.model_validate(make_input(age=age)).age == age

    @pytest.mark.parametrize("heart_rate", [19, 0, 251])
    def test_heart_rate_domain(self, heart_rate):
        with pytest.raises(ValidationError):
            GenevaInput.model_validate(make_input(heart_rate=heart_rate))

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("original", GenevaVersion.ORIGINAL),
            ("simplified", GenevaVersion.SIMPLIFIED),
            ("Simplified", GenevaVersion.SIMPLIFIED),
            ("  ORIGINAL ", GenevaVersion.ORIGINAL),
            (GenevaVersion.SIMPLIFIED, GenevaVersion.SIMPLIFIED),
        ],
    )
    def test_version_normalization(self, raw, expected):
        assert GenevaInput.model_validate(make_input(version=raw)).version is expected

    @pytest.mark.parametrize("raw", ["wells", "geneva_simplified", "orig", ""])
    def test_unknown_version_rejected_with_choices(self, raw):
        with pytest.raises(ValidationError) as exc_info:
            GenevaInput.model_validate(make_input(version=raw))
        message = str(exc_info.value)
        assert "original" in message and "simplified" in message


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "geneva"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is GenevaInput

    def test_description_states_diagnostic_vs_severity(self, calculator):
        """The most likely misuse is feeding a confirmed-PE patient to Geneva."""
        description = calculator.description
        assert "pre-test probability" in description
        assert "DIAGNOSTIC" in description
        assert "pesi" in description

    def test_description_covers_both_scales(self, calculator):
        description = calculator.description
        for fragment in ("0-22", "0-9", "0-3", "4-10", ">=11", "0-1", "2-4", ">=5"):
            assert fragment in description

    def test_schema_lists_all_items(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        for field in BASELINE:
            assert field in properties
        assert "version" in properties


class TestItemPoints:
    """Each Table 5 row, in both point scales.

    The per-item breakdown is the audit payload now (`GenevaAudit.item_points`);
    the total is the `pe_points` measure.
    """

    @pytest.mark.parametrize(
        ("field", "expected_original", "expected_simplified"),
        [
            ("previous_pe_or_dvt", 3, 1),
            ("surgery_or_fracture_within_past_month", 2, 1),
            ("haemoptysis", 2, 1),
            ("active_cancer", 2, 1),
            ("unilateral_lower_limb_pain", 3, 1),
        ],
    )
    def test_single_boolean_item(
        self, calculator, field, expected_original, expected_simplified
    ):
        for version, expected in (
            (GenevaVersion.ORIGINAL, expected_original),
            (GenevaVersion.SIMPLIFIED, expected_simplified),
        ):
            result = calculator.calculate(make_input(version=version, **{field: True}))
            assert_value(result, PE_POINTS, float(expected))
            assert result.audit.item_points[field] == expected

    def test_heart_rate_below_75_scores_nothing(self, calculator):
        for version in GenevaVersion:
            result = calculator.calculate(make_input(version=version, heart_rate=74))
            assert_value(result, PE_POINTS, 0.0)
            assert result.audit.item_points["heart_rate"] == 0

    @pytest.mark.parametrize(
        ("heart_rate", "original", "simplified"),
        [(75, 3, 1), (80, 3, 1), (94, 3, 1), (95, 5, 2), (120, 5, 2), (250, 5, 2)],
    )
    def test_heart_rate_bands(self, calculator, heart_rate, original, simplified):
        expected = {GenevaVersion.ORIGINAL: original, GenevaVersion.SIMPLIFIED: simplified}
        for version, points in expected.items():
            result = calculator.calculate(
                make_input(version=version, heart_rate=heart_rate)
            )
            assert result.audit.item_points["heart_rate"] == points

    def test_age_over_65_is_strict(self, calculator):
        """Table 5 says 'Age >65 years', so 65 scores nothing and 66 scores 1."""
        assert calculator.calculate(make_input(age=65)).audit.item_points["age_over_65"] == 0
        assert calculator.calculate(make_input(age=66)).audit.item_points["age_over_65"] == 1
        assert_value(calculator.calculate(make_input(age=65)), PE_POINTS, 0.0)
        assert_value(calculator.calculate(make_input(age=66)), PE_POINTS, 1.0)

    def test_deep_venous_item_is_a_conjunction(self, calculator):
        """Table 5: 'pain on deep venous palpation AND unilateral oedema'."""
        both = calculator.calculate(
            make_input(pain_on_deep_venous_palpation=True, unilateral_lower_limb_oedema=True)
        )
        assert both.audit.item_points["deep_venous_signs"] == 4

        for partial in (
            make_input(pain_on_deep_venous_palpation=True),
            make_input(unilateral_lower_limb_oedema=True),
        ):
            result = calculator.calculate(partial)
            assert result.audit.item_points["deep_venous_signs"] == 0

    def test_deep_venous_item_simplified_conjunction(self, calculator):
        result = calculator.calculate(
            make_input(
                version="simplified",
                pain_on_deep_venous_palpation=True,
                unilateral_lower_limb_oedema=True,
            )
        )
        assert result.audit.item_points["deep_venous_signs"] == 1

    def test_item_points_are_in_table_order(self, calculator):
        result = calculator.calculate(make_input(previous_pe_or_dvt=True, age=70))
        assert tuple(result.audit.item_points.keys()) == ITEM_KEYS


class TestThreeLevelClassification:
    """`pe_points`: original 0-3 / 4-10 / >=11; simplified 0-1 / 2-4 / >=5."""

    @pytest.mark.parametrize(
        ("score", "expected"),
        [(0, "low"), (3, "low"), (4, "intermediate"), (10, "intermediate"), (11, "high"), (22, "high")],
    )
    def test_original_bands(self, calculator, score, expected):
        # previous PE/DVT (3) + unilateral limb pain (3) + haemoptysis (2) +
        # active cancer (2) + surgery (2) + deep venous signs (4) + age (1) +
        # HR bands (3 or 5) can produce every integer 0..22; use HR to fine-tune.
        result = calculator.calculate(_input_for_original_score(score))
        assert_value(result, PE_POINTS, float(score))
        assert_band(result, PE_POINTS, expected, ORIGINAL_BANDS)

    @pytest.mark.parametrize(
        ("score", "expected"),
        [(0, "low"), (1, "low"), (2, "intermediate"), (4, "intermediate"), (5, "high"), (9, "high")],
    )
    def test_simplified_bands(self, calculator, score, expected):
        result = calculator.calculate(_input_for_simplified_score(score))
        assert_value(result, PE_POINTS, float(score))
        assert_band(result, PE_POINTS, expected, SIMPLIFIED_BANDS)

    def test_band_thresholds_move_with_the_selected_scale(self, calculator):
        """The plan's Task 8 assertion: [4, 11] original, [2, 5] simplified.

        The same slug on two ladders is only distinguishable by its thresholds,
        which is why `assert_band` pins both.
        """
        original = calculator.calculate(_input_for_original_score(4))
        simplified = calculator.calculate(_input_for_simplified_score(2))
        assert_band(original, PE_POINTS, "intermediate", ORIGINAL_BANDS)
        assert_band(simplified, PE_POINTS, "intermediate", SIMPLIFIED_BANDS)


class TestTwoLevelClassification:
    """`pe_points_two_level`: original 0-5 / >=6; simplified 0-2 / >=3.

    The two-level split used to be the `two_level_classification` field. It is a
    measure now, because the envelope carries one band per measure and Table 5
    publishes two granularities that can disagree (design §6.1).
    """

    @pytest.mark.parametrize(
        ("score", "expected"),
        [(0, "pe_unlikely"), (5, "pe_unlikely"), (6, "pe_likely"), (22, "pe_likely")],
    )
    def test_original_bands(self, calculator, score, expected):
        result = calculator.calculate(_input_for_original_score(score))
        assert_value(result, PE_POINTS, float(score))
        assert_band(result, TWO_LEVEL, expected, ORIGINAL_TWO_LEVEL_BANDS)

    @pytest.mark.parametrize(
        ("score", "expected"),
        [(0, "pe_unlikely"), (2, "pe_unlikely"), (3, "pe_likely"), (9, "pe_likely")],
    )
    def test_simplified_bands(self, calculator, score, expected):
        result = calculator.calculate(_input_for_simplified_score(score))
        assert_value(result, PE_POINTS, float(score))
        assert_band(result, TWO_LEVEL, expected, SIMPLIFIED_TWO_LEVEL_BANDS)

    def test_both_classifications_band_the_same_points_total(self, calculator):
        """Two measures, one number: the points total is not duplicated per band system."""
        result = calculator.calculate(_input_for_original_score(4))
        assert_value(result, PE_POINTS, 4.0)
        assert_value(result, TWO_LEVEL, 4.0)
        assert_band(result, PE_POINTS, "intermediate", ORIGINAL_BANDS)
        assert_band(result, TWO_LEVEL, "pe_unlikely", ORIGINAL_TWO_LEVEL_BANDS)


class TestOtherScaleMeasure:
    """`pe_points_other_scale` always carries the *other* scale's total."""

    def test_original_call_reports_the_simplified_total(self, calculator):
        result = calculator.calculate(
            make_input(version="original", previous_pe_or_dvt=True, heart_rate=80)
        )
        assert_value(result, PE_POINTS, 6.0)
        assert_value(result, OTHER_SCALE, 2.0)
        assert_band(result, OTHER_SCALE, "intermediate", SIMPLIFIED_BANDS)

    def test_simplified_call_reports_the_original_total(self, calculator):
        result = calculator.calculate(
            make_input(version="simplified", previous_pe_or_dvt=True, heart_rate=80)
        )
        assert_value(result, PE_POINTS, 2.0)
        assert_value(result, OTHER_SCALE, 6.0)
        assert_band(result, OTHER_SCALE, "intermediate", ORIGINAL_BANDS)

    def test_other_scale_is_banded_on_the_other_scales_ladder(self, calculator):
        """A simplified total inside an original call reads against Table 5's other column.

        Previous PE/DVT plus haemoptysis: 5 original, 2 simplified. Simplified 2
        is `intermediate` on its own ladder and would be `low` on the original
        one, so the ladder this measure selects is load-bearing.
        """
        result = calculator.calculate(
            make_input(version="original", previous_pe_or_dvt=True, haemoptysis=True)
        )
        assert_value(result, PE_POINTS, 5.0)
        assert_band(result, OTHER_SCALE, "intermediate", SIMPLIFIED_BANDS)
        assert_value(result, OTHER_SCALE, 2.0)

    def test_other_scale_total_never_exceeds_the_original_total(self, calculator):
        """Simplified weights are the original weights collapsed to 1-2."""
        for data in _candidate_inputs():
            result = calculator.calculate(make_input(data))
            assert (
                get_measure(result, OTHER_SCALE).value
                <= get_measure(result, PE_POINTS).value
            )


class TestPrevalence:
    """Confirmed-PE proportions from Sec 4.2, chunk `chk_021_03_649a7d7a`.

    The proportions were strings ("~10") and are measure values now. They carry
    no band: the guideline publishes a rate per category, never a threshold on
    the rate, so banding them would mean inventing floors between 10 and 30 and
    between 30 and 65 that Table 5 does not state.
    """

    @pytest.mark.parametrize(
        ("score", "three_level_pct", "two_level_pct"),
        [
            (0, 10.0, 12.0),
            (3, 10.0, 12.0),
            (4, 30.0, 12.0),
            (5, 30.0, 12.0),
            (6, 30.0, 30.0),
            (10, 30.0, 30.0),
            (11, 65.0, 30.0),
            (22, 65.0, 30.0),
        ],
    )
    def test_original_prevalence(self, calculator, score, three_level_pct, two_level_pct):
        result = calculator.calculate(_input_for_original_score(score))
        assert_value(result, PREVALENCE, three_level_pct)
        assert_value(result, PREVALENCE_TWO_LEVEL, two_level_pct)

    @pytest.mark.parametrize(
        ("score", "three_level_pct", "two_level_pct"),
        [(0, 10.0, 12.0), (1, 10.0, 12.0), (2, 30.0, 12.0), (4, 30.0, 30.0), (5, 65.0, 30.0)],
    )
    def test_simplified_prevalence(self, calculator, score, three_level_pct, two_level_pct):
        result = calculator.calculate(_input_for_simplified_score(score))
        assert_value(result, PREVALENCE, three_level_pct)
        assert_value(result, PREVALENCE_TWO_LEVEL, two_level_pct)

    def test_prevalence_is_scale_independent(self, calculator):
        """The guideline gives one set of proportions for both rules."""
        original = calculator.calculate(_input_for_original_score(4))
        simplified = calculator.calculate(_input_for_simplified_score(2))
        assert_value(original, PREVALENCE, 30.0)
        assert_value(simplified, PREVALENCE, 30.0)
        assert_value(original, PREVALENCE_TWO_LEVEL, 12.0)
        assert_value(simplified, PREVALENCE_TWO_LEVEL, 12.0)

    def test_prevalence_measures_carry_no_band(self, calculator):
        """NOT_APPLICABLE: all three band fields null, and no standing warning (§6.1)."""
        result = calculator.calculate(_input_for_original_score(4))
        assert_no_band(result, PREVALENCE)
        assert_no_band(result, PREVALENCE_TWO_LEVEL)
        assert "no_published_risk_categories" not in {
            warning.code for warning in result.warnings
        }

    def test_prevalence_measures_state_their_unit_and_horizon(self, calculator):
        result = calculator.calculate(_input_for_original_score(4))
        for key in (PREVALENCE, PREVALENCE_TWO_LEVEL):
            measure = get_measure(result, key)
            assert measure.unit == "percent"
            assert measure.direction == "higher_is_worse"
            assert measure.horizon == "not_time_indexed"
            assert measure.outcome == "confirmed_pe"
            assert measure.actions is None
            assert measure.interpretation is None


class TestBothVersionsReported:
    def test_every_item_present_reports_both_maxima(self, calculator):
        data = make_input(
            previous_pe_or_dvt=True,
            heart_rate=95,
            surgery_or_fracture_within_past_month=True,
            haemoptysis=True,
            active_cancer=True,
            unilateral_lower_limb_pain=True,
            pain_on_deep_venous_palpation=True,
            unilateral_lower_limb_oedema=True,
            age=70,
        )
        result = calculator.calculate(data)
        assert_value(result, PE_POINTS, 22.0)
        assert_value(result, OTHER_SCALE, 9.0)

    def test_simplified_selection_changes_score_not_items(self, calculator):
        data = make_input(version="simplified", previous_pe_or_dvt=True, heart_rate=80)
        result = calculator.calculate(data)
        assert_value(result, PE_POINTS, 2.0)
        assert_value(result, OTHER_SCALE, 6.0)
        assert result.audit.item_points == {
            "previous_pe_or_dvt": 1,
            "heart_rate": 1,
            "surgery_or_fracture_within_past_month": 0,
            "haemoptysis": 0,
            "active_cancer": 0,
            "unilateral_lower_limb_pain": 0,
            "deep_venous_signs": 0,
            "age_over_65": 0,
        }

    def test_maxima_match_the_module_table(self, calculator):
        assert MAX_POINTS == {GenevaVersion.ORIGINAL: 22, GenevaVersion.SIMPLIFIED: 9}


class TestExhaustiveEnumeration:
    """Every combination of the nine items, in both scales.

    Table 5 has no gaps: the original scale reaches every integer 0-22 and the
    simplified scale every integer 0-9 (§3 of the design note, kept in git history
    at tag v0.3.0).
    """

    _BOOL_FIELDS = (
        "previous_pe_or_dvt",
        "surgery_or_fracture_within_past_month",
        "haemoptysis",
        "active_cancer",
        "unilateral_lower_limb_pain",
        "pain_on_deep_venous_palpation",
        "unilateral_lower_limb_oedema",
    )

    def _all_inputs(self):
        for flags, heart_rate, age in product(
            product([False, True], repeat=len(self._BOOL_FIELDS)),
            [74, 80, 95],
            [65, 66],
        ):
            yield dict(zip(self._BOOL_FIELDS, flags), heart_rate=heart_rate, age=age)

    def test_original_scale_reaches_every_integer_0_to_22(self, calculator):
        seen = {
            get_measure(calculator.calculate(make_input(data)), PE_POINTS).value
            for data in self._all_inputs()
        }
        assert seen == {float(i) for i in range(0, 23)}

    def test_simplified_scale_reaches_every_integer_0_to_9(self, calculator):
        seen = {
            get_measure(
                calculator.calculate(make_input(data, version="simplified")), PE_POINTS
            ).value
            for data in self._all_inputs()
        }
        assert seen == {float(i) for i in range(0, 10)}

    def test_item_sum_equals_score_and_bands_are_exhaustive(self, calculator):
        for version in GenevaVersion:
            thresholds = ORIGINAL_BANDS if version is GenevaVersion.ORIGINAL else SIMPLIFIED_BANDS
            two_level_thresholds = (
                ORIGINAL_TWO_LEVEL_BANDS
                if version is GenevaVersion.ORIGINAL
                else SIMPLIFIED_TWO_LEVEL_BANDS
            )
            for data in self._all_inputs():
                result = calculator.calculate(make_input(data, version=version))
                total = get_measure(result, PE_POINTS).value
                assert sum(result.audit.item_points.values()) == total
                assert 0 <= total <= MAX_POINTS[version]
                assert get_measure(result, PE_POINTS).band in (
                    "low",
                    "intermediate",
                    "high",
                )
                assert get_measure(result, TWO_LEVEL).band in ("pe_unlikely", "pe_likely")
                assert get_measure(result, PE_POINTS).band_thresholds == thresholds
                assert get_measure(result, TWO_LEVEL).band_thresholds == two_level_thresholds

    def test_prevalence_tracks_the_band_in_every_case(self, calculator):
        """No reachable total produces a rate that disagrees with its own band."""
        three_level_rates = {"low": 10.0, "intermediate": 30.0, "high": 65.0}
        two_level_rates = {"pe_unlikely": 12.0, "pe_likely": 30.0}
        for version in GenevaVersion:
            for data in self._all_inputs():
                result = calculator.calculate(make_input(data, version=version))
                assert (
                    get_measure(result, PREVALENCE).value
                    == three_level_rates[get_measure(result, PE_POINTS).band]
                )
                assert (
                    get_measure(result, PREVALENCE_TWO_LEVEL).value
                    == two_level_rates[get_measure(result, TWO_LEVEL).band]
                )


class TestWarnings:
    """The three Table 5 boundary traps, now coded rather than free prose (§9.2)."""

    def test_age_65_warns(self, calculator):
        result = calculator.calculate(make_input(age=65))
        matched = assert_warning(result, "boundary_is_exclusive")
        assert any("Age >65 years" in warning.message for warning in matched)

    def test_age_66_does_not_warn_about_age(self, calculator):
        assert "boundary_is_exclusive" not in {
            warning.code for warning in calculator.calculate(make_input(age=66)).warnings
        }

    def test_partial_deep_venous_signs_warn(self, calculator):
        result = calculator.calculate(make_input(pain_on_deep_venous_palpation=True))
        matched = assert_warning(result, "conjunction_not_satisfied")
        assert any("AND unilateral oedema" in warning.message for warning in matched)

    def test_full_deep_venous_signs_do_not_warn(self, calculator):
        result = calculator.calculate(
            make_input(pain_on_deep_venous_palpation=True, unilateral_lower_limb_oedema=True)
        )
        assert "conjunction_not_satisfied" not in {
            warning.code for warning in result.warnings
        }

    @pytest.mark.parametrize("score", [4, 5])
    def test_original_disagreement_window_warns(self, calculator, score):
        result = calculator.calculate(_input_for_original_score(score))
        assert_band(result, PE_POINTS, "intermediate", ORIGINAL_BANDS)
        assert_band(result, TWO_LEVEL, "pe_unlikely", ORIGINAL_TWO_LEVEL_BANDS)
        matched = assert_warning(result, "scales_disagree")
        assert any("two-level" in warning.message for warning in matched)

    def test_simplified_disagreement_window_warns(self, calculator):
        result = calculator.calculate(_input_for_simplified_score(2, version="simplified"))
        assert_band(result, PE_POINTS, "intermediate", SIMPLIFIED_BANDS)
        assert_band(result, TWO_LEVEL, "pe_unlikely", SIMPLIFIED_TWO_LEVEL_BANDS)
        assert_warning(result, "scales_disagree")

    def test_no_disagreement_warning_outside_the_window(self, calculator):
        assert "scales_disagree" not in {
            warning.code
            for warning in calculator.calculate(_input_for_original_score(6)).warnings
        }

    def test_clean_patient_has_no_warnings(self, calculator):
        assert calculator.calculate(make_input()).warnings == []


class TestAssumptions:
    """`version` is a defaulted selector; the ladders it picks are not (§9.1, §9.3)."""

    def test_unsupplied_version_is_recorded_as_a_defaulted_selector(self, calculator):
        result = calculator.calculate(make_input())
        defaulted = [a for a in result.assumptions if a.kind == "defaulted_selector"]
        assert len(defaulted) == 1
        assert defaulted[0].field == "version"
        assert defaulted[0].value == "original"
        assert "[4, 11]" in defaulted[0].reason

    def test_explicit_original_version_is_not_recorded_as_a_default(self, calculator):
        result = calculator.calculate(make_input(version="original"))
        assert not [a for a in result.assumptions if a.kind == "defaulted_selector"]

    def test_explicit_simplified_version_is_not_recorded_as_a_default(self, calculator):
        result = calculator.calculate(make_input(version="simplified"))
        assert not [a for a in result.assumptions if a.kind == "defaulted_selector"]

    def test_each_context_keyed_measure_records_its_ladder_selection(self, calculator):
        """Three `ByInput(field="version")` measures, so three `ladder_selected` records."""
        for version in ("original", "simplified"):
            result = calculator.calculate(make_input(version=version))
            selected = [a for a in result.assumptions if a.kind == "ladder_selected"]
            assert len(selected) == 3, result.assumptions
            assert {a.field for a in selected} == {"version"}
            assert {a.value for a in selected} == {version}


class TestPublishedWorkedExample:
    """A hand-checkable case, so a reviewer can verify it against Table 5 by eye.

    70-year-old, HR 99, previous DVT, unilateral leg pain, leg swelling with
    calf tenderness: 1 + 5 + 3 + 3 + 4 = 16 original, 1 + 2 + 1 + 1 + 1 = 6
    simplified. Both are high probability / PE-likely.
    """

    WORKED_EXAMPLE = {
        "age": 70,
        "heart_rate": 99,
        "previous_pe_or_dvt": True,
        "unilateral_lower_limb_pain": True,
        "pain_on_deep_venous_palpation": True,
        "unilateral_lower_limb_oedema": True,
    }

    def test_original(self, calculator):
        result = calculator.calculate(make_input(self.WORKED_EXAMPLE))
        assert_value(result, PE_POINTS, 16.0)
        assert_band(result, PE_POINTS, "high", ORIGINAL_BANDS)
        assert_band(result, TWO_LEVEL, "pe_likely", ORIGINAL_TWO_LEVEL_BANDS)
        assert_value(result, PREVALENCE, 65.0)
        assert_value(result, PREVALENCE_TWO_LEVEL, 30.0)
        assert_value(result, OTHER_SCALE, 6.0)

    def test_simplified(self, calculator):
        result = calculator.calculate(make_input(version="simplified", **self.WORKED_EXAMPLE))
        assert_value(result, PE_POINTS, 6.0)
        assert_band(result, PE_POINTS, "high", SIMPLIFIED_BANDS)
        assert_band(result, TWO_LEVEL, "pe_likely", SIMPLIFIED_TWO_LEVEL_BANDS)
        assert_value(result, OTHER_SCALE, 16.0)


class TestEnvelopeShape:
    """What the result contract puts on top of the number (design §4, §5.1, §8.2)."""

    def test_headline_names_the_selected_scale_points_measure(self, calculator):
        for version in ("original", "simplified"):
            result = calculator.calculate(make_input(version=version))
            assert_headline(result, PE_POINTS)

    def test_result_is_a_risk_result_and_is_frozen(self, calculator):
        result = calculator.calculate(make_input())
        assert isinstance(result, RiskResult)
        with pytest.raises(Exception):
            result.headline = "pe_points_two_level"

    def test_scores_are_exactly_the_five_declared_measures(self, calculator):
        result = calculator.calculate(make_input())
        assert {measure.key for measure in result.scores} == MEASURE_KEYS
        assert len(result.scores) == len(MEASURE_KEYS)

    def test_audit_is_the_item_breakdown_only(self, calculator):
        result = calculator.calculate(make_input(previous_pe_or_dvt=True, age=70))
        assert isinstance(result.audit, GenevaAudit)
        assert result.audit.model_dump() == {
            "item_points": {key: 0 for key in ITEM_KEYS}
            | {"previous_pe_or_dvt": 3, "age_over_65": 1}
        }

    def test_no_deleted_field_survives_anywhere(self, calculator):
        """`three_level_probability` and `two_level_classification` are gone (spec §13.1)."""
        dumped = calculator.calculate(_input_for_original_score(4)).model_dump()
        assert "three_level_probability" not in dumped
        assert "two_level_classification" not in dumped
        assert "points_by_version" not in dumped
        assert "score" not in dumped and "risk_level" not in dumped

    def test_interpretation_is_the_generated_sentence(self, calculator):
        """Design §8.2's ladder template; no proximity clause at 16 (§8.3)."""
        result = calculator.calculate(
            make_input(TestPublishedWorkedExample.WORKED_EXAMPLE)
        )
        assert get_measure(result, PE_POINTS).interpretation == (
            "Geneva points, three-level clinical probability: 16.0 points — high. "
            "initiate anticoagulation without delay while the diagnostic workup is "
            "in progress."
        )
        # Table 17's anticoagulation row is worded for the three-level terms only, so
        # the two-level ladder carries the PE-likely CTPA row instead.
        assert get_measure(result, TWO_LEVEL).interpretation == (
            "Geneva points, two-level PE-unlikely / PE-likely split: 16.0 points — pe_likely. "
            "it should be considered to reject the diagnosis of PE (without further "
            "testing) if CTPA is normal in a patient who is PE-likely."
        )

    def test_a_value_on_a_rung_floor_takes_that_rung(self, calculator):
        """`at_least` is inclusive on the integer grid (design §6.3, Review Focus 2).

        Table 5's "0-3" and "0-5" become floors of the rungs above: 4 is
        `intermediate`, 6 is `pe_likely`, and the grid point below each stays on
        the rung under it. `geneva` banded integers before the envelope and does
        so after, so no band moves here - the sweep in the commit body is empty.
        """
        for score, expected in ((3, "low"), (4, "intermediate"), (10, "intermediate"), (11, "high")):
            result = calculator.calculate(_input_for_original_score(score))
            assert_band(result, PE_POINTS, expected, ORIGINAL_BANDS)
        for score, expected in ((5, "pe_unlikely"), (6, "pe_likely")):
            result = calculator.calculate(_input_for_original_score(score))
            assert_band(result, TWO_LEVEL, expected, ORIGINAL_TWO_LEVEL_BANDS)
        for score, expected in ((1, "low"), (2, "intermediate"), (4, "intermediate"), (5, "high")):
            result = calculator.calculate(_input_for_simplified_score(score))
            assert_band(result, PE_POINTS, expected, SIMPLIFIED_BANDS)
        for score, expected in ((2, "pe_unlikely"), (3, "pe_likely")):
            result = calculator.calculate(_input_for_simplified_score(score))
            assert_band(result, TWO_LEVEL, expected, SIMPLIFIED_TWO_LEVEL_BANDS)

    def test_value_on_the_band_floor_emits_no_proximity_clause(self, calculator):
        """§8.3: 4 is exactly on the `intermediate` floor, so there is no
        'just above/below' to say -- the clause is suppressed and
        `band_thresholds` plus `band` carry the boundary fact."""
        measure = get_measure(
            calculator.calculate(_input_for_original_score(4)), PE_POINTS
        )
        assert measure.interpretation == (
            "Geneva points, three-level clinical probability: 4.0 points — intermediate. "
            "initiate anticoagulation without delay while the diagnostic workup is "
            "in progress."
        )

    def test_guideline_cites_the_table_that_defines_items_and_bands(self, calculator):
        guideline = calculator.calculate(make_input()).guideline
        assert guideline.episode == "ehz405"
        assert guideline.definition == cites("tbl_ehz405-T5")
        assert guideline.bands == cites("tbl_ehz405-T5")
        assert guideline.recommendation.startswith(f"{cites('tbl_ehz405-T17')} (")
        assert "Class I, Level A" in guideline.recommendation
        assert "Class I, Level C" in guideline.recommendation
        # Class III, Level A: D-dimer is not recommended at high clinical
        # probability. A prohibition cannot be an escalation-only action, so the
        # grade survives in the citation where the ladder cannot carry it.
        assert "Class III, Level A" in guideline.recommendation
        assert "Class IIa, Level B" in guideline.recommendation
        assert "PMID 16461960" in guideline.primary_publication


# ── Helpers: build an input that lands on a chosen total ─────────────────────
# Rather than hand-crafting a combination per score, search the whole space
# once per scale and cache the first input that produces it. The space is 2^7
# boolean combinations x 3 heart-rate bands x 2 age sides = 384 patients.

_BOOL_FIELDS = (
    "previous_pe_or_dvt",
    "surgery_or_fracture_within_past_month",
    "haemoptysis",
    "active_cancer",
    "unilateral_lower_limb_pain",
    "pain_on_deep_venous_palpation",
    "unilateral_lower_limb_oedema",
)


def _candidate_inputs() -> list[dict]:
    """Every combination of the seven booleans, the three HR bands, and age 65/66."""
    candidates = []
    for flags, heart_rate, age in product(
        product([False, True], repeat=len(_BOOL_FIELDS)),
        [60, 80, 95],
        [65, 66],
    ):
        candidates.append(
            make_input(dict(zip(_BOOL_FIELDS, flags)), heart_rate=heart_rate, age=age)
        )
    return candidates


def _score_lookup(version: GenevaVersion) -> dict[int, dict]:
    """Map every reachable total under `version` to one input that produces it."""
    calculator = GenevaCalculator()
    lookup: dict[int, dict] = {}
    for data in _candidate_inputs():
        total = get_measure(
            calculator.calculate(make_input(data, version=version)), PE_POINTS
        ).value
        lookup.setdefault(int(total), data)
    return lookup


_ORIGINAL_LOOKUP = _score_lookup(GenevaVersion.ORIGINAL)
_SIMPLIFIED_LOOKUP = _score_lookup(GenevaVersion.SIMPLIFIED)


def _input_for_original_score(score: int) -> dict:
    """Input data whose original-scale Geneva total is exactly `score`."""
    return dict(_ORIGINAL_LOOKUP[score])


def _input_for_simplified_score(score: int, version: str = "simplified") -> dict:
    """Input data whose simplified-scale Geneva total is exactly `score`."""
    data = dict(_SIMPLIFIED_LOOKUP[score])
    data["version"] = version
    return data


class TestVersionKeyedActionLadder:
    """Table 17's anticoagulation row is graded, and Table 5 prints its threshold
    in points for each scale: >= 4 original, >= 2 simplified (Class I, Level C).
    """

    def test_the_original_scale_acts_at_four_points(self, calculator):
        below = get_measure(
            calculator.calculate(_input_for_original_score(3)), PE_POINTS
        )
        assert below.actions == []
        on_floor = get_measure(
            calculator.calculate(_input_for_original_score(4)), PE_POINTS
        )
        assert [(a.at_least, a.clazz, a.level) for a in on_floor.actions] == [
            (4, "I", "C")
        ]

    def test_the_simplified_scale_acts_at_two_points(self, calculator):
        below = get_measure(
            calculator.calculate(_input_for_simplified_score(1)), PE_POINTS
        )
        assert below.actions == []
        on_floor = get_measure(
            calculator.calculate(_input_for_simplified_score(2)), PE_POINTS
        )
        assert [(a.at_least, a.clazz, a.level) for a in on_floor.actions] == [
            (2, "I", "C")
        ]

    def test_the_two_level_split_acts_on_its_own_floors(self, calculator):
        original = get_measure(
            calculator.calculate(_input_for_original_score(6)), TWO_LEVEL
        )
        assert [(a.at_least, a.clazz, a.level) for a in original.actions] == [
            (6, "IIa", "B")
        ]
        simplified = get_measure(
            calculator.calculate(_input_for_simplified_score(3)), TWO_LEVEL
        )
        assert [(a.at_least, a.clazz, a.level) for a in simplified.actions] == [
            (3, "IIa", "B")
        ]

    def test_the_other_scale_measure_declares_no_actions(self, calculator):
        """It reports the other scale's total; the advice belongs to one of them.

        `actions` is null (declares none), never `[]` (crossed none) — design §5.4.
        """
        measure = get_measure(
            calculator.calculate(_input_for_original_score(11)), OTHER_SCALE
        )
        assert measure.actions is None
