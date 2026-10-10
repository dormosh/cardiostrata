# Implementation Plan — Modified Long QT Syndrome Diagnostic Score

**Status:** Implemented — `cardioriskmcp/calculators/lqts_diagnostic_score.py`, `tests/test_lqts_diagnostic_score.py`
**Gap reference:** `missing.md` §2 (classifications & rule-based tools), §5 suggested order step 6
**Primary source:** 2022 ESC Guidelines for the management of patients with ventricular arrhythmias and the prevention of sudden cardiac death (`ehac262`), Sec 7.2.2 *Long QT syndrome (including acquired long QT syndrome)*, **Table 10** `tbl_ehac262-T10` — "Modified long QT syndrome diagnostic score"
**Diagnostic threshold (prose, same section, `chk_055_02_e97522ca`):**
> *"This panel of experts has confirmed the diagnostic criteria proposed in the previous version of the guidelines: a QTc ≥480 ms or a LQTS risk score >3 (Table 10) for clinical diagnosis. In the presence of arrhythmic syncope or CA, a QTc ≥460 ms is sufficient to consider a diagnosis of LQTS."*
**Primary literature:** Schwartz PJ, Moss AJ, Vincent GM, Crampton RS. **Diagnostic criteria for the long QT syndrome. An update.** *Circulation* 1993;88(2):782–4 — PMID 8339437 (origin of the score; the ESC "modified" version adds the genetic criterion and drops congenital deafness)

---

## 1. What we are implementing

A **diagnostic** score, not a prognostic one. Thirteen criteria in four categories; the total is the probability that the patient has LQTS.

| Category | Finding | Criteria | Points |
|---|---|---|:---:|
| ECG | QTc | ≥480 ms | 3.5 |
| ECG | QTc | 460–479 ms | 2.0 |
| ECG | QTc | 450–459 ms (**in males**) | 1.0 |
| ECG | QTc | ≥480 ms during 4th minute of recovery from exercise stress test | 1.0 |
| ECG | Torsade de pointes | — | 2.0 |
| ECG | T wave alternans | — | 1.0 |
| ECG | Notched T wave in 3 leads | — | 1.0 |
| ECG | Low heart rate for age | — | 0.5 |
| Clinical history | Syncope | with stress | 2.0 |
| Clinical history | Syncope | without stress | 1.0 |
| Family history | Family member(s) with definite LQTS | — | 1.0 |
| Family history | Unexplained SCD at age <30 years in first-degree family | — | 0.5 |
| Genetic finding | Pathogenic mutation | — | 3.5 |

Interpretation — two different published readings, both implemented:

| Total | LQTS probability (Schwartz 1993) | |
|---|---|---|
| ≤1.0 | low | genetic testing not indicated |
| 1.5 – 3.0 | intermediate | pursue the diagnosis |
| ≥3.5 | high | ~80% chance of a positive genetic test |

and the ESC 2022 rule, which is a **diagnosis** statement rather than a probability: **QTc ≥480 ms OR score >3**.

## 2. Reachable scores

The three QTc rows are mutually exclusive (one QTc per patient) and syncope has three states, so the reachable set is **every multiple of 0.5 from 0 to 16.0** — 33 values, no gaps. Max = 3.5 (QTc) + 1.0 (recovery) + 2.0 (TdP) + 1.0 (TWA) + 1.0 (notched) + 0.5 (low HR) + 2.0 (syncope with stress) + 1.0 (family) + 0.5 (SCD) + 3.5 (mutation) = **16.0**. The test suite enumerates the product and asserts the range, the step, and that every reachable value falls in exactly one probability band.

All point values are multiples of 0.5, so they are exact in binary floating point; the total is still rounded to 1 dp on output to keep the JSON clean.

## 3. Design decisions

### 3.1 id, module, classes

id **`lqts_diagnostic_score`**, module `cardioriskmcp/calculators/lqts_diagnostic_score.py`, classes `LqtsDiagnosticScoreInput` / `LqtsDiagnosticScoreCalculator` / `LqtsDiagnosticScoreResult`. `score_unit: "points"`.

The id says *diagnostic* on purpose: `hcm_risk_scd`, `lmna_risk_vta` and `pln_risk` in the same guideline family are prognostic, and an LLM choosing between them reads only the id and the description.

### 3.2 Inputs

