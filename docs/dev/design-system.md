# Design system

Tokens first, components on top of the tokens, and nothing else. No UI library,
no CSS framework, no icon font. The gallery at `/dev/components` shows every
shared component in both themes and both languages.

Describes: `frontend/src/lib/tokens.css`, `frontend/src/lib/components/`,
`frontend/src/lib/fonts.css`.

## Tokens

`tokens.css` is **the only file allowed to contain a raw colour or a pixel
literal.** Everything else uses custom properties. It defines:

- a neutral scale, one accent (deep teal), and semantic colours for success,
  warning, danger and info, each with a subtle background variant
- a 4 px spacing grid, `--space-1` upwards
- a type scale, `--text-xs` to `--text-2xl`
- one radius, two shadow levels used sparingly
- two border widths: `--border-width` for every ordinary edge, and
  `--border-width-thick` for the one case that needs to be noticed, the left edge
  of a notice
- a colour per sport, so a sport keeps its colour on every screen
- a colour per charted metric (`--metric-heart-rate`, `--metric-altitude`,
  `--metric-cadence`, `--metric-power`, `--metric-hrv`, `--metric-stress`,
  `--metric-sleep`, `--metric-weight`), because **a measurement is neither a
  status nor a sport**:
  heart rate is not an error and an altitude trace is not hiking, so neither
  borrows `--danger` or a sport colour. **The palette is now full**, and
  `--metric-weight` says so: every candidate for it was measured in CIE Lab
  against all 26 chart colours in both themes, and the best-separated one is
  still only 19 ΔE from `--metric-heart-rate`, while teal came out 4 ΔE from the
  accent, slate 0 from `--sleep-awake` and cyan 0 from `--sleep-rem`. It was
  taken anyway rather than borrowed, because the rule is about *meaning* and not
  about crowding — body weight is not a status and not a sport, and no screen
  draws it beside a pulse. A thirteenth hue will have to replace one of these
  rather than squeeze between them. Heart-rate variability gets its own
  token rather than borrowing `--metric-heart-rate`: it is a different
  measurement, and the Recovery screen draws both at once
- a four-step sleep ramp, `--sleep-deep`, `--sleep-light`, `--sleep-rem` and
  `--sleep-awake`, deepest to awake, so the night reads as one scale rather than
  as four unrelated colours. Awake is the neutral grey, for the reason `--zone-0`
  is: it is the absence of the thing being measured
- a seven-step heart-rate zone ramp, `--zone-0` to `--zone-6`, coolest to
  warmest
- `--fasting`, the fasting ring's arc: a deep cyan in light and a pale one in
  dark. Fasting is neither a sport, a metric nor a status, so it borrows none of
  them. Measured in CIE Lab against every chart colour, its nearest neighbour is
  `--sport-swimming` at 16.5 ΔE in light and `--sleep-rem` at 12.8 in dark; no
  screen draws it beside either. Its contrast against the surface is 9.1:1 and
  14.2:1
- light and dark, switched by `data-theme` on `<html>`

A theme script runs before first paint, so a reload in dark mode never flashes
white.

## Typography

IBM Plex Sans for text, IBM Plex Mono with tabular figures for numbers, both
self-hosted as WOFF2 subset to Latin and Latin Extended: two text weights and
one mono weight, 105 kB in total against a 120 kB budget. Tabular figures matter
because a column of numbers that shifts as it updates is unreadable.

## Components

Hand-written, all twenty of them, in `frontend/src/lib/components/`:
`AppShell`, `ArrivedBackup`, `Badge`, `Button`, `Chart`, `ConfirmDialog`, `DataTable`,
`EmptyState`, `ErrorState`, `Icon`, `LanguageSelect`, `LoadingState`, `Panel`,
`ProgressBar`, `Ring`, `SelectField`, `StatRow`, `TextField`, `ThemeToggle`,
`Toggle`, `UnitSelect`. `icon-names.ts` beside them lists the icon set,
extracted because a type derived from the component's props could not be used.

`ConfirmDialog` is a native `<dialog>` opened with `showModal()`, never a
hand-rolled overlay: the browser then does the three parts that are easy to get
wrong — focus moves inside and stays there, Escape closes it, and everything
behind it is inert. It is for naming a consequence before it happens, so its
confirm button defaults to `danger` and its backdrop uses `--backdrop`, which
exists in both themes. It takes a `testid`, and **a screen with more than one
dialog needs it**: the Data screen carries three, and a bare `dialog` selector
then matches all of them, open or not. The testid also names the confirm button,
as `<testid>-confirm`.

