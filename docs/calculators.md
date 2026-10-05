# Calculator Reference

Detailed guideline references and clinical notes for each calculator.

## SCORE2 / SCORE2-OP / SCORE2-Diabetes

**Class I, Level B** in the 2021 ESC Guidelines on CVD prevention (Table T23):

> *"In apparently healthy people <70 years ... estimation of 10-year fatal and non-fatal CVD risk with SCORE2 is recommended."* (and ≥70 years with SCORE2-OP)

Re-confirmed by newer guidelines:

- **2024 ESC Hypertension guidelines** (Table ILT3, Class I, B): "SCORE2 is recommended for assessing 10-year risk of fatal and non-fatal CVD among individuals aged 40–69 years with elevated BP…" (SCORE2-OP likewise for ≥70; SCORE2-Diabetes: Class IIa, B).
- **2026 ESC/ERA CKD guidelines** (Table ILT7, Class I, B): "…the use of the SCORE2 (aged <70 years) or SCORE2-OP (age ≥70 years) risk calculators with the CKD Add-On is recommended in patients who have CKD without type 2 diabetes and without symptomatic ASCVD…" and "…the use of the SCORE2-Diabetes risk score is recommended in patients with both CKD and type 2 diabetes but without symptomatic ASCVD…"

Primary recommendation for SCORE2-Diabetes in T2DM: **2023 ESC Diabetes guidelines** (Table T3, Class I, B).

## CHA2DS2-VA

Preferred stroke risk score per 2024 ESC AF guidelines (ILT6). Sex-neutral: score ≥2 is Class I recommendation for OAC; score =1 is Class IIa.

> *"A CHA2DS2-VA score of 2 or more is recommended as an indicator of elevated thromboembolic risk for decisions on initiating oral anticoagulation."*

## CHA2DS2-VASc

Class I, Level A in 2020 ESC AF guidelines (T29):

> *"For stroke risk assessment, a risk-factor-based approach is recommended, using the CHA2DS2-VASc clinical stroke risk score."*

Superseded by CHA2DS2-VA in the 2024 update, which removes the sex criterion.

## HAS-BLED

Conflicting ESC evidence:

- **2020 AF guidelines** (T29, Class I, Level B): *"For bleeding risk assessment, a formal structured risk-score-based bleeding risk assessment is recommended."*
- **2024 AF guidelines** (ILT12, Class III, Level B): *"Use of bleeding risk scores to decide on starting or withdrawing oral anticoagulation is not recommended in patients with AF to avoid under-use of anticoagulation."*

Use only for identifying modifiable risk factors, not OAC decisions.

## DAPT Score

Formal recommendation in the 2017 ESC/EACTS focused update on dual antiplatelet therapy (Sec 3.5, Table 7, **Class IIb, Level A**):

> *"The use of risk scores designed to evaluate the benefits and risks of different DAPT durations may be considered."*

Also referenced in 2023 ESC ACS guidelines (Sec 8.2.2, with score details in Supplementary data online) and listed in the 2017 focused update's Table 3 as validated for DAPT duration decision-making. Score ≥2 supports prolonged DAPT.

## PRECISE-DAPT

Referenced in 2023 ESC ACS guidelines (Fig F12):

> *"Patients with a PRECISE-DAPT score of ≥25 are regarded as high bleeding risk."*

Covered by the 2017 ESC/EACTS focused update on DAPT (Table 7, **Class IIb, Level A**): *"The use of risk scores designed to evaluate the benefits and risks of different DAPT durations may be considered."* Table 3 of the same update lists PRECISE-DAPT as validated for DAPT duration decision-making (cut-off ≥25 → short DAPT).

## PESI / sPESI

Class IIa, Level B per 2019 ESC PE guidelines (T18):

> *"Use of clinical prediction rules integrating PE severity and comorbidity, preferably the PESI or sPESI, should be considered for risk assessment in the acute phase of PE."*

No updated PE guideline exists.

## ESC/ERS Three-Strata PAH Risk (baseline)

The primary PAH risk-stratification tool of the 2022 ESC/ERS Guidelines, Table 16 (`ehac237-T16`) — "Comprehensive risk assessment in pulmonary arterial hypertension (three-strata model)". Recommended in prose (Sec 6.2.7, no separate recommendation class assigned):

