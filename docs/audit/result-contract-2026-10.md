# Audit — Result Contract Across All 33 Calculators

**Date**: 2026-10-10
**Status**: Evidence base for `docs/superpowers/specs/2026-10-10-result-contract-standardization-design.md`
**Method**: every `_calculate_from_validated` and `_get_risk_level` read; every calculator executed with a valid input drawn from its own test file; result models enumerated by AST; band ladders enumerated by calling `_get_risk_level` across each score's reachable range; test suite baseline recorded at **1,738 passed**.

---

## 1. Per-calculator ground truth

| Calculator | `score` holds | Horizon comes from | Band ladder actually returned | Precision | Result model |
|---|---|---|---|---|---|
| `cha2ds2_va` | stroke points | implicit | `low`(0) `moderate`(1) `high`(≥2) | int | bare |
| `cha2ds2_vasc` | stroke points | implicit | **sex-dependent** — M `low`(0)/`moderate`(1)/`high`(≥2); F `low`(≤1)/`moderate`(2)/`high`(≥3) | int | bare |
| `dapt` | ischaemic-vs-bleeding points | implicit | `low`(<2) `high`(≥2) | int | bare |
| `duke_treadmill` | treadmill points (−33…+16) | implicit | **inverted** — `low`(≥5) `moderate`(−10…5) `high`(<−10) | 1 dp | bare |
| `euroscore_ii` | in-hospital mortality % | fixed | `low`(<4) `moderate`(4–8) `high`(>8) | 2 dp | bare |
| `framingham_hard_chd` | 10-yr hard CHD % | fixed | `low`(<10) `moderate`(10–20) `high`(≥20) | 2 dp | bare |
| `geneva` | PE pre-test points | **scale switch** (`version`, default `original`) | `low`/`intermediate`/`high`; boundaries move with `version` | int | `GenevaResult` +8 |
| `grace2` | mortality % | **outcome switch** (`outcome`, default `one_year_death`) | `low`/`intermediate`/`high` for **2 of 5 outcomes**; other 3 → `"Not applicable"` | 2 dp | bare |
| `has_bled` | annual major-bleeding points | implicit | `low`(≤1) `moderate`(2) `high`(3–4) `very_high`(≥5) | int | bare |
| `hcm_risk_scd` | 5-yr SCD % | fixed | `low`(<4) `intermediate`(4–<6) `high`(≥6) | 2 dp | bare |
| `khorana` | 2.5-month VTE points | implicit | `low`(0) `intermediate`(1–2) `high`(≥3) | int | bare |
| `life_hf` | HF-hosp-free risk % | **input** (`years`, **default 2**) | none → `"Not available"` | 1 dp | `LifeHfResult` +36 |
| `life_preserved` | HF-hosp-or-CV-death % | **input** (`years`, **default 2**) | none → `"Not available"` | 2 dp % / 1 dp years | `LifePreservedResult` +6 |
| `lmna_risk_vta` | 5-yr VTA % | fixed | `low`(<5) `intermediate`(5–15) `high`(>15) | 2 dp | bare |
| `lqts_diagnostic_score` | LQTS diagnostic points (0.5 steps) | implicit | `low`(≤1) `intermediate`(1.5–3) `high`(≥3.5) | 1 dp | `LqtsDiagnosticScoreResult` +7 |
| `pah_risk_3strata` | mean of 1–3 grades | fixed (1-yr mortality) | `low`(<1.5) `intermediate`(1.5–<2.5) `high`(≥2.5) | 2 dp | `PahRisk3StrataResult` +6 |
| `pah_risk_4strata` | rounded mean (integer) | fixed (1-yr mortality) | `low` `intermediate_low` `intermediate_high` `high` | int | `PahRisk4StrataResult` +5 |
| `pesi` | PE severity points | fixed (30-day) | `very_low` `low` `moderate` `high` `very_high` | int | bare |
| `pln_risk` | 5-yr VA % | fixed | `low`(<5) `intermediate`(5–15) `high`(>15) | 2 dp | bare |
| `precise_dapt` | bleeding points (1–100) | implicit | `non_high_bleeding_risk`(<25) `high_bleeding_risk`(≥25) | int | bare |
| `prevent_cvd_base10y` | 10-yr risk % | **outcome switch** (`outcome`, default `total_cvd`) | ASCVD only: `low`(<3) `borderline`(3–<5) `intermediate`(5–<10) `high`(≥10); other 4 → `"Not available"` | 2 dp | bare |
| `qrisk3` | 10-yr CVD % | fixed | `low`(<5) `moderate`(5–<10) `high`(≥10) | 2 dp | bare |
| `rcri` | 30-day MACE points | fixed | none → `"Not available"` | int | `RcriResult` +6 |
| `reveal2` | PAH points (can go negative) | fixed (12-month) | `low`(≤6) `intermediate`(7–8) `high`(≥9) | int | bare |
| `reveal2_lite` | PAH points (`raw + 6`) | fixed | `low`(≤5) `intermediate`(6–7) `high`(≥8) | int | bare |
| `score2` | 10-yr CVD % | fixed | **age-stratified** — <50: `low to moderate`(<2.5)/`high`(2.5–<7.5)/`very high`(≥7.5); 50–69: <5 / 5–<10 / ≥10 | 2 dp | bare |
| `score2_diabetes` | 10-yr CVD % | fixed | `low`(<5) `moderate`(5–<10) `high`(10–<20) `very high`(≥20) — *not* age-stratified | 2 dp | bare |
| `score2_hf` | 10-yr incident HF % | fixed | none → `"Not available"` | 2 dp | `Score2HfResult` +3 |
| `score2_op` | 10-yr CVD % (≥70) | fixed | `low to moderate`(<7.5) `high`(7.5–<15) `very high`(≥15) | 2 dp | bare |
| `smart` | 10-yr ASCVD % | fixed | none → `"Not available"` | 2 dp | bare |
| `smart2` | ASCVD % | **input** (`years`, default 10; range 1–10) | none → `"Not available"` | 2 dp | bare |
| `smart2_hf` | incident HF % | **input** (`years`, default 10) | none → `"Not available"` | 2 dp % / 1 dp years | `Smart2HfResult` +4 |
| `spesi` | PE binary points | fixed (30-day) | `low`(0) `high`(≥1) | int | bare |

