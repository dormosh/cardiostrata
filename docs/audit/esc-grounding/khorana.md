# Grounding audit — `khorana`
**Declared episode**: `ehac244` (2022 ESC cardio-oncology) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
bands: not declared
recommendation="chk_072_07_856b54d0 (apixaban thromboprophylaxis supported at Khorana >= 2;
   no recommendation class assigned to the score itself)"
primary_publication="Khorana AA, et al. Development of a predictive model for thrombosis in cancer
   patients. J Clin Oncol…"
measure vte_risk_points  BandLadder: low/None · intermediate/1 · high/3
  Action(at_least=2, "consider thromboprophylaxis with apixaban 2.5 mg twice daily",
         source="chk_072_07_856b54d0")
measure estimated_vte_risk_2.5m  NOT_APPLICABLE (audit carries the published range)
```

## 2. Aliases searched
`Khorana`, `Khorana score`, `VTE`, `venous thromboembolism`, `apixaban`, `cancer-associated thrombosis`, `thromboprophylaxis`.

## 3. Mentions found

**(a) §6.6.4, `chk_072_07_856b54d0` — ACTION AT A THRESHOLD.**
> "…prevention of VTE in **high-risk** ambulatory patients receiving systemic cancer therapy (**Khorana score ≥ 2**). Over a follow-up period of 180 days, **apixaban (2.5 mg twice a day)** therapy resulted in a significantly lower rate of VTE, although the rate of major bleeding episodes was higher than with placebo."

**Citation-precision problem:** this chunk is a **sentence fragment** — it begins mid-sentence. The subject of the sentence (the recommendation being discussed, and any class/level attached to it) lives in the preceding sibling `chk_072_06_e8525f19`, which the module does not cite.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `recommendation=chk_072_07_856b54d0` | **Right threshold, wrong node boundary** | the ≥2 threshold and the apixaban regimen are in this chunk, but the chunk is a fragment whose governing clause is in the previous sibling |
| `Action(at_least=2, "consider thromboprophylaxis with apixaban 2.5 mg twice daily")` | **FULLY GROUNDED** | "Khorana score ≥ 2" + "apixaban (2.5 mg twice a day)" both printed; `at_least=2` exact |
| ladder `intermediate/1` · `high/3` | **CONTRADICTS the cited text** | ESC calls **≥2** "high-risk". The code puts *high* at ≥3 and treats 1–2 as intermediate — so a patient at exactly 2, the population the guideline and the trials actually address, is banded **intermediate** while simultaneously receiving the "consider thromboprophylaxis" action. Band and action disagree with each other and with the guideline |
| `bands` not declared | **Correct** | no node prints Khorana category tables |
| "no recommendation class assigned to the score itself" | **Plausible, unverified** | the fragment boundary means the class, if any, is outside the cited node. Needs one more step to confirm |
| `estimated_vte_risk_2.5m` NOT_APPLICABLE + range in audit | **Correct** | consistent with the guideline reporting a 180-day (≈6-month) horizon rather than a point estimate at 2.5 months |

## 5. Risk meaning vs recommended action
**Meaning.** The Khorana score predicts ambulatory cancer-associated VTE. ESC's only published boundary is **≥2 = high risk**. No strata table exists in the corpus.

**Action.** Thromboprophylaxis with apixaban 2.5 mg twice daily is supported at ≥2, on CARAVAGGIO/ADAM-VTE evidence, with the explicit trade-off that major bleeding was higher than placebo.

## 6. Recommendations (not implemented)
1. **Fix the band/action contradiction.** Either move `high` to `at_least=2` to match ESC's "high-risk ≥2", or state that the 1/3 rungs are external. As declared, a Khorana-2 patient is labelled intermediate while being handed the high-risk action.
2. Cite `chk_072_06_e8525f19` alongside the fragment, or the recommendation table, so the class/level question can be settled.
3. Surface the bleeding trade-off — the guideline states it in the same sentence as the benefit.

## 7. Search trail
`get_node` on `chk_072_07_856b54d0` (full text; fragment boundary identified via `prev_sibling`). Negative: no Khorana strata table, no class/level inside the cited node.
