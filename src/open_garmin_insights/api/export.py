"""HTTP endpoints for the plain CSV and JSON export.

Thin, like every router here: the writing lives in ``export.py`` and every number comes from
there, so the Data screen and an MCP client could never be told different things.

Two decisions are enforced in the contract rather than left to the interface:

* the destination is the configured exports folder and nothing else, so no request can name a
  path, and
* the request must carry an explicit acknowledgement that the file is unencrypted. A dialog can
  be clicked through, and anything that calls this endpoint without one has not shown the user
  what the file holds.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from ..config import exports_dir
from ..export import ExportError, export_everything, exportable_tables
from .deps import DatabaseDep
from .schemas import ExportRequest, ExportResultResponse, ExportTable, ExportTableList

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("", response_model=ExportTableList)
def list_tables(database: DatabaseDep) -> ExportTableList:
    """What the export would write, and how many rows each table holds."""
    tables = exportable_tables(database)
    rows = []
    for table in tables:
        row = database.query_one(f'SELECT count(*) FROM "{table}"')  # noqa: S608
        rows.append(ExportTable(table=table, rows=int(row[0]) if row else 0))
    return ExportTableList(
        tables=rows,
        directory=str(exports_dir()),
        total_rows=sum(entry.rows for entry in rows),
    )


@router.post("", response_model=ExportResultResponse)
def write_export(request: ExportRequest, database: DatabaseDep) -> ExportResultResponse:
    """Write one archive into the exports folder and answer with what went into it."""
    if not request.acknowledged:
        # Not a formality. The file holds every GPS position in the database, among them the
        # ones at the user's front door, and it is not encrypted. A caller that has not said so
        # has not told the user, so there is nothing here to export yet.
        raise HTTPException(status_code=400, detail="not_acknowledged")

    try:
        result = export_everything(database, exports_dir(), request.format, request.tables or None)
    except ExportError as error:
        logger.warning("export refused: %s", error)
        raise HTTPException(status_code=400, detail=error.code) from error

    return ExportResultResponse(
        filename=result.path.name,
        directory=str(result.path.parent),
        format=result.format,
        schema_version=result.schema_version,
        created_at=result.created_at,
        total_rows=result.total_rows,
        tables=[
            ExportTable(table=entry.table, rows=entry.rows, filename=entry.filename)
            for entry in result.tables
        ],
    )
