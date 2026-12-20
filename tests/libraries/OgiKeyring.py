"""Robot keyword library for the OS keyring, exercised against a keyring that is not the user's.

**The real credential store is never touched.** A suite that wrote to it would leave an entry
behind on a developer's machine, and would fail on a CI runner with no secret service for reasons
that have nothing to do with the code. So every keyword here installs a backend of its own first,
and the three states the application has to tell apart -- ready, locked and unavailable -- are
produced by backends that behave that way rather than by hoping the environment does.

No keyword returns a secret. Robot writes every return value into ``log.html`` and CI uploads
that file, so these return names, states and booleans; the value stays inside the process.
"""

from __future__ import annotations

import logging

from keyring import backend, errors, get_keyring, set_keyring

from open_garmin_insights import secret_store

#: The backend the platform chose, captured **before** any test replaces it and before the
#: classes below exist as far as this module is concerned.
#:
#: Restoring by rediscovery does not work and the attempt was measured: ``get_all_keyring()``
#: finds every subclass of ``KeyringBackend``, which includes the test backends in this file, and
#: the ``ChainerBackend`` it assembles then has a locked one inside it with a higher priority than
#: the platform's own. A "restore" built that way installed a keyring that reported itself locked
#: on a desktop whose real keyring was unlocked. Making their priority raise does not hide them
#: either, which was measured too. So the original object is kept and put back as it is.
_ORIGINAL = get_keyring()


class _InMemory(backend.KeyringBackend):
    """A keyring that works, in this process only, and forgets everything when it is replaced."""

    priority = 1  # type: ignore[assignment]

    def __init__(self) -> None:
        super().__init__()
        self._held: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self._held.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self._held[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        try:
            del self._held[(service, username)]
        except KeyError as error:
            raise errors.PasswordDeleteError(username) from error


class _Locked(backend.KeyringBackend):
    """A keyring that exists and is locked, which is a different answer from having none."""

    priority = 1  # type: ignore[assignment]

    def get_password(self, service: str, username: str) -> str | None:
        raise errors.KeyringLocked("the keyring is locked")

    def set_password(self, service: str, username: str, password: str) -> None:
        raise errors.KeyringLocked("the keyring is locked")

    def delete_password(self, service: str, username: str) -> None:
        raise errors.KeyringLocked("the keyring is locked")


class _Refusing(backend.KeyringBackend):
    """A backend that raises the library's generic error, as an unusual platform may."""

    priority = 1  # type: ignore[assignment]

    def get_password(self, service: str, username: str) -> str | None:
        raise errors.KeyringError("the backend refused")

    def set_password(self, service: str, username: str, password: str) -> None:
        raise errors.KeyringError("the backend refused")

    def delete_password(self, service: str, username: str) -> None:
        raise errors.KeyringError("the backend refused")


class OgiKeyring:
    """Keywords for the secret store, each against a keyring installed by the test itself."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._records: list[logging.LogRecord] = []
        self._handler: logging.Handler | None = None

    # -- which keyring the application will find --------------------------------------------

    def a_keyring_that_works(self) -> str:
        set_keyring(_InMemory())
        return "in-memory"

    def a_keyring_that_is_locked(self) -> str:
        set_keyring(_Locked())
        return "locked"

    def a_system_with_no_keyring(self) -> str:
        from keyring.backends.fail import Keyring as Failing

        set_keyring(Failing())
        return "none"

    def a_keyring_that_refuses(self) -> str:
        set_keyring(_Refusing())
        return "refusing"

    # -- what the application does with it ----------------------------------------------------

    def the_keyring_state(self) -> str:
        return str(secret_store.keyring_state())

    def asking_the_platform_keyring_for_nothing_says(self) -> str:
        """What the platform's own keyring does when asked for an account that cannot exist.

        A read, never a write, under a service name this application never uses, so nothing is
        stored and nothing of the user's is revealed. The point is to find out whether the chosen
        backend can actually *answer* -- choosing a backend and being able to use it are different
        things, and a headless machine can do the first and not the second.
        """
        from keyring import errors, get_password

        try:
            got = get_password(f"{secret_store.SERVICE}-no-such-service", "no-such-account")
        except errors.KeyringLocked:
            return "locked"
        except errors.NoKeyringError:
            return "no-keyring"
        except errors.KeyringError as error:
            return f"refused: {type(error).__name__}"
        except Exception as error:  # noqa: BLE001 - the backend may raise its own transport error
            # A D-Bus or COM failure is not a `keyring` error at all, and that is exactly the case
            # worth recording: the backend was chosen and then could not be reached.
            return f"raised: {type(error).__name__}"
        return "answered-none" if got is None else "answered-something"

    def remembering_a_password_says(self, secret: str) -> str:
        return str(secret_store.remember(secret))

    def reading_the_password_says(self) -> str:
        return str(secret_store.read().state)

    def a_password_is_stored(self) -> bool:
        """Whether something is there, without saying what."""
        return secret_store.read().secret is not None

    def the_stored_password_matches(self, secret: str) -> bool:
        """Compared inside the process, so neither value reaches the Robot log."""
        return secret_store.read().secret == secret

    def forgetting_the_password_says(self) -> str:
        return str(secret_store.forget())

    # -- and whether it leaked anywhere -------------------------------------------------------

    def start_recording_the_logs(self) -> None:
        """Capture everything the secret store logs, so a test can prove the secret is not in it."""
        self._records = []
        records = self._records

        class _Collect(logging.Handler):
            def emit(self, record: logging.LogRecord) -> None:
                records.append(record)

        self._handler = _Collect()
        logger = logging.getLogger("open_garmin_insights")
        logger.addHandler(self._handler)
        logger.setLevel(logging.DEBUG)

    def the_recorded_logs_mention(self, needle: str) -> bool:
        """Whether *needle* appears anywhere in what was logged, message arguments included."""
        for record in self._records:
            # Both the rendered line and the raw arguments: a secret passed as an argument and
            # never substituted would still be written to the Robot log by the handler.
            rendered = f"{record.getMessage()} {record.msg!r} {record.args!r}"
            if needle in rendered:
                return True
        return False

    def stop_recording_the_logs(self) -> None:
        if self._handler is not None:
            logging.getLogger("open_garmin_insights").removeHandler(self._handler)
            self._handler = None

    # -- leaving the process as it was --------------------------------------------------------

    def restore_the_real_keyring(self) -> str:
        """Put back the exact backend the platform chose, so nothing later sees a test one."""
        set_keyring(_ORIGINAL)
        return type(_ORIGINAL).__name__
