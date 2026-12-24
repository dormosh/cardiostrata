# Changelog

Notable changes to CardioRiskMCP, following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and semantic versioning for the package plus an explicit envelope `contract_version`
(`core/envelope.py`) that moves when a payload's meaning moves.

## [0.3.4] — 2026-12-24

Documentation-only release: the README had drifted from the package it describes, and
nothing checked it.

### Fixed

- **The release badge advertised 0.3.0** for three releases running, and linked to the
  changelog rather than to the releases page.
- **The test count and the CI description were both stale.** The README claimed CI ran
  "four `--check` guards that keep the generated documents equal to the code"; those
  generators left the tree on 2026-12-24 with `scripts/` and `tools/`. What CI actually
  does now is stated: the suite on 3.12 and 3.13, then the wheel built, installed into a
  clean virtualenv outside the repository and used to calculate a score, then `twine
  check`.
- **A leftover smoke line** in the Quick Start printed a docstring's first line through
  `python -c`; it is gone, and the CI paragraph says what the package job really checks.
- **The `provenance` example** in the README showed `package_version` 0.3.1 beside two
  payload examples showing 0.3.3.

### Added

- `test_the_readme_badge_matches_the_version` and
  `test_the_readme_headline_counts_are_true` in `tests/test_publishable_repo.py`. The
  badge is now pinned to `__version__`, and the two headline numbers a reader meets first
  — how many calculators there are, and how many carry a recommendation class as payload
  data — are read from the registry rather than typed. The middle number on that line,
  how many instruments a guideline grades their use of, is a reading of the corpus and is
  deliberately not pinned here; `CALCULATORS.md` states the standing per card.

No calculator, band, grade, payload field or `contract_version` changed.

## [0.3.3] — 2026-12-24

A verification pass over `CALCULATORS.md` itself: every ESC claim on every card re-read
against the live guideline corpus over MCP (all 91 nodes the package cites, fetched by
`get_node`), every development reference re-resolved against PubMed or Crossref, and every
machine-checkable fact on the page compared against the declarations by an independent
audit that does not share code with the repository's own guard.

### Fixed — what the page got wrong

- **Six source-kind labels were wrong.** `euroscore_ii`, `reveal2`, `pln_risk` and
  `lmna_risk_vta` presented a verbatim quote from section prose as a "table row" or "table
  footnote"; `has_bled` quoted Table 10's *title* as though it were a component row;
  `life_preserved` quoted a column of a transposed score-overview grid as a table row. The
  sentences are genuine — each was matched in the corpus — but a reader following the label
  would have looked in the wrong place. Each now names the node the words are actually in.
- **`smart2`'s development reference had no authors.** It is the only one of the 33 that
  opened with a title; it now reads "Hageman SHJ, McKay AJ, Ueda P, et al." (Crossref,
  DOI 10.1093/eurheartj/ehac056, 27 authors). This changes the payload's
  `guideline.primary_publication`.
- **Warning lists were one call's, not the module's.** "Standing warnings on this call"
  printed the codes a single representative input produced, so `euroscore_ii`, `smart`,
  `score2_op` and others hid `saturation_risk` from a reader who never sent the input that
  triggers it. Each card now lists what the module emits across the whole sample corpus and
  says the set depends on the input; the 15 cards that disclosed nothing say so.
- **`framingham_hard_chd` and `qrisk3`** declare no ESC guideline (`episode` is null) while
  the card names the episode whose prose mentions them. Both now say the module claims no
  guideline and the payload reports that.

### Added

- **`**Guideline sources**` on all 33 cards** — every node the declarations cite, with the
  role each plays (definition, band source, recommendation, graded action) and the episode
  when a citation crosses into another guideline. This closes the last traceability gap:
  61 cited nodes, among them the table a score's items come from, were named nowhere on the
  page.
- **Four guard tests** in `tests/test_calculators_doc_agrees_with_code.py`: every cited node
  is named on its card, and every card's warning list equals what the sample corpus emits —
  each with a positive control that removes one fact and asserts it is the only offender.
  The suite is 7077 tests.

### Verified, not changed

