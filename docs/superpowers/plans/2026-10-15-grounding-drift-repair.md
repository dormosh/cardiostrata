# Grounding Drift Repair Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the gap between what the calculators declare, what the ESC node graphs actually say, and what the README, `docs/calculators.md` and the calculator matrix tell a reader — and add the guard that stops the three layers drifting apart again.

**Architecture:** Three layers exist and each is authoritative for something different. `cardioriskmcp/calculators/*.py` carries the machine-readable grounding (`Guideline(episode, definition, bands, recommendation, primary_publication)`, `BandLadder`, `Action(at_least, action, source)`). `docs/audit/esc-grounding/<id>.md` carries the per-calculator verdict for each declared element. `docs/audit/esc-calculator-matrix-2026-10.md` → `tools/build_matrix_html.py` → `.html` renders a cross-calculator view. The matrix reads the **code**, so a code defect is reproduced faithfully and an audit verdict is lost. This plan fixes the four code declarations the audits already rejected, propagates the corrected facts to the two human-facing docs and the matrix, and adds a test that fails when the matrix and the code disagree.

**Tech Stack:** Python 3.12, Pydantic v2, pytest. No new dependencies.

**Spec:** `docs/audit/esc-calculator-matrix-2026-10-verified.html` §V (the ten corrections) and §E (the five resolved trust cells); per-calculator verdicts in `docs/audit/esc-grounding/euroscore_ii.md`, `pah_risk_3strata.md`, `duke_treadmill.md`. Design doc sections cited inline (§6.2, §6.3, §7, §9.x) are the existing design record referenced by the ADRs.

## Global Constraints

