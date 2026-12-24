"""Integration tests for the registry: discovery, description and error surface.

Design §11 puts the whole discovery surface in the registry: `describe_all` and
`describe_one` generate both schemas and the declared measure list, and
`calculate` returns the envelope. Three things are pinned here.

- **The description is generated, never hand-written.** `input_schema` comes from
  the calculator's input model, `output_schema` from the shared `RiskResult` type,
  and `measures`/`measure_keys` from its `MeasureSpec` declarations, so a
  description cannot drift from what the calculator actually emits.
- **There is no per-calculator unit.** The deleted `score_unit` described the one
  score the old three-field result carried; the envelope has `scores[]`, each
  measure carrying its own unit, and 8 of the 33 calculators declare measures in
  more than one unit. `geneva` is the witness case.
- **The error branches are distinguishable by type.** A `ValidationError` can only
  come from input validation, because `BaseCalculator` translates every failure of
  the assembly phase into `ResultContractError`. So "input validation error" is a
  statement about the caller and "result contract error" is a statement about a
  calculator module. The tests assert the type at the layer that raises it, per the
  plan's Review Focus 5 note.

The end-to-end `calculate` tests keep the inputs and expected numbers the
pre-envelope registry tests pinned; only the assertions change shape.
"""

import json
import warnings

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.cha2ds2_vasc import Cha2ds2VascCalculator
from cardioriskmcp.calculators.score2 import Score2Calculator
from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorDescription,
    CalculatorInput,
    Computation,
    MeasureSummary,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline, ResultContractError, RiskResult
from cardioriskmcp.core.errors import UnknownCalculatorError
from cardioriskmcp.core.registry import CalculatorRegistry
from tests.contract.samples import SAMPLE_INPUTS
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_no_band,
    assert_value,
    get_measure,
)

EXPECTED_CALCULATOR_IDS = {
    "dapt", "duke_treadmill", "cha2ds2_va", "cha2ds2_vasc",
    "euroscore_ii", "framingham_hard_chd", "geneva", "grace2", "has_bled",
    "hcm_risk_scd", "khorana", "life_hf", "life_preserved", "lmna_risk_vta",
    "lqts_diagnostic_score", "pah_risk_3strata", "pah_risk_4strata", "pesi", "pln_risk",
    "prevent_cvd_base10y", "qrisk3", "rcri", "reveal2", "reveal2_lite",
    "score2", "score2_diabetes", "score2_op", "score2_hf", "precise_dapt",
    "smart", "smart2", "smart2_hf", "spesi",
}

# One valid call per calculator, taken from `tests/contract/samples.py` so nothing
# here invents an input the rest of the suite does not already run.


@pytest.fixture(scope="module")
def registry() -> CalculatorRegistry:
    return CalculatorRegistry()


# ---------------------------------------------------------------------------
# A deliberately broken calculator, for the error surface
# ---------------------------------------------------------------------------

class _BrokenInput(CalculatorInput):
    age: int


_POINTS = MeasureSpec(
    key="points_total",
    label="Total points",
    unit="points",
    direction="higher_is_worse",
    horizon="not_time_indexed",
    outcome="death",
    precision=0,
    bands=BandLadder(bands=[Band(slug="low", at_least=None), Band(slug="high", at_least=2)]),
)


class HeadlinePointsAtNothingCalculator(BaseCalculator):
    """A calculator whose `headline` names a measure it never emits.

    `RiskResult` rejects it, which is the point: the failure happens after the
    input validated, so it is a defect in the calculator module. What the caller is
    *told* about it is what this file pins.
    """

    guideline = Guideline(episode="test-episode")
    measures = (_POINTS,)
    headline = "risk_percent"

    @property
    def name(self) -> str:
        return "broken_headline"

    @property
    def description(self) -> str:
        return "Deliberately broken calculator used by the error-surface tests."

    def get_input_model(self) -> type[_BrokenInput]:
        return _BrokenInput

    def _compute(self, p: _BrokenInput) -> Computation:
        return Computation(values={"points_total": 3})


