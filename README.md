# CardioMCP

Clinically validated cardiovascular risk calculators exposed as AI-accessible tools via the [Model Context Protocol](https://modelcontextprotocol.io/).

**18 of the 23 calculators are endorsed or recommended by European Society of Cardiology (ESC) guidelines.**

---

## Overview

CardioMCP bridges evidence-based cardiovascular risk assessment and AI-powered clinical decision support. It implements 23 peer-reviewed risk-scoring algorithms and exposes them through MCP, enabling any compatible AI client — Claude, Cursor, custom agents — to compute patient risk scores programmatically.

Every calculator follows the same rigorous pattern: Pydantic-validated inputs, deterministic scoring, and structured outputs with per-component breakdowns.

---

## Features

- **18 ESC-endorsed calculators** — SCORE2 family, CHA2DS2-VASc, EuroSCORE II, GRACE 2.0, HAS-BLED, PRECISE-DAPT, DAPT, PESI, REVEAL 2.0, and more
- **MCP-native** — stdio and streamable-HTTP transport; works with Claude Desktop, Cursor, and any MCP client
- **Pydantic validation** — type checking, range constraints, and automatic normalization
- **Rich metadata** — per-component score breakdowns and evidence-based recommendations
- **Fully typed** — complete type hints for IDE autocomplete and static analysis
- **Stateless and private** — no PII stored, no network calls; all calculations run locally

---

## Available Risk Calculators

### CVD Prevention

| Calculator | Population | Purpose | Age | Guideline |
|-----------|-----------|---------|:---:|-----------|
| [`score2`](#score2) | General | 10-year ASCVD risk | 40–69 | **ESC CVD Prevention 2021** |
| [`score2_op`](#score2-op) | Elderly | 10-year ASCVD risk | 70+ | **ESC SCORE2-OP** |
| [`score2_diabetes`](#score2-diabetes) | Diabetes | 10-year ASCVD risk | All | **ESC CVD Prevention Diabetes 2023** |
| `smart` | Established CAD | Recurrent event risk | All | SMART (Eur Heart J) |
| `smart2` | Established CAD | Updated recurrent event risk | All | SMART2 (Eur Heart J 2022) |
| `prevent_cvd_base10y` | General | 10-year multi-outcome CVD risk | 30–79 | AHA PREVENT |
| `framingham_hard_chd` | General | 10-year hard CHD risk | 20–79 | Framingham Heart Study |
| `qrisk3` | UK | 10-year CVD risk | 40–84 | NICE QRISK3 |

### Arrhythmia

| Calculator | Population | Purpose | Age | Guideline |
|-----------|-----------|---------|:---:|-----------|
| [`cha2ds2_vasc`](#cha2ds2-vasc) | AF | Stroke risk in non-valvular AF | 18+ | **ESC AF Guidelines 2024** |
| [`has_bled`](#has-bled) | AF | Bleeding risk on anticoagulation | 18+ | **ESC AF Guidelines 2024** |

### Acute Cardiovascular Care

| Calculator | Population | Purpose | Age | Guideline |
|-----------|-----------|---------|:---:|-----------|
| [`grace2`](#grace-20) | ACS | Mortality / MI risk in ACS | All | **ESC NSTE-ACS Guidelines 2023** |
| [`dapt`](#dapt) | Post-PCI | Prolonged DAPT benefit | 18+ | **ESC NSTE-ACS Guidelines 2023** |
| [`precise_dapt`](#precise-dapt) | Post-PCI | Bleeding risk on DAPT | 20–90 | **ESC NSTE-ACS Guidelines 2023** |
| [`euroscore_ii`](#euroscore-ii) | Surgical | Perioperative mortality prediction | All | **ESC CTS Guidelines 2022** |
| [`pesi`](#pesi) | PE | Pulmonary embolism severity | 18+ | **ESC PE Guidelines 2019/2024** |
| [`spesi`](#spesi) | PE | Simplified PE severity | 18+ | **ESC PE Guidelines 2019/2024** |

### Pulmonary Hypertension

| Calculator | Population | Purpose | Age | Guideline |
|-----------|-----------|---------|:---:|-----------|
| [`reveal2`](#reveal-20) | PAH | 12-month mortality (WHO Group 1) | 18+ | **ESC PAH Guidelines 2022** |
| [`reveal2_lite`](#reveal-lite-2) | PAH | Non-invasive PAH risk | 18+ | **ESC PAH Guidelines 2022** |

### Inherited Cardiomyopathies

| Calculator | Population | Purpose | Age | Guideline |
|-----------|-----------|---------|:---:|-----------|
| [`hcm_risk_scd`](#hcm-risk-scd) | HCM | 5-year SCD risk | 16–115 | **ESC HCM Guidelines 2022** |
| [`lmna_risk_vta`](#lmna-risk-vta) | LMNA | 5-year VTA risk | All | **ESC Cardiomyopathy Position Statement** |
| [`pln_risk`](#pln-risk) | PLN | 5-year sustained VA risk | 16+ | **ESC Cardiomyopathy Position Statement** |

### Exercise Testing

| Calculator | Population | Purpose | Age | Guideline |
|-----------|-----------|---------|:---:|-----------|
| [`duke_treadmill`](#duke-treadmill) | Exercise ECG | 10-year cardiac mortality | All | **ESC Exercise Testing Guidelines** |

### Cancer-Associated Thrombosis

| Calculator | Population | Purpose | Age | Guideline |
|-----------|-----------|---------|:---:|-----------|
| `khorana` | Cancer | VTE risk | All | ASCO VTE Prophylaxis Guidelines |

---

## Quick Start

### Prerequisites

- Python **3.10+**

### Installation

```bash
git clone https://github.com/yourusername/crisk.git
cd crisk
pip install -e ".[dev]"
```

### Running the Server

```bash
python -m cardiomcp.server
# MCP server on :8000 (streamable-HTTP) or stdio when attached to MCP client
```

### Running Tests

```bash
pytest tests/ -v
# ~670 tests
```

---

## MCP Client Configuration

### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "cardiomcp": {
      "command": "python",
      "args": ["/absolute/path/to/crisk/run.py"]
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
        "args": ["/absolute/path/to/crisk/run.py"]
      }
    }
  }
}
```

---

## Usage Examples

### List Available Calculators

```json
{
  "method": "tools/call",
  "params": { "name": "list_calculators", "arguments": {} }
}
```

Returns all registered calculators with `id`, `description`, and `score_unit`.

### CHA2DS2-VASc Stroke Risk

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
    "recommendation": "Anticoagulation recommended"
  }
}
```

### Get Calculator Input Schema

```json
{
  "method": "tools/call",
  "params": {
    "name": "get_calculator_schema",
    "arguments": { "calculator_id": "score2" }
  }
}
```

Returns the full JSON Schema with required fields, types, constraints, and descriptions — ideal for dynamic form generation.

---

## License

[MIT License](LICENSE)
