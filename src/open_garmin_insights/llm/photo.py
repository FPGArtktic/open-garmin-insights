"""Reading a meal from a photograph: what a vision model is asked, and how its answer is read.

The model on the person's own endpoint is shown one photograph and asked to propose the foods on
it, each with a weight and four per-100 g figures. This module holds that request and the reading
of the answer, and nothing more. A proposal is a description, not a measurement: nothing read
here reaches the diary until the person has seen it and corrected it on screen, and what is saved
from a guess goes through ``diary.log_food_estimate`` like any other guess.

- **The answer is held to the limits ``log_food_estimate`` applies**, imported rather than
  copied, so a proposal accepted here is one the diary could store, and one the diary would
  refuse is refused here with the reason, before anybody is asked to correct it.
- **The request is the assistant's own**: the same OpenAI-compatible endpoint, the same client
  and the same offline guard, with an image part in the message. No dependency is added, and a
  model is the person's business exactly as the text model is.
- **The answer is one JSON object.** Text around it -- a sentence before it, a code fence -- is
  tolerated, because chat models add it and nothing in it is a figure the diary would use; a
  reply with no object, or with two, is refused, because the reader cannot tell which to trust.
- **A wrong figure marks its row, not the whole answer.** Measured: Gemma 4 12B proposed six
  foods for one plate and gave a biscuit protein, carbohydrate and fat adding up to 103 g per
  100 g. Refusing the answer threw away five usable rows to keep out one figure the person was
  going to be asked to check anyway. Each row is read on its own and carries the reasons it
  cannot be saved yet; it is shown, marked, and saved only once corrected.
- **Matching a proposal against a stored product is not done here.** Whether a proposal that
  names a stored product becomes an ordinary entry with a guessed weight is the owner's open
  question in ADR 0015, so the reading stops at rows.

Describes: this module. See ``docs/adr/0015-reading-a-meal-from-a-photograph.md``.
"""

from __future__ import annotations

import base64
import json
import math
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ..nutrition.diary import (
    ESTIMATE_MAX_GRAMS,
    ESTIMATE_MAX_GRAMS_100G,
    ESTIMATE_MAX_KCAL_100G,
)

if TYPE_CHECKING:
    from ..http import HttpClient

#: Raised whenever the request below changes, so a measured result names what was measured.
PROMPT_VERSION = "1"

#: The photograph types a runtime is sent. Anything else is refused before a request is made.
IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp")

#: More foods than this on one plate is not a meal read off a photograph but a list made up.
MAX_DISHES = 20

#: The longest name a row may carry; the diary stores longer, but no dish on a plate needs it.
MAX_NAME_CHARS = 120

#: The largest photograph accepted, in bytes. The screen sends one reduced to 640 pixels, the size
#: every model was measured at, which is far below this; the limit is there for anything else.
MAX_IMAGE_BYTES = 4 * 1024 * 1024

#: The figures a row carries, in the order the screen shows them, with the range each may take:
#: (lowest, highest, whether the lowest itself is allowed). The highest are the diary's own.
FIGURES: dict[str, tuple[float, float, bool]] = {
    "grams": (0.0, ESTIMATE_MAX_GRAMS, False),
    "kcal_100g": (0.0, ESTIMATE_MAX_KCAL_100G, True),
    "protein_100g": (0.0, ESTIMATE_MAX_GRAMS_100G, True),
    "carbs_100g": (0.0, ESTIMATE_MAX_GRAMS_100G, True),
    "fat_100g": (0.0, ESTIMATE_MAX_GRAMS_100G, True),
}

#: Every code this module fails with, declared because the API hands them on through a variable.
PHOTO_CODES = frozenset(
    {
        "photo_unsupported_type",
        "photo_empty",
        "photo_too_large",
        "photo_no_json",
        "photo_several_json",
        "photo_bad_structure",
        "photo_answer_cut",
        "photo_model_cannot_see",
        "photo_needs_local_model",
    }
)

_PLAIN_NUMBER = re.compile(r"-?\d+(?:[.,]\d+)?")

_LANGUAGE = {"en": "English", "pl": "Polish"}


