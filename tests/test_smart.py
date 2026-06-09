import pytest
from cardioriskmcp.calculators.smart import SmartCalculator


def test_smart_calculation_sanity():
    """Test SMART calculation with a sample patient and verify result is in valid range."""
    input_data = {
        "age": 65,
        "sex": "male",
        "diabetes": True,
        "current_smoking": False,
        "systolic_bp": 140,
        "total_cholesterol": 5.5,
        "hdl_cholesterol": 1.2,
        "hscrp": 0.5,
        "egfr": 72,
        "years_since_first_event": 5,
        "cad": True,
        "cevd": False,
        "pad": False,
        "aaa": False,
    }

    calculator = SmartCalculator()
    result = calculator.calculate(input_data)

    assert result.score > 0
    assert result.score <= 100
    assert isinstance(result.risk_level, str)


def test_smart_calculation_female_nonsmoker():
    """Test SMART calculation for a female non-smoker with moderate risk factors."""
    input_data = {
        "age": 55,
        "sex": "female",
        "diabetes": False,
        "current_smoking": False,
        "systolic_bp": 120,
        "total_cholesterol": 4.5,
        "hdl_cholesterol": 1.5,
        "hscrp": 0.3,
        "egfr": 90,
        "years_since_first_event": 2,
        "cad": False,
        "cevd": True,
        "pad": False,
        "aaa": False,
    }

    calculator = SmartCalculator()
    result = calculator.calculate(input_data)

    assert result.score > 0
    assert result.score <= 100


def test_smart_high_risk_patient():
    """Test SMART calculation for a high-risk patient with multiple comorbidities."""
    input_data = {
        "age": 75,
        "sex": "male",
        "diabetes": True,
        "current_smoking": True,
        "systolic_bp": 160,
        "total_cholesterol": 6.5,
        "hdl_cholesterol": 0.9,
        "hscrp": 1.0,
        "egfr": 45,
        "years_since_first_event": 10,
        "cad": True,
        "cevd": True,
        "pad": True,
        "aaa": True,
    }

    calculator = SmartCalculator()
    result = calculator.calculate(input_data)

    assert result.score > 0
    assert result.score <= 100


def test_smart_invalid_input():
    """Test that invalid input raises ValidationError."""
    from pydantic import ValidationError

    calculator = SmartCalculator()
    invalid_input = {
        "age": -5,  # Invalid age
        "sex": "invalid_sex",
        "systolic_bp": 140,
        "total_cholesterol": 5.5,
        "hdl_cholesterol": 1.2,
        "hscrp": 0.5,
        "egfr": 72,
        "years_since_first_event": 5,
    }

    with pytest.raises(ValidationError):
        calculator.calculate(invalid_input)


def test_smart_sex_normalization():
    """Test that sex normalization works (case-insensitive, short forms)."""
    calculator = SmartCalculator()
    base_input = {
        "age": 60,
        "diabetes": False,
        "current_smoking": False,
        "systolic_bp": 130,
        "total_cholesterol": 5.0,
        "hdl_cholesterol": 1.3,
        "hscrp": 0.4,
        "egfr": 80,
        "years_since_first_event": 3,
        "cad": True,
        "cevd": False,
        "pad": False,
        "aaa": False,
    }

    # Test with "M"
    result_m = calculator.calculate({**base_input, "sex": "M"})
    assert result_m.score > 0

    # Test with "male"
    result_male = calculator.calculate({**base_input, "sex": "male"})
    assert result_m.score == result_male.score

    # Test with "F"
    result_f = calculator.calculate({**base_input, "sex": "F"})
    assert result_f.score > 0

    # Test with "female"
    result_female = calculator.calculate({**base_input, "sex": "female"})
    assert result_f.score == result_female.score


def test_smart_name_and_description():
    """Test that calculator name and description are set correctly."""
    calculator = SmartCalculator()
    assert calculator.name == "smart"
    assert "10-year" in calculator.description
    assert "SMART" in calculator.description


def test_smart_registration():
    """Test that SMART calculator is registered in the registry."""
    from cardioriskmcp.core.registry import CalculatorRegistry

    registry = CalculatorRegistry()
    assert registry.has_calculator("smart")
