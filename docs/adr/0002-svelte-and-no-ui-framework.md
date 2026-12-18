# 0002. Svelte 5 with hand-written components, and no UI framework

Status: Accepted

Date: 2026-12-18

## Context

The interface must load fast on an old laptop, run in two languages, offer a
light and a dark theme, and read as a deliberate product rather than a generated
template. The performance budget is strict: 150 kB of gzipped JavaScript for the
initial load, 60 kB per lazily loaded screen, 30 kB of CSS.

Charts, tables and a nutrition diary need real interactivity, so server-rendered
HTML with sprinkles would end up reimplementing a framework badly.

## Decision

Svelte 5 with runes, TypeScript and Vite, built to static files that FastAPI
serves. No component library, no CSS framework, no state-management library and
no date library.

Components are hand-written on top of the tokens in `tokens.css`. Dates and
numbers are formatted with `Intl`, which is in the browser already and gets the
Polish decimal comma and plural forms right.

## Consequences

- Svelte's compiler leaves little runtime behind, so the budget is reachable:
  the shell currently costs 28.5 kB gzipped of the 150 kB allowed.
- Every component is ours to write and to maintain, including the accessible
  behaviour a library would have provided. `/dev/components` exists so they can
  all be seen at once, in both themes and both languages.
- Svelte 5's API differs sharply from Svelte 4, and it moves. Check the installed
  version's own documentation before writing a call; do not write runes from
  memory.
- A new frontend dependency needs its own ADR stating its gzipped size and why
  hand-written code will not do.
