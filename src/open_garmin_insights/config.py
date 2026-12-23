"""Application paths and persisted, non-secret settings.

Paths come from :mod:`platformdirs` so the application behaves on Windows and Linux
without hardcoded or POSIX-only locations. Secrets are never stored here: the Garmin password is
discarded after login, tokens live in the data directory and API keys go to the OS keyring.

Describes: this module only. See ``docs/dev/architecture.md``.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Literal

import platformdirs

from . import APP_NAME

Language = Literal["en", "pl"]
#: Unit system used for display only. Every figure in the database stays SI: metres, seconds,
#: kilograms, degrees Celsius. Converting on the way out keeps one set of numbers to reason about,
#: and keeps a stored value from depending on a setting that can change.
UnitSystem = Literal["metric", "imperial"]
LlmBackend = Literal["claude", "openai_compatible", "none"]
BackupSchedule = Literal["off", "daily", "weekly"]

#: Languages the UI ships with.
LANGUAGES: tuple[Language, ...] = ("en", "pl")
#: Unit systems the UI offers. Metric is the default everywhere, including on a US locale: this is
#: a training application for one person, and the stored data is metric.
UNIT_SYSTEMS: tuple[UnitSystem, ...] = ("metric", "imperial")

#: Default port; ``app.py`` picks the next free one when it is busy.
DEFAULT_PORT = 8777

#: Loopback only. Binding anywhere else is a hard constraint violation.
HOST = "127.0.0.1"

SETTINGS_FILENAME = "settings.json"


def data_dir() -> Path:
    """Directory for the database, tokens, logs and cache.

    Uses the local (non-roaming) variant on Windows so a multi-gigabyte database is never
    synchronised into a roaming profile.
    """
    override = os.environ.get("OGI_DATA_DIR")
    if override:
        return Path(override)
    return Path(platformdirs.user_data_dir(APP_NAME, appauthor=False, roaming=False))


def documents_dir() -> Path:
    """User-visible folder: ``<documents>/open-garmin-insights``.

    ``<documents>`` is resolved by platformdirs because the folder is localised and can be
    redirected; never hardcode ``~/Documents``.
    """
    override = os.environ.get("OGI_DOCUMENTS_DIR")
    base = Path(override) if override else Path(platformdirs.user_documents_dir())
    return base / APP_NAME


def downloads_dir() -> Path:
    """The user's Downloads folder, where a downloaded Open Food Facts dump most likely is.

    Only ever listed, to offer a file instead of making the user type its path; nothing is
    written there. Resolved by platformdirs for the same reason as Documents: it is localised
    and can be redirected. ``OGI_DOWNLOADS_DIR`` overrides it so a test never reads the
    developer's own folder.
    """
    override = os.environ.get("OGI_DOWNLOADS_DIR")
    return Path(override) if override else Path(platformdirs.user_downloads_dir())


def default_backup_dir() -> Path:
    return documents_dir() / "backups"


def exports_dir() -> Path:
    return documents_dir() / "exports"


def database_path() -> Path:
    return data_dir() / "open-garmin-insights.duckdb"


def log_path() -> Path:
    return data_dir() / "open-garmin-insights.log"


def settings_path() -> Path:
    return data_dir() / SETTINGS_FILENAME


def default_language() -> Language:
    """Pick the UI language from the OS locale, falling back to English."""
    for env in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        value = os.environ.get(env)
        if value and value.lower().startswith("pl"):
            return "pl"
    if not any(os.environ.get(e) for e in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE")):
        try:  # Windows and macOS do not use the POSIX locale variables.
            import locale

            code = locale.getlocale()[0] or ""
        except (ImportError, ValueError):  # pragma: no cover - platform dependent
            code = ""
        if code.lower().startswith(("pl", "polish")):
            return "pl"
    return "en"


@dataclass(frozen=True, slots=True)
class Settings:
    """Non-secret settings, persisted as JSON in the data directory."""

    language: Language = "en"
    units: UnitSystem = "metric"
    offline: bool = False
    port: int = DEFAULT_PORT
    timezone: str = "UTC"
    open_browser: bool = True

    sync_interval_hours: int = 6
    backfill_days: int = 90

    llm_backend: LlmBackend = "none"
    #: The model on the local, OpenAI-compatible endpoint at ``llm_base_url``.
    llm_model: str = ""
    llm_base_url: str = ""
    #: The Claude model, kept apart from the local one so that choosing either never erases the
    #: other: switching the backend back and forth is a choice between two remembered setups.
    claude_model: str = ""
    llm_extra_instructions: str = ""

    #: The folder last imported from with "Import from watch". A convenience only: nothing is
    #: read from it unless the user asks again, and a stale value costs a correction, not data.
    watch_folder: str = ""

    #: The Open Food Facts dump last imported, offered again so a newer download saved under
    #: the same name is one press away. A convenience only, like ``watch_folder``.
    catalogue_file: str = ""

    #: The privacy radius, in metres, around the first and the last position of every route:
    #: nothing within it is drawn or exported. 0 turns it off, which the Settings screen does
    #: only after a confirmation that names what is then shown. A value the file cannot hold
    #: as a radius is read as the default, never as off (see ``analytics.route``).
    privacy_radius_m: int = 300

    backup_schedule: BackupSchedule = "off"
    backup_dir: str = ""
    backup_keep: int = 10
    backup_encrypt_local: bool = False

    #: Fields that must never be written to the settings file even if they appear in a payload.
    _secret_fields: tuple[str, ...] = field(
        default=("password", "api_key", "token", "secret"), repr=False, compare=False
    )

    @property
    def resolved_backup_dir(self) -> Path:
        return Path(self.backup_dir) if self.backup_dir else default_backup_dir()

    def to_json_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("_secret_fields", None)
        return data

    def with_values(self, **changes: Any) -> Settings:
        known = {f for f in asdict(self) if not f.startswith("_")}
        unknown = set(changes) - known
        if unknown:
            raise ValueError(f"unknown settings: {sorted(unknown)}")
        return replace(self, **changes)


def _settings_from_json(text: str) -> Settings:
    """Parse settings text, falling back to defaults for anything missing or invalid.

    A file the user has edited into nonsense should not stop the application starting, so a
    value that will not parse is replaced by the default rather than raised. That tolerance is
    about *content*; it deliberately says nothing about a file that could not be read at all,
    which is a different question and is answered in :func:`_settings_for_update`.
    """
    defaults = Settings(language=default_language())
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        return defaults
    if not isinstance(raw, dict):
        return defaults
    known = set(defaults.to_json_dict())
    clean = {k: v for k, v in raw.items() if k in known}
    try:
        return replace(defaults, **clean)
    except (TypeError, ValueError):
        return defaults


def _read_settings_file(target: Path, attempts: int) -> Settings:
    """Read the file, retrying a file that is there and momentarily will not open.

    A settings write is a rename over this path, and on Windows a reader that opens the file
    during that rename gets a sharing violation rather than either the old contents or the new.
    It is transient by construction -- the rename takes microseconds -- so it is waited out
    rather than answered. Raises the last :class:`OSError` if the file never opens; what to do
    about that differs per caller, which is why it is not decided here.

    **The file is opened rather than asked about.** An earlier version called
    ``target.exists()`` first and returned the defaults when it said no, which left two holes:
    ``Path.exists()`` re-raises :class:`PermissionError` rather than ignoring it, so the very
    failure this function exists to wait out could escape ahead of the retry loop; and a write
    landing between the two calls made the answer depend on which syscall won. Absence is now
    the :class:`FileNotFoundError` the read itself raises.
    """
    for attempt in range(attempts):
        try:
            return _settings_from_json(target.read_text(encoding="utf-8"))
        except FileNotFoundError:
            # Not there at all: first start, or a file nobody has written yet. The defaults are
            # the answer, and waiting for a file that is absent would only waste two seconds.
            return Settings(language=default_language())
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.01)
    raise AssertionError("unreachable: the loop above either returns or raises")


def load_settings(path: Path | None = None) -> Settings:
    """Read settings from disk, falling back to defaults for anything missing or invalid.

    The fallback is for a file that is absent or is not settings at all. A file that is merely
    busy is retried first: answering that with the defaults would hand the caller English,
    metric and online mode because a rename happened at that instant, which CI caught on
    Windows -- 28 reads came back as defaults while 480 writes replaced the file. The test
    now counts its reads, and on Linux it makes about 35 of them in that window, so 28 was
    not a rare collision: while a write is in flight this was close to every read.
    """
    target = path or settings_path()
    try:
        return _read_settings_file(target, attempts=20)
    except OSError:
        return Settings(language=default_language())


def _settings_for_update(target: Path, attempts: int = 20) -> Settings:
    """Read the file for a read-modify-write, refusing to guess if it exists and will not open.

    :func:`load_settings` ends a hopeless read with the defaults, which is a degraded answer to
    a question like "what language is this". It is the wrong answer here: the result is about to
    be written back, so defaults-plus-one-change would overwrite every setting the user has with
    a guess, silently. This one lets the error out instead.
    """
    return _read_settings_file(target, attempts=attempts)


def change_settings(changes: Mapping[str, Any], path: Path | None = None) -> Settings:
    """Apply *changes* to the file on disk, reading, merging and writing under one lock.

    Locking only the write was not enough, and the gap was worse than the crash it was meant to
    fix. Two requests changing different settings both read the old file, each merged its own
    change into it, and the second write replaced the first: asking for Polish and for imperial
    units at the same moment left the file saying English and imperial, with nothing reported.
    Measured exactly that way before this existed.

    The lock is the same per-file one the writer takes, so a reader-modifier-writer is one
    operation as far as any other is concerned. Returns what was written.
    """
    target = path or settings_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target = target.resolve()
    with _write_lock(target):
        updated = _settings_for_update(target).with_values(**changes)
        _write_json_once(target, updated.to_json_dict(), 2)
    return updated


#: One lock per file this helper writes. Windows will not replace a file another thread is busy
#: replacing, so two writers racing on the same target is not merely wasteful there, it fails.
#: Keyed by resolved path, because the whole point is that two callers naming the same file by
#: different routes still take the same lock.
_WRITE_LOCKS: dict[Path, threading.Lock] = {}
_WRITE_LOCKS_GUARD = threading.Lock()


def _write_lock(target: Path) -> threading.Lock:
    with _WRITE_LOCKS_GUARD:
        return _WRITE_LOCKS.setdefault(target, threading.Lock())


def _replace_with_retry(staged: Path, target: Path, attempts: int = 20) -> None:
    """``staged.replace(target)``, retried briefly on Windows' "access is denied".

    The lock above removes writer-against-writer contention, which is the common case and the
    one that was measured. This covers the other one: on Windows a rename over a file that
    **anything** currently has open is refused, so a reader holding the settings file for the
    microsecond it takes to parse can make a write fail. A reader never holds it for long, so a
    short retry turns a refusal into a wait. On Linux this loop never runs a second pass --
    ``rename`` there does not care who has the file open.
    """
    for attempt in range(attempts):
        try:
            staged.replace(target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.01)


def write_json_atomically(target: Path, payload: object, *, indent: int | None = None) -> None:
    """Write JSON so that a reader sees either the old file or the new one, never a half one.

    The temporary file gets a **unique** name rather than ``<target>.tmp``. A fixed one is not
    safe once two writes can overlap, and in this application they can: FastAPI runs synchronous
    endpoints in a thread pool, so the browser's own language change and anything else that saves
    settings are genuinely concurrent. Both would write the same temporary path and both would
    rename it, and whichever renamed second found it already gone.

    That is not theoretical. Eight threads writing the same settings file 60 times each raised
    ``FileNotFoundError: settings.json.tmp -> settings.json`` on 194 of 480 writes, and CI caught
    it as a 500 from ``PUT /api/settings`` when a test switched the language in the browser and
    the next test's setup put it back.

    With a name unique to each write the rename stays atomic and concurrent writers merely
    overwrite each other, which is the right answer for a single-user application: the last write
    wins and every reader sees a whole file.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    target = target.resolve()
    with _write_lock(target):
        _write_json_once(target, payload, indent)


