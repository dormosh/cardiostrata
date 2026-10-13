# ADR-0004: The Base Class Assembles One Result Envelope

**Date**: 2026-10-11
**Status**: Accepted; amended 2026-10-12 (one sentence about the PAH audit payload corrected against the shipped code; the closed vocabularies it relies on are now ADR-0005); amended 2026-10-13 (the §9.3 disclosure invariant widened to ledger entries, and the `Computation` field list, by ADR-0006)
**Related**: ADR-0001 (Registry as deep module), ADR-0002 (calculator-local result subclasses — **superseded by this ADR**), ADR-0003 (calculator modules are self-contained), ADR-0005 (the closed vocabularies a calculator must draw from), ADR-0006 (the resolved-variable ledger; **amends this ADR's disclosure invariant**)
**Spec**: `docs/superpowers/specs/2026-10-10-result-contract-standardization-design.md`
**Plan**: `docs/superpowers/plans/2026-10-10-result-contract-standardization.md`
**Evidence**: `docs/audit/result-contract-2026-10.md`

## Context

`CalculatorResult` carried three fields: `score`, `score_type`, `risk_level`. Across 33 calculators those three fields were asked to say things they cannot say.

- Several models produce several numbers. `prevent_cvd_base10y` computed five outcome risks and discarded four; `smart2` computed one linear predictor and reported one of ten horizons; `life_hf` produced a lifetable and shipped a scalar.
- One `score` field forced one unit per calculator, so `score_unit` existed; 8 of the 33 models report measures in more than one unit (percent, points, years, ratio).
- `risk_level` was load-bearing where no category is published. Nine calculators have at least one measure with no published risk categories, and four — `smart`, `smart2`, `score2_hf` and `rcri` — have none anywhere. They said so by returning the sentinel strings `"Not available"` or `"Not applicable"` — clinical prose in a string field, indistinguishable from a band name.
- Band logic was written 33 times. Each `_get_risk_level` chose its own vocabulary, its own inclusivity, and — in several modules — compared the **unrounded** value to a threshold while displaying the rounded one, so a payload could read `value: 7.5, band_thresholds: [2.5, 7.5], risk_level: "high"` and contradict its own source.
- Actions and bands were conflated. `khorana` banded a patient `intermediate` while the guideline attaches thromboprophylaxis to Khorana ≥ 2, which is inside that band.

ADR-0002's answer was to let each calculator subclass the result and add fields. That made the per-item breakdown possible and left the three shared fields alone, so the drift it inherited stayed. The audit's finding is that the drift is not in the extra fields; it is in the shared ones.

## Decision

**One envelope type, assembled in one place.** `RiskResult` and `Measure` live in `core/envelope.py`. `BaseCalculator.calculate` is the only code path that builds a result: it validates the input, calls `_compute`, rounds each value to the precision its measure declares, resolves the band triple, selects the crossed actions, generates the interpretation, points `headline` at exactly one measure, and validates the envelope. A calculator returns a `Computation` of raw values; there is no path by which it returns a result model.

**A flat `scores[]` array and an explicit `headline` key.** No primary/secondary taxonomy, because several calculators have no honest primary (`prevent_cvd_base10y`'s five outcomes are peers; `rcri`'s points and its 30-day MACE rate answer different questions in different units). `headline` is a scalar key reference, not a nested object and not array position — position carries no meaning anywhere in the contract. Every calculator returns every measure its model produces for free; a selector moves the headline pointer and nothing is discarded, which is why the selectors stayed optional and why `assumptions` records which one was defaulted.

**Bands and actions are declared data.** A `MeasureSpec` declares its band state — a `BandLadder`, a `ByInput` ladder keyed on a required input, `NoBandsPublished(reason)`, or `NOT_APPLICABLE` — and its `Action(at_least, action, source)` ladder. One resolver and one interpretation generator, both in `core/resolution.py`, consume them. All 33 `_get_risk_level` implementations were deleted rather than moved, and there is no API by which a calculator writes its own band or its own sentence. Band thresholds are inclusive lower bounds stated on the measure's own precision grid, and the base rounds before it bands.

**Disclosure is a property of the declaration, not of the author's memory.** A `NoBandsPublished` measure makes the **base** emit the standing `no_published_risk_categories` warning naming every key that shares the reason; a calculator that writes that warning itself is rejected by the contract suite. Saturation and clamp disclosures are value-triggered and name every affected key. Every row of the spec §9.3 disclosure catalogue is asserted to produce an `Assumption`, a `Warning`, **or a ledger entry** — the third branch added by ADR-0006, whose three migrated rows (`unit_interpreted`, `imputed_input`, `model_capped_value`) are now stated in `variables[]` and no longer in `assumptions`.

**Clean break. No aliases.** `score`, `score_type`, `risk_level` and `score_unit` are deleted, along with the two sentinel strings; `CalculatorDescription.schema` became `input_schema` and `euroscore_ii.gender` became `sex`. Nothing old is kept alongside its replacement. Made safe by three things: `get_calculator_schema` now returns the **output** schema and the declared measure keys, so an agent reads the contract at call time instead of remembering it; the server version goes to 0.2.0; and `README.md`, `docs/calculators.md` and `missing.md` were rewritten against the real envelope, with the README examples generated from actual calls.

**`audit` stays typed per calculator, or null.** It is reserved for per-item breakdowns (`GenevaAudit.item_points`, `RcriAudit.criteria_present`, `LifeHfAudit.clamped_intervals`), not for anything the measures already carry. 25 of the 33 have `audit: null`, deliberately: `life_preserved`'s therapies and LVEF, for instance, are inputs the caller supplied, not decompositions of the computation.

## What survives from ADR-0002

ADR-0002 is **superseded, not deleted** — its Decision is unimplementable (`CalculatorResult` is gone, so there is nothing to subclass), and its Context and rejected alternatives are still the reason this envelope has a typed `audit` at all. Its constraints, and what became of each:

| ADR-0002 constraint | Status |
|---|---|
| **1. Additive only** — the base fields keep their names, types and meaning | **Superseded.** The base fields it protected are gone. The *mechanism* survives and moved: a calculator's extra fields are a typed `audit` model on `Computation`, not a subclass of the result. `pah_risk_3strata`'s `PahRisk3StrataResult` became `PahRisk3StrataAudit` holding `total_points`, `variables_used`, `variable_grades`, `mortality_pct_range`, `intermediate_substratum`. **Corrected 2026-10-12:** an earlier draft of this row said its mortality string "left the audit for a measure that is honestly `null`". Half right. The *point estimate* left, and now sits in `scores[]` as `estimated_1y_mortality_pct` with `value: null`, `bands=NOT_APPLICABLE` and a `null_reason`; the *published range* stayed, as `audit.mortality_pct_range` (`pah_risk_3strata.py:823`, `:1051`). The distinction matters to a caller, because `null_reason` says a range exists but never states it — the audit is the only place `"5-20"` reaches the payload. The same shape ships in `pah_risk_4strata` and in `khorana` (`audit.vte_risk_pct_range` beside a null `estimated_vte_risk_2.5m`), so it is a pattern, not a PAH quirk, and spec §13 has been corrected to match. |
| **2. No change to `core/`** — the base model and Registry stay untouched | **Reversed, on purpose.** The audit's whole finding is that behaviour the 33 modules each re-implemented belonged in `core/`. ADR-0003 constraint 3 already said so: shared behaviour goes in `core/`, not in a calculator helper. No shared helper module exists under `calculators/` and no calculator imports another; the corpus still imports `core/*` and the standard library only. |
| **3. Contract tests stay on base fields** — extra fields cannot become an implicit contract | **Inverted and strengthened.** The shared surface is now the entire result, and 21 invariants run against every registered calculator through `tests/test_contract_envelope.py` (14 at this ADR's date; the ledger added seven — ADR-0006). `audit` is the only place a shape may vary, and `test_describe_and_calculate_agree_on_the_measure_keys` pins the discovery promise against the call. |
| **4. Guidance goes in `warnings`, never in new control flow** | **Survives unchanged, and is now typed.** A warning is `{code, message}` with the code drawn from `core/warning_codes.py`, so a calculator cannot invent one and the contract suite rejects an unregistered code. Non-blocking notes are still data, never exceptions. |
| Rejected: **a generic `details: dict`** | **Still rejected, three times over.** `audit` is a typed model per calculator; `assumptions` is a typed list of `Assumption` records, not a dict. This is why `score2_hf.imputed_fields` became `Assumption(kind="imputed_input", …)` — and when ADR-0006 retired that kind, the imputation moved to typed `Variable` rows driven by a typed `ImputedField(value, derivation)` record, never back to a dict. |
| Rejected: **returning the breakdown only in `description` text** | **Still rejected.** Provenance is structured: `guideline.episode` / `definition` / `bands` / `recommendation` / `primary_publication` name node ids, and a score with no ESC anchor keeps `episode` null and says so on every result with a `no_esc_anchor` warning. |

## Alternatives rejected

- **Keep `CalculatorResult`, keep adding subclass fields** — ADR-0002's trajectory. Rejected: it cannot fix a shared field that is false for a third of the corpus, and 33 result shapes is the drift, not the cure.
- **Nested `primary` / `secondary` measures** — rejected: it forces a judgement about which number matters, which is the caller's job; `headline` states the calculator's pointer without pretending the others are lesser.
- **Deprecated aliases for one release** (`risk_level` beside `band`, `score` beside `scores[headline]`) — rejected: the consumer is an agent reading the schema at call time, and two near-identical fields create exactly the ambiguity that audience resolves by guessing.
- **A shared band helper under `calculators/`** — rejected under ADR-0003; `core/` is where shared behaviour belongs.
- **Declaring every horizon a lifetable can yield, for every measure** — rejected for `life_hf`: ~132 measures per call, most of them redundant complements nobody asked about. Risk families expand to every free horizon; descriptive and complement measures resolve at the selected horizon through `measures_for`.

## Consequences

**Positive**

- Band vocabulary drift is structurally impossible: bands are data resolved by one function, and the generated boundary test probes every declared ladder floor at the neighbouring points of its own precision grid.
- A number cannot travel without its label, unit, horizon, direction, outcome and source node.
- Silent arithmetic adjustment is a test failure rather than a review miss: every migration carried a band-delta sweep with the value-mismatch count at zero.
- Discovery is honest: `list_calculators` gives each measure's own unit, `get_calculator_schema` gives input and output side by side.
- The contract suite parametrizes over the registry, so a new calculator is covered the moment it is registered — and `test_harness_covers_every_registered_calculator` fails if `tests/contract/samples.py` has not gained its sample.

**Costs and known gaps, recorded rather than fixed**

1. **Payload size.** `smart2` returns ten measures; `life_hf` up to sixty. Accepted for an agent consumer, measured in the Task 11 commit body.
2. **Bucket-keyed actions are not expressible.** `MeasureSpec.actions` is one flat list, while `score2`, `cha2ds2_vasc` and `geneva` have guideline actions whose thresholds differ per bucket (age / sex / version). A flat list would attach the wrong threshold to the wrong patient — the exact failure this contract exists to prevent — so those three ship `actions: null` and their published guidance reaches the caller only through `guideline.recommendation`. That is the defect class the audit catalogued, knowingly left open, with the source nodes and per-bucket thresholds already looked up in the plan's Task 31.
3. **The action ladder is escalation-only.** `select_actions` returns what the value has crossed, so a floor-band recommendation ("ICD generally not indicated") cannot be an `Action`; it belongs in the calculator's `description`.
4. **Band assignment moved for a fraction of inputs**, because rounding now precedes banding. Every ladder floor still matches its guideline table; what changed is which value the resolver compares to it. Each migration commit carries its own sweep: the grid spelled out, the value-mismatch count (zero), and the band-only move count with its direction and the floor each move lands on. `score2`'s are all upward, `euroscore_ii`'s and `pln_risk`'s are downward, `grace2`'s are none. The correction is reported, never buried.
5. **The migration narrative stays in the code.** The residue gate that retired `risk_level`, `score_type`, `score_unit` and the two sentinel strings is **code-scoped**: `tests/test_contract_envelope.py::test_no_live_code_in_the_package_names_the_deleted_result_surface` parses each module, blanks comments and docstrings, and searches what is left. Comments and docstrings still name the deleted `_get_risk_level` and `_risk_level_from_mean` deliberately — they are the evidence for which ladder floors were reproduced unchanged, which were restated on the grid, and where each §6.6 reason string came from. What the prose owes a reader is tense: a mention of a dead symbol must read as history and must name the mechanism that replaced it. Widen that test back to comments only with a ruling that accepts losing the narrative. Its companion, the migration guard `tests/contract/migration.py` (`MIGRATED_IDS`, path-loading `load_calculator`, `preload_migrated`), was deleted in `11063cc` once all 33 calculators were on the envelope; `SAMPLE_INPUTS` moved with it to the data-only `tests/contract/samples.py`, which is not a migration artifact but the contract harness's only source of calls.

## Adding the next calculator

This ADR decides what a result is; it is not the procedure for producing one. The operational checklist — what a new module must declare, which test rejects each omission, and where the closed vocabularies live — is `docs/adr/README.md`. The vocabularies themselves are ADR-0005. Two things a new author will reach for that this contract refuses, and what to do instead:

- **A band, a sentence, or a ledger row of your own.** Not available. `Computation` (`core/base.py:311`) carries `values`, `audit`, `assumptions`, `warnings` and the five per-call ledger declarations (`derivations`, `ignored_fields`, `imputed_fields`, `defaulted_prose`, `considered_absent` — ADR-0006) and nothing else; `RiskResult(` is constructed at one site (`core/base.py:454`) and `Measure(` at one (`core/base.py:980`); `_build_variables` builds every `variables[]` row; and no calculator overrides `calculate()`. Declare a `MeasureSpec` and let `core/resolution.py` write the sentence.
- **Actions keyed to a bucket.** Not expressible yet — see known gap 2. Ship `actions: null` and put the verified thresholds in `docs/calculators.md`.
