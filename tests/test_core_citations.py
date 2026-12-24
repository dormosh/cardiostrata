"""Every citation a calculator declares must name a real node, and reach the
caller as that node's printed name.

The 2026-10 audit chain broke in three ways that no test caught, recorded on
2026-10-14 and still open ten weeks later because the gate then was a markdown
report rather than a check:

- a citation string where a node id belongs (`lmna_risk_vta.bands` carried a
  PubMed reference), so the band ladder named nothing in the corpus;
- a *change table* cited as if it were a live recommendation (`grace2`,
  `score2_diabetes`, and `euroscore_ii` before the 2026-10-15 repair), where the
  quoted sentence sits in the column the current guideline replaced;
- a node from another guideline cited under an episode that does not contain it
  (`score2_hf`, `smart2_hf`, `life_preserved` cite `ehag098-T4` while declaring
  `ehag100`), which reads as if one guideline said it.

These are declaration-time checks: they read the calculator modules, where the
machine node ids live. The payload checks (`test_no_payload_string_carries_a_raw_node_id`)
run over every contract sample and fail if a `tbl_`/`chk_`/`fig_` token, or a
bare `ehaa612-T29`, survives into what a caller is shown.
"""

from __future__ import annotations

import pathlib
import re

import pytest

from cardioriskmcp.core.citation_index import (
    CHANGE_TABLES,
    EPISODE_TITLES,
    NODE_EPISODES,
    NODE_LABELS,
    UNRESOLVED_CITATIONS,
)
from cardioriskmcp.core.citations import (
    EPISODE_CODE,
    NODE_ID,
    citation_name,
    normalize_node_id,
    render_citation,
    unresolved_citations,
)
from cardioriskmcp.core.registry import CalculatorRegistry
from cardioriskmcp.core.envelope import Guideline
from tests.contract.samples import SAMPLE_INPUTS

ROOT = pathlib.Path(__file__).resolve().parents[1]
CALCULATOR_DIR = ROOT / "cardioriskmcp" / "calculators"

CITATION_FIELDS = ("definition", "bands", "recommendation")


@pytest.fixture
def registry() -> dict:
    """The registered calculator instances, keyed by id (design §11)."""
    return CalculatorRegistry()._instances


def declared_citations() -> list[tuple[str, str, str]]:
    """`(calculator_id, field, text)` for every citation field a module declares."""
    instances = CalculatorRegistry()._instances
    rows = []
    for calc_id in SAMPLE_INPUTS:
        guideline = instances[calc_id].guideline
        for field in CITATION_FIELDS:
            value = getattr(guideline, field)
            if value:
                rows.append((calc_id, field, value))
    return rows


def cited_ids(text: str) -> list[str]:
    """The node ids appearing in one citation, each in the graph's own spelling."""
    return [normalize_node_id(token) for token in NODE_ID.findall(text)]


# ── The checker can find things (METHOD.md: a negative claim needs a positive) ─

def test_the_id_pattern_matches_prefixed_and_bare_spellings():
    prefixed = NODE_ID.findall("see tbl_ehad194-ILT26 and fig_ehad194-f16 and chk_074_02_2ac60757")
    assert prefixed == ["tbl_ehad194-ILT26", "fig_ehad194-f16", "chk_074_02_2ac60757"]
    # Episode codes are 3 or 4 letters: the 2026-10-14 gate's `[a-z]{3}\d{3}`
    # matched neither `ehaf194` nor `ehy394`, and reported zero mismatches.
    assert re.findall(EPISODE_CODE, "ehaf194 ehy394 ehaa612 ehz405") == [
        "ehaf194",
        "ehy394",
        "ehaa612",
        "ehz405",
    ]
    assert normalize_node_id("ehaa612-T29") == "tbl_ehaa612-T29"
    assert normalize_node_id("ehae176-ILT12") == "tbl_ehae176-ILT12"
    assert normalize_node_id("ehac262-f19") == "fig_ehac262-f19"
    assert len(NODE_LABELS) > 50, "the citation index is nearly empty; the check proves nothing"


