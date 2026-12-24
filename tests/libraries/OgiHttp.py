"""Robot keyword library for the outbound HTTP guard.

Offline mode must make an outbound connection impossible, so these keywords report whether the
guard refused a URL. They never reach the network: a refusal happens before any socket is opened,
and the allowed cases are pointed at a closed loopback port.
"""

from __future__ import annotations

import contextlib
import time
from pathlib import Path
from typing import Any

from open_garmin_insights.db import Database
from open_garmin_insights.http import (
    CONTACT_EMAIL,
    USER_AGENT,
    HttpClient,
    OfflineModeError,
    is_loopback_host,
)


class OgiHttp:
    """Probes the offline guard without touching the network."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def host_is_loopback(self, host: str) -> bool:
        return is_loopback_host(host)

    def get_user_agent(self) -> str:
        return USER_AGENT

    def get_contact_address(self) -> str:
        return CONTACT_EMAIL

    def client_trusts_the_environment(self, offline: bool = True) -> bool:
        """Whether a client built in this mode would honour HTTP_PROXY and friends."""
        client = HttpClient(offline=offline, timeout=1.0)
        try:
            return bool(client._client.trust_env)
        finally:
            client.close()

    def try_request(self, url: str, offline: bool = True) -> dict[str, str]:
        """Attempt a GET and report how it ended.

        ``outcome`` is ``blocked`` when offline mode refused the host, ``passed_guard`` when the
        guard allowed it and the attempt then failed for a network reason (expected: the test
        points at a closed port), or ``completed`` if a response came back.
        """
        client = HttpClient(offline=offline, timeout=1.0)
        try:
            response = client.get(url)
        except OfflineModeError as exc:
            return {"outcome": "blocked", "error": "OfflineModeError", "message": str(exc)}
        except Exception as exc:  # noqa: BLE001 - any transport failure means the guard allowed it
            return {"outcome": "passed_guard", "error": type(exc).__name__, "message": str(exc)}
        else:
            return {"outcome": "completed", "error": "", "message": str(response.status_code)}
        finally:
            client.close()

    def try_request_after_switching_mode(self, url: str) -> dict[str, str]:
        """Start online, switch to offline, then request: the new mode must apply at once."""
        client = HttpClient(offline=False, timeout=1.0)
        try:
            client.set_offline(True)
            client.get(url)
        except OfflineModeError as exc:
            return {"outcome": "blocked", "message": str(exc)}
        except Exception as exc:  # noqa: BLE001
            return {"outcome": "passed_guard", "message": type(exc).__name__}
        else:
            return {"outcome": "completed", "message": ""}
        finally:
            client.close()

    def read_a_url_through_duckdb(self, url: str) -> dict[str, Any]:
        """Ask the application's own database to read *url*, and report what happened.

        DuckDB is a second way out of this process: ``read_parquet('https://...')`` makes it
        load ``httpfs``, fetching that extension from the internet first if it is missing, and
        then fetch the file -- none of it through ``http.py``, so none of it refused in offline
        mode. ``db.py`` takes the ability away by turning autoload off.

        Returns the elapsed seconds as well as the message, because the two outcomes are told
        apart by whether a socket was opened: a refusal before any attempt is immediate, and a
        real attempt against a closed port costs most of a second.
        """
        database = Database.in_memory()
        started = time.monotonic()
        try:
            database.query(f"SELECT count(*) FROM read_parquet('{url}')")
            return {"outcome": "read", "error": "", "seconds": time.monotonic() - started}
        except Exception as error:  # noqa: BLE001 - the message is the measurement
            return {
                "outcome": "refused",
                "error": str(error).splitlines()[0],
                "seconds": time.monotonic() - started,
            }
        finally:
            database.close()

    def duckdb_extension_settings(self) -> dict[str, str]:
        """What the application's own connection reports for the three settings that matter."""
        database = Database.in_memory()
        try:
            return {
                name: str(database.query_one(f"SELECT current_setting('{name}')")[0])  # type: ignore[index]
                for name in (
                    "autoinstall_known_extensions",
                    "autoload_known_extensions",
                    "enable_external_access",
                )
            }
        finally:
            database.close()

    def extensions_loaded_after_trying_to_read(self, url: str) -> list[str]:
        """Attempt *url*, then report which loaded extensions did not come from the binary.

        **One connection for both halves, on purpose.** Asking a fresh connection what is
        loaded can only ever answer "nothing", whatever ``db.py`` does, so a test written that
        way cannot fail and proves nothing. The attempt is what would pull ``httpfs`` in, so
        the question has to be put to the connection that made it.
        """
        database = Database.in_memory()
        try:
            with contextlib.suppress(Exception):
                # Whether it failed is the other test's subject; this one asks what it loaded.
                database.query(f"SELECT count(*) FROM read_parquet('{url}')")
            rows = database.query(
                "SELECT extension_name, install_mode FROM duckdb_extensions() WHERE loaded"
            )
            return sorted(name for name, mode in rows if mode != "STATICALLY_LINKED")
        finally:
            database.close()

    def settings_after_replacing_the_file(self, folder: str) -> dict[str, str]:
        """The settings a database reports after its file has been replaced underneath it.

        ``Database.replace_file`` closes the connection and opens a new one -- a third place a
        connection is made, besides opening and the in-memory case. A guard set in two of the
        three is a guard that comes back on after a restore, which is exactly when a user has
        just been handed a file from somewhere else.
        """
        root = Path(folder)
        root.mkdir(parents=True, exist_ok=True)
        live = root / "live.duckdb"
        spare = root / "spare.duckdb"
        database = Database.open(live)
        try:
            Database.open(spare).close()
            database.replace_file(spare)
            return {
                name: str(database.query_one(f"SELECT current_setting('{name}')")[0])  # type: ignore[index]
                for name in (
                    "autoinstall_known_extensions",
                    "autoload_known_extensions",
                )
            }
        finally:
            database.close()
