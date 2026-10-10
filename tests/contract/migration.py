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
"""

from typing import Any

MIGRATED_IDS: list[str] = ["score2", "geneva", "grace2"]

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
}