class ExplodingCalculator(HeadlinePointsAtNothingCalculator):
    """A calculator that raises something that is not a contract failure."""

    @property
    def name(self) -> str:
        return "exploding"

    def _compute(self, p: _BrokenInput) -> Computation:
        raise ZeroDivisionError("the model divided by zero")


def _registry_of(*calculator_classes) -> CalculatorRegistry:
    """A registry holding exactly these calculators.

    `_load_calculators` is the seam `__init__` itself uses; there is no public
    register call, and the broken calculators must not be discovered from the
    package.
    """
    registry = CalculatorRegistry(auto_discover=False)
    registry._load_calculators(list(calculator_classes))
    return registry


# ---------------------------------------------------------------------------
# Discovery: describe_all
# ---------------------------------------------------------------------------

def test_describe_all_returns_expected_calculators(registry: CalculatorRegistry):
    descriptions = registry.describe_all()
    ids = {d.id for d in descriptions}
    assert ids == EXPECTED_CALCULATOR_IDS
    assert len(descriptions) == len(EXPECTED_CALCULATOR_IDS)


def test_describe_all_returns_sorted_descriptions(registry: CalculatorRegistry):
    descriptions = registry.describe_all()
    ids = [d.id for d in descriptions]
    assert ids == sorted(ids)


def test_every_description_is_generated_from_its_declarations(registry: CalculatorRegistry):
    """`measure_keys` is the projection of `measures`, and both come from the module."""
    for desc in registry.describe_all():
        assert desc.measure_keys == [measure.key for measure in desc.measures]
        assert desc.measure_keys, f"{desc.id} declares no measures"
        assert len(set(desc.measure_keys)) == len(desc.measure_keys)
        for measure in desc.measures:
            assert isinstance(measure, MeasureSummary)
            assert measure.key and measure.label
            assert measure.unit in ("percent", "points", "years", "ratio")
            assert measure.horizon
        assert "properties" in desc.input_schema
        assert desc.output_schema


def test_describe_one_matches_the_calculator_it_describes(registry: CalculatorRegistry):
    """The description is the calculator's own declarations, not a parallel list."""
    calc = Score2Calculator()
    desc = registry.describe_one("score2")
    assert desc.input_schema == calc.get_input_schema()
    assert desc.measure_keys == [spec.key for spec in calc.measures]
    assert [m.label for m in desc.measures] == [spec.label for spec in calc.measures]
    assert [(m.unit, m.horizon) for m in desc.measures] == [
        (spec.unit, spec.horizon) for spec in calc.measures
    ]


def test_describe_one_returns_both_schemas(registry: CalculatorRegistry):
    desc = registry.describe_one("score2")
    assert desc.measure_keys == ["cvd_risk_10y"]
    assert "properties" in desc.input_schema
    assert desc.output_schema == RiskResult.model_json_schema()
    assert desc.output_schema["title"] == "RiskResult"


def test_the_output_schema_is_the_shared_envelope_for_every_calculator(
    registry: CalculatorRegistry,
):
    """What varies per calculator is the declared measure list, not the envelope.

    This is why `_output_schema` is generated once instead of 33 times. Pydantic
    copies the dict into each description, so the comparison is by value.
    """
    schemas = {json.dumps(desc.output_schema, sort_keys=True) for desc in registry.describe_all()}
    assert schemas == {json.dumps(RiskResult.model_json_schema(), sort_keys=True)}


def test_the_advertised_output_schema_requires_the_ledger(registry: CalculatorRegistry):
    """The discovery surface promises the ledger before a caller asks for it.

    `variables` is required on the envelope (design §4.1), so it must sit in the
    schema's `required` list — an agent choosing a calculator from `describe_one`
    is told the same thing the call will deliver.
    """
    schema = registry.describe_one("score2").output_schema

    assert "variables" in schema["properties"]
    assert "variables" in schema["required"]
    assert schema["properties"]["variables"]["minItems"] == 1


