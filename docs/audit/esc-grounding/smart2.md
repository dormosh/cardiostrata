# Grounding audit — `smart2`
**Declared episode**: `ehag098` (2026 ESC CVD and CKD) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehag098-T4"  bands: not declared  recommendation="tbl_ehag098-ILT7 (Class I, Level B)"
ten measures, all NoBandsPublished (recurrent MI/stroke/CV death, major ischaemic events,
  HF admission/death, CHF, all-cause mortality, dementia, Parkinsonism, fracture, amputation)
```
Citations: `tbl_ehag098-T4` = **Table 4 — "Scores for estimating risk of cardiovascular disease incorporating estimated glomerular filtration rate"**; `tbl_ehag098-ILT7` = **Recommendation Table 7 — "Recommendations for assessing cardiovascular risk in chronic kidney disease"** (§4.2.1).

## 2. Aliases searched
`SMART2`, `SMART2-HF`, `SMART score`, `Secondary Manifestations of ARTerial disease`, `recurrent vascular events`.

## 3. Mentions found — Recommendation Table 7, verbatim
> "Where available, risk scores incorporating eGFR and albuminuria are recommended for cardiovascular risk assessment in patients with CKD…" — **Class I, Level B**
> "When an accurate estimation of an individual's absolute risk is required, **the use of the SMART2 risk score is recommended in patients who have CKD and pre-existing atherosclerotic vascular disease to estimate the risk of recurrent vascular events.**" — **Class I, Level B**

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehag098` | **Correct** | SMART2 is named and graded here |
| `recommendation=ILT7 (Class I, Level B)` | **FULLY CORRECT** | the last row of Recommendation Table 7 states exactly this class and level |
| nature of that recommendation | **Tool endorsement, but graded** | the recommendation is to *use the score*, conditioned on CKD **and** pre-existing ASCVD — **not on any SMART2 value** |
| `bands` not declared + 10 `NoBandsPublished` | **Correct** | no node in `ehag098` prints SMART2 strata for any outcome |
| no actions | **Correct** | no ESC action is conditioned on a SMART2 value |
| `definition=T4` | **Correct** | Table 4 is the comparison of eGFR-incorporating equations |

## 5. Risk meaning vs recommended action
**Meaning.** SMART2 estimates 10-year risk of recurrent vascular events and a range of non-vascular outcomes in people with established ASCVD. ESC publishes no categories for any of them.

**Action.** ESC recommends using it in CKD + ASCVD (Class I, Level B). Nothing keys to a score value.

## 6. Recommendations (not implemented)
1. **Refine the taxonomy finding:** "tool endorsement only" is not the same as "ungraded". Here the endorsement carries Class I, Level B. The report's category should record the grade of the endorsement separately from whether any action is value-conditioned.
2. Correctly declared throughout — no defect found.
3. Contrast with `smart` (2021 prevention guideline, SMART original, *no* class): the same instrument family, one graded and one not, in different episodes.

## 7. Search trail
`get_node` on `tbl_ehag098-ILT7` (all 6 rows) and §4.2.1 chunks. Negative: no SMART2 strata or value-conditioned action in any of the 42 episodes.

## Status (2026-12-24)

§6 found no defect and the declarations are unchanged in substance: `definition="tbl_ehag098-T4"`, `recommendation="tbl_ehag098-ILT7 (Class I, Level B)"`, ten measures `NoBandsPublished`, no actions.

| §6 item | Now |
|---|---|
| 1. Record the grade of the endorsement separately from value-conditioning | **Applied by the shape the declarations already force.** `tbl_ehag098-ILT7` — **Recommendation Table 7 of the 2026 ESC Guidelines for the management of cardiovascular disease and chronic kidney disease** — is a Class I/Level B instruction to *use* the score, and every measure's `actions` is null: graded endorsement, no graded threshold. `TestMeasureDeclarations::test_all_ten_share_one_unbanded_reason` and `::test_no_measure_declares_actions` keep the two halves from collapsing into each other. |
| 2. Correctly declared throughout | **Held.** Both nodes are in the declared episode, so the cross-episode guard that fired on `score2_hf`, `smart2_hf` and `life_preserved` has nothing to name here; `TestMeasureDeclarations::test_guideline_is_anchored_to_the_ckd_episode` pins the anchor and `TestNoBandsPublished::test_no_measure_is_ever_banded` the nulls. |
| 3. Contrast with `smart` | **Held**, and now visible on the result: `guideline.edition` reads "2026" here, "2021" there. |

One addition the audit did not ask for and does not contradict: the shared unbanded reason now names the paper's own numbers and denies their category status — "the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata" — so a caller who finds 15-30% in the publication is told those are not bands. `TestNoBandsPublished::test_one_standing_warning_naming_all_ten_keys` keeps all ten horizons named.
