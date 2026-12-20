"""Whether a folder is one a sync client mirrors.

Best effort, and deliberately so: there is no interface a desktop sync client offers for asking
"are you watching this folder". What there is, is a handful of signals each client leaves behind,
and this module reads them. It never talks to a network, which is what lets it run in offline
mode: everything here is an environment variable, a file the client wrote on this machine, or a
folder name.

**The bias is towards saying yes.** A false positive costs the user an encryption password they
did not strictly need. A false negative puts an unencrypted copy of every GPS position they own,
among them the ones at their front door, into somebody else's storage without being asked. The
two mistakes are not the same size.

Describes: nothing else. `config.py` and `backup.py` use it; it imports neither.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


# Environment variables a client sets to the root of what it mirrors. Windows only in practice:
# OneDrive's installer writes these, and they are the one authoritative answer in this module.
ENVIRONMENT_ROOTS: tuple[tuple[str, str], ...] = (
    ("OneDrive", "OneDrive"),
    ("OneDriveConsumer", "OneDrive"),
    ("OneDriveCommercial", "OneDrive for Business"),
)

# Folder names clients use by default, matched case-insensitively directly under the home
# directory. A name is a guess, not a fact: somebody's own folder called `Sync` would match. That
# is the direction this module is deliberately wrong in.
#
# It is also where the detection's biggest known hole is. **Google Drive for desktop on Windows
# defaults to streaming mode, which mounts a virtual drive letter rather than a folder under the
# home directory**, so none of these names is anywhere near it; only its mirroring mode produces
# a folder, and the user chooses where. Reading a drive letter's nature needs the Windows volume
# API and cannot be tested here, so it is not attempted: the honest answer is that this misses
# that case, and both the developer and the user documentation say so.
HOME_FOLDER_NAMES: tuple[tuple[str, str], ...] = (
    # OneDrive appears here as well as in ENVIRONMENT_ROOTS: the variable is the better signal and
    # is tried first, but it is absent whenever the application does not inherit the session's
    # environment, and a work account's folder is `OneDrive - Contoso` rather than `OneDrive`.
    ("onedrive", "OneDrive"),
    ("dropbox", "Dropbox"),
    ("nextcloud", "Nextcloud"),
    ("owncloud", "ownCloud"),
    ("google drive", "Google Drive"),
    ("googledrive", "Google Drive"),
    ("my drive", "Google Drive"),
    ("pclouddrive", "pCloud"),
    ("mega", "MEGA"),
    ("yandex.disk", "Yandex.Disk"),
    ("sync", "Syncthing"),
)


@dataclass(frozen=True, slots=True)
class SynchronisedFolder:
    """A folder a sync client appears to mirror, and how that was decided."""

    root: Path
    service: str
    evidence: str
    """Short, and written to be shown to a person: they are owed the reason, not a verdict."""


def _dropbox_roots() -> list[Path]:
    """Where Dropbox says it keeps its folders.

    `info.json` is Dropbox's own published way for other programs to find this, so it beats
    guessing at a folder name. Read-only, local, and a missing or broken file simply yields
    nothing: this is one signal among several and must never be the reason a backup fails.
    """
    candidates = [Path.home() / ".dropbox" / "info.json"]
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        candidates.append(Path(local_appdata) / "Dropbox" / "info.json")
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidates.append(Path(appdata) / "Dropbox" / "info.json")

    roots: list[Path] = []
    for candidate in candidates:
        try:
            raw = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(raw, dict):
            continue
        for account in raw.values():
            if isinstance(account, dict) and isinstance(account.get("path"), str):
                roots.append(Path(account["path"]))
    return roots


def _is_within(path: Path, root: Path) -> bool:
    """Whether *path* is *root* or sits inside it, without touching the filesystem.

    Resolution is deliberate: a symbolic link into a synchronised folder is still a file the sync
    client uploads. It is also why this cannot be a string comparison.
    """
    try:
        resolved = path.expanduser().resolve()
        resolved_root = root.expanduser().resolve()
    except OSError:  # pragma: no cover - a path the OS refuses to resolve at all
        return False
    return resolved == resolved_root or resolved_root in resolved.parents


def synchronised_folder(path: Path) -> SynchronisedFolder | None:
    """What appears to mirror *path*, or ``None`` when nothing does.

    The signals are tried strongest first, so the reason a person is shown is the best one
    available rather than whichever happened to match.
    """
    for variable, service in ENVIRONMENT_ROOTS:
        value = os.environ.get(variable)
        if value and _is_within(path, Path(value)):
            return SynchronisedFolder(
                root=Path(value),
                service=service,
                evidence=f"the {variable} environment variable points at it",
            )

    for root in _dropbox_roots():
        if _is_within(path, root):
            return SynchronisedFolder(
                root=root,
                service="Dropbox",
                evidence="Dropbox's own info.json lists it as one of its folders",
            )

    home = Path.home()
    for name, service in HOME_FOLDER_NAMES:
        for entry in _folders_named(home, name):
            if _is_within(path, entry):
                return SynchronisedFolder(
                    root=entry,
                    service=service,
                    evidence=f"it is inside {entry.name}, in your home folder",
                )
    return None


def _folders_named(home: Path, lowered_name: str) -> list[Path]:
    """Folders directly under *home* whose name matches, case ignored.

    Listed rather than probed, because the real names differ from the ones looked for: OneDrive's
    folder is `OneDrive - Contoso` on a work account, and Nextcloud lets the user rename theirs.
    A prefix match catches the first; the rename is what the environment variables and
    `info.json` are for.
    """
    try:
        entries = list(home.iterdir())
    except OSError:
        return []
    found = []
    for entry in entries:
        lowered = entry.name.lower()
        matches = lowered == lowered_name or lowered.startswith(f"{lowered_name} -")
        if matches and entry.is_dir():
            found.append(entry)
    return found