> *"For risk stratification at diagnosis, use of the three-strata model is recommended taking into account as many factors as possible (Table 16), with a strong emphasis on disease type, WHO-FC, 6MWD, BNP/NT-proBNP, and haemodynamics."*

**Method.** Each of the 10 Table 16 variables is graded 1 (low), 2 (intermediate) or 3 (high); the score is the **mean of the graded variables**. Bands and the 1/2/3-point operationalisation come from the Swedish PAH Registry (SPAHR) adaptation of the table, not from the table itself:

| Mean score | Stratum | Est. 1-year mortality |
|---|---|---|
| 1.0 – <1.5 | low | <5% |
| 1.5 – <2.5 | intermediate | 5–20% |
| 2.5 – 3.0 | high | >20% |

The 2015 strata used <5% / 5–10% / >10%; registry data showed observed mortality up to 20% in intermediate and >20% in high, so the 2022 guidelines widened the bands (Sec 6.2.7).

**Baseline vs follow-up.** The three-strata model is for **at-diagnosis (baseline)** assessment because it includes echocardiographic and haemodynamic variables for which four-strata cut-offs do not exist. At follow-up on PAH-targeted therapy the guidelines recommend the simplified four-strata tool (Table 18) — not yet implemented here.

**Caveats to keep in mind**

- **Biomarker cut-offs changed in 2022.** Table 16 footnote d harmonised them with the four-strata model using REVEAL data: BNP <50 / 50–800 / >800 ng/L and NT-proBNP <300 / 300–1100 / >1100 ng/L. European validation studies still report the 2015 values (BNP <50 / 50–300 / >300; NT-proBNP <300 / 300–1400 / >1400, Sec 6.2.5). This calculator uses the **2022** values.
- **6MWD is graded strictly by its value.** `>440 m` low, `165–440 m` intermediate, `<165 m` high, with no grade override — the distance is the measurement. Table 16 footnote c still applies as clinical context (*"Observe that 6MWD is dependent upon age, height, and burden of comorbidities"*), but it does not change the arithmetic here.
- **"Signs of right HF" is ambiguous by design.** Table 16 lists *absent* for **both** low and intermediate risk and *present* for high. The calculator therefore requires an explicit `signs_of_right_hf_grade` and never infers it.
- **Composite rows need judgment.** The CPET, echocardiography, cMRI and haemodynamics rows each contain 2–4 sub-criteria. The guideline leaves disagreements to *"a clinician's best judgment"*; this implementation averages the available sub-criteria and rounds half-up, reports a warning when they disagree, and accepts an explicit `*_grade` override.
- **Peak VO₂ is one criterion, not two.** Table 16 writes it twice ("Peak VO₂ >15 mL/min/kg (>65% pred.)"). `peak_vo2_ml_kg_min` takes precedence; `peak_vo2_pct_predicted` is used only when the absolute value is absent, and a disagreement between the two is reported in `warnings`. They are never averaged together.
- **Cardiac index gap.** Table 16 gives CI ≥2.5 (low), 2.0–2.4 (intermediate), <2.0 (high), leaving (2.4, 2.5) unclassified. Values in that gap are graded intermediate and flagged in `warnings`.
- **Two different SVI cut-offs.** cMRI SVI (>40 / 26–40 / <26 mL/m²) and catheter SVI (>38 / 31–38 / <31 mL/m²) are separate inputs (`cmri_svi_ml_m2`, `cath_svi_ml_m2`); the catheter SVI criterion was newly added in 2022 (Sec 6.2.3).
- **Minimum variable count.** At least 3 variables must be graded, matching the reference ESC/ERS baseline calculator. The guidelines note that the SPAHR/COMPERA three-strata tool was developed with at least two variables available, and recommend using WHO-FC, 6MWD and BNP/NT-proBNP where possible — a warning is returned when any of those three is missing.
- **Intermediate-heavy by construction.** 60–70% of patients fall into the intermediate stratum (Sec 6.2.7). The `intermediate_substratum` field reports the SPAHR modified-mean sub-strata (`intermediate_low` 1.5–1.99, `intermediate_high` 2.0–2.49) as extra information; it does not change `risk_level`.

