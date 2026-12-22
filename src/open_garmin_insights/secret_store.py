"""The one place a secret is stored, and the only one: the operating system's keyring.

A scheduled encrypted backup needs its password while nobody is at the keyboard, which is the
only reason any password is kept at all. ``docs/adr/0014-the-backup-schedule-and-the-password.md``
settles where it goes and what happens when it cannot go there.

There is deliberately **no fallback store**. If the keyring is unavailable there is no file, no
environment variable and no obfuscated blob: each of those is a password in the clear with extra
steps, and the rule is that secrets never reach the database, the logs or the repository. The
feature degrades to manual backup, visibly, and says why.

``keyring`` is imported lazily. It pulls in a D-Bus stack on Linux, and start-up has a two-second
budget that a user who never schedules a backup should not pay.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import StrEnum

from . import APP_NAME

logger = logging.getLogger(__name__)

#: The keyring service name. One per application, with the account naming what the secret is for,
#: so a future Garmin token or API key is a new account rather than a new service.
SERVICE = APP_NAME

#: The account under which the backup password is stored. The name of a drawer, not a secret.
BACKUP_PASSWORD = "backup-password"  # noqa: S105 - an account name, not a password

#: The account under which the Claude API key is stored.
CLAUDE_API_KEY = "claude-api-key"


class KeyringState(StrEnum):
    """Why a keyring read or write could not happen, in terms a screen can act on.

    Three different answers, because "unlock your keyring", "this system has no keyring" and "the
    password is simply not stored" lead the user to three different places. Collapsing them into
    one error is what makes a scheduled backup look broken when it is merely not set up.
    """

    #: The keyring answered.
    READY = "ready"
    #: There is a keyring and it is locked. The user can unlock it.
    LOCKED = "locked"
    #: This system has no usable keyring at all. Nothing the application can do about it.
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class Stored:
    """What the keyring had, and whether it could be asked at all.

    ``secret`` is ``None`` both when nothing is stored and when the keyring could not be read, so
    ``state`` is what tells those apart. A caller that treats a failed read as "not stored" would
    silently disable a scheduled backup the user had set up.
    """

    secret: str | None
    state: KeyringState


def _keyring() -> object:
    from keyring import get_keyring

    return get_keyring()


def keyring_state() -> KeyringState:
    """Whether this system has a keyring that can be used, without storing or reading anything.

    Asked by the Settings screen before offering to remember a password, so the offer is not made
    on a machine where it cannot be kept.
    """
    from keyring.backends.fail import Keyring as Failing
    from keyring.errors import KeyringError

    try:
        backend = _keyring()
    except (ImportError, KeyringError) as error:  # pragma: no cover - loading rarely raises
        # Narrow on purpose: a backend that cannot be imported, and one that objects to being
        # loaded. Anything else is a bug and should not be swallowed into "no keyring here".
        logger.info("the keyring could not be loaded: %s", error)
        return KeyringState.UNAVAILABLE
    if isinstance(backend, Failing):
        return KeyringState.UNAVAILABLE
    # A chainer with nothing viable behind it reports a priority of its own but cannot answer, and
    # the only honest way to find out is to ask. That is what `read` is for; this stays cheap.
    return KeyringState.READY


def read(account: str = BACKUP_PASSWORD) -> Stored:
    """Read a secret, reporting *why* nothing came back.

    Read at the moment it is needed rather than cached at start-up: a password held in process
    memory for the life of the application is a far longer window than the few seconds a backup
    needs it for.
    """
    from keyring import errors, get_password

    try:
        return Stored(secret=get_password(SERVICE, account), state=KeyringState.READY)
    except errors.KeyringLocked as error:
        logger.info("the keyring is locked, so %s could not be read: %s", account, error)
        return Stored(secret=None, state=KeyringState.LOCKED)
    except errors.NoKeyringError as error:
        logger.info("this system has no keyring, so %s could not be read: %s", account, error)
        return Stored(secret=None, state=KeyringState.UNAVAILABLE)
    except errors.KeyringError as error:
        # Anything else the backend raises. Reported as unavailable rather than re-raised: the
        # application has to keep running without it.
        logger.warning("the keyring refused to answer for %s: %s", account, error)
        return Stored(secret=None, state=KeyringState.UNAVAILABLE)


def remember(secret: str, account: str = BACKUP_PASSWORD) -> KeyringState:
    """Store a secret. Returns the state, never raising, so a caller can report it.

    The secret itself is never logged, and never returned by any endpoint: it goes in and the
    only thing that comes out is whether it is there.
    """
    from keyring import errors, set_password

    try:
        set_password(SERVICE, account, secret)
    except errors.KeyringLocked as error:
        logger.info("the keyring is locked, so %s was not stored: %s", account, error)
        return KeyringState.LOCKED
    except errors.NoKeyringError as error:
        logger.info("this system has no keyring, so %s was not stored: %s", account, error)
        return KeyringState.UNAVAILABLE
    except errors.KeyringError as error:
        logger.warning("the keyring refused to store %s: %s", account, error)
        return KeyringState.UNAVAILABLE
    return KeyringState.READY


def forget(account: str = BACKUP_PASSWORD) -> KeyringState:
    """Delete a secret. Deleting one that is not there is not an error.

    Called when the user withdraws consent and when the password changes, because consent is per
    password: a new password has not been consented to until the user says so again.
    """
    from keyring import delete_password, errors

    try:
        delete_password(SERVICE, account)
    except errors.PasswordDeleteError:
        # Nothing stored under that account. The end state is the one the caller asked for.
        return KeyringState.READY
    except errors.KeyringLocked:
        return KeyringState.LOCKED
    except errors.NoKeyringError:
        return KeyringState.UNAVAILABLE
    except errors.KeyringError as error:
        logger.warning("the keyring refused to delete %s: %s", account, error)
        return KeyringState.UNAVAILABLE
    return KeyringState.READY


def state_code(state: KeyringState) -> str | None:
    """The error code for a keyring that could not be used, or ``None`` when it could.

    One table for the two places that need it. The schedule reads `None` as "the keyring works
    and the user has simply not set a password", and reports `no_password`; the API reads it as
    "nothing went wrong". Collapsing the three states into one code anywhere would undo the
    reason this module exists, which is that "the store refused us" must never be shown to the
    user as "you have not set one".
    """
    return {
        KeyringState.LOCKED: "keyring_locked",
        KeyringState.UNAVAILABLE: "keyring_unavailable",
    }.get(state)


__all__ = [
    "BACKUP_PASSWORD",
    "CLAUDE_API_KEY",
    "SERVICE",
    "KeyringState",
    "Stored",
    "forget",
    "keyring_state",
    "read",
    "remember",
    "state_code",
]
