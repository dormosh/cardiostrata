# ADR-0005: Every Vocabulary a Calculator Emits Is Closed and Registered in `core/`

**Date**: 2026-10-12
**Status**: Accepted — records a decision already in force across ADR-0004 and spec §12, which neither stated as a rule. Amended 2026-12-24: two recommendation-grade Literals added, one warning code (`instrument_superseded`).
**Related**: ADR-0004 (the envelope these vocabularies fill), ADR-0001 (`core/` as the shared layer), ADR-0003 (why they are in `core/` and not in a calculator helper); spec §9.1, §9.2, §12

## Context

A result is mostly strings drawn from a small set: a measure's unit, its direction, its horizon, a warning's code, an assumption's kind, and — on the input side — the unit a field's description states. Before this decision the corpus had two ways to get those wrong, and it had already used both.

On the output side, ADR-0004's audit (`docs/audit/result-contract-2026-10.md`) found band vocabulary written 33 times, and two sentinel strings (`"Not available"`, `"Not applicable"`) standing in for "no category is published" — clinical prose in a field a caller reads as data.

On the input side the drift was pure prose, and is still visible: `mmHg` against `mm Hg`, `percent` against `%`, `kg/m2` against `kg/m²`, `metres` against `meters`. Spec §12 then asked for a machine-readable `units` declaration on input fields, so an agent holding a value in another convention can convert it before calling. Writing that as a free-form string would have copied the existing drift into a second, machine-readable form — the one an agent trusts more.

A closed set is the only shape that makes "invented a value" a test failure rather than a review miss.

## Decision

Eight vocabularies, each registered once in `core/`, each policed by one of two mechanisms. Which mechanism, and why, is the part worth remembering:

| Vocabulary | Where | Size | Policed by | Why that mechanism |
|---|---|---|---|---|
| `Unit` (output) | `core/envelope.py:14` | 4 — `percent`, `points`, `years`, `ratio` | pydantic `Literal` | The contract has exactly four shapes a number can be. Growing it is a contract change, so the type should refuse it. |
| `Direction` | `core/envelope.py:15` | 2 | pydantic `Literal` | Same. |
| `horizon` | `core/envelope.py:49-70` | open spelling, closed pattern | model validator **and** contract invariant 7 | `HORIZON_PATTERN` is only the syntactic floor; it accepts `12m`, which §5.3 forbids. A regex cannot say "not expressible in a larger unit", so `_non_canonical_horizon` does, and the suite asserts both checks. |
| `AssumptionKind` | `core/envelope.py:48` | 4 (7 before ADR-0006 retired three in favour of ledger rows) | pydantic `Literal` | The taxonomy of "what the calculator decided"; §9.3 enumerates them and a new one means a new model behaviour class. |
| `ClassOfRecommendation` | `core/envelope.py:89` | 4 — `I`, `IIa`, `IIb`, `III` | pydantic `Literal` | An invented class is not a typo, it is a fabricated strength of a clinical recommendation. The guideline defines exactly these four in its own front table. |
| `LevelOfEvidence` | `core/envelope.py:90` | 3 — `A`, `B`, `C` | pydantic `Literal` | Same reasoning; see the copy rule below for when a grade is half-filled on purpose. |
| `Warning.code` | `core/warning_codes.py` | 32 | **contract suite only** (invariant 11, `test_contract_envelope.py:481`) | Deliberate. `Warning.code` is a plain `str` on the model so the vocabulary can grow in a calculator's own migration task without editing the envelope type. The set never shrinks. |
| `INPUT_UNITS` | `core/input_units.py` | 28 | **contract suite only** (`test_contract_envelope.py:683,701,713,730`) | Same reasoning, copied from the `Warning.code` precedent. Four tests, not one: a unit must be declared wherever the description states one, be a registered member, sit only on a field that is a quantity, and match the unit the description states. |

**The two vocabularies of units do not merge.** `Unit` describes what a *measure* is (percent, points, years, ratio — four contract shapes). `INPUT_UNITS` describes what a *guideline's own measurement* is (`mmHg`, `beats/min`, `mm/mmHg`, `mL/min/1.73 m2`). Merging them would force input conventions into output taxonomy and back.

