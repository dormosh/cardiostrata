"""The README's payload examples are re-rendered, so they cannot age.

A 2026-10 audit found that a reader of the payload could not tell which edition of a
guideline a result rested on; the README is the other place a reader learns the shape
of a result, and its copies of the envelope had already drifted behind the code (raw
node ids, a stale `"bands": "tbl_ehac237-T16"`). Every example block therefore has to
equal `json.dumps(result.model_dump(), indent=2)` for the call registered below, on
the same registry the server uses.

The blocks used to be rewritten by `scripts/gen_readme_examples.py`. That script is
gone, so the expected text is computed here and the refresh is a copy-paste: the
command is in CONTRIBUTING.md, and a stale block fails the build either way.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

import pytest

from cardioriskmcp.core.citations import citation_name, render_citation
from cardioriskmcp.core.declaration import ByInput
from cardioriskmcp.core.registry import CalculatorRegistry

ROOT = pathlib.Path(__file__).resolve().parents[1]
README = ROOT / "README.md"

# name -> (calculator_id, parameters). Chosen for what each one shows, so changing
# this is changing what the README teaches:
#   cha2ds2_vasc — a banded points measure, a sex-keyed ladder, crossed graded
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


def _render(name: str) -> str:
    calculator_id, parameters = EXAMPLES[name]
    result = CalculatorRegistry().calculate(calculator_id, parameters)
    return json.dumps(result.model_dump(), indent=2)


def _span(name: str, text: str) -> tuple[int, int]:
    pattern = re.compile(
        rf"(<!-- BEGIN {re.escape(name)} -->\n```json\n)(.*?)(\n```)"
        rf"\n<!-- END {re.escape(name)} -->",
        re.S,
    )
    match = pattern.search(text)
    assert match is not None, f"README.md has no '{name}' marker block"
    return match.start(2), match.end(2)


def _block(name: str, text_from: pathlib.Path = README) -> str:
    text = text_from.read_text()
    start, end = _span(name, text)
    return text[start:end]


@pytest.mark.parametrize("name", sorted(EXAMPLES))
def test_the_readme_payload_example_matches_a_live_call(name: str):
    """Byte-for-byte: the fenced block is `json.dumps(result, indent=2)`."""
    assert _block(name) == _render(name), (
        f"{name} is stale — refresh it with the command in CONTRIBUTING.md"
    )


@pytest.mark.parametrize("name", sorted(EXAMPLES))
def test_each_example_block_is_the_call_it_claims(name: str):
    """A block pasted from a different calculator would stay current and still lie."""
    calculator_id, _ = EXAMPLES[name]
    assert CalculatorRegistry().has_calculator(calculator_id)
    shown = json.loads(_block(name))
    declared = CalculatorRegistry().describe_one(calculator_id)
    assert shown["calculator_id"] == calculator_id
    assert sorted(s["key"] for s in shown["scores"]) == sorted(declared.measure_keys)
    assert shown["headline"] in declared.measure_keys


def test_a_tampered_block_is_caught(tmp_path):
    """Positive control: the comparison above can fail, so it can protect anything.

    The 2026-10 grounding gate printed a clean report while matching nothing, which is
    why every guard carries its own failure case. One character inserted into the real
    payload must make the byte comparison unequal — proving both that the block is read
    from the README and that the rendered text is compared exactly.
    """
    name = sorted(EXAMPLES)[0]
    text = README.read_text()
    marker = '"headline": '
    start = text.index(f"<!-- BEGIN {name} -->")
    cut = text.index(marker, start) + len(marker)
    fake = tmp_path / "README.md"
    fake.write_text(text[:cut] + "X" + text[cut:])
    assert _block(name, fake) != _render(name)
    # And the untampered copy still matches, so the failure is the edit, not the reader.
    assert _block(name, README) == _render(name)


# ---------------------------------------------------------------------------
# The calculator table, pinned to the declarations it summarises
# ---------------------------------------------------------------------------

# Table names and section numbers the README may print for a calculator without
# that calculator's `guideline` block citing the node, each with the reason.
# Mirrors `MATRIX_ONLY_NODES` in `tests/test_matrix_agrees_with_code.py`: a row may
# point at a node the code does not cite, but only in writing, and an entry the
# check never consults is deleted by `test_no_readme_excuse_is_redundant`.
README_ONLY_NODES: dict[str, set[str]] = {
    # The row points at the table its Action ladder is keyed to; the `guideline`
    # block does not cite it, because Table 20 prints referral/listing triggers
    # rather than a band ladder - the same reason it is excused in the matrix.
    "reveal2": {"Table 20"},
}

ROW = re.compile(r"^\| `([a-z][a-z0-9_]*)` \|[^|]*\|[^|]*\|([^|]*)\|([^|]*)\|$")
NAME_TOKEN = re.compile(r"\b(Recommendation Table|Table|Figure)\s+(\d+)")
SECTION_TOKEN = re.compile(r"§\s*([0-9]+(?:\.[0-9]+)*)")
GRADE_TOKEN = re.compile(r"\b(?:Class|Level)\s+(III|IIa|IIb|I|[A-C])\b")


def _table_rows() -> dict[str, tuple[str, str]]:
    rows = {}
    for line in README.read_text().splitlines():
        match = ROW.match(line)
        if match:
            rows[match.group(1)] = (match.group(2), match.group(3))
    return rows


def _cited_names(calculator_id: str) -> tuple[set[str], set[str]]:
    """`(names, sections)` the module's own guideline fields cite."""
    calculator = CalculatorRegistry()._instances[calculator_id]
    fields = " ".join(v for v in calculator.guideline.model_dump().values() if v)
    names: set[str] = set()
    sections: set[str] = set()
    for token in re.findall(r"eh[a-z]{1,2}\d{3}-(?:ILT|T|F|f)\d+|chk_[0-9a-f_]+", fields):
        printed = citation_name(token) or ""
        if match := NAME_TOKEN.search(printed):
            kind, number = match.groups()
            names.add(f"{'Recommendation Table' if kind == 'Recommendation Table' else kind} {number}")
            # `Table 4` is also satisfied by the graph's `Recommendation Table 4`.
            if kind == "Recommendation Table":
                names.add(f"Table {number}")
        if match := re.match(r"Section\s+([0-9]+(?:\.[0-9]+)*)", printed):
            sections.add(match.group(1))
    return names, sections


