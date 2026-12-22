"""The Claude backend, through the ``anthropic`` SDK.

Imported only when the Claude backend is used, and it imports the SDK only then: start-up has a
two-second budget that a person who never configures a model should not pay for.

Four decisions here were made because the model is the person's choice, not this code's:

- **No ``thinking``, sampling or forced ``tool_choice`` is sent.** Each model has its own default,
  and several of those parameters are refused outright by one model and required by another, so
  the only request every model accepts is one that leaves them out.
- **A reply's content is appended exactly as it came.** Newer models return thinking blocks that
  only they may read back, and only unchanged; editing or dropping one makes the next request
  fail. The conversation is therefore append-only, and a failed turn is removed whole.
- **No server-side fallback.** A refusal is reported as one rather than answered by a model the
  person did not choose; see ADR 0022.
- **The key, the address and the credentials are all explicit.** The SDK on its own would also
  read ``ANTHROPIC_API_KEY``, ``ANTHROPIC_BASE_URL`` and a signed-in profile from the machine. Here
  the key comes from the keyring and nowhere else, and the address is fixed, so a variable left
  in the environment can neither answer for a missing key nor redirect the conversation.

Describes: this module. See ``docs/adr/0022-the-assistant.md``.
"""

from __future__ import annotations

import logging
from typing import Any

from ..http import HttpClient, OfflineModeError, check_request_allowed
from .backends import AssistantError, Reply, ToolCall
from .toolbox import ToolOutcome, ToolSpec

logger = logging.getLogger(__name__)

BASE_URL = "https://api.anthropic.com"

#: Long enough for a full answer; a reply cut by it is reported as cut.
MAX_TOKENS = 16_000

#: Seconds to wait for a reply. Generous, because a turn with tools can think for a while.
READ_TIMEOUT_S = 300.0


def _client(http: HttpClient, key: str) -> Any:
    import anthropic

    return anthropic.Anthropic(
        api_key=key,
        base_url=BASE_URL,
        http_client=http.sdk_client(anthropic.DefaultHttpxClient, timeout=READ_TIMEOUT_S),
        max_retries=2,
    )


def _checked(http: HttpClient) -> None:
    """Refuse before the SDK is asked, rather than after it has retried a refusal three times.

    The guard in ``http.py`` stops the request either way, but the SDK reports a refused request
    as a connection error and retries it with back-off, so the person would wait seconds for an
    answer that was certain before the first attempt.
    """
    try:
        check_request_allowed(BASE_URL, offline=http.offline)
    except OfflineModeError as exc:
        raise AssistantError("assistant_claude_offline", str(exc), status=400) from exc


def _failure(exc: Exception) -> AssistantError:
    """The SDK's exception as one of the assistant's codes, most specific first."""
    import anthropic

    if isinstance(exc, anthropic.AuthenticationError | anthropic.PermissionDeniedError):
        return AssistantError("assistant_key_rejected", str(exc))
    if isinstance(exc, anthropic.NotFoundError):
        return AssistantError("assistant_unknown_model", str(exc))
    if isinstance(exc, anthropic.RateLimitError):
        return AssistantError("assistant_rate_limited", str(exc))
    if isinstance(exc, anthropic.APIStatusError):
        if exc.status_code == 402 or "credit balance" in str(exc).lower():
            return AssistantError("assistant_no_credit", str(exc))
        if exc.status_code < 500:
            return AssistantError("assistant_bad_request", str(exc))
        return AssistantError("assistant_unavailable", str(exc))
    if isinstance(exc, anthropic.APITimeoutError):
        return AssistantError("llm_timed_out", str(exc))
    if isinstance(exc, anthropic.APIConnectionError):
        if isinstance(exc.__cause__, OfflineModeError):
            return AssistantError("llm_offline_blocked", str(exc.__cause__), status=400)
        return AssistantError("llm_refused", str(exc))
    return AssistantError("assistant_unavailable", str(exc))


class ClaudeProvider:
    """One Claude model, for the loop in ``backends.py``."""

    def __init__(self, http: HttpClient, key: str, model: str) -> None:
        _checked(http)
        self._client = _client(http, key)
        self._model = model

    def user_message(self, text: str) -> dict[str, Any]:
        return {"role": "user", "content": text}

    def send(self, messages: list[Any], system: str, tools: list[ToolSpec]) -> tuple[Reply, Any]:
        import anthropic

        extra: dict[str, Any] = {}
        if tools:
            extra["tools"] = [
                {"name": t.name, "description": t.description, "input_schema": t.input_schema}
                for t in tools
            ]
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=messages,
                **extra,
            )
        except anthropic.AnthropicError as exc:
            raise _failure(exc) from exc

        text = "\n".join(block.text for block in response.content if block.type == "text")
        calls = [
            ToolCall(id=block.id, name=block.name, arguments=block.input)
            for block in response.content
            if block.type == "tool_use"
        ]
        reason = response.stop_reason
        if reason == "tool_use":
            stop = "tools"
        elif reason == "pause_turn":
            stop = "continue"
        elif reason == "max_tokens":
            # A tool call in a reply that was cut may itself be cut, so it is not run.
            stop = "truncated"
        elif reason == "refusal":
            stop = "refused"
        else:
            stop = "done"
        return Reply(text=text, calls=calls, stop=stop), {
            "role": "assistant",
            "content": response.content,
        }

    def tool_results(self, calls: list[ToolCall], outcomes: list[ToolOutcome]) -> list[Any]:
        """Every result in **one** message, failures marked as such rather than left out."""
        return [
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": call.id,
                        "content": outcome.text,
                        **({} if outcome.ok else {"is_error": True}),
                    }
                    for call, outcome in zip(calls, outcomes, strict=True)
                ],
            }
        ]


def list_models(http: HttpClient, key: str) -> list[dict[str, str]]:
    """The models this key may use, newest first as the API lists them."""
    import anthropic

    _checked(http)
    client = _client(http, key)
    try:
        found = []
        for model in client.models.list(limit=100):
            found.append({"id": model.id, "name": getattr(model, "display_name", "") or ""})
            if len(found) >= 100:
                break
        return found
    except anthropic.AnthropicError as exc:
        raise _failure(exc) from exc
