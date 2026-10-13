# Result Contract Standardization — Design

**Date**: 2026-10-10
**Status**: Draft for user review
**Evidence base**: `docs/audit/result-contract-2026-10.md` (per-calculator ground truth, 18 cross-cutting defects, guideline source table)
**Amends**: ADR-0002 (calculator-local result subclasses)
**Extends**: ADR-0001 (Registry as deep module)
**Preserves**: ADR-0003 (calculator modules are self-contained)
**Baseline**: 1,738 tests passing at `eba2083`

---

## 1. Purpose

Every calculator in this project is consumed by an agentic LLM through the MCP `calculate` tool. The consumer must be able to rely on the shape of what it receives without having read the guideline behind it.

Today the shape is a bare number plus a free-text string. `score: 3.7` does not say whether it is a 10-year CVD risk, a 5-year sudden-death risk, a lifetime risk, or points. `risk_level` is drawn from ten different ladders across the corpus, spelled two ways for the same rung, and replaced by one of two sentinel strings when a guideline defines no categories.

This design standardizes the **envelope** while leaving the **clinical content** heterogeneous. Published band ladders, stratum counts and cut-offs are guideline artifacts and are preserved exactly. What changes is that every number arrives carrying its own meaning.

## 2. Goals

- One result shape for all 33 calculators, with every field's type and presence guaranteed.
- Every numeric output self-describing: what it measures, over what horizon, in what unit, in which direction.
- Bands kept per guideline, but shipped with the ladder and the cut-points that produced them.
- Clinical actions attached to thresholds, sourced to a guideline node.
- No silent arithmetic adjustment, default, imputation or clamp reaches the caller undisclosed.
- Standardization enforced structurally in `core/`, not by convention across 33 modules.
- Arithmetic is untouched, and every band floor still matches its guideline table. Band *assignment* can move where the old code compared an unrounded value to a threshold while displaying a rounded one — see §6.3.

## 3. Non-goals

- Unifying input field names and units across calculators (§12 — separate spec).
- New calculators, `batch_calculate`, category filtering.
- Changing any published coefficient, cut-off, or arithmetic.
- Forcing a single band vocabulary.

## 4. The result envelope

```python
Unit      = Literal["percent", "points", "years", "ratio"]
Direction = Literal["higher_is_worse", "higher_is_better"]

class Measure(BaseModel):
    key: str                       # stable snake_case id, unique within one result
    label: str                     # "10-year risk of fatal and non-fatal atherothrombotic CVD"
    value: float | None            # None only where the model cannot produce it
    unit: Unit
    direction: Direction
    horizon: str                   # canonical pattern, see §5.3
    outcome: str | None            # endpoint id where a calculator has several
    band: str | None
    band_scale: list[str] | None
    band_thresholds: list[float] | None
    actions: list[Action] | None   # thresholds crossed, see §7
    interpretation: str | None     # see §8

class RiskResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    calculator_id: str
    guideline: Guideline
    headline: str                  # names exactly one key in scores[]
    scores: list[Measure]          # min_length=1
    audit: BaseModel | None        # typed per calculator
    assumptions: list[Assumption]
    warnings: list[Warning]
```

`score`, `score_type` and `risk_level` are deleted. `unit` is the single name for the concept, used in `list_calculators`, `get_calculator_schema` and inside every measure.

### 4.1 Worked example — `score2`, 55-year male, non-smoker, SBP 130, TC 5.0, HDL 1.2, moderate-risk region

This is the actual output of the migrated calculator, not an illustration.

```json
{
  "calculator_id": "score2",
  "guideline": {
    "episode": "ehab484",
    "definition": null,
    "bands": "tbl_ehab484-T5",
    "recommendation": "tbl_ehab484-T23 (Class I, Level B)",
    "primary_publication": null
  },
  "headline": "cvd_risk_10y",
  "scores": [
    {
      "key": "cvd_risk_10y",
      "label": "10-year risk of fatal and non-fatal atherothrombotic CVD",
      "value": 4.88,
      "unit": "percent",
      "direction": "higher_is_worse",
      "horizon": "10y",
      "outcome": "fatal_and_non_fatal_cvd",
      "band": "low_to_moderate",
      "band_scale": ["low_to_moderate", "high", "very_high"],
      "band_thresholds": [5.0, 10.0],
      "actions": null,
      "interpretation": "10-year risk of fatal and non-fatal atherothrombotic CVD: 4.88% — low_to_moderate. 4.88 sits just below the high threshold of 5.0."
    }
  ],
  "audit": null,
  "assumptions": [
    {
      "kind": "ladder_selected",
      "field": "age",
      "value": "age_50_69",
      "reason": "band ladder for 'cvd_risk_10y' selected by bucket 'age_50_69' of input field 'age'"
    }
  ],
  "warnings": []
}
```

The `assumptions` entry is not decoration: `score2`'s thresholds are age-stratified, so a consumer seeing `[5.0, 10.0]` needs to know which bucket produced them. At 4.88% the value is 0.12 below the `high` edge and the adjacent band is 5.0 wide, so the proximity clause fires (§8.3).

## 5. Measure semantics

### 5.1 One flat array, an explicit headline

There is no `primary`/`secondary` taxonomy. Several calculators have no honest "primary": `prevent_cvd_base10y`'s five outcomes are peers, `grace2`'s five are peers, `rcri`'s points and its MACE % answer different questions in different units.

`headline` is a scalar key reference into `scores[]`, not a nested object and not array position. Position carries no meaning anywhere in the contract.

### 5.2 Every calculator returns every measure its model can produce

The selector does not filter data; it only chooses which measure is `headline`.

This is the rule the audit forced. `prevent_cvd_base10y` already computes all five outcome risks and discards four. `smart2` computes one linear predictor and then `risk = 1 - (1 - baseline_risk) ** exponent`, where `baseline_risk` is a table keyed 1…10 — all ten horizons come from the same predictor at the cost of nine `math.pow` calls. There is no second model fit, so there is no reason to hide nine of them.

Consequence: **the selectors keep their current defaults and stay optional.** A default now only moves the `headline` pointer; nothing is lost, and `assumptions` records which one was chosen. The earlier proposal to make `years`/`outcome`/`version` required is withdrawn.

### 5.2.1 How many horizons a calculator declares

One rule, applied identically to `score2_hf`, `smart2`, `life_hf` and `life_preserved`:

- **Risk families** — event-probability measures a caller might want at any horizon the model supports — are declared at **every** horizon the model yields for free.
- **Descriptive and complement measures** — survival complements, competing-cause decomposition, life expectancy, hazard ratio, median ages — are declared at the **selected** horizon only, resolved through `measures_for` (§10.2).