- 30 of the 33 quoted sentences match verbatim in a node the module cites. The other three:
  `life_preserved`'s is a grid-column extraction (its cells are in Table 4), and the two
  PAH cards quote **Section 6.2.7** of the 2022 ESC/ERS PH guideline, which is *not* in
  `core/citation_index.py` and therefore not citable by a declaration — the cards now name
  the section and say the payload cites Table 16/18 and Figure 9 instead. Closing that
  properly means adding the section node to the index, which needs the corpus generator.
- All 32 PMIDs and the one DOI resolve; years, first authors, journals, volumes and page
  ranges agree with the citations (the page's expanded ranges against PubMed's abbreviated
  ones are the same ranges).
- The at-a-glance table's 33 rows agree with the cards on standing and grade, and its
  publication years agree with the citations.

## [0.3.2] — 2026-12-24

Every guideline claim in this repository was re-read against the ESC corpus by four
readers working over the whole node graph — all 33 calculators, every declared citation,
the printed class and level beside each recommendation, and where each band ladder really
comes from. That pass invalidated part of the previous grounding. `CALCULATORS.md` is the
result, and it is pinned to the code by a new guard.

### Changed — grounding that moves what a caller sees

- **`lqts_diagnostic_score`**: the score's use **is** graded. `ehac262` Recommendation
  Table 41 (Class I, Level C) makes "LQTS diagnostic score >3" a diagnostic criterion, so
  the measure now carries that action at 3.5 — the lowest reachable value above 3 on the
  score's 0.5 grid. 735 of 768 reachable totals gained the action. The module had cited
  only the ungraded section prose and reported "no class assigned to the score", which was
  false.
- **`cha2ds2_va`**: the graded rows in `ehae176` Recommendation Table 6 make the score an
  *indicator* for the anticoagulation decision (Class I, Level C at ≥2; Class IIa, Level C
  at 1). The actions no longer borrow the grade of the separate Class I, Level A
  anticoagulation row, which is conditioned on elevated risk, not on a point total.
- **`geneva`**: the Class I, Level C anticoagulation row is worded "high or intermediate
  clinical probability" — the three-level terms. It is no longer attached to the two-level
  `pe_likely` rung; that ladder now carries Table 17's PE-likely CTPA row (Class IIa,
  Level B). No band moves; every `pe_likely` result's grade changes (2 of the 4
  two-level results in the contract corpus).
- **`khorana`**: the action now carries both trial arms the guideline prints (the
  rivaroxaban arm did not reach significance) and its "further data … are warranted"
  caveat, instead of the apixaban arm alone.
- **`duke_treadmill`**: the low-risk action is copied with its two co-conditions —
  ">10 metabolic equivalents with a negative exercise ECG" — because the score alone does
  not grant it.
- **`score2`**: the description now states the recommendation's whole exclusion list
  (established ASCVD, diabetes, CKD, genetic or rarer lipid and blood-pressure disorders),
  not the first two.
- **`smart2`**: the description states that the only graded row (`ehag098` Recommendation
  Table 7, Class I, Level B) is scoped to chronic kidney disease *with* pre-existing
  atherosclerotic vascular disease, and is conditional.
- **`pah_risk_4strata`**: `guideline.bands` is no longer a bare node id. It records
  Table 18's printed rounding wording ("rounding to the next integer") against this
  module's nearest-integer choice, and gives the observed per-stratum 1-year mortality
  ranges (0-3%, 2-7%, 9-19%, >20%) their node (`ehac237` §6.2.7).
- **`pah_risk_3strata`**: the composite's ≥2.5 high floor is labelled as unprinted — the
  printed SPAHR mean-score cut-offs are 1.5-1.99 and 2.0-2.49 — and the Figure 9 action is
  copied as the three-strata (initial) branch words it.
- **`hcm_risk_scd`**: the recommendation now names `ehac262` Recommendation Table 30
  (Class I, Level C for the assessment itself; Class IIa, Level B at ≥6%; Class IIb, Level B
  at ≥4 to <6%) as the graded ladder with levels, and records that Figure 16 grades the
  <4% box too (Class IIb with ≥1 clinical risk factor) — a rung this module leaves
  action-free because an `Action` has no risk-factor condition form (ADR-0004 gap 3).
- **`lmna_risk_vta`**: `ehac262` Recommendation Table 28 (Class IIa, Level B at a 5-year
  estimated risk ≥10% with a manifest phenotype) is now cited as the graded row, with the
  distinction kept that it is conditioned on genotype and phenotype, not on this
  calculator's output.
