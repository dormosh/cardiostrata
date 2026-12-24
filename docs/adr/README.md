# ADR Index

Six decisions are load-bearing for the result contract, one for module shape, one for the Registry seam. Read them in order below before touching a calculator; the checklist at the end is what the tests actually enforce.

## Status

| ADR | Decision | Status | Verified against code |
|---|---|---|---|
| [0001](0001-registry-deep-module.md) | Registry owns the whole calculator interaction surface; the server is a thin transport adapter | **Accepted**, amended 2026-10-12 | Yes — 4 public methods, one adapter (`server.py:13`) |
| [0002](0002-calculator-result-subclasses.md) | A calculator may subclass the result and add fields | **Superseded by 0004** — `CalculatorResult` is deleted, so there is nothing to subclass. Kept for its Context and its rejected alternatives | Yes — no `class CalculatorResult`; `PahRisk3StrataResult` removed in `fb00087` |
| [0003](0003-self-contained-calculator-modules.md) | Calculator modules are self-contained: no cross-calculator imports, no `_common` helpers, shared behaviour goes to `core/` | **Accepted** | Yes — AST walk finds zero cross-calculator or relative imports. **Convention only: no test enforces it** |
| [0004](0004-result-envelope-assembled-by-base-class.md) | One envelope, assembled only by `BaseCalculator.calculate`; bands and actions are declared data; clean break, no aliases | **Accepted**, amended 2026-10-12, 2026-10-13 (ADR-0006) and 2026-12-24 (known gap 2 closed by bucket-keyed action ladders; citation rendering recorded) | Yes — `RiskResult(` at one site (`core/base.py:467`), `Measure(` at one (`:1059`), zero `calculate()` overrides |
| [0005](0005-closed-vocabularies.md) | Every vocabulary a calculator emits is closed and registered in `core/`; five are policed by the type system, two by the contract suite, one by both | **Accepted**, amended by 0006 (three assumption kinds and three warning codes retired; `VariableState` joins the closed sets) and 2026-12-24 (`ClassOfRecommendation`, `LevelOfEvidence`, `instrument_superseded`) | Yes — 4-unit, 2-direction, 4-assumption-kind, 5-variable-state, 4-class, 3-level Literals; 32 warning codes; 28 input units |
| [0006](0006-resolved-variable-ledger.md) | Every response carries `variables[]` — one ledger entry per input the score was built on, with its state, raw value, used value and prose; required, not opt-in | **Accepted** | Yes — `RiskResult.variables` (`min_length=1`); rows built only by `_build_variables`; seven invariants `test_15`–`test_19`, `test_21`, `test_22` |
| [0007](0007-payload-provenance-and-typed-failures.md) | Every payload stamps its own provenance (`contract_version`, `package_version`, `corpus_stamp`); failures are typed in Python and structured across the MCP wire; inputs forbid unknown keys; each calculator carries its instrument's usage terms | **Accepted** | Yes — `RiskResult.provenance` required with no default (9 pinned key sets + `tests/test_core_errors.py`); four error codes in `core/errors.py`; `extra="forbid"` on `CalculatorInput`; `usage_terms` for all 33 ids in `tests/test_publishable_repo.py` |

**Not ADRs, but binding:** the design spec `docs/superpowers/specs/2026-10-10-result-contract-standardization-design.md` (the contract's §-numbered rules, §16's node-id verification procedure, §17.2's 14 invariants), the plan `docs/superpowers/plans/2026-10-10-result-contract-standardization.md` (task history, including the open Task 31), the ledger spec `docs/superpowers/specs/2026-10-13-resolved-variable-ledger-design.md` (§8's ledger invariants, the N1/N2 scope lines and decisions A–L) with its plan `docs/superpowers/plans/2026-10-13-resolved-variable-ledger.md` (task history and the execution rulings, 1–15), and the audit `docs/audit/result-contract-2026-10.md` (the defect classes that motivated 0004).

## Open decisions, so you do not reopen them

