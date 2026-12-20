"""The MCP server mounted at ``/mcp`` in the same process as the web UI.

Thin by design: a tool is a short wrapper over the same business-logic function the HTTP API
calls, so the UI and any MCP client always report the same numbers.

External clients (Claude Desktop, OpenCode) never see the built-in assistant's system prompt, so
the rules that matter are carried by ``instructions`` below and enforced in each tool's contract.

Describes: this module. See ``docs/dev/mcp-tools.md``.
"""

from __future__ import annotations

import logging

from mcp.server.mcpserver import MCPServer

from . import APP_NAME, __version__
from .config import Settings
from .db import Database

logger = logging.getLogger(__name__)

#: Short version of the assistant rules, sent to every MCP client on connect.
INSTRUCTIONS = """\
These tools read and write one person's own training and nutrition database.

Rules that the tool contracts also enforce:

- Never state energy or macronutrients that did not come from a tool result.
- The same holds for every training figure. Describe a session in words if that helps, but do not
  work out a pace, an average, a trend or a session's type yourself: those come from a tool, which
  computes them from the stored records and knows the athlete's own thresholds. A figure you
  calculated looks exactly like a measured one to the person reading it.
- `log_food` takes a food_item_id or a recipe_id plus grams. It has no kcal or macro arguments:
  the server computes them from the stored product.
- A value you estimated yourself may only be written with `log_food_estimate`, which requires a
  short written basis. Such an entry is stored as estimated and stays unconfirmed until the person
  accepts or corrects it in the app.
- Day totals report confirmed and estimated energy separately. Keep them separate when you report.
- Say when data is missing or a sample is too small, and name the date range and metric you used.
- Never propose an energy target below the one stored in `nutrition_target`, unless the person has
  asked to change the targets themselves. Arithmetic from a weight goal is not a reason to suggest
  eating less than the person has already decided on.
- No medical diagnosis. For pain, injury or an abnormal reading, recommend seeing a physician.
"""


def create_mcp_server(database: Database, settings: Settings) -> MCPServer:
    """Build the MCP server.

    The read and write tools arrive with milestone 5; the endpoint exists from the skeleton on so
    that clients, the smoke test and the Settings screen have a stable address to talk to.
    """
    server: MCPServer = MCPServer(
        name=APP_NAME,
        title="Open Garmin Insights",
        version=__version__,
        instructions=INSTRUCTIONS,
        website_url=f"https://github.com/FPGArtktic/{APP_NAME}",
    )
    # Kept on the server so tool modules registered later reach them without a global.
    # The names are prefixed on purpose: MCPServer already owns `settings`, and overwriting it
    # breaks streamable_http_app(), which reads `self.settings.auth`.
    server.ogi_database = database  # type: ignore[attr-defined]
    server.ogi_settings = settings  # type: ignore[attr-defined]
    return server
