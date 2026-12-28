# Changelog

All notable, user-visible changes to this project are recorded here, following
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). This project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-28

The first release: one ready-made file for Windows and one for Linux, each with
its checksum, plus the wheel and the source archive, attached to the release on
GitHub. The project is not on PyPI, so `uv tool install open-garmin-insights`
does not work yet.

Milestones 1 to 6;
of milestone 7, session types, progress inside a type, grade-adjusted pace, and
the sets and lengths of gym and pool sessions; of milestone 8, local models
measured with the assistant and a meal read from a photograph; and the route,
drawn over an OpenStreetMap street map, with a video and a picture of it to share.
Garmin sync has been tested only against a scripted account, never against Garmin itself.
The assistant and the photograph have been measured against real local models on
one desktop, never against Claude.

Because this is the first release, **every entry under "Fixed" below was fixed
before it**. None of them is a regression anyone could have met in an installed
copy: there was none before this one. They are kept rather than folded into
"Added" because each names a specific wrong behaviour that the finished feature
promises not to have, which is worth stating once even when no user ever saw it.

### Added

- **A food read from a photograph can be matched to one of your products.**
  Under each row, "Match to a stored product" searches your own products,
  starting from the model's name; nothing is matched until you pick one. A
  matched food takes your product's figures per 100 g instead of the model's
  guess. Its weight is still the model's guess, so it is still saved as an
  estimate to confirm.
- **`activity_range`, an MCP tool for a stretch of an activity.** An assistant
  or another program connected over MCP can ask what part of an activity was,
  between two moments counted from its start, and gets the figures the app
  shows for a stretch selected on its charts: time-weighted, over the stored
  records, the same answer as the screen.
- **A fasting counter, on a screen of its own.** Choose a goal of 16, 18, 20 or 23
  hours, any number of hours, or no goal, and press **Start now**, or start it
  from the moment your last meal ended. A ring fills towards the goal, and the
  time elapsed and the time remaining are shown side by side; past the goal, the
  time beyond it. Closing the application, restarting the computer or a night
  when the clocks change does not upset it: a fast across the night the clocks go
  back lasts 17 hours from 20:00 to 12:00, not 16. Past fasts are a plain list
  with their length and goal, and each can be corrected or deleted. The
  application never chooses a goal for you, and the ring shows hours and nothing
  about what a fast does to the body. No streaks, badges or reminders. Works the
  same offline, and goes into every backup and export.
- **Select a stretch of an activity on its charts and read what it was.** Drag
  across any chart of an activity, or move two sliders: the stretch is shaded on
  every chart, the laps it touches are marked, and a panel shows its distance,
  moving and elapsed time, pace or speed, average heart rate, cadence, power and
  temperature, climb and descent, the altitude at either end and the time in each
  heart-rate zone. The figures are worked out from every recorded sample in the
  stretch and weighted by time, not read off the drawn line, and the panel says
  how many samples that was.
- **Requests to Open Food Facts and to the map server say how to reach the
  project**, as both services ask, so their operators can reach it rather than
  block it: the project's contact address once it is set, its repository until
  then. It is the same in every copy and says nothing about you.
- **The route is drawn over a street map.** Online, an activity's route lies over
  OpenStreetMap's map, credited in the corner, with **+** and **−** to zoom and
  the map movable by mouse or keyboard. Only the pieces of the map on screen are
  fetched, by the application rather than the browser, once, and kept on this
  computer for a week or more; the privacy chapter of the guide says what that
  tells OpenStreetMap. In offline mode nothing is fetched and the route is drawn
  on a plain background as before. The video and the picture are still made
  without a map.
- **A route can be saved as a short video or a picture**, to share as you like.
  Under the route, **Video or image** opens a window that says first what the
  file will hold: the route with the same stretch near home left out, the sport,
  the date and the distance, moving time, average and elevation gain, and no
  name, no heart rate and no map. Portrait, square or landscape; a video of 10 to
  30 seconds, whatever the activity's length. A pointer travels the route and
  turns through its corners, the part covered is drawn in the sport's colour and
  the figures count up with it, over the part of the route that is shown only, so
  they say nothing about the hidden stretch; the last second shows the whole
  route, and the picture is that moment. It is made in the browser, shows its progress and can
  be stopped, and the file goes to the exports folder with **Open folder**
  beside it. Nothing is uploaded anywhere. A browser without the video encoder
  records WebM in real time, and says so before starting.
- **An activity recorded with GPS shows its route**, drawn from the watch's own
  positions in the sport's colour on a plain background, with north up and the
  shape never stretched. **The stretch near the start and the finish is left
  out**, because a route usually starts and ends at home: at least 300 m unless
  changed in Settings, under **Route privacy**, and a pass by the front door
  mid-run is left out too. The hidden area reaches further on one side, by an
  amount only that copy of the application knows, so the middle of the gap is
  not the door. Turning that off asks first and says what every map will then
  show. The hidden stretch is never sent to the screen.
- **A meal can be read from a photograph**, on the Nutrition screen, by a model
  on this computer that can see pictures. It proposes each food with a weight and
  energy, protein, carbohydrate and fat per 100 g; every figure can be corrected,
  a food removed or added, and a figure that cannot be right is marked and must
  be fixed before saving. What is saved is saved as estimates to confirm, all of
  a meal together or none of it, with what the model proposed kept beside each.
  The photograph is made smaller and drawn again before it is sent, so anything
  the camera wrote into the file stays behind; it goes only to a model on this
  computer, never to Claude or to another machine, and it is not stored
  anywhere. Foods are not yet matched to your own products: every row is an
  estimate.
