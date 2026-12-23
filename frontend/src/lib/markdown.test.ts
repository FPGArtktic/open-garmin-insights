import { describe, expect, it } from 'vitest'

import { inline, renderMarkdown, slug } from './markdown'

describe('slug', () => {
  it('drops punctuation and joins words with hyphens, as GitHub does', () => {
    expect(slug('Finding products without the internet: the product catalogue')).toBe(
      'finding-products-without-the-internet-the-product-catalogue',
    )
    expect(slug('If nothing answers')).toBe('if-nothing-answers')
  })

  it('keeps Polish letters and reads through markup', () => {
    expect(slug('Wybór **języka**')).toBe('wybór-języka')
    expect(slug('The `query_sql` tool')).toBe('the-query_sql-tool')
  })
})

describe('inline', () => {
  it('escapes before it marks up, so the guide cannot inject markup', () => {
    expect(inline('<script>alert(1)</script> & "x"')).toBe(
      '&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;x&quot;',
    )
    expect(inline('`C:\\Users\\<you>\\`')).toBe('<code>C:\\Users\\&lt;you&gt;\\</code>')
  })

  it('marks up strong, emphasis and code, nested inside each other', () => {
    expect(inline('Press **Write a *backup* now**.')).toBe(
      'Press <strong>Write a <em>backup</em> now</strong>.',
    )
    expect(inline('*You should see:* the file')).toBe('<em>You should see:</em> the file')
    expect(inline('contains * or ?, which')).toBe('contains * or ?, which')
  })

  it('points chapter links at the help screen and keeps their anchors', () => {
    expect(inline('[Backups](backup.md)')).toBe('<a href="/help/backup">Backups</a>')
    expect(inline('[the catalogue](nutrition.md#the-catalogue)')).toBe(
      '<a href="/help/nutrition#the-catalogue">the catalogue</a>',
    )
    expect(inline('[contents](index.md)')).toBe('<a href="/help">contents</a>')
    expect(inline('[below](#if-nothing-answers)')).toBe('<a href="#if-nothing-answers">below</a>')
  })

  it('opens a web address in a new tab, and drops a link it cannot follow to its text', () => {
    expect(inline('[OFF](https://world.openfoodfacts.org/data)')).toBe(
      '<a href="https://world.openfoodfacts.org/data" target="_blank" rel="noreferrer noopener">OFF</a>',
    )
    expect(inline('[the source](../../src/app.py)')).toBe('the source')
  })

  it('serves the guide pictures from the application', () => {
    expect(inline('![The Charts screen](../../images/charts-en.png)')).toBe(
      '<img src="/guide/images/charts-en.png" alt="The Charts screen" loading="lazy" />',
    )
  })
})

describe('renderMarkdown', () => {
  it('moves headings down a level and gives each an anchor, numbering a repeat', () => {
    expect(renderMarkdown('# Title\n\n## Part\n\n## Part')).toBe(
      '<h2 id="title">Title</h2><h3 id="part">Part</h3><h3 id="part-1">Part</h3>',
    )
  })

  it('joins a wrapped paragraph and keeps paragraphs apart', () => {
    expect(renderMarkdown('one\ntwo\n\nthree')).toBe('<p>one two</p><p>three</p>')
  })

  it('reads a numbered list whose items wrap and carry a second paragraph', () => {
    const source = [
      '1. Open the **Data** screen.',
      '2. Find the panel. The line above',
      '   tells you the folder.',
      '',
      '   *You should see:* the file.',
      '3. Done.',
    ].join('\n')
    expect(renderMarkdown(source)).toBe(
      '<ol class="loose"><li>Open the <strong>Data</strong> screen.</li>' +
        '<li><p>Find the panel. The line above tells you the folder.</p>' +
        '<p><em>You should see:</em> the file.</p></li><li>Done.</li></ol>',
    )
  })

  it('nests a numbered list inside an item, as the backup chapter does', () => {
    const source = [
      '- To let it remember one:',
      '',
      '  1. Press **Remember**. A window',
      '     opens.',
      '  2. Type it twice.',
    ].join('\n')
    expect(renderMarkdown(source)).toBe(
      '<ul class="loose"><li><p>To let it remember one:</p>' +
        '<ol><li>Press <strong>Remember</strong>. A window opens.</li><li>Type it twice.</li></ol>' +
        '</li></ul>',
    )
  })

  it('keeps the number a list starts from', () => {
    expect(renderMarkdown('17. The map')).toBe('<ol start="17"><li>The map</li></ol>')
  })

  it('reads quotes, tables and fenced code', () => {
    expect(renderMarkdown('> **Note** this\n> and that')).toBe(
      '<blockquote><p><strong>Note</strong> this and that</p></blockquote>',
    )
    expect(renderMarkdown('| A | B |\n|---|---|\n| **1** | 2 |')).toBe(
      '<div class="table"><table><thead><tr><th>A</th><th>B</th></tr></thead>' +
        '<tbody><tr><td><strong>1</strong></td><td>2</td></tr></tbody></table></div>',
    )
    expect(renderMarkdown('```\n200 g <b>\n```')).toBe('<pre><code>200 g &lt;b&gt;</code></pre>')
  })

  it('ends a paragraph where a list begins without a blank line', () => {
    expect(renderMarkdown('Before:\n- one\n- two')).toBe(
      '<p>Before:</p><ul><li>one</li><li>two</li></ul>',
    )
  })
})
