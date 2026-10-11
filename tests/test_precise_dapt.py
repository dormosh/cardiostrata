"""Tests for PRECISE-DAPT Score calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `precise_dapt_points` measure and the
risk group is its band on the Appendix A ladder `non_high_bleeding_risk`/None ·
`high_bleeding_risk`/25. The old `score_type` assertion becomes the measure's own
`unit`.

The published rule is one cut, at 25: "Patients with a PRECISE-DAPT score of >=25
are regarded as high bleeding risk." `TestPublishedBandLadder` pins both sides of
it and the value exactly on it, because a binary ladder with an inclusive floor is
where an off-by-one would hide.
"""

import pytest
from typing import Any
from pydantic import ValidationError

from cardioriskmcp.calculators.precise_dapt import (
    PRECISE_DAPT_POINTS,
    PreciseDaptCalculator,
    PreciseDaptInput,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_value,
    get_measure,
)

# The one measure this calculator declares (design §13).
POINTS_KEY = "precise_dapt_points"

# Appendix A: `non_high_bleeding_risk`/None · `high_bleeding_risk`/25, precision
# 0, on the integer grid the total moves on (design §6.3).
POINTS_BANDS = [25.0]


def _base_input(**overrides: Any) -> dict:
    """Return a base valid input with optional overrides."""
    base = {
        "age": 50,
        "hemoglobin": 14.0,
        "wbc_count": 7.0,
        "creatinine_clearance": 100.0,
        "prior_spontaneous_bleeding": False,
    }
    base.update(overrides)
    return base


def published_band(score: int) -> str:
    """The published rule: >=25 is high bleeding risk, below it is not.

    Written from the guideline wording rather than from the module: the deleted
    `_get_risk_level` used to hold this comparison, and design §6.2 keeps band
    logic out of the calculator.
    """
    return "high_bleeding_risk" if score >= 25 else "non_high_bleeding_risk"


# Inputs reaching both sides of the 25 cut, including the cut itself and the two
# grid neighbours. Each total is spelled out so the table can be checked by hand.
CASES = [
    # age 20 (0) only - the floor of the reachable range.
    ("0_age_20", 0, _base_input(age=20, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=100.0)),
    # age 44 (24) - one point below the cut.
    ("24_age_44", 24, _base_input(age=44, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=100.0)),
    # age 45 (25) - exactly on the inclusive floor.
    ("25_age_45", 25, _base_input(age=45, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=100.0)),
    # CrCl <30 alone (25) - the cut reached from a different component.
    ("25_crcl_20", 25, _base_input(age=20, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=20.0)),
    # prior spontaneous bleeding alone (26) - one above the cut.
    ("26_prior_bleeding", 26, _base_input(age=20, hemoglobin=14.0, wbc_count=5.0,
                                          creatinine_clearance=100.0,
                                          prior_spontaneous_bleeding=True)),
    # age 30 (10) + Hb 10.5 (12) + WBC 12 (5) + CrCl 100 (0) = 27.
    ("27_mixed", 27, _base_input(age=30, hemoglobin=10.5, wbc_count=12.0, creatinine_clearance=100.0)),
    # age 65 (30, capped) + Hb 9 (15) + WBC 22 (15) + CrCl 20 (25) + bleeding (26)
    # = 111, the ceiling `test_high_risk_patient` pins.
    ("111_ceiling", 111, _base_input(age=65, hemoglobin=9.0, wbc_count=22.0,
                                     creatinine_clearance=20.0,
                                     prior_spontaneous_bleeding=True)),
]


class TestInputModel:
    """Tests for the PreciseDaptInput Pydantic model directly."""

    def test_valid_input(self):
        data = _base_input()
        result = PreciseDaptInput.model_validate(data)
        assert result.age == 50
        assert result.hemoglobin == 14.0
        assert result.prior_spontaneous_bleeding is False

    def test_invalid_age_too_low(self):
        data = _base_input(age=15)
        with pytest.raises(ValidationError):
            PreciseDaptInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = _base_input(age=100)
        with pytest.raises(ValidationError):
            PreciseDaptInput.model_validate(data)

    def test_missing_required_field(self):
        data = _base_input()
        del data["age"]
        with pytest.raises(ValidationError) as exc_info:
            PreciseDaptInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors


