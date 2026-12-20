"""Dependencies that hand routers the process-wide database and settings."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import Depends, Request

from ..config import Settings
from ..db import Database

logger = logging.getLogger(__name__)


def get_database(request: Request) -> Database:
    return request.app.state.database  # type: ignore[no-any-return]


def get_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def set_settings(request: Request, settings: Settings) -> None:
    request.app.state.settings = settings


def look_for_a_backup_from_elsewhere(database: Database, settings: Settings) -> object | None:
    """A backup in the folder that this computer did not put there, or ``None``.

    Worked out at start-up and again whenever the answer can have changed -- after a restore and
    after a dismissal -- rather than on every request: the question is "did something arrive while
    this computer was off", and `/api/meta` is on the path to the first paint of every screen, so
    it must not scan a folder. Recomputed rather than simply cleared, because a folder can hold
    more than one backup from elsewhere and restoring the newest should surface the next.

    Never fatal: a folder that cannot be read, or a file whose header will not parse, must not
    stop the application from starting. The offer is a convenience; the application is not.
    """
    from ..backup import backup_from_elsewhere

    try:
        return backup_from_elsewhere(
            settings.resolved_backup_dir, schema_version=database.schema_version()
        )
    except (OSError, ValueError) as error:
        logger.info("could not look for a backup from elsewhere: %s", error)
        return None


DatabaseDep = Annotated[Database, Depends(get_database)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
