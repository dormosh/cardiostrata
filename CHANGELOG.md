# Changelog

Notable changes to CardioRiskMCP, following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and semantic versioning for the package plus an explicit envelope `contract_version`
(`core/envelope.py`) that moves when a payload's meaning moves.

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
