"""The registered vocabulary of `Warning.code` values (design §9.2).

A calculator may not invent a code: `tests/test_contract_envelope.py` asserts that
every emitted code is in this set. Codes are added here in the migration task that
needs them, so the set grows as calculators are migrated and never shrinks.
"""

WARNING_CODES: frozenset[str] = frozenset(
    {
        # Emitted by the base, once per distinct reason string, naming every measure
        # key whose band state is NoBandsPublished with that reason (design §6.6).
        "no_published_risk_categories",
        # Arithmetic adjustments the caller must see (design §9.3, §9.4).
        "result_clamped",
        "model_capped_value",
        "applied_factor",
        "imputed_input",
        "unit_interpreted",
        "defaulted_selector",
        # A published threshold is exclusive, so an input sitting exactly on it
        # scores nothing for that item (`geneva` age >65, LQTS-style cut-offs).
        "boundary_is_exclusive",
        # A scored item requires several findings together and only some were
        # supplied, so the item was not awarded (`geneva` deep-venous conjunction).
        "conjunction_not_satisfied",
        # Score-specific usage guidance.
        "saturation_risk",
        "do_not_sum_with_score2_cvd",
        "scales_disagree",
        "sub_criteria_disagreed",
        "clinician_override",
        "guideline_gap",
        "value_not_available",
        # The calculator has no ESC guideline anchor; primary_publication carries the source.
        "no_esc_anchor",
    }
)
