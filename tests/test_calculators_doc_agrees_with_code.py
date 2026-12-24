"""`CALCULATORS.md` is pinned to the declarations a payload is built from.

The document is prose a reader trusts for clinical decisions: which guideline stands
behind a score, with what class and level, what bands a result uses, which inputs are
required. Every one of those facts is also machine-readable in the package, so this file
checks the document against the code instead of trusting it to have been kept in step -
the failure mode that made the 2026-10 matrix wrong for months while the code was right.

What is *not* pinned here is the 2026-12-24 verification prose (ESC standing, printed
quotes, provenance verdicts). That is a dated snapshot of a reading of the ESC corpus and
cannot be re-derived from this repository; it is checked for internal consistency - no raw
node id survives, every rendered name is one this package can render - rather than against
a live query.
"""

from __future__ import annotations

import pathlib
import re

import pytest

from cardioriskmcp.core.citations import citation_name, render_citation
from cardioriskmcp.core.citation_index import NODE_LABELS
from cardioriskmcp.core.registry import CalculatorRegistry

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC = ROOT / "CALCULATORS.md"

CARD = re.compile(r"^### (?P<acronym>.+)$", re.M)
HEADING = re.compile(r"^#{2,3} ", re.M)
MODULE_ID = re.compile(r"— module `(?P<id>[a-z0-9_]+)`\.")
DEVELOPED = re.compile(r"^\*\*Developed in\*\* — (?P<citation>.+)$", re.M)
REQUIRED = re.compile(
    r"^\*\*Inputs\*\* — (?P<required>\d+) required(?:, (?P<optional>\d+) optional|, none optional)$",
    re.M,
)
GLANCE_ROW = re.compile(r"^\| \*\*([^*|]+)\*\* \|", re.M)
REQUIRED_LIST = re.compile(r"^Required: (?P<fields>.+)$", re.M)
NODE_ID = re.compile(r"\b(?:tbl|fig|chk|sec)_[A-Za-z0-9_]+(?:-[A-Za-z0-9]+)*\b")
GRADE = re.compile(r"Class (I|IIa|IIb|III), Level (A|B|C)")
FLOOR = re.compile(r"`(?P<slug>[a-z_]+)` (?:(?P<low>[-\d.]+)–< (?P<high>[-\d.]+)|(?P<op>[<>]=?) (?P<value>[-\d.]+))")


def _text() -> str:
    return DOC.read_text()


def _cards() -> dict[str, str]:
    """The document's cards, read from the file on disk."""
    return _cards_in(_text())


def _cards_in(text: str) -> dict[str, str]:
    """Card body keyed by module id, in document order.

    A card ends at the next heading of *either* level: the last card in a group is
    followed by the next `##` section, and reading past it would make the following
    prose part of that calculator's claims.
    """
    bodies: dict[str, str] = {}
    starts = [match for match in HEADING.finditer(text)]
    for match in CARD.finditer(text):
        following = [other.start() for other in starts if other.start() > match.end()]
        end = min(following) if following else len(text)
        body = text[match.end() : end]
        declared_as = MODULE_ID.search(body)
        if declared_as:
            bodies[declared_as.group("id")] = body
    return bodies


@pytest.fixture
def registry() -> dict:
    return CalculatorRegistry()._instances


# ── Coverage ────────────────────────────────────────────────────────────────

def test_the_document_covers_every_registered_calculator(registry):
    cards = _cards()
    assert set(cards) == set(registry), {
        "missing": sorted(set(registry) - set(cards)),
        "extra": sorted(set(cards) - set(registry)),
    }


def test_every_card_names_a_registered_module():
    ids = MODULE_ID.findall(_text())
    assert len(ids) == len(set(ids)), "a module id appears in two cards"


def test_the_at_a_glance_table_has_one_row_per_calculator(registry):
    text = _text()
    start = text.index("## At a glance")
    end = text.index("\n## ", start + 1)
    rows = GLANCE_ROW.findall(text[start:end])
    assert len(rows) == len(registry), f"{len(rows)} glance rows for {len(registry)} calculators"


# ── The facts a reader acts on ──────────────────────────────────────────────

def test_each_card_declares_the_papers_development_reference(registry):
    """The citation in prose is the citation in the payload, character for character."""
    rendered = {
        calc_id: render_citation(registry[calc_id].guideline.primary_publication)
        for calc_id in registry
    }
    bodies = _cards()
    for calc_id, body in bodies.items():
        match = DEVELOPED.search(body)
        assert match, f"{calc_id}: no **Developed in** line"
        assert match.group("citation").strip() == rendered[calc_id].strip(), (
            f"{calc_id}: the document's citation differs from primary_publication"
        )


def test_each_card_lists_the_inputs_the_schema_requires(registry):
    bodies = _cards()
    for calc_id, body in bodies.items():
        fields = registry[calc_id].get_input_model().model_fields
        required = [name for name, field in fields.items() if field.is_required()]
        counts = REQUIRED.search(body)
        assert counts, f"{calc_id}: no **Inputs** line"
        assert int(counts.group("required")) == len(required), (
            f"{calc_id}: the card says {counts.group('required')} required, the schema says {len(required)}"
        )
        optional = [name for name, field in fields.items() if not field.is_required()]
        stated = counts.group("optional")
        assert (int(stated) if stated else 0) == len(optional), (
            f"{calc_id}: optional input count drifted"
        )
        listed = REQUIRED_LIST.search(body)
        assert listed, f"{calc_id}: no 'Required:' line"
        printed = listed.group("fields").strip()
        if printed.lower().startswith("none"):
            assert required == [], f"{calc_id}: the card says none, the schema requires {required}"
        else:
            assert [name.strip(" `") for name in printed.split(",")] == required, (
                f"{calc_id}: the required list does not match the schema"
            )


