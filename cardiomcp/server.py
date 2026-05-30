"""FastMCP server for cardiovascular risk calculators."""

import json
from typing import Any, Dict

from pydantic import ValidationError

from fastmcp import FastMCP
from cardiomcp.core.base import BaseCalculator, CalculatorResult
from cardiomcp.core.registry import CalculatorRegistry

# Explicit imports to register all calculators via the @register_calculator decorator.
# These imports must be kept to ensure calculators are discovered at startup.
from cardiomcp.calculators.cha2ds2_vasc import Cha2ds2VascCalculator  # noqa: F401
from cardiomcp.calculators.euroscore_ii import EuroscoreIICalculator  # noqa: F401
from cardiomcp.calculators.framingham_hard_chd import FraminghamHardCHDCalculator  # noqa: F401
from cardiomcp.calculators.prevent_base10y import PreventBase10yCalculator  # noqa: F401
from cardiomcp.calculators.qrisk3 import QRISK3Calculator  # noqa: F401
from cardiomcp.calculators.score2 import SCORE2Calculator  # noqa: F401
from cardiomcp.calculators.score2_op import SCORE2OPCalculator  # noqa: F401
from cardiomcp.calculators.score2_diabetes import SCORE2DiabetesCalculator  # noqa: F401
from cardiomcp.calculators.smart2 import Smart2Calculator  # noqa: F401
from cardiomcp.calculators.grace2 import Grace2Calculator  # noqa: F401
from cardiomcp.calculators.has_bled import HasBledCalculator  # noqa: F401

# Create the MCP server instance
server = FastMCP("cardiomcp")

# Initialize the registry
# Importing .calculators above ensures all calculators are registered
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
                "id": calc.name,
                "description": calc.description,
                "score_unit": str(calc.score_unit),
            }
            for calc in registry.list_calculators()
        ]
    }


@server.tool()
def get_calculator_schema(calculator_id: str) -> dict:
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
    try:
        calc = registry.get_calculator(calculator_id)
        schema = calc.get_input_schema()
        
        return {
            "calculator_id": calculator_id,
            "schema": schema,
            "meta": {
                "score_unit": str(calc.score_unit),
            }
            }
    except ValueError as e:
        raise ValueError(f"Calculator '{calculator_id}' not found. Available calculators: {[calc.name for calc in registry.list_calculators()]}") from e
    except Exception as e:
        raise ValueError(f"Internal server error while retrieving schema for calculator '{calculator_id}': {e}") from e


@server.tool()
def calculate(calculator_id: str, parameters: Dict[str, Any]) -> CalculatorResult:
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

    try:
        calc = registry.get_calculator(calculator_id)
    except ValueError as e:
        raise ValueError(f"Calculator '{calculator_id}' not found. Available calculators: {[calc.name for calc in registry.list_calculators()]}") from e

    try:
        result = calc.calculate(parameters)
        return result
    except ValidationError as e:
        raise ValueError(f"Input validation error for calculator '{calculator_id}': {e}") from e
    except Exception as e:
        raise ValueError(f"Unexpected error for calculator '{calculator_id}': {e}") from e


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