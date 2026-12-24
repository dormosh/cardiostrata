# Grounding audit — `cha2ds2_va`
**Declared episode**: `ehae176` (2024 ESC Guidelines for the management of atrial fibrillation) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehae176-T10"  bands="tbl_ehae176-ILT6"
recommendation="tbl_ehae176-ILT6 (Class I, Level C at score >=2; score 1 is Class IIa)"
measure stroke_risk_points  BandLadder: low/None · moderate/1 · high/2
  Action(at_least=1, "oral anticoagulation should be considered", source="tbl_ehae176-ILT6")
  Action(at_least=2, "oral anticoagulation is recommended",        source="tbl_ehae176-ILT6")
```
Citations: `tbl_ehae176-ILT6` = **Recommendation Table 6 — "Recommendations to assess and manage thromboembolic risk in AF"** (§6.1.1).

## 2. Aliases searched
`CHA2DS2-VA`, `CHA2DS2-VASc`, `thromboembolic risk`, `oral anticoagulation`, `elevated thromboembolic risk`.

## 3. Mentions found

**(a) Recommendation Table 6 — ACTION AT A THRESHOLD, with class and level.**
> "**A CHA2DS2-VA score of 2 or more is recommended** as an indicator of elevated thromboembolic risk for decisions on initiating oral anticoagulation." — **Class I, Level C**
> "**A CHA2DS2-VA score of 1 should be considered** an indicator of elevated thromboembolic risk for decisions on initiating oral anticoagulation." — **Class IIa, Level C**
> "Oral anticoagulation is recommended in patients with clinical AF at elevated thromboembolic risk…" — Class I, Level A
> "Oral anticoagulation is recommended in all patients with AF and hypertrophic cardiomyopathy or cardiac amyloidosis, **regardless of CHA2DS2-VA score**." — Class I, Level B
> "Individualized reassessment of thromboembolic risk is recommended at periodic intervals…" — Class I, Level B

Footnote defines the instrument: *"CHA2DS2-VA, congestive heart failure, hypertension, age ≥75 years (2 points), diabetes mellitus, prior stroke/TIA/arterial thromboembolism (2 points), vascular disease, age 65–74 years"* — **no sex category**.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehae176` | **Correct** | CHA2DS2-VA is the 2024 instrument |
| `bands=tbl_ehae176-ILT6` | **Correct node, but it is a recommendation table, not a category table** | ILT6 prints the *action thresholds* (1, 2); it never names "low / moderate / high". The band labels are the calculator's |
| ladder `1` / `2` | **FULLY GROUNDED** | thresholds printed verbatim |
| `Action(1, "…should be considered")` | **FULLY GROUNDED, wording matches Class IIa** | ILT6 row 5 |
| `Action(2, "…is recommended")` | **FULLY GROUNDED, wording matches Class I** | ILT6 row 2 |
| `recommendation` prose "(Class I, Level C at score ≥2; score 1 is Class IIa)" | **Accurate** | matches both rows |
| class/level on actions | **Available and not carried** | I/C and IIa/C printed |
| missing scope caveat | **Gap** | ILT6's Class I/B row makes OAC mandatory in HCM/cardiac amyloidosis **regardless of score** — a case where this calculator's band is irrelevant and the payload cannot say so |

## 5. Risk meaning vs recommended action
**Meaning.** CHA2DS2-VA is the 2024 sex-neutral adaptation of CHA2DS2-VASc. ESC publishes **no named risk categories** for it; it publishes two score thresholds at which thromboembolic risk is deemed "elevated".

**Action.** Directly conditioned on the score: Class IIa at 1, Class I at ≥2. Both with Level C evidence.

## 6. Recommendations (not implemented)
1. Carry Class I/Level C and Class IIa/Level C — both printed in the cited table.
2. Label the band names as calculator-authored; ESC's vocabulary is "elevated thromboembolic risk", not low/moderate/high.
3. Surface the HCM / cardiac amyloidosis exception: those patients get Class I anticoagulation regardless of score, which a caller reading only the band could easily miss.

## 7. Search trail
`get_node` on `tbl_ehae176-ILT6` (all 8 rows + footnotes). `tbl_ehae176-T10` accepted as the component table on the basis of adjacency (`ILT6.prev_sibling` is `T10`) but not opened. Negative: no node in `ehae176` prints named CHA2DS2-VA risk categories.

## Status (2026-12-24)

`90ab472` applied items 1 and 3 and put item 2's label in the calculator `description`. The ladder is untouched: `low/None · moderate/1 · high/2`, both actions sourced to `tbl_ehae176-ILT6`.

| §6 item | Now |
|---|---|
| 1. Carry Class I/Level C and Class IIa/Level C | **Applied.** `Action(at_least=1, …, clazz="IIa", level="C")` and `Action(at_least=2, …, clazz="I", level="C")` — closed `Literal`s on the envelope (ADR-0005), copied from the two rows of Recommendation Table 6 that name the score. Pinned by `TestEnvelopeShape::test_each_action_carries_the_grade_the_table_prints`; the floors by `TestEnvelopeShape::test_the_two_published_thresholds_are_declared_as_actions`. |
| 2. Label the band names as calculator-authored | **Applied as prose, not as a band field.** `description` now reads "The guideline's term is elevated thromboembolic risk … so the low/moderate/high band names here are this calculator's vocabulary, not the guideline's", and adds that a score of 0 is not a recommendation against anticoagulation, because no graded row says that for CHA2DS2-VA. |
| 3. Surface the HCM / cardiac amyloidosis exception | **Applied in `description`**: "anticoagulation is recommended in all patients with AF and hypertrophic cardiomyopathy or cardiac amyloidosis regardless of CHA2DS2-VA score (Class I, Level B)". It stays out of `actions`: the rule ignores the score, so no value crosses it (ADR-0004 known gap 3). |

§7's accepted-on-adjacency node is now checked rather than assumed: `definition="tbl_ehae176-T10"` renders as **Table 10 (Updated definitions for the CHA2DS2-VA score)** and `bands="tbl_ehae176-ILT6"` renders as **Recommendation Table 6 (Recommendations to assess and manage thromboembolic risk in AF)** — both read from the corpus by `scripts/gen_citation_index.py`, enforced by `tests/test_core_citations.py::test_every_cited_id_is_represented_in_the_index` and `::test_no_payload_string_carries_a_raw_node_id`. Every result states its edition (`guideline.edition = "2024"`), which is what distinguishes this instrument from the 2020 one in `cha2ds2_vasc`.
