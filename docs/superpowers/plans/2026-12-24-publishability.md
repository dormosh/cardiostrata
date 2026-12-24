# Publishability Follow-on Plan (2026-12-24)

> **For agentic workers:** REQUIRED SUB-SKILL: use superpowers:subagent-driven-development or superpowers:executing-plans to implement task-by-task. Steps use `- [ ]` checkboxes.

**Goal:** make this repository something a stranger can install, trust, and republish without stepping on rights they do not hold — i.e. clear the blockers between "the grounding is correct" (the closure plan, done) and "the work is published".

**Architecture:** nothing new is invented here. Every addition follows the shape the closure established: one authoritative declaration, and the reader-facing surface generated from it and checked in CI. Provenance, error codes and instrument rights all become that kind of thing: declared once in `core/`, emitted by the tools, pinned by a test that includes its own failure case.

**Non-goals:** obtaining licences (that is the owner's action, not code's), PyPI publication (needs credentials), and any claim about legal outcomes. The rights work records what primary sources say and where, and makes the repo not-shuffle that under a rug.

---

## Task 0 — Licence file (blocker: README promises a file that does not exist)

- [x] `LICENSE`: MIT, "Copyright (c) 2026 Noman Dormosh", plus a closing paragraph stating that the grant covers code and this project's documentation only, and pointing at `THIRD_PARTY_NOTICES.md` for the corpus index, the audit quotations and the instruments.
- [x] Guard: `tests/test_publishable_repo.py::TestLicenceFiles` — the README's `[MIT License](LICENSE)` resolves, the MIT text and a named copyright holder are present, the carve-out is in the file, and `pyproject.toml` says `license = "MIT"`.

## Task 1 — Corpus provenance, and stop shipping what we cannot

