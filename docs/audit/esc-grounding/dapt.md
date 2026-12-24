# Grounding audit — `dapt`
**Declared episode**: `ehx419` (2017 ESC focused update on DAPT) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="chk_017_02_a44dfbb3"  bands="chk_017_02_a44dfbb3"  recommendation="tbl_ehx419-T7 (Class IIb, Level A)"
measure dapt_points  BandLadder: low/None · high/2    actions: none declared
```
Citations: `chk_017_02_a44dfbb3` = body text §3.5; `tbl_ehx419-T7` = **Table 7 — "Use of risk scores as guidance for the duration of dual antiplatelet therapy"**; `tbl_ehx419-T3` = **Table 3 — "Risk scores validated for dual antiplatelet therapy duration decision-making"** (uncited).

## 2. Aliases searched
`DAPT score`, `DAPT`, `PRECISE-DAPT`, `prolonged DAPT`, `stent thrombosis`.

## 3. Mentions found

**(a) §3.5, `chk_017_02_a44dfbb3` — BAND SOURCE. Prints the boundary and names the categories.**
> "This prediction rule identified nine factors… resulting in a **score ranging from −2 to +10**. Within the DAPT trial, a **high-risk score (i.e. a score ≥2)** selected patients who showed a reduction in MI/stent thrombosis and cardiovascular or cerebrovascular events risk (NNT for benefit = 34) after a prolonged, 30-month DAPT, with only a modest increase in bleeding risk (NNT for harm = 272). In turn, a **low-risk score (<2)** selected patients… who **did not derive any reduction of ischaemic events from prolonging DAPT**, with a significant increase in moderate/major bleeding (NNT for harm = 64)."

Note the chunk opens with the marker `[ehx419-T3]`, i.e. it is the prose commentary on **Table 3**.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `bands=chk_017_02_a44dfbb3` | **Content correct, node choice suboptimal** | the ≥2 / <2 boundary and the labels "high-risk score"/"low-risk score" are printed in this chunk. But **Table 3** is the table the chunk annotates and is the natural band node; `precise_dapt` cites T3 for the same kind of claim |
| ladder `high/2` | **FULLY GROUNDED** | "a score ≥2" verbatim; `at_least=2` on an integer grid is exact |
| `definition=` same chunk | **Correct** | it is where the score's derivation, range and nine factors are described |
| `recommendation=T7 (Class IIb, Level A)` | **Plausible** | Table 7 is the DAPT-duration recommendation table; class/level not re-verified here |
| `actions` none declared | **Under-declared** | the guideline states an action consequence at the boundary — prolonged DAPT benefits ≥2 and harms <2 — but phrases it as trial outcome, not a graded recommendation. A note would be honest; an `Action` would overstate |
| **currency** | **Unflagged** | `ehx419` is a **2017** focused update. The 2023 ACS guideline (`ehad191`) is the current ESC treatment framework for DAPT duration, and this module carries no currency signal |

## 5. Risk meaning vs recommended action
**Meaning.** The DAPT score ranges −2 to +10 and stratifies net benefit of *prolonging* DAPT beyond 12 months post-PCI. ESC publishes exactly one boundary: ≥2 high-risk, <2 low-risk.

**Action.** ESC's statement is prognostic/efficacy ("selected patients who showed a reduction…"), not a graded recommendation keyed to the score. Table 7 carries the graded guidance.

## 6. Recommendations (not implemented)
1. Re-point `bands` to **Table 3** for consistency with `precise_dapt`, keeping the chunk as `definition`.
2. **Add a currency signal.** A 2017 focused update anchoring DAPT-duration advice in a corpus that contains the 2023 ACS guidelines needs an edition note.
3. Consider a note (not an action) that <2 predicts *harm* from prolongation — the escalation-only ladder cannot express it.

## 7. Search trail
`get_node` on `chk_017_02_a44dfbb3` (full text); node titles for `ehx419-T3`/`T7` from the Phase 0 index. Tables T3 and T7 not opened — class/level for the recommendation is carried on trust from the module and should be re-checked if the actions are ever declared.

## Status (2026-12-24)

Items 2 and 3 applied; item 1 declined, with the refusal written into `guideline.bands` rather than left in a commit message. No ladder change: `low/None · high/2`.

| §6 item | Now |
|---|---|
| 1. Re-point `bands` to **Table 3** | **Declined.** `guideline.bands` names both nodes: `chk_017_02_a44dfbb3` — "Section 3.5 Risk stratification tools for ischaemia and bleeding risks in the 2017 ESC focused update…" — for the prose that prints "a high-risk score is >= 2 and a low-risk score < 2", plus the reason `tbl_ehx419-T3` is not used for the banding: it "is the risk-score table but prints the PRECISE-DAPT cut-off only, so it cannot band this ladder". The scraped Table 3 carries no DAPT-score decision column, unlike the `Score ≥25 → Short DAPT` row `precise_dapt` cites. |
| 2. Add a currency signal | **Applied at the envelope level.** `guideline.edition = "2017"` and `guideline.title` (the 2017 focused update) are derived from `episode` by the base, so a hand-written edition cannot survive — `tests/test_core_citations.py::test_a_dated_guideline_names_its_guideline` and `::test_the_base_overrides_a_hand_written_title_or_edition`. The payload now says it is acting on 2017 text; nothing in the module claims the 2023 ACS guideline repeats the boundary. |
| 3. A note that `<2` predicts harm | **Applied in `description`.** Both halves with their NNTs — benefit at ≥2 (NNT 34 benefit, 272 harm), and "below 2 prolongation gave no reduction in ischaemic events and a significant increase in moderate/major bleeding (NNT for harm 64)" — named as the half the escalation-only ladder cannot state. `actions` stays null and says why ("attaches no action to a score threshold"), which `tests/test_band_action_consistency.py::test_every_banded_measure_without_actions_states_why` requires to be present in the module. |

§7's caveat about `tbl_ehx419-T7` is unchanged: the module still declares `Table 7 (Use of risk scores as guidance for the duration of dual antiplatelet therapy) … (Class IIb, Level A)` and the closure verified that the **node** resolves, not that the quoted class and level match the row. No guard checks grade strings anywhere in the corpus.
