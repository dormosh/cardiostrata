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
        JSON string with calculator names and descriptions.
    """
    return {
        "calculators": [
            {
                "id": d.id,
                "description": d.description,
                "score_unit": str(d.score_unit),
            }
            for d in registry.describe_all()
        ]
    }


@server.tool()
def get_calculator_schema(calculator_id: str) -> dict[str, Any]:
    """
    Retrieve the required input parameters for a cardiovascular calculator.

    Use this tool before calling `calculate` if:
    - Required fields are unknown
    - Parameter names or valid ranges are unclear
    - Units or accepted categorical values are needed

    Args:
        calculator_id: Name of the calculator (e.g., 'cha2ds2_vasc').

    Examples:
    - "What inputs does cha2ds2_vasc require?"
    - "Show schema for ascvd calculator"

    Returns:
    JSON schema describing required and optional parameters.
    """
    desc = registry.describe_one(calculator_id)
    return {
        "calculator_id": calculator_id,
        "schema": desc.schema,
        "meta": {
            "score_unit": str(desc.score_unit),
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
    Structured calculation result including score interpretation when available.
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