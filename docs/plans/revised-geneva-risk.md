# Implementation Plan — Revised Geneva Clinical Prediction Rule (original + simplified)

**Status:** Implemented — `cardioriskmcp/calculators/geneva.py`, `tests/test_geneva.py`
**Gap reference:** `missing.md` §1 item #10, §5 suggested order step 2
**Primary source:** 2019 ESC Guidelines on acute pulmonary embolism (`ehz405`), Sec 4.2 *Assessment of clinical (pre-test) probability*, **Table 5** `tbl_ehz405-T5` — "The revised Geneva clinical prediction rule for pulmonary embolism"
**Guideline recommendation:** 2019 PE, Sec 4.11 **Table 17** `tbl_ehz405-T17`, **Class I, Level A**: *"It is recommended that the diagnostic strategy be based on clinical probability, assessed either by clinical judgement or by a validated prediction rule."*
**Primary literature:** Muñoz A et al., *Arch Intern Med* 2006 (revised rule); Roy PM et al., *Lancet* 2005 (original Geneva); Gibson GC et al., *Thromb Haemost* 2009 and Ye K et al., *J Thromb Haemost* 2016 (simplification + external validation)
**Companions:** `pesi` / `spesi` (already implemented) — those measure **severity** in confirmed PE; Geneva measures **pre-test probability** in suspected PE. The `description` strings must keep that distinction explicit.

---

## 1. What we are implementing

A 9-item clinical pre-test probability rule for suspected PE, in **two point scales** that share the same nine items: the **original** revised Geneva rule and the **simplified** version. Both are printed side by side in one guideline table, and both are classified on two granularities (three-level and two-level).

| Item | Original | Simplified |
|---|:---:|:---:|
| Previous PE or DVT | 3 | 1 |
| Heart rate 75–94 b.p.m. | 3 | 1 |
| Heart rate ≥95 b.p.m. | 5 | 2 |
| Surgery or fracture within the past month | 2 | 1 |
| Haemoptysis | 2 | 1 |
| Active cancer | 2 | 1 |
| Unilateral lower-limb pain | 3 | 1 |
| Pain on lower-limb deep venous palpation **and** unilateral oedema | 4 | 1 |
| Age >65 years | 1 | 1 |

Classification (verbatim from T5):

| Clinical probability | Original | Simplified |
|---|---|---|
| **Three-level** Low | 0–3 | 0–1 |
| Intermediate | 4–10 | 2–4 |
| High | ≥11 | ≥5 |
| **Two-level** PE-unlikely | 0–5 | 0–2 |
| PE-likely | ≥6 | ≥3 |

Observed prevalence of confirmed PE (`chk_021_03_649a7d7a`, independent of which rule is used):

> *"Regardless of the score used, the proportion of patients with confirmed PE can be expected to be ∼10% in the low-probability category, 30% in the moderate-probability category, and 65% in the high-probability category. When the two-level classification is used, the proportion of patients with confirmed PE is ∼12% in the PE-unlikely category and 30% in the PE-likely category."*

## 2. One calculator or two? — the main decision

The repo splits variants into separate ids (`score2` / `score2_op`, `reveal2` / `reveal2_lite`, `cha2ds2_va` / `cha2ds2_vasc`). Those pairs differ in **inputs** as well as weights. Geneva's two versions take **exactly the same nine items** — only the weights and the band edges differ, and the guideline prints them as two columns of one table.

| Option | Shape | Trade-off |
|---|---|---|
| **A (taken)** | one calculator `geneva`, `version: "original" \| "simplified"` field; result also reports the *other* version's total | one input model, one audit trail, no duplicated item list; caller can compare both scales from a single call |
| B | `geneva` + `geneva_simplified` | matches the repo's variant convention, but duplicates nine fields, nine graders and two test files for a difference of eight integers |

**Decision: A.** `version` defaults to `"original"` (the column the guideline prints first and the rule the published prevalence figures were derived with), and `points_by_version` always carries both totals so a caller that guessed the wrong default still sees the other number.

## 3. Reachable scores — the normative test table

Items are independent booleans except heart rate (0 / 3 / 5, mutually exclusive). Enumerating all 2⁷ × 3 combinations:

- **Original:** every integer **0–22** is reachable (23 values, no gaps). Low = 0–3, intermediate = 4–10, high = 11–22.
- **Simplified:** every integer **0–9** is reachable (10 values, no gaps). Low = 0–1, intermediate = 2–4, high = 5–9.

The test suite enumerates the same product and asserts (a) the total, (b) that no reachable value falls outside the band table, and (c) that both versions' maxima are 22 and 9.

## 4. Design decisions

### 4.1 id, module, classes

id **`geneva`**, module `cardioriskmcp/calculators/geneva.py`, classes `GenevaInput` / `GenevaCalculator` / `GenevaResult`. `score_unit: "points"`.

### 4.2 What `score` means

The raw point total **of the selected version**. `risk_level` is the three-level classification of that same total (`low` / `intermediate` / `high`) — the vocabulary already used by `spesi`, `grace2` and the PAH tools. The two-level split is a separate result field, not `risk_level`, because a caller that wants "PE-unlikely" is choosing a different diagnostic *algorithm* (D-dimer thresholding), not a different severity.

### 4.3 Inputs: raw values, no grade overrides

```
version                              enum original|simplified (default original)
age                                  int, 18-120
heart_rate                           int, 20-250
previous_pe_or_dvt                   bool
surgery_or_fracture_within_past_month bool
haemoptysis                          bool
active_cancer                        bool
unilateral_lower_limb_pain           bool
pain_on_deep_venous_palpation        bool
unilateral_lower_limb_oedema         bool
```

The last two are split because they are two examination findings, not one; T5 awards the item only when **both** are present ("Pain on lower-limb deep venous palpation **and** unilateral oedema"). Scoring them as one boolean would hide that conjunction from the caller and would silently adopt the "or" wording used by some secondary sources (e.g. RCEMLearning).

### 4.4 Boundary conventions, stated explicitly

- **Age:** T5 says **>65**, so age 65 scores **0**. Several teaching sites print "≥65". We follow the guideline and warn when `age == 65`.
- **Heart rate:** 75 and 94 score the 3/1 band; 95 scores the 5/2 band; <75 scores 0. The two bands are mutually exclusive.
- **Deep venous signs:** awarded only when both findings are true; if exactly one is true a warning states that the item was not awarded and names the alternative "or" convention.

### 4.5 Result extras (per ADR-0002)

```python
class GenevaResult(CalculatorResult):
    version: str
    points_by_version: dict[str, int]      # {"original": 7, "simplified": 3}
    item_points: dict[str, int]            # per-item contribution, Table 5 order
    three_level_probability: str           # low | intermediate | high
    two_level_classification: str          # pe_unlikely | pe_likely
    estimated_pe_prevalence_pct: str       # "~10" | "~30" | "~65"
    estimated_pe_prevalence_two_level_pct: str  # "~12" | "~30"
    warnings: list[str] = []
```

### 4.6 Warnings (all grounded, none invented)

1. `age == 65` — the criterion is ">65", so no point is awarded; some sources use ≥65.
2. exactly one deep-venous sign — item not awarded per T5's "and".
3. **classification disagreement** between the two granularities: original 4–5 and simplified 2 are *intermediate* on the three-level scale but *PE-unlikely* on the two-level scale. That window changes what the guideline's D-dimer row applies to, so it is flagged.

## 5. Edge cases

| Case | Behaviour |
|---|---|
| All items absent, age ≤65, HR <75 | 0 points → `low`, `pe_unlikely`, "~10" / "~12" |
| Every item present, HR ≥95, age 66 | 22 (original) / 9 (simplified) → `high`, `pe_likely` |
| Age exactly 65 | 0 for the age item + warning |
| Age 66 | 1 point |
| HR exactly 75 / 94 / 95 | 3 / 3 / 5 (original), 1 / 1 / 2 (simplified) |
| HR 74 | 0 |
| Only one deep-venous sign | 0 for that item + warning |
| Original score 4 or 5 | `intermediate` **and** `pe_unlikely` + disagreement warning |
| Simplified score 2 | `intermediate` **and** `pe_unlikely` + disagreement warning |
| `version` given as `"Simplified"` / `"geneva_simplified"` | `"Simplified"` normalizes; unknown values raise listing the two accepted ones |
| Missing any boolean | Pydantic validation error |

