"""HTTP endpoint for reading a meal from a photograph.

Thin, like every router here: the request and the reading of the answer are ``llm/photo.py``,
and what is saved afterwards goes through ``POST /api/nutrition/estimates``, the diary's own
writer for a guess. This endpoint stores nothing at all.

- **The photograph never touches the disk.** It arrives as the raw body, not as a multipart
  form: Starlette spools a multipart file larger than 1 MiB to a temporary file, and a picture of
  somebody's table has no business on disk even for a moment. The body is read into memory,
  sent, and dropped when the request ends.
- **This computer only, in either mode.** The photograph goes to the OpenAI-compatible endpoint
  the assistant uses, and only when that endpoint is on a loopback address -- never to the
  Claude backend, and never to a model on another machine, the person's own network included.
  A photograph that leaves the computer would need the person's explicit choice each time, and
  this version offers no such choice. Redirects are held to the same rule by the guard on the
  client itself.
- The model call runs in a worker thread, so a model that takes a minute holds a thread and
  never the event loop.

Describes: this module. See ``docs/dev/api.md`` and
``docs/adr/0015-reading-a-meal-from-a-photograph.md``.
"""

from __future__ import annotations

import logging
import time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from ..llm import photo
from .deps import SettingsDep
from .schemas import PhotoLimits, PhotoProblem, PhotoProposal, PhotoRow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/nutrition", tags=["nutrition"])

#: The status each of the reader's own codes is answered with. An answer the model wrote that
#: cannot be read is the model's endpoint failing this request, so 502, as the assistant's are.
_STATUS = {
    "photo_unsupported_type": 415,
    "photo_empty": 400,
    "photo_too_large": 413,
    "photo_needs_local_model": 400,
    "photo_no_json": 502,
    "photo_several_json": 502,
    "photo_bad_structure": 502,
    "photo_answer_cut": 502,
    "photo_model_cannot_see": 502,
}


def _refuse(code: str) -> HTTPException:
    return HTTPException(status_code=_STATUS[code], detail=code)


async def _photograph(request: Request) -> bytes:
    """The body, read into memory and refused as soon as it passes the limit."""
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > photo.MAX_IMAGE_BYTES:
        raise _refuse("photo_too_large")
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > photo.MAX_IMAGE_BYTES:
            raise _refuse("photo_too_large")
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/photo", summary="Propose the foods on a photograph of a meal")
async def read_photo(
    request: Request,
    settings: SettingsDep,
    language: Annotated[Literal["en", "pl"] | None, Query()] = None,
) -> PhotoProposal:
    """Send one photograph to the local model and return its proposal, row by row.

    The body is the image itself, with its type in ``Content-Type``. Every row carries the
    reasons it cannot be saved yet; a row without any can be saved as it stands, but every figure
    in it is still the model's guess, and the screen says so.
    """
    from ..llm.backends import AssistantError

    if settings.llm_backend != "openai_compatible":
        raise _refuse("photo_needs_local_model")
    if not settings.llm_base_url.strip() or not settings.llm_model.strip():
        raise HTTPException(status_code=400, detail="assistant_no_model")
    if not photo.endpoint_is_local(settings.llm_base_url):
        raise _refuse("photo_needs_local_model")
    mime = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if mime not in photo.IMAGE_TYPES:
        raise _refuse("photo_unsupported_type")
    image = await _photograph(request)
    if not image:
        raise _refuse("photo_empty")

    http = getattr(request.app.state, "http_client", None)
    if http is None:  # pragma: no cover - only if the lifespan did not run
        raise HTTPException(status_code=503, detail="llm_refused")
    model = settings.llm_model.strip()
    started = time.perf_counter()
    try:
        text = await run_in_threadpool(
            photo.ask,
            http,
            settings.llm_base_url,
            model,
            image,
            mime,
            language or settings.language,
        )
        rows = photo.proposal_from(text)
    except photo.PhotoError as exc:
        logger.info("a photograph could not be read (%s): %s", exc.code, exc.detail)
        raise _refuse(exc.code) from None
    except AssistantError as exc:
        logger.info("the photograph's model could not answer (%s): %s", exc.code, exc)
        raise HTTPException(status_code=exc.status, detail=exc.code) from None
    finally:
        del image
    seconds = round(time.perf_counter() - started, 1)
    logger.info(
        "%s proposed %d foods for a photograph in %.1f s, %d needing correction",
        model,
        len(rows),
        seconds,
        sum(1 for row in rows if not row.ready),
    )
    return PhotoProposal(
        model=model,
        seconds=seconds,
        rows=[
            PhotoRow(
                name=row.name,
                grams=row.grams,
                kcal_100g=row.kcal_100g,
                protein_100g=row.protein_100g,
                carbs_100g=row.carbs_100g,
                fat_100g=row.fat_100g,
                problems=[PhotoProblem(field=p.field, code=p.code) for p in row.problems],
            )
            for row in rows
        ],
        limits=PhotoLimits(
            name_max=photo.MAX_NAME_CHARS,
            grams_max=photo.FIGURES["grams"][1],
            kcal_100g_max=photo.FIGURES["kcal_100g"][1],
            grams_100g_max=photo.FIGURES["protein_100g"][1],
        ),
    )
