"""Tests for Pulmonary Embolism Severity Index (PESI) calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `pesi_points` measure and the risk class
is its band on the Appendix A ladder `very_low`/None · `low`/66 · `moderate`/86
· `high`/106 · `very_high`/126. The old `score_type` assertion becomes the
measure's own `unit`.

The published class name that `_PESI_RISK_LEVEL_MAP` used to compute and discard
(audit defect 9) is pinned here as `PesiAudit.published_class`, against a
`published_class_for` written from the guideline's own ranges rather than from
the module, so the table cannot be checked against itself.

PESI is a 30-day mortality score, so its measure carries `horizon="30d"` — the
guideline's own phrase, which design §5.3 refuses to coerce into `1m`.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators import pesi as PESI_MODULE
from cardioriskmcp.calculators.pesi import (
    PESI_LADDER,
    PESI_POINTS,
    PESI_PUBLISHED_CLASS,
    PesiAudit,
    PesiCalculator,
    PesiInput,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_value,
    get_measure,
)

# The one measure this calculator declares (design §13).
POINTS_KEY = "pesi_points"

# Appendix A: four floors, one per rung above the open bottom one.
POINTS_BANDS = [66.0, 86.0, 106.0, 126.0]

# The module object, for the assertions below that a deleted table stays deleted.


# The zero-point-shaped baseline: a 30-year-old woman with no criteria met, the
# shape `tests/test_pesi.py`'s threshold tests were built from.
_BASE = {
    "age": 30,
    "sex": "female",
    "cancer_history": False,
    "heart_failure_history": False,
    "chronic_lung_disease": False,
    "heart_rate": 80,
    "systolic_bp": 120,
    "respiratory_rate": 16,
    "temperature": 37.0,
    "altered_mental_status": False,
    "oxygen_saturation": 98.0,
}


def _input(**overrides) -> dict:
    """The baseline patient, with the scored criteria overridden."""
    data = dict(_BASE)
    data.update(overrides)
    return data


def published_band(score: float) -> str:
    """The published PESI class as a band slug.

    Written from Table 18's ranges (<=65 / 66-85 / 86-105 / 106-125 / >125), not
    from the module: the deleted `_get_risk_class` held this comparison, and
    design §6.2 keeps band logic out of the calculator.
    """
    if score <= 65:
        return "very_low"
    if score <= 85:
        return "low"
    if score <= 105:
        return "moderate"
    if score <= 125:
        return "high"
    return "very_high"


def published_class_for(score: float) -> str:
    """The class string Table 18 prints for that range, in its own words."""
    return {
        "very_low": "Class I (Very Low Risk)",
        "low": "Class II (Low Risk)",
        "moderate": "Class III (Moderate Risk)",
        "high": "Class IV (High Risk)",
        "very_high": "Class V (Very High Risk)",
    }[published_band(score)]


# One input per class boundary, on both sides of each of the four floors. Age
# alone reaches the first pair; the 30-point cancer item carries the rest, since
# the input model caps age at 120.
LADDER_FLOORS = [66, 86, 106, 126]
BOUNDARY_SCORES = [floor - 1 for floor in LADDER_FLOORS] + LADDER_FLOORS


def _input_for_score(score: int) -> dict:
    """An input whose PESI total is exactly `score`."""
    if score <= 120:
        return _input(age=score)
    return _input(age=score - 30, cancer_history=True)


# One input per class, the five the pre-migration file pinned by name.
INPUT_BY_CLASS = {
    "very_low": _input(age=30, sex="male"),
    "low": _input(age=55, cancer_history=True),
    "moderate": _input(age=55, cancer_history=True, heart_failure_history=True),
    "high": _input(
        age=55,
        cancer_history=True,
        heart_failure_history=True,
        chronic_lung_disease=True,
        heart_rate=120,
    ),
    "very_high": _input(
        age=80,
        sex="female",
        cancer_history=True,
        heart_failure_history=True,
        chronic_lung_disease=True,
        heart_rate=120,
        systolic_bp=85,
        respiratory_rate=35,
        temperature=35.5,
        altered_mental_status=True,
        oxygen_saturation=85.0,
    ),
}


class TestInputModel:
    """Tests for the PesiInput Pydantic model directly."""

    def test_valid_input(self):
        data = {
            "age": 55,
            "sex": "male",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "respiratory_rate": 16,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        }
        result = PesiInput.model_validate(data)
        assert result.age == 55
        assert result.sex == "male"
        assert result.heart_rate == 80
        assert result.systolic_bp == 120

    def test_invalid_age_too_low(self):
        with pytest.raises(ValidationError):
            PesiInput.model_validate(_input(age=10))

    def test_invalid_age_too_high(self):
        with pytest.raises(ValidationError):
            PesiInput.model_validate(_input(age=150))

    def test_missing_required_field(self):
        data = _input()
        del data["age"]
        with pytest.raises(ValidationError) as exc_info:
            PesiInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_invalid_heart_rate_too_low(self):
        with pytest.raises(ValidationError):
            PesiInput.model_validate(_input(heart_rate=10))

    def test_invalid_oxygen_saturation_above_100(self):
        with pytest.raises(ValidationError):
            PesiInput.model_validate(_input(oxygen_saturation=101.0))

    def test_invalid_temperature_out_of_range(self):
        with pytest.raises(ValidationError):
            PesiInput.model_validate(_input(temperature=25.0))

    def test_sex_short_forms_are_normalised(self):
        assert PesiInput.model_validate(_input(sex="M")).sex == "male"
        assert PesiInput.model_validate(_input(sex="F")).sex == "female"


class TestCalculate:
    @pytest.fixture
    def calculator(self):
        return PesiCalculator()

    def test_young_male_no_risk_factors_class_i(self, calculator):
        """Young male with no risk factors — Class I (Very Low Risk)."""
        result = calculator.calculate(_input(age=30, sex="male"))
        # age=30, male=10 => 40
        assert_value(result, POINTS_KEY, 40.0)
        assert_band(result, POINTS_KEY, "very_low", POINTS_BANDS)

    def test_female_all_risk_factors_class_v(self, calculator):
        """Female with all risk factors — Class V (Very High Risk)."""
        result = calculator.calculate(
            _input(
                age=80,
                sex="female",
                cancer_history=True,
                heart_failure_history=True,
                chronic_lung_disease=True,
                heart_rate=120,
                systolic_bp=85,
                respiratory_rate=35,
                temperature=35.5,
                altered_mental_status=True,
                oxygen_saturation=85.0,
            )
        )
        # age=80, cancer=30, hf=10, lung=10, hr=20, sbp=30, rr=20, temp=20, mental=60, spo2=20 => 300
        assert_value(result, POINTS_KEY, 300.0)
        assert_band(result, POINTS_KEY, "very_high", POINTS_BANDS)

    def test_class_ii_low_risk(self, calculator):
        """Patient scoring in Class II range (66-85)."""
        result = calculator.calculate(
            _input(age=55, cancer_history=True, heart_rate=90, oxygen_saturation=95.0)
        )
        # age=55, cancer=30 => 85
        assert_value(result, POINTS_KEY, 85.0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_class_iii_moderate_risk(self, calculator):
        """Patient scoring in Class III range (86-105)."""
        result = calculator.calculate(
            _input(
                age=55,
                cancer_history=True,
                heart_failure_history=True,
                heart_rate=90,
                oxygen_saturation=95.0,
            )
        )
        # age=55, cancer=30, hf=10 => 95
        assert_value(result, POINTS_KEY, 95.0)
        assert_band(result, POINTS_KEY, "moderate", POINTS_BANDS)

    def test_class_iv_high_risk(self, calculator):
        """Patient scoring in Class IV range (106-125)."""
        result = calculator.calculate(
            _input(
                age=55,
                cancer_history=True,
                heart_failure_history=True,
                chronic_lung_disease=True,
                heart_rate=120,
                systolic_bp=120,
                respiratory_rate=18,
                temperature=37.0,
                altered_mental_status=False,
                oxygen_saturation=95.0,
            )
        )
        # age=55, cancer=30, hf=10, lung=10, hr=20 => 125
        assert_value(result, POINTS_KEY, 125.0)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_heart_rate_threshold(self, calculator):
        """Test heart rate at threshold (110 should trigger)."""
        result = calculator.calculate(_input(age=30, sex="male", heart_rate=110))
        # age=30, male=10, hr_ge_110=20 => 60
        assert_value(result, POINTS_KEY, 60.0)

    def test_heart_rate_below_threshold(self, calculator):
        """Test heart rate below threshold (109 should not trigger)."""
        result = calculator.calculate(_input(age=30, sex="male", heart_rate=109))
        # age=30, male=10 => 40
        assert_value(result, POINTS_KEY, 40.0)

    def test_systolic_bp_below_threshold(self, calculator):
        """Test systolic BP below 100 triggers points."""
        result = calculator.calculate(_input(age=30, sex="female", systolic_bp=99))
        # age=30, sbp_lt_100=30 => 60
        assert_value(result, POINTS_KEY, 60.0)

    def test_systolic_bp_at_threshold(self, calculator):
        """Test systolic BP at exactly 100 does not trigger."""
        result = calculator.calculate(_input(age=30, sex="female", systolic_bp=100))
        # age=30 => 30
        assert_value(result, POINTS_KEY, 30.0)

    def test_temperature_below_threshold(self, calculator):
        """Test temperature below 36.0 triggers points."""
        result = calculator.calculate(_input(age=30, sex="female", temperature=35.9))
        # age=30, temp_lt_36=20 => 50
        assert_value(result, POINTS_KEY, 50.0)

    def test_altered_mental_status(self, calculator):
        """Test altered mental status adds 60 points."""
        result = calculator.calculate(
            _input(age=30, sex="female", altered_mental_status=True)
        )
        # age=30, mental=60 => 90
        assert_value(result, POINTS_KEY, 90.0)
        assert_band(result, POINTS_KEY, "moderate", POINTS_BANDS)

    def test_oxygen_saturation_below_threshold(self, calculator):
        """Test SpO2 below 90 triggers points."""
        result = calculator.calculate(
            _input(age=30, sex="female", oxygen_saturation=89.9)
        )
        # age=30, spo2_lt_90=20 => 50
        assert_value(result, POINTS_KEY, 50.0)

    def test_the_respiratory_rate_boundary_is_strict_as_the_table_prints(self, calculator):
        """Table 7: "Respiratory rate >30 breaths per min" - so 30 scores nothing.

        The only PESI vital-sign row printed with a strict comparator on the high
        side; the pulse row is ">=110 b.p.m.". A patient at exactly 30 was awarded
        20 points before the 2026-12-24 pass, which could move them down a class.
        """
        at_thirty = calculator.calculate(
            _input(age=30, sex="female", respiratory_rate=30)
        )
        assert_value(at_thirty, POINTS_KEY, 30.0)
        at_thirty_one = calculator.calculate(
            _input(age=30, sex="female", respiratory_rate=31)
        )
        assert_value(at_thirty_one, POINTS_KEY, 50.0)


class TestCalculatorMetadata:
    """Tests for PesiCalculator metadata."""

    @pytest.fixture
    def calculator(self):
        return PesiCalculator()

    def test_calculator_name(self, calculator):
        assert calculator.name == "pesi"

    def test_calculator_description(self, calculator):
        assert "pulmonary embolism" in calculator.description.lower()

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is PesiInput

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` and `_get_risk_class` are deleted, not shimmed."""
        assert not hasattr(PesiCalculator, "_get_risk_level")
        assert not hasattr(PesiCalculator, "_get_risk_class")
        assert not hasattr(PesiCalculator, "_calculate_from_validated")

    def test_the_class_map_that_discarded_the_label_is_gone(self):
        """Audit defect 9: the class string was computed, then reduced to a slug.

        The reduction step is deleted along with the map, so the only class table
        left in the module maps a slug *to* the published string.
        """
        assert not hasattr(PESI_MODULE, "_PESI_RISK_LEVEL_MAP")
        assert not hasattr(PESI_MODULE, "_PESI_RISK_CLASSES")