- [x] `docs/audit/esc-index/nodes.jsonl` (19,823 rows, 7.1 MB) was **already gitignored and untracked**; the guards and generators that read it could not run on a fresh clone. Generate `docs/audit/esc-index/cited_nodes.jsonl`: the 100 corpus rows for every node this repository cites.
- [x] `scripts/fetch_esc_corpus.py`: `--check` (offline digest of the tracked subset, cross-reports the full local index when present), `--verify-ids [N]` (re-resolve rows against a running corpus server), `--episode EP --grow` (append newly discovered nodes to the full local file only).
- [x] `docs/audit/esc-index/PROVENANCE.md`: what the two artifacts are, that neither carries article prose, where the corpus came from (EHJ articles with DOIs, all 42 listed; retrieved 2026-10-14 through the `esc-guidelines` MCP server), file and canonical digests, how to re-derive, and the quotation policy.
- [x] Rewire `scripts/gen_citation_index.py` and `tests/test_core_citations.py` onto the subset; `.gitignore` records why the full file stays local.
- [x] Untrack the two publisher artifacts: `docs/ejhf3028-sup-0001-supinfo1.docx` (EJHF supplement, not open access) and `docs/SCORE2-HF_calculator.xlsm`. Files stay on disk; the claims they evidence are reworded as "the author's local copy, md5 …, fetch the published file and compare" in `life_hf.py`, `score2_hf.py` and `docs/calculators.md`.
- [x] Guard: `TestCorpusSnapshotShape` (no `content` field, no field over 400 chars, every cited id in the subset, every episode used has a DOI, PROVENANCE digest equals the payload's stamp) and `TestNoRedistributedThirdPartyBinaries` (those three paths untracked, and no tracked `.docx/.xlsm/.xlsx/.pdf/.zip/.pptx` at all).

## Task 2 — Rights research, and make it part of the API

- [x] Primary-source sweep of all 33 instruments (accessed 2026-12-24), recorded with URLs. Findings that matter: ESC copyright page — guideline content is "personal and educational use only", **no commercial use**, no reproduction without written permission, with a separate AI/CDS licensing framework; **QRISK®** (Nottingham/EMIS, Endeavour Predict) forbids using the site as a web service or for developing/testing software; **EuroSCORE II** (Royal Papworth) forbids copying/derivatives and any commercial use, registered trademarks; **PREVENT™** (AHA) grants a limited non-transferrable right, requires their attribution/version notice/disclaimer, forbids direct monetisation; **GRACE 2.0** terms PDF unreachable; **LMNA-risk VTA** page has no terms at all; **U-Prevent** (SMART2 hosting) terms unreadable; REVEAL 2.0 paper not OA; LIFE-HF supplement not OA; **Framingham** risk scores need no permission or fee but forbid endorsement claims; SCORE2-HF article is CC BY 4.0.
- [x] `cardioriskmcp/core/usage_terms.py`: closed status vocabulary (`licence_required`, `ask_first`, `attribution_only`, `no_terms_found`), one entry per calculator with holder, the source's sentence, URL, access date and trademark where claimed; `terms_for(id, declares_esc_episode)` adds the ESC guideline condition **derived from the module's own declaration**, so it cannot drift.
- [x] `list_calculators` and `get_calculator_schema` return `usage_terms`; `CalculatorRegistry.declares_guideline()` supports it.
- [x] `THIRD_PARTY_NOTICES.md`: what MIT does and cannot cover; the ESC paragraph quoted; trademark disclaimers; the generated per-instrument table (grouped worst-first: 10 `licence_required`, 7 `ask_first`, 2 `attribution_only`, 14 `no_terms_found`); the three files not redistributed with their verification routes; a numbered pre-ship action list.
- [x] `scripts/gen_third_party_notices.py` renders that table from the same data the API returns; `--check` in CI.
- [x] Two wrong attributions found during the rights pass and fixed in code, because attribution is the condition of every licence that permits reuse: `khorana` → *Blood* 2008;111(10):4902-4907 (PMID 18216292), not the JCO article; `hcm_risk_scd` → O'Mahony et al., *Eur Heart J* 2014;35(30):2010-2020 (PMID 24126876), not "Ojaha B, Circulation 2015" — the module docstring and a new `primary_publication` now carry the right reference.
- [x] Guard: `TestInstrumentRightsCoverage` — the entries cover exactly the registered calculators, every entry has holder/URL/date and a note long enough to act on, the notices table equals the generated one, and every trademark claimed somewhere is disclaimed in the file.

## Task 3 — Failure and provenance as contract (ADR-0007)

- [x] `RiskResult.provenance` — `contract_version` (`core/envelope.CONTRACT_VERSION = "1.0.0"`), `package_version`, `corpus_stamp` (`esc-index/<first 10 of the canonical digest>`); required, no default.
- [x] `core/errors.py`: `UnknownCalculatorError` (bounded id sample), `InvalidInputError` (per-field `field`/`type`/`message`), `CalculatorDefectError`, `InternalCalculatorError`; all `ValueError`s, all with `.as_payload()`.
- [x] `CalculatorInput.model_config` → `extra="forbid"`; the `score2_hf` test that pinned the old "extras ignored" behaviour was replaced with the refusal, with the reasoning in the docstring.
- [x] `server.py`: the two failure-returning tools; `run_streamable_http` binds `127.0.0.1`; `main(argv)` with `--stdio` / `--host` / `--port`, wired to `[project.scripts]` and to `run.py`.
- [x] ADR-0007 written; ADR index row, open-decisions bullets and the author checklist updated.
- [x] Tests: `tests/test_core_errors.py` (codes, payload shapes, the tool layer returning rather than raising, stamp equals the CI digest, `provenance` required) + the 9 envelope key-set pins re-pinned + 2 server pins.

## Task 4 — Packaging, CI, release history

- [x] `pyproject.toml`: `[build-system]` pinned, `license = "MIT"` (metadata: `License-Expression: MIT`, `License-File: LICENSE`), `[project.scripts]`, `[project.urls]`, `[tool.setuptools.packages.find] include = ["cardioriskmcp*"]` (wheel ships 46 files, no docs/tests), upper bounds on both runtime deps, `dev` extra gains `build`.
- [x] `requirements.txt` deleted (duplicate source of truth); `run.py` delegates to `server.main()`.
- [x] `.github/workflows/ci.yml`: pytest on 3.12 and 3.13; five `--check` steps (citation index, README examples, matrix HTML, notices table, corpus digest); a `package` job that builds the wheel, installs it into a clean venv and runs `scripts/smoke_installed_package.py` from `/tmp` — the wheel must work with no repository tree present.
- [x] `CHANGELOG.md` with a 0.3.0 entry that separates **Added** from the behaviour changes a consumer must notice (`khorana` high 3 → 2; `pesi` respiratory-rate boundary; LMNA/PLN bands withdrawn; unknown keys refused; loopback default), plus a note that 0.2.0 was never tagged or published.
- [x] Version `0.3.0` in `pyproject.toml` and `cardioriskmcp/__init__.py`; `test_the_version_is_stated_once_and_matches` and `test_the_changelog_covers_the_current_version` keep them together; tag `v0.3.0`.

## Task 5 — Community surface

- [x] `CONTRIBUTING.md`: the six non-negotiables (grade copied as printed; cite a node; change tables; absence claims name their scope; band/grade changes need a sweep and a count; rights are part of the change), the regenerate-then-test command list, the positive-control rule, and what will not be merged.
- [x] `SECURITY.md`: supported versions; the four-surface threat model (wrong clinical output as the serious defect class, exposure/bind defaults, patient data in whatever you put in front, bounded deps); private advisory route; out-of-scope list.
- [x] `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1) and `.github/ISSUE_TEMPLATE/`: `bug-report`, **`grounding-disagreement`** (what this repo claims, which node you disagree with, what follows, and the "if you claim absence, say which episodes you searched" line), `calculator-request` (including the rights question), `rights-concern`; `config.yml` closes blank issues.

## Task 6 — README and reference brought current

- [x] Badges: CI, release. Quick Start: install paths, the console script, `--stdio`, loopback default, "no PyPI release yet". Stdio clients: `cardioriskmcp --stdio` replaces the `fastmcp`-CLI workaround.
- [x] New sections: *Provenance: what produced this number*, *Failure, as data*, *Rights: what the MIT licence does not cover*, *Governance and history*; Privacy & Security corrected (no authentication, treat request payloads as health data).
- [x] `docs/calculators.md`: a "What every payload says about itself" section ahead of the node-id ledger.
- [x] Payload examples regenerated; `test_no_graph_node_id_survives_in_the_readme` still green.

---

## Verification

- `python -m pytest tests/ -q` → green, no skips (count printed by the run).
- Fresh-clone run: tracked files copied to a clean directory → `pytest tests/test_publishable_repo.py tests/test_core_citations.py tests/test_matrix_agrees_with_code.py`, all five `--check` steps, wheel build, install into a clean venv, `smoke_installed_package.py` from `/tmp` (band `high`, edition `2020`, `contract_version 1.0.0`, `corpus_stamp esc-index/ed4c6b298d`).
- `git ls-files` contains no publisher binary and no full corpus index.

## Still blocked, and not code's to unblock

1. **ESC terms for anything beyond personal/educational use.** 30 of 33 modules declare an ESC edition and cite its tables; the audit documents quote guideline sentences. Personal research use is the case the ESC page permits; a product or paid deployment goes through the ESC licensing framework (OUP for reproduction).
2. **Four named holders to clear**: Endeavour Predict / Nottingham / EMIS (QRISK), Royal Papworth (EuroSCORE II), AHA (PREVENT), U-Prevent (SMART2 hosting).
3. **Seven `ask_first` owners** to write to: GRACE 2.0, LMNA-risk VTA, PLN risk, REVEAL 2.0, REVEAL Lite 2, LIFE-HF (Wiley/EJHF), the SCORE2 family papers that are not open access.
4. **PyPI publication and a GitHub release**: credentials and a push, not engineering.
5. Repo hygiene carried from the closure: the "verification pass" habit (a claim of absence needs a named scope) is now METHOD rule 10 and a template line, but a second pass over the *usage_terms* wording is worth doing before anyone reads the notices file as settled.
