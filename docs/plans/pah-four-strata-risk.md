# Implementation Plan — Simplified Four-Strata PAH Risk Tool (COMPERA 2.0)

**Status:** Implemented — `cardioriskmcp/calculators/pah_risk_4strata.py`, `tests/test_pah_risk_4strata.py`. Five of the six decisions in §11 were taken as recommended; **§4.7 was reversed** (no shared module — each calculator is self-contained, see ADR-0003). See §12 for what shipped beyond the plan.
**Gap reference:** `missing.md` §1 item #2, §5 suggested order step 2
**Primary source:** 2022 ESC/ERS PH guidelines (`ehac237`), Table 18 `tbl_ehac237-T18` — "Variables used to calculate the simplified four-strata risk-assessment tool"
**Derivation study:** Hoeper MM et al. **COMPERA 2.0: a refined four-stratum risk assessment model for pulmonary arterial hypertension.** *Eur Respir J* 2022;60(1):2102311 — PMID 34737226, PMC9260123
**External validation:** Boucly A et al. **External validation of a refined four-stratum risk assessment score from the French pulmonary hypertension registry.** *Eur Respir J* 2022;59(6):2102419 — PMID 34737227, PMC9245192
**Sibling:** `pah_risk_3strata` (already implemented) — `docs/plans/pah-three-strata-risk.md`

---

## 0. Two corrections to the note in `missing.md`

1. **WHO-FC III is 3 points, not 2.** T18 places WHO-FC in the *intermediate-high* column; the intermediate-low cell for WHO-FC is literally `-` (no entry). So WHO-FC maps I/II → 1, III → **3**, IV → 4, and **WHO-FC can never contribute 2 points**. COMPERA 2.0 explains why: only 7 patients were FC I, and FC II has repeatedly shown good long-term survival, so I and II stay grouped as one low-risk group.
2. **The rounding rule is settled — round to the nearest integer.** T18's footnote says "rounding to the next integer", which reads like a ceiling. The derivation and validation papers resolve it: COMPERA 2.0 says "the mean was calculated by dividing the sum of all grades by the number of variables and rounding to the next integer", and the FPHR validation states the bands explicitly: *"an average score of <1.5 classified a patient as low risk, a score of 1.5–2.49 was intermediate-low risk, 2.5–3.49 was intermediate-high risk and ≥3.5 was classified as high risk"*, with the average *"rounded to the nearest integer"*. A ceiling rule would contradict those published bands, so **nearest-integer (half-up)** is what we implement.

---

## 1. What we are implementing

A **3-variable** risk model that subdivides intermediate risk, used mainly at **follow-up** on PAH-targeted therapy. Each variable is graded 1–4; the score is the mean of the three grades, rounded to the nearest integer.

| Mean score | Rounded | Stratum | Observed 1-year mortality |
|---|---|---|---|
| <1.5 | 1 | low | 0–3% |
| 1.5 – <2.5 | 2 | intermediate-low | 2–7% |
| 2.5 – <3.5 | 3 | intermediate-high | 9–19% |
| ≥3.5 | 4 | high | >20% |

Mortality bands are the **observed** 1-year rates quoted by the guideline (`chk_054_04`): *"The observed 1-year mortality rates in the four risk strata were 0–3%, 2–7%, 9–19%, and >20%, respectively."*

Guideline intent (`chk_054_06`):

> *"At follow-up, the four-strata model (T18) is recommended as a basic risk-stratification tool, but additional variables should be considered as needed, especially right heart imaging and haemodynamics."*

and (`chk_054_04`): *"For these reasons, the four-strata model is included in the updated treatment algorithm (see F9)."*

Why it exists (`chk_054_02`, COMPERA results): 76% of patients at baseline and 64% at follow-up land in intermediate risk under the three-strata model; the four-strata model detects risk change in 49.2% of patients versus 31.1% for the three-strata model.

---

