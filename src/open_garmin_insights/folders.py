"""Open one of the application's own folders in the system's file manager.

The Data screen names the folder backups go to and the folder exports go to, and a person who has
never used a terminal should not have to retype a path to find their file. So each line carries an
**Open folder** action, and this is what it calls.

Only the two folders the application writes to can be opened, by name. A path never comes from the
request: a loopback-only server that opens whatever path it is handed would still be a way for any
page in the browser to make this computer open things, and there is no reason to allow it.

Nothing here touches the network. On Windows the folder is handed to Explorer through
``os.startfile``; on Linux to ``xdg-open``, the freedesktop way to ask the desktop's own file
manager. Anything else -- including macOS, which is not a supported platform -- answers
``folder_open_unavailable`` rather than guessing.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from .config import Settings, exports_dir

#: The folders that can be opened, by the name the interface uses.
FOLDERS = ("backups", "exports")

FOLDER_CODES = ("unknown_folder", "folder_missing", "folder_open_unavailable")


class FolderError(Exception):
    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


def folder_path(which: str, settings: Settings) -> Path:
    """The folder *which* names, created if it is not there yet -- as writing to it would."""
    if which == "backups":
        folder = settings.resolved_backup_dir
    elif which == "exports":
        folder = exports_dir()
    else:
        raise FolderError("unknown_folder", f"no folder called {which!r}")
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise FolderError("folder_missing", f"{folder} could not be created: {error}") from error
    return folder


def open_in_file_manager(folder: Path) -> None:
    """Ask the desktop to show *folder*. Returns once it has been asked, not once it is shown."""
    if sys.platform == "win32":
        try:
            # One of the two fixed folders, never a path from a request.
            os.startfile(str(folder))  # type: ignore[attr-defined]  # noqa: S606 - Windows only
        except OSError as error:
            raise FolderError("folder_open_unavailable", str(error)) from error
        return
    if sys.platform.startswith("linux"):
        # Found on PATH rather than assumed at /usr/bin: distributions do not agree on where it
        # lives, and a missing one is a sentence on the screen, below.
        opener = shutil.which("xdg-open")
        if opener is None:
            raise FolderError("folder_open_unavailable", "xdg-open is not installed")
        try:
            process = subprocess.Popen(  # noqa: S603 - a fixed program and one of two fixed folders
                [opener, str(folder)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as error:
            raise FolderError("folder_open_unavailable", str(error)) from error
        # Reaped in the background so the answer does not wait for the file manager, and so no
        # finished `xdg-open` lingers as a zombie for the life of the server.
        threading.Thread(target=process.wait, name="xdg-open", daemon=True).start()
        return
    raise FolderError("folder_open_unavailable", f"no file manager is known on {sys.platform}")
