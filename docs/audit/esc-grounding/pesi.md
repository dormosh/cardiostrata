# Grounding audit — `pesi`

**Declared episode**: `ehz405` (2019 ESC Guidelines for the diagnosis and management of acute pulmonary embolism) · **Audited**: 2026-10-14

---

## 1. What the calculator declares

```python
guideline = Guideline(
    episode="ehz405",
    definition="tbl_ehz405-T7",
    bands="tbl_ehz405-T7",
    recommendation="tbl_ehz405-T18 (Class IIa, Level B)",
)
```

Band ladder (`PESI_LADDER`):

| Band slug | Floor |
|---|---|
| `very_low` | None |
| `low` | 66 |
| `moderate` | 86 |
| `high` | 106 |
| `very_high` | 126 |

**§1 note (corrected 2026-12-24).** That table lists the **calculator's** slugs. Table 7 prints numeral + point range + mortality phrase — "Class IV: 106–125 points high mortality risk (4.0–11.4%)", transcribed correctly in §3(a) — and the module's `published_class` string "Class IV (High Risk)" joins the score's own class name to the guideline's numeral, which the module now labels a normalisation, not a quotation. Reachable totals on the accepted inputs are **18 to 350** points; the "Score ranges from 0 to 220" the module's `description` printed is not a corpus figure and is gone (see the status block).

Actions: **null**. The module docstring records that the only action the episode attaches to a PESI category is at the low-risk end — `tbl_ehz405-T23`, "Carefully selected patients with low-risk PE should be considered for early discharge and continuation of treatment at home" (Class IIa, Level A) — and a ceiling has no `at_least` form.

---

## 2. Aliases searched

`PESI`, `Pulmonary Embolism Severity Index`, `original PESI`, `pesi_points`, `PESI class`, `PESI Class I`, `PESI Class III`, `PESI class III-V`.

Searched: full-text body of all 42 episodes via node graphs; all table markdown and `_extra.json` / `_structured.json` in `ehz405`; figure text in `ehz405`; and global search across all node graphs.

**`PESI` occurs only in `ehz405`** across all 42 episodes. No other ESC guideline mentions the PESI score.

---

## 3. Mentions found

### 3.1 `ehz405` — the declared episode

**(a) Table 7 (`tbl_ehz405-T7`) — BAND SOURCE + DEFINITION, live**

Title: "Original and simplified Pulmonary Embolism Severity Index"
Section path: 5 Assessment of pulmonary embolism severity and the risk of early death > 5.5 Integration of aggravating conditions and comorbidity into risk assessment of acute pulmonary embolism

The table prints the 11 PESI items with their weights and the five risk strata:

> Class I: ≤65 points very low 30 day mortality risk (0–1.6%)
> Class II: 66–85 points low mortality risk (1.7–3.5%)
> Class III: 86–105 points moderate mortality risk (3.2–7.1%)
> Class IV: 106–125 points high mortality risk (4.0–11.4%)
> Class V: >125 points very high mortality risk (10.0–24.5%)

The strata carry a footnote marker 'a' ("Risk strataᵃ"), but the footnote text is not captured in the structured data. The abbreviation footer is "BP = blood pressure; b.p.m. = beats per minute; CI = confidence interval." Category: **band source**.

**(b) §5.5 body text, `chk_045_01_4831f044` — TOOL ENDORSEMENT + score-limitation context**

> "Of the clinical scores integrating PE severity and comorbidity, the Pulmonary Embolism Severity Index (PESI) (Table 7) is the one that has been most extensively validated to date. The principal strength of the PESI lies in the reliable identification of patients at low risk for 30 day mortality (PESI classes I and II). One randomized trial employed a low PESI as the principal inclusion criterion for home treatment of acute PE."

