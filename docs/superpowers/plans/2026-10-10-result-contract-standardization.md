# Result Contract Standardization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the three-field `CalculatorResult` with one self-describing envelope — a flat `scores[]` array of measures, each carrying its own label, unit, horizon, direction, band ladder, clinical actions and generated interpretation — across all 33 calculators.

**Architecture:** `core/` owns the contract and the assembly. Calculators stop constructing results and instead declare `MeasureSpec`s (including bands and actions as data) and return a `Computation` of raw values; `BaseCalculator` resolves bands, generates interpretation, applies precision and validates the envelope. This is the load-bearing move: 33 modules each building their own result is why the corpus drifted, and ADR-0003 requires shared behaviour to live in `core/`, not in a calculator helper module.

**Tech Stack:** Python 3.12+, Pydantic v2, pytest, FastMCP 3.

**Spec:** `docs/superpowers/specs/2026-10-10-result-contract-standardization-design.md`
**Evidence base:** `docs/audit/result-contract-2026-10.md`

## Global Constraints

- Python `>=3.12`; dependencies stay `fastmcp>=3.0.0`, `pydantic>=2.0.0`, `pytest>=7.0.0`. No new dependencies.
- **Arithmetic is untouched; band assignment is not.** Every coefficient, cut-off and expression in every calculator module stays byte-for-byte, and every ladder floor still matches its guideline table. But the base rounds before it bands, and several pre-migration calculators banded the unrounded value while displaying the rounded one — so a payload could read `value: 7.5, thresholds: [2.5, 7.5], band: "high"`, contradicting its own source. Correcting that moves bands for a small fraction of inputs: ~0.07% on `score2`, all upward (spec §6.3.1). `euroscore_ii` moves **downward**; `grace2` does not move at all, because it already rounded before banding. Which way any given calculator moves is measured by its own sweep, not asserted here. This is a correction, not a regression, and it must be reported, never buried.
- **No shared helper modules under `calculators/`, and no cross-calculator imports** (ADR-0003). A calculator module imports from `cardioriskmcp.core.*` and the standard library only.
- All measure keys, band slugs, action sources and warning codes are `snake_case`.
- `band_scale` is ordered by **ascending value**; `direction` on the measure says whether ascending value is worse or better.
- Band thresholds are **inclusive lower bounds stated on the measure's declared precision grid** (spec §6.3). `euroscore_ii`'s high band is `at_least=8.01`, not `8.0`; `grace2`'s is `3.01`.
- `horizon` has **two** checks, never collapsed into one: a field `pattern=` for syntax (`^(in_hospital|lifetime|not_time_indexed|\d+(\.\d+)?(y|m|d))$`), and a `model_validator` rejecting `<n>m` when `n >= 12` (spec §5.3). `12m` is invalid and must be `1y`. There is **no** day-to-month rule — `30d` is the guideline's own phrase and one month is not 30 days.
- **Disclosure is not optional.** Every case in spec §9.3's catalogue must produce an `Assumption` or a `Warning`, and the contract suite asserts it. A measure declared `NoBandsPublished(reason)` gets its `no_published_risk_categories` warning **from the base**, using the spec §6.6 template plus that reason — a calculator never writes that warning itself, because a declaration that cannot be forgotten is the point.
- **Saturation disclosure is value-triggered, not clamp-triggered** (spec §9.4): value ≥ 95.0 with a clamp that bit → `result_clamped`; value ≥ 95.0 with no clamp → `saturation_risk`; never both for the same key; the warning names **every** affected measure key, not just the headline. §9.3's catalogue omitted `score2_op` and `score2_diabetes` (both clamp) and wrongly listed `smart2` (which never clamped) — both corrected, so Tasks 19, 21, 23 and 26 must each check both branches.
- `interpretation` may contain **no generator-composed numeral that is not equal to a field value of that measure** (the base rounds before assembly), and no band slug outside `band_scale`. `label`, `Action.action` and the null-value `reason` are exempt as verbatim echoes — never edit guideline copy to satisfy this check (spec §8.4).
- Commit at the end of every task. One commit per task.
- **Harness preload (Task 20 correction).** The path-load device lives in `tests/contract/migration.py` and is **preloaded from `tests/conftest.py`**, which pytest loads before collecting any test module. It cannot live in `tests/test_contract_envelope.py`, because pytest collects alphabetically and only `test_cha2ds2_va` / `test_cha2ds2_vasc` sort before it — for those two, a migrated calculator's own test file stays a collection error and the plan's central metric (error count drops by exactly one per migration) silently stops being measurable. Never reshape `cardioriskmcp/calculators/__init__.py` around this test artifact.
- **Migration guard.** `tests/contract/migration.py` holds `MIGRATED_IDS: list[str]` and `SAMPLE_INPUTS: dict[str, list[dict]]`. The contract suite parametrizes over them. From Task 5 onward the full suite is **not** green. The red baseline is **35 collection errors** — 33 calculator test modules plus `test_registry.py` and `test_server.py` cannot import while their calculators still implement the deleted surface. Collection *aborts* the run, so **every gate command in every task must be** `python -m pytest tests/ -q --continue-on-collection-errors`; without the flag a task sees `Interrupted: 35 errors during collection` and no counts at all. Each migration task's gate is: its own test file goes green, `MIGRATED_IDS` and `SAMPLE_INPUTS` gain its entry, and the error count drops by exactly one. Task 30's gate is zero errors.
- **Child time limit.** Subagent children time out at 30 minutes and Task 5's worker hit that ceiling with everything written but uncommitted. Batch 1 tasks must be launched with an explicit longer `timeoutMs`, and `life_hf` (Task 11) should be split into two commits if it approaches the ceiling: the measure declarations first, the proposed-regimen completion second.
- The branch is not released and the version is not bumped until Task 30.

## Review Focus

The spec implies these five cases but no task's tests naturally exercise them. Each is pinned by a named test in the task that owns the code.

1. **A measure's value is `None` while the headline is not.** `life_hf` at age 90 with `years=2`: the selected 2-year horizon is inside the lifetable, but the fixed `hf_hosp_or_death_risk_10y` measure is not. Expected: that measure has `value: null`, all three band fields `null`, and `interpretation` of the form `"<label>: not available — <reason>."`; `headline` remains `hf_hosp_or_death_risk_2y` and **no other measure is promoted into the headline slot**. A null *headline* is unreachable anywhere in the corpus — `life_hf`'s `age + years <= 95` validator exists to prevent it, and `score2_hf`'s nullable measure (`hf_risk_30y`) is never the headline. The contract handles it sanely, but no task may manufacture one by deleting a clinical guard. → Task 11.
2. **A value exactly on the first banded rung's lower bound.** `duke_treadmill` at `-10.0`, `pah_risk_3strata` at `1.5`, `hcm_risk_scd` at `4.0`. Expected: the value takes the **higher-severity-numbered rung** in ascending-value order, i.e. `at_least` is inclusive. → Task 3.
3. **A ladder with a single rung.** `len(band_thresholds) == len(band_scale) - 1` degenerates to zero thresholds. Expected: the resolver returns that one slug unconditionally, and the proximity clause is suppressed because the interval has no closed edges. → Task 3.
4. **A measure with a band, crossed actions, and a proximity trigger all at once.** Expected composition order is band, then action clause, then proximity clause, one sentence each, and the string never exceeds the three clauses. Pinned on a **synthetic** measure in Task 4's unit tests — never on a real calculator, because inventing a clinical action to make a test pass is exactly what the review gate exists to block. → Task 4.
5. **An unknown selector string.** `grace2.outcome` is a plain `str` today, so `outcome="five_year_death"` currently raises `KeyError` inside `_OUTCOME_CALCULATORS[outcome]` and the registry wraps it as an opaque "Unexpected error". Expected: a validation error naming the allowed values, raised before any arithmetic. Note the wrapping: `registry.py:116-117` converts `ValidationError` to `ValueError`, so the test must assert the type actually raised at the layer it is raised at. → Task 9.

---

## File Structure

**Created**

- `cardioriskmcp/core/envelope.py` — output contract: `Unit`, `Direction`, `Action`, `Assumption`, `AssumptionKind`, `Warning`, `Guideline`, `Measure`, `RiskResult`
- `cardioriskmcp/core/declaration.py` — input contract a calculator declares: `Band`, `BandLadder`, `ByInput`, `MeasureSpec`, `NoBandsPublished`, `NOT_APPLICABLE`, horizon pattern
- `cardioriskmcp/core/resolution.py` — the two algorithms: `resolve_band`, `select_actions`, `generate_interpretation`
- `cardioriskmcp/core/warning_codes.py` — the registered warning-code vocabulary
- `tests/helpers/__init__.py`, `tests/helpers/envelope.py` — `assert_value`, `assert_band`, `assert_action`, `assert_warning`, `get_measure`
- `tests/contract/migration.py` — `MIGRATED_IDS`
- `tests/test_core_envelope.py`, `tests/test_core_declaration.py`, `tests/test_core_resolution.py`, `tests/test_contract_envelope.py`
- `docs/adr/0004-result-envelope-assembled-by-base-class.md`

**Modified**

