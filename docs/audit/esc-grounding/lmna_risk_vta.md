# Grounding audit — `lmna_risk_vta`
**Declared episode**: `ehad194` (2023 ESC cardiomyopathies) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehad194-T21"
bands="Wahbi et al. Development and Validation of a New Risk Prediction Score for Life-Threatening
       Ventricular Tachyarrhythmias in Laminopathies. Circulation. 2019 Jul 23;140(4):293-302."
recommendation="tbl_ehad194-ILT26 (Class IIa, Level C): an ICD should be considered in patients with
       NDLVC with a genotype associated with high SCD risk and LVEF >35% in the presence of
       additional risk factors (see Table 21); …"
measure vta_risk_5y  precision=2
  BandLadder: low/None · intermediate/5.0 · high/15.01
  actions = None
```

## 2. Aliases searched
`LMNA`, `LMNA-risk VTA`, `laminopathy`, `lmna-risk-vta.fr`, `non-dilated left ventricular cardiomyopathy`, `NDLVC`, `ICD primary prevention`, `5-year risk threshold`.

## 3. Mentions found

**(a) §7.3.5, `chk_074_02_2ac60757` — TOOL ENDORSEMENT WITH AN ACTION, and an uncited figure.**
> "For some high-risk genotypes (e.g. **LMNA [https://lmna-risk-vta.fr]**), gene-specific (or, in the case of the PLN p.Arg14del variant, variant-specific …) risk-prediction scores have been developed that consider genotype characteristics and additional phenotypic features. **Where such scores are available, they should be used to guide primary prevention ICD implantation (`ehad194-F12`).**"

The guideline names the calculator **by URL** and instructs that it be used — but the action is conditioned on *having the score*, not on its value. It points to ~~**Figure 12**~~ the figure its body text marks `(ehad194-F12)`, which this module never cites. *Corrected 2026-12-24:* that in-text marker does **not** resolve to `fig_ehad194-f12` — that node is "Protocol for the assessment and treatment of left ventricular outflow tract obstruction". The flow chart the sentence cross-references is `fig_ehad194-f17`, "Implantation of implantable cardioverter defibrillators in patients with dilated cardiomyopathy or non-dilated left ventricular cardiomyopathy flowchart". Figure ids are resolved by title, never by the number printed in body text (`METHOD.md`).

**(b) §7.2.5, `chk_068_05_0e064e24` — ESC discusses LMNA numeric thresholds, and they are not the code's.**
> "Although the 2022 ESC Guidelines … have suggested a higher threshold of **10% risk at 5 years** to guide primary prevention ICD implantation in patients with DCM and LMNA variants, this Task Force recommends shared decision-making… In support of this, a recent study validating the **LMNA-risk VTA calculator overestimated arrhythmic risk when using ≥7% predicted 5-year risk as threshold** (specificity 26%, C-statistic 0.85), despite a high sensitivity."

**(c) `tbl_ehad194-T21` — "High-risk genotypes and associated predictors of sudden cardiac death"** (§7.3.1). Supports the definition slot.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehad194` | **Correct** | named twice, with its URL |
| `definition=tbl_ehad194-T21` | **Plausible** | Table 21 covers high-risk genotypes; the *naming* sentence is §7.3.5, not T21 |
| `bands="Wahbi et al. …Circulation. 2019…"` | **INVALID — not a node id** | a PubMed citation placed in a node-id field. Phase 0 gate: unresolvable. The band ladder therefore names **no ESC source at all** |
| ladder `5.0` / `15.01` | **NOT GROUNDED in ESC** | no `ehad194` node prints LMNA-risk VTA category boundaries. The numbers ESC actually discusses are **10%** (2022 VA guideline) and **≥7%** (validation study, criticised for overestimating) — neither is 5.0 or 15.01 |
| `recommendation=tbl_ehad194-ILT26 (Class IIa, Level C)` | **Correct as a class/level for the genotype-based ICD rule** | but that recommendation is conditioned on *genotype + LVEF >35% + additional risk factors*, **not on a LMNA-risk VTA value** |
| `actions = None` | **Correct outcome, under-explained** | no ESC action is conditioned on this score's value. The reason is a finding, not an absence |
| missing citation | **Gap** | §7.3.5's "should be used to guide primary prevention ICD implantation (~~**Figure 12**~~ `fig_ehad194-f17`)" is the strongest ESC statement about this score and is uncited |