**Payload shape split**: 24 return bare `CalculatorResult` (3 fields). 9 return subclasses adding 5–36 fields. `warnings` exists on those 9 only — the other 24 structurally cannot emit one.

---

## 2. Cross-cutting defects

1. **Ten different band ladders, two sentinel strings.** `moderate` (12 calculators) and `intermediate` (10) name the same rung. `very_high` (`has_bled`, `pesi`) vs `very high` (`score2` family). `"Not available"` (8) vs `"Not applicable"` (`grace2`). `risk_level` is typed `Optional[str]` and is **never** `None`; `_get_risk_level` is typed `-> str`.

2. **Seven calculators' primary measure is chosen by an input, five of them silently defaulted.** `life_hf`/`life_preserved` default to a **2-year** headline; `smart2`/`smart2_hf` to 10-year; `geneva` to `original` (which moves the band thresholds); `grace2` defaults to `one_year_death` — an outcome with **no band thresholds**, so the default input produces `"Not applicable"`. Nothing in the response states which was selected.

3. **`prevent_cvd_base10y` computes all five outcome risks and discards four.** `risk_scores = self._calculate_risk_scores(...)` then `primary_score = risk_scores[outcome]`.

4. **`_get_risk_level`'s parameter is not the same quantity across calculators.** 32 pass the final published score; `prevent_cvd_base10y` passes a 0–1 probability and re-multiplies internally (`prob_pct = score * 100`).

5. **`grace2` has mixed internal scales plus a silent cap.** `_calc_six_month_death` returns a percentage (×100 applied inside, line 733); the other four return probabilities — guarded only by a comment. The same function applies an undocumented `× 80/91` correction (line 736) and then `if probability > 90: probability = 92` (lines 740-741) — the comment says "Cap at 92%", the condition triggers at 90. `grace2` returns a bare result, so none of this is disclosable.

6. **Other silent numeric adjustments, none disclosable.** `hcm_risk_scd` caps wall thickness (`min(mwt, _MAX_WALL_THICKNESS_CAP)`); `smart`, `smart2`, `qrisk3`, `framingham_hard_chd` clamp to [0,100]; `grace2` clamps at 0; `reveal2`/`reveal2_lite` can return negative points with no clamp to the published range.

7. **Two calculators duplicate the band into a second field.** `geneva`: `risk_level` ≡ `three_level_probability`. `lqts_diagnostic_score`: `risk_level` ≡ `lqts_probability`.