def _write_json_once(target: Path, payload: object, indent: int | None) -> None:
    handle, temporary = tempfile.mkstemp(dir=target.parent, prefix=f"{target.name}.", suffix=".tmp")
    staged = Path(temporary)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as writer:
            json.dump(payload, writer, indent=indent, sort_keys=True)
        _replace_with_retry(staged, target)
    except BaseException:
        # Leaving a stray temporary file behind would be a slow leak in the data directory, and
        # one named after the settings file is the kind of thing a user would try to open.
        staged.unlink(missing_ok=True)
        raise


def save_settings(settings: Settings, path: Path | None = None) -> None:
    """Write settings atomically so a crash cannot leave a truncated file behind."""
    write_json_atomically(path or settings_path(), settings.to_json_dict(), indent=2)


def unique_path(directory: Path, base: str, suffix: str, *, avoid: Sequence[Path] = ()) -> Path:
    """A path in *directory* named ``<base><suffix>`` that is not taken yet.

    Every file this application writes for the user is timestamped to the minute, so two of them
    made in one minute would collide and the second would silently replace the first. A counter is
    appended until the name is free instead: nothing written here ever overwrites a file already
    on disk. *suffix* carries its own dot, as :attr:`pathlib.Path.suffix` does.

    *avoid* names other directories in which the name must also be free, without the file being
    written there. Backups live in up to two folders that are read as one list, and a name is how
    a request asks for one of them: two files sharing a name across those folders would put two
    identical rows on screen, and the request could then only ever reach one of them. For a
    restore, which replaces every row in the database, "the other one" is not an acceptable
    answer, so the collision is made impossible rather than resolved.
    """
    searched = [directory, *avoid]
    candidate = directory / f"{base}{suffix}"
    counter = 2
    while any((folder / candidate.name).exists() for folder in searched):
        candidate = directory / f"{base}-{counter}{suffix}"
        counter += 1
    return candidate


def staging_root(override: Path | None = None) -> Path:
    """A directory to assemble a large file in, made if it is not there.

    Under the application's own data directory rather than the system temporary directory,
    because ``/tmp`` is a RAM-backed filesystem on most Linux systems: staging a multi-gigabyte
    archive there would write it into memory before writing it to disk.
    """
    root = override or (data_dir() / "tmp")
    root.mkdir(parents=True, exist_ok=True)
    return root


def ensure_directories() -> None:
    """Create the directories the application writes to."""
    for directory in (data_dir(), documents_dir(), default_backup_dir(), exports_dir()):
        directory.mkdir(parents=True, exist_ok=True)
