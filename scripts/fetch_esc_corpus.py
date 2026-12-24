#!/usr/bin/env python3
"""Provenance for the ESC guideline index snapshot in `docs/audit/esc-index/`.

Every citation in this repository resolves against `nodes.jsonl`, so a reader has to
be able to answer two questions about it: where did it come from, and is the copy in
front of me the copy that was audited. This script answers the second without a
network (`--check`, which is what CI runs) and the first from the live corpus
(`--verify-ids`, which re-resolves rows against the guideline server).

    python scripts/fetch_esc_corpus.py --check            # checksum the evidence subset
    python scripts/fetch_esc_corpus.py --verify-ids [N]   # re-resolve N rows live
    python scripts/fetch_esc_corpus.py --episode ehad192 --grow   # add new nodes

The checked artifact is `cited_nodes.jsonl` (tracked, 100 rows). `nodes.jsonl` is the
full local index; `--check` cross-reports it when present and never requires it.

The snapshot is an **index**, not the guideline text: each row carries an id, the
episode, the node type, the printed table/figure label and number, the section path,
and two flags. No `content` field is ever written - the full-text node bodies stay in
the corpus. See `docs/audit/esc-index/PROVENANCE.md` and THIRD_PARTY_NOTICES.md.

Requires the ESC guideline MCP server for `--verify-ids` and `--grow`; `--check` is
offline. Configured in `.omp/mcp.json` (`esc-guidelines`, default URL below).
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import pathlib
import sys
from contextlib import asynccontextmanager

ROOT = pathlib.Path(__file__).resolve().parents[1]
INDEX_DIR = ROOT / "docs" / "audit" / "esc-index"

# Two files, deliberately kept apart. `cited_nodes.jsonl` is the tracked evidence
# subset: the corpus rows for every node this repository cites, 100 rows, the artifact
# CI and the test suite can rely on. `nodes.jsonl` is the complete 19,823-row index
# read from the corpus server; it is large and it is ESC-derived content, so it stays
# local and out of git (see PROVENANCE.md). Every mode here works on the subset; the
# full file is used only when it happens to be present.
NODES = INDEX_DIR / "cited_nodes.jsonl"
FULL_NODES = INDEX_DIR / "nodes.jsonl"
EPISODES = INDEX_DIR / "episodes.json"

# The ten fields the snapshot carries, in the order each JSON line writes them.
ROW_KEYS = (
    "id",
    "episode",
    "type",
    "family",
    "number",
    "title",
    "label",
    "path_string",
    "is_what_is_new",
    "has_footnotes",
)

DEFAULT_MCP_URL = "http://127.0.0.1:8081/mcp"

# Fail fast when the corpus server is not running: the offline mode needs no client.
DEFAULT_CONNECT_TIMEOUT = 15.0


def row_from_node(node: dict) -> dict:
    """Project a corpus node dict onto the snapshot's index fields."""
    return {key: node.get(key) for key in ROW_KEYS}


