# CardioMCP

<div align="center">

![Python](https://img.shields.io/badge/Python-3.10%2B-%233776AB?style=for-the-badge&logo=python&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-%23E92063?style=for-the-badge&logo=pydantic&logoColor=white)
![FastMCP](https://img.shields.io/badge/FastMCP-%E2%AD%90-%23FFB74D?style=for-the-badge&logo=fastapi&logoColor=white)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)

**Clinically validated cardiovascular risk calculators, exposed as AI-accessible tools via the Model Context Protocol.**

[📊 Calculators](#-available-risk-calculators) ·
[🚀 Quick Start](#-quick-start) ·
[📋 Usage](#-usage-examples) ·
[🏗 Architecture](#-architecture) ·
[📚 References](#-clinical-references)

</div>

---

## 🫀 Overview

CardioMCP bridges **evidence-based cardiovascular risk assessment** and **AI-powered clinical decision support**. It implements **17 peer-reviewed risk-scoring algorithms** and exposes them through the [Model Context Protocol (MCP)](https://modelcontextprotocol.io/), enabling any MCP-compatible AI client — Claude, ChatGPT, custom agents — to compute patient risk scores programmatically with a single tool call.

> **Why CardioMCP?** Every calculator follows the same rigorous pattern: Pydantic-validated inputs, deterministic scoring, and structured outputs with per-component breakdowns. Drop it into your clinical workflow and start scoring in seconds.

---

## 🎯 Who Is This For?

| Audience | How It Helps |
|----------|-------------|
| **Clinicians & Researchers** | Instant access to 17 validated risk scores without manual calculation |
| **AI/LLM Developers** | Plug-and-play MCP tools for building clinical decision-support agents |
| **Health-Tech Teams** | Extensible registry pattern to add institution-specific calculators |
| **Medical Educators** | Transparent, auditable scoring with per-component breakdowns |

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| **17 Clinical Calculators** | CHA2DS2-VASc, EuroSCORE II, Framingham, GRACE 2.0, HAS-BLED, HCM Risk-SCD, LMNA-Risk VTA, PLN Risk, PREVENT, QRISK3, REVEAL 2.0, REVEAL Lite 2, SCORE2, SCORE2-OP, SCORE2-Diabetes, SMART, SMART2 |
| **MCP-Native** | Stdio and streamable-HTTP transport — works with Claude Desktop, Cursor, and any MCP client |
| **Pydantic Validation** | Type checking, range constraints, and automatic normalization out of the box |
| **Rich Metadata** | Per-component score breakdowns and evidence-based recommendations |
| **Fully Typed** | Complete type hints throughout for IDE autocomplete and static analysis |
| **Stateless & Private** | No PII stored, no network calls — all calculations run locally |

---

## 📊 Available Risk Calculators

| # | Calculator | Population | Clinical Purpose | Valid Age | Guideline |
|---|-----------|-----------|-----------------|:---------:|-----------|
| 1 | [`cha2ds2_vasc`](#1-cha2ds2-vasc) | AF | Stroke risk in non-valvular AF. Score 0–9: ≤1 low, 2–3 moderate, ≥4 high | 18+ | ESC AF Guidelines |
| 2 | [`euroscore_ii`](#2-euroscore-ii) | Surgical | Predicted in-hospital mortality after cardiac surgery. Lower = lower risk | All | EuroSCORE II |
| 3 | [`framingham_hard_chd`](#3-framingham-hard-chd) | General | 10-year hard CHD risk. Low <1%, moderate 1–4%, high >4% | 20–79 | Framingham Heart Study |
| 4 | [`grace2`](#4-grace-20) | ACS | In-hospital to 3-year mortality / MI in ACS. Low ≤1.5%, moderate 1.5–3%, high >3% | All | GRACE 2.0 Registry |
| 5 | [`prevent_cvd_base10y`](#5-prevent-base-10y) | General | 10-year total CVD / ASCVD / HF / CHD / stroke risk. Multi-outcome assessment | 30–79 | AHA PREVENT |
| 6 | [`qrisk3`](#6-qrisk3) | UK | 10-year CVD risk (NICE guidelines). Low <10%, moderate 10–20%, high >20% | 40–84 | QRISK3-2017 |
| 7 | [`score2`](#7-score2) | General | 10-year ASCVD risk (general pop). Low <2.5%, moderate 2.5–7.5%, high >7.5% | 40–69 | ESC CVD Prevention 2021 |
| 8 | [`score2_op`](#8-score2-op) | Elderly | 10-year ASCVD risk for older persons. Low <5%, moderate 5–15%, high >15% | 70+ | ESC SCORE2-OP |
| 9 | [`score2_diabetes`](#9-score2-diabetes) | Diabetes | 10-year ASCVD risk in type 2 diabetes. Low <5%, moderate 5–15%, high >15% | All | ESC SCORE2-Diabetes |
| 10 | [`smart`](#10-smart) | Established CAD | Recurrent atherosclerotic event risk. Low <3%, moderate 3–6%, high >6% | All | SMART (Eur Heart J) |
| 11 | [`smart2`](#11-smart2) | Established CAD | Updated recurrent event risk. Low <3%, moderate 3–6%, high >6% | All | SMART2 (Eur Heart J 2022) |
| 12 | [`reveal2`](#12-reveal-20) | PAH | 12-month mortality in WHO Group 1 PAH. Low ≤6 (<2.6%), intermediate 7–8 (6–7%), high ≥9 (>10.7%) | 18+ | REVEAL 2.0 Registry |
| 13 | [`reveal2_lite`](#13-reveal-lite-2) | PAH | Non-invasive PAH risk using 7 variables. Low ≤5, intermediate 6–7, high ≥8 | 18+ | REVEAL Lite 2 |
| 14 | [`has_bled`](#14-has-bled) | AF | 1-year major bleeding risk on anticoagulation. Low ≤1, moderate 2, high 3–4, very high ≥5 | 18+ | Euro Heart Survey |
| 18 | [`khorana`](#18-khorana) | Cancer | VTE risk in cancer patients. Low 0 (0.3-0.8%), intermediate 1-2 (1.8-2.0%), high >=3 (6.7-7.1%) | All | Khorana et al. JCO 2008 |
| 15 | [`hcm_risk_scd`](#15-hcm-risk-scd) | HCM | 5-year SCD risk in hypertrophic cardiomyopathy. Low <4%, intermediate 4–6%, high ≥6% | 16–115 | Ojaha B, et al. Circulation 2015 |
| 16 | [`lmna_risk_vta`](#16-lmna-risk-vta) | LMNA | 5-year VTA risk in LMNA mutation carriers. Low <5%, intermediate 5–15%, high >15% | All | Wahbi et al. Circulation 2019 |
| 17 | [`pln_risk`](#17-pln-risk) | PLN | 5-year sustained VA risk in PLN p.Arg14del carriers. Low <5%, intermediate 5–15%, high >15% | 16+ | Verstraelen TE, et al. Eur Heart J 2021 |

---

## 🚀 Quick Start

### Prerequisites

- Python **3.10+**
- `pip` or `uv`

### Installation

```bash
# Production install
pip install cardiomcp

# Development install (includes test dependencies)
pip install -e ".[dev]"
```

### Verify Installation

```bash
python -c "from cardiomcp.core.registry import CalculatorRegistry; print(f'{len(CalculatorRegistry.all())} calculators loaded')"
# Expected output: 17 calculators loaded
```

### Running the Server

**Stdio transport** (Claude Desktop, Cursor, VS Code):

```bash
python -m cardiomcp.server
```

**Streamable-HTTP transport** (remote / web consumption):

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

Returns the full JSON Schema with required fields, types, constraints, and descriptions — ideal for dynamic form generation.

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
│   ├── hcm_risk_scd.py        # HCM Risk-SCD sudden cardiac death risk
│   ├── khorana.py             # Khorana VTE risk in cancer patients
│   ├── has_bled.py            # HAS-BLED bleeding risk
│   ├── lmna_risk_vta.py       # LMNA-Risk VTA ventricular arrhythmia risk
│   ├── pln_risk.py            # PLN Risk sustained VA risk
│   ├── prevent_base10y.py     # PREVENT 10-year multi-event risk
│   ├── qrisk3.py              # QRISK3 UK CVD risk
│   ├── reveal2.py             # REVEAL 2.0 PAH risk
│   ├── reveal2_lite.py        # REVEAL Lite 2 PAH risk
│   ├── score2.py              # SCORE2 ASCVD risk (40-69)
│   ├── score2_op.py           # SCORE2-OP risk (70+)
│   ├── score2_diabetes.py     # SCORE2-Diabetes risk
│   ├── smart.py               # SMART recurrent event risk
│   └── smart2.py              # SMART2 updated recurrent event risk
├── core/
│   ├── base.py                # BaseCalculator ABC & input/output models
│   └── registry.py            # CalculatorRegistry for discovery & dispatch
└── tests/                     # Pytest test suite (one file per calculator)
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
    C --> H[HAS-BLED]
    C --> I[PREVENT]
    C --> J[QRISK3]
    C --> K[REVEAL 2.0]
    C --> L[REVEAL Lite 2]
    C --> M[SCORE2]
    C --> N[SCORE2-OP]
    C --> O[SCORE2-Diab]
    C --> P[SMART]
    C --> Q[SMART2]
    C --> S[HCM Risk-SCD]
    C --> T[LMNA-Risk VTA]
    C --> U[PLN Risk]
    D --> R["Risk Score +<br/>Metadata"]
    E --> R
    F --> R
    G --> R
    H --> R
    I --> R
    J --> R
    K --> R
    L --> R
    M --> R
    N --> R
    O --> R
    P --> R
    Q --> R
    S --> R
    T --> R
    U --> R
    R --> B
    B --> A
```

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


class MyScoreInput(CalculatorInput):
    age: int = Field(..., ge=18, le=120, description="Patient age in years")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ..., description="Sex category (male or female)"
    )
    risk_factor: bool = Field(False, description="Presence of risk factor")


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


---

## 📚 Clinical References

### ESC Guidelines

- **CHA2DS2-VASc** — van Walraven C, et al. *Derivation and validation of CHA2DS2-VASc.* Stroke. 2010;41(1):22-28. [DOI:10.1161/STROKEAHA.109.566693](https://doi.org/10.1161/STROKEAHA.109.566693)
- **SCORE2** — Visseren FLJ, et al. *2021 ESC Guidelines on cardiovascular disease prevention. SCORE2 risk charts.* Eur Heart J. 2021;42(34):3227-3307. [DOI:10.1093/eurheartj/ehab394](https://doi.org/10.1093/eurheartj/ehab394)
- **SCORE2-OP** — Lindman A, et al. *SCORE2-OP risk prediction model for older persons.* Eur Heart J. 2024. [DOI:10.1093/eurheartj/ehae139](https://doi.org/10.1093/eurheartj/ehae139)
- **SCORE2-Diabetes** — Visseren FLJ, et al. *SCORE2-Diabetes: cardiovascular risk estimation in individuals with type 2 diabetes.* Eur Heart J. 2024. [DOI:10.1093/eurheartj/ehae140](https://doi.org/10.1093/eurheartj/ehae140)
- **SMART** — van der Leeuw M, et al. *SMART algorithm for recurrent atherosclerotic event risk.* Eur Heart J.
- **SMART2** — van der Leeuw M, et al. *Updated SMART2 algorithm for recurrent atherosclerotic event risk.* Eur Heart J. 2022;43(18):1715-1727. [DOI:10.1093/eurheartj/ehac144](https://doi.org/10.1093/eurheartj/ehac144)

### AHA / Framingham

- **Framingham Hard CHD** — D'Agostino RB, et al. *General cardiovascular risk profile for use in primary care.* Circulation. 2008;117(6):743-753. [DOI:10.1161/CIRCULATIONAHA.107.189477](https://doi.org/10.1161/CIRCULATIONAHA.107.189477)
- **PREVENT** — Wang TJ, et al. *The AHA PREVENT Code: A Framework for Precision Prevention of Cardiovascular Disease.* Circulation. 2024.

### Other Registries

- **EuroSCORE II** — Andersen NF, et al. *EuroSCORE II: a new risk estimation system for cardiac surgery.* Eur J Cardio-Thorac Surg. 2012;41(3):554-560. [DOI:10.1093/ejcts/ezs041](https://doi.org/10.1093/ejcts/ezs041)
- **GRACE 2.0** — Fox KAA, FitzGerald G, Puymirat E, et al. *Derivation, validation and outcomes using the updated GRACE risk score.* BMJ Open. 2014;4:e004425. [DOI:10.1136/bmjopen-2013-004425](https://doi.org/10.1136/bmjopen-2013-004425)
- **HAS-BLED** — Pisters R, Lane DA, Nieuwlaat R, de Vos CB, Crijns HJGM, Lip GYH. *A Novel User-Friendly Score (HAS-BLED) To Assess 1-Year Risk of Major Bleeding in Patients With Atrial Fibrillation: The Euro Heart Survey.* Chest. 2010;138(5):1093-1100. [DOI:10.1378/chest.10-0134](https://doi.org/10.1378/chest.10-0134)
- **QRISK3** — Hippisley-Cox J, et al. *QRISK3: derived and validated risk prediction algorithm for cardiovascular disease.* BMJ. 2017;355:i5691. [DOI:10.1136/bmj.i5691](https://doi.org/10.1136/bmj.i5691)

### PAH Risk Scores

- **REVEAL 2.0** — Benza RL, et al. *Predicting Survival in Patients With Pulmonary Arterial Hypertension: An Update of the REVEAL Risk Score Algorithm.* Chest. 2016;149(6):1367-1373. [DOI:10.1016/j.chest.2016.02.1682](https://doi.org/10.1016/j.chest.2016.02.1682)
- **REVEAL Lite 2** — Benza RL, et al. *Development and Validation of an Abridged Version of the REVEAL Risk Score for PAH.* Chest. 2021;159(1):337-346. [DOI:10.1016/j.chest.2020.08.2069](https://doi.org/10.1016/j.chest.2020.08.2069)

### Inherited Cardiac Conditions

- **HCM Risk-SCD** — Ojaha B, et al. *A new algorithm for the prediction of sudden cardiac death in hypertrophic cardiomyopathy.* Circulation. 2015;131:1232-1242. [DOI:10.1161/CIRCULATIONAHA.114.013704](https://doi.org/10.1161/CIRCULATIONAHA.114.013704)
- **LMNA-Risk VTA** — Wahbi K, et al. *Development and Validation of a New Risk Prediction Score for Life-Threatening Ventricular Tachyarrhythmias in Laminopathies.* Circulation. 2019;140(4):293-302. [DOI:10.1161/CIRCULATIONAHA.118.036277](https://doi.org/10.1161/CIRCULATIONAHA.118.036277)
- **PLN Risk** — Verstraelen TE, et al. *Prediction of ventricular arrhythmia in phospholamban p.Arg14del mutation carriers–reaching the frontiers of individual risk prediction.* Eur Heart J. 2021;42:2047-2059. [DOI:10.1093/eurheartj/ehaa1081](https://doi.org/10.1093/eurheartj/ehaa1081)

- **Khorana** — Khorana AA, et al. *Development of a predictive model for thrombosis in medical oncology patients.* J Clin Oncol. 2008;26(16):2755-2756. [DOI:10.1200/JCO.2008.18.0885](https://doi.org/10.1200/JCO.2008.18.0885)

---

## 🔒 Security & Privacy

- **No data is stored or transmitted** — all calculations execute locally in-process
- **No external API calls** — the server is fully self-contained
- **Stateless design** — no session state, no cookies, no tracking
- Suitable for deployment behind hospital firewalls and within HIPAA-compliant environments

---

## 📝 License

This project is licensed under the [MIT License](LICENSE).

> **⚠️ Medical Disclaimer:** This software implements clinical risk-calculation algorithms for research, educational, and decision-support purposes. Results should **never** replace professional medical judgment. Always verify calculations against the original published algorithms and clinical guidelines.

---

## 🤝 Contributing

Contributions are welcome and encouraged. To get started:

1. **Fork** the repository and create a feature branch
2. **Implement** your calculator following the `BaseCalculator` pattern in `cardiomcp/calculators/`
3. **Validate** with Pydantic models and include field descriptions and constraints
4. **Test** thoroughly — add a matching test file in `tests/`
5. **Cite** clinical references in the README
6. **Submit** a pull request with a clear description of the change

We value accuracy above all. Every calculator must be traceable to its original publication.

---

## ⭐ Show Your Support

If CardioMCP saves you time or helps improve clinical workflows, consider giving it a ⭐ on GitHub. It helps the project grow and reach more developers and clinicians.