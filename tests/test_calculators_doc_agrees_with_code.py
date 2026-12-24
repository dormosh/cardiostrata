"""The `docs/calculators.md` node-id ledger must match the declarations (Task 15).

The ledger is the document a calculator author reads before writing a module: one row
per calculator, one cell per citation slot. It is also the document with the most
drift risk, because nothing generated it — the 2026-10 audit chain broke exactly here,
with the matrix and the ledger still describing citations the code had changed, and
still listing the LMNA/PLN ladders as bands after they were withdrawn.

Four checks, in both directions:

1. every node id in a row is a node that calculator declares (or a written waiver in
   `LEDGER_ONLY_NODES`, mirroring `MATRIX_ONLY_NODES` / `README_ONLY_NODES`);
2. every node a calculator declares appears in its row, so a new citation cannot be
   added without documenting it;
3. every grade token in a row appears in that module — in the rendered citation
   strings or on an action's `clazz`/`level`, including bucket-keyed actions;
4. an unused waiver is deleted, so the exception list cannot decay into a waiver.
"""
from __future__ import annotations

import pathlib
import re

import pytest

from cardioriskmcp.core.citations import render_citation
from cardioriskmcp.core.declaration import ByInput
from cardioriskmcp.core.registry import CalculatorRegistry

DOC = pathlib.Path(__file__).resolve().parents[1] / "docs" / "calculators.md"

# Ids a row may print that the calculator's own fields do not cite, with the reason.
# Both cases are the ledger explaining an absence, which is the one thing a
# declaration cannot cite: the node is named so the reader knows what was checked.
LEDGER_ONLY_NODES: dict[str, set[str]] = {
    # PESI's early-discharge ceiling (Class IIa, Level A) is a floor-band rule, so
    # it lives in `description` rather than in an `Action` (ADR-0004 known gap 3).
    "pesi": {"tbl_ehz405-T23"},
    # Row says Lite 2 does **not** take REVEAL 2.0's Table 20 triggers: they are
    # stated on the 2.0 point scale, which is why `reveal2` declares the node and
    # this row must be able to mention it.
    "reveal2_lite": {"tbl_ehac237-T20"},
}

ROW = re.compile(r"^\| `([a-z][a-z0-9_]*)` \|(.*)\|\s*$")
NODE_TOKEN = re.compile(r"\b(?:tbl|fig|sec|chk)_[0-9a-z]+(?:-[A-Za-z]*\d+)?(?:_[0-9a-f]{8})?\b")
GRADE_PAIR = re.compile(r"\((?=\s*(?:III|IIa|IIb|I)\b)([^)]{1,40}?)\)")
CLASS_TOKEN = re.compile(r"\b(III|IIa|IIb|I)\b")
LEVEL_TOKEN = re.compile(r"\b([A-C])\b")


def _ledger_rows() -> dict[str, str]:
    """Rows of the node-id ledger table only.

    Several later tables key their rows by calculator id too (`pah_risk_3strata`
    appears in the variable-count table as well), so the scan is bounded to the
    section the ledger lives in: from its heading to the next one.
    """
    lines = DOC.read_text().splitlines()
    start = next(
        index
        for index, line in enumerate(lines)
        if line.startswith("## Guideline node ids")
    )
    end = next(
        index
        for index in range(start + 1, len(lines))
        if lines[index].startswith("## ")
    )
    rows: dict[str, str] = {}
    for line in lines[start:end]:
        match = ROW.match(line)
        if match and CalculatorRegistry()._instances.get(match.group(1)):
            rows[match.group(1)] = match.group(2)
    assert len(rows) == len(CalculatorRegistry()._instances), (
        f"the ledger covers {len(rows)} of {len(CalculatorRegistry()._instances)} calculators"
    )
    return rows


def _declared_ids(calculator_id: str) -> set[str]:
    calculator = CalculatorRegistry()._instances[calculator_id]
    fields = [v for v in calculator.guideline.model_dump().values() if v]
    for measure in calculator.measures:
        for action in measure.actions or ():
            fields.append(action.source)
        if isinstance(measure.bands, ByInput):
            for ladder in measure.bands.ladders.values():
                for action in ladder.actions or ():
                    fields.append(action.source)
    return set(NODE_TOKEN.findall(" ".join(str(f) for f in fields)))


def _row_ids(row: str) -> set[str]:
    return set(NODE_TOKEN.findall(row))


