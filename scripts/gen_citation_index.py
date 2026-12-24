#!/usr/bin/env python3
"""Regenerate `cardioriskmcp/core/citation_index.py` from the ESC node-graph index.

The payload cites guidelines the way a clinician names them — "Recommendation
Table 6 of the 2024 ESC Guidelines for the management of atrial fibrillation" —
while the calculator modules declare the machine node id (`tbl_ehae176-ILT6`) so
the audit chain (`docs/audit/esc-grounding/`, the matrix and its §G evidence
index) can resolve what was read. This script is the bridge: it turns the ids
that appear in the code into the printed labels the corpus records for them, and
commits the result as ordinary Python so the package carries no runtime
dependency on the scraper's output.

Run from the repository root:

    python scripts/gen_citation_index.py            # regenerate
    python scripts/gen_citation_index.py --check    # fail if the module is stale

Inputs:
    docs/audit/esc-index/cited_nodes.jsonl  the corpus rows this repo cites
    docs/audit/esc-index/episodes.json      42 episode codes to guideline titles
Source of the id set:
    every node id token appearing in cardioriskmcp/calculators/*.py

Labels are rebuilt from `number` rather than copied from `label`, because the
index's `label` field is a truncated prefix for recommendation tables
(`tbl_ehad194-ILT23` carries `label="Recommendation Table 2"`, `number=23`).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
# The tracked subset: the 100 corpus nodes this repository actually cites. The full
# 19,823-row snapshot stays local (see docs/audit/esc-index/PROVENANCE.md for why), and
# this generator needs only the cited rows, because the id set it resolves is the set of
# ids appearing in the calculator modules.
NODES = ROOT / "docs" / "audit" / "esc-index" / "cited_nodes.jsonl"
EPISODES = ROOT / "docs" / "audit" / "esc-index" / "episodes.json"
CALCULATORS = ROOT / "cardioriskmcp" / "calculators"
OUT = ROOT / "cardioriskmcp" / "core" / "citation_index.py"

# A node id as the graph names it: `tbl_<ep>-ILT<n>`, `fig_<ep>-f<n>`,
# `chk_<n>_<n>_<hash>`, `sec_<n>_<slug>`. Underscores inside the id, an optional
# hyphenated suffix after it.
NODE_ID = re.compile(r"\b(?:tbl|fig|chk|sec)_[A-Za-z0-9_]+(?:-[A-Za-z0-9]+)*\b")

# "2020 ESC Guidelines for the diagnosis and management of atrial fibrillation
# developed" -> the trailing participle is an artefact of the truncated
# "developed in collaboration with …" clause.
_TRAILING_PARTICIPLE = re.compile(r"\s+(developed|endorsed)$")

YEAR = re.compile(r"^(19|20)\d{2}$")


def printed_label(record: dict) -> str:
    """The label the guideline prints, rebuilt from the node's own `number`.

    `label` in the index is a prefix, not the printed string: for the
    recommendation-table family it stops after the first digit. Chunk and section
    nodes print nothing, so they are named by the section they sit in.
    """
    number = record.get("number")
    label = record.get("label") or ""
    kind = record.get("type")
    if kind == "table" and number is not None:
        family = "Recommendation Table" if label.startswith("Recommendation") else "Table"
        return f"{family} {number}"
    if kind == "figure" and number is not None:
        return f"Figure {number}"
    path_string = (record.get("path_string") or "").strip()
    section = path_string.split(">")[-1].strip() if path_string else ""
    if section:
        return f"Section {section}"
    # A section node: its own path's last segment is its title.
    title = (record.get("title") or "").strip()
    return f"Section {title}" if title else label


def clean_title(title: str) -> str:
    return _TRAILING_PARTICIPLE.sub("", title.strip())


# A table's or figure's printed title is a name worth showing; a chunk's "title"
# is the first words of its prose, which is not a name and would read as a quote.
MAX_TITLE_CHARS = 90

# A "title" that is just the node's own in-document reference: `ehz405-T17`,
# `ehz405-ILT3`. Never a name.
BARE_ID_TITLE = re.compile(r"eh[a-z]{1,2}\d{3}(?:-[A-Za-z]{1,3}\d+)?")

# A reference marker stuck to the last word of a scraped title.
TRAILING_CITATION = re.compile(r"(?<=[a-z)])\d{2,4}$")


def printed_title(record: dict) -> str:
    """The node's own title, when it is a name rather than an id or a prose fragment."""
    if record.get("type") not in ("table", "figure"):
        return ""
    title = (record.get("title") or "").strip()
    if not title or title == record["id"] or len(title) > MAX_TITLE_CHARS:
        return ""
    if BARE_ID_TITLE.fullmatch(title):
        # Some episodes carry the node's own reference as its title
        # (`ehz405-T17`), which would render as "Table 17 (ehz405-T17)".
        return ""
    # The scrape glues the citation marker onto the end of a title:
    # "CHA2DS2-VASc score334", "Clinical risk factors in the HAS-BLED score395".
    # Only a lowercase letter can precede that marker — a real title ending in a
    # score name keeps its digits (`… based on SCORE2 and SCORE2-OP`).
    title = TRAILING_CITATION.sub("", title).strip()
    if not title:
        return ""
    if "\n" in title or "'" in title:
        # Scraped titles that ran on into a footnote or an abbreviation key.
        return ""
    return title


