# Grounding audit — `geneva`

**Declared episode**: `ehz405` (2019 ESC Guidelines for the diagnosis and management of acute pulmonary embolism) · **Audited**: 2026-10-14

---

## 1. What the calculator declares

```python
guideline = Guideline(
    episode="ehz405",
    definition="tbl_ehz405-T5",
    bands="tbl_ehz405-T5",
    recommendation="tbl_ehz405-T17 (Class I, Level A)",
)
```

Band ladders (all `ByInput` on `version`):

| Measure | Version | Bands (floor) |
|---|---|---|
| `pe_points` (three-level) | original | low/None, intermediate/4, high/11 |
| `pe_points` (three-level) | simplified | low/None, intermediate/2, high/5 |
| `pe_points_two_level` | original | pe_unlikely/None, pe_likely/6 |
| `pe_points_two_level` | simplified | pe_unlikely/None, pe_likely/3 |

Actions: **null**. The module docstring records that `tbl_ehz405-T17` attaches an action to clinical probability ("Initiation of anticoagulation is recommended without delay in patients with high or intermediate clinical probability of PE while diagnostic workup is in progress", Class I, Level C), but `MeasureSpec.actions` is one flat ladder while only `bands` is `ByInput`, so one action list would attach one version's threshold to the other version's patients.

Prevalence measures (`estimated_pe_prevalence_pct`, `estimated_pe_prevalence_two_level_pct`): `bands=NOT_APPLICABLE`.

---

## 2. Aliases searched

`Geneva`, `revised Geneva`, `Geneva score`, `Geneva rule`, `Geneva clinical prediction rule`, `simplified Geneva`, `pre-test probability`, `clinical probability`, `PE-unlikely`, `PE-likely`.

Searched: full-text body of all 42 episodes via node graphs; all table markdown and `_extra.json` / `_structured.json` in `ehz405`; figure text in `ehz405`; and global search across all node graphs.

**`Geneva` occurs in 5 other episodes** (`ehab364`, `ehab368`, `ehab484`, `ehad193`, `ehad195`) — all are author-affiliation hits ("University of Geneva"), not mentions of the score. The Geneva rule is mentioned **only in `ehz405`**.

---

## 3. Mentions found

### 3.1 `ehz405` — the declared episode

**(a) Table 5 (`tbl_ehz405-T5`) — BAND SOURCE + DEFINITION, live**

Title: "The revised Geneva clinical prediction rule for pulmonary embolism"
Section path: 4 Diagnosis > 4.2 Assessment of clinical (pre-test) probability

The table prints both point scales (original and simplified) and both classification granularities:

> Three-level score: Low 0–3 / 0–1, Intermediate 4–10 / 2–4, High ≥11 / ≥5
> Two-level score: PE-unlikely 0–5 / 0–2, PE-likely ≥6 / ≥3

This is the single node that defines the rule, its items, its weights, and all four band ladders. Category: **band source**.

**(b) §4.2 body text, `chk_021_03_649a7d7a` — prevalence per category**

> "Regardless of the score used, the proportion of patients with confirmed PE can be expected to be ∼10% in the low-probability category, 30% in the moderate-probability category, and 65% in the high-probability category. When the two-level classification is used, the proportion of patients with confirmed PE is ∼12% in the PE-unlikely category and 30% in the PE-likely category."

Category: **band source** (contextual — the prevalence figures attach to the categories printed in Table 5).

**(c) Table 17 (`tbl_ehz405-T17`), row "Clinical evaluation" — TOOL ENDORSEMENT**

> "It is recommended that the diagnostic strategy be based on clinical probability, assessed either by clinical judgement or by a validated prediction rule. 89,91,92,103,134,170-172" | **I** | **A**

Category: **tool endorsement only**. The guideline recommends using a validated prediction rule (which includes Geneva) but does not name Geneva specifically in this row.

**(d) Table 17, row "Suspected PE without haemodynamic instability" — ACTION AT A THRESHOLD**

> "Initiation of anticoagulation is recommended without delay in patients with high or intermediate clinical probability of PE while diagnostic workup is in progress." | **I** | **C**

Category: **action at a threshold**. The action is conditioned on "high or intermediate clinical probability", which maps to ≥4 (original) or ≥2 (simplified) on the Geneva scale. Class I, Level C.

**(e) Table 17, D-dimer rows — ACTION AT A THRESHOLD**

