"""Run CardioRiskMCP without installing it: adds the repo root to sys.path.

Equivalent to the `cardioriskmcp` console script the package installs; flags are the
same (`--stdio`, `--host`, `--port`).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cardioriskmcp.server import main

if __name__ == "__main__":
    raise SystemExit(main())