- `cardioriskmcp/core/base.py` — delete `CalculatorResult` and `ScoreType`; add `Computation`; rewrite `BaseCalculator` to the new surface
- `cardioriskmcp/core/registry.py` — `describe_one` gains the output schema; `CalculatorDescription.schema` → `input_schema`
- `cardioriskmcp/server.py` — three tools re-pointed at the new surface
- all 33 files in `cardioriskmcp/calculators/`
- all 34 files in `tests/`
- `README.md`, `docs/calculators.md`, `missing.md`, `docs/adr/0002-calculator-result-subclasses.md`

---

## Batch 0 — Core contract

### Task 1: Output envelope types

**Files:**
- Create: `cardioriskmcp/core/envelope.py`
- Create: `cardioriskmcp/core/warning_codes.py`
- Test: `tests/test_core_envelope.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `Unit`, `Direction`, `Action(at_least: float, action: str, source: str)`, `Assumption(kind: AssumptionKind, field: str, value: Any, reason: str)`, `Warning(code: str, message: str)`, `Guideline(episode: str | None, definition: str | None, bands: str | None, recommendation: str | None, primary_publication: str | None)`, `Measure(key, label, value, unit, direction, horizon, outcome, band, band_scale, band_thresholds, actions, interpretation)`, `RiskResult(calculator_id, guideline, headline, scores, audit, assumptions, warnings)`. `RiskResult` is frozen.

`AssumptionKind` is `Literal["defaulted_selector", "imputed_input", "model_capped_value", "result_clamped", "applied_factor", "unit_interpreted", "ladder_selected"]`. `defaulted_selector` means the caller did not choose and the calculator picked; `ladder_selected` means a `ByInput` ladder was resolved from a required input. They are not interchangeable — spec §9.1.

- [ ] **Step 1: Write failing tests** in `tests/test_core_envelope.py` covering: a minimal valid `RiskResult` round-trips through `model_dump()`; `scores` rejects an empty list; duplicate `scores[].key` is rejected; `headline` not matching any key is rejected; `band` non-null with `band_scale` null is rejected; `len(band_thresholds) != len(band_scale) - 1` is rejected; `horizon="12m"` is rejected and `horizon="1y"` is accepted; `Warning(code="invented_code")` is accepted at the model level (the registry check is the contract suite's job, not the model's).

- [ ] **Step 2: Run and verify failure.** `pytest tests/test_core_envelope.py -q` → `ModuleNotFoundError: cardioriskmcp.core.envelope`.

- [ ] **Step 3: Implement** `envelope.py` with the signatures above. Cross-field checks go in one `@model_validator(mode="after")` on `RiskResult` and one on `Measure`. Horizon gets two checks per spec §5.3: `pattern=HORIZON_PATTERN` on the field for syntax, and the `<n>m` with `n >= 12` rejection inside the `Measure` validator for canonicalization, with an error naming the accepted spelling. The pattern alone accepts `12m` — do not drop the validator.

- [ ] **Step 4: Implement** `warning_codes.py` as `WARNING_CODES: frozenset[str]` seeded with `no_published_risk_categories`, `result_clamped`, `model_capped_value`, `applied_factor`, `imputed_input`, `unit_interpreted`, `defaulted_selector`, `saturation_risk`, `do_not_sum_with_score2_cvd`, `scales_disagree`, `sub_criteria_disagreed`, `clinician_override`, `guideline_gap`, `value_not_available`, `no_esc_anchor`. Tasks 7-26 add codes here as they need them.

- [ ] **Step 5: Run and verify pass.** `pytest tests/test_core_envelope.py -q` → all pass.

- [ ] **Step 6: Commit.** `git add cardioriskmcp/core/envelope.py cardioriskmcp/core/warning_codes.py tests/test_core_envelope.py && git commit -m "feat: add self-describing result envelope types"`

### Task 2: Declaration types

**Files:**
- Create: `cardioriskmcp/core/declaration.py`
- Test: `tests/test_core_declaration.py`

**Interfaces:**
- Consumes: `Unit`, `Direction` from Task 1.
- Produces: `Band(slug: str, at_least: float | None)`, `BandLadder(bands: list[Band])`, `ByInput(field: str, bucket: Callable[[Any], str], ladders: dict[str, BandLadder | NoBandsPublished])`, `MeasureSpec(key, label, unit, direction, horizon, outcome, precision: int, bands: BandLadder | ByInput | NoBandsPublished | NotApplicable, actions: list[Action] | None, null_reason: str | None = None)`, `NoBandsPublished(reason: str)` (declared as `NoBandsPublished("...")`, **not** a singleton — it carries the reason the base puts into the standing warning), and the singleton `NOT_APPLICABLE`.

`null_reason` is a property of the measure's published domain, not of the call, so it lives on the declaration rather than on `Computation` (spec §5.4).

- [ ] **Step 1: Write failing tests** covering: `BandLadder` rejects bands not ascending by `at_least`; rejects more than one `at_least=None`; `MeasureSpec` rejects a `precision` outside `0..4`; rejects a `key` that is not `snake_case`; `ByInput` rejects a bucket key missing from `ladders`; `NoBandsPublished` requires a non-empty reason and two instances with different reasons are distinct; `NOT_APPLICABLE` is a singleton that serializes to a null band triple.

- [ ] **Step 2: Run and verify failure.** `pytest tests/test_core_declaration.py -q` → import error.

- [ ] **Step 3: Implement** `declaration.py`. `NoBandsPublished` and `NotApplicable` are empty classes with single instances, so a `isinstance` check distinguishes them; do not use string literals for the three states.

- [ ] **Step 4: Run and verify pass.**

- [ ] **Step 5: Commit.** `git commit -am "feat: add band ladder and measure declaration types"`

### Task 3: Band resolver

**Files:**
- Create: `cardioriskmcp/core/resolution.py`
- Test: `tests/test_core_resolution.py`

**Interfaces:**
- Consumes: `Band`, `BandLadder` from Task 2.
- Produces: `resolve_band(value: float, ladder: BandLadder) -> tuple[str, list[str], list[float]]` returning `(band_slug, band_scale, band_thresholds)`.

- [ ] **Step 1: Write failing tests.** Use spec §6.3's verified cases exactly:

```python
EUROSCORE = BandLadder([Band("low", None), Band("moderate", 4.0), Band("high", 8.01)])

@pytest.mark.parametrize("value,expected", [
    (3.99, "low"), (4.0, "moderate"), (8.0, "moderate"), (8.01, "high"),
])
def test_euroscore_grid_boundaries(value, expected):
    assert resolve_band(value, EUROSCORE)[0] == expected

DUKE = BandLadder([Band("high", None), Band("moderate", -10.0), Band("low", 5.0)])

def test_duke_ascending_value_order_not_severity():
    band, scale, cuts = resolve_band(-10.0, DUKE)
    assert (band, scale, cuts) == ("moderate", ["high", "moderate", "low"], [-10.0, 5.0])
```

Plus: Review Focus 2 — `pah_risk_3strata` at `1.5` → `intermediate`; `hcm_risk_scd` at `4.0` → `intermediate`. Review Focus 3 — a one-rung ladder `BandLadder([Band("only", None)])` returns `("only", ["only"], [])` for any value.

- [ ] **Step 2: Run and verify failure.** `pytest tests/test_core_resolution.py -q` → import error.

- [ ] **Step 3: Implement** `resolve_band` per spec §6.2. Sort by `at_least` with `None` as `-inf`; pick the last band whose `at_least` is `None` or `<= value`.

- [ ] **Step 4: Run and verify pass.**

- [ ] **Step 5: Commit.** `git commit -am "feat: add band resolver with precision-grid boundaries"`

### Task 4: Interpretation generator

**Files:**
- Modify: `cardioriskmcp/core/resolution.py`
- Test: `tests/test_core_resolution.py`

**Interfaces:**
- Consumes: `Measure`, `Action` from Task 1; `BandLadder` from Task 2.
- Produces: `generate_interpretation(m: Measure, reason: str | None) -> str | None` and `select_actions(value: float, actions: list[Action] | None) -> list[Action]`. **No ladder parameter** — the generator derives every edge from `m.band_scale` and `m.band_thresholds`, so there is no second source that can disagree with the measure.

- [ ] **Step 1: Write failing tests** for the four templates in spec §8.2, using the spec's own worked strings verbatim as goldens:

```python
def test_score2_no_proximity_clause():
    m = Measure(key="cvd_risk_10y", label="10-year risk of fatal and non-fatal atherothrombotic CVD",
                value=3.7, unit="percent", direction="higher_is_worse", horizon="10y",
                outcome="fatal_and_non_fatal_cvd", band="low_to_moderate",
                band_scale=["low_to_moderate", "high", "very_high"], band_thresholds=[5.0, 10.0],
                actions=None, interpretation=None)
    assert generate_interpretation(m, None) == (
        "10-year risk of fatal and non-fatal atherothrombotic CVD: 3.7% — low_to_moderate."
    )

def test_score2_proximity_clause_on_a_one_edge_band():
    m = replace_score2_value(3.7, 4.7)   # same measure, value 4.7
    assert generate_interpretation(m, None).endswith(
        "4.7 sits just below the high threshold of 5.0."
    )
