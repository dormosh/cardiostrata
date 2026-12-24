# PROVENANCE — the ESC guideline index snapshot

`docs/audit/esc-index/` is the evidence base for every citation in this repository:
`cardioriskmcp/core/citation_index.py` resolves a declared node id to the name the
guideline prints, and `tests/test_core_citations.py` rejects a citation that resolves
against nothing. Both read the two files documented here, so a reader has to be able
to answer two questions about them: where they came from, and whether the copy in
front of them is the copy that was audited.

## Two artifacts, and why they are separated

`cited_nodes.jsonl` is **tracked**: the 100 corpus rows for every node this repository
cites — in the calculator modules, in the 33 audit files, and in the matrix. It is the
artifact CI and the test suite rely on, and it is what
`cardioriskmcp/core/citation_index.py` is generated from.

`nodes.jsonl` is **local and gitignored**: the complete 19,823-row index read from the
corpus server. It is large, and its `title` and `path_string` fields are ESC-derived
content; the subset carries the same fields for the nodes whose claims this repository
actually makes, which is the narrow form the audit needs. `scripts/fetch_esc_corpus.py`
rebuilds the full file against a running corpus server, and `--check` cross-reports it
when it happens to be present.

Each row in either file:

| field | meaning |
|---|---|
| `id` | graph node id: `tbl_ehad194-T21`, `fig_ehac237-f9`, `chk_049_06_73aaf57c`, `sec_028_02_...` |
| `episode` | the guideline it belongs to (the EHJ article code, e.g. `ehad194`) |
| `type` | `section` / `table` / `figure` / `recommendation` / `chunk` … |
| `family`, `number` | printed numbering family (`T`, `ILT`) and number, which is what `Table 21` vs `Table ILT21` turns on |
| `title`, `label` | the title and printed caption label as the article sets them (`Recommendation Table 10`) |
| `path_string` | the section path the node sits under, e.g. `5.2 Indications for intervention` |
| `is_what_is_new` | true for the "New recommendations"/change tables, which record what moved between editions rather than a live recommendation |
| `has_footnotes` | whether the node carries footnote text |

It carries **no article prose**. There is no `content` field, and
`tests/test_publishable_repo.py` fails the build if one ever appears; the longest field
in either file is 348 characters. What is stored is the *address book*: identifiers,
printed labels, section paths — enough to check a citation by hand, not enough to read a
guideline.

`episodes.json` — 42 guidelines, each with `episode`, `short_title`, `full_title`,
`year` and `doi`. It is the bibliographic half of the provenance: every episode code
used anywhere in this repo maps to a citable article.

## Source and capture

- **Underlying works.** The 2015–2026 ESC and ESC/EACTS, ESC/ERS, ESC/EAS guideline
  articles published in *European Heart Journal* (Oxford Academic), each identified by
  DOI in the table at the foot of this file.
- **How the index was built.** By enumerating a node-graph corpus server over its MCP
  tool surface (`list_guidelines`, `get_toc`, `get_children`, `get_node`,
  `list_tables`, `list_figures`, `search`) and keeping only the ten index fields above.
  The corpus server is **not** part of this repository; `.omp/mcp.json` records the
  endpoint a development machine used (server name `esc-guidelines`).
- **Captured** 2026-10-14, during the audit planned in
  `docs/superpowers/plans/2026-10-14-esc-grounding-audit.md`.

## Checksums

```
file-sha256 (cited_nodes.jsonl):  7b0c98a6c7577fa66abf317947f282eefcfc6080e49a60528d7a9d6d9e239a05
file-sha256 (episodes.json):      f773f89d9559ac23ee468397123141ada396c44f93f6443ce6677152b9fe2810
file-sha256 (nodes.jsonl, local): e37c2c07acb7a66b6911840b788663f420569c655fbfe72099468045585de95d
```

A file hash moves when a row is appended at a different position, so it is recorded for
reference only; the canonical digest below is the one that gates.

canonical-sha256: ed4c6b298d728e4c4a70231dc60b05660f0193d1ce84f636cd8c0ecfb85a26da

That line is the one `scripts/fetch_esc_corpus.py --check`, `tests/test_core_errors.py`
and the payload's `provenance.corpus_stamp` compare against: the canonical digest of
`cited_nodes.jsonl`, computed with rows sorted by (`episode`, `id`) and each written with
the ten fields in order. Sorting is why the digest is canonical rather than a file hash —
a re-fetch returns nodes in corpus traversal order, so a byte digest would report a
change that is only a reordering. For reference, the full local index's canonical digest
is `f919e8f2210ab453a526644763714e2df7e2378e43e245b7ddaee8b7566f4952`; it moves when the
corpus itself changes, which is the signal to re-read the audits.

```
python scripts/fetch_esc_corpus.py --check            # offline, what CI runs
python scripts/fetch_esc_corpus.py --verify-ids 500   # re-resolve rows live
python scripts/fetch_esc_corpus.py --episode ehad192 --grow
```

`--verify-ids` asks the corpus server for each row again and reports any id that no
longer resolves or whose printed label changed — the check to run when a new guideline
edition lands and the audits must be re-read. `--grow` walks one episode's tree and
appends the nodes the snapshot lacks, so a newly published table can be cited without
rebuilding the whole index. Both live modes need a running corpus server; `--check`
does not. After either live mode, run `python scripts/gen_citation_index.py` and update the digest
above; the tracked subset only needs new rows when the repository starts citing a node
it did not cite before.

## Reading an id back without the corpus

The id grammar is the published numbering, so a reader holding the article can check any
citation by hand: `tbl_ehad194-T21` is Table 21 of `ehad194`
([10.1093/eurheartj/ehad194](https://doi.org/10.1093/eurheartj/ehad194)),
`fig_ehac237-f9` is Figure 9 of `ehac237`, `ILT` numbers are the dedicated
recommendation tables, and `chk_*` ids are prose nodes internal to the corpus, which is
why every citation of one quotes the sentence in full. METHOD rule 8 is the warning that
a figure number printed in body text is **not** the graph's figure id.

## Terms and quotation policy

The identifiers and captions here are reproduced so that a clinical claim in this
repository can be checked against its source; the articles themselves remain the
property of the ESC and Oxford Academic, and anyone re-hosting this snapshot must
satisfy themselves as to the publisher's terms. Where this repository quotes guideline
sentences — in `docs/audit/esc-grounding/`,
`docs/audit/esc-calculator-matrix-2026-10.md` and `docs/calculators.md` — the quotation
is the shortest span that settles the finding, is set in quotation marks, and names the
node it came from. Those files are audit records: they exist to show a disagreement, not
to stand in for the guideline. Rights questions, takedown requests, and the instrument
terms that constrain the calculators themselves are handled in
`THIRD_PARTY_NOTICES.md`.
