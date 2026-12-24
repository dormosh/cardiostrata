# ESC Grounding Audit — Report Plan

**Date**: 2026-10-14 (revised same day after review)
**Status**: Plan — awaiting approval to begin
**Deliverable**: **one report**. No code is written, no calculator is changed, no test or
contract invariant is added, no envelope field is proposed for implementation.

---

## 1. What this plan produces

A single document, `docs/audit/esc-grounding-2026-10.md`, plus the per-calculator working
notes behind it, that states for all 33 calculators:

1. **What is grounded in the ESC corpus** — the guideline really says what the calculator
   claims it says.
2. **What is not grounded** — the calculator asserts bands, actions or a recommendation
   that no ESC node supports, or supports it with a source that does not say that.
3. **What could still be grounded and is not** — recommendations, actions and thresholds
   that exist in the ESC corpus and are currently missing from the calculators.

It also fixes a **human-readable citation convention** so the report (and anything that
later reuses its findings) can write *"2025 ESC/EACTS valvular heart disease guidelines,
Table 4 — Revised recommendations"* instead of `tbl_ehaf194-T4`, and can write the class of
recommendation and level of evidence as data rather than as a parenthetical in a string.

**Explicitly not in scope**: changing any calculator, any `core/` model, any test, or the
MCP response shape. Where the findings imply a future code change, the report lists it as a
recommendation in §7 and stops there.

---

## 2. Why the audit is needed — the finding that triggered it

`euroscore_ii` declares:

```python
bands="tbl_ehaf194-T4",
recommendation="tbl_ehaf194-ILT4 (Class I, Level B)",
actions=[Action(at_least=8.01, action="TAVI is recommended", source="tbl_ehaf194-T4")]
```

`tbl_ehaf194-T4` is titled **"Revised recommendations"** and sits at
`2. Introduction > 2.1. What is new`. Its header row is
`Recommendations in 2021 version | Class | Level | Recommendations in 2025 version | Class | Level`.
It is a **change-comparison table**, and the `>8%` / `<4%` EuroSCORE II thresholds the
calculator uses are in the **2021 column**.

**This does not by itself mean EuroSCORE II is no longer used.** It means the *row* changed
— plausibly because the mode-of-intervention rule was re-expressed around age, while the
score continues to define "low surgical risk" elsewhere in the same guideline. The 2025
recommendation says "if the surgical risk is low", and that phrase has to be defined
somewhere. The audit's job is to find where, and to report the score's actual standing in
the guideline rather than infer it from one table.

What is already certain, and is what makes the audit worth doing: **the calculator cites a
"what is new" table as the source of its clinical bands, and cites a different node for a
different recommendation with a different level of evidence.** Whether the thresholds are
current is an open question the report must answer by reading the whole guideline.

### 2.1 The specific questions the report answers for `euroscore_ii`

