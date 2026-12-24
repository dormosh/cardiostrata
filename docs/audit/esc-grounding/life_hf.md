# Grounding audit — `life_hf`
**Declared episode**: `ehag100` (2026 ESC Guidelines for the management of heart failure) · **Audited**: 2026-10-14

## 1. What the calculator declares

```python
guideline = Guideline(
    episode="ehag100",
    definition="chk_030_01_7dc0a3e4",
    recommendation="chk_030_01_7dc0a3e4 (Sec 4.3 names LIFE-HF and notes these scores 'may be helpful in identifying high-risk patients that may benefit from closer follow-up'; no recommendation class is assigned)",
    primary_publication="Burger PM, Savarese G, Tromp J, et al. LIFE-HF. Eur J Heart Fail 2023;25:1962-1975.",
)
```

22 measures declared `NoBandsPublished(_NO_BANDS_REASON)` where `_NO_BANDS_REASON = "neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories"`. No band ladder, no actions.

## 2. Aliases searched

`LIFE-HF`, `LIFE HF`, `LIFE-Preserved`, `life heart failure`, `Burger`, `Savarese`, `Koudstaal`, `MOSTERD`.

Searched: full node graph of `ehag100` (all 19,823 nodes across 42 episodes via `nodes.jsonl`); all ILT tables in `ehag100`; all chunks in `ehag100`.

## 3. Mentions found

### 3.1 `ehag100` — the declared episode

**(a) §4.3, `chk_030_01_7dc0a3e4` — TOOL ENDORSEMENT ONLY**

> "Several risk scores have been developed to predict HFH and mortality among ambulatory patients with established HF, including e.g. the MAGGIC risk score, the Seattle Heart Failure Model, and the more recent ESC initiated LIFE-HF (HFrEF) and LIFE-Preserved (HFpEF). It should be noted that LIFE-HF included patients with LVEF ≤40% and LIFE-Preserved patients with LVEF ≥50%. The ESC scores therefore need to be validated for HFrEF patients in the upper range of LVEF (>40%–49%) and, ideally, in external samples across the entire LVEF spectrum before widespread implementation. Although pharmacological treatments are indicated in patients with established HF regardless of estimated risks (as outlined in Section 6), these risk scores may be helpful in identifying high-risk patients that may benefit from closer follow-up and to facilitate discussions around patient goals of care."

- **Category**: tool endorsement only.
- **Class/level**: none assigned.
- **Risk categories**: none published.
- **Limitation statement**: "The ESC scores therefore need to be validated for HFrEF patients in the upper range of LVEF (>40%–49%)."

No other node in `ehag100` mentions LIFE-HF. No ILT table assigns a class to it.

### 3.2 Other episodes

No mention of LIFE-HF found in any other episode in the corpus (searched all 42 episodes via `nodes.jsonl` title/content fields).

## 4. Verdict per declared element

| Declared | Verdict | Evidence |
|---|---|---|
| `episode="ehag100"` | **Correct** | ehag100 names LIFE-HF in §4.3 |
| `definition="chk_030_01_7dc0a3e4"` | **Correct** | This chunk states what LIFE-HF is and its population |
| `recommendation="chk_030_01_7dc0a3e4 (no class)"` | **Correct** | The guideline endorses the score's utility but assigns no class/level |
| 22 × `NoBandsPublished` | **Correct** | No risk categories published for LIFE-HF in ehag100 or any other episode |
| No band ladder | **Correct** | No node in the corpus publishes cut-offs for LIFE-HF |
| No actions | **Correct** | No clinical action is conditioned on a LIFE-HF value |

## 5. Risk meaning vs recommended action

**What the score means.** LIFE-HF predicts competing-risk-adjusted 1-, 2-, 5-, 10-year and lifetime risk of CV death or first HF hospitalization, and of all-cause death, in HFrEF (LVEF ≤40%). The 2026 ESC HF guideline acknowledges it as one of several available tools and notes it "may be helpful in identifying high-risk patients that may benefit from closer follow-up." No strata, no cut-offs, no outcome horizon is specified by the guideline beyond what the publication itself defines.

**What action follows.** None. The guideline explicitly states "pharmacological treatments are indicated in patients with established HF regardless of estimated risks." The score informs follow-up intensity and goals-of-care discussions but triggers no graded recommendation.

## 6. Recommendations (not implemented)

1. No changes needed. The declaration is accurate: ehag100 names LIFE-HF, assigns no class, publishes no bands, and the calculator correctly reflects this with `NoBandsPublished` on all 22 measures.
2. The LVEF >40%–49% validation gap noted in the guideline text is already enforced by the input validator (`_require_reduced_ejection_fraction`).

## 7. Search trail

- `ehag100_node_graph.json`: searched all nodes for "LIFE-HF" — found only `chk_030_01_7dc0a3e4` and its parent section.
- All 28 ILT tables in `ehag100`: none mention LIFE-HF or "risk score" in a recommendation row.
- `nodes.jsonl` (all 42 episodes): no title or label contains "LIFE-HF".
- Negative: no mention in `ehab368` (2021 HF), `ehag098` (2026 CKD), or any other episode.

### Re-verification (2026-10-14)
`chk_030_01_7dc0a3e4` re-read in full via `ecs-guidelines_get_node` during the 2026-10-14 verification pass; the §4.3 naming of LIFE-HF (HFrEF) and the LVEF ≤40% / >40–49% validation gap are confirmed verbatim. Note: `tbl_ehag098-T4`, the eGFR-equation comparison table, lists SCORE2-HF, SMART2-HF and LIFE-Preserved but **not LIFE-HF** — so `chk_030_01` is the correct and only definition anchor for this score. Earlier `..._structured.json` trail entries are superseded.

## Status (2026-12-24)

§6 asked for nothing and the declaration is unchanged: `definition` and `recommendation` remain `chk_030_01_7dc0a3e4` (**Section 4.3. Risk prediction in patients with established heart failure in the 2026 ESC Guidelines for the management of heart failure**), all 22 risk measures remain `NoBandsPublished` with the same reason, and the outcome, survival, median-age and hazard-ratio measures remain `NotApplicable`. `tests/test_life_hf.py::TestEnvelopeContract::test_risk_measures_are_unbanded_with_one_standing_warning` pins the standing `no_published_risk_categories` disclosure; `test_rejects_preserved_ejection_fraction` still holds the LVEF ≤ 40 boundary the guideline names, and `test_lvef_above_35_carries_a_shape_warning` discloses the 35-40% extrapolation inside it.

What `90ab472` changed here is presentation, not grounding: every payload now carries `guideline.edition = "2026"` and the guideline title derived from `episode`, and a raw node id cannot survive in any string a caller reads (`tests/test_core_citations.py::test_no_payload_string_carries_a_raw_node_id`). The re-verification finding was respected rather than tidied away: the closure plan warns explicitly **not** to copy `tbl_ehag098-T4` into this module, because that table lists SCORE2-HF, SMART2-HF and LIFE-Preserved and not LIFE-HF. No node id, band or action was added that the corpus does not carry.
