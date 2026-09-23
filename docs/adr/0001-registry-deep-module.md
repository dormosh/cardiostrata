# ADR-0001: Registry as Deep Module — Server as Thin Transport Adapter

**Date**: 2026-07-30
**Status**: Accepted
**Related**: Architecture review — "Deepen the Registry module" candidate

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

## Consequences

- **Locality**: registry concerns (discovery, description, calculation, error context) concentrate in one module
- **Leverage**: one interface (`describe_all`, `describe_one`, `calculate`) serves all callers
- **Server shrinks**: `server.py` becomes a thin adapter — deleting it doesn't lose complexity
- **Batch calculation deferred**: no second adapter exists yet; one adapter = hypothetical seam

## Not Done

- Batch calculation (`batch_calculate`) — deferred until a second caller (researcher pipeline) appears
- Filtering by category/score type — deferred until needed
- Schema caching — deferred until measured as a concern