def test_descriptions_carry_no_per_calculator_unit(registry: CalculatorRegistry):
    """`score_unit` is gone, and nothing replaced it at the calculator level.

    A single unit string would be false for the 8 calculators that declare measures
    in more than one unit, so the concept is deleted rather than re-derived.
    """
    assert set(CalculatorDescription.model_fields) == {
        "id",
        "description",
        "measures",
        "measure_keys",
        "input_schema",
        "output_schema",
    }
    for name in ("score_unit", "unit", "schema"):
        assert name not in CalculatorDescription.model_fields
    for desc in registry.describe_all():
        assert not hasattr(desc, "score_unit")
        assert not hasattr(desc, "unit")


def test_unit_lives_on_each_measure_and_calculators_can_mix_units(registry: CalculatorRegistry):
    """`geneva` scores in points and reports prevalence in percent in one envelope."""
    desc = registry.describe_one("geneva")
    units = {measure.key: measure.unit for measure in desc.measures}
    assert units["pe_points"] == "points"
    assert units["estimated_pe_prevalence_pct"] == "percent"
    assert len({measure.unit for measure in desc.measures}) == 2


def test_constructing_a_description_emits_no_user_warning():
    """The `schema` field name shadowed a `BaseModel` attribute and warned on import."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        CalculatorDescription(
            id="some_calculator",
            description="A description.",
            measures=[],
            measure_keys=[],
            input_schema={},
            output_schema={},
        )


def test_describe_one_unknown_raises_the_typed_error(registry: CalculatorRegistry):
    """The id is echoed and the known set is summarised, not dumped into prose.

    `core/errors.py` makes "whose fault" a type and a code, so a caller can branch
    without matching a sentence; the full list belongs to `list_calculators`.
    """
    with pytest.raises(UnknownCalculatorError) as exc_info:
        registry.describe_one("unknown_calculator")
    error = exc_info.value
    assert "unknown_calculator" in str(error)
    payload = error.as_payload()
    assert payload["ok"] is False
    assert payload["error"]["code"] == "unknown_calculator"
    assert payload["error"]["known_count"] == 33
    assert len(payload["error"]["known_sample"]) == 12


# ---------------------------------------------------------------------------
# calculate: the envelope comes back through the registry
# ---------------------------------------------------------------------------

def test_calculate_returns_the_envelope(registry: CalculatorRegistry):
    result = registry.calculate("cha2ds2_vasc", {
        "age": 70, "sex": "male",
        "congestive_heart_failure": False, "hypertension": True,
        "diabetes": False, "stroke_tia_thromboembolism": False,
        "vascular_disease": False,
    })
    assert isinstance(result, RiskResult)
    assert result.calculator_id == "cha2ds2_vasc"
    assert_value(result, "stroke_risk_points", 2.0)
    assert_headline(result, "stroke_risk_points")


def test_calculate_pah_risk_3strata_success(registry: CalculatorRegistry):
    """Registry exposes the ESC/ERS three-strata PAH calculator end to end."""
    result = registry.calculate("pah_risk_3strata", {
        "who_functional_class": 3,
        "six_minute_walk_distance_m": 380,
        "bnp_ng_l": 600,
    })
    assert_value(result, "mean_stratum_grade", 2.0)
    assert_band(result, "mean_stratum_grade", "intermediate", [1.5, 2.5])
    assert_headline(result, "mean_stratum_grade")


def test_calculate_pah_risk_4strata_success(registry: CalculatorRegistry):
    """The four-strata model bands the rounded integer mean on the integer grid.

    WHO-FC III (3) + 6MWD 380 m (2) + NT-proBNP 800 ng/L (3) = 8 / 3 = 2.67,
    rounded to 3 = intermediate_high.
    """
    result = registry.calculate("pah_risk_4strata", {
        "who_functional_class": 3,
        "six_minute_walk_distance_m": 380,
        "nt_probnp_ng_l": 800,
    })
    assert_value(result, "mean_stratum_grade", 3.0)
    assert_band(result, "mean_stratum_grade", "intermediate_high", [2.0, 3.0, 4.0])
    assert result.audit.mean_score == 2.67


def test_calculate_pah_risk_4strata_requires_all_three_variables(registry: CalculatorRegistry):
    """The four-strata model refuses an incomplete variable set."""
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("pah_risk_4strata", {
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
        })
    assert "bnp_ng_l or nt_probnp_ng_l" in str(exc_info.value)


def test_calculate_geneva_success(registry: CalculatorRegistry):
    """Registry exposes the revised Geneva rule end to end.

    70-year-old, HR 99, previous DVT, unilateral leg pain, calf tenderness with
    unilateral oedema: 1 + 5 + 3 + 3 + 4 = 16 original points - high clinical
    probability and PE-likely. The other scale's total and the two-level band are
    separate measures in the same envelope.
    """
    result = registry.calculate("geneva", {
        "age": 70, "heart_rate": 99, "previous_pe_or_dvt": True,
        "surgery_or_fracture_within_past_month": False, "haemoptysis": False,
        "active_cancer": False, "unilateral_lower_limb_pain": True,
        "pain_on_deep_venous_palpation": True, "unilateral_lower_limb_oedema": True,
    })
    assert_value(result, "pe_points", 16.0)
    assert_band(result, "pe_points", "high", [4.0, 11.0])
    assert_value(result, "pe_points_other_scale", 6.0)
    assert_band(result, "pe_points_two_level", "pe_likely", [6.0])
    assert result.audit.item_points["previous_pe_or_dvt"] == 3


def test_calculate_geneva_simplified_version(registry: CalculatorRegistry):
    """The same patient on the simplified scale: 6 points, still high."""
    result = registry.calculate("geneva", {
        "version": "simplified",
        "age": 70, "heart_rate": 99, "previous_pe_or_dvt": True,
        "surgery_or_fracture_within_past_month": False, "haemoptysis": False,
        "active_cancer": False, "unilateral_lower_limb_pain": True,
        "pain_on_deep_venous_palpation": True, "unilateral_lower_limb_oedema": True,
    })
    assert_value(result, "pe_points", 6.0)
    assert_band(result, "pe_points", "high", [2.0, 5.0])


def test_calculate_rcri_success(registry: CalculatorRegistry):
    """Registry exposes the RCRI end to end.

    Prior MI, prior stroke, insulin-treated diabetes, creatinine 2.3 mg/dL and
    an intraperitoneal operation: five criteria, so the guideline's >=3 row -
    15% (11.1-20.0) 30-day risk of MI, cardiac arrest or death. The old
    `risk_level == "Not available"` becomes an unbanded measure plus the standing
    warning the declaration obliges.
    """
    result = registry.calculate("rcri", {
        "history_of_ischaemic_heart_disease": True,
        "history_of_congestive_heart_failure": False,
        "history_of_cerebrovascular_disease": True,
        "insulin_treated_diabetes": True,
        "serum_creatinine_mg_dl": 2.3,
        "surgery_category": "intraperitoneal",
    })
    assert_value(result, "rcri_points", 5.0)
    assert_no_band(result, "rcri_points")
    assert_value(result, "mace_risk_30d", 15.0)
    assert result.audit.mace_risk_ci == "11.1-20.0"
    assert any(w.code == "no_published_risk_categories" for w in result.warnings)


def test_calculate_rcri_requires_a_creatinine(registry: CalculatorRegistry):
    """The renal criterion is one of six and cannot be skipped."""
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("rcri", {
            "history_of_ischaemic_heart_disease": True,
            "history_of_congestive_heart_failure": False,
            "history_of_cerebrovascular_disease": False,
            "insulin_treated_diabetes": False,
            "surgery_category": "other",
        })
    assert "serum_creatinine_mg_dl or serum_creatinine_umol_l" in str(exc_info.value)


def test_calculate_lqts_diagnostic_score_success(registry: CalculatorRegistry):
    """Registry exposes the modified long-QT diagnostic score end to end.

    A 24-year-old woman, QTc 495 ms, exertional syncope, T wave alternans, a
    daughter with definite LQTS and a brother who died suddenly at 27:
    3.5 + 2.0 + 1.0 + 1.0 + 0.5 = 8.0 - high probability, diagnosis supported.
    """
    result = registry.calculate("lqts_diagnostic_score", {
        "sex": "female", "qtc_ms": 495,
        "qtc_ge_480_in_fourth_minute_of_recovery": False,
        "torsade_de_pointes": False, "t_wave_alternans": True,
        "notched_t_wave_in_three_leads": False, "low_heart_rate_for_age": False,
        "syncope": "with_stress", "family_member_with_definite_lqts": True,
        "unexplained_scd_first_degree_under_30": True, "pathogenic_mutation": False,
    })
    assert_value(result, "lqts_diagnostic_points", 8.0)
    assert_band(result, "lqts_diagnostic_points", "high", [1.5, 3.5])
    assert result.audit.clinical_diagnosis_supported is True


def test_calculate_smart2_hf_success(registry: CalculatorRegistry):
    """Registry exposes the SMART2-HF calculator end to end.

    The worked example published in the SMART2-HF supplementary material: a
    60-year-old woman from the low-risk region, CAD and atrial fibrillation,
    BMI 30, SBP 150, CRP 5, eGFR 70, non-HDL 2.0, 2 years since diagnosis.
    Published 10-year incident-HF risk 17.001%, lifetime 69.5924%.
    """
    result = registry.calculate("smart2_hf", {
        "age": 60, "sex": "female", "years_since_ascvd": 2,
        "cad": True, "cevd": False, "pad": False, "aaa": False,
        "atrial_fibrillation": True, "diabetes": False, "current_smoking": False,
        "systolic_bp": 150, "bmi": 30, "hscrp": 5, "egfr": 70, "non_hdl_c": 2.0,
        "region": "europe_low", "years": 10,
    })
    assert_value(result, "hf_risk_10y", 17.0)
    assert_value(result, "hf_risk_lifetime", 69.59)
    assert_headline(result, "hf_risk_10y")


def test_calculate_smart2_hf_requires_established_ascvd(registry: CalculatorRegistry):
    """SMART2-HF is a secondary-prevention model; no vascular bed is refused."""
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("smart2_hf", {
            "age": 60, "sex": "female", "years_since_ascvd": 2,
            "cad": False, "cevd": False, "pad": False, "aaa": False,
            "atrial_fibrillation": False, "diabetes": False, "current_smoking": False,
            "systolic_bp": 130, "bmi": 27, "egfr": 80, "non_hdl_c": 3.0,
            "region": "europe_low",
        })
    assert "established ASCVD" in str(exc_info.value)


def test_calculate_score2_hf_success(registry: CalculatorRegistry):
    """Registry exposes the SCORE2-HF calculator end to end.

    The default patient of the official Appendix S1 workbook: a 55-year-old man
    from the low-risk region, SBP 120, BMI 25, current smoker, no type 2
    diabetes, no antihypertensive medication, eGFR 90. The workbook's cached
    cells give 2.7133789347180803% at 10 years and 15.904201381912975% at 30.
    """
    result = registry.calculate("score2_hf", {
        "age": 55, "sex": "male", "systolic_bp": 120, "bmi": 25,
        "current_smoking": True, "antihypertensive_medication": False,
        "egfr": 90, "diabetes": False, "region": "low",
    })
    assert_value(result, "hf_risk_10y", 2.71)
    assert_value(result, "hf_risk_30y", 15.9)
    assert_no_band(result, "hf_risk_10y")
    assert result.assumptions == []


def test_calculate_score2_hf_rejects_age_outside_official_range(registry: CalculatorRegistry):
    """The official calculator's domain is 40-84; 85 is refused."""
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("score2_hf", {
            "age": 85, "sex": "male", "systolic_bp": 120, "bmi": 25,
            "current_smoking": False, "antihypertensive_medication": False,
            "egfr": 90, "diabetes": False, "region": "low",
        })
    assert "validation error" in str(exc_info.value).lower()


