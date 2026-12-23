"""``query_sql``: one read-only ``SELECT`` over the person's own tables, and nothing else.

A model that can write SQL can answer questions no fixed tool anticipated, which is why the brief
names this tool. It is also the one tool whose input is a program, so it is the one place where
the contract has to be enforced against the input itself rather than by the shape of the
arguments. ADR 0021 records the decision; ``docs/dev/security.md`` the argument.

**DuckDB's own parser decides what the text is.** ``json_serialize_sql`` returns the parse tree
for a ``SELECT`` and refuses every other kind of statement, and the same parser then runs the
same text, so there is no second reading of the string that could disagree with the first. A
regular expression over SQL would be exactly that second reading.

The tree is then walked, and **everything not explicitly allowed is refused**:

- every node type is on a list; a construct this module has not reviewed is refused, not passed;
- a table reference names one of the person's own tables, or a CTE of the same query, and
  carries no schema and no catalog. ``FROM '/path/file.csv'`` parses as a table named like a
  path, and ``memory.main.activity_record`` would reach past the view below;
- a table function is one of three that read nothing (``range``, ``generate_series``,
  ``unnest``): ``read_text``, ``glob`` and ``query()`` are all table functions;
- a function is one the installed DuckDB lists as scalar, aggregate, macro or window, minus
  every one it marks as having a side effect (``nextval``, ``setval``, ``write_log``) apart from
  a reviewed few that only draw a random number, and minus ``current_setting``, which reads
  local paths. Built from the catalogue rather than from memory, so it matches the version that
  is installed.

Two further layers do not depend on the walk being right:

- **The positions are not there.** On the query's own cursor each table that holds a position
  is replaced by a temporary view without those columns, so ``SELECT *``, ``COLUMNS('lat.*')``,
  a whole-row reference and ``#3`` all find nothing to return. A tool result can leave the
  computer, and a route starts at the athlete's door. The privacy key, which moves the circle a
  route hides round that door (ADR 0030), is left out of the tables a query may name and shadowed
  by an empty view as well.
- **The transaction is read-only.** Measured on DuckDB 2.0.1: ``nextval`` inside ``BEGIN
  TRANSACTION READ ONLY`` is refused by DuckDB itself.

The answer is bounded three ways: a row limit (fetching one more row to say whether it cut), a
byte limit (``list()`` or ``string_agg`` can put a table in one row), and a time limit, after
which the query is interrupted. One query runs at a time.

What this does not do: it does not make a query cheap. A cross join of the record table with
itself is a legal SELECT; the time limit is what stops it.

Describes: this module. See ``docs/adr/0021-query-sql.md`` and ``docs/dev/security.md``.
"""

from __future__ import annotations

import contextlib
import json
import re
import threading
from typing import Any

import duckdb

from .db import Database
from .plain import plain

#: Every code :class:`QueryError` can carry. The model reads it, with the detail beside it.
QUERY_CODES: frozenset[str] = frozenset(
    {
        "query_busy",
        "query_failed",
        "query_not_a_select",
        "query_not_allowed",
        "query_one_statement",
        "query_timeout",
        "query_too_long",
    }
)

#: The longest query text accepted. A question is a few lines of SQL; four thousand characters
#: is several screens of it.
MAX_SQL_CHARS = 4000

DEFAULT_ROWS = 100
MAX_ROWS = 1000

#: The most an answer may weigh once written as JSON.
MAX_RESULT_BYTES = 200_000

#: How long a query may run before it is interrupted.
TIMEOUT_S = 5.0

#: Columns no query may read, by table. A route's positions; nothing else is held back.
HIDDEN_COLUMNS: dict[str, frozenset[str]] = {
    "activity_record": frozenset({"latitude", "longitude"}),
}

#: Tables no query may name at all. The secret that shifts a route's hidden circle (ADR 0030):
#: with it and a shared video, a viewer could undo the shift and find the front door.
HIDDEN_TABLES: frozenset[str] = frozenset({"privacy_key"})

#: The table functions a query may call: they generate rows and read nothing.
TABLE_FUNCTIONS: frozenset[str] = frozenset({"range", "generate_series", "unnest"})

