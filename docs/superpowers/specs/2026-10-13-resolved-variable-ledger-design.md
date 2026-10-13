# Resolved-Variable Ledger — design

**Date**: 2026-10-13
**Status**: approved for planning
**Related**: ADR-0004 (result envelope assembled by `BaseCalculator`), ADR-0002 (per-variable breakdown, superseded but its Context still holds), `docs/superpowers/specs/2026-10-10-result-contract-standardization-design.md` §9 (assumptions and warnings), `core/envelope.py`, `core/base.py`

## 1. Intent and the why

CardioRiskMCP splits the work: an LLM extracts variables from a ward note, the server computes the score. The second half is deterministic and auditable. The first half is neither, and today nothing in the response lets a clinician check it.

A `calculate` response carries `scores[]`, `guideline`, `assumptions[]`, `warnings[]` and, for 8 of 33 calculators, an `audit` payload. **It never states what went in.** The clinician sees `4.0 points — high` and has to trust that the agent read the note correctly, and that the server read the value the same way.

The failure is not hypothetical. `smart` takes `hscrp` in **mg/dL**, bounded `0.01–50.0`. Most laboratories report hs-CRP in **mg/L**. A note says "hs-CRP 3.0 mg/L", the agent passes `3.0`, the value is inside the bounds so validation is silent, and the model reads it as 3.0 mg/dL — a tenfold overstatement of an inflammatory marker that feeds the risk equation directly. `life_preserved` takes `hemoglobin_mmol_l`; a US note says "Hgb 9.0 g/dL", an agent passes `9.0`, the model reads 9.0 mmol/L ≈ 14.5 g/dL — not anaemic at all — and the haemoglobin term flips sign.

Neither case involves a conversion. The model does nothing to the number; it simply reads it in a scale the caller did not intend. **The ledger's job is to put that scale on the screen.** `hs-CRP — 3.0 mg/dL — supplied` is enough for a clinician who knows the lab reported mg/L to stop. It is the visibility of what the tool computed on, not a claim about the arithmetic that followed, that closes the gap.

Where a conversion *does* happen — PREVENT divides cholesterol by 38.67 to reach the mmol/L scale its equations want — the number the model used is a second number the clinician cannot currently see, and the ledger states it too.

So: **every `calculate` response gains a complete, uniform record of the variables the score was built on** — what was supplied, in what unit, what the model used, and where each value came from.

This is a trust feature. Its purpose is to let a clinician catch an extraction error before it becomes a clinical decision.

## 2. Goals, non-goals, anti-goals

### Goals

- G1. Every supplied input appears in the response, with the value as supplied and the value the model used.
- G2. Every **unit conversion** between the two is stated. (Scope set by the partner: unit conversion only — see N1.)
- G3. Every value the model read but discarded is stated **as data**, so a wrong extraction is catchable even when it changed nothing.
- G4. Uniform across all 33 calculators, generated centrally wherever possible, so the shape cannot drift per calculator.
- G5. Machine-readable numbers and human-quotable prose in the same entry, so an agent can relay it without reformatting.
- G6. Structurally enforced completeness: a calculator cannot produce a response with a hole in it.

### Non-goals

- **N1. Downstream arithmetic transformations.** Centring, scaling, log transforms and squared terms — PREVENT's `(hdl/38.67 − 1.3)/0.3`, SCORE2's centred predictors, `framingham_hard_chd`'s `ln(total_cholesterol)`, the squared and interacted terms in `smart2_hf`, `life_hf` and `life_preserved` — are **out of scope**. The partner chose the narrow reading explicitly. Roughly 13 regression calculators apply such transformations; none of them contributes a `derivation` entry for them. The `derivation` prose may *name* a downstream transform in passing, but no entry value represents one.
- **N2. Per-item point contributions** ("age contributed 2 points"). Deferred. Geneva already carries `audit.item_points` for one calculator; generalising it is a separate feature. The entry shape leaves room for it as one added field, not a restructuring.
- **N3. Catching implausible values.** A plausibility check on `hscrp: 3.0` (is this mg/L by mistake?) is a different feature with its own design problem — expected ranges per unit per analyte. The ledger makes the error *visible*; it does not prevent it. Follow-on, and the most valuable one.
- **N4. Input unit vocabulary unification.** Already parked separately by the 2026-10-10 design, decision 15. Unchanged.
- **N5. Rendering.** No UI. The response is JSON; how a client displays it is the client's business.