def test_calculate_life_preserved_success(registry: CalculatorRegistry):
    """Registry exposes the LIFE-Preserved calculator end to end.

    The patient of the worked lifetable in the paper's Supplementary Methods:
    a 75-year-old woman with atrial fibrillation, prior HF hospitalization but
    none in the past 6 months, NYHA II, BMI 30, Hb 7.8 mmol/L, eGFR 55, heart
    rate 75, NT-proBNP 2120. Published 2-year risk 18.2%, lifetime 66.2%,
    HF hospitalization-free life expectancy 80.4 years.
    """
    result = registry.calculate("life_preserved", {
        "age": 75, "sex": "female", "lvef": 58, "diabetes": False,
        "current_smoking": False, "hf_hospitalization": "prior", "copd": False,
        "atrial_fibrillation": True, "ischemic_heart_disease": False,
        "nyha_class": "ii", "ntprobnp": 2120, "bmi": 30, "heart_rate": 75,
        "hemoglobin_mmol_l": 7.8, "egfr": 55, "years": 2,
    })
    assert_headline(result, "hf_hosp_or_cv_death_risk_2y")
    assert_value(result, "hf_hosp_or_cv_death_risk_2y", 18.19)
    assert_value(result, "hf_hosp_or_cv_death_risk_lifetime", 66.2)
    assert_value(result, "hf_hosp_free_life_expectancy", 80.4)
    assert get_measure(result, "hf_hosp_free_life_expectancy").unit == "years"


