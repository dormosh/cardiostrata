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
| 1. The four-rung ladder is unsourced | **Applied as disclosure.** `guideline.bands` opens "no node prints this ladder as a category ladder: no ESC text gives a 2-point or 5-point band floor" and names three numeric statements: `chk_052_03_c45101e7` — **Section 10.1.2 Bleeding risk assessment in the 2020 ESC Guidelines for the diagnosis and management of atrial fibrillation** — which calls "HAS-BLED 0 - 2" low risk, one point wider than this ladder's `low`; and for the `high` rung, "The `high` rung's 3 is ESC-printed as a cut, not as a band", citing `chk_032_03_c9a81162` (`ehx419`) "a high risk of bleeding (e.g. HAS-BLED score ≥3) is not a reason to withhold OAC" and `chk_125_03_c866eb74` (`ehy339`), which names "HAS-BLED ≥3" for more regular review — neither carries a class. Every result carries a `scales_disagree` warning naming both bandings, both sources and the boundary in dispute (a score of 2 is `moderate` here, "low risk" there): `TestBandLadderProvenance::test_bands_names_the_numeric_statements_and_denies_the_category_ladder` and `::test_the_message_names_both_ladders_both_sources_and_the_boundary`. Adopting the 0-2 reading would have re-banded every patient at 2, so the rungs stayed and the disagreement is stated instead. The rung that *is* ESC-printed is `high` at 3 — as an ungraded cut in two other episodes, not as a category table. |
| 2. Fix the episode mismatch | **Applied by labelling, not by re-sourcing.** `definition="tbl_ehaa612-T10 (2020 AF; the 2024 AF guideline prints no HAS-BLED component table and recommends no specific bleeding score)"`, and `guideline.bands` adds `chk_045_02_22634bdf` (**Section 6.7.1. Assessment of bleeding risk in the 2024 ESC Guidelines for the management of atrial fibrillation**) as the reason there is no 2024 ladder to adopt in their place. `tests/test_core_citations.py::test_a_cross_episode_citation_names_its_episode` is what forces the "(2020 AF …)" suffix: an unqualified cross-episode citation now fails the suite. |
| 3. The reference case for a Class III prohibition | **Held, and now two standing warnings.** The III/B row remains prose in `guideline.recommendation` ("bleeding scores are not to be used to decide on starting or withdrawing anticoagulation", cited to `tbl_ehae176-ILT12`, printed as **Recommendation Table 12**) and in `description`; `actions` stays null with that reason recorded in `tests/test_band_action_consistency.py`. `recommendation_superseded` (2026-10-15) and `scales_disagree` (new) are the only two standing warnings — `TestSupersededRecommendationWarning::test_only_the_two_standing_warnings_are_emitted`. A prohibition form for `Action` remains ADR-0004 known gap 3. |

`guideline.edition = "2024"` now travels on every payload, so the edition the result is graded under is stated beside the 2020 nodes it quotes.

**Amended on the 2026-12-24 verification pass.** Two sentences the closure had written into `guideline.bands` and into the `scales_disagree` message were false against the corpus, and **this status block repeated both** in its first draft — the row above now carries the corrected declarations.

| What the closure said | What the nodes print |
|---|---|
| "the corpus's only numeric HAS-BLED statement" (`chk_052_03_c45101e7`) | `chk_032_03_c9a81162` (`ehx419`, 2017 DAPT) prints "a high risk of bleeding (e.g. HAS-BLED score ≥3) is not a reason to withhold OAC"; `chk_125_03_c866eb74` (`ehy339`, 2018 ESH) prints "…particularly high risk (e.g. HAS-BLED ≥3)…" for more regular review. Both are now declared in `guideline.bands`, each with its episode named, because the `high` rung's floor of 3 **is** ESC-printed — as an ungraded cut, not as a category ladder. |
| "No ESC node publishes the 2 / 3 / 5 floors" | Narrowed to "no ESC text gives a 2-point or 5-point band floor" — the 3 stands, ungraded. |
| `scales_disagree`: "This calculator's ladder calls 0-1 low, 2-3 moderate, 3-4 high and >=5 very high" | Self-contradictory: 3 resolves to `high` on the declared floors. The message now reads "0-1 low, 2 moderate, 3-4 high and >=5 very high", pinned by `TestBandLadderProvenance::test_the_message_names_both_ladders_both_sources_and_the_boundary`, and the reason string now says "No ESC node prints the 2 / 3 / 5 floors as categories - the >=3 it does print is a high-bleeding-risk cut carrying no class". |

§4's verdict "no ESC table prints HAS-BLED categories at all" survives only in this narrower form: no *table* bands HAS-BLED, and the ≥3 that does appear carries no class and sits in two guidelines that are not the declared episode. The audit's §7 negative ("no HAS-BLED value-conditioned action in either edition") was about the two AF episodes and still holds; the two new citations are from `ehx419` and `ehy339`, and both are prohibitions or review-frequency statements rather than actions keyed to the score.

**Ruling, recorded 2026-12-24.** The declared episode stays `ehae176` even though that guideline prints no HAS-BLED number: `guideline.edition` is the stance a caller is shown, and the current ESC stance on bleeding scores is 2024's — no specific score recommended, and using one to decide anticoagulation is Class III, Level B (`tbl_ehae176-ILT12`). The 2020 episode supplies the component table and the "0 - 2" low-risk reading, and every numeric citation names the episode it came from — the mechanism that keeps them attributable is `tests/test_core_citations.py::test_a_cross_episode_citation_names_its_episode`, which fails any cross-episode node written without its episode code. Switching `episode` to `ehaa612` would misreport which edition a result rests on and would buy no category ladder in exchange. The reason is written in the module above `guideline = Guideline(...)`, not only here.

**Method correction to §4, §5 and §7 (METHOD rule 10).** §4's row is scoped correctly ("no node in `ehaa612` or `ehae176` prints HAS-BLED strata") and then widens past its own scope in the same cell — "the audit finding is stronger — **no ESC table prints HAS-BLED categories at all**" — which §5 repeats as "ESC publishes **no risk categories** for it". §7 lists `get_node` on three AF nodes and nothing outside them, so no sweep supports the corpus-wide phrasing. `mcp__esc_guidelines_search HAS-BLED` with no `episode` returns the two misses outright, `chk_032_03_c9a81162` (`ehx419`) and `chk_125_03_c866eb74` (`ehy339`); a sweep of `docs/audit/esc-index/nodes.jsonl` finds the string in four episodes — `ehaa612`, `ehx419`, `ehy339` and a future-needs list mention in `ehac244` (`chk_112_04_77c5c7b1`) — and **not** in the declared `ehae176`. The bounded claim the corpus supports, and the one now on the result: no node prints a HAS-BLED **category ladder**; a "HAS-BLED ≥3" **high-bleeding-risk cut** is printed twice, ungraded and outside the declared episode. §2's alias list (`HAS-BLED`) was adequate; the search was scoped narrower than the finding.