## 2. Normative variable table (verbatim `tbl_ehac237-T18`)

| Variable | Low (1) | Intermediate-low (2) | Intermediate-high (3) | High (4) |
|---|---|---|---|---|
| WHO-FC | I or II | — (no entry) | III | IV |
| 6MWD, m | >440 | 320–440 | 165–319 | <165 |
| BNP, ng/L | <50 | 50–199 | 200–800 | >800 |
| NT-proBNP, ng/L | <300 | 300–649 | 650–1100 | >1100 |

T18 footnotes: *"Risk is calculated by dividing the sum of all grades by the number of variables and rounding to the next integer."* / *"WHO-FC I and II are assigned 1 point as both are associated with good long-term survival."*

**Boundary convention** (same as `pah_risk_3strata`): a value written as `>X` for the better stratum and `X–Y` for the next one puts the boundary in the **worse** stratum. Concretely: 6MWD 440 → 2, 320 → 2, 319 → 3, 165 → 3, 164 → 4; BNP 50 → 2, 199 → 2, 200 → 3, 800 → 3, 801 → 4; NT-proBNP 300 → 2, 649 → 2, 650 → 3, 1100 → 3, 1101 → 4.

**Two gaps in the printed table:** 6MWD 319–320 m and NT-proBNP 649–650 ng/L. Resolution: keep `six_minute_walk_distance_m` an `int` (as in the 3-strata calculator) so the 6MWD gap cannot arise; for biomarkers use half-open bands — BNP `x<50`→1, `50≤x<200`→2, `200≤x≤800`→3, `x>800`→4; NT-proBNP `x<300`→1, `300≤x<650`→2, `650≤x≤1100`→3, `x>1100`→4 — and document it.

**Provenance of the cut-offs** (COMPERA 2.0 methods, worth a docs caveat): the 6MWD and BNP cut-offs were **adopted from REVEAL**; the NT-proBNP intermediate-low/intermediate-high split at **650 ng/L was derived inside the COMPERA database itself** (lowest log-rank p-value among 50 ng/L intervals between 300 and 1100 ng/L) because REVEAL Lite 2 offered no equivalent. That cut-off is the least externally robust number in the table.

---

## 3. Reachable scores — the normative test table

With all three variables required, `total ∈ [3, 12]` and `n = 3`, so only ten means are reachable. This table is the specification for the band tests:

| total | mean | stratum |
|---|---|---|
| 3 | 1.00 | low |
| 4 | 1.33 | low |
| 5 | 1.67 | intermediate_low |
| 6 | 2.00 | intermediate_low |
| 7 | 2.33 | intermediate_low |
| 8 | 2.67 | intermediate_high |
| 9 | 3.00 | intermediate_high |
| 10 | 3.33 | intermediate_high |
| 11 | 3.67 | high |
| 12 | 4.00 | high |

Note: with `n = 3` no mean can land exactly on a band edge (a half-integer would need `total = 1.5 × 3 = 4.5`), so half-up vs half-even rounding is unobservable **as long as all three variables are mandatory**. It becomes observable the moment a 2-variable input is allowed (e.g. total 5, n 2 → 2.5). This is the strongest argument for requiring all three.

---

## 4. Design decisions

### 4.1 id, module, classes

**Recommendation:** id **`pah_risk_4strata`**, module `cardioriskmcp/calculators/pah_risk_4strata.py`, classes `PahRisk4StrataInput` / `PahRisk4StrataCalculator`. Pairs with `pah_risk_3strata`; the two ids read as a set in `list_calculators` output.

**`score_unit`: `"points"`.**

**`description` (MCP-visible):**

