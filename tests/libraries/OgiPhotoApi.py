"""Robot keyword library for the photograph endpoint and the estimates it leads to.

The assistant's own application and scripted endpoint (``OgiAssistant``), with the keywords a
photograph needs on top: sending raw image bytes, a runtime that answers in words, and looking for
the photograph wherever it could have been left behind.

Nothing here asserts. Every keyword returns plain data and the ``.robot`` suite decides.
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from OgiAssistant import OgiAssistant

from open_garmin_insights.config import data_dir, documents_dir

PHOTOS = Path(__file__).resolve().parents[1] / "data" / "photos"


class OgiPhotoApi(OgiAssistant):
    ROBOT_LIBRARY_SCOPE = "TEST"

    def local_model_will_fail_with_message(self, status: int, message: str) -> None:
        """The runtime answers *status* with *message*, as llama-server words its refusals."""
        self._local.append({"status": int(status), "json": {"error": {"message": message}}})

    def photograph_bytes(self, name: str) -> bytes:
        return (PHOTOS / f"{name}.jpg").read_bytes()

    def send_a_photograph(
        self, name: str = "scrambled-eggs", mime: str = "image/jpeg", language: str = ""
    ) -> dict[str, Any]:
        """POST one of the test photographs as the raw body, the way the screen sends it."""
        return self.send_bytes_as_a_photograph(self.photograph_bytes(name), mime, language)

    def send_bytes_as_a_photograph(
        self, content: Any, mime: str = "image/jpeg", language: str = ""
    ) -> dict[str, Any]:
        assert self._client is not None, "start the application first"
        if isinstance(content, int):
            content = b"\xff" * content
        path = "/api/nutrition/photo" + (f"?language={language}" if language else "")
        answer = self._client.post(path, content=content, headers={"Content-Type": mime})
        try:
            parsed = answer.json()
        except ValueError:
            parsed = answer.text
        return {"status": answer.status_code, "body": parsed}

    def image_sent_to_the_model(self) -> dict[str, Any]:
        """The last request's image part, decoded, and where it went; empty if none was sent."""
        for request in reversed(self._requests):
            body = request["body"] or {}
            for message in body.get("messages", []):
                content = message.get("content")
                if not isinstance(content, list):
                    continue
                for part in content:
                    if part.get("type") == "image_url":
                        url = part["image_url"]["url"]
                        header, _, data = url.partition(",")
                        return {
                            "host": request["host"],
                            "model": body.get("model", ""),
                            "header": header,
                            "bytes": base64.b64decode(data),
                        }
        return {}

    def places_holding_the_photograph(self, name: str) -> list[str]:
        """Every file under the data and documents folders, and every log line, holding a piece
        of the photograph -- as raw bytes, or as the base64 it is sent in."""
        image = self.photograph_bytes(name)
        middle = len(image) // 2
        raw = image[middle : middle + 48]
        # Base64 of a slice that starts on a multiple of three bytes is the same characters
        # wherever the slice sits in the whole encoding.
        start = (middle // 3) * 3
        encoded = base64.b64encode(image[start : start + 48]).decode("ascii")
        found: list[str] = []
        for root in (data_dir(), documents_dir()):
            for path in Path(root).rglob("*"):
                if not path.is_file():
                    continue
                try:
                    content = path.read_bytes()
                except OSError:
                    continue
                if raw in content or encoded.encode("ascii") in content:
                    found.append(str(path))
        found += [f"log: {line[:80]}" for line in self._records.lines if encoded in line]
        return found

    def entries_in_the_diary(self, day: str) -> list[dict[str, Any]]:
        """Every entry of *day*, in every meal, as the diary screen reads them."""
        answer = self.call_the_api("GET", f"/api/nutrition?day={day}")
        return [entry for slot in answer["body"]["slots"] for entry in slot["entries"]]
