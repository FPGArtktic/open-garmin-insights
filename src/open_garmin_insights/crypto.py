"""Encrypting a backup, exactly as specified and nothing more.

This module derives a key from a password and encrypts or decrypts a file with it. It designs
nothing and implements no primitive: the construction is fixed by
``docs/adr/0011-backup-encryption.md``, and the reason it is fixed there rather than left to this
file is that every outcome a test can check is satisfied by constructions that are broken. A file
encrypted with one nonce reused across its chunks round-trips perfectly, rejects a wrong password
and detects truncation, while leaking its plaintext to anyone holding two such files.

So read this against that ADR, not against judgement.

Describes: this module. See ``docs/adr/0011-backup-encryption.md``.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import os
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO

from argon2.exceptions import HashingError
from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

#: Six bytes that say what the file is, then one byte of format version. A reader checks this
#: before anything else, so a plain ZIP and an encrypted backup are never confused.
MAGIC = b"OGIBAK"
FORMAT_VERSION = 1

#: RFC 9106's second recommended parameter set, which is what the ADR requires. ``memory_kib`` is
#: in kibibytes: 65536 is the 64 MiB asked for, and passing 64 would be four orders of magnitude
#: too weak while satisfying every test.
MEMORY_KIB = 65536
ITERATIONS = 3
PARALLELISM = 4
KEY_BYTES = 32
SALT_BYTES = 16

#: Seven bytes of the 96-bit nonce are random per file, four are the chunk counter and one is the
#: last-chunk flag. A fresh salt per file means a fresh key per file, so the counter restarting at
#: zero cannot repeat a nonce across files.
NONCE_PREFIX_BYTES = 7
TAG_BYTES = 16
CHUNK_BYTES = 1024 * 1024

#: Counter 0 is the check record: an empty plaintext over the header, which is what tells a wrong
#: password from a damaged file. Data chunks start at 1.
CHECK_COUNTER = 0
FIRST_DATA_COUNTER = 1

#: Caps for a header read before anything in it is authenticated — it has to be, since the key
#: comes from it. Without them a file could ask for enough memory to stop the application dead.
MAX_MEMORY_KIB = 1024 * 1024
MAX_ITERATIONS = 10
MAX_PARALLELISM = 16
MAX_CHUNK_BYTES = 8 * 1024 * 1024
MIN_CHUNK_BYTES = 1024
MAX_SALT_BYTES = 64
MAX_HEADER_BYTES = 64 * 1024

#: The shortest password accepted. No composition rules: a required digit and symbol push people
#: towards ``Password1!``, which is worth less than four more characters.
MIN_PASSWORD_LENGTH = 12


class CryptoError(RuntimeError):
    """Something is wrong with the file or the password. ``code`` is what the interface shows."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


@dataclass(frozen=True, slots=True)
class Header:
    """What an encrypted backup says about itself without being opened."""

    format_version: int
    memory_kib: int
    iterations: int
    parallelism: int
    salt: bytes
    nonce_prefix: bytes
    chunk_bytes: int
    created_at: dt.datetime
    schema_version: int

    def to_json(self) -> str:
        return json.dumps(
            {
                "format": "open-garmin-insights-backup-encrypted",
                "format_version": self.format_version,
                "kdf": "argon2id",
                "memory_kib": self.memory_kib,
                "iterations": self.iterations,
                "parallelism": self.parallelism,
                "salt": base64.b64encode(self.salt).decode("ascii"),
                "nonce_prefix": base64.b64encode(self.nonce_prefix).decode("ascii"),
                "chunk_bytes": self.chunk_bytes,
                "created_at": self.created_at.isoformat(),
                "schema_version": self.schema_version,
            },
            indent=2,
            sort_keys=True,
        )


def _nonce(prefix: bytes, counter: int, last: bool) -> bytes:
    """The 96-bit nonce for one record: prefix, counter, last-chunk flag."""
    if not 0 <= counter < 2**32:
        raise CryptoError("too_long", "the file needs more chunks than the counter can number")
    return prefix + struct.pack(">I", counter) + (b"\x01" if last else b"\x00")