```

Plus: the `no_bands_published` template; the null-value template with a reason; Review Focus 3 — a single-rung ladder emits no proximity clause; a binary ladder (`dapt`-shaped, two unbounded bands) emits no proximity clause; and Review Focus 4 — a **synthetic** measure on a 0.1 grid with a band, one crossed synthetic action and a triggered proximity clause, asserting the clause order and that exactly three clauses appear. Do not attach actions to any real calculator's measure in this task.

- [ ] **Step 2: Run and verify failure** — `AttributeError`/`ImportError` on `generate_interpretation`.

- [ ] **Step 3: Implement.** Unit suffixes: `percent` → `%`, `points` → ` points`, `years` → ` years`, `ratio` → no suffix. Proximity per spec §8.3: edges from `band_scale`/`band_thresholds`; reference width `W` is the band's own width when both edges are closed, otherwise the width of the adjacent band sharing the closed edge; suppress when there are no closed edges or the adjacent band is itself unbounded; trigger when `distance to nearer closed edge <= 0.1 * W`. Numerals render in minimal canonical form (`5.0`, not `5.00`) — the base has already rounded.

- [ ] **Step 4: Run and verify pass.**

- [ ] **Step 5: Commit.** `git commit -am "feat: add interpretation generator and action selection"`

### Task 5: `BaseCalculator` template method

**Files:**
- Modify: `cardioriskmcp/core/base.py` (rewrite; delete `CalculatorResult`, `ScoreType`, `_calculate_from_validated`, `_get_risk_level`)
- Create: `tests/contract/migration.py`
- Create: `tests/test_contract_envelope.py`
- Test: `tests/test_core_base.py`

**Interfaces:**
- Consumes: Tasks 1-4.
- Produces: `Computation(values: dict[str, float | None], audit: BaseModel | None = None, assumptions: list[Assumption] = [], warnings: list[Warning] = [])`; `BaseCalculator` with class attributes `guideline: Guideline`, `measures: tuple[MeasureSpec, ...]`, `headline: str | Callable[[Any], str]`, abstract `_compute(self, p: I) -> Computation`, and a concrete `calculate(input_data: dict) -> RiskResult` that validates input, calls `_compute`, rounds each value to its `MeasureSpec.precision`, resolves context-keyed ladders from the validated input, assigns bands and actions, generates interpretation, resolves `headline`, assembles `RiskResult`, and asserts `set(values) == {m.key for m in self.measures}`.

- [ ] **Step 1: Write failing tests** in `tests/test_core_base.py` against a `DummyCalculator` defined in that file: a missing measure key in `values` raises `ValueError` naming the key; an extra key raises naming it; a value is rounded to the declared precision; a `ByInput` ladder selects on the validated input's field and records `kind="ladder_selected"` in `assumptions`; a `null` value with no `MeasureSpec.null_reason` raises `ValueError` naming the key; a `null` value with a declared reason produces the `"<label>: not available — <reason>."` interpretation; two `NoBandsPublished` measures sharing a reason produce **one** warning naming both keys; `set(values) != set(measure keys)` raises before any result is built.

- [ ] **Step 2: Run and verify failure.**

- [ ] **Step 3: Rewrite** `core/base.py`. Keep `CalculatorInput`, `normalize_sex` and `CalculatorDescription` unchanged in this task. `calculate()` is the assembly described above; there is no path by which a subclass returns a result model.

- [ ] **Step 4: Create** `tests/contract/migration.py` holding `MIGRATED_IDS: list[str] = []` and `SAMPLE_INPUTS: dict[str, list[dict[str, Any]]] = {}`. Every migration task appends its id **and** at least one sample input. Rules: the first sample must be the input that calculator's existing golden tests already pin, so the contract suite exercises values already under test rather than new ones; and any calculator able to produce a null measure value (`score2_hf`, `life_hf`, `life_preserved`) must contribute a second sample that triggers it. Create `tests/test_contract_envelope.py` parametrized over `MIGRATED_IDS`, running the 14 invariants of spec §17.2 against **every** sample for each id — including invariant 7 as both the horizon pattern and the `<n>m` with `n >= 12` canonicalization rule, and invariant 12 as "every `NoBandsPublished` key appears in at least one `no_published_risk_categories` warning". With an empty list the file must collect and pass trivially. In the same file add the **generated boundary test** that satisfies spec §17.3: for every migrated calculator, walk its declared `BandLadder`s and assert `resolve_band` returns the expected slug at `at_least`, at `at_least - one grid step`, and at `at_least + one grid step`, where the grid step is `10 ** -precision` — a test granularity, not a claim about the published scale (spec §6.3). This covers all ~60 band edges from the declarations alone, so no migration task has to write them by hand.

- [ ] **Step 5: Run the suite and record the red baseline.** `python -m pytest tests/ -q --continue-on-collection-errors`. Expected: `416 passed, 16 skipped, 35 errors` — the 35 are collection errors for the 33 un-migrated calculator test modules plus `test_registry.py` and `test_server.py`; `tests/test_core_*` and `tests/test_contract_envelope.py` pass. Record the counts in the commit message body — Tasks 6-29 must each reduce the error count.

- [ ] **Step 6: Commit.** `git commit -am "refactor!: base calculator assembles the result envelope (suite red until task 30)"`

### Task 6: Test helpers

**Files:**
- Create: `tests/helpers/__init__.py`, `tests/helpers/envelope.py`
- Test: `tests/test_core_base.py` (extend)

**Interfaces:**
- Consumes: Task 5.
- Produces: `get_measure(result: RiskResult, key: str) -> Measure`, `assert_value(result, key, expected)`, `assert_band(result, key, band, thresholds)`, `assert_no_band(result, key)`, `assert_action(result, key, at_least, source)`, `assert_warning(result, code)`, `assert_headline(result, key)`.

- [ ] **Step 1: Write failing tests** for each helper against the `DummyCalculator` result — e.g. `assert_band` fails loudly when the band is present but the thresholds differ, and `assert_no_band` fails when a band is present.

- [ ] **Step 2: Run and verify failure.**

- [ ] **Step 3: Implement** the helpers. They take `RiskResult` and look measures up by key; they never index by position.

- [ ] **Step 4: Run and verify pass.**

- [ ] **Step 5: Commit.** `git commit -am "test: add envelope assertion helpers"`

## Standard Migration Steps

Applies to every calculator task in Batches 1-3. Not a task itself — it has no deliverable, only the cycle each task runs.

- [ ] **Step 1:** Rewrite that calculator's test file to the helper style from Task 6, keeping **every existing expected number verbatim**, and add the envelope assertions named in the task.
- [ ] **Step 2:** Run it and confirm it fails.
- [ ] **Step 3:** Migrate the module — declare `MeasureSpec`s with the values from Appendix A, move the arithmetic into `_compute` unchanged, delete `_get_risk_level` and any result-model construction, add the `Guideline`.
- [ ] **Step 4:** Run the calculator's tests and `tests/test_contract_envelope.py`; both must pass. Append the calculator's id to `MIGRATED_IDS` and its sample inputs to `SAMPLE_INPUTS`.
- [ ] **Step 4b: Band-delta sweep.** Compare band assignment before and after migration over a reproducible input grid for that calculator. The commit body must state: the grid spelled out in full, the **value-mismatch count (must be zero)**, and the **band-only move count** with its direction and the floor each move lands on. A count nobody can re-derive is worse than no count. If the sweep shows a value mismatch, STOP — arithmetic drifted.
- [ ] **Step 5:** Commit as one commit.

Gate for every migration task: `python -m pytest tests/ -q --continue-on-collection-errors` reports a collection-error count that has dropped by exactly one, that calculator's own test file is green, `MIGRATED_IDS` and `SAMPLE_INPUTS` each gained an entry, and no other file changed state.

---

## Batch 1 — Design-stress calculators

These five stress every feature. Do them before the mechanical batches so envelope defects surface here.

### Task 7: `score2`

**Files:**
- Modify: `cardioriskmcp/calculators/score2.py`
- Test: `tests/test_score2.py`

**Interfaces:**
- Consumes: Tasks 1-6.
- Produces: measure key `cvd_risk_10y`; the first entry in `MIGRATED_IDS`.

- [ ] **Step 1: Rewrite** `tests/test_score2.py` to the helper style. Keep every existing expected number verbatim. Convert `result.score == 3.7` to `assert_value(result, "cvd_risk_10y", 3.7)` and `result.risk_level == "high"` to `assert_band(result, "cvd_risk_10y", "high", [5.0, 10.0])`. Add: `assert_headline(result, "cvd_risk_10y")`; a test that an age-49 input yields `band_thresholds == [2.5, 7.5]` and an age-50 input yields `[5.0, 10.0]`; a test that `guideline.bands == "tbl_ehab484-T5"`.

- [ ] **Step 2: Run and verify failure.**

- [ ] **Step 3: Migrate** `score2.py`: declare `CVD_10Y` with the `ByInput(field="age", ...)` ladder from spec §6.4; move the arithmetic into `_compute` unchanged; delete `_get_risk_level` and the `CalculatorResult` construction; add the `Guideline`. Expect a band-delta sweep of roughly 110 band-only moves on a 161k-call grid, all upward, and zero value mismatches (spec §6.3.1) — report your own measured numbers rather than this one.

- [ ] **Step 4: Run and verify pass**, then append `"score2"` to `MIGRATED_IDS` and confirm `tests/test_contract_envelope.py` passes for it.

- [ ] **Step 5: Commit.** `git commit -am "refactor: score2 returns the standard result envelope"`

### Task 8: `geneva`

**Files:** `cardioriskmcp/calculators/geneva.py`, `tests/test_geneva.py`

**Produces:** measures `pe_points`, `pe_points_other_scale`, `pe_points_two_level`, `estimated_pe_prevalence_pct`, `estimated_pe_prevalence_two_level_pct`; audit `GenevaAudit(item_points: dict[str, int])`.

**Warning codes this task registers:** `boundary_is_exclusive` (age 65 scores nothing because Table 5 says **>65**, not **≥65**) and `conjunction_not_satisfied` (the deep-venous item needs palpation pain **and** unilateral oedema; one finding alone awards nothing). Both names are generic — the geneva detail goes in the message, so the next calculator with an exclusive bound or a conjunctive item reuses the code instead of inventing a near-duplicate.

- [ ] **Step 1: Rewrite tests.** Keep all existing numbers. Add: `pe_points` band thresholds are `[4, 11]` for `version="original"` and `[2, 5]` for `version="simplified"`; `pe_points_other_scale` always carries the *other* scale's total; `pe_points_two_level` bands the same total under `[6]` (original) / `[3]` (simplified); the `scales_disagree` warning fires at original 4-5 and simplified 2; `assumptions` records `defaulted_selector` for `version` when it is not supplied.

- [ ] **Step 2: Verify failure.**

- [ ] **Step 3: Migrate.** Delete `three_level_probability` and `two_level_classification` as fields — the two band systems become two **points** measures: `pe_points` carries the three-level ladder and `pe_points_two_level` carries the two-level ladder with slugs `pe_unlikely`/`pe_likely`. `THREE_LEVEL_BANDS`/`TWO_LEVEL_BANDS` become `ByInput(field="version", ...)` ladders. The two prevalence measures keep their percent values (10/30/65 and 12/30) and are declared `NOT_APPLICABLE`: the guideline publishes an observed prevalence per category, not thresholds on prevalence. Never give a `_pct` key a points value, and never inherit a points ladder onto a rate measure (spec §6.1). `GenevaResult` shrinks to `GenevaAudit`.

- [ ] **Step 4: Verify pass; add `"geneva"` to `MIGRATED_IDS`.**

- [ ] **Step 5: Commit.**

### Task 9: `grace2`

**Files:** `cardioriskmcp/calculators/grace2.py`, `tests/test_grace2.py`

**Produces:** measures `death_risk_in_hospital`, `death_risk_6m`, `death_risk_1y`, `death_risk_3y`, `death_or_mi_risk_1y`.

- [ ] **Step 1: Write the Review Focus 5 test first:** `calculate("grace2", {...,"outcome":"five_year_death"})` raises a Pydantic validation error whose message lists the five allowed outcomes. Then rewrite the rest of the file, keeping every existing number.

- [ ] **Step 2: Verify failure** — currently a `KeyError` wrapped as "Unexpected error".

- [ ] **Step 3: Migrate.** Change `outcome: str` to `Annotated[Grace2Outcome, BeforeValidator(_normalize_outcome)]` over a `StrEnum`, so the unknown-value path becomes a validation error. Declare all five measures; `_compute` calls all five `_OUTCOME_CALCULATORS` and returns all five values. Keep the `× 80/91` factor and the `>90 → 92` cap **unchanged** (spec §19.1 defers the decision), and emit `applied_factor` and `result_clamped` assumptions for them. Band state: `ladder` for `death_risk_in_hospital` (`[1.0, 3.01]`) and `death_risk_6m` (`[3.0, 8.01]`); `NO_BANDS_PUBLISHED` for the other three.

- [ ] **Step 4: Verify pass; add `"grace2"` to `MIGRATED_IDS`.**

- [ ] **Step 5: Commit.** `git commit -am "refactor: grace2 returns all five outcomes in the standard envelope"`

### Task 10: `prevent_cvd_base10y`

**Files:** `cardioriskmcp/calculators/prevent_cvd_base10y.py`, `tests/test_prevent_cvd_base10y.py`

**Produces:** measures `total_cvd_risk_10y`, `ascvd_risk_10y`, `heart_failure_risk_10y`, `chd_risk_10y`, `stroke_risk_10y`.

- [ ] **Step 1: Rewrite tests.** Add: all five measures are present in every response; `ascvd_risk_10y` carries `[3.0, 5.0, 10.0]`; the other four carry `band: null` plus `no_published_risk_categories`; `assumptions` records `unit_interpreted` for `chol_unit` and `defaulted_selector` for `outcome`.

- [ ] **Step 2: Verify failure.**

- [ ] **Step 3: Migrate.** `_compute` returns `risk_scores` for all five outcomes — the four currently discarded become measures. Delete the `prob_pct = score * 100` re-scaling inside `_get_risk_level`; the base bands each measure's own percentage value.

- [ ] **Step 4: Verify pass; add `"prevent_cvd_base10y"` to `MIGRATED_IDS`.**

- [ ] **Step 5: Commit.**

### Task 11: `life_hf`

**Files:** `cardioriskmcp/calculators/life_hf.py`, `tests/test_life_hf.py`, **plus `cardioriskmcp/core/base.py`, `tests/test_core_base.py` and `tests/test_contract_envelope.py`** — an authorised mid-batch addition, see Step 0.

- [ ] **Step 0: Add the `measures_for` hook to the base.** `BaseCalculator.measures_for(self, validated: I) -> tuple[MeasureSpec, ...]`, default returning `self.measures`. The key-set assertion compares against the **resolved** set, not the class attribute. Consistent with `headline` already being `str | Callable[[I], str]` — call-dependence is an accepted shape here. Used by three calculators (`life_hf`, `life_preserved`, `smart2_hf`), so not a special case. `tests/test_core_base.py` gains tests: the default returns the static tuple; the resolved set drives the key-set check; a subclass returning a different set is accepted. `tests/test_contract_envelope.py` enumerates measures **per sample input** through `measures_for`, and the generated boundary test likewise — every measure these three declare is `NoBandsPublished` or `NOT_APPLICABLE`, so no ladder walking is weakened for calculators that do have ladders.

  **Why not declare all horizons statically:** the `<years>`-keyed measures cannot be declared once — a static `_2y` survival measure is wrong for a `years=5` call. Expanding all four families to 1y..10y instead takes `life_hf` to ~132 measures and 40-50 KB per call, roughly 12-15k tokens, most of it redundant complements at horizons nobody asked about. "Free to compute" is the wrong test; free to *read* is the one that matters.

**Produces:** ~50 measures per spec §13 — the composite and all-cause-death families at all ten yearly horizons plus lifetime, for both regimens; the `<years>`-keyed measures at the selected horizon; plus audit `LifeHfAudit(region, raas_therapy, beta_blocker, add_on_therapies, proposed_raas_therapy, proposed_beta_blocker, proposed_add_on_therapies, trial_context, clamped_intervals)`.

- [ ] **Step 1: Write the Review Focus 1 test first:** age 90, `years=2`. The selected 2-year horizon is inside the lifetable, but `hf_hosp_or_death_risk_10y` is not. Assert that measure has `value is None`, all three band fields null, and an `interpretation` starting with the measure's own label then `"not available — "` followed by the reason (spec §8.2 template). Assert `headline == "hf_hosp_or_death_risk_2y"` and that no other measure is promoted into the headline slot. The reason is declared as `null_reason` on the affected `MeasureSpec`s inside `life_hf.py` — there is no per-call channel for it. **Do not delete `_horizon_within_baseline_table`** and do not touch `test_rejects_horizon_past_age_95`; the age+years guard is what keeps the headline non-null, and it carries over verbatim. Then rewrite the rest, keeping every existing number.

- [ ] **Step 2: Verify failure.**

- [ ] **Step 3: Migrate** `life_hf.py`: `_build_result` disappears; `_compute` returns the value dict. Declare **all ten yearly horizons plus lifetime** for the composite family (`hf_hosp_or_death_risk_*`) and the all-cause-death family (`all_cause_death_risk_*`), for both the current and the proposed regimen — the lifetable yields `risk_at_year` for any year 1–10 at no cost, which is the same reasoning that made `smart2` return ten horizons (spec §5.2). Measures keyed `<years>` stay at the **selected** horizon only. **Complete the proposed-regimen measure set** (spec §18 decision 13): the current regimen's horizons, `overall_survival_<years>` and `all_cause_median_survival_age` must each have an `_on_proposed_regimen` twin. These are reads of the lifetable that already exists — no new arithmetic. Survival complements and hazard ratios are `NOT_APPLICABLE` band state with `direction: higher_is_better` where appropriate.

- [ ] **Step 4: Verify pass; add `"life_hf"` to `MIGRATED_IDS`.**

- [ ] **Step 5: Record response size.** `python -c "..."` dumping one `life_hf` result; paste the character count into the commit body. Spec §20 risk 3 asks for this measurement.

- [ ] **Step 6: Commit.**

---

## Batch 2 — Remaining subclass calculators

For each task run the **Standard Migration Steps** cycle. The paragraphs below state only what differs.

### Task 12: `score2_hf`

**Files:** `cardioriskmcp/calculators/score2_hf.py`, `tests/test_score2_hf.py`
**Measures:** `hf_risk_10y` (headline), `hf_risk_30y`.
**Specifics:** `hf_risk_30y` is `value: null` above age 59, with `null_reason="the 30-year calibration is published only for ages 40-59"` declared on its `MeasureSpec`. Both measures are `NoBandsPublished("neither the SCORE2-HF publication nor the 2026 ESC HF / CKD guidelines define cut-offs")`; the base emits the warning, the module does not. `imputed_fields` becomes `Assumption(kind="imputed_input", ...)` per imputed predictor. The existing do-not-sum and saturation warnings become codes `do_not_sum_with_score2_cvd` and `saturation_risk`.

### Task 13: `smart2_hf`

**Files:** `cardioriskmcp/calculators/smart2_hf.py`, `tests/test_smart2_hf.py`
**Measures:** `hf_risk_<years>` (headline), `hf_risk_lifetime`, `competing_non_hf_death_<years>`, `hf_free_life_expectancy`.
**Specifics:** `hf_free_life_expectancy` is `unit="years"`, `direction="higher_is_better"`, `NOT_APPLICABLE`. `hf_risk_lifetime` carries `horizon="lifetime"`. All HF measures `NO_BANDS_PUBLISHED`.

### Task 14: `life_preserved`

**Files:** `cardioriskmcp/calculators/life_preserved.py`, `tests/test_life_preserved.py`
**Measures:** `hf_hosp_or_cv_death_risk_{1y..10y,lifetime}` (headline is the selected `<years>`), `competing_non_cv_death_<years>`, `hf_hosp_free_life_expectancy`, `treatment_hazard_ratio`. **`audit: null`.**
**Specifics:** mixed precision — 2 dp for percentages, 1 dp for the life-expectancy measure, 4 dp for the hazard ratio. Precision is declared per measure, so no module-level `round()` survives. `audit` stays null: `therapies` and `lvef` are inputs the caller supplied, not decompositions of the computation, and decision 12 reserves `audit` for per-item breakdowns. `treatment_hazard_ratio` is **always emitted**, `1.0` when `therapies` is empty — this changes one existing expectation from `is None` to `1.0`, which must be called out in the commit body as a representation change (the same test already pins `_treatment_hazard_ratio(...) == 1.0`, so the value was never in dispute; only whether the payload admitted it). The risk family is declared at all ten yearly horizons plus lifetime; the descriptive measures go through `measures_for`. Report the payload size.

### Task 15: `pah_risk_3strata` and `pah_risk_4strata`

**Files:** `cardioriskmcp/calculators/pah_risk_3strata.py`, `cardioriskmcp/calculators/pah_risk_4strata.py`, `tests/test_pah_risk_3strata.py`, `tests/test_pah_risk_4strata.py`
**Measures (both):** `mean_stratum_grade` (headline), `estimated_1y_mortality_pct`.
**Specifics:** delete **both** `_get_risk_level` and `_risk_level_from_mean` from each module — one `BandLadder` per measure replaces four functions across the pair. `estimated_1y_mortality_pct` is `NOT_APPLICABLE` with `value: null` and a `null_reason` — the guideline publishes a mortality **range** per stratum, not a point estimate — and the range string moves to `audit` so both test files' pinned expectations carry over verbatim. `pah_4strata` additionally emits `guideline_gap` for its overlapping published ranges. `pah_4strata`'s points ladder is on the **integer** grid — floors `2 / 3 / 4`, not `1.5 / 2.5 / 3.5` — because the value being banded is the rounded integer mean at precision 0; mean 1.5–2.49 rounds to 2 and is `intermediate_low`, 2.5–3.49 rounds to 3 and is `intermediate_high`, ≥3.5 rounds to 4 and is `high`, and <1.5 rounds to 1 and is `low`. Behaviour is identical to today; the declaration is now on-grid, which is what makes Task 5's generated boundary test meaningful for it. `pah_4strata` keeps the raw mean in `audit.mean_score` at 2 dp and the rounded integer as the measure value. `intermediate_substratum`, `total_points`, `variables_used`, `variable_grades` move to audit.

### Task 16: `rcri`

**Files:** `cardioriskmcp/calculators/rcri.py`, `tests/test_rcri.py`
**Measures:** `rcri_points` (headline), `mace_risk_30d`.
**Specifics:** `rcri_points` is `NO_BANDS_PUBLISHED`; `mace_risk_30d` carries the same state. `estimated_mace_risk_ci`, `outcome_definition`, `model_auc`, `criteria_present` move to `RcriAudit`.

### Task 17: `lqts_diagnostic_score`

**Files:** `cardioriskmcp/calculators/lqts_diagnostic_score.py`, `tests/test_lqts_diagnostic_score.py`
**Measures:** `lqts_diagnostic_points`, `horizon="not_time_indexed"`, ladder `[1.5, 3.5]` on the 0.5 grid.
**Specifics:** delete the `lqts_probability` field (duplicate of the band). `criteria_points`, `meets_score_criterion`, `meets_qtc_criterion`, `clinical_diagnosis_supported`, `genetic_testing_indicated` move to audit.

### Task 18: `khorana`

**Files:** `cardioriskmcp/calculators/khorana.py`, `tests/test_khorana.py`
**Measures:** `vte_risk_points` (headline, ladder `[1, 3]`), `estimated_vte_risk_2.5m` (new).
**Specifics:** this is the Review Focus 4 reference case — write the test first. `estimated_vte_risk_2.5m` carries `horizon="2.5m"` and is **`NOT_APPLICABLE` with `value: null`** — the source publishes an observed range per risk group, not a point estimate — with the range string in audit, mirroring `pah_risk_3strata`. Attach `actions=[Action(at_least=2, action="consider thromboprophylaxis with apixaban 2.5 mg twice daily", source="ehac244 / chk_072_07_856b54d0")]` to `vte_risk_points`. Add a test asserting that a score of exactly 2 yields `band == "intermediate"` **and** a non-empty `actions` list — the mismatch spec §7 exists to fix.

### Task 19: `smart2`

**Files:** `cardioriskmcp/calculators/smart2.py`, `tests/test_smart2.py`
**Measures:** `ascvd_risk_1y` … `ascvd_risk_10y`; headline is `ascvd_risk_<years>`.
**Specifics:** `_compute` evaluates the linear predictor once and loops `_BASELINE_RISK` for all ten horizons. Add a test asserting ten measures and that the headline equals the `years` selector. All ten are `NO_BANDS_PUBLISHED`.

---

## Batch 3 — The remaining 19 bare calculators

Same cycle as **Standard Migration Steps**. Each task below lists only what differs.

### Task 20: AF and antiplatelet points scores

**Files:** `cha2ds2_va.py`, `cha2ds2_vasc.py`, `has_bled.py`, `dapt.py`, `precise_dapt.py`, `spesi.py` and their tests.
**Measures:** `stroke_risk_points`, `stroke_risk_points`, `major_bleeding_points`, `dapt_points`, `precise_dapt_points` (`horizon="not_time_indexed"`) and `spesi_points` (**`horizon="30d"`** — PESI is a 30-day mortality score and that timeframe is the instrument's whole meaning; spec §5.3 names `30d` as the guideline's phrase for `rcri`, `pesi` and `spesi`, and an earlier draft of this line wrongly said "all `not_time_indexed"`).
**Warning code this task registers:** `recommendation_superseded` — HAS-BLED carries a 2020 Class I recommendation that the 2024 edition supersedes with Class III. This is **not** `guideline_gap`: that code means the published source is incomplete or ambiguous, whereas two editions giving different classes is a settled change over time. `episode` holds the single authoritative edition id; both citations with their classes go in `recommendation`, which is free text.
**Ladders:** `cha2ds2_va` `[1, 2]` `low`/`moderate`/`high` · `cha2ds2_vasc` `ByInput(field="sex")` — male `[1, 2]`, female `[2, 3]` · `has_bled` `[2, 3, 5]` `low`/`moderate`/`high`/`very_high` · `dapt` `[2]` `low`/`high` · `precise_dapt` `[25]` `non_high_bleeding_risk`/`high_bleeding_risk` · `spesi` `[1]` `low`/`high`.
**Specifics:** `cha2ds2_vasc`'s test must assert the two different `band_thresholds` arrays for the same score. `has_bled` carries `guideline.recommendation` for **both** 2020 (Class I, B) and 2024 (Class III, B) and emits a standing warning quoting the Class III.

