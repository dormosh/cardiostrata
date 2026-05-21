# CardioMCP - Cardiovascular Risk Calculator MCP Server

A Python MCP (Model Context Protocol) server that exposes cardiovascular risk calculators as tools.

## Architecture

```
cardiomcp/
├── pyproject.toml
├── README.md
├── src/
│   └── cardiomcp/
│       ├── __init__.py
│       ├── base.py           # Abstract base class
│       ├── cha2ds2_vasc.py   # CHA2DS2-VASc calculator
│       ├── score2.py         # SCORE2 calculator
│       └── main.py           # FastMCP server entry point
└── tests/
    ├── test_cha2ds2_vasc.py
    └── test_score2.py
```

## Design

- **`BaseCalculator`** (abstract): Defines the interface for all calculators
  - `name`: Unique identifier
  - `description`: Human-readable description
  - `validate()`: Validates and normalizes input
  - `calculate()`: Computes the risk score
  - `get_input_schema()`: Returns JSON schema for MCP tool registration

- **Each calculator** (e.g., `Cha2ds2VascCalculator`):
  - Defines a Pydantic input model with field descriptions
  - Implements validation with Pydantic's type checking
  - Implements calculation logic
  - Normalizes string booleans ("yes"/"no"/"1"/"0") to proper booleans

## Installation

```bash
pip install -e ".[dev]"
```

## Running the MCP Server

### Direct (Stdio transport - for Claude Desktop, Cursor, etc.)

```bash
cd /home/noman/projects/cardiomcp
pip install -e ".[dev]"
python -m cardiomcp.main
```

The server uses **stdio transport** by default, which means it communicates via standard input/output. This is ideal for IDE integrations.

### SSE transport (for remote/web consumption)

```bash
cd /home/noman/projects/cardiomcp
pip install -e ".[dev]"
uvicorn src.cardiomcp.sse:app --host 0.0.0.0 --port 8000
```

### List available calculators

```bash
python -m cardiomcp.main  # then interact via stdio
```

Or use the `list_calculators` tool via any MCP client.

## Connecting as an MCP Client

### Claude Desktop Configuration

Add to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "cardiomcp": {
      "command": "python",
      "args": ["/home/noman/projects/cardiomcp/src/cardiomcp/main.py"]
    }
  }
}
```

### Cursor / VS Code Configuration

In your IDE's MCP settings:

```json
{
  "mcp": {
    "servers": {
      "cardiomcp": {
        "command": "python",
        "args": ["/home/noman/projects/cardiomcp/src/cardiomcp/main.py"]
      }
    }
  }
}
```

### cURL / HTTP (if using SSE transport)

```bash
# List calculators
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'

# Calculate CHA2DS2-VASc score
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc":"2.0",
    "id":2,
    "method":"tools/call",
    "params":{
      "name":"calculate_cha2ds2_vasc",
      "arguments":{
        "congestive_heart_failure": false,
        "hypertension": true,
        "age": 65,
        "diabetes": false,
        "stroke_tia_thrombo_embolism": false,
        "vascular_disease": false,
        "sex": "male"
      }
    }
  }'
```

## Available Tools

### `calculate_cha2ds2_vasc`

Calculates the CHA2DS2-VASc stroke risk score.

**Parameters:**
- `congestive_heart_failure` (bool): History of congestive heart failure
- `hypertension` (bool): History of hypertension
- `age` (int): Patient age (18-120)
- `diabetes` (bool): History of diabetes
- `stroke_tia_thrombo_embolism` (bool): History of stroke/TIA/TE
- `vascular_disease` (bool): History of vascular disease
- `sex` (str): "male" or "female"

**Returns:** JSON with score, risk level, and metadata.

### `list_calculators`

Lists all available calculators with their input schemas.

### `get_calculator_schema`

Gets the input JSON schema for a specific calculator.

## Running Tests

```bash
pytest tests/ -v
```

## Extending with New Calculators

1. Create a new file `src/cardiomcp/my_score.py`:

```python
from typing import Any, Dict
from pydantic import BaseModel, Field
from .base import BaseCalculator, CalculatorInput, CalculatorResult

class MyScoreInput(CalculatorInput):
    factor1: bool = Field(description="Description")
    factor2: int = Field(description="Description", ge=0)

class MyScoreCalculator(BaseCalculator):
    @property
    def name(self) -> str:
        return "my_score"

    @property
    def description(self) -> str:
        return "Description of my score"

    def validate(self, input_data: Dict[str, Any]) -> MyScoreInput:
        return MyScoreInput(**input_data)

    def calculate(self, input_data: Dict[str, Any]) -> CalculatorResult:
        validated = self.validate(input_data)
        return self._calculate_from_validated(validated)

    def _calculate_from_validated(self, validated_input: MyScoreInput) -> CalculatorResult:
        score = ...  # compute score
        return CalculatorResult(
            score=score,
            risk_level="low",
            metadata={"details": {...}},
        )
```

2. Register in `src/cardiomcp/main.py`:

```python
from .my_score import MyScoreCalculator

_calculators = {
    Cha2ds2VascCalculator().name: Cha2ds2VascCalculator(),
    MyScoreCalculator().name: MyScoreCalculator(),
}