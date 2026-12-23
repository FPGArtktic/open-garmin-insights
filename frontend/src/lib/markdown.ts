/**
 * Markdown to HTML for the user guide, and for nothing else.
 *
 * Hand-written because a Markdown library would need an ADR and would not earn one: the guide is
 * the project's own text, in a subset that is easy to state, and the help screen has a 60 kB
 * budget like every other. The subset is exactly what `docs/user` uses, measured on 2026-12-23:
 *
 * - headings, paragraphs, `-` and numbered lists, nested and with continuation paragraphs
 * - `>` quotes, pipe tables, fenced code
 * - `**strong**`, `*emphasis*`, `` `code` ``, links and images
 *
 * Anything else comes out as the text it is, escaped, so an unsupported construct is visible as
 * a stray character rather than as missing content. Every piece of text is escaped before it is
 * marked up: the guide is trusted, but nothing here should depend on that.
 *
 * A chapter's own headings are moved down a level, because the screen's title is the page's `h1`.
 */

export function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

/** The text of a heading without its markup, for its anchor. */
function plainText(markdown: string): string {
  return markdown
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/[`*]/g, '')
}

/**
 * The anchor GitHub gives a heading, so a link written for the repository works here too:
 * lower case, punctuation dropped, each space a hyphen. "Finding products: the catalogue"
 * becomes `finding-products-the-catalogue`. Letters outside ASCII are kept, as GitHub keeps them,
 * so a Polish heading keeps its `ą`.
 */
export function slug(text: string): string {
  return plainText(text)
    .trim()
    .toLowerCase()
    .replace(/[^\p{L}\p{M}\p{N}\p{Pc} -]/gu, '')
    .replace(/ /g, '-')
}

/** Where the guide's own relative links and pictures point once it is served by the application. */
function chapterHref(href: string): string | null {
  if (/^https?:\/\//.test(href)) return href
  if (href.startsWith('#')) return href
  const chapter = /^([a-z0-9-]+)\.md(#.*)?$/.exec(href)
  if (!chapter) return null
  const anchor = chapter[2] ?? ''
  const name = chapter[1] ?? 'index'
  return name === 'index' ? `/help${anchor}` : `/help/${name}${anchor}`
}

function imageSrc(src: string): string {
  const name = /^(?:\.\.\/)*images\/([A-Za-z0-9._-]+)$/.exec(src)
  return name?.[1] ? `/guide/images/${name[1]}` : src
}

const INLINE =
  /(`+)([\s\S]*?)\1|!\[([^\]]*)\]\(([^)\s]+)\)|\[([^\]]+)\]\(([^)\s]+)\)|\*\*([\s\S]+?)\*\*|\*([^*\s](?:[^*]*?[^*\s])?)\*/g

export function inline(text: string): string {
  let html = ''
  let last = 0
  for (const match of text.matchAll(INLINE)) {
    html += escapeHtml(text.slice(last, match.index))
    last = (match.index ?? 0) + match[0].length
    const [, ticks, code = '', alt = '', src, label = '', href, strong, em] = match
    if (ticks !== undefined) {
      html += `<code>${escapeHtml(code.trim())}</code>`
    } else if (src !== undefined) {
      html += `<img src="${escapeHtml(imageSrc(src))}" alt="${escapeHtml(alt)}" loading="lazy" />`
    } else if (href !== undefined) {
      const target = chapterHref(href)
      if (target === null) {
        html += inline(label)
      } else if (/^https?:\/\//.test(target)) {
        html += `<a href="${escapeHtml(target)}" target="_blank" rel="noreferrer noopener">${inline(label)}</a>`
      } else {
        html += `<a href="${escapeHtml(target)}">${inline(label)}</a>`
      }
    } else if (strong !== undefined) {
      html += `<strong>${inline(strong)}</strong>`
    } else if (em !== undefined) {
      html += `<em>${inline(em)}</em>`
    }
  }
  return html + escapeHtml(text.slice(last))
}

