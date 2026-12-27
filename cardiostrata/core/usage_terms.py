"""Per-calculator usage terms: who holds rights to the instrument, and what a caller
may do with an implementation of it.

This is not legal advice and it is not a licence grant. The MIT licence in this
repository covers **this code** — the arithmetic, the envelope, the tests, the docs. It
cannot cover the instruments the code implements: a score's name may be a registered
trademark, its coefficients may be printed in an article that is not open access, and
the guideline that defines its bands may be ESC copyright material. Those restrictions
attach to what a user builds on top of a module, so the discovery surface has to say so
before someone does.

Two independent conditions apply to a module, and this module keeps them apart:

1. **Instrument terms** — `USAGE_TERMS[calculator_id]`, one entry per score, stating
   what a primary source said on `accessed` and where.
2. **Guideline terms** — separate and automatic: any module that declares an
   `guideline.episode` cites ESC material, and the ESC copyright page states that
   guideline content is "published for personal and educational use only. No commercial
   use is authorised. No part … may be translated or reproduced in any form without
   written permission from the ESC", with a distinct licensing framework for digital and
   clinical-decision-support tools. `esc_guideline_terms()` returns that statement for a
   calculator that declares an episode, so the condition cannot drift from the
   declaration.

Every entry says "no published terms found" where that is the truth rather than
inferring a permission. `THIRD_PARTY_NOTICES.md` carries the same findings in full, and
`tests/test_publishable_repo.py` fails if a registered calculator is missing here or if
its status disagrees with the notices file.

Status vocabulary:

| status | meaning for a downstream user |
|---|---|
| `licence_required` | a rights holder publishes terms that forbid this kind of reuse without a written licence |
| `ask_first` | rights are plausibly held by someone, but no usable terms were found — ask before shipping |
| `attribution_only` | the source is open access or expressly free to use, subject to attribution and the stated conditions |
| `no_terms_found` | nothing published asserts rights over the score itself; cite the derivation paper |
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["licence_required", "ask_first", "attribution_only", "no_terms_found"]

# Worst first: the order `THIRD_PARTY_NOTICES.md` and any future report group by, so a
# reader meets the ten instruments that need a licence before the fourteen where a
# citation is enough.
STATUS_ORDER = ("licence_required", "ask_first", "attribution_only", "no_terms_found")

ACCESSED = "2026-12-24"
ESC_COPYRIGHT_URL = (
    "https://www.escardio.org/guidelines/clinical-practice-guidelines/ESC-Guidelines-Copyright"
)
ESC_TERMS_NOTE = (
    "This calculator cites ESC guideline material (a guideline edition is declared). "
    "ESC guidelines are published for personal and educational use only; no commercial "
    "use is authorised, and no part may be reproduced or translated without written "
    "permission. The ESC operates a separate licensing framework for digital, AI and "
    "clinical-decision-support use."
)


class UsageTerm(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: Status
    holder: str
    note: str
    source_url: str
    trademark: str | None = None
    accessed: str = Field(default=ACCESSED)


USAGE_TERMS: dict[str, UsageTerm] = {
    # --- rights asserted by a named holder, beyond the guideline text ---------------
    "qrisk3": UsageTerm(
        status="licence_required",
        holder="QRISK® jointly held by the University of Nottingham and EMIS; site and risk engine © Endeavour Predict CIC",
        note=(
            "qrisk.org grants access 'for the sole purpose of personal educational and "
            "research use only' and forbids using the site as a web service or for "
            "'developing or testing software of any sort' without explicit permission; "
            "product integration is routed to the EP-Predict Engine. The derivation paper "
            "(BMJ 2017;357:j2099) is CC BY 4.0, so reproducing the published coefficients "
            "with citation stands on different ground from using the QRISK name or engine."
        ),
        source_url="https://www.qrisk.org/",
        trademark="QRISK",
    ),
    "euroscore_ii": UsageTerm(
        status="licence_required",
        holder="Royal Papworth Hospital NHS Foundation Trust",
        note=(
            "euroscore.org states the Trust owns all IP in the calculator, that 'EuroSCORE' "
            "and 'EuroSCORE II' are registered trademarks, that users must not copy, download "
            "for offline use, duplicate or create derivative works without express written "
            "permission, and that 'the calculator must not be used for any commercial use'."
        ),
        source_url="https://www.euroscore.org/index.php?id=17",
        trademark="EuroSCORE II",
    ),
    "prevent_cvd_base10y": UsageTerm(
        status="licence_required",
        holder="American Heart Association (PREVENT™)",
        note=(
            "AHA grants a limited, revocable, non-exclusive, non-transferrable right to use "
            "PREVENT for screening, risk stratification, shared decision-making and "
            "research/academic use; requires AHA's attribution, version notice and disclaimer "
            "in all public-facing materials; and prohibits direct monetisation, "
            "sub-licensing, and modified combinations with other assessments."
        ),
        source_url="https://www.heart.org/en/clinical-pharmacology/prevent",
        trademark="PREVENT",
    ),
    "score2": UsageTerm(
        status="licence_required",
        holder="ESC Cardiovascular Risk Collaboration; SCORE charts are an ESC product",
        note=(
            "The SCORE2 equations are printed in European Heart Journal 2021;42:2439-2454 "
            "(PMID 34120177), which is not open access, and the country risk charts are part "
            "of the 2021 prevention guideline. ESC copyright applies to both; the ESC "
            "CVD-risk tools are licensed through its own framework."
        ),
        source_url=ESC_COPYRIGHT_URL,
        trademark="SCORE2",
    ),
    "score2_op": UsageTerm(
        status="licence_required",
        holder="ESC Cardiovascular Risk Collaboration",
        note=(
            "SCORE2-OP equations and charts: Eur Heart J 2021;42:2455-2464, published under "
            "OUP's standard publication model (no CC deed), so reuse needs written permission."
        ),
        source_url=ESC_COPYRIGHT_URL,
        trademark="SCORE2-OP",
    ),
    "score2_diabetes": UsageTerm(
        status="licence_required",
        holder="ESC Cardiovascular Risk Collaboration / authors (model paper CC BY-NC 4.0)",
        note=(
            "The SCORE2-Diabetes article (Eur Heart J 2023;44:1206-1216, DOI "
            "10.1093/eurheartj/ehad260) is CC BY **NC** 4.0: attribution required, "
            "non-commercial only. The guideline tables that recommend it are ESC copyright "
            "material regardless."
        ),
        source_url="https://doi.org/10.1093/eurheartj/ehad260",
        trademark="SCORE2",
    ),
    "cha2ds2_va": UsageTerm(
        status="licence_required",
        holder="ESC (the sex-neutral CHA2DS2-VA redefinition exists only in the 2024 AF guideline)",
        note=(
            "Unlike CHA2DS2-VASc, this instrument has no independent derivation paper: the "
            "drop of the sex category is 2024 AF guideline Table 10, which is ESC copyright "
            "material. An implementation is therefore squarely a reproduction of guideline "
            "content."
        ),
        source_url=ESC_COPYRIGHT_URL,
    ),
    "hcm_risk_scd": UsageTerm(
        status="licence_required",
        holder="ESC Working Group on Myocardial and Pericardial Diseases",
        note=(
            "HCM Risk-SCD is an ESC working-group model (Eur Heart J 2014;35(30):2010-2020, "
            "PMID 24126876) applied through the cardiomyopathy guideline; the ESC's "
            "HeartScore® programme and its content are stated to be owned solely by the ESC "
            "and not reproducible in whole or in part without written permission."
        ),
        source_url=ESC_COPYRIGHT_URL,
        trademark="HeartScore",
    ),
    "framingham_hard_chd": UsageTerm(
        status="attribution_only",
        holder="Framingham Heart Study (NHLBI/NIH and Boston University)",
        note=(
            "The FHS risk-score policy states the calculators 'are available for public use, "
            "and do not require any specific permission or licensing fees', while prohibiting "
            "any claim or implication of FHS endorsement and disclaiming responsibility for "
            "calculation errors."
        ),
        source_url="https://www.framinghamheartstudy.org/fhs-for-researchers/policies-and-procedures/framingham-risk-score-policy",
    ),
    "score2_hf": UsageTerm(
        status="attribution_only",
        holder="ESC Cardiovascular Risk Collaboration (article)",
        note=(
            "The SCORE2-HF article is open access under **CC BY 4.0**: 'unrestricted reuse, "
            "distribution, and reproduction in any medium, provided the original work is "
            "properly cited'. The 2026 HF guideline wording that names the model stays ESC "
            "copyright material, so the coefficients and the quotation stand on different "
            "footings."
        ),
        source_url="https://doi.org/10.1093/eurheartj/ehaf302",
    ),
    # --- rights plausibly held, terms not readable: ask ----------------------------
    "grace2": UsageTerm(
        status="ask_first",
        holder="University of Edinburgh and University of Massachusetts Chan Medical School",
        note=(
            "gracescore.org restricts use to healthcare professionals 'in conjunction with a "
            "comprehensive individual patient assessment' and points to a full terms PDF "
            "(terms_and_conditions_v4.1.pdf); that PDF could not be retrieved on the access "
            "date, and the GRACE-score paper (BMJ Open 2014;4:e004425) is CC BY-NC."
        ),
        source_url="https://www.gracescore.org/",
    ),
    "lmna_risk_vta": UsageTerm(
        status="ask_first",
        holder="LMNA-risk VTA authors / French registry (official calculator lmna-risk-vta.fr)",
        note=(
            "The official calculator page carries no copyright, licence or terms statement at "
            "all, only the citation (Circulation 2019;140:293-302, PMID 31155932, not open "
            "access). There is no published permission to rely on."
        ),
        source_url="https://lmna-risk-vta.fr/",
    ),
    "pln_risk": UsageTerm(
        status="ask_first",
        holder="PLN risk model authors (hosted as a Shiny calculator)",
        note=(
            "No terms page was found for the calculator the 2023 cardiomyopathy guideline "
            "names, and the model article's licence was not resolved on the access date. Ask "
            "the authors before distributing an implementation."
        ),
        source_url="https://plnriskcalculator.shinyapps.io/",
    ),
    "smart2": UsageTerm(
        status="ask_first",
        holder="SMART2 authors / UMC Utrecht; hosted calculators by U-Prevent (ORTEC B.V.)",
        note=(
            "ESC points implementers to U-Prevent calculators, 'available free of charge to "
            "healthcare professionals under a Fair Use Policy', and states that U-Prevent is "
            "operated independently of the ESC. The U-Prevent terms text could not be "
            "retrieved on the access date; the SMART2 article is in PMC under OUP's standard "
            "publication model."
        ),
        source_url="https://u-prevent.com/",
    ),
    "reveal2": UsageTerm(
        status="ask_first",
        holder="REVEAL investigators (Chest 2019;156(2):323-337); calculators hosted by the PAH Initiative",
        note=(
            "The REVEAL 2.0 paper (PMID 30772387) is not open access, and the hosted "
            "calculators sit behind registration with no readable licence statement. This "
            "module's strata and 12-month mortality rates come from that paper, not from the "
            "ESC corpus."
        ),
        source_url="https://doi.org/10.1016/j.chest.2019.02.003",
    ),
    "reveal2_lite": UsageTerm(
        status="ask_first",
        holder="REVEAL investigators (Chest 2021;159(1):337-346, PMC7462639)",
        note=(
            "The Lite 2 article is in PMC under Elsevier's COVID-19 resource-centre grant — "
            "research re-use with acknowledgement, 'for as long as the COVID-19 resource "
            "centre remains active' — not a general CC deed, and commercial use is not "
            "addressed."
        ),
        source_url="https://pmc.ncbi.nlm.nih.gov/articles/PMC7462639/",
    ),
    "life_hf": UsageTerm(
        status="ask_first",
        holder="Wiley / European Journal of Heart Failure (EJHF 2023;25:1962-75)",
        note=(
            "Europe PMC marks the LIFE-HF article as not open access, and the lifetable "
            "parameters implemented here come from its supplementary material. That supplement "
            "is deliberately not redistributed in this repository (`.gitignore`, "
            "THIRD_PARTY_NOTICES.md); obtain publisher permission before shipping a derived "
            "distribution."
        ),
        source_url="https://doi.org/10.1002/ejhf.3028",
    ),
    # --- nothing published claims rights over the score itself: cite the paper -----
    "cha2ds2_vasc": UsageTerm(
        status="no_terms_found",
        holder="Derivation: Chest 2010;137:263-72 (PMID 19762550), not open access",
        note=(
            "No published statement asserts rights over CHA2DS2-VASc itself. Cite the paper; "
            "the AF guideline tables that print the score are ESC material."
        ),
        source_url="https://doi.org/10.1378/chest.09-1584",
    ),
    "has_bled": UsageTerm(
        status="no_terms_found",
        holder="Derivation: Chest 2010;138:1093-1100 (PMID 20299623), not open access",
        note=(
            "No published statement asserts rights over HAS-BLED itself. Cite the paper; the "
            "AF guideline component tables are ESC material."
        ),
        source_url="https://doi.org/10.1378/chest.09-2754",
    ),
    "khorana": UsageTerm(
        status="no_terms_found",
        holder="Derivation: Blood 2008;111(10):4902-4907 (PMID 18216292); permissions via ASH",
        note="No score-level licence published. Cite the paper.",
        source_url="https://doi.org/10.1182/blood-2007-10-116327",
    ),
    "dapt": UsageTerm(
        status="no_terms_found",
        holder="DAPT-score derivation paper not resolved on the access date",
        note=(
            "Nothing published claims rights over the DAPT score. The rows this module cites "
            "come from the 2017 ESC DAPT focused update, which is ESC material."
        ),
        source_url=ESC_COPYRIGHT_URL,
    ),
    "precise_dapt": UsageTerm(
        status="no_terms_found",
        holder="Derivation: Lancet 2017;389:1025-34 (PMID 28290994), not open access",
        note="No score-level licence published; the updated cancer version is open access.",
        source_url="https://doi.org/10.1016/S0140-6736(17)30146-9",
    ),
    "rcri": UsageTerm(
        status="no_terms_found",
        holder="Derivation: Lee TH et al., JAMA 1999;282(17):1583-90 (PMID 10553790)",
        note="No score-level licence published. Cite the paper.",
        source_url="https://doi.org/10.1001/jama.282.17.1583",
    ),
    "pesi": UsageTerm(
        status="no_terms_found",
        holder="Derivation: Celli BR et al., N Engl J Med 2004;350:2256-63",
        note="No score-level licence published. Cite the paper.",
        source_url="https://doi.org/10.1056/NEJMoa032899",
    ),
    "spesi": UsageTerm(
        status="no_terms_found",
        holder="Derivation: Jiménez D et al., Arch Intern Med 2010 (PMID 20421555)",
        note=(
            "No score-level licence published, and the Crossref record for the paper carries "
            "no licence statement."
        ),
        source_url="https://doi.org/10.1001/archinternmed.2010.199",
    ),
    "geneva": UsageTerm(
        status="no_terms_found",
        holder="Revised Geneva rule; the derivation article named by the module was not resolved",
        note="No score-level licence published. The items and cut-offs cited here are ESC material.",
        source_url=ESC_COPYRIGHT_URL,
    ),
    "lqts_diagnostic_score": UsageTerm(
        status="no_terms_found",
        holder="Derivation: Circulation 1993;88:782-4 (PMID 8339437), not open access",
        note="No score-level licence published. Cite the paper.",
        source_url="https://doi.org/10.1161/01.CIR.88.3.782",
    ),
    "duke_treadmill": UsageTerm(
        status="no_terms_found",
        holder="DTS derivation (Hayes 1994) not resolved on the access date",
        note=(
            "No institution was found asserting rights over the Duke Treadmill Score. The "
            "-10 floor and the outcome definition cited here come from CCS guideline tables."
        ),
        source_url=ESC_COPYRIGHT_URL,
    ),
    "smart": UsageTerm(
        status="no_terms_found",
        holder="SMART derivation paper not resolved on the access date",
        note="No score-level licence published. Cite the paper.",
        source_url=ESC_COPYRIGHT_URL,
    ),
    "smart2_hf": UsageTerm(
        status="no_terms_found",
        holder="ESC Cardiovascular Risk Collaboration (article listed open access in PMC)",
        note=(
            "Listed open access, but the specific CC deed could not be read on the access "
            "date; assume attribution and re-check before redistribution."
        ),
        source_url="https://pmc.ncbi.nlm.nih.gov/articles/PMC13549727/",
    ),
    "life_preserved": UsageTerm(
        status="no_terms_found",
        holder="ESC Cardiovascular Risk Collaboration (article listed open access in PMC)",
        note=(
            "Listed open access, but the specific CC deed could not be read on the access "
            "date; assume attribution and re-check before redistribution."
        ),
        source_url="https://pmc.ncbi.nlm.nih.gov/articles/PMC13549728/",
    ),
    "pah_risk_3strata": UsageTerm(
        status="licence_required",
        holder="ESC/ERS (Table 16 strata); the SPAHR mortality floors from a separate publication",
        note=(
            "The low/intermediate/high strata and their descriptors are 2022 ESC/ERS guideline "
            "content, which is ESC copyright material."
        ),
        source_url=ESC_COPYRIGHT_URL,
    ),
    "pah_risk_4strata": UsageTerm(
        status="licence_required",
        holder="ESC/ERS (Table 18 thresholds); COMPERA 2.0 derivation (ERS)",
        note=(
            "The four-strata thresholds are 2022 ESC/ERS guideline content. COMPERA 2.0 itself "
            "(Eur Respir J 2022;60:2102311, PMID 34737226) is listed open access in PMC, but "
            "the deed was not read on the access date."
        ),
        source_url=ESC_COPYRIGHT_URL,
    ),
}


def terms_for(calculator_id: str, declares_esc_episode: bool) -> dict[str, Any]:
    """The instrument terms plus, when a module declares one, the ESC guideline terms.

    Keeping the guideline condition derived from the declaration means a module cannot
    claim it is free of ESC terms while citing an ESC edition.
    """
    term = USAGE_TERMS.get(calculator_id)
    payload: dict[str, Any] = {
        "instrument": term.model_dump() if term else {
            "status": "no_terms_found",
            "holder": "not researched",
            "note": "This calculator has no usage-terms entry yet; treat it as ask_first.",
            "source_url": "",
            "trademark": None,
            "accessed": ACCESSED,
        }
    }
    if declares_esc_episode:
        payload["guideline_terms"] = {"note": ESC_TERMS_NOTE, "source_url": ESC_COPYRIGHT_URL}
    return payload
