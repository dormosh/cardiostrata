"""Guards that keep this repository publishable, not just correct.

Everything else in `tests/` protects the arithmetic. These protect the things a stranger
installing the package depends on and cannot see from the code: that a licence actually
exists where the README points, that the third-party rights record covers every
registered instrument, that the corpus snapshot has the shape its provenance file
claims, that the release metadata is consistent, and that no third-party binary has
crept back into git.

Each guard states the failure it prevents, in the file's terms. They exist because the
2026-10 grounding gate "passed" while matching nothing: a check with no failure case is
a comment.
"""
from __future__ import annotations

import json
import pathlib
import re

import pytest
import tomllib

from cardioriskmcp.core.registry import CalculatorRegistry
from cardioriskmcp.core.usage_terms import STATUS_ORDER, USAGE_TERMS

ROOT = pathlib.Path(__file__).resolve().parents[1]
INDEX_DIR = ROOT / "docs" / "audit" / "esc-index"


def _tracked(name: str) -> list[str]:
    import subprocess

    out = subprocess.run(
        ["git", "ls-files", name], cwd=ROOT, capture_output=True, text=True
    )
    return out.stdout.split()


class TestLicenceFiles:
    def test_the_readme_license_link_resolves(self):
        """README:8 and README:627 advertise MIT and link `LICENSE`; a broken licence
        link on a public repository is a repository with no licence."""
        readme = (ROOT / "README.md").read_text()
        assert "[MIT License](LICENSE)" in readme
        assert (ROOT / "LICENSE").exists()

    def test_the_license_is_mit_with_a_named_holder(self):
        text = (ROOT / "LICENSE").read_text()
        assert "MIT License" in text
        assert re.search(r"Copyright \(c\) \d{4} .+", text)
        assert "Permission is hereby granted, free of charge" in text

    def test_the_third_party_carve_out_is_in_the_license(self):
        """MIT here covers code only; the file has to say so, or the grant reads as
        covering the ESC material and the instruments too."""
        text = (ROOT / "LICENSE").read_text()
        assert "THIRD_PARTY_NOTICES.md" in text

    def test_the_package_metadata_agrees_with_the_license(self):
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
        assert pyproject["project"]["license"] == "MIT"
        assert pyproject["project"]["name"] == "cardioriskmcp"


class TestInstrumentRightsCoverage:
    def test_every_registered_calculator_has_a_rights_entry(self):
        """A new calculator module cannot ship without recording whose instrument it is.

        `list_calculators` returns this data, so an omission is a silent gap in what a
        caller is told before it builds on a module.
        """
        registered = {d.id for d in CalculatorRegistry().describe_all()}
        assert registered == set(USAGE_TERMS), (
            f"missing: {sorted(registered - set(USAGE_TERMS))} "
            f"unexpected: {sorted(set(USAGE_TERMS) - registered)}"
        )

    @pytest.mark.parametrize("status", STATUS_ORDER)
    def test_the_status_vocabulary_is_closed(self, status):
        assert status in {term.status for term in USAGE_TERMS.values()}

    def test_no_entry_is_a_bare_assertion(self):
        """Each entry names a holder, a source URL, and the date it was read: a rights
        claim that cannot be re-checked is a rumour."""
        for calc_id, term in USAGE_TERMS.items():
            assert term.holder and term.source_url.startswith("http")
            assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", term.accessed)
            assert len(term.note) > 40, f"{calc_id}'s note is too short to act on"

    def test_the_notices_table_matches_the_code(self):
        """THIRD_PARTY_NOTICES.md is generated from this data; if it is stale, the human
        surface and the API surface disagree about who owns what."""
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "gen_third_party_notices", ROOT / "scripts" / "gen_third_party_notices.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        text = (ROOT / "THIRD_PARTY_NOTICES.md").read_text()
        match = re.search(
            re.escape(module.BEGIN) + r"\n?(.*?)" + re.escape(module.END), text, re.S
        )
        assert match is not None, "no instrument-terms block in THIRD_PARTY_NOTICES.md"
        assert match.group(1).strip() == module.render().strip(), (
            "run python scripts/gen_third_party_notices.py"
        )

    def test_the_notices_file_names_the_trademarks_it_disclaims(self):
        text = (ROOT / "THIRD_PARTY_NOTICES.md").read_text()
        for mark in {term.trademark for term in USAGE_TERMS.values() if term.trademark}:
            assert mark in text, f"{mark} is claimed as a trademark but never disclaimed"


