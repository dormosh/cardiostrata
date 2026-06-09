<p align="center">
  <img src="docs/logo-gauge.svg" width="420" alt="Risk Assessment Gauge">
</p>
<h1 align="center">CardioRiskMCP</h1>

<p align="center">
  <a href="https://www.python.org/downloads/" alt="Python 3.10+"><img src="https://img.shields.io/badge/python-3.10%2B-blue"></a>
  <a href="LICENSE" alt="MIT License"><img src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="#"><img src="https://img.shields.io/badge/tests-670-passing"></a>
</p>

<p align="center">
  Clinically validated cardiovascular risk calculators exposed as AI-accessible tools via the <a href="https://modelcontextprotocol.io/">Model Context Protocol</a>.
</p>

<p align="center">
  <strong>16 of 23 calculators endorsed by European Society of Cardiology (ESC) guidelines.</strong>
</p>

---

## Why CardioRiskMCP

Large language models produce **inaccurate clinical scores in ~33% of cases** when asked to calculate directly. The AgentMD study (Nature, 2024) showed that augmenting LLMs with curated clinical calculator tools raises accuracy from **40.9% to 87.7%** — because the LLM handles natural language understanding, while the MCP server handles deterministic computation.

CardioRiskMCP implements this pattern: 23 peer-reviewed cardiovascular risk-scoring algorithms, Pydantic-validated, deterministic, and exposed through MCP so any AI client can compute scores from natural language input.

---

## Use Cases

### Clinical Notes → Risk Scores

Paste unstructured clinical notes and let the AI extract variables and compute the score:

> **User:** "Here's a patient note: 67-year-old female, history of hypertension and type 2 diabetes, newly diagnosed with atrial fibrillation, no prior stroke or vascular disease. What's her stroke risk?"
>
> **AI:** Extracts variables → calls `calculate(cha2ds2_vasc, ...)` → returns **CHA2DS2-VASc = 4 (high risk)** with anticoagulation recommendation.

No manual data entry. The AI parses the narrative, maps it to calculator parameters, and returns a validated score.

### Conversational Patient Triage

Build a chatbot that collects variables through natural dialogue, then computes the risk score:

> **Bot:** "I can help assess your cardiovascular risk. How old are you?"
> **Patient:** "55"
> **Bot:** "Are you a current smoker?"
> **Patient:** "Yes"
> **Bot:** "What's your systolic blood pressure?"
> ...
> **Bot:** "Your SCORE2 10-year ASCVD risk is **8.2%** — this places you in the high-risk category. Statin therapy is recommended."

The bot uses `get_calculator_schema` to know what questions to ask, and `calculate` to score the answers.

### Point-of-Care Decision Support

Clinicians ask natural language questions and get instant, guideline-backed scores:

> **Clinician:** "What's the perioperative mortality risk for a 72M undergoing aortic valve replacement? Creatinine 1.8, ejection fraction 35%, urgent surgery, on dialysis."
>
> **AI:** Calls `calculate(euroscore_ii, ...)` → returns **EuroSCORE II = 14.3%** with risk stratification.

Works inside Claude Desktop, Cursor, or any MCP-compatible AI environment at the point of care.

### Batch Cohort Analysis

Research workflows that programmatically score patient populations:

```python
# AI agent iterates over EHR records, extracts variables, computes scores
for patient in cohort:
    note = patient.clinical_notes
    # AI parses note → extracts variables → calls MCP calculate tool
    score = calculate(cha2ds2_vasc, extracted_vars)
    results.append(score)
```

Enables population-level risk stratification across thousands of patient records — the same approach used in the AgentMD study with 9,822 MIMIC-III records.

---

## How It Works

```
Natural Language Input
        ↓
  AI Client (Claude, Cursor, custom agent)
        ↓
  MCP Tools ──────────────────────────────────────
  list_calculators    → discover available scores
  get_calculator_schema → know required parameters
  calculate           → execute deterministic computation
        ↓
  Structured Result (score, risk_level, recommendation)
```

