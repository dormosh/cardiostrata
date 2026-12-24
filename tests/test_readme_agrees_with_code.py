"""The README's payload examples are generated, so they cannot age (Task 14).

`docs/audit/esc-grounding-2026-10.md` §D5 found that a reader of the payload could
not tell which edition of a guideline a result rested on; the README is the other
place a reader learns the shape of a result, and its copies of the envelope had
already drifted behind the code (raw node ids, a stale `"bands": "tbl_ehac237-T16"`).
These tests re-render every marked example through the same registry the server uses
and fail on any difference, which is what
`scripts/gen_readme_examples.py --check` reports outside the suite.
"""
from __future__ import annotations

import importlib.util
import pathlib
import re

import pytest

from cardioriskmcp.core.citations import citation_name, render_citation
from cardioriskmcp.core.declaration import ByInput
from cardioriskmcp.core.registry import CalculatorRegistry

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "gen_readme_examples.py"
README = ROOT / "README.md"

_spec = importlib.util.spec_from_file_location("gen_readme_examples", SCRIPT)
generator = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(generator)


def _block(name: str) -> str:
    # Read through the generator so a test can point it at a copy.
    text = generator.README.read_text()
    for found, start, end in generator.blocks(text):
        if found == name:
            return text[start:end]
    raise AssertionError(f"no {name} block in README.md")


@pytest.mark.parametrize("name", sorted(generator.EXAMPLES))
def test_the_readme_payload_example_matches_a_live_call(name: str):
    """Byte-for-byte: the fenced block is `json.dumps(result, indent=2)`."""
    assert _block(name) == generator.render(name), (
        f"{name} is stale - run `python scripts/gen_readme_examples.py`"
    )


@pytest.mark.parametrize("name", sorted(generator.EXAMPLES))
def test_each_example_block_is_the_call_it_claims(name: str):
    """A block pasted from a different calculator would stay current and still lie."""
    import json

    calculator_id, _ = generator.EXAMPLES[name]
    assert CalculatorRegistry().has_calculator(calculator_id)
    shown = json.loads(_block(name))
    declared = CalculatorRegistry().describe_one(calculator_id)
    assert shown["calculator_id"] == calculator_id
    assert sorted(s["key"] for s in shown["scores"]) == sorted(declared.measure_keys)
    assert shown["headline"] in declared.measure_keys


def test_a_tampered_block_is_caught(tmp_path, monkeypatch):
    """Positive control: the comparison above can fail, so it can protect anything.

    The 2026-10 grounding gate printed a clean report while matching nothing, which
    is why every guard in this plan carries its own failure case.
    """
    text = README.read_text()
    name = sorted(generator.EXAMPLES)[0]
    marker = '"headline": '
    start = text.index(f"<!-- BEGIN {name} -->")
    cut = text.index(marker, start) + len(marker)
    tampered = text[:cut] + "X" + text[cut:]
    fake = tmp_path / "README.md"
    fake.write_text(tampered)
    monkeypatch.setattr(generator, "README", fake)
    assert _block(name) != generator.render(name)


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


def test_no_graph_node_id_survives_in_the_readme():
    """A reader sees the name the guideline prints, never the declared id."""
    offenders = sorted(
        set(re.findall(r"(?:tbl|fig|eq)_[a-z0-9]+-[A-Za-z]*\d+|chk_\d{2}_\d{2}_[0-9a-f]{8}", README.read_text()))
    )
    assert not offenders, f"raw node ids in README.md: {offenders}"