- **The sets of a gym session and the lengths of a pool swim are kept.** Until
  now only the session's summary was stored. Each set keeps its reps, its time
  and the watch's guess at the exercise; each length its time, its strokes, its
  stroke and its SWOLF. A load the watch did not record is stored as no load,
  never as zero, and a set or a length that cannot be real -- 20 reps in three
  and a half seconds, a timer left running for two hours -- is marked with the
  reason. The assistant and any MCP client can read them through
  `strength_sets` and `pool_lengths`. Uploading a file again adds the sets or
  lengths an earlier import did not keep, and says so; it never overwrites what
  you typed.
- **A gym session shows its sets, and a pool swim its lengths.** The activity
  screen lists every set with its reps, time and rest, and says which figures
  the watch recorded and which you entered. You can name the exercise and enter
  the load of any set; the volume appears only when a set has a load. A pool
  swim shows every length with its stroke, strokes, SWOLF and pace per 100 m
  (per 100 yd in imperial), the figures for each stroke, and the pool in its own
  length. A set or a length that cannot be right says why, and you can leave it
  out of the figures. Gym sessions are named "Strength" and drawn in its colour.
- **The assistant is offered products that share a word with what you asked
  for.** A product stored as "Oat Flakes" by "Pinewood" and asked for as "płatki
  owsiane Pinewood" shares only its brand with the question, so the search found
  nothing and the assistant said the product was not there. It now gets your own
  products that share a word with the question as candidates, with the words
  they share, and is told to use one only when it is plainly the product you
  mean and to say which one it used. Words of one or two letters never count.
  Measured on two local models that searched in Polish for the stored product in
  9 of 10 runs.
- **Eight local models measured with the assistant**, on a graphics card and on a
  processor alone. Gemma 4 E4B, 12B and 26B A4B passed all 50 checks each and
  gpt-oss 20B 48; Llama 3.1 8B passed 18. The Polish models Bielik 4.5B and
  PLLuM 4B and 12B never called a tool, and neither did BitNet b1.58, run on
  Microsoft's own runtime: the tool definitions do not fit its 4 096-token context.
  The README lists what each got wrong, and `docs/dev/local-models.md` how it
  was measured. On a laptop without a graphics card, Gemma 4 E4B is the one to
  try first. The note under the model list in Settings says where those results
  are, and why it still cannot tell which model a name in the list is.
- **Grade-adjusted pace beside an outdoor run's pace**, on the progress screen
  and in the assistant's progress answers: the pace the same effort would have
  given on level ground, from the energy cost of running up and down hill that
  Minetti and colleagues measured in 2002. It shows how much of a slow day was
  the hills; the line is still drawn from the measure chosen. None for a
  treadmill run, a run with too little altitude, or any sport but running.
- **A target of its own for any weekday**, on the Settings screen, where the
  whole week is in view: a lighter Sunday, or more energy on the day of a long
  run. The guide already said this was where it was set, and there was no such
  control. A day given its own target is measured against it on the Nutrition
  screen, which now says so in words — "This weekday's target" — rather than
  only in the badge's colour. **Use everyday** gives the day back to the
  everyday target. The diary's own target form always changes the everyday
  target, opens with it as stored, and on such a day says which one it changes.
- **Meals can be renamed, added, put in another order and removed**, on the
  Settings screen. The six meals were named once, in the language the
  application was first started in, and could not be changed. A meal keeps its
  entries when it is renamed or moved; a meal that holds entries says how many
  and cannot be removed, because that would take them off every day they were
  logged on. Two meals cannot share a name in any mix of capitals, and the
  diary keeps between one and twelve.
- **Three more chapters of the user guide**, in English and Polish: working
  without the internet (what offline mode keeps and hides, and installing on a
  computer with no connection), updating (and what the first start of a new
  version does to the data), and what to do when something goes wrong, starting
  from where the log is. The README gains the offline `uv` install, verified on
  Linux.
- **Open folder**, beside the backup folder and the export folder on the Data
  screen. It opens that folder in the computer's own file manager, so a file
  just written can be found without retyping its path.
- **Help**, in the menu: this user guide, inside the application, in the
  interface's language. It is part of the installed version, so it opens with
  no internet connection and describes the version you have. Links between
  chapters open inside the application.
- **Quit**, at the bottom of the menu. It stops the whole application after a
  confirmation that says so, cancels an import or a sync still running, and then
  says on the page that the application has stopped. On Windows, where the
  application has no window to close, this is how it is stopped.
- **Session types.** Every run, ride and session on the water is given a type --
  recovery, easy, long, tempo, threshold, intervals, sprint, race or
  unclassified -- from what the watch recorded, compared with your own sessions
  of the same sport from the 90 days before, never from the activity's name. The
  activity says in one sentence why, with the figures it used, and the list shows
  the type in a column of its own. A kayak or paddleboard session is typed by
  heart rate alone, because the water moves a boat more than effort does. A race
  is never recognised automatically; you can set any type yourself, and your
  choice is kept for good. The assistant and an external MCP client read the
  same types through the new `session_types` tool and cannot change them.
- **Progress inside a session type**, on a screen of its own (**Progress by
  type**, at the top of the activity list) and through the new MCP tool
  `progress_trend`: efficiency and decoupling for
  easy, long and recovery sessions, the pace held per heartbeat for tempo and
  threshold, the pace of the reps and the heart-rate drop after them for
  intervals, and race time at the distance. A line is drawn only from seven
  comparable sessions, indoor and outdoor never share one, and on the water no
  line is drawn from speed at all. Every answer says which sessions it compared
  and what they had in common.
- **Charts and the Overview.** The Charts screen draws the charts you choose --
  weekly distance, training time, activities or ascent, for every sport or one;
  sleep, heart-rate variability, resting pulse and stress; body weight; energy
  eaten, burned and the balance -- and saves the choice as a named layout that
  opens again with today's figures in today's units. Weekly and daily totals are
  bars, measurements are dots that are never joined, and a trend line appears
  only where the Recovery and Body weight screens would draw one. The Overview,
  the first screen, now shows training time over eight weeks, the newest
  activities, last night's recovery and today's diary and weight, each linking to
  its screen. Two new guide chapters, [The Overview screen](docs/user/en/overview.md)
  and [Charts](docs/user/en/charts.md), say how.
