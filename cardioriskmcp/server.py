"""FastMCP server for cardiovascular risk calculators."""

from typing import Any, Dict

from fastmcp import FastMCP
from cardioriskmcp.core.errors import CalculatorDefectError, CalculatorError
from cardioriskmcp.core.registry import CalculatorRegistry
from cardioriskmcp.core.usage_terms import terms_for

# Create the MCP server instance
server = FastMCP("cardioriskmcp")

# Initialize the registry
# CalculatorRegistry auto-discovers calculator modules at startup.
registry = CalculatorRegistry()


@server.tool()
def list_calculators() -> dict[str, Any]:
    """
    List all available cardiovascular risk calculators.

    Use this tool when:
    - The user asks which calculators are available
    - You need to discover supported clinical scoring systems
    - You are unsure which calculator should be used

    Examples:
    - "What cardiac risk scores are available?"
    - "List supported cardiovascular calculators"

    Returns:
        Each calculator with its description, the measures it declares (key, label,
        unit and horizon per measure — there is no per-calculator unit), and
        `usage_terms`: who holds rights to the instrument, what a primary source said
        on the access date, and whether the ESC guideline terms also apply. The MIT
        licence covers this package's code; it cannot cover the instruments. A caller
        choosing a calculator for anything beyond personal or academic use reads this
        field first. `THIRD_PARTY_NOTICES.md` is the long form.
    """
    return {
        "calculators": [
            {
                "id": d.id,
                "description": d.description,
                "measure_keys": list(d.measure_keys),
                "measures": [measure.model_dump() for measure in d.measures],
                "usage_terms": terms_for(d.id, registry.declares_guideline(d.id)),
            }
            for d in registry.describe_all()
        ]
    }


@server.tool()
def get_calculator_schema(calculator_id: str) -> dict[str, Any]:
    """
    Retrieve the input and output contract for a cardiovascular calculator.

    Use this tool before calling `calculate` if:
    - Required fields are unknown
    - Parameter names or valid ranges are unclear
    - Units or accepted categorical values are needed
    - You need to know which measures the result will contain

    Args:
        calculator_id: Name of the calculator (e.g., 'cha2ds2_vasc').

    Examples:
    - "What inputs does cha2ds2_vasc require?"
    - "Show schema for ascvd calculator"

    Returns:
        `input`: JSON schema describing required and optional parameters.
        `output`: the `RiskResult` envelope schema plus the declared measure keys
        with their labels, units and horizons. `usage_terms`: the rights position of
        this instrument, as recorded in `core/usage_terms.py`.
    """
    try:
        desc = registry.describe_one(calculator_id)
    except CalculatorError as e:
        return e.as_payload()
    return {
        "calculator_id": calculator_id,
        "input": desc.input_schema,
        "output": {
            "schema": desc.output_schema,
            "measure_keys": list(desc.measure_keys),
            "measures": [measure.model_dump() for measure in desc.measures],
        },
        "usage_terms": terms_for(calculator_id, registry.declares_guideline(calculator_id)),
    }


@server.tool()
def calculate(calculator_id: str, parameters: Dict[str, Any]) -> dict[str, Any]:
    """
    Execute a cardiovascular risk calculation.

    Use this tool after retrieving the calculator schema.

    Important:
    - Parameter names must exactly match the schema
    - Units should follow schema definitions
    - Missing required fields will cause validation errors

    Examples:
    - Calculate CHA2DS2-VASc stroke risk
    - Compute ASCVD cardiovascular risk score

    Args:
        calculator_id: Name of the calculator (e.g., 'cha2ds2_vasc').
        parameters: Dictionary containing the input parameters for the calculator.
            Keys must be exactly the names in `get_calculator_schema`; an unknown
            key is an error, never something quietly dropped.

    Returns:
    On success, the result envelope: `calculator_id` echoed for batch joins,
    `provenance` naming the contract version, this release, and the guideline
    snapshot the citations resolved against, `headline` naming the measure to read
    first, `scores[]` with one self-describing measure per declared key, plus
    `guideline`, `variables`, `audit`, `assumptions` and `warnings`.

    On failure, `{"ok": false, "error": {"code": ..., "calculator_id": ..., ...}}`
    with `code` one of `unknown_calculator`, `invalid_input`, `calculator_defect`,
    `internal_error` — the first two name the caller's problem and carry the offending
    fields, the last two name ours. An error is a payload rather than an exception so a
    client can branch on it without scraping message text (`core/errors.py`).
    """
    try:
        return registry.calculate(calculator_id, parameters).model_dump()
    except CalculatorDefectError as e:
        return e.as_payload()
    except CalculatorError as e:
        return e.as_payload()


def run_streamable_http(host: str = "127.0.0.1", port: int = 8000):
    """Run the FastMCP server via streamable-http transport.

    Args:
        host: Host to bind to. Loopback by default: the README's privacy claim is
            that nothing leaves the machine, and `0.0.0.0` with no authentication
            contradicts it. Pass an address deliberately to expose it, and put a proxy
            with TLS and authentication in front (README, Privacy & security).
        port: Port to listen on.
    """
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        show_banner=True
    )

def main(argv: list[str] | None = None) -> int:
    """Console entry point: `cardioriskmcp [--stdio | --host H --port P]`.

    Streamable-HTTP on loopback is the default because that is what the client
    configurations in the README use. `--stdio` is the zero-network option: an MCP
    client spawns the process and talks over its pipes, so nothing is listening at
    all. Binding a routable address is a deliberate flag, not a default, and the
    server does no authentication of its own — see the README's Privacy & security
    section.
    """
    import argparse

    parser = argparse.ArgumentParser(prog="cardioriskmcp")
    parser.add_argument("--stdio", action="store_true", help="serve over stdio (no socket)")
    parser.add_argument("--host", default="127.0.0.1", help="address to bind (default loopback)")
    parser.add_argument("--port", type=int, default=8000)
    arguments = parser.parse_args(argv)
    if arguments.stdio:
        server.run(transport="stdio")
        return 0
    print(f"CardioRiskMCP: streamable-http on http://{arguments.host}:{arguments.port}/mcp")
    run_streamable_http(host=arguments.host, port=arguments.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())