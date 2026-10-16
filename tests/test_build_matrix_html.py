"""Tests for `tools/build_matrix_html.py`'s summary statistics.

The stat bar is derived from the markdown, not written by hand, so a row whose
band cell does not match one of the classifier's prefixes used to vanish from the
counts silently: the 2026-10-14 report showed 11 fully + 5 partially + 16 no-bands
= 32 for 33 calculators, because `reveal2`'s "**Bands no; actions yes**" matched
none of the three prefixes. These tests make the classifier total by construction:
every row lands in exactly one bucket, and an unrecognised cell raises.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

TOOL = pathlib.Path(__file__).resolve().parents[1] / "tools" / "build_matrix_html.py"
MATRIX = pathlib.Path(__file__).resolve().parents[1] / "docs" / "audit" / "esc-calculator-matrix-2026-10.md"


def _load_tool():
    spec = importlib.util.spec_from_file_location("build_matrix_html", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sections():
    tool = _load_tool()
    return tool.parse_sections(MATRIX.read_text()), tool


@pytest.fixture(scope="module")
def tool():
    return _load_tool()


@pytest.fixture(scope="module")
def band_rows(tool):
    """The §B rows, straight from the audited markdown."""
    body = MATRIX.read_text()
    section = body.split("## §B", 1)[1].split("## §C", 1)[0]
    blocks = tool.parse_section(section)
    tables = [b for b in blocks if b[0] == "table"]
    assert len(tables) == 1, f"§B should hold exactly one table, found {len(tables)}"
    return tables[0][2]


class TestClassifyBands:
    def test_band_classes_partition_every_row(self, tool, band_rows):
        """Every §B row lands in exactly one bucket, and none falls through."""
        buckets = tool.classify_bands(band_rows)
        assert set(buckets) == {"fully", "partial", "none"}
        all_rows = [code for bucket in buckets.values() for code in bucket]
        assert len(all_rows) == len(band_rows), "a row was counted twice"
        assert len(set(all_rows)) == len(band_rows), "row codes are not unique"

    def test_the_counts_match_the_audited_distribution(self, tool, band_rows):
        """11 fully grounded, 7 partial, 15 with no ESC bands — 33 in total."""
        buckets = tool.classify_bands(band_rows)
        assert [len(buckets[k]) for k in ("fully", "partial", "none")] == [11, 7, 15]
        assert sum(len(v) for v in buckets.values()) == 33

    def test_reveal2_is_counted_as_partial(self, tool, band_rows):
        """The row the old three-prefix count dropped entirely."""
        buckets = tool.classify_bands(band_rows)
        assert any("reveal2" in code for code in buckets["partial"])

    def test_an_unrecognised_band_cell_raises(self, tool, band_rows):
        """A cell the classifier has never seen is a failure, not a silent gap."""
        tamted = [list(r) for r in band_rows]
        tamted[0][1] = "maybe grounded, who knows"
        with pytest.raises(ValueError, match="unclassified band cell"):
            tool.classify_bands(tamted)

    def test_conflict_count_is_separate_from_absence(self, tool, band_rows):
        """`khorana` has an ESC band that the code's ladder contradicts.

        Counting it as "no ESC bands" without saying so would understate the
        finding, so it is reported as its own number on top of the buckets.
        """
        assert tool.count_band_conflicts(band_rows) == 1


class TestStatsBar:
    def test_stats_bar_bands_sum_to_the_calculator_count(self, tool, band_rows):
        """The headline invariant the 2026-10-14 report violated: 11 + 7 + 15 = 33."""
        buckets = tool.classify_bands(band_rows)
        assert sum(len(v) for v in buckets.values()) == len(band_rows)


class TestVerificationPassRendering:
    """§V and its change markers must come from the generator, not a hand-edited fork."""

    def test_the_v_section_is_parsed_as_a_section(self, tool):
        """`§V` is a section like any other: nav entry, `<section id="sec-v">`."""
        sections = {}
        parts = tool.split_sections(MATRIX.read_text())
        assert "V" in parts, "§V is not picked up by the section splitter"
        assert parts["V"]["name"].startswith("§V")

    def test_a_change_marker_becomes_a_v_chg_cell(self, tool):
        html = tool.render_table(["Calculator", "Grade"], [["`grace2`", "IIa / A ⟦chg⟧"]], "a")
        assert 'class="v-chg"' in html
        assert "⟦chg⟧" not in html
        assert "IIa / A" in html

    def test_an_unmarked_cell_keeps_the_plain_cell(self, tool):
        html = tool.render_table(["Calculator", "Grade"], [["`pesi`", "IIa / B"]], "a")
        assert 'class="v-chg"' not in html