- Where does the 2025 VHD guideline define "low surgical risk"? (The code's comment claims a
  footnote on `tbl_ehaf194-ILT4` says "Surgical risk based on STS-PROM … and EuroSCORE II
  … <4%" — verify that footnote exists and says that.)
- Does the body text of §8.5.1, or `fig_ehaf194-f9` ("Factors to be considered when
  selecting the mode of intervention"), still name EuroSCORE II and at what cut-offs?
- Is EuroSCORE II recommended as an assessment tool anywhere in `ehaf194`, independent of
  the TAVI/SAVR rows?
- What did the 2021 guideline (`ehab395`) say, and what exactly changed?
- Is the TAVI action still conditioned on surgical risk at all in 2025, or only on age?

Only after those are answered can the report say whether the current declaration is wrong,
merely mis-cited, or correct but sourced to the least authoritative node in the guideline.

---

## 3. Method: read the whole guideline, not the row that matches

This is the correction from the review, and it governs every calculator, not just
`euroscore_ii`.

For each score, the report will establish its **standing in the corpus** before judging any
single citation. A score can be:

- **named as an assessment tool** ("surgical risk should be estimated using…"), with class
  and level, independent of any action keyed to its value;
- **used to define a term** ("low surgical risk is defined as EuroSCORE II <4%"), where the
  score is load-bearing inside someone else's recommendation;
- **conditioning an action directly** ("TAVI is recommended in… high risk (EuroSCORE II
  >8%)");
- **present only historically** — in a change table, a reference, or a superseded edition.

Those are different findings with different consequences, and reading one table cannot tell
them apart. So the per-calculator procedure is:

**Step A — find every mention, everywhere.**
Search all 42 episodes for the score and every alias (§5). Do not stop at the episode the
calculator names. Read the hit in context: table rows, figure captions, body text,
footnotes.

**Step B — read the owning guideline end-to-end around the score.**
For the primary episode: the section that names the score, the recommendation tables in
that section, the figures in that section, and the footnotes on those tables. Footnotes are
where ESC puts the numeric definitions ("Surgical risk based on STS-PROM…"), and the
scraper keeps them (`footer_content`, `_extra.json`). A row that dropped a number may have
moved it to a footnote one line below.

> **Correction from the calibration run.** The footnote **is** in the graph node — at
> `content.structure.footnotes[]` and at the tail of `content.markdown` — but it is **not in
> the search index**. Exact-phrase searches for footnote text on `ehaf194-ILT4` return other
> documents entirely. So a footnote is readable by node id and undiscoverable by search:
> **search to find candidate tables, then `get_node` every candidate and read
> `content.structure.footnotes` in full.** Never conclude from search results alone. (Do not
> use `content.footer_content` for this — it is a different field and is empty on most
> Recommendation Tables.)

**Step C — compare editions.**
Where a change table (`T`-family titled "Revised recommendations", or a path under
"What is new") is involved, read both columns *and* the current edition's own
recommendation table for the same topic. The current edition's recommendation table is
authoritative; the change table is commentary.

**Step D — classify** each mention (§4), and record the search trail so a negative result
is evidence rather than an oversight.

---

## 4. The five categories, in plain language

Every mention gets exactly one. The report uses these names, not codes.

| Category | What it means | Example shape |
|---|---|---|
| **Band source** | The node prints the score's own risk categories or cut-offs | SCORE2's age-banded risk categories table |
| **Action at a threshold** | The guideline attaches a clinical action **conditioned on this score's value**, with a class and level printed | "TAVI is recommended in… high risk (EuroSCORE II >8%)" — I / A |
| **Tool endorsement only** | The guideline recommends **using the score**, but attaches **no action to any value of it**. The score informs judgement; the action depends on something else | "Risk scores should be used to assess surgical risk" — and then the treatment rule keys on age, anatomy, or Heart Team judgement, not on the number |
| **Historical / incidental** | The score appears in a change table, a superseded column, a reference list, or a table about other trials | the 2021 column of `tbl_ehaf194-T4` |
| **No ESC presence** | Not mentioned anywhere in the 42 episodes | external-only scores |

**Four refinements added after the calibration run** — each was a real failure mode, not a
hypothetical:

- **Grounded, but in a different episode than declared.** A citation error, not an absence
  of evidence. `euroscore_ii`'s `>8%` is genuine ESC text — in the 2021 *heart failure*
  guidelines (`ehab368` §12.3.1), not in the 2025 VHD guideline it declares. Checking only
  the declared episode would have reported it as ungrounded.
- **A threshold must be bound to the score it is stated for.** `ehae177` (2024 CCS) prints
  `<4% / 4–8% / >8%` — for **STS-PROM**, in a passage saying STS-PROM outperforms
  EuroSCORE II. Threshold matching that ignores which score the number belongs to returns
  false "grounded" verdicts.
- **The corpus can deny that a ladder exists.** `ehy394` (2018): "There are no established
  cut-offs for low predicted surgical mortality based on the EuroSCORE II or STS score."
  That is a finding type of its own — *the guidelines state there is no published
  stratification* — and it is stronger than "not found".
- **Score-limitation statements are findings.** "Less accurate in high-risk patients"
  (`ehab395`), "tends to overestimate the risk in patients considered for TAVI" (`ehaf194`
  §5.2), "may underestimate surgery-related risk in cardiac surgery" (`ehac244`). These
  qualify how a band or action may be used and must be recorded, not paraphrased away.

Per-mention records also gain **`live_definition_location`**: where the *current* definition
of a threshold lives, when it is not in the node the calculator cites.

**On "Tool endorsement only"** — this is the case you raised, and it is the one the current
code cannot express. It is the difference between:

> *"The ESC recommends calculating this score"* (the score is the recommended act)

and

> *"The ESC recommends doing X when this score is above N"* (the score triggers an act).

Today both collapse into `actions: null`, and a reader cannot tell which happened. The
report will label every calculator with one of the five, so that a bare null becomes a
stated finding with a reason. Concretely: `rcri` and `smart`/`smart2` are likely tool
endorsement; `cha2ds2_vasc` is likely action-at-threshold (the OAC rule keys on the score);
`khorana` sits in between and needs reading. Each is a Phase-A question, not a conclusion.

---

## 5. Aliases — why the report must list what it searched

A score is written several ways, and searching one spelling produces a false "not found".
Measured across the corpus `body.txt` files:

| Search string | Episodes containing it |
|---|---|
| `EuroSCORE II` | 6 |
| `STS-PROM` | 4 |
| `CHA2DS2-VASc` | 18 |
| `SCORE2-OP` | 8 |
| `sPESI` | 1 |

Three hazards this exposes:

1. **Compound forms.** ESC writes "STS-PROM/EuroSCORE II" — a search for the bare score name
   still finds it, but a search for the *threshold* text will not, because the number sits
   inside a slash-joined pair.
2. **Substring collisions.** Searching `SCORE2` hits `SCORE2-OP`, `SCORE2-HF` and
   `EuroSCORE` variants. A hit is not a match until the surrounding text is read.
3. **Abbreviation vs expansion.** `sPESI` appears in only 1 episode body — so either the
   simplified score genuinely is absent elsewhere, or it is written "simplified Pulmonary
   Embolism Severity Index". Phase A resolves this per score.

So: **for each calculator, Phase A records the alias list it searched, and the report's
"not found" claims are scoped to that list.** A finding of "no ESC presence" without a
recorded alias list is not a finding.

---

## 6. Citation convention for the report

Verified against the corpus, not assumed.

**Episodes.** `ehaf194` → **"2025 ESC/EACTS Guidelines for the management of valvular heart
disease"**. The stored titles run to 200+ characters because they include the task force and
endorsement string, so a short form is derived by cutting at the first `:` and dropping
endorsement clauses — then **hand-reviewed once for all 42 episodes**, because the cut is
not always safe. The `year` and `doi` fields are already clean.

**Tables — the `T` family.** `tbl_ehaf194-T4` → **"Table 4 — 'Revised recommendations'"**.
The graph carries `content.number` and `title` directly, and the article body refers to
these as "Table 1 … Table 24".

**Tables — the `ILT` family: resolved.** The publisher's own HTML settles it. The element
carrying `ehaf194-ILT4` is:

```html
<div class="table-wrap-title" id="ehaf194-ILT4" data-id="ehaf194-ILT4">
  <span class="label title-label">Recommendation Table&nbsp;4</span>
```

Counting every `title-label` span across the scraped articles gives exactly two families:

| Printed label | Occurrences |
|---|---|
| `Recommendation Table N` | 602 |
| `Table N` | 580 |

So `ILT` = **Recommendation Table**, and `T` = **Table**. "Inline table" and "illustration
table" are not what OUP prints; your instinct to give the family its own name plus the
number was the right call, and the corpus supplies the exact wording.

The collision is real and is why this mattered: in `ehaf194`, `tbl_ehaf194-T4` and
`tbl_ehaf194-ILT4` **both carry `number: 4`**. They are disambiguated only by the words —
**"Table 4"** vs **"Recommendation Table 4"**. Corroborating detail: every `ILT` table's
header row is `| Recommendations | Class | Level |` (ILT5 uses `Classᵃ | Levelᵇ`), while the
`T` family has ordinary captions and varied headers.

**One implementation note for the report's appendix**: the node graph does **not** carry
this label — `label` is `null` on these nodes, only `number` and `title`. So the label is
either read from the article HTML `title-label` span, or derived by the now-verified rule
`T<n>` → "Table *n*", `ILT<n>` → "Recommendation Table *n*". Derivation is safe; the
appendix will spot-check it against the HTML rather than trust it wholesale.

The report cites them as:

> **"2025 ESC/EACTS VHD Guidelines, Recommendation Table 4 — 'Recommendations on
> indications for intervention in symptomatic and asymptomatic severe aortic stenosis, and
> recommended mode of intervention'"**

**Figures.** `fig_ehaf194-f9` → **"Figure 9 — 'Factors to be considered when selecting the
mode of intervention for aortic stenosis'"**, with `figure_type` recorded
(`algorithm` / `diagram` / `composite`). Figure captions carry real content — abbreviations,
footnotes, and cross-references to the tables that define thresholds — so the report quotes
them rather than paraphrasing.

**Class and level.** Recorded as two separate fields, copied from the printed cells, never
reconstructed from prose. In the `ILT` tables these are columns, so extraction is exact.

---

## 7. What the report will say about risk meaning vs recommended action

Per your ruling, these are kept apart throughout, because they answer different questions:

- **What the score means** — the risk stratification. Which bands exist, what cut-off
  defines each, what outcome and horizon the number predicts, and whether the guideline
  publishes categories at all. This is a property of the score.
- **What action follows** — the recommendation, its class and level, and the threshold it is
  conditioned on (if any). This is a property of the guideline's treatment rule, and may not
  exist for a given score.

The report presents these as separate columns per calculator, and will explicitly flag the
cases where the current code blurs them — most sharply `euroscore_ii`, where the payload's
only class/level string belongs to a different recommendation than the action it sits next
to.

---

## 8. Report structure

```
§A Summary table — 33 rows: calculator | episode | category | grounded? | class/level | action?
§B Grounded and correct            — node says what the code claims
§C Grounded but mis-cited          — right guideline, wrong node / wrong column / wrong class-level
§D Not grounded, and cannot be     — no ESC presence; what the score is grounded in instead
§E Not grounded, but can be        — ESC text exists that the code does not use  ← the recovery list
§F Tool endorsement only           — ESC recommends the score, no action keys to its value
§G Per-calculator detail           — one subsection each: mentions, verbatim quotes,
                                     aliases searched, verdict, and what should change later
§H Citation appendix               — episode short titles (42 rows, hand-reviewed) and
                                     resolved node labels for every node cited
```

§E and §F are the sections that carry the most value: §E is what the calculators are
missing, §F is where the honest answer is "the guideline does not attach an action to this
number" — which today looks identical to "nobody checked."

---

## 9. Decisions, as resolved in review

| | Ruling |
|---|---|
| **Tool endorsement as a category** | Kept as a first-class category in the report (§4). Explained in plain language rather than as a code. |
| **`euroscore_ii`'s superseded thresholds** | **Do not conclude from the change table.** Research the score's standing across the whole 2025 guideline — body text, recommendation tables, figures, footnotes — and report what is found. The change table may reflect a re-expression around age while the score remains in use. |
| **`ILT` labelling** | Resolved from the publisher HTML: `ILT` = **Recommendation Table**, `T` = **Table** (602 vs 580 printed labels corpus-wide). `number` collides across the two families, so the words carry the disambiguation. |
| **Risk meaning vs action** | Kept separate throughout (§7). |
| **Output** | Report only. No build artifact, no CI check, no data model. |
| **Aliases** | Recorded per calculator in §G; "not found" claims are scoped to the recorded list (§5). |

---

## 10. Sequencing and effort

1. **Index pass** — resolve the 42 episode short titles and every cited node id to a label.
   Small, and it immediately exposes the two calculators whose `bands` field holds a
   citation string rather than a node id.
2. **Mining pass** — Steps A–D per calculator. Parallelisable: 33 independent tasks, no
   shared state. Batch by episode where several calculators share one guideline
   (`ehaf194`, `ehz405`, `ehac237`, `ehad194`, `ehae176`, `ehab484`, `ehag100`), because one
   careful read of a recommendation table serves several, and shared tables are where
   inconsistencies between calculators surface.
3. **Report assembly** — §A–§H.

Start with `euroscore_ii` end-to-end as the calibration run: it exercises the change-table
problem, the footnote question, the figure question and the class/level mismatch, so it
settles the report's format before 32 more calculators are processed against it.

**Done — 2026-10-14.** Output: `docs/audit/esc-grounding/euroscore_ii.md`. It settled the
format and forced the four method refinements in §4 and the footnote-retrieval correction in
§3 (footnotes are in the node but not in the search index). Verdict on the calculator: the
`<4%` low-risk floor is **live and correctly grounded**, but cited to the wrong node (it is
footnote ᴅ of Recommendation Table 4, not Table 4); the `>8%` high floor and the "TAVI is
recommended" action are **2021 text**, absent from the declared 2025 guideline; and the
intermediate 4–8% band is **published nowhere for EuroSCORE II** in the whole corpus.

---

## 11. What the report enables, but does not do

The findings will make clear which calculators need new actions, which need `actions: null`
with a stated reason, and what a future class/level field would have to hold. That is
follow-on work, specified only after the report exists — adding the field before knowing
which actions survive this audit would just encode the current mistakes in a tidier type.
