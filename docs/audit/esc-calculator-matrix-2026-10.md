# ESC Calculator Matrix — outcome, population, endorsement, bands and actions

**Generated**: 2026-10-14 · **Covers**: all 33 registered calculators
**Built from**: `docs/audit/esc-grounding/<id>.md` (33 grounding audits), `docs/audit/esc-grounding-2026-10.md` (master audit), `docs/audit/esc-grounding-VERIFICATION.md` (audit of the audit), and the calculator declarations via `CalculatorRegistry.describe_all()`.
**Report only** — no calculator, model, test or response shape was changed.

## How to read this

- Every claim carries a **node id**. `tbl_<episode>-T<n>` = "Table *n*"; `tbl_<episode>-ILT<n>` = "Recommendation Table *n*"; `chk_…` = body-text chunk. Episode short titles are in §C.
- **Endorsement class/level** (§A, col 6) is the grade ESC attaches to *using the score*. **Action class/level** (§B, col 5) is the grade attached to *the clinical action taken because of the score*. These are different things and are often graded differently — e.g. `smart2`'s endorsement is Class I/B while it has no value-conditioned action at all, and `geneva`'s endorsement is I/A while its anticoagulation action is I/C.
- **Endorsed vs mentioned** (§A, col 7): *Endorsed* = ESC recommends using it, or names it inside a graded recommendation. *Mentioned* = it appears in the text without ESC attaching a recommendation to its use.
- ⚠️ marks a cell whose evidence was **carried on trust** rather than read from node text in the audit (see §D).

---

## §V Verification log — what changed and why

Every class/level, band, threshold and quotation in §A and §B was re-read against the ESC node graphs on 2026-10-15. §C (20 episode labels) and §G (71 node ids, their episodes, printed labels and titles) were checked programmatically and are **clean** — every cited node exists and every label matches. Ten cells needed correction; two were material. Where a correction implied a change to a calculator, the change was made and is noted.

| # | Severity | Where | As this report had it | What the guideline node actually says | Action taken |
|---|---|---|---|---|---|
| 1 | **material** | `grace2` §A + §B | "No source found ⚠️ … unresolved", and §A treated `ehad191-T5` as merely a *change* table | `T5`'s **2023 column** is a live recommendation: *"An early invasive strategy within 24 h should be considered in patients with at least one of the following high-risk criteria: … GRACE risk score >140"* — **IIa / A**. `fig_ehad191-f8` prints the same threshold in the NSTE-ACS algorithm, and `chk_084_02` says the score "is therefore recommended for risk assessment". A **false negative** | Report corrected. The code already carried the right citation |
| 2 | **material** | `euroscore_ii` §A | "Class / Level for using the score: **I / B** — `ILT4`" | `ILT4` contains no recommendation to *use* EuroSCORE II. The score appears only in footnote ᴅ — "Surgical risk based on STS-PROM … and EuroSCORE II … <4% and Heart Team assessment" — attached to "SAVR is recommended in patients <70 years of age, if the surgical risk is low". The I/B grades a **treatment** | Report corrected; `guideline.recommendation` and `guideline.bands` in `euroscore_ii.py` rewritten |
| 3 | moderate | `pah_risk_3strata` §B | "Table 16 classifies low / intermediate / high **qualitatively**; originally tied to 1-year mortality <5%, 5–10%, >10%" | `T16` headers print the **current** numbers — Low <5%, Intermediate **5–20%**, High **>20%**. The 5–10% / >10% ladder is the **2015** original (`chk_054_01`). The strata are not qualitative, and the 2022 bands were missing | Report corrected. `guideline.bands` now names T16 for the strata/mortality columns and **SPAHR** for the 1.5 / 2.5 composite floors, which T16 does not print |
| 4 | minor | `rcri` §A | "**I / B** ⚠️ (`ILT2`, not read)" | Grade confirmed, but ILT2's I/B is a *generic* pre-operative risk-assessment recommendation; RCRI is not named there. RCRI is named ungraded in `T6` "Risk score calculators" | Report corrected; the code already caveated it |
| 5 | minor | `dapt` §A | "`T3` prints the cut-off ungraded" | In this corpus `T3`'s parsed content carries only the PRECISE-DAPT column (≥25). The DAPT ≥2 / <2 cut-off, the −2…+10 range and NNT 34 / 64 are in prose, `chk_017_02` | Report corrected; the code already cites `chk_017_02` |
| 6 | minor | `life_hf`, `life_preserved` §A | attributes "may be considered" to `chk_030_01` | `chk_030_01` says the established-HF scores "may be **helpful** in identifying high-risk patients…". "May be considered" is `chk_024_01`, which covers the *primary*-prevention scores | Report corrected; the code already quoted it correctly |
| 7 | minor | `score2_diabetes` §A | cites only `ehag098-ILT7` (CKD + T2DM) | The broader 2023 endorsement is `ehad192-T3` / `T12`, **I / B**, for *all* T2DM without symptomatic ASCVD or severe TOD — not only CKD | Report corrected |
| 8 | minor | `duke_treadmill` §A | "one of five accepted high-risk criteria" | `ILT14` row 2 lists five test *modalities*, containing more than five individual criteria | Report reworded. `guideline.bands` narrowed: ILT14 prints only the −10 floor; +5 is the Hayes convention |
| 9 | cosmetic | stat bar | 11 fully + 5 partially + 16 no-bands = **32**, but there are 33 rows; `reveal2` ("Bands no; actions yes") was uncounted | Recounted on one rule: **11 fully · 7 partially · 15 none** (of which `khorana` is a conflict, not an absence) = 33 | `tools/build_matrix_html.py` classifier made exhaustive and total |
| 10 | cosmetic | `score2`, `score2_op`, `pah_risk_4strata` §B | bottom band called "low"; four-strata escalation reads "add PCA *and* evaluate for transplant" | `ehab484-T5` heads that column "**Low-to-moderate** CVD risk: risk factor treatment generally not recommended"; `fig_ehac237-f9` says "**and/or** evaluate for lung transplantation" | Report corrected |

