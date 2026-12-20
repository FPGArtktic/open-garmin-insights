/**
 * The translation files are the one place where a missing entry ships silently, so the key sets
 * are compared here and a mismatch fails the build.
 *
 * Plural groups are compared as groups, not as leaves: English needs one/other while Polish needs
 * one/few/many/other, so identical leaf sets would be the wrong thing to demand.
 */

import { describe, expect, it } from 'vitest'

// `?raw` hands the file over as text through Vite, so this does not depend on the working
// directory the way reading it from disk would.
import apiSource from '../api.ts?raw'
import en from './en.json'
import pl from './pl.json'
import { LANGUAGES, PLURAL_CATEGORIES, setLanguage, t } from './index.svelte'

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

  it('translates every error code the client can raise', () => {
    // Comparing the two files cannot catch a key missing from both, and these two were: the client
    // invents `unreachable` when fetch itself rejects and `request_failed` when an error body
    // carries no code, and t() returns the key unchanged when it is absent. The screens therefore
    // rendered the literal text "error.unreachable" at the one moment a user most needs a sentence.
    const source: string = apiSource
    const codes = new Set<string>()
    for (const [, code] of source.matchAll(/new ApiError\(\s*'([a-z_]+)'/g)) if (code) codes.add(code)
    for (const [, code] of source.matchAll(/let code = '([a-z_]+)'/g)) if (code) codes.add(code)
    expect(codes.size, 'no error codes found in api.ts: has the pattern changed?').toBeGreaterThan(0)

    for (const [language, tree] of Object.entries(files)) {
      const translated = new Set(leaves(tree).map(([path]) => path))
      for (const code of codes) {
        expect(
          translated.has(`error.${code}`),
          `${language}.json has no error.${code}, so the screen would show that key as its message`,
        ).toBe(true)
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

describe('a plural count is formatted for the locale', () => {
  it('groups thousands in English', () => {
    setLanguage('en')
    expect(t('activity.count', { count: 300003 })).toBe('300,003 activities')
  })

  it('groups thousands in Polish and still picks the right plural form', () => {
    setLanguage('pl')
    // Both branches, because grouping a number must not change which form is chosen. In Polish
    // the form follows the last two digits: 300 003 ends in 3 and takes `few`, while 300 000
    // ends in 0 and takes `many` - here both read "aktywności", which is the point: the rule
    // still has to pick, and the separator is a no-break space, so Intl builds the expectation.
    const few = new Intl.NumberFormat('pl').format(300003)
    const many = new Intl.NumberFormat('pl').format(300000)
    expect(t('activity.count', { count: 300003 })).toBe(`${few} aktywności`)
    expect(t('activity.count', { count: 300000 })).toBe(`${many} aktywności`)
  })

  it('leaves a small count alone, so the existing wording does not move', () => {
    setLanguage('pl')
    expect(t('activity.count', { count: 4 })).toBe('4 aktywności')
    setLanguage('en')
    expect(t('activity.count', { count: 1 })).toBe('1 activity')
  })
})
