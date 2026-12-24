# ESC Grounding Closure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. One task per commit.

**Goal:** Apply what the 2026-10 ESC grounding audit found and the 2026-10-15 repair plan left unapplied — every calculator's bands, actions, classes and edition stated against a node that actually says it, with the guards that keep the code, the audits, the matrix and the README from drifting again.

**Architecture:** Four layers, each authoritative for one thing, all four currently disagreeing in places:

1. `cardioriskmcp/calculators/*.py` — the machine-readable grounding (`Guideline(episode, definition, bands, recommendation, primary_publication)`, `BandLadder` / `ByInput` / `NoBandsPublished`, `Action(at_least, action, source)`).
2. `docs/audit/esc-grounding/<id>.md` (33 files) — per-element verdicts, 104 numbered recommendations, of which the 2026-10-15 plan executed four.
3. `docs/audit/esc-calculator-matrix-2026-10.md` → `tools/build_matrix_html.py` → `.html` — the cross-calculator view, **built from the code**, so it re-prints a code defect as fact.
4. `README.md` + `docs/calculators.md` — what a human or an agent reads first. The README payload examples were generated before Tasks 1–4 ran and now contradict the code.

The evidence base itself (`docs/audit/esc-grounding/` 30 of 33 files, `docs/audit/esc-index/`, both plan files) is **untracked in git**. Task 1 fixes that before anything else can break.

**Tech Stack:** Python 3.12, Pydantic v2, pytest. Corpus: `/home/noman/projects/esc-scraper/node_graphs/` (42 episodes, 19,823 nodes) and its index `docs/audit/esc-index/nodes.jsonl`. ESC MCP tools (`esc-guidelines_*`) for re-reads. No new dependencies.

**Spec / prior record:** `docs/superpowers/plans/2026-10-14-esc-grounding-audit.md` (method, categories, §11 "what the report enables but does not do"), `docs/superpowers/plans/2026-10-15-grounding-drift-repair.md` (tasks 1–11, done), `docs/audit/esc-index/GATE.md` (the 2026-10-14 citation gate whose findings were never turned into a test), `docs/adr/0004` known gaps 2 and 3, `docs/adr/0005`, `docs/adr/README.md` "Open decisions".

## Decisions taken before writing this plan