Category: **tool endorsement only** (with a note about the score's strength being at the low-risk end).

**(c) Table 8 (`tbl_ehz405-T8`) — ACTION AT A THRESHOLD (indirect)**

Title: "Classification of pulmonary embolism severity and the risk of early (in-hospital or 30-day) death"
Section path: 5 Assessment of pulmonary embolism severity and the risk of early death > 5.6 Prognostic assessment strategy

Column header: "Clinical parameters of PE severity and/or comorbidity: **PESI class III–V or sPESI ≥1**"

The table uses PESI class III–V (i.e. ≥86 points) as the criterion that separates intermediate-risk from low-risk PE. Category: **action at a threshold** — the classification into high/intermediate/low risk drives management decisions (reperfusion, monitoring, hospitalization, early discharge).

**(d) §5.6 body text, `chk_046_02_c872ba5a` — confirms the Table 8 threshold**

> "Overall, a PESI of class I–II or an sPESI of 0 is a reliable predictor of low-risk PE."

Category: **band source** (confirms the I–II / III–V split at ≤65/66–85 vs ≥86).

**(e) Table 18 (`tbl_ehz405-T18`) — TOOL ENDORSEMENT**

Title: (Recommendations for prognostic assessment)
Section path: 5 Assessment of pulmonary embolism severity and the risk of early death > 5.7 Recommendations for prognostic assessment

> "In patients without haemodynamic instability, use of clinical prediction rules integrating PE severity and comorbidity, preferably the PESI or sPESI, should be considered for risk assessment in the acute phase of PE. 178,226,229" | **IIa** | **B**

Category: **tool endorsement only**. The guideline recommends using PESI/sPESI but does not condition a specific action on a PESI point value in this table.

**(f) Table 18, row 4 — score-limitation statement**

> "Assessment of the RV by imaging methods or laboratory biomarkers should be considered, even in the presence of a low PESI or a negative sPESI. 234" | **IIa** | **B**

Category: **tool endorsement** with a **score-limitation caveat**: a low PESI does not exclude the need for RV assessment.

**(g) Table 16 (`tbl_ehz405-T16`) — HISTORICAL / "What is new"**

Section path: 2 Introduction > 2.2 What is new in the 2019 Guidelines? > 2.2.3 Main new recommendations

> "Assessment of the RV by imaging or laboratory biomarkers should be considered, even in the presence of a low PESI or a sPESI of 0."

Category: **historical / incidental** — this is the "What is new" change table highlighting the new recommendation.

**(h) Figure 6 (`fig_ehz405-f6`) — ACTION AT A THRESHOLD (management algorithm)**

Central Illustration. Risk-adjusted management strategy for acute pulmonary embolism.

> "① CLINICAL SIGNS OF PE SEVERITY, OR SERIOUS COMORBIDITY? PESI Class III-IV or sPESI ≥1ᶜ"

Footnote ᶜ: "Cancer, heart failure and chronic lung disease are included in the PESI and sPESI (Table 7)."

Category: **action at a threshold**. The management algorithm keys the intermediate-vs-low-risk split on "PESI Class III-IV or sPESI ≥1". Note: the figure says "Class III-IV" while Table 8 says "class III–V" — the figure omits Class V because Class V (>125) patients with haemodynamic instability are already routed to "HIGH RISK" at the top of the algorithm.

**(i) §7.2.3 body text, `chk_076_03_fc97a5d1` — TOOL ENDORSEMENT + limitation**

> "The PESI and its simplified form, the sPESI (Table 7), also integrate clinical parameters of PE severity and comorbidity to permit assessment of overall 30 day mortality. Compared with the Hestia criteria, the PESI is more standardized, but it contains a less-comprehensive list of aggravating conditions; moreover, the sPESI excludes all patients with cancer from the low-risk category."

> "The PESI was not primarily developed as a tool to select candidates for home treatment, but it has been used—in combination with additional feasibility criteria—in a trial of 344 patients randomized to inpatient vs. outpatient treatment of PE."

Category: **tool endorsement** with **score-limitation statements**: (1) less-comprehensive list of aggravating conditions vs Hestia; (2) not primarily designed for home-treatment selection.

**(j) Table 23 (`tbl_ehz405-T23`) — ACTION AT A THRESHOLD (ceiling)**

Title: (Recommendations for early discharge and home treatment)
Section path: 6 Treatment in the acute phase > 6.10 Recommendations for early discharge and home treatment

> "Carefully selected patients with low-risk PE should be considered for early discharge and continuation of treatment at home, if proper outpatient care and anticoagulant treatment can be provided." | **IIa** | **A**

Category: **action at a threshold** — but it is a **ceiling** (conditioned on being low-risk, i.e. PESI class I–II / ≤85 points), not a floor. The calculator correctly leaves `actions = null` because the declaration surface has no `at_most` form.

---

## 4. Verdict per declared element

| Declared | Verdict | Evidence |
|---|---|---|
| `episode="ehz405"` | **Correct** | PESI is mentioned only in this episode |
| `definition="tbl_ehz405-T7"` | **Correct** | Table 7 prints the items, weights, and five classes |
| `bands="tbl_ehz405-T7"` | **Correct** | Table 7 is the sole node that prints the five-class ladder |
| `recommendation="tbl_ehz405-T18 (Class IIa, Level B)"` | **Correct node, correct class/level** | Row "use of clinical prediction rules integrating PE severity and comorbidity, preferably the PESI or sPESI, should be considered for risk assessment in the acute phase of PE" — IIa / B |
| Band `low` floor `66` | **Grounded** | Table 7: "Class II: 66–85 points low mortality risk (1.7–3.5%)" |
| Band `moderate` floor `86` | **Grounded** | Table 7: "Class III: 86–105 points moderate mortality risk (3.2–7.1%)" |
| Band `high` floor `106` | **Grounded** | Table 7: "Class IV: 106–125 points high mortality risk (4.0–11.4%)" |
| Band `very_high` floor `126` | **Grounded** | Table 7: "Class V: >125 points very high mortality risk (10.0–24.5%)" |
| `actions = null` | **Correct** | The only PESI-conditioned action (T23 early discharge) is a ceiling at the low-risk end. The intermediate-risk classification (Table 8, Figure 6) keys on "PESI class III–V" (≥86), but the action is "hospitalize/monitor" which is the default, not an `at_least` action the envelope can express. |

### 4.1 Shared citation with `spesi`

Both `pesi` and `spesi` declare `bands="tbl_ehz405-T7"` and `recommendation="tbl_ehz405-T18 (Class IIa, Level B)"`. This is **correct**: Table 7 is titled "Original and simplified Pulmonary Embolism Severity Index" and prints both scores' items, weights, and strata in one table. Table 18's row names both scores ("preferably the PESI or sPESI"). The shared citation is not a mis-citation.

---

## 5. Risk meaning vs recommended action

**What the score means, as published.** PESI predicts **30-day all-cause mortality** in patients with confirmed acute PE. Table 7 publishes five classes with observed mortality rates: Class I (≤65) 0–1.6%, Class II (66–85) 1.7–3.5%, Class III (86–105) 3.2–7.1%, Class IV (106–125) 4.0–11.4%, Class V (>125) 10.0–24.5%. The guideline states the score's "principal strength" is reliable identification of low-risk patients (classes I–II). Two limitation statements exist: (1) the PESI "was not primarily developed as a tool to select candidates for home treatment" (§7.2.3); (2) it "contains a less-comprehensive list of aggravating conditions" compared to the Hestia criteria (§7.2.3).

**What action follows.** In Table 18, the guideline recommends *using* PESI for risk assessment (IIa/B) but does not attach a specific clinical action to a PESI point threshold. The operational threshold appears in Table 8 and Figure 6: "PESI class III–V or sPESI ≥1" separates intermediate-risk from low-risk PE, which drives hospitalization vs. early-discharge decisions. The only explicit recommendation conditioned on a PESI category is T23 (early discharge for low-risk PE, IIa/A) — a ceiling, not a floor.

---

## 6. Recommendations (not implemented)

1. **No changes needed to the declared nodes.** All citations are correct and current.
2. **The `actions = null` is correct.** The T23 early-discharge action is a ceiling (low-risk → discharge), not an `at_least`. If the declaration surface gains an `at_most` form, this action could be attached at floor ≤85 (class I–II).
3. **The Table 8 / Figure 6 threshold (class III–V, i.e. ≥86)** is the operative cut-point for the intermediate-vs-low-risk split. It is not an "action" in the recommendation-table sense, but it is the decision boundary in the management algorithm. Consider documenting it in the module docstring as context for why `moderate` (86) is the clinically consequential floor.
4. **The footnote 'a' on "Risk strata" in Table 7** is not captured in the scraped structured data. The published paper likely states that the mortality rates are "observed 30-day mortality rates from the original cohort studies" or similar. This does not affect the grounding verdict but is a data-completeness gap.

---

## 7. Search trail

| What | Where | Result |
|---|---|---|
| `PESI` / `Pulmonary Embolism Severity Index` | All 42 node graphs | Only `ehz405` |
| `PESI class` / `PESI Class` | `ehz405` node graph | Table 7, Table 8, Table 18, Table 16, Figure 6, §5.5, §5.6, §7.2.3 |
| Table 7 footnotes | `tbl_ehz405-T7` node | Only abbreviation list. Footnote 'a' on "Risk strata" not captured in structured data. |
| Table 18 footnotes | `tbl_ehz405-T18` structured JSON | Abbreviation list + "Class and Level carry superscript markers a and b respectively" |
| Table 23 | `tbl_ehz405-T23` node | Single row: early discharge for low-risk PE, IIa/A |
| Table 8 | `tbl_ehz405-T8` node | Column header uses "PESI class III–V or sPESI ≥1" |
| Figure 6 | `fig_ehz405-f6` node | "PESI Class III-IV or sPESI ≥1" in management algorithm |
| `ehz405-T16` (What is new) | `tbl_ehz405-T16` node | Mentions "low PESI or a sPESI of 0" in new-recommendation context |

### Re-verification (2026-10-14)
`tbl_ehz405-T7` and `tbl_ehz405-T18` re-read in full via `ecs-guidelines_get_node` during the 2026-10-14 verification pass. T7 confirmed to print both instruments: PESI strata Class I ≤65 / II 66–85 / III 86–105 / IV 106–125 / V >125 points, and sPESI 0 points = 1.0% vs ≥1 point = 10.9%. T18 confirmed: "preferably the PESI or sPESI, should be considered" — **Class IIa, Level B**. The code's PESI rungs (66/86/106/126) match T7 exactly. Earlier `..._structured.json` trail entries are superseded.

## Status (2026-12-24)

Items 1 and 2 held; item 3 not taken; item 4 is a corpus-side gap the closure did not touch. Ladder untouched: `very_low/None · low/66 · moderate/86 · high/106 · very_high/126`, `actions` null.

| §6 item | Now |
|---|---|
| 1. No change to the declared nodes | **Held.** `definition`/`bands` remain `tbl_ehz405-T7`, now rendered as **Table 7 (Original and simplified Pulmonary Embolism Severity Index) of the 2019 ESC Guidelines for the diagnosis and management of acute pulmonary embolism**; `recommendation` remains `tbl_ehz405-T18`, printed as **Table 18 of the 2019 ESC Guidelines…** — a `T`-family table, not promoted to a Recommendation Table. `guideline.edition = "2019"` is new on every payload. |
| 2. `actions = null` is correct | **Held, and now a checked claim.** The module states the reason where the declaration is ("actions\` stays null: the one action…"), and `tests/test_band_action_consistency.py::test_every_banded_measure_without_actions_states_why` fails if the sentence disappears. The ceiling rule itself is now in `description`: "carefully selected patients with low-risk PE should be considered for early discharge and treatment at home (Class IIa, Level A)". An `at_most` form remains ADR-0004 known gap 3, so this audit's own "attach it at ≤85" suggestion stays hypothetical. |
| 3. Document the Table 8 / Figure 6 class III-V (≥86) boundary | **Not applied.** Neither `tbl_ehz405-T8` nor `fig_ehz405-f6` appears in the module: `moderate` at 86 is still presented only as Table 7's Class III floor, not as the management algorithm's low/intermediate cut. |
| 4. Table 7's footnote 'a' | **Unchanged, and out of code reach.** The scraper still does not capture that footnote; the closure made no change to the corpus side, and no verdict here depended on it. |

`description` also carries Table 18's second low-end rule — "right ventricular assessment should be considered even at a low PESI (Class IIa, Level B)" — and keeps the distinction §5 draws: "The five classes are severity classes; they are not classes of recommendation."

**Amended on the 2026-12-24 verification pass.** Two statements the closure had written about Table 7 were wrong, and this status block repeated neither — it quotes neither the class strings nor the score range.

- The docstring and the `PESI_PUBLISHED_CLASS` comment said the parenthesised labels ("Class IV (High Risk)") are what Table 7 prints. It prints `Class IV: 106–125 points high mortality risk (4.0–11.4%)` — a numeral, a point range and a mortality phrase. The severity words are the score's own class names joined to the numeral, so `PESI_PUBLISHED_CLASS` is now labelled a **normalisation, not a quotation**, and the comment credits the numeral to the guideline while attributing the words to the class name the band slugs follow.
- `description` claimed "Score ranges from 0 to 220". The accepted inputs produce **18 to 350** points (age 18-120 plus at most 230 points of sex, comorbidity and vital-sign criteria), and that is what `description` now states.

Pinned by `TestCalculate::test_class_iv_high_risk`, `TestPublishedBandLadder::test_published_class_table_is_keyed_by_the_declared_slugs` and `TestCalculatorMetadata::test_the_class_map_that_discarded_the_label_is_gone`. The audit's §3(a) transcription of Table 7 was right, so the verdicts "Band `low` floor 66 / `moderate` 86 / `high` 106 / `very_high` 126 — grounded" are untouched; the defect was in what the module said about the table, not in the bands. The range correction leaves the ladder unchanged — 350 was never a floor and no band boundary sat inside the old claim.

**Item weights, checked on the 2026-12-24 pass.** §3(a) states that Table 7 "prints the 11 PESI items with their weights" and then never transcribes them, so the audit could not have compared the module's coefficients to the node. `tbl_ehz405-T7` re-read: the module's ten non-age weights match Table 7 exactly — male sex +10, cancer +30, chronic heart failure +10, chronic pulmonary disease +10, pulse rate ≥110 +20, systolic BP <100 mmHg +30, respiratory rate +20, temperature <36 °C +20, altered mental status +60, arterial oxyhaemoglobin saturation <90% +20, plus age in years — which is what makes **18 the reachable floor and 350 the ceiling** (120 + 230) rather than the old "0 to 220". One boundary does differ: Table 7 prints "Respiratory rate **>30** breaths per min", the module awards the point at `respiratory_rate >= 30`, so a rate of exactly 30 scores +20 here and nothing in the guideline's printed wording. That is an arithmetic question in the module, not a citation error, and it is outside this file to fix; named here because the audit's §4 row "`definition=tbl_ehz405-T7` — Correct | Table 7 prints the items, weights, and five classes" is true of the node and says nothing about whether the module copies them faithfully.

**Closed on the same pass.** The module now tests `respiratory_rate > 30`, matching the printed comparator, and the coefficient key follows it (`respiratory_rate_gt_30`). Sweep of the affected corner — every swept input with the rate exactly 30, ages 18 to 120, both sexes, all flag combinations, pulse at 80/120, systolic BP at 80/120, temperature at 35/37 °C, saturation at 85/95%: 7168 inputs. 1470 change band, **all downward one rung** (very_high→high 662, high→moderate 450, moderate→low 252, low→very_low 106), because the point is no longer awarded at 30; nothing else in the score or the ladder moves, and the pulse row's inclusive `≥110` is unchanged. `tests/test_pesi.py::TestCalculate::test_the_respiratory_rate_boundary_is_strict_as_the_table_prints` pins 30 → no point and 31 → +20.
