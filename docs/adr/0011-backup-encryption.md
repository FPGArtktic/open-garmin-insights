# 0011. The backup encryption is specified, not designed

Status: Proposed

Date: 2026-12-18

## Context

An encrypted backup is the only file this application writes that is meant to
survive on a disk it does not control, and the only one whose contents a
password is supposed to protect. The default backup folder sits under the user's
Documents folder, which on Windows is often inside OneDrive, so a backup
routinely ends up on somebody else's server (see
[the database notes](../dev/database.md#where-the-file-lives)).

Backup is the one milestone-2 feature with a security trade-off and no ADR,
against the rule in [CONTRIBUTING.md](../../CONTRIBUTING.md) that a dependency,
a data format or a security trade-off each need one. This is all three.

What the published tree said before this ADR: one row of the stack table in
[architecture.md](../dev/architecture.md) naming `argon2-cffi` and
`cryptography`, and a list of required test outcomes in
[testing.md](../dev/testing.md) — an encrypted round trip, a wrong password
rejected, a truncated or modified file detected.

Those outcomes are necessary and they are not sufficient. Every one of them is
satisfied by a construction that is nonetheless broken: a file encrypted with
one nonce reused across its chunks round-trips perfectly, rejects a wrong
password, and detects truncation, while leaking the plaintext to anyone who
holds two such files. The outcome tests pass and the file is not protected. So
the construction has to be written down, not left to whoever writes the code.

## Decision

**Use the construction below as specified. Do not design a scheme, and do not
implement primitives.**

Key derivation:

- Argon2id, through `argon2.low_level.hash_secret_raw` from `argon2-cffi`.
- A 32-byte key, from a random 16-byte salt generated **per file**.
- Parameters at least memory 64 MiB, iterations 3, parallelism 4 — the second
  recommended set in RFC 9106.
- The parameters are stored in the header, so they can be raised later without
  making existing files unreadable.

Encryption:

- AES-256-GCM, through `AESGCM` from `cryptography`.
- Applied in 1 MiB chunks under the STREAM construction, so a large file is
  never held in memory whole and a truncated file is detected rather than
  decrypted to a short but valid database.
- The 96-bit nonce is a 7-byte per-file random prefix, a 4-byte chunk counter
  and a 1-byte last-chunk flag. The last-chunk flag is what makes truncation
  detectable: a file cut short ends on a chunk that does not claim to be last.
- Because every file has its own salt, every file has its own key, so a nonce
  cannot repeat across files even though the counter restarts at zero.

The header:

- Plaintext: magic bytes, format version, KDF identifier and parameters, salt,
  nonce prefix, creation time, schema version.
- **Authenticated as associated data.** Without this the stored KDF parameters
  can be edited down and the file re-derived against a weaker key.
- The creation time is readable without the password, which is what lets the
  application notice a newer backup in the folder without being able to open it.

The password, which is the key derivation's only secret input:

- **At least 12 characters, entered twice, and no composition rules** — no
  required digit, no required symbol. Composition rules push people toward
  `Password1!` and are worth less than four more characters. A strength hint is
  shown; it never blocks.
- Raising the Argon2id parameters cannot rescue a four-character password, which
  is why a floor exists at all.
- **Changing the password affects new files only.** An existing file keeps the
  password it was written with until rotation overwrites it, because re-keying
  every file in a cloud folder would mean rewriting all of them, and a failure
  part-way through would leave the set unopenable by either password.

Failure behaviour:

- A wrong password and a corrupt file give distinct messages where the format
  can tell them apart.
- Partially decrypted data is never written out or returned.

Primitives:

- Standard only. No Rijndael variant outside the AES standard — no larger block
  size, no changed round count — no modified cipher, and no cipher cascade.
- **Extra margin comes from raising the Argon2id parameters, not from altering
  the cipher.** A cascade of two ciphers is not twice as strong; it is two
  implementations to get wrong.

## Consequences

- The construction is fixed, so a reviewer can check the code against this file
  rather than against their own judgement.
- Argon2id at 64 MiB costs roughly that much memory per derivation. That is
  acceptable against the 250 MB idle budget because a derivation happens once
  per file, not per chunk, and the reference machine has 16 GB.
- Raising the parameters later is safe by construction, since each file carries
  the parameters it was written with.
- Test outcomes alone cannot prove the construction is right. The tests that
  [testing.md](../dev/testing.md) already requires stay necessary; a review
  against this document is what checks the rest. Nonce reuse in particular has
  no test that fails: it has to be read for.
- None of this is implemented. Backup lands in milestone 2, and this ADR stays
  **Proposed** until the code exists to accept it against.
