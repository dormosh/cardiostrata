# Grounding audit — `smart2_hf`
**Declared episode**: `ehag100` (2026 ESC Guidelines for the management of heart failure) · **Audited**: 2026-10-14

## 1. What the calculator declares

```python
guideline = Guideline(
    episode="ehag100",
    definition="tbl_ehag098-T4",
    recommendation="chk_024_01_5845df18 (ehag100 Sec 4.1.2 names SMART2-HF; no recommendation class assigned)",
    primary_publication="Reitsma TH, Lim CE, Gynnild MN, et al. Prediction of incident heart failure in established atherosclerotic disease: the SMART2-HF model.",
)
```

2 measures declared `NoBandsPublished(_NO_BANDS_REASON)`. No band ladder, no actions.

## 2. Aliases searched

`SMART2-HF`, `SMART2 HF`, `SMART2-HF`, `UCC-SMART`, `incident heart failure ASCVD`, `Reitsma`, `HF prevention ASCVD`.

Searched: full node graph of `ehag100`; full node graph of `ehag098`; all ILT tables in both episodes; `nodes.jsonl` across all 42 episodes.

## 3. Mentions found

### 3.1 `ehag100` — the declared episode

**(a) §4.1.2, `chk_024_01_5845df18` — TOOL ENDORSEMENT ONLY**

> "To assist in more individualized HF risk estimation, the use of risk scores may be considered. In addition to risk scores to predict HFH and mortality among ambulatory patients with established HF several risk scores for primary HF prevention have been developed. The American Heart Association (AHA) PREVENT-HF risk score and the ESC SCORE2-HF were both derived to estimate risk in people without pre-existing HF over a 10-and 30-year horizon. The ESC risk scores have been calibrated for low-, moderate-, high-, and very high-risk countries to fit the European population. The ESC SMART2-HF risk score was derived to estimate 10-year risk of HF in people with pre-existing ASCVD. These risk scores are described in Supplementary data online, Section S1 and Figure S1."

- **Category**: tool endorsement only.
- **Class/level**: none assigned.
- **Risk categories**: none published.

No ILT table in `ehag100` assigns a class to SMART2-HF. ILT1 ("Recommendations for prevention of heart failure") contains no row about risk scores.

### 3.2 `ehag098` — the 2026 CKD episode (NOT the declared episode)

**(b) Table 4, `tbl_ehag098-T4` — TOOL ENDORSEMENT (different episode)**

Title: "Scores for estimating risk of cardiovascular disease incorporating estimated glomerular filtration rate"

The table lists SMART2-HF under population "With pre-existing ASCVD and without HF", age "≥40 years", outcome "Incident HF".

Footnote: "Scores not for use in patients with kidney failure. Risk of ASCVD and HF from separate equations should not be summed as combined estimates could be inflated."

- **Category**: tool endorsement only (a reference table listing available scores).
- **Class/level**: none — this is a Table (T-family), not a Recommendation Table (ILT-family).
- **Episode mismatch**: `tbl_ehag098-T4` belongs to `ehag098` (2026 CKD), NOT `ehag100` (2026 HF). Already flagged in `docs/audit/esc-index/GATE.md` §B.

### 3.3 Other episodes

No mention of SMART2-HF found in any other episode.

## 4. Verdict per declared element

| Declared | Verdict | Evidence |
|---|---|---|
| `episode="ehag100"` | **Correct** | ehag100 names SMART2-HF in §4.1.2 |
| `definition="tbl_ehag098-T4"` | **Wrong episode** | This node belongs to `ehag098` (2026 CKD), not `ehag100` (2026 HF). Flagged in GATE.md §B. |
| `recommendation="chk_024_01_5845df18 (no class)"` | **Correct** | ehag100 §4.1.2 names SMART2-HF, assigns no class/level |
| 2 × `NoBandsPublished` | **Correct** | No risk categories published for SMART2-HF in ehag100, ehag098, or any other episode |
| No band ladder | **Correct** | No node in the corpus publishes cut-offs for SMART2-HF |
| No actions | **Correct** | No clinical action is conditioned on a SMART2-HF value |

