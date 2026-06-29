<p align="center">
  <img src="docs/logo-gauge.svg" width="420" alt="Risk Assessment Gauge">
</p>
<h1 align="center">CardioRiskMCP</h1>

<p align="center">
  <a href="https://www.python.org/downloads/" alt="Python 3.10+"><img src="https://img.shields.io/badge/python-3.10%2B-blue"></a>
  <a href="LICENSE" alt="MIT License"><img src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="#"><img src="https://img.shields.io/badge/tests-516-passing"></a>
</p>

<p align="center">
  Clinically validated cardiovascular risk calculators exposed as AI-accessible tools via the <a href="https://modelcontextprotocol.io/">Model Context Protocol</a>.
</p>

<p align="center">
  <strong>12 calculators with formal ESC recommendation (Class I / IIa). Additional scores mentioned or used without formal class.</strong>
</p>

---

## The Problem

Cardiovascular risk assessment faces three persistent challenges:

### LLMs Cannot Be Trusted With Clinical Math

When asked to calculate clinical scores directly, large language models produce **inaccurate results in ~33% of cases**. The AgentMD study (Nature Communications, 2025) demonstrated that standalone GPT-4 achieved only **40.9% accuracy** on clinical risk prediction — because LLMs approximate arithmetic rather than compute it deterministically.

### Validated Calculators Are Fragmented

Over 2,000 peer-reviewed clinical calculators exist in the literature, but they are scattered across websites, journal articles, and EHR systems. There is no unified, programmatic interface that allows AI systems to discover and invoke the right calculator for a given clinical scenario.

### Manual Data Entry Interrupts Clinical Workflows

Most calculator implementations require clinicians to leave patient notes and manually enter structured values — a process that introduces transcription errors and interrupts the flow of care. Non-standardized input parameters can only be reliably extracted from unstructured clinical text by language models, but those same models cannot be trusted to perform the computation.

---

## Why CardioRiskMCP

CardioRiskMCP solves these problems by separating concerns: the LLM handles natural language understanding and variable extraction, while CardioRiskMCP handles deterministic computation. This pattern raises accuracy from **40.9% to 87.7%** (AgentMD, Nature Communications 2025).

24 cardiovascular risk-scoring algorithms — **12 with formal ESC recommendation (Class I / IIa)**, additional scores mentioned or used without formal class — implemented as Pydantic-validated, deterministic calculators exposed through the Model Context Protocol. No hallucination, no approximation. Every score is computed from the original published algorithm.

### Independent Validation

A 2025 medrxiv study on LLM pipelines for cardiovascular risk score calculation concluded that *"LLM-based pipelines enable accurate, well-calibrated, and scalable cardiovascular risk score computation from unstructured real-world clinical data, **outperforming clinicians** in calculation accuracy."*

---

## Use Cases

### For Researchers

#### Batch Cohort Analysis

Programmatically score patient populations across thousands of EHR records:

```python
# AI agent iterates over EHR records, extracts variables, computes scores
for patient in cohort:
    note = patient.clinical_notes
    # AI parses note → extracts variables → calls MCP calculate tool
    score = calculate(cha2ds2_vasc, extracted_vars)
    results.append(score)
```

This is the same approach validated in the AgentMD study on 9,822 MIMIC-III admission notes, where tool-augmented agents discovered 113 clinical calculators that outperformed vanilla GPT-4 in predicting in-hospital mortality.

#### Reproducible Research Pipelines

Embed deterministic, version-controlled risk calculations into research workflows. Every score is traceable to the original published algorithm — no black-box approximations, no undocumented formula variations.

#### Population-Level Risk Stratification

Aggregate scores across cohorts to identify institutional risk patterns. AgentMD demonstrated that multiple calculators can be applied simultaneously per patient (mean 4.6 calculators per patient), providing more comprehensive risk profiles than standalone usage.

### For Clinicians

#### Clinical Notes → Risk Scores

Paste unstructured clinical notes and let the AI extract variables and compute the score:

