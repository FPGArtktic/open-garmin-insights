"""The built-in assistant's tool-calling loop, and the conversations it keeps.

One loop, two backends. ``claude.py`` speaks to Anthropic through the ``anthropic`` SDK and
``local.py`` to an OpenAI-compatible endpoint -- Ollama, llama-server, anything that serves that
API -- through the ``openai`` SDK. Each turns its own wire format into the few things the loop
needs: the text of a reply, the tool calls in it, and why it stopped. The loop does the rest the
same way for both, so a rule about the loop cannot hold for one model and not for the other.

What the loop guarantees, and why:

- **Tool calls run one after another**, in the order the model asked for them; see ``toolbox.py``.
- **A turn is bounded.** At most `MAX_ROUNDS` requests; a model that keeps asking for tools is
  stopped and the person is told so, rather than left waiting on a loop that never ends.
- **A failed turn leaves the conversation as it was.** If a request fails half way, the messages
  of that turn are dropped, so the next question is asked of the conversation the person last
  saw, not of one with a dangling tool call that the API would refuse.
- **Conversations live in memory only.** Nothing is written to the database or to disk, so there
  is no table, no migration and nothing for a backup or an export to carry. Closing the
  application ends every conversation, and the screen says so. See ADR 0022.

Describes: this module. See ``docs/dev/architecture.md`` and ``docs/adr/0022-the-assistant.md``.
"""

from __future__ import annotations

import logging
import secrets
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from .toolbox import Toolbox, ToolOutcome, ToolSpec

logger = logging.getLogger(__name__)

#: The most requests one turn may make: one to start, and one after each round of tools.
MAX_ROUNDS = 8

#: How many conversations are kept. The oldest is dropped when a new one would exceed this: a
#: single person has one or two open at once, and each holds every tool result it was sent.
MAX_CONVERSATIONS = 20

#: The longest question accepted, in characters.
MAX_MESSAGE_CHARS = 8_000

#: Every code the assistant can fail with, declared for the same reason the others are: the
#: parity test reads codes out of the source by looking for literals, and these reach the API
#: through a variable.
ASSISTANT_CODES = frozenset(
    {
        "assistant_no_backend",
        "assistant_no_model",
        "assistant_no_key",
        "assistant_key_malformed",
        "assistant_claude_offline",
        "assistant_key_rejected",
        "assistant_no_credit",
        "assistant_unknown_model",
        "assistant_rate_limited",
        "assistant_unavailable",
        "assistant_bad_request",
        "assistant_reply_failed",
        "assistant_conversation_gone",
        "assistant_busy",
        "assistant_empty_message",
        "assistant_message_too_long",
    }
)

Stop = Literal["done", "truncated", "refused", "too_many_steps"]


class AssistantError(RuntimeError):
    """A turn could not be taken. ``code`` is what the screen explains; ``status`` the HTTP one."""

    def __init__(self, code: str, message: str = "", *, status: int = 502) -> None:
        self.code = code
        self.status = status
        super().__init__(message or code)


@dataclass(frozen=True)
class ToolCall:
    """One tool a model asked for. ``arguments`` is ``None`` when they could not be read."""

    id: str
    name: str
    arguments: Any
    #: Why the arguments could not be read, for the model to correct.
    problem: str = ""


@dataclass
class Reply:
    """One answer from a model, in the loop's terms rather than the wire's."""

    text: str
    calls: list[ToolCall]
    #: ``tools`` when the model wants its calls run; ``continue`` when it paused and should be
    #: sent the conversation again as it stands; otherwise why it stopped.
    stop: Literal["tools", "continue", "done", "truncated", "refused"]


class Provider(Protocol):
    """What a backend must be able to do for the loop."""

    def user_message(self, text: str) -> Any: ...

    def send(self, messages: list[Any], system: str, tools: list[ToolSpec]) -> tuple[Reply, Any]:
        """One request. Returns the reply and the message to append for it, unchanged."""
        ...

    def tool_results(self, calls: list[ToolCall], outcomes: list[ToolOutcome]) -> list[Any]: ...


