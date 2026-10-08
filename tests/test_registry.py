"""Integration tests for calculator registry discovery behavior."""

import pytest
from cardioriskmcp.core.registry import CalculatorRegistry
from cardioriskmcp.core.base import CalculatorDescription

EXPECTED_CALCULATOR_IDS = {
    "dapt", "duke_treadmill", "cha2ds2_va", "cha2ds2_vasc",
    "euroscore_ii", "framingham_hard_chd", "grace2", "has_bled",
    "hcm_risk_scd", "khorana", "life_hf", "life_preserved", "lmna_risk_vta", "pah_risk_3strata", "pah_risk_4strata", "pesi", "pln_risk",
    "prevent_cvd_base10y", "qrisk3", "reveal2", "reveal2_lite",
    "score2", "score2_diabetes", "score2_op", "score2_hf", "precise_dapt",
    "smart", "smart2", "smart2_hf", "spesi",
}

def test_describe_all_returns_expected_calculators():
    registry = CalculatorRegistry()
    descriptions = registry.describe_all()
    ids = {d.id for d in descriptions}
    assert ids == EXPECTED_CALCULATOR_IDS
    assert len(descriptions) >= 30

def test_describe_all_returns_sorted_descriptions():
    registry = CalculatorRegistry()
    descriptions = registry.describe_all()
    ids = [d.id for d in descriptions]
    assert ids == sorted(ids)

def test_describe_all_each_has_schema():
    registry = CalculatorRegistry()
    descriptions = registry.describe_all()
    for d in descriptions:
        assert isinstance(d, CalculatorDescription)
        assert d.id
        assert d.description
        assert d.score_unit in ("points", "percentage")
        assert isinstance(d.schema, dict)

def test_describe_one_returns_description():
    registry = CalculatorRegistry()
    desc = registry.describe_one("cha2ds2_vasc")
    assert desc.id == "cha2ds2_vasc"
    assert desc.score_unit == "points"
    assert "properties" in desc.schema

def test_describe_one_unknown_raises_with_context():
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.describe_one("unknown_calculator")
    assert "unknown_calculator" in str(exc_info.value)
    assert "Available:" in str(exc_info.value)

def test_calculate_success():
    registry = CalculatorRegistry()
    result = registry.calculate("cha2ds2_vasc", {
        "age": 70, "sex": "male",
        "congestive_heart_failure": False, "hypertension": True,
        "diabetes": False, "stroke_tia_thromboembolism": False,
        "vascular_disease": False,
    })
    assert result.score == 2.0
    assert result.score_type == "points"

def test_calculate_pah_risk_3strata_success():
    """Registry exposes the ESC/ERS three-strata PAH calculator end to end."""
    registry = CalculatorRegistry()
    result = registry.calculate("pah_risk_3strata", {
        "who_functional_class": 3,
        "six_minute_walk_distance_m": 380,
        "bnp_ng_l": 600,
    })
    assert result.score == 2.0
    assert result.score_type == "points"
    assert result.risk_level == "intermediate"


def test_calculate_pah_risk_4strata_success():
    """Registry exposes the COMPERA 2.0 four-strata PAH calculator end to end.

    WHO-FC III (3) + 6MWD 380 m (2) + NT-proBNP 800 ng/L (3) = 8 / 3 = 2.67,
    rounded to 3 = intermediate-high.
    """
    registry = CalculatorRegistry()
    result = registry.calculate("pah_risk_4strata", {
        "who_functional_class": 3,
        "six_minute_walk_distance_m": 380,
        "nt_probnp_ng_l": 800,
    })
    assert result.score == 3.0
    assert result.score_type == "points"
    assert result.risk_level == "intermediate_high"


def test_calculate_pah_risk_4strata_requires_all_three_variables():
    """The four-strata model refuses an incomplete variable set."""
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("pah_risk_4strata", {
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
        })
    assert "bnp_ng_l or nt_probnp_ng_l" in str(exc_info.value)


def test_calculate_smart2_hf_success():
    """Registry exposes the SMART2-HF calculator end to end.

    The worked example published in the SMART2-HF supplementary material: a
    60-year-old woman from the low-risk region, CAD and atrial fibrillation,
    BMI 30, SBP 150, CRP 5, eGFR 70, non-HDL 2.0, 2 years since diagnosis.
    Published 10-year incident-HF risk 17.001%, lifetime 69.5924%.
    """
    registry = CalculatorRegistry()
    result = registry.calculate("smart2_hf", {
        "age": 60, "sex": "female", "years_since_ascvd": 2,
        "cad": True, "cevd": False, "pad": False, "aaa": False,
        "atrial_fibrillation": True, "diabetes": False, "current_smoking": False,
        "systolic_bp": 150, "bmi": 30, "hscrp": 5, "egfr": 70, "non_hdl_c": 2.0,
        "region": "europe_low", "years": 10,
    })
    assert result.score == 17.0
    assert result.score_type == "percentage"
    assert result.lifetime_risk_pct == 69.59