> "COMPERA 2.0 simplified four-strata risk model estimates 1-year mortality in pulmonary arterial hypertension using three variables (WHO functional class, 6-minute walk distance, BNP or NT-proBNP; 2022 ESC/ERS Table 18). Each variable scores 1-4; the score is the mean of the three grades rounded to the nearest integer (1-4). All three variables are required. 1=low (<1.5, 0-3% 1-year mortality), 2=intermediate-low (1.5-2.49, 2-7%), 3=intermediate-high (2.5-3.49, 9-19%), 4=high (>=3.5, >20%). Recommended at follow-up on PAH-targeted therapy; use pah_risk_3strata for baseline assessment."

### 4.2 What `score` means — **the main decision**

| Option | `score` | Pros | Cons |
|---|---|---|---|
| **A (recommended)** | rounded integer 1–4 | exactly what the guideline and both papers report; `score` and `risk_level` cannot disagree; matches "1=low, 2=intermediate-low…" | loses the fractional mean unless exposed separately |
| B | unrounded mean (1.00–4.00) | symmetric with `pah_risk_3strata`, keeps precision | the published output is the integer; a caller comparing the two PAH tools sees different semantics |

**Recommendation: A**, with the fractional mean preserved in the result extras (`mean_score`, 2 dp) so nothing is lost. `risk_level` derived from the integer, and a test asserts the integer path and the FPHR band path agree for all 10 reachable means.

### 4.3 Inputs: raw values only, no grade overrides

All three variables are measurable with unambiguous cut-offs, so — unlike the 3-strata tool — there is no clinician-judgment row and no `*_grade` field. This also matches the decision already taken for 6MWD in `pah_risk_3strata`.

```
who_functional_class          int, 1-4   → I/II=1, III=3, IV=4
six_minute_walk_distance_m    int, 0-1000 → >440=1, 320-440=2, 165-319=3, <165=4
bnp_ng_l                      float, 0-5000   } mutually exclusive
nt_probnp_ng_l                float, 0-50000  }
```

Field names are deliberately identical to `pah_risk_3strata` so an LLM that has already extracted these values can feed either calculator unchanged.

### 4.4 All three variables required

Both the derivation (COMPERA 2.0 inclusion criterion: *"all three variables of interest (WHO FC, 6MWD, BNP or NT-proBNP) available at baseline"*) and the validation (FPHR excluded patients *"missing data for WHO FC, 6MWD and/or NT-proBNP/BNP"*) used complete data only, and the guideline says (`chk_054_05`): *"the four-strata model was developed and validated in patients for whom all three variables were available. It is therefore recommended to use at least these three variables for risk stratification."*

**Recommendation:** require WHO-FC **and** 6MWD **and** (BNP or NT-proBNP); raise a `ValueError` naming what is missing. Do **not** offer a 2-variable fallback — the tool was never validated that way, and §3 shows the rounding becomes ambiguous.

### 4.5 Risk-level vocabulary

`low`, `intermediate_low`, `intermediate_high`, `high`. These are exactly the values already used by `PahRisk3StrataResult.intermediate_substratum`, so the two PAH calculators speak the same language.

### 4.6 Result extras (per ADR-0002)

```python
class PahRisk4StrataResult(CalculatorResult):
    total_points: int            # 3-12
    variables_used: int          # always 3
    mean_score: float            # unrounded mean, 2 dp
    variable_grades: dict[str, int]   # {"who_functional_class": 3, "six_minute_walk_distance": 2, "biomarkers": 2}
    estimated_one_year_mortality_pct: str   # "0-3" | "2-7" | "9-19" | ">20"
    warnings: list[str] = []
```

Candidate warnings: NT-proBNP value within ±50 ng/L of the 650 cut-off (the data-derived boundary); a note when the caller supplies BNP/NT-proBNP that is implausibly low for the reported functional class — **no**, that last one is invented clinical logic; keep warnings to the boundary note only, or none.

### 4.7 Shared code with `pah_risk_3strata` — decision

Both calculators grade 6MWD, BNP/NT-proBNP and WHO-FC against threshold sets, with **different** cut-offs. The 3-strata review already flagged the repeated `if x > A … if x < B …` shape.