def derive_key(password: str, header: Header) -> bytes:
    """Argon2id, with the parameters the file itself carries.

    Argon2 has limits of its own that the caps above do not cover — memory below eight kibibytes
    per lane is refused outright, for instance — and they arrive as ``HashingError``. A file
    asking for something Argon2 will not do is a header this build cannot use, which is the same
    answer as a header asking for too much.
    """
    try:
        return hash_secret_raw(
            secret=password.encode("utf-8"),
            salt=header.salt,
            time_cost=header.iterations,
            memory_cost=header.memory_kib,
            parallelism=header.parallelism,
            hash_len=KEY_BYTES,
            type=Type.ID,
        )
    except HashingError as error:
        raise CryptoError(
            "header_unreasonable", f"the header's key derivation parameters are refused: {error}"
        ) from error


def _header_bytes(header: Header) -> bytes:
    """The authenticated prefix of the file: magic, length, header. Used as associated data."""
    payload = header.to_json().encode("utf-8")
    return MAGIC + bytes([header.format_version]) + struct.pack(">I", len(payload)) + payload


def check_password(password: str) -> None:
    """Refuse a password the rules do not allow. Length only, by design."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise CryptoError(
            "password_too_short",
            f"a backup password is at least {MIN_PASSWORD_LENGTH} characters",
        )


def encrypt_file(
    source: Path,
    destination: Path,
    password: str,
    *,
    created_at: dt.datetime,
    schema_version: int,
    chunk_bytes: int = CHUNK_BYTES,
) -> Header:
    """Encrypt *source* into *destination* and return the header that was written.

    The creation time and the schema version go into the plaintext header on purpose: the
    application has to be able to see how old a backup in a folder is without holding its
    password, or the "a newer backup is available" check cannot work at all.
    """
    check_password(password)
    if not MIN_CHUNK_BYTES <= chunk_bytes <= MAX_CHUNK_BYTES:
        raise CryptoError("bad_chunk_size", f"chunk size {chunk_bytes} is outside what is allowed")
    header = Header(
        format_version=FORMAT_VERSION,
        memory_kib=MEMORY_KIB,
        iterations=ITERATIONS,
        parallelism=PARALLELISM,
        salt=os.urandom(SALT_BYTES),
        nonce_prefix=os.urandom(NONCE_PREFIX_BYTES),
        chunk_bytes=chunk_bytes,
        created_at=created_at.astimezone(dt.UTC),
        schema_version=schema_version,
    )
    associated = _header_bytes(header)
    cipher = AESGCM(derive_key(password, header))

    with source.open("rb") as plain, destination.open("wb") as sealed:
        sealed.write(associated)
        # Counter 0, empty: this is what answers "wrong password" rather than "damaged file".
        sealed.write(
            cipher.encrypt(_nonce(header.nonce_prefix, CHECK_COUNTER, False), b"", associated)
        )
        counter = FIRST_DATA_COUNTER
        pending = plain.read(chunk_bytes)
        while True:
            # One chunk is held back so the writer knows which one is last. A payload that
            # divides evenly, or is empty, therefore ends with an empty final record rather than
            # with no final record at all.
            following = plain.read(chunk_bytes)
            last = following == b""
            sealed.write(
                cipher.encrypt(_nonce(header.nonce_prefix, counter, last), pending, associated)
            )
            if last:
                break
            pending = following
            counter += 1
    return header


def _read_exactly(handle: BinaryIO, count: int, what: str) -> bytes:
    data = handle.read(count)
    if len(data) != count:
        raise CryptoError("not_encrypted", f"the file ends before its {what}")
    return data


def _header_from(raw: Any, version: int) -> Header:
    """Check a header's shape and limits, before anything derived from it is trusted."""
    if not isinstance(raw, dict):
        raise CryptoError("not_encrypted", "the header is not an object")
    try:
        memory_kib = int(raw["memory_kib"])
        iterations = int(raw["iterations"])
        parallelism = int(raw["parallelism"])
        chunk_bytes = int(raw["chunk_bytes"])
        salt = base64.b64decode(str(raw["salt"]), validate=True)
        nonce_prefix = base64.b64decode(str(raw["nonce_prefix"]), validate=True)
        created_at = dt.datetime.fromisoformat(str(raw["created_at"]))
        schema_version = int(raw["schema_version"])
    except (KeyError, TypeError, ValueError) as error:
        raise CryptoError("header_unreadable", f"the header is incomplete: {error}") from error
    if str(raw.get("kdf")) != "argon2id":
        raise CryptoError("header_unreadable", f"unknown key derivation {raw.get('kdf')!r}")
    reasonable = (
        0 < memory_kib <= MAX_MEMORY_KIB
        and 0 < iterations <= MAX_ITERATIONS
        and 0 < parallelism <= MAX_PARALLELISM
        and MIN_CHUNK_BYTES <= chunk_bytes <= MAX_CHUNK_BYTES
        and 0 < len(salt) <= MAX_SALT_BYTES
        and len(nonce_prefix) == NONCE_PREFIX_BYTES
    )
    if not reasonable:
        raise CryptoError(
            "header_unreasonable",
            "the header asks for key derivation parameters outside what this build will attempt",
        )
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=dt.UTC)
    return Header(
        format_version=version,
        memory_kib=memory_kib,
        iterations=iterations,
        parallelism=parallelism,
        salt=salt,
        nonce_prefix=nonce_prefix,
        chunk_bytes=chunk_bytes,
        created_at=created_at.astimezone(dt.UTC),
        schema_version=schema_version,
    )