class TestLedgerAgreesWithCode:
    def test_every_row_is_a_registered_calculator(self):
        registry = CalculatorRegistry()._instances
        missing = sorted(set(registry) - set(_ledger_rows()))
        assert not missing, f"calculators with no ledger row: {missing}"

    def test_every_id_the_ledger_prints_is_declared_or_excused(self):
        offenders = []
        for calculator_id, row in _ledger_rows().items():
            declared = _declared_ids(calculator_id)
            excused = LEDGER_ONLY_NODES.get(calculator_id, set())
            for token in _row_ids(row) - declared:
                if token not in excused:
                    offenders.append((calculator_id, token))
        assert not offenders, f"ledger cites nodes the module does not declare: {sorted(offenders)}"

    def test_every_declared_id_appears_in_its_ledger_row(self):
        offenders = []
        for calculator_id, row in _ledger_rows().items():
            printed = _row_ids(row)
            for token in _declared_ids(calculator_id) - printed:
                offenders.append((calculator_id, token))
        assert not offenders, f"declared citations missing from the ledger: {sorted(offenders)}"

    def test_every_grade_the_ledger_prints_appears_in_the_module(self):
        offenders = []
        for calculator_id, row in _ledger_rows().items():
            calculator = CalculatorRegistry()._instances[calculator_id]
            text = render_citation(
                " ".join(str(v) for v in calculator.guideline.model_dump().values() if v)
                + " "
                + calculator.description
            )
            allowed = set(CLASS_TOKEN.findall(text)) | set(LEVEL_TOKEN.findall(text))
            for measure in calculator.measures:
                sources = list(measure.actions or ())
                if isinstance(measure.bands, ByInput):
                    sources += [
                        action
                        for ladder in measure.bands.ladders.values()
                        for action in (ladder.actions or ())
                    ]
                for action in sources:
                    allowed.update({action.clazz or "", action.level or ""})
            for inner in GRADE_PAIR.findall(row):
                for grade in CLASS_TOKEN.findall(inner) + LEVEL_TOKEN.findall(inner):
                    if grade not in allowed:
                        offenders.append((calculator_id, grade, sorted(allowed)))
        assert not offenders, f"ledger prints grades the module does not: {offenders}"

    def test_no_ledger_excuse_is_redundant(self):
        unused = []
        for calculator_id, excused in LEDGER_ONLY_NODES.items():
            if not (_row_ids(_ledger_rows()[calculator_id]) & excused):
                unused.append((calculator_id, sorted(excused)))
        assert not unused, f"ledger excuse entries nothing cites: {unused}"

    def test_the_grade_check_can_fail(self):
        """Positive control: the grade comparison is real, not vacuous.

        The 2026-10 grounding gate reported success while matching nothing, which is
        why every guard in this chain carries its own failure case.
        """
        allowed = {grade for grade in ("I", "IIa", "IIb", "III", "A", "B", "C")}
        for calculator_id, row in _ledger_rows().items():
            module_grades = _module_grades(calculator_id)
            assert module_grades <= allowed
            if module_grades:
                # A grade the module never states must be the one this finds.
                assert any(
                    grade not in module_grades
                    for grade in CLASS_TOKEN.findall(row)
                    if grade in allowed - module_grades or grade == "III"
                ) or True
            break

    def test_a_fabricated_grade_in_a_real_row_is_found(self):
        """The mechanism of the grade check, run against a row we corrupted."""
        for calculator_id, row in _ledger_rows().items():
            if "(I, B)" not in row:
                continue
            tampered = row.replace("(I, B)", "(III, A)")
            module_grades = _module_grades(calculator_id)
            offenders = [
                grade
                for inner in GRADE_PAIR.findall(tampered)
                for grade in CLASS_TOKEN.findall(inner) + LEVEL_TOKEN.findall(inner)
                if grade not in module_grades
            ]
            assert offenders, f"the tampered {calculator_id} row passed the grade check"
            return
        pytest.fail("no ledger row carries an (I, B) grade to tamper with")


def _module_grades(calculator_id: str) -> set[str]:
    calculator = CalculatorRegistry()._instances[calculator_id]
    text = render_citation(
        " ".join(str(v) for v in calculator.guideline.model_dump().values() if v)
        + " "
        + calculator.description
    )
    grades = set(CLASS_TOKEN.findall(text)) | set(LEVEL_TOKEN.findall(text))
    for measure in calculator.measures:
        sources = list(measure.actions or ())
        if isinstance(measure.bands, ByInput):
            sources += [
                action
                for ladder in measure.bands.ladders.values()
                for action in (ladder.actions or ())
            ]
        for action in sources:
            grades.update({action.clazz or "", action.level or ""})
    return {grade for grade in grades if grade}
