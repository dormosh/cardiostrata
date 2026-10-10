"""Tests for the revised Geneva clinical prediction rule (2019 ESC PE Table 5).

Every expected value is derived from `tbl_ehaz405-T5` - the item weights, the
three-level and two-level bands, and the confirmed-PE proportions quoted in
Sec 4.2 (chunk `chk_021_03_649a7d7a`).
"""

from itertools import product

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.geneva import (
    ITEM_KEYS,
    MAX_POINTS,
    GenevaCalculator,
    GenevaInput,
    GenevaResult,
    GenevaVersion,
)
from cardioriskmcp.core.base import CalculatorResult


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

    def test_score_unit(self, calculator):
        assert calculator.score_unit == "points"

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
    """Each Table 5 row, in both point scales."""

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
            assert result.score == float(expected)
            assert result.item_points[field] == expected

    def test_heart_rate_below_75_scores_nothing(self, calculator):
        for version in GenevaVersion:
            result = calculator.calculate(make_input(version=version, heart_rate=74))
            assert result.score == 0.0
            assert result.item_points["heart_rate"] == 0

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
            assert result.item_points["heart_rate"] == points

    def test_age_over_65_is_strict(self, calculator):
        """Table 5 says 'Age >65 years', so 65 scores nothing and 66 scores 1."""
        assert calculator.calculate(make_input(age=65)).item_points["age_over_65"] == 0
        assert calculator.calculate(make_input(age=66)).item_points["age_over_65"] == 1
        assert calculator.calculate(make_input(age=65)).score == 0.0
        assert calculator.calculate(make_input(age=66)).score == 1.0

    def test_deep_venous_item_is_a_conjunction(self, calculator):
        """Table 5: 'pain on deep venous palpation AND unilateral oedema'."""
        both = calculator.calculate(
            make_input(pain_on_deep_venous_palpation=True, unilateral_lower_limb_oedema=True)
        )
        assert both.item_points["deep_venous_signs"] == 4

        for partial in (
            make_input(pain_on_deep_venous_palpation=True),
            make_input(unilateral_lower_limb_oedema=True),
        ):
            result = calculator.calculate(partial)
            assert result.item_points["deep_venous_signs"] == 0

    def test_deep_venous_item_simplified_conjunction(self, calculator):
        result = calculator.calculate(
            make_input(
                version="simplified",
                pain_on_deep_venous_palpation=True,
                unilateral_lower_limb_oedema=True,
            )
        )
        assert result.item_points["deep_venous_signs"] == 1

    def test_item_points_are_in_table_order(self, calculator):
        result = calculator.calculate(make_input(previous_pe_or_dvt=True, age=70))
        assert tuple(result.item_points.keys()) == ITEM_KEYS


class TestThreeLevelClassification:
    """Table 5 three-level bands: original 0-3 / 4-10 / >=11; simplified 0-1 / 2-4 / >=5."""

    @pytest.mark.parametrize(
        ("score", "expected"),
        [(0, "low"), (3, "low"), (4, "intermediate"), (10, "intermediate"), (11, "high"), (22, "high")],
    )
    def test_original_bands(self, calculator, score, expected):
        # previous PE/DVT (3) + unilateral limb pain (3) + haemoptysis (2) +
        # active cancer (2) + surgery (2) + deep venous signs (4) + age (1) +
        # HR bands (3 or 5) can produce every integer 0..22; use HR to fine-tune.
        result = calculator.calculate(_input_for_original_score(score))
        assert result.score == float(score)
        assert result.three_level_probability == expected
        assert result.risk_level == expected

    @pytest.mark.parametrize(
        ("score", "expected"),
        [(0, "low"), (1, "low"), (2, "intermediate"), (4, "intermediate"), (5, "high"), (9, "high")],
    )
    def test_simplified_bands(self, calculator, score, expected):
        result = calculator.calculate(_input_for_simplified_score(score))
        assert result.score == float(score)
        assert result.three_level_probability == expected
        assert result.risk_level == expected


