"""Robot keyword library that attacks the privacy circle the way a viewer of shared routes would.

Nothing here asserts. Every keyword returns plain numbers and ``route_privacy.robot`` decides what
they mean.

A viewer sees routes, never the stored records: where each drawn track begins and ends. So every
attack here reads only the first and the last point of what ``route.route`` returns, fits a circle
through them, and measures how far the circle's middle -- or a guess built from several middles --
lies from the door the runs really started at. The door and every distance are this library's
own: positions are planted from the door here and measured here with a great-circle formula
written out again, so the check and the thing checked do not share an implementation.

The runs are synthetic. Each leaves a made-up door, jittered the way a watch's first fix scatters
(about 44 m in nine cases out of ten, as measured on the author's 184 activities), goes out in its
own direction and comes back to the door, jittered again.
"""

from __future__ import annotations

import hashlib
import math
import random
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import OgiDatabase  # noqa: F401 - redirects the data folders before anything writes settings

from open_garmin_insights.analytics import route
from open_garmin_insights.backup import restore_backup, write_backup
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.export import export_everything
from open_garmin_insights.query import QueryError, run_query

#: The mean Earth radius, written out again rather than imported.
EARTH_M = 6_371_008.8

#: Metres between records: one record a second at 3 m/s.
STEP_M = 3.0

#: The scatter of a watch's first fix, per axis, in metres: 2.15 of these is 43 m, so nine starts
#: in ten land within the 44 m measured round one door.
JITTER_SIGMA_M = 20.0


def _on_the_grid(near: tuple[float, float], offset: float) -> tuple[float, float]:
    """A place close to *near* where two faces of the grid the shift is drawn on cross the
    ground (*offset* 0), or two of the half-way planes between them do (*offset* 0.5).

    The grid is the module's: cubes of ``route.SHIFT_CELL_M`` in Earth-centred coordinates. Its
    size is read from there because the point is to put a door exactly where a shift that jumped
    would jump; nothing about the shift itself is read.
    """
    scale = route.EARTH_RADIUS_M / route.SHIFT_CELL_M
    phi, lam = math.radians(near[0]), math.radians(near[1])
    x = round(scale * math.cos(phi) * math.cos(lam) - offset) + offset
    y = round(scale * math.cos(phi) * math.sin(lam) - offset) + offset
    lat = math.degrees(math.acos(math.hypot(x, y) / scale)) * (1 if near[0] >= 0 else -1)
    return lat, math.degrees(math.atan2(y, x))


#: Made-up places. Nobody lives at any of them.
PLACES: dict[str, tuple[float, float]] = {
    "door": (23.5037, 10.0061),
    # A place the viewer knows, five kilometres away: a race start, a club's car park.
    "known place": (23.5487, 10.0061),
    # Where two faces of the grid cross the ground, so the door's starts fall into four cells.
    "door on the grid": _on_the_grid((23.5037, 10.0061), 0.0),
    # Half way between, where a shift taken from the nearest node would jump.
    "door mid-cell": _on_the_grid((23.5037, 10.0061), 0.5),
    "far north": (69.9013, 25.0042),
    "antimeridian": (-16.5021, 179.9987),
    "null island": (0.0007, -0.0004),
}


def _great_circle_m(lat_a: float, lon_a: float, lat_b: float, lon_b: float) -> float:
    phi_a, phi_b = math.radians(lat_a), math.radians(lat_b)
    half = (
        math.sin((phi_b - phi_a) / 2) ** 2
        + math.cos(phi_a) * math.cos(phi_b) * math.sin(math.radians(lon_b - lon_a) / 2) ** 2
    )
    return 2 * EARTH_M * math.asin(math.sqrt(min(1.0, half)))


def _at(origin: tuple[float, float], east_m: float, north_m: float) -> tuple[float, float]:
    """The position *east_m* east and *north_m* north of *origin*, on a local flat approximation."""
    lat, lon = origin
    moved_lon = lon + east_m / (111_320.0 * math.cos(math.radians(lat)))
    return lat + north_m / 111_320.0, (moved_lon + 540.0) % 360.0 - 180.0


