# Your privacy: what is stored, and what leaves your computer

The short version: **your data stays on your computer**, and the only files that
ever leave it are the ones you deliberately export and then send somewhere
yourself.

> This chapter describes how the finished application handles your data. Some of
> the features below are not built yet, and each is marked. What is true today:
> the application stores a database on your computer and listens only on
> `127.0.0.1`. **Four features can make outbound connections**: Garmin Connect,
> once you sign in (see [Connecting your Garmin account](garmin.md)); looking a
> food product up in Open Food Facts, which happens only when you press the
> button for it and sends only the barcode or the words you typed; the street map
> under a route, whose pieces are fetched from OpenStreetMap the first time an
> area is shown; and the assistant, if you choose Claude or a model at an address
> that is not this computer. Nothing else in the application contacts anything, and in offline
> mode none of them does.

## What leaves your computer

| | Leaves? | When |
|---|---|---|
| Your activities, weight, meals, fasts | No | — |
| Your Garmin password | To Garmin only | once, when you sign in; then discarded, never stored |
| Requests to Garmin Connect | Yes | only while signing in and syncing, and only if you connect your account; they only read |
| Food lookups | Yes | only when you press **Look up** or **Search Open Food Facts**, or a program you connected over MCP looks a barcode up, and a barcode is sent only when the product is not already in your products or the product catalogue; the barcode or your words, and nothing else |
| Importing the product catalogue | No | the file is read from your computer |
| Map tiles | Yes | when you open an activity with a route, the pieces of the street map for the area on screen are fetched from OpenStreetMap's map server, once, and kept on your computer for a week or more. That server sees your internet address and which area was shown, so roughly where the activity was, home included; never the route itself. Not at all in offline mode, where the route is drawn without a map |
| A photograph of a meal | No | it goes only to a model on this computer, made smaller and without anything the camera wrote into the file, and it is never saved — see [Reading a meal from a photograph](nutrition.md#reading-a-meal-from-a-photograph) |
| Questions to the assistant | Depends | with Claude, yes, to Anthropic; with a local model, only to the address you chose — see below |
| What a program connected over MCP reads | Depends | that program decides: if it sends what it read to an online model, as Claude Desktop does to Anthropic, it leaves; GPS positions are never handed to it. See [Connecting another program](mcp.md) |
| Anything else | No | — |

Every one of these requests names this application, its version and a way to
reach the project, because Open Food Facts and OpenStreetMap ask for one.
Nothing in it is about you.

In **offline mode** none of the above happens at all. The controls that would
make a connection are hidden rather than left to fail.

## The assistant

If you choose **Claude**, every question you ask is sent to Anthropic together
with the conversation so far and **every figure the assistant read to answer it**:
your activities' times and distances, your diary, your weight, and the rows of
any SQL question it asked. Never a GPS position: none of the functions the
assistant can call returns one. The Assistant screen says so above every
conversation.

If you choose a **local model**, the same goes to the address you gave it, and
nowhere else; when that address is on this computer, nothing leaves it.

The conversation itself is not stored anywhere on disk, and the Claude API key is
kept in your system keyring only — never in the database, a backup, an export or
a log. In offline mode only a model on this computer can be used.

## Where your files are

**Your data** — the database, your Garmin sign-in tokens, logs, and the pieces
of street map already fetched (in the `cache` folder inside it, which shows the
areas whose routes you opened; deleting that folder is safe, and they are fetched
again when needed):

- Windows: `C:\Users\<you>\AppData\Local\open-garmin-insights\`
- Linux: `~/.local/share/open-garmin-insights/`

**Files you are meant to find** — backups and exports:

- `<your Documents folder>\open-garmin-insights\`

The Data screen shows the exact paths, and **Open folder** beside each one opens
it in your computer's own file manager.

## Exports are not protected

When you export your data to CSV or JSON, the file is **not encrypted**. Anyone
who opens it can read everything in it, including the exact positions your
activities started and finished at — which, for most people, is their home.

The application warns you before writing the file, and the warning is repeated
inside the file itself. Once it is written it is an ordinary file of yours: where
you keep it, who you send it to, and what your cloud storage does with it are
your responsibility. [How to export, step by step](export.md).

A backup saved to a cloud folder is a different matter: those are always
encrypted with a password you choose.

The application tries to work out whether your backup folder is one
your cloud storage keeps in step with a server — on Windows your Documents
folder is often inside OneDrive without you ever choosing that, and Google
Drive, Dropbox, Nextcloud and Syncthing each keep folders of their own. If
yours turns out to be one of them, a password stops being optional, and the
application tells you which folder it recognised and why it now insists. It can
only go by where the folder is, so if you keep your backups in step with
another computer some other way, set a password yourself.

**If you lose that password, those backups cannot be opened — by you, by us, or
by anyone.** There is no reset and no recovery, because a backup somebody else
could unlock would not be protecting anything. The application says so when you
set the password, and offers a reminder you can print and keep with your other
papers, or store in a password manager.

Changing the password later applies to **new** backups only. The files already
in the folder keep the password they were written with, until they are
overwritten in the normal course of things.

## Maps and route videos

A route normally starts and ends at your front door, so every route map hides the
part of the track within a set distance of the first and last point, and so does
every route video and image. That distance is 300 metres unless you
change it, and turning it off is a deliberate choice with the consequence spelled
out: see [Route privacy](settings.md#route-privacy).

The part that is hidden is never sent to the screen at all, not merely covered
up. It is still in the database, because that is what your watch recorded, so a
[backup](backup.md) and a [plain export](export.md) carry the whole track — the
export says so before it is written.

A [route video or image](activities.md#the-route-as-a-video-or-an-image) is made
in your browser and written to the exports folder on your computer. The
application never uploads one anywhere and is connected to no social network:
what happens to the file next is your decision. Before anything is made, the
window says what the file will hold: the route without the hidden stretch, the
sport, the date and a few figures, and no name, no heart rate and no map. With
the privacy distance turned off it says, in bold, that the whole route is in it,
your door included.

Hiding that stretch makes your door harder to find, not impossible. The hidden
area is a circle, and every part of the route that is shown begins and ends on
its edge, so someone who matches the route's shape to a map and takes the
trouble to measure can work out the circle's middle. That middle is **not** your
door: the application moves it to one side, by up to half the distance you chose
(150 metres at the default 300), in a direction and by an amount that only your
copy of the application knows, and makes the circle larger by the same amount,
so nothing within your chosen distance is ever shown. So the most someone can
learn from the circle is that your door is somewhere within that half-distance of
the middle, and a map of the streets there narrows it further.

Things to know:

- **The figures in a video or an image count only the part that is shown.**
  The distance, the time, the average and the climb start at zero where the
  route appears, stop where it ends, and add nothing where a stretch is hidden
  in between. So a 7.89 km run might show as 7.2 km. Counted from where you
  really started, they would tell someone how far to walk back from the first
  point shown to reach your door. With the privacy distance turned off, they are
  the activity's own figures.
- **The direction is not hidden.** The first part of the route that is shown
  points back the way you came, so it shows which street you came along. No
  hidden circle can change that.

- **The secret that moves the circle is kept in your database** and travels in
  your [backups](backup.md), so a restored backup hides your routes exactly as
  before. It never goes into a plain export, and the assistant cannot read it.
- **Changing the distance** moves the middle somewhere else. A video made at one
  distance and another made at a different distance give someone two areas, and
  your door lies where they overlap, so it is best to choose a distance once and
  keep it.

A route that starts and ends somewhere other than home does not give your home
away.