#: Functions DuckDB marks as having a side effect that only draw a random value or raise an
#: error the query asked for. Every other function with a side effect is refused.
HARMLESS_SIDE_EFFECTS: frozenset[str] = frozenset(
    {"random", "uuid", "gen_random_uuid", "uuidv4", "uuidv7", "error"}
)

#: Functions refused although DuckDB marks no side effect: they read the local setup.
DENIED_FUNCTIONS: frozenset[str] = frozenset({"current_setting"})

#: The node types a query may contain. Anything else is refused by name.
NODE_TYPES: frozenset[str] = frozenset(
    {
        # query nodes
        "SELECT_NODE",
        "SET_OPERATION_NODE",
        "RECURSIVE_CTE_NODE",
        "CTE_NODE",
        # table references
        "BASE_TABLE",
        "JOIN",
        "SUBQUERY",
        "EMPTY",
        "EXPRESSION_LIST",
        "TABLE_FUNCTION",
        "SHOW_REF",
        # result modifiers, and the order direction
        "ORDER_MODIFIER",
        "LIMIT_MODIFIER",
        "LIMIT_PERCENT_MODIFIER",
        "DISTINCT_MODIFIER",
        "ORDER_DEFAULT",
        "ASCENDING",
        "DESCENDING",
        # expressions
        "VALUE_CONSTANT",
        "VALUE_PARAMETER",
        "COLUMN_REF",
        "POSITIONAL_REFERENCE",
        "FUNCTION",
        "STAR",
        "LAMBDA",
        "CASE_EXPR",
        "OPERATOR_CAST",
        "COLLATE",
        "TYPE",
        "COMPARE_EQUAL",
        "COMPARE_NOTEQUAL",
        "COMPARE_LESSTHAN",
        "COMPARE_GREATERTHAN",
        "COMPARE_LESSTHANOREQUALTO",
        "COMPARE_GREATERTHANOREQUALTO",
        "COMPARE_IN",
        "COMPARE_NOT_IN",
        "COMPARE_DISTINCT_FROM",
        "COMPARE_NOT_DISTINCT_FROM",
        "COMPARE_BETWEEN",
        "COMPARE_NOT_BETWEEN",
        "CONJUNCTION_AND",
        "CONJUNCTION_OR",
        "OPERATOR_NOT",
        "OPERATOR_IS_NULL",
        "OPERATOR_IS_NOT_NULL",
        "OPERATOR_COALESCE",
        "OPERATOR_TRY",
        "ARRAY_EXTRACT",
        "ARRAY_SLICE",
        "ARRAY_CONSTRUCTOR",
        "STRUCT_EXTRACT",
        "GROUPING_FUNCTION",
        "WINDOW_AGGREGATE",
        "WINDOW_ROW_NUMBER",
        "WINDOW_RANK",
        "WINDOW_RANK_DENSE",
        "WINDOW_NTILE",
        "WINDOW_PERCENT_RANK",
        "WINDOW_CUME_DIST",
        "WINDOW_FIRST_VALUE",
        "WINDOW_LAST_VALUE",
        "WINDOW_NTH_VALUE",
        "WINDOW_LEAD",
        "WINDOW_LAG",
    }
)

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")

#: One query at a time: a second one waits for nobody, it is refused.
_running = threading.Lock()

_functions: frozenset[str] | None = None


class QueryError(Exception):
    """A query refused or failed, with a code and, where it helps the model, a detail."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


def allowed_functions(cursor: duckdb.DuckDBPyConnection) -> frozenset[str]:
    """The function names a query may call, read from the installed DuckDB once."""
    global _functions
    if _functions is None:
        rows = cursor.execute(
            "SELECT function_name, function_type, has_side_effects FROM duckdb_functions()"
        ).fetchall()
        refused = {name for name, _kind, side in rows if side and name not in HARMLESS_SIDE_EFFECTS}
        callable_ = {
            name for name, kind, _side in rows if kind in {"scalar", "aggregate", "macro", "window"}
        }
        allowed = (callable_ - refused - DENIED_FUNCTIONS) | TABLE_FUNCTIONS
        _functions = frozenset(name.lower() for name in allowed)
    return _functions


def user_tables(cursor: duckdb.DuckDBPyConnection) -> frozenset[str]:
    """The tables of the person's own database, in its main schema, less :data:`HIDDEN_TABLES`."""
    rows = cursor.execute(
        "SELECT table_name FROM duckdb_tables() WHERE database_name = current_database() "
        "AND schema_name = 'main' AND NOT temporary"
    ).fetchall()
    return frozenset(str(name).lower() for (name,) in rows) - HIDDEN_TABLES


