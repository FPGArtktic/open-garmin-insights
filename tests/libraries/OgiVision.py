"""Keywords for reading a meal from a photograph: the reader proved, then a real model measured.

`photo_proposal.robot` holds the reader in ``llm/photo.py`` to scripted answers, and needs no
model. `llm_vision.robot` sends the photographs in ``tests/data/photos/`` to a running vision
model through the application's own request, and needs one. Neither asserts here: every keyword
returns plain data, and the suites decide.
"""

from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path
from typing import Any

from open_garmin_insights.db import Database
from open_garmin_insights.http import HttpClient
from open_garmin_insights.llm import photo
from open_garmin_insights.llm.backends import AssistantError
from open_garmin_insights.nutrition import diary

PHOTOS = Path(__file__).resolve().parents[1] / "data" / "photos"


def _row(row: photo.Row) -> dict[str, Any]:
    """One row as plain data: its values, and its problems as ``field:code`` strings."""
    return {
        "name": row.name,
        **{key: getattr(row, key) for key in photo.FIGURES},
        "problems": [f"{problem.field}:{problem.code}" for problem in row.problems],
    }


def _answer(text: str) -> dict[str, Any]:
    try:
        rows = photo.proposal_from(text)
    except photo.PhotoError as exc:
        return {"dishes": None, "problem": exc.code, "detail": exc.detail}
    return {"dishes": [_row(row) for row in rows], "problem": "", "detail": ""}


class OgiVision:
    ROBOT_LIBRARY_SCOPE = "SUITE"

    @staticmethod
    def read_the_answer(text: str) -> dict[str, Any]:
        """What the reader makes of *text*: the dishes, or the code and reason it refused."""
        return _answer(text)

    @staticmethod
    def the_diary_would_store(dish: dict[str, Any]) -> bool:
        """Whether ``log_food_estimate`` accepts *dish*, on an empty database of its own."""
        database = Database.in_memory()
        try:
            database.migrate()
            database.seed_meal_slots("en")
            slot = database.query("SELECT min(meal_slot_id) FROM meal_slot")[0][0]
            diary.log_food_estimate(
                database,
                day=dt.date(2026, 12, 23),
                meal_slot_id=slot,
                basis="a photograph",
                **{
                    key: dish[key]
                    for key in (
                        "name",
                        "grams",
                        "kcal_100g",
                        "protein_100g",
                        "carbs_100g",
                        "fat_100g",
                    )
                },
            )
        except diary.DiaryError:
            return False
        finally:
            database.close()
        return True

    @staticmethod
    def the_request_for(language: str, mime: str = "image/jpeg") -> dict[str, Any]:
        """The instructions and the message parts one photograph is sent with, or the refusal."""
        try:
            message = photo.messages(b"\xff\xd8\xff", mime)[0]
        except photo.PhotoError as exc:
            return {"problem": exc.code}
        parts = message["content"]
        return {
            "problem": "",
            "system": photo.system_prompt(language),
            "parts": [part["type"] for part in parts],
            "url": parts[1]["image_url"]["url"],
        }

    @staticmethod
    def ask_about_the_photograph(
        name: str, language: str, base_url: str, model: str, replies: str = ""
    ) -> dict[str, Any]:
        """Send one photograph to *model* as the application would, offline, and read the answer.

        The answer is saved under *replies* for a person to read: whether a name fits the
        photograph is judged crudely here, and what the README says a model got wrong is written
        from those files.
        """
        image = (PHOTOS / f"{name}.jpg").read_bytes()
        result: dict[str, Any] = {
            "photo": name,
            "language": language,
            "model": model,
            "prompt_version": photo.PROMPT_VERSION,
        }
        http = HttpClient(offline=True)
        started = time.monotonic()
        try:
            text = photo.ask(http, base_url, model, image, "image/jpeg", language)
        except (photo.PhotoError, AssistantError) as exc:
            result.update(error=exc.code, reply="", dishes=None, problem="", detail=str(exc))
        else:
            result.update(error="", reply=text, **_answer(text))
        finally:
            http.close()
        result["seconds"] = round(time.monotonic() - started, 1)
        if replies:
            folder = Path(replies)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{name}-{language}.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        return result

    @staticmethod
    def problems_with_the_answer(result: dict[str, Any], *stems: str) -> list[str]:
        """Each way the answer falls short, as a sentence; none means it is a usable proposal.

        *stems* are word beginnings, in the language asked for, one of which a proposed name must
        contain -- a crude anchor that the model looked at the photograph, not a check of its
        figures. ``NONE`` stands for a photograph with no food on it.
        """
        if result["error"]:
            return [f"the request failed: {result['error']}: {result['detail']}"]
        if result["problem"]:
            return [f"the answer could not be read: {result['problem']}: {result['detail']}"]
        dishes = result["dishes"]
        names = [dish["name"] for dish in dishes]
        if stems == ("NONE",):
            return (
                [f"it proposed {len(dishes)} foods for a photograph with none: {names}"]
                if dishes
                else []
            )
        if not dishes:
            return ["it proposed no food for a photograph of a meal"]
        hits = [n for n in names if any(stem.casefold() in n.casefold() for stem in stems)]
        if not hits:
            return [f"no proposed name contains any of {list(stems)}: {names}"]
        return []
