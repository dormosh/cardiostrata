# Missing Risk Calculators — Gap Analysis Report

**Scope:** All 42 ESC guideline episodes in the `ecs-guidelines` MCP corpus (2015–2026), **1,526 tables** scanned. 168 risk-related tables identified by title; every table defining a named score/calculator/model was extracted in full and diffed against the 26 calculators currently implemented in `cardioriskmcp/calculators/`.

**Citation format:** *Guideline (year) — Section x.y (title) — table/figure ID*. All IDs are node IDs in the `ecs-guidelines` corpus and can be fetched via `get_node`.

**Baseline (implemented):** score2, score2_op, score2_diabetes, smart, smart2, smart2_hf, prevent_cvd_base10y, framingham_hard_chd, qrisk3, cha2ds2_va, cha2ds2_vasc, has_bled, grace2, dapt, precise_dapt, euroscore_ii, pesi, spezi, pah_risk_3strata, pah_risk_4strata, reveal2, reveal2_lite, hcm_risk_scd, lmna_risk_vta, pln_risk, duke_treadmill, khorana.

---

## 1. High-priority candidates (formal, well-defined calculators in ESC tables)

**Cross-reference legend:**
- **Table — full definition**: all variables/points/cut-offs are present in the table itself → directly implementable from the corpus
- **Table — named/referenced**: the score appears in a table row or footnote (variables/cut-offs in that table are partial or the full model lives in prose/equations) → partially verifiable from the corpus
- **Prose only**: mentioned in body text, no table or figure defines it → requires external primary literature for coefficients

*15 of 18 candidates are cross-referenced by at least one table or figure.*

