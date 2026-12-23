"""The local backend: an OpenAI-compatible endpoint, through the ``openai`` SDK.

Ollama, a llama.cpp server, llama-swap in front of either, ``bitnet.cpp``: anything that serves
``/v1/chat/completions`` is the person's business, and none of it is a dependency of this
application. The address and the model are settings, and in offline mode the address must be on
this computer, which the guard in ``http.py`` decides as it does for every request.

What a small local model gets wrong is handled as an answer, not as a failure:

- **Arguments that are not JSON**, or not an object, are sent back to the model as an error
  result so it can try again, instead of ending the turn with a server error.
- **A tool call with ``finish_reason`` ``stop``** is still a tool call. Some runtimes report it so;
  what decides is whether the reply has calls in it.

Imported only when the local backend is used, and it imports the SDK only then.

Describes: this module. See ``docs/adr/0022-the-assistant.md``.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from ..http import HttpClient, OfflineModeError, check_request_allowed
from .backends import AssistantError, Reply, ToolCall
from .discovery import DiscoveryError, models_url
from .toolbox import ToolOutcome, ToolSpec

logger = logging.getLogger(__name__)

#: Seconds to wait for a reply. A model listed as unloaded is read from disk on its first request,
#: which takes minutes, and a model on a CPU writes slowly; both are normal here, not failures.
READ_TIMEOUT_S = 600.0


def chat_base(address: str) -> str:
    """The OpenAI-compatible root, ``.../v1``, from whatever the person typed in Settings."""
    try:
        return models_url(address).removesuffix("/models")
    except DiscoveryError as exc:
        raise AssistantError(exc.code, str(exc), status=400) from exc


def _failure(exc: Exception) -> AssistantError:
    import openai

    if isinstance(exc, openai.NotFoundError):
        return AssistantError("assistant_unknown_model", str(exc))
    if isinstance(exc, openai.APIStatusError):
        # A 5xx is the server failing on this reply, not an endpoint of the wrong kind: measured
        # with llama-server, which answers 500 when a model writes a tool call it cannot parse
        # (Python's None in the JSON). Reported as "not an OpenAI-compatible endpoint", it sent
        # the person to check an address that was right.
        if exc.status_code >= 500:
            return AssistantError("assistant_reply_failed", str(exc))
        return AssistantError("assistant_bad_request", str(exc))
    if isinstance(exc, openai.APITimeoutError):
        return AssistantError("llm_timed_out", str(exc))
    if isinstance(exc, openai.APIConnectionError):
        if isinstance(exc.__cause__, OfflineModeError):
            return AssistantError("llm_offline_blocked", str(exc.__cause__), status=400)
        return AssistantError("llm_refused", str(exc))
    return AssistantError("llm_not_compatible", str(exc))


def _arguments(raw: Any) -> tuple[Any, str]:
    """The arguments of one call, or ``None`` and the reason they could not be read."""
    if isinstance(raw, dict):
        return raw, ""
    if not isinstance(raw, str) or not raw.strip():
        return {}, ""
    try:
        parsed = json.loads(raw)
    except ValueError as exc:
        return None, f"the arguments were not valid JSON ({exc.msg}); send a JSON object"
    if not isinstance(parsed, dict):
        return None, "the arguments must be a JSON object"
    return parsed, ""


class LocalProvider:
    """One model on an OpenAI-compatible endpoint, for the loop in ``backends.py``."""

    def __init__(
        self, http: HttpClient, address: str, model: str, *, local_only: bool = False
    ) -> None:
        import openai

        base = chat_base(address)
        try:
            check_request_allowed(base, offline=http.offline or local_only)
        except OfflineModeError as exc:
            raise AssistantError("llm_offline_blocked", str(exc), status=400) from exc
        self._client = openai.OpenAI(
            # Local runtimes ignore the key, and the SDK insists on one. A placeholder rather
            # than ``OPENAI_API_KEY`` from the environment, so a real key never travels to a
            # local endpoint by accident.
            api_key="local",
            base_url=base,
            http_client=http.sdk_client(
                openai.DefaultHttpxClient, timeout=READ_TIMEOUT_S, local_only=local_only
            ),
            # A retried request to a model that is still loading would only queue a second load.
            max_retries=0,
        )
        self._model = model

    def user_message(self, text: str) -> dict[str, Any]:
        return {"role": "user", "content": text}

    def send(self, messages: list[Any], system: str, tools: list[ToolSpec]) -> tuple[Reply, Any]:
        import openai

        # No tools means no `tools` field at all: some runtimes refuse an empty list, and the
        # connection test asks with none.
        extra: dict[str, Any] = {}
        if tools:
            extra["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.input_schema,
                    },
                }
                for t in tools
            ]
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": "system", "content": system}, *messages],
                **extra,
            )
        except OfflineModeError as exc:
            # This SDK lets the guard's own exception through rather than wrapping it: a
            # redirect away from this computer, refused while offline.
            raise AssistantError("llm_offline_blocked", str(exc), status=400) from exc
        except openai.OpenAIError as exc:
            raise _failure(exc) from exc

        if not getattr(response, "choices", None):
            raise AssistantError("llm_not_compatible", "the reply had no choices in it")
        choice = response.choices[0]
        message = choice.message
        text = message.content or ""
        calls: list[ToolCall] = []
        entry: dict[str, Any] = {"role": "assistant", "content": text}
        raw_calls = list(message.tool_calls or [])
        if raw_calls:
            entry["tool_calls"] = []
            for raw in raw_calls:
                function = getattr(raw, "function", None)
                name = getattr(function, "name", "") or ""
                raw_arguments = getattr(function, "arguments", "") or ""
                arguments, problem = _arguments(raw_arguments)
                calls.append(ToolCall(id=raw.id, name=name, arguments=arguments, problem=problem))
                entry["tool_calls"].append(
                    {
                        "id": raw.id,
                        "type": "function",
                        "function": {"name": name, "arguments": raw_arguments or "{}"},
                    }
                )
        if choice.finish_reason == "length":
            # A call in a reply that was cut may itself be cut, so it is not run.
            stop = "truncated"
        elif calls:
            stop = "tools"
        elif choice.finish_reason == "content_filter":
            stop = "refused"
        else:
            stop = "done"
        return Reply(text=text, calls=calls, stop=stop), entry

    def tool_results(self, calls: list[ToolCall], outcomes: list[ToolOutcome]) -> list[Any]:
        return [
            {"role": "tool", "tool_call_id": call.id, "content": outcome.text}
            for call, outcome in zip(calls, outcomes, strict=True)
        ]
