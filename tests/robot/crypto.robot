*** Settings ***
Documentation       Backup encryption: the construction in ADR 0011, checked by breaking it.
...
...                 A round trip proves almost nothing here. A file encrypted with one nonce
...                 reused across its chunks round-trips perfectly, rejects a wrong password and
...                 detects truncation, while leaking its plaintext to anyone holding two such
...                 files. So this suite damages a file one specific way at a time — a chunk
...                 swapped with another, a chunk dropped from the middle, a cut exactly on a
...                 record boundary, bytes appended — and checks which answer comes back.
...
...                 The chunk size is 1024 bytes throughout, not the real 1 MiB. On a
...                 single-chunk file the last-chunk flag is never exercised, so every test here
...                 would pass against a reader that ignored it.

Library             OgiCrypto
Library             Collections
Library             String


*** Variables ***
${PASSWORD}=        a-long-enough-password
${OTHER}=           a-different-password


*** Test Cases ***
A File Comes Back Exactly As It Went In
    [Documentation]    Every boundary of the chunking at once: nothing, one byte, exactly one
    ...    chunk, exactly two, and a partial chunk after full ones. The exact multiples are the
    ...    interesting ones, because they are why a final record is always written even when
    ...    there is nothing left to put in it.
    [Tags]    smoke    crypto
    FOR    ${size}    IN    ${0}    ${1}    ${1024}    ${2048}    ${2500}    ${5000}
        ${plain}=    A File Of    ${size}
        ${sealed}=    Encrypt    ${plain}
        ${verdict}=    Decrypting Says    ${sealed}
        Should Be Equal    ${verdict}    ok    msg=a file of ${size} bytes would not open
        ${same}=    The Decrypted File Matches    ${sealed}    ${plain}
        Should Be True    ${same}    msg=a file of ${size} bytes came back different
    END

An Empty File Still Has A Final Record
    [Documentation]    It is the last-chunk flag that makes truncation detectable, so there has
    ...    to be a chunk claiming to be last even when the payload is empty.
    [Tags]    crypto
    ${plain}=    A File Of    ${0}
    ${sealed}=    Encrypt    ${plain}
    ${records}=    Records In    ${sealed}
    Should Be Equal As Integers    ${records}    1

Every File Gets Its Own Salt And Its Own Nonce Prefix
    [Documentation]    This is what makes the counter restarting at zero safe: a fresh salt means
    ...    a fresh key, so no nonce is ever used twice with the same key. Nonce reuse has no test
    ...    that fails on its own — it has to be read for — but two files sharing a salt would be
    ...    the visible symptom, and that this test can see.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${2048}
    ${first}=    Encrypt    ${plain}
    ${first_salt}=    The Salt Of    ${first}
    ${first_nonce}=    The Nonce Prefix Of    ${first}
    ${plain2}=    A File Of    ${2049}
    ${second}=    Encrypt    ${plain2}
    Should Not Be Equal    ${first_salt}    The Salt Of    ${second}
    ${second_salt}=    The Salt Of    ${second}
    ${second_nonce}=    The Nonce Prefix Of    ${second}
    Should Not Be Equal    ${first_salt}    ${second_salt}
    Should Not Be Equal    ${first_nonce}    ${second_nonce}

The Header Carries The Parameters The ADR Requires
    [Documentation]    `memory_kib` is in kibibytes, so 64 MiB is 65536. Passing 64 would be four
    ...    orders of magnitude too weak and would satisfy every other test in this suite.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${1024}
    ${sealed}=    Encrypt    ${plain}
    ${header}=    The Header Of    ${sealed}
    Should Be Equal As Integers    ${header}[memory_kib]    65536
    Should Be Equal As Integers    ${header}[iterations]    3
    Should Be Equal As Integers    ${header}[parallelism]    4
    Should Be Equal As Integers    ${header}[salt_bytes]    16
    Should Be Equal As Integers    ${header}[nonce_prefix_bytes]    7

The Creation Time Is Readable Without The Password
    [Documentation]    A cloud folder's rotation has to know which of two files is newer while
    ...    the application may hold no password at all, so this is a requirement and not a leak.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${1024}
    ${sealed}=    Encrypt    ${plain}
    ${header}=    The Header Of    ${sealed}
    Should Be Equal    ${header}[created_at]    2026-12-20T13:00:00+00:00
    Should Be Equal As Integers    ${header}[schema_version]    1