### Task 21: Percentage scores with fixed ladders

**Files:** `euroscore_ii.py`, `framingham_hard_chd.py`, `qrisk3.py` and their tests.
**Measures:** `in_hospital_mortality_pct` (`horizon="in_hospital"`, ladder `[4.0, 8.01]`) · `hard_chd_risk_10y` (`10y`, `[10.0, 20.0]`) · `cvd_risk_10y` (`10y`, `[5.0, 10.0]`).
**Specifics:** `euroscore_ii` is the grid-boundary reference — write the `8.0 → moderate` / `8.01 → high` test first. `framingham_hard_chd` and `qrisk3` clamp, so they emit `result_clamped` at or above 95% per spec §9.4 — and must also check the `saturation_risk` branch for any measure reaching 95% where the clamp did not bite. `framingham_hard_chd`, `qrisk3` and `euroscore_ii`'s definition nodes are filled by the §16 procedure; where none exists, `episode: null` plus `primary_publication` and a `no_esc_anchor` warning.

### Task 22: ICD-action cardiomyopathy scores

**Files:** `hcm_risk_scd.py`, `lmna_risk_vta.py`, `pln_risk.py` and their tests.
**Measures:** `scd_risk_5y` (ladder `[4.0, 6.0]`) · `vta_risk_5y` (`[5.0, 15.01]`) · `arrhythmic_event_risk_5y` (`[5.0, 15.01]`).
**Specifics:** this task performs the action pass for the three calculators whose docstrings already carry the text. Attach **two** `actions` per measure, at the two **closed** floors only — hcm `4.0` / `6.0`; lmna and pln `5.0` / `15.01` — with "ICD may be considered" and "ICD should be considered", sourced to `ehad194`. Note `lmna_risk_vta` and `pln_risk` use `<= 15` today, so their high rung is `at_least=15.01`.