class TestTwoLevelClassification:
    """Table 5 two-level bands: original 0-5 / >=6; simplified 0-2 / >=3."""

    @pytest.mark.parametrize(
        ("score", "expected"),
        [(0, "pe_unlikely"), (5, "pe_unlikely"), (6, "pe_likely"), (22, "pe_likely")],
    )
    def test_original_bands(self, calculator, score, expected):
        result = calculator.calculate(_input_for_original_score(score))
        assert result.two_level_classification == expected

    @pytest.mark.parametrize(
        ("score", "expected"),
        [(0, "pe_unlikely"), (2, "pe_unlikely"), (3, "pe_likely"), (9, "pe_likely")],
    )
    def test_simplified_bands(self, calculator, score, expected):
        result = calculator.calculate(_input_for_simplified_score(score))
        assert result.two_level_classification == expected


class TestPrevalence:
    """Confirmed-PE proportions from Sec 4.2, chunk `chk_021_03_649a7d7a`."""

    @pytest.mark.parametrize(
        ("score", "three_level_pct", "two_level_pct"),
        [
            (0, "~10", "~12"),
            (3, "~10", "~12"),
            (4, "~30", "~12"),
            (5, "~30", "~12"),
            (6, "~30", "~30"),
            (10, "~30", "~30"),
            (11, "~65", "~30"),
            (22, "~65", "~30"),
        ],
    )
    def test_original_prevalence(self, calculator, score, three_level_pct, two_level_pct):
        result = calculator.calculate(_input_for_original_score(score))
        assert result.estimated_pe_prevalence_pct == three_level_pct
        assert result.estimated_pe_prevalence_two_level_pct == two_level_pct

    def test_prevalence_is_scale_independent(self, calculator):
        """The guideline gives one set of proportions for both rules."""
        original = calculator.calculate(_input_for_original_score(4))
        simplified = calculator.calculate(_input_for_simplified_score(2))
        assert original.estimated_pe_prevalence_pct == simplified.estimated_pe_prevalence_pct


class TestBothVersionsReported:
    def test_points_by_version_always_present(self, calculator):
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
        assert result.points_by_version == {"original": 22, "simplified": 9}
        assert result.score == 22.0

    def test_simplified_selection_changes_score_not_items(self, calculator):
        data = make_input(version="simplified", previous_pe_or_dvt=True, heart_rate=80)
        result = calculator.calculate(data)
        assert result.version == "simplified"
        assert result.score == 2.0
        assert result.points_by_version["original"] == 6

    def test_maxima_match_the_module_table(self, calculator):
        assert MAX_POINTS == {GenevaVersion.ORIGINAL: 22, GenevaVersion.SIMPLIFIED: 9}


