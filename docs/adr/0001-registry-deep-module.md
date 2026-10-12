# ADR-0001: Registry as Deep Module — Server as Thin Transport Adapter

**Date**: 2026-07-30
**Status**: Accepted; amended 2026-10-12 so the described surface matches the code after ADR-0004
**Related**: Architecture review — "Deepen the Registry module" candidate; ADR-0004 (which changed what `describe_one` returns and what `calculate` returns); ADR-0005 (the closed vocabularies `core/` now also owns)

## Context

The `CalculatorRegistry` was shallow — discovery, instantiation, lookup. The deletion test failed: deleting it just moved three operations to `server.py`. The server tools did list mapping, schema extraction, and error wrapping that the Registry didn't own.

## Decision

The Registry owns the full calculator interaction surface:

| Method | Purpose |
|--------|---------|
| `describe_all()` | Return structured descriptions of all calculators |
| `describe_one(calc_id)` | Return description + schema + metadata for one calculator |
| `calculate(calc_id, params)` | Execute calculation with contextual error wrapping |
| `has_calculator(calc_id)` | Existence check (unchanged) |

The server (`server.py`) is a thin transport adapter — each MCP tool delegates to one Registry method.

`CalculatorDescription` (the structured return type) lives in `core/base.py` alongside `CalculatorInput`, `CalculatorResult`, and `BaseCalculator`.

Tests follow the Registry seam: `test_registry.py` covers the full interface; `test_server.py` verifies delegation only.

### What each of those four lines means since ADR-0004

The decision stands — the Registry still owns the whole interaction surface, and the four methods are still its four public methods. Three of the descriptions above went stale when the result contract changed, and are restated here rather than rewritten in place:

| As decided 2026-07-30 | As the code reads 2026-10-12 |
|---|---|
| `describe_one` returns "description + schema + metadata" | It returns **two generated schemas** — `input_schema` from the calculator's input model and `output_schema`, the shared `RiskResult` schema — plus `measure_keys` and one `MeasureSummary` (`key`, `label`, `unit`, `horizon`) per declared measure. Nothing in a description is hand-written (`test_registry.py::test_every_description_is_generated_from_its_declarations`). |
| `calculate` returns a result the server serialises | It returns a **`RiskResult`** (`core/registry.py:133`), and `server.py:109` is the only place the *result* is serialised — `registry.calculate(...).model_dump()`. (The server also dumps `MeasureSummary` objects at `:42` and `:79`; those are discovery rows, not results.) The error wrapping is now branched on exception type: `ValidationError` is the caller's input, `ResultContractError` is a defect in the calculator module, and the two can no longer be conflated. |
| `CalculatorDescription` lives in `core/base.py` alongside `CalculatorInput`, **`CalculatorResult`**, `BaseCalculator` | `CalculatorResult` **no longer exists** — ADR-0004 deleted it and its three fields. `core/base.py` now holds `CalculatorDescription`, `MeasureSummary`, `CalculatorInput`, `Computation` and `BaseCalculator`. |
| `test_server.py` verifies delegation only | Still delegation-shaped, but it also pins the response shape a client reads: the four-value unit vocabulary, and that `list_calculators`' declared measures are the ones `calculate` then emits (`test_server.py:43,54`). |

`core/` is no longer two modules. ADR-0004 moved shared behaviour in, and ADR-0005 registered the closed vocabularies there: `base.py`, `registry.py`, `envelope.py`, `declaration.py`, `resolution.py`, `warning_codes.py`, `input_units.py` — 1,523 lines. The Registry is still the thin part of it (166 lines); the depth ADR-0001 asked for is now spread across the contract layer rather than concentrated in the Registry alone.

## Consequences

- **Locality**: registry concerns (discovery, description, calculation, error context) concentrate in one module
- **Leverage**: one interface (`describe_all`, `describe_one`, `calculate`) serves all callers
- **Server shrinks**: `server.py` becomes a thin adapter — deleting it doesn't lose complexity
- **Batch calculation deferred**: no second adapter exists yet; one adapter = hypothetical seam

## Not Done

- Batch calculation (`batch_calculate`) — deferred until a second caller (researcher pipeline) appears. **Still deferred 2026-10-12**: `CalculatorRegistry()` is instantiated in exactly one place outside tests (`server.py:13`), so the second adapter is still hypothetical and `batch_calculate` would be speculative generality.
- Filtering by category/score type — deferred until needed. **Still not implemented**: `describe_all()` takes no arguments.
- ~~Schema caching — deferred until measured as a concern.~~ **Done, by ADR-0004.** The output contract is one shared type, so its schema is a property of the contract and not of a calculator: `core/registry.py:45-46` caches `RiskResult.model_json_schema()` under `@lru_cache(maxsize=1)` and hands the same object to all 33 descriptions. Pydantic copies a `dict` field on validation, so no description can mutate it into the next.