- **Bucket-keyed actions are the rule, not a gap.** A `ByInput` bucket maps to a `BucketLadder(band=…, actions=…)` (`core/declaration.py:155`), so each age / sex / version bucket carries its own action ladder. A `ByInput` measure that also declares a flat `MeasureSpec.actions` is refused at declaration — the two views of one measure are the drift this prevents. `score2`, `cha2ds2_vasc` and `geneva` declare theirs with the class and level the guideline prints. (ADR-0004 known gap 2, closed 2026-12-24.)
- **The action ladder is escalation-only.** `select_actions` returns what a value has crossed, so a ceiling ("early discharge at low-risk PE"), a negative ("not offered antithrombotic therapy at 0 points") or a Class III prohibition ("bleeding scores are not to be used to decide anticoagulation") cannot be an `Action`. They belong in the calculator's `description`, with their class and level in words. (ADR-0004, known gap 3.)
- **A grade is copied from the node, never completed.** `Action.clazz` / `Action.level` take what the cited node prints; a recommendation table prints both, an algorithm figure prints a class alone, and ungraded prose leaves both null. A `level` without a `clazz` is refused by the model. (ADR-0005.)
- **Citations are ids in code and names in the payload.** `guideline.*` and `Action.source` carry graph node ids; `BaseCalculator` renders them through `core/citation_index.py` (generated by `scripts/gen_citation_index.py`, never hand-edited) into "Recommendation Table 6 of the 2024 ESC Guidelines for the management of atrial fibrillation", and derives `guideline.title` / `.edition` from `episode`. Do not write the long names by hand, and do not expect the payload to show the id.
- **`[]` is not `null`.** `actions: []` means the measure has a ladder and the patient has crossed none of it; `actions: null` means no actions are declared for that measure at all. Both are meaningful and both appear.
- **Rounding precedes banding.** Ladder floors are stated on the measure's own precision grid. Band assignment moved for a fraction of inputs during migration; every ladder floor still matches its guideline table. (ADR-0004, known gap 4.)
- **Input field *names* are still inconsistent** — `ntprobnp` / `nt_probnp_ng_l` / `nt_probnp_level`, `sbp` / `systolic_bp`, four region enums. Deliberately out of scope (spec §12); a second breaking change, not entangled with the result contract. (ADR-0005.)
- **The ledger records what the score was built on, not the arithmetic that followed.** Downstream centring, scaling, log transforms and squared terms are out of scope (spec N1); `used_value` is the supplied quantity in the model's scale, never an intermediate term. PREVENT is the only calculator with a unit-conversion derivation row. Do not add derivation rows for equation internals. (ADR-0006.)
- **`audit` is exempt from the ledger's no-duplication rule.** `RcriAudit.criteria_present` and `PahRisk3StrataAudit.variable_grades` partly restate inputs and stay as they are (spec decision J); reconciling them with the ledger belongs to the deferred per-item-contribution feature. (ADR-0006.)
- **Rights are disclosed, never granted.** `LICENSE` (MIT) covers this repository's code; it cannot cover an instrument's name, a non-open-access derivation article, or ESC guideline text. `core/usage_terms.py` states, per calculator, who holds what and what their source said on a dated access, and `list_calculators`/`get_calculator_schema` return it. The ESC guideline condition is derived from whether a module declares a `guideline.episode`, so it cannot drift from the citation. Publisher supplements and the full corpus index stay out of git, evidenced by DOI plus checksum instead. (ADR-0007, `THIRD_PARTY_NOTICES.md`.)
- **A payload without `provenance` is not constructible.** There is no default, because a default would be wrong for every real result and would make the field decorative. Pre-0.3.0 payloads simply lack the field; read that as contract version 0. (ADR-0007.)
- **Absent fields are echoed only when declared candidates.** The base emits no `not_supplied` row unless the calculator names the field in `considered_absent` for that call, bounded near the model's real variable set (Rulings 2, 15). Echoing every absent optional field is the noise the design forbids. (ADR-0006.)

## Adding a calculator

Each step names the test that refuses it. Everything here is enforced by `python -m pytest tests/ -q` except the items marked *(convention)*.

