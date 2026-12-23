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
- **Matching a proposal against a stored product is not done here.** Whether a proposal that
  names a stored product becomes an ordinary entry with a guessed weight is the owner's open
  question in ADR 0015, so the reading stops at rows.

Describes: this module. See ``docs/adr/0015-reading-a-meal-from-a-photograph.md``.
"""

from __future__ import annotations

import base64
import json
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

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

_LANGUAGE = {"en": "English", "pl": "Polish"}


class PhotoError(Exception):
    """A photograph that could not be sent, or an answer that could not be read, with a code."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code = code
        self.detail = detail


class Dish(BaseModel):
    """One food the model proposed: a name, a guessed weight and four guessed per-100 g figures."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    grams: float = Field(gt=0, le=ESTIMATE_MAX_GRAMS)
    kcal_100g: float = Field(ge=0, le=ESTIMATE_MAX_KCAL_100G)
    protein_100g: float = Field(ge=0, le=ESTIMATE_MAX_GRAMS_100G)
    carbs_100g: float = Field(ge=0, le=ESTIMATE_MAX_GRAMS_100G)
    fat_100g: float = Field(ge=0, le=ESTIMATE_MAX_GRAMS_100G)

    @model_validator(mode="after")
    def _macros_fit_in_100_g(self) -> Dish:
        if self.protein_100g + self.carbs_100g + self.fat_100g > ESTIMATE_MAX_GRAMS_100G:
            raise ValueError("protein, carbohydrate and fat add up to more than 100 g per 100 g")
        return self


class Proposal(BaseModel):
    """What the model proposed for one photograph. An empty list means it saw no food."""

    model_config = ConfigDict(extra="ignore")

    dishes: list[Dish] = Field(max_length=MAX_DISHES)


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


def proposal_from(text: str) -> Proposal:
    """The proposal in a model's answer, or :class:`PhotoError` saying why there is none."""
    objects = [value for value in _objects(text or "") if isinstance(value, dict)]
    if not objects:
        raise PhotoError("photo_no_json", "the answer holds no JSON object")
    if len(objects) > 1:
        raise PhotoError("photo_several_json", f"the answer holds {len(objects)} JSON objects")
    try:
        return Proposal.model_validate(objects[0])
    except ValidationError as exc:
        reasons = "; ".join(
            f"{'.'.join(str(part) for part in error['loc']) or 'answer'}: {error['msg']}"
            for error in exc.errors()
        )
        raise PhotoError("photo_bad_structure", reasons) from exc


def ask(http: HttpClient, address: str, model: str, image: bytes, mime: str, language: str) -> str:
    """Send one photograph to the person's endpoint and return the text of the answer.

    Through the assistant's own provider, so the client, the timeout for a model that is still
    loading, the offline guard and the error codes are the ones every other request has.
    """
    from .local import LocalProvider

    provider = LocalProvider(http, address, model)
    reply, _ = provider.send(messages(image, mime), system_prompt(language), [])
    if reply.stop == "truncated":
        raise PhotoError("photo_answer_cut", "the answer stopped before it was finished")
    return reply.text