**Confirmed verbatim, unchanged:** `cha2ds2_va` (ILT6 I/C ≥2, IIa/C =1; T10 drops sex) · `cha2ds2_vasc` (T29 I/A, IIa/B, and the I/A negative rule) · `has_bled` (ILT12 I/B + III/B) · `precise_dapt` (T3 ≥25 → 3–6 mo, <25 → 12–24 mo) · `geneva` (T5 all four ladders; T17 I/A, I/C, I/A, III/A; ~10 / 30 / 65% prevalence) · `pesi` (T7 Class I–V point bands and mortality ranges) · `spesi` (1.0% and 10.9% with CIs) · `hcm_risk_scd` (f16 <4 / ≥4–<6 / ≥6 → IIb / IIb / IIa; ILT23 I/B is secondary prevention) · `lmna_risk_vta` (ILT26 IIa/C; 10% 2022 threshold; ≥7% overestimated, specificity 26%) · `pln_risk` (T21 URL; "regardless of LVEF") · `lqts_diagnostic_score` (T10; >3, QTc ≥480, ≥460 with arrhythmic syncope or CA) · `pah_risk_4strata` (T18 points 1–4 and the "rounding to the next integer" rule) · `reveal2` (T20 >7 referral, >10 listing) · `reveal2_lite` (named, no threshold) · `rcri` calibration (4 / 6 / 10 / 15%) · `score2`, `score2_op` (T5 bands, T23 I/B + I/C + IIa/C) · `smart` (chk_019_22, ungraded) · `smart2` (ILT7 I/B) · `prevent_cvd_base10y` (only PREVENT-HF appears in any loaded guideline) · `framingham_hard_chd` · `qrisk3` · all six §D caveats, including the `ehag098-T4` footer and the omission of LIFE-HF from that table.

## §A Identity, outcome, population, endorsement

