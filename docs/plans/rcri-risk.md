# Implementation Plan — Revised Cardiac Risk Index (RCRI, 1999)

**Status:** Implemented — `cardioriskmcp/calculators/rcri.py`, `tests/test_rcri.py`
**Gap reference:** `missing.md` §1 item #11, §5 suggested order step 3
**Primary source:** 2022 ESC Guidelines on cardiovascular assessment and management of patients undergoing non-cardiac surgery (`ehac270`), Sec 4.1.1 *General risk calculators*, **Table 6** `tbl_ehac270-T6` — row "Revised Cardiac Risk Index (RCRI) (1999)"
**Supporting prose:** `chk_028_02_d096a019` (Sec 4.1.1) — the only place in the guideline that gives a risk figure for **score 0**
**Guideline recommendation:** 2022 NCS, Sec 3.3.1 **Table 2** `tbl_ehac270-ILT2`, **Class I, Level B**: *"It is recommended to perform a pre-operative risk assessment, ideally at the same time as the NCS is proposed."* (RCRI itself is not given a class; the guideline names it as the accessible tool — *"The RCRI can be used without a web connection, whereas the ACS NSQIP is procedure-specific and is only available on the web."*)
**Primary literature:** Lee TH, Marcantonio ER, Dumont MC, et al. **Correction of the Cardiac Risk Index for Preoperative Risk.** *JAMA* 1999;282(17):1663 (derivation cohort n = 1422, the same n printed in Table 6)
**External reference used for variable definitions:** MDCalc RCRI (the interactive calculator Table 6 itself points to) and the VISION validation protocol (Roshanov et al., *BMJ Open* 2017;7:e013510 — PMID 28069624), which restates the original RCRI components verbatim.

---

## 1. What we are implementing

Six binary criteria, one point each; the score is the count.

| Criterion | Points |
|---|:---:|
| Ischaemic heart disease | 1 |
| Cerebrovascular disease | 1 |
| History of congestive heart failure | 1 |
| Insulin therapy for diabetes | 1 |
| Serum creatinine ≥2 mg/dL | 1 |
| High-risk surgery | 1 |

Event rates as printed in Table 6 and, for score 0, in the Sec 4.1.1 prose:

| Score | 30-day MI / cardiac arrest / death | Source |
|---|---|---|
| 0 | 4% | prose `chk_028_02` only — **Table 6 has no score-0 row** |
| 1 | 6.0% (4.9–7.4) | Table 6 |
| 2 | 10.1% (8.1–10.6) | Table 6 |
| ≥3 | 15% (11.1–20.0) | Table 6 |

Model performance quoted by the guideline: **AUC 0.68–0.76**, derivation n = 1422, "externally validated in various surgical populations".

## 2. Reachable scores

Six independent booleans → **0, 1, 2, 3, 4, 5, 6**, all reachable. Scores 3–6 share the single ≥3 band. The test suite enumerates all 2⁶ = 64 combinations.

## 3. Design decisions

### 3.1 id, module, classes

id **`rcri`**, module `cardioriskmcp/calculators/rcri.py`, classes `RcriInput` / `RcriCalculator` / `RcriResult`. `score_unit: "points"`.

### 3.2 Inputs — raw creatinine, not a boolean

```
history_of_ischaemic_heart_disease      bool
history_of_congestive_heart_failure     bool
history_of_cerebrovascular_disease      bool
insulin_treated_diabetes                bool
serum_creatinine_mg_dl                  float, optional   } exactly one required
serum_creatinine_umol_l                 float, optional   }
surgery_category                        enum
```

Two deliberate departures from "six booleans":

- **Creatinine is a number.** The repo's convention is to take measurable quantities raw and apply the cut-off in code (`pesi` takes `heart_rate`, not `heart_rate_ge_110`). Both unit spellings are accepted because European labs report µmol/L; exactly one must be supplied, so the caller cannot feed the same value twice under two names.
- **Surgery is an enum, not a boolean.** `high_risk_surgery: bool` would force the caller to already know the definition. The enum carries it: `intraperitoneal`, `intrathoracic`, `suprainguinal_vascular`, `other`. This is Lee 1999's definition (restated by MDCalc and by the VISION protocol), **not** the ESC Table 5 "high surgical risk (>5%)" list — see §5.

### 3.3 What `score` and `risk_level` mean

`score` = count of criteria present (0–6).

**`risk_level` is `"Not available"`.** Neither Table 6 nor Sec 4.1.1 names any RCRI category — the guideline reports an event rate per score, not strata. This follows the precedent already set for `score2_hf`, `smart2_hf`, `life_hf` and `life_preserved`, and the reason is stated in a warning. The interpretation lives in `estimated_mace_risk_pct` / `estimated_mace_risk_ci`.

### 3.4 Result extras (per ADR-0002)

```python
class RcriResult(CalculatorResult):
    criteria_present: dict[str, int]        # six canonical keys, 0/1
    estimated_mace_risk_pct: float          # 4.0 | 6.0 | 10.1 | 15.0
    estimated_mace_risk_ci: Optional[str]   # "4.9-7.4" | "8.1-10.6" | "11.1-20.0" | None for score 0
    outcome_definition: str                 # "30-day myocardial infarction, cardiac arrest, or death"
    model_auc: str                          # "0.68-0.76"
    warnings: list[str] = []
```

### 3.5 Warnings (all traceable to a source)