## 5. Risk meaning vs recommended action

**What the score means.** SMART2-HF predicts 10-year risk of incident heart failure in individuals with established atherosclerotic cardiovascular disease (ASCVD) but without prior HF, calibrated for European regions. The 2026 ESC HF guideline names it as a tool for "more individualized HF risk estimation" in stage A patients with pre-existing ASCVD. The 2026 CKD guideline's Table 4 lists it among eGFR-incorporating scores.

**What action follows.** None. No class is assigned. No threshold triggers any clinical action. The guideline says "the use of risk scores may be considered" — permissive, not directive.

## 6. Recommendations (not implemented)

1. **Fix the episode mismatch on `definition`**: `tbl_ehag098-T4` is from `ehag098`. Either (a) change `episode` to `ehag098`, or (b) keep `episode="ehag100"` and use `chk_024_01_5845df18` as both definition and recommendation (it states what the score is for), citing `tbl_ehag098-T4` only for the do-not-sum warning.
2. No band or action changes needed; the `NoBandsPublished` declarations are correct.

## 7. Search trail

- `ehag100_node_graph.json`: searched all nodes for "SMART2-HF" — found only `chk_024_01_5845df18` and its parent section.
- `ehag098_node_graph.json`: found `tbl_ehag098-T4` which lists SMART2-HF.
- All 28 ILT tables in `ehag100`: none mention SMART2-HF. ILT1 (prevention recommendations) has no risk-score row.
- `nodes.jsonl` (all 42 episodes): no title or label contains "SMART2-HF".
- Negative: substring "SMART2" hits `SMART2` (the vascular-event score) in `ehag098` Table 4 but that is a different score.

### Re-verification (2026-10-14)
`chk_024_01_5845df18` and `tbl_ehag098-T4` re-read in full via `ecs-guidelines_get_node` during the 2026-10-14 verification pass. §4.1.2 names SMART2-HF verbatim ("derived to estimate 10-year risk of HF in people with pre-existing ASCVD"); T4 lists SMART2-HF with age ≥40 and outcome "Incident HF". Episode mismatch to `ehag098` confirmed. T4's "not for use in patients with kidney failure" caveat applies and was not previously recorded. Earlier `..._structured.json` trail entries are superseded.

## Status (2026-12-24)

Item 1 applied as option (b); item 2 held. Both HF measures stay `NoBandsPublished` on the shared reason; the four non-risk measures remain `NotApplicable`.

| §6 item | Now |
|---|---|
| 1. Fix the episode mismatch on `definition` | **Applied — option (b), `episode` stays `ehag100`.** `definition="chk_024_01_5845df18 (ehag100 Sec 4.1.2 names SMART2-HF and states what it estimates: incident HF in people with established ASCVD)"`; `tbl_ehag098-T4` survives only inside `recommendation`, with its episode written out ("population, age criterion and the do-not-sum footnote are Table 4 of the 2026 ESC Guidelines for the management of cardiovascular disease and chronic kidney disease (2026 CKD/ESC-ERA Table 4)"). `tests/test_core_citations.py::test_a_cross_episode_citation_names_its_episode` is what forces the qualifier. Pinned by `TestCalculatorMetadata::test_guideline_records_the_esc_anchor_and_the_publication`. |
| 2. No band or action changes | **Held.** `TestEnvelopeShape::test_no_measure_is_ever_banded` and `::test_one_standing_warning_names_both_hf_measures_only` keep the two null bands and name exactly those keys; `TestMeasureDeclarations::test_no_measure_declares_actions` keeps the ladders empty. |

Both §7 re-verification findings are recorded: T4's "Scores not for use in patients with kidney failure" is quoted in the module docstring against the same node and stated in `description`, and `do_not_sum_with_smart2` remains a standing warning. §4.1.2's "may be considered" is labelled in `guideline.recommendation` as language with no class attached. `guideline.edition = "2026"` now travels on every payload.
