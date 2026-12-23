"""Robot keyword library for a gym session's sets and a pool session's lengths.

Keywords build a synthetic file, run the real importer over it, and read back what was stored,
what the analytics make of it and what the HTTP API answers. They never assert: the .robot suite
does, so a failure names the behaviour that broke.

The files come from :mod:`fit_fixtures`, modelled on the measured strength and pool files but
holding nothing from them.
"""

from __future__ import annotations

import datetime as dt
import io
import zipfile
from pathlib import Path
from typing import Any

import fit_fixtures
from fastapi.testclient import TestClient
from OgiApp import BASE_URL  # also redirects the application's directories

from open_garmin_insights.analytics import sets_and_lengths
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.garmin import fit_import, sync


def _forget(database: Database, activity_id: str) -> None:
    """Make the activity look as one imported before sets and lengths were stored does."""
    database.execute("DELETE FROM activity_set WHERE activity_id = ?", [activity_id])
    database.execute("DELETE FROM activity_length WHERE activity_id = ?", [activity_id])
    database.execute(
        "UPDATE activity SET pool_length_m = NULL, pool_length_unit = NULL, "
        "num_lengths = NULL, total_reps = NULL WHERE activity_id = ?",
        [activity_id],
    )


def _plain(value: Any) -> Any:
    """Datetimes as ISO text, so Robot compares text rather than objects."""
    if isinstance(value, dt.datetime):
        return value.astimezone(dt.UTC).isoformat()
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


