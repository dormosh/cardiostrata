# Grounding audit — `pah_risk_4strata`
**Declared episode**: `ehac237` (2022 ESC/ERS pulmonary hypertension) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehac237-T18"  bands="tbl_ehac237-T18"
recommendation="fig_ehac237-f9 (Class IIa at intermediate-high or high risk on follow-up assessment;
                no recommendation class assigned to the score itself)"
measure mean_stratum_grade  unit=points  precision=0
  BandLadder: low/None · intermediate_low/2 · intermediate_high/3 · high/4
  Action(at_least=3, "add an intravenous or subcutaneous prostacyclin analogue and/or evaluate for
                      lung transplantation", source="fig_ehac237-f9")
  Action(at_least=4, "listing for lung transplantation", source="tbl_ehac237-T20")
measure estimated_1y_mortality_pct  NOT_APPLICABLE
```
Citations: `tbl_ehac237-T18` = **Table 18 — "Variables used to calculate the simplified four-strata risk-assessment tool"**; `tbl_ehac237-T20` = **Table 20 — "Criteria for lung transplantation and listing in patients with PAH"**; `fig_ehac237-f9` = **Figure 9** treatment algorithm.

## 2. Aliases searched
`four-strata`, `4 strata`, `simplified risk assessment`, `intermediate-low`, `intermediate-high`, `WHO-FC`, `6MWD`, `BNP`, `NT-proBNP`, `lung transplantation listing`.

## 3. Mentions found

**(a) Table 18 — BAND SOURCE, current, and it publishes the scoring rule.**
Header row: `Determinants of prognosis | Low risk | Intermediate-low risk | Intermediate-high risk | High risk`.
First data row: **`Points assigned | 1 | 2 | 3 | 4`**. Variables: WHO-FC (I or II / – / III / IV), 6MWD (>440 / 320–440 / 165–319 / <165 m), BNP or NT-proBNP (<50 & <300 / 50–199 & 300–649 / 200–800 & 650–1100 / >800 & >1100 ng/L).

Footnote 2 (from `structure.footnotes`, not searchable):
> **"Risk is calculated by dividing the sum of all grades by the number of variables and rounding to the next integer."**

Footnote 3: "WHO-FC I and II are assigned 1 point as both are associated with good long-term survival."

**(b) Figure 9 — ACTION AT A THRESHOLD, keyed on stratum name.**
> "Risk (4 strata) (Table I8) — *Low* → Continue initial therapy **(Class I)**; *Intermediate-low* → Add PRA **(Class IIa)** OR Switch from PDE5i to sGCs **(Class IIb)**; *Intermediate-high or high* → Add i.v. or s.c. PCA and/or evaluate for lung transplantation **(Class IIa)**"

**(c) Table 20 — ACTION AT A THRESHOLD, but for the ESC/ERS stratum, not a number.**
> Listing: "**ESC/ERS high risk** or REVEAL risk score >10 on appropriate PAH medication, usually including i.v. or s.c. prostacyclin analogues"
> Referral: "ESC/ERS intermediate–high or high risk or REVEAL risk score >7…"

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehac237` | **Correct** | model defined and used in §6.2.7 and §6.3.4 |
| `definition=T18` | **Correct** | Table 18 *is* the tool |
| `bands=T18` | **Correct** | prints the four strata, the point values, and the combination rule |
| ladder `2 / 3 / 4` | **FULLY GROUNDED** | points 1/2/3/4 assigned in the table; footnote 2 gives mean→integer; so mean 2 = intermediate-low, 3 = intermediate-high, 4 = high, exactly the code's rungs |
| `Action(at_least=3, …)` from Figure 9 | **Grounded** | Figure 9 attaches "Add i.v. or s.c. PCA and/or evaluate for lung transplantation" to *Intermediate-high or high*; mean 3 = intermediate-high |
| `Action(at_least=4, "listing…")` from Table 20 | **Grounded by one inference step** | Table 20 conditions listing on "**ESC/ERS high risk**", not on a score of 4. The equation mean 4 = high is Table 18's rule, so the chain holds — but the guideline text never says "four-strata score ≥4" |
| class/level | **Absent from payload** | Figure 9 prints Class I / IIa / IIb; Table 20 prints none |
| `estimated_1y_mortality_pct` NOT_APPLICABLE | **Correct** | the four-strata table publishes no mortality percentages |

## 5. Risk meaning vs recommended action
**Meaning.** The four-strata tool is genuinely arithmetic: each of three variables scores 1–4, the mean is rounded to the next integer, and that integer *is* the stratum. Unlike the three-strata model, ESC publishes the points and the combination rule. No mortality percentages are attached to the four strata.

**Action.** Figure 9 gives the follow-up escalation ladder with classes; Table 20 gives transplant referral and listing. Both key on the **stratum label**, which the calculator reaches through a published equation — so the numeric thresholds here are derived from guideline arithmetic rather than invented.

## 6. Recommendations (not implemented)
1. This calculator is the corpus's best example of a numeric ladder that **is** ESC-derived; use it as the reference case when deciding how to treat `pah_risk_3strata`'s unsourced floors.
2. Record the one-inference-step for the listing action (Table 20 says "high risk", the code says mean ≥4) so a reader can follow the chain.
3. Carry Class IIa on the escalation action; the Class I / IIa / IIb branches for low / intermediate-low / intermediate-high are not expressible in an escalation-only ladder.

## 7. Search trail
`get_node` on T18 (all footnotes), T20 (all rows), Figure 9 (caption + structured flow); searches for four-strata wording and the derivation rule. Table 20's ">7 / >10" belong to **REVEAL**, not to the ESC/ERS four-strata tool — the ESC/ERS column of that table is stated as stratum names only.

## Status (2026-12-24)

Item 1 respected; items 2 and 3 applied. No rung moved: `low/None · intermediate_low/2 · intermediate_high/3 · high/4`, both actions on their existing floors.

| §6 item | Now |
|---|---|
| 1. Use this as the reference case for `pah_risk_3strata` | **Applied that way.** The 2/3/4 rungs were left exactly as the audit read them, and the sibling module now names its own floors as the SPAHR adaptation rather than borrowing this one's authority. |
| 2. Record the one-inference step for the listing action | **Applied in the module comment above the declaration**, and enforced structurally: `tests/test_band_action_consistency.py::test_every_action_floor_is_a_band_floor` accepts only one excuse corpus-wide (`reveal2`), so 3 and 4 here must be this ladder's own floors, which Table 18's points row and footnote 2 make them. |
| 3. Carry Class IIa on the escalation action | **Applied.** `Action(at_least=3.0, …, clazz="IIa", source="fig_ehac237-f9")`; `Action(at_least=4.0, "listing for lung transplantation", source="tbl_ehac237-T20")` keeps `clazz` null because Table 20 prints no grade. The Class I / IIa / IIb follow-up branches for low and intermediate-low are stated in `guideline.recommendation`, not forced into an escalation ladder. |

The audit's `estimated_1y_mortality_pct = NOT_APPLICABLE` verdict was re-checked rather than inherited: a sweep of `ehac237` §6.2.7 found the four-strata mortality figures as **overlapping observed ranges** (0-3, 2-7, 9-19, >20%), which cannot form a ladder, and Table 18 prints no mortality column; the measure stays `NotApplicable` with that trail in the module. `guideline.edition = "2022"` on every payload, `TestMeasureDeclarations::test_guideline_is_anchored_to_table_18` pins the node pair, and the standing `guideline_gap` still discloses that §6.2.7's four observed rates overlap between strata — `TestMortalityRangeOverlap::test_intermediate_low_discloses_the_overlap`.
