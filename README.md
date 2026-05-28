# CardioMCP

<div align="center">

![Python](https://img.shields.io/badge/Python-3.10%2B-%233776AB?style=for-the-badge&logo=python&logoColor=white)
[![PyPI version](https://img.shields.io/pypi/v/cardiomcp.svg?style=for-the-badge&colorB=2563EB)](https://pypi.org/project/cardiomcp/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)
![Tests](https://img.shields.io/badge/Tests-Passing-brightgreen?style=for-the-badge)

**A Python MCP (Model Context Protocol) server exposing clinically validated cardiovascular risk calculators as AI-accessible tools.**

[📊 Calculators](#-available-risk-calculators) ·
[🚀 Quick Start](#-quick-start) ·
[📋 Usage](#-usage-examples) ·
[🏗 Architecture](#-architecture) ·
[📚 References](#-clinical-references)

</div>

---

## 🫀 Overview

CardioMCP bridges **evidence-based cardiovascular risk assessment** and **AI-powered clinical decision support**. It implements 10 peer-reviewed risk scoring algorithms and exposes them through the [Model Context Protocol (MCP)](https://modelcontextprotocol.io/), enabling any MCP-compatible AI client to compute patient risk scores programmatically.

### Key Features

| Feature | Description |
|---------|-------------|
| **10 Clinical Calculators** | CHA2DS2-VASc, EuroSCORE II, Framingham, GRACE 2.0, PREVENT, QRISK3, SCORE2, SCORE2-OP, SCORE2-Diabetes, SMART2 |
| **MCP Protocol** | Native stdio and streamable-http transport support |
| **Input Validation** | Pydantic-powered type checking, range validation, and automatic normalization |
| **Extensible Design** | Registry pattern for adding new calculators in minutes |
| **Rich Metadata** | Per-component breakdowns and evidence-based recommendations |
| **Fully Typed** | Complete type hints throughout for IDE support |

---

## 📊 Available Risk Calculators

| # | Calculator | Clinical Purpose | Valid Age Range | Guideline / Source |
|---|-----------|-----------------|:---------------:|-------------------|
| 1 | [`cha2ds2_vasc`](#1-cha2ds2-vasc) | Stroke risk in non-valvular atrial fibrillation | 18+ | ESC AF Guidelines |
| 2 | [`euroscore_ii`](#2-euroscore-ii) | Predicted in-hospital mortality after cardiac surgery | All | EuroSCORE II |
| 3 | [`framingham_hard_chd`](#3-framingham-hard-chd) | 10-year hard coronary heart disease risk | 20–79 | Framingham Heart Study |
| 4 | [`grace2`](#4-grace-20) | In-hospital to 3-year mortality / MI risk in ACS | All | GRACE 2.0 Registry |
| 5 | [`prevent_cvd_base10y`](#5-prevent-base-10y) | 10-year total CVD / ASCVD / HF / CHD / stroke risk | 30–79 | AHA PREVENT Algorithm |
| 6 | [`qrisk3`](#6-qrisk3) | 10-year CVD risk (UK NICE guidelines) | 40–84 | QRISK3-2017 |
| 7 | [`score2`](#7-score2) | 10-year CV risk (general population) | 40–69 | ESC CVD Prevention 2021 |
| 8 | [`score2_op`](#8-score2-op) | 10-year CV risk for older persons | 70+ | ESC SCORE2-OP |
| 9 | [`score2_diabetes`](#9-score2-diabetes) | 10-year CV risk in type 2 diabetes | All | ESC SCORE2-Diabetes |
| 10 | [`smart2`](#10-smart2) | Recurrent atherosclerotic event risk | All | SMART2 (Eur Heart J 2022) |

---

## 🏗 Architecture

```
cardiomcp/
├── server.py                  # FastMCP server entry point & tool handlers
├── calculators/
│   ├── __init__.py            # Calculator auto-registration
│   ├── cha2ds2_vasc.py        # CHA2DS2-VASc stroke risk
│   ├── euroscore_ii.py        # EuroSCORE II surgical mortality
│   ├── framingham_hard_chd.py # Framingham 10-year CHD risk
│   ├── grace2.py              # GRACE 2.0 ACS outcomes
│   ├── prevent_base10y.py     # PREVENT 10-year multi-event risk
│   ├── qrisk3.py              # QRISK3 UK CVD risk
│   ├── score2.py              # SCORE2 coronary risk (40-69)
│   ├── score2_op.py           # SCORE2-OP risk (70+)
│   ├── score2_diabetes.py     # SCORE2-Diabetes risk
│   └── smart2.py              # SMART2 recurrent event risk
├── core/
│   ├── base.py                # BaseCalculator ABC & input/output models
│   └── registry.py            # CalculatorRegistry for discovery & dispatch
└── tests/                     # Pytest test suite
```

### How It Works

```mermaid
graph LR
    A["MCP Client<br/>Claude / Cursor / IDE"] -->|"JSON-RPC"| B["CardioMCP Server<br/>FastMCP"]
    B --> C[CalculatorRegistry]
    C --> D[CHA2DS2-VASc]
    C --> E[EuroSCORE II]
    C --> F[Framingham]
    C --> G[GRACE 2.0]
    C --> H[PREVENT]
    C --> I[QRISK3]
    C --> J[SCORE2]
    C --> K[SCORE2-OP]
    C --> L[SCORE2-Diab]
    C --> M[SMART2]
    D --> N["Risk Score +<br/>Metadata"]
    E --> N
    F --> N
    G --> N
    H --> N
    I --> N
    J --> N
    K --> N
    L --> N
    M --> N
    N --> B
    B --> A
```

---

## 🚀 Quick Start

### Prerequisites

- Python **3.10+**
- `pip` or `uv`

### Installation

```bash
# Install in development mode (includes dev dependencies)
pip install -e ".[dev]"
```

### Running the Server

**Stdio transport** (Claude Desktop, Cursor, VS Code):

```bash
python -m cardiomcp.server
```

**Streamable-HTTP transport** (remote/web consumption):

```bash
python -m cardiomcp.server
# Starts MCP HTTP endpoint on 0.0.0.0:8000
```

---

## 🔌 MCP Client Configuration

### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "cardiomcp": {
      "command": "python",
      "args": ["/absolute/path/to/cardiomcp/server.py"]
    }
  }
}
```

### Cursor / VS Code

In your IDE's MCP settings (`mcp.json`):

```json
{
  "mcp": {
    "servers": {
      "cardiomcp": {
        "command": "python",
        "args": ["/absolute/path/to/cardiomcp/server.py"]
      }
    }
  }
}
```

---

## 📋 Usage Examples

### 1. List Available Calculators

```json
{
  "method": "tools/call",
  "params": { "name": "list_calculators", "arguments": {} }
}
```

Returns all registered calculators with `id`, `description`, and `score_unit`.

### 2. CHA2DS2-VASc Stroke Risk

```json
{
  "method": "tools/call",
  "params": {
    "name": "calculate",
    "arguments": {
      "calculator_id": "cha2ds2_vasc",
      "parameters": {
        "age": 67,
        "sex": "female",
        "congestive_heart_failure": false,
        "hypertension": true,
        "diabetes": true,
        "stroke_tia_thromboembolism": false,
        "vascular_disease": false
      }
    }
  }
}
```

**Response:**

```json
{
  "score": 4.0,
  "risk_level": "high",
  "metadata": {
    "details": {
      "age": 2,
      "hypertension": 1,
      "diabetes": 1,
      "sex_category": 1
    },
    "age": 67,
    "sex": "female",
    "recommendation": "Anticoagulation recommended"
  }
}
```

### 3. QRISK3 10-Year CVD Risk

```json
{
  "method": "tools/call",
  "params": {
    "name": "calculate",
    "arguments": {
      "calculator_id": "qrisk3",
      "parameters": {
        "age": 55,
        "sex": "male",
        "bmi": 27.5,
        "cholesterol_hdl_ratio": 5.2,
        "systolic_bp": 138,
        "systolic_bp_std": 8.5,
        "townsend_score": -1.2,
        "smoking_status": "light_smoker",
        "ethnicity": "white",
        "atrial_fibrillation": false,
        "diabetes_status": "none",
        "family_history_cvd": true,
        "rheumatoid_arthritis": false,
        "chronic_kidney_disease": false,
        "severe_mental_illness": false,
        "migraine": false,
        "atypical_antipsychotic": false,
        "corticosteroids": false,
        "erectile_dysfunction": false,
        "systemic_lupus_erythematosus": false,
        "treated_hypertension": true
      }
    }
  }
}
```

### 4. Get Calculator Input Schema

```json
{
  "method": "tools/call",
  "params": {
    "name": "get_calculator_schema",
    "arguments": { "calculator_id": "score2" }
  }
}
```

Returns the full JSON schema with required fields, types, constraints, and descriptions.

---

## 🧪 Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=cardiomcp --cov-report=term-missing
```

---

## ➕ Adding a New Calculator

The registry pattern makes adding calculators straightforward:

### Step 1: Create Calculator Module

Create `cardiomcp/calculators/my_score.py`:

```python
from typing import Any, Dict, Literal, Annotated
from pydantic import Field, BeforeValidator

from cardiomcp.core.base import (
    BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
)
from cardiomcp.core.registry import register_calculator


class MyScoreInput(CalculatorInput):
    age: int = Field(..., ge=18, le=120, description="Patient age in years")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ..., description="Sex category (male or female)"
    )
    risk_factor: bool = Field(False, description="Presence of risk factor")


@register_calculator("my_score")
class MyScoreCalculator(BaseCalculator[MyScoreInput]):

    @property
    def name(self) -> str:
        return "my_score"

    @property
    def description(self) -> str:
        return "My custom cardiovascular risk score."

    def get_input_model(self) -> type[MyScoreInput]:
        return MyScoreInput

    def _calculate_from_validated(
        self, validated_input: MyScoreInput
    ) -> CalculatorResult:
        score = 0.0
        if validated_input.age >= 65:
            score += 1
        if validated_input.risk_factor:
            score += 2

        risk_level = "high" if score >= 2 else ("moderate" if score == 1 else "low")

        return CalculatorResult(
            score=score,
            risk_level=risk_level,
            metadata={
                "age": validated_input.age,
                "sex": validated_input.sex,
                "risk_factor": validated_input.risk_factor,
            },
        )
```

### Step 2: Register the Calculator

Import in `cardiomcp/calculators/__init__.py`:

```python
from .my_score import MyScoreCalculator  # noqa: F401
```

The `@register_calculator` decorator handles automatic registration -- no additional server configuration needed.

---

## 📚 Clinical References

### CHA2DS2-VASc
- van Walraven C, et al. *Derivation and validation of CHA2DS2-VASc.* Stroke. 2010;41(1):22-28.

### EuroSCORE II
- Nashef SA, et al. *European system for cardiac operative risk evaluation (EuroSCORE).* Eur J Cardiothorac Surg. 2003;24(1):531.
- Andersen NF, et al. *EuroSCORE II: a new risk estimation system for cardiac surgery.* Eur J Cardio-Thorac Surg. 2012;41(3):554-560.

### Framingham Hard CHD
- D'Agostino RB, et al. *General cardiovascular risk profile for use in primary care.* Circulation. 2008;117(6):743-753.

### GRACE 2.0
- Fox KAA, FitzGerald G, Puymirat E, et al. *Should patients with acute coronary disease be stratified for management according to their risk? Derivation, external validation and outcomes using the updated GRACE risk score.* BMJ Open. 2014;4:e004425. doi:10.1136/bmjopen-2013-004425
- Online calculator: https://www.outcomes-umassmed.org/grace/acs_risk2/

### PREVENT (10-Year Base)
- Wang TJ, et al. *The AHA PREVENT Code: A Framework for Precision Prevention of Cardiovascular Disease.* Circulation. 2024.

### QRISK3
- Hippisley-Cox J, et al. *QRISK3: derived and validated risk prediction algorithm for cardiovascular disease.* BMJ. 2017;355:i5691.

### SCORE2
- Visseren FLJ, et al. *2021 ESC Guidelines on cardiovascular disease prevention. SCORE2 risk charts.* Eur Heart J. 2021;42(34):3227-3307.

### SCORE2-OP
- Lindman A, et al. *SCORE2-OP risk prediction model for older persons.* Eur Heart J. 2024.

### SCORE2-Diabetes
- Visseren FLJ, et al. *SCORE2-Diabetes: cardiovascular risk estimation in individuals with type 2 diabetes.* Eur Heart J. 2024.

### SMART2
- van der Leeuw M, et al. *Updated SMART2 algorithm for recurrent atherosclerotic event risk.* Eur Heart J. 2022;43(18):1715-1727.

---

## 📝 License

This project is licensed under the [MIT License](LICENSE).

> **⚠️ Medical Disclaimer:** This software implements clinical risk calculation algorithms for research, educational, and decision-support purposes. Results should **never** replace professional medical judgment. Always verify calculations against the original published algorithms and clinical guidelines.

## 🤝 Contributing

Contributions are welcome. Please ensure:

1. New calculators follow the `BaseCalculator` pattern
2. Pydantic models include comprehensive field descriptions and validation
3. Tests are included in `tests/`
4. Clinical references are cited in the README