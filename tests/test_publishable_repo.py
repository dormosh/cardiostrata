"""Guards that keep this repository publishable, not just correct.

Everything else in `tests/` protects the arithmetic. These protect the things a stranger
installing the package depends on and cannot see from the code: that a licence actually
exists where the README points, that the third-party rights record covers every
registered instrument and matches the notices table in full, that the release metadata
is consistent, that every link in the README resolves, and that no third-party binary
has crept back into git.

Each guard states the failure it prevents, in the file's terms. They exist because the
2026-10 grounding gate "passed" while matching nothing: a check with no failure case is
a comment.
"""
from __future__ import annotations

import pathlib
import re
import shutil
import subprocess

import pytest
import tomllib

from cardioriskmcp.core.registry import CalculatorRegistry
from cardioriskmcp.core.usage_terms import STATUS_ORDER, USAGE_TERMS

ROOT = pathlib.Path(__file__).resolve().parents[1]


# The audit chain that used to live under `docs/` (the guideline-node evidence subset
# and its provenance file) is not in this repository any more, so the guards that read
# it are gone with it. What they proved is now proved against the shipped artifact
# instead: `tests/test_core_citations.py` resolves every citation against
# `cardioriskmcp/core/citation_index.py`, and `tests/test_core_errors.py` pins that
# index's digest to the stamp every payload carries. The evidence and the tools that
# derived it are in the release that last shipped them: `git show v0.3.0 --stat`.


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
        """The table in `THIRD_PARTY_NOTICES.md` and `usage_terms.py` are one document.

        The table used to be rendered by `scripts/gen_third_party_notices.py`, which is
        no longer in the repository, so the check parses it instead: a row that drifts
        from the module — a status quietly softened, a holder dropped, a source URL
        swapped — fails the build, exactly as the generator's `--check` step did.
        """
        rows = _notices_rows()
        assert set(rows) == set(USAGE_TERMS), (
            f"the notices table covers {len(rows)} instruments, usage_terms covers "
            f"{len(USAGE_TERMS)}; only in the table: "
            f"{sorted(set(rows) - set(USAGE_TERMS))}; only in code: "
            f"{sorted(set(USAGE_TERMS) - set(rows))}"
        )
        for calc_id, term in USAGE_TERMS.items():
            row = rows[calc_id]
            for field, expected in (
                ("status", term.status),
                ("holder", term.holder),
                ("trademark", term.trademark or ""),
                ("source_url", term.source_url),
                ("accessed", term.accessed),
            ):
                assert row[field] == expected, f"{calc_id}: {field} drifted from the table"

    def test_the_notices_file_names_the_trademarks_it_disclaims(self):
        text = (ROOT / "THIRD_PARTY_NOTICES.md").read_text()
        for mark in {term.trademark for term in USAGE_TERMS.values() if term.trademark}:
            assert mark in text, f"{mark} is claimed as a trademark but never disclaimed"


