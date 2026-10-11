# ADR-0002: Calculator-Local Result Subclasses for Per-Variable Breakdown

**Date**: 2026-10-04
**Status**: Amended by ADR-0004 (2026-10-11) — accepted in part; read that ADR before treating any constraint here as binding
**Related**: `docs/plans/pah-three-strata-risk.md` §4.8, ADR-0001 (Registry as deep module), ADR-0004 (the result envelope, which deletes `CalculatorResult` and its three base fields)

## Context

`CalculatorResult` in `core/base.py` carries only `score`, `score_type` and `risk_level`. That is enough for scores whose inputs are all mandatory and whose arithmetic is a flat sum.

The ESC/ERS three-strata PAH model (`pah_risk_3strata`) is different:

- It deliberately accepts an **incomplete variable set** (any 3 of 10 Table 16 variables), so the same score can come from different variable combinations.
- Four of its rows (CPET, echocardiography, cMRI, haemodynamics) are **composites** of 2–4 sub-criteria that can disagree; the guideline defers to "a clinician's best judgment".
- Its score is a **mean over the graded variables**, so `variables_used` and `total_points` are needed to interpret it.

Without the breakdown, a caller cannot tell whether a score of 2.0 came from three concordant key variables or from five marginal ones, and cannot see which sub-criterion drove a composite row.

## Decision

A calculator may subclass `CalculatorResult` and add fields, keeping the base fields unchanged. `pah_risk_3strata` introduces `PahRisk3StrataResult` with `total_points`, `variables_used`, `variable_grades`, `estimated_one_year_mortality_pct`, `intermediate_substratum` and `warnings`.

Constraints:

ADR-0004 keeps the mechanism — a calculator still owns its per-item breakdown, now as a
typed `audit` model — and deletes the three base fields constraint 1 protects. Its
"What survives from ADR-0002" table restates each constraint below in its current form;
that table, not this list, is what a reviewer should read.

1. **Additive only** — `score`, `score_type`, `risk_level` keep their names, types and meaning.
2. **No change to `core/`** — the base model, `BaseCalculator` and the Registry are untouched. `registry.calculate()` already returns `model_dump()`, so extra fields flow through the MCP `calculate` tool automatically.
3. **Contract tests stay on base fields** — `tests/test_server.py` asserts only `score` / `score_type`, so extra fields cannot become an implicit contract.
4. **Guidance goes in `warnings`, not in new control flow** — non-blocking notes (missing high-yield variables, disagreeing sub-criteria, guideline gaps) are strings, never exceptions.

## Alternatives rejected

- **Base result only** — loses the per-variable breakdown that makes a partial-input model auditable.
- **A generic `details: dict` field on `CalculatorResult`** — untyped, no schema in `get_calculator_schema`, and invites every calculator to invent its own keys.
- **Returning the breakdown only in `description` text** — unparseable, and the description is chosen at tool-selection time, not per result.

## Consequences

- **Locality**: the richer result type lives next to the calculator that needs it; nothing else in the repo changes.
- **Schema discoverability**: MCP clients see the extra fields in the `calculate` response and can rely on them per calculator id.
- **Divergence risk**: result shapes now vary per calculator. Mitigated by constraint 1 (base fields are stable) and by keeping extra field names snake_case and self-describing.
- **README must stay honest**: the documented response example now matches the real contract, and the richer example uses a calculator that actually produces it.
