# Grounding audit — `score2`
**Declared episode**: `ehab484` (2021 ESC Guidelines on cardiovascular disease prevention in clinical practice) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="chk_019_05_4691d189"  bands="tbl_ehab484-T5"  recommendation="tbl_ehab484-T23 (Class I, Level B)"
measure cvd_risk_10y  precision=2  bands=ByInput(field="age")
  bucket under_50 :  low_to_moderate/None · high/2.5 · very_high/7.5
  bucket age_50_69:  low_to_moderate/None · high/5.0 · very_high/10.0
  actions: not declared (null)
```
Citations: `tbl_ehab484-T5` = **Table 5 — "CVD risk categories based on SCORE2 and SCORE2-OP in apparently healthy people according to age"**; `tbl_ehab484-T23` = **Table 23 — "Recommendations for CVD risk estimation"** (both §3.2.3).

## 2. Aliases searched
`SCORE2`, `Systematic/Systemic Coronary Risk Estimation 2`, `SCORE2-OP`, `CVD risk categories`, `risk classification`.

## 3. Mentions found

**(a) Table 5 — BAND SOURCE, current. Prints the cut-offs by age band.**
| Age | Low-to-moderate | High | Very high |
|---|---|---|---|
| **<50 years** | **<2.5%** | **2.5 to <7.5%** | **≥7.5%** |
| **50–69 years** | **<5%** | **5 to <10%** | **≥10%** |
| ≥70 years | <7.5% | 7.5 to <15% | ≥15% |

Column headers carry the actions: *"risk factor treatment generally not recommended"* / *"risk factor treatment should be considered"* / *"risk factor treatment generally recommended"*.

**(b) Table 23 — ACTION AT A THRESHOLD, with class, level and per-age-band numbers.**
> "Treatment of ASCVD risk factors **is recommended** in apparently healthy people… at **very high CVD risk (SCORE2 ≥7.5% for age under 50; SCORE2 ≥10% for age 50–69; SCORE2-OP ≥15% for age ≥70 years)**" — **Class I, Level C**
> "Treatment of ASCVD risk factors **should be considered**… at **high CVD risk (SCORE2 2.5 to <7.5% for age under 50; SCORE2 5 to <10% for age 50–69; SCORE2-OP 7.5 to <15% for age ≥70 years)**, taking CVD risk modifiers, lifetime risk and treatment benefit, and patient preferences into account." — **Class IIa, Level C**
> "In apparently healthy people **<70 years**… estimation of 10-year fatal and non-fatal CVD risk **with SCORE2 is recommended**." — **Class I, Level B**

**(c) §3.2.3 context — score-limitation statement.**
> "However, we recommend **cautious use of these calculators**, since both are based on older cohort data (Figure `ehab484-F8`)."

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehab484` | **Correct** | SCORE2 is defined and recommended here |
| `bands=tbl_ehab484-T5` | **Correct** | Table 5 is the category table |
| `ByInput` bucket `under_50` → 2.5 / 7.5 | **FULLY GROUNDED** | Table 5 row "<50 years": 2.5 to <7.5% / ≥7.5% |
| `ByInput` bucket `age_50_69` → 5.0 / 10.0 | **FULLY GROUNDED** | Table 5 row "50–69 years": 5 to <10% / ≥10% |
| `recommendation=T23 (Class I, Level B)` | **Correct** | matches the "<70 years… SCORE2 is recommended" row exactly |
| `actions` undeclared (null) | **Correct decision, and the module documents it** | lines 246–254: T23 attaches treatment to these thresholds, but the floors differ by age band and `MeasureSpec.actions` is one flat ladder, so declaring them would attach the wrong threshold to the wrong patient |
| class/level | **Available and not carried** | Class I/C and Class IIa/C are printed in Table 23 |

## 5. Risk meaning vs recommended action
**Meaning.** SCORE2 estimates 10-year fatal and non-fatal CVD risk in apparently healthy people <70 years without established ASCVD, DM, CKD or genetic lipid/BP disorders. ESC publishes age-specific category boundaries (Table 5) and warns that the calculators rest on older cohort data.

**Action.** Two ESC recommendations are conditioned on the score value, with explicit per-age-band thresholds and classes (Table 23). The bands are fully expressible; the actions are not, because the action ladder is flat.

## 6. Recommendations (not implemented)
1. **This is the corpus's best case for closing ADR-0004 known gap 2.** Table 23 states one recommendation with one class/level and *three* thresholds in a single row. A bucket-keyed action ladder is not strictly required — what is needed is an `Action` whose `at_least` may vary by the same `ByInput` bucket that selects the band ladder. That is a small change and would recover two grounded actions here.
2. Carry Class I/Level C and Class IIa/Level C from Table 23.
3. Surface the "cautious use… older cohort data" caveat.

## 7. Search trail
`get_node` on `tbl_ehab484-T5` (full markdown) and `tbl_ehab484-T23` (all 7 rows + footnotes); `list_tables` for `ehab484`. Negative: no age-independent SCORE2 category table; Table 5 is the only band source.

## Status (2026-12-24)

Items 1 and 2 applied — this audit's reading of ADR-0004 known gap 2 is what the new core surface was built around; item 3 was not taken. No band floor moved: `under_50` `low_to_moderate/None · high/2.5 · very_high/7.5`; `age_50_69` `low_to_moderate/None · high/5.0 · very_high/10.0`.

| §6 item | Now |
|---|---|
| 1. An `Action` whose `at_least` varies by the same `ByInput` bucket | **Applied as specified.** `ByInput.ladders` values are `BucketLadder(band=…, actions=…)`: `under_50` declares `2.5 (IIa/C)` and `7.5 (I/C)`, `age_50_69` declares `5.0 (IIa/C)` and `10.0 (I/C)`, all four sourced to `tbl_ehab484-T23` (**Table 23 (Recommendations for CVD risk estimation) of the 2021 ESC Guidelines on cardiovascular disease prevention in clinical practice**). Pinned by `TestAgeKeyedActionLadder::test_each_age_band_declares_its_own_thresholds`, `::test_8_11_percent_at_age_50_crosses_only_the_high_rung` and `::test_the_action_ladder_is_a_ladder_so_crossing_accumulates`. A `ByInput` measure that also declares a flat `actions` list is refused at declaration, so the mis-attachment this audit warned about cannot be written. |
| 2. Carry Class I/Level C and Class IIa/Level C | **Applied**, as `clazz`/`level` on those four actions. The Class I/Level B *estimation* row stays prose in `guideline.recommendation` (`tbl_ehab484-T23 (Class I, Level B)`) — its subject is using the score, not a threshold. |
| 3. Surface the "cautious use of these calculators, since both are based on older cohort data" caveat | **Not applied.** §3.2.3 is cited as `definition` (`chk_019_05_4691d189`), but that sentence — with its cross-reference to the central illustration of the section — appears nowhere in the module, and no warning carries it. |

The rule the escalation ladder cannot hold is stated where the contract can: `description` names the low-to-moderate rung as "where risk factor treatment is generally not recommended - a floor-band statement the action ladder cannot carry". `tests/test_band_action_consistency.py::test_every_action_floor_is_a_band_floor` holds each bucket's action floors on that bucket's band floors, with no excuse for this module. `guideline.edition = "2021"`; `TestEnvelopeShape::test_guideline_cites_the_band_and_recommendation_nodes` pins `tbl_ehab484-T5` and `-T23`.