Without this, "declare every measure the model can produce" and "do not ship 132 measures nobody asked for" are both defensible and the choice becomes per-calculator improvisation — which is the drift this whole change exists to end.

### 5.3 Horizon is a canonical string

`horizon_years: int` cannot express this corpus. Real horizons include in-hospital, 30-day, 2.5-month and 12-month.

```
horizon: "in_hospital" | "30d" | "2.5m" | "6m" | "1y" | "2y" | "3y"
       | "5y" | "10y" | "30y" | "lifetime" | "not_time_indexed"
```

Canonicalization exists to stop one duration having two spellings. **A month count of 12 or more is invalid and must be written in years** (`12m` → `1y`, `18m` → `1.5y`). A guideline that quotes "12-month mortality" (`reveal2`, `reveal2_lite`) and one that quotes "1-year mortality" (`pah_risk_3strata`, `pah_risk_4strata`) both become `1y`.

**There is no day-to-month rule.** `30d` is the guideline's own phrase for `rcri`, `pesi` and `spesi`, and one month is not 30 days — coercing `30d` to `1m` would be clinically wrong, not merely inelegant. Days are valid at any count. `not_time_indexed` covers every points score, `geneva` and `lqts_diagnostic_score`.

Two separate checks, and the distinction is load-bearing:

- **Syntax** — a field-level `pattern=`: `^(in_hospital|lifetime|not_time_indexed|\d+(\.\d+)?(y|m|d))$`
- **Canonicalization** — a `model_validator(mode="after")` on `Measure` rejecting `<n>m` when `n >= 12`, with an error naming the accepted spelling.

The pattern alone accepts `12m`; only the validator rejects it. Do not collapse the two into the pattern.

### 5.4 `value: None`

Reserved for genuine model gaps, never for "not implemented". Two cases exist: `score2_hf`'s 30-year risk above age 59, and `life_hf`/`life_preserved` fixed horizons beyond the published lifetable age range — `life_hf` at age 90 with `years=2` has a valid 2-year headline and a null `hf_hosp_or_death_risk_10y`. A null value requires a non-null `interpretation` stating the reason, and that reason is declared on the measure as `MeasureSpec.null_reason` — it is a property of the measure's published domain, not of the call, so it is not threaded through `Computation`. The base raises `ValueError` naming the key if a value is null and its measure declares no `null_reason`.

**Null is for model gaps, not for caller choices.** When a calculator's counterfactual family depends on an input the caller may not have supplied — `life_hf`'s `_on_proposed_regimen` measures, `absolute_risk_reduction_pct`, `gained_event_free_years` — the family is **omitted** via `measures_for`, not declared and nulled. Twenty null measures all carrying the same reason is noise, and "the caller did not ask for a counterfactual" is not a gap in the model.

**A measure whose source publishes an interval rather than a point is `NOT_APPLICABLE` with `value: null`, and the interval goes in `audit`.** `pah_risk_3strata` and `pah_risk_4strata` are this case: the 2022 ESC/ERS tables give an observed 1-year mortality *range* per stratum (`<5` / `5–20` / `>20`, and `0–3` / `2–7` / `9–19` / `>20`), not a number. Putting a point in `value` would require inventing one, and the tempting candidate — the lower bound of the range — makes the payload read "5.0%" for a patient whose published range is 5–20%, which any consumer will paraphrase as a point estimate at the bottom of the band. The four-strata ranges also overlap, so even the interval is ambiguous in the source; that gets `guideline_gap`. Contrast `rcri`, where the source *does* publish a point estimate: there `value` carries it and the confidence interval sits in `audit`. Same shape, different data, opposite ruling — the test is what the guideline actually prints.

A null **headline** is unreachable anywhere in the corpus, and that is by design rather than coincidence: `life_hf`'s `age + years <= 95` validator exists to keep the selected horizon inside the lifetable, and `score2_hf`'s nullable measure is never the headline. The contract handles a null headline sanely, but no migration may delete a clinical guard in order to produce one.

### 5.5 `direction` lives on the measure

Under a flat array, `life_hf` places `cvd_death_or_hfh_risk_5y` (higher is worse), `overall_survival_5y` (higher is better) and `hf_hosp_free_median_age` (higher is better) side by side. An envelope-level direction would be a lie for two of the three.

`duke_treadmill` is the only banded calculator with `higher_is_better`.

## 6. Bands as data

### 6.1 Declaration

Generalizes the pattern already present in `geneva.py` (`THREE_LEVEL_BANDS[GenevaVersion]`):

```python
class Band(BaseModel):
    slug: str                    # snake_case
    at_least: float | None       # inclusive lower bound; None only for the lowest band

class BandLadder(BaseModel):
    bands: list[Band]            # ascending by at_least
```

Per measure key, a calculator declares exactly one of:

| Declaration | Output | Effect |
|---|---|---|
| `BandLadder`, or a context-keyed mapping of them | `band`, `band_scale`, `band_thresholds` | — |
| `NO_BANDS_PUBLISHED` — declared as `NoBandsPublished(reason: str)` | all three `null` | standing warning emitted by the base from the declaration |
| `NOT_APPLICABLE` — a singleton | all three `null` | silent — ratios, survival complements, life expectancy, ARR |

`NoBandsPublished` carries a reason and `NOT_APPLICABLE` does not, and that asymmetry is deliberate: the first needs an explanation the caller can quote, the second needs nothing. Because the base emits the warning from the declaration, a calculator cannot declare a score unbanded and forget to say so.

Band state is declared **per measure key**, not per calculator, because `grace2` and `prevent_cvd_base10y` carry banded and unbanded measures in the same response.

A **derived-rate measure** carries its own ladder — expressed in the units of that rate and sourced from the same guideline table as the points ladder it was derived from — **but only where the guideline publishes thresholds in that unit**. It never inherits the points measure's floors.

**This rule currently has no instance in the corpus, and that is recorded rather than papered over.** Every derived-rate measure we have publishes an observed value or range per category, not a threshold on the rate: `khorana`'s `estimated_vte_risk_2.5m` (0.3–0.8 / 1.8–2.0 / 6.7–7.1), both PAH mortality measures, and `rcri`'s `mace_risk_30d`. An earlier draft of this section cited `khorana` as the positive example at 1.8% and 6.7%; those figures are the **lower bounds of published ranges**, which is precisely the pattern §5.4 forbids. The rule stays — a future source may well publish rate thresholds — but no calculator may reach for it to justify a ladder today.

