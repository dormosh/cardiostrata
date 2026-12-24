<p align="center">
  <img src=".github/assets/logo-gauge.svg" width="420" alt="Risk Assessment Gauge">
</p>
<h1 align="center">CardioRiskMCP</h1>

<p align="center">
  <a href="https://www.python.org/downloads/" alt="Python 3.12+"><img src="https://img.shields.io/badge/python-3.12%2B-blue"></a>
  <a href="LICENSE" alt="MIT License"><img src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="https://github.com/dormosh/cardiomcp/actions/workflows/ci.yml" alt="CI"><img src="https://github.com/dormosh/cardiomcp/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/dormosh/cardiomcp/releases" alt="release 0.3.4"><img src="https://img.shields.io/badge/release-0.3.4-informational"></a>
  <a href="CALCULATORS.md" alt="calculator reference"><img src="https://img.shields.io/badge/docs-calculator%20reference-lightgrey"></a>
</p>

<p align="center">
  Clinically validated cardiovascular risk calculators exposed as AI-accessible tools via the <a href="https://modelcontextprotocol.io/">Model Context Protocol</a>.
</p>

<p align="center">
  <strong>33 calculators — 14 with an ESC recommendation class attached to their use, 9 carrying that grade as data in the payload.</strong>
</p>

---

## The Problem

Cardiovascular risk assessment is broken for AI-assisted workflows:

1. **LLMs can't compute clinical scores reliably** — standalone GPT-4 achieves only **40.9% accuracy** on clinical risk prediction because LLMs approximate arithmetic rather than compute it deterministically (AgentMD, *Nature Communications* 2025).
2. **Validated calculators are fragmented** — 2,000+ peer-reviewed scores are scattered across websites, journals, and EHRs with no unified programmatic interface.
3. **Manual data entry breaks clinical flow** — existing tools require clinicians to leave patient notes and type structured values, introducing transcription errors. LLMs can extract variables from unstructured text, but can't be trusted to compute the result.

## The Solution

CardioRiskMCP splits the work: the **LLM extracts** variables from natural language; **CardioRiskMCP computes** the exact score from published algorithms. This tool-augmented pattern raises accuracy from **40.9% to 87.7%** (AgentMD, *Nature Communications* 2025).

33 cardiovascular risk calculators — **14 with an ESC recommendation class attached to their use, 9 carrying that grade as machine-readable action data** — implemented as Pydantic-validated, deterministic MCP tools. No hallucination. No approximation.

## Overview

### Three MCP Tools

| Tool | Purpose |
|------|---------|
| `list_calculators` | Discover all available scores: description, the measures each returns, and `usage_terms` — who holds rights to that instrument and what their published terms say |
| `get_calculator_schema` | Retrieve the input and output JSON Schemas for dynamic form and parser generation, plus that calculator's `usage_terms` |
| `calculate` | Execute deterministic computation and return the result envelope |

### Who It's For

- **Researchers** — batch-score cohorts from EHR records, embed deterministic calculations in reproducible pipelines
- **Clinicians** — paste unstructured notes, get instant guideline-backed scores (works in Claude Desktop, Cursor, any MCP client)
- **Developers** — build clinical AI agents with validated, version-controlled risk scoring

---

## Quick Start

```bash
git clone https://github.com/dormosh/cardiomcp.git
cd cardiomcp
pip install -e ".[dev]"        # or: pip install .   (there is no PyPI release yet)
```

Python 3.12 or newer. Two runtime dependencies, both version-bounded: `fastmcp` and
`pydantic`. The package ships its citation data — an installed copy needs no corpus
server, no API key, and no network.

### Run the server

```bash
cardioriskmcp                    # streamable-HTTP on http://127.0.0.1:8000/mcp
cardioriskmcp --stdio            # stdio transport: no socket at all
cardioriskmcp --host 0.0.0.0 --port 8000   # deliberate exposure; read SECURITY.md first
```

`python -m cardioriskmcp.server` and `python run.py` are equivalent to the console script
and need no install. The default bind address is loopback: the server has no
authentication of its own, and exposing it is something you decide, not a default.

