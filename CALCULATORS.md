# The 33 calculators

Everything on this page is read from the package itself — the same declarations
`calculate()` stamps onto every result — and each guideline claim was re-checked against
the ESC guideline node graph on **2026-12-24** (index `esc-index/ed4c6b298d`,
`core/citation_index.py`). Tables, figures and recommendations are named the way the
guideline prints them, and a class or level appears only where the source prints it.

## How to read an entry

| Field | Meaning |
|---|---|
| **ESC standing** | **recommended** — a class-graded recommendation makes this score's output a condition for an act. **named** — the guideline prints the instrument (a table row, a footnote that defines a term) without grading the act of using it. **mentioned** — section prose only. **absent** — named searches of every loaded episode found nothing. |
| **Grade keyed to this score** | Class and level printed beside the recommendation whose condition is a threshold of *this* score's output. `—` means no such row exists; the entry then says which grade does, and what it actually attaches to. |
| **Bands** | The cut-offs a result's `band` comes from, with their source. Where a ladder is the instrument's rather than ESC's, the row says so. |
| **Inputs** | `required` must be supplied. Everything else is filled in by the module and reported in the result's `variables[]` ledger. |
| **Standing warnings** | Which warnings a call emits depends on the input, so each card lists everything the module can emit across the test corpus. `core/warning_codes.py` is the closed vocabulary and says what each code means. |

A grade, band or cut-off you cannot trace is a defect: open a *Grounding disagreement*
issue with the node and the sentence, and it goes to the corpus before it goes anywhere else.

## At a glance

| Score | What it is | Published | ESC standing | Grade keyed to this score | Headline outcome |
|---|---|---|---|---|---|
| **CHA2DS2-VASc** | Congestive heart failure, Hypertension, Age ≥75, Diabetes, Stroke/TIA/thromboembolism, Vascular disease, Age 65–74, Sex category | 2010 | recommended | Class IIa, Level B; Class I, Level A | ischaemic stroke or systemic embolism |
| **CHA2DS2-VA** | the same items without the sex category, as the 2024 AF guideline relabels them | 2010 | recommended | Class IIa, Level C; Class I, Level C | ischaemic stroke or systemic embolism |
| **HAS-BLED** | Hypertension, Abnormal renal/liver function, Stroke, Bleeding predisposition, Labile INR, Elderly, Drugs/alcohol | 2010 | named | — | major bleeding |
| **DAPT score** | benefit-and-harm score for continuing dual antiplatelet therapy beyond 1 year | 2016 | named | — | composite score |
| **PRECISE-DAPT** | PREdicting bleeding Complications In patients undergoing Stent implantation and subsEquent Dual Anti Platelet Therapy | 2017 | named | — | out-of-hospital bleeding |
| **Khorana score** | venous thromboembolism risk in ambulatory patients receiving chemotherapy | 2008 | mentioned | — | venous thromboembolism |
| **GRACE 2.0** | Global Registry of Acute Coronary Events risk score | 2014 | named | — | death during the hospital stay |
| **DTS** | Duke Treadmill Score | 1991 | recommended | — | cardiovascular death |
| **Geneva** | revised and simplified Geneva clinical prediction rules | 2006 | recommended | Class I, Level C; Class IIa, Level B | confirmed pulmonary embolism |
| **PESI** | Pulmonary Embolism Severity Index | 2005 | recommended | — | death from any cause |
| **sPESI** | simplified Pulmonary Embolism Severity Index | 2010 | recommended | — | death from any cause |
| **Three-strata risk** | the ESC/ERS comprehensive risk assessment grid, with the SPAHR mean-of-grades composite | 2018 | recommended | Class IIa (no level printed) | death from any cause |
| **Four-strata risk** | the ESC/ERS simplified four-strata tool, derived as COMPERA 2.0 | 2022 | recommended | Class IIa (no level printed) | death from any cause |
| **REVEAL 2.0** | Registry to Evaluate Early and Long-term PAH Disease Management risk score | 2019 | named | — | death from any cause |
| **REVEAL Lite 2** | the abridged REVEAL model | 2021 | mentioned | — | death from any cause |
| **SCORE2** | Systematic COronary Risk Evaluation 2 | 2021 | recommended | Class IIa, Level C; Class I, Level C | fatal and non-fatal cardiovascular disease |
| **SCORE2-OP** | SCORE2 for older persons (70–89 years) | 2021 | recommended | Class IIa, Level C; Class I, Level C | fatal and non-fatal cardiovascular disease |
| **SCORE2-Diabetes** | SCORE2 adapted to type 2 diabetes | 2023 | recommended | — | fatal and non-fatal cardiovascular disease |
| **SCORE2-HF** | 10- and 30-year heart-failure risk from SCORE2 variables | 2026 | named | — | new heart failure |
| **SMART** | Second Manifestations of ARTerial disease risk score | 2013 | mentioned | — | a recurrent atherosclerotic event |
| **SMART2** | the updated SMART score for recurrent vascular events | 2022 | recommended | — | a recurrent atherosclerotic event |
| **SMART2-HF** | heart-failure risk in patients with atherosclerotic disease, from SMART2 variables | 2026 | named | — | new heart failure |
| **PREVENT** | AHA Predicting Risk of cardiovascular disease EVENTs base equations | 2024 | absent | — | total cardiovascular disease |
| **QRISK3** | QRISK3 10-year cardiovascular risk score (United Kingdom) | 2017 | mentioned | — | cardiovascular disease |
| **Framingham general CVD** | the Framingham Heart Study general cardiovascular risk profile | 2008 | mentioned | — | hard coronary heart disease |
| **LIFE-HF** | Lille Heart Failure model | 2023 | mentioned | — | heart-failure hospitalization or death |
| **LIFE-Preserved** | the LIFE model for heart failure with a preserved ejection fraction | 2026 | named | — | heart-failure hospitalization or cardiovascular death |
| **EuroSCORE II** | European Systematic Cardiac Risk Audit for mortality in cardiac operations | 2012 | named | — | death during the hospital stay |
| **RCRI** | Revised Cardiac Risk Index for major non-cardiac surgery | 1999 | named | — | myocardial infarction, cardiac arrest or death |
| **HCM Risk-SCD** | hypertrophic cardiomyopathy sudden-cardiac-death risk calculator | 2014 | recommended | Class IIb (no level printed); Class IIa (no level printed) | sudden cardiac death |
| **LMNA-risk VTA** | life-threatening ventricular arrhythmia risk in lamin A/C carriers | 2019 | named | — | life-threatening ventricular tachyarrhythmia |
| **PLN risk score** | ventricular arrhythmia risk in phospholamban p.Arg14del carriers | 2021 | named | — | sustained ventricular arrhythmia |
| **LQTS diagnostic score** | modified long QT syndrome diagnostic score | 1993 | recommended | Class I, Level C | long QT syndrome |

Of 33 instruments: **14 recommended** by an ESC recommendation class, **12 named** in guideline tables or footnotes without a grade on the score, **6 mentioned** in prose, and **1 absent** from the ESC corpus entirely (implemented here because their authors' equations are the published standard, with that standing stated in every payload).

## Atrial fibrillation: stroke and bleeding risk

### CHA2DS2-VASc

*Congestive heart failure, Hypertension, Age ≥75, Diabetes, Stroke/TIA/thromboembolism, Vascular disease, Age 65–74, Sex category* — module `cha2ds2_vasc`.

**ESC standing** — **recommended** in *2020 ESC Guidelines for the diagnosis and management of atrial fibrillation* (2020): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row): “OAC is recommended for stroke prevention in AF patients with CHA2DS2-VASc score >=2 in men or >=3 in women.” — **Class I, Level A**

**Predicts**

- `stroke_risk_points` — CHA2DS2-VASc stroke risk points: ischaemic stroke or systemic embolism, no horizon (a point score), points; higher is worse

**Developed in** — Lip GY, Nieuwlaat R, Pisters R, Lane DA, Crijns HJ. Refining clinical risk stratification for predicting stroke and thromboembolism in atrial fibrillation using a novel risk factor-based approach: the Euro heart survey on atrial fibrillation. Chest 2010;137(2):263-272. doi:10.1378/chest.09-1584. PMID 19762550.

**Guideline sources** — Table 8 (definition); Table 29 (band source, recommendation, graded action).

**Bands**

| Measure | Run ladder |
|---|---|
| `stroke_risk_points` ← `male` | `low` < 1, `moderate` 1–< 2, `high` ≥ 2 |
| `stroke_risk_points` ← `female` | `low` < 2, `moderate` 2–< 3, `high` ≥ 3 |

Band provenance, as verified: partially - the low band is printed with the code's exact sex-split floors (0 men / 1 women, Class I Level A); 'moderate' and 'high' are the code's labels sitting on printed treatment thresholds (IIa B and I A).

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `stroke_risk_points` ← `male` | ≥ 1 | oral anticoagulation should be considered to prevent thrombo-embolic events | Class IIa, Level B | Table 29 (Recommendations for the prevention of thrombo-embolic events in AF) |
| `stroke_risk_points` ← `male` | ≥ 2 | oral anticoagulation is recommended to prevent thrombo-embolic events | Class I, Level A | Table 29 (Recommendations for the prevention of thrombo-embolic events in AF) |
| `stroke_risk_points` ← `female` | ≥ 2 | oral anticoagulation should be considered to prevent thrombo-embolic events | Class IIa, Level B | Table 29 (Recommendations for the prevention of thrombo-embolic events in AF) |
| `stroke_risk_points` ← `female` | ≥ 3 | oral anticoagulation is recommended to prevent thrombo-embolic events | Class I, Level A | Table 29 (Recommendations for the prevention of thrombo-embolic events in AF) |

**Inputs** — 7 required, none optional

Required: `age`, `sex`, `congestive_heart_failure`, `hypertension`, `diabetes`, `stroke_tia_thromboembolism`, `vascular_disease`

**Standing warnings** — which appear depends on the input. The ones this module can emit: `instrument_superseded`. `core/warning_codes.py` registers what each code means.

---

### CHA2DS2-VA

*the same items without the sex category, as the 2024 AF guideline relabels them* — module `cha2ds2_va`.

**ESC standing** — **recommended** in *2024 ESC Guidelines for the management of atrial fibrillation* (2024): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row): “A CHA2DS2-VA score of 2 or more is recommended as an indicator of elevated thromboembolic risk for decisions on initiating oral anticoagulation.” — **Class I, Level C**

**Predicts**

- `stroke_risk_points` — CHA2DS2-VA stroke risk points: ischaemic stroke or systemic embolism, no horizon (a point score), points; higher is worse

**Developed in** — Lip GY, Nieuwlaat R, Pisters R, Lane DA, Crijns HJ. Refining clinical risk stratification for predicting stroke and thromboembolism in atrial fibrillation using a novel risk factor-based approach: the Euro heart survey on atrial fibrillation. Chest 2010;137(2):263-272. doi:10.1378/chest.09-1584. PMID 19762550.

**Guideline sources** — Table 10 (definition); Recommendation Table 6 (band source, recommendation, graded action).

**Bands**

| Measure | Run ladder |
|---|---|
| `stroke_risk_points` | `low` < 1, `moderate` 1–< 2, `high` ≥ 2 |

Band provenance, as verified: not printed as bands - the 1 and 2 cut-offs are printed (Recommendation Table 6), the labels low/moderate/high are the code's own; the 2024 guideline also declines to label bands: "Classification and discrimination of adverse events is relatively poor for all scores and hence the benefit of using them to select patients for OAC is unclear." (Section 6.1.1. Decision support for anticoagulation in AF in the 2024 ESC Guidelines for the management of atrial fibrillation).

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `stroke_risk_points` | ≥ 1 | a score of 1 should be considered an indicator of elevated thromboembolic risk for decisions on initiating oral anticoagulation | Class IIa, Level C | Recommendation Table 6 (Recommendations to assess and manage thromboembolic risk in AF (see also Evidence Table 6)) |
| `stroke_risk_points` | ≥ 2 | a score of 2 or more is recommended as an indicator of elevated thromboembolic risk for decisions on initiating oral anticoagulation | Class I, Level C | Recommendation Table 6 (Recommendations to assess and manage thromboembolic risk in AF (see also Evidence Table 6)) |

**Inputs** — 6 required, none optional

Required: `age`, `congestive_heart_failure`, `hypertension`, `diabetes`, `stroke_tia_thromboembolism`, `vascular_disease`

**Standing warnings** — none: no call the test suite makes to this module discloses anything.

---

### HAS-BLED

*Hypertension, Abnormal renal/liver function, Stroke, Bleeding predisposition, Labile INR, Elderly, Drugs/alcohol* — module `has_bled`.

**ESC standing** — **named** in *2024 ESC Guidelines for the management of atrial fibrillation* (2024): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (table title — Table 10 (Clinical risk factors in the HAS-BLED score) in the 2020 AF guideline; the table is ungraded, and the 2024 AF guideline prints no component table for HAS-BLED at all. HAS-BLED is also named in Table 22 (Summary of quality indicators for the diagnosis and management of AF)): “Clinical risk factors in the HAS-BLED score”
Grades present in the cited text but keyed to something other than this score's output: Class I, Level B; Class III, Level B.

