# Your privacy: what is stored, and what leaves your computer

The short version: **your data stays on your computer**, and the only files that
ever leave it are the ones you deliberately export and then send somewhere
yourself.

## What leaves your computer

| | Leaves? | When |
|---|---|---|
| Your activities, weight, meals | No | — |
| Your Garmin password | No | used once to sign in, then discarded |
| Requests to Garmin Connect | Yes | only while syncing, and only if you connect your account |
| Food lookups | Yes | only when you search the Open Food Facts database |
| Map tiles | Yes | only when you open a map |
| Questions to the assistant | Depends | see below |
| Anything else | No | — |

In **offline mode** none of the above happens at all. The controls that would
make a connection are hidden rather than left to fail.

## The assistant

If you choose the Claude backend, your question and the data needed to answer it
are sent to Anthropic. If you choose a local model, nothing leaves your computer.
The application tells you which one is in use, and in offline mode only the local
option is available.

## Where your files are

**Your data** — the database, your Garmin sign-in tokens, logs:

- Windows: `C:\Users\<you>\AppData\Local\open-garmin-insights\`
- Linux: `~/.local/share/open-garmin-insights/`

**Files you are meant to find** — backups and exports:

- `<your Documents folder>\open-garmin-insights\`

The Data screen shows the exact paths and can open the folder for you.

## Exports are not protected

When you export your data to CSV or JSON, the file is **not encrypted**. Anyone
who opens it can read everything in it, including the exact positions your
activities started and finished at — which, for most people, is their home.

The application warns you before writing the file, and the warning is repeated
inside the file itself. Once it is written it is an ordinary file of yours: where
you keep it, who you send it to, and what your cloud storage does with it are
your responsibility.

A backup saved to a cloud folder is a different matter: those are always
encrypted with a password you choose.

## Maps and route videos

A route normally starts and ends at your front door, so every map and every video
hides the part of the track within a set distance of the first and last point.
That distance is 300 metres unless you change it, and turning it off is a
deliberate choice with the consequence spelled out.

The application never uploads a video anywhere. It writes a file and you decide
what happens next.