class PhotoError(Exception):
    """A photograph that could not be sent, or an answer that could not be read, with a code."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class Problem:
    """Why one value of a row cannot be saved as it stands.

    *field* is ``name``, one of :data:`FIGURES`, or ``macros`` for the three together; *code* is
    ``missing``, ``not_a_number``, ``out_of_range`` or ``too_long``. Codes, not sentences: the
    screen words them in the person's language.
    """

    field: str
    code: str


@dataclass(frozen=True)
class Row:
    """One food the model proposed: a name, a guessed weight and four guessed per-100 g figures.

    A value the model left out or wrote as something other than a number is ``None``; a number
    outside what food can hold is kept as written, so the person sees what the model claimed.
    Either way the row says why in *problems*, and a row with any is not saved until corrected.
    """

    name: str
    grams: float | None
    kcal_100g: float | None
    protein_100g: float | None
    carbs_100g: float | None
    fat_100g: float | None
    problems: tuple[Problem, ...] = field(default=())

    @property
    def ready(self) -> bool:
        return not self.problems


def _number(value: Any) -> float | None:
    """A JSON number, or a string holding nothing but one; anything else is not a figure.

    A string like ``"150"`` says one thing only, so it is read. ``"100-150"``, ``"about 150"`` or
    ``"150 g"`` say more than one figure or more than a figure, and are not guessed at.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        number = float(value)
    elif isinstance(value, str) and _PLAIN_NUMBER.fullmatch(value.strip()):
        number = float(value.strip().replace(",", "."))
    else:
        return None
    return number if math.isfinite(number) else None


def _row(entry: dict[str, Any]) -> Row:
    """Read one proposed food, keeping what can be kept and naming what must be corrected."""
    problems: list[Problem] = []
    raw_name = entry.get("name")
    name = raw_name.strip() if isinstance(raw_name, str) else ""
    if not name:
        problems.append(Problem("name", "missing"))
    elif len(name) > MAX_NAME_CHARS:
        problems.append(Problem("name", "too_long"))
    figures: dict[str, float | None] = {}
    for key, (lowest, highest, lowest_allowed) in FIGURES.items():
        raw = entry.get(key)
        number = None if raw is None else _number(raw)
        figures[key] = number
        if raw is None:
            problems.append(Problem(key, "missing"))
        elif number is None:
            problems.append(Problem(key, "not_a_number"))
        elif number > highest or number < lowest or (number == lowest and not lowest_allowed):
            problems.append(Problem(key, "out_of_range"))
    macros = [figures["protein_100g"], figures["carbs_100g"], figures["fat_100g"]]
    if (
        all(value is not None for value in macros)
        and sum(value for value in macros if value is not None) > ESTIMATE_MAX_GRAMS_100G
    ):
        problems.append(Problem("macros", "out_of_range"))
    return Row(name=name, problems=tuple(problems), **figures)


def system_prompt(language: str) -> str:
    """The instructions sent with every photograph, naming the language the names are wanted in."""
    name = _LANGUAGE.get(language, _LANGUAGE["en"])
    return (
        "You are shown a photograph of a meal, for a food diary. List the foods you can see and "
        "estimate each one. Reply with one JSON object and nothing else, in this form:\n"
        '{"dishes": [{"name": "...", "grams": 0, "kcal_100g": 0, "protein_100g": 0, '
        '"carbs_100g": 0, "fat_100g": 0}]}\n'
        "\n"
        "- One entry per food or dish you can see.\n"
        "- grams is your estimate of how much of that food is in the photograph.\n"
        "- kcal_100g, protein_100g, carbs_100g and fat_100g are per 100 g of that food.\n"
        "- Every figure is a plain JSON number: no units, no ranges, no text.\n"
        f"- Write each name in {name}.\n"
        '- If the photograph shows no food, reply {"dishes": []}.\n'
        "- Your figures are a first guess that the person corrects before anything is saved."
    )


