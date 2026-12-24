#!/usr/bin/env python3
"""Render the instrument-rights table in THIRD_PARTY_NOTICES.md.

The table is generated from `cardioriskmcp/core/usage_terms.py`, which is also what
`list_calculators` and `get_calculator_schema` return as `usage_terms`. One source, two
surfaces: a machine reading the API and a human reading the notices file see the same
statement, and `tests/test_publishable_repo.py` fails if the block between the markers
in THIRD_PARTY_NOTICES.md stops matching.

    python scripts/gen_third_party_notices.py           # rewrite the block
    python scripts/gen_third_party_notices.py --check   # fail if it is stale
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cardioriskmcp.core.registry import CalculatorRegistry
from cardioriskmcp.core.usage_terms import STATUS_ORDER, USAGE_TERMS

NOTICES = ROOT / "THIRD_PARTY_NOTICES.md"
BEGIN = "<!-- BEGIN instrument-terms -->"
END = "<!-- END instrument-terms -->"


def render() -> str:
    registry = CalculatorRegistry()
    rows = []
    # Grouped by status, then by id: the status is what a reader acts on, and an
    # alphabetical list would bury the ten that need a licence.
    for status in STATUS_ORDER:
        for calc_id in sorted(USAGE_TERMS):
            term = USAGE_TERMS[calc_id]
            if term.status != status:
                continue
            esc = "yes" if registry.declares_guideline(calc_id) else "no"
            mark = f"`{term.trademark}`" if term.trademark else "—"
            rows.append(
                f"| `{calc_id}` | {term.status} | {term.holder} | {mark} | {esc} | "
                f"[source]({term.source_url}) | {term.accessed} |"
            )
    return "\n".join(
        [
            "| module | instrument status | rights holder | trademark | ESC guideline terms apply? | source | accessed |",
            "|---|---|---|---|---|---|---|",
            *rows,
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = NOTICES.read_text()
    match = re.search(
        re.escape(BEGIN) + r"\n?(.*?)" + re.escape(END), text, re.S
    )
    if match is None:
        print(f"{NOTICES.name} has no instrument-terms block", file=sys.stderr)
        return 1
    current = match.group(1)
    fresh = render()
    if current == fresh:
        print(f"{NOTICES.name} instrument table current ({len(USAGE_TERMS)} instruments)")
        return 0
    if args.check:
        print("instrument-terms block is stale; run scripts/gen_third_party_notices.py",
              file=sys.stderr)
        return 1
    NOTICES.write_text(
        text[: match.start(1)] + fresh + text[match.end(1) :]
    )
    print(f"rewrote the instrument table in {NOTICES.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
