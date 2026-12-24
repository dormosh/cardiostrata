"""Rendering the ids a calculator declares as the names a guideline prints.

A calculator module declares a citation as the node graph names it —
`tbl_ehae176-ILT6`, `chk_072_07_856b54d0` — because that is what an audit resolves: the
per-module audit reports, the calculator matrix and the generator that built
`core/citation_index.py` all keyed on the id, and a paraphrase resolves nothing. A caller
must never see that.
A guideline does not publish `tbl_ehad194-ILT26`; it publishes *Recommendation
Table 26 of the 2023 ESC Guidelines for the management of cardiomyopathies*, and
a figure is *Figure 16*, not `fig_ehad194-f16`.

`render_citation` is the bridge. It runs over every citation-bearing string the
result assembly emits — `guideline.definition`, `.bands`, `.recommendation`,
`Measure.actions[].source`, `Warning.message` — and replaces each node id with
the label the corpus records for it, qualified by the guideline that contains it.
`tests/test_core_citations.py::test_no_payload_string_carries_a_raw_node_id` makes
that universal: an unrendered id, prefixed or bare (`ehaa612-T29`), fails the
contract suite.

Two conventions the rendering encodes, both learned the hard way (METHOD.md):

- **Recommendation tables and ordinary tables are different families.** `ILT`
  nodes print "Recommendation Table *n*", `T` nodes print "Table *n*", and the
  numbers collide across the families within one guideline, so the words carry
  the disambiguation. The index rebuilds both from the node's own `number`.
- **A change table is never a live recommendation.** A node under *What is new*
  prints the previous guideline beside the current one; the rendering says so
  rather than letting "Table 4" read as current text.
"""

from __future__ import annotations

import re

from cardioriskmcp.core.citation_index import (
    CHANGE_TABLES,
    EPISODE_TITLES,
    NODE_EPISODES,
    NODE_LABELS,
    NODE_TITLES,
    SNAPSHOT,
    UNRESOLVED_CITATIONS,
)

# A node id as the graph names it, or as a body-text cross-reference writes it
# (`ehaa612-T29`, the form the scraped prose uses). The bare form is normalized to
# the prefixed one so it renders rather than surviving into a payload.
# Episode codes are 3 or 4 letters followed by 3 digits: `ehy394` (2018 hypertension)
# and `ehaf194` (2025 VHD). The first citation gate wrote `[a-z]{3}\d{3}` and
# silently matched nothing for the 4-letter codes — a checker that cannot match
# anything reports success, so this one is pinned by a test.
EPISODE_CODE = r"eh[a-z]{1,2}\d{3}"
NODE_ID = re.compile(
    rf"\b(?:(?:tbl|fig|chk|sec)_[A-Za-z0-9_]+(?:-[A-Za-z0-9]+)*"
    rf"|{EPISODE_CODE}-(?:ILT\d+|T\d+|[Ff]\d+))\b"
)

# Table ids carry `-T<n>` or `-ILT<n>`, figure ids `-f<n>` or `-F<n>`.
_BARE_TO_PREFIX = {"T": "tbl_", "ILT": "tbl_", "F": "fig_", "f": "fig_"}

_CHANGE_TABLE_NOTE = 'a "What is new" change table'


def normalize_node_id(token: str) -> str:
    """The graph's own id for `token`, adding the prefix a body cross-reference omits."""
    if "_" in token:
        return token
    episode, _, suffix = token.partition("-")
    family = re.match(r"(ILT|T|F|f)\d+", suffix)
    if not family:
        return token
    return f"{_BARE_TO_PREFIX[family.group(1)]}{episode}-{suffix}"


def guideline_title(episode: str | None) -> str | None:
    """The guideline an episode code names, or `None` when there is no episode."""
    if episode is None:
        return None
    return EPISODE_TITLES.get(episode)


def guideline_edition(episode: str | None) -> str | None:
    """The four-digit edition year an episode code names.

    Every title in the corpus starts with its year, so the edition is read from
    the title rather than maintained beside it: one place to be wrong, and a
    calculator cannot disagree with the guideline it cites.
    """
    title = guideline_title(episode)
    if title is None:
        return None
    match = re.match(r"^(19|20)\d{2}", title)
    return match.group(0) if match else None


def citation_name(node_id: str) -> str | None:
    """The full printed name of one node id, or `None` if the index does not know it."""
    token = normalize_node_id(node_id)
    label = NODE_LABELS.get(token)
    if label is None:
        return None
    episode = NODE_EPISODES[token]
    title = EPISODE_TITLES[episode]
    node_title = NODE_TITLES.get(token)
    if token in CHANGE_TABLES:
        inner = f'{node_title or label} — {_CHANGE_TABLE_NOTE}'
        return f"{label} ({inner}) in the {title}"
    if node_title:
        return f"{label} ({node_title}) of the {title}"
    preposition = "in" if label.startswith("Section") else "of"
    return f"{label} {preposition} the {title}"


# The corpus these printed names were read from, in the short form a payload
# carries as `provenance.corpus_stamp`. The digest is the canonical one computed over
# the guideline-node snapshot in `citation_index.SNAPSHOT` (the tool that produced it
# and the snapshot itself are in git history at tag v0.3.0, together with the
# provenance file that lists the 42 source articles and their DOIs), so a stored result
# can be re-read later against the same guideline text, and a re-crawled corpus would
# surface as a different stamp instead of quietly changing what a citation says.
CORPUS_STAMP = f"esc-index/{SNAPSHOT['corpus_canonical_sha256'][:10]}"


def render_citation(text: str) -> str:
    """Every node id in `text` replaced by the name the guideline prints for it.

    A node named twice in one string is spelled out on first mention and given by
    label alone afterwards, so a disclosure that quotes the same table three times
    stays readable. Ids the index does not resolve are left as they are and
    reported by `unresolved_citations`, which the contract suite asserts is empty.
    """
    seen: set[str] = set()

    def replace(match: re.Match[str]) -> str:
        token = normalize_node_id(match.group(0))
        label = NODE_LABELS.get(token)
        if label is None:
            return match.group(0)
        if token in seen:
            return label
        seen.add(token)
        return citation_name(token) or match.group(0)

    return NODE_ID.sub(replace, text)


def unresolved_citations(text: str) -> tuple[str, ...]:
    """Ids in `text` the citation index has no printed name for."""
    return tuple(
        sorted(
            {
                token
                for token in (normalize_node_id(m) for m in NODE_ID.findall(text))
                if token not in NODE_LABELS
            }
        )
    )


__all__ = [
    "CHANGE_TABLES",
    "EPISODE_TITLES",
    "NODE_EPISODES",
    "NODE_ID",
    "NODE_LABELS",
    "UNRESOLVED_CITATIONS",
    "citation_name",
    "guideline_edition",
    "guideline_title",
    "normalize_node_id",
    "render_citation",
    "unresolved_citations",
]