class TestNoDanglingReferences:
    """A repository whose documentation moved must not keep pointing at it.

    Every live document and source comment here names files by path. After the 2026-12-24
    layout change the most likely defect was not a broken behaviour but a broken pointer:
    a comment telling a contributor to read `docs/calculators.md`, or a CI step running a
    script that no longer exists. Three exemptions, each tested below:
    `CHANGELOG.md` records paths as they were at the time; a revision-qualified path
    (`git show v0.3.0:scripts/...`) is a claim about history, which stays true; and a
    **gitignored** path is something this project publishes on purpose — the publisher
    supplement behind `life_hf` and the SCORE2-HF workbook are cited by local path in
    `THIRD_PARTY_NOTICES.md` and in those modules, with their DOI and md5 beside them,
    precisely so a reader can fetch and check them.
    """

    SCANNED = (
        ["README.md", "CONTRIBUTING.md", "SECURITY.md", "CODE_OF_CONDUCT.md",
         "THIRD_PARTY_NOTICES.md", "AGENTS.md", "pyproject.toml"]
        + [str(path.relative_to(ROOT)) for path in (ROOT / "cardioriskmcp").rglob("*.py")]
        + [str(path.relative_to(ROOT)) for path in (ROOT / ".github").rglob("*")
           if path.is_file()]
    )
    # An optional revision prefix marks a claim about history ("`git show
    # v0.3.0:docs/adr/README.md`"), which stays true after the file leaves the tree; a
    # bare path is a claim about this checkout. Only the second kind can be broken.
    PATH_LIKE = re.compile(
        r"(?:(?P<rev>\bv[\d.]+|[0-9a-f]{7,40}):)?"
        r"(?P<path>\b(?:docs|scripts|tools)/[A-Za-z0-9_./*-]+)"
    )
    # The JSON-RPC example in the README says `"method": "tools/call"`. That is an MCP
    # method name, not a path.
    NOT_PATHS = {"tools/call", "tools/list"}

    def test_no_live_file_points_at_a_deleted_path(self):
        broken = self._broken(ROOT)
        assert not broken, (
            "references to paths this repository no longer carries: "
            f"{sorted(broken.items())[:6]}"
        )

    def test_the_guard_fires_on_a_dead_pointer(self, tmp_path):
        """Positive control, through the same helper: one dead pointer in one scanned file
        must be reported, and reported as the only finding. Without this, the scan
        passing would mean nothing — the 2026-10 grounding gate matched no files at all
        and still reported a clean audit."""
        import subprocess

        shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        (tmp_path / ".gitignore").write_text("docs/private-supplement.xlsm\n")
        (tmp_path / "CONTRIBUTING.md").write_text(
            "Read docs/audit/does-not-exist.md before changing a grade.\n"
            "The old text is in `git show v0.3.0:docs/audit/does-not-exist.md`.\n"
            "Compare against docs/private-supplement.xlsm, kept local and gitignored.\n"
        )
        # Exactly one of the three pointers is a defect: the history-qualified mention of
        # the same path stays true (that is how deleted files are cited here), and the
        # gitignored one is unpublished by design, with its DOI and checksum beside it.
        assert self._broken(tmp_path) == {
            "CONTRIBUTING.md": ["docs/audit/does-not-exist.md"]
        }

    @classmethod
    def _broken(cls, root: pathlib.Path) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for name in cls.SCANNED:
            path = root / name
            if not path.exists():
                continue
            text = path.read_text(errors="ignore")
            tokens = sorted(
                {m.group("path") for m in cls.PATH_LIKE.finditer(text) if m.group("rev") is None}
            )
            for token in tokens:
                candidate = token.rstrip(".,:)")
                if candidate.endswith("*") or candidate in cls.NOT_PATHS:
                    continue
                if (root / candidate).exists() or cls._git_ignored(root, candidate):
                    continue
                found.setdefault(name, []).append(token)
        return found

    @staticmethod
    def _git_ignored(root: pathlib.Path, candidate: str) -> bool:
        """True when git says the path is intentionally not tracked."""
        out = subprocess.run(
            ["git", "check-ignore", "-q", candidate],
            cwd=root, capture_output=True, text=True,
        )
        return out.returncode == 0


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

    def test_every_calculator_names_its_development_paper(self):
        """`primary_publication` is set for all 33, with a year and an identifier.

        The paper is the only source for coefficients and cut-offs that no ESC node
        prints, and it travels in every payload as `guideline.primary_publication`, so
        a reader can reach it from a result. An instrument with no derivation paper of
        its own (CHA2DS2-VA) says so inside the field rather than leaving it null.
        """
        instances = CalculatorRegistry()._instances
        assert len(instances) == 33, "a calculator appeared or vanished; update this doc's table"
        for calc_id in sorted(instances):
            publication = instances[calc_id].guideline.primary_publication
            assert publication, f"{calc_id} declares no primary_publication"
            assert re.search(r"(19|20)\d{2}", publication), f"{calc_id}: no year: {publication}"
            assert re.search(r"PMID \d+|doi:", publication), (
                f"{calc_id}: no PubMed/DOI identifier: {publication}"
            )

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
        ], "auto-discovery would start shipping tests/ and any directory added later"

    def test_the_readme_badge_matches_the_version(self):
        """The badge is the first thing a reader sees and the last thing anyone updates:
        it advertised 0.3.0 for three releases running."""
        from cardioriskmcp import __version__

        badges = re.findall(
            r"shields\.io/badge/release-(?P<version>[0-9.]+)-",
            (ROOT / "README.md").read_text(),
        )
        assert badges == [__version__], (
            f"the README release badge says {badges or 'nothing'}; the package is {__version__}"
        )

    def test_the_readme_headline_counts_are_true(self):
        """Two numbers the README leads with, both readable from the registry: how many
        calculators there are, and how many carry a recommendation class as payload data.
        The middle number on that line — how many instruments a guideline grades their
        use of — is a reading of the corpus, not of the code, and `CALCULATORS.md` states
        the standing per card; pinning it here would only pin this sentence."""
        instances = CalculatorRegistry()._instances
        graded = 0
        for instance in instances.values():
            actions: list = []
            for measure in instance.measures:
                actions += list(measure.actions or [])
                ladder = getattr(measure.bands, "ladders", None)
                if ladder:
                    actions += [a for rung in ladder.values() for a in (rung.actions or [])]
            if any(action.clazz for action in actions):
                graded += 1

        readme = (ROOT / "README.md").read_text()
        headline = re.search(
            r"<strong>(?P<count>\d+) calculators .*?(?P<graded>\d+) carrying that grade as data",
            readme,
            re.S,
        )
        assert headline, "the README no longer leads with the counts this test pins"
        assert int(headline.group("count")) == len(instances), (
            f"the README says {headline.group('count')} calculators; the registry has "
            f"{len(instances)}"
        )
        assert int(headline.group("graded")) == graded, (
            f"the README says {headline.group('graded')} carry a class as data; the code "
            f"carries {graded}"
        )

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

    def test_the_readme_links_the_documents_it_ships(self):
        readme = (ROOT / "README.md").read_text()
        for name in ("CHANGELOG.md", "SECURITY.md", "CONTRIBUTING.md",
                     "THIRD_PARTY_NOTICES.md", "LICENSE"):
            assert f"]({name})" in readme, f"README never links {name}"

    def test_every_local_link_in_the_readme_resolves(self):
        """A README that points at a deleted file is a defect, not a typo.

        Walks every relative link and image source rather than asserting a fixed list,
        so removing a document cannot leave the README claiming it exists.
        """
        readme = (ROOT / "README.md").read_text()
        targets = set(re.findall(r"\]\(([^)#\s]+)\)", readme))
        targets |= set(re.findall(r'src="([^"]+)"', readme))
        broken = sorted(
            target
            for target in targets
            if not target.startswith(("http://", "https://", "mailto:", "#"))
            and not (ROOT / target).exists()
        )
        assert broken == [], f"README links to paths that do not exist: {broken}"