```
sex                                          male|female (normalize_sex)
qtc_ms                                       float, 200-800
qtc_ge_480_in_fourth_minute_of_recovery      bool
torsade_de_pointes                           bool
t_wave_alternans                             bool
notched_t_wave_in_three_leads                bool
low_heart_rate_for_age                       bool
syncope                                      enum none | with_stress | without_stress
family_member_with_definite_lqts             bool
unexplained_scd_first_degree_under_30        bool
pathogenic_mutation                          bool
```

- **`qtc_ms` is required.** Every published use of the score starts from a QTc; a patient with a normal QTc enters 0 rather than being left blank, and leaving it blank would make `criteria_points` ambiguous about whether the item was absent or unmeasured.
- **`sex` is required** because one QTc row is male-only.
- **`syncope` is a three-state enum, not two booleans.** "with stress" (2.0) and "without stress" (1.0) describe the same event; two booleans would let a caller score both (3.0) for one history.

### 3.3 QTc banding

Bands are evaluated top-down and are mutually exclusive: `qtc ≥ 480` → 3.5; `460 ≤ qtc < 480` → 2.0; `male and 450 ≤ qtc < 460` → 1.0; otherwise 0. Table 10 prints the middle rows as "=460–479" and "=450–459"; the `=` is a typesetting artefact for a range, and the half-open form keeps a float `qtc_ms` (e.g. 479.6) inside a band instead of falling in a gap.

The fourth QTc row (≥480 ms in the 4th minute of recovery) is a **separate, additive** criterion — it comes from an exercise test, not the resting ECG — so it is a boolean, not part of the banding.

### 3.4 What `score` and `risk_level` mean

`score` = the total (0–16, 1 dp). `risk_level` = the Schwartz probability band: `low` / `intermediate` / `high`. The ESC diagnostic rule is reported separately, because it is a different question:

```python
class LqtsDiagnosticScoreResult(CalculatorResult):
    criteria_points: dict[str, float]         # every Table 10 row, 0.0 or its point value
    lqts_probability: str                     # low | intermediate | high
    meets_score_criterion: bool               # score > 3   (ESC 2022)
    meets_qtc_criterion: bool                 # resting QTc >= 480 ms
    clinical_diagnosis_supported: bool        # either of the two
    genetic_testing_indicated: bool           # score >= 3.0
    warnings: list[str] = []
```

### 3.5 Warnings (all traceable to a source)

1. **Always** — QTc is assumed Bazett-corrected, and secondary causes of QT prolongation (drugs, electrolyte disturbance, acquired cardiac conditions) must be excluded before the score is read as LQTS. Sec 7.2.2 of the same guideline is about *acquired* LQTS.
2. **Female with QTc 450–459 ms** — the row is male-only, so no point; the asymmetry is easy to miss.
3. **Score exactly 3.0** — below the ESC ">3" diagnostic threshold but at the ≥3.0 referral-for-genetic-testing threshold; the two rules disagree at this single value.
4. **`clinical_diagnosis_supported` via score alone, resting QTc <480 ms** — legitimate under the guideline (e.g. a pathogenic mutation carries the diagnosis independent of QT duration), but worth surfacing because it is the counter-intuitive branch.
5. **`pathogenic_mutation` true** — the guideline notes relatives with a mutation but no QT prolongation still receive a diagnosis of LQTS.

## 4. Edge cases

| Case | Behaviour |
|---|---|
| Nothing present, QTc 430 | 0.0 → `low`, no diagnosis |
| QTc 480 alone | 3.5 → `high`, `meets_qtc_criterion` and `meets_score_criterion` both true |
| QTc 479 | 2.0 → `intermediate`, no diagnosis |
| QTc 460 | 2.0 |
| QTc 459 male | 1.0 → `low` |
| QTc 459 female | 0.0 + warning 2 |
| QTc 449 male | 0.0 |
| QTc 480 + recovery 480 + TdP + TWA + notched + low HR + syncope with stress + family + SCD + mutation | 16.0 |
| Score 3.0 | `intermediate`, `meets_score_criterion` False (rule is **>3**), `genetic_testing_indicated` True, warning 3 |
| Score 3.5 | `high`, `meets_score_criterion` True |
| `syncope="with_stress"` | 2.0, never 3.0 |
| `syncope="none"` | 0.0 |
| Unknown `syncope` value | rejected, three accepted values listed |
| QTc out of 200–800 | Pydantic range error |