class TestPublishedBandLadder:
    """The declared ladder must reproduce the published five classes.

    Checked against `published_band` / `published_class_for` at both sides of
    every floor, so a floor cannot drift by one point (design §6.3: Table 18's
    "Class I <=65" becomes `low.at_least = 66` on the integer grid).
    """

    @pytest.fixture
    def calculator(self):
        return PesiCalculator()

    @pytest.mark.parametrize("score", BOUNDARY_SCORES)
    def test_both_sides_of_every_floor(self, calculator, score):
        result = calculator.calculate(_input_for_score(score))
        assert_value(result, POINTS_KEY, float(score))
        assert_band(result, POINTS_KEY, published_band(score), POINTS_BANDS)
        assert result.audit.published_class == published_class_for(score)

    @pytest.mark.parametrize("floor", LADDER_FLOORS)
    def test_the_floor_itself_takes_the_higher_rung(self, floor):
        """`at_least` is inclusive, so 66 is Class II and 65 is Class I."""
        assert published_band(floor) != published_band(floor - 1)

    @pytest.mark.parametrize("slug", sorted(INPUT_BY_CLASS))
    def test_every_class_is_reachable_and_named(self, calculator, slug):
        result = calculator.calculate(INPUT_BY_CLASS[slug])
        assert_band(result, POINTS_KEY, slug, POINTS_BANDS)

    def test_ladder_is_stated_on_the_integer_grid_it_bands(self):
        """Precision 0 means the base rounds to whole points before banding.

        Age is an integer and every coefficient is an integer, so the total is an
        integer and a floor between two integers would be unreachable (design §6.3).
        """
        assert PESI_POINTS.precision == 0
        floors = [
            band.at_least for band in PESI_LADDER.bands if band.at_least is not None
        ]
        assert floors == POINTS_BANDS
        assert all(floor == round(floor) for floor in floors)

    def test_published_class_table_is_keyed_by_the_declared_slugs(self):
        """The two names for a rung cannot drift apart.

        The table's keys are exactly the ladder's slugs, so adding a rung without
        its published name is an error rather than a `KeyError` at call time.
        """
        assert set(PESI_PUBLISHED_CLASS) == {band.slug for band in PESI_LADDER.bands}
        assert PESI_PUBLISHED_CLASS == {
            published_band(score): published_class_for(score)
            for score in BOUNDARY_SCORES
        }