def test_every_cited_id_is_represented_in_the_index():
    ids = {node for _, _, text in declared_citations() for node in cited_ids(text)}
    missing = sorted(ids - set(NODE_LABELS))
    assert missing == sorted(UNRESOLVED_CITATIONS), (
        f"citations not in the shipped index: {missing}. Add them to "
        "`core/citation_index.py` (it is generated from the ESC corpus; the generator "
        "and the snapshot are in the release that last carried them, "
        "`git show v0.3.0:scripts/gen_citation_index.py`), or fix the citation."
    )


# The check that used to live here re-generated `core/citation_index.py` from the
# corpus snapshot and diffed it. The snapshot and the generator are no longer in this
# repository, so the index is a shipped artifact: what can still be proved is that
# every citation resolves against it, that it covers every id in the modules, that
# its rows carry their episode (`test_every_index_row_is_attributable`), and that its
# digest is the one the payload stamps (`tests/test_core_errors.py`). Rebuilding the
# index from the guideline text means the generator and the corpus from the last
# release that carried them: `git show v0.3.0:scripts/gen_citation_index.py`.


# ── A citation must name a node ───────────────────────────────────────────────

@pytest.mark.parametrize(
    "calc_id,field,text",
    declared_citations(),
    ids=[f"{c}:{f}" for c, f, _ in declared_citations()],
)
def test_a_citation_field_names_a_node(calc_id, field, text):
    """`definition`/`bands`/`recommendation` hold citations, not prose about a paper.

    The two `GATE.md` §A rows are the defect: a PubMed string in `bands` reads as
    a citation and resolves to nothing. A field that carries a source outside ESC
    belongs in `primary_publication`, and the band ladder's provenance goes in the
    text beside a real node or nowhere at all.
    """
    assert cited_ids(text), (
        f"{calc_id}.guideline.{field} cites no node: {text[:80]!r}"
    )
    unresolved = unresolved_citations(text)
    assert not unresolved, f"{calc_id}.guideline.{field} cites unresolved ids {unresolved}"


def test_every_resolvable_citation_renders():
    rows = [
        (calc_id, field, node)
        for calc_id, field, text in declared_citations()
        for node in cited_ids(text)
        if node in NODE_LABELS
    ]
    assert rows, "no citations found to render"
    for calc_id, field, node in rows:
        assert citation_name(node), f"{calc_id}.{field} -> {node} renders to nothing"


# ── A change table is commentary, not a recommendation (METHOD rule 6) ───────

