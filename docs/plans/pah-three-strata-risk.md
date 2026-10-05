# Implementation Plan — ESC/ERS Three-Strata PAH Risk Model (1-year mortality)

**Status:** ✅ Implemented (2026-10-04, uncommitted) — `pah_risk_3strata`. Decisions resolved as recommended in §4; one refinement recorded in §4.6a.
**Gap reference:** `missing.md` §1 item #1 (highest-priority candidate), §5 suggested order step 1
**Primary source:** 2022 ESC/ERS PH guidelines (`ehac237`), Table 16 `tbl_ehac237-T16` — "Comprehensive risk assessment in pulmonary arterial hypertension (three-strata model)"
**Reference implementation studied:** https://www.pahriskcalculatoreu.com/ (single page, "2022 ESC/ERS Baseline Risk Score Calculator")

---

## 1. What we are implementing

A multi-parameter **baseline** (treatment-naive / at-diagnosis) risk stratification for WHO Group 1 PAH. Each of 10 guideline variables is graded 1 (low), 2 (intermediate) or 3 (high). The risk score is the **mean of the graded variables**, and the mean maps to three strata with estimated 1-year mortality:

| Mean score | Stratum | Est. 1-year mortality |
|---|---|---|
| 1.0 – <1.5 | low | <5% |
| 1.5 – <2.5 | intermediate | 5–20% |
| 2.5 – 3.0 | high | >20% |

This is the model the guideline itself recommends at diagnosis (`chk_054_06`):

> *"For risk stratification at diagnosis, use of the three-strata model is recommended taking into account as many factors as possible (T16), with a strong emphasis on disease type, WHO-FC, 6MWD, BNP/NT-proBNP, and haemodynamics."*

