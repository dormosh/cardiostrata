# ADR-0002: Calculator-Local Result Subclasses for Per-Variable Breakdown

**Date**: 2026-10-04
**Status**: **Superseded by ADR-0004 (2026-10-11).** Nothing in the Decision below is implementable any more: `CalculatorResult` has been deleted, so there is no base result to subclass, and `PahRisk3StrataResult` was removed in `fb00087`. This file is kept for two things that still hold — the **Context** (why a partial-input model is unauditable without a per-item breakdown) and the **Alternatives rejected** (both are still rejected, and now structurally). Its constraints are historical; ADR-0004's "What survives from ADR-0002" table is the live statement of them, and `docs/adr/README.md` is the checklist a new calculator is actually held to.
**Related**: `docs/plans/pah-three-strata-risk.md` §4.8, ADR-0001 (Registry as deep module), ADR-0004 (**supersedes this ADR**; the result envelope, which deletes `CalculatorResult` and its three base fields)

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
typed `audit` model on `Computation` — and deletes the three base fields constraint 1
protects. The list below is reproduced **as written on 2026-10-04** and is **no longer
operative**; two of its factual premises are now false. Constraint 2 asserted that
`registry.calculate()` "already returns `model_dump()`" — it returns a `RiskResult`
(`core/registry.py:133`), and `server.py:109` is where the dump happens. Constraint 3
asserted that `tests/test_server.py` asserts only `score` / `score_type` — no test in
the repository any longer asserts those fields are **present**. Where the names survive
in live test code they are absence checks (`test_geneva.py:683`, `test_grace2.py:838`,
`test_rcri.py:180`, `test_score2_hf.py:1173`) or a local variable naming the expected
band (`test_pah_risk_4strata.py:412`). ADR-0004's "What survives from ADR-0002" table,
not this list, is what a reviewer should read.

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