`ArrivedBackup` is the one thing drawn **above** a screen's own content rather than
inside it: a backup turned up in the folder that this computer did not put there, and
that belongs to no single screen. It is a row with a left edge and a tinted background
from `--info` and `--info-subtle`, not a card — the content under it is already
panelled and a panel inside a panel is what the rules forbid. It offers the Data
screen and never a restore: a restore replaces every row in the database, and the
summary with its row counts is part of that decision, so it stays where it already is
instead of being duplicated into a bar. Dismissing it is permanent for that file and
everything older, which is what makes it a notice rather than something to put up with.

`DataTable` can put a **second line under a cell**, with `sub` on the column naming
another key of the row. It is muted and one step smaller, and an empty value draws
nothing, so it marks the rows that differ rather than adding a column that is blank
for most of them: the backup list uses it to say which files are kept in the other
folder. It is not a place for a second value — a value gets a column, where it can
be aligned and compared — only for a note about the row.

**It is for some of the rows, not all of them**, and the caller has to decide which
case it is in. A screenshot of the backup list caught the other one: a user whose
backup folder has always been mirrored can have *every* listed file in the other
folder, and the mark was then on all twenty-five rows and answered nothing. The
panel passes `sub` only when the list is mixed, and says it once underneath
otherwise, in a sentence written for that case. A mark that is always there is
decoration.

A heading may **break onto a second line** with `wrapHeading` on its column. It
breaks only when the table is short of width, so with room to spare nothing
changes. Use it on a long heading over short figures: in Polish "Tempo /
prędkość", "Średnie tętno" and "Suma podejść" head columns of a few characters,
and once the activity list gained a type column they pushed it 11 px past its box
at 1280 px. Every other heading stays on one line, as before.

A column's **cells** may break onto several lines with `wrap`, which also gives
them a minimum width, `--cell-prose-min`. It is for a sentence in a table of figures -- the
reason a set or a pool length was flagged -- which on one line pushed the sets
table 23 px past the page at 1280 px. Figures never wrap: a number broken over
two lines is misread.

`DataTable` can **mark rows** by position with `marked`: the laps a chart
selection touches. A marked row gets `--accent-subtle` behind it and an
`--accent` bar on its left, and its first cell carries `markedLabel` as hidden
text, because a colour says nothing to a screen reader.

`DataTable` has two ways to act on a row, and they are not interchangeable:

- a `link` column, when the row *opens* something. One control, and the keyboard
  gets it for free.
- an `actions` snippet, when the row is *acted on* — a backup to restore, a diary
  entry to remove. It renders one extra last column, per row. Pass
  `actionsLabel`: a header cell with nothing in it is announced as blank, and the
  caption does not say what the column is for.

That action column is **pinned to the right edge** and the rest of the table
scrolls under it. Cells do not wrap, so one long value — a 46-character backup
filename — makes the table wider than its panel, and `overflow-x: auto` then
hides the right-hand end with nothing on screen to say so. Measured at 768 px
before the column was pinned: the restore button ran from x=747 to x=836 against
a 768 px viewport, so the only way back from a wrong restore was off screen. A
row's one way to act on itself must not be the first thing to disappear.

Its edge is drawn by a `::before` hairline rather than `border-left`, because
`border-collapse: collapse` hands the border to the table, which scrolls: the
border is simply not painted on a sticky cell, and the column beneath then looks
cut mid-word instead of tucked under another.

`SelectField` and `TextField` take an optional `testid`, which they put on the
control. Position is not a name: a suite that addressed `select >> nth=2` broke
the moment a field was inserted above it. `TextField` also passes
`autocomplete` through, which a password field needs — `new-password` stops a
browser filling a stored site password into a field that is not one. It also
offers `datetime-local`, for the one place a person types a moment rather than a
day: when a fast began. The browser shows that value as wall time in this
computer's zone, and `lib/fasting.ts` turns it into an instant before it leaves
the page, so the server never receives a time without an offset. **The browser,
not the page, formats that field**: Chromium writes it in the browser's own
language, so the Polish interface in the test browser, which runs in English,
shows `12/27/2026, 12:45 PM` there.