### Run the tests

```bash
pytest tests/ -q          # 7079 tests, no skips
```

The count is whatever `pytest` prints; trust the run over this sentence. The suite is the
contract check: the arithmetic, the envelope invariants, the citation guards that resolve
every declared guideline node against the shipped index, the rights guards, and the two
documentation guards that re-render the README's payload examples through the same
registry the server uses and re-read every [CALCULATORS.md](CALCULATORS.md) card against
the code it describes.

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs that suite on 3.12 and
3.13, then builds the wheel, installs it into a clean virtualenv **outside the repository**
and calculates a score from the installed copy — a wheel that only works inside a clone is
a release defect — and finally runs `twine check` over the metadata.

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

Install the package and spawn the console script with `--stdio`; nothing listens on a
port, and the client owns the process:

```json
{
  "mcpServers": {
    "cardioriskmcp": {
      "command": "cardioriskmcp",
      "args": ["--stdio"]
    }
  }
}
```

Without an install, the `fastmcp` CLI route still works:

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
    Oral anticoagulation should be considered (Class IIa, Level B at ≥2 for a woman);
    at ≥3 it is recommended (Class I, Level A).
    Higher is worse; the score is not time-indexed.
    Built on 7 supplied variables: age 67 years, female, hypertension and diabetes
    present, no heart failure, no stroke, TIA or thromboembolism, no vascular disease.
    Heads up: the 2024 AF guideline replaced this score with the sex-neutral
    CHA2DS2-VA, so this ladder is 2020 text.
