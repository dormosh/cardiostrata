<p align="center">
  <img src="docs/logo-gauge.svg" width="420" alt="Risk Assessment Gauge">
</p>
<h1 align="center">CardioRiskMCP</h1>

<p align="center">
  <a href="https://www.python.org/downloads/" alt="Python 3.10+"><img src="https://img.shields.io/badge/python-3.10%2B-blue"></a>
  <a href="LICENSE" alt="MIT License"><img src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="#"><img src="https://img.shields.io/badge/tests-1738-passing"></a>
</p>

<p align="center">
  Clinically validated cardiovascular risk calculators exposed as AI-accessible tools via the <a href="https://modelcontextprotocol.io/">Model Context Protocol</a>.
</p>

<p align="center">
  <strong>33 calculators — 16 with formal ESC recommendation (Class I / IIa).</strong>
</p>

---

## The Problem

Cardiovascular risk assessment is broken for AI-assisted workflows:

1. **LLMs can't compute clinical scores reliably** — standalone GPT-4 achieves only **40.9% accuracy** on clinical risk prediction because LLMs approximate arithmetic rather than compute it deterministically (AgentMD, *Nature Communications* 2025).
2. **Validated calculators are fragmented** — 2,000+ peer-reviewed scores are scattered across websites, journals, and EHRs with no unified programmatic interface.
3. **Manual data entry breaks clinical flow** — existing tools require clinicians to leave patient notes and type structured values, introducing transcription errors. LLMs can extract variables from unstructured text, but can't be trusted to compute the result.

## The Solution

CardioRiskMCP splits the work: the **LLM extracts** variables from natural language; **CardioRiskMCP computes** the exact score from published algorithms. This tool-augmented pattern raises accuracy from **40.9% to 87.7%** (AgentMD, *Nature Communications* 2025).

33 cardiovascular risk calculators — **16 with formal ESC recommendation (Class I / IIa)** — implemented as Pydantic-validated, deterministic MCP tools. No hallucination. No approximation.

## Overview

### Three MCP Tools

| Tool | Purpose |
|------|---------|
| `list_calculators` | Discover all available scores with descriptions and units |
| `get_calculator_schema` | Retrieve JSON Schema for dynamic form generation |
| `calculate` | Execute deterministic computation with structured results |

### Who It's For

- **Researchers** — batch-score cohorts from EHR records, embed deterministic calculations in reproducible pipelines
- **Clinicians** — paste unstructured notes, get instant guideline-backed scores (works in Claude Desktop, Cursor, any MCP client)
- **Developers** — build clinical AI agents with validated, version-controlled risk scoring

---

## Quick Start

```bash
git clone https://github.com/nomandormosh/cardioriskmcp.git
cd cardioriskmcp
pip install -e ".[dev]"
```

### Run the Server

```bash
python -m cardioriskmcp.server
# Streamable-HTTP on :8000
```

### Run Tests

```bash
pytest tests/ -v  # 1738 tests
```

---

## MCP Client Configuration

### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "cardioriskmcp": {
      "command": "python",
      "args": ["/absolute/path/to/cardioriskmcp/run.py"]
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
      "cardioriskmcp": {
        "command": "python",
        "args": ["/absolute/path/to/cardioriskmcp/run.py"]
      }
    }
  }
}
```

---

## Usage

### Natural Language

```
You: Calculate CHA2DS2-VASc for a 67-year-old female with hypertension and diabetes, no heart failure, stroke, or vascular disease.

AI: CHA2DS2-VASc score: 4.0 (high risk)
    - Age 65-74: 1 point
    - Hypertension: 1 point
    - Diabetes: 1 point
    - Female sex: 1 point
    Recommendation: Anticoagulation recommended
```

### API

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
  "score_type": "points",
  "risk_level": "high"
}
```

Calculators that accept an incomplete variable set return the grading detail as well. Example — `pah_risk_3strata` (2022 ESC/ERS three-strata PAH model):

```json
{
  "calculator_id": "pah_risk_3strata",
  "parameters": {
    "who_functional_class": 3,
    "six_minute_walk_distance_m": 380,
    "bnp_ng_l": 600,
    "rap_mmhg": 10,
    "cardiac_index_l_min_m2": 2.2,
    "cmri_rvef_pct": 45
  }
}
```

**Response:**

```json
{
  "score": 2.0,
  "score_type": "points",
  "risk_level": "intermediate",
  "total_points": 10,
  "variables_used": 5,
  "variable_grades": {
    "who_functional_class": 2,
    "six_minute_walk_distance": 2,
    "biomarkers": 2,
    "cmri": 2,
    "haemodynamics": 2
  },
  "estimated_one_year_mortality_pct": "5-20",
  "intermediate_substratum": "intermediate_high",
  "warnings": []
}
```

---

## Available Risk Calculators