> **User:** "Here's a patient note: 67-year-old female, history of hypertension and type 2 diabetes, newly diagnosed with atrial fibrillation, no prior stroke or vascular disease. What's her stroke risk?"
>
> **AI:** Extracts variables → calls `calculate(cha2ds2_vasc, ...)` → returns **CHA2DS2-VASc = 4 (high risk)** with anticoagulation recommendation.

No manual data entry. The AI parses the narrative, maps it to calculator parameters, and returns a validated score.

#### Conversational Patient Triage

Build a chatbot that collects variables through natural dialogue, then computes the risk score:

> **Bot:** "I can help assess your cardiovascular risk. How old are you?"
> **Patient:** "55"
> **Bot:** "Are you a current smoker?"
> **Patient:** "Yes"
> **Bot:** "What's your systolic blood pressure?"
> ...
> **Bot:** "Your SCORE2 10-year ASCVD risk is **8.2%** — this places you in the high-risk category. Statin therapy is recommended."

The bot uses `get_calculator_schema` to know what questions to ask, and `calculate` to score the answers.

#### Point-of-Care Decision Support

Clinicians ask natural language questions and get instant, guideline-backed scores:

> **Clinician:** "What's the perioperative mortality risk for a 72M undergoing aortic valve replacement? Creatinine 1.8, ejection fraction 35%, urgent surgery, on dialysis."
>
> **AI:** Calls `calculate(euroscore_ii, ...)` → returns **EuroSCORE II = 14.3%** with risk stratification.

Works inside Claude Desktop, Cursor, or any MCP-compatible AI environment at the point of care.

### For Developers

#### Building Clinical AI Agents

CardioRiskMCP provides three MCP tools that any AI agent can use:

- `list_calculators` — discover all available scores with descriptions and units
- `get_calculator_schema` — retrieve the full JSON Schema for dynamic form generation
- `calculate` — execute deterministic computation with structured results

#### Dynamic Form Generation

Use `get_calculator_schema` to automatically generate intake forms, questionnaires, or EHR data-entry interfaces:

```json
// Request schema for a specific calculator
{ "name": "get_calculator_schema", "arguments": { "calculator_id": "score2" } }

// Response includes field types, constraints, descriptions — ready for UI generation
{
  "age": { "type": "integer", "ge": 40, "le": 69, "description": "Patient age in years" },
  "sex": { "type": "string", "enum": ["male", "female"] },
  ...
}
```

#### MCP Integration

Connect to any MCP-compatible client — Claude Desktop, Cursor, VS Code, or custom agents — with a single configuration entry. Streamable-HTTP or stdio transport, depending on your deployment.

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

## What CardioRiskMCP Is Not

