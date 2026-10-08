# Implementation Plan — SCORE2-HF (incident heart failure in primary prevention)

**Status:** Implemented — `cardioriskmcp/calculators/score2_hf.py`, `tests/test_score2_hf.py` (140 tests), registered in `calculators/__init__.py` and `tests/test_registry.py` (2 end-to-end cases). All four §11 decisions were taken as proposed; three small deviations from §6 are recorded in §12, and a two-axis code review produced four follow-up fixes recorded in §13. Suite: 931 → 1073 tests, 27 → 28 calculators.
**Gap reference:** `missing.md` §1 item **#3** — this plan closes it. (It is *not* the same model as `smart2_hf` (#4, implemented); see `docs/plans/smart2-hf-risk.md` §0.1.)
**Primary source:** SCORE2-HF Writing Group and ESC Cardiovascular Risk Collaboration (CRC) Unit. **Prediction of incident heart failure in individuals without prior cardiovascular disease: the SCORE2-HF risk model.** *Eur Heart J* 2026;47(34):4758–4772 — doi 10.1093/eurheartj/ehag154, **PMID 41810943**, **PMC13549722**
**Normative parameter tables:** Supplementary **Methods Table 1** (all 19 log-SHR coefficients, both baseline survivals, all 16 recalibration scale pairs) + Supplementary **Appendix S1** = the official Excel calculator (`docs/SCORE2-HF_calculator.xlsm`)
**Guideline cross-references:** 2026 ESC HF (`ehag100`) Sec 4.1.2 `sec_024_412_risk_scores_for_individuals_without_heart_failure` / chunk `chk_024_01_5845df18`; 2026 ESC/ERA CKD (`ehag098`) Sec 4.2.1 — **Table T4** `tbl_ehag098-T4`
**Siblings:** `score2`, `score2_op`, `score2_diabetes` (same region vocabulary, same recalibration algebra) and `smart2_hf` (same endpoint, secondary prevention)

---

## 0. The two-calculator question — recommendation: **one calculator, two input modes**

You asked whether to build a full-coefficient SCORE2-HF *and* a simplified one. My recommendation after the investigation is **one calculator id (`score2_hf`) with a graded input contract**, not two ids. The evidence:

### 0.1 The Excel in `docs/` is **not** a simplified model — it is the full model

I unpacked the workbook (it is a zip; the arithmetic lives in the hidden third sheet `values`, not in `calculator`):

- Sheets: `Introduction and country list`, `calculator` (input form + two output cells), `values` (hidden — the actual model).
- `values` contains **all 19 coefficients** of Supplementary Methods Table 1, sex-specific columns (`E`–`I` men, `K`–`O` women), including the two T2DM-only predictors (`I7` = −0.0258 diabetes age at diagnosis, `O7` = −0.0921 for women) and the HbA1c block (`E11`/`F11`, `K11`/`L11`). Nothing is dropped, rounded to bands, or replaced by a lookup table.
- `calculator!B15`/`B16` are pure `IF` chains over region × sex pointing at `values!D14:D17`, `D19:D22`, `J14:J17`, `J19:J22` — i.e. the eight region/sex/horizon outputs of the same single model.
- **Byte-identical to the published appendix:** `md5 2667a503e50ce8cea51a2cae8aa30866` for both `docs/SCORE2-HF_calculator.xlsm` and the `SCORE2-HF_calculator.xlsm` inside `ehag154_supplementary_data.zip` from PMC. Your local copy *is* Appendix S1.

So "complete version" and "Excel version" are the same model. Two ids would carry identical arithmetic and differ only in which inputs they demand — which is an input-contract question, not a model question.

### 0.2 No published simplified SCORE2-HF exists

- Europe PMC `"SCORE2-HF"` returns **4 records in total** (the model paper, LIFE-Preserved, and two unrelated papers). No variant, no abridged model, no preprint.
- The 30-page supplement contains no "simplified" SCORE2-HF. The only occurrence of "simplified" in the paper is *"the published, simplified logistic regression implementation of PREVENT-HF"* — the AHA comparator, not this model.
- The paper says the Excel (Appendix S1) **is** the clinical calculator, and that "further online calculators/apps will be made available". There is no second published form.

### 0.3 Repo precedent: a second id means a second *published* model

Every existing pair in `cardioriskmcp/calculators/` is a distinct peer-reviewed model: `reveal2` / `reveal2_lite` (REVEAL Lite 2 is separately published), `pah_risk_3strata` / `pah_risk_4strata` (Table 16 vs Table 18), `score2` / `score2_op` / `score2_diabetes` (three derivations), `smart2` / `smart2_hf`. A `score2_hf_lite` with coefficients we chose ourselves would be the first invented model in the repo, and the SMART2-HF plan already set the house line on inventing parameters ("medxy's risk tiers are unsourced and must not be adopted", §0.2 there).

### 0.4 What the second "version" should actually be: a reduced-input mode of the same model

The thing that genuinely varies at the bedside is **input availability**, not coefficients. SCORE2-HF's two T2DM-only predictors are the least available variables in the whole model — in the paper's own data (Supplementary Methods Table 2) **HbA1c was missing for 53% of derivation-cohort diabetics and age at diagnosis for 49%**; in validation cohorts 40–47% and 0–14%. The official Excel handles this by **refusing to produce a number**: `B15`/`B16` return `" "` when `diabetes="yes"` and either of `B12`/`B13` is blank or `"NA"`. A calculator that returns nothing for half of all T2DM patients is the real gap to close.

**Recommendation:** `score2_hf` accepts the full variable set; when `diabetes=true` and the two T2DM-only fields are absent it still computes, imputes them at the **derivation-cohort medians** (Table 1: HbA1c 51 mmol/mol men / 52 women; age at diagnosis 54 / 55), and says so in `warnings`. Same shape as `smart2_hf`'s optional `hscrp` (§3.5 there), with a better default than the centring value — see §0.5.

### 0.5 The imputation choice matters, and it is quantified

