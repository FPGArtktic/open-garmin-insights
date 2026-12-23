"""The official MCP SDK client, pointed at the application as a separately started process.

`mcp.robot` speaks JSON-RPC by hand through a test client, which proves the server answers what
this project thinks the protocol is. This library proves something else: that a client written by
someone else -- the SDK's own `mcp.Client`, which external programs are built on -- connects over
real HTTP, completes its handshake, and reads the tools and their errors as the contract says.

Keywords return plain data; the suite asserts.

Describes: `src/open_garmin_insights/mcp_server.py` as seen from outside the process.
"""

from __future__ import annotations

import asyncio
from typing import Any

from mcp import Client


def _url(port: int | str) -> str:
    return f"http://127.0.0.1:{int(port)}/mcp"


class OgiMcpClient:
    """One SDK client session per keyword, opened and closed against a running application."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def connect_an_mcp_client(self, port: int | str) -> dict[str, Any]:
        """Open a session and report what the handshake and the tool list said."""

        async def run() -> dict[str, Any]:
            async with Client(_url(port)) as client:
                tools = await client.list_tools()
                info = client.server_info
                return {
                    "server": info.name if info else None,
                    "instructions": client.instructions or "",
                    "tools": sorted(tool.name for tool in tools.tools),
                }

        return asyncio.run(run())

    def call_a_tool_through_an_mcp_client(
        self, port: int | str, name: str, **arguments: Any
    ) -> dict[str, Any]:
        """Call one tool in a fresh session; numbers given as text are sent as numbers."""

        def value(raw: Any) -> Any:
            if isinstance(raw, str):
                for kind in (int, float):
                    try:
                        return kind(raw)
                    except ValueError:
                        pass
            return raw

        async def run() -> dict[str, Any]:
            async with Client(_url(port)) as client:
                result = await client.call_tool(name, {k: value(v) for k, v in arguments.items()})
                return {
                    "is_error": bool(result.is_error),
                    "structured": result.structured_content,
                    "text": " ".join(getattr(part, "text", "") for part in result.content),
                }

        return asyncio.run(run())
