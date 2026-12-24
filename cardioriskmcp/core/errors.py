"""The failure a caller can branch on, instead of a message it has to parse.

Before this module the registry reported every failure as a bare `ValueError`, with
the distinction between "your input is wrong" and "this package is broken" carried
only in the wording (`core/registry.py` argues the branches by exception type). A
caller outside Python — an MCP client, a web form, an LLM tool loop — cannot see the
type, and a message can be reworded without breaking anything. So each failure now
has a class, a stable `code`, and machine-readable `details`.

The codes are part of the published contract, the same way the envelope fields are:

| code | whose fault | `details` |
|---|---|---|
| `unknown_calculator` | caller | `requested`, `known_count`, `known_sample` |
| `invalid_input` | caller | `requested`, `errors[]` with `field`, `type`, `message` |
| `calculator_defect` | this package | `requested`, `reason` |
| `internal_error` | this package | `requested`, `reason` |

`UnknownCalculatorError` and `InvalidInputError` derive from `ValueError` because
they *are* value errors, so code that only ever caught `ValueError` keeps working.
`CalculatorDefectError` derives from the envelope contract error it reports, so the
contract guards keep catching the class they expect.
"""
from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from cardioriskmcp.core.envelope import ResultContractError

# How many calculator ids a "not found" reply may list. The full set is a discovery
# tool's job (`list_calculators`), not an error message's.
KNOWN_ID_SAMPLE = 12


class CalculatorError(ValueError):
    """Base for every failure the registry reports, carrying a code and details."""

    code = "calculator_error"

    def __init__(self, message: str, calculator_id: str | None, details: dict[str, Any]):
        super().__init__(message)
        self.message = message
        self.calculator_id = calculator_id
        self.details = {"code": self.code, "calculator_id": calculator_id, **details}

    def as_payload(self) -> dict[str, Any]:
        """The wire shape: what an MCP client gets back instead of a traceback."""
        return {"ok": False, "error": self.details}


class UnknownCalculatorError(CalculatorError):
    code = "unknown_calculator"

    def __init__(self, requested: str, known: list[str]):
        super().__init__(
            f"Calculator '{requested}' not found. {len(known)} calculators are "
            "registered; call list_calculators for the full set.",
            requested,
            {
                "requested": requested,
                "known_count": len(known),
                "known_sample": sorted(known)[:KNOWN_ID_SAMPLE],
            },
        )


class InvalidInputError(CalculatorError):
    code = "invalid_input"

    def __init__(self, calculator_id: str, error: ValidationError):
        entries = [
            {
                "field": ".".join(str(part) for part in item["loc"]) or "(whole input)",
                "type": item["type"],
                "message": item["msg"],
            }
            for item in error.errors()
        ]
        super().__init__(
            f"Input validation error for calculator '{calculator_id}': "
            + "; ".join(f"{entry['field']}: {entry['message']}" for entry in entries),
            calculator_id,
            {"requested": calculator_id, "errors": entries},
        )


class InternalCalculatorError(CalculatorError):
    code = "internal_error"

    def __init__(self, calculator_id: str, reason: Exception):
        super().__init__(
            f"Unexpected error while calculating '{calculator_id}': {reason}",
            calculator_id,
            {"requested": calculator_id, "reason": str(reason)},
        )


class CalculatorDefectError(ResultContractError):
    """A calculator module broke the result contract: a bug here, not in the input.

    It derives from `ResultContractError` rather than `CalculatorError` because the
    contract guards catch that class and a defect must keep failing them. It carries
    the same `code`/`as_payload` shape so the server can report all four failures
    uniformly.
    """

    code = "calculator_defect"

    def __init__(self, calculator_id: str, reason: Exception):
        super().__init__(
            f"Result contract error for calculator '{calculator_id}' - this is a "
            f"defect in the calculator, not in the input: {reason}"
        )
        self.calculator_id = calculator_id

    def as_payload(self) -> dict[str, Any]:
        return {
            "ok": False,
            "error": {
                "code": self.code,
                "calculator_id": self.calculator_id,
                "reason": str(self),
            },
        }
