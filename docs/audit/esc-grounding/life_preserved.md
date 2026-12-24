# Grounding audit — `life_preserved`
**Declared episode**: `ehag100` (2026 ESC Guidelines for the management of heart failure) · **Audited**: 2026-10-14

## 1. What the calculator declares

```python
guideline = Guideline(
    episode="ehag100",
    definition="tbl_ehag098-T4",
    recommendation="chk_030_01_7dc0a3e4 (ehag100 Sec 4.3 names LIFE-Preserved; no recommendation class assigned)",
    primary_publication="Reitsma TH, Savarese G, Kuzma L, et al. LIFE-Preserved. Eur Heart J 2026;47(34):4773-4788.",
)
```

11 measures declared `NoBandsPublished(_NO_BANDS_REASON)` where `_NO_BANDS_REASON = "neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs"`. No band ladder, no actions.

## 2. Aliases searched

`LIFE-Preserved`, `LIFE Preserved`, `LIFE-P`, `Reitsma`, `HFpEF risk score`, `HFpEF prediction`.

Searched: full node graph of `ehag100`; full node graph of `ehag098`; all ILT tables in both episodes; `nodes.jsonl` across all 42 episodes.

## 3. Mentions found

### 3.1 `ehag100` — the declared episode

**(a) §4.3, `chk_030_01_7dc0a3e4` — TOOL ENDORSEMENT ONLY**

> "Several risk scores have been developed to predict HFH and mortality among ambulatory patients with established HF, including e.g. the MAGGIC risk score, the Seattle Heart Failure Model, and the more recent ESC initiated LIFE-HF (HFrEF) and LIFE-Preserved (HFpEF). It should be noted that LIFE-HF included patients with LVEF ≤40% and LIFE-Preserved patients with LVEF ≥50%. The ESC scores therefore need to be validated for HFrEF patients in the upper range of LVEF (>40%–49%) and, ideally, in external samples across the entire LVEF spectrum before widespread implementation. Although pharmacological treatments are indicated in patients with established HF regardless of estimated risks (as outlined in Section 6), these risk scores may be helpful in identifying high-risk patients that may benefit from closer follow-up and to facilitate discussions around patient goals of care."

- **Category**: tool endorsement only.
- **Class/level**: none assigned.
- **Risk categories**: none published.

### 3.2 `ehag098` — the 2026 CKD episode (NOT the declared episode)

**(b) Table 4, `tbl_ehag098-T4` — TOOL ENDORSEMENT (different episode)**

Title: "Scores for estimating risk of cardiovascular disease incorporating estimated glomerular filtration rate"

The table lists LIFE-Preserved under population "With pre-existing HFpEF", age "≥40 years", outcome "Any-year or lifetime risk of HF hospitalization or CV death".

Footnote: "Scores not for use in patients with kidney failure. Risk of ASCVD and HF from separate equations should not be summed as combined estimates could be inflated."

- **Category**: tool endorsement only (a reference table listing available scores).
- **Class/level**: none — this is a Table (T-family), not a Recommendation Table (ILT-family).
- **Episode mismatch**: `tbl_ehag098-T4` belongs to `ehag098` (2026 CKD), NOT `ehag100` (2026 HF). Already flagged in `docs/audit/esc-index/GATE.md` §B.

### 3.3 Other episodes

No mention of LIFE-Preserved found in any other episode.

## 4. Verdict per declared element

| Declared | Verdict | Evidence |
|---|---|---|
| `episode="ehag100"` | **Correct** | ehag100 names LIFE-Preserved in §4.3 |
| `definition="tbl_ehag098-T4"` | **Wrong episode** | This node belongs to `ehag098` (2026 CKD), not `ehag100` (2026 HF). Flagged in GATE.md §B. The table does describe LIFE-Preserved but is in a different guideline. |
| `recommendation="chk_030_01_7dc0a3e4 (no class)"` | **Correct** | ehag100 §4.3 names LIFE-Preserved, assigns no class/level |
| 11 × `NoBandsPublished` | **Correct** | No risk categories published for LIFE-Preserved in ehag100, ehag098, or any other episode |
| No band ladder | **Correct** | No node in the corpus publishes cut-offs for LIFE-Preserved |
| No actions | **Correct** | No clinical action is conditioned on a LIFE-Preserved value |

## 5. Risk meaning vs recommended action

