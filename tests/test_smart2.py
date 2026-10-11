"""Tests for the SMART2 secondary-prevention risk calculator, migrated to the envelope.

All coefficients, baseline risks and regional ratios are those of Supplementary
Table 2 of the updated SMART2 algorithm:

    Estimation of recurrent atherosclerotic cardiovascular event risk in
    patients with established cardiovascular disease: the updated SMART2
    algorithm. Eur Heart J 2022;43(18):1715-1727. doi:10.1093/eurheartj/ehac056.

Verification strategy. SMART2 publishes no worked patient, no per-item table and
no risk categories, so the pins here are of two kinds. `TestReferenceCalculation`
re-derives all ten horizons from the coefficients and baseline risks transcribed
*in the test*, which pins the wiring — one linear predictor, one exponent, ten
baseline risks — independently of the module. `TestTenHorizons` pins the ten
values the pre-migration module produced for the example patient its goldens
already used, at every horizon 1y..10y.

Every expected number carries over verbatim (design §17.1). The pre-migration
file pinned that patient only by bounds (`score > 0`, `score <= 100`), so the
numbers below are the pre-migration module's own output, read from
`git show HEAD:cardioriskmcp/calculators/smart2.py`; the migration commit body
records a 24,440-call sweep of that module against this one with zero value
mismatches on both the rounded payload and the raw floats.

What changed is the shape. One score for the selected `years` becomes ten
measures, `ascvd_risk_1y` … `ascvd_risk_10y`, and `years` moves only the
`headline` pointer (design §5.2). The `"Not available"` risk level is gone: all
ten measures are declared `NoBandsPublished` with one shared reason, so the base
emits a single design §6.6 standing warning naming all ten. The `years` default
is now disclosed as a `defaulted_selector` assumption (design §9.3).
"""