### Anti-goals

- A ledger that reads "these are the variables behind this score" but presents a value that changed nothing as though it counted.
- A ledger that is complete for some calculators and partial for others, because a clinician cannot tell which they are holding.
- Two places stating the same fact in two formats, free to disagree.

## 3. What exists today, and what changes

`assumptions[]` is the closest current mechanism. `AssumptionKind` is `defaulted_selector | imputed_input | model_capped_value | result_clamped | applied_factor | unit_interpreted | ladder_selected`.

Three of those kinds are about a **variable's provenance** and move into the ledger:

| Kind | Today | Why it moves |
|---|---|---|
| `imputed_input` | SCORE2-HF's HbA1c and age-at-diagnosis at cohort medians (`score2_hf.py:750`) | A value the model chose for an absent input is a ledger fact. |
| `unit_interpreted` | **one site in the whole codebase** — `prevent_cvd_base10y._chol_unit_assumptions` (`:506-518`) | A subset of what the ledger states. |
| `model_capped_value` | **one site** — `hcm_risk_scd` caps `max_wall_thickness` at 35 mm before the model runs (`:272`) | The cap is on an *input*, so `used_value` must be 35; leaving the kind in place would state one fact twice. |

**All three are retired from `AssumptionKind`.** No backward compatibility, no aliases — consistent with the 2026-10-10 design's decision 11 ("clean break, no aliases").

`defaulted_selector`, `ladder_selected`, `result_clamped` and `applied_factor` stay: they are about the *result* — a selector, a resolved band ladder, a clamped measure, a factor applied to an output — not about where an input value came from.

The same three strings are also registered **warning codes** (`warning_codes.py:17-19`), and two are emitted today: `score2_hf.py:788` and `smart2_hf.py:954` print the imputed values in prose. **Those codes are retired too**, for the same reason — the ledger will state the same numbers. This amends ADR-0004's standing invariant that every row of the 2026-10-10 §9.3 disclosure catalogue produces an `Assumption` or a `Warning`; the amended rule is "an `Assumption`, a `Warning`, **or a ledger entry**". The catalogue rows for those three disclosures are re-pointed at the ledger.

`predictor_ignored` stays a warning code, but stops being hand-written prose. See §5.

## 4. The contract

### 4.1 New envelope field

`RiskResult` gains:

```python
variables: list[Variable] = Field(min_length=1)
```

Required, not optional, and not behind a flag. The whole point is that the clinician can see what the tool computed on; an opt-in means the default path stays blind, and the party deciding whether to opt in is the same agent that may have extracted the values wrongly. Cost is accepted — see §7.

### 4.2 Entry shape

```python
VariableState = Literal["supplied", "defaulted", "imputed", "not_supplied", "ignored"]

class Variable(BaseModel):
    field: str                 # exact input-model field name
    label: str                 # human-readable, from the field's pydantic `title`
    state: VariableState
    value: Any                 # as the caller supplied it, raw; null when not supplied
    unit: str | None           # as supplied; a member of INPUT_UNITS, or null for
                               # non-quantities (booleans, enums, selectors)
    used_value: Any            # the quantity in the scale the model's equations use
    used_unit: str | None      # the unit `used_value` is expressed in
    derivation: str | None     # prose: what happened between `value` and `used_value`
```

Numbers stay structured, the reason stays prose — the house pattern already set by `Warning` (`code` + `message`) and `Action` (`at_least` + `action`).

Rules:

- When nothing was rescaled, `used_value` **repeats** `value` and `used_unit` repeats `unit`. `derivation` is null only when `used_value` equals the *validated* value of the field and `state` is `supplied`. For `defaulted`, `imputed` and `ignored`, `derivation` is always non-null prose: those states are exactly the cases where the model has something to explain.
- `state: supplied` — the caller set the field and the model read it. `defaulted` — the field has a model default and the caller left it unset. `imputed` — the model chose a value from published cohort statistics because the input was absent. `not_supplied` — absent, and the calculator declared it a candidate for this call (§6.2). `ignored` — supplied, read by the model's input handling, and then discarded (§5).
- `used_value` is **the supplied quantity expressed in the scale the model's equations use**, not an intermediate term of the equation. PREVENT computes `(total_c − hdl_c)/38.67` and never computes `total_c/38.67`; the ledger still reports `total_c` in mmol/L, because that is the quantity the caller gave and the scale the model consumed it in. It never reports a centred or scaled value — that is N1.
- `value` is the **raw** caller input, before normalisation. The feature exists to surface what the agent actually sent, so `"M"` is shown as `"M"`. Normalisation coercions that do not change meaning — case folding, whitespace, enum aliases (`normalize_sex`, `_normalize_surgery_category`, `_normalize_stratum_grade`) — are **not** derivations and get no prose. This means `_assemble` must receive the raw `input_data` alongside `validated`; see §6.1.
- An explicit `null` for an optional field is treated as **not supplied**, not as `supplied` with a null value. `model_fields_set` includes such a field, and passing `{"diabetes": false, "age_diabetes_diagnosis": null}` is a legitimate, already-tested call shape (`test_score2_diabetes.py:128`); it must not become a contract error.
- `value` and `used_value` are `Any`, not `float`: inputs include booleans, ints and enum-valued strings.
- `unit` and `used_unit` are the *input* unit vocabulary (`core/input_units.py`), not the output `Unit` Literal in `core/envelope.py`. The two vocabularies do not merge — that distinction is already drawn in `input_units.py`.
- `used_value` for a converted quantity is rounded to **3 decimal places**, and the `derivation` prose always states the factor, so the clinician can redo the arithmetic.

### 4.3 Worked examples

The `label` values below are what the shipped field `title`s render — the row's label is
`field.title or field name`, so where this draft's illustrative labels and the code
disagree, **the code's title is authoritative** and the examples are corrected to it.
For SMART2-HF that is "C-reactive protein", not "High-sensitivity C-reactive protein":
the model's published predictor is CRP in mg/L, the field description says "C-reactive
protein in mg/L", and calling it high-sensitivity would assert an assay the input model
never claims. (For `smart`, whose title follows its own description, the label is
"hs-CRP" — that model does specify the high-sensitivity assay, in mg/dL.)

`prevent_cvd_base10y`, called with `total_c: 220`, `hdl_c: 45`, no `chol_unit`:

```json
{ "field": "total_c", "label": "Total cholesterol",
  "state": "supplied",
  "value": 220, "unit": "mg/dL",
  "used_value": 5.689, "used_unit": "mmol/L",
  "derivation": "divided by 38.67 to reach the mmol/L scale the PREVENT equations use; the equations then centre and scale this term" }
```

`score2_hf`, diabetic, HbA1c absent from the note:

```json
{ "field": "hba1c", "label": "HbA1c",
  "state": "imputed",
  "value": null, "unit": "mmol/mol",
  "used_value": 51, "used_unit": "mmol/mol",
  "derivation": "not supplied; imputed at the derivation-cohort median for men" }
```

`smart2_hf`, hsCRP left out. The default *is* the model's centring value, so the term contributes exactly zero — a fact the retired `imputed_input` warning used to carry in prose and the ledger now carries here:

```json
{ "field": "hscrp", "label": "C-reactive protein",
  "state": "defaulted",
  "value": null, "unit": "mg/L",
  "used_value": 2.0, "used_unit": "mg/L",
  "derivation": "not supplied; defaulted to 2.0 mg/L, the model's own centring value, so the CRP term contributes zero to the linear predictor" }
```

`rcri`, creatinine in µmol/L. No conversion of the value happens — the threshold is expressed in the caller's unit — so `used_value` repeats `value` and `derivation` is null. The threshold comparison is a measure-level fact, not a variable-level one, and stays where it is.