**1. Sources, before any code.**
- Find the guideline nodes by the spec §16 procedure: search the episode for the score name, open the candidate node, confirm its title names the score or its risk categories, then record `definition`, `bands` and `recommendation` separately (repeat the node where they coincide). Node ids need the graph's own prefix — `tbl_…`, `chk_…`, `fig_…`, `sec_…`; a bare `ehaa612-T29` does not resolve.
- No node in the corpus defines the score → `episode: null` **and** `primary_publication` with a real PMID **and** a `no_esc_anchor` warning on every result. → `test_a_calculator_without_an_esc_anchor_says_so`, `test_guideline_names_at_least_one_source`
- For each band ladder, confirm the cut-offs appear in the `bands` node. Where they do not, the ladder has no source: name the real provenance in the `bands` string beside a resolvable node, or declare `NoBandsPublished(reason)` — never cite a node that does not print it. (`has_bled` is the worked example — the corpus calls 0–2 low, the ladder says 0–1, and the disclosure says so; `pah_risk_3strata` shows the provenance pattern, the SPAHR floors beside Table 16.)
- Run the action pass: does any recommendation attach an action to a threshold? If not, `actions: null`. If it does, copy the class and level the node prints (`clazz`/`level`), and put per-bucket thresholds on the bucket that owns them.
- Every id you write must resolve in the corpus, with its graph prefix (`tbl_`, `fig_`, `chk_`, `sec_`; `tbl_<ep>-ILT<n>` is a recommendation table, `tbl_<ep>-T<n>` an ordinary table). A "What is new" change table may be cited only with its column named, and never as an `Action.source`. A node from another episode must have that episode written into the string. → `tests/test_core_citations.py`; regenerate the citation index with `python scripts/gen_citation_index.py` after adding a citation.

**2. Module shape** (ADR-0003).
- `cardioriskmcp/calculators/<id>.py`, no leading `_` — the registry's discovery skips those (`core/registry.py:19`). *(convention)*
- Import `cardioriskmcp.core.*` and the standard library only. No other calculator module, no `_common` helper. *(convention — unenforced)*
- `name` must be unique: a duplicate raises at load, not at call (`core/registry.py:104`).

**3. Declarations** (ADR-0004).
- `guideline`, `measures: tuple[MeasureSpec, …]`, `headline` (a key or a selector), `measures_for(validated)` only if the emitted measures vary with input, `_compute(p) -> Computation`.
- **The ledger is built by the base; you declare at most five per-call facts on `Computation`** (ADR-0006): `derivations` (a field whose scale or value this call changed — per-call `unit` override included, for a selector-set supply scale), `ignored_fields` (supplied, read, discarded — the base emits the row and the `predictor_ignored` warning from the one entry), `imputed_fields` (absent, model-chosen value + calculator-authored prose), `defaulted_prose` (replaces the generated default sentence), `considered_absent` (absent fields this call would have read, with the prose saying what the model did without them). Every key must name a field of your input model **and produce a row** — `_check_derivation_keys`, `_check_ignored_fields`, `_check_imputed_fields`, `_check_defaulted_prose`, `_check_considered_absent` and `_check_overrides_ledged` reject the rest as `ResultContractError`.
- **Every input field carries a pydantic `title`** — the ledger's `label` and the input schema's human name. → `test_every_input_field_carries_a_title`
- `_compute` returns **raw** values; the base rounds each to the measure's declared `precision`. Invariant 5 only catches a value that differs from its own rounding at that precision, so pre-rounding *at* the declared precision passes silently — this one is a convention the review has to hold, and it matters because rounding early changes which band a value lands in (ADR-0004 known gap 4).
- Band state is one of `BandLadder` (`core/declaration.py:56`) / `ByInput` (`:178`, buckets keyed by `BucketLadder`, `:155`) / `NoBandsPublished(reason)` (`:117`) / `NOT_APPLICABLE` (`:152`). Floors are inclusive lower bounds on the measure's own grid → `test_band_edges_are_inclusive_on_the_declared_grid`. `NoBandsPublished` means the guideline publishes no categories; an externally-sourced ladder (GRACE's percentages, Duke's +5) is a `BandLadder` whose `bands` citation says the source is not ESC.
- A measure that cannot produce a number: `value: null` plus `null_reason`. The envelope validator refuses a null value with no interpretation.
- `NoBandsPublished` makes the **base** emit the standing `no_published_risk_categories` warning. Writing that warning yourself fails invariant 12, which asserts one warning per distinct reason naming exactly the keys that share it.
- `audit` is a typed per-calculator model, or `None`. It is for per-item breakdowns only — not for anything the measures already carry, and not for inputs the caller supplied. 25 of 33 are `null`, deliberately.

