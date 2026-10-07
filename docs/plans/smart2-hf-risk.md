# Implementation Plan — SMART2-HF (incident heart failure in established ASCVD)

**Status:** Implemented — `cardioriskmcp/calculators/smart2_hf.py`, `tests/test_smart2_hf.py` (159 tests), registered in `calculators/__init__.py` and `tests/test_registry.py`. All eleven recommendations in §11 were taken as proposed; §3.9's result shape was **revised during review** (from 12 extras down to 3 + `warnings`) after auditing what the other 26 calculators return. See §12 for what shipped beyond the plan.
**Gap reference:** `missing.md` §1 item **#4** (⚠️ the row quoted in the request is **#3 SCORE2-HF**, a *different* model — see §0.1)
**Primary source:** Reitsma TH, Lim CE, Gynnild MN, Kaptoge S, … Hageman SHJ; UCC-SMART study group & the ESC Cardiovascular Risk Collaboration. **Prediction of incident heart failure in established atherosclerotic cardiovascular disease: the SMART2-HF model.** *Eur Heart J* 2026;47(34):4743–4757 — doi 10.1093/eurheartj/ehag153, **PMID 41810961**, **PMC13549727**
**Normative parameter tables:** Supplementary Tables **S7** (interval baseline survival), **S8** (linear predictors), **S10** (regional EO factors) + the Supplementary **lifetable example** (Methods → "Lifetime prediction using lifetable method")
**Guideline cross-references:** 2026 ESC HF (`ehag100`) Sec 4.1.2 `sec_024_412_risk_scores_for_individuals_without_heart_failure` / chunk `chk_024_01_5845df18`; 2026 ESC/ERA CKD (`ehag098`) Sec 4.2.1 — **Table T4** `tbl_ehag098-T4`
**Official reference app:** https://tessa-r.shinyapps.io/smart2-hfapp/ (R/Shiny, server-side; the page itself declares it "a place holder … not intended for clinical use")
**Sibling:** `smart2` (recurrent atherothrombotic risk in the same population) — `cardioriskmcp/calculators/smart2.py`

---

## 0. Provenance, and three things that are *not* what they look like

### 0.1 `missing.md` row #3 ≠ this calculator

The pinned row quoted in the request is **#3 SCORE2-HF**. The calculator described in the request (and implemented at medxy.ai) is **SMART2-HF**, which is `missing.md` **#4**:

