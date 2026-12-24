# Grounding audit — `hcm_risk_scd`
**Declared episode**: `ehad194` (2023 ESC Guidelines for the management of cardiomyopathies) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="chk_062_13_d51a88dc"  bands="fig_ehad194-f16"
recommendation="fig_ehad194-f16 (Class IIb at 5-year risk >=4 to <6%; Class IIa at >=6%;
   Class I, Level B secondary prevention in tbl_ehad194-ILT23). No class is assigned to the
   score itself: Sec 7.1.5 maintains the recommendation to first estimate SCD risk using the
   HCM Risk-SCD tool as the first step in sudden death prevention in patients aged 16+"
measure scd_risk_5y  precision=2
  BandLadder: low/None · intermediate/4.0 · high/6.0
  Action(at_least=4.0, "ICD may be considered",   source="fig_ehad194-f16")
  Action(at_least=6.0, "ICD should be considered", source="fig_ehad194-f16")
```
Citations: `fig_ehad194-f16` = **Figure 16 — "Flow chart for implantation of an ICD in patients with hypertrophic cardiomyopathy"** (§7.1.5).

## 2. Aliases searched
`HCM Risk-SCD`, `HCM-risk`, `hypertrophic cardiomyopathy sudden cardiac death`, `ICD primary prevention`, `5-year risk`, `HCM Risk-Kids`, `PRIMaCY`.

## 3. Mentions found

**(a) Figure 16 — BAND SOURCE *and* ACTION AT A THRESHOLD. Prints the numbers.**
> **Low risk** (5-year risk **<4%**) — if ≥1 clinical risk factorsᵃ → **ICD (Class IIb)**
> **Intermediate risk** (5-year risk **≥4 to <6%**) → **ICD (Class IIb)**
> **High risk** (5-year risk **≥6%**) → **ICD (Class IIa)** *(shared decision making)*
> Secondary prevention: cardiac arrest due to VT/VF, or spontaneous sustained VT causing syncope/haemodynamic compromise, AND life expectancy ≥1 year → **ICD (Class I)**
> ᵃ "Clinical risk factors: extensive LGE (>15%) on CMR; LVEF <50%."

**(b) §7.1.5, `chk_062_14_73d388aa` — TOOL ENDORSEMENT.**
> "In this update, the Task Force **maintains the principle of risk estimation using the validated HCM Risk-SCD tool as the first step in sudden death prevention in patients aged 16 years or more**… This is in contrast to the 2020 AHA/ACC Guideline… in which the tool is considered an aid to a shared decision-making process."

Also names two paediatric alternatives the corpus does not implement: **HCM Risk-Kids** and **PRIMaCY**.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehad194` | **Correct** | §7.1.5 is the score's home section |
| `bands=fig_ehad194-f16` | **Correct — a figure is a legitimate band source here** | Figure 16 prints `<4%`, `≥4 to <6%`, `≥6%` verbatim |
| ladder `4.0` / `6.0` | **FULLY GROUNDED** | exact match to the figure's strata |
| `Action(4.0, "ICD may be considered")` | **Grounded, wording matches Class IIb** | figure: Intermediate → ICD (Class IIb) |
| `Action(6.0, "ICD should be considered")` | **Grounded, wording matches Class IIa** | figure: High → ICD (Class IIa) |
| `recommendation` prose about classes | **Accurate** | matches the figure; the ILT23 Class I secondary-prevention claim is consistent with the figure's secondary-prevention branch |
| class/level on actions | **Absent from payload** | IIb and IIa are printed in the source and could be carried |

**Not expressible:** the low-risk branch is conditional — Class IIb applies to low-risk patients **only if ≥1 clinical risk factors** (extensive LGE >15%, LVEF <50%). The envelope has no way to attach an action to a band plus a side condition, so a low-risk patient with those features gets no action at all.

## 5. Risk meaning vs recommended action
**Meaning.** HCM Risk-SCD estimates 5-year SCD risk as a percentage. ESC publishes three strata with explicit numeric boundaries (<4%, 4–<6%, ≥6%) and ties each to an ICD class. §7.1.5 also flags competing risks (heart failure, stroke, age, comorbidity, device complications) and calls for better decision aids.

**Action.** Directly conditioned on the score: Class IIb at ≥4%, Class IIa at ≥6%, with shared decision-making annotated on the high rung. This is the corpus's cleanest action-at-threshold chain.

## 6. Recommendations (not implemented)
1. Carry Class IIb / Class IIa on the two actions — both are printed in the cited figure.
2. Surface the low-risk conditional (≥1 clinical risk factors → IIb) at least as a note; today it is invisible.
3. Note the paediatric gap: the corpus endorses HCM Risk-Kids / PRIMaCY for <16s, and this calculator's domain is 16+.

## 7. Search trail
`get_node` on `fig_ehad194-f16` (full structured flow + footnotes); §7.1.5 chunks via search; searches for the score name and paediatric variants. Figure 16's `next_sibling` is `tbl_ehad194-ILT23`, confirming the secondary-prevention recommendation table sits adjacent to it.

## Status (2026-12-24)

Item 1 applied; item 2 applied in the module, not in the payload; item 3 not taken. Ladder and actions unmoved: `low/None · intermediate/4.0 · high/6.0`, both actions sourced to `fig_ehad194-f16`.

| §6 item | Now |
|---|---|
| 1. Carry Class IIb / Class IIa on the two actions | **Applied.** `clazz="IIb"` at `at_least=4.0` and `clazz="IIa"` at `at_least=6.0` are data on the actions, copied from the boxes of **Figure 16 of the 2023 ESC Guidelines for the management of cardiomyopathies**. `level` stays null: the figure prints a class with no level beside it, and a grade is never inferred from the surrounding table. `TestActionLadder::test_each_action_carries_the_class_the_flow_chart_prints` pins both. |
| 2. Surface the low-risk conditional (≥1 clinical risk factors → IIb) | **Applied in the code, not in the result.** The calculator docstring states it — "Low risk (<4%): no ICD action from the score alone; the flow chart adds Class IIb when ≥1 clinical risk factor (extensive LGE >15% on CMR, or LVEF <50%) is present" — and the comment above the ladder records why a side condition cannot hang off an `at_least`. A caller reading only the payload still does not see it; see the note below. |
| 3. Note the paediatric gap | **Not applied.** No `ehad194` node grades HCM Risk-Kids or PRIMaCY, and neither appears in the declarations; the input model keeps `age ≥ 16`. |

`guideline.recommendation` keeps the §7.1.5 endorsement sentence and points secondary prevention at `tbl_ehad194-ILT23`, which the generated citation index renders as **Recommendation Table 23 of the 2023 ESC Guidelines for the management of cardiomyopathies** — the `next_sibling` adjacency this audit inferred is now read from the corpus. `guideline.edition = "2023"` on every result.

**Closed against this audit, in the pass after `90ab472`.** The `description` no longer says "below 4% an ICD is generally not indicated" as a flat rule. It now states what Figure 16 prints: at 4 to <6% "ICD may be considered" (Class IIb), at ≥6% "should be considered" (Class IIa), and below 4% the figure splits on **clinical risk factors**, not on the percentage alone — a patient under 4% with ≥1 risk factor is routed to "ICD (Class IIb)" too, so the low band carries no blanket statement, and the "generally not indicated" sentence is conditioned on no risk factor being present. `TestCalculatorMetadata::test_description_keeps_the_low_band_guidance` pins both halves: the conditional stays in the description and the unconditioned sentence may not come back.