class TestExhaustiveEnumeration:
    """Every combination of the nine items, in both scales.

    Table 5 has no gaps: the original scale reaches every integer 0-22 and the
    simplified scale every integer 0-9 (docs/plans/revised-geneva-risk.md §3).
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
        seen = {calculator.calculate(make_input(data)).score for data in self._all_inputs()}
        assert seen == {float(i) for i in range(0, 23)}

    def test_simplified_scale_reaches_every_integer_0_to_9(self, calculator):
        seen = {
            calculator.calculate(make_input(data, version="simplified")).score
            for data in self._all_inputs()
        }
        assert seen == {float(i) for i in range(0, 10)}

    def test_item_sum_equals_score_and_bands_are_exhaustive(self, calculator):
        for version in GenevaVersion:
            for data in self._all_inputs():
                result = calculator.calculate(make_input(data, version=version))
                assert sum(result.item_points.values()) == result.score
                assert 0 <= result.score <= MAX_POINTS[version]
                assert result.risk_level in ("low", "intermediate", "high")
                assert result.two_level_classification in ("pe_unlikely", "pe_likely")

    def test_simplified_total_is_a_valid_rescaling(self, calculator):
        """Simplified weights are the original weights collapsed to 1-2, so the
        simplified total can never exceed the original one."""
        for data in self._all_inputs():
            result = calculator.calculate(make_input(data))
            assert result.points_by_version["simplified"] <= result.points_by_version["original"]


class TestWarnings:
    def test_age_65_warns(self, calculator):
        result = calculator.calculate(make_input(age=65))
        assert any("Age >65 years" in w for w in result.warnings)

    def test_age_66_does_not_warn_about_age(self, calculator):
        result = calculator.calculate(make_input(age=66))
        assert not any("Age >65 years" in w for w in result.warnings)

    def test_partial_deep_venous_signs_warn(self, calculator):
        result = calculator.calculate(make_input(pain_on_deep_venous_palpation=True))
        assert any("AND unilateral oedema" in w for w in result.warnings)

    def test_full_deep_venous_signs_do_not_warn(self, calculator):
        result = calculator.calculate(
            make_input(pain_on_deep_venous_palpation=True, unilateral_lower_limb_oedema=True)
        )
        assert not any("AND unilateral oedema" in w for w in result.warnings)

    @pytest.mark.parametrize("score", [4, 5])
    def test_original_disagreement_window_warns(self, calculator, score):
        result = calculator.calculate(_input_for_original_score(score))
        assert result.three_level_probability == "intermediate"
        assert result.two_level_classification == "pe_unlikely"
        assert any("two-level" in w for w in result.warnings)

    def test_simplified_disagreement_window_warns(self, calculator):
        result = calculator.calculate(_input_for_simplified_score(2, version="simplified"))
        assert result.three_level_probability == "intermediate"
        assert result.two_level_classification == "pe_unlikely"
        assert any("two-level" in w for w in result.warnings)

    def test_no_disagreement_warning_outside_the_window(self, calculator):
        result = calculator.calculate(_input_for_original_score(6))
        assert not any("two-level" in w for w in result.warnings)

    def test_clean_patient_has_no_warnings(self, calculator):
        assert calculator.calculate(make_input()).warnings == []


class TestPublishedWorkedExample:
    """A hand-checkable case, so a reviewer can verify it against Table 5 by eye.

    70-year-old, HR 99, previous DVT, unilateral leg pain, leg swelling with
    calf tenderness: 1 + 5 + 3 + 3 + 4 = 16 original, 1 + 2 + 1 + 1 + 1 = 6
    simplified. Both are high probability / PE-likely.
    """

    def test_original(self, calculator):
        result = calculator.calculate(
            make_input(
                age=70,
                heart_rate=99,
                previous_pe_or_dvt=True,
                unilateral_lower_limb_pain=True,
                pain_on_deep_venous_palpation=True,
                unilateral_lower_limb_oedema=True,
            )
        )
        assert result.score == 16.0
        assert result.risk_level == "high"
        assert result.two_level_classification == "pe_likely"
        assert result.estimated_pe_prevalence_pct == "~65"

    def test_simplified(self, calculator):
        result = calculator.calculate(
            make_input(
                version="simplified",
                age=70,
                heart_rate=99,
                previous_pe_or_dvt=True,
                unilateral_lower_limb_pain=True,
                pain_on_deep_venous_palpation=True,
                unilateral_lower_limb_oedema=True,
            )
        )
        assert result.score == 6.0
        assert result.risk_level == "high"
        assert result.two_level_classification == "pe_likely"


class TestResultShape:
    def test_result_is_a_calculator_result_subclass(self, calculator):
        result = calculator.calculate(make_input())
        assert isinstance(result, GenevaResult)
        assert isinstance(result, CalculatorResult)

    def test_result_is_frozen(self, calculator):
        result = calculator.calculate(make_input())
        with pytest.raises(Exception):
            result.score = 1.0

    def test_model_dump_keys(self, calculator):
        dumped = calculator.calculate(make_input()).model_dump()
        assert set(dumped) >= {
            "score",
            "score_type",
            "risk_level",
            "version",
            "points_by_version",
            "item_points",
            "three_level_probability",
            "two_level_classification",
            "estimated_pe_prevalence_pct",
            "estimated_pe_prevalence_two_level_pct",
            "warnings",
        }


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
        total = calculator.calculate(make_input(data, version=version)).score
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
