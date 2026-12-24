"""The only module that makes outbound HTTP requests.

Offline mode means zero outbound connections, so the guard here is the single place that decides
whether a request may leave the machine. It allows loopback addresses unconditionally (a local
llama-server or Ollama endpoint stays usable offline) and refuses everything else while offline.

The check deliberately does not resolve host names: a DNS lookup is itself an outbound connection,
so in offline mode only literal loopback addresses and ``localhost`` are accepted.

Describes: this module. See ``docs/dev/architecture.md``.
"""

from __future__ import annotations

import ipaddress
import logging
from typing import Any

import httpx

from . import APP_NAME, __version__

logger = logging.getLogger(__name__)

#: The address OpenStreetMap's tile policy and Open Food Facts ask an application to give, so that
#: their operators can reach the project instead of blocking it. It is the project's own address,
#: chosen by the owner on 2026-12-24 and the same in every copy: never the address of whoever runs
#: one, which is why it is a constant here and not a setting.
CONTACT_EMAIL = "FPGArtktic@outlook.com"

#: Where the project lives; named instead while no contact address is set.
REPOSITORY_URL = f"https://github.com/FPGArtktic/{APP_NAME}"

#: ``AppName/Version (ContactEmail)``, the form Open Food Facts asks for, or the repository while
#: the address is empty. Nothing in it depends on a setting or on the machine, so it says nothing
#: about the person running the copy.
USER_AGENT = (
    f"{APP_NAME}/{__version__} ({CONTACT_EMAIL})"
    if CONTACT_EMAIL
    else f"{APP_NAME}/{__version__} (+{REPOSITORY_URL})"
)

#: Host names treated as loopback without a DNS lookup.
LOOPBACK_NAMES = frozenset({"localhost", "localhost.localdomain", "ip6-localhost", "ip6-loopback"})

DEFAULT_TIMEOUT = httpx.Timeout(20.0, connect=10.0)


class OfflineModeError(RuntimeError):
    """Raised when offline mode blocks a request to a non-loopback host."""

    def __init__(self, url: str) -> None:
        self.url = url
        super().__init__(
            f"offline mode is on: refusing to connect to {url}. "
            "Turn offline mode off in Settings to allow outbound requests."
        )


def is_loopback_host(host: str | None) -> bool:
    """True when *host* is certainly on this machine, judged without any name resolution."""
    if not host:
        return False
    candidate = host.strip().strip("[]").lower()
    if not candidate:
        return False
    if candidate in LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(candidate).is_loopback
    except ValueError:
        return False


def _sdk_timeout(read: float, connect: float) -> Any:
    """A timeout in the form the SDKs' ``httpx2`` accepts, without importing ``httpx2`` here.

    A plain number would set every phase to the same value, and a model that is loading several
    gigabytes needs minutes to answer while an endpoint that is not there should be known to be
    absent in seconds.
    """
    import httpx2

    return httpx2.Timeout(read, connect=connect)


def check_request_allowed(url: httpx.URL | str, *, offline: bool) -> None:
    """Raise :class:`OfflineModeError` when *offline* forbids reaching *url*."""
    parsed = url if isinstance(url, httpx.URL) else httpx.URL(url)
    if not offline:
        return
    if is_loopback_host(parsed.host):
        return
    raise OfflineModeError(str(parsed))


class HttpClient:
    """A thin wrapper over :class:`httpx.Client` that enforces offline mode.

    The guard runs as a request event hook, so it also covers every redirect the client follows,
    not just the URL the caller passed.
    """

    def __init__(
        self,
        *,
        offline: bool = False,
        timeout: httpx.Timeout | float = DEFAULT_TIMEOUT,
        headers: dict[str, str] | None = None,
        transport: httpx.BaseTransport | None = None,
        sdk_transport: Any = None,
    ) -> None:
        self._offline = offline
        self._timeout = timeout
        self._transport = transport
        #: The transport handed to an SDK's client instead of the network: the test suite's seam,
        #: ``None`` in the application. An ``httpx2`` transport, which is why it is typed loosely.
        self._sdk_transport = sdk_transport
        self._headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip, deflate"}
        if headers:
            self._headers.update(headers)
        self._client = self._build_client()

    def _build_client(self) -> httpx.Client:
        return httpx.Client(
            timeout=self._timeout,
            headers=self._headers,
            follow_redirects=True,
            event_hooks={"request": [self._guard]},
            transport=self._transport,
            # Offline mode must ignore HTTP_PROXY and friends. A proxy would be contacted at its
            # own address, so even a request aimed at loopback would leave the machine.
            trust_env=not self._offline,
        )

    def _guard(self, request: httpx.Request) -> None:
        check_request_allowed(request.url, offline=self._offline)

    def sdk_client(
        self,
        client_class: type[Any],
        *,
        timeout: float,
        connect: float = 10.0,
        local_only: bool = False,
    ) -> Any:
        """An HTTP client for a model SDK, carrying this module's guard.

        The ``anthropic`` and ``openai`` SDKs speak ``httpx2``, not ``httpx``, and refuse a client
        from the other library, so this one cannot simply be lent to them. What the SDK is given
        instead is a client of **its own** class -- passed in by the caller, which has already
        paid for importing the SDK, so start-up never imports ``httpx2`` -- with the same guard
        on every request, redirects included, and the same refusal to read proxy settings from
        the environment while offline.

        Build one per use rather than keeping it: ``trust_env`` is fixed when a client is made,
        and offline mode can be switched while the application runs. The guard itself reads the
        mode at every request, so a client built online is refused the moment offline is on.

        *local_only* holds this one client to this computer whatever the mode, redirects included,
        and ignores proxy settings as offline mode does: for a request whose content must not
        leave the machine even when the application may otherwise go online.
        """

        def guard(request: Any) -> None:
            check_request_allowed(str(request.url), offline=self._offline or local_only)

        options: dict[str, Any] = {
            "timeout": _sdk_timeout(timeout, connect),
            "headers": {"User-Agent": USER_AGENT},
            "event_hooks": {"request": [guard]},
            "trust_env": not (self._offline or local_only),
        }
        if self._sdk_transport is not None:
            options["transport"] = self._sdk_transport
        return client_class(**options)

    @property
    def offline(self) -> bool:
        return self._offline

    def set_offline(self, offline: bool) -> None:
        """Switch mode at runtime; Settings changes take effect without a restart.

        The client is rebuilt because ``trust_env`` is fixed when a client is created.
        """
        if offline == self._offline:
            return
        self._offline = offline
        old_client = self._client
        self._client = self._build_client()
        old_client.close()

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        # Checked here as well so a blocked request never reaches the connection pool.
        check_request_allowed(url, offline=self._offline)
        return self._client.request(method, url, **kwargs)

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
