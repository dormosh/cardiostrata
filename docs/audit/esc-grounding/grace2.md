# Grounding audit — `grace2`
**Declared episode**: `ehad191` (2023 ESC acute coronary syndromes) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition: NOT DECLARED
bands:      NOT DECLARED
recommendation="tbl_ehad191-T5 (Class IIa, Level A …)"
measures:
  in_hospital_mortality_pct   BandLadder low/None · intermediate/1.0 · high/3.01
  six_month_mortality_pct     BandLadder low/None · intermediate/3.0 · high/8.01
  (+ three further measures, NoBandsPublished)
actions: none
```
Citation: `tbl_ehad191-T5` = **Table 5 — "Revised recommendations"**, path `2. Introduction > 2.4. What is new`.

## 2. Aliases searched
`GRACE`, `GRACE 2.0`, `Global Registry of Acute Coronary Events`, `TIMI`, `CRUSADE`, `ARC-HBR`, `NICE`, `CHA2DS2-VASc-VTE`.

## 3. Mentions found

**(a) `tbl_ehad191-T5` is a change table.** Title "Revised recommendations", section *What is new*. Independently flagged by the Phase 0 gate alongside `euroscore_ii.bands` and `score2_diabetes.recommendation`.

**(b) No node in `ehad191` was located in this pass that prints GRACE 2.0 risk-category boundaries.** The guideline discusses GRACE 2.0 for in-hospital and 6-month mortality in ACS, but the current recommendation table and any category table were not identified.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `definition` not declared | **Gap** | the score's variables and horizon have no anchor |
| `bands` not declared while **two** `BandLadder` measures exist | **Unsourced ladders** | two complete band ladders with no named source node. This is the worst citation state in the corpus: the bands exist, the provenance does not |
| ladder `1.0 / 3.01` (in-hospital) | **UNVERIFIED** | the `3.01` form implies a 2-dp grid normalisation of a published ">3", which suggests a real source existed at some point — but no node is cited and none was located |
| ladder `3.0 / 8.01` (6-month) | **UNVERIFIED** | same; `8.01` implies ">8" on a 2-dp grid |
| `recommendation=tbl_ehad191-T5` | **WRONG NODE — change table** | a "Revised recommendations" diff table cannot be the authority for a recommendation. Needs re-sourcing to the current ACS recommendation table |
| no actions | **Unverified** | cannot judge until the current recommendation node is found |

## 5. Risk meaning vs recommended action
**Meaning.** GRACE 2.0 estimates in-hospital and 6-month mortality in ACS as percentages. Whether ESC publishes category boundaries for either horizon is **unresolved by this audit** — the two ladders in the code may be grounded in text that was never cited, or may be inherited from a pre-migration implementation.

**Action.** Unknown. The cited node is a change table, so nothing in the current payload is verifiably ESC-anchored.

## 6. Recommendations (not implemented)
1. **Highest-priority recovery item in the corpus.** Two unsourced band ladders plus a change-table recommendation citation. A targeted pass over `ehad191`'s recommendation tables and §risk-stratification prose is needed to establish whether ESC publishes GRACE 2.0 categories at all.
2. If ESC publishes no GRACE 2.0 categories, both ladders should become `NoBandsPublished` with a stated reason — matching how `smart`, `smart2` and `rcri` handle the same situation honestly.
3. Add a `definition` anchor regardless.

## 7. Search trail
Phase 0 index confirms `tbl_ehad191-T5` title and path. Searches for GRACE 2.0 spellings did not surface a category or recommendation table in this pass. **Negative result is provisional** — the alias set and section sweep were not exhaustive, and per the plan a "not found" is only as good as the trail recorded.

## Status (2026-12-24)

The §4 verdicts stand: no ESC node sources either ladder. What changed is that the ladders and the change table are now attributed rather than bare, and the missing definition anchor exists. No percentage floor moved — `death_risk_in_hospital` `low/None · intermediate/1.0 · high/3.01`, `death_risk_6m` `low/None · intermediate/3.0 · high/8.01`.

| §6 item | Now |
|---|---|
| 1. Establish whether ESC publishes GRACE 2.0 categories | **Settled, in the negative.** `guideline.bands` opens "No node in the loaded corpus publishes GRACE 2.0 risk categories." What the guideline grades numerically is the points score: `tbl_ehad191-T5` — printed as **Table 5 (Revised recommendations — a "What is new" change table) in the 2023 ESC Guidelines for the management of acute coronary syndromes**, cited as its 2023 column with Class IIa, Level A — and `fig_ehad191-f8` (**Figure 8**, the NSTE-ACS algorithm), both printing "GRACE risk score >140" among the high-risk criteria for an early invasive strategy within 24 h. Always the score, never a mortality percentage. |
| 2. Make both ladders `NoBandsPublished` with a stated reason | **Declined, deliberately.** The design separates "the guideline publishes no categories" (`NoBandsPublished`, which `death_risk_1y`, `death_risk_3y` and `death_or_mi_risk_1y` do use, with the standing warning naming all three keys) from "this module bands on an external scheme" (a ladder that says who published it). The two rungs stay and `guideline.bands` attributes them to the GRACE 2.0 publications named in `primary_publication` (the outcomes-umassmed.org GRACE 2.0 page), not to the guideline. Pinned by `TestCalculatorMetadata::test_guideline_bands_names_the_ladder_source`; `TestBandParityWithTheOldThresholds::test_every_grid_value_keeps_its_old_band` proves no patient changed band. |
| 3. Add a `definition` anchor | **Applied.** `definition="chk_084_02_b3e5296c"` — **Section 8.2.2. Risk assessment in the 2023 ESC Guidelines for the management of acute coronary syndromes** — quoted as "offers the best discriminative performance and is therefore recommended for risk assessment", labelled an endorsement with no class attached, with the coefficients attributed to `primary_publication`. |

The `>140` rule could not become an `Action`: this calculator emits outcome probabilities, not the GRACE points total, so no measure's ladder has a floor at 140. It is stated in `description` with its grade, and named in `guideline.recommendation` beside the 2023 column, including that the 2017/2020 column next to it carries a different class. §4's demand for a guard against change-table citations is now a test: `tests/test_core_citations.py::test_a_change_table_citation_names_its_column` and `::test_change_tables_are_never_action_sources`. `guideline.edition = "2023"` is on every result.
