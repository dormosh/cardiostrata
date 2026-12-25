"""The payload examples a reader learns the result shape from are re-rendered.

Those examples live in `API.md` at the repository root (the README points at it rather
than carrying the full envelopes). A 2026-10 audit found that a reader of the payload
could not tell which edition of a guideline a result rested on, and the copies of the
envelope in the documentation had already drifted behind the code — raw node ids, a stale
`"bands": "tbl_ehac237-T16"`. Every marked block therefore has to equal
`json.dumps(…, indent=2)` for the call registered below, on the same registry the server
uses: result envelopes from `RiskResult.model_dump()`, failures from
`CalculatorError.as_payload()`.

There are no generator scripts. The expected text is computed here and `--refresh`
rewrites the file in place, so a refreshed block cannot be built by a different code path
than the one that checks it. Never paste a payload into a marked block by hand.

Clinical claims about a calculator — which guideline node grades it, what class and level
it carries, which band floors it uses — are pinned to the code in
`tests/test_calculators_doc_agrees_with_code.py`, against `CALCULATORS.md`, which is where
those claims are stated per score. What this file pins is the shape of a real response,
plus the README's category summary of which calculators exist.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

import pytest

from cardioriskmcp.core.errors import CalculatorError
from cardioriskmcp.core.registry import CalculatorRegistry
from tests.helpers.docs import find_node_ids

ROOT = pathlib.Path(__file__).resolve().parents[1]
API_DOC = ROOT / "API.md"
README = ROOT / "README.md"

# name -> (calculator_id, parameters). Chosen for what the one full envelope has to show,
# so changing this is changing what the API reference teaches:
#   cha2ds2_vasc — a banded points measure, a sex-keyed ladder, crossed graded actions,
#                  the standing superseded-instrument warning, and the README's own
#                  worked example. The partial-input case (`pah_risk_3strata`) is
#                  described in prose there, and pinned as behaviour by
#                  tests/test_pah_risk_3strata.py: a second 200-line envelope would double
#                  the document to teach a contract rule the tables already state.
RESULT_EXAMPLES: dict[str, tuple[str, dict]] = {
    "api-payload-1": (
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
}

# name -> (error code, calculator_id, parameters). A failure documented wrong is a
# contract documented wrong, so the error block is rendered live too.
ERROR_EXAMPLES: dict[str, tuple[str, str, dict]] = {
    "api-error-invalid-input": (
        "invalid_input",
        "cha2ds2_vasc",
        {"age": 67, "systolic_bp": 140},
    ),
}

ALL_EXAMPLES = sorted(RESULT_EXAMPLES) + sorted(ERROR_EXAMPLES)


def _render(name: str) -> str:
    if name in RESULT_EXAMPLES:
        calculator_id, parameters = RESULT_EXAMPLES[name]
        result = CalculatorRegistry().calculate(calculator_id, parameters)
        return json.dumps(result.model_dump(), indent=2)
    _code, calculator_id, parameters = ERROR_EXAMPLES[name]
    try:
        CalculatorRegistry().calculate(calculator_id, parameters)
    except CalculatorError as error:
        return json.dumps(error.as_payload(), indent=2)
    raise AssertionError(f"{name}: {calculator_id} stopped reporting an error")


def _span(name: str, text: str) -> tuple[int, int]:
    pattern = re.compile(
        rf"(<!-- BEGIN {re.escape(name)} -->\n```json\n)(.*?)(\n```)"
        rf"\n<!-- END {re.escape(name)} -->",
        re.S,
    )
    match = pattern.search(text)
    assert match is not None, f"API.md has no '{name}' marker block"
    return match.start(2), match.end(2)


def _block(name: str, text_from: pathlib.Path = API_DOC) -> str:
    text = text_from.read_text()
    start, end = _span(name, text)
    return text[start:end]


@pytest.mark.parametrize("name", ALL_EXAMPLES)
def test_the_documented_payload_example_matches_a_live_call(name: str):
    """Byte-for-byte: the fenced block is `json.dumps(result, indent=2)`."""
    assert _block(name) == _render(name), (
        f"{name} is stale — refresh with "
        f'"python tests/test_payload_examples_agree_with_code.py --refresh"'
    )


@pytest.mark.parametrize("name", sorted(RESULT_EXAMPLES))
def test_each_result_block_is_the_call_it_claims(name: str):
    """A block pasted from a different calculator would stay current and still lie."""
    calculator_id, _ = RESULT_EXAMPLES[name]
    assert CalculatorRegistry().has_calculator(calculator_id)
    shown = json.loads(_block(name))
    declared = CalculatorRegistry().describe_one(calculator_id)
    assert shown["calculator_id"] == calculator_id
    assert sorted(s["key"] for s in shown["scores"]) == sorted(declared.measure_keys)
    assert shown["headline"] in declared.measure_keys


@pytest.mark.parametrize("name", sorted(ERROR_EXAMPLES))
def test_each_error_block_carries_the_code_it_claims(name: str):
    """An error example with the wrong code, or a success pasted in, is a lie."""
    code, calculator_id, _ = ERROR_EXAMPLES[name]
    shown = json.loads(_block(name))
    assert shown["ok"] is False, f"{name} is not an error payload"
    assert shown["error"]["code"] == code
    assert shown["error"]["calculator_id"] == calculator_id


@pytest.mark.parametrize("name", ALL_EXAMPLES)
def test_a_tampered_block_is_caught(tmp_path, name: str):
    """Positive control: the comparison above can fail, so it can protect anything.

    The 2026-10 grounding gate printed a clean report while matching nothing, which is
    why every guard carries its own failure case. One character inserted into the real
    payload must make the byte comparison unequal — proving both that the block is read
    from the document and that the rendered text is compared exactly.
    """
    text = API_DOC.read_text()
    marker = '"headline": ' if name in RESULT_EXAMPLES else '"code": '
    start = text.index(f"<!-- BEGIN {name} -->")
    cut = text.index(marker, start) + len(marker)
    fake = tmp_path / "API.md"
    fake.write_text(text[:cut] + "X" + text[cut:])
    assert _block(name, fake) != _render(name)
    # And the untampered copy still matches, so the failure is the edit, not the reader.
    assert _block(name, API_DOC) == _render(name)


# ---------------------------------------------------------------------------
# The README's category summary, pinned to the registry
# ---------------------------------------------------------------------------

CALCULATOR_ID = re.compile(r"`([a-z][a-z0-9_]+)`")


def _readme_calculator_ids(text: str | None = None) -> list[str]:
    """Every calculator id named in the README's category table, in order."""
    text = README.read_text() if text is None else text
    start = text.index("## Available calculators")
    end = text.index("\n## ", start + 1)
    rows = [
        line
        for line in text[start:end].splitlines()
        if line.startswith("|") and not set(line) <= set("|- ")
    ]
    assert len(rows) > 1, "the README category table has no rows; this check proves nothing"
    return [found for row in rows[1:] for found in CALCULATOR_ID.findall(row)]


