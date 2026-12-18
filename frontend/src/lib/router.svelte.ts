/**
 * A client router in thirty lines, because a router library would need an ADR and would not earn
 * one here. The backend serves index.html for any unknown path, so a deep link works.
 */

const state = $state<{ path: string }>({
  path: typeof location === 'undefined' ? '/' : location.pathname,
})

export function currentPath(): string {
  return state.path
}

export function navigate(to: string, replace = false): void {
  if (to === state.path) return
  if (typeof history !== 'undefined') {
    if (replace) history.replaceState({}, '', to)
    else history.pushState({}, '', to)
  }
  state.path = to
  if (typeof window !== 'undefined') window.scrollTo(0, 0)
}

if (typeof window !== 'undefined') {
  window.addEventListener('popstate', () => {
    state.path = location.pathname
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