- **The assistant.** Ask about your training, recovery, diary or weight in
  ordinary sentences, on the new Assistant screen. It answers from the same
  figures the screens show and lists, under every answer, what it read. Choose a
  model on your own computer (Ollama, a llama.cpp server) or Claude, with an API
  key kept in your system keyring and nowhere else; with Claude your questions
  and the figures read are sent to Anthropic, never a GPS position, and in
  offline mode Claude is not offered. Additional instructions can be added in
  Settings, after fixed rules they cannot replace, and the rules can be read
  there, and **Test the connection** says which model answered a trivial question
  and how fast. The conversation is kept only while the application runs. A new guide
  chapter, [Asking the assistant](docs/user/en/assistant.md), says how.
- **Tools for another program over MCP.** A program such as Claude Desktop can
  read your activities (never the route), weekly sums, recovery, body weight,
  the energy balance and the diary, search your products and look a barcode up,
  and add a portion, a drink of water or a weight. It cannot give an energy
  figure for a portion: the application works it out from the product. A dish
  in none of your products can only be added as a guess, which stays marked
  "to confirm" until you accept or correct it. A new guide chapter says what such
  a program can do and what leaves your computer when it does.
- **Questions in SQL over MCP.** A connected program can also ask a question of
  its own in SQL. It can only read, reaches no file and no setting, sees no GPS
  position, and is stopped after five seconds or a set number of rows.
- **Energy balance on the Nutrition screen.** What you ate against what Garmin
  says you burned, for the day you are looking at and for the week ending on it,
  with a deficit written as a minus and a surplus as a plus. A day nobody logged,
  a day without Garmin's figure and today itself get no balance, and say why,
  rather than a figure nobody measured; the week's average says how many days it
  covers and how much of the energy eaten was a guess. Energy burned is Garmin's
  own estimate, and the panel says so.
- **Connecting your Garmin account.** Sign in on the **Data** screen, with the
  code Garmin sends if your account asks for one, and the application downloads
  your activities, daily summaries, sleep and heart-rate variability: the last
  90 days the first time, then what is new, by itself every 6 hours (changeable
  in **Settings**) and whenever you press **Sync now**. A sync runs in the
  background with a progress bar, carries on if you leave the screen, and can be
  cancelled; every day already stored stays. It only reads: nothing in your
  Garmin account is changed. **Your password is sent to Garmin once and stored
  nowhere**; only the sign-in Garmin returns is kept, on this computer, and it is
  never part of a backup or an export. An activity you already uploaded is not
  imported twice. When Garmin asks for a pause the application waits longer each
  time, up to a day; when Garmin refuses the sign-in it stops and asks you to
  sign in again. Offline mode hides all of it and makes no connection. Garmin
  offers no public interface for this, so an unofficial one is used, and
  uploading FIT files keeps working if it ever breaks. Body weight from a Garmin
  scale is not downloaded yet.
- **A product catalogue that works without the internet.** Open Food Facts
  publishes its whole database as one file; download it once, and the **Data**
  screen imports it from your computer. Products can then be found by barcode
  and by name with no connection at all, in offline mode too, and a barcode found
  there sends nothing anywhere. The file in your Downloads folder is offered so
  you need not type where it is. The import runs in the background with a
  progress bar, carries on if you leave the screen, can be cancelled without
  changing anything, and says afterwards how many products it took and how many
  rows it skipped and why -- a row with no barcode, no name, an impossible figure
  or a missing one is skipped, never guessed. Choosing a product copies it into
  your own products. **The catalogue is not part of a backup or an export**: it
  is a public database you can download again, and it would make every backup
  gigabytes larger, so after a restore you import the file again. The licence's
  attribution is shown wherever its products are.
- **Looking a product up in Open Food Facts**, by barcode or by name. One of the
  two parts of the application that contact anything outside your computer:
  it sends the barcode or the words you typed, nothing else, and only when you
  press the button for it. A product fetched once is kept, so scanning the same
  packet again costs nothing and sends nothing. A product whose energy or
  macronutrients the service does not record, or records impossibly, is refused
  with the reason rather than stored with a zero somebody might read as a
  measurement -- and a product already in your database is never quietly
  overwritten, so a figure you corrected stays corrected, inside every recipe
  that uses it. In offline mode the controls are hidden, as everywhere else.
- **Recipes.** Save several of your own products as one dish, then put a portion
  of it in the diary without re-entering its parts. A recipe keeps no energy
  figures of its own: it adds them up from your products every time it is shown,
  so correcting a product corrects every recipe that uses it, and you need touch
  none of them. There is a field for **what the dish weighed when it was
  finished**, because two hundred grams of dry rice become about six hundred of
  cooked rice and three hundred grams of batter become about two hundred and
  fifty of cake; when both weights are known and differ, both are shown. A
  recipe you have not filled in yet says it has no figures rather than showing
  zero, which would be a claim that the dish contains nothing. Editing a recipe
  leaves entries already in your diary alone, and deleting one leaves them
  readable, with the name and the figures they were written with.
- **Import straight from the watch.** Plug it in, open it in your file manager
  and paste the folder into *Import from watch* on the Data screen — or click
  one of the folders the application found by itself. The activities are read
  with the same importer as a dropped file, so anything already here is reported
  as "Already here" and nothing is added twice, and the folder is remembered for
  next time. **The watch is only ever read from**: nothing on it is changed,
  moved or deleted, so a failed import cannot cost you a recording that exists
  nowhere else. Copying the files by hand still works and is still documented;
  this only saves the copying.