def canonical_sha256(rows: list[dict]) -> str:
    """Order-independent digest: rows sorted by (episode, id), keys in ROW_KEYS order.

    A live re-fetch returns nodes in corpus traversal order, so a byte digest of the
    file would report a change that is only a reordering. This digest moves only when
    a row's content moves.
    """
    ordered = sorted(rows, key=lambda row: (row.get("episode") or "", row.get("id") or ""))
    payload = "\n".join(
        json.dumps({key: row.get(key) for key in ROW_KEYS}, sort_keys=False)
        for row in ordered
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def read_rows(path: pathlib.Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def digest_of(path: pathlib.Path) -> str:
    return canonical_sha256(read_rows(path))


def check() -> int:
    rows = read_rows(NODES)
    digest = canonical_sha256(rows)
    episodes = json.loads(EPISODES.read_text())
    expected = None
    provenance = INDEX_DIR / "PROVENANCE.md"
    if provenance.exists():
        for line in provenance.read_text().splitlines():
            if line.startswith("canonical-sha256:"):
                expected = line.split(":", 1)[1].strip()
    print(f"evidence subset: {len(rows)} rows, {len(episodes)} episodes")
    print(f"canonical-sha256: {digest}")
    if FULL_NODES.exists():
        full = read_rows(FULL_NODES)
        print(f"full snapshot present: {len(full)} rows, "
              f"canonical-sha256 {canonical_sha256(full)}")
        missing = {row["id"] for row in rows} - {row["id"] for row in full}
        if missing:
            print(f"cited rows absent from the full snapshot: {sorted(missing)}",
                  file=sys.stderr)
            return 1
    else:
        print(f"full snapshot not present ({FULL_NODES.relative_to(ROOT)} is local-only)")
    bad_keys = [row["id"] for row in rows if tuple(row) != ROW_KEYS]
    if bad_keys:
        print(f"rows with unexpected field order/set: {len(bad_keys)}", file=sys.stderr)
        return 1
    bodies = [row["id"] for row in rows if "content" in row]
    if bodies:
        print(f"rows carrying guideline body text: {len(bodies)}", file=sys.stderr)
        return 1
    if expected is None:
        print("PROVENANCE.md records no canonical-sha256", file=sys.stderr)
        return 1
    if expected != digest:
        print(f"snapshot drifted from PROVENANCE.md ({expected})", file=sys.stderr)
        return 1
    print("snapshot matches PROVENANCE.md")
    return 0


@asynccontextmanager
async def _connect(url: str, timeout: float = DEFAULT_CONNECT_TIMEOUT):
    """Open the corpus client, or explain what has to be running first."""
    from fastmcp import Client

    client = Client(url, timeout=timeout, init_timeout=timeout)
    try:
        async with client:
            yield client
    except Exception as exc:  # connection refused, auth, transport mismatch
        raise SystemExit(
            f"cannot reach the ESC guideline MCP server at {url}: {exc}\n"
            "The live modes (``--verify-ids``, ``--grow``) need that server running; "
            "``--check`` is offline and is what CI runs. The URL and its transport "
            "live in .omp/mcp.json under `esc-guidelines`."
        ) from exc


async def _verify(limit: int | None, url: str, timeout: float) -> int:
    rows = read_rows(NODES)
    if limit:
        rows = rows[:limit]
    async with _connect(url, timeout) as client:
        missing: list[str] = []
        changed: list[tuple[str, list[str]]] = []
        for row in rows:
            result = await client.call_tool("get_node", {"node_id": row["id"]})
            node = result.data if isinstance(result.data, dict) else json.loads(result.content[0].text)
            if not node or node.get("id") is None:
                missing.append(row["id"])
                continue
            fresh = row_from_node(node)
            diff = [k for k in ROW_KEYS if fresh.get(k) != row.get(k)]
            if diff:
                changed.append((row["id"], diff))
        print(f"re-resolved: {len(rows)}  missing: {len(missing)}  changed: {len(changed)}")
        for row_id, diff in changed[:20]:
            print(f"  {row_id}: {diff}")
        for row_id in missing[:20]:
            print(f"  unresolved: {row_id}")
    return 1 if (missing or changed) else 0


async def _grow(episode: str, url: str, timeout: float) -> int:
    """Discover every node of one episode and add any the snapshot lacks.

    Discovery walks `get_children` (cheap: id, type, title); each new id is then
    fetched with `get_node` to fill the printed label, number and section path.
    """
    # `--grow` appends to the full local snapshot, never to the tracked subset: the
    # subset is evidence for citations that exist, and adding a whole episode's nodes
    # to it would put un-cited ESC labels into git.
    target = FULL_NODES if FULL_NODES.exists() else NODES
    rows = read_rows(target)
    have = {row["id"] for row in rows if row["episode"] == episode}
    async with _connect(url, timeout) as client:
        queue = [""]
        discovered: list[str] = []
        toc = await client.call_tool("get_toc", {"episode": episode})
        for entry in toc.data or []:
            queue.append(entry["id"])
        while queue:
            node_id = queue.pop(0)
            if not node_id:
                continue
            children = (await client.call_tool("get_children", {"node_id": node_id, "episode": episode})).data or []
            for child in children:
                if child["id"] not in discovered:
                    discovered.append(child["id"])
                    queue.append(child["id"])
        new_ids = [node_id for node_id in discovered if node_id not in have]
        print(f"{episode}: {len(discovered)} nodes live, {len(new_ids)} not in the snapshot")
        for node_id in new_ids:
            node = (await client.call_tool("get_node", {"node_id": node_id, "episode": episode})).data
            rows.append(row_from_node(node))
    rows.sort(key=lambda row: (row["episode"], row["id"]))
    target.write_text("".join(json.dumps(row) + "\n" for row in rows))
    print(f"wrote {len(rows)} rows to {target.name}; re-run --check and update PROVENANCE.md")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="checksum the snapshot offline")
    parser.add_argument("--verify-ids", nargs="?", const=0, type=int, default=None,
                        help="re-resolve N rows against the live corpus (0/omitted = all)")
    parser.add_argument("--grow", metavar="EPISODE", help="discover and add one episode's nodes")
    parser.add_argument("--url", default=DEFAULT_MCP_URL, help="corpus MCP endpoint")
    parser.add_argument("--timeout", type=float, default=DEFAULT_CONNECT_TIMEOUT)
    args = parser.parse_args()
    if args.check or not (args.verify_ids is not None or args.grow):
        return check()
    if args.grow:
        return asyncio.run(_grow(args.grow, args.url, args.timeout))
    return asyncio.run(_verify(args.verify_ids or None, args.url, args.timeout))


if __name__ == "__main__":
    raise SystemExit(main())
