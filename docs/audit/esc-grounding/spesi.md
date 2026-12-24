# Grounding audit — `spesi`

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

Band ladder (`SPESI_POINTS.bands`):

| Band slug | Floor |
|---|---|
| `low` | None |
| `high` | 1 |

Actions: **null**. The module docstring records that the only action the episode attaches to an sPESI category is at the low-risk end — `tbl_ehz405-T23`, "Carefully selected patients with low-risk PE should be considered for early discharge and continuation of treatment at home" (Class IIa, Level A) — and a ceiling has no `at_least` form.

---

## 2. Aliases searched

`sPESI`, `simplified PESI`, `simplified Pulmonary Embolism Severity Index`, `spesi_points`, `sPESI ≥1`, `sPESI of 0`, `negative sPESI`.

Searched: full-text body of all 42 episodes via node graphs; all table markdown and `_extra.json` / `_structured.json` in `ehz405`; figure text in `ehz405`; and global search across all node graphs.

**`sPESI` / `simplified Pulmonary Embolism Severity Index` occurs only in `ehz405`** across all 42 episodes. No other ESC guideline mentions the sPESI score.

---

## 3. Mentions found

### 3.1 `ehz405` — the declared episode

**(a) Table 7 (`tbl_ehz405-T7`) — BAND SOURCE + DEFINITION, live**

Title: "Original and simplified Pulmonary Embolism Severity Index"
Section path: 5 Assessment of pulmonary embolism severity and the risk of early death > 5.5 Integration of aggravating conditions and comorbidity into risk assessment of acute pulmonary embolism

The table prints the 6 sPESI items (each 1 point) and the two risk strata:

> 0 points = 30 day mortality risk 1.0% (95% CI 0.0–2.1%)
> ≥1 point(s) = 30 day mortality risk 10.9% (95% CI 8.5–13.2%)

The strata carry a footnote marker 'a' ("Risk strataᵃ"), but the footnote text is not captured in the structured data. The abbreviation footer is "BP = blood pressure; b.p.m. = beats per minute; CI = confidence interval." Category: **band source**.

**(b) §5.5 body text, `chk_045_01_4831f044` — TOOL ENDORSEMENT + score-limitation context**

> "In view of the complexity of the original PESI, which includes 11 differently weighed variables, a simplified version (sPESI; Table 7) has been developed and validated. As with the original version of the PESI, the strength of the sPESI lies in the reliable identification of patients at low risk for 30 day mortality."

Category: **tool endorsement only**.

**(c) §5.5 body text, `chk_045_02_b6c982d2` — score-limitation statement**

> "The prognostic performance of the sPESI has been confirmed in observational cohort studies, although this index has not yet been prospectively used to guide therapeutic management of low-risk PE patients."

Category: **score-limitation statement**. The sPESI has not been prospectively validated to guide management decisions.

**(d) Table 8 (`tbl_ehz405-T8`) — ACTION AT A THRESHOLD (indirect)**

Title: "Classification of pulmonary embolism severity and the risk of early (in-hospital or 30-day) death"
Section path: 5 Assessment of pulmonary embolism severity and the risk of early death > 5.6 Prognostic assessment strategy

Column header: "Clinical parameters of PE severity and/or comorbidity: PESI class III–V or **sPESI ≥1**"

The table uses sPESI ≥1 as the criterion that separates intermediate-risk from low-risk PE. Category: **action at a threshold** — the classification drives management decisions (reperfusion, monitoring, hospitalization, early discharge).

**(e) §5.6 body text, `chk_046_02_c872ba5a` — confirms the Table 8 threshold**

> "Overall, a PESI of class I–II or an sPESI of 0 is a reliable predictor of low-risk PE."

Category: **band source** (confirms the 0 / ≥1 split).

**(f) §5.6 body text, `chk_046_04_180cf321` — score-limitation statement**

