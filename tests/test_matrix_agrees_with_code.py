"""The matrix must not disagree with the calculators it describes.

The 2026-10 audit chain is `code declaration` → `docs/audit/esc-grounding/<id>.md`
→ `esc-calculator-matrix-2026-10.md` → `.html`. The matrix reads the code, so a
code defect is reproduced faithfully and an audit verdict is lost — which is how
`euroscore_ii`'s `>8% → TAVI` action survived a grounding audit that had already
rejected it, and how `grace2` was reported as "no source found" while its module
carried a better citation than the report gave it credit for.

These three invariants close that gap:

1. every node id the matrix cites for a calculator is a node that calculator's own
   `guideline` declaration cites, unless the matrix names it for a reason recorded
   in `MATRIX_ONLY_NODES`;
2. every recommendation class the matrix prints for a calculator appears in that
   calculator's `guideline.recommendation`;
3. every node id in the §G evidence index resolves in the episode graph it is
   filed under.
"""

from __future__ import annotations

import pathlib
import re

import pytest

from cardioriskmcp.core.registry import CalculatorRegistry

MATRIX = pathlib.Path(__file__).resolve().parents[1] / "docs" / "audit" / "esc-calculator-matrix-2026-10.md"
NODE_GRAPHS = pathlib.Path("/home/noman/projects/esc-scraper/node_graphs")

# Node ids the matrix cites for a calculator without that calculator's `guideline`
# block citing them. Each entry states why the matrix is right to cite it; an entry
# with no reason is a defect in one direction or the other.
MATRIX_ONLY_NODES: dict[str, set[str]] = {
    # §A/§B prose about the *score's* literature and about neighbouring nodes that
    # the declaration deliberately does not anchor on.
    "euroscore_ii": {"ehab368", "chk_103_02", "T4"},
    "grace2": {"fig_ehad191-f8", "chk_084_02"},
    "khorana": {"chk_072_06"},
    "score2_diabetes": {"T12"},
    "pah_risk_3strata": {"chk_054_01"},
    "duke_treadmill": {"chk_021_03"},
    "rcri": {"chk_028_02", "T6"},
    "dapt": {"T3"},
    "precise_dapt": {"T3"},
    "reveal2": {"T20"},
    "reveal2_lite": {"T20"},
    "pah_risk_4strata": {"T20"},
    "has_bled": {"T29"},
    "cha2ds2_vasc": {"T29"},
    "life_hf": {"chk_024_01"},
    "life_preserved": {"chk_024_01"},
    "score2_hf": {"chk_024_01"},
    "smart2_hf": {"chk_024_01"},
    "pesi": {"T7", "T8"},
    "spesi": {"T7", "T8"},
    "geneva": {"T5"},
    "hcm_risk_scd": {"ILT23"},
    "lmna_risk_vta": {"chk_068_05", "T21"},
    "pln_risk": {"chk_074_02", "T21"},
    "lqts_diagnostic_score": {"T10"},
    "smart": {"chk_019_22"},
    "framingham_hard_chd": {"ehae179"},
    "qrisk3": {"ehab484"},
    "prevent_cvd_base10y": {"chk_024_01"},
}

NODE_ID = re.compile(
    r"\b(?:tbl_)?(eh[a-z]{2}\d{3})-(ILT\d+|T\d+|F\d+|f\d+)\b"
    r"|\b(chk_[0-9a-f_]+)\b"
    r"|\b(fig_[a-z0-9]+-[fF]\d+)\b"
    r"|\b(?<![\w-])(ILT\d+|T\d+)\b(?!-)"
)
CLASS_TOKEN = re.compile(r"(?<![A-Za-z])(III|IIa|IIb|I)(?![A-Za-z0-9])")


def _sections() -> dict[str, dict]:
    spec = None
    import importlib.util

    tool_path = pathlib.Path(__file__).resolve().parents[1] / "tools" / "build_matrix_html.py"
    spec = importlib.util.spec_from_file_location("build_matrix_html", tool_path)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool.split_sections(MATRIX.read_text())


def _rows(section: str) -> list[list[str]]:
    tables = _sections()[section]["tables"]
    assert tables, f"§{section} has no table"
    return tables[0][1]


def _calculator_id(cell: str) -> str:
    return cell.strip().strip("`")


@pytest.fixture(scope="module")
def registry() -> dict:
    return CalculatorRegistry()._instances


def _node_ids(text: str) -> set[str]:
    found = set()
    for match in NODE_ID.finditer(text):
        token = next(g for g in match.groups() if g)
        found.add(token)
    return found


class TestMatrixCitationsAgreeWithCode:
    def test_every_node_the_matrix_cites_is_declared_or_excused(self, registry):
        offenders = []
        for section in ("A", "B"):
            for row in _rows(section):
                cid = _calculator_id(row[0])
                if cid not in registry:
                    offenders.append((section, cid, "not a registered calculator"))
                    continue
                declared = " ".join(
                    v for v in registry[cid].guideline.model_dump().values() if v
                )
                excused = MATRIX_ONLY_NODES.get(cid, set())
                for cell in row[1:]:
                    for node in _node_ids(cell):
                        if node in declared or node.split("-")[-1] in declared:
                            continue
                        if any(node == e or node.endswith(e) or e in node for e in excused):
                            continue
                        offenders.append((section, cid, node))
        assert not offenders, f"matrix cites nodes no declaration cites: {sorted(set(offenders))}"

    def test_every_class_the_matrix_prints_appears_in_the_declaration(self, registry):
        offenders = []
        for row in _rows("A"):
            cid = _calculator_id(row[0])
            if cid not in registry:
                continue
            grade_cell = row[5] if len(row) > 5 else ""
            if "no class" in grade_cell.lower() or "no grade" in grade_cell.lower():
                continue
            declared = registry[cid].guideline.recommendation or ""
            for cls in set(CLASS_TOKEN.findall(grade_cell.replace("Class", " "))):
                if f"Class {cls}" not in declared and f"({cls}," not in declared:
                    offenders.append((cid, cls, declared[:60]))
        assert not offenders, f"matrix prints a grade the code does not carry: {offenders}"


class TestEvidenceIndexResolves:
    """§G is the audit's claim that every cited node exists. It was clean; keep it so."""

    @pytest.mark.skipif(
        not NODE_GRAPHS.is_dir(),
        reason="the ESC node-graph corpus is not installed at /home/noman/projects/esc-scraper/node_graphs",
    )
    def test_every_evidence_index_node_resolves_in_its_episode(self):
        missing = []
        for row in _rows("G"):
            node, episode = row[0].strip().strip("`"), row[1].strip()
            if not node or not episode:
                continue
            graph = NODE_GRAPHS / f"{episode}_node_graph.json"
            if not graph.is_file():
                missing.append((node, episode, "no such episode"))
                continue
            import json

            data = json.loads(graph.read_text())
            nodes = data["nodes"]
            ids = set(nodes) if isinstance(nodes, dict) else {n.get("id") for n in nodes}
            if node not in ids:
                missing.append((node, episode, "no such node"))
        assert not missing, f"§G cites nodes that do not resolve: {missing}"

    def test_the_evidence_index_covers_every_registered_calculator(self, registry):
        cited = set()
        for row in _rows("G"):
            for cid in row[4].split(","):
                cited.add(cid.strip())
        assert set(registry) <= cited, f"calculators with no evidence row: {sorted(set(registry) - cited)}"