class TestPublishedClassAudit:
    """`PesiAudit.published_class` carries the label the guideline prints."""

    @pytest.fixture
    def calculator(self):
        return PesiCalculator()

    def test_audit_is_typed_and_holds_only_the_class(self, calculator):
        result = calculator.calculate(INPUT_BY_CLASS["high"])
        assert isinstance(result.audit, PesiAudit)
        assert result.audit.model_dump() == {"published_class": "Class IV (High Risk)"}

    @pytest.mark.parametrize(
        "slug,expected",
        [
            ("very_low", "Class I (Very Low Risk)"),
            ("low", "Class II (Low Risk)"),
            ("moderate", "Class III (Moderate Risk)"),
            ("high", "Class IV (High Risk)"),
            ("very_high", "Class V (Very High Risk)"),
        ],
    )
    def test_each_class_carries_its_published_name(self, calculator, slug, expected):
        assert calculator.calculate(INPUT_BY_CLASS[slug]).audit.published_class == expected

    def test_the_class_is_not_duplicated_into_the_band_fields(self, calculator):
        """One band per measure: the slug bands, the Roman numeral is audit copy."""
        measure = get_measure(calculator.calculate(INPUT_BY_CLASS["moderate"]), POINTS_KEY)
        assert measure.band == "moderate"
        assert "Class" not in measure.band
        assert all("Class" not in slug for slug in measure.band_scale)