`pah_risk_3strata`, both peak VO₂ forms supplied:

```json
{ "field": "peak_vo2_pct_predicted", "label": "CPET peak VO2 percent predicted",
  "state": "ignored",
  "value": 60, "unit": "percent",
  "used_value": null, "used_unit": null,
  "derivation": "not used: Table 16 counts peak VO2 once, and peak_vo2_ml_kg_min was supplied" }
```

`smart`, the failure this feature exists for. Nothing was converted, so nothing is derived — and that is the point. The scale is now on the screen:

```json
{ "field": "hscrp", "label": "hs-CRP",
  "state": "supplied",
  "value": 3.0, "unit": "mg/dL",
  "used_value": 3.0, "used_unit": "mg/dL",
  "derivation": null }
```

## 5. Ignored inputs

Some calculators read a field in one branch and not in another. SCORE2-HF ignores `hba1c` and `age_at_diabetes_diagnosis` when `diabetes` is false. PAH-3strata ignores `peak_vo2_pct_predicted` when `peak_vo2_ml_kg_min` is present, because Table 16 counts peak VO₂ once.

An ignored value is **not** presented as a variable the score rests on, and it is **not** silently dropped. It is a ledger entry with `state: "ignored"`, `used_value: null`, and a `derivation` naming the reason. One list, one place for a clinician to read; the state word carries the honesty the anti-goal demands.

`Computation` gains:

```python
class IgnoredField(BaseModel):
    field: str
    reason: str

ignored_fields: list[IgnoredField] = Field(default_factory=list)
```

The base class does two things with each entry, from one source:

1. Builds the ledger entry with `state: "ignored"` and `value` taken from the raw input — so the discarded number is structured data in the payload, not only prose.
2. Emits `Warning(code="predictor_ignored", ...)`, **one warning per distinct reason, naming every field that shares it** — the grouping rule §6.6 of the 2026-10-10 design already applies to unbanded measures and to saturation warnings. This preserves `score2_hf`'s current single warning naming both T2DM fields and the test that asserts exactly one.

This replaces the hand-written `Warning(code="predictor_ignored", message=f"{key}: {entry.note}")` in `pah_risk_3strata.py:1004` and the prose built at `score2_hf.py:805`. The exclusion and the warning cannot drift apart, because they come from the same entry.

The distinction that matters, and is easy to get wrong: **not read** differs from **read and happened to be neutral**. SMART2-HF's `hscrp` defaults to 2.0 mg/L, the model's own centring value, so the term contributes exactly zero to the linear predictor. That is a `defaulted` entry, not an ignored field. It was read; it landed on nothing.

### 5.1 Corpus-wide branch audit

Because the base echoes every supplied field, a calculator that reads a field in one branch and not another must name it in `ignored_fields` or the ledger will mislead. **A full 33-calculator audit is in scope.** Sites found by reading the code, none of which warns today:

- `grace2` long form never reads a supplied `renal_failure` or `diuretic_usage` (`grace2.py:981-993`, with the reads at `:734-742`, `:766-774`, `:819-841`).
- `score2_diabetes` silently skips a supplied `age_diabetes_diagnosis` when `diabetes` is false (`:469-472`) — the same shape `score2_hf` already warns about.
- `pah_risk_3strata`: a row's `*_grade` override wins over its sub-criteria, so supplied `echo_*` / `cmri_*` / `cpet_*` measurements are read for the disagreement check and then discarded (`:385-391`); and `peak_vo2_pct_predicted` is discarded whenever `peak_vo2_ml_kg_min` is present (`:670-686`), where today's warning fires only when the two grades *differ*.

These are behaviour changes: new warnings where none existed, and new `ignored` entries. Golden tests in `test_grace2.py`, `test_score2_diabetes.py` and `test_pah_risk_3strata.py` change accordingly. The audit is not limited to these three — every calculator is walked, and these are the ones already found.

## 6. Who writes the ledger

### 6.1 The base class