An Encrypted File Is Told From A Plain One By Its First Bytes
    [Documentation]    Not by its name: both kinds of backup carry the same extension, and a name
    ...    can be changed by anybody and would then be a lie.
    [Tags]    crypto
    ${plain}=    A File Of    ${1024}
    ${sealed}=    Encrypt    ${plain}
    ${is_sealed}=    It Looks Encrypted    ${sealed}
    Should Be True    ${is_sealed}
    ${is_plain}=    It Looks Encrypted    ${plain}
    Should Not Be True    ${is_plain}

A Wrong Password Is Told From A Damaged File
    [Documentation]    AES-GCM cannot do this by itself — a tag fails the same way either way —
    ...    so the first record is an empty one over the header, at nonce counter 0. If that opens
    ...    and a later chunk fails, the file is damaged; if it does not, the password is wrong.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${5000}
    ${sealed}=    Encrypt    ${plain}
    ${verdict}=    Decrypting Says    ${sealed}    ${OTHER}
    Should Be Equal    ${verdict}    wrong_password

    ${damaged}=    A Copy With A Flipped Byte    ${sealed}
    ${verdict}=    Decrypting Says    ${damaged}
    Should Be Equal    ${verdict}    corrupt_file

Nothing Partly Decrypted Is Ever Left Behind
    [Documentation]    Half a database must never be mistaken for a whole one.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${5000}
    ${sealed}=    Encrypt    ${plain}
    ${damaged}=    A Copy With A Flipped Byte    ${sealed}
    Decrypting Says    ${damaged}
    ${left}=    Anything Was Written For    ${damaged}
    Should Not Be True    ${left}    msg=a failed decryption left a file behind

Two Chunks Swapped Are Caught
    [Documentation]    Each chunk is sealed under its own counter, so exchanging two of them puts
    ...    every byte in the right place and still cannot be opened.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${5000}
    ${sealed}=    Encrypt    ${plain}
    ${records}=    Records In    ${sealed}
    Should Be True    ${records} > 2    msg=the file has ${records} records, so this proves nothing
    ${swapped}=    A Copy With Two Chunks Swapped    ${sealed}
    ${verdict}=    Decrypting Says    ${swapped}
    Should Be Equal    ${verdict}    corrupt_file

A Chunk Dropped From The Middle Is Caught
    [Documentation]    Dropping one shifts every counter after it, so the file stops opening at
    ...    the point of the loss rather than quietly returning a shorter database.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${5000}
    ${sealed}=    Encrypt    ${plain}
    ${dropped}=    A Copy With A Chunk Dropped    ${sealed}
    ${verdict}=    Decrypting Says    ${dropped}
    Should Be Equal    ${verdict}    corrupt_file

A Cut Exactly On A Record Boundary Is Caught
    [Documentation]    The case a length check alone would miss: every record left is intact and
    ...    the file ends tidily. It is caught because the record now at the end was written with
    ...    the last-chunk flag clear and is read with it set.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${5000}
    ${sealed}=    Encrypt    ${plain}
    ${cut}=    A Copy Cut At A Record Boundary    ${sealed}
    ${verdict}=    Decrypting Says    ${cut}
    Should Be Equal    ${verdict}    corrupt_file

A Cut Inside A Record Is Caught
    [Tags]    crypto
    ${plain}=    A File Of    ${5000}
    ${sealed}=    Encrypt    ${plain}
    ${cut}=    A Copy Cut Inside A Record    ${sealed}
    ${verdict}=    Decrypting Says    ${cut}
    Should Be Equal    ${verdict}    corrupt_file

Bytes Appended After The End Are Caught
    [Documentation]    The record that was last is now read as one that is not, so a file somebody
    ...    has added to does not open.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${5000}
    ${sealed}=    Encrypt    ${plain}
    ${longer}=    A Copy With Bytes Appended    ${sealed}
    ${verdict}=    Decrypting Says    ${longer}
    Should Be Equal    ${verdict}    corrupt_file