def check(statement: dict[str, Any], tables: frozenset[str], functions: frozenset[str]) -> None:
    """Refuse *statement* unless every node in it is allowed. Raises :class:`QueryError`."""
    names = set(tables) | _cte_names(statement)
    _walk(statement, names, tables, functions)


def run_query(
    database: Database,
    sql: str,
    *,
    limit: int = DEFAULT_ROWS,
    timeout_s: float = TIMEOUT_S,
) -> dict[str, Any]:
    """Check *sql*, run it read-only on a cursor of its own, and return a bounded answer.

    The answer: ``columns``, ``rows`` (lists, in column order), ``row_count``, ``truncated``
    and ``truncated_by`` (``rows``, ``bytes`` or ``None``).
    """
    text = (sql or "").strip()
    if len(text) > MAX_SQL_CHARS:
        raise QueryError("query_too_long", f"at most {MAX_SQL_CHARS} characters")
    rows_wanted = min(max(int(limit), 1), MAX_ROWS)
    if not _running.acquire(blocking=False):
        raise QueryError("query_busy", "another query is running")
    try:
        with database.separate_cursor() as cursor:
            # The Python client reads a Python variable named in FROM, looking through the
            # calling frames: measured on DuckDB 2.0.1. Off on this cursor, which nothing else
            # uses, so the table allowlist is not the only thing between a name and a variable.
            cursor.execute("SET python_enable_replacements = false")
            statement = _parse(cursor, text)
            check(statement, user_tables(cursor), allowed_functions(cursor))
            _hide_columns(cursor)
            return _execute(cursor, text, rows_wanted, timeout_s)
    finally:
        _running.release()


# -- internals -------------------------------------------------------------


def _parse(cursor: duckdb.DuckDBPyConnection, text: str) -> dict[str, Any]:
    if not text:
        raise QueryError("query_not_a_select", "the query is empty")
    serialised = cursor.execute("SELECT json_serialize_sql(?)", [text]).fetchone()
    tree = json.loads(serialised[0]) if serialised else {}
    if tree.get("error"):
        message = str(tree.get("error_message") or "")
        if "Only SELECT statements" in message:
            raise QueryError("query_not_a_select", "only a single SELECT is accepted")
        raise QueryError("query_failed", message.splitlines()[0][:300] if message else "")
    statements = tree.get("statements") or []
    if len(statements) != 1:
        raise QueryError("query_one_statement", "send exactly one SELECT")
    return statements[0]


def _cte_names(node: Any) -> set[str]:
    """Every CTE name defined anywhere in the statement that is a plain identifier.

    Only an identifier: a name with a dot in it is what DuckDB reads as a file.
    """
    found: set[str] = set()
    if isinstance(node, list):
        for value in node:
            found |= _cte_names(value)
        return found
    if not isinstance(node, dict):
        return found
    cte_map = node.get("cte_map")
    entries = cte_map.get("map") if isinstance(cte_map, dict) else None
    keys = [entry.get("key") for entry in entries or [] if isinstance(entry, dict)]
    if node.get("type") == "RECURSIVE_CTE_NODE":
        keys.append(node.get("ctename"))
    found |= {key.lower() for key in keys if isinstance(key, str) and _IDENTIFIER.match(key)}
    for value in node.values():
        found |= _cte_names(value)
    return found


def _walk(node: Any, names: set[str], tables: frozenset[str], functions: frozenset[str]) -> None:
    if isinstance(node, list):
        for value in node:
            _walk(value, names, tables, functions)
        return
    if not isinstance(node, dict):
        return
    kind = node.get("type")
    if isinstance(kind, str):
        if kind not in NODE_TYPES:
            raise QueryError("query_not_allowed", f"{kind} is not supported")
        if kind == "BASE_TABLE":
            _check_table(node, names)
        elif kind == "TABLE_FUNCTION":
            _check_table_function(node)
        elif kind == "SHOW_REF":
            _check_show(node, tables)
        elif kind == "FUNCTION" or kind.startswith("WINDOW_"):
            _check_function(node, functions)
    for value in node.values():
        _walk(value, names, tables, functions)


