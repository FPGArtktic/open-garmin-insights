"""Importing activity files from a watch that the desktop has already mounted.

Stage 1 of "Watch import over USB": the application is given a folder and reads
``GARMIN/Activity`` out of it. It does not speak MTP, it does not open the USB device, and it
**never writes to the watch**. Talking MTP directly is stage 2 and needs an ADR first.

Three measured facts shape this module, taken from the author's Fenix 7 on 2026-12-18 rather
than assumed:

- The watch exposes **MTP only**, so on Linux it has no mount point of its own until a desktop
  service makes one, and on Windows it gets no drive letter. The folder therefore comes from the
  user, and the suggestions below are guesses offered to save typing, never a device list.
- The layout is ``GARMIN/Activity/<YYYY-MM-DD-HH-MM-SS>.fit``, flat, 191 files in 27 MB.
  ``GARMIN/Monitor`` holds ``*.FIT`` in **upper case**, so every suffix test here ignores case.
- ``Sleep/`` and ``HRVStatus/`` existed and were **empty**, so no folder may be assumed present.

Everything is read through :func:`~open_garmin_insights.garmin.fit_import.import_fit`, the same
function one uploaded file goes through, so deduplication, the per-file outcome and the
``import_log`` row are the upload path's and not a second copy of it.
"""

from __future__ import annotations

import logging
import os
import string
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from .fit_import import FileOutcome, import_fit, refresh_session_types
from .fit_import import _log as log_outcome  # the package's own import_log writer

if TYPE_CHECKING:  # pragma: no cover - imported for types only
    from collections.abc import Iterable

    from ..db import Database

logger = logging.getLogger(__name__)

#: The folder the watch keeps finished activities in, relative to the volume root.
ACTIVITY_PATH = ("GARMIN", "Activity")

#: Every code :class:`WatchError` can carry. Declared for the same reason the diary and the
#: body-weight log declare theirs: the contract test that checks each code has a sentence in both
#: languages reads the backend for ``detail="..."``, and the router hands ``detail`` a variable.
WATCH_CODES: frozenset[str] = frozenset(
    {
        "folder_has_no_activities",
        "folder_not_absolute",
        "folder_not_found",
        "folder_unreadable",
        "not_a_watch_folder",
    }
)


