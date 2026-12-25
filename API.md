# API reference

Three MCP tools, one result envelope, one failure shape. A block between
`<!-- BEGIN … -->` / `<!-- END … -->` markers is re-rendered from a live call by
`tests/test_payload_examples_agree_with_code.py` and compared byte for byte, so it cannot
fall behind the code without failing the build. Refresh them with
`python tests/test_payload_examples_agree_with_code.py --refresh`; never paste a payload
into a marked block by hand. Unmarked blocks are hand-written abbreviations of that shape,
labelled as such where they appear.

## The tools

| Tool | Arguments | Returns |
|---|---|---|
| `list_calculators` | none | `calculators[]`: each with `id`, `description`, `measure_keys`, `measures` (key, label, unit, horizon per measure) and `usage_terms` |
| `get_calculator_schema` | `calculator_id` | `input` (JSON Schema for the parameters), `output` (the envelope schema with its `$defs`, plus the declared measure keys), `usage_terms`; an unknown id answers with an error payload |
| `calculate` | `calculator_id`, `parameters` | the result envelope, or an error payload |

`usage_terms` is machine-readable rights data, not a footnote:

- `instrument` — `status` (`licence_required`, `ask_first`, `attribution_only`,
  `no_terms_found`), `holder`, `note`, `source_url`, `trademark`, `accessed`.
- `guideline_terms` — present for any module that declares an ESC guideline edition,
  stating that ESC guideline material is published for personal and educational use only.

Both are derived from `cardioriskmcp/core/usage_terms.py`; [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md)
is the long form. A caller choosing a calculator for anything beyond personal or academic
use reads this field first.

The input schema sets `additionalProperties: false` and carries units, ranges and enums per
field, so a client can generate a form and a parser from it. An unknown parameter key is
rejected, never quietly dropped: a score computed without a variable the caller believes it
supplied is the failure mode this interface refuses to have.

Over `tools/list` the three tools advertise an open object as their output schema — the
envelope is described by `get_calculator_schema` and by this document, not by the transport.

## Calling `calculate`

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

## The result envelope

Every calculator returns the same shape, defined in `cardioriskmcp/core/envelope.py` (fields
elided — the next section shows a real one):

```json
{
  "calculator_id": "cha2ds2_vasc",
  "provenance": {},
  "guideline": {},
  "headline": "stroke_risk_points",
  "scores": [],
  "variables": [],
  "audit": null,
  "assumptions": [],
  "warnings": []
}
```

| Field | What it carries |
|---|---|
| `calculator_id` | echoed back, so a batch of results can be joined to the calls that produced them |
| `provenance` | `contract_version`, `package_version`, `corpus_stamp` — which contract, release and guideline index produced this payload |
| `guideline` | `episode`, `definition`, `bands`, `recommendation`, `primary_publication`, `title`, `edition`. Every field is optional: a score with no ESC anchor carries `primary_publication` and a `no_esc_anchor` warning instead. Citations are rendered as the name the guideline prints, never as a node id |
| `headline` | the key in `scores[]` to read first. Array position carries no meaning |
| `scores[]` | one entry per declared measure, each self-describing: `key`, `label`, `value`, `unit`, `direction`, `horizon`, `outcome`, the band triple `band` / `band_scale` / `band_thresholds`, `actions[]`, `interpretation` |
| `variables[]` | the resolved-variable ledger: one row per input field this call read |
| `audit` | calculator-specific typed grading detail, or `null` |
| `assumptions[]` | what the calculator decided on the caller's behalf |
| `warnings[]` | disclosures about how the result may be used |

`band_scale` is ordered by ascending value, so `band_thresholds[i]` is the inclusive floor of
`band_scale[i + 1]`, and `direction` says whether a higher value is worse or better.
`actions[]` entries carry `at_least`, the action, the `source` that prints it, and the
`clazz` / `level` exactly as that source prints them — a bare class with no level is what an
algorithm figure states, and a level with no class is rejected by the contract.

## The envelope in full

