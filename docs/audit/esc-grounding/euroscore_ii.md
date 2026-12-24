# Grounding audit — `euroscore_ii`

**Calculator**: `euroscore_ii` · **Declared episode**: `ehaf194` (2025 ESC/EACTS valvular heart disease)
**Pass**: calibration run (1 of 33) · **Date**: 2026-10-14
**Method**: plan §3 Steps A–D · `docs/superpowers/plans/2026-10-14-esc-grounding-audit.md`

---

## 1. What the calculator currently declares

```python
guideline = Guideline(
    episode="ehaf194",
    definition="chk_023_01_1a65491a",
    bands="tbl_ehaf194-T4",
    recommendation="tbl_ehaf194-ILT4 (Class I, Level B)",
    primary_publication="Nashef SAM, Royston P, Shahri N, et al. EuroSCORE II. "
                        "Eur J Cardiothorac Surg 2012;41(4):737-744.",
)
bands = BandLadder([low/None, moderate/4.0, high/8.01])
actions = [Action(at_least=8.01, action="TAVI is recommended", source="tbl_ehaf194-T4")]
```

In the report's citation convention:

| Id | Printed label |
|---|---|
| `ehaf194` | 2025 ESC/EACTS Guidelines for the management of valvular heart disease |
| `ehab395` | 2021 ESC/EACTS Guidelines for the management of valvular heart disease |
| `tbl_ehaf194-T4` | **Table 4** — "Revised recommendations" (section *2.1 What is new*) |
| `tbl_ehaf194-ILT4` | **Recommendation Table 4** — "Recommendations on indications for intervention in symptomatic and asymptomatic severe aortic stenosis, and recommended mode of intervention" |
| `chk_023_01_1a65491a` | body text, §5.2 Assessment of comorbidities and risk stratification |

---

## 2. Aliases searched

`EuroSCORE II`, `EuroSCORE`, `EuroSCORE I`, `European System for Cardiac Operative Risk
Evaluation`, `STS-PROM`, `surgical risk`, `low surgical risk`.

Searched: full-text body of all 42 episodes; all table markdown and `_extra.json` /
`_structured.json` in the episodes that hit; figure text in `ehaf194`; and global
BM25+semantic search over the node graphs.

**`EuroSCORE` occurs in 8 of 42 episodes**: `ehab368` (2021 HF), `ehab395` (2021 VHD),
`ehac244` (2022 cardio-oncology), `ehad193` (2023 endocarditis), `ehae177` (2024 CCS),
`ehaf194` (2025 VHD), `ehag098` (2026 CKD), `ehy394` (2018 revascularization).

---

## 3. Every mention, verbatim, classified

### 3.1 `ehaf194` — the declared episode

**(a) §5.2, `chk_023_01_1a65491a` — TOOL ENDORSEMENT, with a caveat**

