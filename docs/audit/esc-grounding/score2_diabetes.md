# Grounding audit — `score2_diabetes`
**Declared episode**: `ehad192` (2023 ESC CVD in patients with diabetes) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="chk_028_03_7883376e"  bands="tbl_ehad192-T7"
recommendation="tbl_ehad192-T3 (Class I, Level B)"      # Table 3 = "New recommendations" — a change table
measure ~~ascvd_risk_10y~~  BandLadder: low/None · moderate/5.0 · high/10.0 · very_high/20.0   # key wrong: the module declares cvd_risk_10y
```
Citations: `tbl_ehad192-T7` = **Table 7 — "Cardiovascular risk categories in type 2 diabetes"** (§4.1.1); `tbl_ehad192-T3` = **Table 3 — "New recommendations"** (§2.2 *What is new*).

**§1 correction (2026-12-24).** The struck key is the audit's error, not the module's: the measure has been declared `cvd_risk_10y` in `cardioriskmcp/calculators/score2_diabetes.py` since before this audit, and `ascvd_risk_10y` has never appeared in that file (`git log -S 'ascvd_risk_10y' -- cardioriskmcp/calculators/score2_diabetes.py` returns nothing). The four floors and their Table 7 provenance are correct as recorded above.

## 2. Aliases searched
`SCORE2-Diabetes`, `SCORE2 Diabetes`, `type 2 diabetes risk categories`, `T2DM CVD risk`.

## 3. Mentions found

**(a) Table 7 — BAND SOURCE, current, exact.**
> Very high CV risk — "…10-year CVD risk **≥20%** using SCORE2-Diabetes"
> High CV risk — "…10-year CVD risk **10 to <20%** using SCORE2-Diabetes"
> Moderate CV risk — "…10-year CVD risk **5 to <10%** using SCORE2-Diabetes"
> Low CV risk — "…10-year CVD risk **<5%** using SCORE2-Diabetes"
Footnote defines severe TOD (eGFR <45, or eGFR 45–59 with microalbuminuria, or UACR >300, or microvascular disease at ≥3 sites).

**(b) `ehag098` (2026 CKD) Recommendation Table 7 — a second, current recommendation.**
> "When an accurate estimation of an individual's absolute risk is required, **the use of the SCORE2-Diabetes risk score is recommended in patients with both CKD and type 2 diabetes but without symptomatic ASCVD** to estimate 10-year ASCVD risk." — **Class I, Level B**

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `bands=tbl_ehad192-T7` | **Correct** | Table 7 is the category table |
| ladder `5.0 / 10.0 / 20.0` | **FULLY GROUNDED** | all three boundaries printed verbatim, and the four band names match ESC's own (low / moderate / high / very high) |
| `recommendation=tbl_ehad192-T3` | **WRONG NODE — a change table** | Table 3 is titled "New recommendations" and sits under §2.2 *What is new*. Same defect class as `euroscore_ii.bands` and `grace2.recommendation`. The live recommendation is in the §4.1.1 recommendation table, and a second one exists in `ehag098` Recommendation Table 7 (Class I, Level B) |
| "(Class I, Level B)" | **Plausibly right grade, wrong source** | the Class I/B pairing matches the `ehag098` row; it should be re-sourced to a current recommendation table in `ehad192` |
| `definition=chk_028_03_7883376e` | **Plausible** | chunk opens with the `[ehad192-f3]` marker and discusses SCORE2-Diabetes integration |
| no actions | **Gap worth checking** | Table 7's categories feed the guideline's treatment-intensity logic; whether a value-conditioned action exists was not resolved in this pass |

## 5. Risk meaning vs recommended action
**Meaning.** SCORE2-Diabetes estimates 10-year ASCVD risk in T2DM without established ASCVD. ESC publishes a complete four-category table with explicit percentages, and states a key limitation: **no albuminuria term**, because it was unavailable in the development and validation cohorts (`ehag098` §4.2.1).

**Action.** ESC recommends *using* the score in CKD + T2DM (Class I, Level B in `ehag098`). Risk categories are defined; whether a treatment action is keyed to a specific percentage needs one more step.

## 6. Recommendations (not implemented)
1. **Re-source `recommendation` away from the change table** to the current §4.1.1 recommendation table, and consider adding the `ehag098` Class I/B row as a second, cross-episode anchor.
2. Surface the albuminuria limitation — ESC states it plainly and it materially affects use in CKD.
3. Bands are exemplary: four rungs, ESC's own names, ESC's own numbers. Use as a template.

## 7. Search trail
`get_node` on `tbl_ehad192-T7` (all rows + footnotes); `ehag098` §4.2.1 and Recommendation Table 7 read in full. Phase 0 gate independently flagged `T3` as a "New recommendations" change table.

## Status (2026-12-24)

Item 1 applied in both halves; item 2 not taken; item 3's verdict held. Ladder untouched: `low/None · moderate/5.0 · high/10.0 · very_high/20.0`.

| §6 item | Now |
|---|---|
| 1. Re-source `recommendation` off the change table; consider the `ehag098` row as a second anchor | **Applied.** `recommendation="tbl_ehad192-T12 (Class I, Level B: estimate 10-year CVD risk via SCORE2-Diabetes in T2DM without symptomatic ASCVD or severe TOD; the row is absent from tbl_ehad192-ILT2); tbl_ehag098-ILT7 (Class I, Level B in CKD without symptomatic ASCVD)"` — **Table 12 ('What to do' and 'What not to do') of the 2023 ESC Guidelines for the management of cardiovascular disease in patients with diabetes**, with its absence from Recommendation Table 2 recorded so the next reader does not hunt for it there, plus the 2026 CKD anchor written with its episode: **Recommendation Table 7 of the 2026 ESC Guidelines for the management of cardiovascular disease and chronic kidney disease**. `tbl_ehad192-T3` is no longer cited anywhere, and `tests/test_core_citations.py::test_a_change_table_citation_names_its_column` / `::test_change_tables_are_never_action_sources` keep it out. Pinned by `TestEnvelopeShape::test_guideline_cites_the_band_node_the_audit_left_open`. |
| 2. Surface the albuminuria limitation | **Not applied.** Neither the module nor the envelope says that SCORE2-Diabetes carries no albuminuria term because it was unavailable in the development and validation cohorts; that statement is `ehag098` §4.2.1, which this module does not cite. |
| 3. Bands as the template | **Held.** `bands="tbl_ehad192-T7"` — **Table 7 (Cardiovascular risk categories in type 2 diabetes)** — four rungs, ESC's names, ESC's numbers. |

The audit's "plausible" on `definition` is settled by rendering: `chk_028_03_7883376e` prints as **Section 4.1.2. SCORE2-Diabetes: estimating 10-year cardiovascular disease risk in the 2023 ESC Guidelines for the management of cardiovascular disease in patients with diabetes**, the section behind the figure marker the audit read. The open action question is answered in the negative — `actions` stays null with the reason recorded ("no action is conditional on") in `tests/test_band_action_consistency.py`, and `TestEnvelopeShape::test_the_measure_declares_no_actions` keeps it. `guideline.edition = "2023"`.

Note on §1: the measure is `cvd_risk_10y`, not `ascvd_risk_10y`; that key has been the module's since before the audit.

**Recorded on the 2026-12-24 verification pass — a defect neither audit nor status block caught.** Two claims in the module contradicted the guideline the module cites, and the closure fixed both in the code:

- The docstring and `description` attributed the score to **"ESC 2021"** — the pre-correction `description` read "estimates 10-year cardiovascular risk per ESC 2021 guidelines for European patients aged 18-69 with diabetes". Every node this module cites is `ehad192` (2023 diabetes) or `ehag098` (2026 CKD). `description` now reads: "as recommended by the 2023 ESC diabetes guideline, which states the eligible population as adults aged 40-69 without ASCVD or severe target-organ damage."
- The accepted age range is 18-69, while `ehad192` `chk_028_02_703db497` gives the recommended population as "individuals with T2DM aged 40–69 years without ASCVD or severe TOD". That scope node is now declared in `guideline.recommendation` ("the guideline's own scope sentence"), and a call for someone under 40 still returns the estimate but carries `extrapolated_predictor` — "This calculator also accepts ages 18-39, where no ESC guideline recommends the model". Pinned by `TestGuidelineAgeScope::test_a_patient_below_the_endorsed_age_is_flagged`, `::test_the_estimate_is_still_returned_for_that_patient`, `::test_no_scope_warning_inside_the_endorsed_range` and `::test_the_endorsed_range_is_cited_where_a_reader_checks_it`.

**This status block did not flag either contradiction.** It recorded `guideline.edition = "2023"` without noticing that the module's prose said 2021 beside it, and it passed over the 18-69 acceptance range as unremarkable. The audit itself is clean on both counts: §1 records only the guideline fields and the four-rung ladder, and §3-§5 read nothing but `ehad192` and `ehag098`. So the defect sat in the module's wording and in this block's silence, not in any verdict — the edition recommending SCORE2-Diabetes is the 2023 diabetes guideline, not the 2021 prevention guideline whose SCORE2 family the score extends.
