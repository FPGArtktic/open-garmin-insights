"""Signing in to Garmin Connect, and the one place the unofficial client is built.

``garminconnect`` makes its own requests, through ``curl_cffi`` and ``requests``, so none of them
passes through ``http.py`` and offline mode cannot be enforced on them by the hook that enforces
it everywhere else. This module is the answer: it holds the application's only import of the
library, inside :func:`build`, which refuses in offline mode **before** the import runs, and it
wraps the client in :class:`GarminSession`, which exposes the five reads sync needs, checks
offline mode again before each one, and has nothing that writes. See
docs/adr/0020-garmin-connect-sync.md.

Three facts about the installed library (0.3.22, read from its source) shape the login:

- ``Garmin.login`` clears its copy of the password only on its success path. When the account
  needs a second factor it returns ``("needs_mfa", state)`` first, with the password still on the
  instance, so the instance is dropped here on every path.
- That ``state`` holds session cookies; the library says to keep it "as securely as a password".
  It is kept in memory, one at a time, for ten minutes, and nowhere else.
- ``login(tokenstore=None)`` falls back to the ``GARMINTOKENS`` environment variable, so an
  explicit path is always passed.

Describes: this module. See ``docs/dev/api.md`` and ``docs/dev/security.md``.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import logging
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import config

logger = logging.getLogger(__name__)

#: Error codes this module can raise. Each has a sentence in both languages in the interface.
OFFLINE = "garmin_offline"
NOT_CONNECTED = "garmin_not_connected"
AUTH_REJECTED = "garmin_auth_rejected"
MFA_REJECTED = "garmin_mfa_rejected"
MFA_EXPIRED = "garmin_mfa_expired"
RATE_LIMITED = "garmin_rate_limited"
UNREACHABLE = "garmin_unreachable"
NOT_FOUND = "garmin_not_found"

GARMIN_CODES = frozenset(
    {
        OFFLINE,
        NOT_CONNECTED,
        AUTH_REJECTED,
        MFA_REJECTED,
        MFA_EXPIRED,
        RATE_LIMITED,
        UNREACHABLE,
        NOT_FOUND,
    }
)

#: How long a sign-in may wait for its second factor.
MFA_LIFETIME = dt.timedelta(minutes=10)

#: What builds a client: ``garminconnect.Garmin`` in the application, a fake in the test suite.
Factory = Callable[..., Any]
#: Whether offline mode is on *now*; asked again before every request.
OfflineCheck = Callable[[], bool]


class GarminError(Exception):
    """Something about Garmin went wrong, as one of :data:`GARMIN_CODES`.

    Carries a code and never the library's own words: those can quote a URL with the account's
    display name in it, and the interface shows a sentence for the code instead.
    """

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def token_path() -> Path:
    """The one file holding the account's tokens. Never in a backup, an export or the database."""
    return config.data_dir() / "garmin" / "garmin_tokens.json"


def _pending_path() -> Path:
    """Where a new login is written before it replaces the old one."""
    return token_path().with_name("garmin_tokens.pending.json")


def is_connected() -> bool:
    try:
        return token_path().is_file()
    except OSError:
        return False


def _library_class() -> Any:
    from garminconnect import Garmin  # the application's only import of the library

    return Garmin


def build(offline: OfflineCheck, factory: Factory | None = None, **arguments: Any) -> Any:
    """A client, or :data:`OFFLINE` -- decided before the library is even imported."""
    if offline():
        raise GarminError(OFFLINE)
    make = factory if factory is not None else _library_class()
    return make(**arguments)


def classify(error: BaseException) -> str:
    """The code for an exception the library raised. Only reached once a client was built."""
    if isinstance(error, GarminError):
        return error.code
    from garminconnect import exceptions as library

    if isinstance(error, library.GarminConnectTooManyRequestsError):
        return RATE_LIMITED
    if isinstance(error, library.GarminConnectAuthenticationError):
        return AUTH_REJECTED
    if isinstance(error, library.GarminConnectNotFoundError):
        return NOT_FOUND
    return UNREACHABLE


def _remove(path: Path) -> None:
    with contextlib.suppress(FileNotFoundError):
        path.unlink()


def _store_tokens(garmin: Any) -> None:
    """Write the new tokens beside the old ones, then replace them in one rename.

    The library writes ``0600`` inside a ``0700`` folder itself; this does it again rather than
    rest the privacy of the account on a library's choice. Windows has no such bits to set, and
    there the file sits in the per-user application data folder, which is the protection.
    """
    pending = _pending_path()
    pending.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        pending.parent.chmod(0o700)
    garmin.client.dump(str(pending))
    with contextlib.suppress(OSError):
        pending.chmod(0o600)
    pending.replace(token_path())


def forget_tokens() -> None:
    """Log out here. Like the library's own logout, this does not revoke the token at Garmin."""
    _remove(token_path())
    _remove(_pending_path())


@dataclass(frozen=True, slots=True)
class _Pending:
    state: Any
    expires_at: dt.datetime