def test_the_readme_category_summary_names_every_calculator():
    """The README lists calculators by id, so the list cannot quietly go stale.

    Only membership is checked here: the clinical claims the old README matrix made
    (nodes, classes, levels) now live in `CALCULATORS.md` and are pinned to the code per
    card by `tests/test_calculators_doc_agrees_with_code.py`.
    """
    registered = set(CalculatorRegistry()._instances)
    listed = _readme_calculator_ids()
    assert len(listed) == len(set(listed)), "a calculator appears twice in the table"
    missing = sorted(registered - set(listed))
    unknown = sorted(set(listed) - registered)
    assert not (missing or unknown), (
        f"README category table: missing {missing}, not registered {unknown}"
    )


def test_a_dropped_calculator_is_reported():
    """Positive control: one removed id must be the only finding."""
    text = README.read_text()
    tampered = text.replace("`khorana`", "`…`", 1)
    assert tampered != text, "the fixture's assumption about the table is stale"
    registered = set(CalculatorRegistry()._instances)
    listed = _readme_calculator_ids(tampered)
    assert sorted(registered - set(listed)) == ["khorana"], listed
    assert not sorted(set(listed) - registered)
    # And the untampered table passes the same scan.
    assert not (registered - set(_readme_calculator_ids()))


# ---------------------------------------------------------------------------
# Names, not node ids
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "document", [README, API_DOC], ids=["README.md", "API.md"]
)
def test_no_graph_node_id_survives_in_the_document(document: pathlib.Path):
    """A reader sees the name the guideline prints, never the declared id.

    The pattern and its positive control live in `tests/helpers/docs.py`, where the
    `CALCULATORS.md` guard uses the same scan.
    """
    offenders = find_node_ids(document.read_text())
    assert not offenders, f"raw node ids in {document.relative_to(ROOT)}: {offenders}"


# ---------------------------------------------------------------------------
# Refresh
# ---------------------------------------------------------------------------

def _refresh(names: list[str]) -> int:
    """Rewrite the payload blocks in place: the checker is the generator.

    `python tests/test_payload_examples_agree_with_code.py --refresh` after the contract
    changes. One code path renders and verifies, so a refreshed block cannot drift from
    what the guard compares — pasting by hand can.
    """
    wanted = set(names) or set(ALL_EXAMPLES)
    unknown = wanted - set(ALL_EXAMPLES)
    if unknown:
        print(f"unknown example(s): {sorted(unknown)}", file=sys.stderr)
        return 2
    text = API_DOC.read_text()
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
    API_DOC.write_text(text)
    print(f"refreshed {len(wanted)} block(s), {changed} changed")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] != ["--refresh"]:
        print(
            "usage: python tests/test_payload_examples_agree_with_code.py --refresh",
            file=sys.stderr,
        )
        raise SystemExit(2)
    raise SystemExit(_refresh([]))
