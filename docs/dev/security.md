# Security target

Three lines: what this application protects, from whom, and how that is
enforced in the code rather than merely intended. Written in the vocabulary of
Common Criteria (ISO/IEC 15408) because that vocabulary forces each claim to
name an enforcement point and the evidence for it.

Describes: `crypto.py`, `http.py`, `backup.py`, `cloud.py`, `db.py`,
`garmin/auth.py`, `api/`, `route_export.py`, `mcp_server.py`, and the suites `crypto.robot`,
`crypto_vectors.robot`, `offline.robot`, `backup.robot`, `cloud.robot`,
`garmin_sync.robot` and `garmin_api.robot`.

---

## What this document is, and what it is not

**It is a self-assessment.** It borrows the structure of a Common Criteria
Security Target — assets, assumptions, threats, objectives, requirements, and an
architecture argument — because that structure is public methodology and it is
good at exposing the claim nobody can back.

**It is not an evaluation.** There is no evaluation body, no laboratory, no
Evaluation Assurance Level, no certificate, and no Protection Profile
conformance. Nothing here has been reviewed by anyone outside this project. No
part of this application is FIPS 140-3 validated, Common Criteria certified, or
assessed against any national scheme.

It has also had **no independent security audit**, no cryptographic review, no
penetration test, and no side-channel analysis. Where this document says a
property is enforced, it means a named line of code enforces it and a named test
fails when that line is removed. That is a real claim and a modest one. Treat
any stronger reading as unsupported.

---

## 1. The target of evaluation

One process on one person's computer, started by that person, serving their own
data back to their own browser.

**Inside the boundary**

- The Python process: the HTTP API, the MCP endpoint, the scheduler, and the one
  DuckDB connection that owns the database file.
- The database file, the backup files, and the plain exports it writes.
- The frontend it serves, running in that person's browser on `127.0.0.1`.

**Outside the boundary, and relied upon** — see the assumptions below

- The operating system, its user accounts and its file permissions.
- The OS keyring, where the backup password is stored when the user consents,
  and the Claude API key when the user stores one.
- The browser.
- Any sync client the user points at the backup folder.
- Garmin Connect, Open Food Facts, OpenStreetMap's tile server, and any model
  endpoint the user configures.

---

## 2. Assets

| | What it is | Why it matters |
|---|---|---|
| **A.TRAINING** | Activities, laps, heart rate, and the GPS positions in `activity_record` | A track starts and ends where its owner lives, far more often than not |
| **A.HEALTH** | Sleep, heart-rate variability, body weight, the nutrition diary | Health data about one identifiable person |
| **A.TOKENS** | Garmin session tokens | Stand in for the account itself |
| **A.KEYS** | Model API keys | Spend the user's money if taken |
| **A.PASSWORD** | The backup password | Everything in every encrypted backup follows it |
| **A.BACKUP** | The `.ogibackup` files | A whole copy of all of the above, in a folder that may be synchronised off the machine |

---

## 3. Assumptions

Stated because each one is a thing this application **cannot** do anything
about. A document that left them out would be claiming more than it can deliver.

- **A.OS** — The operating system and the user's account are not compromised.
  Any program running as that user can read the database directly.
- **A.PHYSICAL** — The machine is not in hostile hands. There is no full-disk
  encryption here and none is claimed; the live database is not encrypted at
  rest.
- **A.BROWSER** — The browser is not hostile and no hostile extension is
  installed. The interface is served without authentication because it is
  reachable only from the machine itself; another site in the same browser is
  a threat of its own (T.OTHER_PAGE), not covered by this assumption.
- **A.SYNC** — If the user points the backup folder at a sync client, that
  client and the service behind it do what they say. The encryption exists
  precisely so that this assumption has to carry less weight.
- **A.PASSWORD_CHOICE** — The user chooses a password that is theirs alone and
  keeps it somewhere they will still have it. A lost password is unrecoverable
  and the interface says so before the first encrypted backup is written.

---

## 4. Threats

- **T.BACKUP_READ** — Someone obtains a backup file: from a synchronised folder,
  a shared drive, a stolen laptop, a cloud account breach. Without the password
  it must tell them nothing beyond when it was made and which schema it holds.
