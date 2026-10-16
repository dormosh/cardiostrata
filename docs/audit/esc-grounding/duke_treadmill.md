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