| Calculator | Category | Purpose | ESC Guideline | Recommendation |
|-----------|----------|---------|--------------|---------------|
| `score2` | CVD Prevention | 10-year ASCVD risk (40–69) | ESC CVD Prevention 2021; HTN 2024; CKD 2026 | Class I, Level B |
| `score2_op` | CVD Prevention | 10-year ASCVD risk (≥70) | ESC CVD Prevention 2021; HTN 2024; CKD 2026 | Class I, Level B |
| `score2_diabetes` | CVD Prevention | 10-year ASCVD risk in T2DM | ESC Diabetes 2023; CKD 2026 | Class I, Level B |
| `score2_hf` | CVD Prevention | 10-year & 30-year incident heart failure risk (40–84) | ESC HF 2026 §4.1.2; ESC/ERA CKD 2026 Table 4 | Referenced (no class assigned) |
| `smart` | CVD Prevention (Secondary) | Residual 10-year CVD risk in stable ASCVD | ESC CVD Prevention 2021 | Referenced |
| `smart2` | CVD Prevention (Secondary) | Recurrent event risk in established CAD | ESC CKD 2026 | Class I, Level B |
| `smart2_hf` | CVD Prevention (Secondary) | Incident heart failure risk in established ASCVD | ESC HF 2026 §4.1.2; ESC/ERA CKD 2026 Table 4 | Referenced (no class assigned) |
| `life_hf` | Heart Failure (Established) | Any-year & lifetime risk of HF hospitalization or death, and of all-cause death, in HFrEF (≤40%) | ESC HF 2026 §4.3 | Referenced (no class assigned) |
| `life_preserved` | Heart Failure (Established) | Any-year & lifetime risk of HF hospitalization or CV death in HFpEF (≥40) | ESC HF 2026 §4.3; ESC/ERA CKD 2026 Table 4 | Referenced (no class assigned) |
| `prevent_cvd_base10y` | CVD Prevention | 10-year multi-outcome CVD risk | AHA/ACC | — |
| `framingham_hard_chd` | CVD Prevention | 10-year hard CHD risk | — | — |
| `qrisk3` | CVD Prevention | 10-year CVD risk (UK) | NICE | — |
| `cha2ds2_va` | Arrhythmia | Stroke risk in AF (sex-neutral) | ESC AF 2024 | Class I, Level C |
| `cha2ds2_vasc` | Arrhythmia | Stroke risk in AF (with sex) | ESC AF 2020 | Class I, Level A |
| `has_bled` | Arrhythmia | Bleeding risk in AF on OAC | ESC AF 2020/2024 | Class I (2020) / III (2024) |
| `grace2` | Acute Cardiovascular Care | ACS risk stratification | ESC ACS 2023 | Class I, Level A |
| `dapt` | Acute Cardiovascular Care | DAPT benefit vs risk post-ACS | ESC DAPT focused update 2017 / ACS 2023 | Class IIb, Level A (2017); referenced (2023) |
| `precise_dapt` | Acute Cardiovascular Care | Bleeding risk on DAPT post-PCI | ESC DAPT focused update 2017 / ACS 2023 | Class IIb, Level A (2017); referenced (2023) |
| `euroscore_ii` | Acute Cardiovascular Care | Perioperative mortality (cardiac surgery) | ESC VHD 2021 / 2025 | Class I, Level B (low-risk SAVR) |
| `rcri` | Perioperative Risk | 30-day MI / cardiac arrest / death after non-cardiac surgery | ESC Non-cardiac Surgery 2022 (Table 6) | Class I, Level B (pre-operative risk assessment) |
| `pesi` | Acute Cardiovascular Care | Risk stratification in acute PE | ESC PE 2019 | Class IIa, Level B |
| `spesi` | Acute Cardiovascular Care | Simplified PE risk stratification | ESC PE 2019 | Class IIa, Level B |
| `geneva` | Acute Cardiovascular Care | Pre-test probability of PE in suspected PE (original + simplified) | ESC PE 2019 (Table 5) | Class I, Level A (clinical probability) |
| `pah_risk_3strata` | Pulmonary Hypertension | Baseline 1-year mortality risk, ESC/ERS three-strata model | ESC/ERS PAH 2022 (Table 16) | Recommended at diagnosis (no class assigned) |
| `pah_risk_4strata` | Pulmonary Hypertension | Follow-up risk, ESC/ERS four-strata model (COMPERA 2.0) | ESC/ERS PAH 2022 (Table 18) | Recommended at follow-up (no class assigned) |
| `reveal2` | Pulmonary Hypertension | Comprehensive PAH risk stratification | ESC/ERS PAH 2022 | Referenced |
| `reveal2_lite` | Pulmonary Hypertension | Non-invasive PAH risk | ESC/ERS PAH 2022 | Referenced |
| `hcm_risk_scd` | Inherited Cardiomyopathies | SCD risk in HCM (≥16) | ESC Cardiomyopathies 2023 | Referenced |
| `lmna_risk_vta` | Inherited Cardiomyopathies | VTA risk in LMNA carriers | ESC Cardiomyopathies 2023 | Class IIa, Level C |
| `pln_risk` | Inherited Cardiomyopathies | Sustained VA risk in PLN p.Arg14del | ESC Cardiomyopathies 2023 | Class IIa, Level C |
| `lqts_diagnostic_score` | Inherited Arrhythmias | Diagnostic probability of long QT syndrome (not a risk score) | ESC VA/SCD 2022 (Table 10) | Diagnostic criterion (no class assigned) |
| `duke_treadmill` | Exercise Testing | High adverse-event risk from exercise ECG | ESC CCS 2024 | Class I, Level B |
| `khorana` | Cancer-Associated Thrombosis | VTE risk in cancer on chemotherapy | ASCO/ISTH; ESC Cardio-Oncology 2022 (mentioned) | — |

For detailed guideline references and clinical notes per calculator, see [docs/calculators.md](docs/calculators.md).

---

## Privacy & Security

- **Local execution** — all calculations run on your machine
- **No PII storage** — CardioRiskMCP is stateless
- **No network calls** — zero outbound requests
- **No API keys** — zero credentials to manage

---

## Medical Disclaimer

CardioRiskMCP is for informational and research purposes only. It is **not** intended for direct clinical decision-making without review by a qualified healthcare professional. Scores should always be interpreted in the full clinical context.

---

## License

[MIT License](LICENSE)
