# Grounding audit — `pah_risk_3strata`
**Declared episode**: `ehac237` (2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehac237-T16"  bands="tbl_ehac237-T16"
recommendation="fig_ehac237-f9 (Class I initial ERA + PDE5i for low or intermediate risk;
                Class IIa adds i.v./s.c. prostacyclin analogue at high risk;
                no recommendation class assigned to the score itself)"
measure mean_stratum_grade  precision=2  BandLadder: low/None · intermediate/1.5 · high/2.5
  Action(at_least=2.5, "add an intravenous or subcutaneous prostacyclin analogue to initial oral therapy",
         source="fig_ehac237-f9")
measure estimated_1y_mortality_pct  precision=1  NOT_APPLICABLE, value null + null_reason
```
Citations: `tbl_ehac237-T16` = **Table 16 — "Comprehensive risk assessment in pulmonary arterial hypertension (three-strata model)"**; `fig_ehac237-f9` = **Figure 9 — "Evidence-based PAH treatment algorithm…"** (§6.3.4).

## 2. Aliases searched
`three-strata`, `3 strata`, `comprehensive risk assessment`, `PAH risk stratification`, `low intermediate high risk`, `estimated 1-year mortality`, `mean risk score`, `prostacyclin`.

## 3. Mentions found

**(a) Table 16 — BAND SOURCE, current.** Summary as indexed: *"A three-strata risk model for PAH that categorizes determinants of prognosis (estimated 1-year mortality) into low (<5%), intermediate (5–20%), and high (>20%) risk…"* §6.2.7.

**(b) §6.2.7 body, `chk_054_01_341ffb20` — band source, with revision history.**
> "…a three-strata model to classify patients at low, intermediate, or high risk of death. **Originally, these strata were based on estimated 1 year mortality rates of <5%, 5–10%, and >10%**, respectively. Since then, registry data have shown that observed 1 year mortality rates in the intermediate- and high-risk groups were sometimes higher than predicted (i.e. **up to 20% in the intermediate-risk group and >20% in the high-risk group**)."

Confirms the `mortality_pct_range` the audit payload carries, and shows the ranges were **revised** — the calculator's range matches the 2022 text, not the 2015 one.

**(c) Figure 9 — ACTION AT A THRESHOLD, but keyed on the stratum *name*, not a number.**
> "Risk (3 strata) (Table I6) — *Low or intermediate* → Initial ERA + PDE5i therapy **(Class I)**; *High* → Initial ERA + i.v./s.c. PCA^b **(Class IIa)**"

The action is conditioned on the patient being in the **High** stratum. No numeric grade appears.

**(d) §6.2.3, `chk_050_01_05929d58` — band-source refinement.**
> "To refine the risk-stratification table (`ehac237-T16`), SVI criteria are now added with the cut-off values of >38 mL/m² and <31 mL/m² to determine low-risk and high-risk status, respectively."

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehac237` | **Correct** | score defined and used throughout §6.2–6.3 |
| `definition=T16` | **Correct** | Table 16 is the model itself |
| `bands=T16` | **Correct node** | prints the three strata and their mortality ranges |
| `recommendation=fig_ehac237-f9` | **Correct** | Figure 9 prints the Class I / Class IIa branches |
| ladder floors `1.5` / `2.5` | **NOT GROUNDED — implementation convention** | Table 16 has **no "Points assigned" row and no derivation footnote**. Its six footnotes are abbreviations, syncope definitions (ᵃ/ᵇ), a 6MWD caveat (ᶜ), a BNP harmonisation note (ᵈ) and cMRI provenance (ᵉ). The three-strata model is a qualitative read-across table; ESC never scores it. By contrast Table 18 *does* publish points 1–4 and the rule "divide the sum of all grades by the number of variables and rounding to the next integer". The mean-of-grades construction and its 1.5/2.5 floors are the calculator's own |
| `Action(at_least=2.5, …)` | **Half grounded** | The action and its Class IIa are real (Figure 9), but it is conditioned on the **High stratum**, not on a value of 2.5. The threshold is a derived proxy |
| class/level | **Absent from payload** | Figure 9 prints Class I and Class IIa; the envelope carries neither |
| `estimated_1y_mortality_pct` NOT_APPLICABLE + range in audit | **Correct** | matches Table 16 and §6.2.7 |

