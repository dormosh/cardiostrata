# Grounding audit — `pln_risk`
**Declared episode**: `ehad194` (2023 ESC cardiomyopathies) · **Audited**: 2026-10-14
Shares its evidence base with `lmna_risk_vta`; see that file for the §7.3.5 and §7.2.5 quotations.

## 1. What the calculator declares
```
definition="tbl_ehad194-T21"
bands="Verstraelen TE, et al. Prediction of ventricular arrhythmia in phospholamban p.Arg14del
       mutation carriers - reaching the frontiers of individual risk prediction. Eur Heart J.
       2021;42:2047-2059."
recommendation="tbl_ehad194-ILT26 (Class IIa, Level C): an ICD should be considered in patients with
       NDLVC with a genotype associated with high SCD risk and LVEF >35% …"
measure arrhythmic_event_risk_5y  precision=2
  BandLadder: low/None · intermediate/5.0 · high/15.01
  actions = None
```

## 2. Aliases searched
`PLN`, `phospholamban`, `p.Arg14del`, `plnriskcalculator`, `variant-specific risk`, `arrhythmic event`.

## 3. Mentions found

**(a) §7.3.5, `chk_074_02_2ac60757` — TOOL ENDORSEMENT WITH AN ACTION.**
> "For some high-risk genotypes (e.g. LMNA …), gene-specific (**or, in the case of the PLN p.Arg14del variant, variant-specific [https://plnriskcalculator.shinyapps.io/final_shiny]**) risk-prediction scores have been developed… **Where such scores are available, they should be used to guide primary prevention ICD implantation (`ehad194-F12`).**"

ESC names the PLN calculator **by URL** and calls it *variant-specific* — a distinction the guideline draws deliberately, since PLN is the only variant-level score among the genotype-level ones.

**(b) §7.3.5, `chk_074_02` lead-in — why a gene-specific score exists.**
> "…patients harbouring variants in **PLN**, TMEM43, DES, DSP, LMNA, FLNC (truncating variants), and RBM20 [have] a substantially higher rate of major arrhythmic events than other causes **regardless of LVEF**."

