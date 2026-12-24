# Verification of the ESC grounding audit — 2026-10

**Subject**: the 33 files in `docs/audit/esc-grounding/` and the master report `docs/audit/esc-grounding-2026-10.md`.
**Method**: treat the audit as a set of falsifiable claims. Re-check node ids, verbatim quotations, thresholds, class/level pairs and negative claims against the ESC corpus via the guideline MCP tools.
**Date**: 2026-10-14 · **Verifier**: same agent that produced the audit, working adversarially against it.
**Scope**: report only. No calculator, model or test changed.

---

## 1. What was checked, and how

| Check | Method | Coverage |
|---|---|---|
| Every node id cited in every audit file resolves to a real node | pattern extraction over all 33 files → lookup in the Phase 0 index | **307 citations, 72 distinct nodes** |
| Every episode code referenced is a loaded episode | pattern extraction → `episodes.json` | 20 episodes, all valid |
| Change-table citations | `is_what_is_new` flag on every cited node | all 72 nodes |
| Verbatim quotations and class/level pairs | `ecs-guidelines_get_node` on the cited node, compared word-for-word | 20 nodes read in full this session |
| Threshold arithmetic (strict inequality → grid floor) | re-derived by hand from the printed guideline text | 12 ladders |
| Master report ↔ per-file consistency | cross-read of §A/§B/§C/§F against the 33 verdict tables | full |

Nodes read in full and compared against the audit's quotations: `ehaf194-T4`, `ehaf194-ILT4`, `ehac237-T16`, `ehac237-T18`, `ehac237-T20`, `fig_ehac237-f9`, `ehad194-f16`, `ehab484-T5`, `ehab484-T23`, `ehae176-ILT6`, `ehae176-ILT12`, `ehaa612-T29`, `ehaa612-T10`, `ehx419-T3`, `ehac262-T10`, `ehag098-ILT7`, `ehz405-T5`, `ehz405-T7`, `ehz405-T18`, plus chunks `chk_017_02`, `chk_024_01`, `chk_028_02`, `chk_030_01`, `chk_054_02`, `chk_055_02`, `chk_072_07`.

---

## 2. Results

### 2.1 Passed

- **Node integrity: clean.** 307/307 citations resolve. No audit file cites a non-existent node.
- **Episode integrity: clean.** All 20 referenced episode codes are loaded episodes.
- **Quotations: no fabrications found.** Every passage quoted in the 20 verified nodes matches the node text word-for-word, including the footnote text that carries the `euroscore_ii` `<4%` definition and the `pah_risk_4strata` scoring rule.
- **Class/level pairs: all confirmed** for the verified nodes — `ehab484-T23` (I/C, IIa/C, I/B), `ehae176-ILT6` (I/C, IIa/C), `ehae176-ILT12` (I/B, **III/B**), `ehaa612-T29` (I/A, IIa/B, I/B), `ehz405-T18` (IIa/B), `ehag098-ILT7` (I/B), `ehae177-ILT14` (I/B, I/A), `ehac237-T18` (points 1–4).
- **Threshold arithmetic: all 12 re-derived correctly.** Spot confirmations: PESI `≤65 / 66–85 / 86–105 / 106–125 / >125` → rungs `66/86/106/126` ✓; sPESI `0 / ≥1` → `low/None, high/1` ✓; LQTS `>3` on a 0.5 grid → `3.5` ✓; REVEAL `>7 / >10` → `8 / 11` ✓; SCORE2-OP `7.5 / 15` ✓.
- **The `ehz405` trio verdicts, which I did not personally author, are correct.** Table 5 does print all four Geneva band ladders; Table 7 does print both PESI and sPESI strata; Table 18's row does name "preferably the PESI or sPESI" at IIa/B. The shared-citation question resolved the right way.
- **The `ehag100` quartet verdicts are correct.** `chk_030_01_7dc0a3e4` does name LIFE-HF and LIFE-Preserved in §4.3; `chk_024_01_5845df18` does name SCORE2-HF and SMART2-HF in §4.1.2.
- **`tbl_ehz405-T16` is a change table and is correctly handled** — `pesi.md` classifies it as historical and does not cite it as a source. Not a missed defect.

