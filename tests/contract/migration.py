"""The migration guard (plan: Global Constraints).

`MIGRATED_IDS` is the list of calculator ids whose module has been rewritten to the
envelope contract. `tests/test_contract_envelope.py` parametrizes the design §17.2
invariants over it, so the contract suite covers exactly the calculators that can
pass it while the rest of the suite is red. Each migration task appends its id
here and its sample inputs below; Task 30 deletes this file and re-parametrizes the
contract suite over the full registry.

`SAMPLE_INPUTS` is the harness's only source of calls. The rules are:

- the first sample for a calculator must be an input its existing golden tests
  already pin, so the contract suite exercises values already under test rather
  than new ones;
- a calculator able to produce a null measure value (`score2_hf`, `life_hf`,
  `life_preserved`) must contribute a second sample that triggers it, so the null
  path is covered by the contract suite and not only by that calculator's own file.

Every invariant runs over every sample.

`load_calculator` and `preload_migrated` are the path-loading device, and they live
here rather than in the harness module because `tests/conftest.py` has to call them
before pytest imports any test module. Task 30 Step 1 deletes them along with that
call.
"""

import importlib.util
import inspect
import sys
from pathlib import Path
from typing import Any

import cardioriskmcp

from cardioriskmcp.core.base import BaseCalculator

MIGRATED_IDS: list[str] = [
    "score2",
    "geneva",
    "grace2",
    "prevent_cvd_base10y",
    "life_hf",
    "score2_hf",
    "smart2_hf",
    "life_preserved",
    "pah_risk_3strata",
    "pah_risk_4strata",
    "rcri",
    "lqts_diagnostic_score",
    "khorana",
    "smart2",
    "cha2ds2_va",
    "cha2ds2_vasc",
    "dapt",
    "precise_dapt",
    "has_bled",
    "spesi",
    "euroscore_ii",
    "framingham_hard_chd",
    "qrisk3",
    "hcm_risk_scd",
    "lmna_risk_vta",
    "pln_risk",
    "score2_op",
    "score2_diabetes",
    "pesi",
    "duke_treadmill",
    "reveal2",
    "reveal2_lite",
    "smart",
]


# ── The path-loading device (MIGRATION-ONLY; Task 30 Step 1 deletes it) ──────

# Filled by `preload_migrated()` alone — never by `load_calculator` — so the
# contract suite can assert the device ran at conftest time and not merely that
# the modules ended up importable.
PRELOADED_IDS: set[str] = set()


