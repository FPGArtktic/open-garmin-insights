"""Write synthetic FIT files to disk, for a browser suite that has to upload one.

The browser suite cannot build bytes in memory and hand them to a file control: the control
takes a path. So the fixtures `fit_fixtures` generates are written into a folder the suite owns
and thrown away with it.

No assertion lives here. The keywords return paths and the `.robot` suite decides what they mean.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import fit_fixtures


class OgiFitFiles:
    """Keyword library: synthetic activity files on disk."""

    ROBOT_LIBRARY_SCOPE = "SUITE"

    def write_an_activity_file(self, folder: str, name: str = "run.fit", day: int = 0) -> str:
        """One activity file. *day* shifts the identity, so two days are two activities.

        `time_created` and `file_number` are what the importer reads as the file's own identity;
        moving only `start` leaves two files that the importer rightly calls one activity.
        """
        moved = fit_fixtures.DEFAULT_START + dt.timedelta(days=day)
        target = Path(folder)
        target.mkdir(parents=True, exist_ok=True)
        path = target / name
        path.write_bytes(
            fit_fixtures.build_activity(start=moved, time_created=moved, file_number=day)
        )
        return str(path)

    def write_an_archive(self, folder: str, name: str = "export.zip", day: int = 0) -> str:
        """A ZIP holding one activity file, shaped like the Garmin data export."""
        moved = fit_fixtures.DEFAULT_START + dt.timedelta(days=day)
        activity = fit_fixtures.build_activity(start=moved, time_created=moved, file_number=day)
        target = Path(folder)
        target.mkdir(parents=True, exist_ok=True)
        path = target / name
        path.write_bytes(fit_fixtures.build_zip([(f"{name}-{day}.fit", activity)]))
        return str(path)

    def write_a_file_that_is_not_fit(self, folder: str, name: str = "photo.fit") -> str:
        """A file with a FIT name and no FIT inside it, which the importer must refuse."""
        target = Path(folder)
        target.mkdir(parents=True, exist_ok=True)
        path = target / name
        path.write_bytes(fit_fixtures.build_not_fit_bytes())
        return str(path)

    def the_fixture_constants(self) -> dict[str, Any]:
        """What the fixtures claim, so a suite asserts against the generator and not a literal."""
        return {"start": fit_fixtures.DEFAULT_START.isoformat()}
