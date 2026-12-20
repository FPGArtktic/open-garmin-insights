"""Robot keyword library for deciding whether a folder is one a sync client mirrors.

Keywords return plain data and never assert: the .robot suite does the asserting, so a failure
names the behaviour that broke rather than the helper that noticed.

The folders here are built, not found. No machine running these tests has OneDrive on it, and a
test that only passes on a machine that does is a test that never runs. What is being checked is
the decision, and the decision is made from an environment variable, a file Dropbox wrote, and a
folder name -- all three of which a test can produce exactly.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from OgiDatabase import _redirect_application_directories

from open_garmin_insights.cloud import ENVIRONMENT_ROOTS, synchronised_folder

_redirect_application_directories()


class OgiCloud:
    """Builds folders that look synchronised, and asks what the application makes of them."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._root: Path | None = None
        self._home: Path | None = None
        self._restore: dict[str, str | None] = {}

    # -- lifecycle ----------------------------------------------------------

    def a_home_folder_of_its_own(self) -> str:
        """A throwaway home directory, so a real one is never read or written. Returns it.

        Every variable the detection reads is cleared as well, not merely restored afterwards.
        A developer or a CI runner with real OneDrive or real Dropbox installed would otherwise
        bring their own answer into the test: "an ordinary folder is not mirrored" would be
        passing because the real OneDrive happens to be somewhere else, which is the machine
        being right rather than the code.
        """
        self.put_everything_back()
        self._root = Path(tempfile.mkdtemp(prefix="ogi-cloud-"))
        self._home = self._root / "home"
        self._home.mkdir()
        self._set("HOME", str(self._home))
        self._set("USERPROFILE", str(self._home))
        for variable, _service in ENVIRONMENT_ROOTS:
            self._set(variable, None)
        # Dropbox's `info.json` is looked for under these two as well as under the home
        # directory, so they are pointed at the throwaway home rather than left alone.
        for variable in ("LOCALAPPDATA", "APPDATA"):
            self._set(variable, str(self._home / variable.lower()))
        return str(self._home)

    def _set(self, name: str, value: str | None) -> None:
        if name not in self._restore:
            self._restore[name] = os.environ.get(name)
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value

    def put_everything_back(self) -> None:
        for name, value in self._restore.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        self._restore.clear()
        if self._root is not None:
            shutil.rmtree(self._root, ignore_errors=True)
            self._root = None
            self._home = None

    # -- building the signals -----------------------------------------------

    def a_folder_under_home_called(self, name: str) -> str:
        """A folder directly under the throwaway home. Returns its path."""
        assert self._home is not None
        folder = self._home / name
        folder.mkdir(parents=True, exist_ok=True)
        return str(folder)

    def a_subfolder_of(self, parent: str, name: str) -> str:
        folder = Path(parent) / name
        folder.mkdir(parents=True, exist_ok=True)
        return str(folder)

    def the_environment_variable(self, name: str, value: str) -> str:
        self._set(name, value)
        return value

    def dropbox_says_its_folder_is(self, folder: str) -> str:
        """Write the `info.json` Dropbox publishes for exactly this purpose. Returns its path."""
        assert self._home is not None
        info = self._home / ".dropbox" / "info.json"
        info.parent.mkdir(parents=True, exist_ok=True)
        info.write_text(json.dumps({"personal": {"path": folder, "host": 1}}), encoding="utf-8")
        return str(info)

    def dropbox_leaves_a_broken_info_file(self) -> str:
        assert self._home is not None
        info = self._home / ".dropbox" / "info.json"
        info.parent.mkdir(parents=True, exist_ok=True)
        info.write_text("{this is not json", encoding="utf-8")
        return str(info)

    # -- asking --------------------------------------------------------------

    def what_mirrors(self, folder: str) -> dict[str, str]:
        """What the application thinks mirrors *folder*. Empty values when nothing does."""
        found = synchronised_folder(Path(folder))
        if found is None:
            return {"service": "", "root": "", "evidence": ""}
        return {
            "service": found.service,
            "root": str(found.root),
            "evidence": found.evidence,
        }