| Calculator | Title | Outcome predicted | Intended population (as the calculator declares it) | ESC guideline | Class / Level for **using the score** | Endorsed or mentioned |
|---|---|---|---|---|---|---|
| `cha2ds2_va` | CHA2DS2-VA | Thromboembolic risk (points → "elevated risk", not a %) | Non-valvular AF | 2024 AF (`ehae176`) | **I / C** at score ≥2; **IIa / C** at score 1 — `ILT6` | **Endorsed** — the designated indicator for OAC decisions |
| `cha2ds2_vasc` | CHA2DS2-VASc | Stroke risk (points) | Non-valvular AF | 2020 AF (`ehaa612`) | **I / A** ≥2 men / ≥3 women; **IIa / B** 1 man / 2 women — `T29` | **Endorsed but superseded** — 2024 AF replaced it with CHA2DS2-VA (sex category dropped) |
| `dapt` | DAPT Score | Net benefit of *prolonging* DAPT (ischaemia vs bleeding) | Post-PCI, after 12 months uneventful DAPT | 2017 DAPT focused update (`ehx419`) | **IIb / A** — `T7` read: "The use of risk scores designed to evaluate the benefits and risks of different DAPT durations *may be considered*" ⟦chg⟧ | **Endorsed** as duration guidance; the DAPT ≥2 / <2 cut-off is in prose (`chk_017_02`) — `T3` as parsed carries only the PRECISE-DAPT column ⟦chg⟧ |
| `duke_treadmill` | Duke Treadmill Score | CAD diagnosis + adverse-event risk | Suspected CAD undergoing exercise ECG | 2024 CCS (`ehae177`) | **I / B** — `ILT14` row 2 | **Endorsed** — one criterion inside `ILT14` row 2, which lists five test *modalities* (exercise ECG, SPECT/PET, stress echo, stress CMR, CCTA) ⟦chg⟧ |
| `euroscore_ii` | EuroSCORE II | In-hospital / 30-day mortality after cardiac surgery | Patients undergoing cardiac surgery (incl. VHD) | 2025 ESC/EACTS VHD (`ehaf194`) | **no grade for using the score.** `ILT4`'s **I / B** grades *SAVR in patients <70 y "if the surgical risk is low"*; EuroSCORE II appears only in footnote ᴅ defining that. `chk_023_01` calls it "the most common" model, ungraded ⟦chg⟧ | **Mentioned + used inside a graded recommendation** — as the definition of low surgical risk, not as a graded act of risk estimation ⟦chg⟧ |
| `framingham_hard_chd` | Framingham Risk Score | 10-year risk of hard CHD | Ages 20–79 | *none* | — | **Mentioned only** — a list item in 2024 PAD (`ehae179` §4.2) |
| `geneva` | Revised Geneva rule | Pre-test probability of PE | Suspected PE | 2019 PE (`ehz405`) | **I / A** — `T17` "clinical probability… by a validated prediction rule" | **Endorsed** |
| `grace2` | GRACE 2.0 | In-hospital, 6-month, 1-year, 3-year mortality; 1-year mortality or MI | ACS | 2023 ACS (`ehad191`) | **IIa / A** attaches to the action at **>140** — `T5` 2023 column. The score's *use* is recommended in prose, ungraded (`chk_084_02`) ⟦chg⟧ | **Endorsed** — "the GRACE risk score offers the best discriminative performance and is therefore **recommended for risk assessment**" (`chk_084_02`); "GRACE risk score >140" also printed in the NSTE-ACS algorithm `fig_ehad191-f8` ⟦chg⟧ |
| `has_bled` | HAS-BLED | Major bleeding risk | AF on or considered for anticoagulation | 2024 AF (`ehae176`) | **I / B** to assess *modifiable* risk factors; **III / B** against using bleeding **scores** to decide OAC — `ILT12` | **Split**: endorsed for assessment, **prohibited** for the anticoagulation decision |
| `hcm_risk_scd` | HCM Risk-SCD | 5-year risk of sudden cardiac death | HCM, ages 16–115, at initial evaluation | 2023 cardiomyopathies (`ehad194`) | **no class for the score itself**; the ICD grade attaches to each band — **IIb** / **IIa** (`fig_ehad194-f16`). (`ILT23` I/B is *secondary* prevention, a different rule) | **Endorsed** |
| `khorana` | Khorana Risk Score | Cancer-associated VTE | Ambulatory cancer patients on systemic therapy | 2022 cardio-oncology (`ehac244`) | no class for the score itself; **≥2** defines "high-risk" in `chk_072_07` | **Endorsed** as the gate for thromboprophylaxis |
| `life_hf` | LIFE-HF | HF hospitalisation or CV death; all-cause death. 1/2/5/10-year + lifetime | Established HF, ages 40–94 (ESC derivation: **LVEF ≤40%**) | 2026 HF (`ehag100`) | **no class** — `chk_030_01`: "may be **helpful** in identifying high-risk patients…" ("may be considered" is `chk_024_01`, which covers the *primary*-prevention scores) ⟦chg⟧ | **Endorsed weakly** — named as an ESC-initiated tool, with a validation caveat (§D) |
| `life_preserved` | LIFE-Preserved | HF hospitalisation or CV death. 1/2/5/10-year + lifetime | Established **HFpEF**, ages 40–89 (ESC derivation: **LVEF ≥50%**) | 2026 HF (`ehag100`) | **no class** — `chk_030_01`; listed in `ehag098-T4` | **Endorsed weakly** |
| `lmna_risk_vta` | LMNA-Risk VTA | 5-year risk of life-threatening ventricular tachyarrhythmia | LMNA mutation carriers (laminopathy) | 2023 cardiomyopathies (`ehad194`) | **IIa / C** for the *genotype-based* ICD rule — `ILT26`; no grade for the score | **Mentioned + linked** — the guideline cites `https://lmna-risk-vta.fr` |
| `lqts_diagnostic_score` | Modified LQTS diagnostic score | **Probability the patient has LQTS** (diagnostic, not prognostic) | Suspected LQTS | 2022 VA/SCD (`ehac262`) | **no class** — a diagnostic criterion, `chk_055_02` | **Endorsed** as a diagnostic criterion (score >3) |
| `pah_risk_3strata` | ESC/ERS three-strata model | 1-year mortality | **Treatment-naive** WHO Group 1 PAH | 2022 ESC/ERS PH (`ehac237`) | **I** (low/intermediate) and **IIa** (high) attach to the *stratum*, `fig_ehac237-f9` | **Endorsed** |
| `pah_risk_4strata` | COMPERA 2.0 four-strata | 1-year mortality | WHO Group 1 PAH (re-evaluation on therapy) | 2022 ESC/ERS PH (`ehac237`) | **I / IIa / IIb** by stratum — `fig_ehac237-f9` | **Endorsed** — the only ESC-*scored* PAH tool |
| `pesi` | PESI | 30-day all-cause mortality | Acute PE | 2019 PE (`ehz405`) | **IIa / B** — `T18` "preferably the PESI or sPESI" | **Endorsed** |
| `pln_risk` | PLN R14del Risk Calculator | 5-year risk of sustained ventricular arrhythmia | Pathogenic **PLN p.Arg14del** carriers without prior sustained VA | 2023 cardiomyopathies (`ehad194`) | **IIa / C** for the genotype rule — `ILT26`; no grade for the score | **Mentioned + linked** — guideline cites the shinyapps calculator URL |
| `precise_dapt` | PRECISE-DAPT | Out-of-hospital bleeding on DAPT | At the time of coronary stenting | 2017 DAPT (`ehx419`) | **IIb / A** — `T7` read; `T3` cut-off ungraded ⟦chg⟧ | **Endorsed** |
| `prevent_cvd_base10y` | AHA PREVENT (base) | 10-year total CVD, ASCVD, HF, CHD, stroke | Ages 30–79 without known CVD | *none for these equations* | — | **Mentioned, different instrument** — 2026 HF names **PREVENT-HF**, not the base equations (`chk_024_01`) |
| `qrisk3` | QRISK3 | 10-year CVD risk | Ages 40–84, UK primary care | *none* | — | **Mentioned** — 2021 prevention cites QRISK3 as the ethnicity evidence (`ehab484` §3.3.2) |
| `rcri` | RCRI | 30-day MI, cardiac arrest or death | Non-cardiac surgery | 2022 non-cardiac surgery (`ehac270`) | **I / B** — `ILT2` read: "perform a pre-operative risk assessment" (*generic*; RCRI is not named there). RCRI is listed ungraded in `T6` ⟦chg⟧ | **Endorsed** as a general risk calculator (`T6`) |
| `reveal2` | REVEAL 2.0 | 12-month survival | Recently diagnosed (<3 months) WHO Group 1 PAH | 2022 ESC/ERS PH (`ehac237`) | **no class** — `chk_054_02` | **Mentioned, then used** — `T20` makes "REVEAL >7 / >10" an alternative trigger for referral / listing |
| `reveal2_lite` | REVEAL Lite 2 | Mortality risk | PAH (abridged variable set) | 2022 ESC/ERS PH (`ehac237`) | **no class** — `chk_054_02` | **Mentioned only** — no Lite-specific threshold anywhere |
| `score2` | SCORE2 | 10-year fatal + non-fatal atherothrombotic CVD | Apparently healthy, ages 40–69, no prior CVD or diabetes | 2021 prevention (`ehab484`) | **I / B** — `T23` | **Endorsed** |
| `score2_diabetes` | SCORE2-Diabetes | 10-year fatal + non-fatal CVD | T2DM without symptomatic ASCVD. Calculator says **18–69**; ESC `ehag098-T4` says **≥40** — *a population mismatch* | 2023 diabetes (`ehad192`); also 2026 CKD (`ehag098`) | **I / B** twice — `ehad192-T3`/`T12` (all T2DM without symptomatic ASCVD or severe TOD) and `ehag098-ILT7` (CKD + T2DM) ⟦chg⟧ | **Endorsed** |
| `score2_hf` | SCORE2-HF | Incident HF (any EF), 10-year and 30-year | Ages 40–84 **without** prior CVD or HF | 2026 HF (`ehag100`) | **no class** — "may be considered", `chk_024_01`; listed in `ehag098-T4` | **Endorsed weakly** |
| `score2_op` | SCORE2-OP | 10-year fatal + non-fatal CVD | Apparently healthy, **≥70** | 2021 prevention (`ehab484`) | **I / B** — `T23` | **Endorsed** |
| `smart` | SMART | 10-year recurrent CVD events | Stable ASCVD (CAD, PAD, CeVD) | 2021 prevention (`ehab484`) | **no class** — `chk_019_22` | **Endorsed without a grade** — "available in the ESC CVD Risk app" |
| `smart2` | SMART2 | Recurrent atherothrombotic events, 1–10-year | Established ASCVD; ESC's graded use is **CKD + pre-existing ASCVD** | 2026 CKD (`ehag098`) | **I / B** — `ILT7` | **Endorsed, graded** |
| `smart2_hf` | SMART2-HF | Incident HF (hospitalisation or HF death), 10-year + lifetime | Ages 40–90 with established ASCVD, **without** HF | 2026 HF (`ehag100`) | **no class** — `chk_024_01`; listed in `ehag098-T4` | **Endorsed weakly** |
| `spesi` | sPESI | 30-day all-cause mortality | Acute PE | 2019 PE (`ehz405`) | **IIa / B** — `T18` | **Endorsed** |

