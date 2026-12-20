"""The ``/api`` routes available in the skeleton milestone."""

from __future__ import annotations

import logging
from dataclasses import asdict

from fastapi import APIRouter, Request

from .. import __version__
from ..config import (
    LANGUAGES,
    UNIT_SYSTEMS,
    data_dir,
    documents_dir,
    save_settings,
)
from .deps import DatabaseDep, SettingsDep, set_settings
from .schemas import (
    ArrivedBackup,
    HealthResponse,
    MealSlot,
    MetaResponse,
    ScheduleStatusResponse,
    SettingsResponse,
    SettingsUpdate,
)

logger = logging.getLogger(__name__)

api_router = APIRouter(prefix="/api")


@api_router.get("/health", response_model=HealthResponse, tags=["meta"])
def health(database: DatabaseDep, settings: SettingsDep) -> HealthResponse:
    """Liveness probe. The release smoke test in CI asserts on this."""
    try:
        database.query_one("SELECT 1")
        ready = True
    except Exception:
        logger.warning("health check could not reach the database", exc_info=True)
        ready = False
    return HealthResponse(
        version=__version__,
        schema_version=database.schema_version() if ready else 0,
        offline=settings.offline,
        database_ready=ready,
    )


@api_router.get("/meta", response_model=MetaResponse, tags=["meta"])
def meta(request: Request, database: DatabaseDep, settings: SettingsDep) -> MetaResponse:
    """Static facts the frontend needs before it renders anything."""
    found = getattr(request.app.state, "arrived", None)
    return MetaResponse(
        version=__version__,
        schema_version=database.schema_version(),
        language=settings.language,
        languages=list(LANGUAGES),
        units=settings.units,
        unit_systems=list(UNIT_SYSTEMS),
        offline=settings.offline,
        timezone=settings.timezone,
        mcp_endpoint=f"http://127.0.0.1:{settings.port}/mcp",
        documents_dir=str(documents_dir()),
        backup_dir=str(settings.resolved_backup_dir),
        data_dir=str(data_dir()),
        arrived=ArrivedBackup(**asdict(found)) if found is not None else None,
        schedule=_schedule_of(request),
    )


def _schedule_of(request: Request) -> ScheduleStatusResponse | None:
    """The schedule's own state, without `detail`, which can name a path or a backend."""
    status = getattr(request.app.state, "schedule", None)
    if status is None:
        return None
    return ScheduleStatusResponse(
        state=str(status.state),
        schedule=str(status.schedule),
        next_due=status.next_due,
        last_run=status.last_run,
        code=status.code,
        runs=status.runs,
    )


def _to_response(settings: SettingsDep) -> SettingsResponse:
    data = settings.to_json_dict()
    data.pop("port", None)
    data.pop("open_browser", None)
    return SettingsResponse(**data)


@api_router.get("/settings", response_model=SettingsResponse, tags=["settings"])
def read_settings(settings: SettingsDep) -> SettingsResponse:
    return _to_response(settings)


@api_router.put("/settings", response_model=SettingsResponse, tags=["settings"])
def update_settings(
    request: Request, update: SettingsUpdate, settings: SettingsDep
) -> SettingsResponse:
    """Apply the fields the UI sent and persist them. Language changes need no restart."""
    changes = update.model_dump(exclude_none=True)
    updated = settings.with_values(**changes) if changes else settings
    if changes:
        save_settings(updated)
        set_settings(request, updated, changed=set(changes))
        if "offline" in changes:
            client = getattr(request.app.state, "http_client", None)
            if client is not None:
                client.set_offline(updated.offline)
    return _to_response(updated)


@api_router.get("/meal-slots", response_model=list[MealSlot], tags=["nutrition"])
def meal_slots(database: DatabaseDep) -> list[MealSlot]:
    rows = database.query_dicts(
        "SELECT meal_slot_id, name, position FROM meal_slot ORDER BY position"
    )
    return [MealSlot(**row) for row in rows]