| Option | Shape | Trade-off |
|---|---|---|
| **A (recommended)** | new `cardioriskmcp/calculators/_pah_common.py` holding a table-driven grader (`grade_by_bands(value, bands)`) plus the two threshold tables; both calculators import it | removes the duplication the review flagged, keeps cut-offs declarative; touches the shipped 3-strata module, so its 138 tests must stay green |
| B | duplicate the graders in the new module | zero risk to shipped code; the duplication grows from 17 to ~21 functions |

**Recommendation: A**, done as a separate preparatory commit so the new calculator's diff stays readable.

**Reversed on implementation — option B was taken.** Option A was built (`calculators/_pah_common.py` with `Band`, `grade_by_bands` and both tables' cut-offs, imported by both calculators) and then removed: the shared module changed for two unrelated reasons (Table 18's half-open biomarker gaps vs Table 16's three-band rows), and reading one calculator stopped being enough to audit it. The rule is now recorded as `docs/adr/0003-self-contained-calculator-modules.md`: no cross-calculator imports, no `_common` modules under `calculators/`, shared behaviour belongs in `core/` instead. The duplication the review flagged is accepted deliberately.

---

## 5. Edge cases

| Case | Behaviour |
|---|---|
| Any of the three variables missing | `ValueError` naming the missing variable(s) |
| Both `bnp_ng_l` and `nt_probnp_ng_l` | `ValueError` (same validator shape as 3-strata) |
| WHO-FC out of 1–4 | Pydantic range error |
| 6MWD exactly 440 / 320 / 165 | 2 / 2 / 3 (boundary → worse stratum) |
| BNP exactly 50 / 200 / 800 | 2 / 3 / 3 |
| NT-proBNP exactly 300 / 650 / 1100 | 2 / 3 / 3 |
| NT-proBNP in (649, 650) | 2 (documented half-open band) |
| Mean exactly 1.5 / 2.5 / 3.5 | unreachable with 3 variables; still tested via the band helper |
| All three at grade 1 / all at grade 4 | 1 → `low`; 4 → `high` |
| WHO-FC II | 1 point (grouped with I) |
| Use at baseline | permitted — COMPERA 2.0 computed it at baseline too — but the guideline's algorithm uses it at follow-up; say so in `description` and docs |
| PAH groups 2–5 | out of scope; derived in group 1 PAH (FPHR applied it to CpcPH separately, PMID 37528902 — not our concern) |
| Confusion with `reveal2_lite` | both use 3 variables; different arithmetic and different outputs — the docs must contrast them |

---

## 6. Test plan — `tests/test_pah_risk_4strata.py`

Mirrors `tests/test_pah_risk_3strata.py` structure.

- **`TestInputModel`** (~10): minimal valid input; missing each variable in turn (3 tests) with an error naming it; BNP+NT-proBNP exclusivity; WHO-FC domain; 6MWD range; biomarker ranges; `who_functional_class=2` accepted as grade 1.
- **`TestCalculatorMetadata`** (5): name, description mentions all four bands and "follow-up", `score_unit == "points"`, input model identity, schema shape (3 required fields present).
- **`TestVariableGrading`** (~24 parametrized): every boundary of every variable — 6MWD 441/440/320/319/165/164; BNP 49/50/199/200/800/801; NT-proBNP 299/300/649/650/1100/1101; WHO-FC 1,2→1, 3→3, 4→4.
- **`TestAggregationAndBands`** (~12): the ten reachable totals from §3, each asserting `total_points`, `mean_score`, `score` and `risk_level`; all-low and all-high cases; `variable_grades` keys are canonical.
- **`TestRoundingEquivalence`** (1 exhaustive): for all 4³ = 64 grade combinations, nearest-integer rounding and the FPHR mean-bands (`<1.5`, `1.5–<2.5`, `2.5–<3.5`, `≥3.5`) produce the same stratum.
- **`TestGetRiskLevel`** (~7): 1.0, 1.49, 1.5, 2.49, 2.5, 3.49, 3.5, 4.0.
- **`TestPublishedExamples`** (~4): hand-computed cases documented in the test docstring (e.g. WHO-FC III + 6MWD 380 m + NT-proBNP 800 → grades 3+2+3 = 8 → 2.67 → intermediate-high), so a reviewer can re-check them against T18 by eye.
- **`tests/test_registry.py`**: add `"pah_risk_4strata"` to `EXPECTED_CALCULATOR_IDS`, bump `>= 25` → `>= 26`, one end-to-end `registry.calculate` case.

**Verification note:** unlike the three-strata tool there is **no public web calculator to parity-check against** — pahriskcalculatoreu.com implements only the 2022 baseline three-strata tool (its four-strata paths return 404). Verification is therefore: (a) the §3 reachable-score table derived directly from T18's arithmetic, (b) the exhaustive rounding-equivalence test, and (c) spot-checking a handful of published COMPERA/FPHR cohort descriptions. State this honestly in the docs rather than implying a parity run happened.

---

## 7. Documentation and repo bookkeeping

1. **`README.md`** — new row: `| pah_risk_4strata | Pulmonary Hypertension | Follow-up risk, ESC/ERS four-strata model (COMPERA 2.0) | ESC/ERS PAH 2022 (Table 18) | Recommended at follow-up (no class assigned) |`; counts 25 → 26 (badge line, prose line, `pytest` comment) and the test badge to the new total.
2. **`docs/calculators.md`** — new section immediately after the three-strata section: the `chk_054_06` quote; the band table with observed mortality; the WHO-FC-never-2 rule and why; the "nearest integer" resolution with the FPHR sentence quoted; the NT-proBNP 650 ng/L provenance caveat; the boundary/gap conventions; and a short "which PAH tool when" table — `pah_risk_3strata` (baseline, up to 10 variables) vs `pah_risk_4strata` (follow-up, 3 variables) vs `reveal2` / `reveal2_lite` (US registry-derived, point-additive).
3. **`missing.md`** — mark item #2 implemented, add `pah_risk_4strata` to the baseline list, tick §5 step 2, annotate the appendix row for `tbl_ehac237-T18`.
4. **`docs/plans/pah-three-strata-risk.md`** — update its §12 "out of scope" line once the sibling exists.
5. **Citations** — add PMID 34737226 and 34737227 to the module docstring; the guideline table id `tbl_ehac237-T18` is the normative source.
6. **Commit style** — `feat: Add COMPERA 2.0 four-strata PAH risk calculator` (preceded, if option A in §4.7 is taken, by `refactor: Extract shared PAH threshold graders`).

---

## 8. Implementation sequence

| # | Step | Files | Est. |
|---|---|---|---|
| 1 | ~~(optional) extract shared threshold grader~~ — **not done**, reversed in favour of self-contained modules (§4.7, ADR-0003) | ~~`calculators/_pah_common.py`~~ | — |
| 2 | Input model + graders + calculator + result subclass | `calculators/pah_risk_4strata.py` | 1 h |
| 3 | Tests (incl. exhaustive 64-combination equivalence) | `tests/test_pah_risk_4strata.py` | 1.5 h |
| 4 | Registration + registry test | `calculators/__init__.py`, `tests/test_registry.py` | 10 min |
| 5 | Docs: README, `docs/calculators.md`, `missing.md` | 3 files | 0.5 h |
| 6 | Full suite green; manual spot-check against T18 | — | 0.5 h |

Total ≈ 4–5 h — roughly half the three-strata effort, because there are three inputs, no composite rows and no clinician-judgment variables.

---

## 9. Risks and pitfalls

- **WHO-FC III = 3 points.** Getting this wrong (treating it as 2, as the `missing.md` note does) silently shifts a large group of patients down one stratum.
- **"Next integer" ≠ ceiling.** The T18 footnote wording invites a ceiling implementation; the published bands require nearest-integer. Document the resolution in the module docstring.
- **NT-proBNP 650 ng/L** is data-derived inside COMPERA; flag it in docs as the softest number in the table.
- **Baseline vs follow-up framing.** The guideline's algorithm uses this tool at follow-up; the derivation applied it at baseline too. Don't let the description imply it replaces `pah_risk_3strata` at diagnosis.
- **Tool-selection confusion** with `pah_risk_3strata` and `reveal2_lite` — all three take overlapping variables. The `description` strings are the only thing an LLM sees when choosing, so they must state baseline vs follow-up explicitly.
- **Rounding ambiguity if partial inputs are ever allowed** — see §3; keep all three mandatory.
- **Registry bookkeeping** — `EXPECTED_CALCULATOR_IDS`, the `>= 26` assertion, README counts.
- **No parity tool exists** — resist claiming external verification; use the §3 table and the equivalence test instead.

---

## 10. Explicitly out of scope

- A combined "PAH risk" calculator with a baseline/follow-up mode flag — the two tools have different inputs, arithmetic and outputs; keep them separate.
- Reporting the three-strata result alongside the four-strata one in a single response (tempting for follow-up comparison, but it is a second feature).
- Longitudinal change tracking (baseline → follow-up delta), which is where the four-strata model shows its advantage.
- CpcPH / group 2–5 application (PMID 37528902 validated the four-strata approach in CpcPH; out of this calculator's stated scope).

---

## 11. Decisions — resolved

Five of the six recommendations were accepted; **§4.7 was reversed** during implementation.

1. **id** — `pah_risk_4strata` (module `calculators/pah_risk_4strata.py`, classes `PahRisk4StrataInput` / `PahRisk4StrataCalculator`).
2. **`score` semantics** — rounded integer 1–4 (`score_type: "points"`); the unrounded mean is preserved as `mean_score` (2 dp).
3. **Inputs** — raw values only, no `*_grade` overrides.
4. **Completeness** — WHO-FC **and** 6MWD **and** (BNP or NT-proBNP) are mandatory; no 2-variable fallback. Missing biomarker is a validation error naming both fields.
5. **Shared graders** — **rejected.** `pah_risk_4strata.py` holds its own `Band` / `_grade_by_bands` / band tables / `_mean_lt` / `_round_half_up_2dp` / `_round_half_up_int`; `pah_risk_3strata.py` is untouched by this change and keeps its own if-chain graders. See ADR-0003.
6. **Extras** — `total_points`, `variables_used`, `mean_score`, `variable_grades`, `estimated_one_year_mortality_pct`, `warnings`; the NT-proBNP near-650 ng/L boundary warning was kept (inclusive window, stated in the warning text), the invented "implausible biomarker for the reported functional class" warning was not implemented.

## 12. What shipped beyond the plan

- **Band-table tests** (`TestBandTables` in `tests/test_pah_risk_4strata.py`) — band inclusivity, first-match ordering, a gap raising instead of silently grading, and a sweep asserting every 0.1 step across each Table 18 domain falls in exactly one band (a typo in a cut-off would otherwise turn a gap that only exists in the printed guideline table into a real one).
- **`risk_level` is classified from the exact mean** (`_risk_level_from_mean`, integer arithmetic against the published bands) rather than by a `score → stratum` lookup, so the band logic is the runtime source of truth and the rounding equivalence is a cross-check rather than a test-only invariant. `score` remains the rounded integer (§11.2); the two are asserted equal in stratum for all 4³ grade combinations.
- The 6MWD intermediate-high band is written as `lower=165 (inclusive), upper=320 (exclusive)` rather than `165–319`, so the table stays correct if `six_minute_walk_distance_m` ever becomes a float.