**Verification.** Arithmetic was checked against the reference ESC/ERS baseline calculator by executing its own page JavaScript under a stub DOM: 15/16 scenarios (3–10 graded variables) produced identical means to one decimal and identical strata; the 16th (2 graded variables) is blank on the site and a validation error here — both refuse to score it.

## REVEAL 2.0 / REVEAL Lite 2

Referenced in 2022 ESC/ERS PAH guidelines (Sec 6.2.7) alongside the primary ESC/ERS three-strata risk model:

> *"Other risk-stratification tools have been developed from the US REVEAL, including the REVEAL 2.0 risk score calculator, and an abridged version (REVEAL Lite 2)."*

No formal recommendation class assigned.

## SMART

Referenced in 2021 ESC CVD Prevention guidelines (Sec 3.2.3):

> *"Risk stratification tools for secondary prevention include the SMART risk score... for estimating 10-year residual CVD risk in patients with stable ASCVD."*

No formal recommendation class assigned to the original SMART score.

### SMART2

Formally recommended in the 2026 ESC/ERA Guidelines for the management of cardiovascular disease and chronic kidney disease (Table ILT7, **Class I, Level B**):

> *"When an accurate estimation of an individual's absolute risk is required, the use of the SMART2 risk score is recommended in patients who have CKD and pre-existing atherosclerotic vascular disease to estimate the risk of recurrent vascular events."*

## Duke Treadmill Score

Formal recommendation in the 2024 ESC Guidelines for the management of chronic coronary syndromes (Table ILT14, **Class I, Level B**):

> *"The use of one or more of the following test results is recommended to identify individuals at high risk of adverse events: … exercise ECG: Duke Treadmill Score < −10 …"*

The 2019 ESC CCS guidelines (superseded) defined high event risk in Table 6 as:

> *"Cardiovascular mortality >3% per year according to Duke Treadmill Score."*

## LMNA / PLN Risk Scores

Listed in 2023 ESC cardiomyopathy guidelines (T21) as SCD predictors for high-risk genotypes. ICD implantation is Class IIa, Level C:

> *"An ICD should be considered in patients with NDLVC with a genotype associated with high SCD risk and LVEF >35% in the presence of additional risk factors."*

## HCM Risk SCD

Referenced in 2023 ESC cardiomyopathy guidelines (Sec 7.1.5):

> *"The Task Force maintains the recommendation to first estimate SCD risk using the HCM Risk-SCD tool as the first step in sudden death prevention in patients aged 16 years or more."*

No formal class assigned to the score itself; ICD recommendations are structured around risk categories.

## EuroSCORE II

Endorsed in both the 2021 ESC/EACTS VHD guidelines (Sec 3.3.1) and the 2025 ESC/EACTS VHD guidelines (Sec 5.2) as accurately discriminating high- and low-risk surgical patients:

> *"The STS predicted risk of mortality (PROM) score and the European System for Cardiac Operative Risk Evaluation II (EuroSCORE II) accurately discriminate high- and low-risk surgical patients..."* (2021, Sec 3.3.1)

Its <4% threshold defines "low surgical risk" in a **Class I, Level B** intervention recommendation (2025 VHD, Table ILT4):

> *"SAVR is recommended in patients <70 years of age, if the surgical risk is low."*

## GRACE2

Recommended in 2023 ESC ACS guidelines (Sec 8.2.2):

> *"The GRACE risk score offers the best discriminative performance and therefore is recommended for risk assessment."*

Also part of a formal **Class I, Level A** recommendation: a GRACE risk score >140 is one of the high-risk criteria for which "an early invasive strategy within 24 h is recommended" (2023 ACS guidelines, Table 5, Revised recommendations; also used in the NSTE-ACS management algorithm, Fig F8).

## Khorana

Not formally endorsed by ESC guidelines (no recommendation class assigned). Mentioned in the 2022 ESC Cardio-Oncology guidelines (Sec 6.6.4) among proposed VTE risk scores in ambulatory cancer patients (citing CASSINI), and endorsed by ASCO/ISTH guidelines.

## QRISK3

NICE-recommended tool for UK primary care. Not endorsed by ESC guidelines.

## Framingham Hard CHD

Historical US risk model. Not endorsed by ESC guidelines (superseded by SCORE2 family).

## PREVENT CVD

AHA/ACC risk calculator. Not endorsed by ESC guidelines.