**`TextField` has no `number` type; it has `numeric`.** `numeric` renders
`type="text" inputmode="decimal"`, so the value stays the string the component
declares and a decimal comma is accepted. `type="number"` fails on both counts:
Svelte coerces `bind:value` on one to a **number**, which silently contradicts
the declared type and broke two handlers that parsed the value as a string, and
the browser does not reject a decimal comma in such a field — it does something
worse. Measured in the Chromium this project tests in (HeadlessChrome 159), a
Polish `1,5`:

| how the value arrives | `input.value` | `validity.valid` |
|---|---|---|
| typed, keystroke by keystroke | `15` | `true` |
| set directly, as a paste does | `` (empty) | `true` |

So a correctly typed one and a half is silently read as fifteen, and a pasted
one silently becomes nothing. Neither is flagged: the field reports itself valid
in both cases, so no error state can catch it. Parsing stays with the caller,
which knows what the figure means; the component only promises to hand back what
was typed.

**A list of rows that share columns puts the grid on the list, not on the row,
and each row borrows the tracks with `grid-template-columns: subgrid`.** With a
grid on every row, each row sizes its own columns from its own contents, so a
row carrying one extra control — a diary entry still waiting to be confirmed —
widens its action column and shifts that row's figures sideways. Measured in the
nutrition diary before the fix: four entries of one meal put their energy column
at four different places, 337, 743, 1133 and 1535 px. Tabular figures are
pointless if the columns move. The promise is alignment **within** one list;
aligning across lists would make one panel's longest product name drag every
other panel's figures, which is worse than the problem.

**`ProgressBar` prints `unit` only when it is drawing the numbers itself.** A
caller that passes `figures` is writing the whole line, and a written-out figure
puts the unit between the numbers — "73.0 / 140 g" — so appending `unit` as well
printed it twice. The other half of that rule is the caller's: a `figures` string
has to carry the unit, because nothing else will add it.

`SelectField` also takes an optional `onchange`, called with the new value. A
select that *does* something on being changed — the backup schedule saves
immediately — cannot use `bind:value` alone, because binding cannot tell the
user picking a value from the surrounding screen loading one into the field, so
such a select would save the value it was just given on every load.

`ConfirmDialog` separates **`busy`** from **`confirmDisabled`**. `busy` means
something is in flight and locks both buttons, because neither should start a
second one. `confirmDisabled` means the form in the dialog is not complete yet
and locks only Confirm. Passing "not ready" as `busy` disabled **Cancel** too,
so a dialog asking for a password could only be left with Escape until a valid
one had been typed into it — found by review, and invisible to the tests that
found it because they all happened to cancel with Escape. A way out is not a
thing to earn.

`ConfirmDialog` also takes **`printable`**, which marks the one dialog whose
contents are meant to reach paper. Such a dialog is **moved to be a direct child
of `<body>` when it is created**, and `@media print` in `tokens.css` then gives
every other child of `<body>` `display: none`.

The move is there because of what the printer does rather than because of
anything on screen. The first version hid the page with `visibility: hidden`
and revealed the dialog's subtree, which looks equivalent and is not: hidden
content keeps its layout, and the printer paginates the layout. Printing the
reminder from the Data screen produced **one page of reminder followed by two
blank sheets** — measured on a real PDF, since neither a screenshot nor a
visibility assertion can see a sheet count. Clipping the hidden content was
tried next, on the application's root and then on `html`, and changed nothing:
the print layout paginates what is laid out, not what is visible. Only removing
the boxes works, and `display: none` on an ancestor removes a modal `<dialog>`
with it — top layer or not — so the dialog has to be outside the subtree being
removed. A comment node holds the place it came from, so teardown puts it back
and Svelte removes it from the parent it knows about.

The rules carry `!important` because a Svelte-scoped `dialog.svelte-<hash>` has
the same specificity and comes later in the bundle; without it the reminder
printed as a narrow bordered card floating on an otherwise blank page.

They also force the page white. The dialog's text is set to black, `--bg` sits
on `html` and `body`, and a print dialog with "background graphics" turned on
puts the two together: from the dark theme that printed a near-black sheet with
black text on it. **Paper is white in both themes**, which is the general rule
for anything marked `printable`: a theme is for a screen.

Rules:

- **Every screen has an empty, a loading and an error state.** All three are
  components, so no screen invents its own.
