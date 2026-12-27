"""Robot keyword library that drives the FastAPI application in-process.

Requests go through ``fastapi.testclient.TestClient``, so a suite needs no free port and no
server teardown. The base URL is a loopback address because the MCP transport rejects a Host
header that is not loopback (DNS-rebinding protection), which is the behaviour we want in
production.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from open_garmin_insights.app import create_app, find_free_port
from open_garmin_insights.config import Settings
from open_garmin_insights.db import initialise

BASE_URL = "http://127.0.0.1:8777"

MCP_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}


def _redirect_application_directories() -> None:
    """Never let a suite touch the real user data directory.

    ``tests/robot/__init__.robot`` sets these for a whole run, but a single suite run
    (``robot tests/robot/api.robot``) skips it, so the guard is repeated here.
    """
    import os
    import tempfile

    for variable, suffix in (
        ("OGI_DATA_DIR", "data"),
        ("OGI_DOCUMENTS_DIR", "documents"),
        ("OGI_DOWNLOADS_DIR", "downloads"),
    ):
        if not os.environ.get(variable):
            path = Path(tempfile.gettempdir()) / f"ogi-robot-{suffix}"
            path.mkdir(parents=True, exist_ok=True)
            os.environ[variable] = str(path)


_redirect_application_directories()


class OgiApp:
    """Starts the application and reports what its endpoints answer."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._client: TestClient | None = None
        self._database: Any = None
        self._session_id: str | None = None

    # -- lifecycle ----------------------------------------------------------

    def start_application(self, language: str = "en", offline: bool = False) -> None:
        """Build the app over a fresh in-memory database and enter its lifespan."""
        self.stop_application()
        self._database = initialise(None, language)
        settings = Settings(language=language, offline=offline)
        client = TestClient(create_app(self._database, settings), base_url=BASE_URL)
        client.__enter__()
        self._client = client

    def serve_a_model_endpoint(self, shape: str = "ollama", status: int = 200) -> None:
        """Put a fake model runtime behind the application's one HTTP client.

        No network and no second process: the client is rebuilt on an ``httpx`` mock transport, so
        the request really goes through `http.py` -- and therefore through the offline guard --
        and is answered in memory.

        *shape* names one of the two answers this project measured against running runtimes
        rather than invented. ``ollama`` is the sparse one: ``{id, object, created, owned_by}``
        and nothing else. ``llama_swap`` is the rich one, with ``name``, ``description`` and a
        ``status``, one of its models ``unloaded``. ``not_a_model_list`` answers with JSON that is
        not a model list, and ``html`` with a page, which is what a web server at the wrong port
        gives back.
        """
        import httpx

        from open_garmin_insights.http import HttpClient

        bodies: dict[str, Any] = {
            "ollama": {
                "object": "list",
                "data": [
                    {
                        "id": "gemma3:4b",
                        "object": "model",
                        "created": 1730000000,
                        "owned_by": "library",
                    },
                    {
                        "id": "qwen2.5:7b",
                        "object": "model",
                        "created": 1730000001,
                        "owned_by": "library",
                    },
                ],
            },
            "llama_swap": {
                "object": "list",
                "data": [
                    {
                        "id": "bielik-4.5b-v3",
                        "name": "Bielik 4.5B v3 Instruct",
                        "description": "Polish, adapted from Qwen2.5",
                        "status": "ready",
                    },
                    {
                        "id": "gemma-4-e4b",
                        "name": "Gemma 4 E4B",
                        "description": "",
                        "status": "unloaded",
                    },
                ],
            },
            "not_a_model_list": {"models": ["gemma3:4b"]},
        }
        self._asked = []
        asked = self._asked

        def answer(request: httpx.Request) -> httpx.Response:
            asked.append(str(request.url))
            if shape == "html":
                return httpx.Response(int(status), text="<html><body>It works!</body></html>")
            if shape == "refused":
                raise httpx.ConnectError("Connection refused", request=request)
            if shape == "slow":
                raise httpx.ConnectTimeout("timed out", request=request)
            return httpx.Response(int(status), json=bodies[shape])

        app = self.client.app
        old_client = getattr(app.state, "http_client", None)
        app.state.http_client = HttpClient(
            offline=bool(old_client.offline) if old_client is not None else False,
            transport=httpx.MockTransport(answer),
        )
        if old_client is not None:
            old_client.close()

    def what_the_endpoint_was_asked(self) -> list[str]:
        """Every URL the fake runtime was asked for, so a test can check the address built."""
        return list(getattr(self, "_asked", []))

    def stop_application(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._database is not None:
            self._database.close()
            self._database = None
        self._session_id = None

    @property
    def client(self) -> TestClient:
        if self._client is None:
            raise RuntimeError("the application is not running; call 'Start Application' first")
        return self._client

    # -- HTTP ----------------------------------------------------------------

    def get_json(self, path: str) -> Any:
        """GET *path* and return the parsed body."""
        return self.client.get(path).json()

    def get_status_code(self, path: str) -> int:
        return self.client.get(path).status_code

    def get_response(self, path: str) -> dict[str, Any]:
        """GET *path* and return status and body together."""
        response = self.client.get(path)
        return {"status": response.status_code, "body": self._body(response)}

    def put_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        response = self.client.put(path, json=payload)
        return {"status": response.status_code, "body": self._body(response)}

    def post_anything(self, path: str, body: Any) -> dict[str, Any]:
        """POST *body* whatever shape it is, and report the status and the answer unparsed.

        ``post_json`` takes a mapping, which is every ordinary request. This exists for the
        bodies a client gets wrong -- a missing field, a wrong type, a body that is not an
        object at all -- because each puts something different into pydantic's ``input``.
        The text comes back unparsed on purpose, so a suite can search it for a secret.
        """
        response = self.client.post(path, json=body)
        return {"status_code": response.status_code, "text": response.text}

    def open_a_folder(self, which: str, opener: str = "record") -> dict[str, Any]:
        """Ask the application to open *which*, with the file manager replaced, and report.

        *opener* ``record`` notes the folder it was handed; ``missing`` behaves as a system with
        no file manager does. Nothing is ever shown on the machine the suite runs on.
        """
        from open_garmin_insights.folders import FolderError

        handed: list[str] = []

        def record(folder: Any) -> None:
            handed.append(str(folder))

        def missing(folder: Any) -> None:
            raise FolderError("folder_open_unavailable", "no file manager in this test")

        self.client.app.state.open_folder = record if opener == "record" else missing
        response = self.client.post(f"/api/folders/{which}/open")
        return {"status": response.status_code, "body": self._body(response), "handed": handed}

    def the_folder_the_application_writes(self, which: str) -> str:
        """Where backups or exports go, as the configuration says, for a suite to compare."""
        from open_garmin_insights.config import exports_dir

        if which == "exports":
            return str(exports_dir())
        return str(self.client.app.state.settings.resolved_backup_dir)

    def post_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        response = self.client.post(path, json=payload)
        return {"status": response.status_code, "body": self._body(response)}

    def upload_activity_files(self, *names: str) -> dict[str, Any]:
        """POST activity files to the real endpoint, built in memory by ``fit_fixtures``.

        A name ending in ``.zip`` is an archive holding one activity; anything else is a bare
        activity file. The bytes are generated per name, so two different names are two different
        activities and the same name twice is the same one -- which is what the duplicate rule
        needs to be tested against.
        """
        import datetime as dt

        import fit_fixtures

        parts = []
        for index, name in enumerate(names):
            # `time_created` and `file_number` are what the importer reads as the file's own
            # identity, and a different `start` alone does **not** change it: two fixtures a day
            # apart came back with one activity id and the second was called a duplicate.
            # Measured, not assumed, which is why all three move together here.
            moved = fit_fixtures.DEFAULT_START + dt.timedelta(days=index)
            activity = fit_fixtures.build_activity(
                start=moved, time_created=moved, file_number=index
            )
            payload = (
                fit_fixtures.build_zip([(name.replace(".zip", ".fit"), activity)])
                if name.endswith(".zip")
                else activity
            )
            parts.append(("files", (name, payload, "application/octet-stream")))
        response = self.client.post("/api/activities/import", files=parts)
        return {"status": response.status_code, "body": self._body(response)}

    def upload_one_file_twice(self, name: str = "same.fit") -> list[dict[str, Any]]:
        """The same bytes uploaded in two separate requests, which must not store two activities."""
        import fit_fixtures

        activity = fit_fixtures.build_activity()
        answers = []
        for _ in range(2):
            response = self.client.post(
                "/api/activities/import",
                files=[("files", (name, activity, "application/octet-stream"))],
            )
            answers.append(self._body(response))
        return answers

    def files_in_the_exports_folder(self) -> list[str]:
        """What is in the exports folder the running application writes to.

        Read through the application's own configuration rather than a path spelled out here,
        so a test cannot pass while the application writes somewhere else entirely.
        """
        from open_garmin_insights.config import exports_dir

        folder = exports_dir()
        if not folder.is_dir():
            return []
        return sorted(entry.name for entry in folder.iterdir() if entry.is_file())

    @staticmethod
    def _body(response: Any) -> Any:
        try:
            return response.json()
        except ValueError:
            return response.text

    def find_external_urls_in(self, path: str) -> list[str]:
        """Absolute http(s) URLs appearing in the body served at *path*.

        Nothing may be loaded from a CDN, and a page the browser fetches is the
        browser's own request, which the offline guard in http.py cannot stop.
        So the check is on what is served, not on what the server fetches.
        """
        response = self.client.get(path)
        if response.status_code >= 400:
            return []
        body = response.text
        return sorted(set(re.findall(r"https?://[^\s\"'<>)]+", body)))

    def get_openapi_paths(self) -> list[str]:
        return sorted(self.client.get("/api/openapi.json").json()["paths"])

    def activity_routes_in_source_order(self) -> list[str]:
        """The paths `api/activities.py` declares, in the order the file declares them.

        Read from the source rather than from the running application. The OpenAPI document is
        sorted, so it cannot answer a question about order at all -- `/api/activities/imports`
        sorts before `/api/activities/{activity_id}` whatever the declaration order, because
        `i` sorts before `{`. The router's own table is no better here: FastAPI holds an
        included router as one object that does not expose the routes inside it, so walking the
        application finds no activity route at all. The file is where the order is decided and
        the file is what this reads.
        """
        import re

        source = (
            Path(__file__).resolve().parents[2]
            / "src"
            / "open_garmin_insights"
            / "api"
            / "activities.py"
        ).read_text(encoding="utf-8")
        return re.findall(r'@router\.\w+\(\s*"([^"]+)"', source)

    # -- the codes the backend returns, and the sentences waiting for them ----

    def error_codes_the_backend_can_return(self) -> list[str]:
        """Every error code in the backend's own source, read from the source.

        Not from a list kept by hand: a list kept by hand goes stale the moment someone adds a
        failure, which is exactly when the sentence is missing.
        """
        codes: set[str] = set()
        for source in (Path(__file__).resolve().parents[2] / "src" / "open_garmin_insights").rglob(
            "*.py"
        ):
            text = source.read_text(encoding="utf-8")
            codes |= set(re.findall(r'detail="([a-z_]+)"', text))
            codes |= set(
                re.findall(r'(?:BackupError|CryptoError|PhotoError)\(\s*\n?\s*"([a-z_]+)"', text)
            )
        # Searching the source cannot find a code that reaches `detail=` through a variable, and
        # the password endpoints hand it one. The schedule and model discovery declare their own
        # for the same reason, so those are read rather than guessed at.
        from open_garmin_insights.analytics import WEIGHT_CODES
        from open_garmin_insights.analytics.charts import CHART_CODES
        from open_garmin_insights.analytics.classify import CLASSIFY_CODES
        from open_garmin_insights.analytics.fasting import FASTING_CODES
        from open_garmin_insights.analytics.progress import PROGRESS_CODES
        from open_garmin_insights.folders import FOLDER_CODES
        from open_garmin_insights.garmin import SYNC_CODES, WATCH_CODES
        from open_garmin_insights.guard import GUARD_CODES
        from open_garmin_insights.jobs import JOB_CODES
        from open_garmin_insights.llm import DISCOVERY_CODES
        from open_garmin_insights.llm.backends import ASSISTANT_CODES
        from open_garmin_insights.llm.photo import PHOTO_CODES
        from open_garmin_insights.nutrition import DIARY_CODES, OFF_CODES
        from open_garmin_insights.nutrition.off_import import CATALOGUE_CODES
        from open_garmin_insights.schedule import STATUS_CODES
        from open_garmin_insights.tiles import TILE_CODES

        return sorted(
            codes
            | set(JOB_CODES)
            | set(GUARD_CODES)
            | set(FOLDER_CODES)
            | set(CATALOGUE_CODES)
            | set(STATUS_CODES)
            | set(DISCOVERY_CODES)
            | set(ASSISTANT_CODES)
            | set(PHOTO_CODES)
            | set(DIARY_CODES)
            | set(OFF_CODES)
            | set(WEIGHT_CODES)
            | set(CHART_CODES)
            | set(CLASSIFY_CODES)
            | set(PROGRESS_CODES)
            | set(WATCH_CODES)
            | set(SYNC_CODES)
            | set(TILE_CODES)
            | set(FASTING_CODES)
        )

    def import_reason_codes_in_the_source(self) -> list[str]:
        """Every reason the importer writes into ``import_log.detail``, read from its source.

        The column holds two different things: a code this application chose, which the
        interface has a sentence for in each language, and the words of a library that failed,
        which are shown as they came. Only the first kind is collected here, by shape -- a bare
        lowercase identifier passed to ``FileOutcome`` or raised with
        ``UnsupportedFitFileError`` -- so an f-string carrying an exception is left out exactly
        as it should be.
        """
        source = (
            Path(__file__).resolve().parents[2]
            / "src"
            / "open_garmin_insights"
            / "garmin"
            / "fit_import.py"
        ).read_text(encoding="utf-8")
        codes = set(re.findall(r'FileOutcome\([^)]*?,\s*"[a-z]+",\s*"([a-z_]+)"', source))
        codes |= set(re.findall(r'UnsupportedFitFileError\(\s*\n?\s*"([a-z_]+)"', source))
        # Garmin sync files its own reason through a constant, and so does a duplicate upload
        # that filled in sets or lengths, so those are read by name.
        from open_garmin_insights.garmin.fit_import import FILLED_IN
        from open_garmin_insights.garmin.sync import NO_ORIGINAL_FILE

        codes.add(NO_ORIGINAL_FILE)
        codes.add(FILLED_IN)
        return sorted(codes)

    def import_reason_codes_the_interface_translates(self) -> list[str]:
        """The codes the interface holds a sentence for, read from ``lib/importReasons.ts``.

        Read rather than listed here for the same reason as everywhere else in this file: a
        list kept by hand agrees with the code until the day somebody adds a failure, which is
        the one day it matters.
        """
        source = (
            Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "importReasons.ts"
        ).read_text(encoding="utf-8")
        block = re.search(r"const REASONS = new Set\(\[(.*?)\]\)", source, re.S)
        if block is None:
            return []
        return sorted(re.findall(r"'([a-z_]+)'", block.group(1)))

    def import_reasons_without_a_sentence(self, language: str) -> list[str]:
        """Codes the importer writes that this language has no sentence for.

        Key parity between the two dictionaries cannot find these: a code missing from both is
        missing from neither relative to the other, and ``t()`` answers a missing key with the
        key itself, so the screen would read ``data.reason.no_start_time``.
        """
        import json

        words = json.loads(
            (
                Path(__file__).resolve().parents[2]
                / "frontend"
                / "src"
                / "lib"
                / "i18n"
                / f"{language}.json"
            ).read_text(encoding="utf-8")
        )
        have = words.get("data", {}).get("reason", {})
        return [code for code in self.import_reason_codes_in_the_source() if code not in have]

    def catalogue_refusal_reasons(self) -> dict[str, list[str]]:
        """The reasons a catalogue row is skipped, as each of the three places spells them.

        ``declared`` is ``off_import.REASONS``, which the tally is built from; ``written`` the
        literals the SQL assigns, read from the source; ``shown`` the list
        ``CataloguePanel.svelte`` prints a line for. A fifth reason added to the SQL and to
        nothing else would be counted in no tally and shown on no screen.
        """
        from open_garmin_insights.nutrition import off_import

        root = Path(__file__).resolve().parents[2]
        source = root / "src" / "open_garmin_insights" / "nutrition" / "off_import.py"
        importer = source.read_text(encoding="utf-8")
        panel = (root / "frontend" / "src" / "routes" / "CataloguePanel.svelte").read_text(
            encoding="utf-8"
        )
        block = re.search(r"const REASONS = \[(.*?)\] as const", panel, re.S)
        return {
            "declared": sorted(off_import.REASONS),
            "written": sorted(set(re.findall(r"THEN '([a-z_]+)'", importer))),
            "shown": sorted(re.findall(r"'([a-z_]+)'", block.group(1))) if block else [],
        }

    def catalogue_reasons_without_a_sentence(self, language: str) -> list[str]:
        import json

        words = json.loads(
            (
                Path(__file__).resolve().parents[2]
                / "frontend"
                / "src"
                / "lib"
                / "i18n"
                / f"{language}.json"
            ).read_text(encoding="utf-8")
        )
        have = words.get("data", {}).get("catalogue", {}).get("reason", {})
        return [code for code in self.catalogue_refusal_reasons()["declared"] if code not in have]

    def schedule_status_codes_in_the_source(self) -> list[str]:
        """The codes `schedule.py` assigns as literals, so the declared set can be checked.

        `STATUS_CODES` is kept by hand, which is the thing this library's other keyword warns
        against. This closes the loop from the other side: a literal added to the source and
        forgotten here shows up as a difference, and the codes that never appear as literals are
        the ones the declaration exists for.
        """
        source = (
            Path(__file__).resolve().parents[2] / "src" / "open_garmin_insights" / "schedule.py"
        )
        text = source.read_text(encoding="utf-8")
        return sorted(set(re.findall(r'status\.code = "([a-z_]+)"', text)))

    def discovery_codes_in_the_source(self) -> list[str]:
        """The codes `llm/discovery.py` raises as literals, so the declared set can be checked.

        The other half of the same loop the schedule's two keywords close: `DISCOVERY_CODES` is
        kept by hand, so a code raised in the source and forgotten there shows up as a difference.
        """
        source = (
            Path(__file__).resolve().parents[2]
            / "src"
            / "open_garmin_insights"
            / "llm"
            / "discovery.py"
        )
        text = source.read_text(encoding="utf-8")
        return sorted(set(re.findall(r'DiscoveryError\(\s*\n?\s*"([a-z_]+)"', text)))

    def diary_codes_in_the_source(self) -> list[str]:
        """The codes `nutrition/diary.py` raises as literals.

        The same loop the schedule's and discovery's pairs close, for the same reason: the set
        beside them is kept by hand, so a code raised and not declared must show up somewhere.
        """
        source = (
            Path(__file__).resolve().parents[2]
            / "src"
            / "open_garmin_insights"
            / "nutrition"
            / "diary.py"
        )
        text = source.read_text(encoding="utf-8")
        return sorted(set(re.findall(r'DiaryError\(\s*\n?\s*"([a-z_]+)"', text)))

    def diary_codes_declared(self) -> list[str]:
        """What `nutrition/diary.py` says it can fail with."""
        from open_garmin_insights.nutrition import DIARY_CODES

        return sorted(DIARY_CODES)

    def discovery_codes_declared(self) -> list[str]:
        """What `llm/discovery.py` says it can fail with."""
        from open_garmin_insights.llm import DISCOVERY_CODES

        return sorted(DISCOVERY_CODES)

    def schedule_status_codes_declared(self) -> list[str]:
        """What `schedule.py` says it can report."""
        from open_garmin_insights.schedule import STATUS_CODES

        return sorted(STATUS_CODES)

    def error_codes_without_a_sentence(self, language: str) -> list[str]:
        """Codes the backend can return that the given language has no sentence for.

        **Comparing the two translation files with each other cannot find this.** A code missing
        from both is missing from neither relative to the other, so key parity passes and the
        user is shown the literal key - ``t()`` returns the key when it finds nothing. This reads
        the codes from the backend instead, which is the only side that knows them all.
        """
        import json

        root = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "i18n"
        sentences = json.loads((root / f"{language}.json").read_text(encoding="utf-8"))["error"]
        return [code for code in self.error_codes_the_backend_can_return() if code not in sentences]

    def the_two_minimum_password_lengths(self) -> dict[str, int]:
        """What the backend enforces and what the interface tells the user, as two numbers.

        `password.ts` carries its own copy of the minimum, deliberately: it is a constant of the
        file format rather than a setting, and a round trip to learn it would leave the field
        unable to say anything until the server answered. A copy that drifts is a field that
        accepts a password the server then refuses, so the two are compared here instead.
        """
        import re

        from open_garmin_insights.crypto import MIN_PASSWORD_LENGTH

        source = (
            Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "password.ts"
        ).read_text(encoding="utf-8")
        found = re.search(r"export const MIN_PASSWORD = (\d+)", source)
        return {
            "backend": int(MIN_PASSWORD_LENGTH),
            "frontend": int(found.group(1)) if found else -1,
        }

    def schedule_states_without_a_sentence(self, language: str) -> list[str]:
        """Schedule states the given language has no sentence for.

        The states are read from the enum, not listed here. A state is what the Data screen puts
        on screen in place of a number, so one without a sentence shows the user
        ``data.scheduleState.holding`` -- `t()` returns the key when it finds nothing, so the
        failure is silent in both languages at once and key parity cannot see it.
        """
        import json

        from open_garmin_insights.schedule import ScheduleState

        root = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "i18n"
        data = json.loads((root / f"{language}.json").read_text(encoding="utf-8"))["data"]
        sentences = data.get("scheduleState", {})
        return [str(state) for state in ScheduleState if str(state) not in sentences]

    def sentences_that_repeat_another(self, language: str) -> list[str]:
        """Error sentences that are word-for-word another error's.

        Two different failures must read as two different sentences: "wrong password" and
        "this file has been damaged" send a user to different places, and one wording for both
        would send them to the wrong one.
        """
        import json
        from collections import defaultdict

        root = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "i18n"
        sentences = json.loads((root / f"{language}.json").read_text(encoding="utf-8"))["error"]
        by_text: dict[str, list[str]] = defaultdict(list)
        for code, text in sentences.items():
            by_text[text].append(code)
        return sorted(", ".join(sorted(codes)) for codes in by_text.values() if len(codes) > 1)

    # -- MCP -----------------------------------------------------------------

    def mcp_initialize(self, path: str = "/mcp") -> dict[str, Any]:
        """Perform the MCP ``initialize`` handshake over streamable HTTP.

        Returns status, the parsed JSON-RPC result and the redirect chain, so the suite can assert
        on the protocol answer rather than on a helper's opinion of it.
        """
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "robot", "version": "1"},
            },
        }
        response = self.client.post(path, json=request, headers=MCP_HEADERS)
        self._session_id = response.headers.get("mcp-session-id")
        return {
            "status": response.status_code,
            "session_id": self._session_id or "",
            "redirects": [h.status_code for h in response.history],
            "result": self._parse_sse_result(response.text),
        }

    def mcp_list_tools(self) -> dict[str, Any]:
        """List tools on the session opened by 'Mcp Initialize'."""
        if not self._session_id:
            raise RuntimeError("call 'Mcp Initialize' first")
        headers = dict(MCP_HEADERS)
        headers["mcp-session-id"] = self._session_id
        headers["MCP-Protocol-Version"] = "2025-06-18"
        self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            headers=headers,
        )
        response = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            headers=headers,
        )
        result = self._parse_sse_result(response.text)
        tools = result.get("tools", []) if isinstance(result, dict) else []
        return {
            "status": response.status_code,
            "tool_names": sorted(t.get("name", "") for t in tools),
        }

    def mcp_initialize_with_host(self, host: str) -> dict[str, Any]:
        """Send the handshake with a Host header that is not loopback, through the whole app.

        The application's own guard answers first (ADR 0029); `Mcp Alone With Host` shows the
        SDK's protection is still there behind it.
        """
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "robot", "version": "1"},
            },
        }
        headers = dict(MCP_HEADERS)
        headers["Host"] = host
        response = self.client.post("/mcp", json=request, headers=headers)
        return {"status": response.status_code, "body": response.text[:200]}

    def mcp_alone_with_host(self, host: str) -> dict[str, Any]:
        """The MCP sub-application on its own, without the application's guard in front of it.

        So that the SDK's DNS-rebinding protection is tested by itself: with the guard in front,
        a foreign Host never reaches it, and a regression in how the SDK is mounted would pass
        unnoticed until the guard were removed.
        """
        from open_garmin_insights.config import HOST
        from open_garmin_insights.mcp_server import create_mcp_server

        assert self._database is not None, "start the application first"
        server = create_mcp_server(self._database, lambda: self.client.app.state)
        alone = server.streamable_http_app(streamable_http_path="/", host=HOST)
        headers = dict(MCP_HEADERS)
        headers["Host"] = host
        with TestClient(alone, base_url=BASE_URL) as client:
            response = client.post(
                "/", json={"jsonrpc": "2.0", "id": 1, "method": "ping"}, headers=headers
            )
        return {"status": response.status_code, "body": response.text[:200]}

    def request_with_headers(
        self, method: str, path: str, headers: dict[str, str] | None = None, body: Any = None
    ) -> dict[str, Any]:
        """Send *method* to *path* with exactly the extra *headers* given, as a browser would.

        TestClient sends neither ``Origin`` nor ``Sec-Fetch-Site``, so without this no API test
        meets the guard's second and third checks at all.
        """
        response = self.client.request(method, path, headers=headers or {}, json=body)
        try:
            parsed: Any = response.json()
        except ValueError:
            parsed = response.text[:200]
        return {"status": response.status_code, "body": parsed}

    @staticmethod
    def _parse_sse_result(text: str) -> dict[str, Any]:
        """Pull the JSON-RPC ``result`` out of a text/event-stream body."""
        import json

        for line in text.splitlines():
            if line.startswith("data:"):
                try:
                    message = json.loads(line[5:].strip())
                except json.JSONDecodeError:
                    continue
                if isinstance(message, dict) and "result" in message:
                    return message["result"]
        return {}

    # -- helpers -------------------------------------------------------------

    def find_a_free_port(self, preferred: int = 8777) -> int:
        return find_free_port(preferred)

    def occupy_port_and_find_next(self, preferred: int = 8899) -> dict[str, int]:
        """Bind *preferred*, then ask for a free port, to prove the fallback works."""
        import socket

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as held:
            held.bind(("127.0.0.1", preferred))
            held.listen(1)
            chosen = find_free_port(preferred)
        return {"held": preferred, "chosen": chosen}