- **T.BACKUP_TAMPER** — A backup is altered, truncated, or has its records
  reordered, and is then restored. It must be refused, not partially applied.
- **T.LEAK_OUT** — Data leaves the machine when the user believes it cannot:
  a request in offline mode, a model call they did not expect, telemetry.
- **T.SECRET_SPREAD** — A token, an API key or the backup password ends up
  somewhere it was never meant to be: the database, a log file, a backup, a
  plain export, the repository.
- **T.INVENTED_FIGURE** — A model writes an energy or macronutrient value into
  the diary as though it had been measured. This is a data-integrity threat, not
  a confidentiality one, and it is the one this application is strictest about.
- **T.SURPRISE_DISCLOSURE** — The user exports or shares something that contains
  more than they realised: their home address in a GPS track, their whole
  database in a readable file.
- **T.OTHER_PAGE** — A page on another site, open in the same browser, has the
  browser send a request to this server: a form or a script posting to the
  loopback address, or a name of its own made to resolve to it (DNS rebinding).
  The browser carries no credential here, because there is none, so whatever
  such a request reaches, it reaches as the user.
- **T.QUERY_ESCAPE** — A query sent to `query_sql`, written by a model or by an
  instruction hidden in data the model read, reads a file, a setting, another
  database or a GPS position, writes something, or runs without end.
- **T.ROUTE_SHAPE** — Someone who has only pictures of routes, shared videos or
  images with no coordinates, works out where they start: the shape placed on a
  map by hand, the hidden stretch round its ends measured, the door found.

## 4a. What is explicitly not defended against

The most useful section here, and the one a marketing claim would omit.

- **A compromised operating-system account.** Anything running as that user
  reads the database. There is no defence and none is attempted.
- **Physical access to an unlocked machine**, memory forensics, a cold-boot
  attack, or a process attaching a debugger.
- **Side channels.** No constant-time analysis, no cache-timing work, no
  blinding. Single-user, local, with no attacker on the machine by assumption.
- **A hostile Garmin, Open Food Facts, tile server or model endpoint**, beyond
  refusing non-loopback addresses in offline mode and never trusting a model for
  a number. A tile is checked to be a PNG of at most 1 MiB and is otherwise only
  drawn by the browser as an image.
- **What the tile server learns.** Online, the route map's tiles are fetched from
  OpenStreetMap's tile server by this process, so that server sees the computer's
  internet address and which tiles at which zoom were shown: the area round each
  route that was opened, the hidden ends included, since the tiles under them
  are in view. Nothing of the route itself is sent, and a kept tile is not asked
  for again while it is fresh. The request names the application, its version
  and a way to reach the project (its contact address, or its repository while
  none is set), as the tile policy asks; nothing in it is about the person.
  Offline, nothing is asked. The user guide says
  this in its privacy chapter.
- **Denial of service.** One user, one machine.
- **Key destruction.** Keys and passwords live in Python objects; the
  interpreter's memory is not scrubbed, and `bytes` cannot be reliably wiped.
- **Supply chain.** The lock file is committed and dependencies are pinned, but
  nothing here verifies what upstream shipped.
- **What the guard against other pages leaves open (T.OTHER_PAGE).** Found on
  2026-12-23 and closed the same day by O.OTHER_PAGE_REFUSED, within these limits.
  A program running on this computer as the user needs no page and is let
  through, which is A.OS. A browser that sent neither `Origin` nor
  `Sec-Fetch-Site` would be held by the `Host` check alone; every current browser
  sends both, which was measured from a hostile page in Chromium and in
  Playwright's Firefox 159 on Linux: twenty requests, all refused (ADR 0029 has
  the list). Safari and Edge were not tried. A browser-based MCP
  tool on another loopback port is refused, which is a cost, not a defence gap
  ([ADR 0029](../adr/0029-another-site-is-kept-out.md)).
