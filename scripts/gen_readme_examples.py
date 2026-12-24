#!/usr/bin/env python3
"""Regenerate the payload examples in README.md from live calls.

The README's response blocks are not hand-written illustrations: they are what the
server returns, and the previous copy of them drifted (it still showed
`"bands": "tbl_ehac237-T16"` after the module had moved to a longer citation, and
raw node ids after the payload had switched to printed names). Each block sits
between a `<!-- BEGIN <name> -->` and `<!-- END <name> -->` marker, and this script
replaces what is between them with `json.dumps(result, indent=2)` for the call
registered below.

    python scripts/gen_readme_examples.py           # rewrite README.md
    python scripts/gen_readme_examples.py --check   # fail if it is stale

`tests/test_readme_agrees_with_code.py` runs the same check from inside the suite,
so a README example cannot quietly age.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

from cardioriskmcp.core.registry import CalculatorRegistry

ROOT = pathlib.Path(__file__).resolve().parents[1]
README = ROOT / "README.md"

# name -> (calculator_id, parameters). Each one is chosen for what it shows, so a
# change here is a change to what the README teaches:
#   cha2ds2_vasc  — a banded points measure, a sex-keyed ladder, crossed graded
#                  actions, and the standing superseded-instrument warning;
#   pah_risk_3strata — an incomplete variable set, so the audit payload and the
#                  `not_supplied` ledger rows are visible, plus a measure that is
#                  null with a stated reason.
EXAMPLES: dict[str, tuple[str, dict]] = {
    "readme-payload-1": (
        "cha2ds2_vasc",
        {
            "age": 67,
            "sex": "female",
            "congestive_heart_failure": False,
            "hypertension": True,
            "diabetes": True,
            "stroke_tia_thromboembolism": False,
            "vascular_disease": False,
        },
    ),
    "readme-payload-2": (
        "pah_risk_3strata",
        {
            "who_functional_class": 3,
            "six_minute_walk_distance_m": 380,
            "bnp_ng_l": 600,
            "rap_mmhg": 10,
            "cardiac_index_l_min_m2": 2.2,
            "cmri_rvef_pct": 45,
        },
    ),
}


def render(name: str) -> str:
    calculator_id, parameters = EXAMPLES[name]
    result = CalculatorRegistry().calculate(calculator_id, parameters)
    return json.dumps(result.model_dump(), indent=2)


def blocks(text: str) -> list[tuple[str, int, int]]:
    """`(name, start, end)` spans of each marked block, content only."""
    spans = []
    for name in EXAMPLES:
        pattern = re.compile(
            rf"(<!-- BEGIN {re.escape(name)} -->\n```json\n)(.*?)(\n```)"
            rf"(?P<end>\n<!-- END {re.escape(name)} -->)",
            re.S,
        )
        match = pattern.search(text)
        if match is None:
            raise SystemExit(f"README.md has no '{name}' marker block")
        spans.append((name, match.start(2), match.end(2)))
    return spans


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = README.read_text()
    rendered = {name: render(name) for name in EXAMPLES}
    stale = []
    for name, start, end in blocks(text):
        current = text[start:end]
        if current != rendered[name]:
            stale.append((name, start, end))
    if not stale:
        print(f"README examples current: {len(EXAMPLES)} blocks")
        return 0
    if args.check:
        print(f"stale README blocks: {[name for name, _, _ in stale]}", file=sys.stderr)
        return 1
    # Replace from the back so earlier offsets stay valid.
    for _name, start, end in sorted(stale, key=lambda span: span[1], reverse=True):
        text = text[:start] + rendered[_name] + text[end:]
    README.write_text(text)
    print(f"rewrote {len(stale)} README block(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