def _local(origin: tuple[float, float], point: tuple[float, float]) -> tuple[float, float]:
    """*point* as metres east and north of *origin*, on the same flat approximation."""
    d_lon = (point[1] - origin[1] + 540.0) % 360.0 - 180.0
    return (
        d_lon * 111_320.0 * math.cos(math.radians(origin[0])),
        (point[0] - origin[0]) * 111_320.0,
    )


def _fit_circle(points: list[tuple[float, float]]) -> tuple[float, float, float]:
    """The middle (east, north) of the circle through *points*, and the RMS miss, in metres.

    An algebraic least-squares fit: x^2 + y^2 + a x + b y + c = 0, solved through its 3x3 normal
    equations, which is all a viewer with a spreadsheet would need.
    """
    rows = [(x, y, 1.0, -(x * x + y * y)) for x, y in points]
    m = [[sum(r[i] * r[j] for r in rows) for j in range(3)] for i in range(3)]
    v = [sum(r[i] * r[3] for r in rows) for i in range(3)]
    for col in range(3):  # Gaussian elimination with partial pivoting
        pivot = max(range(col, 3), key=lambda k: abs(m[k][col]))
        m[col], m[pivot] = m[pivot], m[col]
        v[col], v[pivot] = v[pivot], v[col]
        for k in range(col + 1, 3):
            factor = m[k][col] / m[col][col]
            m[k] = [a - factor * b for a, b in zip(m[k], m[col], strict=True)]
            v[k] -= factor * v[col]
    solution = [0.0, 0.0, 0.0]
    for k in (2, 1, 0):
        solution[k] = (v[k] - sum(m[k][j] * solution[j] for j in range(k + 1, 3))) / m[k][k]
    a, b, c = solution
    east, north = -a / 2, -b / 2
    radius = math.sqrt(max(0.0, east * east + north * north - c))
    miss = math.sqrt(
        sum((math.hypot(x - east, y - north) - radius) ** 2 for x, y in points) / len(points)
    )
    return east, north, miss


