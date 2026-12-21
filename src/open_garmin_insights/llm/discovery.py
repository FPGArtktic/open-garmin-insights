"""Asking a model endpoint what it serves.

``GET /v1/models`` is the whole of it. It is the same OpenAI-compatible API the assistant will
speak, it works on both runtimes this project measured -- Ollama and a llama.cpp server, directly
or behind llama-swap -- and it therefore needs no new dependency and no runtime-specific code.
Nobody should have to type a model identifier.

Three measurements shape what this module may assume, and they were taken against two running
runtimes rather than read out of documentation:

- **Only ``id`` can be relied on.** One runtime returned ``{id, object, created, owned_by}`` and
  nothing else; the other added ``name``, ``description`` and a ``status``. So the list is built
  from ``id``, and the rest is shown when it happens to be there and never required.
- **A model may be listed but not loaded.** One runtime reported ``status: unloaded``, and
  selecting such a model makes the first request read several gigabytes from disk. That is worth
  saying on screen, so it is carried through rather than flattened away. Only ``unloaded`` was
  observed, so only ``unloaded`` is read as "not loaded"; anything else present is read as loaded
  and an absent ``status`` as unknown, which is a third answer and is shown as one.
- **Discovery is allowed in offline mode**, because the endpoint is on a loopback address and a
  local model is not a network service. ``http.py`` already draws that line, and this module does
  not draw it again: it asks through the one client and reports what the guard said.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from ..http import HttpClient, OfflineModeError

#: Every code this module can fail with.
#:
#: Declared rather than left to be found, for the same reason `schedule.py` declares its own: the
#: parity test reads error codes out of the source by looking for ``detail="..."`` literals, and a
#: code that reaches the API through a variable is invisible to it. A failure with no sentence is
#: shown to the user as its own key.
DISCOVERY_CODES = frozenset(
    {
        "llm_no_endpoint",
        "llm_not_an_address",
        "llm_offline_blocked",
        "llm_refused",
        "llm_timed_out",
        "llm_not_compatible",
    }
)


class DiscoveryError(RuntimeError):
    """The endpoint could not be asked, or did not answer like an OpenAI-compatible one."""

    def __init__(self, code: str, message: str = "") -> None:
        self.code = code
        super().__init__(message or code)


@dataclass(frozen=True)
class DiscoveredModel:
    """One model an endpoint offers.

    ``loaded`` is deliberately three-valued: ``True``, ``False``, and ``None`` for an endpoint
    that did not say. Collapsing the third into either of the others would have the interface
    state something nobody measured.
    """

    id: str
    name: str = ""
    description: str = ""
    loaded: bool | None = None


def models_url(base_url: str) -> str:
    """The address to ask, from whatever the user typed in the endpoint field.

    Three things happen here, and all three were put in after sending real nonsense through the
    endpoint rather than imagining what might arrive:

    **The scheme is assumed.** Ollama prints ``Ollama is running on 127.0.0.1:11434`` and people
    paste what they are shown. Without ``http://`` that parses with no host at all, so offline
    mode refused it as "not on this computer" -- telling somebody who had typed a loopback
    address to use a loopback address.

    **An address that is not one gets its own code.** ``http://127.0.0.1:abc`` raised
    ``httpx.InvalidURL``, which is **not** an ``httpx.HTTPError`` and so escaped every ``except``
    below: a ``500 Internal Server Error`` from a request to list some models. It is caught here,
    before the guard, so the answer names what is actually wrong.

    **The path is normalised.** Both runtimes serve the list at ``/v1/models``, but what a user
    pastes is sometimes the base and sometimes the OpenAI-compatible root
    (``http://127.0.0.1:11434/v1``), because that is what the other setting -- the one the
    assistant will use -- is usually written as. Appending blindly would ask for ``/v1/v1/models``
    and the endpoint would answer ``404``, which this module would then report, correctly and
    uselessly, as "not an OpenAI-compatible endpoint".
    """
    raw = base_url.strip()
    if not raw:
        raise DiscoveryError("llm_no_endpoint")
    if "://" not in raw:
        raw = f"http://{raw}"
    if any(character.isspace() for character in raw):
        # httpx percent-encodes a space into a perfectly valid URL that resolves nowhere, so the
        # failure would otherwise arrive as "nothing answered at that address".
        raise DiscoveryError("llm_not_an_address", "an address has no spaces in it")
    try:
        parsed = httpx.URL(raw)
    except httpx.InvalidURL as exc:
        raise DiscoveryError("llm_not_an_address", str(exc)) from exc
    if parsed.scheme not in ("http", "https") or not parsed.host:
        raise DiscoveryError("llm_not_an_address", f"{raw} is not an http address")

    trimmed = raw.rstrip("/")
    if trimmed.endswith("/v1"):
        return f"{trimmed}/models"
    if trimmed.endswith("/v1/models"):
        return trimmed
    return f"{trimmed}/v1/models"


def _one_model(entry: Any) -> DiscoveredModel | None:
    """One entry of the list, or ``None`` when it carries no usable identifier."""
    if not isinstance(entry, dict):
        return None
    identifier = entry.get("id")
    if not isinstance(identifier, str) or not identifier.strip():
        return None
    status = entry.get("status")
    loaded: bool | None = None
    if isinstance(status, str) and status.strip():
        loaded = status.strip().lower() != "unloaded"
    return DiscoveredModel(
        id=identifier.strip(),
        name=entry["name"] if isinstance(entry.get("name"), str) else "",
        description=entry["description"] if isinstance(entry.get("description"), str) else "",
        loaded=loaded,
    )


def discover_models(client: HttpClient, base_url: str) -> list[DiscoveredModel]:
    """Ask *base_url* what it serves, in the order it answered.

    The order is the endpoint's own. Sorting would be tidier and would also move whichever model
    the user is already using, which is the one they are looking for.
    """
    url = models_url(base_url)
    try:
        response = client.get(url)
    except OfflineModeError as exc:
        raise DiscoveryError("llm_offline_blocked", str(exc)) from exc
    except httpx.TimeoutException as exc:
        raise DiscoveryError("llm_timed_out", str(exc)) from exc
    except httpx.HTTPError as exc:
        # Refused, unreachable, a bad address, TLS: all of them mean the endpoint did not answer,
        # and all of them are fixed by checking the address or starting the runtime.
        raise DiscoveryError("llm_refused", str(exc)) from exc

    if response.status_code >= 400:
        raise DiscoveryError("llm_not_compatible", f"the endpoint answered {response.status_code}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise DiscoveryError("llm_not_compatible", "the answer was not JSON") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise DiscoveryError("llm_not_compatible", "the answer had no list of models in it")

    found = [model for model in (_one_model(entry) for entry in payload["data"]) if model]
    return found
