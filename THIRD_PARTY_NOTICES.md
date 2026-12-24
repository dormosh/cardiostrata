# Third-party notices and instrument rights

Read this before you publish, embed, sell or clinically deploy anything from this
repository. It is a record of what primary sources say about the material this project
holds, gathered on 2026-12-24. It is not legal advice, and nothing here grants rights
you do not already have.

## What the MIT licence covers, and what it cannot

`LICENSE` (MIT) covers **this project's own work**: the calculator modules, the envelope
contract, the tests, the scripts, and the documentation this project wrote. It does not
cover:

- **the instruments** — a score's coefficients, cut-offs, band definitions and name,
  which were published by other authors, sometimes in articles that are not open access,
  and sometimes under a registered trademark;
- **ESC guideline material** — the tables, figures and sentences this project cites and
  quotes in order to ground its claims;
- **the ESC node-graph corpus index** — node identifiers, printed labels, section paths
  and DOIs — which this repository no longer carries at all.

An MIT notice on this repository grants you rights over the code. It grants you nothing
over QRISK®, EuroSCORE II, PREVENT™, SCORE2 or the text of an ESC guideline, and a
downstream licence you cannot grant is one this project could never have given you.

## The one sentence that shapes most of this repository

The ESC's copyright page states:

> "The content of ESC guidelines has been published for personal and educational use
> only. No commercial use is authorised. No part of the ESC Clinical Practice Guidelines
> may be translated or reproduced in any form without written permission from the ESC."

<https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright>

The ESC additionally operates a separate licensing framework for digital, AI and
clinical-decision-support integration, and states that a project licensed for
non-commercial use requires prior written authorisation before commercialisation.

**30 of the 33 calculators here declare an ESC guideline edition** (`guideline.episode`)
and cite that guideline's tables and figures in every payload they emit. For those
modules the ESC sentence above applies to the guideline material they reference, on top
of whatever the instrument's own authors say. The three that do not are
`framingham_hard_chd`, `prevent_cvd_base10y` and `qrisk3`, whose instruments come from
FHS, the AHA and the QRISK team respectively — each with its own terms below.

This project's position, until 2026-12-24: the guideline material it held was the
**shortest attributed quotation that settles a specific audit finding**, plus the corpus
**index** rows for the 100 nodes it actually cited — a 42 KB subset of a 19,823-row
index, with the full index kept local. Even that has now been taken out of the
published tree; the quotations survive only in git history at tag `v0.3.0`
(`git ls-tree -r --name-only v0.3.0 -- docs`), and the claims they supported are pinned
by tests instead. If your use is commercial, product-embedded, or a redistribution of
ESC material beyond a citation, ask the ESC first.

## Trademarks

`QRISK®` (University of Nottingham and EMIS), `EuroSCORE` and `EuroSCORE II` (Royal
Papworth Hospital NHS Foundation Trust), `HeartScore®` (ESC), `PREVENT™` (American Heart
Association), `SCORE2`/`SCORE2-OP` (ESC). They are named here descriptively, to identify
the instruments this code implements. Naming a trademark is not use as a trademark, and
this project claims no affiliation with, or endorsement by, any of these bodies. Do not
market a derivative as "the QRISK3 calculator" or "the EuroSCORE II calculator".

## Instrument terms, per module

Maintained from `cardioriskmcp/core/usage_terms.py`, which is the same data
`list_calculators` and `get_calculator_schema` return as `usage_terms`. Grouped worst
first. `tests/test_publishable_repo.py` parses this table row by row and fails on any
field that disagrees with the module, so the table cannot drift quietly; edit the module
first, then the row.