def _grades(calculator_id: str) -> set[str]:
    """Every class and level token the module itself states, in any field or action."""
    calculator = CalculatorRegistry()._instances[calculator_id]
    text = render_citation(
        " ".join(
            v
            for v in (
                *calculator.guideline.model_dump().values(),
                calculator.description,
            )
            if v
        )
    )
    grades = set(GRADE_TOKEN.findall(text))
    for measure in calculator.measures:
        for action in measure.actions or ():
            grades.update({action.clazz or "", action.level or ""})
        if isinstance(measure.bands, ByInput):
            # A bucket-keyed measure keeps its actions on the bucket, not on the
            # measure, and `score2`, `cha2ds2_vasc` and `geneva` are exactly the
            # rows whose grades a reader would otherwise take on trust.
            for ladder in measure.bands.ladders.values():
                for action in ladder.actions or ():
                    grades.update({action.clazz or "", action.level or ""})
    return {grade for grade in grades if grade}


class TestReadmeTableAgreesWithCode:
    def test_every_table_row_is_a_registered_calculator(self):
        registry = CalculatorRegistry()._instances
        unknown = sorted(set(_table_rows()) - set(registry))
        assert not unknown, f"README table rows name no calculator: {unknown}"

    def test_every_table_or_figure_a_row_names_is_one_the_module_cites(self):
        offenders = []
        for calculator_id, (guideline_cell, _) in _table_rows().items():
            names, _sections = _cited_names(calculator_id)
            excused = README_ONLY_NODES.get(calculator_id, set())
            for kind, number in NAME_TOKEN.findall(guideline_cell):
                token = f"{kind} {number}"
                if token in names or token in excused:
                    continue
                offenders.append((calculator_id, token))
        assert not offenders, (
            f"README table cites tables/figures the declaration does not: {sorted(set(offenders))}"
        )

    def test_every_section_number_a_row_names_is_one_the_module_cites(self):
        offenders = []
        for calculator_id, (guideline_cell, _) in _table_rows().items():
            _names, sections = _cited_names(calculator_id)
            excused = README_ONLY_NODES.get(calculator_id, set())
            for number in SECTION_TOKEN.findall(guideline_cell):
                token = f"§{number}"
                if number in sections or token in excused:
                    continue
                offenders.append((calculator_id, token, sorted(sections)))
        assert not offenders, f"README table cites sections no cited node carries: {offenders}"

    def test_every_grade_a_row_prints_appears_in_the_module(self):
        offenders = []
        for calculator_id, (_guideline_cell, grade_cell) in _table_rows().items():
            allowed = _grades(calculator_id)
            for grade in GRADE_TOKEN.findall(grade_cell):
                if grade in allowed:
                    continue
                offenders.append((calculator_id, grade, sorted(allowed)))
        assert not offenders, f"README table prints grades the code does not: {offenders}"

    def test_no_readme_excuse_is_redundant(self):
        """The waiver list cannot quietly become a blanket waiver."""
        unused = []
        for calculator_id, excused in README_ONLY_NODES.items():
            guideline_cell = _table_rows()[calculator_id][0]
            tokens = {f"{kind} {number}" for kind, number in NAME_TOKEN.findall(guideline_cell)}
            tokens |= {f"§{number}" for number in SECTION_TOKEN.findall(guideline_cell)}
            if not (tokens & excused):
                unused.append((calculator_id, sorted(excused)))
        assert not unused, f"README excuse entries nothing cites: {unused}"


def _refresh(names: list[str]) -> int:
    """Rewrite the payload blocks in place: the checker is the generator.

    `python tests/test_readme_agrees_with_code.py --refresh` after the contract
    changes. One code path renders and verifies, so a refreshed block cannot drift
    from what the guard compares - pasting by hand can.
    """
    wanted = set(names) or set(EXAMPLES)
    unknown = wanted - set(EXAMPLES)
    if unknown:
        print(f"unknown example(s): {sorted(unknown)}", file=sys.stderr)
        return 2
    text = README.read_text()
    changed = 0
    # Right-to-left, so earlier offsets stay valid after each replacement.
    for name, start, end in sorted(
        ((name, *_span(name, text)) for name in wanted),
        key=lambda row: row[1],
        reverse=True,
    ):
        block = _render(name)
        if text[start:end] != block:
            changed += 1
        text = text[:start] + block + text[end:]
    README.write_text(text)
    print(f"refreshed {len(wanted)} block(s), {changed} changed")
    return 0


def test_no_graph_node_id_survives_in_the_readme():
    """A reader sees the name the guideline prints, never the declared id."""
    offenders = sorted(
        set(re.findall(r"(?:tbl|fig|eq)_[a-z0-9]+-[A-Za-z]*\d+|chk_\d{2}_\d{2}_[0-9a-f]{8}", README.read_text()))
    )
    assert not offenders, f"raw node ids in README.md: {offenders}"


if __name__ == "__main__":
    if sys.argv[1:] != ["--refresh"]:
        print("usage: python tests/test_readme_agrees_with_code.py --refresh", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(_refresh([]))
