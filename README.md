<p align="center">
  <img src="docs/logo-gauge.svg" width="420" alt="Risk Assessment Gauge">
</p>
<h1 align="center">CardioRiskMCP</h1>

<p align="center">
  <a href="https://www.python.org/downloads/" alt="Python 3.12+"><img src="https://img.shields.io/badge/python-3.12%2B-blue"></a>
  <a href="LICENSE" alt="MIT License"><img src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="#"><img src="https://img.shields.io/badge/tests-6720-passing"></a>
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
| `list_calculators` | Discover all available scores, each with its description and the measures it returns |
| `get_calculator_schema` | Retrieve the input and output JSON Schemas for dynamic form and parser generation |
| `calculate` | Execute deterministic computation and return the result envelope |

### Who It's For

- **Researchers** — batch-score cohorts from EHR records, embed deterministic calculations in reproducible pipelines
- **Clinicians** — paste unstructured notes, get instant guideline-backed scores (works in Claude Desktop, Cursor, any MCP client)
- **Developers** — build clinical AI agents with validated, version-controlled risk scoring

---

## Quick Start

```bash
git clone https://github.com/nomandormosh/cardiomcp.git
cd cardiomcp
pip install -e ".[dev]"
```

### Run the Server

```bash
python -m cardioriskmcp.server
# Streamable-HTTP on http://127.0.0.1:8000/mcp
```

`python run.py` is equivalent and needs no `pip install` — it only puts the repo root on `sys.path`.

### Run Tests

```bash
pytest tests/ -q
```

The suite is 6720 tests at 0.2.0; the count is whatever `pytest` prints, so trust the run over this sentence.

---

## MCP Client Configuration

The server speaks **streamable-HTTP**. Start it first, then point the client at it.

### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "cardioriskmcp": {
      "type": "http",
      "url": "http://127.0.0.1:8000/mcp"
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
        "url": "http://127.0.0.1:8000/mcp"
      }
    }
  }
}
```

### Stdio clients

`run.py` starts the HTTP server, so a `command`/`args` block pointing at it will not work — a stdio client would spawn a process speaking HTTP and hang. For a stdio transport, launch it through the `fastmcp` CLI instead (no install needed beyond the dependency):

```json
{
  "mcpServers": {
    "cardioriskmcp": {
      "command": "fastmcp",
      "args": ["run", "/absolute/path/to/cardiomcp/cardioriskmcp/server.py:server", "--transport", "stdio"]
    }
  }
}
```

---

## Usage

### Natural Language

```
You: Calculate CHA2DS2-VASc for a 67-year-old female with hypertension and diabetes, no heart failure, stroke, or vascular disease.

AI: 4.0 points — high risk.
    CHA2DS2-VASc stroke risk points: 4.0 points — high.
    The scale is low / moderate / high, with the moderate rung starting at 2 and high at 3.
    Higher is worse; the score is not time-indexed.
    Built on 7 supplied variables: age 67 years, female, hypertension and diabetes
    present, no heart failure, no stroke, TIA or thromboembolism, no vascular disease.
