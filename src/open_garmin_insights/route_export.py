"""Writing a route video or image the browser drew into the exports folder.

The browser renders; this module only writes the bytes it is given (ADR 0028). It reads no more
of them than the first few, to tell a PNG, an MP4 and a WebM apart and refuse anything else, and
never serves a file back. The name comes from the activity's date and the chosen size, never from
the request, and the file appears under its final name only once it is whole: it is written to a
partial name beside it and renamed into place, so a sync client watching the folder never uploads
half a video.

Describes: this module. See ``docs/dev/api.md`` and ADR 0028.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Literal

from .config import unique_path

logger = logging.getLogger(__name__)

#: The three sizes the video and the image come in, as the dialog names them.
Size = Literal["portrait", "square", "landscape"]
SIZES: tuple[Size, ...] = ("portrait", "square", "landscape")

#: What the page declares a route export as. None of them is one an HTML form can send, so a
#: browser asks this server's permission before another site's page may send one, and this server
#: never gives it. Which of them was declared decides nothing: the first bytes do.
ACCEPTED_CONTENT_TYPES = frozenset(
    {"application/octet-stream", "image/png", "video/mp4", "video/webm"}
)

#: More than this is not a 30-second video of a route, whatever else it is.
MAX_BYTES = 256 * 1024 * 1024

#: How many bytes decide what the file is.
_SNIFF = 12


class RouteExportError(Exception):
    """A route export that was refused or could not be written, with a stable code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class RouteExport:
    path: Path
    kind: Literal["mp4", "webm", "png"]
    bytes: int


def kind_of(head: bytes) -> Literal["mp4", "webm", "png"] | None:
    """What the first bytes of a file say it is, or ``None`` for anything else."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(head) >= 8 and head[4:8] == b"ftyp":
        return "mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    return None


async def write_route_export(
    chunks: AsyncIterator[bytes], destination_dir: Path, local_date: str, size: Size
) -> RouteExport:
    """Stream *chunks* into a new file in *destination_dir*, named for the date and the size.

    Refused, with nothing left behind, when the first bytes are not a PNG, an MP4 or a WebM,
    when there are more than :data:`MAX_BYTES` of them, or when the body is empty. Every file
    operation runs in a worker thread, so a slow disk never stalls the server's event loop.
    """
    if size not in SIZES:
        raise RouteExportError("unknown_size", f"no such size: {size}")
    stamp = local_date.replace("-", "")
    target = await asyncio.to_thread(_open_partial, destination_dir, f".route-{stamp}-{size}")
    partial = Path(target.name)
    written = 0
    head = b""
    kind: Literal["mp4", "webm", "png"] | None = None
    try:
        try:
            async for chunk in chunks:
                if not chunk:
                    continue
                written += len(chunk)
                if written > MAX_BYTES:
                    raise RouteExportError("too_large", f"more than {MAX_BYTES} bytes")
                if kind is None:
                    head += chunk[: _SNIFF - len(head)]
                    if len(head) >= _SNIFF:
                        kind = kind_of(head)
                        if kind is None:
                            raise RouteExportError(
                                "not_a_route_export", "not a PNG, an MP4 or a WebM"
                            )
                await asyncio.to_thread(target.write, chunk)
        finally:
            await asyncio.to_thread(target.close)
        if kind is None:
            kind = kind_of(head)
        if kind is None:
            raise RouteExportError("not_a_route_export", "empty, or not a PNG, an MP4 or a WebM")
        final = await asyncio.to_thread(_move_into_place, partial, f"route-{stamp}-{size}", kind)
    except RouteExportError:
        await asyncio.to_thread(_discard, partial)
        raise
    except asyncio.CancelledError:
        # The request was cancelled while the page was still sending: no half file stays behind.
        _discard(partial)
        raise
    except Exception as error:
        # As in the plain export: the cleanup must never become the failure.
        await asyncio.to_thread(_discard, partial)
        raise RouteExportError("write_failed", f"could not write the file: {error}") from error
    logger.info("wrote a route %s of %s bytes to %s", kind, written, final)
    return RouteExport(path=final, kind=kind, bytes=written)


def _open_partial(destination_dir: Path, base: str) -> BinaryIO:
    """A new file to write into, under a name no reader takes for a finished export."""
    try:
        destination_dir.mkdir(parents=True, exist_ok=True)
        # The suffix is not known until the first bytes have been read, so the partial file is
        # named without one and the final name is chosen once the kind is.
        return unique_path(destination_dir, base, ".partial").open("xb")
    except OSError as error:
        raise RouteExportError(
            "destination_unwritable", f"could not write to {destination_dir}: {error}"
        ) from error


def _move_into_place(partial: Path, base: str, kind: str) -> Path:
    final = unique_path(partial.parent, base, f".{kind}")
    partial.replace(final)
    return final


def _discard(partial: Path) -> None:
    with contextlib.suppress(OSError):
        partial.unlink()