- **A Body weight screen.** Record what you weigh, see what has been recorded,
  and see how it has moved. The day opens on today and cannot be stepped into
  the future; a comma works as a decimal point; saving the same day again
  replaces the figure rather than adding a second one; and a figure you typed
  can be removed, which brings back whatever a sync had recorded for that day.
  Below seven measured days no trend line is drawn and the screen says how many
  it needs — body weight moves with how much water you are carrying far more
  than with training, so a line through four days would be a drawing of the last
  four showers. The screen works identically with the internet switched off: a
  set of scales and a keyboard need no connection.
- **A day can hold two weights, and both are shown.** If a scale sends your
  weight through Garmin and you also type one in, the one you typed is the one
  the day reports, with what the other source recorded printed underneath. The
  two are never mixed: a typed weight with no body-fat figure does not borrow
  the scale's, which would describe a measurement nobody took.
- **Body weight is the one trend with no good direction, and it says so.** Every
  other trend in the application names a better way — a lower resting pulse, a
  higher heart-rate variability. This one states in plain words that neither
  direction is called better here, because the same half-kilogram is a win to
  one person and a loss to another.
- **Weights in pounds survive the round trip exactly.** Type 165 lb and it
  still reads 165 lb afterwards, not 164.9. Everything is stored in kilograms
  and the conversion uses the exact legal factor in both directions, so nothing
  drifts a little on every save.
- **What the cryptography is, and what it is not, is now written down and
  checked.** `docs/dev/security.md` states, in the vocabulary of a security
  target, which assets the application protects, which threats it is built
  against, which it explicitly is not, and where each promise is enforced in
  code — with the name of the test that would fail if the promise broke. It also
  says plainly what the project does **not** claim: no FIPS validation, no
  Common Criteria evaluation, no assurance level, no audit, no penetration test
  and no side-channel analysis. The README says the same in one paragraph, so
  nobody has to read the document to find the limits.
- **The encryption is checked against published vectors and against a second
  implementation.** AES-256-GCM is run over the Project Wycheproof vectors — 39
  that must decrypt and 27 that must be refused — and Argon2 over the test
  vector in RFC 9106, for all three variants, so a wrong parameter cannot pass
  as a right one. On top of that, an encrypted backup written by the
  application is read back by an independent reader written in Node from the
  format description alone, and a file this one writes with an even number of
  chunks, a flipped byte, an edited header or a missing tail is accepted or
  refused the same way by both. Neither reader is allowed to be the only judge
  of its own format.

- **Uploading activity files, on the Data screen.** Drop `.fit` files or a
  `.zip` archive — including the data export Garmin gives you — onto the panel,
  or choose them with a control that works from the keyboard. Every file is
  reported on its own terms, in its own colour: imported, already here, not
  supported, or failed, with the reason beside it. A duplicate is not dressed as
  a failure, because re-uploading is a no-op by design and is how you recover
  after copying the same folder twice. Below it, an import history remembers
  every upload ever made: a file that became an activity can be found on the
  Activities screen, but one that was already here or could not be read leaves
  nothing else behind anywhere, so this list is the only record of it.
- **Pictures in the README, and they are generated.** Four screens in each
  language, produced from synthetic demo data by a test rather than taken by
  hand, so they are regenerated whenever a screen changes. A test asserts that
  nothing real can reach them: the only coordinates in the database they are
  made from are the fixtures' own.

- **The nutrition diary.** A day at a time, by meal, with the energy and the
  three macronutrients against a daily target. Add a portion by searching your
  own products or picking from a recently-used list ordered by how often you
  actually use each one; add a product you do not have yet without leaving the
  panel; change a weight or remove an entry; copy a whole day or one meal onto
  another date; and record water in 250, 330 and 500 ml steps with an undo.
  **Every figure comes from a stored product**: there is no energy or
  macronutrient field anywhere in the request, so nothing a browser, the
  assistant or an external client believes can enter the diary as a measurement.
  A weight you change is worked out again from the product rather than scaled,
  and correcting a product never rewrites what an older day said. The one kind
  of entry that is a guess is marked as one, kept apart in the day's totals, and
  stays an estimate after you accept it — accepting stops it asking, it does not
  turn it into a measurement. See the new
  [nutrition diary](docs/user/en/nutrition.md) chapter of the user guide.
- **The Recovery screen.** Last night's sleep, with the night drawn as one bar of
  its stages; your heart-rate variability against your own usual range; the
  figures your watch collects across the day; and trends over 30, 90 or 365 days
  for time asleep, sleep score, variability, resting pulse and stress.
  Each trend says how many days it actually measured and which way is better,
  draws **no line below seven measured days** while still plotting every day, and
  is fitted so one forgotten watch cannot swing it. The change under each chart
  is given over the days measured, not over the window asked for.
  **The screen is empty today and says so**, once above the panels: sleep,
  variability and the all-day figures travel through Garmin Connect, which a
  later version will synchronise, and an activity file carries none of them. In offline mode
  the wording changes, because there the connection is refused rather than merely
  missing. Moderate and vigorous minutes are shown as the two figures the watch
  recorded, rather than added into one score by counting a vigorous minute
  twice: that is a convention, not a measurement. See the new
  [Recovery](docs/user/en/recovery.md) chapter of the user guide.
- **The Settings screen.** Language, units, offline mode, where backups are
  written, how many are kept, the address another program connects to, and which
  version you are running. Everything on it takes effect at once; nothing needs a
  restart. The language and unit controls at the top of the window now remember
  your choice for other browsers too, instead of only for the one in front of
  you — they and the ones on this screen do exactly the same thing.
  Choosing a backup folder that cannot hold backups — a relative path, a path
  inside a file, a folder that cannot be created — says so and changes nothing,
  instead of accepting it and failing when the first backup is due. See the new
  [Settings](docs/user/en/settings.md) chapter of the user guide.
