# Grounding audit — `cha2ds2_vasc`
**Declared episode**: `ehaa612` (2020 ESC AF guidelines) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehaa612-T8"  bands="tbl_ehaa612-T29"  recommendation="tbl_ehaa612-T29 (Class I, Level A)"
measure stroke_risk_points  bands=ByInput(field="sex")
  bucket male   : low/None · moderate/1 · high/2
  bucket female : low/None · moderate/2 · high/3
  actions: not declared (null)
```
Citation: `tbl_ehaa612-T29` = **Table 29 — "Recommendations for the prevention of thrombo-embolic events in AF"** (§10.1.6).

## 2. Aliases searched
`CHA2DS2-VASc`, `CHA2DS2-VA`, `stroke risk`, `low stroke risk`, `oral anticoagulation`, `antithrombotic`.

## 3. Mentions found — Table 29, all rows

> "For stroke risk assessment, a risk-factor-based approach is recommended, using the CHA2DS2-VASc clinical stroke risk score to initially identify patients at **'low stroke risk' (CHA2DS2-VASc score = 0 in men, or 1 in women) who should not be offered antithrombotic therapy**." — **Class I, Level A**
> "**OAC is recommended** for stroke prevention in AF patients with **CHA2DS2-VASc score ≥2 in men or ≥3 in women**." — **Class I, Level A**
> "**OAC should be considered** for stroke prevention in AF patients with a **CHA2DS2-VASc score of 1 in men or 2 in women**. Treatment should be individualized based on net clinical benefit and consideration of patient values and preferences." — **Class IIa, Level B**
> "For bleeding risk assessment, a formal structured risk-score-based bleeding risk assessment is recommended…" — Class I, Level B

Footnote: *"CHA2DS2-VASc = Congestive heart failure, Hypertension, Age ≥75, Diabetes, Stroke, Vascular disease, Age 65–74, **Sex category (female)**"*.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `bands=tbl_ehaa612-T29` | **Correct node; again a recommendation table, not a category table** | the thresholds are printed; the names low/moderate/high are the calculator's |
| `ByInput` male → moderate/1, high/2 | **FULLY GROUNDED** | "score = 0 in men" low; "1 in men" IIa; "≥2 in men" I |
| `ByInput` female → moderate/2, high/3 | **FULLY GROUNDED** | "score = 1 in women" low; "2 in women" IIa; "≥3 in women" I |
| `recommendation=T29 (Class I, Level A)` | **Correct** | matches the ≥2 men / ≥3 women row |
| `actions` not declared | **Correct decision, but a real loss** | Table 29 attaches both actions with classes; the flat `MeasureSpec.actions` ladder cannot carry sex-specific thresholds. Same gap as `score2` |
| **currency** | **SUPERSEDED — the most important finding for this calculator** | the 2024 AF guideline (`ehae176`) replaced CHA2DS2-VASc with **CHA2DS2-VA**, dropping the sex category entirely. This module is grounded in a superseded edition, and the corpus contains the successor (`cha2ds2_va`) |

## 5. Risk meaning vs recommended action
**Meaning.** CHA2DS2-VASc is the 2020 sex-aware stroke risk score. ESC published no named categories, only sex-specific thresholds and the phrase "low stroke risk".

**Action.** Class I/A at ≥2 men / ≥3 women; Class IIa/B at 1 man / 2 women; Class I/A says patients at 0 men / 1 women should **not** be offered antithrombotic therapy — a floor-band recommendation the escalation-only ladder cannot express.

## 6. Recommendations (not implemented)
1. **Flag currency.** Every result should state that ESC 2024 replaced this instrument with CHA2DS2-VA. A caller choosing between the two calculators has no signal that one is the retired edition.
2. Carry Class I/A, Class IIa/B, and the Class I/A *negative* recommendation at the low end.
3. `score2`/`cha2ds2_vasc`/`score2_op` together show the flat action ladder is the binding constraint: three calculators hold ESC actions with classes that cannot be declared.

## 7. Search trail
`get_node` on `tbl_ehaa612-T29` (all 5 rows + footnote); cross-checked against `ehae176` Recommendation Table 6 for the successor instrument. Negative: no named CHA2DS2-VASc category table in `ehaa612`.

## Status (2026-12-24)

All three items landed, and none of them moved a band floor. The sex buckets carry their own graded actions, and the supersession finding is a warning code instead of docstring prose.

| §6 item | Now |
|---|---|
| 1. Flag currency | **Applied twice.** A standing `instrument_superseded` warning names CHA2DS2-VA, the dropped sex category and the sibling calculator; the comment argues it apart from `recommendation_superseded` — the 2024 guideline replaced the instrument, it did not re-grade this one. `guideline.edition = "2020"` states the edition on every payload. Pinned by `TestEnvelopeShape::test_the_only_warning_is_the_superseded_instrument`, and the fact that the lowest reachable score crosses nothing by `TestSexKeyedActionLadder::test_the_lowest_reachable_score_crosses_nothing_under_either_ladder`. |
| 2. Carry Class I/A, Class IIa/B, and the Class I/A *negative* | **Applied for the two escalations; declined for the negative.** Each bucket now holds a `BucketLadder(band=…, actions=…)`: male `1 (IIa/B)` and `2 (I/A)`, female `2 (IIa/B)` and `3 (I/A)`, all sourced to `tbl_ehaa612-T29` — printed as **Table 29 (Recommendations for the prevention of thrombo-embolic events in AF)**, a `T`-prefixed table, not a Recommendation Table. `TestSexKeyedActionLadder::test_each_sex_declares_its_own_thresholds` fails if a woman at 2 points picks up the Class I sentence that belongs to her at 3. The "0 in men / 1 in women … should not be offered antithrombotic therapy" row is a negative rule and is stated in `description`; ADR-0004 known gap 3 stays open for exactly that shape. |
| 3. The flat action ladder is the binding constraint | **Closed by `90ab472`.** `ByInput.ladders` values are `BucketLadder`s, so the band ladder and the action ladder come from one keyed lookup, and a `ByInput` measure that also declares a flat `actions` list is refused at declaration. |

The audit's verdict that `bands` points at a recommendation table rather than a category table still holds; the names low/moderate/high remain this calculator's, and `description` now spells out the sex-specific category reading it produces.