class WatchError(ValueError):
    """A folder that cannot be imported from, with the reason as a code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _is_fit(path: Path) -> bool:
    """Whether a name ends in ``.fit``, in any case.

    The watch writes ``Activity/*.fit`` and ``Monitor/*.FIT`` on the same device, so a
    case-sensitive test would import one folder and silently skip the other.
    """
    return path.suffix.lower() == ".fit"


def _child(folder: Path, name: str) -> Path | None:
    """*name* inside *folder*, matching case only if the filesystem needs it.

    Windows and macOS compare names without case and the direct path works. Linux does not, and a
    folder copied off a watch by a file manager can arrive as ``garmin/activity``. Listing the
    folder once is cheaper than guessing which of the eight spellings to try.
    """
    direct = folder / name
    if direct.is_dir():
        return direct
    wanted = name.casefold()
    try:
        for entry in folder.iterdir():
            if entry.name.casefold() == wanted and entry.is_dir():
                return entry
    except OSError as exc:
        logger.debug("could not list %s: %s", folder, exc)
        return None
    return None


def activity_folder(folder: Path) -> Path | None:
    """The ``GARMIN/Activity`` folder at or under *folder*, or ``None``.

    Both of the things a user is likely to pick are accepted: the volume's root, which is what a
    file manager opens, and the ``Activity`` folder itself, which is what someone who has been
    here before will navigate to. Nothing deeper is searched -- this is not a scan of the disk.
    """
    if not folder.is_dir():
        return None
    here = folder
    for name in ACTIVITY_PATH:
        found = _child(here, name)
        if found is None:
            break
        here = found
    else:
        return here
    # Already inside it: a folder holding FIT files and named "Activity" is the one.
    if folder.name.casefold() == ACTIVITY_PATH[-1].casefold():
        return folder
    return None


def fit_files(folder: Path) -> list[Path]:
    """Every FIT file directly in *folder*, in name order.

    **Not recursive, on purpose.** The watch's ``Activity`` folder is flat, and a recursive walk
    would turn a mistyped path into a scan of the whole disk.
    """
    try:
        entries = [entry for entry in folder.iterdir() if _is_fit(entry) and entry.is_file()]
    except OSError as exc:
        logger.warning("could not list %s: %s", folder, exc)
        raise WatchError("folder_unreadable") from exc
    return sorted(entries, key=lambda path: path.name)


def _candidate_roots() -> Iterable[Path]:
    """Places a mounted watch plausibly appears, without touching the disk yet.

    Linux has no single answer: a desktop MTP backend mounts under ``$XDG_RUNTIME_DIR``, and a
    watch read through a card reader or a copied folder turns up under the usual media roots.
    Windows has drive letters and nothing else, because MTP gives the watch none -- which is
    exactly why a copied folder is the common case there.
    """
    if sys.platform == "win32":
        for letter in string.ascii_uppercase:
            yield Path(f"{letter}:\\")
        return

    runtime = os.environ.get("XDG_RUNTIME_DIR")
    user = os.environ.get("USER") or ""
    bases: list[Path] = []
    if runtime:
        bases += [Path(runtime) / "gvfs", Path(runtime) / "kio-fuse"]
    if user:
        bases += [Path("/run/media") / user, Path("/media") / user]
    bases += [Path("/media"), Path("/mnt")]
    for base in bases:
        try:
            if not base.is_dir():
                continue
            yield from sorted(base.iterdir())
        except OSError as exc:  # a mount point can vanish between the check and the listing
            logger.debug("could not list %s: %s", base, exc)


def likely_folders(limit: int = 8) -> list[Path]:
    """Mounted folders that really do hold ``GARMIN/Activity``, newest first is not promised.

    Offered to save typing. An empty list is an ordinary answer and means only that nothing was
    found where this function looks, never that no watch is connected: a watch held by a desktop
    MTP client is invisible here, and saying otherwise would be a guess presented as a fact.
    """
    found: list[Path] = []
    for root in _candidate_roots():
        if len(found) >= limit:
            break
        try:
            if activity_folder(root) is not None:
                found.append(root)
        except OSError as exc:  # pragma: no cover - a disconnected mount
            logger.debug("could not look inside %s: %s", root, exc)
    return found


def import_folder(database: Database, folder: Path, *, time_zone: str = "UTC") -> list[FileOutcome]:
    """Import every activity file in a watch folder, reporting each one.

    Read-only: the files are opened for reading and nothing is written, moved or deleted. A
    failed import can never cost the athlete data that exists nowhere else, which is the whole
    reason this is allowed to run against the watch itself.

    Each file goes through :func:`import_fit`, so a second import of the same folder reports
    every file as a duplicate and changes nothing.
    """
    if not folder.is_absolute():
        raise WatchError("folder_not_absolute")
    if not folder.exists():
        raise WatchError("folder_not_found")
    if not folder.is_dir():
        raise WatchError("folder_not_found")

    activities = activity_folder(folder)
    if activities is None:
        raise WatchError("not_a_watch_folder")

    files = fit_files(activities)
    if not files:
        raise WatchError("folder_has_no_activities")

    outcomes: list[FileOutcome] = []
    for path in files:
        try:
            data = path.read_bytes()
        except OSError as exc:
            # One unreadable file is that file's row, not the end of the batch: a watch can be
            # unplugged mid-import, and the files already read stay imported. It is written to
            # the history as well, because the history is the only place a user can find out why
            # a file produced nothing, and an outcome the browser shows and the log never hears
            # about is worse than useless.
            logger.warning("could not read %s: %s", path, exc)
            failed = FileOutcome(path.name, "error", f"{type(exc).__name__}: {exc}")
            log_outcome(database, failed, "watch")
            outcomes.append(failed)
            continue
        outcomes.append(import_fit(database, path.name, data, time_zone=time_zone))
    refresh_session_types(database, outcomes)
    return outcomes