- **Settings finds the models your computer can run**, so nobody has to type a
  model identifier. Type the address of Ollama or a llama.cpp server, press
  "Ask what it offers", and choose from the list. Every model is marked
  *unmeasured*, because none has been tested against this application's own
  function calls yet and a model that cannot make them is useless to the
  assistant; a model your runtime has not loaded says so, because the first
  answer from one takes far longer. When nothing answers, the screen says which
  of the things that can go wrong actually did. This works in offline mode, on purpose: a
  model on your own computer is not an internet connection, and an address
  anywhere else stays refused. A **Model** field beneath the list holds the
  identifier itself: choosing one fills it in, it is what shows you tomorrow
  which model is saved, and you can type into it — which is the only way to name
  a model on a program that does not answer "Ask what it offers" at all.
  An address written without `http://` — `127.0.0.1:11434` — is understood, and
  one that is not an address says so. **Ask what it offers** only looks: the
  address and the model are stored together, by the Save button or by choosing
  from the list, because an identifier is no use without the address it lives
  at. That is also how you record a program that has moved to a different port —
  type the new address and press Save, and the model you chose stays as it was.
  In offline mode an address that is not on your own computer is refused when
  you save it, not left to fail later.
- **The backup schedule runs.** Daily or weekly, chosen on the Data screen under
  "Scheduled backup". It
  sleeps until a backup is due rather than checking the clock, so an idle application
  still costs nothing, and a backup owed from while the computer was switched off is
  taken shortly after it starts instead of waiting for the next midnight. The Data
  screen says what the schedule is doing, when the next one is due and when the last
  one ran. Changing the setting takes effect at once — turning it on, turning it off
  or moving the backup folder needs no restart. If a backup cannot be written, the
  Data screen says so and the next attempt is at the next due time rather than every
  few seconds. If a backup from another computer is waiting for your answer, the
  schedule **pauses** instead of overwriting it, and says so; answering the notice
  starts it again.
- **Old backups are tidied up**, keeping the number you chose. It only ever deletes
  copies this computer made on a schedule: the one written before a restore, one you
  uploaded yourself, and one that arrived from another computer are all left alone.
- **A scheduled backup into a folder your cloud client mirrors needs its password
  remembered**, because nobody is there to type it. The password goes into the
  operating system's own keyring and nowhere else, and until you store one the Data
  screen says the schedule cannot run and why — it will not quietly write somewhere
  else and let you believe your backups are in the cloud.
- **You can let it remember that password, from the Data screen.** Nothing is stored
  until a window has said what will be kept, where, what it lets happen, and the part
  that cannot be undone: a password nobody remembers cannot be recovered, and every
  backup encrypted with it stays unreadable. Closing that window stores nothing.
  Afterwards the screen says so and offers three things — change it, which asks again
  from the start because agreeing to keep one password is not agreeing to keep
  another; forget it, which takes it straight back out again; and a printable
  reminder to keep the password in a password manager, which never contains the
  password itself and comes out of the printer as one sheet rather than dragging
  the whole Data screen onto paper behind it. On a computer with no keyring at all the screen says that plainly
  instead of offering a button that cannot work, and backups you write by hand carry
  on as before.
- **A backup that arrived from another computer is offered on start.** If the backup
  folder holds a file this computer did not write — because a sync client brought it
  from another machine — a line above the screen says so and offers the Data screen.
  It is never restored automatically, and dismissing it dismisses that backup and
  everything older. A backup written on a schema version this copy does not know yet
  is still mentioned, and says it cannot be read until the application is updated.
- **Export everything to CSV or JSON.** A plain dump anyone can open: one file per
  table in a ZIP, written to `Documents/open-garmin-insights/exports/`. CSV for a
  spreadsheet, JSON for a script, and the long time series as newline-delimited
  JSON so it need not be parsed whole. Each archive carries a `README.txt` listing
  the tables, their row counts and the unit behind every numeric column.
- **A Data screen to do it from.** It lists every table and how many rows each
  holds, names the folder the file will land in before anything is written, and
  can export one table on its own.
- **A folder a cloud client mirrors is recognised, and treated differently.** The
  application refuses to run with its database inside one — DuckDB's file has a
  single writer, and a sync client uploading or locking it mid-write is a second —
  and says which service it found and why, so the guess can be checked. Backups may
  still live in such a folder, but not an unencrypted one: the warning you agree to
  is about a file that stays on your computer, not one that leaves it. The copies
  the application takes by itself, before a restore and before a migration, are
  kept out of such a folder too — they have no password and nobody is there to type
  one, so they are written next to the database instead, and the screen says where.
  The Data screen asks for the password up front in that case and says which service
  it found, rather than offering a button that cannot work. Backups kept next to the
  database are listed on the Data screen alongside the others, marked as being in the
  other folder, and can be restored from exactly as any other. A backup you upload
  yourself goes there too: you handed it over to restore from, not to have a readable
  copy of everything uploaded on your behalf. When every backup you have is in that
  other folder, the list says so once instead of repeating it on every line, and a
  row always restores its own file even when a file of the same name is in both.
- **Backup and restore.** `.ogibackup` is a ZIP of one Parquet file per table,
  the settings, and a manifest naming every file with its SHA-256, so a backup is
  checked before it is trusted — and a damaged one is refused before anything is
  touched. Restoring saves the database it is about to replace first, so a
  restore from the wrong file can itself be undone.
- **A backup can be protected with a password.** Argon2id and AES-256-GCM, with
  the file's age still readable without the password so the application can tell
  which of two backups is newer. A wrong password is reported as a wrong password
  rather than as a damaged archive — though the cipher cannot tell a wrong
  password from an altered header, and the message says so instead of promising
  the file is fine. A file that has been truncated, added to or reordered does not
  open at all. Restoring an encrypted backup
  protects the copy it saves first with the same password. **The schedule and the
  cloud rotation are not built yet.**