**What the score means.** LIFE-Preserved predicts competing-risk-adjusted 1-, 2-, 5-, 10-year and lifetime risk of first HF hospitalization or CV death in patients with established HFpEF (LVEF ≥50%). The 2026 ESC HF guideline acknowledges it as a tool that "may be helpful in identifying high-risk patients." The 2026 CKD guideline's Table 4 lists it among eGFR-incorporating scores and warns "Scores not for use in patients with kidney failure" and "Risk of ASCVD and HF from separate equations should not be summed."

**What action follows.** None. No class is assigned in either guideline. No threshold triggers any clinical action.

## 6. Recommendations (not implemented)

1. **Fix the episode mismatch on `definition`**: `tbl_ehag098-T4` is from `ehag098`. Either (a) change `episode` to `ehag098` and cite `chk_030_01_7dc0a3e4` from `ehag100` as a secondary reference, or (b) keep `episode="ehag100"` and use `chk_030_01_7dc0a3e4` as both definition and recommendation (as `life_hf` does), citing `tbl_ehag098-T4` only for the do-not-sum warning.
2. The do-not-sum footnote from `ehag098` Table 4 is already captured as a warning in the calculator — that is appropriate cross-episode sourcing for a caveat.
3. No band or action changes needed; the `NoBandsPublished` declarations are correct.

## 7. Search trail

- `ehag100_node_graph.json`: searched all nodes for "LIFE-Preserved" — found only `chk_030_01_7dc0a3e4` and its parent section.
- `ehag098_node_graph.json`: found `tbl_ehag098-T4` which lists LIFE-Preserved.
- All 28 ILT tables in `ehag100`: none mention LIFE-Preserved.
- `nodes.jsonl` (all 42 episodes): no title or label contains "LIFE-Preserved".
- Negative: no mention in `ehab368` (2021 HF) or any pre-2026 episode.

### Re-verification (2026-10-14)
`chk_030_01_7dc0a3e4` and `tbl_ehag098-T4` re-read in full via `ecs-guidelines_get_node` during the 2026-10-14 verification pass. T4 does name **LIFE-Preserved** (column 9: "With pre-existing HFpEF", ≥40 years, "Any-year or lifetime risk of HF hospitalization or CV death"), confirming the definition content — but T4 belongs to `ehag098`, so the episode mismatch stands. T4's footer adds a limitation not previously recorded: "**Scores not for use in patients with kidney failure.** Risk of ASCVD and HF from separate equations should not be summed as combined estimates could be inflated." Earlier `..._structured.json` trail entries are superseded.

## Status (2026-12-24)

Item 1 applied as option (b); items 2 and 3 held. No measure moved: all 11 risk measures remain `NoBandsPublished` with the same reason, the three others `NotApplicable`.

| §6 item | Now |
|---|---|
| 1. Fix the episode mismatch on `definition` | **Applied — option (b), `episode` stays `ehag100`.** `definition="chk_030_01_7dc0a3e4 (ehag100 Sec 4.3 names LIFE-Preserved and states what it estimates: HF hospitalization or CV death in established HFpEF)"`, and `tbl_ehag098-T4` moved into `recommendation` with its episode written out: "population, age criterion and the do-not-sum footnote are Table 4 of the 2026 ESC Guidelines for the management of cardiovascular disease and chronic kidney disease (2026 CKD/ESC-ERA Table 4)". `tests/test_core_citations.py::test_a_cross_episode_citation_names_its_episode` is the guard that makes an unqualified `ehag098` citation fail; `TestCalculatorMetadata::test_guideline_anchor` pins both nodes. |
| 2. Do-not-sum footnote stays a warning | **Held.** `do_not_sum_with_score2_cvd` remains a standing warning, and the footnote's other half — "Scores not for use in patients with kidney failure" — is quoted in the module docstring against the same node, so both caveats now have a named source instead of an unattributed sentence. |
| 3. No band or action changes | **Held.** `TestEnvelopeContract::test_no_measure_declares_a_clinical_action` and `TestCalculatorMetadata::test_risk_measures_carry_no_band_and_the_base_warns` keep the null bands and the base-emitted `no_published_risk_categories` disclosure. |

Two things the closure caught outside this audit's scope: `guideline.edition = "2026"` now travels on every payload, and the population criterion the module enforces is **LVEF ≥ 50%**, which is what `c91e45c` corrected the README to say — previously the README printed "(≥40)", contradicting the validator. `tests/test_readme_agrees_with_code.py` compares the document against live calls, so the contradiction cannot return silently.
