"""Shared document guards for the doc-vs-code checks.

One node-id pattern, several documents. A raw ESC node id reaching a reader is the defect
the 2026-10 audit recorded, and three narrower spellings of the search had been written for
it in three guard files — each one able to miss a prefix the others caught. This is the
broadest of them: `tbl_`, `fig_`, `chk_` and `sec_` ids, with or without an episode suffix.

`tests/test_core_citations.py` deliberately keeps its own pattern. That one *extracts*
declared ids from module fields so it can resolve them against the index, and it has to
match the bare `ehaa612-T29` spelling a declaration may use; matching a document is a
different job from naming a node to look it up.
"""
from __future__ import annotations

import re

NODE_ID = re.compile(r"\b(?:tbl|fig|chk|sec)_[A-Za-z0-9_]+(?:-[A-Za-z0-9]+)*\b")


def find_node_ids(text: str) -> list[str]:
    """Every raw node id in `text`, deduped and sorted."""
    return sorted(set(NODE_ID.findall(text)))