For a 65-year-old man, low region, SBP 140, BMI 29, on antihypertensives, eGFR 72, T2DM, details unknown:

| Strategy | 10-year risk | Note |
|---|---|---|
| zero contribution (i.e. HbA1c = 31 mmol/mol, diagnosis at 50 — the model's centring values) | 8.47% | HbA1c 31 is a **non-diabetic** level; systematically low |
| **derivation-cohort medians (HbA1c 51, diagnosis at 54)** | **9.75%** | recommended; matches how the paper handled missingness |
| IQR extremes (HbA1c 41–64, diagnosis 46–60) | 9.32 – 10.52% | the honest uncertainty band |

The zero-contribution shortcut (the `smart2_hf` hsCRP pattern) understates by **0.6–1.3 pp** across ages and sexes because the SCORE2-HF HbA1c centring value sits below the diabetic range, whereas SMART2-HF's CRP centring value sits at its population median. Median imputation is the right call here and is a deliberate, documented departure from `smart2_hf`.

### 0.6 Alternatives considered and rejected

| Alternative | Verdict |
|---|---|
| Two ids, `score2_hf` + `score2_hf_lite`, same coefficients, different required fields | Rejected: two ids for one model splits the registry surface, doubles the doc/test surface, and invites callers to think `lite` is a validated abridged model (as REVEAL Lite 2 genuinely is). |
| Two ids, `score2_hf` (10-year) + `score2_hf_30y` | Rejected: the 30-year estimate is not a separate model — it is the *same* uncalibrated 10-year risk pushed through a different scale pair (§1.3). Splitting it would duplicate the entire LP. |
| A `horizon` input field (the `prevent_cvd_base10y` `outcome` pattern) | Rejected: 30-year risk is undefined above age 59, so the field would accept impossible combinations, and `score`'s meaning would depend on input. Return both instead; `score` is always the 10-year number. |
| A bands/chart version (SCORE2-style risk charts) | Out of scope (§10). |

---

## 1. What the model actually is (verified, not assumed)

Sex-specific **Fine–Gray competing-risk** subdistribution models (stratified by cohort), derived in UK Biobank plus ERFC cohorts (611 778 people without prior CVD/HF, 21 818 incident HF events; the main text says "UKB and 24 ERFC cohorts", the supplement says "24 cohort studies (the UK Biobank and 23 studies from the ERFC)" — the abstract's "25 prospective cohorts" matches the supplement), then **recalibrated** to contemporary 10-year and 30-year HF incidence in four European regions using WHO mortality + five population data sources (>36 million people). External validation: CPRD, HUNT3, Estonian Biobank — 1 336 824 people, 36 841 HF events; C-index 0.827 / 0.839 / 0.874.

Unlike `smart2_hf`, **there is no lifetable at use time**. The competing-risk adjustment is already baked into the subdistribution coefficients and into the recalibration; the calculator is closed-form, exactly like `score2`.

### 1.1 Linear predictor — Supplementary Methods Table 1 (19 terms, sex-specific)

```
LP = Σ (transformed risk factor × log SHR)
```

| Risk factor (unit) | Transformed | Log SHR men | Log SHR women |
|---|---|---|---|
| Age (y) | `cage = (age − 60)/5` | 0.4578 | 0.5298 |
| Smoking (current vs other) | `smallbin` | 0.4956 | 0.7219 |
| Antihypertensive medication | `hypdbin` | 0.4629 | 0.5420 |
| SBP (mmHg) | `csbp = (sbp − 120)/20` | 0.1456 | 0.1460 |
| BMI (kg/m²) | `cbmi = (bmi − 25)/5` | 0.3065 | 0.3100 |
| BMI² | `cbmi*cbmi` | 0.0027 | **−0.0058** |
| Diabetes (yes vs no) | `hxdiabbin` | 0.1493 | 0.2690 |
| ln eGFR (mL/min/1.73 m²) | `clnegfr = (ln(egfr) − 4.5)/0.15` | −0.0298 | −0.0528 |
| ln eGFR² | `clnegfr*clnegfr` | 0.0046 | 0.0045 |
| Antihypertensive × SBP | `csbp*hypdbin` | −0.0443 | −0.0511 |
| Smoking × age | `cage*smallbin` | −0.0624 | −0.1064 |
| SBP × age | `cage*csbp` | −0.0227 | −0.0096 |
| Diabetes × age | `cage*hxdiabbin` | 0.0342 | 0.0149 |
| Antihypertensive × age | `cage*hypdbin` | −0.0333 | −0.0514 |
| BMI × age | `cage*cbmi` | −0.0154 | −0.0257 |
| ln eGFR × age | `cage*clnegfr` | 0.0031 | 0.0034 |
| **T2DM only** — age at diagnosis (y) | `cagediab = (agediab − 50)/5` if `hxdiabbin=1`, else 0 | −0.0258 | −0.0921 |
| **T2DM only** — HbA1c (mmol/mol, IFCC) | `chba1c = (hba1c − 31)/9.34` if `hxdiabbin=1`, else 0 | 0.1058 | 0.1182 |
| **T2DM only** — HbA1c × age | `cage*chba1c` (same conditional) | −0.0175 | −0.0113 |

The Excel groups the terms by predictor rather than by order (`values!D3:D11`), which is a useful cross-check on the transcription: e.g. `D4 = csbp*E4 + csbp*cage*F4` (SBP main + SBP×age), `D7 = IF(diab, E7 + cage*F7 + cagediab*I7, 0)` (diabetes main + diabetes×age + age at diagnosis), `D8 = IF(hyp, E8 + cage*F8 + csbp*H8, 0)` (medication main + medication×age + medication×SBP).

### 1.2 Uncalibrated 10-year risk

```
uncalibrated = 1 − baseline_survival ^ exp(LP)      men: 0.9885   women: 0.9924
```

The paste in the request renders this as `1-basesurv exp(linear predictor)`, which is ambiguous. The Excel is explicit: `D13 = 1-0.9885^EXP(D12)`. **Power, not product.**

### 1.3 Regional calibration — both horizons read the *same* uncalibrated 10-year risk

```
calibrated_x-year_risk = 1 − exp( −exp( scale1 + scale2 × ln(−ln(1 − uncalibrated_10y_risk)) ) )
```

| Region | Horizon | Men (scale1, scale2) | Women (scale1, scale2) |
|---|---|---|---|
| Low | 10-y | 0.2247, 0.8758 | −0.0229, 0.8181 |
| Low | 30-y | 1.2857, 0.6971 | 1.6742, 0.7311 |
| Moderate | 10-y | 0.5441, 0.8695 | 0.3562, 0.8511 |
| Moderate | 30-y | 1.5053, 0.6786 | 2.1173, 0.7724 |
| High | 10-y | 0.7070, 0.7344 | 0.7611, 0.7779 |
| High | 30-y | 0.7495, **0.3944** | 1.6327, 0.5536 |
| Very high | 10-y | 1.0927, 0.6785 | 1.2640, 0.7459 |
| Very high | 30-y | 0.9650, **0.3275** | 1.7426, 0.4598 |

Three things a reviewer must not "correct":

1. **The 30-year risk is not built from a 30-year uncalibrated risk.** Its input is the uncalibrated **10-year** risk. The Excel proves it: `D19:D22` reference `D13`, the same cell as `D14:D17`. There is no 30-year baseline survival.
2. **The argument of `ln(−ln(1−·))` is a probability, not a percentage.** The `×100` happens only at the end ("final estimate should be multiplied by 100").
3. **The high- and very-high-region 30-year slopes are much flatter than the moderate one.** Consequence, computed from the published constants: for **men**, the high-region 30-year estimate falls *below* the moderate-region one once the uncalibrated 10-year risk exceeds **6.8%**; for **women**, above **10.4%**. Example (E3 below): moderate 79.58% vs high 79.06%. This is real published parameterisation, not a transcription error — do not "fix" it, and do not write a test asserting strict region monotonicity for the 30-year output. (10-year risks are monotone across regions except in the >96% saturation zone.)

### 1.4 Risk regions and the country map

Regions are the SCORE2 regions (Supplementary Table 5, WHO CVD mortality). The Excel's first sheet lists them; it matches Table S5 **except that the Excel omits the Russian Federation**, which Table S5 places in the very-high-risk region (368.8 per 100 000). The repo's existing `score2` / `score2_op` / `score2_diabetes` `region` field descriptions already carry the full lists including the Russian Federation, so `score2_hf` should reuse that wording verbatim rather than the Excel's.

Low: Belgium, Denmark, France, Israel, Luxembourg, Netherlands, Norway, Spain, Switzerland, United Kingdom.
Moderate: Austria, Cyprus, Finland, Germany, Greece, Iceland, Ireland, Italy, Malta, Portugal, San Marino, Slovenia, Sweden.
High: Albania, Bosnia and Herzegovina, Croatia, Czechia, Estonia, Hungary, Kazakhstan, Poland, Slovakia, Turkey.
Very high: Algeria, Armenia, Azerbaijan, Belarus, Bulgaria, Egypt, Georgia, Kyrgyzstan, Latvia, Lebanon, Libya, Lithuania, Montenegro, Morocco, Republic of Moldova, Romania, Russian Federation, Serbia, Syrian Arab Republic, Tunisia, Ukraine, Uzbekistan.

### 1.5 Verification already performed (this is the parity anchor)

I wrote an independent implementation from Supplementary Methods Table 1 and compared it to the **cached values in the official Excel's `values` sheet** (default patient: 55-year-old man, low-risk region, SBP 120, BMI 25, current smoker, no T2DM, no antihypertensive, eGFR 90):

| Quantity | Excel (cached) | This implementation | Difference |
|---|---|---|---|
| LP men (`D12`) | 0.1002417530469735 | 0.10024175304697354 | 0 |
| LP women (`J12`) | 0.29857131742800397 | 0.29857131742800397 | 0 |
| uncalibrated men (`D13`) | 1.2704804686102467e−2 | 0.012704804686102467 | 0 |
| all 8 region × sex 10-year outputs (`D14:D17`, `J14:J17`) | — | — | **0** |
| all 8 region × sex 30-year outputs (`D19:D22`, `J19:J22`) | — | — | **0** |

**All 16 published outputs reproduce bit-for-bit.** This is a stronger anchor than the SMART2-HF lifetable check (which matched to 2×10⁻⁵ pp), and it means the model is fully specified and independently reproducible.

Second, softer check — the paper's Results narrative: "among 70-year-old men or women from the low-risk region who were non-smokers, with no history of T2DM, hypertension or obesity, the average 10-year risk of HF was 8% and 6%; with all four adverse risk factors, 24% and 20%; in the very high-risk region, 30% and 26% with none, 59% with all four." A reference-profile 70-year-old (SBP 120, BMI 25, eGFR 90) gives 5.5%/4.2% and 23.6%/18.6%; with population-realistic 70-year-old values (SBP 145, BMI 32, eGFR 55–90, T2DM details at medians) the four-adverse cases land at 19.6%/16.2% (low) and 53.6%/52.4% (very high). The paper's figures are **population averages over real risk-factor distributions**, not a single profile, so agreement to within a few points in the right order is the expected outcome, and it confirms no coefficient is mis-signed.

---

## 2. Inputs (proposed schema)

Bounds come from the official Excel's own data validation and VBA (sheet `calculator`, `dataValidations` + `Worksheet_Change`), relaxed from integer to float because every predictor enters continuously:

| Field | Type / domain | Excel constraint | Notes |
|---|---|---|---|
| `age` | float, **40–84** | whole, 40–84 | paper: "aged over 40"; the official calculator's ceiling is 84 |
| `sex` | `male`/`female` | dropdown | `normalize_sex` from `core/base.py` |
| `systolic_bp` | float, **100–200** | whole, 100–200 | mmHg |
| `bmi` | float, **15–65** | whole, 15–65 | kg/m² |
| `current_smoking` | bool | yes/no | "current vs **other**" — former smokers are 0 |
| `antihypertensive_medication` | bool | yes/no | **medication use**, not a hypertension diagnosis — see §9 |
| `egfr` | float, **30–150** | whole, 30–150 | mL/min/1.73 m², **CKD-EPI 2021** |
| `diabetes` | bool | yes/no | history of **T2DM** (self-report and/or biochemistry/treatment) |
| `age_at_diabetes_diagnosis` | float, **20 ≤ x ≤ age**, optional | VBA: 20 to current age | used only if `diabetes` |
| `hba1c` | float, **10–250**, optional | VBA: 10 to 250 | mmol/mol (IFCC); used only if `diabetes` |
| `region` | enum `low`/`moderate`/`high`/`very_high` | dropdown | same vocabulary and normaliser as `score2` |

**No cholesterol, no non-HDL, no aspirin, no statin, no atrial fibrillation, no family history, no albuminuria.** SCORE2-HF needs only eGFR, BMI and antihypertensive use beyond what SCORE2 already asks for. The `description` string must say so, because a caller that has just filled `score2` will try to pass `total_cholesterol`, and one that has filled `smart2_hf` will try to pass `atrial_fibrillation`.

The Excel additionally enforces: when `diabetes = "no"`, `B12`/`B13` must be blank or `"NA"`; when `diabetes = "yes"`, both are range-checked. Mirror the second rule; treat the first as "ignored with a warning" rather than an error, so a caller passing stray diabetes details for a non-diabetic is corrected rather than blocked.

---

## 3. Design decisions (recommendation in **bold**)

### 3.1 id, module, classes
**`score2_hf`** — `cardioriskmcp/calculators/score2_hf.py`, classes `Score2HfInput`, `Score2HfCalculator`, `Score2HfResult`. Sorts next to the other SCORE2 tools in `describe_all()`. `score_unit: "percentage"`.

### 3.2 What `score` means
**`score` = calibrated 10-year incident-HF risk, %.** It is the only horizon available at every eligible age, it is the horizon the model was primarily built for ("A 10-year time-frame for risk prediction was chosen to align with previous CVD risk estimation systems already in clinical use"), and it keeps `score`'s meaning constant across the SCORE2 family.

### 3.3 The 30-year estimate
**Always computed when `age ≤ 59`, returned as `risk_30y_pct`; `None` plus a warning above that.** The Excel prints `"NA"` for `age > 59` and its own label is "30-year HF risk estimate (available for individuals aged 40-59)". The paper's rationale: 30-year risk exists "for individuals aged 40–59 whose 10-year risk may appear low". No input field selects the horizon (§0.6).

### 3.4 T2DM-only predictors
**Optional; imputed at derivation-cohort medians when `diabetes=true` and they are absent, with a warning naming both imputed values.** Quantified in §0.5. Deliberately *not* the Excel's behaviour (blank output) and deliberately *not* zero contribution. When `diabetes=false`, both fields are ignored even if supplied, with a warning.

### 3.5 eGFR
**`ge=30, le=150`, and the field description must state CKD-EPI 2021 (race-free).** The Excel's own range is 30–150; the 2026 CKD Table 4 footnote says *"Scores not for use in patients with kidney failure"*, which reinforces the floor. Note the equation differs from the rest of the repo: `score2_diabetes` and `smart2_hf` are CKD-EPI **2009**; SCORE2-HF specifies **2021**. Values differ by a few mL/min at fixed creatinine, which moves the ln-transformed term slightly — document it, do not silently share an eGFR value across the two families without a note.

### 3.6 `risk_level`
**`"Not available"`** — the string `smart`, `smart2` and `prevent_cvd_base10y` already use. Neither the paper nor either guideline defines SCORE2-HF risk categories, and 2026 HF Table ILT1 (`tbl_ehag100-ILT1`) contains **no recommendation row about risk scores at all** (Sec 4.1.2 is prose: "the use of risk scores may be considered"). The paper repeatedly uses a **≥10% 10-year HF risk** descriptor (Figure 4: "6%, 8%, 25%, 38% were estimated to have ≥10% risk of incident HF"; Figure 5: "<10% 10-year HF risk"), but never attaches an action to it. Record that 10% reference in `docs/calculators.md` and in the `description`, and leave `risk_level` unset. If you want a band anyway, the defensible one is the binary `<10%` / `≥10%` labelled as *descriptive, not a guideline threshold* — flagged as a decision in §11.

### 3.7 Region enum
**Reuse the SCORE2 family's `low`/`moderate`/`high`/`very_high` with the existing `_normalize_region` shape** (accepts `very high`, `very-high`, `VERY_HIGH`), not `smart2_hf`'s `europe_*` names — SCORE2-HF is a SCORE2 model and its region definitions are literally SCORE2's (Supplementary Table 5). Keep the country lists in the field description, as the three existing SCORE2 calculators do.

### 3.8 Result shape (ADR-0002)
```python
class Score2HfResult(CalculatorResult):
    """Calibrated 30-year incident-HF risk, %, for ages 40–59 only;
    None (with a warning) at age ≥60."""
    risk_30y_pct: float | None
    """Which T2DM-only predictors were imputed, and at what value, e.g.
    {"hba1c": 51.0, "age_at_diabetes_diagnosis": 54.0}; empty dict in full mode."""
    imputed_fields: dict[str, float]
    """Non-blocking notes: imputed T2DM details, 30-year horizon unavailable
    above age 59, ignored T2DM details for a non-diabetic, CKD-eGFR floor,
    do-not-sum-with-SCORE2."""
    warnings: list[str] = []
```
`score` stays the 10-year percentage; base fields unchanged; `core/` untouched; extras flow through `registry.calculate()` automatically. Two extras, not more: no `linear_predictor` (no precedent in 27 calculators), no echo of `region`/`age` (no calculator echoes inputs), no `risk_10y_pct` (that is `score`). `imputed_fields` is the field that makes §3.4 auditable — a caller must be able to tell a measured HbA1c from an assumed one.

### 3.9 Module layout (ADR-0003: self-contained)
Everything in `score2_hf.py`: `_MODEL_COEFFICIENTS` (both sexes), `_BASELINE_SURVIVAL`, `_REGION_CALIBRATION` (10- and 30-year scale pairs), `_T2DM_IMPUTATION_DEFAULTS`, `_linear_predictor()`, `_calibrate()`, the region enum and normaliser. **No import of `score2.py`** even though the recalibration algebra and the country lists are identical — ADR-0003 forbids cross-calculator imports, and the coefficient sets are different models. Cite sources in comments (`Supplementary Methods Table 1`, `Supplementary Table 8`, `Appendix S1`, PMID 41810943) so one file can be audited against the supplement.

---

## 4. Edge cases

| Case | Behaviour |
|---|---|
| `age ≥ 60` | `risk_30y_pct = None` + warning "30-year risk is only estimated for ages 40–59" |
| `diabetes=true`, both T2DM fields absent | medians 54/51 (M) or 55/52 (F) + warning + `imputed_fields` |
| `diabetes=true`, only HbA1c present | age at diagnosis imputed at median; the other way round likewise; one warning naming exactly what was imputed |
| `diabetes=false` with T2DM fields supplied | fields ignored + warning (Excel blocks; we correct) |
| `age_at_diabetes_diagnosis > age` | `ValueError` — the Excel's VBA raises "Current age cannot be less than age at diagnosis." |
| `age_at_diabetes_diagnosis < 20`, `hba1c` outside 10–250, `egfr` outside 30–150, etc. | `ValueError` from field bounds (§2) |
| `age` outside 40–84 | `ValueError` (official calculator's range; the paper gives no upper bound but recalibration is by 5-year age groups and the appendix stops at 84) |
| extreme inputs (84 y, SBP 200, BMI 65, eGFR 30, smoker, T2DM dx at 20, HbA1c 250) | risk saturates at 99.99–100.00%; **region ordering can invert for the 30-year output** (high 98.05 < moderate 99.9998). No crash: `1 − uncalibrated` stays ≥ 4.4e−8 across the whole input box, so `ln(−ln(1−·))` never overflows. Add a warning when the 10-year score exceeds 95% that the input is outside the plausible clinical range |
| very low risk (40 y, BMI 15, eGFR 150) | uncalibrated 2.7e−4 → 10-year 0.12%; no numerical problem |
| prior CVD or prior HF | not expressible in the inputs; the exclusion belongs in `description` and docs (this is a **primary prevention** model — use `smart2_hf` for ASCVD patients) |
| T1DM, eGFR < 30, age < 40 | out of the model's population; blocked by bounds or stated in the description |

---

## 5. Expected values to pin (computed with §1; use as the test table)

E1 is the official Excel's own default patient and is **bit-exact** against its cached cells.

| # | Patient | LP | uncal. | 10-y low | 10-y mod | 10-y high | 10-y v.high | 30-y low | 30-y mod | 30-y high | 30-y v.high |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **E1** | 55 M, SBP 120, BMI 25, smoker, no T2DM, no antihyp, eGFR 90 | 0.100242 | 0.0127048 | **2.7134** | 3.8167 | 7.9221 | 14.3477 | **15.9042** | 20.8537 | 31.5552 | 46.7185 |
| **E2** | E1 but female | 0.298571 | 0.0102307 | 2.2844 | 2.8611 | 5.9025 | 10.9940 | 17.1246 | 21.5071 | 33.3731 | 50.1563 |
| **E3** | 58 F, SBP 150, BMI 32, smoker, T2DM (dx 45, HbA1c 69), antihyp, eGFR 60 | 2.734043 | 0.1108141 | 15.5890 | 20.6021 | 33.2726 | 51.1487 | 67.1906 | **79.5840** | **79.0631** | 88.1593 |
| **E4** | 45 M, SBP 118, BMI 26, no T2DM, no antihyp, eGFR 100 | −1.349275 | 0.0029962 | 0.7699 | 1.0974 | 2.8064 | 5.6277 | 6.1112 | 8.3741 | 19.2694 | 32.4051 |
| **E5** | 70 F, SBP 160, BMI 33, smoker, T2DM (dx 55, HbA1c 58), antihyp, eGFR 55 | 3.240900 | 0.1771431 | 22.6289 | 29.8921 | 45.1235 | 64.8498 | — | — | — | — |
| **E6** | 62 M, SBP 125, BMI 27, no T2DM, antihyp, eGFR 88 | 0.780743 | 0.0249349 | 4.8698 | 6.7905 | 12.7196 | 21.7885 | — | — | — | — |

E3 is the non-monotonicity witness (§1.3 point 3): moderate 79.58 > high 79.06 at 30 years.

Reduced-mode witnesses (§3.4), 10-year risks by region low → moderate → high → very high:

| Patient | Measured | Imputed at sex medians | Zero-contribution |
|---|---|---|---|
| E3 (T2DM dx at 45, HbA1c 69 — both far from the medians) | 15.59 / 20.60 / 33.27 / 51.15 | 11.43 / 15.05 / **25.52** / 41.06 | 9.92 / 13.02 / 22.54 / 36.93 |
| 55 M, SBP 140, BMI 29, antihyp, eGFR 72, T2DM details unknown (low region only) | — | **5.12** | 4.16 |

E3 is the worst case for reduced mode and should be tested as such: a poorly controlled, long-duration diabetic whose details are missing loses 7.8 pp of estimated 10-year risk. That is the argument for surfacing `imputed_fields` and a warning rather than treating reduced mode as equivalent.

Sanity witnesses from the paper's narrative (§1.5): 70-year-old reference profile, low region → 5.46% M / 4.22% F; very-high region → 23.61% M / 18.57% F; four-adverse profiles → 19.55%/16.17% (low) and 53.64%/52.43% (very high), against the paper's population averages of 8%/6%, 30%/26%, 24%/20% and 59%/59%.

---

## 6. Test plan — `tests/test_score2_hf.py`

- **`TestOfficialExcelParity`** (the golden test, ~4): E1 and E2 across all four regions and both horizons — 16 values asserted to 1e-9 against the cached cells in `values!D14:D17`, `D19:D22`, `J14:J17`, `J19:J22`, plus LP and uncalibrated risk. This one test pins every coefficient, both baseline survivals, all 16 scale pairs, the power-not-product rule, the fraction-not-percentage rule, and the "30-year reads the uncalibrated 10-year risk" rule.
- **`TestLinearPredictorTerms`** (~22): one test per coefficient — flip one binary or move one continuous predictor off its centring value and assert the LP delta equals `coefficient × transformed change`. Must cover: the BMI² **sign flip** between sexes; the eGFR ln-transform and its quadratic; all six age interactions; the two three-way-ish interactions (`csbp*hypdbin`, and the T2DM block's `cagediab`/`chba1c`/`cage*chba1c`); and that the T2DM-only terms contribute exactly 0 when `diabetes=false` even if the fields are supplied.
- **`TestCalibration`** (~8): region ordering monotone for 10-year across ages 40–84 at a reference profile; **30-year moderate > high for E3** (the non-monotonicity witness); 30-year ≥ 10-year for every region/sex/age 40–59 at non-saturating inputs; the ×100 placement; `0 < score < 100` everywhere.
- **`TestInputModel`** (~20): minimal valid input; each bound at and just outside; sex normalisation (`M`/`f`); region normalisation (`VERY HIGH`, `very-high`); `age_at_diabetes_diagnosis > age` error; unknown-field rejection; `diabetes=true` valid with no T2DM details (reduced mode must not error).
- **`TestReducedMode`** (~8): medians by sex (54/51 men, 55/52 women); `imputed_fields` populated exactly and only with what was imputed; partial imputation (HbA1c given, duration missing, and vice versa); warning text names the imputed value; T2DM details ignored when `diabetes=false` + warning; full mode leaves `imputed_fields` empty.
- **`TestHorizonAvailability`** (~5): `risk_30y_pct is None` and a warning at 60, 84; populated at 40, 59; boundary at exactly 59 vs 60.
- **`TestSaturation`** (~4): the §4 extreme profile returns finite values ≤ 100 with the implausible-input warning; no `math domain error` anywhere in the input box (parametrised sweep over the eight corners of the Excel's bounds × both sexes).
- **`TestCalculatorMetadata`** (5): name, `score_unit == "percentage"`, description mentions primary prevention / no prior CVD or HF / 10- and 30-year / T2DM details optional / CKD-EPI 2021, input-model identity, required-field set.
- **`TestResultContract`** (~6): base fields present, `score_type == "percentage"`, `risk_level == "Not available"`; `model_dump()` keys are exactly base + `risk_30y_pct` + `imputed_fields` + `warnings` (the guard against shape drift); the standing "do not sum with SCORE2" warning present on every result.
- **`tests/test_registry.py`**: add `"score2_hf"` to `EXPECTED_CALCULATOR_IDS`, bump `>= 27` → `>= 28`, add one end-to-end `registry.calculate("score2_hf", …)` asserting E1's 2.7134.

---

## 7. Documentation and repo bookkeeping

1. **`README.md`** — new row after `score2_diabetes`:
   `| \`score2_hf\` | CVD Prevention | 10-year & 30-year incident heart failure risk (≥40) | ESC HF 2026 §4.1.2; ESC/ERA CKD 2026 Table 4 | Referenced (no class assigned) |`
   counts 27 → 28 (badge line 9, headline lines 17 and 34, `pytest tests/ -v  # 931 tests` line 72 → new total).
2. **`docs/calculators.md`** — new `### SCORE2-HF` subsection under `## SCORE2 / SCORE2-OP / SCORE2-Diabetes`: quote 2026 HF Sec 4.1.2 verbatim; quote the 2026 CKD T4 row (≥40, any diabetes status, outcome "Incident HF") and **both** footnotes ("not for use in kidney failure", "risk of ASCVD and HF from separate equations should not be summed"); a **SCORE2 vs SCORE2-HF** table (endpoint; eGFR/BMI/antihypertensive added; cholesterol dropped; 10-year only vs 10+30; same regions); the "one model, two input modes" note with the imputation values and the §0.5 bias numbers; the 30-year non-monotonicity note; the ≥10% descriptive reference in place of invented tiers; the CKD-EPI 2021 vs 2009 difference from the other SCORE2 tools.
3. **`missing.md`** — mark **#3** implemented (add `score2_hf` to the baseline list, tick §5 step 4 to "SCORE2-HF ✅ / SMART2-HF ✅ / LIFE-HF / LIFE-Preserved"), and record that the coefficients came from the primary paper's supplement, not the guideline corpus — the pattern already noted for #4.
4. **Module docstring** — full citation (PMID 41810943, PMC13549722, doi), the Supplementary Methods Table 1 / Table S5 / Table S8 / Appendix S1 ids, the E1 patient as a doctest-style comment with its expected 2.7134 / 15.9042, and the note that `docs/SCORE2-HF_calculator.xlsm` is byte-identical to Appendix S1 (md5 `2667a503e50ce8cea51a2cae8aa30866`).
5. **Optional** — GitHub issue via `gh` per `docs/agents/issue-tracker.md` (`gh` is not authenticated here).
6. **Commit style** — `feat: Add SCORE2-HF incident heart failure risk calculator`.

---

## 8. Implementation sequence

| # | Step | Files | Est. |
|---|---|---|---|
| 1 | Coefficient, baseline-survival and 16 calibration constants transcribed; `_linear_predictor()` + `_calibrate()`; **run E1/E2 parity immediately** | `calculators/score2_hf.py` | 45 min |
| 2 | Input model: bounds, region enum, conditional T2DM validators, imputation defaults | same | 45 min |
| 3 | `Score2HfResult` + calculator class + warnings + 30-year availability | same | 30 min |
| 4 | Tests, `TestOfficialExcelParity` first (red before step 1 is done) | `tests/test_score2_hf.py` | 1.5 h |
| 5 | Registration + registry test | `calculators/__init__.py`, `tests/test_registry.py` | 10 min |
| 6 | README, `docs/calculators.md`, `missing.md` | 3 files | 40 min |
| 7 | Full suite green; re-verify E1 against the workbook cells | — | 15 min |

Total ≈ **4.5 h** — materially less than `smart2_hf` (≈5 h) because there is no lifetable, and because the parity anchor is bit-exact rather than approximate.

---

## 9. Risks and pitfalls

- **Power, not product.** `1 − 0.9885^exp(LP)`. The request's paste renders it ambiguously; the Excel cell is unambiguous.
- **The calibration input is a probability.** `ln(−ln(1 − uncalibrated))` takes the fraction; `×100` only at the end.
- **30-year risk is calibrated off the uncalibrated 10-year risk.** Do not invent a 30-year baseline survival or extrapolate one.
- **`antihypertensive_medication` is medication use, not hypertension.** The Excel's hidden sheet even mislabels row 8 "Hypertension status" while the visible form says "Taking anti-hypertensive medication". A chart note reading "hypertension — diet controlled" is `false`. The paper's Figure 3 definition of hypertension ("antihypertensive use or SBP ≥140") is a *grouping for the figure*, not a model input — do not derive the field from SBP.
- **Smoking is current vs other** — former and never-smokers are both 0.
- **BMI² flips sign by sex** (+0.0027 men, −0.0058 women); the eGFR quadratic is positive for both.
- **ln eGFR**, not eGFR: `clnegfr = (ln(egfr) − 4.5)/0.15`.
- **T2DM, not diabetes in general** — the model has no T1DM representation; say so in the description.
- **CKD-EPI 2021**, unlike `score2_diabetes`/`smart2_hf` (2009).
- **Region non-monotonicity at 30 years** (§1.3) — real; do not fix, and do not test against it.
- **Do not sum with SCORE2/SCORE2-OP/SCORE2-Diabetes.** The paper: *"simple summation of SCORE2 CVD and HF risk estimates to give total CVD risk is not advisable and may result in inflated estimates"*; the 2026 CKD Table 4 footnote says the same. Emit it as a standing warning, as `smart2_hf` does for `smart2`.
- **Choosing the wrong sibling.** `score2_hf` (no prior CVD, 10+30-year) vs `smart2_hf` (established ASCVD, 1–10-year + lifetime). Same endpoint, adjacent populations, and an LLM picking between them sees only the `description` strings.
- **Bookkeeping** — `EXPECTED_CALCULATOR_IDS`, `>= 28`, README badge and prose counts, test counts.

---

## 10. Explicitly out of scope

- **A second, coefficient-reduced SCORE2-HF.** No such model is published (§0.2); building one means inventing parameters. If the ESC CRC later publishes an abridged form, it becomes a new id then.
- **Country → region auto-selection as an input.** The region lists live in the `region` field description (as in the three existing SCORE2 calculators); a `country` field is a separate feature.
- **Treatment-benefit / ARR modelling** (SBP or BMI change → risk change). The recalibration machinery does not support counterfactual interventions; the paper offers no per-intervention coefficients.
- **A combined "total CVD risk" (SCORE2 + SCORE2-HF).** Explicitly warned against by both the paper and the 2026 CKD footnote.
- **SCORE2-OP-style older-persons variant.** None exists; SCORE2-HF covers ≥40 with the appendix ceiling at 84.
- **LIFE-HF, LIFE-Preserved, PREVENT-HF, MAGGIC, Seattle** (`missing.md` #5–#9) — separate models, separate plans.
- **Risk charts / graphical lookup output.**

---

## 11. Decisions — resolved

All four taken as recommended (2026-10-07).

1. **One calculator id: `score2_hf`.** No second id, no `score2_hf_lite`. The Excel is the full model (§0.1, bit-for-bit), no simplified SCORE2-HF is published (§0.2), and every existing second id in the repo is a separately published model (§0.3). The variability is handled inside the input contract: full mode plus reduced mode (§3.4), with `imputed_fields` and `warnings` making the difference auditable.
2. **T2DM-only predictors optional, imputed at derivation-cohort medians** — HbA1c 51 mmol/mol (men) / 52 (women), age at diagnosis 54 / 55 — with a warning naming each imputed value. Not the Excel's blank output, not zero contribution (§0.5: zero contribution understates by 0.6–1.3 pp because the model's HbA1c centring value is a non-diabetic level). `age_at_diabetes_diagnosis > age` remains a hard `ValueError`; T2DM fields supplied for a non-diabetic are ignored with a warning. _(Amended in §13.1: the `ValueError` applies only when `diabetes` is `True` — as written, decisions 2 and the §2 "corrected rather than blocked" rule contradicted each other.)_
3. **`risk_level = "Not available"`** — the string `smart`, `smart2` and `prevent_cvd_base10y` already use. No risk categories are defined in the paper or in either guideline, and 2026 HF Table ILT1 has no risk-score recommendation row. The paper's descriptive **≥10% 10-year HF risk** reference goes in `docs/calculators.md` and the `description` string, labelled as descriptive, not a threshold.
4. **Age bounds `ge=40, le=84`** — the official calculator's own validation range, enforced as a `ValueError` outside it. No older-persons variant, no warning band above 80.

Consequential details already fixed by these choices: `score` is the calibrated 10-year risk (§3.2); `risk_30y_pct` is `None` with a warning at age ≥60 (§3.3); the result subclass carries exactly `risk_30y_pct`, `imputed_fields` and `warnings` (§3.8); the region enum reuses the SCORE2 family's `low`/`moderate`/`high`/`very_high` with the existing normaliser and the Supplementary Table 5 country lists (including the Russian Federation the Excel omits) (§3.7); eGFR bounds 30–150 with CKD-EPI 2021 stated in the field description (§3.5); module self-contained per ADR-0003, no import of `score2.py` (§3.9).

---

## 12. What shipped beyond the plan

- **Unknown input fields are ignored, not rejected.** §6 listed "unknown-field rejection" as a test case. It isn't repo behaviour: `CalculatorInput` in `core/base.py` sets only `str_strip_whitespace=True`, so no calculator forbids extras, and adding `extra="forbid"` to one of 28 would be a new contract. The shipped test (`TestInputModel.test_unknown_fields_are_ignored_not_rejected`) pins the real behaviour — a caller that passes `total_cholesterol`/`hdl_cholesterol` after filling `score2` gets the same score, not an error — and documents why.
- **Bit-exact parity lives on the internal functions.** `score` is rounded to 2 dp, the convention in `score2`/`score2_op`/`score2_diabetes`. So `TestOfficialExcelParity` asserts the workbook's cached cells against `_linear_predictor`, `_uncalibrated_risk` and `_calibrated_risk` (16 region × sex × horizon values plus both LPs and both uncalibrated risks), and the end-to-end public test at `abs=0.005`. §6's "1e-9" was written against the public result, which cannot carry that precision. Tightened in §13.3 from `rel=1e-13` to `==` for 19 of the 20 golden values.
- **`imputed_fields` defaults to `{}`** on the result model rather than being a required field, so every result carries a dict and callers never branch on `None`.
- **Median imputation is clamped to the patient's age** (`min(median, age)`): a 41-year-old with type 2 diabetes cannot be assigned a diagnosis age of 54 or 55. Tested in `TestReducedMode.test_median_imputation_never_exceeds_patient_age`.
- **Saturation warning fires at ≥95%**, not only above it, and its text names the two observable consequences (30-year below 10-year, region ordering inversion) so a caller seeing them downstream knows why.
- **Six warnings, not five.** The §4 "T2DM details supplied for a non-diabetic" case needed its own note, distinct from the imputation note.
- **Coefficient isolation tests use an all-centred reference profile** — age 60, SBP 120, BMI 25, eGFR `exp(4.5)`, all binaries off — where the linear predictor is exactly 0. That makes every age interaction vanish at the reference and turns each coefficient test into a single subtraction. `test_every_coefficient_key_exists_for_both_sexes` pins the count at 19 keys (19 published rows).
- **Counts:** 27 → 28 calculators, 931 → 1073 tests (140 in `tests/test_score2_hf.py`, 2 end-to-end registry cases). README badge, headline counts and the `pytest` comment updated; `missing.md` row #3, its baseline list, §5 step 4 and the appendix fetch-target all marked consumed.

---

## 13. Post-implementation review — fixes applied

A two-axis code review (standards / spec) of the implementing commit. Four findings were fixed; two structural ones were filed as issues rather than folded into the feature.

1. **The §11.2 `ValueError` contradicted the §2 rule, and the code resolved it the wrong way.** §2 requires that "a caller passing stray diabetes details for a non-diabetic is corrected rather than blocked", but `validate_age_at_diagnosis_not_after_age` fired regardless of `diabetes`, so `diabetes=false, age=55, age_at_diabetes_diagnosis=70` raised. Since `_resolve_t2dm_predictors` drops both T2DM fields for a non-diabetic, an impossible value for them cannot affect the estimate at all. The validator is now gated on `self.diabetes`: the hard `ValueError` stands for actual diabetic patients (§11.2), and a non-diabetic's stray fields fall through to the existing "were ignored" warning. Pinned by `TestInputModel.test_age_at_diagnosis_after_age_allowed_for_non_diabetic` and `TestReducedMode.test_impossible_t2dm_details_do_not_block_a_non_diabetic` (same score as the clean patient, `imputed_fields == {}`). The field's own `ge=20`/`le=84` bounds still reject out-of-range values for every patient — those are the official calculator's input range, not cross-field logic.
2. **The §6 non-monotonicity witness was pinned only at the calibration layer.** `test_high_region_30_year_can_fall_below_moderate` hardcodes `uncalibrated = 0.1108140513` instead of deriving it, and the §5 row's E3 **moderate** 30-year value (**79.5840**) appeared in no test — so a regression in the T2DM block or the calibration could invert the published ordering unnoticed. `TestExpectedValues` now carries the E3/moderate row (20.6021 / 79.5840) and `test_e3_non_monotonicity_witness_end_to_end` asserts, through the public API, that the 10-year ordering holds (20.6021 < 33.2726) while the 30-year ordering inverts (79.5840 > 79.0631). The patient dict is a module-level `E3_PATIENT` so the profile is stated once.
3. **"Difference of exactly zero" was an overclaim in prose and an underclaim in tests.** Measured: 19 of the 20 golden values are bit-identical; only the male linear predictor differs, by 1 ULP (4e-17 absolute), because the workbook's cached cell holds one fewer significant digit than a double does. The parity assertions are tightened from `rel=1e-13` to `==` for those 19, with `abs=1e-16` and an explanatory comment on the male LP. The module docstring and `docs/calculators.md` now state the 19-of-20 fact instead of "exactly zero".
4. **`_schema_example()` was dead code.** Defined but referenced nowhere in `cardioriskmcp/` or `tests/`, and no doctest runner exists (`pyproject.toml` has no `[tool.pytest.ini_options]`), so its "for documentation and doctests" docstring was unbacked. Removed, along with the `Any` import it alone needed; the Appendix S1 default patient already lives in the tests as `EXCEL_PATIENT`, which is where those reference values are actually asserted.

**Filed, not fixed:** the fourth byte-identical copy of the Supplementary Table 5 country→region lists (with a fourth `RegionRisk`/`_normalize_region` and the recalibration rule) makes ADR-0003's stated justification for refusing a shared module stale — the ADR needs amending, and that is a decision, not a feature-commit edit. Separately, `_linear_predictor` takes ten loose keyword arguments mirroring `Score2HfInput`, where the closest sibling `smart2_hf._linear_predictors(p: Smart2HfInput)` passes the model.