The call above, as the server answers it. This one envelope carries the surface a reader has
to understand: a banded points measure, two crossed graded actions, a sex-keyed ladder
disclosed as an assumption, seven supplied inputs, and the standing warning that the
instrument is no longer the guideline's chosen one.

<!-- BEGIN api-payload-1 -->
```json
{
  "calculator_id": "cha2ds2_vasc",
  "provenance": {
    "contract_version": "1.0.0",
    "package_version": "0.3.4",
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
<!-- END api-payload-1 -->

4.0 points resolves to `high`; both the `at_least: 2.0` (Class IIa, Level B) and the
`at_least: 3.0` (Class I, Level A) rungs of the female ladder apply, and the choice of that
ladder is stated in `assumptions` rather than left for the caller to infer. Those grades are
2020 AF guideline text — `warnings[0]` says the 2024 guideline replaced the instrument with
the sex-neutral CHA2DS2-VA, implemented as `cha2ds2_va`.

## Partial inputs

Most calculators accept a subset of their published variables: `pah_risk_3strata` (the 2022
ESC/ERS three-strata model) grades whatever it is given and averages the Table 16 rows it
could grade.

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

That call returns three things a complete call does not, and the contract treats each as a
first-class fact rather than an absence:

- a `variables[]` row per ungraded input with `state: "not_supplied"`, its `derivation`
  naming which row or sub-criterion the omission left out of the mean;
- a measure whose `value` is `null` because the source publishes a per-stratum mortality
  **range** rather than a point estimate, with that reason stated in `interpretation` — a
  null value with no stated reason is rejected by the contract;
- an `audit` object carrying the grading detail behind the composite (the total, the grade of
  each row that was graded, and the published mortality range) where a calculator has such
  detail to report.

`tests/test_pah_risk_3strata.py` pins those behaviours against the model; the ledger and
audit shapes are the general rule, not this calculator's quirk.

## `null`, empty array, and a missing input

| Shape | Meaning |
|---|---|
| `value: null` with an `interpretation` naming the reason | the measure is unavailable. A null value with no stated reason is a contract error, so the reason is always present |
| `actions: []` | the measure has a published action ladder and this result crossed none of it |
| `actions: null` | no action ladder is published for this measure |
| `band`, `band_scale`, `band_thresholds` all `null` | no published categories, or banding does not apply. The triple is always populated together — a half-filled ladder is a contract error |
| `audit: null` | the calculator has no grading detail to add beyond the ledger |
| `assumptions: []`, `warnings: []` | the lists are always present; empty means there was nothing to disclose |
| `variables[].value: null` with `state: "not_supplied"` | the caller did not supply this field; `derivation` says what that changed |

## Variable states

Every row: `field`, `label`, `state`, `value` (as the caller supplied it), `unit`,
`used_value` (in the scale the equations consume), `used_unit`, and `derivation` — prose
saying what happened in between. The `state` vocabulary is closed
(`cardioriskmcp/core/envelope.py`):

| State | Meaning |
|---|---|
| `supplied` | the caller's value, used as given |
| `defaulted` | not supplied; a default moved the result |
| `imputed` | not supplied; the model chose a value, and `derivation` names the cohort or rule it came from |
| `not_supplied` | not supplied and not used; the row says what the model graded without it |
| `ignored` | supplied and then discarded, so the contract requires a non-null `value` and a null `used_value` — the discarded number is the point |

A number the calculator chose is never silent, and a number it threw away is never invisible.
Both matter to whoever decides whether the extraction was right.

## Assumptions

Closed vocabulary, one entry per decision:

| Kind | What it discloses |
|---|---|
| `ladder_selected` | a context-keyed ladder picked a bucket from a field the caller did supply (the `cha2ds2_vasc` sex ladder above) |
| `defaulted_selector` | a selector was not supplied and its default changed something |
| `result_clamped` | the computed result was clamped to the instrument's published range |
| `applied_factor` | an arithmetic factor was applied to a measure |

## Warnings

Each is `{code, message}`. The codes are a closed vocabulary registered in
`cardioriskmcp/core/warning_codes.py`, which states what each means; a calculator may not
invent one. Those a reader is most likely to meet:

- `instrument_superseded` — a later guideline edition replaced this instrument with a
  different one. Nothing here is wrong as older text; it is not the current instrument.
- `recommendation_superseded` — two editions grade the same use of the same instrument
  differently, and the later one withdraws the earlier one.
- `no_published_risk_categories` — the measure comes back with a null band triple because no
  source publishes a ladder for it. `lmna_risk_vta` and `pln_risk` carry it for exactly that
  reason: ESC names a class for the ICD decision and no ventricular-arrhythmia ladder.
- `key_variables_not_graded` — a graded tool was scored without the variables its source
  singles out as the strongest predictors.
- `guideline_gap`, `cut_off_provenance`, `measurement_convention_assumed`,
  `boundary_is_exclusive`, `saturation_risk` — source, cut-off and measurement
  qualifications, each named in the message.

A warning is part of the result. Suppressing one is a defect, not a fix.

## Provenance and contract versioning

```json
{
  "provenance": {
    "contract_version": "1.0.0",
    "package_version": "0.3.4",
    "corpus_stamp": "esc-index/ed4c6b298d"
  }
}
```

- `contract_version` is the version of the envelope contract itself. It moves when a field is
  added or a field's meaning changes, so a consumer that pinned something can tell when to
  re-read. A payload with no `provenance` field (any release before 0.3.0) predates the
  stamping and reads as version 0.
- `package_version` is the release that computed the number.
- `corpus_stamp` is the digest of the citation index the citations in this payload resolved
  against. Its source of truth is the `SNAPSHOT` table in
  `cardioriskmcp/core/citation_index.py`, and `tests/test_core_errors.py` fails if a
  payload's stamp ever disagrees with it; the release that first moved the stamp is named in
  that release's notes.

`guideline.edition` is a different fact: the edition a *citation* belongs to, not the
snapshot it resolved against. A result stored today can be re-interpreted in three years
without guessing which edition of which table produced it.

## Errors

`calculate` and `get_calculator_schema` do not throw at a caller; they answer with a payload
it can branch on. This is the live response to `{"age": 67, "systolic_bp": 140}` against
`cha2ds2_vasc` — six missing required fields and one field that does not exist on this
calculator, reported in one reply:

<!-- BEGIN api-error-invalid-input -->
```json
{
  "ok": false,
  "error": {
    "code": "invalid_input",
    "calculator_id": "cha2ds2_vasc",
    "requested": "cha2ds2_vasc",
    "errors": [
      {
        "field": "sex",
        "type": "missing",
        "message": "Field required"
      },
      {
        "field": "congestive_heart_failure",
        "type": "missing",
        "message": "Field required"
      },
      {
        "field": "hypertension",
        "type": "missing",
        "message": "Field required"
      },
      {
        "field": "diabetes",
        "type": "missing",
        "message": "Field required"
      },
      {
        "field": "stroke_tia_thromboembolism",
        "type": "missing",
        "message": "Field required"
      },
      {
        "field": "vascular_disease",
        "type": "missing",
        "message": "Field required"
      },
      {
        "field": "systolic_bp",
        "type": "extra_forbidden",
        "message": "Extra inputs are not permitted"
      }
    ]
  }
}
```
<!-- END api-error-invalid-input -->

| Code | Whose problem | `error` fields |
|---|---|---|
| `unknown_calculator` | caller | `requested`, `known_count`, `known_sample` — a sample of twelve ids; the full set is `list_calculators`' job |
| `invalid_input` | caller | `requested`, `errors[]` with `field`, `type`, `message` |
| `calculator_defect` | this package | `requested`, `reason` — a calculator module broke the result contract |
| `internal_error` | this package | `requested`, `reason` |

The Python API raises matching classes from `cardioriskmcp/core/errors.py` — all of them
`ValueError` subclasses — with the same payload on `.details`.