Where the source publishes only an observed value or range per category, the measure is `NOT_APPLICABLE` (`pah_risk_3strata`'s and `pah_risk_4strata`'s `estimated_1y_mortality_pct`) or `NO_BANDS_PUBLISHED` (`rcri`'s `mace_risk_30d`). See §5.4: the test is what the guideline actually prints.

Where the guideline publishes **no thresholds in the rate's own unit** — only an observed value per category — the measure is `NOT_APPLICABLE`, not `NO_BANDS_PUBLISHED`. `geneva`'s `estimated_pe_prevalence_pct` is that case: Table 5 attaches ~10/30/65% to the three probability categories but sets no cut-off *on prevalence*. Declaring a ladder would mean inventing one; declaring `NO_BANDS_PUBLISHED` would emit "do not assign a risk category" about a measure that is already the output of a categorisation.

### 6.2 One resolver, in `core/`

```python
def resolve_band(value, ladder):
    bands = sorted(ladder.bands, key=lambda b: -math.inf if b.at_least is None else b.at_least)
    band  = next(b.slug for b in reversed(bands) if b.at_least is None or value >= b.at_least)
    scale = [b.slug for b in bands]
    cuts  = [b.at_least for b in bands if b.at_least is not None]
    return band, scale, cuts
```

This is the only band code in the project. `_get_risk_level` leaves the abstract base entirely: 33 implementations become zero. That also dissolves audit defect 4 (`prevent_cvd_base10y` passing a 0–1 probability where 32 calculators pass the final percentage) — there is no parameter left to mis-scale.

### 6.3 Boundary convention

**`at_least` is an inclusive lower bound, stated on the grid of the measure's declared output precision.**

Two different things must not be conflated: the **published scale** (the values a score can actually take — LQTS diagnostic points move in 0.5 steps) and the **output precision** (how many decimals the result carries — 1 dp for LQTS). Precision is the authority everywhere in this contract, including the boundary tests in §17.3, which step by `10 ** -precision`. Rounding to 1 dp preserves every 0.5 step, and testing at 0.1 granularity is finer than the published scale, which is strictly safer. Never change a precision value to match a published scale.

Because every measure declares its precision, the reachable value set is discrete, so a guideline's strict inequality is expressible exactly:

| Calculator | Guideline says | Today | Ladder states | Preserved |
|---|---|---|---|---|
| `euroscore_ii` | high **>8%** | `score > 8` | `high.at_least = 8.01` (2 dp grid) | ✅ 8.0 stays `moderate` |
| `grace2` | intermediate **3–8%** | `score <= 3 → intermediate` | `high.at_least = 3.01` | ✅ 3.0 stays `intermediate` |
| `reveal2` | low **≤6** | `score <= 6` | `moderate.at_least = 7` (integer grid) | ✅ |
| `pesi` | Class I **≤65** | `score <= 65` | `class_ii.at_least = 66` | ✅ matches the published 66–85 / 86–105 / 106–125 quoting |
| `lqts_diagnostic_score` | high **≥3.5** | `score >= 3.5` | `high.at_least = 3.5` (published scale 0.5 steps; output precision 1) | ✅ |
| `pah_risk_3strata` | intermediate **1.5–2.49** | `score < 2.5` | `high.at_least = 2.5` (2 dp grid) | ✅ |

All 24 banded calculators were checked this way, and the claim to make precisely is the narrow one: **every ladder floor still matches its guideline table.**

### 6.3.1 Rounding precedes banding, and that changes some bands

The base rounds a value to its declared precision and *then* assigns the band. Most pre-migration calculators did the opposite: they compared the **unrounded** value to the threshold while displaying the **rounded** one.

That is a defect, and correcting it changes output for a small number of patients. `score2` at a raw 7.4963% displayed `7.5%` with band `high`, while ESC Table 5 says ≥7.5% is very high — the payload contradicted its own source. Under round-then-band it displays `7.5%` and says `very_high`.

Measured on the migrated `score2` over a 161,280-call grid (ages 40–69 × 4 regions × SBP {80,100,…,220} × TC {3.0…9.0 step 1} × HDL {0.5,0.9,1.3,1.7,2.1,2.5} × 2 sexes × 2 smoking): **zero value mismatches**, and **110 band-only moves (~0.07%)**, every one upward and every one landing exactly on a published floor — 2.5→`high` ×45, 5.0→`high` ×25, 7.5→`very_high` ×15, 10.0→`very_high` ×25.

The direction is **not** uniform across the corpus, and only one calculator moves downward. `euroscore_ii` bands the unrounded value today (`score > 8` against floor `8.01`), so a raw value in `(8.00, 8.01)` moves **down** a rung. `grace2` does **not**: it already rounds to 2 dp before banding, so round-then-band changes nothing for it — verified against the pre-migration source, not assumed.

Why round-then-band is the only defensible choice: `band_thresholds` exist so a consumer can verify the band from the numbers it is shown. Banding the unrounded value ships payloads where `value`, `band_thresholds` and `band` contradict each other — `value: 7.5, thresholds: [2.5, 7.5], band: "high"` — and an LLM consumer has no way to notice. Preserving the old assignment would make the contract's central feature untrustworthy.

Every migration task therefore reports a band-delta sweep in its commit body: the grid spelled out so it is reproducible, the value-mismatch count (must be zero), and the band-only move count with direction and the floor each lands on. A count nobody can re-derive is worse than no count.

### 6.4 Context-keyed ladders

```python
ByInput(field="age",
        bucket=lambda a: "under_50" if a < 50 else "age_50_69",
        ladders={
            "under_50":  BandLadder([Band("low_to_moderate", None),
                                     Band("high", 2.5), Band("very_high", 7.5)]),
            "age_50_69": BandLadder([Band("low_to_moderate", None),
                                     Band("high", 5.0), Band("very_high", 10.0)]),
        })
```

Three calculators need this: `score2` (age), `cha2ds2_vasc` (sex), `geneva` (version). The resolved bucket goes into `assumptions` as `ladder_selected`.

`grace2` and `prevent_cvd_base10y` do **not**, and the distinction is the flat-`scores[]` design itself. `ByInput` exists for one measure whose ladder varies with an input. Those two calculators have several measures — one per outcome — each with its own fixed band state, and all of them are returned on every call. Nothing is selected, so there is no bucket to record. An earlier draft of this section listed them here; that was written before the consequence of §5.1 had been thought through, and the tell was in the sentence: it said "four calculators" and listed six.

### 6.5 Array ordering

`band_scale` is always ordered by **ascending value**; `direction` says whether ascending value is worse or better. For `duke_treadmill` this yields `band_scale: ["high", "moderate", "low"]` with `band_thresholds: [-10.0, 5.0]`, which reads against intuition but keeps one mechanical invariant: `len(band_thresholds) == len(band_scale) - 1` and `band_thresholds[i]` is the floor of `band_scale[i+1]`.

### 6.6 Standing warning text

```
No published risk categories exist for <measure keys> — <reason>. Do not assign a risk category; report the numeric value with its horizon.
```

The base emits **one warning per distinct reason string**, naming every measure key that shares it — `grace2` has three unbanded measures with the same reason and emits one warning, not three. The reason is taken from prose already written in the module docstrings (`score2_hf`: "neither the SCORE2-HF publication nor the 2026 ESC HF / CKD guidelines define cut-offs"; `rcri`: "2022 ESC non-cardiac surgery Table 6 reports an event rate per score, not named strata"). This retires `"Not available"` and `"Not applicable"` as strings while keeping the distinction they were trying to express.

## 7. Actions as data

**Known limitation — the action ladder is escalation-only.** `select_actions` returns the actions whose `at_least` the value has crossed, so a negative recommendation ("ICD generally not indicated") cannot be expressed as an `Action`: attached at `0.0` it is crossed by every patient, and a high-risk patient's payload would contradict itself. Where a guideline states a floor-band recommendation, it belongs in the calculator **description**, not in `actions`. Making actions band-scoped would be a core change; three cardiomyopathy calculators want it and it is recorded rather than done.

**`actions: []` and `actions: null` are different facts and must not collapse.** `[]` means the measure has a published ladder and this value crossed none of it — "nothing is indicated for you". `null` means no ladder is published for the measure at all — "the guideline says nothing here". A consumer that cannot tell those apart is missing a distinction a clinician would act on.

Clinical actions attach to **thresholds**, not to bands. The audit found a case where they do not coincide: `chk_072_07_856b54d0` supports apixaban thromboprophylaxis at **Khorana ≥ 2**, while `khorana.py` bands are `low`(0) / `intermediate`(1–2) / `high`(≥3). A score of 2 is `intermediate` with no action, and the guideline says treat.

```python
class Action(BaseModel):
    at_least: float
    action: str                # the guideline's own wording, or a faithful paraphrase
    source: str                # node id, or PMID when there is no ESC anchor
```

`Measure.actions` lists the actions whose threshold the value has crossed, in ascending order. `interpretation` composes both ladders.

**Rule: no action string is written without a source node id or PMID behind it.** Where a guideline attaches no action to a score, `actions: null`. Three calculators already carry action text in their docstrings (`hcm_risk_scd`, `lmna_risk_vta`, `pln_risk` — the ICD-indication ladder); the rest require the pass described in §16.

## 8. Interpretation

### 8.1 When it is emitted

Required on the `headline` measure and on any measure whose band state is `ladder` or `no_bands_published`. Omitted for `NOT_APPLICABLE` measures with no actions — a sentence for `treatment_hazard_ratio` would restate label and value and burn tokens.

A `NOT_APPLICABLE` measure that **does** declare actions gets an interpretation: the `ladder` template with the band clause dropped. No calculator in the corpus hits this today, but the generator must have no undefined branch — an unused rule is safer than a branch whose behaviour each caller guesses at.

### 8.2 One generator in `core/`

No calculator writes its own sentence; there is no API for it.

```
ladder:
  "<label>: <value><unit> — <band>[. <action clause>][. <proximity clause>]"

no_bands_published:
  "<label>: <value><unit>. No published risk categories — do not categorise."

not_applicable with actions:
  "<label>: <value><unit>[. <action clause>]"

value is null:
  "<label>: not available — <reason>."
```

### 8.3 Proximity clause

Edges come from the measure's own `band_scale` and `band_thresholds` — never from a separately supplied ladder, so there is no second source that can disagree. The band at index `i` has lower edge `thresholds[i-1]` (when `i > 0`) and upper edge `thresholds[i]` (when `i < len(thresholds)`).

Reference width `W`:

| Band shape | `W` |
|---|---|
| Both edges closed | `hi - lo` |
| Exactly one edge closed | the width of the **adjacent band that shares that edge** |
| No closed edges, or the adjacent band is itself unbounded | clause **suppressed** |

Trigger: distance from `value` to the nearer closed edge ≤ **10% of `W`**. Then append:

```
<value> sits just <below|above> the <adjacent slug> threshold of <edge>.
```

Worked, `score2` at age 55 with `thresholds = [5.0, 10.0]`:

- `low_to_moderate` has one closed edge, 5.0. The adjacent band `high` spans `[5.0, 10.0]`, so `W = 5.0` and the tolerance is 0.5. At `4.7` the distance is 0.3 → `"4.7 sits just below the high threshold of 5.0."` At `3.7` the distance is 1.3 → no clause.
- `very_high` has one closed edge, 10.0, shared with `high` (`W = 5.0`). At `10.2` → `"10.2 sits just above the high threshold of 10.0."`

This is scale-free, so it survives zero, negative and inverted thresholds, and it deliberately **keeps one-edge bands working**: a low-risk patient sitting just under the high threshold is the most clinically important near-miss in the corpus, and suppressing edge bands would discard it. Binary ladders (`dapt`, `spesi`, `precise_dapt`) have two unbounded bands, so they never emit the clause. A single-rung ladder has no closed edges and never emits it.

The generator's signature is `generate_interpretation(m: Measure, reason: str | None) -> str | None`. It takes no ladder argument: everything it needs is already on the measure.

### 8.4 Invariants

1. Every **generator-composed** numeral in an `interpretation` string equals a field value of that measure — the base having rounded it to the declared precision before assembly — rendered in minimal canonical form (`5.0`, not `5.00`). No derived percentages, no cross-measure arithmetic, no "about a third". The contract check parses the numeral and compares it to field values, not to decimal places.

   Exactly three regions of the string are exempt, because they are verbatim echoes of declared data rather than compositions: `m.label`, each included `Action.action`, and the null-value `reason`. Guideline copy is never edited to satisfy this invariant — "apixaban 2.5 mg twice daily" and "ages 40–59" carry numerals that are not measure fields, and that is correct. The exemption is closed: it covers those three regions and nothing else.
2. No slug outside `band_scale`.
3. No action text not declared on that measure.
4. Deterministic: same input, byte-identical string.

## 9. Disclosure

### 9.1 `assumptions` — what the calculator decided for you

```python
AssumptionKind = Literal[
    "defaulted_selector", "imputed_input", "model_capped_value",
    "result_clamped", "applied_factor", "unit_interpreted", "ladder_selected",
]

class Assumption(BaseModel):
    kind: AssumptionKind
    field: str
    value: Any
    reason: str
```

> **[Amended 2026-10-13, ADR-0006]** The literal above is the pre-amendment vocabulary. `imputed_input`, `unit_interpreted` and `model_capped_value` are retired from `AssumptionKind` and from `WARNING_CODES`; the facts they carried are ledger rows in `variables[]` now. `AssumptionKind` is exactly `defaulted_selector | result_clamped | applied_factor | ladder_selected`. The §9.3 catalogue rows for those three disclosures point at ADR-0006. Nothing else in this section changed.

A typed list, not a dict — ADR-0002 already rejected a generic `details: dict` as "untyped, no schema, and invites every calculator to invent its own keys". This subsumes `score2_hf.imputed_fields`.

A `defaulted_selector` produces a record only, never a warning: under §5.2 nothing is hidden by a default.

`defaulted_selector` means exactly that — the caller did not choose and the calculator picked (`years`, `outcome`, `version`, `chol_unit`). A `ByInput` ladder resolution is **not** a default: `score2.age` is required and never defaulted, so the base emits `ladder_selected` with `field=<ByInput.field>` and `value=<bucket>`. The two kinds must not be merged; an agent reading `assumptions` has to be able to trust what the kind word means.

### 9.2 `warnings` — how the result may be used

```python
class Warning(BaseModel):
    code: str        # snake_case, from a vocabulary registered in core/
    message: str     # prose the agent may quote verbatim
```

Typed rather than `list[str]` so contract tests assert presence by code instead of matching prose, and so an agent can escalate or suppress by code. ADR-0002's constraint that guidance lives in warnings and never in control flow is unchanged. A calculator cannot invent a code.

### 9.3 Mandatory disclosure catalogue

Every row is a case the audit found where a number is currently altered without the caller being told.

| Calculator | Case | Disclosure |
|---|---|---|
| `grace2` | `_calc_six_month_death` applies `× 80/91` (line 736) | `applied_factor` |
| `grace2` | `if probability > 90: probability = 92` (lines 740-741) | `result_clamped`; see §19.1 |
| `hcm_risk_scd` | `min(max_wall_thickness, _MAX_WALL_THICKNESS_CAP)` | ledger entry — `used_value: 35` with the cap named in `derivation`; `model_capped_value` retired (ADR-0006) |
| `smart`, `qrisk3`, `framingham_hard_chd`, `score2_op`, `score2_diabetes` | `max(0, min(100, risk))` | `result_clamped` when the value reaches 95%, per §9.4 |
| `smart2` | **no clamp** — verified against the module's full history | `saturation_risk` when the value reaches 95%, per §9.4 |
| `grace2` | `max(0.0, risk_percent)` | `result_clamped` |
| `prevent_cvd_base10y` | `chol_unit` defaults `mg/dl`; `outcome` defaults `total_cvd` | `outcome` → `defaulted_selector`; `chol_unit` → a `defaulted` ledger row, and the cholesterol scale it selects is a `derivations` ledger row — `unit_interpreted` retired (ADR-0006) |
| `geneva` | `version` defaults `original`, moving the band thresholds | `defaulted_selector` |
| `life_hf`, `life_preserved`, `smart2`, `smart2_hf` | `years` defaults 2, 2, 10, 10 | `defaulted_selector` |
| `score2_hf` | HbA1c and age-at-diagnosis imputed at cohort medians | a ledger entry per imputed field — `state: "imputed"`, cohort-median provenance in `derivation`; `imputed_input` retired (ADR-0006) |
| `score2_hf` | risk >95% saturation; do-not-sum-with-SCORE2 | coded warnings (already prose) |
| `pah_risk_3strata` | sub-criteria disagreement; clinician override; cardiac-index gap | coded warnings (already prose) |
| `life_hf`, `life_preserved` | clamped lifetable intervals; censored life expectancy | coded warnings (already prose) |
| `geneva` | three-level and two-level scales disagree at original 4–5 / simplified 2 | coded warning (already prose) |
| any `NO_BANDS_PUBLISHED` measure | §6.6 | `no_published_risk_categories` |

### 9.4 Clamp versus reject

Silent clamping is acceptable only where the publication itself defines the cap. Otherwise an out-of-domain input is a validation error, not a warning.

- `hcm_risk_scd` wall-thickness cap → keep + disclose (in the model).
- `smart` / `qrisk3` / `framingham_hard_chd` / `score2_op` / `score2_diabetes` `[0,100]` clamp → numerical saturation. Adopt `score2_hf`'s existing rule as the shared one: **clamp silently below 95%, clamp and warn at or above it.**

**The concern is not the regression family.** An earlier draft described it as "a saturated Cox-style equation", which reads as a scope limit and wrongly excluded logistic models — `euroscore_ii` has no clamp, asymptotes toward 100%, and its own guideline bands top out at `high ≥ 8.0`, so a reported 99.49% sits more than twelve times above the highest threshold the source publishes. At that point the number has no discriminating power left, whatever produced it. The rule is about the model's functional form running out of dynamic range, not about whether a `min`/`max` exists.

**The disclosure trigger is the value, not the presence of a clamp.** An earlier draft of this section keyed the rule to the clamp and listed `smart2` among the clamping calculators; `smart2` has never contained a clamp, and two calculators that do clamp were missing from the list entirely. The concern was never whether a `min`/`max` exists — it is that a saturated Cox-style equation gets reported as a plain measurement. So:

| condition | disclosure |
| --- | --- |
| value ≥ 95.0 **and** a clamp bit | `result_clamped`, naming the affected measure keys |
| value ≥ 95.0 **and** no clamp exists | `saturation_risk`, naming the affected measure keys |

Never both for the same key. The warning names **every** measure at or above the threshold, not just the headline — with ten measures per call, a disclosure covering one and leaving nine unqualified is worse than none, and one warning per distinct reason naming all affected keys is the shape §6.6 and contract invariant 12 already enforce.
- `grace2` `>90 → 92` → §19.1, disclose as-is pending source check.
- `reveal2` / `reveal2_lite` negative points → §19.2, source check required before deciding reject versus disclose.

## 10. Base-class mechanics

### 10.1 What the base owns

Envelope assembly · precision rounding · band resolution · `band`/`band_scale`/`band_thresholds` emission · action selection · interpretation generation · `headline` resolution · `calculator_id`/`guideline`/`direction` injection · envelope self-validation.

### 10.2 What a calculator declares

```python
class BaseCalculator(ABC, Generic[I]):
    name: str
    description: str
    guideline: Guideline
    measures: tuple[MeasureSpec, ...]
    headline: str | Callable[[I], str]

    def measures_for(self, validated: I) -> tuple[MeasureSpec, ...]:
        """Defaults to ``self.measures``. Override when the measure set depends
        on the call — three calculators do: life_hf, life_preserved, smart2_hf.
        The key-set assertion compares against this resolved set."""
        return self.measures

    @abstractmethod
    def _compute(self, p: I) -> Computation: ...
```

```python
class Computation(BaseModel):
    values: dict[str, float | None]      # keys must match `measures` exactly
    audit: BaseModel | None = None
    assumptions: list[Assumption] = []
    warnings: list[Warning] = []
```

`_calculate_from_validated` returning a result model and `_get_risk_level` are both deleted. The base asserts `set(values) == {m.key for m in self.measures}` on every call, so a calculator cannot silently drop or invent a measure.

### 10.3 Before / after — `score2`

Before: arithmetic, a `round()` call, a hand-written `_get_risk_level` with an `assert validated_input is not None`, an age branch and four string literals.

After:

```python
CVD_10Y = MeasureSpec(
    key="cvd_risk_10y",
    label="10-year risk of fatal and non-fatal atherothrombotic CVD",
    unit="percent", horizon="10y", outcome="fatal_and_non_fatal_cvd",
    precision=2, direction="higher_is_worse",
    bands=ByInput(field="age", bucket=..., ladders=...),
)

class Score2Calculator(BaseCalculator[Score2Input]):
    guideline = Guideline(episode="ehab484", bands="tbl_ehab484-T5",
                          recommendation="tbl_ehab484-T23 (Class I, Level B)")
    measures = (CVD_10Y,)
    headline = "cvd_risk_10y"

    def _compute(self, p):
        risk_percent = ...                       # arithmetic byte-for-byte unchanged
        return Computation(values={"cvd_risk_10y": risk_percent})
```

ADR-0003 still holds: nothing is shared between calculator modules; the shared behaviour is in `core/`.

## 11. Server and discovery surface

- `list_calculators` — `score_unit` → `unit`; adds the static list of measure keys per calculator, each with its label, unit and horizon. `headline` is **not** listed here: for the five selector-driven calculators it is resolved per call, and a discovery-time value would be a guess.

**There is no per-calculator `unit`.** `score_unit` existed because the old envelope had exactly one `score` field. The envelope has `scores[]`, each carrying its own unit, so the concept is deleted rather than renamed: 8 of 33 calculators declare measures with heterogeneous units (percent+points, percent+years+ratio) and 6 have a callable headline, so no single string is true for them. A top-level list of distinct units was also rejected — it is a second, weaker representation of a fact that already has a precise one.

- `get_calculator_schema` — returns `input` (as today) **and** `output`: the `RiskResult` JSON schema plus the full list of measure keys with their labels, units and horizons. This is what makes "consumers can expect the outputs" literally true: an agent discovers the shape at call time and self-corrects.
- `calculate` — returns the envelope. `calculator_id` is echoed, so batch callers can join results to requests.
- `CalculatorDescription.schema` → `input_schema`, removing the Pydantic shadowing `UserWarning` raised on every import.

Registry owns all of it; `server.py` stays a thin adapter per ADR-0001.

## 12. Input-side changes

**In scope now**: `euroscore_ii.gender` → `sex` (the only calculator using the other name); a machine-readable `units` declaration on input fields so an agent can convert safely.

**Out of scope, separate spec**: unifying `ntprobnp`/`nt_probnp_ng_l`/`nt_probnp_level`, `sbp`/`systolic_bp`, the three BP-medication names, the four region enums, mg/dL versus mmol/L cholesterol, g/dL versus mmol/L haemoglobin. This is a second breaking change of comparable size and must not be entangled with the result contract.

## 13. Target measure map

Ground truth for what exists today is in `docs/audit/result-contract-2026-10.md` §1.

| Calculator | `headline` | other `scores[]` keys | `audit` |
|---|---|---|---|
| `cha2ds2_va` | `stroke_risk_points` | — | — |
| `cha2ds2_vasc` | `stroke_risk_points` | — | — |
| `dapt` | `dapt_points` | — | — |
| `duke_treadmill` | `duke_treadmill_score` | — | — |
| `euroscore_ii` | `in_hospital_mortality_pct` | — | — |
| `framingham_hard_chd` | `hard_chd_risk_10y` | — | — |
| `geneva` | `pe_points` | `pe_points_other_scale`, `pe_points_two_level`, `estimated_pe_prevalence_pct`, `estimated_pe_prevalence_two_level_pct` | `item_points` |
| `grace2` | `death_risk_<outcome>` | the other four outcomes | — |
| `has_bled` | `major_bleeding_points` | — | — |
| `hcm_risk_scd` | `scd_risk_5y` | — | — |
| `khorana` | `vte_risk_points` | `estimated_vte_risk_2.5m` | `vte_risk_pct_range` *(this row read `—` at spec time; `8585fe8` shipped a non-null audit)* |
| `life_hf` | `hf_hosp_or_death_risk_<years>` | `hf_hosp_or_death_risk_1y…10y/lifetime`; `all_cause_death_risk_1y…10y/lifetime`; `hf_hosp_or_death_free_survival_<years>`; `overall_survival_<years>`; `competing_non_cv_death_<years>`; `cv_death_or_hfh_incidence_<years>`; `hf_hosp_free_median_age`; `all_cause_median_survival_age`; `treatment_hazard_ratio`; the same set suffixed `_on_proposed_regimen`; `absolute_risk_reduction_pct`; `gained_event_free_years` — both risk families carry **all ten** yearly horizons because the lifetable yields them at no cost (§5.2); the `<years>`-keyed measures stay at the selected horizon | `LifeHfAudit`: region, current and proposed regimen, `trial_context`, `clamped_intervals` |
| `life_preserved` | `hf_hosp_or_cv_death_risk_<years>` | `hf_hosp_or_cv_death_risk_1y…10y/lifetime`; `competing_non_cv_death_<years>`; `hf_hosp_free_life_expectancy`; `treatment_hazard_ratio` | — (`therapies` and `lvef` are caller-supplied inputs, not per-item breakdowns; decision 12 reserves `audit` for breakdowns) |
| `lmna_risk_vta` | `vta_risk_5y` | — | — |
| `lqts_diagnostic_score` | `lqts_diagnostic_points` | — | `criteria_points`, `meets_score_criterion`, `meets_qtc_criterion`, `clinical_diagnosis_supported`, `genetic_testing_indicated` |
| `pah_risk_3strata` | `mean_stratum_grade` | `estimated_1y_mortality_pct` | `total_points`, `variables_used`, `variable_grades`, `mortality_pct_range`, `intermediate_substratum` |
| `pah_risk_4strata` | `mean_stratum_grade` | `estimated_1y_mortality_pct` | `total_points`, `variables_used`, `mean_score` (raw, 2 dp), `variable_grades`, `mortality_pct_range` |
| `pesi` | `pesi_points` | — | `published_class` = e.g. `"Class IV (High Risk)"` |
| `pln_risk` | `arrhythmic_event_risk_5y` | — | — |
| `precise_dapt` | `precise_dapt_points` | — | — |
| `prevent_cvd_base10y` | `<outcome>_risk_10y` | the other four of `total_cvd`, `ascvd`, `heart_failure`, `chd`, `stroke` | — |
| `qrisk3` | `cvd_risk_10y` | — | — |
| `rcri` | `rcri_points` | `mace_risk_30d` | `criteria_present`, `mace_risk_ci`, `outcome_definition`, `model_auc` |
| `reveal2` | `pah_mortality_points` | — | — |
| `reveal2_lite` | `pah_mortality_points` | — | — |
| `score2` | `cvd_risk_10y` | — | — |
| `score2_diabetes` | `cvd_risk_10y` | — | — |
| `score2_hf` | `hf_risk_10y` | `hf_risk_30y` (`value: null` above age 59) | — |
| `score2_op` | `cvd_risk_10y` | — | — |
| `smart` | `ascvd_risk_10y` | — | — |
| `smart2` | `ascvd_risk_<years>` | the remaining nine of `ascvd_risk_1y` … `ascvd_risk_10y` — all ten come from the one linear predictor | — |
| `smart2_hf` | `hf_risk_<years>` | `hf_risk_lifetime`, `competing_non_hf_death_<years>`, `hf_free_life_expectancy` | — |
| `spesi` | `spesi_points` | — | — |

**Corrections applied 2026-10-12, against the shipped code.** Three rows were restated because the audit payload they describe is not what the corpus settled on. `khorana` ships a non-null `KhoranaAudit`, and all three calculators whose point estimate is a null measure — `khorana`, `pah_risk_3strata`, `pah_risk_4strata` — keep the **published range** as a string in that audit. The null measure's `null_reason` says a range exists but never states it, so the audit is the only place the range reaches the caller. ADR-0004 inherited the omission for `pah_risk_3strata` and is corrected to match.

### 13.1 What the map removes

- `geneva`'s and `lqts_diagnostic_score`'s duplicate band fields.
- `pah_risk_3strata` / `pah_risk_4strata`'s parallel `_get_risk_level` + `_risk_level_from_mean` pairs.
- `_PESI_RISK_LEVEL_MAP` and the step that discards the published class label.
- `score2_hf.imputed_fields` as a bespoke field (now an `Assumption`).
- Most of what ADR-0002's result subclasses were adding. The subclasses shrink to genuine per-item breakdowns.

## 14. Compatibility

**Clean break. No deprecated aliases.** The consumer is an agentic LLM reading the schema at call time, not a compiled client. Dual-writing near-identical fields creates ambiguity, which is the actual failure mode for this audience.

Made safe by: `get_calculator_schema` returning the output schema and measure keys (§11); a server version bump; README and `docs/calculators.md` examples rewritten against the settled envelope.

**No computed value changes.** The arithmetic in every module is untouched. Band *assignment* does change for a small fraction of inputs, because the old code compared an unrounded value to a threshold while displaying a rounded one; §6.3.1 records the measurement and the reasoning, and every migration commit carries its own band-delta sweep. The two source-check items in §19 are tracked separately and do not block this work.

## 15. Migration sequencing

This is one spec and one implementation plan, structured around the five batches below — the batches are the plan's shape, not separate projects. The one piece that genuinely needs its own spec and its own cycle is the input-side unification, which §12 carves out explicitly.

The envelope's weak points surface on the hardest calculators, so those go first.

| Batch | Work |
|---|---|
| **0** | `core/`: envelope, `MeasureSpec`, `BandLadder`, `Action`, `Guideline`, `Assumption`, `Warning`, band resolver, interpretation generator, envelope self-checks, parametrised contract harness. The harness runs against one migrated calculator. |
| **1** | `score2`, `geneva`, `grace2`, `prevent_cvd_base10y`, `life_hf`. These five stress every feature: context-keyed ladders, two band systems in one result, five peer outcomes, mixed internal scales, ~26 measures, a counterfactual regimen. Find envelope defects here, not in batch 3. |
| **2** | `life_preserved`, `smart2_hf`, `score2_hf`, `pah_risk_3strata`, `pah_risk_4strata`, `rcri`, `lqts_diagnostic_score`, `khorana`, `smart2`. |
| **3** | the remaining 19 bare calculators. |
| **4** | `describe_one` output schema, `score_unit` → `unit`, `euroscore_ii.gender` → `sex`, `CalculatorDescription.input_schema` rename, README + `docs/calculators.md` + `missing.md` count fix, ADR-0004. |

Test migration happens per batch; the suite stays green throughout.

## 16. Node-id verification procedure

The guideline source table marks most node ids 📄 — cited in repo prose but not confirmed against the corpus. Before a `guideline` field is filled for a calculator:

1. `ecs-guidelines_search` with the score name, `node_type: "table"`, scoped to the expected episode.
2. `ecs-guidelines_get_node` on the candidate; confirm the title names the score or its risk categories.
3. Record `definition`, `bands` and `recommendation` separately. Where they are the same node, repeat it.
4. Where no node in the corpus defines the score, set `episode: null` and fill `primary_publication` with a PMID.
5. For each band ladder, confirm the cut-offs appear in the `bands` node. Where they do not, the ladder has no source and must be flagged in `docs/calculators.md` rather than cited.

Known cases needing this treatment: `score2_diabetes` band source; `framingham_hard_chd`, `qrisk3`, `prevent_cvd_base10y` (no ESC anchor); `khorana` definition and band source.

The same procedure applies to the action pass: for each banded calculator, search the episode for the score name and record whether any recommendation or prose chunk attaches a clinical action to a threshold. Where none exists, `actions: null`.

## 17. Testing strategy

### 17.1 Existing assertions

- **249 `score` assertions** → `assert_value(result, "cvd_risk_10y", 3.7)`. Expected numbers carry over verbatim because the arithmetic does not change.
- **247 `risk_level` assertions** → `assert_band(result, key, "high", thresholds=[5.0, 10.0])`, pinning the band *and* the ladder that produced it — strictly stronger than today.
- Shared accessors in `tests/helpers/envelope.py`.

### 17.2 New cross-calculator contract suite

Parametrised over all 33 via registry discovery:

1. Every mandatory envelope field present; `scores` non-empty; keys unique.
2. `headline` matches exactly one `scores[].key`.
3. `band` non-null ⇒ `band_scale` non-null and `band ∈ band_scale`; `band` null ⇒ `band_scale` null.
4. `len(band_thresholds) == len(band_scale) - 1`, ascending.
5. `value` equals itself rounded to the measure's declared precision.
6. `unit` matches the calculator's declared unit for that measure.
7. `horizon` matches the canonical pattern **and** passes canonicalization — `<n>m` with `n >= 12` is rejected. Both checks, not the pattern alone.
8. Every generator-composed numeral in `interpretation` equals a field value of that measure; `label`, `Action.action` and the null-value `reason` are exempt as verbatim echoes (§8.4).
9. No `interpretation` contains a slug outside `band_scale` or action text not on the measure.
10. No calculator emits a sentinel band string; `"Not available"` and `"Not applicable"` are absent from the codebase.
11. Every emitted `Warning.code` is in the registered vocabulary.
12. Every `NoBandsPublished` measure key appears in at least one `no_published_risk_categories` warning; no banded measure appears in one.
13. Every clamp, cap, factor and imputation in §9.3 has a corresponding `Assumption`, asserted by feeding a triggering input.
14. `set(values) == set(measure keys)` — enforced at runtime and asserted per calculator.

### 17.3 Boundary tests

One test per band edge across the corpus (roughly 60), pinning the precision-grid convention of §6.3.

### 17.4 Golden strings

Full-string goldens for six calculators only. The rest are covered by the invariants in 17.2(8-9), which are far less brittle.

## 18. Decisions adopted

| # | Decision |
|---|---|
| 1 | Flat `scores[]` with an explicit `headline` key; no primary/secondary taxonomy. |
| 2 | Every calculator returns every measure its model can produce; selectors choose only the headline and keep their current defaults. |
| 3 | `horizon` is a canonical string, not an integer year count. |
| 4 | `direction` lives on the measure. |
| 5 | Bands are declared data; one resolver in `core/`; `_get_risk_level` deleted. |
| 6 | Thresholds are inclusive lower bounds on the measure's precision grid, and rounding precedes banding — ladder floors are unchanged, band assignment changes for ~0.07% of inputs (§6.3.1). |
| 7 | Three band states; `null` plus a standing warning replaces both sentinel strings. |
| 8 | Actions are a separate threshold ladder, each with a source. |
| 9 | `interpretation` is generated centrally, per measure, and may contain no number absent from the measure. |
| 10 | `assumptions` is a typed list, not a dict; `warnings` are `{code, message}`. |
| 11 | Clean break, no aliases. |
| 12 | `audit` stays typed per calculator; `audit: null` for the 24 calculators that have no per-item breakdown today. Adding breakdowns to `euroscore_ii` or `qrisk3` is a separate enhancement. |
| 13 | `life_hf`'s proposed-regimen measure set is **completed** to match the current-regimen set. The lifetables already exist, so this is assembly, not new arithmetic. |
| 14 | `khorana` gains `estimated_vte_risk_2.5m` as a measure. The rates (0.3–0.8% / 1.8–2.0% / 6.7–7.1%) are already quoted in the module docstring from Khorana 2015; §16 records the citation. |
| 15 | Input vocabulary and unit unification is a separate spec. |

## 19. Open items requiring source verification

These do not block the redesign. Each becomes a GitHub issue at the end of batch 1.

### 19.1 `grace2`'s six-month cap

`_calc_six_month_death` (lines 740-741) reads:

```python
# Cap at 92%
if probability > 90:
    probability = 92
```

The comment and the condition disagree about whether values in (90, 92] are capped. The `× 80/91` factor immediately above (line 736) is also undocumented in the module's prose. Both must be checked against the GRACE 2.0 publication. Until then the behaviour is disclosed as-is via `applied_factor` and `result_clamped`.

### 19.2 `reveal2` / `reveal2_lite` negative scores

Only `reveal2` can return negative points: reachable raw sum is [-6, 11] before the `score -= 2` paths, giving totals down to **-6**, and its module docstring's "-6 to +23" overstates the top of that range (reachable maximum is 17). `reveal2_lite` **cannot** go negative — its six items contribute a raw sum in [-5, 8] and it offsets by `+6`, so its reachable range is **[1, 14]**. An earlier draft of this section said "both"; the Task 25 worker computed the item contributions and showed otherwise.

Whether negative totals are inside the published REVEAL range must be checked against 2022 ESC/ERS §6.2.7 and the REVEAL publications. If outside, the input model rejects rather than the calculator clamping and warning. Until that check is done, both calculators emit a **standing** `guideline_gap` — the unverified published range is a property of the declaration, not of the call — and `reveal2` additionally reports its negative totals unclamped, pinned by a test at -6.

### 19.3 `score2` band source is uncited

`tbl_ehab484-T5` is the source of the age-stratified 2.5/7.5 and 5/10 cut-offs. The repo cites `tbl_ehab484-T23` (the recommendation table) throughout and never cites T5. Confirmed this session; the citation must be added to `docs/calculators.md`.

## 20. Consequences and risks

**Positive**

- Band vocabulary drift becomes structurally impossible: bands are data resolved by one function.
- A number cannot travel without its horizon, unit, direction, outcome and source.
- Silent arithmetic adjustments become a test failure, not a code-review miss.
- `get_calculator_schema` returning the output shape makes the contract discoverable rather than remembered.
- ADR-0002's result subclasses shrink to genuine per-item breakdowns.

**Risks**

1. **Interpretation golden strings are brittle.** Mitigated by §17.4 — invariants over goldens.
2. **Thresholds-on-the-grid reads wrong to a reviewer** (`8.01`, `3.01`). Mitigated by a comment convention at every such ladder and a boundary test per edge.
3. **Response size.** `smart2` goes from 1 measure to 10; `life_hf` is around 26. Measured after batch 1. Accepted for an LLM consumer: more tokens, strictly more information, and no judgement call about which horizons to pre-select.
4. **The action pass is the only content-heavy item.** Bounded at 24 banded calculators × ≤5 bands, and every entry needs a source or stays `null`.
5. **ADR-0002's "additive only" constraint is superseded.** ADR-0004 must restate the constraints that survive it, or a future reviewer will read ADR-0002 as still binding.