**Predicts**

- `major_bleeding_points` — HAS-BLED major bleeding points: major bleeding, no horizon (a point score), points; higher is worse

**Developed in** — Pisters R, Lane DA, Nieuwlaat R, de Vos CB, Crijns HJ, Lip GY. A novel user-friendly score (HAS-BLED) to assess 1-year risk of major bleeding in patients with atrial fibrillation: the Euro Heart Survey. Chest 2010;138(5):1093-1100. doi:10.1378/chest.10-0134. PMID 20299623.

**Guideline sources** — Table 10 [ehaa612] (definition); Section 10.1.2 Bleeding risk assessment [ehaa612] (band source); Section 7.1 Risk stratification and strategies to improve outcome after percutaneous coronary intervention [ehx419] (band source); Section 9.2 Antiplatelet therapy and anticoagulant therapy [ehy339] (band source); Section 6.7.1. Assessment of bleeding risk (band source); Table 29 [ehaa612] (recommendation); Recommendation Table 12 (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `major_bleeding_points` | `low` < 2, `moderate` 2–< 3, `high` 3–< 5, `very_high` ≥ 5 |

Band provenance, as verified: mismatch - only two levels are printed: low = 0-2 (ehaa612 prose) and a >=3 flag cut (ehx419, ehy339, and the superseded 2020 column of tbl ehae176-T4). The code's `low` top (i.e. <2) is one point narrower than the printed 0-2; `moderate >= 2` has no source (the printed 2 is inside the low band); `very_high >= 5` appears in none of the searched episodes. The 2024 guideline additionally forbids using any bleeding score to decide OAC start/withdrawal (III B, Recommendation Table 12 (Recommendations for assessment of bleeding risk (see also Evidence Table 12)) of the 2024 ESC Guidelines for the management of atrial fibrillation).

**Inputs** — 9 required, none optional

Required: `hypertension`, `abnormal_renal_function`, `abnormal_liver_function`, `stroke`, `bleeding_history`, `labile_inr`, `elderly`, `drug_usage`, `alcohol_usage`

**Standing warnings** — which appear depends on the input. The ones this module can emit: `recommendation_superseded`; `scales_disagree`. `core/warning_codes.py` registers what each code means.

---

## Antiplatelet therapy and cancer-associated thrombosis

### DAPT score

*benefit-and-harm score for continuing dual antiplatelet therapy beyond 1 year* — module `dapt`.

**ESC standing** — **named** in *2017 ESC focused update on dual antiplatelet therapy in coronary artery disease* (2017): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (recommendation table row - the subject is 'risk scores' generically; the DAPT score is not named in the graded sentence (the row's references 15 and 18 and the section text are what tie it to the DAPT score and PRECISE-DAPT)): “The use of risk scores designed to evaluate the benefits and risks of different DAPT durations may be considered.” — **Class IIb, Level A**
Grades present in the cited text but keyed to something other than this score's output: Class IIb, Level A.

**Predicts**

- `dapt_points` — DAPT score points: not an outcome: an input-derived total, no horizon (a point score), points; higher is worse

**Developed in** — Yeh RW, Secemsky EA, Kereiakes DJ, et al. Development and validation of a prediction rule for benefit and harm of dual antiplatelet therapy beyond 1 year after percutaneous coronary intervention. JAMA 2016;315(16):1735-1749. doi:10.1001/jama.2016.3775. PMID 27022822.

**Guideline sources** — Section 3.5 Risk stratification tools for ischaemia and bleeding risks (definition, band source); Table 3 (band source); Table 7 (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `dapt_points` | `low` < 2, `high` ≥ 2 |

Band provenance, as verified: printed - both the >=2/<2 split and the words high-risk/low-risk are printed, and Table 3 does band this ladder. The bands are trial-derived/decision-cut-off language, not class-graded categories. Caveat: the machine-extracted rows of Table 3 (Risk scores validated for dual antiplatelet therapy duration decision-making) of the 2017 ESC focused update on dual antiplatelet therapy in coronary artery disease keep only the PRECISE-DAPT column (headers print both 'PRECISE-DAPT score18' and 'DAPT score15'), so the DAPT-score cells must be read from the table image.

**Inputs** — 9 required, none optional

Required: `age`, `current_smoker`, `diabetes`, `mi_presentation`, `prior_pci_or_mi`, `paclitaxel_eluting_stent`, `stent_diameter_lt_3mm`, `chf_lvef_lt_30`, `vein_graft_stent`

**Standing warnings** — none: no call the test suite makes to this module discloses anything.

---

### PRECISE-DAPT

*PREdicting bleeding Complications In patients undergoing Stent implantation and subsEquent Dual Anti Platelet Therapy* — module `precise_dapt`.

**ESC standing** — **named** in *2017 ESC focused update on dual antiplatelet therapy in coronary artery disease* (2017): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (table row (ungraded); the score is also printed in algorithm figure footnotes, e.g. Figure 3 (Algorithm for DAPT in patients with coronary artery disease)): “Score >=25 -> Short DAPT; Score <25 -> Standard/long DAPT”
Grades present in the cited text but keyed to something other than this score's output: Class IIb, Level A.

**Predicts**

- `precise_dapt_points` — PRECISE-DAPT bleeding risk points: out-of-hospital bleeding, no horizon (a point score), points; higher is worse

**Developed in** — Costa F, van Klaveren D, James S, et al. Derivation and validation of the predicting bleeding complications in patients undergoing stent implantation and subsequent dual antiplatelet therapy (PRECISE-DAPT) score: a pooled analysis of individual-patient datasets from clinical trials. Lancet 2017;389(10073):1025-1034. doi:10.1016/S0140-6736(17)30397-5. PMID 28290994.

**Guideline sources** — Table 3 (definition, band source, graded action); Table 7 (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `precise_dapt_points` | `non_high_bleeding_risk` < 25, `high_bleeding_risk` ≥ 25 |

Band provenance, as verified: printed - both rungs and their labels (high bleeding risk / without high bleeding risk) are printed at 25, as a decision cut-off and a figure definition, not as a class-graded category.

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `precise_dapt_points` | ≥ 25 | short DAPT (3-6 months) | ungraded | Table 3 (Risk scores validated for dual antiplatelet therapy duration decision-making) |

**Inputs** — 5 required, none optional

Required: `age`, `hemoglobin`, `wbc_count`, `creatinine_clearance`, `prior_spontaneous_bleeding`

**Standing warnings** — none: no call the test suite makes to this module discloses anything.

---

### Khorana score

*venous thromboembolism risk in ambulatory patients receiving chemotherapy* — module `khorana`.

**ESC standing** — **mentioned** in *2022 ESC Guidelines on cardio-oncology* (2022): the instrument appears in section prose only.
The guideline's words (section prose): “For ambulatory patients, VTE risk should be individually determined and proposed scores such as the Khorana or the COMPASS-CAT … score may be useful.”

**Predicts**

- `vte_risk_points` — Khorana VTE risk points: venous thromboembolism, no horizon (a point score), points; higher is worse
- `estimated_vte_risk_2.5m` — Estimated 2.5-month VTE risk: venous thromboembolism, 2.5 months, percent; higher is worse

**Developed in** — Khorana AA, Kuderer NM, Culakova E, Lyman GH, Francis CW. Development and validation of a predictive model for chemotherapy-associated thrombosis. Blood 2008;111(10):4902-4907. doi:10.1182/blood-2007-10-116327. PMID 18216292.

**Guideline sources** — Section 6.6.4. Anticoagulation therapy (definition, recommendation, graded action); Section 6.6.4. Anticoagulation therapy (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `vte_risk_points` | `low` < 1, `intermediate` 1–< 2, `high` ≥ 2 |
| `estimated_vte_risk_2.5m` | *no band ladder applies to this measure* |

Band provenance, as verified: partially - only the >= 2 high-risk floor is printed; the 0 = low / 1 = intermediate split is nowhere printed in ehac244, and no node lists the five Khorana components (searches for the components return only unrelated bleeding-risk text).

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `vte_risk_points` | ≥ 2 | consider thromboprophylaxis with apixaban 2.5 mg twice daily (over 180 days this lowered the rate of VTE, though major bleeding was more frequent than with placebo); the rivaroxaban 10 mg once-a-day arm printed beside it did not reach significance, and the guideline adds that further data are warranted and that the decision should follow a discussion of the relative benefits and risks with the patient | ungraded | Section 6.6.4. Anticoagulation therapy in the 2022 ESC Guidelines on cardio-oncology |

**Inputs** — 6 required, none optional

Required: `cancer_type`, `platelet_count_x10e9_per_l`, `hemoglobin_g_dl`, `leukocyte_count_x10e9_per_l`, `bmi_kg_m2`, `receiving_erythropoiesis_stimulating_agent`

**Standing warnings** — none: no call the test suite makes to this module discloses anything.

---

## Coronary syndromes and exercise testing

### GRACE 2.0

*Global Registry of Acute Coronary Events risk score* — module `grace2`.

**ESC standing** — **named** in *2023 ESC Guidelines for the management of acute coronary syndromes* (2023): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (section prose): “These models have been formulated into clinical risk scores and, among these, the GRACE risk score offers the best discriminative performance and is therefore recommended for risk assessment.”
Grades present in the cited text but keyed to something other than this score's output: Class IIa, Level A.

**Predicts**

- `death_risk_in_hospital` — In-hospital mortality: death during the hospital stay, during the hospital stay, percent; higher is worse
- `death_risk_6m` — 6-month mortality: death within 6 months, 6 months, percent; higher is worse
- `death_risk_1y` — 1-year mortality: death within 1 year, 1 year, percent; higher is worse
- `death_risk_3y` — 3-year mortality: death within 3 years, 3 years, percent; higher is worse
- `death_or_mi_risk_1y` — 1-year mortality or MI: death or myocardial infarction within 1 year, 1 year, percent; higher is worse

**Developed in** — Fox KA, Fitzgerald G, Puymirat E, et al. Should patients with acute coronary disease be stratified for management according to their risk? Derivation, external validation and outcomes using the updated GRACE risk score. BMJ Open 2014;4(2):e004425. doi:10.1136/bmjopen-2013-004425. PMID 24561498.

**Guideline sources** — Section 8.2.2. Risk assessment (definition); Table 5 (band source, recommendation); Figure 8 (band source, recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `death_risk_in_hospital` | `low` < 1, `intermediate` 1–< 3.01, `high` ≥ 3.01 |
| `death_risk_6m` | `low` < 3, `intermediate` 3–< 8.01, `high` ≥ 8.01 |
| `death_risk_1y` | *no bands published by any cited node*: GRACE 2.0 publishes low / intermediate / high risk categories for in-hospital and 6-month mortality only |
| `death_risk_3y` | *no bands published by any cited node*: GRACE 2.0 publishes low / intermediate / high risk categories for in-hospital and 6-month mortality only |
| `death_or_mi_risk_1y` | *no bands published by any cited node*: GRACE 2.0 publishes low / intermediate / high risk categories for in-hospital and 6-month mortality only |

Band provenance, as verified: not printed - the code is right that no ehad191 node bands these percentage measures; the guideline's numeric criterion is always the score (>140 points), never a percent risk.

**Inputs** — 6 required, 5 optional

Required: `age`, `heart_rate`, `systolic_bp`, `cardiac_arrest`, `elevated_cardiac_enzymes`, `st_segment_deviation`

| Optional input | If omitted |
|---|---|
| `creatinine` | **omitted** from the model; no value substituted — changes `death_or_mi_risk_1y`, `death_risk_1y`, `death_risk_3y`, `death_risk_6m`, `death_risk_in_hospital` |
| `diuretic_usage` | **omitted** from the model; no value substituted |
| `killip_class` | **omitted** from the model; no value substituted — changes `death_or_mi_risk_1y`, `death_risk_1y`, `death_risk_3y` |
| `outcome` | **defaulted** to `one_year_death` |
| `renal_failure` | **omitted** from the model; no value substituted |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `no_published_risk_categories`; `predictor_ignored`. `core/warning_codes.py` registers what each code means.

---

### DTS

*Duke Treadmill Score* — module `duke_treadmill`.

**ESC standing** — **recommended** in *2024 ESC Guidelines for the management of chronic coronary syndromes* (2024): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row): “The use of one or more of the following test results is recommended to identify individuals at high risk of adverse events: ... exercise ECG: Duke Treadmill Score < -10” — **Class I, Level B**
Grades present in the cited text but keyed to something other than this score's output: Class I, Level B.

**Predicts**

- `duke_treadmill_score` — Duke Treadmill Score: cardiovascular death, no horizon (a point score), points; higher is better

**Developed in** — Mark DB, Shaw L, Harrell FE Jr, et al. Prognostic value of a treadmill exercise score in outpatients with suspected coronary artery disease. N Engl J Med 1991;325(12):849-853. doi:10.1056/NEJM199109193251204. PMID 1875969.

**Guideline sources** — Recommendation Table 14 (band source, recommendation); Table 6 [ehz425] (band source); Section 3.2.3. Exercise electrocardiogram testing (graded action).

**Bands**

| Measure | Run ladder |
|---|---|
| `duke_treadmill_score` | `high` < -10, `moderate` -10–< 5, `low` ≥ 5 |

Band provenance, as verified: partially - only the high-risk floor (< -10) is ESC text; the moderate/low split at >= 5 is the original Duke (Hayes) convention and appears nowhere in ehz425 or ehae177, whose prose says only 'a low-risk Duke Treadmill Score' and 'a high-risk Duke Treadmill Score' without numbers.

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `duke_treadmill_score` | ≥ 5 | individuals exercising >10 metabolic equivalents with a negative exercise ECG and a low-risk Duke Treadmill Score have a good prognosis with limited need for downstream testing and revascularization | ungraded | Section 3.2.3. Exercise electrocardiogram testing in the 2024 ESC Guidelines for the management of chronic coronary syndromes |

**Inputs** — 3 required, none optional

Required: `exercise_time`, `max_st_depression`, `angina_index`

**Standing warnings** — none: no call the test suite makes to this module discloses anything.

---

## Pulmonary embolism

### Geneva

*revised and simplified Geneva clinical prediction rules* — module `geneva`.

**ESC standing** — **recommended** in *2019 ESC Guidelines for the diagnosis and management of acute pulmonary embolism* (2019): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row): “It is recommended that the diagnostic strategy be based on clinical probability, assessed either by clinical judgement or by a validated prediction rule.” — **Class I, Level A**

**Predicts**

- `pe_points` — Geneva points, three-level clinical probability: confirmed pulmonary embolism, no horizon (a point score), points; higher is worse
- `pe_points_other_scale` — Geneva points on the other scale, three-level clinical probability: confirmed pulmonary embolism, no horizon (a point score), points; higher is worse
- `pe_points_two_level` — Geneva points, two-level PE-unlikely / PE-likely split: confirmed pulmonary embolism, no horizon (a point score), points; higher is worse
- `estimated_pe_prevalence_pct` — Observed PE prevalence for the three-level clinical probability category: confirmed pulmonary embolism, no horizon (a point score), percent; higher is worse
- `estimated_pe_prevalence_two_level_pct` — Observed PE prevalence for the two-level PE-likely classification: confirmed pulmonary embolism, no horizon (a point score), percent; higher is worse

**Developed in** — Le Gal G, Righini M, Roy PM, et al. Prediction of pulmonary embolism in the emergency department: the revised Geneva score. Ann Intern Med 2006;144(3):165-171. doi:10.7326/0003-4819-144-3-200602070-00004. PMID 16461960.

**Guideline sources** — Table 5 (definition, band source); Table 17 (recommendation, graded action).

**Bands**

| Measure | Run ladder |
|---|---|
| `pe_points` ← `original` | `low` < 4, `intermediate` 4–< 11, `high` ≥ 11 |
| `pe_points` ← `simplified` | `low` < 2, `intermediate` 2–< 5, `high` ≥ 5 |
| `pe_points_other_scale` ← `original` | `low` < 2, `intermediate` 2–< 5, `high` ≥ 5 |
| `pe_points_other_scale` ← `simplified` | `low` < 4, `intermediate` 4–< 11, `high` ≥ 11 |
| `pe_points_two_level` ← `original` | `pe_unlikely` < 6, `pe_likely` ≥ 6 |
| `pe_points_two_level` ← `simplified` | `pe_unlikely` < 3, `pe_likely` ≥ 3 |
| `estimated_pe_prevalence_pct` | *no band ladder applies to this measure* |
| `estimated_pe_prevalence_two_level_pct` | *no band ladder applies to this measure* |

Band provenance, as verified: printed - every cut-off in both the three-level and the two-level ladders is in Table 5, for the original and the simplified columns.

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `pe_points` ← `original` | ≥ 4 | initiate anticoagulation without delay while the diagnostic workup is in progress | Class I, Level C | Table 17 |
| `pe_points` ← `simplified` | ≥ 2 | initiate anticoagulation without delay while the diagnostic workup is in progress | Class I, Level C | Table 17 |
| `pe_points_two_level` ← `original` | ≥ 6 | it should be considered to reject the diagnosis of PE (without further testing) if CTPA is normal in a patient who is PE-likely | Class IIa, Level B | Table 17 |
| `pe_points_two_level` ← `simplified` | ≥ 3 | it should be considered to reject the diagnosis of PE (without further testing) if CTPA is normal in a patient who is PE-likely | Class IIa, Level B | Table 17 |

**Inputs** — 9 required, 1 optional

Required: `age`, `heart_rate`, `previous_pe_or_dvt`, `surgery_or_fracture_within_past_month`, `haemoptysis`, `active_cancer`, `unilateral_lower_limb_pain`, `pain_on_deep_venous_palpation`, `unilateral_lower_limb_oedema`

| Optional input | If omitted |
|---|---|
| `version` | **defaulted** to `original` |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — none: no call the test suite makes to this module discloses anything.

---

### PESI

*Pulmonary Embolism Severity Index* — module `pesi`.

**ESC standing** — **recommended** in *2019 ESC Guidelines for the diagnosis and management of acute pulmonary embolism* (2019): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row): “In patients without haemodynamic instability, use of clinical prediction rules integrating PE severity and comorbidity, preferably the PESI or sPESI, should be considered for risk assessment in the acute phase of PE.” — **Class IIa, Level B**
Grades present in the cited text but keyed to something other than this score's output: Class IIa, Level B.

**Predicts**

- `pesi_points` — PESI severity points: death from any cause, 30 days, points; higher is worse

**Developed in** — Aujesky D, Obrosky DS, Stone RA, et al. Derivation and validation of a prognostic model for pulmonary embolism. Am J Respir Crit Care Med 2005;172(8):1041-1046. doi:10.1164/RCCM.200506-862OC. PMID 16020800.

**Guideline sources** — Table 7 (definition, band source); Table 18 (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `pesi_points` | `very_low` < 66, `low` 66–< 86, `moderate` 86–< 106, `high` 106–< 126, `very_high` ≥ 126 |

Band provenance, as verified: printed - the five point floors (66/86/106/126) and the very-low/low/moderate/high/very-high labels match Table 7 exactly; there is no class VI anywhere in ehz405.

**Inputs** — 11 required, none optional

Required: `age`, `sex`, `cancer_history`, `heart_failure_history`, `chronic_lung_disease`, `heart_rate`, `systolic_bp`, `respiratory_rate`, `temperature`, `altered_mental_status`, `oxygen_saturation`

**Standing warnings** — none: no call the test suite makes to this module discloses anything.

---

### sPESI

*simplified Pulmonary Embolism Severity Index* — module `spesi`.

**ESC standing** — **recommended** in *2019 ESC Guidelines for the diagnosis and management of acute pulmonary embolism* (2019): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row): “In patients without haemodynamic instability, use of clinical prediction rules integrating PE severity and comorbidity, preferably the PESI or sPESI, should be considered for risk assessment in the acute phase of PE.” — **Class IIa, Level B**
Grades present in the cited text but keyed to something other than this score's output: Class IIa, Level B.

**Predicts**

- `spesi_points` — sPESI severity points: death from any cause, 30 days, points; higher is worse

**Developed in** — Jiménez D, Aujesky D, Moores L, et al. Simplification of the pulmonary embolism severity index for prognosticating patients with confirmed pulmonary embolism. Arch Intern Med 2010;170(15):1383-1389. doi:10.1001/ARCHINTERNMED.2010.199. PMID 20696966.

**Guideline sources** — Table 7 (definition, band source); Table 18 (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `spesi_points` | `low` < 1, `high` ≥ 1 |

Band provenance, as verified: printed - the binary split at 1 point is Table 7's sPESI column; the guideline names the strata only implicitly (risk strata footnote a), with Table 8 turning sPESI >=1 into the severity criterion.

**Inputs** — 6 required, none optional

Required: `age`, `cancer_history`, `chronic_cardiopulmonary_disease`, `heart_rate`, `systolic_bp`, `oxygen_saturation`

**Standing warnings** — none: no call the test suite makes to this module discloses anything.

---

## Pulmonary arterial hypertension

### Three-strata risk

*the ESC/ERS comprehensive risk assessment grid, with the SPAHR mean-of-grades composite* — module `pah_risk_3strata`.

**ESC standing** — **recommended** in *2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension* (2022): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (section prose — Section 6.2.7. Comprehensive prognostic evaluation, risk assessment, and treatment goals. The payload cites Table 16 for the strata and Figure 9 for the grade, not this section, which is the sentence the standing rests on): “For risk stratification at diagnosis, use of the three-strata model is recommended taking into account as many factors as possible (Table 16), with a strong emphasis on disease type, WHO-FC, 6MWD, BNP/NT-proBNP, and haemodynamics.”

**Predicts**

- `mean_stratum_grade` — Mean grade of the graded Table 16 variables: death from any cause, 1 year, points; higher is worse
- `estimated_1y_mortality_pct` — Estimated 1-year mortality: death from any cause, 1 year, percent; higher is worse

**Developed in** — Kylhammar D, Kjellström B, Hjalmarsson C, et al. A comprehensive risk stratification at early follow-up determines prognosis in pulmonary arterial hypertension. Eur Heart J 2018;39(47):4175-4181. doi:10.1093/eurheartj/ehx257. PMID 28575277.

**Guideline sources** — Table 16 (definition, band source); Figure 9 (recommendation, graded action).

**Bands**

| Measure | Run ladder |
|---|---|
| `mean_stratum_grade` | `low` < 1.5, `intermediate` 1.5–< 2.5, `high` ≥ 2.5 |
| `estimated_1y_mortality_pct` | `low` < 5, `intermediate` 5–< 20.1, `high` ≥ 20.1 |

Band provenance, as verified: partially - the three mortality strata and every row cut-off are printed verbatim in Table 16 (the code's high floor 20.1 is how >20% is encoded, so a 20.0% reading stays intermediate, as printed); the mean-of-grades ladder is NOT printed in Table 16, which has no points column at all. Of its floors, 1.5 matches the printed SPAHR 'low-intermediate, 1.5-1.99' cut-off, but the >= 2.5 high floor is not printed anywhere in ehac237 (the printed high-intermediate band is 2.0-2.49).

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `mean_stratum_grade` | ≥ 2.5 | initial endothelin receptor antagonist plus phosphodiesterase-5 inhibitor and intravenous/subcutaneous prostacyclin analogue | Class IIa | Figure 9 |

**Inputs** — 0 required, 26 optional

Required: none — every input may be omitted, and the model's own validation decides when the call is unusable

| Optional input | If omitted |
|---|---|
| `biomarkers_grade` | **omitted** from the model; no value substituted |
| `bnp_ng_l` | **conditionally required** — omitting it is a validation error |
| `cardiac_index_l_min_m2` | **omitted** from the model; no value substituted |
| `cath_svi_ml_m2` | **omitted** from the model; no value substituted |
| `cmri_grade` | **omitted** from the model; no value substituted |
| `cmri_rvef_pct` | **omitted** from the model; no value substituted |
| `cmri_rvesvi_ml_m2` | **omitted** from the model; no value substituted |
| `cmri_svi_ml_m2` | **omitted** from the model; no value substituted |
| `cpet_grade` | **omitted** from the model; no value substituted |
| `echo_pericardial_effusion` | **omitted** from the model; no value substituted |
| `echo_ra_area_cm2` | **omitted** from the model; no value substituted |
| `echo_tapse_over_spap_mm_mmhg` | **omitted** from the model; no value substituted |
| `echocardiography_grade` | **omitted** from the model; no value substituted |
| `haemodynamics_grade` | **omitted** from the model; no value substituted |
| `nt_probnp_ng_l` | **omitted** from the model; no value substituted |
| `peak_vo2_ml_kg_min` | **omitted** from the model; no value substituted |
| `peak_vo2_pct_predicted` | **omitted** from the model; no value substituted |
| `progression_of_symptoms_grade` | **omitted** from the model; no value substituted |
| `rap_mmhg` | **omitted** from the model; no value substituted |
| `signs_of_right_hf_grade` | **omitted** from the model; no value substituted |
| `six_minute_walk_distance_m` | **conditionally required** — omitting it is a validation error |
| `svo2_pct` | **omitted** from the model; no value substituted |
| `syncope_grade` | **omitted** from the model; no value substituted |
| `ve_vco2_slope` | **omitted** from the model; no value substituted |
| `who_functional_class` | **conditionally required** — omitting it is a validation error |
| `who_functional_class_grade` | **omitted** from the model; no value substituted |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `clinician_override`; `key_variables_not_graded`; `predictor_ignored`. `core/warning_codes.py` registers what each code means.

---

### Four-strata risk

*the ESC/ERS simplified four-strata tool, derived as COMPERA 2.0* — module `pah_risk_4strata`.

**ESC standing** — **recommended** in *2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension* (2022): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (section prose — Section 6.2.7. Comprehensive prognostic evaluation, risk assessment, and treatment goals. The payload cites Table 18 for the strata and Figure 9 for the grade, not this section, which is the sentence the standing rests on): “At follow-up, the four-strata model (Table 18) is recommended as a basic risk-stratification tool, but additional variables should be considered as needed, especially right heart imaging and haemodynamics.”

**Predicts**

- `mean_stratum_grade` — Mean grade of the three Table 18 variables, rounded to the nearest integer: death from any cause, 1 year, points; higher is worse
- `estimated_1y_mortality_pct` — Estimated 1-year mortality: death from any cause, 1 year, percent; higher is worse

**Developed in** — Hoeper MM, Pausch C, Olsson KM, et al. COMPERA 2.0: a refined four-stratum risk assessment model for pulmonary arterial hypertension. Eur Respir J 2022;60(1):2100711. doi:10.1183/13993003.02311-2021. PMID 34737226.

**Guideline sources** — Table 18 (definition, band source); Section 6.2.7. Comprehensive prognostic evaluation, risk assessment, and treatment goals (band source); Figure 9 (recommendation, graded action); Table 20 (graded action).

**Bands**

| Measure | Run ladder |
|---|---|
| `mean_stratum_grade` | `low` < 2, `intermediate_low` 2–< 3, `intermediate_high` 3–< 4, `high` ≥ 4 |
| `estimated_1y_mortality_pct` | *no band ladder applies to this measure* |

Band provenance, as verified: partially - the four strata, their point values and the WHO-FC / 6MWD / BNP cut-offs are printed in Table 18, but Table 18 prints no mortality bands; the observed 1-year mortality ranges (0-3%, 2-7%, 9-19%, >20%) are printed in section 6.2.7 prose (Section 6.2.7. Comprehensive prognostic evaluation, risk assessment, and treatment goals in the 2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension), and the decimal sub-bands in the description (1.5-2.49, 2.5-3.49, >=3.5) are not printed in ehac237 at all.

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `mean_stratum_grade` | ≥ 3 | add an intravenous or subcutaneous prostacyclin analogue and/or evaluate for lung transplantation | Class IIa | Figure 9 |
| `mean_stratum_grade` | ≥ 4 | listing for lung transplantation | ungraded | Table 20 |

**Inputs** — 2 required, 2 optional

Required: `who_functional_class`, `six_minute_walk_distance_m`

| Optional input | If omitted |
|---|---|
| `bnp_ng_l` | **conditionally required** — omitting it is a validation error |
| `nt_probnp_ng_l` | **omitted** from the model; no value substituted |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `cut_off_provenance`; `guideline_gap`. `core/warning_codes.py` registers what each code means.

---

### REVEAL 2.0

*Registry to Evaluate Early and Long-term PAH Disease Management risk score* — module `reveal2`.

**ESC standing** — **named** in *2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension* (2022): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (section prose — Section 6.2.7. Comprehensive prognostic evaluation, risk assessment, and treatment goals; Table 20 prints the instrument's two act thresholds, not this sentence): “Other risk-stratification tools have been developed from the US REVEAL, including the REVEAL 2.0 risk score calculator, and an abridged version (REVEAL Lite 2).”

**Predicts**

- `pah_mortality_points` — REVEAL 2.0 PAH risk points: death from any cause, 1 year, points; higher is worse

**Developed in** — Benza RL, et al. Predicting survival in patients with pulmonary arterial hypertension: the REVEAL risk score calculator 2.0. Chest 2019;156(2):323-337. PMID 30772387.

**Guideline sources** — Section 6.2.7. Comprehensive prognostic evaluation, risk assessment, and treatment goals (definition, recommendation); Table 20 (recommendation, graded action).

**Bands**

| Measure | Run ladder |
|---|---|
| `pah_mortality_points` | `low` < 7, `intermediate` 7–< 9, `high` ≥ 9 |

Band provenance, as verified: partially - the guideline prints two REVEAL thresholds (> 7 referral, > 10 listing), which the code's >= 8 and >= 11 integer rungs encode correctly; the 7 / 9 band split itself is the score's own published categories and is not printed in ehac237.

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `pah_mortality_points` | ≥ 8 | referral for lung transplantation | ungraded | Table 20 |
| `pah_mortality_points` | ≥ 11 | listing for lung transplantation | ungraded | Table 20 |

**Inputs** — 13 required, 2 optional

Required: `who_group1_subgroup`, `age`, `sex`, `renal_insufficiency`, `nyha_class`, `systolic_bp`, `heart_rate`, `hospitalization_in_6mo`, `six_minute_walk_distance`, `pericardial_effusion`, `dlco_predicted`, `mrap_gt_20`, `pvr_lt_5`

| Optional input | If omitted |
|---|---|
| `bnp_level` | **omitted** from the model; no value substituted |
| `nt_probnp_level` | **omitted** from the model; no value substituted — changes `pah_mortality_points` |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `guideline_gap`. `core/warning_codes.py` registers what each code means.

---

### REVEAL Lite 2

*the abridged REVEAL model* — module `reveal2_lite`.

**ESC standing** — **mentioned** in *2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension* (2022): the instrument appears in section prose only.
The guideline's words (section prose): “REVEAL Lite 2 provides accurate prediction when one key variable (WHO-FC, 6MWD, or BNP/NT-proBNP) is unavailable, but is no longer accurate when two of these variables are missing.”

**Predicts**

- `pah_mortality_points` — REVEAL Lite 2 PAH risk points: death from any cause, 1 year, points; higher is worse

**Developed in** — Benza RL, Kanwar MK, Raina A, et al. Development and validation of an abridged version of the REVEAL 2.0 risk score calculator, REVEAL Lite 2, for use in patients with pulmonary arterial hypertension. Chest 2021;159(1):337-346. doi:10.1016/j.chest.2020.08.2069. PMID 32882243.

**Guideline sources** — Section 6.2.7. Comprehensive prognostic evaluation, risk assessment, and treatment goals (definition, recommendation); Section 6.2.7. Comprehensive prognostic evaluation, risk assessment, and treatment goals (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `pah_mortality_points` | `low` < 6, `intermediate` 6–< 8, `high` ≥ 8 |

Band provenance, as verified: not printed - no REVEAL Lite 2 category boundaries or thresholds appear in ehac237; the 6 / 8 split comes from the tool's own publication.

**Inputs** — 5 required, 2 optional

Required: `six_minute_walk_distance`, `nyha_class`, `systolic_bp`, `heart_rate`, `renal_insufficiency`

| Optional input | If omitted |
|---|---|
| `bnp_level` | **omitted** from the model; no value substituted — changes `pah_mortality_points` |
| `nt_probnp_level` | **omitted** from the model; no value substituted |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `guideline_gap`. `core/warning_codes.py` registers what each code means.

---

## Primary prevention and absolute risk

### SCORE2

*Systematic COronary Risk Evaluation 2* — module `score2`.

**ESC standing** — **recommended** in *2021 ESC Guidelines on cardiovascular disease prevention in clinical practice* (2021): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row): “In apparently healthy people <70 years without established ASCVD, DM, CKD, genetic/rarer lipid or BP disorders, estimation of 10-year fatal and non-fatal CVD risk with SCORE2 is recommended.” — **Class I, Level B**

**Predicts**

- `cvd_risk_10y` — 10-year risk of fatal and non-fatal atherothrombotic CVD: fatal and non-fatal cardiovascular disease, 10 years, percent; higher is worse

**Developed in** — SCORE2 Working Group and ESC Cardiovascular Risk Collaboration. SCORE2 risk prediction algorithms: new models to estimate 10-year risk of cardiovascular disease in Europe. Eur Heart J 2021;42(25):2439-2454. doi:10.1093/eurheartj/ehab309. PMID 34120177.

**Guideline sources** — Section 3.2.3. Cardiovascular disease risk classification (definition); Table 5 (band source); Table 23 (recommendation, graded action).

**Bands**

| Measure | Run ladder |
|---|---|
| `cvd_risk_10y` ← `under_50` | `low_to_moderate` < 2.5, `high` 2.5–< 7.5, `very_high` ≥ 7.5 |
| `cvd_risk_10y` ← `age_50_69` | `low_to_moderate` < 5, `high` 5–< 10, `very_high` ≥ 10 |

Band provenance, as verified: printed (code's score2 buckets reproduce the <50 and 50-69 rows exactly; the >=70 row of the same table is carried by the score2 op calculator).

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `cvd_risk_10y` ← `under_50` | ≥ 2.5 | treatment of ASCVD risk factors should be considered, taking risk modifiers, lifetime risk, treatment benefit and patient preferences into account | Class IIa, Level C | Table 23 (Recommendations for CVD risk estimation) |
| `cvd_risk_10y` ← `under_50` | ≥ 7.5 | treatment of ASCVD risk factors is recommended | Class I, Level C | Table 23 (Recommendations for CVD risk estimation) |
| `cvd_risk_10y` ← `age_50_69` | ≥ 5 | treatment of ASCVD risk factors should be considered, taking risk modifiers, lifetime risk, treatment benefit and patient preferences into account | Class IIa, Level C | Table 23 (Recommendations for CVD risk estimation) |
| `cvd_risk_10y` ← `age_50_69` | ≥ 10 | treatment of ASCVD risk factors is recommended | Class I, Level C | Table 23 (Recommendations for CVD risk estimation) |

**Inputs** — 7 required, none optional

Required: `age`, `sex`, `smoking`, `sbp`, `total_cholesterol`, `hdl_cholesterol`, `region`

**Standing warnings** — none: no call the test suite makes to this module discloses anything.

---

### SCORE2-OP

*SCORE2 for older persons (70–89 years)* — module `score2_op`.

**ESC standing** — **recommended** in *2021 ESC Guidelines on cardiovascular disease prevention in clinical practice* (2021): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row): “In apparently healthy people >=70 years without established ASCVD, DM, CKD, genetic/rarer lipid or BP disorders, estimation of 10-year fatal and non-fatal CVD risk with SCORE2-OP is recommended.” — **Class I, Level B**

**Predicts**

- `cvd_risk_10y` — 10-year risk of fatal and non-fatal atherothrombotic CVD: fatal and non-fatal cardiovascular disease, 10 years, percent; higher is worse

**Developed in** — SCORE2-OP Working Group and ESC Cardiovascular Risk Collaboration. SCORE2-OP risk prediction algorithms: estimating incident cardiovascular event risk in individuals aged 70-89 years in Europe. Eur Heart J 2021;42(25):2455-2467. doi:10.1093/eurheartj/ehab312. PMID 34120185.

**Guideline sources** — Section 3.2.3. Cardiovascular disease risk classification (definition); Table 5 (band source); Table 23 (recommendation, graded action).

**Bands**

| Measure | Run ladder |
|---|---|
| `cvd_risk_10y` | `low_to_moderate` < 7.5, `high` 7.5–< 15, `very_high` ≥ 15 |

Band provenance, as verified: printed - code's 7.5 / 15 cut-offs match the >=70-years row of Table 5 and the parenthetical thresholds in Table 23 rows 6-7.

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `cvd_risk_10y` | ≥ 7.5 | treatment of ASCVD risk factors should be considered | Class IIa, Level C | Table 23 (Recommendations for CVD risk estimation) |
| `cvd_risk_10y` | ≥ 15 | treatment of ASCVD risk factors is recommended | Class I, Level C | Table 23 (Recommendations for CVD risk estimation) |

**Inputs** — 8 required, none optional

Required: `age`, `sex`, `diabetes`, `smoking`, `sbp`, `total_cholesterol`, `hdl_cholesterol`, `region`

**Standing warnings** — which appear depends on the input. The ones this module can emit: `saturation_risk`. `core/warning_codes.py` registers what each code means.

---

### SCORE2-Diabetes

*SCORE2 adapted to type 2 diabetes* — module `score2_diabetes`.

**ESC standing** — **recommended** in *2023 ESC Guidelines for the management of cardiovascular disease in patients with diabetes* (2023): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row (summary 'what to do' table; the row is NOT in the inline Recommendation Table 2 for the section body, Recommendation Table 2 (Recommendations for assessing cardiovascular risk in patients with type 2 diabetes)): “In patients with T2DM without symptomatic ASCVD or severe TOD, it is recommended to estimate 10-year CVD risk via SCORE2-Diabetes.” — **Class I, Level B**
Grades present in the cited text but keyed to something other than this score's output: Class I, Level B.

**Predicts**

- `cvd_risk_10y` — 10-year risk of fatal and non-fatal atherothrombotic CVD: fatal and non-fatal cardiovascular disease, 10 years, percent; higher is worse

**Developed in** — SCORE2-Diabetes Working Group and the ESC Cardiovascular Risk Collaboration. SCORE2-Diabetes: 10-year cardiovascular risk estimation in type 2 diabetes: a co-authored clinical practice guideline of the ESC and the EASD. Eur Heart J 2023;44(28):2544-2556. doi:10.1093/eurheartj/ehad260. PMID 37247330.

**Guideline sources** — Section 4.1.2. SCORE2-Diabetes: estimating 10-year cardiovascular disease risk (definition); Table 7 (band source); Table 12 (recommendation); Recommendation Table 2 (recommendation); Recommendation Table 7 [ehag098] (recommendation); Section 4.1.2. SCORE2-Diabetes: estimating 10-year cardiovascular disease risk (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `cvd_risk_10y` | `low` < 5, `moderate` 5–< 10, `high` 10–< 20, `very_high` ≥ 20 |

Band provenance, as verified: printed - code's 5/10/20 cut-offs match Table 7 exactly (the guideline additionally folds ASCVD/severe-TOD patients into the very-high category).

**Inputs** — 10 required, 1 optional

Required: `age`, `sex`, `diabetes`, `smoking`, `sbp`, `total_cholesterol`, `hdl_cholesterol`, `hba1c`, `egfr`, `region`

| Optional input | If omitted |
|---|---|
| `age_diabetes_diagnosis` | **conditionally required** — omitting it is a validation error |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `predictor_ignored`; `saturation_risk`. `core/warning_codes.py` registers what each code means.

---

### SCORE2-HF

*10- and 30-year heart-failure risk from SCORE2 variables* — module `score2_hf`.

**ESC standing** — **named** in *2026 ESC Guidelines for the management of heart failure* (2026): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (section prose (ungraded); also a named row, ungraded, in Table 4): “The American Heart Association (AHA) PREVENT-HF risk score and the ESC SCORE2-HF were both derived to estimate risk in people without pre-existing HF over a 10-and 30-year horizon.”

**Predicts**

- `hf_risk_10y` — 10-year risk of incident heart failure: new heart failure, 10 years, percent; higher is worse
- `hf_risk_30y` — 30-year risk of incident heart failure: new heart failure, 30 years, percent; higher is worse

**Developed in** — SCORE2-HF Writing Group and European Society of Cardiology's Cardiovascular Risk Collaboration. Prediction of incident heart failure in individuals without prior cardiovascular disease: the SCORE2-HF risk model. Eur Heart J 2026;47(34):4758-4772. doi:10.1093/eurheartj/ehag154. PMID 41810943, PMC13549722.

**Guideline sources** — Section 4.1.2. Risk scores for individuals without heart failure (definition, recommendation); Table 4 [ehag098] (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `hf_risk_10y` | *no bands published by any cited node*: neither the SCORE2-HF publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_risk_30y` | *no bands published by any cited node*: neither the SCORE2-HF publication nor the 2026 ESC HF / CKD guidelines define cut-offs |

Band provenance, as verified: not printed (no bands); the code's do-not-sum wording mirrors the printed T4 footnote.

**Inputs** — 9 required, 2 optional

Required: `age`, `sex`, `systolic_bp`, `bmi`, `current_smoking`, `antihypertensive_medication`, `egfr`, `diabetes`, `region`

| Optional input | If omitted |
|---|---|
| `age_at_diabetes_diagnosis` | **omitted** from the model; no value substituted |
| `hba1c` | **omitted** from the model; no value substituted |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `do_not_sum_with_score2_cvd`; `no_published_risk_categories`; `predictor_ignored`; `value_not_available`. `core/warning_codes.py` registers what each code means.

---

### SMART

*Second Manifestations of ARTerial disease risk score* — module `smart`.

**ESC standing** — **mentioned** in *2021 ESC Guidelines on cardiovascular disease prevention in clinical practice* (2021): the instrument appears in section prose only.
The guideline's words (section prose): “Risk stratification tools for secondary prevention include the SMART (Secondary Manifestations of Arterial Disease) risk score (available in the ESC CVD Risk app) for estimating 10-year residual CVD risk in patients with stable ASCVD, defined as CAD, PAD, or cerebrovascular disease”

**Predicts**

- `ascvd_risk_10y` — 10-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 10 years, percent; higher is worse

**Developed in** — Dorresteijn JA, Visseren FL, Wassink AM, et al. Development and validation of a prediction rule for recurrent vascular events based on a cohort study of patients with arterial disease: the SMART risk score. Heart 2013;99(12):866-872. doi:10.1136/heartjnl-2013-303640. PMID 23574971.

**Guideline sources** — Section 3.2.3. Cardiovascular disease risk classification (definition, recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `ascvd_risk_10y` | *no bands published by any cited node*: the original SMART publication provides no risk-category thresholds, and the 2021 ESC CVD prevention guideline references the score without stratifying it |

Band provenance, as verified: not printed - consistent with the code's no-bands stance.

**Inputs** — 14 required, none optional

Required: `age`, `sex`, `diabetes`, `current_smoking`, `systolic_bp`, `total_cholesterol`, `hdl_cholesterol`, `hscrp`, `egfr`, `years_since_first_event`, `cad`, `cevd`, `aaa`, `pad`

**Standing warnings** — which appear depends on the input. The ones this module can emit: `no_published_risk_categories`; `saturation_risk`. `core/warning_codes.py` registers what each code means.

---

### SMART2

*the updated SMART score for recurrent vascular events* — module `smart2`.

**ESC standing** — **recommended** in *2026 ESC Guidelines for the management of cardiovascular disease and chronic kidney disease* (2026): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row): “When an accurate estimation of an individual's absolute risk is required, the use of the SMART2 risk score is recommended in patients who have CKD and pre-existing atherosclerotic vascular disease to estimate the risk of recurrent vascular events.” — **Class I, Level B**
Grades present in the cited text but keyed to something other than this score's output: Class I, Level B.

**Predicts**

- `ascvd_risk_1y` — 1-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 1 year, percent; higher is worse
- `ascvd_risk_2y` — 2-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 2y, percent; higher is worse
- `ascvd_risk_3y` — 3-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 3 years, percent; higher is worse
- `ascvd_risk_4y` — 4-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 4y, percent; higher is worse
- `ascvd_risk_5y` — 5-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 5 years, percent; higher is worse
- `ascvd_risk_6y` — 6-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 6y, percent; higher is worse
- `ascvd_risk_7y` — 7-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 7y, percent; higher is worse
- `ascvd_risk_8y` — 8-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 8y, percent; higher is worse
- `ascvd_risk_9y` — 9-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 9y, percent; higher is worse
- `ascvd_risk_10y` — 10-year risk of a recurrent atherosclerotic cardiovascular event: a recurrent atherosclerotic event, 10 years, percent; higher is worse

**Developed in** — Hageman SHJ, McKay AJ, Ueda P, et al. Estimation of recurrent atherosclerotic cardiovascular event risk in patients with established cardiovascular disease: the updated SMART2 algorithm. Eur Heart J 2022;43(18):1715-1727. doi:10.1093/eurheartj/ehac056.

**Guideline sources** — Table 4 (definition); Recommendation Table 7 (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `ascvd_risk_1y` | *no bands published by any cited node*: neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines risk categories for this score; the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata |
| `ascvd_risk_2y` | *no bands published by any cited node*: neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines risk categories for this score; the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata |
| `ascvd_risk_3y` | *no bands published by any cited node*: neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines risk categories for this score; the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata |
| `ascvd_risk_4y` | *no bands published by any cited node*: neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines risk categories for this score; the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata |
| `ascvd_risk_5y` | *no bands published by any cited node*: neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines risk categories for this score; the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata |
| `ascvd_risk_6y` | *no bands published by any cited node*: neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines risk categories for this score; the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata |
| `ascvd_risk_7y` | *no bands published by any cited node*: neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines risk categories for this score; the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata |
| `ascvd_risk_8y` | *no bands published by any cited node*: neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines risk categories for this score; the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata |
| `ascvd_risk_9y` | *no bands published by any cited node*: neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines risk categories for this score; the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata |
| `ascvd_risk_10y` | *no bands published by any cited node*: neither the SMART2 publication nor the 2026 ESC/ERA CKD guideline defines risk categories for this score; the paper reports decision-curve net benefit at treatment decision thresholds of 15-30% but publishes no strata |

Band provenance, as verified: not printed - consistent with the code's no-bands stance.

**Inputs** — 15 required, 1 optional

Required: `age`, `sex`, `aspirin`, `current_smoking`, `diabetes`, `systolic_bp`, `non_hdl_c`, `egfr`, `hscrp`, `years_since_ascvd`, `cad`, `cevd`, `pad`, `aaa`, `region`

| Optional input | If omitted |
|---|---|
| `years` | **defaulted** to `10` |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `no_published_risk_categories`; `saturation_risk`. `core/warning_codes.py` registers what each code means.

---

### SMART2-HF

*heart-failure risk in patients with atherosclerotic disease, from SMART2 variables* — module `smart2_hf`.

**ESC standing** — **named** in *2026 ESC Guidelines for the management of heart failure* (2026): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (section prose (ungraded 'may be considered'); the score is also a named row, ungraded, in Table 4): “To assist in more individualized HF risk estimation, the use of risk scores may be considered. ... The ESC SMART2-HF risk score was derived to estimate 10-year risk of HF in people with pre-existing ASCVD.”

**Predicts**

- `hf_risk_10y` — 10-year risk of incident heart failure: new heart failure, 10 years, percent; higher is worse
- `hf_risk_lifetime` — Lifetime risk of incident heart failure, to age 90: new heart failure, lifetime, percent; higher is worse
- `competing_non_hf_death_10y` — Competing non-HF death risk over 10 years: death not attributable to heart failure, 10 years, percent; higher is worse
- `hf_free_life_expectancy` — Age at which predicted heart failure-free survival falls below 50%: new heart failure, no horizon (a point score), years; higher is better

**Developed in** — Reitsma TH, Lim CE, Gynnild MN, Kaptoge S, Loo L, Holtrop J, et al; UCC-SMART study group & the ESC Cardiovascular Risk Collaboration. Prediction of incident heart failure in established atherosclerotic cardiovascular disease: the SMART2-HF model. Eur Heart J 2026;47(34):4743-4757. doi:10.1093/eurheartj/ehag153. PMID 41810961, PMC13549727.

**Guideline sources** — Section 4.1.2. Risk scores for individuals without heart failure (definition, recommendation); Table 4 [ehag098] (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `hf_risk_10y` | *no bands published by any cited node*: neither the SMART2-HF publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_risk_lifetime` | *no bands published by any cited node*: neither the SMART2-HF publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `competing_non_hf_death_10y` | *no band ladder applies to this measure* |
| `hf_free_life_expectancy` | *no band ladder applies to this measure* |

Band provenance, as verified: not printed (no risk bands anywhere); the code's T4-based population/age/do-not-sum claims match the printed table and footnote.

**Inputs** — 15 required, 2 optional

Required: `age`, `sex`, `years_since_ascvd`, `cad`, `cevd`, `pad`, `aaa`, `atrial_fibrillation`, `diabetes`, `current_smoking`, `systolic_bp`, `bmi`, `egfr`, `non_hdl_c`, `region`

| Optional input | If omitted |
|---|---|
| `hscrp` | **defaulted** to `2.0` — changes `competing_non_hf_death_10y`, `hf_free_life_expectancy`, `hf_risk_10y`, `hf_risk_lifetime` |
| `years` | **defaulted** to `10` |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `do_not_sum_with_score2_cvd`; `extrapolated_predictor`; `lifetable_interval_clamped`; `median_age_censored`; `no_published_risk_categories`. `core/warning_codes.py` registers what each code means.

---

### PREVENT

*AHA Predicting Risk of cardiovascular disease EVENTs base equations* — module `prevent_cvd_base10y`.

**ESC standing** — **absent** no ESC guideline declares it: named searches across every loaded episode returned nothing for this instrument.
The nearest text in the corpus, about a different instrument (section prose): “The American Heart Association (AHA) PREVENT-HF risk score and the ESC SCORE2-HF were both derived to estimate risk in people without pre-existing HF over a 10-and 30-year horizon.”

**Predicts**

- `total_cvd_risk_10y` — 10-year risk of total cardiovascular disease: total cardiovascular disease, 10 years, percent; higher is worse
- `ascvd_risk_10y` — 10-year risk of atherosclerotic cardiovascular disease: atherosclerotic cardiovascular disease, 10 years, percent; higher is worse
- `heart_failure_risk_10y` — 10-year risk of heart failure: heart failure, 10 years, percent; higher is worse
- `chd_risk_10y` — 10-year risk of coronary heart disease: coronary heart disease, 10 years, percent; higher is worse
- `stroke_risk_10y` — 10-year risk of stroke: stroke, 10 years, percent; higher is worse

**Developed in** — Khan SS, Matsushita K, Sang Y, et al. Development and validation of the American Heart Association's PREVENT equations. Circulation 2024;149(6):430-449. doi:10.1161/CIRCULATIONAHA.123.067626. PMID 37947085.

**Guideline sources** — Section 4.1.2. Risk scores for individuals without heart failure [ehag100] (band source, recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `total_cvd_risk_10y` | *no bands published by any cited node*: the PREVENT base equations publish 10-year risk categories for ASCVD only; no categories are published for total CVD, heart failure, CHD or stroke |
| `ascvd_risk_10y` | `low` < 3, `borderline` 3–< 5, `intermediate` 5–< 10, `high` ≥ 10 |
| `heart_failure_risk_10y` | *no bands published by any cited node*: the PREVENT base equations publish 10-year risk categories for ASCVD only; no categories are published for total CVD, heart failure, CHD or stroke |
| `chd_risk_10y` | *no bands published by any cited node*: the PREVENT base equations publish 10-year risk categories for ASCVD only; no categories are published for total CVD, heart failure, CHD or stroke |
| `stroke_risk_10y` | *no bands published by any cited node*: the PREVENT base equations publish 10-year risk categories for ASCVD only; no categories are published for total CVD, heart failure, CHD or stroke |

Band provenance, as verified: not printed - the 3% / 5% / 10% ASCVD rungs have no ESC source in any of the 42 episodes.

**Inputs** — 11 required, 2 optional

Required: `age`, `sex`, `sbp`, `bp_tx`, `total_c`, `hdl_c`, `statin`, `dm`, `smoking`, `egfr`, `bmi`

| Optional input | If omitted |
|---|---|
| `chol_unit` | **defaulted** to `mg/dl` |
| `outcome` | **defaulted** to `total_cvd` |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `no_esc_anchor`; `no_published_risk_categories`. `core/warning_codes.py` registers what each code means.

---

### QRISK3

*QRISK3 10-year cardiovascular risk score (United Kingdom)* — module `qrisk3`.

**ESC standing** — **mentioned** in *2021 ESC Guidelines on cardiovascular disease prevention in clinical practice (with representatives of the ESC and 12 medical societies; special contribution EAPC)* (2021): the instrument appears in section prose only. The module declares no ESC guideline of its own — `guideline.episode` is null and the payload says so — so this is where the corpus mentions it, not a recommendation the package claims.
The guideline's words (section prose): “The most contemporary relevant data come from the QRISK3 findings in the UK, although this focuses on a wider range of CVD outcomes and not simply on CVD mortality.”

**Predicts**

- `cvd_risk_10y` — 10-year risk of cardiovascular disease: cardiovascular disease, 10 years, percent; higher is worse

**Developed in** — Hippisley-Cox J, Coupland C, Brindle P. Development and validation of QRISK3 risk prediction algorithms to estimate future risk of cardiovascular disease: prospective cohort study. BMJ 2017;357:j2099. doi:10.1136/bmj.j2099. PMID 28536104.

**Guideline sources** — Section 3.3.2. Ethnicity [ehab484] (band source, recommendation); Table 5 [ehab484] (band source).

**Bands**

| Measure | Run ladder |
|---|---|
| `cvd_risk_10y` | `low` < 5, `moderate` 5–< 10, `high` ≥ 10 |

Band provenance, as verified: not printed - the coincidence at 5% and 10% is real for the 50-69 year SCORE2 row, but those bands belong to SCORE2/SCORE2-OP (and the <50 and >=70 rows use 2.5/7.5% and 7.5/15%), so a QRISK3 total must never be read against them.

**Inputs** — 20 required, 1 optional

Required: `age`, `sex`, `bmi`, `cholesterol_hdl_ratio`, `systolic_bp`, `systolic_bp_std`, `townsend_score`, `smoking_status`, `ethnicity`, `atrial_fibrillation`, `atypical_antipsychotic`, `corticosteroids`, `chronic_kidney_disease`, `erectile_dysfunction`, `family_history_cvd`, `migraine`, `rheumatoid_arthritis`, `severe_mental_illness`, `systemic_lupus_erythematosus`, `treated_hypertension`

| Optional input | If omitted |
|---|---|
| `diabetes_status` | **defaulted** to `none` |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `no_esc_anchor`; `saturation_risk`. `core/warning_codes.py` registers what each code means.

---

### Framingham general CVD

*the Framingham Heart Study general cardiovascular risk profile* — module `framingham_hard_chd`.

**ESC standing** — **mentioned** in *2018 ESC/ESH Guidelines for the management of arterial hypertension (the only episode that prints a Framingham threshold)* (2018): the instrument appears in section prose only. The module declares no ESC guideline of its own — `guideline.episode` is null and the payload says so — so this is where the corpus mentions it, not a recommendation the package claims.
The guideline's words (section prose): “Resistant hypertension is associated with older age (especially >75 years), ... and a Framingham 10 year coronary risk score >20%.”

**Predicts**

- `hard_chd_risk_10y` — 10-year risk of hard coronary heart disease: hard coronary heart disease, 10 years, percent; higher is worse

**Developed in** — D'Agostino RB Sr, Vasan RS, Pencina MJ, et al. General cardiovascular risk profile for use in primary care: the Framingham Heart Study. Circulation 2008;117(6):743-753. doi:10.1161/CIRCULATIONAHA.107.699579. PMID 18212285.

**Guideline sources** — Section 8.1.2 Pseudo-resistant hypertension [ehy339] (band source); Section 4.2. Risk factors [ehae179] (band source).

**Bands**

| Measure | Run ladder |
|---|---|
| `hard_chd_risk_10y` | `low` < 10, `moderate` 10–< 20, `high` ≥ 20 |

Band provenance, as verified: not printed - the low/moderate/high 10% / 20% hard-CHD bands are not ESC text.

**Inputs** — 7 required, none optional

Required: `age`, `sex`, `smoker`, `total_cholesterol`, `hdl_cholesterol`, `systolic_bp`, `bp_medication`

**Standing warnings** — which appear depends on the input. The ones this module can emit: `no_esc_anchor`; `saturation_risk`. `core/warning_codes.py` registers what each code means.

---

## Heart-failure prognosis

### LIFE-HF

*Lille Heart Failure model* — module `life_hf`.

**ESC standing** — **mentioned** in *2026 ESC Guidelines for the management of heart failure* (2026): the instrument appears in section prose only.
The guideline's words (section prose): “the more recent ESC initiated LIFE-HF (HFrEF) and LIFE-Preserved (HFpEF) ... these risk scores may be helpful in identifying high-risk patients that may benefit from closer follow-up and to facilitate discussions around patient goals of care.”

**Predicts**

- `hf_hosp_or_death_risk_1y` — 1-year risk of heart failure hospitalization or death from any cause: heart-failure hospitalization or death, 1 year, percent; higher is worse
- `hf_hosp_or_death_risk_2y` — 2-year risk of heart failure hospitalization or death from any cause: heart-failure hospitalization or death, 2y, percent; higher is worse
- `hf_hosp_or_death_risk_3y` — 3-year risk of heart failure hospitalization or death from any cause: heart-failure hospitalization or death, 3 years, percent; higher is worse
- `hf_hosp_or_death_risk_4y` — 4-year risk of heart failure hospitalization or death from any cause: heart-failure hospitalization or death, 4y, percent; higher is worse
- `hf_hosp_or_death_risk_5y` — 5-year risk of heart failure hospitalization or death from any cause: heart-failure hospitalization or death, 5 years, percent; higher is worse
- `hf_hosp_or_death_risk_6y` — 6-year risk of heart failure hospitalization or death from any cause: heart-failure hospitalization or death, 6y, percent; higher is worse
- `hf_hosp_or_death_risk_7y` — 7-year risk of heart failure hospitalization or death from any cause: heart-failure hospitalization or death, 7y, percent; higher is worse
- `hf_hosp_or_death_risk_8y` — 8-year risk of heart failure hospitalization or death from any cause: heart-failure hospitalization or death, 8y, percent; higher is worse
- `hf_hosp_or_death_risk_9y` — 9-year risk of heart failure hospitalization or death from any cause: heart-failure hospitalization or death, 9y, percent; higher is worse
- `hf_hosp_or_death_risk_10y` — 10-year risk of heart failure hospitalization or death from any cause: heart-failure hospitalization or death, 10 years, percent; higher is worse
- `hf_hosp_or_death_risk_lifetime` — Lifetime risk of heart failure hospitalization or death from any cause, to age 95: heart-failure hospitalization or death, lifetime, percent; higher is worse
- `all_cause_death_risk_1y` — 1-year risk of death from any cause: death from any cause, 1 year, percent; higher is worse
- `all_cause_death_risk_2y` — 2-year risk of death from any cause: death from any cause, 2y, percent; higher is worse
- `all_cause_death_risk_3y` — 3-year risk of death from any cause: death from any cause, 3 years, percent; higher is worse
- `all_cause_death_risk_4y` — 4-year risk of death from any cause: death from any cause, 4y, percent; higher is worse
- `all_cause_death_risk_5y` — 5-year risk of death from any cause: death from any cause, 5 years, percent; higher is worse
- `all_cause_death_risk_6y` — 6-year risk of death from any cause: death from any cause, 6y, percent; higher is worse
- `all_cause_death_risk_7y` — 7-year risk of death from any cause: death from any cause, 7y, percent; higher is worse
- `all_cause_death_risk_8y` — 8-year risk of death from any cause: death from any cause, 8y, percent; higher is worse
- `all_cause_death_risk_9y` — 9-year risk of death from any cause: death from any cause, 9y, percent; higher is worse
- `all_cause_death_risk_10y` — 10-year risk of death from any cause: death from any cause, 10 years, percent; higher is worse
- `all_cause_death_risk_lifetime` — Lifetime risk of death from any cause, to age 95: death from any cause, lifetime, percent; higher is worse
- `hf_hosp_or_death_free_survival_2y` — 2-year probability of remaining free of heart failure hospitalization and of death: heart-failure hospitalization or death, 2y, percent; higher is better
- `overall_survival_2y` — Probability of being alive at 2 years: death from any cause, 2y, percent; higher is better
- `competing_non_cv_death_2y` — Competing non-cardiovascular death risk over 2 years: death from a non-cardiovascular cause, 2y, percent; higher is worse
- `cv_death_or_hfh_incidence_2y` — Cumulative incidence of cardiovascular death or first heart failure hospitalization over 2 years: cardiovascular death or heart-failure hospitalization, 2y, percent; higher is worse
- `hf_hosp_free_median_age` — Median age at which predicted heart failure hospitalization-free survival falls below 50%: heart-failure hospitalization or death, no horizon (a point score), years; higher is better
- `all_cause_median_survival_age` — Median age at which predicted overall survival falls below 50%: death from any cause, no horizon (a point score), years; higher is better
- `treatment_hazard_ratio` — Net hazard ratio applied to the cardiovascular functions: not an outcome: an input-derived total, no horizon (a point score), ratio; higher is worse

**Developed in** — Burger PM, Savarese G, Tromp J, et al. Personalized lifetime prediction of survival and treatment benefit in patients with heart failure with reduced ejection fraction: The LIFE-HF model. Eur J Heart Fail 2023;25:1962-1975. doi:10.1002/ejhf.3028. PMID 37691140.

**Guideline sources** — Section 4.3. Risk prediction in patients with established heart failure (definition, recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `hf_hosp_or_death_risk_1y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_risk_2y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_risk_3y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_risk_4y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_risk_5y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_risk_6y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_risk_7y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_risk_8y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_risk_9y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_risk_10y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_risk_lifetime` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_1y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_2y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_3y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_4y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_5y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_6y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_7y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_8y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_9y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_10y` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `all_cause_death_risk_lifetime` | *no bands published by any cited node*: neither the LIFE-HF publication nor the 2026 ESC HF guideline defines risk categories |
| `hf_hosp_or_death_free_survival_2y` | *no band ladder applies to this measure* |
| `overall_survival_2y` | *no band ladder applies to this measure* |
| `competing_non_cv_death_2y` | *no band ladder applies to this measure* |
| `cv_death_or_hfh_incidence_2y` | *no band ladder applies to this measure* |
| `hf_hosp_free_median_age` | *no band ladder applies to this measure* |
| `all_cause_median_survival_age` | *no band ladder applies to this measure* |
| `treatment_hazard_ratio` | *no band ladder applies to this measure* |

Band provenance, as verified: not printed - consistent with the code.

**Inputs** — 11 required, 8 optional

Required: `age`, `sex`, `lvef`, `nyha_class`, `prior_hf_hospitalization`, `diabetes`, `extracardiac_vascular_disease`, `systolic_bp`, `ntprobnp`, `egfr`, `region`

| Optional input | If omitted |
|---|---|
| `add_on_therapies` | **defaulted** to `[]` |
| `beta_blocker` | **defaulted** to `True` |
| `proposed_add_on_therapies` | **omitted** from the model; no value substituted |
| `proposed_beta_blocker` | **omitted** from the model; no value substituted |
| `proposed_raas_therapy` | **omitted** from the model; no value substituted |
| `raas_therapy` | **defaulted** to `acei_or_arb` |
| `trial_context` | **defaulted** to `False` |
| `years` | **defaulted** to `2` |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `counterfactual_method`; `do_not_sum_with_score2_cvd`; `no_published_risk_categories`; `value_not_available`. `core/warning_codes.py` registers what each code means.

---

### LIFE-Preserved

*the LIFE model for heart failure with a preserved ejection fraction* — module `life_preserved`.

**ESC standing** — **named** in *2026 ESC Guidelines for the management of heart failure* (2026): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (a column, not a sentence, of the score-overview grid — Table 4 (Scores for estimating risk of cardiovascular disease incorporating estimated glomerular filtration rate) in the 2026 CKD guideline; the grid is transposed, so the LIFE-Preserved column reads down through these rows. ehag100 sec 4.3 prose names it without a grade: 'these risk scores may be helpful in identifying high-risk patients that may benefit from closer follow-up' (Section 4.3. Risk prediction in patients with established heart failure in the 2026 ESC Guidelines for the management of heart failure)): “With pre-existing HFpEF \| LIFE-Preserved94 ... Age criteria: >=40 years ... Outcome: Any-year or lifetime risk of HF hospitalization or CV death”

**Predicts**

- `hf_hosp_or_cv_death_risk_1y` — 1-year risk of heart failure hospitalization or cardiovascular death: heart-failure hospitalization or cardiovascular death, 1 year, percent; higher is worse
- `hf_hosp_or_cv_death_risk_2y` — 2-year risk of heart failure hospitalization or cardiovascular death: heart-failure hospitalization or cardiovascular death, 2y, percent; higher is worse
- `hf_hosp_or_cv_death_risk_3y` — 3-year risk of heart failure hospitalization or cardiovascular death: heart-failure hospitalization or cardiovascular death, 3 years, percent; higher is worse
- `hf_hosp_or_cv_death_risk_4y` — 4-year risk of heart failure hospitalization or cardiovascular death: heart-failure hospitalization or cardiovascular death, 4y, percent; higher is worse
- `hf_hosp_or_cv_death_risk_5y` — 5-year risk of heart failure hospitalization or cardiovascular death: heart-failure hospitalization or cardiovascular death, 5 years, percent; higher is worse
- `hf_hosp_or_cv_death_risk_6y` — 6-year risk of heart failure hospitalization or cardiovascular death: heart-failure hospitalization or cardiovascular death, 6y, percent; higher is worse
- `hf_hosp_or_cv_death_risk_7y` — 7-year risk of heart failure hospitalization or cardiovascular death: heart-failure hospitalization or cardiovascular death, 7y, percent; higher is worse
- `hf_hosp_or_cv_death_risk_8y` — 8-year risk of heart failure hospitalization or cardiovascular death: heart-failure hospitalization or cardiovascular death, 8y, percent; higher is worse
- `hf_hosp_or_cv_death_risk_9y` — 9-year risk of heart failure hospitalization or cardiovascular death: heart-failure hospitalization or cardiovascular death, 9y, percent; higher is worse
- `hf_hosp_or_cv_death_risk_10y` — 10-year risk of heart failure hospitalization or cardiovascular death: heart-failure hospitalization or cardiovascular death, 10 years, percent; higher is worse
- `hf_hosp_or_cv_death_risk_lifetime` — Lifetime risk of heart failure hospitalization or cardiovascular death, to age 90: heart-failure hospitalization or cardiovascular death, lifetime, percent; higher is worse
- `competing_non_cv_death_2y` — Competing non-cardiovascular death risk over 2 years: death from a non-cardiovascular cause, 2y, percent; higher is worse
- `hf_hosp_free_life_expectancy` — Age at which predicted heart failure hospitalization-free survival falls below 50%: heart-failure hospitalization or cardiovascular death, no horizon (a point score), years; higher is better
- `treatment_hazard_ratio` — Net hazard ratio applied to the heart failure hospitalization or cardiovascular death function: not an outcome: an input-derived total, no horizon (a point score), ratio; higher is worse

**Developed in** — Reitsma TH, Savarese G, Kuzma L, Deo SV, Pennells L, Hageman SHJ, et al; CVD-COVID-UK/COVID-IMPACT Consortium & the ESC Cardiovascular Risk Collaboration. Risk prediction in patients with heart failure with preserved ejection fraction: the LIFE-Preserved model. Eur Heart J 2026;47(34):4773-4788. doi:10.1093/eurheartj/ehag182. PMID 41810940, PMC13549728.

**Guideline sources** — Section 4.3. Risk prediction in patients with established heart failure (definition, recommendation); Table 4 [ehag098] (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `hf_hosp_or_cv_death_risk_1y` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_hosp_or_cv_death_risk_2y` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_hosp_or_cv_death_risk_3y` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_hosp_or_cv_death_risk_4y` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_hosp_or_cv_death_risk_5y` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_hosp_or_cv_death_risk_6y` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_hosp_or_cv_death_risk_7y` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_hosp_or_cv_death_risk_8y` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_hosp_or_cv_death_risk_9y` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_hosp_or_cv_death_risk_10y` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `hf_hosp_or_cv_death_risk_lifetime` | *no bands published by any cited node*: neither the LIFE-Preserved publication nor the 2026 ESC HF / CKD guidelines define cut-offs |
| `competing_non_cv_death_2y` | *no band ladder applies to this measure* |
| `hf_hosp_free_life_expectancy` | *no band ladder applies to this measure* |
| `treatment_hazard_ratio` | *no band ladder applies to this measure* |

Band provenance, as verified: not printed - the code's population/age/do-not-sum claims match the printed T4 entry and footnote.

**Inputs** — 15 required, 3 optional

Required: `age`, `sex`, `lvef`, `diabetes`, `current_smoking`, `hf_hospitalization`, `copd`, `atrial_fibrillation`, `ischemic_heart_disease`, `nyha_class`, `ntprobnp`, `bmi`, `heart_rate`, `hemoglobin_mmol_l`, `egfr`

| Optional input | If omitted |
|---|---|
| `previously_reduced_lvef` | **defaulted** to `False` |
| `therapies` | **defaulted** to `[]` |
| `years` | **defaulted** to `2` |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `counterfactual_method`; `do_not_sum_with_score2_cvd`; `external_validation_gap`; `no_published_risk_categories`; `regimen_adjustment_applied`; `value_not_available`. `core/warning_codes.py` registers what each code means.

---

## Perioperative and surgical risk

### EuroSCORE II

*European Systematic Cardiac Risk Audit for mortality in cardiac operations* — module `euroscore_ii`.

**ESC standing** — **named** in *2025 ESC/EACTS Guidelines for the management of valvular heart disease* (2025): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (section prose — Section 5.2. Assessment of comorbidities and risk stratification, in the 2025 ESC/EACTS valvular guideline; the table footnote the bands come from is Recommendation Table 4's footnote ᴅ): “The European System for Cardiac Operative Risk Evaluation II (EuroSCORE II) … and the Society of Thoracic Surgeons predicted risk of mortality (STS-PROM) score … are the most commonly used scoring systems to estimate surgical risk.”
Grades present in the cited text but keyed to something other than this score's output: Class I, Level B.

**Predicts**

- `in_hospital_mortality_pct` — Risk of in-hospital mortality after major cardiac surgery: death during the hospital stay, during the hospital stay, percent; higher is worse

**Developed in** — Nashef SA, Roques F, Sharples LD, Nilsson J, Smith C, Goldstone AR, Lockowandt U. EuroSCORE II. Eur J Cardiothorac Surg 2012;41(4):734-744; discussion 744-745. doi:10.1093/ejcts/ezs043. PMID 22378855.

**Guideline sources** — Section 5.2. Assessment of comorbidities and risk stratification (definition); Recommendation Table 4 (band source, recommendation); Table 4 (band source, recommendation); Figure 4 [ehab395] (band source); Section 12.3.1 Aortic stenosis [ehab368] (band source); Section 4.4.4. Assessment of clinical risk and anatomical complexity [ehae177] (band source); Section 5.3.1 Criteria for decision-making [ehy394] (band source).

**Bands**

| Measure | Run ladder |
|---|---|
| `in_hospital_mortality_pct` | `low` < 4, `moderate` 4–< 8.01, `high` ≥ 8.01 |

Band provenance, as verified: partially - <4% is live in 2025 as a footnote defining 'low surgical risk' for both scores; >8% survives only in superseded 2021 text (the ehaf194 change table's 2021 column and ehab395 Figure 4); the 4-8% intermediate tier is printed for STS-PROM alone (ehae177), and the ladder's 8.01 is printed nowhere; the 2018 text expressly denies established EuroSCORE II cut-offs.

**Inputs** — 13 required, 5 optional

Required: `age`, `sex`, `nyha_class`, `ccs_class_4`, `iddm`, `extracardiac_arteriopathy`, `poor_mobility`, `previous_cardiac_surgery`, `chronic_lung_disease`, `active_endocarditis`, `critical_preoperative_state`, `recent_mi`, `surgery_on_thoracic_aorta`

| Optional input | If omitted |
|---|---|
| `lv_function` | **defaulted** to `good` |
| `pulmonary_hypertension` | **defaulted** to `none` |
| `renal_dysfunction` | **defaulted** to `cc_gt_85` |
| `urgency_of_procedure` | **defaulted** to `elective` |
| `weight_of_procedure` | **defaulted** to `isolated_non_cabg` |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `guideline_gap`; `saturation_risk`. `core/warning_codes.py` registers what each code means.

---

### RCRI

*Revised Cardiac Risk Index for major non-cardiac surgery* — module `rcri`.

**ESC standing** — **named** in *2022 ESC Guidelines on cardiovascular assessment and management of patients undergoing non-cardiac surgery* (2022): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (recommendation table row): “It is recommended to perform a pre-operative risk assessment, ideally at the same time as the NCS is proposed.” — **Class I, Level B**
Grades present in the cited text but keyed to something other than this score's output: Class I, Level B.

**Predicts**

- `rcri_points` — Revised Cardiac Risk Index points: myocardial infarction, cardiac arrest or death, 30 days, points; higher is worse
- `mace_risk_30d` — 30-day risk of myocardial infarction, cardiac arrest or death: myocardial infarction, cardiac arrest or death, 30 days, percent; higher is worse

**Developed in** — Lee TH, Marcantonio ER, Mangione CM, et al. Derivation and prospective validation of a simple index for prediction of cardiac risk of major noncardiac surgery. Circulation 1999;100(10):1043-1049. doi:10.1161/01.CIR.100.10.1043. PMID 10477528.

**Guideline sources** — Table 6 (definition); Recommendation Table 2 (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `rcri_points` | *no bands published by any cited node*: the 2022 ESC non-cardiac surgery Table 6 reports an event rate per score, not named strata. The rates behind this measure are Table 6's (score 1: 6.0%, score 2: 10.1%, score >=3: 15%, each with a confidence interval) plus the 4% for score 0, which only Section 4.1.1. General risk calculators in the 2022 ESC Guidelines on cardiovascular assessment and management of patients undergoing non-cardiac surgery prints: 'A score of 0 indicates a 4% risk of 30 day mortality, MI, or cardiac arrest; a score of 1 indicates a 6% risk; a score of 2, 10%; and a score of ≥3, 15%' |
| `mace_risk_30d` | *no bands published by any cited node*: the 2022 ESC non-cardiac surgery Table 6 reports an event rate per score, not named strata. The rates behind this measure are Table 6's (score 1: 6.0%, score 2: 10.1%, score >=3: 15%, each with a confidence interval) plus the 4% for score 0, which only Section 4.1.1. General risk calculators in the 2022 ESC Guidelines on cardiovascular assessment and management of patients undergoing non-cardiac surgery prints: 'A score of 0 indicates a 4% risk of 30 day mortality, MI, or cardiac arrest; a score of 1 indicates a 6% risk; a score of 2, 10%; and a score of ≥3, 15%' |

Band provenance, as verified: not printed as named strata - the guideline prints event rates per score, never a low/intermediate/high label for the RCRI. (Contrast: the AUB-HAS2 row of the same table does get named strata - 'Low risk (score 0-1) ... Intermediate risk (score 2-3) ... High risk (score >3)'.).

**Inputs** — 5 required, 2 optional

Required: `history_of_ischaemic_heart_disease`, `history_of_congestive_heart_failure`, `history_of_cerebrovascular_disease`, `insulin_treated_diabetes`, `surgery_category`

| Optional input | If omitted |
|---|---|
| `serum_creatinine_mg_dl` | **conditionally required** — omitting it is a validation error |
| `serum_creatinine_umol_l` | **omitted** from the model; no value substituted |

Every substitution is also reported per call in `variables[]`, with the raw value,
the value used, and prose saying what happened in between.

**Standing warnings** — which appear depends on the input. The ones this module can emit: `boundary_inclusiveness_disagrees`; `guideline_gap`; `no_published_risk_categories`. `core/warning_codes.py` registers what each code means.

---

## Inherited cardiac disease

### HCM Risk-SCD

*hypertrophic cardiomyopathy sudden-cardiac-death risk calculator* — module `hcm_risk_scd`.

**ESC standing** — **recommended** in *2023 ESC Guidelines for the management of cardiomyopathies* (2023): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (figure): “HCM-risk scores -> stratified into: Low risk (5-year risk <4%) … Intermediate risk (5-year risk >=4 to <6%) -> ICD (Class IIb) … High risk (5-year risk >=6%) -> ICD (Class IIa) (shared decision making)”

**Predicts**

- `scd_risk_5y` — 5-year risk of sudden cardiac death: sudden cardiac death, 5 years, percent; higher is worse

**Developed in** — O'Mahony C, Jichi F, Pavlou M, et al, on behalf of the ESC Working Group on Myocardial and Pericardial Diseases. A novel clinical risk prediction model for sudden cardiac death in hypertrophic cardiomyopathy (HCM Risk-SCD). Eur Heart J 2014;35(30):2010-2020. doi:10.1093/eurheartj/eht439. PMID 24126876.

**Guideline sources** — Section 7.1.5. Sudden cardiac death prevention in hypertrophic cardiomyopathy (definition); Figure 16 (band source, recommendation, graded action); Recommendation Table 30 [ehac262] (recommendation); Recommendation Table 23 (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `scd_risk_5y` | `low` < 4, `intermediate` 4–< 6, `high` ≥ 6 |

Band provenance, as verified: printed - the three bands and their boundaries (<4%, >=4 to <6%, >=6%) are printed verbatim in Figure 16, together with a class at each band (IIb / IIb / IIa); no level of evidence is printed in the figure.

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `scd_risk_5y` | ≥ 4 | ICD may be considered | Class IIb | Figure 16 |
| `scd_risk_5y` | ≥ 6 | ICD should be considered | Class IIa | Figure 16 |

**Inputs** — 7 required, none optional

Required: `age`, `max_wall_thickness`, `la_diameter`, `max_lvot_gradient`, `family_history_scd`, `nsvt`, `unexplained_syncope`

**Standing warnings** — none: no call the test suite makes to this module discloses anything.

---

### LMNA-risk VTA

*life-threatening ventricular arrhythmia risk in lamin A/C carriers* — module `lmna_risk_vta`.

**ESC standing** — **named** in *2023 ESC Guidelines for the management of cardiomyopathies* (2023): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (section prose — Section 7.3.5. Sudden cardiac death prevention in non-dilated left ventricular cardiomyopathy; Table 21 lists the calculator among the predictors, with no threshold and no grade): “For some high-risk genotypes (e.g. LMNA [https://lmna-risk-vta.fr]), gene-specific … risk-prediction scores have been developed that consider genotype characteristics and additional phenotypic features. Where such scores are available, they should be used to guide primary prevention ICD implantation”
Grades present in the cited text but keyed to something other than this score's output: Class IIa, Level C; Class IIa, Level B.

**Predicts**

- `vta_risk_5y` — 5-year risk of life-threatening ventricular tachyarrhythmias: life-threatening ventricular tachyarrhythmia, 5 years, percent; higher is worse

**Developed in** — Wahbi K, Ben Yaou R, Gandjbakhch E, et al. Development and validation of a new risk prediction score for life-threatening ventricular tachyarrhythmias in laminopathies. Circulation 2019;140(4):293-302. doi:10.1161/CIRCULATIONAHA.118.039410. PMID 31155932.

**Guideline sources** — Table 21 (definition, recommendation); Recommendation Table 26 (recommendation); Recommendation Table 28 [ehac262] (recommendation); Section 7.3.5. Sudden cardiac death prevention in non-dilated left ventricular cardiomyopathy (recommendation); Figure 17 (recommendation); Section 7.2.5. Sudden cardiac death prevention in dilated cardiomyopathy (recommendation); Figure 16 (recommendation); Section 7.1.3. Cardiomyopathies [ehac262] (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `vta_risk_5y` | *no bands published by any cited node*: the 2023 ESC cardiomyopathy guideline names this score and discusses ICD thresholds for LMNA carriers - a 10% 5-year risk and a >=7% predicted 5-year risk that validation found overestimating arrhythmic risk - but never publishes risk categories for the score |

Band provenance, as verified: not printed - no low/intermediate/high categories and no numeric band for the LMNA-risk VTA output exist in ehad194; the only printed numbers attached to this calculator in the corpus are the ehac262 IIa/B threshold (>=10%) and ehad194's report that a >=7% threshold 'overestimated arrhythmic risk', plus Table 21's genotype-level 'Annual SCD rate' of 5-10%, which is a gene rate, not a score band.

**Inputs** — 5 required, none optional

Required: `sex`, `non_missense_mutation`, `av_block`, `nsvt`, `lvef`

**Standing warnings** — which appear depends on the input. The ones this module can emit: `guideline_gap`; `no_published_risk_categories`. `core/warning_codes.py` registers what each code means.

---

### PLN risk score

*ventricular arrhythmia risk in phospholamban p.Arg14del carriers* — module `pln_risk`.

**ESC standing** — **named** in *2023 ESC Guidelines for the management of cardiomyopathies* (2023): the guideline prints the instrument (a table row, a footnote defining a term) without grading the act of using it.
The guideline's words (section prose — Section 7.3.5. Sudden cardiac death prevention in non-dilated left ventricular cardiomyopathy; Table 21 lists the calculator among the predictors, with no threshold and no grade): “…gene-specific (or, in the case of the PLN p.Arg14del variant, variant-specific [https://plnriskcalculator.shinyapps.io/final_shiny]) risk-prediction scores have been developed that consider genotype characteristics and additional phenotypic features. Where such scores are available, they should be used to guide primary prevention ICD implantation”
Grades present in the cited text but keyed to something other than this score's output: Class IIa, Level C.

**Predicts**

- `arrhythmic_event_risk_5y` — 5-year risk of sustained ventricular arrhythmia: sustained ventricular arrhythmia, 5 years, percent; higher is worse

**Developed in** — Verstraelen TE, van Lint FHM, Bosman LP, et al. Prediction of ventricular arrhythmia in phospholamban p.Arg14del mutation carriers: reaching the frontiers of individual risk prediction. Eur Heart J 2021;42(29):2842-2850. doi:10.1093/eurheartj/ehab294. PMID 34113975.

**Guideline sources** — Table 21 (definition, recommendation); Recommendation Table 26 (recommendation); Section 7.3.5. Sudden cardiac death prevention in non-dilated left ventricular cardiomyopathy (recommendation); Figure 17 (recommendation); Section 7.2.5. Sudden cardiac death prevention in dilated cardiomyopathy (recommendation); Figure 16 (recommendation); Section 7.1.3. Cardiomyopathies [ehac262] (recommendation).

**Bands**

| Measure | Run ladder |
|---|---|
| `arrhythmic_event_risk_5y` | *no bands published by any cited node*: the 2023 ESC cardiomyopathy guideline names this calculator and says such scores should be used to guide primary prevention ICD implantation, and discusses thresholds for the sibling LMNA score - a 10% 5-year risk and a >=7% predicted 5-year risk that validation found overestimating arrhythmic risk - but never publishes risk categories for PLN |

Band provenance, as verified: not printed - Table 21 names the calculator and prints an annual SCD rate for the PLN genotype (3-5%), but gives the calculator no threshold, no band labels, and no grade of its own; no PLN-specific 5-year-risk number appears anywhere in the corpus.

**Inputs** — 4 required, none optional

Required: `lvef`, `twi_count`, `low_amplitude_qrs`, `pvc_burden`

**Standing warnings** — which appear depends on the input. The ones this module can emit: `guideline_gap`; `no_published_risk_categories`. `core/warning_codes.py` registers what each code means.

---

### LQTS diagnostic score

*modified long QT syndrome diagnostic score* — module `lqts_diagnostic_score`.

**ESC standing** — **recommended** in *2022 ESC Guidelines for the management of patients with ventricular arrhythmias and the prevention of sudden cardiac death* (2022): a class-graded ESC recommendation makes this score's output a condition for an act.
The guideline's words (recommendation table row): “It is recommended that LQTS is diagnosed with either QTc >=480 ms in repeated 12-lead ECGs with or without symptoms or LQTS diagnostic score >3.” — **Class I, Level C**

**Predicts**

- `lqts_diagnostic_points` — Modified long QT syndrome diagnostic score: long QT syndrome, no horizon (a point score), points; higher is worse

**Developed in** — Schwartz PJ, Moss AJ, Vincent GM, Crampton RS. Diagnostic criteria for the long QT syndrome. An update. Circulation 1993;88(2):782-4. PMID 8339437.

**Guideline sources** — Table 10 (definition); Section 7.2.2. Long QT syndrome (including acquired long QT syndrome) (band source, recommendation); Recommendation Table 41 (band source, recommendation, graded action).

**Bands**

| Measure | Run ladder |
|---|---|
| `lqts_diagnostic_points` | `low` < 1.5, `intermediate` 1.5–< 3.5, `high` ≥ 3.5 |

Band provenance, as verified: partially - the >=3.5 'high' rung is ESC text (as '>3'); the 1.5 intermediate floor and the <=1 low rung are not printed anywhere in ehac262.

**What the guideline keys to a score**

| Measure | At | Act | Class / level | Source |
|---|---|---|---|---|
| `lqts_diagnostic_points` | ≥ 3.5 | LQTS is diagnosed - no further scoring is needed to call the diagnosis - when the score exceeds 3 | Class I, Level C | Recommendation Table 41 (Recommendations for the management of patients with long QT syndrome) |

**Inputs** — 11 required, none optional

Required: `sex`, `qtc_ms`, `qtc_ge_480_in_fourth_minute_of_recovery`, `torsade_de_pointes`, `t_wave_alternans`, `notched_t_wave_in_three_leads`, `low_heart_rate_for_age`, `syncope`, `family_member_with_definite_lqts`, `unexplained_scd_first_degree_under_30`, `pathogenic_mutation`

**Standing warnings** — which appear depends on the input. The ones this module can emit: `boundary_is_exclusive`; `diagnosis_without_confirming_measurement`; `genetic_finding_implications`; `measurement_convention_assumed`. `core/warning_codes.py` registers what each code means.

---

## What the 2026-12-24 verification changed

Re-reading every cited node invalidated part of the previous grounding. The corrections
that change what a caller sees:

- `lqts_diagnostic_score` — the score's use *is* graded: `ehac262` Recommendation Table 41, Class I, Level C. Its `high` rung now carries that action; the module had recorded the same rule as ungraded prose.
- `cha2ds2_va` — the two graded rows make the score an *indicator* for the anticoagulation decision (I/C at ≥2, IIa/C at 1); the anticoagulation act itself is a separate Class I, Level A row keyed to elevated risk, so the actions no longer borrow its grade.
- `geneva` — the Class I, Level C anticoagulation row is worded for *high or intermediate clinical probability*, so it is no longer attached to the two-level `pe_likely` rung; that ladder now carries Table 17's PE-likely CTPA row (Class IIa, Level B).
- `hcm_risk_scd` — the low band is not therapy-free (`ehad194` Figure 16 prints Class IIb with ≥1 clinical risk factor), and the graded ladder with levels is `ehac262` Recommendation Table 30.
- `lmna_risk_vta` — `ehac262` Recommendation Table 28 grades a 5-year-risk threshold (IIa/B) for the genotype, which the citation now names while keeping clear that it is not keyed to this calculator's output.
- `reveal2` — REVEAL 2.0 is *named* in `ehac237`: Table 20 prints `>7` for referral and `>10` for listing. The 7/9 category split remains the tool's own.
- `pah_risk_3strata` / `pah_risk_4strata` — the ≥2.5 composite floor and the decimal sub-bands are labelled unprinted; Table 18's printed rounding wording ('rounding to the next integer') is recorded against this module's nearest-integer choice, and the observed per-stratum mortality ranges now have their node.
- `duke_treadmill` — the low-risk action is copied with its two co-conditions (>10 METs, negative exercise ECG); the score alone does not grant it.
- `khorana` — the action now carries both trial arms the guideline prints and its 'further data are warranted' caveat.
- `score2` / `smart2` — the recommendation's exclusion list (CKD, genetic or rarer lipid and blood-pressure disorders) and the CKD-plus-ASCVD scope of the only graded SMART2 row are stated where the caller reads them.
- Citations — 14 development papers that were undeclared are now declared, and seven that were wrong were replaced: EuroSCORE II's authors, QRISK3's PMID, PLN's pages, `rcri`'s phantom JAMA letter, `smart`'s non-existent title, `grace2`'s URL-only field, and the LMNA and PREVENT records.

Two claims this pass confirmed rather than corrected are worth repeating, because they are
the ones a reader most often assumes: `qrisk3`, `framingham_hard_chd` and `prevent_cvd_base10y`
have **no ESC band ladder** anywhere in the corpus (their 5%/10% and 3%/5%/10% rungs come from
their own publications and, for QRISK3, from NICE treatment thresholds), and the percentages in
`ehab484` Table 5 belong to SCORE2, so a QRISK3 total must not be read against them.