def messages(image: bytes, mime: str) -> list[dict[str, Any]]:
    """The one user message: a short question and the photograph as a data URL."""
    if mime not in IMAGE_TYPES:
        raise PhotoError("photo_unsupported_type", f"{mime} is not one of {', '.join(IMAGE_TYPES)}")
    if not image:
        raise PhotoError("photo_empty", "the photograph has no bytes")
    encoded = base64.b64encode(image).decode("ascii")
    return [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "What is on this plate?"},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}},
            ],
        }
    ]


def _objects(text: str) -> list[Any]:
    """Every top-level JSON value that starts at a ``{`` in *text*, in order."""
    decoder = json.JSONDecoder()
    found: list[Any] = []
    position = text.find("{")
    while position != -1:
        try:
            value, end = decoder.raw_decode(text, position)
        except ValueError:
            position = text.find("{", position + 1)
            continue
        found.append(value)
        position = text.find("{", end)
    return found


def proposal_from(text: str) -> list[Row]:
    """The rows in a model's answer, or :class:`PhotoError` saying why there are none.

    An empty list means the model saw no food. A row with problems is still a row: what is
    refused here is only an answer whose shape the screen cannot show as rows at all.
    """
    objects = [value for value in _objects(text or "") if isinstance(value, dict)]
    if not objects:
        raise PhotoError("photo_no_json", "the answer holds no JSON object")
    if len(objects) > 1:
        raise PhotoError("photo_several_json", f"the answer holds {len(objects)} JSON objects")
    dishes = objects[0].get("dishes")
    if not isinstance(dishes, list):
        raise PhotoError("photo_bad_structure", "dishes: not a list")
    if len(dishes) > MAX_DISHES:
        raise PhotoError("photo_bad_structure", f"dishes: {len(dishes)}, more than {MAX_DISHES}")
    for index, entry in enumerate(dishes):
        if not isinstance(entry, dict):
            raise PhotoError("photo_bad_structure", f"dishes.{index}: not an object")
    return [_row(entry) for entry in dishes]


def endpoint_is_local(address: str) -> bool:
    """True when the endpoint the person typed is certainly on this computer.

    Judged from the address alone, without resolving any name, exactly as offline mode judges
    every request: a name that only resolves to this machine is not trusted to keep doing so.
    """
    from urllib.parse import urlsplit

    from ..http import is_loopback_host
    from .backends import AssistantError
    from .local import chat_base

    try:
        return is_loopback_host(urlsplit(chat_base(address)).hostname)
    except AssistantError:
        return False


def ask(http: HttpClient, address: str, model: str, image: bytes, mime: str, language: str) -> str:
    """Send one photograph to the person's endpoint and return the text of the answer.

    Through the assistant's own provider, so the client, the timeout for a model that is still
    loading and the error codes are the ones every other request has -- but held to this
    computer **whatever the mode**, redirects included. A model on another machine, even one on
    the person's own network, would carry the photograph out of the house, and that needs a
    choice this version does not offer.
    """
    from .backends import AssistantError
    from .local import LocalProvider

    if len(image) > MAX_IMAGE_BYTES:
        raise PhotoError("photo_too_large", f"{len(image)} bytes, more than {MAX_IMAGE_BYTES}")
    if not endpoint_is_local(address):
        raise PhotoError("photo_needs_local_model", "the endpoint is not on this computer")
    request = messages(image, mime)
    try:
        provider = LocalProvider(http, address, model, local_only=True)
        reply, _ = provider.send(request, system_prompt(language), [])
    except AssistantError as exc:
        if exc.code == "llm_offline_blocked":
            # The guard refused a request that left this computer: a redirect, since the
            # address itself was checked above.
            raise PhotoError("photo_needs_local_model", str(exc)) from exc
        # Measured with llama-server started without the model's projector: it answers 500 with
        # this sentence, and the person needs to hear "this model cannot see", not "the reply
        # failed". Another runtime's wording is not known, and falls through unchanged.
        if exc.code == "assistant_reply_failed" and "image input is not supported" in str(exc):
            raise PhotoError("photo_model_cannot_see", str(exc)) from exc
        raise
    if reply.stop == "truncated":
        raise PhotoError("photo_answer_cut", "the answer stopped before it was finished")
    return reply.text