**(c) `tbl_ehad194-T21` — "High-risk genotypes and associated predictors of sudden cardiac death"** (§7.3.1).

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehad194` | **Correct** | named with its URL in §7.3.5 |
| `definition=tbl_ehad194-T21` | **Plausible** | Table 21 covers high-risk genotypes; the naming sentence is §7.3.5 |
| `bands="Verstraelen TE, et al. …Eur Heart J. 2021…"` | **INVALID — not a node id** | PubMed citation in a node-id field; unresolvable in the Phase 0 gate. The ladder names no ESC source |
| ladder `5.0` / `15.01` | **NOT GROUNDED in ESC** | identical floors to `lmna_risk_vta`, which is itself a flag: two different instruments from two different papers carrying the same published strata suggests the floors were copied rather than sourced. No `ehad194` node prints PLN boundaries |
| `recommendation=tbl_ehad194-ILT26 (Class IIa, Level C)` | **Correct for the genotype rule**, not conditioned on a PLN value | ILT26 keys on genotype + LVEF >35% + additional risk factors |
| `actions = None` | **Correct outcome, under-explained** | no ESC action conditioned on this score's value |
| missing citation | **Gap** | §7.3.5's instruction and ~~**Figure 12**~~ `fig_ehad194-f17` are uncited — the body-text marker `(ehad194-F12)` does not resolve to `fig_ehad194-f12`, which is the LVOTO assessment protocol |

## 5. Risk meaning vs recommended action
**Meaning.** The PLN risk model predicts 5-year arrhythmic event risk in PLN p.Arg14del carriers. ESC treats it as the variant-specific score in a genotype-level field, and states that PLN carriers have elevated arrhythmic risk **regardless of LVEF** — which is itself a stratification claim independent of the calculator. **ESC publishes no strata for the score.**

**Action.** ESC's Class IIa Level C ICD recommendation keys on genotype, LVEF and risk factors, not on a PLN score value.

## 6. Recommendations (not implemented)
1. **Fix the invalid `bands` field** — same defect as `lmna_risk_vta`.
2. Investigate the **identical 5.0 / 15.01 floors across two unrelated instruments**. If neither is ESC-sourced, the coincidence is evidence of copy-paste rather than two independent publications agreeing.
3. ~~Cite §7.3.5 and Figure 12;~~ **Done 2026-12-24** — `guideline.recommendation` quotes `chk_074_02_2ac60757` and cites `fig_ehad194-f17`, the figure that cross-reference resolves to ("Implantation of implantable cardioverter defibrillators in patients with dilated cardiomyopathy or non-dilated left ventricular cardiomyopathy flowchart"); ~~record the "regardless of LVEF" statement as ESC's own risk claim about PLN carriers.~~ **Not done** — that sentence sits in the same chunk, quoted only in part.
4. Classify as **tool endorsement only**.

## 7. Search trail
Searches across `ehad194` for PLN, phospholamban, p.Arg14del and the calculator URL; Phase 0 gate confirms the `bands` string resolves to no node. **Negative:** no PLN strata, class/level, or value-conditioned action anywhere in the corpus.

## Status (2026-12-24)

Items 1, 3 and 4 applied (item 3 in part, as marked above); item 2 answered. This is the second calculator whose **bands were withdrawn**: the `5.0 / 15.01` ladder is deleted and `arrhythmic_event_risk_5y` is `NoBandsPublished`. The predicted percentage is unchanged; `band` is null on every call.

| §6 item | Now |
|---|---|
| 1. Fix the invalid `bands` field | **Applied by withdrawal.** `guideline.bands` is null; the measure's `NoBandsPublished` reason is "the 2023 ESC cardiomyopathy guideline names this calculator and says such scores should be used to guide primary prevention ICD implantation, and discusses thresholds for the sibling LMNA score - a 10% 5-year risk and a >=7% predicted 5-year risk that validation found overestimating arrhythmic risk - but never publishes risk categories for PLN". The Verstraelen paper now appears only in `primary_publication`. `tests/test_core_citations.py::test_a_citation_field_names_a_node` rejects a publication string in a citation field, and `TestEnvelopeShape::test_no_sentinel_band_string_survives` forbids a placeholder band. |
| 2. Investigate the identical 5.0 / 15.01 floors | **Confirmed, and both withdrawn.** `90ab472` deleted this ladder and `lmna_risk_vta`'s in one commit: the floors were the only thing the two modules shared, neither was ESC-sourced, and the note in `lmna_risk_vta.py` claiming a published basis for them went with the ladder. No band-only move is reported because there is no band left to move. |
| 3. Cite §7.3.5 and the figure; record "regardless of LVEF" | **Applied for the citation, not for the claim.** `guideline.recommendation` quotes `chk_074_02_2ac60757` with the PLN-specific clause intact ("or, in the case of the PLN p.Arg14del variant, variant-specific [https://plnriskcalculator.shinyapps.io/final_shiny]"), labels it "an endorsement of using the score, with no class or level attached", and cites `fig_ehad194-f17`. The same chunk's sentence about PLN, TMEM43, DES, DSP, LMNA, FLNC and RBM20 carriers having "a substantially higher rate of major arrhythmic events than other causes regardless of LVEF" is not carried into the declaration. |
| 4. Classify as tool endorsement only | **Applied, and made specific to PLN.** `tbl_ehad194-ILT26` (**Recommendation Table 26 of the 2023 ESC Guidelines for the management of cardiomyopathies**, Class IIa, Level C) is labelled as the genotype rule; `tbl_ehad194-T21` is recorded as listing the score "among the predictors, with no threshold and no class of its own"; and the numeric-ICD-rule claim is narrowed on the result: the episode conditions ICDs on a predicted 5-year risk through `fig_ehad194-f16` ("an HCM patient at >=4 to <6% to 'ICD (Class IIb)' and at >=6% to 'ICD (Class IIa)'"), "but those numbers are HCM Risk-SCD's, not this score's". The only recommendation-grade statement keyed to a threshold of a genetic calculator's own output is quoted from `chk_049_06_73aaf57c` (**Section 7.1.3. Cardiomyopathies in the 2022 ESC Guidelines for the management of patients with ventricular arrhythmias and the prevention of sudden cardiac death**), episode named as `ehac262`, and marked "an LMNA statement, with no PLN equivalent anywhere in the corpus". |

Standing disclosures: `no_published_risk_categories` from the base plus the module's `guideline_gap` — `TestEnvelopeShape::test_only_the_two_standing_disclosures_are_recorded` allows exactly those two. `TestNoPublishedCategories::test_no_call_ever_reports_a_band` and `TestNoActionLadder::test_the_measure_declares_no_action_ladder` hold the withdrawn state. `guideline.edition = "2023"`.

**Amended on the 2026-12-24 verification pass.** The closure's sentence "the only corpus statement that conditions an ICD on a predicted 5-year risk belongs to the 2022 VA/SCD guideline, episode `ehac262`" was over-broad, and **this status block repeated it** in its item 4 row. `ehad194` conditions ICDs on a predicted 5-year risk through `fig_ehad194-f16` — "an HCM patient at >=4 to <6% to 'ICD (Class IIb)' and at >=6% to 'ICD (Class IIa)'" — and `chk_068_05_0e064e24` restates the 10% rule in the same episode; the module now says plainly that "those numbers are HCM Risk-SCD's, not this score's". The surviving narrow claim: no `ehad194` node attaches a class-graded action to a threshold of this calculator's output, and the only recommendation-grade statement keyed to a threshold of a **genetic** calculator's own output is `chk_049_06_73aaf57c` (`ehac262`), which is an LMNA statement with no PLN equivalent.

The audit's §4 verdict rows and its §7 negative ("no PLN strata, class/level, or value-conditioned action anywhere in the corpus") still stand as written; the correction is to the closure's phrasing about the *corpus*, not to the verdict about PLN.