**Why not three actions.** `select_actions` is cumulative (`value >= at_least`) — spec §7 defines actions as those whose threshold the value has crossed, an escalation ladder. Putting "ICD generally not indicated" at `0.0` would make every patient cross it, so a high-risk HCM patient would read "ICD generally not indicated; ICD may be considered; ICD should be considered" in one payload. The low rung's sentence is a property of the model's guidance, not a per-patient assertion: it stays in the calculator **description**.

**Pin the empty-list distinction in a test:** `actions: []` means *this measure has an action ladder and this value crossed none of it*; `actions: null` means *no action ladder is published for this measure at all*. They must not collapse — "nothing is indicated for you" and "the guideline says nothing here" are different clinical statements.

### Task 23: SCORE2 family remainder

**Files:** `score2_op.py`, `score2_diabetes.py` and their tests.
**Measures:** both `cvd_risk_10y`.
**Ladders:** `score2_op` `[7.5, 15.0]` `low_to_moderate`/`high`/`very_high` · `score2_diabetes` `[5.0, 10.0, 20.0]` `low`/`moderate`/`high`/`very_high`.
**Specifics:** `score2_diabetes`'s ladder is deliberately **not** age-stratified — add a test asserting identical `band_thresholds` at age 45 and age 65, which is the difference from `score2`.