It is **not** the follow-up tool — that is the four-strata simplified tool (T18, `missing.md` #2), which stays out of scope here (§12).

---

## 2. Reference implementation analysis (`pahriskcalculatoreu.com`)

Fetched and read in full (single HTML page, ~850 KB incl. base64 print image; all logic is inline JS).

**Structure**
- 10 rows × 3 columns; each cell is a button that sets that row's value to `1`, `2` or `3` (clicking the same cell again resets the row to `0`/unscored).
- Row score cells default to `0`; a `scanRowValue()` function counts non-zero rows.
- `showRowResult()` computes `sum(row values) / count(scored rows)` and renders it with `toFixed(1)`.
- Guard: `if (count < 3)` → no result shown. **"At least 3 variables must be selected to receive a risk score."**
- Colour bands confirm the thresholds: Low `1 to <1.5`, Intermediate `1.5 to <2.5`, High `2.5 to 3`.
- Footer attribution: *"The parameters and thresholds … are taken from the 2022 ESC/ERS Guidelines for PAH. The scoring methodology (1=low risk, 2=intermediate risk, 3=high risk) was adapted from the Swedish PAH Registry."*

**Key observations that shape our design**
1. **No numeric inputs.** The clinician picks the stratum per row; the tool never derives a grade from a raw value (6MWD, BNP, echo and cath numbers are only shown as cell labels). This is the single biggest UX/ergonomics gap we can improve on (§4.3).
2. **Composite rows are single-choice.** Echo (RA area + TAPSE/sPAP + effusion), cMRI (RVEF + SVI + RVESVI), CPET (peak VO₂ + VE/VCO₂ slope) and haemodynamics (RAP + CI + SVI + SvO₂) each collapse to one grade, even though they contain 2–4 sub-criteria that can disagree. The guideline explicitly leaves this to *"a clinician's best judgment"*. We need an explicit, testable rule (§4.4).
3. **Guideline quirk reproduced verbatim:** "Signs of right HF" is *Absent* in **both** the low and intermediate columns and *Present* in high. So "absent" is genuinely ambiguous between 1 and 2 points — the site lets you click either column. We must not silently pick one (§4.5).
4. **Implementation bugs we should not copy:** `if (x.textContent !== "0" || null)` (accidentally works), `if (resultValue = 0)` (assignment, dead branch), `count` as an implicit global, and display-only rounding to 1 dp with classification on the unrounded value.
5. **Provenance/licensing:** the site is hosted by United Therapeutics and shows a terms-of-use alert on load. We implement the **guideline table** plus the SPAHR point methodology (Düner et al., *Lancet Respir Med* 2018; Spriet et al., 2019) — we do **not** copy their HTML/JS. Our implementation is written from `tbl_ehac237-T16` and the primary literature, and cites both.

---

## 3. Primary-source verification (corpus nodes to cite in code + docs)

| Node | Episode | What it pins down |
|---|---|---|
| `tbl_ehac237-T16` | ehac237 | The full 10-variable table with verbatim cut-offs (§5). Single source of truth for thresholds. |
| `chk_054_01` | ehac237 | 2015 strata were <5% / 5–10% / >10%; registry data pushed intermediate to 5–20% and high to >20% → we use the **2022** bands. |
| `chk_054_02` | ehac237 | Three-strata is the revised model; REVEAL 2.0 / REVEAL Lite 2 are the "other tools" (already implemented). |
| `chk_054_03` | ehac237 | SPAHR **modified mean** sub-stratification of intermediate: low–intermediate 1.5–1.99, high–intermediate 2.0–2.49. Optional extra output (§4.7). |
| `chk_054_05` | ehac237 | *"The original three-strata SPAHR/COMPERA risk tool was developed with at least two variables available… It is therefore recommended to use at least these three variables [WHO-FC, 6MWD, BNP/NT-proBNP]."* → basis for the minimum-variable rule (§4.6). |
| `chk_054_06` | ehac237 | Three-strata = at diagnosis; four-strata = follow-up. Wording for `description` and docs. |
| `chk_052_03` | ehac237 | **2015** biomarker cut-offs were BNP <50/50–300/>300 and NT-proBNP <300/300–1400/>1400. T16 footnote d replaced them with the REVEAL-harmonised values. Do not use the old ones. |
| `chk_050_01` | ehac237 | Haemodynamic SVI (>38 / <31 mL/m²) was newly added in 2022 — explains why older calculators omit it. |
| `chk_049_04` | ehac237 | cMRI variables and their provenance (Sec 6.2.2.2). |
| `tbl_ehac237-T18` | ehac237 | Four-strata sibling — out of scope, but the naming scheme should leave room for it (§4.1). |

---

## 4. Design decisions

### 4.1 Calculator id, module and class names

**Recommendation:** id **`pah_risk_3strata`**, module `cardioriskmcp/calculators/pah_risk_3strata.py`, classes `PahRisk3StrataInput` / `PahRisk3StrataCalculator`.

- Existing PAH ids are `reveal2`, `reveal2_lite`; the new id must make provenance obvious so an LLM picking between three PAH tools does not confuse them.
- Leaves a clean slot for the future four-strata tool as `pah_risk_4strata` (T18).
- Alternatives considered: `esc_ers_pah_risk` (explicit but long, and no natural 4-strata sibling), `pah_three_strata` (fine, slightly less searchable), `pah_risk` (too generic — collides conceptually with REVEAL).

**`score_unit`: `"points"`.** The value is a *mean grade* (float, 1.0–3.0), not an integer sum. `CalculatorResult.score` is already `float`, so no core change is needed. This is the first points-based calculator in the repo whose score is fractional — worth stating in `description` so callers don't expect integers.

**`description` (MCP-visible, follows the `reveal2` pattern of embedding the bands):**

> "ESC/ERS three-strata baseline risk model stratifies 1-year mortality risk in treatment-naive WHO Group 1 pulmonary arterial hypertension using up to 10 guideline variables (Table 16, 2022 ESC/ERS). Each graded variable scores 1 (low), 2 (intermediate) or 3 (high); the score is the mean of the graded variables (1.0-3.0). At least 3 variables must be graded. Low: 1.0 to <1.5 (<5% 1-year mortality), Intermediate: 1.5 to <2.5 (5-20%), High: 2.5-3.0 (>20%). Use at diagnosis; for follow-up use the four-strata tool."

### 4.2 Uniform grade model

One shared enum drives everything:

```python
class StratumGrade(StrEnum):
    LOW = "low"            # 1 point
    INTERMEDIATE = "intermediate"  # 2 points
    HIGH = "high"          # 3 points
```

with a `_normalize_stratum_grade` `BeforeValidator` (case-insensitive; also accepts the synonyms `low risk`, `int`, `interm`, `high risk`) following the `_normalize_who_subgroup` / `_normalize_cancer_type` pattern already in `reveal2.py` and `khorana.py`.

All 10 variables are **optional** grade fields (`*_grade`), because the model is explicitly designed to work with an incomplete set of variables.

### 4.3 Grade-only vs raw-measurement inputs — **the main interface decision**

Three options:

| Option | Shape | Pros | Cons |
|---|---|---|---|
| **A. Grade-only** (mirrors the website) | 10 optional `*_grade` enums | Smallest surface, zero derivation ambiguity, exactly reproduces the reference tool | LLM must pre-grade everything; throws away the numbers clinicians actually have; no help applying cut-offs |
| **B. Raw-only** | numeric fields, calculator derives grades | Best ergonomics; deterministic cut-off application | Impossible for the ambiguous rows (signs of right HF, symptom progression, syncope); forces a rule for disagreeing sub-criteria |
| **C. Both, grade wins** (recommended) | 10 optional `*_grade` + optional raw measurements | Matches guideline intent ("as many factors as possible" + clinician judgment); degrades gracefully; testable in isolation | Larger schema; needs an explicit conflict rule |

**Recommendation: C**, delivered in two commits so each is independently shippable:

- **Phase 1 — grade-only.** `pah_risk_3strata.py` with 10 optional `*_grade` fields, aggregation, bands, tests, docs. This alone closes the `missing.md` gap and is a faithful reproduction of the reference calculator.
- **Phase 2 — derivation layer.** Optional raw-measurement fields plus pure helper functions `_grade_six_minute_walk(m) -> StratumGrade`, `_grade_bnp(ng_l)`, `_grade_nt_probnp(ng_l)`, `_grade_who_fc(cls)`, `_grade_echo(...)`, `_grade_cpet(...)`, `_grade_cmri(...)`, `_grade_haemodynamics(...)`. Each helper is unit-testable at every boundary without touching the calculator.

**Conflict rule (Phase 2):** if a `*_grade` and its raw measurements are both supplied and disagree → raise `ValueError` naming the variable, the supplied grade and the derived grade. Silent precedence is the wrong default for a clinical tool; the registry already wraps `ValidationError` into a clear message. (Alternative: grade wins + a `warnings` entry — cheaper for LLM callers, weaker safety. Flagged in §13.) **Refined in §4.6a: the hard error applies only to single-criterion variables.**

**Field naming:** flat, prefixed, repo-style (no nested sub-models — every existing calculator is flat, and flat schemas keep `get_calculator_schema` simple):

```
# clinical observations
signs_of_right_hf_grade            # no raw form (see 4.5)
progression_of_symptoms_grade      # no raw form
syncope_grade                      # no raw form
who_functional_class               # Optional[int] 1-4  → I/II=1, III=2, IV=3
six_minute_walk_distance_m         # Optional[int] — graded strictly by value, no override (see 4.6b)
# CPET
peak_vo2_ml_kg_min                 # Optional[float]  (preferred form of the peak VO2 criterion)
peak_vo2_pct_predicted             # Optional[float]  (used only when the absolute value is absent)
ve_vco2_slope                      # Optional[float]
# biomarkers (mutually exclusive, mirrors reveal2)
bnp_ng_l                           # Optional[float]
nt_probnp_ng_l                     # Optional[float]
# echocardiography
echo_ra_area_cm2                   # Optional[float]
echo_tapse_over_spap_mm_mmhg       # Optional[float]
echo_pericardial_effusion          # Optional[Literal["none","minimal","moderate_large"]]
# cardiac MRI
cmri_rvef_pct                      # Optional[float]
cmri_svi_ml_m2                     # Optional[float]
cmri_rvesvi_ml_m2                  # Optional[float]
# haemodynamics (RHC)
rap_mmhg                           # Optional[float]
cardiac_index_l_min_m2             # Optional[float]
cath_svi_ml_m2                     # Optional[float]
svo2_pct                           # Optional[float]
```

**Name-collision trap:** SVI appears twice with different cut-offs — cMRI SVI (>40 / 26–40 / <26) and catheter SVI (>38 / 31–38 / <31). They **must** be separate fields (`cmri_svi_ml_m2` vs `cath_svi_ml_m2`) and the docstrings must say so. Same for "pericardial effusion" here (3-level) vs `reveal2.pericardial_effusion` (boolean).

**Units:** BNP/NT-proBNP are ng/L in T16 and pg/mL in the REVEAL calculators — numerically identical. State "ng/L (≡ pg/mL)" in the field description so an LLM extracting from a note does not convert.

### 4.4 Disagreeing sub-criteria inside one composite row

For CPET, echo, cMRI and haemodynamics the guideline lists several sub-criteria per stratum and defers to clinician judgment. When raw sub-values are supplied and imply different grades we need a deterministic rule.

| Rule | Behaviour | Comment |
|---|---|---|
| Worst (max) grade | any high sub-criterion ⇒ row = high | Conservative, but over-weights a single outlier |
| Mean of sub-grades, half-up | echo = mean(RA area grade, TAPSE/sPAP grade, effusion grade) rounded half-up | Mirrors the model's own averaging philosophy; symmetric; easy to test |
| Error on disagreement | force the clinician to supply the row grade | Most honest, most friction |

**Recommendation: mean of the available sub-grades, rounded half-up** (ties go to the higher grade), with the per-sub-criterion grades exposed in the result so a human can see what happened and override with `*_grade`. Document it in the class docstring and in `docs/calculators.md` as an implementation convention, **not** a guideline rule.

One correction found in review: Table 16 writes peak VO₂ **once**, in two units ("Peak VO₂ >15 mL/min/kg (>65% pred.)"). Counting `peak_vo2_ml_kg_min` and `peak_vo2_pct_predicted` as two sub-criteria gave one criterion double weight, so the row could change stratum depending on which unit the caller happened to have. As built, peak VO₂ contributes exactly one sub-grade: the absolute value wins, percent predicted is used only when it is absent, and a disagreement between the two is reported in `warnings`.

### 4.5 The "Signs of right HF" ambiguity

T16 says *Absent* for low **and** intermediate, *Present* for high. There is no measurement to derive from, and "absent" cannot be mapped to a unique point value.

**Recommendation:** expose it as a plain `StratumGrade` field whose description states the quirk verbatim:

> "Clinical signs of right heart failure. In Table 16 both low-risk and intermediate-risk are 'absent'; high-risk is 'present'. Choose 'low' or 'intermediate' by clinical judgment when signs are absent — the choice changes the mean score."

Rejected alternatives: a boolean `signs_of_right_hf` (cannot express 1 vs 2), or defaulting "absent" to 1 (biases every patient toward low risk) or to 2 (biases toward intermediate, which already holds 60–70% of patients per `chk_054_02`).

### 4.6 Minimum number of graded variables

- Reference site: hard requirement of **≥3**.
- Guideline (`chk_054_05`): the SPAHR/COMPERA three-strata tool was *developed with at least two* variables available, and *"it is therefore recommended to use at least these three variables"* (WHO-FC, 6MWD, BNP/NT-proBNP).

**Recommendation:** enforce **≥3 graded variables** via a `model_validator(mode="after")` (same style as `check_bnp_ntprobnp_mutual_exclusivity` in `reveal2.py`), with an error message that lists which variables are accepted. Additionally emit a soft `warnings` entry when the three high-yield variables (WHO-FC, 6MWD, BNP/NT-proBNP) are not all graded — a warning, not an error, because the guideline's "as many factors as possible" wording tolerates other combinations.

### 4.6a Conflict rule as built: strict rows vs composite rows

The single hard-error rule in §4.3 collided with the composite override in §4.4: if a clinician overrides an echo row whose sub-criteria disagree, that override *is* a supplied-vs-derived disagreement, so a blanket error would have made overrides impossible. As implemented, `_VariableGrades.strict` splits the two cases:

| Row type | Variables | Supplied grade contradicts derived grade |
|---|---|---|
| **Single-criterion** (unambiguous Table 16 cut-offs) | WHO-FC, 6MWD, BNP/NT-proBNP | `ValueError` — caller error, never silently resolved |
| **Composite** (2–4 sub-criteria, guideline defers to judgment) | CPET, echocardiography, cMRI, haemodynamics | Accepted as a clinician override; recorded in `warnings` |

### 4.6b 6MWD has no override

Review finding: `docs/calculators.md` promised a `six_minute_walk_distance_grade` override while the strict-conflict rule rejected it. Resolved in favour of the guideline arithmetic — **6MWD is graded strictly by its value** (>440 / 165–440 / <165 m) and the override field was removed. Table 16 footnote c (6MWD depends on age, height, comorbidity) stays as clinical context in the docs, not as an escape hatch in the API.

### 4.7 Aggregation, rounding and reporting

```
graded = [g for g in per_variable_grades if g is not None]
n      = len(graded)              # ≥ 3 enforced
total  = sum(graded)              # 3..30
mean   = total / n
score  = round(mean, 2)           # classification uses the UNROUNDED mean
```

- Classify on the unrounded mean; report `score` rounded to 2 dp. The website displays 1 dp (`toFixed(1)`) — we keep 2 dp so a 1.49 vs 1.5 boundary is visible to callers, and document the difference.
- **Floating-point boundary hazard:** `total/n` can land on a band edge (e.g. 3/2 = 1.5, 5/2 = 2.5). Use exact comparisons against `Fraction(total, n)` (or compare `total` vs `n * 1.5` / `n * 2.5` in integers) so `sum=3, n=2`-style cases never wobble. Add explicit boundary tests (§9).
- Optional (off by default): SPAHR **modified-mean** sub-strata from `chk_054_03` — `intermediate_low` 1.5–1.99, `intermediate_high` 2.0–2.49 — reported as an extra field, never as `risk_level`, so the canonical three-strata contract stays intact.

### 4.8 Result contract

`CalculatorResult` carries only `score`, `score_type`, `risk_level`. For this calculator the per-variable breakdown is genuinely useful (10 optional inputs, composite rows, clinician overrides).

- **Option A (minimal):** base result only. Breakdown is not returned. Zero core impact.
- **Option B (recommended):** additive subclass in the calculator module:

```python
class PahRisk3StrataResult(CalculatorResult):
    total_points: int
    variables_used: int
    variable_grades: dict[str, int]      # {"who_functional_class": 2, ...}
    estimated_one_year_mortality_pct: str  # "<5" | "5-20" | ">20"
    warnings: list[str] = []
```

`registry.calculate()` returns `calc.calculate(...).model_dump()`, so extra fields flow through to the MCP `calculate` tool untouched; `test_server.py` only asserts `score`/`score_type`, so the contract tests stay green. If Option B is adopted, record it as **ADR-0002** ("calculator-local result subclasses for per-variable breakdown") since it is the first departure from the shared result model.

**Related pre-existing inconsistency found while planning:** `README.md` (API example, ~line 155) shows a `metadata.details` / `metadata.recommendation` response shape that `CalculatorResult` does not produce for any calculator. Either fix the README example or make Option B the documented pattern — do not leave both.

### 4.9 Risk-level vocabulary

Use `low` / `intermediate` / `high` — matches `reveal2`, `reveal2_lite`, `grace2`, `khorana`, `hcm_risk_scd` (the repo's other `intermediate` users). Do not introduce `moderate` (used by CHA2DS2-VASc/HAS-BLED/Duke) for a score whose guideline columns are literally "Intermediate risk".

---

## 5. Normative threshold spec (verbatim from `tbl_ehac237-T16`)

Boundary convention: where the guideline writes `>X` for low and `X–Y` for intermediate, the boundary value belongs to **intermediate**; where it writes `<X` for high and `X–Y` for intermediate, the boundary belongs to **intermediate**. Every row below is therefore "low if strictly beyond, high if strictly beyond, otherwise intermediate".

| # | Variable | Low (1 pt) | Intermediate (2 pts) | High (3 pts) |
|---|---|---|---|---|
| 1 | Signs of right HF | Absent | Absent | Present |
| 2 | Progression of symptoms / clinical manifestations | No | Slow | Rapid |
| 3 | Syncope | No | Occasional¹ | Repeated² |
| 4 | WHO-FC | I, II | III | IV |
| 5 | 6MWD³ | >440 m | 165–440 m | <165 m |
| 6 | CPET | peak VO₂ >15 mL/min/kg (>65% pred); VE/VCO₂ slope <36 | peak VO₂ 11–15 (35–65% pred.); slope 36–44 | peak VO₂ <11 (<35% pred.); slope >44 |
| 7 | BNP⁴ / NT-proBNP⁴ | BNP <50 ng/L; NT-proBNP <300 ng/L | BNP 50–800; NT-proBNP 300–1100 | BNP >800; NT-proBNP >1100 |
| 8 | Echocardiography | RA area <18 cm²; TAPSE/sPAP >0.32 mm/mmHg; no pericardial effusion | RA area 18–26; TAPSE/sPAP 0.19–0.32; minimal effusion | RA area >26; TAPSE/sPAP <0.19; moderate or large effusion |
| 9 | cMRI⁵ | RVEF >54%; SVI >40 mL/m²; RVESVI <42 mL/m² | RVEF 37–54%; SVI 26–40; RVESVI 42–54 | RVEF <37%; SVI <26; RVESVI >54 |
| 10 | Haemodynamics | RAP <8 mmHg; CI ≥2.5 L/min/m²; SVI >38 mL/m²; SvO₂ >65% | RAP 8–14; CI 2.0–2.4; SVI 31–38; SvO₂ 60–65% | RAP >14; CI <2.0; SVI <31; SvO₂ <60% |

¹ *"Occasional syncope during heavy exercise or occasional orthostatic syncope in a stable patient."*
² *"Repeated episodes of syncope even with little or regular physical activity."*
³ *"Observe that 6MWD is dependent upon age, height, and burden of comorbidities."*
⁴ 2022 update harmonised with the four-strata model (REVEAL-derived); replaces the 2015 cut-offs BNP <50/50–300/>300 and NT-proBNP <300/300–1400/>1400 (`chk_052_03`).
⁵ Adapted from Sec 6.2.2.2 (`chk_049_04`).

**Documented gap in the source:** CI is written `≥2.5` (low), `2.0–2.4` (intermediate), `<2.0` (high) — values in (2.4, 2.5) are unclassified. **Resolution rule:** CI ≥2.5 → low; 2.0 ≤ CI < 2.5 → intermediate; <2.0 → high. Note this in the code comment and in `docs/calculators.md`.

**Suggested input ranges** (`ge`/`le`, in the style of `reveal2`): 6MWD 0–1000 m; BNP 0–5000; NT-proBNP 0–50000; peak VO₂ 1–50 and %pred 5–150; VE/VCO₂ slope 5–100; RA area 5–100 cm²; TAPSE/sPAP 0–5; RVEF 0–80%; SVI/RVESVI 1–200; RAP 0–60 mmHg; CI 0.5–10; SvO₂ 20–100%.

---

## 6. Module skeleton

```
cardioriskmcp/calculators/pah_risk_3strata.py
  ├─ StratumGrade (StrEnum) + _normalize_stratum_grade
  ├─ _GRADE_VALUES: dict[StratumGrade, int] = {LOW:1, INTERMEDIATE:2, HIGH:3}
  ├─ _VARIABLE_NAMES: tuple[str, ...]           # canonical 10 keys, stable order
  ├─ _MIN_GRADED_VARIABLES = 3
  ├─ Phase 2 helpers: _grade_six_minute_walk, _grade_bnp, _grade_nt_probnp,
  │   _grade_who_fc, _grade_cpet, _grade_echo, _grade_cmri, _grade_haemodynamics
  ├─ PahRisk3StrataInput(CalculatorInput)
  │   ├─ 10 optional *_grade fields (+ raw fields)
  │   ├─ @model_validator: bnp_ng_l XOR nt_probnp_ng_l   (copy reveal2 pattern)
  │   ├─ @model_validator: grade-vs-derived conflicts    (Phase 2)
  │   └─ @model_validator: ≥3 graded variables
  ├─ PahRisk3StrataResult(CalculatorResult)      # Option B only
  └─ PahRisk3StrataCalculator(BaseCalculator[PahRisk3StrataInput])
      ├─ name = "pah_risk_3strata"
      ├─ description = §4.1 string
      ├─ score_unit = "points"
      ├─ get_input_model()
      ├─ _calculate_from_validated()  → grades → total/n → band
      └─ _get_risk_level(score, validated_input=None)  # exact band edges
```

Also update `cardioriskmcp/calculators/__init__.py` (explicit import list — the registry auto-discovers modules, but the file keeps the public surface consistent).

---

## 7. Validation and edge-case matrix

| Case | Behaviour |
|---|---|
| Fewer than 3 graded variables | `ValueError` from the input model → registry wraps as "Input validation error for calculator 'pah_risk_3strata': …" |
| Both `bnp_ng_l` and `nt_probnp_ng_l` | `ValueError` (mirrors `reveal2`) |
| `*_grade` supplied and raw values disagree | `ValueError` naming variable, supplied grade, derived grade (Phase 2) |
| Raw value exactly on a cut-off | intermediate (per §5 convention) — one test per boundary |
| CI in (2.4, 2.5) | intermediate, per the documented gap rule |
| Mean exactly 1.5 / 2.5 | `intermediate` / `high` (bands are `[1,1.5)`, `[1.5,2.5)`, `[2.5,3]`) |
| All 10 graded low / all high | 1.0 → `low`; 3.0 → `high` |
| Only 3 graded, all high | 3.0 → `high` |
| Graded set missing WHO-FC/6MWD/BNP | result returned with a `warnings` entry (Option B) |
| Non-PAH PH (groups 2–5) | out of scope; `description` and docs say "WHO Group 1 PAH, baseline/untreated" |
| Follow-up (on therapy) use | docs warn: use the four-strata tool (T18) |
| Age/sex/renal function | **not** inputs (unlike REVEAL); note in docs so users don't expect REVEAL parity |

---

## 8. Documentation and repo bookkeeping

1. **`README.md`**
   - Calculator table: add row — `| pah_risk_3strata | Pulmonary Hypertension | Baseline 1-year mortality risk (ESC/ERS 3-strata) | ESC/ERS PAH 2022 (Table 16) | Guideline-recommended at diagnosis (no class assigned) |`
   - Counts: `24 calculators` → `25` (three places: badge line 17, prose line 34, plus the "24 … implemented" phrasing); test badge `516` → actual (currently **520** collected before this change, ~575 after).
   - Fix the stale `metadata` response example (§4.8) if Option B is adopted.
2. **`docs/calculators.md`** — new section "ESC/ERS Three-Strata PAH Risk (baseline)" above "REVEAL 2.0 / REVEAL Lite 2", with: the `chk_054_06` quote; the 2015→2022 mortality-band change (`chk_054_01`); footnote d on biomarker cut-offs; footnote c on 6MWD dependence; the CI gap rule; the sub-criterion averaging convention; and the known limitation that 60–70% of patients fall into intermediate (`chk_054_02`). Cross-link the three PAH tools and state when to use each (baseline vs follow-up vs US-registry-derived).
3. **`missing.md`** — remove item #1 from §1, add `pah_risk_3strata` to the "Baseline (implemented)" list, and tick step 1 of §5.
4. **`docs/adr/0002-calculator-result-subclasses.md`** — only if Option B is chosen.
5. **Commit style** — repo uses conventional commits: `feat: Add ESC/ERS three-strata PAH risk calculator`.

---

## 9. Test plan — `tests/test_pah_risk_3strata.py`

Follows the structure of `tests/test_khorana.py` / `tests/test_reveal2.py` (fixture `calculator`, `_valid_data(overrides)` helper, docstring per test).

**`TestInputModel`** (~12 tests)
- minimal valid input (exactly 3 grades); all 10 grades; grade normalization (`"Low"`, `"INTERMEDIATE"`, `"high risk"`, whitespace); invalid grade string; BNP+NT-proBNP mutual exclusivity; fewer-than-3 rejection with a message that names the accepted variables; out-of-range raw values; `who_functional_class` domain 1–4; grade-vs-derived conflict rejection (Phase 2); `model_dump`/schema sanity.

**`TestCalculatorMetadata`** (4) — `name == "pah_risk_3strata"`, description mentions the three bands and "1-year", `score_unit == "points"`, `get_input_model()` / `get_input_schema()` shape.

**`TestVariableGrading`** (Phase 2, ~24 tests) — one low/at-boundary/high case per measurable sub-criterion: 6MWD 441/440/165/164; BNP 49/50/800/801; NT-proBNP 299/300/1100/1101; WHO-FC 1,2→1 and 3→2 and 4→3; RA area 17/18/26/27; TAPSE/sPAP 0.33/0.32/0.19/0.18; effusion none/minimal/moderate-large; RVEF 55/54/37/36; cMRI SVI 41/40/26/25; RVESVI 41/42/54/55; RAP 7/8/14/15; CI 2.5/2.45/2.0/1.9; cath SVI 39/38/31/30; SvO₂ 66/65/60/59; peak VO₂ 15.1/15/11/10.9; VE/VCO₂ 35/36/44/45.

**`TestCompositeAgreement`** (Phase 2, ~4) — echo sub-criteria all-agree; 2-of-3 disagree → mean half-up; 1-of-4 outlier does not dominate; explicit `*_grade` overrides derived values.

**`TestAggregationAndBands`** (~14) — all-low 10 vars → 1.0/`low`; all-high → 3.0/`high`; (1,1,2) → 1.33/`low`; (1,2,2) → 1.67/`intermediate`; (2,2,3) → 2.33/`intermediate`; (2,3,3) → 2.67/`high`; boundary `sum=3,n=2`-equivalents at 1.5 and 2.5; 2-dp rounding (2/3 → 1.67, 5/3 → 1.67); `variables_used` and `total_points` extras.

**`TestGetRiskLevel`** (~6) — direct `_get_risk_level` calls at 1.0, 1.49, 1.5, 2.49, 2.5, 3.0.

**`TestReferenceParity`** (~6, table-driven) — hand-checked cases that reproduce the website's output to 1 dp, e.g. the SPAHR-style scenarios; each case documents the button sequence that produces it, so a reviewer can re-run it in the browser.

**`tests/test_registry.py`** — add `"pah_risk_3strata"` to `EXPECTED_CALCULATOR_IDS`; bump `len(descriptions) >= 24` → `>= 25`; add one `registry.calculate("pah_risk_3strata", {...})` end-to-end case.

**Manual verification step** — done. The reference tool's own page JavaScript was extracted and executed under a stub DOM (Node), then compared against this calculator over 16 scenarios spanning 2–10 graded variables: **15/16 identical** in both the one-decimal mean and the stratum; the 16th (2 graded variables) is blank on the site and a validation error here — the same refusal in different form.

---

## 10. Implementation sequence

| # | Step | Files | Est. |
|---|---|---|---|
| 1 | Constants + `StratumGrade` + normalizers + Phase 1 input model | `calculators/pah_risk_3strata.py` | 0.5 h |
| 2 | Calculator: grading, aggregation, bands, `_get_risk_level` | same | 0.5 h |
| 3 | Phase 1 tests (input, metadata, aggregation, bands, parity) | `tests/test_pah_risk_3strata.py` | 1 h |
| 4 | Register + registry test update | `calculators/__init__.py`, `tests/test_registry.py` | 10 min |
| 5 | Phase 2 raw-measurement helpers + conflict validation | calculator module | 1.5 h |
| 6 | Phase 2 tests (boundary matrix, composite agreement) | test module | 1.5 h |
| 7 | Docs: README row + counts, `docs/calculators.md`, `missing.md` | 3 files | 0.5 h |
| 8 | ADR-0002 (if Option B) + manual browser parity check | `docs/adr/` | 0.5 h |
| 9 | `pytest tests/ -q` green; conventional commit; optional GitHub issue with `ready-for-agent` | — | 0.5 h |

Total ≈ 6–7 h. Steps 1–4 are a shippable increment on their own.

---

## 11. Risks and pitfalls

- **Wrong cut-off vintage.** The 2015 BNP/NT-proBNP values still circulate in European validation papers (T16 footnote d says so explicitly). Use the 2022 values; note the discrepancy in docs.
- **Silent grade invention** for "signs of right HF" (absent → 1 or 2) would bias every cohort. Keep it an explicit clinician choice.
- **SVI collision** (cMRI vs cath) — different cut-offs, must be different fields.
- **Baseline vs follow-up misuse** — the three-strata model is for at-diagnosis assessment; the treatment algorithm uses the four-strata tool at follow-up. Put this in `description`, not just docs, because the `description` is what the LLM sees when choosing a tool.
- **Intermediate-heavy output** — 60–70% of patients land in intermediate; do not "fix" it by moving band edges.
- **Float band edges** — use exact/Fraction comparisons plus boundary tests.
- **Registry bookkeeping** — forgetting `EXPECTED_CALCULATOR_IDS` or the README counts breaks CI and makes the README lie.
- **Attribution** — cite ESC/ERS Table 16 + SPAHR methodology; do not copy the vendor page's code or wording wholesale.
- **No runtime network dependency** — thresholds are hardcoded constants; the "no network calls" privacy claim in README stays true.

---

## 12. Explicitly out of scope

- **Four-strata simplified tool** (T18: WHO-FC, 6MWD, BNP/NT-proBNP; points 1–4; mean rounded to the nearest integer; strata low / intermediate-low / intermediate-high / high) — `missing.md` #2, since implemented as `pah_risk_4strata` (see `docs/plans/pah-four-strata-risk.md`). The two calculators deliberately do **not** share their threshold tables — each module is self-contained (ADR-0003).
- SPAHR **modified-mean** sub-stratification as a first-class output (kept as an optional extra field, §4.7).
- Longitudinal / follow-up comparison (baseline vs follow-up delta).
- Core changes to `CalculatorResult`, `BaseCalculator` or the registry (Option B subclasses locally; nothing in `core/` changes).

---

## 13. Decisions — resolved

All eight recommendations were accepted by the maintainer; the implementation follows them.

1. **id** — `pah_risk_3strata` ✅
2. **Interface** — Option C: grade fields plus raw measurements for the measurable rows ✅
3. **Conflict rule** — hard error ✅, refined to single-criterion rows only (§4.6a); composite rows accept a clinician override with a warning
4. **Composite disagreement** — mean of sub-grades, rounded half-up ✅ (ties to the worse grade)
5. **Minimum graded variables** — 3 ✅, plus a non-blocking warning when WHO-FC / 6MWD / BNP-NT-proBNP are missing
6. **Result extras** — `PahRisk3StrataResult` subclass ✅, recorded as ADR-0002
7. **Sub-strata** — reported as `intermediate_substratum` (`intermediate_low` / `intermediate_high`) only when `risk_level == "intermediate"`; never changes `risk_level` ✅
8. **PR shape** — one change covering Phase 1 + Phase 2 ✅ (uncommitted; no commit made at the maintainer's request)

### Post-review corrections (two-axis code review against this plan)

| Finding | Resolution |
|---|---|
| Docs promised a 6MWD grade override that the strict-conflict rule rejected | Override field removed; 6MWD graded strictly by value (§4.6b), docs corrected |
| Peak VO₂ counted as two sub-criteria, double-weighting one criterion | Single criterion; absolute value preferred, percent predicted as fallback, disagreement reported (§4.4) |
| Planned `int` grade synonym not implemented | Added to `_normalize_stratum_grade` |
| §9 manual verification against the reference tool not performed | Done by executing the vendor page JS under a stub DOM; 15/16 scenarios identical |

Suite after the corrections: **658 tests** (520 before this work).

### Delivered

| Artifact | File |
|---|---|
| Calculator | `cardioriskmcp/calculators/pah_risk_3strata.py` |
| Registration | `cardioriskmcp/calculators/__init__.py` |
| Tests (138 new; suite 520 → 658) | `tests/test_pah_risk_3strata.py`, `tests/test_registry.py` |
| Calculator table row, counts, corrected response example | `README.md` |
| Guideline reference + caveats | `docs/calculators.md` |
| Gap closed | `missing.md` |
| Result-subclass decision | `docs/adr/0002-calculator-result-subclasses.md` |
