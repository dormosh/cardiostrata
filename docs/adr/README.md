# ADR Index

Four decisions are load-bearing for the result contract, one for module shape, one for the Registry seam. Read them in the order below before touching a calculator; the checklist at the end is what the tests actually enforce.

## Status

| ADR | Decision | Status | Verified against code |
|---|---|---|---|
| [0001](0001-registry-deep-module.md) | Registry owns the whole calculator interaction surface; the server is a thin transport adapter | **Accepted**, amended 2026-10-12 | Yes — 4 public methods, one adapter (`server.py:13`) |
| [0002](0002-calculator-result-subclasses.md) | A calculator may subclass the result and add fields | **Superseded by 0004** — `CalculatorResult` is deleted, so there is nothing to subclass. Kept for its Context and its rejected alternatives | Yes — no `class CalculatorResult`; `PahRisk3StrataResult` removed in `fb00087` |
| [0003](0003-self-contained-calculator-modules.md) | Calculator modules are self-contained: no cross-calculator imports, no `_common` helpers, shared behaviour goes to `core/` | **Accepted** | Yes — AST walk finds zero cross-calculator or relative imports. **Convention only: no test enforces it** |
| [0004](0004-result-envelope-assembled-by-base-class.md) | One envelope, assembled only by `BaseCalculator.calculate`; bands and actions are declared data; clean break, no aliases | **Accepted**, amended 2026-10-12 | Yes — `RiskResult(` at one site (`core/base.py:249`), `Measure(` at one (`:407`), zero `calculate()` overrides |
| [0005](0005-closed-vocabularies.md) | Every vocabulary a calculator emits is closed and registered in `core/`; two are policed by the type system, two by the contract suite | **Accepted** | Yes — 4-unit, 2-direction, 7-assumption-kind Literals; 34 warning codes; 28 input units |