> "Until the clinical implications of such discrepancies are clarified, patients with signs of RV dysfunction or elevated cardiac biomarkers, despite a low PESI or an sPESI of 0, should be classified into the intermediate−low-risk category."

Category: **score-limitation statement**. An sPESI of 0 does not exclude the need for further risk stratification when RV dysfunction or elevated troponin are present.

**(g) Table 18 (`tbl_ehz405-T18`) — TOOL ENDORSEMENT**

Title: (Recommendations for prognostic assessment)
Section path: 5 Assessment of pulmonary embolism severity and the risk of early death > 5.7 Recommendations for prognostic assessment

> "In patients without haemodynamic instability, use of clinical prediction rules integrating PE severity and comorbidity, preferably the PESI or sPESI, should be considered for risk assessment in the acute phase of PE. 178,226,229" | **IIa** | **B**

Category: **tool endorsement only**. The guideline recommends using sPESI for risk assessment but does not condition a specific action on an sPESI point value in this table.

**(h) Table 18, row 4 — score-limitation statement**

> "Assessment of the RV by imaging methods or laboratory biomarkers should be considered, even in the presence of a low PESI or a negative sPESI. 234" | **IIa** | **B**

Category: **tool endorsement** with a **score-limitation caveat**: a negative sPESI (score 0) does not exclude the need for RV assessment.

**(i) Table 16 (`tbl_ehz405-T16`) — HISTORICAL / "What is new"**

Section path: 2 Introduction > 2.2 What is new in the 2019 Guidelines? > 2.2.3 Main new recommendations

> "Assessment of the RV by imaging or laboratory biomarkers should be considered, even in the presence of a low PESI or a sPESI of 0."

Category: **historical / incidental** — this is the "What is new" change table highlighting the new recommendation.

**(j) Figure 6 (`fig_ehz405-f6`) — ACTION AT A THRESHOLD (management algorithm)**

Central Illustration. Risk-adjusted management strategy for acute pulmonary embolism.

> "① CLINICAL SIGNS OF PE SEVERITY, OR SERIOUS COMORBIDITY? PESI Class III-IV or sPESI ≥1ᶜ"

Footnote ᶜ: "Cancer, heart failure and chronic lung disease are included in the PESI and sPESI (Table 7)."

Category: **action at a threshold**. The management algorithm keys the intermediate-vs-low-risk split on "sPESI ≥1".

**(k) §7.2.3 body text, `chk_076_03_fc97a5d1` — TOOL ENDORSEMENT + limitation**

> "The PESI and its simplified form, the sPESI (Table 7), also integrate clinical parameters of PE severity and comorbidity to permit assessment of overall 30 day mortality. Compared with the Hestia criteria, the PESI is more standardized, but it contains a less-comprehensive list of aggravating conditions; moreover, the sPESI excludes all patients with cancer from the low-risk category (compare Table 7 with Supplementary Data Table 12)."

Category: **tool endorsement** with **score-limitation statement**: the sPESI excludes all cancer patients from the low-risk category (any cancer → ≥1 point → high risk).

**(l) Table 23 (`tbl_ehz405-T23`) — ACTION AT A THRESHOLD (ceiling)**

Title: (Recommendations for early discharge and home treatment)
Section path: 6 Treatment in the acute phase > 6.10 Recommendations for early discharge and home treatment

> "Carefully selected patients with low-risk PE should be considered for early discharge and continuation of treatment at home, if proper outpatient care and anticoagulant treatment can be provided." | **IIa** | **A**

Category: **action at a threshold** — but it is a **ceiling** (conditioned on being low-risk, i.e. sPESI = 0), not a floor. The calculator correctly leaves `actions = null` because the declaration surface has no `at_most` form.

---

## 4. Verdict per declared element

