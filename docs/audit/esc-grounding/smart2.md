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
