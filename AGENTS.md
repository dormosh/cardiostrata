# AGENTS.md — CardioRiskMCP

## Quick Start

```bash
pip install -e ".[dev]"       # editable + test deps
pytest tests/ -v              # all tests (~670 tests)
python -m cardioriskmcp.server    # MCP server (streamable-HTTP on :8000, or stdio when attached to MCP client)
```

## Architecture

Flat, layered structure:
- **`cardioriskmcp/core/base.py`** — `BaseCalculator[I]` ABC (generic, input-typed), `CalculatorInput`, `CalculatorResult` (frozen), `ScoreType` literal ("points" | "percentage"), `normalize_sex` helper
- **`cardioriskmcp/core/registry.py`** — `CalculatorRegistry` auto-discovers all calculator modules via `pkgutil.iter_modules` + `issubclass(cls, BaseCalculator)` + `not inspect.isabstract`. No `@register_calculator` decorator exists or is needed.
- **`cardioriskmcp/calculators/`** — one file per calculator, flat (no nested packages). Each file contains an `XxxInput(CalculatorInput)` model and an `XxxCalculator(BaseCalculator[XxxInput])` class.
- **`cardioriskmcp/server.py`** — 3 FastMCP tools: `list_calculators`, `get_calculator_schema`, `calculate`. Entry point via `python -m cardioriskmcp.server`.
- **`tests/`** — one test file per calculator. `test_registry.py` holds an `EXPECTED_CALCULATOR_IDS` set that must stay in sync when calculators are added/removed.

## Adding a New Calculator (exact steps)

1. Create `cardioriskmcp/calculators/<name>.py` with `XxxInput(CalculatorInput)` model and `XxxCalculator(BaseCalculator[XxxInput])` class — see `cha2ds2_vasc.py` for the canonical pattern
2. Define coefficients as module-level `Dict[str, float]` or `Dict[str, Dict[str, float]]` constants — never inline
3. Add import in `cardioriskmcp/calculators/__init__.py`
4. Create `tests/test_<name>.py` — test both Pydantic validation and score calculation accuracy
5. Append calculator id to `EXPECTED_CALCULATOR_IDS` in `tests/test_registry.py`
6. Document in `README.md` with clinical reference

## Naming Conventions

- Calculator `name` property: snake_case (e.g., `cha2ds2_vasc`, `score2_op`)
- Input model: `XxxInput` (PascalCase)
- Calculator class: `XxxCalculator` (ends with `Calculator`)
- Files: snake_case matching the calculator name
- Test files: `test_<calculator_name>.py`

## Pydantic Patterns (these differ from defaults)

- `BeforeValidator` for all field normalization (NOT `@field_validator(mode='before')`) — e.g., `normalize_sex` converts "m"/"M"/"male" → "male"
- `Annotated[Literal[...], BeforeValidator(...)]` for categorical fields with constrained values
- `str, Enum` + `BeforeValidator` when coefficient sets use `set[Enum]` — preferred over `Literal` in that case (see Khorana's `CancerType`)
- `Field(..., ge=X, le=Y, description="...")` for constrained numeric fields
- `...` (required) for all boolean risk factors — no defaults
- `Optional[float] = None` with `@model_validator(mode="after")` for mutual exclusivity constraints (e.g., BNP vs NT-proBNP in REVEAL)
- `CalculatorResult` is **frozen** — never mutate after creation