**Not ADRs, but binding:** the design spec `docs/superpowers/specs/2026-10-10-result-contract-standardization-design.md` (the contract's §-numbered rules, §16's node-id verification procedure, §17.2's 14 invariants), the plan `docs/superpowers/plans/2026-10-10-result-contract-standardization.md` (task history, including the open Task 31), and the audit `docs/audit/result-contract-2026-10.md` (the defect classes that motivated 0004).

## Open decisions, so you do not reopen them

- **Bucket-keyed actions are not expressible.** `MeasureSpec.actions` is one flat ladder; `score2`, `cha2ds2_vasc` and `geneva` band on `ByInput` ladders whose guideline action thresholds differ per age / sex / version bucket. All three ship `actions: null` and their verified thresholds live in `docs/calculators.md`. Do not "helpfully" attach an action to a bucketed measure — that is the exact failure the contract exists to prevent. Source nodes and per-bucket thresholds are already looked up in the plan's Task 31. (ADR-0004, known gap 2.)
- **The action ladder is escalation-only.** `select_actions` returns what a value has crossed, so a floor-band recommendation ("ICD generally not indicated") cannot be an `Action`. It belongs in the calculator's `description`. (ADR-0004, known gap 3.)
- **`[]` is not `null`.** `actions: []` means the measure has a ladder and the patient has crossed none of it; `actions: null` means no actions are declared for that measure at all. Both are meaningful and both appear.
- **Rounding precedes banding.** Ladder floors are stated on the measure's own precision grid. Band assignment moved for a fraction of inputs during migration; every ladder floor still matches its guideline table. (ADR-0004, known gap 4.)
- **Input field *names* are still inconsistent** — `ntprobnp` / `nt_probnp_ng_l` / `nt_probnp_level`, `sbp` / `systolic_bp`, four region enums. Deliberately out of scope (spec §12); a second breaking change, not entangled with the result contract. (ADR-0005.)

## Adding a calculator

Each step names the test that refuses it. Everything here is enforced by `python -m pytest tests/ -q` except the items marked *(convention)*.

**1. Sources, before any code.**
- Find the guideline nodes by the spec §16 procedure: search the episode for the score name, open the candidate node, confirm its title names the score or its risk categories, then record `definition`, `bands` and `recommendation` separately (repeat the node where they coincide). Node ids need the graph's own prefix — `tbl_…`, `chk_…`, `fig_…`, `sec_…`; a bare `ehaa612-T29` does not resolve.
- No node in the corpus defines the score → `episode: null` **and** `primary_publication` with a real PMID **and** a `no_esc_anchor` warning on every result. → `test_a_calculator_without_an_esc_anchor_says_so`, `test_guideline_names_at_least_one_source`
- For each band ladder, confirm the cut-offs appear in the `bands` node. Where they do not, the ladder has no source: flag it in `docs/calculators.md`, do not cite a node that does not print it. (`has_bled` is the worked example — the corpus calls 0–2 low, the ladder says 0–1, and the code says so.)
- Run the action pass: does any recommendation attach an action to a threshold? If not, `actions: null`.

**2. Module shape** (ADR-0003).
- `cardioriskmcp/calculators/<id>.py`, no leading `_` — the registry's discovery skips those (`core/registry.py:19`). *(convention)*
- Import `cardioriskmcp.core.*` and the standard library only. No other calculator module, no `_common` helper. *(convention — unenforced)*
- `name` must be unique: a duplicate raises at load, not at call (`core/registry.py:104`).

**3. Declarations** (ADR-0004).
- `guideline`, `measures: tuple[MeasureSpec, …]`, `headline` (a key or a selector), `measures_for(validated)` only if the emitted measures vary with input, `_compute(p) -> Computation`.
- `_compute` returns **raw** values; the base rounds each to the measure's declared `precision`. Invariant 5 only catches a value that differs from its own rounding at that precision, so pre-rounding *at* the declared precision passes silently — this one is a convention the review has to hold, and it matters because rounding early changes which band a value lands in (ADR-0004 known gap 4).
- Band state is one of `BandLadder` (`core/declaration.py:56`) / `ByInput` (`:155`) / `NoBandsPublished(reason)` (`:117`) / `NOT_APPLICABLE` (`:152`). Floors are inclusive lower bounds on the measure's own grid → `test_band_edges_are_inclusive_on_the_declared_grid`.
- A measure that cannot produce a number: `value: null` plus `null_reason`. The envelope validator refuses a null value with no interpretation.
- `NoBandsPublished` makes the **base** emit the standing `no_published_risk_categories` warning. Writing that warning yourself fails invariant 12, which asserts one warning per distinct reason naming exactly the keys that share it.
- `audit` is a typed per-calculator model, or `None`. It is for per-item breakdowns only — not for anything the measures already carry, and not for inputs the caller supplied. 25 of 33 are `null`, deliberately.

**4. Vocabularies** (ADR-0005).
- `unit`, `direction`, `horizon`, `Assumption.kind` — Literals; the model refuses anything else. `horizon` must be canonical: `12m` is rejected in favour of `1y`.
- `Warning.code` ∈ `WARNING_CODES`; a new code is one line plus a comment arguing it apart from its nearest neighbour. → invariant 11
- Input fields carrying a quantity declare `json_schema_extra={"units": …}` from `INPUT_UNITS`, spelled to the module's rules. → `test_contract_envelope.py:683,701,713,730`
- The field is `sex`, never `gender`. → `test_no_input_model_names_the_field_gender`

**5. Tests.**
- `tests/contract/samples.py` **must** gain an entry, or `test_harness_covers_every_registered_calculator` fails. Its rules: the first sample is an input your own golden tests already pin; a calculator able to produce a null measure contributes a second sample that triggers it; a `ByInput` ladder contributes one sample per bucket; one sample per disclosure branch (`result_clamped`, `saturation_risk`, an imputation).
- Your own `tests/test_<id>.py`, using `assert_value` / `assert_band` / `assert_no_band` / `assert_action` / `assert_warning` from `tests/helpers/envelope.py` — pin the band *and* the ladder that produced it.
- Discovery must match the call: `test_describe_and_calculate_agree_on_the_measure_keys` (`test_registry.py:612`).

**6. Docs** *(convention — no test checks these)*.
- `docs/calculators.md`: a row for the calculator, with the verified node ids and any unsourced ladder flagged.
- `README.md`: the Available Risk Calculators table.
- `missing.md`: the score's status.
- If the version changes, both strings move together: `pyproject.toml:3` and `cardioriskmcp/__init__.py:3`.

**Gate:** `python -m pytest tests/ -q` → all green, 0 collection errors, 0 skips. The contract suite parametrizes over the registry, so your calculator is covered by all 14 invariants the moment it registers.
