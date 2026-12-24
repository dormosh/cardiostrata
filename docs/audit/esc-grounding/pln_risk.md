# Grounding audit — `pln_risk`
**Declared episode**: `ehad194` (2023 ESC cardiomyopathies) · **Audited**: 2026-10-14
Shares its evidence base with `lmna_risk_vta`; see that file for the §7.3.5 and §7.2.5 quotations.

## 1. What the calculator declares
```
definition="tbl_ehad194-T21"
bands="Verstraelen TE, et al. Prediction of ventricular arrhythmia in phospholamban p.Arg14del
       mutation carriers - reaching the frontiers of individual risk prediction. Eur Heart J.
       2021;42:2047-2059."
recommendation="tbl_ehad194-ILT26 (Class IIa, Level C): an ICD should be considered in patients with
       NDLVC with a genotype associated with high SCD risk and LVEF >35% …"
measure arrhythmic_event_risk_5y  precision=2
  BandLadder: low/None · intermediate/5.0 · high/15.01
  actions = None
```

## 2. Aliases searched
`PLN`, `phospholamban`, `p.Arg14del`, `plnriskcalculator`, `variant-specific risk`, `arrhythmic event`.

## 3. Mentions found

**(a) §7.3.5, `chk_074_02_2ac60757` — TOOL ENDORSEMENT WITH AN ACTION.**
> "For some high-risk genotypes (e.g. LMNA …), gene-specific (**or, in the case of the PLN p.Arg14del variant, variant-specific [https://plnriskcalculator.shinyapps.io/final_shiny]**) risk-prediction scores have been developed… **Where such scores are available, they should be used to guide primary prevention ICD implantation (`ehad194-F12`).**"

ESC names the PLN calculator **by URL** and calls it *variant-specific* — a distinction the guideline draws deliberately, since PLN is the only variant-level score among the genotype-level ones.

**(b) §7.3.5, `chk_074_02` lead-in — why a gene-specific score exists.**
> "…patients harbouring variants in **PLN**, TMEM43, DES, DSP, LMNA, FLNC (truncating variants), and RBM20 [have] a substantially higher rate of major arrhythmic events than other causes **regardless of LVEF**."

**(c) `tbl_ehad194-T21` — "High-risk genotypes and associated predictors of sudden cardiac death"** (§7.3.1).

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehad194` | **Correct** | named with its URL in §7.3.5 |
| `definition=tbl_ehad194-T21` | **Plausible** | Table 21 covers high-risk genotypes; the naming sentence is §7.3.5 |
| `bands="Verstraelen TE, et al. …Eur Heart J. 2021…"` | **INVALID — not a node id** | PubMed citation in a node-id field; unresolvable in the Phase 0 gate. The ladder names no ESC source |
| ladder `5.0` / `15.01` | **NOT GROUNDED in ESC** | identical floors to `lmna_risk_vta`, which is itself a flag: two different instruments from two different papers carrying the same published strata suggests the floors were copied rather than sourced. No `ehad194` node prints PLN boundaries |
| `recommendation=tbl_ehad194-ILT26 (Class IIa, Level C)` | **Correct for the genotype rule**, not conditioned on a PLN value | ILT26 keys on genotype + LVEF >35% + additional risk factors |
| `actions = None` | **Correct outcome, under-explained** | no ESC action conditioned on this score's value |
| missing citation | **Gap** | §7.3.5's instruction and **Figure 12** are uncited |

## 5. Risk meaning vs recommended action
**Meaning.** The PLN risk model predicts 5-year arrhythmic event risk in PLN p.Arg14del carriers. ESC treats it as the variant-specific score in a genotype-level field, and states that PLN carriers have elevated arrhythmic risk **regardless of LVEF** — which is itself a stratification claim independent of the calculator. **ESC publishes no strata for the score.**

**Action.** ESC's Class IIa Level C ICD recommendation keys on genotype, LVEF and risk factors, not on a PLN score value.

## 6. Recommendations (not implemented)
1. **Fix the invalid `bands` field** — same defect as `lmna_risk_vta`.
2. Investigate the **identical 5.0 / 15.01 floors across two unrelated instruments**. If neither is ESC-sourced, the coincidence is evidence of copy-paste rather than two independent publications agreeing.
3. Cite §7.3.5 and Figure 12; record the "regardless of LVEF" statement as ESC's own risk claim about PLN carriers.
4. Classify as **tool endorsement only**.

## 7. Search trail
Searches across `ehad194` for PLN, phospholamban, p.Arg14del and the calculator URL; Phase 0 gate confirms the `bands` string resolves to no node. **Negative:** no PLN strata, class/level, or value-conditioned action anywhere in the corpus.
