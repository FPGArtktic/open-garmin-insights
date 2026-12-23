"""The ``/api`` routes available in the skeleton milestone."""

from __future__ import annotations

import logging
from dataclasses import asdict
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

from .. import __version__, folders
from ..config import (
    LANGUAGES,
    UNIT_SYSTEMS,
    change_settings,
    data_dir,
    documents_dir,
)
from .deps import DatabaseDep, SettingsDep, look_for_a_backup_from_elsewhere, set_settings
from .schemas import (
    ArrivedBackup,
    DiscoveredModel,
    HealthResponse,
    MealSlot,
    MetaResponse,
    ModelsRequest,
    ModelsResponse,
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


@api_router.post("/quit", status_code=202, tags=["meta"])
def quit_application(request: Request, background: BackgroundTasks) -> dict[str, bool]:
    """Stop the application, as closing its window would if it had one.

    The Windows executable runs without a console, so this is the only way a person stops it
    short of the Task Manager. The stop is scheduled after the answer is sent, so the page learns
    that it worked; a running import or sync is cancelled exactly as on Ctrl+C. Only a loopback
    client can reach this at all, because the server binds to 127.0.0.1 and nothing else.
    """
    stop = getattr(request.app.state, "quit", None)
    if stop is None:
        raise HTTPException(status_code=409, detail="quit_unavailable")
    logger.info("quit requested from the interface")
    background.add_task(stop)
    return {"quitting": True}


@api_router.post("/folders/{which}/open", tags=["meta"])
def open_folder(which: str, request: Request, settings: SettingsDep) -> dict[str, str]:
    """Show one of the application's folders in the system's file manager.

    By name only -- ``backups`` or ``exports`` -- never by a path from the request. Answers with
    the folder that was opened, so the page can say which one.
    """
    try:
        folder = folders.folder_path(which, settings)
        request.app.state.open_folder(folder)
    except folders.FolderError as error:
        status = {"unknown_folder": 404, "folder_missing": 409}.get(error.code, 503)
        logger.warning("could not open the %s folder: %s", which, error)
        raise HTTPException(status_code=status, detail=error.code) from error
    return {"path": str(folder)}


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


def _checked_backup_dir(raw: str) -> None:
    """Refuse a backup folder that cannot hold backups, before it is saved.

    The field was a bare string that took anything, and the things it took were measured against
    a running application rather than imagined:

    - **A relative path is resolved against the working directory.** ``relative/path`` wrote a
      backup into the folder the application happened to be started from -- a git checkout, in
      the measurement. Where a packaged application starts is not something a user chooses, so
      the folder would be somewhere nobody could find.
    - **An existing file is not a folder.** ``/etc/passwd`` reached ``mkdir`` and the
      ``FileExistsError`` left the application answering ``500`` to a request to write a backup.
    - **A path under a file cannot be created at all**, which is neither of those: the folder is
      not there and cannot be made, and that is what ``destination_unwritable`` says.

    Empty means the default folder under Documents, which is always valid.
    """
    if not raw:
        return
    folder = Path(raw)
    if not folder.is_absolute():
        raise HTTPException(status_code=400, detail="path_not_absolute")
    if folder.exists() and not folder.is_dir():
        raise HTTPException(status_code=400, detail="path_not_a_folder")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".open-garmin-insights-write-test"
        probe.write_bytes(b"")
        probe.unlink()
    except OSError:
        raise HTTPException(status_code=400, detail="destination_unwritable") from None


def _checked_model_endpoint(raw: str, *, offline: bool) -> None:
    """Refuse a model endpoint that cannot be used, before it is saved.

    The same reasoning as ``_checked_backup_dir``: a field that takes any string stores whatever
    was typed, and the mistake surfaces later somewhere that cannot explain it. Here it is worse
    than usual, because the address is saved by a path that never asked the endpoint anything --
    naming a model by hand is exactly for a runtime that will not answer ``/v1/models`` -- so
    nothing else would ever look at the address until the assistant tried to use it.

    Two judgements, both borrowed rather than invented, so that an address refused when it is
    saved is refused when it is asked, with the same code and so the same sentence on screen:

    - **Shape**, from `models_url`.
    - **Reach, while offline**, from `http.py`'s own `is_loopback_host`. Asking used to be the
      only thing that judged this, and asking no longer saves, so offline mode would have stored
      `https://api.example.com/v1` with a "Saved" badge -- under a hint that says the address has
      to be on this computer. The host is read from the *normalised* URL, because the raw string
      may have no scheme and therefore no host at all.

    Empty means no endpoint, which is always allowed: it is how one is cleared.
    """
    if not raw:
        return
    import httpx

    from ..http import is_loopback_host
    from ..llm import DiscoveryError, models_url

    try:
        normalised = models_url(raw)
    except DiscoveryError as exc:
        raise HTTPException(status_code=400, detail=exc.code) from None
    if offline and not is_loopback_host(httpx.URL(normalised).host):
        raise HTTPException(status_code=400, detail="llm_offline_blocked")


@api_router.put("/settings", response_model=SettingsResponse, tags=["settings"])
def update_settings(
    request: Request, update: SettingsUpdate, settings: SettingsDep, database: DatabaseDep
) -> SettingsResponse:
    """Apply the fields the UI sent and persist them. Language changes need no restart."""
    changes = update.model_dump(exclude_none=True)
    if "backup_dir" in changes:
        _checked_backup_dir(changes["backup_dir"])
    if "llm_base_url" in changes:
        # Judged against the offline mode this request *leaves behind*, not the one it found:
        # turning offline off and naming a remote endpoint in one go is a coherent thing to ask.
        _checked_model_endpoint(
            changes["llm_base_url"], offline=changes.get("offline", settings.offline)
        )
    updated = settings.with_values(**changes) if changes else settings
    if changes:
        # Written onto what is on disk, not onto the running settings, and read, merged and
        # written as one locked operation. Locking only the write left two requests that changed
        # different settings each merging onto the same old file, so the second silently undid
        # the first: asked for Polish and for imperial at the same moment, the file came back
        # English and imperial. `change_settings` is where that is now impossible.
        #
        # On disk rather than in memory because the two differ by exactly
        # the one-off flags -- ``--offline``, ``--port``, ``--no-browser``, and the free port the
        # application picked for itself when the chosen one was busy. Saving the running object
        # made every one of them permanent, and a measurement said so: started with ``--offline``
        # and sent nothing but a language, the file came back holding ``offline: true`` and the
        # one-off port. A user who tried offline mode once and then changed the language would
        # have had no way back to online but to find and edit a JSON file.
        #
        # `startup.robot` names that invariant for the flag at start-up; this commit put the click
        # that breaks it on every screen, in the language control at the top of the window.
        change_settings(changes)
        set_settings(request, updated, changed=set(changes))
        if "offline" in changes:
            client = getattr(request.app.state, "http_client", None)
            if client is not None:
                client.set_offline(updated.offline)
        if "backup_dir" in changes:
            # The offer of a backup from another computer is computed at start-up and after a
            # scheduled write, and a folder is now something the user can change from a screen.
            # Without this the notice keeps describing the folder that was configured when the
            # application started, while the schedule -- which reads the folder every time it
            # runs -- can hold for a backup the Data screen is not offering, with no way out of
            # that state but a restart.
            request.app.state.arrived = look_for_a_backup_from_elsewhere(database, updated)
    return _to_response(updated)


@api_router.post("/llm/models", response_model=ModelsResponse, tags=["settings"])
def discover_llm_models(
    request: Request, ask: ModelsRequest, settings: SettingsDep
) -> ModelsResponse:
    """Ask a model endpoint what it serves, so nobody has to type an identifier.

    A ``POST`` although it reads: it reaches out to something outside this application, takes
    seconds when the endpoint is slow and longer when it is absent, and is pressed deliberately.
    A ``GET`` would invite a client to ask on every page load.

    **Allowed in offline mode**, and that is the one rule worth stating here rather than leaving
    to `http.py`: a model on a loopback address is not a network service. An endpoint that is not
    loopback stays refused while offline, exactly as everything else is, and comes back as
    ``llm_offline_blocked`` rather than as a generic failure, because the two are fixed by
    different things.
    """
    # Imported here rather than at the top: nothing on the other eight screens reaches a model,
    # and start-up is budgeted at under two seconds.
    from ..llm import DiscoveryError, discover_models, models_url

    base_url = ask.base_url.strip() or settings.llm_base_url
    client = getattr(request.app.state, "http_client", None)
    if client is None:  # pragma: no cover - only if the lifespan did not run
        raise HTTPException(status_code=503, detail="llm_refused")
    try:
        found = discover_models(client, base_url)
        endpoint = models_url(base_url)
    except DiscoveryError as exc:
        logger.info("asking %s what it serves failed: %s", base_url or "(no endpoint)", exc)
        raise HTTPException(status_code=502, detail=exc.code) from None
    return ModelsResponse(
        endpoint=endpoint,
        models=[DiscoveredModel(**vars(model)) for model in found],
    )


@api_router.get("/meal-slots", response_model=list[MealSlot], tags=["nutrition"])
def meal_slots(database: DatabaseDep) -> list[MealSlot]:
    rows = database.query_dicts(
        "SELECT meal_slot_id, name, position FROM meal_slot ORDER BY position"
    )
    return [MealSlot(**row) for row in rows]