```

That is what the envelope actually says — the agent is reading `band`, `band_scale` and `band_thresholds` from `scores[]`, not guessing, and the last two lines of the reply quote `variables[]`, the resolved-variable ledger: one entry per input the score was built on, with the value as supplied, the unit the model read it in, the value the model used, and prose saying what happened in between. All seven rows here are `supplied`, so nothing was defaulted, imputed or discarded, and the only thing the calculator decided on the caller's behalf is the sex-keyed band ladder named in `assumptions`. Note what is **not** in the payload. This calculator returns `actions: null`, so the anticoagulation recommendation is not asserted here. The `CHA2DS2-VASc ≥2 in men / ≥3 in women` threshold lives in `docs/calculators.md`, because the guideline's action thresholds differ by sex and the envelope cannot yet express actions keyed to an input bucket — see ADR-0004 and plan Task 31. An agent that repeats "anticoagulation recommended" for this result is going beyond what the tool told it. And the ledger names what the score was built on, not what the note said: it records the values the tool received and the scale it read them in, so a "hs-CRP 3.0 mg/L" extracted into an mg/dL field shows up as `3.0 mg/dL — supplied` and is catchable — visible, not corrected (ADR-0006).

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

**Response** — the envelope every calculator returns, printed from this call (`json.dumps(…, indent=2)`, so non-ASCII is escaped):

```json
{
  "calculator_id": "cha2ds2_vasc",
  "guideline": {
    "episode": "ehaa612",
    "definition": "tbl_ehaa612-T8",
    "bands": "tbl_ehaa612-T29",
    "recommendation": "tbl_ehaa612-T29 (Class I, Level A)",
    "primary_publication": null
  },
  "headline": "stroke_risk_points",
  "scores": [
    {
      "key": "stroke_risk_points",
      "label": "CHA2DS2-VASc stroke risk points",
      "value": 4.0,
      "unit": "points",
      "direction": "higher_is_worse",
      "horizon": "not_time_indexed",
      "outcome": "stroke_or_systemic_embolism",
      "band": "high",
      "band_scale": [
        "low",
        "moderate",
        "high"
      ],
      "band_thresholds": [
        2.0,
        3.0
      ],
      "actions": null,
      "interpretation": "CHA2DS2-VASc stroke risk points: 4.0 points \u2014 high."
    }
  ],
  "variables": [
    {
      "field": "age",
      "label": "Patient age",
      "state": "supplied",
      "value": 67,
      "unit": "years",
      "used_value": 67,
      "used_unit": "years",
      "derivation": null
    },
    {
      "field": "sex",
      "label": "Sex",
      "state": "supplied",
      "value": "female",
      "unit": null,
      "used_value": "female",
      "used_unit": null,
      "derivation": null
    },
    {
      "field": "congestive_heart_failure",
      "label": "Congestive heart failure",
      "state": "supplied",
      "value": false,
      "unit": null,
      "used_value": false,
      "used_unit": null,
      "derivation": null
    },
    {
      "field": "hypertension",
      "label": "Hypertension",
      "state": "supplied",
      "value": true,
      "unit": null,
      "used_value": true,
      "used_unit": null,
      "derivation": null
    },
    {
      "field": "diabetes",
      "label": "Diabetes mellitus",
      "state": "supplied",
      "value": true,
      "unit": null,
      "used_value": true,
      "used_unit": null,
      "derivation": null
    },
    {
      "field": "stroke_tia_thromboembolism",
      "label": "Stroke, TIA, or thromboembolism",
      "state": "supplied",
      "value": false,
      "unit": null,
      "used_value": false,
      "used_unit": null,
      "derivation": null
    },
    {
      "field": "vascular_disease",
      "label": "Vascular disease",
      "state": "supplied",
      "value": false,
      "unit": null,
      "used_value": false,
      "used_unit": null,
      "derivation": null
    }
  ],
  "audit": null,
  "assumptions": [
    {
      "kind": "ladder_selected",
      "field": "sex",
      "value": "female",
      "reason": "band ladder for 'stroke_risk_points' selected by bucket 'female' of input field 'sex'"
    }
  ],
  "warnings": []
}
```

Calculators that accept an incomplete variable set return the grading detail as well, and the ledger's `not_supplied` rows name the variables this call did not grade. Example — `pah_risk_3strata` (2022 ESC/ERS three-strata PAH model):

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

**Real response:**

```json
{
  "calculator_id": "pah_risk_3strata",
  "guideline": {
    "episode": "ehac237",
    "definition": "tbl_ehac237-T16",
    "bands": "tbl_ehac237-T16",
    "recommendation": "fig_ehac237-f9 (Class I initial ERA + PDE5i for low or intermediate risk; Class IIa adds i.v./s.c. prostacyclin analogue at high risk; no recommendation class assigned to the score itself)",
    "primary_publication": null
  },
  "headline": "mean_stratum_grade",
  "scores": [
    {
      "key": "mean_stratum_grade",
      "label": "Mean grade of the graded Table 16 variables",
      "value": 2.0,
      "unit": "points",
      "direction": "higher_is_worse",
      "horizon": "1y",
      "outcome": "all_cause_mortality",
      "band": "intermediate",
      "band_scale": [
        "low",
        "intermediate",
        "high"
      ],
      "band_thresholds": [
        1.5,
        2.5
      ],
      "actions": [],
      "interpretation": "Mean grade of the graded Table 16 variables: 2.0 points \u2014 intermediate."
    },
    {
      "key": "estimated_1y_mortality_pct",
      "label": "Estimated 1-year mortality",
      "value": null,
      "unit": "percent",
      "direction": "higher_is_worse",
      "horizon": "1y",
      "outcome": "all_cause_mortality",
      "band": null,
      "band_scale": null,
      "band_thresholds": null,
      "actions": null,
      "interpretation": "Estimated 1-year mortality: not available \u2014 the 2022 ESC/ERS three-strata table publishes an observed 1-year mortality range per stratum, not a point estimate."
    }
  ],
  "variables": [
    {
      "field": "who_functional_class",
      "label": "WHO functional class",
      "state": "supplied",
      "value": 3,
      "unit": null,
      "used_value": 3,
      "used_unit": null,
      "derivation": null
    },
    {
      "field": "six_minute_walk_distance_m",
      "label": "6-minute walk distance",
      "state": "supplied",
      "value": 380,
      "unit": "metres",
      "used_value": 380,
      "used_unit": "metres",
      "derivation": null
    },
    {
      "field": "bnp_ng_l",
      "label": "BNP",
      "state": "supplied",
      "value": 600,
      "unit": "ng/L",
      "used_value": 600.0,
      "used_unit": "ng/L",
      "derivation": null
    },
    {
      "field": "cmri_rvef_pct",
      "label": "cMRI right ventricular ejection fraction",
      "state": "supplied",
      "value": 45,
      "unit": "percent",
      "used_value": 45.0,
      "used_unit": "percent",
      "derivation": null
    },
    {
      "field": "rap_mmhg",
      "label": "Right atrial pressure",
      "state": "supplied",
      "value": 10,
      "unit": "mmHg",
      "used_value": 10.0,
      "used_unit": "mmHg",
      "derivation": null
    },
    {
      "field": "cardiac_index_l_min_m2",
      "label": "Cardiac index",
      "state": "supplied",
      "value": 2.2,
      "unit": "L/min/m2",
      "used_value": 2.2,
      "used_unit": "L/min/m2",
      "derivation": null
    },
    {
      "field": "signs_of_right_hf_grade",
      "label": "Clinical signs of right heart failure",
      "state": "not_supplied",
      "value": null,
      "unit": null,
      "used_value": null,
      "used_unit": null,
      "derivation": "not supplied; the model averaged the 5 Table 16 variables this call graded (who_functional_class, six_minute_walk_distance, biomarkers, cmri, haemodynamics), so signs_of_right_hf contributed nothing"
    },
    {
      "field": "progression_of_symptoms_grade",
      "label": "Progression of symptoms",
      "state": "not_supplied",
      "value": null,
      "unit": null,
      "used_value": null,
      "used_unit": null,
      "derivation": "not supplied; the model averaged the 5 Table 16 variables this call graded (who_functional_class, six_minute_walk_distance, biomarkers, cmri, haemodynamics), so progression_of_symptoms contributed nothing"
    },
    {
      "field": "syncope_grade",
      "label": "Syncope",
      "state": "not_supplied",
      "value": null,
      "unit": null,
      "used_value": null,
      "used_unit": null,
      "derivation": "not supplied; the model averaged the 5 Table 16 variables this call graded (who_functional_class, six_minute_walk_distance, biomarkers, cmri, haemodynamics), so syncope contributed nothing"
    },
    {
      "field": "peak_vo2_ml_kg_min",
      "label": "CPET peak VO2",
      "state": "not_supplied",
      "value": null,
      "unit": "mL/min/kg",
      "used_value": null,
      "used_unit": null,
      "derivation": "not supplied; the model averaged the 5 Table 16 variables this call graded (who_functional_class, six_minute_walk_distance, biomarkers, cmri, haemodynamics), so cpet contributed nothing"
    },
    {
      "field": "echo_ra_area_cm2",
      "label": "Right atrial area",
      "state": "not_supplied",
      "value": null,
      "unit": "cm2",
      "used_value": null,
      "used_unit": null,
      "derivation": "not supplied; the model averaged the 5 Table 16 variables this call graded (who_functional_class, six_minute_walk_distance, biomarkers, cmri, haemodynamics), so echocardiography contributed nothing"
    },
    {
      "field": "cmri_svi_ml_m2",
      "label": "cMRI stroke volume index",
      "state": "not_supplied",
      "value": null,
      "unit": "mL/m2",
      "used_value": null,
      "used_unit": null,
      "derivation": "not supplied; the cmri row was graded from cmri_rvef_pct alone, so this sub-criterion did not enter the row's mean"
    },
    {
      "field": "cmri_rvesvi_ml_m2",
      "label": "cMRI right ventricular end-systolic volume index",
      "state": "not_supplied",
      "value": null,
      "unit": "mL/m2",
      "used_value": null,
      "used_unit": null,
      "derivation": "not supplied; the cmri row was graded from cmri_rvef_pct alone, so this sub-criterion did not enter the row's mean"
    },
    {
      "field": "cath_svi_ml_m2",
      "label": "Catheter stroke volume index",
      "state": "not_supplied",
      "value": null,
      "unit": "mL/m2",
      "used_value": null,
      "used_unit": null,
      "derivation": "not supplied; the haemodynamics row was graded from rap_mmhg, cardiac_index_l_min_m2 alone, so this sub-criterion did not enter the row's mean"
    },
    {
      "field": "svo2_pct",
      "label": "Mixed venous oxygen saturation",
      "state": "not_supplied",
      "value": null,
      "unit": "percent",
      "used_value": null,
      "used_unit": null,
      "derivation": "not supplied; the haemodynamics row was graded from rap_mmhg, cardiac_index_l_min_m2 alone, so this sub-criterion did not enter the row's mean"
    }
  ],
  "audit": {
    "total_points": 10,
    "variables_used": 5,
    "variable_grades": {
      "who_functional_class": 2,
      "six_minute_walk_distance": 2,
      "biomarkers": 2,
      "cmri": 2,
      "haemodynamics": 2
    },
    "mortality_pct_range": "5-20",
    "intermediate_substratum": "intermediate_high"
  },
  "assumptions": [],
  "warnings": []
}
```

Two things that example shows and the old three-field response could not. `estimated_1y_mortality_pct` is `null` with its reason in `interpretation`, because the guideline publishes an observed 1-year mortality **range** per stratum — `"5-20"`, in `audit` — rather than a point estimate, and inventing one would put a number in the payload the source does not print. And `actions: []` is not `null`: this measure has a published action ladder and a mean grade of 2.0 has crossed none of it. The ledger adds a third: the six `supplied` rows are the inputs behind the five graded Table 16 rows the mean was taken over, and each `not_supplied` row names a variable this call did not grade — an ungraded Table 16 row, or a sub-criterion of one it did — and says what the model did without it: the per-item audit ADR-0002 asked for, generated by the base for every calculator.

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
| `grace2` | Acute Cardiovascular Care | ACS risk stratification | ESC ACS 2023 | no class for the score; IIa, Level A at GRACE >140 |
| `dapt` | Acute Cardiovascular Care | DAPT benefit vs risk post-ACS | ESC DAPT focused update 2017 / ACS 2023 | Class IIb, Level A (2017); referenced (2023) |
| `precise_dapt` | Acute Cardiovascular Care | Bleeding risk on DAPT post-PCI | ESC DAPT focused update 2017 / ACS 2023 | Class IIb, Level A (2017); referenced (2023) |
| `euroscore_ii` | Acute Cardiovascular Care | Perioperative mortality (cardiac surgery) | ESC VHD 2025 | no class for the score; <4% defines low surgical risk (ILT4 fn ᴅ) |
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
| `duke_treadmill` | Exercise Testing | High adverse-event risk from exercise ECG | ESC CCS 2024 | Class I, Level B (−10 floor only; +5 is external) |
| `khorana` | Cancer-Associated Thrombosis | VTE risk in cancer on chemotherapy | ASCO/ISTH; ESC Cardio-Oncology 2022 (mentioned) | — |

For detailed guideline references and clinical notes per calculator, see [docs/calculators.md](docs/calculators.md).

To add a calculator, start at [docs/adr/README.md](docs/adr/README.md): the ADR status table, the decisions that are deliberately still open, and a step-by-step checklist naming the test that rejects each omission.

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
