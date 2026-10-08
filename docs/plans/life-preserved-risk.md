# Implementation Plan — LIFE-Preserved (HF hospitalization or CV death in HFpEF)

**Status:** Implemented — `cardioriskmcp/calculators/life_preserved.py` (1 219 lines, ~800 of them Table S7 data), `tests/test_life_preserved.py` (300 tests), registered in `calculators/__init__.py` and `tests/test_registry.py` (2 more). Suite: 1 073 → **1 375** tests, 28 → **29** calculators. All ten recommendations in §11 were taken as proposed. See §12 for what shipped beyond this plan.
**Gap reference:** `missing.md` §1 item **#6**
**Primary source:** Reitsma TH, Savarese G, Kuźma Ł, Deo SV, Pennells L, Hageman SHJ, … Dorresteijn JAN; CVD-COVID-UK/COVID-IMPACT Consortium & the ESC Cardiovascular Risk Collaboration. **Risk prediction in patients with heart failure with preserved ejection fraction: the LIFE-Preserved model.** *Eur Heart J* 2026;47(34):4773–4788 — doi 10.1093/eurheartj/ehag182, **PMID 41810940**, **PMC13549728**
**Normative parameter tables:** Supplementary Tables **S7a/S7b** (sex-specific 3-month baseline survivals, ages 40–89.75), **S8** (the four linear predictors), **S5** (suggested treatment HRs) + the Supplementary **lifetable example** (Methods → "Lifetime prediction using lifetable method") + main-text **Figure 3** (two fully specified example patients with published 2-/10-year/lifetime risks)
**Guideline cross-references:** 2026 ESC HF (`ehag100`) Sec 4.3 *Risk prediction in patients with established heart failure* (`sec_030_43_…`, chunk `chk_030_01_7dc0a3e4`); 2026 ESC/ERA CKD (`ehag098`) Sec 4.2.1 — **Table T4** `tbl_ehag098-T4`
**Official reference app:** https://tessa-r.shinyapps.io/shiny/ (R/Shiny, server-side; returns an empty 202 shell to a scripted client, so no automated parity run is possible)
**Siblings:** `smart2_hf` (incident HF in established ASCVD) and `score2_hf` (incident HF in primary prevention) — both are *primary*-prevention HF models; LIFE-Preserved is for **established HFpEF** (Stage C/D). `life_hf` (`missing.md` #5, HFrEF) is the companion and is not yet implemented.

---

## 0. Provenance

### 0.1 Where the parameters came from

The guideline corpus **does not** contain the model's parameters — 2026 HF Sec 4.3 names LIFE-Preserved in one sentence and assigns no recommendation class. As with `score2_hf` and `smart2_hf` (`missing.md` #3 and #4), everything came from the primary paper's Supplementary Data, which **is** downloadable:

```
https://www.ebi.ac.uk/europepmc/webservices/rest/PMC13549728/supplementaryFiles
  → ehag182_supplementary_data.zip
  → REVISED2_Reitsma_LIFE-Preserved_Supplements.docx
```

Tables S7a/S7b are real Word tables in that `.docx` (not images), with comma decimal separators and three age-blocks side by side. They were parsed mechanically, not retyped. **Independent cross-check:** the third-party implementation at `MediPrisma/mediprisma-app` (`features/medical-calculator/calculators/heart-failure-prognosis.ts`, commit `ccfcf50`) carries the same 800 numbers as four flat arrays; all four match the parsed tables **bit-for-bit** (0 mismatches over 200 intervals × 2 sexes × 2 outcomes). Two independent transcriptions of a table the size of S7 agreeing exactly is the strongest available evidence that the transcription is right.

The linear predictors pasted in the request were diffed against Supplementary Table S8 and are faithful (every coefficient, every centring constant, both sexes, both outcomes).

### 0.2 What the third-party implementation gets right, and what it does not

`MediPrisma`'s `calculateLifePreserved` is a correct implementation of the paper: same centred terms, `ageVector` = the interval age for the diabetes interaction, first-year adjustment on the first four intervals, additive event-free survival, competing-risk-weighted interval incidence, interpolated median event-free age. It is useful as a second opinion and its bounds were consulted (§3.5). It is **not** used as a golden source, because it publishes no worked example — the paper's own lifetable and Figure 3 are stronger anchors and are what the tests pin.

Differences worth noting: it has no treatment-hazard support (Table S5), no 1-year horizon, reports a 2-year headline, takes haemoglobin in g/dL and converts it, and returns `null` (no result at all) when an interval's event-free survival is exhausted rather than saturating.

### 0.3 The model is *not* a variant of `smart2_hf`, despite the shared machinery

| | `score2_hf` | `smart2_hf` | **`life_preserved`** |
|---|---|---|---|
| Population | no CVD, no HF | ASCVD, no HF | **established HFpEF (LVEF ≥50%)** |
| Outcome | incident HF | incident HF + non-HF death | **HF hospitalization or CV death** + non-CV death |
| Interval | 1 year, ages 40–89 | 1 year, ages 40–89 | **3 months, ages 40–89.75 (200 intervals)** |
| Sex handling | two coefficient sets | main + male interactions | **two entirely separate models** (cause- *and* sex-specific Cox) |
| Age interaction | every predictor | every predictor | **diabetes only, and it is interval-varying** (§1.3) |
| Time-varying term | — | — | **first-year adjustment after a recent HF hospitalization** (§1.4) |
| Regional recalibration | 4 European regions | 3 (+very high) European regions | **none published for clinical use** (§3.8) |
| Treatment effect | — | deliberately excluded | **first-class: `+ ln(HR)` on the primary LP** (Table S5) |

---

## 1. What the model actually is (verified, not assumed)

Two **cause- and sex-specific Cox models** with **age as the time scale** — one for first HF hospitalization or CV death, one for the competing outcome non-CV death — combined in a **3-month age lifetable** up to age 90. The reported number is a competing-risk cumulative incidence.

### 1.1 Linear predictors (Supplementary Table S8)

Four LPs (2 sexes × 2 outcomes), all built from **centred** terms:

```
age − 40,  ln(NT-proBNP) − ln(1250),  BMI−25 / BMI²−25² / BMI³−25³,
heart rate − 80 / HR²−80²,  eGFR−65 / eGFR²−65²,  Hb−8 / Hb²−8²
```

plus binary terms (diabetes, current smoking, NYHA III/IV, COPD, prior HF hospitalization, ischaemic heart disease, atrial fibrillation), and each LP subtracts `ln(sex centering factor)`:

| Centering factor | HF hospitalization or CV death | Non-CV death |
|---|---|---|
| Women | 1.014965 | 1.266831 |
| Men | 1.002295 | 1.232154 |

There is **no** `male` term and no sex interaction: the sexes have separate coefficient sets, so `sex` selects a model rather than entering one. That is a real structural difference from `smart2_hf`.

### 1.2 Baseline 3-month interval survivals (Supplementary Tables S7a, S7b)

200 intervals per outcome per sex: interval start ages 40.00, 40.25, …, 89.75. Estimated for a reference patient (all binaries 0; age 40, NT-proBNP 1250 pg/mL, BMI 25, heart rate 80, eGFR 65, Hb 8 mmol/L — the same reference values for both sexes), then **smoothed**: LOESS for the primary outcome, exponential non-linear least squares for non-CV death.

Individual interval survival: `S_outcome(t) = S0_outcome(t) ** exp(LP_outcome)`.

Two features of the smoothed table that look wrong and are not:

- **Primary-outcome survival *rises* from age 40 to about age 80** (women: 0.991152 at 40 → 0.997689 at 81) before falling. SwedeHF's median age is 80, the young-age cells are thin, and LOESS over-smooths them. Do not "repair" the table.
- **Non-CV-death survival falls monotonically from 40** (women: 0.998331 → 0.940085), because that outcome was smoothed with a monotone exponential fit.

### 1.3 The diabetes × age interaction is interval-varying

`− 0.01744246329 × age_vector` (women) / `− 0.0211031719 × age_vector` (men) applies **only when diabetes is present**, and `age_vector` is "a sequence of ages (in rounded 3-month intervals) from the patient's current age up to 89.75 years" — i.e. the **age at the interval being evaluated**, not the baseline age. So the primary-outcome LP is *not* constant across the lifetable for a diabetic patient.

Two confirmations:
- Table 2 footnote a: the diabetes HR "shown for age 70 years" is 1.53 (women) / 1.39 (men). `exp(1.64364704252 − 0.01744246329×70) = 1.526`, `exp(1.8095133714 − 0.0211031719×70) = 1.394`. The multiplier is the **raw age**, not `age − 40`.
- Figure 3's 55-year-old man has diabetes. Interval-varying reproduces his published 10-year risk (41.83% untreated → 35.6% on SGLT2i); freezing the interaction at baseline age gives 44.85% → 38.2%, which does not match.

The non-CV-death model has **no** age interaction (Table 2's diabetes HR there, 1.35/1.26 with very narrow CIs, is exactly `exp(0.2999288430)`/`exp(0.22736100293)`).

### 1.4 The first-year adjustment is time-varying

For a patient hospitalized for HF **within the previous 6 months**, add a constant to **both** LPs for the **first four 3-month intervals** only:

| | HF hospitalization or CV death | Non-CV death |
|---|---|---|
| Women | +0.72502722807 (HR 2.06) | +0.2322771358 (HR 1.26) |
| Men | +0.6767350532 (HR 1.97) | +0.23080253030 (HR 1.26) |

It sits **on top of** the "prior HF hospitalization at any time" term, which applies to every interval (Table 2 footnote b). A recent hospitalization therefore implies the prior-hospitalization term too — which is why the input is a three-state enum, not two booleans (§2).

### 1.5 The lifetable (Supplementary Methods)

For each remaining 3-month interval `t` from the patient's age to 89.75:

```
S_H(t)   = S0a(t) ** exp(LP_H(t))        # H = HF hospitalization or CV death
S_N(t)   = S0b(t) ** exp(LP_N(t))        # N = non-CV death
S_int(t) = 1 − (1 − S_H(t)) − (1 − S_N(t))          # additive, as printed
cumEF    = Π S_int over previous intervals          # = 1 at the patient's own age
risk_H(t)= cumEF_before_t × (1 − S_H(t))
risk_N(t)= cumEF_before_t × (1 − S_N(t))
```

The paper describes the competing-risk split as "the probability of any event in each interval … split … based on the relative risk of each outcome in that interval". That is algebraically identical to the form above, because `(1−S_H)+(1−S_N) = 1 − S_int`. Same arithmetic as `smart2_hf._run_lifetable`, at a quarter-year step.

- **N-year risk** = cumulative `risk_H` over the first `4N` intervals.
- **Lifetime risk** = through the 89.75 interval (i.e. to age 90).
- **HF hospitalization-free life expectancy** = age at which `cumEF` drops below 50%, interpolated within the interval (the published example: 80.4 years).
- The published example table prints its cumulative columns **at the start of each interval**, so its "cumulative risk" on the patient's own age row is 0 — the same one-row offset as `smart2_hf`'s example.

### 1.6 Verification already performed (the parity anchors)

**Anchor 1 — the Supplementary worked lifetable** ("a 75-year-old woman with atrial fibrillation, BMI 30 kg/m², haemoglobin 7.8 mmol/L, eGFR 55, heart rate 75, NT-proBNP 2120; prior HF hospitalization but none in the past 6 months, no IHD/COPD/diabetes, non-smoker, NYHA II"):

| Quantity | Published | This algorithm |
|---|---|---|
| `exp(LP_H)` / `exp(LP_N)` at age 75 | (implied by printed survivals) | 10.7891 / 0.2673 |
| interval survivals, EF, cumEF, interval and cumulative risks (all 17 printed interval rows) | — | every printed value reproduced to ≤10⁻² pp (the paper prints 2 dp and is itself inconsistent at 5×10⁻³: at age 75 it prints 97.44 + 99.44 − 100 = 96.88 as 96.89) |
| 2-year risk | 18.2 % | **18.19 %** |
| lifetime risk | 66.2 % / 22.09 % | **66.20 % / 22.09 %** |
| cumulative event-free survival at 90 | 11.71 % | **11.71 %** |
| HF hospitalization-free life expectancy | 80.4 y | **80.36 y** |

**Anchor 2 — main-text Figure 3**, two patients with full profiles and stacked bars (residual risk + risk reduction) for 2-year, 10-year and lifetime risk, with an SGLT2 inhibitor at HR 0.81:

| Patient | Published (untreated = residual + reduction) | This algorithm |
|---|---|---|
| 75-y woman (NYHA III, BMI 26, HR 75, NT-proBNP 2120, eGFR 35, Hb 7.8, AF, prior HFH, no DM/COPD/IHD/smoking) | 2y 20.1+4.1=24.2 · 10y 56.2+6.8=63.0 · life 62.4+6.1=68.5 · +0.6 event-free y | 24.15 · 63.00 · 68.50 · ARR 4.07/6.82/6.12 · **+0.58 y** |
| 55-y man (NYHA II, BMI 35, HR 72, NT-proBNP 600, eGFR 70, Hb 8.1, DM, IHD, no AF/COPD/smoking/prior HFH) | 2y 10.1+2.2=12.3 · 10y 35.6+6.2=41.8 · life 53.8+7.1=60.9 · +1.7 event-free y | 12.35 · 41.83 · 60.91 · ARR 2.22/6.24/7.11 · **+1.71 y** |

**Anchor 3 — Table 2 hazard ratios.** Every coefficient set reproduces its published HR to the printed precision, including the transformed ones: NT-proBNP 4000 vs 800 → 1.471/1.498 (F/M; published 1.47/1.50), BMI 35 vs 25 → 1.140/1.240 (1.14/1.24), Hb 7 vs 8.5 → 1.096/1.133 (1.10/1.13), eGFR 35 vs 65 → 1.239/1.174 (1.24/1.17), heart rate 80 vs 60 → 1.060/1.142 (1.06/1.14), age per 10 years → 1.612/1.580 (1.61/1.58), and the diabetes HR at age 70 → 1.526/1.394 (1.53/1.39).

**Conclusion: the model is fully specified and independently reproducible.** Unlike the PAH tools, there are three machine-checkable published anchors.

---

## 2. Inputs (14 predictors + eligibility)

| Field | Type | Notes |
|---|---|---|
| `age` | int 40–89 | completed years; the model predicts to age 90, so 89 still has a 1-year risk |
| `sex` | `male`/`female` | selects one of two entirely separate models |
| `lvef` | float ≥50 | **eligibility guard** — the derivation required LVEF ≥50%; below 50 raises |
| `previously_reduced_lvef` | bool, default `false` | "improved HF" was excluded from derivation; `true` raises |
| `diabetes` | bool | carries an interval-varying age interaction on the primary outcome |
| `current_smoking` | bool | current vs never/former |
| `hf_hospitalization` | enum `never` / `prior` / `recent` | three states, because "recent" (≤6 months) implies "prior" and adds the first-year adjustment |
| `copd`, `atrial_fibrillation`, `ischemic_heart_disease` | bool | |
| `nyha_class` | enum `i`/`ii`/`iii`/`iv` | the model uses the III/IV vs I/II contrast; accepting all four classes avoids forcing the caller to pre-bin |
| `ntprobnp` | float pg/mL | enters as `ln(x) − ln(1250)` |
| `bmi` | float kg/m² | cubic, centred at 25 |
| `heart_rate` | float bpm | squared, centred at 80 |
| `hemoglobin_mmol_l` | float mmol/L | squared, centred at 8; **mmol/L, not g/dL** |
| `egfr` | float mL/min/1.73 m² | squared, centred at 65; CKD-EPI 2009 |
| `therapies` | list of enum, default `[]` | Table S5 HRs, multiplied, applied to the primary LP only |
| `years` | int 1–10, default **2** | horizon; `age + years ≤ 90` enforced |

**No predictor is optional or imputed.** NT-proBNP is missing in 45% of SwedeHF registrations, BMI in 36%, NYHA in 39% and smoking in 29% (Table S4), so a "reduced" mode is tempting — but the paper's imputations were *cohort-level MICE for model derivation and external validation*, never a rule for an individual user, and no reduced model is published. Requiring all 14 is the honest choice; the same reasoning that made `smart2_hf` impute only hsCRP (whose centring value is a plausible default) does not extend here, where the missing variables are the strongest predictors.

---

## 3. Design decisions (recommendation in **bold**)

**3.1 Module/id:** `life_preserved.py`, id `life_preserved`, classes `LifePreservedInput` / `LifePreservedResult` / `LifePreservedCalculator`. Matches `smart2_hf`/`score2_hf` naming; `missing.md` #6 calls it LIFE-Preserved.

**3.2 `hf_hospitalization` as a three-state enum, not two booleans.** Two booleans admit `prior=false, recent=true`, which is impossible. The enum makes the invalid state unrepresentable and mirrors Table 2's two rows. Aliases: `no`/`none`/`never`, `yes`/`prior`/`past`/`earlier`, `recent`/`within_6_months`/`<6mo`.

**3.3 `nyha_class` accepts I–IV.** The model only needs the III/IV contrast, but a caller reading a chart should not have to pre-bin. `nyha_high = nyha_class in ("iii", "iv")`.

**3.4 Haemoglobin in mmol/L, with a guard.** The model is published in mmol/L (centred at 8). `khorana` and `precise_dapt` in this repo use g/dL, so the field name carries the unit (`hemoglobin_mmol_l`) and the description gives the conversion (`mmol/L = g/dL × 0.6206`). Bounds 3–12 mmol/L; a value above 10 mmol/L triggers a "did you mean g/dL?" warning rather than a rejection, since 10–12 mmol/L is physiological but also exactly where a g/dL input would land.

**3.5 Continuous bounds.** The paper truncates continuous predictors at the 1st/99th percentiles but never publishes those percentiles, so they cannot be copied. Bounds chosen to be permissive inside the observed distributions (Table 1: NT-proBNP median 2120 [972–4343] F / 1755 [722–3700] M; Hb 7.8 [7.1–8.4] F; eGFR 55 [40–71] F / 46 [33–59] M; BMI 27 [23–32]; HR 72 [64–83]) and to keep the polynomial terms from exploding: NT-proBNP 20–35 000 pg/mL (assay linearity), BMI 15–60, heart rate 30–200, Hb 3–12 mmol/L, eGFR 15–150. **eGFR ≥15 is a hard floor** — 2026 CKD Table 4's footnote ("Scores not for use in patients with kidney failure") applies to LIFE-Preserved exactly as it does to `score2_hf`/`smart2_hf`, and a warning is added below 30.

**3.6 Horizon default 2 years, not 10.** `score2_hf` and `smart2_hf` default to 10 because their populations are 40–80. LIFE-Preserved's derivation cohort has a **median age of 80**, so a 10-year horizon is unavailable for most eligible patients (it requires age ≤80). Two years is the paper's own primary validation horizon (EMPEROR-Preserved and NHSE SDE were validated at 2 years) and is available at every eligible age. `years` still accepts 1–10, and `risk_10y_pct` is returned alongside whenever it exists, so one call gives the paper's 2-year/10-year/lifetime triple.

**3.7 Age ceiling 90, enforced as `age + years ≤ 90`.** Same validator style as `smart2_hf`, with a message pointing at `lifetime_risk_pct`.

**3.8 No regional recalibration.** Unlike `score2_hf`/`smart2_hf`, LIFE-Preserved publishes **no** region-specific recalibration factors for clinical use. Table S11's EO ratios are per-validation-cohort and per-horizon (EMPEROR 1.55 F / 1.31 M at 2 years; NHSE SDE 1.24/1.28 at 2 years; TOPCAT 1.03/0.95 at 4 years; HF-Particles 1.05/1.34 at 8 years; VA 1.03/1.97 at 10 years) and the Supplementary Methods describe recalibration as an analyst procedure ("the horizon must be determined in advance"), not a user option. Applying one would be a misuse of a validation statistic. Instead: a standing warning that predictions are SwedeHF (Sweden) baseline hazards with no local recalibration, naming the two cohorts where the model over-predicted.

**3.9 Treatment effects are first-class.** Table S5's four suggested HRs (SGLT2i 0.81, finerenone 0.84, semaglutide 0.69, tirzepatide 0.62) are exposed as an enum list; the product is added as `+ ln(HR)` to the **primary** LP only (Table S5: "Assumed no effect" on non-CV death). This is the paper's documented on-treatment mode (footnote b, Supplementary Methods "Individualized treatment benefit"), and it is what makes Figure 3's ARR and event-free-years outputs reproducible. Guardrails: a warning that the HRs are illustrative and trial-derived with extra eligibility criteria; a warning when semaglutide/tirzepatide are selected with BMI ≤27 (their trials required BMI >27); `treatment_hazard_ratio` in the result so the applied factor is auditable; and a warning telling the caller how to obtain the ARR (call again with `therapies: []`). A free-text custom HR is **out of scope** — it would let a caller invent a number with no provenance.

**3.10 Result shape (ADR-0002, additive only).** `score` (requested horizon, %), `score_type="percentage"`, `risk_level="Not available"`, plus:
- `risk_10y_pct: float | None` — `None` when `age + 10 > 90`
- `lifetime_risk_pct: float` — to age 90
- `competing_non_cv_death_pct: float` — same horizon as `score`
- `hf_hosp_free_life_expectancy_years: float` — 90.0 when censored
- `treatment_hazard_ratio: float | None`
- `warnings: list[str]`

**3.11 `risk_level` is `"Not available"`.** Neither the paper nor either guideline defines cut-offs; 2026 HF Sec 4.3 says only that such scores "may be helpful in identifying high-risk patients". Any tier would be invented (the `smart2_hf` plan §0.2 documents the same trap).

**3.12 Rounding:** percentages `round(x, 2)`, life expectancy `round(x, 1)` — as in `smart2_hf`.

**3.13 Self-contained module (ADR-0003).** The lifetable helper, centring constants and saturation logic are duplicated from `smart2_hf` on purpose; the interval length, table shape and time-varying terms differ, and no cross-calculator import is allowed.

---

## 4. Edge cases

1. **Diabetic patients**: the primary LP changes every interval, so `exp(LP)` must be recomputed per interval — a lifetable that hoists `exp(LP)` outside the loop (as `smart2_hf` does) would be wrong here.
2. **Recent HF hospitalization**: the first-year constants apply to the first four intervals only; horizons longer than 1 year mix adjusted and unadjusted intervals. `_linear_predictors` takes the flag as an argument — the *lifetable* decides when it applies, so the "recent" gating belongs to `_run_lifetable` and its tests compare whole lifetables, not single LPs.
3. **Age 89**: exactly four intervals remain, so lifetime risk == 1-year risk; life expectancy is censored → 90.0 + warning.
4. **Saturation**: for very high risk (e.g. an 85-year-old with recent HFH, NYHA IV, eGFR 25, NT-proBNP 8000) cumulative event-free survival falls to ~4×10⁻⁶ by age 90 but never to 0 within the validated input ranges. The clamp in `_run_lifetable` is therefore defensive; `test_clamp_guard_is_defensive_not_routine` pins that it does not fire for the most extreme legal patient, and the extreme cases are asserted to stay below 100%.
5. **`years` beyond the age ceiling** → `ValueError` naming the largest legal horizon (as `smart2_hf`).
6. **LVEF <50 or previously reduced LVEF** → `ValueError` pointing at the HFrEF companion (`life_hf`, `missing.md` #5, not yet implemented) and `maggic`-style alternatives.
7. **Haemoglobin unit confusion** → warning above 10 mmol/L.
8. **eGFR 15–29** → CKD caution warning; <15 rejected.

---

## 5. Expected values to pin (computed with the §1 algorithm; use as the test table)

| Patient | 1y | 2y | 5y | 10y | lifetime HFH/CV | lifetime non-CV | EF at 90 | LE |
|---|---|---|---|---|---|---|---|---|
| Suppl. example, 75-y woman | 9.72 | **18.19** | 37.70 | 56.80 | **66.20** | **22.09** | **11.71** | **80.4** |
| Suppl. example, 75-y woman (+SGLT2i 0.81) | 7.95 | 15.02 | 31.90 | 49.70 | 59.34 | — | — | 81.3 |
| Figure 3 woman, 75 y (untreated) | 13.28 | **24.15** | 46.31 | **63.00** | **68.50** | 27.81 | 3.69 | 78.62 |
| Figure 3 woman, 75 y (+SGLT2i 0.81) | 10.90 | **20.08** | 39.76 | **56.18** | **62.38** | — | — | **79.2** |
| Figure 3 man, 55 y (untreated) | 6.53 | **12.35** | 26.43 | **41.83** | **60.91** | 36.20 | 2.88 | 64.45 |
| Figure 3 man, 55 y (+SGLT2i 0.81) | 5.32 | **10.13** | 22.02 | **35.59** | **53.81** | — | — | **66.2** |
| 45-y woman, near-reference | 1.72 | 3.27 | 7.14 | 12.00 | 26.82 | 60.60 | 12.57 | 72.10 |
| 60-y man, recent HFH, diabetic | 36.19 | 48.16 | 68.63 | 79.97 | 83.48 | 16.52 | 0.01 | 61.70 |
| 85-y man, very high risk | 74.87 | 76.17 | 76.36 | n/a | 76.36 | 23.64 | 0.00 | 85.20 |
| 89-y woman, reference profile | 9.36 | n/a | n/a | n/a | 9.36 | 3.94 | 86.70 | censored → 90.0 |

(Values in %; "—" = not printed in the source. Bold = directly published in the paper. LE = HF hospitalization-free life expectancy; the Figure 3 gains are 79.2 − 78.6 = **+0.6 y** (woman) and 66.2 − 64.5 = **+1.7 y** (man), exactly as the figure states.)

---

## 6. Test plan — `tests/test_life_preserved.py`

| Class | Pins |
|---|---|
| `TestPublishedLifetable` | all 17 printed interval rows of the Supplementary example lifetable (`abs=1e-2` pp — the paper prints 2 dp and is itself inconsistent at 5e-3), plus 18.19 / 66.20 / 22.09 / 11.71 / 80.4 and the exp(LP) values backed out of the printed survivals |
| `TestFigure3Examples` | both example patients: untreated and on-SGLT2i 2-/10-year/lifetime risks, the three ARRs, and the +0.6 / +1.7 event-free-year gains |
| `TestBaselineSurvivalTables` | 200 intervals × 2 outcomes × 2 sexes: grid completeness (40.00…89.75 step 0.25), values in (0,1), spot-checked transcription (age 40, 75, 89.75 for all four series), and the documented non-monotonicity of S7a |
| `TestLinearPredictors` | reference patient → LP equals `−ln(centering)` exactly; every binary term and every centred continuous transform as a closed-form delta (`abs=1e-9`); Table 2 HR cross-checks (NT-proBNP/BMI/Hb/eGFR/HR/age comparisons, diabetes at age 70) |
| `TestTimeVaryingTerms` | first-year adjustment applies to exactly four intervals and only with `hf_hospitalization="recent"`; diabetes interaction uses the interval age (the discriminating case: 41.83 vs 44.85 at 10 years) |
| `TestHorizonsAndMonotonicity` | risk non-decreasing in horizon; lifetime ≥ any horizon; 1-year risk available at 89; `years` rejected past the age ceiling |
| `TestTreatmentHazardRatios` | Table S5 values, product for combinations, effect on the primary outcome only, `treatment_hazard_ratio` echo, BMI>27 warning |
| `TestInputModel` | sex/NYHA/hospitalization/therapy normalization and aliases; LVEF <50 rejected; previously reduced LVEF rejected; ranges for all continuous fields |
| `TestCalculatorMetadata` | `name`, `score_unit`, input model, description mentions HFpEF/endpoint, schema required fields |
| `TestSaturationAndWarnings` | clamped intervals, censored life expectancy at 89, eGFR<30, haemoglobin unit suspicion, standing no-recalibration and do-not-sum warnings |
| `TestResultContract` | frozen, base fields intact, exact extra-key set |

Plus `tests/test_registry.py`: id added to `EXPECTED_CALCULATOR_IDS`, one end-to-end success, one validation rejection, count bumped to 29.

---

## 7. Documentation and repo bookkeeping

- `docs/calculators.md` — new `## LIFE-Preserved` section (established-HF family; `life_hf` will sit beside it), with the guideline quotes, method, comparison table vs `smart2_hf`/`score2_hf`, caveats, verification.
- `README.md` — calculator count 28 → 29 (three places), test-count badge, one row in the "Available Risk Calculators" table (category *Heart Failure (established)*, "Referenced (no class assigned)").
- `missing.md` — mark #6 implemented with the provenance note; update the baseline list and §5 ordering.
- `docs/plans/life-preserved-risk.md` — this file.

## 8. Implementation sequence

1. Parse S7a/S7b from the `.docx` → `tables.py` scratch; diff against the third-party arrays (done, §0.1).
2. Scratch reference implementation + the three anchors (done, §1.6).
3. `cardioriskmcp/calculators/life_preserved.py`.
4. `tests/test_life_preserved.py`; register in `__init__.py` and `test_registry.py`.
5. Docs (§7); run the full suite; update counts.

## 9. Risks and pitfalls

- **Hoisting `exp(LP)` out of the interval loop** silently breaks diabetic patients (§4.1).
- **Treating `hf_hospitalization="recent"` as a replacement for `"prior"`** understates risk by ~10 points at 2 years (24.15 → 34.54 for the Figure 3 woman when the first-year term is added on top of the prior term).
- **Freezing the diabetes interaction at baseline age** overstates risk (§1.3).
- **Summing with `score2_hf`/`smart2_hf`/`smart2`** — forbidden by the 2026 CKD Table 4 footnote; standing warning.
- **Applying a Table S11 EO ratio** as if it were a regional factor (§3.8).
- **Reading S7a's young-age dip as a transcription error** (§1.2).
- **Haemoglobin unit mix-up** (§3.4).

## 10. Explicitly out of scope

- `life_hf` (HFrEF companion, `missing.md` #5).
- Custom/free-text treatment HRs; effects on non-CV death (Table S5 assumes none).
- Regional/EO recalibration (§3.8), reduced-predictor modes, HFA-IC-OS cardio-oncology variants.
- LVEF 40–49% ("HFpEF-impossible" range the 2026 HF guideline flags as unvalidated for both ESC scores).

## 11. Decisions — resolved

1. **Interval-age semantics for the diabetes interaction** — confirmed by Figure 3 (§1.3).
2. **Three-state `hf_hospitalization` enum** rather than two booleans (§2, §3.2).
3. **`lvef` required** as an eligibility guard, `previously_reduced_lvef` optional (§3.6 rationale).
4. **No imputation of missing predictors**, despite 45% NT-proBNP missingness in derivation (§2).
5. **No regional recalibration**, standing provenance warning instead (§3.8).
6. **Treatment HRs exposed as a Table S5 enum list**, product, primary outcome only (§3.9).
7. **Default horizon 2 years**, with `risk_10y_pct` returned alongside (§3.6).
8. **Saturation clamps defensively** and warns only when it actually fires; extreme legal inputs stay below 100% (§4.4).
9. **Haemoglobin in mmol/L** with a unit-suspicion warning (§3.4).
10. **`risk_level = "Not available"`** (§3.11).

## 12. What shipped beyond the plan

- `TestBaselineSurvivalTables` also asserts the *shape* of the smoothed tables (S7a non-monotone with a maximum near age 81; S7b strictly decreasing; the two series crossing exactly once near age 51.5), so a future "fix" of the transcription fails loudly.
- The Figure 3 anchors are encoded as data (`FIGURE3_WOMAN`, `FIGURE3_MAN`) and reused by the treatment tests, so the ARR assertions come from the same profiles the paper drew its bars from.
- **The publication's own lifetable is internally inconsistent at the 0.005 pp level.** At age 75 it prints interval survivals of 97.44% and 99.44% and an event-free survival of 96.89%, but 97.44 + 99.44 − 100 = 96.88; at age 77 it prints a non-CV survival of 99.36% where the table's own baseline gives 99.3545%. The row tolerance is therefore `abs=1e-2` pp, not the `2e-5` used for `smart2_hf`'s example (which prints 6 significant digits). This is a property of the source, and the test says so.
- **The event-free-survival clamp is defensive, not reachable.** Within the validated input ranges the most extreme legal patient still leaves cumulative event-free survival at ~2×10⁻⁷ at age 90, never below zero. `test_clamp_guard_is_defensive_not_routine` pins `clamped_intervals == 0` for that patient rather than testing the branch with a mock.
- **Documented, not warned: the polynomial terms turn over outside the observed range.** The paper truncates continuous predictors at unpublished 1st/99th percentiles, so the input bounds are permissive. Consequence, now in the module docstring and `docs/calculators.md`: the heart-rate hazard peaks near 107 b.p.m. (women) / 87 (men) and declines above it. A warning would fire for a large fraction of real patients (HR > 87 is common in HFpEF) for behaviour that is the model's own, so it is documented instead.
- `lvef` became a **required** field rather than the optional guard §3.6 originally contemplated. It is the definition of HFpEF, it is always available in established HF, and requiring it turns a silent misuse (applying an HFpEF model to HFrEF) into an error that names the right model.

## 13. Follow-ups this work suggests

- **LIFE-HF (`missing.md` #5)** is the direct companion: same Supplementary-Data provenance, HFrEF population, and almost certainly the same 3-month competing-risk lifetable. Implementing it next would let `docs/calculators.md` present the established-HF pair together and would let both calculators state the guideline's LVEF 40–49% caveat against each other.
- If a future paper publishes the 1st/99th percentile truncation values for LIFE-Preserved, the input bounds here should be replaced by truncation with a warning, which is what the model actually does internally.
