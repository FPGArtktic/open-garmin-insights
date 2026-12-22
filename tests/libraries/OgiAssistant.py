"""Robot keyword library for the built-in assistant, against scripted model endpoints.

Nothing here asserts. Every keyword returns plain data and the ``.robot`` suite decides what it
means.

No model is reached. Both SDKs are given the application's own guarded client, built by
``HttpClient.sdk_client``, and that client is given an ``httpx2.MockTransport`` that answers from a
script. The fake therefore sits **behind** the offline guard, exactly where the network would be:
a request the guard refuses never reaches it, which is what the offline tests count.

The keyring is the suite's own file-backed one (``ogi_test_keyring``), selected in-process, so no
test ever writes an API key into the developer's real wallet.
"""

from __future__ import annotations

import io
import json
import logging
import os
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import keyring
import ogi_test_keyring
from fastapi.testclient import TestClient
from OgiApp import BASE_URL  # also redirects the application's directories
from sample_rows import seed_one_row_in_every_table

from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings, data_dir, documents_dir
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.http import HttpClient

LOCAL = "http://127.0.0.1:11434"

#: Variables the SDKs would read on their own. Cleared around every test, and set only by the
#: tests that show the application ignores them.
SDK_VARIABLES = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_PROFILE",
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
)


class _Records(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.INFO)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(self.format(record))


