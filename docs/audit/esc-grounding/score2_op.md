# Grounding audit — `score2_op`
**Declared episode**: `ehab484` (2021 ESC CVD prevention) · **Audited**: 2026-10-14
Shares Table 5 and Table 23 with `score2`; see that file for the full quotations.

## 1. What the calculator declares
```
definition="chk_019_05_4691d189"  bands="tbl_ehab484-T5"  recommendation="tbl_ehab484-T23 (Class I, Level B)"
measure cvd_risk_10y  precision=2  BandLadder: low_to_moderate/None · high/7.5 · very_high/15.0
  Action(at_least=7.5,  "treatment of ASCVD risk factors should be considered", source="tbl_ehab484-T23")
  Action(at_least=15.0, "treatment of ASCVD risk factors is recommended",       source="tbl_ehab484-T23")
```

## 2. Aliases searched
`SCORE2-OP`, `SCORE2 OP`, `older persons`, `≥70 years`, `CVD risk categories`.

## 3. Mentions found
**(a) Table 5, row "≥70 years"** — `<7.5%` low-to-moderate · `7.5 to <15%` high · `≥15%` very high.
**(b) Table 23** — "…estimation of 10-year… risk **with SCORE2-OP is recommended**" (**Class I, Level B**); "Treatment of ASCVD risk factors **is recommended**… very high CVD risk (**SCORE2-OP ≥15% for age ≥70 years**)" (**Class I, Level C**); "…**should be considered**… high CVD risk (**SCORE2-OP 7.5 to <15% for age ≥70 years**)" (**Class IIa, Level C**).
**(c) §3.2.3 context** — "cautious use of these calculators, since both are based on older cohort data".

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `bands=tbl_ehab484-T5` | **Correct** | Table 5 covers SCORE2-OP explicitly in its title and third row |
| ladder `7.5` / `15.0` | **FULLY GROUNDED** | Table 5 "≥70 years" row, verbatim |
| `Action(7.5, "…should be considered")` | **FULLY GROUNDED** | Table 23, Class IIa Level C, threshold stated as "SCORE2-OP 7.5 to <15% for age ≥70 years" |
| `Action(15.0, "…is recommended")` | **FULLY GROUNDED** | Table 23, Class I Level C, "SCORE2-OP ≥15% for age ≥70 years" |
| action wording | **Minor drift** | code says "is recommended"; Table 5's column header says "generally recommended". Table 23 says "is recommended", so the code follows the recommendation table — acceptable, but the two ESC tables phrase it differently |
| `recommendation=T23 (Class I, Level B)` | **Correct** | matches the SCORE2-OP estimation row |
| class/level on actions | **Available and not carried** | Class I/C and Class IIa/C printed in Table 23 |

## 5. Risk meaning vs recommended action
**Meaning.** SCORE2-OP estimates 10-year fatal and non-fatal CVD risk in apparently healthy people **≥70 years**. ESC publishes one category row for it (Table 5) with boundaries 7.5% and 15%.

**Action.** Two ESC recommendations are conditioned directly on the score value, with class and level. This calculator's actions are the **best-grounded in the corpus** — the guideline prints the instrument name, the numeric threshold, the action and the grade in one cell.

## 6. Recommendations (not implemented)
1. Carry Class I/Level C and Class IIa/Level C on the two actions.
2. Note the phrasing difference between Table 5 ("generally recommended") and Table 23 ("is recommended") if the action text is ever re-quoted.
3. Contrast with `score2`: identical guideline, identical evidence quality, but no actions — purely because the action ladder is flat. This pair is the clearest demonstration of ADR-0004 known gap 2 costing real clinical content.

## 7. Search trail
`get_node` on `tbl_ehab484-T5` and `tbl_ehab484-T23`; `list_tables` for `ehab484`. Negative: no separate SCORE2-OP category table exists; Table 5 row 3 is the only band source.

## Status (2026-12-24)

Item 1 applied; item 2 not written down; item 3's contrast closed from the other side. Ladder and floors unchanged: `low_to_moderate/None · high/7.5 · very_high/15.0`.

| §6 item | Now |
|---|---|
| 1. Carry Class I/Level C and Class IIa/Level C | **Applied.** `Action(at_least=7.5, "treatment of ASCVD risk factors should be considered", clazz="IIa", level="C")` and `Action(at_least=15.0, "treatment of ASCVD risk factors is recommended", clazz="I", level="C")`, both sourced to `tbl_ehab484-T23` — **Table 23 (Recommendations for CVD risk estimation) of the 2021 ESC Guidelines on cardiovascular disease prevention in clinical practice**. Pinned by `TestEnvelopeShape::test_the_two_published_thresholds_are_declared_as_actions` and `TestActionGrades::test_a_risk_between_the_two_floors_carries_only_the_two_a_rung`. |
| 2. Note the phrasing difference between Table 5 ("generally recommended") and Table 23 ("is recommended") | **Not recorded.** The action text still follows Table 23, which this audit called acceptable; the divergence between the two ESC tables exists only in this file. |
| 3. Contrast with `score2`, where the flat ladder cost real clinical content | **Closed by `90ab472`.** `score2` now declares four bucket-keyed actions — 2.5 and 7.5 under 50, 5.0 and 10.0 at 50-69, IIa/C and I/C — so the pair states the same guidance. ADR-0004 known gap 2 is recorded as closed there; gap 3 stays open and names `score2` among the calculators whose floor-band rules live in `description` instead. |

The audit's §4 note that `recommendation=T23 (Class I, Level B)` matches the estimation row is unchanged: that grade stays prose, because its subject is using the score rather than a threshold a value crosses. `guideline.edition = "2021"`, and `TestEnvelopeShape::test_guideline_cites_the_band_and_recommendation_nodes` pins `tbl_ehab484-T5` and `-T23` as the two nodes this module may cite.