`BaseCalculator._assemble` builds `variables[]` automatically from:

- the validated input model, for the field set, `title` and `json_schema_extra={"units": ...}`;
- the **raw** `input_data`, for `value` — `calculate` currently validates and passes only `validated` to `_assemble` (`base.py:208-216`), so the raw dict must be threaded through;
- `model_fields_set`, for supplied versus defaulted, with an explicit `null` counted as not supplied;
- `Computation.derivations` (§6.3), for any field whose scale the model changed;
- `Computation.ignored_fields` (§5), for `ignored` entries.

For a field with no calculator-supplied derivation, `used_value` is the validated value, `used_unit` is the field's declared `units` metadata, and `derivation` is null. This covers the large majority of the 334 input fields with no calculator changes at all.

### 6.2 Absent fields

A field the caller did not supply is echoed as `not_supplied` **only when the calculator declares it a candidate for this call**. The default is: no absent entries.

Reason. `pah_risk_3strata` has 26 input fields and deliberately grades any 3 of its 10 Table 16 variables, averaging over what it got — so which variables were missing is part of what grounds the number, and echoing them is informative. `cha2ds2_vasc` has 3 required fields, so there is nothing absent to echo. Echoing every absent optional field of a 26-field model would be 20 rows of noise that say nothing about this patient.

Candidacy is decided per call, because it varies with the input. Two rulings settle the cases that matter:

- A field is a candidate when the model **would have read it had it been present**. For PAH-3strata that is the 10 Table 16 variables, plus the sub-criteria of any composite row the call actually graded.
- A field is **not** a candidate when an alternative already satisfied the same criterion. RCRI's unused creatinine twin is not echoed: the renal criterion was assessed through the field that was supplied, and an absent `serum_creatinine_mg_dl` would read as missing clinical data that is not missing.

Mechanism is left to the builder (§11), but it must be per-call: for SCORE2-HF with `diabetes: false`, the T2DM block is not a candidate at all.

### 6.3 Calculator-supplied derivations

`Computation` gains:

```python
class Derivation(BaseModel):
    used_value: Any
    used_unit: str | None = None
    derivation: str

derivations: dict[str, Derivation] = Field(default_factory=dict)
```

Keyed by input field name. The base asserts every key names a field of the input model, so a typo is a `ResultContractError` rather than a silent no-op — the same "the boundary between caller-wrong and calculator-wrong is a line of code" logic that `_check_measure_keys` already applies.

Conditional conversions are the calculator's job, and they are genuinely conditional: PREVENT divides by 38.67 only when `chol_unit` is `mg/dl`. A field-level static declaration cannot express that, which is why this lives on `Computation` and not on the input model.

Under the narrow scope (N1), **exactly one calculator contributes a unit-conversion derivation entry: `prevent_cvd_base10y`.** That is the honest count, verified against the code. `smart`, `smart2`, `qrisk3`, `framingham_hard_chd`, `life_preserved` and `khorana` take their quantities already in the scale their models want and convert nothing; `qrisk3` has no creatinine field at all. `rcri` expresses its threshold in the caller's unit and converts nothing.

`Derivation` is a single value per field, not a list, precisely because N1 excludes the multi-term transformations that would need one. If N1 is ever lifted, this shape changes.

### 6.4 Field labels

`Variable.label` comes from a pydantic `title=` on each input field. This is idiomatic, needs no new metadata key, and lands in `get_calculator_schema`'s `input` schema as a side benefit — the agent gets the human name too, which should reduce the extraction errors this feature exists to catch.

All 334 input fields get a `title`. Mechanical, one line each. A contract test asserts every input field carries one, so a new calculator cannot ship without it.

Wording rule: the `title` is the quantity as the guideline names it, without the unit and without parenthetical thresholds — `"Total cholesterol"`, not `"Total cholesterol in mg/dL (200 is desirable)"`. The unit already lives in `unit`, and the threshold already lives in the `description`. A contract test checks presence, not style.