- **A fixed privacy radius could be inverted (T.ROUTE_SHAPE).** Found on
  2026-12-23 and narrowed the same day, by the owner's choice of remedy. With
  the hidden circle centred on the first or last position, every visible stretch
  of a route started or ended on a circle round home, so three such points fixed
  the door. Measured over the author's own activities in a throwaway copy,
  distances only: the ends of the visible stretches lay 300 to 310 m from the
  start or finish (median 304 m), and of the 26 activities with three or more
  such ends, 24 had every one within 300 to 350 m. Since
  [ADR 0030](../adr/0030-the-hidden-circle-is-shifted-by-a-secret.md) the circle's
  middle is moved off each end by a secret, place-keyed shift of up to half the
  radius, and the circle is widened by as much, so the radius is still a minimum.
  **What remains, measured on synthetic runs (ADR 0030 has every number):**
  - **Closed on 2026-12-24 by the owner's decision: the figures on a share
    video or image gave the door away.** A video's first frame showed the
    distance from the real start to the first drawn point, and an image's total,
    less the drawn length, was both hidden stretches together. Walking back that
    far from the first drawn point missed the door by a median of 22 m (counter)
    and 19 m (totals) on straight synthetic runs, and by 88 m and 81 m on the
    author's own files walking in a straight line, within 50 m about one time in
    five. With anything hidden, the figures now count the drawn route only and
    stand still across a hidden gap (ADR 0030, decision 6); `route_privacy.robot`
    holds both attacks at least the radius from the door.
  - A viewer who fits the circle learns that the door lies within half the
    radius of its middle (150 m by default), and a map narrows that disc.
  - The first drawn stretch points back the way it came, so the street the door
    is on is not hidden; no circle can hide it.
  - A place the viewer knows 100 m from the door teaches part of its shift (the
    guess missed by a median of 52 to 74 m across five latitudes); from 300 m,
    97 to 148 m, little more than an unrelated shift.
  - Two videos made at two radii give two discs whose overlap holds the door.
  - Videos and images made before the change, by development copies only since
    nothing has been released, still give the door away.

---

## 5. Objectives, and where each is enforced

Every row names the code that enforces it and a test that fails without it.
A row with no enforcement point is an intention, not an objective, and does not
belong in this table.