---

## §B Bands, their meaning, and the action the score triggers

| Calculator | Bands grounded in ESC? | How to interpret the bands (ESC's own words / numbers) | Action conditioned on the score, as ESC states it | Class / Level **of that action** | Evidence |
|---|---|---|---|---|---|
| `cha2ds2_va` | **Thresholds yes; band names no** — `ILT6` is a recommendation table | ESC's term is "elevated thromboembolic risk", not low/moderate/high. Score 1 = elevated (IIa); ≥2 = elevated (I) | OAC **is recommended** at ≥2; **should be considered** at 1 | **I / C** and **IIa / C** | `ehae176-ILT6` |
| `cha2ds2_vasc` | **Yes, sex-specific** | "low stroke risk" = 0 men / 1 women; ≥2 men / ≥3 women = high | OAC **is recommended** ≥2 M / ≥3 W; **should be considered** 1 M / 2 W; patients at 0 M / 1 W **should not be offered antithrombotic therapy** | **I / A**, **IIa / B**, **I / A** (negative) | `ehaa612-T29` |
| `dapt` | **Yes** — prose, not a table | "high-risk score (i.e. ≥2)" / "low-risk score (<2)"; range −2 to +10 | Prolonged 30-month DAPT **benefits** ≥2 (NNT 34) and **harms** <2 (NNT for harm 64) — stated as trial outcome, not a graded recommendation | none printed | `ehx419` §3.5 `chk_017_02`; `T3` |
| `duke_treadmill` | **Half** — `−10` yes, `5.0` no | DTS **< −10** = high risk of adverse events. The +5 low/moderate split is external convention. **Lower is worse** | High risk → **ICA ± FFR/iFR recommended, regardless of symptoms** | **I / A** | `ehae177-ILT14` |
| `euroscore_ii` | **Partly** — `<4%` yes; `4–8%` never published; `>8%` is superseded text ⟦chg⟧ | 2025 prints only "**EuroSCORE II <4%**" as low surgical risk, in footnote ᴅ of `ILT4` ⟦chg⟧ | 2025 keys TAVI on age ≥70, tricuspid morphology and anatomy, **not** on >8%. `ehaf194-T4` shows the 2021 row (I / A) replaced; the action has since been **removed from the code** ⟦chg⟧ | 2021: **I / A** for TAVI in high surgical risk — withdrawn 2025 ⟦chg⟧ | `ehaf194-ILT4` fn ᴅ; `ehaf194-T4` (2021 column); `ehab368` §12.3.1 ⟦chg⟧ |
| `framingham_hard_chd` | **No** — external | low <10%, intermediate 10–<20%, high ≥20% — not ESC | none in ESC | — | `ehae179` §4.2 (mention only) |
| `geneva` | **Yes, all four ladders** | Three-level: Low 0–3 / Intermediate 4–10 / High ≥11 (orig.); 0–1 / 2–4 / ≥5 (simplified). Two-level: PE-unlikely 0–5 / PE-likely ≥6; 0–2 / ≥3. ESC attaches expected PE prevalence: **~10% low, ~30% intermediate, ~65% high** | Anticoagulation **without delay** for high or intermediate probability, while work-up proceeds; D-dimer strategy by probability band | **I / C** (anticoagulation); **I / A** (D-dimer); **III / A** (D-dimer *not* recommended at high probability) | `ehz405-T5`, `T17` |
| `grace2` | **Partly** — one ESC threshold, none of the code's ladders ⟦chg⟧ | ESC prints **no** low/intermediate/high bands for GRACE. The single graded cut-off is **GRACE >140 = high risk**. The code's in-hospital (1.0 / 3.01) and 6-month (3.0 / 8.01) ladders have **no ESC source** in any loaded guideline ⟦chg⟧ | An **early invasive strategy within 24 h should be considered** in patients with at least one high-risk criterion, GRACE >140 being one of four ⟦chg⟧ | **IIa / A** ⟦chg⟧ | `ehad191-T5` (2023 column), `fig_ehad191-f8`, `chk_084_02` ⟦chg⟧ |
| `has_bled` | **No** — no ESC strata in either AF edition | ESC gives no HAS-BLED categories at all. 2020 said "potentially at high risk of bleeding" with no number | **Do not** use bleeding scores to decide starting/withdrawing OAC; **do** assess modifiable risk factors | **III / B** (prohibition); **I / B** (assessment) | `ehae176-ILT12`; `ehaa612-T29` |
| `hcm_risk_scd` | **Yes — Figure 16 prints the strata** | **<4%** low; **≥4 to <6%** intermediate; **≥6%** high (5-year SCD risk) | <4% with ≥1 clinical RF → ICD **may be considered**; 4–<6% → ICD **may be considered**; ≥6% → ICD **should be considered** (shared decision-making) | **IIb**, **IIb**, **IIa** | `ehad194-fig f16` |
| `khorana` | **No — and the code's ladder contradicts ESC** | ESC: **≥2 = high risk**. Code puts *high* at ≥3, so a Khorana-2 patient is banded intermediate while receiving the high-risk action | Apixaban **2.5 mg twice daily** for VTE prevention at ≥2 (major bleeding higher than placebo) | no class printed in the cited chunk | `ehac244` §6.6.4 `chk_072_07`; `chk_072_06` ("Khorana … may be useful", ungraded) ⟦chg⟧ |
| `life_hf` | **No bands published** (22 measures) | ESC publishes no categories. Caveat: derived in **LVEF ≤40%**, unvalidated at >40–49% | "may be helpful in identifying high-risk patients that may benefit from **closer follow-up** and goals-of-care discussion" — and treatment is indicated **regardless of estimated risk** | no class | `ehag100` §4.3 `chk_030_01` |
| `life_preserved` | **No bands published** (11 measures) | as above; derived in LVEF ≥50% | as above | no class | `ehag100` §4.3; `ehag098-T4` |
| `lmna_risk_vta` | **No** — `bands` field holds a PubMed string, not a node id | ESC discusses **10% at 5 years** (2022 threshold) and **≥7%**, and reports the ≥7% threshold **overestimated** risk (specificity 26%). The code's 5.0 / 15.01 floors match neither | ICD **should be considered** for LMNA with high-risk features — keyed to genotype/phenotype, **not** to a score value | **IIa / C** | `ehad194-ILT26`, §7.1.3 |
| `lqts_diagnostic_score` | **Half** — `>3` yes, `1.5` no | ESC: score **>3** (or QTc ≥480 ms) supports **clinical diagnosis**; QTc ≥460 ms suffices with arrhythmic syncope or cardiac arrest. No probability bands | Diagnostic, not therapeutic — no ESC action keyed to the score | no class | `ehac262-T10`, `chk_055_02` |
| `pah_risk_3strata` | **Partly** — strata and mortality bands yes, composite floors no ⟦chg⟧ | `T16` column headers print estimated **1-year mortality**: **Low <5%**, **Intermediate 5–20%**, **High >20%**, over qualitative per-variable cells. It has **no points row and no composite score** — the mean-of-grades method and its 1.5 / 2.5 floors are the **SPAHR** adaptation. The *2015* ladder was <5% / 5–10% / >10% (`chk_054_01`) ⟦chg⟧ | Low/intermediate → initial **ERA + PDE5i**; High → initial **ERA + i.v./s.c. prostacyclin** | **I**, **IIa** | `ehac237-T16`, `fig_ehac237-f9` ⟦chg⟧ |
| `pah_risk_4strata` | **Yes — fully, including the derivation rule** | Mean of three grades **rounded to the next integer**: 1 low, 2 intermediate-low, 3 intermediate-high, 4 high (`T18` footnote) | Low → continue initial therapy; intermediate-low → **add PRA** (IIa) or **switch PDE5i→sGC** (IIb); intermediate-high/high → **add i.v./s.c. PCA and/or evaluate for lung transplantation**; high → **listing** ⟦chg⟧ | **I**, **IIa**, **IIb**, and listing via `T20` | `ehac237-T18`, `fig_ehac237-f9`, `T20` |
| `pesi` | **Yes — five classes** | Class I ≤65 (0–1.6%), II 66–85 (1.7–3.5%), III 86–105 (3.2–7.1%), IV 106–125 (4.0–11.4%), V >125 (10.0–24.5%) 30-day mortality | Risk assessment in the acute phase; RV assessment **should be considered even at low PESI** | **IIa / B** (use); **IIa / B** (RV caveat) | `ehz405-T7`, `T18` |
| `pln_risk` | **No** — `bands` holds a PubMed string | ESC names the calculator URL but publishes no PLN categories. PLN carriers have "substantially higher rate of major arrhythmic events… **regardless of LVEF**" | Genotype-based ICD rule, not score-conditioned | **IIa / C** | `ehad194-ILT26`, §7.1.3 |
| `precise_dapt` | **Yes — fully** | **≥25 = high bleeding risk**; range 0–100 | **≥25 → short DAPT (3–6 months)**; **<25 → standard/long DAPT (12–24 months)** | no class in `T3`; `T7` ⚠️ IIb/A | `ehx419-T3` |
| `prevent_cvd_base10y` | **No** — and unverified against any loaded source | ESC publishes nothing for the base equations; the 3/5/10 ASCVD ladder is AHA's | none in ESC | — | `ehag100` §4.1.2 (PREVENT-**HF** only) |
| `qrisk3` | **No** — external | ESC publishes no QRISK3 strata. Its 5/10 ladder numerically coincides with SCORE2's 50–69y boundaries — do not conflate | none in ESC | — | `ehab484` §3.3.2 |
| `rcri` | **No bands — but ESC publishes calibration** | Score 0 → **4%**, 1 → **6%**, 2 → **10%**, ≥3 → **15%** risk of 30-day mortality/MI/cardiac arrest. No named categories | none keyed to an RCRI value | — | `ehac270` §4.1.1 `chk_028_02` |
| `reveal2` | **Bands no; actions yes** | ESC prints no REVEAL categories. **Units of ">7"/">10" are undetermined** — may be % probability, not points | **Referral** to an expert centre at REVEAL **>7**; **listing** at REVEAL **>10**, on appropriate PAH medication | no class attached to the REVEAL alternative | `ehac237-T20`, `chk_054_02` |
| `reveal2_lite` | **No** | ESC names Lite 2 but gives it **no threshold**; borrowing REVEAL 2.0's would be wrong | none | — | `ehac237` `chk_054_02` |
| `score2` | **Yes — both age buckets** | <50y: <2.5% **low-to-moderate**, 2.5–<7.5% high, ≥7.5% very high. 50–69y: <5% **low-to-moderate**, 5–<10% high, ≥10% very high — `T5`'s bottom column is headed "Low-to-moderate CVD risk: risk factor treatment generally not recommended" ⟦chg⟧ | Very high → treatment of risk factors **is recommended**; high → **should be considered** (with risk modifiers, lifetime risk, benefit and preferences) | **I / C**, **IIa / C** — *currently unusable: the flat action ladder cannot vary by age bucket* | `ehab484-T5`, `T23` |
| `score2_diabetes` | **Yes — fully, four categories** | **<5%** low, **5–<10%** moderate, **10–<20%** high, **≥20%** very high — or ASCVD / severe target-organ damage regardless of score | Categories drive treatment intensity; the *use* of the score is recommended in CKD + T2DM | **I / B** (use) | `ehad192-T7`; `ehag098-ILT7` |
| `score2_hf` | **No bands published** | ESC publishes no SCORE2-HF categories | "the use of risk scores **may be considered**" for individualised HF risk estimation | no class | `ehag100` §4.1.2 `chk_024_01` |
| `score2_op` | **Yes — fully** | <7.5% **low-to-moderate**, 7.5–<15% high, ≥15% very high (age ≥70) ⟦chg⟧ | Very high → treatment **is recommended**; high → **should be considered** | **I / C**, **IIa / C** | `ehab484-T5`, `T23` |
| `smart` | **No bands published** | ESC publishes no SMART categories | Secondary-prevention risk estimation; no value-conditioned action | no class | `ehab484` §3.2 `chk_019_22` |
| `smart2` | **No bands published** (10 measures) | ESC publishes no SMART2 categories | **Use of SMART2 is recommended** in CKD + pre-existing ASCVD, to estimate recurrent vascular event risk | **I / B** (the endorsement itself) | `ehag098-ILT7` |
| `smart2_hf` | **No bands published** | ESC publishes no SMART2-HF categories | "may be considered" | no class | `ehag100` §4.1.2 |
| `spesi` | **Yes** | **0 points** → 1.0% (95% CI 0.0–2.1%) 30-day mortality; **≥1 point** → 10.9% (8.5–13.2%) | Risk assessment in the acute phase; RV assessment should be considered **even at sPESI 0** | **IIa / B** | `ehz405-T7`, `T18` |

---

## §C Episode key

| Code | Guideline |
|---|---|
| `ehy394` | 2018 ESC/EACTS myocardial revascularization |
| `ehz455` | 2019 ESC/EAS dyslipidaemias |
| `ehz405` | 2019 ESC acute pulmonary embolism |
| `ehx419` | 2017 ESC focused update on DAPT |
| `ehaa612` | 2020 ESC atrial fibrillation |
| `ehab484` | 2021 ESC cardiovascular disease prevention |
| `ehab368` | 2021 ESC acute and chronic heart failure |
| `ehac237` | 2022 ESC/ERS pulmonary hypertension |
| `ehac244` | 2022 ESC cardio-oncology |
| `ehac262` | 2022 ESC ventricular arrhythmias & SCD prevention |
| `ehac270` | 2022 ESC cardiovascular assessment for non-cardiac surgery |
| `ehad191` | 2023 ESC acute coronary syndromes |
| `ehad192` | 2023 ESC CVD in patients with diabetes |
| `ehad194` | 2023 ESC cardiomyopathies |
| `ehae176` | 2024 ESC atrial fibrillation |
| `ehae177` | 2024 ESC chronic coronary syndromes |
| `ehae179` | 2024 ESC peripheral arterial and aortic diseases |
| `ehaf194` | 2025 ESC/EACTS valvular heart disease |
| `ehag098` | 2026 ESC CVD and chronic kidney disease |
| `ehag100` | 2026 ESC heart failure |

---

## §D Caveats that belong on the result, not just here

1. **`life_hf` / `life_preserved` — validation gap.** `ehag100` §4.3: "LIFE-HF included patients with LVEF ≤40% and LIFE-Preserved patients with LVEF ≥50%. The ESC scores therefore **need to be validated for HFrEF patients in the upper range of LVEF (>40%–49%)**… **Although pharmacological treatments are indicated in patients with established HF regardless of estimated risks**, these risk scores may be helpful in identifying high-risk patients that may benefit from closer follow-up."
2. **`ehag098-T4` footer, applying to `score2_hf`, `smart2_hf`, `life_preserved`:** "**Scores not for use in patients with kidney failure.** Risk of ASCVD and HF from separate equations **should not be summed** as combined estimates could be inflated."
3. **`ehag098-T4` does not list LIFE-HF** — it names SCORE2+CKDAdd-On, SCORE2-OP+CKDAdd-On, SCORE2-Diabetes, SCORE2-HF, SMART2, SMART2-HF and LIFE-Preserved. `life_hf`'s only definition anchor is `ehag100` §4.3.
4. **`score2_diabetes` population mismatch** — the calculator declares ages 18–69; ESC `ehag098-T4` states the age criterion as **≥40 years**.
5. **`cha2ds2_vasc` is superseded**; `dapt` / `precise_dapt` rest on a **2017** update while 2023 ACS is the current framework. Nothing in a result states its edition.
6. **"Class" is overloaded.** `ehz405-T7` labels PESI's severity strata "Class I … Class V" — severity, not recommendation class — two nodes from `ehz405-T18`'s genuine recommendation classes. The code guards this via `PESI_PUBLISHED_CLASS`.
7. **GRACE 2.0 — one ESC threshold, not the code's ladders.** `ehad191` grades exactly one value-conditioned rule: *"An early invasive strategy within 24 h should be considered in patients with at least one of the following high-risk criteria: … GRACE risk score >140"* — **IIa / A** (`T5`, 2023 column; also printed in `fig_ehad191-f8`). The in-hospital and 6-month probability ladders shipped in the code remain unsourced.
8. **The ">8% → TAVI" rule is superseded text, not merely old text.** `ehaf194-T4` shows the 2021 row *"TAVI is recommended in older patients (≥75 years), or in those who are high risk (STS-PROM/EuroSCORE II >8%)"* (**I / A**) replaced in 2025 by an anatomy-and-age rule carrying no percentage at all. A result that fires on >8% is applying a recommendation the 2025 guideline withdrew. **Fixed:** the action has been removed from `euroscore_ii`.
9. **2023 ACS does reference DAPT risk scores**, but only by pointer: `chk_084_06` — "Specific risk scores have been developed for patients on DAPT following PCI … Further detail on available scores is provided in the Supplementary data online." The graded DAPT-score guidance still lives in the 2017 focused update, so §D5 stands.

## §E Former trust cells — all resolved on re-read

| Calculator | Cell as flagged | Result of reading the node | Verdict |
|---|---|---|---|
| `dapt`, `precise_dapt` | `ehx419-T7` = IIb / A | "The use of risk scores designed to evaluate the benefits and risks of different DAPT durations may be considered." — **IIb / A** | **Confirmed** |
| `rcri` | `ehac270-ILT2` = I / B | Row 2 is "It is recommended to perform a pre-operative risk assessment…" — **I / B**, but *generic*: RCRI is not named in ILT2. RCRI is named ungraded in `T6` | **Grade confirmed, attribution loose** |
| `duke_treadmill` | the `≥5.0` action and `chk_021_03_6bfde87d` | The chunk contains **no** numeric DTS threshold and **no** graded revascularization action — only "high-risk Duke Treadmill Score may benefit from further anatomical or functional testing". The module's `≥5.0` action is the *good-prognosis* sentence, so the inverted axis was already handled | **Report was right; the audit's "highest-priority item" was stale** |
| `grace2` | the whole row | A graded, value-conditioned rule exists: `T5` 2023 column, GRACE >140 → early invasive strategy within 24 h, **IIa / A**; plus `fig_ehad191-f8` and `chk_084_02` | **Report was wrong** — false negative, now fixed |
| `score2_diabetes` | does a value-conditioned action exist? | `ehad192-T3` and `T12`: "In patients with T2DM without symptomatic ASCVD or severe TOD, it is recommended to estimate 10-year CVD risk via SCORE2-Diabetes." — **I / B**. `T7` then sets the four categories that drive treatment intensity | **Found** — and broader than the CKD-only citation in §A |

## §F Traceability

Each calculator's full evidence trail — aliases searched, every mention quoted verbatim with its class/level, per-element verdicts, and the search trail making each negative auditable — is in `docs/audit/esc-grounding/<id>.md`. The audit's own verification, including two extraction passes that silently matched nothing and the rule now added to `METHOD.md` about negative claims, is in `docs/audit/esc-grounding-VERIFICATION.md`.


## §G Evidence index — every node cited by an audit

*71 distinct nodes across 100 node-file pairs. Generated from the 33 audit files; each row lists the calculators whose audit relies on it. Chunk titles are flattened to one line.*

| Node id | Episode | Printed label | Title | Cited by |
|---|---|---|---|---|
| `chk_013_01_e42cf959` |  | body text | Main PAAD risk factors are summarized in ('ehae179-F3'). | framingham_hard_chd |
| `chk_017_02_a44dfbb3` |  | body text | (ehx419-T3) The DAPT score was developed from 11 648 patients  | dapt |
| `chk_019_05_4691d189` |  | body text | In the 2016 ESC prevention guidelines,('ehab484-B2') the Syste | score2, score2_op |
| `chk_019_22_ff92f56e` |  | body text | Risk stratification tools for secondary prevention include the | smart |
| `chk_021_03_649a7d7a` |  | body text | (ehz405-T5) Regardless of the score used, the proportion of pa | geneva |
| `chk_021_03_6bfde87d` |  | body text | cardiovascular events (MACE), defined as CAD death, or hospita | duke_treadmill |
| `chk_023_01_1a65491a` |  | body text | Risk stratification of patients with VHD has been mainly devel | euroscore_ii |
| `chk_023_01_af86d4a3` |  | body text | Europe includes many citizens whose ethnic background originat | qrisk3 |
| `chk_023_02_c8073f93` |  | body text | Based on such data, the following correction factors, based on | qrisk3 |
| `chk_024_01_5845df18` |  | body text | To assist in more individualized HF risk estimation, the use o | prevent_cvd_base10y, score2_hf, smart2_hf |
| `chk_024_01_85df4a6f` |  | body text | The Society of Thoracic Surgeons (STS) predicted risk of morta | euroscore_ii |
| `chk_024_02_045f1c69` |  | body text | Of note, the risk scores have not been validated for isolated  | euroscore_ii |
| `chk_028_02_d096a019` |  | body text | (ehac270-T6) The RCRI estimates the risk of 30 day mortality,  | rcri |
| `chk_028_03_7883376e` |  | body text | (ehad192-f3) SCORE2-Diabetes integrates information on convent | score2_diabetes |
| `chk_030_01_7dc0a3e4` |  | body text | Several risk scores have been developed to predict HFH and mor | life_hf, life_preserved |
| `chk_030_02_01178252` |  | body text | Both scores have demonstrated their value in specific cohorts  | euroscore_ii |
| `chk_045_01_4831f044` |  | body text | In addition to the clinical, imaging, and laboratory findings, | pesi, spesi |
| `chk_045_02_b6c982d2` |  | body text | The prognostic performance of the sPESI has been confirmed in  | spesi |
| `chk_046_02_c872ba5a` |  | body text | (ehz405-T8) In the absence of haemodynamic instability at pres | pesi, spesi |
| `chk_046_04_180cf321` |  | body text | Data on early mortality were provided in seven studies (1597 p | spesi |
| `chk_050_01_05929d58` |  | body text | Cardiopulmonary haemodynamics assessed by RHC provide importan | pah_risk_3strata, reveal2 |
| `chk_050_01_7bf4125b` |  | body text | While both CABG and PCI have shown continuous technical improv | euroscore_ii |
| `chk_054_01_341ffb20` |  | body text | In the 2015 ESC/ERS Guidelines for the diagnosis and treatment | pah_risk_3strata |
| `chk_054_02_9a23d970` |  | body text | These numbers have been updated accordingly in the revised thr | reveal2, reveal2_lite |
| `chk_055_02_e97522ca` |  | body text | Genetic screening identifies a mutation in 75% of LQTS cases a | lqts_diagnostic_score |
| `chk_062_13_d51a88dc` |  | body text | The 2014 ESC Guidelines on diagnosis and management of hypertr | hcm_risk_scd |
| `chk_062_14_73d388aa` |  | body text | In 2019, the first validated paediatric-specific risk model fo | hcm_risk_scd |
| `chk_068_05_0e064e24` |  | body text | As discussed in Section 7.1.5, the Task Force acknowledges the | lmna_risk_vta |
| `chk_072_06_e8525f19` |  | body text | If the catheter remains in situ, then long-term therapeutic an | khorana |
| `chk_072_07_856b54d0` |  | body text | prevention of VTE in high-risk ambulatory patients receiving s | khorana |
| `chk_074_02_2ac60757` |  | body text | However, the available data suggest that genotype is a major d | lmna_risk_vta, pln_risk |
| `chk_076_03_fc97a5d1` |  | body text | The results suggest no incremental value of natriuretic-peptid | pesi, spesi |
| `chk_087_02_6b2ef6cb` |  | body text | The overall prevalence of confirmed PE is low among women inve | geneva |
| `chk_103_02_92555a7c` |  | body text | Transcatheter aortic valve implantation (TAVI) has been shown  | euroscore_ii |
| `tbl_ehaa612-T10` | ehaa612 | Table 10 | Clinical risk factors in the HAS-BLED score395 | has_bled |
| `tbl_ehaa612-T29` | ehaa612 | Table 29 | Recommendations for the prevention of thrombo-embolic events i | cha2ds2_vasc, has_bled |
| `tbl_ehaa612-T8` | ehaa612 | Table 8 | CHA2DS2-VASc score334 | cha2ds2_vasc |
| `tbl_ehab484-T23` | ehab484 | Table 23 | Recommendations for CVD risk estimation | score2, score2_op |
| `tbl_ehab484-T5` | ehab484 | Table 5 | Cardiovascular disease risk categories based on SCORE2 and SCO | score2, score2_op |
| `tbl_ehac237-T16` | ehac237 | Table 16 | Comprehensive risk assessment in pulmonary arterial hypertensi | pah_risk_3strata |
| `tbl_ehac237-T18` | ehac237 | Table 18 | Variables used to calculate the simplified four-strata risk-as | pah_risk_4strata |
| `tbl_ehac237-T20` | ehac237 | Table 20 | Criteria for lung transplantation and listing in patients with | pah_risk_4strata, reveal2 |
| `fig_ehac237-f9` | ehac237 | Figure 9 | Evidence-based pulmonary arterial hypertension treatment algor | pah_risk_3strata, pah_risk_4strata |
| `tbl_ehac262-T10` | ehac262 | Table 10 | Modified long QT syndrome diagnostic score243 | lqts_diagnostic_score |
| `tbl_ehac270-ILT2` | ehac270 | Recommendation Table 2 | Recommendations for all patients scheduled for non-cardiac sur | rcri |
| `tbl_ehac270-T6` | ehac270 | Table 6 | Risk score calculators | rcri |
| `tbl_ehad191-T5` | ehad191 | Table 5 | Revised recommendations | grace2 |
| `tbl_ehad192-T3` | ehad192 | Table 3 | New recommendations | score2_diabetes |
| `tbl_ehad192-T7` | ehad192 | Table 7 | Cardiovascular risk categories in type 2 diabetes | score2_diabetes |
| `tbl_ehad194-ILT23` | ehad194 | Recommendation Table 23 | Additional recommendations for prevention of sudden cardiac de | hcm_risk_scd |
| `tbl_ehad194-ILT26` | ehad194 | Recommendation Table 26 | Recommendations for an implantable cardioverter defibrillator  | lmna_risk_vta, pln_risk |
| `tbl_ehad194-T21` | ehad194 | Table 21 | High-risk genotypes and associated predictors of sudden cardia | lmna_risk_vta, pln_risk |
| `fig_ehad194-f16` | ehad194 | Figure 16 | Flow chart for implantation of an implantable cardioverter def | hcm_risk_scd |
| `tbl_ehae176-ILT12` | ehae176 | Recommendation Table 12 | Recommendations for assessment of bleeding risk (see also Evid | has_bled |
| `tbl_ehae176-ILT6` | ehae176 | Recommendation Table 6 | Recommendations to assess and manage thromboembolic risk in AF | cha2ds2_va |
| `tbl_ehae176-T10` | ehae176 | Table 10 | Updated definitions for the CHA2DS2-VA score | cha2ds2_va |
| `tbl_ehae177-ILT14` | ehae177 | Recommendation Table 14 | Recommendations for definition of high risk of adverse events  | duke_treadmill |
| `tbl_ehaf194-ILT4` | ehaf194 | Recommendation Table 4 | Recommendations on indications for intervention in symptomatic | euroscore_ii |
| `tbl_ehaf194-T4` | ehaf194 | Table 4 | Revised recommendations | euroscore_ii |
| `tbl_ehag098-ILT7` | ehag098 | Recommendation Table 7 | Recommendations for assessing cardiovascular risk in chronic k | smart2 |
| `tbl_ehag098-T4` | ehag098 | Table 4 | Scores for estimating risk of cardiovascular disease incorpora | life_hf, life_preserved, score2_hf, smart2, smart2_hf |
| `tbl_ehx419-T3` | ehx419 | Table 3 | Risk scores validated for dual antiplatelet therapy duration d | dapt, precise_dapt |
| `tbl_ehx419-T7` | ehx419 | Table 7 | Use of risk scores as guidance for the duration of dual antipl | dapt, precise_dapt |
| `tbl_ehz405-T16` | ehz405 | Table 16 | ehz405-T16 | pesi, spesi |
| `tbl_ehz405-T17` | ehz405 | Table 17 | ehz405-T17 | geneva |
| `tbl_ehz405-T18` | ehz405 | Table 18 | ehz405-T18 | pesi, spesi |
| `tbl_ehz405-T23` | ehz405 | Table 23 | ehz405-T23 | pesi, spesi |
| `tbl_ehz405-T5` | ehz405 | Table 5 | The revised Geneva clinical prediction rule for pulmonary embo | geneva |
| `tbl_ehz405-T7` | ehz405 | Table 7 | Original and simplified Pulmonary Embolism Severity Index | pesi, spesi |
| `tbl_ehz405-T8` | ehz405 | Table 8 | Classification of pulmonary embolism severity and the risk of  | pesi, spesi |
| `fig_ehz405-f6` | ehz405 | Figure 6 | Central Illustration | pesi, spesi |
| `fig_ehad191-f8` | ehad191 | Figure 8 | Selection of invasive strategy and reperfusion therapy in patien | grace2 |
| `chk_084_02_b3e5296c` | ehad191 | body text | These models have been formulated into clinical risk scores and… | grace2 |
| `tbl_ehad192-T12` | ehad192 | Table 12 | 'What to do' and 'What not to do' — SCORE2-Diabetes use, I / B | score2_diabetes |
| `fig_ehab368-f16` | ehab368 | Figure 16 | Management of patients with severe low-flow low-gradient aort… | euroscore_ii |
| `chk_072_06_e8525f19` | ehac244 | body text | If the catheter remains in situ, then long-term therapeutic a… | khorana |
