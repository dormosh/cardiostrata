"""Tests for REVEAL 2.0 risk score calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.reveal2 import Reveal2Calculator, Reveal2Input
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return Reveal2Calculator()


class TestReveal2CalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "reveal2"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0

    def test_score_unit(self, calculator):
        assert calculator.score_unit == "points"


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
        assert result.systolic_bp == 120
        assert result.heart_rate == 80
        assert result.hospitalization_in_6mo is False
        assert result.six_minute_walk_distance == 400
        assert result.bnp_level is None
        assert result.nt_probnp_level is None
        assert result.pericardial_effusion is False
        assert result.dlco_predicted == 55.0
        assert result.mrap_gt_20 is False
        assert result.pvr_lt_5 is False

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

    def test_who_subgroup_ipah(self):
        data = self._valid_data({"who_group1_subgroup": "IPAH"})
        result = Reveal2Input.model_validate(data)
        assert result.who_group1_subgroup == "ipah"

    def test_who_subgroup_portopulmonary(self):
        data = self._valid_data({"who_group1_subgroup": "Portopulmonary"})
        result = Reveal2Input.model_validate(data)
        assert result.who_group1_subgroup == "portopulmonary"

    def test_who_subgroup_familial(self):
        data = self._valid_data({"who_group1_subgroup": "Familial"})
        result = Reveal2Input.model_validate(data)
        assert result.who_group1_subgroup == "familial"

    def test_who_subgroup_heritable(self):
        data = self._valid_data({"who_group1_subgroup": "Heritable"})
        result = Reveal2Input.model_validate(data)
        assert result.who_group1_subgroup == "heritable"

    def test_invalid_who_subgroup(self):
        data = self._valid_data({"who_group1_subgroup": "invalid"})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_sex_normalization_male(self):
        data = self._valid_data({"sex": "m"})
        result = Reveal2Input.model_validate(data)
        assert result.sex == "male"

    def test_sex_normalization_female(self):
        data = self._valid_data({"sex": "f"})
        result = Reveal2Input.model_validate(data)
        assert result.sex == "female"

    def test_sex_case_insensitive(self):
        data = self._valid_data({"sex": "MALE"})
        result = Reveal2Input.model_validate(data)
        assert result.sex == "male"

    def test_invalid_sex(self):
        data = self._valid_data({"sex": "other"})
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

    def test_invalid_nyha_class_low(self):
        data = self._valid_data({"nyha_class": 0})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_invalid_systolic_bp(self):
        data = self._valid_data({"systolic_bp": 30})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_invalid_heart_rate(self):
        data = self._valid_data({"heart_rate": 10})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_invalid_walk_distance(self):
        data = self._valid_data({"six_minute_walk_distance": -10})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)

    def test_invalid_dlco(self):
        data = self._valid_data({"dlco_predicted": 110.0})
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

    def test_invalid_boolean_string(self):
        data = self._valid_data({"renal_insufficiency": "maybe"})
        with pytest.raises(ValidationError):
            Reveal2Input.model_validate(data)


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
        """Example 1 from R docs: Low Risk, score = -5.

        Idiopathic, 40yo Female, Normal Renal, NYHA II, SBP 120, HR 80,
        No Hosp, 6MWD 450, NT-proBNP 200, No Effusion, DLCO 60, mRAP 10, PVR 4
        Score = 0 + 0 + 0 + 0 + 0 + 0 + 0 - 2 - 2 + 0 + 0 + 0 - 1 = -5
        """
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
        """Example 2 from R docs: High Risk, score = 14.

        CTD (+1), 70yo Male (+2), Renal (+1), NYHA III (+1), SBP 100 (+1),
        HR 100 (+1), Hosp (+1), 6MWD 150 (+1), BNP 900 (+2), Effusion (+1),
        DLCO 30 (+1), mRAP 22 (+1), PVR 8 (0)
        Score = 1 + 2 + 1 + 1 + 1 + 1 + 1 + 1 + 2 + 1 + 1 + 1 + 0 = 14
        """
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
        # All zero contributions: score = 0
        assert result.score == 0
        assert result.risk_level == "low"

    def test_portopulmonary_subgroup(self, calculator):
        """Test portopulmonary subgroup adds +3 points."""
        input_data = self._valid_data({
            "who_group1_subgroup": "portopulmonary",
        })
        result = calculator.calculate(input_data)
        assert result.score == 3
        assert result.risk_level == "low"

    def test_familial_subgroup(self, calculator):
        """Test familial subgroup adds +2 points."""
        input_data = self._valid_data({
            "who_group1_subgroup": "familial",
        })
        result = calculator.calculate(input_data)
        assert result.score == 2
        assert result.risk_level == "low"

    def test_heritable_subgroup(self, calculator):
        """Test heritable subgroup adds +2 points."""
        input_data = self._valid_data({
            "who_group1_subgroup": "heritable",
        })
        result = calculator.calculate(input_data)
        assert result.score == 2
        assert result.risk_level == "low"

    def test_ctd_subgroup(self, calculator):
        """Test CTD subgroup adds +1 point."""
        input_data = self._valid_data({
            "who_group1_subgroup": "ctd",
        })
        result = calculator.calculate(input_data)
        assert result.score == 1
        assert result.risk_level == "low"

    def test_male_over_60(self, calculator):
        """Test male > 60 adds +2 points."""
        input_data = self._valid_data({
            "age": 65,
        })
        result = calculator.calculate(input_data)
        assert result.score == 2

    def test_female_over_60_no_points(self, calculator):
        """Test female > 60 does NOT add points for age/sex combo."""
        input_data = self._valid_data({
            "sex": "female",
            "age": 65,
        })
        result = calculator.calculate(input_data)
        assert result.score == 0

    def test_male_under_60_no_points(self, calculator):
        """Test male <= 60 does NOT add points for age/sex combo."""
        input_data = self._valid_data({
            "age": 60,
        })
        result = calculator.calculate(input_data)
        assert result.score == 0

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

    def test_nyha_class_2(self, calculator):
        """Test NYHA class 2 adds 0 points."""
        input_data = self._valid_data({"nyha_class": 2})
        result = calculator.calculate(input_data)
        assert result.score == 0

    def test_sbp_under_110(self, calculator):
        """Test SBP < 110 adds 1 point."""
        input_data = self._valid_data({"systolic_bp": 109})
        result = calculator.calculate(input_data)
        assert result.score == 1

    def test_sbp_over_110(self, calculator):
        """Test SBP >= 110 adds 0 points."""
        input_data = self._valid_data({"systolic_bp": 110})
        result = calculator.calculate(input_data)
        assert result.score == 0

    def test_hr_over_96(self, calculator):
        """Test HR > 96 adds 1 point."""
        input_data = self._valid_data({"heart_rate": 97})
        result = calculator.calculate(input_data)
        assert result.score == 1

    def test_hr_under_96(self, calculator):
        """Test HR <= 96 adds 0 points."""
        input_data = self._valid_data({"heart_rate": 96})
        result = calculator.calculate(input_data)
        assert result.score == 0

    def test_walk_distance_over_440(self, calculator):
        """Test 6MWD >= 440 subtracts 2 points."""
        input_data = self._valid_data({"six_minute_walk_distance": 440})
        result = calculator.calculate(input_data)
        assert result.score == -2

    def test_walk_distance_320_to_439(self, calculator):
        """Test 6MWD 320-439 subtracts 1 point."""
        input_data = self._valid_data({"six_minute_walk_distance": 350})
        result = calculator.calculate(input_data)
        assert result.score == -1

    def test_walk_distance_165_to_319(self, calculator):
        """Test 6MWD 165-319 adds 0 points."""
        input_data = self._valid_data({"six_minute_walk_distance": 200})
        result = calculator.calculate(input_data)
        assert result.score == 0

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

    def test_bnp_50_to_199(self, calculator):
        """Test BNP 50-199 adds 0 points."""
        input_data = self._valid_data({"bnp_level": 100.0})
        result = calculator.calculate(input_data)
        assert result.score == 0

    def test_bnp_200_to_799(self, calculator):
        """Test BNP 200-799 adds 1 point."""
        input_data = self._valid_data({"bnp_level": 500.0})
        result = calculator.calculate(input_data)
        assert result.score == 1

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

    def test_nt_probnp_300_to_1099(self, calculator):
        """Test NT-proBNP 300-1099 adds 0 points."""
        input_data = self._valid_data({"nt_probnp_level": 500.0})
        result = calculator.calculate(input_data)
        assert result.score == 0

    def test_nt_probnp_over_1100(self, calculator):
        """Test NT-proBNP >= 1100 adds 2 points."""
        input_data = self._valid_data({"nt_probnp_level": 1100.0})
        result = calculator.calculate(input_data)
        assert result.score == 2

    def test_nt_probnp_takes_precedence(self, calculator):
        """Test NT-proBNP takes precedence when both are provided (but validation blocks this)."""
        # When both are provided, validation should reject
        input_data = self._valid_data({
            "bnp_level": 100.0,
            "nt_probnp_level": 500.0,
        })
        with pytest.raises(ValidationError):
            calculator.calculate(input_data)

    def test_no_bnp_no_nt_probnp(self, calculator):
        """Test neither BNP nor NT-proBNP provided adds 0 points."""
        input_data = self._valid_data({
            "bnp_level": None,
            "nt_probnp_level": None,
        })
        result = calculator.calculate(input_data)
        assert result.score == 0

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

    def test_dlco_over_40(self, calculator):
        """Test DLCO >= 40% adds 0 points."""
        input_data = self._valid_data({"dlco_predicted": 40.0})
        result = calculator.calculate(input_data)
        assert result.score == 0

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
        # portopulmonary=+3, male>60=+2, renal=+1, nyha4=+2, sbp<110=+1,
        # hr>96=+1, hosp=+1, walk<165=+1, bnp>=800=+2, effusion=+1,
        # dlco<40=+1, mrap>20=+1, pvr>=5=0
        # Total = 3+2+1+2+1+1+1+1+2+1+1+1 = 17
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
        # other=0, female=0, no renal=0, nyha1=-1, sbp>=110=0,
        # hr<=96=0, no hosp=0, walk>=440=-2, ntn<300=-2, no effusion=0,
        # dlco>=40=0, mrap<=20=0, pvr<5=-1
        # Total = -1 + -2 + -2 + -1 = -6
        assert result.score == -6
        assert result.risk_level == "low"


class TestGetRiskLevel:
    """Tests for risk level classification."""

    def test_low_risk_boundary(self):
        assert Reveal2Calculator._get_risk_level(6) == "low"

    def test_low_risk_negative(self):
        assert Reveal2Calculator._get_risk_level(-5) == "low"

    def test_intermediate_risk_7(self):
        assert Reveal2Calculator._get_risk_level(7) == "intermediate"

    def test_intermediate_risk_8(self):
        assert Reveal2Calculator._get_risk_level(8) == "intermediate"

    def test_high_risk_9(self):
        assert Reveal2Calculator._get_risk_level(9) == "high"

    def test_high_risk_very_high(self):
        assert Reveal2Calculator._get_risk_level(20) == "high"


class TestInputSchema:
    """Tests for the input schema generation."""

    def test_get_input_schema_returns_dict(self, calculator):
        schema = calculator.get_input_schema()
        assert isinstance(schema, dict)
        assert "properties" in schema
        assert "type" in schema

    def test_schema_contains_expected_fields(self, calculator):
        schema = calculator.get_input_schema()
        properties = schema.get("properties", {})
        expected_fields = {
            "who_group1_subgroup",
            "age",
            "sex",
            "renal_insufficiency",
            "nyha_class",
            "systolic_bp",
            "heart_rate",
            "hospitalization_in_6mo",
            "six_minute_walk_distance",
            "bnp_level",
            "nt_probnp_level",
            "pericardial_effusion",
            "dlco_predicted",
            "mrap_gt_20",
            "pvr_lt_5",
        }
        assert expected_fields.issubset(properties.keys())

    def test_schema_who_subgroup_enum(self, calculator):
        schema = calculator.get_input_schema()
        who_field = schema["properties"]["who_group1_subgroup"]
        # Should contain the valid enum values
        assert "other" in who_field.get("enum", [])
        assert "ctd" in who_field.get("enum", [])
        assert "portopulmonary" in who_field.get("enum", [])

    def test_schema_nyha_range(self, calculator):
        schema = calculator.get_input_schema()
        nyha_field = schema["properties"]["nyha_class"]
        assert nyha_field.get("minimum") == 1
        assert nyha_field.get("maximum") == 4

    def test_schema_bnp_optional(self, calculator):
        schema = calculator.get_input_schema()
        required = schema.get("required", [])
        assert "bnp_level" not in required
        assert "nt_probnp_level" not in required