| | SCORE2-HF (`missing.md` #3) | **SMART2-HF (#4 — this plan)** |
|---|---|---|
| Population | people **without** pre-existing ASCVD (primary prevention), age ≥40 | people **with** established ASCVD, **without** prior HF, age 40–80 |
| Horizon | 10- and 30-year | any-year (1/5/10), lifetime (to 90), HF-free life expectancy |
| Guideline mention | 2026 HF 4.1.2 + 2026 CKD T4 | 2026 HF 4.1.2 (`ehag100-B83`) + 2026 CKD T4 (`ehag098-T4`) |
| Coefficients available? | **No** — not in the corpus, not in the 2026 HF supplementary we hold | **Yes** — complete (Tables S7/S8/S10) |

So #4 is implementable now; #3 still needs its primary paper. Both stay open in `missing.md`; this plan closes **#4 only**.

### 0.2 medxy.ai has **no** JavaScript implementation — and its prose is partly wrong

I fetched `https://www.medxy.ai/calculators/smart2-hf-risk-score?locale=en` and all 23 JS chunks it loads. Findings:

- The coefficients appear **only inside the server-rendered "Explanations & references" text** (Next.js RSC payload, `data-latex="…"` attributes). No calculation code ships to the client; the app is a form only (inputs: age, sex, ysd, CAD/CeVD/PAD/AAA, AF, DM, smoking, SBP, BMI, hsCRP, eGFR, non-HDL, region Low/Moderate/High).
- The explanation's **equations match Table S8 exactly** (so the paste in the request is faithful).
- But three things in that page are **not from the publication and must not be copied**:
  1. `Risk_HF,10y = 100 × (1 − exp(−H₀,₁₀(age)·exp(LP_HF)))` with `H₀,₁₀(age) = exp(−3.737 + 0.084·(age−40))` — a single-outcome parametric baseline hazard. The publication uses **age-advancing 1-year interval baseline survivals (Table S7) plus a competing-risk lifetable**; there is no such closed-form 10-year hazard.
  2. Regional factors "1.00 / ≈0.88 / ≈1.05 / ≈1.35" — these are **not** Table S10's sex- and outcome-specific EO ratios (0.456–0.937) and are applied with the opposite logic.
  3. Risk tiers "<5% low / 5–10% moderate / 10–20% high / >20% very high" — **invented**; the paper defines no risk categories (its decision-curve analysis only shows net benefit for treatment thresholds of 15–30%).
- Verdict: use medxy only as a UI inventory of inputs; implement the paper.

### 0.3 The official Shiny app confirms inputs/outputs, not arithmetic

Inspected `tessa-r.shinyapps.io/smart2-hfapp/` (HTML + input widgets). Input ids and client-side bounds: `age` 40–90, `sex` 1/0, `isSmoking` 1/0, `history_af` 1/0, `diabetesDiagnosis` checkbox, `coronaryArteryDisease` / `cerebroVascularDisease` / `peripheralArteryDisease` / `aorticAneurysm` checkboxes, `yearsSinceFirstDiagnosis` 0–50, `bmi` (widget says `min=40 max=200` — an obvious upstream UI bug), `sbp` 90–200, `nonhdl`, `gfr`, `crp` 0.1–100, `region` ∈ {Low, Moderate, High}. Outputs: **10-year risk, lifetime risk, HF-free life expectancy** (plus a treatment-benefit tab the app says is "not yet incorporated"). No 1-year or 5-year output. The computation is server-side R; the websocket session initialises but does not yield values to a scripted client, so **automated parity against the app is not available**.

---

## 1. What the model actually is (verified, not assumed)

SMART2-HF is **two cause-specific Cox models** (incident HF, non-HF death) with **age as the time scale**, combined in a **1-year lifetable** so the reported HF risk is a competing-risk cumulative incidence. It is *not* a single-hazard score like `smart2`.

### 1.1 Linear predictors (Supplementary Table S8)

Both LPs are built from **centred** terms, plus (for men only) a parallel set of sex-interaction terms, and both subtract `ln(sex centering factor)` and `ln(regional EO factor)`:

```
LP = main_effects(centred)  +  [sex_interaction_effects if male]
     − ln(sex_centering[sex])  − ln(EO_region[sex][outcome])
```

Centring constants are part of the model: `age−40`, `SBP−120` **and** `SBP²−120²`, `BMI−25` (+`BMI²−25²`, `BMI³−25³` for non-HF death only), `CRP−2` for HF but `√CRP−√2` for non-HF death, `eGFR−80` (+`eGFR²−80²`), `nonHDL−2.5`, `√yearsSinceFirstDiagnosis − √1`.

| Constant | Women | Men |
|---|---|---|
| sex centering, HF | 1.058760 | 1.162733 |
| sex centering, non-HF death | 1.239799 | 0.527330 |

| Table S10 EO factor | Low | Moderate | High | Very high |
|---|---|---|---|---|
| HF, women | 0.693124 | 0.457197 | 0.531005 | = high |
| HF, men | 0.673257 | 0.535317 | 0.456008 | = high |
| non-HF death, women | 0.937189 | 0.896024 | 0.726944 | = high |
| non-HF death, men | 0.927437 | 0.974604 | 0.614254 | = high |

Very-high-risk region reuses the high-risk factors — main-text Methods: *"the recalibration factors from the high-risk region were used for the very high-risk region as well."* Because the term enters as `−ln(EO)` inside the LP, an EO < 1 **raises** predicted risk (same convention as `_REGION_RATIOS` in `smart2.py`). Sanity check for the reviewer: for men, HF risk rises monotonically low → moderate → high (0.673 → 0.535 → 0.456). For women the moderate (0.457) and high (0.531) factors are **not** monotonic — that is real, not a transcription error: the high-risk region was recalibrated on ASCVD-Particles (n = 1456). Do not "fix" it.

**Published typo to be aware of:** Table S8's men's HF interaction for non-HDL is printed as `- 0. 01243996683` (stray space). The coefficient is **−0.01243996683**, confirmed by Table S6 (male × non-HDL HR 0.99 → e^−0.01244 = 0.988).

### 1.2 Baseline 1-year interval survivals (Supplementary Table S7)

50 rows, **ages 40–89**, one column per outcome, female-reference / all-binaries-0 / continuous-at-reference (paper: baseline survivals were computed "for a reference patient in whom all binary predictors were set to 0 … the reference category (0) corresponded to a woman"). Values match the paste in the request exactly (verified against the `.docx`).

Interval survival for a patient: `S_outcome(age) = S0_outcome(age) ** exp(LP_outcome)`.

### 1.3 The lifetable (Supplementary Methods + example) — the part most likely to be implemented wrongly

For each 1-year age interval `t` from `age_baseline` up to age 90:

```
S_HF(t)   = S0_HF(t)   ** exp(LP_HF)
S_nHF(t)  = S0_nHF(t)  ** exp(LP_nHFD)
EF(t)     = S_HF(t) + S_nHF(t) − 1          # ADDITIVE, not a product  ← paper's own example
cumEF     = product of EF over previous intervals   (cumEF at the patient's own age = 1)
a_t       = cumEF_before_interval × (1 − S_HF(t))   # competing-risk-adjusted interval incidence
b_t       = cumEF_before_interval × (1 − S_nHF(t))
cumHF    += a_t ;  cumNHFD += b_t
```

- **N-year incident-HF risk** = `cumHF` after N intervals (ages `age … age+N−1`).
- **Lifetime risk** = `cumHF` through the age-89 interval (i.e. to age 90).
- **HF-free life expectancy** = the age at which `cumEF` falls below 0.5 ("HF-free life expectancy is defined as the age at which this predicted cumulative event-free survival probability drops below 50%"). Report linearly interpolated to 1 dp.
- The published example table prints the two cumulative columns **at the start of each interval**, which is why its "cumulative risk" at age 60 is 0 — a one-row offset that trips up naive comparisons.

### 1.4 Verification already performed (this is our parity anchor)

The Supplementary lifetable example states its patient profile: *"a 60-year-old woman from low-risk region, CAD = 1, CeVD = 0, PAD = 0, AAA = 0, Diabetes = 0, Atrial fibrillation = 1, Current smoker = 0, BMI = 30 kg/m², SBP = 150 mmHg, CRP = 5 mg/L, eGFR = 70 mL/min/1.73 m², non-HDL = 2.0 mmol/L, yearsSinceFirstDiagnosis = 2 years."*

A scratch implementation of §1.1–§1.3 reproduces the published table:

| Quantity | Published | This algorithm |
|---|---|---|
| `exp(LP_HF)` (backed out from the printed survivals) | 2.768678 | 2.768669 |
| `exp(LP_nHFD)` | 0.400508 | 0.400511 |
| interval survivals, EF, cumEF, interval risks (ages 60/65/75/89 spot-checked, all 30 rows computed) | — | max deviation **1.6 × 10⁻⁵ pp** |
| 10-year incident HF risk | 17.001 % | **17.00 %** |
| lifetime incident HF risk | 69.5924 % | **69.59 %** |
| lifetime non-HF death | 29.7431 % | **29.74 %** |
| cumulative event-free survival at 90 | 0.664501 % | **0.6645 %** |
| HF-free life expectancy | (crosses 50 % between 76 and 77) | **76.4 years** |

**Conclusion: the model is fully specified and independently reproducible.** Unlike the PAH four-strata tool, we do have a machine-checkable published worked example — use it as the golden test (§6).

Reproduce the source yourself: `curl -sL https://www.ebi.ac.uk/europepmc/webservices/rest/PMC13549727/supplementaryFiles` → outer zip → `ehag153_supplementary_data.zip` → `REVISED2_Reitsma_SMART2-HF_Supplements.docx`.

---

## 2. Inputs (proposed schema)

| Field | Type / domain | Notes |
|---|---|---|
| `age` | float, 40–90 | lifetable starts at `int(age)` (completed years); Table S7 ends at age 89 |
| `sex` | `male`/`female` | reuse `normalize_sex` from `core/base.py` |
| `years_since_ascvd` | float, 0–50 | enters as `√years − 1`; 0 is legal (derivation median 0.5 F / 1.0 M) |
| `cad`, `cevd`, `pad`, `aaa` | bool | **at least one must be true** — see §3.4 |
| `atrial_fibrillation` | bool | the HF-specific predictor absent from `smart2`; strongest single weight (HR 2.37) |
| `diabetes` | bool | |
| `current_smoking` | bool | |
| `systolic_bp` | float, 90–200 | mmHg |
| `bmi` | float, 15–60 | kg/m² (the official app's `min=40` is a UI bug — do not copy) |
| `hscrp` | float, 0.1–100, **optional, default 2.0** | mg/L — see §3.5 |
| `egfr` | float, 15–150 | mL/min/1.73 m², CKD-EPI 2009 — see §3.6 |
| `non_hdl_c` | float, 0.1–20 | mmol/L (same units/bounds as `smart2`) |
| `region` | enum `europe_low`/`europe_moderate`/`europe_high`/`europe_very_high` | `BeforeValidator` normaliser, same shape as `smart2._normalize_region` |
| `years` | int, 1–10, default 10 | prediction horizon, mirrors `smart2.years` |

**No `aspirin` field.** `smart2` has one; SMART2-HF deliberately excluded treatment variables ("*Preventive treatment options were not considered as predictors*"). The `description` string must say so, because an LLM that has already filled a `smart2` form will try to pass it.

Field names are deliberately identical to `smart2` (`age`, `sex`, `current_smoking`, `diabetes`, `systolic_bp`, `non_hdl_c`, `egfr`, `hscrp`, `years_since_ascvd`, `cad`, `cevd`, `pad`, `aaa`, `region`, `years`) so one extraction feeds both calculators; only `atrial_fibrillation` and `bmi` are new.

---

## 3. Design decisions (recommendation in **bold**)

### 3.1 id, module, classes
**`smart2_hf`** — module `cardioriskmcp/calculators/smart2_hf.py`, classes `Smart2HfInput`, `Smart2HfCalculator`, `Smart2HfResult`. Reads as the HF companion to `smart2` in `list_calculators` output. `score_unit: "percentage"`.

### 3.2 What `score` means
**`score` = incident-HF risk ( %) for the requested horizon, default 10 years.** The guideline sentence that pins the tool is *"The ESC SMART2-HF risk score was derived to estimate 10-year risk of HF in people with pre-existing ASCVD"*, so 10-year is the headline number; the lifetable makes 1- and 5-year free, and `smart2` already exposes `years`. Alternative (always 10-year, horizons only in extras) rejected: it would hide a capability the model legitimately has and break symmetry with `smart2`.

### 3.3 Horizon vs age feasibility
The lifetable needs intervals `age … age+years−1`, and Table S7 stops at 89. **Validate `int(age) + years ≤ 90`** and raise a `ValueError` naming the constraint ("a 10-year horizon requires age ≤ 80"), mirroring the paper: *"only patients aged 80 years or younger have a 10-year predicted risk."* Silently truncating the horizon would misreport the horizon the caller asked for.

### 3.4 At least one ASCVD bed
**Hard validation error** when `cad`, `cevd`, `pad` and `aaa` are all false. The target population is established ASCVD; a no-bed input produces a number from an unvalidated region of the model space. (The official Shiny app does *not* enforce this — that is a gap in the app, not a licence to omit it.) Implement as a `model_validator(mode="after")`, the pattern already used in `grace2`, `reveal2`, `pah_risk_*`.

### 3.5 `hscrp` optional, default 2.0 mg/L
**Recommend: optional with default 2.0 + a `warnings` entry.** Justification: 2.0 mg/L is the model's own centring value (so the term contributes exactly 0), and the derivation-cohort medians are 2.1 (women) / 1.8 (men) mg/L (paper Table 1). The paper itself used derivation medians for unavailable predictors in validation. Caveat to document: no missing-biomarker rule was published for clinical use, so this is an inference, and `smart2` requires hsCRP — the two calculators differ here on purpose.

### 3.6 eGFR lower bound 15
**Recommend `ge=15`** (kidney failure), because 2026 CKD Table T4's footnote says *"Scores not for use in patients with kidney failure."* `smart2` allows `ge=10`; do not copy that. Also surface the second half of that footnote as a standing warning: *"Risk of ASCVD and HF from separate equations should not be summed as combined estimates could be inflated"* — i.e. do not add `smart2` + `smart2_hf` scores.

### 3.7 `risk_level`
**Recommend the literal string `"Not available"`** — the value `smart`, `smart2` and `prevent_cvd_base10y` already return when a calculator has no defined bands. `risk_level = None` is technically allowed by the base model (`Optional[str]`) but **no calculator in the repo returns null today**, and `_get_risk_level` is declared `-> str`; making this the one null would push a new branch onto every caller. No risk categories exist in the paper or in either guideline; medxy's <5/5–10/10–20/>20 bands are unsourced and must not be adopted. Put the decision-curve context (net benefit for treatment thresholds 15–30 %) in `docs/calculators.md`, not in the score.

### 3.8 Region enum
**Four ESC regions, `europe_very_high` aliasing the high-risk factors; no "no recalibration" option.** Matches the official app and the paper's Table S10. A `none`/derivation option is defensible (HUNT3, Estonian Biobank and REACH were evaluated uncalibrated) but invites an uncalibrated default; keep it out and note it in docs. Non-European use: document as unvalidated (only REACH, 2–3 years' follow-up) rather than inventing ratios — `smart2`'s nine-region map does **not** transfer.

### 3.9 Result shape — what the repo actually does, and the recommendation

**Audit of the 26 existing calculators (not opinion — counted):**

| Pattern | Count | Notes |
|---|---|---|
| returns the bare base `CalculatorResult` (`score`, `score_type`, `risk_level`) | **24 / 26** | every prevention/secondary-prevention tool, incl. `smart`, `smart2`, `score2*`, `qrisk3`, `prevent_cvd_base10y` |
| subclasses `CalculatorResult` | **2 / 26** | `pah_risk_3strata`, `pah_risk_4strata` — both justified in ADR-0002 by *partial inputs + mean aggregation*, i.e. the extras make the **aggregation auditable**, they are not extra predictions |
| echoes an input back in the result (e.g. `region`, `outcome`) | **0 / 26** | — |
| exposes raw model internals (coefficients, linear predictors) | **0 / 26** | closest precedent is `variable_grades` (per-variable *grades*, caller-interpretable) |
| `warnings: list[str] = []` | 2 / 26 | the two PAH calculators |
| `risk_level = None` | 0 / 26 | 3 calculators use the string `"Not available"` |
| model predicts several numbers | 1 | `prevent_cvd_base10y` predicts 4 outcomes but exposes an **`outcome` input** and returns **one** `score` |

My first draft of this plan proposed 12 extra fields. That was **inconsistent** with the repo: it duplicated `score` across horizons, echoed `region`, and exposed `lp_hf`/`lp_non_hf_death` with no precedent. Corrected design:

**`score` = incident-HF risk ( %) for the horizon named in the input** (`years: int 1–10`, default 10 — exactly `smart2.years`). This is the `prevent_cvd_base10y` pattern: the caller selects what it wants, the result carries one number.

```python
class Smart2HfResult(CalculatorResult):
    """Extends CalculatorResult with the two quantities a single `years` selection
    cannot express, plus the competing outcome the lifetable exists to adjust for."""

    """Lifetime (to age 90) incident HF risk, %. Not reachable via `years`."""
    lifetime_risk_pct: float
    """Competing non-HF death risk over the SAME horizon as `score`, %."""
    competing_non_hf_death_pct: float
    """Age at which predicted HF-free survival falls below 50 %; interpolated, 1 dp."""
    hf_free_life_expectancy_years: float
    """Non-blocking notes: imputed hsCRP, age beyond validation range, clamped
    interval survival, do-not-sum-with-smart2."""
    warnings: list[str] = []
```

Why subclass at all, given 24/26 don't: ADR-0002's rule is that extras exist where `score` alone cannot carry the model's output. SMART2-HF is a **two-outcome multistate lifetable**, and its reference implementation publishes three numbers (10-year risk, lifetime risk, HF-free life expectancy). `years: int 1–10` cannot express "lifetime", and HF-free life expectancy has no percentage form at all. The competing-mortality figure is not decoration either — 2026 CKD Table T4's footnote warns against summing the ASCVD and HF equations, and a caller who never sees the competing risk cannot tell a 17 % HF risk with 5 % competing death from one with 30 %. So: **3 prediction extras + `warnings`, nothing else.**

**Dropped from the first draft, with reasons:** `risk_1y_pct`/`risk_5y_pct`/`risk_10y_pct` (redundant — re-call with a different `years`, and `risk_10y_pct` would duplicate `score`); `competing_non_hf_death_lifetime_pct` and `event_free_survival_at_90_pct` (derivable, and the second is only meaningful for young patients); `region` (no calculator echoes inputs); `lp_hf`/`lp_non_hf_death` (no precedent; coefficients are not interpretable to a caller the way a per-variable grade is). If audit-grade transparency is later wanted, the honest place is a `lifetable: list[dict]` behind an explicit opt-in flag — a separate feature, not a default payload.

Warnings to emit (strings, never exceptions — ADR-0002 constraint 4): hsCRP imputed at 2.0 mg/L; age > 80 (external validation for 10-year risk covered ≤80); eGFR < 30 (CKD-guideline caution zone); interval event-free survival clamped at 0 (extreme LPs); standing "do not sum with `smart2`" note. Keep the list to these five — an invented clinical warning (e.g. "BMI implausible for the reported history") is out, per the same reasoning that rejected one in `pah_risk_4strata`.

**Contract safety (unchanged from ADR-0002):** the subclass is additive only — `score`/`score_type`/`risk_level` keep their names, types and meaning; `core/` is untouched; `registry.calculate()` already returns `model_dump()`, so the extras flow through the MCP `calculate` tool automatically; `tests/test_server.py` asserts only base fields, so the extras cannot silently become a global contract. README's "Calculators that accept an incomplete variable set return the grading detail as well" line needs rewording — the trigger is no longer only "incomplete variable set"; suggest "Calculators whose model produces more than one reported quantity return the rest as extra fields."

### 3.10 Module layout (ADR-0003: self-contained)
Everything in `smart2_hf.py`: `_HF_COEFFICIENTS`, `_HF_MALE_INTERACTION`, `_NON_HF_DEATH_COEFFICIENTS`, `_NON_HF_DEATH_MALE_INTERACTION`, `_BASELINE_1Y_SURVIVAL` (50 rows), `_SEX_CENTERING`, `_REGIONAL_EO_FACTORS`, `_linear_predictors()`, `_lifetable()`, `_hf_free_life_expectancy()`. **No import of `smart2.py`** even though the two share 12 field names — ADR-0003 forbids cross-calculator imports, and the coefficient sets are different models. Cite the source table ids in comments (`Table S7`, `Table S8`, `Table S10`, PMID 41810961) so one file can be audited against the supplement.

---

## 4. Edge cases

| Case | Behaviour |
|---|---|
| `age + years > 90` | `ValueError` naming the constraint (§3.3) |
| `age` = 85, `years` = 10 | error; `years` = 5 → 5 intervals (85–89) |
| lifetime risk for `age` = 89 | 1 interval (age 89) |
| non-integer `age` (62.7) | lifetable starts at `int(age)` = 62; documented rounding convention |
| all four ASCVD beds false | `ValueError` (§3.4) |
| `hscrp` omitted | 2.0 + warning (§3.5) |
| `years_since_ascvd` = 0 | `√0 − 1 = −1` (lowers LP vs the reference of 1 year) — legal, tested |
| extreme LPs where `S_HF + S_nHF − 1 ≤ 0` | clamp `EF` to 0, warn; risk saturates and every longer horizon returns the same value (verified: an 80-year-old with 4 beds + AF + DM + smoking + SBP 180 + BMI 35 + CRP 20 + eGFR 45 gives 76.4 % at 1, 5, 10 years and lifetime) |
| `cumEF` never falls below 0.5 (e.g. age 85) | report 90.0 with a warning that the median is beyond the model's age ceiling |
| `region` given as a country name | **out of scope** (see §8); document the three region exemplars in the field description |
| prior HF (Stage C/D) | cannot be detected from the inputs; state the exclusion in `description` and docs |
| CKD stage 5 | blocked by `egfr ≥ 15` (§3.6) |

---

## 5. Expected values to pin (computed with the §1 algorithm; use as the test table)

| # | Patient | LP_HF | LP_nHFD | 1-y HF | 5-y HF | 10-y HF | lifetime HF | lifetime non-HF death | HF-free LE |
|---|---|---|---|---|---|---|---|---|---|
| E1 | **published example** — 60 F, low, CAD+AF, BMI 30, SBP 150, CRP 5, eGFR 70, nonHDL 2.0, ysd 2 | 1.018367 | −0.915014 | 1.05 | 6.53 | **17.00** | **69.59** | 29.74 | 76.4 |

(With the §3.9 result shape: `score` for E1 at `years=10` is 17.00, `lifetime_risk_pct` 69.59, `competing_non_hf_death_pct` 5.20 — the same-horizon value, **not** the 29.74 lifetime figure — and `hf_free_life_expectancy_years` 76.4.)
| E2 | `smart2` test twin — 65 M, low, CAD+DM, SBP 140, BMI 27, CRP 2.1, eGFR 72, nonHDL 3.8, ysd 5 | 0.222730 | −0.876542 | 0.86 | 5.33 | 13.76 | 46.39 | 49.34 | 80.3 |
| E3 | low-risk — 45 M, moderate, CAD only, all reference values, ysd 1 | 0.883285 | −0.174126 | 0.16 | 1.00 | 2.76 | 52.41 | 47.50 | 74.3 |
| E4 | extreme — 80 F, high, 4 beds + AF + DM + smoker, SBP 180, BMI 35, CRP 20, eGFR 45, nonHDL 5, ysd 15 | 3.547184 | 1.427249 | 76.43 | 76.43 | 76.43 | 76.43 | 43.40 | 80.5 |
| E5 | old — 85 M, moderate, CAD, SBP 130, BMI 27, eGFR 70, nonHDL 3, ysd 5 | — | — | 2.10 | 12.10 | (error: horizon) | 12.10 | 15.42 | 90.0 (censored) |
| E6 | region ordering for E2 | — | — | low 13.76 → moderate 17.02 → high 19.10 → very high 19.10 | | | | | |

E1 is the publication's own numbers; E2–E6 come from the verified algorithm and are there to pin horizons, clamping, the age ceiling and region ordering.

---

## 6. Test plan — `tests/test_pah_…`-style classes in `tests/test_smart2_hf.py`

- **`TestPublishedLifetable`** (the golden test, ~4): run E1 and compare the full 30-row lifetable (interval survivals, EF, cumEF, interval risks, cumulative risks) against the published example table at 1e-4 pp; assert 10-year = 17.00, lifetime = 69.59, lifetime non-HF death = 29.74, event-free survival at 90 = 0.6645, HF-free LE = 76.4. This single test pins Table S7 transcription, both LP equations, the sex-centering and EO factors, the additive EF rule, and the cumulative-incidence weighting.
- **`TestLinearPredictors`** (~20): each coefficient in isolation (flip one binary / move one continuous term from its reference value and assert the LP delta equals the coefficient × centred change); men-only interactions applied for men and not women; the `√CRP−√2` vs `CRP−2` asymmetry between the two outcomes; the BMI quadratic/cubic present only in non-HF death; the SBP²/eGFR² terms present in both mains but absent from the interactions; the −0.01243996683 non-HDL interaction (typo guard); `−ln` sign convention (EO < 1 raises risk).
- **`TestBaselineSurvivalTable`** (~4): 50 rows present, keys 40–89 contiguous, values strictly decreasing with age, HF survival > non-HF survival at every age, and a handful of exact spot values (40, 60, 80, 89) transcribed from Table S7.
- **`TestInputModel`** (~15): minimal valid input; each bound; sex normalisation (`M`/`f`); region normalisation (`EUROPE-LOW`, `europe low`); no-ASCVD-bed error; `age+years>90` error; `hscrp` default; unknown-field rejection.
- **`TestCalculatorMetadata`** (5): name, `score_unit == "percentage"`, description mentions ASCVD / no prior HF / competing risk / no aspirin, input-model identity, schema required-fields set.
- **`TestHorizonsAndMonotonicity`** (~12): E2–E6 values; risk non-decreasing in horizon; risk increasing in each of AF, DM, smoking, each vascular bed, BMI and CRP (all monotone in the HF LP); **eGFR is U-shaped in the HF LP with its minimum at ≈86.7 mL/min/1.73 m²** (`−0.02571108205/(2×0.00014837565)`) — assert risk falls from eGFR 15→86 and rises from 87→150 rather than asserting monotonicity; SBP is monotone increasing over the 90–200 input range (its turning point is at ≈78 mmHg, outside the domain); region ordering (E6); men > women for non-HF death.
- **`TestClampingAndWarnings`** (~5): E4 saturation; hsCRP-imputed warning; age > 80 warning; CKD "do not sum" warning present; `cumEF` never negative and `cumHF + cumNHFD + cumEF == 1` (±1e-12) at every horizon.
- **`TestResultContract`** (~6): result is a `CalculatorResult` instance; base fields `score`/`score_type`/`risk_level` present with `score_type == "percentage"` and `risk_level == "Not available"`; `score` equals the `score` obtained for the same patient at the requested `years` (i.e. no horizon duplication); `lifetime_risk_pct ≥ score` for every horizon; `competing_non_hf_death_pct` is measured over the **same** horizon as `score` (assert it equals the value obtained by summing the same interval range); `model_dump()` keys are exactly the base three plus the four declared extras — this is the test that stops the result shape from drifting back toward the 12-field first draft.
- **`tests/test_registry.py`**: add `"smart2_hf"` to `EXPECTED_CALCULATOR_IDS`, bump `len(descriptions) >= 26` → `>= 27`, add one end-to-end `registry.calculate("smart2_hf", …)` asserting E1's 17.00.

---

## 7. Documentation and repo bookkeeping

1. **`README.md`** — new row after `smart2`:
   `| \`smart2_hf\` | CVD Prevention (Secondary) | 10-year & lifetime incident heart failure risk in ASCVD | ESC HF 2026 §4.1.2; ESC/ERA CKD 2026 Table 4 | Referenced (no class assigned) |`
   counts 26 → 27 (badge line, prose line, `pytest` comment) and the test badge to the new total.
2. **`docs/calculators.md`** — new section after `### SMART2`: the 2026 HF 4.1.2 sentence quoted verbatim; the 2026 CKD T4 row + both footnotes ("not for use in kidney failure", "do not sum ASCVD and HF equations"); a "SMART2 vs SMART2-HF" table (endpoint, AF/BMI added, aspirin dropped, single hazard vs lifetable, 9 world regions vs 3 European ones); the competing-risk/lifetable explanation with the additive-EF note; the women's non-monotonic moderate/high EO note; the DCA 15–30 % note in place of invented tiers.
3. **`missing.md`** — mark **#4** implemented (add `smart2_hf` to the baseline list, tick §5 step 4 partially: "SCORE2-HF / **SMART2-HF** / LIFE-HF / LIFE-Preserved"), and annotate #3 with "coefficients still not in corpus — see `docs/plans/smart2-hf-risk.md` §0.1 for the #3/#4 distinction".
4. **Module docstring** — full citation (PMID 41810961, PMC13549727, doi), the three supplementary table ids, the published-example patient as a doctest-style comment, and the Table S8 typo note.
5. **Optional** — GitHub issue via `gh` (per `docs/agents/issue-tracker.md`); `gh` is not authenticated in this environment, so this needs `gh auth login` first.
6. **Commit style** — `feat: Add SMART2-HF incident heart failure risk calculator`.

---

## 8. Implementation sequence

| # | Step | Files | Est. |
|---|---|---|---|
| 1 | Coefficient + Table S7/S10 constants, transcribed and cross-checked against the supplement | `calculators/smart2_hf.py` | 40 min |
| 2 | `_linear_predictors()` (main + male interactions, centring, `−ln` factors) | same | 40 min |
| 3 | `_lifetable()` + HF-free life expectancy + clamping | same | 40 min |
| 4 | Input model (validators, region enum, horizon/age constraint) + `Smart2HfResult` + calculator class | same | 40 min |
| 5 | Tests, starting with `TestPublishedLifetable` (red first if built before 1–3) | `tests/test_smart2_hf.py` | 1.5 h |
| 6 | Registration + registry test | `calculators/__init__.py`, `tests/test_registry.py` | 10 min |
| 7 | README, `docs/calculators.md`, `missing.md` | 3 files | 40 min |
| 8 | Full suite green; manual spot-check of E1 against the supplement | — | 20 min |

Total ≈ **5 h**.

---

## 9. Risks and pitfalls

- **Additive event-free survival.** `EF = S_HF + S_nHF − 1`, not the product. The difference is ~0.004 pp per interval but compounds over 30 intervals; the published example is the arbiter and it matches the additive form exactly.
- **Cumulative incidence weighting.** Interval risks must be multiplied by the *cumulative event-free survival at the start of the interval*; the published table's cumulative columns are offset by one row, which invites an off-by-one.
- **Centred polynomials.** `SBP²−120²`, `eGFR²−80²`, `BMI²−25²`, `BMI³−25³` — writing `+c·x²` instead of `+c·(x²−ref²)` silently changes the intercept and shifts every risk.
- **CRP transform differs by outcome** (`CRP−2` for HF, `√CRP−√2` for non-HF death) and the male interaction follows each outcome's own transform.
- **Sex interactions have no polynomial terms** — only linear SBP/eGFR and the √CRP term for non-HF death.
- **The Table S8 spacing typo** (§1.1) — transcribe as −0.01243996683.
- **Sign of the EO term** — `−ln(EO)` inside the LP; getting it backwards inverts the region effect.
- **Do not import medxy's formula, regional factors or risk tiers** (§0.2).
- **Confusing the tool with `smart2`** — same population, same 12 field names, different endpoint, and the guideline footnote forbids summing them. The `description` strings are the only thing an LLM sees when choosing; they must name the endpoint explicitly.
- **Registry/README bookkeeping** — `EXPECTED_CALCULATOR_IDS`, `>= 27`, badge counts.
- **No automated parity against the official app** — say so in docs; our verification is the published lifetable, which is stronger than a web-app spot check.

---

## 10. Explicitly out of scope

- **SCORE2-HF** (`missing.md` #3) — different model, coefficients not yet in hand.
- **Individual treatment benefit / ARR** — the supplement describes it (`LP_with treatment = LP_current + ln(HR)`) and the app has a tab for it, but it needs a trial-HR table and a policy for which interventions; separate feature.
- **Country → risk-region lookup** — the authoritative map is Supplementary Figure S2 (from SCORE2, Hageman 2021); transcribing 50+ countries is a separate, error-prone task. Interim: put exemplar countries in the `region` field description.
- **Non-European recalibration** — not supported by the publication.
- **A combined "SMART2 + SMART2-HF" calculator** — explicitly discouraged by the 2026 CKD footnote.
- **HF-free life expectancy under treatment**, lifetime competing-mortality curves, and any plotting.

---

## 11. Decisions — resolved

All eleven were taken as recommended.

1. id `smart2_hf` (module `calculators/smart2_hf.py`, classes `Smart2HfInput` / `Smart2HfCalculator` / `Smart2HfResult`).
2. `score` = incident-HF risk ( %) for the requested horizon; default 10 years.
3. `years: int` 1–10 (mirrors `smart2.years`); lifetime risk and HF-free life expectancy are always in the result extras rather than a `horizon` enum.
4. Hard `ValueError` when `int(age) + years > 90`, message naming the ceiling and pointing at `lifetime_risk_pct`.
5. Hard `ValueError` when none of `cad`/`cevd`/`pad`/`aaa` is present (the official Shiny app does not enforce this; we do).
6. `hscrp` optional, default 2.0 mg/L, with a warning whenever it is imputed.
7. `egfr` bounded `ge=15` (kidney failure excluded per 2026 CKD Table 4).
8. `risk_level = "Not available"` — the string `smart`/`smart2`/`prevent_cvd_base10y` already use; no calculator in the repo returns null.
9. Four European regions (`europe_low`/`europe_moderate`/`europe_high`/`europe_very_high`, the last aliasing the high-risk factors), plus bare `low`/`moderate`/`high`/`very high` aliases; no uncalibrated option.
10. Result: base three fields + `lifetime_risk_pct`, `competing_non_hf_death_pct`, `hf_free_life_expectancy_years`, `warnings`. `lp_hf`/`lp_non_hf_death`, the per-horizon triple and the echoed `region` were all dropped (§3.9).
11. Self-contained module per ADR-0003 — no import of `smart2.py` despite 12 shared field names.

---

## 12. What shipped beyond the plan

- **Region aliases.** `low` / `moderate` / `high` / `very high` are accepted as aliases of the `europe_*` enum values, because the official reference app labels its radios that way and an LLM extracting from a chart note is likelier to supply the bare word.
- **Six warnings, not five.** The §4 edge case "`cumEF` never falls below 0.5" needed a runtime note, so `hf_free_life_expectancy_years == 90.0` is accompanied by a warning that the median is beyond the model's age ceiling rather than being reported silently.
- **`_Interval` / `_Lifetable` dataclasses.** The lifetable returns named per-interval records rather than a bare tuple, which is what lets `TestPublishedLifetable` compare all 30 published rows column by column.
- **`TestResultContract.test_dumped_keys_are_exactly_base_plus_declared_extras`** — the guard that stops the result shape drifting back toward the 12-field first draft.
- **README wording left alone.** The line "Calculators that accept an incomplete variable set return the grading detail as well" (§7.1 suggested rewording it) still reads correctly for the PAH pair; `smart2_hf`'s extras are documented in its own row and in `docs/calculators.md`. Reword it if a third multi-quantity calculator lands.
- **Counts:** 26 → 27 calculators, 770 → 931 tests (159 in `tests/test_smart2_hf.py`, 2 end-to-end registry cases).