def collect() -> tuple[dict[str, str], dict[str, str], dict[str, str], dict[str, str], tuple[str, ...], list[str]]:
    """`(episode_titles, node_labels, node_episodes, node_titles, change_tables, unresolved_ids)`."""
    episodes = {
        code: clean_title(record["short_title"])
        for code, record in json.loads(EPISODES.read_text()).items()
    }
    cited: set[str] = set()
    for module in CALCULATORS.glob("*.py"):
        cited.update(NODE_ID.findall(module.read_text()))
    index = {}
    for line in NODES.read_text().splitlines():
        record = json.loads(line)
        if record["id"] in cited:
            index[record["id"]] = record
    labels = {node: printed_label(record) for node, record in index.items()}
    node_episodes = {node: record["episode"] for node, record in index.items()}
    node_titles = {
        node: title
        for node, record in index.items()
        if (title := printed_title(record))
    }
    # A "What is new" table prints the previous guideline beside the current one;
    # its earlier column is superseded text. The reader must see that, not a bare
    # "Table 4" that looks like a live recommendation (METHOD.md rule 6).
    change_tables = tuple(
        sorted(node for node, record in index.items() if record.get("is_what_is_new"))
    )
    unresolved = sorted(cited - set(index))
    return episodes, labels, node_episodes, node_titles, change_tables, unresolved