| Declared | Verdict | Evidence |
|---|---|---|
| `episode="ehz405"` | **Correct** | sPESI is mentioned only in this episode |
| `definition="tbl_ehz405-T7"` | **Correct** | Table 7 prints the items, weights, and two strata |
| `bands="tbl_ehz405-T7"` | **Correct** | Table 7 is the sole node that prints the 0 / ≥1 split |
| `recommendation="tbl_ehz405-T18 (Class IIa, Level B)"` | **Correct node, correct class/level** | Row "use of clinical prediction rules integrating PE severity and comorbidity, preferably the PESI or sPESI, should be considered for risk assessment in the acute phase of PE" — IIa / B |
| Band `high` floor `1` | **Grounded** | Table 7: "≥1 point(s) = 30 day mortality risk 10.9%" |
| `actions = null` | **Correct** | The only sPESI-conditioned action (T23 early discharge) is a ceiling at the low-risk end (sPESI = 0). The intermediate-risk classification (Table 8, Figure 6) keys on "sPESI ≥1", but the action is "hospitalize/monitor" which is the default pathway, not an `at_least` action the envelope can express. |

### 4.1 Shared citation with `pesi`

Both `pesi` and `spesi` declare `bands="tbl_ehz405-T7"` and `recommendation="tbl_ehz405-T18 (Class IIa, Level B)"`. This is **correct**: Table 7 is titled "Original and simplified Pulmonary Embolism Severity Index" and prints both scores' items, weights, and strata in one table. Table 18's row names both scores ("preferably the PESI or sPESI"). The shared citation is not a mis-citation.

---

## 5. Risk meaning vs recommended action

**What the score means, as published.** sPESI predicts **30-day all-cause mortality** in patients with confirmed acute PE. Table 7 publishes two strata: 0 points → 1.0% mortality (95% CI 0.0–2.1%); ≥1 point → 10.9% mortality (95% CI 8.5–13.2%). The guideline states the score's strength is "reliable identification of patients at low risk for 30 day mortality." Three limitation statements exist: (1) the sPESI "has not yet been prospectively used to guide therapeutic management of low-risk PE patients" (§5.5); (2) "the sPESI excludes all patients with cancer from the low-risk category" (§7.2.3); (3) "patients with signs of RV dysfunction or elevated cardiac biomarkers, despite a low PESI or an sPESI of 0, should be classified into the intermediate−low-risk category" (§5.6).

**What action follows.** In Table 18, the guideline recommends *using* sPESI for risk assessment (IIa/B) but does not attach a specific clinical action to an sPESI point value. The operational threshold appears in Table 8 and Figure 6: "sPESI ≥1" separates intermediate-risk from low-risk PE, which drives hospitalization vs. early-discharge decisions. The only explicit recommendation conditioned on an sPESI category is T23 (early discharge for low-risk PE, IIa/A) — a ceiling, not a floor.

---

## 6. Recommendations (not implemented)

1. **No changes needed to the declared nodes.** All citations are correct and current.
2. **The `actions = null` is correct.** The T23 early-discharge action is a ceiling (sPESI = 0 → discharge), not an `at_least`. If the declaration surface gains an `at_most` form, this action could be attached at sPESI = 0.
3. **The Table 8 / Figure 6 threshold (sPESI ≥1)** is the operative cut-point for the intermediate-vs-low-risk split. The calculator's `high` band floor at 1 aligns exactly with this threshold. Consider documenting in the module docstring that this is the boundary used in the management algorithm.
4. **The score-limitation statements are important context** for any downstream consumer: (a) sPESI has not been prospectively used to guide management; (b) it excludes all cancer patients from low-risk; (c) a score of 0 does not exclude the need for RV assessment. These are not actionable as `Action` objects but should be surfaced as warnings or assumptions in the envelope if the architecture supports it.
5. **The footnote 'a' on "Risk strata" in Table 7** is not captured in the scraped structured data. The published paper likely states that the mortality rates are "observed 30-day mortality rates from the original cohort studies" or similar. This does not affect the grounding verdict but is a data-completeness gap.