```

That is what the envelope actually says — the agent is reading `band`, `band_scale` and `band_thresholds` from `scores[]`, not guessing, and the last two lines of the reply quote `variables[]`, the resolved-variable ledger: one entry per input the score was built on, with the value as supplied, the unit the model read it in, the value the model used, and prose saying what happened in between. All seven rows here are `supplied`, so nothing was defaulted, imputed or discarded, and the only thing the calculator decided on the caller's behalf is the sex-keyed band ladder named in `assumptions`. What the payload adds beyond the band: the two anticoagulation actions this patient's ladder crosses, each with the grade the guideline prints — `at_least: 2` is *"oral anticoagulation should be considered"*, Class IIa, Level B, and `at_least: 3` is *"oral anticoagulation is recommended"*, Class I, Level A, both from Table 29 of the 2020 AF guideline. A `ByInput` measure takes its actions from the bucket it resolved, so a woman is asked to cross 2 and 3 where a man crosses 1 and 2 (ADR-0004 known gap 2, closed). The same call also carries a standing `instrument_superseded` warning: the 2024 AF guideline replaced the score itself with the sex-neutral CHA2DS2-VA, so nothing here is wrong as 2020 text, but it is not the current instrument, and `cha2ds2_va` implements the current one. What the agent must still not assert is anything past the returned action text and grade — no drug, no dose, no monitoring interval — and the citation it reads is the name the guideline prints, not a node id. And the ledger names what the score was built on, not what the note said: it records the values the tool received and the scale it read them in, so a "hs-CRP 3.0 mg/L" extracted into an mg/dL field shows up as `3.0 mg/dL — supplied` and is catchable — visible, not corrected (ADR-0006).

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

<!-- BEGIN readme-payload-1 -->
```json
{
  "calculator_id": "cha2ds2_vasc",
  "provenance": {
    "contract_version": "1.0.0",
    "package_version": "0.3.3",
    "corpus_stamp": "esc-index/ed4c6b298d"
  },
  "guideline": {
    "episode": "ehaa612",
    "definition": "Table 8 (CHA2DS2-VASc score) of the 2020 ESC Guidelines for the diagnosis and management of atrial fibrillation",
    "bands": "Table 29 (Recommendations for the prevention of thrombo-embolic events in AF) of the 2020 ESC Guidelines for the diagnosis and management of atrial fibrillation",
    "recommendation": "Table 29 (Recommendations for the prevention of thrombo-embolic events in AF) of the 2020 ESC Guidelines for the diagnosis and management of atrial fibrillation (Class I, Level A at >=2 in men / >=3 in women; Class IIa, Level B at 1 in men / 2 in women; Class I, Level A at 0 in men / 1 in women: a low stroke risk is identified, for whom no antithrombotic therapy should be offered)",
    "primary_publication": "Lip GY, Nieuwlaat R, Pisters R, Lane DA, Crijns HJ. Refining clinical risk stratification for predicting stroke and thromboembolism in atrial fibrillation using a novel risk factor-based approach: the Euro heart survey on atrial fibrillation. Chest 2010;137(2):263-272. doi:10.1378/chest.09-1584. PMID 19762550.",
    "title": "2020 ESC Guidelines for the diagnosis and management of atrial fibrillation",
    "edition": "2020"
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
      "actions": [
        {
          "at_least": 2.0,
          "action": "oral anticoagulation should be considered to prevent thrombo-embolic events",
          "source": "Table 29 (Recommendations for the prevention of thrombo-embolic events in AF) of the 2020 ESC Guidelines for the diagnosis and management of atrial fibrillation",
          "clazz": "IIa",
          "level": "B"
        },
        {
          "at_least": 3.0,
          "action": "oral anticoagulation is recommended to prevent thrombo-embolic events",
          "source": "Table 29 (Recommendations for the prevention of thrombo-embolic events in AF) of the 2020 ESC Guidelines for the diagnosis and management of atrial fibrillation",
          "clazz": "I",
          "level": "A"
        }
      ],
      "interpretation": "CHA2DS2-VASc stroke risk points: 4.0 points \u2014 high. oral anticoagulation should be considered to prevent thrombo-embolic events; oral anticoagulation is recommended to prevent thrombo-embolic events."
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
  "warnings": [
    {
      "code": "instrument_superseded",
      "message": "CHA2DS2-VASc is the 2020 AF guideline's instrument. The 2024 AF guideline replaced it with the sex-neutral CHA2DS2-VA, dropping the sex category, so a score of 1 means the same thing for a man and a woman there while this calculator's bands still split by sex. Nothing in this result is wrong as 2020 text; it is not the current instrument. The sibling calculator `cha2ds2_va` implements the 2024 score."
    }
  ]
}
```
<!-- END readme-payload-1 -->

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

<!-- BEGIN readme-payload-2 -->
```json
{
  "calculator_id": "pah_risk_3strata",
  "provenance": {
    "contract_version": "1.0.0",
    "package_version": "0.3.3",
    "corpus_stamp": "esc-index/ed4c6b298d"
  },
  "guideline": {
    "episode": "ehac237",
    "definition": "Table 16 (Comprehensive risk assessment in pulmonary arterial hypertension (three-strata model)) of the 2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension",
    "bands": "Table 16 (Comprehensive risk assessment in pulmonary arterial hypertension (three-strata model)) of the 2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension (strata and their estimated 1-year mortality columns: low <5%, intermediate 5-20%, high >20%); the composite mean-of-grades ladder and its 1.5 / 2.5 floors are the SPAHR adaptation, not Table 16",
    "recommendation": "Figure 9 of the 2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension (Class I initial ERA + PDE5i for low or intermediate risk; Class IIa adds i.v./s.c. prostacyclin analogue at high risk; no recommendation class assigned to the score itself)",
    "primary_publication": "Kylhammar D, Kjellstr\u00f6m B, Hjalmarsson C, et al. A comprehensive risk stratification at early follow-up determines prognosis in pulmonary arterial hypertension. Eur Heart J 2018;39(47):4175-4181. doi:10.1093/eurheartj/ehx257. PMID 28575277.",
    "title": "2022 ESC/ERS Guidelines for the diagnosis and treatment of pulmonary hypertension",
    "edition": "2022"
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
<!-- END readme-payload-2 -->

Two things that example shows and the old three-field response could not. `estimated_1y_mortality_pct` is `null` with its reason in `interpretation`, because the guideline publishes an observed 1-year mortality **range** per stratum — `"5-20"`, in `audit` — rather than a point estimate, and inventing one would put a number in the payload the source does not print. And `actions: []` is not `null`: this measure has a published action ladder and a mean grade of 2.0 has crossed none of it. The ledger adds a third: the six `supplied` rows are the inputs behind the five graded Table 16 rows the mean was taken over, and each `not_supplied` row names a variable this call did not grade — an ungraded Table 16 row, or a sub-criterion of one it did — and says what the model did without it: the per-item audit ADR-0002 asked for, generated by the base for every calculator.

---

## Available Risk Calculators

The full reference is [CALCULATORS.md](CALCULATORS.md): per calculator, the development
paper with its PMID, the ESC guideline edition that stands behind it, the printed table or
figure that grades it, the class and level as printed, the band cut-offs and where they come
from, the outcome and horizon, and which inputs are required versus defaulted or imputed.
That page is pinned to the code by `tests/test_calculators_doc_agrees_with_code.py`, and
every guideline claim on it was re-read against the ESC corpus on 2026-12-24.

| Calculator | Category | Purpose | ESC Guideline | Recommendation |
|-----------|----------|---------|--------------|---------------|
| `score2` | CVD Prevention | 10-year ASCVD risk (40–69) | ESC CVD Prevention 2021 §3.2.3 + Table 5 (age-specific categories) + Table 23 | Class I, Level B (Table 23, risk estimation); risk-factor treatment IIa/C in the high band, I/C in the very-high band |
| `score2_op` | CVD Prevention | 10-year ASCVD risk (≥70) | ESC CVD Prevention 2021 §3.2.3 + Table 5 + Table 23 | Class I, Level B (Table 23); the same graded treatment actions as `score2` |
| `score2_diabetes` | CVD Prevention | 10-year ASCVD risk in T2DM | ESC Diabetes 2023 §4.1.2 + Table 7; Table 12 (the live 'What to do' row, not the 2023 change table); CKD 2026 Recommendation Table 7 | Class I, Level B. The guideline's population is T2DM aged 40–69; the inputs accept 18–69, and a call below 40 carries `extrapolated_predictor` |
| `score2_hf` | CVD Prevention | 10-year & 30-year incident heart failure risk (40–84) | ESC HF 2026 §4.1.2; CKD 2026 Table 4 | Referenced (no class assigned) |
| `smart` | CVD Prevention (Secondary) | Residual 10-year CVD risk in stable ASCVD | ESC CVD Prevention 2021 §3.2.3 | Referenced (no class assigned) |
| `smart2` | CVD Prevention (Secondary) | Recurrent event risk in established CAD | CKD 2026 Table 4 + Recommendation Table 7 | Class I, Level B |
| `smart2_hf` | CVD Prevention (Secondary) | Incident heart failure risk in established ASCVD | ESC HF 2026 §4.1.2; CKD 2026 Table 4 | Referenced (no class assigned) |
| `life_hf` | Heart Failure (Established) | Any-year & lifetime risk of HF hospitalization or death, and of all-cause death, in HFrEF (≤40%) | ESC HF 2026 §4.3 | Referenced (no class assigned) |
| `life_preserved` | Heart Failure (Established) | Any-year & lifetime risk of HF hospitalization or CV death in HFpEF (LVEF ≥ 50%) | ESC HF 2026 §4.3; CKD 2026 Table 4 | Referenced (no class assigned) |
| `prevent_cvd_base10y` | CVD Prevention | 10-year multi-outcome CVD risk | AHA/ACC PREVENT; ESC HF 2026 §4.1.2 names PREVENT-HF, which is a different instrument | Referenced (no ESC band ladder; 3 / 5 / 10% floors are AHA/ACC's own) |
| `framingham_hard_chd` | CVD Prevention | 10-year hard CHD risk | Not graded by ESC; mentioned in ESC PAD 2024 §4.2 and ESC/ESH Hypertension 2018 §8.1.2 | — (bands are NCEP ATP III's, not ESC's) |
| `qrisk3` | CVD Prevention | 10-year CVD risk (UK) | NICE; ESC CVD Prevention 2021 §3.3.2 cites QRISK3's data without adopting its bands (Table 5 is SCORE2's) | — |
| `cha2ds2_va` | Arrhythmia | Stroke risk in AF (sex-neutral) | ESC AF 2024 Table 10; Recommendation Table 6 | Class I, Level C at ≥2; Class IIa at 1 |
| `cha2ds2_vasc` | Arrhythmia | Stroke risk in AF (with sex) | ESC AF 2020 Table 8 + Table 29 | Class I, Level A at ≥2 in men / ≥3 in women; Class IIa, Level B at 1 / 2. The 2024 guideline replaced the instrument with `cha2ds2_va`, so every call carries `instrument_superseded` |
| `has_bled` | Arrhythmia | Bleeding risk in AF on OAC | Component table is ESC AF 2020 Table 10; ESC AF 2024 §10.1.2 recommends no specific bleeding score (Recommendation Table 12) | Class I, Level B (2020 Table 29) / not recommended (2024 Recommendation Table 12). No node prints this ladder as categories: 2 and 5 are printed nowhere as band floors, and the ≥3 that two episodes do print is an ungraded high-bleeding cut; the 0–2 low boundary also contradicts this ladder's 0–1 — disclosed on every call |
| `grace2` | Acute Cardiovascular Care | ACS risk stratification | ESC ACS 2023 §8.2.2 + Table 5 (2023 column) + Figure 8 | no class for the score; Class IIa, Level A at GRACE >140 for the invasive strategy |
| `dapt` | Acute Cardiovascular Care | DAPT benefit vs risk post-ACS | ESC DAPT focused update 2017 §3.5 — the ≥2 / <2 split is prose there; Table 3 names both scores but only the PRECISE-DAPT column is machine-readable | Class IIb, Level A (2017 Table 7) |
| `precise_dapt` | Acute Cardiovascular Care | Bleeding risk on DAPT post-PCI | ESC DAPT focused update 2017 Table 3 + Table 7 | Class IIb, Level A (2017 Table 7) |
| `euroscore_ii` | Acute Cardiovascular Care | Perioperative mortality (cardiac surgery) | ESC VHD 2025 §5.2; Recommendation Table 4 footnote ᴅ; the 2021 editions (2021 VHD Table 4 column, 2021 VHD Figure 4, 2021 HF §12.3.1) | no class for the score. `<4%` is the only cut-off the live 2025 text prints, as a ceiling; `>8%` and `<4%` were printed jointly for "STS-PROM/EuroSCORE II" in the 2021 editions, since superseded, and only the intermediate 4–8% tier is STS-PROM's alone; no node prints this ladder's 8.01, and no established EuroSCORE II cut-offs exist — disclosed on every call |
| `rcri` | Perioperative Risk | 30-day MI / cardiac arrest / death after non-cardiac surgery | ESC Non-cardiac Surgery 2022 (Table 6) | Class I, Level B (pre-operative risk assessment) |
| `pesi` | Acute Cardiovascular Care | Risk stratification in acute PE | ESC PE 2019 Table 7 + Table 18 | Class IIa, Level B |
| `spesi` | Acute Cardiovascular Care | Simplified PE risk stratification | ESC PE 2019 Table 7 + Table 18 | Class IIa, Level B |
| `geneva` | Acute Cardiovascular Care | Pre-test probability of PE in suspected PE (original + simplified) | ESC PE 2019 Table 5 + Table 17 | Class I, Level A (diagnostic strategy rests on a validated prediction rule) |
| `pah_risk_3strata` | Pulmonary Hypertension | Baseline 1-year mortality risk, ESC/ERS three-strata model | ESC/ERS PAH 2022 Table 16 + Figure 9 | Recommended at diagnosis (no class assigned to the score) |
| `pah_risk_4strata` | Pulmonary Hypertension | Follow-up risk, ESC/ERS four-strata model (COMPERA 2.0) | ESC/ERS PAH 2022 Table 18 + Figure 9 | Recommended at follow-up (no class assigned to the score) |
| `reveal2` | Pulmonary Hypertension | Comprehensive PAH risk stratification | ESC/ERS PAH 2022 §6.2.7; the ≥8 / ≥11 transplant-referral triggers are Table 20's | Referenced (no class assigned) |
| `reveal2_lite` | Pulmonary Hypertension | Non-invasive PAH risk | ESC/ERS PAH 2022 §6.2.7 | Referenced (no class assigned) |
| `hcm_risk_scd` | Inherited Cardiomyopathies | SCD risk in HCM (≥16) | ESC Cardiomyopathies 2023 Figure 16 + Recommendation Table 23; ESC VA/SCD 2022 Recommendation Table 30 | Class IIb at ≥4 to <6%, Class IIa at ≥6% (the figure prints no levels; VA/SCD Recommendation Table 30 prints them: IIa/B at ≥6%, IIb/B at ≥4 to <6%) |
| `lmna_risk_vta` | Inherited Cardiomyopathies | VTA risk in LMNA carriers | ESC Cardiomyopathies 2023 Table 21 + Figure 17 (the DCM/NDLVC ICD flow chart §7.3.5 points at); Recommendation Table 26 | Class IIa, Level C for ICD; **bands withheld** — ESC names no VTA-risk ladder, so the call returns `no_published_risk_categories` |
| `pln_risk` | Inherited Cardiomyopathies | Sustained VA risk in PLN p.Arg14del | ESC Cardiomyopathies 2023 Table 21 + Figure 17; Recommendation Table 26 | Class IIa, Level C for ICD; **bands withheld**, same reason |
| `lqts_diagnostic_score` | Inherited Arrhythmias | Diagnostic probability of long QT syndrome (not a risk score) | ESC VA/SCD 2022 §7.2.2 + Table 10 + Recommendation Table 41 | Class I, Level C — a score >3 establishes the diagnosis; the ≤1 and 1.5 rungs come from the 1993 scale, not from ESC |
| `duke_treadmill` | Exercise Testing | High adverse-event risk from exercise ECG | ESC CCS 2024 Recommendation Table 14 | Class I, Level B (−10 floor only; +5 is external) |
| `khorana` | Cancer-Associated Thrombosis | VTE risk in cancer on chemotherapy | ESC Cardio-Oncology 2022 §6.6.4 names the **≥2** group as high-risk ambulatory patients; the five components come from ASCO/ISTH, which ESC does not reproduce | no class: §6.6.4 offers apixaban 2.5 mg to that group without grading it |

Detailed guideline references per calculator live in the payload itself — `guideline.title`,
`guideline.edition`, each citation rendered as the name the guideline prints, plus `audit`
— and every one of them is pinned to the code by the test suite rather than by a document
that could age.

To add or change a calculator, read [CONTRIBUTING.md](CONTRIBUTING.md): the citation rules,
the regenerate-then-test commands, and what will not be merged. The design records (ADRs)
and the grounding audits are kept in git history, not in the tree:
`git show v0.3.0:docs/adr/README.md`, `git ls-tree -r --name-only v0.3.0 -- docs`.

---

## Privacy & Security

- **Local execution** — all calculations run on your machine; the default bind address is
  loopback, and `--stdio` opens no socket at all
- **No PII storage** — CardioRiskMCP is stateless: no database, no files, no log of the
  parameters it is handed
- **No outbound calls** — the citation data ships inside the package
- **No API keys** — zero credentials to manage
- **No authentication** — the server has none. If you bind it to a routable address, put
  a proxy with TLS and authentication in front, and treat every request payload as
  identifiable health data: whatever you put in front of this tool may keep it.
  See [SECURITY.md](SECURITY.md).

Anything you pass to `calculate` is patient-shaped data. Send the minimum a score needs:
integer age rather than date of birth, a range rather than an exact measurement where the
score accepts one.

---

## Provenance: what produced this number

Every payload carries a `provenance` block:

```json
"provenance": {
  "contract_version": "1.0.0",
  "package_version": "0.3.4",
  "corpus_stamp": "esc-index/ed4c6b298d"
}
```

`contract_version` is the version of the envelope contract itself — it moves when a
field is added or a field's meaning changes, so a consumer that pinned something can
tell when to re-read. `package_version` is the release. `corpus_stamp` is the digest of
the guideline index the citations in this payload resolved against, recorded in
[CHANGELOG.md](CHANGELOG.md) beside the release that first stamped it, so a result stored
today can be re-interpreted in three years without guessing which edition of which table
produced it. Payloads from before 0.3.0 have no `provenance` field; read that as contract
version 0.

Alongside it, `guideline.edition` names the edition a *citation* belongs to — "2017" for
a focused update, "2024" for current AF text — and `warnings[]` says when the instrument
is superseded, when the corpus itself disagrees with this ladder, or when the caller is
outside the population a guideline studied.

## Failure, as data

`calculate` and `get_calculator_schema` do not throw at you; they answer with a payload:

```json
{
  "ok": false,
  "error": {
    "code": "invalid_input",
    "calculator_id": "cha2ds2_vasc",
    "requested": "cha2ds2_vasc",
    "errors": [
      {"field": "sex", "type": "missing", "message": "Field required"},
      {"field": "systolic_bp", "type": "extra_forbidden", "message": "Extra inputs are not permitted"}
    ]
  }
}
```

Four codes: `unknown_calculator` and `invalid_input` are the caller's, and name the
offending fields; `calculator_defect` and `internal_error` are ours. The Python API
raises matching classes from `cardioriskmcp/core/errors.py`, all of them `ValueError`
subclasses, with the same payload on `.details`. An unknown parameter key is an error,
never a quiet omission — a score computed without a variable the caller believes it
supplied is the failure mode this tool cannot have.

## Rights: what the MIT licence does not cover

`LICENSE` is MIT, and it covers this project's code, tests and documentation. It cannot
cover the instruments: `QRISK®`, `EuroSCORE II`, `PREVENT™`, `SCORE2` and `HeartScore®`
are trademarks or licensed products of other bodies, several derivation articles are not
open access, and every calculator that declares a guideline edition cites ESC material
whose terms read "personal and educational use only. No commercial use is authorised."

So `list_calculators` and `get_calculator_schema` return a `usage_terms` block per
calculator — status (`licence_required`, `ask_first`, `attribution_only`,
`no_terms_found`), the rights holder, the sentence their source states, the URL, and the
date it was read — and
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) is the long form, including what this
repository deliberately does **not** redistribute. Read it before you ship anything
beyond your own research.

---

## Medical Disclaimer

CardioRiskMCP is for informational and research purposes only. It is **not** intended for direct clinical decision-making without review by a qualified healthcare professional. Scores should always be interpreted in the full clinical context.

---

## License

[MIT License](LICENSE) — this project's code, tests and documentation.

That grant does not extend to the instruments or the guideline material referenced here.
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) records, per calculator, who holds
rights, what their published terms say, and which files this repository deliberately
does not redistribute. Trademarks (`QRISK®`, `EuroSCORE`/`EuroSCORE II`, `HeartScore®`,
`PREVENT™`, `SCORE2`) are named descriptively to identify the scores implemented; this
project is not affiliated with or endorsed by the ESC, AHA, ERS, EACTS, the QRISK team,
Royal Papworth Hospital, or the Framingham Heart Study.

## Governance and history

- [CHANGELOG.md](CHANGELOG.md) — releases, and every change that moves a band or a grade
- [CONTRIBUTING.md](CONTRIBUTING.md) — the citation rules, the guards, and how to add a calculator
- [SECURITY.md](SECURITY.md) — supported versions, the threat model, private reporting
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- Design records and audit trail — the ADRs, the 33 per-calculator grounding audits, the
  calculator matrix and the guideline-node evidence snapshot were taken out of the tree on
  2026-12-24 and are complete at tag `v0.3.0`:
  `git show v0.3.0:docs/adr/README.md`, `git ls-tree -r --name-only v0.3.0 -- docs`