const FENCE = /^```/
const HEADING = /^(#{1,6})\s+(.*?)\s*#*\s*$/
const LIST_ITEM = /^(\s*)([-*]|(\d+)\.)\s+/
const QUOTE = /^\s*>/
const TABLE_SEPARATOR = /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$/

function startsABlock(line: string, next: string | undefined): boolean {
  return (
    FENCE.test(line) ||
    HEADING.test(line) ||
    LIST_ITEM.test(line) ||
    QUOTE.test(line) ||
    (line.trimStart().startsWith('|') && next !== undefined && TABLE_SEPARATOR.test(next))
  )
}

function indentOf(line: string): number {
  return line.length - line.trimStart().length
}

function cells(row: string): string[] {
  const trimmed = row.trim().replace(/^\|/, '').replace(/\|$/, '')
  return trimmed.split('|').map((cell) => cell.trim())
}

interface Context {
  /** Anchors already given out on this page, so a repeated heading gets `-1`, `-2`, as on GitHub. */
  anchors: Map<string, number>
}

function anchorFor(text: string, context: Context): string {
  const base = slug(text)
  const seen = context.anchors.get(base)
  context.anchors.set(base, (seen ?? -1) + 1)
  return seen === undefined ? base : `${base}-${seen + 1}`
}

function blocks(lines: string[], context: Context): string {
  const at = (index: number): string => lines[index] ?? ''
  let html = ''
  let i = 0
  while (i < lines.length) {
    const line = at(i)
    if (line.trim() === '') {
      i++
      continue
    }

    if (FENCE.test(line.trimStart())) {
      const body: string[] = []
      i++
      while (i < lines.length && !FENCE.test(at(i).trimStart())) body.push(at(i++))
      i++
      html += `<pre><code>${escapeHtml(body.join('\n'))}</code></pre>`
      continue
    }

    const heading = HEADING.exec(line)
    if (heading) {
      const level = Math.min((heading[1] ?? '#').length + 1, 6)
      html += `<h${level} id="${escapeHtml(anchorFor(heading[2] ?? '', context))}">${inline(heading[2] ?? '')}</h${level}>`
      i++
      continue
    }

    if (line.trimStart().startsWith('|') && i + 1 < lines.length && TABLE_SEPARATOR.test(at(i + 1))) {
      const head = cells(line)
      i += 2
      const rows: string[][] = []
      while (i < lines.length && at(i).trimStart().startsWith('|')) rows.push(cells(at(i++)))
      html += '<div class="table"><table><thead><tr>'
      html += head.map((cell) => `<th>${inline(cell)}</th>`).join('')
      html += '</tr></thead><tbody>'
      for (const row of rows) html += `<tr>${row.map((cell) => `<td>${inline(cell)}</td>`).join('')}</tr>`
      html += '</tbody></table></div>'
      continue
    }

    if (QUOTE.test(line)) {
      const body: string[] = []
      while (i < lines.length && QUOTE.test(at(i))) body.push(at(i++).replace(/^\s*>\s?/, ''))
      html += `<blockquote>${blocks(body, context)}</blockquote>`
      continue
    }

    const first = LIST_ITEM.exec(line)
    if (first) {
      const ordered = first[3] !== undefined
      const start = ordered ? Number(first[3]) : 1
      const items: string[] = []
      let loose = false
      while (i < lines.length) {
        const marker = LIST_ITEM.exec(at(i))
        if (!marker || indentOf(at(i)) !== indentOf(line) || (marker[3] !== undefined) !== ordered) break
        const width = marker[0].length
        const body = [at(i).slice(width)]
        let blank = false
        i++
        while (i < lines.length) {
          const next = at(i)
          if (next.trim() === '') {
            blank = true
            body.push('')
            i++
            continue
          }
          if (indentOf(next) >= width) {
            body.push(next.slice(width))
            blank = false
            i++
            continue
          }
          // A wrapped line that was not indented still belongs to the item it follows.
          if (!blank && !startsABlock(next, at(i + 1))) {
            body.push(next.trimStart())
            i++
            continue
          }
          break
        }
        while (body.length && (body[body.length - 1] ?? '').trim() === '') body.pop()
        if (body.some((part) => part.trim() === '')) loose = true
        if (blank && i < lines.length && LIST_ITEM.test(at(i))) loose = true
        items.push(listItem(body, context))
      }
      const tag = ordered ? 'ol' : 'ul'
      const startAttribute = ordered && start !== 1 ? ` start="${start}"` : ''
      html += `<${tag}${startAttribute}${loose ? ' class="loose"' : ''}>`
      html += items.map((item) => `<li>${item}</li>`).join('')
      html += `</${tag}>`
      continue
    }

    const paragraph: string[] = []
    while (i < lines.length && at(i).trim() !== '') {
      if (paragraph.length && startsABlock(at(i), at(i + 1))) break
      paragraph.push(at(i).trim())
      i++
    }
    html += `<p>${inline(paragraph.join(' '))}</p>`
  }
  return html
}

/** An item that is a single paragraph is written without the `<p>`, as a tight list would be. */
function listItem(body: string[], context: Context): string {
  const rendered = blocks(body, context)
  const single = /^<p>([\s\S]*)<\/p>$/.exec(rendered)
  const inner = single?.[1]
  return inner !== undefined && !inner.includes('<p>') ? inner : rendered
}

export function renderMarkdown(markdown: string): string {
  const lines = markdown.replace(/\r\n?/g, '\n').split('\n')
  return blocks(lines, { anchors: new Map() })
}
