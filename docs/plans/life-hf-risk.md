# Implementation Plan — LIFE-HF (death and HF hospitalization or death in HFrEF)

**Status:** ✅ **Implemented** — `cardioriskmcp/calculators/life_hf.py` (1 500 lines, ~660 of them Table S12 data), `tests/test_life_hf.py` (84 tests), `scripts/parse_life_hf_supplement.py` (docx → tables + `tests/fixtures/life_hf_s12.json`), registered in `calculators/__init__.py` and `tests/test_registry.py` (29 → **30** calculators; suite 1 375 → **1 459**). All four §12 decisions were taken as recommended. One correction to this plan found during implementation, in §1.5a.
**Gap reference:** `missing.md` §1 item **#5**
**Primary source:** Burger PM, Savarese G, Tromp J, Adamson C, Jhund PS, Benson L, … Mosterd A; European Society of Cardiology's Cardiovascular Risk Collaboration. **Personalized lifetime prediction of survival and treatment benefit in patients with heart failure with reduced ejection fraction: The LIFE-HF model.** *Eur J Heart Fail* 2023;25(11):1962–1975 — doi 10.1002/ejhf.3028, **PMID 37691140**. Not in PMC; supplementary is local: `docs/ejhf3028-sup-0001-supinfo1.docx`.
**Normative parameter tables (all in that `.docx`):** **S12a/S12b/S12c** (age-specific 3-month baseline survivals, 3 model variants × 3 functions, ages 40.00–94.75), **S14** (the twelve linear predictors — 3 models × 2 outcomes × 2 cause-specific functions), **S13** (regional E/O ratios, already baked into S14), **S18** (SwedeHF real-world E/O ratios, already baked into S14), **S7** (suggested treatment HRs), **S6** (worked example lifetable), **Methods S3–S8** (baseline survival, shrinkage, geographic recalibration, lifetable arithmetic, treatment benefit, how to recalibrate to a new region).
**Guideline cross-reference:** 2026 ESC HF (`ehag100`) Sec 4.3 *Risk prediction in patients with established heart failure* (`sec_030_43_risk_prediction_in_patients_with_established_heart_failure`, chunk `chk_030_01_7dc0a3e4`): names LIFE-HF (HFrEF) and LIFE-Preserved (HFpEF), notes **LIFE-HF included patients with LVEF ≤40%**, warns the ESC scores "need to be validated for HFrEF patients in the upper range of LVEF (>40%–49%)", assigns **no recommendation class**.
**Third-party code:** `resplab/papercode` `LIFE-HF/Rcode_lifehf_val_guideit.R` @ `935dcbf` — validation code for the GUIDE-IT external validation (Turgeon RD, Hawkins NM, Sadatsafavi M, Lee DS. *ESC Heart Fail* 2026;13(1):xvag007 — PMID 41711716, PMC13108271). Header comment: "Adapted from code received from LIFE-HF investigators". **Analysis in §0.2 — it is a partial, partly wrong implementation; use it as a transcription cross-check only, never as a golden source.**
**Siblings:** `life_preserved` is the HFpEF twin (same lifetable machinery, 3-month intervals, competing risks, treatment HRs). `smart2_hf` / `score2_hf` are *primary*-prevention HF models. LIFE-HF is for **established HFrEF (Stage C/D, LVEF ≤40%)**.

---

## 0. Provenance

### 0.1 Where the parameters came from

The guideline corpus does **not** contain the parameters — Sec 4.3 names LIFE-HF in one sentence. Everything comes from the paper's Supplementary Material, which is in the repo as `docs/ejhf3028-sup-0001-supinfo1.docx`. Tables S12a/S12b/S12c are real Word tables (three side-by-side age blocks per row, 220 intervals each), parsed mechanically, not retyped.

**Independent cross-check (done, this session).** The three core-model baseline arrays in the resplab R file were diffed against the parsed docx columns:

| R array | docx column | intervals compared | mismatches | max abs diff |
|---|---|---|---|---|
| `base_cvdeath` | S12a **core** | 220 | **0** | 0.0 |
| `base_primep` | S12b **core** | 220 | **0** | 0.0 |
| `base_noncvdeath` | S12c **core** | 220 | **0** | 0.0 |

The same arrays vs the S12 "10 predictors" and "extended" columns mismatch on **all 220** rows, which independently proves the R code carries the core columns only. All three R coefficient vectors (`coef_cvdeath`, `coef_primep`, `coef_noncvdeath`) match Table S14's core model on every term, to better than 1e-8 relative (the R code carries ~15 significant digits where the paper prints 10; no term is missing, none extra).

So: **two independent transcriptions of a 660-number table agree bit-for-bit**, and the coefficients agree between the paper and code that came from different hands. That is the strongest evidence available that the parameter set below is right.

### 0.2 Which models the R code implements, and where it deviates

**Answer to the open question in the request: the R code implements the *core* model only — both outcome functions — and nothing else.** No 10-predictor model, no extended model, no sex- or MRA-stratified models (S16/S17). Concretely it contains exactly three parameter objects:

