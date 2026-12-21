import { describe, expect, it } from 'vitest'

import gallery from '../../routes/Components.svelte?raw'
import icon from './Icon.svelte?raw'
import { ICON_NAMES } from './icon-names'

/**
 * The icon set is declared in one file and drawn in another, so the two can disagree: a name
 * added to `ICON_NAMES` without its geometry renders an empty `<svg>` and nothing fails. The
 * component's markup is read as text here because that is where the branches live; a mounted
 * component would only prove the names it was asked for.
 */
describe('the icon set', () => {
  it('draws every name it declares', () => {
    const undrawn = ICON_NAMES.filter((name) => !icon.includes(`name === '${name}'`))
    expect(undrawn).toEqual([])
  })

  it('declares every name it draws', () => {
    const drawn = [...icon.matchAll(/name === '([a-z-]+)'/g)].map((match) => match[1] ?? '')
    const undeclared = drawn.filter((name) => !(ICON_NAMES as readonly string[]).includes(name))
    expect(undeclared).toEqual([])
  })

  it('is shown whole in the gallery', () => {
    // The assignment itself, not the name anywhere in the file: with only `toContain`, replacing
    // the list by hand still passed, because the import line kept the word alive. What the
    // browser renders is checked in `ui.robot`; this is the shape of the source.
    expect(gallery).toMatch(/const icons = ICON_NAMES\b/)
    expect(gallery).toMatch(/\{#each icons as name/)
  })
})
