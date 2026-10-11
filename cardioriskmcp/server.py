"""FastMCP server for cardiovascular risk calculators."""

from typing import Any, Dict

from fastmcp import FastMCP
from cardioriskmcp.core.registry import CalculatorRegistry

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
        Each calculator with its description and the measures it declares: key,
        label, unit and horizon per measure. There is no per-calculator unit; a
        calculator can report measures in more than one unit, and each measure
        carries its own.
    """
    return {
        "calculators": [
            {
                "id": d.id,
                "description": d.description,
                "measure_keys": list(d.measure_keys),
                "measures": [measure.model_dump() for measure in d.measures],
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
        with their labels, units and horizons.
    """
    desc = registry.describe_one(calculator_id)
    return {
        "calculator_id": calculator_id,
        "input": desc.input_schema,
        "output": {
            "schema": desc.output_schema,
            "measure_keys": list(desc.measure_keys),
            "measures": [measure.model_dump() for measure in desc.measures],
        },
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

    Returns:
    The result envelope: `calculator_id` echoed for batch joins, `headline` naming
    the measure to read first, `scores[]` with one self-describing measure per
    declared key, plus `guideline`, `audit`, `assumptions` and `warnings`.
    """
    return registry.calculate(calculator_id, parameters).model_dump()


def run_streamable_http(host: str = "0.0.0.0", port: int = 8000):
    """Run the FastMCP server via streamable-http transport.
    
    Args:
        host: Host to bind to.
        port: Port to listen on.
    """
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        show_banner=True
    )

if __name__ == "__main__":
    print("Starting CardioRiskMCP server...")
    run_streamable_http()