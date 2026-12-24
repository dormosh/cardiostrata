# Grounding audit — `rcri`
**Declared episode**: `ehac270` (2022 ESC cardiovascular assessment in non-cardiac surgery) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehac270-T6"  bands: not declared  recommendation="tbl_ehac270-ILT2 (Class I, Level B)"
measures mace_30d_pct and mace_index  both NoBandsPublished   actions: none
```
Citations: `tbl_ehac270-T6` = **Table 6 — "Risk score calculators"** (§4.1.1); `tbl_ehac270-ILT2` = **Recommendation Table 2 — "Recommendations for all patients scheduled for non-cardiac surgery"**.

## 2. Aliases searched
`RCRI`, `revised cardiac risk index`, `Lee score`, `risk index`, `MACE`, `30 day mortality`.

## 3. Mentions found

**(a) §4.1.1, `chk_028_02_d096a019` — outcome rates per score value.**
> "The RCRI estimates the risk of 30 day mortality, MI, or cardiac arrest, and is based on six variables. It has been validated in several countries and is easy to use. **A score of 0 indicates a 4% risk…; a score of 1 indicates a 6% risk; a score of 2, 10%; and a score of ≥3, 15%.**"

Also: "The RCRI can be used without a web connection, whereas the ACS NSQIP is procedure-specific and is only available on the web."

**(b) Table 6 — "Risk score calculators"** — the comparison table the score is described in.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `definition=T6` | **Correct** | Table 6 is where the calculator is presented alongside alternatives |
| `recommendation=ILT2 (Class I, Level B)` | **Carried on trust — not verified in this pass** | Recommendation Table 2 covers all patients scheduled for non-cardiac surgery; its rows were not opened. The class/level pairing is plausible but unconfirmed |
| `bands` not declared + `NoBandsPublished` | **Correct, with a nuance** | ESC publishes **no named risk categories** for RCRI. But it *does* publish a score→outcome-rate mapping (0→4%, 1→6%, 2→10%, ≥3→15%). That is not a band ladder — it is calibration — and it is currently invisible to the caller |
| no actions | **Correct** | no ESC action is conditioned on an RCRI value |
| `mace_index` measure | **Reasonable** | the text describes a count of six variables, not a probability; the dual-measure design matches that |

## 5. Risk meaning vs recommended action
**Meaning.** RCRI counts six clinical variables and estimates 30-day mortality/MI/cardiac arrest. ESC gives explicit event rates per score but draws no low/intermediate/high boundary.

**Action.** None conditioned on an RCRI value. ESC's graded peri-operative recommendations key on clinical assessment and functional capacity, not on RCRI.

## 6. Recommendations (not implemented)
1. **Surface the calibration table.** The 0→4% / 1→6% / 2→10% / ≥3→15% mapping is ESC-published and directly answers "what does my score mean?" — exactly the risk-meaning half the report is meant to separate from actions. It belongs in the payload (audit or assumptions), even though it is not a band ladder.
2. Verify `ILT2`'s class/level before the master report treats it as confirmed.
3. Correctly unbanded otherwise — a good example of `NoBandsPublished` being the honest answer rather than an evasion.

## 7. Search trail
`chk_028_02_d096a019` read in full via search; Table 6 and Recommendation Table 2 identified from the Phase 0 index. **Not opened:** `tbl_ehac270-ILT2`, `tbl_ehac270-T6` body.
