from cardiomcp.calculators.score2_diabetes import SCORE2DiabetesCalculator, Score2DiabetesInput
from cardiomcp.core.base import CalculatorResult

def test_score2_diabetes_example():
    calculator = SCORE2DiabetesCalculator()
    input_data = Score2DiabetesInput(
        age=60,
        sex="male",
        smoking=False,
        sbp=140,
        total_cholesterol=5.5,
        hdl_cholesterol=1.3,
        hba1c=50,
        egfr=90,
        diabetes=True,
        age_diabetes_diagnosis=60,
        region="low",
        cholesterol_units="mmol/L",
        hba1c_units="mmol/mol"
    )
    
    # We need to call the internal _calculate_from_validated for testing purposes
    # or use the public interface if available. 
    # Since BaseCalculator might not have a public calculate method that takes input directly,
    # I'll use the internal one for this quick verification.
    
    result = calculator._calculate_from_validated(input_data)
    
    print(f"Score: {result.score}")
    print(f"Risk Level: {result.risk_level}")
    print(f"Metadata: {result.metadata}")

    assert round(result.score, 1) == 8.4
    assert result.risk_level == "Moderate risk"
    print("Verification successful!")

if __name__ == "__main__":
    test_score2_diabetes_example()
