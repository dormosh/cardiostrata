# Resolved-Variable Ledger Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every `calculate` response carries a `variables[]` ledger stating, for each input, what was supplied, in what unit, what the model used, and where the value came from.

**Architecture:** One new required field on the `RiskResult` envelope, assembled entirely by `BaseCalculator._assemble` from the validated input model plus three new optional disclosures a calculator can return on `Computation` (`derivations`, `ignored_fields`, `considered_absent`). Because the base builds the list, completeness is structural: a calculator cannot produce a ledger with a hole in it. Three `AssumptionKind` members and their three matching `Warning` codes are deleted, because the ledger now owns those facts.

**Tech Stack:** Python 3.12, Pydantic v2, FastMCP, pytest.

**Spec:** `docs/superpowers/specs/2026-10-13-resolved-variable-ledger-design.md` — read it alongside this plan; every task cites the section it implements.

## Global Constraints

- Python 3.12+; Pydantic v2 only. No new dependencies.
- Clean break, no aliases and no deprecated shims (spec §3; the 2026-10-10 design's decision 11).
- `AssumptionKind` after this plan is exactly: `defaulted_selector | result_clamped | applied_factor | ladder_selected`.
- `variables[]` is required on every response, `min_length=1`, always on, never behind a flag (spec §4.1).
- `unit` and `used_unit` are members of `INPUT_UNITS` in `cardioriskmcp/core/input_units.py`, or `None` for a non-quantity field. They are never the output `Unit` Literal from `core/envelope.py`.
- `used_value` for a converted quantity is rounded to **3 decimal places**, and its `derivation` prose always states the factor (spec §4.2).
- `derivation` is `None` only when `state == "supplied"` and `used_value` equals the validated value of the field (spec §4.2).
- A calculator never writes the `no_published_risk_categories` warning itself; the base emits it from declarations. Unchanged, and `_check_warning_ownership` still enforces it.
- A calculator never writes a `predictor_ignored` warning itself after Task 5; the base emits it from `Computation.ignored_fields`.
- Test command is `pytest tests/ -q`. The suite is 5616 tests at 0.2.0; the count is whatever `pytest` prints.
- Field `title` wording (spec §6.4): the quantity as the guideline names it, no unit, no parenthetical thresholds. `"Total cholesterol"`, never `"Total cholesterol in mg/dL (200 is desirable)"`.

## Review Focus

The spec implies these and no single task's happy-path tests exercise them. Each line gets its test in the task named.

1. **An explicit `null` for an optional field** (`{"diabetes": false, "age_diabetes_diagnosis": null}`) is a legitimate, already-tested call shape. A reasonable person expects it to read as *not supplied* — never as `state: "supplied"` with a null value, and never as a `ResultContractError`. → Task 2.
2. **A field supplied but never read on this branch** (`grace2` long form with `renal_failure`; `score2_diabetes` with `diabetes: false`). A reasonable person expects the ledger to say `ignored` with a reason, not to present the value as a variable the score rests on. → Task 6.
3. **A conversion that only runs under a selector** (PREVENT's `chol_unit` of `mg/dl` versus `mmol/l`). A reasonable person expects `used_value` to be converted when the conversion ran and to repeat `value` when it did not — the same field, two different ledgers. → Task 4.
4. **A defaulted value that is the model's own centring value** (`smart2_hf.hscrp` at 2.0 mg/L contributes exactly zero). A reasonable person expects `defaulted` with prose saying it contributes zero — not `ignored`, which would say the variable was dropped. → Task 7.
5. **A field that drives several measures through a `ByInput` ladder** (`geneva.version`, `score2.age`). A reasonable person expects exactly one ledger entry for that field, however many measures it selects. → Task 2.

---

### Task 1: The `Variable` contract model

Adds the ledger's data model to the envelope. Nothing populates it yet; `RiskResult` gains the required field and the envelope's own unit tests are updated to supply it.

**Files:**
- Modify: `cardioriskmcp/core/envelope.py` (after `class Assumption`, before `class Warning`)
- Test: `tests/test_core_envelope.py`

**Interfaces:**
- Consumes: nothing new.
- Produces: `VariableState`, `Variable(field: str, label: str, state: VariableState, value: Any, unit: str | None, used_value: Any, used_unit: str | None, derivation: str | None)`, and `RiskResult.variables: list[Variable]` (required, `min_length=1`). Task 2 consumes all three.

- [ ] **Step 1: Write the failing tests** in `tests/test_core_envelope.py`. Add a `_variable(**overrides)` helper returning a valid `Variable` dict with `field="age"`, `label="Age"`, `state="supplied"`, `value=67`, `unit=None`, `used_value=67`, `used_unit=None`, `derivation=None`, and these tests: `test_variable_accepts_a_supplied_quantity`, `test_variable_state_outside_the_closed_vocabulary_is_rejected`, `test_variables_rejects_an_empty_list`, `test_headline_is_accepted_when_a_variables_list_is_present` (the existing `test_headline_must_name_a_measure_key` fixture must gain `variables`), `test_ignored_state_requires_a_non_null_value_and_null_used_value`, `test_not_supplied_state_requires_a_null_value`.

- [ ] **Step 2: Run them to verify they fail**

Run: `pytest tests/test_core_envelope.py -q`
Expected: FAIL with `ImportError: cannot import name 'Variable'` / `NameError`.

- [ ] **Step 3: Implement** in `cardioriskmcp/core/envelope.py`: the `VariableState` `Literal` with the five members from spec §4.2, the `Variable(BaseModel)` with exactly the eight fields and types from spec §4.2, a `model_validator(mode="after")` enforcing the two state/value rules from Step 1, and `variables: list[Variable] = Field(min_length=1)` on `RiskResult` placed after `scores`. Extend the module docstring's list of what the envelope carries, so "a typed audit payload and the disclosure lists" also names the ledger.

- [ ] **Step 4: Update every existing `RiskResult(...)` construction in `tests/test_core_envelope.py`** to pass `variables=[_variable()]`. These currently fail with `ValidationError: variables Field required`: `test_minimal_result_round_trips_through_model_dump`, `test_audit_keeps_its_subclass_fields_through_model_dump`, `test_result_is_frozen`, `test_scores_rejects_an_empty_list`, `test_duplicate_measure_keys_are_rejected`, `test_headline_must_name_a_measure_key`, `test_headline_is_accepted_when_it_names_a_key`, and every other construction in that file.

- [ ] **Step 5: Run the envelope tests**

Run: `pytest tests/test_core_envelope.py -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add cardioriskmcp/core/envelope.py tests/test_core_envelope.py
git commit -m "feat: add the Variable ledger model to the result envelope"
```

---

### Task 2: The base assembles the ledger

`_assemble` builds `variables[]` for all 33 calculators from the validated input model, the raw input dict, `model_fields_set`, each field's `title` and its `json_schema_extra={"units": ...}`. This is the task that makes the feature real corpus-wide without touching a calculator.

**Files:**
- Modify: `cardioriskmcp/core/base.py` (`Computation`, `calculate`, `_assemble`, new `_build_variables`)
- Test: `tests/test_core_base.py`, `tests/test_registry.py`

**Interfaces:**
- Consumes: `Variable`, `VariableState`, `RiskResult.variables` from Task 1.
- Produces: `BaseCalculator._build_variables(self, validated: I, raw: dict[str, Any], computation: Computation) -> list[Variable]`; `BaseCalculator._assemble(self, validated: I, raw: dict[str, Any]) -> RiskResult`. Tasks 4, 5 and 9 extend `Computation` and this method.

- [ ] **Step 1: Write the failing test** in `tests/test_core_base.py`:

```python
def test_the_ledger_lists_every_supplied_field_in_declaration_order():
    result = Cha2ds2VascCalculator().calculate({"age": 67, "sex": "female", ...})
    assert [v.field for v in result.variables] == list(Cha2ds2VascInput.model_fields)
    assert all(v.state == "supplied" for v in result.variables)
    assert all(v.used_value == v.value for v in result.variables)
    assert all(v.derivation is None for v in result.variables)

def test_a_field_the_caller_omitted_is_defaulted_not_supplied(): ...
def test_value_is_the_raw_input_and_used_value_is_the_validated_one():
    # {"sex": "F"} -> value "F", used_value "female", derivation None
def test_an_explicit_null_for_an_optional_field_reads_as_not_supplied(): ...
def test_a_by_input_field_driving_several_measures_appears_once(): ...
def test_the_ledger_carries_the_field_units_metadata_as_unit_and_used_unit(): ...
def test_a_field_without_units_metadata_has_a_null_unit_in_the_ledger(): ...
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_core_base.py -q -k ledger`
Expected: FAIL — `RiskResult` has an empty `variables` or the attribute is absent from the assembly.

- [ ] **Step 3: Implement.** Change `calculate` to keep the raw dict and pass it: `validated = self.get_input_model().model_validate(input_data)` then `return self._assemble(validated, input_data)`. Change `_assemble`'s signature to `(self, validated: I, raw: dict[str, Any])` and pass `variables=self._build_variables(validated, raw, computation)` into `RiskResult`.

- [ ] **Step 4: Write `_build_variables`.** One entry per field of `type(validated).model_fields`, in declaration order. For each: `field` is the name; `label` is the model field's `title` falling back to the field name when absent (Task 3 makes `title` mandatory and this fallback is then dead but harmless); `unit` is `json_schema_extra["units"]` or `None`; `value` is `raw.get(field)`; `state` is `"supplied"` when `field in validated.model_fields_set and raw.get(field) is not None`, `"defaulted"` when the field has a non-`None` model default and was not set or was set to `None`, `"not_supplied"` when it was unset or explicitly `None` and has no default; `used_value` is `getattr(validated, field)` for a supplied field and the validated value for a defaulted one, `None` for `not_supplied`; `used_unit` equals `unit`; `derivation` is `None`. Leave the `computation` parameter unused in this task — Tasks 4, 5 and 9 need it.

- [ ] **Step 5: Run the base tests**

Run: `pytest tests/test_core_base.py -q`
Expected: PASS.

- [ ] **Step 6: Run the whole suite and fix fallout.** Every calculator now emits a ledger, so registry and server tests that compare response dicts change.

Run: `pytest tests/ -q`
Expected: failures only in tests that assert an exact response dict or an exact `model_dump()` key set; update each to include `variables`.

- [ ] **Step 7: Commit**

```bash
git add cardioriskmcp/core/base.py tests/
git commit -m "feat: assemble the resolved-variable ledger for every calculator"
```

---

### Task 3: A `title` on every input field

334 fields across 33 calculators. Mechanical, and it improves the agent-facing input schema as a side effect (spec §6.4).

**Files:**
- Modify: all 33 files in `cardioriskmcp/calculators/`
- Test: `tests/test_contract_envelope.py`

**Interfaces:**
- Consumes: `_build_variables` from Task 2 (reads `title`).
- Produces: `title=` on every `Field(...)` of every `CalculatorInput` subclass. Task 10's `test_20` asserts it.

- [ ] **Step 1: Write the failing test** in `tests/test_contract_envelope.py`, parametrized over `CALCULATOR_IDS` in the style of the §12 input-side checks at `:683-750`:

```python
def test_every_input_field_carries_a_title(calc_id: str):
    untitled = [
        name for name, field in instances[calc_id].get_input_model().model_fields.items()
        if not field.title
    ]
    assert not untitled, f"{calc_id}: input field(s) without a title: {', '.join(untitled)}"
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_contract_envelope.py::test_every_input_field_carries_a_title -q`
Expected: FAIL, naming 334 fields across 33 calculators.

- [ ] **Step 3: Add `title=` to every input field**, calculator by calculator, following the wording rule in Global Constraints. Derive each from the field's existing `description` — take the leading noun phrase and drop the unit and any parenthetical. `description="Body mass index in kg/m² (≥ 35 scores 1 point)."` becomes `title="Body mass index"`. Selector fields get a concept name: `description="Cholesterol unit: mg/dL or mmol/L"` becomes `title="Cholesterol unit"`.

- [ ] **Step 4: Run the input-side checks** — the four §12 tests compare prose against `units` metadata and could be disturbed by an edited description.

Run: `pytest tests/test_contract_envelope.py -q -k "input_units or title or field_gender"`
Expected: PASS. If a §12 prose-versus-metadata check now fails, the description was edited; restore it and keep the change in `title` only.

- [ ] **Step 5: Run the whole suite**

Run: `pytest tests/ -q`
Expected: PASS. `tests/test_registry.py:178` and `tests/test_server.py:81` compare the input schema against itself, so a `title` addition cannot break them.

- [ ] **Step 6: Commit**

```bash
git add cardioriskmcp/calculators/ tests/test_contract_envelope.py
git commit -m "feat: give every calculator input field a human-readable title"
```

---

### Task 4: `Computation.derivations`, and PREVENT's unit conversion

The only genuine unit conversion in the corpus (spec §6.3). Also retires `unit_interpreted` from `AssumptionKind` and from `WARNING_CODES`.

**Files:**
- Modify: `cardioriskmcp/core/base.py`, `cardioriskmcp/core/envelope.py`, `cardioriskmcp/calculators/prevent_cvd_base10y.py`
- Test: `tests/test_core_base.py`, `tests/test_prevent_cvd_base10y.py`, `tests/test_core_envelope.py`

**Interfaces:**
- Consumes: `_build_variables` from Task 2.
- Produces: `Derivation(used_value: Any, used_unit: str | None = None, derivation: str)` and `Computation.derivations: dict[str, Derivation]`. Task 8 reuses it for an input cap, and Task 10's `test_16` validates its keys.

- [ ] **Step 1: Write the failing tests** in `tests/test_prevent_cvd_base10y.py`:

```python
def test_total_c_is_ledged_in_mmol_l_when_chol_unit_defaults_to_mg_dl():
    # total_c=220 -> value 220, unit "mg/dL", used_value 5.689,
    # used_unit "mmol/L", derivation names 38.67
def test_total_c_is_ledged_unchanged_when_the_caller_states_mmol_l():
    # total_c=5.7 -> used_value 5.7, used_unit "mmol/L", derivation None
def test_hdl_c_carries_its_own_conversion_entry(): ...
def test_the_unit_interpreted_assumption_is_gone():
    assert not [a for a in result.assumptions if a.kind == "unit_interpreted"]
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_prevent_cvd_base10y.py -q -k "ledged or unit_interpreted"`
Expected: FAIL — `Derivation` does not exist, and the ledger repeats `220`.

- [ ] **Step 3: Implement `Derivation`** in `core/base.py` next to `Computation`, and `derivations: dict[str, Derivation] = Field(default_factory=dict)` on `Computation`.

- [ ] **Step 4: Extend `_build_variables`** so a field named in `computation.derivations` takes `used_value`, `used_unit` and `derivation` from the entry instead of the defaults, and so `Derivation` keys that name no field of the input model raise `ResultContractError` naming the bad key — the same shape as `_check_measure_keys`. Round a numeric `used_value` to 3 decimal places.

- [ ] **Step 5: Populate it in `prevent_cvd_base10y`.** In `_compute`, when `p.chol_unit` is `mg/dl`, return `derivations={"total_c": Derivation(used_value=round(p.total_c / 38.67, 3), used_unit="mmol/L", derivation="divided by 38.67 to reach the mmol/L scale the PREVENT equations use; the equations then centre and scale this term"), "hdl_c": Derivation(...)}`; when it is `mmol/l`, return `derivations={}`.

- [ ] **Step 6: Delete `_chol_unit_assumptions`** from `prevent_cvd_base10y.py` (`:497-520`) and its call site, and delete the `unit_interpreted` member from `AssumptionKind` in `core/envelope.py` and from `WARNING_CODES` in `core/warning_codes.py`. Update the module docstring at `prevent_cvd_base10y.py:20`, which names `unit_interpreted`.

- [ ] **Step 7: Update the tests that asserted the retired record.** `tests/test_prevent_cvd_base10y.py:701,713` and `tests/test_core_envelope.py:332,372,398,408` reference `unit_interpreted`; replace the calculator assertions with the ledger assertions from Step 1 and the envelope assertions with a check that the kind is absent from `AssumptionKind.__args__`.

- [ ] **Step 8: Run the suite**

Run: `pytest tests/ -q`
Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add cardioriskmcp/ tests/
git commit -m "feat: ledger PREVENT's cholesterol unit conversion; retire unit_interpreted"
```

---

### Task 5: `Computation.ignored_fields` and the `ignored` ledger state

Spec §5. One source produces both the ledger entry and the grouped `predictor_ignored` warning.

**Files:**
- Modify: `cardioriskmcp/core/base.py`, `cardioriskmcp/calculators/score2_hf.py`, `cardioriskmcp/calculators/pah_risk_3strata.py`
- Test: `tests/test_core_base.py`, `tests/test_score2_hf.py`, `tests/test_pah_risk_3strata.py`

**Interfaces:**
- Consumes: `_build_variables` from Task 2.
- Produces: `IgnoredField(field: str, reason: str)` and `Computation.ignored_fields: list[IgnoredField]`. Task 6 consumes it across the rest of the corpus, and Task 10's `test_22` checks it against the warnings.

- [ ] **Step 1: Write the failing tests** in `tests/test_core_base.py`:

```python
def test_an_ignored_field_is_ledged_with_state_ignored_and_a_null_used_value():
    # value is the raw supplied number; used_value and used_unit are None
def test_ignored_fields_sharing_a_reason_produce_one_predictor_ignored_warning():
    # two IgnoredField entries with identical reason -> len(warnings) == 1,
    # and that warning's message names both fields
def test_ignored_fields_with_different_reasons_produce_one_warning_each(): ...
def test_a_calculator_that_names_an_unknown_field_as_ignored_raises_result_contract_error(): ...
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_core_base.py -q -k ignored`
Expected: FAIL — `IgnoredField` does not exist.

- [ ] **Step 3: Implement `IgnoredField`** and `Computation.ignored_fields`, then extend `_build_variables`: a field named there gets `state="ignored"`, `used_value=None`, `used_unit=None`, and `derivation` set to that entry's `reason`. A key naming no input field raises `ResultContractError`.

- [ ] **Step 4: Add `_ignored_warnings(computation) -> list[Warning]` to the base**, grouping entries by `reason` in first-appearance order and emitting one `Warning(code="predictor_ignored", message=...)` per group whose message names every field in the group. Call it from `_assemble`'s `warnings=[...]` list.

- [ ] **Step 5: Migrate `score2_hf`.** Delete the hand-written `predictor_ignored` warning at `score2_hf.py:800-809` and return `ignored_fields=[IgnoredField(field="hba1c", reason=...), IgnoredField(field="age_at_diabetes_diagnosis", reason=...)]` with one shared reason string, `"diabetes is False, so the supplied type 2 diabetes details were not read"`, when `not p.diabetes` and either field was supplied.

- [ ] **Step 6: Migrate `pah_risk_3strata`.** Replace `warnings.append(Warning(code="predictor_ignored", message=f"{key}: {entry.note}"))` at `pah_risk_3strata.py:1004` with an `IgnoredField` entry carrying the same note as its `reason`. Note the behaviour change this deliberately makes: the entry is now returned whenever `peak_vo2_pct_predicted` is superseded by `peak_vo2_ml_kg_min`, not only when the two grades differ (`pah_risk_3strata.py:670-686`).

- [ ] **Step 7: Update the golden assertions.** `tests/test_score2_hf.py:695-698` asserts one warning naming both fields — it should still pass; if the grouped message differs, update the expected text, not the count. `tests/test_pah_risk_3strata.py:554` gains a case for the superseded-but-agreeing pair, which now warns where it previously did not.

- [ ] **Step 8: Run the suite**

Run: `pytest tests/ -q`
Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add cardioriskmcp/ tests/
git commit -m "feat: ledger ignored inputs and emit predictor_ignored from the base"
```

---

### Task 6: The 33-calculator branch audit

Spec §5.1. Walk every calculator's `_compute` and name every field it reads on one branch and not another. Three are already known; the audit is not limited to them.

**Files:**
- Modify: `cardioriskmcp/calculators/grace2.py`, `cardioriskmcp/calculators/score2_diabetes.py`, `cardioriskmcp/calculators/pah_risk_3strata.py`, and any further calculator the audit names
- Test: `tests/test_grace2.py`, `tests/test_score2_diabetes.py`, `tests/test_pah_risk_3strata.py`, `tests/contract/samples.py`

**Interfaces:**
- Consumes: `Computation.ignored_fields` from Task 5.
- Produces: `ignored_fields` populated wherever a branch discards a supplied input.

- [ ] **Step 1: Write the failing tests.** In `tests/test_grace2.py`, `test_renal_failure_supplied_in_long_form_is_ledged_as_ignored` — long form with `renal_failure=True` and `diuretic_usage=True` yields `state == "ignored"` for both and one `predictor_ignored` warning naming both. In `tests/test_score2_diabetes.py`, `test_age_at_diabetes_diagnosis_is_ignored_for_a_non_diabetic` — `diabetes=False` with `age_diabetes_diagnosis=40` yields `state == "ignored"`, mirroring `score2_hf`.

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_grace2.py tests/test_score2_diabetes.py -q -k ignored`
Expected: FAIL — those fields currently ledger as `state == "supplied"` and no warning is emitted.

- [ ] **Step 3: Audit the corpus before implementing.** For each of the 33, list the input fields whose read is guarded by a branch. Known sites: `grace2.py:981-993` (`renal_failure`, `diuretic_usage` unread in long form, reads at `:734-742`, `:766-774`, `:819-841`); `score2_diabetes.py:469-472`; `pah_risk_3strata.py:385-391` (a row's `*_grade` override discards that row's `echo_*` / `cmri_*` / `cpet_*` sub-criteria after the disagreement check). Record what the audit finds in the commit message, and add `ignored_fields` at every site, including ones not listed here.

- [ ] **Step 4: Implement** the `ignored_fields` returns, one shared `reason` string per group.

- [ ] **Step 5: Add contract samples** to `tests/contract/samples.py` for each newly-disclosed branch, following that file's rule that a sample is an input an existing golden test already pins: `grace2` long form with `renal_failure` supplied, and `score2_diabetes` with `diabetes: false` and `age_diabetes_diagnosis` supplied.

- [ ] **Step 6: Run the suite**

Run: `pytest tests/ -q`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add cardioriskmcp/calculators/ tests/
git commit -m "fix: disclose every supplied-but-unread input across the corpus"
```

---

### Task 7: Imputations move from assumptions and warnings into the ledger

Spec §3. Retires `imputed_input` as both an `AssumptionKind` and a `Warning` code.

**Files:**
- Modify: `cardioriskmcp/core/envelope.py`, `cardioriskmcp/core/warning_codes.py`, `cardioriskmcp/calculators/score2_hf.py`, `cardioriskmcp/calculators/smart2_hf.py`
- Test: `tests/test_score2_hf.py`, `tests/test_smart2_hf.py`, `tests/test_core_envelope.py`

**Interfaces:**
- Consumes: `_build_variables` from Task 2.
- Produces: `Computation.imputed_fields: dict[str, Any]` and `Computation.defaulted_prose: dict[str, str]`. The first sets `state="imputed"` with the model-chosen value; the second attaches prose to a `defaulted` entry. Task 10's `test_18` checks both against the state rules.

- [ ] **Step 1: Write the failing tests** in `tests/test_score2_hf.py` and `tests/test_smart2_hf.py`:

```python
def test_hba1c_is_ledged_as_imputed_at_the_cohort_median_for_men():
    # diabetic, hba1c absent -> state "imputed", value None, used_value 51,
    # used_unit "mmol/mol", derivation names the cohort median for men
def test_age_at_diabetes_diagnosis_is_ledged_as_imputed_and_capped_at_age(): ...
def test_no_imputed_input_assumption_or_warning_is_emitted():
    assert not [a for a in result.assumptions if a.kind == "imputed_input"]
    assert "imputed_input" not in {w.code for w in result.warnings}
def test_smart2_hf_hscrp_default_is_ledged_as_defaulted_naming_the_centring_value():
    # state "defaulted", used_value 2.0, used_unit "mg/L", derivation says the
    # CRP term contributes zero
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_score2_hf.py tests/test_smart2_hf.py -q -k "imputed or defaulted"`
Expected: FAIL — those fields ledger as `not_supplied` with a null `used_value`.

- [ ] **Step 3: Implement** `imputed_fields: dict[str, Any] = Field(default_factory=dict)` and `defaulted_prose: dict[str, str] = Field(default_factory=dict)` on `Computation`. In `_build_variables`, a field in `imputed_fields` gets `state="imputed"`, `value=None`, `used_value` from the dict, and a `derivation` naming where the value came from; a field in `defaulted_prose` keeps `state="defaulted"` and takes its `derivation` from the dict. Both are checked against the input model's fields and raise `ResultContractError` on an unknown key.

- [ ] **Step 4: Migrate `score2_hf`.** Delete `_imputation_assumptions` (`:735-761`) and the `imputed_input` warning block (`:781-797`); return `imputed_fields` from `_compute` instead. Keep the clinical guidance the deleted warning carried — "imputation can understate risk by several percentage points in long-duration or poorly controlled diabetes" — by moving that sentence into each entry's `derivation` prose.

- [ ] **Step 5: Migrate `smart2_hf`.** Delete the `imputed_input` `Assumption` at `:920-930` and the `imputed_input` `Warning` at `:951-958`; return `defaulted_prose={"hscrp": "not supplied; defaulted to 2.0 mg/L, the model's own centring value, so the CRP term contributes zero to the linear predictor"}`. The `defaulted_selector` record for `years` stays untouched — that kind is not retired.

- [ ] **Step 6: Retire the name.** Remove `imputed_input` from `AssumptionKind` in `core/envelope.py` and from `WARNING_CODES` in `core/warning_codes.py`. Update the §9.1 comment block in `envelope.py:30-42`, which explains what each kind means.

- [ ] **Step 7: Update the golden assertions** at `tests/test_score2_hf.py:685-690` and `tests/test_smart2_hf.py:906-919`, and `tests/contract/samples.py:214-219`, whose comment says the contract suite sees two `imputed_input` Assumption records.

- [ ] **Step 8: Run the suite**

Run: `pytest tests/ -q`
Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add cardioriskmcp/ tests/
git commit -m "feat: ledger imputed and centring-defaulted inputs; retire imputed_input"
```

---

### Task 8: HCM's input cap moves to the ledger

Spec decision C. Retires `model_capped_value`.

**Files:**
- Modify: `cardioriskmcp/core/envelope.py`, `cardioriskmcp/core/warning_codes.py`, `cardioriskmcp/calculators/hcm_risk_scd.py`
- Test: `tests/test_hcm_risk_scd.py`, `tests/test_core_envelope.py`

**Interfaces:**
- Consumes: `Computation.derivations` from Task 4.
- Produces: a `derivations` entry for a capped input. No new types.

- [ ] **Step 1: Write the failing test** in `tests/test_hcm_risk_scd.py`:

```python
def test_max_wall_thickness_above_the_cap_is_ledged_at_the_capped_value():
    # max_wall_thickness=45 -> value 45, unit "mm", used_value 35,
    # used_unit "mm", derivation names the 35 mm cap and the published model
def test_no_model_capped_value_assumption_is_emitted():
    assert not [a for a in result.assumptions if a.kind == "model_capped_value"]
def test_a_thickness_at_or_below_the_cap_is_ledged_unchanged(): ...
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_hcm_risk_scd.py -q -k "capped or cap"`
Expected: FAIL — `used_value` repeats 45.

- [ ] **Step 3: Implement.** In `hcm_risk_scd._compute`, when `validated_input.max_wall_thickness > _MAX_WALL_THICKNESS_CAP`, return `derivations={"max_wall_thickness": Derivation(used_value=_MAX_WALL_THICKNESS_CAP, used_unit="mm", derivation=<the reason text from hcm_risk_scd.py:273-281>)}`. Delete `_cap_assumptions` (`:255-283`) and its call site.

- [ ] **Step 4: Retire the name.** Remove `model_capped_value` from `AssumptionKind` and from `WARNING_CODES`. `result_clamped` and `applied_factor` stay — they are measure-level, not input-level.

- [ ] **Step 5: Update the golden assertions** in `tests/test_hcm_risk_scd.py` and the kind inventory in `tests/test_core_envelope.py:336,340,372`.

- [ ] **Step 6: Run the suite**

Run: `pytest tests/ -q`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add cardioriskmcp/ tests/
git commit -m "feat: ledger HCM's wall-thickness cap; retire model_capped_value"
```

---

### Task 9: `not_supplied` candidacy for partial-input models

Spec §6.2. PAH-3strata and PAH-4strata declare which absent variables the model would have read.

**Files:**
- Modify: `cardioriskmcp/core/base.py`, `cardioriskmcp/calculators/pah_risk_3strata.py`, `cardioriskmcp/calculators/pah_risk_4strata.py`
- Test: `tests/test_core_base.py`, `tests/test_pah_risk_3strata.py`, `tests/test_pah_risk_4strata.py`

**Interfaces:**
- Consumes: `_build_variables` from Task 2.
- Produces: `Computation.considered_absent: list[str]`. Task 10's `test_15` asserts its effect.

- [ ] **Step 1: Write the failing tests** in `tests/test_pah_risk_3strata.py`:

```python
def test_the_table_16_variables_the_call_omitted_are_ledged_as_not_supplied():
    # a 3-variable call -> the other 7 Table 16 variables appear with
    # state "not_supplied", value None, derivation naming the graded row
def test_grade_override_fields_are_not_candidates_when_the_row_was_not_graded(): ...
def test_rcri_does_not_ledge_the_creatinine_twin_the_call_did_not_use():
    # the negative case from spec decision H: the renal criterion was assessed
    # through serum_creatinine_umol_l, so serum_creatinine_mg_dl is absent entirely
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/test_pah_risk_3strata.py tests/test_rcri.py -q -k "not_supplied or ledged"`
Expected: FAIL — absent fields do not appear at all.

- [ ] **Step 3: Implement** `considered_absent: list[str] = Field(default_factory=list)` on `Computation`. In `_build_variables`, append an entry with `state="not_supplied"`, `value=None`, `used_value=None`, `used_unit=None` for each named field, after the declaration-order entries; raise `ResultContractError` for a name that is not an input field, and for a name the caller actually supplied.

- [ ] **Step 4: Populate it in both PAH calculators** from the Table 16 / four-strata variable sets the call graded, and in `pah_risk_3strata` the sub-criteria of any composite row the call actually graded. Leave every other calculator returning the empty default.

- [ ] **Step 5: Run the suite**

Run: `pytest tests/ -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add cardioriskmcp/ tests/
git commit -m "feat: ledger the variables a partial-input PAH call did not receive"
```

---

### Task 10: The contract-suite invariants

Spec §8. Eight cross-calculator invariants, parametrized over registry ids the way the existing 14 are.

**Files:**
- Modify: `tests/test_contract_envelope.py`, `tests/contract/samples.py`
- Test: `tests/test_contract_envelope.py`

**Interfaces:**
- Consumes: everything Tasks 2-9 produced — `Variable`, `Computation.derivations`, `Computation.ignored_fields`, `Computation.imputed_fields`, `Computation.defaulted_prose`, `Computation.considered_absent`, and every input field's `title`.
- Produces: the enforcement that keeps the ledger complete as calculators are added. Spec §8 numbers these invariants 1-8; they land as `test_15` through `test_22` here, following the existing §17.2 numbering in that file.

- [ ] **Step 1: Write the eight tests**, numbered 15-22 to sit after the existing §17.2 invariants and named in that file's style:

```python
def test_15_every_supplied_field_is_ledged(case: Case): ...
def test_16_ledger_and_computation_keys_name_real_input_fields(case: Case): ...
def test_17_ledger_units_are_registered_or_null(case: Case): ...
def test_18_state_and_value_presence_agree(case: Case): ...
def test_19_a_null_derivation_means_the_value_was_not_rescaled(case: Case): ...
def test_20_every_input_field_carries_a_title(case: Case): ...  # from Task 3, if not already there
def test_21_the_retired_disclosure_names_are_absent(case: Case): ...
def test_22_ignored_entries_and_predictor_ignored_warnings_agree(case: Case): ...
```

Invariant 21 asserts `{"imputed_input", "unit_interpreted", "model_capped_value"}` is disjoint from both `AssumptionKind.__args__` and `WARNING_CODES`, and that no emitted record uses them — the style of `test_10_no_sentinel_band_strings`.

- [ ] **Step 2: Run them**

Run: `pytest tests/test_contract_envelope.py -q -k "test_1 or test_2"`
Expected: PASS. If one fails, it found a real gap — fix the calculator, not the invariant.

- [ ] **Step 3: Add the samples spec §8 names** to `tests/contract/samples.py` for any branch the invariants cannot currently reach.

- [ ] **Step 4: Run the suite**

Run: `pytest tests/ -q`
Expected: PASS, with the test count up by roughly `8 × the number of samples`.

- [ ] **Step 5: Commit**

```bash
git add tests/
git commit -m "test: enforce the resolved-variable ledger across the contract suite"
```

---

### Task 11: Documentation and ADRs

**Files:**
- Create: `docs/adr/0006-resolved-variable-ledger.md`
- Modify: `docs/adr/0004-result-envelope-assembled-by-base-class.md`, `docs/adr/README.md`, `docs/superpowers/specs/2026-10-10-result-contract-standardization-design.md:404-421`, `README.md`, `docs/calculators.md`

**Interfaces:**
- Consumes: the shipped contract.
- Produces: nothing code depends on.

- [ ] **Step 1: Write ADR-0006** recording the four decisions a later reader will question: the ledger is required rather than opt-in; ignored values are ledger entries under an explicit state rather than excluded from the ledger; the three provenance assumption kinds and their three warning codes were retired rather than kept in both places; downstream centring, scaling and transforms are out of scope. Cite ADR-0002's Context section as the prior art and record that its reasoning, not its mechanism, survives. Record spec decision J: `audit` payloads are exempt from the no-duplication rule, so `RcriAudit.criteria_present` and `PahRisk3StrataAudit.variable_grades` stay as they are even though they partly restate inputs — reconciling them belongs to the deferred per-item-contribution feature, not this one.

- [ ] **Step 2: Amend ADR-0004's invariant** that every row of the 2026-10-10 §9.3 disclosure catalogue produces an `Assumption` or a `Warning` — the rule becomes "an `Assumption`, a `Warning`, or a ledger entry", and the three migrated rows point at ADR-0006.

- [ ] **Step 3: Re-point the 2026-10-10 spec's §9.3 catalogue rows** for `prevent_cvd_base10y` (`unit_interpreted`), `score2_hf` (`imputed_input`) and `hcm_risk_scd` (`model_capped_value`) at the ledger, without rewriting the surrounding text.

- [ ] **Step 4: Regenerate the README's response example from a real call** — run the CHA2DS2-VASc example through the server and paste the actual JSON, ledger included. Update the natural-language walkthrough so the agent's reply can quote the ledger, and keep the README's existing habit of naming what is *not* in the payload.

- [ ] **Step 5: Add a `docs/calculators.md` section on the ledger** — the five states, what `used_value` means, and PREVENT's conversion.

- [ ] **Step 6: Update `docs/adr/README.md`'s checklist** with the eight new invariants and the three retired disclosure names.

- [ ] **Step 7: Verify the README example is real**

Run: `python -c "from cardioriskmcp.core.registry import CalculatorRegistry; import json; print(json.dumps(CalculatorRegistry().calculate('cha2ds2_vasc', {'age': 67, 'sex': 'female', 'congestive_heart_failure': False, 'hypertension': True, 'diabetes': True, 'stroke_tia_thromboembolism': False, 'vascular_disease': False}).model_dump(), indent=2))"`
Expected: output byte-identical to the README block, `variables[]` included.

- [ ] **Step 8: Commit**

```bash
git add docs/ README.md
git commit -m "docs: record the resolved-variable ledger in ADR-0006 and the guides"
```

---

### Task 12: Final sweep

**Files:**
- Modify: whatever the sweep finds

- [ ] **Step 1: Confirm no live code names the retired disclosures**, in the style of `test_no_live_code_in_the_package_names_the_deleted_result_surface` at `tests/test_contract_envelope.py:429`:

Run: `grep -rn "imputed_input\|unit_interpreted\|model_capped_value" cardioriskmcp/`
Expected: no matches.

- [ ] **Step 2: Confirm every calculator emits a non-empty ledger**

Run: `pytest tests/test_contract_envelope.py -q -k test_15`
Expected: PASS for all 33 ids.

- [ ] **Step 3: Run the full suite and record the count**

Run: `pytest tests/ -q`
Expected: PASS. Update the README's `tests-NNNN-passing` badge and the sentence under "Run Tests" to the number `pytest` printed.

- [ ] **Step 4: Commit**

```bash
git add -A && git commit -m "chore: final sweep for the resolved-variable ledger"
```

---

## Appendix: Execution rulings 1–15

A ruling is a decision taken while executing a task that changes what that task's text
says. They are recorded here because ADR-0006's decisions 5–8 lean on the numbers, and
because the session ledger they were first written in
(`.superpowers/sdd/2026-10-13-resolved-variable-ledger/progress.md`) is git-ignored
scratch and is not part of the repo. Each entry is what was decided, why, and what it
costs if the decision is wrong. The spec
(`docs/superpowers/specs/2026-10-13-resolved-variable-ledger-design.md`) stays the
binding authority: where a ruling and the plan disagree, the spec decides, and where a
ruling amended the spec, the amended text is what ships (one exception, named under
Ruling 9: spec §6.3's `Derivation` block is pre-amendment and shows no `unit` field).

**Ruling 1 — `RiskResult.variables` moves from Task 1 to Task 2.** (Pre-flight scan)

- Decided: Task 1 declares `VariableState` and `Variable` only; Task 2 adds the required
  `RiskResult.variables` field along with the code that populates it.
- Why: every task boundary must leave the suite green, and a required envelope field with
  no producer cannot. Between the two tasks no `_assemble` passes `variables`, so all 33
  calculators raise `ValidationError`.
- Cost if wrong: none; Task 2's tests cover the field either way.

**Ruling 2 — `not_supplied` is reachable only through a declared candidate.** (Pre-flight scan)

- Decided: in `_build_variables`, a field the caller did not supply and which has no model
  default is omitted from the ledger unless the calculator names it in
  `Computation.considered_absent` (Task 9), and `state="not_supplied"` is reachable only
  through that path.
- Why: spec §6.2 says the default is no absent entries, and spec §7 relies on it for the
  token budget. Task 2 Step 4 as written echoed every unset optional field — the exact
  noise §6.2 forbids.
- Cost if wrong: PAH-3strata responses carry ~20 rows of noise; spec §6.2's no-absent-entries
  default becomes uninteresting.

**Ruling 3 — Task 10 drops `test_20`.** (Pre-flight scan)

- Decided: Task 10's invariants are `test_15`–`test_21`, seven tests, mapping to spec §8
  items 1, 2, 3, 4, 5, 7, 8. The title check that `test_20` would have been already lands
  in Task 3.
- Why: the same assertion in two tasks is duplication the review rubric treats as a defect.
- Cost if wrong: none. As shipped the seven are `test_15`–`test_19`, `test_21`, `test_22`
  (Task 10 added the ignored/warning agreement check at the end of the range).

**Ruling 4 — `_build_variables` keeps the `computation` parameter from Task 2.** (Pre-flight scan)

- Decided: the parameter stays even though Task 2 does not read it, and the docstring says so.
- Why: Tasks 4, 5, 7, 8 and 9 all read it; changing the signature five times is more churn
  than one unused argument.
- Cost if wrong: a reviewer flags it; the answer is this ruling.

**Ruling 5 — `derivation` is not null for `defaulted`, `imputed`, `not_supplied` or `ignored`.** (Pre-flight scan)

- Decided: Task 2 Step 4's "`derivation` is `None`" is wrong for those four states. A
  `defaulted` entry gets a derivation naming the model default it fell back to; a
  `not_supplied` entry (reachable only via `considered_absent`, Ruling 2) gets a
  derivation naming what the model did without it.
- Why: authority is spec §8.5 (`derivation` null ⇒ `state == "supplied"`). §4.2's own
  enumeration covers `defaulted`, `imputed` and `ignored` but not `not_supplied`, and
  §8.5 closes that gap. The implementer caught the plan contradicting the spec.
- Cost if wrong: contract invariant 19 (spec §8.5) fails on the first corpus-wide run.

**Ruling 6 — spec §8.1 was amended, not the code.** (Task 2 review)

- Decided: §8.1's invariant reads "every field in `model_fields_set` with a non-null raw
  value appears in `variables[]`". Task 10's `test_15` implements the amended wording.
- Why: the review found invariant 1 as written false for explicit-null fields — an
  explicit `null` for an optional field is a legitimate call shape and produces no row.
  The code's behaviour is the correct one, so the spec text was stale.
- Cost if wrong: `test_15` pins the amended wording, so a reader of the pre-amendment spec
  expects rows the shipped contract does not emit. Reopening it means deciding whether an
  explicit `null` is a supplied value — and if it is, every ledger gains rows for fields the
  caller deliberately blanked, and `score2_diabetes`'s tested call shape
  `{"diabetes": false, "age_diabetes_diagnosis": null}` becomes a contract error.

**Ruling 7 — Ruling 2's "the branch must exist" is a documented `continue`, not dead code.** (Task 2)

- Decided: the `not_supplied` path is satisfied by a documented `continue` plus a pinning
  test, not a literal unreachable `elif`.
- Why: a dead branch could not carry the non-null prose Ruling 5 demands.
- Cost if wrong: a literal `not_supplied` branch with no producer is dead code the review
  rubric calls a defect, and it would have to invent prose for a field with no value to name.
  Reopening it costs one unreachable `elif` and one dishonest sentence.

**Ruling 8 — a boolean whose name *is* the threshold keeps it in the title.** (Task 3)

- Decided: `reveal2.mrap_gt_20` is titled with its threshold. Spec §6.4 amended.
- Why: the "no unit, no thresholds" rule is written for quantity fields; a boolean can
  carry a `units` declaration nowhere, so the threshold is the name.
- Cost if wrong: `"Mean right atrial pressure"` labels a boolean as a measurement an agent
  should supply, and the unit lives in no field of the response. Reopening it means a
  corpus-wide unit ban on titles, which would fail these two lines and every boolean whose
  name encodes a cut-off.

**Ruling 9 — `Derivation` carries a per-call `unit` override.** (Task 4)

- Decided: `Derivation(unit: str | None = None, used_value: Any, used_unit: str | None = None, derivation: str | None = None)`; a present `unit` overrides the field's static
  `units` declaration. PREVENT declares no static `units` on `total_c`/`hdl_c` and supplies both
  scales per call: `mg/dl` → `unit="mg/dL"`, `used_value=round(v/38.67, 3)`,
  `used_unit="mmol/L"`, prose naming 38.67; `mmol/l` → `unit="mmol/L"`, value unchanged,
  `derivation=None`.
- Why: no static declaration can satisfy both rows, and the rejected options — label a
  mmol/L value as mg/dL and disclaim it in prose — are exactly spec §1's failure mode.
  Declaring no static `units` also keeps every PREVENT description byte-identical and
  avoids the §12 prose/metadata friction.
- Cost if wrong: `Derivation` has two optional fields, so a calculator can state a scale
  fact with no prose. `test_19` must allow `derivation is None` when
  `used_unit == unit`. This supersedes the Task 4 dispatch line "derivations must be `{}`
  for the mmol call".

**Ruling 10 — calculators may not emit `predictor_ignored`.** (Task 5)

- Decided: `_check_warning_ownership` rejects `predictor_ignored` from a calculator; the
  base emits it from the `Computation.ignored_fields` entry that produces the row.
- Why: the same argument as `no_published_risk_categories` — one source in the base, so
  the warning and the ledger cannot drift.
- Cost if wrong: a calculator that emits its own `predictor_ignored` warning is the drift
  this rule exists to prevent — two warnings naming one field, or a warning naming a field
  the ledger does not. Reopening it means the base can no longer promise the pairing that
  `test_22` asserts.

**Ruling 11 — `Computation.imputed_fields` is `dict[str, ImputedField]`.** (Task 7)

- Decided: `ImputedField(value: Any, derivation: str)`, mirroring `Derivation` and
  `IgnoredField`, replacing the plan's `dict[str, Any]`. No `used_unit` on the record:
  the supply scale of an imputed field is nothing, and `used_unit` is the field's declared
  `units` metadata, which the base reads.
- Why: the plan's shape cannot carry the prose the same task requires — SCORE2-HF's
  cohort-median provenance and its diabetes clinical-guidance sentence are
  calculator-authored facts, and the base has no channel for them. The alternatives were
  rejected: widening `defaulted_prose` renames it into a lie and needs two dicts to agree;
  a tuple is untyped, which ADR-0002 already rejected; base-generated prose drops the
  clinical guidance, the disclosure regression this task exists to prevent.
- Cost if wrong: a fifth small record type in `base.py`; Task 10's `test_16` must validate
  its keys like the other two.

**Ruling 12 — the "descriptions byte-identical" constraint yields to truthfulness.** (Task 7)

- Decided: `score2_hf.py:398,412` and the `Score2HfInput` docstring were rewritten where
  they said a missing value is "reported as an `imputed_input` assumption". The disclosure
  clause only; all clinical content kept word-for-word; the §12 prose/metadata checks
  re-run and the schema diff reported.
- Why: after Task 7 retired the kind, that sentence is a false statement published in the
  MCP input schema where agents act on it. The constraint exists to stop collateral edits
  of clinical prose, not to freeze a known-false contract statement for two more tasks.
- Cost if wrong: two description strings changed outside their planned task. Task 11 must
  not re-touch them.
- Amendment to Task 12 Step 1 (from this ruling): the retired-name grep becomes a
  tokenize-based live-code check in the style of
  `test_no_live_code_in_the_package_names_the_deleted_result_surface`, plus a separate
  assertion that no emitted record uses a retired name. A plain `grep -rn` over
  `cardioriskmcp/` is not the right instrument: docstrings legitimately discuss what was
  retired.

**Ruling 13 — `Computation.considered_absent` is `dict[str, str]`.** (Task 9)

- Decided: field → derivation prose, not the plan's `list[str]`. Mirrors
  `defaulted_prose`, with both `ResultContractError` checks (key not an input field; key
  the caller supplied). Carried to Task 10's key-validation invariant.
- Why: the same argument as Ruling 11 — names alone force base-authored boilerplate, and
  boilerplate in a clinician-facing audit column is the disclosure emptied out.
- Cost if wrong: prose the base invents for a value it knows nothing about — "not supplied"
  with no cohort, no median, no clinical caveat — which is the disclosure emptied out while
  looking complete. Reopening it means SCORE2-HF's diabetes guidance disappears from the
  response entirely.

**Ruling 14 — `pah_risk_4strata` has no partial-input design.** (Task 9)

- Decided: it stays on the empty `considered_absent` default, pinned by a negative test.
  The plan's "populate it in both PAH calculators" is superseded.
- Why: two required fields plus an exactly-one biomarker pair, so the only absent field on
  every valid call is the unused twin, which spec decision H forbids echoing.
- Cost if wrong: three `not_supplied` rows on every four-strata call, one of them an absent
  biomarker twin that reads as missing clinical data when the criterion was assessed through
  its partner. Reopening it means contradicting spec decision H, not just adding noise.

**Ruling 15 — absent-field candidacy is bounded near the 10 Table 16 variables.** (Task 9)

- Decided: candidacy ranges over the model's real variable set, not its 26 input fields.
  An ungraded row contributes its representation — the `*_grade` field where that is the
  only supply path, otherwise the row's primary measurement; a graded composite row
  contributes its absent sub-criteria; overrides and satisfied-alternative twins are never
  candidates.
- Why: spec §6.2 states exactly this bound. The implementer's first rule would emit
  ~18–20 rows on a 3-variable call: the noise §6.2 forbids and §7 counts against the budget.
- Cost if wrong: a 3-variable PAH call carries ~18-20 absent rows instead of ~7, tripling
  the response for a patient whose record contains three numbers. Reopening it means
  re-arguing spec §7's 3-4 KB budget for the largest calculator.