def test_calculate_smart2_hf_requires_established_ascvd():
    """SMART2-HF is a secondary-prevention model; no vascular bed is refused."""
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("smart2_hf", {
            "age": 60, "sex": "female", "years_since_ascvd": 2,
            "cad": False, "cevd": False, "pad": False, "aaa": False,
            "atrial_fibrillation": False, "diabetes": False, "current_smoking": False,
            "systolic_bp": 130, "bmi": 27, "egfr": 80, "non_hdl_c": 3.0,
            "region": "europe_low",
        })
    assert "established ASCVD" in str(exc_info.value)


def test_calculate_score2_hf_success():
    """Registry exposes the SCORE2-HF calculator end to end.

    The default patient of the official Appendix S1 workbook: a 55-year-old man
    from the low-risk region, SBP 120, BMI 25, current smoker, no type 2
    diabetes, no antihypertensive medication, eGFR 90. The workbook's cached
    cells give 2.7133789347180803% at 10 years and 15.904201381912975% at 30.
    """
    registry = CalculatorRegistry()
    result = registry.calculate("score2_hf", {
        "age": 55, "sex": "male", "systolic_bp": 120, "bmi": 25,
        "current_smoking": True, "antihypertensive_medication": False,
        "egfr": 90, "diabetes": False, "region": "low",
    })
    assert result.score == 2.71
    assert result.score_type == "percentage"
    assert result.risk_30y_pct == 15.9
    assert result.risk_level == "Not available"
    assert result.imputed_fields == {}


def test_calculate_score2_hf_rejects_age_outside_official_range():
    """The official calculator's domain is 40-84; 85 is refused."""
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("score2_hf", {
            "age": 85, "sex": "male", "systolic_bp": 120, "bmi": 25,
            "current_smoking": False, "antihypertensive_medication": False,
            "egfr": 90, "diabetes": False, "region": "low",
        })
    assert "validation error" in str(exc_info.value).lower()


def test_calculate_life_preserved_success():
    """Registry exposes the LIFE-Preserved calculator end to end.

    The patient of the worked lifetable in the paper's Supplementary Methods:
    a 75-year-old woman with atrial fibrillation, prior HF hospitalization but
    none in the past 6 months, NYHA II, BMI 30, Hb 7.8 mmol/L, eGFR 55, heart
    rate 75, NT-proBNP 2120. Published 2-year risk 18.2%, lifetime 66.2%,
    HF hospitalization-free life expectancy 80.4 years.
    """
    registry = CalculatorRegistry()
    result = registry.calculate("life_preserved", {
        "age": 75, "sex": "female", "lvef": 58, "diabetes": False,
        "current_smoking": False, "hf_hospitalization": "prior", "copd": False,
        "atrial_fibrillation": True, "ischemic_heart_disease": False,
        "nyha_class": "ii", "ntprobnp": 2120, "bmi": 30, "heart_rate": 75,
        "hemoglobin_mmol_l": 7.8, "egfr": 55, "years": 2,
    })
    assert result.score == 18.19
    assert result.score_type == "percentage"
    assert result.lifetime_risk_pct == 66.2
    assert result.hf_hosp_free_life_expectancy_years == 80.4
    assert result.risk_level == "Not available"
    assert result.treatment_hazard_ratio is None


def test_calculate_life_preserved_rejects_reduced_ejection_fraction():
    """LIFE-Preserved was derived in HFpEF (LVEF >= 50%); HFrEF is refused."""
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("life_preserved", {
            "age": 70, "sex": "male", "lvef": 35, "diabetes": False,
            "current_smoking": False, "hf_hospitalization": "never", "copd": False,
            "atrial_fibrillation": False, "ischemic_heart_disease": False,
            "nyha_class": "ii", "ntprobnp": 1000, "bmi": 28, "heart_rate": 75,
            "hemoglobin_mmol_l": 8.0, "egfr": 60,
        })
    assert "LVEF >= 50%" in str(exc_info.value)


def test_calculate_not_found_raises_with_context():
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("nonexistent", {})
    assert "not found" in str(exc_info.value)
    assert "Available:" in str(exc_info.value)

def test_calculate_validation_error_wrapped():
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("cha2ds2_vasc", {"age": "bad"})
    assert "validation error" in str(exc_info.value).lower()
    assert "cha2ds2_vasc" in str(exc_info.value)

def test_has_calculator_known():
    registry = CalculatorRegistry()
    assert registry.has_calculator("smart") is True
    assert registry.has_calculator("unknown") is False
