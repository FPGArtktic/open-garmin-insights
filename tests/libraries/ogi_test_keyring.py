"""A keyring the test suite owns, so no suite ever writes into the developer's real wallet.

**This is test scaffolding and must never be imported by anything in ``src/``.** The application
has deliberately no fallback secret store: ``secret_store`` says so in its own docstring, and a
file-backed store inside the package would be exactly the thing that rule forbids. What makes
this one legitimate is that the *environment* provides it, the way an operating system does. The
application still asks ``keyring`` and still cannot tell what is behind it, which is the point:
the code under test is unchanged.

Selected through ``keyring``'s own documented mechanism, two environment variables set by
``OgiProcess`` for every application it launches::

    PYTHON_KEYRING_BACKEND=ogi_test_keyring.Keyring
    OGI_TEST_KEYRING_FILE=<a file under the suite's own temporary root>

Why this exists at all: suites that drive the app in-process can replace ``secret_store`` with a
recorder, and ``backup.robot`` does. An interface suite cannot - it drives the application as a
*separate process*, and a click on "remember this password" would reach whatever keyring that
process finds. On the machine this was written on that is a real SecretService wallet, so the
test would have put a test password into the developer's own keyring and left it there.

The secrets are kept in plain JSON on purpose. A test's "keyring" that obfuscated its contents
would only make a failing test harder to read, and the file holds nothing but passwords the
suite itself made up.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from keyring.backend import KeyringBackend
from keyring.errors import NoKeyringError, PasswordDeleteError


class Keyring(KeyringBackend):
    """A keyring in a file whose path comes from the environment.

    The path is read on every call rather than captured once, so a suite can point successive
    application processes at different files - or at a file that does not exist yet - without
    the backend caring.
    """

    #: Above every real backend, so it wins wherever it is selected. ``keyring`` only consults
    #: priority when it is detecting a backend; the environment variable bypasses detection
    #: entirely, and this is here so a `--list-backends` run does not look odd.
    priority = 10  # type: ignore[assignment]

    @property
    def _file(self) -> Path:
        """Where the secrets go.

        A missing variable is ``NoKeyringError``, not a default path. A default would make a
        misconfigured suite quietly store secrets somewhere nobody chose, and the whole reason
        this class exists is to keep that from happening.
        """
        configured = os.environ.get("OGI_TEST_KEYRING_FILE")
        if not configured:
            raise NoKeyringError(
                "OGI_TEST_KEYRING_FILE is not set, so the test keyring has nowhere to write"
            )
        return Path(configured)

    def _load(self) -> dict[str, str]:
        try:
            loaded = json.loads(self._file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            # Not there yet, or half-written. An empty keyring is the honest answer.
            return {}
        return loaded if isinstance(loaded, dict) else {}

    def _save(self, secrets: dict[str, str]) -> None:
        self._file.parent.mkdir(parents=True, exist_ok=True)
        self._file.write_text(json.dumps(secrets, indent=2, sort_keys=True), encoding="utf-8")

    @staticmethod
    def _key(service: str, username: str) -> str:
        return f"{service}/{username}"

    def get_password(self, service: str, username: str) -> str | None:
        return self._load().get(self._key(service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        secrets = self._load()
        secrets[self._key(service, username)] = password
        self._save(secrets)

    def delete_password(self, service: str, username: str) -> None:
        secrets = self._load()
        if secrets.pop(self._key(service, username), None) is None:
            # What the real backends raise, and what `secret_store.forget` reads as "there was
            # nothing to delete, so the end state is the one the caller asked for".
            raise PasswordDeleteError(f"nothing stored under {self._key(service, username)}")
        self._save(secrets)
