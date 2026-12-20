"""Robot keyword library for backup encryption.

Keywords return plain data and never assert: the ``.robot`` suite does the asserting.

The construction under test is fixed by ``docs/adr/0011-backup-encryption.md``, and the reason it
is fixed there is that a broken construction passes every obvious test. So these keywords exist to
damage a file in each of the specific ways the construction claims to detect — a chunk swapped
with another, a chunk dropped from the middle, a cut exactly on a record boundary — rather than
only to round-trip one.

The chunk size is kept small on purpose. At the real 1 MiB a seeded database is a single chunk,
and on a single-chunk file the last-chunk flag is never exercised at all: every test here would
pass against a reader that ignored it.
"""

from __future__ import annotations

import datetime as dt
import os
import tempfile
from pathlib import Path
from typing import Any

from open_garmin_insights.crypto import (
    MAGIC,
    TAG_BYTES,
    CryptoError,
    _header_bytes,
    decrypt_file,
    encrypt_file,
    looks_encrypted,
    read_header,
)

WHEN = dt.datetime(2026, 12, 20, 13, 0, tzinfo=dt.UTC)
PASSWORD = "a-long-enough-password"


class OgiCrypto:
    """Encrypt a file, then damage it one specific way at a time."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._dir: Path | None = None
        self._chunk = 1024

    # -- making one -------------------------------------------------------------

    def _work(self) -> Path:
        if self._dir is None:
            self._dir = Path(tempfile.mkdtemp(prefix="ogi-crypto-"))
        return self._dir

    def a_file_of(self, size: int, chunk_bytes: int = 1024) -> str:
        """A plain file of *size* random bytes, to be encrypted with *chunk_bytes* chunks."""
        self._chunk = int(chunk_bytes)
        plain = self._work() / f"plain-{size}.bin"
        plain.write_bytes(os.urandom(int(size)))
        return str(plain)

    def encrypt(self, path: str, password: str = PASSWORD) -> str:
        source = Path(path)
        sealed = source.with_suffix(".sealed")
        encrypt_file(
            source,
            sealed,
            password,
            created_at=WHEN,
            schema_version=1,
            chunk_bytes=self._chunk,
        )
        return str(sealed)

    def encrypting_fails_with(self, path: str, password: str, chunk_bytes: int = 1024) -> str:
        source = Path(path)
        try:
            encrypt_file(
                source,
                source.with_suffix(".refused"),
                password,
                created_at=WHEN,
                schema_version=1,
                chunk_bytes=int(chunk_bytes),
            )
        except CryptoError as error:
            return error.code
        return "none"

    # -- reading one ------------------------------------------------------------

    @staticmethod
    def decrypting_says(sealed: str, password: str = PASSWORD) -> str:
        """``ok`` when it opens, otherwise the error code."""
        out = Path(sealed).with_suffix(".out")
        try:
            decrypt_file(Path(sealed), out, password)
        except CryptoError as error:
            return error.code
        return "ok"

    @staticmethod
    def the_decrypted_file_matches(sealed: str, original: str) -> bool:
        out = Path(sealed).with_suffix(".out")
        return out.exists() and out.read_bytes() == Path(original).read_bytes()

    @staticmethod
    def anything_was_written_for(sealed: str) -> bool:
        """Whether a failed decryption left a file behind."""
        return Path(sealed).with_suffix(".out").exists()

    @staticmethod
    def the_header_of(sealed: str) -> dict[str, Any]:
        header = read_header(Path(sealed))
        return {
            "created_at": header.created_at.isoformat(),
            "schema_version": header.schema_version,
            "memory_kib": header.memory_kib,
            "iterations": header.iterations,
            "parallelism": header.parallelism,
            "chunk_bytes": header.chunk_bytes,
            "salt_bytes": len(header.salt),
            "nonce_prefix_bytes": len(header.nonce_prefix),
        }

    @staticmethod
    def reading_the_header_says(sealed: str) -> str:
        try:
            read_header(Path(sealed))
        except CryptoError as error:
            return error.code
        return "ok"

    @staticmethod
    def it_looks_encrypted(path: str) -> bool:
        return looks_encrypted(Path(path))

    @staticmethod
    def the_salt_of(sealed: str) -> str:
        return read_header(Path(sealed)).salt.hex()

    @staticmethod
    def the_nonce_prefix_of(sealed: str) -> str:
        return read_header(Path(sealed)).nonce_prefix.hex()

    # -- damaging one -------------------------------------------------------------

    def _parts(self, sealed: str) -> tuple[bytes, bytes, list[bytes]]:
        """The authenticated prefix, the check record, and every data record."""
        raw = Path(sealed).read_bytes()
        header = read_header(Path(sealed))
        prefix_length = len(_header_bytes(header))
        prefix = raw[:prefix_length]
        check = raw[prefix_length : prefix_length + TAG_BYTES]
        body = raw[prefix_length + TAG_BYTES :]
        record = header.chunk_bytes + TAG_BYTES
        records = [body[i : i + record] for i in range(0, len(body), record)]
        return prefix, check, records

    def records_in(self, sealed: str) -> int:
        """How many data records the file holds, so a test can say it has more than one."""
        return len(self._parts(sealed)[2])

    def _rebuilt(self, sealed: str, records: list[bytes], label: str) -> str:
        prefix, check, _ = self._parts(sealed)
        target = Path(sealed).with_name(f"{label}-{Path(sealed).name}")
        target.write_bytes(prefix + check + b"".join(records))
        return str(target)

    def a_copy_with_two_chunks_swapped(self, sealed: str) -> str:
        """The first two data records exchanged, so their counters no longer line up."""
        records = self._parts(sealed)[2]
        if len(records) < 2:
            raise ValueError("the file has only one data record; use a smaller chunk size")
        swapped = [records[1], records[0], *records[2:]]
        return self._rebuilt(sealed, swapped, "swapped")

    def a_copy_with_a_chunk_dropped(self, sealed: str) -> str:
        """One record removed from the middle, which shifts every counter after it."""
        records = self._parts(sealed)[2]
        if len(records) < 3:
            raise ValueError("the file has too few records to drop one from the middle")
        return self._rebuilt(sealed, [records[0], *records[2:]], "dropped")

    def a_copy_cut_at_a_record_boundary(self, sealed: str) -> str:
        """The final record removed, so the file ends on one that does not claim to be last."""
        records = self._parts(sealed)[2]
        if len(records) < 2:
            raise ValueError("the file has only one data record; use a smaller chunk size")
        return self._rebuilt(sealed, records[:-1], "boundary")

    def a_copy_cut_inside_a_record(self, sealed: str) -> str:
        raw = Path(sealed).read_bytes()
        target = Path(sealed).with_name(f"short-{Path(sealed).name}")
        target.write_bytes(raw[: len(raw) - TAG_BYTES - 7])
        return str(target)

    def a_copy_with_bytes_appended(self, sealed: str) -> str:
        target = Path(sealed).with_name(f"longer-{Path(sealed).name}")
        target.write_bytes(Path(sealed).read_bytes() + b"\x00" * 32)
        return str(target)

    def a_copy_with_a_flipped_byte(self, sealed: str) -> str:
        data = bytearray(Path(sealed).read_bytes())
        data[-40] ^= 0xFF
        target = Path(sealed).with_name(f"flipped-{Path(sealed).name}")
        target.write_bytes(bytes(data))
        return str(target)

    def a_copy_whose_header_asks_for(self, sealed: str, **changes: Any) -> str:
        """A copy whose plaintext header has been edited, as an attacker's would be."""
        import base64
        import json
        import struct

        prefix, check, records = self._parts(sealed)
        version = prefix[len(MAGIC)]
        length = struct.unpack(">I", prefix[len(MAGIC) + 1 : len(MAGIC) + 5])[0]
        raw = json.loads(prefix[len(MAGIC) + 5 : len(MAGIC) + 5 + length])
        for key, value in changes.items():
            raw[key] = int(value) if str(value).lstrip("-").isdigit() else value
        payload = json.dumps(raw, indent=2, sort_keys=True).encode("utf-8")
        rebuilt = MAGIC + bytes([version]) + struct.pack(">I", len(payload)) + payload
        target = Path(sealed).with_name(f"header-{Path(sealed).name}")
        target.write_bytes(rebuilt + check + b"".join(records))
        assert base64.b64decode(str(raw["salt"]))  # the salt is still well formed
        return str(target)

    def a_copy_claiming_a_newer_format(self, sealed: str) -> str:
        data = bytearray(Path(sealed).read_bytes())
        data[len(MAGIC)] = 99
        target = Path(sealed).with_name(f"newer-{Path(sealed).name}")
        target.write_bytes(bytes(data))
        return str(target)

    def a_file_that_is_not_encrypted_at_all(self) -> str:
        target = self._work() / "plain.txt"
        target.write_text("this is not an encrypted backup", encoding="utf-8")
        return str(target)

    def a_copy_cut_inside_the_header(self, sealed: str) -> str:
        """An encrypted file whose header never finishes.

        Kept just past the magic bytes, so the format is recognised and then runs out. This is
        the other thing `not_encrypted` means, and the one a person reads a sentence about.
        """
        data = Path(sealed).read_bytes()
        target = Path(sealed).with_name(f"cut-header-{Path(sealed).name}")
        target.write_bytes(data[: len(MAGIC) + 2])
        return str(target)
