# Grounding audit — `reveal2`
**Declared episode**: `ehac237` (2022 ESC/ERS pulmonary hypertension) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="chk_054_02_9a23d970"  bands=None
recommendation="chk_054_02_9a23d970 (…references the REVEAL 2.0 risk score calculator among the
                tools developed from the US REVEAL registry; no recommendation class is assigned)"
measure pah_mortality_points  label="REVEAL 2.0 PAH risk points"  unit=points  precision=0  horizon=1y
  BandLadder: low/None · intermediate/7 · high/9
  Action(at_least=8,  "referral for lung transplantation", source="tbl_ehac237-T20")
  Action(at_least=11, "listing for lung transplantation",  source="tbl_ehac237-T20")
```
Citations: `chk_054_02_9a23d970` = body text §6.2.7; `tbl_ehac237-T20` = **Table 20 — "Criteria for lung transplantation and listing in patients with PAH"** (§6.3.8).

## 2. Aliases searched
`REVEAL`, `REVEAL 2.0`, `REVEAL risk score`, `REVEAL Lite`, `risk score calculator`, `lung transplantation referral`, `lung transplantation listing`.

## 3. Mentions found

**(a) §6.2.7, `chk_054_02_9a23d970` — TOOL ENDORSEMENT ONLY.**
> "Other risk-stratification tools have been developed from the US REVEAL, including the **REVEAL 2.0 risk score calculator**, and an abridged version (REVEAL Lite 2)."

No class, no level, no action conditioned on a value. The declaration's parenthetical is accurate.

**(b) Table 20 — ACTION AT A THRESHOLD. The only threshold-attached REVEAL action in the corpus.**
> Referral: "ESC/ERS intermediate–high or high risk **or REVEAL risk score >7** on appropriate PAH medication"
> Listing: "ESC/ERS high risk **or REVEAL risk score >10** on appropriate PAH medication, usually including i.v. or s.c. prostacyclin analogues"

No class/level printed in this table.

**(c) §6.2.3, `chk_050_01_05929d58` — validation/limitation statement.**
> "…RAP and PVR in **REVEAL risk scores**, and RAP, CI, and SvO₂ in the ESC/ERS risk-stratification table."

**(d) Elsewhere in `ehac237`** — "REVEAL risk score developed for PAH has been validated in medically treated patients with CTEPH…" (a cross-condition mention, not an action).

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehac237` | **Correct** | named in §6.2.7 and used in Table 20 |
| `definition=chk_054_02_9a23d970` | **Correct** | that chunk is where the score is introduced |
| `recommendation=chk_054_02_9a23d970` + "no class assigned" | **Correct** | the mention carries no class/level |
| `bands=None` while a `BandLadder` is declared | **Honest, and the module says so** | no node prints REVEAL 2.0 strata. Module comment: "the 7 / 9 category boundaries are printed by no node in the corpus" |
| ladder floors `7` / `9` | **NOT GROUNDED in ESC** | verified: T16, T18 and T20 print no REVEAL category boundaries. These come from the external REVEAL publication |
| `Action(at_least=8)` from T20 | **Grounded, conversion correct** | ">7" on an integer grid → `at_least=8` (design §6.3) |
| `Action(at_least=11)` from T20 | **Grounded, conversion correct** | ">10" → `at_least=11` |
| class/level on the actions | **None to carry** | Table 20 prints no class/level |

**Open unit question.** Table 20 writes "REVEAL risk score >7" and ">10" **without units**. The calculator treats them as points on its `pah_mortality_points` scale (the module states this as fact: "stated on the REVEAL 2.0 point scale"). The corpus never disambiguates, and the published REVEAL 2.0 strata are conventionally expressed as 1-year mortality *probability* (<7% / 7–10% / >10%), which would make these percentages rather than points. If they are percentages, the two actions are attached to the wrong measure. **This is the single largest unresolved risk in this calculator** and the module's own standing `_PUBLISHED_RANGE_GAP` warning already concedes the range is unverified against any source.