**Exception for boolean fields whose name is a threshold.** A `units` declaration is forbidden on a non-quantity (spec §12), so for a field like `reveal2.mrap_gt_20` the unit lives nowhere else, and the threshold is the field's identity rather than a parenthetical. Such a field keeps the threshold in its title — `"Mean right atrial pressure greater than 20 mmHg"` — because `"Mean right atrial pressure"` would label a boolean as a measurement an agent should supply. The rule above is written for quantity fields.

## 7. Cost

Measured from the code: 33 calculators, 334 input fields, mean 10.1 per calculator, maximum 26 (`pah_risk_3strata`), then 21 (`qrisk3`), 19 (`life_hf`), 18 (`euroscore_ii`, `life_preserved`).

At roughly 130 characters per entry, the ledger adds about 1.3 KB to a typical response and 3–4 KB to PAH-3strata, where today's whole envelope is around 1.5 KB. So the payload roughly doubles for a mean calculator and triples for the largest.

Accepted, deliberately, because the field is required and always on (§4.1). Two mitigations fall out of the design rather than needing extra work: absent fields are not echoed by default (§6.2), which is what keeps PAH-3strata's 26 fields from all appearing on a call that used 5 of them; and `derivation` is null rather than a boilerplate sentence when nothing happened.

## 8. Enforcement

The completeness property is not a test — it is structural. Because the base builds the list from the validated model and only reclassifies fields named in `ignored_fields`, every supplied field is in `variables[]` by construction, with a state that says what happened to it. A calculator cannot produce a hole.

The contract suite (`tests/test_contract_envelope.py`, parametrised over registry-discovered ids) gains:

1. Every field in `model_fields_set` **with a non-null raw value** appears in `variables[]`, and every field whose raw value is non-null is either `state != "ignored"` or named by a `predictor_ignored` warning. An explicit `null` is not supplied (decision F), so it is absent from the ledger unless the calculator declares the field a candidate (§6.2).
2. Every `variables[].field` is a field of the input model; every `Computation.derivations` and `Computation.ignored_fields` key likewise.
3. `variables[].unit` and `used_unit` are null or members of `INPUT_UNITS`.
4. `state` in `{not_supplied, imputed, defaulted}` ⇒ raw `value` null. `state == "supplied"` ⇒ raw `value` non-null. `state == "ignored"` ⇒ raw `value` non-null and `used_value` null.
5. `derivation` null ⇒ `state == "supplied"` and `used_value` equals the validated value of the field and `used_unit == unit`. This is the rule that makes "the number the model used" trustworthy: a changed number without a stated reason is a contract violation.
6. Every input field carries a `title`.
7. No emitted `Assumption.kind` and no emitted `Warning.code` is `imputed_input`, `unit_interpreted` or `model_capped_value` — the retired names are absent from the codebase, in the same style as invariant 10's sentinel-string absence check.
8. Every `ignored` entry is named by exactly one `predictor_ignored` warning, and every `predictor_ignored` warning names only `ignored` entries.

`tests/contract/samples.py` gains samples where the audit (§5.1) uncovers an ignored branch no current sample reaches — at minimum `grace2` long form with `renal_failure` supplied, and `score2_diabetes` with `diabetes: false` and `age_diabetes_diagnosis` supplied.

Per-calculator golden tests change: every existing assertion on `assumptions` with a retired kind moves to a `variables[]` assertion, and the `imputed_input` warning assertions in `test_score2_hf.py:685-690` and `test_smart2_hf.py:906-919` are replaced rather than kept.

## 9. Documentation surface

- `README.md`'s response example is regenerated from a real call, and the CHA2DS2-VASc walkthrough gains the ledger. The README currently states plainly what is *not* in the payload; that honesty is kept and extended.
- `docs/calculators.md` gains a short section on the ledger, and PREVENT's entry names its conversion.
- A new ADR — **ADR-0006: resolved-variable ledger on the result envelope** — recording why the ledger is required rather than opt-in, why ignored values are in the ledger under an explicit state rather than excluded from it, why the three provenance assumption kinds and their two warning codes were retired, and why downstream transformations are out of scope. ADR-0002's Context section ("why a partial-input model is unauditable without a per-item breakdown") is the closest prior art and should be cited.
- ADR-0004's invariant on the §9.3 disclosure catalogue is amended to "an `Assumption`, a `Warning`, or a ledger entry".
- `docs/superpowers/specs/2026-10-10-result-contract-standardization-design.md` §9.3's catalogue rows for the three retired disclosures are re-pointed at the ledger.
- `docs/adr/README.md`'s checklist gains the new invariants.

