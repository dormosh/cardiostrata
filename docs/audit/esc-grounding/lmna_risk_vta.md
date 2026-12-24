# Grounding audit — `lmna_risk_vta`
**Declared episode**: `ehad194` (2023 ESC cardiomyopathies) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehad194-T21"
bands="Wahbi et al. Development and Validation of a New Risk Prediction Score for Life-Threatening
       Ventricular Tachyarrhythmias in Laminopathies. Circulation. 2019 Jul 23;140(4):293-302."
recommendation="tbl_ehad194-ILT26 (Class IIa, Level C): an ICD should be considered in patients with
       NDLVC with a genotype associated with high SCD risk and LVEF >35% in the presence of
       additional risk factors (see Table 21); …"
measure vta_risk_5y  precision=2
  BandLadder: low/None · intermediate/5.0 · high/15.01
  actions = None
```

## 2. Aliases searched
`LMNA`, `LMNA-risk VTA`, `laminopathy`, `lmna-risk-vta.fr`, `non-dilated left ventricular cardiomyopathy`, `NDLVC`, `ICD primary prevention`, `5-year risk threshold`.

## 3. Mentions found

**(a) §7.3.5, `chk_074_02_2ac60757` — TOOL ENDORSEMENT WITH AN ACTION, and an uncited figure.**
> "For some high-risk genotypes (e.g. **LMNA [https://lmna-risk-vta.fr]**), gene-specific (or, in the case of the PLN p.Arg14del variant, variant-specific …) risk-prediction scores have been developed that consider genotype characteristics and additional phenotypic features. **Where such scores are available, they should be used to guide primary prevention ICD implantation (`ehad194-F12`).**"

The guideline names the calculator **by URL** and instructs that it be used — but the action is conditioned on *having the score*, not on its value. It points to **Figure 12**, which this module never cites.

**(b) §7.2.5, `chk_068_05_0e064e24` — ESC discusses LMNA numeric thresholds, and they are not the code's.**
> "Although the 2022 ESC Guidelines … have suggested a higher threshold of **10% risk at 5 years** to guide primary prevention ICD implantation in patients with DCM and LMNA variants, this Task Force recommends shared decision-making… In support of this, a recent study validating the **LMNA-risk VTA calculator overestimated arrhythmic risk when using ≥7% predicted 5-year risk as threshold** (specificity 26%, C-statistic 0.85), despite a high sensitivity."

**(c) `tbl_ehad194-T21` — "High-risk genotypes and associated predictors of sudden cardiac death"** (§7.3.1). Supports the definition slot.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehad194` | **Correct** | named twice, with its URL |
| `definition=tbl_ehad194-T21` | **Plausible** | Table 21 covers high-risk genotypes; the *naming* sentence is §7.3.5, not T21 |
| `bands="Wahbi et al. …Circulation. 2019…"` | **INVALID — not a node id** | a PubMed citation placed in a node-id field. Phase 0 gate: unresolvable. The band ladder therefore names **no ESC source at all** |
| ladder `5.0` / `15.01` | **NOT GROUNDED in ESC** | no `ehad194` node prints LMNA-risk VTA category boundaries. The numbers ESC actually discusses are **10%** (2022 VA guideline) and **≥7%** (validation study, criticised for overestimating) — neither is 5.0 or 15.01 |
| `recommendation=tbl_ehad194-ILT26 (Class IIa, Level C)` | **Correct as a class/level for the genotype-based ICD rule** | but that recommendation is conditioned on *genotype + LVEF >35% + additional risk factors*, **not on a LMNA-risk VTA value** |
| `actions = None` | **Correct outcome, under-explained** | no ESC action is conditioned on this score's value. The reason is a finding, not an absence |
| missing citation | **Gap** | §7.3.5's "should be used to guide primary prevention ICD implantation (**Figure 12**)" is the strongest ESC statement about this score and is uncited |

## 5. Risk meaning vs recommended action
**Meaning.** LMNA-risk VTA predicts 5-year risk of life-threatening ventricular tachyarrhythmia in laminopathy patients. ESC names it as an available gene-specific score. **ESC publishes no strata for it**, and §7.2.5 actively questions threshold-based use, reporting that a ≥7% cut-off overestimated risk (specificity 26%).

**Action.** ESC's action ("ICD should be considered", Class IIa Level C via ILT26) keys on genotype, LVEF and risk factors — not on the score. The instruction to *use the score* is itself a recommendation, but it is not value-conditioned.

## 6. Recommendations (not implemented)
1. **Fix the invalid `bands` field.** Either cite the node that prints the strata (none exists) or set `bands=None` and record the ladder's provenance as external, as `reveal2_lite` does.
2. Cite §7.3.5 and **Figure 12** — the guideline's actual instruction about this score.
3. Record the §7.2.5 threshold critique (10% / ≥7%, overestimation) as a limitation. It bears directly on whether any band should be published at all.
4. Classify this calculator as **tool endorsement only**: ESC tells clinicians to use it, and attaches no action to its value.

## 7. Search trail
Searches across `ehad194` for the score name, URL, laminopathy, NDLVC and ICD thresholds; `tbl_ehad194-T21` identified by title; Phase 0 gate confirms the `bands` string resolves to no node. **Negative:** no `ehad194` node prints LMNA-risk VTA category boundaries or an action conditioned on its value.