class TestCalculate:
    @pytest.fixture
    def calculator(self):
        return PreciseDaptCalculator()

    def test_minimal_score(self, calculator):
        """Age 20, Hb >= 13, WBC < 10, CrCl >= 90, no prior bleeding => 0 + 0 + 0 + 0 + 0 = 0."""
        input_data = _base_input(
            age=20,
            hemoglobin=14.0,
            wbc_count=5.0,
            creatinine_clearance=100.0,
            prior_spontaneous_bleeding=False,
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 0)
        assert_band(result, POINTS_KEY, "non_high_bleeding_risk", POINTS_BANDS)

    def test_age_points(self, calculator):
        """Age 50 => 30 age points (capped at 30). Hb>=13, WBC<10, CrCl>=90 => 30."""
        input_data = _base_input(
            age=50,
            hemoglobin=14.0,
            wbc_count=5.0,
            creatinine_clearance=100.0,
            prior_spontaneous_bleeding=False,
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 30)
        assert_band(result, POINTS_KEY, "high_bleeding_risk", POINTS_BANDS)

    def test_age_points_below_cap(self, calculator):
        """Age 40 => 20 age points. Rest 0 => 20."""
        input_data = _base_input(
            age=40,
            hemoglobin=14.0,
            wbc_count=5.0,
            creatinine_clearance=100.0,
            prior_spontaneous_bleeding=False,
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 20)
        assert_band(result, POINTS_KEY, "non_high_bleeding_risk", POINTS_BANDS)

    def test_low_hemoglobin(self, calculator):
        """Age 20, Hb < 10 => 0 + 15 = 15."""
        input_data = _base_input(
            age=20,
            hemoglobin=9.0,
            wbc_count=5.0,
            creatinine_clearance=100.0,
            prior_spontaneous_bleeding=False,
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 15)
        assert_band(result, POINTS_KEY, "non_high_bleeding_risk", POINTS_BANDS)

    def test_hemoglobin_tiers(self, calculator):
        """Test all hemoglobin tiers."""
        # Hb < 10 => +15
        result = calculator.calculate(_base_input(age=20, hemoglobin=9.5, wbc_count=5.0, creatinine_clearance=100.0))
        assert_value(result, POINTS_KEY, 15)
        # Hb < 11 => +12
        result = calculator.calculate(_base_input(age=20, hemoglobin=10.5, wbc_count=5.0, creatinine_clearance=100.0))
        assert_value(result, POINTS_KEY, 12)
        # Hb < 12 => +9
        result = calculator.calculate(_base_input(age=20, hemoglobin=11.5, wbc_count=5.0, creatinine_clearance=100.0))
        assert_value(result, POINTS_KEY, 9)
        # Hb < 13 => +6
        result = calculator.calculate(_base_input(age=20, hemoglobin=12.5, wbc_count=5.0, creatinine_clearance=100.0))
        assert_value(result, POINTS_KEY, 6)
        # Hb >= 13 => +0
        result = calculator.calculate(_base_input(age=20, hemoglobin=13.5, wbc_count=5.0, creatinine_clearance=100.0))
        assert_value(result, POINTS_KEY, 0)

    def test_wbc_tiers(self, calculator):
        """Test WBC tiers."""
        # WBC >= 20 => +15
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=21.0, creatinine_clearance=100.0))
        assert_value(result, POINTS_KEY, 15)
        # WBC >= 15 => +10
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=16.0, creatinine_clearance=100.0))
        assert_value(result, POINTS_KEY, 10)
        # WBC >= 10 => +5
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=12.0, creatinine_clearance=100.0))
        assert_value(result, POINTS_KEY, 5)
        # WBC < 10 => +0
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=8.0, creatinine_clearance=100.0))
        assert_value(result, POINTS_KEY, 0)

    def test_crcl_tiers(self, calculator):
        """Test CrCl tiers."""
        # CrCl < 30 => +25
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=20.0))
        assert_value(result, POINTS_KEY, 25)
        # CrCl < 60 => +15
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=45.0))
        assert_value(result, POINTS_KEY, 15)
        # CrCl < 90 => +10
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=75.0))
        assert_value(result, POINTS_KEY, 10)
        # CrCl >= 90 => +0
        result = calculator.calculate(_base_input(age=20, hemoglobin=14.0, wbc_count=5.0, creatinine_clearance=100.0))
        assert_value(result, POINTS_KEY, 0)

    def test_prior_bleeding(self, calculator):
        """Prior bleeding adds 26 points."""
        input_data = _base_input(
            age=20,
            hemoglobin=14.0,
            wbc_count=5.0,
            creatinine_clearance=100.0,
            prior_spontaneous_bleeding=True,
        )
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 26)
        assert_band(result, POINTS_KEY, "high_bleeding_risk", POINTS_BANDS)

    def test_high_risk_patient(self, calculator):
        """Age 65 (45 capped to 30) + Hb 9 (15) + WBC 22 (15) + CrCl 20 (25) + bleeding (26) = 111."""
        input_data = _base_input(
            age=65,
            hemoglobin=9.0,
            wbc_count=22.0,
            creatinine_clearance=20.0,
            prior_spontaneous_bleeding=True,
        )
        result = calculator.calculate(input_data)
        # age: min(max(65-20, 0), 30) = 30
        # hb < 10: 15
        # wbc >= 20: 15
        # crcl < 30: 25
        # prior bleeding: 26
        assert_value(result, POINTS_KEY, 111)
        assert_band(result, POINTS_KEY, "high_bleeding_risk", POINTS_BANDS)

    def test_exactly_threshold_25(self, calculator):
        """Age 25 (5) + Hb 10.5 (12) + WBC 5 (0) + CrCl 45 (15) + no bleeding = 32 => high."""
        input_data = _base_input(
            age=25,
            hemoglobin=10.5,
            wbc_count=5.0,
            creatinine_clearance=45.0,
            prior_spontaneous_bleeding=False,
        )
        result = calculator.calculate(input_data)
        # age: 25-20 = 5
        # hb < 11: 12
        # wbc < 10: 0
        # crcl < 60: 15
        assert_value(result, POINTS_KEY, 32)
        assert_band(result, POINTS_KEY, "high_bleeding_risk", POINTS_BANDS)