The AI handles language understanding and variable extraction. CardioRiskMCP handles the math. No hallucination, no approximation — every score is computed from the original published algorithm.

---

## Quick Start

### Prerequisites

- Python **3.10+**

### Installation

```bash
git clone https://github.com/nomandormosh/cardioriskmcp.git
cd cardioriskmcp
pip install -e ".[dev]"
```

### Running the Server

```bash
python -m cardioriskmcp.server
# Streamable-HTTP on :8000, or stdio when attached to an MCP client
```

### Running Tests

```bash
pytest tests/ -v
# 670 tests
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

## Usage Examples

### Natural Language

Once configured, interact with CardioRiskMCP naturally inside your AI client:

```
You: Calculate CHA2DS2-VASc for a 67-year-old female with hypertension and diabetes, no heart failure, stroke, or vascular disease.

AI: CHA2DS2-VASc score: 4.0 (high risk)
    - Age 65-74: 1 point
    - Hypertension: 1 point
    - Diabetes: 1 point
    - Female sex: 1 point
    Recommendation: Anticoagulation recommended
```

### Developer API

#### List Available Calculators

```json
{
  "method": "tools/call",
  "params": { "name": "list_calculators", "arguments": {} }
}
```

Returns all registered calculators with `id`, `description`, and `score_unit`.

#### Get Calculator Schema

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

#### Calculate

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
      "age": 1,
      "hypertension": 1,
      "diabetes": 1,
      "sex_category": 1
    },
    "recommendation": "Anticoagulation recommended"
  }
}
```

---

## Available Risk Calculators

| Calculator | Category | Purpose | Outcome(s) | ESC Guideline | Year | Recommendation |
|-----------|----------|---------|-----------|--------------|------|---------------|
| `score2` | CVD Prevention | 10-year ASCVD risk in apparently healthy adults (40–69) | Fatal + non-fatal CVD events | ESC CVD Prevention | 2021 | Class I |
| `score2_op` | CVD Prevention | 10-year ASCVD risk in older persons (≥70) | CVD events adjusted for competing mortality | ESC CVD Prevention | 2021 | Class I |
| `score2_diabetes` | CVD Prevention | 10-year ASCVD risk in T2DM patients (40–69) | Fatal + non-fatal CVD events | ESC Diabetes | 2023 | Class I |
| `smart` | CVD Prevention (Secondary) | Residual 10-year CVD risk in stable ASCVD | Recurrent CVD events | ESC CCS / EAPC | 2024 | Suggested |
| `smart2` | CVD Prevention (Secondary) | Recurrent event risk in established CAD | Recurrent CVD events | Not ESC-endorsed | — | — |
| `prevent_cvd_base10y` | CVD Prevention | 10-year multi-outcome CVD risk | MI, stroke, revascularization, heart failure | AHA PREVENT | — | — |
| `framingham_hard_chd` | CVD Prevention | 10-year hard CHD risk | Fatal CHD + non-fatal MI | Framingham (non-ESC) | — | — |
| `qrisk3` | CVD Prevention | 10-year CVD risk in UK population | CVD events | NICE QRISK3 | — | — |
| `cha2ds2_va` | Arrhythmia | Stroke risk in non-valvular AF (sex-neutral) | Annual ischaemic stroke risk | ESC AF | 2024 | Class I |
| `cha2ds2_vasc` | Arrhythmia | Stroke risk in non-valvular AF (with sex criterion) | Annual ischaemic stroke risk | ESC AF | 2020 | Referenced |
| `has_bled` | Arrhythmia | Major bleeding risk in AF on OAC | Major bleeding events | ESC AF 2020 | 2020 | Suggested |
| `grace2` | Acute Cardiovascular Care | ACS risk stratification for invasive strategy | All-cause mortality, MI | ESC ACS | 2023 | Class I |
| `dapt` | Acute Cardiovascular Care | Benefit vs risk of prolonged DAPT post-ACS | Ischaemic vs bleeding events | ESC ACS | 2023 | Supplementary |
| `precise_dapt` | Acute Cardiovascular Care | Bleeding risk on DAPT post-PCI | Major bleeding risk | ESC ACS | 2023 | Supplementary |
| `euroscore_ii` | Acute Cardiovascular Care | Perioperative mortality for cardiac surgery | 30-day post-operative mortality | ESC Valvular Heart Disease | 2024 | Most commonly used |
| `pesi` | Acute Cardiovascular Care | Risk stratification in acute PE | 30-day all-cause mortality | ESC PE | 2019 | Most extensively validated |
| `spesi` | Acute Cardiovascular Care | Simplified risk stratification in acute PE | 30-day all-cause mortality | ESC PE | 2019 | Most extensively validated |
| `reveal2` | Pulmonary Hypertension | Comprehensive risk stratification in PAH | 1-year mortality | ESC/ERS Pulmonary HTN | 2022 | Alternative validated |
| `reveal2_lite` | Pulmonary Hypertension | Non-invasive risk stratification in PAH | 1-year mortality | ESC/ERS Pulmonary HTN | 2022 | Alternative validated |
| `hcm_risk_scd` | Inherited Cardiomyopathies | SCD risk in HCM (≥16 years) | 5-year SCD risk | ESC Cardiomyopathies | 2023 | First step in SCD prevention |
| `lmna_risk_vta` | Inherited Cardiomyopathies | VTA risk in LMNA mutation carriers | 5-year VTA risk | ESC Cardiomyopathies + Pacing | 2023 | Class I |
| `pln_risk` | Inherited Cardiomyopathies | Sustained VA risk in PLN p.Arg14del | 5-year sustained VA risk | ESC Cardiomyopathies | 2023 | Class I |
| `duke_treadmill` | Exercise Testing | Cardiac mortality from exercise ECG | 10-year cardiac mortality | Not ESC-endorsed | — | — |
| `khorana` | Cancer-Associated Thrombosis | VTE risk in cancer patients on chemotherapy | VTE events | ESC Cardio-oncology + ASCO | 2022 | May be useful |