The Key Derivation Parameters Cannot Be Edited Down
    [Documentation]    The header is read before anything is authenticated, because the key comes
    ...    out of it. Weakening the parameters would otherwise let the file be re-derived against
    ...    a cheaper key, and the header is associated data precisely to stop it.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${1024}
    ${sealed}=    Encrypt    ${plain}
    ${weakened}=    A Copy Whose Header Asks For    ${sealed}    memory_kib=${1024}
    ${verdict}=    Decrypting Says    ${weakened}
    Should Be Equal    ${verdict}    wrong_password
    ...    msg=an edited header must be refused, not re-derived against

    ${fewer}=    A Copy Whose Header Asks For    ${sealed}    iterations=${1}
    ${verdict}=    Decrypting Says    ${fewer}
    Should Be Equal    ${verdict}    wrong_password

A Header Argon2 Itself Refuses Is Reported, Not Raised
    [Documentation]    Argon2 has limits the caps here do not cover: memory below eight kibibytes
    ...    per lane is refused outright, and it arrives as a `HashingError`. Seen escaping
    ...    `decrypt_file` as something that was not a crypto error at all.
    [Tags]    crypto
    ${plain}=    A File Of    ${1024}
    ${sealed}=    Encrypt    ${plain}
    ${tiny}=    A Copy Whose Header Asks For    ${sealed}    memory_kib=${8}
    ${verdict}=    Decrypting Says    ${tiny}
    Should Be Equal    ${verdict}    header_unreasonable

Parameters Beyond What This Build Will Attempt Are Refused Before The Key
    [Documentation]    A header asking for 64 GiB of memory would otherwise stop the application
    ...    dead, and it is read before it can be authenticated.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${1024}
    ${sealed}=    Encrypt    ${plain}
    FOR    ${field}    ${value}    IN
    ...    memory_kib    ${67108864}
    ...    iterations    ${1000}
    ...    parallelism    ${4096}
    ...    chunk_bytes    ${1073741824}
        ${absurd}=    A Copy Whose Header Asks For    ${sealed}    ${field}=${value}
        ${verdict}=    Reading The Header Says    ${absurd}
        Should Be Equal    ${verdict}    header_unreasonable
        ...    msg=${field}=${value} was accepted
    END

A File From A Newer Build Is Refused, Not Guessed At
    [Tags]    crypto
    ${plain}=    A File Of    ${1024}
    ${sealed}=    Encrypt    ${plain}
    ${newer}=    A Copy Claiming A Newer Format    ${sealed}
    ${verdict}=    Reading The Header Says    ${newer}
    Should Be Equal    ${verdict}    encryption_too_new

Something That Is Not Encrypted At All Is Refused
    [Tags]    crypto
    ${plain}=    A File That Is Not Encrypted At All
    ${verdict}=    Reading The Header Says    ${plain}
    Should Be Equal    ${verdict}    not_encrypted

A Password Shorter Than Twelve Characters Is Refused
    [Documentation]    Length only, no composition rules: a required digit and symbol push people
    ...    towards `Password1!`, which is worth less than four more characters. And no key
    ...    derivation parameters can rescue a four-character password, which is why there is a
    ...    floor at all.
    [Tags]    smoke    crypto
    ${plain}=    A File Of    ${1024}
    ${code}=    Encrypting Fails With    ${plain}    krótkie123
    Should Be Equal    ${code}    password_too_short
    ${code}=    Encrypting Fails With    ${plain}    dwanaście-znaków
    Should Be Equal    ${code}    none

An Encrypted File Cut Off Mid-Header Reads As Not Encrypted
    [Documentation]    `not_encrypted` is returned both for a file that was never encrypted and
    ...    for one whose header runs out, because the magic bytes are recognised and then nothing
    ...    follows. The sentence shown for the code therefore cannot promise that no password is
    ...    needed: that would send a person with a damaged backup away satisfied. If this ever
    ...    splits into two codes, the sentence in both languages has to split with it.
    [Tags]    crypto
    ${plain}=    A File Of    ${1024}
    ${sealed}=    Encrypt    ${plain}
    ${cut}=    A Copy Cut Inside The Header    ${sealed}
    ${verdict}=    Reading The Header Says    ${cut}
    Should Be Equal    ${verdict}    not_encrypted
    ...    msg=a truncated header no longer reads as not_encrypted, so its sentence must change too