### Task 24: `pesi` and `duke_treadmill`

**Files:** `pesi.py`, `duke_treadmill.py` and their tests.
**Measures:** `pesi_points` (`horizon="30d"`, ladder `[66, 86, 106, 126]`, slugs `very_low`/`low`/`moderate`/`high`/`very_high`) · `duke_treadmill_score` (`not_time_indexed`, `direction="higher_is_better"`, ladder `[-10.0, 5.0]`, slugs `high`/`moderate`/`low`).
**Specifics:** delete `_PESI_RISK_LEVEL_MAP` and `_get_risk_class`; the published class string moves to `PesiAudit.published_class` and is derived from the band slug by a table in the module. `duke_treadmill`'s test asserts `band_scale == ["high", "moderate", "low"]` — ascending value, not severity. There is **no** direction clause in the interpretation: `direction` is a structured field on the measure and the payload carries it. Do not add a prose direction clause for this calculator.

### Task 25: `reveal2` and `reveal2_lite`

**Files:** `reveal2.py`, `reveal2_lite.py` and their tests.
**Measures:** both `pah_mortality_points` (`horizon="1y"`).
**Ladders:** `reveal2` `[7, 9]` · `reveal2_lite` `[6, 8]`.
**Specifics:** do **not** clamp negative totals and do not change the arithmetic — spec §19.2 defers that to a source check. Add a test pinning the current behaviour for a negative total so the future decision is visible, and emit a `guideline_gap` warning noting the published range is unverified.

### Task 26: `smart`

**Files:** `smart.py`, `tests/test_smart.py`
**Measure:** `ascvd_risk_10y`, `NO_BANDS_PUBLISHED`.
**Specifics:** clamp rule per spec §9.4 — silent below 95%, `result_clamped` at or above, naming every affected measure key. Check the `saturation_risk` branch too for any measure reaching 95% where the clamp did not bite.

---

## Batch 4 — Surface, renames, docs

### Task 27: Registry and server discovery surface

**Files:** `cardioriskmcp/core/registry.py`, `cardioriskmcp/core/base.py`, `cardioriskmcp/server.py`, `tests/test_registry.py`, `tests/test_server.py`

**Interfaces:**
- Produces: `CalculatorDescription.input_schema` (renamed from `schema`), plus `measure_keys: list[str]` and `output_schema: dict`; `describe_one` returns both schemas.

- [ ] **Step 1: Rewrite the registry tests.** `list_calculators()` entries carry `id`, `description`, `measure_keys` and `measures: [{key, label, unit, horizon}]` — **`unit` appears per measure and nowhere else**; there is no per-calculator `unit` and no `score_unit` key. A single per-calculator unit would be false for the 8 calculators whose measures span percent/points/years/ratio, and `score_unit` existed only because the old envelope had one `score` field.
- [ ] **Step 1b: Contract vs input failure labelling.** `BaseCalculator.calculate` wraps the assembly section so a `ValidationError` raised there becomes `ResultContractError` (defined in `core/envelope.py`, raised `from exc`). The registry branches on exception **type**, never on `exc.title` — that is a pydantic implementation detail and it would break silently on an upgrade, mislabelling input errors as contract errors with no test failing.

- [ ] **Step 2: Verify failure.**

- [ ] **Step 3: Implement** the rename and the output-schema derivation from `self.measures` — the schema is generated from the envelope types plus the calculator's declared keys, not hand-written.

- [ ] **Step 4: Verify pass.**

- [ ] **Step 5: Commit.** `git commit -am "feat: discovery surface exposes the output schema and measure keys"`

### Task 28: Input renames and unit declarations

**Files:** `cardioriskmcp/calculators/euroscore_ii.py`, `tests/test_euroscore_ii.py`, `tests/test_contract_envelope.py`, **`cardioriskmcp/core/` (new `INPUT_UNITS` registry), and every calculator module with a unit-bearing numeric input field — measured at ~30 of 33 modules, ~120 fields.** An earlier version of this line named one module; the invariant is corpus-wide, and a contract test parametrized over all 33 ids that constrains only one is coverage that asserts nothing.

- [ ] **Step 1: Write failing tests:** `euroscore_ii` accepts `sex` and rejects `gender`; every input field whose description names a unit carries a matching `units` metadata entry.

- [ ] **Step 1b: `INPUT_UNITS` is a closed registry.** Add `INPUT_UNITS: frozenset[str]` to `core/` alongside `WARNING_CODES`, holding one canonical spelling per physical input unit (`mmHg`, `mg/dL`, `mmol/L`, `mmol/mol`, `g/dL`, `mL/min/1.73 m2`, `pg/mL`, `×10⁹/L`, `years`, `minutes`, `mm`, `ms`, `percent`, `Wood units`, `beats/min`, …). Every `json_schema_extra={"units": …}` value must be a member — a non-member is a contract failure naming the value and the allowed set. The test asserts **exact membership**, with no alias tolerance and no spacing heuristics: a test that needs fuzzy string matching to check a controlled vocabulary is telling you the vocabulary belongs in the type system. A unit that does not fit is reported, not invented.

- [ ] **Step 2: Verify failure.**

- [ ] **Step 3: Implement.** `gender` → `sex` with `normalize_sex`. Add `json_schema_extra={"units": ...}` to fields whose description states a unit; do not rename any other field (spec §12 defers that). Also delete the now-dead `score_unit` property overrides from all 33 calculator modules — the per-measure `unit` on `MeasureSpec` replaced them, and leaving 33 stale overrides that must agree with a declaration they no longer feed is exactly the drift this plan removes. `BaseCalculator.score_unit` itself goes in the same commit.

- [ ] **Step 4: Verify pass.**

- [ ] **Step 5: Commit.**

### Task 29: Node-id and action verification pass

**Files:** `docs/calculators.md`, all 33 calculator modules (the `guideline` field only)

- [ ] **Access note.** Worker children do not have the `ecs-guidelines` MCP tools in their allowlist. The parent authorised calling the **same read-only server** over its configured HTTP endpoint from bash (`list_guidelines`, `get_toc`, `list_tables`, `list_figures`, `search`, `get_node`, `get_context` only). Every confirmation must record the tool, the query, the node id returned and the title/caption text that shows the match — a bare "confirmed" is not re-runnable. Anything that does not resolve stays null and is listed as UNCONFIRMED.
- [ ] **Step 1: Run the spec §16 procedure** for every calculator marked 📄 or ❓ in `docs/audit/result-contract-2026-10.md` §3, using the `ecs-guidelines` MCP tools. Record `definition`, `bands` and `recommendation` separately per calculator.

- [ ] **Step 2: Add a test** in `tests/test_contract_envelope.py` asserting that every calculator's `guideline` has at least one non-null source, and that any calculator with `episode: null` emits `no_esc_anchor`.

- [ ] **Step 3: Apply the action pass** — for each banded calculator, search its episode for the score name; where a recommendation or prose chunk attaches a clinical action to a threshold, add the `Action` with its node id; where none does, leave `actions: None`.

- [ ] **Step 3b: Verify the PLN ICD recommendation wording.** `pln_risk`'s docstring says "ICD should be considered with **stronger recommendation**" where `hcm_risk_scd` and `lmna_risk_vta` say "ICD should be considered". Task 22 used the plan's three texts verbatim pending this check. Search the episode for the PLN-specific recommendation and, if the source really does recommend more strongly for PLN, correct that calculator's action text to match the node. Inventing a distinction without a source is as bad as erasing one the module documents.