class OgiAssistant:
    """An application with seeded rows, a scripted endpoint behind its guard, and a keyring."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None
        self._claude: list[dict[str, Any]] = []
        self._local: list[dict[str, Any]] = []
        self._requests: list[dict[str, Any]] = []
        self._redirect_to: str | None = None
        self._records = _Records()
        self._saved_environment: dict[str, str | None] = {}
        self._previous_keyring: Any = None
        self._keyring_file: Path | None = None

    # -- lifecycle -----------------------------------------------------

    def start_the_assistant_application(
        self,
        backend: str = "none",
        model: str = "",
        offline: Any = False,
        extra_instructions: str = "",
    ) -> None:
        self.stop_the_assistant_application()
        for name in (*SDK_VARIABLES, "OGI_TEST_KEYRING_FILE"):
            self._saved_environment[name] = os.environ.pop(name, None)
        # A keyring of this test's own, empty at the start, outside the folders the "where could
        # the key have gone" test searches, so the one place the key belongs is not a finding.
        self._keyring_file = (
            Path(tempfile.gettempdir()) / f"ogi-assistant-keyring-{os.getpid()}.json"
        )
        self._keyring_file.unlink(missing_ok=True)
        os.environ["OGI_TEST_KEYRING_FILE"] = str(self._keyring_file)
        self._previous_keyring = keyring.get_keyring()
        keyring.set_keyring(ogi_test_keyring.Keyring())

        self._database = initialise(None, "en")
        seed_one_row_in_every_table(self._database)
        settings = Settings(
            language="en",
            offline=bool(offline),
            llm_backend=backend,  # type: ignore[arg-type]
            llm_base_url=LOCAL if backend == "openai_compatible" else "",
            llm_model=model if backend == "openai_compatible" else "",
            claude_model=model if backend == "claude" else "",
            llm_extra_instructions=extra_instructions,
        )
        app = create_app(self._database, settings)
        client = TestClient(app, base_url=BASE_URL)
        client.__enter__()
        self._client = client
        self.use_a_guarded_client(offline)
        logging.getLogger().addHandler(self._records)

    def use_a_guarded_client(self, offline: Any) -> None:
        """Replace the application's HTTP client with one whose SDK clients reach the script."""
        assert self._client is not None, "start the application first"
        self._client.app.state.http_client = HttpClient(
            offline=bool(offline), sdk_transport=httpx2.MockTransport(self._answer)
        )

    def stop_the_assistant_application(self) -> None:
        logging.getLogger().removeHandler(self._records)
        if self._previous_keyring is not None:
            keyring.set_keyring(self._previous_keyring)
            self._previous_keyring = None
        if self._keyring_file is not None:
            self._keyring_file.unlink(missing_ok=True)
            self._keyring_file = None
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._database is not None:
            self._database.close()
            self._database = None
        for name, value in self._saved_environment.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        self._saved_environment = {}
        self._claude, self._local, self._requests = [], [], []
        self._redirect_to = None

    def set_environment_variable(self, name: str, value: str) -> None:
        """Set one of the SDKs' own variables for this test; restored when the test ends."""
        self._saved_environment.setdefault(name, os.environ.get(name))
        os.environ[name] = value

    # -- the script ----------------------------------------------------

    def claude_will_answer(
        self,
        text: str = "",
        tool: str = "",
        arguments: Any = None,
        stop: str = "",
        thinking: str = "",
        second_tool: str = "",
        second_arguments: Any = None,
    ) -> None:
        content: list[dict[str, Any]] = []
        if thinking:
            content.append({"type": "thinking", "thinking": "", "signature": thinking})
        if text:
            content.append({"type": "text", "text": text})
        for index, (name, args) in enumerate(((tool, arguments), (second_tool, second_arguments))):
            if name:
                content.append(
                    {
                        "type": "tool_use",
                        "id": f"toolu_{len(self._claude)}_{index}",
                        "name": name,
                        "input": args if args is not None else {},
                    }
                )
        reason = stop or ("tool_use" if tool else "end_turn")
        self._claude.append(
            {
                "status": 200,
                "json": {
                    "id": f"msg_{len(self._claude)}",
                    "type": "message",
                    "role": "assistant",
                    "model": "scripted",
                    "content": content,
                    "stop_reason": reason,
                    "stop_sequence": None,
                    "usage": {"input_tokens": 1, "output_tokens": 1},
                },
            }
        )

    def claude_will_fail_with(self, status: int, kind: str, message: str = "scripted") -> None:
        failure = {
            "status": int(status),
            "json": {"type": "error", "error": {"type": kind, "message": message}},
        }
        # The SDK retries 429 and 5xx; every attempt gets the same answer, without waiting.
        for _ in range(3):
            self._claude.append(failure)

    def local_model_will_answer(
        self,
        text: str = "",
        tool: str = "",
        arguments_json: str = "{}",
        finish: str = "",
        second_tool: str = "",
        second_arguments_json: str = "{}",
    ) -> None:
        calls = [
            {
                "id": f"call_{len(self._local)}_{index}",
                "type": "function",
                "function": {"name": name, "arguments": args},
            }
            for index, (name, args) in enumerate(
                ((tool, arguments_json), (second_tool, second_arguments_json))
            )
            if name
        ]
        message: dict[str, Any] = {"role": "assistant", "content": text or None}
        if calls:
            message["tool_calls"] = calls
        self._local.append(
            {
                "status": 200,
                "json": {
                    "id": f"chat_{len(self._local)}",
                    "object": "chat.completion",
                    "created": 0,
                    "model": "scripted",
                    "choices": [
                        {
                            "index": 0,
                            "message": message,
                            "finish_reason": finish or ("tool_calls" if calls else "stop"),
                        }
                    ],
                },
            }
        )

    def local_model_will_fail_with(self, status: int) -> None:
        self._local.append({"status": int(status), "json": {"error": {"message": "scripted"}}})

    def the_local_endpoint_will_redirect_to(self, url: str) -> None:
        self._redirect_to = url

    def _answer(self, request: httpx2.Request) -> httpx2.Response:
        body: Any = None
        if request.content:
            try:
                body = json.loads(request.content)
            except ValueError:
                body = None
        self._requests.append(
            {
                "host": request.url.host,
                "port": request.url.port,
                "path": request.url.path,
                "body": body,
                "credentials": " ".join(
                    request.headers.get(name, "") for name in ("authorization", "x-api-key")
                ).strip(),
            }
        )
        if request.url.host == "api.anthropic.com":
            if request.url.path == "/v1/models":
                return httpx2.Response(
                    200,
                    json={
                        "data": [
                            {
                                "type": "model",
                                "id": "claude-scripted-1",
                                "display_name": "Scripted One",
                                "created_at": "2026-01-01T00:00:00Z",
                            }
                        ],
                        "has_more": False,
                        "first_id": "claude-scripted-1",
                        "last_id": "claude-scripted-1",
                    },
                )
            queue = self._claude
        elif request.url.host == "127.0.0.1":
            if self._redirect_to:
                return httpx2.Response(307, headers={"location": self._redirect_to})
            queue = self._local
        else:
            return httpx2.Response(599, json={"error": "the script has no such host"})
        if not queue:
            return httpx2.Response(500, json={"error": {"message": "the script ran out"}})
        answer = queue.pop(0)
        return httpx2.Response(
            answer["status"], json=answer["json"], headers={"retry-after-ms": "1"}
        )

    # -- asking --------------------------------------------------------

    def ask_the_assistant(
        self,
        message: str,
        conversation_id: str = "",
        language: str = "",
        units: str = "",
    ) -> dict[str, Any]:
        assert self._client is not None, "start the application first"
        payload: dict[str, Any] = {"message": message}
        if conversation_id:
            payload["conversation_id"] = conversation_id
        if language:
            payload["language"] = language
        if units:
            payload["units"] = units
        answer = self._client.post("/api/assistant/chat", json=payload)
        return {"status": answer.status_code, "body": answer.json()}

    def call_the_api(self, method: str, path: str, body: Any = None) -> dict[str, Any]:
        assert self._client is not None, "start the application first"
        answer = self._client.request(method.upper(), path, json=body)
        try:
            parsed = answer.json()
        except ValueError:
            parsed = answer.text
        return {"status": answer.status_code, "body": parsed, "text": answer.text}

    def requests_sent(self) -> list[dict[str, Any]]:
        return list(self._requests)

    def tool_names_the_server_declares(self) -> list[str]:
        from open_garmin_insights.mcp_server import TOOL_NAMES

        return sorted(TOOL_NAMES)

    # -- where a key could have gone -------------------------------------

    def files_that_contain(self, marker: str) -> list[str]:
        """Every file under the data and documents folders holding *marker*, archives opened."""
        needle = marker.encode("utf-8")
        found: list[str] = []
        for root in (data_dir(), documents_dir()):
            for path in Path(root).rglob("*"):
                if not path.is_file():
                    continue
                try:
                    content = path.read_bytes()
                except OSError:
                    continue
                if needle in content:
                    found.append(str(path))
                if zipfile.is_zipfile(io.BytesIO(content)):
                    with zipfile.ZipFile(io.BytesIO(content)) as archive:
                        for member in archive.namelist():
                            if needle in archive.read(member):
                                found.append(f"{path}!{member}")
        return found

    def log_lines_that_contain(self, marker: str) -> list[str]:
        return [line for line in self._records.lines if marker in line]

    def log_lines(self) -> int:
        return len(self._records.lines)

    def modules_loaded_at_start_up(self) -> dict[str, Any]:
        """In a fresh interpreter, build the application and say which SDKs got imported."""
        import subprocess
        import sys

        program = (
            "import json, sys\n"
            "from open_garmin_insights.app import create_app\n"
            "from open_garmin_insights.db import initialise\n"
            "from open_garmin_insights.config import Settings\n"
            "create_app(initialise(None, 'en'), Settings())\n"
            "print(json.dumps({name: name in sys.modules for name in ('anthropic', 'openai')}))\n"
        )
        done = subprocess.run(
            [sys.executable, "-c", program],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if done.returncode != 0:
            return {"error": done.stderr[-2000:]}
        return json.loads(done.stdout.strip().splitlines()[-1])

    def assistant_codes_in_the_source(self) -> list[str]:
        """Every code the assistant's modules raise as a literal."""
        import re

        package = Path(__file__).resolve().parents[2] / "src" / "open_garmin_insights"
        codes: set[str] = set()
        for path in (
            package / "llm" / "backends.py",
            package / "llm" / "claude.py",
            package / "llm" / "local.py",
            package / "llm" / "toolbox.py",
            package / "api" / "assistant.py",
        ):
            text = path.read_text(encoding="utf-8")
            codes |= set(re.findall(r'AssistantError\(\s*\n?\s*"([a-z_]+)"', text))
            codes |= set(re.findall(r'detail="([a-z_]+)"', text))
        return sorted(codes)

    def assistant_codes_declared(self) -> list[str]:
        from open_garmin_insights.llm import DISCOVERY_CODES
        from open_garmin_insights.llm.backends import ASSISTANT_CODES
        from open_garmin_insights.secret_store import KeyringState, state_code

        keyring_codes = {state_code(state) for state in KeyringState} - {None}
        return sorted(set(ASSISTANT_CODES) | set(DISCOVERY_CODES) | keyring_codes)
