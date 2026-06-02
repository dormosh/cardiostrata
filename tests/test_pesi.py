"""Tests for Pulmonary Embolism Severity Index (PESI) calculator."""

import pytest
from pydantic import ValidationError
from cardiomcp.calculators.pesi import PesiCalculator, PesiInput
from cardiomcp.core.base import CalculatorResult


@pytest.fixture
def calculator():
    return PesiCalculator()


class TestPesiCalculatorName:
    def test_name(self, calculator):
        assert calculator.name == "pesi"

    def test_description_is_non_empty(self, calculator):
        assert len(calculator.description) > 0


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
        data = {
            "age": 10,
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
        with pytest.raises(ValidationError):
            PesiInput.model_validate(data)

    def test_invalid_age_too_high(self):
        data = {
            "age": 150,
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
        with pytest.raises(ValidationError):
            PesiInput.model_validate(data)

    def test_missing_required_field(self):
        data = {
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
        with pytest.raises(ValidationError) as exc_info:
            PesiInput.model_validate(data)
        errors = exc_info.value.errors()
        field_errors = [e["loc"][0] for e in errors]
        assert "age" in field_errors

    def test_sex_normalization_male(self):
        data = {
            "age": 55,
            "sex": "m",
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
        assert result.sex == "male"

    def test_sex_normalization_female(self):
        data = {
            "age": 55,
            "sex": "f",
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
        assert result.sex == "female"

    def test_invalid_sex(self):
        data = {
            "age": 55,
            "sex": "other",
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
        with pytest.raises(ValidationError):
            PesiInput.model_validate(data)

    def test_invalid_heart_rate_too_low(self):
        data = {
            "age": 55,
            "sex": "male",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 10,
            "systolic_bp": 120,
            "respiratory_rate": 16,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        }
        with pytest.raises(ValidationError):
            PesiInput.model_validate(data)

    def test_invalid_oxygen_saturation_above_100(self):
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
            "oxygen_saturation": 101.0,
        }
        with pytest.raises(ValidationError):
            PesiInput.model_validate(data)

    def test_invalid_temperature_out_of_range(self):
        data = {
            "age": 55,
            "sex": "male",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "respiratory_rate": 16,
            "temperature": 25.0,
            "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        }
        with pytest.raises(ValidationError):
            PesiInput.model_validate(data)


class TestCalculate:
    def test_young_male_no_risk_factors_class_i(self, calculator):
        """Young male with no risk factors — Class I (Very Low Risk)."""
        input_data = {
            "age": 30,
            "sex": "male",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 75,
            "systolic_bp": 120,
            "respiratory_rate": 16,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        # age=30, male=10 => 40
        assert result.score == 40.0
        assert result.risk_level == "very_low"

    def test_female_all_risk_factors_class_v(self, calculator):
        """Female with all risk factors — Class V (Very High Risk)."""
        input_data = {
            "age": 80,
            "sex": "female",
            "cancer_history": True,
            "heart_failure_history": True,
            "chronic_lung_disease": True,
            "heart_rate": 120,
            "systolic_bp": 85,
            "respiratory_rate": 35,
            "temperature": 35.5,
            "altered_mental_status": True,
            "oxygen_saturation": 85.0,
        }
        result = calculator.calculate(input_data)
        # age=80, cancer=30, hf=10, lung=10, hr=20, sbp=30, rr=20, temp=20, mental=60, spo2=20 => 300
        assert result.score == 300.0
        assert result.risk_level == "very_high"

    def test_class_ii_low_risk(self, calculator):
        """Patient scoring in Class II range (66-85)."""
        input_data = {
            "age": 55,
            "sex": "female",
            "cancer_history": True,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 90,
            "systolic_bp": 120,
            "respiratory_rate": 18,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 95.0,
        }
        result = calculator.calculate(input_data)
        # age=55, cancer=30 => 85
        assert result.score == 85.0
        assert result.risk_level == "low"

    def test_class_iii_moderate_risk(self, calculator):
        """Patient scoring in Class III range (86-105)."""
        input_data = {
            "age": 55,
            "sex": "female",
            "cancer_history": True,
            "heart_failure_history": True,
            "chronic_lung_disease": False,
            "heart_rate": 90,
            "systolic_bp": 120,
            "respiratory_rate": 18,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 95.0,
        }
        result = calculator.calculate(input_data)
        # age=55, cancer=30, hf=10 => 95
        assert result.score == 95.0
        assert result.risk_level == "moderate"

    def test_class_iv_high_risk(self, calculator):
        """Patient scoring in Class IV range (106-125)."""
        input_data = {
            "age": 55,
            "sex": "female",
            "cancer_history": True,
            "heart_failure_history": True,
            "chronic_lung_disease": True,
            "heart_rate": 90,
            "systolic_bp": 120,
            "respiratory_rate": 18,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 95.0,
        }
        result = calculator.calculate(input_data)
        # age=55, cancer=30, hf=10, lung=10 => 105... need more
        # Actually that's 105 which is Class III. Add heart_rate >= 110.
        input_data["heart_rate"] = 120
        result = calculator.calculate(input_data)
        # age=55, cancer=30, hf=10, lung=10, hr=20 => 125
        assert result.score == 125.0
        assert result.risk_level == "high"

    def test_heart_rate_threshold(self, calculator):
        """Test heart rate at threshold (110 should trigger)."""
        input_data = {
            "age": 30,
            "sex": "male",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 110,
            "systolic_bp": 120,
            "respiratory_rate": 16,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        # age=30, male=10, hr_ge_110=20 => 60
        assert result.score == 60.0

    def test_heart_rate_below_threshold(self, calculator):
        """Test heart rate below threshold (109 should not trigger)."""
        input_data = {
            "age": 30,
            "sex": "male",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 109,
            "systolic_bp": 120,
            "respiratory_rate": 16,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        # age=30, male=10 => 40
        assert result.score == 40.0

    def test_systolic_bp_below_threshold(self, calculator):
        """Test systolic BP below 100 triggers points."""
        input_data = {
            "age": 30,
            "sex": "female",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 80,
            "systolic_bp": 99,
            "respiratory_rate": 16,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        # age=30, sbp_lt_100=30 => 60
        assert result.score == 60.0

    def test_systolic_bp_at_threshold(self, calculator):
        """Test systolic BP at exactly 100 does not trigger."""
        input_data = {
            "age": 30,
            "sex": "female",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 80,
            "systolic_bp": 100,
            "respiratory_rate": 16,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        # age=30 => 30
        assert result.score == 30.0

    def test_temperature_below_threshold(self, calculator):
        """Test temperature below 36.0 triggers points."""
        input_data = {
            "age": 30,
            "sex": "female",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "respiratory_rate": 16,
            "temperature": 35.9,
            "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        # age=30, temp_lt_36=20 => 50
        assert result.score == 50.0

    def test_altered_mental_status(self, calculator):
        """Test altered mental status adds 60 points."""
        input_data = {
            "age": 30,
            "sex": "female",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "respiratory_rate": 16,
            "temperature": 37.0,
            "altered_mental_status": True,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        # age=30, mental=60 => 90
        assert result.score == 90.0
        assert result.risk_level == "moderate"

    def test_oxygen_saturation_below_threshold(self, calculator):
        """Test SpO2 below 90 triggers points."""
        input_data = {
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
            "oxygen_saturation": 89.9,
        }
        result = calculator.calculate(input_data)
        # age=30, spo2_lt_90=20 => 50
        assert result.score == 50.0

    def test_respiratory_rate_at_threshold(self, calculator):
        """Test respiratory rate at exactly 30 triggers points."""
        input_data = {
            "age": 30,
            "sex": "female",
            "cancer_history": False,
            "heart_failure_history": False,
            "chronic_lung_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "respiratory_rate": 30,
            "temperature": 37.0,
            "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        }
        result = calculator.calculate(input_data)
        # age=30, rr_ge_30=20 => 50
        assert result.score == 50.0


class TestInputSchema:
    def test_get_input_schema_returns_dict(self, calculator):
        schema = calculator.get_input_schema()
        assert isinstance(schema, dict)
        assert "properties" in schema
        assert "type" in schema

    def test_schema_contains_expected_fields(self, calculator):
        schema = calculator.get_input_schema()
        properties = schema.get("properties", {})
        expected_fields = {
            "age",
            "sex",
            "cancer_history",
            "heart_failure_history",
            "chronic_lung_disease",
            "heart_rate",
            "systolic_bp",
            "respiratory_rate",
            "temperature",
            "altered_mental_status",
            "oxygen_saturation",
        }
        assert expected_fields.issubset(properties.keys())