class OgiSetsAndLengths:
    """A database, the files built for one test, and the application in front of both."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None
        self._files: dict[str, bytes] = {}

    # -- lifecycle -----------------------------------------------------------

    def open_a_database_for_sets_and_lengths(self) -> None:
        self.close_the_database_for_sets_and_lengths()
        self._database = initialise(None, "en")
        self._files.clear()

    def close_the_database_for_sets_and_lengths(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._database is not None:
            self._database.close()
            self._database = None

    def _db(self) -> Database:
        assert self._database is not None, "open the database first"
        return self._database

    def _http(self) -> TestClient:
        if self._client is None:
            client = TestClient(create_app(self._db(), Settings(language="en")), base_url=BASE_URL)
            client.__enter__()
            self._client = client
        return self._client

    # -- files ---------------------------------------------------------------

    def build_a_strength_file(self, name: str = "gym.fit", loads: Any = True) -> str:
        """The fixture's gym session. With *loads* false, no set carries a load at all."""
        sets = None
        if not loads or str(loads).lower() == "false":
            sets = [
                (kind, seconds, reps, 0.0 if weight is not None else None, category)
                for kind, seconds, reps, weight, category in fit_fixtures.STRENGTH_SETS
            ]
        self._files[name] = fit_fixtures.build_strength_session(sets=sets)
        return name

    def build_a_pool_file(
        self,
        name: str = "pool.fit",
        pool_length_m: float = 25.0,
        pool_length_unit: str = "metric",
        lengths: list[list[Any]] | None = None,
    ) -> str:
        """The fixture's pool swim, or one made of *lengths* given as
        ``[type, seconds, strokes, stroke, cadence]``."""
        chosen = [tuple(length) for length in lengths] if lengths else None
        self._files[name] = fit_fixtures.build_pool_session(
            lengths=chosen,  # type: ignore[arg-type]
            pool_length_m=float(pool_length_m),
            pool_length_unit=pool_length_unit,
            file_number=1,
        )
        return name

    def build_a_strength_file_whose_sets_share_a_number(self, name: str = "clash.fit") -> str:
        """Three sets, the second and third both numbered 1, as a malformed file could have."""
        start = fit_fixtures.DEFAULT_START
        messages = [
            (
                "SET",
                {
                    "timestamp": start,
                    "start_time": start,
                    "duration": 30.0 + index,
                    "set_type": "active",
                    "message_index": number,
                    "repetitions": 10 + index,
                },
            )
            for index, number in enumerate([0, 1, 1])
        ]
        self._files[name] = fit_fixtures.build_activity(
            sport="training",
            sub_sport="strength_training",
            distance_m=None,
            avg_speed_mps=None,
            with_position=False,
            laps=0,
            with_zones=False,
            file_number=3,
            extra_messages=messages,
        )
        return name

    def build_a_run_file(self, name: str = "run.fit") -> str:
        self._files[name] = fit_fixtures.build_activity(file_number=2)
        return name

    def import_the_file(self, name: str) -> dict[str, Any]:
        """Import through the real entry point, as an upload does."""
        outcome = fit_import.import_fit(self._db(), name, self._files[name])
        return {
            "result": outcome.result,
            "detail": outcome.detail,
            "activity_id": outcome.activity_id,
        }

    def import_the_file_as_the_garmin_sync_does(self, name: str, garmin_id: str) -> dict[str, Any]:
        """Hand the file to the sync's own import, zipped, as Garmin sends an original."""
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as archive:
            archive.writestr(f"{garmin_id}_ACTIVITY.fit", self._files[name])
        (outcome,) = sync._import_original(self._db(), garmin_id, packed.getvalue(), "UTC")
        return {
            "result": outcome.result,
            "detail": outcome.detail,
            "activity_id": outcome.activity_id,
        }

    def the_garmin_sync_would_fetch_it_again(self, garmin_id: str) -> bool:
        """Whether the next sync would download this Garmin activity a second time."""
        return not sync._already_fetched(self._db(), garmin_id)

    def store_the_file_again(self, name: str) -> str:
        """Parse and store without the duplicate check, so ``store()`` itself is what runs."""
        parsed = fit_import.parse_activity(self._files[name])
        fit_import.store(self._db(), parsed)
        return str(parsed.activity["activity_id"])

    def forget_the_sets_and_lengths(self, activity_id: str) -> None:
        """Make the activity look as one imported before sets and lengths were stored does."""
        _forget(self._db(), activity_id)

    def a_data_folder_with_gym_and_pool_sessions(
        self, data_dir: str, folder: str
    ) -> dict[str, str]:
        """A database holding gym and pool sessions, some without their sets and lengths, and
        every file on disk. Returns, per session, its file, its watch folder and its id.

        - ``gym`` and ``pool`` lost theirs, as an import from before they were kept leaves a
          session, and are there to be brought in again;
        - ``gym_missing`` lost its sets and keeps that way, for the screen that says what to do;
        - ``gym_kept`` and ``pool_kept`` hold theirs, for the screens themselves;
        - ``gym_unloaded`` holds sets of which not one carries a load.

        Each file sits in a watch folder of its own, ``<folder>/<key>/GARMIN/Activity``, so one
        can be uploaded and another read from its folder without either test depending on the
        other having run. Written before the application starts: DuckDB allows one read-write
        process, so a suite cannot reach into the database while the application holds it.
        """
        start = fit_fixtures.DEFAULT_START
        unloaded = [
            (kind, seconds, reps, 0.0 if weight is not None else None, category)
            for kind, seconds, reps, weight, category in fit_fixtures.STRENGTH_SETS
        ]

        def at(days: int) -> dict[str, Any]:
            moment = start + dt.timedelta(days=days)
            return {"start": moment, "time_created": moment, "file_number": days}

        files = {
            "gym": (fit_fixtures.build_strength_session(**at(0)), True),
            "pool": (fit_fixtures.build_pool_session(**at(1)), True),
            "gym_missing": (fit_fixtures.build_strength_session(**at(2)), True),
            "gym_kept": (fit_fixtures.build_strength_session(**at(3)), False),
            "gym_unloaded": (fit_fixtures.build_strength_session(sets=unloaded, **at(4)), False),
            "pool_kept": (fit_fixtures.build_pool_session(**at(5)), False),
        }
        root = Path(data_dir)
        root.mkdir(parents=True, exist_ok=True)
        found: dict[str, str] = {}
        database = initialise(root / "open-garmin-insights.duckdb")
        try:
            for key, (data, lost) in files.items():
                watch = Path(folder) / key
                activities = watch / "GARMIN" / "Activity"
                activities.mkdir(parents=True, exist_ok=True)
                path = activities / f"{key}.fit"
                path.write_bytes(data)
                outcome = fit_import.import_fit(database, path.name, data)
                assert outcome.result == "imported" and outcome.activity_id, outcome
                if lost:
                    _forget(database, outcome.activity_id)
                found[key] = str(path)
                found[f"{key}_folder"] = str(watch)
                found[f"{key}_id"] = outcome.activity_id
        finally:
            database.close()
        return found

    def forget_one_set(self, activity_id: str, set_index: int) -> None:
        self._db().execute(
            "DELETE FROM activity_set WHERE activity_id = ? AND set_index = ?",
            [activity_id, int(set_index)],
        )

    # -- what was stored -----------------------------------------------------

    def stored_sets(self, activity_id: str) -> list[dict[str, Any]]:
        return _plain(
            self._db().query_dicts(
                "SELECT * EXCLUDE (activity_id) FROM activity_set WHERE activity_id = ? "
                "ORDER BY set_index",
                [activity_id],
            )
        )

    def stored_lengths(self, activity_id: str) -> list[dict[str, Any]]:
        return _plain(
            self._db().query_dicts(
                "SELECT * EXCLUDE (activity_id) FROM activity_length WHERE activity_id = ? "
                "ORDER BY length_index",
                [activity_id],
            )
        )

    def stored_activity(self, activity_id: str) -> dict[str, Any]:
        rows = self._db().query_dicts(
            "SELECT sport, sub_sport, pool_length_m, pool_length_unit, num_lengths, total_reps "
            "FROM activity WHERE activity_id = ?",
            [activity_id],
        )
        return rows[0] if rows else {}

    # -- what the athlete says -----------------------------------------------

    def the_athlete_edits_a_set(
        self,
        activity_id: str,
        set_index: int,
        label: str | None = None,
        load_kg: Any = None,
        excluded: Any = False,
    ) -> None:
        sets_and_lengths.edit_set(
            self._db(),
            activity_id,
            int(set_index),
            exercise_label=label,
            load_kg=None if load_kg in (None, "", "None") else float(load_kg),
            excluded=str(excluded).lower() == "true",
        )

    def the_athlete_excludes_a_length(
        self, activity_id: str, length_index: int, excluded: Any = True
    ) -> None:
        sets_and_lengths.edit_length(
            self._db(), activity_id, int(length_index), excluded=str(excluded).lower() == "true"
        )

    # -- what the analytics make of it ---------------------------------------

    def strength_sets_of(self, activity_id: str) -> dict[str, Any] | None:
        return _plain(sets_and_lengths.strength_sets(self._db(), activity_id))

    def pool_lengths_of(self, activity_id: str) -> dict[str, Any] | None:
        return _plain(sets_and_lengths.pool_lengths(self._db(), activity_id))

    def the_thresholds(self) -> dict[str, float]:
        return {
            "max_reps_per_s": sets_and_lengths.MAX_REPS_PER_S,
            "max_s_per_rep": sets_and_lengths.MAX_S_PER_REP,
            "max_rest_s": sets_and_lengths.MAX_REST_S,
            "strokes_low": sets_and_lengths.STROKES_LOW,
            "strokes_high": sets_and_lengths.STROKES_HIGH,
        }

    # -- the HTTP API --------------------------------------------------------

    def api_get(self, path: str) -> dict[str, Any]:
        answer = self._http().get(path)
        return {"status": answer.status_code, "body": answer.json()}

    def api_put(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        answer = self._http().put(path, json=body)
        return {"status": answer.status_code, "body": answer.json()}