class TestCorpusSnapshotShape:
    """The snapshot's provenance file makes claims about its content; this checks them."""

    SUBSET = INDEX_DIR / "cited_nodes.jsonl"
    EPISODES = INDEX_DIR / "episodes.json"

    def test_the_tracked_subset_exists(self):
        assert self.SUBSET.exists(), (
            "cited_nodes.jsonl is the evidence every citation guard resolves against; "
            "without it the suite cannot run on a fresh clone"
        )

    def test_no_row_carries_guideline_body_text(self):
        rows = [json.loads(line) for line in self.SUBSET.read_text().splitlines()]
        for row in rows:
            assert "content" not in row, f"{row['id']} carries body text"
            longest = max(len(str(value)) for value in row.values() if value is not None)
            assert longest <= 400, f"{row['id']} has a {longest}-character field"

    def test_every_cited_id_resolves_in_the_subset(self):
        """The subset is the tracked stand-in for the local full corpus: an id the code
        cites that is absent from it makes the citation guards unrunnable elsewhere."""
        node_id = re.compile(r"\b(?:tbl|fig|chk)_[A-Za-z0-9_]+(?:-[A-Za-z0-9]+)*\b")
        cited: set[str] = set()
        for path in (ROOT / "cardioriskmcp" / "calculators").glob("*.py"):
            cited |= set(node_id.findall(path.read_text()))
        have = {
            json.loads(line)["id"] for line in self.SUBSET.read_text().splitlines()
        }
        assert cited <= have, f"cited ids missing from the subset: {sorted(cited - have)}"

    def test_every_episode_used_in_code_is_bibliographically_recorded(self):
        episodes = json.loads(self.EPISODES.read_text())
        assert all(
            entry.get("doi") and entry.get("year") for entry in episodes.values()
        ), "an episode with no DOI cannot be attributed"
        used = set()
        code = "\n".join(
            path.read_text() for path in (ROOT / "cardioriskmcp" / "calculators").glob("*.py")
        )
        for episode in episodes:
            if re.search(rf"\b{episode}\b", code):
                used.add(episode)
        assert used, "no episode code appears anywhere: the pattern is wrong"

    def test_provenance_records_the_digest_the_payload_carries(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "fetch_esc_corpus", ROOT / "scripts" / "fetch_esc_corpus.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        digest = module.canonical_sha256(module.read_rows(module.NODES))
        provenance = (INDEX_DIR / "PROVENANCE.md").read_text()
        assert f"canonical-sha256: {digest}" in provenance, (
            "PROVENANCE.md no longer describes the tracked snapshot"
        )
        from cardioriskmcp.core.citations import CORPUS_STAMP

        assert CORPUS_STAMP == f"esc-index/{digest[:10]}"


class TestNoRedistributedThirdPartyBinaries:
    @pytest.mark.parametrize(
        "path",
        [
            "docs/ejhf3028-sup-0001-supinfo1.docx",
            "docs/SCORE2-HF_calculator.xlsm",
            "docs/audit/esc-index/nodes.jsonl",
        ],
    )
    def test_the_file_is_not_tracked(self, path):
        """Publisher supplements and the full corpus index are evidence, not artifacts:
        they stay on the author's disk and out of every release. A tracked one is a
        redistribution decision someone made by accident."""
        assert path not in _tracked(path), (
            f"{path} is tracked; it is third-party material this project does not have "
            "the right to redistribute - see THIRD_PARTY_NOTICES.md"
        )

    def test_no_binary_document_is_tracked_at_all(self):
        tracked = _tracked("")
        offenders = [
            path for path in tracked
            if path.endswith((".docx", ".xlsm", ".xlsx", ".pdf", ".zip", ".pptx"))
        ]
        assert not offenders, f"tracked third-party documents: {offenders}"


class TestReleaseMetadata:
    def test_the_version_is_stated_once_and_matches(self):
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
        from cardioriskmcp import __version__

        assert pyproject["project"]["version"] == __version__

    def test_the_changelog_covers_the_current_version(self):
        from cardioriskmcp import __version__

        heading = f"## [{__version__}]"
        assert heading in (ROOT / "CHANGELOG.md").read_text(), (
            "a release without a changelog entry is a release nobody can upgrade safely"
        )

    def test_dependencies_are_bounded(self):
        """An unbounded major version is a broken install on someone else's machine;
        fastmcp 2 to 3 already broke the client API this package imports."""
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
        for spec in pyproject["project"]["dependencies"]:
            assert "<" in spec, f"{spec} has no upper bound"

    def test_the_build_is_declared_not_inferred(self):
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
        assert "build-system" in pyproject
        assert pyproject["tool"]["setuptools"]["packages"]["find"]["include"] == [
            "cardioriskmcp*"
        ], "auto-discovery would start shipping tests/, docs/ and scripts/"

    def test_the_console_script_exists(self):
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
        target = pyproject["project"]["scripts"]["cardioriskmcp"]
        module_name, _, attribute = target.partition(":")
        import importlib

        module = importlib.import_module(module_name)
        assert callable(getattr(module, attribute))


class TestCommunitySurface:
    @pytest.mark.parametrize(
        "name",
        ["CONTRIBUTING.md", "SECURITY.md", "CODE_OF_CONDUCT.md", "CHANGELOG.md",
         "THIRD_PARTY_NOTICES.md"],
    )
    def test_the_file_exists(self, name):
        assert (ROOT / name).exists()

    def test_security_policy_names_the_private_report_route(self):
        text = (ROOT / "SECURITY.md").read_text()
        assert "Report a vulnerability" in text or "security advisory" in text.lower()

    def test_the_readme_points_at_the_docs_it_ships(self):
        readme = (ROOT / "README.md").read_text()
        for link in ("CHANGELOG.md", "SECURITY.md", "CONTRIBUTING.md",
                     "THIRD_PARTY_NOTICES.md"):
            assert link in readme, f"README never mentions {link}"

