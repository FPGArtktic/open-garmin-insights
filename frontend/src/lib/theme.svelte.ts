/**
 * Light and dark theme.
 *
 * The first paint is handled by a tiny script in index.html, so a dark-theme user never sees a
 * white flash. This module keeps the choice in step afterwards and remembers it.
 */

export type Theme = 'light' | 'dark'

const STORAGE_KEY = 'ogi-theme'

function detect(): Theme {
  if (typeof document !== 'undefined') {
    const applied = document.documentElement.dataset.theme
    if (applied === 'light' || applied === 'dark') return applied
  }
  if (typeof matchMedia !== 'undefined' && matchMedia('(prefers-color-scheme: dark)').matches) {
    return 'dark'
  }
  return 'light'
}

const state = $state<{ theme: Theme }>({ theme: detect() })

export function getTheme(): Theme {
  return state.theme
}

export function setTheme(theme: Theme): void {
  state.theme = theme
  if (typeof document !== 'undefined') document.documentElement.dataset.theme = theme
  if (typeof localStorage !== 'undefined') localStorage.setItem(STORAGE_KEY, theme)
}

export function toggleTheme(): void {
  setTheme(state.theme === 'dark' ? 'light' : 'dark')
}