def corpus_snapshot() -> dict:
    """What corpus these printed names came from, so a payload can say so too.

    The digest is the canonical one defined in `scripts/fetch_esc_corpus.py` (rows
    sorted by episode and id) over `cited_nodes.jsonl`, the tracked evidence subset —
    which is also the value `docs/audit/esc-index/PROVENANCE.md` records and CI
    checks. Importing the function rather than reimplementing it keeps one definition
    of "unchanged", and one artifact being digested.
    """
    spec = importlib.util.spec_from_file_location(
        "fetch_esc_corpus", ROOT / "scripts" / "fetch_esc_corpus.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    rows = module.read_rows(module.NODES)
    return {
        "corpus_canonical_sha256": module.canonical_sha256(rows),
        "cited_nodes": len(rows),
        "episodes": len(json.loads(EPISODES.read_text())),
    }


def render(episodes, labels, node_episodes, node_titles, change_tables, unresolved,
           snapshot: dict) -> str:
    def block(mapping: dict[str, str]) -> str:
        lines = []
        for key in sorted(mapping):
            lines.append(f'    {key!r}: {mapping[key]!r},')
        return "\n".join(lines)

    header = (
        '"""The printed names of the ESC guideline nodes this package cites.\n\n'
        "GENERATED by `scripts/gen_citation_index.py` from\n"
        "`docs/audit/esc-index/nodes.jsonl` and `episodes.json`; do not edit by\n"
        "hand. `tests/test_core_citations.py` fails when this module is stale, so\n"
        "adding a citation to a calculator means re-running the generator.\n\n"
        "A calculator declares a machine node id (`tbl_ehae176-ILT6`) because the\n"
        "audit chain resolves ids; a caller reads a printed label\n"
        "(`Recommendation Table 6 of the 2024 ESC Guidelines for the management of\n"
        "atrial fibrillation`) because that is what a guideline calls it. The two\n"
        "are kept apart by `render_citation`, which the result assembly runs over\n"
        "every citation-bearing string, and the contract suite rejects a payload\n"
        "that still contains a raw id (design §16).\n"
        '"""\n'
    )
    return (
        header
        + "\n# Episode code -> guideline title, as the corpus names the episode.\n"
        + f"EPISODE_TITLES: dict[str, str] = {{\n{block(episodes)}\n}}\n"
        + "\n# Node id -> the label the guideline prints for it.\n"
        + f"NODE_LABELS: dict[str, str] = {{\n{block(labels)}\n}}\n"
        + "\n# Node id -> the episode that contains it.\n"
        + f"NODE_EPISODES: dict[str, str] = {{\n{block(node_episodes)}\n}}\n"
        + "\n# Node id -> the table's or figure's own printed title, when it has one\n"
        + "# worth showing (a chunk's 'title' is prose, so chunks are absent).\n"
        + f"NODE_TITLES: dict[str, str] = {{\n{block(node_titles)}\n}}\n"
        + "\n# Node ids under 'What is new': commentary, not live recommendations.\n"
        + "CHANGE_TABLES: frozenset[str] = frozenset(\n    (\n"
        + "".join(f"        {node!r},\n" for node in change_tables)
        + "    )\n)\n"
        + "\n# Node ids cited by a calculator that the index does not resolve.\n"
        + "# Every entry here is an open defect: the citation names nothing in the\n"
        + "# corpus. It must be emptied, not appended to, and the contract suite\n"
        + "# fails the moment it grows.\n"
        + f"UNRESOLVED_CITATIONS: tuple[str, ...] = (\n"
        + "".join(f"    {node!r},\n" for node in unresolved)
        + ")\n"
        + "\n# The corpus snapshot the labels above were read from. A payload carries\n"
        + "# `provenance.corpus_stamp` derived from this, so a stored result says which\n"
        + "# guideline text its citations resolved against. The same digest is recorded\n"
        + "# in docs/audit/esc-index/PROVENANCE.md and checked in CI.\n"
        + f"SNAPSHOT: dict = {snapshot!r}\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if the module is stale")
    args = parser.parse_args()
    if not NODES.exists() or not EPISODES.exists():
        print(f"missing corpus index: {NODES}", file=sys.stderr)
        return 2
    episodes, labels, node_episodes, node_titles, change_tables, unresolved = collect()
    text = render(
        episodes, labels, node_episodes, node_titles, change_tables, unresolved,
        corpus_snapshot(),
    )
    if args.check:
        if OUT.read_text() != text:
            print("core/citation_index.py is stale; run scripts/gen_citation_index.py", file=sys.stderr)
            return 1
        print(f"core/citation_index.py is current ({len(labels)} nodes)")
        return 0
    OUT.write_text(text)
    episodes_covered = {
        episode for episode in set(node_episodes.values()) if episode in episodes
    }
    print(
        f"wrote {OUT.relative_to(ROOT)}: {len(labels)} nodes across "
        f"{len(episodes_covered)} guidelines, {len(change_tables)} change tables"
    )
    if unresolved:
        print(f"unresolved citations carried through: {unresolved}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