## 5. Test plan — `tests/test_lqts_diagnostic_score.py`

- **`TestInputModel`** — minimal valid input; each missing field; QTc domain; sex normalization; syncope enum normalization and rejection.
- **`TestCalculatorMetadata`** — name, `score_unit == "points"`, input model identity, schema, description states it is diagnostic and cites the >3 rule.
- **`TestQtcBanding`** (parametrized) — 449 / 450 / 459 / 459.9 / 460 / 479 / 479.9 / 480 / 600, male and female; asserts exactly one QTc row is ever non-zero.
- **`TestCriteria`** — each Table 10 row alone yields exactly its published point value and nothing else.
- **`TestProbabilityBands`** — 1.0 / 1.5 / 3.0 / 3.5 boundaries.
- **`TestEscDiagnosticRule`** — QTc ≥480 with a low score; score >3 with QTc <480; both false; both true.
- **`TestExhaustiveEnumeration`** — the full product over all rows: total is a multiple of 0.5, within [0, 16], `criteria_points` sums to `score`, and each total lands in exactly one band.
- **`TestWarnings`** — the five warnings of §3.5.
- **`tests/test_registry.py`** — add `"lqts_diagnostic_score"`, bump the count, one end-to-end case.

## 6. Documentation and repo bookkeeping

1. `README.md` — new row under *Inherited Arrhythmias*; counts 30 → 31.
2. `docs/calculators.md` — new section: the verbatim Table 10, the two interpretation systems and why both are reported, the "modified" difference from Schwartz 1993 (genetic criterion added, congenital deafness dropped), the Bazett/secondary-cause caveats, and a note that this is a **diagnostic** score unlike the other inherited-cardiac ids.
3. `missing.md` — mark the §2 row implemented, add `lqts_diagnostic_score` to the baseline list, tick §5 step 6.

## 7. Implementation sequence

| # | Step | Files |
|---|---|---|
| 1 | Input model + Table 10 tables + calculator + result subclass | `calculators/lqts_diagnostic_score.py` |
| 2 | Tests incl. exhaustive enumeration | `tests/test_lqts_diagnostic_score.py` |
| 3 | Registration + registry test | `calculators/__init__.py`, `tests/test_registry.py` |
| 4 | README, `docs/calculators.md`, `missing.md` | 3 files |

## 8. Risks and pitfalls

- **Reading it as a risk score.** A high value means "this patient probably has LQTS", not "this patient is at high risk of SCD". The id, description and `lqts_probability` field all have to say so.
- **Double-counting QTc.** The three resting-QTc rows are alternatives; summing them would inflate the score by up to 6.5.
- **Double-counting syncope.** Same reason, up to 3.0.
- **">3" vs "≥3.5".** The ESC diagnostic rule (`>3`) and the Schwartz high-probability band (`≥3.5`) coincide on the reachable grid — every reachable score above 3 is ≥3.5 — but the *genetic-testing referral* threshold (≥3.0) is different again. Three thresholds, one score; each is reported as its own boolean rather than folded into one.
- **Bazett.** The score's cut-offs assume Bazett correction; QTc is over-corrected above 90 b.p.m. and under-corrected below 50.

## 9. Explicitly out of scope

- The **1-2-3 LQTS risk calculator** (`chk_055_07_cc995203`) — a prognostic model with coefficients not in the corpus.
- **Acquired / drug-induced LQTS** thresholds (Sec 7.2.2's second half) — a different question with no score.
- Short QT syndrome, and the `ehac262` tables for CPVT / Brugada / catecholaminergic polymorphic VT.
- Family-screening cascade logic.

## 10. What shipped beyond the plan

- `BOOLEAN_ROWS` maps input field names to Table 10 criterion keys, and the two names differ for the exercise-recovery row (`qtc_ge_480_in_fourth_minute_of_recovery` → `qtc_ge_480_ms_fourth_minute_recovery`, so the criterion key reads as a QTc row in `criteria_points`). Tests use the map instead of assuming the two are identical.
- The exhaustive test asserts the reachable set equals **every** half-point value in [0, 16], not merely that it is a subset — a missing row would show up as a hole in the grid rather than as a wrong total.