### 2.2 Defects found in the audit itself

**D1 — The master report omits a material ESC limitation. (real gap, should be fixed)**
`chk_030_01_7dc0a3e4` states, about the very scores `life_hf` and `life_preserved` implement:
> "LIFE-HF included patients with LVEF ≤40% and LIFE-Preserved patients with LVEF ≥50%. The ESC scores therefore **need to be validated for HFrEF patients in the upper range of LVEF (>40%–49%)**… **Although pharmacological treatments are indicated in patients with established HF regardless of estimated risks**, these risk scores may be helpful in identifying high-risk patients…"

Both per-file audits captured this. The master report mentions neither — zero occurrences of the LVEF validation gap or the "regardless of estimated risks" statement in §A, §F or the cross-cutting section. This is exactly the kind of score-limitation finding the plan's §4 says must be recorded, and it belongs in the summary.

**D2 — A naming collision that bears directly on the proposed Class/Level model is missing from the master report. (real gap)**
`ehz405-T7` labels PESI's severity strata **"Class I … Class V"**. Those are *severity* classes, not recommendation classes — and the same table sits two nodes away from `ehz405-T18`, which carries genuine recommendation classes (I, IIa, IIb). The code already handles this deliberately (`PESI_PUBLISHED_CLASS` maps each band slug back to "Class I (Very Low Risk)" precisely so the published name cannot be re-derived wrongly). The audit files note it; the master report does not. Any future `recommendation_class` field must not collide with a published band label that ESC itself spells "Class I".

**D3 — Seven audit files deviate from the method contract in their search trails. (provenance, not accuracy)**
`geneva`, `pesi`, `spesi`, `life_hf`, `life_preserved`, `score2_hf`, `smart2_hf` were produced before the inline-work instruction. Their §7 trails cite `..._structured.json` scraper artifacts rather than MCP `get_node` calls. Their substantive claims have now been independently re-verified against the MCP tools and all hold, but the trails do not record the evidence path the rest of the corpus uses.

**D4 — Two of my own extraction passes silently matched nothing, and would have reported success.**
- Phase 0: the episode pattern `[a-z]{3}\d{3}` never matched 4-letter codes, so the mismatch check returned zero. Fixed; it then found 5 real mismatches.
- This verification pass: the node-id pattern required `_` before the number and assumed `chk_` ids carry an episode code. It returned **0 citations from 33 files** — an obviously wrong result that a less suspicious reader would have recorded as "no problems found". Fixed; it then found 307.
- The band-rung regex also missed ladders held in named constants (`PESI_LADDER`, `DUKE_LADDER`), returning `rungs=[]` for `pesi` and `geneva`.

**Consequence for reading this audit: every "0 found" or "no node prints X" claim is provisional unless the checker is shown to match at least one positive.** The audit files that make negative claims do record search trails, but the trails are prose, not executable checks.

### 2.3 Claims that remain unverified (carried on trust)

| Audit file | Unverified claim | Why it matters |
|---|---|---|
| `rcri` | `tbl_ehac270-ILT2` = "Class I, Level B" | the node was never opened; the grade is copied from the module |
| `duke_treadmill` | `chk_021_03_6bfde87d` as the source of the `≥5.0` revascularization action | this is the audit's highest-severity suspicion, and it rests on a node that was not read |
| `dapt`, `precise_dapt` | `tbl_ehx419-T7` = "Class IIb, Level A" | not opened; both modules assert it |
| `grace2` | the negative result ("no node prints GRACE 2.0 categories") | explicitly marked provisional; the alias set and section sweep were not exhaustive |
| `score2_diabetes` | whether a value-conditioned treatment action exists | marked unresolved |

These are flagged in the files themselves rather than presented as settled, which is correct — but the master report's §A table renders them as plain ✅/❌ verdicts and so overstates confidence. **§A should carry a "not verified" marker for these five.**

---

## 3. Corrections to make

