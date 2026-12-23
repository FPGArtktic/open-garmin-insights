"""HTTP endpoints for the built-in assistant.

Thin, like every router here: the loop is ``llm/backends.py``, the tools are the MCP server's own,
and the prompt is ``llm/prompts.py``. Every endpoint is a plain ``def`` so that a model that takes
minutes to answer, or a keyring that waits for an unlock, holds a worker thread and never the
event loop.

Nothing here is on the critical path. No other screen calls these, and a person who never
configures a model never reaches them; the SDKs are imported only when a question is asked.

Describes: this module. See ``docs/dev/api.md`` and ``docs/adr/0022-the-assistant.md``.
"""

from __future__ import annotations

import logging
import threading
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request

from ..analytics import local_today
from ..config import Settings
from ..secret_store import CLAUDE_API_KEY, forget, read, remember, state_code
from .deps import SettingsDep
from .schemas import (
    AssistantPrompt,
    AssistantStatus,
    AssistantTest,
    ChatRequest,
    ChatResponse,
    ChatStep,
    ClaudeKeyRequest,
    ClaudeKeyState,
    ClaudeModel,
    ClaudeModelsResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/assistant", tags=["assistant"])

_state_lock = threading.Lock()


def _problem(settings: Settings) -> str | None:
    """The first thing that stops a question being asked, judged from the settings alone."""
    if settings.llm_backend == "claude":
        if settings.offline:
            return "assistant_claude_offline"
        if not settings.claude_model.strip():
            return "assistant_no_model"
        return None
    if settings.llm_backend == "openai_compatible":
        if not settings.llm_base_url.strip() or not settings.llm_model.strip():
            return "assistant_no_model"
        return None
    return "assistant_no_backend"


def _shared(request: Request) -> tuple[Any, Any]:
    """This application's conversations and toolbox, made on first use."""
    from ..llm.backends import Conversations
    from ..llm.toolbox import Toolbox

    state = request.app.state
    with _state_lock:
        if getattr(state, "conversations", None) is None:
            state.conversations = Conversations()
        if getattr(state, "assistant_toolbox", None) is None:
            state.assistant_toolbox = Toolbox(state.mcp_server)
    return state.conversations, state.assistant_toolbox


def _http(request: Request) -> Any:
    client = getattr(request.app.state, "http_client", None)
    if client is None:  # pragma: no cover - only if the lifespan did not run
        raise HTTPException(status_code=503, detail="llm_refused")
    return client


def _claude_key() -> str:
    """The stored key, or the reason there is none. Read only once a question needs it."""
    stored = read(CLAUDE_API_KEY)
    code = state_code(stored.state)
    if code is not None:
        raise HTTPException(status_code=400, detail=code)
    if not stored.secret:
        raise HTTPException(status_code=400, detail="assistant_no_key")
    return stored.secret


def _prompt(settings: Settings, language: str | None, units: str | None) -> str:
    from ..llm.prompts import system_prompt

    return system_prompt(
        language=language or settings.language,
        units=units or settings.units,
        today=local_today(settings.timezone),
        timezone=settings.timezone,
        extra_instructions=settings.llm_extra_instructions,
    )


@router.get("/status", response_model=AssistantStatus)
def assistant_status(settings: SettingsDep) -> AssistantStatus:
    """What the assistant would use, and what is missing. Reads no secret."""
    from ..llm.photo import endpoint_is_local
    from ..llm.prompts import PROMPT_VERSION

    model = settings.claude_model if settings.llm_backend == "claude" else settings.llm_model
    problem = _problem(settings)
    return AssistantStatus(
        backend=settings.llm_backend,
        model=model if settings.llm_backend != "none" else "",
        problem=problem,
        offline=settings.offline,
        prompt_version=PROMPT_VERSION,
        reads_photographs=(
            settings.llm_backend == "openai_compatible"
            and problem is None
            and endpoint_is_local(settings.llm_base_url)
        ),
    )


@router.get("/prompt", response_model=AssistantPrompt)
def assistant_prompt(
    settings: SettingsDep,
    language: Annotated[Literal["en", "pl"] | None, Query()] = None,
    units: Annotated[Literal["metric", "imperial"] | None, Query()] = None,
) -> AssistantPrompt:
    """The system prompt as it would be sent today, so it can be read before it is trusted."""
    from ..llm.prompts import PROMPT_VERSION

    return AssistantPrompt(version=PROMPT_VERSION, text=_prompt(settings, language, units))


#: The connection test's whole conversation: no tools, no data, one word back. The system text
#: is not empty because some APIs refuse an empty one.
TEST_SYSTEM = "This is a connection test."
TEST_QUESTION = "Reply with the single word OK."
TEST_REPLY_CHARS = 200


def _provider(request: Request, settings: Settings) -> tuple[Any, str]:
    """The provider the settings choose, and its model. Raises ``AssistantError``."""
    http = _http(request)
    if settings.llm_backend == "claude":
        from ..llm.claude import ClaudeProvider

        model = settings.claude_model.strip()
        return ClaudeProvider(http, _claude_key(), model), model
    from ..llm.local import LocalProvider

    model = settings.llm_model.strip()
    return LocalProvider(http, settings.llm_base_url, model), model


@router.post("/test", response_model=AssistantTest)
def test_connection(request: Request, settings: SettingsDep) -> AssistantTest:
    """Ask the chosen model one trivial question and time the answer.

    No tools and none of the person's data: this says whether the model answers and how fast,
    which is the first thing to know about a model that may be loading several gigabytes. It
    starts no conversation. Its failures are the chat's, with the same codes.
    """
    import time

    from ..llm.backends import AssistantError

    problem = _problem(settings)
    if problem is not None:
        raise HTTPException(status_code=400, detail=problem)
    try:
        provider, model = _provider(request, settings)
        started = time.perf_counter()
        reply, _ = provider.send([provider.user_message(TEST_QUESTION)], TEST_SYSTEM, [])
        elapsed_ms = round((time.perf_counter() - started) * 1000)
    except AssistantError as exc:
        logger.info("the connection test failed (%s): %s", exc.code, exc)
        raise HTTPException(status_code=exc.status, detail=exc.code) from None
    logger.info("connection test: %s/%s answered in %d ms", settings.llm_backend, model, elapsed_ms)
    return AssistantTest(
        backend=settings.llm_backend,
        model=model,
        elapsed_ms=elapsed_ms,
        reply=reply.text.strip()[:TEST_REPLY_CHARS],
    )


@router.post("/chat", response_model=ChatResponse)
def chat(request: Request, body: ChatRequest, settings: SettingsDep) -> ChatResponse:
    """Ask one question, and run the tools the model calls until it answers.

    The order of the checks is the order of what costs least and reveals least: the settings
    first, then the keyring, and only then anything that leaves the application. In particular
    the Claude backend is refused in offline mode **before** the keyring is asked for its key, so
    offline mode never puts an unlock prompt in front of the person for a request it was going to
    refuse anyway.
    """
    from ..llm.backends import MAX_MESSAGE_CHARS, AssistantError, take_turn

    text = body.message.strip()
    if not text:
        raise HTTPException(status_code=400, detail="assistant_empty_message")
    if len(text) > MAX_MESSAGE_CHARS:
        raise HTTPException(status_code=400, detail="assistant_message_too_long")
    problem = _problem(settings)
    if problem is not None:
        raise HTTPException(status_code=400, detail=problem)

    conversations, toolbox = _shared(request)
    try:
        provider, model = _provider(request, settings)
        if body.conversation_id:
            conversation = conversations.find(body.conversation_id, settings.llm_backend, model)
        else:
            conversation = conversations.start(settings.llm_backend, model)
        result = take_turn(
            provider,
            conversation,
            text,
            system=_prompt(settings, body.language, body.units),
            toolbox=toolbox,
        )
    except AssistantError as exc:
        # The message is the provider's own, in English, and may quote the request: it goes to
        # the log, which stays on this computer, and the screen gets the code.
        logger.info("the assistant could not answer (%s): %s", exc.code, exc)
        raise HTTPException(status_code=exc.status, detail=exc.code) from None

    logger.info(
        "assistant answered with %s/%s: %d tool calls, stopped %s",
        settings.llm_backend,
        model,
        len(result.steps),
        result.stop,
    )
    return ChatResponse(
        conversation_id=conversation.id,
        reply=result.reply,
        steps=[
            ChatStep(tool=s.tool, arguments=s.arguments, ok=s.ok, error=s.error)
            for s in result.steps
        ],
        stop=result.stop,
        backend=settings.llm_backend,
        model=model,
    )


@router.get("/claude-key", response_model=ClaudeKeyState)
def claude_key_state() -> ClaudeKeyState:
    """Whether a Claude key is stored. Never the key, and no way to test one but to use it."""
    stored = read(CLAUDE_API_KEY)
    return ClaudeKeyState(state=str(stored.state), stored=stored.secret is not None)


@router.put("/claude-key", response_model=ClaudeKeyState)
def remember_claude_key(body: ClaudeKeyRequest) -> ClaudeKeyState:
    """Keep the key in this computer's keyring, and nowhere else.

    There is no fallback: on a computer without a usable keyring the key cannot be kept, and the
    answer says why, rather than the key going into a file.
    """
    key = body.key.strip()
    if not key or any(character.isspace() for character in key):
        raise HTTPException(status_code=400, detail="assistant_key_malformed")
    state = remember(key, CLAUDE_API_KEY)
    code = state_code(state)
    if code is not None:
        raise HTTPException(status_code=400, detail=code)
    return ClaudeKeyState(state=str(state), stored=True)


@router.delete("/claude-key", response_model=ClaudeKeyState)
def forget_claude_key() -> ClaudeKeyState:
    state = forget(CLAUDE_API_KEY)
    code = state_code(state)
    if code is not None:
        raise HTTPException(status_code=400, detail=code)
    return ClaudeKeyState(state=str(state), stored=False)


@router.post("/claude-models", response_model=ClaudeModelsResponse)
def claude_models(request: Request, settings: SettingsDep) -> ClaudeModelsResponse:
    """The Claude models the stored key may use, so nobody has to type an identifier."""
    from ..llm.backends import AssistantError

    if settings.offline:
        raise HTTPException(status_code=400, detail="assistant_claude_offline")
    key = _claude_key()
    from ..llm.claude import list_models

    try:
        found = list_models(_http(request), key)
    except AssistantError as exc:
        logger.info("listing Claude models failed (%s): %s", exc.code, exc)
        raise HTTPException(status_code=exc.status, detail=exc.code) from None
    return ClaudeModelsResponse(models=[ClaudeModel(**model) for model in found])
