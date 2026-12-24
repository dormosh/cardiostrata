# Grounding audit — `has_bled`
**Declared episode**: `ehae176` (2024 ESC AF) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehaa612-T10"          # 2020 AF node, while episode is ehae176 (2024)
recommendation="tbl_ehaa612-T29 (Class I, Level B, 2020 AF) / tbl_ehae176-ILT12 (Class III, Level B, 2024 AF)"
bands: not declared
measure major_bleeding_points  BandLadder: low/None · moderate/2 · high/3 · very_high/5
  actions: not declared (null)
```
Citations: `tbl_ehaa612-T10` = **Table 10 — "Clinical risk factors in the HAS-BLED score"** (§10.1.2); `tbl_ehaa612-T29` = **Table 29**; `tbl_ehae176-ILT12` = **Recommendation Table 12 — "Recommendations for assessment of bleeding risk"** (§6.7.1).

## 2. Aliases searched
`HAS-BLED`, `bleeding risk`, `major bleeding`, `modifiable bleeding risk factors`, `ABC bleeding`.

## 3. Mentions found

**(a) Table 10 — DEFINITION SOURCE, current-in-2020.** Prints the seven HAS-BLED components with definitions and **"Points awarded 1 … Maximum score 9"**. Legitimate definition node.

**(b) Recommendation Table 12 (2024) — the load-bearing citation.**
> "Assessment and management of **modifiable bleeding risk factors is recommended** in all patients eligible for oral anticoagulation, as part of shared decision-making…" — **Class I, Level B**
> "**Use of bleeding risk scores to decide on starting or withdrawing oral anticoagulation is not recommended** in patients with AF to avoid under-use of anticoagulation." — **Class III, Level B**

**(c) Table 29 (2020) — the superseded counterpart.**
> "For bleeding risk assessment, a formal structured risk-score-based bleeding risk assessment is recommended… and to identify patients **potentially at high risk of bleeding** who should be scheduled for early and more frequent clinical review and follow-up." — **Class I, Level B**

Note: this row keys its action on *"potentially at high risk of bleeding"* and **names no score cut-off**.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehae176` | **Correct choice** — 2024 is current | the 2024 Class III row is the operative statement |
| `definition=tbl_ehaa612-T10` | **Episode mismatch** | a 2020 node cited by a module declaring 2024. The content is right (HAS-BLED's components are unchanged), but the citation crosses editions without saying so |
| ladder `2 / 3 / 5` (low ≤1, moderate 2, high 3–4, very_high ≥5) | **NOT GROUNDED in either episode** | no node in `ehaa612` or `ehae176` prints HAS-BLED strata. Table 29 says "potentially at high risk" with no number. The repo's own `docs/calculators.md` already flags a related disagreement (corpus 0–2 low vs ladder 0–1); the audit finding is stronger — **no ESC table prints HAS-BLED categories at all** |
| `recommendation` with both classes | **Correct and exemplary** | both rows verified verbatim, both classes and levels accurate, editions labelled |
| standing `recommendation_superseded` warning | **Correct** | the 2024 Class III genuinely reverses the 2020 Class I use |
| `actions` null | **Correct, with documented reasoning** | the graded 2024 statement is a *prohibition*, not an action at a threshold; the 2020 action names no cut-off |

## 5. Risk meaning vs recommended action
**Meaning.** HAS-BLED scores 0–9 bleeding risk factors. ESC publishes **no risk categories** for it. Its current ESC role is narrow: identifying *modifiable* bleeding risk factors.

**Action.** ESC 2024 **prohibits** using bleeding scores to decide anticoagulation (Class III, Level B). ESC 2020 recommended structured bleeding assessment (Class I, Level B) but tied its follow-up action to "potentially at high risk", not to a number. So there is no ESC action conditioned on a HAS-BLED value — in either edition.

## 6. Recommendations (not implemented)
1. **The four-rung ladder is unsourced.** Either mark it as calculator-authored/external, or drop the banding. This is the corpus's clearest case of a band ladder with no ESC category table behind it.
2. Fix the episode mismatch: cite `ehaa612-T10` with its edition named, or find the 2024 component table.
3. This calculator is the reference case for a **Class III prohibition** — the escalation-only action model has no form for it, and the standing warning is currently the only way it reaches a caller.

## 7. Search trail
`get_node` on `tbl_ehaa612-T10`, `tbl_ehaa612-T29`, `tbl_ehae176-ILT12` (all rows + footnotes). Negative: no HAS-BLED strata table in either AF episode; no HAS-BLED value-conditioned action in either edition.

## Status (2026-12-24)

Item 1 applied as provenance plus a disclosure rather than as deletion; item 2 applied by naming the edition, since no 2024 table exists to cite; item 3 unchanged. Ladder untouched: `low/None · moderate/2 · high/3 · very_high/5`.

| §6 item | Now |
|---|---|
| 1. The four-rung ladder is unsourced | **Applied as disclosure.** `guideline.bands` opens "no ESC node prints this ladder's 2 / 3 / 5 floors" and names the one numeric statement in the corpus: `chk_052_03_c45101e7` — **Section 10.1.2 Bleeding risk assessment in the 2020 ESC Guidelines for the diagnosis and management of atrial fibrillation** — which calls "HAS-BLED 0 - 2" low risk, one point above this ladder's low/moderate boundary. Every result carries a `scales_disagree` warning naming both bandings, both sources and the boundary in dispute (a score of 2 is `moderate` here, "low risk" there): `TestBandLadderProvenance::test_bands_names_the_only_numeric_statement_and_denies_the_rungs` and `::test_the_message_names_both_ladders_both_sources_and_the_boundary`. Adopting the 0-2 reading would have re-banded every patient at 2, so the rungs stayed and the disagreement is stated instead. |
| 2. Fix the episode mismatch | **Applied by labelling, not by re-sourcing.** `definition="tbl_ehaa612-T10 (2020 AF; the 2024 AF guideline prints no HAS-BLED component table and recommends no specific bleeding score)"`, and `guideline.bands` adds `chk_045_02_22634bdf` (**Section 6.7.1. Assessment of bleeding risk in the 2024 ESC Guidelines for the management of atrial fibrillation**) as the reason there is no 2024 ladder to adopt in their place. `tests/test_core_citations.py::test_a_cross_episode_citation_names_its_episode` is what forces the "(2020 AF …)" suffix: an unqualified cross-episode citation now fails the suite. |
| 3. The reference case for a Class III prohibition | **Held, and now two standing warnings.** The III/B row remains prose in `guideline.recommendation` ("bleeding scores are not to be used to decide on starting or withdrawing anticoagulation", cited to `tbl_ehae176-ILT12`, printed as **Recommendation Table 12**) and in `description`; `actions` stays null with that reason recorded in `tests/test_band_action_consistency.py`. `recommendation_superseded` (2026-10-15) and `scales_disagree` (new) are the only two standing warnings — `TestSupersededRecommendationWarning::test_only_the_two_standing_warnings_are_emitted`. A prohibition form for `Action` remains ADR-0004 known gap 3. |

`guideline.edition = "2024"` now travels on every payload, so the edition the result is graded under is stated beside the 2020 nodes it quotes.
