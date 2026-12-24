"""The registered vocabulary of `Warning.code` values (design §9.2).

A calculator may not invent a code: `tests/test_contract_envelope.py` asserts that
every emitted code is in this set. Codes are added here in the migration task that
needs them, so the set grows as calculators are migrated; a code is removed only
when the disclosure surface it names is retired outright (design §3's clean break —
`unit_interpreted` left with the assumption kind the ledger replaced in spec §6.3,
`imputed_input` left with the kind and the warning the `state="imputed"` ledger row
replaced in spec §3, and `model_capped_value` left with the kind an input-cap
`Derivation` row replaced in spec §2 decision C).
"""

WARNING_CODES: frozenset[str] = frozenset(
    {
        # Emitted by the base, once per distinct reason string, naming every measure
        # key whose band state is NoBandsPublished with that reason (design §6.6).
        "no_published_risk_categories",
        # Arithmetic adjustments the caller must see (design §9.3, §9.4). These are
        # measure-level facts; an input-level cap is ledged as a `Derivation` row
        # instead (spec §2 decision C).
        "result_clamped",
        "applied_factor",
        "defaulted_selector",
        # A published threshold is exclusive, so an input sitting exactly on it
        # scores nothing for that item (`geneva` age >65, LQTS-style cut-offs).
        "boundary_is_exclusive",
        # A scored item requires several findings together and only some were
        # supplied, so the item was not awarded (`geneva` deep-venous conjunction).
        "conjunction_not_satisfied",
        # Two published sources for one cut-off disagree about whether it is
        # inclusive, so an input sitting exactly on it is scored one way by the
        # guideline and the other by the primary publication; the message names
        # both and the size of the difference (`rcri`: ESC Table 6 ">=2 mg/dL"
        # against Lee 1999 / MDCalc ">2 mg/dL"). Not `boundary_is_exclusive`: a
        # measure with this code awards the point, so the threshold is not
        # exclusive in the contract the calculator implements.
        "boundary_inclusiveness_disagrees",
        # Score-specific usage guidance.
        "saturation_risk",
        "do_not_sum_with_score2_cvd",
        "scales_disagree",
        "sub_criteria_disagreed",
        "clinician_override",
        "guideline_gap",
        # Two editions of the guidelines give different classes for the same use of
        # the same instrument, and the later one withdraws the earlier one; the
        # message names both editions, both classes and what the score may still be
        # used for (`has_bled`: 2020 AF Class I, Level B for bleeding risk
        # assessment, 2024 AF Class III, Level B for using a bleeding risk score to
        # decide on starting or withdrawing anticoagulation). Not `guideline_gap`: a
        # gap is a source that is incomplete or ambiguous, and here the source is
        # settled - it changed its mind, and the change is the disclosure.
        "recommendation_superseded",
        # The instrument itself has been replaced by a different one in a later
        # edition, so no class changed and no use of this score was withdrawn —
        # the score is simply no longer the guideline's chosen instrument. Not
        # `recommendation_superseded`: there the instrument stays and the grade
        # moves (HAS-BLED: 2020 Class I for assessment, 2024 Class III for the
        # anticoagulation decision). Here the grade still stands as the older
        # edition wrote it, and what a caller must know is that the current
        # edition asks for a different score (`cha2ds2_vasc`: the 2024 AF
        # guideline replaced CHA2DS2-VASc with the sex-neutral CHA2DS2-VA, and
        # `cha2ds2_va` is that instrument's calculator).
        "instrument_superseded",
        # A graded tool was scored without the variables its source singles out as
        # the strongest predictors, so the number rests on a thinner variable set
        # than the guideline intends (`pah_risk_3strata`: WHO-FC, 6MWD and
        # BNP/NT-proBNP).
        "key_variables_not_graded",
        # A cut-off is weaker than its neighbours in the same table because of where
        # it came from, not because the input is out of range (`pah_risk_4strata`:
        # the NT-proBNP 650 ng/L split was derived inside the COMPERA database, while
        # the 6MWD and BNP cut-offs were adopted from REVEAL).
        "cut_off_provenance",
        # The score's published cut-offs are defined for one measurement convention
        # and the calculator cannot tell whether the caller's value was taken that
        # way; the message names the convention, where it fails and what must be
        # excluded before the number is read as the disease (`lqts_diagnostic_score`:
        # QTc assumed Bazett-corrected, secondary causes of QT prolongation).
        "measurement_convention_assumed",
        # A scored row is defined for part of the input space only, so a finding
        # that would score under another value of that field awards nothing here;
        # the message names the row and the value that would score
        # (`lqts_diagnostic_score`: the 450-459 ms QTc row is specified 'in males').
        # Not `boundary_is_exclusive`: nothing sits on a threshold, the row's own
        # definition excludes this patient.
        "criterion_limited_by_input",
        # A diagnostic rule has more than one route and only the score route is
        # satisfied, so the conclusion rests on the score rather than on a
        # confirming measurement; legitimate under the source, and the branch a
        # reader is most likely to doubt (`lqts_diagnostic_score`: score >3 with
        # resting QTc below 480 ms).
        "diagnosis_without_confirming_measurement",
        # A genetic finding in the score carries consequences outside the patient
        # the score was run on, which the number alone does not show
        # (`lqts_diagnostic_score`: relatives carrying a pathogenic mutation without
        # QT prolongation still receive a diagnosis of LQTS).
        "genetic_finding_implications",
        "value_not_available",
        # A predictor sits outside the range where the published model shape is
        # trustworthy (LIFE-HF LVEF/NT-proBNP turnover, eGFR below the derivation
        # cohort); the message names the predictor and the source's own caveat.
        "extrapolated_predictor",
        # An independent validation found the model misestimates risk for this
        # input profile (LIFE-HF: GUIDE-IT underprediction in North America).
        "external_validation_gap",
        # The estimate is the trial-population one because the caller asked for
        # it by setting a trial-context flag (LIFE-HF `trial_context`).
        "trial_population_estimate",
        # The therapy state differs from the model's assumed background, so a
        # hazard-ratio adjustment was applied to the risk functions (LIFE-HF).
        "regimen_adjustment_applied",
        # A lifetable interval ran out of event-free survival and was clamped, so
        # longer horizons return the same value (LIFE-HF saturation).
        "lifetable_interval_clamped",
        # The caller supplied a predictor the model cannot use for this patient
        # profile, so it was dropped rather than imputed (`score2_hf`: age at
        # diabetes diagnosis and HbA1c when `diabetes` is False). Emitted by the
        # base, once per distinct reason string, naming every field that shares it
        # (design §5, §6.6), from the same `Computation.ignored_fields` entries that
        # produce the `ignored` ledger rows; a calculator names the fields and never
        # writes this warning itself. The code is generic so the next calculator with
        # an inapplicable optional predictor reuses it.
        "predictor_ignored",
        # A median event-free/overall-survival age never crosses 50% inside the
        # published age range, so the ceiling value is reported (LIFE-HF).
        "median_age_censored",
        # How the counterfactual (proposed-regimen) measures were produced, and
        # why their hazard ratios are illustrative (LIFE-HF Table S7).
        "counterfactual_method",
        # A therapy was selected whose supporting trials enrolled a different
        # patient profile, so its hazard ratio may not transfer to this patient
        # (LIFE-Preserved: the incretin HRs come from trials that required BMI
        # above 27). The message names the therapy and the enrolled range.
        "therapy_evidence_gap",
        # The calculator has no ESC guideline anchor; primary_publication carries the source.
        "no_esc_anchor",
    }
)