def load_calculator(calc_id: str) -> BaseCalculator:
    """Instantiate the calculator class declared by `cardioriskmcp/calculators/<id>.py`.

    MIGRATION-ONLY DEVICE: `tests/conftest.py` calls `preload_migrated()`, which
    uses this, and Task 30 Step 1 deletes both in favour of registry discovery.

    The module is loaded by path, never by `importlib.import_module`: importing
    `cardioriskmcp.calculators.<id>` executes the package `__init__`, which re-exports
    all 33 calculators, and until Task 30 the unmigrated ones still name the deleted
    `CalculatorResult`. That would make any test module importing a migrated
    calculator an ImportError as soon as `MIGRATED_IDS` gains its first entry. Path
    loading bypasses the package `__init__` for the duration of the migration, which
    is what lets the suite cover one migrated calculator while the rest of the corpus
    is red.

    Known failure mode: a module loaded by path cannot use a relative import, because
    it has no resolved parent package. All 33 calculator modules import from
    `cardioriskmcp.core.*` absolutely (plan Global Constraints), so this is safe today;
    if a calculator ever switches to a relative import, the failure surfaces here as an
    `ImportError: attempted relative import with no known parent package`, and the fix
    is the absolute import, not this helper.
    """
    module_name = f"cardioriskmcp.calculators.{calc_id}"
    module = sys.modules.get(module_name)
    if module is None:
        path = Path(cardioriskmcp.__file__).parent / "calculators" / f"{calc_id}.py"
        if not path.exists():
            raise LookupError(f"no calculator module at {path}")
        spec = importlib.util.spec_from_file_location(module_name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
    for _, member in inspect.getmembers(module, inspect.isclass):
        if member.__module__ != module.__name__:
            continue
        if member is BaseCalculator or not issubclass(member, BaseCalculator):
            continue
        if inspect.isabstract(member):
            continue
        return member()
    raise LookupError(f"no concrete BaseCalculator subclass in cardioriskmcp.calculators.{calc_id}")


def preload_migrated() -> None:
    """Path-load every migrated calculator before pytest imports a test module.

    MIGRATION-ONLY DEVICE. `tests/conftest.py` calls it; Task 30 Step 1 deletes both.

    Why it has to run at conftest time: pytest collects test modules in alphabetical
    order, and a test module that imports its calculator directly
    (`from cardioriskmcp.calculators.cha2ds2_va import ...`) would otherwise run the
    package `__init__` and die on the first unmigrated sibling. Registering the
    submodule in `sys.modules` first is what makes that import short-circuit. Twelve
    migrations never exposed this because their test files sort after
    `test_contract_envelope.py`, whose harness happened to load them; `cha2ds2_va`
    and `cha2ds2_vasc` sort before it, and without this preload their test files stay
    collection errors after migration — which does not just leave two red files, it
    silently stops the plan's central gate ("the error count drops by exactly one")
    from being measurable.
    """
    for calc_id in MIGRATED_IDS:
        load_calculator(calc_id)
        PRELOADED_IDS.add(calc_id)


SAMPLE_INPUTS: dict[str, list[dict[str, Any]]] = {
    "score2": [
        # The input `test_reference_example_manual_calculation` pins against a
        # hand-run copy of the model (8.11%, `high`).
        {
            "age": 50,
            "sex": "male",
            "smoking": True,
            "sbp": 140,
            "total_cholesterol": 6.3,
            "hdl_cholesterol": 1.4,
            "region": "moderate",
        },
        # The other `ByInput(field="age")` bucket: 3.49% is `high` on the
        # under-50 ladder [2.5, 7.5] and would be `low_to_moderate` on the
        # 50-69 ladder, so this sample exercises the second ladder through the
        # invariants rather than only through the boundary test. `score2` cannot
        # produce a null measure value, so no null-triggering sample is required.
        {
            "age": 49,
            "sex": "male",
            "smoking": False,
            "sbp": 130,
            "total_cholesterol": 5.5,
            "hdl_cholesterol": 1.3,
            "region": "moderate",
        },
    ],
    "geneva": [
        # The input `tests/test_geneva.py::TestPublishedWorkedExample::test_original`
        # pins by hand against Table 5: 1 + 5 + 3 + 3 + 4 = 16 original, 6
        # simplified, high / PE-likely on both scales. `version` is omitted, so
        # this sample also exercises the `defaulted_selector` record.
        {
            "age": 70,
            "heart_rate": 99,
            "previous_pe_or_dvt": True,
            "surgery_or_fracture_within_past_month": False,
            "haemoptysis": False,
            "active_cancer": False,
            "unilateral_lower_limb_pain": True,
            "pain_on_deep_venous_palpation": True,
            "unilateral_lower_limb_oedema": True,
        },
        # The other `ByInput(field="version")` bucket: the same patient scores 6
        # simplified, banded on [2, 5], and `pe_points_other_scale` carries the
        # original 16 against [4, 11]. `geneva` cannot produce a null measure
        # value — every reachable total falls in a published category — so no
        # null-triggering sample is required.
        {
            "version": "simplified",
            "age": 70,
            "heart_rate": 99,
            "previous_pe_or_dvt": True,
            "surgery_or_fracture_within_past_month": False,
            "haemoptysis": False,
            "active_cancer": False,
            "unilateral_lower_limb_pain": True,
            "pain_on_deep_venous_palpation": True,
            "unilateral_lower_limb_oedema": True,
        },
    ],
    "grace2": [
        # The long-form 65-year-old every pre-migration `test_typical_patient`
        # pinned: 1.43 / 5.27 / 4.96 / 14.21 / 8.84. `outcome` is omitted, so this
        # sample exercises the `defaulted_selector` record, the two published
        # ladders and the three `NoBandsPublished` keys that share one reason
        # (design §6.6 emits a single warning naming all three).
        {
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "creatinine": 1.2,
            "killip_class": 1,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
        },
        # The substituted form (no creatinine, no Killip class) with an explicit
        # selector, so the second calculation mode and a non-default headline are
        # both covered: 3.48 / 7.91 / 7.99 / 20.79 / 12.95, headline
        # `death_risk_in_hospital`.
        {
            "age": 65,
            "heart_rate": 75,
            "systolic_bp": 120,
            "cardiac_arrest": False,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": False,
            "renal_failure": False,
            "diuretic_usage": True,
            "outcome": "in_hospital_death",
        },
        # The Killip-4 elderly patient `test_elderly_high_risk` pinned, whose
        # 6-month risk passes the `>90 -> 92` cap (design §19.1), so the contract
        # suite sees the `result_clamped` record. `grace2` cannot produce a null
        # measure value — all five models run on every call — so no null-triggering
        # sample is required.
        {
            "age": 85,
            "heart_rate": 120,
            "systolic_bp": 80,
            "creatinine": 3.0,
            "killip_class": 4,
            "cardiac_arrest": True,
            "elevated_cardiac_enzymes": True,
            "st_segment_deviation": True,
            "outcome": "six_month_death",
        },
    ],
    "prevent_cvd_base10y": [
        # The `_BASE_INPUT` patient every pre-migration test shared, with both
        # optional selectors omitted: 14.7 / 9.2 / 8.1 / 4.4 / 5.4 for total CVD,
        # ASCVD, heart failure, CHD and stroke. It exercises the two §9.3 records
        # (`unit_interpreted` for the defaulted `chol_unit`, `defaulted_selector`
        # for the defaulted `outcome`), the default headline, and the single
        # standing warning naming the four unbanded keys.
        {
            "age": 50,
            "sex": "female",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
        },
        # `test_female_intermediate_risk_scenario`'s input: the one outcome with
        # published categories, so the contract suite sees a resolved band triple
        # (9.2 on [3.0, 5.0, 10.0]) next to four unbanded measures, and a
        # selector-supplied headline with no `defaulted_selector` record.
        {
            "age": 50,
            "sex": "female",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 200,
            "hdl_c": 45,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
            "outcome": "ascvd",
        },
        # `test_mmol_l_cholesterol_unit`'s input: the same patient stated in
        # mmol/L, so the second cholesterol scale and a supplied `chol_unit` (no
        # `unit_interpreted` record) are both covered. `prevent_cvd_base10y`
        # cannot produce a null measure value - all five equations run on every
        # call and the input model bounds every predictor - so no null-triggering
        # sample is required.
        {
            "age": 50,
            "sex": "female",
            "sbp": 160,
            "bp_tx": True,
            "total_c": 5.17,
            "hdl_c": 1.16,
            "statin": False,
            "dm": True,
            "smoking": False,
            "egfr": 90,
            "bmi": 35,
            "chol_unit": "mmol/l",
        },
    ],
    "score2_hf": [
        # The official Appendix S1 workbook's default patient, the input
        # `tests/test_score2_hf.py::TestOfficialExcelParity::
        # test_calculator_end_to_end_matches_workbook` and `TestExpectedValues`
        # E1 pin to 2.71% / 15.90%. Both measures are `NoBandsPublished` with one
        # shared reason, so the base emits a single §6.6 warning naming both keys.
        {
            "age": 55, "sex": "male", "systolic_bp": 120, "bmi": 25,
            "current_smoking": True, "antihypertensive_medication": False,
            "egfr": 90, "diabetes": False, "region": "low",
        },
        # The null-triggering sample (migration-guard rule for `score2_hf`):
        # E6, age 62, which `test_expected_values` pins with `expected_30y=None`.
        # `hf_risk_30y` is null with its declared reason while the 10-year
        # headline stays numeric, so a null headline stays unreachable.
        {
            "age": 62, "sex": "male", "systolic_bp": 125, "bmi": 27,
            "current_smoking": False, "antihypertensive_medication": True,
            "egfr": 88, "diabetes": False, "region": "low",
        },
        # The T2DM imputation case `test_imputation_warning_names_the_values`
        # pins: diabetic with neither T2DM-only predictor supplied, so the
        # contract suite sees the two `imputed_input` Assumption records and the
        # matching coded warning.
        {
            "age": 55, "sex": "male", "systolic_bp": 120, "bmi": 25,
            "current_smoking": True, "antihypertensive_medication": False,
            "egfr": 90, "diabetes": True, "region": "low",
        },
        # `test_ignored_details_warning_for_non_diabetic`'s input: HbA1c supplied
        # for a non-diabetic, so the `predictor_ignored` warning is covered by the
        # invariants as well as by this calculator's own file.
        {
            "age": 55, "sex": "male", "systolic_bp": 120, "bmi": 25,
            "current_smoking": True, "antihypertensive_medication": False,
            "egfr": 90, "diabetes": False, "hba1c": 60.0, "region": "low",
        },
    ],
    "life_hf": [
        # Figure S13 exemplar patient B at the pinned 2-year horizon, the input
        # `tests/test_life_hf.py::TestFigureS13Exemplars` pins to published
        # goldens (36.5% composite 2-year risk, 68.8% at 5 years, median
        # event-free age 75.0). Exercises the 29-measure default set, the single
        # standing warning naming 22 unbanded keys, and the NOT_APPLICABLE
        # survival / hazard-ratio family.
        {
            "age": 72, "sex": "male", "nyha_class": "iii",
            "prior_hf_hospitalization": True, "diabetes": False,
            "extracardiac_vascular_disease": False, "lvef": 30,
            "systolic_bp": 120, "ntprobnp": 3500, "egfr": 60,
            "region": "western_europe", "years": 2,
        },
        # The null-triggering sample (migration-guard rule for `life_hf`): an
        # elderly patient whose 10-year horizons run past the lifetable's age-95
        # ceiling, so `hf_hosp_or_death_risk_10y` and `all_cause_death_risk_10y`
        # are null with their declared reason while the selected 2-year horizon
        # stays inside the table.
        {
            "age": 90, "sex": "male", "nyha_class": "iii",
            "prior_hf_hospitalization": True, "diabetes": False,
            "extracardiac_vascular_disease": False, "lvef": 30,
            "systolic_bp": 120, "ntprobnp": 3500, "egfr": 60,
            "region": "western_europe", "years": 2,
        },
        # Patient B with the quadruple-therapy proposal the exemplar tests pin:
        # the 31-member `_on_proposed_regimen` family joins the response (60
        # measures, one standing warning naming 44 unbanded keys), plus the
        # `counterfactual_method` warnings and the two benefit measures.
        {
            "age": 72, "sex": "male", "nyha_class": "iii",
            "prior_hf_hospitalization": True, "diabetes": False,
            "extracardiac_vascular_disease": False, "lvef": 30,
            "systolic_bp": 120, "ntprobnp": 3500, "egfr": 60,
            "region": "western_europe", "years": 2,
            "proposed_raas_therapy": "arni",
            "proposed_add_on_therapies": ["mra", "sglt2_inhibitor"],
        },
    ],
    "smart2_hf": [
        # The published worked example the Supplementary Methods print a whole
        # lifetable for, the input
        # `tests/test_smart2_hf.py::TestPublishedLifetable::test_calculator_end_to_end_for_the_published_patient`
        # pins to 17.0 / 69.59 / 5.2 / 76.4 at the default 10-year horizon. It
        # exercises the `defaulted_selector` record for `years`, the two
        # `NoBandsPublished` keys sharing one reason (one §6.6 warning naming
        # both), and the two `NOT_APPLICABLE` keys named nowhere.
        {
            "age": 60, "sex": "female", "years_since_ascvd": 2, "cad": True,
            "cevd": False, "pad": False, "aaa": False,
            "atrial_fibrillation": True, "diabetes": False,
            "current_smoking": False, "systolic_bp": 150, "bmi": 30,
            "hscrp": 5, "egfr": 70, "non_hdl_c": 2.0, "region": "europe_low",
        },
        # The same patient at `years=1`, pinned to 1.05 by the same test: a
        # supplied selector (no `defaulted_selector` record) and the other shape
        # of the horizon-keyed pair, `hf_risk_1y` + `competing_non_hf_death_1y`.
        {
            "age": 60, "sex": "female", "years_since_ascvd": 2, "cad": True,
            "cevd": False, "pad": False, "aaa": False,
            "atrial_fibrillation": True, "diabetes": False,
            "current_smoking": False, "systolic_bp": 150, "bmi": 30,
            "hscrp": 5, "egfr": 70, "non_hdl_c": 2.0, "region": "europe_low",
            "years": 1,
        },
        # The `EXTREME` profile `test_extreme_risk_saturates_across_horizons`
        # pins to 76.43 at every horizon, so the contract suite sees the
        # `lifetable_interval_clamped` warning and a saturated additive
        # event-free survival.
        {
            "age": 80, "sex": "female", "years_since_ascvd": 15, "cad": True,
            "cevd": True, "pad": True, "aaa": True,
            "atrial_fibrillation": True, "diabetes": True,
            "current_smoking": True, "systolic_bp": 180, "bmi": 35,
            "hscrp": 20, "egfr": 45, "non_hdl_c": 5, "region": "europe_high",
            "years": 1,
        },
        # `test_censored_life_expectancy_warns`'s patient: the median
        # event-free age never crosses 50% inside Table S7, so
        # `hf_free_life_expectancy` is the ceiling 90.0 with a
        # `median_age_censored` warning, next to the `extrapolated_predictor`
        # warning for age above 80. `smart2_hf` cannot produce a null measure
        # value — the `age + years <= 90` guard keeps the selected horizon
        # inside Table S7 and the lifetime run always ends at 90 — so no
        # null-triggering sample is required.
        {
            "age": 85, "sex": "male", "years_since_ascvd": 1, "cad": True,
            "cevd": False, "pad": False, "aaa": False,
            "atrial_fibrillation": False, "diabetes": False,
            "current_smoking": False, "systolic_bp": 120, "bmi": 25,
            "hscrp": 2, "egfr": 80, "non_hdl_c": 2.5,
            "region": "europe_moderate", "years": 5,
        },
        # The published patient with `hscrp` omitted, the case
        # `test_imputed_crp_warns_and_records` pins: the CRP default is both an
        # `imputed_input` Assumption and a coded warning.
        {
            "age": 60, "sex": "female", "years_since_ascvd": 2, "cad": True,
            "cevd": False, "pad": False, "aaa": False,
            "atrial_fibrillation": True, "diabetes": False,
            "current_smoking": False, "systolic_bp": 150, "bmi": 30,
            "egfr": 70, "non_hdl_c": 2.0, "region": "europe_low",
        },
    ],
    "life_preserved": [
        # The Supplementary Methods worked lifetable patient, the input
        # `tests/test_life_preserved.py::TestPublishedLifetable::
        # test_calculator_end_to_end_for_the_published_patient` pins to 18.19 /
        # 56.8 / 66.2 / 4.26 / 80.4. Exercises the 14-measure default set, the
        # single standing warning naming the 11 unbanded risk keys, the three
        # NOT_APPLICABLE keys named nowhere, and `treatment_hazard_ratio` at its
        # untreated 1.0.
        {
            "age": 75, "sex": "female", "lvef": 60, "diabetes": False,
            "current_smoking": False, "hf_hospitalization": "prior",
            "copd": False, "atrial_fibrillation": True,
            "ischemic_heart_disease": False, "nyha_class": "ii",
            "ntprobnp": 2120, "bmi": 30, "heart_rate": 75,
            "hemoglobin_mmol_l": 7.8, "egfr": 55, "years": 2,
        },
        # The null-triggering sample (migration-guard rule for `life_preserved`):
        # Figure 3's woman at age 81, which
        # `test_risk_10y_measure_is_null_above_age_80` pins with a null
        # `hf_hosp_or_cv_death_risk_10y` while the selected 2-year headline stays
        # numeric, plus the `value_not_available` warning.
        {
            "age": 81, "sex": "female", "lvef": 60, "diabetes": False,
            "current_smoking": False, "hf_hospitalization": "prior",
            "copd": False, "atrial_fibrillation": True,
            "ischemic_heart_disease": False, "nyha_class": "iii",
            "ntprobnp": 2120, "bmi": 26, "heart_rate": 75,
            "hemoglobin_mmol_l": 7.8, "egfr": 35, "years": 2,
        },
        # Figure 3's woman on an SGLT2 inhibitor at the 10-year horizon, the case
        # `test_woman_on_sglt2i_ten_year_risk` pins to 56.18 / 62.4 / HR 0.81: a
        # supplied selector (no `defaulted_selector` record), the `years=10`
        # shape of the horizon-keyed pair, and the `regimen_adjustment_applied`
        # and `counterfactual_method` warnings.
        {
            "age": 75, "sex": "female", "lvef": 60, "diabetes": False,
            "current_smoking": False, "hf_hospitalization": "prior",
            "copd": False, "atrial_fibrillation": True,
            "ischemic_heart_disease": False, "nyha_class": "iii",
            "ntprobnp": 2120, "bmi": 26, "heart_rate": 75,
            "hemoglobin_mmol_l": 7.8, "egfr": 35, "years": 10,
            "therapies": ["sglt2_inhibitor"],
        },
    ],
    "pah_risk_3strata": [
        # The minimum viable input set every pre-migration test shared, pinned by
        # `tests/test_pah_risk_3strata.py::TestAggregationAndBands::
        # test_three_key_variables_all_intermediate` and by the first
        # `TestReferenceParity` case: 6 points over 3 variables, mean 2.0,
        # `intermediate`, Table 16 range "5-20". `estimated_1y_mortality_pct` is
        # null on every call, so this sample covers the null path.
        {
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 600.0,
        },
        # All 10 Table 16 variables graded, the case `test_all_ten_variables_graded`
        # pins to 19 points / mean 1.9 / `intermediate`. It exercises the four
        # composite rows (CPET, echocardiography, cMRI, haemodynamics) with their
        # sub-criteria in agreement, so the response carries no warnings at all
        # next to a fully graded mean.
        {
            "signs_of_right_hf_grade": "intermediate",
            "progression_of_symptoms_grade": "intermediate",
            "syncope_grade": "low",
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 320,
            "peak_vo2_ml_kg_min": 12,
            "ve_vco2_slope": 40,
            "nt_probnp_ng_l": 800,
            "echo_ra_area_cm2": 22,
            "echo_tapse_over_spap_mm_mmhg": 0.25,
            "echo_pericardial_effusion": "minimal",
            "cmri_rvef_pct": 45,
            "cmri_svi_ml_m2": 33,
            "cmri_rvesvi_ml_m2": 48,
            "rap_mmhg": 10,
            "cardiac_index_l_min_m2": 2.2,
            "cath_svi_ml_m2": 34,
            "svo2_pct": 63,
        },
        # The `high` rung, pinned by `test_all_high_three_variables`: 9 points over
        # 3 variables, mean 3.0, range ">20", and no SPAHR sub-stratum.
        {
            "who_functional_class": 4,
            "six_minute_walk_distance_m": 100,
            "bnp_ng_l": 1200,
        },
    ],
    "pah_risk_4strata": [
        # The first row of the reachable-means table every pre-migration test pins
        # (`TestAggregationAndBands::test_reachable_means`, grades 3/2/3): total 8,
        # unrounded mean 2.67, rounded stratum 3, `intermediate_high`, Table 18
        # range "9-19". `estimated_1y_mortality_pct` is null on every call, so this
        # sample covers the null path too.
        {
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 400.0,
        },
        # The ceiling-rule discriminating case `test_ceiling_rule_would_disagree`:
        # grades 3/2/2, total 7, mean 2.33 -> stratum 2 -> `intermediate_low`,
        # range "2-7". That stratum's published mortality range overlaps low's
        # 0-3, so the contract suite sees the `guideline_gap` disclosure.
        {
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 440,
            "bnp_ng_l": 50.0,
        },
        # The NT-proBNP boundary case `test_near_data_derived_cutoff_warns` pins:
        # 630 ng/L sits within one 50 ng/L step of the COMPERA-derived 650 ng/L
        # cut-off, so the `cut_off_provenance` warning is covered by the invariants
        # as well as by this calculator's own file.
        {
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "nt_probnp_ng_l": 630.0,
        },
        # The `high` rung, pinned by `test_all_high`: grades 4/4/4, total 12, mean
        # 4.00, stratum 4, range ">20" - the open-ended range whose lack of a point
        # estimate is what the null mortality measure states.
        {
            "who_functional_class": 4,
            "six_minute_walk_distance_m": 120,
            "bnp_ng_l": 1200,
        },
    ],
    "rcri": [
        # The no-criteria baseline every pre-migration test pinned (`BASELINE`),
        # which `TestRiskEstimates::test_risk_per_score` pins to score 0 and the
        # Sec 4.1.1 prose's 4.0% with no confidence interval. It exercises the
        # shared `NoBandsPublished` reason (one §6.6 warning naming both keys),
        # the `guideline_gap` pair for the missing score-0 row and the narrow
        # surgery list, and a null `audit.mace_risk_ci`.
        {
            "history_of_ischaemic_heart_disease": False,
            "history_of_congestive_heart_failure": False,
            "history_of_cerebrovascular_disease": False,
            "insulin_treated_diabetes": False,
            "serum_creatinine_mg_dl": 0.9,
            "surgery_category": "other",
        },
        # The hand-checked Table 6 case `TestPublishedWorkedExample` pins: five
        # criteria, score 5, 15.0% with CI "11.1-20.0", and no surgery or
        # boundary caveat, so the contract suite also sees a response whose only
        # warning is the standing one.
        {
            "history_of_ischaemic_heart_disease": True,
            "history_of_congestive_heart_failure": False,
            "history_of_cerebrovascular_disease": True,
            "insulin_treated_diabetes": True,
            "serum_creatinine_mg_dl": 2.3,
            "surgery_category": "intraperitoneal",
        },
        # `TestCreatinineThreshold::test_mg_dl_threshold_is_inclusive`'s 2.0 case:
        # the point is awarded on the ESC ">=2 mg/dL" reading, so the
        # `boundary_inclusiveness_disagrees` warning is covered by the invariants
        # as well as by this calculator's own file. `rcri` cannot produce a null
        # measure value - every score 0-6 has a published rate and all six
        # criteria are required - so no null-triggering sample is required.
        {
            "history_of_ischaemic_heart_disease": False,
            "history_of_congestive_heart_failure": False,
            "history_of_cerebrovascular_disease": False,
            "insulin_treated_diabetes": False,
            "serum_creatinine_mg_dl": 2.0,
            "surgery_category": "intrathoracic",
        },
    ],
    "khorana": [
        # The score-2 patient `tests/test_khorana.py::TestKhoranaScoring::
        # test_score_2_stomach_cancer_only` pins: stomach cancer alone, 2 points,
        # `intermediate` on [1.0, 3.0] with the `at_least=2` apixaban action
        # crossed (design §7). It also covers the null `estimated_vte_risk_2.5m`
        # measure, which is null on every call, and its audit range "1.8-2.0".
        {
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        },
        # The zero-point patient `test_score_0_other_cancer_no_factors` pins: the
        # open `low` rung, an empty (not null) `actions` list because the value
        # has crossed no threshold, and audit range "0.3-0.8".
        {
            "cancer_type": "other",
            "platelet_count_x10e9_per_l": 200,
            "hemoglobin_g_dl": 13,
            "leukocyte_count_x10e9_per_l": 7,
            "bmi_kg_m2": 22,
            "receiving_erythropoiesis_stimulating_agent": False,
        },
        # The maximum `test_score_6_max` pins: 6 points, `high`, action crossed,
        # audit range "6.7-7.1". `khorana` cannot produce a null *points* value -
        # every field is required and the total is a sum of five items - but its
        # rate measure is null on every call, so the null path is covered here.
        {
            "cancer_type": "stomach",
            "platelet_count_x10e9_per_l": 400,
            "hemoglobin_g_dl": 9,
            "leukocyte_count_x10e9_per_l": 12,
            "bmi_kg_m2": 38,
            "receiving_erythropoiesis_stimulating_agent": False,
        },
    ],
    "lqts_diagnostic_score": [
        # The all-negative `BASELINE` patient every pre-migration test pinned
        # (`tests/test_lqts_diagnostic_score.py::TestProbabilityBands::
        # test_low_and_boundary_values[{}-low]` and `TestWarnings::
        # test_clean_patient_has_only_the_bazett_warning`): total 0.0, `low`, and
        # the only warning is the Bazett measurement-convention note. `lqts` is
        # the corpus's only 1 dp points measure, so this sample also puts the
        # 0.1-grid boundary probes on the ladder floors 1.5 and 3.5.
        {
            "sex": "male",
            "qtc_ms": 430.0,
            "qtc_ge_480_in_fourth_minute_of_recovery": False,
            "torsade_de_pointes": False,
            "t_wave_alternans": False,
            "notched_t_wave_in_three_leads": False,
            "low_heart_rate_for_age": False,
            "syncope": "none",
            "family_member_with_definite_lqts": False,
            "unexplained_scd_first_degree_under_30": False,
            "pathogenic_mutation": False,
        },
        # The hand-checked 8.0-point patient `TestPublishedWorkedExample` pins:
        # 3.5 + 2.0 + 1.0 + 1.0 + 0.5 = 8.0, `high`, with both ESC diagnostic
        # routes satisfied - so the contract suite sees the audit booleans and
        # the female borderline-QTc-free warning set on a banded measure.
        {
            "sex": "female",
            "qtc_ms": 495.0,
            "qtc_ge_480_in_fourth_minute_of_recovery": False,
            "torsade_de_pointes": False,
            "t_wave_alternans": True,
            "notched_t_wave_in_three_leads": False,
            "low_heart_rate_for_age": True,
            "syncope": "with_stress",
            "family_member_with_definite_lqts": True,
            "unexplained_scd_first_degree_under_30": True,
            "pathogenic_mutation": False,
        },
        # The total of exactly 3.0 that `test_score_exactly_three_does_not_meet_
        # the_rule` pins: `intermediate` probability, the ESC rule fails, the
        # genetic-testing threshold holds, so the `boundary_is_exclusive`
        # disclosure is covered by the invariants as well as by this
        # calculator's own file.
        {
            "sex": "male",
            "qtc_ms": 470.0,
            "qtc_ge_480_in_fourth_minute_of_recovery": False,
            "torsade_de_pointes": False,
            "t_wave_alternans": False,
            "notched_t_wave_in_three_leads": False,
            "low_heart_rate_for_age": False,
            "syncope": "without_stress",
            "family_member_with_definite_lqts": False,
            "unexplained_scd_first_degree_under_30": False,
            "pathogenic_mutation": False,
        },
        # The mutation case `test_score_route_without_qtc` pins: 3.5 points on
        # the `high` floor with a normal resting QTc, so the contract suite also
        # covers the two branch warnings - the diagnosis carried by the score
        # alone, and the implications of a genetic finding outside this patient.
        # `lqts_diagnostic_score` cannot produce a null measure value - every
        # input field is required and the total is a sum of Table 10 rows - so
        # no null-triggering sample is required.
        {
            "sex": "male",
            "qtc_ms": 430.0,
            "qtc_ge_480_in_fourth_minute_of_recovery": False,
            "torsade_de_pointes": False,
            "t_wave_alternans": False,
            "notched_t_wave_in_three_leads": False,
            "low_heart_rate_for_age": False,
            "syncope": "none",
            "family_member_with_definite_lqts": False,
            "unexplained_scd_first_degree_under_30": False,
            "pathogenic_mutation": True,
        },
    ],
    "dapt": [
        # The age-55, no-features patient
        # `tests/test_dapt.py::TestCalculate::test_zero_score_all_false_young`
        # pins to 0 points / `low`: the total sits inside the open bottom rung,
        # below the single published cut at 2.
        {
            "age": 55,
            "current_smoker": False,
            "diabetes": False,
            "mi_presentation": False,
            "prior_pci_or_mi": False,
            "paclitaxel_eluting_stent": False,
            "stent_diameter_lt_3mm": False,
            "chf_lvef_lt_30": False,
            "vein_graft_stent": False,
        },
        # `test_age_80_negative_score`'s patient: -2 points, still `low`. This is
        # the corpus's only negative points total, so the contract suite sees the
        # open-bottom rung holding a value under zero (design 6.1).
        {
            "age": 80,
            "current_smoker": False,
            "diabetes": False,
            "mi_presentation": False,
            "prior_pci_or_mi": False,
            "paclitaxel_eluting_stent": False,
            "stent_diameter_lt_3mm": False,
            "chf_lvef_lt_30": False,
            "vein_graft_stent": False,
        },
        # `test_all_features_true`'s patient: the 10-point ceiling, `high`, with
        # every feature awarded. `dapt` cannot produce a null measure value - all
        # nine items are required - so no null-triggering sample is required.
        {
            "age": 55,
            "current_smoker": True,
            "diabetes": True,
            "mi_presentation": True,
            "prior_pci_or_mi": True,
            "paclitaxel_eluting_stent": True,
            "stent_diameter_lt_3mm": True,
            "chf_lvef_lt_30": True,
            "vein_graft_stent": True,
        },
    ],
    "precise_dapt": [
        # The age-20, all-tiers-zero patient
        # `tests/test_precise_dapt.py::TestCalculate::test_minimal_score` pins to
        # 0 points / `non_high_bleeding_risk`: the floor of the reachable range,
        # inside the open bottom rung.
        {
            "age": 20,
            "hemoglobin": 14.0,
            "wbc_count": 5.0,
            "creatinine_clearance": 100.0,
            "prior_spontaneous_bleeding": False,
        },
        # `test_age_points`' patient: 30 points from the age term alone, which is
        # the published 30-point cap, so the contract suite sees a response whose
        # only disclosure is none - the cap is the model's own definition, not a
        # clamp on an out-of-domain value (design 9.4).
        {
            "age": 50,
            "hemoglobin": 14.0,
            "wbc_count": 5.0,
            "creatinine_clearance": 100.0,
            "prior_spontaneous_bleeding": False,
        },
        # `test_high_risk_patient`'s 111-point ceiling: every tier at its worst
        # and prior bleeding present, so the invariants cover the top of the range
        # as well as the bottom. `precise_dapt` cannot produce a null measure
        # value - all five components are required - so no null-triggering sample
        # is required.
        {
            "age": 65,
            "hemoglobin": 9.0,
            "wbc_count": 22.0,
            "creatinine_clearance": 20.0,
            "prior_spontaneous_bleeding": True,
        },
    ],
    "has_bled": [
        # The hypertension + abnormal-renal-function patient
        # `tests/test_has_bled.py::TestCalculate::test_score_two` pins to 2 points
        # / `moderate`: the value sits exactly on that rung's floor, and the
        # standing `recommendation_superseded` warning is emitted on every call.
        {
            "hypertension": True,
            "abnormal_renal_function": True,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        },
        # The nine-of-nine patient `test_all_risk_factors` pins: the `very_high`
        # rung reached from the top of the range, so the invariants see the whole
        # four-rung ladder's far end.
        {
            "hypertension": True,
            "abnormal_renal_function": True,
            "abnormal_liver_function": True,
            "stroke": True,
            "bleeding_history": True,
            "labile_inr": True,
            "elderly": True,
            "drug_usage": True,
            "alcohol_usage": True,
        },
        # The all-false patient `test_score_zero` pins: the open `low` rung, and
        # the one sample where the supersession warning stands next to an empty
        # disclosure list. `has_bled` cannot produce a null measure value - all
        # nine items are required and the total is a sum of item weights - so no
        # null-triggering sample is required.
        {
            "hypertension": False,
            "abnormal_renal_function": False,
            "abnormal_liver_function": False,
            "stroke": False,
            "bleeding_history": False,
            "labile_inr": False,
            "elderly": False,
            "drug_usage": False,
            "alcohol_usage": False,
        },
    ],
    "spesi": [
        # The age-55 patient with no criteria met
        # `tests/test_spesi.py::TestCalculate::test_young_patient_no_risk_factors`
        # pins to 0.0 points / `low`: the open bottom rung, and the only total the
        # published rule calls low.
        {
            "age": 55,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        },
        # `test_age_threshold_81`'s patient: 1 point, exactly on the single floor,
        # so the contract suite exercises the inclusive-rung rule on this
        # calculator's only boundary and the `30d` horizon (design 5.3).
        {
            "age": 81,
            "cancer_history": False,
            "chronic_cardiopulmonary_disease": False,
            "heart_rate": 80,
            "systolic_bp": 120,
            "oxygen_saturation": 98.0,
        },
        # `test_all_criteria_met_score_six`'s patient: the 6-point ceiling, `high`,
        # with every criterion met. `spesi` cannot produce a null measure value -
        # all six criteria are required and the total is a sum of weights - so no
        # null-triggering sample is required.
        {
            "age": 85,
            "cancer_history": True,
            "chronic_cardiopulmonary_disease": True,
            "heart_rate": 120,
            "systolic_bp": 85,
            "oxygen_saturation": 85.0,
        },
    ],
    "cha2ds2_va": [
        # The age-70, no-other-findings patient
        # `tests/test_cha2ds2_va.py::TestCalculate::test_one_risk_factor_age_70`
        # pins to 1 point / `moderate`: the value sits exactly on the
        # `moderate` floor, so the contract suite sees the inclusive-rung rule
        # on this calculator's integer grid. `cha2ds2_va` cannot produce a null
        # measure value - all six items are required and the total is a sum of
        # item weights - so no null-triggering sample is required.
        {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        },
        # The zero-point patient `test_zero_risk_factors` pins: the open
        # `low` rung, and the only sample of the six where no rung floor is hit.
        {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 50,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        },
        # The maximum `test_all_risk_factors` pins: 8 points, `high`, so the
        # invariants cover the top of this model's range as well as its floor.
        {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 80,
            "diabetes": True,
            "stroke_tia_thromboembolism": True,
            "vascular_disease": True,
        },
    ],
    "cha2ds2_vasc": [
        # The male age-70 patient
        # `tests/test_cha2ds2_vasc.py::TestCalculate::test_male_one_risk_factor_age_70`
        # pins to 1 point / `moderate` on the male ladder [1, 2]: the value sits
        # exactly on that ladder's first floor, and the base records the
        # `ladder_selected` assumption for the `sex` bucket.
        {
            "congestive_heart_failure": False,
            "hypertension": False,
            "age": 70,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "male",
        },
        # The other `ByInput(field="sex")` bucket, pinned by `test_female_score_2`:
        # the same total of 2 is `moderate` on the female ladder [2, 3] where the
        # male sample above is `high`, so the invariants see both ladders rather
        # than only the one a sample happens to hit.
        {
            "congestive_heart_failure": True,
            "hypertension": False,
            "age": 55,
            "diabetes": False,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
            "sex": "female",
        },
        # The maximum `test_female_age_80_all_risk_factors` pins: 9 points,
        # `high`, so the contract suite covers the top of the female ladder too.
        # `cha2ds2_vasc` cannot produce a null measure value - all seven items are
        # required and the total is a sum of item weights - so no null-triggering
        # sample is required.
        {
            "congestive_heart_failure": True,
            "hypertension": True,
            "age": 80,
            "diabetes": True,
            "stroke_tia_thromboembolism": True,
            "vascular_disease": True,
            "sex": "female",
        },
    ],
    "smart2": [
        # The patient `tests/test_smart2.py::test_smart2_calculation_example`
        # used before the migration, whose ten pre-migration values
        # `TestTenHorizons::test_golden_patient_value_at_every_horizon` now pins
        # (33.2 at 1y through 96.88 at 10y). With no `years` supplied it
        # exercises the `defaulted_selector` record for the 10-year headline, all
        # ten horizon-keyed measures in one response, and the single
        # `NoBandsPublished` reason shared by all ten - one §6.6 warning naming
        # ten keys.
        {
            "age": 65, "sex": "male", "aspirin": True, "current_smoking": False,
            "diabetes": True, "systolic_bp": 140, "non_hdl_c": 3.8, "egfr": 72,
            "hscrp": 2.1, "years_since_ascvd": 5, "cad": True, "cevd": False,
            "pad": False, "aaa": False, "region": "europe_low",
        },
        # The same patient at `years=1`: a supplied selector (no
        # `defaulted_selector` record) and the other headline shape,
        # `ascvd_risk_1y`, with the ten values unchanged because the selector
        # moves only the pointer (design §5.2).
        {
            "age": 65, "sex": "male", "aspirin": True, "current_smoking": False,
            "diabetes": True, "systolic_bp": 140, "non_hdl_c": 3.8, "egfr": 72,
            "hscrp": 2.1, "years_since_ascvd": 5, "cad": True, "cevd": False,
            "pad": False, "aaa": False, "region": "europe_low", "years": 1,
        },
        # The low-hazard patient `TestTenHorizons::
        # test_low_risk_patient_value_at_every_horizon` pins to 4.4 at 1y and
        # 32.06 at 10y, at the 5-year headline: a second region, a second sex,
        # and values nowhere near the saturated corner, so the invariants see
        # both ends of this model's range. `smart2` cannot produce a null measure
        # value - every horizon 1-10 has a published baseline risk and every
        # predictor is required - so no null-triggering sample is required.
        {
            "age": 45, "sex": "female", "aspirin": False, "current_smoking": False,
            "diabetes": False, "systolic_bp": 118, "non_hdl_c": 2.4, "egfr": 95,
            "hscrp": 0.6, "years_since_ascvd": 1, "cad": True, "cevd": False,
            "pad": False, "aaa": False, "region": "australia", "years": 5,
        },
    ],
    "euroscore_ii": [
        # The low-risk patient `tests/test_euroscore_ii.py::TestLowRiskPatient`
        # pins to 0.8% / `low`: the open bottom rung, and the call that leaves the
        # five defaulted categorical inputs (renal function, LV function, pulmonary
        # hypertension, urgency, weight of procedure) at their reference values.
        {
            "age": 65, "gender": "female", "renal_dysfunction": "cc_gt_85",
            "extracardiac_arteriopathy": False, "poor_mobility": False,
            "previous_cardiac_surgery": False, "chronic_lung_disease": False,
            "active_endocarditis": False, "critical_preoperative_state": False,
            "iddm": False, "nyha_class": 2, "ccs_class_4": False,
            "lv_function": "good", "recent_mi": False,
            "pulmonary_hypertension": "none", "urgency_of_procedure": "elective",
            "weight_of_procedure": "isolated_non_cabg",
            "surgery_on_thoracic_aorta": False,
        },
        # The salvage patient `TestHighRiskPatient` pins: `high` at 99.49%, the only
        # sample at the top of the scale, so the invariants see a response with no
        # proximity clause and design §9.4's `saturation_risk` warning beside it. The
        # module has no clamp, so this is the value branch and `result_clamped` is
        # unreachable for this calculator.
        {
            "age": 80, "gender": "male", "renal_dysfunction": "dialysis",
            "extracardiac_arteriopathy": True, "poor_mobility": True,
            "previous_cardiac_surgery": True, "chronic_lung_disease": True,
            "active_endocarditis": True, "critical_preoperative_state": True,
            "iddm": True, "nyha_class": 4, "ccs_class_4": True,
            "lv_function": "very_poor", "recent_mi": True,
            "pulmonary_hypertension": "severe", "urgency_of_procedure": "salvage",
            "weight_of_procedure": "three_or_more", "surgery_on_thoracic_aorta": True,
        },
        # The two patients sitting on the `high` floor, 8.0 (`moderate`) and 8.01
        # (`high`), which `TestGridBoundary` pins. They put the contract suite's
        # generated boundary probes and the inclusive-floor rule on this
        # calculator's own ladder through real calls. `euroscore_ii` cannot produce
        # a null measure value - every input is required or defaulted and the
        # logistic function is defined for every linear predictor - so no
        # null-triggering sample is required.
        {
            "age": 40, "gender": "male", "nyha_class": 1,
            "renal_dysfunction": "cc_gt_85", "lv_function": "good",
            "pulmonary_hypertension": "none", "urgency_of_procedure": "urgent",
            "weight_of_procedure": "three_or_more", "ccs_class_4": True,
            "iddm": False, "extracardiac_arteriopathy": True, "poor_mobility": False,
            "previous_cardiac_surgery": False, "chronic_lung_disease": False,
            "active_endocarditis": False, "critical_preoperative_state": False,
            "recent_mi": True, "surgery_on_thoracic_aorta": True,
        },
        {
            "age": 40, "gender": "male", "nyha_class": 1,
            "renal_dysfunction": "cc_gt_85", "lv_function": "good",
            "pulmonary_hypertension": "none", "urgency_of_procedure": "elective",
            "weight_of_procedure": "two_major", "ccs_class_4": True, "iddm": False,
            "extracardiac_arteriopathy": False, "poor_mobility": False,
            "previous_cardiac_surgery": False, "chronic_lung_disease": True,
            "active_endocarditis": False, "critical_preoperative_state": True,
            "recent_mi": True, "surgery_on_thoracic_aorta": True,
        },
    ],
    "framingham_hard_chd": [
        # `tests/test_framingham_hard_chd.py::TestCalculate::test_male_low_risk`,
        # whose value the pre-migration file pinned against a hand-run copy of the
        # model and whose band it pinned to `low`: the open bottom rung.
        {
            "age": 42, "sex": "male", "smoker": False, "total_cholesterol": 150,
            "hdl_cholesterol": 65, "systolic_bp": 110, "bp_medication": False,
        },
        # The maximum corner of the accepted input box: the reported value is 100.0,
        # so this sample exercises design §9.4's `saturation_risk` branch (the
        # module's [0, 1] guard is present but never bites) alongside the standing
        # `no_esc_anchor` warning.
        {
            "age": 20, "sex": "male", "smoker": True, "total_cholesterol": 500,
            "hdl_cholesterol": 1, "systolic_bp": 180, "bp_medication": True,
        },
        # The patient whose raw value is 19.9957: reported 20.0, so round-then-band
        # puts it on the `high` rung the pre-migration code denied it. A band move
        # the contract suite sees through the invariants rather than only through
        # the boundary probes.
        {
            "age": 20, "sex": "male", "smoker": True, "total_cholesterol": 410,
            "hdl_cholesterol": 55, "systolic_bp": 175, "bp_medication": False,
        },
        # A mid-range patient just above the `high` floor, so the invariants also
        # cover a response with no proximity clause and a value nowhere near the
        # saturated corner. `framingham_hard_chd` cannot produce a null measure
        # value - every input is required and the survival complement is defined
        # for all of them - so no null-triggering sample is required.
        {
            "age": 20, "sex": "male", "smoker": True, "total_cholesterol": 365,
            "hdl_cholesterol": 30, "systolic_bp": 200, "bp_medication": False,
        },
    ],
    "qrisk3": [
        # The 60-year male baseline input every pre-migration `TestInputModel` case
        # was built from and `TestCalculate::test_male_low_risk_baseline` starts
        # from: 11.48% on the ladder [5.0, 10.0] is `high`, and this is the call
        # with the standing `no_esc_anchor` warning and nothing else.
        {
            "age": 60, "sex": "male", "bmi": 25.0, "cholesterol_hdl_ratio": 4.5,
            "systolic_bp": 140, "systolic_bp_std": 9.0, "townsend_score": 0.0,
            "smoking_status": "non_smoker", "ethnicity": "white",
            "atrial_fibrillation": False, "atypical_antipsychotic": False,
            "corticosteroids": False, "chronic_kidney_disease": False,
            "erectile_dysfunction": False, "family_history_cvd": False,
            "migraine": False, "rheumatoid_arthritis": False,
            "severe_mental_illness": False, "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
        },
        # `TestCalculate::test_male_high_risk_all_factors`: every risk factor on at
        # the top of the input box, 99.87%, so this sample exercises design §9.4's
        # `saturation_risk` branch next to the `no_esc_anchor` warning.
        {
            "age": 70, "sex": "male", "bmi": 32.0, "cholesterol_hdl_ratio": 6.0,
            "systolic_bp": 160, "systolic_bp_std": 12.0, "townsend_score": 5.0,
            "smoking_status": "heavy_smoker", "ethnicity": "pakistani",
            "diabetes_status": "type2", "atrial_fibrillation": True,
            "atypical_antipsychotic": False, "corticosteroids": False,
            "chronic_kidney_disease": True, "erectile_dysfunction": True,
            "family_history_cvd": True, "migraine": False,
            "rheumatoid_arthritis": True, "severe_mental_illness": True,
            "systemic_lupus_erythematosus": False, "treated_hypertension": True,
        },
        # The patient whose raw value is 4.9961: reported 5.0, so round-then-band
        # puts it on the `moderate` rung the pre-migration code denied it. A band
        # move the contract suite sees through the invariants.
        {
            "age": 40.1, "sex": "male", "bmi": 30.0, "cholesterol_hdl_ratio": 7.0,
            "systolic_bp": 170, "systolic_bp_std": 9.0, "townsend_score": 0.0,
            "smoking_status": "non_smoker", "ethnicity": "white",
            "atrial_fibrillation": False, "atypical_antipsychotic": False,
            "corticosteroids": False, "chronic_kidney_disease": False,
            "erectile_dysfunction": False, "family_history_cvd": False,
            "migraine": False, "rheumatoid_arthritis": False,
            "severe_mental_illness": False, "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
        },
        # The bottom corner of the input box, 0.29%: a second sex is not available
        # here without changing nine other fields, but this is the other end of the
        # model's range and a `low` band with no proximity clause.
        # `qrisk3` cannot produce a null measure value - every predictor is required
        # except `diabetes_status`, whose default is a clinical category rather than
        # a selector - so no null-triggering sample is required.
        {
            "age": 40.0, "sex": "male", "bmi": 15.0, "cholesterol_hdl_ratio": 1.0,
            "systolic_bp": 80, "systolic_bp_std": 0.0, "townsend_score": -15.0,
            "smoking_status": "non_smoker", "ethnicity": "chinese",
            "atrial_fibrillation": False, "atypical_antipsychotic": False,
            "corticosteroids": False, "chronic_kidney_disease": False,
            "erectile_dysfunction": False, "family_history_cvd": False,
            "migraine": False, "rheumatoid_arthritis": False,
            "severe_mental_illness": False, "systemic_lupus_erythematosus": False,
            "treated_hypertension": False,
        },
    ],
    "hcm_risk_scd": [
        # The reference patient `tests/test_hcm_risk_scd.py::
        # TestReferenceVerification::test_reference_example_moderate_risk` pins by
        # hand against the published algorithm: 7.86% on [4.0, 6.0] is `high`, and
        # both ICD actions (at_least 4.0 and 6.0) are crossed (design §7).
        {
            "age": 30, "max_wall_thickness": 25.0, "la_diameter": 45.0,
            "max_lvot_gradient": 50.0, "family_history_scd": False,
            "nsvt": False, "unexplained_syncope": True,
        },
        # The pre-migration `test_low_risk_patient`: 1.24% in the open `low` rung,
        # which is the corpus's reference case for `actions: []` - this measure has
        # an action ladder and this value crossed none of it, which is not the same
        # claim as `actions: null`.
        {
            "age": 40, "max_wall_thickness": 15.0, "la_diameter": 30.0,
            "max_lvot_gradient": 10.0, "family_history_scd": False,
            "nsvt": False, "unexplained_syncope": False,
        },
        # The 50 mm case of `test_wall_thickness_cap_applied`, so the contract suite
        # sees design §9.3's `model_capped_value` record beside a value identical to
        # the same patient at 35 mm.
        {
            "age": 30, "max_wall_thickness": 50.0, "la_diameter": 40.0,
            "max_lvot_gradient": 30.0, "family_history_scd": False,
            "nsvt": False, "unexplained_syncope": False,
        },
        # The two patients the migration sweep found on the wrong side of a floor
        # before round-then-band: raw 3.9988 reports 4.0 and raw 5.9977 reports 6.0,
        # so both move up a rung while their reported number is unchanged (§6.3.1).
        # `hcm_risk_scd` cannot produce a null measure value - every field is
        # required and the survival complement is defined for every prognostic index
        # the input model accepts - so no null-triggering sample is required.
        {
            "age": 16, "max_wall_thickness": 1.0, "la_diameter": 55.0,
            "max_lvot_gradient": 40.0, "family_history_scd": False, "nsvt": True,
            "unexplained_syncope": True,
        },
        {
            "age": 16, "max_wall_thickness": 10.0, "la_diameter": 30.0,
            "max_lvot_gradient": 80.0, "family_history_scd": True, "nsvt": True,
            "unexplained_syncope": False,
        },
    ],
    "lmna_risk_vta": [
        # The first hand-checked reference case, `TestReferenceVerification::
        # test_female_no_risk_factors_lvef_60`: 3.61% in the open `low` rung with
        # `actions: []`, so the contract suite sees the empty list rather than null.
        {
            "sex": "female", "non_missense_mutation": False, "av_block": "absent",
            "nsvt": False, "lvef": 60.0,
        },
        # The `_valid_data()` base of the pre-migration monotonicity tests: 6.56% on
        # [5.0, 15.01] is `intermediate` with exactly one action crossed.
        {
            "sex": "male", "non_missense_mutation": False, "av_block": "absent",
            "nsvt": False, "lvef": 55.0,
        },
        # `TestReferenceVerification::test_male_all_risk_factors_lvef_30` and the
        # pre-migration `test_high_risk_patient`: 69.71%, the `high` rung, both
        # actions crossed.
        {
            "sex": "male", "non_missense_mutation": True, "av_block": "high_degree",
            "nsvt": True, "lvef": 30.0,
        },
        # `test_lvef_zero_extreme_risk`: the top of this model's range at 88.27%, so
        # the invariants cover a value no published band boundary qualifies.
        {
            "sex": "male", "non_missense_mutation": True, "av_block": "high_degree",
            "nsvt": True, "lvef": 0,
        },
        # The two patients the migration sweep found on the wrong side of a floor.
        # Raw 15.0039 reports 15.0, which the guideline's strict `>15%` leaves
        # `intermediate` - the corpus's clearest case of a floor stated one grid step
        # above the published cut (design §6.3) - and the proximity clause fires
        # beside it. Raw 4.9952 reports 5.0 and moves up to `intermediate`.
        {
            "sex": "female", "non_missense_mutation": True, "av_block": "high_degree",
            "nsvt": False, "lvef": 66.5,
        },
        {
            "sex": "male", "non_missense_mutation": True, "av_block": "absent",
            "nsvt": False, "lvef": 98.25,
        },
    ],
    "pln_risk": [
        # `TestPlnRiskCalculate::test_calculation_low_risk`, the pre-migration low
        # case: 2.12% in the open `low` rung with `actions: []` (empty, not null).
        {
            "lvef": 60.0, "twi_count": 0, "low_amplitude_qrs": False,
            "pvc_burden": 50.0,
        },
        # `test_calculation_intermediate_risk`: 12.86% on [5.0, 15.01] with one
        # action crossed.
        {
            "lvef": 45.0, "twi_count": 3, "low_amplitude_qrs": True,
            "pvc_burden": 200.0,
        },
        # `test_calculation_high_risk`: 52.17%, the `high` rung, both actions
        # crossed.
        {
            "lvef": 25.0, "twi_count": 8, "low_amplitude_qrs": True,
            "pvc_burden": 1000.0,
        },
        # `test_calculation_formula_correctness`'s patient, 4.47%: the other end of
        # the monotonicity checks the pre-migration file pinned by comparison.
        # `pln_risk` cannot produce a null measure value - every field is required
        # and `pvc_burden > 0` is enforced, so the logarithm is always defined - so
        # no null-triggering sample is required.
        {
            "lvef": 50.0, "twi_count": 2, "low_amplitude_qrs": False,
            "pvc_burden": 100.0,
        },
        # The two patients the migration sweep found on the wrong side of a floor:
        # raw 15.0029 reports 15.0 and moves DOWN to `intermediate` under the
        # guideline's strict `>15%`, and raw 4.9998 reports 5.0 and moves UP to it.
        {
            "lvef": 17.5, "twi_count": 4, "low_amplitude_qrs": True,
            "pvc_burden": 10.0,
        },
        {
            "lvef": 36.0, "twi_count": 0, "low_amplitude_qrs": False,
            "pvc_burden": 50.0,
        },
    ],
    "score2_op": [
        # `tests/test_score2_op.py::TestReferenceVerification::
        # test_reference_male_moderate`, the input that test re-derives by hand
        # against the published model and that pre-migration
        # `test_male_moderate_risk` also ran: 25.16% on [7.5, 15.0] is `very_high`,
        # with no proximity clause and no disclosure of any kind.
        {
            "age": 75, "sex": "male", "diabetes": False, "smoking": True,
            "sbp": 140, "total_cholesterol": 6.3, "hdl_cholesterol": 1.4,
            "region": "moderate",
        },
        # The pre-migration `test_risk_category_low_to_moderate`: 4.72% inside the
        # open bottom rung, the one sample of the five where no rung floor is hit.
        {
            "age": 70, "sex": "female", "diabetes": False, "smoking": False,
            "sbp": 120, "total_cholesterol": 4.5, "hdl_cholesterol": 1.5,
            "region": "low",
        },
        # The maximum corner of the accepted input box: the reported value is 100.0,
        # so this sample exercises design §9.4's `saturation_risk` branch (the
        # module's [0, 100] guard is present but never bites).
        {
            "age": 70, "sex": "male", "diabetes": True, "smoking": True,
            "sbp": 300, "total_cholesterol": 12.0, "hdl_cholesterol": 0.1,
            "region": "moderate",
        },
        # The two patients the migration sweep found on the wrong side of a floor
        # before round-then-band: raw 7.4973 reports 7.5 and raw 14.9975 reports
        # 15.0, so both move up a rung while their reported number is unchanged
        # (§6.3.1). `score2_op` cannot produce a null measure value - every input is
        # required and the recalibration is defined for every linear predictor the
        # input model accepts - so no null-triggering sample is required.
        {
            "age": 75, "sex": "male", "diabetes": False, "smoking": False,
            "sbp": 60, "total_cholesterol": 5.2, "hdl_cholesterol": 1.3,
            "region": "moderate",
        },
        {
            "age": 75, "sex": "male", "diabetes": False, "smoking": False,
            "sbp": 95, "total_cholesterol": 8.15, "hdl_cholesterol": 1.3,
            "region": "moderate",
        },
    ],
    "score2_diabetes": [
        # The example the R implementation prints, which pre-migration
        # `tests/test_score2_diabetes.py::TestCalculate::test_implementation_example`
        # pins to 8.4 at 1 dp and `moderate`: 8.39% on [5.0, 10.0, 20.0], inside the
        # `moderate` rung, 1.61 below its 10.0 edge and 3.39 above its 5.0 edge, so
        # neither is within the 0.5 proximity tolerance (design §8.3).
        {
            "age": 60, "sex": "male", "diabetes": True, "smoking": False,
            "sbp": 140, "total_cholesterol": 5.5, "hdl_cholesterol": 1.3,
            "hba1c": 50, "egfr": 90, "age_diabetes_diagnosis": 60, "region": "low",
        },
        # `test_non_diabetic_patient`: the branch where `age_diabetes_diagnosis` is
        # absent and the diagnosis term is dropped, so the contract suite covers the
        # optional-predictor path (6.09%, `moderate`).
        {
            "age": 60, "sex": "male", "diabetes": False, "smoking": False,
            "sbp": 140, "total_cholesterol": 5.5, "hdl_cholesterol": 1.3,
            "hba1c": 50, "egfr": 90, "age_diabetes_diagnosis": None, "region": "low",
        },
        # A corner of the input box that saturates without tripping the
        # `math.log(0)` domain error below: 100.0%, so this sample exercises design
        # §9.4's `saturation_risk` branch (the module's [0, 100] guard is present but
        # never bites).
        {
            "age": 40, "sex": "male", "diabetes": True, "smoking": True,
            "sbp": 200, "total_cholesterol": 7.0, "hdl_cholesterol": 0.1,
            "hba1c": 140, "egfr": 10, "age_diabetes_diagnosis": 60,
            "region": "very_high",
        },
        # The two patients the migration sweep found on the wrong side of a floor
        # before round-then-band: raw 4.9989 reports 5.0 and raw 19.9965 reports
        # 20.0, so both move up a rung while their reported number is unchanged
        # (§6.3.1). `score2_diabetes` cannot produce a null measure value - every
        # required predictor is present and the `inner_val <= 0` branch returns 0.0 -
        # so no null-triggering sample is required; the extreme inputs that leave the
        # model's domain raise, which is pinned in its own test file.
        {
            "age": 60, "sex": "male", "diabetes": True, "smoking": False,
            "sbp": 64, "total_cholesterol": 4.5, "hdl_cholesterol": 1.3,
            "hba1c": 20, "egfr": 60, "age_diabetes_diagnosis": 60, "region": "low",
        },
        {
            "age": 60, "sex": "male", "diabetes": True, "smoking": False,
            "sbp": 62, "total_cholesterol": 5.15, "hdl_cholesterol": 1.3,
            "hba1c": 20, "egfr": 10, "age_diabetes_diagnosis": 60, "region": "low",
        },
    ],
    "pesi": [
        # `tests/test_pesi.py::TestCalculate::test_young_male_no_risk_factors_class_i`,
        # pinned pre-migration at 40 points / `very_low`: the open bottom rung, and
        # the call whose audit carries "Class I (Very Low Risk)" - the label the
        # pre-migration module computed and discarded (audit defect 9).
        {
            "age": 30, "sex": "male", "cancer_history": False,
            "heart_failure_history": False, "chronic_lung_disease": False,
            "heart_rate": 75, "systolic_bp": 120, "respiratory_rate": 16,
            "temperature": 37.0, "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        },
        # `test_class_ii_low_risk`: 85 points, one grid step under the 86 floor, so
        # the contract suite sees the proximity clause beside the `low` band.
        {
            "age": 55, "sex": "female", "cancer_history": True,
            "heart_failure_history": False, "chronic_lung_disease": False,
            "heart_rate": 90, "systolic_bp": 120, "respiratory_rate": 18,
            "temperature": 37.0, "altered_mental_status": False,
            "oxygen_saturation": 95.0,
        },
        # `test_class_iii_moderate_risk`: 95 points, mid-rung, no proximity clause.
        {
            "age": 55, "sex": "female", "cancer_history": True,
            "heart_failure_history": True, "chronic_lung_disease": False,
            "heart_rate": 90, "systolic_bp": 120, "respiratory_rate": 18,
            "temperature": 37.0, "altered_mental_status": False,
            "oxygen_saturation": 95.0,
        },
        # `test_class_iv_high_risk`: 125 points, one grid step under the 126 floor -
        # the published "106-125" upper bound expressed as the strict `>125` of the
        # rung above (design 6.3).
        {
            "age": 55, "sex": "female", "cancer_history": True,
            "heart_failure_history": True, "chronic_lung_disease": True,
            "heart_rate": 120, "systolic_bp": 120, "respiratory_rate": 18,
            "temperature": 37.0, "altered_mental_status": False,
            "oxygen_saturation": 95.0,
        },
        # `test_female_all_risk_factors_class_v`: the 300-point ceiling, `very_high`,
        # so the invariants cover the top of the ladder as well as its floor.
        {
            "age": 80, "sex": "female", "cancer_history": True,
            "heart_failure_history": True, "chronic_lung_disease": True,
            "heart_rate": 120, "systolic_bp": 85, "respiratory_rate": 35,
            "temperature": 35.5, "altered_mental_status": True,
            "oxygen_saturation": 85.0,
        },
        # A total of exactly 66, the first floor: the inclusive-rung rule reached
        # through a real call rather than only through the generated boundary probes.
        # `pesi` cannot produce a null measure value - age and all ten criteria are
        # required and the total is a sum of integer weights - so no null-triggering
        # sample is required.
        {
            "age": 66, "sex": "female", "cancer_history": False,
            "heart_failure_history": False, "chronic_lung_disease": False,
            "heart_rate": 80, "systolic_bp": 120, "respiratory_rate": 16,
            "temperature": 37.0, "altered_mental_status": False,
            "oxygen_saturation": 98.0,
        },
    ],
    "duke_treadmill": [
        # `tests/test_duke_treadmill.py::TestCalculate::test_low_risk_score`, pinned
        # pre-migration at 10.0 / `low`: the top rung of an inverted ladder, so this
        # is the sample where ascending value and descending severity disagree.
        {"exercise_time": 10.0, "max_st_depression": 0.0, "angina_index": 0},
        # `test_moderate_risk_score`: -5.0 inside the only band with two closed
        # edges, far enough from both that no proximity clause fires.
        {"exercise_time": 5.0, "max_st_depression": 2.0, "angina_index": 0},
        # `test_high_risk_score`: -21.0, the open bottom rung, the value the 2024
        # CCS recommendation names (`tbl_ehae177-ILT14`, "Duke Treadmill Score < -10").
        {"exercise_time": 2.0, "max_st_depression": 3.0, "angina_index": 2},
        # `test_boundary_moderate_high`: exactly -10.0, the first floor, so the
        # inclusive-rung rule is exercised through a call and not only through the
        # generated probes.
        {"exercise_time": 0.0, "max_st_depression": 2.0, "angina_index": 0},
        # `test_boundary_low_moderate`: exactly 5.0, the second floor.
        {"exercise_time": 5.0, "max_st_depression": 0.0, "angina_index": 0},
        # `test_score_just_below_boundary`: the raw value is -10.000000000000002 and
        # the reported value is -10.0, so this is the sample where the base's
        # round-then-band is visible (design 6.3.1) - and it stays `moderate`, which
        # is what the pre-migration module already did.
        {"exercise_time": 1.0, "max_st_depression": 2.2, "angina_index": 0},
        # -11.0, one grid step under the -10.0 floor: the proximity clause on a
        # ladder whose rungs run `high`, `moderate`, `low`. `duke_treadmill` cannot
        # produce a null measure value - all three inputs are required and the
        # expression is a sum of products - so no null-triggering sample is required.
        {"exercise_time": 0.0, "max_st_depression": 2.2, "angina_index": 0},
    ],
    "reveal2": [
        # Example 1 from the R docs, pinned pre-migration by
        # `tests/test_reveal2.py::TestCalculate::test_low_risk_example_from_r_docs`:
        # -5 points, and the ladder's open bottom rung bands it `low` rather than
        # nulling or clamping it. This is the design 19.2 case - the published
        # REVEAL range has never been checked against a source, so the negative
        # total is reported as-is beside the standing `guideline_gap` disclosure.
        {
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
        },
        # Example 2 from the R docs, pinned by `test_high_risk_example_from_r_docs`:
        # 14 points, `high`, so the contract suite sees the top rung of the
        # [7.0, 9.0] ladder through a golden input.
        {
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
        },
        # `test_baseline_all_zero_contribution`: 0 points, `low`, the one sample
        # where no item contributes anything at all.
        {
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
        },
        # `test_all_risk_factors_high`: the 17-point ceiling this item set reaches
        # (not the 23 the pre-migration docstring claimed), so the invariants cover
        # the far end of the range as well as the negative floor.
        {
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
        },
        # `test_all_negative_risk_factors`: the reachable floor, -6 points, still
        # `low` and still unclamped.
        {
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
        },
        # A total of exactly 7, the first floor of the [7.0, 9.0] ladder: the
        # inclusive-rung rule reached through a real call rather than only through
        # the generated boundary probes. `reveal2` cannot produce a null measure
        # value - all fourteen items are required and the total is a sum of item
        # weights - so no null-triggering sample is required.
        {
            "who_group1_subgroup": "portopulmonary",
            "age": 65,
            "sex": "male",
            "renal_insufficiency": False,
            "nyha_class": 4,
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
        },
    ],
    "reveal2_lite": [
        # `tests/test_reveal2_lite.py::TestCalculate::test_minimum_risk_scenario`,
        # pinned pre-migration at 1.0 / `low`: the reachable floor. Design 19.2's
        # negative-total question cannot arise here - the six items sum to -5 at
        # worst and the model offsets by +6 - which is what the standing
        # `guideline_gap` message states.
        {
            "bnp_level": 30.0,
            "six_minute_walk_distance": 500,
            "nyha_class": 1,
            "systolic_bp": 120,
            "heart_rate": 80,
            "renal_insufficiency": False,
        },
        # `test_baseline_scenario`: 6.0, exactly on the first floor of the
        # [6.0, 8.0] ladder, so the inclusive-rung rule is exercised through a
        # golden call and not only through the generated probes.
        {
            "bnp_level": 100.0,
            "six_minute_walk_distance": 250,
            "nyha_class": 2,
            "systolic_bp": 120,
            "heart_rate": 80,
            "renal_insufficiency": False,
        },
        # `test_maximum_risk_scenario`: the 14.0 ceiling, `high`.
        {
            "bnp_level": 900.0,
            "six_minute_walk_distance": 100,
            "nyha_class": 4,
            "systolic_bp": 100,
            "heart_rate": 110,
            "renal_insufficiency": True,
        },
        # `test_nt_probnp_high`: 8.0, the second floor, reached through the
        # NT-proBNP branch rather than the BNP one.
        {
            "nt_probnp_level": 1500.0,
            "six_minute_walk_distance": 250,
            "nyha_class": 2,
            "systolic_bp": 120,
            "heart_rate": 80,
            "renal_insufficiency": False,
        },
        # `test_combined_intermediate_risk`: 7.0, the upper end of the two-point
        # `intermediate` rung, with items pulling in both directions. BNP and
        # NT-proBNP are both optional and the model scores their absence as 0,
        # which is the model's own definition rather than an imputation, and
        # `reveal2_lite` cannot produce a null measure value - so no
        # null-triggering sample is required.
        {
            "bnp_level": 500.0,
            "six_minute_walk_distance": 380,
            "nyha_class": 3,
            "systolic_bp": 120,
            "heart_rate": 80,
            "renal_insufficiency": False,
        },
    ],
    "smart": [
        # `tests/test_smart.py::TestCalculate::test_sanity_patient`, the patient
        # pre-migration `test_smart_calculation_sanity` ran and pinned only by bounds
        # (`score > 0`, `score <= 100`): 17.62% on the headline measure, the one
        # warning the base emits from the `NoBandsPublished` declaration, and no
        # assumption of any kind - every predictor is required and there is no
        # selector to default.
        {
            "age": 65, "sex": "male", "diabetes": True, "current_smoking": False,
            "systolic_bp": 140, "total_cholesterol": 5.5, "hdl_cholesterol": 1.2,
            "hscrp": 0.5, "egfr": 72, "years_since_first_event": 5, "cad": True,
            "cevd": False, "pad": False, "aaa": False,
        },
        # Pre-migration `test_smart_high_risk_patient`: 98.75%, so the contract suite
        # sees design §9.4's `saturation_risk` branch beside the standing warning.
        # This module's `[0, 100]` guard is present but never bites, so
        # `result_clamped` is unreachable and the value is what triggers.
        {
            "age": 75, "sex": "male", "diabetes": True, "current_smoking": True,
            "systolic_bp": 160, "total_cholesterol": 6.5, "hdl_cholesterol": 0.9,
            "hscrp": 1.0, "egfr": 45, "years_since_first_event": 10, "cad": True,
            "cevd": True, "pad": True, "aaa": True,
        },
        # The pair straddling the disclosure threshold on the measure's own 2 dp
        # grid: 174.58 mmHg reports 95.0 from a raw 94.99500511447188 and discloses,
        # 174.57 reports 94.99 and stays silent. The invariants therefore cover both
        # sides of the trigger through real calls.
        {
            "age": 75, "sex": "male", "diabetes": True, "current_smoking": True,
            "systolic_bp": 174.58, "total_cholesterol": 6.5, "hdl_cholesterol": 1.2,
            "hscrp": 1.0, "egfr": 60, "years_since_first_event": 10, "cad": True,
            "cevd": True, "pad": True, "aaa": True,
        },
        {
            "age": 75, "sex": "male", "diabetes": True, "current_smoking": True,
            "systolic_bp": 174.57, "total_cholesterol": 6.5, "hdl_cholesterol": 1.2,
            "hscrp": 1.0, "egfr": 60, "years_since_first_event": 10, "cad": True,
            "cevd": True, "pad": True, "aaa": True,
        },
        # The lowest-risk corner of the accepted input box, 0.03%: the other end of
        # the model's range, and the call where neither disclosure fires.
        # `smart` cannot produce a null measure value - every predictor is required
        # and the survival complement is defined for every linear predictor the input
        # model accepts that produces a number at all - so no null-triggering sample
        # is required.
        {
            "age": 40, "sex": "female", "diabetes": False, "current_smoking": False,
            "systolic_bp": 50, "total_cholesterol": 0.1, "hdl_cholesterol": 10.0,
            "hscrp": 0.01, "egfr": 87, "years_since_first_event": 0, "cad": False,
            "cevd": False, "pad": False, "aaa": False,
        },
    ],
}