## 5. Risk meaning vs recommended action
**Meaning.** Table 16 is a 10-row qualitative matrix (clinical observations, WHO-FC, 6MWD, CPET, biomarkers, echo, cMRI, haemodynamics) with columns **Low risk (<5%) / Intermediate risk (5–20%) / High risk (>20%)** estimated 1-year mortality. Footnote ᵈ records that BNP/NT-proBNP cut-offs were **updated from the 2015 version to harmonise with Table 18**, "acknowledging that the European validation studies have used the original cut-off levels". §6.2.7 states the model's limitation: 60–70% of patients classify as intermediate. **The guideline assigns no points and no combination rule to this table.**

**Action.** Figure 9 attaches Class I (initial ERA + PDE5i) to low-or-intermediate and Class IIa (add i.v./s.c. prostacyclin) to high. Actions key on the **stratum label**. The calculator's numeric ladder is its own way of producing that label.

## 6. Recommendations (not implemented)
1. Record the ladder floors `1.5`/`2.5` as **calculator-derived**, not ESC-published — the corpus states no mean-grade cut-off.
2. Attach Class IIa to the high-stratum action; Class I to the low/intermediate branch (currently unrepresentable — escalation-only ladder).
3. Consider surfacing the "60–70% classify as intermediate" limitation as a standing note.

## 7. Search trail
Searched `ehac237` for the score name, strata wording, mortality ranges, and three separate phrasings of the derivation rule ("mean risk score", "highest risk variable", "worst parameter"). **Negative result:** no ESC text in `ehac237` states how per-variable grades combine into an overall stratum for the three-strata model. Table 16 read in full via `get_node`, including all six `structure.footnotes` entries; Table 18 read in full (its footnote 2 *does* publish a scoring rule — for the four-strata tool only); §6.2.7 chunks `chk_054_01`–`chk_054_04`; Figure 9 caption and structured flow.

Provenance note: the graph places `tbl_ehac237-T16` under **§6.2.2 Imaging** (`sec_049_622_imaging`), while the narrative discussion of the model is in §6.2.7. A section-path check on this node would mislead.

## Status (2026-12-24)

Item 1 applied; item 2 applied on the escalation side only; item 3 not taken. The change a caller sees is beside item 2: `estimated_1y_mortality_pct` is no longer `NotApplicable` — it bands on the columns Table 16 prints.

| §6 item | Now |
|---|---|
| 1. Record the ladder floors `1.5`/`2.5` as calculator-derived | **Applied in `guideline.bands`.** The string credits Table 16 with "strata and their estimated 1-year mortality columns: low <5%, intermediate 5-20%, high >20%" and attributes the composite to something else: "the composite mean-of-grades ladder and its 1.5 / 2.5 floors are the SPAHR adaptation, not Table 16". `TestMeasureDeclarations::test_the_composite_ladder_is_attributed_to_spahr` pins the attribution. |
| 2. Attach Class IIa to the high-stratum action; Class I to the low/intermediate branch | **Half applied.** `Action(at_least=2.5, …, clazz="IIa")`, sourced to `fig_ehac237-f9` — **Figure 9 of the 2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension**, which prints a class with no level, so `level` stays null. The Class I branch (initial ERA + PDE5i at low or intermediate risk) has no `at_least` form and is stated in `guideline.recommendation`. The audit's own caveat survives: the action fires on a mean-of-grades value, and that ladder is the SPAHR adaptation, not a stratum ESC scored. |
| 3. Surface the "60-70% classify as intermediate" limitation | **Not applied.** No declaration or warning carries it. |

New since the audit: `estimated_1y_mortality_pct` bands `low/None · intermediate/5.0 · high/20.1`, the only ladder in the PAH pair whose floors a node prints, pinned by `TestMeasureDeclarations::test_mortality_measure_bands_on_the_strata_table_16_prints` and `::test_mortality_ladder_edges_are_the_boundaries_the_table_prints`. It declares no actions, with the reason ("publish an observed range") written in the module and checked by `tests/test_band_action_consistency.py`. `guideline.edition = "2022"`; the §7 provenance note about the scraper placing `tbl_ehac237-T16` under §6.2.2 while the narrative sits in §6.2.7 remains true, and the citation is rendered from the node's own title rather than from its section path.