def test_calculate_life_preserved_rejects_reduced_ejection_fraction(
    registry: CalculatorRegistry,
):
    """LIFE-Preserved was derived in HFpEF (LVEF >= 50%); HFrEF is refused."""
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("life_preserved", {
            "age": 70, "sex": "male", "lvef": 35, "diabetes": False,
            "current_smoking": False, "hf_hospitalization": "never", "copd": False,
            "atrial_fibrillation": False, "ischemic_heart_disease": False,
            "nyha_class": "ii", "ntprobnp": 1000, "bmi": 28, "heart_rate": 75,
            "hemoglobin_mmol_l": 8.0, "egfr": 60,
        })
    assert "LVEF >= 50%" in str(exc_info.value)


def test_calculate_not_found_raises_the_typed_error(registry: CalculatorRegistry):
    with pytest.raises(UnknownCalculatorError) as exc_info:
        registry.calculate("nonexistent", {})
    assert "not found" in str(exc_info.value)
    assert exc_info.value.as_payload()["error"]["code"] == "unknown_calculator"


def test_has_calculator_known(registry: CalculatorRegistry):
    assert registry.has_calculator("smart") is True
    assert registry.has_calculator("unknown") is False


# ---------------------------------------------------------------------------
# The error surface: which layer raises what, and what the caller is told
# ---------------------------------------------------------------------------

