"""Run CardioMCP server without pip install."""
import sys
from pathlib import Path

# Add project root to sys.path so cardiomcp package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cardiomcp.server import run_streamable_http

if __name__ == "__main__":
    print("Starting CardioMCP server...")
    run_streamable_http()