- [ ] **Step 3c: Confirm the node behind the ICD action sources.** `hcm_risk_scd`, `lmna_risk_vta` and `pln_risk` declare their actions with `source: "ehad194"` — the episode, not a node — because Task 22 had no confirmed node id for the ICD ladder, and their `guideline.bands` is null for the same reason. Run the §16 procedure and replace each `source` (and fill `guideline.bands`) with the node that prints the `<4 / 4–6 / ≥6` and `<5 / 5–15 / >15` categories, or with a PMID if the corpus has none.

- [ ] **Step 4: Update `docs/calculators.md`** with the confirmed node ids, and add the `tbl_ehab484-T5` citation for the SCORE2 band cut-offs (spec §19.3).

- [ ] **Step 2: Run the full suite.** `python -m pytest tests/ -q --continue-on-collection-errors` → zero errors.

- [ ] **Step 6: Commit.** `git commit -am "docs: verify guideline node ids and complete the action pass"`

### Task 30: Remove the migration guard, refresh docs, write ADR-0004

**Files:** `tests/contract/migration.py`, `tests/test_contract_envelope.py`, `tests/test_registry.py`, `README.md`, `missing.md`, `docs/adr/0004-result-envelope-assembled-by-base-class.md`, `docs/adr/0002-calculator-result-subclasses.md`

- [ ] **Step 1: Delete** `tests/contract/migration.py`, delete the `calculator_for` **path-loading** helper (now living in `tests/contract/migration.py` and preloaded from `tests/conftest.py` — remove **both** the loader and the conftest call), and re-parametrise the suite over the real registry. **`SAMPLE_INPUTS` is not a migration artifact** — move it to a data-only `tests/contract/samples.py` imported by both `test_contract_envelope.py` and `test_registry.py`, and add an assertion that `set(SAMPLE_INPUTS) == set(registry ids)`, or the samples silently stop covering the corpus the first time a calculator is added. The path-load exists only because importing any calculator submodule runs `calculators/__init__.py`, which re-exports all 33 — during migration that is an `ImportError` naming the deleted `CalculatorResult`. Once every calculator is migrated, normal import works and the device must go, or it silently hides a future relative import in a calculator module.

- [ ] **Step 2: Run the full suite.** `pytest -q` → zero failures, and the contract suite now covers 33 ids.

- [ ] **Step 3: Grep for residue in LIVE CODE.** The gate is code-scoped: no match for `risk_level`, `score_type`, `score_unit`, `"Not available"` or `"Not applicable"` outside comments and docstrings. Put the exact command in the commit body so it is re-runnable. Prose references to deleted symbols are **kept deliberately** — they are the evidence base for the round-then-band sweeps, the reproduced floors and the §6.6 provenance — but each must read as history and name the current mechanism beside the old one. A bare present-tense mention of a dead symbol misleads a reader; a framed one informs them. Record the scoping in a test or lint note so nobody widens the gate back and erases the narrative.

- [ ] **Step 4: Rewrite** the two `calculate` response examples in `README.md` against the real envelope, and fix `missing.md`'s "30 calculators" to 33.

- [ ] **Step 5: Write** `docs/adr/0004-result-envelope-assembled-by-base-class.md` recording the flat `scores[]` + `headline` shape, bands and actions as declared data, the clean break with no aliases, and — explicitly — the ADR-0002 constraints that survive it (additive audit subclasses, guidance in warnings not control flow, no generic `details: dict`). Add a `Status: Amended by ADR-0004` line to ADR-0002.

- [ ] **Step 6: Commit and bump** `pyproject.toml` version to `0.2.0`.

---

### Task 31: Bucket-keyed actions (follow-up, not in this release)

**Files:** `cardioriskmcp/core/declaration.py`, `cardioriskmcp/core/resolution.py`, `cardioriskmcp/calculators/{score2,cha2ds2_vasc,geneva}.py`, `tests/test_core_declaration.py`, `tests/test_core_resolution.py`, the three calculator test files.

**Why it is deferred.** `ByInput.ladders` accepts only `BandLadder | NoBandsPublished`, and `MeasureSpec.actions` is one flat list. Three calculators have guideline actions whose thresholds differ per bucket, so a flat list would attach the wrong threshold to the wrong patient — the exact failure mode this plan exists to prevent. Task 29 ruled `actions: None` for them rather than land a core change in the final task that would reach the whole-branch review having passed no review of its own.

**The lookups are already done** (verified against the guideline corpus by the Task 29 worker):

| calculator | bucket field | action source node | thresholds per bucket |
| --- | --- | --- | --- |
| `score2` | `age` | `tbl_ehab484-T23` | ≥7.5% under 50; ≥10% for 50–69 (Class I C); 2.5–<7.5 / 5–<10 (Class IIa C) |
| `cha2ds2_vasc` | `sex` | `tbl_ehaa612-T29` | ≥2 men / ≥3 women (Class I A); 1 men / 2 women (Class IIa B) |
| `geneva` | `version` | `tbl_ehz405-T17` + `-T5` | ≥4 original / ≥2 simplified (Class I C) |

**Shape.** Make the `ByInput` bucket value a record — `{band: BandLadder | NoBandsPublished, actions: list[Action] | None}` — rather than adding a parallel `actions_by_input` field. One keyed lookup, not two that must be kept in agreement.

**Known gap to record in ADR-0004:** these three ship with published clinical guidance absent from the data. That is the defect class `docs/audit/result-contract-2026-10.md` catalogued, and it is knowingly left open, cited, and scheduled.

## Appendix A — Measure declaration values

Values an implementer cannot invent. Ladders are `(slug, at_least)` in ascending `at_least`; the lowest band's `at_least` is `None`. All points measures are `unit="points"`, `direction="higher_is_worse"` and `horizon="not_time_indexed"` unless the row says otherwise. Percent measures are `unit="percent"`, `direction="higher_is_worse"`, `precision=2` unless stated.

**Legend for the ladder column.** `NO_BANDS_PUBLISHED` means declare `NoBandsPublished(reason)` — write that calculator's own reason, taken from the prose already in its module docstring; the base emits the warning. `NOT_APPLICABLE` is the singleton and needs no reason.

**How many horizons a calculator declares.** One rule, so no task has to guess:

- **Risk families** — the event-probability measures a caller might want at any horizon the model supports — are declared at **every** horizon the model yields for free. `score2_hf` (10y, 30y), `smart2` (1y..10y), `life_hf` and `life_preserved` (1y..10y + lifetime).
- **Descriptive and complement measures** — survival complements, competing-cause decomposition, life expectancy, hazard ratio, median ages — are declared at the **selected** horizon only, resolved through `measures_for`.

**A ladder is always stated on the grid of the value it bands.** Floors must be reachable values of that measure at its declared precision, or Task 5's generated boundary test will step past them. `pah_risk_4strata` is the case that proves the rule: its guideline quotes mean-score bands at 1.5 / 2.5 / 3.5, but the measure value is the *rounded integer* mean at precision 0, so the floors are declared `2 / 3 / 4` — behaviourally identical, and on-grid.

