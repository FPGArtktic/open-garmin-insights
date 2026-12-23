/**
 * A client router in thirty lines, because a router library would need an ADR and would not earn
 * one here. The backend serves index.html for any unknown path, so a deep link works.
 */

/**
 * How many entries this document has pushed, read back out of the history entry itself rather than
 * counted in a variable: the browser's own Back and Forward move between entries without telling
 * us which way, so a counter drifts while a stamp cannot. A reload starts at 0 again, which is
 * right, because after a reload the application has pushed nothing.
 */
function stampedDepth(entry: unknown): number {
  if (typeof entry !== 'object' || entry === null) return 0
  const depth = (entry as { ogiDepth?: unknown }).ogiDepth
  return typeof depth === 'number' ? depth : 0
}

const state = $state<{ path: string; depth: number }>({
  path: typeof location === 'undefined' ? '/' : location.pathname,
  depth: typeof history === 'undefined' ? 0 : stampedDepth(history.state),
})

export function currentPath(): string {
  return state.path
}

export function navigate(to: string, replace = false): void {
  if (to === state.path) return
  const depth = replace ? state.depth : state.depth + 1
  if (typeof history !== 'undefined') {
    const entry = { ogiDepth: depth }
    if (replace) history.replaceState(entry, '', to)
    else history.pushState(entry, '', to)
  }
  state.depth = depth
  // The path without its `#heading`: a screen is chosen by its path, and a link to a heading in
  // the guide must open the chapter, not miss every route. The URL itself keeps the hash, and
  // `popstate` already reads `location.pathname`, which has none.
  state.path = to.split('#')[0] ?? to
  if (typeof window !== 'undefined') window.scrollTo(0, 0)
}

/**
 * Leave the current screen for the one behind it.
 *
 * Going "back" by navigating forward to the previous path is what a link does, and it leaves the
 * screen just left behind in the history: after list, activity, back the browser's own Back button
 * then walks *forward* into the activity again. So when this document pushed the entry we are
 * standing on, step out of it with the browser's own history and the entry goes away.
 *
 * When it did not - a bookmark, a reload, or a link straight to one activity - there is nothing of
 * ours behind us, and `history.back()` would leave the application altogether. That case replaces
 * the current entry with the fallback instead, so Back still leads where the visitor came from.
 */
export function leaveFor(fallback: string): void {
  if (state.depth > 0 && typeof history !== 'undefined') {
    history.back()
    return
  }
  navigate(fallback, true)
}

if (typeof window !== 'undefined') {
  window.addEventListener('popstate', (event: PopStateEvent) => {
    state.path = location.pathname
    state.depth = stampedDepth(event.state)
  })
}

/** Intercept in-app links so a normal <a href> does not reload the whole application. */
export function link(node: HTMLAnchorElement): { destroy(): void } {
  function onClick(event: MouseEvent) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey) return
    const href = node.getAttribute('href')
    if (!href || !href.startsWith('/')) return
    event.preventDefault()
    navigate(href)
  }
  node.addEventListener('click', onClick)
  return {
    destroy() {
      node.removeEventListener('click', onClick)
    },
  }
}