> "Risk stratification of patients with VHD has been mainly developed based on surgical
> populations. The European System for Cardiac Operative Risk Evaluation II (EuroSCORE
> II)[B66,B67] (https://www.euroscore.org) and the Society of Thoracic Surgeons predicted
> risk of mortality (STS-PROM) score[B68] (http://riskcalc.sts.org/stswebriskcalc/calculate)
> **are the most commonly used scoring systems to estimate surgical risk.** Both risk scores
> have been calibrated to predict post-operative outcomes.[B69,B70,B71] The STS-PROM score
> is dynamic to account for changes in patient risk profiles, the type of procedure (aortic,
> mitral, and tricuspid), and outcomes over time. The outdated (logistic) EuroSCORE I model
> systematically overestimated surgical mortality.[B70,B72] **In patients considered for
> TAVI, surgical risk scores have lower accuracy and tend to overestimate the risk of
> events.**[B73,B74,B75] Discrepancies between observed and predicted peri-procedural
> mortality after TAVI using surgical risk scores point towards a need for TAVI-specific
> scores."

The calculator's `definition` node is **correct** — this is where the guideline says what
the score is and where it lives. Note the second half: the same paragraph undercuts the
accuracy of the score **in exactly the population the calculator's TAVI action targets**.

**(b) Recommendation Table 4 (`tbl_ehaf194-ILT4`), footnote ᴅ — BAND SOURCE, live**

Row:
> "SAVR is recommended in patients <70 years of age, if the surgical risk is low.ᴅ | **I** | **B**"

Footnote ᴅ:
> "**Surgical risk based on STS-PROM** (http://riskcalc.sts.org/stswebriskcalc/#/calculate)
> **and EuroSCORE II** (http://www.euroscore.org/calc.html) **<4%** and Heart Team
> assessment."

**The `<4%` cut-off is live in the 2025 guideline.** It is not confined to the change
table's old column — it is the operative definition of "low surgical risk" for a Class I,
Level B recommendation. (Retrieved via `ecs-guidelines_get_node("tbl_ehaf194-ILT4")` at
`content.structure.footnotes[5]` — see §7.2 for why search does not surface it.)

**(c) Recommendation Table 4, the TAVI row — no surgical-risk threshold**

> "TAVI is recommended in patients ≥70 years of age with tricuspid AV stenosis, if the
> anatomy is suitable.ᴄ | **I** | **A**"

Footnote ᴄ for this row:
> "Suitability regarding transfemoral access, annulus dimensions, device landing zone
> calcification pattern, and coronary obstruction risk (Figure 9)."

**The 2025 TAVI recommendation keys on age, valve morphology and anatomy. EuroSCORE II
appears nowhere in it, and no `>8%` threshold exists anywhere in `ehaf194`.**

**(d) §8.5.1 body text — confirms (c)**

> "Considering life-time management aspects and the scarcity of randomized data in patients
> younger than 70 years, SAVR remains the preferred treatment in patients <70 years of age
> **if surgical risk is low**. TAVI is recommended as the primary treatment modality in
> elderly patients ≥70 years of age with a tricuspid AV, if anatomy is suitable…"

The body uses "surgical risk is low" with no number; the number is only in footnote ᴅ.

**(e) Table 4 (`tbl_ehaf194-T4`), "Revised recommendations", *2.1 What is new* — HISTORICAL**

Six-column change table: `Recommendations in 2021 version | Class | Level | Recommendations
in 2025 version | Class | Level`.

| 2021 column | C | L | 2025 column | C | L |
|---|---|---|---|---|---|
| "TAVI is recommended in older patients (≥75 years), or in those who are high risk (**STS-PROM/EuroSCORE II >8%**) or unsuitable for surgery." | I | A | "TAVI is recommended in patients ≥70 years of age with tricuspid AV stenosis, if the anatomy is suitable." | I | A |
| "SAVR is recommended in younger patients who are low risk for surgery (<75 years and **STS-PROM/EuroSCORE II <4%**), or in patients who are operable and unsuitable for transfemoral TAVI." | I | B | "SAVR is recommended in patients <70 years of age, if the surgical risk is low." | I | B |

This is the node the calculator names as `bands` **and** as the `Action` source. It is
commentary on what changed, and the `>8%` in it is the **superseded** text.

### 3.2 Other episodes

**`ehab368` (2021 HF), §12.3.1, `chk_103_02_92555a7c` — ACTION AT A THRESHOLD, live-in-2021, different guideline**

> "Therefore, **SAVR is recommended in patients aged <75 years and at low surgical risk
> (STS-PROM score or EuroSCORE II <4%)**, whereas **TAVI is recommended in those aged >75
> years or at high/prohibitive surgical risk (STS-PROM score or EuroSCORE II >8%)**. In all
> the other cases, the choice between TAVI and SAVR should be made by the Heart Team…"

**This is the only place in the corpus where a `>8%` EuroSCORE II threshold conditions a
TAVI recommendation.** It is body text in the 2021 heart failure guidelines — not in the
episode the calculator declares, and not in any 2025+ document.

**`ehy394` (2018 revascularization), §5.3.1, `chk_030_02_01178252` — direct contradiction of any band ladder**

> "**There are no established cut-offs for low predicted surgical mortality based on the
> EuroSCORE II or STS score.** Thus, individualized treatment decisions are needed."

**`ehae177` (2024 CCS), §4.4.4, `chk_050_01_7bf4125b` — the 4/8 bands belong to a different score**

> "The Society of Thoracic Surgeons Predicted Risk of Mortality (STS-PROM) risk model **has
> proved to be more effective than the EuroSCORE II risk model** in predicting peri-operative
> mortality and complications in CABG patients due to its continuous calibration. It has also
> shown satisfactory discrimination for all-cause death at 30 days in patients undergoing
> CABG, **allowing differentiation of high (>8%) and intermediate (4% to 8%) from low (<4%)
> surgical mortality risk.**"

The only published **three-rung** ladder with these numbers in the corpus is stated for
**STS-PROM**, in a guideline that prefers STS-PROM over EuroSCORE II.

**`ehab395` (2021 VHD), §3.3.1, `chk_024_01_85df4a6f` — TOOL ENDORSEMENT**

> "The … (EuroSCORE II; http://www.euroscore.org/calc.html) accurately discriminate high- and
> low-risk surgical patients and show good calibration to predict postoperative outcome after
> valvular surgery in the majority of the patients,[B49,B50] **while risk estimation may be
> less accurate in high-risk patients.**[B51]"

plus `chk_024_02_045f1c69`: "the risk scores have not been validated for isolated tricuspid
surgical interventions… surgical scores have major limitations for practical use in patients
undergoing transcatheter intervention because they do not include major risk factors such as
frailty, as well as anatomical factors…"

**`ehac244` (2022 cardio-oncology) — CAVEAT**

> "commonly used calculators such STS PROM … or EuroSCORE II **may underestimate the
> surgery-related risk in CS**, and especially those who develop RT-induced VHD…"

**`ehag098` (2026 CKD) — TOOL ENDORSEMENT (weakest)**

> "Pre-operative estimation of peri- and post-operative mortality using a risk score that
> incorporates eGFR, such as the EuroSCORE and the STS score, **may be informative.**"

**`ehad193` (2023 endocarditis) — NOT ABOUT THIS SCORE'S USE**

> "…the PALSUSE (prosthetic valve, age ≥70, large intracardiac destruction, *Staphylococcus*
> spp., urgent surgery, sex (female), **EuroSCORE ≥10**) score…"

EuroSCORE here is a *variable inside a different score*. Not a band source, not an action.
Excluded.

---

## 4. Verdict on each declared element

| Declared | Verdict | Evidence |
|---|---|---|
| `episode="ehaf194"` | **Correct** | the score is named and used in the 2025 VHD guideline |
| `definition="chk_023_01_1a65491a"` | **Correct** | §5.2 states what the score is and that it is one of the two most commonly used |
| `bands="tbl_ehaf194-T4"` | **Wrong node** | the live `<4%` definition is footnote ᴅ of **Recommendation Table 4** (`tbl_ehaf194-ILT4`); Table 4 is the *What is new* change table |
| `recommendation="tbl_ehaf194-ILT4 (Class I, Level B)"` | **Correct node, correct class/level** — but it is the *same* node as the bands should be, and the row it names (low-risk SAVR) is a **ceiling**, which the envelope cannot express as an action | Recommendation Table 4, row "SAVR is recommended in patients <70 years of age, if the surgical risk is low" — I / B |
| band `low` floor `4.0` | **Grounded and current** | footnote ᴅ, `ehaf194` Recommendation Table 4 |
| band `moderate` (4–8%) | **Not published for EuroSCORE II anywhere in the corpus** | inferred from the gap between `<4%` and `>8%`. The only published 4–8% intermediate is for **STS-PROM** in `ehae177` (2024 CCS) |
| band `high` floor `8.01` | **Not in the declared episode.** Grounded only in `ehab368` (2021 HF) §12.3.1 and in the 2021 column of `ehaf194` Table 4 | see §3.1(e), §3.2 |
| `Action(at_least=8.01, "TAVI is recommended", source="tbl_ehaf194-T4")` | **Not grounded in the 2025 guideline.** The 2025 TAVI recommendation keys on age ≥70 + tricuspid morphology + anatomy; EuroSCORE II is absent from it. The `>8%` form is 2021 text | Recommendation Table 4 TAVI row + footnote ᴄ; Table 4 2025 column |

### 4.1 The class/level mismatch, restated precisely

The payload's only class/level string is `Class I, Level B`, attached to
`tbl_ehaf194-ILT4`. That is the grade of the **SAVR-in-low-risk** row. The action the
payload actually emits — "TAVI is recommended" — is graded **Class I, Level A** in the 2021
column of Table 4, and **Class I, Level A** in the 2025 TAVI row too, but the 2025 row is
not conditioned on this score. So the grade in the payload matches neither the action's
threshold nor the action's row.

### 4.2 Implementation status — 2026-10-15

Every finding in §4 was acted on; the audit had been correct and the code had simply not
followed it.

| Finding | Now |
|---|---|
| `Action(>8%, "TAVI is recommended", source="tbl_ehaf194-T4")` | **Removed.** `IN_HOSPITAL_MORTALITY_PCT` declares no action ladder; the `high` rung keeps its band. Pinned by `TestMeasureDeclaration::test_no_action_is_declared_on_the_high_rung` and `TestEnvelopeShape::test_a_high_rung_result_carries_no_action` |
| `bands="tbl_ehaf194-T4"` | **Re-anchored** to `tbl_ehaf194-ILT4 (footnote ᴅ: low surgical risk = STS-PROM and EuroSCORE II <4%)` |
| `recommendation="tbl_ehaf194-ILT4 (Class I, Level B)"` | **Restated with its subject named** — the grade belongs to the low-risk SAVR row, and no node grades the use of the score |
| band `moderate` (4–8%) un-published | **Left as declared**, and §D of the matrix plus `docs/calculators.md` now say plainly that `4–8%` is an interpolation and `>8%` is superseded text. Changing the ladder is a decision about which source to follow, not a citation fix |

The two rules this case produced are now in `METHOD.md` (rules 6 and 7), and
`tests/test_matrix_agrees_with_code.py` fails if a matrix row and a `Guideline` block
disagree again.

---

## 5. Risk meaning vs recommended action (kept separate, per review)

**What the score means, as published.** EuroSCORE II predicts **in-hospital mortality after
cardiac surgery**, as a percentage. The ESC corpus publishes exactly one numeric stratum for
it: **<4% = low surgical risk**, used to qualify a Class I, Level B SAVR recommendation.
There is no published moderate or high band for EuroSCORE II in any current ESC document.
Two ESC documents state limits on the score itself: it is **less accurate in high-risk
patients** (`ehab395`), and it **tends to overestimate risk in patients considered for
TAVI**, where TAVI-specific scores are preferred (`ehaf194` §5.2).

**What action follows.** In the 2025 VHD guideline, **no action is conditioned on a
EuroSCORE II value.** The score qualifies a patient as low-risk for a SAVR recommendation
(a ceiling), and the TAVI recommendation is keyed to age and anatomy. The action the
calculator emits belongs to the 2021 edition.

---

## 6. What this calculator should eventually do — *recommendation only, not implemented*

1. Move `bands` to `tbl_ehaf194-ILT4` and keep only the **`<4%` low-risk floor** as
   ESC-grounded.
2. Drop the `>8%` rung, or keep it explicitly labelled as 2021 text from `ehab368` /
   `ehaf194` Table 4 — not as a current ESC category.
3. Drop the `Action("TAVI is recommended", at_least=8.01)`, or re-source it to `ehab368`
   (2021 HF) with a superseded marker. As written it asserts a 2025 recommendation that the
   2025 guideline does not make.
4. Carry the §5.2 caveat as a standing warning: the score overestimates risk in TAVI
   candidates, which is the population where the >8% reading was ever used.
5. Reconsider whether this calculator should band at all, given `ehy394`'s "there are no
   established cut-offs" and the single published rung.

None of this is done by this audit.

---

## 7. Calibration notes — what this run changes about the report format

The point of running one calculator end-to-end. Six findings:

1. **A citation can be wrong in direction, not in substance.** My first read of this
   calculator — "the thresholds come from a superseded column" — was **half wrong**. The
   `<4%` is live, in a footnote. The change table is where the *wrong* citation is, but not
   because the number died. The report must therefore state, per threshold, **where the
   live definition is**, not merely flag that a cited node is a change table. Add a
   `live_definition_location` field to the per-mention record.

2. **Footnotes ARE in the graph node — but they are NOT in the search index.** *This
   corrects an error in the first draft of this audit, which claimed the opposite.*
   `ecs-guidelines_get_node("tbl_ehaf194-ILT4")` returns the footnote in **two** places:

   - `content.structure.footnotes[]` — 6 entries, the last being `"ᴅSurgical risk based on
     STS-PROM (…) and EuroSCORE II (…) <4% and Heart Team assessment."`
   - `content.markdown` — the same block appended after the table rows.

   What is empty is `content.footer_content` (`""`), a **different field**. The earlier claim
   came from inspecting the raw scraper artifact `ehaf194-ILT4_structured.json` (where
   `footnotes` is `null`, pre-projection) and reading `footer_content` as though it were the
   footnote store. Neither is the right field.

   The real gap is **retrieval, not storage**. Exact-phrase searches for `"Surgical risk
   based on STS-PROM"`, `"EuroSCORE II <4% and Heart Team assessment"` and `"device landing
   zone calcification pattern"` do **not** return this table node — the index covers table
   titles, summaries and body chunks, not footnote cells. A footnote is therefore readable
   by node id but undiscoverable by search. Method: search to find candidate tables, then
   `get_node` every candidate and read `content.structure.footnotes` in full. Any conclusion
   drawn from search results alone will miss the numeric definitions ESC puts in footnotes on
   every Recommendation Table.

3. **Cross-guideline grounding is common and must be a first-class result.** The `>8%` is
   real ESC text — in the 2021 heart failure guidelines. A report that only checks the
   declared episode would call it ungrounded. Add a category outcome: **grounded, but in a
   different episode than declared** — which is a citation error, not an absence of
   evidence.

4. **The same numbers can be published for a different score.** `ehae177` prints <4 / 4–8 /
   >8 for **STS-PROM**. A threshold-matching check that ignores which score the number
   belongs to will produce false "grounded" verdicts. The matcher must bind threshold to
   score name.

5. **A guideline can state that no cut-offs exist.** `ehy394`: "There are no established
   cut-offs for low predicted surgical mortality based on the EuroSCORE II or STS score."
   That is a distinct finding type — *the corpus denies the existence of a ladder* — and it
   belongs in §D/§F of the report, not in a generic "not found".

6. **Caveats about a score's accuracy are findings, not prose.** `ehaf194` §5.2's "in
   patients considered for TAVI, surgical risk scores have lower accuracy" is load-bearing
   for an action keyed to TAVI. Record score-limitation statements as their own mention
   type.

## Status (2026-12-24)

§4.2 above records the 2026-10-15 pass. `90ab472` closes item 4 and writes the ladder's provenance into the declaration (items 1, 2 and 5) without moving a floor: `low/None · moderate/4.0 · high/8.01`, `actions` null.

| §6 item | Now |
|---|---|
| 1. `bands` on ILT4, only `<4%` ESC-grounded | **Applied.** `guideline.bands` attributes the rung to "Recommendation Table 4 of the 2025 ESC/EACTS Guidelines for the management of valvular heart disease footnote ᴅ prints one EuroSCORE II number, a ceiling: 'Surgical risk based on STS-PROM and EuroSCORE II <4% and Heart Team assessment'; this ladder's `moderate` floor at 4.0 is that ceiling read from below". |
| 2. Drop the `>8%` rung, or label it 2021 text | **Labelled, not dropped.** `guideline.recommendation` states that the `>8%` TAVI threshold is "Table 4 (Revised recommendations — a "What is new" change table) … 's 2021 column, superseded in 2025 by an age/morphology/anatomy rule with no surgical-risk percentage", and `guideline.bands` names the only other `>8%` EuroSCORE II statement in the corpus, `chk_103_02_92555a7c` ("Section 12.3.1 Aortic stenosis in the 2021 ESC Guidelines for the diagnosis and treatment of acute and chronic heart failure"). Adopting or deleting the rung would have moved patients between bands; the plan held every value still except where a task ordered a move. |
| 3. Drop the TAVI action | **Closed 2026-10-15** — `tests/test_euroscore_ii.py::TestMeasureDeclaration::test_no_action_is_declared_on_the_high_rung`. |
| 4. Carry the §5.2 caveat as a standing warning | **Applied now.** A `guideline_gap` warning, standing rather than value-dependent (the test `test_the_gap_is_standing_not_rung_dependent`), naming `chk_023_01_1a65491a` (§5.2: surgical risk scores have lower accuracy in patients considered for TAVI), `chk_030_02_01178252` ("Section 5.3.1 Criteria for decision-making in the 2018 ESC/EACTS Guidelines on myocardial revascularization" — "There are no established cut-offs for low predicted surgical mortality based on the EuroSCORE II or STS score"), and the fact that the tiers this ladder resembles are STS-PROM's. |
| 5. Reconsider banding at all | **Declined, with the reason on the result.** One ESC-printed rung plus a corpus statement that no cut-offs exist; the module keeps the triage and says so on every call. `guideline.bands` names `chk_050_01_7bf4125b` ("Section 4.4.4. Assessment of clinical risk and anatomical complexity in the 2024 ESC Guidelines for the management of chronic coronary syndromes") as the node that prints `<4 / 4-8 / >8` — **for STS-PROM** — which is §7 item 4 stated rather than fallen into. |

§7 items 1, 4 and 5 are METHOD rules and tests now, not notes: `tests/test_core_citations.py::test_a_change_table_citation_names_its_column` and `::test_change_tables_are_never_action_sources` fail if `tbl_ehaf194-T4` is cited bare or used as an action source, and `::test_no_payload_string_carries_a_raw_node_id` keeps the ids out of what a caller reads. `guideline.edition = "2025"` is what lets a consumer tell the declared edition from the 2021 text the audit traced.

**Amended on the 2026-12-24 verification pass.** The closure's bands sentence was over-broad, and **this status block repeated it** — its item 1 row quoted "the `8.01` floor is printed for EuroSCORE II nowhere in ehaf194" and its item 5 row called `chk_050_01_7bf4125b` "the node that prints `<4 / 4-8 / >8` — for STS-PROM". The corrected declarations say:

- What no node prints is **`8.01` itself**, and **no 2025 text prints an 8% EuroSCORE II cut-off**. That is the narrow claim now on the result.
- The outer pair **was** printed for this score, jointly with STS-PROM, by the 2021 editions: `tbl_ehaf194-T4`'s 2021 column ("STS-PROM/EuroSCORE II >8%" for TAVI; "<4%" for low surgical risk), `fig_ehab395-f4` (**2021 ESC/EACTS VHD**, now declared in `guideline.bands`) and `chk_103_02_92555a7c` (`ehab368` §12.3.1) — all three labelled superseded by the 2025 age/morphology/anatomy rule.
- Only the **intermediate 4-8% tier** is STS-PROM's alone (`chk_050_01_7bf4125b`, `ehae177` §4.4.4), and `chk_030_02_01178252` (`ehy394` §5.3.1) still says no EuroSCORE II cut-offs are established.

So §7 item 4 ("the same numbers can be published for a different score") was a real risk the closure had overstated in the other direction: the 2021 texts print the pair for **both** scores at once. The standing `guideline_gap` now carries that split — "The 4-8% intermediate tier this ladder resembles is printed for STS-PROM alone … the <4% and >8% pair was printed for 'STS-PROM/EuroSCORE II' together in the 2021 editions" — and `TestBandLadderGapDisclosure::test_the_message_says_which_score_prints_the_tiers` pins which tier belongs to which score; `::test_the_gap_is_standing_not_rung_dependent` still holds the disclosure standing. The ladder is unmoved: `low/None · moderate/4.0 · high/8.01`, `actions` null.

**Method correction to §3.2 and §4 (METHOD rule 10).** §4's `high`-band row names two places the `>8%` reading lives — `ehab368` §12.3.1 and `ehaf194` Table 4's 2021 column — and §7 records that figure text was swept **in `ehaf194` only**. The 2021 ESC/EACTS VHD guideline carries the same tiering in a figure: `fig_ehab395-f4` ("Management of patients with severe aortic stenosis"), printed as "STS-PROM/EuroSCORE II >8%" and "<4%", now declared in `guideline.bands`. The sweep that catches it: a titles-and-paths sweep of `docs/audit/esc-index/nodes.jsonl` for `EuroSCORE` across all 42 episodes (the index carries titles, never cells or footnotes — §7 item 2), then `get_node` on every hit, figure nodes included. `mcp__esc_guidelines_search "STS-PROM/EuroSCORE II"` with no `episode` does not return the figure, so the compound alias has to be checked per-episode after the title sweep, and the claim must be scoped to what was read: the narrow true claim is "no **2025** text prints an 8% EuroSCORE II cut-off and no node prints this ladder's `8.01`", not "printed nowhere in `ehaf194`".
