# Calculator Reference

Detailed guideline references and clinical notes for each calculator.

## What every payload says about itself

Three fields exist so a reader can judge a result without opening this repository.

- **`provenance`** — `contract_version` (the envelope contract this payload conforms
  to), `package_version` (the release), `corpus_stamp` (the digest of the guideline
  index the citations resolved against, recorded in
  `docs/audit/esc-index/PROVENANCE.md`). A stored payload therefore says which edition
  of the guideline text and which code produced it. Payloads from before 0.3.0 have no
  such field; read that as contract version 0. (ADR-0007.)
- **`guideline.title` / `guideline.edition`** — the guideline a citation belongs to, by
  name and year, derived from the declared episode rather than written by hand.
- **`usage_terms`** — on `list_calculators` and `get_calculator_schema`, not per result:
  who holds rights to the instrument, what their published terms say, the URL and the
  date read, plus the separate condition that applies whenever a module declares an ESC
  guideline edition. The MIT licence covers this code and cannot cover the instruments;
  `THIRD_PARTY_NOTICES.md` is the long form.

Failures are data too: `calculate` and `get_calculator_schema` return
`{"ok": false, "error": {"code": …, "errors": [field, type, message]}}` for
`unknown_calculator` and `invalid_input`, and `calculator_defect` / `internal_error`
when the fault is ours. An unknown parameter key is an `invalid_input`, never a silently
dropped variable.

## Guideline node ids — verified against the ESC corpus

Every `guideline` field below was checked node by node against the loaded ESC
corpus with the `ecs-guidelines` tools (the design §16 procedure: search the
episode for the score name, open the candidate, confirm the title and the numbers,
then record `definition`, `bands` and `recommendation` separately). A `—` means the
corpus has no node for that role and the field is null; it does not mean the field
was left unsearched. Node ids are written exactly as the graph names them, `tbl_`,
`fig_`, `chk_` and `sec_` prefixes included — six ids in this repo had been written
without the `tbl_` prefix and did not resolve.

**How to read an id in this file, and what a caller sees.** The calculator declares
the graph id; the payload prints the name. `core/citations.py` rewrites every id in
every citation-bearing string the result assembly emits — `guideline.definition`,
`.bands`, `.recommendation`, `Measure.actions[].source`, `Warning.message` — into the
name the guideline prints for that node, so `tbl_ehae176-ILT6` reaches a caller as
*Recommendation Table 6 … of the 2024 ESC Guidelines for the management of atrial
fibrillation*, `tbl_ehaa612-T29` as *Table 29 …* (a `T` id prints "Table", never
"Recommendation Table", whatever its title says), `fig_ehad194-f16` as *Figure 16 …*,
and a `chk_` chunk as the section it sits in — `chk_019_05_4691d189` prints
**Section 3.2.3**, which is not the number inside the id. `guideline.title` and
`guideline.edition` are derived from the declared `episode`, never written by the
calculator, so a result names the edition it rests on: `dapt` and `precise_dapt` say
2017, `cha2ds2_vasc` says 2020 while the current AF guideline is 2024. Two guards:
`tests/test_core_citations.py::test_no_payload_string_carries_a_raw_node_id` fails if
an unrendered id reaches a caller, and `test_the_citation_index_is_not_stale` fails if
the printed names drift from the corpus.

