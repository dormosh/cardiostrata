import pytest
from cardiomcp.calculators.euroscore_ii import EuroscoreIICalculator, EuroscoreIIInput

def test_euroscore_ii_calculation():
    calculator = EuroscoreIICalculator()
    
    # Test case 1: Low risk
    input_data = {
        "age": 65,
        "gender": "female",
        "renal_impairment": "creatinine_clearance_50_85",
        "extracardiac_arteriopathy": False,
        "poor_mobility": False,
        "previous_cardiac_surgery": False,
        "chronic_lung_disease": False,
        "active_endocarditis": False,
        "critical_preoperative_state": False,
        "diabetes_on_insulin": False,
        "nyha_class": 2,
        "ccs_class_4_angina": False,
        "lv_function": "normal",
        "recent_mi": False,
        "pulmonary_hypertension": "none",
        "urgency": "elective",
        "weight_of_intervention": "single_non_cabg",
        "surgery_on_thoracic_aorta": False
    }
    
    result = calculator.calculate(input_data)
    
    # Expected risk_percent is ~1.05 based on manual calculation from R code
    assert result.score == 1.05
    assert result.risk_level == "low"
    assert "risk_probability" in result.metadata
    assert "log_odds" in result.metadata

def test_euroscore_ii_high_risk():
    calculator = EuroscoreIICalculator()
    
    # Test case 2: High risk (many factors)
    input_data = {
        "age": 80,
        "gender": "male",
        "renal_impairment": "dialysis",
        "extracardiac_arteriopathy": True,
        "poor_mobility": True,
        "previous_cardiac_surgery": True,
        "chronic_lung_disease": True,
        "active_endocarditis": True,
        "critical_preoperative_state": True,
        "diabetes_on_insulin": True,
        "nyha_class": 4,
        "ccs_class_4_angina": True,
        "lv_function": "very_poor",
        "recent_mi": True,
        "pulmonary_hypertension": "severe",
        "urgency": "salvage",
        "weight_of_intervention": "three_procedures",
        "surgery_on_thoracic_aorta": True
    }
    
    result = calculator.calculate(input_data)
    assert result.score > 10.0
    assert result.risk_level == "high"

def test_euroscore_ii_validation_errors():
    calculator = EuroscoreIICalculator()
    
    # Invalid age
    with pytest.raises(Exception):
        calculator.calculate({"age": -1, "gender": "male"})
    
    # Invalid gender
    with pytest.raises(Exception):
        calculator.calculate({"age": 50, "gender": "unknown"})

    # Invalid nyha_class
    with pytest.raises(Exception):
        calculator.calculate({"age": 50, "gender": "male", "nyha_class": 5})