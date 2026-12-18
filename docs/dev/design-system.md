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
- a colour per sport, so a sport keeps its colour on every screen
- light and dark, switched by `data-theme` on `<html>`

A theme script runs before first paint, so a reload in dark mode never flashes
white.

## Typography

IBM Plex Sans for text, IBM Plex Mono with tabular figures for numbers, both
self-hosted as WOFF2 subset to Latin and Latin Extended: two text weights and
one mono weight, 105 kB in total against a 120 kB budget. Tabular figures matter
because a column of numbers that shifts as it updates is unreadable.

## Components

Hand-written, all seventeen of them, in `frontend/src/lib/components/`:
`AppShell`, `Badge`, `Button`, `DataTable`, `EmptyState`, `ErrorState`, `Icon`,
`LanguageSelect`, `LoadingState`, `Panel`, `ProgressBar`, `Ring`, `SelectField`,
`StatRow`, `TextField`, `ThemeToggle`, `Toggle`. `icon-names.ts` beside them
lists the icon set, extracted because a type derived from the component's props
could not be used.

Rules:

- **Every screen has an empty, a loading and an error state.** All three are
  components, so no screen invents its own.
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

Rings and progress bars are hand-written SVG, not a chart library.

## Process

Build `/dev/components` before any feature screen. After each screen, take
Playwright screenshots in light and dark, `en` and `pl`, at 1280 px and 768 px,
and look at them. That is how the 768 px bug was found where the progress bars
ran under the rings; the breakpoint moved from 760 px to 900 px.

## Budget

Initial JavaScript 150 kB gzipped, each lazily loaded screen 60 kB, CSS 30 kB,
fonts 120 kB. `scripts/check_bundle_budget.py` enforces it and CI fails when it
is exceeded. A new frontend dependency needs an ADR stating its gzipped size and
why hand-written code will not do.