## 5. Risk meaning vs recommended action
**Meaning.** REVEAL 2.0 is a points calculator (12 variables) predicting 1-year all-cause mortality. ESC names it as an available tool and cites its validation, including in CTEPH, and notes RAP and PVR are among its variables. **ESC publishes no strata for it.**

**Action.** Exactly one ESC threshold-attached action exists: transplant referral at ">7" and listing at ">10" (Table 20). Whether those numbers are points or percent is undetermined in-corpus.

## 6. Recommendations (not implemented)
1. Resolve the unit of Table 20's ">7" / ">10" against the primary REVEAL 2.0 publication before treating either action as ESC-grounded. If they are percentages, the actions must move to a percent measure or be dropped.
2. Keep `bands=None`: the 7/9 floors are external. Consider labelling the ladder's provenance as `primary_publication` rather than leaving it looking ESC-adjacent.
3. Note that Table 20 offers the ESC/ERS strata **or** the REVEAL number as alternatives — a caller reading only `reveal2` sees one half of an either/or.

## 7. Search trail
`get_node` on `chk_054_02_9a23d970` and `tbl_ehac237-T20` (full rows); `list_tables` for `ehac237` (24 tables, **no Recommendation-Table family in this episode at all**); grep of `ehac237` body for every REVEAL spelling. Negative: no node in `ehac237` prints REVEAL category boundaries or a class/level for a REVEAL action.

## Status (2026-12-24)

The unit question is still open, and the closure recorded it instead of resolving it: both Table 20 actions remain on the points measure, and `guideline.bands` stays null. Ladder untouched: `low/None · intermediate/7 · high/9`.

| §6 item | Now |
|---|---|
| 1. Resolve the unit of ">7" / ">10" before treating either action as ESC-grounded | **Not resolved.** `90ab472` kept `Action(at_least=8, "referral for lung transplantation")` and `Action(at_least=11, "listing for lung transplantation")`, both sourced to `tbl_ehac237-T20` (**Table 20 of the 2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension**), with the integer-grid conversion stated in the comment above the declaration and its limits named: "these are transplant thresholds, not this ladder's band floors: the 7 / 9 category boundaries are printed by no node in the corpus." `clazz`/`level` stay null because Table 20 prints none. Pinned by `TestEnvelopeShape::test_the_transplant_thresholds_are_declared_as_actions`; the doubt reaches a caller only through the standing `guideline_gap` (`TestStandingGuidelineGap::test_the_message_names_the_unverified_range_and_the_open_check`). |
| 2. Keep `bands=None`; label the ladder's provenance | **Applied.** `guideline.bands` stays null by decision, and the docstring plus the standing warning say the strata and their quoted 12-month rates (<2.6% / 6.2-7.0% / >10.7%) "are carried here from the calculator's own prose". `primary_publication` was unset when `90ab472` landed — the review pass that followed declared it: Benza RL, et al., *Chest* 2019;156(2):323-337 (PMID 30772387), the REVEAL 2.0 paper, so the ladder's provenance is named where a caller can read it. Item 1's unit question closed in the same pass, as a stated reading rather than a quote: the comment above the actions now argues **points** (the measure is an integer total; a 7% probability would fall inside the low band's own <2.6-6.2% range). |
| 3. Note that Table 20 offers the ESC/ERS strata **or** the REVEAL number | **Applied in the comment**, which quotes both rows in full ("ESC/ERS intermediate-high or high risk or REVEAL risk score >7 on appropriate PAH medication"; "…high risk or REVEAL risk score >10…"), and in `guideline.recommendation`, which scopes `chk_054_02_9a23d970` (**Section 6.2.7…**) to a mention with no class. |

`tests/test_band_action_consistency.py` carries this module as its **only** excuse corpus-wide — 8 and 11 sit off the 7/9 ladder deliberately — and `::test_every_excuse_is_still_needed` fails if the excuse outlives the mismatch. `guideline.edition = "2022"`.