- **`reveal2` / `reveal2_lite`**: REVEAL is not absent from `ehac237`. Table 20 prints
  "REVEAL risk score >7" (referral) and ">10" (listing); that is recorded, together with
  the fact that the 7/9 and 6/8 *category* boundaries remain the tools' own publication
  material and that Table 20's numbers must not be read as Lite 2 thresholds.
- **`dapt`**: `guideline.bands` no longer claims Table 3 "prints the PRECISE-DAPT cut-off
  only". The printed table names both instruments; only the PRECISE-DAPT column is
  machine-readable in this corpus, so the prose node stays the citable source of this
  ladder's split.
- **`prevent_cvd_base10y`**: the AHA PREVENT-HF citation in the docstring and rights row is
  relabelled as a different instrument (heart-failure risk, 2026 HF guideline, ungraded).

### Added

- `CALCULATORS.md` — the reference page: per calculator, the development paper with its
  PMID and year, the ESC guideline edition and its printed title, the ESC standing
  (recommended / named / mentioned / absent), the class and level as printed, the printed
  table or figure that is the source, the band cut-offs with their provenance, the outcome
  and horizon of every measure, and every input marked required, defaulted, imputed,
  conditionally required or omitted — the last three derived by dropping each optional
  input from a live call and reading the `variables[]` ledger.
- `tests/test_calculators_doc_agrees_with_code.py` — pins that page to the declarations:
  card coverage, citation equality with `primary_publication`, required-input lists, band
  edges, grades, and the absence of raw node ids, with a positive control.
- `primary_publication` is now declared by **all 33** calculators and guarded
  (`TestReleaseMetadata.test_every_calculator_names_its_development_paper`): a year and a
  PubMed or DOI identifier are required, so a payload always names the paper behind the
  numbers no guideline prints.
- `cardioriskmcp/core/citation_index.py`: 10 hand-added rows for the nodes this pass
  started citing (`ehac262` Recommendation Tables 28, 30 and 41, the two `ehac237` §6.2.7
  chunks, `ehaa612` Table 22, the three `ehx419` algorithm figures, `ehae176` §6.1.1),
  with labels and titles copied from the corpus exactly, source typo included.
- `tests/test_readme_agrees_with_code.py --refresh` — the README payload guard is now also
  its generator, so a refreshed block cannot be built by a different code path than the
  one that checks it.

### Fixed — citations

Seven declared publications were wrong and are replaced with primary-source records:
EuroSCORE II (fabricated author list; pages are 41(4):734-744), `rcri` (a phantom "JAMA
1999;282:1663" correction letter — the index is Lee et al., *Circulation* 1999;100(10):
1043-1049, PMID 10477528), `smart` (a title that belongs to no article — the model is
Dorresteijn et al., *Heart* 2013;99(12):866-872, PMID 23574971), `grace2` (the field held
only a website URL — GRACE 2.0 is Fox et al., *BMJ Open* 2014;4(2):e004425,
PMID 24561498), `qrisk3` (PMID 28637794 is an EMBO Journal paper on pancreatic β-cells;
QRISK3 is PMID 28536104), `pln_risk` (pages are 42(29):2842-2850), `has_bled` (pages are
138(5):1093-1100, not 1095-1100). Also corrected: `framingham_hard_chd` and `lmna_risk_vta`
gained identifiers, and `reveal2_lite`'s citation had lost its title.

### Contract

`contract_version` stays **1.0.0**: no envelope field was added, removed or re-typed. What
changed is clinical content — actions, grades and citation text — which is why this is a
minor release with the changes above rather than a contract bump.

### Verified

7073 tests pass in a clean clone; `python -m pytest tests/ -q` after the last edit;
`python -m build` and `twine check` green; the wheel installs and runs outside the
repository. Every new claim on `CALCULATORS.md` carries the node id it was read from at
the time of the pass (raw ids are stripped from the page itself and kept in the commit
message and in git history).


## [0.3.1] — 2026-12-24

Repository layout. **No calculation, band, grade, payload field or contract version
changed**, and the installed wheel is byte-for-byte the same set of modules as 0.3.0.
What changed is what a clone contains.