> "Plasma D-dimer measurement, preferably using a highly sensitive assay, is recommended in outpatients/emergency department patients with low or intermediate clinical probability, or those that are PE-unlikely, to reduce the need for unnecessary imaging and irradiation." | **I** | **A**

> "D-dimer measurement is not recommended in patients with high clinical probability, as a normal result does not safely exclude PE, even when using a highly sensitive assay." | **III** | **A**

Category: **action at a threshold**. These rows condition D-dimer testing on the clinical probability category, which is determined by the Geneva (or Wells) score.

**(f) §9.2 pregnancy, `chk_087_02_6b2ef6cb` — INCIDENTAL**

> "PE exclusion on the basis of a negative D-dimer result (without imaging) was possible in 11.7% of the 392 women with a non-high pre-test probability (Geneva) score"

Category: **historical / incidental**. The Geneva score is named parenthetically in a discussion of a specific study in pregnancy.

---

## 4. Verdict per declared element

| Declared | Verdict | Evidence |
|---|---|---|
| `episode="ehz405"` | **Correct** | The Geneva rule is defined and used only in this episode |
| `definition="tbl_ehz405-T5"` | **Correct** | Table 5 prints the items, weights, and classifications |
| `bands="tbl_ehz405-T5"` | **Correct** | Table 5 is the sole node that prints all four band ladders |
| `recommendation="tbl_ehz405-T17 (Class I, Level A)"` | **Correct node, correct class/level** | Row "It is recommended that the diagnostic strategy be based on clinical probability…" — I / A |
| Band `intermediate` floor `4` (original) | **Grounded** | Table 5: "Intermediate 4–10" |
| Band `high` floor `11` (original) | **Grounded** | Table 5: "High ≥11" |
| Band `intermediate` floor `2` (simplified) | **Grounded** | Table 5: "Intermediate 2–4" |
| Band `high` floor `5` (simplified) | **Grounded** | Table 5: "High ≥5" |
| Band `pe_likely` floor `6` (original, two-level) | **Grounded** | Table 5: "PE-likely ≥6" |
| Band `pe_likely` floor `3` (simplified, two-level) | **Grounded** | Table 5: "PE-likely ≥3" |
| `actions = null` | **Correct given declaration-surface limitation** | The anticoagulation action (T17, I/C) is conditioned on "high or intermediate clinical probability" — a threshold that differs by version (≥4 vs ≥2). `MeasureSpec.actions` is one flat ladder; only `bands` is `ByInput`. A single action list would mis-attach one version's floor to the other's patients. |

---

## 5. Risk meaning vs recommended action

**What the score means, as published.** The revised Geneva rule classifies the **pre-test probability of PE** in patients with suspected PE. It is a diagnostic rule, not a prognostic one. Table 5 prints two classification granularities (three-level: low/intermediate/high; two-level: PE-unlikely/PE-likely) and two point scales (original 0–22, simplified 0–9). The guideline states that the observed prevalence of confirmed PE is ~10%/30%/65% for the three-level categories and ~12%/30% for the two-level categories, regardless of which scale is used.

**What action follows.** In Table 17, the guideline attaches multiple actions to the clinical probability category: (1) diagnostic strategy should be based on clinical probability (I/A); (2) anticoagulation should be initiated without delay in high or intermediate probability (I/C); (3) D-dimer is recommended in low/intermediate or PE-unlikely (I/A); (4) D-dimer is *not* recommended in high probability (III/A); (5) CTPA interpretation depends on the probability category. The calculator correctly leaves `actions = null` because the action thresholds differ between the original and simplified scales and the declaration surface cannot express a `ByInput` action ladder.

---

## 6. Recommendations (not implemented)

1. **No changes needed to the declared nodes.** All citations are correct and current.
2. **The `actions = null` is the right call** given the current `MeasureSpec` surface. If a future schema supports `ByInput` actions, the anticoagulation-before-imaging action (T17, I/C) should be attached at floor 4 (original) / 2 (simplified), and the D-dimer actions at the complementary thresholds.
3. **The prevalence measures are well-grounded** in `chk_021_03_649a7d7a`. No change needed.
4. **Consider adding the T17 D-dimer and CTPA rows** as additional recommendation context in the module docstring, since they are the operational consequences of the Geneva classification.

---

## 7. Search trail

