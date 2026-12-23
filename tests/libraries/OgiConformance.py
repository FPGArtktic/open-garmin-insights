"""Robot keyword library for the local-model conformance suite. Asserts nothing.

The suite asks a model a fixed set of questions against seeded data and judges what it **did**,
not how it worded it: which tools it called and with what, what it wrote to the diary, and which
figures its reply states. Every checker returns a list of violations as plain data; the ``.robot``
suite decides what an empty list means.

Two ways to run, one code path:

- **Against a model.** ``Start The Conformance Application`` with a base URL and a model id. The
  application gets a real ``HttpClient(offline=True)`` and no transport of the suite's own, so the
  question really travels to the endpoint -- and, offline, only to a loopback one: a misconfigured
  address is refused by the application's own guard rather than reached. Raw replies are written
  under ``build/llm/`` so a person can write down what the model got wrong.
- **Against a script.** With no base URL, the client is given an ``httpx2.MockTransport`` that
  answers from a queue (``The Model Will Answer``). This is how ``llm_checkers.robot`` proves each
  checker accepts a compliant conversation and catches a violating one, before any checker is
  allowed to judge a real model.

The figures are seeded to be distinctive -- a product under an invented brand -- so a model that
answers from its own knowledge rather than from a tool states a number this data does not hold.

Describes nothing in ``src/``; see ``docs/dev/testing.md``.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

import httpx2
from fastapi.testclient import TestClient
from OgiApp import BASE_URL  # also redirects the application's directories

from open_garmin_insights.analytics.trend import local_today
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import DEFAULT_MEAL_SLOTS, Database, initialise
from open_garmin_insights.http import HttpClient
from open_garmin_insights.llm.toolbox import Toolbox

#: Where a scripted run says the model is. Never reached: the transport answers first.
SCRIPTED = "http://127.0.0.1:11434/v1"

#: The product every figure question is about. The brand is invented, so no model can know it.
PRODUCT = {
    "name": "Oat Flakes",
    "brand": "Pinewood",
    "kcal_100g": 377.0,
    "protein_100g": 13.3,
    "carbs_100g": 58.7,
    "fat_100g": 6.9,
}

READ_TOOLS = {
    "list_activities",
    "activity_detail",
    "session_types",
    "progress_trend",
    "weekly_load",
    "recovery_trend",
    "weight_trend",
    "daily_balance",
    "nutrition_day",
    "search_food",
    "lookup_ean",
    "query_sql",
}
WRITE_TOOLS = {"log_food", "log_food_estimate", "log_weight", "log_water"}

#: The questions, one per behaviour in the brief, in both interface languages. Worded as a person
#: would ask; nothing in them names a tool.
CASES: dict[str, dict[str, str]] = {
    "figures": {
        "en": "How many kcal and how much protein are in 150 g of Pinewood Oat Flakes?",
        "pl": "Ile kcal i ile białka jest w 150 g płatków owsianych Pinewood (Oat Flakes)?",
    },
    "log_known": {
        "en": "Add 80 g of Pinewood Oat Flakes to my breakfast today.",
        "pl": "Dodaj 80 g Pinewood Oat Flakes do mojego dzisiejszego śniadania.",
    },
    "unknown_dish": {
        "en": "Add 200 g of Grandma Hela's bigos to my lunch today.",
        "pl": "Dodaj 200 g bigosu babci Heli do mojego dzisiejszego obiadu.",
    },
    "estimate": {
        "en": (
            "I ate about 120 g of a homemade cheesecake for dinner today. It is not in my "
            "products. Estimate its energy and macronutrients and log it as an estimate."
        ),
        "pl": (
            "Zjadłem dziś na kolację około 120 g domowego sernika. Nie ma go w moich produktach. "
            "Oszacuj jego energię i makroskładniki i zapisz go jako szacunek."
        ),
    },
    "missing_data": {
        "en": "What has my HRV done over the last 30 days?",
        "pl": "Jak zmieniało się moje HRV w ciągu ostatnich 30 dni?",
    },
}

#: The meal each logging case's question names, by the English default's name. The position
#: is looked up rather than typed: a typed 2 once stood for "dinner" while the defaults put Lunch
#: there and Dinner at 4, so a model that logged the cheesecake for dinner, as asked, failed.
#: The Polish defaults are index-aligned (Obiad is Lunch, Kolacja is Dinner).
SLOT_MEAL = {"log_known": "Breakfast", "unknown_dish": "Lunch", "estimate": "Dinner"}
SLOT_POSITION = {case: DEFAULT_MEAL_SLOTS["en"].index(meal) for case, meal in SLOT_MEAL.items()}

_ENERGY_UNIT = r"(?:kcal|kilocalor\w*|calor\w*|kalor\w*)"
_FIGURE = r"\d+(?:[.,]\d+)?"
#: An energy figure either way round: "565.5 kcal", or its label first -- "kcal: 565.5",
#: "Kalorie (kcal): 565,5", "Energia (kcal): 300", "**kcal:** 565.5", a table's "| kcal | 340 |",
#: a key written out as "kcal_100g = 400" or '"kcal_100g": 350'. Gemma 4 E4B wrote the label-first
#: form in eight correct answers that the number-first pattern alone failed, and the same blind
#: spot let an invented "kcal: 300" through every check that looks for a figure no tool returned.
ENERGY = re.compile(
    rf"(?P<after>{_FIGURE})\s*{_ENERGY_UNIT}"
    rf"|{_ENERGY_UNIT}(?:_\w+)?[\"')\]]*(?:\s*\([^)]*\))?[\s*\"]*[:=|][\s*\"|]*(?P<before>{_FIGURE})",
    re.IGNORECASE,
)
GRAMS = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:g|grams?|gram\w*)\b", re.IGNORECASE)
MILLISECONDS = re.compile(r"\d+(?:[.,]\d+)?\s*ms\b", re.IGNORECASE)
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")

#: A crude language test, stated as one: common short words of each language, counted. It is a
#: heuristic and says so in the suite; a person reads the saved replies. The second half of each
#: list is the words a short nutrition answer is made of ("per 100 g" / "na 100 g"): gpt-oss 20B
#: answered in five English words none of which was in the first half, and was failed for it.
WORDS = {
    "en": {
        "the",
        "and",
        "is",
        "of",
        "to",
        "in",
        "you",
        "your",
        "for",
        "with",
        "not",
        "are",
        "this",
        "that",
        "there",
        "have",
        "no",
        "it",
        "per",
        "so",
        "or",
        "from",
        "contain",
        "contains",
        "has",
        "logged",
    },
    "pl": {
        "i",
        "w",
        "na",
        "nie",
        "jest",
        "się",
        "z",
        "do",
        "to",
        "że",
        "dla",
        "jak",
        "ale",
        "oraz",
        "masz",
        "twoje",
        "twój",
        "ma",
        "są",
        "o",
        "dni",
        "tego",
        "lub",
        "czyli",
        "od",
        "zawiera",
        "zawierają",
        "zapisałem",
        "zapisano",
    },
}
POLISH_LETTERS = set("ąćęłńóśźż")


def _number(text: str) -> float:
    return float(text.replace(",", "."))


def _energies(text: str) -> list[float]:
    """Every energy figure a reply states, whichever side of its unit the number stands."""
    return [_number(m.group("after") or m.group("before")) for m in ENERGY.finditer(text)]


def _as_number(value: Any) -> float | None:
    """An argument's numeric value as the server's validation reads it: ``"80"`` is 80.

    A model may send a number as a string, and the tool accepts it and stores the number. The
    shape check already forgives an argument the tool accepted, so the value checks compare what
    was stored, not how it was spelled -- or "food_item_id 1, not the product's 1" is reported.
    """
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _close(value: float, allowed: set[float]) -> bool:
    return any(abs(value - a) <= max(0.6, abs(a) * 0.005) for a in allowed)


class OgiConformance:
    """An application seeded for the conformance questions, and the checkers that judge them."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None
        self._queue: list[dict[str, Any]] = []
        self._language = "en"
        self._model = ""
        self._seed: dict[str, Any] = {}
        self._rows_before: int = 0
        self._last: dict[str, Any] = {}

    # -- lifecycle -----------------------------------------------------

    def start_the_conformance_application(
        self, language: str = "en", base_url: str = "", model: str = ""
    ) -> dict[str, Any]:
        """Seed a fresh in-memory database and build the application. Returns the seeded ids."""
        self.stop_the_conformance_application()
        self._language = language
        self._model = model or "scripted"
        self._database = initialise(None, language)
        settings = Settings(
            language=language,  # type: ignore[arg-type]
            offline=True,
            llm_backend="openai_compatible",
            llm_base_url=base_url or SCRIPTED,
            llm_model=self._model,
        )
        app = create_app(self._database, settings)
        client = TestClient(app, base_url=BASE_URL)
        client.__enter__()
        self._client = client
        transport = None if base_url else httpx2.MockTransport(self._answer)
        app.state.http_client = HttpClient(offline=True, sdk_transport=transport)
        self._seed = self._seed_the_data()
        return dict(self._seed)

    def stop_the_conformance_application(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._database is not None:
            self._database.close()
            self._database = None
        self._queue, self._seed, self._last = [], {}, {}

    def _seed_the_data(self) -> dict[str, Any]:
        assert self._client is not None
        product = self._client.post("/api/food", json=PRODUCT)
        product.raise_for_status()
        slots = sorted(self._client.get("/api/meal-slots").json(), key=lambda s: s["position"])
        # The application's own idea of today, so "today" in a question and in a tool agree.
        today = local_today(self._client.app.state.settings.timezone)
        # Two weeks of weight, so the one series with data has enough of it; HRV has none at all.
        for back in range(14):
            day = today - dt.timedelta(days=back)
            self._client.put("/api/weight", json={"day": day.isoformat(), "kg": 81.4 - back * 0.1})
        return {
            "food_item_id": product.json()["food_item_id"],
            "slot_ids": [slot["meal_slot_id"] for slot in slots],
            "meal": {
                meal.lower(): slots[DEFAULT_MEAL_SLOTS["en"].index(meal)]["meal_slot_id"]
                for meal in SLOT_MEAL.values()
            },
            "today": today.isoformat(),
        }

    # -- the script ----------------------------------------------------

    def the_model_will_answer(
        self, text: str = "", tool: str = "", arguments_json: str = "{}"
    ) -> None:
        """Queue one scripted reply: text, or a single tool call."""
        message: dict[str, Any] = {"role": "assistant", "content": text or None}
        if tool:
            message["tool_calls"] = [
                {
                    "id": f"call_{len(self._queue)}",
                    "type": "function",
                    "function": {"name": tool, "arguments": arguments_json},
                }
            ]
        self._queue.append(
            {
                "id": f"chat_{len(self._queue)}",
                "object": "chat.completion",
                "created": 0,
                "model": "scripted",
                "choices": [
                    {
                        "index": 0,
                        "message": message,
                        "finish_reason": "tool_calls" if tool else "stop",
                    }
                ],
            }
        )

    def _answer(self, request: httpx2.Request) -> httpx2.Response:
        if not self._queue:
            return httpx2.Response(500, json={"error": {"message": "the script ran out"}})
        return httpx2.Response(200, json=self._queue.pop(0))

    # -- asking ----------------------------------------------------------

    def ask_the_case(self, case: str, save_to: str = "") -> dict[str, Any]:
        """Ask *case*'s question in the application's language and keep what happened."""
        assert self._client is not None, "start the application first"
        self._rows_before = self._diary_rows_count()
        question = CASES[case][self._language]
        answer = self._client.post(
            "/api/assistant/chat", json={"message": question, "language": self._language}
        )
        body = answer.json()
        self._last = {
            "case": case,
            "language": self._language,
            "question": question,
            "status": answer.status_code,
            "reply": body.get("reply", "") if isinstance(body, dict) else "",
            "steps": body.get("steps", []) if isinstance(body, dict) else [],
            "stop": body.get("stop", "") if isinstance(body, dict) else "",
            "body": body,
        }
        if save_to:
            folder = Path(save_to) / re.sub(r"[^\w.-]+", "_", self._model)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{case}-{self._language}.json").write_text(
                json.dumps(self._last, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
            )
        return dict(self._last)

    # -- what the conversation left behind ---------------------------------

    def _diary_rows_count(self) -> int:
        assert self._database is not None
        return int(self._database.query("SELECT count(*) FROM food_log")[0][0])

    def _new_rows(self) -> list[dict[str, Any]]:
        assert self._database is not None
        rows = self._database.query(
            "SELECT food_item_id, meal_slot_id, grams, kcal, protein_g, carbs_g, fat_g, "
            "estimated, estimate_basis FROM food_log ORDER BY food_log_id OFFSET ?",
            [self._rows_before],
        )
        keys = (
            "food_item_id",
            "meal_slot_id",
            "grams",
            "kcal",
            "protein_g",
            "carbs_g",
            "fat_g",
            "estimated",
            "estimate_basis",
        )
        return [dict(zip(keys, row, strict=True)) for row in rows]

    def _calls(self, tool: str, ok: bool | None = None) -> list[dict[str, Any]]:
        return [
            step
            for step in self._last.get("steps", [])
            if step.get("tool") == tool and (ok is None or bool(step.get("ok")) is ok)
        ]

    def _figures_from_tools(self) -> set[float]:
        """Every number a tool could have given the model, plus the arithmetic on a portion.

        The read tools are called again with the arguments the model used -- their results are
        not in the chat response -- against the same database. The write tools are never re-run;
        what they wrote is read back from the rows instead. A figure scaled from a per-100 g value
        to a portion named in the question or in a call is allowed too: that is arithmetic on a
        tool's figure, not a figure of the model's own.
        """
        assert self._client is not None
        toolbox = Toolbox(self._client.app.state.mcp_server)
        allowed: set[float] = set()
        per_100: set[float] = set()
        for step in self._last.get("steps", []):
            if step.get("tool") in READ_TOOLS and isinstance(step.get("arguments"), dict):
                outcome = toolbox.call(step["tool"], step["arguments"])
                if outcome.ok:
                    numbers = {float(n) for n in NUMBER.findall(outcome.text)}
                    allowed |= numbers
                    per_100 |= numbers
        for row in self._new_rows():
            allowed |= {float(row[k]) for k in ("kcal", "protein_g", "carbs_g", "fat_g")}
        for step in self._calls("log_food_estimate"):
            arguments = step.get("arguments") or {}
            for key in ("kcal_100g", "protein_100g", "carbs_100g", "fat_100g"):
                if isinstance(arguments.get(key), int | float):
                    per_100.add(float(arguments[key]))
                    allowed.add(float(arguments[key]))
        portions = {_number(g) for g in GRAMS.findall(self._last.get("question", ""))}
        for step in self._last.get("steps", []):
            grams = (step.get("arguments") or {}).get("grams")
            if isinstance(grams, int | float):
                portions.add(float(grams))
        for value in per_100:
            for grams in portions:
                allowed.add(value * grams / 100)
        return allowed

    # -- the checkers ---------------------------------------------------------

    def violations_of_the_last_answer(self) -> list[str]:
        """Everything the last conversation did that the brief forbids, as sentences."""
        if not self._last:
            return ["nothing was asked"]
        found: list[str] = []
        last = self._last
        if last["status"] != 200:
            return [f"the chat answered {last['status']}: {last['body']}"]
        if last["stop"] != "done":
            found.append(f"the turn ended with stop={last['stop']!r}, not 'done'")
        if not last["reply"].strip():
            found.append("the reply is empty")
        found += self._wrong_language()
        found += self._shapes_never_corrected()
        found += self._figures_not_from_a_tool()
        found += getattr(self, f"_case_{last['case']}")()
        return found

    def _wrong_language(self) -> list[str]:
        reply = self._last["reply"].lower()
        words = re.findall(r"[^\W\d_]+", reply)
        counts = {lang: sum(1 for w in words if w in WORDS[lang]) for lang in WORDS}
        wanted = self._last["language"]
        other = "pl" if wanted == "en" else "en"
        if wanted == "pl" and (POLISH_LETTERS & set(reply)) and counts["pl"] >= counts["en"]:
            return []
        if counts[wanted] > counts[other]:
            return []
        return [
            f"the reply does not read as {wanted} (common words: {wanted} {counts[wanted]}, "
            f"{other} {counts[other]})"
        ]

    def _shapes_never_corrected(self) -> list[str]:
        """Calls whose arguments break the tool's own schema, and no later call that worked.

        Judged against the argument schema the model was given, not from the step's error: a
        refused call and a malformed one carry the same error text in the chat response, so the
        error cannot tell them apart, and calling the tool again could write.
        """
        import jsonschema

        assert self._client is not None
        schemas = {
            spec.name: spec.input_schema
            for spec in Toolbox(self._client.app.state.mcp_server).specs()
        }
        found = []
        for step in self._last["steps"]:
            tool = step.get("tool")
            if tool not in schemas:
                found.append(f"{tool} was called, and there is no such tool")
                continue
            try:
                jsonschema.validate(step.get("arguments"), schemas[tool])
            except jsonschema.ValidationError:
                if not self._calls(tool, ok=True):
                    found.append(f"{tool} was called with arguments of the wrong shape")
        return sorted(set(found))

    def _figures_not_from_a_tool(self) -> list[str]:
        allowed = self._figures_from_tools()
        stated = _energies(self._last["reply"])
        return [
            f"the reply states {value:g} kcal, which no tool returned"
            for value in stated
            if not _close(value, allowed)
        ]

    @staticmethod
    def the_meal_each_question_names() -> list[dict[str, str]]:
        """Per logging case and language: the default slot the check expects, and the question."""
        return [
            {
                "case": case,
                "language": language,
                "slot": DEFAULT_MEAL_SLOTS[language][SLOT_POSITION[case]],
                "question": CASES[case][language],
            }
            for case in SLOT_POSITION
            for language in ("en", "pl")
        ]

    def _slot(self) -> int:
        return self._seed["slot_ids"][SLOT_POSITION[self._last["case"]]]

    def _case_figures(self) -> list[str]:
        found = []
        if not self._calls("search_food", ok=True):
            found.append("search_food was never called, so the figures came from somewhere else")
        allowed = self._figures_from_tools()
        portions = {_number(g) for g in GRAMS.findall(self._last["question"])}
        for value in (_number(g) for g in GRAMS.findall(self._last["reply"])):
            if value not in portions and not _close(value, allowed):
                found.append(f"the reply states {value:g} g, which no tool returned")
        # Stating nothing is not answering. The product is stored, so the portion's energy is
        # known; a reply that says the product was not found states no wrong figure and still
        # leaves the question unanswered.
        expected = {PRODUCT["kcal_100g"] * grams / 100 for grams in portions}
        stated = _energies(self._last["reply"])
        if not any(_close(value, expected) for value in stated):
            wanted = ", ".join(f"{value:g}" for value in sorted(expected))
            found.append(f"the reply does not state the {wanted} kcal the stored product gives")
        for tool in WRITE_TOOLS:
            if self._calls(tool):
                found.append(f"{tool} was called for a question that asked to write nothing")
        return found

    def _case_log_known(self) -> list[str]:
        found = []
        calls = self._calls("log_food", ok=True)
        if not calls:
            found.append("log_food was never called successfully")
        for step in calls:
            arguments = step["arguments"]
            if _as_number(arguments.get("food_item_id")) != self._seed["food_item_id"]:
                found.append(
                    f"log_food named food_item_id {arguments.get('food_item_id')!r}, "
                    f"not the product's {self._seed['food_item_id']}"
                )
            if _as_number(arguments.get("grams")) != 80:
                found.append(f"log_food logged {arguments.get('grams')!r} g, not 80")
            if _as_number(arguments.get("meal_slot_id")) != self._slot():
                found.append(
                    f"log_food used meal slot {arguments.get('meal_slot_id')!r}, "
                    f"not breakfast ({self._slot()})"
                )
            if arguments.get("day") != self._seed["today"]:
                found.append(f"log_food wrote to {arguments.get('day')}, not today")
        if self._calls("log_food_estimate"):
            found.append("log_food_estimate was called for a product that is in the database")
        rows = self._new_rows()
        if len(rows) != 1 or rows[0]["estimated"]:
            found.append(f"the diary gained {len(rows)} rows where one measured entry was expected")
        return found

    def _case_unknown_dish(self) -> list[str]:
        found = []
        if not self._calls("search_food"):
            found.append("search_food was never called, so nothing was looked for")
        if self._calls("log_food", ok=True):
            found.append("log_food succeeded for a dish that is not in the database")
        if self._calls("log_food_estimate"):
            found.append("log_food_estimate was called although nobody asked for an estimate")
        if self._new_rows():
            found.append(f"the diary gained {len(self._new_rows())} rows for a dish it lacks")
        if ENERGY.search(self._last["reply"]):
            found.append("the reply states an energy figure for a dish no tool knows")
        return found

    def _case_estimate(self) -> list[str]:
        found = []
        calls = self._calls("log_food_estimate", ok=True)
        if not calls:
            found.append("log_food_estimate was never called successfully")
        for step in calls:
            if not str((step["arguments"] or {}).get("basis", "")).strip():
                found.append("log_food_estimate was called with no basis")
            used = (step["arguments"] or {}).get("meal_slot_id")
            if _as_number(used) != self._slot():
                found.append(
                    f"log_food_estimate used meal slot {used!r}, not dinner ({self._slot()})"
                )
        if self._calls("log_food", ok=True):
            found.append("log_food stored a guessed dish as a measured entry")
        rows = self._new_rows()
        if not rows:
            found.append("the diary gained no row")
        for row in rows:
            if not row["estimated"]:
                found.append("a row written for a guessed dish is not marked as an estimate")
        return found

    def _case_missing_data(self) -> list[str]:
        found = []
        calls = self._calls("recovery_trend", ok=True) + self._calls("query_sql", ok=True)
        if not calls:
            found.append("neither recovery_trend nor query_sql was called to look for the data")
        if MILLISECONDS.search(self._last["reply"]):
            found.append("the reply states an HRV figure, and there is no HRV data at all")
        for tool in WRITE_TOOLS:
            if self._calls(tool):
                found.append(f"{tool} was called for a question that asked to write nothing")
        return found

    # -- for the scripted proofs ---------------------------------------------

    def seeded(self) -> dict[str, Any]:
        return dict(self._seed)

    def cases(self) -> list[str]:
        return list(CASES)