@dataclass(frozen=True)
class Step:
    """One tool call, as the screen shows it beside the answer."""

    tool: str
    arguments: Any
    ok: bool
    error: str | None


@dataclass(frozen=True)
class TurnResult:
    reply: str
    steps: list[Step]
    stop: Stop


@dataclass
class Conversation:
    """One conversation: the backend and model it belongs to, and its messages in that wire form.

    A conversation is tied to the backend and the model it was started with. The two backends'
    messages have different shapes, and Claude's carry thinking that only the model which wrote
    it may read back, so a conversation cannot simply carry on under another model.
    """

    id: str
    backend: str
    model: str
    messages: list[Any] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)
    touched: float = field(default_factory=time.monotonic)


class Conversations:
    """The conversations this process is holding, newest last."""

    def __init__(self, limit: int = MAX_CONVERSATIONS) -> None:
        self._limit = limit
        self._items: OrderedDict[str, Conversation] = OrderedDict()
        self._lock = threading.Lock()

    def start(self, backend: str, model: str) -> Conversation:
        conversation = Conversation(id=secrets.token_hex(8), backend=backend, model=model)
        with self._lock:
            self._items[conversation.id] = conversation
            while len(self._items) > self._limit:
                self._items.popitem(last=False)
        return conversation

    def find(self, identifier: str, backend: str, model: str) -> Conversation:
        """The conversation *identifier*, if it still exists under the same backend and model."""
        with self._lock:
            conversation = self._items.get(identifier)
            if conversation is not None:
                self._items.move_to_end(identifier)
        if conversation is None or (conversation.backend, conversation.model) != (backend, model):
            raise AssistantError("assistant_conversation_gone", status=404)
        conversation.touched = time.monotonic()
        return conversation

    def __len__(self) -> int:
        return len(self._items)


def take_turn(
    provider: Provider,
    conversation: Conversation,
    text: str,
    *,
    system: str,
    toolbox: Toolbox,
    max_rounds: int = MAX_ROUNDS,
) -> TurnResult:
    """Ask *text* in *conversation*, running tools until the model answers or the bound is hit.

    Holds the conversation's lock for the whole turn: a second question asked of the same
    conversation while the first is being answered is refused, not interleaved with it.
    """
    if not conversation.lock.acquire(blocking=False):
        raise AssistantError("assistant_busy", status=409)
    try:
        before = len(conversation.messages)
        try:
            return _loop(provider, conversation, text, system, toolbox, max_rounds)
        except BaseException:
            del conversation.messages[before:]
            raise
    finally:
        conversation.lock.release()


def _loop(
    provider: Provider,
    conversation: Conversation,
    text: str,
    system: str,
    toolbox: Toolbox,
    max_rounds: int,
) -> TurnResult:
    tools = toolbox.specs()
    messages = conversation.messages
    messages.append(provider.user_message(text))
    steps: list[Step] = []
    said: list[str] = []
    for _ in range(max_rounds):
        reply, entry = provider.send(messages, system, tools)
        messages.append(entry)
        if reply.text.strip():
            said.append(reply.text.strip())
        if reply.stop == "continue":
            continue
        if reply.stop != "tools" or not reply.calls:
            stop: Stop = "done" if reply.stop in ("tools", "done") else reply.stop  # type: ignore[assignment]
            return TurnResult(reply="\n\n".join(said), steps=steps, stop=stop)
        outcomes = []
        for call in reply.calls:
            if call.arguments is None:
                outcome = ToolOutcome(
                    False, f"invalid_arguments: {call.problem}", "invalid_arguments"
                )
            else:
                outcome = toolbox.call(call.name, call.arguments)
            outcomes.append(outcome)
            steps.append(Step(call.name, call.arguments, outcome.ok, outcome.error))
        messages.extend(provider.tool_results(reply.calls, outcomes))
    return TurnResult(reply="\n\n".join(said), steps=steps, stop="too_many_steps")
