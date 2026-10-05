# ADR-0003: Calculator Modules Are Self-Contained

**Date**: 2026-10-05
**Status**: Accepted
**Related**: ADR-0001 (Registry as deep module), ADR-0002 (calculator-local result subclasses), `docs/plans/pah-four-strata-risk.md` §4.7

## Context

The two PAH risk calculators (`pah_risk_3strata`, `pah_risk_4strata`) grade the same three measurable variables — 6-minute walk distance, BNP, NT-proBNP — against **different** cut-off sets taken from adjacent tables of the same guideline (2022 ESC/ERS Table 16 and Table 18). A code review of the four-strata implementation flagged the resulting duplication, and the plan had recommended extracting a shared module, `calculators/_pah_common.py`, holding a table-driven grader plus both sets of threshold tables.

That extraction was built, shipped into the working tree, and then reversed.

## Decision

Each calculator module is **self-contained**: its cut-offs, graders, band tables, enums, constants and numeric helpers live in the module that uses them. No calculator module imports another calculator module, and there is no shared helper module under `calculators/`.

Duplication of a *shape* across calculators (an `if x > A … if x < B …` grader, a `_mean_lt` helper, a mutual-exclusivity validator) is accepted. Duplication of a *value* is not — and in practice there is none to duplicate, because the two PAH tables' cut-offs differ (Table 16 grades 6MWD 165–440 m as one intermediate band, Table 18 splits it at 320 m and adds a fourth band).

Constraints:

1. **No cross-calculator imports.** An individual `calculators/<name>.py` module may import from `cardioriskmcp.core.*` and the standard library only (the package `__init__.py` re-exports the calculators, which is not coupling between them).
2. **No `_common` / `_shared` modules under `calculators/`.** The registry's discovery skips modules starting with `_`, so such a module would be invisible to it and would still couple calculators.
3. **Shared behaviour belongs in `core/`, not in a calculator helper.** If two calculators genuinely need the same thing (input normalisation, result shape, error wrapping), it goes into `core/base.py` — which is why `normalize_sex` and `CalculatorInput` live there.
4. **Duplication must stay auditable.** Each module cites its own guideline table node id (`tbl_ehac237-T16`, `tbl_ehac237-T18`) so a reviewer can check one calculator against its source without opening another.

## Alternatives rejected

- **`calculators/_pah_common.py` with both threshold tables and a `grade_by_bands` grader** — the plan's recommendation. Rejected: it couples two calculators whose tables only *look* alike. Editing the shared grader to satisfy Table 18's half-open biomarker gaps changes code that Table 16 depends on, and the shared module then changes for two unrelated reasons. The duplication it removes is nine short functions; the coupling it adds is permanent.
- **A generic threshold-table type in `core/`** — rejected: `core/` is the registry contract, not a place for one clinical domain's tables (ADR-0001 keeps `core/` thin).

## Consequences

- **Auditability**: reading `pah_risk_4strata.py` end to end is enough to verify it against Table 18; nothing is defined elsewhere.
- **Locality of guideline edits**: a 2027 guideline update changing Table 18 touches one file, with no risk to the Table 16 calculator.
- **Duplication is real and accepted**: `_mean_lt`, `_round_half_up_2dp`, band/grade helpers and the BNP/NT-proBNP exclusivity validator now appear in more than one calculator. Tests for duplicated code are duplicated too, which is the point — each calculator's boundary tests pin its own table.
- **Reviewers must not "fix" this**: the Duplicated Code smell on calculator modules is expected. Raise it only where the same *value* or the same *rule* is duplicated, or where the duplication has already drifted.