import math
import re

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.smart2 import (
    ASCVD_RISK_MEASURES,
    _NO_BANDS_REASON,
    Smart2Calculator,
    Smart2Input,
    RegionRisk,
    _headline_for,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.warning_codes import WARNING_CODES
from tests.helpers.envelope import (
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)

# The ten measure keys this calculator declares, in horizon order (Appendix A).
YEARS = tuple(range(1, 11))
ALL_KEYS = tuple(f"ascvd_risk_{years}y" for years in YEARS)
HEADLINE_DEFAULT_KEY = "ascvd_risk_10y"

# The patient `test_smart2_calculation_example` used before the migration, and
# the ten values the pre-migration module returns for it. `years` selects which
# one is the headline; the other nine were computed but discarded.
GOLDEN_PATIENT = {
    "age": 65,
    "sex": "male",
    "aspirin": True,
    "current_smoking": False,
    "diabetes": True,
    "systolic_bp": 140,
    "non_hdl_c": 3.8,
    "egfr": 72,
    "hscrp": 2.1,
    "years_since_ascvd": 5,
    "cad": True,
    "cevd": False,
    "pad": False,
    "aaa": False,
    "region": "europe_low",
}
GOLDEN_BY_YEAR = {
    1: 33.2,
    2: 49.23,
    3: 60.64,
    4: 70.95,
    5: 79.23,
    6: 85.15,
    7: 89.74,
    8: 93.02,
    9: 95.43,
    10: 96.88,
}

# A younger patient with fewer risk factors, the low end of the model's range:
# 4.4% at one year rather than 33.2%, and the sample that keeps the contract
# suite away from the saturated corner.
LOW_PATIENT = {
    "age": 45,
    "sex": "female",
    "aspirin": False,
    "current_smoking": False,
    "diabetes": False,
    "systolic_bp": 118,
    "non_hdl_c": 2.4,
    "egfr": 95,
    "hscrp": 0.6,
    "years_since_ascvd": 1,
    "cad": True,
    "cevd": False,
    "pad": False,
    "aaa": False,
    "region": "australia",
}
LOW_BY_YEAR = {
    1: 4.4,
    2: 7.28,
    3: 9.87,
    4: 12.87,
    5: 16.06,
    6: 19.15,
    7: 22.41,
    8: 25.67,
    9: 29.1,
    10: 32.06,
}

# A patient whose hazard is large enough that the 9- and 10-year risks round to
# exactly 100.0. Kept as a behaviour pin: `smart2` contains no `[0, 100]` clamp,
# so nothing is clamped and nothing is disclosed (see `TestNoClampInThisModule`).
SATURATED_PATIENT = {
    "age": 55,
    "sex": "female",
    "aspirin": False,
    "current_smoking": True,
    "diabetes": False,
    "systolic_bp": 150,
    "non_hdl_c": 4.5,
    "egfr": 55,
    "hscrp": 6.0,
    "years_since_ascvd": 8,
    "cad": False,
    "cevd": True,
    "pad": True,
    "aaa": False,
    "region": "north_america",
}


def patient(overrides: dict | None = None, **extra) -> dict:
    """The golden patient with overrides applied."""
    return {**GOLDEN_PATIENT, **(overrides or {}), **extra}


def key_for(years: int) -> str:
    """The measure naming the `years`-year horizon."""
    return f"ascvd_risk_{years}y"


def names_key(message: str, key: str) -> bool:
    """Whether the warning message names `key` rather than a longer key sharing its prefix."""
    return re.search(rf"(?<![a-z0-9_]){re.escape(key)}(?![a-z0-9_])", message) is not None


@pytest.fixture
def calculator():
    return Smart2Calculator()


class TestInputModel:
    """Tests for the Smart2Input Pydantic model directly."""

    def test_valid_input_and_years_default(self):
        validated = Smart2Input.model_validate(GOLDEN_PATIENT)
        assert validated.years == 10
        assert validated.region is RegionRisk.EUROPE_LOW

    @pytest.mark.parametrize(
        "missing_field",
        [
            "age", "sex", "aspirin", "current_smoking", "diabetes", "systolic_bp",
            "non_hdl_c", "egfr", "hscrp", "years_since_ascvd", "cad", "cevd",
            "pad", "aaa", "region",
        ],
    )
    def test_every_predictor_is_required(self, missing_field):
        """No predictor is optional: there is no imputed default to disclose."""
        data = {k: v for k, v in GOLDEN_PATIENT.items() if k != missing_field}
        with pytest.raises(ValidationError):
            Smart2Input.model_validate(data)

    @pytest.mark.parametrize("years", [0, 11, -1])
    def test_years_outside_the_baseline_table_is_rejected(self, years):
        """`_BASELINE_RISK` has exactly the keys 1..10, so no other horizon exists."""
        with pytest.raises(ValidationError):
            Smart2Input.model_validate(patient(years=years))

    @pytest.mark.parametrize("years", [1, 5, 10])
    def test_every_published_horizon_is_accepted(self, years):
        assert Smart2Input.model_validate(patient(years=years)).years == years

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("EUROPE-LOW", RegionRisk.EUROPE_LOW),
            ("  north america ", RegionRisk.NORTH_AMERICA),
            ("europe_very_high", RegionRisk.EUROPE_VERY_HIGH),
            ("Japan", RegionRisk.JAPAN),
            (RegionRisk.ASIA, RegionRisk.ASIA),
        ],
    )
    def test_region_normalization(self, raw, expected):
        assert Smart2Input.model_validate(patient(region=raw)).region is expected

    @pytest.mark.parametrize("raw", ["europe", "worldwide", "low", ""])
    def test_unknown_region_rejected(self, raw):
        with pytest.raises(ValidationError):
            Smart2Input.model_validate(patient(region=raw))

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [("M", "male"), ("m", "male"), ("female", "female"), (" F ", "female")],
    )
    def test_sex_normalization(self, raw, expected):
        assert Smart2Input.model_validate(patient(sex=raw)).sex == expected

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("age", -5),
            ("systolic_bp", 49),
            ("systolic_bp", 301),
            ("non_hdl_c", 0.0),
            ("egfr", 9),
            ("hscrp", 0.0),
            ("years_since_ascvd", -1),
        ],
    )
    def test_predictor_domain_bounds(self, field, value):
        with pytest.raises(ValidationError):
            Smart2Input.model_validate(patient(**{field: value}))


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "smart2"

    def test_score_unit(self, calculator):
        assert calculator.score_unit == "percentage"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is Smart2Input

    def test_description_names_the_measure_family_and_not_the_deleted_fields(self, calculator):
        """The old description promised an "n years, or lifetime horizon" score.

        There is no lifetime horizon in this model — `years` is bounded 1..10 and
        no `ascvd_risk_lifetime` measure exists — and `risk_level` is gone, so the
        discovery text points at the ten keys instead.
        """
        description = calculator.description
        for gone in ("risk_level", "Not available", "lifetime"):
            assert gone not in description
        for fragment in ("ascvd_risk_1y", "ascvd_risk_10y", "headline"):
            assert fragment in description

    def test_schema_lists_every_input_field(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        # `years` is the one optional field; the patient dict omits it to keep the
        # default path under test.
        assert set(GOLDEN_PATIENT) | {"years"} == set(properties)


class TestMeasureDeclarations:
    """The Appendix A row for `smart2`, pinned as data.

    `ascvd_risk_1y` … `ascvd_risk_10y`, one per horizon the baseline table
    publishes, percent at 2 dp, all `NO_BANDS_PUBLISHED`.
    """

    def test_ten_measures_declared_in_horizon_order(self):
        assert [spec.key for spec in ASCVD_RISK_MEASURES] == list(ALL_KEYS)
        assert Smart2Calculator.measures == ASCVD_RISK_MEASURES

    def test_every_measure_identity(self):
        for years, spec in zip(YEARS, ASCVD_RISK_MEASURES):
            assert spec.key == key_for(years)
            assert spec.horizon == f"{years}y"
            assert spec.label == (
                f"{years}-year risk of a recurrent atherosclerotic cardiovascular event"
            )
            assert spec.unit == "percent"
            assert spec.direction == "higher_is_worse"
            assert spec.outcome == "recurrent_atherosclerotic_cardiovascular_event"
            assert spec.precision == 2

    def test_all_ten_share_one_unbanded_reason(self):
        """One reason string, so the base emits one §6.6 warning naming all ten."""
        for spec in ASCVD_RISK_MEASURES:
            assert spec.bands.reason == _NO_BANDS_REASON

    def test_no_measure_declares_actions(self):
        """Design §7: no source node attaches a clinical action to a SMART2 threshold.

        The paper's 15-30% decision-curve thresholds are net-benefit analysis
        bounds, not a recommendation, so they are not an `Action`.
        """
        for spec in ASCVD_RISK_MEASURES:
            assert spec.actions is None

    def test_no_measure_can_return_null(self):
        """Every horizon has a published baseline risk, so no `null_reason` is declared."""
        for spec in ASCVD_RISK_MEASURES:
            assert spec.null_reason is None

    def test_headline_is_the_selected_horizon(self):
        for years in YEARS:
            assert _headline_for(Smart2Input.model_validate(patient(years=years))) == key_for(years)

    def test_guideline_is_anchored_to_the_ckd_episode(self, calculator):
        guideline = calculator.guideline
        assert guideline.episode == "ehag098"
        # No categories are published, so there is no band node to cite; the
        # definition node is marked unconfirmed in the audit table and Task 29's
        # design §16 pass fills it.
        assert guideline.bands is None
        assert guideline.definition is None
        assert guideline.recommendation.startswith("tbl_ehag098-ILT7 (Class I, Level B")
        assert "ehac056" in guideline.primary_publication


class TestReferenceCalculation:
    """All ten horizons re-derived from the publication, not from the module.

    The coefficients and baseline risks are transcribed here from SMART2
    Supplementary Table 2 independently of `smart2.py`, so this pins the wiring
    the migration depends on: one linear predictor, one exponent that does not
    depend on the horizon, and ten baseline risks.
    """

    COEFFICIENTS = {
        "aaa": 0.330356631, "age": -0.03496022, "age_sq": 0.000551072,
        "aspirin": -0.21072103, "cad": 0.294701954, "egfr": -0.03967521,
        "egfr_sq": 0.000218613, "log_hscrp": 0.151760173, "smoking": 0.345583271,
        "cevd": 0.34831786, "diabetes": 0.318170659, "log_non_hdl": 0.540364249,
        "pad": 0.22446658, "sbp": 0.018913154, "male": 0.287658743,
        "years_since_ascvd": 0.047699585, "years_since_ascvd_sq": -0.00164973,
    }
    BASELINE_RISK = {
        1: 0.020867965, 2: 0.03481669, 3: 0.047574783, 4: 0.06257936,
        5: 0.07887031, 6: 0.094891922, 7: 0.112217969, 8: 0.129898521,
        9: 0.149001544, 10: 0.165822797,
    }
    EUROPE_LOW_RATIO = 0.81590
    MEAN_LP = -0.0463729

    def expected_values_for_golden_patient(self) -> dict[str, float]:
        c = self.COEFFICIENTS
        lp = 0.0
        lp += c["aaa"] * 0
        lp += c["age"] * 65
        lp += c["age_sq"] * 65 ** 2
        lp += c["aspirin"] * 1
        lp += c["cad"] * 1
        lp += c["egfr"] * 72
        lp += c["egfr_sq"] * 72 ** 2
        lp += c["log_hscrp"] * math.log(2.1)
        lp += c["smoking"] * 0
        lp += c["cevd"] * 0
        lp += c["diabetes"] * 1
        lp += c["log_non_hdl"] * math.log(3.8)
        lp += c["pad"] * 0
        lp += c["sbp"] * 140
        lp += c["male"] * 1
        lp += c["years_since_ascvd"] * 5
        lp += c["years_since_ascvd_sq"] * 5 ** 2

        exponent = math.exp(lp - self.MEAN_LP - math.log(self.EUROPE_LOW_RATIO))
        return {
            key_for(years): round((1 - math.pow(1 - baseline, exponent)) * 100, 2)
            for years, baseline in self.BASELINE_RISK.items()
        }

    def test_all_ten_measures_match_the_hand_derivation(self, calculator):
        expected = self.expected_values_for_golden_patient()
        result = calculator.calculate(GOLDEN_PATIENT)
        for key, value in expected.items():
            assert_value(result, key, value)

    def test_the_hand_derivation_produces_the_pinned_numbers(self):
        """The two independent statements of the golden values agree."""
        assert self.expected_values_for_golden_patient() == {
            key_for(years): value for years, value in GOLDEN_BY_YEAR.items()
        }


class TestTenHorizons:
    """The design §5.2 consequence for a one-predictor, ten-baseline model."""

    def test_every_call_returns_all_ten_measures(self, calculator):
        for data in (patient(), patient(years=1), patient(years=7, region="asia")):
            keys = [measure.key for measure in calculator.calculate(data).scores]
            assert len(keys) == len(set(keys)) == 10
            assert set(keys) == set(ALL_KEYS)

    @pytest.mark.parametrize("years", YEARS)
    def test_headline_equals_the_years_selector(self, calculator, years):
        assert_headline(calculator.calculate(patient(years=years)), key_for(years))

    def test_default_call_points_at_the_ten_year_measure(self, calculator):
        assert_headline(calculator.calculate(GOLDEN_PATIENT), HEADLINE_DEFAULT_KEY)

    @pytest.mark.parametrize("years", YEARS)
    def test_golden_patient_value_at_every_horizon(self, calculator, years):
        """The pre-migration `score` for this patient, at each of the ten horizons."""
        assert_value(calculator.calculate(patient(years=years)), key_for(years), GOLDEN_BY_YEAR[years])

    @pytest.mark.parametrize("years", YEARS)
    def test_low_risk_patient_value_at_every_horizon(self, calculator, years):
        result = calculator.calculate({**LOW_PATIENT, "years": years})
        assert_value(result, key_for(years), LOW_BY_YEAR[years])

    def test_the_original_example_bounds_still_hold(self, calculator):
        """`score > 0` and `score <= 100` carried over onto the headline measure."""
        measure = get_measure(calculator.calculate(GOLDEN_PATIENT), HEADLINE_DEFAULT_KEY)
        assert measure.value > 0
        assert measure.value <= 100

    def test_risk_increases_with_horizon(self, calculator):
        """A longer horizon cannot be a smaller risk: the baselines are increasing."""
        for profile in (GOLDEN_PATIENT, LOW_PATIENT, SATURATED_PATIENT):
            values = [
                get_measure(calculator.calculate({**profile, "years": years}), key_for(years)).value
                for years in YEARS
            ]
            assert all(later >= earlier for earlier, later in zip(values, values[1:])), profile
            assert values[0] < values[-1], profile

    def test_the_selected_horizon_is_not_moved_by_the_selector(self, calculator):
        """`years` points at a measure; it does not change any measure's value."""
        by_year = {
            years: {
                measure.key: measure.value
                for measure in calculator.calculate(patient(years=years)).scores
            }
            for years in (1, 5, 10)
        }
        assert by_year[1] == by_year[5] == by_year[10]

    def test_values_are_on_the_declared_two_decimal_grid(self, calculator):
        for profile in (GOLDEN_PATIENT, LOW_PATIENT, SATURATED_PATIENT):
            for measure in calculator.calculate(profile).scores:
                assert measure.value == round(measure.value, 2)


class TestRegionNormalization:
    def test_normalized_region_gives_the_same_ten_values(self, calculator):
        """The pre-migration normalization test, now pinned across the whole family."""
        plain = calculator.calculate(GOLDEN_PATIENT)
        messy = calculator.calculate(patient(region="EUROPE-LOW"))
        assert [m.value for m in plain.scores] == [m.value for m in messy.scores]
        assert [m.key for m in plain.scores] == [m.key for m in messy.scores]

    @pytest.mark.parametrize(
        "region",
        [
            "europe_low", "europe_moderate", "europe_high", "europe_very_high",
            "asia", "australia", "japan", "north_america", "latin_america",
        ],
    )
    def test_every_region_produces_a_value_at_every_horizon(self, calculator, region):
        """Each of the nine ratios is defined, so no horizon is ever null."""
        result = calculator.calculate(patient(region=region))
        for key in ALL_KEYS:
            assert get_measure(result, key).value is not None


class TestNoBandsPublished:
    def test_no_measure_is_ever_banded(self, calculator):
        """Replaces the pre-migration assertion that `risk_level` was "Not available"."""
        for data in (patient(), patient(years=3), {**LOW_PATIENT, "years": 10}):
            result = calculator.calculate(data)
            for key in ALL_KEYS:
                assert_no_band(result, key)

    def test_one_standing_warning_naming_all_ten_keys(self, calculator):
        """The base emits it from the declarations: one warning, one reason, ten keys."""
        result = calculator.calculate(GOLDEN_PATIENT)
        warnings = assert_warning(result, "no_published_risk_categories")
        assert len(warnings) == 1
        message = warnings[0].message
        assert _NO_BANDS_REASON in message
        assert [key for key in ALL_KEYS if names_key(message, key)] == list(ALL_KEYS)

    def test_the_standing_warning_is_the_only_warning(self, calculator):
        for data in (patient(), patient(years=1), {**SATURATED_PATIENT, "years": 10}):
            codes = {warning.code for warning in calculator.calculate(data).warnings}
            assert codes == {"no_published_risk_categories"}
            # Separate assert: `==` chained with `<=` would parse as a comparison
            # chain, and a future superset check would silently drop the
            # registered-vocabulary guarantee.
            assert codes <= WARNING_CODES


class TestAssumptions:
    def test_defaulted_years_is_recorded(self, calculator):
        """Design §9.3: `years` defaults to 10 and moves the headline (design §5.2)."""
        result = calculator.calculate(GOLDEN_PATIENT)
        records = [a for a in result.assumptions if a.kind == "defaulted_selector"]
        assert len(records) == 1
        assert records[0].field == "years"
        assert records[0].value == 10
        assert HEADLINE_DEFAULT_KEY in records[0].reason

    @pytest.mark.parametrize("years", [1, 4, 10])
    def test_supplied_years_records_nothing(self, calculator, years):
        assert calculator.calculate(patient(years=years)).assumptions == []

    def test_no_ladder_selected_record(self, calculator):
        """No `ByInput` ladder exists here, so nothing may claim a bucket was chosen."""
        assert not [
            a for a in calculator.calculate(GOLDEN_PATIENT).assumptions
            if a.kind == "ladder_selected"
        ]

    def test_a_defaulted_selector_is_never_a_warning(self, calculator):
        """§9.1: a default hides nothing now, so it is a record and not a warning."""
        result = calculator.calculate(GOLDEN_PATIENT)
        assert not [w for w in result.warnings if w.code == "defaulted_selector"]


class TestNoClampInThisModule:
    """Pinning the absence of a `[0, 100]` clamp, for the §9.4 source check.

    The audit's defect 6 and the design §9.3 catalogue both list `smart2` among
    the calculators that clamp with `max(0, min(100, risk))`. This module
    contains no such expression, and it needs none: `1 - (1 - b) ** e` with
    `0 < b < 1` and `e > 0` is confined to `(0, 100)` for every input the model
    accepts, which the migration sweep confirmed over 24,440 calls (largest
    payload value 100.0, reached by rounding). Adding a clamp or a
    `result_clamped` disclosure here would describe an adjustment that does not
    happen, so the behaviour is pinned as it is and the catalogue row is left for
    a ruling.
    """

    def test_a_saturated_patient_prints_100_and_nothing_is_disclosed(self, calculator):
        result = calculator.calculate({**SATURATED_PATIENT, "years": 10})
        assert_value(result, "ascvd_risk_10y", 100.0)
        assert not [a for a in result.assumptions if a.kind == "result_clamped"]
        assert not [w for w in result.warnings if w.code == "result_clamped"]

    def test_no_value_leaves_the_published_range(self, calculator):
        for profile in (GOLDEN_PATIENT, LOW_PATIENT, SATURATED_PATIENT):
            for measure in calculator.calculate(profile).scores:
                assert 0.0 <= measure.value <= 100.0


class TestEnvelopeShape:
    """The shape every migrated calculator must produce (design §17.2)."""

    def test_result_is_a_risk_result(self, calculator):
        result = calculator.calculate(GOLDEN_PATIENT)
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "smart2"
        assert set(result.model_dump().keys()) == {
            "calculator_id", "guideline", "headline", "scores",
            "audit", "assumptions", "warnings",
        }

    def test_audit_is_null(self, calculator):
        """Design §13 and decision 12: SMART2 has no per-item breakdown to report.

        The 17 coefficient terms are a regression equation, not scored items, so
        there is nothing of the `item_points` / `criteria_present` kind to carry.
        """
        assert calculator.calculate(GOLDEN_PATIENT).audit is None

    def test_every_interpretation_uses_the_no_categories_template(self, calculator):
        """Design §8.2: label, value in the measure's own unit, then the fixed clause."""
        result = calculator.calculate(GOLDEN_PATIENT)
        assert get_measure(result, HEADLINE_DEFAULT_KEY).interpretation == (
            "10-year risk of a recurrent atherosclerotic cardiovascular event: "
            "96.88%. No published risk categories — do not categorise."
        )
        assert get_measure(result, "ascvd_risk_1y").interpretation == (
            "1-year risk of a recurrent atherosclerotic cardiovascular event: "
            "33.2%. No published risk categories — do not categorise."
        )
        for measure in result.scores:
            assert measure.interpretation.endswith(". No published risk categories — do not categorise.")

    def test_no_sentinel_band_strings_anywhere(self, calculator):
        """The two strings the contract replaces must not survive in the payload."""
        dumped = calculator.calculate(GOLDEN_PATIENT).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped


class TestInvalidInput:
    def test_invalid_input_raises_validation_error(self, calculator):
        """The pre-migration `test_smart2_invalid_input`, carried over."""
        invalid_input = {
            "age": -5,
            "sex": "invalid_sex",
            "systolic_bp": 140,
            "non_hdl_c": 3.8,
            "egfr": 72,
            "hscrp": 2.1,
            "years_since_ascvd": 5,
            "region": "invalid_region",
        }
        with pytest.raises(ValidationError):
            calculator.calculate(invalid_input)