- **A figure goes in a `StatRow`; anything else does not.** Its values are set in
  large mono display type, which is right for `148 bpm` and wrong for a
  46-character file name — one wrapped across three lines and swallowed the
  panel it was in. A label beside a bare number is also how the plural problem
  disappears: `TABLES / 18` reads properly in both languages, while
  `TABLES / 18 tables` stutters in English and needs the noun to agree with the
  number in Polish.
- One level of panel. A card inside a card is not allowed.
- Numbers are right-aligned and monospaced; labels are not.
- Icons are individual inline SVGs from one outline set, never an icon font and
  never an emoji.
- WCAG AA contrast, full keyboard navigation, a visible focus ring that is not
  removed.
- Transitions last at most 150 ms, animate only opacity and transform, and
  honour `prefers-reduced-motion`.

## Charts

uPlot, bundled, loaded only on screens that draw charts. One shared theme built
from the tokens. Axis units are always shown, direct labels are preferred over a
legend, and a series never receives more than about 2 000 points: aggregate in
DuckDB first.

`Chart.svelte` is the only component that touches uPlot. Two things about it are
not obvious and are easy to undo by accident:

- **A canvas cannot resolve `var(--token)`.** Every colour is read out of the
  computed style with `getComputedStyle`, and the chart is rebuilt when the theme
  changes, because a stroke already painted cannot be restyled. Hard coding a
  colour here would be the only way to make it look right and is forbidden.
- **A `bands` prop colours the trace by its own value.** The stroke becomes a
  canvas gradient with two stops at each boundary, so the colour steps rather
  than blends: a reading is in one heart-rate zone or the next, never halfway
  between. The same ranges are washed in behind the line at 8% opacity.
- **`selectable` turns the drag into a selection.** uPlot's own drag zooms the x
  scale on release, and every chart that does not opt in keeps that. A
  selectable chart keeps the rectangle and reports it through `onselect` in x
  units; the parent passes the stretch back as `selection`, and it is drawn by a
  separate effect, without a rebuild. After a rebuild or a resize it is drawn
  from uPlot's `ready` and `setSize` hooks rather than straight away, because
  the scales do not exist until uPlot's own microtask has run; and after uPlot's
  double click, which hides the rectangle silently. That is how one drag shows
  on all of an activity's charts. `xEnd` is where the
  records really end, past the last drawn point, so a drag to the right edge
  reaches it. The rectangle is `--accent-subtle` edged in `--accent`.

Heart-rate zone colours come from `lib/zones.ts`. **The zone boundaries are the
athlete's own**, read per activity from the FIT file's `time_in_zone` message;
only the ramp is ours, and it is spread over however many zones the file reports
so the hardest zone is always the warmest colour even on a watch set to five.

Three things the Recovery screen's first screenshot pass changed in this
component, each of which had been wrong on every chart before it:

- **`space: 86` on the x axis.** uPlot's default of 50 px fits about six
  characters of the 11 px mono face, and every x label is longer: `1:23:45` is
  seven and a date is more. The dates overlapped into unreadable mush at any
  tick density uPlot chose, and the duration labels on activity charts had the
  same problem less visibly.
- **`xFormat` and `xLabel`.** The x axis was hard-wired to `formatDuration` and
  to "elapsed time", which is right for an activity and wrong for a trend over
  days. A trend passes `formatDayMonth`: `formatDate` writes the year too, four
  characters that repeat on every tick.
- **`caption={false}`.** The chart's own caption under a heading that already
  names it is noise. `label` is still required either way — the cursor reads it.

A y axis is 56 px wide, which does not fit `7:30:00`. A duration on a trend is
therefore drawn in hours, with as many decimals as the gap between two ticks
needs and no more: five nearly equal nights span a few minutes and at one
decimal that axis reads `7.5, 7.5, 7.6`, while forty nights span half an hour
and one decimal is exactly right.

### A tick must differ from the tick beside it

Said plainly because it was wrong on every chart in the application at once, in
two different units, and nothing but a screenshot found it.