| | Objective | Enforced in | Falsified by |
|---|---|---|---|
| **O.CRYPTO** | A backup is readable only with its password | `crypto.py`: AES-256-GCM, Argon2id | `crypto.robot`, `crypto_vectors.robot` |
| **O.INTEGRITY** | A changed, truncated or reordered backup is refused whole | `crypto.py`: per-record tags over authenticated header | `crypto.robot`: swapped, dropped, cut, appended |
| **O.NO_EGRESS** | Offline mode makes no non-loopback request | `http.py`, one client for all outbound traffic, and `HttpClient.sdk_client` for the two model SDKs; `garmin/auth.py` for the Garmin library, which has its own | `offline.robot`, `garmin_sync.robot`, `garmin_api.robot`, `assistant.robot` |
| **O.NO_SECRETS** | No secret reaches the database, a log, a backup or an export | `backup.py`, `export.py`, `config.py`; keyring only; `garmin/auth.py` drops the Garmin password; the Claude key is passed from the keyring to the SDK and to nothing else | `backup.robot`, `export.robot`, `keyring.robot`, `garmin_sync.robot`, `garmin_api.robot`, `assistant.robot` |
| **O.MEASURED** | No energy or macronutrient figure enters the diary unmeasured | `nutrition/diary.py`: `log_food` takes no such argument; a guess only through `log_food_estimate` and the `log_food_estimates` it delegates to, stored as one | `nutrition.robot`, `ui_nutrition.robot`, `mcp_tools.robot`, `photo_api.robot` |
| **O.PHOTO_STAYS** | A photograph of a meal reaches no other machine and is stored nowhere | `llm/photo.py`: a loopback address, and a client with `local_only` on every request; `api/photo.py`: the raw body in memory, never a spooled form, nothing logged but counts; `PhotoPanel.svelte`: re-drawn as a fresh 640 px JPEG, so the file's metadata stays behind | `photo_api.robot`: Claude, no model, a LAN model online, a redirect, and the files and log searched afterwards; `ui_photo.robot`: a location in the file never arrives |
| **O.NO_POSITION_OUT** | No tool result carries a GPS position | `analytics/training.py` returns none; `query.py` shadows the position columns | `mcp_tools.robot`, `query_sql.robot` |
| **O.ROUTE_ENDS** | No screen is sent a position within the privacy radius of an activity's first or last position, unless the person turned the radius off after being told what that shows; and the hidden area is not centred on either | `analytics/route.py`: removed in DuckDB before the answer is built, round a middle moved by a keyed, place-bound shift and widened to cover the radius, the radius read from the setting and never from the request, a damaged value read as 300; `query.py` and `export.py` keep the key out of a query and a plain export; `RoutePrivacyPanel.svelte`: "off" only through a dialog that names the consequence ([ADR 0027](../adr/0027-the-route-and-its-privacy-radius.md), [ADR 0030](../adr/0030-the-hidden-circle-is-shifted-by-a-secret.md)) | `route.robot`: the nearest point sent, measured by a second haversine; a radius in the query ignored; damaged settings; `route_privacy.robot`: a fitted middle, an average of many runs, a known place, a door on the grid and two radii, none of which finds the door, and the radius held at four places and ten keys; `ui_route.robot`: a cancelled "off" changes nothing |
| **O.PAGE_WRITES_EXPORTS** | A route video or image is written to disk only when a page sends it declared as a file, which a form on another site cannot do without the server's permission, never given | `api/activities.py`: the content type is one of four that no HTML form can send, or the request is refused before anything is read; `route_export.py`: the kind read from the first bytes, a name the server chooses, a partial file renamed into place ([ADR 0028](../adr/0028-the-route-video-and-image.md)) | `route.robot`: the three form content types and none at all are refused and leave the folder empty; anything that is not a PNG, an MP4 or a WebM leaves nothing behind |
| **O.OTHER_PAGE_REFUSED** | A page on another site, open in the same browser, can neither read nor change anything through the server, whether it posts to `127.0.0.1` or rebinds a name of its own to it | `guard.py`, in front of every route: a `Host` that is not a loopback name is refused (421); a write whose `Origin` is not the page's own scheme, name and port is refused (403); for `/api` and `/mcp`, a `Sec-Fetch-Site` other than `same-origin` or `none` is refused (403). The MCP SDK's own `Host` check stays behind it ([ADR 0029](../adr/0029-another-site-is-kept-out.md)) | `guard.robot`: a foreign Host on the interface, the API and MCP; a name that only starts like a loopback one; five foreign origins refused and the setting unchanged; cross-site and same-site reads refused, on `/api` and on `/mcp` with no `Origin`; the SDK alone still refusing; `off.robot`: a cross-site barcode lookup refused before any request leaves |
| **O.QUERY_CONFINED** | `query_sql` reads the person's own tables and nothing else, writes nothing, and ends | `query.py`: parser, walk, views, read-only transaction, bounds ([ADR 0021](../adr/0021-query-sql.md)) | `query_sql.robot`, each layer red-proved on its own |
| **O.INFORMED** | The user is told what a file will contain before it is written | the export dialog and `README.txt` inside the archive | `ui_data.robot`, `export.robot` |
| **O.LOCAL_ONLY** | The application is unreachable from another machine | `config.py`: `HOST`, used by `app.py` and the MCP mount | `startup.robot`: the bind address is a loopback one |

---

## 6. Security architecture (ADV_ARC)

The argument that the objectives above cannot simply be stepped around. Four
properties, each with the single place that enforces it.

### 6.1 Non-bypassability

A rule enforced in two places is a rule enforced in neither, because the day
someone adds a third they will not know. Each of these has exactly one gate.

