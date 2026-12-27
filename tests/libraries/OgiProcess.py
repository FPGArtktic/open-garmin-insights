"""Robot keyword library that starts the real application as a separate process.

Every other suite drives the app in-process, which cannot catch a mistake in ``main()`` itself,
such as opening the wrong database. This library runs the installed console script exactly as a
user would, against a throwaway data directory, and reports what it answered.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from ogi_temp import run_root, temp_root

START_TIMEOUT_S = 60.0
POLL_INTERVAL_S = 0.25
#: Where an application under test looks for map tiles when no suite has started a tile server:
#: a loopback port nothing listens on, so a tile is refused at once and nothing leaves the machine.
NO_TILE_SERVER = "http://127.0.0.1:9/{z}/{x}/{y}.png"


def _redirect_application_directories() -> None:
    """Never let a suite touch the real user data directory.

    This library launches the application as a *separate* process with its own environment, so
    for a long time it needed no guard of its own. It does now: its seeding keywords open a
    database and write a backup **inside the Robot process**, and anything those call that
    resolves a path - ``staging_root()`` among them - reads this process's environment. Without
    this, running the suite on its own left a ``tmp`` directory in the developer's real data
    directory. ``tests/robot/__init__.robot`` covers a whole run; a single-suite run is exactly
    what this is for.
    """
    for variable, suffix in (
        ("OGI_DATA_DIR", "data"),
        ("OGI_DOCUMENTS_DIR", "documents"),
        ("OGI_DOWNLOADS_DIR", "downloads"),
    ):
        if not os.environ.get(variable):
            path = Path(tempfile.gettempdir()) / f"ogi-robot-{suffix}"
            path.mkdir(parents=True, exist_ok=True)
            os.environ[variable] = str(path)


_redirect_application_directories()


def _isolate_the_keyring(environment: dict[str, str]) -> dict[str, str]:
    """Point the application's keyring at one this suite owns, and return the environment.

    **Every launcher here must call this.** Without it an interface test that clicks "remember
    this password" stores a test password in the developer's real wallet and leaves it there:
    the machine this was written on resolves ``keyring`` to a live SecretService, and the
    application cannot tell one keyring from another - which is the whole point of a keyring.

    In-process suites replace ``secret_store`` with a recorder instead, which is not available
    here because the application runs in a *separate process* with its own imports.

    Selected through ``keyring``'s own two environment variables, so nothing in ``src/`` knows
    this exists. ``ogi_test_keyring`` lives beside this file and is reachable because
    ``PYTHONPATH`` is pointed at this directory; any ``PYTHONPATH`` already set is kept, since
    on Windows the launcher may need it.
    """
    libraries = str(Path(__file__).resolve().parent)
    existing = environment.get("PYTHONPATH", "")
    environment["PYTHONPATH"] = libraries if not existing else libraries + os.pathsep + existing
    environment["PYTHON_KEYRING_BACKEND"] = "ogi_test_keyring.Keyring"
    environment["OGI_TEST_KEYRING_FILE"] = str(run_root() / "keyring.json")
    return environment


def _start_with_console_drained(
    command: list[str], environment: dict[str, str]
) -> subprocess.Popen[bytes]:
    """Start *command* with its console output read as it is written, and return the process.

    An unread pipe fills and then blocks the child on its next write. The application logs every
    request to its console, so a long-running suite filled it: at 64 KiB on Linux, which no
    suite reached, but at 4 KiB on Windows, where the assistant stopped answering mid-suite on
    2026-12-27 with its log 4200 bytes long. A thread keeps the pipe empty and the bytes in
    memory, so a failure can still report what the application printed.
    """
    process = subprocess.Popen(
        command, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    collected = bytearray()

    def drain() -> None:
        stream = process.stdout
        if stream is None:
            return
        with contextlib.suppress(ValueError, OSError):
            while chunk := stream.read1(65536):
                collected.extend(chunk)

    reader = threading.Thread(target=drain, name="ogi-console", daemon=True)
    reader.start()
    process.ogi_console = (reader, collected)  # type: ignore[attr-defined]
    return process


def _console_output(process: subprocess.Popen[bytes]) -> bytes:
    """What *process* printed, once it has ended; see `_start_with_console_drained`."""
    reader, collected = process.ogi_console  # type: ignore[attr-defined]
    reader.join(timeout=10)
    return bytes(collected)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class OgiProcess:
    """Starts and stops the application as a subprocess."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._process: subprocess.Popen[bytes] | None = None
        self._port: int | None = None
        self._data_dir: Path | None = None

    def start_the_application_as_a_process(self, data_dir: str, offline: bool = False) -> int:
        """Launch ``open-garmin-insights`` and wait until it answers. Returns the port."""
        # Prefer the installed console script: that is what a user runs, so that is what the
        # test should launch. Fall back to the module for an environment without it on PATH.
        script = shutil.which("open-garmin-insights")
        launcher = [script] if script else [sys.executable, "-m", "open_garmin_insights.app"]
        return self._launch(data_dir, launcher, offline=offline)

    def start_the_application_from_the_executable_entry(self, data_dir: str) -> int:
        """Run the file PyInstaller freezes as a plain script, the way the executable starts it.

        A plain script gets no parent package and its own folder first on ``sys.path``; both
        broke the first executable while every test that started the console script passed.
        """
        entry = Path(__file__).resolve().parents[2] / "scripts" / "executable_entry.py"
        return self._launch(data_dir, [sys.executable, str(entry)])

    def start_the_application_with_a_fake_garmin(
        self, data_dir: str, mfa_code: str = "", days: int = 0, activities: int = 0
    ) -> int:
        """The real application, with a scripted Garmin account in place of the library.

        ``garmin_fake_launcher.py`` is the process: it runs ``main()`` exactly as the console
        script does, after putting ``FakeGarmin`` where the library would be imported. Requests
        to the account wait while ``Hold Garmin Requests`` is in force.
        """
        spec = {
            "mfa_code": mfa_code or None,
            "days": int(days),
            "activities": int(activities),
            "hold": str(Path(data_dir) / "garmin-hold"),
        }
        launcher = [sys.executable, str(Path(__file__).with_name("garmin_fake_launcher.py"))]
        return self._launch(data_dir, launcher, extra={"OGI_FAKE_GARMIN": json.dumps(spec)})

    def start_the_application_recording_folder_openings(self, data_dir: str) -> int:
        """The real application, with **Open folder** noted down instead of shown. Returns the port.

        ``folder_recording_launcher.py`` is the process; what it was asked to open is read back
        with ``Folders The Application Opened``.
        """
        record = Path(data_dir) / "folders-opened.txt"
        record.unlink(missing_ok=True)
        launcher = [sys.executable, str(Path(__file__).with_name("folder_recording_launcher.py"))]
        return self._launch(data_dir, launcher, extra={"OGI_RECORD_FOLDERS": str(record)})

    def folders_the_application_opened(self, data_dir: str) -> list[str]:
        """Takes the directory, not the instance's: this library lives for one test only."""
        record = Path(data_dir) / "folders-opened.txt"
        if not record.exists():
            return []
        return [line for line in record.read_text(encoding="utf-8").splitlines() if line]

    def start_the_application_with_a_library_path(
        self, data_dir: str, library_path: str, original: str | None = None, frozen: bool = True
    ) -> int:
        """The real application, started the way a one-file build's bootloader leaves it.

        ``LD_LIBRARY_PATH`` is *library_path*, ``LD_LIBRARY_PATH_ORIG`` is *original* when given and
        absent when not, and ``frozen_launcher.py`` sets ``sys.frozen`` when *frozen* is true. A
        stand-in ``xdg-open`` first on ``PATH`` writes down the environment **Open folder** starts
        it with; read it back with ``Environment Of The File Manager It Started``. Linux only:
        Windows opens a folder with ``os.startfile`` and has no such variable. Returns the port.
        """
        root = Path(data_dir)
        tools = root / "tools"
        tools.mkdir(parents=True, exist_ok=True)
        record = root / "file-manager-environment.json"
        record.unlink(missing_ok=True)
        stand_in = tools / "xdg-open"
        stand_in.write_text(
            f"#!{sys.executable}\n"
            "import json, os, sys\n"
            f"with open({str(record)!r}, 'w', encoding='utf-8') as handle:\n"
            "    json.dump({'argv': sys.argv[1:], 'environment': dict(os.environ)}, handle)\n",
            encoding="utf-8",
        )
        stand_in.chmod(0o755)
        extra = {
            "PATH": f"{tools}{os.pathsep}{os.environ.get('PATH', '')}",
            "LD_LIBRARY_PATH": library_path,
            "OGI_PRETEND_FROZEN": "1" if frozen else "0",
        }
        if original is not None:
            extra["LD_LIBRARY_PATH_ORIG"] = original
        launcher = [sys.executable, str(Path(__file__).with_name("frozen_launcher.py"))]
        # The suite's own environment may carry an original from somewhere else; "none" must mean
        # none, or the case where the bootloader found no path would test nothing.
        drop = ["LD_LIBRARY_PATH_ORIG"] if original is None else None
        return self._launch(data_dir, launcher, extra=extra, drop=drop)

    def environment_of_the_file_manager_it_started(
        self, data_dir: str, timeout: float = 15
    ) -> dict:
        """What the stand-in ``xdg-open`` was started with: ``argv`` and ``environment``."""
        record = Path(data_dir) / "file-manager-environment.json"
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if record.exists():
                with contextlib.suppress(ValueError):
                    return json.loads(record.read_text(encoding="utf-8"))
            time.sleep(0.1)
        return {}

    def start_the_application_recording_connections(
        self, data_dir: str, offline: bool = True
    ) -> int:
        """The real application with every connection beyond this computer noted. Returns the port.

        ``connection_recording_launcher.py`` is the process; read the note back with
        ``Connections The Application Tried``.
        """
        record = Path(data_dir) / "connections.txt"
        record.unlink(missing_ok=True)
        launcher = [
            sys.executable,
            str(Path(__file__).with_name("connection_recording_launcher.py")),
        ]
        return self._launch(
            data_dir, launcher, offline=offline, extra={"OGI_RECORD_CONNECTIONS": str(record)}
        )

    def connections_the_application_tried(self, data_dir: str) -> list[str]:
        """Every non-loopback connect and every name lookup the process made, in order."""
        record = Path(data_dir) / "connections.txt"
        if not record.exists():
            return []
        return [line for line in record.read_text(encoding="utf-8").splitlines() if line]

    @staticmethod
    def _environment(data_dir: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
        environment = _isolate_the_keyring(dict(os.environ))
        environment["OGI_DATA_DIR"] = str(data_dir)
        environment["OGI_DOCUMENTS_DIR"] = str(data_dir / "documents")
        environment["OGI_DOWNLOADS_DIR"] = str(data_dir / "downloads")
        # Map tiles from nowhere unless a suite started its own tile server: an application under
        # test that opens an activity online must never ask OpenStreetMap for a tile.
        environment.setdefault("OGI_TILE_URL", NO_TILE_SERVER)
        environment.update(extra or {})
        return environment

    def _start_once_and_wait(self, data_dir: Path, timeout: float) -> dict:
        """One more start on *data_dir*, run to its end: what a second double-click does."""
        script = shutil.which("open-garmin-insights")
        launcher = [script] if script else [sys.executable, "-m", "open_garmin_insights.app"]
        # `--no-browser`, or the suite would open a browser on the machine it runs on.
        finished = subprocess.run(
            [*launcher, "--no-browser"],
            env=self._environment(data_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
        return {
            "exit_code": finished.returncode,
            "output": finished.stdout.decode("utf-8", "replace"),
        }

    def start_the_application_again(self, timeout: float = 60) -> dict:
        """Start a second copy on the data folder the running one owns, and wait for it to end.

        Returns its exit code and output. The running copy is left alone.
        """
        if self._data_dir is None or self._port is None:
            raise RuntimeError("no application is running to start a second copy beside")
        return self._start_once_and_wait(self._data_dir, timeout)

    def start_the_application_while_another_program_holds_its_database(
        self, data_dir: str, timeout: float = 60
    ) -> dict:
        """Start the application on a database this test process has open, and no copy running.

        DuckDB's lock is taken by opening the file here, so the start meets the same refusal a
        second copy does but finds nobody to hand over to.
        """
        import duckdb

        folder = Path(data_dir)
        folder.mkdir(parents=True, exist_ok=True)
        holder = duckdb.connect(str(folder / "open-garmin-insights.duckdb"))
        try:
            return self._start_once_and_wait(folder, timeout)
        finally:
            holder.close()

    def hold_garmin_requests(self, data_dir: str) -> None:
        """Takes the directory, not the instance's: this library lives for one test only."""
        (Path(data_dir) / "garmin-hold").write_text("held", encoding="utf-8")

    def release_garmin_requests(self, data_dir: str) -> None:
        (Path(data_dir) / "garmin-hold").unlink(missing_ok=True)

    def _launch(
        self,
        data_dir: str,
        launcher: list[str],
        *,
        offline: bool = False,
        extra: dict[str, str] | None = None,
        drop: list[str] | None = None,
    ) -> int:
        self.stop_the_application_process()
        self._data_dir = Path(data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._port = _free_port()

        environment = self._environment(self._data_dir, extra)
        for name in drop or []:
            environment.pop(name, None)

        command = [*launcher, "--port", str(self._port), "--no-browser"]
        if offline:
            command.append("--offline")

        self._process = _start_with_console_drained(command, environment)
        self._wait_until_healthy()
        return self._port

    def seed_the_database_before_starting(self, data_dir: str) -> int:
        """Put one row in every table, before the application opens the file.

        DuckDB allows one read-write process, so a suite cannot reach into the database while the
        application holds it. Anything a test needs to see there has to be written first.
        """
        from sample_rows import seed_one_row_in_every_table

        from open_garmin_insights.db import initialise

        root = Path(data_dir)
        root.mkdir(parents=True, exist_ok=True)
        database = initialise(root / "open-garmin-insights.duckdb")
        try:
            seed_one_row_in_every_table(database)
            return int(database.query("select count(*) from activity")[0][0])
        finally:
            database.close()

    def a_backup_of_an_empty_database(self) -> str:
        """Write a backup of a database with nothing in it, somewhere outside the backup folder.

        This is what makes a restore *observable* through the interface: uploading it and putting
        it back must empty the tables the screen is listing. A backup of the same database the
        application is already running would change nothing, and a test that cannot tell whether
        the restore happened is not a test.
        """
        from open_garmin_insights.backup import write_backup
        from open_garmin_insights.config import Settings
        from open_garmin_insights.db import initialise

        root = temp_root("ogi-empty-backup-")
        database = initialise(root / "empty.duckdb")
        try:
            # staging_dir named, not defaulted: the default is the *application's* data
            # directory, which for a keyword running in the Robot process means this machine's
            # real one unless something has redirected it.
            written = write_backup(
                database,
                Settings(language="en"),
                root / "out",
                staging_dir=root / "staging",
            )
        finally:
            database.close()
        return str(written.path)

    def put_another_computers_backup_in_the_folder(self, data_dir: str) -> str:
        """Write a backup into the backup folder of an application that is not running yet.

        Dated two hours ahead and written into a database of its own, so none of it touches the
        installation under test: the marker that records what this computer has seen stays as it
        was, which is the whole point. The application then finds it when it starts.
        """
        import datetime as dt
        import shutil

        # `APP_NAME` is imported so the path below is worked out the way the application
        # works it out rather than spelled again here: `OGI_DOCUMENTS_DIR` is the base and
        # `documents_dir()` appends the application's own folder to it.
        from open_garmin_insights import APP_NAME
        from open_garmin_insights.backup import write_backup
        from open_garmin_insights.config import Settings
        from open_garmin_insights.db import initialise

        root = Path(data_dir)
        backups = root / "documents" / APP_NAME / "backups"
        backups.mkdir(parents=True, exist_ok=True)

        away = temp_root("ogi-other-computer-")
        database = initialise(away / "theirs.duckdb")
        try:
            written = write_backup(
                database,
                Settings(language="en"),  # type: ignore[arg-type]
                away,
                now=dt.datetime.now(dt.UTC) + dt.timedelta(hours=2),
                staging_dir=away / "staging",
            )
        finally:
            database.close()
        shutil.copy2(written.path, backups / written.path.name)
        return written.path.name

    def documents_directory_of_the_application(self) -> str:
        """Where the running application writes the user's own files.

        Asked rather than guessed: this library chooses the folder, and a suite that spelled the
        path out itself would look in the wrong place and call an empty list a passing test.
        """
        if self._data_dir is None:
            raise RuntimeError("the application has not been started")
        return str(self._data_dir / "documents" / "open-garmin-insights")

    def _wait_until_healthy(self) -> None:
        deadline = time.monotonic() + START_TIMEOUT_S
        last_error = ""
        while time.monotonic() < deadline:
            if self._process is not None and self._process.poll() is not None:
                output = _console_output(self._process)
                raise RuntimeError(
                    f"the application exited with code {self._process.returncode}:\n"
                    f"{output.decode(errors='replace')[-3000:]}"
                )
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{self._port}/api/health", timeout=2
                ) as response:
                    if response.status == 200:
                        return
            except (urllib.error.URLError, OSError) as exc:
                last_error = str(exc)
            time.sleep(POLL_INTERVAL_S)
        raise RuntimeError(
            f"the application did not answer within {START_TIMEOUT_S}s: {last_error}"
        )

    def get_base_url(self) -> str:
        """The loopback URL the running application is serving, for a browser to open."""
        if self._port is None:
            raise RuntimeError("the application is not running")
        return f"http://127.0.0.1:{self._port}"

    def get_from_the_running_process(self, path: str) -> dict:
        """GET *path* from the subprocess and return status and parsed body."""
        url = f"http://127.0.0.1:{self._port}{path}"
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                return {"status": response.status, "body": json.loads(response.read())}
        except urllib.error.HTTPError as exc:
            return {"status": exc.code, "body": {}}

    def put_to_the_running_process(self, path: str, **fields: object) -> dict:
        """PUT *fields* as JSON to *path* in the subprocess, and report status and body.

        A real process, not a ``TestClient``: the question this answers is what ends up in the
        settings file on disk after a request, and only a process started the way a user starts
        one carries the command-line flags that must not end up there with it.
        """
        url = f"http://127.0.0.1:{self._port}{path}"
        request = urllib.request.Request(
            url,
            data=json.dumps(fields).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="PUT",
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return {"status": response.status, "body": json.loads(response.read())}
        except urllib.error.HTTPError as exc:
            return {"status": exc.code, "body": {}}

    def the_address_this_build_binds(self) -> dict[str, object]:
        """The address the application listens on, and whether it is a loopback one.

        Read from the constant the whole application uses rather than probed over
        a socket: probing needs a non-loopback address of this machine, which a
        container may not have, and a test that cannot run on a CI runner is a
        test that proves nothing there. What this guards against is not an
        attacker but an edit -- somebody changing the bind address to reach the
        application from a phone -- and the constant is where that edit lands.
        """
        import ipaddress

        from open_garmin_insights.config import HOST

        address = ipaddress.ip_address(HOST)
        return {
            "host": HOST,
            "loopback": address.is_loopback,
            "unspecified": address.is_unspecified,
        }

    def settings_written_at_the_same_time(self, writers: int = 8, each: int = 60) -> dict:
        """Save the settings file from several threads at once and report what happened.

        FastAPI runs a synchronous endpoint in a thread pool, so two requests that save settings
        overlap for real: the browser's own language control and anything else that writes. This
        reproduces that without a server, which keeps the test fast and deterministic.

        Returns plain counts. Whether any failure is acceptable is the suite's judgement.
        """
        import threading

        from open_garmin_insights.config import (
            Settings,
            _read_settings_file,
            load_settings,
            save_settings,
        )

        folder = temp_root("ogi-settings-at-once-")
        target = folder / "settings.json"
        # Imperial, not the default. `load_settings` answers an unreadable file with the
        # defaults rather than an error, so counting exceptions from it would be a test that
        # cannot fail. A read that comes back *metric* is the real signal: either the file was
        # unreadable for a moment and the defaults were substituted silently, or a torn read
        # was parsed. Metric is the default on every locale, which `language` is not.
        written = Settings(units="imperial")
        save_settings(written, target)

        failures: list[str] = []
        read_failures: list[str] = []
        reads = 0
        done = threading.Event()
        # Readers as well as writers, because the two platforms fail differently. On Linux a
        # shared temporary name made the *second writer* fail. On Windows a rename is refused
        # while anything has the destination open, so a *reader* can make a writer fail -- and
        # `update_settings` loads the file before it saves it, so that pairing is the real one.
        barrier = threading.Barrier(writers + 1)

        def _why(path: Path) -> str:
            """Name the error behind a read that came back wrong.

            ``load_settings`` degrades to the defaults on purpose and so cannot say what went
            wrong, which left the first three failures of this test unexplained. This asks the
            reader underneath for one attempt and reports what it raises. It is a **probe taken
            a moment later**, not the failure itself -- the condition may already have passed --
            so it is reported as a hint and never asserted on.
            """
            try:
                _read_settings_file(path, attempts=1)
            except Exception as error:  # noqa: BLE001 - this is the diagnosis
                detail = getattr(error, "winerror", None)
                return f"{type(error).__name__}" + (f"/winerror {detail}" if detail else "")
            return "the file read cleanly a moment later"

        def write() -> None:
            settings = written
            barrier.wait()
            for _ in range(each):
                try:
                    save_settings(settings, target)
                except Exception as error:  # noqa: BLE001 - the point is to report, not to raise
                    failures.append(f"{type(error).__name__}: {error}")

        def read() -> None:
            nonlocal reads
            barrier.wait()
            while not done.is_set():
                reads += 1
                try:
                    seen = load_settings(target)
                    if seen.units != "imperial":
                        read_failures.append(
                            f"read units={seen.units!r}, not what is on disk ({_why(target)})"
                        )
                except Exception as error:  # noqa: BLE001 - reported, not raised
                    read_failures.append(f"{type(error).__name__}: {error}")
                # A pause between reads, deliberately. Requests arrive one at a time and a
                # handler reads the file once, so a reader that never lets go of it models
                # nothing this application can do -- and on Windows, where a rename waits for
                # every handle to close, such a reader would starve the writers and the test
                # would fail for a reason the product does not have.
                time.sleep(0.001)

        threads = [threading.Thread(target=write) for _ in range(writers)]
        reader = threading.Thread(target=read)
        reader.start()
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        done.set()
        reader.join(timeout=10)

        try:
            readable = load_settings(target).units == "imperial"
        except Exception:  # noqa: BLE001 - reported, not raised
            readable = False

        return {
            "attempted": writers * each,
            "reads": reads,
            "failures": len(failures),
            "reasons": sorted(set(failures))[:3],
            "read_failures": len(read_failures),
            "read_reasons": sorted(set(read_failures))[:3],
            "leftovers": sorted(p.name for p in folder.iterdir() if p.name != target.name),
            "readable": readable,
        }

    def what_the_two_readers_make_of_an_unreadable_settings_file(self) -> dict:
        """Put something at the settings path that is present and cannot be read, and ask both.

        The two readers differ on purpose and the difference is the whole point: a request that
        wants to know what language to render in must not fail, so it degrades to the defaults;
        a read that is about to be written back must not guess, so it raises. Without this the
        split is only asserted by a Windows-only race, and deleting one of the two readers would
        pass every suite.

        **A directory is what is put there**, because every supported platform refuses to read
        one and refuses it as an :class:`OSError` that is not :class:`FileNotFoundError` --
        ``IsADirectoryError`` on Linux, a permission error on Windows. It is a state a user can
        actually create, and unlike a permission bit it needs no POSIX-only call to set up.
        """
        from open_garmin_insights.config import _settings_for_update, load_settings

        folder = temp_root("ogi-settings-unreadable-")
        target = folder / "settings.json"
        target.mkdir()

        display: dict[str, object] = {}
        try:
            display = {"units": load_settings(target).units, "raised": None}
        except Exception as error:  # noqa: BLE001 - reported, not raised
            display = {"units": None, "raised": type(error).__name__}

        try:
            _settings_for_update(target, attempts=2)
            update: dict[str, object] = {"raised": None}
        except Exception as error:  # noqa: BLE001 - reported, not raised
            update = {"raised": type(error).__name__}

        return {"display": display, "update": update}

    def settings_changed_at_the_same_time(self, rounds: int = 40) -> dict:
        """Change two different settings from two threads at once, repeatedly, and report.

        The other keyword has every writer saving the *same* object, so it can only ever see a
        crash. This one asks the question that matters for a read-modify-write: when two
        requests change different fields at the same moment, does either change disappear?

        Returns what was asked for and what the file ended up holding. No assertion here.
        """
        import threading

        from open_garmin_insights.config import (
            Settings,
            change_settings,
            load_settings,
            save_settings,
        )

        folder = temp_root("ogi-settings-two-fields-")
        target = folder / "settings.json"

        lost = 0
        errors: list[str] = []
        for round_number in range(rounds):
            save_settings(Settings(language="en", units="metric"), target)
            start = threading.Barrier(2)

            def change(
                field: str, value: object, pause: float, gate: threading.Barrier = start
            ) -> None:
                # `gate` is bound here rather than closed over: the barrier is rebuilt each
                # round, and a closure would read whichever one existed when the thread ran.
                gate.wait()
                time.sleep(pause)
                try:
                    change_settings({field: value}, target)
                except Exception as error:  # noqa: BLE001 - reported, not raised
                    errors.append(f"{type(error).__name__}: {error}")

            # The pause is staggered across rounds so the two threads interleave differently
            # each time; one fixed offset would only ever probe one ordering.
            offset = (round_number % 8) * 0.001
            threads = [
                threading.Thread(target=change, args=("language", "pl", 0.0)),
                threading.Thread(target=change, args=("units", "imperial", offset)),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

            final = load_settings(target)
            if not (final.language == "pl" and final.units == "imperial"):
                lost += 1

        return {"rounds": rounds, "lost": lost, "errors": len(errors), "reasons": errors[:3]}

    def post_to_the_running_process(self, path: str) -> dict:
        """POST an empty body to *path* in the subprocess, and report status and body."""
        url = f"http://127.0.0.1:{self._port}{path}"
        request = urllib.request.Request(url, data=b"", method="POST")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return {"status": response.status, "body": json.loads(response.read())}
        except urllib.error.HTTPError as exc:
            return {"status": exc.code, "body": json.loads(exc.read() or b"{}")}

    def how_the_application_process_ended(self, timeout: float = 20) -> dict:
        """Wait for the process to end by itself, and report how. Never stops it.

        For the Quit action: the question is whether the process stops on its own and with
        which exit code, so terminating it here would answer a different question. A process
        still running after *timeout* is killed so the suite can go on, and reported as such.
        """
        if self._process is None:
            raise RuntimeError("the application is not running")
        process, self._process = self._process, None
        still_running = False
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            still_running = True
            process.kill()
            process.wait(timeout=10)
        output = _console_output(process)
        if process.stdout is not None:
            process.stdout.close()
        return {
            "exit_code": process.returncode,
            "still_running": still_running,
            "output": output.decode("utf-8", "replace"),
            "log": self._log_text(),
        }

    def stop_the_application_process(self) -> None:
        if self._process is None:
            return
        process, self._process = self._process, None
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:  # pragma: no cover - only if shutdown hangs
            process.kill()
            process.wait(timeout=10)
        _console_output(process)
        if process.stdout is not None:
            process.stdout.close()

    def starting_with_the_data_folder_inside_a_synchronised_one(self, root: str) -> dict:
        """Launch the real command with its data folder inside a folder a sync client mirrors.

        The OneDrive environment variable is used as the signal rather than a folder name,
        because it needs no home directory of its own and behaves the same on both operating
        systems. Whether the detection itself is right is the cloud suite's business; this is
        only about what ``main()`` does once it says yes.

        Reports what the process did rather than asserting, so a build that starts anyway is a
        legible failure instead of a test that hangs.
        """
        self.stop_the_application_process()
        synced_root = Path(root)
        self._data_dir = synced_root / "ogi-data"
        self._data_dir.mkdir(parents=True, exist_ok=True)

        environment = _isolate_the_keyring(dict(os.environ))
        environment["OGI_DATA_DIR"] = str(self._data_dir)
        environment["OGI_DOCUMENTS_DIR"] = str(synced_root / "documents")
        environment["OneDrive"] = str(synced_root)

        script = shutil.which("open-garmin-insights")
        launcher = [script] if script else [sys.executable, "-m", "open_garmin_insights.app"]
        command = [*launcher, "--port", str(_free_port()), "--no-browser"]

        self._process = subprocess.Popen(
            command,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        process, self._process = self._process, None
        still_running = False
        try:
            output = process.communicate(timeout=60)[0].decode("utf-8", "replace")
            exit_code = process.returncode
        except subprocess.TimeoutExpired:
            still_running = True
            process.kill()
            output = (process.communicate()[0] or b"").decode("utf-8", "replace")
            exit_code = -1
        return {
            "exit_code": exit_code,
            "output": output,
            "log": self._log_text(),
            "still_running": still_running,
            "database_written": (self._data_dir / "open-garmin-insights.duckdb").exists(),
        }

    def start_the_application_with_a_synchronised_documents_folder(self, root: str) -> int:
        """Launch with the *backup* folder mirrored but the data folder not. Returns the port.

        Both at once would simply refuse to start, which is a different test. This is the
        configuration a Windows user actually has: Documents redirected into OneDrive, the
        application's own data directory left where `platformdirs` puts it.
        """
        self.stop_the_application_process()
        synced_root = Path(root)
        # Beside the mirrored folder, not inside it, which is the whole point of the test -- and
        # the reason it has to be emptied here. The caller removes the folder it passes in; this
        # one is outside it, so nothing else clears it, and it would otherwise arrive carrying
        # the previous run's database, log and `backup-seen.json`. That marker decides whether a
        # backup is offered at all, so a stale one silences an offer a later test is checking.
        self._data_dir = synced_root.parent / "ogi-data-outside"
        shutil.rmtree(self._data_dir, ignore_errors=True)
        self._data_dir.mkdir(parents=True, exist_ok=True)
        documents = synced_root / "documents"
        documents.mkdir(parents=True, exist_ok=True)
        self._port = _free_port()

        environment = _isolate_the_keyring(dict(os.environ))
        environment["OGI_DATA_DIR"] = str(self._data_dir)
        environment["OGI_DOCUMENTS_DIR"] = str(documents)
        environment["OneDrive"] = str(synced_root)

        script = shutil.which("open-garmin-insights")
        launcher = [script] if script else [sys.executable, "-m", "open_garmin_insights.app"]
        self._process = _start_with_console_drained(
            [*launcher, "--port", str(self._port), "--no-browser"], environment
        )
        self._wait_until_healthy()
        return self._port

    def start_the_application_without_a_usable_keyring(self, data_dir: str) -> int:
        """Launch the application on a computer that has no keyring at all. Returns the port.

        Not a mock: ``keyring.backends.fail.Keyring`` is a real backend that ships with
        ``keyring`` and raises on every operation, which is what the library itself resolves to
        when it can find nothing usable. Measured against this application: the endpoint answers
        ``state: unavailable`` and refuses a ``PUT`` with ``keyring_unavailable``.

        Worth a launcher of its own because it is a state real users are in - a server install, a
        Linux desktop with no Secret Service running - and it is the state this suite's own CI
        runner would have been in before `_isolate_the_keyring` gave it a keyring. The screen has
        to say that scheduled backups cannot run here rather than offer a button that fails.
        """
        self.stop_the_application_process()
        self._data_dir = Path(data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._port = _free_port()

        environment = _isolate_the_keyring(dict(os.environ))
        environment["OGI_DATA_DIR"] = str(self._data_dir)
        environment["OGI_DOCUMENTS_DIR"] = str(self._data_dir / "documents")
        # Deliberately *after* the isolation, overriding it: the point here is a keyring that
        # cannot be used, and the isolation is what keeps the real one out of reach either way.
        environment["PYTHON_KEYRING_BACKEND"] = "keyring.backends.fail.Keyring"

        script = shutil.which("open-garmin-insights")
        launcher = [script] if script else [sys.executable, "-m", "open_garmin_insights.app"]
        self._process = _start_with_console_drained(
            [*launcher, "--port", str(self._port), "--no-browser"], environment
        )
        self._wait_until_healthy()
        return self._port

    def _log_text(self) -> str:
        """The log file the application writes, which on Windows is the only place to look."""
        if self._data_dir is None:
            return ""
        target = self._data_dir / "open-garmin-insights.log"
        if not target.is_file():
            return ""
        return target.read_text(encoding="utf-8", errors="replace")

    def list_files_in_the_data_directory(self) -> list[str]:
        """What the application actually created on disk."""
        if self._data_dir is None:
            return []
        return sorted(p.name for p in self._data_dir.iterdir())

    def read_stored_settings(self) -> dict:
        """The persisted settings file, or an empty dict when none was written."""
        if self._data_dir is None:
            return {}
        target = self._data_dir / "settings.json"
        if not target.is_file():
            return {}
        return json.loads(target.read_text(encoding="utf-8"))

    def secrets_the_test_keyring_holds(self) -> list[str]:
        """The accounts stored in the keyring this suite owns, as ``service/account`` strings.

        Never the secrets themselves: a test that printed them would put a password into
        `log.html`, and the suites are uploaded as a CI artifact. What a test needs to know is
        whether something is stored, and under what name.

        An empty list means nothing is stored, which is also what a run that never touched the
        keyring returns - the file is only created on the first write.
        """
        target = run_root() / "keyring.json"
        if not target.is_file():
            return []
        try:
            stored = json.loads(target.read_text(encoding="utf-8"))
        except ValueError:
            return []
        return sorted(stored) if isinstance(stored, dict) else []

    def pages_in_the_pdf(self, path: str) -> int:
        """How many sheets a PDF the browser wrote would come out of a printer as.

        Counted from the page objects rather than parsed, because the alternative is a PDF
        library as a dependency for one integer. ``/Type /Pages`` is the tree node and is
        excluded by the lookahead; ``/Type /Page`` is a sheet. Checked against the same files
        read by eye, which counted three, two and one.
        """
        raw = Path(path).read_bytes()
        return len(re.findall(rb"/Type\s*/Page(?!s)", raw))

    def forget_every_test_secret(self) -> None:
        """Empty the suite's keyring, so one test cannot inherit another's password."""
        target = run_root() / "keyring.json"
        if target.is_file():
            target.unlink()
