"""Tests for GRACE 2.0 ACS risk calculator."""

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.grace2 import (
    Grace2Calculator,
    Grace2Input,
)


# ============================================================
# Test fixtures
# ============================================================

@pytest.fixture
def calculator() -> Grace2Calculator:
    return Grace2Calculator()


# ============================================================
# Test Input Model
# ============================================================

class TestInputModel:
    def test_valid_long_form_input(self):
        """Valid long form input with all fields."""
        inp = Grace2Input(
            age=65,
            heart_rate=75,
            systolic_bp=120,
            creatinine=1.2,
            killip_class=1,
            cardiac_arrest=False,
            elevated_cardiac_enzymes=True,
            st_segment_deviation=False,
            outcome="one_year_death",
        )
        assert inp.age == 65
        assert inp.creatinine == 1.2
        assert inp.killip_class == 1
        assert inp.outcome == "one_year_death"

    def test_valid_substituted_input(self):
        """Valid substituted form input without creatinine and killip."""
        inp = Grace2Input(
            age=65,
            heart_rate=75,
            systolic_bp=120,
            cardiac_arrest=False,
            elevated_cardiac_enzymes=True,
            st_segment_deviation=False,
            renal_failure=True,
            diuretic_usage=True,
            outcome="one_year_death",
        )
        assert inp.creatinine is None
        assert inp.killip_class is None
        assert inp.renal_failure is True
        assert inp.diuretic_usage is True

    def test_default_outcome(self):
        """Default outcome should be one_year_death."""
        inp = Grace2Input(
            age=65,
            heart_rate=75,
            systolic_bp=120,
            cardiac_arrest=False,
            elevated_cardiac_enzymes=True,
            st_segment_deviation=False,
        )
        assert inp.outcome == "one_year_death"

    def test_invalid_outcome(self):
        """Invalid outcome raises ValidationError."""
        with pytest.raises(ValidationError, match="Invalid outcome"):
            Grace2Input(
                age=65,
                heart_rate=75,
                systolic_bp=120,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
                outcome="invalid_outcome",
            )

    def test_all_outcome_values(self):
        """All outcome values are accepted."""
        outcomes = [
            "in_hospital_death", "six_month_death", "one_year_death",
            "three_year_death", "one_year_death_or_mi",
        ]
        for outcome in outcomes:
            inp = Grace2Input(
                age=65,
                heart_rate=75,
                systolic_bp=120,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
                outcome=outcome,
            )
            assert inp.outcome == outcome

    def test_age_too_young(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=17,
                heart_rate=75,
                systolic_bp=120,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )

    def test_age_too_old(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=121,
                heart_rate=75,
                systolic_bp=120,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )

    def test_heart_rate_out_of_range(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=65,
                heart_rate=10,
                systolic_bp=120,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )

    def test_systolic_bp_out_of_range(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=65,
                heart_rate=75,
                systolic_bp=40,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )

    def test_creatinine_out_of_range(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=65,
                heart_rate=75,
                systolic_bp=120,
                creatinine=0.05,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )

    def test_killip_class_out_of_range(self):
        with pytest.raises(ValidationError):
            Grace2Input(
                age=65,
                heart_rate=75,
                systolic_bp=120,
                killip_class=5,
                cardiac_arrest=False,
                elevated_cardiac_enzymes=True,
                st_segment_deviation=False,
            )


# ============================================================
# Test 1-Year Death Calculation
# ============================================================

class TestOneYearDeath:
    def test_long_form_typical_patient(self, calculator):
        """Typical 65yo patient with long form."""
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "outcome": "one_year_death",
        })
        assert result.score > 0
        assert result.score < 100
        # one_year_death has no risk level thresholds defined in calculator
        assert isinstance(result.risk_level, str)

    def test_long_form_young_low_risk(self, calculator):
        """Young patient with minimal risk factors."""
        result = calculator.calculate({
            "age": 30,
            "heart_rate": 60,
            "systolic_bp": 130,
            "creatinine": 0.8,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": False,
            "st_segment_deviation": False,
            "outcome": "one_year_death",
        })
        assert result.score < 5
        # one_year_death has no risk level thresholds defined in calculator
        assert isinstance(result.risk_level, str)

    def test_long_form_elderly_high_risk(self, calculator):
        """Elderly patient with many risk factors."""
        result = calculator.calculate({
            "age": 85,
            "heart_rate": 120,
            "systolic_bp": 80,
            "creatinine": 3.0,
            "killip_class": 3,
            "cardiac_arrest": True,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": True,
            "outcome": "one_year_death",
        })
        assert result.score > 10
        # one_year_death has no risk level thresholds defined in calculator
        assert isinstance(result.risk_level, str)

    def test_substituted_form(self, calculator):
        """Substituted form without creatinine and killip."""
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "renal_failure": False,
            "diuretic_usage": False,
            "outcome": "one_year_death",
        })
        assert result.score > 0
        assert result.score < 100

    def test_substituted_with_renal_failure(self, calculator):
        """Substituted form with renal failure."""
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "renal_failure": True,
            "diuretic_usage": False,
            "outcome": "one_year_death",
        })
        assert result.score > 0

    def test_substituted_with_diuretic(self, calculator):
        """Substituted form with diuretic usage."""
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "renal_failure": False,
            "diuretic_usage": True,
            "outcome": "one_year_death",
        })
        assert result.score > 0

    def test_cardiac_arrest_impact(self, calculator):
        """Cardiac arrest should increase risk."""
        base = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "outcome": "one_year_death",
        })
        with_arrest = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": True,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "outcome": "one_year_death",
        })
        assert with_arrest.score > base.score

    def test_killip_class_4_extreme(self, calculator):
        """Killip class 4 should produce high risk."""
        result = calculator.calculate({
            "age": 75,
            "heart_rate": 110,
            "systolic_bp": 90,
            "creatinine": 2.5,
            "killip_class": 4,
            "cardiac_arrest": True,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": True,
            "outcome": "one_year_death",
        })
        assert result.score > 10
        # one_year_death has no risk level thresholds defined in calculator
        assert isinstance(result.risk_level, str)