**A new code must be argued apart from its nearest neighbour, in the comment above it.** This is the convention the existing set already follows, and it is what keeps 34 codes from collapsing into synonyms: `boundary_is_exclusive` (a published threshold is exclusive, so an input on it scores nothing) is explicitly *not* `boundary_inclusiveness_disagrees` (two sources disagree, and this calculator awards the point); `guideline_gap` (a source is incomplete or ambiguous) is explicitly *not* `recommendation_superseded` (the source is settled — it changed its mind); `criterion_limited_by_input` is neither, because nothing sits on a threshold. Write the distinction or the code is not ready to add.

**Extension procedure.**

- New `Warning.code`: add one line to `WARNING_CODES` with a comment naming the calculator that emits it, what the message must contain, and why it is not an existing code. Nothing else changes; the suite picks it up on the next run.
- New `INPUT_UNITS` entry: ASCII only (`kg/m2`, not `kg/m²`; `x10^9/L`, not `×10⁹/L`); the unit as the guideline prints it (`mL/min/1.73 m2` keeps its normalisation body, `beats/min` is spelled out); a compound unit is one string (`mm/mmHg`).
- **A grade is copied, never completed.** `Action.clazz` and `Action.level` carry what the cited node prints beside the sentence. A recommendation table prints both; an algorithm **figure** often prints a class alone — Figure 9 of the 2022 ESC/ERS pulmonary hypertension guidelines says "(Class IIa)" and no level — so a class without a level is the honest shape and is allowed, while a level with no class is refused by the model validator: it can only come from mis-reading a table's two columns. An action whose source states no grade at all (the Khorana thromboprophylaxis support in `ehac244` body prose) leaves both null rather than borrowing a neighbour's grade.
- New `AssumptionKind`, `Unit`, `Direction`, `ClassOfRecommendation` or `LevelOfEvidence`: this is a contract change, not a calculator change. It edits a `Literal` in `core/envelope.py`, and it needs a spec §9.3 entry plus a contract assertion that something produces it — ADR-0004's rule that every row of the §9.3 disclosure catalogue yields an `Assumption` or a `Warning`.

## Alternatives rejected

- **Free-form strings, checked by review** — what the corpus had. It is how `mmHg`/`mm Hg` and the two sentinel strings happened, and a machine-readable copy of that drift is worse than the prose, because an agent acts on it.
- **Policing `Warning.code` with a `Literal` on the model** — rejected: it couples the disclosure vocabulary to the envelope type, so every calculator migration that needs a new code edits the shared contract. The suite enforces the same rule with a better failure message (it names the offending value and prints the set).
- **One unit vocabulary for input and output** — rejected above; they answer different questions.
- **Per-calculator unit strings in each input model** — rejected under ADR-0003 constraint 3: shared vocabulary belongs in `core/`, not in the module that uses it.

## Consequences

- A calculator cannot invent a code, a kind, a unit, a horizon spelling or a recommendation grade. Five of the eight are refused by the type system (`Literal`s); two by the contract suite, which parametrizes over the registry, so the rule bites the moment a calculator is registered; and `horizon` by both, because a pattern alone cannot state canonicity.
- The vocabularies are the cheapest place to grow the contract: a new warning code is one line and one comment. That is intentional — disclosures are the part of the contract most likely to need extending, and the type system is kept out of their way.
- `INPUT_UNITS` is a second closed set in `core/` and will look like scope creep against ADR-0001's thin `core/`. It is the same decision ADR-0004 already made for band state and actions: declare it once, resolve it in one place, refuse anything undeclared.
- **Not in scope, and still open** (spec §12): unifying input *names* — `ntprobnp` / `nt_probnp_ng_l` / `nt_probnp_level`, `sbp` / `systolic_bp`, the three BP-medication names, the four region enums, mg/dL against mmol/L cholesterol, g/dL against mmol/L haemoglobin. That is a second breaking change of comparable size to ADR-0004's and must not be entangled with it. Closing the unit *vocabulary* was cheap; closing the field *names* is not, and nothing here pretends otherwise.