- **The Data screen does all of it.** Two panels: one writes a backup, with or
  without a password; the other lists what is in the folder, takes a file from
  another computer, and puts one back. Nothing is replaced until the question has
  been answered, and that question **names the file, when it was made, which
  version made it and how many rows it holds** — because the row you clicked is
  behind the window, and two backups from the same day differ by nothing else.
  After a restore the screen says plainly that every other screen is still showing
  the data that was replaced, and offers to reload. The copy saved before a
  restore is named `-before-restore`, so it is still recognisable in the list once
  that reload has cleared the line naming it. On a narrow screen the table is
  wider than its panel and scrolls sideways; the **Restore…** column is pinned to
  the right edge so the way back never scrolls out of reach.
- **Writing a backup warns about the right thing.** Without a password: it is not
  encrypted and holds every GPS position, including the ones at your front door.
  With one: a lost password cannot be recovered, by you or by us, so save it in a
  password manager first. Never both, because a warning shown every time is a
  warning nobody reads.
- **An update that changes the database makes a backup first.** When a new
  version has to change the shape of the database, the old one is saved before
  anything is touched, named `-before-migration` so it is recognisable. If that
  backup cannot be written — no space, a folder that is not writable — **the
  update to the database does not happen**: the application stops and the
  previous version still opens the data. What to fix is written to the log file
  in the application's data folder — on Windows there is no console window to
  print it to, and no screen is reached, so that file is where to look. A first
  start writes nothing, because there is nothing yet to save.
- **The export warns, in the file itself, what it is.** It is **not encrypted** and
  it holds **every GPS position in the database, among them the ones at your front
  door**, so writing one needs an explicit acknowledgement rather than a single
  click, and the warning is repeated inside the archive so it travels with the
  file. It is also **not a backup** and cannot be restored from; `.ogibackup` stays
  the only way back.

### Fixed

- **A sync or an import was listed a moment before its work began.** Found on
  Windows 11, where a test caught it in that moment. Read from the code, a
  shutdown in the same moment would not have waited for the work and could have
  closed the database under it; that was not seen happen.
- **The README's offline install folder carried the documentation tools.** The
  `uv export` command kept Sphinx and its theme; it now exports only what the
  application needs. Verified on Windows 11 and on Linux with no network.
- **Typing straight after opening a screen could go nowhere.** Moving focus to
  the new screen's heading could happen a moment after you had already clicked
  into a field, such as the assistant's question, and what you typed was lost.
  Focus is now left where you put it.
- **A route video could not be made in Firefox.** The window said the browser
  could not draw or encode the file, and nothing was written, for both the MP4
  and the WebM. Firefox now makes both.
- **Asked to estimate a dish, the assistant could ask you for the figures
  instead.** The estimate tool said to ask first when nothing was found, without
  saying that this applies only when you have not asked for an estimate. Gemma 4
  E4B read it the strict way in 5 of its 14 estimate cases. It now says that once you
  have asked, the figures are the model's to estimate, and that it must still ask
  when you have not.
- **On Python 3.12, every tool description an assistant was given kept the
  source code's indentation.** The descriptions are now the same on every
  supported Python version.
- **The one-file executable did not start, and the release's wheel had no
  interface.** Found by the first run of the release build: the executable
  stopped at start-up on both Windows and Linux, and the wheel the release builds
  left out the web interface. Both are fixed, and a test now starts the
  executable's entry file the way the executable does.
- **A local model's failed reply was blamed on the address.** When the program
  serving a model fails on one reply — llama-server does when a small model
  writes a tool call it cannot read — the assistant said the address was not the
  right kind of endpoint, which sent you to fix an address that was right. It now
  says the server failed on that reply and that asking again may work.
- **The assistant's rules allowed a guess nobody asked for.** The rules a model
  is given said an estimate may be stored once a search finds nothing, so a
  model asked to log a dish you have no product for could store its own figures
  without asking. Now it offers what the search found or asks you, and estimates
  only when you ask for an estimate. It is also told where the meal's id comes
  from, instead of guessing one. The rules shown in Settings are version 2.
- **A search for a brand and a product together found nothing.** "Pinewood Oat
  Flakes" did not find Oat Flakes by Pinewood, because the whole phrase had to
  appear in the name or in the brand. Every word is now looked for in either,
  in any order, in your products and in the imported catalogue, and punctuation
  is ignored, so "Pinewood (Oat Flakes)" finds it too.
- **The Linux executable handed its own libraries to the programs it starts.**
  The one-file build puts its unpacked libraries first on the search path, and
  the browser opened at start and the file manager behind Open folder would have
  inherited that, which can stop a system program from starting. They now get
  the search path the computer had. Found from PyInstaller's documentation, not
  seen happen: no executable has been built with it yet.
- **A failed step on the Assistant screen gave no reason.** Every failure read
  "Error executing tool" and the tool's name, whether the tool refused or the
  model sent arguments of the wrong shape. It now shows the tool's own reason,
  such as `unknown_food_item`, or `invalid_arguments` and `unknown_tool` for
  the model's own mistakes.
- **Starting the application a second time did nothing.** Only one copy can use
  the data at a time, and the second one stopped with an internal error -- on
  Windows, where there is no window, a double-click with no visible result. It now
  opens the copy that is already running in the browser, and if something else
  has the data open, the log says so in a sentence.
- **"Fetched from Open Food Facts" never appeared.** A barcode looked up in the
  service was chosen at once, and the chosen product replaced the part of the
  panel the note was in, so the one sentence saying that something had been sent
  out was never on screen. It is now shown beside the chosen product. Found by a
  browser test once the product catalogue gave it a lookup it could press without
  reaching the service.