@pytest.mark.parametrize(
    "calc_id,field,text",
    [
        row
        for row in declared_citations()
        if set(cited_ids(row[2])) & set(CHANGE_TABLES)
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_a_change_table_citation_names_its_column(calc_id, field, text):
    """Citing a "What is new" table without saying which column is unusable evidence.

    The table prints the previous guideline beside the current one. `euroscore_ii`
    shipped an action quoted from `tbl_ehaf194-T4`'s 2021 column after the 2025
    guideline had replaced that row, and the audit had already rejected it.
    """
    assert re.search(r"\b(19|20)\d{2} column\b", text), (
        f"{calc_id}.guideline.{field} cites a change table without naming the "
        f"column and its year: {text[:100]!r}"
    )


def test_change_tables_are_never_action_sources():
    """An `Action.source` is a live recommendation; a change table never is."""
    instances = CalculatorRegistry()._instances
    offenders = []
    for calc_id in SAMPLE_INPUTS:
        for spec in instances[calc_id].measures:
            for action in spec.actions or []:
                if set(cited_ids(action.source)) & set(CHANGE_TABLES):
                    offenders.append(f"{calc_id}.{spec.key}: {action.source}")
    assert offenders == []


# ── Cross-episode citations say which guideline they come from ────────────────

@pytest.mark.parametrize(
    "calc_id,field,text",
    [row for row in declared_citations() if cited_ids(row[2])],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_a_cross_episode_citation_names_its_episode(calc_id, field, text):
    """A node cited under another episode must name that episode in the string.

    `chk_` ids carry no episode in their spelling, so an unqualified one is
    silently attributable to the wrong guideline — which is how `ehab368` (2021
    heart failure) prose was quoted as a 2025 valvular recommendation.
    """
    declared = CalculatorRegistry()._instances[calc_id].guideline.episode
    offenders = [
        node
        for node in cited_ids(text)
        if NODE_EPISODES.get(node) not in (None, declared)
        and NODE_EPISODES[node] not in text
    ]
    assert not offenders, (
        f"{calc_id}.guideline.{field} cites {offenders} under episode "
        f"{declared!r} without naming their own episode"
    )


# ── The payload carries names, never ids ─────────────────────────────────────

@pytest.mark.parametrize("calc_id", sorted(SAMPLE_INPUTS))
def test_no_payload_string_carries_a_raw_node_id(calc_id):
    """What a caller reads names the table, the figure and the guideline.

    The id is the audit key and stays in the code; `BaseCalculator._rendered_*`
    turns each one into the printed label before the envelope is built.
    """
    registry = CalculatorRegistry()
    payload = registry.calculate(calc_id, SAMPLE_INPUTS[calc_id][0]).model_dump()
    strings = []

    def walk(node) -> None:
        if isinstance(node, dict):
            strings.extend(value for value in node.values() if isinstance(value, str))
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, str):
            strings.append(node)

    walk(payload)
    offenders = sorted({token for text in strings for token in NODE_ID.findall(text)})
    assert offenders == [], f"{calc_id} payload still carries node ids: {offenders}"


@pytest.mark.parametrize("calc_id", sorted(SAMPLE_INPUTS))
def test_a_dated_guideline_names_its_guideline(calc_id):
    """The edition a result rests on is stated, not left to the episode code.

    The 2026-10 audit recorded this as §D5: `dapt` and `precise_dapt` act on a
    2017 focused update while the current ACS framework is 2023, and nothing in a
    result said so.
    """
    guideline = CalculatorRegistry().calculate(calc_id, SAMPLE_INPUTS[calc_id][0]).guideline
    if guideline.episode is None:
        assert guideline.title is None and guideline.edition is None
        return
    assert guideline.title == EPISODE_TITLES[guideline.episode]
    assert re.fullmatch(r"(19|20)\d{2}", guideline.edition or "")


def test_the_base_overrides_a_hand_written_title_or_edition(registry):
    """`title` and `edition` are derived from `episode`, so they cannot be faked.

    A calculator that wrote an edition its own cited nodes do not belong to would
    otherwise state a currency the corpus does not support — the failure mode the
    2026-10 matrix §D5 records for the 2017 DAPT pair.
    """
    calculator = registry["euroscore_ii"]
    original = calculator.guideline
    try:
        calculator.guideline = original.model_copy(
            update={"title": "2021 ESC heart failure", "edition": "1999"}
        )
        emitted = calculator.calculate(SAMPLE_INPUTS["euroscore_ii"][0]).guideline
    finally:
        calculator.guideline = original
    assert emitted.title == EPISODE_TITLES["ehaf194"]
    assert emitted.edition == "2025"


def test_rendering_is_idempotent_and_pinned():
    """One render is enough, and the name a caller sees is spelled out here once."""
    # A long scraped title is left out rather than wrapped into the payload: the
    # number and the guideline are the name, the caption is a second citation.
    once = citation_name("fig_ehad194-f16")
    assert once == (
        "Figure 16 of the 2023 ESC Guidelines for the management of cardiomyopathies"
    )
    assert render_citation(once) == once
    assert (
        citation_name("tbl_ehad191-T5")
        == 'Table 5 (Revised recommendations — a "What is new" change table) in '
        "the 2023 ESC Guidelines for the management of acute coronary syndromes"
    )