def _floor_offenders(text: str, registry: dict) -> list[str]:
    """Every band edge printed in a card must be a floor some ladder declares."""
    offenders: list[str] = []
    bodies = _cards_in(text)
    for calc_id, body in bodies.items():
        declared: set[float] = set()
        for measure in registry[calc_id].measures:
            ladder = measure.bands
            if ladder is None or not hasattr(ladder, "bands") and not hasattr(ladder, "ladders"):
                continue
            rungs = ladder.bands if hasattr(ladder, "bands") else [
                band for blk in ladder.ladders.values() for band in blk.band.bands
            ]
            declared.update(band.at_least for band in rungs if band.at_least is not None)
        # Only backticked slug patterns match, so the band-ladder cells are what this
        # scans - prose about unpublished strata stays out of it.
        for match in FLOOR.finditer(body):
            for value in (match.group("value"), match.group("high"), match.group("low")):
                if value is None:
                    continue
                if float(value) not in declared:
                    offenders.append(
                        f"{calc_id}: the card prints a band edge {value} that no ladder declares"
                    )
    return offenders


def test_every_band_floor_in_the_document_is_a_declared_floor(registry):
    offenders = _floor_offenders(_text(), registry)
    assert not offenders, offenders


def test_every_grade_the_document_prints_is_a_declared_grade(registry):
    """A class/level in the document must be in the code, or be verification prose.

    Actions are the hard case: a grade on an `Action` reaches a payload. Prose grades
    (`guideline.recommendation` and the verification notes) may describe a grade the
    module deliberately does not carry, which the card has to say out loud - so the
    check is that the grade exists somewhere in the declarations or in a sentence that
    says it is keyed elsewhere.
    """
    offenders = []
    for calc_id, body in _cards().items():
        declared = set()
        for measure in registry[calc_id].measures:
            sources = list(measure.actions or [])
            ladder = measure.bands
            if hasattr(ladder, "ladders"):
                sources += [
                    a for blk in ladder.ladders.values() for a in (blk.actions or [])
                ]
            for action in sources:
                if action.clazz and action.level:
                    declared.add((action.clazz, action.level))
        # A grade in the document is legitimate if the code carries it on an Action or
        # names it in a citation field. The document may not assert one the code never
        # mentions: that would be a grade with no declaration behind the sentence.
        declared_text = render_citation(
            " ".join(
                filter(
                    None,
                    [
                        registry[calc_id].guideline.recommendation,
                        registry[calc_id].guideline.bands,
                        registry[calc_id].guideline.definition,
                    ],
                )
            )
        )
        for clazz, level in GRADE.findall(body):
            if (clazz, level) in declared:
                continue
            if f"Class {clazz}, Level {level}" in declared_text:
                continue
            offenders.append((calc_id, f"Class {clazz}, Level {level}"))
    assert not offenders, f"grades the document asserts with no declared action: {offenders}"


# ── Names, not node ids ─────────────────────────────────────────────────────

def test_no_graph_node_id_survives_in_the_document():
    offenders = sorted(set(NODE_ID.findall(_text())))
    assert not offenders, f"raw node ids in CALCULATORS.md: {offenders}"


def test_every_rendered_table_or_figure_name_is_one_the_package_can_render():
    """The document names 'Recommendation Table 41'; that name has to come from somewhere."""
    known = {citation_name(node) for node in NODE_LABELS}
    known.discard(None)
    printed = set(re.findall(r"\b(?:Recommendation Table|Table|Figure) \d+", _text()))
    # The card text names nodes with their titles in parentheses; compare bare labels.
    bare = {re.match(r"(.+? \d+)", name).group(1) for name in known}
    unexplained = sorted(name for name in printed if name not in bare)
    assert not unexplained, f"names the index cannot produce: {unexplained}"


# ── Positive control ────────────────────────────────────────────────────────

def test_a_stale_card_is_reported(registry):
    """The checks can fail, so they can protect anything.

    One changed band floor in one card must be the only offender reported: proof that
    the floor scan reads the document and that it is the declaration it disagrees with.
    Without a control, a green run would mean nothing - the 2026-10 grounding gate
    matched no files at all and printed a clean report.
    """
    original = _cards()["pesi"]
    tampered = original.replace("`high` 106–< 126", "`high` 100–< 126")
    assert tampered != original, "the fixture's assumption about the PESI card is stale"
    text = _text().replace(original, tampered)
    offenders = _floor_offenders(text, registry)
    assert [item for item in offenders if item.startswith("pesi")] == [
        "pesi: the card prints a band edge 100 that no ladder declares"
    ], offenders
    # And the untampered document passes the same scan.
    assert not _floor_offenders(_text(), registry)
