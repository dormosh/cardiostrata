# Grounding audit — `score2_diabetes`
**Declared episode**: `ehad192` (2023 ESC CVD in patients with diabetes) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="chk_028_03_7883376e"  bands="tbl_ehad192-T7"
recommendation="tbl_ehad192-T3 (Class I, Level B)"      # Table 3 = "New recommendations" — a change table
measure ascvd_risk_10y  BandLadder: low/None · moderate/5.0 · high/10.0 · very_high/20.0
```
Citations: `tbl_ehad192-T7` = **Table 7 — "Cardiovascular risk categories in type 2 diabetes"** (§4.1.1); `tbl_ehad192-T3` = **Table 3 — "New recommendations"** (§2.2 *What is new*).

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