NOTICES_ROW = re.compile(
    r"^\| `(?P<id>[a-z0-9_]+)` \| (?P<status>[a-z_]+) \| (?P<holder>.*) \| "
    r"(?P<trademark>—|`[^`]+`) \| (?P<esc>yes|no) \| "
    # `[^|]+`, not `[^)]+`: a DOI can contain parentheses — the Lancet DOI in the
    # `precise_dapt` row is `10.1016/S0140-6736(17)30146-9`.
    r"\[source\]\((?P<url>[^|]+)\) \| (?P<accessed>\d{4}-\d{2}-\d{2}) \|$",
    re.M,
)


def _tracked(name: str) -> list[str]:
    """Paths git actually tracks, so "not in the release" can be checked literally."""
    out = subprocess.run(
        ["git", "ls-files", name], cwd=ROOT, capture_output=True, text=True
    )
    return out.stdout.split()


def _notices_rows() -> dict[str, dict[str, str]]:
    """The instrument table, parsed rather than regenerated."""
    text = (ROOT / "THIRD_PARTY_NOTICES.md").read_text()
    rows = {
        match.group("id"): {
            "status": match.group("status"),
            "holder": match.group("holder"),
            # The generator wrote an em dash for "no trademark claimed"; compare it to
            # the empty string the module uses.
            "trademark": "" if match.group("trademark") == "—" else match.group("trademark").strip("`"),
            "source_url": match.group("url"),
            "accessed": match.group("accessed"),
        }
        for match in NOTICES_ROW.finditer(text)
    }
    assert rows, "no instrument rows parsed; this check would prove nothing"
    return rows