- **Not a replacement for clinical judgment** — scores are one input among many in clinical decision-making
- **Not a diagnostic tool** — risk calculators estimate probabilities, not diagnoses
- **Not a data store** — CardioRiskMCP is stateless; no patient data is persisted or transmitted
- **Not an LLM wrapper** — computations use published mathematical formulas, not model-generated approximations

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
# Streamable-HTTP on :8000
```

### Running Tests

```bash
pytest tests/ -v
# 516 tests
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
| `score2` | CVD Prevention | 10-year ASCVD risk in apparently healthy adults (40–69) | Fatal + non-fatal CVD events | ESC CVD Prevention | 2021 | Class I, Level B |
| `score2_op` | CVD Prevention | 10-year ASCVD risk in older persons (≥70) | CVD events adjusted for competing mortality | ESC CVD Prevention | 2021 | Class I, Level B |
| `score2_diabetes` | CVD Prevention | 10-year ASCVD risk in T2DM patients (40–69) | Fatal + non-fatal CVD events | ESC Diabetes | 2023 | Class I, Level B |
| `smart` | CVD Prevention (Secondary) | Residual 10-year CVD risk in stable ASCVD | Recurrent CVD events | ESC CVD Prevention | 2021 | Referenced |
| `smart2` | CVD Prevention (Secondary) | Recurrent event risk in established CAD | Recurrent CVD events | Not ESC-endorsed | — | — |
| `prevent_cvd_base10y` | CVD Prevention | 10-year multi-outcome CVD risk | MI, stroke, revascularization, heart failure | AHA/ACC (non-ESC) | — | — |
| `framingham_hard_chd` | CVD Prevention | 10-year hard CHD risk | Fatal CHD + non-fatal MI | Not ESC-endorsed | — | — |
| `qrisk3` | CVD Prevention | 10-year CVD risk in UK population | CVD events | NICE (non-ESC) | — | — |
| `cha2ds2_va` | Arrhythmia | Stroke risk in non-valvular AF (sex-neutral) | Annual ischaemic stroke risk | ESC AF | 2024 | Class I, Level C |
| `cha2ds2_vasc` | Arrhythmia | Stroke risk in non-valvular AF (with sex criterion) | Annual ischaemic stroke risk | ESC AF | 2020 | Class I, Level A |
| `has_bled` | Arrhythmia | Major bleeding risk in AF on OAC | Major bleeding events | ESC AF | 2020/2024 | Class I (2020) / Class III (2024) |
| `grace2` | Acute Cardiovascular Care | ACS risk stratification for invasive strategy | All-cause mortality, MI | ESC ACS | 2023 | Class I |
| `dapt` | Acute Cardiovascular Care | Benefit vs risk of prolonged DAPT post-ACS | Ischaemic vs bleeding events | ESC ACS | 2023 | Referenced |
| `precise_dapt` | Acute Cardiovascular Care | Bleeding risk on DAPT post-PCI | Major bleeding risk | ESC ACS | 2023 | Referenced |
| `euroscore_ii` | Acute Cardiovascular Care | Perioperative mortality for cardiac surgery | 30-day post-operative mortality | ESC Valvular Heart Disease | 2024 | Class I, Level B |
| `pesi` | Acute Cardiovascular Care | Risk stratification in acute PE | 30-day all-cause mortality | ESC PE | 2019 | Class IIa, Level B |
| `spesi` | Acute Cardiovascular Care | Simplified risk stratification in acute PE | 30-day all-cause mortality | ESC PE | 2019 | Class IIa, Level B |
| `reveal2` | Pulmonary Hypertension | Comprehensive risk stratification in PAH | 1-year mortality | ESC/ERS Pulmonary HTN | 2022 | Referenced |
| `reveal2_lite` | Pulmonary Hypertension | Non-invasive risk stratification in PAH | 1-year mortality | ESC/ERS Pulmonary HTN | 2022 | Referenced |
| `hcm_risk_scd` | Inherited Cardiomyopathies | SCD risk in HCM (≥16 years) | 5-year SCD risk | ESC Cardiomyopathies | 2023 | Referenced |
| `lmna_risk_vta` | Inherited Cardiomyopathies | VTA risk in LMNA mutation carriers | 5-year VTA risk | ESC Cardiomyopathies | 2023 | Class IIa, Level C |
| `pln_risk` | Inherited Cardiomyopathies | Sustained VA risk in PLN p.Arg14del | 5-year sustained VA risk | ESC Cardiomyopathies | 2023 | Class IIa, Level C |
| `duke_treadmill` | Exercise Testing | Cardiac mortality from exercise ECG | 10-year cardiac mortality | ESC CCS | 2019 | Referenced |
| `khorana` | Cancer-Associated Thrombosis | VTE risk in cancer patients on chemotherapy | VTE events | Not ESC-endorsed | — | — |

### Calculator Notes

