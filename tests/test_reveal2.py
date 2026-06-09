"""Tests for REVEAL 2.0 risk score calculator."""

import pytest
from pydantic import ValidationError
from cardioriskmcp.calculators.reveal2 import Reveal2Calculator, Reveal2Input
from cardioriskmcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return Reveal2Calculator()


class TestInputModel:
    """Tests for the Reveal2Input Pydantic model directly."""

    def _valid_data(self, overrides=None):
        data = {
            "who_group1_subgroup": "other",
            "age": 50,
            "sex": "male",
            "renal_insufficiency": False,
            "nyha_class": 2,
            "systolic_bp": 120,
            "heart_rate": 80,
            "hospitalization_in_6mo": False,
            "six_minute_walk_distance": 400,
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

    def test_valid_input(self):
        result = Reveal2Input.model_validate(self._valid_data())
        assert result.who_group1_subgroup == "other"
        assert result.age == 50
        assert result.sex == "male"
        assert result.renal_insufficiency is False
        assert result.nyha_class == 2

    def test_valid_input_with_bnp(self):
        data = self._valid_data({"bnp_level": 300.0})
        result = Reveal2Input.model_validate(data)
        assert result.bnp_level == 300.0
        assert result.nt_probnp_level is None

    def test_valid_input_with_nt_probnp(self):
        data = self._valid_data({"nt_probnp_level": 500.0})
        result = Reveal2Input.model_validate(data)
        assert result.nt_probnp_level == 500.0
        assert result.bnp_level is None

    def test_bnp_and_nt_probnp_mutual_exclusivity(self):
        data = self._valid_data({"bnp_level": 300.0, "nt_probnp_level": 500.0})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_who_subgroup_normalization(self):
        data = self._valid_data({"who_group1_subgroup": "CTD"})
        result = Reveal2Input.model_validate(data)
        assert result.who_group1_subgroup == "ctd"

    def test_invalid_who_subgroup(self):
        data = self._valid_data({"who_group1_subgroup": "invalid"})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_invalid_age_too_low(self):
        data = self._valid_data({"age": 10})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_invalid_age_too_high(self):
        data = self._valid_data({"age": 150})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_invalid_nyha_class(self):
        data = self._valid_data({"nyha_class": 5})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_missing_required_field(self):
        data = self._valid_data()
        del data["age"]
        with pytest.raises(ValidationError) as exc_info:
            Reveal2Input.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_boolean_string_normalization(self):
        data = self._valid_data({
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

    def _valid_data(self, overrides=None):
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

    def test_low_risk_example_from_r_docs(self, calculator):
        """Example 1 from R docs: Low Risk, score = -5."""
        input_data = self._valid_data({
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
        assert result.score == -5
        assert result.risk_level == "low"

    def test_high_risk_example_from_r_docs(self, calculator):
        """Example 2 from R docs: High Risk, score = 14."""
        input_data = self._valid_data({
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
        assert result.score == 14
        assert result.risk_level == "high"

    def test_baseline_all_zero_contribution(self, calculator):
        """Test minimal risk patient with no risk factors contributing points."""
        input_data = self._valid_data({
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
        assert result.score == 0
        assert result.risk_level == "low"

    def test_portopulmonary_subgroup(self, calculator):
        """Test portopulmonary subgroup adds +3 points."""
        input_data = self._valid_data({"who_group1_subgroup": "portopulmonary"})
        result = calculator.calculate(input_data)
        assert result.score == 3

    def test_familial_subgroup(self, calculator):
        """Test familial subgroup adds +2 points."""
        input_data = self._valid_data({"who_group1_subgroup": "familial"})
        result = calculator.calculate(input_data)
        assert result.score == 2

    def test_ctd_subgroup(self, calculator):
        """Test CTD subgroup adds +1 point."""
        input_data = self._valid_data({"who_group1_subgroup": "ctd"})
        result = calculator.calculate(input_data)
        assert result.score == 1

    def test_male_over_60(self, calculator):
        """Test male > 60 adds +2 points."""
        input_data = self._valid_data({"age": 65})
        result = calculator.calculate(input_data)
        assert result.score == 2

    def test_nyha_class_1(self, calculator):
        """Test NYHA class 1 subtracts 1 point."""
        input_data = self._valid_data({"nyha_class": 1})
        result = calculator.calculate(input_data)
        assert result.score == -1

    def test_nyha_class_3(self, calculator):
        """Test NYHA class 3 adds 1 point."""
        input_data = self._valid_data({"nyha_class": 3})
        result = calculator.calculate(input_data)
        assert result.score == 1

    def test_nyha_class_4(self, calculator):
        """Test NYHA class 4 adds 2 points."""
        input_data = self._valid_data({"nyha_class": 4})
        result = calculator.calculate(input_data)
        assert result.score == 2

    def test_sbp_under_110(self, calculator):
        """Test SBP < 110 adds 1 point."""
        input_data = self._valid_data({"systolic_bp": 109})
        result = calculator.calculate(input_data)
        assert result.score == 1

    def test_hr_over_96(self, calculator):
        """Test HR > 96 adds 1 point."""
        input_data = self._valid_data({"heart_rate": 97})
        result = calculator.calculate(input_data)
        assert result.score == 1

    def test_walk_distance_over_440(self, calculator):
        """Test 6MWD >= 440 subtracts 2 points."""
        input_data = self._valid_data({"six_minute_walk_distance": 440})
        result = calculator.calculate(input_data)
        assert result.score == -2

    def test_walk_distance_under_165(self, calculator):
        """Test 6MWD < 165 adds 1 point."""
        input_data = self._valid_data({"six_minute_walk_distance": 164})
        result = calculator.calculate(input_data)
        assert result.score == 1

    def test_bnp_under_50(self, calculator):
        """Test BNP < 50 subtracts 2 points."""
        input_data = self._valid_data({"bnp_level": 49.0})
        result = calculator.calculate(input_data)
        assert result.score == -2

    def test_bnp_over_800(self, calculator):
        """Test BNP >= 800 adds 2 points."""
        input_data = self._valid_data({"bnp_level": 800.0})
        result = calculator.calculate(input_data)
        assert result.score == 2

    def test_nt_probnp_under_300(self, calculator):
        """Test NT-proBNP < 300 subtracts 2 points."""
        input_data = self._valid_data({"nt_probnp_level": 299.0})
        result = calculator.calculate(input_data)
        assert result.score == -2

    def test_nt_probnp_over_1100(self, calculator):
        """Test NT-proBNP >= 1100 adds 2 points."""
        input_data = self._valid_data({"nt_probnp_level": 1100.0})
        result = calculator.calculate(input_data)
        assert result.score == 2

    def test_pericardial_effusion(self, calculator):
        """Test pericardial effusion adds 1 point."""
        input_data = self._valid_data({"pericardial_effusion": True})
        result = calculator.calculate(input_data)
        assert result.score == 1

    def test_dlco_under_40(self, calculator):
        """Test DLCO < 40% adds 1 point."""
        input_data = self._valid_data({"dlco_predicted": 39.0})
        result = calculator.calculate(input_data)
        assert result.score == 1

    def test_mrap_gt_20(self, calculator):
        """Test mRAP > 20 adds 1 point."""
        input_data = self._valid_data({"mrap_gt_20": True})
        result = calculator.calculate(input_data)
        assert result.score == 1

    def test_pvr_lt_5(self, calculator):
        """Test PVR < 5 subtracts 1 point."""
        input_data = self._valid_data({"pvr_lt_5": True})
        result = calculator.calculate(input_data)
        assert result.score == -1

    def test_all_risk_factors_high(self, calculator):
        """Test maximum risk scenario."""
        input_data = self._valid_data({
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
        assert result.score == 17
        assert result.risk_level == "high"

    def test_all_negative_risk_factors(self, calculator):
        """Test scenario with maximum negative points."""
        input_data = self._valid_data({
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
        assert result.score == -6
        assert result.risk_level == "low"


class TestGetRiskLevel:
    """Tests for risk level classification."""

    @pytest.fixture
    def calc(self):
        return Reveal2Calculator()

    def test_low_risk_boundary(self, calc):
        assert calc._get_risk_level(6, validated_input=None) == "low"

    def test_intermediate_risk_7(self, calc):
        assert calc._get_risk_level(7, validated_input=None) == "intermediate"

    def test_high_risk_9(self, calc):
        assert calc._get_risk_level(9, validated_input=None) == "high"