1. **Always** — no named risk categories exist in the guideline; the event rate is the interpretation.
2. **Score 0** — Table 6 prints no score-0 row; the 4% comes from the Sec 4.1.1 sentence, which is inconsistent with the same guideline's own table (4% at zero factors is higher than the 6% it gives at one factor by only 2 points, whereas the original derivation reported a substantially lower rate at score 0). Flag it as the least reliable number in the model.
3. **Creatinine exactly at the threshold** — ESC Table 6 says **≥2 mg/dL**, Lee 1999 and MDCalc say **>2 mg/dL (177 µmol/L)**. At exactly 2.0 the two disagree; we award the point (guideline wins) and say so.
4. **`surgery_category == "other"`** — the RCRI counts only intraperitoneal, intrathoracic and suprainguinal vascular surgery, which is *not* the ESC Table 5 surgical-risk list (that one calls oesophagectomy, pneumonectomy, symptomatic carotid stenting etc. "high risk"). A patient can be RCRI-0 and undergoing >5%-risk surgery.

## 4. Edge cases

| Case | Behaviour |
|---|---|
| No criteria, `other` surgery | score 0 → 4.0%, `ci = None`, warning 2 |
| All six criteria | score 6 → 15.0% (≥3 band) |
| Creatinine 2.0 mg/dL exactly | point awarded + threshold warning |
| Creatinine 1.99 mg/dL | no point |
| Creatinine 176.8 µmol/L | point awarded (2.0 mg/dL × 88.4) |
| Creatinine 176.7 µmol/L | no point |
| Both creatinine fields | `ValueError` |
| Neither creatinine field | `ValueError` naming both fields |
| `surgery_category` given as `"Intraperitoneal"` | normalized; unknown value rejected with the four accepted ones listed |
| Score 3, 4, 5 or 6 | all map to the single "≥3" row — asserted for each |

## 5. Test plan — `tests/test_rcri.py`

- **`TestInputModel`** — minimal valid input; each missing boolean in turn; creatinine exclusivity both ways; ranges; enum normalization and rejection.
- **`TestCalculatorMetadata`** — name, `score_unit == "points"`, input model identity, schema, description mentions the outcome and the six criteria.
- **`TestCriteria`** (parametrized) — each criterion alone scores exactly 1; the three high-risk surgery categories each score 1; `other` scores 0; creatinine at 1.99 / 2.0 / 2.01 mg/dL and 176.7 / 176.8 / 176.9 µmol/L.
- **`TestRiskEstimates`** — the four rows of §1, including the CI strings and the `None` CI at score 0.
- **`TestExhaustiveEnumeration`** — all 64 combinations: score equals the count, `criteria_present` sums to the score, and the risk estimate is monotone non-decreasing.
- **`TestWarnings`** — the four warnings of §3.5 fire in the right situations and no others.
- **`tests/test_registry.py`** — add `"rcri"`, bump the count, one end-to-end case.

## 6. Documentation and repo bookkeeping

1. `README.md` — new row (category *Perioperative Risk*, alongside `euroscore_ii` which is cardiac surgery); counts 30 → 31.
2. `docs/calculators.md` — new section: the Table 6 row quoted, the four-row risk table, the score-0 discrepancy, the ≥ vs > creatinine discrepancy, the RCRI-vs-ESC-Table-5 surgery definition distinction, and a "RCRI (non-cardiac surgery) vs EuroSCORE II (cardiac surgery)" note.
3. `missing.md` — mark item #11 implemented, add `rcri` to the baseline list, tick §5 step 3.

## 7. Implementation sequence

| # | Step | Files |
|---|---|---|
| 1 | Input model + criteria + calculator + result subclass | `calculators/rcri.py` |
| 2 | Tests incl. 64-combination enumeration | `tests/test_rcri.py` |
| 3 | Registration + registry test | `calculators/__init__.py`, `tests/test_registry.py` |
| 4 | README, `docs/calculators.md`, `missing.md` | 3 files |

## 8. Risks and pitfalls

- **The score-0 figure.** 4% is what the guideline says and what we return, but it is prose, it is absent from the table, and it is far above the rate usually quoted for zero risk factors. Returning it silently would be misleading; returning something else would contradict the corpus. Return it, warn about it.
- **≥2 vs >2 mg/dL** — a one-point swing exactly at the threshold.
- **Two different "high-risk surgery" definitions in the same guideline** (Table 5 vs RCRI). The enum makes the RCRI one explicit; the warning covers the confusion.
- **No named strata** — resist inventing "low/moderate/high"; the guideline does not define them and downstream ESC recommendations key off *surgery* risk and biomarkers, not RCRI bands.
- **Insulin-treated diabetes ≠ diabetes.** A metformin-only diabetic scores 0.

## 9. Explicitly out of scope

- The other four calculators in Table 6 (**SRIC, ACS NSQIP, SORT, AUB-HAS2**) — `missing.md` §5 step 7; SRIC/NSQIP/SORT need coefficients that are not in the corpus.
- DASI / functional capacity (`chk_030_01`) and the biomarker-triggered work-up pathway.
- Combining RCRI with the ESC surgical-risk table into a single "total risk" statement.

## 10. What shipped beyond the plan

- `MAX_SCORE`, `MODEL_AUC`, `OUTCOME_DEFINITION`, `CRITERION_KEYS` and both creatinine thresholds are module-level constants, so the tests assert against the same objects the calculator uses rather than re-typing the guideline numbers.
- The µmol/L threshold warning fires inside a ±0.5 µmol/L window rather than on exact equality, because 177 and 176.8 µmol/L are the same threshold written with different rounding — a value of 177.0 is "on the threshold" for every practical purpose.