## 5. Risk meaning vs recommended action
**Meaning.** LMNA-risk VTA predicts 5-year risk of life-threatening ventricular tachyarrhythmia in laminopathy patients. ESC names it as an available gene-specific score. **ESC publishes no strata for it**, and §7.2.5 actively questions threshold-based use, reporting that a ≥7% cut-off overestimated risk (specificity 26%).

**Action.** ESC's action ("ICD should be considered", Class IIa Level C via ILT26) keys on genotype, LVEF and risk factors — not on the score. The instruction to *use the score* is itself a recommendation, but it is not value-conditioned.

## 6. Recommendations (not implemented)
1. **Fix the invalid `bands` field.** Either cite the node that prints the strata (none exists) or set `bands=None` and record the ladder's provenance as external, as `reveal2_lite` does.
2. ~~Cite §7.3.5 and **Figure 12** — the guideline's actual instruction about this score.~~ **Done 2026-12-24** — `guideline.recommendation` quotes `chk_074_02_2ac60757` and cites the figure that cross-reference resolves to, `fig_ehad194-f17`; the number in the body text is not the node id.
3. Record the §7.2.5 threshold critique (10% / ≥7%, overestimation) as a limitation. It bears directly on whether any band should be published at all.
4. Classify this calculator as **tool endorsement only**: ESC tells clinicians to use it, and attaches no action to its value.

## 7. Search trail
Searches across `ehad194` for the score name, URL, laminopathy, NDLVC and ICD thresholds; `tbl_ehad194-T21` identified by title; Phase 0 gate confirms the `bands` string resolves to no node. **Negative:** no `ehad194` node prints LMNA-risk VTA category boundaries or an action conditioned on its value.

## Status (2026-12-24)

Items 1-4 applied, with item 2's figure corrected to `fig_ehad194-f17` as marked above. This is one of two calculators whose **bands were withdrawn**: the `5.0 / 15.01` ladder is deleted, `vta_risk_5y` is `NoBandsPublished`, and the PubMed string is out of `guideline.bands`. No value the calculator returns changed — `band` is simply null on every call now.

