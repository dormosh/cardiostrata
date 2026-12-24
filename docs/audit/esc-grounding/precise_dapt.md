# Grounding audit — `precise_dapt`
**Declared episode**: `ehx419` (2017 ESC focused update on DAPT) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehx419-T3"  bands="tbl_ehx419-T3"  recommendation="tbl_ehx419-T7 (Class IIb, Level A)"
measure precise_dapt_points  BandLadder: non_high_bleeding_risk/None · high_bleeding_risk/25
  Action(at_least=25, "short DAPT (3-6 months)", source="tbl_ehx419-T3")
```
Citation: `tbl_ehx419-T3` = **Table 3 — "Risk scores validated for dual antiplatelet therapy duration decision-making"** (§3.5).

## 2. Aliases searched
`PRECISE-DAPT`, `short DAPT`, `high bleeding risk`, `bleeding risk score`.

## 3. Mentions found — Table 3, verbatim rows
> **Time of use** — "At the time of coronary stenting"
> **DAPT duration strategies assessed** — "**Short DAPT (3–6 months)** vs. Standard/long DAPT (12–24 months)"
> **Score range** — "0 to 100 points"
> **Decision making cut-off suggested** — "**Score ≥25 → Short DAPT; Score <25 → Standard/long DAPT**"
> **Calculator** — "www.precisedaptscore.com"

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `definition=T3` | **Correct** | Table 3 defines the instrument, its variables, range and calculator URL |
| `bands=T3` | **Correct** | the cut-off is printed in the table itself |
| ladder `high_bleeding_risk/25` | **FULLY GROUNDED** | "Score ≥25" verbatim; `at_least=25` exact on the integer grid |
| band label `non_high_bleeding_risk` | **Calculator-authored** | ESC's vocabulary is the *strategy* ("Standard/long DAPT"), not a bleeding-risk category name. Harmless, but it is not ESC's word |
| `Action(25, "short DAPT (3-6 months)")` | **FULLY GROUNDED** | "Score ≥25 → Short DAPT" plus the "Short DAPT (3–6 months)" definition, both in Table 3 |
| class/level on the action | **None to carry** | Table 3 is a decision-support table with no class/level. The graded guidance is in Table 7 |
| `recommendation=T7 (Class IIb, Level A)` | **Plausible, not re-verified** | Table 7 = "Use of risk scores as guidance for the duration of dual antiplatelet therapy"; not opened in this pass |
| **currency** | **Unflagged** | 2017 focused update; the 2023 ACS guideline (`ehad191`) is the current ESC DAPT-duration framework |

**Table-structure caveat.** Table 3 is a two-column comparison (PRECISE-DAPT vs DAPT score) flattened by the scraper into label/value rows, so some cells sit ambiguously between the two instruments — e.g. "Score Points: 0 to 30 (in increments of 2)" appears in a row whose value column is otherwise PRECISE-DAPT content, while PRECISE-DAPT's own range is given as 0–100. The ≥25 cut-off is unambiguous, but any future automated threshold extraction from this table must not assume column alignment.

## 5. Risk meaning vs recommended action
**Meaning.** PRECISE-DAPT (0–100) estimates bleeding risk at the time of coronary stenting. ESC publishes one boundary: ≥25 high bleeding risk.

**Action.** Directly conditioned on the score: ≥25 → short DAPT (3–6 months); <25 → standard/long DAPT (12–24 months). This is one of the few places ESC states a decision rule for a score in a table rather than in a graded recommendation.

## 6. Recommendations (not implemented)
1. No grounding defect found. This calculator and `score2_op` are the corpus's cleanest band-plus-action pairs.
2. Add a currency signal for the 2017 edition.
3. Consider whether the `<25 → standard/long DAPT` half should be surfaced; the escalation-only ladder cannot carry it.

## 7. Search trail
`get_node` on `tbl_ehx419-T3` (all rows + footnotes). Table 7 not opened. Negative: no PRECISE-DAPT class/level attached to the ≥25 rule in Table 3.