| | Ruling |
|---|---|
| **D1 core surface** | **Both** extensions: bucket-keyed action ladders (Task 31's `{band, actions}` record shape) **and** closed-vocabulary `class`/`level` fields on `Action`. |
| **D2 `khorana`** | ESC's own usage wins: `high` moves to `at_least=2`, so the band and the apixaban action agree. The 2008 publication's ≥3 tertile is recorded in docs, not in the ladder. |
| **D3 `lmna_risk_vta` / `pln_risk`** | Publish **no** categories: delete the 5.0 / 15.01 ladders, `bands=None`, the 10% / ≥7% ESC discussion becomes a standing limitation warning. |
| **D4 `grace2`** | Keep both percentage ladders, name their provenance (the GRACE 2.0 publication, not ESC), and record the `>140` rule with its column named. No new points measure this round. |

## Global Constraints

- Numbers do not move unless a task says so. `tests/contract/samples.py` golden values are the check. Where a ladder floor moves (`khorana`), the commit body carries the band-only move count, the direction and the floor it lands on — the pattern ADR-0004 known gap 4 established.
- A node id in any citation field must resolve in the corpus and must be written with the graph's own prefix (`tbl_`, `fig_`, `chk_`, `sec_`, and `tbl_<ep>-ILT<n>` for recommendation tables).
- A `tbl_*-Tn` whose `is_what_is_new` is true is a **change table**: cite it only with the column named and the year it was superseded, e.g. `tbl_ehad191-T5 (2023 column)`. Never as an `Action.source`.
- A class/level may be recorded against a score only when the graded sentence's subject **is** the score. When the subject is a treatment and the score appears in a footnote, the grade is recorded against the treatment and the string says so (`euroscore_ii` is the worked example).
- Figure node ids are verified **by title**, never by the number printed in the body text: `ehad194`'s in-text `(ehad194-F12)` maps to `fig_ehad194-f17` ("Implantation of ICD in patients with dilated cardiomyopathy or NDLVC"), while `fig_ehad194-f12` is the LVOTO protocol.
- A band floor with no ESC source keeps its value but names its real provenance in `guideline.bands` (the SPAHR / Hayes pattern).
- `Action` stays escalation-only. A ceiling ("early discharge at ≤85"), a negative rule ("do not use bleeding scores") or a low-stratum branch goes in the calculator's `description`, never forced into an `Action` (ADR-0004 known gap 3).
- Node ids for the resolution test resolve off `docs/audit/esc-index/nodes.jsonl`, with `pytest.mark.skipif` when the index or the graph directory is absent (the shape `tests/test_matrix_agrees_with_code.py:138` already uses).
- Gate after every task: `python -m pytest tests/ -q` green, 0 skips, 0 collection errors.

## Where the chain stands today (verified 2026-12-24)

Executed: `euroscore_ii` (superseded `>8%` TAVI action deleted, bands moved to `tbl_ehaf194-ILT4` fn ᴅ), `pah_risk_3strata` (T16 vs SPAHR split), `duke_treadmill` (ILT14 scoped to the −10 floor), README grade column, matrix source corrections, exhaustive matrix stats, regenerated HTML, the matrix↔code drift test, and METHOD.md rules 6 and 7.

Still open, re-confirmed by resolving every declared node id against `nodes.jsonl`:

| Defect | Where | Evidence |
|---|---|---|
| Change table cited as authority | `grace2.recommendation` → `tbl_ehad191-T5`; `score2_diabetes.recommendation` → `tbl_ehad192-T3` | `is_what_is_new: true` for both |
| Cross-episode citation, episode not named | `has_bled` (`ehae176` → `tbl_ehaa612-T10`/`-T29`); `life_preserved`, `score2_hf`, `smart2_hf` (`ehag100` → `tbl_ehag098-T4`); `score2_diabetes` (`ehad192` → `tbl_ehag098-ILT7`) | gate §B, unchanged since 2026-10-14 |
| Citation string in a node-id field | `lmna_risk_vta.bands`, `pln_risk.bands` (PubMed strings) | gate §A, unchanged |
| Band ladder contradicts its own action | `khorana`: `high` at ≥3, `Action(at_least=2, …)` fires inside `intermediate` | `chk_072_07_856b54d0`: "high-risk … (Khorana score ≥ 2)" |
| Graded actions unreachable | `score2`, `cha2ds2_vasc`, `geneva` ship `actions: null` (ADR-0004 known gap 2) | `tbl_ehab484-T23` I/C + IIa/C; `tbl_ehaa612-T29` I/A + IIa/B; `tbl_ehz405-T17` I/C |
| No structured class/level | every `Action` carries class/level only as prose in `guideline.recommendation` | `Action` has 3 fields (`core/envelope.py:85`) |
| No test resolves declared node ids | only the matrix's §G is checked; the code's own citations are unchecked | `tests/test_matrix_agrees_with_code.py` scope |
| README contradicts code | `README.md:318` shows `"bands": "tbl_ehac237-T16"` — the module now carries the SPAHR string; `README.md:546` says LIFE-Preserved is HFpEF "(≥40)" — the module's validator requires LVEF ≥ 50 (`life_preserved.py:777`) | examples predate Tasks 1–4 |
| Edition invisible in the payload | `dapt`/`precise_dapt` rest on the 2017 focused update; `cha2ds2_vasc` is the retired 2020 instrument; nothing in a result says either | matrix §D5, `cha2ds2_vasc` emits no warning |

---

## Phase 0 — Preserve the evidence base

### Task 1: Commit the audit corpus, ignore the regenerable index blob

**Files:** `docs/audit/esc-grounding/*.md` (30 untracked), `docs/audit/esc-grounding-2026-10.md`, `docs/audit/esc-grounding-VERIFICATION.md`, `docs/audit/esc-index/episodes.json`, `docs/audit/esc-index/GATE.md`, `docs/superpowers/plans/2026-10-14-esc-grounding-audit.md`, `docs/superpowers/plans/2026-10-15-grounding-drift-repair.md`, `docs/superpowers/plans/2026-12-24-esc-grounding-closure.md`, `.gitignore`

**Interfaces:** nothing consumed; produces the git state every later task diffs against.

- [ ] **Step 1:** `git status --porcelain docs/audit` → 34 untracked entries today. Add `docs/audit/esc-index/nodes.jsonl` to `.gitignore` with a comment naming its generator (`docs/audit/esc-index/GATE.md`, from `esc-scraper/node_graphs/`) and the fact that Task 2's test skips when it is absent.
- [ ] **Step 2:** commit the 33 audit files, `METHOD.md`'s companions, `episodes.json`, `GATE.md`, the three plan files.
- [ ] **Step 3:** `git ls-files docs/audit/esc-grounding | wc -l` → 33.
- [ ] **Step 4:** Commit — `chore(audit): commit the grounding corpus and the two closed plans`.

---

## Phase 1 — Citation integrity (no output change)

### Task 2: Node-resolution guard for the code's own citations

**Files:** Create `tests/test_declared_nodes_resolve.py`

**Interfaces:** Consumes `CalculatorRegistry`, each module's `guideline` fields and every `MeasureSpec.actions[].source`, plus `docs/audit/esc-index/nodes.jsonl` (`id`, `episode`, `label`, `is_what_is_new`). Produces the check `docs/audit/esc-index/GATE.md` ran by hand on 2026-10-14 and that nothing has enforced since.

- [ ] **Step 1:** Write the failing test `test_every_declared_node_resolves`: extract every `\b(?:tbl|fig|chk|sec)_[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\b` from the five `Guideline` fields and from every `Action.source`; assert each id appears in the index. Expect red on zero ids (both PubMed `bands` fields resolve to nothing — Task 5 clears them).
- [ ] **Step 2:** Add `test_no_change_table_is_cited_bare`: for a node whose `is_what_is_new` is true, the citing string must contain a column marker (`(2023 column`, `2021 column; superseded`). Expect red: `grace2`, `score2_diabetes`.
- [ ] **Step 3:** Add `test_cross_episode_citation_names_its_episode`: when `index[node].episode != guideline.episode`, the string must contain that episode code. `chk_` ids are globally unique in the corpus (11,362 ids, 11,362 distinct — verified over `nodes.jsonl`), so an unqualified `chk_` citation is silently cross-episode: require the episode code for those too. Expect red on `has_bled`, `life_preserved`, `score2_hf`, `smart2_hf`.
- [ ] **Step 4:** Add `test_the_checker_finds_positives` — the METHOD.md "negative claims" rule applied to this test's own patterns: assert the extractor matches at least 70 ids and at least one known-true cross-episode and one known-true change-table citation from a fixture string. A checker that matches nothing must fail, exactly as the 2026-10-14 gate's first version did.
- [ ] **Step 5:** `pytest.mark.skipif` when the index file is absent, reason string naming the path.
- [ ] **Step 6:** Commit — `test: resolve every node id the calculators themselves cite`.

### Task 3: Move every flagged citation onto a live node

**Files:** `cardioriskmcp/calculators/dapt.py`, `score2_diabetes.py`, `grace2.py`, `has_bled.py`, `life_preserved.py`, `score2_hf.py`, `smart2_hf.py`; the matching guideline-assertion tests in `tests/test_<id>.py`

**Interfaces:** Consumes the node ids below (each re-read from the corpus before it is written). Produces strings Task 2's three tests pass on.

- [ ] **Step 1 — `dapt`:** `bands` moves from the prose chunk to the live **`tbl_ehx419-T3`** (the table `precise_dapt` already cites; re-read it and confirm its DAPT column prints the ≥2 / <2 split — the matrix §V item 5 records that the parsed `T3` carries only the PRECISE-DAPT column, so if the DAPT cut-off is prose-only, keep `chk_017_02_a44dfbb3` and record *why* in the string). `definition` unchanged.
- [ ] **Step 2 — `score2_diabetes`:** re-source `recommendation` off the change table. Find the live recommendation table behind `ehad192` §4.1.1 (`get_toc`/`get_children`, then `get_node`; `tbl_ehad192-T12` "What to do / What not to do" is the corroborating row, I / B). Keep `tbl_ehag098-ILT7` as a second anchor with its episode named inline.
- [ ] **Step 3 — `grace2`:** keep `tbl_ehad191-T5` but write it as `tbl_ehad191-T5 (2023 column)`; add `fig_ehad191-f8` (the NSTE-ACS algorithm printing `>140`) and `chk_084_02_b3e5296c` ("recommended for risk assessment") to the string, and set `definition="chk_084_02_b3e5296c"` — the audit's §6 item 3 asks for a definition anchor and there is none today.
- [ ] **Step 4 — `has_bled`:** decide the episode question explicitly. Search `ehae176` for the 2024 HAS-BLED component table; if none exists, keep `episode="ehae176"` and write `definition="tbl_ehaa612-T10 (2020 AF; 2024 AF prints no component table)"`.
- [ ] **Step 5 — `life_preserved`, `score2_hf`, `smart2_hf`:** take the audit's option (b): keep `episode="ehag100"` and set `definition` to the in-episode chunk (`chk_030_01_7dc0a3e4` for LIFE-Preserved; `chk_024_01_5845df18` for SCORE2-HF and SMART2-HF), moving `tbl_ehag098-T4` into the `recommendation` string with `ehag098` named. Note that `tbl_ehag098-T4` **does not list LIFE-HF** (matrix §D3) — do not copy this row into `life_hf`.
- [ ] **Step 6:** Run `pytest tests/test_declared_nodes_resolve.py tests/test_dapt.py tests/test_score2_diabetes.py tests/test_grace2.py tests/test_has_bled.py tests/test_life_preserved.py tests/test_score2_hf.py tests/test_smart2_hf.py -q`.
- [ ] **Step 7:** Commit — `fix(calculators): re-anchor five citations on live nodes and name every cross-episode one`.

---

## Phase 2 — Band ladders that contradict, or have no source

### Task 4: `khorana` — make the ladder agree with the action (D2)

**Files:** `cardioriskmcp/calculators/khorana.py` (`VTE_RISK_POINTS` ladder, the comment block at `:205-210`, `guideline`), `tests/test_khorana.py`, `tests/contract/samples.py` if a Khorana sample asserts a band

**Interfaces:** Produces a ladder whose floors are `low/None · intermediate/1 · high/2`, matching `Action(at_least=2, source="chk_072_07_856b54d0")`.

- [ ] **Step 1:** Write `test_the_high_band_starts_where_esc_puts_it`: `VTE_RISK_POINTS.bands` floors `[None, 1, 2]`; a points total of exactly 2 resolves `band == "high"` **and** carries the apixaban action; 1 resolves `intermediate` with no action.
- [ ] **Step 2:** Run it, confirm red (2 is `intermediate` today while the action fires).
- [ ] **Step 3:** Move `high` to `at_least=2`. Add the ESC quote to `guideline.recommendation` alongside `chk_072_06_e8525f19` ("VTE risk should be individually determined and proposed scores such as the Khorana … may be useful"), and state in the string that the 2008 paper's own tertile is ≥3 and that ESC's "high-risk (Khorana score ≥ 2)" governs this ladder.
- [ ] **Step 4:** Extend the action text with the harm the guideline states in the same sentence: apixaban 2.5 mg twice daily lowers VTE rate while major bleeding was higher than placebo.
- [ ] **Step 5:** Sweep the band moves for every integer 0…9 before and after; report the count and the direction in the commit body. Commit — `fix(khorana): band high risk where ESC states it, at 2 points`.

### Task 5: `lmna_risk_vta` / `pln_risk` — no categories, honest limitation (D3)

**Files:** both modules (`guideline.bands`, the `BandLadder` at `lmna_risk_vta.py:80-84` / `pln_risk.py:120-124`, the module docstrings, `Computation.warnings`), `tests/test_lmna_risk_vta.py`, `tests/test_pln_risk.py`

**Interfaces:** Produces `guideline.bands = None` and `bands=NoBandsPublished(reason)` on the risk measure (the base then emits the standing `no_published_risk_categories` warning — invariant 12 means the module must not write that warning itself).

- [ ] **Step 1:** Write `test_no_band_is_published` for both: `band`, `band_scale`, `band_thresholds` all null; the module emits `guideline_gap` naming the 10% and ≥7% figures.
- [ ] **Step 2:** Delete the 5.0 / 15.01 ladders. The audit's §6 item 2 for `pln_risk` asks whether the identical floors are copy-paste — they are the only thing the two modules share, neither is ESC-sourced, and the note in `lmna_risk_vta.py:9` claiming a published basis for them goes with the ladder.
- [ ] **Step 3:** Write the reason/warning text from the corpus, verbatim-checked: `ehad194 chk_068_05_0e064e24` (§7.2.5) — "…a higher threshold of 10% risk at 5 years to guide primary prevention ICD implantation in patients with DCM and LMNA variants… a recent study validating the LMNA-risk VTA calculator overestimated arrhythmic risk when using ≥7% predicted 5-year risk as threshold (specificity 26%, C-statistic 0.85)"; and `ehad194 chk_074_02_2ac60757` (§7.3.5) — "Where such scores are available, they should be used to guide primary prevention ICD implantation". Add `ehac262 chk_049_06_73aaf57c` with its episode named ("5-year estimated risk ≥10% **and a manifest cardiac phenotype** (NSVT, LVEF < 50%, or AV conduction delay) → primary prevention ICD should be considered").
- [ ] **Step 4:** Cite `chk_074_02_2ac60757` in `recommendation` as the tool endorsement, and keep `tbl_ehad194-ILT26` labelled as the genotype rule, not a grade for the score. Do **not** cite "Figure 12": the node is `fig_ehad194-f17` (Global Constraints).
- [ ] **Step 5:** Run both test files; commit — `fix(genetics): withdraw two unsourced band ladders and cite the genotype-score endorsement`.

### Task 6: Unsourced floors named, one ladder at a time

**Files:** `has_bled.py`, `lqts_diagnostic_score.py`, `euroscore_ii.py`, `rcri.py`, `reveal2.py`, `reveal2_lite.py`, `framingham_hard_chd.py`, `qrisk3.py`, `prevent_cvd_base10y.py`; their guideline-assertion tests

**Interfaces:** Produces `guideline.bands` strings that say which floor a named node prints and which floor comes from the score's own literature. No floor value changes in this task except where Step 1 decides otherwise.

- [ ] **Step 1 — `has_bled`:** the corpus's one numeric statement is `ehaa612 chk_052_03_c45101e7` — "HAS-BLED was better in identifying patients at low risk of bleeding (HAS-BLED 0 − 2)", which contradicts this ladder's `low` 0–1 / `moderate` 2–3. Keep the rungs (no ESC category table exists to replace them), and emit `scales_disagree` naming both ladders and both sources. This is a *found contradiction* (docs/calculators.md note ³), not a missing citation.
- [ ] **Step 2 — `lqts_diagnostic_score`:** `bands` string already carries the `chk_055_02_e97522ca` anchor; make explicit that ESC prints only `>3` and that the `1.5` rung is the Schwartz convention.
- [ ] **Step 3 — `euroscore_ii`:** `ILT4` fn ᴅ prints only `<4%`. State that `4.0` and `8.01` have no ESC source anywhere in the corpus (the 2026-10-14 plan §10's calibration verdict: the `4–8%` band "is published nowhere for EuroSCORE II in the whole corpus"), and re-check METHOD rule 3's worked example before writing a word about it — the `<4% / 4–8% / >8%` triple is the **STS-PROM** tiering, and `ehae177` is where to confirm that. `ehy394 chk_030_02_01178252` ("the risk scores have not been validated for isolated…") and the audit's §5.2 TAVI-population overestimation caveat become a standing `guideline_gap` warning; read both chunks in full first.
- [ ] **Step 4 — `rcri`:** give the calibration numbers a citation: `ehac270 chk_028_02_d096a019` prints 0 → 4%, 1 → 6%, 2 → 10%, ≥3 → 15%. Name that node in `_NO_BANDS_REASON` so the rates stop being authorless, and keep `NoBandsPublished` (the audit calls it the corpus's honest example).
- [ ] **Step 5 — `reveal2`:** the audit's §6 item 1 asks whether Table 20's ">7" / ">10" are points or percentages. Read the REVEAL 2.0 primary publication's scale; if the units are not points, the two actions move off `pah_mortality_points` or come out, and the module says which. Record `primary_publication` (it is currently omitted while `reveal2_lite` carries one).
- [ ] **Step 6 — the three anchorless calculators:** `framingham_hard_chd` (10 / 20 from D'Agostino 2008), `qrisk3` (5 / 10 — flag the numeric coincidence with SCORE2's 50–69 y boundaries so nobody conflates them), `prevent_cvd_base10y` (3 / 5 / 10 from AHA PREVENT — the only band scheme in the corpus with **no** corroborating source at all; say so on every result). Name the provenance in `guideline.bands` while leaving `episode=None` and the `no_esc_anchor` warning.
- [ ] **Step 7:** Commit — `fix(calculators): name the provenance of every unsourced band floor`.

### Task 7: `grace2` provenance (D4)

**Files:** `grace2.py` (`DEATH_RISK_IN_HOSPITAL`, `DEATH_RISK_6M`, `guideline`, module docstring), `tests/test_grace2.py`

- [ ] **Step 1:** Write `test_the_two_ladders_name_their_author`: `guideline.bands` states that ESC publishes **no** GRACE categories in any of the 42 loaded episodes, that `>140` is the single graded cut-off, and that the `1.0 / 3.01` and `3.0 / 8.01` rungs come from the GRACE 2.0 publication risk strata (`primary_publication`, the outcomes-umassmed.org page).
- [ ] **Step 2:** Emit the standing `no_published_risk_categories` warning by moving those two measures to… **no**: the design distinguishes "the guideline publishes none" (`NoBandsPublished`) from "we band on an external scheme" (a ladder). Keep the ladders; put the disclosure in the `interpretation` sentence the base builds plus the `guideline.bands` string, and say so in the docstring so the next reader does not "fix" it to `NoBandsPublished`.
- [ ] **Step 3:** Add the `>140` rule to `description` as the score-conditioned recommendation (it cannot be an `Action`: no points measure), naming `tbl_ehad191-T5` (2023 column) and `fig_ehad191-f8`.
- [ ] **Step 4:** Commit — `fix(grace2): attribute both percentage ladders to the GRACE 2.0 publication`.

### Task 8: Band the PAH mortality measures on the strata ESC does publish

**Files:** `pah_risk_3strata.py` (`ESTIMATED_1Y_MORTALITY_PCT`), `pah_risk_4strata.py` (same measure), `tests/contract/samples.py` (new samples), both test files

**Interfaces:** `tbl_ehac237-T16` header row, read 2026-12-24: `Determinants of prognosis (estimated 1-year mortality) | Low risk (<5%) | Intermediate risk (5–20%) | High risk (>20%)`. `tbl_ehac237-T18` prints **no** mortality column — verified.

- [ ] **Step 1:** Write `test_the_mortality_measure_bands_on_table_16`: `estimated_1y_mortality_pct` for three-strata resolves `low` (<5), `intermediate` (5–<20.01), `high` (≥20.01) against `guideline.bands="tbl_ehac237-T16"`. Floors on the measure's own precision grid.
- [ ] **Step 2:** Four-strata: sweep `ehac237` for the COMPERA 2.0 four-stratum mortality bands (`get_node` on §6.2.7 and the figure). If no node prints them, leave `NOT_APPLICABLE` and record the search trail; do not borrow Table 16's three columns.
- [ ] **Step 3:** Note in `docs/calculators.md` that these are the only bands in the PAH pair with an ESC-printed source.
- [ ] **Step 4:** Commit — `feat(pah): band the 1-year mortality measure on Table 16's printed strata`.

---

## Phase 3 — Core surface: bucket-keyed actions and structured grades (D1)

### Task 9: `ByInput` carries actions; `Action` carries class and level

**Files:** `cardioriskmcp/core/declaration.py` (`ByInput.ladders` value type), `cardioriskmcp/core/resolution.py` (`ladder_for`, `select_actions`), `cardioriskmcp/core/envelope.py` (`Action`), `cardioriskmcp/core/base.py` (measure assembly), `tests/test_core_declaration.py`, `tests/test_core_resolution.py`, `tests/test_contract_envelope.py`

**Interfaces:** Produces:

```python
class BucketLadder(BaseModel):
    band: BandLadder | NoBandsPublished
    actions: list[Action] | None = None

class ByInput(BaseModel):
    field: str
    bucket: Callable[[Any], str]
    ladders: dict[str, BucketLadder]        # was dict[str, BandLadder | NoBandsPublished]

class Action(BaseModel):
    at_least: float
    action: str
    source: str
    clazz: ClassOfRecommendation | None = None   # Literal["I","IIa","IIb","III"]
    level: LevelOfEvidence | None = None         # Literal["A","B","C"]
```

One keyed lookup, not two that must agree — the shape the 2026-10-10 plan's Task 31 fixed. `clazz`/`level` are `Literal`s so ADR-0005's type-policed vocabularies cover them; the field is `clazz` because `class` is reserved. Clean break: no alias for the old `ladders` shape (ADR-0004).

- [ ] **Step 1:** Write the failing core tests: a `ByInput` whose bucket record declares actions resolves the right action set per bucket and records the same `ladder_selected` assumption; an `Action(clazz="IIz")` is a `ValidationError`; an `Action` with `clazz` but no `source` is rejected by the contract suite as before.
- [ ] **Step 2:** Migrate the three existing `ByInput` call sites (`score2`, `cha2ds2_vasc`, `geneva`) to `BucketLadder(...)` with `actions=None`, so behaviour is bit-identical before any action is added.
- [ ] **Step 3:** Add `clazz`/`level` to `Action` and to the `Measure.actions` payload; extend `tests/helpers/envelope.py:assert_action` with optional `clazz=`/`level=` arguments.
- [ ] **Step 4:** `pytest tests/test_core_declaration.py tests/test_core_resolution.py tests/test_contract_envelope.py tests/test_registry.py -q`; confirm every existing golden value is unmoved (`tests/contract/samples.py` untouched).
- [ ] **Step 5:** Commit — `feat(core): bucket-keyed action ladders and structured recommendation grades`.

### Task 10: Declare the actions the three bucketed calculators hold

**Files:** `score2.py`, `cha2ds2_vasc.py`, `geneva.py`, their tests, `tests/contract/samples.py` (one sample per bucket)

**Interfaces:** Consumes Task 9's `BucketLadder`. Thresholds re-verified against the corpus 2026-12-24:

- `score2` — `tbl_ehab484-T23`: **I / C** "Treatment of ASCVD risk factors is recommended… (SCORE2 ≥7.5% for age under 50; SCORE2 ≥10% for age 50–69…)", **IIa / C** "…should be considered… (2.5 to <7.5% under 50; 5 to <10% for 50–69)". `score2_op` already declares 7.5 and 15.0 — give those the same `clazz`/`level`.
- `cha2ds2_vasc` — `tbl_ehaa612-T29`: male ≥2 / female ≥3 **I / A**; male 1 / female 2 **IIa / B**. The Class **I / A negative** rule (0 men / 1 women: no antithrombotic therapy) stays in `description` (escalation-only).
- `geneva` — `tbl_ehz405-T17` + `-T5`: "Initiation of anticoagulation is recommended without delay in patients with high or intermediate clinical probability" **I / C** at ≥4 original / ≥2 simplified. The D-dimer **III / A** row (do not measure D-dimer at high clinical probability) is a prohibition: `description` + `docs/calculators.md`, not an `Action`.

- [ ] **Step 1:** For each calculator, write the per-bucket action tests first (`assert_action(result, key, floor, source, clazz=…, level=…)`), one per bucket, and run them red.
- [ ] **Step 2:** Declare them inside the existing `ByInput` buckets. Floor values equal the band floors of the same bucket — Task 18's invariant must hold with no excuse for these three.
- [ ] **Step 3:** Add one `tests/contract/samples.py` entry per bucket (the ADR-0006 sample rule: a `ByInput` ladder contributes one sample per bucket).
- [ ] **Step 4:** Sweep every existing `Action` in all 33 modules and fill `clazz`/`level` where the cited node prints one: `cha2ds2_va` (I/C at 2, IIa/C at 1), `hcm_risk_scd` (IIb at 4.0, IIa at 6.0 — printed in `fig_ehad194-f16`), `pah_risk_4strata`, `pah_risk_3strata` (IIa at 2.5, with the derived-proxy comment already there), `precise_dapt` (no class in `T3` → stays null), `duke_treadmill` (the action cites a body chunk; the I/A row is the revascularization recommendation, not this sentence → stays null), `khorana` (no class printed → stays null).
- [ ] **Step 5:** Commit — `feat(calculators): declare the age-, sex- and version-conditioned ESC actions`.

### Task 11: Amend the ADRs

**Files:** `docs/adr/0004-result-envelope-assembled-by-base-class.md`, `docs/adr/0005-closed-vocabularies.md`, `docs/adr/README.md`

- [ ] **Step 1:** Mark known gap 2 **closed** by Task 9, keep its history, and state what is still not expressible (ceilings, negatives, Class III prohibitions) — gap 3 stays open and now names the three calculators whose rules live in `description` for that reason.
- [ ] **Step 2:** ADR-0005: add the two new closed Literals with a line each on why they are closed.
- [ ] **Step 3:** `docs/adr/README.md`: delete the "Bucket-keyed actions are not expressible" open-decision entry; update the "Adding a calculator" checklist step 3 and step 4 (grade fields now exist; the node-resolution test is now the gate that rejects an unresolvable citation, replacing the procedural `GATE.md` note).
- [ ] **Step 4:** Commit — `docs(adr): close known gap 2 and register the grade vocabularies`.

---

## Phase 4 — Edition and currency on the result

### Task 12: Put the guideline edition in the payload

**Files:** `cardioriskmcp/core/envelope.py` (`Guideline`), `cardioriskmcp/core/base.py`, `tests/test_contract_envelope.py`, `docs/calculators.md`

**Interfaces:** Consumes `docs/audit/esc-index/episodes.json` (42 codes → short titles). Produces two new `Guideline` fields: `title` (episode short title) and `edition` (year string), plus a contract invariant that `episode` is one of the 42 codes and that `edition` matches the index.

- [ ] **Step 1:** Failing test `test_every_guideline_is_dated`: every result with a non-null `episode` carries a title and a 4-digit edition; `ehx419` → "2017 ESC focused update on DAPT", `ehaa612` → 2020, `ehag100` → 2026.
- [ ] **Step 2:** Implement; `RiskResult.guideline` stays required (it already is), the two fields are nullable and populated by the base from `episode` — calculators do not hand-write them, so a typo cannot survive.
- [ ] **Step 3:** This is what matrix §D5 asked for ("Nothing in a result states its edition") and it is what lets an agent tell a 2017 DAPT rule from a 2023 ACS one.
- [ ] **Step 4:** Commit — `feat(core): every dated guideline says which edition it cites`.

### Task 13: Supersession and the rules the ladder cannot hold

**Files:** `cha2ds2_vasc.py`, `cardioriskmcp/core/warning_codes.py`, `cha2ds2_va.py`, `hcm_risk_scd.py`, `pesi.py`, `spesi.py`, `dapt.py`, `precise_dapt.py`, `pah_risk_3strata.py`, `score2.py`, their tests

**Interfaces:** Produces one new warning code `instrument_superseded`, argued apart from `recommendation_superseded` in the comment the ADR-0005 checklist demands: `recommendation_superseded` is the same instrument graded differently by two editions (`has_bled`); `instrument_superseded` is the instrument itself replaced (2020 AF's CHA2DS2-VASc → 2024 AF's CHA2DS2-VA, sex category dropped, `tbl_ehae176-T10`).

- [ ] **Step 1:** `cha2ds2_vasc` emits `instrument_superseded` naming the successor and its node; the fact currently reaches a caller only through prose in the docstring.
- [ ] **Step 2:** Walk every `description` for the rules that cannot be `Action`s and make sure each is stated there, with its node id: `cha2ds2_va`'s "elevated thromboembolic risk" vocabulary and the HCM / cardiac-amyloidosis Class I exception that ignores the score; `cha2ds2_vasc`'s Class I/A negative rule; `has_bled`'s III/B prohibition (already a warning); `dapt`'s "<2 → prolongation causes harm (NNT 64)"; `precise_dapt`'s "<25 → 12–24 months"; `pesi`/`spesi`'s early-discharge ceiling at Class I–II / sPESI 0 and the "RV assessment should be considered even at low PESI" caveat; `pah_risk_3strata`'s Class I low/intermediate branch; `score2`'s T5 "risk factor treatment generally not recommended" floor; `hcm_risk_scd`'s ≥1-clinical-RF conditional and the paediatric gap (HCM Risk-Kids / PRIMaCY for <16, this model's domain is 16+).
- [ ] **Step 3:** Add the `lqts_diagnostic_score` "diagnosis, not prognosis" and the alternative `QTc ≥460 ms` criterion to its description, and the `spesi` limitation trio (not prospectively used to guide management; excludes cancer patients from low risk; a 0 does not exclude RV assessment).
- [ ] **Step 4:** Commit — `feat(calculators): state the edition and the guidance the action ladder cannot hold`.

---

## Phase 5 — Propagate to the readers, then pin it

### Task 14: README — regenerate the examples, fix the table, pin it to the code

**Files:** `README.md` (`:178-300` and `:315-360` payload examples; `:536-571` calculator table), `tests/test_matrix_agrees_with_code.py`

- [ ] **Step 1:** Regenerate every payload example from a real call (the `c6c855a` procedure). `README.md:318` currently shows `"bands": "tbl_ehac237-T16"`, which the module no longer contains.
- [ ] **Step 2:** Fix the table cells: `khorana` (ESC Cardio-Oncology 2022; `chk_072_07` action at ≥2 — the "—" grade cell and "ASCO/ISTH" guideline cell both understate); `hcm_risk_scd` "Referenced" → the IIb/IIa band actions; `reveal2` "Referenced" → the T20 referral/listing triggers, with the unit question resolved in Task 6 Step 5; `life_preserved` "(≥40)" → "LVEF ≥ 50%" (`life_preserved.py:777`); `qrisk3` "NICE" → "no ESC anchor; ESC mentions it in `ehab484` §3.3.2"; `framingham_hard_chd` and `prevent_cvd_base10y` mention-only rows; `cha2ds2_vasc` gets its supersession in the grade cell.
- [ ] **Step 3:** Extend the drift guard with `test_readme_agrees_with_the_code`: every node id in the README calculator table appears in that module's `guideline` fields or in an explicit `README_ONLY_NODES` excuse with a reason (mirroring `MATRIX_ONLY_NODES`, including `test_no_excuse_is_redundant`); every `Class …` token in the table appears in the module's `guideline.recommendation`; and each inline payload example is byte-compared against a live `calculate()` call for the sample that generated it.
- [ ] **Step 4:** Commit — `docs(readme): regenerate the examples and pin the table to the declarations`.

### Task 15: `docs/calculators.md` and the matrix

**Files:** `docs/calculators.md` (the node-id ledger at `:14-60`, notes ¹–⁴, the per-calculator sections), `docs/audit/esc-calculator-matrix-2026-10.md`, `docs/audit/esc-calculator-matrix-2026-10.html`, `missing.md`

- [ ] **Step 1:** Retire note ² ("Actions exist but cannot be declared yet") — the three calculators now carry them; keep the sentence about what still cannot be expressed. Update note ³ (`has_bled` now emits `scales_disagree`), note ¹ (the `lmna`/`pln` `bands` fields no longer hold a publication string), note ⁴ (unchanged, plus `khorana`'s re-banding).
- [ ] **Step 2:** Re-derive the matrix §A/§B rows from the corrected declarations, add §V rows for every correction this plan made (the §V log is the report's change table — keep it inside the markdown so regeneration keeps it), then `python tools/build_matrix_html.py`.
- [ ] **Step 3:** `pytest tests/test_matrix_agrees_with_code.py -q` green; the stat bar's bands sum to 33.
- [ ] **Step 4:** `missing.md`: refresh the rows this plan touches (the LMNA/PLN band withdrawal, the PAH mortality bands).
- [ ] **Step 5:** Commit — `docs(audit): re-derive the matrix and ledger from the corrected declarations`.

### Task 16: METHOD.md — the two rules this plan found

**Files:** `docs/audit/esc-grounding/METHOD.md`, `docs/audit/esc-grounding/lmna_risk_vta.md`, `docs/audit/esc-grounding/pln_risk.md`

- [ ] **Step 1:** Add: a figure cited in body text by number does **not** carry that number in the graph — resolve `fig_*` ids by title. Worked example: §7.3.5's `(ehad194-F12)` is `fig_ehad194-f17`; `fig_ehad194-f12` is the LVOTO protocol. Correct the two audits that ask the next reader to "cite Figure 12".
- [ ] **Step 2:** Add: a citation gate is only worth having as a test. `GATE.md` found the change tables, the episode mismatches and the two PubMed-in-a-node-field on 2026-10-14; nothing enforced them and all three survived ten weeks. Cross-link Task 2.
- [ ] **Step 3:** Mark the closed items in the two genetics audits with the commit that closed them, the way `duke_treadmill.md` does.
- [ ] **Step 4:** Commit — `docs(method): figure ids come from titles, and a gate that is not a test is a note`.

### Task 17: Band/action consistency invariant

**Files:** Create `tests/test_band_action_consistency.py`

**Interfaces:** Consumes `MeasureSpec.bands` / `ByInput.ladders[bucket].band` and `MeasureSpec.actions`. Produces the guard that would have caught `khorana` and would catch the next one:

- [ ] **Step 1:** `test_every_action_floor_is_a_band_floor`: for each measure, each `Action.at_least` equals one band floor of the ladder that bands it (or, for a `ByInput`, of the ladder in the bucket that declares it).
- [ ] **Step 2:** An explicit `BAND_ACTION_EXCUSES` map with a reason per entry. Today exactly one is expected: `reveal2` (8 and 11 are Table 20's transplant triggers on an externally-banded points ladder — the reason the module already states at `:184-193`). Port `test_no_excuse_is_redundant`'s discipline so the map cannot become a blanket waiver.
- [ ] **Step 3:** `test_no_measure_bands_and_declares_no_actions_without_a_reason`: a measure with a ladder and `actions=None` must have the reason in `guideline.recommendation` or `description` — this is the shape `score2`, `cha2ds2_vasc` and `geneva` were in, and after Task 10 nothing should be.
- [ ] **Step 4:** Commit — `test: pin action floors to band floors`.

---

## Explicitly out of scope

- **Arithmetic.** No coefficient, lookup table, equation or lifetable change. Every value a calculator returns is bit-identical except where a task moves a band label (`khorana`) or adds a band (`pah_*` mortality measures).
- **Input field names** (`ntprobnp` vs `nt_probnp_ng_l`, `sbp` vs `systolic_bp`, four region enums) — deliberately out of scope per ADR-0005 / spec §12; a second breaking change, not entangled with grounding.
- **New calculators.** `missing.md` lists the candidates; that is a different plan.
- **Ceiling and prohibition forms for `Action`.** Recorded as remaining known gap 3; the rules that need them go in `description` (Task 13), not into a new ladder form.
- **Per-item score contribution.** Deferred feature (ADR-0006, spec decision J).

## Order and blast radius

Task 1 first (nothing is reviewable while the evidence is untracked). Tasks 2 and 17 are the guards: land Task 2 before Tasks 3–7 so each citation fix is immediately pinned. Task 9 blocks Tasks 10–11. Tasks 14–15 come last and must run after every code task, since both documents are generated from the declarations.

---

## Outcome (2026-12-24)

All seventeen tasks landed, across ten commits: `579aab0` (the evidence), `90ab472` (Tasks 0, 2–10, 12, 13, 17), `c91e45c` (Task 14), `90ee2dd` + `2dca8b9` (the first review pass and Task 11's ADRs), `f1b6aca` + `dd7a274` (Tasks 15–16), `72033eb` + `8170187` (the verification pass below), `fd22bc4` (a PESI boundary the pass turned up), `d75eac2` (the ledger guard) and `fbdc57b` (this record). Suite at the end: **7042 passed**, no skips; `gen_citation_index.py --check` green at 83 nodes across 22 guidelines.

**What the closure changed in the contract.** A payload now names what it cites: `guideline.definition/bands/recommendation`, every `Action.source` and every warning message are rendered from declared node ids through `core/citation_index.py`, and `guideline.title`/`guideline.edition` are derived from `episode`. `Action.clazz`/`level` are closed Literals copied from the source node. `ByInput` buckets carry `BucketLadder(band, actions)`, which closed ADR-0004 known gap 2 and let `score2`, `cha2ds2_vasc` and `geneva` ship the graded actions they had been citing as prose.

**Decisions taken against an audit's recommendation, and why.**
- `grace2` — the audit asked for `NoBandsPublished` on both ladders. Not done: a guideline that publishes nothing and a module that bands on an external scheme are different disclosures, so the rungs stay and are attributed to the GRACE 2.0 publications.
- `has_bled` — the audit's cleanest option was to stop banding. Not done: adopting the corpus's `0-2` low would re-band every patient scoring 2. The rungs stay, the disagreement is named on every result (`scales_disagree`).
- `khorana` — of the two fixes the audit offered, the code moved `high` to ESC's **2** rather than labelling all three rungs external, because the band and the apixaban action then agree at the same point; the 2008 publication's ≥3 tertile still drives only the reported VTE range.
- `lmna_risk_vta` / `pln_risk` — the audit asked for provenance labelling of the 5.0 / 15.01 ladders; the closure withdrew them (`NoBandsPublished`) instead, since no ESC node publishes any ladder for either score.
- Ceilings, negatives and prohibitions (`pesi` ≤85 early discharge, `cha2ds2_vasc` Class I/A at 0, `geneva` III/A, `dapt` harm below 2, `score2` low-to-moderate) stay in `description` — ADR-0004 known gap 3, unchanged.

**The verification pass, and what it found.** Two agents re-opened every cited node — 79 nodes, ~175 claims — and found six claims in the freshly-landed code that were wrong. Four were assertions of absence, which is the one class of claim no test can catch:
- `euroscore_ii`: ">8% … nowhere in `ehaf194`, the triple is STS-PROM's" — the 2021 text prints ">8%" and "<4%" for "STS-PROM/EuroSCORE II" jointly (`tbl_ehaf194-T4` 2021 column, `fig_ehab395-f4`, `ehab368` §12.3.1); only 4–8% is STS-PROM's alone.
- `has_bled`: "the corpus's only numeric HAS-BLED statement" — `ehx419` `chk_032_03_c9a81162` and `ehy339` `chk_125_03_c866eb74` both print ≥3 as an ungraded high-bleeding cut; and the disagreement message described its own ladder wrongly ("2-3 moderate, 3-4 high" against floors 2 / 3 / 5).
- `lmna_risk_vta` / `pln_risk`: "the only statement conditioning an ICD on a 5-year risk belongs to `ehac262`" — `fig_ehad194-f16` grades 5-year risk inside `ehad194`; those are HCM Risk-SCD's numbers, and the narrowed claim is what the code now states.
- `score2_diabetes`: attributed to "ESC 2021" throughout while every cited node is `ehad192` (2023), and accepting 18–69 while the guideline states 40–69 — now declared (`chk_028_02_703db497`) and disclosed as `extrapolated_predictor` below 40.
- `pesi`: `published_class` is a normalisation, not Table 7's printed wording, and the reachable total is 18–350, not 0–220.
- `duke_treadmill`: the 2019 CCS definition sentence it quoted as history is in a loaded episode (`tbl_ehz425-T6`) and is now a declared citation.
- `pesi` is the one place the pass changed an **arithmetic** boundary rather than a sentence: Table 7 prints "Respiratory rate **>30** breaths per min" and the module tested `>= 30`, so a rate of exactly 30 bought 20 points the printed comparator withholds. Corrected to `> 30`; the sweep at that corner is 7168 inputs, 1470 of them moving one band down and none up (`fd22bc4`).

METHOD.md gained rule 10 from this: an absence claim must name the scope searched, and the search must be corpus-wide before the sentence is written.

**Guard inventory.** `tests/test_calculators_doc_agrees_with_code.py` (the `docs/calculators.md` node-id ledger: ids match the declarations in both directions, grades match, waivers carry reasons and cannot go stale); `tests/test_core_citations.py` (ids resolve, no prose reference in a citation field, change tables labelled and never an action source, cross-episode ids attributed, no raw id in a payload, index not stale); `tests/test_band_action_consistency.py` (action floors on band floors, one excused mismatch with a reason, banded-measure-without-actions needs a written reason); `tests/test_matrix_agrees_with_code.py` (§A/§B cite only declared nodes or a written waiver, §G resolves, grades match); `tests/test_readme_agrees_with_code.py` (payload blocks byte-equal to live calls, every Table/Figure/§ in the table cited, every grade present, no raw id, positive control). Each carries a failure case of its own, because the 2026-10 gate passed by matching nothing.

**Follow-on.** Publishability — licence file, corpus provenance and the tracked evidence
subset, instrument rights in the API, payload provenance and typed failures (ADR-0007),
packaging, CI, release history and the community surface — is planned and executed in
`2026-12-24-publishability.md`, including what remains blocked on rights holders rather
than on code.

**Still open, recorded rather than fixed.** `has_bled`'s declared episode (`ehae176`) is the one guideline printing no HAS-BLED number — deliberate, and now commented in the module. `reveal2`'s published score range and strata remain unverified against a node; the reading of Table 20's ">7"/">10" as points is stated, not quoted. Grades quoted inside `guideline.recommendation` strings are verified by hand per node, not by a guard: no check can yet tell that a `(Class I, Level B)` beside an id matches that row. `duke_treadmill` still has no `definition` anchor in `ehae177`.
