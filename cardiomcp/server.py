"""FastMCP server for cardiovascular risk calculators."""

import json
from typing import Any, Dict

from fastmcp import FastMCP
from cardiomcp.core.registry import CalculatorRegistry
from cardiomcp.calculators import *

# Create the MCP server instance
server = FastMCP("cardiomcp")

# Initialize the registry
# Importing .calculators above ensures all calculators are registered
registry = CalculatorRegistry()


@server.tool()
def list_calculators() -> str:
    """List all available cardiovascular risk calculators.

    Returns:
        JSON string with calculator names and descriptions.
    """
    calculators_info = []
    for calc in registry.list_calculators():
        calculators_info.append({
            "id": calc.name,
            "description": calc.description,
        })
    return json.dumps(calculators_info, indent=2)


@server.tool()
def get_calculator_schema(calculator_id: str) -> str:
    """Get the input schema for a specific calculator.

    Args:
        calculator_id: Name of the calculator (e.g., 'cha2ds2_vasc').

    Returns:
        JSON string with the input schema.
    """
    try:
        calc = registry.get_calculator(calculator_id)
        return json.dumps(calc.get_input_schema(), indent=2)
    except ValueError as e:
        return json.dumps({
            "error": str(e),
            "available_calculators": [calc.name for calc in registry.list_calculators()]
        }, indent=2)


@server.tool()
def calculate(calculator_id: str, parameters: Dict[str, Any]) -> str:
    """Execute a calculation for a specific calculator.

    Args:
        calculator_id: Name of the calculator (e.g., 'cha2ds2_vasc').
        parameters: Dictionary containing the input parameters for the calculator.

    Returns:
        JSON string with the calculation result.
    """
    try:
        calc = registry.get_calculator(calculator_id)
        result = calc.calculate(parameters)
        return json.dumps(result.model_dump(), indent=2)
    except Exception as e:
        return json.dumps({
            "error": str(e),
            "calculator_id": calculator_id
        }, indent=2)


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
    print("Starting CardioMCP server...")
    run_streamable_http()