- **The Open Food Facts attribution was promised and missing.** The guide said
  the licence was named where the products are listed; nothing on screen named
  it. It is now shown under every result from the service or the catalogue.
- **Offline mode had a second way out that it did not control.** The application
  routes every request through one module, which is where offline mode is
  enforced -- but the database engine underneath it can also fetch a file from
  the internet on its own, and would have downloaded an add-on to do it. Nothing
  in the application asked it to yet, and nothing you could press would have; it
  was found while planning the feature that would have been the first to. The
  engine is now told it may use only what ships inside the application, so there
  is one way out and offline mode governs it.

- **The Body weight screen scrolled sideways on a narrow window.** In a window
  around 768 px wide -- half a screen, or a small one -- the whole page slid left and right
  instead of the log table scrolling inside itself, so the navigation and the
  heading ran off the edge. It was the only screen that did it, and it was worse
  in Polish than in English because the widest thing in the table is a sentence.
  The log now stays inside its panel and scrolls on its own, and the date and
  its two arrows sit together on a row of their own rather than being squeezed
  into a column sized for a text field.
- **A chart could print a number next to the wrong gridline, or the same number
  twice.** On a chart whose values span only a little -- the altitude of a flat
  run or a paddle, where the whole activity fits in a couple of metres, or a speed
  that varies by four hundredths -- the gridlines fall closer together than the
  figures being printed, and each was rounded to the nearest. So the line at
  115.5 m read "116", half a metre from where it was, and the real 116 read "116"
  as well; the speed chart printed "8.7" three times down its axis. Each gridline
  is now labelled with as many decimals as it takes to name it exactly: 115.5 and
  116.0, 8.650 and 8.675 and 8.700.
- **Typing in the backup folder while it was saving threw away what you typed.**
  Press Save and keep typing: the moment the save finished, both the folder and
  the number of copies to keep snapped back to what had just been sent, and the
  Save button went dead because the screen believed nothing had changed. The
  window is thousandths of a second on your own computer, which is why it read as
  the screen misbehaving rather than as a race. The answer now reaches only a
  field you have not touched since pressing Save -- so a folder typed meanwhile
  stays, and a folder left alone is still tidied to what was stored.
- **On Windows, reading the settings while they were being saved could return
  the defaults.** A save replaces the settings file by renaming a new one over
  it, and on Windows anything that opens the file during that rename is refused
  rather than given either version. The refusal was answered with the built-in
  defaults, so for that instant the application could believe the language was
  English, the units metric and offline mode off, whatever the user had chosen.
  A busy file is now waited out instead of guessed at. It was not a rare
  collision: nearly every read taken while a save was in flight came back wrong.
  Linux was never affected, because its rename is invisible to a reader.

- **The list of models could be shown against the wrong address.** Asking a slow
  endpoint what it serves takes a moment — a model that is listed but not loaded
  makes the first request read gigabytes — and the address field stays editable
  while it waits. Retyping the address in that moment made the answer from the
  first endpoint appear as though it had come from the second, and choosing a
  model there saved an address and a model that belong to different runtimes.
  The list is now tied to the address it was actually fetched from, so it simply
  disappears when the field changes, as it already did in every other case.

- **One setting could silently undo another.** Two changes made at the same
  moment each read the settings file, applied their own change to what they
  found, and wrote it back — so the second quietly replaced the first. Asking
  for Polish and for imperial units together left the file saying English and
  imperial, with no error and nothing on screen: the language control simply had
  no effect. Reading, applying and writing are now one operation, so both
  changes survive.

- **Changing a setting could fail outright when something else was saving one.**
  Two saves at the same moment — the language control at the top of the window
  is one of them — were staged under the same temporary filename, so whichever
  finished second found the file already gone and the change was refused with a
  server error. Measured at 194 failures in 480 concurrent writes. Each save now
  stages under a name of its own: the last one wins, as it should on a machine
  with one user, and nobody sees an error.

- **The import history's column headings stayed in English** after the language
  was switched. They were built once when the panel was created, so every title
  around them changed and they did not. Found by looking at a Polish screenshot
  rather than by a test: the test that claimed to check Polish read only the two
  panel titles, which are translated in the template and could never have been
  wrong. It now reads the headings and the reasons as well.
- **The reason beside a file that was not imported was written in English** by
  the importer and shown as it came, so a Polish screen read "not a FIT file".
  The backend returns a code now and the interface says it in the language in
  use, with a test comparing the codes one side writes against the ones the
  other can say.
- **The restore list could not be reached by its own tests** once the upload
  panel appeared above it on the same screen: they asked for the first row on
  the page rather than the first row of that table.

- **Typing a number did nothing on some fields.** A field declared as text was
  handed a number by the framework, and the handler that read it failed silently:
  the button made no request and showed no message. Numeric fields now keep what
  you typed, accept a decimal comma — `12,5` — as Polish writes it, and a button
  that cannot do anything is visibly disabled rather than inert.
- **A unit was printed twice** beside a target bar, as "140 g g".
- **The figures in a meal did not line up.** Each entry sized its own columns, so
  an entry still waiting to be confirmed — which carries one extra button —
  pushed its own weight, energy and macronutrients sideways. Measured on one
  meal of four entries: the energy sat in four different places. They now share
  one set of columns down the whole meal.
- **An entry was hard to read on a narrow window.** Below 768 px the five
  columns wrapped into four ragged lines, with the energy alone under the name
  and the buttons under the macronutrients. The name now takes a line of its
  own, the figures sit together on the next, and the actions are at the end of
  it.
- **A product can be given a barcode.** The field was missing although the
  application has always stored one, so a barcode could not be entered at all.
  Two products cannot share one, and the screen says so instead of silently
  refusing.