- No arithmetic, coefficient, lookup-table, input-model or response-shape change. Every number a calculator returns stays bit-identical unless a task says otherwise. `tests/contract/samples.py` golden values must not move.
- `Action` is escalation-only: `at_least` is an inclusive floor on the measure's precision grid (design §6.3, §7). There is no ceiling form; a `<`-keyed recommendation is documented in prose, never forced into an `Action`.
- A band floor with no ESC source keeps its numeric value but must name its real provenance (the SPAHR adaptation, the Hayes convention, the score's own publication) — the pattern already used by note ⁴ in `docs/calculators.md`.
- `source` on an `Action` and every `Guideline` node id must be a node that states the claim **as current text**. A "What is new" change table (`tbl_*-T3`, `tbl_*-T4`, `tbl_*-T5`) may be cited only with the column it came from named, e.g. `tbl_ehaf194-T4 (2021 column; superseded in 2025)`.
- Node ids are written with the `tbl_` / `chk_` / `fig_` prefix the graph uses.
- Commit after each task. One task per commit.

## Review Focus

The failure modes no task's arithmetic tests exercise, most likely to bite first:

- **A cited node is a change table and the quoted sentence sits in the superseded column.** Expect: the action is not emitted, and the citation names the column and the year it was withdrawn. (Task 1, Task 2.)
- **A band floor is attributed to a table that prints no such number.** Expect: the floor keeps its value, `guideline.bands` names the node that *does* print what it supports, and the unsourced floor is named as an external convention. (Task 3, Task 4.)
- **A class/level is attached to a row whose subject is a treatment, not the score.** Expect: the grade is either dropped or restated with its true subject in parentheses. (Task 2, Task 5.)
- **A measure with an inverted direction (`higher_is_better`) carries an `at_least` action.** Expect: the action reads as the *low*-severity end of the scale, and a test pins the sentence it produces. (Task 4.)
- **A summary count silently excludes rows it does not recognise.** Expect: the classifier is exhaustive and the parts sum to the row count, asserted in a test. (Task 8.)
- **The matrix restates a code declaration an audit already rejected.** Expect: a test that fails when the two disagree. (Task 10.)

---

## Task 1: EuroSCORE II — retire the superseded TAVI action

**Files:**
- Modify: `cardioriskmcp/calculators/euroscore_ii.py` (`IN_HOSPITAL_MORTALITY_PCT.actions`, the comment block above it)
- Modify: `tests/test_euroscore_ii.py:365-374` (`test_the_high_rung_declares_the_published_action`)
- Modify: `tests/contract/samples.py` (any EuroSCORE II sample asserting a crossed action near 8.01)

**Interfaces:**
- Consumes: `Action`, `MeasureSpec` from `cardioriskmcp.core.envelope` / `declaration`.
- Produces: `IN_HOSPITAL_MORTALITY_PCT.actions == []`. Downstream, `Measure.actions` for `in_hospital_mortality_pct` is an empty list, not null (design §5.4), and the base's interpretation ladder template runs without a band clause (`cardioriskmcp/core/base.py:1011`).

- [ ] **Step 1: Rewrite the failing test.** Replace `test_the_high_rung_declares_the_published_action` with `test_no_action_is_declared_on_the_high_rung`, asserting `IN_HOSPITAL_MORTALITY_PCT.actions == []` and, in the docstring, the reason: `tbl_ehaf194-T4` is the 2025 "What is new" change table; the `>8% → TAVI` sentence is in its **2021** column (Class I, Level A) and the 2025 column replaces it with "TAVI is recommended in patients ≥70 years of age with tricuspid AV stenosis, if the anatomy is suitable" — no surgical-risk percentage anywhere.
- [ ] **Step 2: Run it, confirm it fails** on the current one-element action list: `pytest tests/test_euroscore_ii.py::TestMeasureDeclaration::test_no_action_is_declared_on_the_high_rung -v`.
- [ ] **Step 3: Delete the `actions=[Action(...)]` argument** from `IN_HOSPITAL_MORTALITY_PCT` and rewrite the comment above it to state the superseded-column finding and why the `<4%` SAVR row still cannot be expressed (ceiling, design §7).
- [ ] **Step 4: Add a payload-level test** `test_a_high_rung_result_carries_no_action` in the envelope class: call with `ON_HIGH_FLOOR`, `get_measure(result, KEY).actions == []`.
- [ ] **Step 5: Run the whole file**, `pytest tests/test_euroscore_ii.py -v`; fix any `tests/contract/samples.py` EuroSCORE expectation that asserted a crossed action.
- [ ] **Step 6: Commit** — `fix(euroscore_ii): drop the TAVI action keyed to a superseded 2021 recommendation`.

## Task 2: EuroSCORE II — re-anchor bands and recommendation citations

**Files:**
- Modify: `cardioriskmcp/calculators/euroscore_ii.py` (`guideline = Guideline(...)`)
- Modify: `tests/test_euroscore_ii.py:471-486` (`test_guideline_is_anchored_to_the_2025_vhd_episode`)

**Interfaces:**
- Consumes: `Guideline` (`cardioriskmcp/core/envelope.py:168`).
- Produces: `guideline.bands` and `guideline.recommendation` strings that Task 10's drift test will compare against the matrix row.

- [ ] **Step 1: Rewrite the failing test.** Assert:
  - `guideline.bands == "tbl_ehaf194-ILT4 (footnote ᴅ: low surgical risk = STS-PROM and EuroSCORE II <4%)"`
  - `"2021" in guideline.recommendation` and `"superseded" in guideline.recommendation`
  - `guideline.definition == "chk_023_01_1a65491a"` (unchanged)
- [ ] **Step 2: Run it, confirm it fails** against `bands="tbl_ehaf194-T4"` and `recommendation="tbl_ehaf194-ILT4 (Class I, Level B)"`.
- [ ] **Step 3: Rewrite the `Guideline(...)` block.** `recommendation` becomes a string that names the grade's true subject — the `SAVR <70 y if surgical risk is low` row is Class I, Level B, and **no node assigns a class to using EuroSCORE II**; `chk_023_01_1a65491a` calls it "the most common" model, ungraded. Keep `primary_publication` (Nashef 2012).
- [ ] **Step 4: Run the file**, confirm green.
- [ ] **Step 5: Commit** — `fix(euroscore_ii): cite the live <4% footnote, not the change table`.

## Task 3: PAH three-strata — attribute the composite ladder to SPAHR

**Files:**
- Modify: `cardioriskmcp/calculators/pah_risk_3strata.py:1044-1048` (the "Table 16's bands are 1.0 to <1.5…" comment), `guideline = Guideline(...)`, `description`
- Modify: `tests/test_pah_risk_3strata.py:84` (the "published prose" docstring), `:274` (`assert "1.0 to <1.5" in desc`), and the guideline-assertion test

**Interfaces:**
- Consumes: `BandLadder`, `Band`, `Guideline`.
- Produces: `guideline.bands` naming both nodes; `MEAN_STRATUM_GRADE` ladder floors unchanged at `1.5` / `2.5`.

- [ ] **Step 1: Write the failing test** `test_the_composite_ladder_is_attributed_to_spahr`: assert `"SPAHR" in guideline.bands` and `"tbl_ehac237-T16" in guideline.bands`, and assert the module's `description` still states the numeric floors.
- [ ] **Step 2: Run it, confirm it fails** — `bands` is currently the bare `"tbl_ehac237-T16"`.
- [ ] **Step 3: Correct the attribution.** `tbl_ehac237-T16` prints the three strata and their estimated 1-year mortality columns (**Low <5%, Intermediate 5–20%, High >20%**) and **no composite score, no points row and no 1.5/2.5 floors**; the mean-of-grades construction and its floors are the Swedish PAH Registry (SPAHR) adaptation. Set `bands` to name both, and rewrite the comment so it no longer claims Table 16 prints the floors. Leave `definition="tbl_ehac237-T16"`.
- [ ] **Step 4: Soften the action citation.** In `MEAN_STRATUM_GRADE.actions`, keep `at_least=2.5` and `source="fig_ehac237-f9"`, and add a comment line recording that `fig_ehac237-f9` conditions the Class IIa branch on the **High stratum**, so 2.5 is a derived proxy for that stratum, not a published threshold.
- [ ] **Step 5: Run** `pytest tests/test_pah_risk_3strata.py -v`; confirm green and that no band assignment moved.
- [ ] **Step 6: Commit** — `fix(pah_risk_3strata): name SPAHR as the source of the composite floors`.

## Task 4: Duke Treadmill — narrow the bands attribution and refresh the stale audit

**Files:**
- Modify: `cardioriskmcp/calculators/duke_treadmill.py` (`guideline = Guideline(...)`, comment)
- Modify: `docs/audit/esc-grounding/duke_treadmill.md` (the declaration block at lines 7–12 and the verdict row at line 30)
- Modify: `tests/test_duke_treadmill.py` (guideline-assertion test)

**Interfaces:**
- Consumes: `Guideline`, `BandLadder` (rungs ordered `high` / `moderate` / `low`, floors `-10.0` and `5.0`, `direction="higher_is_better"`).
- Produces: an audit file whose quoted action matches the code, so a future reader is not sent chasing a defect that no longer exists.

- [ ] **Step 1: Write the failing test** `test_only_the_minus_ten_floor_is_attributed_to_esc`: assert `guideline.bands` names `tbl_ehae177-ILT14` **and** says the `5.0` floor is the Hayes convention, not ESC text.
- [ ] **Step 2: Run it, confirm it fails** against the bare `"tbl_ehae177-ILT14"`.
- [ ] **Step 3: Update `guideline.bands`** accordingly; leave `recommendation="tbl_ehae177-ILT14 (Class I, Level B)"` — the audit confirms that row.
- [ ] **Step 4: Add the inversion pin** `test_the_low_rung_action_reads_on_the_inverted_axis`: call with a high (best-prognosis) Duke input, `assert_action(result, SCORE_KEY, 5.0, "chk_021_03_6bfde87d")`, and assert the action string is the *good-prognosis* sentence — not a revascularization suggestion. This is the behaviour the audit file still believes is broken.
- [ ] **Step 5: Refresh `docs/audit/esc-grounding/duke_treadmill.md`.** Replace the quoted `Action(at_least=5.0, "coronary revascularization may be considered to improve prognosis", …)` with the action the module actually declares, and change the "highest-priority item" verdict to *resolved*, pointing at the Step 4 test.
- [ ] **Step 6: Run** `pytest tests/test_duke_treadmill.py -v`; commit — `fix(duke_treadmill): scope the ILT14 citation and retire a stale audit finding`.

## Task 5: README — correct the grade column

**Files:**
- Modify: `README.md:553` (`grace2`), `:556` (`euroscore_ii`), `:569` (`duke_treadmill`)

**Interfaces:**
- Consumes: the post-Task-2 `guideline.recommendation` string.
- Produces: the three cells Task 10 compares against the code.

- [ ] **Step 1: `grace2`** — replace `Class I, Level A` with `no class for the score; IIa, A at GRACE >140 (2023)`. The code already carries this; the README contradicts it.
- [ ] **Step 2: `euroscore_ii`** — replace `Class I, Level B (low-risk SAVR)` with `no class for the score; <4% defines low surgical risk (ILT4 fn ᴅ)`.
- [ ] **Step 3: `duke_treadmill`** — keep `Class I, Level B` and add `(−10 floor only; +5 is external)`.
- [ ] **Step 4: Verify** by reading the three rows back and diffing the grade column against each module's `guideline.recommendation`.
- [ ] **Step 5: Commit** — `docs(readme): align the grade column with the code's guideline declarations`.

## Task 6: `docs/calculators.md` — ledger rows and the EuroSCORE section

**Files:**
- Modify: `docs/calculators.md:33` (`euroscore_ii` ledger row), `:38` (`pah_risk_3strata`), `:46` (`duke_treadmill`), `:713-734` (EuroSCORE II section)

**Interfaces:**
- Consumes: post-Task-1/2/3/4 declarations.
- Produces: prose that agrees with the code, including the note ⁴ pattern extended to cover the `>8%` boundary.

- [ ] **Step 1: Ledger rows.** `euroscore_ii` action column becomes `none: the >8% TAVI row is 2021 text, withdrawn in 2025`; bands column becomes `tbl_ehaf194-ILT4 fn ᴅ`. `pah_risk_3strata` bands column becomes `tbl_ehac237-T16 (strata + mortality) + SPAHR (floors)`. `duke_treadmill` bands column gains the note-⁴ marker it already carries plus the narrowed scope.
- [ ] **Step 2: EuroSCORE II section.** The paragraph at `:725-734` correctly observes that both boundaries come from `T4`, then draws the wrong conclusion. Rewrite it: `T4` is the change table; the `>8%` sentence is the **2021** column and the 2025 column keys TAVI on age ≥70, tricuspid morphology and anatomy with no percentage. State that the action was therefore removed, and that `ehab368` §12.3.1 (`chk_103_02_92555a7c`) is 2021 heart-failure text, not a current VHD recommendation.
- [ ] **Step 3: Cross-check** every class/level string in the ledger table against the module it names.
- [ ] **Step 4: Commit** — `docs(calculators): record the superseded TAVI rule and the SPAHR floors`.

## Task 7: Matrix source — apply the ten verified corrections

**Files:**
- Modify: `docs/audit/esc-calculator-matrix-2026-10.md` (§A rows `dapt`, `euroscore_ii`, `grace2`, `rcri`, `life_hf`, `score2_diabetes`, `duke_treadmill`; §B rows `grace2`, `pah_risk_3strata`, `pah_risk_4strata`, `score2`, `score2_op`, `euroscore_ii`, `khorana`; §D items 7–9; §E replaced)

**Interfaces:**
- Consumes: §V of `docs/audit/esc-calculator-matrix-2026-10-verified.html`.
- Produces: the markdown `tools/build_matrix_html.py` renders; Task 9 regenerates the HTML from it.

- [ ] **Step 1: Apply the ten §V corrections** to the markdown, keeping the existing table shape and the `**bold**` prefixes the stats classifier keys on.
- [ ] **Step 2: Add §V** to the markdown as a section, so the correction log survives regeneration instead of living only in the forked HTML.
- [ ] **Step 3: Replace §E** with the resolved trust-cell table (all five read; `grace2` was a false negative).
- [ ] **Step 4: Append the five new §G rows** (`fig_ehad191-f8`, `chk_084_02_b3e5296c`, `tbl_ehad192-T12`, `fig_ehab368-f16`, `chk_072_06_e8525f19`).
- [ ] **Step 5: Commit** — `docs(audit): apply the verification pass to the matrix source`.

## Task 8: `build_matrix_html.py` — exhaustive stats and a sum assertion

**Files:**
- Modify: `tools/build_matrix_html.py:79-102` (`stats`)
- Create: `tests/test_build_matrix_html.py`

**Interfaces:**
- Consumes: `parse_section` output (`("table", headers, rows)` tuples).
- Produces: `stats(sections) -> str` and a new `classify_bands(rows) -> dict[str, list[str]]` keyed `fully` / `partial` / `none`, each value the row codes in that bucket, so the counts are total by construction. A row whose ESC band exists but contradicts the code's ladder (`khorana`) stays in `none` and is flagged by a separate `conflict` count.

- [ ] **Step 1: Write the failing test** `test_band_classes_partition_every_row`: run `classify_bands` over the real §B rows and assert the three buckets are disjoint, cover all 33 rows, and that no row falls through unclassified.
- [ ] **Step 2: Run it, confirm it fails** — the current three prefix patterns (`**yes`, `**(partly|half|thresholds yes)`, `**no`) leave `reveal2` uncounted, so the parts sum to 32.
- [ ] **Step 3: Replace the three independent `col()` counts** with one classifier that returns a bucket per row and raises `ValueError` on an unrecognised cell; derive the counts from it. Add the same total check for the endorsement column.
- [ ] **Step 4: Run** `pytest tests/test_build_matrix_html.py -v`; then `python tools/build_matrix_html.py` and confirm the stat bar's bands sum equals the calculator count.
- [ ] **Step 5: Commit** — `fix(tools): matrix stats no longer silently drop unclassified rows`.

## Task 9: Regenerate the matrix HTML and retire the fork

**Files:**
- Regenerate: `docs/audit/esc-calculator-matrix-2026-10.html`
- Delete: `docs/audit/esc-calculator-matrix-2026-10-verified.html`, `docs/audit/esc-calculator-matrix-2026-10 copy.html`

**Interfaces:**
- Consumes: Task 7's markdown, Task 8's tool.
- Produces: one HTML artifact, generated, with §V inside it.

- [ ] **Step 1: Extend `tools/build_matrix_html.py`** with the `v-chg` change-marker CSS and the §V section renderer, so the corrected view is a property of the generator, not of a hand-edited file.
- [ ] **Step 2: Regenerate** — `python tools/build_matrix_html.py`.
- [ ] **Step 3: Verify** the regenerated HTML contains §V, the corrected `grace2` §B row, and a stat bar whose bands sum to 33.
- [ ] **Step 4: Delete the two forks** — the hand-built `-verified.html` (its content now comes from the generator) and the stray `…-10 copy.html` backup.
- [ ] **Step 5: Commit** — `chore(audit): regenerate the matrix from the corrected source; retire the forks`.

## Task 10: Drift guard — matrix rows must agree with the code

**Files:**
- Create: `tests/test_matrix_agrees_with_code.py`

**Interfaces:**
- Consumes: the registry of calculators (`cardioriskmcp/calculators/__init__.py`), `Guideline` fields, and `docs/audit/esc-calculator-matrix-2026-10.md` §A/§B parsed the same way `tools/build_matrix_html.py` parses them.
- Produces: the invariant that stops this whole class of bug.

- [ ] **Step 1: Write the test** with three assertions per registered calculator:
  - every node id appearing in its §A/§B cells is a substring of one of its `guideline` fields, or is listed in an explicit `MATRIX_ONLY_NODES` set with a reason;
  - if the §A grade cell contains a `Class I` / `IIa` / `IIb` / `III` string, that string appears in `guideline.recommendation`;
  - every §G node id resolves in the corresponding episode graph under `/home/noman/projects/esc-scraper/node_graphs/`.
- [ ] **Step 2: Run it** — `pytest tests/test_matrix_agrees_with_code.py -v`. Expected: green after Tasks 2, 5, 6, 7; if red, the disagreement is the drift and the code side wins unless the audit says otherwise.
- [ ] **Step 3: Skip the test cleanly** when the node-graph directory is absent, with a reason string, so CI without the corpus still passes.
- [ ] **Step 4: Commit** — `test: pin the matrix against the calculators' own guideline declarations`.

## Task 11: METHOD.md — the change-table rule

**Files:**
- Modify: `docs/audit/esc-grounding/METHOD.md` (the "Retrieval rules (learned the hard way)" section at line 21)

**Interfaces:**
- Consumes: nothing.
- Produces: the written rule the next audit pass follows.

- [ ] **Step 1: Add the rule** under the retrieval rules: a `tbl_*-Tn` node titled "New recommendations" or "Revised recommendations" is a **change table**. Its left column is superseded text. Quote it only with the column named, and never as the source of a live `Action`.
- [ ] **Step 2: Add the companion rule:** a class/level may be recorded against a score only when the recommendation's subject **is** the score. When the subject is a treatment and the score appears in a footnote defining a term, record it as such.
- [ ] **Step 3: Cross-link** both rules to `docs/audit/esc-grounding/euroscore_ii.md`, which found the violation and was not acted on.
- [ ] **Step 4: Commit** — `docs(method): a change table is never a live recommendation`.

---

## Explicitly out of scope

No change is implied for the arithmetic, inputs or outputs of `grace2`, `score2`, `score2_op`, `score2_diabetes`, `life_hf`, `life_preserved`, `dapt`, `precise_dapt`, `rcri`, `khorana`, `geneva`, `pesi`, `spesi`, `hcm_risk_scd`, `lmna_risk_vta`, `pln_risk`, `lqts_diagnostic_score`, `pah_risk_4strata`, `reveal2`, `reveal2_lite`, `smart`, `smart2`, `smart2_hf`, `cha2ds2_va`, `cha2ds2_vasc`, `has_bled`, `framingham_hard_chd`, `qrisk3` or `prevent_cvd_base10y`. For those, the verification pass found errors in the **matrix report**, not in the code; the code was already right and in several places more careful than the report gave it credit for. `khorana`'s split between the band ladder (`low` / `intermediate` / `high` at 0 / 1–2 / ≥3) and the action ladder (`at_least=2`) is the correct design and must not be "harmonised".
