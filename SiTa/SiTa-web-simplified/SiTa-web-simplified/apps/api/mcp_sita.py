"""
Launcher so Hermes can start the MCP server by absolute path.

Hermes spawns stdio MCP servers without setting a working directory, so
`python -m app.mcp_server` would fail to find the package. This file fixes sys.path
from its own location and then hands over.

Registered with:
  hermes mcp add sita --command <python.exe> --args <absolute path to this file>

Use the Python that has this project's dependencies installed, not the Hermes venv.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.mcp_server import server  # noqa: E402

if __name__ == "__main__":
    server.run(transport="stdio")