def read_header(path: Path) -> Header:
    """The plaintext header, with no password and without reading the data.

    This is how a backup's age is learned in a cloud folder whose password the application does
    not hold, which the rotation in ADR 0012 depends on.
    """
    try:
        with path.open("rb") as sealed:
            if _read_exactly(sealed, len(MAGIC), "magic bytes") != MAGIC:
                raise CryptoError("not_encrypted", "the file does not begin with the magic bytes")
            version = _read_exactly(sealed, 1, "format version")[0]
            if version > FORMAT_VERSION:
                raise CryptoError(
                    "encryption_too_new",
                    f"the file is written in format version {version}; "
                    f"this build knows {FORMAT_VERSION}",
                )
            length = struct.unpack(">I", _read_exactly(sealed, 4, "header length"))[0]
            if length > MAX_HEADER_BYTES:
                raise CryptoError("header_unreasonable", f"the header claims to be {length} bytes")
            payload = _read_exactly(sealed, length, "header")
    except OSError as error:
        raise CryptoError("not_encrypted", str(error)) from error
    try:
        raw = json.loads(payload)
    except json.JSONDecodeError as error:
        raise CryptoError("header_unreadable", "the header is not JSON") from error
    return _header_from(raw, version)


def looks_encrypted(path: Path) -> bool:
    """Whether the file starts with the magic bytes. Cheap, and never raises."""
    try:
        with path.open("rb") as handle:
            return handle.read(len(MAGIC)) == MAGIC
    except OSError:
        return False


def decrypt_file(source: Path, destination: Path, password: str) -> Header:
    """Decrypt *source* into *destination*, or say which way it is wrong.

    Nothing partially decrypted is ever left behind: a failure removes the destination before it
    raises, so a caller cannot mistake half a database for a whole one.
    """
    header = read_header(source)
    associated = _header_bytes(header)
    cipher = AESGCM(derive_key(password, header))
    record = header.chunk_bytes + TAG_BYTES
    try:
        with source.open("rb") as sealed, destination.open("wb") as plain:
            sealed.seek(len(associated))
            check = _read_exactly(sealed, TAG_BYTES, "check record")
            try:
                cipher.decrypt(_nonce(header.nonce_prefix, CHECK_COUNTER, False), check, associated)
            except InvalidTag as error:
                # The header is authenticated, so editing it looks exactly like a wrong password.
                # Saying so is honest; claiming to tell them apart would not be.
                raise CryptoError(
                    "wrong_password", "wrong password, or the file's header has been changed"
                ) from error
            counter = FIRST_DATA_COUNTER
            pending = sealed.read(record)
            while True:
                following = sealed.read(record)
                last = following == b""
                try:
                    plain.write(
                        cipher.decrypt(
                            _nonce(header.nonce_prefix, counter, last), pending, associated
                        )
                    )
                except InvalidTag as error:
                    raise CryptoError(
                        "corrupt_file",
                        "the encrypted file has been damaged, truncated or added to",
                    ) from error
                if last:
                    break
                pending = following
                counter += 1
    except CryptoError:
        destination.unlink(missing_ok=True)
        raise
    except OSError as error:
        destination.unlink(missing_ok=True)
        raise CryptoError("corrupt_file", str(error)) from error
    return header


__all__ = [
    "CHUNK_BYTES",
    "FORMAT_VERSION",
    "ITERATIONS",
    "MAGIC",
    "MEMORY_KIB",
    "MIN_PASSWORD_LENGTH",
    "PARALLELISM",
    "CryptoError",
    "Header",
    "check_password",
    "decrypt_file",
    "derive_key",
    "encrypt_file",
    "looks_encrypted",
    "read_header",
]
