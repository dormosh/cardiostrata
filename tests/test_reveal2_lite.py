"""Tests for REVEAL Lite 2 Risk Score calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `pah_mortality_points` measure - the same
key `reveal2` uses, with a different ladder - and the risk group is its band on
the Appendix A ladder `low`/None · `intermediate`/6 · `high`/8. The old
`score_type`/"points" claim is now the measure's own `unit`.

Design §19.2 asks whether REVEAL's negative totals are inside the published
range. That question does not arise here: the six scored items contribute a raw
sum in [-5, 8] and the model offsets it by +6, so the reachable range is 1 to 14
and Lite 2 has been described as able to do something it cannot. `TestReachableRange`
pins the floor and the ceiling, and the standing `guideline_gap` warning records
what is still unverified about this instrument - its published strata, which no
node in the loaded corpus prints.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.reveal2_lite import (
    PAH_MORTALITY_POINTS,
    Reveal2LiteCalculator,
    Reveal2LiteInput,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_value,
    assert_warning,
    get_measure,
)

# The one measure this calculator declares (design §13). Same key as `reveal2`,
# different published cut-offs, so the two ladders are pinned separately.
POINTS_KEY = "pah_mortality_points"

# Appendix A: `low`/None · `intermediate`/6 · `high`/8, precision 0, on the
# integer grid the total moves on (design §6.3).
POINTS_BANDS = [6.0, 8.0]

# The raw sum before the +6 offset, and the score range it implies.
REACHABLE_RAW = list(range(-5, 9))
REACHABLE_SCORES = [raw + 6 for raw in REACHABLE_RAW]


def _valid_data(overrides=None):
    """A patient scoring 6 points (raw 0), with optional item overrides.

    Every item is at a value that contributes nothing: BNP 100 (the 50-199
    band), 6MWD 250 m (the 165-319 band), NYHA II, SBP 120, HR 80, no renal
    insufficiency.
    """
    data = {
        "bnp_level": 100.0,
        "six_minute_walk_distance": 250,
        "nyha_class": 2,
        "systolic_bp": 120,
        "heart_rate": 80,
        "renal_insufficiency": False,
    }
    if overrides:
        data.update(overrides)
    return data


# The item dials, as (raw points awarded, input override). Positive dials come
# first in descending weight and negative dials after them in descending
# magnitude, so greedy application reaches every integer in -5..8 and touches no
# field twice: the two +2 dials and four +1 dials sum to 8, the two -2 dials and
# one -1 dial sum to -5, and the +1 dials fill any gap of four points or less.
_ITEM_DIALS = [
    (2, {"bnp_level": 900.0}),
    (2, {"nyha_class": 4}),
    (1, {"six_minute_walk_distance": 100}),
    (1, {"systolic_bp": 100}),
    (1, {"heart_rate": 110}),
    (1, {"renal_insufficiency": True}),
    (-2, {"bnp_level": 40.0}),
    (-2, {"six_minute_walk_distance": 440}),
    (-1, {"nyha_class": 1}),
]


def _input_for_raw(raw: int) -> dict:
    """The raw-zero patient adjusted so the raw sum is exactly `raw`."""
    data = _valid_data()
    remaining = raw
    for weight, overrides in _ITEM_DIALS:
        if remaining == 0:
            break
        if (weight > 0 and remaining >= weight) or (weight < 0 and remaining <= weight):
            data.update(overrides)
            remaining -= weight
    assert remaining == 0, f"{raw} is not reachable from the REVEAL Lite 2 item dials"
    return data


def published_band(score: float) -> str:
    """REVEAL Lite 2's published rule, from the strata quoted in the module prose.

    Written from that prose rather than from the module: the deleted
    `_get_risk_level` used to hold these comparisons, and design §6.2 keeps band
    logic out of the calculator.
    """
    if score <= 5:
        return "low"
    if score <= 7:
        return "intermediate"
    return "high"


class TestInputModel:
    """Tests for Reveal2LiteInput Pydantic model."""

    def test_valid_input_with_bnp(self):
        data = Reveal2LiteInput(
            bnp_level=100.0,
            six_minute_walk_distance=350,
            nyha_class=2,
            systolic_bp=120,
            heart_rate=80,
            renal_insufficiency=False,
        )
        assert data.bnp_level == 100.0
        assert data.nt_probnp_level is None

    def test_valid_input_with_nt_probnp(self):
        data = Reveal2LiteInput(
            nt_probnp_level=500.0,
            six_minute_walk_distance=350,
            nyha_class=2,
            systolic_bp=120,
            heart_rate=80,
            renal_insufficiency=False,
        )
        assert data.nt_probnp_level == 500.0
        assert data.bnp_level is None

    def test_valid_input_no_bnp_or_nt_probnp(self):
        """Both BNP and NT-proBNP are optional."""
        data = Reveal2LiteInput(
            six_minute_walk_distance=350,
            nyha_class=2,
            systolic_bp=120,
            heart_rate=80,
            renal_insufficiency=False,
        )
        assert data.bnp_level is None
        assert data.nt_probnp_level is None

    def test_mutual_exclusivity_bnp_and_nt_probnp(self):
        with pytest.raises(ValidationError, match="Only one of"):
            Reveal2LiteInput(
                bnp_level=100.0,
                nt_probnp_level=500.0,
                six_minute_walk_distance=350,
                nyha_class=2,
                systolic_bp=120,
                heart_rate=80,
                renal_insufficiency=False,
            )

    def test_missing_required_field(self):
        with pytest.raises(ValidationError):
            Reveal2LiteInput(
                bnp_level=100.0,
                # six_minute_walk_distance missing
                nyha_class=2,
                systolic_bp=120,
                heart_rate=80,
                renal_insufficiency=False,
            )

    def test_bnp_out_of_range(self):
        with pytest.raises(ValidationError):
            Reveal2LiteInput(
                bnp_level=-1.0,
                six_minute_walk_distance=350,
                nyha_class=2,
                systolic_bp=120,
                heart_rate=80,
                renal_insufficiency=False,
            )

    def test_nt_probnp_out_of_range(self):
        with pytest.raises(ValidationError):
            Reveal2LiteInput(
                nt_probnp_level=60000.0,
                six_minute_walk_distance=350,
                nyha_class=2,
                systolic_bp=120,
                heart_rate=80,
                renal_insufficiency=False,
            )

    def test_nyha_class_out_of_range(self):
        with pytest.raises(ValidationError):
            Reveal2LiteInput(
                bnp_level=100.0,
                six_minute_walk_distance=350,
                nyha_class=5,
                systolic_bp=120,
                heart_rate=80,
                renal_insufficiency=False,
            )

    def test_systolic_bp_out_of_range(self):
        with pytest.raises(ValidationError):
            Reveal2LiteInput(
                bnp_level=100.0,
                six_minute_walk_distance=350,
                nyha_class=2,
                systolic_bp=30,
                heart_rate=80,
                renal_insufficiency=False,
            )

    def test_heart_rate_out_of_range(self):
        with pytest.raises(ValidationError):
            Reveal2LiteInput(
                bnp_level=100.0,
                six_minute_walk_distance=350,
                nyha_class=2,
                systolic_bp=120,
                heart_rate=250,
                renal_insufficiency=False,
            )

    def test_walk_distance_out_of_range(self):
        with pytest.raises(ValidationError):
            Reveal2LiteInput(
                bnp_level=100.0,
                six_minute_walk_distance=1500,
                nyha_class=2,
                systolic_bp=120,
                heart_rate=80,
                renal_insufficiency=False,
            )

    def test_whitespace_stripping(self):
        """Verify str_strip_whitespace config works."""
        data = Reveal2LiteInput(
            bnp_level=100.0,
            six_minute_walk_distance=350,
            nyha_class=2,
            systolic_bp=120,
            heart_rate=80,
            renal_insufficiency=False,
        )
        assert data.bnp_level == 100.0


class TestCalculate:
    """Tests for REVEAL Lite 2 calculation logic."""

    @pytest.fixture
    def calculator(self):
        return Reveal2LiteCalculator()

    def test_minimum_risk_scenario(self, calculator):
        """All favorable factors: BNP <50, walk >=440, NYHA I, SBP >=110, HR <=96, no renal."""
        result = calculator.calculate(
            {
                "bnp_level": 30.0,
                "six_minute_walk_distance": 500,
                "nyha_class": 1,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        # BNP <50: -2, walk >=440: -2, NYHA I: -1, SBP>=110: 0, HR<=96: 0, renal: 0
        # raw = -5, score = -5 + 6 = 1
        assert_value(result, POINTS_KEY, 1.0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_maximum_risk_scenario(self, calculator):
        """All unfavorable factors: BNP >=800, walk <165, NYHA IV, SBP<110, HR>96, renal."""
        result = calculator.calculate(
            {
                "bnp_level": 900.0,
                "six_minute_walk_distance": 100,
                "nyha_class": 4,
                "systolic_bp": 100,
                "heart_rate": 110,
                "renal_insufficiency": True,
            }
        )
        # BNP >=800: +2, walk <165: +1, NYHA IV: +2, SBP<110: +1, HR>96: +1, renal: +1
        # raw = 8, score = 8 + 6 = 14
        assert_value(result, POINTS_KEY, 14.0)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_baseline_scenario(self, calculator):
        """All zero-point factors: BNP 50-199, walk 165-319, NYHA II, SBP >=110, HR <=96, no renal."""
        result = calculator.calculate(_valid_data())
        # All zeros, raw = 0, score = 0 + 6 = 6
        assert_value(result, POINTS_KEY, 6.0)
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    def test_nt_probnp_low(self, calculator):
        """NT-proBNP <300 gives -2."""
        result = calculator.calculate(
            {
                "nt_probnp_level": 200.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        # NT-proBNP <300: -2, rest 0, raw = -2, score = -2 + 6 = 4
        assert_value(result, POINTS_KEY, 4.0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_nt_probnp_high(self, calculator):
        """NT-proBNP >=1100 gives +2."""
        result = calculator.calculate(
            {
                "nt_probnp_level": 1500.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        # NT-proBNP >=1100: +2, rest 0, raw = 2, score = 2 + 6 = 8
        assert_value(result, POINTS_KEY, 8.0)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_nt_probnp_mid(self, calculator):
        """NT-proBNP 300-1099 gives 0."""
        result = calculator.calculate(
            {
                "nt_probnp_level": 500.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        # NT-proBNP 300-1099: 0, rest 0, raw = 0, score = 0 + 6 = 6
        assert_value(result, POINTS_KEY, 6.0)
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    def test_bnp_tiers(self, calculator):
        """Test all BNP tiers."""
        # BNP <50: -2
        r1 = calculator.calculate(_valid_data({"bnp_level": 40.0}))
        assert_value(r1, POINTS_KEY, 4.0)  # -2 + 6

        # BNP 50-199: 0
        r2 = calculator.calculate(_valid_data({"bnp_level": 150.0}))
        assert_value(r2, POINTS_KEY, 6.0)  # 0 + 6

        # BNP 200-799: +1
        r3 = calculator.calculate(_valid_data({"bnp_level": 500.0}))
        assert_value(r3, POINTS_KEY, 7.0)  # 1 + 6

        # BNP >=800: +2
        r4 = calculator.calculate(_valid_data({"bnp_level": 900.0}))
        assert_value(r4, POINTS_KEY, 8.0)  # 2 + 6

    def test_walk_distance_tiers(self, calculator):
        """Test all 6MWT tiers."""
        # walk >=440: -2
        r1 = calculator.calculate(_valid_data({"six_minute_walk_distance": 500}))
        assert_value(r1, POINTS_KEY, 4.0)  # -2 + 6

        # walk 320-439: -1
        r2 = calculator.calculate(_valid_data({"six_minute_walk_distance": 380}))
        assert_value(r2, POINTS_KEY, 5.0)  # -1 + 6

        # walk 165-319: 0
        r3 = calculator.calculate(_valid_data({"six_minute_walk_distance": 250}))
        assert_value(r3, POINTS_KEY, 6.0)  # 0 + 6

        # walk <165: +1
        r4 = calculator.calculate(_valid_data({"six_minute_walk_distance": 100}))
        assert_value(r4, POINTS_KEY, 7.0)  # 1 + 6

    def test_nyha_tiers(self, calculator):
        """Test all NYHA class tiers."""
        # NYHA I: -1
        r1 = calculator.calculate(_valid_data({"nyha_class": 1}))
        assert_value(r1, POINTS_KEY, 5.0)  # -1 + 6

        # NYHA II: 0
        r2 = calculator.calculate(_valid_data({"nyha_class": 2}))
        assert_value(r2, POINTS_KEY, 6.0)  # 0 + 6

        # NYHA III: +1
        r3 = calculator.calculate(_valid_data({"nyha_class": 3}))
        assert_value(r3, POINTS_KEY, 7.0)  # 1 + 6

        # NYHA IV: +2
        r4 = calculator.calculate(_valid_data({"nyha_class": 4}))
        assert_value(r4, POINTS_KEY, 8.0)  # 2 + 6

    def test_no_bnp_or_nt_probnp(self, calculator):
        """Calculation works when both BNP and NT-proBNP are omitted."""
        result = calculator.calculate(
            {
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        # All zeros, raw = 0, score = 0 + 6 = 6
        assert_value(result, POINTS_KEY, 6.0)
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    def test_combined_intermediate_risk(self, calculator):
        """Mixed factors producing intermediate score."""
        result = calculator.calculate(
            {
                "bnp_level": 500.0,
                "six_minute_walk_distance": 380,
                "nyha_class": 3,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        # BNP 200-799: +1, walk 320-439: -1, NYHA III: +1, rest 0
        # raw = 1, score = 1 + 6 = 7
        assert_value(result, POINTS_KEY, 7.0)
        assert_band(result, POINTS_KEY, "intermediate", POINTS_BANDS)

    def test_combined_high_risk(self, calculator):
        """Mixed factors producing high score."""
        result = calculator.calculate(
            {
                "bnp_level": 900.0,
                "six_minute_walk_distance": 100,
                "nyha_class": 3,
                "systolic_bp": 100,
                "heart_rate": 110,
                "renal_insufficiency": True,
            }
        )
        # BNP >=800: +2, walk <165: +1, NYHA III: +1, SBP<110: +1, HR>96: +1, renal: +1
        # raw = 7, score = 7 + 6 = 13
        assert_value(result, POINTS_KEY, 13.0)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)


class TestPublishedBandLadder:
    """The declared ladder must reproduce the published strata: <=5 low, 6-7
    intermediate, >=8 high.

    Checked against `published_band` over every reachable score, 1 through 14,
    so a floor moved by one point fails here even though the arithmetic is
    unchanged.
    """

    @pytest.fixture
    def calculator(self):
        return Reveal2LiteCalculator()

    @pytest.mark.parametrize("raw", REACHABLE_RAW)
    def test_every_reachable_score_takes_the_published_band(self, calculator, raw):
        score = raw + 6
        result = calculator.calculate(_input_for_raw(raw))
        assert_value(result, POINTS_KEY, float(score))
        assert_band(result, POINTS_KEY, published_band(score), POINTS_BANDS)

    def test_the_intermediate_rung_is_two_points_wide(self, calculator):
        """6 and 7 are `intermediate`; 5 is `low` and 8 is `high` (design §6.3)."""
        for score, band in ((5, "low"), (6, "intermediate"), (7, "intermediate"), (8, "high")):
            result = calculator.calculate(_input_for_raw(score - 6))
            assert_band(result, POINTS_KEY, band, POINTS_BANDS)

    def test_ladder_is_stated_on_the_integer_grid_it_bands(self):
        """Precision 0 means the base rounds to whole points before banding.

        A floor between two integers would be unreachable and the generated
        boundary probes would step across it (design §6.3).
        """
        assert PAH_MORTALITY_POINTS.precision == 0
        floors = [
            band.at_least for band in PAH_MORTALITY_POINTS.bands.bands if band.at_least is not None
        ]
        assert floors == [6.0, 8.0]
        assert all(floor == round(floor) for floor in floors)


class TestReachableRange:
    """Design §19.2's negative-score question cannot arise for Lite 2.

    The six items contribute a raw sum in [-5, 8] and the model offsets it by
    +6, so the reachable range is 1 to 14. An earlier draft of §19.2 said "both
    REVEAL calculators can return negative points"; summing the item
    contributions shows that is true of `reveal2` only. Pinned here so the
    asymmetry is on the record rather than in a docstring.
    """

    @pytest.fixture
    def calculator(self):
        return Reveal2LiteCalculator()

    def test_the_reachable_floor_is_one_and_it_is_banded_low(self, calculator):
        result = calculator.calculate(_input_for_raw(-5))
        assert_value(result, POINTS_KEY, 1.0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)
        measure = get_measure(result, POINTS_KEY)
        assert measure.interpretation == f"{measure.label}: 1.0 points — low."

    def test_the_reachable_ceiling_is_fourteen(self, calculator):
        result = calculator.calculate(_input_for_raw(8))
        assert_value(result, POINTS_KEY, 14.0)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_no_total_can_be_negative(self, calculator):
        """The most negative raw sum is -5 and the offset is +6, so the floor is 1."""
        most_negative = sum(weight for weight, _ in _ITEM_DIALS if weight < 0)
        assert most_negative == -5
        assert most_negative + 6 == 1

    def test_no_clamp_or_cap_is_applied_anywhere_in_that_range(self, calculator):
        """Nothing is clamped: the reported number is the raw sum plus 6."""
        result = calculator.calculate(_input_for_raw(-5))
        codes = {warning.code for warning in result.warnings}
        assert "result_clamped" not in codes
        assert "model_capped_value" not in codes
        assert result.assumptions == []


class TestStandingGuidelineGap:
    """The unverified published strata are disclosed on every call, not per patient."""

    @pytest.fixture
    def calculator(self):
        return Reveal2LiteCalculator()

    @pytest.mark.parametrize("raw", [-5, -1, 0, 2, 8])
    def test_every_call_carries_exactly_one_guideline_gap(self, calculator, raw):
        result = calculator.calculate(_input_for_raw(raw))
        warnings = assert_warning(result, "guideline_gap")
        assert len(warnings) == 1
        assert len(result.warnings) == 1

    def test_the_message_is_scoped_to_lite_and_makes_no_negative_claim(
        self, calculator
    ):
        """Lite cannot go negative, so its disclosure must not say that it can."""
        message = assert_warning(calculator.calculate(_valid_data()), "guideline_gap")[0].message
        assert "published REVEAL Lite 2 score range is unverified" in message
        assert "1 to 14" in message
        assert "cannot arise here" in message


class TestCalculatorMetadata:
    """Tests for calculator metadata properties."""

    @pytest.fixture
    def calculator(self):
        return Reveal2LiteCalculator()

    def test_name(self, calculator):
        assert calculator.name == "reveal2_lite"

    def test_description(self, calculator):
        assert "REVEAL Lite 2" in calculator.description
        assert "pulmonary arterial hypertension" in calculator.description
        assert "1 to 14" in calculator.description

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is Reveal2LiteInput

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` is deleted, not shimmed (design §6.2)."""
        assert not hasattr(Reveal2LiteCalculator, "_get_risk_level")
        assert not hasattr(Reveal2LiteCalculator, "_calculate_from_validated")

    def test_guideline_anchor(self, calculator):
        """Task 29 read `ehac237`.

        `chk_054_02_9a23d970` names Lite 2 ("... and an abridged version (REVEAL
        Lite 2)"), so it is both the definition and the recommendation node. `bands`
        stays null: no node prints the <=5 / 6-7 / >=8 categories. `actions` stays
        null for a sharper reason — `tbl_ehac237-T20`'s ">7" and ">10" are stated on
        the REVEAL 2.0 point scale, and Lite 2's six-item scale is a different set of
        numbers, so borrowing them would attach a threshold to a measure it was never
        stated on.
        """
        guideline = calculator.guideline
        assert guideline.episode == "ehac237"
        assert guideline.definition == "chk_054_02_9a23d970"
        assert guideline.bands is None
        assert "6.2.7" in guideline.recommendation
        assert "Benza" in guideline.primary_publication
        assert PAH_MORTALITY_POINTS.actions is None