| What | Where | Result |
|---|---|---|
| `Geneva` (all forms) | All 42 node graphs | Only `ehz405` (score); 5 other episodes have author-affiliation "Geneva" only |
| `clinical probability` | `ehz405` node graph | §4.2 body text, Table 17 (multiple rows), §9.2 pregnancy |
| `PE-unlikely` / `PE-likely` | `ehz405` node graph | Table 5, Table 17 (D-dimer and CTPA rows) |
| `pre-test probability` | `ehz405` node graph | §4.2 body text, §9.2 pregnancy |
| Table 5 footnotes | `tbl_ehz405-T5` node | Only abbreviation list ("b.p.m. = beats per minute; DVT = deep vein thrombosis; PE = pulmonary embolism"). No numeric footnote. |
| Table 17 footnotes | `tbl_ehz405-T17` structured JSON | Only abbreviation list. No numeric footnote. |
| `ehz405-T17` row scan | All rows | 7 rows reference "clinical probability" or "PE-unlikely/PE-likely" |

### Re-verification (2026-10-14)
`tbl_ehz405-T5` and `tbl_ehz405-T17` re-read in full via `ecs-guidelines_get_node` during the 2026-10-14 verification pass. T5 confirmed to print all four classification bands (three-level 0–3/4–10/≥11 and 0–1/2–4/≥5; two-level 0–5/≥6 and 0–2/≥3). T17 confirmed: "the diagnostic strategy be based on clinical probability… validated prediction rule" — **Class I, Level A**; and "Initiation of anticoagulation is recommended without delay in patients with high or intermediate clinical probability" — **Class I, Level C**. Earlier trail entries citing `..._structured.json` artifacts are superseded by these MCP reads.

## Status (2026-12-24)

Item 2 landed; items 1 and 3 were confirmed rather than changed; item 4 landed in the module comments. No floor moved on any of the banded measures.

| §6 item | Now |
|---|---|
| 1. No change to the declared nodes | **Held.** `definition` and `bands` remain `tbl_ehz405-T5`, now printed as **Table 5 (The revised Geneva clinical prediction rule for pulmonary embolism)**; `recommendation` remains `tbl_ehz405-T17`, printed as **Table 17 of the 2019 ESC Guidelines for the diagnosis and management of acute pulmonary embolism** — a `T`-family table, and the renderer does not promote it to a Recommendation Table. `guideline.edition = "2019"` is new on every payload. |
| 2. Attach the anticoagulation action at 4 (original) / 2 (simplified) if `ByInput` actions ever exist | **Applied.** `ByInput.ladders` values are now `BucketLadder(band=…, actions=…)`: `pe_points` acts at `at_least=4` under `original` and `at_least=2` under `simplified`, `pe_points_two_level` at `6` and `3`, each `Action(source="tbl_ehz405-T17", clazz="I", level="C")` — "initiate anticoagulation without delay while the diagnostic workup is in progress". Pinned by `TestVersionKeyedActionLadder::test_the_original_scale_acts_at_four_points`, `::test_the_simplified_scale_acts_at_two_points` and `::test_the_two_level_split_acts_on_its_own_floors`. |
| 2b. …and the D-dimer actions at the complementary thresholds | **Not declared.** "D-dimer measurement is not recommended in patients with high clinical probability" (III/A) is a prohibition, and the I/A row keys on the low/intermediate rungs; neither has an `at_least` form. Both grades are stated in `guideline.recommendation`, the III/A row explicitly as "a prohibition the escalation-only action ladder cannot carry". |
| 3. Prevalence measures well-grounded | **Held.** Both remain `NotApplicable`; the ~10%/~30%/~65% and ~12%/~30% figures are in `description`, with `chk_021_03_649a7d7a` recorded in the comment above the measure — a raw node id cannot reach a payload string (`tests/test_core_citations.py::test_no_payload_string_carries_a_raw_node_id`). |
| 4. Add the T17 D-dimer and CTPA rows as context | **Applied in the module.** The docstring records that "the 2019 ESC guideline keys the D-dimer and CTPA thresholds to that classification", the comment above the action ladder states which Table 17 rows cannot be declared here, and the `scales_disagree` warning tells a caller that "the 2019 ESC diagnostic algorithm keys D-dimer and CTPA thresholds to the two-level split and anticoagulation-before-imaging to the three-level one, so report both rather than one". |

This audit's §1 ladder table omits one measure that exists today: `pe_points_other_scale`, banded on the *other* scale's ladder and declaring `actions=None`, because the advice belongs to the measure reporting the scale the thresholds were written for. `TestVersionKeyedActionLadder::test_the_other_scale_measure_declares_no_actions` keeps it null (null, not `[]`), and its written reason sits in `tests/test_band_action_consistency.py`.