def _check_table(node: dict[str, Any], names: set[str]) -> None:
    name = node.get("table_name")
    if node.get("schema_name") or node.get("catalog_name"):
        raise QueryError("query_not_allowed", "name a table without a schema or a database")
    if not isinstance(name, str) or not _IDENTIFIER.match(name) or name.lower() not in names:
        raise QueryError("query_not_allowed", f"{name!r} is not one of the tables")


def _check_table_function(node: dict[str, Any]) -> None:
    function = node.get("function")
    name = function.get("function_name") if isinstance(function, dict) else None
    if name not in TABLE_FUNCTIONS:
        raise QueryError("query_not_allowed", f"the table function {name!r} is not allowed")


def _check_show(node: dict[str, Any], tables: frozenset[str]) -> None:
    name = node.get("table_name")
    if name and (not isinstance(name, str) or name.lower() not in tables):
        raise QueryError("query_not_allowed", "DESCRIBE a table or a query")


def _check_function(node: dict[str, Any], functions: frozenset[str]) -> None:
    name = node.get("function_name")
    if not isinstance(name, str):
        return
    if node.get("schema") or node.get("catalog"):
        raise QueryError("query_not_allowed", "call a function without a schema or a database")
    if name.lower() not in functions:
        raise QueryError("query_not_allowed", f"the function {name!r} is not allowed")


def _hide_columns(cursor: duckdb.DuckDBPyConnection) -> None:
    """Shadow each table that holds a position with a view of the rest, on this cursor only.

    And each of :data:`HIDDEN_TABLES` with a view that holds nothing.
    """
    database = cursor.execute("SELECT current_database()").fetchone()
    owner = str(database[0]) if database else "memory"
    for table, hidden in HIDDEN_COLUMNS.items():
        columns = [
            str(name)
            for (name,) in cursor.execute(
                "SELECT column_name FROM duckdb_columns() WHERE database_name = current_database() "
                "AND schema_name = 'main' AND table_name = ? ORDER BY column_index",
                [table],
            ).fetchall()
            if str(name).lower() not in hidden
        ]
        if not columns:
            continue
        # Every name here is the catalogue's own or this module's, never the query's.
        listed = ", ".join(_quoted(column) for column in columns)
        cursor.execute(
            f"CREATE TEMP VIEW {_quoted(table)} AS "  # noqa: S608
            f"SELECT {listed} FROM {_quoted(owner)}.main.{_quoted(table)}"
        )
    # A table no query may name is shadowed by a view with nothing in it, so a reference the walk
    # somehow let through still finds no key.
    for table in sorted(HIDDEN_TABLES):
        cursor.execute(f"CREATE TEMP VIEW {_quoted(table)} AS SELECT NULL AS id WHERE false")


def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _execute(
    cursor: duckdb.DuckDBPyConnection, text: str, rows_wanted: int, timeout_s: float
) -> dict[str, Any]:
    timer = threading.Timer(timeout_s, cursor.interrupt)
    cursor.execute("BEGIN TRANSACTION READ ONLY")
    timer.start()
    try:
        result = cursor.execute(text)
        columns = [str(column[0]) for column in result.description or []]
        fetched = result.fetchmany(rows_wanted + 1)
    except duckdb.InterruptException:
        raise QueryError("query_timeout", f"stopped after {timeout_s:g} s") from None
    except duckdb.Error as error:
        message = str(error).splitlines()[0][:300]
        raise QueryError("query_failed", message) from None
    finally:
        timer.cancel()
        with contextlib.suppress(duckdb.Error):
            cursor.execute("ROLLBACK")
    truncated_by = "rows" if len(fetched) > rows_wanted else None
    rows: list[list[Any]] = []
    weight = len(json.dumps(columns))
    for row in fetched[:rows_wanted]:
        values = [plain(value) for value in row]
        weight += len(json.dumps(values, ensure_ascii=False)) + 1
        if weight > MAX_RESULT_BYTES:
            truncated_by = "bytes"
            break
        rows.append(values)
    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated_by is not None,
        "truncated_by": truncated_by,
    }
