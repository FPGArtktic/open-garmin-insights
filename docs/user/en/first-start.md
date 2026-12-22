# Starting it for the first time

## What happens

1. The application creates a folder for your data, if it is not there yet.
2. It creates an empty database — a single file that will hold everything.
3. It starts a small web server on your own computer.
4. Your browser opens on the Overview screen.

Nothing is sent anywhere, and you are not asked to create an account. There is
no account: the application is yours and runs only on your computer.

## Choosing your language

The application looks at your system's language and chooses English or Polish by
itself. To change it, use the language control in the bar at the top of the
window. The change is immediate; there is no need to restart.

## Light and dark

Next to it, in the same bar, is the light and dark switch. The application
follows your system's setting until you choose one yourself.

## If the screens look empty

They are. There is nothing in the database until you add something, and every
screen says so rather than showing a chart of nothing. The Overview says it once,
and its button opens the Data screen, where files are uploaded and Garmin is
connected.

## If something is already using the address

The application picks the next free address by itself and tells you which one it
used. You do not have to do anything.

## If it refuses to start and mentions OneDrive or Dropbox

On Windows the application has no window of its own, so the first sign is simply
that nothing opens. The message is written to a file called
`open-garmin-insights.log`, in the folder that holds your data; it says the data
folder is inside a folder that a sync program copies to the internet, and names
which one it found. On Linux, where it is started from a terminal, the same
message appears there.

This only happens if you moved the data folder there yourself; the application
never puts it there. It refuses rather than carrying on, and the reason is worth
a sentence: the database is one file that only one program may write to at a
time. A sync program is a second one. It can upload the file halfway through a
change, or hold it open while the application needs it, and the result is a
damaged database — not today, but on some day you cannot predict, to the only
copy of everything you have recorded.

Point the data folder back somewhere ordinary and start again. **Backups are a
different matter**: those are *meant* to be copied elsewhere, and a synchronised
folder is a perfectly good place for them, as long as they have a password.
