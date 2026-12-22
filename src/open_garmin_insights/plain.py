"""Turn whatever DuckDB or a business function returned into something JSON can carry.

Shared by the MCP tools and ``query_sql``, so a date, a decimal or a missing number is written
the same way whichever path produced it -- and the same way the HTTP API writes it, so a tool
and a screen agree to the character.

Describes: this module.
"""

from __future__ import annotations

import datetime as dt
import math
import uuid
from decimal import Decimal
from typing import Any


def plain(value: Any) -> Any:
    """*value* as JSON-ready data.

    - A timestamp in UTC ends in ``Z``, as pydantic writes it for the HTTP API.
    - A duration becomes seconds, the unit every other duration here is in.
    - ``NaN`` and infinity become ``None``: JSON has no spelling for either, and a client that
      receives the bare token fails to parse the whole answer.
    - Bytes are described, not copied: no column holds any, and a query that made some should
      not be able to fill an answer with them.
    """
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, Decimal):
        return plain(float(value))
    if isinstance(value, dict):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple | set | frozenset):
        return [plain(item) for item in value]
    if isinstance(value, dt.datetime):
        text = value.isoformat()
        return text[:-6] + "Z" if text.endswith("+00:00") else text
    if isinstance(value, dt.date | dt.time):
        return value.isoformat()
    if isinstance(value, dt.timedelta):
        return value.total_seconds()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, bytes | bytearray | memoryview):
        return f"<{len(bytes(value))} bytes>"
    return str(value)