8. **Two calculators implement band logic twice.** `pah_risk_3strata` and `pah_risk_4strata` each carry `_get_risk_level(score)` *and* `_risk_level_from_mean(total, n)`. They provably agree today (the FPHR bands align with half-up integer rounding); nothing enforces it, and the docstrings assert the equivalence in prose.

9. **`pesi` computes its published class label and discards it.** `_get_risk_class` returns `"Class IV (High Risk)"`; `_PESI_RISK_LEVEL_MAP` reduces it to `high`. The published class never reaches the caller.

10. **`duke_treadmill` bands are inverted** (higher score = lower risk). Nothing in the payload says so.

11. **Enum values collide with band names.** `score2` family's `RegionRisk` is `low`/`moderate`/`high`/`very_high` — the same strings as the band ladder, meaning different things in one response. `pah_risk_3strata`'s `StratumGrade` is `low`/`intermediate`/`high`.

12. **Region vocabularies are four different sets.** `RegionRisk` (`low`…`very_high`, SCORE2 family) · `smart2.RegionRisk` (`europe_low`, `asia`, `japan`, `north_america`, `latin_america`) · `smart2_hf.Smart2HfRegion` (`europe_low`…`europe_very_high`) · `life_hf.Region` (`north_america`, `latin_america`, `western_europe`, `central_eastern_europe`, `asia_pacific`).

13. **Input naming and unit drift.** `sex` everywhere except `euroscore_ii.gender`. Smoking: `smoking` / `current_smoking` / `current_smoker` / `smoker` / `smoking_status`. BP medication: `bp_tx` / `bp_medication` / `antihypertensive_medication`. NT-proBNP: `ntprobnp` / `nt_probnp_ng_l` / `nt_probnp_level`. 6MWD: `six_minute_walk_distance` / `six_minute_walk_distance_m`. Cholesterol: **mg/dL** (`framingham_hard_chd`) vs **mmol/L** (SCORE2 family, `smart`, `smart2`) vs a `chol_unit` switch (`prevent` only) vs a pre-computed ratio (`qrisk3.cholesterol_hdl_ratio`). Haemoglobin: `g/dL` (`khorana`, `precise_dapt`) vs `mmol_l` (`life_preserved`).

14. **No response echoes `calculator_id` or resolved inputs.** `server.calculate()` returns `model_dump()` only. Batch callers cannot join results to requests. Only `score2_hf` discloses imputation, via a bespoke `imputed_fields`.

15. **One concept, two key names.** `score_unit` in `list_calculators` and `get_calculator_schema.meta`; `score_type` in the `calculate` response.

16. **`get_calculator_schema` returns the input schema only** — an agent cannot discover the output shape.

17. **Zero cross-calculator invariants.** 1,179 test functions; `tests/test_server.py` asserts only `score` and `score_type`. Every drift above is invisible to CI.

18. **Minor.** `CalculatorDescription.schema` shadows a Pydantic attribute → `UserWarning` on every import. `missing.md` states "30 calculators currently implemented" and then lists 33.

---

## 3. Guideline source table

Legend: ✅ verified against the `ecs-guidelines` corpus on 2026-10-10 · 📄 cited in repo docs, node id to be confirmed by the procedure in §16 of the spec · ❓ no ESC anchor — `primary_publication` required.