| §6 item | Now |
|---|---|
| 1. Fix the invalid `bands` field | **Applied by withdrawal.** `guideline.bands` is null; the measure declares `NoBandsPublished` — "the 2023 ESC cardiomyopathy guideline names this score and discusses ICD thresholds for LMNA carriers - a 10% 5-year risk and a >=7% predicted 5-year risk that validation found overestimating arrhythmic risk - but never publishes risk categories for the score" — and the base emits the standing `no_published_risk_categories` warning. A publication string in a citation field is now rejected outright by `tests/test_core_citations.py::test_a_citation_field_names_a_node`. |
| 2. Cite §7.3.5 and the figure it cross-references | **Applied.** `guideline.recommendation` quotes `chk_074_02_2ac60757` (**Section 7.3.5. Sudden cardiac death prevention in non-dilated left ventricular cardiomyopathy in the 2023 ESC Guidelines for the management of cardiomyopathies**) — "Where such scores are available, they should be used to guide primary prevention ICD implantation" — labelled "an endorsement of using the score, with no class or level attached", and cites `fig_ehad194-f17`, whose flowchart routes a high-risk gene through "Gene specific risk assessment" (footnote "See Table 21") to "ICD (Class IIa/IIb)" under "Strength of recommendation depends on gene and context". |
| 3. Record the §7.2.5 threshold critique | **Applied twice.** Verbatim in `guideline.recommendation` from `chk_068_05_0e064e24` (**Section 7.2.5. Sudden cardiac death prevention in dilated cardiomyopathy…**): the 2022 VA/SCD guideline's "higher threshold of 10% risk at 5 years", and "a recent study validating the LMNA-risk VTA calculator overestimated arrhythmic risk when using >=7% predicted 5-year risk as threshold (specificity 26%, C-statistic 0.85), despite a high sensitivity". And as a standing `guideline_gap` on every result — `TestThresholdGapDisclosure::test_every_call_carries_the_guideline_gap`, `::test_the_message_names_both_thresholds_and_the_overestimation`, `::test_the_message_says_which_guideline_the_10_percent_rule_is_from`. |
| 4. Classify as tool endorsement only | **Applied, with the graded near-neighbours labelled.** `tbl_ehad194-ILT26` (**Recommendation Table 26 of the 2023 ESC Guidelines for the management of cardiomyopathies**, Class IIa, Level C) is kept as the *genotype* rule; `tbl_ehad194-T21` is recorded as listing the score "among the predictors, with no threshold and no class of its own"; and the claim about the numeric ICD rules is now narrowed on the result: `ehad194` *does* condition ICDs on a predicted 5-year risk — `fig_ehad194-f16` routes an HCM patient at ">=4 to <6%" to "ICD (Class IIb)" and at ">=6%" to "ICD (Class IIa)", and `chk_068_05_0e064e24` restates the 10% rule inside the episode — "but those numbers are HCM Risk-SCD's and a generic DCM threshold, not this score's output". The one recommendation-grade statement keyed to a threshold of a laminopathy calculator's own output is `chk_049_06_73aaf57c` — **Section 7.1.3. Cardiomyopathies in the 2022 ESC Guidelines for the management of patients with ventricular arrhythmias and the prevention of sudden cardiac death**, "In patients with a 5-year estimated risk >=10% and a manifest cardiac phenotype (NSVT, LVEF < 50%, or AV conduction delay), a primary prevention ICD implantation should be considered" — with its episode named as `ehac262`, not the declared `ehad194`. |

`actions` stays undeclared, now legibly: `TestNoActionLadder::test_the_measure_declares_no_action_ladder` and `::test_a_high_risk_patient_gets_null_actions_not_an_empty_list` keep it `null` rather than `[]`, `::test_the_interpretation_claims_no_action_or_category` keeps the sentence free of category language, and `TestEnvelopeShape::test_no_sentinel_band_string_survives` forbids any placeholder band. `guideline.edition = "2023"` is on every payload.

**Amended on the 2026-12-24 verification pass.** The closure had written that "the only corpus statement that conditions an ICD on a predicted 5-year risk belongs to the 2022 VA/SCD guideline, episode `ehac262`", and **this status block repeated that over-breadth** in its item 4 row. The corrected declaration narrows it to what the nodes support:

- `ehad194` *does* condition ICDs on a predicted 5-year risk. `fig_ehad194-f16` ("Figure 16 of the 2023 ESC Guidelines for the management of cardiomyopathies") routes 5-year risk ">=4 to <6%" to "ICD (Class IIb)" and ">=6%" to "ICD (Class IIa)"; `chk_068_05_0e064e24` restates the 10% rule inside the same episode. Those are **HCM Risk-SCD's** numbers and a generic DCM threshold, not this calculator's output.
- What stays true, and is what the module now says: "No ehad194 node attaches a class-graded action to a threshold of this calculator's output", and the only recommendation-grade statement keyed to a threshold of a laminopathy calculator's own output is `chk_049_06_73aaf57c` in `ehac262`.

The audit's own §5 sentence — "ESC's action ('ICD should be considered', Class IIa Level C via ILT26) keys on genotype, LVEF and risk factors — not on the score" — is unaffected, and `TestThresholdGapDisclosure::test_the_message_says_which_guideline_the_10_percent_rule_is_from` still pins which guideline the 10% rule belongs to. Withdrawal of the 5.0 / 15.01 ladders is untouched.