class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return Reveal2LiteCalculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(_valid_data()), RiskResult)

    def test_headline_is_the_points_measure(self, calculator):
        assert_headline(calculator.calculate(_input_for_raw(3)), POINTS_KEY)

    def test_one_measure_only(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [measure.key for measure in calculator.calculate(_valid_data()).scores]
        assert keys == [POINTS_KEY]

    def test_measure_carries_its_own_unit_horizon_and_ladder(self, calculator):
        measure = get_measure(calculator.calculate(_valid_data()), POINTS_KEY)
        assert measure.label == PAH_MORTALITY_POINTS.label
        assert measure.unit == "points"
        assert measure.direction == "higher_is_worse"
        assert measure.horizon == "1y"
        assert measure.outcome == "all_cause_mortality"
        assert measure.band_scale == ["low", "intermediate", "high"]

    def test_measure_declares_no_actions(self, calculator):
        """No sourced recommendation exists for any Lite 2 stratum (design §7)."""
        assert get_measure(calculator.calculate(_valid_data()), POINTS_KEY).actions is None

    def test_no_assumptions_are_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or bucketed; an omitted BNP is an
        optional predictor the model treats as zero, not an imputation."""
        assert calculator.calculate(_input_for_raw(8)).assumptions == []

    def test_ladder_differs_from_reveal2_on_the_same_key(self, calculator):
        """`pah_mortality_points` is one key across two calculators, and the
        thresholds are what tell them apart (design §6.4, §13)."""
        thresholds = get_measure(calculator.calculate(_valid_data()), POINTS_KEY).band_thresholds
        assert thresholds == POINTS_BANDS
        assert thresholds != [7.0, 9.0]
