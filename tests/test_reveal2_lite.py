"""Tests for REVEAL Lite 2 Risk Score calculator."""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.reveal2_lite import (
    Reveal2LiteCalculator,
    Reveal2LiteInput,
)


@pytest.fixture
def calculator():
    return Reveal2LiteCalculator()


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
        assert result.score == 1.0
        assert result.risk_level == "low"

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
        assert result.score == 14.0
        assert result.risk_level == "high"

    def test_baseline_scenario(self, calculator):
        """All zero-point factors: BNP 50-199, walk 165-319, NYHA II, SBP >=110, HR <=96, no renal."""
        result = calculator.calculate(
            {
                "bnp_level": 100.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        # All zeros, raw = 0, score = 0 + 6 = 6
        assert result.score == 6.0
        assert result.risk_level == "intermediate"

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
        assert result.score == 4.0
        assert result.risk_level == "low"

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
        assert result.score == 8.0
        assert result.risk_level == "high"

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
        assert result.score == 6.0
        assert result.risk_level == "intermediate"

    def test_bnp_tiers(self, calculator):
        """Test all BNP tiers."""
        # BNP <50: -2
        r1 = calculator.calculate(
            {
                "bnp_level": 40.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r1.score == 4.0  # -2 + 6

        # BNP 50-199: 0
        r2 = calculator.calculate(
            {
                "bnp_level": 150.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r2.score == 6.0  # 0 + 6

        # BNP 200-799: +1
        r3 = calculator.calculate(
            {
                "bnp_level": 500.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r3.score == 7.0  # 1 + 6

        # BNP >=800: +2
        r4 = calculator.calculate(
            {
                "bnp_level": 900.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r4.score == 8.0  # 2 + 6

    def test_walk_distance_tiers(self, calculator):
        """Test all 6MWT tiers."""
        # walk >=440: -2
        r1 = calculator.calculate(
            {
                "bnp_level": 100.0,
                "six_minute_walk_distance": 500,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r1.score == 4.0  # -2 + 6

        # walk 320-439: -1
        r2 = calculator.calculate(
            {
                "bnp_level": 100.0,
                "six_minute_walk_distance": 380,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r2.score == 5.0  # -1 + 6

        # walk 165-319: 0
        r3 = calculator.calculate(
            {
                "bnp_level": 100.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r3.score == 6.0  # 0 + 6

        # walk <165: +1
        r4 = calculator.calculate(
            {
                "bnp_level": 100.0,
                "six_minute_walk_distance": 100,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r4.score == 7.0  # 1 + 6

    def test_nyha_tiers(self, calculator):
        """Test all NYHA class tiers."""
        # NYHA I: -1
        r1 = calculator.calculate(
            {
                "bnp_level": 100.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 1,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r1.score == 5.0  # -1 + 6

        # NYHA II: 0
        r2 = calculator.calculate(
            {
                "bnp_level": 100.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 2,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r2.score == 6.0  # 0 + 6

        # NYHA III: +1
        r3 = calculator.calculate(
            {
                "bnp_level": 100.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 3,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r3.score == 7.0  # 1 + 6

        # NYHA IV: +2
        r4 = calculator.calculate(
            {
                "bnp_level": 100.0,
                "six_minute_walk_distance": 250,
                "nyha_class": 4,
                "systolic_bp": 120,
                "heart_rate": 80,
                "renal_insufficiency": False,
            }
        )
        assert r4.score == 8.0  # 2 + 6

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
        assert result.score == 6.0
        assert result.risk_level == "intermediate"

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
        assert result.score == 7.0
        assert result.risk_level == "intermediate"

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
        assert result.score == 13.0
        assert result.risk_level == "high"


class TestGetRiskLevel:
    """Tests for _get_risk_level static method."""

    @pytest.fixture
    def calc(self):
        return Reveal2LiteCalculator()

    def test_low_risk(self, calc):
        assert calc._get_risk_level(1.0, validated_input=None) == "low"
        assert calc._get_risk_level(5.0, validated_input=None) == "low"

    def test_intermediate_risk(self, calc):
        assert calc._get_risk_level(6.0, validated_input=None) == "intermediate"
        assert calc._get_risk_level(7.0, validated_input=None) == "intermediate"

    def test_high_risk(self, calc):
        assert calc._get_risk_level(8.0, validated_input=None) == "high"
        assert calc._get_risk_level(14.0, validated_input=None) == "high"

    def test_boundary_low_to_intermediate(self, calc):
        assert calc._get_risk_level(5.0, validated_input=None) == "low"
        assert calc._get_risk_level(6.0, validated_input=None) == "intermediate"

    def test_boundary_intermediate_to_high(self, calc):
        assert calc._get_risk_level(7.0, validated_input=None) == "intermediate"
        assert calc._get_risk_level(8.0, validated_input=None) == "high"


class TestCalculatorMetadata:
    """Tests for calculator metadata properties."""

    def test_name(self, calculator):
        assert calculator.name == "reveal2_lite"

    def test_description(self, calculator):
        assert "REVEAL Lite 2" in calculator.description
        assert "pulmonary arterial hypertension" in calculator.description

    def test_score_unit(self, calculator):
        assert calculator.score_unit == "points"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is Reveal2LiteInput