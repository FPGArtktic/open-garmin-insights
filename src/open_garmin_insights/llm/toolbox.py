"""The built-in assistant's tools: the MCP server's own, called in the same process.

The assistant is given exactly the list an external MCP client sees, with the same names, the
same descriptions and the same argument schemas, and every call goes through the same
`MCPServer.call_tool` that validates the arguments and runs the function. There is no second list
to keep in step and no second path that could skip a check: a rule enforced in the tool contract
holds for Claude Desktop and for this screen alike, because it is one contract.

Calls run **one after another**, never at once. A model may ask for two tools in one reply, and
two ``query_sql`` calls at once would meet that tool's own one-at-a-time lock and the second would
be refused for a reason the model cannot act on.

Describes: this module. See ``docs/dev/architecture.md``.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)

#: The most of one tool result a model is sent, in characters. ``query_sql`` alone may return
#: about 200 kB, and a local model's context is a few thousand tokens. The model is told the
#: result was cut and how long it was, so it can ask a narrower question rather than reason
#: from a fragment as if it were the whole.
TOOL_RESULT_CHARS = 24_000


@dataclass(frozen=True)
class ToolSpec:
    """One tool as a model is told about it."""

    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolOutcome:
    """What one call came back with, as text for the model and as a summary for the screen."""

    ok: bool
    text: str
    #: The error code the tool raised, ``None`` when it succeeded. Shown on the screen, so the
    #: person can see that a step failed and why, not only what the model made of it.
    error: str | None = None


def _run(coroutine: Any) -> Any:
    """Run one coroutine of the MCP server to completion from this worker thread.

    The assistant's turn runs in a request's worker thread, which has no event loop of its own,
    and the server runs a synchronous tool in a worker thread of its own, where the database
    hands it a cursor of its own.
    """
    return asyncio.run(coroutine)


class Toolbox:
    """The MCP server's tools, listed and called in-process."""

    def __init__(self, server: Any) -> None:
        self._server = server
        self._specs: list[ToolSpec] | None = None

    def specs(self) -> list[ToolSpec]:
        if self._specs is None:
            tools = _run(self._server.list_tools())
            self._specs = [
                ToolSpec(
                    name=tool.name,
                    description=tool.description or "",
                    input_schema=dict(tool.input_schema),
                )
                for tool in tools
            ]
        return self._specs

    def call(self, name: str, arguments: Any) -> ToolOutcome:
        """Call *name* with *arguments*, turning every failure into a result the model can read.

        Nothing raised here reaches the request: an unknown tool, arguments of the wrong shape and
        a tool that refuses are all answers the model should see and correct, and a tool that
        breaks is logged and reported to the model as broken rather than ending the turn.
        """
        from mcp.server.mcpserver.exceptions import ToolError
        from pydantic import ValidationError

        if not isinstance(arguments, dict):
            return ToolOutcome(
                False, "invalid_arguments: the arguments must be a JSON object", "invalid_arguments"
            )
        try:
            result = _run(self._server.call_tool(name, arguments))
        except ToolError as exc:
            # The SDK wraps every refusal as "Error executing tool <name>: <what was raised>", so
            # the code is read from what was raised, not from the wrapper: taking the text before
            # the first colon put "Error executing tool log_food" on the screen for every refusal
            # and every malformed call alike, and never the tool's own code.
            if isinstance(exc.__cause__, ValidationError):
                code = "invalid_arguments"
            elif exc.__cause__ is None and str(exc).startswith("Unknown tool"):
                code = "unknown_tool"
            else:
                code = _code(str(exc.__cause__ or exc), name)
            return ToolOutcome(False, str(exc), code)
        except Exception:  # a broken tool is reported to the model, not raised
            logger.exception("the assistant's call to %s failed", name)
            return ToolOutcome(False, "tool_failed: the tool broke; try another way", "tool_failed")

        structured = getattr(result, "structured_content", None)
        if structured is not None:
            text = json.dumps(structured, ensure_ascii=False, separators=(",", ":"), default=str)
        else:
            text = "\n".join(
                getattr(part, "text", "") for part in getattr(result, "content", []) or []
            )
        if getattr(result, "is_error", False):
            return ToolOutcome(False, text, _code(text, name))
        return ToolOutcome(True, cut(text))


def _code(message: str, name: str) -> str:
    """The code at the head of a tool's refusal, with the SDK's own prefix taken off first."""
    prefix = f"Error executing tool {name}"
    if message.startswith(prefix):
        message = message[len(prefix) :].lstrip(": ")
    return message.split(":", 1)[0].strip() or "tool_error"


def cut(text: str, limit: int = TOOL_RESULT_CHARS) -> str:
    """*text*, or its first *limit* characters with a note that says it was cut."""
    if len(text) <= limit:
        return text
    return (
        text[:limit]
        + f"\n[cut: this result was {len(text)} characters and only the first {limit} are shown."
        " Ask a narrower question, or for fewer rows.]"
    )
