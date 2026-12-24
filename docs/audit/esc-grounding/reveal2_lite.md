# Grounding audit — `reveal2_lite`
**Declared episode**: `ehac237` (2022 ESC/ERS pulmonary hypertension) · **Audited**: 2026-10-14
Shares its evidence base with `reveal2`; see that file for the full Table 20 and §6.2.7 quotations.

## 1. What the calculator declares
```
definition="chk_054_02_9a23d970"  bands=None
recommendation="chk_054_02_9a23d970 (…references REVEAL Lite 2 as the abridged version of the
                REVEAL 2.0 risk score calculator; no recommendation class is assigned)"
primary_publication="Benza RL, et al. Chest. 2021;159(1):337-346."
measure pah_mortality_points  label="REVEAL Lite 2 PAH risk points"  unit=points  precision=0  horizon=1y
  BandLadder: low/None · intermediate/6 · high/8
  actions = None
```

## 2. Aliases searched
`REVEAL Lite`, `REVEAL Lite 2`, `abridged`, `REVEAL risk score`, `Lite`.

## 3. Mentions found

**(a) §6.2.7, `chk_054_02_9a23d970` — TOOL ENDORSEMENT ONLY.**
> "Other risk-stratification tools have been developed from the US REVEAL, including the REVEAL 2.0 risk score calculator, and **an abridged version (REVEAL Lite 2)**."

**(b) A second, more substantive mention exists in `ehac237` and is NOT cited by the module:**
> "**REVEAL Lite 2 provides accurate prediction when one key variable (WHO-FC, 6MWD, or BNP/NT-proBNP)**…"

This is a validation statement about Lite 2 specifically. The module cites only the naming sentence.

**(c) Table 20 — the only threshold-attached REVEAL action, stated for REVEAL 2.0, not Lite 2.**
> "…or **REVEAL risk score >7**…" / "…or **REVEAL risk score >10**…"

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehac237` | **Correct** | named in §6.2.7 |
| `definition` / `recommendation` = `chk_054_02_9a23d970` | **Correct but incomplete** | right node for the naming; a second chunk carrying the Lite 2 validation statement is uncited |
| "no recommendation class is assigned" | **Correct** | no class/level anywhere for Lite 2 |
| `bands=None` with a declared `BandLadder` | **Honest** | no node prints Lite 2 strata; module states the reachable range is 1–14 and the strata are unverified |
| ladder floors `6` / `8` | **NOT GROUNDED in ESC** | external (Benza 2021). Correctly attributed to `primary_publication` |
| `actions = None` | **Correct, and the reasoning is exemplary** | module: T20's ">7"/">10" are "stated on the REVEAL 2.0 point scale, and Lite 2's six-item scale is a different set of numbers. Borrowing those cut-offs would attach a threshold to a measure it was never stated on" |

## 5. Risk meaning vs recommended action
**Meaning.** REVEAL Lite 2 is the abridged six-item REVEAL calculator predicting 1-year all-cause mortality. ESC names it and reports that it "provides accurate prediction when one key variable" is available. ESC publishes no strata for it.

**Action.** **None in ESC for Lite 2.** The only REVEAL threshold action belongs to REVEAL 2.0's different scale. `actions: null` here is a verified finding, not a gap — the reason should be visible to the caller.

## 6. Recommendations (not implemented)
1. Cite the Lite 2 validation sentence alongside the naming sentence — it is the stronger of the two mentions.
2. This module is the corpus's clearest example of the **tool-endorsement-only** category: named, validated, no action conditioned on its value. Use it as the reference case for that state.
3. Its refusal to borrow REVEAL 2.0's thresholds is the correct application of the threshold-must-bind-to-the-score rule; `reveal2` should be re-examined against the same standard (see that file's unit question).

## 7. Search trail
`get_node` on `chk_054_02_9a23d970`; grep of `ehac237` body for all REVEAL spellings (found the additional Lite 2 validation chunk); `list_tables` for `ehac237`. Negative: no Lite 2 strata, class, level or threshold-attached action anywhere in the 42-episode corpus.

## Status (2026-12-24)

Item 1 applied inside the module (as a comment naming the second node, not as a citation field); items 2 and 3 held. Ladder untouched: `low/None · intermediate/6 · high/8`, `actions` null.

| §6 item | Now |
|---|---|
| 1. Cite the Lite 2 validation sentence alongside the naming sentence | **Recorded in the module, quoted with its limitation.** The comment above the declaration names `chk_054_05_bd5610e8` for "REVEAL Lite 2 provides accurate prediction when one key variable (WHO-FC, 6MWD, or BNP/NT-proBNP) is unavailable, but is no longer accurate when two of these variables are missing", and adds that both chunks are "prose with no class". `guideline.definition`/`recommendation` stay on the naming node `chk_054_02_9a23d970` (**Section 6.2.7. Comprehensive prognostic evaluation, risk assessment, and treatment goals in the 2022 ESC/ERS Guidelines…**); the limitation sentence was not promoted to a citation field. |
| 2. Reference case for tool-endorsement-only | **Held.** `guideline.recommendation` states "no recommendation class is assigned"; `actions` is null and its reason is checked in `tests/test_band_action_consistency.py` ("actions\` stays null for a sharper reason than absence…"); `TestEnvelopeShape::test_measure_declares_no_actions` keeps it null, and `::test_ladder_differs_from_reveal2_on_the_same_key` records that the two modules do not share floors on the same measure key. |
| 3. Re-examine `reveal2` against the same standard | **Done, and the difference is now structural rather than rhetorical.** `reveal2` keeps the Table 20 actions because that row names REVEAL; this module refuses them because its six-item scale is a different set of numbers. `reveal2`'s audit now carries the same unit question as still open. |

The standing `guideline_gap` is scoped to Lite 2 and makes no negative claim about the corpus (`TestStandingGuidelineGap::test_the_message_is_scoped_to_lite_and_makes_no_negative_claim`), which is the shape the audit's §5 asked for. `primary_publication` (Benza 2021) is unchanged; `guideline.edition = "2022"` now states which ESC text the mention sits in.