def test_a_bad_input_is_a_validation_error_at_the_calculator_layer():
    """The type asserted at the layer it is raised at (plan Review Focus 5)."""
    with pytest.raises(ValidationError):
        Cha2ds2VascCalculator().calculate({"age": "bad"})


def test_a_bad_input_is_labelled_an_input_error_at_the_registry_layer():
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("cha2ds2_vasc", {"age": "bad"})
    message = str(exc_info.value)
    assert "Input validation error" in message
    assert "cha2ds2_vasc" in message


def test_an_unknown_selector_is_an_input_error_not_a_contract_error():
    """`grace2.outcome` is an enum now, so a bad selector fails validation.

    The registry must call this what it is: the caller named an outcome that does
    not exist. Under the old `outcome: str` this was a `KeyError` in the calculator
    and the registry reported an opaque "Unexpected error".
    """
    registry = CalculatorRegistry()
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("grace2", {
            "age": 65, "heart_rate": 75, "systolic_bp": 120, "creatinine": 1.2,
            "killip_class": 1, "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True, "st_segment_deviation": False,
            "outcome": "five_year_death",
        })
    message = str(exc_info.value)
    assert "Input validation error" in message
    assert "result contract error" not in message.lower()


def test_a_broken_assembly_is_a_contract_error_at_the_calculator_layer():
    with pytest.raises(ResultContractError) as exc_info:
        HeadlinePointsAtNothingCalculator().calculate({"age": 50})
    assert "risk_percent" in str(exc_info.value)
    # The pydantic cause is preserved, so the failing field is still readable.
    assert isinstance(exc_info.value.__cause__, ValidationError)


