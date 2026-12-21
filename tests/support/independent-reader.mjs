/**
 * A second, independent reader of the encrypted-backup format.
 *
 * Written from the format as `docs/adr/0011-backup-encryption.md` and
 * `docs/dev/security.md` describe it, not from `crypto.py`, and deliberately in
 * another language. The point is redundancy: a round trip through one
 * implementation passes just as happily when both halves are wrong in the same
 * way, and that is exactly the failure a backup format cannot afford, because
 * the day it is noticed is the day somebody needs the backup.
 *
 * What this is independent of, and what it is not. It is an independent reading
 * of the FORMAT: the framing, the nonce layout, the big-endian chunk counter,
 * the last-chunk flag, the header as associated data and the empty check record
 * are all re-derived here from the written description, sharing no line with
 * `crypto.py`. It is NOT an independent AES-GCM: Node's `crypto` and Python's
 * `cryptography` both call OpenSSL, so for the cipher itself these are two
 * interfaces to one engine and an OpenSSL defect would be invisible to their
 * agreement. The published vectors in `tests/data/vectors/` are what covers the
 * primitives; this file is what covers the format. See `docs/dev/security.md`
 * section 7 before claiming more for it than that.
 *
 * Node's own `crypto` is used: `argon2Sync` for the key and `aes-256-gcm` for
 * the records. No dependency is added, Node being a development dependency of
 * this repository already.
 *
 * Reads a file and writes its plaintext to stdout. Exits non-zero with a word
 * on stderr if the file does not verify.
 *
 *     node tests/support/independent-reader.mjs <file> <password>
 *     OGI_KEY=<64 hex characters> node tests/support/independent-reader.mjs <file>
 *
 * The second form hands the key straight in and skips Argon2. It exists because
 * `crypto.argon2Sync` arrived in Node 24.7 and is still a release candidate, so
 * a suite that needed it for every test would break on an API this project does
 * not control, for reasons that have nothing to do with this format. The record
 * layout, the nonces, the associated data and the chunking -- everything this
 * reader exists to check a second time -- are tested through that form on any
 * Node. The key derivation is checked separately, against RFC 9106, on both
 * implementations. Nothing goes untested either way; the two questions are just
 * asked where each can be asked reliably.
 */
import { readFileSync, writeSync } from 'node:fs'
import { argon2Sync, createDecipheriv } from 'node:crypto'

const MAGIC = Buffer.from('OGIBAK', 'ascii')
const NONCE_PREFIX_BYTES = 7
const TAG_BYTES = 16
const CHECK_COUNTER = 0

function fail(word) {
  process.stderr.write(`${word}\n`)
  process.exit(2)
}

/** prefix (7) || counter (4, big-endian) || 1 for the last record, else 0. */
function nonce(prefix, counter, last) {
  const tail = Buffer.alloc(5)
  tail.writeUInt32BE(counter, 0)
  tail[4] = last ? 1 : 0
  return Buffer.concat([prefix, tail])
}

function open(key, iv, body, associated) {
  const ciphertext = body.subarray(0, body.length - TAG_BYTES)
  const tag = body.subarray(body.length - TAG_BYTES)
  const decipher = createDecipheriv('aes-256-gcm', key, iv)
  decipher.setAAD(associated)
  decipher.setAuthTag(tag)
  const out = Buffer.concat([decipher.update(ciphertext), decipher.final()])
  return out
}

const [file, password] = process.argv.slice(2)
const givenKey = process.env.OGI_KEY
if (!file || (password === undefined && !givenKey)) fail('usage')

const raw = readFileSync(file)
if (raw.length < MAGIC.length + 5) fail('not_encrypted')
if (!raw.subarray(0, MAGIC.length).equals(MAGIC)) fail('not_encrypted')

const formatVersion = raw[MAGIC.length]
if (formatVersion !== 1) fail('unsupported_format')

const headerLength = raw.readUInt32BE(MAGIC.length + 1)
const headerStart = MAGIC.length + 5
const headerEnd = headerStart + headerLength
if (raw.length < headerEnd) fail('not_encrypted')

// Everything up to and including the header is the associated data, so a header
// edited after the fact breaks every record rather than only the first.
const associated = raw.subarray(0, headerEnd)
const header = JSON.parse(raw.subarray(headerStart, headerEnd).toString('utf8'))
if (header.kdf !== 'argon2id') fail('header_unreadable')

const salt = Buffer.from(header.salt, 'base64')
const prefix = Buffer.from(header.nonce_prefix, 'base64')
if (prefix.length !== NONCE_PREFIX_BYTES) fail('header_unreasonable')

let key
if (givenKey) {
  key = Buffer.from(givenKey, 'hex')
  if (key.length !== 32) fail('bad_key')
} else {
  if (typeof argon2Sync !== 'function') fail('no_argon2')
  key = Buffer.from(
    argon2Sync('argon2id', {
      message: Buffer.from(password, 'utf8'),
      nonce: salt,
      passes: header.iterations,
      memory: header.memory_kib,
      parallelism: header.parallelism,
      tagLength: 32,
      version: 19,
    }),
  )
}

let at = headerEnd
// Record zero is empty and exists so that a wrong password is told apart from a
// damaged file: it fails before any payload has been touched.
try {
  open(key, nonce(prefix, CHECK_COUNTER, false), raw.subarray(at, at + TAG_BYTES), associated)
} catch {
  fail('wrong_password')
}
at += TAG_BYTES

const pieces = []
let counter = 1
let sawLast = false
while (at < raw.length) {
  const size = Math.min(header.chunk_bytes + TAG_BYTES, raw.length - at)
  const body = raw.subarray(at, at + size)
  // Which record is the last is a bit inside the nonce, so it cannot be moved
  // or dropped without the tag failing. Both are tried, and only one can work.
  let plain = null
  for (const last of [false, true]) {
    try {
      plain = open(key, nonce(prefix, counter, last), body, associated)
      sawLast = last
      break
    } catch {
      /* the other flag, then */
    }
  }
  if (plain === null) fail('damaged')
  pieces.push(plain)
  at += size
  counter += 1
  if (sawLast) break
}
if (!sawLast) fail('truncated')
if (at !== raw.length) fail('trailing_bytes')

writeSync(1, Buffer.concat(pieces))