| # | Score | Cross-reference | Exact location | Description | Implementation notes |
|---|-------|-----------------|----------------|-------------|---------------------|
| 1 | **ESC/ERS three-strata PAH risk model** ✅ **implemented** as `pah_risk_3strata` | **Table — full definition** (T16) | 2022 ESC/ERS PAH (`ehac237`) — Sec 6.2.2 *Imaging* (`sec_049_622_imaging`) — **Table T16** `tbl_ehac237-T16` | The **primary** PAH risk-stratification model (low / intermediate / high). Your `reveal2`/`reveal2_lite` are the "other tools" referenced *alongside* it (Sec 6.2.7, `chk_054_02`) — implementing it completes the PAH set | Done. Variable table taken from `tbl_ehac237-T16`; 1/2/3-point methodology and mean-score bands from the SPAHR adaptation. See `docs/plans/pah-three-strata-risk.md` and `docs/calculators.md` |
| 2 | **Simplified four-strata PAH tool** ✅ **implemented** as `pah_risk_4strata` | **Table — full definition** (T18) | 2022 ESC/ERS PAH (`ehac237`) — Sec 6.2.7 *Comprehensive prognostic evaluation, risk assessment, and treatment goals* (`sec_054_627_…`) — **Table T18** `tbl_ehac237-T18` | Points-based: WHO-FC, 6MWD, BNP/NT-proBNP; risk = round(sum of grades / number of variables) → 4 strata (low, intermediate-low, intermediate-high, high) | Done. Two corrections to the note below: **WHO-FC III = 3 points, not 2** (T18 leaves the intermediate-low WHO-FC cell empty), and the mean is **rounded to the nearest integer, not up** (the FPHR bands — <1.5 / 1.5–2.49 / 2.5–3.49 / ≥3.5 — require it). Derived in COMPERA 2.0 (PMID 34737226), validated in FPHR (PMID 34737227). See `docs/plans/pah-four-strata-risk.md` and `docs/calculators.md` |
| 3 | **SCORE2-HF** | **Table — named** (2026 CKD T4) + prose (2026 HF 4.1.2) | 2026 ESC HF (`ehag100`) — Sec 4.1.2 *Risk scores for individuals without heart failure* (`sec_024_412_risk_scores_for_individuals_without_heart_failure`, chunk `chk_024_01`); also 2026 CKD (`ehag098`) — Sec 4.2.1 (`sec_030_421_cardiovascular_disease_risk-estimating_equations`) — Table T4 | Incidental HF risk, ESC-derived, age ≥40, any diabetes status (per 2026 CKD T4) | Fetch variable definition from 2026 HF Sec 4.1.2; companion to your SCORE2 family. **Not the same model as SMART2-HF (#4, now implemented)** — SCORE2-HF is primary prevention (no pre-existing ASCVD, 10- and 30-year horizons) and its coefficients are not in the corpus; see `docs/plans/smart2-hf-risk.md` §0.1 |
| 4 | **SMART2-HF** ✅ **implemented** as `smart2_hf` | **Table — named** (2026 CKD T4) + prose (2026 HF 4.1.2) | 2026 ESC/ERA CKD (`ehag098`) — Sec 4.2.1 — **Table T4** `tbl_ehag098-T4`; 2026 ESC HF (`ehag100`) — Sec 4.1.2 (`chk_024_01_5845df18`) | Incident HF risk in patients with CKD + pre-existing ASCVD, age ≥40 | Done. Coefficients, interval baseline survivals and regional EO factors taken from the primary paper's Supplementary Tables S7/S8/S10 (Reitsma et al., *Eur Heart J* 2026;47:4743–4757 — PMID 41810961, PMC13549727), which are **not** in the guideline corpus. Implemented as a two-outcome competing-risk lifetable, verified row-by-row against the paper's published example lifetable. See `docs/plans/smart2-hf-risk.md` and `docs/calculators.md` |
| 5 | **LIFE-HF** | **Prose only** (2026 HF 4.3) | 2026 ESC HF (`ehag100`) — Sec 4.3 *Risk prediction in patients with established heart failure* (`sec_030_43_risk_prediction_in_patients_with_established_heart_failure`, chunk `chk_030_01`) | ESC-initiated risk model, established HF (LVEF ≤40%), HFH/mortality | Fetch definition from 2026 HF Sec 4.3 |
| 6 | **LIFE-Preserved** | **Table — named** (2026 CKD T4) + prose (2026 HF 4.3) | 2026 ESC HF (`ehag100`) — Sec 4.3 (`chk_030_01`); 2026 CKD (`ehag098`) — Sec 4.2.1 — Table T4 | HFpEF risk: any-year or lifetime risk of HF hospitalization or CV death | Fetch definition from 2026 HF Sec 4.3 |
| 7 | **PREVENT-HF** (AHA) | **Prose only** (2026 HF 4.1.2) | 2026 ESC HF (`ehag100`) — Sec 4.1.2 (`chk_024_01`) | Primary HF prevention risk score (AHA, same provenance category as your AHA `prevent_cvd_base10y`) | Not ESC-derived |
| 8 | **MAGGIC risk score** | **Prose only** (2026 HF 4.3) | 2026 ESC HF (`ehag100`) — Sec 4.3 (`chk_030_01`) | Established HF: HFH and mortality prediction | Fetch variable list |
| 9 | **Seattle Heart Failure Model** | **Prose only** (2026 HF 4.3) | 2026 ESC HF (`ehag100`) — Sec 4.3 (`chk_030_01`) | Established HF: HFH and mortality prediction | Fetch variable list |
| 10 | **Revised Geneva rule (original + simplified)** | **Table — full definition** (T5) | 2019 ESC PE (`ehz405`) — Sec 4.2 *Assessment of clinical (pre-test) probability* — **Table T5** `tbl_ehz405-T5` | Clinical pre-test probability of PE. Companion to your PESI/sPESI (which measure severity, not probability) | **Full definition in T5.** Items (original/simplified points): previous PE/DVT 3/1; HR 75–94 3/1; ≥95 5/2; surgery or fracture <1 mo 2/1; haemoptysis 2/1; active cancer 2/1; unilateral lower-limb pain 3/1; pain on deep venous palpation + unilateral oedema 4/1; age >65 1/1. Three-level: low 0–3 / 0–1; intermediate 4–10 / 2–4; high ≥11 / ≥5. Two-level: PE-unlikely 0–5 / 0–2; PE-likely ≥6 / ≥3 |
| 11 | **Revised Cardiac Risk Index (RCRI, 1999)** | **Table — full definition** (T6) | 2022 ESC non-cardiac surgery (`ehac270`) — Sec 4.1.1 *General risk calculators* (`sec_028_411_general_risk_calculators`) — **Table T6** `tbl_ehac270-T6` | Perioperative MI / cardiac arrest / death, 30-day | **Full definition in T6.** 6 binary variables (1 pt each): ischaemic heart disease; cerebrovascular disease; CHF history; insulin-treated diabetes; serum creatinine ≥2 mg/dL; high-risk surgery. Risk: score 1 → 6.0% (4.9–7.4); score 2 → 10.1% (8.1–10.6); score ≥3 → 15% (11.1–20.0). AUC 0.68–0.76. Calculator: mdcalc.com |
| 12 | **Surgical Risk Calculator (SRIC, 2011)** | **Table — named + variables** (T6; coefficients external) | 2022 NCS (`ehac270`) — Sec 4.1.1 — **Table T6** | Intra-op + 30-day MI or cardiac arrest; absolute risk 0–100% | Variables: age, ASA-PS grade, pre-op dependent functional status, creatinine >1.5 mg/dL, surgery type. AUC 0.81–0.85. Coefficients not in table — external validation needed |
| 13 | **ACS NSQIP (2013)** | **Table — named + variables (row truncated in corpus)** (T6) | 2022 NCS (`ehac270`) — Sec 4.1.1 — **Table T6** | Perioperative MI/cardiac arrest | Variables: age, sex, functional status, emergency case, ASA class, current steroids, ascites within 30 d, … (row truncated in corpus — fetch full row from `tbl_ehac270-T6`) |
| 14 | **Surgical Outcome Risk Tool (SORT, 2014)** | **Table — named** (T6) | 2022 NCS (`ehac270`) — Sec 4.1.1 — **Table T6** | Perioperative risk | Fetch full row from `tbl_ehac270-T6` |
| 15 | **AUB-HAS2 Cardiovascular Risk Index (2019)** | **Table — named** (T6) | 2022 NCS (`ehac270`) — Sec 4.1.1 — **Table T6** | Perioperative CV risk | Fetch full row from `tbl_ehac270-T6` |
| 16 | **SYNTAX score** | **Table — partial definition** (T10: lesion-complexity weighting) + prose/figures (Sec 5.3) | 2018 ESC/EACTS revascularization (`ehy394`) — Sec 5.3.1 *Criteria for decision-making* (`sec_030_531_criteria_for_decision-making`) — **Table T10** `tbl_ehy394-T10` (plus guide text/figures in Sec 5.3) | PCI vs CABG decision support; coronary lesion complexity | Weighting in T10 (red +6, yellow +5, cyan +3.5, green +2.5, magenta +1.5, blue +1, gray +0.5); full scoring rules (location, length, calcification, thrombus, etc.) in surrounding text — more involved |
| 17 | **STS-PROM** | **Table — referenced in footnotes** (2025 VHD ILT4 fn ᵈ; 2021 VHD T14 fns) + prose | 2021 VHD (`ehab395`) — Sec 3.3.1 *Risk scores* (`sec_024_331_risk_scores`, chunk `chk_024_01`) + Table T14 (Sec 5.2.3, `tbl_ehab395-T14`); 2025 VHD (`ehaf194`) — Sec 5.2 *Assessment of comorbidities and risk stratification* (`sec_023_52_…`, chunk `chk_023_01`) + Table ILT4 (footnote ᵈ); 2022 NCS (`ehac270`) | Surgical mortality model used **alongside your EuroSCORE II** to define low surgical risk (<4%) | External calculator (riskcalc.sts.org); coefficients not in corpus |
| 18 | **SCORE (original v1)** | **Table — full definition** (risk-category tables T5–T7; charts T14–T15 are graphic charts, not point tables) | 2018 ESC/ESH HTN (`ehy339`) — Sec 3.5 *Hypertension and total cardiovascular risk assessment* (`sec_014_35_…`) — **Tables T5, T6, T7** `tbl_ehy339-T5/T6/T7`; 2019 ESC/EAS dyslipidaemias (`ehz455`) — Sec 4.1.2 *How to use the risk estimation charts* (`sec_018_412_…`) — **Tables T14, T15** `tbl_ehz455-T14/T15` | Predecessor of your SCORE2 family; country-specific risk charts (low/moderate/high/very-high risk regions) + risk modifiers (T17) | Optional historical variant; superseded by SCORE2 |

## 2. Classifications & rule-based tools (not numeric calculators — lower priority)

| Tool | Cross-reference | Exact location | Notes |
|------|-----------------|----------------|-------|
| Modified WHO 2.0 maternal CV risk classification | **Table — full definition** (T6) | 2025 ESC pregnancy (`ehaf193`) — Sec 4.1 *Concept and requirements* (`sec_018_41_concept_and_requirements`) — **Table T6** `tbl_ehaf193-T6` (v1: 2018 pregnancy `ehy340` T3) | Category I–V classification, not a score |
| HFA-IC-OS baseline CV toxicity risk stratification | **Table — full definition** (T4) | 2022 cardio-oncology (`ehac244`) — Sec 4.1 *General approach to cardiovascular toxicity risk in patients with cancer* (`sec_015_41_…`) — **Table T4** `tbl_ehac244-T4` | Risk-factor × therapy-class matrix (VH/H/M/–); categorical, not computable |
| Modified long-QT diagnostic score | **Table — full definition** (T10) | 2022 VA/SCD (`ehac262`) — Sec 7.2.2 *Long QT syndrome* (`sec_055_722_long_qt_syndrome_including_acquired_long_qt_syndrome`) — **Table T10** `tbl_ehac262-T10` | **Full definition in T10** (QTc ≥480 ms = 3.5; =460–479 = 2.0; =450–459 males = 1.0; QTc ≥480 at 4th recovery min = 1.0; torsade de pointes = 2.0; T-wave alternans = 1.0; notched T in 3 leads = 1.0; low HR for age = 0.5; syncope with stress = 2.0; syncope without stress = 1.0; family member definite LQTS = 1.0; unexplained family SCD <30 y = 0.5; pathogenic mutation = 3.5). Diagnostic (definite ≥8, probable 6–7.5, possible 5–5.5), not outcome prediction |
| Myopericardial clinical risk stratification | **Table — full definition** (T7) | 2025 myocarditis/pericarditis (`ehaf192`) — Sec 4 *Clinical presentation of inflammatory myopericardial syndrome* (`sec_020_4_clinical_presentation_of_inflammatory_myopericardial_syndrome`) — **Table T7** `tbl_ehaf192-T7` | Clinical high/intermediate/low criteria, not a numeric model |
| WIFI classification (Wound, Ischaemia, foot Infection) | **Table — full definition** (T8) | 2024 PAAD (`ehae179`) — Sec 8.1.1 *Peripheral arterial disease syndromes* (`sec_054_811_peripheral_arterial_disease_syndromes`) — **Table T8** `tbl_ehae179-T8` | Amputation risk classification |
| Hestia criteria (early PE discharge) | **Figure + prose** (Fig F6, Sec 7.2.3; no point table) | 2019 PE (`ehz405`) — Sec 7.2.3 *Management of low-risk PE: triage for early discharge and home treatment* (`sec_076_723_…`, chunks `chk_076_02/03`, **Figure F6** `fig_ehz405-f6`) | Clinical discharge criteria; pairs with PESI (Sec 7.2.3: "If a PESI- or sPESI-based approach is chosen, it must be combined with assessment of the feasibility of early discharge…") |
| NYHA, CCS angina, Killip classes | **Table** (e.g. 2026 HF T8; 2024 CCS T5) | e.g. 2026 HF (`ehag100`) **T8** `tbl_ehag100-T8`; 2024 CCS (`ehae177`) **T5** `tbl_ehae177-T5` | Clinical severity scales, not calculators |

**Not found in the corpus** (checked): Wells score for PE (2019 PE uses Geneva, T5); TIMI score table (2017 STEMI `ehx393` uses GRACE + clinical features, Sec 6.6.1); SCDHeFT score table (2022 VA `ehac262`).

## 3. Body-text-only mentions ("between the lines", no table)

*None of these has a table or figure defining it — all would require external primary literature for variables/coefficients.*

| Score | Cross-reference | Exact location | Notes |
|-------|-----------------|----------------|-------|
| ABC-bleeding (Age, Biomarkers: GDF-15, cTnT-hs, haemoglobin; Clinical history) | **Prose only** | 2020 AF (`ehaa612`) — Sec 10.1.2 *Bleeding risk assessment* (`sec_052_1012_bleeding_risk_assessment`, chunk `chk_052_03`, Table T10 context) | Compared against HAS-BLED; biomarker-based (harder to implement) |
| EUROASPIRE risk model | **Prose only** | 2021 CVD prevention (`ehab484`) — Sec 3.2.3 *Cardiovascular disease risk classification* (`sec_019_323_cardiovascular_disease_risk_classification`, chunk `chk_019_22`) | 2-year recurrent CVD risk in stable CAD — direct companion to your `smart` |
| PARIS bleeding score | **Prose only** (name + comparator context; no variable table) | 2017 DAPT focused update (`ehx419`) — Sec 3.5 *Risk stratification tools for ischaemia and bleeding risks* (`sec_017_35_risk_stratification_tools_for_ischaemia_and_bleeding_risks`, chunk `chk_017_07`) | Comparator for PRECISE-DAPT in DAPT duration decisions |

## 4. Usage caveats to document (affect existing calculators)

- **2026 CKD (`ehag098`) — Sec 9.1.1 *Screening and risk assessment* (`sec_083_911_screening_and_risk_assessment`) — Table ILT25 (Class III, B):** *"Existing ischaemic stroke risk scores are not recommended for use in patients with AF and CKD with eGFR <30 mL/min/1.73 m², even if they include kidney parameters, due to poor predictive performance."* Same for **bleeding risk scores (Class III, C)** — worth a footnote on `cha2ds2_va`, `cha2ds2_vasc`, `has_bled`.
- **2026 CKD (`ehag098`) — Sec 4.2.1 — Table T4, footnote:** *"Scores not for use in patients with kidney failure. Risk of ASCVD and HF from separate equations should not be summed as combined estimates could be inflated."*
- **2025 VHD (`ehaf194`) — Sec 8.5.1 (`sec_056_851_…`) — Table ILT4, footnote ᵈ:** low surgical risk = STS-PROM **and** EuroSCORE II <4% + Heart Team assessment — affects `euroscore_ii` interpretation.

## 5. Suggested implementation order

1. ~~**PAH three-strata (ESC/ERS)**~~ ✅ **done** — implemented as `pah_risk_3strata` (2026); your docs already position REVEAL as secondary to it
2. **Revised Geneva rule** — fully specified in `tbl_ehz405-T5`, easy to implement, natural PESI/sPESI companion
3. **RCRI** — fully specified in `tbl_ehac270-T6`, self-contained (6 binary inputs), high clinical demand for perioperative assessment
4. **SCORE2-HF / ~~SMART2-HF~~ / LIFE-HF / LIFE-Preserved** — 2026 HF/CKD family, extends your prevention/secondary-prevention lineup (definitions need extraction first). **SMART2-HF done** — implemented as `smart2_hf` (2026); its parameters came from the primary paper's supplement, not the guideline corpus, which is the pattern to expect for the remaining three
5. ~~**Modified four-strata PAH tool**~~ ✅ **done** — implemented as `pah_risk_4strata` (COMPERA 2.0; `tbl_ehac237-T18`)
6. **Modified long-QT score** — fully specified (`tbl_ehac262-T10`); diagnostic but simple
7. NCS set (SRIC, NSQIP, SORT, AUB-HAS2 from `tbl_ehac270-T6`), SYNTAX (`tbl_ehy394-T10`), STS-PROM, SCORE v1 — progressively more complex / externally dependent

## Appendix — follow-up fetch targets (node IDs in the corpus)

| Node ID | Episode | What it gives you |
|---------|---------|-------------------|
| `tbl_ehac237-T16` | ehac237 | ESC/ERS three-strata PAH model variables (Sec 6.2.2) — ✅ consumed by `pah_risk_3strata` |
| `tbl_ehac237-T18` | ehac237 | ESC/ERS simplified four-strata PAH model variables (Sec 6.2.7) — ✅ consumed by `pah_risk_4strata` |
| `tbl_ehac270-T6` | ehac270 | Full rows for SRIC, NSQIP, SORT, AUB-HAS2 (Sec 4.1.1) |
| `sec_024_412_risk_scores_for_individuals_without_heart_failure` + `chk_024_01` | ehag100 | SCORE2-HF, PREVENT-HF context (Sec 4.1.2) |
| `sec_030_43_risk_prediction_in_patients_with_established_heart_failure` + `chk_030_01` | ehag100 | MAGGIC, Seattle, LIFE-HF, LIFE-Preserved context (Sec 4.3) |
| `tbl_ehag098-T4` | ehag098 | SCORE2-HF/SMART2-HF/LIFE-Preserved in CKD (Sec 4.2.1) — already captured in §1 |
| `tbl_ehy394-T10` | ehy394 | SYNTAX lesion complexity weighting (Sec 5.3.1) |
