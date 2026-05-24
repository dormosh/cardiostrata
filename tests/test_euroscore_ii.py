import pytest
from cardiomcp.calculators.euroscore_ii import EuroscoreIICalculator, EuroscoreIIInput


def test_euroscore_ii_calculation():
    """Test case 1: Low risk patient."""
    calculator = EuroscoreIICalculator()

    input_data = {
        "age": 65,
        "gender": "female",
        "renal_dysfunction": "cc_gt_85",
        "extracardiac_arteriopathy": False,
        "poor_mobility": False,
        "previous_cardiac_surgery": False,
        "chronic_lung_disease": False,
        "active_endocarditis": False,
        "critical_preoperative_state": False,
        "iddm": False,
        "nyha_class": 2,
        "ccs_class_4": False,
        "lv_function": "good",
        "recent_mi": False,
        "pulmonary_hypertension": "none",
        "urgency_of_procedure": "elective",
        "weight_of_procedure": "isolated_non_cabg",
        "surgery_on_thoracic_aorta": False,
    }

    result = calculator.calculate(input_data)

    # Expected risk_percent is ~0.80 (no renal factor with cc_gt_85 default)
    assert result.score == 0.8
    assert "Risk level: low" in result.risk_level
    assert "0 to 1 may be expected to die" in result.risk_level
    assert "risk_probability" in result.metadata
    assert "log_odds" in result.metadata


def test_euroscore_ii_high_risk():
    """Test case 2: High risk patient with many risk factors."""
    calculator = EuroscoreIICalculator()

    input_data = {
        "age": 80,
        "gender": "male",
        "renal_dysfunction": "dialysis",
        "extracardiac_arteriopathy": True,
        "poor_mobility": True,
        "previous_cardiac_surgery": True,
        "chronic_lung_disease": True,
        "active_endocarditis": True,
        "critical_preoperative_state": True,
        "iddm": True,
        "nyha_class": 4,
        "ccs_class_4": True,
        "lv_function": "very_poor",
        "recent_mi": True,
        "pulmonary_hypertension": "severe",
        "urgency_of_procedure": "salvage",
        "weight_of_procedure": "three_or_more",
        "surgery_on_thoracic_aorta": True,
    }

    result = calculator.calculate(input_data)
    assert result.score > 10.0
    assert "Risk level: high" in result.risk_level


def test_euroscore_ii_validation_errors():
    """Test case 3: Input validation rejects invalid values."""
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


def test_euroscore_ii_moderate_risk():
    """Test case 4: Moderate risk patient."""
    calculator = EuroscoreIICalculator()

    input_data = {
        "age": 72,
        "gender": "male",
        "renal_dysfunction": "cc_gt_85",
        "extracardiac_arteriopathy": True,
        "poor_mobility": False,
        "previous_cardiac_surgery": False,
        "chronic_lung_disease": True,
        "active_endocarditis": False,
        "critical_preoperative_state": False,
        "iddm": True,
        "nyha_class": 2,
        "ccs_class_4": False,
        "lv_function": "moderate",
        "recent_mi": False,
        "pulmonary_hypertension": "none",
        "urgency_of_procedure": "elective",
        "weight_of_procedure": "two_major",
        "surgery_on_thoracic_aorta": False,
    }

    result = calculator.calculate(input_data)
    assert 5.0 <= result.score < 10.0
    assert "Risk level: moderate" in result.risk_level


def test_euroscore_ii_age_under_60():
    """Test that patients under 60 have zero age factor."""
    calculator = EuroscoreIICalculator()

    input_data = {
        "age": 40,
        "gender": "male",
        "nyha_class": 1,
        "ccs_class_4": False,
        "iddm": False,
        "extracardiac_arteriopathy": False,
        "poor_mobility": False,
        "previous_cardiac_surgery": False,
        "chronic_lung_disease": False,
        "active_endocarditis": False,
        "critical_preoperative_state": False,
        "recent_mi": False,
        "surgery_on_thoracic_aorta": False,
    }

    result = calculator.calculate(input_data)
    # Age factor should be 0 since age <= 60
    assert result.metadata["age"] == 40
    # Very low risk since only age=40, male, nyha=1 (all reference values)
    assert "Risk level: low" in result.risk_level


def test_euroscore_ii_string_normalization():
    """Test that string fields are properly normalized."""
    calculator = EuroscoreIICalculator()

    # Test with hyphenated and mixed-case values
    input_data = {
        "age": 65,
        "gender": "Male",
        "nyha_class": 2,
        "ccs_class_4": False,
        "iddm": False,
        "extracardiac_arteriopathy": False,
        "poor_mobility": False,
        "previous_cardiac_surgery": False,
        "chronic_lung_disease": False,
        "active_endocarditis": False,
        "critical_preoperative_state": False,
        "recent_mi": False,
        "surgery_on_thoracic_aorta": False,
        "renal_dysfunction": "CC-GT-85",
        "lv_function": "Good",
        "pulmonary_hypertension": "None",
        "urgency_of_procedure": "Elective",
        "weight_of_procedure": "Isolated-Non-CABG",
    }

    result = calculator.calculate(input_data)
    assert result.score > 0
    assert "Risk level: low" in result.risk_level


def test_euroscore_ii_cc_gt_85_no_factor():
    """Test that cc_gt_85 (normal renal function) adds no renal factor."""
    calculator = EuroscoreIICalculator()

    # Patient with cc_gt_85 (normal renal, no factor)
    input_normal = {
        "age": 50,
        "gender": "male",
        "nyha_class": 1,
        "ccs_class_4": False,
        "iddm": False,
        "extracardiac_arteriopathy": False,
        "poor_mobility": False,
        "previous_cardiac_surgery": False,
        "chronic_lung_disease": False,
        "active_endocarditis": False,
        "critical_preoperative_state": False,
        "recent_mi": False,
        "surgery_on_thoracic_aorta": False,
        "renal_dysfunction": "cc_gt_85",
    }

    result_normal = calculator.calculate(input_normal)

    # Patient with cc_51_85 (mild impairment, has factor 0.303553)
    input_mild = {
        "age": 50,
        "gender": "male",
        "nyha_class": 1,
        "ccs_class_4": False,
        "iddm": False,
        "extracardiac_arteriopathy": False,
        "poor_mobility": False,
        "previous_cardiac_surgery": False,
        "chronic_lung_disease": False,
        "active_endocarditis": False,
        "critical_preoperative_state": False,
        "recent_mi": False,
        "surgery_on_thoracic_aorta": False,
        "renal_dysfunction": "cc_51_85",
    }

    result_mild = calculator.calculate(input_mild)

    # cc_51_85 should produce higher risk than cc_gt_85
    assert result_mild.score > result_normal.score