- **CHA2DS2-VA** — preferred stroke risk score per 2024 ESC AF guidelines (ILT6). Sex-neutral: score ≥2 is Class I recommendation for OAC; score =1 is Class IIa. The guideline states: *"A CHA2DS2-VA score of 2 or more is recommended as an indicator of elevated thromboembolic risk for decisions on initiating oral anticoagulation."*
- **CHA2DS2-VASc** — Class I, Level A in 2020 ESC AF guidelines (T29): *"For stroke risk assessment, a risk-factor-based approach is recommended, using the CHA2DS2-VASc clinical stroke risk score."* Superseded by CHA2DS2-VA in 2024 update which removes the sex criterion.
- **HAS-BLED** — conflicting ESC evidence. 2020 AF guidelines (T29, Class I, Level B): *"For bleeding risk assessment, a formal structured risk-score-based bleeding risk assessment is recommended."* 2024 AF guidelines (ILT12, Class III, Level B): *"Use of bleeding risk scores to decide on starting or withdrawing oral anticoagulation is not recommended in patients with AF to avoid under-use of anticoagulation."* Use only for identifying modifiable risk factors, not OAC decisions.
- **DAPT Score** — discussed in 2023 ESC ACS guidelines as a validated tool for DAPT duration decision-making. No formal recommendation class assigned. Score ≥2 supports prolonged DAPT.
- **PRECISE-DAPT** — referenced in 2023 ESC ACS guidelines (Fig F12): *"patients with a PRECISE-DAPT score of ≥25 are regarded as high bleeding risk."* No formal recommendation class assigned.
- **PESI / sPESI** — Class IIa, Level B per 2019 ESC PE guidelines (T18): *"use of clinical prediction rules integrating PE severity and comorbidity, preferably the PESI or sPESI, should be considered for risk assessment in the acute phase of PE."* No updated PE guideline exists.
- **REVEAL 2.0 / REVEAL Lite 2** — referenced in 2022 ESC/ERS PAH guidelines (Sec 6.2.7) alongside the primary ESC/ERS three-strata risk model. The guideline notes: *"Other risk-stratification tools have been developed from the US REVEAL, including the REVEAL 2.0 risk score calculator, and an abridged version (REVEAL Lite 2)."* No formal recommendation class assigned.
- **SMART** — referenced in 2021 ESC CVD Prevention guidelines (Sec 3.2.3): *"Risk stratification tools for secondary prevention include the SMART risk score... for estimating 10-year residual CVD risk in patients with stable ASCVD."* SMART2 is an updated version published in European Heart Journal but not formally endorsed by ESC.
- **Duke Treadmill Score** — referenced in 2019 ESC CCS guidelines (T6) as defining high event risk: *"Cardiovascular mortality >3% per year according to Duke Treadmill Score."* The exercise ECG itself is Class I, Level C for assessing exercise tolerance and event risk.
- **LMNA / PLN risk scores** — listed in 2023 ESC cardiomyopathy guidelines (T21) as SCD predictors for high-risk genotypes. ICD implantation is Class IIa, Level C: *"An ICD should be considered in patients with NDLVC with a genotype associated with high SCD risk and LVEF >35% in the presence of additional risk factors."*
- **HCM Risk SCD** — referenced in 2023 ESC cardiomyopathy guidelines (Sec 7.1.5): *"the Task Force maintains the recommendation to first estimate SCD risk using the HCM Risk-SCD tool as the first step in sudden death prevention in patients aged 16 years or more."* No formal class assigned to the score itself; ICD recommendations are structured around risk categories.
- **EuroSCORE II** — **Class I, Level B** per 2024 ESC VHD guidelines (Table ILT4, footnote e): *"SAVR is recommended in patients <70 years of age, if the surgical risk is low"* — with low surgical risk explicitly defined as STS-PROM and EuroSCORE II <4%. Also endorsed in 2021 VHD guidelines (Sec 3.3.1) as accurately discriminating high- and low-risk surgical patients.
- **GRACE2** — Class I per 2023 ESC ACS guidelines (Sec 8.2.2): *"the GRACE risk score offers the best discriminative performance and is therefore recommended for risk assessment."*
- **Khorana** — not formally endorsed by ESC guidelines. Referenced in ESC community educational materials and ASCO/ISTH guidelines.
- **QRISK3** — NICE-recommended tool for UK primary care. Not endorsed by ESC guidelines.
- **Framingham Hard CHD** — historical US risk model. Not endorsed by ESC guidelines (superseded by SCORE2 family).
- **PREVENT CVD** — AHA/ACC risk calculator. Not endorsed by ESC guidelines.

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

## Citing

If you use CardioRiskMCP in research, please reference the foundational work on tool-augmented clinical risk prediction:

> Jin Q, Wang Z, Yang Y, et al. AgentMD: Empowering language agents for risk prediction with large-scale clinical tool learning. *Nature Communications*. 2025;16:9377. doi:10.1038/s41467-025-64430-x

---

## License

[MIT License](LICENSE)
