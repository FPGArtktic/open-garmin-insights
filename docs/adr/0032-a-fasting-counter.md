# 0032 — A fasting counter: a recorded span, counted in the browser, with no stages

Status: Accepted
Date: 2026-12-27

**The feature is the owner's decision. The design was decided by the agent, as the owner
asked.** On 2026-12-22 the owner asked for "fajny licznik jak ta aplikacja", a counter like the
Android app `com.easyfastapp.app`, on its own tab. Their next message began "nie rob tego"
("don't do this"), which could have meant this counter or the Android question in the same
sentence, so nothing was built. On 2026-12-27 they settled it: asked whether to build the
counter on a tab of its own, they answered "tak", and added "podejmuj sam decyzje" (make the
decisions yourself). Every choice below is the agent's. Any of them can be overruled by a later
ADR.

## Context

**What the app does.** The Play listing renders in the browser, so its text could not be
fetched, on 2026-12-22 or on 2026-12-27. Its developer's site (easyfastapp.com) and the iOS
listing of the same app, "Intermittent Fasting – Easy Fast", were read on 2026-12-27. They
describe:

- fixed plans, 16:8 and 18:6 free and 20:4 and OMAD (23:1) paid;
- "Flexi", an "open-ended fasting with no time cap. You decide when to stop";
- "Just tap Start Fast", and a start time that can be "adjusted" to when eating stopped;
- "Edit History: Forgot to hit stop? Easily adjust start and end times";
- time left on the fast;
- a journal of past fasts;
- "fasting stages", "from Ketosis to Autophagy", shown when the timer is tapped.

This is marketing text, and the app itself was never run.

**What the database could not answer.** A diary entry has a day, not an hour. A meal slot has a
name and no time. `created_at` is when a row was written, not when the food was eaten. So
"hours since the last meal" cannot be derived from the diary. A fast has to record its own
start and end.

## Decision

**1. One table, `fast`, holding the span.** Migration `0006_fast.sql`:

- `fast_id`;
- `started_at` and `ended_at` as `TIMESTAMPTZ`, with `ended_at` `NULL` while the fast runs;
- `goal_hours`;
- an optional `note` of at most 500 characters;
- `created_at` and `updated_at`.

The span is stored rather than a running timer. That way it survives the application closing,
the tab reloading and a clock change during the night: elapsed time is the current instant minus
`started_at`, and an instant does not move when the wall clock does. Nothing counts on the
server.

**2. A goal is optional.** `goal_hours` is from 1 to 168 hours, or `NULL` for a fast with no
goal. The app's "Flexi" shows people use one: they start, and stop when they choose. Without a
goal the screen counts up only.

**3. The application never chooses a goal.** The screen offers 16, 18, 20 and 23 hours (the
app's four plans), "no goal", and any number of hours typed in. On the first fast nothing is
selected, so it cannot start until a goal or "no goal" is chosen. After that, the last fast's
goal is selected again. That is the person's own choice repeated, not one the application made.
The names 16:8 and OMAD are not used. The eating window they imply is a rule about meals, and
the counter has no opinion on meals.

**4. The rules a span must keep**, checked in `analytics/fasting.py` inside one transaction:

- at most one fast runs at a time (DuckDB 2.0.1 refuses a partial unique index, so the database
  cannot enforce this itself);
- fasts do not overlap: a fast starts at or after the previous one ended, and ends at or before
  the next one starts;
- a fast ends after it starts;
- nothing is in the future, with one minute of slack for the gap between the browser's clock
  and the server's;
- a fast that has ended stays ended. An end can be moved but not removed. Undoing an accidental
  "End" means moving the end later or deleting the fast. A fast that reopened would have to be
  checked against the next one's start.

Each rule has its own error code, so the interface can say which rule was broken.

**5. Time is an instant everywhere but the input.** The API takes and returns ISO 8601 with an
offset, and refuses a time without one. A date and time typed in the start or end field are
wall time in the browser's zone, which is the computer's zone, since the server runs on the
same machine. The browser turns them into an instant. A wall time that does not exist (02:30 on
the spring change night) is resolved the way ECMAScript resolves it, an hour later.
`duration_s` is always the difference of two instants, so a fast across the autumn change
reports the hours that passed, not the hours the clock showed.

**6. The ring shows hours and the goal, and nothing physiological.** The app's ring is built on
stages: fat burning, ketosis, autophagy. This one is not. "Autophagy begins at 16 hours" is
neither a measurement of this person nor something the application can check, and a number
shown here has to come from a measurement. That rule was written into the specification before
the owner's yes, and it is kept here. The owner can overrule it with a later ADR.

The ring fills toward the goal. It is drawn in hand-written SVG in a colour token of its own,
`--fasting`, in both themes, because fasting is neither a sport, a metric nor a status. Past the
goal the ring stays full and the time beyond the goal is shown, with no celebration. A fast
with no goal has an empty track and the time counting up.

**7. Both directions at once.** While a fast runs, the screen shows the time elapsed and, when
there is a goal, the time left. Past the goal it shows the time beyond it.

**8. It reports and does not chase.** No streak, no badge, no notification, no reminder. The
counter updates once a second, and only while a fast runs and the tab is visible. A hidden tab
costs nothing, and the next visible second is computed from the instants, not from ticks that
were counted.

**9. Accessibility.** Start, end, edit and delete are buttons and fields, reachable with the
keyboard. The ring is a picture with a text alternative, not a control. The running counter is
not a live region, because a screen reader announcing every second is unusable. A polite live
region announces a fast starting, a fast ending and a goal being reached.

**10. Same in both modes.** A clock needs no network, so the screen is the same offline. The
table goes into the backup and the plain export like every other table of the person's own.
The export's warning already says the file holds everything in the database, which now includes
a fasting log, and a fasting log is health data.

**11. No MCP tool, and nothing on the Overview.** Neither is specified. The assistant can still
read the table through `query_sql`. A tool or an Overview tile would be a separate decision.

## Consequences

- `SCHEMA_VERSION` goes to 6. The migration runs after the automatic pre-migration backup, as
  every migration does. A version-5 backup restores and is migrated forward, with an empty
  `fast` table.
- One more screen and one more navigation entry, between Nutrition and Body weight.
- A fast started by mistake is deleted, not reopened.
- What the app does with stages, streaks and notifications is deliberately not copied. If the
  owner wanted any of them, the place to say so is a later ADR.