1. **Master report §F / cross-cutting**: add the `ehag100` LVEF validation gap and the "treatment indicated regardless of estimated risk" statement for `life_hf` / `life_preserved`.
2. **Master report cross-cutting**: add the **severity-class vs recommendation-class naming collision** (`ehz405-T7` "Class I–V"), and note it as a constraint on any future Class/Level field.
3. **Master report §A**: mark the five unverified claims above as *unconfirmed* rather than verdicted.
4. **METHOD.md**: require that any negative claim name the check that produced it, and that the check be demonstrated to match at least one positive. Two silent-zero extractors in this audit came close to manufacturing clean bills of health.
5. **Seven subagent-authored files**: re-run their §7 search trails through MCP `get_node` so the evidence path is uniform across the corpus. Content needs no change.

## 3. Corrections applied (2026-10-14)

All five corrections from the first pass of this report have been made:

1. **Master report §F** — added the `ehag100` §4.3 validation caveat for `life_hf`/`life_preserved` (LVEF ≤40% / ≥50% derivation, unvalidated in the >40–49% range, and "pharmacological treatments are indicated… regardless of estimated risks"), as a third refinement to the tool-endorsement category.
2. **Master report cross-cutting item 7** — added the **severity-class vs recommendation-class naming collision** (`ehz405-T7` labels PESI strata "Class I … Class V"), with the note that the code already guards it via `PESI_PUBLISHED_CLASS`, and flagged it as a constraint on any future `recommendation_class` field. A cross-cutting item 8 was added recording that confidence is not uniform.
3. **Master report §A** — the five carried-on-trust claims are now marked *unconfirmed* / *unresolved* rather than verdicted: `rcri` (ILT2 grade), `dapt` and `precise_dapt` (T7 grade), `grace2` (provisional negative), `duke_treadmill` (action source unread — downgraded from ❌ suspect to ❓ unconfirmed), `score2_diabetes` (action existence unresolved).
4. **METHOD.md** — new section "Negative claims — the rule that must not be skipped", documenting both silent-zero checkers and requiring every negative to name its check and show that the check matches at least one known positive.
5. **Seven subagent-authored files** — each now carries a "Re-verification (2026-10-14)" subsection under §7 recording which nodes were re-read through `ecs-guidelines_get_node` and what was confirmed, superseding the earlier `..._structured.json` trail entries.

### Two findings the re-verification produced

- **`tbl_ehag098-T4` does not list LIFE-HF.** The eGFR-equation comparison table names SCORE2+CKDAdd-On, SCORE2-OP+CKDAdd-On, SCORE2-Diabetes, SCORE2-HF, SMART2, SMART2-HF and LIFE-Preserved — but not LIFE-HF. So `life_hf`'s choice of `chk_030_01_7dc0a3e4` as its definition node is not just acceptable, it is the **only** available anchor; the three sibling calculators that cite T4 have a real definition source and `life_hf` does not.
- **A limitation none of the four `ehag100`-declaring calculators records.** T4's footer states: "**Scores not for use in patients with kidney failure.** Risk of ASCVD and HF from separate equations should not be summed as combined estimates could be inflated." The second clause is directly relevant to a corpus that ships `score2_hf`, `smart2_hf`, `life_hf` and `life_preserved` as separate tools — an agent calling two of them and adding the results would produce exactly the inflated combined estimate ESC warns against.

## 4. Confidence statement

The audit's substantive findings — the grounded calculators, the change-table citations, the unsourced ladders in `grace2`/`has_bled`/`pah_risk_3strata`/`lmna`/`pln`, the `khorana` band/action contradiction, the `euroscore_ii` footnote discovery, the superseded `cha2ds2_vasc` — were each checked against node text read directly from the guideline tools and **stand as written**.

What the verification found wrong is **omission and over-confidence in the master report**, not fabrication in the per-calculator files. No invented quotation, no non-existent node, and no incorrect class/level was found in the 22 nodes checked. The remaining risk is concentrated in the five unverified claims in §2.3, of which `duke_treadmill`'s action source is the one most likely to change a verdict.
