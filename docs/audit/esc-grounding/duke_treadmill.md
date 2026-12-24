# Grounding audit — `duke_treadmill`
**Declared episode**: `ehae177` (2024 ESC chronic coronary syndromes) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition: NOT DECLARED
bands="tbl_ehae177-ILT14"  recommendation="tbl_ehae177-ILT14 (Class I, Level B)"
measure dts_score  bands=DUKE_LADDER (module-local constant)  rungs ordered high/moderate/low
  floors: -10.0 and 5.0   (risk DECREASES as the score rises)
  Action(at_least=5.0, "good prognosis with limited need for downstream testing and revascularization",
         source="chk_021_03_6bfde87d")
```
Citation: `tbl_ehae177-ILT14` = **Recommendation Table 14 — "Recommendations for definition of high risk of adverse events"** (§3.3.5).

## 2. Aliases searched
`Duke Treadmill Score`, `DTS`, `exercise ECG`, `adverse event risk`, `high risk of adverse events`.

## 3. Mentions found — Recommendation Table 14, verbatim
> "An initial stratification of risk of adverse events is recommended based on basic clinical assessment (e.g. age, ECG, anginal threshold, diabetes, CKD, LVEF)." — **Class I, Level B**
> "**The use of one or more of the following test results is recommended to identify individuals at high risk of adverse events:** • exercise ECG: o **Duke Treadmill Score < −10**; • stress SPECT or PET… ≥10% of the LV myocardium; • stress echocardiography…; • stress CMR…; • CCTA…" — **Class I, Level B**
> "In individuals at high risk of adverse events (**regardless of symptoms**), ICA — complemented by invasive coronary pressure (FFR/iFR) when appropriate — **is recommended**, with the aim of refining risk stratification and improving symptoms and cardiovascular outcomes by revascularization." — **Class I, Level A**

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `definition` not declared | **Gap** | ILT14 is a recommendation table; the DTS *formula* (time, distance, grade) is not cited anywhere. The score's definition has no anchor |
| `bands=ILT14` | **Partly correct** | ILT14 prints exactly one DTS boundary: **< −10 = high risk**. It prints no moderate/low boundary |
| floor `−10.0` | **FULLY GROUNDED** | "Duke Treadmill Score < −10", Class I Level B |
| floor `5.0` | **NOT IN THE CITED NODE** | the low/moderate split at +5 is the classic Hayes convention, not ESC text. ILT14 says nothing about it |
| `Action(5.0, "good prognosis with limited need for downstream testing and revascularization")` from `chk_021_03_6bfde87d` | **RESOLVED — the audit's worry was stale** | the chunk was opened on 2026-10-15 and reads: "Individuals exercising >10 metabolic equivalents with a negative exercise ECG and a low-risk Duke Treadmill Score have a good prognosis with limited need for downstream testing and revascularization." The module declares *that* sentence, not a revascularization suggestion, so the inverted axis is handled correctly: the rung fires for the best-prognosis group and says what the guideline says about them. Pinned by `tests/test_duke_treadmill.py::TestEnvelopeShape::test_the_low_rung_action_reads_on_the_inverted_axis`. The earlier version of this row quoted an action string the module does not contain |
| `recommendation=ILT14 (Class I, Level B)` | **Correct** | matches the "identify individuals at high risk" row |
| direction inversion | **Correctly modelled in the ladder, dangerous in the actions** | `BandLadder` assumes ascending severity; a descending measure needs the action thresholds expressed on the same inverted axis |

## 5. Risk meaning vs recommended action
**Meaning.** The Duke Treadmill Score combines exercise time, distance and angina grade; **lower is worse**. ESC publishes one category boundary: < −10 identifies high risk of adverse events.

**Action.** ESC's graded consequence of high risk is Class I/A invasive angiography ± revascularization "regardless of symptoms". That is a *ceiling*-style rule keyed to the low end of the scale.

## 6. Recommendations (not implemented)
1. ~~**Verify the `at_least=5.0` action against the inverted axis.**~~ **Done 2026-10-15** — the module declares the good-prognosis sentence from `chk_021_03_6bfde87d`, not a revascularization suggestion, and the behaviour is now pinned by a test.
2. Add a `definition` anchor for the DTS formula.
3. ~~Label the `5.0` floor as external convention, not ESC.~~ **Done 2026-10-15** — `guideline.bands` now reads "tbl_ehae177-ILT14 (prints only the -10 high-risk floor; the +5 moderate/low split is the Hayes convention, not ESC text)", pinned by `TestPublishedBandLadder::test_only_the_minus_ten_floor_is_attributed_to_esc`.
4. Carry Class I/B and Class I/A — both printed in the cited table.

## 7. Search trail
`get_node` on `tbl_ehae177-ILT14` (all 3 rows + footnotes). `chk_021_03_6bfde87d` **not opened** — flagged rather than assumed. Negative: ILT14 prints no DTS boundary other than < −10.

## Status (2026-12-24)

Items 1 and 3 were closed by the 2026-10-15 pass above. Of the two that were still open, item 4 landed partly and item 2 did not land at all. No floor moved: `high/None · moderate/-10.0 · low/5.0`.

| §6 item | Now |
|---|---|
| 2. Add a `definition` anchor for the DTS formula | **Still open.** `guideline` declares no `definition`. No node in `ehae177` states the formula, and `90ab472` did not attach an anchor to a claim the corpus does not make: the ILT14 row grades *which test results identify high risk*, not how the score is computed. |
| 4. Carry Class I/B and Class I/A | **Partly.** `guideline.recommendation` still reads `tbl_ehae177-ILT14 (Class I, Level B)`. The structured `clazz`/`level` fields arrived in `90ab472` but stay null on this measure's action, because its source is `chk_021_03_6bfde87d` — "Section 3.2.3. Exercise electrocardiogram testing in the 2024 ESC Guidelines for the management of chronic coronary syndromes" — and that sentence prints no grade. The Class I/A ICA row §5 describes is keyed to being *inside* the high-risk group, i.e. a ceiling, so it is not declared as an `Action` (ADR-0004 known gap 3) and no grade is copied onto a node that does not print one. |

What did move is presentation: every result carries `guideline.edition = "2024"`, and `tbl_ehae177-ILT14` renders as **Recommendation Table 14 (Recommendations for definition of high risk of adverse events (see also Evidence Table 14))**, the `ILT` prefix read from the corpus by `scripts/gen_citation_index.py` rather than inferred from the id. The two guards from 2026-10-15 still hold — `TestPublishedBandLadder::test_only_the_minus_ten_floor_is_attributed_to_esc` and `TestEnvelopeShape::test_the_low_rung_action_reads_on_the_inverted_axis`.

**Amended on the 2026-12-24 verification pass.** Item 2's gap narrows but does not close, and one declaration the audit never saw has landed. `guideline.bands` now reads:

> `tbl_ehae177-ILT14` (prints only the -10 high-risk floor; the +5 moderate/low split is the Hayes convention, not ESC text). What that floor means as an outcome is defined in `tbl_ehz425-T6` (`ehz425`, 2019 CCS, superseded): "Cardiovascular mortality >3% per year according to Duke Treadmill Score" - cited as 2019 text, since the declared 2024 episode never states the rate

The **formula** still has no anchor in `ehae177` — §4's "the DTS *formula* (time, distance, grade) is not cited anywhere" remains true, so §6 item 2 stays open — but what §5's "Meaning" paragraph left as the missing half, the outcome the boundary is a boundary *of*, is now carried from the loaded 2019 CCS episode and labelled superseded rather than presented as current text — the citation writes its episode (`ehz425`) inline, which is what `tests/test_core_citations.py::test_a_cross_episode_citation_names_its_episode` now requires of any node from outside the declared episode. No test names `tbl_ehz425-T6`; the guard that exists, `TestPublishedBandLadder::test_only_the_minus_ten_floor_is_attributed_to_esc`, still requires ILT14 to be scoped to `-10` and the `+5` to be named Hayes. The 2019 table was re-read in full on this pass: its Exercise ECG column carries no numeric DTS boundary at all, so it anchors the *outcome* only and the Hayes attribution for `+5` is untouched. Nothing in this status block carried the wrong claim — its item 2 row remains accurate as amended above. See the method note below for how the node was missed.

**Method correction to §7 (METHOD rule 10).** §2 lists `Duke Treadmill Score` among the aliases searched, but §7 read only `ehae177` — its negative is scoped to ILT14 ("ILT14 prints no DTS boundary other than < −10"), and §1/§4 present ILT14 as the score's only citation without ever stating a corpus scope. `tbl_ehz425-T6` — 2019 ESC CCS, "Definitions of high event risk for different test modalities in patients with established chronic coronary syndromes", the 2019 ancestor of ILT14 — also names the score, in its Exercise ECG column, and the module now cites it for the outcome the `-10` boundary is a boundary of. The sweep that catches it: `docs/audit/esc-index/nodes.jsonl` titles and paths for every episode (that table's title matches "Definitions of high event risk"), then `get_node` on each hit — the phrase lives in a table cell, which neither the index nor `mcp__esc_guidelines_search "Duke Treadmill Score"` returns verbatim, so a ranked search on the alias is not sufficient evidence of absence. The audit's §4 verdicts are unaffected: `tbl_ehz425-T6` prints no numeric DTS boundary, so ILT14's `< −10` remains the only ESC-printed floor and the `+5` split remains Hayes'.