| Calculator | definition | bands | recommendation | actions (threshold → node) |
|---|---|---|---|---|
| `score2` | `chk_019_05_4691d189` | `tbl_ehab484-T5` | `tbl_ehab484-T23` (I, B) | by age bucket: under 50 — 2.5 → `tbl_ehab484-T23` (IIa, C), 7.5 → `tbl_ehab484-T23` (I, C); 50–69 — 5.0 → (IIa, C), 10.0 → (I, C) |
| `score2_op` | `chk_019_05_4691d189` | `tbl_ehab484-T5` | `tbl_ehab484-T23` (I, B) | 7.5 → `tbl_ehab484-T23` (IIa, C); 15.0 → `tbl_ehab484-T23` (I, C) |
| `score2_diabetes` | `chk_028_03_7883376e` | `tbl_ehad192-T7` | `tbl_ehad192-T12` (I, B; the row is absent from `tbl_ehad192-ILT2`) + `tbl_ehag098-ILT7` (I, B in CKD) + `chk_028_02_703db497` (the scope sentence: T2DM aged 40–69 without ASCVD or severe TOD) | none: treatment rows are keyed to risk categories that ASCVD or severe target-organ damage also satisfy alone |
| `score2_hf` | `chk_024_01_5845df18` | — | `chk_024_01_5845df18` (no class) + `tbl_ehag098-T4` (population, age, do-not-sum footnote) | — (no bands published) |
| `smart` | `chk_019_22_ff92f56e` | — | `chk_019_22_ff92f56e` (no class) | — |
| `smart2` | `tbl_ehag098-T4` | — | `tbl_ehag098-ILT7` (I, B) | — |
| `smart2_hf` | `chk_024_01_5845df18` | — | `chk_024_01_5845df18` (no class) + `tbl_ehag098-T4` | — |
| `life_hf` | `chk_030_01_7dc0a3e4` | — | `chk_030_01_7dc0a3e4` (no class) | — |
| `life_preserved` | `chk_030_01_7dc0a3e4` | — | `chk_030_01_7dc0a3e4` (no class) + `tbl_ehag098-T4` | — |
| `cha2ds2_va` | `tbl_ehae176-T10` | `tbl_ehae176-ILT6` | `tbl_ehae176-ILT6` (I, C at ≥2; IIa, C at 1) | 1 → `tbl_ehae176-ILT6`; 2 → `tbl_ehae176-ILT6` |
| `cha2ds2_vasc` | `tbl_ehaa612-T8` | `tbl_ehaa612-T29` | `tbl_ehaa612-T29` (I, A at ≥2 in men / ≥3 in women; IIa, B at 1 in men / 2 in women) | by sex bucket: men — 1 → `tbl_ehaa612-T29` (IIa, B), 2 → `tbl_ehaa612-T29` (I, A); women — 2 → (IIa, B), 3 → (I, A) |
| `has_bled` | `tbl_ehaa612-T10` | `chk_052_03_c45101e7` + `chk_032_03_c9a81162` + `chk_125_03_c866eb74` + `chk_045_02_22634bdf` ³ | `tbl_ehaa612-T29` (I, B) / `tbl_ehae176-ILT12` (III, B) | none: the 2024 row is a prohibition, not a threshold-attached action |
| `grace2` | `chk_084_02_b3e5296c` | `tbl_ehad191-T5` + `fig_ehad191-f8` ¹ | `tbl_ehad191-T5` (**IIa**, A, at GRACE >140) + `fig_ehad191-f8` | none: the >140 recommendation is keyed to the GRACE score, which is not a measure this calculator emits |
| `dapt` | `chk_017_02_a44dfbb3` | `chk_017_02_a44dfbb3` + `tbl_ehx419-T3` | `tbl_ehx419-T7` (IIb, A) | none: the ≥2 statement reports trial results, not a recommendation |
| `precise_dapt` | `tbl_ehx419-T3` | `tbl_ehx419-T3` | `tbl_ehx419-T7` (IIb, A) | 25 → `tbl_ehx419-T3` (no grade printed on that row) |
| `euroscore_ii` | `chk_023_01_1a65491a` | `tbl_ehaf194-ILT4` fn ᴅ; the 2021 joint `>8%`/`<4%` pair as superseded text in `tbl_ehaf194-T4` (2021 column), `fig_ehab395-f4` and `chk_103_02_92555a7c`; the 4–8% tier printed for STS-PROM alone in `chk_050_01_7bf4125b`; `chk_030_02_01178252` says no EuroSCORE II cut-offs are established | `tbl_ehaf194-ILT4` (I, B — the grade's subject is low-risk SAVR, not the score) + `tbl_ehaf194-T4` (change table, 2021 column) | none: the `>8%` TAVI row is `tbl_ehaf194-T4`'s **2021** column, superseded in 2025 |
| `rcri` | `tbl_ehac270-T6` | — | `tbl_ehac270-ILT2` (I, B) | — (no bands published; the per-score rates, score 0 included, are `chk_028_02_d096a019`'s) |
| `pesi` | `tbl_ehz405-T7` | `tbl_ehz405-T7` | `tbl_ehz405-T18` (IIa, B) | none: `tbl_ehz405-T23` (IIa, A) attaches early discharge to *low*-risk PE, a ceiling |
| `spesi` | `tbl_ehz405-T7` | `tbl_ehz405-T7` | `tbl_ehz405-T18` (IIa, B) | none, same reason |
| `geneva` | `tbl_ehz405-T5` | `tbl_ehz405-T5` | `tbl_ehz405-T17` (I, A for the strategy; I, C for anticoagulation, declared as the action ladder; III, A against D-dimer at high probability, a prohibition the ladder cannot carry) | by version bucket: original — 4 → `tbl_ehz405-T17` (I, C); simplified — 2 → `tbl_ehz405-T17` (I, C); on the two-level scale, 6 / 3 → `tbl_ehz405-T17` (I, C) |
| `pah_risk_3strata` | `tbl_ehac237-T16` | `tbl_ehac237-T16` (strata + mortality columns) + SPAHR (floors) ⁴ | `fig_ehac237-f9` (no class for the score) | 2.5 → `fig_ehac237-f9` (IIa, no level printed) |
| `pah_risk_4strata` | `tbl_ehac237-T18` | `tbl_ehac237-T18` | `fig_ehac237-f9` (no class for the score) | 3 → `fig_ehac237-f9` (IIa, no level printed); 4 → `tbl_ehac237-T20` (no grade printed) |
| `reveal2` | `chk_054_02_9a23d970` | — ¹ | `chk_054_02_9a23d970` (no class) | 8 → `tbl_ehac237-T20`; 11 → `tbl_ehac237-T20` |
| `reveal2_lite` | `chk_054_02_9a23d970` | — ¹ | `chk_054_02_9a23d970` (no class) | none: `tbl_ehac237-T20`'s >7 and >10 are stated on the REVEAL 2.0 scale, not Lite 2's |
| `hcm_risk_scd` | `chk_062_13_d51a88dc` | `fig_ehad194-f16` | `fig_ehad194-f16` (IIb at ≥4 to <6; IIa at ≥6; no levels printed) + `tbl_ehad194-ILT23` (I, B, secondary prevention) | 4.0 → `fig_ehad194-f16` (IIb); 6.0 → `fig_ehad194-f16` (IIa) |
| `lmna_risk_vta` | `tbl_ehad194-T21` | — ¹ | `tbl_ehad194-ILT26` (IIa, C) + `tbl_ehad194-T21`, `chk_074_02_2ac60757`, `fig_ehad194-f17`, `chk_068_05_0e064e24`, `fig_ehad194-f16`, `chk_049_06_73aaf57c` | none: no `ehad194` node keys a class-graded action to a threshold of this score's output; the keyed statement is `ehac262`'s |
| `pln_risk` | `tbl_ehad194-T21` | — ¹ | `tbl_ehad194-ILT26` (IIa, C) + `tbl_ehad194-T21`, `chk_074_02_2ac60757` (the same endorsement, naming PLN's own calculator), `fig_ehad194-f17`, `fig_ehad194-f16`, `chk_068_05_0e064e24`, `chk_049_06_73aaf57c` | none: no `ehad194` node keys a class-graded action to a threshold of this score's output; the keyed statement is `ehac262`'s `chk_049_06_73aaf57c`, an LMNA statement with no PLN equivalent in the corpus |
| `lqts_diagnostic_score` | `tbl_ehac262-T10` | `chk_055_02_e97522ca` ⁴ | `chk_055_02_e97522ca` (no class) | none: the criterion is a diagnosis, not an action |
| `duke_treadmill` | — | `tbl_ehae177-ILT14` + `tbl_ehz425-T6` (2019 text, superseded) ⁴ | `tbl_ehae177-ILT14` (I, B) | 5.0 → `chk_021_03_6bfde87d` (no grade printed) |
| `khorana` | `chk_072_07_856b54d0` | — ¹ ⁴ | `chk_072_06_e8525f19` + `chk_072_07_856b54d0` (no class) | 2 → `chk_072_07_856b54d0` (no grade printed) |
| `qrisk3` | — | `chk_023_01_af86d4a3` + `tbl_ehab484-T5` | `chk_023_01_af86d4a3` (a mention, no class) | none (no ESC anchor) |
| `framingham_hard_chd` | — | `chk_079_03_c94b0083` + `chk_013_01_e42cf959` | — | none (no ESC anchor) |
| `prevent_cvd_base10y` | — | `chk_024_01_5845df18` | `chk_024_01_5845df18` (a mention of a different PREVENT instrument) | none (no ESC anchor) |

**¹ The cut-offs are real but no ESC node prints them.** `guideline.bands` is null,
`primary_publication` carries the source, and the measure keeps whatever ladder the
score's own literature supports. This is a statement about the corpus, not about the
calculator: `reveal2`'s ≤6 / 7–8 / ≥9, `reveal2_lite`'s ≤5 / 6–7 / ≥8 and
`khorana`'s 0 / 1–2 / ≥3 tertiles appear nowhere in the 42 loaded episodes. `ehad194`
names both the LMNA and the PLN risk score in `tbl_ehad194-T21` without a threshold,
and neither calculator now carries a ladder: both measures are declared
`NoBandsPublished`, so the `<5 / 5–15 / >15` rungs they used to publish are gone and
the base's standing `no_published_risk_categories` warning names the measure on every
result (`tests/test_lmna_risk_vta.py::TestNoPublishedCategories`,
`tests/test_pln_risk.py::TestNoPublishedCategories`). What the corpus does weigh
beside these scores is `ehac262`'s *different* cut-off — `chk_049_06_73aaf57c`
(2022 VA/SCD, "5-year estimated risk ≥10%") — which is a statement about a different
guideline and is not adopted as a band. `ehad194` is not silent about predicted 5-year
risk — `fig_ehad194-f16` routes an HCM patient at ≥4 to <6% to "ICD (Class IIb)" and at
≥6% to "ICD (Class IIa)", and `chk_068_05_0e064e24` restates the 10% rule inside the
episode — but those are HCM Risk-SCD's numbers and a generic cardiomyopathy threshold,
not a rung on this score's output. `grace2` sits in the same class: its percentage
ladders are unprinted, and its `bands` cell now names the two nodes that grade the
*score* (`>140`) rather than the percentages.

**² Actions are declared on the bucket whose ladder they belong to.** A `ByInput`
ladder carries a `BucketLadder` per bucket (`core/declaration.py`), so the thresholds
a guideline grades per age, sex or version now travel with that bucket's bands rather
than being withheld:

- `score2` — `tbl_ehab484-T23`: treatment *is recommended* at SCORE2 ≥7.5% (under 50) / ≥10% (50–69) (I, C) and *should be considered* at ≥2.5% / ≥5% (IIa, C).
- `cha2ds2_vasc` — `tbl_ehaa612-T29`: OAC *is recommended* at ≥2 in men or ≥3 in women (I, A) and *should be considered* at 1 in men or 2 in women (IIa, B).
- `geneva` — `tbl_ehz405-T17` with the categories from `tbl_ehz405-T5`: anticoagulation *without delay* at intermediate or high clinical probability, i.e. ≥4 original or ≥2 simplified (I, C).

A flat list would attach one bucket's threshold to another bucket's patients, which is
the failure `tests/test_band_action_consistency.py::test_every_action_floor_is_a_band_floor`
and the bucket-ladder tests (`TestAgeKeyedActionLadder`, `TestSexKeyedActionLadder`,
`TestVersionKeyedActionLadder`) keep from recurring. What the action envelope still
cannot express is a **ceiling** (`tbl_ehz405-T23`'s early discharge for low-risk PE;
`tbl_ehaf194-ILT4`'s `<4%` low-surgical-risk row), a **prohibition** (the 2024 AF
Class III row on bleeding scores; `tbl_ehz405-T17`'s Class III row on D-dimer at high
probability; the 2020 AF Class I/A row against antithrombotic therapy at 0 / 1 points),
a **range** (Figure 9's "low or intermediate" rungs), and an action keyed to a measure
the calculator does not emit (`grace2`'s `>140`). Each banded measure that declares no
action states which of those it is, and the phrase is checked to appear in the module:
`tests/test_band_action_consistency.py::NO_ACTION_REASONS`.

**³ `has_bled` is a found contradiction, not an unfound citation.** No node publishes
this ladder **as a category ladder**: no ESC text gives a 2-point or a 5-point band
floor. What the corpus does print is a **3**, as a cut rather than a band — `ehx419`
`chk_032_03_c9a81162`: *"a high risk of bleeding (e.g. HAS-BLED score ≥3) is not a
reason to withhold OAC"*, and `ehy339` `chk_125_03_c866eb74`, which names *"HAS-BLED ≥3"*
for *"more regular review and follow-up"* — neither with a class. The ladder's own rungs
are `low` 0–1, `moderate` 2, `high` 3–4, `very_high` ≥5, so a 3 resolves to `high`, which
is the direction those two sentences agree on. What remains a contradiction is the low
boundary: `chk_052_03_c45101e7` calls *"HAS-BLED 0 − 2"* **low** risk where this ladder
puts 2 in `moderate`, and every result carries `scales_disagree` naming both bandings and
that boundary (`tests/test_has_bled.py::TestBandLadderProvenance`). `guideline.bands`
names all four nodes, including `chk_045_02_22634bdf` (2024 AF recommends no specific
bleeding score, so it offers no ladder to adopt in their place). The ladder is unchanged
— a future reader should not re-search this, and any change to it is a decision about
which source to follow, not a citation fix.

**⁴ One of the two floors is sourced, the other is not.** `tbl_ehae177-ILT14` prints
"Duke Treadmill Score < −10" and nothing else about Duke categories, so the `low`
floor at 5.0 is the Hayes convention, not ESC text — what the −10 floor *means* as an
outcome is printed by a different, older node the declaration cites beside it:
`ehz425` Table 6 (2019 CCS, superseded), *"Cardiovascular mortality >3% per year
according to Duke Treadmill Score"*; `chk_055_02_e97522ca` prints "a
LQTS risk score >3" and nothing else, so the `intermediate` floor at 1.5 is unconfirmed
while the `high` floor at 3.5 is the guideline's own. Both unconfirmed halves come from
the score's literature and are declared as they are, in the `bands` field itself. The
same split runs through `pah_risk_3strata`: `tbl_ehac237-T16` prints the three strata
and their estimated 1-year mortality columns (low <5%, intermediate 5–20%, high >20%)
over qualitative per-variable cells, with no points row and no composite score — the
mean-of-grades method and its 1.5 / 2.5 floors are the Swedish PAH Registry (SPAHR)
adaptation, while the mortality columns are ESC's own and now band
`estimated_1y_mortality_pct`. By contrast `tbl_ehac237-T18` does publish points and the
divide-and-round rule, which is why `pah_risk_4strata` can cite its table alone — and
why its mortality measure cannot be banded at all: Sec 6.2.7's four rates
(0–3% / 2–7% / 9–19% / >20%) are overlapping observed ranges, not cut-offs. `khorana`
is the same problem in reverse: ESC's prose prints "high-risk ambulatory patients
… (Khorana score ≥ 2)" and no category table, so `high` starts where the guideline
puts it, at 2, while the 2008 publication's ≥ 3 tertile still keys the 2.5-month VTE
range reported in `audit` — a 2-point patient is not handed the ≥ 3 group's incidence.

## The resolved-variable ledger (`variables[]`)

Every `calculate` response carries `variables[]`: one entry per input the score was built
on, stating what the tool received, in what unit, what the model used, and prose saying
what happened in between. The LLM extracts the variables and the server computes
deterministically; the ledger is what lets a clinician check the extraction before it
becomes a decision — `hs-CRP — 3.0 mg/dL — supplied` is enough for a reader who knows the
lab reported mg/L to stop. Design:
`docs/superpowers/specs/2026-10-13-resolved-variable-ledger-design.md`; decisions and
rulings: ADR-0006. The base class builds every row from the validated model, the raw
input and at most five per-call declarations on `Computation`; no calculator writes a row.

Each entry carries `field` (the input-model name), `label` (the field's `title`),
`state`, `value` (the raw input as the caller sent it, before normalisation), `unit`,
`used_value`, `used_unit` and `derivation` (prose; null when nothing happened).

**The five states.**

| state | meaning |
|---|---|
| `supplied` | The caller set the field and the model read it. |
| `defaulted` | The field has a model default and the caller left it unset. |
| `imputed` | The input was absent and the model chose the value from published cohort statistics — SCORE2-HF's HbA1c at the derivation-cohort median, with the clinical consequence stated in the row's prose. |
| `not_supplied` | Absent, and the calculator declared it a candidate for this call: the model would have read it had it been present (`pah_risk_3strata`'s ungraded Table 16 variables). Absent fields the model would not have read are not echoed. |
| `ignored` | Supplied, read by the model's input handling, and then discarded — SCORE2-HF's HbA1c when `diabetes` is false. The discarded number stays in `value`, `used_value` is null, and the same entry emits the `predictor_ignored` warning. |

**What `used_value` means.** The supplied quantity expressed in the scale the model's
equations use. Where nothing was rescaled it equals the validated value, and `used_unit`
repeats `unit`, with `derivation` null. It is never an intermediate term of the equation:
centring, scaling, log transforms and squared terms are out of scope (spec N1). A changed
number without prose is a contract violation (`test_19`), and that check compares
`used_value` to the **validated** value: a `used_value` that differs from the validated
value beyond meaning-preserving normalisation — case folding, whitespace, enum aliases —
always arrives with a stated reason. `value` is the raw input, so a row can show
`value: "F"`, `used_value: "female"`, `derivation: null`; spec decision E makes
normalisation deliberately prose-free.

**PREVENT's conversion.** The one unit-conversion row in the corpus. The PREVENT
equations consume cholesterol in mmol/L and `chol_unit` says which scale the caller
supplied: on `mg/dl` the row reads `value: 220, unit: "mg/dL"` →
`used_value: 5.689, used_unit: "mmol/L"`, with prose naming the factor 38.67; on `mmol/l`
the row states the scale and converts nothing. The supply scale is a per-call fact set by
the selector, so it rides on the row, not on the field declaration (ADR-0006, Ruling 9).
The equations then centre and scale the term — that part is not in the ledger, and the
prose says so.

**What `ignored` means.** The model read the value and discarded it on the branch that
ran — not "not read". The distinction matters: SMART2-HF's `hscrp` defaults to 2.0 mg/L,
which is the model's own centring value, so the CRP term contributes exactly zero; that
row is `defaulted`, because the field was read and landed on nothing, not `ignored`.

The ledger states what the score was built on, not what the ward note said. A value
extracted in the wrong scale arrives here in the scale the model read it in — visible,
not corrected; plausibility checking of supplied values is a separate feature (spec N3).

## SCORE2 / SCORE2-OP / SCORE2-Diabetes

**Class I, Level B** in the 2021 ESC Guidelines on CVD prevention (`tbl_ehab484-T23`):

The **band cut-offs come from a different node**, and the repo cited only T23 for
years (design §19.3). `tbl_ehab484-T5`, "Cardiovascular disease risk categories based
on SCORE2 and SCORE2-OP in apparently healthy people according to age", is where the
boundaries are printed:

| Age | Low-to-moderate | High | Very high |
|---|---|---|---|
| <50 years | <2.5% | 2.5 to <7.5% | ≥7.5% |
| 50–69 years | <5% | 5 to <10% | ≥10% |
| ≥70 years | <7.5% | 7.5 to <15% | ≥15% |

`score2` declares the first two rows as a `ByInput` age ladder and `score2_op` the
third. T23 also carries the treatment actions attached to those same thresholds, and
they are declared on the bucket whose ladder they belong to: under 50 — `should be
considered` at 2.5 (**IIa, C**), `is recommended` at 7.5 (**I, C**); 50–69 — at 5.0
(IIa, C) and 10.0 (I, C); ≥70 (`score2_op`) — at 7.5 (IIa, C) and 15.0 (I, C). The
(I, B) grade at the head of this section is T23's row on *estimating* risk, not the
treatment rows, which print level C. See note ² at the top of this file.

> *"In apparently healthy people <70 years ... estimation of 10-year fatal and non-fatal CVD risk with SCORE2 is recommended."* (and ≥70 years with SCORE2-OP)

What the calculators declare, and what the corpus only prints:

- **Declared:** `score2` and `score2_op` rest on `ehab484` — Sec 3.2.3 as definition, `tbl_ehab484-T5` as bands, `tbl_ehab484-T23` as recommendation and action source; `guideline.edition` says 2021. `score2_diabetes` additionally declares the **2026 ESC/ERA CKD guidelines** recommendation table `tbl_ehag098-ILT7` (**Class I, Level B**), whose row reads "…the use of the SCORE2-Diabetes risk score is recommended in patients with both CKD and type 2 diabetes but without symptomatic ASCVD…"; `smart2` declares the same node for its own score.
- **Not declared:** the 2024 ESC Hypertension guideline's recommendation table (`ehae178`, Class I, B: "SCORE2 is recommended for assessing 10-year risk of fatal and non-fatal CVD among individuals aged 40–69 years with elevated BP…"; SCORE2-Diabetes Class IIa, B there) is in the corpus and is cited by no calculator in this family, so no result rests on it.

Primary recommendation for SCORE2-Diabetes in T2DM: the **2023 ESC Diabetes guidelines**
(`ehad192`), Table 12 — the "What to do" table — where the row reads "In patients with
T2DM without symptomatic ASCVD or severe TOD, it is recommended to estimate 10-year CVD
risk via SCORE2-Diabetes" (**Class I, Level B**). The same row appears in `ehad192`'s
"New recommendations" change table, and the section's own recommendation table
(`tbl_ehad192-ILT2`) omits it; the declaration says so rather than citing a change table
as live text. That guideline's scope sentence (`chk_028_02_703db497`, also declared)
states the eligible population as **T2DM aged 40–69 without ASCVD or severe target-organ
damage**. The input model is wider — it accepts 18–69, and one unstratified ladder covers
the whole accepted range — so a call below 40 is answered with the estimate *plus* an
`extrapolated_predictor` warning naming the guideline's range: the number is not refused
and not passed off as guideline-endorsed.

### SCORE2-HF

Named in two 2026 guidelines, with **no recommendation class assigned**.

2026 ESC HF guidelines (Sec 4.1.2 *Risk scores for individuals without heart failure*, `ehag100`):

> *"To assist in more individualized HF risk estimation, the use of risk scores may be considered… The American Heart Association (AHA) PREVENT-HF risk score and the ESC SCORE2-HF were both derived to estimate risk in people without pre-existing HF over a 10-and 30-year horizon. The ESC risk scores have been calibrated for low-, moderate-, high-, and very high-risk countries to fit the European population."*

2026 ESC/ERA CKD guidelines (Sec 4.2.1, **Table 4** `tbl_ehag098-T4`) list SCORE2-HF among the scores that incorporate eGFR — for individuals **without** pre-existing ASCVD, age ≥40, **any diabetes status**, outcome "Incident HF". Table 4's footnote governs how its output may be used:

> *"Scores not for use in patients with kidney failure. Risk of ASCVD and HF from separate equations should not be summed as combined estimates could be inflated."*

Note that 2026 HF Table ILT1 (*Recommendations for prevention of heart failure*) contains **no row about risk scores at all** — Sec 4.1.2 is prose, which is why no class is assigned.

Primary source: SCORE2-HF Writing Group and ESC Cardiovascular Risk Collaboration. Prediction of incident heart failure in individuals without prior cardiovascular disease: the SCORE2-HF risk model. *Eur Heart J* 2026;47(34):4758–4772 — PMID 41810943, PMC13549722. Derived in UK Biobank + 23 ERFC cohorts (611 778 people without prior CVD or HF, 21 818 incident HF events), recalibrated with WHO mortality data plus five population data sources (>36 million people, 515 466 incident HF events), externally validated in CPRD, HUNT3 and the Estonian Biobank (1 336 824 people, 36 841 HF events); C-indices 0.827 / 0.839 / 0.874.

**Method.** One sex-specific **Fine–Gray subdistribution** linear predictor over age, smoking, systolic blood pressure, antihypertensive medication use, BMI (with a quadratic whose sign flips by sex), ln eGFR (with its square), and type 2 diabetes — plus, in diabetics only, age at diagnosis and HbA1c. Every predictor also carries an age interaction, because associations with HF weaken with age. The competing risk of non-HF death is already inside the subdistribution coefficients and the recalibration, so unlike `smart2_hf` there is **no lifetable at use time**: `uncalibrated = 1 − baseline_survival^exp(LP)`, then a region- and horizon-specific rescaling of `ln(−ln(1 − uncalibrated))`. Closed-form, exactly like `score2`.

**SCORE2 vs SCORE2-HF** — same population, same four European regions, different endpoint:

| | `score2` / `score2_op` / `score2_diabetes` | `score2_hf` |
|---|---|---|
| Predicts | fatal + non-fatal atherothrombotic CVD (MI, stroke, CVD death) | **incident heart failure** (any ejection fraction) |
| Lipids | total and HDL cholesterol (non-HDL in SCORE2-Diabetes) | **none** — no cholesterol input at all |
| Adds | — | eGFR, BMI, antihypertensive medication use |
| Horizons | 10-year | 10-year, **and 30-year for ages 40–59** |
| Baseline survival | 0.9605 M / 0.9776 F | 0.9885 M / 0.9924 F |
| Age range | 40–69 (SCORE2-OP ≥70) | 40–84 (the official calculator's own domain) |

**One model, two input modes.** SCORE2-HF uses age at diabetes diagnosis and HbA1c only in people with type 2 diabetes, and those are the least available variables in the whole model — missing for **53%** and **49%** of diabetics in the derivation cohorts. The official Excel refuses to output anything when a diabetic patient's details are blank. `score2_hf` instead imputes them at the derivation-cohort medians (**HbA1c 51 mmol/mol men, 52 women; age at diagnosis 54 / 55**), records each one as an `imputed` row of the `variables[]` ledger — the number used, the cohort median it came from, and the advice to supply the real value (ADR-0006). Imputing at the model's centring values instead (HbA1c 31 mmol/mol — a *non-diabetic* level) would understate 10-year risk by 0.6–1.3 percentage points; for a long-duration, poorly controlled diabetic the gap can reach 7.8 points. There is no separate "lite" calculator: the Excel is the full model, and no simplified SCORE2-HF has been published (see `docs/plans/score2-hf-risk.md` §0).

**Caveats to keep in mind**

- **No risk categories exist.** Neither the paper nor either guideline defines cut-offs, so `hf_risk_10y` and `hf_risk_30y` are declared `NoBandsPublished` and the base emits the standing `no_published_risk_categories` warning naming both. The paper uses a **≥10% 10-year HF risk** descriptively when characterising populations ("6%, 8%, 25%, and 38% were estimated to have ≥10% risk of incident HF") without attaching any clinical action to it.
- **Do not sum it with a SCORE2 CVD risk.** The paper: *"simple summation of SCORE2 CVD and HF risk estimates to give total CVD risk is not advisable and may result in inflated estimates of overall CVD risk"*; the 2026 CKD Table 4 footnote says the same. The calculator returns that warning on every result.
- **Primary prevention only.** The model excludes people with prior CVD or HF. For incident HF in established ASCVD use `smart2_hf`; for established HF use `life_hf` (HFrEF) or `life_preserved` (HFpEF).
- **`antihypertensive_medication` is medication use, not hypertension.** A patient with lifestyle-controlled hypertension who is not on treatment is `false`. The paper's Figure 3 definition of hypertension ("antihypertensive use or SBP ≥140 mmHg") is a grouping for that figure, not a model input. Even the official workbook's hidden sheet mislabels this row "Hypertension status".
- **Smoking is current vs everything else** — former and never smokers are both `false`. **Diabetes means type 2**; there is no type 1 representation.
- **eGFR must be CKD-EPI 2021** (race-free), unlike `score2_diabetes` and `smart2_hf`, which specify CKD-EPI 2009. Range 30–150; kidney failure is excluded per the CKD footnote.
- **The 30-year estimate exists only for ages 40–59** (`risk_30y_pct = null` with a warning above that), and it is calibrated from the **uncalibrated 10-year risk** — there is no 30-year baseline survival.
- **Region ordering is not monotone at 30 years.** The high- and very-high-risk 30-year slopes (0.3944 and 0.3275 in men) are much flatter than the moderate-risk one, so past an uncalibrated 10-year risk of about 6.8% (men) / 10.4% (women) the high region estimates *less* 30-year risk than the moderate region. That is in the publication, not a transcription error. Ten-year risks stay ordered across regions at all realistic inputs.
- **Extreme inputs saturate** at ~100% and can invert both the horizon and region ordering; a warning is issued above 95%.

**Verification.** The author's local copy of `docs/SCORE2-HF_calculator.xlsm` is byte-identical (md5 `2667a503e50ce8cea51a2cae8aa30866`) to the published Supplementary Appendix S1; the workbook is not redistributed in this repository (`THIRD_PARTY_NOTICES.md`), so check the parity claim by fetching the published file and comparing that md5. `tests/test_score2_hf.py::TestOfficialExcelParity` reproduces that workbook's cached cells — both linear predictors, both uncalibrated risks, and all 16 region × sex × horizon outputs for its default patient (a 55-year-old man, low-risk region, SBP 120, BMI 25, current smoker, eGFR 90). Nineteen of those 20 golden values are asserted with `==`, i.e. bit-for-bit; the male linear predictor alone differs by one unit in the last place (4e-17 absolute), because the workbook's cached cell holds one fewer significant digit than a double does. The end-to-end public result is asserted at `abs=0.005`, since `score` is rounded to 2 dp.

## CHA2DS2-VA

Preferred stroke risk score per 2024 ESC AF guidelines (`tbl_ehae176-ILT6`; the score itself is defined in `tbl_ehae176-T10`, "Updated definitions for the CHA2DS2-VA
score"). Sex-neutral: score ≥2 is Class I, Level C for OAC; score 1 is Class IIa, C.
Both thresholds are declared as actions on the measure, each carrying the grade
Recommendation Table 6 prints beside it — I/C at 2, IIa/C at 1.

> *"A CHA2DS2-VA score of 2 or more is recommended as an indicator of elevated thromboembolic risk for decisions on initiating oral anticoagulation."*

## CHA2DS2-VASc

Class I, Level A in 2020 ESC AF guidelines (`tbl_ehaa612-T29`; the score itself is
defined in `tbl_ehaa612-T8`, "CHA2DS2-VASc score"):

> *"For stroke risk assessment, a risk-factor-based approach is recommended, using the CHA2DS2-VASc clinical stroke risk score."*

Superseded by CHA2DS2-VA in the 2024 update, which removes the sex criterion.

T29 also attaches the anticoagulation actions to sex-specific thresholds, and they are
declared on the sex bucket whose ladder they belong to: **men** — 1 → *oral
anticoagulation should be considered* (IIa, B), 2 → *is recommended* (I, A); **women**
— 2 → should be considered (IIa, B), 3 → is recommended (I, A). Before the bucket
carried its own action ladder these had to stay undeclared, because one flat list
would have handed a woman at 2 points the Class I sentence that belongs to her at 3
(`tests/test_cha2ds2_vasc.py::TestSexKeyedActionLadder`).

The 2020 grading still stands as 2020 text, but the instrument does not stand as the
current one: every result carries `instrument_superseded`, naming the 2024 AF
guideline's sex-neutral CHA2DS2-VA and the sibling `cha2ds2_va` calculator
(`test_the_only_warning_is_the_superseded_instrument`). It is not
`recommendation_superseded` — no class here was withdrawn, the guideline simply changed
the score. The Class I/A row of T29 against antithrombotic therapy at 0 points in men /
1 in women is a prohibition and has no `at_least` form; it is stated in `description`.

## HAS-BLED

Conflicting ESC evidence:

- **2020 AF guidelines** (`tbl_ehaa612-T29`, Class I, Level B): *"For bleeding risk assessment, a formal structured risk-score-based bleeding risk assessment is recommended."*
- **2024 AF guidelines** (`tbl_ehae176-ILT12`, Class III, Level B): *"Use of bleeding risk scores to decide on starting or withdrawing oral anticoagulation is not recommended in patients with AF to avoid under-use of anticoagulation."*

The score's components are in `tbl_ehaa612-T10`, "Clinical risk factors in the
HAS-BLED score" — the 2024 guideline prints no component table of its own. The two
editions are both declared on `guideline.recommendation`, and every result carries
`recommendation_superseded` naming both grades and what the score may still be used
for. Use it for identifying modifiable risk factors, not OAC decisions.

**No node prints this ladder as categories, and one does contradict its low end.** No
ESC text gives the 2-point or 5-point band floors this ladder declares. The number the
corpus does print is **≥3 as a high-bleeding-risk cut, with no class attached**: `ehx419`
`chk_032_03_c9a81162` — *"a high risk of bleeding (e.g. HAS-BLED score ≥3) is not a reason
to withhold OAC"* — and `ehy339` `chk_125_03_c866eb74`, which names *"HAS-BLED ≥3"* for
*"more regular review and follow-up"*. The ladder's `high` rung starts at 3, so those two
sentences and this ladder point the same way; a cut is not a band floor, so the rungs stay
undeclared. What does conflict is the low boundary: `chk_052_03_c45101e7` calls **0–2 low
risk** where this ladder puts `low` at 0–1 and 2 in `moderate` (`high` is 3–4,
`very_high` ≥5). `guideline.bands` names all four nodes — that one, the two ≥3 cuts, and
`chk_045_02_22634bdf` (2024 AF recommends no specific bleeding score, so it offers no
ladder to adopt in their place) — and every result carries `scales_disagree` naming both
bandings and the boundary that differs, 2
(`tests/test_has_bled.py::TestBandLadderProvenance`). See note ³ at the top of this file.
Changing the ladder is a decision about which source to follow, not a citation fix.

## DAPT Score

Formal recommendation in the 2017 ESC/EACTS focused update on dual antiplatelet therapy (Sec 3.5, `tbl_ehx419-T7`, **Class IIb, Level A**):

> *"The use of risk scores designed to evaluate the benefits and risks of different DAPT durations may be considered."*

Also referenced in 2023 ESC ACS guidelines (Sec 8.2.2, with score details in Supplementary data online) and listed in the 2017 focused update's `tbl_ehx419-T3` as validated for DAPT duration decision-making. Score ≥2 supports prolonged DAPT.

**Where the ≥2 cut-off actually comes from.** `tbl_ehx419-T3` is a two-column table and the corpus's DAPT-score column is empty, so no *table* prints the boundary. The node that does is the prose chunk `chk_017_02_a44dfbb3`:

> *"Within the DAPT trial, a high-risk score (i.e. a score ≥2) selected patients who showed a reduction in MI/stent thrombosis and cardiovascular or cerebrovascular events risk … after a prolonged, 30-month DAPT, with only a modest increase in bleeding risk … In turn, a low-risk score (<2) selected patients … who did not derive any reduction of ischaemic events from prolonging DAPT."*

That is a report of trial results rather than a recommendation attached to a threshold, so `dapt` declares **no actions**: T7's Class IIb is about using a risk score at all, not about crossing 2 — the reason the declaration states, and the reason `tests/test_band_action_consistency.py` requires it to sit in the module. The same chunk lists the nine factors and the −2 to +10 range, which is why it is also the definition node. `guideline.bands` carries both nodes and says which does what: the prose chunk for the ≥2 / <2 split, `tbl_ehx419-T3` as the risk-score table that prints the PRECISE-DAPT cut-off only and so cannot band this ladder. The declared episode is `ehx419`, so `guideline.edition` prints **2017** on every result — this is a focused update, not a current guideline.

## PRECISE-DAPT

Referenced in 2023 ESC ACS guidelines (`fig_ehad191-f12`):

> *"Patients with a PRECISE-DAPT score of ≥25 are regarded as high bleeding risk."*

Covered by the 2017 ESC/EACTS focused update on DAPT (`tbl_ehx419-T7`, **Class IIb, Level A**): *"The use of risk scores designed to evaluate the benefits and risks of different DAPT durations may be considered."* `tbl_ehx419-T3` lists PRECISE-DAPT as validated for DAPT duration decision-making and states the decision itself — *"Decision making cut-off suggested | Score ≥25 → Short DAPT; Score <25 → Standard/long DAPT"*, with the strategies compared given as "Short DAPT (3–6 months) vs. Standard/long DAPT (12–24 months)". That row is the source of the ≥25 action on the measure; the <25 arm is a ceiling and has no `at_least` form. The action carries no class and no level, because the row it comes from prints neither: the IIb/A grade belongs to T7, which recommends using a risk score, not crossing this threshold.

## PESI / sPESI

Class IIa, Level B per 2019 ESC PE guidelines (`tbl_ehz405-T18`, "Recommendations for
prognostic assessment"). The **items, weights and risk classes come from a different
node**: `tbl_ehz405-T7`, "Original and simplified Pulmonary Embolism Severity Index",
which prints "Class I: ≤65 points very low 30 day mortality risk (0–1.6%)" through
"Class V: >125 points very high mortality risk (10.0–24.5%)", and for sPESI "0 points
= 30 day mortality risk 1.0%" / "≥1 point(s) = 30 day mortality risk 10.9%". The repo
had cited T18 for both roles.

The item boundaries are read as the table prints them, including the one place the pre-envelope module did not: "Respiratory rate **>30** breaths per min" is strict, unlike "Pulse rate ≥110 b.p.m.", so a rate of exactly 30 scores nothing. That was an arithmetic slip, corrected on the 2026-12-24 grounding pass; sweeping every input with the rate at exactly 30 (7168 combinations) moves 1470 of them down one class and none up, and `test_the_respiratory_rate_boundary_is_strict_as_the_table_prints` pins both sides of the boundary.

`audit.published_class` carries the rung's published name —
`"Class IV (High Risk)"` for the rung Table 7 prints as `Class IV: 106–125 points high
mortality risk (4.0–11.4%)`. That string is a **normalisation**, not a quotation: the
numeral is the guideline's, the parenthesised severity words are the score's own class
name joined to it, and the audit value is keyed off the band slug by `PESI_PUBLISHED_CLASS`
so the two names cannot drift apart. The accepted inputs produce **18 to 350** points
(age 18–120 plus at most 230 points of sex, comorbidity and vital-sign criteria), not an
open-ended 0-and-up total.

> *"Use of clinical prediction rules integrating PE severity and comorbidity, preferably the PESI or sPESI, should be considered for risk assessment in the acute phase of PE."*

No updated PE guideline exists.

## Revised Geneva Rule — pre-test probability of PE (not severity)

PESI and sPESI answer "how sick is this confirmed PE?". The **revised Geneva rule** answers the earlier question, "how likely is PE before imaging?" — and the 2019 guideline keys its D-dimer and CTPA thresholds to that answer (**Class I, Level A**, Sec 4.11 Table 17):

> *"It is recommended that the diagnostic strategy be based on clinical probability, assessed either by clinical judgement or by a validated prediction rule."*

Both point scales live in one guideline table (Sec 4.2, **Table 5** `tbl_ehz405-T5`) and in one calculator, selected by the `version` input; `points_by_version` always reports both. T5 is also the definition and the bands node, and the recommendations are `tbl_ehz405-T17`.

**The anticoagulation action is declared, per version.** T17's Class I, Level C row — anticoagulation without delay while the diagnostic work-up is in progress, at intermediate or high clinical probability — fires on the threshold of the bucket the patient was scored in: **original ≥4**, **simplified ≥2** on the three-level measure, and **≥6 / ≥3** on the two-level one. A flat ladder would have read a simplified total against the original threshold, which is why these sit on the version-keyed buckets (`tests/test_geneva.py::TestVersionKeyedActionLadder`). T17's Class III, Level A row against D-dimer testing at high clinical probability is a prohibition and has no `at_least` form; the same limit stops the low-risk side of the strategy rows (note ²).

| Item | Original | Simplified |
|---|:---:|:---:|
| Previous PE or DVT | 3 | 1 |
| Heart rate 75–94 / ≥95 b.p.m. | 3 / 5 | 1 / 2 |
| Surgery or fracture within the past month | 2 | 1 |
| Haemoptysis | 2 | 1 |
| Active cancer | 2 | 1 |
| Unilateral lower-limb pain | 3 | 1 |
| Pain on lower-limb deep venous palpation **and** unilateral oedema | 4 | 1 |
| Age >65 years | 1 | 1 |

| Classification | Original | Simplified |
|---|---|---|
| Three-level: low / intermediate / high | 0–3 / 4–10 / ≥11 | 0–1 / 2–4 / ≥5 |
| Two-level: PE-unlikely / PE-likely | 0–5 / ≥6 | 0–2 / ≥3 |

Confirmed-PE prevalence per category is the same whichever scale is used (Sec 4.2): **~10% / 30% / 65%** for low / intermediate / high, and **~12% / 30%** for PE-unlikely / PE-likely. The calculator returns both.

**Three boundaries that are easy to get wrong**

- **Age is >65, not ≥65.** Table 5 says "Age >65 years", so a 65-year-old scores nothing for that item. Several teaching sites print "≥65"; `geneva` warns at exactly 65.
- **The deep-venous item is a conjunction.** "Pain on lower-limb deep venous palpation **and** unilateral oedema" — the largest single item (4 points). Some secondary sources render it as "or". `geneva` takes the two findings as separate inputs, awards the point only when both are present, and warns when exactly one is.
- **The two granularities can disagree.** An original score of 4–5 (or a simplified 2) is *intermediate* probability but *PE-unlikely*. The guideline's D-dimer row is written against the two-level split and its "anticoagulate while work-up is in progress" row against the three-level one, so the calculator flags the window with `scales_disagree` instead of picking a winner. Both measures carry their own action, so each states what its own ladder says at that total.

The **Wells rule** is not implemented: the 2019 guideline puts it in Supplementary Data Table 1, which is not in the corpus.

## ESC/ERS Three-Strata PAH Risk (baseline)

The primary PAH risk-stratification tool of the 2022 ESC/ERS Guidelines, `tbl_ehac237-T16` — "Comprehensive risk assessment in pulmonary arterial hypertension (three-strata model)". Recommended in prose (Sec 6.2.7, no separate recommendation class assigned):

> *"For risk stratification at diagnosis, use of the three-strata model is recommended taking into account as many factors as possible (Table 16), with a strong emphasis on disease type, WHO-FC, 6MWD, BNP/NT-proBNP, and haemodynamics."*

**Method.** Each of the 10 Table 16 variables is graded 1 (low), 2 (intermediate) or 3 (high); the score is the **mean of the graded variables**. The stratum names and the mortality column are the table's own; the 1/2/3-point operationalisation and the mean-score floors are the Swedish PAH Registry (SPAHR) adaptation:

| Mean score | Stratum | Est. 1-year mortality |
|---|---|---|
| 1.0 – <1.5 | low | <5% |
| 1.5 – <2.5 | intermediate | 5–20% |
| 2.5 – 3.0 | high | >20% |

Those three mortality figures are printed as cut-offs **on the mortality rate** — Table 16's prognosis row reads "Low risk (<5%) | Intermediate risk (5–20%) | High risk (>20%)" — so `estimated_1y_mortality_pct` is banded on them: `intermediate` at 5.0, `high` at 20.1, the next value on the measure's 1 dp grid above the printed ">20%" (`tests/test_pah_risk_3strata.py::TestMeasureDeclarations`). The measure still returns no number: the columns give an observed range per stratum, not a point estimate, so `value` is null with that reason stated and the printed range stays in `audit.mortality_pct_range`. Table 16's footnotes qualify the per-variable cells, never the mortality columns, so nothing narrows what the headers band. This is the positive control for the four-strata tool, whose Sec 6.2.7 rates are overlapping ranges and cannot be banded at all.

The 2015 strata used <5% / 5–10% / >10%; registry data showed observed mortality up to 20% in intermediate and >20% in high, so the 2022 guidelines widened the bands (Sec 6.2.7).

**Treatment actions attached to these strata.** No recommendation table assigns a class
to the score itself. The node that attaches clinical actions to the three strata is the
treatment algorithm `fig_ehac237-f9`:

> *"Risk (3 strata) (Table 16) — Low or intermediate → Initial ERA + PDE5i therapy (Class I); High → Initial ERA + PDE5i and i.v./s.c. PCA (Class IIa)"*

Only the high rung is declared as an action (at mean ≥2.5, sourced to
`fig_ehac237-f9`): the "low or intermediate" row is a range, and the action ladder is
escalation-only with no range form (design §7). The rung carries **Class IIa and no
level**, because that is what the figure prints — "(Class IIa)" with no letter beside
it; a recommendation table would print both, an algorithm figure prints one.

**Baseline vs follow-up.** The three-strata model is for **at-diagnosis (baseline)** assessment because it includes echocardiographic and haemodynamic variables for which four-strata cut-offs do not exist. At follow-up on PAH-targeted therapy the guidelines recommend the simplified four-strata tool (Table 18), implemented here as [`pah_risk_4strata`](#escers-four-strata-pah-risk-follow-up-compera-20).

**Caveats to keep in mind**

- **Biomarker cut-offs changed in 2022.** Table 16 footnote d harmonised them with the four-strata model using REVEAL data: BNP <50 / 50–800 / >800 ng/L and NT-proBNP <300 / 300–1100 / >1100 ng/L. European validation studies still report the 2015 values (BNP <50 / 50–300 / >300; NT-proBNP <300 / 300–1400 / >1400, Sec 6.2.5). This calculator uses the **2022** values.
- **6MWD is graded strictly by its value.** `>440 m` low, `165–440 m` intermediate, `<165 m` high, with no grade override — the distance is the measurement. Table 16 footnote c still applies as clinical context (*"Observe that 6MWD is dependent upon age, height, and burden of comorbidities"*), but it does not change the arithmetic here.
- **"Signs of right HF" is ambiguous by design.** Table 16 lists *absent* for **both** low and intermediate risk and *present* for high. The calculator therefore requires an explicit `signs_of_right_hf_grade` and never infers it.
- **Composite rows need judgment.** The CPET, echocardiography, cMRI and haemodynamics rows each contain 2–4 sub-criteria. The guideline leaves disagreements to *"a clinician's best judgment"*; this implementation averages the available sub-criteria and rounds half-up, reports a warning when they disagree, and accepts an explicit `*_grade` override.
- **Peak VO₂ is one criterion, not two.** Table 16 writes it twice ("Peak VO₂ >15 mL/min/kg (>65% pred.)"). `peak_vo2_ml_kg_min` takes precedence; `peak_vo2_pct_predicted` is used only when the absolute value is absent, and a disagreement between the two is reported in `warnings`. They are never averaged together.
- **Cardiac index gap.** Table 16 gives CI ≥2.5 (low), 2.0–2.4 (intermediate), <2.0 (high), leaving (2.4, 2.5) unclassified. Values in that gap are graded intermediate and flagged in `warnings`.
- **Two different SVI cut-offs.** cMRI SVI (>40 / 26–40 / <26 mL/m²) and catheter SVI (>38 / 31–38 / <31 mL/m²) are separate inputs (`cmri_svi_ml_m2`, `cath_svi_ml_m2`); the catheter SVI criterion was newly added in 2022 (Sec 6.2.3).
- **Minimum variable count.** At least 3 variables must be graded, matching the reference ESC/ERS baseline calculator. The guidelines note that the SPAHR/COMPERA three-strata tool was developed with at least two variables available, and recommend using WHO-FC, 6MWD and BNP/NT-proBNP where possible — a warning is returned when any of those three is missing.
- **Intermediate-heavy by construction.** 60–70% of patients fall into the intermediate stratum (Sec 6.2.7). The `intermediate_substratum` audit field reports the SPAHR modified-mean sub-strata (`intermediate_low` 1.5–1.99, `intermediate_high` 2.0–2.49) as extra information; it does not change the `mean_stratum_grade` band.

**Verification.** Arithmetic was checked against the reference ESC/ERS baseline calculator by executing its own page JavaScript under a stub DOM: 15/16 scenarios (3–10 graded variables) produced identical means to one decimal and identical strata; the 16th (2 graded variables) is blank on the site and a validation error here — both refuse to score it.

## ESC/ERS Four-Strata PAH Risk (follow-up, COMPERA 2.0)

The follow-up tool of the 2022 ESC/ERS Guidelines, `tbl_ehac237-T18` — "Variables used to calculate the simplified four-strata risk-assessment tool". Recommended in prose (Sec 6.2.7, no separate recommendation class assigned):

> *"At follow-up, the four-strata model (T18) is recommended as a basic risk-stratification tool, but additional variables should be considered as needed, especially right heart imaging and haemodynamics."*

It exists because the three-strata model is intermediate-heavy: in COMPERA 2.0, 76.0% of patients at baseline and 63.9% at first follow-up landed in intermediate risk. Subdividing that stratum detects prognostically relevant risk change in 49.2% of patients versus 31.1% for the three-strata model (PMID 34737226), and the subdivision was externally validated in the French PH registry (PMID 34737227).

**Method.** Exactly three variables — WHO-FC, 6MWD and BNP **or** NT-proBNP — each graded 1–4; the score is the **mean of the three grades rounded to the nearest integer**. `mean_stratum_grade` is that integer (1–4), the stratum the guideline and both registries report; the unrounded mean is returned separately as `audit.mean_score`.

| Mean score | `mean_stratum_grade` | `band` | Observed 1-year mortality |
|---|---|---|---|
| <1.5 | 1 | `low` | 0–3% |
| 1.5 – <2.5 | 2 | `intermediate_low` | 2–7% |
| 2.5 – <3.5 | 3 | `intermediate_high` | 9–19% |
| ≥3.5 | 4 | `high` | >20% |

**The mortality column is not a ladder.** Sec 6.2.7 prints those four rates as
*observed ranges per stratum* — "The observed 1-year mortality rates in the four risk
strata were 0-3%, 2-7%, 9-19%, and >20%, respectively" — and 2–7 overlaps 0–3 while
7–9 belongs to neither, so no set of ascending non-overlapping floors reproduces them
(design §6.1, §6.3). `estimated_1y_mortality_pct` is therefore declared
`NotApplicable`: no value, no band, no `band_thresholds`; the printed range for the
reported stratum travels in the audit payload, and a result whose stratum is `low` or
`intermediate_low` carries `guideline_gap` naming both overlapping ranges, because the
range alone cannot tell those two strata apart
(`tests/test_pah_risk_4strata.py::TestMortalityRangeOverlap`). The contrast is with
`pah_risk_3strata`, whose Table 16 does print the rates as cut-offs and does band its
mortality measure — the difference is the shape of the source, not of the search.

**Variable table (Table 18).**

| Variable | Low (1) | Intermediate-low (2) | Intermediate-high (3) | High (4) |
|---|---|---|---|---|
| `who_functional_class` | I or II | — (no entry) | III | IV |
| `six_minute_walk_distance_m` | >440 | 320–440 | 165–319 | <165 |
| `bnp_ng_l` | <50 | 50–199 | 200–800 | >800 |
| `nt_probnp_ng_l` | <300 | 300–649 | 650–1100 | >1100 |

**Caveats to keep in mind**

- **WHO-FC III is worth 3 points, never 2.** Table 18 puts WHO-FC in the *intermediate-high* column and leaves the intermediate-low cell empty (`-`), so functional class contributes only 1, 3 or 4 points. COMPERA 2.0 explains why: only 7 patients were FC I, and FC II has repeatedly shown good long-term survival, so I and II stay grouped as one low-risk group. Treating FC III as 2 would silently push a large group of patients down a whole stratum.
- **The mean is rounded to the nearest integer, not up.** Table 18's footnote says *"rounding to the next integer"*, which reads like a ceiling, but the published bands require nearest-integer rounding. The FPHR validation states it explicitly: *"an average score of <1.5 classified a patient as low risk, a score of 1.5–2.49 was intermediate-low risk, 2.5–3.49 was intermediate-high risk and ≥3.5 was classified as high risk"*, the average being *"rounded to the nearest integer"*. A ceiling rule would contradict those bands — e.g. grades 3+2+2 = 2.33 is intermediate-low, not intermediate-high.
- **All three variables are required.** COMPERA 2.0 included only patients with *"all three variables of interest (WHO FC, 6MWD, BNP or NT-proBNP) available at baseline"*, FPHR excluded those *"missing data for WHO FC, 6MWD and/or NT-proBNP/BNP"*, and the guideline says the four-strata model *"was developed and validated in patients for whom all three variables were available"*. There is deliberately no 2-variable fallback: with n = 2 the rounding becomes ambiguous (total 5 → mean 2.5 sits exactly on a band edge). If a variable is genuinely unavailable, use `pah_risk_3strata` (≥3 of 10 variables) or `reveal2_lite`.
- **The NT-proBNP 650 ng/L cut-off is the softest number in the table.** The 6MWD and BNP cut-offs were adopted from REVEAL, but no equivalent NT-proBNP split existed, so COMPERA 2.0 derived one inside its own database — the 50 ng/L step between 300 and 1100 ng/L with the lowest log-rank p-value (p = 0.091 at 650 ng/L). A supplied NT-proBNP within 50 ng/L of that boundary (inclusive, so 600 and 700 both warn) returns a `warning`.
- **Boundary convention.** As in Table 16, where the guideline writes `>X` for the better stratum and `X–Y` for the next one, the boundary belongs to the **worse** stratum: 6MWD 440 → 2, 320 → 2, 319 → 3, 165 → 3, 164 → 4; BNP 50 → 2, 200 → 3, 800 → 3, 801 → 4; NT-proBNP 300 → 2, 650 → 3, 1100 → 3, 1101 → 4.
- **Two printed gaps are closed half-open.** Table 18 leaves 6MWD (319, 320) and NT-proBNP (649, 650) unclassified. `six_minute_walk_distance_m` is an `int`, so the 6MWD gap cannot arise; for the biomarkers the printed intermediate-low upper bound is exclusive and the intermediate-high lower bound inclusive, so 199.9 → 2, 200 → 3, 649.5 → 2, 650 → 3.
- **Baseline use is possible but not the intended framing.** COMPERA 2.0 also computed the four-strata score at diagnosis, and it performed slightly better than the three-strata model there (FPHR). The guideline still keeps the three-strata model for initial assessment, because that assessment should include echo and haemodynamic variables for which four-strata cut-offs do not exist.
- **Group 1 PAH only.** Derived in PAH; the four-strata approach has been validated separately in CpcPH (PMID 37528902), which is outside this calculator's stated scope.

**Treatment actions attached to these strata.** Again no class for the score itself;
the two nodes that attach actions to the four strata are `fig_ehac237-f9` and
`tbl_ehac237-T20` ("Criteria for lung transplantation and listing in patients with
pulmonary arterial hypertension"):

> *"Risk (4 strata) (Table 18) — Low → Continue initial therapy (Class I); Intermediate-low → Add PRA (Class IIa) OR Switch from PDE5i to sGCs (Class IIb); Intermediate-high or high → Add i.v. or s.c. PCA and/or evaluate for lung transplantation (Class IIa)"*

> *"Referral … ESC/ERS intermediate–high or high risk or REVEAL risk score >7 on appropriate PAH medication"* / *"Listing … ESC/ERS high risk or REVEAL risk score >10 on appropriate PAH medication"*

Declared actions: at mean ≥3 (intermediate-high) the prostanoid / transplant-evaluation
action from `fig_ehac237-f9`, carrying **Class IIa and no level** (the figure prints
one); at mean ≥4 (high) the transplant-listing action from `tbl_ehac237-T20`, carrying
**no grade at all**, because that row of the referral/listing table is printed without a
class or level. The Low and Intermediate-low rows are ceilings or ranges and have no
`at_least` form (design §7): "continue initial therapy" is what a ceiling says, and the
intermediate-low pair (add a prostacyclin receptor agonist, IIa; switch PDE5i to an sGC
stimulator, IIb) is keyed to a single stratum that an escalation-only ladder cannot
stop at.

**Which PAH tool when.**

| Tool | Setting | Variables | Arithmetic |
|---|---|---|---|
| `pah_risk_3strata` | Baseline (at diagnosis) | up to 10 (Table 16), ≥3 required | mean of 1–3 grades, bands 1.0–<1.5 / 1.5–<2.5 / 2.5–3.0 |
| `pah_risk_4strata` | Follow-up on PAH-targeted therapy | exactly 3 (Table 18) | mean of 1–4 grades, rounded to nearest integer 1–4 |
| `reveal2` | Either; US registry-derived | 14 (clinical, echo, haemodynamic) | point-additive → 3 strata |
| `reveal2_lite` | Either, non-invasive | 3 (WHO-FC, 6MWD, BNP/NT-proBNP) | point-additive → 3 strata |

`pah_risk_4strata` and `reveal2_lite` take the same three variables but are different tools — one averages grades and rounds, the other adds weighted points — so their outputs are not interchangeable.

**Verification.** No public four-strata web calculator exists (pahriskcalculatoreu.com implements only the baseline three-strata tool; its four-strata paths return 404), so there was no parity run to perform. Verification is instead: (a) the reachable-score table — with three mandatory variables, `total ∈ [3, 12]` and only ten means are reachable, each asserted against Table 18's own arithmetic; (b) an exhaustive test that nearest-integer rounding and the published mean bands agree for all 4³ = 64 grade combinations; (c) hand-computed cases in `tests/test_pah_risk_4strata.py` that a reviewer can re-check against Table 18 by eye.

## REVEAL 2.0 / REVEAL Lite 2

Referenced in 2022 ESC/ERS PAH guidelines (Sec 6.2.7, node `chk_054_02_9a23d970`) alongside the primary ESC/ERS three-strata risk model:

> *"Other risk-stratification tools have been developed from the US REVEAL, including the REVEAL 2.0 risk score calculator, and an abridged version (REVEAL Lite 2)."*

No formal recommendation class assigned. That chunk is both the definition and the recommendation node for both calculators; **no node in the corpus prints either point ladder**, so `guideline.bands` is null for both and the strata rest on the REVEAL publications — which `reveal2` now declares: `primary_publication` is Benza RL, et al., *Chest* 2019;156(2):323-337 (PMID 30772387). That also settles how the guideline's "REVEAL risk score >7 / >10" transplant thresholds are read: as **points**, the module's stated reading, since a 7% probability would sit inside the low band's own mortality range. Because a banded measure tells the caller the categories are published, each result also carries a standing `guideline_gap` saying they are not: the strata and the 12-month mortality rates quoted for them (`<2.6% / 6.2–7.0% / >10.7%`) come from the calculator's own prose, and the range of the total is an open source check — the items `reveal2` implements yield −6 to 17, and whether a negative total is inside the published REVEAL range is unverified, so it is reported unclamped and banded `low` rather than rejected (`tests/test_reveal2.py::TestStandingGuidelineGap`). `reveal2_lite` carries the same disclosure for the other half of the question: its six items plus the tool's `+6` offset put the total at 1 to 14, and whether the published tool starts where that offset puts it is what stays unverified.

The one REVEAL threshold the corpus does print is a transplant cut-off, in `tbl_ehac237-T20`:

> *"Referral … ESC/ERS intermediate–high or high risk or REVEAL risk score >7 on appropriate PAH medication"*
> *"Listing … ESC/ERS high risk or REVEAL risk score >10 on appropriate PAH medication, usually including i.v. or s.c. prostacyclin analogues"*

Those are declared as actions on `reveal2` (points ≥8 and ≥11, the strict `>7` and `>10` on the integer grid, sourced to `tbl_ehac237-T20`, which prints no class or level on those rows, so the actions carry none) and **not** on `reveal2_lite`: T20 states them on the REVEAL 2.0 point scale, and Lite 2's six-item scale is a different set of numbers — the reason `tests/test_band_action_consistency.py` requires that sentence in the module. Note that neither action floor is a rung of the 7 / 9 ladder they sit on: both are transplant criteria keyed to the guideline's `>7` and `>10`, which is the one mismatch that file carries as an excused exception rather than correcting. `chk_054_05_bd5610e8` records Lite 2's own limitation — accurate with one key variable missing, "no longer accurate when two of these variables are missing".

## SMART

Referenced in 2021 ESC CVD Prevention guidelines (Sec 3.2.3, node `chk_019_22_ff92f56e`):

> *"Risk stratification tools for secondary prevention include the SMART (Secondary Manifestations of Arterial Disease) risk score (available in the ESC CVD Risk app) for estimating 10-year residual CVD risk in patients with stable ASCVD, defined as CAD, PAD, or cerebrovascular disease …"*

No formal recommendation class assigned to the original SMART score. The section id this file and the module used to cite, `sec_019_323_cardiovascular_disease_risk_classification`, does not mention SMART anywhere in its text; the chunk above is the node that does, and it is now the definition and recommendation node.

### SMART2

Formally recommended in the 2026 ESC/ERA Guidelines for the management of cardiovascular disease and chronic kidney disease (Table ILT7, **Class I, Level B**):

> *"When an accurate estimation of an individual's absolute risk is required, the use of the SMART2 risk score is recommended in patients who have CKD and pre-existing atherosclerotic vascular disease to estimate the risk of recurrent vascular events."*

### SMART2-HF

Named in two 2026 guidelines, with **no recommendation class assigned**.

2026 ESC HF guidelines (Sec 4.1.2 *Risk scores for individuals without heart failure*, `ehag100`):

> *"To assist in more individualized HF risk estimation, the use of risk scores may be considered… The ESC SMART2-HF risk score was derived to estimate 10-year risk of HF in people with pre-existing ASCVD."*

2026 ESC/ERA CKD guidelines (Sec 4.2.1, **Table 4** `tbl_ehag098-T4`), which lists it among the scores that incorporate eGFR for patients *with pre-existing ASCVD and without HF*, age ≥40, any diabetes status. Table 4's footnote governs how its output may be used:

> *"Scores not for use in patients with kidney failure. Risk of ASCVD and HF from separate equations should not be summed as combined estimates could be inflated."*

Primary source: Reitsma TH et al. Prediction of incident heart failure in established atherosclerotic cardiovascular disease: the SMART2-HF model. *Eur Heart J* 2026;47(34):4743–4757 — PMID 41810961, PMC13549727. Derived in 7 698 UCC-SMART patients, externally validated in 240 741 patients across six cohorts (CPRD, HUNT3, SWEDEHEART, ASCVD-Particles, Estonian Biobank, REACH); pooled C-statistic 0.696 (95% CI 0.674–0.717).

**Method.** Two cause-specific Cox models with **age as the time scale** — one for incident HF (HF hospitalisation or HF death), one for competing non-HF death — each with a full set of sex-interaction terms, combined in a **1-year age lifetable**. The reported number is therefore a competing-risk cumulative incidence, not a single-hazard 1−exp(−H·e^LP). Interval baseline survivals come from Supplementary Table S7 (ages 40–89), the linear predictors from Table S8, and the sex-specific expected-observed regional recalibration factors from Table S10. `score` is the incident-HF risk for the requested horizon (`years`, 1–10, default 10); the result also returns `lifetime_risk_pct` (to age 90), `competing_non_hf_death_pct` (same horizon as `score`) and `hf_free_life_expectancy_years` (age at which predicted HF-free survival falls below 50%).

**SMART2 vs SMART2-HF** — same population, same 12 shared input fields, different endpoint:

| | `smart2` | `smart2_hf` |
|---|---|---|
| Predicts | recurrent atherothrombotic events (MI, stroke, CV death) | **incident heart failure** (HF hospitalisation or HF death) |
| Models | one cause-specific hazard | two (incident HF + competing non-HF death) |
| Aspirin term | yes | **no** — treatment variables were deliberately excluded |
| Extra predictors | — | atrial fibrillation (HR 2.37, the strongest HF-specific weight) and BMI |
| Sex effects | main effect for male only | centering factors **plus** interactions on every predictor |
| Competing risk | not modelled | modelled explicitly via the lifetable |
| Regional recalibration | 9 world regions | 3 European regions (+ very-high, which reuses the high-risk factors) |
| Outputs | 1–10-year risk | 1/5/10-year, lifetime, and HF-free life expectancy |

**Caveats to keep in mind**

- **No risk categories exist.** Neither the paper nor either guideline defines cut-offs, so both HF risk measures are declared `NoBandsPublished` and the base emits the standing `no_published_risk_categories` warning naming them. The paper's decision curve analysis only shows net benefit of individualised treatment at decision thresholds of **15–30%**. Third-party pages that publish <5 / 5–10 / 10–20 / >20% tiers are not quoting the publication.
- **Do not sum it with `smart2`.** Explicitly warned against in the 2026 CKD Table 4 footnote; the calculator returns that warning on every result.
- **Established ASCVD is a precondition.** The calculator rejects an input with none of `cad`/`cevd`/`pad`/`aaa`. Patients with prior HF (Stage C/D) are outside the model entirely and cannot be excluded from the inputs — they should be assessed with the established-HF scores instead.
- **Age ceiling of 90.** Table S7 ends at the age-89 interval, so `age + years ≤ 90` is enforced: a 10-year horizon requires age ≤ 80, matching the paper ("only patients aged 80 years or younger have a 10-year predicted risk"). Above age 80 a warning notes that external validation of 10-year risk covered ≤80.
- **CRP is optional and defaults to 2.0 mg/L.** That is the model's own centring value, so the term contributes nothing; the derivation-cohort medians were 2.1 mg/L (women) and 1.8 mg/L (men). The paper published no missing-biomarker rule for clinical use, so this is an inference — and unlike `smart2`, which requires hsCRP. When the default is used the `defaulted` ledger row states the centring value and that the CRP term contributes zero to the linear predictor (ADR-0006).
- **eGFR ≥ 15 is enforced** (kidney failure excluded, per the CKD footnote); `smart2` allows eGFR down to 10 and that is deliberately not copied here.
- **European regions only.** Recalibration outside Europe was not supported: validation outside Europe used REACH, with 2–3 years' follow-up and no continuous HF recording. `smart2`'s nine-region map does not transfer. The very-high-risk region reuses the high-risk factors, as the paper states.
- **The women's moderate- and high-risk incident-HF factors are not monotonic** (0.457197 vs 0.531005), so a moderate-risk region yields a slightly higher predicted risk than a high-risk one for women. That is in the publication, not a transcription error — the high-risk region was recalibrated on ASCVD-Particles (n = 1456).
- **Extreme inputs saturate.** Where an interval's event-free survival is exhausted, longer horizons return the same value and a warning is issued.

**Verification.** The supplementary material publishes a 30-row individual lifetable *with* the patient profile that generated it (a 60-year-old woman from the low-risk region with CAD and atrial fibrillation, BMI 30, SBP 150, CRP 5, eGFR 70, non-HDL 2.0, 2 years since diagnosis). `tests/test_smart2_hf.py::TestPublishedLifetable` reproduces every row — interval survivals, event-free survivals, cumulative survival, interval incidences and cumulative risks — to within 2 × 10⁻⁵ percentage points, along with the quoted 10-year risk of 17.001%, lifetime risks of 69.5924% (HF) and 29.7431% (non-HF death), and cumulative event-free survival at age 90 of 0.664501%. The official reference app (tessa-r.shinyapps.io/smart2-hfapp) computes in R on the server and self-describes as "a place holder… not intended for clinical use", so no automated parity run against it was possible.

## LIFE-HF

Named in the 2026 ESC HF guidelines with **no recommendation class assigned**. It is the HFrEF twin of `life_preserved`: same lifetable machinery, a different model, and the only calculator in this repo that **requires a region**.

2026 ESC HF guidelines (Sec 4.3 *Risk prediction in patients with established heart failure*, `ehag100`):

> *"Several risk scores have been developed to predict HFH and mortality among ambulatory patients with established HF, including e.g. the MAGGIC risk score, the Seattle Heart Failure Model, and the more recent ESC initiated LIFE-HF (HFrEF) and LIFE-Preserved (HFpEF). It should be noted that LIFE-HF included patients with LVEF ≤40% and LIFE-Preserved patients with LVEF ≥50%. The ESC scores therefore need to be validated for HFrEF patients in the upper range of LVEF (>40%–49%) and, ideally, in external samples across the entire LVEF spectrum before widespread implementation … these risk scores may be helpful in identifying high-risk patients that may benefit from closer follow-up and to facilitate discussions around patient goals of care."*

Primary source: Burger PM, Savarese G, Tromp J, Adamson C, Jhund PS, Benson L, … Mosterd A; ESC Cardiovascular Risk Collaboration. Personalized lifetime prediction of survival and treatment benefit in patients with heart failure with reduced ejection fraction: The LIFE-HF model. *Eur J Heart Fail* 2023;25(11):1962–1975 — PMID 37691140, doi 10.1002/ejhf.3028. Derived in PARADIGM-HF + ATMOSPHERE (n = 15 415, LVEF ≤40%/≤35%); externally validated in SwedeHF, ASIAN-HF and DAPA-HF (n = 51 286), c-statistics 0.65–0.74. Independently re-validated in GUIDE-IT (Turgeon et al., *ESC Heart Fail* 2026;13:xvag007 — PMID 41711716).

**Method.** Three cause-specific Cox functions with **age as the time scale** — CV death, CV death **or** first HFH, and non-CV mortality — combined in **two 3-month age lifetables** that run from the patient's age to **95**: one for overall survival, one for HF hospitalization-free survival. Age is not a linear-predictor term; it enters only through the baseline survival tables (S12a/S12b/S12c, 220 intervals each, start ages 40.00–94.75). Unlike `life_preserved` there is one coefficient set with a `male` term, not two sex-specific models, and no term is interval-varying, so `exp(LP)` is hoisted out of the interval loop exactly as in `smart2_hf`.

`score` is the risk of **HF hospitalization or death from any cause** at the requested horizon (`years`, 1–10, default 2) — the quantity Figure S13 plots. The result also returns `risk_1y_pct` / `risk_5y_pct` / `risk_10y_pct` (null past age 95), `lifetime_risk_pct`, `survival_pct`, the split of `score` into `cv_death_or_hfh_incidence_pct` + `competing_non_cv_death_pct`, the whole second lifetable (`death_risk_*_pct`, `death_lifetime_risk_pct`, `overall_survival_pct`), the two median event-free ages, and a proposed-regimen comparison (`proposed_*`, `absolute_risk_reduction_pct`, `gained_event_free_years`).

**The reported risk is 1 − ∏p, not the cause-specific cumulative incidence.** Table S6's "Cumulative risk" column reconciles exactly with its "Cumulative survival probability" column, and Figure S13's y-axis is labelled "Risk of HF hospitalization or all-cause mortality". For the paper's exemplar patient B at 2 years the two definitions give **36.5% (published)** and 32.4% (incidence). `score` uses the published definition; the incidence split is exposed separately and adds up to it.

**"Life expectancy" here is a median, not a mean.** The published "HF hospitalization-free life expectancy: 75.0 years" for patient B is the interpolated age at which event-free survival crosses 50% (75.03); integrating the curve gives 75.99. The fields are named `*_median_*_age_years` to keep that unambiguous.

**LIFE-HF vs its siblings** — four ESC HF-family models, none a variant of another:

| | `score2_hf` | `smart2_hf` | `life_preserved` | **`life_hf`** |
|---|---|---|---|---|
| Population | no CVD, no HF | ASCVD, no HF | established **HFpEF** (LVEF ≥50%) | established **HFrEF** (LVEF ≤40%) |
| Predicts | incident HF | incident HF | recurrent HFH or CV death | **recurrent HFH or CV death, and all-cause death** |
| Interval | none (closed form) | 1 year, 40–89 | 3 months, 40–89.75 | **3 months, 40–94.75 (to age 95)** |
| Sex handling | two coefficient sets | main + male interactions | two separate models | **one model, `male` term** |
| Interval-varying terms | — | — | diabetes×age, first-year HFH | **none** |
| Region | 4 European regions | 3 (+ very high) | none published | **required, 5 world regions** |
| Lifetables | — | two | one | **two** (overall + HFH-free survival) |
| Treatment effect | — | excluded by design | first-class (Table S5) | **first-class (Table S7), plus a background-therapy assumption** |

**Caveats to keep in mind**

- **Region is required, not a refinement.** The published algorithms are already region-recalibrated: `ln(E/O)` is **subtracted** from each cardiovascular linear predictor (Table S13 — North America 1.03 / Latin America 0.96 / Western Europe 1.12 / Central-Eastern Europe 0.98 / Asia-Pacific 0.93 for the composite; 1.42 / 0.80 / 1.42 / 0.92 / 0.85 for CV death). Omitting it is a different model.
- **Real-world recalibration is on by default.** Table S14 labels the SwedeHF terms "add when making real-world (i.e. outside-of-trial) estimates in clinical practice"; `trial_context: true` removes them. For patient B that moves 1-year all-cause death risk 9.7% → 10.9% while the composite barely shifts (20.2% → 20.0%, its own factor being ln 1.01).
- **The model's baseline assumes the patient is already on an ACEi/ARB and a beta-blocker** (derivation control arms received enalapril; 92.4% on a beta-blocker). `raas_therapy` is a three-state field (`none` / `acei_or_arb` / `arni`) rather than a set, precisely so the missing-ACEi penalty and an ARNI HR cannot both be applied. A patient on neither is at much higher risk: patient B's 1-year composite risk goes 20.2% → 31.4%.
- **ARNI has two published HRs and only one is selectable.** For a patient already on an ACEi the switch factor is 0.80 (PARADIGM-HF vs enalapril). The putative-placebo 0.67/0.59 are deliberately not offered: "ARNI instead of nothing" is 0.59/0.74 = 0.80 for the composite and 0.67/0.84 = 0.80 for CV death — the same factor, reached without double-counting the ACEi effect. Choosing the wrong one turns exemplar A's published 5-year residual risk of 15.1% into 35.4%.
- **Hazard ratios never touch the non-CV mortality function** ("It is assumed that therapies have no effect on non-CV mortality"), and never for a therapy the patient already takes.
- **The composite hazard is non-monotone in LVEF.** In the composite function the LVEF term is `+0.02157247310·(LVEF−30) − 0.0006450784105·(LVEF²−900)`, so above ~17% the hazard *falls* as ejection fraction rises — the published model's shape over a ≤40% cohort. A warning is returned above 35%.
- **`lvef ≤ 40` is enforced.** Above 40 the calculator refuses and points at `life_preserved`; the guideline itself flags 40–49% as unvalidated for both ESC HF scores.
- **North America carries a standing warning.** The paper's own CV-death ratio there rests on too few events (it advises Western Europe's, which is the same 1.42), and the independent GUIDE-IT validation found the core model **underpredicts** 1-year risk in a contemporary North American cohort (observed/expected 1.28 for death, 1.40 for the composite; the composite's IPA was −0.200, worse than the null model). Note that GUIDE-IT reports observed ÷ expected while Table S18 reports expected ÷ observed — the same-looking numbers mean opposite things.
- **No risk categories exist**, so every risk measure is declared `NoBandsPublished` and the base emits the standing `no_published_risk_categories` warning naming each of them.
- **The third-party R code is not a reference implementation.** `resplab/papercode` `LIFE-HF/Rcode_lifehf_val_guideit.R` carries the core model's parameters correctly (its three 220-value arrays match S12a/S12b/S12c bit-for-bit) but **adds** the regional term in its composite function instead of subtracting it, uses a **multiplicative** lifetable in its mortality function instead of the published additive one, and keys regions by undocumented integers. See `docs/plans/life-hf-risk.md` §0.2.

**Verification.** Three published anchors, all reproduced. (a) The Supplementary Table S6 worked lifetable — published *with* the profile that generated it (exemplar patient B: 72-year-old man, NYHA III, prior HFH, non-diabetic, no extracardiac vascular disease, LVEF 30%, SBP 120, NT-proBNP 3500, eGFR 60, Western Europe, on an ACE inhibitor and a beta-blocker) — reproduces all 26 printed rows: interval CV-death and non-CV-death risks to ≤0.006 pp, interval survival probabilities to 6 × 10⁻⁴, cumulative all-cause mortality to ≤0.06 pp. (b) All three Figure S13 exemplars reproduce their current and on-quadruple-therapy 2-/5-year risks, ARRs and median event-free ages: A 12.9/29.2 → 6.3/15.1 and 64.9 → 74.2 years; B 36.5/68.8 → 19.0/42.0 and 75.0 → 78.3; C 76.8/97.8 → 47.7/82.0 and 81.0 → 82.1. (c) The 660 baseline survival values are checked against a fixture parsed mechanically from the supplementary `.docx`, themselves cross-checked bit-for-bit against the independent R transcription. See `tests/test_life_hf.py` (84 tests).

## LIFE-Preserved

Named in two 2026 guidelines, with **no recommendation class assigned**. It is the first calculator in this repo for **established** heart failure rather than for predicting who will develop it.

2026 ESC HF guidelines (Sec 4.3 *Risk prediction in patients with established heart failure*, `ehag100`):

> *"Several risk scores have been developed to predict HFH and mortality among ambulatory patients with established HF, including e.g. the MAGGIC risk score, the Seattle Heart Failure Model, and the more recent ESC initiated LIFE-HF (HFrEF) and LIFE-Preserved (HFpEF). It should be noted that LIFE-HF included patients with LVEF ≤40% and LIFE-Preserved patients with LVEF ≥50%. ... Although pharmacological treatments are indicated in patients with established HF regardless of estimated risks (as outlined in Section 6), these risk scores may be helpful in identifying high-risk patients that may benefit from closer follow-up and to facilitate discussions around patient goals of care."*

2026 ESC/ERA CKD guidelines (Sec 4.2.1, **Table 4** `tbl_ehag098-T4`) list LIFE-Preserved among the scores that incorporate eGFR — the only one in the row group *"With pre-existing HFpEF"*, age ≥40, any diabetes status, outcome "Any-year or lifetime risk of HF hospitalization or CV death". Table 4's footnote governs how its output may be used:

> *"Scores not for use in patients with kidney failure. Risk of ASCVD and HF from separate equations should not be summed as combined estimates could be inflated."*

Primary source: Reitsma TH, Savarese G, Kuźma Ł, Deo SV, Pennells L, Hageman SHJ, … Dorresteijn JAN; CVD-COVID-UK/COVID-IMPACT Consortium & the ESC Cardiovascular Risk Collaboration. Risk prediction in patients with heart failure with preserved ejection fraction: the LIFE-Preserved model. *Eur Heart J* 2026;47(34):4773–4788 — PMID 41810940, PMC13549728. Derived in 20 332 SwedeHF patients aged 40–90 with LVEF ≥50% (10 481 women / 9 851 men; median age 80 / 77; 9 341 first HF hospitalizations or CV deaths); externally validated in 28 062 patients across EMPEROR-Preserved, TOPCAT-Americas, the NHS England SDE, Veterans Affairs and HF-Particles. Pooled C-statistic 0.714 (95% CI 0.652–0.775) in trials and 0.658 (0.599–0.717) in registries; internal C-statistic 0.732.

**Method.** Two **cause- and sex-specific** Cox models — one for first HF hospitalization or CV death, one for the competing outcome non-CV death — with **age as the time scale**, combined in a **3-month age lifetable** from the patient's age to 90. Sex selects one of two complete coefficient sets; there is no `male` term and no sex interaction, unlike `smart2_hf`. Interval baseline survivals come from Supplementary Tables S7a/S7b (200 intervals per outcome per sex, start ages 40.00–89.75), the linear predictors from Table S8, and the treatment HRs from Table S5. `score` is the risk for the requested horizon (`years`, 1–10, default 2); the result also returns `risk_10y_pct` (null above age 80), `lifetime_risk_pct` (to age 90), `competing_non_cv_death_pct` (same horizon as `score`), `hf_hosp_free_life_expectancy_years` and `treatment_hazard_ratio`.

**Two terms are interval-varying**, which is what separates this lifetable from `smart2_hf`'s: the diabetes age interaction is evaluated at the age *of the interval being simulated* (`- 0.01744246329 * age_vector` women / `- 0.0211031719` men), and the first-year adjustment after an HF hospitalization in the previous 6 months is added to both linear predictors for the **first four intervals only**. So `exp(LP)` must be recomputed every quarter-year; hoisting it out of the loop — correct in `smart2_hf` — would mispredict every diabetic and every recently hospitalized patient.

**LIFE-Preserved vs the incident-HF models** — all three are 2026 ESC HF-family lifetables, none is a variant of another:

| | `score2_hf` | `smart2_hf` | `life_preserved` |
|---|---|---|---|
| Population | no CVD, no HF | ASCVD, no HF | **established HFpEF (LVEF ≥50%)** |
| Predicts | incident HF | incident HF | **recurrent** HF hospitalization or CV death |
| Competing outcome | non-HF death (inside the Fine–Gray model) | non-HF death | **non-CV death** |
| Interval | none (closed form) | 1 year, ages 40–89 | **3 months, ages 40–89.75** |
| Sex handling | two coefficient sets | main effects + male interactions | **two separate models** |
| Age interaction | every predictor | every predictor | **diabetes only, interval-varying** |
| Time-varying term | — | — | **first-year adjustment after recent HFH** |
| Regional recalibration | 4 European regions | 3 (+ very high) | **none published** |
| Treatment effect | — | excluded by design | **first-class (`therapies`, Table S5)** |

**Caveats to keep in mind**

- **No risk categories exist.** Neither the paper nor either guideline defines cut-offs, so every risk measure is declared `NoBandsPublished` and the base emits the standing `no_published_risk_categories` warning naming them. The guideline only says such scores "may be helpful in identifying high-risk patients that may benefit from closer follow-up".
- **HFpEF only, and it is enforced.** `lvef` is a required eligibility field: below 50% the calculator refuses, as does `previously_reduced_lvef: true` (patients with earlier documented LVEF <50% were excluded from derivation). The HFrEF companion is implemented as `life_hf`.
- **No regional recalibration is applied, and none is published.** Unlike SCORE2-HF and SMART2-HF, LIFE-Preserved has no region-specific factors for clinical use. Supplementary Table S11's expected–observed ratios are per-validation-cohort and per-horizon diagnostics (EMPEROR-Preserved 1.55 women / 1.31 men at 2 years; NHS SDE 1.24 / 1.28 at 2 years; TOPCAT 1.03 / 0.95 at 4 years; HF-Particles 1.05 / 1.34 at 8 years; VA 1.03 / 1.97 at 10 years) and the Supplementary Methods describe recalibration as an analyst procedure, not a user option. Every result carries a standing warning that these are Swedish HF Registry baseline hazards.
- **Haemoglobin is in mmol/L**, centred at 8 — not g/dL, unlike `khorana` and `precise_dapt`. 12 g/dL = 7.4 mmol/L. A value above 10 mmol/L triggers a unit-suspicion warning.
- **`hf_hospitalization` is one three-state field**, not two booleans: `recent` (≤6 months) also counts as `prior`, and Table 2's footnote b is explicit that the first-year effect is "on top of the effect of prior heart failure hospitalization at any time". For the Figure 3 woman, adding the first-year term on top raises her 2-year risk from 24.2% to 34.5%.
- **The diabetes hazard ratio is not a constant.** It is 2.16 (women) / 2.13 (men) at age 50, 1.53 / 1.39 at age 70, and crosses 1 around age 94 / 86 — which is why Table 2 quotes it "for age 70 years".
- **The smoothed baseline survivals look odd and are not wrong.** S7a rises from age 40 to a maximum near age 81 before falling (LOESS on a cohort with median age 80); S7b is strictly decreasing (exponential fit). `TestBaselineSurvivalTables` pins both shapes so a future "correction" fails.
- **The polynomial terms turn over outside the observed range.** The paper truncated continuous predictors at the 1st/99th percentiles, which it does not publish, so the input bounds here are permissive rather than truncating. Consequence: the heart-rate hazard peaks at about 107 b.p.m. in women and 87 in men, and above that a higher heart rate estimates *less* risk. That is the published model's shape, not an implementation artefact.
- **Do not sum it with `score2_hf`, `smart2_hf`, `smart2` or a SCORE2 estimate** — the 2026 CKD Table 4 footnote; the calculator returns that warning on every result.
- **eGFR ≥15 is enforced** (kidney failure excluded per the same footnote), with a caution warning below 30.
- **Age ceiling 90**, enforced as `age + years ≤ 90`. An 89-year-old has a 1-year risk only, and life expectancy is then reported as the censored 90.0.
- **`therapies` gives on-treatment risk, not benefit.** Applying a Table S5 HR shifts the primary linear predictor only (non-CV death is assumed unaffected). To report an absolute risk reduction, call twice — with and without `therapies` — and subtract; the result says so in a warning. The HRs are illustrative, and semaglutide/tirzepatide carry a warning when BMI ≤27 because their HFpEF trials enrolled patients above that.

**Verification.** Three independent published anchors, all reproduced. (1) The Supplementary Methods worked lifetable — a 75-year-old woman with atrial fibrillation, BMI 30, Hb 7.8 mmol/L, eGFR 55, heart rate 75, NT-proBNP 2120, prior HF hospitalization but none in the past 6 months, NYHA II — is reproduced row by row for all 17 printed intervals (interval survivals, event-free survival, cumulative event-free survival, competing-risk-adjusted interval risks and cumulative risks) at `abs=0.01` pp, along with its 2-year risk of 18.19%, lifetime risks of 66.20% / 22.09%, cumulative event-free survival at 90 of 11.71% and HF hospitalization-free life expectancy of 80.4 years. The tolerance is 0.01 rather than 0.005 because the publication's own printed rows are internally inconsistent at that level (at age 75 it prints 97.44 + 99.44 − 100 = 96.88 as 96.89). (2) Both Figure 3 example patients reproduce their published 2-year, 10-year and lifetime risks untreated and on an SGLT2 inhibitor (HR 0.81), the three absolute risk reductions (4.1 / 6.8 / 6.1 points for the woman, 2.2 / 6.2 / 7.1 for the man) and the quoted +0.6 / +1.7 event-free years gained. (3) Every Table 2 hazard ratio is recovered from the coefficients to printed precision. Separately, the 800 baseline-survival numbers were parsed mechanically from the supplementary `.docx` and cross-checked against an independent third-party transcription (`MediPrisma/mediprisma-app`, commit `ccfcf50`): all 200 intervals × 2 sexes × 2 outcomes match bit-for-bit. The official interactive calculator (tessa-r.shinyapps.io/shiny) computes in R on the server and returns an empty shell to a scripted client, so no automated parity run against it was possible.

## Duke Treadmill Score

Formal recommendation in the 2024 ESC Guidelines for the management of chronic coronary syndromes (`tbl_ehae177-ILT14`, **Class I, Level B**):

> *"The use of one or more of the following test results is recommended to identify individuals at high risk of adverse events: … exercise ECG: Duke Treadmill Score < −10 …"*

**Only the −10 boundary is printed.** No node in `ehae177` states the `>5` cut-off that
separates moderate from low risk; the guideline writes "a low-risk Duke Treadmill Score"
without a number. That floor comes from the score's own literature, and
`guideline.bands` says so on the same line it cites the guideline for: the node prints
only the −10 high-risk floor, "the +5 moderate/low split is the Hayes convention, not
ESC text" — see note ⁴ at the top of this file. No node gives the Duke formula either,
so `guideline.definition` is null, while
`tests/test_duke_treadmill.py::TestPublishedBandLadder` pins both floors against the
published formula's three categories.

**One action is declared.** `chk_021_03_6bfde87d`:

> *"Individuals exercising >10 metabolic equivalents with a negative exercise ECG and a low-risk Duke Treadmill Score have a good prognosis with limited need for downstream testing and revascularization."*

Because Duke is inverted, ascending value means descending severity, so this
floor-band guidance is an ordinary `at_least=5.0` rung. That section chunk prints no
class and no level, so the action carries neither; inventing one would upgrade the
guideline's own claim. The high-risk side is not declarable: "Duke Treadmill Score
< −10" is a ceiling (design §7).

The 2019 ESC CCS guidelines (superseded) defined high event risk in their Table 6 as:

> *"Cardiovascular mortality >3% per year according to Duke Treadmill Score."*

That is no longer an orphan quotation: `ehz425`'s Table 6 (`tbl_ehz425-T6`) is declared
in `guideline.bands`, as the outcome definition behind the −10 floor and labelled as
2019 text, since the declared 2024 episode never states the rate. The result still rests
on `ehae177`, so `guideline.edition` prints 2024 on every call and the 2019 rate travels
as cited history, not as current ESC text.

## LMNA / PLN Risk Scores

Listed in 2023 ESC cardiomyopathy guidelines (`tbl_ehad194-T21`, "High-risk genotypes and associated predictors of sudden cardiac death") as SCD predictors for high-risk genotypes — the LMNA row reads *"Estimated 5-year risk of life-threatening arrhythmia using LMNA risk score (https://lmna-risk-vta.fr)"* and the PLN row the equivalent for the PLN risk score, both without a threshold. The Class IIa, Level C row belongs to `tbl_ehad194-ILT26`, not to T21:

> *"An ICD should be considered in patients with NDLVC with a genotype associated with high SCD risk and LVEF >35% in the presence of additional risk factors (see Table 21)."*

**No `ehad194` node keys a class-graded action to a threshold of this calculator's
output**, so both calculators ship `actions: null`. The episode is not numeric-empty:
`fig_ehad194-f16` routes an HCM patient at ≥4 to <6% to "ICD (Class IIb)" and at ≥6% to
"ICD (Class IIa)", and `chk_068_05_0e064e24` restates a 10%-at-5-years rule inside
`ehad194` — those are HCM Risk-SCD's thresholds and a generic cardiomyopathy rule, not a
rung on this score. The one recommendation-grade statement keyed to a laminopathy
calculator's own output belongs to another episode: `ehac262` `chk_049_06_73aaf57c`
("In patients with a 5-year estimated risk ≥10% and a manifest cardiac phenotype …, a
primary prevention ICD implantation should be considered"), cited cross-episode and not
adopted as a band. `chk_074_02_2ac60757` says such scores "should be used
to guide primary prevention ICD implantation", and `fig_ehad194-f17` routes to "Gene
specific risk assessment (see Table 21) → High risk → ICD (Class IIa/IIb)" — genotype,
LVEF and additional risk factors, never a number. All four of those nodes, plus
`fig_ehad194-f16`, are declared on `guideline.recommendation`, which is where the
declaration states what the guideline weighs and which guideline it belongs to: `ehad194`
Sec 7.2.5 reports that the 2022 VA/SCD
guideline "suggested a higher threshold of 10% risk at 5 years to guide primary
prevention ICD implantation in patients with DCM and LMNA variants", and that "a recent
study validating the LMNA-risk VTA calculator overestimated arrhythmic risk when using
≥7% predicted 5-year risk as threshold (specificity 26%, C-statistic 0.85), despite a
high sensitivity" — the 10% rule restated inside the episode, for DCM with LMNA variants,
and the classed version of it is the cross-episode `chk_049_06_73aaf57c` named above.
Keyed to LMNA, with no PLN equivalent anywhere in the corpus.

**Neither calculator publishes risk categories.** `vta_risk_5y` and
`arrhythmic_event_risk_5y` are declared `NoBandsPublished`: the `<5 / 5–15 / >15` ladder
they used to carry, with its 5.0 and 15.01 floors, is deleted, because no node in any of
the 42 episodes prints those floors and they are not the numbers ESC discusses beside
this score. `primary_publication` still carries Wahbi 2019 (LMNA) and Verstraelen 2021
(PLN), and those papers' categories are not adopted as bands: the measures report the
number only, with the base's standing `no_published_risk_categories` warning naming each
key, and each result adds a standing `guideline_gap` naming the 10% and the ≥7% cut-offs
and the overestimation finding, so a caller cannot reach for one of them and read a
category off it (`tests/test_lmna_risk_vta.py::TestNoPublishedCategories` and
`TestThresholdGapDisclosure`, and the same pair in `tests/test_pln_risk.py`).

**PLN is not recommended more strongly than LMNA or HCM.** The pre-migration PLN
docstring claimed "ICD should be considered with stronger recommendation" for its high
rung. The corpus does not support it: `chk_074_02_2ac60757` puts both genes in one
sentence, both are rows of the same `tbl_ehad194-T21` under the same
`tbl_ehad194-ILT26` Class IIa, Level C row, and T21 gives LMNA a **higher** annual SCD
rate (5–10%) than PLN (3–5%). The claim was deleted, not softened.

## HCM Risk SCD

Referenced in 2023 ESC cardiomyopathy guidelines (Sec 7.1.5, node `chk_062_13_d51a88dc`):

> *"The 2014 ESC Guidelines on diagnosis and management of hypertrophic cardiomyopathy recommended a risk-prediction model—HCM Risk-SCD (https://qxmd.com/calculate/calculator_303/hcm-risk-scd)—that provides individualized, quantitative risk estimates using an enhanced phenotypic approach."*

No formal class assigned to the score itself. **The risk categories and the ICD class
for each are printed by a figure, not a recommendations table**: `ehad194` has no
primary-prevention ICD recommendations table for HCM — `tbl_ehad194-ILT23` carries
secondary prevention only (Class I, Level B). `fig_ehad194-f16` is the node that prints
the ladder, and it is therefore both the bands node and the source of both actions:

| 5-year SCD risk | Category | ICD |
|---|---|---|
| <4% | low | Class IIb **only if** ≥1 clinical risk factor (extensive LGE >15% on CMR; LVEF <50%) |
| ≥4 to <6% | intermediate | Class IIb — "ICD may be considered" |
| ≥6% | high | Class IIa, shared decision making — "ICD should be considered" |

The two graded rungs are declared as actions on the measure: `scd_risk_5y` ≥4 → "ICD may
be considered" at **Class IIb**, ≥6 → "ICD should be considered" at **Class IIa**, both
sourced to `fig_ehad194-f16`, and both with **no level of evidence**, because the figure
prints the class alone — `Action` accepts a bare class for exactly that case and refuses
a level with no class (`tests/test_hcm_risk_scd.py::TestActionLadder`).

The low rung declares no action: its ICD row is conditional on a clinical risk factor,
not on this measure's value, and an `at_least=0.0` rung would be crossed by every
patient (design §7).

## Modified Long QT Syndrome Diagnostic Score

Defined in the 2022 ESC VA/SCD guidelines, Sec 7.2.2, **Table 10** `tbl_ehac262-T10` — "Modified long QT syndrome diagnostic score". It carries no recommendation class, but the same section states the diagnostic rule it feeds (`chk_055_02_e97522ca`):

> *"This panel of experts has confirmed the diagnostic criteria proposed in the previous version of the guidelines: a QTc ≥480 ms or a LQTS risk score >3 (Table 10) for clinical diagnosis. In the presence of arrhythmic syncope or CA, a QTc ≥460 ms is sufficient to consider a diagnosis of LQTS."*

**This is a diagnostic score, not a risk score.** A high total means "this patient probably has LQTS", not "this patient is at high risk of sudden cardiac death". It sits alongside `hcm_risk_scd`, `lmna_risk_vta` and `pln_risk`, which *are* prognostic — the id and description say so because those are the only fields an LLM reads when choosing.

Thirteen rows across ECG, syncope history, family history and genetics, from 0.5 to 3.5 points; range 0–16 in half-point steps. The ESC "modified" version adds the **pathogenic mutation** row (3.5) and drops the congenital-deafness row from the 1993 Schwartz original (Schwartz PJ, Moss AJ, Vincent GM, Crampton RS. *Circulation* 1993;88:782–4, PMID 8339437).

**Three thresholds coexist and are reported separately**, because they do not agree:

| Rule | Threshold | Source |
|---|---|---|
| Schwartz probability | ≤1 low · 1.5–3 intermediate · ≥3.5 high | 1993 primary paper; ≥3.5 carries ~80% chance of a positive genetic test |
| ESC clinical diagnosis | **score >3** or resting QTc **≥480 ms** | 2022 ESC Sec 7.2.2, `chk_055_02_e97522ca` |
| Referral for genetic testing | score **≥3.0** | LQTS literature |

Task 29 split the two ladder floors along this line: `tbl_ehac262-T10` publishes the
items and their point values and nothing else — the score-interpretation rows are not
in the node — so it is the definition node only. The **upper** floor is stated by the
guideline (`chk_055_02_e97522ca`, "a LQTS risk score >3", which is `at_least=3.5` on
this measure's 0.5 grid) and is cited in `guideline.bands`; the **intermediate** floor
at 1.5 is printed by no node in the episode and rests on the 1993 paper. See note ⁴ at
the top of this file.

At exactly 3.0 the ESC diagnostic rule fails while the genetic-testing referral threshold holds — the calculator warns there.

**Structural traps**

- The three **resting-QTc rows are alternatives**, not additions: ≥480 (3.5), 460–479 (2.0), 450–459 **in males** (1.0). Summing them would inflate the score by up to 6.5. The fourth QTc row — ≥480 ms in the 4th minute of recovery from an exercise test — *is* additive, being a different measurement.
- **Syncope with stress (2.0) and without stress (1.0)** describe the same event; the input is a three-state enum so one syncope can never score 3.0.
- **QTc is assumed Bazett-corrected**, which is what the cut-offs rest on; Bazett over-corrects above ~90 b.p.m. and under-corrects below ~50. Secondary causes of QT prolongation (drugs, electrolytes, acquired cardiac disease) must be excluded before the score is read as congenital LQTS — the same guideline section covers acquired LQTS.
- 20–25% of gene-confirmed LQTS has a normal resting QTc, so a diagnosis carried by the score alone (e.g. by a pathogenic mutation) is legitimate and is flagged as the counter-intuitive branch.

The **1-2-3 LQTS risk calculator** (2022 ESC Sec 7.2.2, prognostic) is not implemented — its coefficients are not in the corpus.

## EuroSCORE II

Endorsed in the 2025 ESC/EACTS VHD guidelines (Sec 5.2, `chk_023_01_1a65491a`) as one of "the most commonly used scoring systems to estimate surgical risk" — beside STS-PROM, with no class attached — and in the 2021 VHD guidelines (Sec 3.3.1) as accurately discriminating high- and low-risk surgical patients:

> *"The STS predicted risk of mortality (PROM) score and the European System for Cardiac Operative Risk Evaluation II (EuroSCORE II) accurately discriminate high- and low-risk surgical patients..."* (2021, Sec 3.3.1)

Only the 2025 node is declared. The calculator's episode is `ehaf194`, so `guideline.edition` prints **2025** on every result and the 2021 sentence is corpus text this calculator does not rest on — which matters here, because the 2021 wording is exactly what the 2025 guideline changed.

Its <4% threshold defines "low surgical risk" in a **Class I, Level B** intervention recommendation (2025 VHD, `tbl_ehaf194-ILT4`):

> *"SAVR is recommended in patients <70 years of age, if the surgical risk is low."*

⚠️ The 2025 VHD guideline (`tbl_ehaf194-ILT4`, footnote ᵈ) defines low surgical risk as **STS-PROM *and* EuroSCORE II <4%** plus Heart Team assessment — EuroSCORE II alone is not the whole test. STS-PROM itself is an external web calculator with no coefficients in the corpus, so it is not implemented here.

**Both boundaries are printed by one node, and it is a change table.** `tbl_ehaf194-T4`
("Revised recommendations") carries both rows side by side, 2021 against 2025:

> *2021 column:* "TAVI is recommended in older patients (≥75 years), or in those who are high risk (STS-PROM/EuroSCORE II >8%) or unsuitable for surgery." — Class I, Level A
> *2025 column:* "TAVI is recommended in patients ≥70 years of age with tricuspid AV stenosis, if the anatomy is suitable." — Class I, Level A
> *2021 column:* "SAVR is recommended in younger patients who are low risk for surgery (<75 years and STS-PROM/EuroSCORE II <4%) …" — Class I, Level B
> *2025 column:* "SAVR is recommended in patients <70 years of age, if the surgical risk is low." — Class I, Level B

**The `>8%` figure is 2021 text and the 2025 guideline withdrew it.** The current TAVI
row keys on age, valve morphology and anatomy, and contains no surgical-risk percentage
at all. A payload that fired "TAVI is recommended" at 8.01% would be asserting a
recommendation the governing guideline removed, so **no action is declared on the `high`
rung** — the rung keeps its band and loses its action. The `<4%` row is a ceiling and has
no `at_least` form either (design §7).

The live band definition is therefore **`tbl_ehaf194-ILT4`, footnote ᴅ** — "Surgical risk
based on STS-PROM and EuroSCORE II <4% and Heart Team assessment" — attached to the 2025
low-risk SAVR row, and it prints **one** number: the `moderate` floor at 4.0 is that
ceiling read from below. No 2025 text prints an 8% EuroSCORE II cut-off, and no node
anywhere prints this ladder's 8.01. The outer pair is 2021 text, and the 2021 editions
printed it **jointly for both scores**, not for EuroSCORE II alone: `tbl_ehaf194-T4`'s
2021 column — "STS-PROM/EuroSCORE II >8%" for TAVI, "<4%" for low surgical risk —, the
2021 VHD guideline's aortic-stenosis algorithm `fig_ehab395-f4`, and `ehab368` §12.3.1
(`chk_103_02_92555a7c`). All three are superseded by the 2025 age/morphology/anatomy
rule. Only the intermediate 4–8% tier is a different score's number: `ehae177` §4.4.4
(`chk_050_01_7bf4125b`) prints it for **STS-PROM** alone, in a guideline that prefers
STS-PROM. `ehy394` Sec 5.3.1 (`chk_030_02_01178252`) says outright that "there are no
established cut-offs for low predicted surgical mortality based on the EuroSCORE II or
STS score", and `ehaf194` Sec 5.2 adds that in patients considered for TAVI these scores
"tend to overestimate the risk of events" — the population where a `>8%` reading was ever
used. All of those nodes are carried in `guideline.bands` beside the footnote that does
band the ladder, and every result carries a standing `guideline_gap` saying the same:
`moderate` and `high` are kept for triage, not re-derived from a source that denies them
(`tests/test_euroscore_ii.py::TestBandLadderGapDisclosure`).

**No node assigns a class to using EuroSCORE II.** `chk_023_01_1a65491a` names it, with
STS-PROM, as the most commonly used scoring system for surgical risk, ungraded, and adds
that in patients considered for TAVI these scores "tend to overestimate the risk of
events". The Class I, Level B string that sits on `ILT4` grades the SAVR row, and the
recommendation citation says so rather than implying the score carries the grade.

## RCRI — non-cardiac surgery

Defined in the 2022 ESC Guidelines on non-cardiac surgery, Sec 4.1.1, **Table 6** `tbl_ehac270-T6`, row "Revised Cardiac Risk Index (RCRI) (1999)". Pre-operative risk assessment before non-cardiac surgery is **Class I, Level B** (`tbl_ehac270-ILT2`, Recommendation Table 2); the RCRI itself is not given a class, and the guideline recommends it on accessibility grounds:

> *"The RCRI can be used without a web connection, whereas the ACS NSQIP is procedure-specific and is only available on the web."*

Six binary criteria, 1 point each: ischaemic heart disease; cerebrovascular disease; history of congestive heart failure; insulin therapy for diabetes; serum creatinine ≥2 mg/dL; high-risk surgery. Outcome is **30-day MI, cardiac arrest, or death**; AUC 0.68–0.76; derivation n = 1422 (Lee TH et al., *JAMA* 1999;282(17):1663).

| Score | 30-day risk | Source |
|---|---|---|
| 0 | 4% | Sec 4.1.1 prose (`chk_028_02_d096a019`) only — **Table 6 has no score-0 row** |
| 1 | 6.0% (4.9–7.4) | Table 6 |
| 2 | 10.1% (8.1–10.6) | Table 6 |
| ≥3 | 15% (11.1–20.0) | Table 6 |

**No named risk categories exist.** Table 6 gives an event rate per score, not strata, and no recommendation in the guideline is keyed to an RCRI band, so `rcri_points` and `mace_risk_30d` are both declared `NoBandsPublished` and the base emits the standing `no_published_risk_categories` warning naming the two; the interpretation is carried by the `mace_risk_30d` measure and by its confidence interval in `audit.mace_risk_ci` — the same treatment as `score2_hf`, `smart2_hf`, `life_hf` and `life_preserved`. The rates are not left authorless: that standing warning names `tbl_ehac270-T6`'s three rows and `chk_028_02_d096a019` as the only node that prints score 0's 4%, quoting the sentence whole — "A score of 0 indicates a 4% risk of 30 day mortality, MI, or cardiac arrest; a score of 1 indicates a 6% risk; a score of 2, 10%; and a score of ≥3, 15%" (`tests/test_rcri.py::TestMeasureDeclarations`).

**Three documented discrepancies**

- **Score 0 = 4%** is what the guideline's prose says, and what the calculator returns, but it appears nowhere in Table 6 and sits implausibly close to the 6.0% given for score 1. It is far above the rate usually quoted for patients with no RCRI criteria. The calculator flags it as the least reliable number in the model.
- **≥2 vs >2 mg/dL.** ESC Table 6 says "≥2 mg/dL"; Lee 1999 and MDCalc say ">2 mg/dL (177 µmol/L)". The calculator follows the guideline and warns when the value lands exactly on the threshold. Both units are accepted (`serum_creatinine_mg_dl` / `serum_creatinine_umol_l`, exactly one required).
- **Two different "high-risk surgery" lists in one guideline.** The RCRI counts only **intraperitoneal, intrathoracic and suprainguinal vascular** surgery. The same guideline's **Table 5** classifies surgical risk as low (<1%) / intermediate (1–5%) / high (>5%) and puts oesophagectomy, pneumonectomy, liver resection and symptomatic carotid stenting in the high column. A patient can be RCRI 0 and still be having >5%-risk surgery, so `surgery_category` is an enum that carries the RCRI definition and warns when it is `other`.

**RCRI vs EuroSCORE II** — RCRI is for **non-cardiac** surgery and predicts 30-day MI/cardiac arrest/death; EuroSCORE II is for **cardiac** surgery and predicts 30-day mortality. They are not interchangeable.

The other four calculators in Table 6 (**SRIC, ACS NSQIP, SORT, AUB-HAS2**) are not implemented — their coefficients are not in the corpus.

## GRACE2

Recommended in 2023 ESC ACS guidelines (Sec 8.2.2, `chk_084_02_b3e5296c`):

> *"The GRACE risk score offers the best discriminative performance and therefore is recommended for risk assessment."*

It is also part of a formal **Class IIa, Level A** recommendation: a GRACE risk score >140 is one of the high-risk criteria for which "an early invasive strategy within 24 h should be considered" (`ehad191`, `tbl_ehad191-T5`, Revised recommendations; also used in the NSTE-ACS management algorithm, `fig_ehad191-f8`).

⚠️ **The class was quoted wrong until Task 29.** `tbl_ehad191-T5` is a two-column
comparison of the 2017/2020 and 2023 wording, and the GRACE row moved from Class I, A
(the old column) to **Class IIa, A** (the 2023 column). The repo had carried the
superseded class.

**No node publishes the GRACE 2 percentage categories these ladders band on.** Task 29
searched the whole episode: the only numeric GRACE threshold in the guideline is a
*score* (>140), never a risk percentage. `guideline.definition` is Sec 8.2.2 and
`guideline.bands` names `tbl_ehad191-T5` and `fig_ehad191-f8` — the two nodes that do
grade numerically — with the disclosure carried in the field itself, that what they
grade is the score and that the low / intermediate / high ladders on
`death_risk_in_hospital` and `death_risk_6m` come from the GRACE 2.0 publications named
in `primary_publication`. The measures the publications do not band, `death_risk_1y`,
`death_risk_3y` and `death_or_mi_risk_1y`, are declared `NoBandsPublished` with that
reason (`tests/test_grace2.py::TestNoPublishedCategories`). The >140 recommendation
cannot become an action either — it is keyed to the GRACE score, and no measure this
calculator emits is that score.

## Khorana

Not formally endorsed by ESC guidelines (no recommendation class assigned). Mentioned in the 2022 ESC Cardio-Oncology guidelines (Sec 6.6.4) among proposed VTE risk scores in ambulatory cancer patients (citing CASSINI), and endorsed by ASCO/ISTH guidelines.

Task 29 searched `ehac244`: no node lists the Khorana components, so the criteria come
from `primary_publication`, and no node publishes a Khorana category table, so
`guideline.bands` is still **null as a checked result**. `guideline.definition` and
`guideline.recommendation` now carry the two prose nodes that do exist. The score
appears twice, both in prose — `chk_072_06_e8525f19` ("VTE risk should be individually
determined and proposed scores such as the Khorana or the COMPASS-CAT … score may be
useful") and `chk_072_07_856b54d0`:

> *"… for prevention of VTE in high-risk ambulatory patients receiving systemic cancer therapy (Khorana score ≥ 2). Over a follow-up period of 180 days, apixaban (2.5 mg twice a day) therapy resulted in a significantly lower rate of VTE, although the rate of major bleeding episodes was higher than with placebo."*

That is the source of the ≥2 action — the guideline names "high-risk ambulatory patients
receiving systemic cancer therapy (Khorana score ≥ 2)", and the section prints no class
or level, so the action carries neither — and of `guideline.definition` and
`guideline.recommendation`.

**The band ladder follows ESC, the reported rate follows the publication.** The audit
flagged an outright contradiction here: the module banded `high` at ≥3 while the action
fired at 2, so a 2-point patient was labelled `intermediate` and handed the high-risk
recommendation in the same response. `high` now starts at 2, where ESC puts it, and
`low` / `intermediate` / `high` run 0 / 1 / ≥2 (`tests/test_khorana.py::TestEscBandLadder`,
`TestBandAndActionAgreeAtTheGuidelineThreshold`, and the general rule in
`tests/test_band_action_consistency.py::test_every_action_floor_is_a_band_floor`). The
2008 publication's high tertile is ≥3, and the observed 2.5-month VTE ranges are its
tertiles (0.3–0.8% / 1.8–2.0% / 6.7–7.1%), so the table holding those ranges is keyed by
the points total, not by the band: a 2-point patient is reported against the 1–2 group's
range, not the ≥3 group's. `estimated_vte_risk_2.5m` stays null — the published figures
are ranges, not point estimates — and the range travels in
`KhoranaAudit.vte_risk_pct_range` (`test_audit_range_follows_the_published_tertile_not_the_band`).

## QRISK3

NICE-recommended tool for UK primary care. Not endorsed by ESC guidelines: `guideline.episode` is null, so every result carries `no_esc_anchor` and `primary_publication` carries the source. Task 29 searched all 42 episodes: QRISK3 appears once, in `ehab484` `chk_023_01_af86d4a3` ("The most contemporary relevant data come from the QRISK3 findings in the UK, although this focuses on a wider range of CVD outcomes and not simply on CVD mortality") — a mention in a section about ethnicity, not a definition. That node is now declared as both the recommendation and part of the bands disclosure, and the disclosure names where the ladder actually comes from: the 5% / 10% floors are QRISK3's own publication, used as NICE treatment thresholds in UK primary care. `guideline.bands` also records the trap beside it — those two percentages coincide with the 5% / 10% SCORE2 boundaries for ages 50–69 in `ehab484` Table 5 (`tbl_ehab484-T5`), different instrument, different outcome, so a SCORE2 category must never be read off a QRISK3 total.

## Framingham Hard CHD

Historical US risk model. Not endorsed by ESC guidelines (superseded by the SCORE2 family): `guideline.episode` and `guideline.recommendation` are null, and every result carries `no_esc_anchor`. Task 29 searched all 42 episodes and found the score only as a comparator — `ehy339` `chk_079_03_c94b0083` ("a Framingham 10 year coronary risk score >20%" as a feature of pseudo-resistant hypertension, a different outcome and no action) and `ehae179` `chk_013_01_e42cf959` (Framingham named as one of the traditional risk-factor tools) — the two nodes now declared in `guideline.bands`, beside the statement that neither defines the score or anchors its cut-offs: the 10% / 20% ladder is the NCEP ATP III ten-year category scheme the score has always been read against, carried in `primary_publication`. A third mention, in `ehae177` (`chk_029_06_0962e8f0`: "adding the Framingham Risk Score to the functional test result improved its prognostic value"), is recorded in the module's notes and is not a declared citation.

## PREVENT CVD

AHA/ACC risk calculator. Not endorsed by ESC guidelines: `guideline.episode` and `guideline.definition` are null, `guideline.recommendation` is not an endorsement, and every result carries `no_esc_anchor`. Task 29 searched all 42 episodes and records the near-miss so nobody re-derives it: `ehag100` `chk_024_01_5845df18` names "The American Heart Association (AHA) PREVENT-HF risk score", which is the AHA **heart failure** model, not the PREVENT base equations implemented here, and it carries no definition and no ASCVD cut-off. That node is now declared in both `bands` and `recommendation` with the disclaimer attached, beside the statement that the 3% / 5% / 10% rungs come from the AHA PREVENT publication alone (`primary_publication`) and that ESC bands this population with the SCORE2 family. Only `ascvd_risk_10y` carries those rungs — `borderline` at 3, `intermediate` at 5, `high` at 10 — because the PREVENT base equations publish ten-year categories for ASCVD only; `total_cvd_risk_10y`, `heart_failure_risk_10y`, `chd_risk_10y` and `stroke_risk_10y` are declared `NoBandsPublished`, and the base's standing warning names all four.

Cholesterol is the one input whose scale the ledger converts: the equations consume total and HDL cholesterol in mmol/L, `chol_unit` says which scale the caller supplied, and on `mg/dl` each row states the division by 38.67 — see the ledger section above and ADR-0006 (Ruling 9).
