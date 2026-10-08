#!/usr/bin/env python3
"""Extract the LIFE-HF baseline survival tables from the supplementary .docx.

Source: Burger PM et al. Personalized lifetime prediction of survival and
treatment benefit in patients with heart failure with reduced ejection
fraction: The LIFE-HF model. Eur J Heart Fail 2023;25:1962-1975.
doi:10.1002/ejhf.3028 (PMID 37691140). Supplementary Material, Tables
S12a / S12b / S12c.

Each of the three tables is laid out as three side-by-side age blocks per row,
each block holding an interval start age followed by one 3-month survival per
model variant (core, ten strongest predictors, extended). Rows 69-76 have an
empty third block, so the parser walks tokens with a state machine rather than
assuming a fixed cell count per row.

Usage:
    python3 scripts/parse_life_hf_supplement.py            # print stats + fixture
    python3 scripts/parse_life_hf_supplement.py --emit     # print Python source
    python3 scripts/parse_life_hf_supplement.py --fixture tests/fixtures/x.json

The emitted source is what lives in cardioriskmcp/calculators/life_hf.py; the
JSON fixture is what tests/test_life_hf.py checks the module against, so an
accidental edit to a table number fails loudly.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import zipfile
from pathlib import Path

DOCX = Path("docs/ejhf3028-sup-0001-supinfo1.docx")

# (table label, docx caption to anchor on, expected interval count)
TABLES = {
    "s12a": ("Table S12a. Age-specific baseline survival for CV death", 220),
    "s12b": (
        "Table S12b. Age-specific baseline survival for CV death or first "
        "hospitalization for HF",
        220,
    ),
    "s12c": ("Table S12c. Age-specific baseline survival for non-CV mortality", 220),
}

AGE_RE = re.compile(r"^\d{2}(?:\.\d{1,2})?$")
NUM_RE = re.compile(r"^0\.9\d+$")
CITATION_RE = re.compile(r"ADDIN CSL_CITATION.*?citation\.json\}", re.S)


def document_lines(docx: Path) -> list[str]:
    """Paragraph/table-cell text of the .docx, one entry per block."""
    with zipfile.ZipFile(docx) as archive:
        xml = archive.read("word/document.xml").decode("utf-8", "ignore")
    xml = xml.replace("</w:p>", "\n").replace("</w:tr>", "\n").replace("</w:tc>", " | ")
    text = html.unescape(re.sub(r"<[^>]+>", "", xml))
    return [line.strip() for line in CITATION_RE.sub("", text).split("\n")]


def find_caption(lines: list[str], caption: str) -> int:
    """Index of the line starting with `caption`'s first clause."""
    needle = caption.split(",")[0][:40]
    for index, line in enumerate(lines):
        if line.startswith(needle):
            return index
    raise SystemExit(f"caption not found: {caption!r}")


def parse_table(lines: list[str], start: int, stop: int) -> dict[float, tuple[float, ...]]:
    """Walk the table's tokens: an age, then up to three survival values."""
    tokens: list[str] = []
    for line in lines[start:stop]:
        tokens.extend(part.strip() for part in line.split("|") if part.strip())

    index = 0
    while index < len(tokens) and not AGE_RE.match(tokens[index]):
        index += 1

    rows: dict[float, tuple[float, ...]] = {}
    while index < len(tokens):
        if not AGE_RE.match(tokens[index]):
            index += 1
            continue
        age = float(tokens[index])
        index += 1
        values: list[float] = []
        while index < len(tokens) and NUM_RE.match(tokens[index]) and len(values) < 3:
            values.append(float(tokens[index]))
            index += 1
        if len(values) < 3:
            raise SystemExit(f"row at age {age} has only {len(values)} survival columns")
        rows[age] = tuple(values)
    return rows


def emit_source(tables: dict[str, dict[float, tuple[float, ...]]]) -> str:
    """Print the three core-column tables as Python source for the module."""
    names = {
        "s12a": "_BASELINE_3M_SURVIVAL_CV_DEATH",
        "s12b": "_BASELINE_3M_SURVIVAL_CV_DEATH_OR_HFH",
        "s12c": "_BASELINE_3M_SURVIVAL_NON_CV_DEATH",
    }
    out: list[str] = []
    for key in ("s12a", "s12b", "s12c"):
        rows = tables[key]
        out.append(f"{names[key]}: dict[float, float] = {{")
        chunk: list[str] = []
        for age, values in sorted(rows.items()):
            chunk.append(f"{age:.2f}: {values[0]!r}")
            if len(chunk) == 4:
                out.append("    " + ", ".join(chunk) + ",")
                chunk = []
        if chunk:
            out.append("    " + ", ".join(chunk) + ",")
        out.append("}")
        out.append("")
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true", help="print Python source")
    parser.add_argument("--fixture", type=Path, help="write a JSON fixture here")
    parser.add_argument("--docx", type=Path, default=DOCX)
    args = parser.parse_args()

    lines = document_lines(args.docx)
    starts = {key: find_caption(lines, caption) for key, (caption, _) in TABLES.items()}
    order = sorted(starts, key=starts.get)

    tables: dict[str, dict[float, tuple[float, ...]]] = {}
    for position, key in enumerate(order):
        start = starts[key] + 1
        stop = starts[order[position + 1]] if position + 1 < len(order) else len(lines)
        rows = parse_table(lines, start, stop)
        expected = TABLES[key][1]
        if len(rows) != expected:
            raise SystemExit(f"{key}: parsed {len(rows)} intervals, expected {expected}")
        ages = sorted(rows)
        if ages[0] != 40.0 or ages[-1] != 94.75:
            raise SystemExit(f"{key}: age range {ages[0]}-{ages[-1]}, expected 40.00-94.75")
        tables[key] = rows
        print(f"{key}: {len(rows)} intervals, ages {ages[0]:.2f}-{ages[-1]:.2f}", file=sys.stderr)

    if args.fixture:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            key: {f"{age:.2f}": list(values) for age, values in sorted(rows.items())}
            for key, rows in tables.items()
        }
        args.fixture.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n")
        print(f"wrote {args.fixture}", file=sys.stderr)

    if args.emit:
        print(emit_source(tables))


if __name__ == "__main__":
    main()
