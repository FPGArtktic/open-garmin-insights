/**
 * The translation files are the one place where a missing entry ships silently, so the key sets
 * are compared here and a mismatch fails the build.
 *
 * Plural groups are compared as groups, not as leaves: English needs one/other while Polish needs
 * one/few/many/other, so identical leaf sets would be the wrong thing to demand.
 */

import { describe, expect, it } from 'vitest'

import en from './en.json'
import pl from './pl.json'
import { LANGUAGES, PLURAL_CATEGORIES } from './index.svelte'

type Tree = { [key: string]: string | Tree }

const files: Record<string, Tree> = { en: en as Tree, pl: pl as Tree }

/** True when a node is a plural group rather than a nested section. */
function isPluralGroup(node: Tree): boolean {
  const categories = new Set(['zero', 'one', 'two', 'few', 'many', 'other'])
  const keys = Object.keys(node)
  return keys.length > 0 && keys.every((key) => categories.has(key))
}

function paths(node: Tree, prefix = ''): string[] {
  return Object.entries(node).flatMap(([key, value]) => {
    const path = prefix ? `${prefix}.${key}` : key
    if (typeof value === 'string') return [path]
    return isPluralGroup(value) ? [`${path}#plural`] : paths(value, path)
  })
}

function pluralGroups(node: Tree, prefix = ''): Record<string, string[]> {
  const found: Record<string, string[]> = {}
  for (const [key, value] of Object.entries(node)) {
    const path = prefix ? `${prefix}.${key}` : key
    if (typeof value === 'string') continue
    if (isPluralGroup(value)) found[path] = Object.keys(value).sort()
    else Object.assign(found, pluralGroups(value, path))
  }
  return found
}

function leaves(node: Tree, prefix = ''): [string, string][] {
  return Object.entries(node).flatMap(([key, value]) => {
    const path = prefix ? `${prefix}.${key}` : key
    return typeof value === 'string'
      ? ([[path, value]] as [string, string][])
      : leaves(value, path)
  })
}

describe('translation files', () => {
  it('ships one file per supported language', () => {
    expect(Object.keys(files).sort()).toEqual([...LANGUAGES].sort())
  })

  it('has the same keys in every language', () => {
    const reference = paths(files.en!).sort()
    for (const [language, tree] of Object.entries(files)) {
      expect(paths(tree).sort(), `${language}.json does not match en.json`).toEqual(reference)
    }
  })

  it('supplies exactly the plural categories each language needs', () => {
    for (const [language, tree] of Object.entries(files)) {
      const required = [...PLURAL_CATEGORIES[language as keyof typeof PLURAL_CATEGORIES]].sort()
      for (const [path, categories] of Object.entries(pluralGroups(tree))) {
        expect(categories, `${language}.json ${path}`).toEqual(required)
      }
    }
  })

  it('has no empty or placeholder values', () => {
    for (const [language, tree] of Object.entries(files)) {
      for (const [path, value] of leaves(tree)) {
        expect(value.trim(), `${language}.json ${path} is empty`).not.toBe('')
        expect(value, `${language}.json ${path} looks untranslated`).not.toMatch(/^TODO/i)
      }
    }
  })

  it('uses the same interpolation placeholders in every language', () => {
    const placeholders = (text: string) => (text.match(/\{(\w+)\}/g) ?? []).sort()
    const reference = new Map(leaves(files.en!).map(([path, value]) => [path, placeholders(value)]))
    for (const [language, tree] of Object.entries(files)) {
      if (language === 'en') continue
      for (const [path, value] of leaves(tree)) {
        const expected = reference.get(path)
        // A plural leaf exists only in some languages; compare against its group's English form.
        const fallback = reference.get(path.replace(/\.(one|few|many|other|two|zero)$/, '.other'))
        const want = expected ?? fallback
        if (want) expect(placeholders(value), `${language}.json ${path}`).toEqual(want)
      }
    }
  })
})