| Calculator | Measure key | horizon | precision | ladder |
|---|---|---|---|---|
| `cha2ds2_va` | `stroke_risk_points` | — | 0 | `low`/None · `moderate`/1 · `high`/2 |
| `cha2ds2_vasc` | `stroke_risk_points` | — | 0 | ByInput `sex`: male `low`/None · `moderate`/1 · `high`/2; female `low`/None · `moderate`/2 · `high`/3 |
| `dapt` | `dapt_points` | — | 0 | `low`/None · `high`/2 |
| `duke_treadmill` | `duke_treadmill_score` | — | 1 | `high`/None · `moderate`/-10.0 · `low`/5.0 — **direction `higher_is_better`** |
| `euroscore_ii` | `in_hospital_mortality_pct` | `in_hospital` | 2 | `low`/None · `moderate`/4.0 · `high`/8.01 |
| `framingham_hard_chd` | `hard_chd_risk_10y` | `10y` | 2 | `low`/None · `moderate`/10.0 · `high`/20.0 |
| `geneva` | `pe_points` | — | 0 | ByInput `version`: original `low`/None · `intermediate`/4 · `high`/11; simplified `low`/None · `intermediate`/2 · `high`/5 |
| `geneva` | `pe_points_other_scale` | — | 0 | ladder of the *other* version |
| `geneva` | `pe_points_two_level` | — | 0 | ByInput `version`: original `pe_unlikely`/None · `pe_likely`/6; simplified `pe_unlikely`/None · `pe_likely`/3 — the same points total as `pe_points`, banded under the guideline's **second** classification. Not a duplicate: one band per measure is the envelope's rule, and Table 5 publishes two classifications that can disagree |
| `geneva` | `estimated_pe_prevalence_pct` | — | 0 | `NOT_APPLICABLE` — value is the observed prevalence percent for `pe_points`'s band (10 / 30 / 65). The guideline publishes a prevalence per category, not prevalence thresholds, so there is no ladder to declare and no standing warning to emit |
| `geneva` | `estimated_pe_prevalence_two_level_pct` | — | 0 | `NOT_APPLICABLE` — observed prevalence for `pe_points_two_level`'s band (12 / 30) |
| `grace2` | `death_risk_in_hospital` | `in_hospital` | 2 | `low`/None · `intermediate`/1.0 · `high`/3.01 |
| `grace2` | `death_risk_6m` | `6m` | 2 | `low`/None · `intermediate`/3.0 · `high`/8.01 |
| `grace2` | `death_risk_1y`, `death_risk_3y`, `death_or_mi_risk_1y` | `1y`, `3y`, `1y` | 2 | `NO_BANDS_PUBLISHED` |
| `has_bled` | `major_bleeding_points` | — | 0 | `low`/None · `moderate`/2 · `high`/3 · `very_high`/5 |
| `hcm_risk_scd` | `scd_risk_5y` | `5y` | 2 | `low`/None · `intermediate`/4.0 · `high`/6.0 |
| `khorana` | `vte_risk_points` | — | 0 | `low`/None · `intermediate`/1 · `high`/3 |
| `khorana` | `estimated_vte_risk_2.5m` | `2.5m` | 1 | **`NOT_APPLICABLE`, `value: null`** — Khorana 2015 publishes an observed 2.5-month VTE *range* per risk group (0.3–0.8 / 1.8–2.0 / 6.7–7.1), not a point estimate; the range string stays in `audit`. An earlier draft gave this a percent ladder at 1.8/6.7 — those floors are the lower bounds of the ranges, and lower bound, midpoint and upper bound all band identically under them, so the ladder was decoration over a number the implementer chose. No `guideline_gap` here: unlike PAH, the ranges are disjoint — the absence of a point estimate is what `null_reason` is for |
| `lmna_risk_vta` | `vta_risk_5y` | `5y` | 2 | `low`/None · `intermediate`/5.0 · `high`/15.01 |
| `lqts_diagnostic_score` | `lqts_diagnostic_points` | — | 1 | `low`/None · `intermediate`/1.5 · `high`/3.5 |
| `pah_risk_3strata` | `mean_stratum_grade` | `1y` | 2 | `low`/None · `intermediate`/1.5 · `high`/2.5 |
| `pah_risk_3strata` | `estimated_1y_mortality_pct` | `1y` | 1 | **`NOT_APPLICABLE`, `value: null`** — Table 16 publishes an observed mortality *range* per stratum (`<5` / `5–20` / `>20`), not a point estimate; the range string stays in `audit`. An earlier draft gave this a percent ladder whose floors were the lower bounds of those intervals, which would have made the payload read "5.0%" for a patient whose published range is 5–20% |
| `pah_risk_4strata` | `mean_stratum_grade` | `1y` | 0 | `low`/None · `intermediate_low`/2 · `intermediate_high`/3 · `high`/4 — integer grid; the guideline's 1.5/2.5/3.5 mean-bands round to these |
| `pah_risk_4strata` | `estimated_1y_mortality_pct` | `1y` | 1 | **`NOT_APPLICABLE`, `value: null`** — same reason (§6.2.7: `0–3` / `2–7` / `9–19` / `>20`). Those ranges also **overlap** (0–3 and 2–7), so a value of 2.5 is ambiguous in the source itself; emit `guideline_gap` |
| `pesi` | `pesi_points` | `30d` | 0 | `very_low`/None · `low`/66 · `moderate`/86 · `high`/106 · `very_high`/126 |
| `pln_risk` | `arrhythmic_event_risk_5y` | `5y` | 2 | `low`/None · `intermediate`/5.0 · `high`/15.01 |
| `precise_dapt` | `precise_dapt_points` | — | 0 | `non_high_bleeding_risk`/None · `high_bleeding_risk`/25 |
| `prevent_cvd_base10y` | `ascvd_risk_10y` | `10y` | 2 | `low`/None · `borderline`/3.0 · `intermediate`/5.0 · `high`/10.0 |
| `prevent_cvd_base10y` | `total_cvd_risk_10y`, `heart_failure_risk_10y`, `chd_risk_10y`, `stroke_risk_10y` | `10y` | 2 | `NO_BANDS_PUBLISHED` |
| `qrisk3` | `cvd_risk_10y` | `10y` | 2 | `low`/None · `moderate`/5.0 · `high`/10.0 |
| `rcri` | `rcri_points` | `30d` | 0 | `NO_BANDS_PUBLISHED` |
| `rcri` | `mace_risk_30d` | `30d` | 1 | `NO_BANDS_PUBLISHED` |
| `reveal2` | `pah_mortality_points` | `1y` | 0 | `low`/None · `intermediate`/7 · `high`/9 |
| `reveal2_lite` | `pah_mortality_points` | `1y` | 0 | `low`/None · `intermediate`/6 · `high`/8 |
| `score2` | `cvd_risk_10y` | `10y` | 2 | ByInput `age`: under_50 `low_to_moderate`/None · `high`/2.5 · `very_high`/7.5; age_50_69 `low_to_moderate`/None · `high`/5.0 · `very_high`/10.0 |
| `score2_diabetes` | `cvd_risk_10y` | `10y` | 2 | `low`/None · `moderate`/5.0 · `high`/10.0 · `very_high`/20.0 |
| `score2_hf` | `hf_risk_10y`, `hf_risk_30y` | `10y`, `30y` | 2 | `NO_BANDS_PUBLISHED` |
| `score2_op` | `cvd_risk_10y` | `10y` | 2 | `low_to_moderate`/None · `high`/7.5 · `very_high`/15.0 |
| `smart` | `ascvd_risk_10y` | `10y` | 2 | `NO_BANDS_PUBLISHED` |
| `smart2` | `ascvd_risk_1y` … `ascvd_risk_10y` | `1y` … `10y` | 2 | `NO_BANDS_PUBLISHED` |
| `smart2_hf` | `hf_risk_<years>`, `hf_risk_lifetime` | `<years>`, `lifetime` | 2 | `NO_BANDS_PUBLISHED` |
| `smart2_hf` | `competing_non_hf_death_<years>` | `<years>` | 2 | `NOT_APPLICABLE` |
| `smart2_hf` | `hf_free_life_expectancy` | — | 1 | `unit="years"`, `direction="higher_is_better"`, `NOT_APPLICABLE` |
| `spesi` | `spesi_points` | `30d` | 0 | `low`/None · `high`/1 |
| `life_hf` | `hf_hosp_or_death_risk_{1y..10y,lifetime}` | as named | 1 | `NO_BANDS_PUBLISHED` — all ten yearly horizons, because the lifetable yields `risk_at_year` for any year 1–10 at no cost, exactly as `smart2`'s baseline table does (spec §5.2) |
| `life_hf` | `all_cause_death_risk_{1y..10y,lifetime}` | as named | 1 | `NO_BANDS_PUBLISHED` — same expansion |
| `life_hf` | `hf_hosp_or_death_free_survival_<years>`, `overall_survival_<years>` | `<years>` = **selected horizon, resolved per call** | 1 | `direction="higher_is_better"`, `NOT_APPLICABLE` — do **not** expand to all ten; declared through `measures_for` |
| `life_hf` | `competing_non_cv_death_<years>`, `cv_death_or_hfh_incidence_<years>` | `<years>` = selected horizon, per call | 1 | `NOT_APPLICABLE` — also via `measures_for` |
| `life_hf` | `hf_hosp_free_median_age`, `all_cause_median_survival_age` | — | 1 | `unit="years"`, `direction="higher_is_better"`, `NOT_APPLICABLE` |
| `life_hf` | `treatment_hazard_ratio` | — | 4 | `unit="ratio"`, **`direction="higher_is_worse"`**, `NOT_APPLICABLE` — it is the net hazard multiplier applied to the CV functions, and the module docstring says a value above 1 means background therapy is missing and risk was raised. An earlier draft of this table had it backwards |
| `life_hf` | `absolute_risk_reduction_pct` | `<years>` | 1 | `NOT_APPLICABLE`, **`direction="higher_is_better"`** — ARR is current minus proposed, so a larger value is a larger benefit. It must not inherit the percent default |
| `life_hf` | `gained_event_free_years` | — | 1 | `unit="years"`, `direction="higher_is_better"`, `NOT_APPLICABLE` |
| `life_hf` | every measure above, suffixed `_on_proposed_regimen` | as above | as above | as above — **completed per spec §18 decision 13**, and **omitted entirely** (not nulled) when no proposal was supplied; `measures_for` includes the family only then |
| `life_preserved` | `hf_hosp_or_cv_death_risk_{1y..10y,lifetime}` | as named | 2 | `NO_BANDS_PUBLISHED` — all ten yearly horizons, same rule as `life_hf` and `smart2` |
| `life_preserved` | `competing_non_cv_death_<years>` | `<years>` = selected horizon, per call | 2 | `NOT_APPLICABLE` — via `measures_for` |
| `life_preserved` | `hf_hosp_free_life_expectancy` | — | 1 | `unit="years"`, `direction="higher_is_better"`, `NOT_APPLICABLE` — via `measures_for` |
| `life_preserved` | `treatment_hazard_ratio` | — | 4 | `unit="ratio"`, **`direction="higher_is_worse"`**, `NOT_APPLICABLE` — same construction as `life_hf`'s. **Always emitted**, and `1.0` when `therapies` is empty: the factor was computed and equals one, so null would be false. `life_hf` already reports 1.0 on the assumed background; a sibling going null-when-unsettled is the inconsistency this refactor removes |
