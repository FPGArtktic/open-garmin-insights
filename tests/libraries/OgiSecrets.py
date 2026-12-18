"""Robot keyword library that loads developer secrets from a git-ignored ``.env``.

Secrets must not reach the repository, the database or a log. Robot writes every keyword's
return value into ``log.html``, and that file is uploaded as a CI artifact, so no keyword here
ever returns a secret: they return names, lengths and booleans. The value itself stays inside
this module and in ``os.environ`` for the process.

The application does not read ``.env``. It keeps API keys in the OS keyring. This file exists
only so the opt-in integration checks can run on a developer machine.
"""

from __future__ import annotations

import os
from pathlib import Path

ENV_FILENAME = ".env"


def _find_env_file(start: Path | None = None) -> Path | None:
    """Walk up from *start* looking for a .env, so a suite can run from any directory."""
    current = (start or Path.cwd()).resolve()
    for directory in (current, *current.parents):
        candidate = directory / ENV_FILENAME
        if candidate.is_file():
            return candidate
    return None


class OgiSecrets:
    """Loads .env and reports what is configured, never what the value is."""

    ROBOT_LIBRARY_SCOPE = "GLOBAL"

    def load_developer_secrets(self) -> list[str]:
        """Read .env into the environment. Returns the names it set, never the values."""
        path = _find_env_file()
        if path is None:
            return []
        names: list[str] = []
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, _, value = line.partition("=")
            name = name.strip()
            value = value.strip().strip('"').strip("'")
            if not name or not value:
                continue
            os.environ.setdefault(name, value)
            names.append(name)
        return names

    def secret_is_configured(self, name: str) -> bool:
        """Whether *name* has a non-empty value, without revealing it."""
        return bool(os.environ.get(name, "").strip())

    def get_secret_length(self, name: str) -> int:
        """Length only: enough to tell a truncated paste from a real value."""
        return len(os.environ.get(name, "").strip())

    def secret_appears_in_text(self, name: str, text: str) -> bool:
        """Whether a secret leaked into *text*. Used to assert that it did not."""
        value = os.environ.get(name, "").strip()
        return bool(value) and value in text