- **`marks` and `fit`.** `marks="points"` draws the samples and no path between
  them; `fit` is a second series, drawn only when the caller has a fit to draw.
  A continuous recording keeps the default line — joining the samples of a
  heart-rate trace is reading it correctly — but one measurement a day is not a
  signal, and a line through those days is a claim. On the Recovery screen that
  claim is the trend itself, which below seven measured days the analytics
  refuses to make. Before this split the chart drew the line regardless, so the
  refusal was stated in words beside a picture that contradicted it.
  `marks="bars"` is the third case, for a sum per period -- a week's distance, a
  day's energy: bars start at zero (the y range always includes it), a `null` is
  no bar, and `xPad` (half a period, in x units) keeps the outermost bars whole.
  A total over every sport and energy are drawn in the accent, being neither a
  sport nor a status; a sum for one sport takes the sport's colour
  ([ADR 0023](../adr/0023-charts.md)).
- **`xIncrs`.** The steps the x axis may use, defaulting to whole seconds and up
  because the default formatter resolves to the second. Left to choose freely,
  uPlot steps by a fifth of a second across a two-minute activity and prints
  `0:00, 0:00, 0:00, 0:01` eleven times; over five days it steps by half a day
  and prints `Dec 17, Dec 17, Dec 18, Dec 18`. A trend passes day steps.
- **28 px of right padding.** The last tick can land on the last sample, where a
  centred label runs half off the canvas: `Dec 21` rendered as `Dec`, `0:02` as
  `0:0`.

The **y** axis has the same fault and still has it. Its formatter comes from the
caller, so the component cannot add a decimal to it, and a near-constant series
reads `8.7, 8.7, 8.7`. Only the trend's own duration formatter was fixed, where
the component owns it.

Sport colours come from `lib/sport.ts`, and `sportColour()` takes **two**
arguments. A FIT file records a gym session as `sport` of `training` with
`sub_sport` of `strength_training`, so a mapping that reads `sport` alone can
never reach `--sport-strength`: the token existed and nothing ever used it.
Every token in the ramp appears in `/dev/components`, which is the only place a
new colour can be checked for contrast in both themes before it ships.

## A screen is a column, not a grid