# ============================================================
# Test In-Hospital Death
# ============================================================

class TestInHospitalDeath:
    def test_typical_patient(self, calculator):
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "outcome": "in_hospital_death",
        })
        assert result.score > 0
        assert result.score < 100

    def test_young_low_risk(self, calculator):
        result = calculator.calculate({
            "age": 35,
            "heart_rate": 70,
            "systolic_bp": 130,
            "creatinine": 0.8,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": False,
            "st_segment_deviation": False,
            "outcome": "in_hospital_death",
        })
        assert result.score < 2
        assert result.risk_level == "low"

    def test_elderly_high_risk(self, calculator):
        result = calculator.calculate({
            "age": 85,
            "heart_rate": 120,
            "systolic_bp": 80,
            "creatinine": 3.0,
            "killip_class": 4,
            "cardiac_arrest": True,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": True,
            "outcome": "in_hospital_death",
        })
        assert result.score > 5
        assert result.risk_level == "high"

    def test_substituted_form(self, calculator):
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "renal_failure": False,
            "diuretic_usage": False,
            "outcome": "in_hospital_death",
        })
        assert result.score > 0


# ============================================================
# Test 6-Month Death
# ============================================================

class TestSixMonthDeath:
    def test_typical_patient(self, calculator):
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "outcome": "six_month_death",
        })
        assert result.score > 0
        assert result.score < 100

    def test_young_low_risk(self, calculator):
        result = calculator.calculate({
            "age": 35,
            "heart_rate": 70,
            "systolic_bp": 130,
            "creatinine": 0.8,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": False,
            "st_segment_deviation": False,
            "outcome": "six_month_death",
        })
        assert result.score < 3

    def test_elderly_high_risk(self, calculator):
        result = calculator.calculate({
            "age": 85,
            "heart_rate": 120,
            "systolic_bp": 80,
            "creatinine": 3.0,
            "killip_class": 4,
            "cardiac_arrest": True,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": True,
            "outcome": "six_month_death",
        })
        assert result.score > 10
        assert result.risk_level == "high"


# ============================================================
# Test 3-Year Death
# ============================================================

class TestThreeYearDeath:
    def test_typical_patient(self, calculator):
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "outcome": "three_year_death",
        })
        assert result.score > 0
        assert result.score < 100

    def test_young_low_risk(self, calculator):
        result = calculator.calculate({
            "age": 35,
            "heart_rate": 70,
            "systolic_bp": 130,
            "creatinine": 0.8,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": False,
            "st_segment_deviation": False,
            "outcome": "three_year_death",
        })
        assert result.score < 5
        # three_year_death has no risk level thresholds defined in calculator
        assert isinstance(result.risk_level, str)

    def test_elderly_high_risk(self, calculator):
        result = calculator.calculate({
            "age": 85,
            "heart_rate": 120,
            "systolic_bp": 80,
            "creatinine": 3.0,
            "killip_class": 4,
            "cardiac_arrest": True,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": True,
            "outcome": "three_year_death",
        })
        assert result.score > 15
        # three_year_death has no risk level thresholds defined in calculator
        assert isinstance(result.risk_level, str)

    def test_substituted_form(self, calculator):
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "renal_failure": False,
            "diuretic_usage": False,
            "outcome": "three_year_death",
        })
        assert result.score > 0


# ============================================================
# Test 1-Year Death or MI
# ============================================================

class TestOneYearDeathOrMI:
    def test_typical_patient(self, calculator):
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "outcome": "one_year_death_or_mi",
        })
        assert result.score > 0
        assert result.score < 100

    def test_death_or_mi_higher_than_death_only(self, calculator):
        """Death/MI combined should be higher than death only."""
        death_only = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "outcome": "one_year_death",
        })
        death_or_mi = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "outcome": "one_year_death_or_mi",
        })
        assert death_or_mi.score > death_only.score

    def test_substituted_form(self, calculator):
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "renal_failure": False,
            "diuretic_usage": False,
            "outcome": "one_year_death_or_mi",
        })
        assert result.score > 0

# ============================================================
# Test Result Structure
# ============================================================

class TestResultStructure:
    def test_result_has_required_fields(self, calculator):
        # Use in_hospital_death which has risk level thresholds defined
        result = calculator.calculate({
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "outcome": "in_hospital_death",
        })
        assert result.score is not None
        assert result.score_type == "percentage"
        assert result.risk_level in ("low", "intermediate", "high")

    def test_result_non_negative(self, calculator):
        result = calculator.calculate({
            "age": 30,
            "heart_rate": 60,
            "systolic_bp": 130,
            "creatinine": 0.8,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": False,
            "st_segment_deviation": False,
            "outcome": "one_year_death",
        })
        assert result.score >= 0


# ============================================================
# Test Calculator Metadata
# ============================================================

class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "grace2"

    def test_description(self, calculator):
        assert "GRACE" in calculator.description
        assert "ACS" in calculator.description

    def test_score_unit(self, calculator):
        assert calculator.score_unit == "percentage"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() == Grace2Input

    def test_schema(self, calculator):
        schema = calculator.get_input_schema()
        assert "properties" in schema
        assert "outcome" in schema["properties"]