class Logins:
    """At most one sign-in waiting for its second factor, held in memory and nowhere else."""

    def __init__(
        self,
        *,
        lifetime: dt.timedelta = MFA_LIFETIME,
        clock: Callable[[], dt.datetime] | None = None,
    ) -> None:
        self._lifetime = lifetime
        self._clock = clock or (lambda: dt.datetime.now(dt.UTC))
        self._lock = threading.Lock()
        self._pending: dict[str, _Pending] = {}

    def begin(
        self, email: str, password: str, *, offline: OfflineCheck, factory: Factory | None = None
    ) -> str | None:
        """Sign in. ``None`` when that was all; otherwise the id the second factor is sent with."""
        garmin = build(offline, factory, email=email, password=password, return_on_mfa=True)
        pending = _pending_path()
        _remove(pending)
        try:
            # The pending file does not exist, so the library cannot load tokens from it and uses
            # the credentials. Naming it keeps `GARMINTOKENS` out of the decision.
            status, state = garmin.login(tokenstore=str(pending))
            if status != "needs_mfa":
                _store_tokens(garmin)
                return None
        except GarminError:
            raise
        except Exception as error:  # noqa: BLE001 - classified into a code
            code = classify(error)
            logger.info("Garmin sign-in failed: %s (%s)", code, type(error).__name__)
            raise GarminError(code) from None
        finally:
            # On the second-factor path the library still holds the password; nothing may.
            with contextlib.suppress(Exception):
                garmin.password = None
            # Already renamed on success; on failure, nothing half-written is left behind.
            _remove(pending)
            del garmin
        login_id = secrets.token_urlsafe(16)
        with self._lock:
            self._pending = {login_id: _Pending(state, self._clock() + self._lifetime)}
        return login_id

    def finish(
        self, login_id: str, code: str, *, offline: OfflineCheck, factory: Factory | None = None
    ) -> None:
        """Complete a sign-in with its second-factor code. A wrong code ends it."""
        with self._lock:
            pending = self._pending.pop(login_id, None)
        if pending is None or pending.expires_at <= self._clock():
            raise GarminError(MFA_EXPIRED)
        garmin = build(offline, factory, return_on_mfa=True)
        try:
            garmin.resume_login(pending.state, code)
            _store_tokens(garmin)
        except GarminError:
            raise
        except Exception as error:  # noqa: BLE001 - classified into a code
            reason = classify(error)
            logger.info("Garmin second factor failed: %s (%s)", reason, type(error).__name__)
            raise GarminError(MFA_REJECTED if reason == AUTH_REJECTED else reason) from None
        finally:
            _remove(_pending_path())

    def waiting(self) -> bool:
        with self._lock:
            return any(p.expires_at > self._clock() for p in self._pending.values())

    def cancel(self) -> None:
        with self._lock:
            self._pending = {}


class GarminSession:
    """The reads sync needs, and nothing that could change the user's Garmin account."""

    def __init__(self, garmin: Any, offline: OfflineCheck) -> None:
        self._garmin = garmin
        self._offline = offline

    def _call(self, method: str, *arguments: Any, **keywords: Any) -> Any:
        if self._offline():
            raise GarminError(OFFLINE)
        try:
            return getattr(self._garmin, method)(*arguments, **keywords)
        except GarminError:
            raise
        except Exception as error:  # noqa: BLE001 - classified into a code
            code = classify(error)
            logger.info("Garmin %s failed: %s (%s)", method, code, type(error).__name__)
            raise GarminError(code) from None

    def activities_between(self, first: dt.date, last: dt.date) -> list[dict[str, Any]]:
        answer = self._call(
            "get_activities_by_date", first.isoformat(), last.isoformat(), None, "asc"
        )
        return [item for item in answer or [] if isinstance(item, dict)]

    def original_file(self, activity_id: int) -> bytes:
        original = self._garmin.ActivityDownloadFormat.ORIGINAL
        answer = self._call("download_activity", str(activity_id), dl_fmt=original)
        return bytes(answer or b"")

    def daily_summary(self, day: dt.date) -> dict[str, Any] | None:
        return _as_dict(self._call("get_user_summary", day.isoformat()))

    def sleep(self, day: dt.date) -> dict[str, Any] | None:
        return _as_dict(self._call("get_sleep_data", day.isoformat()))

    def hrv(self, day: dt.date) -> dict[str, Any] | None:
        return _as_dict(self._call("get_hrv_data", day.isoformat()))

    def activity_weather(self, activity_id: int) -> dict[str, Any] | None:
        """The weather Garmin attaches to one activity. The sync does not read it.

        What the answer holds is described nowhere in the library, so nothing maps it yet;
        ``scripts/probe_garmin.py`` asks for it once to show its names (ADR 0025, temperature).
        """
        return _as_dict(self._call("get_activity_weather", str(activity_id)))


def _as_dict(answer: Any) -> dict[str, Any] | None:
    return answer if isinstance(answer, dict) else None


def open_session(offline: OfflineCheck, factory: Factory | None = None) -> GarminSession:
    """A session from the stored tokens, which the library refreshes and writes back itself."""
    if not is_connected():
        raise GarminError(NOT_CONNECTED)
    garmin = build(offline, factory)
    try:
        garmin.login(tokenstore=str(token_path()))
    except Exception as error:  # noqa: BLE001 - classified into a code
        code = classify(error)
        logger.info("Garmin session could not start: %s (%s)", code, type(error).__name__)
        raise GarminError(code) from None
    return GarminSession(garmin, offline)