| R object | Table S14 block it corresponds to |
|---|---|
| `coef_cvdeath` + `base_cvdeath` | Core model; Overall survival; **CV death** function (A) |
| `coef_primep` + `base_primep` | Core model; HF hospitalization-free survival; **CV death or first HFH** function (A) |
| `coef_noncvdeath` + `base_noncvdeath` | Core model; the shared **non-CV mortality** function (B), with the two different recalibration constants for the two contexts |

Everything else in the file is validation plumbing (MICE imputation, `cuminc`, time-dependent AUROC, calibration curves, decision-curve analysis, ggplot) — not model definition.

**Three deviations from the published algorithm, all verified numerically against the paper's own worked examples (§1.7):**

1. **Sign error on the regional term in the composite function.** `calculate_comp_1y` builds `lp_primep` as `… − log(1.01) + log(E/O_region)`. The published algorithm (Table S14) and Methods S5/S8 both say the logarithms of E/O ratios are **subtracted**. `calculate_3` (the mortality function) subtracts correctly, so the file is internally inconsistent. Impact for a Western-European patient (E/O 1.12): 1-year composite risk 20.2% → **24.2%**, 5-year 68.8% → **76.0%**. Not cosmetic.
2. **Multiplicative interval survival in the mortality function.** `calculate_3` does `survo <- survo * surv1 * surv2`; the published method (Methods S6, and Table S6's printed columns) is **additive**: `p_t = 1 − a_t − b_t`. The composite function in the same file uses the additive form. Impact is small but real: patient B 1-year death risk 9.7% (additive, matches the printed lifetable) vs 9.6% (multiplicative); 5-year 41.6% vs 41.4%.
3. **Undocumented integer region codes.** The file never states the coding. Reading the E/O values back onto Table S14 core model, the only coding consistent with *both* functions is `0 = Western Europe, 1 = Central/Eastern Europe, 2 = North America, 3 = Latin America, 4 = Asia-Pacific`. Under that coding the E/O values match the paper exactly. (If one instead assumes the Table S13 row order — NA, LA, WE, CEE, AP — then NA and WE appear swapped in the composite function. The ambiguity is invisible in the mortality function because NA and WE share E/O 1.42 there.) **Do not copy the coding; key regions by name.**

**Interpretation choices the R code makes that we should not copy blindly.** Table S14 prints some recalibration terms as bare decimals (`− 0.086`, `− 0.010`, `− 0.166`) and others as explicit logarithms (`− ln(1.28)`, `− ln(0.56)`, `− ln(0.71)`). The R code re-reads the bare decimals as `log(1.09)` and `log(1.18)`. Both readings reproduce the published anchors (they differ by ≤5e-4 in the linear predictor, i.e. ≤0.01 pp in any printed risk). **Use the printed decimals verbatim** — they are what the paper publishes, and the `ln(1.09)`/`ln(1.18)` reconstruction is the validation authors' inference, not the source.

**What the R code gets right that is easy to get wrong:** the centring of every continuous term (`ef−30`, `sbp−130`, `ln(NT-proBNP)−ln(2500)`, `gfr−70`, `gfr²−4900`, `NT-proBNP²−2500²`), the NT-proBNP *linear + squared* form in the non-CV function versus the *log* form in the CV functions, the LVEF *linear + squared* form in the composite function versus *linear only* in the CV-death function, the 220-interval table indexed by quarter-age, and the Methods S7 treatment adjustment (`+ log(1/HR)` for background therapy the patient is **not** on — BB 0.76/0.77, ACEi/ARB/ARNI 0.84/0.74, matching Table S7 and the GUIDE-IT paper's text).

### 0.3 Which model variant to implement: **the core model, both outcomes**

The supplement publishes the same algorithm in **three** variants (§S14 has twelve LP blocks) and the confusion in the request is understandable. They are not alternatives to choose between:

| Variant | Predictors | Status in the paper | c-statistic (SwedeHF, combined outcomes) |
|---|---|---|---|
| **Core** | age + 9 (sex, NYHA III/IV, prior HFH, DM, extracardiac vascular disease, SBP, LVEF, NT-proBNP, eGFR) | **the final model.** Methods S2: "the a priori decision was made to select no more than ten predictors in the final model, as it was argued that a model including more than ten predictors would not be feasible for use in everyday practice". Every validation table (S13, S18), the worked lifetable (S6) and the exemplar figures are core-model | OS 0.73 / composite 0.66 |
| Ten strongest predictors | swaps eGFR for total bilirubin + uric acid | sensitivity analysis | OS 0.73 / composite 0.66 |
| Extended | 21 predictors (adds LBBB, heart rate, BMI, Na, K, Hb, bilirubin, uric acid) | sensitivity analysis; missing predictors were imputed from derivation medians in every validation cohort (S1 note) | OS 0.73 / composite 0.66 |

Discrimination is identical to two decimals across all three (Table S15), and only the core model has its regional and real-world recalibration published in full. The GUIDE-IT external validation used the core model. **Implement the core model; put the other two in §10 (out of scope) with a note on what would be needed.**

---

## 1. What the model actually is (verified, not assumed)

Two **cause-specific Cox functions with age as the time scale**, combined in a **3-month age lifetable** that runs from the patient's current age to **age 95**. Age is *not* a linear-predictor term; it enters only through the baseline survival table. There is no sex-specific model — `male` is a coefficient in a shared model.

Three functions, two lifetables:

- **Overall survival** = CV death function (A_OS) + non-CV mortality function (B, OS constants).
- **HF hospitalization-free survival** = composite function (A_HFH: CV death **or** first HFH) + the *same* non-CV Cox model with different recalibration constants (B, HFH constants).

The two lifetables share the patient's predictors but **not** the same non-CV linear predictor. That asymmetry is in the paper and must be in the code.

### 1.1 Linear predictors (Table S14, core model) — transcribed and verified

```
A_OS  (CV death)                     =  0.3123247621·male + 0.3459859652·NYHA III/IV
   + 0.1227645420·prior HFH + 0.2315905352·DM + 0.2517260476·extracardiac CVD
   − 0.01273914231·(LVEF−30) − 0.008542434249·(SBP−130)
   + 0.4896947058·(ln NT-proBNP − ln 2500)
   − 0.02527514821·(eGFR−70) + 0.0001647969484·(eGFR²−4900)
   − 0.086 − ln(region E/O) − ln(1.28) + ln(HR_therapy)

A_HFH (CV death or first HFH)        =  0.2681567185·male + 0.3033248538·NYHA III/IV
   + 0.2818758328·prior HFH + 0.3818029337·DM + 0.2634428328·extracardiac CVD
   + 0.02157247310·(LVEF−30) − 0.0006450784105·(LVEF²−900)
   − 0.007091541811·(SBP−130) + 0.4539493743·(ln NT-proBNP − ln 2500)
   − 0.02323315518·(eGFR−70) + 0.0001407886666·(eGFR²−4900)
   − 0.010 − ln(region E/O) + ln(HR_therapy)

B_OS  (non-CV mortality)             =  0.4370839199·male + 0.01772045687·NYHA III/IV
   + 0.1361649865·prior HFH + 0.2568244972·DM + 0.2610828965·extracardiac CVD
   − 0.003730526991·(LVEF−30) + 0.00009073923653·(SBP−130)
   + 0.0002166754707·(NT-proBNP−2500) − 0.00000001127338379·(NT-proBNP²−2500²)
   + 0.004111324465·(eGFR−70)
   − 0.086 − ln(0.56)

B_HFH (same Cox model, HFH context)  =  identical terms … − 0.166 − ln(0.71)
```

Note the **LVEF term changes sign** between A_OS (−0.0127, lower EF worse) and A_HFH (+0.0216 with a −0.000645 quadratic): in the composite function the hazard *rises* with LVEF over the published range, turning over at LVEF ≈ 16.7%. That is the published model's shape (the derivation cohorts were LVEF ≤40%), not a transcription error — but it means an LVEF of 39% predicts *less* composite risk than 25%. Flag it in the module docstring and in a warning above ~35%.

### 1.2 Regional recalibration (Table S13, already inside the LPs)

| Region | E/O CV death | E/O CV death or first HFH |
|---|---|---|
| North America | 1.42 (footnote: too few events; **use Western Europe's 1.42** — same number) | 1.03 |
| Latin America | 0.80 | 0.96 |
| Western Europe | 1.42 | 1.12 |
| Central/Eastern Europe | 0.92 | 0.98 |
| Asia-Pacific | 0.85 | 0.93 |

Subtracted as `− ln(E/O)`. **Region is a required input**, not an optional refinement: the published algorithms are already region-recalibrated and omitting the term is a different model. For North America the paper's advice (Table S14 footnote b) is to use Western Europe's factor for CV death; both are 1.42, so this is a documentation point, not a code branch.

### 1.3 Real-world recalibration (Table S18, SwedeHF; the bare constants)

Table S14 footnotes c/d: "Recalibration for real-world incidence of CV and non-CV mortality (based on E/O ratios from validation in SwedeHF, Table S18). **Add when making real-world (i.e. outside-of-trial) estimates in clinical practice.**" The SwedeHF 5-year E/O ratios are CV death 1.28, composite 1.01 ("recalibration … was not needed"), non-CV mortality 0.56 (overall-survival context) / 0.71 (HFH-free context); the bare `0.086` / `0.166` / `0.010` are additional constants printed in the algorithm.

crisk is a clinical calculator, so **the real-world terms are on by default** — and that is also the only configuration that reproduces the paper's published examples (§1.7). Offer `trial_context: bool = False` to drop them when someone wants the raw trial-population estimate; the sensitivity is material for mortality (patient B 1-year death risk 9.7% real-world vs 10.9% trial context) and negligible for the composite (20.2% vs 20.0%).

### 1.4 Treatment hazard ratios (Table S7) and the background-therapy assumption

Table S7 suggested HRs, cause-specific:

| Therapy | CV death | CV death or first HFH |
|---|---|---|
| ACE inhibitor / ARB | 0.84 | 0.74 |
| Beta-blocker | 0.76 | 0.77 |
| MRA | 0.72 | 0.67 |
| ARNI (vs enalapril, i.e. **switching**) | 0.80 | 0.80 |
| ARNI (putative placebo, **only if not already on ACEi/ARB**) | 0.67 | 0.59 |
| SGLT2 inhibitor | 0.86 | 0.74 |
| Digoxin | no effect | 0.85 |
| Ivabradine | no effect | 0.82 |
| Vericiguat | no effect | 0.90 |

Two rules from Methods S7 and Table S7's notes, both needed to reproduce the published figures:

- **The model's baseline assumes the patient is already on an ACEi/ARB and a beta-blocker** (derivation control arms received enalapril; 92.4% on a beta-blocker). If the patient is *not* on one, add `− ln(HR)` for it, which *raises* predicted risk. Verified effect for patient B: 1-year death 9.7% → 11.6% (no BB), → 10.9% (no ACEi), → 13.1% (neither); 1-year composite 20.2% → 24.8% / 25.6% / 31.4%.
- **HRs multiply** for combinations, and `+ ln(HR)` goes on the *cause-specific* function only — **never** on the non-CV mortality function ("It is assumed that therapies have no effect on non-CV mortality"). Do not add HRs for therapy the patient already takes.

The ARNI row is the trap: for a patient already on an ACEi, switching costs a factor of 0.80 (PARADIGM-HF vs enalapril); the 0.67/0.59 putative-placebo HRs apply only when no ACEi/ARB is on board. Getting this wrong for patient A changes the 5-year composite residual risk from the published 15.1% to 35.4%.

### 1.5 The lifetable (Methods S6, Table S6)

For each 3-month interval starting at age `a = age₀, age₀+0.25, … , 94.75`:

```
S₁(a) = base₁[a] ** exp(LP₁)          # CV death, or the composite
S₂(a) = base₂[a] ** exp(LP₂)          # non-CV mortality
interval event-free survival  p(a) = S₁(a) + S₂(a) − 1        # ADDITIVE, not S₁·S₂
interval incidence            i₁(a) = cum_eventfree_start · (1 − S₁(a))
                              i₂(a) = cum_eventfree_start · (1 − S₂(a))
cumulative event-free         cum ← cum · p(a)
```

The incidence split is the paper's "relative risk" weighting, which is algebraically `cum·(1−S₁)` because `(1−S₁)+(1−S₂) = 1 − p`. Guard `p(a) ≥ 0` (the additive form can go negative in the oldest intervals at high LP; saturate and flag).

**1.5a What the paper reports as "risk" is 1 − ∏p, not the cause-specific cumulative incidence** (found during implementation; the §5 table below was computed with the correct definition).

Table S6's "Cumulative risk of all-cause mortality (%)" column reconciles exactly with its "Cumulative overall survival probability" column (0.792 → 20.8%), and Figure S13's y-axis is labelled "Risk of HF hospitalization or **all-cause** mortality". So the headline risk is the complement of cumulative event-free survival. The cause-specific cumulative incidence `Σ cum_start·(1−S₁)` is a different, smaller number: for patient B at 2 years, **36.5% published** vs 32.4% incidence. The two cause-specific incidences sum to the headline number, which is why the paper describes the split as apportioning "any event" between the causes.

`score` therefore uses `1 − ∏p`, and the incidence split is exposed separately as `cv_death_or_hfh_incidence_pct` + `competing_non_cv_death_pct`.

Baseline tables cover interval start ages **40.00 → 94.75** (220 intervals), so the lifetable ends at **age 95** — confirmed by the x-axis of every published exemplar curve. Input ages below 40 have no baseline survival; ages above ~94 produce an empty table.

### 1.6 "Life expectancy" is the **median** event-free age, not the area under the curve

The published exemplar panels report e.g. "HF hospitalization-free life expectancy: On BB+ACEi: 75.0 years". Integrating the survival curve gives 75.99 for that patient; the **age at which cumulative event-free survival crosses 50%**, linearly interpolated between quarter-year points, gives **75.03**. `life_preserved.py` already uses the median-crossing convention (line ~1000); keep it, and name the field `*_median_event_free_age_years` or say so explicitly in the field description, because "life expectancy" in the paper does not mean mean survival.

### 1.7 Verification already performed (the parity anchors)

Reproduced this session, from the docx tables + Table S14 core model, with the real-world terms on and region = Western Europe:

| Anchor (published) | Published | Computed |
|---|---|---|
| Table S6 interval CV-death risk, ages 72.00–78.50 (19 printed rows) | 1.65 … 1.85 % | max deviation **0.005 pp** |
| Table S6 interval non-CV-death risk, same rows | 0.84 … 1.19 % | max deviation **0.005 pp** |
| Table S6 cumulative all-cause mortality, ages 72.25–93.25 (20 rows) | 2.5 … 98.0 % | max deviation **0.04 pp** |
| Fig S13 patient A (55 M, NYHA II, prior HFH, LVEF 40, SBP 120, NT-proBNP 1000, eGFR 80) composite 2y / 5y | 12.9 / 29.2 % | **12.9 / 29.2** |
| Fig S13 patient A on BB+ARNI+MRA+SGLT2i (residual 2y / 5y) | 6.3 / 15.1 % | **6.3 / 15.1** |
| Fig S13 patient A median HFH-free age, current → treated | 64.9 → 74.2 (+9.3) | **64.9 → 74.2 (+9.3)** |
| Fig S13 patient B (72 M, NYHA III, prior HFH, LVEF 30, SBP 120, NT-proBNP 3500, eGFR 60) composite 2y / 5y | 36.5 / 68.8 % | **36.5 / 68.8** |
| Fig S13 patient B residual on quadruple | 19.0 / 41.9 % | **19.0 / 42.0** |
| Fig S13 patient B median HFH-free age, current → treated | 75.0 → 78.3 (+3.3) | **75.0 → 78.3 (+3.2)** |
| Fig S13 patient C (80 F, NYHA III, prior HFH, DM, extracardiac CVD, LVEF 20, SBP 100, NT-proBNP 6000, eGFR 40) composite 2y / 5y | 76.8 / 97.8 % | **76.8 / 97.8** |
| Fig S13 patient C residual on quadruple | 47.7 / 82.0 % | **47.7 / 82.0** |
| Fig S13 patient C median HFH-free age, current → treated | 81.0 → 82.1 (+1.1) | **81.0 → 82.1 (+1.1)** |

These anchors are what pinned the four ambiguities: the region term is subtracted (flipping it costs 1.84 pp on the interval CV-death risk), both the bare constant and the `ln(1.28)`/`ln(0.56)`/`ln(0.71)` terms are required, the ARNI factor for a patient on an ACEi is 0.80, and life expectancy is the median.

The exemplar profiles are in the supplement as figure text (Figure S13 panels) and in the Table S6 caption; they are **not** in the main text, so they are easy to miss. Extract them into the test file verbatim.

---

## 2. Inputs

Required (10 predictors + region):

| Field | Type / unit | Notes |
|---|---|---|
| `age` | int, 40–94 | integer only in practice (baseline table is quarter-year indexed; accept `int`) |
| `sex` | male/female | `normalize_sex` from `core.base` |
| `nyha_class` | I/II/III/IV → binary III/IV | model uses NYHA III/IV vs I/II only |
| `prior_hf_hospitalization` | bool | "previously hospitalized for HF", ever |
| `diabetes_mellitus` | bool | |
| `extracardiac_vascular_disease` | bool | paper's definition: prior stroke or PAD |
| `lvef` | %, 5–40 | eligibility: **≤40%** (2026 HF Sec 4.3; derivation LVEF ≤40%/≤35%) |
| `systolic_blood_pressure` | mmHg, 60–250 | |
| `nt_probnp` | pg/mL, >0 | log-transformed in both CV functions, linear+squared in the non-CV one — the squared term turns over around NT-proBNP ≈ 9600 pg/mL in the non-CV function |
| `egfr` | mL/min/1.73 m², 5–150 | derivation used **MDRD**; GUIDE-IT used CKD-EPI-2021 and flagged the difference. Warn, don't block. |
| `region` | enum: `north_america`, `latin_america`, `western_europe`, `central_eastern_europe`, `asia_pacific` | required; see §1.2 |

Optional:

| Field | Default | Notes |
|---|---|---|
| `current_therapies` | `{ACEI_OR_ARB, BETA_BLOCKER}` | the model's assumed background (§1.4). Anything missing from this set raises predicted risk by `−ln(HR)`. |
| `proposed_therapies` | `None` | if given, a second lifetable is run and the delta reported |
| `horizons` | 1, 2, 5, 10 years + lifetime | truncated at age 95 |
| `trial_context` | `False` | §1.3 |

Eligibility validators, mirroring `life_preserved.py`: reject `lvef > 40` with a message pointing at `life_preserved` for LVEF ≥50 and at the guideline's caveat for 40–49%; reject `age < 40` (no baseline survival) and `age > 94`.

---

## 2.1 Result surface (resolved — flat fields, `score` stays a percentage)

The shared contract is unchanged: `CalculatorResult` requires `score: float`, `score_type: "percentage"`, `risk_level`, and `server.calculate()` just calls `model_dump()`. `life_preserved` and `smart2_hf` already carry extra non-percentage fields (`hf_hosp_free_life_expectancy_years`, `competing_non_cv_death_pct`), so LIFE-HF deviates only in having **two outcome families**, expressed as flat prefixed fields (the repo has no precedent for nested result models).

`score` = **risk** (cumulative incidence, competing-risk adjusted) of the primary outcome at the requested horizon, in percent — the same convention as every other calculator. Survival is the complement and is exposed explicitly because the paper draws survival curves.

```
score                                # composite risk at `years` (default 2), %
score_type = "percentage"           risk_level = "Not available"   # no published cut-offs
years = 2                            region = "western_europe"

# --- HF hospitalization-free survival (CV death or first HFH) ---
risk_1y_pct / risk_5y_pct / risk_10y_pct        # None when age + horizon > 95
lifetime_risk_pct                                # to age 95
survival_pct                                     # 100 - score, the paper's curve
competing_non_cv_death_pct                       # same horizon as score
hf_hosp_free_median_age_years                    # the paper's "life expectancy"

# --- overall survival (all-cause death) ---
death_risk_1y_pct / death_risk_2y_pct / death_risk_5y_pct / death_risk_10y_pct
death_lifetime_risk_pct
overall_survival_pct                             # 100 - death_risk at `years`
all_cause_median_survival_age_years

# --- treatment ---
raas_therapy / beta_blocker / add_on_therapies   # echo of the regimen used
current_treatment_hazard_ratio                   # 1.0 == model's assumed background
proposed_treatment_hazard_ratio | None
proposed_risk_2y_pct | None                      # and proposed_* for the other horizons
absolute_risk_reduction_pct | None
gained_event_free_years | None                   # delta of the median event-free ages

warnings: list[str]
```

Worked example — patient B (72 M, NYHA III, prior HFH, LVEF 30, SBP 120, NT-proBNP 3500, eGFR 60, Western Europe, on ACEi + BB), real-world calibration:

```
score = 36.5            survival_pct = 63.5        risk_1y/5y/10y = 20.2 / 68.8 / 91.7
lifetime_risk_pct = 99.9                          hf_hosp_free_median_age_years = 75.0
death_risk_1y/2y/5y/10y = 9.7 / 18.7 / 41.6 / 69.6  all_cause_median_survival_age_years = 78.3

with proposed = ARNI switch + MRA + SGLT2i:
proposed_treatment_hazard_ratio = 0.3966          proposed_risk_2y_pct = 19.0
absolute_risk_reduction_pct = 17.5                gained_event_free_years = 3.3
```

Those six numbers are exactly the Figure S13 panel for patient B (36.5 / 19.0 / ARR 17.5 / 75.0 → 78.3 / +3.3), so the output surface is pinned by a published anchor end to end.

## 3. Design decisions (recommendation in **bold**)

1. **One calculator, two outcomes, or two calculators?** → **RESOLVED: one calculator named `life_hf`**, returning both lifetables as flat prefixed fields (§2.1). The two lifetables share every input and the paper always presents them as a pair; splitting them would force callers to supply the same 11 predictors twice and would hide that the non-CV function differs between the two contexts (§1).
2. **Model variant** → **core only** (§0.3).
3. **Region** → **required enum**, keyed by name, never by integer code (§0.2 point 3).
4. **Real-world recalibration** → **on by default**, `trial_context` opt-out (§1.3).
5. **Therapy modelling** → **RESOLVED: model the RAAS regimen as a three-state enum, not a set**, because "ARNI" and "ACEi/ARB" are mutually exclusive and a set invites the double-counting trap in §1.4.

   ```
   raas_therapy:  NONE | ACEI_OR_ARB | ARNI      default ACEI_OR_ARB  (= the model's baseline)
   beta_blocker:  bool                           default True         (= the model's baseline)
   add_on_therapies: {MRA, SGLT2I, DIGOXIN, IVABRADINE, VERICIGUAT}   default {}
   ```

   The factor is always taken **relative to the model's assumed background (ACEi/ARB + beta-blocker)**:

   | State | `ln(HR)` added to the cause-specific LP |
   |---|---|
   | `raas_therapy = ACEI_OR_ARB` | 0 (this *is* the model baseline) |
   | `raas_therapy = ARNI` | `ln(0.80)` — PARADIGM-HF vs enalapril, for both outcomes |
   | `raas_therapy = NONE` | `−ln(0.84)` CV death, `−ln(0.74)` composite |
   | `beta_blocker = False` | `−ln(0.76)` CV death, `−ln(0.77)` composite |
   | each add-on present | `+ln(HR)` from Table S7 |

   The putative-placebo ARNI HRs (0.67 / 0.59) are **not** a separate option: "ARNI instead of nothing" is `ln(0.59/0.74) = −0.226` for the composite, which is the same factor as the switch HR 0.80 to within rounding. Encoding them as a selectable HR is how a future reader double-counts the ACEi effect.

   `proposed_*` mirrors the same three fields; the calculator runs the second lifetable and reports ARR and gained median event-free years, which is exactly what Figure S13 shows.
6. **Lifetable arithmetic** → additive interval survival, quarter-year steps to age 95, median-crossing life expectancy (§1.5, §1.6). Reuse the *shape* of `life_preserved._run_lifetable` but **not** its code (ADR-0003, self-contained modules).
7. **Baseline tables** → module-level `dict[float, float]` per function, three tables × 220 entries, parsed from the docx into the source file (same as `life_preserved`'s ~800 lines of table data). Keep the parse script under `docs/` or `scripts/` so the transcription is reproducible.
8. **Winsorization** → **do not** winsorize. The paper truncated predictors at the derivation cohort's 1st/99th percentiles but never publishes them, so we cannot reproduce it; use permissive bounds plus a warning outside the plausible clinical range, exactly as `life_preserved` does.
9. **Output rounding** → 1 dp for risks (the paper prints 1 dp in figures, 2 dp in the lifetable), 1 dp for median event-free years.
10. **Risk strata** → **none.** The paper publishes no risk categories and the 2026 guideline assigns no class; do not invent thresholds. `score_unit` = percentage; `_get_risk_level` returns `None`/unclassified, unlike `score2_hf`.

---

## 4. Edge cases

- `age ≥ 95` → empty lifetable; reject at validation (`age > 94`).
- Very high LP (e.g. age 94, NYHA IV, NT-proBNP 20 000) → additive `p(a)` can go negative; clamp to 0, saturate cumulative survival at 0, set a `lifetable_saturated` warning.
- `nt_probnp` extremely large → the non-CV squared term (`−1.127e-8·(NT-proBNP²−2500²)`) drives the non-CV LP strongly negative; the model's own truncation would have capped this. Warn above ~10 000 pg/mL.
- `lvef` above ~35% → composite hazard *decreases* with LVEF (§1.1); warn that the guideline flags LVEF >40–49% as unvalidated and that the model's LVEF shape is non-monotone.
- `region = north_america` → note the paper's advice to use Western Europe's CV-death E/O (numerically identical, 1.42) and that GUIDE-IT found systematic **underprediction** in North America (O/E 1.28 death, 1.40 composite) — worth a standing warning on the North-American path.
- `proposed_therapies` containing ARNI while `current_therapies` contains neither ACEi nor ARB → use the putative-placebo HR (0.67 / 0.59), not 0.80.
- `proposed_therapies` ⊆ `current_therapies` → no change; return identical numbers rather than an error.
- Fractional ages (e.g. 64.5) → floor to the interval start; document it.

---

## 5. Expected values to pin (test table; all computed with the §1 algorithm)

Patient B (72 M, NYHA III, prior HFH, no DM, no extracardiac CVD, LVEF 30, SBP 120, NT-proBNP 3500, eGFR 60, Western Europe, on BB+ACEi):

| Output | Value |
|---|---|
| death 1y / 2y / 5y / 10y | 9.7 / 18.7 / 41.6 / 69.6 % |
| composite 1y / 2y / 5y / 10y | 20.2 / 36.5 / 68.8 / 91.7 % |
| median all-cause survival age | 78.3 y |
| median HFH-free age | 75.0 y |
| on BB+ARNI+MRA+SGLT2i: composite 1y/2y/5y/10y | 9.9 / 19.0 / 42.0 / 69.3 % |
| on BB+ARNI+MRA+SGLT2i: death 1y/2y/5y/10y | 5.9 / 11.6 / 27.8 / 52.3 % |
| on BB+ARNI+MRA+SGLT2i: median HFH-free age | 78.3 y (benefit +3.2/3.3 y) |
| Table S6 first rows: CV-death interval risk at 72.00 / 72.25 / 72.50 | 1.65 / 1.66 / 1.67 % |
| Table S6 cumulative all-cause mortality at 74.25 / 78.50 / 93.25 | 20.8 / 51.1 / 98.0 % |

Patient A (55 M, NYHA II, prior HFH, LVEF 40, SBP 120, NT-proBNP 1000, eGFR 80, WE): composite 2y/5y 12.9 / 29.2 %; residual on quadruple 6.3 / 15.1 %; median HFH-free 64.9 → 74.2 y.
Patient C (80 F, NYHA III, prior HFH, DM, extracardiac CVD, LVEF 20, SBP 100, NT-proBNP 6000, eGFR 40, WE): composite 2y/5y 76.8 / 97.8 %; residual 47.7 / 82.0 %; median HFH-free 81.0 → 82.1 y.

Background-therapy sensitivity (patient B, 1y/5y composite): on BB+ACEi 20.2/68.8; no BB 24.8/77.1; no ACEi 25.6/78.3; neither 31.4/85.7.
Trial-context sensitivity (patient B): real-world vs `trial_context=True` — death 1y/2y/5y/10y 9.7/18.7/41.6/69.6 vs 10.9/20.8/45.3/73.0; composite 20.2/36.5/68.8/91.7 vs 20.0/36.2/68.4/91.4; median all-cause survival age 78.3 vs 77.7; median HFH-free age 75.0 vs 75.1. Patient C (80 F) is the extreme: 1-year death 24.4% real-world vs 28.0% trial context.
Region sensitivity (patient B, 1y/5y composite): WE 20.2/68.8; NA 21.6/71.5; CEE 22.4/73.1; LA 22.8/73.8; AP 23.4/74.8. (1y/5y death: WE and NA 9.7/41.6; CEE 13.0/51.8; LA 14.3/55.6; AP 13.7/53.9.)
Regression guards (must **fail**): region term added instead of subtracted → 24.2/76.0; WE E/O swapped with NA's 1.03 → 21.6/71.5; multiplicative lifetable → 1-year death 9.6% instead of 9.7%.

---

## 6. Test plan — `tests/test_life_hf.py`

1. `TestPublishedLifetable` — Table S6 for patient B: every printed interval row (CV-death risk, non-CV risk, interval overall survival probability, cumulative all-cause mortality, cumulative overall survival) to ≤0.05 pp, plus the additive-recursion self-consistency check.
2. `TestFigureS13Exemplars` — patients A, B, C: current and on-quadruple composite 2-/5-year risks, residual risks, ARRs, and median HFH-free ages with the published lifetime benefit.
3. `TestTableS14Coefficients` — every HR recoverable from the coefficients (e.g. Table S11/S14 consistency), and a test that the three baseline tables have exactly 220 entries at ages 40.00…94.75 and match the docx-parsed values (a checked-in fixture, so a future edit to the table is caught).
4. `TestTreatmentRules` — background non-use adjustments; ARNI switching (0.80) vs ARNI de novo (0.67/0.59); HRs multiply; no HR applied to the non-CV function; digoxin/ivabradine/vericiguat have no CV-death effect.
5. `TestRegionAndCalibrationModes` — five regions; `trial_context=True` sensitivity; North-American warning present.
6. `TestInputValidation` — LVEF >40 rejected with the LIFE-Preserved pointer; age <40 / >94 rejected; NYHA normalization; therapy aliases.
7. `TestRegistry` — add `life_hf` to `tests/test_registry.py` (29 → 30 calculators).

---

## 7. Documentation and repo bookkeeping

- `missing.md` §1 item #5 → mark implemented, same style as the SCORE2-HF row.
- `docs/calculators.md` → new entry (source, PMID, tables used, inputs, outputs, caveats).
- `README.md` calculator list → add LIFE-HF.
- Module docstring: full provenance, the guideline quote, the six "easy to get wrong" points (§1.1 sign flip on LVEF, §1.2 region mandatory, §1.3 real-world constants, §1.4 ARNI rule, §1.5 additive lifetable, §1.6 median not mean), and the §0.2 note that the resplab R code is not a reference implementation.

---

## 8. Implementation sequence

1. Parse S12a/S12b/S12c from the docx into a checked-in fixture + generate the three module-level tables (script kept in the repo).
2. Write `life_hf.py`: constants → LPs → lifetable → inputs/results → calculator class.
3. Pin §5 anchors as tests, one anchor at a time (lifetable first, then exemplars, then treatment).
4. Wire into `calculators/__init__.py`, `tests/test_registry.py`.
5. Docs + `missing.md`.

---

## 9. Risks and pitfalls

- **Copying the resplab R code** reintroduces the region-sign bug and the multiplicative lifetable. §0.2 exists to prevent this.
- **Confusing the three variants' baseline tables.** S12a/b/c each have three columns; only the *core* column belongs with the core coefficients. A column mix-up is invisible in a single prediction but shifts every risk.
- **Two different non-CV linear predictors** (B_OS vs B_HFH) — using one for both lifetables silently breaks the HFH-free numbers.
- **The `0.086`/`0.166`/`0.010` constants are not optional rounding noise**; dropping the `0.086` costs 0.17 pp on patient B's printed interval CV-death risk and more at other risk levels.
- **Model age**: derived in 2023 trials (PARADIGM-HF/ATMOSPHERE), before universal quadruple therapy; the 2026 guideline itself flags that the ESC scores need validation across the LVEF spectrum. GUIDE-IT (2026) found the core model **underpredicts** 1-year risk in a contemporary North American cohort (O/E 1.28 death, 1.40 composite, composite IPA −0.200 — worse than the null model). Put that in the warnings, especially for the composite outcome.

## 10. Explicitly out of scope

- The ten-strongest-predictor and extended variants (need bilirubin, uric acid, LBBB, heart rate, BMI, Na, K, Hb; discrimination identical; their regional/real-world recalibration constants are printed in S14 but their S12 columns are separate tables — a follow-up at most).
- The sex- and MRA-stratified models (S16/S17) — the paper shows they do not change clinical predictions materially.
- User-supplied regional recalibration (Methods S8 strategy 1 and 2: the intercept/slope rescaling). Worth a follow-up issue; it needs per-country incidence data we do not have.
- Device therapy (ICD/CRT) and heart-transplant modelling; Table S7 has no HRs for them.
- Interactive "treatment benefit" UI concerns — we only return numbers.

## 11. Decisions — resolved by this analysis

1. **Which model does the R code implement?** The core model only, both outcome functions, plus the shared non-CV function; everything else in the file is validation plumbing.
2. **Which model should crisk implement?** The core model, both outcomes, real-world recalibration on, region required.
3. **Can the R code be used as a reference?** As a transcription cross-check, yes (bit-for-bit on 660 baseline values and all 31 coefficients). As an implementation reference, no — it has a region-sign error, a lifetable-form inconsistency, and undocumented integer region codes.
4. **Are the published constants ambiguous?** Resolved empirically against Table S6 and Figure S13: use the printed decimals, subtract the region terms, keep both the bare constant and the `ln(E/O)` real-world terms, and treat "life expectancy" as the median event-free age.

## 12. Decisions — resolved by the owner

1. **Module name: `life_hf`** (matches `life_preserved`).
2. **Both lifetables in one calculator**, flat prefixed result fields, `score` = composite risk at the requested horizon (§2.1). Survival percentages are exposed explicitly (`survival_pct`, `overall_survival_pct`) because the paper presents survival curves; risk stays the headline for contract consistency.
3. **Background therapy defaults to the model's assumption** (ACEi/ARB + beta-blocker) rather than being required, so a bare call reproduces the paper's published examples; the regimen actually used is echoed in the result and every non-default state adds a warning naming the adjustment applied.
4. **`trial_context` switch kept**, default `False` (real-world). See §1.3 for what it toggles and §5 for its measured effect.

## 13. What shipped beyond the plan

- **§1.5a** — the headline risk definition. The plan's §5 numbers were generated with the correct definition, so the golden table needed no change, but the distinction was only pinned during implementation and is now tested directly (`TestPublishedLifetable.test_cumulative_mortality_column_is_one_minus_survival`).
- **`cv_death_or_hfh_incidence_pct`** — an extra field the plan did not list, added so the competing-risk split of `score` is visible rather than implied.
- **`scripts/parse_life_hf_supplement.py` + `tests/fixtures/life_hf_s12.json`** — the transcription is reproducible and the 660 numbers are guarded by a fixture, so an accidental edit to one table value fails loudly rather than silently shifting every prediction.