class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return PesiCalculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(INPUT_BY_CLASS["very_low"]), RiskResult)

    def test_headline_is_the_points_measure(self, calculator):
        for params in INPUT_BY_CLASS.values():
            assert_headline(calculator.calculate(params), POINTS_KEY)

    def test_one_measure_only(self, calculator):
        """Compared as a list of one: `scores[]` order carries no meaning (design §5.1)."""
        keys = [m.key for m in calculator.calculate(INPUT_BY_CLASS["low"]).scores]
        assert keys == [POINTS_KEY]

    def test_measure_carries_its_own_unit_horizon_and_ladder(self, calculator):
        """`horizon` is `30d`, the guideline's own phrase (design §5.3).

        It is not coerced to `1m`, and it is not `not_time_indexed`: the 30-day
        timeframe is the whole meaning of the instrument.
        """
        measure = get_measure(calculator.calculate(INPUT_BY_CLASS["low"]), POINTS_KEY)
        assert measure.label == PESI_POINTS.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "30d"
        assert measure.outcome == "all_cause_mortality"
        assert measure.band_scale == [
            "very_low",
            "low",
            "moderate",
            "high",
            "very_high",
        ]

    @pytest.mark.parametrize(
        "slug,expected",
        [
            ("very_low", "PESI severity points: 40.0 points — very_low."),
            ("very_high", "PESI severity points: 300.0 points — very_high."),
        ],
    )
    def test_interpretation_is_the_banded_template(self, calculator, slug, expected):
        """No proximity clause far from a floor (design §8.3)."""
        measure = get_measure(calculator.calculate(INPUT_BY_CLASS[slug]), POINTS_KEY)
        assert measure.interpretation == expected

    def test_interpretation_carries_a_proximity_clause_near_a_floor(self, calculator):
        """65 is one point under the `low` floor on a 20-point rung width.

        The clause quotes only this measure's own value and threshold, which is
        what makes the payload verifiable from its own fields (design §8.4).
        """
        measure = get_measure(calculator.calculate(_input(age=65)), POINTS_KEY)
        assert measure.value == 65.0
        assert measure.band == "very_low"
        assert measure.interpretation == (
            "PESI severity points: 65.0 points — very_low. "
            "65.0 sits just below the low threshold of 66.0."
        )

    def test_no_assumptions_and_no_warnings_are_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or bucketed, and the measure is
        banded, so the base emits no standing warning."""
        result = calculator.calculate(INPUT_BY_CLASS["very_high"])
        assert result.assumptions == []
        assert result.warnings == []