### Removed
- **`docs/` entirely** (68 files, 1.16 MB): `docs/plans/` and `docs/superpowers/` (the
  implementation plans and design specs behind individual calculators), `docs/agents/`
  (issue-tracker and triage notes for agent tooling), `docs/adr/` (the seven design
  records), `docs/calculators.md` (the per-module reference and node-id ledger),
  `docs/audit/` (the 2026-10 and 2026-12 grounding audits, the 33 per-calculator audit
  reports, `METHOD.md`, the calculator matrix and its HTML, the result-contract report,
  and the ESC node-graph evidence snapshot plus `PROVENANCE.md`), and `missing.md`.
  Logos moved to `.github/assets/`.
- **`scripts/` and `tools/`**: `gen_citation_index.py`, `fetch_esc_corpus.py`,
  `gen_readme_examples.py`, `gen_third_party_notices.py`, `parse_life_hf_supplement.py`,
  `smoke_installed_package.py`, `build_matrix_html.py`.
- **The guards that read those files**: `test_matrix_agrees_with_code.py`,
  `test_calculators_doc_agrees_with_code.py`, `test_build_matrix_html.py`, and the
  corpus-snapshot and provenance-file tests inside `test_publishable_repo.py` and
  `test_core_errors.py`.

### Kept, and how the guarantees survived
- **Citation integrity.** `cardioriskmcp/core/citation_index.py` is now the shipped
  artifact rather than a regenerated one. `tests/test_core_citations.py` (241 tests)
  still proves that every declared citation names a node present in that index, that a
  change table is never cited as a live recommendation, that a cross-episode citation
  names its episode, and that no raw node id reaches a caller.
- **Provenance.** The payload's `corpus_stamp` is `esc-index/ed4c6b298d`, derived from
  `citation_index.SNAPSHOT`; `tests/test_core_errors.py` pins the two together and
  records the value here, which is where it can now be read. The digest's derivation,
  the 42 source articles and their DOIs are in `git show v0.3.0:docs/audit/esc-index/PROVENANCE.md`.
- **The rights record.** `core/usage_terms.py` remains the single source; the table in
  `THIRD_PARTY_NOTICES.md` used to be compared against a generated copy and is now
  parsed row by row against the module by `tests/test_publishable_repo.py`, so it still
  cannot drift quietly.
- **README payload examples** are still compared byte-for-byte against live calls; the
  refresh command is in `CONTRIBUTING.md`.
- **A new guard**: `TestNoDanglingReferences` fails if any live file — source, README,
  notices, issue templates, CI — points at a path this repository no longer carries,
  with revision-qualified history pointers (`git show v0.3.0:docs/...`) exempt and a
  positive control proving it fires.
- **CI** keeps the full suite on 3.12 and 3.13 plus a package job that builds, installs
  into a clean virtualenv and runs the wheel from outside the repository. The five
  generator `--check` steps are gone with the generators.

Everything deleted is retrievable: `git show v0.3.0:docs/adr/README.md`,
`git ls-tree -r --name-only v0.3.0 -- docs`, `git show v0.3.0:scripts/gen_citation_index.py`.

## [0.3.0] — 2026-12-24

First public release. The headline change is grounding: a result now says which
guideline, which table, which edition and which grade it rests on, and the repository
carries the audit that checked those claims. Several calculators changed the band or
the action a given patient receives — read **Changed** before upgrading.

### Added
- **Citations as data.** `guideline.definition` / `.bands` / `.recommendation` and every
  `Action.source` declare a corpus node id and are rendered into the name the guideline
  prints: *"Recommendation Table 26 of the 2023 ESC Guidelines for the management of
  cardiomyopathies"*. A payload never carries a raw node id
  (`tests/test_core_citations.py`).
- **`guideline.title` and `guideline.edition`**, derived from `episode`. Four calculators
  rest on a 2017–2020 text and nothing in a payload used to say so.
- **`Action.clazz` / `Action.level`** from closed vocabularies (`ClassOfRecommendation`,
  `LevelOfEvidence`), copied exactly as the source prints them — a recommendation table
  prints both, an algorithm figure prints a class alone (`hcm_risk_scd`, Figure 16).
- **`ByInput` bucket ladders.** A measure keyed to an input carries its bands *and* its
  actions per bucket, so `score2`, `cha2ds2_vasc` and `geneva` now ship the graded actions
  they previously only cited in prose. A flat action list next to a bucketed ladder is
  refused at declaration.
