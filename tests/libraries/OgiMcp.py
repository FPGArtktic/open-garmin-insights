"""Robot keyword library for the MCP tools, called the way an external client calls them.

Nothing here asserts. Every keyword returns plain data and the ``.robot`` suite decides what it
means.

Every tool is reached through the protocol -- a JSON-RPC ``tools/call`` over the streamable
HTTP endpoint -- and never by calling the Python function behind it, because what a client
receives (the schema it was offered, the structured result, an error flagged as one) is the
contract, and the function alone would test none of it.

The database starts with one row in every table (``sample_rows``), which includes an activity
whose records carry real-looking coordinates: the case the "no position leaves" tests need.
"""

from __future__ import annotations

import datetime as dt
import json
from typing import Any

from fastapi.testclient import TestClient
from OgiApp import BASE_URL, MCP_HEADERS  # also redirects the application's directories
from sample_rows import seed_one_row_in_every_table

from open_garmin_insights.analytics import local_today
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.nutrition import diary

PROTOCOL = "2025-06-18"


class OgiMcp:
    """An application with seeded rows, and an MCP session on it."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None
        self._session: str | None = None
        self._next_id = 10

    # -- lifecycle -----------------------------------------------------

    def start_the_mcp_application(self, offline: Any = False) -> None:
        self.stop_the_mcp_application()
        self._database = initialise(None, "en")
        seed_one_row_in_every_table(self._database)
        # The seed writes its ids explicitly, which does not move the sequences, so the first
        # product this suite creates would take id 1 again.
        for sequence in ("food_item_id_seq", "recipe_id_seq"):
            self._database.query(f"SELECT nextval('{sequence}')")
        client = TestClient(
            create_app(self._database, Settings(language="en", offline=bool(offline))),
            base_url=BASE_URL,
        )
        client.__enter__()
        self._client = client
        answer = client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": PROTOCOL,
                    "capabilities": {},
                    "clientInfo": {"name": "robot", "version": "1"},
                },
            },
            headers=MCP_HEADERS,
        )
        self._session = answer.headers.get("mcp-session-id")
        client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            headers=self._headers(),
        )

    def stop_the_mcp_application(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._database is not None:
            self._database.close()
            self._database = None
        self._session = None

    # -- the protocol --------------------------------------------------

    def tool_schemas(self) -> dict[str, dict[str, Any]]:
        """Every tool's input schema, by name, as a client is offered it."""
        result = self._rpc("tools/list", {})
        return {tool["name"]: tool.get("inputSchema", {}) for tool in result.get("tools", [])}

    def tool_annotations(self) -> dict[str, dict[str, Any]]:
        result = self._rpc("tools/list", {})
        return {tool["name"]: tool.get("annotations") or {} for tool in result.get("tools", [])}

    def call_tool(self, tool: str, **arguments: Any) -> dict[str, Any]:
        """Call *tool*; the structured result, the text a model reads, and whether it failed."""
        result = self._rpc("tools/call", {"name": tool, "arguments": _numbers(arguments)})
        text = "\n".join(
            part.get("text", "") for part in result.get("content", []) if isinstance(part, dict)
        )
        return {
            "is_error": bool(result.get("isError")),
            "structured": result.get("structuredContent") or {},
            "text": text,
        }

    # -- the same answers over the HTTP API ----------------------------

    def get_json(self, path: str) -> Any:
        assert self._client is not None, "start the application first"
        return self._client.get(path).json()

    def change_the_time_zone(self, zone: str) -> int:
        assert self._client is not None, "start the application first"
        return self._client.put("/api/settings", json={"timezone": zone}).status_code

    def the_date_in(self, zone: str) -> str:
        return local_today(zone).isoformat()

    def switch_offline_mode(self, offline: Any) -> int:
        assert self._client is not None, "start the application first"
        return self._client.put("/api/settings", json={"offline": bool(offline)}).status_code

    # -- seeding and reading back ----------------------------------------

    def the_athletes_today(self) -> str:
        return local_today(Settings().timezone).isoformat()

    def days_before_today(self, days: int) -> str:
        today = dt.date.fromisoformat(self.the_athletes_today())
        return (today - dt.timedelta(days=int(days))).isoformat()

    def the_monday_of_this_week(self) -> str:
        today = dt.date.fromisoformat(self.the_athletes_today())
        return (today - dt.timedelta(days=today.weekday())).isoformat()

    def add_an_activity(
        self, activity_id: str, day: str, sport: str, duration_s: float, distance_m: float
    ) -> None:
        self._db().execute(
            "INSERT INTO activity (activity_id, source, sport, name, start_time, local_date, "
            "duration_s, moving_duration_s, distance_m, elevation_gain_m, dedupe_key) "
            "VALUES (?, 'fit', ?, 'Seeded', CAST(? AS DATE) + INTERVAL 7 HOUR, ?, ?, ?, ?, 10, ?)",
            [
                activity_id,
                sport,
                day,
                dt.date.fromisoformat(day),
                float(duration_s),
                float(duration_s),
                float(distance_m),
                f"seeded-{activity_id}",
            ],
        )

    def a_product(self, kcal_100g: float = 370.0) -> int:
        product = diary.create_food(
            self._db(),
            name="Oats",
            kcal_100g=float(kcal_100g),
            protein_100g=13.0,
            carbs_100g=60.0,
            fat_100g=7.0,
        )
        return int(product["food_item_id"])

    def the_first_meal_slot(self) -> int:
        return int(diary.meal_slots(self._db())[0]["meal_slot_id"])

    def the_seeded_positions(self) -> list[str]:
        """Every latitude and longitude the seed stored, as text a leak would carry."""
        rows = self._db().query(
            "SELECT latitude, longitude FROM activity_record WHERE latitude IS NOT NULL"
        )
        return [str(value) for row in rows for value in row]

    def the_entry(self, food_log_id: int) -> dict[str, Any]:
        rows = self._db().query_dicts(
            "SELECT kcal, protein_g, estimated, estimate_basis, confirmed FROM food_log "
            "WHERE food_log_id = ?",
            [int(food_log_id)],
        )
        return rows[0] if rows else {}

    # -- internals -----------------------------------------------------

    def _db(self) -> Database:
        assert self._database is not None, "start the application first"
        return self._database

    def _headers(self) -> dict[str, str]:
        headers = dict(MCP_HEADERS)
        if self._session:
            headers["mcp-session-id"] = self._session
        headers["MCP-Protocol-Version"] = PROTOCOL
        return headers

    def _rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        assert self._client is not None, "start the application first"
        self._next_id += 1
        response = self._client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": self._next_id, "method": method, "params": params},
            headers=self._headers(),
        )
        for line in response.text.splitlines():
            if line.startswith("data:"):
                try:
                    message = json.loads(line[5:].strip())
                except json.JSONDecodeError:
                    continue
                if isinstance(message, dict) and "result" in message:
                    return message["result"]
                if isinstance(message, dict) and "error" in message:
                    return {"isError": True, "content": [{"text": json.dumps(message["error"])}]}
        return {}


#: Arguments that are text even when they look like a number: a barcode above all.
TEXT_ARGUMENTS = frozenset({"ean", "query", "name", "basis", "activity_id", "metric", "sport"})


def _numbers(arguments: dict[str, Any]) -> dict[str, Any]:
    """Robot passes every named argument as text; a number written as one becomes one."""
    converted: dict[str, Any] = {}
    for key, value in arguments.items():
        if isinstance(value, str) and key not in TEXT_ARGUMENTS:
            try:
                converted[key] = int(value)
                continue
            except ValueError:
                pass
            try:
                converted[key] = float(value)
                continue
            except ValueError:
                pass
        converted[key] = value
    return converted