| Calculator | Episode | Definition node | Band source | Recommendation |
|---|---|---|---|---|
| `score2`, `score2_op` | `ehab484` | 📄 SCORE2 primary publication | ✅ `tbl_ehab484-T5` — "Cardiovascular disease risk categories based on SCORE2 and SCORE2-OP in apparently healthy people according to age" | ✅ `tbl_ehab484-T23` (I, B); `ehae178` ILT3 (I,B); `ehag098` ILT7 (I,B) |
| `score2_diabetes` | `ehad192` | 📄 | ❓ | 📄 T3 (I, B); `ehag098` |
| `score2_hf` | `ehag100` §4.1.2 | 📄 PMID 41810943 / PMC13549722 | **none published** | 📄 `ehag098-T4` (no class assigned) |
| `smart` | `ehab484` | 📄 | **none published** | 📄 referenced |
| `smart2` | `ehag098` | 📄 | **none published** | 📄 ILT7 (I, B) |
| `smart2_hf` | `ehag098` §4.2.1 | 📄 PMID 41810961 / PMC13549727 | **none published** | 📄 `ehag098-T4` |
| `life_hf` | `ehag100` §4.3 | 📄 PMID 37691140 | **none published** | 📄 referenced |
| `life_preserved` | `ehag100` §4.3 | 📄 PMID 41810940 / PMC13549728 | **none published** | 📄 `ehag098-T4` |
| `prevent_cvd_base10y` | — | ❓ AHA/ACC PREVENT | ❓ | ❓ no ESC anchor |
| `framingham_hard_chd` | — | ❓ Framingham / NCEP ATP III | ❓ | ❓ no ESC anchor |
| `qrisk3` | — | ❓ QRISK3 | ❓ NICE | ❓ no ESC anchor |
| `cha2ds2_va` | `ehae176` | 📄 | 📄 ILT6 | 📄 (I, C) |
| `cha2ds2_vasc` | `ehaa612` | 📄 | 📄 T29 | 📄 (I, A) |
| `has_bled` | `ehaa612` / `ehae176` | 📄 | 📄 T29 | 📄 **I, B (2020)** and **III, B (2024)** — *"use of bleeding risk scores to decide on starting or withdrawing oral anticoagulation is not recommended"* |
| `grace2` | `ehad191` | 📄 | 📄 T5 | 📄 (I, A) |
| `dapt` | `ehx419` | 📄 | 📄 T7 | 📄 (IIb, A) |
| `precise_dapt` | `ehx419` | 📄 | 📄 T3 (≥25) | 📄 (IIb, A) |
| `euroscore_ii` | `ehab395` / `ehaf194` | 📄 | 📄 <4 / 4–8 / >8 | 📄 `ehaf194-ILT4` (I, B) |
| `rcri` | `ehac270` | ✅ `tbl_ehac270-T6` | **none published** | 📄 Sec 3.3.1 T2 (I, B) |
| `pesi`, `spesi` | `ehz405` | 📄 | 📄 T18 | 📄 (IIa, B) |
| `geneva` | `ehz405` | ✅ `tbl_ehz405-T5` | ✅ same table | 📄 `tbl_ehz405-T17` (I, A) |
| `pah_risk_3strata` | `ehac237` | ✅ `tbl_ehac237-T16` | ✅ same table | 📄 no class assigned |
| `pah_risk_4strata` | `ehac237` | ✅ `tbl_ehac237-T18` | ✅ same table | 📄 no class assigned |
| `reveal2`, `reveal2_lite` | `ehac237` §6.2.7 | 📄 | 📄 | 📄 referenced |
| `hcm_risk_scd` | `ehad194` | 📄 | 📄 4 / 6 | 📄 referenced |
| `lmna_risk_vta`, `pln_risk` | `ehad194` | 📄 | 📄 5 / 15 | 📄 T21 (IIa, C) |
| `lqts_diagnostic_score` | `ehac262` | 📄 `tbl_ehac262-T10` | 📄 same | 📄 diagnostic criterion, no class |
| `duke_treadmill` | `ehae177` | 📄 | 📄 5 / −10 | ✅ `tbl_ehae177-ILT14` (I, B) |
| `khorana` | `ehac244` | ❓ Khorana 2015 | ❓ 0 / 1–2 / ≥3 | ✅ action at **≥2** via `chk_072_07_856b54d0` |

### 3.1 Two findings this table produced

**Definition, bands and recommendation are three different nodes.** For `score2` the Class I recommendation is `tbl_ehab484-T23` while the age-stratified cut-offs come from `tbl_ehab484-T5`. The repo cites T23 throughout and never cites T5 — the 2.5/7.5 and 5/10 boundaries currently have no source anywhere in the project.

**Clinical actions attach to thresholds, not to bands.** `chk_072_07_856b54d0` supports apixaban thromboprophylaxis at **Khorana ≥ 2**, but `khorana.py` bands are `low`(0) / `intermediate`(1–2) / `high`(≥3). A score of 2 is `intermediate` with no action attached, while the guideline says treat. An agent reading only `band: "intermediate"` under-treats that patient. `duke_treadmill` shows the same from the other direction — `chk_021_03_6bfde87d` attaches an action to the **low-risk** band ("good prognosis with limited need for downstream testing"), which only makes sense because Duke is inverted.