- **`provenance`** on every result: `contract_version`, `package_version`,
  `corpus_stamp` (the digest of the guideline snapshot the citations resolved against).
- **Structured tool errors.** `calculate` and `get_calculator_schema` return
  `{"ok": false, "error": {"code": …, …}}` with codes `unknown_calculator`,
  `invalid_input`, `calculator_defect`, `internal_error`; the Python API raises matching
  classes in `core/errors.py`. "Your input" and "our bug" are now distinguishable
  without parsing a message.
- **`extrapolated_predictor` when the caller is outside a guideline's population**:
  `score2_diabetes` accepts ages 18–69, the 2023 diabetes guideline states 40–69.
- **Disclosures where the repo bands on external schemes**: `scales_disagree`
  (`has_bled`, on the 0–2 versus 0–1 low boundary the ESC text itself states),
  `guideline_gap` (`euroscore_ii`, `lqts_diagnostic_score`),
  `instrument_superseded` (`cha2ds2_vasc` under the 2024 AF guideline).
- **Console entry point** `cardioriskmcp` (`--stdio`, `--host`, `--port`) and
  `run.py`, which now shares it.
- **Audit chain and its guards**: `docs/audit/esc-grounding/` (33 per-calculator
  verdicts), `docs/audit/esc-calculator-matrix-2026-10.md` + `.html`,
  `docs/audit/esc-index/PROVENANCE.md`, and tests that pin the README, the ledger and
  the matrix to the declarations.
- `LICENSE` (MIT) and `THIRD_PARTY_NOTICES.md`; `CHANGELOG.md`; `CONTRIBUTING.md`,
  `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue templates; CI running the suite on
  Python 3.12/3.13 plus four `--check` guards and an installed-wheel smoke test.

### Changed
- **`khorana`: `high` moved from ≥3 to ≥2.** The 2022 cardio-oncology guideline defines
  "high-risk ambulatory patients (Khorana score ≥ 2)" and attaches apixaban to it. A
  2-point patient was previously reported as `intermediate` while being handed the
  high-risk action.
- **`pesi`: the respiratory-rate point follows the printed comparator.** Table 7 says
  "Respiratory rate **>30** breaths per min"; the module tested `>= 30`. A patient with a
  rate of exactly 30 now scores 20 points less — sweeping that corner, 1470 of 7168
  inputs move down one class and none move up.
- **`lmna_risk_vta` and `pln_risk` no longer report bands.** The 5.0 / 15.01 categories
  came from the papers' ROC cut-points, not from any ESC ladder; the measures now return
  `NoBandsPublished` with the reason.
- **`pah_risk_3strata` gained `estimated_1y_mortality_pct`**, banded on the mortality
  columns the 2022 PAH guideline's Table 16 prints per stratum.
- **`euroscore_ii` lost a TAVI action** keyed to a superseded 2021 recommendation and
  cites the live `<4%` footnote instead.
- **Unknown input keys are refused, not ignored.** A parameter bag reused from another
  calculator used to be quietly stripped; a caller that believes it supplied a variable
  would have reasoned from a score computed without it.
- **`run_streamable_http` binds `127.0.0.1` by default** (was `0.0.0.0`), matching the
  privacy claim in the README. Pass `--host` deliberately to expose it.
- A "not found" error lists how many calculators exist and a dozen ids instead of
  dumping the registry.

### Fixed
- Six citation claims about what the corpus does *not* print, corrected against the
  nodes themselves (`euroscore_ii`, `has_bled`, `lmna_risk_vta`, `pln_risk`,
  `score2_diabetes`, `pesi`); `duke_treadmill` now declares the 2019 CCS table that
  defines what its −10 floor means as an outcome. METHOD.md rule 10 records why an
  absence claim must name the scope searched.
- `score2_diabetes` attributed the model to "ESC 2021" throughout; every node it cites
  is the 2023 diabetes guideline.

### Deprecated / removed
- `requirements.txt` (pyproject is the single source of dependencies).
- `tools/build_matrix_html.py`'s dependence on the working directory (paths are now
  anchored to the repository).

## [0.2.0] — 2026-10-16

Development milestone, never tagged or published. Introduced the shared result
envelope assembled by the base class, the resolved-variable ledger, closed vocabularies
for units/directions/assumptions/warning codes, and the registry-based discovery
surface. Everything in that range is subsumed by 0.3.0.