---

## 7. Search trail

| What | Where | Result |
|---|---|---|
| `sPESI` / `simplified Pulmonary Embolism Severity Index` | All 42 node graphs | Only `ehz405` |
| `sPESI ≥1` / `sPESI of 0` / `negative sPESI` | `ehz405` node graph | Table 7, Table 8, Table 18, Table 16, Figure 6, §5.5, §5.6, §7.2.3 |
| Table 7 footnotes | `tbl_ehz405-T7` node | Only abbreviation list. Footnote 'a' on "Risk strata" not captured in structured data. |
| Table 18 footnotes | `tbl_ehz405-T18` structured JSON | Abbreviation list + "Class and Level carry superscript markers a and b respectively" |
| Table 23 | `tbl_ehz405-T23` node | Single row: early discharge for low-risk PE, IIa/A |
| Table 8 | `tbl_ehz405-T8` node | Column header uses "PESI class III–V or sPESI ≥1" |
| Figure 6 | `fig_ehz405-f6` node | "PESI Class III-IV or sPESI ≥1" in management algorithm |
| `ehz405-T16` (What is new) | `tbl_ehz405-T16` node | Mentions "low PESI or a sPESI of 0" in new-recommendation context |
| `simplified PESI` | All 42 node graphs | No hits outside `ehz405` |

### Re-verification (2026-10-14)
`tbl_ehz405-T7` and `tbl_ehz405-T18` re-read in full via `ecs-guidelines_get_node` during the 2026-10-14 verification pass. sPESI strata confirmed (0 points = 1.0%; ≥1 point = 10.9%), matching the code's `low/None · high/1`. T18's IIa/B row confirmed verbatim. Earlier `..._structured.json` trail entries are superseded.

## Status (2026-12-24)

Items 1, 2 and 5 unchanged; item 3 not taken; item 4 applied as result text rather than as new warning codes. Ladder untouched: `low/None · high/1`, `actions` null.

| §6 item | Now |
|---|---|
| 1. No change to the declared nodes | **Held.** `definition`/`bands` remain `tbl_ehz405-T7` and `recommendation` `tbl_ehz405-T18`, now rendered as **Table 7 (Original and simplified Pulmonary Embolism Severity Index) of the 2019 ESC Guidelines for the diagnosis and management of acute pulmonary embolism** and **Table 18 of the 2019 ESC Guidelines…** — a `T`-family table, and §4.1's shared-citation verdict is confirmed from the nodes' own titles rather than inferred. `guideline.edition = "2019"`. |
| 2. `actions = null` is correct | **Held, and now checked.** The module states the reason where the declaration is ("actions\` stays null: the…"), and `tests/test_band_action_consistency.py::test_every_banded_measure_without_actions_states_why` fails if that sentence is removed. An `at_most` form for the T23 ceiling is still ADR-0004 known gap 3. |
| 3. Document the Table 8 / Figure 6 sPESI ≥1 boundary | **Not applied.** `tbl_ehz405-T8` and `fig_ehz405-f6` are not named in the module; the `high` floor at 1 is justified only from Table 7's strata. |
| 4. The three limitation statements should reach the caller | **Applied in `description`.** "Three limits belong on the result, not on the number: early discharge and treatment at home is for carefully selected low-risk patients (Class IIa, Level A) and is a ceiling the action ladder cannot express; right ventricular assessment should still be considered at sPESI 0 (Class IIa, Level B); and a score of 0 does not carry the same meaning as in the original PESI - sPESI classifies cancer patients as non-low-risk, and it has not been prospectively used to guide management." Those three sentences stand for `tbl_ehz405-T23`, the Table 18 RV row, §7.2.3 and §5.5 — the envelope has no field that would carry them separately. |
| 5. Table 7's footnote 'a' | **Unchanged, corpus side.** Not captured by the scraper; no verdict here depended on it. |
