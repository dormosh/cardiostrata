"""Tests for REVEAL 2.0 risk score calculator.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1): the points total is the `pah_mortality_points` measure and the
risk group is its band on the Appendix A ladder `low`/None · `intermediate`/7 ·
`high`/9. The old `score_type`/"points" claim is now the measure's own `unit`.

REVEAL 2.0 is one of the two calculators whose published range has never been
checked against a source (design §19.2), so two things are pinned here that the
pre-migration file could not express:

- the reachable range is -6 to 17, and a negative total is reported **unclamped**
  and banded `low` - the behaviour the future reject-versus-disclose decision
  will have to change deliberately rather than by accident;
- every call carries a standing `guideline_gap` warning, because an unverified
  published range is a property of the declaration, not of the call.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.reveal2 import (
    PAH_MORTALITY_POINTS,
    Reveal2Calculator,
    Reveal2Input,
)
from cardioriskmcp.core.envelope import RiskResult
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_value,
    assert_warning,
    get_measure,
)

# The one measure this calculator declares (design §13).
POINTS_KEY = "pah_mortality_points"

# Appendix A: `low`/None · `intermediate`/7 · `high`/9, precision 0, on the
# integer grid the total moves on (design §6.3).
POINTS_BANDS = [7.0, 9.0]

# The reachable totals, measured by summing the item contributions: the
# subtracting items (6MWD >= 440, BNP < 50 / NT-proBNP < 300, NYHA I, PVR < 5)
# bottom out at -6 and the additive items top out at 17.
REACHABLE_TOTALS = list(range(-6, 18))


def _valid_data(overrides=None):
    """A patient scoring exactly 0 points, with optional item overrides.

    Every item is at a value that contributes nothing: subgroup 'other', a
    50-year-old (so the male-and-over-60 item is silent), NYHA II, SBP 120,
    HR 80, no hospitalization, 6MWD 200 m (the 165-319 band), no BNP or
    NT-proBNP, no effusion, DLCO 55%, mRAP <= 20, PVR >= 5.
    """
    data = {
        "who_group1_subgroup": "other",
        "age": 50,
        "sex": "male",
        "renal_insufficiency": False,
        "nyha_class": 2,
        "systolic_bp": 120,
        "heart_rate": 80,
        "hospitalization_in_6mo": False,
        "six_minute_walk_distance": 200,
        "bnp_level": None,
        "nt_probnp_level": None,
        "pericardial_effusion": False,
        "dlco_predicted": 55.0,
        "mrap_gt_20": False,
        "pvr_lt_5": False,
    }
    if overrides:
        data.update(overrides)
    return data


# The item dials, as (points awarded, input override). Positive dials come first
# in descending weight and negative dials after them in descending magnitude, so
# greedy application reaches every integer in -6..17 and touches no field twice:
# the three +2 dials and the eight +1 dials sum to 17, the two -2 and two -1
# dials sum to -6, and the +1 dials fill any gap of eight points or less.
_ITEM_DIALS = [
    (3, {"who_group1_subgroup": "portopulmonary"}),
    (2, {"sex": "male", "age": 65}),
    (2, {"nyha_class": 4}),
    (2, {"bnp_level": 900.0}),
    (1, {"renal_insufficiency": True}),
    (1, {"systolic_bp": 109}),
    (1, {"heart_rate": 97}),
    (1, {"hospitalization_in_6mo": True}),
    (1, {"six_minute_walk_distance": 164}),
    (1, {"pericardial_effusion": True}),
    (1, {"dlco_predicted": 39.0}),
    (1, {"mrap_gt_20": True}),
    (-2, {"six_minute_walk_distance": 440}),
    (-2, {"nt_probnp_level": 299.0}),
    (-1, {"nyha_class": 1}),
    (-1, {"pvr_lt_5": True}),
]


def _input_for_total(total: int) -> dict:
    """The zero-point patient adjusted to score exactly `total`."""
    data = _valid_data()
    remaining = total
    for weight, overrides in _ITEM_DIALS:
        if remaining == 0:
            break
        if (weight > 0 and remaining >= weight) or (weight < 0 and remaining <= weight):
            data.update(overrides)
            remaining -= weight
    assert remaining == 0, f"{total} is not reachable from the REVEAL 2.0 item dials"
    return data


def published_band(score: float) -> str:
    """REVEAL 2.0's published rule, from the strata quoted in the module prose.

    Written from that prose rather than from the module: the deleted
    `_get_risk_level` used to hold these comparisons, and design §6.2 keeps band
    logic out of the calculator.
    """
    if score <= 6:
        return "low"
    if score <= 8:
        return "intermediate"
    return "high"


class TestInputModel:
    """Tests for the Reveal2Input Pydantic model directly."""

    def test_valid_input(self):
        result = Reveal2Input.model_validate(_valid_data())
        assert result.who_group1_subgroup == "other"
        assert result.age == 50
        assert result.sex == "male"
        assert result.renal_insufficiency is False
        assert result.nyha_class == 2

    def test_valid_input_with_bnp(self):
        result = Reveal2Input.model_validate(_valid_data({"bnp_level": 300.0}))
        assert result.bnp_level == 300.0
        assert result.nt_probnp_level is None

    def test_valid_input_with_nt_probnp(self):
        result = Reveal2Input.model_validate(_valid_data({"nt_probnp_level": 500.0}))
        assert result.nt_probnp_level == 500.0
        assert result.bnp_level is None

    def test_bnp_and_nt_probnp_mutual_exclusivity(self):
        data = _valid_data({"bnp_level": 300.0, "nt_probnp_level": 500.0})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_who_subgroup_normalization(self):
        result = Reveal2Input.model_validate(_valid_data({"who_group1_subgroup": "CTD"}))
        assert result.who_group1_subgroup == "ctd"

    def test_invalid_who_subgroup(self):
        data = _valid_data({"who_group1_subgroup": "invalid"})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_invalid_age_too_low(self):
        data = _valid_data({"age": 10})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_invalid_age_too_high(self):
        data = _valid_data({"age": 150})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_invalid_nyha_class(self):
        data = _valid_data({"nyha_class": 5})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_missing_required_field(self):
        data = _valid_data()
        del data["age"]
        with pytest.raises(ValidationError) as exc_info:
            Reveal2Input.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_boolean_string_normalization(self):
        data = _valid_data({
            "renal_insufficiency": "yes",
            "hospitalization_in_6mo": "no",
            "pericardial_effusion": "1",
            "mrap_gt_20": "0",
            "pvr_lt_5": "true",
        })
        result = Reveal2Input.model_validate(data)
        assert result.renal_insufficiency is True
        assert result.hospitalization_in_6mo is False
        assert result.pericardial_effusion is True
        assert result.mrap_gt_20 is False
        assert result.pvr_lt_5 is True


class TestCalculate:
    """Tests for REVEAL 2.0 score calculation."""

    @pytest.fixture
    def calculator(self):
        return Reveal2Calculator()

    def test_low_risk_example_from_r_docs(self, calculator):
        """Example 1 from R docs: Low Risk, score = -5."""
        input_data = _valid_data({
            "who_group1_subgroup": "other",
            "age": 40,
            "sex": "female",
            "renal_insufficiency": False,
            "nyha_class": 2,
            "systolic_bp": 120,
            "heart_rate": 80,
            "hospitalization_in_6mo": False,
            "six_minute_walk_distance": 450,
            "nt_probnp_level": 200.0,
            "pericardial_effusion": False,
            "dlco_predicted": 60.0,
            "mrap_gt_20": False,
            "pvr_lt_5": True,
        })
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, -5)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_high_risk_example_from_r_docs(self, calculator):
        """Example 2 from R docs: High Risk, score = 14."""
        input_data = _valid_data({
            "who_group1_subgroup": "ctd",
            "age": 70,
            "sex": "male",
            "renal_insufficiency": True,
            "nyha_class": 3,
            "systolic_bp": 100,
            "heart_rate": 100,
            "hospitalization_in_6mo": True,
            "six_minute_walk_distance": 150,
            "bnp_level": 900.0,
            "pericardial_effusion": True,
            "dlco_predicted": 30.0,
            "mrap_gt_20": True,
            "pvr_lt_5": False,
        })
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 14)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_baseline_all_zero_contribution(self, calculator):
        """Test minimal risk patient with no risk factors contributing points."""
        input_data = _valid_data({
            "who_group1_subgroup": "other",
            "age": 50,
            "sex": "female",
            "renal_insufficiency": False,
            "nyha_class": 2,
            "systolic_bp": 120,
            "heart_rate": 80,
            "hospitalization_in_6mo": False,
            "six_minute_walk_distance": 250,
            "bnp_level": None,
            "nt_probnp_level": None,
            "pericardial_effusion": False,
            "dlco_predicted": 55.0,
            "mrap_gt_20": False,
            "pvr_lt_5": False,
        })
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 0)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)

    def test_portopulmonary_subgroup(self, calculator):
        """Test portopulmonary subgroup adds +3 points."""
        result = calculator.calculate(_valid_data({"who_group1_subgroup": "portopulmonary"}))
        assert_value(result, POINTS_KEY, 3)

    def test_familial_subgroup(self, calculator):
        """Test familial subgroup adds +2 points."""
        result = calculator.calculate(_valid_data({"who_group1_subgroup": "familial"}))
        assert_value(result, POINTS_KEY, 2)

    def test_heritable_subgroup(self, calculator):
        """Test heritable subgroup adds +2 points, the same rung as familial."""
        result = calculator.calculate(_valid_data({"who_group1_subgroup": "heritable"}))
        assert_value(result, POINTS_KEY, 2)

    def test_ctd_subgroup(self, calculator):
        """Test CTD subgroup adds +1 point."""
        result = calculator.calculate(_valid_data({"who_group1_subgroup": "ctd"}))
        assert_value(result, POINTS_KEY, 1)

    def test_male_over_60(self, calculator):
        """Test male > 60 adds +2 points."""
        result = calculator.calculate(_valid_data({"age": 65}))
        assert_value(result, POINTS_KEY, 2)

    def test_male_exactly_60_scores_nothing(self, calculator):
        """The item is 'male and age > 60', so a 60-year-old male scores 0."""
        result = calculator.calculate(_valid_data({"age": 60, "sex": "male"}))
        assert_value(result, POINTS_KEY, 0)

    def test_female_over_60_scores_nothing(self, calculator):
        """The item needs both sex and age, so a 65-year-old female scores 0."""
        result = calculator.calculate(_valid_data({"age": 65, "sex": "female"}))
        assert_value(result, POINTS_KEY, 0)

    def test_nyha_class_1(self, calculator):
        """Test NYHA class 1 subtracts 1 point."""
        result = calculator.calculate(_valid_data({"nyha_class": 1}))
        assert_value(result, POINTS_KEY, -1)

    def test_nyha_class_3(self, calculator):
        """Test NYHA class 3 adds 1 point."""
        result = calculator.calculate(_valid_data({"nyha_class": 3}))
        assert_value(result, POINTS_KEY, 1)

    def test_nyha_class_4(self, calculator):
        """Test NYHA class 4 adds 2 points."""
        result = calculator.calculate(_valid_data({"nyha_class": 4}))
        assert_value(result, POINTS_KEY, 2)

    def test_sbp_under_110(self, calculator):
        """Test SBP < 110 adds 1 point."""
        result = calculator.calculate(_valid_data({"systolic_bp": 109}))
        assert_value(result, POINTS_KEY, 1)

    def test_sbp_exactly_110_scores_nothing(self, calculator):
        """The item is 'SBP < 110', so 110 itself scores 0."""
        result = calculator.calculate(_valid_data({"systolic_bp": 110}))
        assert_value(result, POINTS_KEY, 0)

    def test_hr_over_96(self, calculator):
        """Test HR > 96 adds 1 point."""
        result = calculator.calculate(_valid_data({"heart_rate": 97}))
        assert_value(result, POINTS_KEY, 1)

    def test_hr_exactly_96_scores_nothing(self, calculator):
        """The item is 'HR > 96', so 96 itself scores 0."""
        result = calculator.calculate(_valid_data({"heart_rate": 96}))
        assert_value(result, POINTS_KEY, 0)

    def test_walk_distance_over_440(self, calculator):
        """Test 6MWD >= 440 subtracts 2 points."""
        result = calculator.calculate(_valid_data({"six_minute_walk_distance": 440}))
        assert_value(result, POINTS_KEY, -2)

    def test_walk_distance_320_to_439(self, calculator):
        """Test 6MWD 320-439 subtracts 1 point."""
        result = calculator.calculate(_valid_data({"six_minute_walk_distance": 320}))
        assert_value(result, POINTS_KEY, -1)

    def test_walk_distance_under_165(self, calculator):
        """Test 6MWD < 165 adds 1 point."""
        result = calculator.calculate(_valid_data({"six_minute_walk_distance": 164}))
        assert_value(result, POINTS_KEY, 1)

    def test_walk_distance_165_to_319(self, calculator):
        """Test 6MWD 165-319 scores 0."""
        result = calculator.calculate(_valid_data({"six_minute_walk_distance": 165}))
        assert_value(result, POINTS_KEY, 0)

    def test_bnp_under_50(self, calculator):
        """Test BNP < 50 subtracts 2 points."""
        result = calculator.calculate(_valid_data({"bnp_level": 49.0}))
        assert_value(result, POINTS_KEY, -2)

    def test_bnp_200_to_799(self, calculator):
        """Test BNP 200-799 adds 1 point."""
        result = calculator.calculate(_valid_data({"bnp_level": 200.0}))
        assert_value(result, POINTS_KEY, 1)

    def test_bnp_over_800(self, calculator):
        """Test BNP >= 800 adds 2 points."""
        result = calculator.calculate(_valid_data({"bnp_level": 800.0}))
        assert_value(result, POINTS_KEY, 2)

    def test_nt_probnp_under_300(self, calculator):
        """Test NT-proBNP < 300 subtracts 2 points."""
        result = calculator.calculate(_valid_data({"nt_probnp_level": 299.0}))
        assert_value(result, POINTS_KEY, -2)

    def test_nt_probnp_mid_scores_nothing(self, calculator):
        """Test NT-proBNP 300-1099 scores 0, and has no +1 rung at all."""
        result = calculator.calculate(_valid_data({"nt_probnp_level": 1099.0}))
        assert_value(result, POINTS_KEY, 0)

    def test_nt_probnp_over_1100(self, calculator):
        """Test NT-proBNP >= 1100 adds 2 points."""
        result = calculator.calculate(_valid_data({"nt_probnp_level": 1100.0}))
        assert_value(result, POINTS_KEY, 2)

    def test_nt_probnp_takes_precedence_over_bnp(self, calculator):
        """NT-proBNP is read first, so a low NT-proBNP wins over a high BNP.

        The two fields are mutually exclusive in the input model, so this is the
        documented precedence rule rather than a combination a caller can pass.
        """
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(
                _valid_data({"bnp_level": 900.0, "nt_probnp_level": 200.0})
            )

    def test_pericardial_effusion(self, calculator):
        """Test pericardial effusion adds 1 point."""
        result = calculator.calculate(_valid_data({"pericardial_effusion": True}))
        assert_value(result, POINTS_KEY, 1)

    def test_dlco_under_40(self, calculator):
        """Test DLCO < 40% adds 1 point."""
        result = calculator.calculate(_valid_data({"dlco_predicted": 39.0}))
        assert_value(result, POINTS_KEY, 1)

    def test_dlco_exactly_40_scores_nothing(self, calculator):
        """The item is 'DLCO < 40% predicted', so 40 itself scores 0."""
        result = calculator.calculate(_valid_data({"dlco_predicted": 40.0}))
        assert_value(result, POINTS_KEY, 0)

    def test_mrap_gt_20(self, calculator):
        """Test mRAP > 20 adds 1 point."""
        result = calculator.calculate(_valid_data({"mrap_gt_20": True}))
        assert_value(result, POINTS_KEY, 1)

    def test_pvr_lt_5(self, calculator):
        """Test PVR < 5 subtracts 1 point."""
        result = calculator.calculate(_valid_data({"pvr_lt_5": True}))
        assert_value(result, POINTS_KEY, -1)

    def test_all_risk_factors_high(self, calculator):
        """Test maximum risk scenario."""
        input_data = _valid_data({
            "who_group1_subgroup": "portopulmonary",
            "age": 75,
            "sex": "male",
            "renal_insufficiency": True,
            "nyha_class": 4,
            "systolic_bp": 100,
            "heart_rate": 110,
            "hospitalization_in_6mo": True,
            "six_minute_walk_distance": 100,
            "bnp_level": 900.0,
            "pericardial_effusion": True,
            "dlco_predicted": 20.0,
            "mrap_gt_20": True,
            "pvr_lt_5": False,
        })
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, 17)
        assert_band(result, POINTS_KEY, "high", POINTS_BANDS)

    def test_all_negative_risk_factors(self, calculator):
        """Test scenario with maximum negative points."""
        input_data = _valid_data({
            "who_group1_subgroup": "other",
            "age": 50,
            "sex": "female",
            "renal_insufficiency": False,
            "nyha_class": 1,
            "systolic_bp": 120,
            "heart_rate": 80,
            "hospitalization_in_6mo": False,
            "six_minute_walk_distance": 500,
            "nt_probnp_level": 200.0,
            "pericardial_effusion": False,
            "dlco_predicted": 60.0,
            "mrap_gt_20": False,
            "pvr_lt_5": True,
        })
        result = calculator.calculate(input_data)
        assert_value(result, POINTS_KEY, -6)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)


class TestPublishedBandLadder:
    """The declared ladder must reproduce the published strata: <=6 low, 7-8
    intermediate, >=9 high.

    Checked against `published_band` over every reachable total, -6 through 17,
    so a floor moved by one point fails here even though the arithmetic is
    unchanged.
    """

    @pytest.fixture
    def calculator(self):
        return Reveal2Calculator()

    @pytest.mark.parametrize("total", REACHABLE_TOTALS)
    def test_every_reachable_total_takes_the_published_band(self, calculator, total):
        result = calculator.calculate(_input_for_total(total))
        assert_value(result, POINTS_KEY, total)
        assert_band(result, POINTS_KEY, published_band(total), POINTS_BANDS)

    def test_the_intermediate_rung_is_two_points_wide(self, calculator):
        """7 and 8 are `intermediate`; 6 and 9 are not (design §6.3)."""
        for total, band in ((6, "low"), (7, "intermediate"), (8, "intermediate"), (9, "high")):
            result = calculator.calculate(_input_for_total(total))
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
        assert floors == [7.0, 9.0]
        assert all(floor == round(floor) for floor in floors)


class TestNegativeTotalIsReportedUnclamped:
    """Design §19.2: the reject-versus-disclose decision is an open source check.

    Until that check is done the module neither clamps nor rejects a negative
    total; it reports it and bands it `low`, because the ladder's bottom rung has
    no lower bound (design §6.1). This test pins that behaviour at the reachable
    floor so a future decision to reject is a visible change rather than a
    silent one.
    """

    @pytest.fixture
    def calculator(self):
        return Reveal2Calculator()

    def test_minus_six_is_reported_as_is_and_banded_low(self, calculator):
        result = calculator.calculate(_input_for_total(-6))
        assert_value(result, POINTS_KEY, -6)
        assert_band(result, POINTS_KEY, "low", POINTS_BANDS)
        measure = get_measure(result, POINTS_KEY)
        assert measure.interpretation == f"{measure.label}: -6.0 points — low."

    def test_no_clamp_or_cap_is_applied_to_a_negative_total(self, calculator):
        """No `result_clamped` and no `model_capped_value`: the number is the sum."""
        result = calculator.calculate(_input_for_total(-6))
        codes = {warning.code for warning in result.warnings}
        assert "result_clamped" not in codes
        assert "model_capped_value" not in codes
        assert result.assumptions == []

    def test_the_negative_floor_is_also_the_reachable_minimum(self, calculator):
        """The item contributions bottom out at -6, so nothing lower is reachable."""
        negative_dials = sum(weight for weight, _ in _ITEM_DIALS if weight < 0)
        assert negative_dials == -6


class TestStandingGuidelineGap:
    """The unverified published range is disclosed on every call, not per patient."""

    @pytest.fixture
    def calculator(self):
        return Reveal2Calculator()

    @pytest.mark.parametrize("total", [-6, 0, 7, 14, 17])
    def test_every_call_carries_exactly_one_guideline_gap(self, calculator, total):
        result = calculator.calculate(_input_for_total(total))
        warnings = assert_warning(result, "guideline_gap")
        assert len(warnings) == 1
        assert len(result.warnings) == 1

    def test_the_message_names_the_unverified_range_and_the_open_check(self, calculator):
        message = assert_warning(calculator.calculate(_valid_data()), "guideline_gap")[0].message
        assert "published REVEAL 2.0 score range is unverified" in message
        assert "-6 to 17" in message
        assert "reported unclamped" in message


class TestCalculatorMetadata:
    """Tests for Reveal2Calculator metadata."""

    @pytest.fixture
    def calculator(self):
        return Reveal2Calculator()

    def test_name(self, calculator):
        assert calculator.name == "reveal2"

    def test_description_states_the_reachable_range(self, calculator):
        """The pre-migration docstring and description both claimed '-6 to +23';
        this item set reaches 17, and the sweep measured it."""
        assert "-6 to +17" in calculator.description
        assert "23" not in calculator.description

    def test_get_input_model(self, calculator):
        assert calculator.get_input_model() is Reveal2Input

    def test_no_local_band_function_survives(self):
        """`_get_risk_level` is deleted, not shimmed (design §6.2)."""
        assert not hasattr(Reveal2Calculator, "_get_risk_level")
        assert not hasattr(Reveal2Calculator, "_calculate_from_validated")

    def test_guideline_anchor(self, calculator):
        """Task 29 read `ehac237`.

        `chk_054_02_9a23d970` is the node that names the calculator ("Other
        risk-stratification tools have been developed from the US REVEAL, including
        the REVEAL 2.0 risk score calculator, and an abridged version (REVEAL Lite
        2)"), so it is both the definition and the recommendation node. `bands`
        stays null as a checked result: no node prints the <=6 / 7-8 / >=9
        categories, and the only REVEAL thresholds the corpus does print are the
        transplant cut-offs in `tbl_ehac237-T20`, which are actions, not floors.
        """
        guideline = calculator.guideline
        assert guideline.episode == "ehac237"
        assert guideline.definition == "chk_054_02_9a23d970"
        assert guideline.bands is None
        assert "6.2.7" in guideline.recommendation


class TestEnvelopeShape:
    """The contract this calculator has to satisfy (design §17.2)."""

    @pytest.fixture
    def calculator(self):
        return Reveal2Calculator()

    def test_calculate_returns_the_envelope(self, calculator):
        assert isinstance(calculator.calculate(_valid_data()), RiskResult)

    def test_headline_is_the_points_measure(self, calculator):
        assert_headline(calculator.calculate(_input_for_total(11)), POINTS_KEY)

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

    def test_the_transplant_thresholds_are_declared_as_actions(self, calculator):
        """Task 29's action pass.

        `tbl_ehac237-T20` ("Criteria for lung transplantation and listing in
        patients with pulmonary arterial hypertension") is the only node in the
        corpus attaching an action to a REVEAL score threshold: Referral — "ESC/ERS
        intermediate-high or high risk or REVEAL risk score >7 on appropriate PAH
        medication"; Listing — "ESC/ERS high risk or REVEAL risk score >10 on
        appropriate PAH medication". Both are strict, so on this integer grid they
        become `at_least=8` and `at_least=11` (design §6.3). They are transplant
        thresholds, not this ladder's band floors.
        """
        assert [
            (a.at_least, a.action, a.source) for a in PAH_MORTALITY_POINTS.actions
        ] == [
            (8, "referral for lung transplantation", "tbl_ehac237-T20"),
            (11, "listing for lung transplantation", "tbl_ehac237-T20"),
        ]
        low = get_measure(calculator.calculate(_input_for_total(6)), POINTS_KEY)
        assert low.actions == []
        crossed = get_measure(calculator.calculate(_input_for_total(11)), POINTS_KEY)
        assert [a.at_least for a in crossed.actions] == [8, 11]

    def test_no_assumptions_are_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or bucketed: every input is required."""
        assert calculator.calculate(_input_for_total(17)).assumptions == []
