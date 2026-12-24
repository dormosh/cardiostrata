# Grounding audit — `score2_hf`
**Declared episode**: `ehag100` (2026 ESC Guidelines for the management of heart failure) · **Audited**: 2026-10-14

## 1. What the calculator declares

```python
guideline = Guideline(
    episode="ehag100",
    definition="tbl_ehag098-T4",
    recommendation="chk_024_01_5845df18 (ehag100 Sec 4.1.2 names SCORE2-HF; no recommendation class assigned)",
    primary_publication="SCORE2-HF Writing Group and ESC Cardiovascular Risk Collaboration. Prediction of incident heart failure in individuals without prior cardiovascular disease.",
)
```

2 measures declared `NoBandsPublished(_NO_BANDS_REASON)`. No band ladder, no actions.

## 2. Aliases searched

`SCORE2-HF`, `SCORE2 HF`, `SCORE2-HF Writing Group`, `incident heart failure prediction`, `primary HF prevention`.

Searched: full node graph of `ehag100`; full node graph of `ehag098`; all ILT tables in both episodes; `nodes.jsonl` across all 42 episodes.

## 3. Mentions found

### 3.1 `ehag100` — the declared episode

**(a) §4.1.2, `chk_024_01_5845df18` — TOOL ENDORSEMENT ONLY**

> "To assist in more individualized HF risk estimation, the use of risk scores may be considered. In addition to risk scores to predict HFH and mortality among ambulatory patients with established HF several risk scores for primary HF prevention have been developed. The American Heart Association (AHA) PREVENT-HF risk score and the ESC SCORE2-HF were both derived to estimate risk in people without pre-existing HF over a 10-and 30-year horizon. The ESC risk scores have been calibrated for low-, moderate-, high-, and very high-risk countries to fit the European population. The ESC SMART2-HF risk score was derived to estimate 10-year risk of HF in people with pre-existing ASCVD. These risk scores are described in Supplementary data online, Section S1 and Figure S1."

- **Category**: tool endorsement only.
- **Class/level**: none assigned.
- **Risk categories**: none published.
- **Note**: "the use of risk scores may be considered" is permissive language, not a graded recommendation.

No ILT table in `ehag100` assigns a class to SCORE2-HF. ILT1 ("Recommendations for prevention of heart failure") contains no row about risk scores.

### 3.2 `ehag098` — the 2026 CKD episode (NOT the declared episode)

**(b) Table 4, `tbl_ehag098-T4` — TOOL ENDORSEMENT (different episode)**

Title: "Scores for estimating risk of cardiovascular disease incorporating estimated glomerular filtration rate"

The table lists SCORE2-HF under population "Without pre-existing ASCVD", age "≥40 years", outcome "Incident HF".

Footnote: "Scores not for use in patients with kidney failure. Risk of ASCVD and HF from separate equations should not be summed as combined estimates could be inflated."

- **Category**: tool endorsement only (a reference table listing available scores).
- **Class/level**: none — this is a Table (T-family), not a Recommendation Table (ILT-family).
- **Episode mismatch**: `tbl_ehag098-T4` belongs to `ehag098` (2026 CKD), NOT `ehag100` (2026 HF). Already flagged in `docs/audit/esc-index/GATE.md` §B.

### 3.3 Other episodes

No mention of SCORE2-HF found in any other episode.

## 4. Verdict per declared element

| Declared | Verdict | Evidence |
|---|---|---|
| `episode="ehag100"` | **Correct** | ehag100 names SCORE2-HF in §4.1.2 |
| `definition="tbl_ehag098-T4"` | **Wrong episode** | This node belongs to `ehag098` (2026 CKD), not `ehag100` (2026 HF). Flagged in GATE.md §B. |
| `recommendation="chk_024_01_5845df18 (no class)"` | **Correct** | ehag100 §4.1.2 names SCORE2-HF, assigns no class/level |
| 2 × `NoBandsPublished` | **Correct** | No risk categories published for SCORE2-HF in ehag100, ehag098, or any other episode |
| No band ladder | **Correct** | No node in the corpus publishes cut-offs for SCORE2-HF |
| No actions | **Correct** | No clinical action is conditioned on a SCORE2-HF value |