def test_a_contract_error_is_still_a_valueerror():
    """Callers that only ever caught `ValueError` keep catching these."""
    assert issubclass(ResultContractError, ValueError)


def test_a_broken_assembly_is_labelled_a_contract_error_at_the_registry_layer():
    """The label follows the phase, not the exception's class name.

    Before the split, an envelope failure reached the registry as a
    `ValidationError` and was reported as an "Input validation error" — a lie about
    a caller who did nothing wrong.
    """
    registry = _registry_of(HeadlinePointsAtNothingCalculator)
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("broken_headline", {"age": 50})
    message = str(exc_info.value)
    assert "Result contract error" in message
    assert "broken_headline" in message
    assert "input validation" not in message.lower()


def test_an_unexpected_error_still_falls_to_the_generic_branch():
    registry = _registry_of(ExplodingCalculator)
    with pytest.raises(ValueError) as exc_info:
        registry.calculate("exploding", {"age": 50})
    message = str(exc_info.value)
    assert "Unexpected error" in message
    assert "divided by zero" in message


def test_a_measure_key_mismatch_is_a_contract_error():
    """The base's own checks raise `ResultContractError`, not a bare `ValueError`.

    A `_compute` that drops a declared measure is a defect in the calculator, so it
    must be labelled as one rather than landing in "Unexpected error".
    """
    class MissingValueCalculator(HeadlinePointsAtNothingCalculator):
        @property
        def name(self) -> str:
            return "missing_value"

        def _compute(self, p: _BrokenInput) -> Computation:
            return Computation(values={})

    with pytest.raises(ResultContractError) as exc_info:
        MissingValueCalculator().calculate({"age": 50})
    assert "points_total" in str(exc_info.value)


def test_describe_and_calculate_agree_on_the_measure_keys(registry: CalculatorRegistry):
    """The discovery surface promises what the call delivers, for all 33.

    The first sample input per calculator comes from `tests/contract/samples.py`, so
    this checks the declared keys against calls the suite already makes rather than
    against inputs invented here. It is the default-horizon, no-proposal case: the
    three calculators that key measure names on the selected horizon
    (`life_hf`, `life_preserved`, `smart2_hf`) rename those keys for other calls,
    which is why the static list is a representative promise, not an exhaustive one.
    """
    for calc_id, samples in sorted(SAMPLE_INPUTS.items()):
        declared = set(registry.describe_one(calc_id).measure_keys)
        emitted = {measure.key for measure in registry.calculate(calc_id, samples[0]).scores}
        assert emitted == declared, (
            f"{calc_id}: declared {sorted(declared ^ emitted)} differ from emitted"
        )