## 10. Decisions

Decisions the partner made, in the conversation:

| # | Decision |
|---|---|
| 1 | The ledger records **what the score was built on**, not a record of the tool call. |
| 2 | Per-item point contributions are out of scope for now. |
| 3 | The base generates the echo; calculators declare only conversions. |
| 4 | `imputed_input` and `unit_interpreted` are retired; no backward compatibility. |
| 5 | The ledger is always on, not opt-in; the token cost is accepted. |
| 6 | **Narrow scope: unit conversion only.** Downstream centring, scaling and transforms are out of scope (N1). |
| 7 | **The 33-calculator branch audit is in scope**, including new warnings where none exist today. |
| 8 | Ignored values are surfaced as data, not only as warning prose. |

Calls made by this design, not agreed by the partner — check these while reading:

| # | Call | Rationale |
|---|---|---|
| A | Ignored values are **ledger entries with `state: "ignored"`**, not a separate envelope field and not prose-only. `Computation.ignored_fields` drives both the entry and the warning. | One list to read; the discarded number stays structured; the entry and the warning cannot drift apart. |
| B | `predictor_ignored` warnings are grouped **one per distinct reason, naming all fields sharing it**. | Matches the existing §6.6 grouping rule and preserves `score2_hf`'s current single warning and its test. |
| C | `model_capped_value` is retired along with the other two kinds; HCM's wall-thickness cap becomes a ledger entry. | The cap is on an input, so `used_value` must be the capped number; keeping the kind would state one fact twice. |
| D | The `imputed_input` and `unit_interpreted` **warning codes** are retired too, and ADR-0004's §9.3 invariant is amended. | Same duplication; the partner's "retire them" covers both surfaces. |
| E | `value` is the **raw** caller input; meaning-preserving normalisation is not a derivation. `_assemble` gains the raw dict. | The feature exists to show what the agent sent; `"M"` → `"male"` is noise, a unit slip is not. |
| F | An explicit `null` for an optional field counts as **not supplied**. | It is a legitimate, already-tested call shape; it must not become a contract error. |
| G | `used_value` is the supplied quantity in the model's scale, never an intermediate equation term; rounded to 3 dp with the factor stated in prose. | Keeps N1 honest and makes the number reproducible by hand. |
| H | Absent-field candidacy: read-if-present fields are candidates; alternatives satisfying the same criterion are not. | PAH's missing variables are informative; RCRI's unused creatinine twin would read as missing data that is not missing. |
| I | `title` wording rule in §6.4; contract test checks presence only. | 334 strings need one rule, and a style test would be brittle. |
| J | `audit` payloads are **exempt** from the duplication anti-goal, including `RcriAudit.criteria_present` and `PahRisk3StrataAudit.variable_grades` which partly restate inputs. | ADR-0004 reserves `audit` for per-item breakdowns; reconciling them is a separate feature (N2). |
| K | `variables` is `min_length=1`. | Every calculator has at least one input field; an empty ledger means the base failed. |
| L | Plausibility checking of supplied values is a non-goal and the highest-value follow-on. | It has its own design problem (expected ranges per unit per analyte) and should not be bundled. |

## 11. Open questions for the plan

Not design questions; implementation choices the plan should settle.

- Where the candidacy declaration for §6.2 lives, given it must be per-call.
- Whether `Derivation.used_value` is a plain value or a callable, given `_compute` already has the validated input in hand.
- Rollout order: the envelope change and the base machinery land once, then the branch audit (§5.1) and the 334 `title`s proceed calculator by calculator. Note that `variables` is required, so all 33 responses change together regardless of audit order.
