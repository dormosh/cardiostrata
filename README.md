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

CardioMCP bridges **evidence-based cardiovascular risk assessment** and **AI-powered clinical decision support**. It implements **23 peer-reviewed risk-scoring algorithms** — including risk estimation tools endorsed or recommended by the European Society of Cardiology (ESC) guidelines — and exposes them through the [Model Context Protocol (MCP)](https://modelcontextprotocol.io/), enabling any MCP-compatible AI client — Claude, ChatGPT, custom agents — to compute patient risk scores programmatically with a single tool call.

> **Why CardioMCP?** Every calculator follows the same rigorous pattern: Pydantic-validated inputs, deterministic scoring, and structured outputs with per-component breakdowns. Drop it into your clinical workflow and start scoring in seconds.

---

## 🎯 Who Is This For?

| Audience | How It Helps |
|----------|-------------|
| **Clinicians & Researchers** | Instant access to 23 validated risk scores without manual calculation |
| **AI/LLM Developers** | Plug-and-play MCP tools for building clinical decision-support agents |
| **Health-Tech Teams** | Extensible registry pattern to add institution-specific calculators |
| **Medical Educators** | Transparent, auditable scoring with per-component breakdowns |

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| **23 Clinical Calculators** | SCORE2 family, CHA2DS2-VASc, EuroSCORE II, GRACE 2.0, HAS-BLED, PRECISE-DAPT, DAPT, PESI, Khorana, and more — including ESC-endorsed risk estimation tools |
| **ESC Guideline Alignment** | Core calculators mapped to ESC CVD Prevention, AF, ACS, PE, PAH, and Cardiomyopathy guidelines |
| **MCP-Native** | Stdio and streamable-HTTP transport — works with Claude Desktop, Cursor, and any MCP client |
| **Pydantic Validation** | Type checking, range constraints, and automatic normalization out of the box |
| **Rich Metadata** | Per-component score breakdowns and evidence-based recommendations |
| **Fully Typed** | Complete type hints throughout for IDE autocomplete and static analysis |
| **Stateless & Private** | No PII stored, no network calls — all calculations run locally |

---

## 📊 Available Risk Calculators

### CVD Prevention

| # | Calculator | Population | Clinical Purpose | Valid Age | Guideline |
|---|-----------|-----------|-----------------|:---------:|-----------|
| 1 | [`score2`](#score2) | General | 10-year ASCVD risk. Low <2.5%, moderate 2.5–7.5%, high >7.5% | 40–69 | ESC CVD Prevention 2021 |
| 2 | [`score2_op`](#score2-op) | Elderly | 10-year ASCVD risk for older persons. Low <5%, moderate 5–15%, high >15% | 70+ | ESC SCORE2-OP |
| 3 | [`score2_diabetes`](#score2-diabetes) | Diabetes | 10-year ASCVD risk in type 2 diabetes. Low <5%, moderate 5–15%, high >15% | All | ESC CVD Prevention Diabetes 2023 |
| 4 | [`smart`](#smart) | Established CAD | Recurrent atherosclerotic event risk. Low <3%, moderate 3–6%, high >6% | All | SMART (Eur Heart J) |
| 5 | [`smart2`](#smart2) | Established CAD | Updated recurrent event risk. Low <3%, moderate 3–6%, high >6% | All | SMART2 (Eur Heart J 2022) |
| 6 | [`prevent_cvd_base10y`](#prevent-base-10y) | General | 10-year total CVD / ASCVD / HF / CHD / stroke risk. Multi-outcome assessment | 30–79 | AHA PREVENT |
| 7 | [`framingham_hard_chd`](#framingham-hard-chd) | General | 10-year hard CHD risk. Low <1%, moderate 1–4%, high >4% | 20–79 | Framingham Heart Study |
| 8 | [`qrisk3`](#qrisk3) | UK | 10-year CVD risk (NICE guidelines). Low <10%, moderate 10–20%, high >20% | 40–84 | NICE QRISK3-2017 |

### Arrhythmia

| # | Calculator | Population | Clinical Purpose | Valid Age | Guideline |
|---|-----------|-----------|-----------------|:---------:|-----------|
| 9 | [`cha2ds2_vasc`](#cha2ds2-vasc) | AF | Stroke risk in non-valvular AF. Score 0–9: ≤1 low, 2–3 moderate, ≥4 high | 18+ | ESC AF Guidelines 2024 |
| 10 | [`has_bled`](#has-bled) | AF | 1-year major bleeding risk on anticoagulation. Low ≤1, moderate 2, high 3–4, very high ≥5 | 18+ | ESC AF Guidelines 2024 |

### Acute Cardiovascular Care

| # | Calculator | Population | Clinical Purpose | Valid Age | Guideline |
|---|-----------|-----------|-----------------|:---------:|-----------|
| 11 | [`grace2`](#grace-20) | ACS | In-hospital to 3-year mortality / MI in ACS. Low ≤1.5%, moderate 1.5–3%, high >3% | All | ESC NSTE-ACS Guidelines 2023 |
| 12 | [`dapt`](#dapt) | Post-PCI | Prolonged DAPT benefit after coronary stent. ≥2 favors >12 months DAPT | 18+ | ESC NSTE-ACS Guidelines 2023 |
| 13 | [`precise_dapt`](#precise-dapt) | Post-PCI | Out-of-hospital bleeding risk on DAPT. ≥25 = High Bleeding Risk | 20–90 | ESC NSTE-ACS Guidelines 2023 |
| 14 | [`euroscore_ii`](#euroscore-ii) | Surgical | Predicted in-hospital mortality after cardiac surgery. Lower = lower risk | All | ESC CTS Guidelines 2022 |
| 15 | [`pesi`](#pesi) | PE | Pulmonary embolism severity. 5 classes: Very Low to Very High Risk | 18+ | ESC PE Guidelines 2019/2024 |

### Pulmonary Hypertension

| # | Calculator | Population | Clinical Purpose | Valid Age | Guideline |
|---|-----------|-----------|-----------------|:---------:|-----------|
| 16 | [`reveal2`](#reveal-20) | PAH | 12-month mortality in WHO Group 1 PAH. Low ≤6 (<2.6%), intermediate 7–8 (6–7%), high ≥9 (>10.7%) | 18+ | ESC PAH Guidelines 2022 |
| 17 | [`reveal2_lite`](#reveal-lite-2) | PAH | Non-invasive PAH risk using 7 variables. Low ≤5, intermediate 6–7, high ≥8 | 18+ | ESC PAH Guidelines 2022 |

### Inherited Cardiomyopathies

| # | Calculator | Population | Clinical Purpose | Valid Age | Guideline |
|---|-----------|-----------|-----------------|:---------:|-----------|
| 18 | [`hcm_risk_scd`](#hcm-risk-scd) | HCM | 5-year SCD risk in hypertrophic cardiomyopathy. Low <4%, intermediate 4–6%, high ≥6% | 16–115 | ESC HCM Guidelines 2022 |
| 19 | [`lmna_risk_vta`](#lmna-risk-vta) | LMNA | 5-year VTA risk in LMNA mutation carriers. Low <5%, intermediate 5–15%, high >15% | All | ESC Cardiomyopathy Position Statement |
| 20 | [`pln_risk`](#pln-risk) | PLN | 5-year sustained VA risk in PLN p.Arg14del carriers. Low <5%, intermediate 5–15%, high >15% | 16+ | ESC Cardiomyopathy Position Statement |

### Exercise Testing

| # | Calculator | Population | Clinical Purpose | Valid Age | Guideline |
|---|-----------|-----------|-----------------|:---------:|-----------|
| 21 | [`duke_treadmill`](#duke-treadmill) | Exercise ECG | 10-year cardiac mortality from exercise ECG. Low, moderate, high risk categories | All | ESC Exercise Testing Guidelines |

### Cancer-Associated Thrombosis

| # | Calculator | Population | Clinical Purpose | Valid Age | Guideline |
|---|-----------|-----------|-----------------|:---------:|-----------|
| 22 | [`khorana`](#khorana) | Cancer | VTE risk in cancer patients. Low 0 (0.3-0.8%), intermediate 1-2 (1.8-2.0%), high ≥3 (6.7-7.1%) | All | ASCO VTE Prophylaxis Guidelines |
| 23 | [`spesi`](#spesi) | PE | Simplified PE severity. Score 0 = low risk, score >0 = high risk | 18+ | ESC PE Guidelines 2019/2024 |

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
python -c "from cardiomcp.core.registry import CalculatorRegistry; print(f'{len(CalculatorRegistry().list_calculators())} calculators loaded')"
# Expected output: 23 calculators loaded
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
├── server.py                     # FastMCP server entry point & tool handlers
├── core/
│   ├── base.py                   # BaseCalculator, CalculatorInput, CalculatorResult
│   └── registry.py               # Auto-discovery & registration
├── calculators/
│   ├── __init__.py               # Import all calculators for auto-registration
│   ├── cha2ds2_vasc.py           # CHA2DS2-VASc stroke risk
│   ├── dapt.py                   # DAPT prolonged therapy benefit
│   ├── duke_treadmill.py         # Duke Treadmill exercise mortality
│   ├── euroscore_ii.py           # EuroSCORE II surgical mortality
│   ├── framingham_hard_chd.py    # Framingham 10-year CHD risk
│   ├── grace2.py                 # GRACE 2.0 ACS outcomes
│   ├── hcm_risk_scd.py           # HCM Risk-SCD sudden cardiac death
│   ├── has_bled.py               # HAS-BLED bleeding risk
│   ├── khorana.py                # Khorana VTE risk in cancer
│   ├── lmna_risk_vta.py          # LMNA-Risk VTA arrhythmia risk
│   ├── pln_risk.py               # PLN Risk sustained VA risk
│   ├── precise_dapt.py           # PRECISE-DAPT bleeding risk
│   ├── prevent_base10y.py        # AHA PREVENT multi-outcome
│   ├── qrisk3.py                 # QRISK3 UK CVD risk
│   ├── reveal2.py                # REVEAL 2.0 PAH mortality
│   ├── reveal2_lite.py           # REVEAL Lite 2 non-invasive PAH
│   ├── score2.py                 # SCORE2 general population
│   ├── score2_op.py              # SCORE2-OP older persons
│   ├── score2_diabetes.py        # SCORE2-Diabetes
│   ├── smart.py                  # SMART recurrent CAD events
│   ├── smart2.py                 # SMART2 recurrent CAD events
│   ├── spesi.py                  # sPESI simplified PE risk
│   └── ...                       # (all calculators follow same pattern)
├── tests/
│   ├── test_cha2ds2_vasc.py      # One test file per calculator
│   ├── test_grace2.py
│   └── ...                       # (comprehensive scoring + validation tests)
└── ...
```

### Adding a New Calculator

1. Create `cardiomcp/calculators/<name>.py` with an `XxxInput(CalculatorInput)` Pydantic model and an `XxxCalculator(BaseCalculator[XxxInput])` class
2. Import it in `cardiomcp/calculators/__init__.py`
3. Create `tests/test_<name>.py` with validation and scoring tests
4. Document in README.md with clinical reference citation

---

## 📚 Clinical References

1. **SCORE2** — Conroy et al., Eur Heart J 2021;42:2469–2488 (ESC CVD Prevention 2021)
2. **SCORE2-OP** — Conroy et al., Eur Heart J 2021;42:2489–2499 (ESC SCORE2-OP)
3. **SCORE2-Diabetes** — ESC CVD Prevention in Diabetes 2023
4. **SMART** — Lovich et al., Eur Heart J 2007;28:2659–2666
5. **SMART2** — Eur Heart J 2022 (updated recurrent event risk model)
6. **CHA2DS2-VASc** — ESC Atrial Fibrillation Guidelines 2024
7. **HAS-BLED** — ESC Atrial Fibrillation Guidelines 2024
8. **GRACE 2.0** — ESC NSTE-ACS Guidelines 2023
9. **DAPT** — Bhatt et al., NEJM 2016;375:242–51 (ESC NSTE-ACS Guidelines 2023)
10. **PRECISE-DAPT** — Bonello et al., Lancet 2015;385:292–300 (ESC NSTE-ACS Guidelines 2023)
11. **EuroSCORE II** — Nashef et al., Eur J Cardiothorac Surg 2012;41:734–45 (ESC CTS Guidelines 2022)
12. **PESI** — ESC Pulmonary Embolism Guidelines 2019/2024
13. **REVEAL 2.0** — ESC Pulmonary Hypertension Guidelines 2022
14. **REVEAL Lite 2** — ESC Pulmonary Hypertension Guidelines 2022
15. **HCM Risk-SCD** — ESC Hypertrophic Cardiomyopathy Guidelines 2022
16. **LMNA-Risk VTA** — ESC Cardiomyopathy Position Statement
17. **PLN Risk** — ESC Cardiomyopathy Position Statement
18. **Duke Treadmill** — ESC Exercise Testing Guidelines
19. **Khorana** — ASCO Venous Thromboembolism Prophylaxis Guidelines
20. **QRISK3** — NICE QRISK3-2017
21. **Framingham Hard CHD** — Framingham Heart Study
22. **AHA PREVENT** — AHA PREVENT Algorithm
23. **sPESI** — ESC Pulmonary Embolism Guidelines 2019/2024 (simplified PE severity index)

---

## 📄 License

[MIT License](LICENSE)