- **All outbound traffic goes through `http.py`.** Offline mode is one check in
  one module. The threat is not a caller who means harm; it is a caller added
  later who does not know the rule exists. `offline.robot` asserts that a
  non-loopback request raises, and that discovery of a local model is allowed
  because a loopback address is not a network service.

  **"Nothing else opens a socket" was not true until it was measured.** DuckDB
  had a road of its own: `read_parquet('https://...')` makes it load `httpfs`,
  fetching that extension from the extension repository first if it is missing,
  and then fetch the file. Neither request is `http.py`, so neither was refused
  offline and neither was logged. Measured against a closed port, the unguarded
  connection spent 0.97 s and reported `Could not connect to server error for
  HTTP HEAD` — it really tried.

  `db.py` closes it by turning `autoinstall_known_extensions` and
  `autoload_known_extensions` off on every connection and every cursor, which
  leaves only the extensions compiled into the binary — `core_functions`, `icu`,
  `json` and `parquet`, all STATICALLY_LINKED, which is everything this
  application uses. `enable_external_access` stays **on**, because it governs
  local files too and the backup, the plain export and the Parquet import all
  need those. Four tests in `offline.robot` hold it: the refusal arrives in
  under 0.5 s and names the missing extension; the two settings are off while
  the third is on; nothing outside the binary is loaded after an attempt, asked
  of the connection that made it rather than a fresh one; and the guard survives
  `replace_file`, the third place a connection is made and the one a restore
  goes through.

  **The Garmin library is a third road, and it cannot go through `http.py`.**
  `garminconnect` makes its requests with `curl_cffi`, which imitates a browser's
  TLS handshake because Garmin refuses clients that do not; routing it through
  `httpx` would make it fail, not make it safe. So it has a gate of its own, in
  `garmin/auth.py`, and only one: `build()` is the single place the library is
  imported and constructed, and it refuses in offline mode **before the
  import**; every request a session makes goes through `GarminSession._call`,
  which reads offline mode again first, so switching it on stops a running sync
  at its next request. `garmin_sync.robot` holds both: offline sign-in, second
  factor and sync each build nothing, and offline mode switched on during
  request 5 leaves exactly 5 requests made. `garmin_api.robot` holds it again
  through the HTTP endpoints and through the settings endpoint a user actually
  uses, and a third test asks a fresh interpreter, after an offline `build()`,
  whether `garminconnect` or `curl_cffi` was imported: neither is (asked in the
  test process itself the answer would be meaningless, because the fake has long
  imported the library's exceptions). Shown red by importing the library before
  the check. What this does **not** establish: that `curl_cffi` opens nothing on
  import, which is why the import is what is refused. See
  [ADR 0020](../adr/0020-garmin-connect-sync.md).
- **All database access goes through `db.py`.** One connection owns the file,
  with per-thread cursors pinned to UTC. A second writer would not merely race;
  DuckDB refuses it.
- **A nutrition figure cannot arrive from outside.** `nutrition/diary.py`'s
  `log_food` takes a product and a weight and **has no energy or macronutrient
  argument at all**, and neither does the request body `api/nutrition.py`
  accepts. The figures are computed from the stored product at write time. There
  is therefore no request a browser can send that carries an invented number —
  not because it would be rejected, but because the shape to put it in does not
  exist. `_totals` keeps guessed energy apart from measured energy in the day's
  totals, so the two are never summed into one figure.
- **A backup to a synchronised folder cannot be written unencrypted.** The cloud
  target cannot be enabled before a password exists, and the scheduled path
  refuses to run without one rather than silently writing plaintext.

### 6.2 Self-protection

- **Secrets are not in the data.** The Garmin password is used once and
  discarded: `garmin/auth.py` clears it from the library's instance and drops the
  instance whether the sign-in succeeded or not, and `garmin_sync.robot` counts
  the instances still holding one (none). Only tokens are kept, in
  `<data_dir>/garmin/`, 0600 in a 0700 folder on POSIX and inside the per-user
  data folder on Windows, never in the database, and `garmin_api.robot` finds
  them in neither a backup nor an export and the password in no answer, no log
  record and no file. API keys go to the OS keyring. The backup password is stored
  only after explicit consent, and only there. `backup.robot` and `export.robot`
  search every written artefact for each of them.
- **The backup header is authenticated.** Magic bytes, format version, length
  and the whole JSON header are the associated data of **every** record, so
  editing the header after the fact breaks the entire file rather than the part
  next to it. An independent reader confirms this from the outside.
- **Key-derivation parameters cannot be edited downwards.** They are read from
  the header — so they can be raised later without breaking old files — but a
  header asking for less work than this build accepts, or more than it will
  attempt, is refused before a key is derived.
- **A wrong password is distinguished from a damaged file.** Record zero is
  empty and exists only for this: it fails before any payload is touched, so the
  two produce different messages and neither produces partial plaintext.
- **Nothing partly decrypted is ever written.** Verified before it is used.

### 6.3 Secure initialisation

- Migrations are applied in order before anything is served, and **an automatic
  backup is written before any migration runs** (`migration_backup.robot`).
- A restore runs in a transaction on a fresh database file that replaces the old
  one only after it has succeeded.
- A backup from a newer schema version is refused rather than guessed at; an
  older one is restored and then migrated forward.
- The live database is refused a home inside a known cloud-sync folder, because
  a sync client can upload a file mid-write.

### 6.4 Domain separation

There is one user and one process, so there is no privilege boundary inside the
application and none is claimed. The separation that exists is between the
application and everything else: it binds to `127.0.0.1`, it has no
authentication layer because it offers no remote surface, and it holds no
credential it has not been given.

### 6.5 `query_sql`

The one tool whose input is a program. [ADR 0021](../adr/0021-query-sql.md) has
the measurements behind it; in short, a query passes five layers, each tested on
its own and each shown red by removing it:

1. DuckDB's own parser must call the text exactly one `SELECT`, and the same
   parser then runs it.
2. The parse tree is walked and anything not on a list is refused: node types,
   table references (own tables or the query's CTEs, never a schema or a
   catalog, never a path), three table functions, and the functions of the
   installed DuckDB minus every one it marks as having a side effect.
3. On a cursor of its own, each table holding a position is shadowed by a view
   without those columns.
4. The transaction is read-only, and the Python client's variable scan is off.
5. The answer is cut at a row limit, at about 200 kB and at 5 s, and one query
   runs at a time.

What this rests on and does not prove: that DuckDB's parser and binder do what
they say. The layers exist so that one failure there is not enough; nothing here
can show that two cannot fail together.

### 6.6 The assistant

The built-in assistant is an MCP client inside the process
([ADR 0022](../adr/0022-the-assistant.md)): it reaches the tools through
`MCPServer.call_tool`, so it is held to every contract above, `query_sql`'s
included, and adds no path of its own to the database.

What it adds is a second way out. With the Claude backend, **the question and
every tool result are sent to Anthropic**: the person's own figures and
`query_sql` rows, though never a GPS position, which no tool returns. That is the
person's choice of backend, made in Settings, and the user guide's privacy
chapter says so; with a local model nothing leaves the computer.

Offline mode refuses the Claude backend three times, each tested by removing it:
in the settings, before the keyring is read; in the client's own mode, before the
SDK is asked; and by the guard on every request the SDK makes, redirects
included. The key is passed from the keyring to the SDK explicitly, and the
variables the SDK would otherwise read from the environment -- a key, a token, a
different address -- are not consulted.

### 6.7 Specified, not built

Nothing at present. The route-map privacy radius was listed here until the map
and the route export were built; it is now O.ROUTE_ENDS. A rule that is designed
and written down but has no code yet is listed here rather than left out,
because a security document that quietly describes the future as the present is
worse than one that admits the gap.

---

## 7. How the cryptography is verified

The construction is standard and none of its primitives were written here. That
is a decision, not an accident: this project implements no cipher, no hash and
no key-derivation function, and the one place it could have been tempted —
wanting a larger security margin — raises the Argon2id parameters instead of
altering anything.

- **AES-256-GCM** from `cryptography` (`AESGCM`), in the **STREAM**
  construction, used as specified rather than re-derived. 96-bit nonce: a 7-byte
  per-file random prefix, a 4-byte record counter, and a 1-byte last-record
  flag. Every file has its own salt and therefore its own key, so a nonce cannot
  repeat across files; within a file the counter cannot repeat, and the final
  flag means a truncation changes a nonce rather than merely shortening a
  stream.
- **Argon2id** from `argon2-cffi`, at RFC 9106's second recommended parameter
  set: 64 MiB, three iterations, parallelism four, a 32-byte key and a 16-byte
  random salt per file.

Three different kinds of evidence, because each answers a question the others
cannot:

1. **The construction behaves** — `crypto.robot`, 20 tests: a round trip, an
   empty file, per-file salts and nonce prefixes, swapped records, a dropped
   record, cuts on and off a boundary, appended bytes, a wrong password, an
   unreasonable header.
2. **The primitives compute the standard functions** —
   `crypto_vectors.robot`, against **published answers**: Project Wycheproof for
   AES-GCM (66 vectors at this application's own parameters, 39 valid and **27
   invalid that must be rejected**) and RFC 9106 for Argon2 (all three variants,
   so a library answering with the wrong one is caught). The vectors are
   committed under `tests/data/vectors/` with their provenance and read offline.
   None was generated by this project: a vector this project computed would
   prove only that the code agrees with itself, which is the thing in doubt.
3. **Somebody else can read what we write** — a reader in another language,
   written from the format description above rather than from `crypto.py`,
   opens a real backup and must recover the bytes, and must refuse a wrong
   password, a flipped byte, an edited header and a file cut short. The failure
   that matters here is the one found on the day somebody actually needs the
   backup, and a format only its own author can parse is exactly that failure.

   **Cut short is two different failures, and only one of them is the tag's.** A
   rough cut lands inside the final record, so its tag no longer matches and any
   AES-GCM reader refuses; that test would pass against a format with no end
   marker at all. Remove the final record *whole* and every record that remains
   authenticates perfectly: the file is a valid prefix of itself and simply
   stops. Only the last-chunk flag in the final nonce says it is unfinished, and
   that is the shape an upload interrupted between chunks leaves behind — the
   reason the flag is in the format. The two cases are separate tests, named
   apart, so neither is mistaken for the other.

Each of those tests has been **shown to fail** when the behaviour it describes
is removed. The mutations, in full: a key wrong by one bit; every Argon2 variant
computed as argon2id; the second reader numbering its records the other way
round; the header dropped from the associated data; the empty check record
skipped, so a wrong password becomes indistinguishable from damage; a record
whose tag does not match decrypted anyway; and the last-chunk flag left
unchecked. Each was applied to the writer or the reader, the suite was run, the
tests that name that behaviour failed and said so in their own words, and the
file was restored byte for byte and compared.

Two caveats, because the sentence is easy to read as more than it says. **A
mutation is not always confined to one test**: decrypting a record whose tag
does not match makes both the flipped byte and the rough cut read as sound, so
it fails two, and a wrong key fails every test that opens a file. What is
claimed is that no test in that list passes while the behaviour it names is
absent, not that each has a mutation of its own. And **the mutations are not
recorded anywhere a reader can check**: they were applied by hand, the run was
read, and the file was put back. Nothing in the repository replays them, so this
paragraph is a report, not a result a build reproduces.

### What the second reader does, and does not, make independent

Stated because it is easy to claim more than it earns, and because this document
elsewhere rejects a comparison for exactly this reason.

**It is an independent implementation of the format.** The framing, the nonce
layout, the big-endian chunk counter, the last-chunk flag, the header as
associated data and the empty check record are all re-derived from the
description above, in another language, sharing no line of code with
`crypto.py`. If this project had quietly invented a format only `crypto.py`
understands, this is what catches it.

**It is not an independent implementation of AES-GCM.** Python's `cryptography`
and Node's `crypto` both call OpenSSL — measured on the development machine as
4.1.1 and 4.1.0 — so for the cipher itself the two readers are two interfaces to
one engine. An OpenSSL defect would be invisible to their agreement, and no
number of cross-reads would change that.

That is the whole reason point 2 is not optional. A published vector is an answer
somebody else computed; reproducing it does not depend on which library does the
reproducing. The vectors are the only check here on the primitives, and the
second reader is the only check on the format. Neither stands in for the other,
and claiming that it does would be the kind of overstatement section 0 exists to
prevent.

---

## 8. What a real evaluation would require, and does not exist here

So that nobody mistakes the structure of this document for its substance.

- A Security Target reviewed by an evaluation body against a Protection Profile.
- Independent cryptographic review, and a penetration test by someone who did
  not write this.
- A documented key-management lifecycle, including destruction.
- Side-channel analysis, and constant-time guarantees where they belong.
- Formal verification, or a validated cryptographic module.
- A vulnerability-handling process with a disclosure timeline.

None of these exist. What exists is the list of claims in section 5, each with a
line of code behind it and a test that fails without it.