**4. Vocabularies** (ADR-0005).
- `unit`, `direction`, `horizon`, `Assumption.kind`, `Variable.state` — Literals; the model refuses anything else. `horizon` must be canonical: `12m` is rejected in favour of `1y`.
- **Retired disclosure names.** `imputed_input`, `unit_interpreted` and `model_capped_value` are in neither `AssumptionKind` nor `WARNING_CODES` — those disclosures are ledger rows now. Emitting one is a type error, and `test_21` fails the moment a vocabulary grows back, an emitted record uses a retired name, or one reappears in a result's JSON. → ADR-0006
- `Warning.code` ∈ `WARNING_CODES`; a new code is one line plus a comment arguing it apart from its nearest neighbour. → invariant 11
- Input fields carrying a quantity declare `json_schema_extra={"units": …}` from `INPUT_UNITS`, spelled to the module's rules. → `test_contract_envelope.py:683,701,713,730`
- The field is `sex`, never `gender`. → `test_no_input_model_names_the_field_gender`

**5. Tests.**
- `tests/contract/samples.py` **must** gain an entry, or `test_harness_covers_every_registered_calculator` fails. Its rules: the first sample is an input your own golden tests already pin; a calculator able to produce a null measure contributes a second sample that triggers it; a `ByInput` ladder contributes one sample per bucket; one sample per disclosure branch (`result_clamped`, `saturation_risk`, an imputation, an ignored predictor).
- The ledger invariants run against your sample automatically: `test_15` every supplied field is ledged; `test_16` ledger and `Computation` keys name real input fields; `test_17` ledger units are registered or null; `test_18` state and value presence agree; `test_19` a null derivation means the value was not rescaled; `test_21` the retired disclosure names are absent; `test_22` `ignored` entries and `predictor_ignored` warnings agree.
- Your own `tests/test_<id>.py`, using `assert_value` / `assert_band` / `assert_no_band` / `assert_action` / `assert_warning` from `tests/helpers/envelope.py` — pin the band *and* the ladder that produced it.
- Discovery must match the call: `test_describe_and_calculate_agree_on_the_measure_keys` (`test_registry.py:612`).

**5b. Rights** (ADR-0007).
- Add the instrument to `core/usage_terms.py`: status from the closed set, the rights
  holder, the sentence their source states, the URL, and the date read. If nothing is
  published, `no_terms_found` or `ask_first` — do not infer a permission.
- Then `python scripts/gen_third_party_notices.py`, which regenerates the table in
  `THIRD_PARTY_NOTICES.md` from the same data the API returns. →
  `test_every_registered_calculator_has_a_rights_entry`,
  `test_the_notices_table_matches_the_code`
- Never commit a publisher supplement, spreadsheet or full-text corpus to prove a
  coefficient claim. Record the DOI and the checksum of the file you checked against. →
  `TestNoRedistributedThirdPartyBinaries`

**6. Docs** *(partly enforced now)*.
- `docs/calculators.md`: a row for the calculator, with the verified node ids and any unsourced ladder flagged.
- `README.md`: the Available Risk Calculators table.
- `missing.md`: the score's status.
- If the version changes, three things move together: `pyproject.toml`, `cardioriskmcp/__init__.py`, and a dated `CHANGELOG.md` entry — and any change that moves a band or a grade gets an entry saying how many results move. → `test_the_changelog_covers_the_current_version`
- Generated documents are checked in CI with `--check`: `scripts/gen_citation_index.py`, `scripts/gen_readme_examples.py`, `scripts/gen_third_party_notices.py`, `tools/build_matrix_html.py`, `scripts/fetch_esc_corpus.py`.

**Gate:** `python -m pytest tests/ -q` → all green, 0 collection errors, 0 skips. The contract suite parametrizes over the registry, so your calculator is covered by all 21 invariants the moment it registers.
