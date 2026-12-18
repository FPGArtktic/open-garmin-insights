"""Robot keyword library for the outbound HTTP guard.

Offline mode must make an outbound connection impossible, so these keywords report whether the
guard refused a URL. They never reach the network: a refusal happens before any socket is opened,
and the allowed cases are pointed at a closed loopback port.
"""

from __future__ import annotations

from open_garmin_insights.http import (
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