<!-- BEGIN instrument-terms -->
| module | instrument status | rights holder | trademark | ESC guideline terms apply? | source | accessed |
|---|---|---|---|---|---|---|
| `cha2ds2_va` | licence_required | ESC (the sex-neutral CHA2DS2-VA redefinition exists only in the 2024 AF guideline) | — | yes | [source](https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright) | 2026-12-24 |
| `euroscore_ii` | licence_required | Royal Papworth Hospital NHS Foundation Trust | `EuroSCORE II` | yes | [source](https://www.euroscore.org/index.php?id=17) | 2026-12-24 |
| `hcm_risk_scd` | licence_required | ESC Working Group on Myocardial and Pericardial Diseases | `HeartScore` | yes | [source](https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright) | 2026-12-24 |
| `pah_risk_3strata` | licence_required | ESC/ERS (Table 16 strata); the SPAHR mortality floors from a separate publication | — | yes | [source](https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright) | 2026-12-24 |
| `pah_risk_4strata` | licence_required | ESC/ERS (Table 18 thresholds); COMPERA 2.0 derivation (ERS) | — | yes | [source](https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright) | 2026-12-24 |
| `prevent_cvd_base10y` | licence_required | American Heart Association (PREVENT™) | `PREVENT` | no | [source](https://www.heart.org/en/clinical-pharmacology/prevent) | 2026-12-24 |
| `qrisk3` | licence_required | QRISK® jointly held by the University of Nottingham and EMIS; site and risk engine © Endeavour Predict CIC | `QRISK` | no | [source](https://www.qrisk.org/) | 2026-12-24 |
| `score2` | licence_required | ESC Cardiovascular Risk Collaboration; SCORE charts are an ESC product | `SCORE2` | yes | [source](https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright) | 2026-12-24 |
| `score2_diabetes` | licence_required | ESC Cardiovascular Risk Collaboration / authors (model paper CC BY-NC 4.0) | `SCORE2` | yes | [source](https://doi.org/10.1093/eurheartj/ehad260) | 2026-12-24 |
| `score2_op` | licence_required | ESC Cardiovascular Risk Collaboration | `SCORE2-OP` | yes | [source](https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright) | 2026-12-24 |
| `grace2` | ask_first | University of Edinburgh and University of Massachusetts Chan Medical School | — | yes | [source](https://www.gracescore.org/) | 2026-12-24 |
| `life_hf` | ask_first | Wiley / European Journal of Heart Failure (EJHF 2023;25:1962-75) | — | yes | [source](https://doi.org/10.1002/ejhf.3028) | 2026-12-24 |
| `lmna_risk_vta` | ask_first | LMNA-risk VTA authors / French registry (official calculator lmna-risk-vta.fr) | — | yes | [source](https://lmna-risk-vta.fr/) | 2026-12-24 |
| `pln_risk` | ask_first | PLN risk model authors (hosted as a Shiny calculator) | — | yes | [source](https://plnriskcalculator.shinyapps.io/) | 2026-12-24 |
| `reveal2` | ask_first | REVEAL investigators (Chest 2019;156(2):323-337); calculators hosted by the PAH Initiative | — | yes | [source](https://doi.org/10.1016/j.chest.2019.02.003) | 2026-12-24 |
| `reveal2_lite` | ask_first | REVEAL investigators (Chest 2021;159(1):337-346, PMC7462639) | — | yes | [source](https://pmc.ncbi.nlm.nih.gov/articles/PMC7462639/) | 2026-12-24 |
| `smart2` | ask_first | SMART2 authors / UMC Utrecht; hosted calculators by U-Prevent (ORTEC B.V.) | — | yes | [source](https://u-prevent.com/) | 2026-12-24 |
| `framingham_hard_chd` | attribution_only | Framingham Heart Study (NHLBI/NIH and Boston University) | — | no | [source](https://www.framinghamheartstudy.org/fhs-for-researchers/policies-and-procedures/framingham-risk-score-policy) | 2026-12-24 |
| `score2_hf` | attribution_only | ESC Cardiovascular Risk Collaboration (article) | — | yes | [source](https://doi.org/10.1093/eurheartj/ehaf302) | 2026-12-24 |
| `cha2ds2_vasc` | no_terms_found | Derivation: Chest 2010;137:263-72 (PMID 19762550), not open access | — | yes | [source](https://doi.org/10.1378/chest.09-1584) | 2026-12-24 |
| `dapt` | no_terms_found | DAPT-score derivation paper not resolved on the access date | — | yes | [source](https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright) | 2026-12-24 |
| `duke_treadmill` | no_terms_found | DTS derivation (Hayes 1994) not resolved on the access date | — | yes | [source](https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright) | 2026-12-24 |
| `geneva` | no_terms_found | Revised Geneva rule; the derivation article named by the module was not resolved | — | yes | [source](https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright) | 2026-12-24 |
| `has_bled` | no_terms_found | Derivation: Chest 2010;138:1093-1100 (PMID 20299623), not open access | — | yes | [source](https://doi.org/10.1378/chest.09-2754) | 2026-12-24 |
| `khorana` | no_terms_found | Derivation: Blood 2008;111(10):4902-4907 (PMID 18216292); permissions via ASH | — | yes | [source](https://doi.org/10.1182/blood-2007-10-116327) | 2026-12-24 |
| `life_preserved` | no_terms_found | ESC Cardiovascular Risk Collaboration (article listed open access in PMC) | — | yes | [source](https://pmc.ncbi.nlm.nih.gov/articles/PMC13549728/) | 2026-12-24 |
| `lqts_diagnostic_score` | no_terms_found | Derivation: Circulation 1993;88:782-4 (PMID 8339437), not open access | — | yes | [source](https://doi.org/10.1161/01.CIR.88.3.782) | 2026-12-24 |
| `pesi` | no_terms_found | Derivation: Celli BR et al., N Engl J Med 2004;350:2256-63 | — | yes | [source](https://doi.org/10.1056/NEJMoa032899) | 2026-12-24 |
| `precise_dapt` | no_terms_found | Derivation: Lancet 2017;389:1025-34 (PMID 28290994), not open access | — | yes | [source](https://doi.org/10.1016/S0140-6736(17)30146-9) | 2026-12-24 |
| `rcri` | no_terms_found | Derivation: Lee TH et al., JAMA 1999;282(17):1583-90 (PMID 10553790) | — | yes | [source](https://doi.org/10.1001/jama.282.17.1583) | 2026-12-24 |
| `smart` | no_terms_found | SMART derivation paper not resolved on the access date | — | yes | [source](https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright) | 2026-12-24 |
| `smart2_hf` | no_terms_found | ESC Cardiovascular Risk Collaboration (article listed open access in PMC) | — | yes | [source](https://pmc.ncbi.nlm.nih.gov/articles/PMC13549727/) | 2026-12-24 |
| `spesi` | no_terms_found | Derivation: Jiménez D et al., Arch Intern Med 2010 (PMID 20421555) | — | yes | [source](https://doi.org/10.1001/archinternmed.2010.199) | 2026-12-24 |
<!-- END instrument-terms -->

Per-module `note` text — the sentence each source actually said — is in
`core/usage_terms.py` and in the API response. If a status there says
`no_terms_found`, that is a report of a search, not a legal conclusion.

## Files this repository does not redistribute

These artifacts are useful evidence and not ours to publish, so they are gitignored and
kept out of every release. The first two remain on the author's disk as working material;
the third left the repository entirely in the 2026-12-24 layout change and is recoverable
from tag `v0.3.0`. The checksums and DOIs below let anyone fetch the source and confirm
what the modules were built against.

| file | what it is | why it is not shipped | how to verify the claim instead |
|---|---|---|---|
| `docs/ejhf3028-sup-0001-supinfo1.docx` | LIFE-HF supplementary material (lifetables behind `life_hf`) | EJHF 2023;25:1962-75 is **not open access** (Europe PMC `isOpenAccess=N`); Wiley permission would be needed | `doi:10.1002/ejhf.3028`, PMID 37691140 — `cardioriskmcp/calculators/life_hf.py` names the supplement and the tables it copies. One derived artifact **is** tracked: `tests/fixtures/life_hf_s12.json`, the 660 baseline-survival values transcribed mechanically from that supplement, which `TestTableS12BaselineSurvivals` compares against the module. If Wiley objects to any redistribution, that fixture is the file to remove first, and the test with it |
| `docs/SCORE2-HF_calculator.xlsm` | the published SCORE2-HF workbook, used to check the module's arithmetic byte-for-byte | origin not established; ESC copyright materials may not be reproduced without written permission | md5 `2667a503e50ce8cea51a2cae8aa30866`, recorded in `cardioriskmcp/calculators/score2_hf.py` and in the 0.3.0 changelog; the article itself is CC BY 4.0 |
| the ESC node-graph index (`nodes.jsonl`, 19,823 rows; its 100-row cited subset; `PROVENANCE.md`) | the machine-readable index of the ESC guideline articles this project was grounded against | size, and ESC-derived `title`/`path_string` content beyond what this project cites; the whole `docs/` tree was removed from the published repository on 2026-12-24 | `git show v0.3.0:docs/audit/esc-index/PROVENANCE.md` lists the 42 source articles with DOIs and the digest of the snapshot that was read; `cardioriskmcp/core/citation_index.py` is the artifact derived from it, and the payload's `corpus_stamp` (`esc-index/ed4c6b298d`) names it |

## What to do before shipping this publicly or commercially

1. **Decide the ESC question.** Personal/educational and non-commercial academic use is
   the case the ESC sentence permits; anything else — a product, a service, a paid
   deployment, a redistribution of the audit quotations at scale — goes through the ESC
   licensing form, and reproducing guideline tables is separately handled by Oxford
   University Press (`Journals.Permissions@oup.com`).
2. **Clear the four named-instrument holders.** QRISK (Endeavour Predict CIC /
   Nottingham / EMIS), Royal Papworth (EuroSCORE II, explicitly no commercial use), AHA
   (PREVENT — requires their attribution, version notice and disclaimer in all
   public-facing material, and forbids direct monetisation), and U-Prevent (SMART2
   hosting terms, unreadable on the access date).
3. **Ask the seven `ask_first` owners** — GRACE 2.0 (terms PDF unreachable), LMNA-risk
   VTA (no terms at all), PLN risk, REVEAL 2.0, REVEAL Lite 2 (time-limited COVID grant),
   LIFE-HF (Wiley/EJHF supplement), and the ESC CVD Risk Collaboration for the SCORE2
   family papers that are not open access.
4. **Keep attributions exact.** Correct attribution is a condition of every licence that
   permits reuse, which is why the 2026-12-24 rights pass fixed two wrong ones in the
   code: `khorana` now cites *Blood* 2008;111(10):4902-4907 (PMID 18216292) rather than a
   JCO article, and `hcm_risk_scd` cites O'Mahony et al., *Eur Heart J*
   2014;35(30):2010-2020 (PMID 24126876) rather than a different author and journal.
5. **Say what this is not.** The scores are decision support, not diagnosis; several
   modules band on schemes no ESC ladder publishes (HAS-BLED, GRACE 2.0, LQTS, EuroSCORE
   II), and each result carries that as a warning. Keep the payload's `warnings`,
   `guideline.edition` and `provenance` in any UI you build on top.

## A medical note, because the licence is not the only limit

Nothing here is a medical device and nothing here has been clinically validated as a
product. The numbers are re-implementations of published equations, checked against the
published worked examples and against guideline tables, and the tests that encode those
checks are in `tests/`; the audit reports that recorded the guideline-side evidence are in
git history at tag `v0.3.0`. A calculation is one input to a clinician's judgement. The
scores are also population instruments that do not apply to everyone: each module states
its population in `description`, its inputs are range-bounded in the schema, and the
payload warns when a caller is outside the range a guideline studied.