A screen's panels stack: `display: flex; flex-direction: column; gap:
var(--space-4)`. That is what `Nutrition.svelte` and `Data.svelte` do, and what
`Weight.svelte` does after it was caught doing otherwise.

`display: grid` with a single column looks equivalent and is not. **A grid
item's automatic minimum size is its min-content**, so a panel holding a table
too wide for the column stretches the column instead of letting the table
scroll, and the whole page scrolls sideways. A stretched column flex item takes
the container's width, so `DataTable`'s `overflow-x: auto` does its job.

Measured on the Body weight screen at a 768 px viewport: the log panel's
min-content was 805 px in English and 926 px in Polish, and the page was that
wide. Use a grid for a screen only when a panel needs `min-width: 0` for some
other reason, and say why.

A control that is one thing -- a date between two arrows -- goes on a row of its
own, not into the field grid beside the text fields. In the field grid it gets a
track sized for a field: measured at 768 px, the stepper needed 215 px in a box
184 px wide and spilled out of it. That is its own defect; the page scrolling
sideways was the grid above. The field grids themselves use
`repeat(auto-fit, minmax(13rem, 1fr))`, which is the floor the diary uses and is
wide enough for a label, a number and a unit.

## Units

`lib/units.svelte.ts` is the only place that converts a measurement. Everything
the backend sends is SI, metric is the default, and imperial is a display
setting. Distance switches to yards below a mile exactly as metric switches to
metres below a kilometre, so a 400 m interval never reads as a fraction. The
locale is separate: Polish writes a decimal comma in imperial too.

**A rate is read three ways, not two.** `measureOf()` in `lib/sport.ts` returns
`pace` for a sport covered on foot, `speed` for a paddler or a cyclist, and
`swimPace` for swimming, which is minutes per 100 m and neither of the other
two. Imperial changes the unit to minutes per 100 yd, and **not the pool**: a
25 m pool is 25 m in an imperial interface, because its length is a property of
the water rather than of a display setting. Unlike pace and speed, a swim pace
is computed from any positive speed, with no lower cutoff: measured pool lengths
run from 0.228 to 1.533 m/s, so a floor would render most of them as a dash.

Rings and progress bars are hand-written SVG, not a chart library.

## Focus after a navigation

The one focus style is `:focus-visible` in `tokens.css`, and it is never removed.
What changes is what gets focused.

Clicking a row destroys the table the link lived in, so the element that had
focus stops existing and the browser drops focus on `<body>`. A keyboard user is
then back at the top of the document with nothing announced. `AppShell` therefore
moves focus after every navigation but the first — the first render is the page
loading, and focus belongs where the browser put it.

**The target is the new screen's first heading, not the main region.** Both were
measured. Focusing the region does work, but after a *keyboard* navigation the
region matches `:focus-visible` and the focus style then outlines the whole
content area, clipped by the viewport, which reads as a rendering fault. A
heading takes the same outline and looks deliberate, and a screen reader
announces the title of what was opened rather than the region. The region stays
as the fallback for a screen with no heading.

The heading is not in the document on the frame the path changes, because a
screen is loaded lazily and then fetches. `AppShell` waits for it across frames,
with a bound of about half a second, and falls back rather than hanging.

That covers moving *between* screens. Arriving at one is covered by the **skip
link**, the first thing in the shell and so the first stop of the first Tab. It
lands on the same target a navigation does, the heading — a skip link is only
ever activated by keyboard, so sending it to the region would draw the
whole-content outline on every single use.

It is off the canvas until it is focused, moved with `transform`, which is what
the performance budget allows, and not hidden with `display: none` or
`visibility: hidden`, either of which would take it out of the tab order — the
one thing it is for. It is `position: fixed`, so a screen the user had scrolled
does not leave it near the top of the document, off screen. And it is a
`<button>` rather than `<a href="#main">`, because an anchor would push a
history entry and Back would then undo the skip instead of leaving the screen.

**A screenshot taken while the theme is changing is not evidence.** Transitions are
up to 150 ms, and a shot taken immediately after the theme toggle catches a button
still on its old fill against a background already on the new one — which reads as a
contrast defect that is not there. The review scripts settle before shooting, and a
suspected contrast problem is checked by reading the computed colours rather than by
looking harder at the image.

## Two things the screenshot pass caught, both worth keeping

Neither was found by reading the code. Both came out of the review the process
below requires, which is the argument for doing it.

**A caption style is not a sentence style.** `.filename .label` is uppercase and
letter-spaced, which reads well for a two-word caption beside a value and badly for
a whole explanation: at 1366 px a sentence in it filled the line edge to edge in
small capitals. An explanation gets `.note` — ordinary case, muted, capped at 68ch
— and any path inside it takes `overflow-wrap: anywhere`, because a Windows data
directory is much longer than the one a feature is first measured against.

**Fields in a row share the row.** A `.field` sizes to its own contents, so a pair
where only one carries a hint looks deliberate side by side and mismatched the
moment it wraps — one line wide, the next half of it. The parent gives them
`flex: 1 1 14rem; min-width: 0` instead. This was always true; a longer hint only
made it visible.

**When one control's state changes, check what the labels around it still claim.**
A backup folder that is synchronised disables the write button, and the field beside
it went on saying "Password (optional)" with a hint offering to "leave both empty".
Three statements about one thing, one of them true. The label and the hint switch
with the state.

## What the interface must not look like

The screenshots exist to be reviewed against this list. It is the one part of
the design system that is easier to state as prohibitions, because every item is
something a generated interface reaches for by default.

Not: gradients, glassmorphism, glow, decorative blobs or illustrations. Not a
purple or indigo default palette, not pill shapes everywhere, not heavy shadows,
not a card nested in a card. Not hero sections, marketing copy, exclamation
marks or a "Welcome back" greeting. Not a centred single column under an
oversized heading. Not emoji, anywhere, as an icon or in a label.

Instead, **data first**: dense tables, compact stat rows, charts sized to their
content, navigation down the left, and a capped content width. The application
is a tool somebody reads numbers off, not a landing page.

## Process

Build `/dev/components` before any feature screen. After each screen, take
Playwright screenshots in light and dark, `en` and `pl`, at 1280 px, 1366 px and
768 px, and look at them. 1366x768 is the reference machine's screen, so it is
reviewed rather than assumed. That is how the 768 px bug was found where the progress bars
ran under the rings; the breakpoint moved from 760 px to 900 px.

## Budget

Initial JavaScript 150 kB gzipped, each lazily loaded screen 60 kB, CSS 30 kB,
fonts 120 kB. `scripts/check_bundle_budget.py` enforces it and CI fails when it
is exceeded. A new frontend dependency needs an ADR stating its gzipped size and
why hand-written code will not do.