### Calculator Notes

- **CHA2DS2-VA** — preferred stroke risk score per 2024 ESC AF guidelines. Sex-neutral thresholds: 0 (no OAC), 1 (consider OAC), ≥2 (start OAC).
- **CHA2DS2-VASc** — superseded by CHA2DS2-VA for OAC decisions, remains referenced for subclinical AF, ESUS, and congenital heart disease.
- **HAS-BLED** — present in 2020 ESC AF guideline, absent from 2024 update. Still clinically relevant.
- **DAPT / PRECISE-DAPT** — referenced in 2023 ESC ACS supplementary data only.
- **PESI / sPESI** — endorsed by 2019 ESC PE guideline. No updated PE guideline exists.
- **REVEAL 2.0 / REVEAL Lite** — alternative validated tool alongside the primary ESC/ERS PAH model.
- **SMART** — suggested by EAPC in 2024 ESC CCS guideline.
- **Duke Treadmill** — not ESC-endorsed. Clinically validated from original Duke study.

---

## Privacy & Security

- **Local execution** — all calculations run on your machine, no data leaves your system
- **No PII storage** — CardioRiskMCP is stateless; no patient data is persisted
- **No network calls** — the server does not make outbound requests
- **No API keys** — zero credentials to manage or leak

---

## Medical Disclaimer

CardioRiskMCP is provided for informational and research purposes only. It is **not** intended for direct clinical decision-making without review and oversight by a qualified healthcare professional. Scores are computed from published algorithms but should always be interpreted in the full clinical context.

---

## Contributing

See [AGENTS.md](AGENTS.md) for detailed development conventions, Pydantic patterns, and step-by-step instructions for adding a new calculator.

---

## License

[MIT License](LICENSE)