## 5. Risk meaning vs recommended action

**What the score means.** SCORE2-HF predicts 10-year and 30-year risk of incident heart failure in individuals without pre-existing cardiovascular disease, calibrated for European regions. The 2026 ESC HF guideline names it as a tool for "more individualized HF risk estimation" in stage A patients. The 2026 CKD guideline's Table 4 lists it among eGFR-incorporating scores.

**What action follows.** None. No class is assigned. No threshold triggers any clinical action. The guideline says "the use of risk scores may be considered" — permissive, not directive.

## 6. Recommendations (not implemented)

1. **Fix the episode mismatch on `definition`**: `tbl_ehag098-T4` is from `ehag098`. Either (a) change `episode` to `ehag098`, or (b) keep `episode="ehag100"` and use `chk_024_01_5845df18` as both definition and recommendation (it states what the score is for), citing `tbl_ehag098-T4` only for the do-not-sum warning.
2. No band or action changes needed; the `NoBandsPublished` declarations are correct.

## 7. Search trail

- `ehag100_node_graph.json`: searched all nodes for "SCORE2-HF" — found only `chk_024_01_5845df18` and its parent section.
- `ehag098_node_graph.json`: found `tbl_ehag098-T4` which lists SCORE2-HF.
- All 28 ILT tables in `ehag100`: none mention SCORE2-HF. ILT1 (prevention recommendations) has no risk-score row.
- `nodes.jsonl` (all 42 episodes): no title or label contains "SCORE2-HF".
- Negative: substring "SCORE2" hits `SCORE2-OP` and `SCORE2-Diabetes` in `ehag098` Table 4 but those are different scores.

### Re-verification (2026-10-14)
`chk_024_01_5845df18` and `tbl_ehag098-T4` re-read in full via `ecs-guidelines_get_node` during the 2026-10-14 verification pass. §4.1.2 names SCORE2-HF verbatim; T4 lists SCORE2-HF with age ≥40 and outcome "Incident HF", confirming the definition content while leaving the `ehag098`-vs-`ehag100` episode mismatch intact. T4's "not for use in patients with kidney failure" caveat applies and was not previously recorded. Earlier `..._structured.json` trail entries are superseded.

## Status (2026-12-24)

Item 1 applied as option (b); item 2 held. Both measures stay `NoBandsPublished` on the shared reason; no band, action or node was added that the corpus does not carry.

| §6 item | Now |
|---|---|
| 1. Fix the episode mismatch on `definition` | **Applied — option (b), `episode` stays `ehag100`.** `definition="chk_024_01_5845df18 (ehag100 Sec 4.1.2 names SCORE2-HF and states what it estimates: individualized HF risk in people without HF)"`, and `tbl_ehag098-T4` survives inside `recommendation` as a labelled cross-episode citation: "population, age criterion and the do-not-sum footnote are Table 4 of the 2026 ESC Guidelines for the management of cardiovascular disease and chronic kidney disease (2026 CKD/ESC-ERA Table 4)". `tests/test_core_citations.py::test_a_cross_episode_citation_names_its_episode` is the guard that makes the old bare `tbl_ehag098-T4` definition fail. Pinned by `TestCalculatorMetadata::test_guideline_records_the_esc_anchor_and_the_publication`. |
| 2. No band or action changes | **Held.** `TestMeasureDeclarations::test_both_measures_publish_no_bands_and_share_one_reason`, `TestEnvelopeShape::test_one_standing_warning_names_both_unbanded_keys` and `TestEnvelopeShape::test_neither_measure_is_ever_banded` keep the nulls; `TestMeasureDeclarations::test_no_measure_declares_actions` keeps the ladders empty. |

Both re-verification findings are recorded now: T4's "Scores not for use in patients with kidney failure" caveat is quoted in the module docstring against the same node and stated in `description`, and §4.1.2's permissive language is labelled as such in `guideline.recommendation` ("the use of risk scores 'may be considered'; no recommendation class assigned") so it cannot be read as a class. `guideline.edition = "2026"` on every payload; `do_not_sum_with_score2_cvd` remains a standing warning.