- **The new-product form says what a blank macronutrient becomes.** It is stored
  as zero and then printed as `0.0` beside every portion of that product, which
  is a figure nobody measured. The form now says so before it happens.
- **Deleting an entry or undoing a drink reported nothing when it failed.** Both
  now say what went wrong.
- **Moving between screens no longer loses the keyboard.** Opening an activity destroys
  the table the link was in, so the browser dropped focus on the page body: a keyboard
  user was silently returned to the top of the document and a screen reader announced
  nothing. Focus now lands on the heading of whatever was opened, and reading software
  announces it.
- **A figure in minutes is no longer labelled a speed.** The fastest sample of a run or
  a swim is shown as a pace, but the heading above it always read "Top speed". It now
  reads "Best pace" wherever the figure is a pace, and keeps "Top speed" for a paddle or
  a ride, which really are measured in speed.
- **The chart panel no longer promises elevation a swim does not have.** It was headed
  "Heart rate and elevation" whatever it held, including on a pool swim, which has
  neither elevation nor a pace trace. It is now headed "Measurements over time".
- **A pool swim is read in minutes per 100 metres, the way swimmers read it.** It was
  shown as a speed in kilometres per hour, which no swimmer uses. An imperial interface
  shows minutes per 100 yards; the pool itself does not change size, only the unit the
  pace is counted in.
- **A gym session is drawn in its own colour.** A watch records a strength session as
  `training`, naming the gym only in a second field the interface never read, so every
  one of them was drawn in the neutral grey kept for unknown sports.
- **A session that covered no ground no longer reads as a measurement of nothing.**
  A watch writes `0.0`, not an empty field, for an indoor or strength session, so the
  activity's own screen said "Distance 0 m" and "Average speed 0.0 km/h" while the table
  beside it already said nothing was recorded. Both now say the same. A flat run still
  shows a climb of zero metres, because that is a real measurement.
- **Leaving an activity no longer leaves it in the browser's history.** After closing an
  activity, the browser's own Back button walked *forward* into the activity that had just
  been closed. An activity opened straight from a link or a bookmark still has a way back
  to the list.
- **Activities were dated one day early west of Greenwich.** A date carries no time, and the
  browser read it as midnight UTC before printing it in its own zone, so an activity recorded on
  the 10th was listed as the 9th for anyone in the Americas. Weekday names were wrong the same way.
- **A failure the translations had no word for showed its own error code.** When the application
  could not be reached at all, the Activities screens displayed the text `error.unreachable`
  instead of a sentence, in both languages.
- **The Activities table's column headings now follow the language.** Everything
  else on the screen re-translated when the language was switched and the eight
  headings stayed in English.
- **One malformed file no longer aborts a whole upload.** A FIT file the
  database refused - two laps carrying the same number, for instance - raised
  out of the importer instead of being reported. Every file queued after it was
  silently never imported, and nothing appeared in the import history. Such a
  file is now one `error` row, and the rest of the batch is imported.
- A lap whose own number is `0` keeps it, instead of being renumbered by its
  position in the file.
- Every file an archive reports on now appears in the import history, including
  members that are not FIT files, so the history accounts for the whole result
  list.
- Heart-rate zone bounds can no longer step backwards on a file that reports
  more zones than boundaries.

### Security

- **Another website open in the same browser can no longer use the
  application.** Before this, a page anywhere could send a request to the
  application's address, and a page using a trick called DNS rebinding could
  even read the answers: activities, routes, the diary. Now a request is refused
  unless it comes from the application's own page or from a program on this
  computer that is not a browser. A browser-based MCP tool running on another
  port is refused too. The official MCP client library still connects; no
  desktop program such as Claude Desktop has been tried yet.

### Added

- **A way past the navigation, for anyone using a keyboard.** Nine navigation items stood
  between the top of the page and the content, and they had to be tabbed through on
  arrival at every screen. The first press of Tab now offers "Skip to content", which
  appears only while it has focus, so it costs a mouse user nothing.

- The application starts, serves its interface on `127.0.0.1` and opens a
  browser. If the port is taken it picks the next free one and says which.
- A local DuckDB database with the full version-1 schema, created and migrated
  on first start.
- Offline mode, by setting or by the `--offline` flag. In it, the outbound HTTP
  client refuses every non-loopback address.
- An MCP endpoint at `/mcp`, so an external client can be pointed at the
  application before any tools exist.
- English and Polish interfaces, chosen from the system language and switchable
  without restarting.
- A light and a dark theme, following the system until you choose.
- A component gallery at `/dev/components`, showing every shared component in
  both themes and both languages.
- An HTTP API: health, application metadata, reading and writing settings, and
  the meal slots.
- **Upload FIT files.** Activity files from a Garmin watch are read in full:
  the session, its laps, its heart-rate zones and the whole recorded series.
  Uploading the same file twice changes nothing. A file that is not an activity
  is reported as unsupported instead of failing the rest of the batch.
- **An Activities screen.** A dense, paged table of every session, filtered by
  sport, and a detail view for one: its figures, its laps, its time in each
  heart-rate zone, and charts of heart rate, pace or speed, altitude and
  cadence.
- **Heart-rate zones are coloured, coolest to warmest**, on the zone bars and on
  the heart-rate chart itself, which changes colour as the trace crosses from
  one zone into the next. The zone boundaries are the ones your own watch
  recorded for that session.
- **Imperial units.** Metric stays the default everywhere. Imperial switches the
  whole interface to miles, yards, feet, pounds, minutes per mile, miles per
  hour and Fahrenheit. The two settings are independent of the language: Polish
  still writes a decimal comma in imperial.

### Notes

- Windows and Linux. macOS is not supported, because it cannot be tested.
- Charts never receive more than about 2 000 points. A longer activity is
  averaged into that many before it is sent, and the screen says how many
  records it came from.
- Nothing leaves your computer. There is no account and no telemetry.