## 6. Test plan — `tests/test_geneva.py`

- **`TestInputModel`** — minimal valid input; each missing field in turn; age/HR domains; version normalization (case-insensitive, whitespace) and rejection of an unknown version.
- **`TestCalculatorMetadata`** — name, `score_unit == "points"`, input model identity, schema lists the nine clinical fields, description mentions both versions and the pre-test-probability vs severity distinction.
- **`TestItemPoints`** (parametrized) — every item in both versions; the three heart-rate bands including 74/75/94/95; age 65/66; deep-venous conjunction (neither / one / both).
- **`TestClassification`** — the reachable-score tables of §3 for both versions and both granularities, asserted at every band edge (3/4, 10/11, 5/6 original; 1/2, 4/5, 2/3 simplified).
- **`TestExhaustiveEnumeration`** — the full 2⁷ × 3 product for each version: total, band membership, maxima 22 and 9, and that `points_by_version` is internally consistent between versions.
- **`TestPrevalence`** — the three-level and two-level prevalence strings come from `chk_021_03`.
- **`TestWarnings`** — the three warnings of §4.6 fire, and none fires in their absence.
- **`tests/test_registry.py`** — add `"geneva"` to `EXPECTED_CALCULATOR_IDS`, bump the count, one end-to-end `registry.calculate` case.

## 7. Documentation and repo bookkeeping

1. `README.md` — new row under *Acute Cardiovascular Care*; calculator count 30 → 31; test badge to the new total.
2. `docs/calculators.md` — new "Revised Geneva Rule" section next to PESI/sPESI: the Class I A quote, the two-column table, the prevalence sentence, the age >65 and "and" conjunction conventions, and a Geneva-vs-PESI "which tool when" note.
3. `missing.md` — mark item #10 implemented, add `geneva` to the baseline list, tick §5 step 2.

## 8. Implementation sequence

| # | Step | Files |
|---|---|---|
| 1 | Input model + point tables + calculator + result subclass | `calculators/geneva.py` |
| 2 | Tests incl. exhaustive enumeration | `tests/test_geneva.py` |
| 3 | Registration + registry test | `calculators/__init__.py`, `tests/test_registry.py` |
| 4 | README, `docs/calculators.md`, `missing.md` | 3 files |

## 9. Risks and pitfalls

- **Age >65 vs ≥65** — a one-year error at exactly 65 moves some patients up a band.
- **"and" vs "or"** for the deep-venous item — the largest single item (4 points original); scoring it on "or" would push patients from intermediate to high.
- **Confusing probability with severity** — Geneva is a diagnostic rule, PESI/sPESI are prognostic. A caller that feeds a confirmed-PE patient to `geneva` for triage is using the wrong tool; the description must say so.
- **Two granularities, one score** — the same total can be "intermediate" and "PE-unlikely" at once; the disagreement warning is what keeps an LLM from reporting one of them as *the* answer.

## 10. Explicitly out of scope

- The **Wells rule** — the 2019 PE guideline puts it in Supplementary Data Table 1, which is not in the corpus (`missing.md` §2 "Not found in the corpus").
- **PERC** and the **YEARS** algorithm (not ESC corpus items).
- Combining Geneva with a D-dimer result into a full diagnostic algorithm — that is a decision-support feature, not a score.

## 11. What shipped beyond the plan

- **Score-building test helpers do a search, not a hand-crafted combination.** `_score_lookup()` enumerates all 384 reachable patients (2⁷ booleans × 3 heart-rate bands × 2 age sides) once per scale and caches one input per total, so band tests can ask for "original score 7" without a hand-written item list that could itself be wrong.
- **`TestBothVersionsReported`** asserts the invariant that the simplified total never exceeds the original one across all 384 patients — a cheap cross-check that the two weight columns were not transposed.
- Test classes are split by granularity (`TestThreeLevelClassification`, `TestTwoLevelClassification`) rather than the single `TestClassification` sketched in §6.