class TestCalculatorMetadata:
    """Tests for PreciseDaptCalculator metadata."""

    @pytest.fixture
    def calculator(self):
        return PreciseDaptCalculator()

    def test_calculator_name(self, calculator):
        assert calculator.name == "precise_dapt"

    def test_calculator_description(self, calculator):
        assert "out-of-hospital bleeding risk" in calculator.description.lower()

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is PreciseDaptInput

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` is deleted, not shimmed (design §6.2)."""
        assert not hasattr(PreciseDaptCalculator, "_get_risk_level")
        assert not hasattr(PreciseDaptCalculator, "_calculate_from_validated")


class TestPublishedBandLadder:
    """The declared ladder must reproduce the published >=25 rule.

    Checked against `published_band` over totals that bracket the cut from both
    sides and land exactly on it, so a floor moved by one point fails here even
    though the arithmetic is unchanged.
    """

    @pytest.fixture
    def calculator(self):
        return PreciseDaptCalculator()

    @pytest.mark.parametrize(
        "total,params",
        [(total, params) for _, total, params in CASES],
        ids=[label for label, _, _ in CASES],
    )
    def test_every_case_takes_the_published_band(self, calculator, total, params):
        result = calculator.calculate(params)
        assert_value(result, POINTS_KEY, total)
        assert_band(result, POINTS_KEY, published_band(total), POINTS_BANDS)

    def test_ladder_is_stated_on_the_integer_grid_it_bands(self):
        """Precision 0 means the base rounds to whole points before banding.

        A floor between two integers would be unreachable and the generated
        boundary probes would step across it (design §6.3).
        """
        assert PRECISE_DAPT_POINTS.precision == 0
        floors = [
            band.at_least
            for band in PRECISE_DAPT_POINTS.bands.bands
            if band.at_least is not None
        ]
        assert floors == [25.0]
        assert all(floor == round(floor) for floor in floors)


class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return PreciseDaptCalculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(_base_input(age=20)), RiskResult)

    def test_headline_is_the_points_measure(self, calculator):
        for _, _, params in CASES:
            assert_headline(calculator.calculate(params), POINTS_KEY)

    def test_one_measure_only(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [measure.key for measure in calculator.calculate(_base_input(age=20)).scores]
        assert keys == [POINTS_KEY]

    def test_measure_carries_its_own_unit_horizon_and_ladder(self, calculator):
        measure = get_measure(calculator.calculate(_base_input(age=50)), POINTS_KEY)
        assert measure.label == PRECISE_DAPT_POINTS.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "not_time_indexed"
        assert measure.outcome == "out_of_hospital_bleeding"
        assert measure.band_scale == ["non_high_bleeding_risk", "high_bleeding_risk"]

    def test_interpretation_is_the_banded_template(self, calculator):
        """No proximity clause: a binary ladder has two unbounded bands (design §8.3).

        The action clause is present because Task 29's action pass declared it:
        `tbl_ehx419-T3` states "Score >=25 -> Short DAPT; Score <25 -> Standard/long
        DAPT" with "Short DAPT (3-6 months)" as the strategy assessed.
        """
        measure = get_measure(calculator.calculate(_base_input(age=50)), POINTS_KEY)
        assert measure.interpretation == (
            f"{measure.label}: 30.0 points — high_bleeding_risk. "
            "short DAPT (3-6 months)."
        )

    def test_no_assumptions_and_no_warnings_are_recorded(self, calculator):
        """Nothing is defaulted, imputed or bucketed, and the measure is banded.

        The age cap at 30 points and the input-model bounds on hemoglobin, WBC
        and CrCl are the published model's own definitions, not adjustments the
        calculator makes to an out-of-domain result, so design §9.4's
        `result_clamped` disclosure does not apply to them.
        """
        result = calculator.calculate(_base_input(age=90, hemoglobin=5.0, wbc_count=30.0,
                                                 creatinine_clearance=10.0,
                                                 prior_spontaneous_bleeding=True))
        assert result.assumptions == []
        assert result.warnings == []