class OgiRoutePrivacy:
    """Plants runs from made-up doors and reads routes back as a viewer of them would."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._runs: dict[str, list[str]] = {}
        self._count = 0
        self._folder: Path | None = None

    # -- lifecycle -----------------------------------------------------

    def open_an_empty_database(self, in_a_file: bool = False) -> None:
        """A migrated database with no activities, in memory or in a throwaway file."""
        self.close_the_database()
        path = None
        if in_a_file:
            self._folder = Path(tempfile.mkdtemp(prefix="ogi-route-privacy-"))
            path = self._folder / "open-garmin-insights.duckdb"
        self._database = initialise(path, "en")
        self._runs = {}

    def reopen_the_database(self) -> None:
        """Close the file and open it again, as the next start of the application does."""
        assert self._database is not None and self._database.path is not None
        path = self._database.path
        self._database.close()
        self._database = initialise(path, "en")

    def close_the_database(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None

    # -- planting ------------------------------------------------------

    def plant_runs_from(
        self,
        place: str,
        count: int = 12,
        reach_m: float = 800,
        jitter: bool = True,
        seed: int = 1,
    ) -> list[str]:
        """*count* out-and-back runs from *place*, each in its own direction. Returns their ids."""
        assert self._database is not None, "open a database first"
        door = PLACES[place]
        rng = random.Random(f"{place}:{seed}")
        sigma = JITTER_SIGMA_M if jitter else 0.0
        ids = []
        for index in range(int(count)):
            heading = 2 * math.pi * index / int(count) + rng.uniform(-0.2, 0.2)
            start = (rng.gauss(0, sigma), rng.gauss(0, sigma))
            finish = (rng.gauss(0, sigma), rng.gauss(0, sigma))
            turn = (
                start[0] + float(reach_m) * math.sin(heading),
                start[1] + float(reach_m) * math.cos(heading),
            )
            path = _line(start, turn) + _line(turn, finish)[1:]
            positions = [_at(door, east, north) for east, north in path]
            self._count += 1
            ids.append(self._insert(f"run-{self._count}", positions))
        self._runs.setdefault(place, []).extend(ids)
        return ids

    def _insert(self, activity_id: str, positions: list[tuple[float, float]]) -> str:
        assert self._database is not None
        self._database.execute(
            """
            INSERT INTO activity (activity_id, source, sport, name, start_time, local_date,
                                  duration_s, distance_m, dedupe_key, has_records)
            VALUES (?, 'fit', 'running', 'Synthetic run', TIMESTAMPTZ '2026-12-20 06:00:00+00',
                    DATE '2026-12-20', ?, ?, ?, true)
            """,
            [activity_id, float(len(positions)), STEP_M * len(positions), f"k-{activity_id}"],
        )
        self._database.cursor().executemany(
            "INSERT INTO activity_record (activity_id, elapsed_s, latitude, longitude, "
            "altitude_m, distance_m, hr_bpm) VALUES (?, ?, ?, ?, 100.0, ?, 150)",
            [
                (activity_id, float(i), lat, lon, STEP_M * i)
                for i, (lat, lon) in enumerate(positions)
            ],
        )
        return activity_id

    # -- the key -------------------------------------------------------

    def use_the_privacy_key(self, seed: Any) -> None:
        """Replace the key with one made from *seed*, as another installation would hold."""
        assert self._database is not None
        self._database.execute("DELETE FROM privacy_key")
        self._database.execute(
            "INSERT INTO privacy_key (id, key, created_at) VALUES (1, ?, current_timestamp)",
            [hashlib.sha256(f"key {seed}".encode()).digest()],
        )

    def restore_a_backup_without_a_key(self) -> None:
        """Restore, over this database, a backup written at schema 4, before the key existed."""
        assert self._database is not None and self._database.path is not None
        folder = Path(tempfile.mkdtemp(prefix="ogi-route-privacy-old-"))
        old = Database.open(folder / "old.duckdb")
        try:
            old.migrate(up_to=4)
            written = write_backup(old, Settings(language="en"), folder)
        finally:
            old.close()
        restore_backup(
            self._database, written.path, Settings(language="en"), safety_backup_dir=None
        )

    def privacy_keys_stored(self) -> int:
        assert self._database is not None
        row = self._database.query_one("SELECT count(*) FROM privacy_key")
        return int(row[0]) if row else 0

    # -- what a viewer sees ----------------------------------------------

    def _route(self, activity_id: str, radius_m: float) -> dict[str, Any]:
        assert self._database is not None
        answer = route.route(self._database, activity_id, float(radius_m))
        assert answer is not None
        return answer

    def route_answer(self, activity_id: str, radius_m: float = 300) -> dict[str, Any]:
        return self._route(activity_id, radius_m)

    def _visible_ends(self, place: str, radius_m: float) -> list[tuple[float, float]]:
        door = PLACES[place]
        ends = []
        for activity_id in self._runs[place]:
            track = self._route(activity_id, radius_m)["track"]
            if not track["latitude_deg"]:
                continue
            for index in (0, -1):
                point = (track["latitude_deg"][index], track["longitude_deg"][index])
                ends.append(_local(door, point))
        return ends

    def _middle(self, place: str, radius_m: float) -> tuple[float, float, float]:
        """The middle a viewer fits to *place*'s drawn ends, as metres from the real door."""
        return _fit_circle(self._visible_ends(place, radius_m))

    def middles_found(self, place: str, keys: int = 20, radius_m: float = 300) -> list[float]:
        """For each of *keys* keys, how far the fitted middle lies from the real door, in metres."""
        found = []
        for seed in range(int(keys)):
            self.use_the_privacy_key(seed)
            east, north, _ = self._middle(place, radius_m)
            found.append(math.hypot(east, north))
        return found

    def misses_of_the_fit(self, place: str, keys: int = 20, radius_m: float = 300) -> list[float]:
        """For each key, how far the drawn ends lie off one circle (RMS, metres)."""
        misses = []
        for seed in range(int(keys)):
            self.use_the_privacy_key(seed)
            misses.append(self._middle(place, radius_m)[2])
        return misses

    def doors_guessed_from_a_known_place(
        self, place: str, known: str, keys: int = 20, radius_m: float = 300
    ) -> list[float]:
        """The viewer knows exactly where *known* is, so its fitted middle tells them the shift
        there. Subtracting that shift from the middle fitted round *place* is their guess at the
        door. Returns how far each guess misses, in metres."""
        misses = []
        for seed in range(int(keys)):
            self.use_the_privacy_key(seed)
            east, north, _ = self._middle(place, radius_m)
            # Fitted in metres from the known place itself, this middle *is* the shift there.
            shift_east, shift_north, _ = self._middle(known, radius_m)
            misses.append(math.hypot(east - shift_east, north - shift_north))
        return misses

    def doors_guessed_from_a_place_known_at(
        self, place: str, metres: float, keys: int = 20, radius_m: float = 300
    ) -> list[float]:
        """As ``doors guessed from a known place``, with the known place *metres* from the door
        in four directions in turn, so the answer is about the distance and not one direction."""
        door = PLACES[place]
        misses: list[float] = []
        for bearing in (20, 110, 200, 290):
            name = f"known at {metres} m, bearing {bearing}"
            turn = math.radians(bearing)
            PLACES[name] = _at(door, float(metres) * math.sin(turn), float(metres) * math.cos(turn))
            self.plant_runs_from(name, count=12, seed=bearing)
            misses.extend(
                self.doors_guessed_from_a_known_place(
                    place, name, keys=max(1, int(keys) // 4), radius_m=radius_m
                )
            )
        return misses

    def doors_guessed_from_the_first_counter(
        self, place: str, keys: int = 10, radius_m: float = 300
    ) -> list[float]:
        """A video's first frame shows how far the run had gone when the marker appears. Walk
        back that far along the way the first drawn stretch came from: on these straight runs, a
        viewer with a map following the road. Returns how far each run's guess misses, in metres.
        """
        door = PLACES[place]
        misses = []
        for seed in range(int(keys)):
            self.use_the_privacy_key(seed)
            for activity_id in self._runs[place]:
                track = self._route(activity_id, radius_m)["track"]
                first = _local(door, (track["latitude_deg"][0], track["longitude_deg"][0]))
                later = _local(door, (track["latitude_deg"][5], track["longitude_deg"][5]))
                back = (first[0] - later[0], first[1] - later[1])
                length = math.hypot(*back)
                gone = float(track["distance_m"][0])
                guess = (first[0] + back[0] / length * gone, first[1] + back[1] / length * gone)
                misses.append(math.hypot(*guess))
        return misses

    def doors_guessed_from_the_totals(
        self, place: str, keys: int = 10, radius_m: float = 300
    ) -> list[float]:
        """A route image, or a video's last frame, shows the activity's total distance, and the
        drawn route can be measured on a map. What is missing is both hidden stretches together;
        on a run that leaves and comes back by one street, each is about half of it. Walk back
        that far along the way the first drawn stretch came from. Returns the misses, in metres.
        """
        door = PLACES[place]
        misses = []
        for seed in range(int(keys)):
            self.use_the_privacy_key(seed)
            for activity_id in self._runs[place]:
                answer = self._route(activity_id, radius_m)
                track = answer["track"]
                drawn = float(track["distance_m"][-1]) - float(track["distance_m"][0])
                hidden = (float(answer["totals"]["distance_m"]) - drawn) / 2
                first = _local(door, (track["latitude_deg"][0], track["longitude_deg"][0]))
                later = _local(door, (track["latitude_deg"][5], track["longitude_deg"][5]))
                back = (first[0] - later[0], first[1] - later[1])
                length = math.hypot(*back)
                guess = (first[0] + back[0] / length * hidden, first[1] + back[1] / length * hidden)
                misses.append(math.hypot(*guess))
        return misses

    def doors_guessed_from_two_radii(
        self, place: str, keys: int = 20, first_m: float = 300, second_m: float = 600
    ) -> list[float]:
        """If the shift grew in step with the radius, the middles at two radii would lie on one
        line through the door, at distances in the ratio of the radii, and the door would follow
        exactly. Returns how far that guess misses, in metres."""
        ratio = float(second_m) / float(first_m)
        misses = []
        for seed in range(int(keys)):
            self.use_the_privacy_key(seed)
            e1, n1, _ = self._middle(place, first_m)
            e2, n2, _ = self._middle(place, second_m)
            guess = ((ratio * e1 - e2) / (ratio - 1), (ratio * n1 - n2) / (ratio - 1))
            misses.append(math.hypot(*guess))
        return misses

    def closest_and_farthest_hidden_edge(
        self, places: list[str], keys: int = 20, radius_m: float = 300
    ) -> dict[str, float]:
        """Over every key and every run from *places*: the closest any drawn point comes to its
        run's own stored first or last position, and the farthest the first drawn point lies from
        the first stored one. In metres."""
        assert self._database is not None
        closest, farthest = math.inf, 0.0
        for seed in range(int(keys)):
            self.use_the_privacy_key(seed)
            for place in places:
                for activity_id in self._runs[place]:
                    first, last = self._stored_ends(activity_id)
                    track = self._route(activity_id, radius_m)["track"]
                    points = list(zip(track["latitude_deg"], track["longitude_deg"], strict=True))
                    for lat, lon in points:
                        closest = min(
                            closest,
                            _great_circle_m(lat, lon, *first),
                            _great_circle_m(lat, lon, *last),
                        )
                    if points:
                        farthest = max(farthest, _great_circle_m(*points[0], *first))
        return {"closest_m": closest, "farthest_first_m": farthest}

    def _stored_ends(self, activity_id: str) -> tuple[tuple[float, float], tuple[float, float]]:
        assert self._database is not None
        rows = self._database.query(
            "SELECT latitude, longitude FROM activity_record WHERE activity_id = ? "
            "ORDER BY elapsed_s",
            [activity_id],
        )
        return (float(rows[0][0]), float(rows[0][1])), (float(rows[-1][0]), float(rows[-1][1]))

    # -- where the key goes ----------------------------------------------

    def routes_drawn(self, place: str, radius_m: float = 300) -> list[list[float]]:
        """Every drawn point of every run from *place*, flattened, to compare two readings."""
        drawn = []
        for activity_id in self._runs[place]:
            track = self._route(activity_id, radius_m)["track"]
            drawn.append(track["latitude_deg"] + track["longitude_deg"])
        return drawn

    def restore_a_backup_into_a_new_database(self) -> None:
        """Write a backup, restore it into a fresh database file, and carry on with that one."""
        assert self._database is not None
        folder = Path(tempfile.mkdtemp(prefix="ogi-route-privacy-backup-"))
        written = write_backup(self._database, Settings(language="en"), folder)
        runs = self._runs
        self.close_the_database()
        fresh = initialise(folder / "restored.duckdb", "en")
        restore_backup(fresh, written.path, Settings(language="en"), safety_backup_dir=None)
        self._database = fresh
        self._runs = runs

    def the_key_in_hex(self) -> str:
        assert self._database is not None
        return route.privacy_key(self._database).hex()

    def names_and_text_in_the_plain_export(self, fmt: str = "csv") -> dict[str, Any]:
        """The file names in a plain export, and all its content as text, to look for the key in."""
        assert self._database is not None
        folder = Path(tempfile.mkdtemp(prefix="ogi-route-privacy-export-"))
        result = export_everything(self._database, folder, fmt)  # type: ignore[arg-type]
        with zipfile.ZipFile(result.path) as archive:
            names = sorted(archive.namelist())
            text = b"".join(archive.read(name) for name in names)
        return {"names": names, "text": text.hex() + text.decode("utf-8", "replace")}

    def query_the_key(self) -> str:
        """What ``query_sql`` says to a query that names the key: the refusal's code."""
        assert self._database is not None
        try:
            run_query(self._database, "SELECT key FROM privacy_key")
        except QueryError as error:
            return error.code
        return "answered"


def _line(a: tuple[float, float], b: tuple[float, float]) -> list[tuple[float, float]]:
    """Points every :data:`STEP_M` metres from *a* to *b*, both included."""
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    steps = max(1, round(length / STEP_M))
    return [
        (a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps)
        for i in range(steps + 1)
    ]
